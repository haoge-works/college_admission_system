import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

r = client.get('/majors/disciplines')
d = r.json()
print(f'Disciplines: {len(d)}')
for disc in d[:5]:
    print(f'  {disc["discipline"]}: {disc["count"]}')

r2 = client.get('/majors/majors-by-discipline?discipline=%E5%B7%A5%E5%AD%A6')
d2 = r2.json()
gs = d2.get('groups', [])
print(f'\nGroups: {len(gs)}')
for g in gs[:3]:
    print(f'  {g["name"]}: {len(g["majors"])} majors')
    if g['majors']:
        m = g['majors'][0]
        print(f'    e.g. {m["name"]} ({m["code"]})')
