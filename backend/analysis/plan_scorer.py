"""Plan scoring engine — evaluates a list of college choices on multiple dimensions.

Score dimensions (each 0-100, weighted):
  - 录取可能性 (40%): average admission probability
  - 梯度合理性 (20%): distribution across 冲/稳/保
  - 院校层次 (20%): weighted by college level
  - 专业匹配 (10%): subject requirement matching ratio
  - 趋势稳定性 (10%): historical trend of enrollment plan
"""

import math
from typing import Optional

# Weights
W_PROB = 0.40
W_GRADIENT = 0.20
W_LEVEL = 0.20
W_MATCH = 0.10
W_TREND = 0.10

LEVEL_SCORES = {
    "985": 100,
    "211": 80,
    "双一流": 60,
    "普通": 40,
}

TREND_SCORES = {"扩招": 100, "稳定": 60, "缩招": 20, "数据不足": 50}

def score_plan(
    choices: list[dict],
    user_rank: int | None = None,
    category: str = "理工",
    user_subjects: list[str] | None = None,
) -> dict:
    """Score a list of college choices.

    Each choice dict must have at least 'college_id'.
    Optional fields: 'college_level', 'probability', 'strategy', 'subjects_match'.
    """
    n = len(choices) if choices else 1

    prob_scores = _score_probability(choices)
    gradient_score = _score_gradient(choices)
    level_score = _score_levels(choices)
    match_score = _score_subject_match(choices, user_subjects) if user_subjects else 50.0
    trend_score = _score_trend(choices)

    total = (
        prob_scores["score"] * W_PROB
        + gradient_score * W_GRADIENT
        + level_score * W_LEVEL
        + match_score * W_MATCH
        + trend_score * W_TREND
    )

    return {
        "total_score": round(total, 1),
        "dimensions": {
            "probability": {**prob_scores, "weight": W_PROB},
            "gradient": {"score": gradient_score, "weight": W_GRADIENT, "label": "梯度合理性"},
            "level": {"score": level_score, "weight": W_LEVEL, "label": "院校层次"},
            "subject_match": {"score": match_score, "weight": W_MATCH, "label": "专业匹配"},
            "trend": {"score": trend_score, "weight": W_TREND, "label": "趋势稳定性"},
        },
        "choice_scores": _score_each_choice(choices),
    }


def _score_probability(choices: list[dict]) -> dict:
    """Score based on average admission probability. 目标: avg prob in [0.3, 0.8]."""
    probs = [c.get("probability") for c in choices if c.get("probability") is not None]
    if not probs:
        return {"score": 50.0, "avg": 0.0, "label": "录取可能性"}
    avg = sum(probs) / len(probs)
    # optimal range 0.3-0.8 (冲稳保), score = 100 - |avg - 0.55| * 200
    raw = 100 - abs(avg - 0.55) * 200
    return {"score": round(max(0, min(100, raw)), 1), "avg": round(avg, 3), "label": "录取可能性"}


def _score_gradient(choices: list[dict]) -> float:
    """Score gradient distribution. 理想: 冲30% 稳30% 保40%."""
    labels = [c.get("strategy", "") for c in choices]
    if not labels:
        return 50.0
    n = len(labels)
    reach = sum(1 for l in labels if l == "冲") / n
    match = sum(1 for l in labels if l == "稳") / n
    safety = sum(1 for l in labels if l == "保") / n
    ideal_reach, ideal_match, ideal_safety = 0.30, 0.30, 0.40
    err = abs(reach - ideal_reach) + abs(match - ideal_match) + abs(safety - ideal_safety)
    return round(max(0, 100 - err * 100), 1)


def _score_levels(choices: list[dict]) -> float:
    """Score by college level distribution. 985/211 = better score."""
    levels = [c.get("college_level", c.get("level", "")) for c in choices]
    if not levels:
        return 50.0
    avg = sum(LEVEL_SCORES.get(l, 40) for l in levels) / len(levels)
    return round(avg, 1)


def _score_subject_match(choices: list[dict], user_subjects: list[str] | None) -> float:
    """Score by how many choices have matching subjects."""
    if not user_subjects:
        return 50.0
    matches = [c for c in choices if c.get("subjects_match", True)]
    ratio = len(matches) / len(choices) if choices else 1
    return round(ratio * 100, 1)


def _score_trend(choices: list[dict]) -> float:
    """Score by enrollment plan trends."""
    trends = [c.get("enrollment_plan", {}).get("trend", "") for c in choices]
    if not trends:
        return 50.0
    avg = sum(TREND_SCORES.get(t, 50) for t in trends) / len(trends)
    return round(avg, 1)


def _score_each_choice(choices: list[dict]) -> list[dict]:
    """Score each individual choice."""
    result = []
    for c in choices:
        prob = c.get("probability", 0.5)
        strategy = c.get("strategy", "")
        level = c.get("college_level", c.get("level", ""))
        level_s = LEVEL_SCORES.get(level, 40)
        total = prob * 50 + level_s * 0.3 + (100 if strategy else 50) * 0.2
        result.append({
            "college_id": c.get("college_id"),
            "college_name": c.get("college_name", ""),
            "score": round(min(100, total), 1),
            "probability": prob,
            "strategy": strategy,
            "level_score": level_s,
        })
    return result


def compare_plan_scores(
    plan_a_choices: list[dict],
    plan_b_choices: list[dict],
    user_rank: int | None = None,
    category: str = "理工",
    user_subjects: list[str] | None = None,
) -> dict:
    """Compare two plans and return scoring + difference summary."""
    score_a = score_plan(plan_a_choices, user_rank, category, user_subjects)
    score_b = score_plan(plan_b_choices, user_rank, category, user_subjects)
    dims = {}
    for key in score_a["dimensions"]:
        da = score_a["dimensions"][key]
        db = score_b["dimensions"][key]
        dims[key] = {
            "a": da["score"],
            "b": db["score"],
            "diff": round(da["score"] - db["score"], 1),
            "label": da["label"],
        }
    return {
        "scores": {"a": score_a["total_score"], "b": score_b["total_score"]},
        "winner": "a" if score_a["total_score"] > score_b["total_score"]
                  else "b" if score_b["total_score"] > score_a["total_score"]
                  else "tie",
        "dimensions": dims,
    }
