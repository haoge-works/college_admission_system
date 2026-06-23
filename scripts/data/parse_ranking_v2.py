"""
Clean version: parse college_ranking.md and populate description/featured_majors.
"""
import re, sys
sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, College

db = SessionLocal()
colleges = {c.name: c for c in db.query(College).all()}

def find_col(name):
    name = name.strip().strip('*').strip()
    if name in colleges:
        return colleges[name]
    for cn, c in colleges.items():
        if name in cn or cn in name:
            return c
    return None

with open(r'data\uploads\college_ranking.md', 'r', encoding='utf-8') as f:
    md = f.read()

# ── Step 1: Reset description & featured_majors for key colleges ──
# (Keep data only from the province tables and specialty categories)
db.query(College).update({College.description: None, College.featured_majors: None})
db.commit()

# ── Step 2: Province tables ──
# Headers like: ### 云南省高校, ### 北京市高校, ### 浙江省重点建设高校
# | 院校 | 层次 | 特色 |
sections = re.split(r'\n(?=### )', md)
for sec in sections:
    lines = sec.strip().split('\n')
    hdr = lines[0].replace('### ', '').strip()
    if not ('高校' in hdr or '重点' in hdr):
        continue
    # Find table
    ti = None
    for i, l in enumerate(lines):
        if l.startswith('|') and '院校' in l and '层次' in l:
            ti = i
            break
    if ti is None:
        continue
    for l in lines[ti+2:]:
        l = l.strip()
        if not l.startswith('|'):
            continue
        cols = [c.strip().strip('*') for c in l.split('|') if c.strip()]
        if len(cols) < 2:
            continue
        name = cols[0].strip('*').strip()
        level = cols[1].strip('*').strip() if len(cols) > 1 else ''
        desc = cols[2].strip('*').strip() if len(cols) > 2 else ''
        col = find_col(name)
        if col:
            col.description = desc
            col.featured_majors = level

updated_tables = sum(1 for c in db.query(College).all() if c.description)
print(f'Province tables: {updated_tables} colleges updated')

# ── Step 3: Specialty categories (法学强校, 师范强校, 财经强校, 医学强校) ──
# | 层次 | 院校 | 说明 |
categories = {'法学强校': '法学', '师范强校': '师范', '财经强校': '财经', '医学强校': '医学'}
for cat_full, cat_short in categories.items():
    m = re.search(rf'### {cat_full}.*?(?=\n### |\n## |\Z)', md, re.DOTALL)
    if not m:
        continue
    for l in m.group().split('\n'):
        if not l.strip().startswith('|'):
            continue
        cols = [c.strip().strip('*') for c in l.strip().split('|') if c.strip()]
        if len(cols) < 2:
            continue
        tier = cols[0].replace('🥇', '顶尖').replace('🥈', '上等').replace('🥉', '中等').strip()
        names_str = cols[1]
        note = cols[2].strip() if len(cols) > 2 else ''
        names = re.split(r'[、，,/]', names_str)
        for n in names:
            n = n.strip().strip('*').strip()
            if not n or len(n) < 2:
                continue
            col = find_col(n)
            if col:
                tag = f'{cat_short}类{tier}' if tier else cat_short
                existing = col.description or ''
                tag_str = f'【{tag}】{note}' if note else f'【{tag}】'
                if tag_str not in existing:
                    col.description = (existing + '；' + tag_str) if existing else tag_str

# ── Step 4: Employment data ──
# Section: ### 某某招聘/目标院校
emp_config = [
    ('华为', '华为校招'),
    ('互联网大厂', '互联网大厂'),
    ('公务员/选调生', '公务员/选调'),
    ('国家电网', '国家电网'),
    ('铁路系统', '铁路系统'),
    ('烟草行业', '烟草行业'),
    ('交通系统', '交通系统'),
    ('民航系统', '民航系统'),
    ('邮政系统', '邮政系统'),
    ('银行系统', '银行系统'),
]
for kw, tag in emp_config:
    p = re.compile(rf'### .*{re.escape(kw)}.*?\n(.*?)(?=\n### |\n## |\Z)', re.DOTALL)
    m = p.search(md)
    if not m:
        continue
    for l in m.group(1).split('\n'):
        l = l.strip()
        if not (l.startswith('-') or l.startswith('*')):
            continue
        names = re.findall(r'[\u4e00-\u9fff（）()]{2,20}', l)
        for n in names:
            n = n.strip()
            if not n or len(n) < 2:
                continue
            col = find_col(n)
            if col:
                existing = col.featured_majors or ''
                if tag not in existing:
                    parts = [p for p in (existing.split('；') if existing else []) if p.strip()]
                    if tag not in parts:
                        parts.append(tag)
                    col.featured_majors = '；'.join(parts)

# ── Step 5: 985 ranking ──
current_tier = ''
for l in md.split('\n'):
    l = l.strip()
    if not l.startswith('|'):
        continue
    cols = [c.strip() for c in l.split('|') if c.strip()]
    if len(cols) < 2:
        continue
    tier_text = cols[0].replace('🥇', '').replace('🥈', '').replace('🥉', '').strip()
    if tier_text in ('顶尖', '上等', '中等', '中下'):
        current_tier = tier_text
    if current_tier and '院校' not in l and '层次' not in l:
        names = re.split(r'[、，,]', cols[-1])
        for n in names:
            n = n.strip().strip('*')
            if not n:
                continue
            col = find_col(n)
            if col:
                tag = f'985{current_tier}'
                existing = col.description or ''
                if tag not in existing:
                    col.description = (existing + '；' + tag) if existing else tag

# ── Step 6: Manual fix Yunnan colleges not in province table ──
# These are in the DB but not in the markdown tables
manual = {
    '曲靖师范学院': ('师范类', '师范'),
    '玉溪师范学院': ('师范类', '师范'),
    '楚雄师范学院': ('师范类', '师范'),
    '云南警官学院': ('政法类', '政法'),
    '文山学院': ('综合类', '师范'),
    '昭通学院': ('综合类', '师范'),
    '保山学院': ('综合类', '师范'),
    '红河学院': ('综合类', '师范'),
    '普洱学院': ('综合类', '师范'),
    '滇西应用技术大学': ('应用技术类', '理工'),
    '滇西科技师范学院': ('师范类', '师范'),
    '昆明文理学院': ('综合类', '师范'),
    '丽江文化旅游学院': ('综合类', '文科'),
    '云南经济管理学院': ('财经管理类', '财经'),
    '云南大学滇池学院': ('综合类', '综合'),
}
for name, (desc, level) in manual.items():
    col = find_col(name)
    if col and not col.description:
        col.description = desc

db.commit()

# ── Final stats ──
total = db.query(College).count()
with_desc = db.query(College).filter(College.description.isnot(None)).count()
with_major = db.query(College).filter(College.featured_majors.isnot(None)).count()
print(f'\nFinal: {total} total, {with_desc} with description, {with_major} with featured_majors')

# Sample
print('\n=== Samples ===')
for c in db.query(College).filter(College.description.isnot(None)).limit(8):
    print(f'  {c.name}: {c.description[:100]}')
    print(f'    Level: {c.featured_majors}')

db.close()
