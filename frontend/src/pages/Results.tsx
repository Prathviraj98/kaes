import { useEffect, useState, useMemo } from 'react'
import { Search, Download, Eye, CheckCircle, XCircle, Trophy, TrendingUp, Users, Award } from 'lucide-react'
import { fetchAnswerKeys, fetchEvaluations, fetchEvaluation, exportCsvUrl } from '../api/client'
import type { AnswerKey, Evaluation } from '../types'

// ─── Grade Tag ───────────────────────────────────────────────────────────────
function GradeTag({ grade }: { grade: string }) {
  const map: Record<string, [string, string]> = {
    'O':  ['rgba(167,139,250,.15)', '#a78bfa'],
    'A+': ['rgba(52,211,153,.15)',  '#34d399'],
    'A':  ['rgba(34,211,238,.15)',  '#22d3ee'],
    'B+': ['rgba(20,184,166,.15)', '#2dd4bf'],
    'B':  ['rgba(251,191,36,.15)', '#fbbf24'],
    'C':  ['rgba(251,146,60,.15)', '#fb923c'],
    'F':  ['rgba(251,113,133,.15)','#fb7185'],
  }
  const [bg, col] = map[grade] ?? ['rgba(100,116,139,.15)', '#64748b']
  return (
    <span style={{ padding:'3px 10px', borderRadius:8, fontSize:11, fontWeight:700,
      background:bg, color:col, border:`1px solid ${col}44` }}>
      {grade || '--'}
    </span>
  )
}

// ─── Score Bar ────────────────────────────────────────────────────────────────
function ScoreBar({ pct, showLabel = true }: { pct: number, showLabel?: boolean }) {
  const color = pct >= 70 ? '#34d399' : pct >= 50 ? '#22d3ee' : pct >= 40 ? '#fbbf24' : '#fb7185'
  return (
    <div style={{ display:'flex', alignItems:'center', gap:8 }}>
      <div style={{ flex:1, height:5, borderRadius:99, background:'rgba(255,255,255,.06)', overflow:'hidden', minWidth:60 }}>
        <div style={{ height:5, borderRadius:99, background:color, width:`${Math.min(pct,100)}%`, transition:'width .4s' }}/>
      </div>
      {showLabel && <span style={{ fontSize:12, color, fontWeight:700, fontFamily:'JetBrains Mono,monospace', minWidth:42 }}>{pct}%</span>}
    </div>
  )
}

// ─── Rank Medal ───────────────────────────────────────────────────────────────
function RankMedal({ rank }: { rank: number }) {
  if (rank === 1) return <span style={{ fontSize:18 }}>🥇</span>
  if (rank === 2) return <span style={{ fontSize:18 }}>🥈</span>
  if (rank === 3) return <span style={{ fontSize:18 }}>🥉</span>
  return <span style={{ fontFamily:'JetBrains Mono,monospace', fontSize:13, color:'#334155', fontWeight:700 }}>#{rank}</span>
}

// ─── Stat Card ────────────────────────────────────────────────────────────────
function StatCard({ icon: Icon, label, value, color }: { icon: any, label: string, value: string | number, color: string }) {
  return (
    <div style={{ padding:'16px 18px', background:'rgba(255,255,255,.03)', border:`1px solid ${color}22`,
      borderRadius:14, display:'flex', flexDirection:'column', gap:6 }}>
      <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:2 }}>
        <Icon size={14} color={color} />
        <span style={{ fontSize:10, fontWeight:700, letterSpacing:'.1em', color:'#334155' }}>{label}</span>
      </div>
      <div style={{ fontSize:22, fontWeight:800, color, fontFamily:'JetBrains Mono,monospace', lineHeight:1 }}>{value}</div>
    </div>
  )
}

