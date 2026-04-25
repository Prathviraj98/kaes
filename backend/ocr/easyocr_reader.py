"""EasyOCR reader — Kannada + English, fully local, no API key."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

_reader = None  # lazy singleton


def _get_reader():
    global _reader
    if _reader is None:
        try:
            import easyocr
            print('[EasyOCR] Initialising Kannada+English reader (first load may download model)…')
            _reader = easyocr.Reader(['kn', 'en'], gpu=False, verbose=False)
            print('[EasyOCR] Ready ✓')
        except Exception as e:
            print(f'[EasyOCR] Unavailable: {e}')
            _reader = False
    return _reader if _reader else None


def read(img_bytes: bytes) -> str:
    """Run EasyOCR on preprocessed image bytes. Returns text or empty string."""
    from ocr.image_processor import preprocess
    reader = _get_reader()
    if not reader:
        return ''
    try:
        processed = preprocess(img_bytes)
        results   = reader.readtext(processed, detail=0, paragraph=True)
        return ' '.join(results).strip()
    except Exception as e:
        print(f'[EasyOCR] Read failed: {e}')
        return ''
