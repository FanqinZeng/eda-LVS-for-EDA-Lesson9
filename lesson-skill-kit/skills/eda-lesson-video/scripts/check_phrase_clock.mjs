// Synthetic times, no audio files. Run with node check_phrase_clock.mjs.
import assert from 'node:assert/strict'
import {createPhraseClock} from './phrase_clock.mjs'

// Two half-open wires [0,3) and [3,5). Remove the first before counting
// the second at x=3. Revealing "one" during the question spoils the exercise.
const rates = [44100, 48000]
const start = [54813,83451], wait = [80000,122255], reveal = [98923,131459]
const speechEnd = [183023,207459], stop = [190000,215000]
const ask = {id:'ask', start, audioEnd:wait, text:['同时几条？','How many at once? ']}
const count = {id:'count', start:reveal, audioEnd:speechEnd, text:['一条。','One.']}
const cue = {parts:[ask,count], speechEnd, stop}
const clock = createPhraseClock({rates,cues:{sweep:cue}})
const near = (x,y) => assert.ok(Math.abs(x-y)<1e-10, [x,y].join(' vs '))
let checks = 0
for (const k of [0,1]) {
  const dest = 1-k
  assert.equal(clock(k,(start[k]-1)/rates[k]), null)
  assert.equal(clock(k,stop[k]/rates[k]), null)
  for (const [a,b,id,holding] of [[start,wait,'ask',false], [wait,reveal,'ask',true],
      [reveal,speechEnd,'count',false], [speechEnd,stop,null,false]]) {
    for (const n of [a[k], a[k]+1, (a[k]+b[k])/2, b[k]-1]) {
      const view = clock(k,n/rates[k])
      assert.deepEqual([view.cueId,view.id,view.holding,view.tail], ['sweep',id,holding,id===null])
      assert.equal(view.transcript[1].includes('One.'), id!=='ask')
      assert.equal(view.caption[1], id==='ask'?'How many at once?':id?'One.':'')
      const p = (n-a[k])/(b[k]-a[k])
      near(view.phase,holding?1:p)
      near(view.seconds[dest]*rates[dest], a[dest]+p*(b[dest]-a[dest]))
      const back = clock(dest,view.seconds[dest])
      assert.deepEqual([back.id,back.holding],[id,holding])
      near(back.seconds[k], n/rates[k])
      checks++
    }
  }
}

// A numerical tolerance alone would pass both of these mistakes.
const split = 54813/44100 + 44110/44100
assert.ok(split < 98923/44100)
assert.equal(clock(0,split).holding,true)
const exact = clock(1,131459/48000).seconds[0]
assert.equal(exact,98923/44100)
assert.equal(clock(0,exact).id,'count')
assert.ok((183023/44100)*44100 < 183023)
assert.equal(clock(0,183023/44100).tail,true)

// A browser may quantize currentTime even after completing a seek. The
// lower bound applies only to that run. Seeking backward must remain possible.
const reported = Math.floor(exact*1e6)/1e6
assert.equal(clock(0,reported).holding,true)
assert.equal(clock(0,reported,exact).id,'count')
assert.equal(clock(0,90000/44100).holding,true)

// A manually cut opening starts at time zero. No prior request is retained.
const intro = {parts:[{id:'whole',start:[0,0],text:['扫描','Sweep']}], speechEnd:rates,stop:rates}
const replay = createPhraseClock({rates,cues:{sweep:cue,intro}})
assert.equal(replay(0,reported,exact).id,'count')
assert.equal(replay(0,0,0).cueId,'intro')
assert.equal(replay(1,0).seconds[0],0)
assert.equal(replay(1,1),null)  // gap between the opening and the question
assert.equal(replay(1,1.5,reveal[1]/rates[1]).id,'count')
assert.equal(replay(1,start[1]/rates[1]).id,'ask')

// Track 1 ends its question at the answer and has no tail.
const short = createPhraseClock({rates, cues:{sweep:{...cue,
  parts:[{...ask,audioEnd:[wait[0],reveal[1]]},count], stop:[stop[0],speechEnd[1]]}}})
assert.equal(short(0,90000/44100).seconds[1],null)
assert.equal(short(0,184000/44100).seconds[1],null)
assert.equal(short(1,131458/48000).holding,false)
console.log(checks,'paired positions, two rounding counterexamples, seek read-back and missing pauses PASS')
