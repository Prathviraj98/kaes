import{useLocation}from 'react-router-dom'
import{Bell,ChevronRight}from 'lucide-react'
const T:Record<string,{title:string;sub:string}>={'/dashboard':{title:'Dashboard',sub:'Institutional Overview'},'/upload':{title:'Batch Upload Terminal',sub:'Initialize automated evaluation'},'/results':{title:'Evaluation Results',sub:'Automated processing complete'},'/records':{title:'Records Management',sub:'Database administration'},'/status':{title:'System Health',sub:'Real-time operational status'}}
export default function Topbar(){
  const{pathname}=useLocation();const i=T[pathname]||{title:'KAES',sub:'Academic Curator'}
  return(
    <header style={{background:'rgba(6,12,26,.95)',borderBottom:'1px solid rgba(255,255,255,.05)',padding:'14px 24px',display:'flex',alignItems:'center',justifyContent:'space-between',backdropFilter:'blur(10px)',flexShrink:0}}>
      <div>
        <div style={{display:'flex',alignItems:'center',gap:8,marginBottom:2}}><span style={{fontSize:10,color:'#334155',letterSpacing:'.12em',fontWeight:600}}>KAES</span><ChevronRight size={12} color="#334155"/><span style={{fontSize:10,color:'#475569',letterSpacing:'.1em',fontWeight:600}}>{i.title.toUpperCase()}</span></div>
        <h1 style={{fontSize:18,fontWeight:700,color:'#f1f5f9',margin:0,lineHeight:1.2}}>{i.title}</h1>
        <p style={{fontSize:12,color:'#475569',margin:'2px 0 0'}}>{i.sub}</p>
      </div>
      <div style={{display:'flex',alignItems:'center',gap:12}}>
        <div style={{fontSize:11,color:'#22d3ee',fontFamily:'JetBrains Mono,monospace',background:'rgba(34,211,238,.06)',border:'1px solid rgba(34,211,238,.15)',padding:'5px 12px',borderRadius:8}}>CENTRALIZED SERVER: OPERATIONAL</div>
        <button style={{width:36,height:36,borderRadius:10,background:'rgba(255,255,255,.04)',border:'1px solid rgba(255,255,255,.07)',display:'flex',alignItems:'center',justifyContent:'center',cursor:'pointer',color:'#64748b'}}><Bell size={16}/></button>
      </div>
    </header>
  )
}