"""Check which channel reveals an answer. Reuse capture() and verify() in a browser test."""
import argparse
from pathlib import Path
from typing import NamedTuple


class Reading(NamedTuple):
    step: str
    # Map channel name -> kind -> string. "text" is the rendered text of an HTML container.
    views: dict


class Disclosure(AssertionError):
    def __init__(self, step, gaps):
        self.step = step
        self.gaps = tuple(gaps)
        super().__init__(step + " | " + "; ".join(gaps))


def capture(page, step, channels, *, spoken=None):
    """Read a paused page. Pass its observed step ID, HTML selectors and optional
    speech requests issued during this interval, excluding already canceled speech.
    Each channel must name one existing container, even when hidden.
    """
    if not isinstance(step, str) or not step.strip() or not channels:
        raise ValueError("Need an observed step and one or more named channels")
    if "speech" in channels:
        raise ValueError("speech is reserved for requests")
    views = {}
    for name, selector in channels.items():
        node = page.locator(selector)
        if not name or node.count() != 1:
            raise ValueError(f"{step}: {name!r} must have exactly one container at {selector!r}")
        # innerText alone falls back to hidden text for display:none elements.
        # An element outside the initial viewport still counts (a learner can scroll).
        got = node.evaluate("""root => {
            if (!(root instanceof HTMLElement)) throw Error("Select the HTML wrapper")
            const visible = el=>el.checkVisibility({visibilityProperty:true,opacityProperty:true})
            const all = [root,...root.querySelectorAll("[title],[alt],svg title")]
            const hints = all.flatMap(el=>{
                const svg = el.matches("svg title")
                const owner = svg ? el.parentElement : el
                if(!owner || !visible(owner))return []
                return [el.getAttribute("title"),el.getAttribute("alt"),
                        svg ? el.textContent : ""].filter(Boolean)
            })
            return {text:visible(root)?root.innerText:"", hints:hints.join("\\n")}
        }""")
        got["aria"] = node.aria_snapshot()
        views[name] = got
    if spoken is not None:
        if isinstance(spoken, str) or not isinstance(spoken, (tuple, list)):
            raise ValueError("Pass a list of speech request strings")
        views["speech"] = {"request": "\n".join(spoken)}
    return Reading(step, views)


