from typing import Optional
from fastapi import APIRouter, Query
from backend.learning_module.config import LearningConfig

router = APIRouter(tags=["自适应学习引擎"])
config = LearningConfig()


@router.get("/learning/anomalies")
def list_anomalies(
    table: Optional[str] = None,
    year: Optional[int] = None,
    severity: Optional[str] = None,
    limit: int = Query(50, le=200),
):
    if not config.ENABLED:
        return []
    from backend.models.schemas import SessionLocal, DataAnomalyLog
    db = SessionLocal()
    try:
        q = db.query(DataAnomalyLog).order_by(DataAnomalyLog.id.desc())
        if table:
            q = q.filter(DataAnomalyLog.table_name == table)
        if year:
            q = q.filter(DataAnomalyLog.year == year)
        if severity:
            q = q.filter(DataAnomalyLog.severity == severity)
        rows = q.limit(limit).all()
        from backend.models.schemas import College
        cids = list(set(r.college_id for r in rows if r.college_id))
        colleges = {}
        if cids:
            for c in db.query(College).filter(College.id.in_(cids)).all():
                colleges[c.id] = c.name
        return [{
            "id": r.id, "table_name": r.table_name, "row_id": r.row_id,
            "year": r.year, "college_id": r.college_id,
            "college_name": colleges.get(r.college_id) if r.college_id else None,
            "anomaly_type": r.anomaly_type, "severity": r.severity,
            "description": r.description, "created_at": str(r.created_at)[:19],
        } for r in rows]
    finally:
        db.close()


@router.get("/predictions/{college_id}/cutoff")
def predict_cutoff(
    college_id: int,
    next_year: int = Query(..., ge=2024, le=2027),
):
    """双科类预测：同时返回理工和文史的预测结果"""
    if not config.PREDICTION_ENABLED:
        return {"college_id": college_id, "message": "预测功能已关闭"}
    from backend.learning.cutoff_predictor import CutoffPredictor
    predictor = CutoffPredictor()
    result = {"college_id": college_id, "next_year": next_year}
    for cat in ("理工", "文史"):
        r = predictor.predict(college_id, next_year, cat)
        if r:
            result[cat] = r
        else:
            result[cat] = {"predicted_min_rank": None, "confidence": "none",
                           "message": "历史数据不足"}
    return result


@router.get("/predictions/{college_id}/major-cutoff")
def predict_major_cutoff(
    college_id: int,
    next_year: int = Query(..., ge=2024, le=2027),
):
    """专业级预测 — 按科类返回该院校各专业预测"""
    if not config.PREDICTION_ENABLED:
        return {"college_id": college_id, "message": "预测功能已关闭"}
    from backend.learning.cutoff_predictor import CutoffPredictor
    predictor = CutoffPredictor()
    result = {"college_id": college_id, "next_year": next_year}
    total = 0
    for cat in ("理工", "文史"):
        majors = predictor.predict_major(college_id, next_year, cat)
        result[cat] = majors
        total += len(majors)
    if total == 0:
        result["message"] = "暂无专业分数线数据，导入后自动生效"
    return result


@router.get("/predictions/cutoff-batch")
def predict_cutoff_batch(
    next_year: int = Query(..., ge=2024, le=2027),
    category: str = Query("理工"),
    college_name: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    major_name: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=200),
):
    """批量预测：分页返回所有该科类院校的预测，支持按院校名称/地区/专业筛选"""
    if not config.PREDICTION_ENABLED:
        return {"total": 0, "page": page, "size": size, "rows": []}
    from backend.learning.cutoff_predictor import CutoffPredictor
    predictor = CutoffPredictor()
    return predictor.predict_all(
        next_year, category=category, page=page, size=size,
        college_name=college_name, location=location, major_name=major_name,
    )


@router.get("/batch-qualified-counts")
def list_batch_qualified_counts(
    year: Optional[int] = None,
    province_id: int = 1,
):
    """获取各批次达线人数数据"""
    from backend.models.schemas import SessionLocal, BatchQualifiedCount, Batch
    db = SessionLocal()
    try:
        q = db.query(BatchQualifiedCount).filter(
            BatchQualifiedCount.province_id == province_id,
        ).order_by(BatchQualifiedCount.year.desc(), BatchQualifiedCount.batch_id, BatchQualifiedCount.category)
        if year:
            q = q.filter(BatchQualifiedCount.year == year)
        rows = q.all()
        batches = {b.id: b.name for b in db.query(Batch).all()}
        return [{
            "id": r.id, "year": r.year,
            "batch_id": r.batch_id, "batch_name": batches.get(r.batch_id, f"#{r.batch_id}"),
            "category": r.category,
            "control_score": r.control_score,
            "qualified_count": r.qualified_count,
            "source": r.source,
        } for r in rows]
    finally:
        db.close()


@router.post("/api/data/batch_qualified_counts/derive")
def derive_batch_qualified_counts():
    """根据已有控制线分数，从一分一段表计算达线人数"""
    if not config.ENABLED:
        return {"status": "disabled"}
    from backend.learning.auto_update import derive_qualified_counts
    return derive_qualified_counts()




