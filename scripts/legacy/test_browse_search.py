import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

r = client.get('/api/data/toudang_lines?search=%E4%BA%91%E5%8D%97&size=3')
d = r.json()
print(f'Search 云南 in toudang_lines: {d["total"]} matches')
for row in d['rows'][:3]:
    print(f'  id={row["id"]} college_id={row["college_id"]} year={row["year"]} min_score={row["min_score"]}')

r2 = client.get('/api/data/enrollment_plans?search=%E5%8C%97%E4%BA%AC&size=3')
d2 = r2.json()
print(f'\nSearch 北京 in enrollment_plans: {d2["total"]} matches')
for row in d2['rows'][:3]:
    print(f'  id={row["id"]} college_id={row["college_id"]} year={row["year"]}')
