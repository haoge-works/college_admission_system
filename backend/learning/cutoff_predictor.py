"""
CutoffPredictor — backward-compatible wrapper around RatioPredictor.

Maintains the original API for existing callers (router.py, etc.)
while using the new year-ratio prediction pipeline internally.
"""

from typing import Optional
from backend.learning.predictor.core import RatioPredictor
from backend.learning.predictor.attribution import BiasAttributor

# Module-level singletons
_predictor: Optional[RatioPredictor] = None
_attributor: Optional[BiasAttributor] = None


def get_predictor() -> RatioPredictor:
    global _predictor
    if _predictor is None:
        _predictor = RatioPredictor()
    return _predictor


def get_bias_corrector() -> BiasAttributor:
    """Legacy name — kept for backward compatibility."""
    global _attributor
    if _attributor is None:
        _attributor = BiasAttributor()
        _attributor.load_from_db()
    return _attributor


from backend.core.helpers import CATEGORY_GROUPS, match_cat, norm_cat


class CutoffPredictor:
    """Backward-compatible predictor class. Delegates to RatioPredictor."""

    @staticmethod
    def _detect_alternation(values: list[float]) -> float:
        """Exposed for legacy consumers (e.g. tests)."""
        from backend.learning.predictor.core import RatioPredictor
        rp = RatioPredictor()
        if len(values) < 3:
            return 1.0
        diffs = [values[i] - values[i - 1] for i in range(len(values) - 3, len(values))]
        if len(diffs) < 2:
            return 1.0
        if diffs[-2] * diffs[-1] < 0:
            ratio = abs(diffs[-1]) / max(abs(diffs[-2]), 1)
            damp = 1.0 - (1.0 - 0.6) * min(ratio, 1.0)
            return max(0.5, min(1.0, damp))
        return 1.0

    def predict(self, college_id: int, next_year: int,
                category: str = "理工", province_id: int = 1) -> Optional[dict]:
        """Delegate to RatioPredictor while maintaining original response shape."""
        predictor = get_predictor()
        attributor = get_bias_corrector()
        result = predictor.predict(college_id, next_year, category, province_id,
                                   bias_attributor=attributor)
        if not result:
            return None

        # Enrich with college name
        from backend.models.schemas import SessionLocal, College
        db = SessionLocal()
        try:
            college = db.query(College).filter(College.id == college_id).first()
            college_name = college.name if college else f"#{college_id}"
        finally:
            db.close()

        bias_total = sum(result.get("bias_corrections", {}).values())
        factors = result.get("factors", {})
        # Ensure base_prediction is inside factors for display
        if "base_prediction" not in factors and "base_prediction" in result:
            factors["base_prediction"] = result["base_prediction"]

        return {
            "college_id": college_id,
            "college_name": college_name,
            "category": category,
            "next_year": next_year,
            "predicted_min_rank": result["predicted_min_rank"],
            "confidence": result["confidence"],
            "historical_years": result.get("historical_years", []),
            "historical_avg_ranks": result.get("historical_avg_ranks", []),
            "confidence_interval": result.get("confidence_interval"),
            "bias_correction": round(bias_total),
            "factors": dict(factors),  # include base_prediction
            "backtest": result.get("backtest"),
        }

    def predict_major(self, college_id: int, next_year: int,
                      category: str = "理工",
                      college_prediction: Optional[dict] = None) -> list[dict]:
        """
        Major-level prediction using college-anchored offset + own trend blending.

        Uses the college-level prediction (with full RatioPredictor + BiasAttributor)
        as an anchor, then applies each major's historical offset ratio. For majors
        with ≥2 years of data, blends in their own trend for better accuracy.
        """
        import math
        from backend.models.schemas import SessionLocal, MajorScoreLine, Major, ToudangLine
        db = SessionLocal()
        try:
            avail_q = db.query(MajorScoreLine).filter(
                MajorScoreLine.college_id == college_id,
            )
            avail_q = match_cat(avail_q, MajorScoreLine.student_category, category)
            if not avail_q.first():
                return []

            yrs_q = db.query(MajorScoreLine.year).filter(
                MajorScoreLine.college_id == college_id,
            )
            yrs_q = match_cat(yrs_q, MajorScoreLine.student_category, category)
            years = [r[0] for r in yrs_q.distinct().order_by(MajorScoreLine.year.asc()).all()]
            mid_q = db.query(MajorScoreLine.major_id).filter(
                MajorScoreLine.college_id == college_id,
            )
            mid_q = match_cat(mid_q, MajorScoreLine.student_category, category)
            major_ids = [r[0] for r in mid_q.distinct().all()]

            # College-level historical ranks (for offset = major / college)
            college_ranks_by_year = {}
            college_td = db.query(ToudangLine).filter(
                ToudangLine.college_id == college_id,
                ToudangLine.min_rank.isnot(None),
            )
            college_td = match_cat(college_td, ToudangLine.student_category, category)
            for td in college_td.all():
                college_ranks_by_year[td.year] = td.min_rank

            # College predicted rank from caller (with bias correction included)
            college_pred_rank = None
            if college_prediction and college_prediction.get("predicted_min_rank"):
                college_pred_rank = college_prediction["predicted_min_rank"]

            predictor = get_predictor()
            major_names = {m.id: m.name for m in db.query(Major).filter(Major.id.in_(major_ids)).all()}
            all_ms_rows = db.query(MajorScoreLine).filter(
                MajorScoreLine.college_id == college_id,
                MajorScoreLine.year.in_(years),
                MajorScoreLine.min_rank.isnot(None),
            )
            all_ms_rows = match_cat(all_ms_rows, MajorScoreLine.student_category, category)
            ms_by_mid_year = {}
            for r in all_ms_rows.all():
                ms_by_mid_year[(r.major_id, r.year)] = r.min_rank
            results = []
            for mid in major_ids:
                mname = major_names.get(mid, f"#{mid}")
                year_ranks = {}
                for y in years:
                    rank = ms_by_mid_year.get((mid, y))
                    if rank:
                        year_ranks[y] = rank
                if not year_ranks:
                    continue

                sy = sorted(year_ranks.keys())
                av = [year_ranks[y] for y in sy]

                # Compute offset ratios: major_rank / college_rank
                offsets = []
                for y in sy:
                    cr = college_ranks_by_year.get(y)
                    mr = year_ranks.get(y)
                    if cr and cr > 0 and mr and mr > 0:
                        offsets.append(mr / cr)

                # Anchor from college prediction × mean offset
                anchor = None
                if college_pred_rank and offsets:
                    anchor = round(college_pred_rank * (sum(offsets) / len(offsets)))

                # Own trend from major's historical data (≥2 years)
                own_trend = None
                confidence = "low"
                if len(av) >= 2:
                    change_rates = []
                    for i in range(1, len(av)):
                        if av[i - 1] > 0:
                            change_rates.append((av[i] - av[i - 1]) / av[i - 1])
                    trend = predictor._compute_trend(change_rates, av)
                    own_trend = round(av[-1] * (1 + trend))
                    own_trend = predictor._apply_dampening(own_trend, change_rates, av)
                    if len(av) >= 3:
                        mu = sum(av) / len(av)
                        var = sum((r - mu) ** 2 for r in av) / max(len(av) - 1, 1)
                        cv = math.sqrt(var) / max(mu, 1)
                        if cv < 0.3 and len(av) >= 4:
                            confidence = "high"
                        else:
                            confidence = "mid"
                    else:
                        confidence = "mid"

                # Blend anchor + own trend; fallback to simple EMA
                if anchor and own_trend:
                    blend_weight = 0.3 + 0.2 * min(len(av), 4)
                    blend_weight = min(blend_weight, 0.8)
                    predicted_rank = round(anchor * (1 - blend_weight) + own_trend * blend_weight)
                elif anchor:
                    predicted_rank = anchor
                elif own_trend:
                    predicted_rank = own_trend
                else:
                    ema = av[0]
                    for v in av[1:]:
                        ema = 0.6 * v + 0.4 * ema
                    predicted_rank = round(ema)

                predicted_score = None
                try:
                    from backend.learning.score_rank_model import ScoreRankModel
                    model = ScoreRankModel.load(next_year, 1, norm_cat(category))
                    if model:
                        predicted_score = model.rank_to_score(predicted_rank)
                except Exception:
                    pass

                results.append({
                    "major_id": mid,
                    "major_name": mname,
                    "historical_years": sy,
                    "historical_ranks": av,
                    "predicted_min_rank": predicted_rank,
                    "predicted_min_score": predicted_score,
                    "confidence": confidence,
                    "anchor_offset_mean": round(sum(offsets) / len(offsets), 4) if offsets else None,
                })
            return results
        finally:
            db.close()

    def predict_all(self, next_year: int, province_id: int = 1,
                    category: str = "理工", page: int = 1, size: int = 20,
                    college_name: str = None, location: str = None,
                    major_name: str = None) -> dict:
        """Batch prediction — delegates to RatioPredictor via feature extraction."""
        from backend.models.schemas import SessionLocal, ToudangLine, College, Major, EnrollmentPlan
        from sqlalchemy import or_
        db = SessionLocal()
        try:
            q = db.query(ToudangLine.college_id).filter(
                ToudangLine.year < next_year,
                ToudangLine.province_id == province_id,
            )
            q = match_cat(q, ToudangLine.student_category, category)
            if college_name or location or major_name:
                cq = db.query(College.id)
                if college_name:
                    cq = cq.filter(College.name.like(f"%{college_name}%"))
                if location:
                    from backend.core.constants import PROVINCE_CITIES
                    cities = PROVINCE_CITIES.get(location, [location])
                    cq = cq.filter(or_(*[College.location.like(f"%{c}%") for c in cities]))
                if major_name:
                    mids = [r[0] for r in db.query(Major.id).filter(
                        Major.name.like(f"%{major_name}%")).all()]
                    if mids:
                        pcids = [r[0] for r in db.query(EnrollmentPlan.college_id).filter(
                            EnrollmentPlan.major_id.in_(mids)).distinct().all()]
                        cq = cq.filter(College.id.in_(pcids)) if pcids else cq.filter(False)
                    else:
                        cq = cq.filter(False)
                matching_ids = [r[0] for r in cq.all()]
                q = q.filter(ToudangLine.college_id.in_(matching_ids)) if matching_ids else q.filter(False)

            cids = [r[0] for r in q.distinct().all()]
            total = len(cids)
            page_ids = cids[(page - 1) * size: page * size]

            predictor = get_predictor()
            attributor = get_bias_corrector()
            colleges = {c.id: c.name for c in db.query(College).filter(College.id.in_(page_ids)).all()}
            results = []
            for cid in page_ids:
                pred = predictor.predict(cid, next_year, category, province_id,
                                         bias_attributor=attributor)
                if pred:
                    results.append({
                        "college_id": cid,
                        "college_name": colleges.get(cid, f"#{cid}"),
                        "category": category,
                        "next_year": next_year,
                        "predicted_min_rank": pred["predicted_min_rank"],
                        "confidence": pred["confidence"],
                        "confidence_interval": pred.get("confidence_interval"),
                        "bias_correction": round(sum(pred.get("bias_corrections", {}).values())),
                        "factors": pred.get("factors"),
                        "backtest": pred.get("backtest"),
                    })
            return {"total": total, "page": page, "size": size, "rows": results}
        finally:
            db.close()
