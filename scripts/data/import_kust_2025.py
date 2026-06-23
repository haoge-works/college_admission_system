"""Import 昆明理工大学 2025 data from two PDFs.

PDF1: 高职本科 (2 pages, 云南 文史+理工)
PDF2: 普通本科分省 (65 pages, 仅取 云南 行)
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pdfplumber
from backend.models.schemas import (
    SessionLocal, ToudangLine, MajorScoreLine,
    College, Major, Batch,
)
from datetime import datetime

COLLEGE_ID = 313
BATCH_ID = 11
PROVINCE_ID = 1
YEAR = 2025
SRC_PDF1 = "昆明理工大学2025高职本科"
SRC_PDF2 = "昆明理工大学2025普通本科"
CAT_MAP = {"文史类": "文史", "历史类": "文史", "理工类": "理工", "物理类": "理工"}
VALID_CATS = set(CAT_MAP.keys()) | {"文史", "理工"}

BASE = os.path.join(
    os.path.dirname(__file__), "..", "..",
    "data", "daily_reports", "昆明理工大学2025年普通本科分省分专业录取分数",
)
PDF1 = os.path.join(BASE, "B413ABE380F06211347E66F3978_D839A04D_D983.pdf")
PDF2 = os.path.join(BASE, "DC6CDD2532B9BD2C15EF269E10E_BA46E7DC_4454F.pdf")


def norm_cat(raw: str) -> str:
    if not raw:
        return ""
    raw = raw.strip()
    return CAT_MAP.get(raw, raw)


def is_yunnan(prov: str) -> bool:
    if not prov:
        return False
    p = str(prov).strip()
    return p == "云南" or p == "53"


def parse_pdf1():
    """Parse PDF1 -> list of (category, major, min_score, min_rank, max_score, max_rank)"""
    records = []
    with pdfplumber.open(PDF1) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for tbl in tables:
                for row in tbl[1:]:
                    if len(row) < 11:
                        continue
                    prov, batch_type, yr, academy, cat, major, subj_req = row[:7]
                    min_s, min_r, max_s, max_r = row[7:11]
                    if not is_yunnan(prov):
                        continue
                    cat = norm_cat(cat)
                    if cat not in ("文史", "理工") or not major:
                        continue
                    try:
                        min_s = float(min_s) if min_s else None
                        min_r = int(min_r) if min_r and str(min_r).strip().isdigit() else None
                        max_s = float(max_s) if max_s else None
                        max_r = int(max_r) if max_r and str(max_r).strip().isdigit() else None
                    except (ValueError, TypeError):
                        continue
                    records.append((cat, str(major).strip(), min_s, min_r, max_s, max_r))
    return records


def parse_pdf2():
    """Parse PDF2 (65 pages) -> filter for Yunnan rows"""
    records = []
    with pdfplumber.open(PDF2) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            if not tables:
                continue
            for tbl in tables:
                for row in tbl[1:]:
                    if len(row) < 10:
                        continue
                    prov, batch_type, academy, cat, major, subj_req = row[:6]
                    min_s, min_r, max_s, max_r = row[6:10]
                    if not is_yunnan(prov):
                        continue
                    cat = norm_cat(cat)
                    if cat not in ("文史", "理工") or not major:
                        continue
                    try:
                        min_s = float(min_s) if min_s else None
                        min_r = int(min_r) if min_r and str(min_r).strip().isdigit() else None
                        max_s = float(max_s) if max_s else None
                        max_r = int(max_r) if max_r and str(max_r).strip().isdigit() else None
                    except (ValueError, TypeError):
                        continue
                    records.append((cat, str(major).strip(), min_s, min_r, max_s, max_r))
    return records


def main():
    records_pdf1 = parse_pdf1()
    records_pdf2 = parse_pdf2()
    print(f"PDF1 (高职): {len(records_pdf1)} 条")
    print(f"PDF2 (普通): {len(records_pdf2)} 条")

    # Merge both sources, dedup by (cat, major) keeping first occurrence
    seen = set()
    all_records = []
    for rec in records_pdf1 + records_pdf2:
        key = (rec[0], rec[1])
        if key not in seen:
            seen.add(key)
            all_records.append(rec)
    print(f"合并去重后: {len(all_records)} 条\n")

    # Group by category
    by_cat: dict[str, list] = {}
    for rec in all_records:
        by_cat.setdefault(rec[0], []).append(rec)
    for cat, items in by_cat.items():
        print(f"  {cat}: {len(items)} 个专业")
        for item in items:
            print(f"    {item[1]}: {int(item[2])} -> rank={item[3]}")

    db = SessionLocal()
    try:
        college = db.query(College).filter(College.id == COLLEGE_ID).first()
        batch = db.query(Batch).filter(Batch.id == BATCH_ID).first()
        print(f"\n院校: {college.name} (id={college.id})")
        print(f"批次: {batch.name} (id={batch.id})")

        # Map major names
        major_map = {}
        for _, name, _, _, _, _ in all_records:
            major = db.query(Major).filter(Major.name == name).first()
            if major:
                major_map[name] = major.id
            else:
                print(f"  专业未找到: {name}")

        # Determine source_url per record
        def source_for(name):
            if any(name == n for _, n, _, _, _, _ in records_pdf1):
                return SRC_PDF1
            return SRC_PDF2

        # Insert MajorScoreLine
        inserted = 0
        skipped = 0
        for cat, name, lo, lo_r, hi, hi_r in all_records:
            mid = major_map.get(name)
            if not mid:
                skipped += 1
                continue

            existing_ms = db.query(MajorScoreLine).filter(
                MajorScoreLine.college_id == COLLEGE_ID,
                MajorScoreLine.major_id == mid,
                MajorScoreLine.year == YEAR,
                MajorScoreLine.batch_id == BATCH_ID,
                MajorScoreLine.student_category == cat,
            ).first()

            if existing_ms:
                print(f"  SKIP {name} ({cat}) - 已有 id={existing_ms.id}")
                skipped += 1
                continue

            src = source_for(name)
            ms = MajorScoreLine(
                year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
                major_id=mid, batch_id=BATCH_ID, student_category=cat,
                min_score=lo, min_rank=lo_r,
                max_score=hi, max_rank=hi_r,
                avg_score=round((lo + hi) / 2, 2) if lo and hi else None,
                source_url=src, source_type="manual",
                updated_at=datetime.utcnow(),
            )
            db.add(ms)
            inserted += 1
            rank_str = f" rank_lo={lo_r}" if lo_r else ""
            src_label = src.split("2025")[1] if "2025" in src else src
            print(f"  INSERT {name} ({cat}): {int(lo)}-{int(hi)}{rank_str} [{src_label}]")

        # Insert/update ToudangLine per category
        for cat, items in by_cat.items():
            scores = [it[2] for it in items if it[2] is not None]
            if not scores:
                continue
            min_s = min(scores)
            max_s = max(scores)
            avg_s = sum(scores) / len(scores)
            # min_rank = lowest score's rank (worst rank)
            min_r = None
            for it in items:
                if it[2] == min_s and it[3]:
                    min_r = it[3]
                    break

            existing_td = db.query(ToudangLine).filter(
                ToudangLine.college_id == COLLEGE_ID,
                ToudangLine.year == YEAR,
                ToudangLine.student_category == cat,
            ).first()

            if existing_td:
                # Update existing
                existing_td.min_score = min_s
                existing_td.max_score = max_s
                existing_td.avg_score = round(avg_s, 2)
                existing_td.min_rank = min_r
                existing_td.source_url = SRC_PDF1 + "+" + SRC_PDF2
                print(f"  UPDATE ToudangLine ({cat}): {min_s}-{max_s} avg={avg_s:.2f} rank={min_r}")
            else:
                td = ToudangLine(
                    year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
                    batch_id=BATCH_ID, student_category=cat,
                    min_score=min_s, max_score=max_s,
                    avg_score=round(avg_s, 2), min_rank=min_r,
                    source_url=SRC_PDF1 + "+" + SRC_PDF2, source_type="manual",
                    created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
                )
                db.add(td)
                print(f"  INSERT ToudangLine ({cat}): {min_s}-{max_s} avg={avg_s:.2f} rank={min_r}")

        db.commit()
        print(f"\n完成: MajorScoreLine {inserted} 条, 跳过 {skipped} 条")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
