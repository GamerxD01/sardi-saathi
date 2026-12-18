import { StrictMode, Suspense, lazy, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/anek-devanagari'
import './style.css'
import Family from './Family.jsx'
import Home from './Home.jsx'
import { Lang } from './lib.jsx'
import Pipeline from './Pipeline.jsx'
import Register from './Register.jsx'
import Score from './Score.jsx'

const MapPage = lazy(() => import('./Map.jsx')) // the map library is heavy, so only the map page pays for it
const PAGES = { '': [Home, 'शुरुआत', 'Home'], register: [Register, 'नंबर जोड़ें', 'Register'], map: [MapPage, 'नक़्शा', 'Map'] }
const BEHIND = { scorecard: [Score], pipeline: [Pipeline] } // for judges and developers: linked from the README, never from the site
const route = () => location.hash.replace(/^#\/?/, '')
const saved = () => { try { return localStorage.getItem('lang') } catch { return null } }

function App() {
  const [page, setPage] = useState(route), [lang, setLang] = useState(() => (saved() === 'en' ? 'en' : 'hi')), hi = lang === 'hi'
  useEffect(() => { const go = () => { setPage(route()); scrollTo(0, 0) }; addEventListener('hashchange', go); return () => removeEventListener('hashchange', go) }, [])
  useEffect(() => { document.documentElement.lang = lang; try { localStorage.setItem('lang', lang) } catch { /* private mode */ } }, [lang])
  const [Page] = page.startsWith('family/') ? [Family] : PAGES[page] || BEHIND[page] || PAGES['']
  return (
    <Lang.Provider value={lang}>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main').focus() }}>{hi ? 'सीधे सामग्री पर जाएँ' : 'Skip to content'}</a>
      <header><div className="wrap bar">
        <a className="brand" href="#/">{hi ? 'सर्दी साथी' : 'Sardi Saathi'}</a>
        <nav aria-label={hi ? 'पन्ने' : 'Pages'}>{Object.entries(PAGES).slice(1).map(([id, [, h, e]]) => <a key={id} href={`#/${id}`} aria-current={page === id ? 'page' : undefined}>{hi ? h : e}</a>)}</nav>
        <button className="lang" lang={hi ? 'en' : 'hi'} onClick={() => setLang(hi ? 'en' : 'hi')}>{hi ? 'English' : 'हिंदी'}</button>
      </div></header>
      <main id="main" tabIndex="-1"><Suspense fallback={<p className="wrap note">{hi ? 'नक़्शा खुल रहा है' : 'Opening the map'}</p>}><Page /></Suspense></main>
      <footer><div className="wrap">
        <p>{hi ? 'जानकारी के स्रोत' : 'Data from'}: <a href="https://open-meteo.com/">Open-Meteo</a> (CC BY 4.0), <a href="https://openaq.org/">OpenAQ</a>, <a href="https://aqicn.org/">WAQI</a>, CPCB, <a href="https://www.delhishelterboard.in/occupancy-report/">Delhi Urban Shelter Improvement Board</a>, <a href="https://caqm.nic.in/">CAQM</a>, <a href="https://www.pib.gov.in/">PIB</a>, <a href="https://ews.tropmet.res.in/">IITM</a>.</p>
        <p>{hi ? 'रैन बसेरे की सरकारी मदद, 24 घंटे मुफ़्त' : 'Official shelter helpline, free, day and night'}: <a href="tel:14461">14461</a> (<a href="https://delhishelterboard.in/main/?page_id=3346">{hi ? 'दिल्ली शेल्टर बोर्ड' : 'Delhi shelter board'}</a>)</p>
        <p>{hi ? 'ग्रैप के अनुमान हमारे हैं, सरकारी आदेश नहीं। आपात स्थिति में 112 पर फ़ोन करें।' : 'GRAP forecasts are ours, not official orders. In an emergency call 112.'} <a href="https://github.com/GamerxD01/sardi-saathi">GitHub</a></p>
      </div></footer>
    </Lang.Provider>
  )
}
createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>)
