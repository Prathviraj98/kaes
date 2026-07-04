import os, re, sys, pathlib, math
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import config


def normalize_pdf_filename(fname: str) -> str:
    """Basename only, case-folded — stable key for duplicate detection."""
    if not fname:
        return ''
    return os.path.basename(fname.strip()).casefold()


def store_pdf_filename(fname: str) -> str:
    """Basename for persistence (preserves original casing)."""
    if not fname:
        return ''
    return os.path.basename(fname.strip())


def normalize_usn(usn: str) -> str:
    """Normalize VTU-style USN for duplicate checks (matches evaluator rules)."""
    u = str(usn or '').strip().upper().replace(' ', '').replace('O', '0')
    if u and u[0] == 'I':
        u = '1' + u[1:]
    if len(u) >= 3 and u[1] == '5':
        u = u[0] + 'S' + u[2:]
    if len(u) >= 3 and u[2] == '5':
        u = u[:2] + 'S' + u[3:]
    return u


def usn_from_filename(fname: str) -> str | None:
    """Extract USN from filenames like 1MS30MC007_Rohit.pdf."""
    m = re.search(r'\b(\d[A-Z]{2}\d{2}[A-Z]{2,3}\d{3,4})\b', (fname or '').upper())
    return normalize_usn(m.group(1)) if m else None


def valid_vtu_usn(usn: str) -> bool:
    u = normalize_usn(usn)
    return bool(re.match(r'^\d[A-Z]{2}\d{2}[A-Z]{2,3}\d{3,4}$', u))


def get_grade(p):
    """Return (grade_letter, grade_label) for percentage p.
    Uses integer comparison to avoid floating-point gap bugs.
    e.g. 89.79% would fall between (80,89) and (90,100) → wrongly 'F'.
    Fix: round down to nearest integer before comparing.
    """
    p_int = math.floor(p)  # 89.79 → 89, 90.0 → 90
    for lo, hi, l, lb in config.GRADE_SCALE:
        if lo <= p_int <= hi:
            return l, lb
    return 'F', 'Fail'
