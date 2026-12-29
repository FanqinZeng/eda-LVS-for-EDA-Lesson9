// Course 107 · module04-01-lvs-engine. Embed the exact fixture so that offline
// rendering, playback and testing all use the same source without a fetch.
export const meta = {
  kicker: 'LVS   /   09',
  title: ['网名能对上，接线就正确吗？', 'Do matching net names prove the wiring?'],
  intro: ['沿着一只晶体管的栅极追到原理图，再让 LVS 引擎核对全部六个引脚。', 'Trace one transistor gate to the schematic, then have the LVS engine check all six pins.'],
  hint: ['点击任一引脚切换网络，或把亮点横拖到目标列。试把 X0.G 从 net_a 移到 net_y。', 'Click a pin to cycle nets, or drag its dot across the columns. Try moving X0.G from net_a to net_y.'],
  source: 'https://github.com/yongfu-li/eda-learning/blob/003bcd49e3794e6cfd2680181cdbd347d673ad07/courses/learn_lvs/module04-01-lvs-engine/README.md'
}
const tiny =
{
  "schematic": {
    "ports": { "a": "input", "y": "output", "vdd": "power", "vss": "ground" },
    "devices": [
      { "id": "mn1", "type": "nmos", "pins": { "G": "a", "D": "y", "S": "vss" } },
      { "id": "mp1", "type": "pmos", "pins": { "G": "a", "D": "y", "S": "vdd" } }
    ]
  },
  "layout": {
    "layers": ["DIFF", "POLY", "M1", "NPLUS", "PPLUS"],
    "shapes": [
      { "id": "ndiff", "layer": "DIFF", "x0": 2, "y0": 2, "x1": 10, "y1": 6 },
      { "id": "pdiff", "layer": "DIFF", "x0": 2, "y0": 10, "x1": 10, "y1": 14 },
      { "id": "poly", "layer": "POLY", "x0": 5, "y0": 1, "x1": 7, "y1": 15 },
      { "id": "nplus", "layer": "NPLUS", "x0": 2, "y0": 2, "x1": 10, "y1": 6 },
      { "id": "pplus", "layer": "PPLUS", "x0": 2, "y0": 10, "x1": 10, "y1": 14 },
      { "id": "m1_a", "layer": "M1", "x0": 5, "y0": 7, "x1": 7, "y1": 9 },
      { "id": "m1_y", "layer": "M1", "x0": 8, "y0": 4, "x1": 14, "y1": 12 },
      { "id": "m1_vss", "layer": "M1", "x0": 0, "y0": 2, "x1": 3, "y1": 6 },
      { "id": "m1_vdd", "layer": "M1", "x0": 0, "y0": 10, "x1": 3, "y1": 14 }
    ],
    "devices": [
      { "id": "X0", "type": "nmos", "pins": { "G": "net_a", "D": "net_y", "S": "net_vss" }, "from_shapes": ["ndiff", "poly", "nplus"] },
      { "id": "X1", "type": "pmos", "pins": { "G": "net_a", "D": "net_y", "S": "net_vdd" }, "from_shapes": ["pdiff", "poly", "pplus"] }
    ],
    "nets": {
      "net_a": { "shapes": ["poly", "m1_a"], "port": "a" },
      "net_y": { "shapes": ["m1_y"], "port": "y" },
      "net_vss": { "shapes": ["m1_vss", "ndiff"], "port": "vss" },
      "net_vdd": { "shapes": ["m1_vdd", "pdiff"], "port": "vdd" }
    }
  },
  "binding": {
    "devices": { "X0": "mn1", "X1": "mp1" },
    "nets": { "net_a": "a", "net_y": "y", "net_vss": "vss", "net_vdd": "vdd" }
  }
}


const copy = v => JSON.parse(JSON.stringify(v))
const ids = obj => Object.keys(obj).sort()
const entries = obj => ids(obj).map(key => [key, obj[key]])
const unique = arr => [...new Set(arr)].sort()
const lookup = devices => Object.fromEntries(devices.map(dev => [dev.id,dev]))
const columns = Object.keys(tiny.layout.nets)
const names = {G:['栅极','gate'], D:['漏极','drain'], S:['源极','source']}
const rowKeys = tiny.layout.devices.flatMap(dev => Object.keys(names).map(pin => dev.id+'.'+pin))
const pivot = 'X0.G'
const columnStep = 86
const columnX = net => 217 + columnStep * columns.indexOf(net)
const pinY = key => 126 + 44 * rowKeys.indexOf(key) + (key.startsWith('X1.') ? 18 : 0)
const clamp = (v,lo=0,hi=1) => Math.min(hi,Math.max(lo,v))
const ease = x => { x=clamp(x); return x*x*(3-2*x) }
const phase = (t,start,end) => ease((t-start)/(end-start))
export function initial() { return {...copy(tiny), revision:0, change:null} }

// Follow common/solvers.py, including the distinction between a matched net
// name and a correctly wired pin. Compute from the supplied state each time.
function graph(side, nets) {
  const edges = side.devices.flatMap(d => entries(d.pins).map(([pin,net]) => ({
    device:d.id,pin,net,type:d.type
  })))
  return {
    devices:side.devices.map(d=>d.id), types:Object.fromEntries(side.devices.map(d=>[d.id,d.type])),
    nets, edges, device_count:side.devices.length, net_count:nets.length, edge_count:edges.length,
    ...(side.ports ? {ports:copy(side.ports),port_count:ids(side.ports).length} : {})
  }
}
export function solve(s) {
  const sch = s.schematic, lay = s.layout
  const S = lookup(sch.devices), D = lookup(lay.devices)
  const schematic = graph(sch,unique([...ids(sch.ports), ...sch.devices.flatMap(d=>Object.values(d.pins))]))
  const layout = graph(lay,ids(lay.nets))
  const by_type = {}
  for (const d of lay.devices) (by_type[d.type] ??= []).push(d.id)
  const recognize = {
    devices:copy(lay.devices),count:lay.devices.length,by_type,
    nmos:by_type.nmos?.length||0,pmos:by_type.pmos?.length||0,shape_count:lay.shapes.length
  }
  const nets = entries(lay.nets).map(([id,n])=>({id,shapes:[...n.shapes],port:n.port,shape_count:n.shapes.length}))
  const extract = {nets,count:nets.length,ids:nets.map(n=>n.id)}
  const binding = {...copy(s.binding),device_pairs:entries(s.binding.devices),net_pairs:entries(s.binding.nets),
    device_count:ids(s.binding.devices).length,net_count:ids(s.binding.nets).length}
  const match = {matched:[],mismatches:[],count:0,mismatch_count:0}
  const mismatches = [], pins = [], matched = new Set()
  for (const [device,sid] of binding.device_pairs) {
    const d=D[device], ref=S[sid]
    const ok = d.type===ref.type
    match[ok?'matched':'mismatches'].push({layout:device,schematic:sid,type:d.type,ok})
    if (!ok) {
      mismatches.push({kind:'device_type', layout:device, schematic:sid})
      continue
    }
    for (const pin of unique([...ids(d.pins),...ids(ref.pins)])) {
      const net=d.pins[pin], expected=ref.pins[pin], mapped=binding.nets[net]??null
      const missing=net==null||expected==null
      const good=!missing && mapped===expected
      pins.push({id:device+'.'+pin,device,sid,pin,net,mapped,expected,ok:good})
      if (missing) mismatches.push({kind:'pin_missing',device,pin})
      else if (!good) mismatches.push({kind:'net_mismatch',device,pin,layout_net:net,expected,mapped})
      else matched.add(net)
    }
  }
  match.count=match.matched.length
  match.mismatch_count=match.mismatches.length
  for (const [ln,sn] of binding.net_pairs) {
    if (layout.nets.includes(ln) && schematic.nets.includes(sn)) matched.add(ln)
  }
  const compare = {mismatches,mismatch_count:mismatches.length,matched_nets:[...matched].sort(),
    matched_net_count:matched.size,matched_devices:match.count,ok:mismatches.length===0}
  // lvs_engine reads nine numeric targets from GOLDENS. Its tenth condition
  // is compare.ok itself. It does not compare against GOLDENS.engine_ok.
  const checks = [
    [schematic.device_count,2],[schematic.net_count,4],[recognize.count,2],
    [recognize.nmos,1],[recognize.pmos,1],[extract.count,4],[match.count,2],
    [compare.matched_net_count,4],[compare.mismatch_count,0],[compare.ok,true]
  ]
  return {schematic,recognize,extract,layout,binding,match,compare,pins,checks,
    ok:checks.every(([actual,golden])=>actual===golden)}
}
function readPin(s,key) {
  const [device,pin]=key.split('.')
  return s.layout.devices.find(d=>d.id===device).pins[pin]
}
function setPin(s,key,net) {
  const [device,pin]=key.split('.')
  const next=copy(s)
  next.layout.devices.find(d=>d.id===device).pins[pin]=net
  return next
}
const isDemo = s => !s.revision && rowKeys.every(k=>readPin(s,k)===readPin(tiny,k))
// Resolve the frame before taking edits. A click halfway through a demo must
// keep every other pin exactly where it appears, including a staged fault.
const badGateFrames=new Set(['faultTrace','faultCount'])
const gateKeys=['X0.G','X1.G']
const sourceKeys=['X0.S','X1.S']
// The canonical recording drives drawing AND input. Standalone previews
// with no track use one equal interval per line, never guessed speech cuts.
const restoreBeats=[
  {id:'ask',text:['先猜，修好一脚能过几项？','Predict the score after one repair. '],pauseMs:1000},
  {id:'ground',text:['上方源极接地。','Ground the upper source. ']},
  {id:'counts',text:['地线两脚，电源零脚。','Two pins on ground, none on power. ']},
  {id:'partial',text:['仍错一脚，末两项失败，过八项。','One error remains. The last two checks fail, so eight pass. ']},
  {id:'power',text:['下方源极接回电源。','Return the lower source to power. ']},
  {id:'final',text:['差异清零，十项全过。','Zero errors. All ten pass.']}
]
let repairTake=t=>previewBeat(restoreBeats,t)
export function bindTrialClock(track,locate){
  const cue=track.cues.find(q=>q.cueId==='restorePair'&&q.recordedParts)
  repairTake=cue?t=>locate(cue,t):t=>previewBeat(restoreBeats,t)
}
function movePins(s, keys, start, end, t, begin=.18, commit=.43) {
  const k=phase(t,begin,commit)
  let next=s
  const positions={}
  keys.forEach((key,i)=>{
    next=setPin(next,key,k===1?end[i]:start[i])
    positions[key]=columnX(start[i])+(columnX(end[i])-columnX(start[i]))*k
  })
  if(k>0&&k<1)next.preview={key:keys[0],x:positions[keys[0]],positions}
  return next
}
export function frameInput(s,id,t,position) {
  if (!isDemo(s)) return s
  if (badGateFrames.has(id)) return setPin(s,pivot,'net_y')
  if (id==='fault') return movePins(s,[pivot],['net_a'],['net_y'],t)
  if (id==='faultReport'||id==='faultGolden') {
    // Swap the two destinations atomically. Their common target is still a.
    return movePins(s,gateKeys,['net_y','net_a'],['net_a','net_y'],id==='faultReport'?t:1)
  }
  if (id==='repair') return movePins(s,[gateKeys[1]],['net_y'],['net_a'],t)
  if (['swap','swapProof','restorePair'].includes(id)) {
    const original=sourceKeys.map(k=>readPin(s,k)), exchanged=[...original].reverse()
    if(id!=='restorePair')return movePins(s,sourceKeys,original,exchanged,id==='swap'?t:1)
    // The two repairs commit separately. A learner may take over with exactly
    // one source fixed, even while the other dot is still moving.
    const crossed=movePins(s,sourceKeys,original,exchanged,1)
    const beat=position??repairTake(t)
    if(beat.id==='ask')return crossed
    // Until the following line begins the dot is a preview. This matters
    // at the last subframe and if a line is held while switching languages.
    const moving=Math.min(beat.phase,1-1e-6)
    if(beat.id==='ground')return movePins(crossed,[sourceKeys[0]],[exchanged[0]],[original[0]],moving,0,1)
    const first=setPin(crossed,sourceKeys[0],original[0])
    if(beat.id==='power')return movePins(first,[sourceKeys[1]],[exchanged[1]],[original[1]],moving,0,1)
    return beat.id==='final'?setPin(first,sourceKeys[1],original[1]):first
  }
  return s
}
// The moving dot is a preview until it reaches the new column. Export the
// discrete edges currently used by the engine, never a half-connected wire.
export function labSnapshot(s,id,t) {
  const next=copy(frameInput(s,id,clamp(t)))
  delete next.preview
  next.revision=Math.max(1,next.revision||0)
  if(!next.change){
    const pin=tracedPin(solve(next),next,id,!isDemo(s))
    next.change={key:pin.id,before:pin.net,after:pin.net,scene:id}
  }
  return next
}
export function interact(s,id,t,target,dx,dy,commit) {
  if (!rowKeys.includes(target)) return copy(s)
  const frame=frameInput(s,id,t)
  const before=readPin(frame,target)
  const start=frame.preview?.positions?.[target] ?? columnX(before)
  const x=clamp(start+dx,columnX(columns[0]),columnX(columns.at(-1)))
  const click=commit && Math.hypot(dx,dy)<5
  const idx=click ? (columns.indexOf(before)+1)%columns.length : Math.round((x-columnX(columns[0]))/columnStep)
  const after=columns[idx]
  const next=setPin(frame,target,after)
  delete next.preview
  next.change={key:target,before,after,scene:id}
  next.revision=s.revision+1
  // A new drag starts from the visible pins, never the preceding edit.
  // The player also supplies the complete entry wiring for lab submissions.
  delete next.priorLayout
  if (!commit) {
    next.preview={key:target,x}
    next.priorLayout=copy(frame.layout)
  }
  return next
}
function focused(r,s) {
  return r.pins.find(p=>p.id===s.change?.key) || r.pins.find(p=>!p.ok) || r.pins.find(p=>p.id===pivot)
}
function issue(r,s) {
  const p=focused(r,s)
  return !p.ok ? p : r.pins.find(q=>!q.ok) || p
}
function tracedPin(r,s,id,edited) {
  // Once X1.G is repaired there is no first error. Keep tracing the same pin.
  if(id==='repair'&&!edited)return r.pins.find(p=>p.id===gateKeys[1])
  return ['repair','faultTrace'].includes(id)?issue(r,s):focused(r,s)
}
function spoken(pin,L) {
  return L ? `the ${names[pin.pin][1]} of X ${pin.device[1]}` : `X ${pin.device[1]} 的${names[pin.pin][0]}`
}
function netName(v,L) {
  return ({a:['输入 A','input A'],y:['输出 Y','output Y'],vss:['地线','ground'],vdd:['电源','power']})[v]?.[L] ?? v
}
// Count incident edges on each side independently. A net name may match
// even if no pin reaches it, so the matched-net count cannot supply these.
function columnCounts(r) {
  return columns.map(net=>{
    const name=r.binding.nets[net]
    const actual=r.layout.edges.filter(edge=>edge.net===net).length
    const target=r.schematic.edges.filter(edge=>edge.net===name).length
    return {name,actual,target}
  })
}
// A proposed fix changes one pin on a private copy. Run the whole engine
// again because a smaller error list can still fail exactly the same checks.
function repairPlan(s,r) {
  const demo=isDemo(s)
  let candidate=demo?frameInput(s,'swap',1):s
  if(demo)r=solve(candidate)
  const row=(pin=null)=>({
    pin,errors:r.compare.mismatch_count,ok:r.compare.ok,
    counts:columnCounts(r),
    passed:r.checks.filter(([v,g])=>v===g).length
  })
  const rows=[row()]
  while(rows.length<3 && r.compare.mismatch_count){
    const pin=issue(r,candidate)
    const net=columns.find(k=>r.binding.nets[k]===pin.expected)
    if(pin.ok || !net)break
    candidate=setPin(candidate,pin.id,net)
    r=solve(candidate)
    rows.push(row(pin))
  }
  return rows.map(step=>({...step,off:step.counts.filter(v=>v.actual!==v.target)}))
}
function questions(list, editedPin, sources, gates) {
  const ask=(id,ask,choices,correct,note)=>{list.find(cue=>cue.id===id).quiz={ask,choices,correct,note}}
  ask('ready',['类型都相同，下一步还要查什么？','Device types agree. What is still missing?'],
    [['再数一次图形','Count the shapes again'],['逐脚核对映射后的网络','Compare the mapped net of every pin'],['只比较端口数','Compare only the port counts']],1,
    ['同一种管子的栅极也可能接到另一个网络。只有沿引脚追到目标，才能确认这一脚接对。','A transistor of the right type can still have its gate on the wrong net. Trace each pin to its target.'])
  const mismatch=gates.map(p=>!p.ok)
  const answer=mismatch[0]?(mismatch[1]?2:0):(mismatch[1]?1:3)
  const proof=gates.map(p=>p.id+'  '+p.mapped+(p.ok?' = ':' ≠ ')+p.expected).join(' · ')
  ask('faultReport',['只看两个栅极，差异表里应该记录谁？','Looking only at the gates, which belong in the error report?'],
    [['只有 X0.G','X0.G only'],['只有 X1.G','X1.G only'],['两个都记录','Both gates'],['两个都不记','Neither gate']],answer,
    ['实际映射与应接网络逐脚比较。'+proof+'。只记录不相等的行。',
     'Compare the mapped and expected nets. '+proof+'. Record only the unequal pairs.'])
  if(editedPin){
    const p=editedPin
    // Distinguish the observed destination from the intended one. Both names
    // come from the current pin comparison, even after the wiring is repaired.
    const ports=['a','y','vss','vdd']
    const choices=ports.map(k=>[k+' · '+netName(k,0),k+' · '+netName(k,1)])
    const path=p.id+' → '+p.net+' → '+p.mapped
    const reference=p.sid+'.'+p.pin+' → '+p.expected
    ask('fault',[
      `按你的接线，${p.id} 所连的 ${p.net} 映射成哪个原理图网名？`,
      `In your wiring, ${p.id} reaches ${p.net}. Which schematic net does it map to?`],
      choices,ports.indexOf(p.mapped),[
        `实际路径为 ${path}。原理图要求 ${reference}。${p.ok?'两者相同，这一脚通过。':'两者不同，这一脚记一处差异。'}`,
        `Your path is ${path}. The target is ${reference}. ${p.ok?'This pin matches.':'This pin adds one mismatch.'}`])
    const n=sources.filter(v=>!v.ok).length
    const proof=sources.map(v=>v.id+'  '+v.mapped+(v.ok?' = ':' ≠ ')+v.expected).join(' · ')
    ask('swap',['只看你当前的两个源极，有几处接线不符？','In your wiring, how many of the two source pins differ?'],
      [['0 处','0'],['1 处','1'],['2 处','2']],n,[
        `逐个对比实际值与目标。\n${proof}。源极共 ${n} 处差异，栅极和漏极不计入本题。`,
        `Actual versus expected. ${proof}. Source differences total ${n}. Gates and drains do not count here.`])
    return
  }
  ask('fault',['只把 X0.G 改接 net_y，网络匹配数和差异数分别是多少？','Move only X0.G to net_y. How many matched nets and differences?'],
    [['3 条网络，1 处差异','3 nets, 1 difference'],['4 条网络，0 处差异','4 nets, no differences'],['4 条网络，1 处差异','4 nets, 1 difference']],2,
    ['四个绑定仍有效。X0.G 映射到 y，目标却是 a，产生一处差异。','All four bindings still exist. X0.G maps to y instead of a, so one pin differs.'])
  ask('swap',['交换两只管子的源极，六个引脚里有几处差异？','After swapping both sources, how many of the six pins differ?'],
    [['2 处','2'],['1 处','1'],['0 处','0']],0,
    ['X0.S 应接地却接了电源，X1.S 应接电源却接了地。两条边分别计错。','X0.S needs ground but reaches power. X1.S needs power but reaches ground. Count both edges.'])
}

