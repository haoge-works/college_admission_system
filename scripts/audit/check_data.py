import sys
sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, College

db = SessionLocal()
print('=== Samples ===')
for c in db.query(College).filter(College.description.isnot(None)).limit(5):
    print(f'  {c.name}: {c.description[:100]}')
    print(f'    Majors: {c.featured_majors}')
print()

total = db.query(College).count()
with_desc = db.query(College).filter(College.description.isnot(None)).count()
with_majors = db.query(College).filter(College.featured_majors.isnot(None)).count()
print(f'Total: {total}')
print(f'With description: {with_desc}')
print(f'With featured_majors: {with_majors}')

# Check Yunnan colleges specifically
print('\n=== Yunnan Colleges ===')
yn = ['云南大学', '昆明理工大学', '云南师范大学', '云南财经大学', '昆明医科大学',
      '云南农业大学', '西南林业大学', '云南中医药大学', '大理大学', '昆明学院',
      '云南民族大学', '云南艺术学院', '曲靖师范学院', '玉溪师范学院', '楚雄师范学院',
      '云南警官学院', '文山学院', '昭通学院', '保山学院', '红河学院', '普洱学院',
      '滇西应用技术大学', '滇西科技师范学院', '昆明文理学院', '丽江文化旅游学院']
for name in yn:
    c = db.query(College).filter(College.name.contains(name[:4])).first()
    if c:
        print(f'  ✓ {c.name}: {c.description or "(no desc)"}')
    else:
        print(f'  ✗ {name}: NOT FOUND')
db.close()
