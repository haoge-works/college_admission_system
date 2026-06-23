import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, Batch, College
db = SessionLocal()
print('Batches:', [b.name for b in db.query(Batch).all()])

for code in ['5314', '1102', '1122', '4201']:
    c = db.query(College).filter(College.code == code).first()
    status = c.name if c else 'NOT FOUND'
    print(f'College code {code}: {status}')
db.close()
