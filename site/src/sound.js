// Phone sounds made in the browser, so no audio files are borrowed from anyone.
let ctx, ringing
const audio = () => { ctx ??= new (window.AudioContext || window.webkitAudioContext)(); if (ctx.state === 'suspended') ctx.resume(); return ctx }

function tone(freqs, at, secs, level, type = 'sine') {
  const c = audio(), gain = c.createGain()
  gain.gain.setValueAtTime(0, at)
  gain.gain.linearRampToValueAtTime(level, at + 0.005)
  gain.gain.setValueAtTime(level, at + secs - 0.01)
  gain.gain.linearRampToValueAtTime(0, at + secs)
  gain.connect(c.destination)
  const made = freqs.map((f) => { const o = c.createOscillator(); o.type = type; o.frequency.value = f; o.connect(gain); o.start(at); o.stop(at + secs); return o })
  made[0].onended = () => gain.disconnect()
  return made
}

// A keypad phone's electronic ringer: two pitches swapped 25 times a second, in India's ring pattern (0.4 s on, 0.2 off, 0.4 on, 2 off).
export function startRing() {
  stopRing()
  const burst = () => {
    const c = audio(), from = c.currentTime + 0.05, live = []
    for (const start of [0, 0.6]) for (let i = 0; i < 10; i++) live.push(...tone([i % 2 ? 1060 : 1325], from + start + i * 0.04, 0.04, 0.09, 'square'))
    navigator.vibrate?.([400, 200, 400])
    ringing.live = live
  }
  ringing = { live: [] }
  burst()
  ringing.timer = setInterval(burst, 3000)
}

export function stopRing() {
  if (!ringing) return
  clearInterval(ringing.timer)
  ringing.live.forEach((o) => { try { o.stop() } catch { /* already over */ } })
  navigator.vibrate?.(0)
  ringing = null
}

// The real two-tone pair behind every key on a phone (DTMF).
const ROW = [697, 770, 852, 941], COL = [1209, 1336, 1477], PAD = '123456789*0#'
export function keyTone(key) {
  const i = PAD.indexOf(key)
  tone([ROW[Math.floor(i / 3)], COL[i % 3]], audio().currentTime, 0.18, 0.11)
}

export const click = () => tone([180], audio().currentTime, 0.05, 0.16, 'triangle')

// India's disconnect tone: 400 Hz, on and off every 0.375 s.
export function hangupTone() { const t = audio().currentTime; for (let i = 0; i < 3; i++) tone([400], t + i * 0.75, 0.375, 0.07) }
