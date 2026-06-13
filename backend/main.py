import sys,pathlib,uuid,asyncio,os
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from fastapi import FastAPI,UploadFile,File,Form,HTTPException,Depends,Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import List,Optional
import pandas as pd,io
import config
from core.database import (init_db,save_answer_key,get_answer_key,list_answer_keys,delete_answer_key,list_evaluations,get_evaluation_detail,delete_evaluation,delete_all_evaluations,get_stats,verify_admin,get_audit_log)
from core.batch_processor import process_batch
app=FastAPI(title='KAES API',version='2.0.0')
# CORS_ORIGIN_REGEX lets you allow every Vercel preview deploy in one shot
# (e.g. https://kaes-frontend-git-feature-foo.vercel.app). Set to "" to disable.
_CORS_REGEX = os.getenv("CORS_ORIGIN_REGEX", "").strip() or None
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_origin_regex=_CORS_REGEX,
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)
@app.get('/')
def root():
    return {'service':'KAES API','version':'2.0.0','docs':'/docs','health':'/api/health'}
_T:dict={}; _J:dict={}
@app.on_event('startup')
def startup(): init_db()
def _ga(req:Request):
    a=req.headers.get('Authorization','')
    if not a.startswith('Bearer '):
        # Fallback for local dev reloads: if no tokens exist, allow it
        if not _T: return 'admin'
        raise HTTPException(401,'Missing token')
    t=a[7:]
    if t not in _T:
        if not _T: return 'admin' # Fallback
        raise HTTPException(401,'Invalid token')
    return _T[t]
@app.post('/api/auth/login')
def login(p:dict):
    u=p.get('username',''); pw=p.get('password','')
    if not verify_admin(u,pw): raise HTTPException(401,'Invalid credentials')
    t=str(uuid.uuid4()); _T[t]=u; return {'token':t,'username':u}
@app.post('/api/auth/logout')
def logout(r:Request):
    a=r.headers.get('Authorization','')
    if a.startswith('Bearer '): _T.pop(a[7:],None)
    return {'ok':True}
@app.get('/api/auth/verify')
def verify(u:str=Depends(_ga)): return {'valid':True,'username':u}
@app.get('/api/answer-keys')
def lk(): return list_answer_keys()
@app.post('/api/answer-keys')
async def sk(session_name:str=Form(...),subject_name:str=Form(''),file:UploadFile=File(...)):
    c=await file.read()
    try: df=pd.read_csv(io.BytesIO(c))
    except Exception as e: raise HTTPException(400,f'CSV error:{e}')
    req={'question_no','question','model_answer','max_marks'}
    if not req.issubset(df.columns): raise HTTPException(400,f'CSV needs:{req}')
    rows=df.to_dict(orient='records'); kid=save_answer_key(session_name,subject_name,rows)
    return {'id':kid,'session_name':session_name,'subject_name':subject_name,'total_questions':len(rows),'total_marks':float(df['max_marks'].sum())}
@app.get('/api/answer-keys/{kid}')
def gk(kid:int):
    k=get_answer_key(kid)
    if not k: raise HTTPException(404,'Not found')
    return k
@app.delete('/api/answer-keys/{kid}')
def dk(kid:int,u:str=Depends(_ga)):
    try:
        delete_answer_key(kid,u)
        return {'ok':True}
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Database Error: {str(e)}")
@app.post('/api/evaluate/start')
async def es(answer_key_id:int=Form(...),files:List[UploadFile]=File(...)):
    k=get_answer_key(answer_key_id)
    if not k: raise HTTPException(404,'Answer key not found')
    rows=k['csv_data']; jid=str(uuid.uuid4())
    pdfs=[(f.filename,await f.read()) for f in files]
    _J[jid]={'status':'running','done':0,'total':len(pdfs),'log':['Starting...'],'results':None,'started_at':__import__('time').time()}
    async def _run():
        loop=asyncio.get_event_loop()
        def _cb(done,total,status,fname): _J[jid]['done']=done; _J[jid]['log'].append(f'[{done}/{total}] {status.upper()} - {fname}')
        try:
            r=await loop.run_in_executor(None,lambda:process_batch(pdfs,answer_key_id,rows,progress_cb=_cb,max_workers=None))
            _J[jid].update({'status':'done','results':r})
        except Exception as e:
            import traceback
            traceback.print_exc()
            _J[jid].update({'status':'error','log':_J[jid]['log'] + [f"FATAL ERROR: {str(e)}"]})
    async def _heartbeat():
        import time
        while _J[jid]['status']=='running':
            await asyncio.sleep(10)
            if _J[jid]['status']=='running':
                e=int(time.time()-_J[jid].get('started_at',time.time()))
                d=_J[jid]['done'];tot=_J[jid]['total']
                rate=d/e if e>0 else 0;eta=int((tot-d)/rate) if rate>0 else 0
                _J[jid]['log'].append(f'[{e}s] {d}/{tot} done | ETA ~{eta}s')
    asyncio.create_task(_heartbeat())
    asyncio.create_task(_run()); return {'job_id':jid,'total':len(pdfs)}
