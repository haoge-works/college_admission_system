from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Simulate frontend scenario: years=[2026], target_year=2026
# This means predict_cutoffs queries year < 2026 -> gets 2024 data
r = client.post("/plans/simulate", json={
    "user_id": "frontend", "province_id": 1, "years": [2026],
    "user_rank": 15000, "category": "\u7406\u5de5",
    "target_year": 2026,
    "choices": [{"college_id": 1, "major_id": 0, "order": 1},
                {"college_id": 5, "major_id": 0, "order": 2}]
})
print("Status: " + str(r.status_code))
data = r.json()
print("Results count: " + str(len(data.get("simulation_results", []))))
print("Data info: " + str(data.get("data_info", {})))
print("Final admission: " + str(data.get("final_admission")))

# Test with no colleges having historical data
r2 = client.post("/plans/simulate", json={
    "user_id": "frontend", "province_id": 1, "years": [2024],
    "user_rank": 99999999, "category": "\u7406\u5de5",
    "choices": [{"college_id": 9999, "major_id": 0, "order": 1}]
})
print("\n--- Non-existent college ---")
print("Status: " + str(r2.status_code))
data2 = r2.json()
print("Results count: " + str(len(data2.get("simulation_results", []))))
print("Data info: " + str(data2.get("data_info", {})))