def compact(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Use a nonempty text fragment")
    return "".join(value.split())


def verify(reading, *, expected_step, phase, need, answers, stale=()):
    """phase 'question' hides answers. 'worked' and 'answered' allow them.
    A need maps each channel to one or more required visible fragments.
    Stale fragments are forbidden in every phase. Checks are literal ignoring whitespace.
    """
    if phase not in {"question", "worked", "answered"} or not need:
        raise ValueError("Specify question, worked or answered and required evidence")
    if not answers or isinstance(answers, str) or isinstance(stale, str):
        raise ValueError("List the answer fragments and optional stale fragments")
    for phrase in (*answers, *stale):
        compact(phrase)
    gaps = []
    if reading.step != expected_step:
        gaps.append("expected step " + expected_step)
    for name, parts in need.items():
        if name not in reading.views or not parts or isinstance(parts, str):
            raise ValueError("Name an observed channel and list its required fragments: "+name)
        visible = reading.views[name]["request" if name=="speech" else "text"]
        for word in parts:
            if compact(word) not in "".join(visible.split()):
                gaps.append(f"{name} missing {word}")
    for name, seen in reading.views.items():
        for kind, text in seen.items():
            surface = "".join(text.split())
            for label, phrases in (("early", answers if phase=="question" else ()), ("stale", stale)):
                for word in phrases:
                    if compact(word) in surface:
                        gaps.append(f"{name}/{kind} {label} {word}")
    if gaps:
        raise Disclosure(reading.step, gaps)


def demo(page, path, width):
    page.set_default_timeout(3500)
    page.context.set_offline(True)
    page.goto(path.resolve().as_uri())
    surface = {"question":"#ask","main":"#caption","cc":"#translation",
               "notes":"#script","response":"#feedback","choices":"#choices"}
    answer = ("输出进位为", "Carry out is", "高位收到", "The next bit receives")
    def see(spoken=None):
        return capture(page, page.locator("main").get_attribute("data-step"), surface, spoken=spoken)

    def check(mode, num, en, extra=None, **kwargs):
        required = {"question":["goes to Cout" if en else "送往高位"]}
        required.update(extra or {})
        verify(see(), expected_step="carry-"+str(num), phase=mode,
               need=required, answers=answer, **kwargs)
        if page.evaluate("document.documentElement.scrollWidth>innerWidth"):
            raise AssertionError("Exercise overflows the viewport")
        if page.locator("#translation").get_attribute("lang") != ("zh-CN" if en else "en"):
            raise AssertionError("Incorrect language for the second caption")
        if mode!="answered" and (page.locator('#choices [aria-pressed=true]').count()
                                 or page.locator('#feedback').inner_text().strip()):
            raise AssertionError("Answer retained in " + mode)
    def click(id):
        page.locator("#"+id).click()
    def inject(expected, reading):
        try:
            verify(reading, expected_step="carry-0", phase="question",
                   need={"main":["三个输入"]}, answers=answer)
        except Disclosure as ex:
            if not any(gap.startswith(expected) for gap in ex.gaps):
                raise
            print(width, "caught", ex.step, expected)
        else:
            raise AssertionError("Missed "+expected)

    need={"main":["三个输入"],"cc":["Count the ones"],"notes":["A + B + Cin"]}
    check("question",0,False,need)
    mode = page.locator("#translation")
    click("cc")
    mode.evaluate("n=>n.textContent='Carry out is 1.'")
    check("question",0,False,{"notes":["圈起来"]})
    mode.evaluate("n=>n.hidden=false")
    inject("cc/text early",see())
    click("cc")
    for key,markup,expected in [
        ("script","<span>高位收</span> <b>到 1</b>","notes/text early"),
        ("caption","<span>输出进位为 1</span>","main/text early"),
        ("choices","<button aria-label='Carry out is 1.'>?</button>","choices/aria early"),
        ("choices","<button title='输出进位为 1'>?</button>","choices/hints early")]:
        page.locator("#"+key).evaluate("""(n,html)=>{
            const fault = document.createElement('span')
            fault.id='test-fault'
            fault.innerHTML=html
            n.append(fault)
        }""",markup)
        inject(expected,see())
        page.locator("#test-fault").evaluate("n=>n.remove()")
    inject("speech/request early",see(["Carry out is 1."]))
    inject("expected step",see()._replace(step="carry-1"))
    click("no")
    check("answered",0,False,{"response":["再数"],"main":["输出进位为 1"],"cc":["Carry out is 1"],"notes":["2 × 1 + 0"]})
    click("retry")
    check("question",0,False,need)
    click("lang")
    check("question",0,True,{"main":["Count the ones"],"cc":["三个输入"]})
    click("example")
    check("worked",0,True,{"main":["Carry out is 1"],"notes":["2 × 1 + 0"]})
    click("cin")
    check("question",1,True,{"main":["Count the ones"],"cc":["三个输入"]})
    click("no")
    required={"response":["Correct"],"main":["Carry out is 0"],"cc":["输出进位为 0"],"notes":["2 × 0 + 1"]}
    check("answered",1,True,required,stale=["Carry out is 1","高位收到 1"])
    page.locator("#translation").evaluate("n=>n.textContent='输出进位为 1'")
    try:
        check("answered",1,True,required,stale=["输出进位为 1"])
    except Disclosure as exc:
        if not any(x.startswith("cc/text stale") for x in exc.gaps):
            raise
        print(width, "caught",exc.step,"cc/text stale")
    else:
        raise AssertionError("Missed stale translation")
    print(width,"PASS | wrong, retry, translation, worked, edit, correct, 8 faults")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--browser",help="Path to Edge or Chromium")
    cli.add_argument("--demo",type=Path,default=Path(__file__).resolve().parents[1]/"assets/carry.html")
    args=cli.parse_args()
    if not args.demo.is_file():
        cli.error("Missing exercise")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        cli.error("Use a Python environment with Playwright and aria_snapshot")
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=args.browser)
        try:
            for width in [320,960]:
                p=b.new_page(viewport={"width":width,"height":810})
                errors=[]
                p.on("pageerror",lambda e: errors.append(str(e)))
                demo(p,args.demo,width)
                if errors:
                    raise AssertionError(errors)
                p.close()
        finally:
            b.close()
