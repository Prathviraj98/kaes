import{useEffect,useState}from 'react'
import{Search,Trash2,Trash,Shield}from 'lucide-react'
import toast from 'react-hot-toast'
import{fetchAnswerKeys,fetchEvaluations,deleteEvaluation,deleteAllEvaluations,fetchAuditLog,deleteAnswerKey}from '../api/client'
import{useAuthStore}from '../store/authStore'
import type{AnswerKey,Evaluation,AuditEntry}from '../types'
function GradeTag({grade}:{grade:string}){
  const C:Record<string,string>={'O':'#a78bfa','A+':'#34d399','A':'#22d3ee','B+':'#2dd4bf','B':'#fbbf24','C':'#fb923c','F':'#fb7185'}
  const c=C[grade||'']||'#64748b'
  return <span style={{padding:'3px 10px',borderRadius:8,fontSize:11,fontWeight:700,background:`${c}18`,color:c,border:`1px solid ${c}40`}}>{grade || '--'}</span>
}
export default function Records(){
  const{isLoggedIn}=useAuthStore()
  const[keys,setKeys]=useState<AnswerKey[]>([])
  const[selKey,setSelKey]=useState<number|undefined>()
  const[evals,setEvals]=useState<Evaluation[]>([])
  const[search,setSearch]=useState('')
  const[selIds,setSelIds]=useState<Set<number>>(new Set())
  const[loading,setLoading]=useState(false)
  const[dangerConfirm,setDangerConfirm]=useState(false)
  const[audit,setAudit]=useState<AuditEntry[]>([])
  useEffect(()=>{fetchAnswerKeys().then(setKeys);fetchAuditLog().then(setAudit)},[])
  useEffect(()=>{fetchEvaluations({answer_key_id:selKey,search}).then(setEvals);setSelIds(new Set())},[selKey,search])
  const toggle=(id:number)=>setSelIds(p=>{const n=new Set(p);n.has(id)?n.delete(id):n.add(id);return n})
  const handleDeleteSel=async()=>{
    setLoading(true)
    try{await Promise.all([...selIds].map(id=>deleteEvaluation(id)));toast.success(`Deleted ${selIds.size} record(s)`);setEvals(p=>p.filter(e=>!selIds.has(e.id)));setSelIds(new Set());fetchAuditLog().then(setAudit)}
    finally{setLoading(false)}
  }
  const handleDeleteAll=async()=>{
    if(!confirm('Delete ALL student records for this session?'))return;setLoading(true)
    try{await deleteAllEvaluations(selKey);toast.success('All records deleted');setEvals([]);fetchAuditLog().then(setAudit)}
    finally{setLoading(false)}
  }
  const handleDeleteSession=async()=>{
    if(!selKey) return;
    if(!confirm('WARNING: Deleting this session will PERMANENTLY remove the answer key and ALL student records. Continue?'))return;setLoading(true)
    try{await deleteAnswerKey(selKey);toast.success('Session deleted');setSelKey(undefined);fetchAnswerKeys().then(setKeys);fetchEvaluations().then(setEvals);fetchAuditLog().then(setAudit)}
    finally{setLoading(false)}
  }
  if(!isLoggedIn) return(
    <div style={{display:'flex',alignItems:'center',justifyContent:'center',minHeight:400}}>
      <div style={{textAlign:'center',color:'#334155'}}>
        <Shield size={40} color="#1e3a5f" style={{margin:'0 auto 14px'}}/>
        <p style={{fontSize:14}}>Admin authentication required. Please <a href="/login" style={{color:'#22d3ee'}}>login</a> first.</p>
      </div>
    </div>
  )
  return(
    <div style={{display:'flex',flexDirection:'column',gap:20}} className="fi">
      <div className="glass" style={{padding:20,display:'flex',flexWrap:'wrap',alignItems:'center',gap:12}}>
        <div style={{display:'flex',alignItems:'center',gap:8}}>
          <select className="inp" style={{width:240,fontFamily:'Inter,sans-serif'}} value={selKey||''} onChange={e=>setSelKey(Number(e.target.value)||undefined)}>
            <option value="">All Sessions</option>
            {keys.map(k=><option key={k.id} value={k.id}>[{k.id}] {k.session_name}</option>)}
          </select>
          {selKey && (
            <button onClick={handleDeleteSession} disabled={loading} style={{background:'rgba(251,113,133,.1)',color:'#fb7185',padding:'8px 10px',borderRadius:10,border:'1px solid rgba(251,113,133,.2)',cursor:'pointer',display:'flex',alignItems:'center',justifyContent:'center'}} title="Delete Session & Key">
              <Trash2 size={16}/>
            </button>
          )}
        </div>
        <div style={{position:'relative',flex:1,minWidth:200}}>
          <Search size={15} color="#475569" style={{position:'absolute',left:14,top:'50%',transform:'translateY(-50%)',pointerEvents:'none'}}/>
          <input className="inp" style={{paddingLeft:42}} placeholder="Search..." value={search} onChange={e=>setSearch(e.target.value)}/>
        </div>
        {selIds.size>0&&(
          <button onClick={handleDeleteSel} disabled={loading} className="btn-d">
            <Trash2 size={15}/>Delete {selIds.size} selected
          </button>
        )}
      </div>
      <div className="glass" style={{padding:0,overflow:'hidden'}}>
        <div style={{padding:'14px 20px',borderBottom:'1px solid rgba(255,255,255,.06)',display:'flex',alignItems:'center',gap:10}}>
          <span style={{fontSize:11,fontWeight:700,letterSpacing:'.12em',color:'#334155'}}>DATABASE RECORDS</span>
          <span className="bc bc-c" style={{marginLeft:'auto',fontSize:9}}>{evals.length} RECORDS</span>
        </div>
        <div style={{overflowX:'auto'}}>
          <table className="tbl">
            <thead><tr>
              <th style={{width:40}}><input type="checkbox" style={{accentColor:'#22d3ee'}} onChange={e=>setSelIds(e.target.checked?new Set(evals.map(ev=>ev.id)):new Set())} checked={selIds.size===evals.length&&evals.length>0}/></th>
              <th>ID</th><th>NAME</th><th>USN</th><th>PERCENTAGE</th><th>GRADE</th><th>DATE</th>
            </tr></thead>
            <tbody>
              {evals.length===0?<tr><td colSpan={8} style={{textAlign:'center',padding:40,color:'#334155'}}>No records found</td></tr>
              :evals.map(ev=>(
                <tr key={ev.id} style={{background:selIds.has(ev.id)?'rgba(34,211,238,.04)':'transparent'}}>
                  <td><input type="checkbox" style={{accentColor:'#22d3ee'}} checked={selIds.has(ev.id)} onChange={()=>toggle(ev.id)}/></td>
                  <td style={{fontFamily:'JetBrains Mono,monospace',fontSize:11,color:'#334155'}}>{ev.id}</td>
                  <td style={{fontWeight:500,color:'#e2e8f0'}}>{ev.name||'--'}</td>
                  <td style={{fontFamily:'JetBrains Mono,monospace',fontSize:11,color:'#22d3ee'}}>{ev.usn || '--'}</td>
                  <td style={{fontFamily:'JetBrains Mono,monospace',fontWeight:700,color:'#f1f5f9'}}>{ev.percentage ?? 0}%</td>
                  <td><GradeTag grade={ev.grade}/></td>
                  <td style={{fontSize:11,color:'#334155',fontFamily:'JetBrains Mono,monospace'}}>{ev.evaluated_at?.slice(0,10) || '--/--/----'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {/* Danger zone */}
      <div style={{padding:24,background:'rgba(251,113,133,.05)',border:'1px solid rgba(251,113,133,.15)',borderRadius:18}}>
        <div style={{display:'flex',alignItems:'center',gap:10,marginBottom:14}}><Trash size={16} color="#fb7185"/><span style={{fontSize:13,fontWeight:700,color:'#fb7185',letterSpacing:'.06em'}}>DANGER ZONE - DELETE ALL RECORDS</span></div>
        <p style={{fontSize:12,color:'#64748b',marginBottom:14}}>Permanently delete all records for: <strong style={{color:'#fb7185'}}>{selKey?`Session #${selKey}`:'ALL sessions'}</strong></p>
        <label style={{display:'flex',alignItems:'center',gap:10,fontSize:12,color:'#94a3b8',cursor:'pointer',marginBottom:14}}>
          <input type="checkbox" style={{accentColor:'#fb7185'}} checked={dangerConfirm} onChange={e=>setDangerConfirm(e.target.checked)}/>
          I understand this action is permanent and cannot be undone
        </label>
        <button onClick={handleDeleteAll} disabled={!dangerConfirm||loading} className="btn-d">
          <Trash size={15}/>Delete ALL Records
        </button>
      </div>
      {/* Audit log */}
      {audit.length>0&&(
        <div className="glass" style={{padding:24}}>
          <div style={{fontSize:11,fontWeight:700,letterSpacing:'.14em',color:'#334155',marginBottom:16}}>AUDIT LOG</div>
          <table className="tbl">
            <thead><tr><th>ID</th><th>ADMIN</th><th>ACTION</th><th>TARGET</th><th>TIMESTAMP</th></tr></thead>
            <tbody>{audit.map(a=>(
              <tr key={a.id}>
                <td style={{fontFamily:'JetBrains Mono,monospace',fontSize:11,color:'#334155'}}>{a.id}</td>
                <td style={{fontWeight:500,color:'#e2e8f0'}}>{a.admin_username}</td>
                <td><span className="bc bc-r">{a.action}</span></td>
                <td style={{fontFamily:'JetBrains Mono,monospace',fontSize:11,color:'#64748b'}}>{a.target_detail}</td>
                <td style={{fontSize:11,color:'#334155',fontFamily:'JetBrains Mono,monospace'}}>{a.performed_at?.slice(0,19)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  )
}