"""
ocr_engine.py — Multi-engine OCR for Kannada handwritten text
Supports: Google Cloud Vision (primary), Gemini Vision, Tesseract (fallback)
"""
import base64, io, re
from pathlib import Path
from typing import Optional
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential
from pdf2image import convert_from_path
from PIL import Image

class KannadaOCREngine:
    """
    Production OCR engine with multiple backend support.
    Google Cloud Vision achieves ~85-92% accuracy on Kannada handwriting.
    Gemini Vision achieves ~88-94% accuracy with context awareness.
    """

    def __init__(self, engine: str = "google_vision", api_key: str = ""):
        self.engine  = engine
        self.api_key = api_key
        logger.info(f"OCR Engine initialized: {engine}")

    # ── Public entry point ────────────────────────────────────────────────────
    def extract_from_pdf(self, pdf_path: str) -> dict:
        """
        Convert PDF pages → images → OCR each page.
        Returns: {front_page_text, answer_pages_text, full_text, pages}
        """
        pdf_path = Path(pdf_path)
        logger.info(f"Processing PDF: {pdf_path.name}")
        images = convert_from_path(str(pdf_path), dpi=300, fmt="PNG")
        pages  = []
        for i, img in enumerate(images):
            text = self._ocr_image(img)
            pages.append({"page": i+1, "text": text})
        return {
            "front_page_text": pages[0]["text"] if pages else "",
            "answer_pages_text": " ".join(p["text"] for p in pages[1:]),
            "full_text": " ".join(p["text"] for p in pages),
            "pages": pages,
            "page_count": len(pages)
        }

    def _ocr_image(self, image: Image.Image) -> str:
        """Route to appropriate OCR backend."""
        if self.engine == "google_vision":
            return self._google_vision_ocr(image)
        elif self.engine == "gemini_vision":
            return self._gemini_vision_ocr(image)
        else:
            return self._tesseract_ocr(image)

    # ── Google Cloud Vision ───────────────────────────────────────────────────
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def _google_vision_ocr(self, image: Image.Image) -> str:
        """
        Uses Google Cloud Vision DOCUMENT_TEXT_DETECTION.
        Best for handwritten Indic scripts including Kannada.
        """
        from google.cloud import vision
        client  = vision.ImageAnnotatorClient()
        buf     = io.BytesIO()
        image.save(buf, format="PNG")
        content = buf.getvalue()
        gcv_img  = vision.Image(content=content)
        feat     = vision.Feature(type_=vision.Feature.Type.DOCUMENT_TEXT_DETECTION)
        request  = vision.AnnotateImageRequest(image=gcv_img, features=[feat])
        response = client.annotate_image(request=request)
        if response.error.message:
            raise RuntimeError(f"Vision API error: {response.error.message}")
        text = response.full_text_annotation.text
        return self._clean_kannada_text(text)

    # ── Gemini Vision (fallback/enhancement) ──────────────────────────────────
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def _gemini_vision_ocr(self, image: Image.Image) -> str:
        """
        Uses Gemini 1.5 Pro for OCR with Kannada-aware prompting.
        Excellent for context-aware extraction of exam answers.
        """
        import google.generativeai as genai
        genai.configure(api_key=self.api_key)
        model  = genai.GenerativeModel("gemini-1.5-pro")
        prompt = (
            "You are an expert OCR system for Kannada handwritten text. "
            "This is a student exam answer sheet written in Kannada script. "
            "Extract all Kannada text exactly as written. "
            "For question numbers, use format: 'Q1:', 'Q2:', etc. "
            "Preserve the structure and content. Output ONLY the extracted text."
        )
        response = model.generate_content([prompt, image])
        return self._clean_kannada_text(response.text)

    # ── Tesseract (offline fallback) ──────────────────────────────────────────
    def _tesseract_ocr(self, image: Image.Image) -> str:
        """
        Offline Tesseract with Kannada language pack.
        Install: apt-get install tesseract-ocr-kan
        Accuracy: ~60-70% for handwritten Kannada.
        """
        import pytesseract
        text = pytesseract.image_to_string(image, lang="kan+eng",
               config="--oem 1 --psm 6")
        return self._clean_kannada_text(text)

    # ── Post-processing ───────────────────────────────────────────────────────
    def _clean_kannada_text(self, text: str) -> str:
        """Normalise and clean OCR output."""
        text = re.sub(r"\s+", " ", text).strip()
        # Remove garbled non-Kannada/non-ASCII noise
        text = re.sub(r"[^ಀ-೿ऀ-ॿ\w\s\.\,\?\!\:\;\(\)\-]",
                      " ", text)
        text = re.sub(r" {2,}", " ", text)
        return text.strip()


class FrontPageParser:
    """Parse English handwritten front page to extract student metadata."""

    PATTERNS = {
        "roll_no":      r"(?:Roll No|roll no|Roll)[:\s]*([\w\d]+)",
        "name":         r"(?:Name|name)[:\s]*([A-Za-z\s]+?)(?:\n|USN|College)",
        "usn":          r"(?:USN|usn)[:\s]*([\w\d]+)",
        "college_name": r"(?:College Name|college name)[:\s]*([A-Za-z\s]+?)(?:\n|Code)",
        "college_code": r"(?:College Code|college code)[:\s]*([\w\d]+)",
        "subject_name": r"(?:Subject Name|subject name)[:\s]*([A-Za-z\s]+?)(?:\n|Code)",
        "subject_code": r"(?:Subject Code|subject code)[:\s]*([\w\d]+)",
        "date":         r"(?:Date|date)[:\s]*([\d\/\-]+)",
    }

    def parse(self, front_text: str) -> dict:
        meta = {}
        for field, pattern in self.PATTERNS.items():
            m = re.search(pattern, front_text, re.IGNORECASE)
            meta[field] = m.group(1).strip() if m else ""
        return meta
