import sys; sys.path.insert(0, '.')
from backend.api.main import app
from fastapi.testclient import TestClient
client = TestClient(app)
r = client.get('/supplementary?year=2024&size=10')
data = r.json()
print(f'Total: {data["total"]}')
none_count = 0
for row in data['rows']:
    if row['major_name'] in ('—', ''):
        none_count += 1
        print(f'  None major: college_id={row["college_id"]} major_id={row["major_id"]}')
print(f'Rows with missing major: {none_count}/{len(data["rows"])}')
