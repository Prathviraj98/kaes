"""
Cover Page Extractor — reads printed English labels from Kannada answer sheet front page.
Provider priority: Groq (3 keys) → OllamaCloud (3 keys) → Gemini (3 keys) → OpenAI → OCR
No local LLMs.
"""
import sys, pathlib, json, re, base64, io, time
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

STRICT_JSON_PROMPT = """You are reading a Karnataka University EXAM ANSWER SHEET COVER PAGE.
The page has printed English labels with handwritten English values.
Extract these 7 fields:
1. name: Student name in English (one or two words). Examples: Rohit, Yash, Prem, Rahul Kumar
2. usn: University register number. Format: 1MS30MC007 (digit+2letters+2digits+2-3letters+3-4digits)
3. subject_name: Subject name. Usually "Kannada" for this college.
4. subject_code: Subject code like MCA1 (letters+digit).
5. question_paper_number: Exactly 6 digits at very top. Examples: 786007, 786008.
6. college_code: College code like E0006.
7. date: Exam date.
RULES: Return ONLY valid JSON. If uncertain return null.
{"name":null,"usn":null,"subject_name":null,"subject_code":null,"question_paper_number":null,"college_code":null,"date":null}"""

_RL = {}   # provider rate-limit cache


def _is_rl(p):
    u = _RL.get(p, 0)
    if time.time() < u:
        print(f"[Cover] {p} cooldown {int(u-time.time())}s")
        return True
    return False


def _set_rl(p, s=60):
    _RL[p] = time.time() + s
    print(f"[Cover] {p} backing off {s}s")


def _resize(ib, px=1600):
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(ib)).convert("RGB")
        if max(img.size) > px:
            img.thumbnail((px, px), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=93)
        return buf.getvalue()
    except Exception:
        return ib


def _pj(text):
    if not text:
        return None
    t = str(text).strip()
    t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.MULTILINE | re.IGNORECASE)
    t = re.sub(r"\s*```\s*$", "", t, flags=re.MULTILINE)
    s, e = t.find("{"), t.rfind("}")
    if s != -1 and e != -1 and e > s:
        try:
            return json.loads(re.sub(r",\s*([\]}])", r"\1", t[s:e+1]))
        except Exception:
            pass
    try:
        return json.loads(t)
    except Exception:
        return None


def _validate(d):
    if not d:
        return {}
    BAD = {None, "", "null", "NULL", "N/A", "n/a", "none", "None", "NONE", "undefined", "nan"}
    GBG = re.compile(r"fl{2,}|fah|_[a-z]|^[_\.\-]|^(Date|Code|Name|Subject|USN|College|MCA$)$", re.I)
    r = {}

    n = d.get("name")
    if n and str(n) not in BAD:
        n = str(n).strip().strip("._-")
        SKIP = {"msrit", "rvce", "bit", "pes", "bmsce", "college", "subject", "unknown",
                "institution", "name", "usn", "date", "code", "kannada", "mca", "mca1", "e0006"}
        # Allow "First Last" — count letters and single internal space
        alpha = sum(c.isalpha() for c in n)
        if 2 <= len(n) <= 40 and alpha / max(len(n), 1) >= 0.55 and n.lower() not in SKIP and not GBG.search(n):
            r["name"] = " ".join(p.upper() for p in n.split())

    usn = d.get("usn")
    if usn and str(usn) not in BAD:
        usn = str(usn).strip().upper().replace(" ", "").replace("|", "")
        usn = usn.replace("O", "0")
        if usn and usn[0] == "I": usn = "1" + usn[1:]
        if len(usn) >= 3 and usn[1] == "5": usn = usn[0] + "S" + usn[2:]
        if len(usn) >= 3 and usn[2] == "5": usn = usn[:2] + "S" + usn[3:]
        if re.match(r"^\d[A-Z]{2}\d{2}[A-Z]{2,3}\d{3,4}$", usn):
            r["usn"] = usn

    sn = d.get("subject_name")
    if sn and str(sn) not in BAD:
        sn = str(sn).strip().lstrip("_-. ")
        sn = re.split(r"[:\[\]@#$%_]", sn)[0].strip()
        alpha = sum(c.isalpha() for c in sn)
        if 2 <= len(sn) <= 30 and alpha / max(len(sn), 1) >= 0.7 and not GBG.search(sn):
            r["subject_name"] = sn.capitalize()

    sc = d.get("subject_code")
    if sc and str(sc) not in BAD:
        sc = re.sub(r"\s+", "", str(sc).strip().upper())
        sc = re.sub(r"([A-Z]+)(\d)\2+$", r"\1\2", sc)
        if re.match(r"^[A-Z]{2,4}\d{1,3}$", sc) and sc not in {"DATE", "CODE", "NAME", "USN", "NONE"}:
            r["subject_code"] = sc

    qp = d.get("question_paper_number")
    if qp and str(qp) not in BAD:
        qp = re.sub(r"\D", "", str(qp))
        if len(qp) == 6:
            r["question_paper_number"] = qp

    cc = d.get("college_code")
    if cc and str(cc) not in BAD:
        cc = re.sub("[^A-Z0-9]", "", str(cc).replace("$", "6").upper())
        if 2 <= len(cc) <= 8 and not re.match(r"^(FL|FA|RA|KE)", cc):
            r["college_code"] = cc

    dt = d.get("date")
    if dt and str(dt) not in BAD and re.search(r"\d{4,}", str(dt)):
        r["date"] = str(dt).strip()

    r["college_name"] = None
    return r


