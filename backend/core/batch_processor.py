"""
Batch Processor — processes multiple student PDFs sequentially.
Rate-limit state is reset between batches to avoid stale cooldowns.
15s gap between papers to avoid Groq burst limits.
"""
import concurrent.futures, sys, pathlib, traceback, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import config
from core.evaluator import evaluate_student
from core.database import save_evaluation, already_evaluated, already_evaluated_by_file


def _reset_provider_state():
    """Clear all provider rate-limit caches before every batch."""
    try:
        import utils.ollama_cloud as oc
        oc._RL.clear(); oc._MODEL_TO.clear()
        print('[Batch] OllamaCloud state reset')
    except Exception as e:
        print(f'[Batch] OllamaCloud reset warn: {e}')
    try:
        import utils.cloud_vision as cv
        cv._rate_limited_until.clear()
        print('[Batch] CloudVision rate limits cleared')
    except Exception as e:
        print(f'[Batch] CloudVision reset warn: {e}')
    try:
        import utils.groq_key_manager as gkm
        gkm._KEY_RL.clear()
        print('[Batch] Groq key manager reset')
    except Exception as e:
        print(f'[Batch] Groq reset warn: {e}')
    try:
        from utils.ai_client import purge_zero_score_cache
        purge_zero_score_cache()
    except Exception as e: print(f'[Batch] Score purge: {e}')
    try:
        import utils.gemini_key_manager as gem
        gem._KEY_RL.clear()
        print('[Batch] Gemini key manager reset')
        gem.pre_batch_check()  # FIX: warn early if all keys are exhausted
    except Exception as e:
        print(f'[Batch] Gemini reset warn: {e}')


def process_batch(pdfs, kid, rows, progress_cb=None, max_workers=None):
    _reset_provider_state()
    workers = 1   # Sequential — prevents API rate-limit bursts
    total   = min(len(pdfs), config.MAX_BATCH_SIZE)
    pdfs    = pdfs[:total]
    results = {'success': [], 'duplicates': [], 'errors': []}
    db_lock       = threading.Lock()
    _start_lock   = threading.Lock()
    _worker_idx   = [0]

    def _one(item):
        fname, pb = item
        with _start_lock:
            idx = _worker_idx[0]
            _worker_idx[0] += 1

        if idx > 0:
            delay = 15   # 15s between papers — enough for partial Groq recovery
            print(f'[Batch] paper {idx+1}: waiting {delay}s before start...')
            time.sleep(delay)

        try:
            if already_evaluated_by_file(kid, fname):
                print(f'[Batch] {fname}: already evaluated — skipping')
                return 'duplicate', fname, fname, None

            out = evaluate_student(pb, fname, rows)
            if out.get('error'):
                return 'error', fname, out['error'], None

            usn = (out['student'].get('usn') or '').strip().upper()
            if not usn:
                usn = f'UNKNOWN-{int(time.time() * 1000) % 999999}'
                out['student']['usn']  = usn
                out['student']['name'] = out['student'].get('name') or f'Unknown [{fname}]'
                print(f'[Batch] {fname}: USN not found — placeholder {usn}')

            if not usn.startswith('UNKNOWN-') and already_evaluated(kid, usn):
                print(f'[Batch] {fname}: USN {usn} already in DB — skipping')
                return 'duplicate', fname, usn, None

            with db_lock:
                eid = save_evaluation(kid, out['student'], out['question_results'], fname)

            return ('duplicate' if eid is None else 'success'), fname, usn, eid

        except Exception as e:
            traceback.print_exc()
            return 'error', fname, str(e), None

    done  = 0
    start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_one, item): item[0] for item in pdfs}
        for fut in concurrent.futures.as_completed(futures):
            done += 1
            status, fname, detail, eid = fut.result()
            if status == 'success':
                results['success'].append({'file': fname, 'usn': detail, 'eval_id': eid})
            elif status == 'duplicate':
                results['duplicates'].append({'file': fname, 'usn': detail})
            else:
                results['errors'].append({'file': fname, 'reason': detail})

            el   = int(time.time() - start)
            rate = done / el if el else 0
            eta  = int((total - done) / rate) if rate > 0 else 0
            print(f'[Batch] {done}/{total} | {el}s | ETA~{eta}s | {status} -- {fname}')
            if progress_cb:
                progress_cb(done, total, status, fname)

    return results