// The reference is fixed across edits. A live comparison follows the selected
// layout pin, while the initial recording introduces the targets in pairs.
const schematicBeats=[
  {id:'gate',text:['看原理图，两只管子的栅极都接输入。','In the schematic, both gates share the input. ']},
  {id:'drain',text:['两个漏极都接输出。','Both drains share the output. ']},
  {id:'ask',pauseMs:1000,text:['猜一猜，两个源极也接同一条网吗？','Do the sources also share a net? ']},
  {id:'ground',text:['上管的源极接地。','The upper source goes to ground. ']},
  {id:'power',text:['下管的源极接电源。','The lower source goes to power. ']},
  {id:'compare',text:['这六个目标，留给版图逐脚核对。','Check each layout pin against its own target.']}
]
function schematicFacts(p,n) {
  return [
    {id:'goal',zh:`按原理图，${spoken(p,0)}应接${netName(p.expected,0)}。`,
      en:`The schematic calls for ${netName(p.expected,1)} at ${spoken(p,1)}. `},
    {id:'actual',zh:`你的版图把它接到了${netName(p.mapped,0)}。`,
      en:`In your layout it connects to ${netName(p.mapped,1)}. `},
    {id:'verdict',zh:(p.ok?'这个引脚接对了。':'这个引脚接错了。')+`六个引脚共有 ${n} 处差异。`,
      en:(p.ok?'This pin matches. ':'This pin differs. ')+`${n} of the six pins ${n===1?'differs':'differ'}.`}
  ]
}

// The what-if is a calculation on a private copy. The editable board and
// the next engine checks retain the original wires until a learner acts.
const netFillBeats=[
  {id:'move',text:['假设上管源极改接电源。','Suppose we move the upper source from ground to power. ']},
  {id:'ask',pauseMs:1000,text:['地线没了引脚，还算匹配吗？','Does ground still count with no pins on it? ']},
  {id:'pins',text:['五个引脚接对。同名算一次，剩三条网。','Five pins match. They use only three distinct nets. ']},
  {id:'bind',text:['绑定表两端都有地线，补回一条。','Both names for ground still exist. The binding adds it back. ']},
  {id:'verdict',text:['三加一，仍是四条。源极却接错了。','Three plus one gives four nets. The source error still stands.']}
]
function netBreakdown(r) {
  const passed=r.pins.filter(p=>p.ok)
  const nets=columns.filter(net=>passed.some(p=>p.net===net))
  // Match the reference ordering of operations. A bad pin need not remove
  // its target from the first set if a different pin already reached it.
  const added=columns.filter(net=>!nets.includes(net)&&r.compare.matched_nets.includes(net))
  return {good:passed.length,nets,added,total:r.compare.matched_net_count,wrong:r.compare.mismatch_count}
}
function netFacts(r) {
  const {good,nets,added,total,wrong}=netBreakdown(r)
  const size=nets.length,n=added.length,first=r.binding.nets[added[0]]
  return [
    {id:'pins',zh:`${good} 个引脚接对，涉及 ${size} 条网。`,
      en:`${good} correct ${good===1?'pin uses':'pins use'} ${size} distinct ${size===1?'net':'nets'}. `},
    {id:'bind',zh:n?`查绑定表，补回${netName(first,0)}${n>1?'等 '+n+' 条网':''}。`:'绑定表里没有新网要补。',
      en:n?(n===1?`The binding adds back ${netName(first,1)}. `:`The bindings add ${n} nets, including ${netName(first,1)}. `):
        'The bindings add no new nets. '},
    {id:'verdict',zh:`${size} 加 ${n} 是 ${total}，`+(wrong?`还有 ${wrong} 处错接。`:'引脚全部接对。'),
      en:`${size} plus ${n} gives ${total} nets. `+(wrong?`${wrong} ${wrong===1?'pin is':'pins are'} still wrong.`:'All pins match.')}
  ]
}

const swapBeats=[
  {id:'pins',text:['两个源极都接反了。','Both sources are reversed. ']},
  {id:'counts',text:['四列脚数却全对。','Yet every column count agrees. ']},
  {id:'guess',pauseMs:1000,text:['多错一个引脚，得分会从八降到七吗？','With one more wrong pin, does the score drop from eight to seven? ']},
  {id:'score',text:['错一个栅极或两个源极，差异都不为零，两次都过八项。','One wrong gate or two wrong sources. Both have a nonzero error count, so both pass just eight checks.']}
]
// In the film, recall the single gate error. In the lab, compare only
// against a known prior wiring. A batch edit cannot be undone one dot at a time.
function beforeTally(s) {
  if(isDemo(s))return solve(frameInput(s,'faultGolden',1))
  if(s.priorLayout){
    const entry={...s,layout:s.priorLayout}
    return rowKeys.some(key=>readPin(entry,key)!==readPin(s,key))?solve(entry):null
  }
  const edit=s.change
  if(!edit||edit.movedCount>1||edit.before===edit.after||!columns.includes(edit.before))return null
  return solve(setPin(s,edit.key,edit.before))
}
const checksPassed=(r,end=r.checks.length)=>r.checks.slice(0,end).filter(([actual,target])=>actual===target).length
function swapFacts(s,r,sErrors) {
  const firstOff=columnCounts(r).find(col=>col.actual!==col.target)
  const n=r.compare.mismatch_count, passed=checksPassed(r)
  const prior=beforeTally(s), was=prior?.compare.mismatch_count
  const equal=prior && checksPassed(prior)===passed
  // Equal totals can hide either a new offending pin or a move between
  // two wrong nets on one pin. Name a specific witness for the listener.
  let witness=null
  if(prior && was===n && n){
    const wasById=new Map(prior.pins.map(pin=>[pin.id,pin]))
    const fixed=r.pins.find(p=>p.ok&&!wasById.get(p.id).ok)
    const added=r.pins.find(p=>!p.ok&&wasById.get(p.id).ok)
    const changed=r.pins.find(p=>!p.ok&&wasById.get(p.id).mapped!==p.mapped)
    if(fixed&&added)witness=[
      spoken(fixed,0)+'已修好，'+spoken(added,0)+'新接错。',
      'You fixed '+spoken(fixed,1)+', but now '+spoken(added,1)+' is wrong. ']
    else if(changed){
      const from=wasById.get(changed.id).mapped
      const name=n=>netName(n,0).split(' ')[0]
      witness=[
        spoken(changed,0)+'从'+name(from)+'改接'+name(changed.mapped)+'，应接'+name(changed.expected)+'。',
        'You moved '+spoken(changed,1)+' from '+netName(from,1)+' to '+netName(changed.mapped,1)+'. It needs '+netName(changed.expected,1)+'. ']
    }
  }
  return [
    {id:'pins',zh:witness?`源极错${sErrors}脚，共错${n}脚。`:`两个源极中有 ${sErrors} 处差异，全部引脚共有 ${n} 处差异。`,en:`Source differences total ${sErrors}. Across all pins the total is ${n}. `},
    {id:'counts',zh:firstOff?netName(firstOff.name,0)+'这一列应接 '+firstOff.target+' 脚，实际接了 '+firstOff.actual+' 脚。':'各列数量都符合原理图。',
      en:firstOff?'The '+netName(firstOff.name,1)+' column needs '+firstOff.target+(firstOff.target===1?' pin':' pins')+' but has '+firstOff.actual+'. ':'All four counts agree. '},
    {id:'score',zh:witness?witness[0]+`两次都通过${passed}项。`:prior?`改前错了${was}脚，${equal?'两次都':'现在'}通过${passed}项。`:(n?'最后两项都失败。':'十项全过。'),
      en:witness?witness[1]+`Both pass ${passed} checks.`:prior?`Earlier, ${was} ${was===1?'pin was':'pins were'} wrong. ${equal?'Both pass':'You now pass'} ${passed} checks.`:(n?'The last two checks fail.':'All checks pass.')}
  ]
}

