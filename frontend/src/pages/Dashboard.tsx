import{useEffect,useState}from 'react'
import{Link}from 'react-router-dom'
import{FileText,Clock,Activity,TrendingUp,ArrowRight,Brain,Zap,Cpu}from 'lucide-react'
import{fetchStats,fetchAnswerKeys,fetchEvaluations}from '../api/client'
import type{Stats,AnswerKey,Evaluation}from '../types'
export default function Dashboard(){
  const[stats,setStats]=useState<Stats|null>(null)
  const[keys,setKeys]=useState<AnswerKey[]>([])
  const[recent,setRecent]=useState<Evaluation[]>([])
  useEffect(()=>{fetchStats().then(setStats);fetchAnswerKeys().then(setKeys);fetchEvaluations().then(r=>setRecent(r.slice(0,4)))},[])
  const kpis=[
    {icon:FileText, label:'PAPERS EVALUATED',  value:stats?.total??'--',      sub:'+12% vs last term',color:'#22d3ee',glow:'rgba(34,211,238,.12)',badge:'VERIFIED',bc:'bc-c'},
    {icon:Clock,    label:'PENDING VALIDATION', value:0,                       sub:'All clear',        color:'#fbbf24',glow:'rgba(251,191,36,.1)', badge:'ACTION REQ',bc:'bc-g'},
    {icon:Activity, label:'SYSTEM HEALTH',      value:'99.8%',                 sub:'All nodes OK',     color:'#34d399',glow:'rgba(52,211,153,.1)', badge:'PERFORMANCE',bc:'bc-e'},
    {icon:TrendingUp,label:'AVERAGE SCORE',     value:stats?`${stats.avg_pct}%`:'--',sub:`Max: ${stats?.max_pct??0}%`,color:'#a78bfa',glow:'rgba(167,139,250,.1)',badge:'ANALYTICS',bc:'bc-p'},
  ]
  return(
    <div style={{display:'flex',flexDirection:'column',gap:24}} className="fi">
      <div style={{display:'grid',gridTemplateColumns:'repeat(4,1fr)',gap:16}}>
        {kpis.map(({icon:Icon,label,value,sub,color,glow,badge,bc})=>(
          <div key={label} className="glass kpi" style={{position:'relative',overflow:'hidden'}}>
            <div style={{position:'absolute',top:-20,right:-20,width:90,height:90,borderRadius:'50%',background:glow,filter:'blur(24px)',pointerEvents:'none'}}/>
            <div style={{display:'flex',alignItems:'center',justifyContent:'space-between'}}><span style={{fontSize:9,fontWeight:700,letterSpacing:'.12em',color:'#334155'}}>{label}</span><span className={`bc ${bc}`} style={{fontSize:9}}>{badge}</span></div>
            <div style={{fontSize:34,fontWeight:800,color,fontFamily:'JetBrains Mono,monospace',lineHeight:1.1}}>{value}</div>
            <div style={{display:'flex',alignItems:'center',gap:8}}><Icon size={13} color="#475569"/><span style={{fontSize:11,color:'#475569'}}>{sub}</span></div>
          </div>
        ))}
      </div>
      <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:20}}>
        <div className="glass" style={{padding:24}}>
          <div style={{display:'flex',alignItems:'center',gap:10,marginBottom:20}}><Cpu size={16} color="#22d3ee"/><span style={{fontSize:12,fontWeight:700,color:'#94a3b8',letterSpacing:'.08em'}}>BATCH INGESTION TERMINAL</span><span className="bc bc-e" style={{marginLeft:'auto',fontSize:9}}>SECURE</span></div>
          <div style={{display:'flex',flexDirection:'column',gap:10,marginBottom:16}}>
            {[['Answer Key (CSV)','Upload evaluation criteria'],['Answer Sheets (PDF)','Batch upload - Max 100 files']].map(([l,d])=>(
              <div key={l} style={{padding:'14px 16px',background:'rgba(255,255,255,.02)',border:'1px dashed rgba(34,211,238,.18)',borderRadius:12}}><div style={{fontSize:12,fontWeight:600,color:'#94a3b8',marginBottom:3}}>{l}</div><div style={{fontSize:11,color:'#475569'}}>{d}</div></div>
            ))}
          </div>
          <Link to="/upload" className="btn-p" style={{width:'100%',justifyContent:'center',display:'flex'}}>Initiate Processing<ArrowRight size={14}/></Link>
        </div>
        <div className="glass" style={{padding:24}}>
          <div style={{display:'flex',alignItems:'center',gap:10,marginBottom:16}}><Brain size={16} color="#a78bfa"/><span style={{fontSize:12,fontWeight:700,color:'#94a3b8',letterSpacing:'.08em'}}>CURATOR INSIGHT</span><span className="bc bc-p" style={{marginLeft:'auto',fontSize:9}}>AI ACTIVE</span></div>
          <div style={{padding:'14px 16px',background:'rgba(167,139,250,.06)',border:'1px solid rgba(167,139,250,.12)',borderRadius:12,marginBottom:12}}>
            <div style={{fontSize:11,fontWeight:700,color:'#a78bfa',marginBottom:4}}>Consistency Delta</div>
            <div style={{fontSize:28,fontWeight:800,color:'#f1f5f9',fontFamily:'JetBrains Mono,monospace',marginBottom:6}}>+0.420</div>
            <div style={{fontSize:11,color:'#64748b',lineHeight:1.6}}>Evaluation logic shows high correlation. LLM confidence is optimal.</div>
          </div>
          <div style={{display:'flex',gap:8}}>
          {[['TF-IDF','10%','#22d3ee'],['SEMANTIC','90%','#a78bfa']].map(([l,v,c])=>(
              <div key={l} style={{flex:1,padding:'10px 14px',background:'rgba(255,255,255,.03)',border:'1px solid rgba(255,255,255,.06)',borderRadius:10}}>
                <div style={{fontSize:9,fontWeight:700,letterSpacing:'.12em',color:'#475569',marginBottom:4}}>{l}</div>
                <div style={{fontSize:20,fontWeight:800,color:c as string,fontFamily:'JetBrains Mono,monospace'}}>{v}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="glass" style={{padding:24}}>
        <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',marginBottom:16}}>
          <div style={{display:'flex',alignItems:'center',gap:10}}><Zap size={16} color="#fbbf24"/><span style={{fontSize:12,fontWeight:700,color:'#94a3b8',letterSpacing:'.08em'}}>ACTIVE PROCESSING QUEUE</span></div>
          <Link to="/upload" style={{fontSize:12,color:'#22d3ee',textDecoration:'none',display:'flex',alignItems:'center',gap:4}}>View all<ArrowRight size={12}/></Link>
        </div>
        {keys.length===0?(
          <div style={{padding:'24px',textAlign:'center',color:'#334155',fontSize:12}}>No sessions. <Link to="/upload" style={{color:'#22d3ee',textDecoration:'none'}}>Upload answer sheets</Link> to begin.</div>
        ):(
          <table className="tbl">
            <thead><tr><th>BATCH ID</th><th>SESSION</th><th>SUBJECT</th><th>QUESTIONS</th><th>MARKS</th><th>STATUS</th></tr></thead>
            <tbody>{keys.slice(0,6).map(k=>(
              <tr key={k.id}>
                <td><span style={{fontFamily:'JetBrains Mono,monospace',fontSize:11,color:'#22d3ee'}}>#BC-{String(k.id).padStart(5,'0')}</span></td>
                <td style={{fontWeight:500,color:'#e2e8f0'}}>{k.session_name}</td>
                <td style={{color:'#64748b'}}>{k.subject_name||'--'}</td>
                <td style={{fontFamily:'JetBrains Mono,monospace'}}>{k.total_questions}</td>
                <td style={{fontFamily:'JetBrains Mono,monospace'}}>{k.total_marks}</td>
                <td><span className="bc bc-e">READY</span></td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
      {recent.length>0&&(
        <div className="glass" style={{padding:24}}>
          <div style={{fontSize:10,fontWeight:700,letterSpacing:'.14em',color:'#334155',marginBottom:14}}>RECENT ACTIVITY LOG</div>
          <div style={{display:'flex',flexDirection:'column',gap:8}}>{recent.map(ev=>(
            <div key={ev.id} style={{display:'flex',alignItems:'center',gap:12,padding:'10px 14px',background:'rgba(255,255,255,.02)',border:'1px solid rgba(255,255,255,.04)',borderRadius:10}}>
              <div style={{width:6,height:6,borderRadius:'50%',background:'#34d399',flexShrink:0}}/>
              <span style={{flex:1,fontSize:12,color:'#94a3b8'}}>Verified <strong style={{color:'#e2e8f0'}}>{ev.name||ev.usn}</strong> - Score: <strong style={{color:'#22d3ee'}}>{ev.marks_obtained}/{ev.total_marks}</strong> - Grade: <strong style={{color:'#a78bfa'}}>{ev.grade}</strong></span>
              <span style={{fontSize:10,color:'#334155',fontFamily:'JetBrains Mono,monospace'}}>{ev.evaluated_at?.slice(0,10)}</span>
            </div>
          ))}</div>
        </div>
      )}
    </div>
  )
}