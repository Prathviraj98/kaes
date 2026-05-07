"""
OCR Engine — Cascade for Kannada Handwriting
=============================================
Method 1 — Tesseract OCR (Kannada script trained)
  • sudo apt install tesseract-ocr tesseract-ocr-kan  (already installed)
  • Uses kan (Kannada) + osd language models
  • Very fast, no model download needed

Method 2 — EasyOCR (Kannada + English)
  • Free, no API key, runs locally
  • Specifically supports Kannada script ('kn')
  • Slower than Tesseract but more robust to handwriting
  • Cache dir set to project-local path to avoid /home permission issues

Method 3 — LLM Vision (Gemini / Groq / Ollama)
  • Only used if FAST_MODE=0
  • Cloud API fallback — most accurate for handwriting

Usage: ocr_image(img_bytes) → str
"""
import io, sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import config as _kaes_config  # for DATA_DIR

# Writable cache dir for EasyOCR. Defaults to project root in dev, but on
# HF Spaces / containers it lives under DATA_DIR (persistent volume).
_EASYOCR_CACHE = str(pathlib.Path(_kaes_config.DATA_DIR) / '.easyocr')
os.makedirs(_EASYOCR_CACHE, exist_ok=True)

import threading
_easyocr_lock = threading.Lock()
_easyocr_reader = None   # lazy-loaded singleton

def _get_easyocr():
    import config
    global _easyocr_reader
    if not getattr(config, 'ENABLE_LOCAL_MODELS', False):
        return None
    if _easyocr_reader is None:
        with _easyocr_lock:
            if _easyocr_reader is None:
                import easyocr
                # kn = Kannada, en = English (for printed labels/USNs)
                _easyocr_reader = easyocr.Reader(
                    ['kn', 'en'],
                    gpu=False,
                    verbose=False,
                    model_storage_directory=_EASYOCR_CACHE,
                )
    return _easyocr_reader


def _preprocess_for_ocr(img_bytes: bytes):
    """Preprocess image for OCR: resize if too large, convert to numpy array."""
    try:
        from utils.image_processor import preprocess
        return preprocess(img_bytes)
    except Exception:
        # Simple fallback: just return the bytes and let EasyOCR handle it
        return img_bytes


def ocr_tesseract(img_bytes: bytes) -> str:
    """
    Tesseract OCR — Kannada script.
    Uses 'kan' language model (Kannada). English ('eng') is skipped since it's not installed.
    """
    import pytesseract
    from PIL import Image
    import numpy as np
    import io

    try:
        img = Image.open(io.BytesIO(img_bytes))
    except Exception:
        img = Image.fromarray(img_bytes if isinstance(img_bytes, np.ndarray) else
                              np.frombuffer(img_bytes, np.uint8))

    # Resize if very large (Tesseract limit)
    w, h = img.size
    if w * h > 50_000_000:  # > 50 megapixels
        scale = (50_000_000 / (w * h)) ** 0.5
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    img = img.convert('L')  # grayscale

    # PSM 6 = assume single block of text; OEM 3 = default (LSTM)
    # Use only 'kan' since 'eng' is not installed
    cfg = '--psm 6 --oem 3 -l kan'
    return pytesseract.image_to_string(img, config=cfg).strip()


def ocr_easyocr(img_bytes: bytes) -> str:
    """EasyOCR — Kannada + English, runs locally, no API key."""
    processed = _preprocess_for_ocr(img_bytes)
    reader    = _get_easyocr()
    if not reader:
        return ''
    results   = reader.readtext(processed, detail=0, paragraph=True)
    return ' '.join(results).strip()


def ocr_llm(img_bytes: bytes) -> str:
    """LLM Vision OCR — cloud API (Gemini/Groq/Ollama). Only used when FAST_MODE=0."""
    if os.getenv('FAST_MODE', '1') == '1':
        return ''
    from utils.ai_client import _call
    return _call(
        'You are an expert OCR engine for Kannada and English handwriting. '
        'Extract ALL visible text from this image exactly as written, '
        'preserving Kannada Unicode characters. Return only the extracted text.',
        img_bytes
    ) or ''


def ocr_image(img_bytes: bytes, is_metadata: bool = False) -> str:
    """
    Master OCR function — tries each method in order, returns best result.
    If is_metadata is True (front page), prioritizes EasyOCR which can read English (Tesseract is 'kan' only).
    """
    KAN_LO, KAN_HI = 0x0C80, 0x0CFF

    def _is_good(text: str) -> bool:
        if not text or not text.strip(): return False
        has_kan = any(KAN_LO <= ord(c) <= KAN_HI for c in text)
        return has_kan or len(text.strip()) > 20

    if is_metadata:
        try:
            result = ocr_easyocr(img_bytes)
            if _is_good(result):
                print(f"[OCR] EasyOCR (Metadata) ✓ ({len(result)} chars)")
                return result
        except Exception as e:
            print(f"[OCR] EasyOCR unavailable: {e}")

    # Method 1: Tesseract (fastest, Kannada-trained, no download needed)
    try:
        result = ocr_tesseract(img_bytes)
        if _is_good(result):
            print(f"[OCR] Tesseract ✓ ({len(result)} chars)")
            return result
        print(f"[OCR] Tesseract result short ({len(result.strip())} chars), trying EasyOCR...")
    except Exception as e:
        print(f"[OCR] Tesseract unavailable: {e}")

    # Method 2: EasyOCR
    try:
        result = ocr_easyocr(img_bytes)
        if _is_good(result):
            print(f"[OCR] EasyOCR ✓ ({len(result)} chars)")
            return result
        print(f"[OCR] EasyOCR result too short ({len(result.strip())} chars), trying LLM...")
    except Exception as e:
        print(f"[OCR] EasyOCR unavailable: {e}")

    # Method 3: LLM Vision (only if FAST_MODE=0)
    try:
        result = ocr_llm(img_bytes)
        if result:
            print(f"[OCR] LLM Vision ✓ ({len(result)} chars)")
            return result
    except Exception as e:
        print(f"[OCR] LLM Vision failed: {e}")

    return ''