export function cues(s) {
  const r=solve(s), c=r.compare, p=focused(r,s), q=issue(r,s), demo=isDemo(s)
  const n=c.mismatch_count, list=[]
  let section=['你的接线','Your wiring']
  const add=(id,zh,en,zhtext,entext,pauseMs=420)=>list.push({id,section,title:[zh,en],text:[zhtext,entext],pauseMs})
  const rec=(obj,L=0)=>L?`${obj.id} maps to ${netName(obj.mapped,1)}`:`${spoken(obj,0)}接到${netName(obj.mapped,0)}`
  const sourcePins=r.pins.filter(v=>v.pin==='S')
  const sErrors=sourcePins.filter(v=>!v.ok).length
  const correctNets=new Set(r.pins.filter(v=>v.ok).map(v=>v.net))
  const count=correctNets.size
  if(s.change) {
    const old=s.binding.nets[s.change.before], moved=s.change.before!==s.change.after
    const batch=s.change.movedCount
    const facts=[]
    if(batch>1)facts.push({id:'batch',zh:'这次改了 '+batch+' 个引脚。',en:'You changed '+batch+' pins. '},
      {id:'focus',zh:'先看这一处。',en:'Let’s trace one. '})
    facts.push({id:'move',
      zh:spoken(p,0)+(moved?'从'+netName(old,0)+'改接到':'仍接')+netName(p.mapped,0)+'。',
      en:'You '+(moved?'moved':'kept')+' '+spoken(p,1)+' '+(moved?'from '+netName(old,1)+' to':'on')+' '+netName(p.mapped,1)+'. '},
      {id:'expect',zh:p.ok?'这个引脚符合原理图。':'原理图要求接'+netName(p.expected,0)+'。',
       en:p.ok?'This pin matches. ':'It should connect to '+netName(p.expected,1)+'. '},
      {id:'diff',zh:n?'现在有'+n+'处差异。':'全部引脚都接对了。',en:n+' pin '+(n===1?'differs.':'differences remain.')})
    add('feedback','你的改动','Your edit',facts.map(f=>f.zh).join(''),facts.map(f=>f.en).join(''))
    list.at(-1).facts=facts
  }
  section=['从原理图建图','Schematic graph']
  add('predict','数目相同就够了吗？','Do the counts prove it?',
    '左边每个亮点代表一处连接。两只晶体管，四条网络。光看数量，能判断线接对了吗？',
    'Each dot marks a connection. Two transistors and four nets. Are those counts enough to verify the wiring?',1650)
  add('purpose','设计意图和实际接线','Intent and implementation',
    '原理图给出目标。逐项对照版图的实际接线。',
    'Read the intended connections from the schematic. Compare them with the actual layout wiring.')
  add('ports','先认四个端口','Identify the ports',
    '这是一个反相器。输入和输出分别叫作 A 和 Y，另外两个端口负责供电和接地。',
    'This is an inverter. Its input is a and its output is y. The other two ports supply power and ground.')
  if(demo){
    const words=L=>schematicBeats.map(b=>b.text[L]).join('')
    add('schematic','原理图要求接到哪里？','Schematic targets',words(0),words(1))
    list.at(-1).beats=schematicBeats
  }else{
    const facts=schematicFacts(p,n)
    add('schematic','原理图目标与实际接线','Target and actual wiring',
      facts.map(f=>f.zh).join(''),facts.map(f=>f.en).join(''))
    list.at(-1).facts=facts
  }
  add('schEdge','一根线如何变成一条边','One pin, one edge',
    '器件和网络画成点。第一只管子连到输入，边上标栅极。',
    'Devices and nets become nodes. Link the first transistor to the input. Label that edge G for gate.')
  add('schGraph','从一条边扩展到六条','Build all six edges',
    '每只管子有三个引脚，每个引脚贡献一条边。共用输入的两个栅极，仍然算两条边。',
    'Each transistor contributes one edge per pin. Even on a shared input the gates contribute two separate edges. That makes six edges in all.')
  add('inventory','节点和边分开数','Count nodes and edges',
    '数网络时，把端口名和引脚引用的网名放进集合。重复的只留一次，六条边对应四条网络。',
    'Combine port names with the nets referenced by the pins. Keep each name once. Six pin edges lead to four distinct nets.')

  section=['读出版图','Layout graph']
  add('layers','九块图形从哪里来','Nine layout shapes',
    '看右边的版图。两块扩散区，一条多晶硅，两块掺杂标记，再加四块金属，一共九块。',
    'The layout contains two diffusion regions, a polysilicon strip, two implant markers and four metal shapes. Nine shapes in total.')
  add('recognize','从标注识别器件','Identify the devices',
    '读器件标注，得到一只 N 型管和一只 P 型管。',
    'The device labels identify one N-channel and one P-channel transistor.')
  add('deviceShapes','同一条栅线，两只管子','Two devices share a strip',
    '两只管子共用多晶硅，扩散区和掺杂标记各自独立。',
    'The devices share polysilicon. Each has its own diffusion and implant labels.')
  add('extract','提取网络清单','Extract the net list',
    '输入端的多晶硅和金属属于同一条网。全图共四条。',
    'The input polysilicon and metal share one net. Four nets appear in the layout.')
  add('layEdge','从引脚记录读出一条边','Read a layout edge',
    `网络清单只列出有哪些网。再读器件的引脚记录，才知道${rec(p)}。`,
    `The net list tells us which nets exist. We still have to read the pin records to see that ${rec(p,1)}.`)
  add('layGraph','按当前接线建图','Draw the layout graph',
    '逐脚连边。移动左边的亮点，看右边哪条边跟着变。',
    'Draw an edge for each pin. Move a dot on the left. Which edge changes on the right?')
  const m=r.layout.edges.filter(edge=>edge.net===p.net).length
  add('degree','数一数这条网接了几脚','Count incident edges',
    `看${netName(p.mapped,0)}这条网。数一数落在这一列的亮点，当前有 ${m} 个引脚接到它。`,
    `Focus on ${netName(p.mapped,1)}. Count the dots in that column. ${m} ${m===1?'pin connects':'pins connect'} to this net.`)

  section=['名字与类型','Names and types']
  add('bind','对照两边的名字','Bind the names',
    '查两张表，把版图的器件名和网名换成原理图里的名字。',
    'Two tables translate layout device names and net names to schematic names.')
  add('translate','两次查表，保留引脚名','Two lookups, same pin',
    `先查${spoken(p,0)}属于原理图中哪只管子。引脚名保留，再把它接的网翻译成${netName(p.mapped,0)}。`,
    `Look up the device for ${spoken(p,1)}. Keep its pin name. Use the second table to map the attached net to ${netName(p.mapped,1)}.`)
  add('match','先核对器件类型','Check the device types',
    '两对器件类型都相符。引脚还没查。',
    'Both pairs agree on type. We still need to check their pins.')
  add('typeGuard','如果器件配错了呢？','What if types differ?',
    '假如把第一只管子配给另一种类型，比较器会先报告器件类型错，再跳过这一对的引脚。',
    'Suppose the first transistor were paired with the opposite type. The comparator would record a type error and skip the pins of that pair.')
  add('ready','现在可以判通过吗？','Enough to declare a pass?',
    '回到当前对照表。器件和网络的名字都找到了，类型也相同。你还需要哪项证据？',
    'The actual binding table resolves every name, and both types match. What evidence do we still need before declaring a pass?',1950)

  section=['逐脚比较','Check every pin']
  add('pinset','为何取两边的并集','Why take the union?',
    '合并两边的引脚名，以免漏查只在一边出现的引脚。',
    'Take the union of pin names to catch pins present on just one side.')
  add('missing','缺一个引脚怎么办？','A missing pin',
    '假设版图漏掉了源极。并集里仍有源极，查表时一边取不到值，便报告引脚缺失。',
    'Suppose a layout source pin were missing. The union would still include S. One lookup would be empty, so the comparator would report a missing pin.')
  add('trace','追踪一个引脚','Trace a pin',
    `沿着${spoken(p,0)}往右看。它接到${netName(p.mapped,0)}。原理图要求接${netName(p.expected,0)}。${p.ok?'这一脚通过。':'这里就接错了。'}`,
    `Follow ${spoken(p,1)}. It reaches ${netName(p.mapped,1)}. The schematic calls for ${netName(p.expected,1)}. ${p.ok?'This pin passes.':'This is a mismatch.'}`)
  add('decision','相等与不等各做什么','Two comparison branches',
    `两边都有这个引脚。${p.ok?'映射值与目标相同，把这条版图网络加入匹配集合。':'映射值与目标不同，记下器件、引脚、实际网络和目标网络。'}`,
    `Both pins exist. ${p.ok?'The mapped net equals the expected net, so insert this layout net into the matched set.':'The nets differ. Record the device, pin, actual net and expected net.'}`)
  add('sources','源极的目标并不相同','Different source targets',
    `两只管子的栅极目标相同，源极却要分开看。第一只应接地，第二只应接电源。${sErrors?'当前有'+sErrors+'处源极差异。':'当前都正确。'}`,
    `The two gates share a target, but the sources have different targets. The first needs ground and the second needs power. ${sErrors+(sErrors===1?' source error.':' source errors.')}`)
  add('scan','逐脚比较','Check every pin',
    `每只管子都按漏极、栅极、源极的顺序检查。六个引脚查完，${n?'发现'+n+'处差异。':'没有发现差异。'}`,
    `For each transistor check the drain, gate and source in order. All six pins have now been checked. ${n?n+(n===1?' mismatch found.':' mismatches found.'):'No differences found.'}`)
  add('netSet','匹配的网络如何去重','Build a set of nets',
    `先只看比对成功的引脚。每条网络最多加入一次。${6-n} 个引脚通过，集合里有 ${count} 条网络。`,
    `Consider the pins that passed. Insert each net only once. ${6-n} successful checks give ${count} distinct ${count===1?'net':'nets'}.`)
  if(demo){
    const words=L=>netFillBeats.map(b=>b.text[L]).join('')
    add('netFill','试算 · 没有引脚的网','What if a net loses all pins?',words(0),words(1))
    list.at(-1).beats=netFillBeats
  }else{
    const facts=netFacts(r)
    add('netFill','你的接线 · 补全匹配集合','Complete your matched set',
      facts.map(f=>f.zh).join(''),facts.map(f=>f.en).join(''))
    list.at(-1).facts=facts
  }

  section=['引擎与反例','Engine verdict']
  const [extracted,netTarget]=r.checks[5]
  add('golden','前八项计数从哪里来？','Where do the counts come from?',
    `先查原理图和器件识别的计数。第六项，提取出 ${extracted} 条网，教材基准是 ${netTarget} 条。再查器件和网络各匹配了多少。`,
    `Check the schematic and recognition counts. For check six, we extracted ${extracted} nets against a target of ${netTarget}. Now check how many devices and nets matched.`,433)
  add('gate','十项条件一起判断','Combine ten conditions',
    '第九项查差异数是否为零，第十项看比较器是否通过。十项做逻辑与，全都成立，引擎才通过。',
    'Check nine asks for zero differences. Check ten requires the comparator to pass. The engine combines all ten with a logical AND. Every check must pass.',404)
  if(demo) {
    add('fault','只改一个栅极','Change one gate',
      '现在把第一只管子的栅极从输入改接输出。先别看总判定，想一想，哪一项数量会变？',
      'Move the first gate from input to output. Before checking the final verdict, predict which counts will change.',1650)
  }else{
    add('fault','预测实际映射','Predict the mapped net',
      `看${spoken(q,0)}的亮点。沿着你接的线查绑定表，这条网映射成哪个原理图网名？`,
      `Follow the dot on ${spoken(q,1)}. Which schematic name does the binding table give the net you connected?`,1650)
  }
  const fault=solve(frameInput(s,'fault',1)), fp=issue(fault,s), errors=fault.compare.mismatch_count
  add('faultTrace','沿着实际值查到目标','Find the actual destination',
    `${rec(fp)}。查原理图的同一脚，应接${netName(fp.expected,0)}。${fp.ok?'这两个值相同。':'两个值不同，产生一条网络差异。'}`,
    `${rec(fp,1)}. Its target is ${netName(fp.expected,1)}. ${fp.ok?'They agree.':'The difference produces a net mismatch.'}`)
  add('faultCount','如何核对匹配数？','How are matches counted?',
    `即使重新统计，版图仍有六条边。每个网名也仍在绑定表中，因此网络匹配数保持为四。`,
    'The layout still has six edges. Both names in each net binding still exist. That is why the matched net count stays at four.')
  const second=demo?solve(frameInput(s,'faultReport',1)):r
  const gates=gateKeys.map(id=>second.pins.find(v=>v.id===id))
  const gateErrors=gates.filter(g=>!g.ok)
  const gateZh=gateErrors.length===2?'两个栅极都接错了。':gateErrors.length?
    '只有第'+(gateErrors[0].device==='X0'?'一':'二')+'只管子的栅极接错了。':'两个栅极都接对了。'
  const gateEn=gateErrors.length===2?'Both gates are wrong. ':gateErrors.length?
    'Only the '+(gateErrors[0].device==='X0'?'first':'second')+' gate is wrong. ':'Both gates match. '
  add('faultReport',demo?'交换两条栅极连线':'检查你的两个栅极',demo?'Swap the gate connections':'Check both gates',
    demo?'现在，交换两个栅极的接线。原理图要求它们都接输入。猜一猜，差异表里该记谁？':
      '保留你的连线。两个栅极都应该接输入。只检查这两行，差异表里该记谁？',
    demo?'Now swap the two gate connections. The schematic requires both gates on the input. Which gates belong in the error report?':
      'Keep your wiring. Both gates need the input. Which of the two gate rows belong in the error report?',1932)
  add('faultGolden','从差异表追到总判定','From errors to the verdict',
    demo?'第一只管子接对了，第二只的栅极却接到输出。差异还是一处，最后两项都失败，十项只过八项。':
      gateZh+(errors===1?'六个引脚里有一处差异。差异数不为零，比较器返回假。两项失败，都源于同一处错接。':
      errors?`总共接错 ${errors} 个引脚，差异数就是 ${errors}，比较器返回假。失败的都是最后两项。`:
        '六个引脚都接对了，差异数为零，比较器返回真。十项检查全部通过。'),
    demo?'The first gate is fixed, but now the second gate reaches the output. There is still one error. The last two checks fail, so eight of ten pass.':
      gateEn+(errors===1?'One pin differs overall. The count is nonzero and the comparator returns false. Both failures come from the same mistake.':
      errors?`In total, ${errors} wrong pins produce ${errors} differences. The comparator returns false. Only the last two checks fail.`:
        'All six pins match. The count is zero and the comparator returns true. All ten checks pass.'),425)
  if(demo){
    add('repair','修复并复查','Repair and recheck',
      '把第二只管子的栅极接回输入。再查六个引脚，差异从一变成零，引擎重新通过。',
      'Reconnect the second gate to the input. Check all six pins again. The difference count drops from one to zero. The engine passes again.',426)
  }else{
    add('repair',n?'定位待修复的引脚':'复查当前接线',n?'Locate the next repair':'Review your wiring',
      n?`找出${spoken(q,0)}。原理图要求它接${netName(q.expected,0)}。把亮点拖到对应列，再看差异数。`:'六个引脚都符合原理图。试把任一亮点拖到别的网络，观察哪一项先出错。',
      n?`Find ${spoken(q,1)}. It should connect to ${netName(q.expected,1)}. Drag the dot to that column and check the difference count.`:'All six pins match. Move any dot to another net and see which check fails first.')
  }

  section=['迁移与局限','Transfer and limits']
  add('swap',demo?'交换两只管子的源极':'重看你的两个源极',demo?'Swap both sources':'Revisit both sources',
    demo?'换一道题。把两只管子的源极互换，电源和地还是各接一个引脚。会报几处差异？':
      '保留你的接线。单看两只管子的源极，把实际落点和原理图对照，你能找出几处差异？',
    demo?'Swap both sources. Ground and power still have one connection each. How many differences will be reported?':
      'Keep your wiring. Look only at the two sources. How many differ from their schematic targets?',1800)
  const passed=checksPassed(r)
  if(demo){
    const words=L=>swapBeats.map(b=>b.text[L]).join('')
    add('swapProof','错脚数与通过项数','Pin errors and passed checks',words(0),words(1))
    list.at(-1).beats=swapBeats
  }else{
    // The edited route can contain bad gates and drains even when the
    // preceding source-only question was answered with zero differences.
    add('scorePredict','六脚合查，能过几项？','Checks across all six pins',
      '再查全部六个引脚。前八项不受换线影响。最后两项分别要求零差异和比较为真。十项能过几项？',
      'Check all six pins. Rewiring leaves the first eight checks unchanged. The last two require zero errors and a true comparison. How many of the ten pass?',1800)
    const first=r.pins.find(pin=>!pin.ok)
    const trace=first?first.id+'  '+first.mapped+' ≠ '+first.expected:''
    const structural=checksPassed(r,8)
    const choices=[0,1,2].map(extra=>[structural+extra+' 项',structural+extra+' checks'])
    list.at(-1).quiz={live:true,
      ask:['只按当前接线，十项检查中有几项通过？','For the current wiring, how many of the ten checks pass?'],
      choices,correct:passed-structural,
      note:first?[
        trace+'。六脚共错 '+n+' 处。差异非零，比较为假，第九和第十项一起失败。通过 '+passed+' 项。',
        trace+'. '+n+(n===1?' pin differs':' pins differ')+'. The count is nonzero and the comparison is false. Checks 9 and 10 both fail. '+passed+' checks pass.'
      ]:[
        '六个引脚逐一相符。差异为零，比较为真，第九和第十项一起通过。通过 '+passed+' 项。',
        'All six pins match. The count is zero and the comparison is true. Checks 9 and 10 both pass. '+passed+' checks pass.'
      ]
    }
    const facts=swapFacts(s,r,sErrors)
    add('swapProof','错脚数与通过项数','Pin errors and passed checks',facts.map(f=>f.zh).join(''),facts.map(f=>f.en).join(''))
    list.at(-1).facts=facts
  }
  if(demo){
    const words=L=>restoreBeats.map(b=>b.text[L]).join('')
    add('restorePair','逐脚修，逐次查','Repair one pin at a time',words(0),words(1))
    list.at(-1).beats=restoreBeats
  }else{
    const [,a,b]=repairPlan(s,r)
    const after=b||a
    const facts=[{id:'actual',zh:'你的接线有 '+n+' 处差异，十项检查通过了 '+passed+' 项。',
      en:'Your wiring has '+n+' pin '+(n===1?'error':'errors')+' and passes '+passed+' of ten checks. '}]
    for(const step of [a,b].filter(Boolean)){
      const first=step===a
      facts.push({id:first?'try1':'try2',
        zh:(first?'试修':'再修')+spoken(step.pin,0)+'，剩 '+step.errors+' 处。',
        en:(first?'Try fixing ':'Then fix ')+spoken(step.pin,1)+'. '+step.errors+(step.errors===1?' error remains. ':' errors remain. ')})
    }
    facts.push(after?{id:'result',
      zh:after.errors?'差异仍未清零。':'十项全过。',
      en:after.errors?'Checks nine and ten still fail.':'All ten checks pass.'}:
      {id:'result',zh:'去实验里另造两处错接，保持每列数量不变，再逐脚修复。',
        en:'In the lab, make two pin errors without changing any column counts. Repair them one at a time.'})
    add('restorePair','按你的接线试修','Preview repairs on your wiring',facts.map(f=>f.zh).join(''),facts.map(f=>f.en).join(''))
    list.at(-1).facts=facts
  }
  add('limits','基准值只适用于本例','Case-specific targets',
    '新电路也必须有两只管子吗？基准要随电路更新。',
    'Must every circuit have two transistors? Choose the reference for that circuit.')
  add('scope','怎样读懂最终判定','Read the verdict',
    `当前样例${r.ok?'通过':'仍有'+n+'处差异'}。这里的器件和网络来自已有标注。换一张真实版图，还要重新识别和提取。`,
    `This example ${r.ok?'passes':'still has '+n+(n===1?' pin difference':' pin differences')}. Its devices and nets were annotated in advance. A real layout requires fresh recognition and extraction.`)
  questions(list,demo?null:q,sourcePins,gates)
  return list
}
// SVG primitives use only presentation attributes, shared by the page and
// offline frame renderer. Coordinates are in the player's 960 × 430 space.
const C={
  fg:'#effafb', muted:'#a2bfcf', dark:'#102535', panel:'#142f42', grid:'#31536a',
  active:'#ffe092', cyan:'#50e6d6', bad:'#ff9176', dim:'#6e92a6'
}
const safe=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const text=(x,y,value,color=C.fg,size=20,anchor='start',weight=550)=>
  `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}">${safe(value)}</text>`
