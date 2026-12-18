import React from 'react'
export const money = n => n == null ? '—' : new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(n)
export const name = l => l.name || l.username || l.email || 'Lead #' + l.id
export const time = value => value ? new Date(value.includes('T') ? value : value.replace(' ','T')+'Z').toLocaleString('en-IN',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'}) : '—'
export const percent = n => n == null ? '—' : Math.round(n*100)+'%'
export const Badge = ({value}) => <span className={'badge '+(value==='Human Review'?'review':value==='Meeting Booked'?'success':value || '')}>{value || 'Unscored'}</span>
export const State = ({loading,error,empty}) => loading ? <p role="status">Loading…</p> : error ? <p className="error" role="alert">{error}</p> : empty ? <p className="muted">{empty}</p> : null
export const Metric = ({label,value}) => <div className="panel"><div className="muted">{label}</div><div className="metric">{value}</div></div>
export const Timeline = ({items=[]}) => items.length ? <ul className="timeline">{[...items].reverse().map(x=><li key={x.id}><strong>{x.type}</strong> · {x.detail}<div className="muted">{time(x.created_at)}{x.latency_ms!=null?' · '+x.latency_ms+' ms':''}</div></li>)}</ul> : <State empty="No activity yet."/>
export const Conversation = ({items=[]}) => <div className="chat" aria-live="polite">{items.length?items.map(m=><div key={m.id} className={'bubble '+m.type}>{m.content}<small>{m.type==='customer'?'Customer':m.type==='review_note'?'Review note':'LeadPilot'} · {time(m.created_at)}</small></div>):<span className="muted">No messages yet.</span>}</div>
export function LeadTable({items=[],onSelect}) {
  return items.length ? <div className="scroll"><table><thead><tr>{['Customer','Source','Service','Budget','Score','Class','Confidence','Status','Last activity'].map(x=><th key={x}>{x}</th>)}</tr></thead>
  <tbody>{items.map(l=><tr key={l.id}><td>{onSelect?<button className="text-indigo-700 font-semibold" onClick={()=>onSelect(l.id)}>{name(l)}</button>:name(l)}</td><td>{l.source}</td><td>{l.qualification.service || '—'}</td><td>{money(l.qualification.budget_inr)}</td><td>{l.assessment.score ?? '—'}</td><td><Badge value={l.assessment.classification}/></td><td>{percent(l.assessment.confidence)}</td><td><Badge value={l.status}/></td><td>{time(l.updated_at)}</td></tr>)}</tbody></table></div> : <State empty="No matching leads."/>
}
export function Qualification({lead:l}) {
  const q=l.qualification,a=l.assessment
  return <div className="stack"><div className="row"><strong>{name(l)}</strong><Badge value={a.classification}/><Badge value={l.status}/></div>
    <div>{l.email || q.email} {l.phone || q.phone} {q.company} {q.location}</div>
    <div>{q.service || 'Service pending'} · {money(q.budget_inr)} · {q.timeline_days==null?'Timeline pending':q.timeline_days+' days'}</div>
    {q.description && <p>{q.description}</p>}
    <div><div className="row spread"><strong>Score {a.score??'—'}/100</strong><span>Confidence {percent(a.confidence)}</span></div><progress max="100" value={a.score??0} aria-label="Lead score"/></div>
    {a.breakdown && <dl>{Object.entries(a.breakdown).map(([k,v])=><div className="row spread" key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
    <p>{a.reason}</p><div className="muted">Action {a.action?.replaceAll('_',' ') || 'pending'} · Lead #{l.id}</div>
  </div>
}
