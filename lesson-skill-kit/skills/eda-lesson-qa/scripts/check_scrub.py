"""Validate return-to-tick gestures on a real horizontal HTML range control.

Only the built-in sample depends on the markup of assets/scrub.html. See
references/scrub.md for adapting watch(), events() and verify() to a player.
"""
import argparse
import math
from pathlib import Path
from typing import NamedTuple, Optional


class Frame(NamedTuple):
    tick: float
    step: str
    playing: bool
    evidence: object  # e.g. precise position, highlighted row, selected answer
    starts: Optional[int] = None  # optional cumulative requests, see verify()


def watch(page, selector):
    """Install once per page load, before the first gesture; use events after release."""
    page.evaluate("""selector=>{
      const node=document.querySelector(selector)
      if(!node||node.type!=='range')throw Error('Expected a native range input')
      let active
      const log=window.__qaScrub=[]
      for(const kind of ['pointerdown','input','change','pointerup','pointercancel']){
        window.addEventListener(kind,e=>{
          if(!e.isTrusted)return
          if(kind==='pointerdown'){
            if(e.target!==node||!e.isPrimary||e.button)return
            log.length=0;active=e.pointerId
          }else if(kind.startsWith('pointer')){
            if(active!==e.pointerId)return
            active=undefined
          }else if(e.target!==node)return
          log.push([kind,node.valueAsNumber])
        },true)
      }
    }""",selector)


def events(page):
    """Consume this gesture's trace so an undelivered drag cannot reuse it."""
    return page.evaluate("window.__qaScrub.splice(0)")


def verify(before, trace, released, *, target=None, no_change=False, canceled=False, late=None):
    """Check one gesture. A missing or off-target gesture is inconclusive (ValueError).
    target=None means an exact return. For a jump provide the intended Frame.
    If starts is supplied, expect a single fresh launch when resuming and none
    when paused. Use a frozen media clock for position-sensitive comparisons.
    """
    names=[n for n,_ in trace]
    stops=[(i,n,v) for i,(n,v) in enumerate(trace) if n in ('pointerup','pointercancel')]
    if (not names or names[0]!='pointerdown' or names.count('pointerdown')!=1 or
            len(stops)!=1 or stops[0][1]!=('pointercancel' if canceled else 'pointerup') or
            not all(math.isfinite(v) for _,v in trace)):
        raise ValueError(('incomplete gesture',trace))
    at,_,_=stops[0]
    values=[v for n,v in trace[:at] if n=='input']
    if trace[0][1]!=before.tick or not any(v!=before.tick for v in values):
        raise ValueError(('missing excursion',trace))
    # The player may rewrite the slider during pointerup, before our listener.
    # The final input contains the user's last drag position.
    if not canceled and values[-1]!=(target or before).tick:
        raise ValueError(('different tick',trace))
    if no_change and 'change' in names:
        raise ValueError(('change delivered',trace))
    if target is not None and (canceled or before.tick==target.tick):
        raise ValueError('target is only for a jump to a different tick')
    expected=target or before
    if before.starts is not None:
        expected=expected._replace(starts=before.starts+int(expected.playing))
    for name,observed in (('release',released),('late',late)):
        if observed is None and name=='late':
            continue
        changed=[k for k in Frame._fields if getattr(observed,k)!=getattr(expected,k)]
        if changed:
            raise AssertionError(name+' '+', '.join(changed),expected,observed,trace)
    return len(values),names.count('change')


# Freeze only the demo's animation callbacks. The browser handles range events.
INIT="""window.callbacks=[]
window.requestAnimationFrame=f=>callbacks.push(f)
window.cancelAnimationFrame=()=>{}"""
VIEW="""()=>{
 const g=id=>document.getElementById(id)
 return [+g('seek').value, g('cue').dataset.step, g('play').getAttribute('aria-pressed')==='true',
   [g('time').textContent,g('cue').textContent,g('reason').textContent,
    document.querySelector('#answers [aria-pressed=true]')?.id||'',
    document.querySelector('.hot')?.id||''], callbacks.length]
}"""


