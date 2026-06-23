"""
Process 征集志愿招生计划 PDFs → SupplementaryRecruitment table.

Format:
   科类 | 批次 | 院校代码 | 院校名称 | 专业代码 | 专业名称 | 备注 | 学费 | 征集计划人数

Usage:
    python scripts/data/import_supplementary.py [--data-root=路径]
"""
import os, re, sys, csv
from collections import OrderedDict
import pdfplumber

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from backend.models.schemas import SessionLocal, College, Major, Batch, SupplementaryRecruitment


def extract_round(filename):
    """Extract round number from filename like '首轮'→1, '第二轮'→2"""
    m = re.search(r'第([一二三四五六七八九十]+)轮', filename)
    if m:
        num_map = {'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
        return num_map.get(m.group(1), 0)
    if '首轮' in filename:
        return 1
    return 0


def extract_category(filename):
    """Extract category from filename suffix"""
    m = re.search(r'（([^）]+)）', filename)
    if m:
        cat = m.group(1)
        mapping = {
            '文史类': '文史', '理工类': '理工', '艺术类': '艺术',
            '历史类': '文史', '物理类': '理工', '体育类': '体育',
            '三校生': '三校生', '艺术体育类': '艺术',
            '文史': '文史', '理工': '理工',
        }
        return mapping.get(cat, cat)
    return None


def extract_year(filename):
    m = re.search(r'(\d{4})', filename)
    return int(m.group(1)) if m else 2024


def clean(s):
    if not s:
        return ''
    s = str(s).strip().replace('\n', ' ')
    return s.strip()


def extract_supp_rows(pdf_path):
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for table in tables:
                if not table or len(table) < 2:
                    continue
                header = ' '.join(str(c or '') for c in table[0])
                if '征集' not in header and '科类' not in header:
                    continue
                # Detect column layout: 2025+ PDFs have 专业组 column between college name and major
                sample = table[1]
                sample_cells = [clean(c) for c in sample]
                has_zhuanyezu = len(sample_cells) > 6 and (
                    '专业组' in sample_cells[4] or 
                    not re.match(r'^\d{2,3}$', sample_cells[4])
                )
                for row in table[1:]:
                    if not row or len(row) < 5:
                        continue
                    cells = [clean(c) for c in row]
                    
                    cat = cells[0] if len(cells) > 0 else ''
                    batch_raw = cells[1] if len(cells) > 1 else ''
                    code = cells[2] if len(cells) > 2 else ''
                    name = cells[3] if len(cells) > 3 else ''
                    name = re.sub(r'^\([^)]*\)', '', name).strip()
                    if not cat or not code or not code.isdigit():
                        continue
                    if not name or len(name) < 2:
                        continue
                    # Column positions differ based on layout
                    if has_zhuanyezu:
                        # 2025+ layout: [科类, 批次, 代码, 名称, 专业组, 专业组类别, 专业代码, 专业名称, ...]
                        major_code = cells[6] if len(cells) > 6 else ''
                        major_name = cells[7] if len(cells) > 7 else ''
                    else:
                        # Pre-2025 layout: [科类, 批次, 代码, 名称, 专业代码, 专业名称, ...]
                        major_code = cells[4] if len(cells) > 4 else ''
                        major_name = cells[5] if len(cells) > 5 else ''
                    vacancy = None
                    for cell in reversed(cells):
                        cell = cell.replace(',', '').strip()
                        try:
                            v = int(cell)
                            if v < 1000:
                                vacancy = v
                                break
                        except ValueError:
                            continue
                    rows.append(OrderedDict([
                        ('category', cat),
                        ('batch_name', batch_raw),
                        ('college_code', code),
                        ('college_name', name),
                        ('major_code', major_code),
                        ('major_name', major_name),
                        ('vacancy_count', vacancy or 0),
                    ]))
    return rows


def import_supp(pdf_path, province_id=1):
    fname = os.path.basename(pdf_path)
    year = extract_year(fname)
    round_num = extract_round(fname)
    file_cat = extract_category(fname)
    
    rows = extract_supp_rows(pdf_path)
    if not rows:
        return {'file': fname, 'rows': 0, 'inserted': 0, 'skipped': 0}
    
    db = SessionLocal()
    batches = {b.name: b for b in db.query(Batch).all()}
    batch_map = {
        '二本及预科': '二本', '一本': '一本', '二本': '二本',
        '高职专科批': '专科', '专科': '专科', '提前批': '提前批',
        '本科批A段': ('一本', '本科批B段'), '本科批B段': ('二本', '本科批B段'),
        '本科批': '本科批B段',
    }
    
    inserted = 0
    skipped = 0
    cat_map = {'文史类':'文史','理工类':'理工','艺术类':'艺术','历史类':'文史','物理类':'理工','体育类':'体育'}
    for row in rows:
        cat = cat_map.get(row['category'], row['category'])
        if file_cat and cat != file_cat:
            cat = file_cat
        
        # Map batch (year-aware for 本科批A段/B段)
        mapped = batch_map.get(row['batch_name'], row['batch_name'])
        if isinstance(mapped, tuple):
            batch_name = mapped[0] if year < 2025 else mapped[1]
        else:
            batch_name = mapped
        batch = batches.get(batch_name)
        if not batch:
            skipped += 1
            continue
        
        # Find college
        college = db.query(College).filter(College.name == row['college_name']).first()
        if not college:
            college = db.query(College).filter(College.name.like(f'%{row["college_name"][:4]}%')).first()
        if not college:
            skipped += 1
            continue
        
        # Find major (by name)
        major = None
        if row['major_name']:
            major = db.query(Major).filter(Major.name == row['major_name']).first()
        
        # Create supp record
        source_tag = '征集_' + os.path.basename(pdf_path).replace('.pdf', '')
        sup = SupplementaryRecruitment(
            year=year, province_id=province_id,
            college_id=college.id, major_id=major.id if major else None,
            batch_id=batch.id, student_category=cat,
            round_number=round_num, vacancy_count=row['vacancy_count'],
            source_url=source_tag,
        )
        db.add(sup)
        inserted += 1
    
    db.commit()
    db.close()
    return {'file': fname, 'rows': len(rows), 'inserted': inserted, 'skipped': skipped}


if __name__ == '__main__':
    from backend.core.constants import SOURCE_DOC_ROOT
    base24 = os.path.join(SOURCE_DOC_ROOT, '2024年高考数据收集')
    base25 = os.path.join(SOURCE_DOC_ROOT, '2025年高考数据收集')
    
    all_files = []
    for base in [base24, base25]:
        for f in sorted(os.listdir(base)):
            if f.endswith('.pdf') and '征集志愿' in f:
                all_files.append(os.path.join(base, f))
    
    print(f'Total 征集计划 files: {len(all_files)}')
    
    total = {'inserted': 0, 'skipped': 0, 'rows': 0}
    for path in all_files:
        r = import_supp(path)
        total['rows'] += r['rows']
        total['inserted'] += r['inserted']
        total['skipped'] += r['skipped']
        print(f"  {r['file']}: {r['rows']} rows, inserted={r['inserted']} skipped={r['skipped']}")
    
    print(f"\nTotal: {total['rows']} rows, {total['inserted']} inserted, {total['skipped']} skipped")
