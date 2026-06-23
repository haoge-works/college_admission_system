"""
安全地生成学习引擎验证所需的模拟数据。
仅 INSERT，不修改/删除现有数据。所有模拟数据标记 source_url='模拟数据'。

用法:
    python scripts/generate_mock_learning_data.py           # 生成数据
    python scripts/generate_mock_learning_data.py --cleanup # 删除模拟数据
"""

import os
import sys
import random
import math
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from backend.models.schemas import (
    SessionLocal, ToudangLine, MajorScoreLine, EnrollmentPlan,
    SupplementaryRecruitment, ScoreRankSegment, College, Major, Batch, Province,
)
from sqlalchemy import func

random.seed(42)
YEARS = [2023, 2024, 2025]
CATEGORIES = ["理工", "文史"]
MOCK_SOURCE = "模拟数据"
BATCH_SIZE = 500


def _get_existing_ids(db):
    """获取数据库中现有 college_id、major_id、batch_id。"""
    college_ids = [r[0] for r in db.query(College.id).all()]
    major_ids = [r[0] for r in db.query(Major.id).all()]
    batch_ids = [r[0] for r in db.query(Batch.id).all()]
    return college_ids, major_ids, batch_ids


def _build_rank_index(db):
    """构建 (year, category) → [(score, cumulative), ...] 排序索引，用于 rank→score 转换。"""
    rows = db.query(ScoreRankSegment).filter(
        ScoreRankSegment.province_id == 1,
    ).order_by(ScoreRankSegment.year, ScoreRankSegment.category, ScoreRankSegment.score.desc()).all()
    index = {}
    for r in rows:
        key = (r.year, r.category)
        if key not in index:
            index[key] = []
        index[key].append((r.score, r.cumulative))
    return index


def _rank_to_score(rank, year, category, rank_index):
    """通过一分一段表将位次转换为分数。"""
    segs = rank_index.get((year, category), [])
    if not segs:
        return None
    # 降序排列 (score desc), cumulative 递增
    for score, cum in segs:
        if cum >= rank:
            return float(score)
    return float(segs[-1][0]) if segs else None


def _get_college_majors(db, college_id):
    """获取某院校关联的 major_id 列表。"""
    # 从 EnrollmentPlan 或 MajorScoreLine 获取院校的所有专业
    mids = [r[0] for r in db.query(MajorScoreLine.major_id).filter(
        MajorScoreLine.college_id == college_id,
    ).distinct().all()]
    if not mids:
        # 回退：随机选 3-8 个专业
        all_mids = [r[0] for r in db.query(Major.id).all()]
        mids = random.sample(all_mids, min(random.randint(3, 8), len(all_mids)))
    return mids


def _get_college_toudang(db, college_id):
    """获取院校各年份各科类的 toudang_line 数据。"""
    rows = db.query(ToudangLine).filter(
        ToudangLine.college_id == college_id,
        ToudangLine.min_rank.isnot(None),
    ).all()
    by_key = {}
    for r in rows:
        by_key[(r.year, r.student_category)] = r
    return by_key


def generate_major_score_lines(db, rank_index):
    """为 major_score_lines 表生成模拟数据。"""
    college_ids, _, batch_ids = _get_existing_ids(db)
    print(f"现有院校: {len(college_ids)}, 批次: {len(batch_ids)}")

    total = 0
    to_insert = []
    # 每所院校取有投档线数据的年份和科类
    for cid in college_ids:
        td_rows = db.query(ToudangLine).filter(
            ToudangLine.college_id == cid,
            ToudangLine.min_rank.isnot(None),
        ).all()
        if not td_rows:
            continue
        # 收集该院校的年份+科类组合
        year_cats = set((r.year, r.student_category) for r in td_rows if r.student_category)
        # 添加 2025 预测数据（基于 2024 扩展）
        if any(y == 2024 for y, _ in year_cats):
            year_cats.add((2025, None))

        for year, cat in year_cats:
            # 获取该院校该年份的投档线数据作为基准
            base_rows = [r for r in td_rows if r.year == year and (cat is None or r.student_category == cat)]
            if not base_rows:
                continue
            base = base_rows[0]
            base_rank = base.min_rank or 50000
            base_batch_id = base.batch_id or batch_ids[0]
            actual_cat = base.student_category or (cat or "理工")
            if actual_cat not in CATEGORIES:
                continue

            # 获取该院校的专业列表
            majors = _get_college_majors(db, cid)
            if not majors:
                continue

            for mid in majors:
                # 专业位次围绕投档线波动 ±20%
                delta = random.uniform(-0.2, 0.2)
                major_rank = max(1, int(base_rank * (1 + delta)))
                major_score = _rank_to_score(major_rank, year, actual_cat, rank_index)
                avg_score = _rank_to_score(max(1, int(major_rank * random.uniform(0.85, 0.98))), year, actual_cat, rank_index)

                to_insert.append({
                    "year": year,
                    "province_id": 1,
                    "college_id": cid,
                    "major_id": mid,
                    "batch_id": base_batch_id,
                    "student_category": actual_cat,
                    "min_score": major_score,
                    "min_rank": major_rank,
                    "max_score": _rank_to_score(max(1, int(major_rank * random.uniform(0.7, 0.85))), year, actual_cat, rank_index),
                    "avg_score": avg_score,
                    "enrollment_count": random.randint(1, 8),
                    "source_url": MOCK_SOURCE,
                    "source_type": "mock",
                    "updated_at": datetime.utcnow(),
                })
                total += 1

                if len(to_insert) >= BATCH_SIZE:
                    db.bulk_insert_mappings(MajorScoreLine, to_insert)
                    db.commit()
                    print(f"  major_score_lines: 已插入 {total} 行...")
                    to_insert.clear()

    if to_insert:
        db.bulk_insert_mappings(MajorScoreLine, to_insert)
        db.commit()
        print(f"  major_score_lines: 已插入 {total} 行 (完成)")
    else:
        print(f"  major_score_lines: 无需插入")


