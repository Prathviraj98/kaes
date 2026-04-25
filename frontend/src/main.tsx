import React from 'react'
import ReactDOM from 'react-dom/client'
import{BrowserRouter}from 'react-router-dom'
import{Toaster}from 'react-hot-toast'
import App from './App'
import './index.css'
ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <App/>
      <Toaster position="top-right" toastOptions={{duration:4000,style:{background:'#0a1428',color:'#e2e8f0',border:'1px solid rgba(255,255,255,.08)',borderRadius:'14px',fontSize:'13px',padding:'14px 18px'},success:{iconTheme:{primary:'#22d3ee',secondary:'#03070f'}},error:{iconTheme:{primary:'#fb7185',secondary:'#03070f'}}}}/>
    </BrowserRouter>
  </React.StrictMode>
)