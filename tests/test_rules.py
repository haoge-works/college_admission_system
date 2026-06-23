import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.core.rules import AdmissionEngine, AdmissionRule, PlanVerificationResult


def test_validate_empty_plan():
    engine = AdmissionEngine(rules=[], historical_data=[])
    result = engine.validate_plan([])
    assert result.is_valid == False
    assert "不能为空" in result.errors[0]


def test_validate_duplicate_choices():
    engine = AdmissionEngine(rules=[], historical_data=[])
    choices = [
        {"college_id": 1, "major_id": 101, "order": 1},
        {"college_id": 1, "major_id": 101, "order": 2},
    ]
    result = engine.validate_plan(choices)
    assert result.is_valid == False
    assert "重复" in result.errors[0]


def test_validate_valid_plan():
    engine = AdmissionEngine(rules=[], historical_data=[])
    choices = [
        {"college_id": 1, "major_id": 101, "order": 1},
        {"college_id": 2, "major_id": 201, "order": 2},
    ]
    result = engine.validate_plan(choices)
    assert result.is_valid == True


def test_validate_wrong_order():
    engine = AdmissionEngine(rules=[], historical_data=[])
    choices = [
        {"college_id": 1, "major_id": 101, "order": 2},
        {"college_id": 2, "major_id": 201, "order": 1},
    ]
    result = engine.validate_plan(choices)
    assert result.is_valid == False


def test_simulate_with_historical_data():
    """使用历史数据模拟 - 位次>最低位次时概率低"""
    engine = AdmissionEngine(
        rules=[],
        historical_data=[
            {"college_id": 1, "rank": 5000, "year": 2024},
            {"college_id": 2, "rank": 25000, "year": 2024},
        ],
        current_user_rank=15000,
    )
    choices = [
        {"college_id": 1, "major_id": 101, "order": 1},
        {"college_id": 2, "major_id": 201, "order": 2},
    ]
    result = engine.simulate_admission(choices)
    assert len(result.simulation_results) == 2

    choice1 = result.simulation_results[0]
    choice2 = result.simulation_results[1]

    # college 1 has min_rank=5000, user_rank=15000 => user rank is worse, low prob
    assert choice1.probability < 0.5

    # college 2 has min_rank=25000, user_rank=15000 => user rank is better, high prob
    assert choice2.probability > 0.5

    assert choice1.strategy_label == "冲" or choice1.strategy_label == "稳"
    assert choice2.strategy_label == "稳" or choice2.strategy_label == "保"


def test_simulate_no_historical_data():
    """无历史数据时返回中等概率"""
    engine = AdmissionEngine(
        rules=[], historical_data=[], current_user_rank=15000
    )
    choices = [
        {"college_id": 99, "major_id": 101, "order": 1},
    ]
    result = engine.simulate_admission(choices)
    assert result.simulation_results[0].probability == 0.5


def test_strategy_classification():
    engine = AdmissionEngine(rules=[], historical_data=[], current_user_rank=10000)
    # college_id=999 无数据 → 直接返回 冲
    assert engine._classify_strategy(999) == "冲"
    # college_id=1, ranks=[5000], mu=5000 < 10000*0.7=7000 → 超出范围 → 冲
    engine2 = AdmissionEngine(rules=[], historical_data=[{"college_id": 1, "rank": 5000}], current_user_rank=10000)
    assert engine2._classify_strategy(1) == "冲"
    # college_id=2, ranks=[12000] → mu=12000 ∈ [11000,15000] → 保
    engine3 = AdmissionEngine(rules=[], historical_data=[{"college_id": 2, "rank": 12000}], current_user_rank=10000)
    assert engine3._classify_strategy(2) == "保"
    # college_id=3, ranks=[30000] → mu=30000 > 10000*1.5=15000 → 用户好太多 → 保
    engine4 = AdmissionEngine(rules=[], historical_data=[{"college_id": 3, "rank": 30000}], current_user_rank=10000)
    assert engine4._classify_strategy(3) == "保"


def test_simulate_very_high_rank():
    """位次很好时冲的概率高"""
    engine = AdmissionEngine(
        rules=[],
        historical_data=[
            {"college_id": 1, "rank": 10000, "year": 2024},
        ],
        current_user_rank=500,
    )
    result = engine.simulate_admission([
        {"college_id": 1, "major_id": 101, "order": 1},
    ])
    assert result.simulation_results[0].probability > 0.9
    assert result.simulation_results[0].strategy_label == "保"


def test_analysis_output():
    engine = AdmissionEngine(
        rules=[],
        historical_data=[
            {"college_id": 1, "rank": 5000, "year": 2024},
            {"college_id": 2, "rank": 15000, "year": 2024},
            {"college_id": 3, "rank": 30000, "year": 2024},
        ],
        current_user_rank=12000,
    )
    choices = [
        {"college_id": 1, "major_id": 101, "order": 1},
        {"college_id": 2, "major_id": 201, "order": 2},
        {"college_id": 3, "major_id": 301, "order": 3},
    ]
    result = engine.simulate_admission(choices)
    analysis = result.analysis
    assert "strategy_distribution" in analysis
    assert "admitted_by_strategy" in analysis
    assert analysis["total_choices"] == 3


if __name__ == "__main__":
    test_validate_empty_plan()
    test_validate_duplicate_choices()
    test_validate_valid_plan()
    test_validate_wrong_order()
    test_simulate_with_historical_data()
    test_simulate_no_historical_data()
    test_strategy_classification()
    test_simulate_very_high_rank()
    test_analysis_output()
    print("所有测试通过!")
