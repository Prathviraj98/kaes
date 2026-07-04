import sqlite3,json,sys,pathlib,datetime,re
sys.path.insert(0,str(pathlib.Path(__file__).parents[1]))
import config

def _c():
    c=sqlite3.connect(config.DB_PATH,check_same_thread=False); c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON;")
    c.execute("PRAGMA journal_mode = WAL;")
    return c

def _now(): return datetime.datetime.utcnow().isoformat(timespec='seconds')+'Z'

def _migrate_data():
    try:
        with _c() as c:
            c.execute("UPDATE evaluations SET name=UPPER(name) WHERE name IS NOT NULL AND name!=UPPER(name)")
            c.execute("UPDATE evaluations SET grade_label='Satisfactory' WHERE grade='C' AND grade_label='Below Average'")
            c.commit(); print("[DB] Migration done")
    except Exception as e: print(f"[DB] Migration: {e}")

def init_db():
    with _c() as c:
        c.execute('CREATE TABLE IF NOT EXISTS answer_keys(id INTEGER PRIMARY KEY AUTOINCREMENT,session_name TEXT NOT NULL,subject_name TEXT,uploaded_at TEXT NOT NULL,total_questions INTEGER NOT NULL,total_marks REAL NOT NULL,csv_data TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS evaluations(id INTEGER PRIMARY KEY AUTOINCREMENT,answer_key_id INTEGER NOT NULL REFERENCES answer_keys(id) ON DELETE CASCADE,usn TEXT NOT NULL,question_paper_number TEXT,roll_number TEXT,name TEXT,college_name TEXT,college_code TEXT,subject_name TEXT,subject_code TEXT,exam_date TEXT,exam_time TEXT,pdf_filename TEXT,total_marks REAL NOT NULL DEFAULT 0,marks_obtained REAL NOT NULL DEFAULT 0,percentage REAL NOT NULL DEFAULT 0,grade TEXT,grade_label TEXT,evaluated_at TEXT NOT NULL,UNIQUE(answer_key_id,usn))')
        c.execute('CREATE TABLE IF NOT EXISTS question_scores(id INTEGER PRIMARY KEY AUTOINCREMENT,evaluation_id INTEGER NOT NULL REFERENCES evaluations(id) ON DELETE CASCADE,question_no INTEGER NOT NULL,question_text TEXT,model_answer TEXT,student_answer TEXT,max_marks REAL,marks_awarded REAL,percentage REAL,feedback TEXT,key_concepts_matched TEXT,key_concepts_missing TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS admin_users(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,created_at TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_username TEXT NOT NULL,action TEXT NOT NULL,target_detail TEXT,performed_at TEXT NOT NULL)')
        
        # Migrations
        try:
            c.execute("ALTER TABLE evaluations ADD COLUMN question_paper_number TEXT")
        except sqlite3.OperationalError:
            pass # Column already exists
            
        # Cleanup Orphans
        c.execute("DELETE FROM evaluations WHERE answer_key_id NOT IN (SELECT id FROM answer_keys)")
        c.execute("DELETE FROM question_scores WHERE evaluation_id NOT IN (SELECT id FROM evaluations)")
        
        c.commit()
    _seed_admin()

def _hash_pw(password: str) -> str:
    """Hash password — uses bcrypt if installed, falls back to built-in PBKDF2."""
    try:
        import bcrypt
        return 'bcrypt:' + bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    except ImportError:
        import hashlib, secrets
        salt = secrets.token_hex(16)
        h = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 260000).hex()
        return f'pbkdf2:{salt}:{h}'


def _check_pw(password: str, stored_hash: str) -> bool:
    """Verify password against stored hash (supports bcrypt and PBKDF2 fallback)."""
    if stored_hash.startswith('bcrypt:'):
        try:
            import bcrypt
            return bcrypt.checkpw(password.encode(), stored_hash[7:].encode())
        except ImportError:
            return False
    if stored_hash.startswith('pbkdf2:'):
        import hashlib
        _, salt, h = stored_hash.split(':', 2)
        return hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 260000).hex() == h
    try:
        import bcrypt
        return bcrypt.checkpw(password.encode(), stored_hash.encode())
    except Exception:
        return False


def _seed_admin():
    with _c() as c:
        if not c.execute('SELECT id FROM admin_users WHERE username=?',(config.ADMIN_USERNAME,)).fetchone():
            h = _hash_pw(config.ADMIN_PASSWORD)
            c.execute('INSERT INTO admin_users(username,password_hash,created_at) VALUES(?,?,?)',(config.ADMIN_USERNAME,h,_now())); c.commit()
