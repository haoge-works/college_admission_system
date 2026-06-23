import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

r = client.get('/toudang-lines?year=2025&college_id=321')
d = r.json()
print(f'Total: {d["total"]}')
for row in d['rows']:
    print(f'  cat={row["category"]} min={row["min_score"]} mrank={row["min_rank"]} max={row["max_score"]} xrank={row["max_rank"]} source={row["source_url"]}')
