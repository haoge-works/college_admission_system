"""Simulate what the manual form frontend does"""
import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Step 1: get tables list (like initMaintenance does)
r = client.get('/api/data/tables')
tables = r.json()
print('Tables:', {k:v['label'] for k,v in tables.items()})

# Step 2: get schema for colleges (like loadManualForm does)
r2 = client.get('/api/data/schema/colleges')
schema = r2.json()
print(f'\nSchema: {schema["label"]}')
print(f'Columns: {schema["columns"]}')
print(f'Labels: {[schema["col_labels"].get(c,c) for c in schema["columns"]]}')
print(f'Hidden: {schema["hidden_fields"]}')

# Step 3: check the refs for FK fields  
if 'college_id' not in schema['columns']:
    print('\n(colleges has no FK fields - normal)')

# Step 4: test toudang_lines schema (has FK + cat_options)
r3 = client.get('/api/data/schema/toudang_lines')
s2 = r3.json()
print(f'\nToudangLines:')
print(f'  Columns: {s2["columns"]}')
print(f'  Refs keys: {list(s2["refs"].keys())}')
print(f'  Cat options: {s2["cat_options"]}')
print(f'  Sample ref colleges: {s2["refs"]["colleges"][:2]}')

# Step 5: verify data query works
r4 = client.get('/api/data/toudang_lines?page=1&size=3')
print(f'\nQuery OK, {len(r4.json()["rows"])} rows')
