import { useContext, useState } from 'react'
import { API, CALLS, Lang, useT } from './lib.jsx'
import Demo from './Demo.jsx'

export const DISTRICTS = [['central', 'मध्य', 'Central'], ['east', 'पूर्वी', 'East'], ['new-delhi', 'नई दिल्ली', 'New Delhi'], ['north', 'उत्तरी', 'North'],
  ['north-east', 'उत्तर पूर्वी', 'North East'], ['north-west', 'उत्तर पश्चिमी', 'North West'], ['shahdara', 'शाहदरा', 'Shahdara'], ['south', 'दक्षिणी', 'South'],
  ['south-east', 'दक्षिण पूर्वी', 'South East'], ['south-west', 'दक्षिण पश्चिमी', 'South West'], ['west', 'पश्चिमी', 'West']]

const HINDI = { name: 'नाम लिखें।', phone: '10 अंक का मोबाइल नंबर लिखें।', familyPhone: 'परिवार का अलग नंबर लिखें।', district: 'ज़िला चुनें।',
  consent: 'सहमति के बिना हम कॉल नहीं कर सकते।', personAgreed: 'पहले उनसे पूछकर हाँ लेना ज़रूरी है।' }

// What the server says about a test call: heading, then one line of explanation.
const RING = {
  calling: [['फ़ोन आ रहा है', 'Calling now'], ['क़रीब 20 सेकंड में घंटी बजेगी। पहले Twilio की अंग्रेज़ी लाइन आएगी, फिर हिंदी कॉल। कॉल एक मिनट के अंदर अपने आप कट जाती है।', 'The phone rings in about 20 seconds. First comes a line in English from Twilio, then the Hindi call. It ends by itself within about a minute.']],
  unverified: [['इस नंबर पर अभी कॉल नहीं जा सकती', "We can't ring this number yet"], ['हम Twilio के मुफ़्त ट्रायल पर हैं। वह सिर्फ़ उन्हीं नंबरों पर कॉल करता है जो पहले से जाँचे गए हैं। यही कॉल आप यहीं सुन सकते हैं।', 'We are on a free Twilio trial, which rings only numbers verified beforehand. You can hear the same call right here.']],
  wait: [['थोड़ा रुकें', 'Please wait a moment'], ['इस नंबर पर अभी कॉल गई है। डेढ़ मिनट बाद फिर कोशिश करें।', 'This number was called just now. Try again in a minute and a half.']],
  limit: [['आज की टेस्ट कॉल पूरी हो गईं', "Today's test calls are used up"], ['कॉल के मिनट सीमित हैं, इसलिए गिनती तय है। यही कॉल आप यहीं सुन सकते हैं।', 'Call minutes are limited, so we cap them. You can hear the same call right here.']],
  off: [['टेस्ट कॉल अभी बंद है', 'Test calls are off right now'], ['यही कॉल आप यहीं सुन सकते हैं।', 'You can hear the same call right here.']],
}

function Field({ id, label, hint, error, children }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {hint && <p className="hint" id={`${id}-hint`}>{hint}</p>}
      {children}
      {error && <p className="error" id={`${id}-error`}>{error}</p>}
    </div>
  )
}

