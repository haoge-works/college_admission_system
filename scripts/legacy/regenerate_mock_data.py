"""
Regenerate ALL mock data with proper tier-based ranking.
WARNING: This script DELETES all data in 4 tables. Aborts if real data detected.
"""
import csv, sys, random, math
from collections import defaultdict

sys.path.insert(0, '.')
from backend.models.schemas import (
    SessionLocal, College, Major, Province, Batch,
    EnrollmentPlan, ToudangLine, MajorScoreLine, SupplementaryRecruitment
)

# ── SAFETY GUARD: abort if real data exists ──
db = SessionLocal()
for tbl, marker in [(ToudangLine, '日报_'), (SupplementaryRecruitment, '征集_'), (EnrollmentPlan, '日报_汇总')]:
    real = db.query(tbl).filter(tbl.source_url.like(marker + '%')).count()
    if real > 0:
        print(f"ABORT: {tbl.__tablename__} has {real} real records (source_url starts with '{marker}').")
        print("This script would delete ALL data. Remove real data manually first.")
        db.close()
        exit(1)
db.close()

# Re-open within session context
from backend.models.schemas import SessionLocal
db = SessionLocal()

# Clear all dependent data
for t in [MajorScoreLine, SupplementaryRecruitment, EnrollmentPlan, ToudangLine]:
    db.query(t).delete()
db.commit()
print('Cleared all dependent data')

yn = db.query(Province).filter_by(name='云南省').first()
pid = yn.id
batches = {b.name: b for b in db.query(Batch).all()}
all_colleges = {c.id: c for c in db.query(College).all()}
all_majors = {m.id: m for m in db.query(Major).all()}

# ── College tier classification ──
def classify_tier(college):
    lv = (college.level or '').lower()
    name = college.name
    nature = college.nature or ''
    if '顶尖' in lv or name in ('清华大学', '北京大学'):
        return 1  # 顶尖985
    if '985' in lv and ('上等' in lv or '中等' in lv):
        return 2  # 上等/中等985
    if '985' in lv:
        return 3  # 普通985
    if '211' in lv and '双一流' in lv:
        return 4  # 211双一流
    if '211' in lv or name in ('中国科学院大学', '北京协和医学院'):
        return 5  # 211
    if '双一流' in lv:
        return 6  # 双一流非211
    if '省重点' in lv:
        return 7  # 省重点
    if '民办' in nature or '中外' in nature or '0' in nature:
        return 10 if '职业' in name else 9  # 民办/独立学院
    if '职业' in name or '专科' in name or '高等' in name:
        return 8  # 专科/职业
    return 7  # 普通公办

# ── Rank model for Yunnan 理工 (2024基准) ──
# 理工: ~180k考生, 文史: ~80k考生
# 清北线 ~690分, rank ~80
# 华五线 ~670分, rank ~300
# 中等985 ~640分, rank ~3000
# 普通985 ~615分, rank ~8000
# 211 ~585分, rank ~18000
# 双一流 ~560分, rank ~30000
# 省重点 ~530分, rank ~45000
# 普通公办 ~480分, rank ~75000
# 民办 ~440分, rank ~100000
# 专科 ~350分, rank ~150000

TIER_RANK_MEAN = {
    1: 80,      # 顶尖985
    2: 2000,    # 985上等/中等  
    3: 7000,    # 普通985
    4: 12000,   # 211双一流
    5: 20000,   # 211
    6: 30000,   # 双一流
    7: 48000,   # 省重点
    8: 70000,   # 普通
    9: 90000,   # 民办
    10: 120000, # 职业院校
}

# Year adjustment: ranks get slightly tighter each year (competition)
YEAR_RANK_FACTOR = {2023: 1.05, 2024: 1.0, 2025: 0.95}

# Category: 文史 ranks are ~0.35x 理工 ranks (fewer文科考生)
# But 文史 scores are HIGHER at the same rank position
CATEGORY_FACTOR = {'理工': 1.0, '文史': 0.35}

