"""Import 西南林业大学 2023 年 文史 录取数据 from screenshot PDF via OCR.

Pipeline: pdfplumber → 300dpi PNG → paddleocr → row grouping → major matching → import.
"""
import json, sys, os, subprocess, difflib
from datetime import datetime

# ── Paths ──
PROJECT = os.path.dirname(os.path.abspath(__file__))
for _ in range(2):
    PROJECT = os.path.dirname(PROJECT)
sys.path.insert(0, PROJECT)

PDF_PATH = os.path.normpath(r'E:\college_admission_system\college_admission_system\data\daily_reports\西南林业大学\screencapture-zb-swfu-edu-cn-lnfs-htm-2026-06-02-21_23_29.pdf')
TEMP_DIR = os.path.join(os.environ.get('TEMP', 'C:/Temp'), '')
OCR_PYTHON = os.path.join(PROJECT, 'scripts', 'ocr_env', 'Scripts', 'python.exe')

YEAR = 2023
PROVINCE_NAME = '云南'
CATEGORY = '文史'
COLLEGE_NAME = '西南林业大学'
SOURCE_URL = '截图_zsb.swfu.edu.cn'

# ── Column x-ranges at 300dpi (from OCR analysis) ──
COL_X = {
    'province': (870, 950),
    'category': (1130, 1300),
    'year':     (1350, 1480),
    'major':    (1630, 1800),
    'max_score':(1960, 2120),
    'min_score':(2240, 2360),
}

# ── Step 1: Render pages ──
print('Step 1: Render PDF to 300dpi PNG...')
import pdfplumber
x = pdfplumber.open(PDF_PATH)
for p in range(len(x.pages)):
    f = os.path.join(TEMP_DIR, f'swfu23_p{p}.png')
    x.pages[p].to_image(resolution=300).save(f)
    print(f'  Page {p} saved ({x.pages[p].width:.0f}x{x.pages[p].height:.0f})')
x.close()

# ── Step 2: OCR via paddleocr (subprocess) ──
print('Step 2: OCR images with paddleocr...')
runner_code = r'''
import numpy as np, json, sys, os
from PIL import Image, ImageEnhance
from paddleocr import PaddleOCR
ocr = PaddleOCR(use_angle_cls=False, lang='ch', show_log=False)
for p in range(3):
    path = os.path.join(sys.argv[1], f'swfu23_p{p}.png')
    img = Image.open(path).convert('L')
    img = ImageEnhance.Contrast(img).enhance(2.0)
    img = ImageEnhance.Sharpness(img).enhance(3.0)
    res = ocr.ocr(np.array(img), cls=False)
    blocks = []
    for r in (res[0] or []):
        blocks.append({
            'text': r[1][0], 'conf': round(r[1][1], 3),
            'cx': round((r[0][0][0] + r[0][2][0]) / 2),
            'cy': round((r[0][0][1] + r[0][2][1]) / 2),
        })
    json.dump(blocks, open(os.path.join(sys.argv[1], f'swfu23_p{p}_ocr.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'Page {p}: {len(blocks)} blocks')
'''
runner_path = os.path.join(TEMP_DIR, 'ocr_runner.py')
with open(runner_path, 'w', encoding='utf-8') as f:
    f.write(runner_code)

r = subprocess.run([OCR_PYTHON, runner_path, TEMP_DIR], capture_output=True, text=True, encoding='utf-8')
print(r.stdout)
if r.returncode != 0:
    print('OCR ERROR:', r.stderr)
    sys.exit(1)

# ── Step 3: Parse table rows ──
print('Step 3: Parse table rows...')
TOLERANCE = 15

def col_val(group, name):
    xlo, xhi = COL_X[name]
    for b in group:
        if xlo <= b['cx'] <= xhi:
            return b['text']
    return None

