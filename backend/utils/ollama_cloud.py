import sys, pathlib, base64, io, time, threading
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

# ── State ─────────────────────────────────────────────────────────────
_RL        = {}   # global rate-limit until {label -> epoch}
_MODEL_TO  = {}   # per-model timeout cooldown {model -> epoch}
_CLIENTS   = {}   # key -> OpenAI client (one per key)
_KEY_RL    = {}   # per-key backoff until {key -> epoch}
_SEM       = threading.Semaphore(2)  # max 2 concurrent API calls


# ── Key management ────────────────────────────────────────────────────

def _all_keys():
    """Return all configured API keys from config.OLLAMA_CLOUD_KEYS."""
    try:
        import config
        keys = getattr(config, 'OLLAMA_CLOUD_KEYS', [])
        if keys:
            return keys
        # Fallback: single key
        k = (getattr(config, 'OLLAMA_CLOUD_KEY', '') or '').strip()
        return [k] if k and k != 'your_key_here' else []
    except Exception:
        return []

def _active_key():
    """Return the first key NOT in rate-limit cooldown. None if all exhausted."""
    now = time.time()
    for key in _all_keys():
        if _KEY_RL.get(key, 0) <= now:
            return key
    return None

def _blacklist_key(key, seconds=3600, reason='session limit'):
    """Put a specific key in cooldown (default 1h for session limits)."""
    _KEY_RL[key] = time.time() + seconds
    print(f'[OllamaCloud] Key ...{key[-6:]} on cooldown for {seconds//60}min ({reason})')
    # Log remaining available keys
    remaining = [k for k in _all_keys() if _KEY_RL.get(k, 0) <= time.time()]
    if remaining:
        print(f'[OllamaCloud] Rotating to next key (...{remaining[0][-6:]})')
    else:
        print('[OllamaCloud] All keys exhausted — no fallback available')


def _get_client(key):
    """Get (or create) a singleton OpenAI client for a specific key."""
    global _CLIENTS
    if key not in _CLIENTS:
        import config, httpx
        from openai import OpenAI
        _CLIENTS[key] = OpenAI(
            api_key=key,
            base_url='https://ollama.com/v1',
            default_headers={'Authorization': 'Bearer ' + key},
            http_client=httpx.Client(timeout=120)
        )
    return _CLIENTS[key]


# ── Helpers ───────────────────────────────────────────────────────────

def _is_rl(label):
    u = _RL.get(label, 0)
    if time.time() < u:
        print(f'[OllamaCloud] {label} cooldown {int(u - time.time())}s')
        return True
    return False

def _set_rl(label, s=60):
    _RL[label] = time.time() + s

def _model_timed_out(m):
    return time.time() < _MODEL_TO.get(m, 0)

def _set_model_timeout(m, s=300):
    _MODEL_TO[m] = time.time() + s
    print(f'[OllamaCloud] {m} timed out — skip {s // 60}min')

def _resize(ib, px=900):
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(ib)).convert('RGB')
        if max(img.size) > px:
            img.thumbnail((px, px), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, 'JPEG', quality=85)
        return buf.getvalue()
    except Exception:
        return ib


# ── Vision call with key rotation ────────────────────────────────────