# ── Provider functions ────────────────────────────────────────────────────────

def _groq(ib):
    """
    FIX v7: Tries ALL configured Groq keys directly — ignores cooldown state.
    Vision (llama-4-scout) has SEPARATE rate limits from text (llama-3.3-70b).
    Text scoring key exhaustion must NOT block cover page extraction.
    """
    try:
        import config, httpx
        from openai import OpenAI
        from utils.groq_key_manager import _all_keys, blacklist

        all_keys = _all_keys()
        if not all_keys:
            return None

        img = _resize(ib, 1024)
        b64 = base64.b64encode(img).decode()

        for key in all_keys:  # FIX: iterate all keys, ignore cooldown
            try:
                cl = OpenAI(api_key=key, base_url=config.GROQ_BASE_URL,
                            http_client=httpx.Client(timeout=45))
                print(f"[Cover] Groq/{config.GROQ_VISION} (key ...{key[-8:]})...")
                rsp = cl.chat.completions.create(
                    model=config.GROQ_VISION, temperature=0, max_tokens=512,
                    messages=[{"role": "user", "content": [
                        {"type": "text", "text": STRICT_JSON_PROMPT},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
                    ]}]
                )
                d = _pj(rsp.choices[0].message.content)
                if d:
                    rv = _validate(d)
                    if rv.get("name") or rv.get("usn"):
                        print(f"[Cover] Groq OK: name={rv.get('name')!r} usn={rv.get('usn')!r}")
                        return rv
            except Exception as ex:
                err = str(ex)
                print(f"[Cover] Groq key ...{key[-8:]}: {err[:80]}")
                if "429" in err or "rate_limit" in err.lower():
                    blacklist(key, 30, "vision rate limit")
                    continue
                if "401" in err or "403" in err:
                    blacklist(key, 86400, "auth error")
                    continue
                continue
    except Exception as e:
        print(f"[Cover] Groq init: {e}")
    return None

def _ollama_cloud(ib):
    """OllamaCloud vision — SECONDARY, 3-key rotation."""
    try:
        from utils.ollama_cloud import vision_call, is_available
        if not is_available():
            return None
        text = vision_call(ib, STRICT_JSON_PROMPT)
        if text:
            d = _pj(text)
            if d:
                r = _validate(d)
                if r.get("name") or r.get("usn"):
                    print(f"[Cover] OllamaCloud OK: name={r.get('name')!r} usn={r.get('usn')!r}")
                    return r
    except Exception as e:
        print(f"[Cover] OllamaCloud: {e}")
    return None


def _gemini(ib):
    """Gemini — TERTIARY, 3-key rotation."""
    try:
        import config
        from google.genai import types
        from utils.gemini_key_manager import active_key, blacklist, get_client, is_available

        if not is_available():
            return None

        img = _resize(ib, 1600)

        for attempt in range(len(config.GEMINI_KEYS) + 1):
            key = active_key()
            if not key:
                return None
            try:
                cl = get_client(key)
                for m in config.GEMINI_MODELS:
                    try:
                        print(f"[Cover] Gemini/{m} (key ...{key[-8:]})...")
                        rsp = cl.models.generate_content(
                            model=m,
                            contents=[STRICT_JSON_PROMPT,
                                      types.Part.from_bytes(data=img, mime_type="image/jpeg")],
                            config=types.GenerateContentConfig(
                                temperature=0, max_output_tokens=512,
                                http_options=types.HttpOptions(timeout=45000)
                            )
                        )
                        d = _pj(rsp.text)
                        if d:
                            r = _validate(d)
                            if r.get("name") or r.get("usn"):
                                print(f"[Cover] Gemini/{m} OK: name={r.get('name')!r} usn={r.get('usn')!r}")
                                return r
                    except Exception as ex:
                        merr = str(ex)
                        print(f"[Cover] Gemini/{m}: {merr[:80]}")
                        if "429" in merr or "RESOURCE_EXHAUSTED" in merr:
                            blacklist(key, 120, "rate limit")
                            break
                        if "401" in merr or "403" in merr or "PERMISSION_DENIED" in merr:
                            blacklist(key, 86400, "auth error")
                            break
                        if "404" in merr:
                            continue
            except Exception as ex:
                print(f"[Cover] Gemini key error: {str(ex)[:80]}")
                if key:
                    blacklist(key, 60, "error")
    except Exception as e:
        print(f"[Cover] Gemini init: {e}")
    return None


