"""
Audit database data quality for Yunnan province
"""
import sys, random
sys.path.insert(0, '.')
from backend.models.schemas import (
    SessionLocal, College, Major, Province, Batch,
    EnrollmentPlan, ToudangLine, MajorScoreLine, SupplementaryRecruitment
)

db = SessionLocal()
yn = db.query(Province).filter_by(name='云南省').first()
pid = yn.id
batches = {b.name: b for b in db.query(Batch).all()}

print('=== COLLEGE-MAJOR CHECK ===')
# Sample: check a specific college's majors
college_names = ['云南大学', '昆明理工大学', '北京大学', '清华大学', '浙江大学']
for cname in college_names:
    c = db.query(College).filter(College.name.contains(cname[:4])).first()
    if not c:
        print(f'  {cname}: NOT FOUND')
        continue
    majors = db.query(Major).join(EnrollmentPlan).filter(
        EnrollmentPlan.college_id == c.id,
        EnrollmentPlan.year == 2024
    ).distinct().all()
    print(f'  {cname} ({c.code}): {len(majors)} majors in 2024')
    if majors:
        print(f'    e.g. {majors[0].name}, {majors[1].name if len(majors)>1 else ""}, {majors[2].name if len(majors)>2 else ""}')

print()
print('=== TOUDANG LINE CHECK (2024) ===')
for cname in ['云南大学', '武汉大学', '复旦大学', '昆明学院']:
    c = db.query(College).filter(College.name.contains(cname[:4])).first()
    if not c:
        continue
    tls = db.query(ToudangLine).filter(
        ToudangLine.college_id == c.id,
        ToudangLine.year == 2024
    ).all()
    print(f'  {cname}: {len(tls)} toudang lines (should be ~6: 2 categories x 3 batches)')
    for tl in tls[:3]:
        bname = db.query(Batch).filter(Batch.id == tl.batch_id).first().name
        print(f'    {bname} {tl.student_category}: min_score={tl.min_score:.1f} rank={tl.min_rank}')

print()
print('=== ENROLLMENT PLAN CHECK (2024) ===')
for cname in ['云南大学', '北京大学']:
    c = db.query(College).filter(College.name.contains(cname[:4])).first()
    if not c:
        continue
    count = db.query(EnrollmentPlan).filter(
        EnrollmentPlan.college_id == c.id,
        EnrollmentPlan.year == 2024
    ).count()
    print(f'  {cname}: {count} enrollment plans')

print()
print('=== RAW DATA SAMPLES ===')
# Check if toudang scores make sense (should be correlated with college rank)
print('  Top colleges (code < 20000) should have high scores, lower codes = higher scores')
tls = db.query(ToudangLine).join(College).filter(
    ToudangLine.year == 2024,
    ToudangLine.batch_id == batches['一本'].id,
    ToudangLine.student_category == '理工'
).order_by(ToudangLine.min_score.desc()).limit(5).all()
for tl in tls:
    c = db.query(College).filter(College.id == tl.college_id).first()
    print(f'    {c.name}: min_score={tl.min_score:.1f}, min_rank={tl.min_rank}')

print()
print('=== DATA CONSISTENCY ===')
# ToudangLine.min_rank should be reasonably correlated with college rank
# Check random samples
sample = db.query(ToudangLine, College).join(College).filter(
    ToudangLine.year == 2024, ToudangLine.batch_id == 1
).limit(10).all()
for tl, c in sample:
    print(f'  {c.name}: level={c.level}, score={tl.min_score:.1f}, rank={tl.min_rank}')

db.close()
