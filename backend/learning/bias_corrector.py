"""
BiasCorrector — lightweight learning loop for EMA predictions.

Tracks per-college prediction bias using EMA of historical errors.
Safe: outlier filtering, convergence guarantee, upper bound clamp.
"""

import math
import statistics
from collections import defaultdict


class BiasCorrector:
    """Per-college bias tracking with self-correcting feedback.

    bias_new = β × error + (1-β) × bias_old
    β = BASE_BETA / sqrt(n)  — decays with update count for convergence.

    Guards:
      1. Outlier filter: skip if |error| > 3×IQR of past errors
      2. Convergence: β → 0 as n → ∞, bias stabilizes
      3. Clamp: |bias| ≤ min(0.3 × |base_prediction|, 5000)
    """

    BASE_BETA = 0.3
    IQR_MULTIPLIER = 3.0
    MAX_FRACTION = 0.3
    MAX_ABS = 5000

    def __init__(self):
        # key: (college_id, category)
        self._bias: dict[tuple[int, str], float] = {}
        self._update_count: dict[tuple[int, str], int] = {}
        # Store recent errors for IQR outlier detection
        self._error_history: dict[tuple[int, str], list[float]] = defaultdict(list)
        self._max_history = 10  # keep last N errors for IQR

    def get_correction(self, college_id: int, category: str, base_prediction: float) -> float:
        """Return bias correction (clamped). 0 if no history."""
        key = (college_id, category)
        raw_bias = self._bias.get(key, 0.0)
        if raw_bias == 0.0:
            return 0.0
        cap = min(abs(base_prediction) * self.MAX_FRACTION, self.MAX_ABS)
        return max(-cap, min(cap, raw_bias))

    def update(self, college_id: int, category: str,
               predicted: int, actual: int) -> dict:
        """Update bias using prediction error. Returns update info dict."""
        key = (college_id, category)
        error = actual - predicted  # positive = actual higher than predicted (harder)

        # Guard 1: outlier filter
        history = self._error_history[key]
        if len(history) >= 4:
            from backend.core.helpers import compute_iqr
            result = compute_iqr(history, multiplier=self.IQR_MULTIPLIER)
            if result:
                _, _, _, lo, hi = result
                if error < lo or error > hi:
                    return {"status": "skipped", "reason": "outlier", "error": error}

        # Record error
        history.append(error)
        if len(history) > self._max_history:
            history.pop(0)

        # Guard 2: decaying learning rate
        count = self._update_count.get(key, 0) + 1
        self._update_count[key] = count
        beta = self.BASE_BETA / math.sqrt(count)

        # EMA update
        old_bias = self._bias.get(key, 0.0)
        new_bias = beta * error + (1 - beta) * old_bias
        self._bias[key] = new_bias

        return {
            "status": "updated",
            "college_id": college_id,
            "category": category,
            "error": error,
            "bias_before": round(old_bias),
            "bias_after": round(new_bias),
            "beta": round(beta, 4),
            "update_count": count,
        }

    def load_from_db(self):
        """Restore bias state from PredictionLog on startup."""
        from backend.models.schemas import SessionLocal, PredictionLog
        db = SessionLocal()
        try:
            rows = db.query(PredictionLog).filter(
                PredictionLog.actual_rank.isnot(None),
                PredictionLog.bias_correction.isnot(None),
            ).order_by(PredictionLog.feedback_at.asc()).all()
            for r in rows:
                if r.bias_correction is not None:
                    key = (r.college_id, r.category)
                    error = r.actual_rank - r.predicted_rank
                    # IQR outlier filter (same logic as update())
                    history = self._error_history[key]
                    if len(history) >= 4:
                        from backend.core.helpers import compute_iqr
                        result = compute_iqr(history, multiplier=self.IQR_MULTIPLIER)
                        if result:
                            _, _, _, lo, hi = result
                            if error < lo or error > hi:
                                continue
                    count = self._update_count.get(key, 0) + 1
                    self._update_count[key] = count
                    beta = self.BASE_BETA / math.sqrt(count)
                    old_bias = self._bias.get(key, 0.0)
                    self._bias[key] = beta * error + (1 - beta) * old_bias
                    history.append(error)
        finally:
            db.close()
