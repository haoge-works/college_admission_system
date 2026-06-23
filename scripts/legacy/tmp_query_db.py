import sys, os
sys.path.insert(0, r'E:\college_admission_system\college_admission_system')
from backend.models.schemas import SessionLocal, Batch, EnrollmentPlan, ToudangLine, SupplementaryRecruitment, MajorScoreLine

db = SessionLocal()
print('=== ALL BATCHES IN DB ===')
for b in db.query(Batch).order_by(Batch.level).all():
    print(f'  id={b.id} name={b.name!r} code={b.code!r} level={b.level}')
print()
print('=== DISTINCT batch_ids in enrollment_plans ===')
for row in db.query(EnrollmentPlan.batch_id).distinct().all():
    b = db.query(Batch).filter(Batch.id == row[0]).first()
    cnt = db.query(EnrollmentPlan).filter(EnrollmentPlan.batch_id == row[0]).count()
    print(f'  batch_id={row[0]} name={b.name if b else "?"} count={cnt}')
print()
print('=== DISTINCT batch_ids in toudang_lines ===')
for row in db.query(ToudangLine.batch_id).distinct().all():
    b = db.query(Batch).filter(Batch.id == row[0]).first()
    cnt = db.query(ToudangLine).filter(ToudangLine.batch_id == row[0]).count()
    print(f'  batch_id={row[0]} name={b.name if b else "?"} count={cnt}')
print()
print('=== DISTINCT batch_ids in supplementary_recruitments ===')
for row in db.query(SupplementaryRecruitment.batch_id).distinct().all():
    b = db.query(Batch).filter(Batch.id == row[0]).first()
    cnt = db.query(SupplementaryRecruitment).filter(SupplementaryRecruitment.batch_id == row[0]).count()
    print(f'  batch_id={row[0]} name={b.name if b else "?"} count={cnt}')
print()
print('=== DISTINCT batch_ids in major_score_lines ===')
for row in db.query(MajorScoreLine.batch_id).distinct().all():
    b = db.query(Batch).filter(Batch.id == row[0]).first()
    cnt = db.query(MajorScoreLine).filter(MajorScoreLine.batch_id == row[0]).count()
    print(f'  batch_id={row[0]} name={b.name if b else "?"} count={cnt}')
print()
print('=== SAMPLE enrollment_plan records (10) ===')
for ep in db.query(EnrollmentPlan).limit(10).all():
    b = db.query(Batch).filter(Batch.id == ep.batch_id).first()
    print(f'  id={ep.id} year={ep.year} batch={b.name if b else "?"} category={ep.student_category} planned={ep.planned_count} tuition={ep.tuition_fee} duration={ep.study_duration} source_type={ep.source_type}')
print()
print('=== enrollment_plans with tuition > 10000 (sample 5) ===')
for ep in db.query(EnrollmentPlan).filter(EnrollmentPlan.tuition_fee > 10000).limit(5).all():
    b = db.query(Batch).filter(Batch.id == ep.batch_id).first()
    print(f'  id={ep.id} year={ep.year} batch={b.name if b else "?"} tuition={ep.tuition_fee} duration={ep.study_duration}')
print()
print('=== ALL distinct source_type in enrollment_plans ===')
for row in db.query(EnrollmentPlan.source_type).distinct().all():
    cnt = db.query(EnrollmentPlan).filter(EnrollmentPlan.source_type == row[0]).count()
    print(f'  source_type={row[0]!r} count={cnt}')
print()
print('=== Enrollment plan counts by batch and year ===')
from sqlalchemy import func
rows = db.query(EnrollmentPlan.batch_id, EnrollmentPlan.year, func.count(EnrollmentPlan.id)).group_by(EnrollmentPlan.batch_id, EnrollmentPlan.year).all()
for r in rows:
    b = db.query(Batch).filter(Batch.id == r[0]).first()
    print(f'  batch={b.name if b else "?"} year={r[1]} count={r[2]}')
print()
print('=== ToudangLines sample (5) ===')
for tl in db.query(ToudangLine).limit(5).all():
    b = db.query(Batch).filter(Batch.id == tl.batch_id).first()
    print(f'  id={tl.id} year={tl.year} batch={b.name if b else "?"} category={tl.student_category} min_score={tl.min_score} min_rank={tl.min_rank} source={tl.source_url}')
print()
print('=== SupplementaryRecruitments sample (5) ===')
for sr in db.query(SupplementaryRecruitment).limit(5).all():
    b = db.query(Batch).filter(Batch.id == sr.batch_id).first()
    print(f'  id={sr.id} year={sr.year} batch={b.name if b else "?"} round={sr.round_number} vacancy={sr.vacancy_count}')
db.close()
