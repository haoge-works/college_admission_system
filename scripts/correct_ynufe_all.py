"""
修正云南财经大学 2023-2025 全部文史录取数据并重新验证学习引擎。
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime
from backend.models.schemas import SessionLocal, ToudangLine, PredictionLog
from backend.learning.score_rank_model import ScoreRankModel
from backend.learning.cutoff_predictor import get_bias_corrector

CID = 321
CAT = "文史"

# 用户提供的正确数据
CORRECT = {
    2023: (520, 585, 538.87),
    2024: (542, 599, 563.49),
    2025: (518, 597, 555.11),  # 已正确
}


def main():
    db = SessionLocal()
    try:
        # 1. 更新分数 + 转换位次
        for year, (mn, mx, avg) in sorted(CORRECT.items()):
            td = db.query(ToudangLine).filter(
                ToudangLine.college_id == CID,
                ToudangLine.year == year,
                ToudangLine.student_category == CAT,
            ).first()
            if td:
                td.min_score = mn
                td.max_score = mx
                td.avg_score = avg
                # 重新计算位次
                model = ScoreRankModel.load(year, 1, CAT)
                rank = model.score_to_rank(mn)
                td.min_rank = int(rank) if rank and rank > 0 else td.min_rank
                print(f"{year}: score={mn}->{mx} avg={avg} rank={td.min_rank}")
            else:
                print(f"{year}: 未找到记录")

        db.commit()

        # 2. 清除旧的 actual_rank（让反馈可重新运行）
        for year in CORRECT:
            db.query(PredictionLog).filter(
                PredictionLog.target_year == year,
                PredictionLog.college_id == CID,
            ).update({"actual_rank": None, "feedback_at": None},
                     synchronize_session=False)
        db.commit()

        # 3. 重新执行偏差学习
        bc = get_bias_corrector()
        all_preds = db.query(PredictionLog).filter(
            PredictionLog.college_id == CID,
            PredictionLog.actual_rank.is_(None),
            PredictionLog.category == CAT,
        ).all()
        print(f"\n待学习的预测记录: {len(all_preds)} 条")

        count = 0
        for log in all_preds:
            actual = db.query(ToudangLine).filter(
                ToudangLine.college_id == log.college_id,
                ToudangLine.year == log.target_year,
                ToudangLine.student_category == log.category,
                ToudangLine.min_rank.isnot(None),
            ).first()
            if actual and actual.min_rank:
                log.actual_rank = actual.min_rank
                log.actual_score = actual.min_score
                log.err_rank = abs(log.predicted_rank - actual.min_rank)
                if actual.min_score and log.predicted_score:
                    log.err_score_rate = round(
                        abs(log.predicted_score - actual.min_score) / actual.min_score * 100, 2)
                log.feedback_at = datetime.utcnow()
                bc.update(log.college_id, log.category, log.predicted_rank, actual.min_rank)
                count += 1

        db.commit()
        print(f"偏差学习: {count} 条")

        # 4. 输出验证
        print("\n=== 最终数据 ===")
        rows = db.query(ToudangLine).filter(
            ToudangLine.college_id == CID,
            ToudangLine.student_category == CAT,
        ).order_by(ToudangLine.year).all()
        ranks = []
        for r in rows:
            ranks.append(r.min_rank)
            print(f"  {r.year}: min={r.min_score} max={r.max_score} avg={r.avg_score} rank={r.min_rank}")

        # EMA 计算
        if len(ranks) >= 2:
            alpha = 0.6
            result = float(ranks[0])
            for v in ranks[1:]:
                result = alpha * v + (1 - alpha) * result
            bias = bc.get_correction(CID, CAT, result)
            print(f"\n=== 学习引擎预测 ===")
            print(f"  EMA(\u03b1=0.6) \u57fa\u51c6: {round(result)}")
            print(f"  BiasCorrector \u4fee\u6b63: {round(bias)}")
            print(f"  \u6700\u7ec8\u9884\u6d4b\u4e0b\u4e00\u5e74: {round(result + bias)}")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
