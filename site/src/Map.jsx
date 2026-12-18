import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useContext, useEffect, useMemo, useRef, useState } from 'react'
import { Lang, ROMAN, Status, useApi, useStage, useT, when } from './lib.jsx'
import Week from './Week.jsx'

maplibregl.setWorkerUrl(workerUrl) // the library can't find its own worker once bundled
const KEY = import.meta.env.VITE_MAP_KEY, REGION = import.meta.env.VITE_REGION || 'ap-south-1'
const free = (s) => { const n = s.nights.at(-1)?.night; return n == null ? null : Math.max(0, (s.capacity || 0) - n) }
const tone = (f) => (f == null ? '#8a939c' : f === 0 ? '#b3261e' : f <= 10 ? '#b86a00' : '#0b6e5f')
const aqiTone = (a) => (a == null ? '#5b6670' : a > 400 ? '#7a1020' : a > 300 ? '#b3261e' : a > 200 ? '#b86a00' : '#0b6e5f')

export default function MapPage() {
  const t = useT(), lang = useContext(Lang), stage = useStage(), api = useApi('/api/map', 120000), d = api.data
  const box = useRef(null), map = useRef(null), marks = useRef([])
  const [show, setShow] = useState({ air: true, next: false, beds: true, rounds: true }), [ready, setReady] = useState(false)
  const placed = useMemo(() => (d?.shelters || []).filter((s) => s.lat), [d])

  useEffect(() => {
    if (!KEY || !box.current) return
    const m = new maplibregl.Map({ container: box.current, center: [77.17, 28.64], zoom: 9.7, attributionControl: { compact: true },
      style: `https://maps.geo.${REGION}.amazonaws.com/v2/styles/Monochrome/descriptor?key=${KEY}&color-scheme=Light&political-view=IND` })
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    m.on('load', () => setReady(true))
    map.current = m
    return () => { m.remove(); map.current = null; setReady(false) }
  }, [])

  useEffect(() => {
    const m = map.current
    if (!m || !ready || !d) return
    const data = { type: 'FeatureCollection', features: placed.map((s) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [s.lng, s.lat] },
      properties: { name: s.name, free: free(s), capacity: s.capacity, date: s.nights.at(-1)?.date, color: tone(free(s)) } })) }
    if (m.getSource('beds')) m.getSource('beds').setData(data)
    else {
      m.addSource('beds', { type: 'geojson', data })
      m.addLayer({ id: 'beds', type: 'circle', source: 'beds', paint: { 'circle-color': ['get', 'color'], 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5, 'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 4, 14, 10] } })
      m.on('click', 'beds', (e) => {
        const p = e.features[0].properties, node = document.createElement('div')
        const line = (text, tag = 'p') => { const el = document.createElement(tag); el.textContent = text; node.append(el) }
        line(p.name, 'strong')
        line(p.free == null ? t('पिछली रात की गिनती नहीं आई', 'No count received for last night') : t(`${p.free} बिस्तर ख़ाली, कुल ${p.capacity} (${p.date} की रात)`, `${p.free} beds free of ${p.capacity} (night of ${p.date})`))
        new maplibregl.Popup().setLngLat(e.lngLat).setDOMContent(node).addTo(m)
      })
      m.on('mouseenter', 'beds', () => { m.getCanvas().style.cursor = 'pointer' })
      m.on('mouseleave', 'beds', () => { m.getCanvas().style.cursor = '' })
    }
    m.setLayoutProperty('beds', 'visibility', show.beds ? 'visible' : 'none')
    marks.current.forEach((x) => x.remove())
    marks.current = d.districts.flatMap((x) => {
      const aqi = show.next ? x.tomorrow?.aqi : x.aqi, out = []
      if ((show.air || show.next) && aqi != null) {
        const el = document.createElement('div'); el.className = 'pin'; el.style.background = aqiTone(aqi)
        const band = x.tomorrow?.bandStage
        el.textContent = show.next ? `${aqi}${band ? `, ${t('स्टेज', 'Stage')} ${ROMAN[band]}` : ''}` : `AQI ${aqi}`
        out.push(new maplibregl.Marker({ element: el }).setLngLat([x.lng, x.lat]).addTo(m))
      }
      if (show.rounds && x.helpersTonight) {
        const el = document.createElement('div'); el.className = 'pin helper'; el.textContent = t(`${x.helpersTonight} मददगार`, `${x.helpersTonight} helping`)
        out.push(new maplibregl.Marker({ element: el, offset: [0, 26] }).setLngLat([x.lng, x.lat]).addTo(m))
      }
      return out
    })
  }, [d, ready, show, placed, t])

  const layer = (id, label) => <label className="check"><input type="checkbox" checked={show[id]} onChange={(e) => setShow({ ...show, ...(id === 'air' && { next: false }), ...(id === 'next' && { air: false }), [id]: e.target.checked })} /><span>{label}</span></label>
  return (
    <section className="wrap page">
      <h1>{t('आज रात का नक़्शा', "Tonight's map")}</h1>
      <Status state={api} />
      {KEY ? <>
        <div className="layers">{layer('beds', t('रैन बसेरे', 'Shelters'))}{layer('air', t('अभी की हवा', 'Air now'))}{layer('next', t('कल की हवा और ग्रैप', "Tomorrow's air and GRAP"))}{layer('rounds', t('मददगार', 'Helpers'))}
          <p className="legend"><i style={{ background: '#0b6e5f' }} />{t('10 से ज़्यादा ख़ाली', 'over 10 free')} <i style={{ background: '#b86a00' }} />{t('1 से 10', '1 to 10')} <i style={{ background: '#b3261e' }} />{t('भरा', 'full')} <i style={{ background: '#8a939c' }} />{t('गिनती नहीं आई', 'no count')}</p></div>
        <div className="map" ref={box} role="region" aria-label={t('दिल्ली का नक़्शा', 'Map of Delhi')} />
      </> : <p className="note">{t('नक़्शा अभी नहीं जुड़ा है। नीचे वही जानकारी तालिका में है।', 'The map is not connected yet. The same data is in the table below.')}</p>}
      {d && <>
        <p className="note">{t('किसी को अभी बिस्तर चाहिए? दिल्ली शेल्टर बोर्ड को मुफ़्त फ़ोन करें:', 'Does someone need a bed right now? Call the shelter board, free:')} <a href="tel:14461"><b>14461</b></a></p>
        <Week nights={d.history} />
        <div className="scroll"><table>
          <caption>{t('ज़िलों का हाल', 'By district')}</caption>
          <thead><tr><th>{t('ज़िला', 'District')}</th><th>{t('रात का कम से कम', "Tonight's low")}</th><th>{t('एक्यूआई (24 घंटे)', 'AQI (24 h)')}</th><th>{t('कल की हवा', "Tomorrow's air")}</th><th>{t('आज मददगार', 'Helpers tonight')}</th></tr></thead>
          <tbody>{d.districts.map((x) => <tr key={x.id}><th scope="row">{lang === 'hi' ? x.nameHi : x.name}</th><td>{x.tonightLow == null ? '–' : `${x.tonightLow}°C`}</td>
            <td>{x.aqi ?? '–'}</td><td>{x.tomorrow ? `${x.tomorrow.aqi}, ${stage(x.tomorrow.bandStage)}` : '–'}</td><td>{x.helpersTonight || '–'}</td></tr>)}</tbody>
        </table></div>
        <p className="hint">{t('कल की हवा: एक्यूआई जिस बैंड में आता है। लागू स्टेज सिर्फ़ सी ए क्यू एम तय करता है।', "Tomorrow's air shows the band the AQI falls in. Only CAQM decides which stage is in force.")} {d.sheltersAt && `${t('रैन बसेरे की जानकारी', 'Shelter data')}: ${when(d.sheltersAt, lang)}.`}</p>
      </>}
    </section>
  )
}
