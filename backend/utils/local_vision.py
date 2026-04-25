"""
Local Vision — DISABLED.
User has uninstalled local LLMs. All functions return empty results immediately.
"""

def is_ollama_running():
    return False

def ollama_vision(img_bytes, prompt):
    return None

def easyocr_extract(img_bytes, n):
    return {}

def has_kannada(text):
    return any(0x0C80 <= ord(c) <= 0x0CFF for c in (text or ""))

def is_valid_answer(text):
    return bool(text and len(text.strip()) >= 3 and has_kannada(text))
