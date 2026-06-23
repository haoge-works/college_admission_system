"""
BiasAttributor — decomposes prediction error into per-factor corrections.

Instead of a single bias value, tracks correction per factor:
  - trend_bias: persistent directional trend error
  - enroll_bias: enrollment adjustment error
  - compete_bias: competition adjustment error
  - cycle_bias: 大小年 pattern error

Each factor has its own learning rate that decays with update count
and adjusts dynamically based on college-specific confidence level.
"""

import math
import json
import statistics
from datetime import datetime, timezone
from collections import defaultdict

from backend.core.helpers import compute_stats


_INTERNAL_CONF_HIGH = "high"
_INTERNAL_CONF_MID = "mid"
_INTERNAL_CONF_LOW = "low"

_CONF_WEIGHTS = {
    _INTERNAL_CONF_HIGH: 0.5,   # stable college → slow learning, don't over-correct
    _INTERNAL_CONF_MID: 1.0,    # default learning rate
    _INTERNAL_CONF_LOW: 1.8,    # volatile college → fast learning, adapt quickly
}


class BiasAttributor:
    """Per-college per-factor bias tracking with self-correcting feedback."""

    BASE_BETA = 0.3
    IQR_MULTIPLIER = 3.0
    REGIME_CHANGE_STD_THRESHOLD = 2.0  # |error| > this × std(history) → regime change
    REGIME_BOOST_UPDATES = 3  # number of updates with boosted learning after regime change

    def __init__(self):
        # Per (college_id, category) → {factor: bias_value}
        self._biases: dict[tuple, dict] = {}
        self._counts: dict[tuple, dict] = {}
        self._errors: dict[tuple, list] = defaultdict(list)
        # Confidence tracking
        self._conf_levels: dict[tuple, str] = {}
        # Regime change tracking
        self._regime_countdown: dict[tuple, int] = defaultdict(int)
        # Dirty keys for batched persistence
        self._dirty_keys: set[tuple] = set()

    # ── Public API ──

    def get_corrections(self, college_id: int, category: str) -> dict:
        """Return all factor corrections for a college. Missing factors = 0."""
        key = (college_id, category)
        return dict(self._biases.get(key, {}))

    def get_total_correction(self, college_id: int, category: str) -> float:
        """Sum of all factor corrections."""
        return sum(self.get_corrections(college_id, category).values())

    def get_confidence(self, college_id: int, category: str) -> str:
        """Return college-specific confidence level: high/mid/low."""
        key = (college_id, category)
        return self._conf_levels.get(key, "low")

    def update(self, college_id: int, category: str,
               predicted: int, actual: int,
               factors: dict) -> dict:
        """
        Update bias for each factor based on prediction error attribution.

        Args:
            predicted: predicted rank
            actual: actual rank (from feedback)
            factors: dict of {factor_name: contribution_value} from the predictor

        Returns: update info dict
        """
        key = (college_id, category)
        total_error = actual - predicted  # positive = actual higher (harder)

        # IQR outlier filter on total error
        history = self._errors[key]
        if len(history) >= 4:
            from backend.core.helpers import compute_iqr
            result = compute_iqr(history, multiplier=self.IQR_MULTIPLIER)
            if result:
                _, _, _, lo, hi = result
                if total_error < lo or total_error > hi:
                    return {"status": "skipped", "reason": "outlier", "error": total_error}

        # ── Regime change detection ──
        regime_reset = False
        if len(history) >= 3:
            s = compute_stats(history)
            mu = s["mean"]
            std_err = s["std"]
            if std_err > 0 and abs(total_error - mu) > self.REGIME_CHANGE_STD_THRESHOLD * std_err:
                # Regime change detected — reset bias for this college
                self._biases[key] = {}
                self._counts[key] = {}
                self._regime_countdown[key] = self.REGIME_BOOST_UPDATES
                regime_reset = True

        history.append(total_error)
        if len(history) > 20:
            self._errors[key] = history[-20:]

        # Initialize bias dict if needed
        if key not in self._biases:
            self._biases[key] = {}
            self._counts[key] = {}
        self._dirty_keys.add(key)

        # ── Compute college-specific confidence ──
        self._conf_levels[key] = self._compute_confidence(history)

        # ── Attribute error to each factor ──
        result = {"status": "regime_reset" if regime_reset else "updated",
                  "college_id": college_id, "category": category,
                  "total_error": total_error, "confidence": self._conf_levels[key],
                  "regime_reset": regime_reset, "factors": {}}

        if factors:
            raw_sum = sum(factors.values())
            combined = max(-0.5, min(0.5, raw_sum))
            cap_ratio = 0.5 / abs(raw_sum) if abs(raw_sum) > 0.5 else 1.0
            factor_total = sum(abs(v) for v in factors.values()) or 1
            for fname, fval in factors.items():
                attribution_ratio = abs(fval) / factor_total if factor_total else 0
                attributed_error = total_error * attribution_ratio * (1 if fval >= 0 else -1) * cap_ratio

                count = self._counts[key].get(fname, 0) + 1
                self._counts[key][fname] = count
                beta = self._compute_beta(key, count)
                old = self._biases[key].get(fname, 0.0)
                new_val = beta * attributed_error + (1 - beta) * old
                self._biases[key][fname] = new_val

                result["factors"][fname] = {
                    "attributed_error": round(attributed_error),
                    "bias_before": round(old),
                    "bias_after": round(new_val),
                    "beta": round(beta, 4),
                    "update_count": count,
                }
        else:
            count = self._counts[key].get("_total", 0) + 1
            self._counts[key]["_total"] = count
            beta = self._compute_beta(key, count)
            old = self._biases[key].get("_total", 0.0)
            new_val = beta * total_error + (1 - beta) * old
            self._biases[key]["_total"] = new_val
            result["factors"]["_total"] = {
                "attributed_error": total_error,
                "bias_before": round(old),
                "bias_after": round(new_val),
                "beta": round(beta, 4),
                "update_count": count,
            }

        return result

    # ── Internal ──

    def _compute_confidence(self, history: list[float]) -> str:
        """Derive college confidence from error history stability."""
        if len(history) < 2:
            return _INTERNAL_CONF_LOW
        s = compute_stats(history)
        mu = s["mean"]
        abs_mu = abs(mu) if abs(mu) > 0 else 1
        std_err = s["std"]
        cv = std_err / abs_mu
        if cv < 0.3 and len(history) >= 3:
            return _INTERNAL_CONF_HIGH
        if cv < 0.6:
            return _INTERNAL_CONF_MID
        return _INTERNAL_CONF_LOW

    def _compute_beta(self, key: tuple, factor_count: int) -> float:
        """Compute per-factor learning rate with confidence weighting."""
        base = self.BASE_BETA / math.sqrt(factor_count)
        conf = self._conf_levels.get(key, _INTERNAL_CONF_LOW)
        conf_weight = _CONF_WEIGHTS.get(conf, 1.0)
        # Regime boost: temporarily learn faster after regime change
        countdown = self._regime_countdown.get(key, 0)
        if countdown > 0:
            conf_weight *= 2.0
            self._regime_countdown[key] = countdown - 1
        return base * conf_weight

    # ── Persistence ──

    def get_state(self) -> dict:
        """Return serializable bias state for persistence."""
        result = {}
        for (cid, cat), biases in self._biases.items():
            key_str = f"{cid}_{cat}"
            result[key_str] = {
                "biases": dict(biases),
                "counts": dict(self._counts.get((cid, cat), {})),
                "confidence": self._conf_levels.get((cid, cat), "low"),
            }
        return result

    def load_state(self, state: dict):
        """Restore bias state from a serialized dict."""
        for key_str, data in state.items():
            parts = key_str.rsplit("_", 1)
            if len(parts) != 2:
                continue
            cid, cat = int(parts[0]), parts[1]
            key = (cid, cat)
            self._biases[key] = {k: float(v) for k, v in data.get("biases", {}).items()}
            self._counts[key] = {k: int(v) for k, v in data.get("counts", {}).items()}
            self._conf_levels[key] = data.get("confidence", "low")

    def load_from_db(self, db=None):
        """Restore bias state — prefers BiasState table, fallback to PredictionLog."""
        from backend.models.schemas import SessionLocal, PredictionLog, BiasState
        if db is None:
            own_session = True
            db = SessionLocal()
        else:
            own_session = False
        try:
            # Try BiasState table first (faster, more accurate)
            state_rows = db.query(BiasState).all()
            if state_rows:
                for row in state_rows:
                    state = json.loads(row.state_data)
                    key_str = f"{row.college_id}_{row.category}"
                    self.load_state({key_str: state})
                return

            # Fallback: replay from PredictionLog
            rows = db.query(PredictionLog).filter(
                PredictionLog.actual_rank.isnot(None),
            ).order_by(PredictionLog.feedback_at.asc()).all()
            for r in rows:
                if r.actual_rank and r.predicted_rank:
                    factors = r.factors or {"bias": r.bias_correction or 0}
                    self.update(
                        r.college_id, r.category,
                        r.predicted_rank, r.actual_rank,
                        factors=factors,
                    )
        finally:
            if own_session:
                db.close()

    def save_state_to_db(self, db=None, dirty_only=True):
        """Persist bias state to BiasState table. When dirty_only=True, only writes changed keys."""
        from backend.models.schemas import SessionLocal, BiasState
        if db is None:
            own_session = True
            db = SessionLocal()
        else:
            own_session = False
        try:
            keys_to_write = self._dirty_keys if dirty_only else set(self._biases.keys())
            for key in keys_to_write:
                if key not in self._biases:
                    continue
                cid, cat = key
                biases = self._biases[key]
                state = {
                    "biases": {k: float(v) for k, v in biases.items()},
                    "counts": {k: int(v) for k, v in self._counts.get(key, {}).items()},
                    "confidence": self._conf_levels.get(key, "low"),
                }
                existing = db.query(BiasState).filter(
                    BiasState.college_id == cid,
                    BiasState.category == cat,
                ).first()
                if existing:
                    existing.state_data = json.dumps(state, ensure_ascii=False)
                    existing.updated_at = datetime.now(timezone.utc)
                else:
                    row = BiasState(
                        college_id=cid,
                        category=cat,
                        state_data=json.dumps(state, ensure_ascii=False),
                    )
                    db.add(row)
            self._dirty_keys.clear()
            db.commit()
        finally:
            if own_session:
                db.close()
