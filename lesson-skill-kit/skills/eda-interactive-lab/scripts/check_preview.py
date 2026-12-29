"""Check two successive edits while the pointer is held and after release."""
import argparse
from pathlib import Path
import re
from typing import NamedTuple

if __package__:
    from .check_handoff import RECORDER, require
else:
    from check_handoff import RECORDER, require


class Preview(NamedTuple):
    values: dict       # visible snapped input and results, keyed by identity
    changes: dict      # displayed comparisons, keyed by identity, as (from, to)
    label: str         # visible cue that this is a trial
    stale: tuple       # visible remnants of the old explanation, if any
    requests: tuple    # new speech requests since pressing, if any


def check_preview(frame, *, before, expected, compare):
    """Inspect before release. Supply independently solved values for this contact."""
    require(expected and expected.keys() == before.keys(), "Use the same input and result fields")
    issues = []
    pairs = {key: (before[key], expected[key]) for key in compare}
    if frame.values != expected:
        issues.append(f"preview values {frame.values}, expected {expected}")
    if frame.changes != pairs:
        issues.append(f"preview comparisons {frame.changes}, expected {pairs}")
    if not frame.label.strip():
        issues.append("missing trial label")
    if frame.stale:
        issues.append(f"stale explanation {frame.stale}")
    if frame.requests:
        issues.append(f"unexpected speech {frame.requests}")
    require(not issues, " | ".join(issues))


# Independent sums for the example. The three equal-cost sites are intentional.
SITES = {1: (2,10,12), 4: (3,7,10), 6: (5,5,10), 8: (7,3,10)}
KEYS = ("B", "AB", "BC", "total")


def answer(x):
    return dict(zip(KEYS, (x, *SITES[x])))


def pairs(text):
    rows = re.findall(r"\b(B|AB|BC|总长|Total)\s+(\d+) → (\d+)", text)
    result = {name if name in KEYS else "total": (int(a), int(b)) for name,a,b in rows}
    require(len(rows) == len(result), f"Duplicate or ambiguous comparisons: {text}")
    return result


def demo(page, path, en=False):
    page.set_default_timeout(3000)
    page.goto(Path(path).resolve().as_uri())
    page.evaluate(RECORDER)
    click = lambda key: page.locator("#"+key).click()
    trace = lambda: page.evaluate("trace()")
    if en:
        click("lang")
    click("ask")
    click("blocked")
    click("play")
    require(len(trace()) == 1, "Need a speaking proof to interrupt")

    def values():
        require(all(page.is_visible("#"+k) for k in ("knob","ab","bc","sum")), "Hidden values")
        site = int(page.get_attribute("#knob", "aria-valuenow"))
        amounts = [int(page.inner_text("#"+k).split()[-1]) for k in ("ab","bc","sum")]
        return dict(zip(KEYS, (site, *amounts)))

    def stable():
        require(page.is_hidden("#preview") and page.is_visible("#caption"), "Leaked preview")
        return (values(), page.inner_text("#caption"), page.get_attribute("#caption","data-grade"),
                page.is_visible("#candidate"), page.is_enabled("#back"), page.is_enabled("#undo"),
                page.get_attribute("#caption","data-phase"))

    def drag(origin, visits, cancel=False):
        before = stable()
        require(before[0] == answer(origin), f"Unexpected start: {before}")
        page.locator("#board").scroll_into_view_if_needed()
        x,y,unit = page.locator("#knob").evaluate("""el=>{
            const m=el.getScreenCTM()
            return [m.e+6*m.a,m.f,44*m.a]
        }""")
        n = len(trace())
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+1,y)
        require(page.is_hidden("#preview") and stable() == before, "Tiny motion changed the current question or grade")
        for to in visits:
            page.mouse.move(x+(to-origin)*unit,y,steps=3)
            page.evaluate("fire(0,'end')")  # A stale completion must not take over the trial.
            panel = page.locator("#preview")
            require(panel.is_visible(), "Missing preview")
            text = panel.inner_text()
            tag = "Trial" if en else "预览"
            require(text.startswith(tag), "Wrong preview label")
            old = tuple(k for k in ("caption","candidate","answers","note","status") if page.is_visible("#"+k))
            frame = Preview(values(), pairs(text), tag, old, tuple(trace()[n:]))
            check_preview(frame, before=answer(origin), expected=answer(to), compare=KEYS)
            require(panel.evaluate("e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1"),
                    "Preview overflow")
            center = page.locator("#knob").evaluate("e=>e.getScreenCTM().e")
            require(abs(center-(x+(to-origin-6/44)*unit))<1.6, "Drag lost its grab offset")
        if cancel:
            # Deterministic cancellation branch. Native touch arbitration is a separate test.
            page.locator("#knob").evaluate("""e=>e.dispatchEvent(new PointerEvent(
              'pointercancel',{pointerId:window.contactId,bubbles:true}))""")
        page.mouse.up()
        require(len(trace()) == n, "A pointer movement started speech")
        current = stable()
        if cancel or visits[-1] == origin:
            require(current == before, f"Cancellation or return changed state: {before} → {current}")
        else:
            require(current[0] == answer(visits[-1]) and current[2] == "" and current[6] == "lab",
                    f"Wrong release: {current}")
            require(pairs(current[1]) == frame.changes, "Release changed the comparison")

    page.evaluate("document.addEventListener('pointerdown',e=>window.contactId=e.pointerId,true)")
    start = stable()
    drag(6,[4],cancel=True)
    drag(6,[4])
    click("grade")
    graded = stable()
    require(graded[2] == "pass", "Site 4 should pass")
    drag(4,[1],cancel=True)
    drag(4,[1,4])
    drag(4,[6,8])
    click("back")
    require(stable() == graded, "A move, cancellation or return used an extra undo")
    click("back")
    require(stable()[0] == answer(6) and page.is_disabled("#back"), "Undo lost the entry")
    click("discard")
    require(stable() == start, "Trial or answer changed after discard")
    # Two local moves become a single adoption in the lesson. The local
    # preview is 4 → 8, but the lesson receives the entire change 6 → 8.
    drag(6,[4])
    drag(4,[8])
    click("apply")
    adopted = stable()
    require(adopted[0] == answer(8) and adopted[6] == "feedback" and
            ("from 6 to 8" if en else "从 6 移到了 8") in adopted[1], "Wrong adoption origin")
    require(len(trace()) == 2 and trace()[-1][1] == adopted[1], "Wrong adoption speech")
    click("undo")
    page.evaluate("fire(1,'end')")
    require(stable() == start and len(trace()) == 2, "Adoption undo did not restore the proof")
    require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), "Page overflow")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Optional local Chromium or Edge executable")
    parser.add_argument("--demo", type=Path, default=Path(__file__).resolve().parents[1]/"assets/handoff.html")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser)
        try:
            for width in (1024,320):
                for en in (False,True):
                    errors = []
                    page = browser.new_page(viewport={"width":width,"height":720})
                    page.context.set_offline(True)
                    page.on("pageerror",lambda e: errors.append(str(e)))
                    demo(page,args.demo,en)
                    page.close()
                    require(not errors,str(errors))
                    print(width,"en" if en else "zh","PASS | 9 previews | cancel twice | return | two draft undos | adoption undo")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