const box=(x,y,w,h,fill,r=9,stroke='none',alpha=1)=>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}" opacity="${alpha}"/>`
const line=(x,y,to,v,color=C.grid,w=2,alpha=1)=>
  `<line x1="${x}" y1="${y}" x2="${to}" y2="${v}" stroke="${color}" stroke-width="${w}" stroke-linecap="round" opacity="${alpha}"/>`
const dot=(x,y,r,color,border='none',w=2,alpha=1)=>
  `<circle cx="${x}" cy="${y}" r="${r}" fill="${color}" stroke="${border}" stroke-width="${w}" opacity="${alpha}"/>`
const group=(inner,alpha=1,x=0,y=0)=>`<g opacity="${alpha}" transform="translate(${x} ${y})">${inner}</g>`
const show=(inner,t,a,b)=>{ const k=phase(t,a,b); return group(inner,k,0,7*(1-k)) }
const passColor = ok => ok ? C.cyan : C.bad
function check(x,y,ok) {
  const d=ok?`M${x-7},${y} l5,5 10,-11`:`M${x-6},${y-6} l12,12 M${x+6},${y-6} l-12,12`
  return `<path d="${d}" fill="none" stroke="${passColor(ok)}" stroke-width="3" stroke-linecap="round"/>`
}
const indexed=(t,n)=>Math.min(n-1,Math.floor(clamp((t-.04)/.88)*n))
// Give extraction its own beat. The four declared nets are visible even if
// a student has moved every pin away from one of the columns.
const countBeats=[0,.075,.15,.21,.27,.35,.70,.82]
const countRow=t=>countBeats.findLastIndex(start=>start<=t)
// Recorded cues receive a semantic position from the bilingual timeline.
// A standalone SVG preview with no recording can sample each beat in turn.
function previewBeat(beats,t) {
  const i=Math.min(beats.length-1,Math.floor(t*beats.length))
  return {id:beats[i].id,phase:t*beats.length-i}
}
function schematicFocus(frame,r,edited,position) {
  if(edited)return {key:focused(r,frame).id}
  const {id:beat,phase:part}=position
  const i=schematicBeats.findIndex(b=>b.id===beat)
  if(i<3)return {beat,pair:['G','D','S'][i],travel:phase(part,0,.82)}
  if(i<5)return {beat,key:sourceKeys[i-3],travel:phase(part,0,.82)}
  const j=Math.min(5,Math.floor(part*6))
  return {beat,key:rowKeys[j],travel:phase(part*6-j,0,.88),j}
}
function focusInfo(frame,r,id,t,edited,position,fact) {
  const p=focused(r,frame), q=issue(r,frame)
  if(frame.preview?.positions && id==='faultReport') return {pair:'G'}
  if(frame.preview?.positions && id==='swap') return {pair:'S'}
  if(frame.preview) return {key:frame.preview.key}
  switch(id) {
    case 'purpose': case 'schEdge': return {key:pivot}
    case 'ports': return {net:columns[indexed(t,4)]}
    case 'schematic': return schematicFocus(frame,r,edited,position)
    case 'netFill': {
      const key=edited?fact:position.id
      const {nets,added}=netBreakdown(edited?r:sourceTrial(frame))
      if(key==='ask')return {net:added[0],beat:key}
      if(key==='pins'||key==='bind'){
        const values=key==='pins'?nets:added
        if(!values.length)return {}
        // Live speech names the first missing net. Keep its column in focus.
        if(edited&&key==='bind')return {net:values[0],travel:t}
        const step=(position?.phase??t)*values.length
        return {net:values[Math.min(values.length-1,Math.floor(step))],travel:step===values.length?1:step%1}
      }
      return {key:edited?issue(r,frame).id:sourceKeys[0],travel:position?.phase??t}
    }
    case 'deviceShapes': case 'recognize': case 'match': return {device:r.binding.device_pairs[indexed(t,2)][0]}
    case 'extract': case 'faultCount': return {net:r.extract.ids[indexed(t,4)]}
    case 'bind': {
      const i=indexed(t,6)
      return i<2?{device:r.binding.device_pairs[i][0]}:{net:r.binding.net_pairs[i-2][0]}
    }
    case 'scan': case 'inventory': case 'netSet':
    case 'schGraph': case 'layGraph': return {key:r.pins[indexed(t,r.pins.length)].id}
    case 'predict': return {key:rowKeys[indexed(t,6)]}
    case 'translate': case 'layEdge': case 'decision':
    case 'trace': case 'feedback': return {key:p.id}
    case 'degree': return {net:p.net}
    case 'typeGuard': return {device:'X0'}
    case 'golden': {
      const i=countRow(t)
      if(i===3||i===4)return {device:r.recognize.by_type[i===3?'nmos':'pmos']?.[0]}
      if(i===5||i===7)return {allNets:true}
      if(i===6)return {device:r.match.matched[t<.76?0:1]?.layout}
      return {}
    }
    case 'faultReport': return {pair:'G'}
    case 'faultGolden': if(t<.43)return {key:gateKeys[t<.2?0:1]}
      return q.ok?{}:{key:q.id}
    case 'gate': return q.ok?{}:{key:q.id}
    case 'pinset': case 'missing': return {device:p.device}
    case 'swapProof': {
      const focus=tallyFocus(r,edited,fact,position)
      if(focus.col>=0)return {net:columns[focus.col],travel:focus.travel}
      if(focus.row>=0)return {key:sourceKeys[focus.row],travel:focus.travel}
      return focus.key==='counts'?{allNets:true}:focus.key==='score'&&edited?{key:p.id}:{pair:'S'}
    }
    case 'swap': case 'sources': return {pair:'S'}
    case 'scorePredict': return {key:rowKeys[indexed(t,6)]}
    case 'restorePair': {
      if(!edited) {
        const {id:step,phase:travel}=position
        if(step==='counts')return {net:columns[travel<.5?2:3],travel:travel<.5?travel*2:travel*2-1}
        if(step==='ask'||step==='final')return {pair:'S',beat:step}
        return {key:sourceKeys[step==='ground'?0:1],travel}
      }
      const plan=repairPlan(frame,r)
      const step=fact==='try2'?plan[2]:fact==='result'?plan.at(-1):plan[1]
      return {key:step?.pin?.id??q.id}
    }
    case 'repair': return {key:tracedPin(r,frame,id,edited).id}
    case 'faultTrace': case 'fault': return {key:q.id}
    default: return {key:r.pins.find(d=>!d.ok)?.id}
  }
}
function board(frame,r,id,t,L,edited,position,fact) {
  const tr=(zh,en)=>L?en:zh
  const focus=focusInfo(frame,r,id,t,edited,position,fact)
  const checked=badGateFrames.has(id)||['golden','feedback','swapProof','scope','faultGolden','restorePair'].includes(id)||
    (['trace','repair'].includes(id) && t>.55)
  const compareIndex=id==='scan'?indexed(t,r.pins.length):-1
  const predicting=id==='faultReport'||(edited&&['ready','fault','swap','scorePredict'].includes(id))
  const hideNames=predicting&&id==='fault'
  const displayed=p=>!predicting&&(checked || frame.revision>0 || r.pins.indexOf(p)<=compareIndex)
  const current = r.pins.find(p=>p.id===focus.key)
  const activeNet=focus.net || current?.net
  let out=text(24,38,id==='netFill'&&!edited?tr('原图 · 虚线试算','Original · dashed trial'):id==='schematic'?tr('版图实接','Actual wiring'):tr('版图连线','Layout pins'),C.fg,24,'start',700)
  out+=text(518,37,tr('横拖亮点换线','Drag a dot sideways'),C.muted,18,'end')
  out+=line(22,55,517,55)
  out+=text(26,86,tr('器件','Device'),C.muted,18)
  out+=text(140,86,tr('引脚','Pin'),C.muted,18,'middle')
  for(const net of columns) {
    const x=columnX(net), active=focus.allNets || net===activeNet
    if(active) out+=box(x-38,63,76,319,C.active,10,'none',.075)
    out+=text(x,86,net,active?C.active:C.muted,18,'middle',active?700:500)
    out+=line(x,103,x,379,active?C.active:C.grid,active?2.5:1.6,active?.72:1)
    out+=text(x,411,hideNames?'?':r.binding.nets[net],active?C.active:C.muted,19,'middle')
  }
  if(['bind','trace','scan','fault','repair','feedback','scope'].includes(id))
    out+=text(26,411,tr('对应名称','Bound name'),C.muted,18)
  else out+=text(26,411,tr('原理图端口','Circuit port'),C.muted,18)
  for(const d of frame.layout.devices) {
    const y=pinY(d.id+'.D'), on=d.id===focus.device || d.id===current?.device
    out+=box(20,y-62,80,124,on?'#284453':C.panel,10,on?C.active:C.grid)
    out+=text(60,y-14,d.id,on?C.active:C.fg,24,'middle',700)
    out+=text(60,y+17,d.type.toUpperCase(),C.muted,18,'middle',500)
  }
  for(const key of rowKeys) {
    const p=r.pins.find(v=>v.id===key)
    const y=pinY(key), x=columnX(p.net)
    const active=focus.key===key || focus.device===p.device || focus.net===p.net || focus.pair===p.pin
    const bad=displayed(p) && !p.ok
    const ink=bad?C.bad:active?C.active:C.cyan
    const end=frame.preview?.positions?.[key] ?? (frame.preview?.key===key ? frame.preview.x : x)
    const label=key+' · '+p.net
    out+=`<g data-edit="${key}" role="button" aria-label="${safe(label)}" style="cursor:ew-resize"><title>${safe(label)}</title>`
    out+=box(105,y-21,418,42,ink,8,'none',active||bad?.09:0)
    out+=text(L?106:111,y+6,p.pin,ink,21,'start',700)
    out+=text(L?182:177,y+6,tr(names[p.pin][0],names[p.pin][1]),active?C.fg:C.muted,18,'end',450)
    for(const net of columns) out+=dot(columnX(net),y,3.5,C.grid)
    out+=line(187,y,end,y,ink,active?3:2,active?1:.7)
    if(active) {
      const n=['scan','predict','bind','schGraph','layGraph','inventory','netSet'].includes(id)?6:['recognize','match','deviceShapes'].includes(id)?2:['ports','faultCount','extract'].includes(id)?4:1
      const z=clamp((t-.04)/.88)*n
      if(focus.beat!=='ask')out+=dot(187+(end-187)*(focus.travel??z%1),y,4,C.fg)
      out+=dot(end,y,14+2*Math.sin(2*Math.PI*t),'none',ink,2,.7)
    }
    if(id==='netFill'&&!edited&&key===sourceKeys[0]){
      // Only the solid dot is a real wire. The dashed arrow proposes the
      // same destination as the dry run without changing a drag's origin.
      const k=position.id==='move'?phase(position.phase,.12,.84):1
      const tip=columnX(readPin(frame,sourceKeys[1]))
      const from=end+19,to=from+(tip-from)*k
      if(k>0)out+='<g pointer-events="none" opacity="'+Math.min(1,5*k)+'">'+
        '<path d="M'+from+' '+y+' H'+to+'" stroke="'+C.active+'" stroke-width="3" stroke-dasharray="6 5"/>'+
        '<path d="M'+to+' '+y+' l-12 -7 v14 z" fill="'+C.active+'"/></g>'
    }
    out+=dot(end,y,active?9:7.5,ink,C.dark,2)
    if(bad) {
      const expected=columns.find(net=>r.binding.nets[net]===p.expected)
      out+=dot(columnX(expected),y,7,C.dark,C.cyan,2.5)
      out+=check(509,y,false)
    } else if(id==='scan' && displayed(p)) out+=check(509,y,true)
    out+='</g>'
  }
  return out
}
export function labBoard(state,L=0) {
  return board(state,solve(state),'feedback',1,L,true)
}
const middle=(y,msg,color=C.fg,size=21,bold=600)=>text(744,y,msg,color,size,'middle',bold)
const banner=(y,msg,color=C.cyan,size=21)=>box(562,y-31,364,46,color,9,'none',.11)+middle(y,msg,color,size)
function recognitionPanel(frame,r,t,L) {
  const tr=(zh,en)=>L?en:zh
  const active=indexed(t,2), d=r.recognize.devices[active]
  let out=text(564,88,tr('图形标注','Annotations'),C.muted,18)+text(924,88,r.recognize.shape_count+tr(' 块图形',' shapes'),C.muted,18,'end')
  const scale=15, mapX=x=>568+x*scale, mapY=y=>338-y*scale
  for(const rect of frame.layout.shapes) {
    const x=mapX(rect.x0), y=mapY(rect.y1), w=(rect.x1-rect.x0)*scale, h=(rect.y1-rect.y0)*scale
    const color=({DIFF:C.cyan,POLY:C.active,NPLUS:'#64b9f5',PPLUS:'#ff9176',M1:'#8facbf'})[rect.layer]
    const here=d.from_shapes.includes(rect.id)
    out+=box(x,y,w,h,color,2,color,here?.6:rect.layer==='M1'?.25:.19)
    if(here) out+=box(x+1,y+1,w-2,h-2,'none',1,color,.95)
  }
  for (let i=0;i<2;i++) {
    const device=r.recognize.devices[i], y=mapY(i===0?4:12)
    const color=i===active?C.active:C.muted
    out+=line(mapX(7)+4,y,800,y,color,1.8,i===active?1:.35)
    out+=dot(mapX(7)+4,y,4,color)
    out+=text(810,y-3,device.id,color,23,'start',700)
    out+=text(810,y+22,device.type.toUpperCase(),color,19)
  }
  const sweep=mapY(2+12*phase(t,.05,.9))
  out+=line(561,sweep,785,sweep,C.fg,1.6,.85)
  out+=show(banner(392,`NMOS  ${r.recognize.nmos}       PMOS  ${r.recognize.pmos}`),t,.7,.9)
  return out
}
function tracePanel(frame,r,id,t,L,edited) {
  const tr=(zh,en)=>L?en:zh
  const p=tracedPin(r,frame,id,edited)
  const color=passColor(p.ok), step=['fault','repair'].includes(id)
  const delayed=step && !frame.revision
  const start=delayed?.44:.24
  let out=middle(94,tr('版图引脚','Layout pin'),C.muted,18,500)
  out+=middle(139,`${p.id}    →    ${p.net}`,C.active,29,700)
  const u=phase(t,0,start+.14)
  out+=line(744,152,744,152+34*u,C.active,2)+dot(744,152+34*u,4,C.active)
  out+=text(564,216,tr('映射后','Mapped'),C.muted,19)
  out+=text(922,216,tr('原理图','Schematic'),C.muted,19,'end')
  out+=box(561,229,138,64,C.dark,10,C.grid)+box(789,229,138,64,C.dark,10,C.grid)
  out+=text(630,270,p.mapped,C.active,27,'middle',700)
  out+=text(858,270,p.expected,C.fg,27,'middle',700)
  out+=show(middle(271,p.ok?'=':'≠',color,36),t,start,start+.15)
  out+=show(middle(328,`${p.sid}.${p.pin}   →   ${p.expected}`,C.muted,21),t,start,start+.18)
  const body=step
    ?tr(`网络匹配 ${r.compare.matched_net_count}    差异 ${r.compare.mismatch_count}`,`Nets ${r.compare.matched_net_count}     Differences ${r.compare.mismatch_count}`)
    :(p.ok?tr('此引脚一致','This pin matches'):tr('此引脚接错','Pin mismatch'))
  out+=show(banner(389,body,step?passColor(r.ok):color,22),t,start+.18,start+.34)
  return out
}

