"""Explore 征集志愿招生计划 PDF format"""
import os, pdfplumber

base = r'E:\高考数据收集\2024年高考数据收�?
files = sorted([f for f in os.listdir(base) if f.endswith('.pdf') and '征集志愿' in f])
print(f'2024 征集计划: {len(files)} files')
for f in files[:5]:
    print(f'  {f}')

# Test first file
path = os.path.join(base, files[0])
with pdfplumber.open(path) as pdf:
    print(f'\n=== {files[0]} ({len(pdf.pages)} pages) ===')
    for i, page in enumerate(pdf.pages[:2]):
        text = page.extract_text()
        if text:
            print(f'\nPage {i+1} text (first 15 lines):')
            for l in text.strip().split('\n')[:15]:
                print(f'  {l}')
        tables = page.extract_tables()
        print(f'Tables: {len(tables)}')
        if tables:
            for ti, tbl in enumerate(tables[:2]):
                if tbl and len(tbl) > 0:
                    print(f'  Table {ti}: {len(tbl)} rows')
                    for ri in range(min(5, len(tbl))):
                        clean = [str(c).replace('\n',' ').strip()[:30] if c else '' for c in (tbl[ri] or [])]
                        print(f'    R{ri}: {clean}')

