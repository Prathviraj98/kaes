import sys, pathlib, math
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import config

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
