"""
AdaptiveProbability — thin wrapper around normal-CDF probability.

Queries historical ranks from DB, delegates to compute_admission_probability.
Also provides confidence interval for the cutoff estimate.
"""

from typing import Optional
from backend.core.probability import compute_admission_probability, compute_confidence_interval


class AdaptiveProbability:

    def __init__(self, years: Optional[list[int]] = None, province_id: int = 1):
        self.years = years or [2023, 2024]
        self.province_id = province_id

    def calculate(self, user_rank: int, college_id: int) -> Optional[float]:
        """Return probability in [0.05, 0.95], or None if no historical data."""
        historical = self._get_historical_ranks(college_id)
        if not historical:
            return None
        return compute_admission_probability(user_rank, historical)

    def confidence_interval(self, college_id: int) -> Optional[dict]:
        historical = self._get_historical_ranks(college_id)
        return compute_confidence_interval(historical)

    def _get_historical_ranks(self, college_id: int) -> list[int]:
        from backend.models.schemas import SessionLocal, ToudangLine
        db = SessionLocal()
        try:
            rows = db.query(ToudangLine).filter(
                ToudangLine.college_id == college_id,
                ToudangLine.year.in_(self.years),
                ToudangLine.min_rank.isnot(None),
            ).all()
            return [r.min_rank for r in rows if r.min_rank]
        finally:
            db.close()
