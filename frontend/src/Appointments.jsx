import React from 'react'
import {useData} from './api'
import {State,time} from './ui'
export default function Appointments(){
  const s=useData('/appointments/slots')
  if(!s.data)return <State {...s}/>
  return <div className="grid2"><section className="panel"><h2>Upcoming consultations</h2>{s.data.appointments.length?<div className="scroll"><table><thead><tr><th>Customer</th><th>Date and time (IST)</th><th>Platform</th><th>Status</th></tr></thead><tbody>{s.data.appointments.map(a=><tr key={a.id}><td>{a.name||a.username||a.email||'Lead #'+a.lead_id}</td><td>{time(a.slot)}</td><td>{a.platform}</td><td>{a.status}</td></tr>)}</tbody></table></div>:<State empty="No upcoming consultations."/>}</section>
    <section className="panel"><h2>Available slots (IST)</h2><ul className="row">{s.data.slots.map(x=><li className="badge" key={x}>{time(x)}</li>)}</ul>{!s.data.slots.length&&<State empty="No available slots."/>}</section></div>
}
