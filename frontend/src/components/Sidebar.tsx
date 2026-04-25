import{NavLink,useNavigate}from 'react-router-dom'
import{LayoutDashboard,Upload,BarChart2,Database,Activity,LogOut}from 'lucide-react'
import{useAuthStore}from '../store/authStore'
import{authLogout}from '../api/client'
import toast from 'react-hot-toast'
const NAV=[{to:'/dashboard',icon:LayoutDashboard,label:'Dashboard'},{to:'/upload',icon:Upload,label:'Batch Upload'},{to:'/results',icon:BarChart2,label:'Evaluation'},{to:'/records',icon:Database,label:'Records'},{to:'/status',icon:Activity,label:'System Health'}]
export default function Sidebar(){
  const{clearAuth,username}=useAuthStore();const nav=useNavigate()
  const handleLogout=async()=>{try{await authLogout()}catch{};clearAuth();nav('/login');toast.success('Logged out')}
  return(
    <aside style={{width:220,background:'rgba(6,12,26,.97)',borderRight:'1px solid rgba(255,255,255,.06)',display:'flex',flexDirection:'column',flexShrink:0}}>
      <div style={{padding:'24px 20px 20px',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
        <div style={{display:'flex',alignItems:'center',gap:10,marginBottom:4}}>
          <div style={{width:8,height:8,borderRadius:'50%',background:'#22d3ee',boxShadow:'0 0 8px rgba(34,211,238,.6)'}} className="dot-p"/>
          <span style={{fontSize:11,fontWeight:800,letterSpacing:'.2em',color:'#22d3ee'}}>KAES</span>
        </div>
        <div style={{fontSize:10,color:'#334155',letterSpacing:'.12em',fontWeight:600,paddingLeft:18}}>ACADEMIC CURATOR v2</div>
      </div>
      <div style={{padding:'16px 20px',borderBottom:'1px solid rgba(255,255,255,.04)'}}>
        <div style={{display:'flex',alignItems:'center',gap:10}}>
          <div style={{width:32,height:32,borderRadius:8,background:'linear-gradient(135deg,rgba(34,211,238,.15),rgba(6,182,212,.1))',border:'1px solid rgba(34,211,238,.2)',display:'flex',alignItems:'center',justifyContent:'center',fontSize:13,fontWeight:700,color:'#22d3ee'}}>{(username||'A')[0].toUpperCase()}</div>
          <div><div style={{fontSize:12,fontWeight:600,color:'#e2e8f0'}}>{username||'Admin'}</div><div style={{fontSize:10,color:'#475569',letterSpacing:'.08em'}}>LEAD CURATOR</div></div>
        </div>
      </div>
      <nav style={{flex:1,padding:'12px 10px',display:'flex',flexDirection:'column',gap:2}}>
        {NAV.map(({to,icon:Icon,label})=>(
          <NavLink key={to} to={to} style={({isActive})=>({display:'flex',alignItems:'center',gap:10,padding:'10px 12px',borderRadius:10,fontSize:13,fontWeight:isActive?600:400,textDecoration:'none',transition:'all .2s',color:isActive?'#22d3ee':'#64748b',background:isActive?'rgba(34,211,238,.08)':'transparent',borderLeft:isActive?'2px solid #22d3ee':'2px solid transparent'})}>
            <Icon size={16}/>{label}
          </NavLink>
        ))}
      </nav>
      <div style={{padding:'12px 10px',borderTop:'1px solid rgba(255,255,255,.05)'}}>
        <button onClick={handleLogout} style={{display:'flex',alignItems:'center',gap:10,width:'100%',padding:'10px 12px',borderRadius:10,fontSize:13,color:'#475569',background:'none',border:'none',cursor:'pointer'}}
          onMouseOver={e=>{const b=e.currentTarget;b.style.color='#fb7185';b.style.background='rgba(251,113,133,.06)'}}
          onMouseOut={e=>{const b=e.currentTarget;b.style.color='#475569';b.style.background='none'}}>
          <LogOut size={15}/>Logout
        </button>
        <div style={{marginTop:6,padding:'0 12px',fontSize:10,color:'#1e3a5f',letterSpacing:'.08em'}}>OCR: OPTIMAL - AI: ACTIVE</div>
      </div>
    </aside>
  )
}