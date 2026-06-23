import os, pdfplumber

base = r'E:\高考数据收集\2023年高考数据收�?
targets = [
    '2023�?�?3日普高录取日�?pdf',
    '2023�?�?8日普高录取日�?pdf',
    '2023�?�?1日普高录取日�?pdf',
    '2023�?�?5日普高录取日�?pdf',
    '2023�?�?日普高录取日�?pdf',
    '2023�?�?5日普高录取日�?pdf',
    '2023�?�?5日普高录取日�?pdf',
]

for fname in targets:
    path = os.path.join(base, fname)
    if not os.path.exists(path):
        print(f'\n=== {fname} === [NOT FOUND]')
        continue
    with pdfplumber.open(path) as pdf:
        print(f'\n=== {fname} ({len(pdf.pages)} pages) ===')
        # Page 1 text
        text = pdf.pages[0].extract_text()
        lines = text.strip().split('\n') if text else []
        # First 8 lines for header understanding
        for l in lines[:10]:
            print(f'  {l}')
        
        # Tables on page 1
        tables = pdf.pages[0].extract_tables()
        print(f'  Tables: {len(tables)}')
        for ti, tbl in enumerate(tables):
            if tbl and len(tbl) > 0:
                print(f'  Table {ti}: {len(tbl)} rows')
                # Show header and first 3 data rows
                for ri in range(min(4, len(tbl))):
                    row = tbl[ri]
                    clean = [str(c).replace('\n',' ').strip()[:40] if c else '' for c in (row or [])]
                    print(f'    R{ri}: {clean}')
        
        # If there are special name patterns like "免费医学�? etc
        if any(kw in fname for kw in ['免费', '优师']):
            print(f'  [Special report]')

