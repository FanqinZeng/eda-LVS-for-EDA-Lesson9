// Browser and Node ES module. Supply small, acyclic, language-neutral JSON values.
const record = v => v !== null && typeof v === 'object' &&
  [null, Object.prototype].includes(Object.getPrototypeOf(v))

function copy(value) {
  if (value === null || ['string', 'boolean'].includes(typeof value) ||
      Number.isFinite(value)) return value
  if (Array.isArray(value)) return Object.freeze(Array.from(value, copy))
  if (!record(value)) throw new TypeError('Use plain JSON values and finite numbers')
  // Ignore object field order. Preserve array order for paths and directed pairs.
  return Object.freeze(Object.fromEntries(
    Object.keys(value).sort().map(k => [k, copy(value[k])])
  ))
}

const label = id => typeof id === 'string' && id.trim().length > 0
const keys = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])].sort()
const differs = (a, b) => JSON.stringify(a) !== JSON.stringify(b)

export function snapshot(inputs, rows) {
  if (!record(inputs) || !Array.isArray(rows)) throw new TypeError('Expect inputs object and rows array')
  const indexed = Object.create(null)
  for (const {id, verdict, evidence} of rows) {
    if (!label(id) || !label(verdict)) throw new TypeError('Need a stable id and verdict')
    if (Object.hasOwn(indexed, id)) throw new Error('Duplicate row: ' + id)
    indexed[id] = {verdict, evidence} // exclude captions, color and selection
  }
  return copy({inputs, rows:indexed})
}

export function compareEvidence(saved, current) {
  const a = saved.rows, b = current.rows
  const changedInputs = keys(saved.inputs, current.inputs).filter(id =>
    !Object.hasOwn(saved.inputs, id) || !Object.hasOwn(current.inputs, id) ||
    differs(saved.inputs[id], current.inputs[id]))
  const changes = {changedInputs, added:[], removed:[], changedVerdict:[], evidenceOnly:[]}
  for (const id of keys(a, b)) {
    if (!Object.hasOwn(a, id)) changes.added.push(id)
    else if (!Object.hasOwn(b, id)) changes.removed.push(id)
    else if (a[id].verdict !== b[id].verdict) changes.changedVerdict.push(id)
    else if (differs(a[id].evidence, b[id].evidence)) changes.evidenceOnly.push(id)
  }
  return changes
}

// Exact-set question. Pass [] only when the learner explicitly chose "none".
export function gradeSet(expected, answer) {
  if (answer == null) return {graded:false}
  const unique = ids => {
    if (!Array.isArray(ids) || !Array.from(ids).every(label) || new Set(ids).size !== ids.length)
      throw new TypeError('Expected unique string IDs')
    return new Set(ids)
  }
  const target = unique(expected), chosen = unique(answer)
  const missed = expected.filter(id => !chosen.has(id))
  const extra = answer.filter(id => !target.has(id))
  return {graded:true, pass:!missed.length && !extra.length, missed, extra}
}
