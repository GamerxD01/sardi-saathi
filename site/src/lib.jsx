import { createContext, useCallback, useContext, useEffect, useState } from 'react'

export const API = import.meta.env.VITE_API_URL || ''
export const Lang = createContext('hi')

/** const t = useT(); t('हिंदी', 'English') */
export function useT() {
  const lang = useContext(Lang)
  return useCallback((hi, en) => (lang === 'hi' ? hi : en), [lang])
}

export function useApi(path, every = 0) {
  const [state, set] = useState({ loading: true })
  useEffect(() => {
    if (!path) return
    let live = true
    const load = async () => {
      try {
        const res = await fetch(API + path)
        if (!res.ok) throw new Error(res.status)
        const data = await res.json()
        if (live) set({ data })
      } catch {
        // Keep the last real data on screen and say that it could not be refreshed.
        if (live) set((s) => ({ data: s.data, failed: true }))
      }
    }
    set({ loading: true })
    load()
    const timer = every && setInterval(load, every)
    return () => { live = false; clearInterval(timer) }
  }, [path, every])
  return state
}

export function when(stamp, lang, withDate = true) {
  if (!stamp) return ''
  return new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN-u-nu-latn' : 'en-IN', {
    timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit', ...(withDate && { day: 'numeric', month: 'short' }),
  }).format(new Date(stamp))
}

export function dayName(date, lang) {
  return new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN-u-nu-latn' : 'en-IN', { day: 'numeric', month: 'short', weekday: 'short', timeZone: 'UTC' })
    .format(new Date(`${date}T00:00:00Z`))
}

export const num = (n) => (n == null ? '' : new Intl.NumberFormat('en-IN').format(n))
export const ROMAN = ['', 'I', 'II', 'III', 'IV']

export function useStage() {
  const t = useT()
  return (s) => (s === 0 ? t('कोई स्टेज नहीं', 'no stage') : s == null ? '' : t(`स्टेज ${ROMAN[s]}`, `Stage ${ROMAN[s]}`))
}

export function Status({ state }) {
  const t = useT()
  if (state.loading) return <p className="note" role="status">{t('ताज़ा जानकारी आ रही है', 'Loading live data')}</p>
  if (state.failed && !state.data) return <p className="note warn" role="alert">{t('जानकारी अभी नहीं मिल रही। थोड़ी देर बाद देखें।', 'Data is unavailable right now. Please try again shortly.')}</p>
  if (state.failed) return <p className="note warn" role="status">{t('यह पिछली मिली जानकारी है। नई अभी नहीं मिल पाई।', 'This is the last data received. It could not be refreshed.')}</p>
  return null
}

export const CALLS = {
  dadi: { time: '7:00', hi: 'दादी कॉल', en: 'Dadi call', who: ['दादा-दादी, नाना-नानी', 'Grandparents'],
    says: ['आज की ठंड, कोहरा, हवा और एक सलाह। दो बार फ़ोन न उठे तो परिवार को फ़ोन जाता है। बहुत ठंडी रातों में 9 बजे अंगीठी से बचाव की याद।', "Today's cold, fog and air, and one tip. If two calls go unanswered, the family is phoned. On very cold nights, a 9 pm reminder on brazier safety."],
    keys: { 1: ['ठीक हूँ', "I'm fine"], 2: ['दोबारा सुनें', 'Repeat'], 9: ['कॉल बंद', 'Stop calls'] } },
  bed: { time: '18:00', hi: 'बिस्तर कॉल', en: 'Bed call', who: ['जिन्हें आज रात बिस्तर चाहिए', 'People who need a bed tonight'],
    says: ['पास का रैन बसेरा जहाँ जगह है, कितनी दूर और किस तरफ़। ठंडी या कोहरे वाली रातों में।', 'The nearest shelter with space, how far and which way. On cold or foggy nights.'],
    keys: { 1: ['रास्ता दोबारा', 'Repeat the way'], 2: ['अगला रैन बसेरा', 'Next shelter'], 9: ['कॉल बंद', 'Stop calls'] } },
  helper: { time: '19:00', hi: 'मददगार कॉल', en: 'Helper call', who: ['वॉलंटियर और एनजीओ', 'Volunteers and NGO workers'],
    says: ['आज रात सबसे ठंडे इलाक़े और पास के रैन बसेरे। सुबह हम पूछते हैं कि कितनों की मदद हुई।', 'The coldest areas tonight and shelters with space nearby. Next morning we ask how many people were helped.'],
    keys: { 1: ['मैं चक्कर लगाऊँगा', "I'll do a round"], 9: ['कॉल बंद', 'Stop calls'] } },
  grap: { time: '20:00', hi: 'कल का ग्रैप', en: 'Kal Ka GRAP', who: ['गाड़ी वाले और माता-पिता', 'Car owners and parents'],
    says: ['कल ग्रैप का कौन सा स्टेज रह सकता है, कितना भरोसा है, और आपकी गाड़ी या बच्चे के स्कूल पर असर।', "Tomorrow's likely GRAP stage, how sure we are, and what it means for your car or your child's school."],
    keys: { 1: ['दोबारा सुनें', 'Repeat'], 2: ['7 बजे याद दिलाएँ', 'Remind me at 7'], 9: ['कॉल बंद', 'Stop calls'] } },
}
export const TYPE_NAME = { ...CALLS, angithi: { hi: 'अंगीठी से बचाव', en: 'Angithi safety call' }, family: { hi: 'परिवार को कॉल', en: 'Family call' }, helper_count: { hi: 'सुबह की गिनती', en: 'Morning count' }, grap_reminder: { hi: 'ग्रैप याद', en: 'GRAP reminder' } }
