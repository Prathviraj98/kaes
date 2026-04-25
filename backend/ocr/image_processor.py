"""
OpenCV Image Preprocessing for Kannada OCR
============================================
Pipeline:
  1. Grayscale conversion
  2. Upscale to 2400px width (optimal for Tesseract/EasyOCR at ~300 DPI equivalent)
  3. Bilateral filter denoising (preserves character stroke edges)
  4. CLAHE contrast enhancement (handles uneven lighting)
  5. Adaptive Gaussian binarisation (handles shadow gradients)
  6. Deskew correction (fixes tilted scans)

Graceful degradation: falls back to PIL-only processing if OpenCV not installed.
"""
import io
import numpy as np
from PIL import Image


def preprocess(img_bytes: bytes, target_dpi_width: int = 2400) -> bytes:
    """Full preprocessing pipeline. Returns PNG bytes ready for OCR."""
    try:
        import cv2
    except ImportError:
        return _pil_fallback(img_bytes, target_dpi_width)

    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    arr = np.array(img)

    # 1. Grayscale
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)

    # 2. Upscale for OCR accuracy
    h, w = gray.shape
    if w < target_dpi_width:
        scale = target_dpi_width / w
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # 3. Denoise – bilateral preserves character strokes
    denoised = cv2.bilateralFilter(gray, 9, 75, 75)

    # 4. CLAHE contrast enhancement
    clahe    = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    # 5. Adaptive binarisation
    binary = cv2.adaptiveThreshold(
        enhanced, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 15, 8
    )

    # 6. Deskew
    binary = _deskew(binary)

    _, buf = cv2.imencode('.png', binary)
    return buf.tobytes()


def _deskew(img: np.ndarray) -> np.ndarray:
    """Correct page tilt using minimum-area bounding rect of text pixels."""
    try:
        import cv2
        coords = np.column_stack(np.where(img < 128))
        if len(coords) < 100:
            return img
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = 90 + angle
        if abs(angle) < 0.5:
            return img
        h, w   = img.shape
        center = (w // 2, h // 2)
        M      = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
    except Exception:
        return img


def _pil_fallback(img_bytes: bytes, target_width: int) -> bytes:
    """Minimal PIL processing when OpenCV is not installed."""
    from PIL import ImageFilter, ImageOps
    img = Image.open(io.BytesIO(img_bytes)).convert('L')
    if img.width < target_width:
        scale = target_width / img.width
        img   = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    img = img.filter(ImageFilter.MedianFilter(size=3))
    img = ImageOps.autocontrast(img)
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()
