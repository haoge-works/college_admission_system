from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from typing import Optional
import os
from cachetools import TTLCache

from backend.core.rules import (
    AdmissionEngine,
    AdmissionRule,
)
from backend.models.pydantic_models import (
    PlanValidateRequest,
    PredictionRequest,
    RecommendRequest,
    PlanCreateRequest,
    PlanUpdateRequest,
    PlanCompareRequest,
    TradeoffRequest,
)
from backend.analysis.engine import (
    analyze_college_full,
    calculate_probability, classify_strategy,
    recommend_strategy, analyze_bargain_picks,
    analyze_rank_distribution,
)
from backend.learning.cutoff_predictor import get_predictor, get_bias_corrector
from backend.models.schemas import (
    SessionLocal, College, Major, Batch,
    EnrollmentPlan, ToudangLine, MajorScoreLine,
    SupplementaryRecruitment, ScoreRankSegment, UserPlan,
    MajorRanking, MajorEmployment,
)
from backend.core.subject_matcher import resolve_requirements, match_subjects
from backend.api.data_maintenance import router as maintenance_router
from backend.core.constants import SOURCE_DOC_ROOT, PROJECT_ROOT, DEFAULT_PROVINCE_ID

# ── Source document file resolver ──
SOURCE_DIRS = [
    (os.path.join(PROJECT_ROOT, "data", "source_docs"), True),
    (os.path.join(PROJECT_ROOT, "data"), True),
]
# 如果 SOURCE_DOC_ROOT 被设为外部路径（如 E:\高考数据收集），也加入搜索
if SOURCE_DOC_ROOT != PROJECT_ROOT:
    SOURCE_DIRS.append((SOURCE_DOC_ROOT, True))
_source_file_cache = TTLCache(maxsize=256, ttl=300)

def resolve_source_file(source_tag: str) -> str:
    if not source_tag:
        return None
    cached = _source_file_cache.get(source_tag)
    if cached is not None:
        return cached
    if source_tag.startswith('一分一段_'):
        parts = source_tag.replace('一分一段_', '').split('_')
        if len(parts) >= 1:
            year = parts[0]
            patterns = [
                f'{year}年云南省高考成绩分数段统计表.png',
                f'{year}年云南高考一分一段表.png',
            ]
            for base_dir, recursive in SOURCE_DIRS:
                if not os.path.exists(base_dir):
                    continue
                if recursive:
                    for root, dirs, files in os.walk(base_dir):
                        for f in files:
                            if f in patterns:
                                _source_file_cache[source_tag] = os.path.join(root, f)
                                return _source_file_cache[source_tag]
        _source_file_cache[source_tag] = None
        return None
    filename = source_tag
    for prefix in ['日报_', '征集_']:
        if filename.startswith(prefix):
            filename = filename[len(prefix):]
            break
    filename = filename.strip()
    extensions = ['.pdf', '.png', '.jpg', '.jpeg']
    for base_dir, recursive in SOURCE_DIRS:
        if not os.path.exists(base_dir):
            continue
        if recursive:
            for root, dirs, files in os.walk(base_dir):
                for f in files:
                    fbase, fext = os.path.splitext(f)
                    if fbase == filename and fext.lower() in extensions:
                        _source_file_cache[source_tag] = os.path.join(root, f)
                        return _source_file_cache[source_tag]
        else:
            for ext in extensions:
                path = os.path.join(base_dir, filename + ext)
                if os.path.exists(path):
                    _source_file_cache[source_tag] = path
                    return _source_file_cache[source_tag]
    _source_file_cache[source_tag] = None
    return None


from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    try:
        from backend.learning_module.config import LearningConfig
        if LearningConfig.AUTO_UPDATE_ON_STARTUP:
            from backend.learning.auto_update import run_all
            import threading
            t = threading.Thread(target=run_all, daemon=True)
            t.start()
    except Exception as e:
        import traceback
        print(f"[lifespan] auto_update thread failed: {e}")
        traceback.print_exc()
    yield