def _clean_student(s):
    n=(s.get("name") or "").strip(); s["name"]=n.upper() if n else n
    dt=str(s.get("date") or "").strip()
    if dt:
        d=re.sub(r"\D","",dt)
        if len(d)==7 and d[0]=="0": d=d[0]+d[2:]
        if len(d)==6: s["date"]=d
    return s

def save_answer_key(sn,sub,rows):
    tm=sum(float(r.get('max_marks',0)) for r in rows)
    with _c() as c:
        cur=c.execute('INSERT INTO answer_keys(session_name,subject_name,uploaded_at,total_questions,total_marks,csv_data) VALUES(?,?,?,?,?,?)',(sn,sub,_now(),len(rows),tm,json.dumps(rows))); c.commit(); return cur.lastrowid
def get_answer_key(kid):
    with _c() as c: r=c.execute('SELECT * FROM answer_keys WHERE id=?',(kid,)).fetchone()
    if not r: return None
    d=dict(r); d['csv_data']=json.loads(d['csv_data']); return d
def list_answer_keys():
    with _c() as c: return [dict(r) for r in c.execute('SELECT id,session_name,subject_name,uploaded_at,total_questions,total_marks FROM answer_keys ORDER BY uploaded_at DESC').fetchall()]
def already_evaluated(kid, usn):
    from utils.helpers import normalize_usn
    target = normalize_usn(usn)
    if not target:
        return False
    with _c() as c:
        for row in c.execute('SELECT usn FROM evaluations WHERE answer_key_id=?', (kid,)):
            if normalize_usn(row['usn']) == target:
                return True
    return False

def already_evaluated_by_file(kid, pdf_filename):
    """Check if this PDF was already evaluated under this answer key."""
    from utils.helpers import normalize_pdf_filename
    target = normalize_pdf_filename(pdf_filename)
    if not target:
        return False
    with _c() as c:
        for row in c.execute('SELECT pdf_filename FROM evaluations WHERE answer_key_id=?', (kid,)):
            if normalize_pdf_filename(row['pdf_filename']) == target:
                return True
    return False

def should_skip_evaluation(kid, pdf_filename, pdf_bytes=None):
    """
    Return (skip: bool, reason: str, detail: str) before running full OCR/scoring.
    Checks filename, USN in filename, then cover-page USN when bytes are available.
    """
    from utils.helpers import usn_from_filename, normalize_pdf_filename
    if already_evaluated_by_file(kid, pdf_filename):
        return True, 'file', normalize_pdf_filename(pdf_filename) or pdf_filename
    usn = usn_from_filename(pdf_filename)
    if usn and already_evaluated(kid, usn):
        return True, 'usn', usn
    if pdf_bytes:
        try:
            from core.evaluator import peek_student_usn
            cover_usn = peek_student_usn(pdf_bytes, pdf_filename)
            if cover_usn and already_evaluated(kid, cover_usn):
                return True, 'usn', cover_usn
        except Exception as e:
            print(f'[DB] should_skip_evaluation cover peek failed: {e}')
    return False, '', ''
