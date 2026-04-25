"""
Kannada Regex Answer Parser
============================
Detects question numbers in OCR text and slices out per-question answer blocks.
Handles multiple numbering styles:
  1.  /  1)  /  1:  /  Q1  /  Q.1  /  Q1.  /  Ans 1  /  ೧.  /  I.  /  (1)

Student info patterns cover common VTU / Karnataka university answer sheet formats.

Returns: {qno: answer_str} and extraction confidence score.
"""
import re
import unicodedata

_KAN_DIGITS = {
    '\u0CE6': '0', '\u0CE7': '1', '\u0CE8': '2', '\u0CE9': '3', '\u0CEA': '4',
    '\u0CEB': '5', '\u0CEC': '6', '\u0CED': '7', '\u0CEE': '8', '\u0CEF': '9',
}

# ─── Student Info Patterns ────────────────────────────────────────────────────
# Covers VTU and Karnataka university answer sheets (English labels, OCR noise)
_INFO_PATS = {
    'name': [
        r'(?:Name(?: of (?:the )?student)?|NAME|Student[ \t]*Name|Stud\.?[ \t]*Name)[ \t]*[:\-_\.]*[ \t]*(?![ \t]*(?:MSRIT|RVCE|BIT|PES|BMSCE))([A-Za-z \t\.]{3,40})',
        r'(?:\u0cb9\u0cc6\u0cb8\u0cb0\u0cc1|\u0cb9\u0cc6\u0cb8\u0cb0\u0cc1\u0cb5\u0cc1)[ \t]*[:\-_\.]*[ \t]*([A-Za-z \t\.]{3,40}|\S{2,40})',
    ],
    'usn': [
        r'(?:USN|Reg\.?\s*No|Registration\s*No|Enrolment\s*No)\s*[:\-\s]\s*([A-Z0-9]{6,15})',
        r'\b(\d[A-Z]{2}\d{2}[A-Z]{2,3}\d{3,4})\b',   # VTU pattern: 1MS22MC001
        r'\b([A-Z]{2,3}\d{2}[A-Z]{2,3}\d{3})\b',      # alternate VTU
        r'(?:Roll\s*No|Roll\.?\s*Number)\s*[:\-]\s*([A-Z0-9]{4,15})',
    ],
    'question_paper_number': [
        r'(?:Q\.?P\.?\s*Code|Question\s*Paper|Code|Q\.?\s*Code)\s*[:\-_\.]*\s*([A-Z0-9]{3,10})',
    ],
    'roll_number': [
        r'(?:Roll\s*No\.?|Seat\s*No\.?|Serial\s*No\.?)\s*[:\-]\s*(\d{1,6})',
        r'(?:Sl\.?\s*No\.?)\s*[:\-]\s*(\d{1,4})',
    ],
    'college_name': [
        r'(?:College|Institution|Institute|University)\s*[:\-]\s*(.{4,60})',
        r'(?:MSRIT|RVCE|BIT|PES|BMSCE|DSCE|REVA|SIT|MVJCE|GEC|KEC)',
    ],
    'college_code': [
        r'(?:College\s*Code|Inst\.?\s*Code|Institution\s*Code)\s*[:\-]\s*([A-Z0-9]{2,10})',
    ],
    'subject_name': [
        r'(?:Subject|Course|Paper)\s*[:\-]\s*(.{4,60})',
        r'(?:Sub(?:ject)?\s*Name)\s*[:\-]\s*(.{4,60})',
    ],
    'subject_code': [
        r'(?:Subject\s*Code|Course\s*Code|Paper\s*Code)\s*[:\-]\s*([A-Z0-9]{3,12})',
        r'\b([A-Z]{2,4}\d{2,3}[A-Z]?\d?)\b',   # e.g. MCA1, CS401, 18MCA21
    ],
    'date': [
        r'(?:Date|Exam\s*Date)\s*[:\-]\s*([\d/\-\.]{6,12})',
        r'\b(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})\b',
    ],
    'exam_time': [
        r'(?:Time|Duration)\s*[:\-]\s*([\d:\s\.]+(?:am|pm|AM|PM|hrs?)?)',
    ],
}

# ─── Question Number Pattern ──────────────────────────────────────────────────
# Covers: 1. / 1) / 1: / Q1 / Q.1 / Q1. / Ans.1 / Answer 1 / (1) / ൧.
_Q_PAT = re.compile(
    r'(?:^|\n)\s*'
    r'(?:Q(?:uestion|no|\.no)?\s*\.?\s*|Ans(?:wer)?\s*\.?\s*)?'
    r'(?:\((\d{1,2})\)|(\d{1,2})\s*[.)\]:\s]+)'
    r'(?=\s*\S)',
    re.IGNORECASE | re.MULTILINE,
)


def _norm(text: str) -> str:
    text = unicodedata.normalize('NFKC', text)
    for k, v in _KAN_DIGITS.items():
        text = text.replace(k, v)
    return text


def extract_student_info(text: str) -> dict:
    """Extract student registration details via regex patterns."""
    text   = _norm(text)
    result = {k: None for k in _INFO_PATS}
    for field, pats in _INFO_PATS.items():
        for pat in pats:
            m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
            if m:
                # Use first capturing group, fall back to full match
                val = None
                for g in m.groups():
                    if g and len(g.strip()) > 1:
                        val = g.strip()[:80]
                        break
                if val is None:
                    val = m.group(0).strip()[:80]
                if val and len(val) > 1:
                    result[field] = val
                    break
    return result


def extract_answers(text: str, n: int) -> dict:
    """
    Split OCR text into per-question answer blocks.
    Returns {1: 'answer1', 2: 'answer2', ...}

    Strategy:
      1. Try strict question-number regex (numbered questions)
      2. Fall back to paragraph-based splitting if few matches
    """
    text     = _norm(text)
    answers  = {i: '' for i in range(1, n + 1)}
    positions = []

    for m in _Q_PAT.finditer(text):
        try:
            # Group 1 = parenthesised number, Group 2 = plain number
            raw = m.group(1) or m.group(2)
            qno = int(raw)
            if 1 <= qno <= n:
                positions.append((m.start(), m.end(), qno))
        except (ValueError, IndexError, TypeError):
            pass

    positions.sort(key=lambda x: x[0])

    if len(positions) >= 2:
        # Deduplicate adjacent same-number matches
        seen = set()
        deduped = []
        for pos in positions:
            if pos[2] not in seen:
                seen.add(pos[2])
                deduped.append(pos)
        positions = deduped

        for i, (start, end, qno) in enumerate(positions):
            next_start = positions[i + 1][0] if i + 1 < len(positions) else len(text)
            ans = text[end:next_start].strip()
            if ans and len(ans) > 1:
                answers[qno] = ans
    else:
        # Fallback: split on double newlines (paragraphs)
        paragraphs = [p.strip() for p in re.split(r'\n\s*\n', text) if len(p.strip()) > 5]
        # Skip short header-like lines (roll numbers, names, dates etc.)
        content_paras = [p for p in paragraphs if len(p) > 15]
        for idx, para in enumerate(content_paras[:n]):
            answers[idx + 1] = para

    return answers


def extraction_confidence(text: str, n: int) -> float:
    """Return fraction of questions successfully extracted (0.0 – 1.0)."""
    if n <= 0:
        return 0.0
    answers = extract_answers(text, n)
    found   = sum(1 for v in answers.values() if v and len(v) > 5)
    return found / n
