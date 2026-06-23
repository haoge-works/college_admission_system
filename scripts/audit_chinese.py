# -*- coding: utf-8 -*-
import sqlite3, os

db = r'E:\college_admission_system\college_admission_system\data\admission.db'
conn = sqlite3.connect(db)
cur = conn.cursor()
out = []

def p(s): out.append(s)

p('=== CATEGORIES in toudang_lines ===')
cur.execute('SELECT student_category, COUNT(*) FROM toudang_lines GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== CATEGORIES in enrollment_plans ===')
cur.execute('SELECT student_category, COUNT(*) FROM enrollment_plans GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== CATEGORIES in supplementary_recruitments (top 15) ===')
cur.execute('SELECT student_category, COUNT(*) FROM supplementary_recruitments GROUP BY 1 ORDER BY 2 DESC LIMIT 15')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== CATEGORIES in major_score_lines ===')
cur.execute('SELECT student_category, COUNT(*) FROM major_score_lines GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== CATEGORIES in score_rank_segments ===')
cur.execute('SELECT category, COUNT(*) FROM score_rank_segments GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== CATEGORIES in prediction_log ===')
cur.execute('SELECT category, COUNT(*) FROM prediction_log GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== BATCHES ===')
cur.execute('SELECT name, code, level FROM batches ORDER BY id')
for r in cur: p(f'{r[0]:30s} {r[1]:20s} level={r[2]}')

p('\n=== COLLEGE LEVELS ===')
cur.execute('SELECT level, COUNT(*) FROM colleges GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{str(r[0]):30s} {r[1]:,d}')

p('\n=== COLLEGE NATURE ===')
cur.execute('SELECT nature, COUNT(*) FROM colleges GROUP BY 1 ORDER BY 2 DESC')
for r in cur: p(f'{str(r[0] or "(null)"):30s} {r[1]:,d}')

p('\n=== TOUDANG_LINES BATCH DISTRIBUTION ===')
cur.execute('SELECT b.name, COUNT(*) FROM toudang_lines t JOIN batches b ON b.id=t.batch_id GROUP BY b.id ORDER BY 2 DESC')
for r in cur: p(f'{r[0]:30s} {r[1]:,d}')

p('\n=== UNIQUE COLLEGES IN TOUDANG_LINES ===')
cur.execute('SELECT COUNT(DISTINCT college_id) FROM toudang_lines')
p(f'  {cur.fetchone()[0]:,d}')

p('\n=== COLLEGES PER YEAR IN TOUDANG_LINES ===')
for y in [2023, 2024, 2025]:
    cur.execute(f'SELECT COUNT(DISTINCT college_id) FROM toudang_lines WHERE year={y}')
    p(f'  distinct colleges in {y}: {cur.fetchone()[0]}')

p('\n=== TOUDANG_LINES - colleges with ALL 3 years (2023-2025) ===')
cur.execute('SELECT COUNT(*) FROM (SELECT college_id FROM toudang_lines WHERE year IN (2023,2024,2025) GROUP BY college_id HAVING COUNT(DISTINCT year)=3)')
p(f'  colleges with all 3 years: {cur.fetchone()[0]}')

p('\n=== ENROLLMENT_PLANS BY YEAR ===')
cur.execute('SELECT year, COUNT(*), COUNT(DISTINCT college_id) FROM enrollment_plans GROUP BY year ORDER BY year')
for r in cur: p(f'  {r[0]}: {r[1]:,d} rows, {r[2]} distinct colleges')

p('\n=== SUPPLEMENTARY BY YEAR ===')
cur.execute('SELECT year, COUNT(*), COUNT(DISTINCT college_id) FROM supplementary_recruitments GROUP BY year ORDER BY year')
for r in cur: p(f'  {r[0]}: {r[1]:,d} rows, {r[2]} distinct colleges')

p('\n=== MAJOR_SCORE_LINES BY YEAR + CATEGORY ===')
cur.execute('SELECT year, student_category, COUNT(*), COUNT(DISTINCT college_id), COUNT(DISTINCT major_id) FROM major_score_lines GROUP BY year, student_category ORDER BY year')
for r in cur: p(f'  {r[0]} {r[1]:30s} {r[2]:,d} rows, {r[3]} colleges, {r[4]} majors')

conn.close()

with open(os.path.join(os.path.dirname(__file__), 'audit_report.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(out))
print('Done')
