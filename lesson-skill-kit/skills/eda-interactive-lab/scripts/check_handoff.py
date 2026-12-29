"""Test the offline placement example. Import Frame and same_input to check another lab."""
from pathlib import Path
from typing import NamedTuple
import argparse


class Frame(NamedTuple):
    step: str                  # Semantic step, or "lab" while working on the draft
    value: tuple               # All editable inputs in stable object order
    undo: bool                 # Main undo enabled on return
    answer: str = ""           # Question ID + selected option ID when applicable


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def same_input(read, enter, leave, *, move=None, revert=None, expected=None):
    """Check a round trip without a net edit. Pause/freeze downstream playback for read().

    Use leave=discard for an isolated draft test, or the course's unchanged-resume
    control. For a round trip starting in feedback, expected may name the step
    to resume after that feedback. Do not use this rule for explicit 'fork case'.
    """
    require((move is None)==(revert is None), "Supply both move and revert")
    entry = read()
    enter()
    opened = read()
    require(opened.step=="lab" and opened.value==entry.value, f"Wrong frame: {entry} → {opened}")
    if move is not None:
        move()
        require(read().value!=entry.value, "Test move did not change the draft")
        revert()
        require(read().value==entry.value, "Draft did not return to its starting value")
    leave()
    result = read()
    target = expected if expected is not None else entry
    require(result==target, f"Unexpected return: {target} → {result}")
    return result


# Use only in an isolated test tab. No audio is sent to the speaker.
RECORDER = """() => {
 const tts=window.speechSynthesis
 const requests=[]
 tts.speak=u=>requests.push(u)
 tts.cancel=()=>{}
 window.trace=()=>requests.map(u=>[u.lang,u.text])
 window.fire=(i,event)=>requests.at(i).dispatchEvent(new Event(event))
}"""


def demo(page, path):
    page.set_default_timeout(3500)
    page.goto(Path(path).resolve().as_uri())
    page.evaluate(RECORDER)
    def click(key):
        page.locator("#"+key).click()
    def read():
        x=int(page.get_attribute("#knob","aria-valuenow"))
        return Frame(page.get_attribute("#caption","data-phase"),(x,),page.is_enabled("#undo"))
    def check(step,x,expected=None):
        view=read()
        require((view.step,view.value)==(step,(x,)),f"Expected {step}, {x} but got {view}")
        # Independent lookup for both lengths, including the two detours.
        ab=[3,2,1,2,3,4,5,6,7,8,9,10,11][x]
        bc=[11,10,9,8,7,6,5,4,3,2,1,2,3][x]
        require(page.inner_text("#ab")==f"AB = {ab}" and page.inner_text("#bc")==f"BC = {bc}","Wrong segments")
        require(page.inner_text("#sum").split()[-1]==str(ab+bc),"Wrong sum")
        center=page.locator("#knob").evaluate("el=>el.transform.baseVal.consolidate().matrix.e")
        require(abs(center-(48+44*x))<.01,"Wrong rendered site")
        if expected is not None:
            require(page.get_attribute("#caption","data-grade")==expected,f"Wrong grade for {x}")
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"Horizontal overflow")
    def move(x):
        dx=x-read().value[0]
        for _ in range(abs(dx)):
            page.locator("#knob").press("ArrowRight" if dx>0 else "ArrowLeft")
    def said():
        log=page.evaluate("trace()")
        require(log and log[-1]==[page.get_attribute("html","lang"),page.inner_text("#caption")],
                "Caption and latest speech request disagree")
        return len(log)-1
    def fire(index,event="end"):
        page.evaluate("([i,event])=>fire(i,event)",[index,event])

    check("compare",6)
    click("start"); check("start",0)
    click("conclude"); check("conclude",8)
    click("compare"); click("open"); check("lab",6)
    for x in range(13):
        move(x); check("lab",x,"")
        click("grade")
        check("lab",x,"pass" if x in (2,3,4,8,9,10) else "retry")
    click("lang"); check("lab",12,"retry")
    click("discard"); check("compare",6)
    require(page.get_attribute("html","lang")=="en" and not read().undo,"Discard leaked state")
    click("lang")
    for actions in [None,("minus","back"),("minus","plus")]:
        kwargs={} if not actions else {"move":lambda:click(actions[0]),"revert":lambda:click(actions[1])}
        same_input(read,lambda:click("open"),lambda:click("apply"),**kwargs)
        spoken=said()
        click("play")  # pause exactly this unchanged-resume request
        fire(spoken); check("compare",6)

    click("play"); old=said()
    click("open"); move(4); click("grade"); check("lab",4,"pass")
    click("hear"); preview=said()
    move(1); check("lab",1,"")
    click("grade"); check("lab",1,"retry")
    click("apply"); check("feedback",1)
    current=said()
    for stale in (old,preview):
        fire(stale,"error"); fire(stale)
    check("feedback",1)
    require(said()==current,"An old request started new speech")
    fire(current); check("compare",1)
    continuing=said()
    fire(current); require(said()==continuing,"Duplicate completion advanced twice")
    fire(continuing); check("conclude",1)
    require("12" in page.inner_text("#caption") and "多出 2" in page.inner_text("#caption"),"Wrong final explanation")
    end=said()
    click("undo"); fire(end); check("compare",6)
    require(not read().undo,"One adoption should make one undo record")

    # Re-enter from a pending explanation. Two valid solutions cost the same,
    # but the segment lengths must change and the earlier explanation must expire.
    click("open"); move(4); click("apply"); check("feedback",4)
    pending=said()
    click("open"); move(8); click("apply"); check("feedback",8)
    latest=said()
    fire(pending); check("feedback",8)
    fire(latest); check("compare",8)
    require("AB = 7" in page.inner_text("#caption"), "Old equal-cost solution leaked")
    click("undo"); check("feedback",4)
    same_input(read,lambda:click("open"),lambda:click("apply"),expected=Frame("compare",(4,),True))
    last=said()
    click("lang"); translated=said()
    fire(last); check("compare",4)
    require(translated!=last and "AB = 3" in page.inner_text("#caption"),"Wrong language handoff")
    fire(translated,"error")
    require("unavailable" in page.inner_text("#status"), "Missing speech fallback")
    click("next"); check("conclude",4)
    click("undo"); check("compare",6)
    require(not read().undo,"Unchanged draft created an undo entry")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--browser",help="Optional local Chromium or Edge executable")
    ap.add_argument("--demo",type=Path,default=Path(__file__).resolve().parents[1]/"assets/handoff.html",
                    help="Local copy of the bilingual placement example")
    args=ap.parse_args()
    if not args.demo.is_file():
        ap.error("Missing file "+str(args.demo))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        ap.error("Use a Python environment with Playwright and a Chromium browser")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser)
        try:
            for width in (1024,360):
                errors=[]
                page=browser.new_page(viewport={"width":width,"height":850})
                page.on("pageerror",lambda exc:errors.append(str(exc)))
                demo(page,args.demo)
                page.close()
                require(not errors,str(errors))
                print(width,"PASS | 13 sites | discard, 3 unchanged paths | failed and equal-cost returns | old speech, undo, fallback")
        finally:
            browser.close()


if __name__=="__main__":
    main()
