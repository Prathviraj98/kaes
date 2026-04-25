"""
Cloud Vision Engine — Key-rotating multi-provider pipeline.
Priority: Groq (3 keys) → OllamaCloud (3 keys) → Gemini (3 keys) → OpenAI
All local LLM calls removed.
"""
import sys, pathlib, base64, io, time
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

_rate_limited_until = {}   # kept for backward compat with answer_extractor.py

def _is_rate_limited(provider):
    until = _rate_limited_until.get(provider, 0)
    if time.time() < until:
        print(f"[CloudVision] {provider} cooldown {int(until-time.time())}s, skipping")
        return True
    return False

def _set_rate_limited(provider, seconds=60):
    _rate_limited_until[provider] = time.time() + seconds

def _resize(img_bytes, max_px=1024):
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        if max(img.size) > max_px:
            img.thumbnail((max_px, max_px), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90)
        return buf.getvalue()
    except Exception:
        return img_bytes


# ── Groq Vision — PRIMARY (3-key rotation) ───────────────────────────────────

def _call_groq(img_bytes, prompt):
    """Groq llama-4-scout — fastest, proven Kannada vision, 3 keys rotating."""
    try:
        import config, httpx
        from openai import OpenAI
        from utils.groq_key_manager import active_key, blacklist, is_available

        if not is_available():
            print("[CloudVision] All Groq keys exhausted")
            return None

        img = _resize(img_bytes, 1024)
        b64 = base64.b64encode(img).decode()

        for attempt in range(len(config.GROQ_KEYS) + 1):
            key = active_key()
            if not key:
                print("[CloudVision] All Groq keys exhausted")
                return None

            try:
                cl = OpenAI(
                    api_key=key,
                    base_url=config.GROQ_BASE_URL,
                    http_client=httpx.Client(timeout=config.CLOUD_TIMEOUT)
                )
                print(f"[CloudVision] Groq/{config.GROQ_VISION} (key ...{key[-8:]})...")
                rsp = cl.chat.completions.create(
                    model=config.GROQ_VISION,
                    temperature=0, max_tokens=1500,
                    messages=[{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}
                    ]}]
                )
                text = rsp.choices[0].message.content
                if text and text.strip():
                    print(f"[CloudVision] Groq OK ({len(text)} chars)")
                    return text

            except Exception as ex:
                err = str(ex)
                print(f"[CloudVision] Groq: {err[:120]}")
                if "401" in err or "403" in err or "invalid" in err.lower():
                    blacklist(key, 86400, "invalid key")
                elif "429" in err or "rate_limit" in err.lower():
                    blacklist(key, 60, "rate limit")
                elif "session" in err.lower():
                    blacklist(key, 3600, "session limit")
                else:
                    blacklist(key, 30, "error")
                continue

    except Exception as e:
        print(f"[CloudVision] Groq init: {e}")
    return None


# ── OllamaCloud Vision — SECONDARY (3-key rotation) ──────────────────────────

def _call_ollama_cloud(img_bytes, prompt):
    """OllamaCloud — authenticated, 3 keys rotating."""
    try:
        from utils.ollama_cloud import vision_call, is_available
        if not is_available():
            return None
        print("[CloudVision] OllamaCloud...")
        result = vision_call(img_bytes, prompt)
        if result:
            print(f"[CloudVision] OllamaCloud OK ({len(result)} chars)")
        return result
    except Exception as e:
        print(f"[CloudVision] OllamaCloud: {e}")
        return None


# ── Gemini Vision — TERTIARY (3-key rotation) ────────────────────────────────