all_rows = []
for p in range(3):
    f = os.path.join(TEMP_DIR, f'swfu23_p{p}_ocr.json')
    if not os.path.exists(f):
        continue
    blocks = json.load(open(f, 'r', encoding='utf-8'))
    blocks.sort(key=lambda b: (b['cy'], b['cx']))
    used = set()
    for i, b in enumerate(blocks):
        if b['cy'] in used:
            continue
        group = [b]
        for j in range(i + 1, len(blocks)):
            if abs(blocks[j]['cy'] - b['cy']) <= TOLERANCE:
                group.append(blocks[j])
        for gb in group:
            used.add(gb['cy'])
        province = col_val(group, 'province')
        category = col_val(group, 'category')
        year = col_val(group, 'year')
        major = col_val(group, 'major')
        max_s = col_val(group, 'max_score')
        min_s = col_val(group, 'min_score')
        if province and category and year and major and max_s and min_s:
            max_s = max_s.replace('.', '').replace('#', '').strip()
            min_s = min_s.replace('.', '').strip()
            if max_s.isdigit() and min_s.isdigit():
                hi, lo = max(int(max_s), int(min_s)), min(int(max_s), int(min_s))
                if 300 <= hi <= 700 and 300 <= lo <= 700:
                    all_rows.append((province, category, year, major, lo, hi))

# Deduplicate
seen = set()
unique = []
for r in all_rows:
    key = (r[3], r[4], r[5])
    if key not in seen:
        seen.add(key)
        unique.append(r)

print(f'  Total rows: {len(all_rows)}, Unique: {len(unique)}')

# Filter Yunnan + 2024 + 文史
rows = []
for r in unique:
    if PROVINCE_NAME not in r[0]:
        continue
    if str(YEAR) not in r[1]:
        if str(YEAR) not in r[2]:
            continue
    cat_raw = r[1]
    if '文' not in cat_raw and '历' not in cat_raw:
        continue
    # Normalize category
    cat = CATEGORY
    rows.append((r[3], r[4], r[5], cat))

print(f'  After filter: {len(rows)} rows for Yunnan+{CATEGORY}+{YEAR}')
for r in rows:
    print(f'    {r[0]:20s} lo={r[1]} hi={r[2]}')

# ── Step 4: DB setup ──
print('\nStep 4: Find majors in DB...')
from backend.models.schemas import SessionLocal, Major, College, MajorScoreLine, ToudangLine, ScoreRankSegment
from sqlalchemy import text

db = SessionLocal()

college = db.query(College).filter(College.code == 'SWFU').first() or \
          db.query(College).filter(College.name.contains(COLLEGE_NAME[:4])).first()
if not college:
    print('ERROR: College not found')
    db.close()
    sys.exit(1)
COLLEGE_ID = college.id
print(f'  College: {college.name} (id={COLLEGE_ID})')

# Province
prov = db.execute(text("SELECT id FROM provinces WHERE name LIKE :n"), {'n': '%云南%'}).fetchone()
PROVINCE_ID = prov[0] if prov else 1
print(f'  Province: Yunnan (id={PROVINCE_ID})')

# Batch
batch = db.execute(text("SELECT id FROM batches WHERE code = 'benkepiB'")).fetchone()
BATCH_ID = batch[0]
print(f'  Batch: 本科批B段 (id={BATCH_ID})')

# Major name corrections
MAJOR_REMAP = {
    '园林': '风景园林',
    '旅游管理': '旅游管理',  # keep
    '公共事业管理': '公共事业管理',
    '农村区域发展': '农村区域发展',
    '经济与金融': '经济与金融',
}

def find_major_id(name):
    """Find major by name (exact → remap → fuzzy). Return id or None."""
    # Exact
    m = db.query(Major).filter(Major.name == name).first()
    if m:
        return m.id, m.name
    # Remap
    if name in MAJOR_REMAP:
        mapped = MAJOR_REMAP[name]
        m = db.query(Major).filter(Major.name == mapped).first()
        if m:
            print(f'    Remap: "{name}" -> "{mapped}"')
            return m.id, mapped
        return None, mapped
    # Fuzzy
    names = [mm.name for mm in db.query(Major).all()]
    matches = difflib.get_close_matches(name, names, n=1, cutoff=0.6)
    if matches:
        m = db.query(Major).filter(Major.name == matches[0]).first()
        print(f'    Fuzzy: "{name}" -> "{m.name}"')
        return m.id, m.name
    return None, name

all_majors_cache = db.query(Major).all()

