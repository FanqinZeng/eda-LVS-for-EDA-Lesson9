import assert from 'node:assert/strict'
import {clauseTrack} from './clauses.mjs'

const facts = [
  {id:'load', zh:'东侧有三条网。', en:'Three different nets need to cross the east channel. '},
  {id:'room', zh:'容量只有两条。', en:'Two tracks fit. '},
  {id:'overflow', zh:'溢出一条。', en:'One over capacity.'}
]
const zh = clauseTrack(facts,'zh')
assert.equal(zh.current().id, 'load')
assert.equal(zh.boundary(6).id, 'load')
const last = zh.boundary(7)
assert.equal(last.id, 'room')
// Naively applying the Chinese fraction to the longer English lead repeats the first fact.
assert.equal(clauseTrack(facts,'en').current(last.fraction).id, 'load')
assert.equal(zh.current(1).id, 'room')
for (const i of [-1, 7, 2, 11.5, NaN, undefined, zh.text.length])
  assert.equal(zh.boundary(i), null)
const en = clauseTrack(facts,'en',zh.current().id)
assert.equal(en.text, 'Two tracks fit. One over capacity.')
assert.equal(en.current().id,'room')
assert.equal(en.boundary(0).id,'room')
assert.equal(en.boundary(16).id,'overflow')
assert.equal(en.current().index, en.full.indexOf('One over'))
assert.equal(clauseTrack(facts,'zh',en.current().id).text, '溢出一条。')
assert.equal(clauseTrack(facts,'en','room').current(1).id,'overflow')
assert.throws(()=>clauseTrack(facts,'en','old'),RangeError)
assert.throws(()=>clauseTrack([facts[0],facts[0]],'zh'),TypeError)
assert.throws(()=>clauseTrack(facts,'fr'),TypeError)
assert.throws(()=>clauseTrack(facts,'zh').current(-1),RangeError)
const pair = clauseTrack([{id:'a',zh:'𝑥。'},{id:'b',zh:'下一步。'}],'zh')
assert.equal(pair.boundary(2).id,'a')
assert.equal(pair.boundary(3).id,'b')
console.log('PASS same fact across languages, resumed offsets, no timing, bad indices, stale ID, UTF-16')

// The bar has reached its estimate, but delivery of the last fact just began.
const slow = clauseTrack(facts,'zh')
const firstWord = slow.full.indexOf('溢出')
slow.boundary(firstWord)
const failed = slow.current(1)
assert.equal(failed.index, firstWord)
const retry = clauseTrack(facts,'zh',failed.id)
// No boundary before this error. Only 80 ms of this 1.5 s request elapsed.
const interrupted = retry.current(80/1500)
assert.equal(interrupted.index, firstWord)
assert.equal(interrupted.id, 'overflow')
assert.equal(clauseTrack(facts,'en',interrupted.id).text, 'One over capacity.')
assert.notEqual(retry.current(1).index, interrupted.index)
console.log('PASS slow final clause and a second failure before the first word of the retry')

// Serial gate delays. Both math letters occupy two UTF-16 units.
const path = [
  {id:'x', zh:'𝑥 的延迟是 1 纳秒。', en:'𝑥 takes 1 ns. '},
  {id:'y', zh:'𝑦 增加 2 纳秒。', en:'𝑦 adds 2 ns. '},
  {id:'sum', zh:'整条路径用时 3 纳秒。', en:'The path totals 3 ns.'}
]
const total = clauseTrack(path, 'en', 'sum')
assert.equal(total.start, 29)
assert.equal(total.full.length, 50)
const stamp = total.current(0)
assert.equal(Math.floor(stamp.fraction * total.full.length), 28) // broken inverse
const guide = clauseTrack(path, 'en')
assert.deepEqual(guide.current(stamp.fraction), stamp)
assert.equal(guide.current(0.5799999999999998).id, 'y')
assert.equal(guide.current(0.5800000000000001).id, 'sum')
// Multiplication can also round up to the next position just before its onset.
const digits = clauseTrack([{id:'ask',zh:'延迟几秒？'}, {id:'answer',zh:'三'}], 'zh')
assert.equal(digits.current(0.8333333333333333).id, 'ask')
assert.equal(digits.current(5/6).id, 'answer')

// Replay from a suffix, then translate, pause and restart before any word has arrived.
const longer = [{id:'intro', en:'Follow this path. ', zh:'沿着路径看。'}, ...path]
const suffix = clauseTrack(longer, 'en', 'x')
const point = suffix.current(29/50)
assert.equal(point.index, suffix.start + 29)
assert.equal(point.id, 'sum')
assert.deepEqual(suffix.atAbsolute(point.index), point)
assert.equal(suffix.current().id, 'x')  // lookups never forge a speech event
assert.deepEqual(suffix.boundary(29), point)
assert.deepEqual(suffix.current(1), point)
for (const i of [-1, 0, suffix.start - 1, 29.5, NaN, suffix.full.length])
  assert.throws(() => suffix.atAbsolute(i), RangeError)
const translation = clauseTrack(longer, 'zh', point.id)
assert.equal(translation.current(0).id, 'sum')
const again = clauseTrack(longer, 'en', translation.current(0).id)
assert.equal(again.text, 'The path totals 3 ns.')
assert.deepEqual(again.current(0), point)
console.log('PASS precise starts, earlier neighbor, UTF-16 suffix, integer lookup and immediate bilingual restart')
