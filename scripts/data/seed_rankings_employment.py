"""Seed major_rankings and major_employment tables with sample/representative data.

Run: python scripts/data/seed_rankings_employment.py

学科评估模拟数据（基于真实评估结果的代表性样本）和模拟就业数据。
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.models.schemas import (
    SessionLocal, MajorRanking, MajorEmployment, College, Major,
)

# ── 学科评估等级排序（用于评分） ──
GRADE_ORDER = {"A+": 95, "A": 88, "A-": 82, "B+": 75, "B": 68, "B-": 62, "C+": 55, "C": 48, "C-": 40}


def seed_rankings(db):
    """Seed major_rankings with simulated data for key colleges and majors."""
    existing = db.query(MajorRanking).count()
    if existing > 0:
        print(f"major_rankings already has {existing} rows, skipping seed")
        return

    colleges = db.query(College).all()
    majors = db.query(Major).all()
    college_map = {c.name: c.id for c in colleges}
    major_map = {m.name: m.id for m in majors}

    # 模拟评估数据： (college_name, major_name, discipline, grade, rank, year)
    mock_rankings = [
        # 云南大学 (211)
        ("云南大学", "生态学", "理学", "A+", 2, 2023),
        ("云南大学", "民族学", "法学", "A+", 1, 2023),
        ("云南大学", "软件工程", "工学", "B+", 35, 2023),
        ("云南大学", "工商管理", "管理学", "B+", 30, 2023),
        ("云南大学", "数学与应用数学", "理学", "B", 50, 2023),
        ("云南大学", "化学", "理学", "B", 45, 2023),
        ("云南大学", "计算机科学与技术", "工学", "B", 60, 2023),
        # 昆明理工大学
        ("昆明理工大学", "冶金工程", "工学", "B+", 5, 2023),
        ("昆明理工大学", "机械工程", "工学", "B", 40, 2023),
        ("昆明理工大学", "材料科学与工程", "工学", "B", 35, 2023),
        ("昆明理工大学", "计算机科学与技术", "工学", "B-", 80, 2023),
        ("昆明理工大学", "土木工程", "工学", "B-", 50, 2023),
        ("昆明理工大学", "电气工程及其自动化", "工学", "C+", 60, 2023),
        # 云南师范大学
        ("云南师范大学", "教育学", "教育学", "B+", 15, 2023),
        ("云南师范大学", "地理科学", "理学", "B+", 12, 2023),
        ("云南师范大学", "汉语言文学", "文学", "B", 40, 2023),
        ("云南师范大学", "数学与应用数学", "理学", "B-", 55, 2023),
        # 云南农业大学
        ("云南农业大学", "植物保护", "农学", "B+", 8, 2023),
        ("云南农业大学", "动物科学", "农学", "B", 15, 2023),
        ("云南农业大学", "农学", "农学", "B", 20, 2023),
        # 大理大学
        ("大理大学", "临床医学", "医学", "C", 60, 2023),
        ("大理大学", "药学", "医学", "C", 55, 2023),
        # 昆明医科大学
        ("昆明医科大学", "临床医学", "医学", "B-", 35, 2023),
        ("昆明医科大学", "口腔医学", "医学", "C+", 20, 2023),
        ("昆明医科大学", "药学", "医学", "C+", 30, 2023),
        # 云南财经大学
        ("云南财经大学", "会计学", "管理学", "C+", 50, 2023),
        ("云南财经大学", "金融学", "经济学", "C", 60, 2023),
        ("云南财经大学", "经济学", "经济学", "C", 55, 2023),
        # 西南林业大学
        ("西南林业大学", "林学", "农学", "B+", 6, 2023),
        ("西南林业大学", "风景园林", "工学", "B-", 20, 2023),
        # 省外代表性高校
        ("清华大学", "计算机科学与技术", "工学", "A+", 1, 2023),
        ("北京大学", "计算机科学与技术", "工学", "A+", 2, 2023),
        ("浙江大学", "计算机科学与技术", "工学", "A+", 3, 2023),
        ("北京大学", "经济学", "经济学", "A+", 1, 2023),
        ("复旦大学", "经济学", "经济学", "A+", 3, 2023),
        ("上海交通大学", "临床医学", "医学", "A+", 1, 2023),
        ("浙江大学", "临床医学", "医学", "A+", 2, 2023),
        ("武汉大学", "法学", "法学", "A", 4, 2023),
        ("中国政法大学", "法学", "法学", "A+", 1, 2023),
        ("华中科技大学", "机械工程", "工学", "A+", 1, 2023),
        ("四川大学", "口腔医学", "医学", "A+", 1, 2023),
        ("重庆大学", "土木工程", "工学", "A-", 15, 2023),
        ("电子科技大学", "计算机科学与技术", "工学", "A+", 5, 2023),
        ("中南大学", "计算机科学与技术", "工学", "A-", 20, 2023),
        ("西南交通大学", "交通运输工程", "工学", "A+", 2, 2023),
    ]

    count = 0
    for cn, mn, disc, grade, rank, yr in mock_rankings:
        cid = college_map.get(cn)
        mid = major_map.get(mn)
        if not cid or not mid:
            continue
        db.add(MajorRanking(
            college_id=cid, major_id=mid, discipline=disc,
            evaluation_round="第五轮", grade=grade,
            score=GRADE_ORDER.get(grade), rank_national=rank,
            year=yr, source="模拟数据",
        ))
        count += 1

    db.commit()
    print(f"Seeded {count} major_rankings rows")


def seed_employment(db):
    """Seed major_employment with simulated data."""
    existing = db.query(MajorEmployment).count()
    if existing > 0:
        print(f"major_employment already has {existing} rows, skipping seed")
        return

    colleges = db.query(College).all()
    majors = db.query(Major).all()
    college_map = {c.name: c.id for c in colleges}
    major_map = {m.name: m.id for m in majors}

    mock_data = [
        # (college, major, year, employ_rate, salary, grads, study_rate)
        ("云南大学", "计算机科学与技术", 2024, 92.5, 8500, 120, 35.0),
        ("云南大学", "软件工程", 2024, 93.0, 9000, 90, 30.0),
        ("云南大学", "电子信息工程", 2024, 91.0, 8200, 80, 32.0),
        ("云南大学", "工商管理", 2024, 88.0, 6500, 150, 20.0),
        ("云南大学", "会计学", 2024, 90.5, 7000, 100, 18.0),
        ("云南大学", "法学", 2024, 82.0, 6000, 130, 35.0),
        ("云南大学", "汉语言文学", 2024, 78.0, 5500, 140, 40.0),
        ("昆明理工大学", "计算机科学与技术", 2024, 91.0, 8200, 150, 25.0),
        ("昆明理工大学", "机械工程", 2024, 89.5, 7500, 180, 15.0),
        ("昆明理工大学", "电气工程及其自动化", 2024, 93.0, 8000, 120, 20.0),
        ("昆明理工大学", "冶金工程", 2024, 85.0, 7000, 80, 18.0),
        ("昆明理工大学", "土木工程", 2024, 86.0, 7200, 200, 12.0),
        ("云南师范大学", "教育学", 2024, 85.0, 5800, 200, 35.0),
        ("云南师范大学", "汉语言文学", 2024, 82.0, 5600, 180, 38.0),
        ("云南师范大学", "数学与应用数学", 2024, 84.0, 6000, 120, 40.0),
        ("昆明医科大学", "临床医学", 2024, 95.0, 9000, 250, 60.0),
        ("昆明医科大学", "口腔医学", 2024, 97.0, 12000, 60, 55.0),
        ("昆明医科大学", "药学", 2024, 90.0, 7000, 100, 35.0),
        ("云南财经大学", "会计学", 2024, 89.0, 6500, 200, 20.0),
        ("云南财经大学", "金融学", 2024, 87.0, 7000, 180, 22.0),
        ("云南财经大学", "经济学", 2024, 85.0, 6500, 150, 25.0),
        ("西南林业大学", "林学", 2024, 82.0, 5500, 90, 30.0),
        ("西南林业大学", "风景园林", 2024, 85.0, 6500, 80, 20.0),
        ("云南农业大学", "农学", 2024, 80.0, 5200, 120, 25.0),
        ("云南农业大学", "动物科学", 2024, 82.0, 5500, 80, 18.0),
        ("云南农业大学", "植物保护", 2024, 78.0, 5000, 70, 30.0),
        ("大理大学", "临床医学", 2024, 88.0, 7000, 150, 45.0),
        ("大理大学", "药学", 2024, 85.0, 6000, 80, 30.0),
        # 省外
        ("清华大学", "计算机科学与技术", 2024, 98.0, 20000, 200, 60.0),
        ("北京大学", "计算机科学与技术", 2024, 97.0, 19000, 180, 55.0),
        ("浙江大学", "计算机科学与技术", 2024, 97.5, 18500, 220, 50.0),
        ("四川大学", "口腔医学", 2024, 99.0, 15000, 100, 65.0),
        ("上海交通大学", "临床医学", 2024, 98.0, 16000, 150, 70.0),
        ("武汉大学", "法学", 2024, 92.0, 10000, 200, 45.0),
        ("电子科技大学", "计算机科学与技术", 2024, 97.0, 17500, 300, 45.0),
        ("华中科技大学", "机械工程", 2024, 95.0, 12000, 250, 35.0),
    ]

    count = 0
    for cn, mn, yr, rate, sal, grads, study in mock_data:
        cid = college_map.get(cn)
        mid = major_map.get(mn)
        if not cid or not mid:
            continue
        db.add(MajorEmployment(
            college_id=cid, major_id=mid, year=yr,
            employment_rate=rate, avg_salary=sal,
            graduate_count=grads, further_study_rate=study,
            source="模拟数据",
        ))
        count += 1

    db.commit()
    print(f"Seeded {count} major_employment rows")


def main():
    db = SessionLocal()
    try:
        seed_rankings(db)
        seed_employment(db)
        print("Done")
    finally:
        db.close()


if __name__ == "__main__":
    main()
