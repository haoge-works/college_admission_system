"""Fill missing scores in score_rank_segments for continuous data from 180 up.

Strategy:
- Walk each (year, category) from max_score down to 180
- Already-existing individual scores: keep as-is
- Group records (gap to next > 1): distribute their count evenly across the group range
- Below lowest known record (when it's > 180): fill with count=0, cum frozen
- Recompute cumulative from top to bottom after all counts are assigned
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.models.schemas import SessionLocal, ScoreRankSegment

PID = 1
MIN_SCORE = 180


def distribute(total, slots):
    """Distribute `total` items across `slots` slots as evenly as possible."""
    if slots == 0:
        return []
    base = total // slots
    rem = total % slots
    return [base + 1] * rem + [base] * (slots - rem)


def fill_year_category(db, year, category):
    records = db.query(ScoreRankSegment).filter_by(
        year=year, category=category, province_id=PID
    ).order_by(ScoreRankSegment.score.desc()).all()

    if not records:
        return

    existing = {(r.score, r.count, r.cumulative) for r in records}
    existing_scores = sorted([r.score for r in records], reverse=True)
    score_to_cum = {r.score: r.cumulative for r in records}
    score_to_cnt = {r.score: r.count for r in records}
    max_score = existing_scores[0]

    # Phase 1: assign count for every score from max_score down to MIN_SCORE
    counts = {}        # score -> count (newly computed)
    cum_base = {}      # score -> cum from original data (for group detection)

    i = 0
    while i < len(existing_scores):
        s = existing_scores[i]
        cnt = score_to_cnt[s]
        cum = score_to_cum[s]

        if i + 1 < len(existing_scores):
            next_s = existing_scores[i + 1]
            gap = s - next_s

            if gap == 1:
                # Individual record
                counts[s] = cnt
                cum_base[s] = cum
                i += 1
            else:
                # Group record: cnt is total for scores from s down to next_s
                total_people = cnt  # that's the whole group count stored here
                group_size = gap    # = s - next_s
                dist = distribute(total_people, group_size)
                for j, c in enumerate(dist):
                    counts[s - j] = c
                # Don't mark cum_base for these
                i += 1
        else:
            # Last record - check if it's individual or group
            if s > MIN_SCORE and (s - MIN_SCORE + 1) > 1:
                # Could be a bottom group - but we don't know its size
                # Keep as individual
                counts[s] = cnt
                cum_base[s] = cum
            else:
                counts[s] = cnt
                cum_base[s] = cum
            i += 1

    # Phase 2: ensure coverage down to MIN_SCORE
    min_assigned = min(counts.keys()) if counts else max_score
    if min_assigned > MIN_SCORE:
        # Find the lowest record's cumulative
        lowest_s = existing_scores[-1]
        lowest_cum = score_to_cum[lowest_s]
        for s in range(min_assigned - 1, MIN_SCORE - 1, -1):
            counts[s] = 0

    # Phase 3: restrict to MIN_SCORE and above, then compute cumulative
    relevant_scores = sorted([s for s in counts if s >= MIN_SCORE], reverse=True)
    cum_values = {}
    running = 0
    for s in relevant_scores:
        running += counts[s]
        cum_values[s] = running

    # Phase 4: freeze bottom (below lowest existing record down to MIN_SCORE)
    if min_assigned > MIN_SCORE:
        lowest_real_cum = cum_values.get(min_assigned, 0)
        for s in range(min_assigned - 1, MIN_SCORE - 1, -1):
            cum_values[s] = lowest_real_cum

    # Phase 5: find what's new or changed
    all_candidate_scores = sorted(set(list(cum_values.keys()) + list(counts.keys())))
    all_candidate_scores = [s for s in all_candidate_scores if s >= MIN_SCORE]

    existing_set = {r.score for r in records}
    to_add = []
    to_remove = set()

    for s in all_candidate_scores:
        new_cnt = counts.get(s, 0)
        new_cum = cum_values.get(s, 0)

        if s in existing_set:
            orig_cnt = score_to_cnt.get(s)
            orig_cum = score_to_cum.get(s)
            if orig_cnt == new_cnt and orig_cum == new_cum:
                continue
            if orig_cnt != new_cnt:
                to_remove.add(s)
            to_add.append((s, new_cnt, new_cum))
        else:
            to_add.append((s, new_cnt, new_cum))

    # Execute
    for s in to_remove:
        db.query(ScoreRankSegment).filter_by(
            year=year, category=category, province_id=PID, score=s
        ).delete()

    for s, c, cu in to_add:
        if s < MIN_SCORE:
            continue
        db.add(ScoreRankSegment(
            year=year, province_id=PID,
            category=category, score=s,
            count=c, cumulative=cu,
        ))

    # Remove stale records below MIN_SCORE
    db.query(ScoreRankSegment).filter(
        ScoreRankSegment.year == year,
        ScoreRankSegment.category == category,
        ScoreRankSegment.province_id == PID,
        ScoreRankSegment.score < MIN_SCORE,
    ).delete()

    db.commit()

    # Verify
    final = db.query(ScoreRankSegment).filter_by(
        year=year, category=category, province_id=PID
    ).order_by(ScoreRankSegment.score.desc()).all()
    print(f"  {year} {category}: {len(final)} records, "
          f"range {final[-1].score}-{final[0].score}, "
          f"max_cum={final[-1].cumulative}")


def main():
    db = SessionLocal()
    try:
        years_cats = db.query(
            ScoreRankSegment.year, ScoreRankSegment.category
        ).distinct().all()

        for year, category in sorted(years_cats):
            fill_year_category(db, year, category)

        # Final verification: monotonicity
        print("\n=== Verification ===")
        rows = db.query(ScoreRankSegment).order_by(
            ScoreRankSegment.year, ScoreRankSegment.category,
            ScoreRankSegment.score.desc()
        ).all()

        prev_key = None
        prev_cum = 0
        errors = []
        for r in rows:
            key = (r.year, r.category)
            if key != prev_key:
                prev_cum = 0
                prev_key = key
            if r.cumulative < prev_cum:
                errors.append(f"{r.year} {r.category} score={r.score}: "
                              f"cum {r.cumulative} < prev {prev_cum}")
            prev_cum = r.cumulative

        if errors:
            for e in errors[:10]:
                print(f"  ERROR: {e}")
        else:
            print("  All monotonic! OK")
            total = len(rows)
            print(f"  Total records: {total}")
    finally:
        db.close()


if __name__ == '__main__':
    main()
