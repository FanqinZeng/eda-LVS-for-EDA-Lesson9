// One instance per utterance. Keep the exact spelling and spaces passed to Web Speech.
// Each row covers the same fact in all languages. IDs are scoped to this input and step.
export function clauseTrack(rows, language, fromId = null) {
  if (!Array.isArray(rows) || !rows.length) throw new TypeError('Need at least one clause')
  const offsets = new Map()
  let full = ''
  for (const row of rows) {
    const words = row[language]
    if (typeof row.id !== 'string' || !row.id.trim() || offsets.has(row.id))
      throw new TypeError('Need a unique, nonempty clause ID')
    if (typeof words !== 'string' || !words.trim())
      throw new TypeError('Missing translation for ' + row.id)
    offsets.set(row.id, full.length)
    full += words
  }
  if (fromId !== null && !offsets.has(fromId))
    throw new RangeError('The requested clause is absent in this step')
  const start = fromId === null ? 0 : offsets.get(fromId)
  const text = full.slice(start)
  let last = -1
  function locate(index) {
    let id
    for (const [key, first] of offsets) {
      if (first > index) break
      id = key
    }
    return {id, index, fraction: index / full.length}
  }
  return {
    full, text, start,
    // Read a saved UTF-16 offset in this same full string. No event is consumed.
    atAbsolute(index) {
      if (!Number.isInteger(index) || index < start || index >= full.length)
        throw new RangeError('Position is outside this utterance')
      return locate(index)
    },
    boundary(index) {
      if (!Number.isInteger(index) || index <= last || index >= text.length) return null
      last = index
      return locate(start + index)
    },
    // If the engine supplies no boundaries, estimate from this utterance only.
    current(estimated = 0) {
      if (last >= 0) return locate(start + last)
      if (!Number.isFinite(estimated) || estimated < 0 || estimated > 1)
        throw new RangeError('Need a fraction from 0 to 1')
      // The boundary at i is i / n, inclusive. Multiplying back can round
      // either way (29/50 * 50 < 29). Never advance a genuine earlier value.
      const n = text.length
      let i = Math.min(n - 1, Math.floor(estimated * n))
      if (estimated < i / n) i--
      else if (i + 1 < n && estimated >= (i + 1) / n) i++
      return locate(start + i)
    }
  }
}
