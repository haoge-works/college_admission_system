"""Import 2025 ScoreRankSegment data from official XLSX 一分一段表.

Column layout (0-indexed from iter_rows):
  文史: score=0, count=1, cum=3
  理工: score=6, count=10, cum=13
"""
import re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import openpyxl
from backend.models.schemas import SessionLocal, ScoreRankSegment
from backend.core.constants import PROJECT_ROOT

XLSX = os.path.join(PROJECT_ROOT, "data", "daily_reports", "2025年高考数据收集", "2025年云南高考一分一段表.xlsx")
YEAR, PID = 2025, 1

def split_nl(text):
    return [l.strip() for l in str(text).split('\n') if l.strip()]

def parse_pair(text):
    """Parse 'count    cumulative' pairs."""
    out = []
    for line in split_nl(text):
        parts = re.split(r'\s+', line)
        if len(parts) >= 2:
            try: out.append((int(parts[0]), int(parts[1])))
            except ValueError: pass
    return out

def parse_single(text):
    """Parse lines each being a single number (may have spaces within)."""
    out = []
    for line in split_nl(text):
        cleaned = re.sub(r'\s+', '', line)
        try: out.append(int(cleaned))
        except ValueError: pass
    return out

def maybe_split_score(sv, count_lines):
    """Handle cases like '317316' concatenated score for 2 rows (317, 316)."""
    try:
        s = int(str(sv).strip())
    except ValueError:
        return None
    if s < 100000 or count_lines < 2:
        return None
    sv_str = str(s)
    mid = len(sv_str) // count_lines
    results = []
    for i in range(count_lines):
        seg = int(sv_str[i*mid:(i+1)*mid])
        results.append(seg)
    # Validate: consecutive descending
    if len(results) >= 2 and all(results[i] == results[i+1] + 1 for i in range(len(results)-1)):
        return results
    return None

def _cell(ws, r, cols):
    """Read cell value, trying multiple columns (all 1-based)."""
    for c in cols:
        v = ws.cell(row=r, column=c).value
        if v is not None:
            return v
    return None

