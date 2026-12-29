"""Exercise question → proof after an edit in the offline example. No actual audio."""
import argparse
from pathlib import Path
from typing import NamedTuple

if __package__:
    from .check_handoff import RECORDER, require
else:
    from check_handoff import RECORDER, require


class View(NamedTuple):
    step: str
    actual: tuple
    trial: tuple


def check_route(question, proof, *, anchors, requests, expected):
    """Compare observations across a single prediction. Include every new utterance."""
    source, destination = anchors
    require(question.step == source, f"Expected {source}, got {question.step}")
    target = View(destination, question.actual, question.trial)
    require(proof == target, f"Wrong proof or inputs: {target} → {proof}")
    require(requests == expected, f"Unexpected speech: {requests}, expected {expected}")


def demo(page, path, en=False):
    page.set_default_timeout(3500)
    page.goto(Path(path).resolve().as_uri())
    page.evaluate(RECORDER)
    click = lambda key: page.locator("#" + key).click()
    said = lambda: page.evaluate("trace()")
    end = lambda i=-1: page.evaluate("i=>fire(i,'end')", i)
    caption = lambda: page.inner_text("#caption")
    lang = "en" if en else "zh-CN"
    if en:
        click("lang")

    def view():
        step, actual, trial = page.evaluate("""() => {
          const el=id=>document.getElementById(id)
          const site=id=>(el(id).transform.baseVal.consolidate().matrix.e-48)/44
          const visible=getComputedStyle(el('candidate')).display!=='none'
          return [el('caption').dataset.phase,
            [site('knob'), el('ab').textContent, el('bc').textContent],
            visible?[site('candidate')]:[]]
        }""")
        return View(step, tuple(actual), tuple(trial))

    def proof(parts, correct=None):
        text = caption()
        require(view().step == "proof" and all(k in text for k in parts), f"Wrong trial proof: {text}")
        ok, retry = ("Correct.", "Check again.") if en else ("答对了", "再核对一次")
        require((ok in text, retry in text) == (correct is True, correct is False),
                f"Wrong or stale answer: {text}")
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), "Overflow")

    def replay(old_feedback):
        before = (view(), caption(), len(said()))
        click("replay")
        require(view().step == "feedback" and caption() == old_feedback, "Wrong replay")
        end()
        require((view(), caption(), said()[before[2]:]) == (*before[:2], [[lang, old_feedback]]),
                "Replay did not return and stop")

    # At 6 the trial is 5. Edit from that proof to 8. Now 8 is optimal but 7 is reserved.
    click("ask")
    click("blocked")
    proof(["x = 5", "AB = 4", "BC = 6"], True)
    page.locator("#board").scroll_into_view_if_needed()
    box = page.locator("#knob").bounding_box()
    start = box["x"] + box["width"]/2
    y = box["y"] + box["height"]/2
    target = page.locator("#axis text").nth(8).bounding_box()
    page.mouse.move(start, y)
    page.mouse.down()
    page.mouse.move(target["x"] + target["width"]/2, y, steps=5)
    page.mouse.up()
    click("apply")
    saved, first = caption(), len(said())-1
    require(view().step == "feedback" and ("clears" if en else "避开") in saved
            and said() == [[lang, saved]], "Missing edit feedback")
    end()
    seven = ["x = 7", "AB = 6", "BC = 4", "reserved" if en else "禁放", "x = 8"]
    proof(seven)
    require(said()[1:] == [[lang, caption()]], "Did not resume the interrupted proof")
    end()
    for route in ("blocked", "skip", "auto", "optimal"):
        click("ask")
        question = view()
        require(question == View("question", (8, "AB = 7", "BC = 3"), (7,))
                and "x = 7" in caption() and "x = 8" in caption(), f"Wrong question: {question}")
        if route == "skip":
            replay(saved)
        playing = route in ("blocked", "auto")
        if playing:
            click("play")
            require(said()[-1] == [lang, caption()], "Wrong question speech")
        count = len(said())
        if route == "auto":
            end()
        else:
            click("next" if route == "skip" else route)
        end(first)  # Duplicate and cancelled completions must be harmless.
        if playing:
            end(count-1)
        check_route(question, view(), anchors=("question", "proof"), requests=said()[count:],
                    expected=[[lang, caption()]] if playing else [])
        proof(seven, {"blocked": True, "optimal": False}.get(route))
        if playing:
            end()
    replay(saved)

    # A second edit goes the other way. The actual route is long and the trial is optimal.
    page.locator("#knob").press("Home")
    click("plus")
    click("apply")
    click("ask")
    end()  # The interrupted feedback must not advance this question.
    require(view() == View("question", (1, "AB = 2", "BC = 10"), (2,)), "Late feedback or stale trial")
    click("optimal")
    proof(["x = 2", "AB = 1", "BC = 9", "clears" if en else "避开", "x = 1." if en else "x = 1。"], True)
    click("undo")
    proof(seven, False)
    replay(saved)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--browser", help="Local Chromium or Edge executable")
    ap.add_argument("--demo", type=Path, default=Path(__file__).resolve().parents[1]/"assets/handoff.html")
    args = ap.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        ap.error("Use Python with Playwright and a Chromium browser")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser)
        try:
            for width, en in [(1024, False), (320, True), (320, False)]:
                errors = []
                page = browser.new_page(viewport={"width": width, "height": 720})
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                demo(page, args.demo, en)
                page.close()
                require(not errors, str(errors))
                print(width, "en" if en else "zh", "PASS | answer, skip, auto, replay, re-edit, undo")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
