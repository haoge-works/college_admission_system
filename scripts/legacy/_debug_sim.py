from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Test with 'year' (singular) - as in final_test.py
r = client.post("/plans/simulate", json={
    "user_id": "test", "province_id": 1, "year": 2024, "user_rank": 15000,
    "choices": [{"college_id": 1, "major_id": 1, "order": 1}]
})
print("With year (singular): status=" + str(r.status_code))
if r.status_code != 200:
    print("  Response: " + r.text[:200])
else:
    data = r.json()
    print("  Results: " + str(len(data["simulation_results"])) + " items")

# Test with 'years' (plural) - correct
r = client.post("/plans/simulate", json={
    "user_id": "test", "province_id": 1, "years": [2024], "user_rank": 15000,
    "choices": [{"college_id": 1, "major_id": 1, "order": 1}]
})
print("With years (plural): status=" + str(r.status_code))
data = r.json()
print("  Results: " + str(len(data["simulation_results"])) + " items")
print("  Final admission: " + str(data["final_admission"]))
print("  Analysis: " + str(data["analysis"]))
