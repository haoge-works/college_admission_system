"""
RatioPredictor — year-over-year ratio based cutoff predictor.

Core logic:
  1. Latest year rank = 100% weight anchor
  2. Year-over-year change rates → trend direction & magnitude
  3. Multi-factor corrections: enrollment, competition, 大小年, expansion
  4. Margin-based prediction: score relative to batch control line (线差)
  5. Confidence-weighted blending of rank-space and margin-space predictions
  6. Backtest correction: predict last year → compare with actual
  7. Bias attribution: per-factor learning from past errors
"""

import math
import json
import os
from collections import defaultdict
from typing import Optional
from cachetools import TTLCache

from backend.core.helpers import compute_stats

class RatioPredictor:
    MAX_ADJ = 0.3
    MAX_COMBINED = 0.5
    TREND_STRENGTH = 0.7
    _batch_buffer = []
    _batch_mode = False
    _predict_cache = TTLCache(maxsize=2048, ttl=300)

    def predict(self, college_id: int, target_year: int,
                category: str = "理工", province_id: int = 1,
                features: Optional[dict] = None,
                bias_attributor=None) -> Optional[dict]:
        """
        Predict cutoff rank for a single college.

        Returns dict with:
          predicted_min_rank, confidence, factors, backtest, bias_corrections
        """
        from backend.models.schemas import SessionLocal
        from backend.learning.predictor.features import FeatureExtractor

        cache_key = (college_id, target_year, category)
        cached = RatioPredictor._predict_cache.get(cache_key)
        if cached is not None:
            return cached

        if features is None:
            own_db = True
            db = SessionLocal()
            try:
                fx = FeatureExtractor(db)
                features = fx.extract_all([college_id], target_year, category, province_id)
            finally:
                db.close()
        else:
            own_db = False

        ranks_by_year = features.get("ranks_by_year", {}).get(college_id, {})
        if not ranks_by_year:
            return None

        years = sorted(ranks_by_year.keys())
        ranks = [ranks_by_year[y] for y in years]
        latest_year = years[-1]
        latest_rank = ranks[-1]

        # ── 1. Year-over-year change rates ──
        change_rates = []
        for i in range(1, len(ranks)):
            if ranks[i - 1] > 0:
                change_rates.append((ranks[i] - ranks[i - 1]) / ranks[i - 1])
            else:
                change_rates.append(0)

        # ── 2. Trend factor ──
        trend_factor = self._compute_trend(change_rates, ranks)

        # ── 3. Base prediction (anchor on latest year) ──
        base_prediction = round(latest_rank * (1 + trend_factor))

        # ── 4. Factor adjustments ──
        factors = {}
        plans = features.get("plans_by_key", {})
        batch_ids = features.get("batch_ids", {})
        qualified = features.get("qualified_by_batch", {})

        # Enrollment adjustment
        cur_plan = plans.get((college_id, latest_year), 0)
        nxt_plan = plans.get((college_id, target_year), 0)
        enroll_adj = 0.0
        if nxt_plan and cur_plan and cur_plan > 0:
            delta = cur_plan - nxt_plan
            enroll_adj = max(-self.MAX_ADJ, min(self.MAX_ADJ, delta / cur_plan))
        factors["enrollment"] = enroll_adj

        # Competition adjustment (batch-specific)
        batch_id = batch_ids.get(college_id)
        bq = qualified.get(batch_id, {}) if batch_id else {}
        cur_qual = bq.get(latest_year)
        nxt_qual = bq.get(target_year)
        comp_adj = 0.0
        if cur_qual and nxt_qual and cur_qual > 0:
            delta = nxt_qual - cur_qual
            comp_adj = max(-self.MAX_ADJ, min(self.MAX_ADJ, delta / cur_qual))
        factors["competition"] = comp_adj

        # 大小年 cycle adjustment
        cycle_adj = self._cycle_adjustment(change_rates)
        factors["cycle"] = cycle_adj

        # Expansion/contraction signal from plan trend
        expand_adj = self._expansion_adjustment(plans, college_id, years)
        factors["expansion"] = expand_adj

        # ── 5. Combined adjustment ──
        combined = sum(factors.values())
        combined = max(-self.MAX_COMBINED, min(self.MAX_COMBINED, combined))
        predicted = round(base_prediction * (1 + combined))

        # ── 6. 大小年 dampening ──
        predicted = self._apply_dampening(predicted, change_rates, ranks)

        # ── 7. Margin-based prediction (线差: score - 批次控制线) ──
        margin_pred = self._compute_margin_prediction(
            ranks_by_year, years, ranks,
            college_id, target_year, category, province_id,
            features,
        )
        margin_adjustment = 0.0
        margin_weight = 0.0
        margin_cv = 1.0
        if margin_pred and margin_pred.get("margin_based_rank"):
            margin_rank = margin_pred["margin_based_rank"]
            margin_weight = margin_pred["weight"]
            margin_cv = margin_pred.get("margin_cv", 1.0)
            if margin_weight > 0:
                blended = round(predicted * (1 - margin_weight) + margin_rank * margin_weight)
                margin_adjustment = (blended - predicted) / max(predicted, 1)
                margin_adjustment = max(-self.MAX_ADJ, min(self.MAX_ADJ, margin_adjustment))
                predicted = blended
        factors["margin"] = margin_adjustment

        # ── 8. Backtest correction ──
        backtest = self._backtest(years[:-1] if len(years) >= 2 else None,
                                  ranks[:-1] if len(ranks) >= 2 else None,
                                  latest_year, latest_rank,
                                  features, college_id, category, province_id)
        backtest_correction = backtest.get("correction", 0) if backtest else 0
        predicted = round(predicted + backtest_correction * 0.5)  # dampen backtest

        # ── Bias correction (from learning engine) ──
        bias_corrections = {}
        if bias_attributor:
            bias_corrections = bias_attributor.get_corrections(college_id, category)
            total_bias = sum(bias_corrections.values())
        else:
            total_bias = 0
        predicted = round(predicted + total_bias * 0.3)  # conservative bias application

        # ── Confidence ──
        confidence = self._estimate_confidence(years, ranks, change_rates, backtest)

        # ── Confidence interval (prediction interval, centered on predicted) ──
        ci = None
        if backtest and len(backtest.get("rolling_errors", [])) >= 2:
            errors_list = [e["error"] for e in backtest["rolling_errors"]]
            n = len(errors_list)
            res_std = compute_stats(errors_list)["std"]
            t_val = 1.96 + (2.0 - 1.96) * max(0.0, 1.0 - (n - 2) / 28.0)
            margin = t_val * res_std * math.sqrt(1 + 1.0 / n)
            ci = {"lower": round(predicted - margin), "upper": round(predicted + margin)}
        elif len(ranks) >= 2:
            residuals = [r - predicted for r in ranks]
            n = len(residuals)
            res_std = compute_stats(residuals)["std"]
            margin = 1.96 * res_std * math.sqrt(1 + 1.0 / n)
            ci = {"lower": round(predicted - margin), "upper": round(predicted + margin)}

        margin_info = None
        if margin_pred:
            margin_info = {
                "weight": round(margin_weight, 3),
                "cv": round(margin_cv, 3),
            }
        result = {
            "predicted_min_rank": predicted,
            "confidence": confidence,
            "confidence_interval": ci,
            "factors": {
                "base_prediction": base_prediction,
                "trend_factor": round(trend_factor, 4),
                "enrollment_adjustment": round(enroll_adj, 4),
                "competition_adjustment": round(comp_adj, 4),
                "cycle_adjustment": round(cycle_adj, 4),
                "expansion_adjustment": round(expand_adj, 4),
                "margin_adjustment": round(margin_adjustment, 4),
                "combined_adjustment": round(combined, 4),
                "backtest_correction": round(backtest_correction, 2),
            },
            "margin_info": margin_info,
            "bias_corrections": {k: round(v) for k, v in bias_corrections.items()},
            "backtest": backtest,
            "historical_years": years,
            "historical_avg_ranks": ranks,
        }

        # ── 11. Log prediction to PredictionLog ──
        self._log_prediction(college_id, target_year, category, predicted,
                             confidence, factors, total_bias * 0.3,
                             bias_attributor, province_id)

        RatioPredictor._predict_cache[cache_key] = result
        return result

    def _compute_trend(self, change_rates: list[float],
                       ranks: list[int]) -> float:
        """
        Compute trend factor from year-over-year change rates.

        - 2+ consecutive same-direction changes → established trend
        - Alternating changes → dampened toward 0
        - Single data point → 0 (no trend)
        """
        if not change_rates:
            return 0.0

        if len(change_rates) == 1:
            return change_rates[0] * self.TREND_STRENGTH

        # Weighted average of change rates (recent = 2x weight)
        weights = [i + 1 for i in range(len(change_rates))]
        weighted = sum(c * w for c, w in zip(change_rates, weights)) / sum(weights)

        # Check for alternation (大小年)
        if len(change_rates) >= 2 and change_rates[-2] * change_rates[-1] < 0:
            # Blend: 50% full-period weighted average + 50% dampened last change
            dampened_latest = change_rates[-1] * 0.3
            return 0.5 * weighted * self.TREND_STRENGTH + 0.5 * dampened_latest

        # Established trend: 3+ consecutive same direction → amplify
        if len(change_rates) >= 3:
            non_zero = [c for c in change_rates if c != 0]
            if non_zero and (all(c > 0 for c in non_zero) or all(c < 0 for c in non_zero)):
                return sum(change_rates) / len(change_rates) * 1.2

        return weighted * self.TREND_STRENGTH

    # ── Margin prediction ──

    def _compute_margin_prediction(self, ranks_by_year: dict, years: list,
                                    ranks: list, college_id: int,
                                    target_year: int, category: str,
                                    province_id: int,
                                    features: dict) -> Optional[dict]:
        """
        Predict cutoff rank using 线差 (score - batch control line).

        Converts historical ranks to scores, computes margin over control line,
        predicts next margin, and converts back to rank.

        Returns:
            dict with margin_based_rank, weight, margin_by_year, or None if infeasible.
        """
        per_year_batch = features.get("per_year_batch", {}).get(college_id, {})
        control_lookup = features.get("control_score_lookup", {})

        # Need ScoreRankModel for score↔rank conversion
        try:
            from backend.learning.score_rank_model import ScoreRankModel
        except Exception:
            return None

        # Pre-load ScoreRankModel for each unique year to avoid repeated DB loads
        model_cache = {}
        for y in years:
            if y not in model_cache:
                try:
                    model_cache[y] = ScoreRankModel.load(y, province_id, category)
                except Exception:
                    model_cache[y] = None

        # Build margin history
        margins = {}  # year -> margin (score - control_score)
        for y in years:
            batch_id = per_year_batch.get(y)
            if batch_id is None:
                continue
            ctrl_map = control_lookup.get(batch_id, {})
            control_score = ctrl_map.get(y)
            if control_score is None:
                continue
            rank_val = ranks_by_year.get(y)
            if rank_val is None:
                continue
            model = model_cache.get(y)
            if model is None:
                continue
            try:
                score = model.rank_to_score(rank_val)
                if score is None:
                    continue
                margins[y] = score - control_score
            except Exception:
                continue

        if len(margins) < 2:
            return None

        margin_years = sorted(margins.keys())
        margin_values = [margins[y] for y in margin_years]

        # Predict next margin using same trend logic
        margin_change_rates = []
        for i in range(1, len(margin_values)):
            prev = abs(margin_values[i - 1]) if margin_values[i - 1] != 0 else 0.001
            margin_change_rates.append((margin_values[i] - margin_values[i - 1]) / prev)

        trend = self._compute_trend(margin_change_rates, margin_values)
        latest_margin = margin_values[-1]
        predicted_margin = latest_margin * (1 + trend)

        # Get target control score (latest known or estimate)
        target_control_score = None
        latest_batch = per_year_batch.get(margin_years[-1])
        if latest_batch:
            target_control = control_lookup.get(latest_batch, {}).get(target_year)
            if target_control:
                target_control_score = target_control
            else:
                # Use latest known control score for this batch
                batch_ctrl = control_lookup.get(latest_batch, {})
                if batch_ctrl:
                    target_control_score = list(batch_ctrl.values())[-1]

        if target_control_score is None:
            return None

        # Convert predicted margin + control to rank
        margin_based_score = target_control_score + predicted_margin
        try:
            target_model = ScoreRankModel.load(target_year, province_id, category)
            margin_based_rank = target_model.score_to_rank(margin_based_score)
        except Exception:
            try:
                # Fallback: use latest available model
                latest_yr = list(ranks_by_year.keys())[-1]
                alt_model = ScoreRankModel.load(latest_yr, province_id, category)
                margin_based_rank = alt_model.score_to_rank(margin_based_score)
            except Exception:
                return None

        if margin_based_rank is None or margin_based_rank <= 0:
            return None

        # Compute blend weight from margin signal strength
        n = len(margin_values)
        cv = 1.0
        if n == 1:
            weight = 0.10
        elif n == 2:
            denom = abs(margin_values[0]) or abs(margin_values[1]) or 1
            diff_ratio = abs(margin_values[0] - margin_values[1]) / denom
            weight = max(0.05, min(0.30, 0.30 - diff_ratio * 0.25))
            cv = diff_ratio
        else:
            s = compute_stats(margin_values)
            mu = s["mean"]
            abs_mu = abs(mu) if abs(mu) > 0 else 0.001
            std = s["std"]
            cv = std / abs_mu
            weight = max(0.0, min(0.50, 1.0 - cv / 0.5))

        return {
            "margin_based_rank": margin_based_rank,
            "weight": weight,
            "margin_by_year": margins,
            "predicted_margin": round(predicted_margin, 1),
            "margin_cv": round(cv, 3),
        }

    # ── Adjustments ──

    def _cycle_adjustment(self, change_rates: list[float]) -> float:
        """大小年 pattern → pull prediction back toward mean."""
        if len(change_rates) < 2:
            return 0.0
        # Last two changes opposite signs → alternation
        if change_rates[-2] * change_rates[-1] < 0:
            # Magnitude ratio
            ratio = abs(change_rates[-1]) / max(abs(change_rates[-2]), 0.001)
            return -change_rates[-1] * min(ratio, 1.0) * 0.5  # pull back 50%
        return 0.0

    def _expansion_adjustment(self, plans, college_id, years):
        """Plan trend across available years → expansion/contraction signal."""
        plan_values = [plans.get((college_id, y), 0) for y in years]
        plan_values = [p for p in plan_values if p > 0]
        if len(plan_values) < 2:
            return 0.0
        # Linear trend
        first, last = plan_values[0], plan_values[-1]
        if first > 0:
            return -((last - first) / first) * 0.15  # negative = expansion lowers rank
        return 0.0

    def _apply_dampening(self, predicted: int, change_rates: list[float],
                         ranks: list[int]) -> int:
        """Dampen prediction toward historical mean if 大小年 detected."""
        if len(change_rates) < 2 or len(ranks) < 2:
            return predicted
        if change_rates[-2] * change_rates[-1] < 0:
            ratio = abs(change_rates[-1]) / max(abs(change_rates[-2]), 0.001)
            damp = 1.0 - 0.4 * min(ratio, 1.0)
            damp = max(0.5, min(1.0, damp))
            if damp < 1.0:
                mean_rank = sum(ranks) / len(ranks)
                return round(predicted * damp + mean_rank * (1 - damp))
        return predicted

    # ── Backtest ──

    def _backtest(self, hist_years, hist_ranks, actual_year, actual_rank,
                  features, college_id, category,
                  province_id: int = 1) -> Optional[dict]:
        """
        Rolling backtest with recency-weighted correction.

        For each year after the first 2, predict it using only older data,
        then compare with actual. More recent backtest errors get higher weight.
        Final correction is dampened if errors are inconsistent.
        Uses same factors as predict(): enrollment, competition, cycle, expansion, dampening.
        """
        if not hist_years or len(hist_years) < 1:
            return None

        all_years = list(hist_years) + [actual_year]
        all_ranks = list(hist_ranks) + [actual_rank]
        plans = features.get("plans_by_key", {})
        qualified = features.get("qualified_by_batch", {})
        batch_ids = features.get("batch_ids", {})
        per_year_batch = features.get("per_year_batch", {}).get(college_id, {})

        # Build ranks_by_year subset for margin prediction in backtest
        orig_ranks_by_year = features.get("ranks_by_year", {}).get(college_id, {})

        # Rolling backtest: test each year after the first 2
        errors = []
        for test_idx in range(2, len(all_years)):
            train_years = all_years[:test_idx]
            train_ranks = all_ranks[:test_idx]
            test_year = all_years[test_idx]
            test_actual = all_ranks[test_idx]

            latest_train_rank = train_ranks[-1]

            change_rates = []
            for i in range(1, len(train_ranks)):
                if train_ranks[i - 1] > 0:
                    change_rates.append((train_ranks[i] - train_ranks[i - 1]) / train_ranks[i - 1])

            trend = self._compute_trend(change_rates, train_ranks)
            base_pred = round(latest_train_rank * (1 + trend))

            # Enrollment adjustment
            cur_plan = plans.get((college_id, train_years[-1]), 0)
            nxt_plan = plans.get((college_id, test_year), 0)
            enroll_adj = 0.0
            if nxt_plan and cur_plan and cur_plan > 0:
                delta = cur_plan - nxt_plan
                enroll_adj = max(-self.MAX_ADJ, min(self.MAX_ADJ, delta / cur_plan))

            # Competition adjustment (use per-year batch for the test year)
            btch = per_year_batch.get(test_year) or batch_ids.get(college_id)
            bq = qualified.get(btch, {}) if btch else {}
            cur_qual = bq.get(train_years[-1])
            nxt_qual = bq.get(test_year)
            comp_adj = 0.0
            if cur_qual and nxt_qual and cur_qual > 0:
                delta = nxt_qual - cur_qual
                comp_adj = max(-self.MAX_ADJ, min(self.MAX_ADJ, delta / cur_qual))

            cycle_adj = self._cycle_adjustment(change_rates)

            # Expansion adjustment
            expand_adj = self._expansion_adjustment(plans, college_id, train_years)

            combined = sum([enroll_adj, comp_adj, cycle_adj, expand_adj])
            combined = max(-self.MAX_COMBINED, min(self.MAX_COMBINED, combined))
            backtest_pred = round(base_pred * (1 + combined))

            # Dampening toward mean if 大小年 detected
            backtest_pred = self._apply_dampening(backtest_pred, change_rates, train_ranks)

            # ── Margin blend in backtest (only use data up to train years) ──
            train_ranks_by_year = {y: orig_ranks_by_year.get(y) for y in train_years
                                    if orig_ranks_by_year.get(y) is not None}
            if len(train_ranks_by_year) >= 2:
                margin_pred = self._compute_margin_prediction(
                    train_ranks_by_year, train_years, train_ranks,
                    college_id, test_year, category, province_id,
                    features,
                )
                if margin_pred and margin_pred.get("margin_based_rank"):
                    margin_rank = margin_pred["margin_based_rank"]
                    margin_weight = margin_pred["weight"]
                    if margin_weight > 0:
                        backtest_pred = round(
                            backtest_pred * (1 - margin_weight) + margin_rank * margin_weight
                        )

            if test_actual and test_actual > 0 and backtest_pred > 0:
                error = test_actual - backtest_pred
                errors.append({
                    "year": test_year,
                    "predicted": backtest_pred,
                    "actual": test_actual,
                    "error": error,
                    "error_pct": error / test_actual,
                })

        if not errors:
            return None

        # Recency weighting: 1/(current_year - test_year)^2
        current_year = all_years[-1]
        total_weight = 0.0
        weighted_error = 0.0
        for e in errors:
            distance = max(current_year - e["year"], 1)
            weight = 1.0 / (distance * distance)
            weighted_error += e["error"] * weight
            total_weight += weight
            e["weight"] = round(weight, 4)

        correction = weighted_error / total_weight if total_weight > 0 else errors[-1]["error"]

        # Error consistency dampening
        raw_errors = [e["error"] for e in errors]
        s = compute_stats(raw_errors)
        mu = s["mean"]
        std_err = s["std"]
        cv = std_err / max(abs(mu), 1) if abs(mu) > 0 else 1.0
        dampening = max(0.3, min(1.0, 1.0 - cv * 0.5))
        correction *= dampening

        return {
            "predicted": errors[-1]["predicted"],
            "actual": errors[-1]["actual"],
            "error": errors[-1]["error"],
            "error_pct": round(errors[-1]["error_pct"], 4),
            "correction": round(correction, 2),
            "rolling_errors": errors,
            "error_std": round(std_err, 2),
            "dampening": round(dampening, 2),
        }

    # ── Confidence ──

    def _estimate_confidence(self, years, ranks, change_rates, backtest):
        """Estimate confidence based on data quality and stability."""
        if len(years) < 2:
            return "none"
        if len(years) >= 4:
            base = "high"
        elif len(years) >= 3:
            base = "mid"
        else:
            base = "low"

        # Penalize high volatility
        if len(ranks) >= 3:
            s = compute_stats(ranks)
            cv = s["std"] / max(s["mean"], 1)
            if cv > 0.5:
                base = "low"
            elif cv > 0.3:
                base = "mid"

        # Penalize large backtest error
        if backtest and abs(backtest.get("error_pct", 0)) > 0.3:
            base = "low"

        return base

    # ── Prediction logging ──

    def _log_prediction(self, college_id, target_year, category,
                        predicted_rank, confidence, factors, bias_correction,
                        bias_attributor, province_id=1):
        """Create a PredictionLog entry after each prediction."""
        try:
            from backend.models.schemas import PredictionLog
            from datetime import datetime, timezone

            predicted_score = None
            try:
                from backend.learning.score_rank_model import ScoreRankModel
                model = ScoreRankModel.load(target_year, province_id, category)
                if model:
                    predicted_score = model.rank_to_score(predicted_rank)
            except Exception:
                pass

            log = PredictionLog(
                college_id=college_id,
                target_year=target_year,
                category=category,
                predicted_rank=predicted_rank,
                predicted_score=predicted_score,
                bias_correction=round(bias_correction, 2) if bias_correction else None,
                factors=factors,
                confidence=confidence,
                created_at=datetime.now(timezone.utc),
            )

            if RatioPredictor._batch_mode:
                RatioPredictor._batch_buffer.append(log)
            else:
                from backend.models.schemas import SessionLocal
                db = SessionLocal()
                try:
                    db.add(log)
                    db.commit()
                finally:
                    db.close()
        except Exception:
            import logging
            logging.getLogger("predictor").exception("Failed to log prediction")

    @classmethod
    def clear_cache(cls):
        cls._predict_cache.clear()

    def _flush_logs(self, db_session):
        """Flush buffered prediction logs using the given session."""
        if not RatioPredictor._batch_buffer:
            return
        try:
            for log in RatioPredictor._batch_buffer:
                db_session.add(log)
            db_session.commit()
        except Exception:
            import logging
            logging.getLogger("predictor").exception("Failed to flush prediction logs")
        finally:
            RatioPredictor._batch_buffer.clear()

    # ── Batch prediction ──

    def predict_all(self, colleges: list[dict], target_year: int,
                    category: str = "理工", province_id: int = 1,
                    bias_attributor=None) -> dict:
        """
        Batch predict for multiple colleges using a single DB session.

        Args:
            colleges: [{id, name, ...}] list

        Returns: {college_id: prediction_dict}
        """
        from backend.models.schemas import SessionLocal
        from backend.learning.predictor.features import FeatureExtractor

        college_ids = [c["id"] for c in colleges]
        if not college_ids:
            return {}

        db = SessionLocal()
        try:
            fx = FeatureExtractor(db)
            features = fx.extract_all(college_ids, target_year, category, province_id)
        finally:
            db.close()

        results = {}
        db2 = SessionLocal()
        try:
            RatioPredictor._batch_mode = True
            try:
                for c in colleges:
                    cid = c["id"]
                    pred = self.predict(cid, target_year, category, province_id,
                                        features=features, bias_attributor=bias_attributor)
                    if pred:
                        results[cid] = pred
                self._flush_logs(db2)
            finally:
                RatioPredictor._batch_mode = False
                RatioPredictor._batch_buffer.clear()
        finally:
            db2.close()
        return results
