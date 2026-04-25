import{useState}from 'react'
import{useNavigate}from 'react-router-dom'
import{Shield,Lock,User,Eye,EyeOff,Cpu}from 'lucide-react'
import toast from 'react-hot-toast'
import{authLogin}from '../api/client'
import{useAuthStore}from '../store/authStore'
export default function Login(){
  const[u,setU]=useState('');const[p,setP]=useState('');const[sp,setSp]=useState(false);const[ld,setLd]=useState(false)
  const{setAuth}=useAuthStore();const nav=useNavigate()
  const submit=async(e:React.FormEvent)=>{
    e.preventDefault();if(!u||!p) return toast.error('Enter credentials')
    setLd(true);try{const r=await authLogin(u,p);setAuth(r.token,r.username);nav('/dashboard')}
    catch{toast.error('Authentication failed')}finally{setLd(false)}
  }
  return(
    <div style={{minHeight:'100vh',background:'#03070f',display:'flex',alignItems:'center',justifyContent:'center',padding:24,position:'relative',overflow:'hidden'}} className="bg-grid">
      <div style={{position:'absolute',top:'-20%',left:'50%',transform:'translateX(-50%)',width:600,height:400,background:'radial-gradient(ellipse,rgba(34,211,238,.06) 0%,transparent 70%)',pointerEvents:'none'}}/>
      <div style={{width:'100%',maxWidth:420}} className="fi">
        <div style={{textAlign:'center',marginBottom:36}}>
          <div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:8,marginBottom:14}}>
            <div style={{width:8,height:8,borderRadius:'50%',background:'#22d3ee',boxShadow:'0 0 12px rgba(34,211,238,.7)'}} className="dot-p"/>
            <span style={{fontSize:10,fontWeight:800,letterSpacing:'.25em',color:'#22d3ee'}}>KAES ACADEMIC CURATOR</span>
          </div>
          <h1 style={{fontSize:26,fontWeight:800,color:'#f1f5f9',margin:'0 0 8px',letterSpacing:'-.02em'}}>Secure Institutional Access</h1>
          <p style={{fontSize:13,color:'#475569',margin:0}}>Advanced Automated Evaluation Intelligence</p>
          <div style={{display:'flex',justifyContent:'center',gap:24,marginTop:20,padding:'14px 0',borderTop:'1px solid rgba(255,255,255,.05)',borderBottom:'1px solid rgba(255,255,255,.05)'}}>
            {[['99.8%','OCR ACCURACY'],['12M+','SCRIPTS'],['256-bit','ENCRYPTION']].map(([v,l])=>(
              <div key={l} style={{textAlign:'center'}}>
                <div style={{fontSize:14,fontWeight:700,color:'#22d3ee',fontFamily:'JetBrains Mono,monospace'}}>{v}</div>
                <div style={{fontSize:9,color:'#334155',letterSpacing:'.12em',fontWeight:600,marginTop:2}}>{l}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="glass" style={{padding:32}}>
          <div style={{display:'flex',alignItems:'center',gap:10,marginBottom:24}}><Shield size={18} color="#22d3ee"/><span style={{fontSize:13,fontWeight:600,color:'#94a3b8'}}>Administrator Login</span></div>
          <form onSubmit={submit} style={{display:'flex',flexDirection:'column',gap:16}}>
            <div>
              <label className="label">Institutional ID</label>
              <div style={{position:'relative'}}>
                <User size={15} color="#475569" style={{position:'absolute',left:14,top:'50%',transform:'translateY(-50%)',pointerEvents:'none'}}/>
                <input className="inp" style={{paddingLeft:42}} value={u} onChange={e=>setU(e.target.value)} placeholder="admin@university.edu.in"/>
              </div>
            </div>
            <div>
              <label className="label">Security Key</label>
              <div style={{position:'relative'}}>
                <Lock size={15} color="#475569" style={{position:'absolute',left:14,top:'50%',transform:'translateY(-50%)',pointerEvents:'none'}}/>
                <input className="inp" style={{paddingLeft:42,paddingRight:42}} type={sp?'text':'password'} value={p} onChange={e=>setP(e.target.value)} placeholder="Your security key"/>
                <button type="button" onClick={()=>setSp(!sp)} style={{position:'absolute',right:14,top:'50%',transform:'translateY(-50%)',background:'none',border:'none',cursor:'pointer',color:'#475569'}}>
                  {sp?<EyeOff size={15}/>:<Eye size={15}/>}
                </button>
              </div>
            </div>
            <div style={{display:'flex',alignItems:'center',gap:8,paddingTop:4}}>
              <input type="checkbox" id="trust" style={{accentColor:'#22d3ee'}}/>
              <label htmlFor="trust" style={{fontSize:12,color:'#475569',cursor:'pointer'}}>Trusted administrative device</label>
            </div>
            <button type="submit" className="btn-p" disabled={ld} style={{width:'100%',justifyContent:'center',marginTop:4}}>
              <Cpu size={15}/>{ld?'Authenticating...':'Authenticate & Proceed'}
            </button>
          </form>
        </div>
        <p style={{textAlign:'center',marginTop:20,fontSize:11,color:'#1e3a5f',letterSpacing:'.08em'}}>2024 Academic Curator Systems - Proprietary and Confidential</p>
      </div>
    </div>
  )
}