def one_table(ws, sc_cols, ct_cols, cu_cols, alt_cu_col, name):
    """Extract (score, count, cumulative) for one category.
    Uses a pair buffer to handle merged cells that span multiple rows.
    """
    records = []
    pair_buf = []  # buffer for pairs from merged cells spanning multiple rows

    for r in range(3, ws.max_row + 1):
        sv = _cell(ws, r, sc_cols)
        cv = _cell(ws, r, ct_cols)
        uv = _cell(ws, r, cu_cols)
        if (uv is None or '\n' not in str(uv)) and alt_cu_col is not None:
            av = ws.cell(row=r, column=alt_cu_col+1).value
            if av is not None and ('\n' in str(av) or uv is None):
                uv = av

        if sv is None:
            continue

        s_str = str(sv).strip()

        # --- Multi-line score block ---
        if '\n' in s_str:
            scores = [int(s.strip()) for s in s_str.split('\n') if s.strip()]
            if not scores:
                continue

            ct_str = str(cv).strip() if cv is not None else ''
            cu_str = str(uv).strip() if uv is not None else ''

            # Add any newly parsed pairs to buffer
            new_pairs = parse_pair(ct_str) if ct_str else []
            pair_buf.extend(new_pairs)

            # Try to consume len(scores) pairs from buffer
            if len(pair_buf) >= len(scores):
                for s in scores:
                    c, u = pair_buf.pop(0)
                    records.append((s, c, u))
                continue

            # If buffer exhausted, try other formats
            values = parse_single(ct_str) if ct_str else []

            if cu_str and '\n' in cu_str and values and len(values) == len(scores):
                cums = parse_single(cu_str)
                if len(cums) == len(scores):
                    for s, c, u in zip(scores, values, cums):
                        records.append((s, c, u))
                    continue

            if cu_str and '\n' not in cu_str and values and len(values) == len(scores):
                start_cum = int(cu_str)
                running = start_cum
                for i, s in enumerate(scores):
                    cnt = values[i]
                    if i > 0:
                        running += values[i-1]
                    records.append((s, cnt, running))
                continue

            if values and len(values) == len(scores) and values[0] > 1000:
                prev = 0
                for s, u in zip(scores, values):
                    cnt = u - prev
                    records.append((s, cnt, u))
                    prev = u
                continue

            if values and len(values) == len(scores):
                running = 0
                for i, s in enumerate(scores):
                    cnt = values[i]
                    records.append((s, cnt, running))
                    running += cnt
                continue

            # No data for this block - skip
            continue

        # --- Single score value ---
        # Handle '655以上' style
        try:
            s = int(s_str.replace('以上', ''))
        except ValueError:
            continue

        ct_str = str(cv).strip() if cv is not None else ''
        cu_str = str(uv).strip() if uv is not None else ''

        # Check if ct_str has multi-line data
        if '\n' in ct_str:
            # First try concatenated score split (e.g. "317316" = 317, 316)
            count_lines = ct_str.count('\n') + 1
            split_scores = maybe_split_score(s, count_lines)
            if split_scores:
                pairs = parse_pair(ct_str)
                if len(pairs) == len(split_scores):
                    for ss, (cc, uu) in zip(split_scores, pairs):
                        records.append((ss, cc, uu))
                    continue
            # Otherwise treat as consecutive descending from current score
            pairs = parse_pair(ct_str)
            if len(pairs) == 1:
                records.append((s, pairs[0][0], pairs[0][1]))
                continue
            elif len(pairs) > 1:
                for j, (c, u) in enumerate(pairs):
                    records.append((s - j, c, u))
                continue
            # Try single values
            counts = parse_single(ct_str)
            if counts and len(counts) > 0:
                if len(counts) == 1:
                    records.append((s, counts[0], int(cu_str) if cu_str else 0))
                else:
                    for j, c in enumerate(counts):
                        records.append((s - j, c, 0))
                continue

        # Try split for concatenated score without newlines in count (e.g. 345344, count=332298)
        if ct_str and cu_str and '\n' not in ct_str:
            split_scores = maybe_split_score(s, 2)
            if split_scores:
                # Try splitting count and cum the same way
                sv_str = str(s)
                cv_str = ct_str
                uv_str = cu_str
                mid = len(sv_str) // 2
                # Split count similarly if it looks concatenated
                try:
                    sc1, sc2 = split_scores[0], split_scores[1]
                    # For count: if it's also a concatenated-looking number
                    if len(cv_str) >= 4 and len(cv_str) % 2 == 0:
                        h = len(cv_str) // 2
                        cc1 = int(cv_str[:h])
                        cc2 = int(cv_str[h:])
                    else:
                        cc1 = int(cv_str)
                        cc2 = 0
                    uu = int(uv_str)
                    # If count was not split, use pairs approach
                    # Use the cum for the second score as the falling edge
                    if sc2 == sc1 - 1:
                        records.append((sc1, int(cv_str) if len(cv_str) < 4 else cc1, uu))
                        records.append((sc2, cc2 if len(cv_str) >= 4 else 0, uu + (cc2 if len(cv_str) >= 4 else 0)))
                    else:
                        records.append((sc1, int(cv_str), int(uv_str)))
                except (ValueError, IndexError):
                    records.append((s, int(ct_str), int(cu_str)))
                continue

        if ct_str and cu_str:
            records.append((s, int(ct_str), int(cu_str)))

    # Sort: descending score
    seen = {}
    for score, cnt, cum in records:
        if cnt is not None and cum is not None:
            if score not in seen or cum > seen[score][1]:
                seen[score] = (cnt, cum)
    result = sorted(seen.items(), key=lambda x: x[0], reverse=True)
    print(f"  {name}: {len(result)} scores, range {result[-1][0]}-{result[0][0]}")
    return result

def main():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb['Sheet1']

    # Column numbers (1-based). 理工 uses both F(6) and G(7) due to merged cells
    wenshi = one_table(ws, [1], [2], [4], 2, '文史')
    ligong = one_table(ws, [6, 7], [10, 11], [13, 14], None, '理工')

    db = SessionLocal()
    try:
        for category, data in [('文史', wenshi), ('理工', ligong)]:
            db.query(ScoreRankSegment).filter(
                ScoreRankSegment.year == YEAR,
                ScoreRankSegment.category == category,
                ScoreRankSegment.province_id == PID,
            ).delete()
            db.commit()

            for score, (cnt, cum) in data:
                db.add(ScoreRankSegment(
                    year=YEAR, province_id=PID,
                    category=category, score=score,
                    count=cnt, cumulative=cum,
                ))
            db.commit()
            print(f"  Inserted {len(data)} records for {category}")
    finally:
        db.close()

    print("Done!")

if __name__ == '__main__':
    main()
