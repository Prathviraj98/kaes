import sys, time
sys.path.insert(0, '.')
import pandas as pd

df = pd.read_csv('../kan_answer_key.csv')
rows = df.to_dict(orient='records')
print(f'Answer key: {len(rows)} questions')

# Get all 8 PDFs
import glob, os
pdfs = sorted(glob.glob('../answer_sheets/answer_sheet_*.pdf'))
print(f'PDFs to process: {len(pdfs)}')

from core.batch_processor import process_batch

# Build the (filename, bytes) list
pdf_data = []
for path in pdfs:
    fname = os.path.basename(path)
    with open(path, 'rb') as f:
        pdf_data.append((fname, f.read()))

# Key ID = 1 (use whatever is in DB)
from core.database import list_answer_keys
keys = list_answer_keys()
kid = keys[0]['id'] if keys else 1
print(f'Using answer key id: {kid}')

start = time.time()
results = process_batch(pdf_data, kid, rows)
elapsed = time.time() - start

print(f'\n=== RESULTS ===')
print(f'Total time: {elapsed:.1f}s')
print(f'Success: {len(results["success"])}')
print(f'Duplicates: {len(results["duplicates"])}')
print(f'Errors: {len(results["errors"])}')
if results['errors']:
    for e in results['errors']:
        print(f'  ERROR: {e["file"]} - {e["reason"]}')
