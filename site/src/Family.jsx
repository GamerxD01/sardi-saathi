import { useContext } from 'react'
import { Lang, Status, TYPE_NAME, dayName, useApi, useT, when } from './lib.jsx'

const DAY = { timeZone: 'Asia/Kolkata' }
const dateOf = (stamp) => new Date(stamp).toLocaleDateString('en-CA', DAY)

/** One plain sentence per call, and whether it needs the family's attention. */
function verdict(c, t) {
  if (c.dryRun) return [t('अभ्यास था, फ़ोन नहीं लगा', 'A practice run, the phone did not ring'), '']
  if (c.digits === '9') return [t('9 दबाया: आगे से कॉल बंद', 'Pressed 9: calls are now stopped'), 'miss']
  if (c.digits === '1' && c.callType !== 'family') return [t('फ़ोन उठाया और 1 दबाया: ठीक हैं', "Answered and pressed 1: all's well"), 'hit']
  if (c.status === 'completed') return [t('फ़ोन उठा, पर 1 नहीं दबाया', 'Answered, but did not press 1'), '']
  if (['no-answer', 'busy', 'failed', 'canceled'].includes(c.status)) return [t('फ़ोन नहीं उठा', 'No answer'), 'miss']
  if (c.status === 'error') return [t('हमारी तरफ़ से कॉल नहीं लग पाई', 'We could not place the call'), 'miss']
  return [t('कॉल चल रही है', 'Call in progress'), '']
}

export default function Family() {
  const t = useT(), lang = useContext(Lang), key = location.hash.split('/')[2]
  const api = useApi(`/api/family/${encodeURIComponent(key)}`, 30000), calls = api.data?.calls || []
  const today = calls.filter((c) => dateOf(c.startedAt) === dateOf(Date.now())), last = today.find((c) => c.callType === 'dadi')
  const [text, tone] = last ? verdict(last, t) : []
  return (
    <section className="wrap page narrow">
      <h1>{t('आज की कॉल', "Today's call")}</h1>
      <Status state={api} />
      {api.data && <>
        {last ? <><p className={`big ${tone}`}>{text}</p><p className="hint">{when(last.startedAt, lang)}</p></>
          : <p className="note">{t('आज अभी सुबह की कॉल नहीं हुई। कॉल 7 बजे जाती है।', 'No morning call yet today. It goes out at 7 am.')}</p>}
        {calls.length > 0 && <div className="scroll"><table>
          <caption>{t('पिछले 7 दिन', 'Last 7 days')}</caption>
          <thead><tr><th>{t('दिन', 'Day')}</th><th>{t('कॉल', 'Call')}</th><th>{t('नतीजा', 'Result')}</th></tr></thead>
          <tbody>{calls.map((c) => { const [says, how] = verdict(c, t); return <tr key={c.startedAt}><th scope="row">{dayName(dateOf(c.startedAt), lang)}, {when(c.startedAt, lang, false)}</th>
            <td>{TYPE_NAME[c.callType]?.[lang]}{c.attempt > 1 && t(' (दूसरी बार)', ' (second try)')}</td><td className={`says ${how}`}>{says}</td></tr> })}</tbody>
        </table></div>}
        <p className="hint">{t('यह पन्ना सिर्फ़ इस लिंक से खुलता है। इस पर न नाम दिखता है, न नंबर।', 'Only this link opens the page. It shows no name and no number.')}</p>
      </>}
    </section>
  )
}
