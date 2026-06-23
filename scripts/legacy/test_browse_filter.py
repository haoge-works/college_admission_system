import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Test college_id filter on toudang_lines
r = client.get('/api/data/toudang_lines?college_id=1&size=3')
d = r.json()
print(f'Toudang by college_id=1: {d["total"]} total')
for row in d['rows'][:3]:
    print(f'  id={row["id"]} college_id={row["college_id"]} year={row["year"]}')

# Test major_id filter on major_score_lines  
r2 = client.get('/api/data/major_score_lines?major_id=1&size=3')
d2 = r2.json()
print(f'\nMajorScoreLines by major_id=1: {d2["total"]} total')
for row in d2['rows'][:3]:
    print(f'  id={row["id"]} major_id={row["major_id"]} college_id={row["college_id"]}')
