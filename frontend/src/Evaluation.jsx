import React, {useState} from 'react'
import {BarChart,Bar,XAxis,YAxis,Tooltip,Legend,ResponsiveContainer} from 'recharts'
import {useData} from './api'
import {Metric,State,percent} from './ui'

export default function Evaluation(){
  const s=useData('/evaluation/results')
  const [provider,setProvider]=useState('gemini')
  if(!s.data)return <State {...s}/>
  const providers=s.data.providers
  const {model,versions}=providers ? (providers[provider] ?? Object.values(providers)[0]) : s.data
  const measures={'Accuracy':'accuracy','Field accuracy':'extraction','Routing':'routing','Duplicates':'duplicates'}
  const chart=Object.entries(measures).map(([name,key])=>({name,V1:versions.v1[key],V2:versions.v2[key]}))
  chart.push({name:'Hot recall',V1:versions.v1.recall.Hot,V2:versions.v2.recall.Hot})
  return <div className="stack"><div className="row spread">
    <div className="muted">{model}</div>
    {providers && <label>Model provider <select value={provider} onChange={event=>setProvider(event.target.value)}>
      {Object.keys(providers).map(key=><option key={key} value={key}>{key==='openai'?'OpenAI':'Gemini'}</option>)}
    </select></label>}
    </div><section className="panel"><h2>Prompt comparison</h2><ResponsiveContainer width="100%" height={280}><BarChart data={chart}><XAxis dataKey="name"/><YAxis domain={[0,1]} tickFormatter={percent}/><Tooltip formatter={percent}/><Legend/><Bar dataKey="V1" fill="#8299ec"/><Bar dataKey="V2" fill="#514bd8"/></BarChart></ResponsiveContainer></section>
    {Object.entries(versions).map(([version,v])=><section className="panel stack" key={version}><h2>{version.toUpperCase()} · {v.count} cases · {v.incomplete_cases} incomplete</h2>
      <div className="metrics">{Object.entries(measures).map(([label,key])=><Metric key={key} label={label} value={percent(v[key])}/>)}<Metric label="Hot recall" value={percent(v.recall.Hot)}/><Metric label="Mean latency" value={v.average_ms+' ms'}/><Metric label="Cost per lead" value={v.cost_per_lead==null?'Unavailable':'$'+v.cost_per_lead.toPrecision(3)}/></div>
      <div className="grid2"><div className="scroll"><table><thead><tr><th>Actual / predicted</th>{v.matrix_labels.map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{v.matrix.map((row,i)=><tr key={i}><th>{v.matrix_labels[i]}</th>{row.map((n,j)=><td key={j} style={{background:n?(i===j?'#dbf8e9':'#fee4e5'):undefined}}>{n}</td>)}</tr>)}</tbody></table></div>
      <div className="scroll"><table><thead><tr><th>Class</th><th>Precision</th><th>Recall</th></tr></thead><tbody>{Object.keys(v.precision).map(x=><tr key={x}><td>{x}</td><td>{percent(v.precision[x])}</td><td>{percent(v.recall[x])}</td></tr>)}</tbody></table></div></div>
      <h3>Misclassified cases</h3>{v.misclassified.length?<div className="scroll"><table><thead><tr><th>Case</th><th>Expected</th><th>Observed</th><th>Failure</th></tr></thead><tbody>{v.misclassified.map(x=><tr key={x.id}><td>{x.id}</td><td>{x.expected}</td><td>{x.actual || 'Unclassified'}</td><td>{x.failures.join(' · ') || '—'}</td></tr>)}</tbody></table></div>:<State empty="No misclassified cases."/>}</section>)}</div>
}
