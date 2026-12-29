"""Check a Web Speech player's cue clock offline with Playwright's virtual time.

Run this file to test the supplied path exercise. To adapt it, create a Clock
before navigating on a disposable page, then bind the controls as in demo().
This is a callback test; no utterance is sent to a real voice service.
"""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple


class Frame(NamedTuple):
    step: str
    value: object
    position: float  # fraction of one cue, not of the whole lesson
    caption: str
    playing: bool
    retry: bool


INSTALL = """(() => {
  const q = [], active = new Set(), synth = window.speechSynthesis;
  synth.speak = u => { active.add(q.length); q.push(u); };
  synth.cancel = () => active.clear();
  window.__speechClock = {
    snapshot: () => ({texts:q.map(u=>u.text), active:[...active]}),
    send(i,kind,f) {
      const u = q[i], n = u.text.length;
      const event = new Event(kind);
      const k = typeof f==='string' ? u.text.indexOf(f) : Math.floor(n*f);
      if (typeof f==='string' && (k<1 || k!==u.text.lastIndexOf(f)))
        throw Error('Use a unique, noninitial clause');
      Object.defineProperty(event, 'charIndex', {value:k});
      if (kind==='end'||kind==='error') active.delete(i);
      u.dispatchEvent(event);
      return k/n;
    }
  };
})()"""


class Clock:
    def __init__(self, page):
        self.page, self.errors, self.trace = page, [], {}
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        page.clock.install(time=start)
        page.clock.pause_at(start + timedelta(minutes=1))
        page.add_init_script(INSTALL)

    def check(self, label, ok, detail):
        if not ok or self.errors:
            raise AssertionError(f"{label}: {detail!r}, progress={self.trace}, errors={self.errors}")

    def audio(self):
        return self.page.evaluate("() => __speechClock.snapshot()")

    def send(self, i, kind, fraction=0):
        return self.page.evaluate("args => __speechClock.send(...args)", [i, kind, fraction])

    def sample(self, name, ms=0, *, retry=False):
        if ms:
            self.page.clock.run_for(ms)
        v = self.read()
        self.trace[name] = round(v.position, 4)
        self.check(name, v.playing and v.step == self.initial.step and v.value == self.initial.value
                   and v.caption == self.initial.caption and 0 <= v.position <= 1
                   and v.retry == retry, v)
        return v.position

    def begin(self, *, read, toggle, retry, value, phrase, step="feedback", tolerance=.04):
        """Call once, paused at the start of an edited cue. Use a new page for each test."""
        self.read, self.toggle, self.retry, self.tol = read, toggle, retry, tolerance
        a = self.initial = read()
        self.check("paused edit", a.step == step and a.value == value and not a.playing
                   and not a.retry and phrase and phrase in a.caption and 0 <= a.position <= tolerance
                   and not self.audio()["texts"], a)
        toggle()
        self.sample("play")
        audio = self.audio()
        self.check("edited speech", audio == {"texts": [a.caption], "active": [0]}, audio)

    def again(self, i, position):
        self.retry()
        now, a = self.sample("retry" + str(i)), self.audio()
        self.check("retry position", abs(now - position) <= self.tol, now)
        self.check("retry current sentence", len(a["texts"]) == i + 1 and a["active"] == [i]
                   and a["texts"][i] and self.initial.caption.endswith(a["texts"][i]), a)
        return a["texts"][i]

    def stale(self, i):
        before = self.read(), self.audio()
        for kind in ("start", "boundary", "end", "error"):
            self.send(i, kind, .98)
            after = self.read(), self.audio()
            self.check(f"stale {i} {kind}", before == after, (before, after))

    def sequence(self, following, phrase, *, queued_ms=650, timeout_ms=2300):
        """Delay, missing boundaries, reordered indices, error, timeout, two retries, pause."""
        queued = self.sample("queued", queued_ms)
        self.check("moved before start", queued == self.initial.position, queued)
        self.send(0, "start")
        early = self.sample("start", 650)
        self.check("no word events", queued < early < .35, early)
        expected = self.send(0, "boundary", .46)
        mid = self.sample("word", 32)
        self.check("missed boundary", abs(mid - expected) <= self.tol, (mid, expected))
        for f in (.46, .10, -1, 1, 2):
            self.send(0, "boundary", f)
        late = self.sample("late", 900)
        self.check("late boundary", mid < late < .82, late)
        self.send(0, "error")
        fallback = self.sample("error", 640, retry=True)
        self.check("caption clock", late < fallback < 1 and not self.audio()["active"], fallback)
        self.stale(0)
        self.again(1, fallback)
        self.stale(0)
        held = self.sample("waiting", queued_ms)
        self.check("retry moved before start", round(held, 4) == self.trace["retry1"], held)
        dropped = self.sample("timeout", timeout_ms - queued_ms + 640, retry=True)
        self.check("no start recovery", held < dropped < 1 and not self.audio()["active"], dropped)
        self.again(2, dropped)
        self.stale(1)
        self.send(2, "start")
        self.send(2, "end")
        self.stale(2)
        v, a = self.read(), self.audio()
        self.check("continue once", v.step == following and v.value == self.initial.value
                   and phrase and phrase in v.caption and not v.retry and v.playing
                   and len(a["texts"]) == 4 and a["texts"][3] == v.caption and a["active"] == [3], (v, a))
        self.toggle()
        paused = self.read()
        self.stale(3)
        self.page.clock.run_for(timeout_ms + 50)
        self.check("pause", not paused.playing and not self.audio()["active"]
                   and paused == self.read() and self.audio()["texts"] == a["texts"], self.read())
        return self.trace

    def interrupt(self, suffix, *, gap_ms=0, warmup_ms=350):
        """Repeat on fresh pages at gaps of 0 and 32 ms. Supply the hand-checked clause."""
        self.send(0, "start")
        old = self.sample("speaking", warmup_ms)
        expected = self.send(0, "boundary", suffix)
        self.check("need a later clause", old + self.tol < expected, (old, expected))
        if gap_ms:
            self.page.clock.run_for(gap_ms)
        self.send(0, "error")
        stopped = self.sample("error", 48, retry=True)
        text = self.again(1, stopped)
        self.check("boundary then error", abs(stopped - expected) <= self.tol and text == suffix,
                   (gap_ms, expected, stopped, text, suffix))
        return self.trace

    def no_end(self, following, *, budget_ms, fraction=.70):
        """A boundary may arrive without start. Bound the wait when end is lost."""
        expected = self.send(0, "boundary", fraction)
        got = self.sample("word", 32)
        self.check("boundary without start", abs(got - expected) <= self.tol, got)
        self.page.clock.run_for(budget_ms)
        v, a = self.read(), self.audio()
        self.check("missing end", v.step == following and v.value == self.initial.value
                   and v.retry and v.playing and not a["active"] and len(a["texts"]) == 1, (v, a))
        self.stale(0)
        return self.trace


