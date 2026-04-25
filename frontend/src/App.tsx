import{Routes,Route,Navigate}from 'react-router-dom'
import Layout    from './components/Layout'
import Login     from './pages/Login'
import Dashboard from './pages/Dashboard'
import Upload    from './pages/Upload'
import Results   from './pages/Results'
import Records   from './pages/Records'
import Status    from './pages/Status'
export default function App(){
  return(
    <Routes>
      <Route path="/login" element={<Login/>}/>
      <Route path="/" element={<Layout/>}>
        <Route index element={<Navigate to="/dashboard" replace/>}/>
        <Route path="dashboard" element={<Dashboard/>}/>
        <Route path="upload"    element={<Upload/>}/>
        <Route path="results"   element={<Results/>}/>
        <Route path="records"   element={<Records/>}/>
        <Route path="status"    element={<Status/>}/>
      </Route>
    </Routes>
  )
}