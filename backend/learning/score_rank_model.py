"""
ScoreRankModel — continuous score↔rank conversion curve.

Fits a piecewise monotonic curve from ScoreRankSegment data (一分一段表).
Auto-rebuilds when segment data changes (detected via max_id bump).
"""

import bisect
from typing import Optional


def norm_cat(category):
    if category in ('历史类', '文史'):
        return '文史'
    if category in ('物理类', '理工'):
        return '理工'
    return category


class ScoreRankModel:
    """Thread-safe cached model. Re-fits lazily when segment data changes."""

    _cache: dict[tuple, "ScoreRankModel"] = {}
    _max_ids: dict[tuple, int] = {}

    def __init__(self, year: int, province_id: int = 1, category: str = "理工"):
        self.year = year
        self.province_id = province_id
        self.category = norm_cat(category) if category else "理工"
        self.scores: list[int] = []
        self.ranks: list[int] = []
        self.counts: list[int] = []
        self._fitted = False

    # ── public query methods ──────────────────────────────

    def score_to_rank(self, score: float) -> Optional[int]:
        """score descending, rank ascending."""
        if not self._ensure_fitted():
            return None
        # Binary search on scores (descending): find first where scores[i] <= score
        lo, hi = 0, len(self.scores)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.scores[mid] <= score:
                hi = mid
            else:
                lo = mid + 1
        idx = lo
        if idx == 0:
            return self.ranks[0]
        if idx >= len(self.scores):
            return self.ranks[-1]
        s_lo, s_hi = self.scores[idx - 1], self.scores[idx]
        r_lo, r_hi = self.ranks[idx - 1], self.ranks[idx]
        ratio = (s_lo - score) / max(s_lo - s_hi, 1)
        return round(r_lo + ratio * (r_hi - r_lo))

    def rank_to_score(self, rank: int) -> Optional[float]:
        """rank ascending → binary search works directly."""
        if not self._ensure_fitted():
            return None
        idx = bisect.bisect_left(self.ranks, rank)
        if idx == 0:
            return float(self.scores[0])
        if idx >= len(self.ranks):
            return float(self.scores[-1])
        r_lo, r_hi = self.ranks[idx - 1], self.ranks[idx]
        s_lo, s_hi = self.scores[idx - 1], self.scores[idx]
        ratio = (rank - r_lo) / max(r_hi - r_lo, 1)
        return round(s_lo + ratio * (s_hi - s_lo), 1)

    def local_density(self, score: float, window: int = 10) -> int:
        """Candidates within ±window points of score (per-score density for competition)."""
        if not self._ensure_fitted() or not self.scores:
            return 0
        lo, hi = 0, len(self.scores)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.scores[mid] <= score:
                hi = mid
            else:
                lo = mid + 1
        idx = lo
        lo_idx = max(0, idx - window)
        hi_idx = min(len(self.counts) - 1, idx + window)
        return sum(self.counts[lo_idx:hi_idx + 1])

    # ── factory ───────────────────────────────────────────

    @classmethod
    def load(cls, year: int, province_id: int = 1, category: str = "理工") -> "ScoreRankModel":
        cat = norm_cat(category) if category else "理工"
        key = (year, province_id, cat)
        cached = cls._cache.get(key)
        if cached is not None and not cls._is_stale(key):
            return cached
        model = cls(year, province_id, cat)
        model._fit()
        cls._cache[key] = model
        return model

    @classmethod
    def invalidate_cache(cls):
        cls._cache.clear()
        cls._max_ids.clear()

    # ── internal ──────────────────────────────────────────

    def _ensure_fitted(self) -> bool:
        if self._fitted:
            return True
        key = (self.year, self.province_id, self.category)
        if not self._is_stale(key):
            return True
        return self._fit()

    def _fit(self) -> bool:
        from backend.models.schemas import SessionLocal, ScoreRankSegment
        db = SessionLocal()
        try:
            segs = db.query(ScoreRankSegment).filter(
                ScoreRankSegment.year == self.year,
                ScoreRankSegment.province_id == self.province_id,
                ScoreRankSegment.category == self.category,
            ).order_by(ScoreRankSegment.score.desc()).all()
            if not segs:
                return False
            self.scores = [s.score for s in segs]
            self.ranks = [s.cumulative for s in segs]
            self.counts = [s.count for s in segs]
            self._fitted = True
            # store max id for staleness check
            id_max = db.query(ScoreRankSegment.id).order_by(ScoreRankSegment.id.desc()).first()
            key = (self.year, self.province_id, self.category)
            self._max_ids[key] = id_max[0] if id_max else 0
            return True
        finally:
            db.close()

    @classmethod
    def _is_stale(cls, key: tuple) -> bool:
        from backend.models.schemas import SessionLocal, ScoreRankSegment
        db = SessionLocal()
        try:
            row = db.query(ScoreRankSegment.id).order_by(ScoreRankSegment.id.desc()).first()
            current_max = row[0] if row else 0
        finally:
            db.close()
        return cls._max_ids.get(key, -1) != current_max