def _call_gemini(img_bytes, prompt):
    """Gemini 2.0-flash — 3 keys rotating, free 1500 req/day/key."""
    try:
        import config
        from google.genai import types
        from utils.gemini_key_manager import active_key, blacklist, get_client, is_available

        if not is_available():
            return None

        img = _resize(img_bytes, 1600)

        for attempt in range(len(config.GEMINI_KEYS) + 1):
            key = active_key()
            if not key:
                print("[CloudVision] All Gemini keys exhausted")
                return None

            try:
                cl = get_client(key)
                for model in config.GEMINI_MODELS:
                    try:
                        print(f"[CloudVision] Gemini/{model} (key ...{key[-8:]})...")
                        rsp = cl.models.generate_content(
                            model=model,
                            contents=[prompt, types.Part.from_bytes(data=img, mime_type="image/jpeg")],
                            config=types.GenerateContentConfig(
                                temperature=0, max_output_tokens=1500,
                                http_options=types.HttpOptions(timeout=config.CLOUD_TIMEOUT * 1000)
                            )
                        )
                        text = rsp.text
                        if text and text.strip():
                            print(f"[CloudVision] Gemini/{model} OK ({len(text)} chars)")
                            return text
                    except Exception as mex:
                        merr = str(mex)
                        print(f"[CloudVision] Gemini/{model}: {merr[:80]}")
                        if "429" in merr or "RESOURCE_EXHAUSTED" in merr:
                            blacklist(key, 120, "rate limit")
                            break   # try next key
                        if "401" in merr or "403" in merr or "PERMISSION_DENIED" in merr:
                            blacklist(key, 86400, "auth error")
                            break
                        if "404" in merr:
                            continue  # try next model

            except Exception as ex:
                print(f"[CloudVision] Gemini key ...{key[-8:] if key else '?'}: {str(ex)[:80]}")
                if key:
                    blacklist(key, 60, "error")

    except Exception as e:
        print(f"[CloudVision] Gemini init: {e}")
    return None


# ── OpenAI Vision — LAST RESORT (paid) ───────────────────────────────────────

def _call_openai(img_bytes, prompt):
    """OpenAI gpt-4o-mini — last resort, paid."""
    if _is_rate_limited("openai"):
        return None
    try:
        import config, httpx
        from openai import OpenAI
        if not config.OPENAI_API_KEY:
            return None
        img = _resize(img_bytes, 1600)
        b64 = base64.b64encode(img).decode()
        cl  = OpenAI(api_key=config.OPENAI_API_KEY,
                     http_client=httpx.Client(timeout=config.CLOUD_TIMEOUT))
        for m in config.OPENAI_MODELS:
            try:
                print(f"[CloudVision] OpenAI/{m}...")
                rsp = cl.chat.completions.create(
                    model=m, temperature=0, max_tokens=1500,
                    messages=[{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/jpeg;base64,{b64}", "detail": "high"}}
                    ]}]
                )
                text = rsp.choices[0].message.content
                if text and text.strip():
                    print(f"[CloudVision] OpenAI/{m} OK ({len(text)} chars)")
                    return text
            except Exception as ex:
                err = str(ex)
                print(f"[CloudVision] OpenAI/{m}: {err[:80]}")
                if "429" in err:
                    _set_rate_limited("openai", 120)
                    return None
                if "401" in err or "403" in err:
                    return None
    except Exception as e:
        print(f"[CloudVision] OpenAI init: {e}")
    return None


# ── Unified cascade ───────────────────────────────────────────────────────────

def vision_call(img_bytes, prompt, retries=1):
    """
    Groq (3 keys) → OllamaCloud (3 keys) → Gemini (3 keys) → OpenAI.
    No local LLMs.
    """
    for attempt in range(retries + 1):
        for name, fn in [
            ("Groq",        _call_groq),
            ("OllamaCloud", _call_ollama_cloud),
            ("Gemini",      _call_gemini),
            ("OpenAI",      _call_openai),
        ]:
            try:
                result = fn(img_bytes, prompt)
                if result:
                    return result
            except Exception as e:
                print(f"[CloudVision] {name} exception: {e}")

        if attempt < retries:
            wait = 10 * (attempt + 1)
            print(f"[CloudVision] All providers failed — retry {attempt+2}/{retries+1} in {wait}s...")
            time.sleep(wait)

    return ""