def save_evaluation(kid,student,qr,pf):
    """Save evaluation. Returns eid on success, None if duplicate (UNIQUE constraint)."""
    from utils.helpers import get_grade, normalize_usn, store_pdf_filename
    import sqlite3 as _sq
    student=_clean_student(student)
    usn_raw=(student.get('usn') or '').strip()
    if usn_raw.upper().startswith('UNKNOWN-'):
        usn=usn_raw.upper()
    elif usn_raw:
        usn=normalize_usn(usn_raw)
    else:
        return None
    pf=store_pdf_filename(pf)
    if not usn.startswith('UNKNOWN-') and already_evaluated(kid, usn):
        print(f'[DB] save_evaluation: duplicate usn={usn} kid={kid} — skipped')
        return None
    if already_evaluated_by_file(kid, pf):
        print(f'[DB] save_evaluation: duplicate file={pf} kid={kid} — skipped')
        return None
    tm=sum(float(q['max_marks']) for q in qr); mo=sum(float(q['marks_awarded']) for q in qr)
    pct=round(mo/tm*100,2) if tm else 0; grade,gl=get_grade(pct)
    try:
        with _c() as c:
            cur=c.execute('INSERT INTO evaluations(answer_key_id,usn,question_paper_number,roll_number,name,college_name,college_code,subject_name,subject_code,exam_date,exam_time,pdf_filename,total_marks,marks_obtained,percentage,grade,grade_label,evaluated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(kid,usn,student.get('question_paper_number'),student.get('roll_number'),student.get('name'),student.get('college_name'),student.get('college_code'),student.get('subject_name'),student.get('subject_code'),student.get('date'),student.get('exam_time'),pf,tm,mo,pct,grade,gl,_now()))
            eid=cur.lastrowid
            for q in qr: c.execute('INSERT INTO question_scores(evaluation_id,question_no,question_text,model_answer,student_answer,max_marks,marks_awarded,percentage,feedback,key_concepts_matched,key_concepts_missing) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(eid,q['question_no'],q['question_text'],q['model_answer'],q['student_answer'],q['max_marks'],q['marks_awarded'],q['percentage'],q['feedback'],json.dumps(q.get('key_concepts_matched',[])),json.dumps(q.get('key_concepts_missing',[]))))
            c.commit(); return eid
    except _sq.IntegrityError:
        print(f'[DB] save_evaluation: UNIQUE conflict for usn={usn} kid={kid} — skipped'); return None
def list_evaluations(kid=None,search=''):
    sql='SELECT * FROM evaluations'; p=[]; x=[]
    if kid: x.append('answer_key_id=?'); p.append(kid)
    if search: x.append('(name LIKE ? OR usn LIKE ? OR college_name LIKE ?)'); p+=[f'%{search}%']*3
    if x: sql+=' WHERE '+' AND '.join(x)
    sql+=' ORDER BY evaluated_at DESC'
    with _c() as c: return [dict(r) for r in c.execute(sql,p).fetchall()]
def get_evaluation_detail(eid):
    with _c() as c:
        ev=c.execute('SELECT * FROM evaluations WHERE id=?',(eid,)).fetchone()
        if not ev: return None
        qs=c.execute('SELECT * FROM question_scores WHERE evaluation_id=? ORDER BY question_no',(eid,)).fetchall()
    res=dict(ev); res['questions']=[]
    for q in qs:
        qd=dict(q); qd['key_concepts_matched']=json.loads(qd.get('key_concepts_matched') or '[]'); qd['key_concepts_missing']=json.loads(qd.get('key_concepts_missing') or '[]'); res['questions'].append(qd)
    return res
def delete_evaluation(eid,admin):
    with _c() as c:
        c.execute('DELETE FROM evaluations WHERE id=?',(eid,))
        c.execute("INSERT INTO audit_log(admin_username,action,target_detail,performed_at) VALUES(?,?,?,?)",(admin,'DELETE_EVALUATION',f'eval_id={eid}',_now())); c.commit()
def delete_all_evaluations(kid,admin):
    with _c() as c:
        if kid: c.execute('DELETE FROM evaluations WHERE answer_key_id=?',(kid,)); d=f'kid={kid}'
        else: c.execute('DELETE FROM evaluations'); d='ALL'
        c.execute("INSERT INTO audit_log(admin_username,action,target_detail,performed_at) VALUES(?,?,?,?)",(admin,'DELETE_ALL',d,_now())); c.commit()
def delete_answer_key(kid,admin):
    with _c() as c:
        # Check if it exists first
        exists = c.execute('SELECT id FROM answer_keys WHERE id=?', (kid,)).fetchone()
        if not exists:
            return # Silent success if already gone
        
        # Cascading delete happens here because foreign_keys=ON in _c()
        c.execute('DELETE FROM answer_keys WHERE id=?',(kid,))
        
        # Log the action
        c.execute("INSERT INTO audit_log(admin_username,action,target_detail,performed_at) VALUES(?,?,?,?)",
                  (admin or 'system', 'DELETE_ANSWER_KEY', f'kid={kid}', _now()))
        c.commit()
def get_stats(kid=None):
    b='FROM evaluations'; p=[]
    if kid: b+=' WHERE answer_key_id=?'; p.append(kid)
    with _c() as c:
        r=c.execute(f'SELECT COUNT(*) n,AVG(percentage) avg_pct,MAX(percentage) max_pct,MIN(percentage) min_pct {b}',p).fetchone()
        gr=c.execute(f'SELECT grade,COUNT(*) cnt {b} GROUP BY grade',p).fetchall()
    return {'total':r['n'],'avg_pct':round(r['avg_pct'] or 0,2),'max_pct':r['max_pct'] or 0,'min_pct':r['min_pct'] or 0,'grade_distribution':{x['grade']:x['cnt'] for x in gr}}
def verify_admin(u, p):
    with _c() as c:
        r = c.execute('SELECT password_hash FROM admin_users WHERE username=?', (u,)).fetchone()
    return bool(r) and _check_pw(p, r['password_hash'])
def get_audit_log(limit=200):
    with _c() as c: return [dict(r) for r in c.execute('SELECT * FROM audit_log ORDER BY performed_at DESC LIMIT ?',(limit,)).fetchall()]
