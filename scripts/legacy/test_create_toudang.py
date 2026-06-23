"""Test creating a toudang line"""
import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

r = client.post('/api/data/toudang_lines', json={
    'year': 2025, 'college_id': 321, 'batch_id': 11,
    'student_category': '理工', 'min_score': 462,
    'max_score': 583, 'avg_score': 524.46, 'enrollment_count': 1907
})
print(f'Status: {r.status_code}')
print(f'Response: {r.json()}')

if r.status_code == 200:
    # Verify it was created
    created_id = r.json()['id']
    r2 = client.get(f'/api/data/toudang_lines/{created_id}')
    d = r2.json()
    print(f'Created: id={d["id"]} province_id={d.get("province_id")}')
