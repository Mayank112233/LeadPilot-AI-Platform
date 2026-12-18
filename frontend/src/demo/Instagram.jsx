import React, {useEffect, useRef, useState} from 'react'
import {ArrowLeft, ArrowUpRight, CalendarDays, MessageCircle, Send, Sparkles} from 'lucide-react'
import {api, useData} from '../api'
import './demo.css'

const dateTime = value => new Date(value.includes('T') ? value : value.replace(' ', 'T')+'Z')
  .toLocaleString('en-IN',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})

export function useDemoConversation(source) {
  const key = 'leadpilot-demo-' + source
  const [savedId, setSavedId] = useState(() => sessionStorage.getItem(key))
  const [lead, setLead] = useState(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const request = useRef(null)

  useEffect(() => {
    if (!savedId) return
    let active = true
    api('/leads/' + savedId).then(
      item => { if (active) setLead(item) },
      err => { if (active) setError(err.message) },
    )
    return () => { active = false }
  }, [savedId])

  async function submit(path, body, eventField) {
    setPending(true)
    setError('')
    setNotice('')
    const signature = JSON.stringify([path, body])
    if (request.current?.signature !== signature) {
      request.current = {signature, id:crypto.randomUUID()}
    }
    try {
      const result = await api(path, eventField ? {...body, [eventField]:request.current.id} : body)
      const updated = result.lead ?? result
      sessionStorage.setItem(key, updated.id)
      setSavedId(String(updated.id))
      setLead(updated)
      if (result.error) setNotice('Your enquiry was saved and sent to the team for review.')
      request.current = null
      return true
    } catch (err) {
      setError(err.message)
      return false
    } finally {
      setPending(false)
    }
  }

  function reset() {
    sessionStorage.removeItem(key)
    setSavedId(null)
    setLead(null)
    setError('')
    setNotice('')
    request.current = null
  }

  return {lead, pending, error, notice, submit, reset, restoring:!!savedId && !lead && !error}
}

export function DemoFeedback({conversation}) {
  return <>
    {conversation.restoring && <p role="status">Loading conversation…</p>}
    {conversation.error && <p role="alert" className="demo-error">{conversation.error}</p>}
    {conversation.notice && <p role="status" className="demo-status">{conversation.notice}</p>}
  </>
}

export function CustomerConversation({conversation, empty}) {
  const {lead, pending, submit} = conversation
  const [reply, setReply] = useState('')
  const end = useRef(null)
  const messages = (lead?.messages ?? []).filter(m => m.delivery === 'Received' || m.delivery === 'Simulated')
  const lastMessageId = messages.at(-1)?.id

  useEffect(() => {
    if (lastMessageId) end.current?.scrollIntoView({block:'nearest'})
  }, [lastMessageId])

  async function sendReply(event) {
    event.preventDefault()
    if (await submit('/leads/' + lead.id + '/reply', {message:reply.trim()}, 'event_id')) setReply('')
  }

  return <>
    <div className="demo-messages" role="log" aria-label="Conversation">
      {!messages.length && <p className="demo-empty">{empty}</p>}
      {messages.map(m => <article key={m.id} className={'demo-bubble ' + (m.type === 'customer' ? 'from-customer' : '')}>
        <div>{m.content}</div><small>{m.type === 'customer' ? 'You' : 'NexaTech'} · {dateTime(m.created_at)}</small>
      </article>)}
      <div ref={end}/>
    </div>
    {lead && ['Human Review', 'Parked', 'Closed', 'Opted Out'].includes(lead.status) &&
      <p className="demo-status" role="status">{lead.status}</p>}
    {lead && !['Closed', 'Opted Out'].includes(lead.status) &&
      <form className="demo-composer" onSubmit={sendReply}>
        <label className="sr-only" htmlFor="demo-reply">Your reply</label>
        <textarea id="demo-reply" value={reply} onChange={e => setReply(e.target.value)}
          placeholder="Write a reply…" required maxLength={4000} rows={2}/>
        <button className="demo-primary" disabled={pending || !reply.trim()}><Send size={16}/> {pending ? 'Sending…' : 'Send reply'}</button>
      </form>}
    {lead?.status === 'Booking Pending' && lead.assessment.action === 'offer_slots' &&
      <AppointmentPicker conversation={conversation}/>}
    {lead?.appointments?.map(a => <p key={a.id} className="demo-status"><CalendarDays size={16}/>
      {a.status} · {dateTime(a.slot)} IST · {a.platform}
    </p>)}
  </>
}

function AppointmentPicker({conversation}) {
  const availability = useData('/appointments/slots')
  const [slot, setSlot] = useState('')
  const [platform, setPlatform] = useState('Google Meet')
  const slots = availability.data?.slots ?? []

  async function book(event) {
    event.preventDefault()
    if (!await conversation.submit('/appointments/confirm', {
      lead_id:conversation.lead.id, slot, platform, confirmed:true,
    })) {
      setSlot('')
      availability.refresh()
    }
  }

  return <form className="demo-booking" onSubmit={book}>
    <h3><CalendarDays size={17}/> Consultation slots (IST)</h3>
    {availability.loading && <p role="status">Loading available slots…</p>}
    {availability.error && <p role="alert">{availability.error} <button type="button" className="demo-link" onClick={availability.refresh}>Try again</button></p>}
    {availability.data && !slots.length && <p>No slots available. <button type="button" className="demo-link" onClick={availability.refresh}>Refresh slots</button></p>}
    {slots.length > 0 && <>
      <label>Time<select required value={slot} onChange={e => setSlot(e.target.value)}>
        <option value="">Select an available time</option>
        {slots.map(value => <option key={value} value={value}>{dateTime(value)}</option>)}
      </select></label>
      <label>Platform<select value={platform} onChange={e => setPlatform(e.target.value)}>
        <option>Google Meet</option><option>Microsoft Teams</option>
      </select></label>
      <button className="demo-primary" disabled={!slot || conversation.pending}>Confirm simulated booking</button>
    </>}
  </form>
}

export default function Instagram() {
  const conversation = useDemoConversation('instagram')
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')

  async function send(event) {
    event.preventDefault()
    if (await conversation.submit('/webhook/instagram', {
      username:username.trim(), email:email.trim() || null, message:message.trim(),
    }, 'event_id')) setMessage('')
  }

  return <main className="demo demo-instagram">
    <div className="dm-frame">
      <nav className="dm-nav" aria-label="Demo navigation">
        <a href="/dashboard"><ArrowLeft size={16}/> LeadPilot dashboard</a>
        <a href="/website">Website demo <ArrowUpRight size={15}/></a>
      </nav>
      <header className="dm-header">
        <div className="dm-avatar"><Sparkles size={26}/></div>
        <div><h1>NexaTech Solutions</h1><p><MessageCircle size={14}/> Simulated Instagram messages</p></div>
        {conversation.lead && <button className="demo-link dm-reset" onClick={conversation.reset} disabled={conversation.pending}>New conversation</button>}
      </header>
      <section className="dm-body" aria-label="Instagram chat">
        <CustomerConversation key={conversation.lead?.id ?? 'new'} conversation={conversation}
          empty="Start a conversation about your project."/>
        {!conversation.lead && !conversation.restoring &&
          <form className="demo-form" onSubmit={send}>
            <div className="demo-form-grid">
              <label>Instagram username<input required maxLength={30} pattern="[A-Za-z0-9._]+" value={username}
                placeholder="your_username" onChange={e => setUsername(e.target.value)}/></label>
              <label>Email (optional)<input type="email" maxLength={128} value={email}
                placeholder="you@example.com" onChange={e => setEmail(e.target.value)}/></label>
            </div>
            <small className="demo-field-hint">Use the same email on the website to link both enquiries in the CRM.</small>
            <label>Message<textarea required maxLength={4000} rows={3} value={message}
              placeholder="Tell us what you need…" onChange={e => setMessage(e.target.value)}/></label>
            <button className="demo-primary" disabled={conversation.pending || !message.trim()}><Send size={16}/>
              {conversation.pending ? 'Sending…' : 'Send message'}
            </button>
          </form>}
        <DemoFeedback conversation={conversation}/>
      </section>
    </div>
  </main>
}
