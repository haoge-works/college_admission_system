"""
Batch import all daily report CSVs into ToudangLine.
Deduplicates by (year, college_id, batch_id, student_category) - keeps highest quality source.
"""
import os, sys, csv
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from backend.models.schemas import SessionLocal, College, Batch, ToudangLine

# Extra batch name mappings (beyond what normalize_batch handles)
BATCH_MAP = {
    '提前专科批': '专科',
    '提前专项批': '提前批',
}

def import_csv(csv_path, year, province_id=1):
    db = SessionLocal()
    batches = {b.name: b for b in db.query(Batch).all()}
    
    stats = {'matched': 0, 'inserted': 0, 'updated': 0, 'skipped': 0, 'errors': []}
    
    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            batch_name = BATCH_MAP.get(row['batch_name'], row['batch_name'])
            batch = batches.get(batch_name)
            if not batch:
                stats['errors'].append(f'Unknown batch "{batch_name}"')
                stats['skipped'] += 1
                continue
            
            cat = row['category'].strip()
            if cat not in ('文史', '理工'):
                stats['errors'].append(f'Unknown category "{cat}"')
                stats['skipped'] += 1
                continue
            
            name = row['college_name'].strip()
            college = db.query(College).filter(College.name == name).first()
            if not college:
                college = db.query(College).filter(College.name.like(f'%{name[:4]}%')).first()
            if not college:
                stats['skipped'] += 1
                continue
            
            stats['matched'] += 1
            
            try:
                min_s = float(row['min_score']) if row['min_score'].strip() else None
            except ValueError:
                min_s = None
            try:
                max_s = float(row['max_score']) if row['max_score'].strip() else None
            except ValueError:
                max_s = None
            try:
                cnt = int(row['count']) if row['count'].strip() else None
            except ValueError:
                cnt = None
            
            if not min_s and not max_s:
                stats['skipped'] += 1
                continue
            
            avg_s = round((min_s + max_s) / 2, 1) if min_s and max_s else min_s
            
            source = f'日报_{os.path.basename(csv_path).replace(".csv","")}'
            
            # Upsert: use source_url as dedup key (same source → update, different source → insert)
            existing = db.query(ToudangLine).filter(
                ToudangLine.year == year,
                ToudangLine.province_id == province_id,
                ToudangLine.college_id == college.id,
                ToudangLine.batch_id == batch.id,
                ToudangLine.student_category == cat,
                ToudangLine.source_url == source,
            ).first()
            
            if existing:
                existing.min_score = min_s
                existing.max_score = max_s
                existing.avg_score = avg_s
                existing.enrollment_count = cnt
                stats['updated'] += 1
            else:
                tl = ToudangLine(
                    year=year, province_id=province_id,
                    college_id=college.id, batch_id=batch.id,
                    student_category=cat,
                    min_score=min_s, max_score=max_s, avg_score=avg_s, min_rank=0,
                    enrollment_count=cnt, source_url=source,
                )
                db.add(tl)
                stats['inserted'] += 1
    
    db.commit()
    db.close()
    return stats


if __name__ == '__main__':
    import glob
    
    csv_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'daily_reports')
    csv_files = sorted(glob.glob(os.path.join(csv_dir, '2023*.csv')))
    # Skip files before July 16 (user asked to start from 7月16日)
    csv_files = [f for f in csv_files if os.path.basename(f) >= '2023年7月16日']
    
    total = {'matched': 0, 'inserted': 0, 'updated': 0, 'skipped': 0, 'errors': []}
    
    for csv_path in csv_files:
        fname = os.path.basename(csv_path)
        result = import_csv(csv_path, year=2023)
        total['matched'] += result['matched']
        total['inserted'] += result['inserted']
        total['updated'] += result['updated']
        total['skipped'] += result['skipped']
        total['errors'].extend(result['errors'])
        print(f'  {fname}: matched={result["matched"]} inserted={result["inserted"]} updated={result["updated"]} skipped={result["skipped"]}')
    
    print(f'\nTotal: matched={total["matched"]} inserted={total["inserted"]} updated={total["updated"]} skipped={total["skipped"]}')
    if total['errors']:
        print(f'\nErrors ({len(total["errors"])}):')
        for e in total['errors'][:10]:
            print(f'  {e}')
