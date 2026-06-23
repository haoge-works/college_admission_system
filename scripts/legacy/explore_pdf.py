import os, pdfplumber

path = r'E:\高考数据收集\2023年高考数据收集\2023�?�?6日普高录取日�?pdf'

with pdfplumber.open(path) as pdf:
    print(f'Pages: {len(pdf.pages)}')
    for i, page in enumerate(pdf.pages):
        print(f'\n--- Page {i+1} ---')
        # Raw text
        text = page.extract_text()
        if text:
            print(text[:600])
        # Tables
        tables = page.extract_tables()
        print(f'Tables: {len(tables)}')
        for ti, tbl in enumerate(tables):
            print(f'  Table {ti}: {len(tbl)} rows')
            for ri, row in enumerate(tbl[:15]):
                clean = [str(c).replace('\n',' ').strip()[:50] if c else '' for c in (row or [])]
                print(f'    R{ri}: {clean}')

