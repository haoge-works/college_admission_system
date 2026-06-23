import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Query toudang lines that should have ranks
r = client.get('/toudang-lines?year=2024&size=5')
d = r.json()
print(f'Total: {d["total"]} records')
for row in d['rows']:
    print(f'  {row["college_name"]}: score={row["min_score"]} rank={row["min_rank"]} | max_score={row["max_score"]} max_rank={row["max_rank"]}')