def rank_to_score(rank, year, category):
    """Convert rank to a realistic Yunnan gaokao score."""
    # Base score model: piecewise linear in log(rank)
    yr = YEAR_RANK_FACTOR.get(year, 1.0)
    adj_rank = rank * yr
    
    if category == '文史':
        # 文史 curve: higher scores at same rank, smaller pool
        if adj_rank < 100:    return 680 + random.uniform(-3, 3)
        if adj_rank < 500:    return 660 + random.uniform(-4, 4)
        if adj_rank < 2000:   return 640 + random.uniform(-5, 5)
        if adj_rank < 5000:   return 615 + random.uniform(-6, 6)
        if adj_rank < 12000:  return 590 + random.uniform(-7, 7)
        if adj_rank < 25000:  return 565 + random.uniform(-8, 8)
        if adj_rank < 40000:  return 540 + random.uniform(-8, 8)
        if adj_rank < 60000:  return 515 + random.uniform(-10, 10)
        if adj_rank < 85000:  return 490 + random.uniform(-10, 10)
        if adj_rank < 110000: return 460 + random.uniform(-12, 12)
        return 420 + random.uniform(-15, 15)
    else:
        # 理工
        if adj_rank < 100:    return 690 + random.uniform(-3, 3)
        if adj_rank < 500:    return 670 + random.uniform(-4, 4)
        if adj_rank < 2000:   return 645 + random.uniform(-5, 5)
        if adj_rank < 5000:   return 620 + random.uniform(-6, 6)
        if adj_rank < 12000:  return 590 + random.uniform(-7, 7)
        if adj_rank < 25000:  return 560 + random.uniform(-8, 8)
        if adj_rank < 40000:  return 530 + random.uniform(-8, 8)
        if adj_rank < 60000:  return 500 + random.uniform(-10, 10)
        if adj_rank < 85000:  return 470 + random.uniform(-10, 10)
        if adj_rank < 110000: return 440 + random.uniform(-12, 12)
        return 390 + random.uniform(-15, 15)

# ── College type → major category mapping ──
# Which major categories a college type typically offers
COLLEGE_TYPE_MAJORS = {
    '综合': ('全部', 0.7),  # 70% of all majors
    '理工': ('理工类', 0.6),  # 60% 理工类
    '农林': ('理工类', 0.5),  # 50% 理工/农学
    '医药': ('医药', 0.5),   # 50% 医药
    '师范': ('师范', 0.5),   # 50% 师范/文史
    '财经': ('财经', 0.5),   # 50% 财经
    '政法': ('文史类', 0.5),  # 50% 文史/政法
    '语言': ('文史类', 0.5),
    '民族': ('文史类', 0.4),
    '艺术': ('艺术', 0.6),   # 60% 艺术
    '体育': ('体育', 0.6),
}

# For determining category of a major in enrollment plans
SCIENCE_MAJORS = {'理学', '工学', '医学', '农学', '交叉学科'}
ARTS_MAJORS = {'文史', '文学', '历史', '哲学', '法学', '教育学', '经济学', '管理学', '艺术学'}

def is_li_major(major):
    """理工类 major?"""
    if major.category in ('理工类', '工学', '理学', '医学', '农学'):
        return True
    if major.discipline in SCIENCE_MAJORS:
        return True
    return False

def is_arts_major_friendly(major):
    """文史类 major?"""
    if major.category == '文史类':
        return True
    if major.discipline in ARTS_MAJORS:
        return True
    return False