def _openai(ib):
    """OpenAI — LAST RESORT (paid)."""
    if _is_rl("openai"):
        return None
    try:
        import config, httpx
        from openai import OpenAI
        if not config.OPENAI_API_KEY:
            return None
        img = _resize(ib, 1600)
        b64 = base64.b64encode(img).decode()
        cl  = OpenAI(api_key=config.OPENAI_API_KEY, http_client=httpx.Client(timeout=45))
        for m in config.OPENAI_MODELS:
            try:
                print(f"[Cover] OpenAI/{m}...")
                rsp = cl.chat.completions.create(
                    model=m, temperature=0, max_tokens=512,
                    messages=[{"role": "user", "content": [
                        {"type": "text", "text": STRICT_JSON_PROMPT},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/jpeg;base64,{b64}", "detail": "high"}}
                    ]}]
                )
                d = _pj(rsp.choices[0].message.content)
                if d:
                    r = _validate(d)
                    if r.get("name") or r.get("usn"):
                        print(f"[Cover] OpenAI/{m} OK: name={r.get('name')!r} usn={r.get('usn')!r}")
                        return r
            except Exception as ex:
                err = str(ex)
                print(f"[Cover] OpenAI/{m}: {err[:80]}")
                if "429" in err:
                    _set_rl("openai", 120)
                    return None
                if "401" in err or "403" in err:
                    return None
    except Exception as e:
        print(f"[Cover] OpenAI init: {e}")
    return None


def _ocr_cover(img_bytes):
    """Pure offline OCR fallback — always works, zero cloud dependencies."""
    try:
        import pytesseract
        from PIL import Image
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        w, h = img.size
        if max(w, h) < 1000:
            img = img.resize((w * 2, h * 2), Image.LANCZOS)
        ocr_text = pytesseract.image_to_string(img, lang="eng")
        if not ocr_text.strip():
            return None
        print(f"[Cover] OCR extracted ({len(ocr_text)} chars)")
        result = {}
        m = re.search(r"\b(\d[A-Z]{2}\d{2}[A-Z]{2,3}\d{3,4})\b", ocr_text.upper())
        if m:
            result["usn"] = m.group(1)
        m = re.search(
            r"(?:Name|Student|Name\s+of\s+the\s+Student)[:\s]+"
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?|[A-Z]{2,20}(?:\s+[A-Z]{2,20})?)",
            ocr_text,
            re.IGNORECASE,
        )
        if m:
            result["name"] = m.group(1).strip()
        m = re.search(r"\b([A-Z]{2,4}\d{1,3})\b", ocr_text.upper())
        if m:
            result["subject_code"] = m.group(1)
        m = re.search(r"\b(7\d{5})\b", ocr_text)
        if m:
            result["question_paper_number"] = m.group(1)
        result["subject_name"] = "Kannada"
        result["college_name"] = None
        if result.get("name") or result.get("usn"):
            print(f"[Cover] OCR OK: name={result.get('name')!r} usn={result.get('usn')!r}")
            return result
    except Exception as e:
        print(f"[Cover] OCR: {e}")
    return None


def _try_all_cover_providers(img_bytes):
    """Try providers in order: Groq → OllamaCloud → Gemini → OpenAI → OCR."""
    for name, fn in [
        ("Groq",        _groq),
        ("OllamaCloud", _ollama_cloud),
        ("Gemini",      _gemini),
        ("OpenAI",      _openai),
        ("OCR",         _ocr_cover),
    ]:
        try:
            r = fn(img_bytes)
            if r and (r.get("name") or r.get("usn")):
                return r
        except Exception as e:
            print(f"[Cover] {name}: {e}")
    return None


def _cover_shortest_wait():
    try:
        import utils.ollama_cloud as oc
        now   = time.time()
        waits = [u - now for u in list(oc._KEY_RL.values()) if u > now]
        return min(waits) if waits else 0
    except Exception:
        return 0


def extract_cover_page(img_bytes, ocr_text=None):
    """Main entry point. Groq→OllamaCloud→Gemini→OpenAI→OCR."""
    if not img_bytes:
        return {}
    r = _try_all_cover_providers(img_bytes)
    if r:
        return r
    # Single retry after short cooldown
    wait = _cover_shortest_wait()
    if 0 < wait <= 65:
        print(f"[Cover] retry — waiting {int(wait)}s...")
        time.sleep(wait + 2)
        r = _try_all_cover_providers(img_bytes)
        if r:
            return r
    print("[Cover] All providers failed — using filename as identifier")
    return {}


def merge_with_regex_fallback(vision, regex):
    fields = ["name", "usn", "subject_name", "subject_code", "question_paper_number",
              "college_code", "date", "college_name", "roll_number", "exam_time"]
    result = {f: None for f in fields}
    for f in fields:
        v = regex.get(f)
        if v not in (None, "", "null", "NULL"):
            result[f] = v
    for f in fields:
        v = vision.get(f)
        if v not in (None, "", "null", "NULL"):
            result[f] = v
    result["college_name"] = None
    return result
