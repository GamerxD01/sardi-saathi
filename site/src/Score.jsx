import { useContext } from 'react'
import { Lang, Status, dayName, useApi, useStage, useT } from './lib.jsx'
import { DISTRICTS } from './Register.jsx'
import past from '../../src/data/backtest.json'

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
        <Past />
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

/** The same forecast code run over past days. Kept apart from the live score, and shown with the simple guess it has to beat. */
function Past() {
  const t = useT(), lang = useContext(Lang), stage = useStage(), s = past.summary
  return (
    <section className="past">
      <h2>{t('पिछले 65 दिनों पर परख', 'Tested on 65 past days')}</h2>
      <p>{t('यही हिसाब हमने 15 अक्टूबर से 18 दिसंबर 2026 के हर दिन पर चलाया और सी ए क्यू एम के आदेशों से मिलाया। ये लाइव अनुमान नहीं हैं।',
        'We ran the same forecast over every day from 15 October to 18 December 2026 and compared it with CAQM\'s orders. These are not live forecasts.')}</p>
      <dl className="pastFigs">
        <div><dt>{t('हमारा अनुमान सही', 'Our forecast was right')}</dt><dd>{s.right} <small>/ {s.days}</small></dd></div>
        <div><dt>{t("'कल भी यही स्टेज' कहना सही", 'Saying "same as today" was right')}</dt><dd>{s.sameAsToday} <small>/ {s.days}</small></dd></div>
        <div><dt>{t('स्टेज बदलने से एक दिन पहले पकड़ा', 'Stage changes caught a day ahead')}</dt><dd>{s.changesCaught} <small>/ {s.changes}</small></dd></div>
        <div><dt>{t('बदलाव कहा, पर हुआ नहीं', 'Changes we forecast that never came')}</dt><dd>{s.falseAlarms}</dd></div>
      </dl>
      <p>{t("यानी ज़्यादातर दिन 'कल भी यही रहेगा' कहना हमसे बेहतर है। हमारा अनुमान बदलाव की चेतावनी देता है, पर अक्सर ग़लत चेतावनी भी। इसी परख के बाद बदलाव का हर अनुमान अब 'भरोसा कम' के साथ बोला जाता है।",
        'So on most days, "same as today" beats us. What we add is a warning of change, and it is often a false one. Because of this test, every forecast of a change is now spoken as low confidence.')}</p>
      <div className="strip" role="img" aria-label={t(`${s.days} दिन, ${s.right} सही`, `${s.days} days, ${s.right} right`)}>
        {past.days.map((d) => <i key={d.date} className={`${d.forecast === d.actual ? 'ok' : 'no'} ${d.before !== d.actual ? 'turn' : ''}`}
          title={`${dayName(d.date, lang)}: ${t('अनुमान', 'forecast')} ${stage(d.forecast)}, ${t('असली', 'actual')} ${stage(d.actual)}`} />)}
      </div>
      <p className="key2"><i className="ok" /> {t('सही', 'right')} <i className="no" /> {t('ग़लत', 'wrong')} <i className="turn" /> {t('उस दिन स्टेज बदला', 'the stage changed that day')}</p>
      <details><summary>{t('हर दिन देखें', 'See every day')}</summary><div className="scroll"><table>
        <thead><tr><th>{t('दिन', 'Day')}</th><th>{t('एक दिन पहले', 'Day before')}</th><th>{t('अनुमान', 'Forecast')}</th><th>{t('असली', 'Actual')}</th><th>{t('नतीजा', 'Result')}</th></tr></thead>
        <tbody>{past.days.map((d) => <tr key={d.date}><th scope="row">{dayName(d.date, lang)}</th><td>{stage(d.before)}</td><td>{stage(d.forecast)}</td><td>{stage(d.actual)}</td>
          <td><b className={d.forecast === d.actual ? 'hit' : 'miss'}>{d.forecast === d.actual ? t('✓ सही', '✓ Right') : t('✕ ग़लत', '✕ Wrong')}</b></td></tr>)}</tbody></table></div></details>
      <p className="hint">{t('एक फ़र्क़: पुराने दिनों के लिए Open-Meteo का रखा हुआ CAMS डेटा लिया गया है, ठीक वही अनुमान नहीं जो उस शाम था। इसलिए नतीजा असल से थोड़ा बेहतर दिख सकता है।',
        'One difference: for past days we used the CAMS values Open-Meteo keeps, not the forecast exactly as it stood that evening. The real result could be a little worse.')} <a href="https://github.com/GamerxD01/sardi-saathi/blob/main/src/backtest.py">{t('कोड और डेटा', 'Code and data')}</a></p>
    </section>
  )
}
