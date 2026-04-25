"""
Gemini Key Manager — Rotates across 3 Gemini API keys automatically.
Uses the same pattern as OllamaCloud and Groq key managers.

Free tier: gemini-2.0-flash → 1,500 req/day/key  →  4,500 req/day total.
On 429 RESOURCE_EXHAUSTED: blacklist key for 2min, try next key.
"""
import time
import threading
from typing import Optional

_KEY_RL: dict  = {}
_CLIENTS: dict = {}   # key -> genai.Client singleton
_lock = threading.Lock()


def _all_keys() -> list[str]:
    try:
        import config
        return list(getattr(config, "GEMINI_KEYS", []))
    except Exception:
        return []


def active_key() -> Optional[str]:
    now = time.time()
    with _lock:
        for key in _all_keys():
            if _KEY_RL.get(key, 0) <= now:
                return key
    return None


def get_client(key: str):
    """Return (or create) a singleton genai.Client for the given key."""
    if key not in _CLIENTS:
        from google import genai
        _CLIENTS[key] = genai.Client(api_key=key)
    return _CLIENTS[key]


def blacklist(key: str, seconds: int = 120, reason: str = "rate limit"):
    with _lock:
        _KEY_RL[key] = time.time() + seconds
    print(f"[GeminiKeyMgr] Key ...{key[-8:]} cooldown {seconds//60}m ({reason})")
    remaining = [k for k in _all_keys() if _KEY_RL.get(k, 0) <= time.time()]
    if remaining:
        print(f"[GeminiKeyMgr] Rotating to ...{remaining[0][-8:]}")
    else:
        print("[GeminiKeyMgr] All Gemini keys exhausted")


def is_available() -> bool:
    return active_key() is not None


def key_status() -> dict:
    now = time.time()
    return {
        f"...{k[-8:]}": "available" if _KEY_RL.get(k, 0) <= now else f"cooldown {int(_KEY_RL[k]-now)}s"
        for k in _all_keys()
    }


def pre_batch_check() -> dict:
    """
    FIX: Call before every batch to detect exhausted Gemini keys early.
    Logs a warning if all keys are in cooldown so user can wait or re-reserve.
    """
    status = key_status()
    available = [k for k, v in status.items() if v == "available"]
    if not available:
        import warnings
        warnings.warn(
            "[GeminiKeyMgr] PRE-BATCH WARNING: All Gemini keys are in cooldown. "
            "Batch will run without Gemini vision/text. Reserve these keys "
            "exclusively for evaluation runs to avoid mid-batch 429 exhaustion.",
            stacklevel=2
        )
        print("[GeminiKeyMgr] Pre-batch check: 0 keys available — Gemini disabled for this batch")
    else:
        print(f"[GeminiKeyMgr] Pre-batch check: {len(available)}/{len(status)} key(s) available")
    return status
