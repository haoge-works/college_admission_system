"""
Parse college_ranking.md and populate description/featured_majors for colleges.
"""
import re
import sys
sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, College

db = SessionLocal()

# ── 1. Build name→college lookup ──
all_colleges = {c.name: c for c in db.query(College).all()}

def find_college(name):
    """Find college by name, handling slight variations."""
    name = name.strip().strip('*').strip()
    if name in all_colleges:
        return all_colleges[name]
    # Try partial match
    for cn, c in all_colleges.items():
        if name in cn or cn in name:
            return c
    return None

# ── 2. Parse province tables ──
# Pattern: ## 某省高校 section with table: | 院校 | 层次 | 特色 |
province_data = {}  # name -> {level, description}

with open(r'data\uploads\college_ranking.md', 'r', encoding='utf-8') as f:
    md = f.read()

# Split by sections
sections = re.split(r'^### ', md, flags=re.MULTILINE)

for section in sections:
    lines = section.strip().split('\n')
    header = lines[0].strip()  # e.g. "云南省高校"
    
    # Province college tables have format: | 院校 | 层次 | 特色 |
    if not header.endswith('高校'):
        continue
    
    # Check if this section has the expected table
    table_start = None
    for i, line in enumerate(lines):
        if line.startswith('|') and '院校' in line and '层次' in line and '特色' in line:
            table_start = i
            break
    
    if table_start is None:
        continue
    
    # Find table data rows (skip header, separator, then data)
    data_rows = []
    for line in lines[table_start+2:]:
        line = line.strip()
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.split('|')]
        cols = [c for c in cols if c]
        if len(cols) >= 3:
            name = cols[0].strip('*').strip()
            level = cols[1].strip('*').strip()
            desc = '|'.join(cols[2:]).strip('*').strip()
            if name:
                data_rows.append((name, level, desc))
    
    for name, level, desc in data_rows:
        col = find_college(name)
        if col:
            province_data[name] = {'level': level, 'description': desc}
            existing_desc = col.description or ''
            existing_majors = col.featured_majors or ''
            # Update description if not set
            if not existing_desc:
                col.description = desc
            else:
                col.description = existing_desc + '；' + desc if desc not in existing_desc else existing_desc
            
            # Try to extract featured majors from description
            # Look for "XX/XX" patterns that indicate featured disciplines
            major_match = re.findall(r'[\u4e00-\u9fff]{2,10}[/\u3001][\u4e00-\u9fff]{2,10}', desc)
            if major_match:
                featured = '、'.join(major_match)
                if featured and (not existing_majors or featured not in existing_majors):
                    col.featured_majors = (existing_majors + '；' + featured) if existing_majors else featured

print(f'Updated {len(province_data)} colleges from province tables.')

# ── 3. Parse special category tables (法学强校, 师范强校, etc.) ──
# These have format: | 层次 | 院校 | 说明 |
categories = ['法学强校', '师范强校', '财经强校', '医学强校']
category_data = {}  # name -> list of (category, tier, note)

for cat in categories:
    pattern = rf'### {cat}.*?(?=### |## |$)'
    match = re.search(pattern, md, re.DOTALL)
    if not match:
        continue
    block = match.group()
    lines = block.split('\n')
    for line in lines:
        line = line.strip()
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.split('|')]
        cols = [c for c in cols if c]
        if len(cols) >= 3:
            tier = cols[0].strip('*').strip()
            names_str = cols[1]
            note = cols[2].strip('*').strip() if len(cols) > 2 else ''
            # Split multiple names separated by 、
            names = re.split(r'[、,，/]', names_str)
            for n in names:
                n = n.strip().strip('*')
                if n:
                    if n not in category_data:
                        category_data[n] = []
                    category_data[n].append((cat, tier, note))

count_cat = 0
for name, entries in category_data.items():
    col = find_college(name)
    if col:
        cats = [e[0] for e in entries]
        notes = [e[2] for e in entries]
        cat_str = '、'.join(cats)
        note_str = '；'.join(set(notes))
        existing_desc = col.description or ''
        cat_desc = f'{cat_str}：{note_str}' if note_str else cat_str
        if existing_desc and cat_desc not in existing_desc:
            col.description = existing_desc + '；' + cat_desc
        elif not existing_desc:
            col.description = cat_desc
        count_cat += 1

print(f'Updated {count_cat} colleges from specialty categories.')

# ── 4. Parse city recommendations ──
# Tables with: | 城市 | 冲刺档 | 稳妥档 | 保底档 |
city_tables = re.findall(r'### .*?院校推荐.*?\n(.*?)(?=\n### |\n## |\Z)', md, re.DOTALL)
city_data = {}  # name -> city

