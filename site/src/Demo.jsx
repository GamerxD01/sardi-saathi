import { useCallback, useContext, useEffect, useRef, useState } from 'react'
import { API, CALLS, Lang, useT, when } from './lib.jsx'
import { DISTRICTS } from './Register.jsx'
import { click, hangupTone, keyTone, startRing, stopRing } from './sound.js'

// What each key leads to, exactly as on a real call. 'again' replays, 'next' reads the next shelter, anything else is a short reply.
const DOES = { dadi: { 1: 'fine', 2: 'again', 9: 'stopped' }, bed: { 1: 'again', 2: 'next', 9: 'stopped' }, helper: { 1: 'thanks_round', 9: 'stopped' }, grap: { 1: 'again', 2: 'remind', 9: 'stopped' } }
const AFTER = {
  fine: ["असली कॉल में परिवार के पन्ने पर अब 'ठीक हूँ' दिखता। दो बार फ़ोन न उठता, तो परिवार को फ़ोन जाता।", 'On a real call, the family\'s page would now show "I\'m fine". After two missed calls, the family would be phoned.'],
  thanks_round: ['असली कॉल में नक़्शे पर यह इलाक़ा अब एक मददगार के साथ दिखता, और सुबह गिनती पूछी जाती।', 'On a real call, the map would now show a helper in this area, and we would ask for the count in the morning.'],
  remind: ['असली कॉल में सुबह 7 बजे याद दिलाने वाला फ़ोन लग जाता।', 'On a real call, a reminder would now be set for 7 am.'],
  stopped: ['असली कॉल में इस नंबर पर फिर कभी फ़ोन नहीं जाता। यहाँ कुछ बदला नहीं है।', 'On a real call, this number would never be phoned again. Nothing was changed here.'],
  no_more: ['पास के सभी रैन बसेरे बता दिए गए।', 'Every nearby shelter has been read out.'],
  bye: ['यह बटन इस कॉल में कुछ नहीं करता, इसलिए कॉल ख़त्म हुई।', 'That key does nothing on this call, so it ended.'],
  silent: ['कोई बटन नहीं दबा, इसलिए कॉल अपने आप कट गई।', 'No key was pressed, so the call ended by itself.'],
  declined: ['कॉल काट दी गई।', 'You declined the call.'],
}
const KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#']
const sentences = (text) => text.match(/[^।.!?]+(?:\.\d[^।.!?]*)*[।.!?]*\s*/g) || [text]
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

