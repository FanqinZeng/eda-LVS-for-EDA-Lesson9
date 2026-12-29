"""Test a short advance then stall, or a late recovery, in an offline lesson.
Each probe needs a fresh disposable Chromium page. See references/stall.md.
"""
import argparse
import math
from typing import NamedTuple
from urllib.parse import quote
if __package__:
    from .check_clock import Clock
else:
    from check_clock import Clock


class Line(NamedTuple):
    speech: str
    view: object  # Independently expected caption and diagram evidence.


class StallClock(Clock):
    """Install before navigation. A resolved play() starts one controllable track."""
    def __init__(self, page):
        super().__init__(page)
        page.add_init_script("""(()=>{
          window.__qaTakes=[];
          window.Audio=class {
            constructor(src){this.src=src;this.currentTime=0;this.paused=true;this.playbackRate=1}
            play(){__qaTakes.push(this);this.paused=false;return Promise.resolve()}
            pause(){this.paused=true}
          };
        })()""")


def probe(clock, *, start, read, current, following, drift_ms, watch_ms, deadline_ms,
          hold_ms, resume_at=None):
    """Two consecutive spoken lines. Resume at a media time (s) inside line two,
    or leave the first one stuck. All *_ms other than drift are wall times.
    """
    if (not all(type(v) is int for v in (drift_ms, watch_ms, deadline_ms, hold_ms))
            or not 0 < drift_ms < watch_ms < deadline_ms or watch_ms < 64 or hold_ms < 0
            or not current.speech.strip() or not following.speech.strip()
            or current.view == following.view
            or resume_at is not None and not math.isfinite(resume_at)):
        raise ValueError("Supply two distinguishable views and valid observation times")
    page = clock.page
    clock.read = read

    def sample(label, line, spoken=(), active=None):
        audio = clock.audio()
        view = read()
        takes = page.evaluate("() => __qaTakes.map(a => [a.paused,a.currentTime])")
        clock.trace[label] = takes
        clock.check(label + " recording", len(takes) == 1 and takes[0][0] == bool(spoken), takes)
        clock.check(label + " view", view == line.view, (view, line.view))
        clock.check(label + " speech", audio == dict(texts=[s.speech for s in spoken],
                    active=[] if active is None else [active]), audio)
        return takes[0][1]

    start()
    at = sample("start", current)
    page.evaluate("d=>__qaTakes[0].currentTime+=d", drift_ms / 1000)
    page.clock.run_for(32)
    moved = sample("small advance", current)
    clock.check("advance", moved > at, (at, moved))
    page.clock.fast_forward(watch_ms - 32)
    sample("first check", current)

    if resume_at is not None:
        if resume_at <= moved:
            raise ValueError("Choose a later position inside the next line")
        page.evaluate("s=>__qaTakes[0].currentTime=s", resume_at)
        page.clock.fast_forward(deadline_ms - watch_ms)
        landed = sample("recovered", following)
        clock.check("resume position", landed == resume_at, landed)
        return clock.trace

    page.clock.fast_forward(deadline_ms - watch_ms)
    sample("fallback", current, [current], 0)
    clock.send(0, "start")
    clock.send(0, "boundary", .67)
    page.clock.run_for(32)
    sample("speaking", current, [current], 0)
    clock.send(0, "end")
    if hold_ms:
        sample("hold start", current, [current])
        mid = hold_ms // 2
        if mid:
            page.clock.fast_forward(mid)
            sample("hold midpoint", current, [current])
        if hold_ms - 1 > mid:
            page.clock.fast_forward(hold_ms - 1 - mid)
            sample("before reveal", current, [current])
    page.clock.run_for(20)
    sample("next", following, [current, following], 1)
    clock.send(1, "start")
    clock.stale(0)
    page.evaluate("()=>{const a=__qaTakes[0];a.onerror?.();a.onended?.()}")
    page.clock.run_for(32)
    sample("stale", following, [current, following], 1)
    # An obsolete end event might have scheduled a second reveal timer.
    if hold_ms:
        page.clock.fast_forward(hold_ms)
        sample("delayed stale", following, [current, following], 1)
    return clock.trace


# One edge arrives at 4, the other at 6. Reveal only after both routes arrive.
EXAMPLE = """<!doctype html><meta charset=utf-8>
<button id=go>听一题</button><p id=line></p><output id=value></output>
<script>
const words=['两路都到齐要等多久？','等到六。']
const draw=i=>{line.textContent=words[i];value.textContent=i?'6':'4 / 6'}
go.onclick=()=>{
  const a=new Audio('times.mp3')
  let live=true
  const speak=i=>{
    draw(i)
    const u=new SpeechSynthesisUtterance(fault==='leak'&&!i?words.join(''):words[i])
    if(!i)u.onend=()=>{
      if(fault!=='repeat')u.onend=null
      if(fault==='hint'){
        setTimeout(()=>value.textContent='6',100)
        setTimeout(()=>value.textContent='4 / 6',200)
      }
      setTimeout(()=>speak(1),fault==='short'?230:300)
    }
    speechSynthesis.speak(u)
  }
  const fallback=()=>{
    if(!live)return
    live=false;a.pause();speak(0)
  }
  a.onerror=()=>{if(fault==='stale')draw(0);else fallback()}
  const tick=()=>{
    if(live){draw(Number(a.currentTime>=.4));requestAnimationFrame(tick)}
  }
  draw(0);a.play().then(tick)
  setTimeout(()=>{
    const at=a.currentTime
    if(fault==='miss'&&at>0)return
    setTimeout(()=>{if(fault==='replace'||a.currentTime===at)fallback()},100)
  },400)
}
</script>"""


def selftest(browser):
    for fault, resume, expected in [
        ("ok", None, None), ("ok", .5, None),
        ("miss", None, "fallback recording"), ("leak", None, "fallback speech"),
        ("hint", None, "hold midpoint view"), ("repeat", None, "delayed stale speech"),
        ("short", None, "before reveal"), ("replace", .5, "recovered recording"),
        ("stale", None, "stale view")
    ]:
        page = browser.new_page()
        try:
            page.context.set_offline(True)
            clock = StallClock(page)
            page.add_init_script("window.fault=" + repr(fault))
            page.goto("data:text/html," + quote(EXAMPLE))
            try:
                probe(clock, start=lambda: page.evaluate("go.click()"),
                      read=lambda: page.evaluate("[line.innerText, value.innerText]"),
                      current=Line("两路都到齐要等多久？", ["两路都到齐要等多久？", "4 / 6"]),
                      following=Line("等到六。", ["等到六。", "6"]),
                      drift_ms=20, watch_ms=400, deadline_ms=550, hold_ms=300, resume_at=resume)
            except AssertionError as exc:
                if not expected or not str(exc).startswith(expected) or clock.errors:
                    raise
            else:
                if expected:
                    raise AssertionError("Undetected fault " + fault)
            print(fault, "recovery" if resume else "stall", expected or "OK")
        finally:
            page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Path to a Chromium-based browser")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=args.browser)
        try:
            selftest(browser)
        finally:
            browser.close()
    print("PASS")
