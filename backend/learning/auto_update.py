"""
Auto-update functions: derive batch qualified counts, backfill missing ranks & scores,
trigger prediction feedback — run on server startup.
"""

from datetime import datetime, timezone


def derive_qualified_counts(province_id: int = 1):
    from backend.models.schemas import SessionLocal, BatchQualifiedCount
    from backend.learning.score_rank_model import ScoreRankModel
    db = SessionLocal()
    try:
        rows = db.query(BatchQualifiedCount).filter(
            BatchQualifiedCount.province_id == province_id,
        ).all()
        updated = 0
        for row in rows:
            if not row.control_score:
                continue
            model = ScoreRankModel.load(row.year, province_id, row.category)
            rank = model.score_to_rank(row.control_score)
            if rank and rank != row.qualified_count:
                row.qualified_count = rank
                updated += 1
        db.commit()
        return {"status": "ok", "updated": updated, "total": len(rows)}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ensure_special_type_batch(province_id: int = 1):
    from backend.models.schemas import SessionLocal, Batch
    db = SessionLocal()
    try:
        existing = db.query(Batch).filter(Batch.code == "special_type").first()
        if existing:
            return {"status": "ok", "batch_id": existing.id}
        new_batch = Batch(name="特殊类型招生控制线", code="special_type", level=6)
        db.add(new_batch)
        db.commit()
        db.refresh(new_batch)
        return {"status": "created", "batch_id": new_batch.id}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def backfill_missing_ranks(province_id: int = 1):
    """为有分数无位次的投档线记录自动计算位次。"""
    from backend.models.schemas import SessionLocal, ToudangLine
    from backend.learning.score_rank_model import ScoreRankModel
    db = SessionLocal()
    try:
        rows = db.query(ToudangLine).filter(
            ToudangLine.province_id == province_id,
            ToudangLine.min_score.isnot(None),
            ToudangLine.min_rank.is_(None),
        ).all()
        updated = 0
        for row in rows:
            cat = row.student_category or "理工"
            try:
                model = ScoreRankModel.load(row.year, province_id, cat)
                rank = model.score_to_rank(row.min_score)
                if rank and rank > 0:
                    row.min_rank = int(rank)
                    updated += 1
            except Exception:
                continue
        db.commit()
        return {"status": "ok", "updated": updated, "total": len(rows)}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def backfill_avg_scores(province_id: int = 1):
    """当仅有 min_score 和 max_score 时自动计算 avg_score。"""
    from backend.models.schemas import SessionLocal, ToudangLine, MajorScoreLine
    db = SessionLocal()
    try:
        updated = 0
        for model in [ToudangLine, MajorScoreLine]:
            rows = db.query(model).filter(
                model.min_score.isnot(None),
                model.max_score.isnot(None),
                model.avg_score.is_(None),
            ).all()
            for row in rows:
                row.avg_score = round((row.min_score + row.max_score) / 2, 2)
                updated += 1
        db.commit()
        return {"status": "ok", "updated": updated}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def backfill_prediction_feedback(province_id: int = 1):
    """回填 PredictionLog 中缺失的 actual_rank 并触发偏差学习。"""
    from backend.models.schemas import SessionLocal, PredictionLog, ToudangLine
    from backend.learning.cutoff_predictor import get_bias_corrector
    db = SessionLocal()
    try:
        rows = db.query(PredictionLog).filter(
            PredictionLog.actual_rank.is_(None),
        ).all()
        bc = get_bias_corrector()
        updated = 0
        if rows:
            row_keys = list({(log.college_id, log.target_year, log.category) for log in rows})
            actual_rows = db.query(ToudangLine).filter(
                ToudangLine.min_rank.isnot(None),
                ToudangLine.college_id.in_([k[0] for k in row_keys]),
            ).all()
            actual_map = {}
            for row in actual_rows:
                actual_map[(row.college_id, row.year, row.student_category)] = row
        for log in rows:
            actual = actual_map.get((log.college_id, log.target_year, log.category))
            if actual and actual.min_rank:
                log.actual_rank = actual.min_rank
                log.actual_score = actual.min_score
                log.err_rank = abs(log.predicted_rank - actual.min_rank)
                log.feedback_at = datetime.now(timezone.utc)
                bc.update(log.college_id, log.category, log.predicted_rank, actual.min_rank, factors={"bias": 0})
                updated += 1
        bc.save_state_to_db(db)
        db.commit()
        return {"status": "ok", "feedback_filled": updated}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def seed_app_config():
    """Insert missing default config rows (preserves existing)."""
    import json
    from backend.models.schemas import SessionLocal, AppConfig
    db = SessionLocal()
    try:
        existing_keys = {r.config_key for r in db.query(AppConfig).all()}
        defaults = [
            ("remote_locations", "偏远地区",
             ["哈尔滨","西安","重庆","成都","昆明","兰州","乌鲁木齐","呼和浩特","银川","西宁","拉萨","贵阳","南宁","海口","大理","曲靖","玉溪","楚雄","蒙自","徐州","无锡"],
             "捡漏分析中标记为「偏远211」的城市"),
            ("cold_hot_majors", "冷热门专业",
             ["材料成型及控制工程","建筑环境与能源应用工程","水利水电工程","食品科学与工程",
              "生物工程","统计学","护理学","电子科学与技术","自动化","机械设计制造及其自动化",
              "物联网工程","材料科学与工程","能源与动力工程","测控技术与仪器","地质工程",
              "石油工程","安全工程","交通运输","船舶与海洋工程","核工程与核技术"],
             "捡漏分析中用于标记「冷门好就业」的专业"),
            ("expansion_majors", "扩招", [],
             "标记为扩招趋势的专业，用户可自行添加"),
            ("new_majors", "新增专业", [],
             "标记为新增热门专业，用户可自行添加"),
        ]
        created = 0
        for key, label, items, desc in defaults:
            if key not in existing_keys:
                db.add(AppConfig(config_key=key, config_label=label,
                                 config_value=json.dumps(items, ensure_ascii=False),
                                 description=desc))
                created += 1
        db.commit()
        if created:
            return {"status": "created", "count": created}
        return {"status": "skipped", "reason": "all config keys already exist"}
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()


