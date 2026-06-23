import sys; sys.path.insert(0, '.')
from backend.utils.batch_process_reports import extract_pdf_rows

base = r'E:\高考数据收集\2023年高考数据收�?

tests = [
    '2023�?�?3日普高录取日�?pdf',
    '2023�?�?6日普高录取日�?pdf',
    '2023�?�?5日普高录取日�?pdf',
    '2023�?�?日普高录取日�?pdf',
    '2023�?�?5日普高录取日�?pdf',
]

for fname in tests:
    path = base + '/' + fname
    rows = extract_pdf_rows(path)
    print(f'\n=== {fname} ===')
    print(f'  Rows: {len(rows)}')
    for r in rows[:4]:
        print(f'    {r["batch_name"]:10s} {r["category"]} {r["college_code"]} {r["college_name"][:20]:20s} count={r["count"]} max={r["max_score"]} min={r["min_score"]} supp={r.get("supp_min_score_1","")}')
    if rows:
        print(f'    ...')
        print(f'    [{rows[-1]["batch_name"]}] {rows[-1]["college_name"]} - last row')

