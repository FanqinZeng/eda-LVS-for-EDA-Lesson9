/** Node 18+. Select matched pairs among known legal inputs, without solving the lesson. */
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'

const read = path => JSON.parse(readFileSync(path, 'utf8'))
const isName = x => typeof x === 'string' && x.trim() !== ''
const isObject = x => x && typeof x === 'object' && Object.getPrototypeOf(x) === Object.prototype
const scalar = x => typeof x === 'string' || typeof x === 'boolean'
  || (Number.isFinite(x) && (!Number.isInteger(x) || Number.isSafeInteger(x)))
function need(ok, message) {
  if (!ok) throw new TypeError(message)
}
function keys(obj, required, allowed = required) {
  need(isObject(obj) && required.every(k => Object.hasOwn(obj,k))
       && Object.keys(obj).every(k => allowed.includes(k)), 'Expected fields: ' + allowed.join(', '))
}
function list(items, name, allowed) {
  need(Array.isArray(items) && new Set(items).size === items.length
       && Array.from(items).every(k => isName(k) && (!allowed || allowed.includes(k))),
       name + ': use distinct known field names')
}
function *masks(fields, limit) {
  for (const a of fields) yield [a]
  if (limit === 2) {
    for (let i = 0; i < fields.length; ++i)
      for (const b of fields.slice(i+1)) yield [fields[i], b]
  }
}

// Hash the fixed fields, and use +/- 1 probes for selected grid axes.
// An exhaustive pass for one change precedes every pass for two changes.
function match(request, groups, fields, metrics) {
  keys(request,['from','to'],['from','to','same','unit','maxChanges'])
  const {from,to,same=[],unit=[],maxChanges=1} = request
  need(groups.has(from) && groups.has(to) && from !== to, 'Select two different declared labels')
  need(maxChanges === 1 || maxChanges === 2, 'maxChanges must be 1 or 2')
  list(same,'same',metrics)
  list(unit,'unit',fields)
  const left=groups.get(from), right=groups.get(to)
  const goal = {from,to,same,unit,maxChanges}
  for (const rows of [left,right]) for (const item of rows) {
    need(unit.every(k => Number.isSafeInteger(item.input[k])), item.id + ': unit axes require integers')
  }
  if (!left.length || !right.length) return {...goal, status:'missing-label'}
  for (const changing of masks(fields,maxChanges)) {
    const fixed=fields.filter(k => !changing.includes(k))
    const axes=changing.filter(k => unit.includes(k))
    const prefix = row => [...fixed.map(k => row.input[k]), ...same.map(k => row.metrics[k])]
    const index = new Map()
    for (const row of left) {
      const key = JSON.stringify([...prefix(row), ...axes.map(k => row.input[k])])
      if (!index.has(key)) index.set(key,row)
    }
    for (const b of right) {
      let probes = [prefix(b)]
      for (const axis of axes) {
        const v=b.input[axis]
        probes = probes.flatMap(p => [[...p,v-1],[...p,v+1]])
      }
      for (const probe of probes) {
        const a=index.get(JSON.stringify(probe))
        if (a) return {...goal,status:'found',changed:changing,before:a,after:b}
      }
    }
  }
  return {...goal,status:'no-pair'}
}