function pinGraph(frame,r,id,t,L) {
  // Keep the reference and layout drawn on the same set of anchors.
  const tr=(zh,en)=>L?en:zh
  const sch=id.startsWith('sch'), single=id.endsWith('Edge')
  const side=sch?r.schematic:r.layout
  const nets=sch?columns.map(n=>r.binding.nets[n]):columns
  const selected=single?(sch?1:r.pins.findIndex(p=>p.id===focused(r,frame).id)):indexed(t,6)
  const focus=side.edges[selected]
  const x0=691,x1=825
  const from=i=>119+Math.floor(i/3)*132+(i%3)*34, to=i=>121+i*65
  let out=text(565,86,tr('器件 · 引脚','Device · pin'),C.muted,18)
  out+=text(924,86,tr('网络','Net'),C.muted,18,'end')
  side.devices.forEach((d,i)=>{
    const y=from(i*3)+34, on=focus.device===d
    out+=box(563,y-54,126,108,C.dark,10,on?C.active:C.grid)
    out+=text(576,y+7,d,on?C.active:C.fg,22)
  })
  nets.forEach((name,i)=>{
    const y=to(i),on=focus.net===name
    out+=box(x1,y-21,102,42,on?'#24534f':C.dark,10,on?C.cyan:C.grid)
    out+=text(876,y+7,name,on?C.cyan:C.muted,19,'middle')
  })
  const progress=clamp((t-.04)/.88)*(single?1:6)
  const drawn=[]
  side.edges.forEach((edge,i)=>{
    const y=from(i),end=to(nets.indexOf(edge.net))
    const hot=selected===i
    out+=text(666,y+6,edge.pin,hot?C.active:C.muted,18,'middle')
    if(single&&!hot||!single&&i>selected)return
    // Linear paths keep the moving endpoint exactly on the highlighted edge.
    const f=hot?ease(progress-(single?0:i)):1
    const x=x0+(x1-x0)*f,v=y+(end-y)*f
    const color=hot?C.active:C.cyan
    const stroke=line(x0,y,x,v,color,hot?3:2,hot?1:.58)+dot(x0,y,4,color)+dot(x,v,hot?6:4,color)
    if(hot)drawn.push(stroke);else drawn.unshift(stroke)
  })
  out+=drawn.join('')
  const msg=single||t<.92?`${focus.device}.${focus.pin}    →    ${focus.net}`:
    tr(`${side.device_count} 个器件   ${side.net_count} 条网   ${side.edge_count} 条边`,`${side.device_count} devices  ·  ${side.net_count} nets  ·  ${side.edge_count} edges`)
  return out+banner(389,msg,t<.92?C.active:C.cyan)
}
function layersPanel(frame,r,id,t,L) {
  const tr=(zh,en)=>L?en:zh, groups=[['DIFF'],['POLY'],['NPLUS','PPLUS'],['M1']]
  const parts=id==='layers', idx=indexed(t,parts?4:2)
  const labels=parts?[tr('扩散','Diffusion'),tr('多晶硅','Poly'),tr('掺杂','Implant'),tr('金属','Metal')]:
    r.recognize.devices[idx].from_shapes
  const colors=[C.cyan,C.active,'#fa9d88','#8ac7ff']
  const shapes=frame.layout.shapes, x0=568,y0=317, k=14.5
  let out=text(568,93,parts?tr('图层逐项叠加','Layer by layer'):`${r.recognize.devices[idx].id}  ·  ${r.recognize.devices[idx].type.toUpperCase()}`,C.fg,21)
  for(const d of shapes) {
    const j=groups.findIndex(g=>g.includes(d.layer))
    const x=x0+k*d.x0,y=y0-k*d.y1,w=k*(d.x1-d.x0),h=k*(d.y1-d.y0)
    const active=parts?j===idx:labels.includes(d.id)
    if(parts&&j>idx) continue
    const c=colors[j], a=active?.7:.18
    const progress=phase(t,.04+.22*j,.04+.22*j+.11)
    const scale=parts?progress:1
    const fill=box(x,y+h*(1-scale),w,h*scale,c,2,c,a)
    out+=fill
    if(active)out+=box(x+1,y+1,w-2,h-2,'none',1,c,scale)
  }
  labels.forEach((label,i)=>{
    const y=137+i*52
    const color=colors[i]
    const active=i===idx||!parts
    out+=dot(795,y-6,5,active?color:C.grid)
    out+=text(807,y,label,active?C.fg:C.muted,18)
    if(parts)out+=show(text(925,y,shapes.filter(shape=>groups[i].includes(shape.layer)).length,color,19,'end'),t,.04+.22*i,.18+.22*i)
  })
  if(parts){
    const ns=groups.slice(0,idx+1).map(g=>shapes.filter(d=>g.includes(d.layer)).length)
    return out+banner(389,`${ns.join(' + ')}   =   ${ns.reduce((s,n)=>s+n,0)}`,C.cyan,23)
  }
  return out+banner(389,tr('共用 poly，扩散区不同','Shared poly, separate diffusion'),C.active,20)
}
function incidentPanel(frame,r,id,t,L) {
  const tr=(zh,en)=>L?en:zh
  const degree=id==='degree', sch=id==='inventory', p=focused(r,frame)
  const idx=indexed(t,6), hits=new Set(), issueNet=p.net
  let out=text(569,90,sch?tr('原理图引脚','Circuit pin'):tr('版图引脚','Layout pin'),C.muted,18)
  out+=text(760,90,tr('网络','Net'),C.muted,18,'middle')
  out+=text(921,90,degree?tr('计入','Count'):tr('加入集合','Insert'),C.muted,18,'end')
  r.pins.forEach((pin,i)=>{
    const net=sch?pin.expected:pin.net, key=sch?pin.sid+'.'+pin.pin:pin.id
    const include=degree?net===issueNet:sch||pin.ok
    const fresh=degree||!hits.has(net)
    const y=127+i*40
    if(i===idx)out+=box(562,y-27,365,37,C.active,7,'none',.12)
    out+=text(571,y,key,i===idx?C.active:C.fg,19)
    out+=text(760,y,net,i===idx?C.active:C.muted,19,'middle')
    if(i>idx)return
    if(include)hits.add(degree?pin.id:net)
    const label=!include?(degree?'—':tr('不符','Mismatch')):fresh?'+1':tr('已有','Present')
    const color=include?fresh?C.cyan:C.muted:degree?C.muted:C.bad
    out+=text(918,y,label,color,18,'end')
  })
  const s=degree?tr(`${issueNet}  ·  已数到 ${hits.size} 脚`,`${issueNet}  ·  ${hits.size} ${hits.size===1?'pin':'pins'} so far`):
    sch?tr(`累计 ${hits.size} 个不同网名`,`Distinct names   ${hits.size}`):tr(`成功引脚涉及 ${hits.size} 条网`,`Nets on matching pins   ${hits.size}`)
  return out+banner(390,s)
}
function sourceTrial(frame) {
  return solve(setPin(frame,sourceKeys[0],readPin(frame,sourceKeys[1])))
}
function netFillPanel(frame,r,L,edited,fact,position){
  const tr=(zh,en)=>L?en:zh
  const result=edited?r:sourceTrial(frame)
  const {good,nets,added,total,wrong}=netBreakdown(result)
  const key=edited?fact:position.id
  const equation=nets.length+' + '+added.length+' = '+total
  const list=items=>items.length?items.map(n=>result.binding.nets[n]).join('  ·  '):'∅'
  const wrongLabel=tr('错接 '+wrong+' 处',wrong===1?'1 wrong pin':wrong+' wrong pins')
  const row=(id,y,h,body)=>{
    const on=key===id
    return '<g data-proof="'+id+'"'+(on?' aria-current="true"':'')+'>'+
      box(563,y,362,h,on?'#294959':C.dark,9,on?C.active:C.grid)+body+'</g>'
  }
  if(edited){
    return row('pins',73,95,
      text(578,108,tr('接对 '+good+' 脚',good+' correct '+(good===1?'pin':'pins')),C.fg,20)+
      text(908,108,tr('去重后 '+nets.length+' 条网',nets.length+' distinct '+(nets.length===1?'net':'nets')),C.cyan,20,'end')+
      middle(146,list(nets),C.cyan,22))+
      row('bind',180,95,
      text(578,215,tr('两端都存在','Both names exist'),C.fg,20)+
      text(908,215,tr('补回 '+added.length+' 条','Add '+added.length),C.active,20,'end')+
      middle(253,list(added),C.active,22))+
      row('verdict',287,113,
      middle(325,tr('匹配集合    '+total+' 条网络','Matched net set    '+total),C.fg,20)+
      text(578,373,equation,C.cyan,23)+text(908,373,wrongLabel,passColor(!wrong),20,'end'))
  }
  const pin=result.pins.find(p=>p.id===sourceKeys[0])
  const k=key==='move'?phase(position.phase,.12,.84):1
  const stage=netFillBeats.findIndex(b=>b.id===key)
  const x=750+79*k
  let out=row('move',69,56,text(579,104,pin.id,C.fg,21)+
    text(712,104,pin.expected,C.muted,21,'middle')+
    line(750,98,829,98,C.grid,3)+line(750,98,x,98,C.active,3)+dot(x,98,5,C.active)+
    text(873,104,pin.mapped,C.active,21,'middle'))
  if(stage<1)return out
  out+=row('ask',136,51,middle(169,tr('没有引脚的地线还算吗？','Does ground still count?'),C.active,20))
  if(stage<2)return out
  out+=row('pins',198,64,text(578,237,tr('接对 '+good+' 脚',good+' correct pins'),C.fg,19)+
    text(907,237,list(nets)+'  →  '+nets.length,C.cyan,20,'end'))
  if(stage<3)return out
  const extra=added[0]
  out+=row('bind',273,55,text(578,308,tr('绑定','Binding'),C.fg,19)+
    text(771,308,extra+' → '+result.binding.nets[extra],C.active,20,'middle')+
    text(908,308,'+'+added.length,C.active,22,'end'))
  if(stage<4)return out
  return out+row('verdict',339,63,text(578,379,equation,C.cyan,23)+
    text(908,379,pin.id+'  ·  '+wrongLabel,passColor(!wrong),19,'end'))
}
function completeSetPanel(r,id,t,L){
  const tr=(zh,en)=>L?en:zh
  const idx=indexed(t,4), found=new Set(r.pins.filter(v=>v.ok).map(v=>v.net))
  let out=middle(93,id==='faultCount'?tr(`版图边数  ${r.layout.edge_count}`,`Layout edges   ${r.layout.edge_count}`):
    tr('检查绑定两端是否存在','Check both names exist'),C.muted,19)
  r.binding.net_pairs.forEach(([layout,sch],i)=>{
    const ok=r.layout.nets.includes(layout)&&r.schematic.nets.includes(sch)
    const y=143+54*i
    const fresh=!found.has(layout)
    if(i===idx)out+=box(562,y-30,365,42,C.active,8,'none',.12)
    out+=text(572,y,layout,i===idx?C.active:C.fg,19)
    out+=text(692,y,'→',C.muted,21)
    out+=text(748,y,sch,C.fg,20,'middle')
    if(i<=idx){
      if(ok)found.add(layout)
      out+=check(796,y-6,ok)
      out+=text(918,y,fresh?'+1':tr('已计入','Counted'),fresh?C.cyan:C.muted,18,'end')
    }
  })
  return out+banner(389,tr(`匹配集合    ${found.size} 条网络`,`Matched net set    ${found.size}`))
}

function intentPanel(frame,r,id,t,L) {
  const tr=(zh,en)=>L?en:zh
  const p=r.pins.find(v=>v.id===pivot)
  if(id==='purpose'){
    let out=''
    const rows=[
      [tr('原理图 · 应当接到','Schematic · intended'),p.sid+'.'+p.pin,p.expected,C.cyan],
      [tr('版图 · 实际接到','Layout · observed'),p.id,p.net,C.active]]
    rows.forEach(([label,pin,net,color],i)=>{
      const y=77+i*133,k=phase(t,.12+i*.34,.34+i*.34)
      out+=box(562,y,364,114,C.dark,11,C.grid)
      out+=text(580,y+33,label,C.muted,19)
      out+=text(580,y+82,pin,color,23)
      out+=line(674,y+74,674+96*k,y+74,color,3)+dot(674+96*k,y+74,5,color)
      out+=group(text(906,y+82,net,C.fg,23,'end'),k)
    })
    return out+show(banner(389,tr('两个名字指向同一条网吗？','Do both names mean the same net?'),C.active,19),t,.66,.83)
  }
  let out=middle(93,tr('端口名称与方向','Port names and roles'),C.muted,19)
  const label={input:'输入',output:'输出',ground:'地线',power:'电源'}
  columns.forEach((net,i)=>{
    const key=r.binding.nets[net],role=r.schematic.ports[key],on=i===indexed(t,4)
    const y=132+i*58, color=on?C.active:C.cyan
    out+=box(579,y-23,83,41,C.dark,7,on?color:C.grid)
    out+=text(620,y+5,key,color,20,'middle')
    const k=phase(t,i*.22,i*.22+.17)
    out+=line(662,y-3,662+k*88,y-3,color,2)
    out+=group(text(788,y+5,tr(label[role],role),on?C.active:C.fg,20),k)
  })
  return out+show(banner(386,tr('1 个输入   ·   1 个输出','1 input   ·   1 output')),t,.72,.94)
}
function translatePanel(frame,r,t,L){
  const tr=(zh,en)=>L?en:zh
  const p=focused(r,frame)
  const close=phase(t,.08,.34), net=phase(t,.49,.76)
  let out=middle(93,tr('版图的一条边','One layout edge'),C.muted,19)
  const pairs=[
    [614,tr('器件','Device'),p.device,p.sid,close],
    [743,tr('保留','Keep pin'),p.pin,p.pin,phase(t,.29,.46)],
    [870,tr('网络','Net'),p.net,p.mapped,net]]
  pairs.forEach(([x,label,from,to,k],i)=>{
    const color=i===1?C.muted:C.active
    out+=box(x-54,112,108,47,C.dark,9,C.grid)
    out+=text(x,143,from,C.fg,20,'middle')
    out+=line(x,159,x,159+101*k,color,3)+dot(x,159+101*k,5,color)
    out+=box(x-50,191,100,32,C.panel)
    out+=text(x,214,label,color,18,'middle')
    out+=group(box(x-54,260,108,47,C.dark,9,C.grid)+text(x,291,to,C.cyan,22,'middle'),k)
  })
  out+=show(middle(341,tr('换成原理图的名字','In schematic names'),C.muted,18),t,.53,.77)
  return out+show(banner(389,`${p.sid}.${p.pin}     →     ${p.mapped}`,C.cyan,23),t,.74,.93)
}
function guardPanel(frame,r,id,t,L){
  const tr=(zh,en)=>L?en:zh
  if(id==='typeGuard'){
    const a=frame.layout.devices[0], b=frame.schematic.devices[1]
    let out=middle(96,tr('假设配错器件','Hypothetical pairing'),C.active,20)
    for(const [i,d] of [a,b].entries()){
      const x=645+199*i
      out+=box(x-76,123,152,113,C.dark,11,C.grid)
      out+=text(x,163,d.id,C.fg,24,'middle')
      out+=show(text(x,211,d.type.toUpperCase(),C.bad,23,'middle'),t,.08+i*.13,.25+i*.13)
    }
    out+=show(middle(207,'≠',C.bad,34),t,.34,.48)
    out+=show(middle(282,'device_type',C.bad,23),t,.43,.6)
    out+=show(middle(331,tr('跳过这对器件的引脚','Skip the pins of this pair'),C.muted,20),t,.66,.84)
    return out+banner(389,tr('当前绑定保持不变','Your bindings stay unchanged'),C.cyan,19)
  }
  let out=middle(94,tr('逐层确认','Evidence so far'),C.muted,20)
  const labels=[tr('器件绑定','Device bindings'),tr('网络绑定','Net bindings'),tr('类型相同','Matching types'),tr('引脚连接一致','Correct wiring')]
  const values=[r.binding.device_count,r.binding.net_count,r.match.count,'?']
  labels.forEach((label,i)=>{
    const y=151+i*58
    const color=i===3?C.active:C.cyan
    out+=box(562,y-33,364,47,C.dark,9,C.grid)
    out+=text(580,y,label,C.fg,20)
    out+=show(text(876,y,values[i],color,22,'end')+(i<3?check(901,y-7,true):''),t,i*.154,.16+i*.154)
  })
  return out+show(middle(396,tr('还缺哪一步？','What is still missing?'),C.active,22),t,.69,.83)
}
function pinsetPanel(frame,r,id,t,L){
  const tr=(zh,en)=>L?en:zh
  const p=focused(r,frame),missing=id==='missing'
  const lay=ids(lookup(frame.layout.devices)[p.device].pins).filter(k=>!missing||k!=='S')
  const sch=ids(lookup(frame.schematic.devices)[p.sid].pins)
  const union=unique([...lay,...sch])
  let out=middle(94,missing?tr('假设版图少了 S','Suppose S is missing'):tr('收集两边的引脚名','Gather both pin lists'),C.muted,19)
  for(const [i,name,keys] of [[0,p.device,lay],[1,p.sid,sch],[2,tr('并集','Union'),union]]){
    const y=[141,206,308][i]
    out+=text(575,y+7,name,C.fg,22)
    union.forEach((key,j)=>{
      const x=705+j*83,ok=keys.includes(key),color=!ok?C.bad:i===2?C.active:C.cyan
      const when=i===2?.49+j*.092:i*.13
      out+=show(box(x-32,y-24,64,48,C.dark,9,color)+text(x,y+7,ok?key:'—',color,22,'middle'),t,when,when+.13)
    })
  }
  const k=phase(t,.32,.47)
  out+=line(565,254,565+360*k,254,C.grid)
  out+=show(banner(390,missing?'pin_missing · S':'{ D, G, S }',missing?C.bad:C.cyan),t,.78,.93)
  return out
}
function branchPanel(frame,r,t,L){
  const tr=(zh,en)=>L?en:zh,p=focused(r,frame), color=passColor(p.ok)
  let out=middle(95,`${p.id}   →   ${p.net}`,C.fg,22)
  out+=box(607,118,274,57,C.dark,10,C.grid)
  out+=middle(156,`${p.mapped}   ${p.ok?'=':'≠'}   ${p.expected}`,color,27)
  for(const [i,msg,action] of [[0,tr('相同','Equal'),'add(net)'],[1,tr('不同','Different'),'mismatch']]){
    const x=650+i*188, active=i===Number(!p.ok), ink=active?color:C.dim
    const y=185,k=phase(t,.18,.46)
    out+=line(744,y,744+(x-744)*k,y+56*k,ink,active?3:1)
    if(active)out+=dot(744+(x-744)*k,y+56*k,5,ink)
    out+=box(x-87,244,174,89,C.dark,10,ink)
    out+=text(x,275,msg,ink,19,'middle')+text(x,312,action,ink,20,'middle')
  }
  const label=p.ok?tr('加入匹配集合','Add the layout net'):tr('写入一条差异','Record one mismatch')
  return out+show(banner(390,label,color),t,.51,.78)
}
function sourcePanel(r,t,L){
  const tr=(zh,en)=>L?en:zh
  const pins=r.pins.filter(pin=>pin.pin==='S')
  let out=text(572,94,tr('引脚','Pin'),C.muted,18)
  out+=text(739,94,tr('实际','Actual'),C.muted,18,'middle')
  out+=text(872,94,tr('应接','Target'),C.muted,18,'middle')
  pins.forEach((p,i)=>{
    const y=162+98*i
    const ink=passColor(p.ok)
    out+=box(561,y-44,365,82,C.dark,10,C.grid)
    out+=text(578,y+7,p.id,C.fg,22)
    out+=text(739,y+7,p.mapped,ink,22,'middle')
    const rate=.12+i*.26
    out+=show(text(806,y+8,p.ok?'=':'≠',ink,25,'middle')+
      text(872,y+7,p.expected,C.fg,22,'middle'),t,rate,rate+.16)
  })
  const n=pins.filter(pin=>!pin.ok).length
  const body=tr(`源极差异 ${n}     总差异 ${r.compare.mismatch_count}`,`Sources ${n}     All pins ${r.compare.mismatch_count}`)
  return out+show(banner(388,body,passColor(r.ok)),t,.7,.86)
}

