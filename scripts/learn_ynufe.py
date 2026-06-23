"""
让自适应学习引擎学习云南财经大学 2025 年数据。
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime
from backend.models.schemas import SessionLocal, PredictionLog, ToudangLine
from backend.learning.score_rank_model import ScoreRankModel
from backend.learning.cutoff_predictor import get_bias_corrector


def main():
    db = SessionLocal()
    try:
        # 1. 将云南财经大学 2025 最低分转换为位次
        td = db.query(ToudangLine).filter(
            ToudangLine.college_id == 321,
            ToudangLine.year == 2025,
            ToudangLine.min_score.isnot(None),
        ).first()

        if td and not td.min_rank:
            cat = td.student_category or "理工"
            model = ScoreRankModel.load(2025, 1, cat)
            rank = model.score_to_rank(td.min_score)
            if rank and rank > 0:
                td.min_rank = int(rank)
                db.commit()
                print(f"分数->位次: {td.min_score} -> {rank}")
        else:
            print(f"已有位次或数据不存在: rank={td.min_rank if td else 'N/A'}")

        # 2. 回填 PredictionLog + 偏差学习
        bc = get_bias_corrector()
        preds = db.query(PredictionLog).filter(
            PredictionLog.target_year == 2025,
            PredictionLog.college_id == 321,
            PredictionLog.actual_rank.is_(None),
        ).all()

        print(f"2025 年预测记录: {len(preds)} 条")

        count = 0
        for log in preds:
            actual = db.query(ToudangLine).filter(
                ToudangLine.college_id == log.college_id,
                ToudangLine.year == 2025,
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
        print(f"偏差学习完成: {count} 条")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
