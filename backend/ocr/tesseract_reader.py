"""Tesseract OCR reader — Kannada + English. Requires: sudo pacman -S tesseract tesseract-data-kan"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))


def is_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def read(img_bytes: bytes) -> str:
    """Run Tesseract OCR on image bytes. Returns text or empty string."""
    try:
        import pytesseract
        import numpy as np
        from PIL import Image
        from ocr.image_processor import preprocess

        processed = preprocess(img_bytes)
        arr       = np.frombuffer(processed, np.uint8)
        img       = Image.fromarray(arr)
        cfg       = '--psm 6 --oem 3 -l kan+eng'
        return pytesseract.image_to_string(img, config=cfg).strip()
    except ImportError:
        print('[Tesseract] pytesseract not installed')
        return ''
    except Exception as e:
        print(f'[Tesseract] Read failed: {e}')
        return ''