// Aggregate counts deliberately use *all* pins. In the edited case even a
// gate or drain can move onto a supply. Keep the references neutral until
// the learner has compared the two source identities.
function sourceQuestion(r,t,L,edited) {
  const tr=(zh,en)=>L?en:zh
  const counts=columnCounts(r).filter(col=>['vss','vdd'].includes(col.name))
  let out=text(575,90,tr('源极','Source'),C.muted,19)
    +text(720,90,tr('实接','Actual'),C.muted,19,'middle')
    +text(874,90,tr('应接','Target'),C.muted,19,'middle')
  for(const [k,p] of r.pins.filter(pin=>pin.pin==='S').entries()){
    const y=131+56*k
    out+=box(562,y-26,364,48,C.dark,8,C.grid)
    out+=text(575,y+6,p.id,C.fg,22)
    out+='<g data-actual="'+p.id+'">'+text(720,y+6,p.mapped,C.active,23,'middle')+'</g>'
    out+=text(798,y+6,'?',C.muted,22,'middle')
    out+='<g data-target="'+p.id+'">'+text(874,y+6,p.expected,C.fg,23,'middle')+'</g>'
  }
  // The two dots commit together. Until then the count table still
  // describes the committed wiring, never an interpolated connection.
  out+=line(563,228,925,228)
  let sums=text(575,259,tr('全图脚数','All pins'),C.muted,18)
    +text(720,259,tr('实接','Actual'),C.muted,18,'middle')
    +text(874,259,tr('应接','Target'),C.muted,18,'middle')
  counts.forEach(({name,actual,target},i)=>{
    const y=296+i*38
    sums+='<g data-count="'+name+'">'+text(575,y,name,C.fg,20)
      +text(720,y,actual,C.active,21,'middle')+text(874,y,target,C.fg,21,'middle')+'</g>'
  })
  out+=show(sums,t,edited?.13:.40,edited?.35:.52)
  return out+show(banner(388,tr('只看源极，几处不同？','How many sources differ?'),C.active),t,.58,.72)
}

function scoreQuestion(r,t,L){
  const tr=(zh,en)=>L?en:zh
  let out=text(575,86,tr('引脚','Pin'),C.muted,18)
    +text(722,86,tr('实接映射','Mapped'),C.muted,18,'middle')
    +text(870,86,tr('应接','Target'),C.muted,18,'middle')
  // Follow the same order as the draggable rows on the left. A highlight
  // walks every row, irrespective of whether its connection is correct.
  rowKeys.forEach((id,i)=>{
    const p=r.pins.find(pin=>pin.id===id),y=118+33*i+(i>=3?6:0)
    const active=i===indexed(t,6)
    out+=box(562,y-23,364,31,active?'#314e59':C.dark,6)
    out+=text(575,y,p.id,C.fg,20)
    out+='<g data-actual="'+id+'">'+text(722,y,p.mapped,C.active,20,'middle')+'</g>'
    out+=text(798,y,'?',C.muted,19,'middle')
    out+='<g data-target="'+id+'">'+text(870,y,p.expected,C.fg,20,'middle')+'</g>'
  })
  out+=line(563,309,925,309)
  const structural=checksPassed(r,8)
  const rule=(index,y,msg)=>box(562,y-21,52,27,C.grid,6)
    +text(588,y,index,C.fg,18,'middle')+text(627,y,msg,C.fg,19)
  out+=rule('1–8',337,tr('结构检查', 'Structure')+'   '+structural+' / 8')
  out+=rule('9',368,tr('差异数为零？','Zero mismatches?'))
  out+=rule('10',399,tr('比较结果为真？','Comparison true?'))
  return out
}

// Animation uses the current phrase, even after switching tracks. On the
// edited route keep the first unmatched column visible as it is named.
function tallyFocus(r,edited,fact,position){
  const key=edited?fact:position.id
  const step=(position?.phase??1)*(key==='pins'?2:4)
  const row=!edited&&key==='pins'?Math.min(1,Math.floor(step)):-1
  const col=key!=='counts'?-1:edited?columnCounts(r).findIndex(c=>c.actual!==c.target):Math.min(3,Math.floor(step))
  return {key,row,col,travel:edited?1:clamp(step-Math.max(col,row))}
}
// The score compares whole wirings. Identify the device and pin in each
// column, even when two equally wrong wires reach different nets.
function pinLedger(r,prior,L,edited,position,summary,proof){
  const tr=(zh,en)=>L?en:zh
  const rows=[
    {id:'target',label:tr('应接','Target'),result:r},
    ...(prior?[{id:'prior',label:edited?tr('改前','Before'):tr('上例','Earlier'),result:prior}]:[]),
    {id:'actual',label:edited?tr('当前','Now'):tr('本例','Now'),result:r}
  ]
  const center=i=>652+48.5*i
  let head=box(563,67,362,138,C.dark,9,C.grid)
  head+=text(571,93,tr('引脚','Pins'),C.muted,18)
  for(let i=0;i<6;i++){
    const key=rowKeys[i]
    const changed=edited&&prior&&r.pins.find(p=>p.id===key).mapped!==prior.pins.find(p=>p.id===key).mapped
    head+=text(center(i),93,key,changed?C.active:C.fg,18,'middle',600)
  }
  head+=line(571,102,916,102)+line(773.25,76,773.25,196)
  rows.forEach(({id,label,result},index)=>{
    const y=rows.length===3?127+33*index:134+46*index
    head+=text(571,y,label,id==='actual'?C.fg:C.muted,18)
    rowKeys.forEach((key,i)=>{
      const x=center(i), p=result.pins.find(pin=>pin.id===key)
      const target=id==='target', wrong=!target&&!p.ok
      const value=target?p.expected:p.mapped
      head+='<g data-cell="'+id+'-'+key+'">'
      if(wrong){
        head+=box(x-21,y-22,42,29,'#512f30',6,C.bad)
        // In the film trace the earlier gate, then the swapped sources.
        const phaseAt=position?.phase??1
        const start=id==='prior'?0:.22+i*.035
        if(!edited&&phaseAt>start)head+=line(x-16,y+7,x-16+32*phase(phaseAt,start,start+.18),y+7,C.active,2.5)
      }
      head+=text(x,y,value,wrong?C.bad:target?C.muted:C.fg,19,'middle',wrong?700:500)+'</g>'
    })
  })
  // Read both conditions from the engine; neither counts defective pins as lost points.
  let tests=box(563,214,362,67,C.dark,9,C.grid)+middle(238,summary,C.fg,18)
  tests+=line(744,247,744,274)
  const time=position?.phase??1
  r.checks.slice(8).forEach(([observed,golden],i)=>{
    const x=578+182*i, passed=observed===golden
    const label=i?tr('比较为'+(observed?'真':'假'),'OK = '+String(observed)):
      observed+(passed?' = ':' ≠ ')+golden
    tests+=text(x,269,'#'+(9+i),C.muted,18)+text(x+39,269,label,C.fg,18)+check(x+141,262,passed)
    // Both checks read the same comparison. Show their observed values
    // together, then follow the spoken explanation to the two terms.
    const tick=edited?1:phase(time,.43+i*.12,.55+i*.12)
    if(tick)tests+=line(x+39,276,x+39+(i?85:46)*tick,276,C.active,2)
  })
  return proof('pins',head)+proof('counts',tests)
}
// Sum passes by check number, not by the number of red pins. Keep the
// previous and current runs independent, including a multi-pin handoff.
function checkSum(v,y,progress){
  const terms=[checksPassed(v,8),...v.checks.slice(8).map(([a,b])=>Number(a===b))]
  let out=''
  terms.forEach((n,i)=>{
    const x=742+i*37
    if(i)out+=text(x-18.5,y,'+',C.muted,18,'middle')
    out+=text(x,y,n,passColor(n===(i?1:8)),20,'middle',700)
  })
  if(progress>0)out+=line(731,y+7,731+97*progress,y+7,C.active,2)
  return '<g data-check-sum="'+terms.join('+')+'">'+out+'</g>'
}
function tallyPanel(source,r,L,edited,fact,position){
  const tr=(zh,en)=>L?en:zh
  const {key,row,col,travel}=tallyFocus(r,edited,fact,position)
  const counts=columnCounts(r), errors=r.compare.mismatch_count
  const off=counts.filter(v=>v.actual!==v.target).length
  const prior=beforeTally(source)
  const bg=(id,y,h)=>box(563,y,362,h,key===id?'#244557':C.dark,9,key===id?C.active:C.grid)
  // Only the short evidence line is mirrored next to the mobile captions.
  const proof=(id,body)=>'<g data-proof="'+id+'"'+(key===id?' aria-current="true"':'')+'>'+body+'</g>'
  const summary=tr(`错接 ${errors} 脚    ·    数量不符 ${off} 列`,`Pin errors ${errors}    ·    Off counts ${off}`)
  let out
  if(key==='score'){
    out=pinLedger(r,prior,L,edited,position,summary,proof)
  }else{
    out=bg('pins',67,99)
    out+=text(577,94,tr('源极','Source'),C.muted,18)+text(713,94,tr('实际','Actual'),C.muted,18,'middle')+
      text(854,94,tr('应接','Target'),C.muted,18,'middle')
    const sources=r.pins.filter(p=>p.pin==='S')
    out+=proof('pins',sources.map((p,i)=>{
      const y=123+i*31, ink=passColor(p.ok)
      const active=row===i?line(580,y+7,580+55*travel,y+7,C.active,2):''
      return active+text(577,y,p.id,C.fg,20)+text(713,y,p.mapped,ink,20,'middle')+
        text(783,y,p.ok?'=':'≠',ink,20,'middle')+text(854,y,p.expected,C.fg,20,'middle')
    }).join(''))
    if(!edited&&key==='pins')return out
    out+=bg('counts',175,106)
    out+=text(577,200,tr('网络','Net'),C.muted,18)+text(577,227,tr('实际','Actual'),C.fg,18)+text(577,253,tr('应接','Target'),C.muted,18)
    const firstOff=counts.findIndex(c=>c.actual!==c.target)
    let marked=''
    counts.forEach(({name,actual,target},i)=>{
      const x=674+i*69,on=i===col
      if(on)out+=box(x-28,181,56,80,C.active,8,'none',.12)
      let cells=text(x,200,name,on?C.active:C.fg,19,'middle')
      if(edited||key!=='counts'||i<=col)cells+=text(x,227,actual,passColor(actual===target),21,'middle',700)
      cells+=text(x,253,target,C.muted,19,'middle')
      if(firstOff===i)marked=cells
      else out+=cells
      if(on)out+=line(x-18,232,x-18+36*travel,232,C.active,2)
    })
    out+=proof('counts',marked+(!edited&&key==='counts'&&col<3?'':middle(275,summary,off?C.active:C.cyan,18)))
    if(!edited&&key==='counts')return out
  }
  const pending=!edited&&key==='guess'
  out+=bg(pending?'guess':'score',290,115)
  const tally=key==='score'
  const nameX=tally?571:577, errorX=tally?698:779
  out+=text(nameX,316,tr('接线','Wiring'),C.muted,18)+
    text(errorX,316,tally?tr('错脚','Err.'):tr('错脚数','Errors'),C.muted,18,'middle')+
    text(873,316,tr('通过项','Passed'),C.muted,18,'middle')
  if(tally){
    const progress=edited?1:phase(position.phase??1,.67,.9)
    const labels=['1–8','9','10']
    out+=line(722,299,722,396,C.muted,1,.5)+line(835,299,835,396,C.muted,1,.5)
    labels.forEach((label,i)=>{out+=text(742+37*i,316,label,C.muted,18,'middle')})
    if(prior)out+=checkSum(prior,354,progress)
    out+=checkSum(r,prior?391:369,progress)
  }
  const result=(v,title,y,hide=false)=>text(nameX,y,title,C.fg,tally?18:19)+text(errorX,y,v.compare.mismatch_count,passColor(v.ok),21,'middle')+
    text(873,y,hide?'?':checksPassed(v)+' / 10',hide?C.fg:v.ok?C.cyan:C.active,20,'middle')
  const previous=prior?result(prior,edited?tr('改前','Before'):tr('刚才 · X1.G','Earlier · X1.G'),354):''
  const current=result(r,edited?tr('当前','Now'):'X0.S + X1.S',prior?391:369,pending)
  if(edited)return out+proof('score',previous+current)
  return out+proof('guess',previous)+(pending?current:proof('score',current))
}
function repairPanel(rows,L,edited,fact,position){
  const tr=(zh,en)=>L?en:zh
  const key=edited?fact:position.id
  const i=edited?(key==='actual'?0:key==='try1'?1:rows.length-1):
    key==='final'?2:['ask','ground'].includes(key)?0:1
  const row=rows[i], ink=passColor(row.ok), xs=[720,802,892]
  const pending=!edited&&key==='counts'
  const proof=body=>'<g data-proof="'+key+'" aria-current="true">'+body+'</g>'
  let out=text(565,88,edited?tr('试算步骤','Trial steps'):tr('接线步骤','Action'),C.muted,18)
  const heads=L?['Errors','Off cols','Passed']:['错脚数','失配列','通过项']
  heads.forEach((v,j)=>out+=text(xs[j],88,v,C.muted,18,'middle'))
  for(let j=0;j<=i;j++){
    const step=rows[j], y=127+j*51, live=j===i, hue=live?C.active:C.muted
    out+=box(561,y-28,367,42,live?'#293f49':C.dark,7,live?C.active:C.grid)
    const action=step.pin?step.pin.id+' → '+step.pin.expected:edited?tr('实际接线','Actual'):tr('互换后','Swapped')
    const hidden=pending&&live
    const values=text(571,y,action,hue,19)+
      text(xs[0],y,step.errors,live?passColor(!step.errors):C.muted,22,'middle',700)+
      text(xs[1],y,step.off.length,live?passColor(!step.off.length):C.muted,22,'middle',700)+
      text(xs[2],y,hidden?'?':step.passed+' / 10',hidden?C.active:live?passColor(step.passed===10):C.muted,20,'middle',700)
    out+=live?proof(values):values
  }
  if(!edited&&['ask','ground','counts'].includes(key)){
    // Show the existing score as a baseline only. Conceal the trial score
    // and both dependent checks until the error count has been interpreted.
    if(i===0)out+=box(561,150,367,42,C.dark,7,C.grid)+text(571,178,'X0.S → vss',C.active,19)+
      xs.map(x=>text(x,178,'?',C.active,22,'middle',700)).join('')
    out+=middle(244,tr('修好一脚后，能过几项？','After one repair, how many pass?'),C.active,20)
    out+=middle(303,tr('第 9 项    差异数 = 0 ？','Check 9    Error count = 0 ?'),C.fg,20)
    out+=middle(338,tr('第 10 项    比较器通过？','Check 10    Comparator passes?'),C.fg,20)
    const sources=row.counts.slice(2).map(v=>v.name+'  '+v.actual+' / '+v.target).join('      ')
    return out+banner(390,tr('实接 / 应接    ','Pins / goal    ')+sources,C.active,19)
  }
  // One error count feeds both checks, independent of the column imbalance.
  const y=141+i*51
  for(const j of [0,1]){
    const x=651+j*186,k=edited||key==='power'?1:phase(position.phase,0,.4)
    out+=line(xs[0],y,xs[0]+(x-xs[0])*k,y+(271-y)*k,ink,2.5)
    out+=box(x-87,271,174,78,C.dark,8,ink)
    out+=text(x,297,j?tr('10 · 比较器','10 · Comparator'):tr('9 · 差异数','9 · Error count'),C.fg,18,'middle')
    const value=j?(row.ok?'True':'False'):row.errors+(row.errors?' ≠ ':' = ')+'0'
    out+=text(x-12,331,value,ink,22,'middle',700)+check(x+47,323,row.ok)
  }
  const wrongCounts=row.off.map(v=>v.name+'  '+v.actual+' / '+v.target).join('      ')
  const note=edited?tr('仅试算，实际连线保留','Preview only · wiring unchanged'):
    row.off.length?tr('实接 / 应接    ','Pins / goal    ')+wrongCounts:
    row.ok?tr('差异清零，十项都通过','Zero errors · all ten pass'):
    tr('差异未清零，仍有两项失败','Errors remain · two checks fail')
  return out+banner(390,note,edited?C.active:ink,20)
}
function transferPanel(r,L,fact){
  const tr=(zh,en)=>L?en:zh
  const passed=r.checks.filter(([actual,target])=>actual===target).length
  const target=columnCounts(r).map(v=>v.target).join('  ·  ')
  let out=text(565,94,tr('当前检查通过','Checks passed'),C.muted,20)
  out+='<g data-proof="actual"'+(fact==='actual'?' aria-current="true"':'')+'>'+text(921,95,`${passed} / ${r.checks.length}`,passColor(r.ok),25,'end',700)
  r.checks.forEach(([value,expected],i)=>{
    const x=582+i*36, ok=value===expected
    out+=box(x-15,113,30,37,C.dark,7,passColor(ok))
    out+=check(x,132,ok)
  })
  const n=r.compare.mismatch_count
  out+=middle(188,tr(`当前错接 ${n} 脚`,`Current pin errors  ${n}`),n?C.bad:C.cyan,19)
  out+='</g>'+line(564,204,924,204)
  if(fact!=='result')return out
  out+='<g data-proof="result" aria-current="true">'
  out+=text(566,242,tr('实验一','Lab 1'),C.active,19)+
    text(925,242,tr('恰好错接两脚','Exactly two pin errors'),C.fg,20,'end')+'</g>'
  out+=box(562,260,364,52,C.dark,8)+
    text(574,293,tr('各列目标','Pin targets'),C.muted,18)+
    text(914,293,target,C.active,22,'end',700)
  return out+text(566,361,tr('实验二','Lab 2'),C.cyan,19)+
    text(925,361,tr('修复全部错接','Fix every pin error'),C.fg,20,'end')+
    text(925,397,tr('目标  10 / 10','Target  10 / 10'),C.cyan,19,'end')
}

