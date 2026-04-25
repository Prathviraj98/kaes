import{Outlet,Navigate}from 'react-router-dom'
import{useAuthStore}from '../store/authStore'
import Sidebar from './Sidebar'
import Topbar  from './Topbar'
export default function Layout(){
  const{isLoggedIn}=useAuthStore()
  if(!isLoggedIn) return <Navigate to="/login" replace/>
  return(
    <div style={{display:'flex',height:'100vh',overflow:'hidden',background:'#03070f'}}>
      <Sidebar/>
      <div style={{flex:1,display:'flex',flexDirection:'column',overflow:'hidden'}}>
        <Topbar/>
        <main style={{flex:1,overflowY:'auto',padding:'24px'}} className="bg-grid"><Outlet/></main>
      </div>
    </div>
  )
}