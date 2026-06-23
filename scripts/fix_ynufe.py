"""
修复云南财经大学 2025 投档线数据并重新验证学习引擎。
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime
from backend.models.schemas import SessionLocal, ToudangLine, MajorScoreLine, PredictionLog
from backend.learning.score_rank_model import ScoreRankModel
from backend.learning.cutoff_predictor import get_bias_corrector


def main():
    db = SessionLocal()
    try:
        COLLEGE_ID = 321  # 云南财经大学
        YEAR = 2025
        CAT = "文史"
        CORRECT_SCORE = 518.0

        # 1. 删除错误记录 (OCR 导入的，min_score=559)
        wrong = db.query(ToudangLine).filter(
            ToudangLine.college_id == COLLEGE_ID,
            ToudangLine.year == YEAR,
            ToudangLine.min_score == 559.0,
        ).first()
        if wrong:
            print(f"删除错误记录: id={wrong.id} score={wrong.min_score} source={wrong.source_url}")
            db.delete(wrong)

        # 2. 查找正确记录（手动录入的，min_score=518）
        correct = db.query(ToudangLine).filter(
            ToudangLine.college_id == COLLEGE_ID,
            ToudangLine.year == YEAR,
            ToudangLine.student_category == CAT,
            ToudangLine.min_score == CORRECT_SCORE,
        ).first()

        if not correct:
            print("未找到正确记录 (min_score=518)")
            # 检查是否存在
            all_td = db.query(ToudangLine).filter(
                ToudangLine.college_id == COLLEGE_ID,
                ToudangLine.year == YEAR,
            ).all()
            print(f"现有记录: {len(all_td)} 条")
            for t in all_td:
                print(f"  id={t.id} score={t.min_score} rank={t.min_rank} cat={t.student_category}")
            return

        # 3. 计算正确位次
        if not correct.min_rank:
            model = ScoreRankModel.load(YEAR, 1, CAT)
            rank = model.score_to_rank(CORRECT_SCORE)
            if rank and rank > 0:
                correct.min_rank = int(rank)
                print(f"分数->位次: {CORRECT_SCORE} -> {rank}")
            else:
                print(f"位次转换失败: score={CORRECT_SCORE}")
                return
        else:
            print(f"已有位次: {correct.min_rank}")

        db.commit()
        print(f"正确记录已更新: id={correct.id} score={correct.min_score} rank={correct.min_rank}")

        # 4. 重新执行偏差学习
        bc = get_bias_corrector()
        preds = db.query(PredictionLog).filter(
            PredictionLog.target_year == YEAR,
            PredictionLog.college_id == COLLEGE_ID,
            PredictionLog.actual_rank.is_(None),
        ).all()

        count = 0
        for log in preds:
            actual = db.query(ToudangLine).filter(
                ToudangLine.college_id == log.college_id,
                ToudangLine.year == YEAR,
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

        # 5. 输出验证结果
        print("\n=== 2025 文史投档线（修复后）===")
        td = db.query(ToudangLine).filter(
            ToudangLine.college_id == COLLEGE_ID,
            ToudangLine.year == YEAR,
            ToudangLine.student_category == CAT,
        ).first()
        if td:
            print(f"  min_score={td.min_score} max_score={td.max_score} avg={td.avg_score} min_rank={td.min_rank}")

        ms_count = db.query(MajorScoreLine).filter(
            MajorScoreLine.college_id == COLLEGE_ID,
            MajorScoreLine.year == YEAR,
        ).count()
        print(f"\n专业分数线: {ms_count} 条（保持不变）")

        # 6. 学习引擎验证
        print("\n=== 学习引擎状态 ===")
        for c in ("理工", "文史"):
            bias = bc.get_correction(321, c, 5000)
            print(f"  BiasCorrector[{c}]: {bias}")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
