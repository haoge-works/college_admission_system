import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, ToudangLine, College, Batch
db = SessionLocal()

# Count by source
total = db.query(ToudangLine).filter(ToudangLine.source_url.like('日报%')).count()
print(f'Total daily report records: {total}')

# Sample
rows = db.query(ToudangLine).filter(ToudangLine.source_url.like('日报%')).limit(8).all()
for tl in rows:
    c = db.query(College).filter(College.id == tl.college_id).first()
    b = db.query(Batch).filter(Batch.id == tl.batch_id).first()
    print(f'  {c.name} [{b.name}] {tl.student_category}: min={tl.min_score} max={tl.max_score} count={tl.enrollment_count}')

# Check year distribution
print('\nYear distribution:')
from sqlalchemy import func
for yr, cnt in db.query(ToudangLine.year, func.count('*')).filter(ToudangLine.source_url.like('日报%')).group_by(ToudangLine.year).all():
    print(f'  {yr}: {cnt}')

db.close()
