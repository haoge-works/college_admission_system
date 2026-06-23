"""Test new crawler API endpoints"""
import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Test sources endpoint
r = client.get('/api/data/crawler/sources')
print('Sources:', list(r.json().keys()))

# Test run-advanced with local_pdf
r2 = client.post('/api/data/crawler/run-advanced', data={
    'source': 'local_pdf', 'year': '2024',
    'data_types': 'daily_report,toudang', 'college_ids': ''
})
d2 = r2.json()
print(f'Run result: status={d2.get("status")} inserted={d2.get("inserted")} discarded={d2.get("discarded")}')

# Test logs
r3 = client.get('/api/data/crawler/logs')
logs = r3.json()
print(f'Logs: {len(logs) if isinstance(logs, list) else "error"} entries')
if isinstance(logs, list) and logs:
    print(f'  Latest: {logs[0]["source_name"]} {logs[0]["crawl_type"]} {logs[0]["status"]}')
