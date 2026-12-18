import React, {lazy, Suspense, useEffect, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {LayoutDashboard, MessagesSquare, Users, CalendarDays, ShieldCheck, ChartNoAxesCombined, Zap, Menu, Globe2, ExternalLink} from 'lucide-react'
import {api, demoAccessStorageKey} from './api'
import './style.css'

const Overview = lazy(() => import('./Overview'))
const Simulator = lazy(() => import('./Simulator'))
const CRM = lazy(() => import('./CRM'))
const Appointments = lazy(() => import('./Appointments'))
const Review = lazy(() => import('./Review'))
const Evaluation = lazy(() => import('./Evaluation'))
const Website = lazy(() => import('./demo/Website'))
const Instagram = lazy(() => import('./demo/Instagram'))

const pages = [
  ['Overview',LayoutDashboard,Overview,'Monitor your lead pipeline and latest activity.'],
  ['Lead Simulator',MessagesSquare,Simulator,'Capture enquiries and see how the workflow qualifies them.'],
  ['CRM',Users,CRM,'Search and inspect your customer records.'],
  ['Appointments',CalendarDays,Appointments,'Manage simulated consultations and available slots.'],
  ['Human Review',ShieldCheck,Review,'Resolve escalations and recover failed operations.'],
  ['AI Evaluation',ChartNoAxesCombined,Evaluation,'Compare measured workflow performance across prompt versions.'],
]

function App(){
  const [page,setPage]=useState(0), [open,setOpen]=useState(false)
  const [title,,Page,description]=pages[page]
  return <div className="shell"><aside className={open?'sidebar open':'sidebar'}>
    <div className="brand"><span><Zap size={20}/></span><div>LeadPilot AI<small>Sales workspace</small></div></div>
    <nav aria-label="Dashboard">{pages.map(([label,Icon],i)=><button key={label} aria-current={page===i?'page':undefined} onClick={()=>{setPage(i);setOpen(false)}}><Icon size={18}/>{label}</button>)}</nav>
    <nav aria-label="Customer demos" className="channel-links">
      <a href="/website"><Globe2 size={17}/> Website enquiry <ExternalLink size={13}/></a>
      <a href="/instagram"><MessagesSquare size={17}/> Instagram DM <ExternalLink size={13}/></a>
    </nav>
    <div className="workspace"><i/> Sales workspace</div>
  </aside><main><div className="topbar"><button className="mobile" aria-label="Toggle navigation" onClick={()=>setOpen(!open)}><Menu size={20}/></button><span>Workspace / {title}</span></div>
    <section className="content"><header><h1>{title}</h1><p>{description}</p></header><Suspense fallback={<p role="status">Loading…</p>}><Page/></Suspense></section>
  </main></div>
}
const route = window.location.pathname.replace(/\/$/, '')
const Interface = route === '/website' ? Website : route === '/instagram' ? Instagram : App
function DemoAccess({children}) {
  const [state,setState]=useState({loading:true})
  const [key,setKey]=useState('')
  const [pending,setPending]=useState(false)

  async function check() {
    setState({loading:true})
    try {
      const health=await api('/health')
      if (!health.demo_access_required) {
        setState({ready:true})
        return
      }
      if (sessionStorage.getItem(demoAccessStorageKey)) {
        try {
          await api('/dashboard/stats')
          setState({ready:true})
          return
        } catch {
          sessionStorage.removeItem(demoAccessStorageKey)
        }
      }
      setState({locked:true})
    } catch {
      setState({error:'The API is unavailable. A hosted service may take a moment to wake up.'})
    }
  }

  useEffect(()=>{check()},[])

  async function unlock(event) {
    event.preventDefault()
    setPending(true)
    sessionStorage.setItem(demoAccessStorageKey,key.trim())
    try {
      await api('/dashboard/stats')
      setState({ready:true})
      setKey('')
    } catch (error) {
      sessionStorage.removeItem(demoAccessStorageKey)
      setState({locked:true,error:error.message})
    } finally {
      setPending(false)
    }
  }

  if (state.ready) return children
  return <main className="content" style={{maxWidth:520}}>
    <section className="panel stack">
      <h1>LeadPilot AI</h1>
      {state.loading && <p role="status">Connecting to the demo…</p>}
      {state.error && <p role="alert" className="error">{state.error}</p>}
      {state.locked && <form className="stack" onSubmit={unlock}>
        <p>Enter the reviewer access key. Use synthetic contact details in this shared workspace.</p>
        <label className="stack">Demo access key
          <input type="password" autoComplete="off" value={key} onChange={event=>setKey(event.target.value)} required/>
        </label>
        <button className="btn primary" disabled={pending||!key.trim()}>{pending?'Checking…':'Open demo'}</button>
      </form>}
      {!state.loading && !state.locked && <button className="btn" onClick={check}>Try again</button>}
    </section>
  </main>
}

createRoot(document.getElementById('root')).render(
  <DemoAccess><Suspense fallback={<p role="status">Loading…</p>}><Interface/></Suspense></DemoAccess>
)