def move(page,tick,touch=False,cancel=False):
    bar=page.locator('#seek')
    bar.evaluate("s=>s.scrollIntoView({block:'center'})")
    rect=bar.bounding_box()
    # Standard Chromium horizontal thumb. Confirm actual input values in verify().
    def x(k):
        return rect['x']+7.5+(rect['width']-15)*k/12
    y=rect['y']+rect['height']/2
    origin=int(bar.input_value())
    if touch:
        session=page.context.new_cdp_session(page)
        def send(kind,k):
            points=[] if kind in ('End','Cancel') else [dict(x=x(k),y=y,id=1)]
            session.send('Input.dispatchTouchEvent',{'type':'touch'+kind,'touchPoints':points})
        send('Start',origin)
        send('Move',2)
        if tick!=2:
            send('Move',tick)
        send('Cancel' if cancel else 'End',tick)
        session.detach()
    else:
        page.mouse.move(x(origin),y)
        page.mouse.down()
        page.mouse.move(x(2),y,steps=3)
        if tick!=2:
            page.mouse.move(x(tick),y,steps=3)
        page.mouse.up()


# Each injection affects only the sample held in memory.
FAULTS={
    'only-change':("finish(type==='pointercancel')","seek.onchange=()=>finish(false)","pause","release"),
    'round':("state={...saved,playing:false}","state={...saved,time:tick,playing:false}","pause","release step"),
    'forget':("state={...saved,playing:false}","state={...saved,answer:'',playing:false}","pause","release evidence"),
    'silent':("if(saved.playing&&state.time<end)resume()","void 0","play","release playing"),
    'auto':("if(saved.playing&&state.time<end)resume()","resume()","pause","release playing"),
    'twice':("if(saved.playing&&state.time<end)resume()","if(saved.playing){resume();resume()}","play","release starts"),
    'replay':("trace.result=cancel","if(state.time===end)go(0);trace.result=cancel","end","release tick"),
    'old':("if(mine!==run)return","void 0","play","late"),
}


def selftest(browser):
    src=(Path(__file__).resolve().parent.parent/'assets/scrub.html').read_text()
    for width,touch in [(960,False),(320,True)]:
        cases=['pause','play','jump','end','key']+(['cancel'] if touch else list(FAULTS))
        for case in cases:
            mode=case
            html=src
            expected=None
            if case in FAULTS:
                old,new,mode,expected=FAULTS[case]
                assert html.count(old)==1
                html=html.replace(old,new)
            page=browser.new_page(viewport={'width':width,'height':900},has_touch=touch)
            page.set_default_timeout(3000)
            page.context.set_offline(True)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            try:
                page.evaluate(INIT)
                page.set_content(html)
                watch(page,'#seek')
                if touch:
                    page.click('#lang')
                page.click('#detour')
                def read():
                    return Frame(*page.evaluate(VIEW))
                assert read().evidence[3]=='detour' and read().step=='question'
                if mode=='key':
                    page.locator('#seek').press('ArrowRight')
                    assert read().tick==7 and not read().playing and read().step=='work'
                    assert not errors
                    print('PASS',width,mode)
                    continue
                if mode in ('play','jump','end'):
                    page.click('#play')
                before=read()
                assert before.tick==6 and before.evidence[0].startswith('5.80')
                target=None
                if mode in ('jump','end'):
                    jump=mode=='jump'
                    if jump:
                        caption='S → T costs 7.' if touch else '直达 S → T，代价为 7。'
                    else:
                        caption='Best route S → A → T costs 6.' if touch else '最短路线 S → A → T，代价为 6。'
                    reason='Use “Question” to answer again.' if touch else '点「回到题目」可以重新作答。'
                    target=Frame(2 if jump else 12,'straight' if jump else 'end',jump,
                                 [('2' if jump else '12')+'.00 s / 12 s',caption,reason,'','direct' if jump else 'via'])
                move(page,target.tick if target else (2 if mode=='cancel' else 6),touch,mode=='cancel')
                after=read()
                trace=events(page)
                late=None
                if before.playing:
                    page.evaluate("callbacks[0](performance.now()+4200)")
                    late=read()
                if errors:
                    raise RuntimeError(str(errors))
                try:
                    counts=verify(before,trace,after,target=target,late=late,
                                  no_change=mode in ('pause','play'),canceled=mode=='cancel')
                except AssertionError as err:
                    if not expected or not err.args[0].startswith(expected):
                        raise
                    print('DETECTED',case,err.args[0])
                else:
                    if expected:
                        raise AssertionError('Missed '+case)
                    if after.playing:
                        page.evaluate("callbacks.at(-1)(performance.now()+350)")
                        assert read().evidence[0]!=after.evidence[0], 'stalled'
                    assert not page.evaluate("document.documentElement.scrollWidth>innerWidth")
                    print('PASS',width,mode,'input/change',counts)
            finally:
                page.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Path to Chromium')
    args=parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.browser)
        try:
            selftest(browser)
        finally:
            browser.close()
    print('PASS')