function countPanel(r,t,L) {
  const tr=(zh,en)=>L?en:zh
  const stages=[
    [0,2,tr('原理图','Schematic')], [2,3,tr('识别','Recognize')],
    [5,1,tr('提取','Extract')], [6,1,tr('匹配','Match')], [7,1,tr('比对','Compare')]
  ]
  const labels=L?['Devices','Nets','Devices','NMOS','PMOS','Nets','Devices','Net pairs']:
    ['器件','网络','器件','N 型管','P 型管','网络','器件','匹配网']
  const row=countRow(t), y=i=>116+31*i
  let out=text(565,84,tr('来源','Stage'),C.muted,18)+text(675,84,tr('计数','Count'),C.muted,18)
  out+=text(792,84,tr('实测','Actual'),C.muted,18,'middle')
  out+=text(863,84,tr('基准','Target'),C.muted,18,'middle')
  out+=box(558,y(row)-22,372,30,C.active,6,'none',.10)
  for(const [first,n,label] of stages){
    const active=row>=first && row<first+n
    out+=line(562,y(first)-24,925,y(first)-24,C.grid,1)
    out+=text(565,y(first+(n-1)/2),label,active?C.active:C.fg,18,'start',active?700:500)
  }
  const counts=r.checks.slice(0,8)
  counts.forEach(([value,target],i)=>{
    const ok=value===target, start=countBeats[i]
    out+=text(675,y(i),labels[i],row===i?C.active:C.fg,18)
    out+=text(863,y(i),target,C.muted,19,'middle')
    out+=show(text(792,y(i),value,passColor(ok),20,'middle',700)+check(913,y(i)-7,ok),t,start,start+.06)
  })
  const [value,target]=counts[row], ok=value===target
  const title=tr('第 '+(row+1)+' 项','Check '+(row+1))
  return out+banner(390,`${title} · ${value} ${ok?'=':'≠'} ${target}`,passColor(ok),22)
}

// Both final checks depend on the same difference list. Keep the two paths
// in place across the reference and fault scenes so a single changed pin
// explains both red checks, including after a student takes over.
function andPanel(frame,r,id,t,L) {
  const tr=(zh,en)=>L?en:zh
  const tests=r.checks.map(([actual,target])=>actual===target)
  const passed=tests.slice(0,8).filter(Boolean).length
  const [n,target]=r.checks[8], comparator=r.checks[9][0]
  const fault=id==='faultGolden', q=issue(r,frame)
  let out=text(566,92,tr('1–8 · 数量核对','1–8 · Counts'),C.fg,20)
  out+=text(886,92,passed+' / 8',passColor(passed===8),21,'end',700)+check(914,85,passed===8)
  const label=tr('差异表   '+n+' 条',n+' '+(n===1?'difference':'differences'))
  const ink=passColor(tests[8])
  const record=fault && !q.ok
    ?text(577,144,`${q.id} → ${q.mapped} ≠ ${q.expected}`,ink,19)+text(910,144,label,ink,19,'end')
    :middle(144,label,ink,21)
  out+=show(box(562,110,364,54,C.dark,9,ink)+record,t,fault?.12:0,fault?.23:.09)
  const branches=[
    [650,tr('9 · 差异数','9 · Error count'),`${n} ${tests[8]?'=':'≠'} ${target}`,fault?.28:.12],
    [838,tr('10 · 比较器','10 · Comparator'),comparator?'True':'False',fault?.48:.35]
  ]
  branches.forEach(([x,title,value,start],i)=>{
    const ok=tests[i+8], color=passColor(ok), k=phase(t,start,start+.08)
    out+=line(744,164,744+(x-744)*k,164+38*k,color,2,k)
    out+=show(box(x-87,202,174,95,C.dark,9,color)+
      text(x,235,title,C.fg,18,'middle')+
      text(x-11,274,value,color,23,'middle',700)+check(x+49,266,ok),t,start+.035,start+.125)
  })
  const total=tests.filter(Boolean).length
  const summary=fault?tr('通过 '+total+' / 10',total+' / 10 passed'):
    tr('十项逻辑与 · AND','AND of all ten checks')
  out+=show(middle(337,summary,C.fg,20),t,.57,.70)
  return out+show(banner(390,`ok = ${r.ok?'True':'False'}`,passColor(r.ok),24),t,.73,.88)
}
function faultQuestion(frame,r,t,L) {
  const tr=(zh,en)=>L?en:zh
  let out=middle(97,tr('只改一条边','Change one edge'),C.muted,20)
  out+=box(562,121,364,60,C.dark,9,C.grid)
  out+=middle(160,`${pivot}    →    ${readPin(frame,pivot)}`,C.active,25)
  const labels=[tr('版图边数','Layout edges'),tr('匹配网络','Matched nets'),tr('引脚差异','Pin differences')]
  const values=[r.layout.edge_count,r.compare.matched_net_count,0]
  labels.forEach((label,i)=>{
    const y=235+i*48
    out+=text(575,y,label,C.fg,20)
    out+=text(785,y,values[i],C.muted,21,'end')
    out+=show(text(812,y+1,'→',C.muted,22)+text(898,y,'?',C.active,23,'end'),t,.2+i*.15,.38+i*.15)
  })
  return out+show(middle(399,tr('哪些数会变？','Which counts change?'),C.active,22),t,.66,.84)
}
// Keep each gate tied to its own target. The dots move together, but both
// committed layout edges change only on arrival. Only the clean demonstration
// has an earlier automatic exchange to compare against.
function gateRows(r,t,L,edited,reveal){
  const tr=(zh,en)=>L?en:zh
  const old=!edited?solve(frameInput(initial(),'faultCount',1)):null
  const pins=gateKeys.map(id=>r.pins.find(p=>p.id===id))
  let out=middle(92,edited?tr('当前接线','Your wiring'):tr('两次检查 · 栅极','Two checks · Gates'),C.muted,20)
  const labels=[tr('引脚','Pin'),tr('原先','Before'),tr('现在','Now'),tr('应接','Target')]
  const xs=edited?[615,0,739,865]:[600,693,780,879]
  for(let i=0;i<xs.length;i++)if(xs[i])out+=text(xs[i],139,labels[i],C.muted,18,'middle')
  pins.forEach((p,i)=>{
    const y=188+i*76
    const active=reveal?(t<.20?i===0:i===1):t<.44||t>.8||i===(t<.62?0:1)
    const ink=reveal?passColor(p.ok):C.active
    out+=box(559,y-33,372,63,active?ink:C.grid,9,'none',active?.13:.18)
    out+=text(xs[0],y+7,p.id,C.fg,21,'middle',700)
    if(old) {
      const before=old.pins.find(v=>v.id===p.id)
      out+=text(xs[1],y+7,before.mapped,reveal?passColor(before.ok):C.muted,22,'middle')
      out+=text(736,y+7,'→',C.muted,20,'middle')
    }
    out+=text(xs[2],y+7,p.mapped,ink,22,'middle',700)
    out+=text(xs[3],y+7,p.expected,C.fg,22,'middle')
    out+=text(edited?803:831,y+7,reveal?(p.ok?'=':'≠'):'?',ink,23,'middle',700)
  })
  if(!reveal){
    out+=show(middle(332,tr('逐行对照实际与应接的网络','Compare each net with its target'),C.fg,20),t,.43,.6)
    return out+show(banner(390,tr('差异表中该记录谁？','Which gates go in the report?'),C.active),t,.7,.85)
  }
  const total=r.compare.mismatch_count
  if(old){
    const previous=old.compare.mismatch_count
    out+=middle(333,tr('差异总数','Total errors')+'    '+previous+'   →   '+total,C.fg,21)
    const which=result=>result.pins.find(p=>!p.ok)?.id || '—'
    return out+banner(390,which(old)+'    →    '+which(r),C.bad)
  }
  const wrong=pins.filter(p=>!p.ok).length
  out+=middle(333,tr('栅极差异','Gate errors')+'    '+wrong,C.fg,21)
  return out+banner(390,tr('全部引脚差异','All pin errors')+'    '+total,passColor(total===0))
}
function faultDetails(frame,r,t,L){
  const tr=(zh,en)=>L?en:zh
  const p=issue(r,frame)
  const list=r.compare.mismatches
  const k=list.findIndex(d=>d.device===p.device&&d.pin===p.pin)
  if(k<0){
    let out=middle(111,'mismatches = [ ]',C.cyan,22)
    r.pins.forEach((v,i)=>{
      const x=653+183*Math.floor(i/3),y=182+i%3*57
      out+=show(text(x-50,y,v.id,C.fg,21)+check(x+32,y-7,v.ok),t,.07+i*.1,.21+i*.1)
    })
    return out+show(banner(389,tr('没有引脚差异','No pin errors')),t,.69,.86)
  }
  const err=list[k]
  let out=middle(97,`${err.kind}    ${k+1} / ${list.length}`,C.bad,22)
  const pairs=[['device',err.device],['pin',err.pin],['layout_net',err.layout_net],['mapped',err.mapped],['expected',err.expected]]
  pairs.forEach(([key,v],i)=>{
    const y=146+44*i
    if(indexed(t,5)===i)out+=box(562,y-30,365,40,C.active,9,'none',.1)
    out+=text(580,y,key,C.muted,19)
    out+=show(text(907,y,v,i===3?C.bad:i===4?C.cyan:C.fg,21,'end'),t,.05+i*.135,.21+i*.135)
  })
  return out+show(banner(389,`${p.id}     ${err.mapped}  ≠  ${err.expected}`,C.bad,22),t,.74,.93)
}
function limitsPanel(r,t,L) {
  const tr=(zh,en)=>L?en:zh
  const target=r.checks[0][1]
  let out=middle(99,tr('原理图器件数','Schematic device count'),C.muted,20)
  for(const i of [0,1]){
    const y=146+i*110
    const number=target+i
    const label=i?tr('假设换成另一个电路','Suppose the circuit changes'):tr('本例','This example')
    out+=show(text(570,y,label,C.fg,19),t,.1+i*.32,.23+i*.32)
    for(let j=0;j<number;j++)out+=show(box(570+j*46,y+20,36,36,i?C.active:C.cyan,7),t,.12+i*.36+j*.06,.22+i*.36+j*.06)
    out+=show(text(850,y+46,`${number}   ${i?'≠':'='}   ${target}`,i?C.bad:C.cyan,23,'middle'),t,.28+i*.37,.38+i*.37)
  }
  return out+show(banner(390,tr('换电路，重核基准','Check the new reference'),C.active,20),t,.77,.94)
}

