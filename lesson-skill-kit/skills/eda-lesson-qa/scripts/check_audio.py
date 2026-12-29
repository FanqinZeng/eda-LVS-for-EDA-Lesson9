"""Probe a two-track player's language switch at individual PCM samples.
Use only on an isolated page that starts each track with new Audio().play().
See references/audio.md for the adapter contract and limits of the fake clock.
"""
import argparse
import math
from fractions import Fraction
from typing import NamedTuple
from urllib.parse import quote

class Span(NamedTuple):
    name: str
    start: tuple
    stop: tuple
    views: tuple

def points(spans, rates):
    """Compute targets independently in rational sample units, then convert once."""
    def pair(x):
        return len(x)==2 and all(type(n) is int and 0<=n<2**53 for n in x)
    if not pair(rates) or not min(rates) or not spans:
        raise ValueError('Need two positive sample rates and at least one span')
    prev=(0,0)
    for s in spans:
        if not pair(s.start) or not pair(s.stop) or len(s.views)!=2 or not all(s.views):
            raise ValueError(f'{s.name}: need two sample ranges and observable views')
        for i in (0,1):
            if not prev[i]<=s.start[i]<s.stop[i]:
                raise ValueError(f'{s.name}: missing, overlapping or unordered interval')
        prev=s.stop
        for src,dst in [(0,1),(1,0)]:
            a,b=s.start[src],s.stop[src]
            c,d=s.start[dst],s.stop[dst]
            for at in sorted({a,min(a+1,b-1),(a+b)//2,b-1}):
                target=c+Fraction(at-a,b-a)*(d-c)
                yield dict(span=s.name,src=src,sample=at,seconds=at/rates[src],
                           expected=float(target/rates[dst]),rate=rates[dst],
                           first=c/rates[dst],end=d/rates[dst],
                           before=s.views[src],after=s.views[dst])

def install(page):
    """Call before navigation. No wall-clock sleeps, network or device audio."""
    page.add_init_script(script="""(()=>{
      const calls=[],frames=new Map()
      let id=0
      window.requestAnimationFrame=f=>{frames.set(++id,f);return id}
      window.cancelAnimationFrame=k=>frames.delete(k)
      window.Audio=class{
        constructor(src){this.src=src;this.currentTime=0;this.paused=true}
        pause(){this.paused=true}
        play(){
          this.paused=false
          calls.push({src:this.src,at:this.currentTime,audio:this})
          return Promise.resolve()
        }
      }
      window.audioCheck={calls,step(){
        for(const k of [...frames.keys()]){
          const f=frames.get(k)
          frames.delete(k)
          if(f)f(performance.now())
        }
      }}
    })()""")

DRIVE="""async tests=>{
  const ui=(ADAPTER)()
  const clock=window.audioCheck, calls=clock.calls
  const snap=()=>structuredClone(ui.read())
  const log=[]
  for(const test of tests){
    const index=calls.length
    ui.start(test.src)
    if(calls.length!==index+1)throw Error('start() must request exactly one recording')
    const old=calls.at(-1)
    old.audio.currentTime=test.seconds
    await Promise.resolve()
    clock.step()
    const before=snap()
    ui.swap()
    if(calls.length!==index+2)throw Error('swap() must request exactly one new recording')
    const next=calls.at(-1)
    const times={request:next.at,sync:next.audio.currentTime}
    const sync=snap()
    await Promise.resolve()
    times.resumed=next.audio.currentTime
    const resumed=snap()
    clock.step()
    times.frame=next.audio.currentTime
    const frame=snap()
    if(calls.length!==index+2)throw Error('Unexpected extra play after swap')
    log.push({before,sync,resumed,frame,at:next.at,times,
              sources:[old.src,next.src],playing:old.audio.paused&&!next.audio.paused})
    ui.stop()
    if(!next.audio.paused)throw Error('stop() must pause the new recording')
  }
  return log
}"""

def probe(page, adapter, spans, rates, sources, tolerance=0.01):
    """Return diagnostic rows. Each nonempty errors list is a failed observation."""
    if len(sources)!=2 or sources[0]==sources[1] or not all(sources):
        raise ValueError('Give two distinct track URLs as passed to Audio')
    if not math.isfinite(tolerance) or tolerance<0:
        raise ValueError('Invalid seek tolerance in samples')
    tests=list(points(spans,rates))
    log=page.evaluate(DRIVE.replace('ADAPTER',adapter),tests)
    for row,x in zip(log,tests,strict=True):
        errors=[]
        for stage in ('before','sync','resumed','frame'):
            want=x['before' if stage=='before' else 'after']
            if row[stage]!=want: errors.append(stage)
        if row['sources']!=[sources[x['src']],sources[1-x['src']]]: errors.append('source')
        if not row['playing']: errors.append('playback')
        offsets={}
        outside=[]
        for stage,at in row['times'].items():
            if type(at) not in (float,int) or not math.isfinite(at):
                raise ValueError('Non-finite or missing playback position')
            if not x['first']<=at<x['end']: outside.append(stage)
            offsets[stage]=(at-x['expected'])*x['rate']
        if outside: errors.append('interval')
        delta=max(offsets.values(),key=abs)
        if abs(delta)>tolerance: errors.append('seek')
        row.update(test=x,errors=errors,deltaSamples=delta,offsets=offsets,outside=outside)
    return log

# A six-unit and a four-unit path converge. The two recordings ask the
# question, hold the diagram, reveal the later arrival, then clear the caption.
EXAMPLE="""<!doctype html><meta charset="utf-8">
<p id="line"></p><b id="path"></b>
<script>
const times=[[1.4,2.2,2.6,3.8,4],[1,2.2,2.5,3.9,4.1]]
const words=[['谁先到？','四先到，等到六。'],['Which arrives first?','Four first. Wait for six.']]
let audio,lang
function draw(i){
  line.textContent=i===3?'':words[lang][Number(i===2)]
  path.textContent=i<2?'4 / 6':'6'
}
function load(l,t,switched){
  lang=l
  audio=new Audio(l?'b':'a')
  audio.currentTime=t
  audio.play().then(()=>{
    if(switched&&fault==='replay'&&audio.currentTime>=times[l][2]&&audio.currentTime<times[l][3]){
      audio.currentTime=times[l][2]
    }
    const i=times[l].findLastIndex(v=>v<=audio.currentTime)
    draw(i)
    if(switched&&fault==='micro')draw(0)
    requestAnimationFrame(()=>draw(switched&&fault==='frame'?0:i))
  })
}
function change(){
  audio.pause()
  const a=times[lang],b=times[1-lang],t=audio.currentTime
  const i=a.findLastIndex(v=>v<=t)
  let seek=b[i]+(t-a[i])/(a[i+1]-a[i])*(b[i+1]-b[i])
  if(fault==='split'&&lang===1&&t===2.5)seek=1.4+1.2
  if(fault==='restart'&&i===1)seek=b[i]
  load(1-lang,seek,true)
  draw(fault==='sync'?0:i)
}
</script>"""
ADAPTER="""()=>({
 start:l=>load(l,times[l][0],false),swap:change,stop:()=>audio.pause(),
 read:()=>[line.textContent,path.textContent]
})"""
def selftest(browser):
    q=(['谁先到？','4 / 6'],['Which arrives first?','4 / 6'])
    spans=[Span('question',(33600,16000),(52800,35200),q),
           Span('hold',(52800,35200),(62400,40000),q),
           Span('answer',(62400,40000),(91200,62400),
                (['四先到，等到六。','6'],['Four first. Wait for six.','6'])),
           Span('tail',(91200,62400),(96000,65600),(['','6'],['','6']))]
    for mode,stage in [('clean',None),('split','interval'),('restart','seek'),('replay','seek'),
                       ('sync','sync'),('micro','resumed'),('frame','frame')]:
        p=browser.new_page()
        try:
            p.context.set_offline(True)
            install(p)
            p.goto('data:text/html;charset=utf-8,'+quote(EXAMPLE))
            p.evaluate('x=>window.fault=x',mode)
            rows=probe(p,ADAPTER,spans,(24000,16000),('a','b'))
            bad=[r for r in rows if r['errors']]
            print(mode,len(rows),'checks,',len(bad),'differences')
            assert len(rows)==32
            if stage is None:
                assert not bad,bad[:1]
            elif mode=='split':
                assert len(bad)==1 and set(bad[0]['errors'])=={'interval','resumed','frame'},bad
                assert abs(bad[0]['deltaSamples'])<1e-6
            else:
                if mode=='replay':
                    assert all(abs(r['offsets']['request'])<0.01 and abs(r['offsets']['resumed'])>0.01 for r in bad)
                assert len(bad)==(6 if mode in ('restart','replay') else 16)
                assert all(r['errors']==[stage] for r in bad),bad[:1]
        finally:
            p.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Path to a Chromium-based browser')
    args=parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.browser)
        try: selftest(browser)
        finally: browser.close()
    print('PASS')
