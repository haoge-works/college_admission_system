import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, ToudangLine
from sqlalchemy import func
db = SessionLocal()
n = db.query(ToudangLine).filter(
    (ToudangLine.source_url.is_(None)) | (ToudangLine.source_url == '')
).update({'source_url': '模拟数据'}, synchronize_session=False)
db.commit()
print(f'Marked {n} mock records with source_url="模拟数据"')
print('\nSource distribution:')
for url, cnt in db.query(ToudangLine.source_url, func.count('*')).group_by(ToudangLine.source_url).order_by(func.count('*').desc()).all():
    print(f'  {cnt:5d}  {url}')
db.close()