app = FastAPI(title="高考志愿填报系统 API", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(maintenance_router)
from backend.learning_module import learning_router
app.include_router(learning_router)

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
from backend.core.constants import PROVINCE_CITIES, DISCIPLINE_MAP, get_rank_buckets
from backend.core.helpers import CATEGORY_GROUPS, match_cat, norm_cat, filter_college_by_location, matching_college_ids, search_college_ids, build_name_map
from backend.core.probability import compute_predicted_probability


# ── 首页 ──

@app.get("/")
async def root():
    index_path = os.path.join(FRONTEND_DIR, "dashboard.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "高考志愿填报系统 API v0.3.0 (云南数据已加载)"}


# ── Dashboard 静态资源 ──

@app.get("/dashboard")
async def dashboard():
    index_path = os.path.join(FRONTEND_DIR, "dashboard.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"error": "dashboard.html not found"}


from sqlalchemy import func

@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/stats")
async def get_stats(province_id: int = DEFAULT_PROVINCE_ID):
    db = SessionLocal()
    try:
        years = [2023, 2024, 2025]
        college_count = db.query(func.count(College.id)).scalar()
        counts = {}
        for year in years:
            counts[f"plans_{year}"] = db.query(func.count(EnrollmentPlan.id)).filter(
                EnrollmentPlan.year == year, EnrollmentPlan.province_id == province_id).scalar() or 0
            counts[f"toudang_{year}"] = db.query(func.count(ToudangLine.id)).filter(
                ToudangLine.year == year, ToudangLine.province_id == province_id).scalar() or 0
            counts[f"supp_{year}"] = db.query(func.count(SupplementaryRecruitment.id)).filter(
                SupplementaryRecruitment.year == year, SupplementaryRecruitment.province_id == province_id).scalar() or 0
            counts[f"major_scores_{year}"] = db.query(func.count(MajorScoreLine.id)).filter(
                MajorScoreLine.year == year, MajorScoreLine.province_id == province_id).scalar() or 0
        return {"colleges": college_count, **counts}
    finally:
        db.close()


# ── 院校 ──

@app.get("/colleges")
async def get_colleges(
    name: Optional[str] = None,
    level: Optional[str] = None,
    location: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1, le=200),
):
    db = SessionLocal()
    try:
        q = db.query(College)
        if name:
            q = q.filter(College.name.like(f"%{name}%"))
        if level:
            q = q.filter(College.level == level)
        if location:
            q = filter_college_by_location(q, College, location)
        total = q.count()
        cols = q.order_by(College.id).offset((page - 1) * size).limit(size).all()
    finally:
        db.close()
    return {
        "total": total, "page": page, "size": size,
        "rows": [
            {"id": c.id, "name": c.name, "code": c.code,
             "location": c.location, "level": c.level, "nature": c.nature,
             "description": c.description, "featured_majors": c.featured_majors,
             "website": c.website}
            for c in cols
        ],
    }


@app.get("/majors")
async def search_majors(name: str = Query(""), page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
    db = SessionLocal()
    try:
        q = db.query(Major)
        if name:
            q = q.filter(Major.name.like(f"%{name}%"))
        total = q.count()
        majors = q.order_by(Major.id).offset((page - 1) * size).limit(size).all()
    finally:
        db.close()
    return {"total": total, "rows": [{"id": m.id, "name": m.name, "code": m.code, "category": m.category} for m in majors]}


@app.get("/cities")
async def list_cities(name: str = Query("")):
    """返回全国城市+省份列表（用于意向城市选择）"""
    db = SessionLocal()
    try:
        q = db.query(College.location).filter(College.location.isnot(None)).distinct()
        if name:
            q = q.filter(College.location.like(f"%{name}%"))
        cities = sorted(set(r[0] for r in q.all()))
    finally:
        db.close()
    
    # Provinces from PROVINCE_CITIES
    provinces = list(PROVINCE_CITIES.keys())
    if name:
        provinces = [p for p in provinces if name in p]
    
    # Merge: provinces first (with type标记), then cities
    rows = [{"name": p, "type": "province"} for p in sorted(provinces)]
    rows += [{"name": c, "type": "city"} for c in cities if c not in provinces]
    
    if name:
        rows = [r for r in rows if name in r["name"]]
    
    return {"total": len(rows), "rows": rows[:50]}


@app.get("/majors/disciplines")
async def list_disciplines():
    """返回学科门类列表（按代码前缀分组）"""
    from sqlalchemy import func
    db = SessionLocal()
    try:
        majors = db.query(Major.code).filter(Major.code.isnot(None)).all()
    finally:
        db.close()
    counts = {}
    for (code,) in majors:
        prefix = code[:2] if code and len(code) >= 2 else "00"
        name = DISCIPLINE_MAP.get(prefix, f"其他({prefix})")
        counts[name] = counts.get(name, 0) + 1
    return [{"discipline": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]


# ── 学科评估排名 & 就业数据 ──

@app.get("/majors/rankings")
async def get_major_rankings(college_id: Optional[int] = Query(None), major_id: Optional[int] = Query(None), top_n: int = 50):
    db = SessionLocal()
    try:
        q = db.query(
            MajorRanking, College.name.label("college_name"), Major.name.label("major_name")
        ).join(College, MajorRanking.college_id == College.id
        ).join(Major, MajorRanking.major_id == Major.id)
        if college_id:
            q = q.filter(MajorRanking.college_id == college_id)
        if major_id:
            q = q.filter(MajorRanking.major_id == major_id)
        rows = q.order_by(MajorRanking.rank_national.asc().nullslast()).limit(top_n).all()
        return [{
            "id": r.MajorRanking.id,
            "college_id": r.MajorRanking.college_id,
            "college_name": r.college_name,
            "major_id": r.MajorRanking.major_id,
            "major_name": r.major_name,
            "discipline": r.MajorRanking.discipline,
            "evaluation_round": r.MajorRanking.evaluation_round,
            "grade": r.MajorRanking.grade,
            "score": r.MajorRanking.score,
            "rank_national": r.MajorRanking.rank_national,
            "year": r.MajorRanking.year,
        } for r in rows]
    finally:
        db.close()

@app.get("/majors/employment")
async def get_major_employment(college_id: Optional[int] = Query(None), major_id: Optional[int] = Query(None), year: int = 2024, top_n: int = 50):
    db = SessionLocal()
    try:
        q = db.query(
            MajorEmployment, College.name.label("college_name"), Major.name.label("major_name")
        ).join(College, MajorEmployment.college_id == College.id
        ).join(Major, MajorEmployment.major_id == Major.id
        ).filter(MajorEmployment.year == year)
        if college_id:
            q = q.filter(MajorEmployment.college_id == college_id)
        if major_id:
            q = q.filter(MajorEmployment.major_id == major_id)
        rows = q.order_by(MajorEmployment.avg_salary.desc().nullslast()).limit(top_n).all()
        return [{
            "id": r.MajorEmployment.id,
            "college_id": r.MajorEmployment.college_id,
            "college_name": r.college_name,
            "major_id": r.MajorEmployment.major_id,
            "major_name": r.major_name,
            "year": r.MajorEmployment.year,
            "employment_rate": r.MajorEmployment.employment_rate,
            "avg_salary": r.MajorEmployment.avg_salary,
            "graduate_count": r.MajorEmployment.graduate_count,
            "further_study_rate": r.MajorEmployment.further_study_rate,
            "top_employers": r.MajorEmployment.top_employers,
        } for r in rows]
    finally:
        db.close()


@app.get("/majors/majors-by-discipline")
async def get_majors_by_discipline(discipline: str = Query(""), code_prefix: str = Query("")):
    """按学科门类返回专业（按专业类分组）"""
    # 解析代码前缀
    prefix = code_prefix
    if not prefix:
        for k, v in DISCIPLINE_MAP.items():
            if v == discipline:
                prefix = k
                break
    if not prefix:
        return {"discipline": discipline, "groups": [], "total": 0}
    
    db = SessionLocal()
    try:
        majors = db.query(Major).filter(Major.code.like(f"{prefix}%")).order_by(Major.code).all()
    finally:
        db.close()
    
    groups = {}
    for m in majors:
        group_key = m.code[:4] if m.code and len(m.code) >= 4 else "0000"
        if group_key not in groups:
            group_name = m.discipline or f"类{group_key}"
            groups[group_key] = {"code": group_key, "name": group_name, "majors": []}
        groups[group_key]["majors"].append({
            "id": m.id, "name": m.name, "code": m.code,
            "category": m.category, "description": (m.description or "")[:200],
        })
    return {"discipline": discipline, "groups": list(groups.values()), "total": len(majors)}


@app.get("/majors/{major_id}/detail")
async def get_major_detail(major_id: int):
    """专业详情"""
    from sqlalchemy import func
    db = SessionLocal()
    try:
        m = db.query(Major).filter(Major.id == major_id).first()
        if not m:
            raise HTTPException(404, "专业未找到")
        college_count = db.query(func.count('*')).select_from(EnrollmentPlan).filter(EnrollmentPlan.major_id == m.id).scalar() or 0
    finally:
        db.close()
    yangguang_url = "https://gaokao.chsi.com.cn/zyk/zybk/zyjd/listPage" if m.name else None
    return {
        "id": m.id, "name": m.name, "code": m.code,
        "discipline": m.discipline, "category": m.category,
        "description": m.description or "",
        "college_count": college_count,
        "yangguang_url": yangguang_url,
    }


@app.get("/colleges/{college_id}")
async def get_college_detail(college_id: int):
    db = SessionLocal()
    try:
        c = db.query(College).filter(College.id == college_id).first()
    finally:
        db.close()
    if not c:
        raise HTTPException(status_code=404, detail="院校不存在")
    return {
        "id": c.id, "name": c.name, "code": c.code,
        "location": c.location, "level": c.level, "nature": c.nature,
        "description": c.description, "featured_majors": c.featured_majors,
        "website": c.website,
    }


@app.get("/colleges/{college_id}/majors")
async def get_majors_by_college(college_id: int, year: Optional[int] = None):
    db = SessionLocal()
    try:
        q = db.query(Major).join(EnrollmentPlan, EnrollmentPlan.major_id == Major.id)
        q = q.filter(EnrollmentPlan.college_id == college_id)
        if year:
            q = q.filter(EnrollmentPlan.year == year)
        majors = q.distinct(Major.id).all()
    finally:
        db.close()
    return [{"id": m.id, "name": m.name, "code": m.code, "category": m.category} for m in majors]


# ── 招生计划 ──

@app.get("/enrollment-plans")
async def get_enrollment_plans(
    year: int = Query(...),
    province_id: int = DEFAULT_PROVINCE_ID,
    college_id: Optional[int] = None,
    major_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    name: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1),
):
    db = SessionLocal()
    try:
        q = db.query(EnrollmentPlan).filter(
            EnrollmentPlan.year == year,
            EnrollmentPlan.province_id == province_id,
        )
        if college_id:
            q = q.filter(EnrollmentPlan.college_id == college_id)
        if major_id:
            q = q.filter(EnrollmentPlan.major_id == major_id)
        if batch_id:
            q = q.filter(EnrollmentPlan.batch_id == batch_id)
        if category:
            q = match_cat(q, EnrollmentPlan.student_category, category)
        if location:
            matching_ids = matching_college_ids(db, College, location)
            if matching_ids:
                q = q.filter(EnrollmentPlan.college_id.in_(matching_ids))
            else:
                q = q.filter(False)
        if name:
            matching_ids = search_college_ids(db, College, name)
            if matching_ids:
                q = q.filter(EnrollmentPlan.college_id.in_(matching_ids))
            else:
                q = q.filter(False)
        total = q.count()
        plans = q.offset((page - 1) * size).limit(size).all()

        college_ids = list(set(p.college_id for p in plans if p.college_id))
        major_ids = list(set(p.major_id for p in plans if p.major_id))
        batch_ids = list(set(p.batch_id for p in plans if p.batch_id))
        college_websites = {}
        if college_ids:
            colleges = build_name_map(db, College, college_ids)
            college_websites = {c.id: c.website for c in db.query(College).filter(College.id.in_(college_ids)).all()}
        else:
            colleges = {}
        if major_ids:
            majors = build_name_map(db, Major, major_ids)
        else:
            majors = {}
        if batch_ids:
            batches = build_name_map(db, Batch, batch_ids)
        else:
            batches = {}
    finally:
        db.close()

    return {
        "total": total, "page": page, "size": size,
        "rows": [
            {
                "id": p.id, "year": p.year,
                "college_id": p.college_id, "college_name": colleges.get(p.college_id, f"#{p.college_id}"),
                "college_website": college_websites.get(p.college_id) or "",
                "major_id": p.major_id, "major_name": majors.get(p.major_id, f"#{p.major_id}"),
                "batch_id": p.batch_id, "batch_name": batches.get(p.batch_id, f"#{p.batch_id}"),
                "category": p.student_category, "planned_count": p.planned_count,
                "tuition_fee": p.tuition_fee, "study_duration": p.study_duration,
            }
            for p in plans
        ]
    }


# ── 投档分数线 ──

@app.get("/toudang-lines")
async def get_toudang_lines(
    year: int = Query(...),
    province_id: int = DEFAULT_PROVINCE_ID,
    college_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1),
):
    db = SessionLocal()
    try:
        q = db.query(ToudangLine).filter(
            ToudangLine.year == year,
            ToudangLine.province_id == province_id,
        )
        if college_id:
            q = q.filter(ToudangLine.college_id == college_id)
        if batch_id:
            q = q.filter(ToudangLine.batch_id == batch_id)
        if category:
            q = match_cat(q, ToudangLine.student_category, category)
        if location:
            matching_ids = matching_college_ids(db, College, location)
            if matching_ids:
                q = q.filter(ToudangLine.college_id.in_(matching_ids))
            else:
                q = q.filter(False)
        total = q.count()
        lines = q.order_by(ToudangLine.min_score.desc().nullslast()).offset((page - 1) * size).limit(size).all()
        college_ids = list(set(t.college_id for t in lines if t.college_id))
        batch_ids = list(set(t.batch_id for t in lines if t.batch_id))
        college_websites = {}
        if college_ids:
            colleges = build_name_map(db, College, college_ids)
            college_websites = {c.id: c.website for c in db.query(College).filter(College.id.in_(college_ids)).all()}
        else:
            colleges = {}
        if batch_ids:
            batches = build_name_map(db, Batch, batch_ids)
        else:
            batches = {}
        # Pre-compute enrollment_count fallback for rows that need it (batch query)
        from sqlalchemy import func, or_, and_
        enrollment_fallback = {}
        missing_keys = set()
        for t in lines:
            if t.enrollment_count is not None:
                continue
            key = (t.college_id, t.year, t.batch_id, t.student_category)
            missing_keys.add(key)
        if missing_keys:
            # Batch: collect distinct (college_id, year, batch_id) sets
            distinct_keys = {(k[0], k[1], k[2]) for k in missing_keys}
            conditions = [
                and_(
                    MajorScoreLine.college_id == cid,
                    MajorScoreLine.year == yr,
                    MajorScoreLine.batch_id == bid,
                )
                for cid, yr, bid in distinct_keys
            ]
            if conditions:
                batch_q = db.query(
                    MajorScoreLine.college_id, MajorScoreLine.year,
                    MajorScoreLine.batch_id, MajorScoreLine.student_category,
                    func.sum(MajorScoreLine.enrollment_count),
                ).filter(
                    MajorScoreLine.enrollment_count.isnot(None),
                    or_(*conditions),
                ).group_by(
                    MajorScoreLine.college_id, MajorScoreLine.year,
                    MajorScoreLine.batch_id, MajorScoreLine.student_category,
                )
                for row in batch_q.all():
                    key = (row[0], row[1], row[2], row[3])
                    val = row[4]
                    enrollment_fallback[key] = int(val) if val else None
        rank_lookup = {}
        for cat in ['理工', '文史']:
            segs = db.query(ScoreRankSegment).filter(
                ScoreRankSegment.year == year,
                ScoreRankSegment.province_id == province_id,
                ScoreRankSegment.category == cat,
            ).order_by(ScoreRankSegment.score.desc()).all()
            if segs:
                lookup = {}
                for s in segs:
                    if s.score not in lookup:
                        lookup[s.score] = s.cumulative
                rank_lookup[cat] = lookup
            else:
                rank_lookup[cat] = {}
    finally:
        db.close()

    rows = []
    for t in lines:
        cat = norm_cat(t.student_category or category or '')
        look = rank_lookup.get(cat, {})
        r_min = None
        r_max = None
        if t.min_score is not None:
            for score in sorted(look.keys(), reverse=True):
                if t.min_score >= score:
                    r_min = look[score]
                    break
        if t.max_score is not None:
            for score in sorted(look.keys(), reverse=True):
                if t.max_score >= score:
                    r_max = look[score]
                    break
        best_rank = r_max if r_max is not None else (t.min_rank if t.min_rank and t.min_rank > 0 else None)
        worst_rank = r_min
        rows.append({
            "id": t.id, "year": t.year,
            "college_id": t.college_id, "college_name": colleges.get(t.college_id, f"#{t.college_id}"),
            "college_website": college_websites.get(t.college_id) or "",
            "batch_id": t.batch_id, "batch_name": batches.get(t.batch_id, f"#{t.batch_id}"),
            "category": t.student_category,
            "min_score": t.min_score, "min_rank": worst_rank,
            "max_score": t.max_score, "max_rank": best_rank,
            "avg_score": t.avg_score,
            "enrollment_count": t.enrollment_count if t.enrollment_count is not None else enrollment_fallback.get((t.college_id, t.year, t.batch_id, t.student_category)),
            "source_url": t.source_url or "",
        })
    
    return {"total": total, "page": page, "size": size, "rows": rows}


# ── 专业分数线 ──

@app.get("/major-score-lines")
async def get_major_score_lines(
    year: int = Query(...),
    province_id: int = DEFAULT_PROVINCE_ID,
    college_id: Optional[int] = None,
    major_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    category: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
):
    db = SessionLocal()
    try:
        q = db.query(MajorScoreLine).filter(
            MajorScoreLine.year == year,
            MajorScoreLine.province_id == province_id,
        )
        if college_id:
            q = q.filter(MajorScoreLine.college_id == college_id)
        if major_id:
            q = q.filter(MajorScoreLine.major_id == major_id)
        if batch_id:
            q = q.filter(MajorScoreLine.batch_id == batch_id)
        if category:
            q = match_cat(q, MajorScoreLine.student_category, category)
        total = q.count()
        lines = q.offset((page - 1) * size).limit(size).all()
        major_ids = list(set(m.major_id for m in lines if m.major_id))
        batch_ids = list(set(m.batch_id for m in lines if m.batch_id))
        majors = {}
        batches = {}
        if major_ids:
            for ma in db.query(Major).filter(Major.id.in_(major_ids)).all():
                majors[ma.id] = ma.name
        if batch_ids:
            for b in db.query(Batch).filter(Batch.id.in_(batch_ids)).all():
                batches[b.id] = b.name
        # 从一分一段表换算 rank（当数据库中没有 rank 值时）
        rank_cache = {}
        for m in lines:
            for score_val in (m.min_score, m.max_score):
                if score_val is not None and m.student_category:
                    key = (m.year, norm_cat(m.student_category), int(score_val))
                    if key not in rank_cache:
                        seg = db.query(ScoreRankSegment).filter(
                            ScoreRankSegment.year == m.year,
                            ScoreRankSegment.province_id == m.province_id,
                            ScoreRankSegment.category == norm_cat(m.student_category),
                            ScoreRankSegment.score >= int(score_val),
                        ).order_by(ScoreRankSegment.score.asc()).first()
                        rank_cache[key] = seg.cumulative if seg else None
    finally:
        db.close()
    return {"total": total, "page": page, "size": size, "rows": [
        {
            "id": m.id, "year": m.year, "college_id": m.college_id,
            "major_id": m.major_id, "major_name": majors.get(m.major_id, f"#{m.major_id}"),
            "batch_id": m.batch_id, "batch_name": batches.get(m.batch_id, f"#{m.batch_id}"),
            "category": m.student_category,
            "min_score": m.min_score,
            "min_rank": m.min_rank if m.min_rank is not None else (rank_cache.get((m.year, norm_cat(m.student_category), int(m.min_score))) if m.min_score is not None and m.student_category else None),
            "max_score": m.max_score,
            "max_rank": rank_cache.get((m.year, norm_cat(m.student_category), int(m.max_score))) if m.max_score is not None and m.student_category else None,
            "avg_score": m.avg_score, "enrollment_count": m.enrollment_count,
        }
        for m in lines
    ]}


# ── 征集志愿 ──

@app.get("/supplementary/category-values")
async def get_supplementary_categories(year: int = Query(...), province_id: int = DEFAULT_PROVINCE_ID):
    """返回征集志愿表中所有 distinct 科类值及其计数"""
    db = SessionLocal()
    try:
        from sqlalchemy import func
        rows = db.query(
            SupplementaryRecruitment.student_category,
            func.count(SupplementaryRecruitment.id)
        ).filter(
            SupplementaryRecruitment.year == year,
            SupplementaryRecruitment.province_id == province_id,
            SupplementaryRecruitment.student_category.isnot(None),
        ).group_by(SupplementaryRecruitment.student_category).order_by(
            func.count(SupplementaryRecruitment.id).desc()
        ).all()
    finally:
        db.close()
    return [{"value": r[0], "count": r[1]} for r in rows]


@app.get("/supplementary")
async def get_supplementary(
    year: int = Query(...),
    province_id: int = DEFAULT_PROVINCE_ID,
    college_id: Optional[int] = None,
    college_name: Optional[str] = None,
    batch_id: Optional[int] = None,
    round_number: Optional[int] = None,
    category: Optional[str] = None,
    category_detail: Optional[str] = None,
    location: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1, le=200),
):
    db = SessionLocal()
    try:
        q = db.query(SupplementaryRecruitment).filter(
            SupplementaryRecruitment.year == year,
            SupplementaryRecruitment.province_id == province_id,
        )
        if college_id:
            q = q.filter(SupplementaryRecruitment.college_id == college_id)
        if college_name:
            matching = db.query(College.id).filter(College.name.like(f"%{college_name}%")).all()
            ids = [r[0] for r in matching]
            if ids:
                q = q.filter(SupplementaryRecruitment.college_id.in_(ids))
            else:
                q = q.filter(False)
        if batch_id:
            q = q.filter(SupplementaryRecruitment.batch_id == batch_id)
        if round_number:
            q = q.filter(SupplementaryRecruitment.round_number == round_number)
        if category:
            q = match_cat(q, SupplementaryRecruitment.student_category, category)
        if category_detail:
            q = q.filter(SupplementaryRecruitment.student_category.like(f"%{category_detail}%"))
        if location:
            matching_ids = matching_college_ids(db, College, location)
            if matching_ids:
                q = q.filter(SupplementaryRecruitment.college_id.in_(matching_ids))
            else:
                q = q.filter(False)
        total = q.count()
        items = q.offset((page - 1) * size).limit(size).all()
        college_ids = list(set(s.college_id for s in items if s.college_id))
        major_ids = list(set(s.major_id for s in items if s.major_id))
        batch_ids = list(set(s.batch_id for s in items if s.batch_id))
        college_websites = {}
        if college_ids:
            colleges = build_name_map(db, College, college_ids)
            college_websites = {c.id: c.website for c in db.query(College).filter(College.id.in_(college_ids)).all()}
        else:
            colleges = {}
        if major_ids:
            majors = build_name_map(db, Major, major_ids)
        else:
            majors = {}
        if batch_ids:
            batches = build_name_map(db, Batch, batch_ids)
        else:
            batches = {}
    finally:
        db.close()
    rows = [
        {
            "id": s.id, "year": s.year,
            "college_id": s.college_id, "college_name": colleges.get(s.college_id, f"#{s.college_id}"),
            "college_website": college_websites.get(s.college_id) or "",
            "major_id": s.major_id or 0, "major_name": majors.get(s.major_id) if s.major_id else "—",
            "batch_id": s.batch_id, "batch_name": batches.get(s.batch_id, f"#{s.batch_id}"),
            "category": s.student_category, "round": s.round_number,
            "vacancy_count": s.vacancy_count, "score_requirement": s.score_requirement,
            "announcement_date": str(s.announcement_date),
            "source_url": s.source_url or "",
        }
        for s in items
    ]
    return {"total": total, "page": page, "size": size, "rows": rows}


# ── 志愿验证 ──

@app.post("/plans/validate")
async def validate_plan(req: PlanValidateRequest):
    engine = AdmissionEngine(rules=[], historical_data=[])
    result = engine.validate_plan(req.choices)
    return result.model_dump()


# ── 录取模拟 (使用数据库中的真实投档线) ──

@app.post("/plans/simulate")
async def simulate_admission(req: PredictionRequest):
    db = SessionLocal()
    try:
        target_year = req.target_year or (max(req.years) + 1 if req.years else 2026)
        category = req.category or "理工"

        major_match_cache = {}
        if req.subjects:
            user_subs = set(req.subjects)
            choice_cids = list(set(c.get("college_id") for c in req.choices) - {None})
            choice_mids = list(set(c.get("major_id") for c in req.choices) - {None})
            # Only query majors referenced by the user's choices
            majors_req = {}
            if choice_mids:
                for m in db.query(Major).filter(Major.id.in_(choice_mids)).all():
                    majors_req[m.id] = m.subject_requirements
            plan_years = list(set(req.years + [target_year]))
            if choice_cids:
                plans = db.query(EnrollmentPlan).filter(
                    EnrollmentPlan.college_id.in_(choice_cids),
                    EnrollmentPlan.year.in_(plan_years),
                ).all()
                for p in plans:
                    reqs = resolve_requirements(p.subject_requirements, majors_req.get(p.major_id))
                    key = (p.college_id, p.major_id)
                    major_match_cache[key] = match_subjects(reqs, user_subs) == "full"
            # Fallback: majors without an enrollment plan row
            for cid in choice_cids:
                for mid in choice_mids:
                    if (cid, mid) not in major_match_cache and mid:
                        reqs = resolve_requirements(None, majors_req.get(mid))
                        major_match_cache[(cid, mid)] = match_subjects(reqs, user_subs) == "full"

        # Load all colleges for the choices
        choice_ids = list(set(c.get("college_id") for c in req.choices))
        colleges = db.query(College).filter(College.id.in_(choice_ids)).all()
        college_list = [
            {"id": c.id, "name": c.name, "level": c.level, "location": c.location,
             "nature": c.nature}
            for c in colleges
        ]

        if req.location and college_list:
            cities = PROVINCE_CITIES.get(req.location, [req.location])
            city_filters = [c["id"] for c in college_list
                          if any(city in (c.get("location") or "") for city in cities)]
            college_list = [c for c in college_list if c["id"] in city_filters]

        if not college_list:
            return {"simulation_results": [], "final_admission": None, "analysis": {},
                    "data_info": {"error": "未找到匹配院校"}}

        predictions = get_predictor().predict_all(college_list, target_year, category, req.province_id,
                                                    bias_attributor=get_bias_corrector())

        rules = [
            AdmissionRule(
                province_id=req.province_id,
                year=target_year,
                batch="普通批",
                admission_type="普通批",
                admission_mode="平行志愿",
                sorting_criteria="位次",
            )
        ]

        historical = [
            {"college_id": cid, "batch_id": 0,
             "year": target_year, "rank": pred["predicted_min_rank"], "score": None}
            for cid, pred in predictions.items()
        ]

        data_info = {
            "target_year": target_year,
            "reference_years": req.years,
            "predicted_colleges": len(predictions),
            "user_rank": req.user_rank,
            "user_score": req.user_score,
        }
        # Compute rank density for 级差 conversion (score→rank)
        rank_density = None
        if req.major_differentials:
            segments = db.query(ScoreRankSegment).filter(
                ScoreRankSegment.year == target_year,
                ScoreRankSegment.province_id == req.province_id,
            )
            if category:
                segments = match_cat(segments, ScoreRankSegment.category, category)
            segments = segments.order_by(ScoreRankSegment.score.desc()).all()
            if segments and len(segments) > 1:
                total_rank_range = segments[0].cumulative - segments[-1].cumulative
                total_score_range = segments[0].score - segments[-1].score
                if total_score_range > 0:
                    rank_density = total_rank_range // total_score_range
    finally:
        db.close()

    engine = AdmissionEngine(
        rules=rules,
        historical_data=historical,
        current_user_rank=req.user_rank,
        rank_density=rank_density,
    )
    # Apply 级差 if specified
    if req.major_differentials and rules:
        rules[0].major_differentials = req.major_differentials
    result = engine.simulate_admission(req.choices)

    # 选科匹配后处理：对不匹配的志愿降低概率
    if req.subjects:
        user_subs = set(req.subjects)
        for sim in result.simulation_results:
            choice = next((c for c in req.choices if c.get("order") == sim.order), None)
            if not choice:
                continue
            cid = choice.get("college_id", 0)
            mid = choice.get("major_id", 0)
            matched = major_match_cache.get((cid, mid), True)
            if not matched:
                sim.probability = 0.001
                sim.strategy_label = "选科不匹配"
                sim.admitted = False
        result.final_admission = next(
            (r for r in result.simulation_results if r.admitted), None
        )

    out = result.model_dump()
    out["data_info"] = data_info
    return out


# ── 方案管理 CRUD ──

from datetime import datetime, timezone as _tz

@app.post("/plans")
async def create_plan(req: PlanCreateRequest):
    db = SessionLocal()
    try:
        plan = UserPlan(
            user_id=req.user_id,
            plan_name=req.plan_name,
            province_id=req.province_id,
            year=req.year,
            choices=req.choices,
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)
        return {"id": plan.id, "plan_name": plan.plan_name, "choice_count": len(req.choices), "created_at": plan.created_at.isoformat()}
    finally:
        db.close()

@app.get("/plans")
async def list_plans(user_id: str = "default"):
    db = SessionLocal()
    try:
        plans = db.query(UserPlan).filter(UserPlan.user_id == user_id).order_by(UserPlan.updated_at.desc()).all()
        return [
            {"id": p.id, "plan_name": p.plan_name, "year": p.year,
             "choice_count": len(p.choices), "created_at": str(p.created_at)[:19]}
            for p in plans
        ]
    finally:
        db.close()

@app.get("/plans/{plan_id}")
async def get_plan(plan_id: int):
    db = SessionLocal()
    try:
        plan = db.query(UserPlan).filter(UserPlan.id == plan_id).first()
        if not plan:
            raise HTTPException(status_code=404, detail="方案不存在")
        return {"id": plan.id, "plan_name": plan.plan_name, "province_id": plan.province_id,
                "year": plan.year, "choices": plan.choices,
                "created_at": str(plan.created_at)[:19], "updated_at": str(plan.updated_at)[:19]}
    finally:
        db.close()

@app.put("/plans/{plan_id}")
async def update_plan(plan_id: int, req: PlanUpdateRequest):
    db = SessionLocal()
    try:
        plan = db.query(UserPlan).filter(UserPlan.id == plan_id).first()
        if not plan:
            raise HTTPException(status_code=404, detail="方案不存在")
        if req.plan_name is not None:
            plan.plan_name = req.plan_name
        if req.choices is not None:
            plan.choices = req.choices
        plan.updated_at = datetime.now(_tz.utc)
        db.commit()
        return {"status": "ok"}
    finally:
        db.close()

@app.delete("/plans/{plan_id}")
async def delete_plan(plan_id: int):
    db = SessionLocal()
    try:
        plan = db.query(UserPlan).filter(UserPlan.id == plan_id).first()
        if not plan:
            raise HTTPException(status_code=404, detail="方案不存在")
        db.delete(plan)
        db.commit()
        return {"status": "deleted"}
    finally:
        db.close()


# ── 方案对比 ──

from backend.analysis.plan_scorer import compare_plan_scores

@app.post("/plans/compare")
async def compare_plans(req: PlanCompareRequest):
    db = SessionLocal()
    try:
        plan_a = db.query(UserPlan).filter(UserPlan.id == req.plan_id_a).first()
        plan_b = db.query(UserPlan).filter(UserPlan.id == req.plan_id_b).first()
        if not plan_a or not plan_b:
            raise HTTPException(status_code=404, detail="方案不存在")

        def _analyze_plan(plan, user_rank):
            choices = plan.choices or []
            cids = list(set(c.get("college_id") for c in choices))
            colleges = db.query(College).filter(College.id.in_(cids)).all() if cids else []
            cmap = {c.id: c for c in colleges}
            items = []
            for c in choices:
                col = cmap.get(c.get("college_id"))
                info = {"name": col.name, "level": col.level, "location": col.location} if col else {}
                # Compute probability if rank available
                cid = c.get("college_id")
                lines = db.query(ToudangLine).filter(
                    ToudangLine.college_id == cid, ToudangLine.province_id == req.province_id
                )
                lines = match_cat(lines, ToudangLine.student_category, req.category).all()
                ranks = [l.min_rank for l in lines if l.min_rank]
                prob = calculate_probability(user_rank, ranks) if ranks and user_rank else 0.5
                items.append({**c, **info, "probability": prob})
            return {"id": plan.id, "plan_name": plan.plan_name, "choices": items}

        user_rank = req.user_rank
        result_a = _analyze_plan(plan_a, user_rank)
        result_b = _analyze_plan(plan_b, user_rank)

        cids_a = {c.get("college_id") for c in plan_a.choices}
        cids_b = {c.get("college_id") for c in plan_b.choices}
        overlap = list(cids_a & cids_b)
        unique_a = list(cids_a - cids_b)
        unique_b = list(cids_b - cids_a)

        # Scoring
        scoring = compare_plan_scores(
            result_a["choices"], result_b["choices"],
            user_rank=user_rank, category=req.category,
        )

        return {
            "plans": [result_a, result_b],
            "differences": {
                "overlap_colleges": overlap,
                "unique_to_a": unique_a,
                "unique_to_b": unique_b,
                "overlap_count": len(overlap),
                "total_a": len(plan_a.choices),
                "total_b": len(plan_b.choices),
            },
            "scoring": scoring,
        }
    finally:
        db.close()


# ── 学校权衡分析 ──

@app.post("/analysis/tradeoff")
async def analyze_tradeoff(req: TradeoffRequest):
    """比较两个院校+专业组合的各项指标."""
    db = SessionLocal()
    try:
        cat = norm_cat(req.category)
        # College info
        col_a = db.query(College).filter(College.id == req.college_id_a).first()
        col_b = db.query(College).filter(College.id == req.college_id_b).first()
        if not col_a or not col_b:
            raise HTTPException(status_code=404, detail="院校不存在")

        # Major info
        maj_a = db.query(Major).filter(Major.id == req.major_id_a).first()
        maj_b = db.query(Major).filter(Major.id == req.major_id_b).first()

        # Historical cutoff ranks for probability
        lines_a = db.query(ToudangLine).filter(
            ToudangLine.college_id == req.college_id_a,
        )
        lines_a = match_cat(lines_a, ToudangLine.student_category, req.category).all()
        lines_b = db.query(ToudangLine).filter(
            ToudangLine.college_id == req.college_id_b,
        )
        lines_b = match_cat(lines_b, ToudangLine.student_category, req.category).all()
        ranks_a = [l.min_rank for l in lines_a if l.min_rank]
        ranks_b = [l.min_rank for l in lines_b if l.min_rank]
        prob_a = calculate_probability(req.user_rank, ranks_a) if ranks_a else 0.5
        prob_b = calculate_probability(req.user_rank, ranks_b) if ranks_b else 0.5

        # Major rankings
        rank_a = db.query(MajorRanking).filter(
            MajorRanking.college_id == req.college_id_a,
            MajorRanking.major_id == req.major_id_a,
        ).first()
        rank_b = db.query(MajorRanking).filter(
            MajorRanking.college_id == req.college_id_b,
            MajorRanking.major_id == req.major_id_b,
        ).first()

        # Employment data
        emp_a = db.query(MajorEmployment).filter(
            MajorEmployment.college_id == req.college_id_a,
            MajorEmployment.major_id == req.major_id_a,
        ).order_by(MajorEmployment.year.desc()).first()
        emp_b = db.query(MajorEmployment).filter(
            MajorEmployment.college_id == req.college_id_b,
            MajorEmployment.major_id == req.major_id_b,
        ).order_by(MajorEmployment.year.desc()).first()

        return {
            "option_a": {
                "college": {"id": col_a.id, "name": col_a.name, "level": col_a.level, "location": col_a.location},
                "major": {"id": maj_a.id, "name": maj_a.name} if maj_a else None,
                "probability": round(prob_a, 4),
                "ranking": {"grade": rank_a.grade, "rank_national": rank_a.rank_national, "score": rank_a.score} if rank_a else None,
                "employment": {"rate": emp_a.employment_rate, "salary": emp_a.avg_salary, "study_rate": emp_a.further_study_rate} if emp_a else None,
            },
            "option_b": {
                "college": {"id": col_b.id, "name": col_b.name, "level": col_b.level, "location": col_b.location},
                "major": {"id": maj_b.id, "name": maj_b.name} if maj_b else None,
                "probability": round(prob_b, 4),
                "ranking": {"grade": rank_b.grade, "rank_national": rank_b.rank_national, "score": rank_b.score} if rank_b else None,
                "employment": {"rate": emp_b.employment_rate, "salary": emp_b.avg_salary, "study_rate": emp_b.further_study_rate} if emp_b else None,
            },
        }
    finally:
        db.close()


# ── 专业热度趋势 ──

@app.get("/majors/hotness")
async def get_major_hotness(year: int = 2025, category: str = "理工", province_id: int = DEFAULT_PROVINCE_ID, top_n: int = 30):
    db = SessionLocal()
    try:
        cat = norm_cat(category)
        current = db.query(
            MajorScoreLine.major_id, MajorScoreLine.college_id,
            func.avg(MajorScoreLine.min_rank).label("avg_rank"),
            func.min(MajorScoreLine.min_rank).label("min_rank"),
        ).filter(
            MajorScoreLine.year == year,
            MajorScoreLine.province_id == province_id,
        )
        if cat:
            current = current.filter(MajorScoreLine.student_category.in_(CATEGORY_GROUPS.get(cat, [cat])))
        current = current.group_by(MajorScoreLine.major_id, MajorScoreLine.college_id).all()

        prev_year = year - 1
        previous = db.query(
            MajorScoreLine.major_id, MajorScoreLine.college_id,
            func.avg(MajorScoreLine.min_rank).label("avg_rank"),
        ).filter(
            MajorScoreLine.year == prev_year,
            MajorScoreLine.province_id == province_id,
        )
        if cat:
            previous = previous.filter(MajorScoreLine.student_category.in_(CATEGORY_GROUPS.get(cat, [cat])))
        previous = previous.group_by(MajorScoreLine.major_id, MajorScoreLine.college_id).all()

        prev_map = {(r.major_id, r.college_id): r.avg_rank for r in previous}

        major_ids = list(set(r.major_id for r in current))
        majors = db.query(Major).filter(Major.id.in_(major_ids)).all() if major_ids else []
        major_name_map = {m.id: m.name for m in majors}

        rows = []
        for r in current:
            prev_avg = prev_map.get((r.major_id, r.college_id))
            diff = None
            trend = "数据不足"
            if prev_avg and r.avg_rank:
                diff = prev_avg - r.avg_rank  # positive = rank improved = hotter
                if diff > 0:
                    trend = "上升"
                elif diff < 0:
                    trend = "下降"
                else:
                    trend = "稳定"
            rows.append({
                "major_id": r.major_id,
                "major_name": major_name_map.get(r.major_id, f"#{r.major_id}"),
                "college_id": r.college_id,
                "current_avg_rank": round(r.avg_rank) if r.avg_rank else None,
                "prev_avg_rank": round(prev_avg) if prev_avg else None,
                "rank_change": round(diff) if diff else None,
                "min_rank": r.min_rank,
                "trend": trend,
            })

        # Sort: hottest first (biggest positive change)
        rows.sort(key=lambda x: -(x["rank_change"] or 0))
        return {"rows": rows[:top_n], "total": len(rows)}
    finally:
        db.close()


# ── 位次分析 ──

@app.get("/predictions/{province_id}/{year}/rank-analysis")
async def get_rank_analysis(province_id: int, year: int, category: str = "理工"):
    db = SessionLocal()
    try:
        cat = norm_cat(category)
        segments = db.query(ScoreRankSegment).filter(
            ScoreRankSegment.year == year,
            ScoreRankSegment.province_id == province_id,
            ScoreRankSegment.category == cat,
        ).order_by(ScoreRankSegment.score.desc()).all()
        
        score_segments = [
            {"score": s.score, "count": s.count, "cumulative": s.cumulative}
            for s in segments
        ]
        
        q = db.query(ToudangLine).filter(
            ToudangLine.year == year,
            ToudangLine.province_id == province_id,
        )
        q = match_cat(q, ToudangLine.student_category, category)
        lines = q.all()
        
        ranks = [t.min_rank for t in lines if t.min_rank]
        max_rank = max(ranks) if ranks else 0
        
        college_ranges = []
        if ranks:
            for lo, hi in get_rank_buckets(max_rank):
                count = sum(1 for r in ranks if lo <= r <= hi)
                if count > 0:
                    college_ranges.append({"rank_range": f"{lo}-{hi}", "colleges_count": count})
        
        total_candidates = segments[-1].cumulative if segments else 0
        max_score = segments[0].score if segments else 0
    finally:
        db.close()
    
    seg_source = f'一分一段_{year}_{category}'
    if not resolve_source_file(seg_source):
        seg_source = None
    
    return {
        "province_id": province_id,
        "year": year,
        "category": category,
        "total_candidates": total_candidates,
        "max_score": max_score,
        "source_tag": seg_source,
        "college_rank_distribution": college_ranges,
        "score_segments": score_segments,
        "analysis": analyze_rank_distribution(
            [{"min_rank": t.min_rank, "min_score": t.min_score, "college_id": t.college_id} for t in lines]
        ) if lines else [],
    }


# ── 院校趋势分析（投档线+专业分数线）──

def _calc_plan_trend(cnt: dict) -> str:
    ys = sorted(k for k in cnt if cnt[k] is not None)
    if len(ys) < 2: return "数据不足"
    f, l = cnt[ys[0]], cnt[ys[-1]]
    return "扩招" if l > f else "缩招" if l < f else "稳定"

@app.get("/analysis/trends/{college_id}")
async def get_college_trends(
    college_id: int,
    province_id: int = DEFAULT_PROVINCE_ID,
    major_id: Optional[int] = Query(None),
    batch_ids: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
):
    db = SessionLocal()
    try:
        college = db.query(College).filter(College.id == college_id).first()
        if not college:
            raise HTTPException(status_code=404, detail="院校不存在")

        all_toudang = db.query(ToudangLine).filter(
            ToudangLine.college_id == college_id,
            ToudangLine.province_id == province_id,
        ).all()
        avail_batch_ids = set(t.batch_id for t in all_toudang if t.batch_id)
        avail_categories = set(t.student_category for t in all_toudang if t.student_category)

        toudang = all_toudang
        if batch_ids:
            ids = [int(x) for x in batch_ids.split(",")]
            toudang = [t for t in toudang if t.batch_id in ids]
        if category:
            toudang = [t for t in toudang if t.student_category == category]

        major_scores_q = db.query(MajorScoreLine).filter(
            MajorScoreLine.college_id == college_id,
            MajorScoreLine.province_id == province_id,
        )
        if major_id:
            major_scores_q = major_scores_q.filter(MajorScoreLine.major_id == major_id)
        major_scores = major_scores_q.all()

        # 招生计划
        plans_q = db.query(EnrollmentPlan).filter(
            EnrollmentPlan.college_id == college_id,
            EnrollmentPlan.province_id == province_id,
        )
        if batch_ids:
            plans_q = plans_q.filter(EnrollmentPlan.batch_id.in_(ids))
        plans = plans_q.all()
        plan_years = sorted(set(p.year for p in plans))
        plan_counts = {y: sum(p.planned_count or 0 for p in plans if p.year == y) for y in plan_years}

        # 按批次分组招生计划
        plan_by_batch = {}
        if batch_ids:
            batch_map_local = {b.id: b.name for b in db.query(Batch).filter(Batch.id.in_(ids)).all()}
            for bid in ids:
                batch_plans = [p for p in plans if p.batch_id == bid]
                cnt = {}
                for p in batch_plans:
                    cnt[p.year] = cnt.get(p.year, 0) + (p.planned_count or 0)
                if cnt:
                    plan_by_batch[batch_map_local.get(bid, f"#{bid}")] = cnt

        major_ids = list(set(m.major_id for m in major_scores if m.major_id))
        all_majors = {}
        if major_ids:
            for ma in db.query(Major).filter(Major.id.in_(major_ids)).all():
                all_majors[ma.id] = ma.name

        # 可用批次名称
        batch_map = {}
        if avail_batch_ids:
            for b in db.query(Batch).filter(Batch.id.in_(list(avail_batch_ids))).all():
                batch_map[b.id] = b.name
    finally:
        db.close()

    toudang_data = [
        {"year": t.year, "min_score": t.min_score, "min_rank": t.min_rank,
         "max_score": t.max_score, "avg_score": t.avg_score}
        for t in toudang
    ]
    major_data = [
        {"year": m.year, "min_score": m.min_score, "min_rank": m.min_rank,
         "max_score": m.max_score, "avg_score": m.avg_score}
        for m in major_scores
    ]

    result = analyze_college_full(college_id, college.name, toudang_data, major_data)
    result["majors"] = all_majors
    result["available_batches"] = [{"id": bid, "name": batch_map.get(bid, f"#{bid}")} for bid in sorted(avail_batch_ids)]
    result["available_categories"] = sorted(avail_categories)
    # Per-category breakdown
    from collections import defaultdict
    plan_by_category = defaultdict(lambda: {})
    for p in plans:
        cat = p.student_category or "其他"
        plan_by_category[cat][p.year] = plan_by_category[cat].get(p.year, 0) + (p.planned_count or 0)
    by_category = [
        {"student_category": cat, "yearly_counts": cnt, "trend": _calc_plan_trend(cnt)}
        for cat, cnt in sorted(plan_by_category.items())
    ]

    result["enrollment_plan"] = {
        "years": plan_years, "yearly_counts": plan_counts,
        "trend": _calc_plan_trend(plan_counts),
        "by_batch": plan_by_batch,
        "by_category": by_category,
    }

    if major_id and major_scores:
        major_lines = sorted(major_data, key=lambda x: x["year"])
        years = sorted(set(m["year"] for m in major_lines))
        yearly_scores = []
        yearly_ranks = []
        for y in years:
            group = [m for m in major_lines if m["year"] == y]
            scores = [g["min_score"] for g in group if g.get("min_score") is not None]
            ranks = [g["min_rank"] for g in group if g.get("min_rank")]
            yearly_scores.append(round(sum(scores) / len(scores), 1) if scores else None)
            yearly_ranks.append(round(sum(ranks) / len(ranks)) if ranks else None)
        result["major_trend_detail"] = {
            "major_id": major_id,
            "major_name": all_majors.get(major_id, f"#{major_id}"),
            "years": years,
            "yearly_score": yearly_scores,
            "yearly_rank": yearly_ranks,
        }

    return result


# ── 招生计划趋势 ──

@app.get("/analysis/trends/{college_id}/plans")
async def get_college_plan_trends(
    college_id: int,
    province_id: int = DEFAULT_PROVINCE_ID,
    batch_ids: Optional[str] = Query(None),
):
    db = SessionLocal()
    try:
        q = db.query(EnrollmentPlan).filter(
            EnrollmentPlan.college_id == college_id,
            EnrollmentPlan.province_id == province_id,
        )
        if batch_ids:
            ids = [int(x) for x in batch_ids.split(",")]
            q = q.filter(EnrollmentPlan.batch_id.in_(ids))
        plans = q.all()

        years = sorted(set(p.year for p in plans))
        batch_ids_present = set(p.batch_id for p in plans if p.batch_id)
        batch_names = {}
        if batch_ids_present:
            for b in db.query(Batch).filter(Batch.id.in_(list(batch_ids_present))).all():
                batch_names[b.id] = b.name

        # 按批次×年份汇总
        by_batch = {}
        for bid in batch_ids_present:
            name = batch_names.get(bid, f"#{bid}")
            cnt = {}
            for p in plans:
                if p.batch_id == bid:
                    cnt[p.year] = cnt.get(p.year, 0) + (p.planned_count or 0)
            by_batch[name] = {"yearly_counts": cnt, "trend": _calc_plan_trend(cnt)}

        # 院校汇总
        total = {}
        for p in plans:
            total[p.year] = total.get(p.year, 0) + (p.planned_count or 0)

        # 按专业×年份汇总
        by_major = {}
        major_ids_set = set(p.major_id for p in plans if p.major_id and p.major_id != 0)
        if major_ids_set:
            major_names = {}
            for m in db.query(Major).filter(Major.id.in_(list(major_ids_set))).all():
                major_names[m.id] = m.name
            for mid in major_ids_set:
                name = major_names.get(mid, f"#{mid}")
                cnt = {}
                for p in plans:
                    if p.major_id == mid:
                        cnt[p.year] = cnt.get(p.year, 0) + (p.planned_count or 0)
                if cnt:
                    by_major[name] = {"yearly_counts": cnt, "trend": _calc_plan_trend(cnt)}

        # 按科类×年份汇总
        from collections import defaultdict
        by_category = defaultdict(lambda: {})
        for p in plans:
            cat = p.student_category or "其他"
            by_category[cat][p.year] = by_category[cat].get(p.year, 0) + (p.planned_count or 0)
        by_category_out = [
            {"student_category": cat, "yearly_counts": dict(cnt), "trend": _calc_plan_trend(cnt)}
            for cat, cnt in sorted(by_category.items())
        ]

        return {
            "college_id": college_id,
            "years": years,
            "total": total,
            "trend": _calc_plan_trend(total),
            "by_batch": by_batch,
            "by_major": by_major,
            "by_category": by_category_out,
        }
    finally:
        db.close()


# ── 学习引擎端点 ──

# ── 位次⇄分数转换 ──

@app.get("/convert")
async def convert_rank_score(
    rank: Optional[int] = Query(None, ge=1),
    score: Optional[float] = Query(None, ge=0),
    year: int = Query(2024),
    category: str = "理工",
):
    """分数↔位次转换，基于一分一段表（ScoreRankSegment）"""
    db = SessionLocal()
    try:
        segs = db.query(ScoreRankSegment).filter(
            ScoreRankSegment.year == year,
            ScoreRankSegment.category == norm_cat(category),
        ).order_by(ScoreRankSegment.score.desc()).all()
    finally:
        db.close()

    if not segs:
        return {"rank": None, "score": None, "has_data": False, "message": f"{year}年{category}类暂无一分一段表数据"}

    # Build lookup: score -> cumulative(rank)
    scores_arr = [s.score for s in segs]
    ranks_arr = [s.cumulative for s in segs]

    if rank is not None:
        # rank → score: find closest rank → score
        # ranks are ascending with scores descending (score高=rank小)
        # Since ranks_arr increases as score decreases, interpolate
        for i, r in enumerate(ranks_arr):
            if rank <= r:
                if i == 0:
                    est_score = scores_arr[0]
                else:
                    # interpolate between (i-1) and i
                    r_lo, r_hi = ranks_arr[i-1], ranks_arr[i]
                    s_lo, s_hi = scores_arr[i-1], scores_arr[i]
                    ratio = (rank - r_lo) / max(r_hi - r_lo, 1)
                    est_score = round(s_lo + ratio * (s_hi - s_lo), 1)
                return {"rank": rank, "score": est_score, "has_data": True}
        # rank > all → extrapolate using last segment slope (ensures rank↔score symmetry)
        if len(scores_arr) >= 2 and ranks_arr[-1] != ranks_arr[-2]:
            slope = (scores_arr[-1] - scores_arr[-2]) / (ranks_arr[-1] - ranks_arr[-2])
        else:
            slope = -0.01
        est_score = round(scores_arr[-1] + (rank - ranks_arr[-1]) * slope, 1)
        return {"rank": rank, "score": max(est_score, 200), "has_data": True}

    if score is not None:
        # score → rank: find closest score
        for i, s in enumerate(scores_arr):
            if score >= s:
                if i == 0:
                    est_rank = ranks_arr[0]
                else:
                    s_lo, s_hi = scores_arr[i-1], scores_arr[i]
                    r_lo, r_hi = ranks_arr[i-1], ranks_arr[i]
                    ratio = (score - s_lo) / (s_hi - s_lo) if s_hi != s_lo else 0
                    est_rank = round(r_lo + ratio * (r_hi - r_lo))
                return {"rank": est_rank, "score": score, "has_data": True}
        # score < min segment → extrapolate using last segment slope
        if len(scores_arr) >= 2 and scores_arr[-1] != scores_arr[-2]:
            slope = (ranks_arr[-1] - ranks_arr[-2]) / (scores_arr[-1] - scores_arr[-2])
        else:
            slope = 200
        est_rank = round(ranks_arr[-1] + (scores_arr[-1] - score) * slope)
        return {"rank": est_rank, "score": score, "has_data": True}

    return {"rank": None, "score": None, "has_data": False}


# ── 冲稳保策略推荐 ──

@app.post("/analysis/recommend")
async def get_recommendation(req: RecommendRequest):
    db = SessionLocal()
    try:
        target_year = req.target_year or (max(req.years) + 1 if req.years else 2026)
        colleges = db.query(College).all()

        college_list = [
            {"id": c.id, "name": c.name, "level": c.level, "location": c.location,
             "nature": c.nature,
             "description": c.description, "featured_majors": c.featured_majors,
             "website": c.website}
            for c in colleges
        ]

        if req.locations:
            all_cities = []
            for loc in req.locations:
                expanded = PROVINCE_CITIES.get(loc, [loc])
                all_cities.extend(expanded)
            def _match_city(loc):
                if not loc: return False
                return any(c in loc for c in all_cities)
            college_list = [c for c in college_list if _match_city(c["location"])]

        if req.college_ids:
            id_set = set(req.college_ids)
            college_list = [c for c in college_list if c["id"] in id_set]

        if req.major_ids:
            ep_colleges = set(
                r[0] for r in db.query(EnrollmentPlan.college_id).filter(
                    EnrollmentPlan.major_id.in_(req.major_ids),
                    EnrollmentPlan.year.in_(req.years),
                ).distinct().all()
            )
            college_list = [c for c in college_list if c["id"] in ep_colleges]

        if req.natures and not req.college_ids:
            nature_set = set(req.natures)
            # 中外合作通过名称关键词匹配
            if "中外合作" in nature_set:
                nature_set.discard("中外合作")
                college_list = [c for c in college_list if "中外合作" in c["name"] or "国际" in c["name"]]
            if nature_set:
                college_list = [c for c in college_list if c.get("nature") in nature_set]

        if req.plan_types and not req.college_ids:
            valid = ("普通类","定向","少数民族","专项","预科","分校","师范","校企合作","无视力要求","不限色盲")
            name_filtered = [pt for pt in req.plan_types if pt in valid]
            for pt in name_filtered:
                if pt == "普通类":
                    college_list = [c for c in college_list if any(k in c.get("name","") for k in ["普通","本科"])]
                elif pt == "定向":
                    college_ids = [r[0] for r in db.query(EnrollmentPlan.college_id).join(Batch).filter(
                        Batch.name.like("%定向%"), EnrollmentPlan.year.in_(req.years),
                    ).distinct().all()]
                    college_list = [c for c in college_list if c["id"] in college_ids]
                elif pt == "少数民族":
                    college_list = [c for c in college_list if "民族" in c["name"]]
                elif pt == "专项":
                    college_ids = [r[0] for r in db.query(EnrollmentPlan.college_id).join(Batch).filter(
                        Batch.name.like("%专项%"), EnrollmentPlan.year.in_(req.years),
                    ).distinct().all()]
                    college_list = [c for c in college_list if c["id"] in college_ids]
                elif pt == "预科":
                    college_ids = [r[0] for r in db.query(EnrollmentPlan.college_id).join(Batch).filter(
                        Batch.name.like("%预科%"), EnrollmentPlan.year.in_(req.years),
                    ).distinct().all()]
                    college_list = [c for c in college_list if c["id"] in college_ids]
                elif pt == "分校":
                    college_list = [c for c in college_list if "分校" in c["name"] or "校区" in c["name"]]
                elif pt == "师范":
                    college_list = [c for c in college_list if "师范" in c["name"]]
                elif pt == "校企合作":
                    college_list = [c for c in college_list if "合作" in c["name"] or "校企" in c["name"]]
                # 无视力要求 / 不限色盲 — 预留，暂不实现过滤

        valid_cids = set(c["id"] for c in college_list)

        # 预过滤：用扩大范围后的参考年份位次裁剪 college_list（减少预测量）
        if req.reach_ratio is not None or req.safety_ratio is not None:
            REF_EXPAND = 0.1
            user_reach_ratio = req.reach_ratio if req.reach_ratio is not None else 0.0
            user_safety_ratio = req.safety_ratio if req.safety_ratio is not None else 999.0
            expanded_reach = max(round(req.user_rank * max(user_reach_ratio - REF_EXPAND, 0.05)), 0)
            expanded_safety = round(req.user_rank * (user_safety_ratio + REF_EXPAND))
            category_for_filter = req.category or "理工"
            cids_in_range = set()
            for ref_year in sorted(req.years, reverse=True):
                ref_q = db.query(ToudangLine).filter(
                    ToudangLine.year == ref_year,
                    ToudangLine.min_rank.isnot(None),
                    ToudangLine.min_rank.between(expanded_reach, expanded_safety),
                )
                ref_q = match_cat(ref_q, ToudangLine.student_category, category_for_filter)
                for td in ref_q.all():
                    cids_in_range.add(td.college_id)
                if cids_in_range:
                    break
            if cids_in_range:
                college_list = [c for c in college_list if c["id"] in cids_in_range]
                valid_cids = set(c["id"] for c in college_list)

        # Use CutoffPredictor to predict target year cutoffs
        category = req.category or "理工"
        predictions = get_predictor().predict_all(college_list, target_year, category, req.province_id,
                                                    bias_attributor=get_bias_corrector())

        # Build line list from predicted values
        line_list = [
            {"college_id": cid, "min_rank": pred["predicted_min_rank"],
             "min_score": None, "year": target_year,
             "confidence": pred.get("confidence", "mid"),
             "confidence_interval": pred.get("confidence_interval")}
            for cid, pred in predictions.items()
            if cid in valid_cids
        ]

        # 将用户填写的百分比转为位次阈值
        reach_max_rank = round(req.user_rank * req.reach_ratio) if req.reach_ratio is not None else None
        safety_min_rank = round(req.user_rank * req.safety_ratio) if req.safety_ratio is not None else None

        # 查询参考位次（优先使用预测值，确保与概率/分类使用的数据源一致），跨年份兜底
        ref_ranks_by_cid = {}
        # 从预测结果中获取参考位次（主数据源）
        for cid, pred in predictions.items():
            pred_rank = pred.get("predicted_min_rank")
            if pred_rank:
                ref_ranks_by_cid[cid] = pred_rank
        # 预测值缺失的院校用历史数据兜底
        if (reach_max_rank is not None or safety_min_rank is not None) and len(ref_ranks_by_cid) < len(predictions):
            for ref_year in sorted(req.years, reverse=True):
                ref_q = db.query(ToudangLine).filter(
                    ToudangLine.year == ref_year,
                    ToudangLine.min_rank.isnot(None),
                )
                ref_q = match_cat(ref_q, ToudangLine.student_category, category)
                for td in ref_q.all():
                    if td.college_id not in ref_ranks_by_cid:
                        ref_ranks_by_cid[td.college_id] = td.min_rank

        result = recommend_strategy(
            req.user_rank, college_list, line_list, top_n=req.top_n,
            predictions=predictions,
            ref_ranks_by_cid=ref_ranks_by_cid,
            reach_max_rank=reach_max_rank,
            safety_min_rank=safety_min_rank,
            offsets={"reach": req.offset_reach, "match": req.offset_match, "safety": req.offset_safety},
        )

        # 为每个推荐项注入参考年份实际位次和预测明细（批量查询避免 N+1）
        ref_category = req.category or "理工"
        all_rec_cids = set()
        for key in ("reach", "match", "safety", "reference"):
            for item in result["recommendations"].get(key, []):
                all_rec_cids.add(item["college_id"])
        if all_rec_cids:
            ref_rows = db.query(ToudangLine).filter(
                ToudangLine.college_id.in_(list(all_rec_cids)),
                ToudangLine.year.in_(req.years),
                ToudangLine.min_rank.isnot(None),
            )
            ref_rows = match_cat(ref_rows, ToudangLine.student_category, ref_category)
            ref_rows = ref_rows.order_by(ToudangLine.year.desc()).all()
            ref_by_cid = {}
            for r in ref_rows:
                if r.college_id not in ref_by_cid:
                    ref_by_cid[r.college_id] = r
            for key in ("reach", "match", "safety", "reference"):
                for item in result["recommendations"].get(key, []):
                    ref = ref_by_cid.get(item["college_id"])
                    if ref:
                        item["reference_rank"] = ref.min_rank
                        item["reference_year"] = ref.year
                    # 注入预测明细
                    pred = predictions.get(item["college_id"], {})
                    item["predicted_rank"] = item.get("predicted_rank") or pred.get("predicted_min_rank")
                    item["prediction_confidence"] = pred.get("confidence")
                    item["prediction_factors"] = pred.get("factors")
                    item["prediction_backtest"] = pred.get("backtest")

        # 显式选择院校兜底：被 classify_strategy 排除但仍被用户选中的院校注入结果
        if req.college_ids:
            result_cids = set()
            for key in ("reach", "match", "safety"):
                for item in result["recommendations"].get(key, []):
                    result_cids.add(item["college_id"])
            for c in college_list:
                if c["id"] in req.college_ids and c["id"] not in result_cids:
                    pred = predictions.get(c["id"], {})
                    pred_rank = pred.get("predicted_min_rank")
                    prob = compute_predicted_probability(
                        req.user_rank, pred_rank,
                        confidence=pred.get("confidence", "mid"),
                        confidence_interval=pred.get("confidence_interval"),
                        margin_weight=(pred.get("margin_info") or {}).get("weight"),
                    ) if pred_rank else 0.5
                    result["recommendations"].setdefault("safety", []).append({
                        "college_id": c["id"],
                        "college_name": c.get("name", f"#{c['id']}"),
                        "college_level": c.get("level", ""),
                        "college_location": c.get("location", ""),
                        "probability": prob,
                        "strategy": "参考",
                        "predicted_rank": pred_rank,
                        "rank_trend": "数据不足",
                    })

        all_cids = set()
        for key in ("reach", "match", "safety"):
            for item in result["recommendations"].get(key, []):
                all_cids.add(item["college_id"])

        # ── 选科匹配：院校级过滤 + 专业级过滤 ──
        college_subject_match = {}  # college_id -> "full" | "mismatch"
        ep_subject_cache = {}       # (college_id, major_id) -> matched bool
        plan_year_list = req.years or [2024, 2025]
        if req.subjects:
            user_subs = set(req.subjects)
            # Only query majors referenced by enrollment plans for the relevant colleges
            ep_major_ids = set()
            plans = db.query(EnrollmentPlan).filter(
                EnrollmentPlan.college_id.in_(list(all_cids)),
                EnrollmentPlan.province_id == req.province_id,
                EnrollmentPlan.year.in_(plan_year_list),
            ).all()
            for p in plans:
                if p.major_id:
                    ep_major_ids.add(p.major_id)
            majors_req = {}
            if ep_major_ids:
                for m in db.query(Major).filter(Major.id.in_(list(ep_major_ids))).all():
                    majors_req[m.id] = m.subject_requirements
            for p in plans:
                reqs = resolve_requirements(p.subject_requirements, majors_req.get(p.major_id))
                matched = match_subjects(reqs, user_subs) == "full"
                ep_subject_cache[(p.college_id, p.major_id)] = matched
                if matched:
                    college_subject_match[p.college_id] = "full"
                elif p.college_id not in college_subject_match:
                    college_subject_match[p.college_id] = "mismatch"
            # Filter: remove mismatched colleges (but keep explicitly selected ones)
            explicit_cids = set(req.college_ids or [])
            for key in ("reach", "match", "safety"):
                result["recommendations"][key] = [
                    item for item in result["recommendations"].get(key, [])
                    if college_subject_match.get(item["college_id"], "full") != "mismatch"
                    or item["college_id"] in explicit_cids
                ]
            for sec in ("reach", "match", "safety"):
                result["summary"][f"{sec}_count"] = len(result["recommendations"].get(sec, []))
        else:
            for cid in all_cids:
                college_subject_match[cid] = "full"

        # Inject subject_match into each recommendation item
        for key in ("reach", "match", "safety", "reference"):
            for item in result["recommendations"].get(key, []):
                item["subject_match"] = college_subject_match.get(item["college_id"], "full")

        if all_cids:
            ms_q = db.query(MajorScoreLine).filter(
                MajorScoreLine.college_id.in_(list(all_cids)),
                MajorScoreLine.year.in_(req.years or [target_year]),
            )
            if req.category:
                ms_q = match_cat(ms_q, MajorScoreLine.student_category, req.category)
            major_scores = ms_q.all()
            if req.subjects:
                user_subs = set(req.subjects)
                subject_ok_ids = set()
                for ms in major_scores:
                    key = (ms.college_id, ms.major_id)
                    if key in ep_subject_cache:
                        if ep_subject_cache[key]:
                            subject_ok_ids.add(ms.major_id)
                    else:
                        reqs = resolve_requirements(None, majors_req.get(ms.major_id))
                        if match_subjects(reqs, user_subs) == "full":
                            subject_ok_ids.add(ms.major_id)
                major_scores = [ms for ms in major_scores if ms.major_id in subject_ok_ids]
            major_ids = list(set(m.major_id for m in major_scores if m.major_id))
            majors_map = {}
            if major_ids:
                for ma in db.query(Major).filter(Major.id.in_(major_ids)).all():
                    majors_map[ma.id] = ma.name
            by_college = {}
            user_score = req.user_score
            if not user_score:
                from backend.learning.score_rank_model import ScoreRankModel
                for y in (req.years or [2024]):
                    model = ScoreRankModel.load(y, req.province_id, norm_cat(category))
                    if model:
                        est = model.rank_to_score(req.user_rank)
                        if est:
                            user_score = round(est, 1)
                            break

            def calc_major_prob(ms):
                pred_info = major_pred_map.get(ms.college_id, {}).get(ms.major_id, {})
                pred_rank = pred_info.get("rank")
                pred_score = pred_info.get("score")
                if pred_rank:
                    return compute_predicted_probability(req.user_rank, pred_rank)
                if pred_score and user_score:
                    ratio = user_score / pred_score
                    if ratio >= 1.0:
                        prob = 0.90 + 0.10 * (ratio - 1.0) / 0.5
                    else:
                        prob = 0.90 * ratio / 0.75
                    return round(max(0.05, min(0.95, prob)), 4)
                return 0.5

            # 批量获取推荐院校的专业预测（传入院校级预测作为锚点）
            from backend.learning.cutoff_predictor import CutoffPredictor
            major_pred_map = {}
            cutoff = CutoffPredictor()
            for cid in all_cids:
                college_pred = predictions.get(cid) if predictions else None
                mps = cutoff.predict_major(cid, target_year, category, college_prediction=college_pred)
                major_pred_map[cid] = {
                    m["major_id"]: {"rank": m.get("predicted_min_rank"), "score": m.get("predicted_min_score"),
                                    "confidence": m.get("confidence", "low")}
                    for m in mps
                }

            for ms in major_scores:
                pred_info = major_pred_map.get(ms.college_id, {}).get(ms.major_id, {})
                major_prob = calc_major_prob(ms)
                by_college.setdefault(ms.college_id, []).append({
                    "major_id": ms.major_id,
                    "major_name": majors_map.get(ms.major_id, f"#{ms.major_id}"),
                    "year": ms.year,
                    "min_score": ms.min_score,
                    "min_rank": ms.min_rank,
                    "avg_score": ms.avg_score,
                    "probability": major_prob,
                    "predicted_rank": pred_info.get("rank"),
                    "predicted_score": pred_info.get("score"),
                })

            plan_years = req.years or [2024, 2025]
            category = req.category or "理工"
            plans = db.query(EnrollmentPlan).filter(
                EnrollmentPlan.college_id.in_(list(all_cids)),
                EnrollmentPlan.province_id == req.province_id,
                EnrollmentPlan.year.in_(plan_years),
            ).all()

            def _ensure_dict(d, key):
                if key not in d: d[key] = {}
                return d[key]

            from collections import defaultdict
            plan_by_college = {}
            plan_by_category = defaultdict(lambda: defaultdict(lambda: {}))
            for p in plans:
                _ensure_dict(plan_by_college, p.college_id)[p.year] = \
                    plan_by_college.get(p.college_id, {}).get(p.year, 0) + (p.planned_count or 0)
                cat = p.student_category or "其他"
                plan_by_category[p.college_id][cat][p.year] = \
                    plan_by_category[p.college_id][cat].get(p.year, 0) + (p.planned_count or 0)

            for key in ("reach", "match", "safety"):
                for item in result["recommendations"].get(key, []):
                    cid = item["college_id"]
                    item["majors"] = by_college.get(cid, [])
                    pc = plan_by_college.get(cid, {})
                    item["enrollment_plan"] = {"yearly_counts": pc, "trend": _calc_plan_trend(pc)}
                    # Add per-category breakdown
                    cat_plans = plan_by_category.get(cid, {})
                    item["enrollment_plan"]["categories"] = [
                        {"student_category": cat, "yearly_counts": yc, "trend": _calc_plan_trend(yc)}
                        for cat, yc in sorted(cat_plans.items())
                    ]
                    # 招生计划变化调整概率：每扩招10% 概率上调2pp
                    plan_years = sorted(k for k in pc if pc[k] is not None)
                    if len(plan_years) >= 2:
                        first, last = pc[plan_years[0]], pc[plan_years[-1]]
                        if first and last and first > 0:
                            plan_ratio = (last - first) / first
                            adjustment = plan_ratio * 0.2
                            item["probability"] = round(max(0.05, min(0.95, item["probability"] + adjustment)), 4)
                            item["plan_adjustment"] = round(adjustment, 4)

            # 概率调整后重新分类策略标签，确保 probability 与 strategy 一致
            label_to_key = {"冲": "reach", "稳": "match", "保": "safety"}
            moves = []
            for key in ("reach", "match", "safety"):
                items = result["recommendations"].get(key, [])
                kept = []
                for item in items:
                    hist_ranks = []
                    if item.get("historical_min_rank"):
                        hist_ranks.append(item["historical_min_rank"])
                    elif item.get("reference_rank"):
                        hist_ranks.append(item["reference_rank"])
                    if not hist_ranks and item.get("predicted_rank"):
                        hist_ranks.append(item["predicted_rank"])
                    new_strategy = classify_strategy(
                        req.user_rank, hist_ranks,
                        prob=item["probability"],
                        ref_rank=item.get("predicted_rank") or item.get("reference_rank"),
                        reach_max_rank=reach_max_rank,
                        safety_min_rank=safety_min_rank,
                    )
                    if new_strategy and new_strategy != item["strategy"]:
                        item["strategy"] = new_strategy
                        moves.append(item)
                    else:
                        kept.append(item)
                result["recommendations"][key] = kept
            for item in moves:
                target_key = label_to_key.get(item["strategy"])
                if target_key:
                    result["recommendations"].setdefault(target_key, []).append(item)
            for key in ("reach", "match", "safety"):
                result["recommendations"][key].sort(
                    key=lambda x: x.get("probability", 0), reverse=True)

        predicted_ranks = [p["predicted_min_rank"] for p in predictions.values()]
        result["data_info"] = {
            "target_year": target_year,
            "reference_years": req.years,
            "predicted_colleges": len(predictions),
            "predicted_rank_min": min(predicted_ranks) if predicted_ranks else None,
            "predicted_rank_max": max(predicted_ranks) if predicted_ranks else None,
            "user_rank": req.user_rank,
            "user_score": req.user_score,
        }
    finally:
        db.close()
    return result


# ── 捡漏分析 ──

@app.get("/analysis/bargain")
async def get_bargain_analysis(
    province_id: int = DEFAULT_PROVINCE_ID,
    rank_min: Optional[int] = Query(None, ge=1),
    rank_max: Optional[int] = Query(None, ge=1),
    score_min: Optional[float] = Query(None, ge=0),
    score_max: Optional[float] = Query(None, ge=0),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
):
    db = SessionLocal()
    try:
        total_colleges = db.query(College).count()
        colleges = db.query(College).order_by(College.id).offset((page - 1) * size).limit(size).all()
        page_cids = [c.id for c in colleges]
        max_plan_year = db.query(func.max(EnrollmentPlan.year)).filter(
            EnrollmentPlan.province_id == province_id).scalar()
        min_year = (max_plan_year - 2) if max_plan_year else 2023
        supps = db.query(SupplementaryRecruitment).filter(
            SupplementaryRecruitment.province_id == province_id,
            SupplementaryRecruitment.year >= min_year,
            SupplementaryRecruitment.college_id.in_(page_cids),
        ).all() if page_cids else []
        plans = db.query(EnrollmentPlan).filter(
            EnrollmentPlan.province_id == province_id,
            EnrollmentPlan.year >= min_year,
            EnrollmentPlan.college_id.in_(page_cids),
        ).all() if page_cids else []
        toudangs = db.query(ToudangLine).filter(
            ToudangLine.province_id == province_id,
            ToudangLine.year >= min_year,
            ToudangLine.college_id.in_(page_cids),
        ).all() if page_cids else []
        major_scores = db.query(MajorScoreLine).filter(
            MajorScoreLine.province_id == province_id,
            MajorScoreLine.year >= min_year,
            MajorScoreLine.college_id.in_(page_cids),
        ).all() if page_cids else []
        needed_mids = set()
        for p in plans:
            if p.major_id:
                needed_mids.add(p.major_id)
        for m in major_scores:
            if m.major_id:
                needed_mids.add(m.major_id)
        for s in supps:
            if s.major_id:
                needed_mids.add(s.major_id)
        majors = {}
        if needed_mids:
            majors = {m.id: m.name for m in db.query(Major).filter(Major.id.in_(list(needed_mids))).all()}
    finally:
        db.close()

    college_list = [
        {"id": c.id, "name": c.name, "location": c.location, "level": c.level,
         "description": c.description, "featured_majors": c.featured_majors,
         "website": c.website}
        for c in colleges
    ]
    supp_list = [
        {"college_id": s.college_id, "year": s.year} for s in supps
    ]
    plan_list = [
        {"college_id": p.college_id, "year": p.year, "major_id": p.major_id,
         "planned_count": p.planned_count}
        for p in plans
    ]
    td_list = [
        {"college_id": t.college_id, "year": t.year,
         "min_score": t.min_score, "min_rank": t.min_rank}
        for t in toudangs
    ]
    ms_list = [
        {"college_id": m.college_id, "year": m.year, "major_id": m.major_id}
        for m in major_scores
    ]

    result = analyze_bargain_picks(college_list, supp_list, plan_list, td_list, ms_list, majors, rank_min, rank_max, score_min, score_max)
    result["page"] = page
    result["size"] = size
    result["total_colleges"] = total_colleges
    return result


# ── 录取概率查询 ──

@app.get("/analysis/probability")
async def get_probability(
    college_id: int = Query(...),
    user_rank: int = Query(...),
    year: int = Query(2024),
    target_year: Optional[int] = Query(None),
    category: str = Query(None),
    province_id: int = DEFAULT_PROVINCE_ID,
):
    db = SessionLocal()
    try:
        college = db.query(College).filter(College.id == college_id).first()
        college_name = college.name if college else f"#{college_id}"
    finally:
        db.close()

    tgt = target_year or (year + 1)
    cat = category or "理工"
    college_list = [{"id": college_id, "name": college_name, "level": (college.level if college else ""),
                     "location": (college.location if college else ""),
                     "nature": (college.nature if college else "")}]
    predictions = get_predictor().predict_all(college_list, tgt, cat, province_id,
                                                bias_attributor=get_bias_corrector())
    pred = predictions.get(college_id)

    if not pred:
        return {"college_id": college_id, "college_name": college_name,
                "user_rank": user_rank, "probability": 0.5, "strategy": "冲",
                "message": "历史数据不足，无法预测"}

    predicted_rank = pred["predicted_min_rank"]
    prob = compute_predicted_probability(
        user_rank, predicted_rank,
        confidence=pred.get("confidence", "mid"),
        confidence_interval=pred.get("confidence_interval"),
        margin_weight=(pred.get("margin_info") or {}).get("weight"),
    )
    strategy = classify_strategy(user_rank, [predicted_rank], prob=prob) or "冲"

    return {
        "college_id": college_id,
        "college_name": college_name,
        "user_rank": user_rank,
        "target_year": tgt,
        "predicted_cutoff_rank": predicted_rank,
        "probability": prob,
        "strategy": strategy,
        "confidence": pred.get("confidence", "mid"),
        "confidence_interval": pred.get("confidence_interval"),
        "bias_correction": pred.get("bias_correction", 0),
    }


# ── 招生计划趋势分析 ──

@app.get("/analysis/enrollment-trends")
async def get_enrollment_trends(
    province_id: int = DEFAULT_PROVINCE_ID,
    college_id: Optional[int] = None,
    location: Optional[str] = None,
):
    db = SessionLocal()
    try:
        years = [2023, 2024, 2025]
        q = db.query(EnrollmentPlan).filter(
            EnrollmentPlan.province_id == province_id,
            EnrollmentPlan.year.in_(years),
        )
        if college_id:
            q = q.filter(EnrollmentPlan.college_id == college_id)
        if location:
            matching_ids = matching_college_ids(db, College, location)
            if matching_ids:
                q = q.filter(EnrollmentPlan.college_id.in_(matching_ids))
            else:
                q = q.filter(False)
        plans = q.all()

        cids = list(set(p.college_id for p in plans))
        colleges_map = build_name_map(db, College, cids) if cids else {}
        mids = list(set(p.major_id for p in plans if p.major_id))
        majors_map = build_name_map(db, Major, mids) if mids else {}
    finally:
        db.close()

    # Group by college → category → major
    from collections import defaultdict
    college_data = defaultdict(lambda: {
        "years": {}, "categories": defaultdict(lambda: {"years": {}, "majors": defaultdict(lambda: {})})
    })
    for p in plans:
        cd = college_data[p.college_id]
        cd["years"][p.year] = cd["years"].get(p.year, 0) + (p.planned_count or 0)
        cat = p.student_category or "其他"
        ccd = cd["categories"][cat]
        ccd["years"][p.year] = ccd["years"].get(p.year, 0) + (p.planned_count or 0)
        ccd["majors"][p.major_id][p.year] = ccd["majors"][p.major_id].get(p.year, 0) + (p.planned_count or 0)

    result = []
    for cid in sorted(college_data.keys()):
        cd = college_data[cid]
        yc = {y: cd["years"].get(y, 0) for y in years}
        trend = _calc_plan_trend(yc)

        # Backward compat: flat major list (all categories combined)
        flat_majors = defaultdict(lambda: {})
        for ccd in cd["categories"].values():
            for mid, my in ccd["majors"].items():
                for y, v in my.items():
                    flat_majors[mid][y] = flat_majors[mid].get(y, 0) + v
        major_list = []
        for mid in sorted(flat_majors.keys()):
            mc = {y: flat_majors[mid].get(y, 0) for y in years}
            major_list.append({
                "major_id": mid,
                "major_name": majors_map.get(mid, f"#{mid}"),
                "counts": mc,
                "trend": _calc_plan_trend(mc),
            })

        # New: per-category breakdown
        categories = []
        for cat in sorted(cd["categories"].keys()):
            ccd = cd["categories"][cat]
            cat_yc = {y: ccd["years"].get(y, 0) for y in years}
            cat_majors = []
            for mid in sorted(ccd["majors"].keys()):
                mc = {y: ccd["majors"][mid].get(y, 0) for y in years}
                cat_majors.append({
                    "major_id": mid,
                    "major_name": majors_map.get(mid, f"#{mid}"),
                    "counts": mc,
                    "trend": _calc_plan_trend(mc),
                })
            categories.append({
                "student_category": cat,
                "yearly_counts": cat_yc,
                "trend": _calc_plan_trend(cat_yc),
                "majors": cat_majors,
            })

        result.append({
            "college_id": cid,
            "college_name": colleges_map.get(cid, f"#{cid}"),
            "yearly_counts": yc,
            "trend": trend,
            "majors": major_list,
            "categories": categories,
        })

    return {"province_id": province_id, "years": years, "colleges": result}


# ── 原始文档查看 ──

@app.get("/source-document")
async def get_source_document(source_url: str = Query("")):
    """Serve the original PDF/PNG file for a given source_url tag."""
    from fastapi.responses import RedirectResponse
    # Special: 2023 一分一段表 → redirect to Yunnan Zhaokao website
    if source_url == '一分一段_2023':
        return RedirectResponse(url='https://www.ynzs.cn/html/content/5928.html')
    if source_url == '一分一段_2024':
        return RedirectResponse(url='https://www.ynzs.cn/html/content/5994.html')
    if source_url == '一分一段_2025':
        return RedirectResponse(url='https://www.ynzs.cn/html/content/8040.html')
    
    path = resolve_source_file(source_url)
    if not path or not os.path.exists(path):
        raise HTTPException(404, f"未找到源文档: {source_url}")
    
    import urllib.parse
    fname = os.path.basename(path)
    encoded = urllib.parse.quote(fname)
    ext = os.path.splitext(path)[1].lower()
    media_type = {
        '.pdf': 'application/pdf',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
    }.get(ext, 'application/octet-stream')
    return FileResponse(path, media_type=media_type,
                        headers={"Content-Disposition": f"inline; filename*=utf-8''{encoded}"})