function feedbackPanel(frame,r,L,fact) {
  const tr=(zh,en)=>L?en:zh
  const p=focused(r,frame), total=r.compare.mismatch_count, change=frame.change
  const prior=change?.before, moved=prior&&prior!==p.net
  const section=(keys,y,h,body)=>{
    const key=keys.includes(fact)?fact:keys[0]
    const active=key===fact
    return '<g data-proof="'+key+'"'+(active?' aria-current="true"':'')+'>'+
      box(561,y,367,h,active?'#294959':C.dark,10,active?C.active:C.grid)+body+'</g>'
  }
  const changed=change?.movedCount||1
  const chosen=p.id+'    →    '+p.net
  const lead=changed>1?tr('共改动 '+changed+' 脚 · 先看 '+p.id,changed+' pin edits · trace '+p.id):
    moved?tr('原接 ','Previously ')+prior:tr('当前接线','Current binding')
  let out=section(['move','batch','focus'],73,91,
    middle(103,lead,C.muted,18)+middle(142,chosen,C.active,26,700))
  out+=section(['expect'],179,132,
    middle(212,tr('映射后','Mapped')+'  /  '+tr('原理图','Schematic'),C.muted,19)+
    middle(251,p.mapped+(p.ok?'     =     ':'     ≠     ')+p.expected,passColor(p.ok),27,700)+
    middle(288,p.sid+'.'+p.pin+'   →   '+p.expected,C.fg,20))
  out+=section(['diff'],326,76,
    middle(356,tr('六个引脚的差异总数','Mismatches across all six pins'),C.muted,18)+
    middle(387,total+' / '+r.pins.length,passColor(total===0),24,700))
  return out
}

function schematicPanel(frame,r,L,edited,fact,position) {
  const tr=(zh,en)=>L?en:zh
  const {beat,key,pair,travel,j}=schematicFocus(frame,r,edited,position)
  const p=r.pins.find(v=>v.id===key)
  // Columns follow the layout devices, but each cell comes from the bound
  // schematic device. Never fill the target table with a student's wiring.
  const cells=frame.layout.devices.map(d=>({device:d.id,sid:r.binding.devices[d.id]}))
  const ref=lookup(frame.schematic.devices)
  let out=text(569,86,tr('原理图','Schematic'),C.muted,18)
  out+=text(569,116,tr('对应版图','Layout'),C.muted,18)
  for(const [col,d] of cells.entries()){
    const x=735+126*col, on=d.id===p?.device
    out+=text(x,86,d.sid,on?C.active:C.fg,21,'middle',700)
    out+=text(x,116,[tr('上管','Upper'),tr('下管','Lower')][col]+' '+d.device,on?C.active:C.muted,18,'middle')
  }
  out+=line(564,128,924,128)
  for(const [row,pin] of Object.keys(names).entries()){
    const y=edited?157+39*row:164+55*row
    const on=pair===pin||p?.pin===pin
    out+=text(572,y,pin+'  '+names[pin][L],on?C.active:C.fg,19)
    for(const [col,d] of cells.entries()){
      const x=735+126*col,active=on&&(pair===pin||p?.device===d.device)
      const value=ref[d.sid].pins[pin]
      const visible=edited||pin==='G'||(pin==='D'?beat!=='gate':beat==='compare'||beat==='power'||(beat==='ground'&&col===0))
      // Omit unrevealed targets entirely, including from accessible text.
      out+='<g data-target="'+d.sid+'.'+pin+'" data-active="'+active+'">'
      out+=box(x-53,y-(edited?23:27),106,edited?32:41,active?'#374443':C.dark,8,active?C.active:C.grid)
      out+=text(x,y+1,visible?value:pin==='S'&&beat!=='gate'&&beat!=='drain'?'?':'–',
        active?C.active:visible?C.cyan:C.dim,edited?20:24,'middle',700)+'</g>'
    }
  }
  if(edited) {
    const n=r.compare.mismatch_count
    const evidence=(id,y,label,content)=>{
      const on=fact===id
      return '<g data-proof="'+id+'"'+(on?' aria-current="true"':'')+'>'+
        box(563,y-28,362,43,on?'#294959':C.dark,9,on?C.active:C.grid)+
        text(575,y,label,on?C.active:C.muted,18)+content+'</g>'
    }
    // A repaired pin can now match even if other pins are still wrong.
    return out+evidence('goal',286,tr('目标','Target'),
      text(912,286,p.sid+'.'+p.pin+'  →  '+p.expected,C.cyan,20,'end',650))+
      evidence('actual',337,tr('实接','Actual'),
        text(912,337,p.id+'  →  '+p.net+'  →  '+p.mapped,C.fg,20,'end',650))+
      evidence('verdict',388,tr('错脚总数','Wrong pins'),
        text(842,388,p.mapped+(p.ok?' = ':' ≠ ')+p.expected,passColor(p.ok),20,'end',650)+
        line(855,372,855,390,C.muted)+text(912,388,n+' / '+r.pins.length,passColor(n===0),20,'end',650))
  }
  out+=box(561,313,366,90,C.dark,10,C.grid)
  if(beat==='ask')return out+middle(349,tr('两个源极的目标相同吗？','Do both sources share a net?'),C.active,21)+
    middle(382,tr('先猜，再核对原理图','Predict, then check the schematic'),C.muted,18)
  if(beat==='compare')return out+middle(349,
    tr('按器件和引脚查目标','Find the target by device and pin')+'   '+(j+1)+' / 6',C.muted,18)+
    middle(384,p.id+'   →   '+p.sid+'.'+p.pin+'   →   '+p.expected,C.active,23,700)
  if(pair) {
    const net=ref[cells[0].sid].pins[pair]
    out+=middle(345,pair==='G'?tr('共用输入','Shared input'):tr('共用输出','Shared output'),C.muted,18)
    for(const [k,d] of cells.entries()){
      const dir=k?1:-1
      const a=744+dir*66,z=a-dir*45*travel
      out+=text(744+dir*116,383,d.sid+'.'+pair,C.fg,21,'middle')
      out+=line(a,376,z,376,C.active,3)+dot(z,376,4,C.active)
    }
    return out+middle(384,net,C.active,26,700)
  }
  const lead=beat==='ground'?tr('上管目标 · 地线','Upper target · ground'):tr('下管目标 · 电源','Lower target · power')
  const tip=692+104*travel
  return out+middle(345,lead,C.muted,18)+text(636,383,p.sid+'.S',C.fg,22,'middle')+
    line(692,376,tip,376,C.active,3)+dot(tip,376,5,C.active)+text(852,384,p.expected,C.active,24,'middle',700)
}

function panel(frame,r,id,t,L,edited,source,fact,position) {
  if(id==='feedback')return feedbackPanel(frame,r,L,fact)
  if(id==='schematic')return schematicPanel(frame,r,L,edited,fact,position)
  if(id==='purpose'||id==='ports')return intentPanel(frame,r,id,t,L)
  if(['schEdge','schGraph','layEdge','layGraph'].includes(id))return pinGraph(frame,r,id,t,L)
  if(id==='layers'||id==='deviceShapes')return layersPanel(frame,r,id,t,L)
  if(['inventory','degree','netSet'].includes(id))return incidentPanel(frame,r,id,t,L)
  if(id==='netFill')return netFillPanel(frame,r,L,edited,fact,position)
  if(id==='faultCount')return completeSetPanel(r,id,t,L)
  if(id==='translate')return translatePanel(frame,r,t,L)
  if(id==='typeGuard'||id==='ready')return guardPanel(frame,r,id,t,L)
  if(id==='pinset'||id==='missing')return pinsetPanel(frame,r,id,t,L)
  if(id==='decision')return branchPanel(frame,r,t,L)
  if(id==='sources')return sourcePanel(r,t,L)
  if(id==='swap')return sourceQuestion(r,t,L,edited)
  if(id==='scorePredict')return scoreQuestion(r,t,L)
  if(id==='swapProof')return tallyPanel(source,r,L,edited,fact,position)
  if(id==='restorePair')return edited&&r.ok?transferPanel(r,L,fact):repairPanel(repairPlan(source,r),L,edited,fact,position)
  if(id==='golden')return countPanel(r,t,L)
  if(id==='gate')return andPanel(frame,r,id,t,L)
  if(id==='faultGolden'){
    if(t<.43)return gateRows(r,t,L,edited,true)
    return andPanel(frame,r,id,(t-.43)/.57,L)
  }
  if(id==='fault'){
    if(!edited)return faultQuestion(frame,r,t,L)
    const p=issue(r,frame), k=phase(t,.13,.48)
    let prompt=middle(100,L?'Your layout pin':'你的版图引脚',C.muted,19)
    prompt+=middle(143,p.id,C.fg,29)
    prompt+=line(744,159,744,159+42*k,C.active,3)+dot(744,159+42*k,5,C.active)
    prompt+=show(box(625,208,238,54,C.dark,10,C.grid)+middle(244,p.net,C.active,25),t,.30,.51)
    prompt+=show(middle(321,'binding[ '+p.net+' ]  =  ?',C.fg,21),t,.49,.68)
    return prompt+show(banner(390,L?'Which schematic net?':'实际映射到哪条网？',C.active),t,.66,.85)
  }
  if(id==='faultTrace')return faultDetails(frame,r,t,L)
  if(id==='faultReport')return gateRows(r,t,L,edited,false)
  if(id==='limits')return limitsPanel(r,t,L)

  const tr=(zh,en)=>L?en:zh
  const c=r.compare
  let out=''
  const pair=(y,label,value,color=C.fg)=>text(568,y,label,C.muted,19)+text(918,y,value,color,21,'end',650)
  if (id==='predict') {
    out+=middle(101,tr('版图清单','Layout inventory'),C.muted,19)
    for(const [i,v] of [r.recognize.count,r.extract.count].entries()) {
      const x=650+187*i
      out+=box(x-83,124,166,150,C.dark,11,C.grid)
      out+=show(text(x,209,v,C.cyan,64,'middle',700),t,.15+.19*i,.35+.19*i)
      out+=text(x,249,i?tr('网络','Nets'):tr('晶体管','Transistors'),C.fg,20,'middle')
    }
    return out+show(middle(336,tr('能断定每一脚都接对了吗？','Is every pin connected correctly?'),C.active,21),t,.52,.74)
  }
  if(id==='recognize') return recognitionPanel(frame,r,t,L)
  if(id==='extract') {
    out+=pair(92,tr('网络','Net'),tr('组成图形','Shapes'),C.muted)
    r.extract.nets.forEach((net,i)=>{
      const y=145+55*i, active=i===indexed(t,4)
      if(active) out+=box(561,y-32,366,45,C.active,9,'none',.09)
      out+=text(572,y,net.id,active?C.active:C.fg,20)
      out+=show(text(914,y,net.shapes.join(' + '),active?C.active:C.muted,18,'end'),t,i*.22,i*.22+.16)
    })
    return out+show(banner(388,`${tr('网络总数','Extracted nets')}    ${r.extract.count}`),t,.82,.97)
  }
  if(id==='bind'){
    out+=pair(88,tr('版图','Layout'),tr('原理图','Schematic'),C.muted)
    const pairs=r.binding.device_pairs.concat(r.binding.net_pairs)
    pairs.forEach(([name,sid],i)=>{
      const y=132+46*i+(i>=2?13:0), active=indexed(t,6)===i
      if(active) out+=box(560,y-30,368,41,C.active,8,'none',.09)
      if(i===2) out+=line(567,205,923,205)
      out+=text(575,y,name,active?C.active:C.fg,20)
      const u=phase(t,.147*i,.147*i+.13)
      out+=line(685,y-6,685+112*u,y-6,active?C.active:C.grid)
      out+=group(text(794,y+1,'→',active?C.active:C.muted,23)+text(913,y,sid,active?C.active:C.cyan,21,'end'),u)
    })
    return out
  }
  if(id==='match'){
    r.match.matched.forEach((row,i)=>{
      const y=82+i*126, on=i===indexed(t,2)
      out+=box(564,y,360,112,C.dark,10,on?C.active:C.grid)
      out+=text(584,y+37,row.layout,C.fg,24)+text(873,y+37,row.schematic,C.fg,24,'end')
      const type=row.type.toUpperCase()
      out+=text(584,y+83,type,C.muted,20)+text(873,y+83,type,C.muted,20,'end')
      out+=show(text(728,y+83,'=',C.cyan,24,'middle')+check(899,y+75,row.ok),t,.07+.39*i,.29+.39*i)
    })
    return out+show(banner(388,tr('2 对类型相同   ·   引脚待查','2 types agree   ·   Pins pending'),C.active,20),t,.71,.91)
  }
  if(id==='scan'){
    const idx=indexed(t,r.pins.length)
    out+=text(568,91,tr('引脚','Pin'),C.muted,18)
    out+=text(718,91,tr('映射后','Mapped'),C.muted,18,'middle')
    out+=text(848,91,tr('应接','Expected'),C.muted,18,'middle')
    r.pins.forEach((p,i)=>{
      const y=132+40*i, active=i===idx
      if(active) out+=box(562,y-28,363,38,C.active,7,'none',.09)
      out+=text(571,y,p.id,active?C.active:C.fg,20)
      out+=text(848,y,p.expected,C.muted,20,'middle')
      if(i<=idx) {
        out+=text(718,y,p.mapped,passColor(p.ok),20,'middle')
        out+=check(904,y-7,p.ok)
      }
    })
    const n=r.pins.slice(0,idx+1).filter(p=>!p.ok).length
    return out+banner(390,tr(`已查 ${idx+1} / 6     差异 ${n}`,`Checked ${idx+1} / 6     Errors ${n}`),n?C.bad:C.cyan)
  }
  if(id==='scope'){
    out+=banner(108,`ok = ${r.ok?'True':'False'}`,passColor(r.ok),26)
    out+=pair(173,tr('匹配器件','Matched devices'),r.match.count)
    out+=pair(217,tr('匹配网络','Matched nets'),c.matched_net_count)
    out+=pair(261,tr('引脚差异','Pin mismatches'),c.mismatch_count,passColor(r.ok))
    out+=line(563,291,925,291)
    out+=show(middle(337,tr('适用范围','Scope'),C.active,20)+middle(379,tr('本例只核对已标注的连接','Only annotated connections tested'),C.fg,20),t,.2,.52)
    return out
  }
  return tracePanel(frame,r,id,t,L,edited)
}
export function scene(s,id,t,L=0,fact=null,beat=null) {
  t=clamp(t)
  if(!beat&&id==='restorePair'&&isDemo(s))beat=repairTake(t)
  const frame=frameInput(s,id,t,beat), r=solve(frame)
  const item=cues(s).find(q=>q.id===id)
  // Direct scene previews have no speech events. Approximate a position
  // in the same set of translated facts used by the live player.
  if(!fact&&item?.facts) {
    const lang=L?'en':'zh'
    let offset=Math.min(item.text[L].length-1,Math.floor(t*item.text[L].length))
    fact=item.facts.find(f=>(offset-=f[lang].length)<0)?.id
  }
  const title=item?.title[L] || meta.title[L]
  const head=box(542,9,405,412,C.panel,14)+text(563,39,title,C.fg,L?21:23,'start',700)
    +line(562,55,925,55)+line(562,55,562+363*t,55,C.cyan,2)
  const edited=!isDemo(s)
  const position=item?.beats?(beat??previewBeat(item.beats,t)):null
  return `<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">${board(frame,r,id,t,L,edited,position,fact)}<g class="readout">${head}${panel(frame,r,id,t,L,edited,s,fact,position)}</g></g>`
}