export default function Demo({ start, onClose }) {
  const t = useT(), lang = useContext(Lang)
  const box = useRef(null), player = useRef(null), waits = useRef([])
  const [kind, setKind] = useState(start), [place, setPlace] = useState('north-east')
  const [call, setCall] = useState(null), [failed, setFailed] = useState(false)
  const [phase, setPhase] = useState('ringing') // ringing, talking, ended
  const [line, setLine] = useState(null), [at, setAt] = useState(0), [spoken, setSpoken] = useState(0)
  const [pressed, setPressed] = useState(null), [why, setWhy] = useState(null), [index, setIndex] = useState(0)

  const later = (fn, ms) => waits.current.push(setTimeout(fn, ms))
  const quiet = useCallback(() => { waits.current.forEach(clearTimeout); waits.current = []; stopRing(); player.current?.pause() }, [])
  const ring = useCallback(() => { quiet(); setPhase('ringing'); setLine(null); setWhy(null); setIndex(0); setAt(0); setSpoken(0); startRing() }, [quiet])

  useEffect(() => { const d = box.current; d.showModal(); return () => { quiet(); d.close() } }, [quiet])
  useEffect(() => {
    let live = true
    setCall(null); setFailed(false); ring()
    fetch(`${API}/api/calls/demo-${kind}-${kind === 'grap' ? 'delhi' : place}`).then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((d) => { if (live) setCall(d) }, () => { if (live) { setFailed(true); quiet() } })
    return () => { live = false }
  }, [kind, place, ring, quiet])
  useEffect(() => { // links last 15 minutes, so a call left open is fetched again
    const timer = setInterval(() => fetch(`${API}/api/calls/demo-${kind}-${kind === 'grap' ? 'delhi' : place}`).then((r) => r.ok && r.json()).then((d) => d && setCall(d), () => {}), 600000)
    return () => clearInterval(timer)
  }, [kind, place])

  const end = (reason) => { quiet(); hangupTone(); setPhase('ended'); setWhy(reason) }
  const play = (next, then) => {
    const p = player.current
    waits.current.forEach(clearTimeout); waits.current = []
    setLine(next); setAt(0)
    p.src = next.audio
    p.onended = then
    p.onerror = () => { quiet(); setFailed(true) }
    p.play().catch(() => {})
  }
  const waitForKey = () => later(() => end('silent'), 8000) // a real call also waits 8 seconds
  const answer = () => { if (!call) return; stopRing(); click(); setPhase('talking'); setIndex(0); play(call.lines[0], waitForKey) }
  const decline = () => end(phase === 'ringing' ? 'declined' : null)
  const press = (key) => {
    keyTone(key); navigator.vibrate?.(30); setPressed(key); setTimeout(() => setPressed(null), 220)
    if (phase !== 'talking' || line?.final) return
    player.current.pause()
    let what = DOES[kind][key] || 'bye'
    if (what === 'next' && index + 1 >= call.lines.length) what = 'no_more'
    later(() => {
      if (what === 'again') play(call.lines[index], waitForKey)
      else if (what === 'next') { setIndex(index + 1); play(call.lines[index + 1], waitForKey) } else play({ ...call.replies[what], final: true }, () => end(what))
    }, 260)
  }

  const typed = useRef(null)
  useEffect(() => { typed.current = press })
  useEffect(() => { // number keys on a keyboard work too, wherever the focus is
    const onKey = (e) => {
      if (e.target.closest?.('select') || e.ctrlKey || e.metaKey || e.altKey || e.repeat || !KEYS.includes(e.key)) return
      e.preventDefault()
      typed.current(e.key)
    }
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  }, [])
  useEffect(() => { // seconds on the call
    if (phase !== 'talking') return
    const timer = setInterval(() => setSpoken((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [phase])

  const c = CALLS[kind], pick = (pair) => pair[lang === 'hi' ? 0 : 1]
  const menuFrom = line?.menuHi ? line.hi.length / (line.hi.length + line.menuHi.length) : 1
  const choosing = phase === 'talking' && line?.menuHi && at >= menuFrom
  const now = (text, share) => { // the sentence being spoken, by its share of the text
    const parts = sentences(text), total = text.length
    let upto = 0
    return parts.find((s) => (upto += s.length) / total > share) || parts.at(-1)
  }
  const share = Math.min(0.999, at / menuFrom)
  const hiText = line && (choosing ? line.menuHi : now(line.hi, share)), enText = line && (choosing ? line.menuEn : now(line.en, share))
  const coach = phase === 'ringing' ? (call ? t('हरा बटन दबाकर फ़ोन उठाइए', 'Press the green key to answer') : t('आज की रिकॉर्डिंग आ रही है', "Getting today's recording"))
    : phase === 'ended' ? t('कॉल ख़त्म', 'Call ended')
      : line?.final ? t('जवाब सुनिए', 'Listen to the reply')
        : choosing ? t('अब एक चमकता बटन दबाइए', 'Now press a glowing key') : t('सुनिए। बटन कभी भी दबा सकते हैं', 'Listen. You can press a key any time')

  return (
    <dialog ref={box} className="demo" aria-labelledby="demoTitle" onCancel={(e) => { e.preventDefault(); onClose() }} onClick={(e) => e.target === box.current && onClose()}>
      <div className="demoIn">
        <button className="shut" onClick={onClose} aria-label={t('बंद करें', 'Close')}>×</button>
        <div className="demoSide">
          <h2 id="demoTitle">{t('यह कॉल ख़ुद सुनिए', 'Take the call yourself')}</h2>
          <p>{t('यही आवाज़ और यही ताज़ा जानकारी फ़ोन पर जाती है। आपका नंबर नहीं चाहिए।', 'The same voice and the same live data that go out by phone. No number needed.')}</p>
          <div className="demoTabs" role="group" aria-label={t('कॉल चुनें', 'Choose a call')}>
            {Object.entries(CALLS).map(([id, x]) => <button key={id} aria-pressed={id === kind} onClick={() => setKind(id)}><span className="clock">{x.time}</span> {x[lang]}</button>)}
          </div>
          {kind !== 'grap' ? <label className="demoPlace">{t('दिल्ली का कौन सा हिस्सा?', 'Which part of Delhi?')}
            <select value={place} onChange={(e) => setPlace(e.target.value)}>{DISTRICTS.map(([id, hi, en]) => <option key={id} value={id}>{t(hi, en)}</option>)}</select></label>
            : <p className="hint">{t('उदाहरण: BS-IV डीज़ल गाड़ी और चौथी कक्षा का बच्चा।', 'Example family: a BS-IV diesel car and a child in class 4.')}</p>}
          {['bed', 'helper'].includes(kind) && <p className="hint">{t('असल में यह फ़ोन सिर्फ़ बहुत ठंडी या कोहरे वाली रातों में जाता है।', 'For real, this call goes out only on very cold or foggy nights.')}</p>}
          {call && <p className="hint">{t('रिकॉर्डिंग', 'Recorded')}: {when(call.madeAt, lang)}. {t('लिखा', 'Written by')}: {call.writer ? call.writer.replace(/^.*\//, '') : t('तय हिंदी स्क्रिप्ट', 'the fixed Hindi script')}. {t('हर संख्या जाँची गई। आवाज़: Amazon Polly.', 'Every number checked. Voice: Amazon Polly.')}</p>}
        </div>
        <div className="demoPhone">
          <p className={`coach ${phase}`} role="status">{failed ? t('आज की रिकॉर्डिंग अभी नहीं मिली। थोड़ी देर बाद देखिए।', "Today's recording isn't available right now. Please try again shortly.") : coach}</p>
          <div className={`phone ${phase === 'ringing' && !failed ? 'buzz' : ''}`}>
            <div className="screen">
              <p className="caller">{t('सर्दी साथी', 'Sardi Saathi')} <span>{phase === 'talking' ? clock(spoken) : c.time}</span></p>
              {phase === 'ringing' && <><p className="to">{t('फ़ोन आ रहा है', 'Incoming call')}</p><p>{pick(c.who)}</p></>}
              {phase === 'talking' && line && <><p className="sayHi" lang="hi">{hiText}</p><p className="sayEn" lang="en">{enText}</p></>}
              {phase === 'ended' && <><p className="to">{t('कॉल ख़त्म', 'Call ended')}</p>{why && <p>{pick(AFTER[why])}</p>}</>}
            </div>
            <div className="hook">
              {phase === 'ended' ? <button className="green" onClick={ring} disabled={failed}>{t('फिर से', 'Ring again')}</button>
                : <button className={`green ${phase === 'ringing' && call ? 'glow' : ''}`} onClick={answer} disabled={phase !== 'ringing' || !call || failed}>{t('उठाएँ', 'Answer')}</button>}
              <button className="red" onClick={decline} disabled={phase === 'ended' || failed}>{phase === 'ringing' ? t('काटें', 'Decline') : t('रखें', 'Hang up')}</button>
            </div>
            <div className="keys">
              {KEYS.map((k) => <button key={k} onClick={() => press(k)} aria-label={c.keys[k] ? `${k}: ${pick(c.keys[k])}` : k}
                className={`key ${c.keys[k] ? 'on' : ''} ${choosing && c.keys[k] ? 'glow' : ''} ${pressed === k ? 'down' : ''}`}><b>{k}</b>{c.keys[k] && <span>{pick(c.keys[k])}</span>}</button>)}
            </div>
          </div>
        </div>
      </div>
      <audio ref={player} preload="none" onTimeUpdate={(e) => setAt(e.target.duration ? e.target.currentTime / e.target.duration : 0)} />
    </dialog>
  )
}

/** A call notice that slides in once per visit. It makes no sound until someone taps it. */
export function Incoming({ onTake }) {
  const t = useT(), [show, setShow] = useState(false)
  const seen = () => { try { return sessionStorage.getItem('rang') } catch { return null } }
  const gone = () => { setShow(false); try { sessionStorage.setItem('rang', '1') } catch { /* private mode */ } }
  useEffect(() => {
    if (seen()) return
    let live = true
    const timer = setTimeout(() => fetch(`${API}/api/calls/demo-dadi-north-east`).then((r) => live && r.ok && setShow(true), () => {}), 2500)
    return () => { live = false; clearTimeout(timer) }
  }, [])
  if (!show) return null
  return (
    <div className="incoming" role="status">
      <span className="bell" aria-hidden="true"><svg viewBox="0 0 24 24" width="24" height="24"><path fill="currentColor" d="M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z" /></svg></span>
      <p><b>{t('सर्दी साथी का फ़ोन आ रहा है', 'Sardi Saathi is calling')}</b>{t('सुनिए, आज दादी को क्या बताया गया', 'Hear what a grandparent was told today')}</p>
      <button className="green" onClick={() => { gone(); onTake() }}>{t('फ़ोन देखें', 'Take it')}</button>
      <button className="later" onClick={gone}>{t('अभी नहीं', 'Not now')}</button>
    </div>
  )
}
