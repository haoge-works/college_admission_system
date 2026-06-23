import os
import csv
import json
import io
import uuid
import subprocess
import logging
import hashlib
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Query, Body, Header
from sqlalchemy import String, Text, Unicode, and_

# ── 数据编辑密码 ──
EDIT_PASSWORD = os.environ.get("EDIT_PASSWORD", "admin123")
EDIT_PASSWORD_HASH = hashlib.sha256(EDIT_PASSWORD.encode()).hexdigest()

from backend.models.schemas import (
    SessionLocal, engine,
    College, Major, Batch, Province,
    EnrollmentPlan, ToudangLine, MajorScoreLine,
    SupplementaryRecruitment, CrawlLog, ScoreRankSegment,
    DataProvenance, BatchQualifiedCount,
    DataAnomalyLog, AppConfig,
    MajorRanking, MajorEmployment,
)
from backend.crawler.registry import (
    SOURCES as CRAWLER_SOURCES,
    SOURCE_PREFIX as CRAWLER_PREFIX,
    get_available_sources,
    get_handler,
    DATA_TYPE_TABLE,
)
from backend.crawler.comparator import deduplicate, is_verified_source
from backend.core.entity_resolver import get_resolver, normalize_category

logger = logging.getLogger("data_maintenance")
router = APIRouter(prefix="/api/data", tags=["数据维护"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ── 数据编辑密码验证 ──

@router.post("/verify-edit-password")
def verify_edit_password(password: str = Form(...)):
    """验证数据编辑密码，返回有效期为1小时的 token"""
    if hashlib.sha256(password.encode()).hexdigest() != EDIT_PASSWORD_HASH:
        raise HTTPException(403, "密码错误")
    token_data = f"{datetime.now().strftime('%Y%m%d%H')}_browse_access"
    token = hashlib.sha256(token_data.encode()).hexdigest()[:16]
    return {"status": "ok", "token": token, "expires_in": "1小时"}


@router.post("/check-edit-token")
def check_edit_token(token: str = Form(...)):
    """校验 token 是否有效"""
    expected = hashlib.sha256(f"{datetime.now().strftime('%Y%m%d%H')}_browse_access".encode()).hexdigest()[:16]
    if token == expected:
        return {"valid": True}
    # Also check previous hour
    prev = hashlib.sha256(f"{(datetime.now() - timedelta(hours=1)).strftime('%Y%m%d%H')}_browse_access".encode()).hexdigest()[:16]
    if token == prev:
        return {"valid": True}
    return {"valid": False}


def _verify_token(token: str):
    if not token:
        return False
    expected = hashlib.sha256(f"{datetime.now().strftime('%Y%m%d%H')}_browse_access".encode()).hexdigest()[:16]
    if token == expected:
        return True
    prev = hashlib.sha256(f"{(datetime.now() - timedelta(hours=1)).strftime('%Y%m%d%H')}_browse_access".encode()).hexdigest()[:16]
    return token == prev


async def require_edit_token(token: str = Query("")):
    """FastAPI dependency for edit token verification"""
    if EDIT_PASSWORD == "admin123":
        return
    if not _verify_token(token):
        raise HTTPException(401, "无效的编辑令牌，请先验证密码")


# 中文列标签
COL_LABELS = {
    "id":"编号","name":"名称","code":"代码","level":"层次","location":"所在地","nature":"性质",
    "website":"官网","department":"主管部门","description":"描述","featured_majors":"优势专业",
    "category":"分类","discipline":"学科门类",
    "batch_id":"批次","batch_name":"批次名","college_id":"院校","college_name":"院校名",
    "major_id":"专业","major_name":"专业名",
    "province_id":"省份","student_category":"科类","year":"年份",
    "min_score":"最低分","max_score":"最高分","avg_score":"平均分",
    "min_rank":"最低位次","max_rank":"最高位次",
    "enrollment_count":"录取人数","planned_count":"计划人数",
    "tuition_fee":"学费","study_duration":"学制",
    "round_number":"征集轮次","vacancy_count":"缺额人数","score_requirement":"分数要求","rank_requirement":"位次要求","announcement_date":"公告日期",
    "source":"数据来源","source_url":"来源","source_name":"来源名称","crawl_type":"爬取类型","status":"状态","total_records":"记录数",
    "error_message":"错误信息","started_at":"开始时间","finished_at":"完成时间","created_at":"创建时间",
    "score":"分数",
    "count":"本段人数","cumulative":"累计位次",
    "control_score":"控制线分数","qualified_count":"达线人数",
    "table_name":"表名","row_id":"记录ID","anomaly_type":"异常类型",    "severity":"严重级别",
    "config_key":"配置键","config_label":"配置名称","config_value":"配置值",
    "updated_at":"更新时间",
    "start_year":"起始年份","end_year":"结束年份","score_step":"分段步长",
    "subject_requirements":"选科要求",
    "evaluation_round":"评估轮次",
    "grade":"评估等级",
    "rank_national":"全国排名",
    "employment_rate":"就业率",
    "avg_salary":"平均月薪",
    "graduate_count":"毕业生人数",
    "further_study_rate":"深造率",
    "top_employers":"主要就业单位",
}
# 列提示信息（鼠标悬停时显示）
COL_HINTS = {
    "config_value": 'JSON 数组格式，如 ["哈尔滨","西安"]',
    "subject_requirements": '{"type":"required"|"any_of"|"none", "subjects":["物理",...]}',
}

# 隐藏的自动管理字段（不显示在手动录入界面）
HIDDEN_FIELDS = {"id", "created_at", "source_url", "min_rank", "max_rank"}

TABLE_INFO = {
    "colleges": {
        "label": "院校", "model": College,
        "cols": ["name","code","location","level","nature","website","description","featured_majors"],
    },
    "majors": {
        "label": "专业", "model": Major,
        "cols": ["name","code","category","discipline","description","subject_requirements"],
    },
    "batches": {
        "label": "批次", "model": Batch,
        "cols": ["name","code","level"],
    },
    "provinces": {
        "label": "省份", "model": Province,
        "cols": ["name","code"],
    },
    "enrollment_plans": {
        "label": "招生计划", "model": EnrollmentPlan,
        "cols": ["year","college_id","major_id","batch_id","student_category","planned_count","tuition_fee","study_duration","subject_requirements"],
    },
    "toudang_lines": {
        "label": "投档线", "model": ToudangLine,
        "cols": ["year","college_id","batch_id","student_category","min_score","max_score","avg_score","enrollment_count"],
    },
    "major_score_lines": {
        "label": "专业分数线", "model": MajorScoreLine,
        "cols": ["year","college_id","major_id","batch_id","student_category","min_score","max_score","avg_score","enrollment_count"],
    },
    "supplementary_recruitments": {
        "label": "征集志愿", "model": SupplementaryRecruitment,
        "cols": ["year","college_id","major_id","batch_id","round_number","vacancy_count","score_requirement","student_category"],
    },
    "batch_qualified_counts": {
        "label": "录取控制线及达线人数表", "model": BatchQualifiedCount,
        "cols": ["year","batch_id","category","control_score","qualified_count","source"],
    },
    "score_rank_segments": {
        "label": "一分一段表", "model": ScoreRankSegment,
        "cols": ["year","category","score","count","cumulative"],
    },
    "data_anomaly_log": {
        "label": "数据异常日志", "model": DataAnomalyLog,
        "cols": ["table_name","row_id","year","college_id","anomaly_type","severity","description"],
    },
    "app-config": {
        "label": "捡漏分析配置", "model": AppConfig,
        "cols": ["config_key","config_label","config_value","description","updated_at"],
    },
    "major_rankings": {
        "label": "学科评估排名", "model": MajorRanking,
        "cols": ["college_id","major_id","discipline","evaluation_round","grade","score","rank_national","year","source"],
    },
    "major_employment": {
        "label": "专业就业数据", "model": MajorEmployment,
        "cols": ["college_id","major_id","year","employment_rate","avg_salary","graduate_count","further_study_rate","top_employers","source"],
    },
}

MODEL_MAP = {k: v["model"] for k, v in TABLE_INFO.items()}

# ─────────────────────────────────
# 1. 文件上传 & 解析
# ─────────────────────────────────

@router.post("/upload", dependencies=[Depends(require_edit_token)])
async def upload_file(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    sid = uuid.uuid4().hex[:12]
    path = os.path.join(UPLOAD_DIR, f"{sid}_{file.filename}")
    content = await file.read()
    with open(path, "wb") as f:
        f.write(content)
    return {"file_id": sid, "filename": file.filename, "size": len(content), "path": path, "ext": ext}


def _parse_image_table(path: str) -> list:
    """OCR 识别图片中的表格数据，返回 list[dict]（首行为表头）。

    通过子进程调用 OCR 虚拟环境中的 PaddleOCR 2.x（主环境为 3.x）。
    """
    import subprocess
    runner = os.path.join(os.path.dirname(__file__), "ocr_runner.py")
    ocr_python = os.path.join(
        os.path.dirname(__file__), "..", "..",
        "scripts", "ocr_env", "Scripts", "python.exe",
    )
    r = subprocess.run([ocr_python, runner, path], capture_output=True)
    stdout = r.stdout.decode("utf-8", errors="replace")
    stderr = r.stderr.decode("utf-8", errors="replace")
    if r.returncode != 0:
        raise HTTPException(400, f"图片OCR失败: {stderr.strip()}")
    blocks = json.loads(stdout)
    if not blocks:
        raise HTTPException(400, "OCR 未识别到任何文本")
    TOLERANCE = 15
    blocks.sort(key=lambda b: (b['cy'], b['cx']))
    grouped = []
    cur = []
    cur_y = None
    for b in blocks:
        if cur_y is None or abs(b['cy'] - cur_y) <= TOLERANCE:
            cur.append(b)
            cur_y = b['cy'] if cur_y is None else (cur_y + b['cy']) / 2
        else:
            if cur:
                grouped.append(sorted(cur, key=lambda b: b['cx']))
            cur = [b]
            cur_y = b['cy']
    if cur:
        grouped.append(sorted(cur, key=lambda b: b['cx']))
    if len(grouped) < 2:
        raise HTTPException(400, "OCR 识别结果不足两行，无法构成表格")
    header = [b['text'] for b in grouped[0]]
    out = []
    for row in grouped[1:]:
        out.append({header[i] if i < len(header) else f"col_{i}": b['text']
                     for i, b in enumerate(row)})
    return out


@router.get("/parse/{file_id}")
async def parse_file(file_id: str, table: str = Query(""), sheet_index: int = Query(0)):
    for fname in os.listdir(UPLOAD_DIR):
        if fname.startswith(file_id):
            path = os.path.join(UPLOAD_DIR, fname)
            break
    else:
        raise HTTPException(404, "文件未找到")

    ext = os.path.splitext(path)[1].lower()
    raw_rows = []

    try:
        if ext == ".csv":
            with open(path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                raw_rows = [dict(r) for r in reader]
        elif ext == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                raw_rows = data if isinstance(data, list) else [data]
        elif ext == ".pdf":
            try:
                import pdfplumber
                with pdfplumber.open(path) as pdf:
                    tables = []
                    for page in pdf.pages:
                        for t in page.extract_tables():
                            if t and len(t) > 1:
                                tables.append(t)
                    if tables:
                        header = [clean_cell(c) for c in tables[0][0]]
                        for row in tables[0][1:]:
                            raw_rows.append({header[i]: clean_cell(c) for i, c in enumerate(row) if i < len(header)})
            except Exception as e:
                raise HTTPException(400, f"PDF 解析失败: {e}")
        elif ext in (".png", ".jpg", ".jpeg"):
            try:
                raw_rows = _parse_image_table(path)
            except ImportError as e:
                raise HTTPException(400, f"图片OCR需要安装依赖: pip install paddleocr pillow numpy")
            except HTTPException:
                raise
            except Exception as e:
                raise HTTPException(400, f"图片OCR解析失败: {e}")
        elif ext in (".xlsx", ".xls"):
            try:
                import openpyxl
                wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
                names = wb.sheetnames
                ws = wb[names[sheet_index] if sheet_index < len(names) else names[0]]
                rows = list(ws.iter_rows(values_only=True))
                if rows and len(rows) > 1:
                    header = [str(h or "").strip() for h in rows[0]]
                    for r in rows[1:]:
                        raw_rows.append({header[i]: str(v or "").strip() for i, v in enumerate(r) if i < len(header)})
                wb.close()
            except ImportError:
                raise HTTPException(400, "请安装 openpyxl: pip install openpyxl")
            except Exception as e:
                raise HTTPException(400, f"Excel 解析失败: {e}")
        else:
            raise HTTPException(400, f"不支持的文件格式: {ext}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, f"解析失败: {e}")

    if not raw_rows:
        raise HTTPException(400, "未解析到任何数据行")

    fields = list(raw_rows[0].keys()) if raw_rows else []

    detected_table = table if table else _detect_table(fields, raw_rows)
    mapped = _map_fields(fields, detected_table) if detected_table else {}
    normalized = _normalize_rows(raw_rows, mapped, detected_table) if detected_table else raw_rows

    # 实体名称解析预览：计算名称字段的匹配结果
    entity_preview = _resolve_entity_fields(normalized) if detected_table else {}
    columns = list(normalized[0].keys()) if normalized else []

    return {
        "file_id": file_id,
        "total_rows": len(raw_rows),
        "detected_table": detected_table,
        "fields_found": fields,
        "field_mapping": mapped,
        "entity_resolution": entity_preview,
        "preview": normalized[:20],
        "columns": columns,
    }


ENTITY_NAME_FIELDS = {
    "college_name": "college_id",
    "major_name": "major_id",
    "batch_name": "batch_id",
}

def _resolve_entity_fields(rows: List[dict]) -> dict:
    """Resolve entity name fields (college_name/major_name/batch_name) to IDs.
    Returns resolution_stats dict for the response.
    """
    if not rows:
        return {}
    has_college = any("college_name" in r for r in rows)
    has_major = any("major_name" in r for r in rows)
    has_batch = any("batch_name" in r for r in rows)
    if not (has_college or has_major or has_batch):
        return {}

    resolver = get_resolver()
    stats = {}

    for name_field, id_field in ENTITY_NAME_FIELDS.items():
        src_values = set()
        for r in rows:
            v = r.get(name_field)
            if v and str(v).strip():
                src_values.add(str(v).strip())
        if not src_values:
            continue

        resolved_map = {}
        if name_field == "college_name":
            resolved_map = resolver.resolve_college_multi(*src_values)
        elif name_field == "major_name":
            resolved_map = resolver.resolve_major_multi(*src_values)
        elif name_field == "batch_name":
            resolved_map = resolver.resolve_batch_multi(*src_values)

        if not resolved_map:
            continue

        success = 0
        fail = 0
        for r in rows:
            raw = r.get(name_field)
            if raw and str(raw).strip() in resolved_map:
                cid = resolved_map[str(raw).strip()]
                if cid is not None:
                    r[id_field] = cid
                    success += 1
                    del r[name_field]
                else:
                    fail += 1

        stats[name_field] = {"resolved": success, "unresolved": fail}

    return stats


@router.post("/import", dependencies=[Depends(require_edit_token)])
async def import_data(
    file_id: str = Form(...),
    table: str = Form(...),
    mappings: str = Form("{}"),
    dedup_keys: str = Form(""),
):
    import json as _json
    mappings = _json.loads(mappings)
    dedup_keys = [k.strip() for k in dedup_keys.split(",") if k.strip()]
    for fname in os.listdir(UPLOAD_DIR):
        if fname.startswith(file_id):
            path = os.path.join(UPLOAD_DIR, fname)
            break
    else:
        raise HTTPException(404, "文件未找到")

    ext = os.path.splitext(path)[1].lower()
    raw_rows = []
    if ext == ".csv":
        with open(path, "r", encoding="utf-8-sig") as f:
            raw_rows = list(csv.DictReader(f))
    elif ext == ".json":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            raw_rows = data if isinstance(data, list) else [data]
    elif ext == ".pdf":
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                for t in page.extract_tables():
                    if t and len(t) > 1:
                        header = [clean_cell(c) for c in t[0]]
                        for row in t[1:]:
                            raw_rows.append({header[i]: clean_cell(c) for i, c in enumerate(row) if i < len(header)})
    elif ext in (".png", ".jpg", ".jpeg"):
        try:
            raw_rows = _parse_image_table(path)
        except ImportError as e:
            raise HTTPException(400, f"图片OCR需要安装依赖: pip install paddleocr pillow numpy")
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(400, f"图片OCR解析失败: {e}")
    elif ext in (".xlsx", ".xls"):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        if rows and len(rows) > 1:
            header = [str(h or "").strip() for h in rows[0]]
            for r in rows[1:]:
                raw_rows.append({header[i]: str(v or "").strip() for i, v in enumerate(r) if i < len(header)})
        wb.close()

    # 先应用字段映射，再执行实体名称解析
    all_mapped = []
    for row in raw_rows:
        mapped = {}
        for src_field, target_field in mappings.items():
            val = _parse_value(target_field, row.get(src_field, ""))
            if val is not None:
                mapped[target_field] = val
        if mapped:
            all_mapped.append(mapped)

    entity_stats = _resolve_entity_fields(all_mapped)
    if entity_stats:
        for name_field, st in entity_stats.items():
            logger.info(f"实体解析 {name_field}: {st['resolved']} 成功, {st['unresolved']} 未匹配")

    db = SessionLocal()
    try:
        model = MODEL_MAP.get(table)
        if not model:
            raise HTTPException(400, f"未知表: {table}")

        # 自动补全必要字段
        if all_mapped:
            has_province = 'province_id' in all_mapped[0]
            has_src_type = 'source_type' in all_mapped[0]
            for mapped in all_mapped:
                if hasattr(model, 'province_id') and not has_province:
                    mapped['province_id'] = 1
                if hasattr(model, 'source_type') and not has_src_type:
                    mapped['source_type'] = 'upload'

        import_hash = uuid.uuid4().hex[:12]
        filename = os.path.basename(path)
        inserted = 0
        skipped = 0
        for mapped in all_mapped:
            if not mapped:
                skipped += 1
                continue

            # 去重检查
            if dedup_keys:
                filters = []
                for k in dedup_keys:
                    if k in mapped:
                        filters.append(getattr(model, k) == mapped[k])
                if filters:
                    from sqlalchemy import and_
                    existing = db.query(model).filter(and_(*filters)).first()
                    if existing:
                        skipped += 1
                        continue

            # 自动计算平均分（投档线/专业分数线）
            if table in ("toudang_lines", "major_score_lines"):
                if "avg_score" not in mapped or mapped.get("avg_score") is None:
                    if mapped.get("min_score") is not None and mapped.get("max_score") is not None:
                        mapped["avg_score"] = round((mapped["min_score"] + mapped["max_score"]) / 2, 2)

            obj = model(**mapped)
            _set_source_type(table, obj, db, 'upload')
            db.add(obj)
            db.flush()
            log_provenance(db, table, obj.id, 'imported', 'upload', f'文件导入: {filename}', source_hash=import_hash)
            inserted += 1
            if inserted % 100 == 0:
                db.commit()
        db.commit()
        result = {"status": "ok", "table": table, "inserted": inserted, "skipped": skipped, "total": len(all_mapped)}
        if entity_stats:
            result["entity_resolution"] = entity_stats
        return result
    except Exception as e:
        db.rollback()
        raise HTTPException(400, f"导入失败: {e}")
    finally:
        db.close()


# ─────────────────────────────────
# 2. 数据 CRUD
# ─────────────────────────────────

@router.get("/tables")
def list_tables():
    return {k: {"label": v["label"], "columns": v["cols"]} for k, v in TABLE_INFO.items()}


@router.get("/schema/{table}")
def get_table_schema(table: str):
    info = TABLE_INFO.get(table)
    if not info:
        raise HTTPException(404, f"未知表: {table}")
    db = SessionLocal()
    try:
        model = info["model"]
        col_types = {}
        col_required = {}
        col_labels = {}
        col_is_text = {}
        col_is_json = {}
        for col in model.__table__.columns.keys():
            attr = getattr(model, col, None)
            col_types[col] = str(attr.type) if attr and hasattr(attr, "type") else "string"
            col_required[col] = getattr(attr, "nullable", True) is False if attr else False
            col_labels[col] = COL_LABELS.get(col, col)
            col_is_text[col] = col in ("description", "featured_majors", "policy_doc", "error_message")
            col_is_json[col] = col in ("subject_requirements",)
        refs = {}
        if "college_id" in info["cols"]:
            refs["colleges"] = [{"id": c.id, "name": f"{c.name}({c.code})"} for c in db.query(College).order_by(College.name).all()]
        if "major_id" in info["cols"]:
            refs["majors"] = [{"id": m.id, "name": f"{m.name}({m.code})"} for m in db.query(Major).order_by(Major.name).all()]
        if "batch_id" in info["cols"]:
            refs["batches"] = [{"id": b.id, "name": b.name} for b in db.query(Batch).order_by(Batch.level).all()]
        if "province_id" in info["cols"]:
            refs["provinces"] = [{"id": p.id, "name": p.name} for p in db.query(Province).all()]
        # Student category options
        cat_options = None
        if "student_category" in info["cols"]:
            cat_options = ["文史", "理工", "综合", "艺术", "体育"]
        col_hints = {}
        for col in info["cols"]:
            if col in COL_HINTS:
                col_hints[col] = COL_HINTS[col]
        return {
            "table": table, "label": info["label"],
            "columns": info["cols"], "col_types": col_types,
            "col_labels": col_labels, "col_required": col_required,
            "col_is_text": col_is_text, "col_is_json": col_is_json, "col_hints": col_hints,
            "hidden_fields": list(HIDDEN_FIELDS),
            "cat_options": cat_options,
            "refs": refs,
        }
    finally:
        db.close()


@router.get("/crawler/logs")
def get_crawler_logs(limit: int = Query(50)):
    db = SessionLocal()
    try:
        logs = db.query(CrawlLog).order_by(CrawlLog.started_at.desc()).limit(limit).all()
        return [row2dict(l) for l in logs]
    finally:
        db.close()


@router.get("/crawler/sources")
def list_crawler_sources():
    """返回可用数据源列表"""
    return get_available_sources()


# ─────────────────────────────────
# 数据溯源查询
# ─────────────────────────────────

@router.get("/provenance")
def query_provenance(
    table: Optional[str] = Query(None),
    source_type: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    source_hash: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
):
    """查询数据溯源日志"""
    db = SessionLocal()
    try:
        q = db.query(DataProvenance)
        if table:
            q = q.filter(DataProvenance.table_name == table)
        if source_type:
            q = q.filter(DataProvenance.source_type == source_type)
        if action:
            q = q.filter(DataProvenance.action == action)
        if source_hash:
            q = q.filter(DataProvenance.source_hash == source_hash)
        total = q.count()
        rows = q.order_by(DataProvenance.id.desc()).offset((page - 1) * size).limit(size).all()
        return {
            "total": total, "page": page, "size": size,
            "rows": [row2dict(r) for r in rows],
        }
    finally:
        db.close()


@router.get("/provenance/{provenance_id}")
def get_provenance_detail(provenance_id: int):
    """获取单条溯源详情（含当前数据）"""
    db = SessionLocal()
    try:
        prov = db.query(DataProvenance).filter(DataProvenance.id == provenance_id).first()
        if not prov:
            raise HTTPException(404, "溯源记录不存在")
        result = row2dict(prov)
        result["col_labels"] = COL_LABELS
        # 附带当前数据行
        table_info = TABLE_INFO.get(prov.table_name)
        if table_info:
            model_cls = table_info["model"]
            row = db.query(model_cls).filter(model_cls.id == prov.row_id).first()
            if row:
                result["current_data"] = row2dict(row)
        return result
    finally:
        db.close()


@router.get("/{table}")
def query_table(
    table: str,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
    search: str = Query(""),
    year: Optional[int] = None,
    college_id: Optional[int] = None,
    major_id: Optional[int] = None,
):
    model = MODEL_MAP.get(table)
    if not model:
        raise HTTPException(404, f"未知表: {table}")
    db = SessionLocal()
    try:
        q = db.query(model)
        if year:
            if hasattr(model, 'year'):
                q = q.filter(model.year == year)
        if college_id and hasattr(model, 'college_id'):
            q = q.filter(model.college_id == college_id)
        if major_id and hasattr(model, 'major_id'):
            q = q.filter(model.major_id == major_id)
        if search:
            from sqlalchemy import or_
            filters = []
            for col in TABLE_INFO[table]["cols"]:
                col_attr = getattr(model, col, None)
                if col_attr and isinstance(getattr(col_attr, 'type', None), (String, Text, Unicode)):
                    filters.append(col_attr.like(f"%{search}%"))
            # College name fuzzy search for tables with college_id
            if hasattr(model, 'college_id'):
                matching_ids = [r[0] for r in db.query(College.id).filter(College.name.like(f"%{search}%")).all()]
                if matching_ids:
                    filters.append(model.college_id.in_(matching_ids))
            if filters:
                q = q.filter(or_(*filters))
        total = q.count()
        rows = q.offset((page - 1) * size).limit(size).all()
        return {"table": table, "total": total, "page": page, "size": size, "rows": [row2dict(r) for r in rows]}
    finally:
        db.close()


@router.get("/{table}/{row_id}")
def get_row(table: str, row_id: int):
    model = MODEL_MAP.get(table)
    if not model:
        raise HTTPException(404, f"未知表: {table}")
    db = SessionLocal()
    try:
        row = db.query(model).filter(model.id == row_id).first()
        if not row:
            raise HTTPException(404, "记录未找到")
        return row2dict(row)
    finally:
        db.close()


@router.post("/crawler/run-advanced", dependencies=[Depends(require_edit_token)])
def run_crawler_advanced(
    source: str = Form(...),
    year: int = Form(...),
    data_types: str = Form("daily_report,toudang"),
    college_ids: str = Form(""),
):
    """
    高级爬虫：指定数据源、年份、数据类型、院校范围。
    """
    if source not in CRAWLER_SOURCES:
        raise HTTPException(400, f"未知数据源: {source}，可用: {list(CRAWLER_SOURCES.keys())}")
    
    type_list = [t.strip() for t in data_types.split(",") if t.strip()]
    cid_list = [int(x.strip()) for x in college_ids.split(",") if x.strip()]
    
    source_info = CRAWLER_SOURCES[source]
    
    # 频率检查
    if source_info["rate_limit_days"] > 0:
        db_check = SessionLocal()
        try:
            recent = db_check.query(CrawlLog).filter(
                CrawlLog.source_name == source_info["name"],
                CrawlLog.year == year,
                CrawlLog.status == "success",
                CrawlLog.finished_at > (datetime.now() - timedelta(days=source_info["rate_limit_days"])),
            ).first()
        finally:
            db_check.close()
        if recent:
            raise HTTPException(429, f"{source_info['name']} 在{source_info['rate_limit_days']}天内已爬取过，请稍后再试")
    
    import hashlib
    hash_input = f"{source}_{year}_{data_types}_{college_ids}_{datetime.now().isoformat()}"
    source_hash = hashlib.md5(hash_input.encode()).hexdigest()[:12]
    
    db = SessionLocal()
    try:
        log_entry = CrawlLog(
            source_name=source_info["name"],
            crawl_type="|".join(type_list),
            year=year,
            province_id=1,
            status="running",
            source_hash=source_hash,
            params_json=json.dumps({"source": source, "year": year, "data_types": type_list, "college_ids": cid_list}),
            started_at=datetime.now(),
        )
        db.add(log_entry)
        db.commit()
        log_id = log_entry.id
        
        handler = get_handler(source)
        raw_results = handler(years=[year], data_types=type_list, college_ids=cid_list)
        
        if not raw_results:
            log_entry.status = "success"
            log_entry.total_records = 0
            log_entry.finished_at = datetime.now()
            db.commit()
            return {"status": "ok", "source_hash": source_hash, "inserted": 0, "discarded": 0, "conflicts": 0, "total": 0}
        
        from backend.crawler.comparator import build_key
        existing_items = []
        for dt in type_list:
            table_name = DATA_TYPE_TABLE.get(dt)
            if not table_name:
                continue
            model_map = {
                "toudang_lines": ToudangLine,
                "major_score_lines": MajorScoreLine,
                "enrollment_plans": EnrollmentPlan,
                "supplementary_recruitments": SupplementaryRecruitment,
            }
            model = model_map.get(table_name)
            if model:
                rows = db.query(model).all()
                for r in rows:
                    d = {c.name: getattr(r, c.name) for c in model.__table__.columns}
                    d["source"] = "db"
                    existing_items.append(d)
        
        dup_result = deduplicate(raw_results, existing_items, "|".join(type_list))
        
        prefix = CRAWLER_PREFIX.get(source, "爬虫_unknown")
        inserted = 0
        for item in dup_result["insert"]:
            source_tag = f"{prefix}_{source}_{item.get('data_type','unknown')}_{year}_{item.get('college_id','?')}_{source_hash[:8]}"
            item["source_url"] = source_tag
            item["province_id"] = 1
            item["year"] = year
            
            table_name = DATA_TYPE_TABLE.get(item.get("data_type", ""))
            model = None
            if table_name == "toudang_lines":
                model = ToudangLine
            elif table_name == "major_score_lines":
                model = MajorScoreLine
            elif table_name == "enrollment_plans":
                model = EnrollmentPlan
            elif table_name == "supplementary_recruitments":
                model = SupplementaryRecruitment
            
            if model:
                obj = model(**{k: item[k] for k in model.__table__.columns.keys() if k in item})
                _set_source_type(table_name, obj, db, 'crawl')
                db.add(obj)
                db.flush()
                log_provenance(db, table_name, obj.id, 'crawled', 'crawl', f'爬虫: {source_info["name"]}', source_hash=source_hash)
                inserted += 1
        
        db.commit()
        
        log_entry.status = "success"
        log_entry.total_records = len(raw_results)
        log_entry.finished_at = datetime.now()
        db.commit()
        
    except Exception as e:
        log_entry.status = "failed"
        log_entry.error_message = str(e)
        log_entry.finished_at = datetime.now()
        db.commit()
        raise HTTPException(500, f"爬取失败: {e}")
    finally:
        db.close()


@router.post("/crawler/purge", dependencies=[Depends(require_edit_token)])
def purge_crawled_data(
    source: str = Form(...),
    year: int = Form(...),
    data_types: str = Form(""),
):
    """批量清洗爬取数据"""
    prefix = CRAWLER_PREFIX.get(source, "")
    if not prefix:
        raise HTTPException(400, f"未知数据源: {source}")
    
    type_list = [t.strip() for t in data_types.split(",") if t.strip()]
    if not type_list:
        type_list = list(DATA_TYPE_TABLE.keys())
    
    db = SessionLocal()
    try:
        total_deleted = 0
        for dt in type_list:
            table_name = DATA_TYPE_TABLE.get(dt)
            if not table_name:
                continue
            model_map = {
                "toudang_lines": ToudangLine,
                "major_score_lines": MajorScoreLine,
                "enrollment_plans": EnrollmentPlan,
                "supplementary_recruitments": SupplementaryRecruitment,
            }
            model = model_map.get(table_name)
            if not model:
                continue
            rows = db.query(model).filter(
                model.source_url.like(f"{prefix}%"),
                model.year == year,
            ).all()
            for row in rows:
                db.delete(row)
                total_deleted += 1
        
        log_deleted = db.query(CrawlLog).filter(
            CrawlLog.source_name == CRAWLER_SOURCES[source]["name"],
            CrawlLog.year == year,
        ).delete()
        
        db.commit()
    finally:
        db.close()
    return {"status": "ok", "deleted": total_deleted, "logs_deleted": log_deleted}


# ── 数据溯源辅助函数 ──

def log_provenance(db, table_name, row_id, action, source_type, source_detail=None, field_changes=None, source_hash=None):
    """记录数据溯源日志"""
    log = DataProvenance(
        table_name=table_name,
        row_id=row_id,
        action=action,
        source_type=source_type,
        source_detail=source_detail,
        field_changes=field_changes,
        source_hash=source_hash,
        created_at=datetime.now(),
    )
    db.add(log)


def _set_source_type(table_name, obj, db, source_type):
    """在目标对象上设置 source_type 和 updated_at（如果表有这些字段）"""
    if hasattr(obj, 'source_type'):
        setattr(obj, 'source_type', source_type)
    if hasattr(obj, 'updated_at'):
        setattr(obj, 'updated_at', datetime.now())


@router.post("/{table}", dependencies=[Depends(require_edit_token)])
def create_row(table: str, data: dict = Body(...)):
    model = MODEL_MAP.get(table)
    if not model:
        raise HTTPException(404, f"未知表: {table}")
    db = SessionLocal()
    try:
        # Auto-set province_id for Yunnan
        if hasattr(model, 'province_id') and 'province_id' not in data:
            data['province_id'] = 1
        obj = model(**data)
        _set_source_type(table, obj, db, 'manual')
        db.add(obj)
        db.commit()
        db.refresh(obj)
        log_provenance(db, table, obj.id, 'created', 'manual', '手工录入')
        db.commit()
        return {"status": "ok", "id": obj.id}
    except Exception as e:
        db.rollback()
        raise HTTPException(400, f"创建失败: {e}")
    finally:
        db.close()


@router.put("/{table}/{row_id}", dependencies=[Depends(require_edit_token)])
def update_row(table: str, row_id: int, data: dict = Body(...)):
    model = MODEL_MAP.get(table)
    if not model:
        raise HTTPException(404, f"未知表: {table}")
    db = SessionLocal()
    try:
        obj = db.query(model).filter(model.id == row_id).first()
        if not obj:
            raise HTTPException(404, "记录未找到")
        # Capture old values for provenance
        changes = {}
        for k, v in data.items():
            if hasattr(obj, k):
                old = getattr(obj, k)
                if str(old) != str(v):
                    changes[k] = {"old": str(old) if old is not None else None, "new": str(v)}
                setattr(obj, k, v)
        _set_source_type(table, obj, db, 'edit')
        db.commit()
        if changes:
            log_provenance(db, table, row_id, 'updated', 'edit', '数据编辑', changes)
            db.commit()
        return {"status": "ok", "id": row_id}
    except Exception as e:
        db.rollback()
        raise HTTPException(400, f"更新失败: {e}")
    finally:
        db.close()


@router.delete("/{table}/{row_id}", dependencies=[Depends(require_edit_token)])
def delete_row(table: str, row_id: int):
    model = MODEL_MAP.get(table)
    if not model:
        raise HTTPException(404, f"未知表: {table}")
    db = SessionLocal()
    try:
        obj = db.query(model).filter(model.id == row_id).first()
        if not obj:
            raise HTTPException(404, "记录未找到")
        log_provenance(db, table, row_id, 'deleted', getattr(obj, 'source_type', 'unknown') or 'unknown', '数据删除')
        db.delete(obj)
        db.commit()
        return {"status": "ok", "deleted": row_id}
    except Exception as e:
        db.rollback()
        raise HTTPException(400, f"删除失败: {e}")
    finally:
        db.close()


# ─────────────────────────────────
# 3. 爬虫管理
# ─────────────────────────────────

@router.post("/crawler/run", dependencies=[Depends(require_edit_token)])
def run_crawler(years: str = Form("2024,2025")):
    try:
        from backend.crawler.yunnan_crawler import YNZSCrawler
        year_list = [int(y.strip()) for y in years.split(",")]
        crawler = YNZSCrawler()
        crawler.run(year_list)
        return {"status": "ok", "message": f"爬取完成: {years}"}
    except Exception as e:
        raise HTTPException(500, f"爬虫运行失败: {e}")


@router.post("/crawler/score-segments", dependencies=[Depends(require_edit_token)])
def run_score_segment_crawler(years: str = Form("2023,2024,2025")):
    try:
        from backend.crawler.score_segment_crawler import crawl_and_update
        from backend.models.schemas import Province, SessionLocal
        db = SessionLocal()
        try:
            yn = db.query(Province).filter_by(name="云南省").first()
        finally:
            db.close()
        if not yn:
            raise HTTPException(400, "云南省未找到")
        year_list = [int(y.strip()) for y in years.split(",")]
        results = crawl_and_update(yn.id, year_list)
        return {
            "status": "ok",
            "message": f"一分一段表更新完成: {years}",
            "details": [
                f"{r['year']} {r['category']}: {r['total_candidates']}人"
                for r in results
            ],
        }
    except Exception as e:
        raise HTTPException(500, f"一分一段表更新失败: {e}")


# ─────────────────────────────────
# 辅助函数
# ─────────────────────────────────

def clean_cell(v):
    if v is None:
        return ""
    s = str(v).strip().replace("\n", " ").replace("\r", "")
    return s


def row2dict(row):
    d = {}
    for col in row.__table__.columns.keys():
        val = getattr(row, col)
        if isinstance(val, (datetime, date)):
            val = str(val)
        d[col] = val
    return d


def _detect_table(fields: List[str], sample_rows: List[dict]) -> str:
    text = " ".join(fields).lower()
    if any(k in text for k in ["征集", "缺额", "补录", "supplementary"]):
        return "supplementary_recruitments"
    if any(k in text for k in ["专业", "major"]):
        if any(k in text for k in ["线", "分", "score", "rank"]):
            return "major_score_lines"
        return "majors"
    if any(k in text for k in ["投档", "toudang", "录取"]):
        return "toudang_lines"
    if any(k in text for k in ["计划", "招生", "计划数"]):
        return "enrollment_plans"
    if any(k in text for k in ["院校", "college", "学校", "大学", "name", "校名"]):
        return "colleges"
    if any(k in text for k in ["批次", "batch"]):
        return "batches"
    return ""


MAPPING_RULES = {
    "colleges": {
        "college": "name", "院校": "name", "名称": "name", "校名": "name",
        "代码": "code", "code": "code", "院校代码": "code",
        "所在地": "location", "location": "location", "地区": "location",
        "层次": "level", "level": "level", "类型": "level",
        "性质": "nature", "nature": "nature", "公办": "nature",
    },
    "toudang_lines": {
        "年份": "year", "year": "year",
        "院校代码": "college_id", "college_id": "college_id", "院校ID": "college_id",
        "院校名称": "college_name", "院校名": "college_name", "college_name": "college_name", "学校名称": "college_name",
        "批次": "batch_id", "batch_id": "batch_id",
        "批次名称": "batch_name", "batch_name": "batch_name",
        "最低分": "min_score", "min_score": "min_score", "投档分": "min_score",
        "最低位次": "min_rank", "min_rank": "min_rank", "位次": "min_rank",
        "最高分": "max_score", "max_score": "max_score",
        "平均分": "avg_score", "avg_score": "avg_score",
        "科类": "student_category", "类别": "student_category", "科类名称": "student_category",
        "录取人数": "enrollment_count", "enrollment_count": "enrollment_count",
    },
    "supplementary_recruitments": {
        "年份": "year", "year": "year",
        "院校代码": "college_id", "college_id": "college_id",
        "院校名称": "college_name", "院校名": "college_name", "college_name": "college_name",
        "专业代码": "major_id", "major_id": "major_id",
        "专业名称": "major_name", "major_name": "major_name",
        "批次": "batch_id", "batch_id": "batch_id",
        "批次名称": "batch_name", "batch_name": "batch_name",
        "科类": "student_category",
        "缺额": "vacancy_count", "计划数": "vacancy_count",
        "分数要求": "score_requirement",
        "轮次": "round_number", "round": "round_number",
    },
    "enrollment_plans": {
        "年份": "year", "year": "year",
        "院校代码": "college_id", "college_id": "college_id",
        "院校名称": "college_name", "院校名": "college_name", "college_name": "college_name",
        "专业代码": "major_id", "major_id": "major_id",
        "专业名称": "major_name", "major_name": "major_name",
        "批次": "batch_id", "batch_id": "batch_id",
        "批次名称": "batch_name", "batch_name": "batch_name",
        "科类": "student_category",
        "计划数": "planned_count", "planned_count": "planned_count",
        "学费": "tuition_fee", "tuition_fee": "tuition_fee",
        "学制": "study_duration", "study_duration": "study_duration",
    },
}


def _map_fields(fields: List[str], table: str) -> dict:
    rules = MAPPING_RULES.get(table, {})
    mapped = {}
    for f in fields:
        clean = f.strip()
        if clean in rules:
            mapped[clean] = rules[clean]
        elif clean.lower() in {k.lower() for k in rules}:
            for k, v in rules.items():
                if clean.lower() == k.lower():
                    mapped[clean] = v
                    break
        else:
            mapped[clean] = clean
    return mapped


def _normalize_rows(rows: List[dict], mapping: dict, table: str) -> List[dict]:
    out = []
    for row in rows:
        nr = {}
        for src, tgt in mapping.items():
            if src in row:
                nr[tgt] = row[src]
        if nr:
            out.append(nr)
    return out


def _parse_value(field: str, raw: Any) -> Any:
    if raw is None or raw == "":
        return None
    if field in ("year", "college_id", "major_id", "batch_id", "province_id",
                  "planned_count", "enrollment_count", "round_number", "vacancy_count",
                  "study_duration", "min_rank", "rank_requirement"):
        try:
            return int(float(raw))
        except (ValueError, TypeError):
            return None
    if field in ("min_score", "max_score", "avg_score", "score_requirement", "tuition_fee"):
        try:
            return float(raw)
        except (ValueError, TypeError):
            return None
    if field == "announcement_date":
        try:
            return datetime.strptime(raw.strip(), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return None
    return raw
