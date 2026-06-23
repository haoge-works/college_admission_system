"""分析引擎单元测试"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.analysis.engine import (
    analyze_trends,
    analyze_college_full,
    _classify_trend,
    classify_strategy,
    calculate_probability,
    recommend_strategy,
    analyze_rank_distribution,
)


def test_analyze_trends_empty():
    assert analyze_trends([]) == {}


def test_analyze_trends_single_year():
    data = [{"year": 2024, "min_score": 600, "min_rank": 5000}]
    result = analyze_trends(data)
    assert result["years"] == [2024]
    assert result["score_range"]["min"] == 600
    assert result["rank_range"]["min"] == 5000
    assert result["rank_trend"] == "数据不足"
    assert result["score_trend"] == "数据不足"


def test_analyze_trends_two_years():
    data = [
        {"year": 2023, "min_score": 580, "min_rank": 8000},
        {"year": 2024, "min_score": 600, "min_rank": 6000},
    ]
    result = analyze_trends(data)
    assert result["years"] == [2023, 2024]
    assert "score_trend" in result
    assert "rank_trend" in result
    assert "rank_change" in result
    assert "score_change" in result


def test_analyze_trends_multiple_years():
    data = [
        {"year": 2022, "min_score": 580, "min_rank": 8000},
        {"year": 2023, "min_score": 590, "min_rank": 7000},
        {"year": 2024, "min_score": 600, "min_rank": 5000},
    ]
    result = analyze_trends(data)
    assert len(result["years"]) == 3
    assert result["score_trend"] == "上涨趋势"
    assert result["rank_trend"] == "上涨趋势"
    assert "rank_volatility" in result


def test_analyze_trends_downward():
    """分数下降、位次下降（变大=变差）"""
    data = [
        {"year": 2022, "min_score": 600, "min_rank": 5000},
        {"year": 2023, "min_score": 590, "min_rank": 7000},
        {"year": 2024, "min_score": 580, "min_rank": 9000},
    ]
    result = analyze_trends(data)
    assert result["score_trend"] == "下降趋势"
    assert result["rank_trend"] == "下降趋势"


def test_analyze_trends_flat():
    """基本持平（变化<2%）"""
    data = [
        {"year": 2022, "min_score": 590, "min_rank": 7000},
        {"year": 2023, "min_score": 592, "min_rank": 6950},
        {"year": 2024, "min_score": 591, "min_rank": 7020},
    ]
    result = analyze_trends(data)
    assert result["score_trend"] == "基本持平"
    assert result["rank_trend"] == "基本持平"


def test_classify_trend():
    assert _classify_trend([100, 110, 120], higher_is_up=True) == "上涨趋势"
    assert _classify_trend([120, 110, 100], higher_is_up=True) == "下降趋势"
    assert _classify_trend([100, 101, 100], higher_is_up=True) == "基本持平"
    # rank: smaller = better
    assert _classify_trend([10000, 8000, 5000], higher_is_up=False) == "上涨趋势"
    assert _classify_trend([5000, 8000, 10000], higher_is_up=False) == "下降趋势"


def test_analyze_college_full():
    toudang = [
        {"year": 2023, "min_score": 580, "min_rank": 8000},
        {"year": 2024, "min_score": 600, "min_rank": 6000},
    ]
    major = [
        {"year": 2023, "min_score": 585, "min_rank": 7500},
        {"year": 2024, "min_score": 605, "min_rank": 5500},
    ]
    result = analyze_college_full(1, "测试大学", toudang, major)
    assert result["college_id"] == 1
    assert result["college_name"] == "测试大学"
    assert "toudang_trends" in result
    assert "major_trends" in result
    assert "summary" in result
    assert "位次" in result["summary"]
    assert "分数" in result["summary"]


def test_analyze_college_full_no_major():
    """没有专业分数线时只返回投档线分析"""
    toudang = [{"year": 2024, "min_score": 600, "min_rank": 5000}]
    result = analyze_college_full(1, "测试大学", toudang, [])
    assert "toudang_trends" in result
    assert "major_trends" not in result


def test_classify_strategy():
    # mean=4000 ∈ [3500,4500] → 冲
    assert classify_strategy(5000, [4000]) == "冲"
    # mean=7000 ∈ [5501,7500] → 保
    assert classify_strategy(5000, [7000]) == "保"
    # mean=5000 ∈ [4501,5500] → 稳
    assert classify_strategy(5000, [5000]) == "稳"
    # mean=1000 < 1500(=5000*0.3) → 差距过大 None
    assert classify_strategy(5000, [1000]) is None


def test_detect_alternation():
    from backend.learning.cutoff_predictor import CutoffPredictor
    # 大小年: 高→低→高
    assert CutoffPredictor._detect_alternation([9000, 4500, 11000]) < 1.0
    # 大小年: 低→高→低
    assert CutoffPredictor._detect_alternation([3000, 8000, 4000]) < 1.0
    # 持续下降: 无大小年
    assert CutoffPredictor._detect_alternation([9000, 7000, 5000]) == 1.0
    # 持续上升: 无大小年
    assert CutoffPredictor._detect_alternation([3000, 6000, 9000]) == 1.0
    # 数据不足: 无大小年
    assert CutoffPredictor._detect_alternation([5000, 6000]) == 1.0
    assert CutoffPredictor._detect_alternation([5000]) == 1.0

def test_probability_better_rank():
    prob = calculate_probability(5000, [10000])
    assert prob > 0.7


def test_probability_worse_rank():
    prob = calculate_probability(20000, [10000])
    assert prob < 0.5


def test_probability_no_history():
    prob = calculate_probability(15000, [])
    assert prob == 0.5


def test_recommend_strategy():
    colleges = [
        {"id": 99901, "name": "某重点大学", "level": "211", "location": "北京"},
        {"id": 99902, "name": "测试大学", "level": "211", "location": "昆明"},
    ]
    toudang_lines = [
        # CDF: mean=8500, std≈1414, z≈-1.06, Φ(z)≈0.14 → 冲
        {"college_id": 99901, "min_rank": 7500, "min_score": 620, "year": 2023},
        {"college_id": 99901, "min_rank": 9500, "min_score": 605, "year": 2024},
        # CDF: mean=15000, std≈1414, z≈3.54, Φ(z)≈0.95 → 保
        {"college_id": 99902, "min_rank": 14000, "min_score": 590, "year": 2023},
        {"college_id": 99902, "min_rank": 16000, "min_score": 575, "year": 2024},
    ]
    result = recommend_strategy(10000, colleges, toudang_lines, top_n=5)
    assert "recommendations" in result
    assert "summary" in result
    recs = result["recommendations"]
    assert len(recs["reach"]) > 0
    assert len(recs["safety"]) > 0


def test_rank_distribution():
    lines = [
        {"min_rank": 1000, "min_score": 620},
        {"min_rank": 3000, "min_score": 600},
        {"min_rank": 8000, "min_score": 580},
        {"min_rank": 15000, "min_score": 550},
        {"min_rank": 25000, "min_score": 530},
    ]
    result = analyze_rank_distribution(lines)
    assert len(result) > 0
    total_pct = sum(r.get("percentage", 0) for r in result)
    assert abs(total_pct - 100.0) < 0.1
    # verify score fields exist
    for r in result:
        assert "score_min" in r
        assert "score_max" in r
        assert "score_avg" in r


if __name__ == "__main__":
    test_analyze_trends_empty()
    test_analyze_trends_single_year()
    test_analyze_trends_two_years()
    test_analyze_trends_multiple_years()
    test_analyze_trends_downward()
    test_analyze_trends_flat()
    test_classify_trend()
    test_analyze_college_full()
    test_analyze_college_full_no_major()
    test_classify_strategy()
    test_probability_better_rank()
    test_probability_worse_rank()
    test_probability_no_history()
    test_recommend_strategy()
    test_rank_distribution()
    print("所有分析引擎测试通过!")
