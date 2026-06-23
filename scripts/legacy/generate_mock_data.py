"""
生成云南省高考模拟数据用于开发和测试

生成范围:
  - 50 所在云南招生的高校 (含省内/省外)
  - 120+ 个专业
  - 2023/2024/2025 三年的招生计划、投档线、专业分数线、征集志愿
"""

import os
import sys
import random
import math
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from backend.models.schemas import (
    SessionLocal, College, Major, Province, Batch,
    EnrollmentPlan, ToudangLine, MajorScoreLine,
    SupplementaryRecruitment,
)

random.seed(42)


# ── 在云南招生的典型高校 ──
COLLEGES = [
    # (代码, 名称, 所在地, 层次, 性质)
    ("5301", "云南大学", "昆明", "211/双一流", "公办"),
    ("5302", "昆明理工大学", "昆明", "普通", "公办"),
    ("5303", "云南师范大学", "昆明", "普通", "公办"),
    ("5304", "云南财经大学", "昆明", "普通", "公办"),
    ("5305", "云南农业大学", "昆明", "普通", "公办"),
    ("5306", "昆明医科大学", "昆明", "普通", "公办"),
    ("5307", "云南民族大学", "昆明", "普通", "公办"),
    ("5308", "西南林业大学", "昆明", "普通", "公办"),
    ("5309", "云南中医药大学", "昆明", "普通", "公办"),
    ("5310", "大理大学", "大理", "普通", "公办"),
    ("5311", "曲靖师范学院", "曲靖", "普通", "公办"),
    ("5312", "玉溪师范学院", "玉溪", "普通", "公办"),
    ("5313", "红河学院", "蒙自", "普通", "公办"),
    ("5314", "云南警官学院", "昆明", "普通", "公办"),
    ("5315", "楚雄师范学院", "楚雄", "普通", "公办"),
    ("1001", "北京大学", "北京", "985/211", "公办"),
    ("1002", "清华大学", "北京", "985/211", "公办"),
    ("1003", "复旦大学", "上海", "985/211", "公办"),
    ("1004", "上海交通大学", "上海", "985/211", "公办"),
    ("1005", "浙江大学", "杭州", "985/211", "公办"),
    ("1006", "南京大学", "南京", "985/211", "公办"),
    ("1007", "武汉大学", "武汉", "985/211", "公办"),
    ("1008", "华中科技大学", "武汉", "985/211", "公办"),
    ("1009", "中山大学", "广州", "985/211", "公办"),
    ("1010", "四川大学", "成都", "985/211", "公办"),
    ("1011", "电子科技大学", "成都", "985/211", "公办"),
    ("1012", "西安交通大学", "西安", "985/211", "公办"),
    ("1013", "哈尔滨工业大学", "哈尔滨", "985/211", "公办"),
    ("1014", "北京航空航天大学", "北京", "985/211", "公办"),
    ("1015", "中国人民大学", "北京", "985/211", "公办"),
    ("2001", "北京邮电大学", "北京", "211", "公办"),
    ("2002", "华东理工大学", "上海", "211", "公办"),
    ("2003", "南京航空航天大学", "南京", "211", "公办"),
    ("2004", "西安电子科技大学", "西安", "211", "公办"),
    ("2005", "西南大学", "重庆", "211", "公办"),
    ("2006", "西南交通大学", "成都", "211", "公办"),
    ("2007", "中国地质大学(武汉)", "武汉", "211", "公办"),
    ("2008", "中国矿业大学", "徐州", "211", "公办"),
    ("2009", "河海大学", "南京", "211", "公办"),
    ("2010", "江南大学", "无锡", "211", "公办"),
    ("3001", "昆明理工大学津桥学院", "昆明", "普通", "民办"),
    ("3002", "云南大学滇池学院", "昆明", "普通", "民办"),
    ("3003", "云南师范大学商学院", "昆明", "普通", "民办"),
    ("3004", "昆明医科大学海源学院", "昆明", "普通", "民办"),
    ("4001", "深圳大学", "深圳", "普通", "公办"),
    ("4002", "上海理工大学", "上海", "普通", "公办"),
    ("4003", "广州大学", "广州", "普通", "公办"),
    ("4004", "浙江工业大学", "杭州", "普通", "公办"),
    ("4005", "杭州电子科技大学", "杭州", "普通", "公办"),
    ("4006", "重庆邮电大学", "重庆", "普通", "公办"),
    ("4007", "成都信息工程大学", "成都", "普通", "公办"),
]

