"""
导入云南财经大学 2025 年录取数据（从 OCR 截图整理）。
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.models.schemas import (
    SessionLocal, ToudangLine, MajorScoreLine, EnrollmentPlan,
    College, Major, Batch,
)
from datetime import datetime
from collections import defaultdict

COLLEGE_CODE = "10689"
YEAR = 2025
PROVINCE_ID = 1
MOCK_SOURCE = "模拟数据_云南财经大学2025"
BATCH_NAME = "本科批B段"
CATEGORY = "文史"

# 从 OCR 整理的专业数据: (专业名称, 最低分, 最高分, 平均分, 录取人数)
MAJOR_DATA = [
    ("会计学",      575, 595, 580.35, None),
    ("财务管理",    574, 579, 575.50, None),
    ("审计学",      572, 587, 574.92, None),
    ("法学",        571, 586, 575.54, 24),
    ("财政学",      568, 597, 572.44, 25),
    ("税收学",      567, 571, 568.31, 16),
    ("汉语言文学",  566, 576, 568.32, None),
    ("经济学",      563, 573, 565.26, 34),
    ("金融学",      559, 586, 564.57, 56),
]


def main():
    db = SessionLocal()
    try:
        # 查找院校
        college = db.query(College).filter(College.code == COLLEGE_CODE).first()
        if not college:
            print(f"未找到院校代码 {COLLEGE_CODE}")
            return
        cid = college.id
        print(f"院校: {college.name} (id={cid})")

        # 查找批次
        batch = db.query(Batch).filter(Batch.name == BATCH_NAME).first()
        if not batch:
            print(f"未找到批次 {BATCH_NAME}")
            return
        bid = batch.id
        print(f"批次: {batch.name} (id={bid})")

        # 查找专业
        major_map = {}
        for name, _, _, _, _ in MAJOR_DATA:
            major = db.query(Major).filter(Major.name == name).first()
            if major:
                major_map[name] = major.id
                print(f"  专业: {name} -> id={major.id}")
            else:
                print(f"  专业未找到: {name}")

        # 插入投档线
        all_scores = [ms[1] for ms in MAJOR_DATA]
        all_ranks = [ms[3] for ms in MAJOR_DATA if ms[3]]
        min_score = min(all_scores)
        max_score = max(all_scores)
        avg_score = sum(all_scores) / len(all_scores)

        # 检查是否已存在
        existing_td = db.query(ToudangLine).filter(
            ToudangLine.college_id == cid,
            ToudangLine.year == YEAR,
            ToudangLine.batch_id == bid,
            ToudangLine.student_category == CATEGORY,
        ).first()

        if existing_td:
            print(f"投档线已存在 (id={existing_td.id})，跳过")
        else:
            td = ToudangLine(
                year=YEAR, province_id=PROVINCE_ID, college_id=cid,
                batch_id=bid, student_category=CATEGORY,
                min_score=min_score, max_score=max_score, avg_score=round(avg_score, 2),
                enrollment_count=sum(ms[4] for ms in MAJOR_DATA if ms[4]),
                source_url=MOCK_SOURCE, source_type="mock",
                created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
            )
            db.add(td)
            db.flush()
            print(f"投档线已插入 (id={td.id}): {min_score}-{max_score} avg={avg_score:.2f}")

        # 插入专业分数线
        inserted = 0
        for name, lo, hi, avg, cnt in MAJOR_DATA:
            mid = major_map.get(name)
            if not mid:
                continue
            existing_ms = db.query(MajorScoreLine).filter(
                MajorScoreLine.college_id == cid,
                MajorScoreLine.major_id == mid,
                MajorScoreLine.year == YEAR,
                MajorScoreLine.batch_id == bid,
                MajorScoreLine.student_category == CATEGORY,
            ).first()
            if existing_ms:
                print(f"  专业分数线已存在: {name} (id={existing_ms.id})")
                continue
            ms = MajorScoreLine(
                year=YEAR, province_id=PROVINCE_ID, college_id=cid,
                major_id=mid, batch_id=bid, student_category=CATEGORY,
                min_score=lo, max_score=hi, avg_score=round(avg, 2),
                enrollment_count=cnt,
                source_url=MOCK_SOURCE, source_type="mock",
                updated_at=datetime.utcnow(),
            )
            db.add(ms)
            inserted += 1

        db.commit()
        print(f"\n完成: 投档线 1 条, 专业分数线 {inserted} 条")

    except Exception as e:
        db.rollback()
        print(f"错误: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
