import sys, sqlite3
sys.path.insert(0,'.')

conn = sqlite3.connect('aes_database.db')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

cur.execute('''
    SELECT e.id, e.usn, e.name, e.pdf_filename,
           e.total_marks, e.marks_obtained, e.percentage, e.grade, e.grade_label
    FROM evaluations e
    ORDER BY e.id DESC
    LIMIT 16
''')
rows = cur.fetchall()

print(f'{"ID":>4} {"File":30} {"Name":15} {"USN":15} {"Score":>12} {"Pct":>7} {"Grade":>6}')
print('-'*90)
for r in rows:
    score = f'{r["marks_obtained"]:.1f}/{r["total_marks"]:.0f}'
    pct = f'{r["percentage"]:.1f}%'
    print(f'{r["id"]:>4} {(r["pdf_filename"] or "")[:30]:30} {(r["name"] or "unknown")[:15]:15} {(r["usn"] or "")[:15]:15} {score:>12} {pct:>7} {(r["grade"] or ""):>6}')

conn.close()
