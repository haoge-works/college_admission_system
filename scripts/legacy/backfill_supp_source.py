"""Backfill source_url for supplementary_recruitments and update import script"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from backend.models.schemas import SessionLocal, SupplementaryRecruitment

db = SessionLocal()

# Generate source_url from file paths
# supp records don't have source_url - let's figure out which file they came from
# We need to map round + year + category back to filenames
base_24 = r'E:\高考数据收集\2024年高考数据收�?
base_25 = r'E:\高考数据收集\2025年高考数据收�?

import re

def tag_for_file(fname):
    """Generate a source_url tag from a filename"""
    tag = fname.replace('.pdf', '')
    return tag

# Build a mapping: (year, round, category_from_filename) -> source_tag
file_map = {}
for base_dir, year in [(base_24, 2024), (base_25, 2025)]:
    if not os.path.exists(base_dir):
        continue
    for f in os.listdir(base_dir):
        if not f.endswith('.pdf') or '征集志愿' not in f:
            continue
        tag = tag_for_file(f)
        # Extract round
        m = re.search(r'�?[一二三四五六七八九十]+)�?, f)
        rnd = 0
        num_map = {'一':1,'�?:2,'�?:3,'�?:4,'�?:5,'�?:6,'�?:7,'�?:8,'�?:9,'�?:10}
        if m:
            rnd = num_map.get(m.group(1), 0)
        if '首轮' in f:
            rnd = 1
        
        # Extract category from filename
        cat_match = re.search(r'[�?]([^�?]+)[�?]', f)
        cat_from_file = cat_match.group(1) if cat_match else ''
        
        key = (year, rnd, cat_from_file)
        file_map[key] = tag

# Update records
updated = 0
all_records = db.query(SupplementaryRecruitment).all()
for rec in all_records:
    if rec.source_url:
        continue  # already has source_url
    # Determine best file match
    # Try: exact match (year, round, category)
    possible = []
    for (yr, rnd, cat), tag in file_map.items():
        if yr != rec.year:
            continue
        if rnd != 0 and rnd != rec.round_number:
            continue
        score = 0
        if rnd == rec.round_number:
            score += 2
        # Check category match
        cat_clean = (rec.student_category or '').strip()
        if cat_clean == '文史' and '文史' in cat:
            score += 1
        elif cat_clean == '理工' and '理工' in cat:
            score += 1
        elif cat_clean == '艺术' and '艺术' in cat:
            score += 1
        elif '三校' in cat and '三校' in cat_clean:
            score += 1
        elif not cat:
            score += 0.5  # generic file
        possible.append((score, tag))
    
    if possible:
        best = max(possible, key=lambda x: x[0])
        if best[0] >= 1:
            rec.source_url = '征集_' + best[1]
            updated += 1

db.commit()
print(f'Updated {updated} records with source_url')
db.close()

