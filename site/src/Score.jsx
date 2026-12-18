import { useContext } from 'react'
import { Lang, Status, dayName, useApi, useStage, useT } from './lib.jsx'
import { DISTRICTS } from './Register.jsx'

export default function Score() {
  const t = useT(), lang = useContext(Lang), stage = useStage(), api = useApi('/api/scorecard'), d = api.data
  return (
    <section className="wrap page">
      <h1>{t('क्या हम सही थे?', 'Were we right?')}</h1>
      <p className="lead">{t('हर शाम हम कल का ग्रैप स्टेज लिखकर रख लेते हैं। अगली शाम उसे सी ए क्यू एम के असली स्टेज से मिलाते हैं। ग़लती भी यहीं दिखती है।',
        "Every evening we write down tomorrow's GRAP stage. The next evening we check it against the stage CAQM actually has in force. Misses stay on this page too.")}</p>
      <Status state={api} />
      {d && <>
        {d.scored > 0 && <p className="big">{t(`${d.scored} में से ${d.hits} रातें सही`, `${d.hits} of ${d.scored} nights right`)}{d.scored >= 5 && ` (${Math.round(100 * d.hits / d.scored)}%)`}</p>}
        {d.nights.length ? <div className="scroll"><table>
          <caption>{t('ग्रैप: अनुमान और असली', 'GRAP: forecast and actual')}</caption>
          <thead><tr><th>{t('दिन', 'Day')}</th><th>{t('हमारा अनुमान', 'Our forecast')}</th><th>{t('अनुमानित एक्यूआई', 'Forecast AQI')}</th><th>{t('असली स्टेज', 'Actual stage')}</th><th>{t('नतीजा', 'Result')}</th></tr></thead>
          <tbody>{d.nights.map((n) => <tr key={n.date}><th scope="row">{dayName(n.date, lang)}</th><td>{stage(n.forecastStage)}</td><td>{n.forecastAqi}</td>
            <td>{n.actualStage == null ? t('अगली शाम', 'due that evening') : <a href={n.actualSource}>{stage(n.actualStage)}</a>}</td>
            <td>{n.hit == null ? '–' : <b className={n.hit ? 'hit' : 'miss'}>{n.hit ? t('✓ सही', '✓ Right') : t('✕ ग़लत', '✕ Wrong')}</b>}</td></tr>)}</tbody>
        </table></div> : <p className="note">{t('पहला अनुमान शाम 7:45 पर लिखा जाएगा।', 'The first forecast is written at 7:45 pm.')}</p>}
        <p className="hint">{t('लागू स्टेज अक्सर कई दिन नहीं बदलता, इसलिए कुछ ही रातों का नतीजा हमारे हुनर का सबूत नहीं है।', 'A stage often stays in force for days, so a handful of nights is not proof of skill.')}</p>
        <h2>{t('मददगारों की गिनती और सरकारी गिनती', "Helpers' counts beside the official count")}</h2>
        {d.rounds.length ? <div className="scroll"><table>
          <thead><tr><th>{t('रात', 'Night')}</th><th>{t('ज़िला', 'District')}</th><th>{t('मददगार ने बताया', 'Helper reported')}</th><th>{t('रैन बसेरों में बदलाव', 'Change in shelter occupancy')}</th></tr></thead>
          <tbody>{d.rounds.map((r, i) => <tr key={i}><th scope="row">{dayName(r.date, lang)}</th><td>{t(...DISTRICTS.find((x) => x[0] === r.district).slice(1))}</td><td>{r.countReported ?? '–'}</td>
            <td>{r.officialChange == null ? t('बोर्ड की रिपोर्ट बाक़ी', "awaiting the board's report") : `${r.officialChange > 0 ? '+' : ''}${r.officialChange} (${r.officialShelters} ${t('रैन बसेरे', 'shelters')})`}</td></tr>)}</tbody>
        </table></div> : <p className="note">{t('अभी किसी मददगार ने चक्कर नहीं लिया है।', 'No helper has taken a round yet.')}</p>}
        <p className="hint">{t('बदलाव के और भी कारण हो सकते हैं। हम दोनों गिनतियाँ साथ रखते हैं, एक को दूसरे का कारण नहीं कहते।', 'Occupancy changes for many reasons. We show the two side by side and do not claim one caused the other.')}</p>
      </>}
    </section>
  )
}
