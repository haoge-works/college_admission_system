"""Import 云南师范大学 2025 (文史) data from XLSX files."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import openpyxl
from backend.models.schemas import (
    SessionLocal, EnrollmentPlan, MajorScoreLine,
    Major, ScoreRankSegment, College
)
import sqlalchemy as sa

COLLEGE_ID = 319  # 云南师范大学
BATCH_ID = 11     # 本科批B段
PROVINCE_ID = 1   # 云南省
YEAR = 2025
STUDENT_CATEGORY = "历史类"
SOURCE_URL = "云南师范大学_2025_文史"
SR_CATEGORY = "文史"  # ScoreRankSegment category

BASE = r"E:\college_admission_system\college_admission_system\data\daily_reports\云南师范大学2025年招生计划及各专业录取分数线"

def parse_plan_xlsx():
    """Parse enrollment plan XLSX -> list of (major_name, planned_count)"""
    f = os.path.join(BASE, "screencapture-jh-ynnu-edu-cn-2026-05-30-15_05_48.xlsx")
    wb = openpyxl.load_workbook(f)
    ws = wb['Sheet1']
    records = []
    for row in ws.iter_rows(min_row=5, max_row=ws.max_row, values_only=True):
        major_name = row[7]  # column H = 专业
        planned_count = row[13]  # column N = 计划数
        if major_name and isinstance(planned_count, (int, float)) and planned_count > 0:
            records.append((str(major_name).strip(), int(planned_count)))
    return records

def parse_score_xlsx():
    """Parse score lines XLSX -> list of (major_name, min_score, avg_score, max_score, count)"""
    f = os.path.join(BASE, "screencapture-jh-ynnu-edu-cn-score-aspx-2026-05-30-15_08_32.xlsx")
    wb = openpyxl.load_workbook(f)
    ws = wb['Sheet1']
    records = []

    # Section 1: rows 3-26 (0-indexed), standard layout
    for row in ws.iter_rows(min_row=3, max_row=26, values_only=True):
        vals = list(row)
        major_name = vals[9]
        min_score = vals[12]
        avg_score = vals[13]
        max_score = vals[15]
        count = vals[16]
        if major_name and isinstance(min_score, (int, float)):
            records.append((
                str(major_name).strip(),
                float(min_score), float(avg_score) if avg_score else None,
                float(max_score) if max_score else None,
                int(count) if count else None
            ))

    # Section 2: rows 29-42 (0-indexed), different column layout
    for row in ws.iter_rows(min_row=29, max_row=42, values_only=True):
        vals = list(row)
        major_name = vals[5]
        min_score = vals[9]   # 最低投档分
        avg_score = vals[11]  # 平均投档分
        max_score = vals[12]  # 最高投档分
        count = vals[13]      # 录取数
        if major_name and isinstance(min_score, (int, float)):
            records.append((
                str(major_name).strip(),
                float(min_score), float(avg_score) if avg_score else None,
                float(max_score) if max_score else None,
                int(count) if count else None
            ))
    return records

def get_or_create_major(db, name):
    """Find major by name or create it."""
    major = db.query(Major).filter(Major.name == name).first()
    if major:
        return major.id
    # Create new major
    major = Major(name=name, code=name)
    db.add(major)
    db.flush()
    print(f"  Created new major: {name} -> id={major.id}")
    return major.id

def get_rank_from_score(db, score):
    """Look up cumulative rank from ScoreRankSegment for a given score."""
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
    db = SessionLocal()

    # Parse data
    plan_records = parse_plan_xlsx()
    score_records = parse_score_xlsx()
    print(f"Parsed {len(plan_records)} plan records, {len(score_records)} score records")

    # Build unique major name list
    all_majors = set()
    for name, _ in plan_records:
        all_majors.add(name)
    for name, *_ in score_records:
        all_majors.add(name)
    print(f"Unique majors: {len(all_majors)}")

    # Create missing majors first
    major_ids = {}
    for name in sorted(all_majors):
        major_ids[name] = get_or_create_major(db, name)

    # Import enrollment plans
    existing = set()
    rows = db.execute(
        sa.text("SELECT major_id FROM enrollment_plans WHERE college_id=:cid AND year=:yr AND batch_id=:bid AND student_category=:cat"),
        {"cid": COLLEGE_ID, "yr": YEAR, "bid": BATCH_ID, "cat": STUDENT_CATEGORY}
    ).fetchall()
    for r in rows:
        existing.add(r[0])

    plans_inserted = 0
    for name, count in plan_records:
        mid = major_ids[name]
        if mid in existing:
            print(f"  Skipping existing plan: {name}")
            continue
        plan = EnrollmentPlan(
            year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
            major_id=mid, batch_id=BATCH_ID, student_category=STUDENT_CATEGORY,
            planned_count=count, source_url=SOURCE_URL, source_type='manual'
        )
        db.add(plan)
        plans_inserted += 1

    db.commit()
    print(f"Inserted {plans_inserted} new enrollment plans")

    # Import major score lines
    existing_scores = set()
    rows = db.execute(
        sa.text("SELECT major_id FROM major_score_lines WHERE college_id=:cid AND year=:yr AND batch_id=:bid AND student_category=:cat"),
        {"cid": COLLEGE_ID, "yr": YEAR, "bid": BATCH_ID, "cat": STUDENT_CATEGORY}
    ).fetchall()
    for r in rows:
        existing_scores.add(r[0])

    scores_inserted = 0
    scores_ranked = 0
    for name, min_s, avg_s, max_s, count in score_records:
        mid = major_ids.get(name)
        if not mid:
            print(f"  Skipping {name}: no major_id")
            continue
        if mid in existing_scores:
            print(f"  Skipping existing score: {name}")
            continue
        min_rank = get_rank_from_score(db, min_s)
        if min_rank:
            scores_ranked += 1
        score = MajorScoreLine(
            year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
            major_id=mid, batch_id=BATCH_ID, student_category=STUDENT_CATEGORY,
            min_score=min_s, min_rank=min_rank, avg_score=avg_s,
            max_score=max_s, enrollment_count=count,
            source_url=SOURCE_URL, source_type='manual'
        )
        db.add(score)
        scores_inserted += 1

    db.commit()
    print(f"Inserted {scores_inserted} new major_score_lines ({scores_ranked} with min_rank)")

    # Summary
    total_plans = db.query(EnrollmentPlan).filter(
        EnrollmentPlan.college_id == COLLEGE_ID,
        EnrollmentPlan.year == YEAR
    ).count()
    total_scores = db.query(MajorScoreLine).filter(
        MajorScoreLine.college_id == COLLEGE_ID,
        MajorScoreLine.year == YEAR
    ).count()
    print(f"\nTotal for 云南师范大学 2025: {total_plans} plans, {total_scores} score lines")
    db.close()

if __name__ == '__main__':
    main()
