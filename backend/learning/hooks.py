"""Post-import/update hooks, fire-and-forget. Failures never block the main flow."""

import logging

_logger = logging.getLogger("hooks")
_registry = []

def register(fn):
    _registry.append(fn)
    return fn

def trigger(event: str, **data):
    for fn in _registry:
        try:
            fn(event, **data)
        except Exception:
            _logger.exception("Hook %s failed", fn.__name__)

# ── built-in hooks ──────────────────────────────────────────

@register
def _recompute_enrollment_plans(event, **data):
    if event not in ("imported", "updated", "deleted"):
        return
    tables = data.get("affected_tables", [])
    year = data.get("year")
    if not any(t in tables for t in ("toudang_lines", "supplementary_recruitments")):
        return
    if not year:
        return
    from backend.models.schemas import EnrollmentPlan, ToudangLine, SupplementaryRecruitment
    from backend.models.schemas import SessionLocal, College, Batch
    from sqlalchemy import func
    db = SessionLocal()
    try:
        existing = db.query(EnrollmentPlan.year, EnrollmentPlan.college_id,
                            EnrollmentPlan.batch_id, EnrollmentPlan.student_category).filter(
            EnrollmentPlan.year == year,
            EnrollmentPlan.source_type == "computed",
        ).all()
        old_keys = {(r.year, r.college_id, r.batch_id, r.student_category) for r in existing}
        db.query(EnrollmentPlan).filter(
            EnrollmentPlan.year == year,
            EnrollmentPlan.source_type == "computed",
        ).delete(synchronize_session=False)
        from sqlalchemy import text
        insert_sql = text("""
            INSERT INTO enrollment_plans
                (year, college_id, major_id, batch_id, student_category,
                 planned_count, tuition_fee, study_duration, source_url, source_type,
                 province_id, created_at, updated_at)
            SELECT
                t.year, t.college_id, 0, t.batch_id, t.student_category,
                SUM(t.enrollment_count) + COALESCE(s.vacancy_sum, 0),
                NULL, NULL,
                :source_url, :source_type,
                1, datetime('now'), datetime('now')
            FROM toudang_lines t
            LEFT JOIN (
                SELECT year, college_id, batch_id, student_category,
                       SUM(vacancy_count) AS vacancy_sum
                FROM supplementary_recruitments
                WHERE year = :year2
                GROUP BY year, college_id, batch_id, student_category
            ) s ON s.year = t.year AND s.college_id = t.college_id
                 AND s.batch_id = t.batch_id AND s.student_category = t.student_category
            WHERE t.year = :year3
            GROUP BY t.year, t.college_id, t.batch_id, t.student_category
        """)
        db.execute(insert_sql, {
            "source_url": f"学习_自动汇总_{year}",
            "source_type": "computed",
            "year2": year,
            "year3": year,
        })
        # Add dummy major_id=0 rows (college-level aggregate)
        from backend.models.schemas import Major
        agg_major = db.query(Major).filter(Major.code == "AGGREGATE").first()
        if agg_major:
            db.query(EnrollmentPlan).filter(
                EnrollmentPlan.year == year,
                EnrollmentPlan.source_type == "computed",
                EnrollmentPlan.major_id == 0,
            ).update({"major_id": agg_major.id}, synchronize_session=False)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

@register
def _invalidate_prediction_cache(event, **data):
    if event not in ("imported", "updated", "deleted"):
        return
    tables = data.get("affected_tables", [])
    if any(t in tables for t in ("toudang_lines", "supplementary_recruitments")):
        from backend.learning.predictor.core import RatioPredictor
        RatioPredictor.clear_cache()

@register
def _invalidate_score_rank_model(event, **data):
    if event not in ("imported", "updated", "deleted"):
        return
    tables = data.get("affected_tables", [])
    if "score_rank_segments" not in tables:
        return
    from backend.learning.score_rank_model import ScoreRankModel
    ScoreRankModel._cache.clear()

@register
def _check_anomalies(event, **data):
    if event != "imported":
        return
    tables = data.get("affected_tables", [])
    table = data.get("table", "")
    year = data.get("year")
    province_id = data.get("province_id", 1)
    if not year:
        return
    if table not in ("toudang_lines", "supplementary_recruitments"):
        return
    from backend.learning.anomaly_detector import AnomalyDetector
    detector = AnomalyDetector()
    detector.check_after_import(table=table, year=year, province_id=province_id)


