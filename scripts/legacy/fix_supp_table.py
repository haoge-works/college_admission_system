import sqlite3
conn = sqlite3.connect(r'data/admission.db')
old = conn.execute('SELECT * FROM supplementary_recruitments').fetchall()
conn.execute('DROP TABLE supplementary_recruitments')
conn.execute('''CREATE TABLE supplementary_recruitments (
    id INTEGER PRIMARY KEY, year INTEGER NOT NULL, province_id INTEGER NOT NULL,
    college_id INTEGER NOT NULL, major_id INTEGER, batch_id INTEGER NOT NULL,
    student_category VARCHAR(20), round_number INTEGER, vacancy_count INTEGER,
    score_requirement FLOAT, rank_requirement INTEGER, announcement_date DATE,
    source_url VARCHAR(500), created_at DATETIME,
    FOREIGN KEY (province_id) REFERENCES provinces(id),
    FOREIGN KEY (college_id) REFERENCES colleges(id),
    FOREIGN KEY (major_id) REFERENCES majors(id),
    FOREIGN KEY (batch_id) REFERENCES batches(id)
)''')
for row in old:
    conn.execute('INSERT INTO supplementary_recruitments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', row)
conn.commit()
cur = conn.execute('PRAGMA table_info(supplementary_recruitments)')
for r in cur.fetchall():
    nn = 'NOT NULL' if r[3] else 'nullable'
    print(f'  {r[1]:20s} {nn}')
conn.close()