# ── Classify colleges by type ──
# We read the CSV for type info
college_type_map = {}
with open(r'data\uploads\colleges.csv', 'r', encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        cid = row['college_id'].strip()
        ctype = row['type'].strip()
        college_type_map[cid] = ctype

def get_college_type(college):
    t = college_type_map.get(college.code, '')
    if t:
        return t
    # Guess from name
    name = college.name
    if '师范' in name: return '师范'
    if '理工' in name or '科技' in name or '工程' in name or '工业' in name or '交通' in name or '电力' in name:
        return '理工'
    if '财经' in name or '工商' in name or '经贸' in name or '金融' in name:
        return '财经'
    if '农业' in name or '林业' in name or '海洋' in name:
        return '农林'
    if '医学' in name or '医药' in name or '医科' in name:
        return '医药'
    if '政法' in name or '公安' in name or '警察' in name or '司法' in name:
        return '政法'
    if '民族' in name:
        return '民族'
    if '外语' in name or '语言' in name:
        return '语言'
    if '艺术' in name or '音乐' in name or '美术' in name or '戏剧' in name or '传媒' in name:
        return '艺术'
    if '体育' in name:
        return '体育'
    if '职业' in name or '专科' in name or '高等' in name:
        return '理工'
    if '学院' in name:
        return '综合'
    return '综合'

# Is a college Yunnan-local? (code starts with 1067x, 1068x, 1069x, 1139x, 11556, etc.)
def is_yn_local(college):
    code = college.code
    if code.startswith('1067') or code.startswith('1068') or code.startswith('1069'):
        return True
    if code in ('11390', '11391', '11392', '11393', '11556', '14090', '14091'):
        return True
    return False

# ──────────────────────────────────────────
# STEP 1: Generate enrollment plans
# ──────────────────────────────────────────
print('\n=== Generating Enrollment Plans ===')
total_plans = 0
college_majors_cache = {}  # college_id -> list of major_ids

for cid, college in all_colleges.items():
    ctype = get_college_type(college)
    local = is_yn_local(college)
    tier = classify_tier(college)
    
    # Determine which majors this college offers
    # Top colleges offer more diverse majors; specialized colleges offer fewer
    offered = []
    for mid, major in all_majors.items():
        # Basic matching by college type
        if ctype == '理工':
            if is_li_major(major) and random.random() < 0.45:
                offered.append(mid)
        elif ctype == '综合':
            if random.random() < 0.35:
                offered.append(mid)
        elif ctype == '师范':
            if is_arts_major_friendly(major) and random.random() < 0.35:
                offered.append(mid)
            elif is_li_major(major) and random.random() < 0.15:
                offered.append(mid)
        elif ctype == '财经':
            if major.discipline in ('经济学', '管理学', '法学', '文学') and random.random() < 0.4:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '医药':
            if major.discipline in ('医学', '药学', '理学', '工学') and random.random() < 0.4:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '农林':
            if major.discipline in ('农学', '林学', '理学', '工学') and random.random() < 0.4:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '政法':
            if major.discipline in ('法学', '政治学', '社会学', '文学') and random.random() < 0.4:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '语言':
            if major.discipline in ('文学', '语言学', '教育学') and random.random() < 0.4:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '民族':
            if major.discipline in ('民族学', '文学', '法学', '历史') and random.random() < 0.3:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '艺术':
            if major.discipline in ('艺术学', '文学') and random.random() < 0.4:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        elif ctype == '体育':
            if major.discipline in ('体育', '教育学') and random.random() < 0.3:
                offered.append(mid)
            elif random.random() < 0.1:
                offered.append(mid)
        else:
            if random.random() < 0.2:
                offered.append(mid)
    
    # Ensure at least some majors
    if not offered:
        offered = [mid for mid in list(all_majors.keys())[:20]]
    
    # Top-tier colleges get more majors
    if tier <= 3 and len(offered) < 70:
        extra = random.sample(list(all_majors.keys()), min(70 - len(offered), 50))
        offered.extend(extra)
    elif tier <= 5 and len(offered) < 40:
        extra = random.sample(list(all_majors.keys()), min(40 - len(offered), 30))
        offered.extend(extra)
    
    offered = list(set(offered))
    college_majors_cache[cid] = offered
    
    # Special handling: for 艺术 majors, batch = 提前批
    # For others, determine batch by college tier
    
    for year in [2023, 2024, 2025]:
        for mid in offered:
            major = all_majors[mid]
            
            # Determine student_category: 理工 vs 文史
            if major.discipline in ('艺术学',):
                cats = ['艺术(不分文理)']
            elif is_li_major(major) and not is_arts_major_friendly(major):
                cats = ['理工']
            elif is_arts_major_friendly(major) and not is_li_major(major):
                cats = ['文史']
            else:
                # Some majors accept both
                cats = random.choice([['理工'], ['文史'], ['理工', '文史']])
            
            for cat in cats:
                # Determine batch
                if major.discipline in ('艺术学',):
                    batch_name = '提前批'
                elif year >= 2025:
                    batch_name = '本科批B段'
                elif tier <= 3:
                    batch_name = '一本' if random.random() < 0.95 else '提前批'
                elif tier <= 5:
                    batch_name = '一本' if random.random() < 0.85 else '二本'
                elif tier <= 6:
                    batch_name = '一本' if random.random() < 0.3 else '二本'
                elif tier <= 7:
                    batch_name = '一本' if random.random() < 0.15 else '二本'
                else:
                    batch_name = '二本' if random.random() < 0.6 else '专科'
                
                # Yunnan local colleges need more batch flexibility
                if year < 2025 and local and batch_name != '提前批':
                    batch_name = '一本' if random.random() < 0.5 else random.choice(['一本', '二本'])
                
                batch = batches.get(batch_name)
                if not batch:
                    continue
                
                planned = random.randint(3, 30) if local else random.randint(1, 8)
                tuition = random.choice([3400, 4000, 4500, 5000, 6000, 8000, 12000, 15000, 20000, 28000])
                
                ep = EnrollmentPlan(
                    year=year, province_id=pid, college_id=cid,
                    major_id=mid, batch_id=batch.id, student_category=cat,
                    planned_count=planned, tuition_fee=tuition, study_duration=4
                )
                db.add(ep)
                total_plans += 1
    
    if cid % 100 == 0:
        db.commit()
        print(f'  Progress: {cid}, {total_plans} plans')

db.commit()
print(f'Total enrollment plans: {total_plans}')

# ──────────────────────────────────────────
# STEP 2: Generate toudang lines
# ──────────────────────────────────────────
print('\n=== Generating Toudang Lines ===')
total_td = 0

for cid, college in all_colleges.items():
    tier = classify_tier(college)
    local = is_yn_local(college)
    base_rank_li = int(TIER_RANK_MEAN.get(tier, 50000) * random.uniform(0.6, 1.5))
    base_rank_li = max(30, min(180000, base_rank_li))
    base_rank_wen = int(base_rank_li * CATEGORY_FACTOR['文史'])
    
    for year in [2023, 2024, 2025]:
        batch_names = ['提前批', '本科批B段'] if year >= 2025 else ['提前批', '一本', '二本']
        for batch_name in batch_names:
            batch = batches.get(batch_name)
            if not batch:
                continue
            
            # Adjust rank by batch and year
            rank_li = base_rank_li
            rank_wen = base_rank_wen
            if batch_name == '提前批':
                rank_li = int(rank_li * 0.7)
                rank_wen = int(rank_wen * 0.7)
            elif batch_name == '二本':
                rank_li = int(rank_li * 1.8)
                rank_wen = int(rank_wen * 1.8)
            
            # Skip if rank is too extreme
            if rank_li > 180000 or rank_wen > 100000:
                if random.random() > 0.2:
                    continue
            
            for cat, rank in [('理工', rank_li), ('文史', rank_wen)]:
                min_rank = max(1, rank + random.randint(-int(rank*0.3), int(rank*0.3)))
                min_score = rank_to_score(min_rank, year, cat)
                max_score = min(min_score + random.uniform(5, 25), 750)
                avg_score = (min_score + max_score) / 2 + random.uniform(-2, 2)
                
                tl = ToudangLine(
                    year=year, province_id=pid, college_id=cid,
                    batch_id=batch.id, student_category=cat,
                    min_score=round(min_score, 1), min_rank=min_rank,
                    max_score=round(max_score, 1), avg_score=round(avg_score, 1)
                )
                db.add(tl)
                total_td += 1

db.commit()
print(f'Total toudang lines: {total_td}')

# ──────────────────────────────────────────
# STEP 3: Generate major score lines
# ──────────────────────────────────────────
print('\n=== Generating Major Score Lines ===')
total_ms = 0

for cid, college in all_colleges.items():
    tier = classify_tier(college)
    base_rank = TIER_RANK_MEAN.get(tier, 50000)
    
    for year in [2023, 2024, 2025]:
        offered = college_majors_cache.get(cid, [])
        for mid in offered:
            major = all_majors[mid]
            
            if random.random() < 0.2:
                continue
                
            # Determine category
            if is_li_major(major) and not is_arts_major_friendly(major):
                cat = '理工'
            elif is_arts_major_friendly(major) and not is_li_major(major):
                cat = '文史'
            else:
                cat = random.choice(['理工', '文史'])
            
            batch_name = '一本' if tier <= 6 else '二本'
            batch = batches.get(batch_name)
            if not batch:
                continue
            
            # Rank varies by major popularity
            major_rank = base_rank * random.uniform(0.6, 1.8)
            # Hot majors (计算机, 金融, etc.) have lower rank
            if major.name in ('计算机科学与技术', '软件工程', '金融学', '临床医学', '口腔医学', '人工智能', '数据科学'):
                major_rank *= 0.5
            elif major.discipline in ('哲学', '历史学', '社会学'):
                major_rank *= 1.3
            
            min_rank = max(1, int(major_rank + random.randint(-int(major_rank*0.2), int(major_rank*0.2))))
            min_score = rank_to_score(min_rank, year, cat)
            max_score = min(min_score + random.uniform(3, 15), 750)
            avg_score = (min_score + max_score) / 2 + random.uniform(-1, 2)
            enroll_cnt = random.randint(1, 8)
            
            ms = MajorScoreLine(
                year=year, province_id=pid, college_id=cid, major_id=mid,
                batch_id=batch.id, student_category=cat,
                min_score=round(min_score, 1), min_rank=min_rank,
                max_score=round(max_score, 1), avg_score=round(avg_score, 1),
                enrollment_count=enroll_cnt
            )
            db.add(ms)
            total_ms += 1

db.commit()
print(f'Total major score lines: {total_ms}')

# ──────────────────────────────────────────
# STEP 4: Generate supplementary
# ──────────────────────────────────────────
print('\n=== Generating Supplementary Data ===')
total_sup = 0

for cid, college in all_colleges.items():
    if random.random() > 0.15:
        continue
    offered = college_majors_cache.get(cid, [])
    if not offered:
        continue
    
    for year in [2024, 2025]:
        for mid in random.sample(offered, min(len(offered), random.randint(1, 5))):
            major = all_majors[mid]
            cat = '理工' if is_li_major(major) else '文史'
            batch_name = '本科批B段' if year >= 2025 else random.choice(['一本', '二本'])
            batch = batches.get(batch_name)
            if not batch:
                continue
            
            sup = SupplementaryRecruitment(
                year=year, province_id=pid, college_id=cid, major_id=mid,
                batch_id=batch.id, student_category=cat,
                round_number=random.randint(1, 3), vacancy_count=random.randint(1, 10),
                source_url="模拟数据",
            )
            db.add(sup)
            total_sup += 1

db.commit()
print(f'Total supplementary: {total_sup}')

db.close()

print('\n=== DONE ===')
print(f'Enrollment plans: {total_plans}')
print(f'Toudang lines: {total_td}')
print(f'Major score lines: {total_ms}')
print(f'Supplementary: {total_sup}')
