"""
Evaluator — passes pdf_bytes + page_idx to answer_extractor for page caching.
Also hardens cover extraction: never returns UNKNOWN-* if filename has USN pattern.
"""
import sys, pathlib, concurrent.futures
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))


def _score_one(args):
    row, merged = args
    from utils.ai_client import score_answer
    qno = int(row['question_no'])
    sa  = merged.get(qno, '').strip()
    ai  = score_answer(str(row['question']), str(row['model_answer']), sa, float(row['max_marks']))
    return {
        'question_no':          qno,
        'question_text':        str(row['question']),
        'model_answer':         str(row['model_answer']),
        'student_answer':       sa,
        'max_marks':            float(row['max_marks']),
        'marks_awarded':        ai['marks_awarded'],
        'percentage':           ai['percentage'],
        'feedback':             ai.get('feedback', ''),
        'key_concepts_matched': ai.get('key_concepts_matched', []),
        'key_concepts_missing': ai.get('key_concepts_missing', []),
        'tfidf_score':          ai.get('offline_components', {}).get('tfidf', 0)
                                if 'offline_components' in ai else 0,
    }


def _extract_page(args):
    """Extract answers from one page — passes pdf_bytes for persistent caching."""
    pi, page, n, pf, pdf_bytes = args
    from utils.answer_extractor import extract_answers_vision
    from utils.ai_client import extract_answers
    page_answers = {}
    img = page.get('image')
    pt  = (page.get('text') or '').strip()
    if img:
        va = extract_answers_vision(img, n, f'{pf} p{pi+1}',
                                    pdf_bytes=pdf_bytes, page_idx=pi)
        page_answers.update({k: v for k, v in va.items() if v and v.strip()})
    if pt and len(pt) > 20:
        try:
            ta = extract_answers(pt, n)
            for k, v in ta.items():
                if v and v.strip() and k not in page_answers:
                    page_answers[k] = v
        except Exception:
            pass
    return page_answers, pt


def _usn_from_filename(fname: str) -> str | None:
    from utils.helpers import usn_from_filename
    return usn_from_filename(fname)


def _valid_vtu_usn(usn: str) -> bool:
    from utils.helpers import valid_vtu_usn
    return valid_vtu_usn(usn)


def peek_student_usn(pb: bytes, pf: str) -> str | None:
    """Read USN from filename or cover page only — avoids full answer-sheet OCR."""
    from core.extractor import extract_pdf
    from utils.cover_extractor import extract_cover_page, merge_with_regex_fallback
    from utils.helpers import normalize_usn, usn_from_filename, valid_vtu_usn

    fn_usn = usn_from_filename(pf)
    if fn_usn and valid_vtu_usn(fn_usn):
        return fn_usn

    try:
        from nlp.regex_parser import extract_student_info_from_multiline
    except ImportError:
        try:
            from nlp.regex_parser import extract_student_info as extract_student_info_from_multiline
        except ImportError:
            extract_student_info_from_multiline = lambda t: {}

    ext = extract_pdf(pb)
    fp = ext['front_page']
    img = fp.get('image')
    student = extract_cover_page(img) if img else {}

    fp_text = (fp.get('text') or '').strip()
    if fp_text:
        try:
            rr = extract_student_info_from_multiline(fp_text)
            rr['college_name'] = None
            if valid_vtu_usn(rr.get('usn', '')) or _plausible_regex_name(
                str(rr.get('name', '') or '')
            ):
                student = merge_with_regex_fallback(student, rr)
        except Exception:
            pass

    usn = normalize_usn(student.get('usn') or '')
    return usn if usn and valid_vtu_usn(usn) else None


