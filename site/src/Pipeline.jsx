import { useContext, useState } from 'react'
import { Lang, Status, TYPE_NAME, useApi, useT, when } from './lib.jsx'

const LIVE = ['preparing', 'ready', 'dialling', 'queued', 'initiated', 'ringing', 'in-progress']
const STATE = { 'dry-run': ['अभ्यास, फ़ोन नहीं लगा', 'Dry run, nobody was rung'], completed: ['पूरी हुई', 'Completed'], 'no-answer': ['फ़ोन नहीं उठा', 'No answer'], busy: ['व्यस्त', 'Busy'], failed: ['नहीं लगा', 'Failed'], error: ['गड़बड़ी', 'Error'], canceled: ['रद्द', 'Cancelled'] }

function Detail({ step, lang }) {
  const bits = [step.source, step.dataAt && `${lang === 'hi' ? 'जानकारी' : 'data from'} ${when(step.dataAt, lang)}`, step.result, ...(step.problems || []), step.voice, step.s3Key, step.shelter,
    step.digits && `${lang === 'hi' ? 'दबाया' : 'pressed'} ${step.digits}`, step.seconds && `${step.seconds} s`, step.error].filter(Boolean)
  return bits.length ? <p>{bits.join(' · ')}</p> : null
}

function Call({ id }) {
  const t = useT(), lang = useContext(Lang), [fast, setFast] = useState(true)
  const api = useApi(`/api/calls/${id}`, fast ? 2500 : 0), c = api.data
  if (c && fast && !LIVE.includes(c.status)) setTimeout(() => setFast(false), 8000)
  if (!c) return <Status state={api} />
  const start = new Date(c.startedAt)
  return (
    <div className="call">
      <h2>{TYPE_NAME[c.callType]?.[lang]}, {c.to}</h2>
      <p className="note">{STATE[c.status] ? t(...STATE[c.status]) : c.status}</p>
      {c.scriptHi && <blockquote lang="hi">{c.scriptHi}</blockquote>}
      <ol className="trace">{c.trace.map((s, i) => <li key={i} className={s.step === 'guardrail' ? (s.result === 'passed' ? 'ok' : 'held') : s.step.startsWith('tool') ? 'tool' : ''}>
        <time>+{Math.max(0, (new Date(s.at) - start) / 1000).toFixed(0)} s</time><div><b>{s.step}</b><Detail step={s} lang={lang} /></div></li>)}</ol>
    </div>
  )
}

export default function Pipeline() {
  const t = useT(), lang = useContext(Lang), api = useApi('/api/calls', 5000), list = api.data?.calls || [], [open, setOpen] = useState(null)
  const id = open || list[0]?.callId
  return (
    <section className="wrap page">
      <h1>{t('एक कॉल कैसे बनती है', 'How one call is made')}</h1>
      <p className="lead">{t('हर क़दम असली है: जानकारी कहाँ से आई, एजेंट ने क्या पूछा, जाँच में क्या हुआ, और सामने वाले ने कौन सा बटन दबाया।', 'Every step below really happened: where the data came from, what the agent asked for, how the number check ruled, and which key was pressed.')}</p>
      <Status state={api} />
      {api.data && !list.length && <p className="note">{t('पिछले चार दिनों में कोई कॉल नहीं हुई।', 'No calls in the last four days.')}</p>}
      {list.length > 0 && <div className="pipe">
        <ul className="callList">{list.map((c) => <li key={c.callId}><button aria-pressed={c.callId === id} onClick={() => setOpen(c.callId)}><b>{TYPE_NAME[c.callType]?.[lang]}</b><span>{when(c.startedAt, lang)}</span><span>{c.to}</span></button></li>)}</ul>
        <Call key={id} id={id} />
      </div>}
    </section>
  )
}