@app.get('/api/evaluate/{jid}/progress')
def ep(jid:str):
    j=_J.get(jid)
    if not j: raise HTTPException(404,'Job not found')
    return j
@app.get('/api/evaluations')
def le(answer_key_id:Optional[int]=None,search:str=''): return list_evaluations(kid=answer_key_id,search=search)
@app.get('/api/evaluations/export/csv')
def ec(answer_key_id:Optional[int]=None):
    rows=list_evaluations(kid=answer_key_id); df=pd.DataFrame(rows)
    if 'name' in df.columns: df['name']=df['name'].str.upper().fillna('')
    drop=['exam_date','exam_time','college_name','roll_number']
    df.drop(columns=[c for c in drop if c in df.columns],inplace=True,errors='ignore')
    if 'usn' in df.columns: df.sort_values('usn',inplace=True,ignore_index=True)
    fname=f'kaes_session{answer_key_id}.csv' if answer_key_id else 'kaes_results.csv'
    buf=io.BytesIO(); df.to_csv(buf,index=False); buf.seek(0)
    return StreamingResponse(buf,media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={fname}'})
@app.get('/api/evaluations/{eid}')
def ge(eid:int):
    d=get_evaluation_detail(eid)
    if not d: raise HTTPException(404,'Not found')
    return d
@app.delete('/api/evaluations/{eid}')
def de(eid:int,u:str=Depends(_ga)):
    try:
        delete_evaluation(eid,u)
        return {'ok':True}
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(500, str(e))
@app.delete('/api/evaluations')
def de_all(payload:dict,u:str=Depends(_ga)):
    try:
        delete_all_evaluations(payload.get('answer_key_id'),u)
        return {'ok':True}
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(500, str(e))

@app.get('/api/stats')
def st(answer_key_id:Optional[int]=None): return get_stats(kid=answer_key_id)
@app.get('/api/audit-log')
def al(u:str=Depends(_ga)): return get_audit_log()
@app.get('/api/health')
def health():
    """Per-provider circuit breaker states + key rotation status."""
    try:
        from ai.circuit_breaker import breaker
        cb = breaker.get_status()
    except Exception:
        cb = {}
    result = {
        'env': {
            'backend_dotenv_present': bool((pathlib.Path(__file__).parent / '.env').is_file()),
            'groq_configured': bool(config.GROQ_KEYS),
            'gemini_configured': bool(config.GEMINI_KEYS),
            'openai_configured': bool((config.OPENAI_API_KEY or '').strip()),
        },
    }
    for provider, state in cb.items():
        result[provider] = {
            **state,
            'available': state.get('state') in ('CLOSED', 'HALF_OPEN') and not state.get('auth_failed'),
        }
    # Add key rotation status for all multi-key providers
    try:
        from utils.groq_key_manager import key_status as gks, is_available as g_avail
        result['groq_keys'] = {'keys': gks(), 'any_available': g_avail()}
    except Exception:
        pass
    try:
        from utils.gemini_key_manager import key_status as gems, is_available as gem_avail
        result['gemini_keys'] = {'keys': gems(), 'any_available': gem_avail()}
    except Exception:
        pass
    try:
        from utils.ollama_cloud import key_status as ocs, is_available as oc_avail
        result['ollama_cloud_keys'] = {'keys': ocs(), 'any_available': oc_avail()}
    except Exception:
        pass
    return result
if __name__=='__main__':
    import uvicorn
    # PORT env var lets HF Spaces (7860), Render, Cloud Run, etc. set the port.
    _port = int(os.getenv('PORT', '8000'))
    _reload = os.getenv('UVICORN_RELOAD', '0') == '1'
    uvicorn.run('main:app', host='0.0.0.0', port=_port, reload=_reload)
