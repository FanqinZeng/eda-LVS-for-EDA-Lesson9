"""Check takeover geometry and comparison rows. The bundled demo also needs Playwright."""
import argparse
from math import floor, isfinite
from pathlib import Path
from typing import NamedTuple


def check_grab(origin, shift, held, *, tolerance=1e-4, released=None, release_shift=None, snap=None):
    """Use the visible pose at pointerdown. Supply delivered displacements in model units.

    Use one key per independently moving coordinate. Include resting coordinates with
    zero shift. Project bounds/axis constraints before calling. To test release, pass
    its own displacement and a function mapping raw coordinates to expected inputs.
    """
    if not origin or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("Need coordinates and a finite nonnegative tolerance")
    missing = [x is None for x in (released, release_shift, snap)]
    if any(missing) and not all(missing):
        raise ValueError("For release, provide released, release_shift and snap together")

    def position(delta):
        if origin.keys() != delta.keys():
            raise ValueError("Use the same coordinate keys at every observation")
        target = {k: origin[k] + delta[k] for k in origin}
        if not all(isfinite(v) for v in target.values()):
            raise ValueError("Non-finite coordinate")
        return target

    expected = position(shift)
    issues = []
    if held.keys() != expected.keys() or any(
        not isfinite(held[k]) or abs(held[k] - v) > tolerance for k, v in expected.items()
    ):
        issues.append(f"held {held}, expected {expected}")
    if released is not None:
        target = snap(position(release_shift))
        if released != target:
            issues.append(f"released {released}, expected {target}")
    if issues:
        raise AssertionError(" | ".join(issues))


def check_rows(before, current, *, expected_before, expected_current):
    """The previous and present evidence rows are independent. None means no prior claim."""
    if not expected_current or (expected_before is not None and not expected_before):
        raise ValueError("Supply independent nonempty evidence rows")
    issues = [f"{name} {seen}, expected {want}"
              for name, seen, want in (("before", before, expected_before),
                                       ("current", current, expected_current)) if seen != want]
    if issues:
        raise AssertionError(" | ".join(issues))


class Drop(NamedTuple):
    """One axis, in model units. Deltas come from delivered pointer events."""
    origin: float
    move_delta: float
    held: float
    up_delta: float
    landed: float  # center of the actually committed cell


class DropMismatch(AssertionError):
    """Each key gives the attempted location and the failing observation."""
    def __init__(self, misses):
        self.misses = misses
        super().__init__(" | ".join(
            f"{site} {when} {seen:g}, expected {want:g}"
            for (site, when), (seen, want) in misses.items()))


def check_boundary(center, neighbor, inset, observe, *, tolerance=1e-4):
    """Call observe(target) from the same frame for each drop. Return three Drops.

    Applies to two adjacent, equally spaced snap cells on one unrestricted
    axis. Test the center, then both sides of the midpoint. A missed target
    invalidates the test; a wrong preview or commit is a product failure.
    """
    pitch = abs(neighbor-center)
    if not all(map(isfinite, (center, neighbor, pitch, inset, tolerance))) or not 0 < inset < pitch/2:
        raise ValueError("Use distinct adjacent centers and 0 < inset < half a pitch")
    aim = min(inset, pitch/2-inset)/2
    if not 0 <= tolerance < aim:
        raise ValueError("Use a coordinate tolerance smaller than the aiming margin")
    mid = center+(neighbor-center)/2
    offset = inset if neighbor > center else -inset
    shots = (("center", center, center), ("near", mid-offset, center),
             ("across", mid+offset, neighbor))
    if len({v for _,v,_ in shots}) != 3:
        raise ValueError("Coordinate precision cannot separate the targets")
    drops, misses = [], {}
    for label, target, expected in shots:
        d = observe(target)
        preview, release = d.origin+d.move_delta, d.origin+d.up_delta
        if not all(map(isfinite, (*d, preview, release))):
            raise ValueError(f"{label}: need five finite measurements")
        if drops and abs(d.origin-drops[0].origin) > tolerance:
            raise ValueError(f"{label}: restore the same visible starting position")
        if abs(release-target) >= aim:
            raise ValueError(f"{label}: pointerup reached {release:g}, aim closer to {target:g}")
        if abs(d.held-preview) > tolerance:
            misses[label, "held"] = d.held, preview
        if abs(d.landed-expected) > tolerance:
            misses[label, "released"] = d.landed, expected
        drops.append(d)
    if misses:
        raise DropMismatch(misses)
    return drops


# The following selectors and grid dimensions belong only to assets/takeover.html.
TRACE = """()=>{
 const anchor=()=> (document.querySelector('#node').getCTM().e-
   document.querySelector('#board').getCTM().e)/document.querySelector('#board').getCTM().a
 const pose=()=> (anchor()-12)/48
 window.readPose=pose
 window.grab={}
 for(const type of ['pointerdown','pointermove','pointerup']){
  window.addEventListener(type, e=>{
    if(type==='pointerdown')window.grab={x:pose(),down:e.clientX,scale:48*document.querySelector('#board').getScreenCTM().a}
    else grab[type]=(e.clientX-grab.down)/grab.scale
  },true)
 }
}"""


