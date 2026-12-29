"""Exercise a slow but live Web Speech request beyond its estimated duration.

Run the offline demo, or call delivery() after Clock.begin() on a fresh page.
Requires the sibling check_clock.py. No speech is played or sent to a service.
"""
import argparse
from pathlib import Path
import re

if __package__:
    from .check_clock import Clock, Frame
else:
    from check_clock import Clock, Frame


def delivery(clock, *, read_fact, fact, suffix, offsets, elapsed_ms, action,
             following, min_position=0, settle_ms=80, gap_ms=32, budget_ms=None):
    """Read the on-screen proof, then finish or interrupt at a supplied clause.

    offsets are Python code-point indices in the complete edited speech BEFORE
    the target, in delivery order. A boundary at the target is added separately.
    The probe converts to UTF-16. Supply the full expected suffix and a pair
    (next cue ID, expected excerpt). Each run starts with a new Clock and page.
    gap_ms=0 interrupts before paint. For missing, budget_ms covers the words
    still to speak and the product's grace period, but not the next full step.
    """
    if action not in ("end", "pause", "retry", "again", "missing"):
        raise ValueError("Choose end, pause, retry, again or missing")
    if action == "missing" and not (type(budget_ms) is int and budget_ms > 0):
        raise ValueError("Missing end needs a positive recovery budget in milliseconds")
    if type(gap_ms) is not int or gap_ms < 0 or (gap_ms == 0 and action in ("end", "missing")):
        raise ValueError("Use a positive frame delay, or zero for a pause or error")
    full = clock.initial.caption
    offsets = list(offsets)
    cut = len(full) - len(suffix)
    if not (suffix.strip() and full.endswith(suffix) and offsets and
            offsets == sorted(set(offsets)) and all(type(i) is int for i in offsets)
            and 0 <= offsets[0] <= offsets[-1] < cut and elapsed_ms >= len(offsets)
            and following[0] and following[1] and 0 <= min_position <= 1 and settle_ms > 0):
        raise ValueError("Check the noninitial suffix, increasing word offsets, timing and next step")

    def word(i):
        # Stay inside the requested UTF-16 unit after the clock's floor().
        k = len(full[:i].encode("utf-16-le")) // 2
        return clock.send(0, "boundary", (k + .25) / units)

    def same(label, *, active, retry=False, playing=True):
        v, a = clock.read(), clock.audio()
        clock.trace[label] = round(v.position, 4)
        clock.check(label + " step", v.step == clock.initial.step and v.value == clock.initial.value
                    and v.caption == full and v.playing == playing and v.retry == retry, v)
        proof = read_fact()
        clock.check(label + " evidence", proof == fact, (proof, fact))
        clock.check(label + " request", a == {"active": active, "texts": expected}, (a, expected))
        clock.check(label + " position", first - clock.tol <= v.position <= 1, v.position)

    p, expected = clock.page, [full]
    units = len(full.encode("utf-16-le")) // 2
    clock.send(0, "start")
    for j, offset in enumerate(offsets):
        word(offset)
        p.clock.fast_forward((j+1)*elapsed_ms//len(offsets) - j*elapsed_ms//len(offsets))
    if gap_ms:
        clock.trace["word"] = round(word(cut), 4)
        p.clock.run_for(gap_ms)
        first = clock.read().position
        same("slow", active=[0])
    else:
        # A player may legitimately paint on its next frame. Interrupt now
        # and check the retained proof after the action, not before paint.
        first = clock.sample("before word")
        clock.check("live before word", clock.audio() == {"texts": expected, "active": [0]},
                    clock.audio())
        clock.trace["word"] = round(word(cut), 4)
    clock.check("insufficient lead for this scenario", first >= min_position,
                (first, min_position))

    if action == "missing":
        p.clock.run_for(budget_ms)
        v, audio = clock.read(), clock.audio()
        clock.check("slow missing end", v.step == following[0] and following[1] in v.caption
                    and v.playing and v.retry and v.value == clock.initial.value
                    and audio == {"texts": expected, "active": []}, (v, audio))
        clock.stale(0)
        return clock.trace
    if action == "pause":
        clock.toggle()
        p.clock.run_for(settle_ms)
        same("paused", active=[], playing=False)
        clock.toggle()
        expected.append(suffix)
        same("resumed", active=[1])
    elif action in ("retry", "again"):
        for index in range(2 if action == "again" else 1):
            if index:
                # A retry can start but fail before it supplies any word index.
                clock.send(index, "start")
                p.clock.run_for(settle_ms)
                same("restarted", active=[index])
            clock.send(index, "error")
            p.clock.run_for(settle_ms)
            same(f"fallback{index}", active=[], retry=True)
            clock.retry()
            expected.append(suffix)
            same(f"retry{index+1}", active=[index+1])

    current = len(expected) - 1
    for old in range(current):
        clock.stale(old)
    if current:
        clock.send(current, "start")
        # A new start does not mean that a whole clause was heard.
        p.clock.run_for(settle_ms)
        same("speaking", active=[current])
    clock.send(current, "end")
    v, audio = clock.read(), clock.audio()
    clock.check("one continuation", v.step == following[0] and following[1] in v.caption
                and v.playing and not v.retry and v.value == clock.initial.value and
                audio == {"texts": expected + [v.caption], "active": [current+1]}, (v, audio))
    clock.stale(current)
    return clock.trace


def exercise(browser, path, tail, action, *, gap_ms=32):
    p = browser.new_page(viewport={"width": 360, "height": 720})
    try:
        p.context.set_offline(True)
        p.set_default_timeout(3000)
        clock = Clock(p)
        p.goto(path.as_uri())
        p.click('[data-w="6"]')

        def read():
            return Frame(p.get_attribute("#stage", "data-step"), p.text_content("#w"),
                         p.locator("#position").evaluate("e=>e.value"), p.inner_text("#caption"),
                         "暂停" in p.inner_text("#play"), p.is_visible("#retry"))

        def proof():
            edges = p.locator("path.edge").evaluate_all(
                "s=>s.map(e=>e.classList.contains('best'))")
            return p.inner_text("#proof"), edges

        intro = "从 A 到 T 的权重改为 6。"
        via, direct = "经过 A 的代价变为 8，", "直达仍是 7。"
        clock.begin(read=read, toggle=lambda: p.click("#play"), retry=lambda: p.click("#retry"),
                    value="6", phrase=intro + via + direct)
        prefix = intro + (via if tail else "")
        return delivery(clock, read_fact=proof,
                        fact=("直接到 T · 7", [False, False, True]) if tail else
                             ("经过 A · 2 ＋ 6 ＝ 8", [True, True, False]),
                        suffix=direct if tail else via + direct,
                        offsets=[m.start() for m in re.finditer(r"\w", prefix)],
                        elapsed_ms=9600 if tail else 6500, action=action, gap_ms=gap_ms,
                        budget_ms=4800 if tail else 6600,
                        min_position=1 if tail else .82, following=("compare", "2 加 6，等于 8"))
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
            example = Path(__file__).resolve().parents[1]/"assets/route.html"
            for tail in (False, True):
                for action in ("end", "pause", "retry", "again", "missing"):
                    for gap in ((0, 32) if action in ("pause", "retry") else (32,)):
                        result = exercise(browser, example, tail, action, gap_ms=gap)
                        print("PASS", "tail" if tail else "middle", action, gap, result)
        finally:
            browser.close()