export function selectContrasts(spec) {
  keys(spec,['labels','pairs','cases'])
  const {labels,pairs,cases}=spec
  list(labels,'labels')
  need(labels.length > 0 && Array.isArray(cases) && cases.length>0, 'Supply labels and cases')
  need(Array.isArray(pairs) && pairs.length>0, 'Request at least one contrast')
  const groups=new Map(labels.map(key => [key,[]]))
  const inputs=new Set(), ids=new Set()
  let fields, metrics
  for (const row of cases) {
    keys(row,['id','input','label','metrics'])
    need(isName(row.id) && !ids.has(row.id), 'Missing or duplicate ID: '+row.id)
    ids.add(row.id)
    need(groups.has(row.label), row.id+': undeclared label')
    need(isObject(row.input) && isObject(row.metrics), row.id+': expected input and metrics')
    if (!fields) {
      fields=Object.keys(row.input).sort()
      metrics=Object.keys(row.metrics).sort()
      need(fields.length && [...fields,...metrics].every(isName), 'Supply a nonempty input and named fields')
    }
    keys(row.input,fields)
    keys(row.metrics,metrics)
    need([...Object.values(row.input), ...Object.values(row.metrics)].every(scalar),
         row.id+': use safe numbers, strings or booleans')
    const key=JSON.stringify(fields.map(k => row.input[k]))
    need(!inputs.has(key), row.id+': repeated input, check missing context or duplicates')
    inputs.add(key)
    groups.get(row.label).push(row)
  }
  for (const rows of groups.values()) rows.sort((a,b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0)
  const summary=labels.map(label=>{
    const rows=groups.get(label)
    return {label,count:rows.length,example:rows[0] ?? null}
  })
  const missing=summary.filter(s=>!s.count).map(s=>s.label)
  const contrasts=Array.from(pairs, req=>match(req,groups,fields,metrics))
  return {ok:!missing.length && contrasts.every(r=>r.status==='found'),
    total:cases.length,summary,missing,contrasts}
}

function check() {
  const sample=read(new URL('../assets/channels.json',import.meta.url))
  for (const row of sample.cases) {
    const {A,B,C}=row.input
    const upperLoad=2*A+B+C
    assert.deepEqual(row.metrics, {upperCount:A+B+C,upperLoad,lowerLoad:4-upperLoad})
    assert.equal(row.label,upperLoad>2?'upper':upperLoad<2?'lower':'fit')
  }
  const report=selectContrasts(sample)
  assert.equal(report.ok,true)
  assert.deepEqual(report.summary.map(g=>g.count),[2,3,3])
  const [one,two,third]=report.contrasts
  assert.equal(one.changed.length,1)
  assert.deepEqual(two.changed,['A','B'])
  assert.equal(two.before.metrics.upperCount,two.after.metrics.upperCount)
  assert.deepEqual(third.changed,['A','B'])
  assert.deepEqual(selectContrasts({...sample,cases:sample.cases.slice().reverse()}),report)
  const spread={...sample,pairs:[{...sample.pairs[0],unit:['A','B','C']}],
    cases:sample.cases.map(r=>({...r,input:{A:2*r.input.A,B:2*r.input.B,C:2*r.input.C}}))}
  assert.equal(selectContrasts(spread).contrasts[0].status,'no-pair')
  const blocked=selectContrasts({...sample,pairs:[{...sample.pairs[1],maxChanges:1}]})
  assert.equal(blocked.ok,false)
  assert.equal(blocked.contrasts[0].status,'no-pair')
  const short=selectContrasts({...sample,cases:sample.cases.filter(row=>row.label!=='upper')})
  assert.deepEqual(short.missing,['upper'])
  assert.equal(short.contrasts[0].status,'missing-label')
  assert.throws(()=>selectContrasts({...sample,cases:[...sample.cases,{...sample.cases[0],id:'repeat'}]}),/repeated input/)
  console.log('PASS totals, single change, held count, ordering, unit steps, missing group, blocked pair, duplicates')
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const arg=process.argv[2]
  try {
    if (arg==='--help') console.log('node scripts/select_contrasts.mjs FILE.json | --check\nExit 0: covered, 1: missing group or pair, 2: invalid input or failed check.')
    else if (arg==='--check') check()
    else {
      need(process.argv.length===3,'Supply one JSON file or --check')
      const report=selectContrasts(read(arg))
      console.log(JSON.stringify(report,null,2))
      process.exitCode=report.ok?0:1
    }
  } catch (e) {
    console.error(e.message)
    process.exitCode=2
  }
}