def demo(page, path, *, english=False, animate=False):
    if animate:
        from datetime import datetime, timedelta, timezone
        start = datetime(2026,1,1,tzinfo=timezone.utc)
        page.clock.install(time=start)
        page.clock.pause_at(start+timedelta(seconds=2))
    page.goto(Path(path).resolve().as_uri())
    page.evaluate(TRACE)
    click = lambda id: page.evaluate("id=>document.getElementById(id).click()",id)
    if english:
        click('lang')
    if animate:
        click('play')
        page.clock.fast_forward(2600)

    def row(id):
        cells = page.locator('#'+id+' td')
        if cells.count() != 4 or not all(cells.nth(i).is_visible() for i in range(4)):
            raise AssertionError(f"Missing visible cells in {id}")
        values = cells.all_inner_texts()
        return None if values == ['—'] * 4 else tuple(map(int, values))

    def move(delta, before, after):
        x, y, unit = page.locator('#node').evaluate("""e=>{
          const m=e.getScreenCTM()
          return [m.e+11*m.a,m.f+108*m.d,48*m.a]
        }""")
        page.mouse.move(x,y)
        page.mouse.down()
        if animate:
            page.clock.fast_forward(500)
            if page.evaluate("Math.abs(readPose()-grab.x)>.0001"):
                raise AssertionError("Object jumped or kept moving during takeover")
        page.mouse.move(x+unit*delta,y,steps=4)
        held = page.evaluate("readPose()")
        trial = row('prior'), row('current')
        page.mouse.up()
        events = page.evaluate("grab")
        check_grab({'B':events['x']}, {'B':events['pointermove']}, {'B':held},
                   release_shift={'B':events['pointerup']}, released={'B':round(page.evaluate("readPose()"),5)},
                   snap=lambda pos:{'B':floor(pos['B']+.5)})
        check_rows(*trial,expected_before=before,expected_current=after)
        check_rows(row('prior'),row('current'),expected_before=before,expected_current=after)

    # Start 2.60 s into the demo: 0.60 s into a two-second move from 2 to 10.
    at4, at6, at8 = (4,3,7,10), (6,5,5,10), (8,7,3,10)
    start = page.evaluate("readPose()")
    if abs(start-4.4) > .0001:
        raise AssertionError(f"Expected a fractional starting frame, got {start}")
    move(2,at4,at6)
    move(2,at6,at8)
    click('undo')
    check_rows(row('prior'),row('current'),expected_before=at4,expected_current=at6)
    click('undo')
    check_rows(row('prior'),row('current'),expected_before=None,expected_current=at4)
    if page.evaluate("Math.abs(readPose()-4.4)>.0001 || document.documentElement.scrollWidth>innerWidth+1"):
        raise AssertionError("Fractional starting pose lost or page overflows")


def boundary_demo(page):
    """Run after demo(). Rewind between trials. Charge no edit to the next trial."""
    def attempt(target):
        page.evaluate("document.getElementById('mark').click()")
        x,y,unit = page.locator('#node').evaluate("""e=>{
            const m=e.getScreenCTM()
            return [m.e+8*m.a,m.f+108*m.d,48*m.a]
        }""")
        initial = page.evaluate("readPose()")
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+unit*(target-initial),y,steps=4)
        held = page.evaluate("readPose()")
        page.mouse.up()
        e = page.evaluate("grab")
        return Drop(e["x"],e["pointermove"],held,e["pointerup"],page.evaluate("readPose()"))

    check_boundary(6,7,.1,attempt)
    page.evaluate("document.getElementById('undo').click()")
    page.evaluate("document.getElementById('boundary').open=true")
    if page.is_visible('#outcome'):
        raise AssertionError("Drop answers visible before a prediction")
    for i in (0,1):
        page.locator('#targets button').nth(i).evaluate("b=>b.click()")
        if page.locator('#targets [aria-pressed=true]').inner_text() != ['6.00','6.40'][i]:
            raise AssertionError("Missing selection")
    if page.locator('#cases .mismatch td').all_inner_texts() != ['6.40','6','6.60 → 7']:
        raise AssertionError("A 0.20 drift should cross the boundary only at 6.40")
    if page.evaluate("Math.abs(readPose()-4.4)>.0001 || document.documentElement.scrollWidth>innerWidth+1"):
        raise AssertionError("Prediction changed the layout or overflowed")
    page.evaluate("document.getElementById('retry').click()")
    if page.is_visible('#outcome') or page.locator('#targets [aria-pressed=true]').count() or page.inner_text('#reason'):
        raise AssertionError("Retry kept the prior answer")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Path to a local Chromium or Edge executable')
    bundled = Path(__file__).resolve().parents[1]/'assets/takeover.html'
    parser.add_argument('--demo',type=Path,default=bundled)
    args=parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser)
        try:
            for width in (320,1024):
                for en in (False,True):
                    p=browser.new_page(viewport={'width':width,'height':750})
                    p.context.set_offline(True)
                    demo(p,args.demo,english=en,animate=True)
                    print('PASS',width,'en' if en else 'zh','takeover in motion, two edits, two undos')
                    if args.demo.resolve()==bundled or p.locator('#boundary').count():
                        boundary_demo(p)
                        print('PASS',width,'en' if en else 'zh','center, both sides, prediction, retry')
                    p.close()
        finally:
            browser.close()
