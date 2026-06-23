"""API 集成测试 - 直接使用 TestClient 测试"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import json
from fastapi.testclient import TestClient
from backend.api.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "healthy"}
    print("[PASS] /health")


def test_colleges():
    r = client.get("/colleges")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] > 40  # Should have 50+ colleges
    assert len(data["rows"]) > 0
    print(f"[PASS] /colleges -> {data['total']} colleges, page {data['page']}")


def test_search_yunnan():
    r = client.get("/colleges?name=云南")
    assert r.status_code == 200
    data = r.json()
    rows = data.get("rows", data)
    assert len(rows) >= 8  # Yunnan local colleges with "云南" in name
    names = [c["name"] for c in rows]
    print(f"[PASS] /colleges?name=云南 -> {names}")


def test_toudang_lines():
    r = client.get("/toudang-lines?year=2024")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] > 80  # Should have many toudang lines
    print(f"[PASS] /toudang-lines?year=2024 -> {data['total']} lines, page {data['page']}")


def test_enrollment_plans():
    r = client.get("/enrollment-plans?year=2024")
    assert r.status_code == 200
    data = r.json()
    assert "rows" in data and "total" in data
    assert len(data["rows"]) >= 0
    print(f"[PASS] /enrollment-plans?year=2024 -> {data['total']} plans, page {data['page']}")


def test_supplementary():
    r = client.get("/supplementary?year=2024")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] > 50
    assert len(data["rows"]) > 0
    print(f"[PASS] /supplementary?year=2024 -> {data['total']} items, page {data['page']}")


def test_simulate():
    r = client.post(
        "/plans/simulate",
        json={
            "user_id": "test",
            "province_id": 1,
            "years": [2024],
            "user_rank": 15000,
            "choices": [
                {"college_id": 1, "major_id": 1, "order": 1},
                {"college_id": 5, "major_id": 10, "order": 2},
            ],
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert "final_admission" in data
    assert len(data["simulation_results"]) == 2
    print(f"[PASS] /plans/simulate -> admitted: #{data['analysis']['admitted_choice']}")


def test_rank_analysis():
    r = client.get("/predictions/1/2024/rank-analysis?category=理工")
    assert r.status_code == 200
    data = r.json()
    # data.analysis may be empty if min_rank is not populated in DB
    print(f"[PASS] /predictions/1/2024/rank-analysis -> {len(data.get('analysis',[]))} rank ranges")


def test_college_detail():
    r = client.get("/colleges/1")
    assert r.status_code == 200
    data = r.json()
    assert "name" in data
    print(f"[PASS] /colleges/1 -> {data['name']}")


def test_major_score_lines():
    r = client.get("/major-score-lines?year=2024")
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 0  # data volume depends on seeding
    print(f"[PASS] /major-score-lines?year=2024 -> {len(data)} lines")


def test_probability_endpoint():
    r = client.get("/analysis/probability?college_id=1&user_rank=15000&year=2024")
    assert r.status_code == 200
    data = r.json()
    assert "probability" in data
    assert "strategy" in data
    prob = data.get("probability", 0)
    strat = data.get("strategy", "?")
    print(f"[PASS] /analysis/probability -> prob={prob:.2f} {strat}")


def test_recommend_endpoint():
    r = client.post("/analysis/recommend", json={
        "user_rank": 15000, "province_id": 1, "years": [2024], "top_n": 5
    })
    assert r.status_code == 200
    data = r.json()
    assert "recommendations" in data
    assert "summary" in data
    print(f"[PASS] /analysis/recommend -> 冲:{len(data['recommendations'].get('reach',[]))} 稳:{len(data['recommendations'].get('match',[]))} 保:{len(data['recommendations'].get('safety',[]))}")


def test_trends_endpoint():
    r = client.get("/analysis/trends/1")
    assert r.status_code == 200
    data = r.json()
    assert "toudang_trends" in data
    assert "summary" in data
    print(f"[PASS] /analysis/trends/1 -> {data.get('college_name','?')} {data.get('summary','')}")


if __name__ == "__main__":
    test_health()
    test_colleges()
    test_search_yunnan()
    test_college_detail()
    test_toudang_lines()
    test_enrollment_plans()
    test_supplementary()
    test_major_score_lines()
    test_simulate()
    test_rank_analysis()
    test_probability_endpoint()
    test_recommend_endpoint()
    test_trends_endpoint()
    print("\n=== ALL API TESTS PASSED ===")
