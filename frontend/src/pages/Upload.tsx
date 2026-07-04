import{useState,useCallback,useEffect,useMemo}from 'react'
import{useDropzone}from 'react-dropzone'
import{Upload,FileText,X,Play,CheckCircle,AlertCircle,SkipForward,Cpu,LoaderCircle}from 'lucide-react'
import toast from 'react-hot-toast'
import{fetchAnswerKeys,uploadAnswerKey,startEvaluation,getJobProgress}from '../api/client'
import type{AnswerKey,JobStatus,BatchResult}from '../types'
export default function UploadPage(){
  const[keys,setKeys]=useState<AnswerKey[]>([])
  const[selId,setSelId]=useState<number|null>(null)
  const[csvFile,setCsvFile]=useState<File|null>(null)
  const[sessionName,setSessionName]=useState('')
  const[subjectName,setSubjectName]=useState('')
  const[pdfs,setPdfs]=useState<File[]>([])
  const[jobId,setJobId]=useState<string|null>(() => localStorage.getItem('kaes_active_job_id'))
  const[jobStatus,setJobStatus]=useState<JobStatus|null>(null)
  const[results,setResults]=useState<BatchResult|null>(null)
  const[saving,setSaving]=useState(false)
  const[running,setRunning]=useState(() => !!localStorage.getItem('kaes_active_job_id'))
  useEffect(()=>{fetchAnswerKeys().then(setKeys)},[])
  useEffect(()=>{
    if(!jobId) return
    const t=setInterval(async()=>{
      try {
        const j=await getJobProgress(jobId)
        setJobStatus(j)
        if(j.status==='done'){
          setResults(j.results);setRunning(false);clearInterval(t);toast.success('Evaluation complete!');
          localStorage.removeItem('kaes_active_job_id');
        }
        else if(j.status==='error'){
          setRunning(false);clearInterval(t);toast.error('Evaluation failed');
          localStorage.removeItem('kaes_active_job_id');
        }
      } catch (e: any) {
        if (e.response?.status === 404) {
          clearInterval(t);
          setRunning(false);
          localStorage.removeItem('kaes_active_job_id');
          toast.error('Session lost due to server reload. Please check Results for completed papers.');
        }
      }
    },2000)
    return()=>clearInterval(t)
  },[jobId])
  const onDrop=useCallback((f:File[])=>setPdfs(p=>[...p,...f].slice(0,100)),[])
  const{getRootProps,getInputProps,isDragActive}=useDropzone({onDrop,accept:{'application/pdf':['.pdf']},multiple:true})
  const handleSaveKey=async()=>{
    if(!csvFile||!sessionName) return toast.error('Session name and CSV required')
    setSaving(true)
    try{
      const fd=new FormData();fd.append('session_name',sessionName);fd.append('subject_name',subjectName);fd.append('file',csvFile)
      const k=await uploadAnswerKey(fd);setKeys(p=>[k,...p]);setSelId(k.id);toast.success(`Key saved (ID ${k.id})`)
    }finally{setSaving(false)}
  }
  const handleEvaluate=async()=>{
    if(!selId) return toast.error('Select an answer key')
    if(pdfs.length===0) return toast.error('Upload at least one PDF')
    setRunning(true);setResults(null);setJobStatus(null)
    try{
      const fd=new FormData();fd.append('answer_key_id',String(selId));pdfs.forEach(f=>fd.append('files',f))
      const{job_id}=await startEvaluation(fd);
      setJobId(job_id);
      localStorage.setItem('kaes_active_job_id', job_id);
    }catch{
      setRunning(false);
      localStorage.removeItem('kaes_active_job_id');
    }
  }
  const pct=jobStatus?Math.round(jobStatus.done/jobStatus.total*100):0
  const ptLogs = useMemo(() => jobStatus?.log.join(' ') || '', [jobStatus?.log]);

  const step=(n:number,label:string)=>(
    <div style={{display:'flex',alignItems:'center',gap:10,marginBottom:20}}>
      <div style={{width:28,height:28,borderRadius:'50%',background:'linear-gradient(135deg,#06b6d4,#22d3ee)',display:'flex',alignItems:'center',justifyContent:'center',fontSize:12,fontWeight:800,color:'#03070f',flexShrink:0}}>{n}</div>
      <span style={{fontSize:15,fontWeight:700,color:'#e2e8f0'}}>{label}</span>
    </div>
  )
  return(
    <div style={{display:'flex',flexDirection:'column',gap:20,maxWidth:860,margin:'0 auto'}} className="fi">
      {/* Step 1 */}
      <div className="glass" style={{padding:28}}>
        {step(1,'Load Answer Key')}
        {keys.length>0&&(
          <div style={{marginBottom:16}}>
            <label className="label">Use existing key</label>
            <select className="inp" value={selId||''} onChange={e=>setSelId(Number(e.target.value)||null)} style={{fontFamily:'Inter,sans-serif'}}>
              <option value="">-- Select saved answer key --</option>
              {keys.map(k=><option key={k.id} value={k.id}>[{k.id}] {k.session_name} ({k.total_questions} Qs, {k.total_marks} marks)</option>)}
            </select>
          </div>
        )}
        <div style={{borderTop:'1px solid rgba(255,255,255,.06)',paddingTop:16}}>
          <div style={{fontSize:12,fontWeight:600,color:'#64748b',letterSpacing:'.08em',marginBottom:12}}>OR UPLOAD A NEW CSV</div>
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:12}}>
            <div>
              <label className="label">Session Name *</label>
              <input className="inp" placeholder="e.g. MCA1 Mid-Term Oct 2025" value={sessionName} onChange={e=>setSessionName(e.target.value)}/>
            </div>
            <div>
              <label className="label">Subject</label>
              <input className="inp" placeholder="e.g. Kannada" value={subjectName} onChange={e=>setSubjectName(e.target.value)}/>
            </div>
          </div>
          <div style={{display:'flex',alignItems:'center',gap:12}}>
            <label style={{cursor:'pointer'}}>
              <input type="file" accept=".csv" style={{display:'none'}} onChange={e=>setCsvFile(e.target.files?.[0]||null)}/>
              <span className="btn-s" style={{cursor:'pointer'}}><FileText size={15}/>{csvFile?csvFile.name:'Choose CSV file'}</span>
            </label>
            {csvFile&&sessionName&&(
              <button onClick={handleSaveKey} disabled={saving} className="btn-p">{saving?'Saving...':'Save Answer Key'}</button>
            )}
          </div>
        </div>
        {selId&&<div style={{marginTop:14,padding:'10px 14px',background:'rgba(52,211,153,.08)',border:'1px solid rgba(52,211,153,.2)',borderRadius:10,fontSize:12,color:'#34d399',fontFamily:'JetBrains Mono,monospace'}}>ACTIVE KEY ID: {selId}</div>}
      </div>
      {/* Step 2 */}
      <div className="glass" style={{padding:28}}>
        {step(2,'Upload Student Answer Sheets (Max 100)')}
        <div {...getRootProps()} style={{border:`2px dashed ${isDragActive?'rgba(34,211,238,.6)':'rgba(34,211,238,.18)'}`,borderRadius:14,padding:'32px 24px',textAlign:'center',cursor:'pointer',transition:'all .2s',background:isDragActive?'rgba(34,211,238,.04)':'transparent'}}>
          <input {...getInputProps()}/>
          <Upload size={32} color="#334155" style={{margin:'0 auto 12px'}}/>
          <div style={{fontSize:13,color:'#64748b',marginBottom:4}}>{isDragActive?'Drop PDFs here...':'Drag and drop PDF answer sheets or click to browse'}</div>
          <div style={{fontSize:11,color:'#334155'}}>Maximum 100 files per batch</div>
        </div>
        {pdfs.length>0&&(
          <div style={{marginTop:14}}>
            <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',marginBottom:10}}>
              <span style={{fontSize:13,fontWeight:600,color:'#94a3b8'}}>{pdfs.length} file(s) selected</span>
              <button onClick={()=>setPdfs([])} disabled={running} style={{fontSize:12,color:running?'#64748b':'#fb7185',background:'none',border:'none',cursor:running?'not-allowed':'pointer'}}>Clear all</button>
            </div>
            
            {/* Dynamic Parallel Processing Grid */}
            <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill, minmax(260px, 1fr))',gap:10,maxHeight:300,overflowY:'auto',paddingRight:5}}>
              {pdfs.map((f,i)=>{
                const isSuccess = ptLogs.includes(`SUCCESS - ${f.name}`);
                const isError = ptLogs.includes(`ERROR - ${f.name}`);
                const isSkipped = ptLogs.includes(`DUPLICATE - ${f.name}`);
                const isProcessed = isSuccess || isError || isSkipped;
                const isProcessing = running && !isProcessed;
                
                return (
                  <div key={i} style={{display:'flex',alignItems:'center',justifyContent:'space-between',padding:'12px 14px',background:'rgba(255,255,255,.03)',borderRadius:8,fontSize:12,border:`1px solid ${isSuccess?'rgba(52,211,153,.2)':isSkipped?'rgba(251,191,36,.2)':isError?'rgba(251,113,133,.2)':isProcessing?'rgba(34,211,238,.3)':'transparent'}`}}>
                    <span style={{color:'#94a3b8',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis',maxWidth:180}}>{f.name}</span>
                    {running ? (
                      <div style={{display:'flex',alignItems:'center',gap:6}}>
                        {isSuccess && <CheckCircle size={14} color="#34d399"/>}
                        {isSkipped && <SkipForward size={14} color="#fbbf24"/>}
                        {isError && <AlertCircle size={14} color="#fb7185"/>}
                        {isProcessing && <LoaderCircle size={14} className="spin" color="#22d3ee"/>}
                        <span style={{fontSize:10,color:isSuccess?'#34d399':isSkipped?'#fbbf24':isError?'#fb7185':'#22d3ee'}}>{isSuccess?'Done':isSkipped?'Skipped':isError?'Failed':isProcessing?'Evaluating...':'Waiting'}</span>
                      </div>
                    ) : (
                      <button onClick={()=>setPdfs(p=>p.filter((_,j)=>j!==i))} style={{background:'none',border:'none',cursor:'pointer',color:'#475569'}}><X size={13}/></button>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </div>
      {/* Step 3 */}
      <div className="glass" style={{padding:28}}>
        {step(3,'Run Parallel Evaluation')}
        <button onClick={handleEvaluate} disabled={running||!selId||pdfs.length===0} className="btn-p">
          <Play size={15}/>{running?'Evaluating...':'Start Evaluation'}
        </button>
        {jobStatus&&(
          <div style={{marginTop:20,display:'flex',flexDirection:'column',gap:12}}>
            <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',fontSize:13}}>
              <span style={{color:'#94a3b8',fontWeight:600}}>Progress</span>
              <span style={{color:'#22d3ee',fontFamily:'JetBrains Mono,monospace',fontWeight:700}}>{jobStatus.done}/{jobStatus.total} ({pct}%)</span>
            </div>
            <div style={{height:6,borderRadius:99,background:'rgba(255,255,255,.06)',overflow:'hidden'}}>
              <div style={{height:6,borderRadius:99,background:'linear-gradient(90deg,#06b6d4,#22d3ee)',width:`${pct}%`,transition:'width .3s'}}/>
            </div>
            <div style={{background:'rgba(0,0,0,.4)',borderRadius:12,padding:14,maxHeight:128,overflowY:'auto',fontFamily:'JetBrains Mono,monospace',fontSize:11,color:'#22d3ee',border:'1px solid rgba(34,211,238,.1)'}}>
              {jobStatus.log.slice(-12).map((l,i)=><div key={i} style={{opacity:.7+i*.025}}>{l}</div>)}
            </div>
          </div>
        )}
        {results&&(
          <div style={{marginTop:20,display:'grid',gridTemplateColumns:'repeat(3,1fr)',gap:12}}>
            {[
              {icon:CheckCircle,value:results.success.length,label:'Evaluated',color:'#34d399',bg:'rgba(52,211,153,.08)',border:'rgba(52,211,153,.2)'},
              {icon:SkipForward,value:results.duplicates.length,label:'Duplicates skipped',color:'#fbbf24',bg:'rgba(251,191,36,.08)',border:'rgba(251,191,36,.2)'},
              {icon:AlertCircle,value:results.errors.length,label:'Errors',color:'#fb7185',bg:'rgba(251,113,133,.08)',border:'rgba(251,113,133,.2)'},
            ].map(({icon:Icon,value,label,color,bg,border})=>(
              <div key={label} style={{padding:'16px 20px',background:bg,border:`1px solid ${border}`,borderRadius:14,display:'flex',alignItems:'center',gap:14}}>
                <Icon size={24} color={color}/>
                <div>
                  <div style={{fontSize:28,fontWeight:800,color,fontFamily:'JetBrains Mono,monospace',lineHeight:1}}>{value}</div>
                  <div style={{fontSize:11,color:'#64748b',marginTop:3}}>{label}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}