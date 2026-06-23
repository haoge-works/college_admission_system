"""Refresh stored min_rank in ToudangLine and MajorScoreLine from ScoreRankSegment."""

import sys
sys.path.insert(0, '.')

from backend.models.schemas import SessionLocal, ToudangLine, MajorScoreLine, ScoreRankSegment
from backend.learning.score_rank_model import norm_cat

from collections import defaultdict


def count_rows(db, model_cls, label):
    rows = db.query(model_cls).filter(
        model_cls.min_score.isnot(None),
        model_cls.province_id == 1,
    ).all()
    total = len(rows)
    updated = 0
    skipped = 0
    not_found = 0
    errors = 0
    stats = defaultdict(int)

    for row in rows:
        cat = norm_cat(row.student_category or "理工")
        seg = db.query(ScoreRankSegment).filter(
            ScoreRankSegment.year == row.year,
            ScoreRankSegment.province_id == 1,
            ScoreRankSegment.category == cat,
            ScoreRankSegment.score == int(row.min_score),
        ).first()
        if seg is None:
            not_found += 1
            continue
        correct_rank = seg.cumulative
        if row.min_rank == correct_rank:
            skipped += 1
            continue
        try:
            old_val = row.min_rank
            row.min_rank = correct_rank
            updated += 1
            stats[(row.year, cat)] += 1
        except Exception:
            errors += 1

    return {
        "label": label,
        "total": total,
        "updated": updated,
        "skipped": skipped,
        "not_found": not_found,
        "errors": errors,
        "stats": dict(stats),
    }


def main():
    db = SessionLocal()
    try:
        toudang_count = db.query(ToudangLine).count()
        major_count = db.query(MajorScoreLine).count()
        seg_count = db.query(ScoreRankSegment).count()
        print(f"ScoreRankSegment records: {seg_count}")
        print(f"ToudangLine rows: {toudang_count}")
        print(f"MajorScoreLine rows: {major_count}")
        print()

        # Refresh ToudangLine
        result1 = count_rows(db, ToudangLine, "ToudangLine")
        print(f"=== {result1['label']} ===")
        print(f"  total={result1['total']}, updated={result1['updated']}, skipped={result1['skipped']}, not_found={result1['not_found']}, errors={result1['errors']}")
        if result1['updated'] > 0:
            print("  updated by (year, category):", sorted(result1['stats'].items()))

        # Refresh MajorScoreLine
        result2 = count_rows(db, MajorScoreLine, "MajorScoreLine")
        print(f"=== {result2['label']} ===")
        print(f"  total={result2['total']}, updated={result2['updated']}, skipped={result2['skipped']}, not_found={result2['not_found']}, errors={result2['errors']}")
        if result2['updated'] > 0:
            print("  updated by (year, category):", sorted(result2['stats'].items()))

        db.commit()
        print("\nAll changes committed.")
    except Exception:
        db.rollback()
        print("ERROR: rolled back")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
