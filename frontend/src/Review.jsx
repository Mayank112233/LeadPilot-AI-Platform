import React,{useState} from 'react'
import {api,useData} from './api'
import {Badge,State,name,percent} from './ui'
export default function Review(){
  const leads=useData('/leads?status=Human+Review'),operations=useData('/errors')
  const [owner,setOwner]=useState('Sales team'),[feedback,setFeedback]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('')
  async function act(path,body){
    setBusy(true);setError('')
    try{const result=await api(path,body);if(result.error)setError(result.error);leads.refresh();operations.refresh()}
    catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <div className="stack"><State error={error}/><section className="panel stack"><h2>Pending interventions</h2><div className="row"><label>Reviewer <input value={owner} onChange={e=>setOwner(e.target.value)}/></label><label>Feedback <input maxLength="500" value={feedback} onChange={e=>setFeedback(e.target.value)}/></label></div>
    <State {...leads} empty={leads.data?.length===0?'No pending reviews.':null}/>
    {leads.data?.map(l=><article className="panel" key={l.id}><div className="row spread"><strong>#{l.id} · {name(l)}</strong><Badge value={l.status}/></div><p>{l.assessment.reason}</p><p className="muted">{l.qualification.service || l.source} · {percent(l.assessment.confidence)} confidence · {l.owner || 'Unassigned'}</p><div className="row mt-2">{['accept','resolve','close'].map(action=><button className="btn capitalize" key={action} disabled={busy||!owner.trim()} onClick={()=>act('/leads/'+l.id+'/review',{action,owner,feedback})}>{action}</button>)}</div></article>)}</section>
    <section className="panel stack"><h2>Failed operations</h2><State {...operations} empty={operations.data?.length===0?'No failed operations.':null}/>{operations.data?.map(o=><article className="panel" key={o.id}><strong>#{o.id} · {o.operation} · Lead #{o.lead_id}</strong><p>{o.description}</p><div className="row"><Badge value={o.status}/>{o.status==='Pending'&&leads.data?.some(l=>l.id===o.lead_id)&&<button className="btn" disabled={busy} onClick={()=>act('/errors/'+o.id+'/retry',{})}>Retry</button>}</div></article>)}</section></div>
}
