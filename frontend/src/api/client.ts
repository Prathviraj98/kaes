import axios from 'axios'
import toast from 'react-hot-toast'
import type{AnswerKey,Evaluation,Stats,AuditEntry}from '../types'

// VITE_API_BASE = full origin of the backend (no trailing slash), e.g.
//   https://your-username-kaes.hf.space
// In dev (npm run dev) leave it unset — Vite proxies /api → localhost:8000.
const RAW_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/+$/,'') || ''
export const API_BASE = RAW_BASE                       // bare origin (or '')
export const API_PREFIX = `${RAW_BASE}/api`            // baseURL for axios

const api=axios.create({baseURL:API_PREFIX})
api.interceptors.request.use(cfg=>{const t=localStorage.getItem('kaes_token');if(t)cfg.headers!.Authorization=`Bearer ${t}`;return cfg})
api.interceptors.response.use(r=>r,err=>{const m=err.response?.data?.detail||err.message||'Request failed';if(err.response?.status!==401)toast.error(m);return Promise.reject(err)})
export const authLogin=(u:string,p:string)=>api.post('/auth/login',{username:u,password:p}).then(r=>r.data)
export const authLogout=()=>api.post('/auth/logout').then(r=>r.data)
export const fetchAnswerKeys=():Promise<AnswerKey[]>=>api.get('/answer-keys').then(r=>r.data)
export const fetchAnswerKey=(id:number):Promise<AnswerKey>=>api.get(`/answer-keys/${id}`).then(r=>r.data)
export const deleteAnswerKey=(id:number)=>api.delete(`/answer-keys/${id}`).then(r=>r.data)
export const uploadAnswerKey=(fd:FormData):Promise<AnswerKey>=>api.post('/answer-keys',fd).then(r=>r.data)
export const startEvaluation=(fd:FormData)=>api.post('/evaluate/start',fd).then(r=>r.data)
export const getJobProgress=(id:string)=>api.get(`/evaluate/${id}/progress`).then(r=>r.data)
export const fetchEvaluations=(p?:{answer_key_id?:number;search?:string}):Promise<Evaluation[]>=>api.get('/evaluations',{params:p}).then(r=>r.data)
export const fetchEvaluation=(id:number):Promise<Evaluation>=>api.get(`/evaluations/${id}`).then(r=>r.data)
export const deleteEvaluation=(id:number)=>api.delete(`/evaluations/${id}`).then(r=>r.data)
export const deleteAllEvaluations=(kid?:number)=>api.delete('/evaluations',{data:{answer_key_id:kid}}).then(r=>r.data)
export const fetchStats=(kid?:number):Promise<Stats>=>api.get('/stats',{params:{answer_key_id:kid}}).then(r=>r.data)
export const fetchAuditLog=():Promise<AuditEntry[]>=>api.get('/audit-log').then(r=>r.data)
export const exportCsvUrl=(kid?:number)=>`${API_PREFIX}/evaluations/export/csv${kid?'?answer_key_id='+kid:''}`
export const fetchHealth=():Promise<import('../types').SystemHealth>=>(api.get('/health').then(r=>r.data))