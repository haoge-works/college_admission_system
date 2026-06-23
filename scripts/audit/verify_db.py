"""Verify data quality after regeneration"""
import sys
sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, College, Major, Province, Batch, EnrollmentPlan, ToudangLine, MajorScoreLine

db = SessionLocal()
yn = db.query(Province).filter_by(name='云南省').first()
pid = yn.id
batches = {b.name: b for b in db.query(Batch).all()}

def audit_college(cname):
    c = db.query(College).filter(College.name.contains(cname[:4])).first()
    if not c: return print(f'  {cname}: NOT FOUND')
    
    # Majors offered
    majors = db.query(Major).join(EnrollmentPlan).filter(
        EnrollmentPlan.college_id == c.id, EnrollmentPlan.year == 2024
    ).distinct().all()
    
    # Toudang
    tds = db.query(ToudangLine).filter(ToudangLine.college_id == c.id, ToudangLine.year == 2024).all()
    
    # Major scores sample
    mss = db.query(MajorScoreLine).filter(
        MajorScoreLine.college_id == c.id, MajorScoreLine.year == 2024
    ).limit(5).all()
    
    print(f'\n  === {c.name} (code={c.code}, level={c.level}, tier={c.nature}) ===')
    print(f'  Majors in 2024: {len(majors)}')
    print(f'  Toudang lines: {len(tds)}')
    for td in tds:
        bname = batches.get(td.batch_id, db.query(Batch).filter(Batch.id == td.batch_id).first()).name if td.batch_id else '?'
        b = db.query(Batch).filter(Batch.id == td.batch_id).first()
        print(f'    {b.name if b else "?"} {td.student_category}: min_score={td.min_score:.1f} min_rank={td.min_rank} max_score={td.max_score:.1f}')
    if mss:
        print(f'  Sample major scores:')
        for ms in mss:
            maj = db.query(Major).filter(Major.id == ms.major_id).first()
            b = db.query(Batch).filter(Batch.id == ms.batch_id).first()
            print(f'    {maj.name if maj else "?"} ({b.name if b else "?"} {ms.student_category}): min={ms.min_score:.1f} rank={ms.min_rank} avg={ms.avg_score:.1f} max={ms.max_score:.1f}')

print('='*60)
print('TIER-DISTRIBUTED TOUDANG SCORES (2024 理工 一本)')
print('='*60)
tds = db.query(ToudangLine).join(College).filter(
    ToudangLine.year == 2024,
    ToudangLine.student_category == '理工'
).order_by(ToudangLine.min_rank).limit(15).all()
for td in tds:
    c = db.query(College).filter(College.id == td.college_id).first()
    b = db.query(Batch).filter(Batch.id == td.batch_id).first()
    print(f'  {c.name}: {b.name if b else ""} score={td.min_score:.1f} rank={td.min_rank}')

print()
print('='*60)
print('TOUDANG COMPARISON: 理工 vs 文史 for same colleges')
print('='*60)
for cname in ['云南大学', '北京大学', '昆明理工大学', '大理大学']:
    c = db.query(College).filter(College.name.contains(cname[:4])).first()
    if not c: continue
    tds = db.query(ToudangLine).filter(
        ToudangLine.college_id == c.id, ToudangLine.year == 2024
    ).order_by(ToudangLine.student_category, ToudangLine.batch_id).all()
    print(f'\n  {c.name}:')
    for td in tds:
        b = db.query(Batch).filter(Batch.id == td.batch_id).first()
        print(f'    {td.student_category} {b.name if b else ""}: score={td.min_score:.1f} rank={td.min_rank}')

print()
print('='*60)
print('ENROLLMENT PLAN SAMPLE')
print('='*60)
for cname in ['北京大学', '云南大学', '大理大学', '昆明学院']:
    c = db.query(College).filter(College.name.contains(cname[:4])).first()
    if not c: continue
    plans = db.query(EnrollmentPlan).filter(
        EnrollmentPlan.college_id == c.id, EnrollmentPlan.year == 2024
    ).limit(5).all()
    maj_count = db.query(EnrollmentPlan.major_id).filter(
        EnrollmentPlan.college_id == c.id, EnrollmentPlan.year == 2024
    ).distinct().count()
    print(f'  {c.name}: {maj_count} majors with plans in 2024')
    for p in plans:
        m = db.query(Major).filter(Major.id == p.major_id).first()
        b = db.query(Batch).filter(Batch.id == p.batch_id).first()
        print(f'    {m.name if m else "?"} ({b.name if b else "?"} {p.student_category}): {p.planned_count}人')

print()
print('='*60)
print('MAJOR LINE VARIANCE (云南大学 2024 理工)')
print('='*60)
c = db.query(College).filter(College.name.contains('云南大学')).first()
if c:
    mss = db.query(MajorScoreLine).filter(
        MajorScoreLine.college_id == c.id, MajorScoreLine.year == 2024,
        MajorScoreLine.student_category == '理工'
    ).order_by(MajorScoreLine.min_score.desc()).all()
    print(f'  理工 majors: {len(mss)}')
    for ms in mss[:5]:
        m = db.query(Major).filter(Major.id == ms.major_id).first()
        print(f'    {m.name if m else "?"}: min={ms.min_score:.1f} rank={ms.min_rank}')
    for ms in mss[-3:]:
        m = db.query(Major).filter(Major.id == ms.major_id).first()
        print(f'    {m.name if m else "?"}: min={ms.min_score:.1f} rank={ms.min_rank}')

db.close()
