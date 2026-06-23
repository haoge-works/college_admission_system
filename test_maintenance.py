"""Test maintenance API endpoints"""
import sys, json

import httpx

base = "http://localhost:8089"

def check(label, ok):
    print(f"  [{'OK' if ok else 'FAIL'}] {label}")
    return ok

# 1. Health
r = httpx.get(base + "/health", timeout=5)
check("health", r.status_code == 200)

# 2. Tables
r = httpx.get(base + "/api/data/tables", timeout=5)
tables = list(r.json().keys())
check(f"tables: {tables}", r.status_code == 200 and len(tables) > 0)

# 3. Schema
r = httpx.get(base + "/api/data/schema/colleges", timeout=5)
s = r.json()
check(f"schema colleges: {s['label']} cols={len(s['columns'])}", r.status_code == 200)

# 4. CRUD query
r = httpx.get(base + "/api/data/colleges?page=1&size=3", timeout=5)
d = r.json()
check(f"colleges query: {d['total']} total", r.status_code == 200)

# 5. CRUD get one
r = httpx.get(base + "/api/data/colleges/1", timeout=5)
check(f"college #1: {r.json().get('name','')}", r.status_code == 200)

# 6. Upload CSV
csv_content = "name,code,location,level,nature\n测试大学,9999,测试市,普通,公办\n新学校,8888,北京,985,公办\n"
r = httpx.post(base + "/api/data/upload", files={"file": ("test.csv", csv_content, "text/csv")})
check("upload CSV", r.status_code == 200)
fid = r.json()["file_id"]

# 7. Parse
r = httpx.post(base + f"/api/data/parse/{fid}", timeout=10)
d = r.json()
check(f"parse: {d['total_rows']} rows detected={d['detected_table']}", r.status_code == 200)

# 8. Import
mapping = json.dumps({"name":"name","code":"code","location":"location","level":"level","nature":"nature"})
r = httpx.post(base + "/api/data/import", data={"file_id": fid, "table": "colleges", "mappings": mapping}, timeout=10)
d = r.json()
check(f"import: {d['inserted']} inserted", r.status_code == 200)

# 9. Verify imported data
r = httpx.get(base + "/api/data/colleges?search=测试大学&size=5", timeout=5)
d = r.json()
check(f"search imported: {d['total']} found", d['total'] > 0)

# 10. Cleanup test data
if d['total'] > 0:
    for row in d['rows']:
        r = httpx.delete(base + f"/api/data/colleges/{row['id']}", timeout=5)
        check(f"delete #{row['id']}", r.status_code == 200)

# 11. Crawler logs
r = httpx.get(base + "/api/data/crawler/logs", timeout=5)
logs = r.json()
check(f"crawler logs: {len(logs)} entries", r.status_code == 200)

print("\nAll maintenance tests done")
