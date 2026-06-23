import os, pdfplumber

base = r'E:\高考数据收集\2024年高考数据收�?
files = sorted([f for f in os.listdir(base) if f.endswith('.pdf') and '普高录取日报' in f])
print(f'2024 daily reports: {len(files)}')

# Test first few
for fname in files[:3]:
    path = os.path.join(base, fname)
    with pdfplumber.open(path) as pdf:
        print(f'\n=== {fname} ({len(pdf.pages)} pages) ===')
        text = pdf.pages[0].extract_text()
        if text:
            for l in text.strip().split('\n')[:8]:
                print(f'  {l}')
        tables = pdf.pages[0].extract_tables()
        if tables and tables[0]:
            tbl = tables[0]
            print(f'  Table: {len(tbl)} rows')
            for ri in range(min(4, len(tbl))):
                clean = [str(c).replace('\n',' ').strip()[:35] if c else '' for c in (tbl[ri] or [])]
                print(f'    R{ri}: {clean}')

