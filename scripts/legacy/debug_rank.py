import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, ScoreRankSegment, ToudangLine

db = SessionLocal()

# Check score segments
segs = db.query(ScoreRankSegment).filter(
    ScoreRankSegment.year == 2025,
    ScoreRankSegment.category == '理工',
    ScoreRankSegment.score.between(450, 470)
).order_by(ScoreRankSegment.score.desc()).all()
print('Score segments 2025 理工 450-470:')
for s in segs:
    print(f'  score={s.score} cum={s.cumulative}')

# Check if 460 exists
s460 = db.query(ScoreRankSegment).filter(
    ScoreRankSegment.year == 2025, ScoreRankSegment.category == '理工', ScoreRankSegment.score == 460
).first()
if s460:
    print(f'\nScore 460: cum={s460.cumulative}')
else:
    print(f'\nScore 460 not found')
    # Find nearest
    near = db.query(ScoreRankSegment).filter(
        ScoreRankSegment.year == 2025, ScoreRankSegment.category == '理工'
    ).order_by(ScoreRankSegment.score.desc()).all()
    for s in near:
        if s.score <= 462:
            print(f'  Nearest <= 462: score={s.score} cum={s.cumulative}')
            break

# Check a specific toudang line for Yunnan Finance 2025
td = db.query(ToudangLine).filter(
    ToudangLine.college_id == 321, ToudangLine.year == 2025, ToudangLine.student_category == '理工'
).first()
if td:
    print(f'\nToudang line: min_score={td.min_score} max_score={td.max_score}')

db.close()
