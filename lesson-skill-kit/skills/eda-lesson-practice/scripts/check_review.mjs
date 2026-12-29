import assert from 'node:assert/strict'
import {gradeReview} from './review.mjs'

// Independent answer keys from references/evidence.md, comparing consecutive steps.
const exchange = {E:1, W:0, changed:[]}
const move = {E:0, W:1, changed:['E','W']}
const answer = {E:NaN, W:NaN, changed:null}
let key = exchange
function submit() {
  const counts = ['E','W'].map(id => ({id, expected:key[id], actual:answer[id]}))
  return gradeReview(counts, key.changed, answer.changed)
}
const correct = {graded:true, pass:true, issues:[]}
const incomplete = {graded:false}
const wrong = (...issues) => ({graded:true, pass:false, issues})
assert.deepEqual(submit(), incomplete)
Object.assign(answer, {E:1, W:0})
assert.deepEqual(submit(), incomplete)
answer.changed = []
assert.deepEqual(submit(), correct)
answer.changed = ['W']
assert.deepEqual(submit(), wrong({id:'W', kind:'extra'}))

key = move
Object.assign(answer, {E:0, W:1, changed:['W','E']})
assert.deepEqual(submit(), correct)
answer.changed = ['W']
const missed = {id:'E', kind:'missed'}
assert.deepEqual(submit(), wrong(missed))
answer.W = 0
const count = {id:'W', kind:'count', actual:0, expected:1}
assert.deepEqual(submit(), wrong(count, missed))
answer.changed = ['E','W']
assert.deepEqual(submit(), wrong(count))
for (const blank of [undefined, '', null, NaN, -1, 0.5]) {
  answer.E = blank
  assert.deepEqual(submit(), incomplete)
}
assert.throws(() => gradeReview([{id:'E', expected:NaN, actual:0}], [], []), TypeError)
console.log('PASS  重新提交、明确没有、漏选、多选、计数、两处错误、全对、未答与无效计数')
