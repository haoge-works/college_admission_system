"""
Extract admission daily report from PDF → CSV.

Usage:
    python backend/utils/extract_daily_report.py
    (reads the PDF, outputs CSV to data/daily_reports/)
"""
import os, re, csv, pdfplumber
from collections import OrderedDict

def clean_text(s):
    """Remove PDF watermark artifacts."""
    if not s:
        return ''
    s = str(s).strip()
    # Remove "W " prefix (often in cols 0-2)
    s = re.sub(r'^W\s+', '', s)
    # Remove ". Y N " prefix (name column corruption)
    s = re.sub(r'^\.\s*Y\s*N\s+', '', s)
    # Remove "Z " prefix (count column)
    s = re.sub(r'^Z\s+', '', s)
    # Remove "S. " or "S.  " prefix (score columns)
    s = re.sub(r'^S\.\s*', '', s)
    # Remove "C " prefix (score columns)
    s = re.sub(r'^C\s+', '', s)
    # Remove "N" prefix (artifact character)
    s = re.sub(r'^N\s+', '', s)
    # Remove bare "N" (single char artifact)
    if s == 'N':
        s = ''
    # Remove "N" suffix (the last artifact char in score columns)
    s = re.sub(r'\s*N\s*$', '', s)
    # Remove full watermark text
    s = re.sub(r'WWW\.YNZS\.CN', '', s, flags=re.IGNORECASE)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def extract_pdf_to_rows(pdf_path):
    """Extract rows from a daily report PDF."""
    all_rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for table in tables:
                if not table or len(table) < 2:
                    continue
                header = [str(h).strip() if h else '' for h in table[0]]
                header_joined = ' '.join(header)
                # Only process tables that look like admission reports
                if '批次' not in header_joined and '院校' not in header_joined:
                    continue
                
                for row in table[1:]:
                    if not row or len(row) < 5:
                        continue
                    cells = [clean_text(c) if c else '' for c in row]
                    
                    batch = cells[0] if len(cells) > 0 else ''
                    category = cells[1] if len(cells) > 1 else ''
                    code = cells[2] if len(cells) > 2 else ''
                    name = cells[3] if len(cells) > 3 else ''
                    count = cells[4] if len(cells) > 4 else ''
                    max_score = cells[5] if len(cells) > 5 else ''
                    min_score_orig = cells[6] if len(cells) > 6 else ''
                    min_score_supp = cells[7] if len(cells) > 7 else ''
                    
                    # Validate: skip empty/wrong rows
                    if not code.isdigit():
                        continue
                    if not name or len(name) < 2:
                        continue
                    
                    all_rows.append(OrderedDict([
                        ('batch_name', batch),
                        ('category', category),
                        ('college_code', code),
                        ('college_name', name),
                        ('count', count),
                        ('max_score', max_score),
                        ('min_score', min_score_orig),
                        ('supp_min_score', min_score_supp),
                    ]))
    return all_rows


if __name__ == '__main__':
    import json
    from backend.core.constants import SOURCE_DOC_ROOT
    # Test with 2023年7月16日
    pdf_path = os.path.join(SOURCE_DOC_ROOT, '2023年高考数据收集', '2023年7月16日普高录取日报.pdf')
    rows = extract_pdf_to_rows(pdf_path)
    print(f'Extracted {len(rows)} rows')
    for r in rows[:10]:
        print(json.dumps(r, ensure_ascii=False))
    print('...')
    for r in rows[-3:]:
        print(json.dumps(r, ensure_ascii=False))
    
    # Output CSV
    out_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'daily_reports')
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, '2023年7月16日普高录取日报.csv')
    with open(csv_path, 'w', newline='', encoding='utf-8-sig') as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)
    print(f'\nCSV saved: {csv_path}')