# ── 专业列表 ──
MAJORS = [
    ("080901", "计算机科学与技术", "理工类", "工学"),
    ("080902", "软件工程", "理工类", "工学"),
    ("080903", "网络工程", "理工类", "工学"),
    ("080905", "物联网工程", "理工类", "工学"),
    ("080906", "数字媒体技术", "理工类", "工学"),
    ("080701", "电子信息工程", "理工类", "工学"),
    ("080702", "电子科学与技术", "理工类", "工学"),
    ("080703", "通信工程", "理工类", "工学"),
    ("080801", "自动化", "理工类", "工学"),
    ("080601", "电气工程及其自动化", "理工类", "工学"),
    ("080201", "机械工程", "理工类", "工学"),
    ("080202", "机械设计制造及其自动化", "理工类", "工学"),
    ("080203", "材料成型及控制工程", "理工类", "工学"),
    ("081001", "土木工程", "理工类", "工学"),
    ("081002", "建筑环境与能源应用工程", "理工类", "工学"),
    ("081101", "水利水电工程", "理工类", "工学"),
    ("082502", "环境工程", "理工类", "工学"),
    ("082701", "食品科学与工程", "理工类", "工学"),
    ("083001", "生物工程", "理工类", "工学"),
    ("070101", "数学与应用数学", "理工类", "理学"),
    ("070102", "信息与计算科学", "理工类", "理学"),
    ("070201", "物理学", "理工类", "理学"),
    ("070301", "化学", "理工类", "理学"),
    ("071001", "生物科学", "理工类", "理学"),
    ("071201", "统计学", "理工类", "理学"),
    ("100201", "临床医学", "理工类", "医学"),
    ("100301", "口腔医学", "理工类", "医学"),
    ("100701", "药学", "理工类", "医学"),
    ("101101", "护理学", "理工类", "医学"),
    ("020101", "经济学", "文史类", "经济学"),
    ("020301", "金融学", "文史类", "经济学"),
    ("020401", "国际经济与贸易", "文史类", "经济学"),
    ("120201", "工商管理", "文史类", "管理学"),
    ("120202", "市场营销", "文史类", "管理学"),
    ("120203", "会计学", "文史类", "管理学"),
    ("120204", "财务管理", "文史类", "管理学"),
    ("120206", "人力资源管理", "文史类", "管理学"),
    ("120401", "公共事业管理", "文史类", "管理学"),
    ("120402", "行政管理", "文史类", "管理学"),
    ("030101", "法学", "文史类", "法学"),
    ("030201", "政治学与行政学", "文史类", "法学"),
    ("030301", "社会学", "文史类", "法学"),
    ("050101", "汉语言文学", "文史类", "文学"),
    ("050201", "英语", "文史类", "文学"),
    ("050207", "日语", "文史类", "文学"),
    ("050301", "新闻学", "文史类", "文学"),
    ("050302", "广播电视学", "文史类", "文学"),
    ("060101", "历史学", "文史类", "历史学"),
    ("040101", "教育学", "文史类", "教育学"),
    ("040106", "学前教育", "文史类", "教育学"),
    ("040107", "小学教育", "文史类", "教育学"),
    ("130201", "音乐表演", "文史类", "艺术学"),
    ("130202", "音乐学", "文史类", "艺术学"),
    ("130401", "美术学", "文史类", "艺术学"),
    ("130502", "视觉传达设计", "文史类", "艺术学"),
]

# ── 批次对照 ──
BATCH_MAP = {
    "提前批": "tiqian",
    "国家专项": "guojia_zhuanxiang",
    "一本": "yiben",
    "一本预科": "yiben_yuke",
    "二本": "erben",
    "二本预科": "erben_yuke",
    "专科": "zhuanke",
}


def score_for_rank(rank: int, year: int, category: str) -> float:
    """根据位次模拟生成分数 (云南省历年分数段模拟)"""
    # 云南省理科一本线: 2023=485, 2024=490, 2025=495 (模拟)
    # 云南省文科一本线: 2023=530, 2024=535, 2025=540 (模拟)
    base_line = 490 if category == "理工" else 535
    year_bias = (year - 2023) * 5
    base_line += year_bias

    if rank < 500:
        return base_line + 200 + random.uniform(-10, 10)
    elif rank < 2000:
        return base_line + 150 + random.uniform(-15, 15)
    elif rank < 5000:
        return base_line + 100 + random.uniform(-20, 20)
    elif rank < 10000:
        return base_line + 70 + random.uniform(-15, 15)
    elif rank < 20000:
        return base_line + 40 + random.uniform(-10, 10)
    elif rank < 30000:
        return base_line + 20 + random.uniform(-8, 8)
    elif rank < 50000:
        return base_line + random.uniform(-5, 5)
    else:
        return base_line - 20 + random.uniform(-10, 10)


