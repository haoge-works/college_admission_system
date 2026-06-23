"""Import 西南林业大学 2025 (文史) data from XLSX."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import openpyxl
from backend.models.schemas import (
    SessionLocal, ToudangLine, MajorScoreLine,
    Major, ScoreRankSegment, College, Batch
)
from datetime import datetime

COLLEGE_ID = 315
BATCH_ID = 11
PROVINCE_ID = 1
YEAR = 2025
STUDENT_CATEGORY = "文史"
SR_CATEGORY = "文史"
SOURCE_URL = "西南林业大学2025专业录取分数线"

XLSX_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..",
    "data", "daily_reports", "西南林业大学",
    "screencapture-zb-swfu-edu-cn-lnfs-htm-2026-06-02-20_18_19(1).xlsx"
)


def parse_xlsx():
    """Parse Sheet1 rows 14-27 -> list of (major_name, max_score, min_score)"""
    wb = openpyxl.load_workbook(XLSX_PATH)
    ws = wb["Sheet1"]
    records = []
    seen = set()
    for i in range(14, 28):
        major_name = ws.cell(row=i, column=5).value
        max_score = ws.cell(row=i, column=7).value
        min_score = ws.cell(row=i, column=9).value
        if major_name and isinstance(min_score, (int, float)):
            name = str(major_name).strip()
            if name not in seen:
                seen.add(name)
                records.append((name, float(max_score), float(min_score)))
    return records


def get_rank_from_score(db, score):
    row = (
        db.query(ScoreRankSegment)
        .filter(
            ScoreRankSegment.year == YEAR,
            ScoreRankSegment.category == SR_CATEGORY,
            ScoreRankSegment.score == int(score)
        )
        .first()
    )
    if row:
        return row.cumulative
    row = (
        db.query(ScoreRankSegment)
        .filter(
            ScoreRankSegment.year == YEAR,
            ScoreRankSegment.category == SR_CATEGORY,
            ScoreRankSegment.score <= int(score)
        )
        .order_by(ScoreRankSegment.score.desc())
        .first()
    )
    if row:
        return row.cumulative
    return None


def main():
    records = parse_xlsx()
    print(f"解析到 {len(records)} 个专业:\n")
    for name, hi, lo in records:
        print(f"  {name}: {int(lo)}-{int(hi)}")
    print()

    db = SessionLocal()
    try:
        college = db.query(College).filter(College.id == COLLEGE_ID).first()
        if not college:
            print(f"未找到院校 id={COLLEGE_ID}")
            return
        batch = db.query(Batch).filter(Batch.id == BATCH_ID).first()
        print(f"院校: {college.name} (id={college.id})")
        print(f"批次: {batch.name} (id={batch.id})")

        # Major lookup
        major_map = {}
        for name, _, _ in records:
            major = db.query(Major).filter(Major.name == name).first()
            if major:
                major_map[name] = major.id
            else:
                print(f"  专业未找到: {name}")

        # Insert ToudangLine aggregate
        all_scores = [lo for _, _, lo in records]
        min_score = min(all_scores)
        max_score = max(all_scores)
        avg_score = sum(all_scores) / len(all_scores)

        existing_td = db.query(ToudangLine).filter(
            ToudangLine.college_id == COLLEGE_ID,
            ToudangLine.year == YEAR,
            ToudangLine.batch_id == BATCH_ID,
            ToudangLine.student_category == STUDENT_CATEGORY,
        ).first()

        if existing_td:
            print(f"投档线已存在 (id={existing_td.id})，跳过")
            if existing_td.avg_score is None:
                existing_td.avg_score = round(avg_score, 2)
                existing_td.source_url = SOURCE_URL
                existing_td.min_rank = get_rank_from_score(db, min_score)
                print(f"  -> 回填 avg_score={existing_td.avg_score}, min_rank={existing_td.min_rank}")
        else:
            td = ToudangLine(
                year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
                batch_id=BATCH_ID, student_category=STUDENT_CATEGORY,
                min_score=min_score, max_score=max_score,
                avg_score=round(avg_score, 2),
                source_url=SOURCE_URL, source_type="manual",
                created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
            )
            db.add(td)
            db.flush()
            print(f"投档线已插入 (id={td.id}): {min_score}-{max_score} avg={avg_score:.2f}")

        # Insert MajorScoreLine
        inserted = 0
        ranked = 0
        skipped = 0
        for name, hi, lo in records:
            mid = major_map.get(name)
            if not mid:
                skipped += 1
                continue

            existing_ms = db.query(MajorScoreLine).filter(
                MajorScoreLine.college_id == COLLEGE_ID,
                MajorScoreLine.major_id == mid,
                MajorScoreLine.year == YEAR,
                MajorScoreLine.batch_id == BATCH_ID,
                MajorScoreLine.student_category == STUDENT_CATEGORY,
            ).first()

            if existing_ms:
                print(f"  SKIP {name} (已有 id={existing_ms.id})")
                skipped += 1
                continue

            min_rank = get_rank_from_score(db, lo)
            if min_rank:
                ranked += 1

            ms = MajorScoreLine(
                year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
                major_id=mid, batch_id=BATCH_ID, student_category=STUDENT_CATEGORY,
                min_score=lo, max_score=hi,
                avg_score=round((lo + hi) / 2, 2),
                min_rank=min_rank,
                source_url=SOURCE_URL, source_type="manual",
                updated_at=datetime.utcnow(),
            )
            db.add(ms)
            inserted += 1
            print(f"  INSERT {name}: {int(lo)}-{int(hi)}, rank={min_rank}")

        db.commit()
        print(f"\n完成: 投档线 1 条, 专业分数线 {inserted} 条 ({ranked} 条含位次, {skipped} 条跳过)")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
