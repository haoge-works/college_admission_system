import sys; sys.path.insert(0, '.')
from backend.models.schemas import SessionLocal, College
db = SessionLocal()

# Test name matching for daily report colleges
names = ['中国人民大学', '首都师范大学', '北京体育大学', '中国政法大学', '中国劳动关系学院',
         '北京外国语大学', '天津外国语大学', '复旦大学', '华东师范大学', '南京大学',
         '南京工业大学', '河海大学', '厦门大学', '华侨大学', '云南财经大学',
         '武汉大学', '华中科技大学']

for n in names:
    c = db.query(College).filter(College.name == n).first()
    if c:
        print(f'  ✓ EXACT: {n} -> code={c.code}, id={c.id}')
    else:
        c2 = db.query(College).filter(College.name.like(f'%{n[:4]}%')).first()
        if c2:
            print(f'  ~ FUZZY: {n} -> {c2.name} code={c2.code} id={c2.id}')
        else:
            print(f'  ✗ MISS:  {n}')
db.close()
