import sys, time
sys.path.insert(0, '.')

from core.extractor import extract_pdf
with open('../answer_sheets/answer_sheet_1.pdf', 'rb') as f:
    ext = extract_pdf(f.read())

print('Pages:', ext['page_count'], 'method:', ext['extraction_method'])
page = ext['front_page']
img = page.get('image', b'')
print('Front page image size:', len(img), 'bytes')

from utils.ocr_engine import ocr_image
start = time.time()
text = ocr_image(img)
elapsed = time.time() - start
print(f'OCR result ({elapsed:.1f}s):', repr(text[:200]))
