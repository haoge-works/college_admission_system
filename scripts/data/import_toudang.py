"""
Import extracted daily report CSV into ToudangLine table.

Strategy: 
- Match colleges by name (exact match preferred, fuzzy fallback)
- Insert/update toudang lines with source='日报' marker
- Preserve existing simulated data; mark daily report data with source_url
"""
import os, sys, csv
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from backend.models.schemas import SessionLocal, College, Batch, ToudangLine

def _score_to_rank(score, year, category, segs):
    """Look up rank from ScoreRankSegment by score"""
    key = (year, category)
    s = segs.get(key, [])
    for seg in s:
        if seg.score <= score:
            return seg.cumulative
    return 0

def _find_college(colleges_by_code, colleges_by_name, code, name):
    """Find college: try code first, then exact name, then improved fuzzy match."""
    c = colleges_by_code.get(code)
    if c:
        return c, 'code'
    c = colleges_by_name.get(name)
    if c:
        return c, 'exact'
    # Improved fuzzy: require first 6 chars to match AND name length within 3 chars
    candidates = []
    for n, clg in colleges_by_name.items():
        if n[:6] == name[:6] and abs(len(n) - len(name)) <= 3:
            candidates.append(clg)
    if len(candidates) == 1:
        return candidates[0], 'fuzzy'
    return None, 'none'

def import_daily_report(csv_path: str, year: int, province_id: int = 1):
    db = SessionLocal()
    batches = {b.name: b for b in db.query(Batch).all()}
    # Preload colleges by code and name for matching
    all_colleges = db.query(College).all()
    colleges_by_code = {c.code: c for c in all_colleges}
    colleges_by_name = {c.name: c for c in all_colleges}
    # Preload ScoreRankSegment for rank lookup
    from backend.models.schemas import ScoreRankSegment
    all_segs = db.query(ScoreRankSegment).order_by(ScoreRankSegment.year, ScoreRankSegment.category, ScoreRankSegment.score.desc()).all()
    seg_map = {}
    for s in all_segs:
        seg_map.setdefault((s.year, s.category), []).append(s)

    # Batch name mapping (日报格式 → 数据库格式)
    BATCH_MAP = {
        '国家专项批': '国家专项',
        '提前批': '提前批',
        '一本': '一本',
        '一本预科': '一本预科',
        '二本': '二本',
        '二本预科': '二本预科',
        '本科': '本科批B段',
        '高职(专科)批': '专科',
        '高职专科批': '专科',
        '专科': '专科',
        '专科预科': '专科预科',
    }
    
    inserted = 0
    matched = 0
    skipped = 0
    
    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            batch_name = BATCH_MAP.get(row['batch_name'].strip())
            if not batch_name:
                print(f'  SKIP: unknown batch "{row["batch_name"]}"')
                skipped += 1
                continue
            
            batch = batches.get(batch_name)
            if not batch:
                print(f'  SKIP: batch not in DB "{batch_name}"')
                skipped += 1
                continue
            
            category = row['category'].strip()
            if category not in ('文史', '理工'):
                print(f'  SKIP: unknown category "{category}"')
                skipped += 1
                continue
            
            college_code = row['college_code'].strip()
            college_name = row['college_name'].strip()
            # Find college by code first, then exact name, then improved fuzzy
            college, match_type = _find_college(colleges_by_code, colleges_by_name, college_code, college_name)
            if match_type == 'none':
                print(f'  SKIP: college not found "{college_name}" (code={college_code})')
                skipped += 1
                continue
            if match_type == 'fuzzy':
                print(f'  WARN: fuzzy match "{college_name}" (code={college_code}) -> "{college.name}"')
            
            matched += 1
            
            # Parse scores
            try:
                min_score = float(row['min_score']) if row['min_score'].strip() else None
            except ValueError:
                min_score = None
            try:
                max_score = float(row['max_score']) if row['max_score'].strip() else None
            except ValueError:
                max_score = None
            try:
                count = int(row['count']) if row['count'].strip() else None
            except ValueError:
                count = None
            
            if not min_score and not max_score:
                skipped += 1
                continue
            
            avg_score = round((min_score + max_score) / 2, 1) if min_score and max_score else min_score
            
            source_url = f'日报_{os.path.basename(csv_path).replace(".csv","")}'
            
            # Upsert: update existing record or insert new
            existing = db.query(ToudangLine).filter(
                ToudangLine.year == year,
                ToudangLine.province_id == province_id,
                ToudangLine.college_id == college.id,
                ToudangLine.batch_id == batch.id,
                ToudangLine.student_category == category,
                ToudangLine.min_score == min_score,  # exact match
            ).first()
            
            if existing:
                existing.max_score = max_score
                existing.avg_score = avg_score
                existing.enrollment_count = count
                existing.source_url = source_url
            else:
                tl = ToudangLine(
                    year=year, province_id=province_id,
                    college_id=college.id, batch_id=batch.id,
                    student_category=category,
                    min_score=min_score, max_score=max_score,
                    avg_score=avg_score, min_rank=_score_to_rank(int(min_score or 0), year, category, seg_map),
                    enrollment_count=count, source_url=source_url,
                )
                db.add(tl)
            inserted += 1
    
    db.commit()
    db.close()
    try:
        from backend.learning.hooks import trigger
        trigger('imported', table='toudang_lines', affected_tables=['toudang_lines'],
                year=year, province_id=province_id)
    except Exception:
        pass
    return {'matched': matched, 'inserted': inserted, 'skipped': skipped}


if __name__ == '__main__':
    csv_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'daily_reports', '2023年7月16日普高录取日报.csv')
    result = import_daily_report(csv_path, year=2023)
    print(f'Import complete:')
    for k, v in result.items():
        print(f'  {k}: {v}')
