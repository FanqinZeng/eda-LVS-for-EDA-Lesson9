"""Check retry, score identity and two undos. Import exercise() with your own UI actions."""
import argparse
from pathlib import Path
from typing import NamedTuple

if __package__:
    from .check_prediction import before_answer, check
else:
    from check_prediction import before_answer, check


class Record(NamedTuple):
    correct: int
    total: int
    # Keys are stable question IDs. Omit unanswered tasks.
    marks: dict


class Focus(NamedTuple):
    question: str
    choice: object       # stable answer key, None on a fresh retry
    correct: object      # True, False or None before submission


def exercise(*, tasks, answers, wrong, enter, submit, record, focus, skip,
             translate, same, edit, undo, edited_tasks=None, read_ids=None):
    """The first two tasks are probed. answers = (Q1, Q2, Q2 after edit 1, Q2 after edit 2).
    Callbacks use the UI; the test never asks the page for a correct answer.
    For routes that change, give two independent edited_tasks ID sequences
    and a read_ids() callback returning all actual menu IDs in order.
    Start with a new exercise. If supported, turn off auto-pausing first.
    """
    tasks = tuple(tasks)
    first, second = tasks[:2]
    if edited_tasks is not None and not callable(read_ids):
        raise ValueError("A changing menu needs read_ids()")
    routes = (tasks, tasks, tasks) if edited_tasks is None else (tasks, *map(tuple, edited_tasks))
    if len(routes) != 3 or any(len(ids) != len(set(ids)) or second not in ids for ids in routes):
        raise ValueError("Supply two edited menus with unique IDs and the second task still present")
    route = 0
    a, b, b1, b2 = answers
    wa, wb = wrong
    if len(set(tasks)) != len(tasks) or wa == a or wb == b or b1 == b2:
        raise ValueError("Use distinct tasks, wrong choices and different answers after edits")
    marks = {}
    count = 0

    def observe(label, wanted=None):
        nonlocal count
        if read_ids is not None:
            actual = tuple(read_ids())
            check(actual == routes[route], f"{label}: menu {actual}, expected {routes[route]}")
        expected = Record(sum(marks.values()), len(routes[route]), marks.copy())
        seen = record()
        check(seen == expected, f"{label}: record {seen}, expected {expected}")
        if wanted is not None:
            shown = focus()
            check(shown == wanted, f"{label}: active {shown}, expected {wanted}")
        count += 1

    def start(key):
        enter(key)
        observe("retry "+key, Focus(key, None, None))

    def answer(key, choice, ok):
        submit(choice)
        marks[key] = ok
        observe("answer "+key, Focus(key, choice, ok))

    observe("initial")
    start(first)
    answer(first, a, True)
    start(second)
    answer(second, wb, False)   # same total as the next pair, opposite rows
    start(first)
    answer(first, wa, False)    # latest result can lower the total
    start(second)
    answer(second, b, True)
    start(second)
    skip()
    observe("skip after correct")
    start(first)
    skip()
    observe("skip after wrong")
    start(first)
    answer(first, a, True)
    same()
    observe("same input", Focus(first, a, True))
    translate()
    observe("translation", Focus(first, a, True))

    original = marks.copy()
    edit(1)
    route = 1
    marks.clear()
    observe("edit one")
    start(second)
    answer(second, b1, True)
    previous = marks.copy()
    edit(2)
    route = 2
    marks.clear()
    observe("edit two")
    start(second)
    answer(second, b2, True)
    undo()
    marks = previous
    route = 1
    observe("undo one", Focus(second, b1, True))
    translate()
    observe("translation after undo", Focus(second, b1, True))
    undo()
    marks = original
    route = 0
    observe("undo two", Focus(first, a, True))
    return count


def read_menu(summary, rows):
    """Parse a visible n/total and ✓ or ↻ markers, ignoring translated titles."""
    import re
    match = re.search(r'(\d+)\s*/\s*(\d+)', summary)
    check(match, "No total: "+summary)
    marks = {}
    for key, text in rows.items():
        if '✓' in text or '↻' in text:
            check(not ('✓' in text and '↻' in text), "Conflicting marks: "+key)
            marks[key] = '✓' in text
    return Record(int(match[1]), int(match[2]), marks)


def demo(page, path):
    page.set_default_timeout(3500)
    page.goto(Path(path).resolve().as_uri())
    click = lambda key: page.locator("#"+key).click()
    click("summary")
    tasks = ("deadline", "last")

    def enter(key):
        click(key)
        check(page.evaluate("document.activeElement.id==='question'"), "Question focus lost")
        check(page.is_visible("#steps"), "Transcript closed")
        check(not page.inner_text("#feedback"), "Stale feedback")
        en = page.locator("html").get_attribute("lang")=="en"
        want = (("哪些支路最后到达 T？","Which paths reach T last?") if key=="last" else
                ("输出时间与 8 ns 的限时相比如何？","How does the output time compare with 8 ns?"))
        before_answer(page, need=[want[en]],
                      forbid=["A = ", "B = ", "T = max", "余量 =", "Slack ="],
                      clean=['.choices [aria-pressed="true"]', 'svg .late'])

    def record():
        check(page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Page overflow")
        return read_menu(page.inner_text("#record"),
                         {key:page.inner_text("#"+key) for key in tasks})

    def focus():
        q = page.locator("#drills [aria-current=true]").get_attribute("id")
        choice = page.locator('.choices [aria-pressed="true"]:visible')
        note = page.inner_text("#feedback")
        return Focus(q, choice.get_attribute("id") if choice.count() else None,
                     note.startswith(("答对了", "Correct.")) if note else None)

    def same():
        # Check before touching any other control. Clicking the example can
        # finish the edit itself, hiding a missed native change event.
        prior = (record(), focus(), page.inner_text("#feedback"))
        slider = page.locator("#a")
        slider.scroll_into_view_if_needed()
        box = slider.bounding_box()
        x = box["x"] + 8 + .8*(box["width"]-16)
        y = box["y"] + box["height"]/2
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(box["x"]+9,y,steps=6)
        check(slider.input_value()=="1" and not page.inner_text("#feedback")
              and record()==Record(0,2,{}), "Stale slider preview")
        page.mouse.move(x,y,steps=6)
        page.mouse.up()
        check(slider.input_value()=="5" and page.is_disabled("#undo") and
              prior==(record(), focus(), page.inner_text("#feedback")), "Round trip lost progress")
        click("case1")

    # Case 1: 7 vs 6; case 2: 6 vs 7; case 3: 7 vs 7. Same slack throughout.
    return exercise(tasks=tasks, answers=("early","A","B","both"), wrong=("late","B"),
                    enter=enter, submit=lambda key: page.locator("#"+key).press("Enter"),
                    record=record, focus=focus, skip=lambda: click("skip"),
                    translate=lambda: click("lang"), same=same,
                    edit=lambda n: click("case"+str(n+1)), undo=lambda: click("undo"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser",help="Executable path to Chromium or Edge")
    parser.add_argument("--demo",type=Path,
                        default=Path(__file__).resolve().parents[1]/"assets/timing.html")
    args = parser.parse_args()
    if not args.demo.is_file():
        parser.error("Missing demo "+str(args.demo))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser)
        try:
            for width in (320,1024):
                errors = []
                page = browser.new_page(viewport={"width":width,"height":820})
                page.context.set_offline(True)
                page.on("pageerror",lambda e: errors.append(str(e)))
                n = demo(page,args.demo)
                page.close()
                check(not errors,str(errors))
                print(width,"PASS",n,"states, equal totals, retry, skip, translation, edits, undo")
        finally:
            browser.close()
