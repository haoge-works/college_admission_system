"""Shared helpers — category matching, batch querying, IQR, location filtering, statistics."""

import math
import statistics
from typing import Optional

CATEGORY_GROUPS = {
    '理工': ['理工', '物理类'], '物理类': ['理工', '物理类'],
    '文史': ['文史', '历史类'], '历史类': ['文史', '历史类'],
}

def match_cat(q, column, category):
    group = CATEGORY_GROUPS.get(category)
    return q.filter(column.in_(group)) if group else q

def norm_cat(category):
    if category in ('历史类', '文史'):
        return '文史'
    if category in ('物理类', '理工'):
        return '理工'
    return category

def batch_query(db, model, ids, id_column="college_id"):
    """Batch query by a list of IDs, return dict {id_column: name}."""
    if not ids:
        return {}
    rows = db.query(model).filter(model.id.in_(ids)).all()
    return {getattr(r, id_column): r.name for r in rows}

def batch_query_map(db, model, ids, id_column="id"):
    """Batch query by a list of IDs, return dict {id_column: object}."""
    if not ids:
        return {}
    rows = db.query(model).filter(model.id.in_(ids)).all()
    return {getattr(r, id_column): r for r in rows}


def filter_college_by_location(query, college_model, location: str):
    """Apply location filter to College query — expands province names to city list."""
    from backend.core.constants import PROVINCE_CITIES
    if location in PROVINCE_CITIES:
        return query.filter(college_model.location.in_(PROVINCE_CITIES[location]))
    return query.filter(college_model.location.like(f"%{location}%"))

def matching_college_ids(db, college_model, location: str) -> list[int]:
    """Return college IDs matching a location (province → cities, else LIKE)."""
    from backend.core.constants import PROVINCE_CITIES
    from sqlalchemy import or_
    cities = PROVINCE_CITIES.get(location, [location])
    if not cities:
        return []
    filters = [college_model.location.like(f"%{city}%") for city in cities]
    rows = db.query(college_model.id).filter(or_(*filters)).all()
    return list(set(r[0] for r in rows))

def search_college_ids(db, college_model, name: str) -> list[int]:
    """Return college IDs matching a fuzzy name search."""
    return [r[0] for r in db.query(college_model.id).filter(
        college_model.name.like(f"%{name}%")).all()]

def build_name_map(db, model, ids: list, id_col="id", name_col="name") -> dict:
    """Build {id: name} dict from a model by IDs."""
    if not ids:
        return {}
    rows = db.query(model).filter(model.id.in_(ids)).all()
    return {getattr(r, id_col): getattr(r, name_col) for r in rows}

def compute_iqr(data, multiplier=1.5):
    """Unified IQR computation using exclusive Tukey hinges (median excluded for odd n).

    Args:
        data: list of numeric values
        multiplier: IQR multiplier for bounds (e.g. 1.5 for outlier detection, 3.0 for extreme outliers)

    Returns: (q1, q3, iqr, lower, upper) or None if insufficient data.
    """
    if len(data) < 2:
        return None
    sorted_d = sorted(data)
    n = len(sorted_d)
    q1 = statistics.median(sorted_d[:n // 2]) if n >= 2 else sorted_d[0]
    q3 = statistics.median(sorted_d[(n + 1) // 2:]) if n >= 2 else sorted_d[-1]
    iqr = q3 - q1
    if iqr == 0:
        return None
    lower = q1 - multiplier * iqr
    upper = q3 + multiplier * iqr
    return (q1, q3, iqr, lower, upper)


def compute_stats(values: list) -> dict:
    """Return {mean, variance, std, n} with sample std (Bessel, n-1).

    For n<2 returns zero std; caller must guard if needed.
    """
    n = len(values)
    if n < 2:
        return {"mean": values[0] if n == 1 else 0, "variance": 0.0, "std": 0.0, "n": n}
    mu = sum(values) / n
    var = sum((v - mu) ** 2 for v in values) / (n - 1)
    return {"mean": mu, "variance": var, "std": math.sqrt(var), "n": n}
