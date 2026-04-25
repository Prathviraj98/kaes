import re, unicodedata

_KAN_DIGITS = {"\u0CE6":"0","\u0CE7":"1","\u0CE8":"2","\u0CE9":"3","\u0CEA":"4",
               "\u0CEB":"5","\u0CEC":"6","\u0CED":"7","\u0CEE":"8","\u0CEF":"9"}

def _norm(t):
    t = unicodedata.normalize("NFKC", t)
    for k,v in _KAN_DIGITS.items(): t = t.replace(k,v)
    return t

_INFO_PATS = {
    "name"        : [r"(?:Name|NAME|\u0cb9\u0cc6\u0cb8\u0cb0\u0cc1|Student\s*Name)\s*[:\-]\s*(.+)"],
    "usn"         : [r"(?:USN|Reg\.?\s*No|Roll\.?\s*No)\s*[:\-]\s*([A-Z0-9\s]+)",
                     r"\b(\d[A-Z]{2}\d{2}[A-Z]{2}\d{3})\b"],
    "roll_number" : [r"(?:Roll\s*No|Serial\s*No)\s*[:\-]\s*(\d+)"],
    "college_name": [r"(?:College|Institution)\s*[:\-]\s*(.+)"],
    "college_code": [r"(?:College\s*Code|Inst\.?\s*Code)\s*[:\-]\s*([A-Z0-9]+)"],
    "subject_name": [r"(?:Subject|Course)\s*[:\-]\s*(.+)"],
    "subject_code": [r"(?:Subject\s*Code|Course\s*Code)\s*[:\-]\s*([A-Z0-9]+)"],
    "date"        : [r"(?:Date)\s*[:\-]\s*([\d/\-\.]+)", r"\b(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})\b"],
    "exam_time"   : [r"(?:Time)\s*[:\-]\s*([\d:\sapm]+)"],
}

def extract_student_info_regex(text):
    text = _norm(text)
    result = {k: None for k in _INFO_PATS}
    for field, pats in _INFO_PATS.items():
        for pat in pats:
            m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
            if m:
                val = (m.group(1) if m.lastindex else m.group(0)).strip()[:80]
                if val and len(val) > 1:
                    result[field] = val; break
    return result

_Q_PAT = re.compile(r"(?:^|\n)\s*(?:Q(?:uestion)?\.?\s*)?(?:Ans(?:wer)?\.?\s*)?(\d{1,2})[.)\]\s:]+", re.IGNORECASE | re.MULTILINE)

def extract_answers_regex(text, n):
    text = _norm(text)
    answers = {i: "" for i in range(1, n+1)}
    positions = []
    for m in _Q_PAT.finditer(text):
        try:
            qno = int(m.group(1))
            if 1 <= qno <= n:
                positions.append((m.start(), m.end(), qno))
        except (ValueError, IndexError):
            pass
    positions.sort(key=lambda x: x[0])
    for i, (start, end, qno) in enumerate(positions):
        next_start = positions[i+1][0] if i+1 < len(positions) else len(text)
        ans = text[end:next_start].strip()
        if ans and len(ans) > 1:
            answers[qno] = ans
    return answers

def confidence(text, n):
    answers = extract_answers_regex(text, n)
    found   = sum(1 for v in answers.values() if v and len(v) > 5)
    return found / n if n > 0 else 0.0
