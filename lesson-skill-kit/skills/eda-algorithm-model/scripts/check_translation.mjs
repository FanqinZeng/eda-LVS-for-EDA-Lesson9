/** Verify a committed, rigid translation on an integer lattice. Node.js 18+.
 * Origins and expected checks come from an independent exercise or oracle.
 * Raw preview coordinates do not belong in this interface.
 */
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'

const edges = ['x0', 'y0', 'x1', 'y1']
const safe = Number.isSafeInteger
function need(ok, message) {
  if (!ok) throw new TypeError(message)
}
function records(obj, name) {
  need(obj !== null && typeof obj === 'object' && [null, Object.prototype].includes(Object.getPrototypeOf(obj)),
    name + ' must be an object')
  const pairs = Object.entries(obj)
  for (const [id] of pairs) need(id.trim(), name + ' requires nonblank IDs')
  return new Map(pairs)
}
function rects(rows, name) {
  need(Array.isArray(rows), name + ' must be an array')
  const out = new Map()
  for (const r of rows) {
    need(typeof r?.id === 'string' && r.id.trim() && !out.has(r.id), name + ' requires unique nonblank IDs')
    need(edges.every(k => Number.isFinite(r[k])), name + ': invalid coordinate on ' + r.id)
    out.set(r.id, r)
  }
  return out
}
function checks(obj, name) {
  const data = records(obj, name)
  for (const [id, value] of data) {
    need(value === null || ['string','boolean'].includes(typeof value) || Number.isFinite(value),
      name + ': expected a scalar for ' + id)
  }
  return data
}

export function checkTranslation({before, origins, after, expectedChecks, actualChecks}) {
  const initial = rects(before, 'before'), actual = rects(after, 'after')
  need(initial.size, 'before requires at least one rectangle')
  const next = records(origins, 'origins')
  for (const [id, point] of next) {
    need(initial.has(id), 'Unknown origin ID ' + id)
    need(Array.isArray(point) && point.length === 2 && safe(point[0]) && safe(point[1]),
      'Expected an integer pair for ' + id)
  }
  const wanted = checks(expectedChecks, 'expectedChecks'), seen = checks(actualChecks, 'actualChecks')
  need(wanted.size, 'Supply at least one independent check')
  const issues = []
  function note(kind, id, expected, observed) {
    issues.push({kind, id, expected, observed})
  }
  for (const [id, r] of initial) {
    const w = r.x1 - r.x0, h = r.y1 - r.y0
    const [x, y] = next.get(id) ?? [r.x0, r.y0]
    need(edges.every(k => safe(r[k])) && w > 0 && h > 0 && [w,h,x+w,y+h].every(safe),
      'Out of range or degenerate reference rectangle ' + id)
    const a = actual.get(id)
    if (!a) { note('missing', id, [x,y,x+w,y+h], null); continue }
    const values = edges.map(k => a[k])
    if (!values.every(safe)) note('grid', id, [x,y,x+w,y+h], values)
    if (a.x0 !== x || a.y0 !== y) note('origin', id, [x,y], [a.x0,a.y0])
    // Check endpoints too. Subtracting two floats can round back to an exact width.
    if (a.x1-a.x0 !== w || a.y1-a.y0 !== h)
      note('size', id, [w,h], [a.x1-a.x0,a.y1-a.y0])
    else if (a.x1 !== a.x0 + w || a.y1 !== a.y0 + h)
      note('endpoint', id, [a.x0+w,a.y0+h], [a.x1,a.y1])
  }
  for (const [id, r] of actual) if (!initial.has(id)) note('unexpected', id, null, edges.map(k => r[k]))
  for (const [id, value] of wanted) {
    if (!seen.has(id)) note('missing-check', id, value, undefined)
    else if (seen.get(id) !== value) note('check', id, value, seen.get(id))
  }
  for (const [id, value] of seen) if (!wanted.has(id)) note('unexpected-check', id, undefined, value)
  return {ok: issues.length === 0, issues}
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const file = process.argv[2]
  if (!file || file === '--help') {
    console.log('node scripts/check_translation.mjs <case.json | ->\nOne case or a nonempty array. Exit 0 pass, 1 mismatch, 2 invalid input.')
    if (!file) process.exitCode = 2
  } else {
    try {
      const value = JSON.parse(readFileSync(file === '-' ? 0 : file, 'utf8'))
      const rows = Array.isArray(value) ? value : [value]
      need(rows.length, 'Empty case list')
      const failures = []
      let expectedFields = 0
      for (const [index, row] of rows.entries()) {
        try {
          const result = checkTranslation(row)
          expectedFields += Object.keys(row.expectedChecks).length
          if (!result.ok) failures.push({index, issues:result.issues})
        } catch (e) { throw new TypeError('Case ' + index + ': ' + e.message) }
      }
      console.log(JSON.stringify({
        tested:rows.length, expectedFields, failed:failures.length, failures,
        scope:'Only the supplied checks are compared. Include individual object or pair results, even when totals agree.'
      }, null, 2))
      if (failures.length) process.exitCode = 1
    } catch (e) {
      console.error(e.message)
      process.exitCode = 2
    }
  }
}
