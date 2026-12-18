import React from 'react'
import {BarChart,Bar,PieChart,Pie,Cell,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts'
import {useData} from './api'
import {LeadTable,Metric,State,Timeline} from './ui'

export default function Overview(){
  const state=useData('/dashboard/stats'),s=state.data
  if(!s)return <State {...state}/>
  const points=source=>Object.entries(source).map(([name,value])=>({name,value}))
  return <div className="stack"><div className="metrics">{Object.entries({Total:s.total,...s.distribution,'Booked meetings':s.booked,'Pending reviews':s.reviews}).map(([label,value])=><Metric key={label} label={label} value={value}/>)}</div>
    <div className="grid2"><section className="panel"><h2>Lead distribution</h2>{points(s.distribution).some(x=>x.value)?<ResponsiveContainer width="100%" height={235}><PieChart><Pie data={points(s.distribution)} dataKey="value" innerRadius={56} outerRadius={85} label>{['#df5566','#e7a226','#558cf4'].map(c=><Cell key={c} fill={c}/>)}</Pie><Tooltip/></PieChart></ResponsiveContainer>:<State empty="No scored leads yet."/>}</section>
    <section className="panel"><h2>Lead sources</h2><ResponsiveContainer width="100%" height={235}><BarChart data={points(s.sources)}><XAxis dataKey="name"/><YAxis allowDecimals={false}/><Tooltip/><Bar dataKey="value" fill="#5b55e7" radius={[6,6,0,0]}/></BarChart></ResponsiveContainer></section></div>
    <section className="panel"><h2>Recent leads</h2><LeadTable items={s.recent}/></section><section className="panel"><h2>Recent activity</h2><Timeline items={s.activities}/></section></div>
}