def cleanup_prediction_log(max_age_days: int = 365, max_per_group: int = 50):
    """Remove old PredictionLog rows and cap per-group count."""
    from backend.models.schemas import SessionLocal, PredictionLog
    from datetime import datetime, timezone, timedelta
    db = SessionLocal()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        old = db.query(PredictionLog).filter(
            PredictionLog.created_at < cutoff,
        ).delete(synchronize_session=False)
        # For each (college_id, target_year, category), keep latest max_per_group
        from sqlalchemy import text
        db.execute(text("""
            DELETE FROM prediction_log WHERE id IN (
                SELECT id FROM (
                    SELECT id, ROW_NUMBER() OVER (
                        PARTITION BY college_id, target_year, category
                        ORDER BY created_at DESC
                    ) AS rn FROM prediction_log
                ) t WHERE t.rn > :max_rn
            )
        """), {"max_rn": max_per_group})
        db.commit()
        return {"status": "ok", "deleted_old": old, "capped_per_group": max_per_group}
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()


def run_all(province_id: int = 1):
    """Run all auto-update tasks. Called on server startup."""
    results = {}
    for name, fn in [
        ("backfill_ranks", backfill_missing_ranks),
        ("backfill_avg", backfill_avg_scores),
        # backfill_prediction_feedback deliberately excluded from startup.
        # It runs only on real data import via hooks._run_adaptive_feedback.
        # Call explicitly from direct-write scripts after DB changes if needed:
        #   from backend.learning.auto_update import backfill_prediction_feedback
        #   backfill_prediction_feedback(province_id=1)
        ("cleanup_prediction_log", cleanup_prediction_log),
        ("qualified_counts", derive_qualified_counts),
        ("special_type_batch", ensure_special_type_batch),
        ("seed_app_config", seed_app_config),
    ]:
        try:
            results[name] = fn(province_id)
        except Exception as e:
            results[name] = {"error": str(e)}
    return results
