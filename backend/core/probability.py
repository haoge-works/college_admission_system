"""Shared probability calculation — sigmoid CDF model with confidence support.

Single unified API: calculate_probability() in engine.py is the main entry point.
This module provides the underlying math:
  - compute_admission_probability: CDF for multi-year data
  - compute_predicted_probability: sigmoid for single predicted rank (always sigmoid)
"""

import math

from backend.core.helpers import compute_stats


def compute_admission_probability(user_rank: int, historical_ranks: list[int]) -> float:
    """Compute admission probability using z-score and standard normal CDF (multi-year data).

    z = (mean(historical) - user_rank) / stdev(historical)
    prob = Φ(z)

    When user_rank == mean(historical), prob = 0.5.
    Returns value in [0.05, 0.95].
    """
    if not historical_ranks:
        return 0.5

    n = len(historical_ranks)
    if n == 1:
        return _sigmoid_prob(user_rank, historical_ranks[0], sigma=None)

    stats = compute_stats(historical_ranks)
    std = max(stats["std"], 1.0)
    z = (stats["mean"] - user_rank) / std
    prob = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return round(max(0.05, min(0.95, prob)), 4)


def compute_predicted_probability(
    user_rank: int,
    predicted_rank: int,
    confidence: str = "mid",
    confidence_interval: dict | None = None,
    margin_weight: float | None = None,
) -> float:
    """Compute admission probability from a single predicted rank (sigmoid only).

    When user_rank == predicted_rank, prob ≈ 0.7 (maps to 稳).
    margin_weight: 0~0.5, from margin-based prediction. Higher → tighter confidence band.
    """
    return _sigmoid_prob(user_rank, predicted_rank, confidence,
                         confidence_interval, margin_weight=margin_weight)


def _sigmoid_prob(
    user_rank: int,
    predicted_rank: int,
    confidence: str | None = None,
    confidence_interval: dict | None = None,
    sigma: float | None = None,
    margin_weight: float | None = None,
) -> float:
    """Sigmoid probability: p = 1 / (1 + exp(-(z + offset))), z = (pred - user) / σ

    offset shifts the curve so that when diff=0 (equal ranks), p ≈ 0.7 (稳).
    """
    diff = predicted_rank - user_rank
    OFFSET = math.log(0.7 / 0.3)  # ≈ 0.847, maps diff=0 → p=0.7

    if sigma is None:
        if confidence_interval and confidence_interval.get("std"):
            sigma = confidence_interval["std"]
        else:
            sigma = max(user_rank * 0.15, 500.0)

        if confidence == "high":
            sigma *= 0.8
        elif confidence == "low":
            sigma *= 1.5

        if margin_weight is not None:
            sigma *= max(0.7, min(1.3, 1.0 - margin_weight * 0.6))

    z = diff / sigma + OFFSET
    prob = 1.0 / (1.0 + math.exp(-z))
    return round(max(0.05, min(0.95, prob)), 4)


def compute_confidence_interval(
    historical_ranks: list[int], confidence: float = 0.95
) -> dict | None:
    """Return {mean, lower, upper, std, n} for the admission cutoff estimate."""
    n = len(historical_ranks)
    if n < 2:
        return None
    stats = compute_stats(historical_ranks)
    mean_val = stats["mean"]
    std = max(stats["std"], 1.0)
    # Use t-distribution for small n (<30), z for large n
    t_table = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
               6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
               12: 2.179, 15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042}
    z_map = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
    df = n - 1
    if df < 30:
        # Find closest df in t_table
        closest_df = min(t_table.keys(), key=lambda k: abs(k - df))
        crit = t_table[closest_df]
    else:
        crit = z_map.get(confidence, 1.96)
    margin = crit * std / math.sqrt(n)
    return {
        "mean": round(mean_val),
        "lower": round(mean_val - margin),
        "upper": round(mean_val + margin),
        "std": round(std, 1),
        "n": n,
    }