# ── Step 5: Import ──
print('\nStep 5: Import MajorScoreLines...')
inserted = 0
skipped = 0
for major_name, lo, hi, cat in rows:
    mid, matched_name = find_major_id(major_name)
    if mid is None:
        print(f'  SKIP (no major): "{major_name}" (matched="{matched_name}")')
        skipped += 1
        continue
    
    # Check existing
    exists = db.query(MajorScoreLine).filter(
        MajorScoreLine.college_id == COLLEGE_ID,
        MajorScoreLine.year == YEAR,
        MajorScoreLine.major_id == mid,
        MajorScoreLine.student_category == cat,
        MajorScoreLine.min_score == lo,
        MajorScoreLine.max_score == hi,
    ).first()
    if exists:
        print(f'  SKIP (exists): {matched_name} {lo}-{hi}')
        skipped += 1
        continue
    
    # Find rank from ScoreRankSegment
    lo_r = None
    seg = db.query(ScoreRankSegment).filter(
        ScoreRankSegment.year == YEAR,
        ScoreRankSegment.score == lo,
        ScoreRankSegment.category == cat,
    ).first()
    if seg:
        lo_r = seg.cumulative

    hi_r = None
    seg2 = db.query(ScoreRankSegment).filter(
        ScoreRankSegment.year == YEAR,
        ScoreRankSegment.score == hi,
        ScoreRankSegment.category == cat,
    ).first()
    if seg2:
        hi_r = seg2.cumulative
    
    line = MajorScoreLine(
        year=YEAR, province_id=PROVINCE_ID, college_id=COLLEGE_ID,
        major_id=mid, batch_id=BATCH_ID, student_category=cat,
        min_score=lo, min_rank=lo_r,
        max_score=hi, max_rank=hi_r,
        avg_score=round((lo + hi) / 2, 2),
        source_url=SOURCE_URL, source_type='manual',
        updated_at=datetime.utcnow(),
    )
    db.add(line)
    rank_str = f' rank=[{lo_r},{hi_r}]' if lo_r else ''
    print(f'  INSERT {matched_name} {lo}-{hi}{rank_str}')
    inserted += 1

db.commit()
print(f'\n  Inserted: {inserted}, Skipped: {skipped}')

# ── Step 6: Aggregate ToudangLine ──
print('\nStep 6: Update ToudangLine...')
from sqlalchemy import func
result = db.query(
    func.avg(MajorScoreLine.min_score),
    func.avg(MajorScoreLine.max_score),
    func.min(MajorScoreLine.min_score),
    func.max(MajorScoreLine.max_score),
    func.count(MajorScoreLine.id),
).filter(
    MajorScoreLine.college_id == COLLEGE_ID,
    MajorScoreLine.year == YEAR,
    MajorScoreLine.student_category == CATEGORY,
).first()

avg_min, avg_max, real_min, real_max, cnt = result
if cnt:
    avg_score = round((avg_min + avg_max) / 2, 2) if avg_min and avg_max else avg_min
    print(f'  {cnt} majors: avg={avg_score:.1f}, range=[{real_min},{real_max}]')

    existing_tl = db.query(ToudangLine).filter(
        ToudangLine.college_id == COLLEGE_ID,
        ToudangLine.year == YEAR,
        ToudangLine.student_category == CATEGORY,
    ).first()
    if existing_tl:
        print(f'  ToudangLine id={existing_tl.id} already exists (avg={existing_tl.avg_score}), skipping overwrite')
    else:
        # Create new ToudangLine
        tl = ToudangLine(
            college_id=COLLEGE_ID, year=YEAR,
            batch_id=BATCH_ID, student_category=CATEGORY,
            avg_score=avg_score,
            min_score=real_min, max_score=real_max,
            source_url=SOURCE_URL,
        )
        # Find rank for avg_score
        seg = db.query(ScoreRankSegment).filter(
            ScoreRankSegment.year == YEAR,
            ScoreRankSegment.score == int(avg_score),
            ScoreRankSegment.category == CATEGORY,
        ).first()
        if seg:
            tl.min_rank = seg.cumulative
        db.add(tl)
        db.commit()
        print(f'  Created ToudangLine: avg={avg_score}')
else:
    print('  No data to aggregate')

db.close()
print('\nDone!')