@register
def _run_adaptive_feedback(event, **data):
    """当真实数据导入后，回填 PredictionLog 并更新偏差修正器"""
    if event != "imported":
        return
    table = data.get("table", "")
    year = data.get("year")
    if not year or table != "toudang_lines":
        return
    from datetime import datetime, timezone
    import logging
    from backend.models.schemas import SessionLocal, ToudangLine, PredictionLog
    from backend.learning.cutoff_predictor import get_bias_corrector
    from backend.learning.score_rank_model import ScoreRankModel
    db = SessionLocal()
    try:
        bc = get_bias_corrector()

        # 1) 回填已有 PredictionLog 的 actual_rank
        logs = db.query(PredictionLog).filter(
            PredictionLog.target_year == year,
            PredictionLog.actual_rank.is_(None),
        ).all()
        if logs:
            log_keys = list({(log.college_id, log.category) for log in logs})
            actual_rows = db.query(ToudangLine).filter(
                ToudangLine.year == year,
                ToudangLine.min_rank.isnot(None),
                ToudangLine.college_id.in_([k[0] for k in log_keys]),
            ).all()
            actual_map = {}
            for row in actual_rows:
                if row.student_category in {k[1] for k in log_keys}:
                    actual_map[(row.college_id, row.student_category)] = row
            for log in logs:
                actual = actual_map.get((log.college_id, log.category))
                if actual and actual.min_rank:
                    if log.feedback_at is not None:
                        continue
                    log.actual_rank = actual.min_rank
                    log.actual_score = actual.min_score
                    log.err_rank = abs(log.predicted_rank - actual.min_rank)
                    if actual.min_score and log.predicted_score:
                        log.err_score_rate = round(
                            abs(log.predicted_score - actual.min_score) / actual.min_score * 100, 2)
                    log.feedback_at = datetime.now(timezone.utc)
                    bc.update(
                        log.college_id, log.category,
                        log.predicted_rank, actual.min_rank,
                        factors=log.factors or {"bias": 0})

        bc.save_state_to_db(db)

        # 2) 为没有 PredictionLog 的新数据创建自动日志（兜底预测：用最近一年数据做简单 EMA）
        tod_years = [r[0] for r in db.query(ToudangLine.year).filter(
            ToudangLine.year < year,
            ToudangLine.province_id == 1,
        ).distinct().order_by(ToudangLine.year.asc()).all()]
        prev_year = tod_years[-1] if len(tod_years) >= 1 else year - 1

        existing_keys = {(r.college_id, r.category) for r in db.query(PredictionLog).filter(
            PredictionLog.target_year == year,
        ).with_entities(PredictionLog.college_id, PredictionLog.category).distinct().all()}

        new_data = db.query(ToudangLine).filter(
            ToudangLine.year == year,
            ToudangLine.province_id == 1,
            ToudangLine.min_rank.isnot(None),
        ).all()

        created = 0
        new_items = [td for td in new_data if (td.college_id, td.student_category or "理工") not in existing_keys]
        if new_items:
            prior_rows = db.query(ToudangLine).filter(
                ToudangLine.year == prev_year,
                ToudangLine.min_rank.isnot(None),
                ToudangLine.college_id.in_([td.college_id for td in new_items]),
            ).all()
            prior_map = {}
            for row in prior_rows:
                prior_map[(row.college_id, row.student_category)] = row
        for td in new_items:
            prior = prior_map.get((td.college_id, td.student_category))
            predicted_rank = prior.min_rank if prior and prior.min_rank else td.min_rank
            predicted_score = None
            try:
                m = ScoreRankModel.load(year, 1, td.student_category or "理工")
                if m:
                    predicted_score = m.rank_to_score(predicted_rank)
            except Exception:
                pass

            log = PredictionLog(
                college_id=td.college_id,
                target_year=year,
                category=td.student_category or "理工",
                predicted_rank=predicted_rank,
                predicted_score=predicted_score,
                actual_rank=td.min_rank,
                actual_score=td.min_score,
                err_rank=abs(predicted_rank - td.min_rank),
                bias_correction=0,
                factors={"base_prediction": predicted_rank},
                confidence="low",
                feedback_at=datetime.now(timezone.utc),
                created_at=datetime.now(timezone.utc),
            )
            db.add(log)
            created += 1

        db.commit()
        if created:
            logging.getLogger("hooks").info(
                "Auto-created %d prediction_log rows for %d", created, year)
    except Exception:
        db.rollback()
    finally:
        db.close()


@register
def _auto_fill_ranks(event, **data):
    """导入/更新投档线数据后，自动为有分数无位次的记录计算位次。"""
    if event not in ("imported", "updated"):
        return
    table = data.get("table", "")
    if table not in ("toudang_lines", "major_score_lines"):
        return
    year = data.get("year")
    province_id = data.get("province_id", 1)
    from backend.models.schemas import SessionLocal, ToudangLine, MajorScoreLine
    from backend.learning.score_rank_model import ScoreRankModel
    db = SessionLocal()
    try:
        model = ToudangLine if table == "toudang_lines" else MajorScoreLine
        rows = db.query(model).filter(
            model.province_id == province_id,
            model.min_score.isnot(None),
            model.min_rank.is_(None),
        )
        if year:
            rows = rows.filter(model.year == year)
        rows = rows.all()
        updated = 0
        for row in rows:
            cat = row.student_category or "理工"
            try:
                m = ScoreRankModel.load(row.year, province_id, cat)
                rank = m.score_to_rank(row.min_score)
                if rank and rank > 0:
                    row.min_rank = int(rank)
                    updated += 1
            except Exception:
                continue
        if updated:
            db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()