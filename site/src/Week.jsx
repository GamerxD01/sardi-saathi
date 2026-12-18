import { useContext, useState } from 'react'
import { Lang, dayName, num, useT } from './lib.jsx'

/** Two small charts on one set of nights: two scales never share one axis. */
const W = 640, LEFT = 8, TOP = 26, H = 120

function Panel({ nights, value, label, show, hot, setHot, kind, title }) {
  const step = (W - LEFT * 2) / nights.length, x = (i) => LEFT + step * (i + 0.5)
  const told = nights.map(value).filter((v) => v != null), max = Math.max(...told), min = kind === 'bar' ? 0 : Math.min(...told) - 1
  const y = (v) => TOP + H - ((v - min) / (max - min || 1)) * H, wide = Math.min(46, step - 14)
  const points = nights.map((n, i) => (value(n) == null ? null : [x(i), y(value(n))]))
  return (
    <figure>
      <figcaption>{title}</figcaption>
      <svg viewBox={`0 0 ${W} ${TOP + H + 30}`} role="img" aria-label={label}>
        {kind === 'bar' && <line x1={LEFT} x2={W - LEFT} y1={TOP + H} y2={TOP + H} className="axis" />}
        {kind === 'line' && <polyline points={points.filter(Boolean).join(' ')} className="cold" />}
        {nights.map((n, i) => { const v = value(n); return (
          <g key={n.date} className={hot == null || hot === i ? '' : 'dim'}>
            {v != null && kind === 'bar' && <path className="beds" d={`M${x(i) - wide / 2},${TOP + H}V${y(v) + 4}q0,-4 4,-4H${x(i) + wide / 2 - 4}q4,0 4,4V${TOP + H}Z`} />}
            {v != null && kind === 'line' && <circle className="dot" cx={x(i)} cy={y(v)} r="5.5" />}
            {v != null && <text x={x(i)} y={y(v) - 10}>{show(v)}</text>}
          </g>) })}
        {nights.map((n, i) => <rect key={n.date} x={x(i) - step / 2} y="0" width={step} height={TOP + H + 30} fill="transparent" onPointerEnter={() => setHot(i)} onPointerLeave={() => setHot(null)} />)}
        {nights.map((n, i) => <text key={n.date} className="day" x={x(i)} y={TOP + H + 22}>{n.date.slice(8).replace(/^0/, '')}</text>)}
      </svg>
    </figure>
  )
}

export default function Week({ nights = [] }) {
  const t = useT(), lang = useContext(Lang), [hot, setHot] = useState(null)
  if (nights.length < 2) return null
  const cold = nights.some((n) => n.low != null), one = hot == null ? null : nights[hot]
  const say = (n) => `${dayName(n.date, lang)}: ${t(`${num(n.free)} बिस्तर ख़ाली`, `${num(n.free)} beds empty`)}${n.low == null ? '' : t(`, सबसे कम ${n.low}°C`, `, low ${n.low}°C`)}`
  return (
    <section className="week">
      <h2>{t('ठंड और ख़ाली बिस्तर, रात दर रात', 'Cold and empty beds, night by night')}</h2>
      <p className="hint" aria-live="polite">{one ? say(one) : t(`वही ${nights[0].shelters} रैन बसेरे, जिन्होंने हर रात की गिनती भेजी।`, `The same ${nights[0].shelters} shelters throughout: those that reported every night.`)}</p>
      <Panel kind="bar" nights={nights} value={(n) => n.free} show={num} hot={hot} setHot={setHot} title={t('ख़ाली बिस्तर', 'Empty beds')} label={nights.map(say).join('; ')} />
      {cold && <Panel kind="line" nights={nights} value={(n) => n.low} show={(v) => `${v}°`} hot={hot} setHot={setHot} title={t('रात का सबसे कम तापमान, 11 ज़िलों का औसत (°C)', 'Night low, average of 11 districts (°C)')} label={t('रात का सबसे कम तापमान', 'Night low temperature')} />}
      <p className="hint">{t('स्रोत: दिल्ली शेल्टर बोर्ड और Open-Meteo। तारीख़ उस शाम की है जब रात शुरू हुई।', 'Sources: Delhi shelter board and Open-Meteo. The date is the evening the night began.')}</p>
    </section>
  )
}
