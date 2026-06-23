import os, pdfplumber

base = r'E:\高考数据收集\2023年高考数据收�?
targets = [
    '2023�?�?5日普高录取日�?2023年免费医学生和免费师范生录取情况统计表（文史类）.pdf',
    '2023�?�?5日普高录取日�?2023年免费医学生和免费师范生录取情况统计表（理工类）.pdf',
    '2023�?�?0日录取日�?2023年国家优师专项录取情况统计表（文史类�?pdf',
]

for fname in targets:
    path = os.path.join(base, fname)
    if not os.path.exists(path):
        continue
    with pdfplumber.open(path) as pdf:
        print(f'\n=== {fname} ({len(pdf.pages)} pages) ===')
        text = pdf.pages[0].extract_text()
        if text:
            for l in text.strip().split('\n')[:12]:
                print(f'  {l}')
        tables = pdf.pages[0].extract_tables()
        print(f'  Tables: {len(tables)}')
        for ti, tbl in enumerate(tables):
            if tbl and len(tbl) > 0:
                print(f'  Table {ti}: {len(tbl)} rows')
                for ri in range(min(4, len(tbl))):
                    row = tbl[ri]
                    clean = [str(c).replace('\n',' ').strip()[:40] if c else '' for c in (row or [])]
                    print(f'    R{ri}: {clean}')