export default function Register() {
  const t = useT(), lang = useContext(Lang)
  const [role, setRole] = useState('dadi'), [other, setOther] = useState(true)
  const [state, setState] = useState({}), e = state.fields || {}, [hearing, setHearing] = useState(false)
  const choose = (r) => { setRole(r); setOther(r === 'dadi' || r === 'bed'); setState({}) }
  const aria = (id, hint) => ({ id, name: id, 'aria-invalid': !!e[id], 'aria-describedby': [hint && `${id}-hint`, e[id] && `${id}-error`].filter(Boolean).join(' ') || undefined })

  async function submit(ev) {
    ev.preventDefault()
    const f = Object.fromEntries(new FormData(ev.currentTarget))
    const ring = ev.nativeEvent.submitter?.value === 'ring'
    setState({ sending: ring ? 'ring' : 'save' })
    try {
      const res = await fetch(`${API}/api/register`, { method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ ...f, role, ring, consent: f.consent === 'on', forSomeoneElse: other, personAgreed: f.personAgreed === 'on' }) })
      const out = await res.json()
      const fields = out.fields && Object.fromEntries(Object.entries(out.fields).map(([k, v]) => [k, t(HINDI[k] || v, v)]))
      setState(res.ok ? { done: out.to, familyKey: out.familyKey, ring: RING[out.ring] && out.ring } : { failed: fields ? t('फ़ॉर्म में कुछ ठीक करना है।', 'Please check the form.') : t('अभी नंबर नहीं जुड़ पाया। थोड़ी देर बाद कोशिश करें।', out.error), fields })
    } catch {
      setState({ failed: t('फ़ॉर्म नहीं भेजा जा सका। इंटरनेट देखकर दोबारा भेजें।', 'The form could not be sent. Check your connection and send it again.') })
    }
  }

  if (state.done) return (
    <section className="wrap page narrow" role="status">
      {hearing && <Demo start={role} onClose={() => setHearing(false)} />}
      {state.ring ? <>
        <h1>{t(...RING[state.ring][0])}</h1>
        <p className="lead">{state.ring === 'calling' && <b>{state.done}. </b>}{t(...RING[state.ring][1])}</p>
        {!['calling', 'wait'].includes(state.ring) && <p><button type="button" className="cta" onClick={() => setHearing(true)}>{t('यहीं कॉल सुनें', 'Hear the call here')}</button></p>}
        <h2>{t('नंबर भी जुड़ गया', 'The number is registered too')}</h2>
      </> : <h1>{t('नंबर जुड़ गया', 'Registered')}</h1>}
      <p className="lead">{t(`${state.done} पर कॉल तब शुरू होगी जब हम नंबर वाले की सहमति पक्की कर लेंगे। किसी भी कॉल में 9 दबाकर कॉल बंद की जा सकती हैं।`,
        `Calls to ${state.done} start once we have confirmed that the person agrees. Pressing 9 in any call stops them.`)}</p>
      {state.familyKey && <div className="note">
        <p><b>{t('परिवार का निजी पन्ना', 'Your private family page')}</b></p>
        <p>{t('रोज़ की कॉल का नतीजा यहाँ दिखेगा। यह लिंक सँभालकर रखें, यह दोबारा नहीं दिखेगा।', "Each day's call result appears here. Save this link: it is shown only once.")}</p>
        <p><a href={`#/family/${state.familyKey}`}>{t('पन्ना खोलें', 'Open the page')}</a></p>
        <p className="hint">{t('अगर यह नंबर पहले से जुड़ा था, तो उस समय मिला लिंक ही काम करेगा।', 'If this number was registered before, only the link from that time works.')}</p>
      </div>}
      <button className="cta" onClick={() => setState({})}>{t('एक और नंबर जोड़ें', 'Register another')}</button>
    </section>
  )
  return (
    <section className="wrap page narrow">
      <h1>{t('फ़ोन किसके लिए है?', 'Who should we call?')}</h1>
      <div className="tabs roles" role="group" aria-label={t('कॉल का प्रकार', 'Type of call')}>
        {Object.entries(CALLS).map(([id, c]) => <button key={id} type="button" aria-pressed={role === id} onClick={() => choose(id)}>{c[lang]}<small>{c.who[lang === 'hi' ? 0 : 1]}</small></button>)}
      </div>
      <form onSubmit={submit} key={role} noValidate>
        {state.failed && <p className="note warn" role="alert">{state.failed}</p>}
        <Field id="name" label={t('नाम', 'Name')} error={e.name}><input {...aria('name')} autoComplete="off" maxLength="60" /></Field>
        <Field id="phone" label={t('उनका मोबाइल नंबर', 'Their mobile number')} hint={t('10 अंक। साइट पर सिर्फ़ आख़िरी 2 अंक दिखते हैं।', '10 digits. Only the last 2 are ever shown.')} error={e.phone}><input {...aria('phone', true)} type="tel" inputMode="numeric" autoComplete="off" /></Field>
        {role === 'dadi' && <Field id="familyPhone" label={t('परिवार का नंबर', 'Family number')} hint={t('दो बार फ़ोन न उठे तो यहाँ कॉल जाएगी।', 'We ring this if two calls go unanswered.')} error={e.familyPhone}><input {...aria('familyPhone', true)} type="tel" inputMode="numeric" autoComplete="off" /></Field>}
        <Field id="district" label={t('ज़िला', 'District')} error={e.district}>
          <select {...aria('district')} defaultValue=""><option value="" disabled>{t('चुनें', 'Choose')}</option>{DISTRICTS.map(([id, hi, en]) => <option key={id} value={id}>{t(hi, en)}</option>)}</select>
        </Field>
        <Field id="area" label={t('इलाक़ा या पास की जगह (चाहें तो)', 'Area or landmark (optional)')} hint={t('इससे पास का रैन बसेरा सही मिलता है।', 'Helps us find the nearest shelter.')}><input {...aria('area', true)} maxLength="80" /></Field>
        {role === 'bed' && <Field id="group" label={t('बिस्तर किसके लिए', 'The bed is for')}><select {...aria('group')} defaultValue="any"><option value="any">{t('बताना नहीं चाहते', 'Prefer not to say')}</option><option value="man">{t('पुरुष', 'A man')}</option><option value="woman">{t('महिला', 'A woman')}</option><option value="family">{t('परिवार', 'A family')}</option></select></Field>}
        {role === 'grap' && <div className="pair">
          <Field id="fuel" label={t('गाड़ी का ईंधन', 'Car fuel')}><select {...aria('fuel')} defaultValue=""><option value="">{t('गाड़ी नहीं है', 'No car')}</option><option value="petrol">{t('पेट्रोल', 'Petrol')}</option><option value="diesel">{t('डीज़ल', 'Diesel')}</option><option value="cng">CNG</option><option value="electric">{t('इलेक्ट्रिक', 'Electric')}</option></select></Field>
          <Field id="bsNorm" label={t('बीएस मानक (RC पर लिखा है)', 'BS norm (on the RC)')}><select {...aria('bsNorm')} defaultValue="6"><option value="3">{t('BS-III या पुराना', 'BS-III or older')}</option><option value="4">BS-IV</option><option value="6">BS-VI</option></select></Field>
          <Field id="childClass" label={t('बच्चे की कक्षा', "Child's class")}><select {...aria('childClass')} defaultValue=""><option value="">{t('नहीं', 'None')}</option>{Array.from({ length: 12 }, (_, i) => <option key={i}>{i + 1}</option>)}</select></Field>
        </div>}
        <label className="check"><input type="checkbox" checked={other} onChange={(x) => setOther(x.target.checked)} /><span>{t('मैं किसी और का नंबर जोड़ रहा/रही हूँ', "I'm registering someone else")}</span></label>
        {other && <><label className="check"><input type="checkbox" name="personAgreed" aria-invalid={!!e.personAgreed} /><span>{t('इन्होंने ये कॉल पाने के लिए हाँ कहा है', 'This person agreed to get these calls')}</span></label>{e.personAgreed && <p className="error">{e.personAgreed}</p>}</>}
        <label className="check"><input type="checkbox" name="consent" aria-invalid={!!e.consent} /><span>{t('मैं सर्दी साथी की ऑटोमैटिक कॉल के लिए सहमत हूँ। इन्हें कभी भी बंद किया जा सकता है।', 'I agree to get automated calls from Sardi Saathi; I can stop them any time.')}</span></label>
        {e.consent && <p className="error">{e.consent}</p>}
        <div className="sends">
          <button className="cta" disabled={state.sending}>{state.sending === 'save' ? t('भेज रहे हैं', 'Sending') : t('नंबर जोड़ें', 'Register')}</button>
          <button className="cta second" value="ring" disabled={state.sending} aria-describedby="ring-hint">{state.sending === 'ring' ? t('कॉल लगा रहे हैं', 'Calling') : t('टेस्ट कॉल करें', 'Test call now')}</button>
        </div>
        <p className="hint" id="ring-hint">{t('टेस्ट कॉल नंबर जोड़कर तुरंत एक असली कॉल करती है। मुफ़्त ट्रायल में सिर्फ़ पहले से जाँचे गए नंबरों पर कॉल जाती है।', 'Test call registers the number and places one real call straight away. On our free trial, only numbers verified beforehand can ring.')}</p>
      </form>
    </section>
  )
}
