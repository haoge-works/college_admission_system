import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

r = client.get('/api/data/crawler/sources')
print(f'GET /crawler/sources: {r.status_code}')
if r.status_code == 200:
    print(f'  Sources: {list(r.json().keys())}')

r2 = client.post('/api/data/crawler/run-advanced', data={'source': 'local_pdf', 'year': '2024', 'data_types': 'daily_report', 'college_ids': ''})
print(f'POST /crawler/run-advanced: {r2.status_code}')
if r2.status_code == 200:
    d = r2.json()
    print(f'  status={d["status"]} inserted={d["inserted"]}')

r3 = client.get('/api/data/toudang_lines?page=1&size=3')
print(f'GET /toudang_lines: {r3.status_code}')
