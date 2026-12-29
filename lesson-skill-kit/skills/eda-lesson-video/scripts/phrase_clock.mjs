// Browser adapter for phrase_map.py's phrases.json. No DOM or audio dependency.
// All endpoints are absolute integer sample positions. Intervals are [start, end).
export function createPhraseClock({rates, cues}) {
  const pair = a => Array.isArray(a) && a.length === 2 &&
    a.every(n => Number.isSafeInteger(n) && n >= 0)
  if (!pair(rates) || rates.includes(0)) throw new RangeError('Need two positive sample rates')

  const tracks = [[], []]
  for (const [cueId, {parts, speechEnd, stop}] of Object.entries(cues)) {
    if (!parts.length) throw new Error('No phrases in '+cueId)
    function add(a, b, index, kind) {
      if (!pair(a) || !pair(b)) throw new RangeError('Invalid sample positions in '+cueId)
      for (const k of [0, 1]) {
        if (b[k] < a[k] || (kind === 'voice' && a[k] === b[k]))
          throw new RangeError('Invalid phrase order in '+cueId)
        if (b[k] === a[k]) continue  // this language has no corresponding pause
        tracks[k].push({cueId, parts, index, kind, a, b,
          start: a[k]/rates[k], end: b[k]/rates[k]})
      }
    }
    parts.forEach((part, j) => {
      const next = parts[j+1]?.start ?? speechEnd
      const end = part.audioEnd ?? next
      add(part.start, end, j, 'voice')
      add(end, next, j, 'hold')
    })
    add(speechEnd, stop, parts.length-1, 'tail')
  }
  for (const rows of tracks) {
    rows.sort((x,y) => x.start-y.start)
    if (rows.some((row,i) => row.start >= row.end || (i && row.start < rows[i-1].end)))
      throw new RangeError('Overlapping or indistinguishable clock intervals')
  }

  return function at(track, seconds, seekStart = null) {
    if ((track !== 0 && track !== 1) || !Number.isFinite(seconds))
      throw new TypeError('Expected track 0 or 1 and a finite media time')
    // Optional lower bound belongs ONLY to the current forward play request.
    // Native media may report an earlier timestamp even after seeked.
    if (seekStart !== null) {
      if (!Number.isFinite(seekStart)) throw new TypeError('Expected a finite seek time')
      seconds = Math.max(seconds, seekStart)
    }
    // Compare in the same units as currentTime. (sample/rate)*rate can fall
    // below sample. Rounding all positions would advance real sub-sample times.
    const rows = tracks[track]
    let lo = 0, hi = rows.length
    while (lo < hi) {
      const mid = Math.floor((lo+hi)/2)
      if (rows[mid].start <= seconds) lo = mid+1
      else hi = mid
    }
    const row = rows[lo-1]
    if (!row || seconds >= row.end) return null
    const {cueId, parts, index, kind, a, b} = row
    const tail = kind === 'tail', holding = kind === 'hold'
    const rate = rates[track], raw = seconds*rate, near = Math.round(raw)
    const sample = near/rate === seconds ? near : raw
    const fraction = Math.min(1-Number.EPSILON/2,
      Math.max(0, (sample-a[track])/(b[track]-a[track])))
    const target = 1-track, seek = [null, null]
    seek[track] = seconds
    if (a[target] < b[target]) {
      // Add first, divide once. Separately rounded seconds can seek one line back.
      const time = (a[target]+fraction*(b[target]-a[target])) / rates[target]
      const end = b[target]/rates[target]
      // When a long interval maps to a short one, even an interior point can
      // round to the excluded endpoint. Stay strictly inside this interval.
      seek[target] = time < end ? time : Math.max(a[target]/rates[target], end-end*Number.EPSILON)
    }
    return {
      cueId, id: tail ? null : parts[index].id,
      phase: holding ? 1 : fraction, holding, tail, seconds: seek,
      caption: tail ? ['', ''] : parts[index].text.map(s => s.trim()),
      transcript: [0,1].map(k => parts.slice(0,index+1).map(p => p.text[k]).join('').trim())
    }
  }
}
