"""
FeatureExtractor — unified data extraction for the prediction pipeline.

Extracts all required historical data in a single DB session.
"""

from collections import defaultdict
from statistics import median
from typing import Optional

from sqlalchemy import func

from backend.core.helpers import match_cat


class FeatureExtractor:
    """Extract features for one or more colleges in a single session."""

    def __init__(self, db):
        self.db = db

    def extract_all(self, college_ids: list[int], target_year: int,
                    category: str = "理工", province_id: int = 1) -> dict:
        """Extract ALL features for given colleges. Returns nested dict."""
        control_lookup = self._extract_control_scores(province_id, category)
        return {
            "ranks_by_year": self._extract_ranks(college_ids, target_year, category),
            "plans_by_key": self._extract_plans(college_ids, category),
            "batch_ids": self._extract_batch_ids(college_ids, target_year, category),
            "qualified_by_batch": self._extract_qualified(province_id, category),
            "per_year_batch": self._extract_per_year_batch(college_ids, target_year, category),
            "control_score_lookup": control_lookup,
        }

    def _extract_ranks(self, college_ids, target_year, category):
        """Historical min_rank per college per year (median across duplicates)."""
        from backend.models.schemas import ToudangLine
        q = self.db.query(ToudangLine).filter(
            ToudangLine.college_id.in_(college_ids),
            ToudangLine.year < target_year,
            ToudangLine.min_rank.isnot(None),
        )
        q = match_cat(q, ToudangLine.student_category, category)
        rows = q.all()
        raw = defaultdict(lambda: defaultdict(list))
        for r in rows:
            raw[r.college_id][r.year].append(r.min_rank)
        result = {}
        for cid, ym in raw.items():
            result[cid] = {y: int(median(v)) for y, v in ym.items()}
        return result

    def _extract_plans(self, college_ids, category):
        """Enrollment plan counts per college per year (SQL GROUP BY)."""
        from backend.models.schemas import EnrollmentPlan
        q = self.db.query(
            EnrollmentPlan.college_id,
            EnrollmentPlan.year,
            func.sum(EnrollmentPlan.planned_count).label("total"),
        ).filter(
            EnrollmentPlan.college_id.in_(college_ids),
        )
        q = match_cat(q, EnrollmentPlan.student_category, category)
        q = q.group_by(EnrollmentPlan.college_id, EnrollmentPlan.year)
        return {(r.college_id, r.year): r.total for r in q.all()}

    def _extract_batch_ids(self, college_ids, target_year, category):
        """Each college's latest batch_id (from most recent ToudangLine)."""
        from backend.models.schemas import ToudangLine
        q = self.db.query(ToudangLine).filter(
            ToudangLine.college_id.in_(college_ids),
            ToudangLine.year < target_year,
            ToudangLine.min_rank.isnot(None),
        )
        q = match_cat(q, ToudangLine.student_category, category)
        rows = q.all()
        result = {}
        for r in rows:
            if r.college_id not in result or r.year > result[r.college_id][0]:
                result[r.college_id] = (r.year, r.batch_id)
        return {cid: bid for cid, (_, bid) in result.items()}

    def _extract_qualified(self, province_id, category):
        """Qualified counts per batch per year (SQL GROUP BY)."""
        from backend.models.schemas import BatchQualifiedCount
        q = self.db.query(
            BatchQualifiedCount.batch_id,
            BatchQualifiedCount.year,
            func.sum(BatchQualifiedCount.qualified_count).label("total"),
        ).filter(
            BatchQualifiedCount.province_id == province_id,
        )
        q = match_cat(q, BatchQualifiedCount.category, category)
        q = q.group_by(BatchQualifiedCount.batch_id, BatchQualifiedCount.year)
        result = defaultdict(dict)
        for r in q.all():
            result[r.batch_id][r.year] = r.total
        return dict(result)

    def _extract_per_year_batch(self, college_ids, target_year, category):
        """Per-year batch_id for each college from historical ToudangLine."""
        from backend.models.schemas import ToudangLine
        q = self.db.query(
            ToudangLine.college_id, ToudangLine.year, ToudangLine.batch_id,
        ).filter(
            ToudangLine.college_id.in_(college_ids),
            ToudangLine.year < target_year,
            ToudangLine.min_rank.isnot(None),
        )
        q = match_cat(q, ToudangLine.student_category, category)
        rows = q.all()
        result = defaultdict(dict)
        for r in rows:
            result[r.college_id][r.year] = r.batch_id
        return dict(result)

    def _extract_control_scores(self, province_id, category):
        """Control scores per batch per year from BatchQualifiedCount."""
        from backend.models.schemas import BatchQualifiedCount
        q = self.db.query(BatchQualifiedCount).filter(
            BatchQualifiedCount.province_id == province_id,
        )
        q = match_cat(q, BatchQualifiedCount.category, category)
        rows = q.all()
        result = defaultdict(dict)
        for r in rows:
            if r.control_score:
                result[r.batch_id][r.year] = r.control_score
        return dict(result)
