import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Test schema endpoint
r = client.get('/api/data/schema/colleges')
d = r.json()
print('colleges schema labels:')
for col in d['columns'][:5]:
    req = ' *' if d['col_required'].get(col) else ''
    is_text = ' [textarea]' if d['col_is_text'].get(col) else ''
    print(f'  {col:20s} → {d["col_labels"].get(col,"?")}{req}{is_text}')
print(f'  hidden_fields: {d["hidden_fields"]}')

r2 = client.get('/api/data/schema/toudang_lines')
d2 = r2.json()
print(f'\ntoudang_lines refs keys: {list(d2["refs"].keys())}')
print(f'  cat_options: {d2["cat_options"]}')
