"""Run the packaged timing exercise or import before_answer in another lesson's test."""
import argparse
from pathlib import Path


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def flat(text):
    return " ".join(text.split())


def before_answer(page, *, need, forbid, clean=(), scope="body"):
    """Read student-facing output after opening the transcript. No access to the solver."""
    root = page.locator(scope)
    # Include text below the fold, accessible SVG names and hover hints.
    labels = root.locator("[title],[alt],svg title").evaluate_all("""nodes => nodes.flatMap(el=>{
        const target = el.matches('svg title') ? el.ownerSVGElement : el
        if (!target || !target.getClientRects().length || getComputedStyle(target).visibility==='hidden')
            return []
        return [el.title?.baseVal || el.getAttribute('title'), el.getAttribute('alt'),
                el.matches('svg title') ? el.textContent : ''].filter(Boolean)
    })""")
    views = {"text": flat(root.inner_text()), "accessibility": flat(root.aria_snapshot()),
             "hints": flat("\n".join(labels))}
    for phrase in need:
        check(any(flat(phrase) in text for text in views.values()), "Missing input: "+phrase)
    for phrase in forbid:
        for name, text in views.items():
            check(flat(phrase) not in text, "Early answer in "+name+": "+phrase)
    for selector in clean:
        marks = page.locator(selector)
        check(not any(mark.is_visible() for mark in marks.all()), "Premature mark: "+selector)


def demo(page, path):
    """Independent calculations for three examples. Use real controls, including arrows."""
    page.goto(Path(path).resolve().as_uri())
    page.set_default_timeout(3500)
    def click(key):
        page.locator("#"+key).click()
    def contains(key, *pieces):
        text = flat(page.inner_text("#"+key))
        for piece in pieces:
            check(flat(piece) in text, key+" lacks "+piece+": "+text)
    def selected(key):
        loc = page.locator('#choices [aria-pressed="true"]')
        check(loc.count()==1 and loc.get_attribute("id")==key, "Wrong selection: "+key)
    def blind(a, b, english=False):
        check(page.locator("#work[open]").count()==1, "Transcript was closed")
        before_answer(page, need=[
            "S → A → T: 2 ns + %s ns"%a, "S → B → T: 4 ns + %s ns"%b,
            "Which paths reach T last?" if english else "哪些支路最后到达 T？"
        ], forbid=["最后到达。","两路同时到达","arrives last","The paths tie","T = max",
                   "A = ", "B = ", "答对了", "Correct.", "余量 =", "Slack ="],
            clean=['#choices [aria-pressed="true"]', 'svg .late'])
        check(not page.inner_text("#feedback").strip(), "Stale feedback")
        check(page.is_visible("#skip"), "Missing skip")
        check(page.locator("#choices button:visible").count()==3, "Missing options")
        check(page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Page overflow")

    click("summary")
    blind(5,2)
    click("B")
    selected("B")
    contains("feedback","你选的支路先到了","A 最后到达","A = 7 ns · B = 6 ns")
    click("A")
    selected("A")
    contains("feedback","答对了")
    contains("steps","T = max(7, 6) = 7 ns","余量 = 8 − 7 = 1 ns")
    click("lang")
    check(page.locator("#choices button").first.get_attribute("id")=="B", "Order did not change")
    selected("A")
    contains("feedback","Correct. A arrives last.")
    click("case2")
    blind(4,3,True)
    click("lang")
    blind(4,3)
    click("B")
    selected("B")
    contains("feedback","答对了。B 最后到达","A = 6 ns · B = 7 ns")
    contains("steps","T = max(6, 7) = 7 ns","余量 = 8 − 7 = 1 ns")

    page.locator("#a").press("ArrowRight")
    blind(5,3)
    click("A")
    contains("feedback","还要算上另一条支路")
    click("both")
    selected("both")
    contains("feedback","答对了。两路同时到达")
    contains("steps","T = max(7, 7) = 7 ns")
    click("lang")
    selected("both")
    click("undo")
    selected("B")
    contains("feedback","Correct. B arrives last.")
    contains("steps","A = 2 + 4 = 6 ns","B = 4 + 3 = 7 ns")
    click("undo")
    selected("A")
    contains("feedback","Correct. A arrives last.")
    contains("steps","A = 2 + 5 = 7 ns","B = 4 + 2 = 6 ns")
    check(page.is_disabled("#undo"), "Unexpected edits in history")
    click("case3")
    blind(5,3,True)
    click("summary")
    click("skip")
    check(page.is_visible("#steps"),"Skipped solution is still hidden")
    contains("steps","T = max(7, 7) = 7 ns")
    check(not page.locator('#choices [aria-pressed="true"]').count() and
          "Correct." not in page.inner_text("#feedback"), "Skip was graded")
    page.locator("#b").press("ArrowRight")
    blind(5,4,True)
    click("B")
    contains("steps","Slack = 8 − 8 = 0 ns","Exactly on time")
    page.locator("#b").press("ArrowRight")
    blind(5,5,True)
    click("B")
    contains("steps","Slack = 8 − 9 = -1 ns","Late")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser",help="Optional local Chromium or Edge executable")
    parser.add_argument("--demo",type=Path,default=Path(__file__).resolve().parents[1]/"assets/timing.html",
                        help="Local copy of the timing exercise with the same controls and text")
    args = parser.parse_args()
    if not args.demo.is_file():
        parser.error("Missing exercise "+str(args.demo))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        parser.error("Use a Python environment with Playwright >= 1.49")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser)
        try:
            for width in [1024,360]:
                errors = []
                page = browser.new_page(viewport={"width":width,"height":850})
                page.on("pageerror",lambda exc: errors.append(str(exc)))
                demo(page,args.demo)
                page.close()
                check(not errors, str(errors))
                print(width,"PASS | last A → B → tie | undo B → A | skip | slack 1, 0, -1 ns")
        finally:
            browser.close()


if __name__=="__main__":
    main()
