"""最终集成测试 - 验证真实数据"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fastapi.testclient import TestClient
from backend.api.main import app

client = TestClient(app)


def run_all():
    results = []

    # 1. Health
    r = client.get("/health")
    results.append(("健康检查", r.status_code == 200 and r.json() == {"status": "healthy"}))

    # 2. Colleges
    r = client.get("/colleges")
    ok = r.status_code == 200 and len(r.json()) > 1000
    results.append((f"院校列表 ({len(r.json())}所)", ok))

    # 3. Search colleges
    r = client.get("/colleges?name=云南")
    results.append((f"搜索云南 ({len(r.json())}所)", r.status_code == 200))

    # 4. Toudang 2023
    r = client.get("/toudang-lines?year=2023")
    results.append((f"2023投档线 ({len(r.json())}条)", r.status_code == 200 and len(r.json()) > 3000))

    # 5. Toudang 2024
    r = client.get("/toudang-lines?year=2024")
    results.append((f"2024投档线 ({len(r.json())}条)", r.status_code == 200 and len(r.json()) > 3000))

    # 6. Supplementary 2024
    r = client.get("/supplementary?year=2024")
    results.append((f"2024征集志愿 ({len(r.json())}条)", r.status_code == 200 and len(r.json()) > 5000))

    # 7. Supplementary 2025
    r = client.get("/supplementary?year=2025")
    results.append((f"2025征集志愿 ({len(r.json())}条)", r.status_code == 200 and len(r.json()) > 5000))

    # 8. Enrollment plans (from mock - real data not parsed yet)
    r = client.get("/enrollment-plans?year=2024")
    data = r.json()
    results.append((f"招生计划 ({data.get('total', 0)}条)", r.status_code == 200))

    # 9. Validate plan
    r = client.post("/plans/validate", json={
        "user_id": "test", "province_id": 1, "year": 2024,
        "choices": [{"college_id": 1, "major_id": 1, "order": 1}]
    })
    results.append(("志愿验证", r.status_code == 200 and r.json()["is_valid"] == True))

    # 10. Simulate with real data
    r = client.post("/plans/simulate", json={
        "user_id": "test", "province_id": 1, "years": [2024], "user_rank": 15000,
        "choices": [{"college_id": 1, "major_id": 1, "order": 1}]
    })
    results.append(("录取模拟", r.status_code == 200))

    # Print results
    print("\n=== Final Test Report ===\n")
    passed = 0
    for name, ok in results:
        status = "[OK]" if ok else "[FAIL]"
        print(f"  {status}  {name}")
        if ok:
            passed += 1
    print(f"\nPassed: {passed}/{len(results)}")


if __name__ == "__main__":
    run_all()