def generate_2025_toudang(db, rank_index):
    """为 2025 年生成补充 toudang_lines（基于 2024 数据外推）。"""
    college_ids, _, batch_ids = _get_existing_ids(db)
    to_insert = []
    total = 0

    for cid in college_ids:
        rows_2024 = db.query(ToudangLine).filter(
            ToudangLine.college_id == cid,
            ToudangLine.year == 2024,
            ToudangLine.min_rank.isnot(None),
        ).all()
        if not rows_2024:
            continue

        for base in rows_2024:
            cat = base.student_category
            if cat not in CATEGORIES:
                continue
            # 2025 位次 = 2024 位次 × 随机波动 ±10%
            factor = random.uniform(0.90, 1.10)
            rank_2025 = max(1, int((base.min_rank or 30000) * factor))
            score_2025 = _rank_to_score(rank_2025, 2025, cat, rank_index)

            to_insert.append({
                "year": 2025,
                "province_id": 1,
                "college_id": cid,
                "batch_id": base.batch_id or batch_ids[0],
                "student_category": cat,
                "min_score": score_2025,
                "min_rank": rank_2025,
                "max_score": _rank_to_score(max(1, int(rank_2025 * random.uniform(0.7, 0.85))), 2025, cat, rank_index),
                "avg_score": _rank_to_score(max(1, int(rank_2025 * random.uniform(0.85, 0.95))), 2025, cat, rank_index),
                "enrollment_count": base.enrollment_count or random.randint(10, 100),
                "source_url": MOCK_SOURCE,
                "source_type": "mock",
            })
            total += 1

            if len(to_insert) >= BATCH_SIZE:
                db.bulk_insert_mappings(ToudangLine, to_insert)
                db.commit()
                print(f"  toudang_lines 2025: 已插入 {total} 行...")
                to_insert.clear()

    if to_insert:
        db.bulk_insert_mappings(ToudangLine, to_insert)
        db.commit()
        print(f"  toudang_lines 2025: 已插入 {total} 行 (完成)")
    else:
        print(f"  toudang_lines 2025: 无需插入")


def cleanup_mock_data(db):
    """删除所有 source_url='模拟数据' 的行。"""
    tables = [MajorScoreLine, ToudangLine, EnrollmentPlan, SupplementaryRecruitment]
    total = 0
    for tbl in tables:
        deleted = db.query(tbl).filter(tbl.source_url == MOCK_SOURCE).delete(synchronize_session=False)
        if deleted:
            print(f"  从 {tbl.__tablename__} 删除 {deleted} 行")
            total += deleted
    db.commit()
    print(f"\n共删除 {total} 行模拟数据")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="生成学习引擎验证模拟数据")
    parser.add_argument("--cleanup", action="store_true", help="删除所有模拟数据")
    parser.add_argument("--skip-toudang-2025", action="store_true", help="跳过 2025 投档线生成")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.cleanup:
            print("正在清理模拟数据...")
            cleanup_mock_data(db)
            return

        print("正在构建分数→位次索引...")
        rank_index = _build_rank_index(db)
        print(f"  年份/科类组合: {len(rank_index)}")

        print("\n正在生成 major_score_lines...")
        generate_major_score_lines(db, rank_index)

        if not args.skip_toudang_2025:
            print("\n正在生成 2025 年 toudang_lines...")
            generate_2025_toudang(db, rank_index)

        print("\n完成！模拟数据已生成。")
        print("验证完成后运行以下命令删除模拟数据：")
        print("  python scripts/generate_mock_learning_data.py --cleanup")
    finally:
        db.close()


if __name__ == "__main__":
    main()
