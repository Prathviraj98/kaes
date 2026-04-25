"""
Image Preprocessing for Kannada Answer Sheet OCR
=================================================
Applies a series of OpenCV transforms to maximize OCR accuracy:
  1. Grayscale conversion
  2. Noise removal (bilateral filter preserves edges/strokes)
  3. Contrast enhancement (CLAHE - Contrast Limited AHE)
  4. Adaptive binarization (handles uneven lighting in scans)
  5. Deskew (straighten tilted pages)
  6. Upscale if too small (Tesseract works best >= 300 DPI)
"""
import io
import numpy as np
from PIL import Image


def preprocess(img_bytes: bytes, target_dpi_width: int = 2400) -> bytes:
    """
    Full preprocessing pipeline.
    Returns processed image as PNG bytes ready for OCR.
    """
    try:
        import cv2
    except ImportError:
        # cv2 not installed — return original with minimal PIL processing
        return _pil_fallback(img_bytes, target_dpi_width)

    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    arr = np.array(img)

    # 1. Grayscale
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)

    # 2. Upscale if image is small (boosts OCR accuracy significantly)
    h, w = gray.shape
    if w < target_dpi_width:
        scale = target_dpi_width / w
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # 3. Denoise (bilateral keeps character strokes sharp)
    denoised = cv2.bilateralFilter(gray, 9, 75, 75)

    # 4. CLAHE contrast enhancement (handles shadow/lighting variation)
    clahe   = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    # 5. Adaptive binarisation (handles uneven illumination across page)
    binary = cv2.adaptiveThreshold(
        enhanced, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 15, 8
    )

    # 6. Deskew
    binary = _deskew(binary)

    # Encode back to PNG
    _, buf = cv2.imencode('.png', binary)
    return buf.tobytes()


def _deskew(img: "np.ndarray") -> "np.ndarray":
    """Correct page tilt using minimum-area rectangle of text pixels."""
    try:
        import cv2, numpy as np
        coords = np.column_stack(np.where(img < 128))  # dark pixels = text
        if len(coords) < 100:
            return img
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = 90 + angle
        if abs(angle) < 0.5:      # already straight
            return img
        h, w = img.shape
        center = (w // 2, h // 2)
        M  = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
    except Exception:
        return img


def _pil_fallback(img_bytes: bytes, target_width: int) -> bytes:
    """Minimal PIL processing when OpenCV is unavailable."""
    from PIL import Image, ImageFilter, ImageOps
    img = Image.open(io.BytesIO(img_bytes)).convert('L')
    if img.width < target_width:
        scale = target_width / img.width
        img   = img.resize((int(img.width*scale), int(img.height*scale)), Image.LANCZOS)
    img = img.filter(ImageFilter.MedianFilter(size=3))
    img = ImageOps.autocontrast(img)
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()