def _plausible_regex_name(name: str) -> bool:
    """True if OCR/regex student name is worth merging (not a form label)."""
    import re
    if not name or not str(name).strip():
        return False
    n = str(name).strip()
    if len(n) < 2 or len(n) > 50:
        return False
    skip = {
        "name", "student", "subject", "usn", "college", "date", "code",
        "kannada", "signature", "male", "female", "exam", "paper", "msrit",
        "rvce", "bit", "pes", "bmsce", "institution", "university",
    }
    if n.lower() in skip:
        return False
    letters = sum(c.isalpha() for c in n)
    if letters / max(len(n), 1) < 0.55:
        return False
    if re.search(r"^(subject|course|paper|college)\s*[:]", n, re.I):
        return False
    return True


def evaluate_student(pb: bytes, pf: str, rows: list) -> dict:
    from core.extractor import extract_pdf
    from utils.ai_client import extract_answers
    from utils.cover_extractor import extract_cover_page, merge_with_regex_fallback

    try:
        from nlp.regex_parser import extract_student_info_from_multiline
    except ImportError:
        try:
            from nlp.regex_parser import extract_student_info as extract_student_info_from_multiline
        except ImportError:
            extract_student_info_from_multiline = lambda t: {}

    try:
        ext         = extract_pdf(pb)
        fp          = ext['front_page']
        answer_pages = ext['answer_pages'] or [fp]
        img         = fp.get('image')

        print(f'[Evaluator] {pf}: cover extraction...')
        student = extract_cover_page(img) if img else {}
        student['college_name'] = None

        # Regex fallback: merge OCR front-page text when vision missed fields.
        # Previously we only merged when regex had a VTU USN — names alone were dropped.
        fp_text = (fp.get('text') or '').strip()
        if fp_text:
            try:
                rr = extract_student_info_from_multiline(fp_text)
                rr['college_name'] = None
                if _valid_vtu_usn(rr.get('usn', '')) or _plausible_regex_name(
                    str(rr.get('name', '') or '')
                ):
                    student = merge_with_regex_fallback(student, rr)
            except Exception:
                pass

        # HARDENED: If USN still missing, try parsing filename (e.g. 1MS30MC007_Rohit.pdf)
        if not student.get('usn'):
            fn_usn = _usn_from_filename(pf)
            if fn_usn:
                student['usn'] = fn_usn
                print(f'[Evaluator] {pf}: USN from filename → {fn_usn}')

        print(f"[Evaluator] {pf}: name={student.get('name')!r} "
              f"usn={student.get('usn')!r} sub={student.get('subject_name')!r}")

        n      = len(rows)
        merged = {}
        all_text = ''

        # Sequential page extraction — pass pdf_bytes for page cache
        for pi, page in enumerate(answer_pages):
            page_answers, pt = _extract_page((pi, page, n, pf, pb))
            if pt:
                all_text += ('\n\n' if all_text else '') + pt
            for k, v in page_answers.items():
                if v and v.strip() and k not in merged:
                    merged[k] = v
            if pi < len(answer_pages) - 1:
                import time
                time.sleep(8)

        found = sum(1 for v in merged.values() if v)
        if found < n // 2 and all_text:
            print(f'[Evaluator] {pf}: {found}/{n} found, retrying combined text...')
            comb = extract_answers(all_text, n)
            for k, v in comb.items():
                if v and v.strip() and k not in merged:
                    merged[k] = v
            found = sum(1 for v in merged.values() if v)

        for row in rows:
            if int(row['question_no']) not in merged:
                merged[int(row['question_no'])] = ''

        print(f'[Evaluator] {pf}: {found}/{n} answers → scoring...')

        # Score all questions (sequential — DB cache makes this fast on re-runs)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            qr = list(pool.map(_score_one, [(row, merged) for row in rows]))
        qr.sort(key=lambda x: x['question_no'])

        return {
            'student':           student,
            'question_results':  qr,
            'pdf_filename':      pf,
            'extraction_method': ext['extraction_method'],
            'error':             None,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {'student': {}, 'question_results': [], 'pdf_filename': pf, 'error': str(e)}
