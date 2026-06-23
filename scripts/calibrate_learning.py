"""
重新校准自适应学习引擎：清除旧预测 → 用新算法重新预测 → 回填实际值 → 训练偏差修正 → 预测2026。
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime
from backend.models.schemas import SessionLocal, PredictionLog, ToudangLine
from backend.learning.cutoff_predictor import CutoffPredictor, get_bias_corrector

COLLEGE_ID = 321  # 云南财经大学
CATS = ["文史", "理工"]

def main():
    db = SessionLocal()
    try:
        # 1. 清除旧反馈
        cleared = db.query(PredictionLog).filter(
            PredictionLog.college_id == COLLEGE_ID,
            PredictionLog.actual_rank.isnot(None),
        ).update({"actual_rank": None, "feedback_at": None}, synchronize_session=False)
        db.commit()
        print(f"清除了 {cleared} 条旧反馈")

        # 2. 重新创建 PredictionLog: 为各年份执行预测
        predictor = CutoffPredictor()
        for cat in CATS:
            # 预测 2025（只用 2023-2024）
            pred2025 = predictor.predict(COLLEGE_ID, 2025, cat, province_id=1)
            if not pred2025:
                print(f"{cat} 2025: 无预测（无历史数据）")
                continue

            # 查找实际 2025 数据
            actual = db.query(ToudangLine).filter(
                ToudangLine.college_id == COLLEGE_ID,
                ToudangLine.year == 2025,
                ToudangLine.student_category == cat,
                ToudangLine.min_rank.isnot(None),
            ).first()

            if actual and actual.min_rank:
                # 找到刚创建的 PredictionLog（最新的一条）
                log = db.query(PredictionLog).filter(
                    PredictionLog.college_id == COLLEGE_ID,
                    PredictionLog.target_year == 2025,
                    PredictionLog.category == cat,
                    PredictionLog.actual_rank.is_(None),
                ).order_by(PredictionLog.id.desc()).first()
                if log:
                    log.actual_rank = actual.min_rank
                    log.actual_score = actual.min_score
                    log.err_rank = abs(log.predicted_rank - actual.min_rank)
                    log.feedback_at = datetime.utcnow()
                    db.commit()

                    # 训练偏差修正器
                    bc = get_bias_corrector()
                    bc.update(COLLEGE_ID, cat, log.predicted_rank, actual.min_rank)
                    print(f"{cat} 2025: 预测={log.predicted_rank} 实际={actual.min_rank} 误差={log.err_rank}")
            else:
                print(f"{cat} 2025: 无实际数据，跳过反馈")

        # 预测 2026（用 2023-2024-2025）
        for cat in CATS:
            pred2026 = predictor.predict(COLLEGE_ID, 2026, cat, province_id=1)
            if pred2026:
                print(f"{cat} 2026: 预测={pred2026['predicted_min_rank']} "
                      f"EMA={pred2026['factors']['base_prediction']} "
                      f"bias={pred2026['bias_correction']} "
                      f"历史={pred2026['historical_avg_ranks']}")

        # 验证 BiasCorrector
        bc = get_bias_corrector()
        print(f"\nBiasCorrector 最终状态:")
        for cat in CATS:
            bias = bc.get_correction(COLLEGE_ID, cat, 10000)
            print(f"  {cat}: {bias:.0f}")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