def vision_call(img_bytes, prompt, models=None, img_px=900):
    """
    Call OllamaCloud vision. Automatically rotates to the next API key
    when one hits a session usage limit (daily quota).
    """
    import config
    # FIX: skip all calls when disabled — eliminates 24 dead 404 round-trips/batch
    if not getattr(config, "OLLAMA_CLOUD_VISION_ENABLED", False):
        return None
    if models is None:
        models = getattr(config, 'OLLAMA_CLOUD_VISION_MODELS', [])
    if not models:
        return None

    img = _resize(img_bytes, img_px)
    b64 = base64.b64encode(img).decode()

    # Try each model; on session limit, blacklist current key and retry with next
    for m in models:
        if _model_timed_out(m):
            print(f'[OllamaCloud Vision] {m} skipped (timeout cooldown)')
            continue

        for attempt in range(len(_all_keys()) + 1):   # one attempt per key
            key = _active_key()
            if not key:
                print('[OllamaCloud] All keys exhausted')
                return None

            try:
                cl = _get_client(key)
                with _SEM:
                    print(f'[OllamaCloud Vision] {m} (key ...{key[-6:]})...')
                    resp = cl.chat.completions.create(
                        model=m, temperature=0, max_tokens=1024,
                        messages=[{'role': 'user', 'content': [
                            {'type': 'text', 'text': prompt},
                            {'type': 'image_url',
                             'image_url': {'url': 'data:image/jpeg;base64,' + b64}}
                        ]}]
                    )
                text = resp.choices[0].message.content
                if text and text.strip():
                    print(f'[OllamaCloud Vision] {m} OK ({len(text)} chars)')
                    return text
                break

            except Exception as ex:
                err = str(ex)
                print(f'[OllamaCloud Vision] {m}: {err[:140]}')

                if 'timed out' in err.lower() or 'timeout' in err.lower():
                    _set_model_timeout(m, 300)
                    break  # skip this model

                if '429' in err:
                    if 'session usage limit' in err.lower() or 'session' in err.lower():
                        # Daily session quota — blacklist this key and try next
                        _blacklist_key(key, seconds=3600, reason='session limit')
                        continue  # loop → picks next key via _active_key()
                    if 'too many concurrent' in err.lower() and attempt == 0:
                        print('[OllamaCloud] concurrent limit — retrying 3s...')
                        time.sleep(3)
                        continue
                    # Standard rate limit
                    _blacklist_key(key, seconds=90, reason='rate limit')
                    continue  # try next key

                if '401' in err or '403' in err or 'unauthorized' in err.lower():
                    print(f'[OllamaCloud] Key ...{key[-6:]} unauthorized — blacklisting')
                    _blacklist_key(key, seconds=86400, reason='invalid key')
                    continue  # try next key

                if '404' in err or '400' in err:
                    break  # model not supported — try next model

                break  # unknown error — try next model

    return None


# ── Text call with key rotation ───────────────────────────────────────

def text_call(prompt, models=None, system=None):
    import config
    # FIX: skip all calls when disabled — eliminates 24 dead 404 round-trips/batch
    if not getattr(config, "OLLAMA_CLOUD_VISION_ENABLED", False):
        return None
    if models is None:
        models = getattr(config, 'OLLAMA_CLOUD_TEXT_MODELS', [])
    if not models:
        return None

    msgs = []
    if system:
        msgs.append({'role': 'system', 'content': system})
    msgs.append({'role': 'user', 'content': prompt})

    for m in models:
        for attempt in range(len(_all_keys()) + 1):
            key = _active_key()
            if not key:
                print('[OllamaCloud] All keys exhausted')
                return None
            try:
                cl = _get_client(key)
                print(f'[OllamaCloud Text] {m} (key ...{key[-6:]})...')
                resp = cl.chat.completions.create(
                    model=m, temperature=0, max_tokens=2048, messages=msgs)
                text = resp.choices[0].message.content
                if text and text.strip():
                    print(f'[OllamaCloud Text] {m} OK ({len(text)} chars)')
                    return text
                break
            except Exception as ex:
                err = str(ex)
                print(f'[OllamaCloud Text] {m}: {err[:120]}')
                if 'session usage limit' in err.lower() or ('429' in err and 'session' in err.lower()):
                    _blacklist_key(key, 3600, 'session limit'); continue
                if '429' in err:
                    _blacklist_key(key, 90, 'rate limit'); continue
                if '401' in err or '403' in err:
                    _blacklist_key(key, 86400, 'invalid key'); continue
                if '404' in err or '400' in err: break
                break
    return None


# ── Status helpers ────────────────────────────────────────────────────

def is_available():
    """True if at least one key is currently not in cooldown."""
    return _active_key() is not None

def key_status():
    """Return status of all configured keys (for debugging)."""
    now = time.time()
    status = {}
    for key in _all_keys():
        until = _KEY_RL.get(key, 0)
        if until > now:
            status[f'...{key[-6:]}'] = f'cooldown {int(until - now)}s'
        else:
            status[f'...{key[-6:]}'] = 'available'
    return status