@router.get("/learner/accuracy")
def learner_accuracy(
    limit: int = Query(50, le=200),
    college_id: Optional[int] = None,
):
    """查看最近预测的误差回传统计"""
    from backend.models.schemas import SessionLocal, PredictionLog, College
    db = SessionLocal()
    try:
        q = db.query(PredictionLog).filter(
            PredictionLog.actual_rank.isnot(None),
        ).order_by(PredictionLog.feedback_at.desc())
        if college_id:
            q = q.filter(PredictionLog.college_id == college_id)
        rows = q.limit(limit).all()
        colleges = {c.id: c.name for c in db.query(College).all()}
        return [{
            "id": r.id, "college_id": r.college_id,
            "college_name": colleges.get(r.college_id, f"#{r.college_id}"),
            "target_year": r.target_year, "category": r.category,
            "predicted_rank": r.predicted_rank,
            "predicted_score": r.predicted_score,
            "actual_rank": r.actual_rank,
            "actual_score": r.actual_score,
            "err_rank": r.err_rank,
            "err_score_rate": r.err_score_rate,
            "bias_correction": r.bias_correction,
            "feedback_at": str(r.feedback_at)[:19] if r.feedback_at else None,
        } for r in rows]
    finally:
        db.close()


@router.get("/learner/accuracy/{record_id}")
def learner_accuracy_detail(record_id: int):
    """查看单条预测精度明细"""
    from backend.models.schemas import SessionLocal, PredictionLog, College, Major
    db = SessionLocal()
    try:
        r = db.query(PredictionLog).filter(PredictionLog.id == record_id).first()
        if not r:
            return {"error": "记录不存在"}
        college_name = ""
        major_name = ""
        c = db.query(College).filter(College.id == r.college_id).first()
        if c:
            college_name = c.name
        if r.major_id:
            m = db.query(Major).filter(Major.id == r.major_id).first()
            if m:
                major_name = m.name
        return {
            "id": r.id, "college_id": r.college_id, "college_name": college_name,
            "major_id": r.major_id, "major_name": major_name,
            "target_year": r.target_year, "category": r.category,
            "predicted_rank": r.predicted_rank,
            "predicted_score": r.predicted_score,
            "actual_rank": r.actual_rank,
            "actual_score": r.actual_score,
            "err_rank": r.err_rank,
            "err_score_rate": r.err_score_rate,
            "bias_correction": r.bias_correction,
            "k_value": r.k_value, "t_value": r.t_value,
            "created_at": str(r.created_at)[:19] if r.created_at else None,
            "feedback_at": str(r.feedback_at)[:19] if r.feedback_at else None,
        }
    finally:
        db.close()


@router.get("/learner/predict")
def learner_predict(
    college_id: int,
    target_year: int = Query(..., ge=2025, le=2027),
    category: str = "理工",
):
    """使用 EMA 指数平滑预测指定院校录取位次"""
    from backend.learning.cutoff_predictor import CutoffPredictor
    predictor = CutoffPredictor()
    result = predictor.predict(college_id, target_year, category)
    if not result:
        return {"college_id": college_id, "message": "历史数据不足"}
    return result


@router.get("/learning/score-rank")
def score_rank_convert(
    score: Optional[float] = None,
    rank: Optional[int] = None,
    year: int = Query(2024),
    category: str = "理工",
):
    if not config.ENABLED:
        return {"error": "自适应学习引擎已关闭"}
    from backend.learning.score_rank_model import ScoreRankModel
    model = ScoreRankModel.load(year, category=category)
    if score is not None:
        r = model.score_to_rank(score)
        return {"score": score, "rank": r, "year": year, "category": category, "model": "learning"}
    if rank is not None:
        s = model.rank_to_score(rank)
        return {"rank": rank, "score": s, "year": year, "category": category, "model": "learning"}
    return {"error": "提供 score 或 rank 参数"}


@router.get("/learner/data-usage")
def get_learner_data_usage():
    """返回学习引擎调用的各数据库表记录数统计"""
    from backend.models.schemas import SessionLocal, ToudangLine, MajorScoreLine, EnrollmentPlan, ScoreRankSegment
    from sqlalchemy import func
    db = SessionLocal()
    try:
        td = db.query(func.count(ToudangLine.id)).scalar() or 0
        ms = db.query(func.count(MajorScoreLine.id)).scalar() or 0
        ep = db.query(func.count(EnrollmentPlan.id)).scalar() or 0
        sr = db.query(func.count(ScoreRankSegment.id)).scalar() or 0

        years_td = [r[0] for r in db.query(ToudangLine.year).distinct().order_by(ToudangLine.year).all()]
        years_ms = [r[0] for r in db.query(MajorScoreLine.year).distinct().order_by(MajorScoreLine.year).all()]
        years_ep = [r[0] for r in db.query(EnrollmentPlan.year).distinct().order_by(EnrollmentPlan.year).all()]

        cats_td = [r[0] for r in db.query(ToudangLine.student_category).distinct().all() if r[0]]
        cats_ms = [r[0] for r in db.query(MajorScoreLine.student_category).distinct().all() if r[0]]

        return {
            "toudang_lines": td,
            "major_score_lines": ms,
            "enrollment_plans": ep,
            "score_rank_segments": sr,
            "years": sorted(set(years_td + years_ms + years_ep)),
            "categories": sorted(set(cats_td + cats_ms)),
        }
    finally:
        db.close()