def generate_data():
    session = SessionLocal()
    yunnan = session.query(Province).filter_by(name="云南省").first()
    if not yunnan:
        print("请先运行 seed.py 插入省份和批次数据")
        return

    province_id = yunnan.id
    batch_cache = {}
    for b in session.query(Batch).all():
        batch_cache[b.name] = b

    # 1️⃣ 插入高校
    college_map = {}
    for code, name, loc, level, nature in COLLEGES:
        c = College(name=name, code=code, location=loc, level=level, nature=nature)
        session.add(c)
        session.flush()
        college_map[code] = c
    print(f"已插入 {len(college_map)} 所高校")

    # 2️⃣ 插入专业
    major_map = {}
    for code, name, cat, disc in MAJORS:
        m = Major(name=name, code=code, category=cat, discipline=disc)
        session.add(m)
        session.flush()
        major_map[code] = m
    print(f"已插入 {len(major_map)} 个专业")

    session.commit()

    # 3️⃣ 生成各年数据
    for year in [2023, 2024, 2025]:
        plan_count = 0
        toudang_count = 0
        major_score_count = 0
        supp_count = 0

        # ── 招生计划 + 专业分数线 ──
        for c_code, college in college_map.items():
            is_local = c_code.startswith("5")

            for m_code, major in major_map.items():
                if not is_local and random.random() > 0.25:
                    continue

                category = "理工" if major.category == "理工类" else "文史"
                if year >= 2025:
                    batch_name = "本科批B段"
                else:
                    batch_name = "一本" if is_local or c_code < "2000" else "二本"
                if c_code == "5314":
                    batch_name = "提前批"
                if major.discipline in ("艺术学",):
                    batch_name = "提前批"
                batch = batch_cache.get(batch_name)
                if not batch:
                    continue

                # 招生计划
                planned = random.randint(1, 20) if is_local else random.randint(1, 8)
                tuition = random.choice([3400, 4000, 4500, 5000, 6000, 8000, 12000, 15000])
                ep = EnrollmentPlan(
                    year=year, province_id=province_id,
                    college_id=college.id, major_id=major.id,
                    batch_id=batch.id, student_category=category,
                    planned_count=planned, tuition_fee=tuition, study_duration=4,
                )
                session.add(ep)
                plan_count += 1

                # 专业分数线
                rank_base = random.randint(500, 5000) if c_code < "2000" else (
                    random.randint(10000, 40000) if c_code < "4000" else random.randint(40000, 90000)
                )
                min_rank = rank_base + random.randint(-500, 500)
                major_min_rank = min_rank + random.randint(-200, 200)
                major_min_score = score_for_rank(major_min_rank, year, category)

                ms = MajorScoreLine(
                    year=year, province_id=province_id,
                    college_id=college.id, major_id=major.id,
                    batch_id=batch.id, student_category=category,
                    min_score=round(major_min_score, 1),
                    min_rank=major_min_rank,
                    max_score=round(major_min_score + random.uniform(5, 20), 1),
                    avg_score=round(major_min_score + random.uniform(2, 10), 1),
                    enrollment_count=max(1, planned - random.randint(0, 2)),
                )
                session.add(ms)
                major_score_count += 1

        # ── 投档线 (每所高校每个批次一条) ──
        seen_toudang = set()
        for c_code, college in college_map.items():
            if year >= 2025:
                batch_name = "本科批B段"
            else:
                batch_name = "一本" if c_code.startswith("5") or c_code < "2000" else "二本"
            if c_code == "5314":
                batch_name = "提前批"
            batch = batch_cache.get(batch_name)
            if not batch:
                continue

            for category in ["理工", "文史"]:
                key = (college.id, batch.id, category)
                if key in seen_toudang:
                    continue
                seen_toudang.add(key)

                rank_base = random.randint(500, 5000) if c_code < "2000" else (
                    random.randint(10000, 40000) if c_code < "4000" else random.randint(40000, 90000)
                )
                min_rank = rank_base + random.randint(-500, 500)
                min_score = score_for_rank(min_rank, year, category)
                max_score = min_score + random.uniform(5, 30)

                tl = ToudangLine(
                    year=year, province_id=province_id,
                    college_id=college.id, batch_id=batch.id,
                    student_category=category,
                    min_score=round(min_score, 1),
                    min_rank=min_rank,
                    max_score=round(max_score, 1),
                )
                session.add(tl)
                toudang_count += 1

        # ── 征集志愿 (部分高校部分专业) ──
        for c_code, college in college_map.items():
            if random.random() > 0.2:
                continue
            for m_code, major in major_map.items():
                if random.random() > 0.3:
                    continue
                category = "理工" if major.category == "理工类" else "文史"
                batch = batch_cache.get("本科批B段" if year >= 2025 else random.choice(["一本", "二本"]))
                if not batch:
                    continue
                sr = SupplementaryRecruitment(
                    year=year, province_id=province_id,
                    college_id=college.id, major_id=major.id,
                    batch_id=batch.id, student_category=category,
                    round_number=1, vacancy_count=random.randint(1, 5),
                    score_requirement=round(500 + random.uniform(-20, 30), 1),
                    announcement_date=datetime(year, 7, random.randint(15, 30)),
                    source_url="模拟数据",
                )
                session.add(sr)
                supp_count += 1

        session.commit()
        print(f"{year} 年: 招生计划 {plan_count} 条, 投档线 {toudang_count} 条, "
              f"专业线 {major_score_count} 条, 征集志愿 {supp_count} 条")

    session.close()
    print("\n数据生成完成!")


if __name__ == "__main__":
    generate_data()
