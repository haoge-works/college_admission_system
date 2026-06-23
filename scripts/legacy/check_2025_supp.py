"""Check why 2025 supp data not matching"""
import os, sys, pdfplumber
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from backend.models.schemas import SessionLocal, College

path = r'E:\高考数据收集\2025年高考数据收集\云南�?025年第三轮征集志愿招生计划(历史类）.pdf'

with pdfplumber.open(path) as pdf:
    tables = pdf.pages[0].extract_tables()
    tbl = tables[0] if tables else []
    print('First 10 rows:')
    for row in tbl[1:11]:
        cells = [str(c).strip()[:30] if c else '' for c in (row or [])]
        cat, batch, code, name = cells[0], cells[1], cells[2], cells[3]
        db = SessionLocal()
        c = db.query(College).filter(College.name == name).first()
        match = '�? if c else '�?
        print(f'  {match} {cat:4s} {batch:10s} {code:4s} {name}')
        db.close()

