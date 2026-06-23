"""Extract and import all 2024 daily reports"""
import os, sys

_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, _project_root)

from backend.utils.batch_process_reports import extract_and_save
from backend.utils.batch_import import import_csv

from backend.core.constants import SOURCE_DOC_ROOT
base = os.path.join(SOURCE_DOC_ROOT, '2024年高考数据收集')
out_dir = os.path.join(_project_root, 'data', 'daily_reports')
os.makedirs(out_dir, exist_ok=True)

# Find all 普高录取日报 files
files = sorted([f for f in os.listdir(base) if f.endswith('.pdf') and '普高录取日报' in f])
print(f'Found {len(files)} 2024 daily report PDFs')

# Extract all to CSV
extracted = []
for fname in files:
    path = os.path.join(base, fname)
    r = extract_and_save(path, out_dir)
    if r:
        extracted.append(r)
        print(f'  ✓ {r["file"]}: {r["rows"]} rows')
    else:
        print(f'  ✗ {fname}: failed')

print(f'\nExtraction: {len(extracted)} files, {sum(r["rows"] for r in extracted)} rows')

# Import all CSVs (from July onward, skip the special 7/9 reports)
total = {'matched': 0, 'inserted': 0, 'updated': 0, 'skipped': 0}
for r in extracted:
    result = import_csv(r['csv'], year=2024)
    for k in total:
        total[k] += result[k]
    print(f'  import {r["file"]}: matched={result["matched"]} inserted={result["inserted"]} updated={result["updated"]} skipped={result["skipped"]}')

print(f'\nImport total: matched={total["matched"]} inserted={total["inserted"]} updated={total["updated"]} skipped={total["skipped"]}')
