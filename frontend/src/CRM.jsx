import React,{useState} from 'react'
import {useData} from './api'
import {Conversation,LeadTable,Qualification,State,Timeline,time} from './ui'

function Detail({id,close}){
  const s=useData('/leads/'+id),l=s.data
  return <aside className="panel drawer stack" role="dialog" aria-label="Lead details"><div className="row spread"><h2>Lead details</h2><button className="btn" onClick={close}>Close</button></div>
    {l?<><Qualification lead={l}/><p>Owner · {l.owner || 'Unassigned'}</p><h3>Conversation and follow-up</h3><Conversation items={l.messages}/>
      <h3>Appointments</h3>{l.appointments.length?l.appointments.map(a=><p key={a.id}>{time(a.slot)} · {a.platform} · {a.status}</p>):<State empty="No appointment."/>}
      <h3>Activity history</h3><Timeline items={l.activities}/></>:<State {...s}/>}</aside>
}
export default function CRM(){
  const [fields,setFields]=useState({search:'',source:'',classification:'',status:''}),[id,select]=useState(null)
  const s=useData('/leads?'+new URLSearchParams(fields))
  const filters={source:['instagram','website'],classification:['Hot','Warm','Cold'],status:['New','Qualifying','Awaiting Reply','Scored','Booking Pending','Meeting Booked','Follow-up Sent','Parked','Human Review','Closed','Opted Out']}
  return <section className="panel stack"><div className="row"><input aria-label="Search leads" placeholder="Search leads" value={fields.search} onChange={e=>setFields({...fields,search:e.target.value})}/>{Object.entries(filters).map(([key,values])=><select key={key} value={fields[key]} aria-label={key} onChange={e=>setFields({...fields,[key]:e.target.value})}><option value="">All {key}</option>{values.map(x=><option key={x}>{x}</option>)}</select>)}</div>
    {s.data?<LeadTable items={s.data} onSelect={select}/>:<State {...s}/>}
    {id&&<Detail key={id} id={id} close={()=>select(null)}/>}</section>
}