def demo(browser, path):
    for case in ("sequence", "same frame", "next frame", "no end"):
        p = browser.new_page(viewport={"width": 320, "height": 680})
        try:
            p.context.set_offline(True)
            p.set_default_timeout(3000)
            clock = Clock(p)
            p.goto(path.as_uri())
            p.click('[data-w="6"]')

            def read():
                v = Frame(p.get_attribute("#stage", "data-step"), p.text_content("#w"),
                          p.evaluate("document.getElementById('position').value"),
                          p.inner_text("#caption"), "暂停" in p.inner_text("#play"),
                          p.is_visible("#retry"))
                if v.step == "feedback":
                    # The estimate may run ahead. Check each proof against its actual edges.
                    # check_delivery.py also injects a known word and demands the correct proof.
                    proof = p.inner_text("#proof")
                    expected = {"改动的边 A → T · 6": [False, True, False],
                                "经过 A · 2 ＋ 6 ＝ 8": [True, True, False],
                                "直接到 T · 7": [False, False, True]}.get(proof)
                    lit = p.locator("path.edge").evaluate_all(
                        "paths => paths.map(p => p.classList.contains('best'))")
                    clock.check("highlight", lit == expected, (v, proof, lit, expected))
                return v

            clock.begin(read=read, toggle=lambda: p.click("#play"), retry=lambda: p.click("#retry"),
                        value="6", phrase="权重改为 6。经过 A 的代价变为 8，直达仍是 7")
            if case == "sequence":
                clock.sequence("compare", "2 加 6，等于 8。直达的代价是 7。直达，总代价 7", timeout_ms=1800)
            elif case == "no end":
                clock.no_end("compare", budget_ms=4800)
            else:
                clock.interrupt("经过 A 的代价变为 8，直达仍是 7。", gap_ms=0 if case == "same frame" else 32)
            print("PASS", case, clock.trace)
        finally:
            p.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Local Chromium or Edge executable")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser, headless=True)
        try:
            demo(browser, Path(__file__).resolve().parents[1] / "assets" / "route.html")
        finally:
            browser.close()
