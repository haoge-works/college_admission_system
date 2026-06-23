"""Test convert endpoint"""
import urllib.request, json

BASE = 'http://localhost:8089'

r = urllib.request.urlopen(BASE + '/convert?rank=5000&year=2024&category=%E7%90%86%E5%B7%A5')
d = json.loads(r.read())
print('rank=5000 -> score=' + str(d.get('score')))

r2 = urllib.request.urlopen(BASE + '/convert?score=550&year=2024&category=%E7%90%86%E5%B7%A5')
d2 = json.loads(r2.read())
print('score=550 -> rank=' + str(d2.get('rank')))

# Check data source distribution
import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, ToudangLine, ScoreRankSegment
db = SessionLocal()
# Count real vs mock toudang
real = db.query(ToudangLine).filter(ToudangLine.source_url.like('日报%')).count()
mock = db.query(ToudangLine).filter(ToudangLine.source_url == '模拟数据').count()
print(f'\nToudangLine: {real} real + {mock} mock = {real+mock} total')
# Check a sample score->rank from toudang lines
td = db.query(ToudangLine).filter(ToudangLine.year == 2024, ToudangLine.student_category == '理工').order_by(ToudangLine.min_score.desc()).limit(5).all()
print('\nTop 5 toudang lines 2024 理工:')
for t in td:
    src = '日报' if t.source_url and '日报' in t.source_url else '模拟'
    print(f'  score={t.min_score} rank={t.min_rank} src={src}')
db.close()
