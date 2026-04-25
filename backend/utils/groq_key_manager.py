"""
Groq Key Manager — Rotates across 3 Groq API keys automatically.
Mirrors the existing OllamaCloud key-rotation pattern.

Priority logic:
  - Returns the first key NOT in cooldown.
  - On 429 rate-limit: blacklist key for 60s, try next.
  - On 401/403 auth error: blacklist key for 24h.
  - On session/daily-quota: blacklist key for 1h.
"""
import time
import threading
from typing import Optional

_KEY_RL: dict  = {}   # key -> epoch when cooldown expires
_lock = threading.Lock()


def _all_keys() -> list[str]:
    try:
        import config
        return list(getattr(config, "GROQ_KEYS", []))
    except Exception:
        return []


def active_key() -> Optional[str]:
    """Return the first Groq key not in cooldown, or None."""
    now = time.time()
    with _lock:
        for key in _all_keys():
            if _KEY_RL.get(key, 0) <= now:
                return key
    return None


def blacklist(key: str, seconds: int = 60, reason: str = "rate limit"):
    with _lock:
        _KEY_RL[key] = time.time() + seconds
    mins = seconds // 60
    print(f"[GroqKeyMgr] Key ...{key[-8:]} on cooldown {mins}m ({reason})")
    remaining = [k for k in _all_keys() if _KEY_RL.get(k, 0) <= time.time()]
    if remaining:
        print(f"[GroqKeyMgr] Rotating to next key ...{remaining[0][-8:]}")
    else:
        print("[GroqKeyMgr] All Groq keys exhausted — waiting for cooldown")


def is_available() -> bool:
    return active_key() is not None


def key_status() -> dict:
    now = time.time()
    result = {}
    for k in _all_keys():
        until = _KEY_RL.get(k, 0)
        result[f"...{k[-8:]}"] = "available" if until <= now else f"cooldown {int(until-now)}s"
    return result