for tbl in city_tables:
    lines = tbl.strip().split('\n')
    for line in lines:
        line = line.strip()
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.split('|')]
        cols = [c for c in cols if c]
        if len(cols) < 2:
            continue
        city = cols[0]
        for cell in cols[1:]:
            names = re.split(r'[/,，/、]', cell)
            for n in names:
                n = n.strip().strip('*').strip()
                if n and len(n) > 1 and '—' not in n:
                    if n not in city_data:
                        city_data[n] = []
                    city_data[n].append(city)

# ── 5. Parse employment sections ──
# Huawei, BAT, etc.
# Format: ### 某某招聘目标院校
# - 层次：学校名、学校名

emp_sections = re.findall(r'### (.*?招聘目标.*?)\n(.*?)(?=\n### |\n## |\Z)', md, re.DOTALL)
emp_data = {}  # name -> list of categories

for sec_name, block in emp_sections:
    category = sec_name.replace('招聘目的', '').replace('目标', '').strip()
    lines = block.strip().split('\n')
    for line in lines:
        line = line.strip()
        if line.startswith('-') or line.startswith('*'):
            # Extract school names
            names = re.findall(r'[\u4e00-\u9fff（）()]{2,20}', line)
            for n in names:
                n = n.strip()
                if n and len(n) > 1:
                    if n not in emp_data:
                        emp_data[n] = []
                    emp_data[n].append(category)

# Also parse sections without 目的 in title 
emp_titles = [
    (r'### 互联网大厂.*?\n', '互联网大厂'),
    (r'### 公务员/选调生.*?\n', '公务员/选调生'),
    (r'### 国家电网.*?\n', '国家电网'),
    (r'### 铁路系统.*?\n', '铁路系统'),
    (r'### 烟草行业.*?\n', '烟草行业'),
    (r'### 交通系统.*?\n', '交通系统'),
    (r'### 民航系统.*?\n', '民航系统'),
    (r'### 邮政系统.*?\n', '邮政系统'),
    (r'### 银行系统.*?\n', '银行系统'),
]

for title_pat, cat_name in emp_titles:
    match = re.search(title_pat + r'(.*?)(?=\n### |\n## |\Z)', md, re.DOTALL)
    if not match:
        continue
    block = match.group()
    lines = block.split('\n')
    for line in lines:
        line = line.strip()
        if line.startswith('-') or line.startswith('*'):
            names = re.findall(r'[\u4e00-\u9fff（）()]{2,20}', line)
            for n in names:
                n = n.strip()
                if n and len(n) > 1:
                    if n not in emp_data:
                        emp_data[n] = []
                    emp_data[n].append(cat_name)

count_emp = 0
for name, cats in emp_data.items():
    col = find_college(name)
    if col:
        emp_str = '；'.join(set(c for c in cats if c))
        existing_majors = col.featured_majors or ''
        if emp_str and emp_str not in existing_majors:
            col.featured_majors = (existing_majors + '；' + emp_str) if existing_majors else emp_str
        count_emp += 1

print(f'Updated {count_emp} colleges from employment data.')

# ── 6. Update 985 tiers ──
# Parse the 985 ranking table
current_tier = ''
for line in md.split('\n'):
    line = line.strip()
    if line.startswith('|') and '🥇' in line and '院校' not in line:
        cols = [c.strip() for c in line.split('|')]
        cols = [c for c in cols if c]
        if len(cols) >= 2:
            tier_info = cols[0].replace('🥇', '').replace('🥈', '').replace('🥉', '').strip()
            if tier_info in ('顶尖', '上等', '中等', '中下'):
                current_tier = tier_info
            names_str = cols[1]
            names = re.split(r'[、，,]', names_str)
            for n in names:
                n = n.strip().strip('*')
                if n:
                    col = find_college(n)
                    if col:
                        existing_desc = col.description or ''
                        tier_desc = f'985{current_tier}'
                        if tier_desc not in existing_desc:
                            col.description = (existing_desc + '；' + tier_desc) if existing_desc else tier_desc

print('Updated 985 rankings.')

# ── 7. Clean up descriptions ──
# Remove duplicate info, normalize
db.commit()

# Print summary
updated = sum(1 for c in db.query(College).all() if c.description)
with_majors = sum(1 for c in db.query(College).all() if c.featured_majors)
print(f'\nSummary:')
print(f'  Colleges with description: {updated}/{len(all_colleges)}')
print(f'  Colleges with featured_majors: {with_majors}/{len(all_colleges)}')

db.close()
