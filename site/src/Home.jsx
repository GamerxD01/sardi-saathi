import { useContext, useState } from 'react'
import Demo, { Incoming } from './Demo.jsx'
import { CALLS, Lang, Status, dayName, num, useApi, useStage, useT, when } from './lib.jsx'

function Phone({ onHear }) {
  const t = useT(), lang = useContext(Lang)
  const [kind, setKind] = useState('dadi')
  const c = CALLS[kind], pick = (pair) => pair[lang === 'hi' ? 0 : 1]
  return (
    <div className="phoneRow">
      <div className="tabs" role="group" aria-label={t('कॉल चुनें', 'Choose a call')}>
        {Object.entries(CALLS).map(([id, x]) => (
          <button key={id} aria-pressed={id === kind} onClick={() => setKind(id)}>
            <span className="clock">{x.time}</span> {x[lang]}
          </button>
        ))}
      </div>
      <div className="phone">
        <div className="screen" aria-live="polite">
          <p className="caller">{t('सर्दी साथी', 'Sardi Saathi')} <span>{c.time}</span></p>
          <p className="to">{pick(c.who)}</p>
          <p>{pick(c.says)}</p>
        </div>
        <button className="green wide" onClick={() => onHear(kind)}>{t('यह कॉल सुनिए', 'Hear this call')}</button>
        <div className="keys">
          {['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'].map((k) => (
            <div key={k} className={c.keys[k] ? 'key on' : 'key'} aria-hidden={!c.keys[k]}>
              <b>{k}</b>{c.keys[k] && <span>{pick(c.keys[k])}</span>}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

const SURE = { high: ['भरोसा ज़्यादा', 'high confidence'], medium: ['भरोसा ठीक-ठाक', 'medium confidence'], low: ['भरोसा कम', 'low confidence'] }

export default function Home() {
  const t = useT(), lang = useContext(Lang), stage = useStage(), api = useApi('/api/home', 120000), d = api.data, [hearing, setHearing] = useState(null)
  return (
    <>
      {hearing ? <Demo start={hearing} onClose={() => setHearing(null)} /> : <Incoming onTake={() => setHearing('dadi')} />}
      <section className="hero">
        <div className="wrap heroGrid">
          <div>
            <h1>{t('ठंडी रात में एक फ़ोन, जो रास्ता बताए।', 'On a cold night, a phone call that knows the way.')}</h1>
            <p className="lead">{t('सर्दी साथी दिल्ली की ठंड, हवा और रैन बसेरों की ताज़ा सरकारी और खुली जानकारी पढ़ता है, और लोगों को हिंदी में फ़ोन करता है। किसी ऐप या इंटरनेट की ज़रूरत नहीं।',
              "Sardi Saathi reads live public data on Delhi's cold, air and night shelters, and phones people in Hindi. Any keypad phone will do. No app, no internet.")}</p>
            <p className="actions"><button className="cta" onClick={() => setHearing('dadi')}>{t('आज की कॉल सुनिए', "Hear today's call")}</button><a className="plain" href="#/register">{t('किसी का नंबर जोड़ें', 'Register someone')}</a><a className="plain" href="#/map">{t('आज रात का नक़्शा', "See tonight's map")}</a></p>
          </div>
          <Phone onHear={setHearing} />
        </div>
      </section>
      <section className="wrap figures" aria-label={t('अभी की स्थिति', 'Right now')}>
        <h2>{t('अभी दिल्ली में', 'In Delhi right now')}</h2>
        <Status state={api} />
        {d && (
          <dl>
            <div className="fig">
              <dt>{t('रैन बसेरों में ख़ाली बिस्तर', 'Empty shelter beds')}</dt>
              {d.beds ? <><dd>{num(d.beds.free)}</dd>
                <p>{t(`${d.beds.reporting} रैन बसेरों की सबसे ताज़ा गिनती: ${num(d.beds.night)} लोग, ${num(d.beds.capacity)} की जगह।`,
                  `${d.beds.reporting} shelters in the latest full count: ${num(d.beds.night)} people, room for ${num(d.beds.capacity)}.`)}</p>
                <small><a href={d.beds.sourceUrl}>{t('दिल्ली शेल्टर बोर्ड', 'Delhi shelter board')}</a>, {t('रात', 'night of')} {dayName(d.beds.date, lang)}</small></>
                : <p>{t('अभी उपलब्ध नहीं', 'Not available yet')}</p>}
            </div>
            <div className="fig">
              <dt>{t('आज रात सबसे कम तापमान', "Tonight's lowest")}</dt>
              {d.cold ? <><dd>{d.cold.exact}°C</dd>
                <p>{lang === 'hi' ? d.cold.name : `${d.cold.nameEn} Delhi`}{d.coldNight && (d.coldNight.cold
                  ? t('। आज बिस्तर और मददगार कॉल जाएँगी।', '. Bed and helper calls go out tonight.')
                  : t(`। बिस्तर और मददगार कॉल ${d.coldNight.mark} डिग्री या घने कोहरे पर जाती हैं।`, `. Bed and helper calls go out at ${d.coldNight.mark}°C or in dense fog.`))}</p>
                <small><a href="https://open-meteo.com/">Open-Meteo</a>, {when(d.cold.at, lang)}</small></>
                : <p>{t('अभी उपलब्ध नहीं', 'Not available yet')}</p>}
            </div>
            <div className="fig">
              <dt>{t('कल का संभावित ग्रैप', 'Likely GRAP next')}</dt>
              {d.grap ? <><dd>{stage(d.grap.forecastStage)}</dd>
                <p>{t(`अनुमानित एक्यूआई ${d.grap.forecastAqi}, ${SURE[d.grap.confidence][0]}। अभी ${stage(d.stageNow.stage)} लागू है।`,
                  `Forecast AQI ${d.grap.forecastAqi}, ${SURE[d.grap.confidence][1]}. In force now: ${stage(d.stageNow.stage)}.`)} {d.grap.held && t('हवा सुधरने पर भी स्टेज तब तक रहता है जब तक सी ए क्यू एम उसे हटाए नहीं।', 'A stage stays on until CAQM lifts it, even when the air improves.')}</p>
                <small>{t('हमारा अनुमान', 'Our forecast for')} {dayName(d.grap.date, lang)}; {t('बना', 'made')} {when(d.grap.forecastAt, lang)}. <a href={d.stageNow.sourceUrl}>{t('सी ए क्यू एम का आदेश', 'CAQM order')}</a></small></>
                : <p>{t(`पहला अनुमान शाम 7:45 पर बनेगा। अभी ${stage(d.stageNow.stage)} लागू है।`, `The first forecast is made at 7:45 pm. In force now: ${stage(d.stageNow.stage)}.`)}</p>}
            </div>
          </dl>
        )}
      </section>
    </>
  )
}