// ─── Detail Modal ─────────────────────────────────────────────────────────────
function Modal({ ev, onClose }: { ev: Evaluation, onClose: () => void }) {
  const totalObtained = ev.marks_obtained ?? 0
  const totalMax = ev.total_marks ?? 0
  const questions = Array.isArray(ev.questions) ? ev.questions : []

  return (
    <div style={{ position:'fixed', inset:0, zIndex:50, display:'flex', alignItems:'center', justifyContent:'center', padding:16 }}>
      <div style={{ position:'absolute', inset:0, background:'rgba(0,0,0,.75)' }} onClick={onClose}/>
      <div style={{ position:'relative', background:'#060c1a', border:'1px solid rgba(255,255,255,.08)', borderRadius:20,
        width:'100%', maxWidth:800, maxHeight:'92vh', overflowY:'auto' }}>

        {/* Header */}
        <div style={{ position:'sticky', top:0, background:'#060c1a', borderBottom:'1px solid rgba(255,255,255,.06)',
          padding:'20px 24px', display:'flex', alignItems:'flex-start', justifyContent:'space-between',
          borderRadius:'20px 20px 0 0', zIndex:1 }}>
          <div>
            <div style={{ fontSize:18, fontWeight:700, color:'#f1f5f9', fontFamily:'JetBrains Mono,monospace' }}>
                {ev.usn || 'Unknown Student'}
            </div>
            <div style={{ fontSize:12, color:'#475569', marginTop:3 }}>
              {[ev.name, ev.question_paper_number && `QP ${ev.question_paper_number}`, ev.roll_number && `Roll ${ev.roll_number}`, ev.subject_name].filter(Boolean).join('  ·  ') || 'No additional identification'}
            </div>
          </div>
          <button onClick={onClose} style={{ width:32, height:32, borderRadius:8, background:'rgba(255,255,255,.06)',
            border:'none', cursor:'pointer', color:'#64748b', fontSize:18, display:'flex', alignItems:'center', justifyContent:'center' }}>✕</button>
        </div>

        <div style={{ padding:24, display:'flex', flexDirection:'column', gap:20 }}>
          {/* Summary cards */}
          <div style={{ display:'grid', gridTemplateColumns:'repeat(4,1fr)', gap:12 }}>
            {[
              { l:'Total Score', v:`${totalObtained} / ${totalMax}` },
              { l:'Percentage', v:`${ev.percentage ?? 0}%` },
              { l:'Grade', v:<GradeTag grade={ev.grade}/> },
              { l:'Result', v:ev.grade_label || 'Evaluated' },
            ].map(({ l, v }) => (
              <div key={l} style={{ padding:'14px 16px', background:'rgba(255,255,255,.03)',
                border:'1px solid rgba(255,255,255,.06)', borderRadius:12, textAlign:'center' }}>
                <div style={{ fontSize:10, color:'#334155', letterSpacing:'.1em', fontWeight:600, marginBottom:6 }}>{l}</div>
                <div style={{ fontSize:15, fontWeight:700, color:'#f1f5f9' }}>{v}</div>
              </div>
            ))}
          </div>

          {/* Question Breakdown Header */}
          <div style={{ fontSize:11, fontWeight:700, letterSpacing:'.1em', color:'#334155', paddingBottom:8,
            borderBottom:'1px solid rgba(255,255,255,.05)' }}>
            QUESTION-WISE BREAKDOWN
          </div>

          {/* Mini marks bar across all questions */}
          <div style={{ display:'flex', gap:3, alignItems:'flex-end', height:48 }}>
            {questions.map((q, i) => {
              const frac = q.max_marks > 0 ? (q.marks_awarded / q.max_marks) : 0
              const color = frac >= 0.7 ? '#34d399' : frac >= 0.4 ? '#fbbf24' : '#fb7185'
              return (
                <div key={i} title={`Q${q.question_no}: ${q.marks_awarded}/${q.max_marks}`}
                  style={{ flex:1, minWidth:8, height:Math.max(8, Math.round(frac * 48)),
                    background:color, borderRadius:'4px 4px 0 0', opacity:.85 }}/>
              )
            })}
          </div>

          {/* Per-question cards */}
          {questions.map((q, idx) => {
            if (!q) return null
            const pct = q.percentage ?? 0
            const bc = pct >= 70 ? '#34d399' : pct >= 40 ? '#fbbf24' : '#fb7185'
            return (
              <div key={q.question_no ?? idx} style={{ padding:16, background:'rgba(255,255,255,.02)',
                border:`1px solid ${bc}22`, borderRadius:14, borderLeft:`3px solid ${bc}` }}>
                <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:12 }}>
                  <span style={{ fontWeight:700, color:'#e2e8f0', fontSize:14 }}>Question {q.question_no ?? (idx + 1)}</span>
                  <div style={{ display:'flex', alignItems:'center', gap:10 }}>
                    <ScoreBar pct={pct} />
                    <span style={{ fontFamily:'JetBrains Mono,monospace', fontSize:13, color:bc, fontWeight:700, whiteSpace:'nowrap' }}>
                      {q.marks_awarded ?? 0} / {q.max_marks ?? 0}
                    </span>
                  </div>
                </div>
                <div style={{ display:'flex', flexDirection:'column', gap:8, fontSize:13 }}>
                  <div style={{ display:'flex', gap:8 }}>
                    <span style={{ color:'#475569', fontWeight:600, minWidth:80 }}>Question:</span>
                    <span style={{ color:'#94a3b8', flex:1 }}>{q.question_text || '--'}</span>
                  </div>
                  <div style={{ display:'flex', gap:8 }}>
                    <span style={{ color:'#475569', fontWeight:600, minWidth:80 }}>Model:</span>
                    <span style={{ color:'#64748b', flex:1 }}>{q.model_answer || '--'}</span>
                  </div>
                  <div style={{ display:'flex', gap:8 }}>
                    <span style={{ color:'#475569', fontWeight:600, minWidth:80 }}>Student:</span>
                    <span style={{ color:'#94a3b8', flex:1 }}>{q.student_answer || '(no answer recorded)'}</span>
                  </div>
                  <div style={{ display:'flex', gap:8 }}>
                    <span style={{ color:'#475569', fontWeight:600, minWidth:80 }}>Feedback:</span>
                    <em style={{ color:'#64748b', flex:1 }}>{q.feedback || 'None'}</em>
                  </div>
                </div>
                {/* Key concepts */}
                {((q.key_concepts_matched?.length ?? 0) > 0 || (q.key_concepts_missing?.length ?? 0) > 0) && (
                  <div style={{ marginTop:10, display:'flex', flexWrap:'wrap', gap:6 }}>
                    {(q.key_concepts_matched ?? []).map(c => (
                      <span key={c} style={{ display:'inline-flex', alignItems:'center', gap:4, padding:'3px 10px',
                        borderRadius:99, fontSize:11, background:'rgba(52,211,153,.1)', color:'#34d399', border:'1px solid rgba(52,211,153,.2)' }}>
                        <CheckCircle size={9}/>{c}
                      </span>
                    ))}
                    {(q.key_concepts_missing ?? []).map(c => (
                      <span key={c} style={{ display:'inline-flex', alignItems:'center', gap:4, padding:'3px 10px',
                        borderRadius:99, fontSize:11, background:'rgba(251,113,133,.1)', color:'#fb7185', border:'1px solid rgba(251,113,133,.2)' }}>
                        <XCircle size={9}/>{c}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

// ─── Main Results Page ────────────────────────────────────────────────────────
export default function Results() {
  const [keys, setKeys]     = useState<AnswerKey[]>([])
  const [evals, setEvals]   = useState<Evaluation[]>([])
  const [selKey, setSelKey] = useState<number | undefined>()
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [modal, setModal]   = useState<Evaluation | null>(null)
  const [view, setView]     = useState<'table' | 'rank'>('rank')

  useEffect(() => { fetchAnswerKeys().then(setKeys) }, [])
  useEffect(() => {
    setLoading(true)
    fetchEvaluations({ answer_key_id: selKey, search })
      .then(setEvals)
      .finally(() => setLoading(false))
  }, [selKey, search])

  const openModal = async (id: number) => {
    try { const d = await fetchEvaluation(id); setModal(d) }
    catch (e) { console.error(e); alert('Failed to load evaluation detail.') }
  }

  // Derived stats
  const stats = useMemo(() => {
    if (!evals.length) return null
    const sorted = [...evals].sort((a, b) => (b.percentage ?? 0) - (a.percentage ?? 0))
    const avg = evals.reduce((s, e) => s + (e.percentage ?? 0), 0) / evals.length
    const passed = evals.filter(e => (e.percentage ?? 0) >= 40).length
    const gradeCount: Record<string, number> = {}
    evals.forEach(e => { gradeCount[e.grade] = (gradeCount[e.grade] ?? 0) + 1 })
    return { sorted, avg, passed, gradeCount }
  }, [evals])

  return (
    <div style={{ display:'flex', flexDirection:'column', gap:16 }} className="fi">

      {/* Stats Bar */}
      {stats && evals.length > 0 && (
        <div style={{ display:'grid', gridTemplateColumns:'repeat(4,1fr)', gap:12 }}>
          <StatCard icon={Users}     label="SCRIPTS PROCESSED" value={evals.length}                   color="#22d3ee"/>
          <StatCard icon={TrendingUp} label="CLASS AVERAGE"     value={`${stats.avg.toFixed(1)}%`}    color="#fbbf24"/>
          <StatCard icon={Award}      label="PASS RATE (≥40%)"  value={`${Math.round(stats.passed/evals.length*100)}%`} color="#34d399"/>
          <StatCard icon={Trophy}     label="TOPPER SCORE"      value={stats.sorted[0]?.marks_obtained !== undefined ? `${stats.sorted[0].marks_obtained}/${stats.sorted[0].total_marks}` : '--'} color="#a78bfa"/>
        </div>
      )}

      {/* Filters + Views */}
      <div className="glass" style={{ padding:16, display:'flex', flexWrap:'wrap', alignItems:'center', gap:12 }}>
        <select className="inp" style={{ width:240, fontFamily:'Inter,sans-serif' }}
          value={selKey || ''} onChange={e => setSelKey(Number(e.target.value) || undefined)}>
          <option value="">All Sessions</option>
          {keys.map(k => <option key={k.id} value={k.id}>[{k.id}] {k.session_name}</option>)}
        </select>
        <div style={{ position:'relative', flex:1, minWidth:200 }}>
          <Search size={15} color="#475569" style={{ position:'absolute', left:14, top:'50%', transform:'translateY(-50%)', pointerEvents:'none' }}/>
          <input className="inp" style={{ paddingLeft:42 }} placeholder="Search students, USNs..."
            value={search} onChange={e => setSearch(e.target.value)}/>
        </div>
        {/* View toggle */}
        <div style={{ display:'flex', borderRadius:10, overflow:'hidden', border:'1px solid rgba(255,255,255,.08)' }}>
          {(['rank', 'table'] as const).map(v => (
            <button key={v} onClick={() => setView(v)} style={{
              padding:'8px 16px', fontSize:12, fontWeight:600, cursor:'pointer', border:'none',
              background: view === v ? 'rgba(34,211,238,.15)' : 'transparent',
              color: view === v ? '#22d3ee' : '#475569',
            }}>{v === 'rank' ? '🏆 Rank' : '📋 Table'}</button>
          ))}
        </div>
        <a href={exportCsvUrl(selKey)} download className="btn-s" style={{ textDecoration:'none' }}>
          <Download size={15}/>Export CSV
        </a>
      </div>

      {/* Rank View */}
      {view === 'rank' && (
        <div className="glass" style={{ padding:0, overflow:'hidden' }}>
          <div style={{ padding:'14px 20px', borderBottom:'1px solid rgba(255,255,255,.06)',
            display:'flex', alignItems:'center', gap:10 }}>
            <Trophy size={14} color="#fbbf24"/>
            <span style={{ fontSize:11, fontWeight:700, letterSpacing:'.12em', color:'#334155' }}>CLASS LEADERBOARD</span>
            <span style={{ marginLeft:'auto', fontSize:9, fontFamily:'JetBrains Mono,monospace', color:'#334155' }}>{evals.length} SCRIPTS</span>
          </div>
          {loading ? (
            <div style={{ padding:40, textAlign:'center', color:'#334155' }}>Loading…</div>
          ) : evals.length === 0 ? (
            <div style={{ padding:40, textAlign:'center', color:'#334155' }}>No records. Upload and evaluate PDF answer sheets first.</div>
          ) : (
            <div style={{ overflowX:'auto' }}>
              <table className="tbl">
                <thead><tr>
                  <th style={{ width:52 }}>RANK</th>
                  <th>STUDENT / USN</th>
                  <th>Q.P. / SUBJECT</th>
                  <th>SCORE</th>
                  <th style={{ minWidth:180 }}>PERFORMANCE</th>
                  <th>GRADE</th>
                  <th></th>
                </tr></thead>
                <tbody>
                  {(stats?.sorted ?? evals).map((ev, idx) => {
                    const rank = idx + 1
                    const rowBg = rank === 1 ? 'rgba(167,139,250,.04)' : rank === 2 ? 'rgba(148,163,184,.03)' : rank === 3 ? 'rgba(251,146,60,.03)' : 'transparent'
                    return (
                      <tr key={ev.id} onClick={() => openModal(ev.id)}
                        style={{ background:rowBg, cursor:'pointer' }}>
                        <td style={{ textAlign:'center' }}><RankMedal rank={rank}/></td>
                        <td>
                          <div style={{ fontWeight:600, color:'#e2e8f0', fontFamily:'JetBrains Mono,monospace' }}>
                            {ev.usn || '--'}
                          </div>
                          {ev.name && <div style={{ fontSize:11, color:'#94a3b8' }}>{ev.name}</div>}
                        </td>
                        <td>
                          <div style={{ fontWeight:600, color:'#e2e8f0', maxWidth:160, overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{ev.subject_name || '--'}</div>
                          <div style={{ fontSize:11, color:'#475569', fontFamily:'JetBrains Mono,monospace' }}>
                            {ev.question_paper_number ? `QP: ${ev.question_paper_number}` : '--'}
                          </div>
                        </td>
                        <td>
                          <span style={{ fontFamily:'JetBrains Mono,monospace', fontWeight:700, color:'#f1f5f9', fontSize:14 }}>
                            {Number(ev.marks_obtained).toFixed(2).replace(/\.00$/, '')} <span style={{ color:'#334155', fontWeight:400 }}>/ {ev.total_marks}</span>
                          </span>
                        </td>
                        <td style={{ minWidth:200 }}>
                          <ScoreBar pct={ev.percentage ?? 0}/>
                        </td>
                        <td><GradeTag grade={ev.grade}/></td>
                        <td>
                          <button style={{ background:'none', border:'none', cursor:'pointer', color:'#475569', padding:'4px 8px' }}
                            onClick={e => { e.stopPropagation(); openModal(ev.id) }}>
                            <Eye size={15}/>
                          </button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Table View (original layout) */}
      {view === 'table' && (
        <div className="glass" style={{ padding:0, overflow:'hidden' }}>
          <div style={{ padding:'14px 20px', borderBottom:'1px solid rgba(255,255,255,.06)', display:'flex', alignItems:'center', gap:10 }}>
            <span style={{ fontSize:11, fontWeight:700, letterSpacing:'.12em', color:'#334155' }}>EVALUATION LEDGER</span>
            <span className="bc bc-c" style={{ marginLeft:'auto', fontSize:9 }}>{evals.length} SCRIPTS</span>
          </div>
          <div style={{ overflowX:'auto' }}>
            <table className="tbl">
              <thead><tr>
                <th>STUDENT / USN</th><th>Q.P. / SUBJECT</th>
                <th>SCORE</th><th>PERCENTAGE</th><th>GRADE</th><th>DATE</th><th></th>
              </tr></thead>
              <tbody>
                {loading ? <tr><td colSpan={7} style={{ textAlign:'center', padding:40, color:'#334155' }}>Loading…</td></tr>
                : evals.length === 0 ? <tr><td colSpan={7} style={{ textAlign:'center', padding:40, color:'#334155' }}>No records found</td></tr>
                : evals.map(ev => (
                  <tr key={ev.id} onClick={() => openModal(ev.id)} style={{ cursor:'pointer' }}>
                    <td>
                      <div style={{ fontWeight:600, color:'#e2e8f0', fontFamily:'JetBrains Mono,monospace' }}>{ev.usn || '--'}</div>
                      {ev.name && <div style={{ fontSize:11, color:'#94a3b8' }}>{ev.name}</div>}
                    </td>
                    <td>
                       <div style={{ color:'#64748b', maxWidth:140, overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{ev.subject_name || '--'}</div>
                       <div style={{ fontSize:11, color:'#475569', fontFamily:'JetBrains Mono,monospace' }}>{ev.question_paper_number ? `QP: ${ev.question_paper_number}` : '--'}</div>
                    </td>
                    <td><span style={{ fontFamily:'JetBrains Mono,monospace', fontWeight:700, color:'#f1f5f9' }}>{Number(ev.marks_obtained).toFixed(2).replace(/\.00$/, '')}/{ev.total_marks}</span></td>
                    <td><ScoreBar pct={ev.percentage ?? 0}/></td>
                    <td><GradeTag grade={ev.grade}/></td>
                    <td style={{ fontSize:11, color:'#334155', fontFamily:'JetBrains Mono,monospace' }}>{ev.evaluated_at?.slice(0, 10)}</td>
                    <td><button style={{ background:'none', border:'none', cursor:'pointer', color:'#475569', padding:'4px 8px' }}
                      onClick={e => { e.stopPropagation(); openModal(ev.id) }}><Eye size={15}/></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {modal && <Modal ev={modal} onClose={() => setModal(null)}/>}
    </div>
  )
}