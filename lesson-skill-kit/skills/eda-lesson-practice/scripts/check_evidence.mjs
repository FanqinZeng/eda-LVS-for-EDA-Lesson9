// Run from the skill directory with node scripts/check_evidence.mjs.
import assert from 'node:assert/strict'
import {snapshot, compareEvidence, gradeSet} from './evidence.mjs'

// Five nets, each using one track in one of two channels.
function routingRows(routes) {
  return ['E','W'].map(id => {
    const nets = Object.keys(routes).filter(net => routes[net] === id).sort()
    const capacity = 2
    const overflow = Math.max(0, nets.length - capacity)
    return {id, verdict:overflow ? 'overflow' : 'fits', evidence:{capacity, nets, overflow}}
  })
}

const routes = {a:'E', b:'E', c:'E', d:'W', e:'W'}
const first = snapshot(routes, routingRows(routes))
Object.assign(routes, {c:'W', e:'E'})
const swapped = snapshot(routes, routingRows(routes))
routes.b = 'W'
const moved = snapshot(routes, routingRows(routes))
const left = compareEvidence(first, swapped)
const right = compareEvidence(swapped, moved)

// Independent expectations, counted by hand in references/evidence.md.
assert.deepEqual(first.rows.E.evidence.nets, ['a','b','c'])
assert.deepEqual(swapped.rows.E.evidence.nets, ['a','b','e'])
assert.deepEqual(moved.rows.W.evidence.nets, ['b','c','d'])
assert.deepEqual([first, swapped, moved].map(s =>
  [s.rows.E.evidence.overflow, s.rows.W.evidence.overflow]), [[1,0], [1,0], [0,1]])
assert.deepEqual(left, {changedInputs:['c','e'], added:[], removed:[],
  changedVerdict:[], evidenceOnly:['E','W']})
assert.deepEqual(right, {changedInputs:['b'], added:[], removed:[],
  changedVerdict:['E','W'], evidenceOnly:[]})
assert.deepEqual(gradeSet(left.changedVerdict, null), {graded:false})
assert.deepEqual(gradeSet(right.changedVerdict, undefined), {graded:false})
assert.equal(gradeSet(left.changedVerdict, []).pass, true)
assert.equal(gradeSet(left.evidenceOnly, ['E','W']).pass, true)
assert.equal(gradeSet(right.changedVerdict, []).pass, false)
assert.equal(gradeSet(right.changedVerdict, ['W','E']).pass, true)
assert.deepEqual(gradeSet(right.changedVerdict, ['N','W']),
  {graded:true, pass:false, missed:['E'], extra:['N']})
console.log('PASS  a,b,c → a,b,e   | 溢出仍在 E，两条通道的依据都变了')
console.log('PASS  b → W            | 总溢出仍是 1，E 和 W 的判定互换')

// A row that was not sampled, a real zero, and a removed row are different.
const unmeasured = {id:'N', verdict:'unmeasured', evidence:null}
const empty = {id:'N', verdict:'fits', evidence:{used:0, capacity:2}}
const before = snapshot({}, [unmeasured])
const after = snapshot({}, [empty])
assert.deepEqual(compareEvidence(before, after).changedVerdict, ['N'])
assert.deepEqual(compareEvidence(after, snapshot({}, [])).removed, ['N'])
assert.deepEqual(compareEvidence(snapshot({}, []), before).added, ['N'])

const path = {id:'link', verdict:'fits', evidence:['S','T']}
const original = snapshot({}, [empty, path])
const renamed = snapshot({}, [path, {...empty, label:'北', evidence:{capacity:2, used:0}}])
assert.deepEqual(compareEvidence(original, renamed), {changedInputs:[], added:[], removed:[],
  changedVerdict:[], evidenceOnly:[]})
assert.throws(() => original.rows.link.evidence.reverse(), TypeError)
path.evidence.reverse()
assert.deepEqual(compareEvidence(original, snapshot({}, [path, empty])).evidenceOnly, ['link'])
assert.deepEqual(compareEvidence(snapshot({N:null}, []), snapshot({N:0, S:0}, [])).changedInputs, ['N','S'])
assert.throws(() => snapshot({}, [empty, empty]), /Duplicate row/)
assert.throws(() => snapshot({}, [{...empty, evidence:NaN}]), TypeError)
assert.throws(() => gradeSet(['N'], ['N','N']), TypeError)
console.log('PASS  未测、零、增删、换序、旧快照、漏选、多选、未提交、无变化')
