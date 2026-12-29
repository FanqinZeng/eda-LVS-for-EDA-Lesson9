"""Probe bilingual Web Speech players at the instant of a language switch.

Use a fresh offline Playwright page and the sibling Clock before navigation.
This tests speech requests and observable feedback, not audible playback.
"""
import argparse
from pathlib import Path
from typing import NamedTuple
if __package__:
    from .check_clock import Clock
else:
    from check_clock import Clock


class View(NamedTuple):
    step: str
    value: object
    playing: bool
    caption: str
    evidence: object


# Use the existing offline queue. Simulate a voice that calls start before
# speak returns, or let Python start the request once it has observed the UI.
INSTALL = """sync => {
  const synth = window.speechSynthesis, clock = window.__speechClock;
  if (!clock || clock.languages || clock.snapshot().texts.length)
    throw Error('Use a fresh Clock before any speech');
  const hold = synth.speak.bind(synth);
  clock.languages = [];
  synth.speak = u => {
    hold(u);
    const n = clock.languages.push(u.lang) - 1;
    if (sync) clock.send(n, 'start', 0);
  };
}"""


def probe(clock, *, read, toggle, switch, value, clauses, fact, index, first,
          following, step="feedback", locales=("zh-CN", "en-US"),
          synchronous=True, gap_ms=0, next_fact=None):
    """Begin paused at an edited cue. One row per fact with the exact two
    spoken strings (including spaces). fact holds each language's expected
    evidence for the chosen index. following is (ID, expected substring) in
    the original language. next_fact optionally checks the following row of
    the same utterance after a restart. Controls do not advance virtual time.
    """
    if (type(first) is not int or first not in (0, 1)
            or type(index) is not int or not 0 < index < len(clauses)
            or any(len(row) != 2 or any(not item.strip() for item in row) for row in clauses)
            or len(fact) != 2 or len(locales) != 2 or locales[0] == locales[1]
            or (next_fact is not None and (len(next_fact) != 2 or index+1 >= len(clauses)))
            or type(gap_ms) is not int or gap_ms < 0 or type(synchronous) is not bool
            or len(following) != 2 or not all(following) or following[0] == step):
        raise ValueError("Supply two languages, a noninitial fact, a next step and a nonnegative delay")
    p = clock.page
    p.evaluate(INSTALL, synchronous)
    expected, languages = [], []
    other = 1 - first

    def tick():
        return p.evaluate("() => performance.now()")

    def words(l, k=0):
        return "".join(row[l] for row in clauses[k:])

    def check(name, l, *, playing=True, proof=True, target=fact):
        view = read()
        clock.check(name + " state", (view.step, view.value, view.playing, view.caption)
                    == (step, value, playing, words(l)), view)
        audio = clock.audio()
        langs = p.evaluate("() => __speechClock.languages")
        clock.check(name + " request", langs == languages and audio == {
            "texts": expected, "active": [len(expected)-1] if playing else []
        }, (langs, audio, languages, expected))
        if proof:
            clock.check(name + " proof", view.evidence == target[l], (view.evidence, target[l]))

    def request(name, action, l, k):
        expected.append(words(l, k))
        languages.append(locales[l])
        action()
        check(name, l, proof=k > 0)
        if not synchronous:
            clock.send(len(expected)-1, "start")
            check(name + " started", l, proof=k > 0)

    def word(request_id, prefix):
        # The mock floors fraction * length. Stay inside the intended UTF-16 unit.
        utterance = expected[request_id]
        if not utterance.startswith(prefix) or len(prefix) >= len(utterance):
            raise ValueError("Expected a word within the current request")
        cut = len(prefix.encode("utf-16-le")) // 2
        units = len(utterance.encode("utf-16-le")) // 2
        actual = clock.send(request_id, "boundary", (cut + .25) / units)
        clock.check("injected word", actual == cut/units, (actual, cut, units))
        return cut, units

    check("edited", first, playing=False, proof=False)
    request("play", toggle, first, 0)
    now = tick()
    start = word(0, "".join(row[first] for row in clauses[:index]))
    if gap_ms:
        p.clock.run_for(gap_ms)
        check("before switch", first)
    request("translated", switch, other, index)
    clock.check("switch timing", tick() == now + gap_ms, (now, gap_ms, tick()))
    if gap_ms:
        p.clock.run_for(gap_ms)
        check("translated paint", other)
        word(1, "")
        check("translated word", other)
    toggle()
    check("paused", other, playing=False)
    if gap_ms:
        # The zero-gap case still replays directly. Here, try changing the
        # language with playback paused, in both directions, before resuming.
        switch()
        check("paused switch", first, playing=False)
        switch()
        check("paused return", other, playing=False)
    request("resumed", toggle, other, index)
    if gap_ms:
        word(2, "")
        check("resumed word", other)
    request("returned", switch, first, index)
    clock.check("replay timing", tick() == now + 2*gap_ms, (now, gap_ms, tick()))
    for old in (0, 1, 2):
        for kind in ("boundary", "end", "error"):
            clock.send(old, kind, .98)
            check(f"stale {old} {kind}", first)
    p.clock.run_for(32)
    check("paint", first)
    word(3, "")
    check("returned word", first)
    if next_fact is not None:
        # Relative to the resumed utterance, not the full on-screen transcript.
        word(3, clauses[index][first])
        p.clock.run_for(32)
        check("next word", first, target=next_fact)
    clock.send(3, "end")
    clock.send(3, "end")
    view, a = read(), clock.audio()
    clock.check("continue once", view.step == following[0] and view.value == value and view.playing
                and following[1] in view.caption and a == {"texts": expected + [view.caption],
                    "active": [4]} and p.evaluate("() => __speechClock.languages") ==
                languages + [locales[first]], (view, a))
    return start


