import React, {useState} from 'react'
import {ArrowDownRight, ArrowUpRight, Bot, Globe2, Layers3, Send, Smartphone, Workflow} from 'lucide-react'
import {CustomerConversation, DemoFeedback, useDemoConversation} from './Instagram'

const services = [
  ['AI Chatbot Development', Bot, 'Answer customer questions, qualify enquiries and hand off to your team.'],
  ['Website Development', Globe2, 'Launch a responsive business website built around your customers.'],
  ['Mobile Application Development', Smartphone, 'Bring your product to customers wherever they are.'],
  ['AI Automation', Workflow, 'Connect your tools and reduce repetitive work across your team.'],
]

export default function Website() {
  const conversation = useDemoConversation('website')
  const [form, setForm] = useState({full_name:'', email:'', phone:'', service:'', enquiry:''})
  const change = event => setForm({...form, [event.target.name]:event.target.value})

  async function send(event) {
    event.preventDefault()
    const payload = Object.fromEntries(Object.entries(form).map(([field,value]) => [field,value.trim() || null]))
    if (await conversation.submit('/webhook/website', payload, 'submission_id')) setForm({...form,enquiry:''})
  }

  return <main className="demo demo-website">
    <div className="site-wrap">
      <nav className="site-nav" aria-label="Demo navigation">
        <a href="/website" className="site-brand"><Layers3 size={22}/> NexaTech Solutions</a>
        <div><a href="/instagram">Instagram demo <ArrowUpRight size={14}/></a>
        <a href="/dashboard">LeadPilot dashboard <ArrowUpRight size={14}/></a></div>
      </nav>
      <section className="site-hero">
        <div className="site-hero-copy">
          <h1>Build the digital tools your business needs.</h1>
          <p>We design websites, mobile apps, chatbots and automations for growing teams.</p>
          <a className="demo-primary" href="#enquiry">Discuss your project <ArrowDownRight size={17}/></a>
        </div>
        <div className="site-hero-mark" aria-hidden="true"><Layers3 size={104} strokeWidth={1}/></div>
      </section>
      <section className="site-services" aria-label="Services">
        {services.map(([title, Icon, description]) => <article key={title}>
          <Icon size={22}/><h2>{title}</h2><p>{description}</p>
        </article>)}
      </section>
      <section className="site-enquiry" id="enquiry">
        <div className="site-enquiry-heading">
          <h2>Tell us about your project</h2>
          <p>Share your project, budget and timing. You can answer follow-up questions here.</p>
        </div>
        <div className="site-enquiry-panel">
          {conversation.lead ? <>
            <div className="demo-panel-heading"><h3>Your enquiry</h3>
              <button className="demo-link" disabled={conversation.pending} onClick={conversation.reset}>Start a new enquiry</button>
            </div>
            <CustomerConversation key={conversation.lead.id} conversation={conversation}/>
          </> : !conversation.restoring && <form className="demo-form" onSubmit={send}>
            <div className="demo-form-grid">
              <label>Full name<input name="full_name" required autoComplete="name" maxLength={128}
                value={form.full_name} onChange={change}/></label>
              <label>Email<input name="email" type="email" required autoComplete="email" maxLength={128}
                value={form.email} onChange={change}/></label>
              <label>Phone (optional)<input name="phone" type="tel" autoComplete="tel" maxLength={24}
                value={form.phone} onChange={change}/></label>
              <label>Service<select name="service" value={form.service} onChange={change}>
                <option value="">Select a service</option>
                {services.map(([title]) => <option key={title}>{title}</option>)}
              </select></label>
            </div>
            <label>Project enquiry<textarea name="enquiry" required maxLength={4000} rows={4}
              placeholder="What would you like us to build?" value={form.enquiry} onChange={change}/></label>
            <button className="demo-primary" disabled={conversation.pending || !form.enquiry.trim()}>
              <Send size={16}/> {conversation.pending ? 'Sending…' : 'Send enquiry'}
            </button>
          </form>}
          <DemoFeedback conversation={conversation}/>
        </div>
      </section>
      <footer className="site-footer">NexaTech Solutions · Fictional customer demo</footer>
    </div>
  </main>
}
