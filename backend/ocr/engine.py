"""
OCR Engine — Pure Cloud Vision Strategy
=======================================
Instead of local CPU-bound models, we strictly use LangChain Vision APIs.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

KAN_LO, KAN_HI = 0x0C80, 0x0CFF

def _is_good(text: str) -> bool:
    if not text or not text.strip():
        return False
    return len(text.strip()) > 5

def ocr_image(img_bytes: bytes, is_metadata: bool = False) -> tuple[str, str]:
    """
    Master OCR function. Exclusively relies on Cloud Vision LLMs.
    Returns (text, method_used).
    """
    try:
        from ai.chains import call_vision_chain
        
        # Determine prompt based on whether it is the metadata (front) page
        if is_metadata:
            prompt = (
                'You are an expert OCR engine for student answer sheets. '
                'Extract ALL visible text from this front page exactly as written, '
                'which is primarily in English, but may contain some Kannada. '
                'CRITICAL: Ensure the USN, Subject, and College Name are perfectly readable. '
                'Return ONLY the extracted text.'
            )
        else:
            prompt = (
                'You are an expert OCR engine for Kannada handwriting. '
                'Extract ALL visible text from this answer sheet page exactly as written, '
                'preserving Kannada Unicode characters perfectly. '
                'Return ONLY the extracted text.'
            )

        result_dict = call_vision_chain(
            prompt,
            img_bytes=img_bytes,
            schema=None,
        )
        if result_dict and result_dict.get('raw'):
            text = result_dict['raw']
            if _is_good(text):
                print(f'[OCR] LangChain Vision ✓ ({len(text)} chars)')
                return text, 'llm_vision'
    except Exception as e:
        print(f'[OCR] LangChain vision failed: {e}')

    print('[OCR] Vision LLM failed — returning empty string')
    return '', 'failed'