def exercise(browser, path, *, first, index, synchronous=True, gap_ms=0):
    p = browser.new_page(viewport={"width": 360, "height": 780})
    try:
        p.context.set_offline(True)
        p.set_default_timeout(3000)
        clock = Clock(p)
        p.goto(path.as_uri() + "?lang=" + ("en" if first else "zh"))
        p.click('[data-w="6"]')

        def read():
            edges = p.locator("path.edge").evaluate_all(
                "s=>s.map(e=>e.classList.contains('best'))")
            return View(p.get_attribute("#stage", "data-step"), p.text_content("#w"),
                        p.inner_text("#play") in ("暂停", "Pause"), p.text_content("#caption"),
                        (p.inner_text("#proof"), edges))

        lines = [
            ("从 A 到 T 的权重改为 6。", "The weight 𝑤 is now 6. "),
            ("经过 A 的代价变为 8，", "Via A, it costs 8. "),
            ("直达仍是 7。", "The direct route still costs 7.")]
        proof = [(("经过 A · 2 ＋ 6 ＝ 8", [True, True, False]),
                  ("Via A · 2 ＋ 6 ＝ 8", [True, True, False])),
                 (("直接到 T · 7", [False, False, True]),
                  ("Direct to T · 7", [False, False, True]))]
        return probe(clock, read=read, toggle=lambda: p.evaluate("document.getElementById('play').click()"),
                     switch=lambda: p.evaluate("document.getElementById('lang').click()"),
                     value="6", clauses=lines, fact=proof[index-1], first=first, index=index,
                     next_fact=proof[index] if index < len(proof) else None,
                     synchronous=synchronous, gap_ms=gap_ms,
                     following=("compare", ("2 加 6，等于 8", "2 plus 6 equals 8")[first]))
    finally:
        p.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Local Chromium or Edge executable")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=args.browser, headless=True)
        try:
            example = Path(__file__).resolve().parents[1]/"assets/route.html"
            for first in (0, 1):
                for index in (1, 2):
                    for sync in (True, False):
                        for ms in (0, 32):
                            stamp = exercise(b, example, first=first, index=index,
                                             synchronous=sync, gap_ms=ms)
                            print("PASS", ("zh", "en")[first], stamp,
                                  "sync" if sync else "queued", ms, flush=True)
        finally:
            b.close()
