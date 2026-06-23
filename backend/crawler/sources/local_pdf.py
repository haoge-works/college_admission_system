"""
本地PDF扫描器：扫描 SOURCE_DOC_ROOT 下的 PDF，调用 pdf_parser.py 解析未入库的 PDF。
"""
import os, sys, re, json
from datetime import date
from typing import List, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from backend.crawler.pdf_parser import AdmissionReportParser, SupplementaryParser
from backend.crawler.registry import SOURCE_PREFIX
from backend.core.constants import SOURCE_DOC_ROOT, PROJECT_ROOT


# PDF 数据目录：优先 SOURCE_DOC_ROOT（可被环境变量覆盖），回退项目 data 目录
DATA_ROOTS = [SOURCE_DOC_ROOT]
if os.path.join(PROJECT_ROOT, "data") != SOURCE_DOC_ROOT:
    DATA_ROOTS.append(os.path.join(PROJECT_ROOT, "data"))

# 文件索引缓存路径
INDEX_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "daily_reports", "file_index.json")


def _scan_pdfs():
    """扫描目录，返回所有 PDF 文件列表及其元数据"""
    files = []
    for root in DATA_ROOTS:
        if not os.path.exists(root):
            continue
        for year_dir in sorted(os.listdir(root)):
            year_path = os.path.join(root, year_dir)
            if not os.path.isdir(year_path):
                continue
            # 从目录名提取年份
            ym = re.search(r"(20\d{2})", year_dir)
            year = int(ym.group(1)) if ym else 0
            for fname in sorted(os.listdir(year_path)):
                if not fname.endswith(".pdf"):
                    continue
                fpath = os.path.join(year_path, fname)
                fsize = os.path.getsize(fpath)
                # 推断文件类型
                ftype = "toudang"  # default
                if "征集" in fname:
                    ftype = "supplementary"
                elif "投档" in fname:
                    ftype = "toudang"
                elif "分数段" in fname:
                    ftype = "score_segment"
                elif "优师" in fname or "免费" in fname:
                    ftype = "special"
                files.append({
                    "path": fpath,
                    "filename": fname,
                    "year": year,
                    "type": ftype,
                    "size": fsize,
                })
    return files


def build_index():
    """生成文件索引 JSON"""
    files = _scan_pdfs()
    index = []
    for f in files:
        source_tag = None
        if f["type"] == "toudang":
            source_tag = f"本地PDF_日报_{f['filename'].replace('.pdf','')}"
        elif f["type"] == "supplementary":
            source_tag = f"本地PDF_征集_{f['filename'].replace('.pdf','')}"
        elif f["type"] == "score_segment":
            ym = re.search(r"(20\d{2})", f["filename"])
            y = ym.group(1) if ym else "0000"
            source_tag = f"一分一段_{y}"
        index.append({**f, "source_tag": source_tag, "parsed": False})
    
    os.makedirs(os.path.dirname(INDEX_PATH), exist_ok=True)
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    return index


def load_index():
    """加载文件索引"""
    if not os.path.exists(INDEX_PATH):
        return build_index()
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def crawl_local_pdf(years: Optional[List[int]] = None,
                    data_types: Optional[List[str]] = None,
                    college_ids: Optional[List[int]] = None,
                    **kwargs) -> List[dict]:
    """
    扫描本地 PDF，对未入库的文件进行解析。
    返回 CrawlResultItem 列表。
    """
    from backend.models.schemas import SessionLocal, ToudangLine, SupplementaryRecruitment, College
    
    index = load_index()
    db = SessionLocal()
    results = []
    
    for entry in index:
        # 年份过滤
        if years and entry["year"] not in years:
            continue
        # 类型过滤
        dt = entry["type"]
        if data_types:
            type_map = {"toudang": "daily_report", "supplementary": "supplementary"}
            mapped = type_map.get(dt, dt)
            if mapped not in data_types:
                continue
        # 检查是否已入库 (用 source_tag 查)
        if entry.get("parsed"):
            continue
        tag = entry.get("source_tag", "")
        if not tag:
            continue
        
        # 检查数据库是否已有此 source_tag 的记录
        existing = None
        if dt == "toudang":
            existing = db.query(ToudangLine).filter(ToudangLine.source_url == tag).first()
        elif dt == "supplementary":
            existing = db.query(SupplementaryRecruitment).filter(
                SupplementaryRecruitment.source_url == tag
            ).first()
        
        if existing:
            entry["parsed"] = True
            continue
        
        # 解析 PDF
        try:
            if dt == "toudang":
                parser = AdmissionReportParser()
                items = parser.parse_file(entry["path"])
            elif dt == "supplementary":
                parser = SupplementaryParser()
                items = parser.parse_file(entry["path"])
            else:
                continue
            
            if items:
                entry["parsed"] = True
                for it in items:
                    if hasattr(it, "_asdict"):
                        row = it._asdict()
                    elif isinstance(it, dict):
                        row = it
                    else:
                        row = dict(it)
                    row["source_url"] = tag
                    row["source"] = "local_pdf"
                    results.append(row)
        except Exception as e:
            print(f"  Parse failed: {entry['filename']}: {e}")
    
    # 更新索引
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    
    db.close()
    return results
