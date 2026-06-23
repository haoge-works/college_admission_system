"""清洗不真实数据：有真实日报数据的院校，删除其模拟数据"""
import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, ToudangLine

db = SessionLocal()

# Find all colleges with real daily report data
real_college_ids = db.query(ToudangLine.college_id).filter(
    ToudangLine.source_url.isnot(None),
    ToudangLine.source_url != '',
).distinct().all()
real_ids = {r[0] for r in real_college_ids}
print(f'Colleges with real toudang data: {len(real_ids)}')

# Delete mock toudang lines for those colleges
deleted = db.query(ToudangLine).filter(
    ToudangLine.college_id.in_(list(real_ids)),
    (ToudangLine.source_url.is_(None)) | (ToudangLine.source_url == ''),
).delete(synchronize_session=False)
db.commit()
print(f'Deleted {deleted} mock toudang records for colleges that have real data')

# Stats
remaining_mock = db.query(ToudangLine).filter(
    (ToudangLine.source_url.is_(None)) | (ToudangLine.source_url == ''),
).count()
remaining_real = db.query(ToudangLine).filter(
    ToudangLine.source_url.isnot(None),
    ToudangLine.source_url != '',
).count()
print(f'Remaining: {remaining_real} real + {remaining_mock} mock = {remaining_real+remaining_mock} total')

db.close()
