"""Check screen-space board stability during a drag. Only the demo needs Playwright."""
from math import isfinite
from pathlib import Path
from typing import NamedTuple


class Rect(NamedTuple):
    x: float
    y: float
    width: float
    height: float


class Shift(NamedTuple):
    index: int
    dx: float
    dy: float
    dw: float
    dh: float


class BoardShift(AssertionError):
    def __init__(self, shifts):
        self.shifts = shifts
        super().__init__(f"{len(shifts)} shifted samples in CSS px, first {shifts[0]}")


def check_viewport(origin, held, *, offsets=None, tolerance=0.5):
    """Compare board rectangles in CSS pixels, including moves that later reverse.

    offsets is an optional independent sequence of intended (dx,dy) translations
    from origin, one per sample. Internal panning with a fixed outer box needs
    no offsets. For intended resize, supply a different reference per phase.
    """
    frames = list(held)
    shifts = [(0, 0)] * len(frames) if offsets is None else list(offsets)
    if not frames or len(frames) != len(shifts):
        raise ValueError("Need at least one sample and one expected translation per sample")
    if not isfinite(tolerance) or tolerance < 0:
        raise ValueError("Use a finite nonnegative tolerance")
    for r in [origin, *frames]:
        if not all(map(isfinite, r)) or r.width <= 0 or r.height <= 0:
            raise ValueError("Use visible rectangles with finite coordinates")
    errors = []
    for i, (r, (dx, dy)) in enumerate(zip(frames, shifts)):
        delta = Shift(i, r.x-origin.x-dx, r.y-origin.y-dy,
                      r.width-origin.width, r.height-origin.height)
        if not all(map(isfinite, delta)):
            raise ValueError("Check coordinates and intended translations")
        if max(map(abs, delta[1:])) > tolerance:
            errors.append(delta)
    if errors:
        raise BoardShift(errors)


def watch(page, selector, *, scroller=None):
    """Arm once, before pointerdown. Measure the container, not the dragged child."""
    page.evaluate("""([selector,outer])=>{
        if(window.__edaDragBox)throw Error('Collect the previous trace first')
        const nodes=document.querySelectorAll(selector)
        if(nodes.length!==1)throw Error('Need one visible board')
        const board=nodes[0], frames=[]
        const parents=outer===null?[]:document.querySelectorAll(outer)
        const pane=parents[0]
        if(outer!==null&&(parents.length!==1||pane===board||!pane.contains(board)))
            throw Error('Select a single scrolling ancestor of the board')
        const rect=()=>{
            const {x,y,width,height}=board.getBoundingClientRect()
            const values=[x,y,width,height]
            if(pane)values.push(pane.getBoundingClientRect().top,pane.scrollTop,pane.clientHeight,pane.scrollHeight)
            return values
        }
        const ctrl=new AbortController(), options={capture:true,signal:ctrl.signal}
        let id=null, origin, stop, raf, press, moved=false, held=0
        const loop=()=>{
            frames.push(rect())
            if(moved)held++
            raf=requestAnimationFrame(loop)
        }
        window.addEventListener('pointerdown',e=>{
            if(id!==null||!e.isPrimary||!e.composedPath().includes(board))return
            press=[e.clientX,e.clientY];id=e.pointerId
            origin=rect();raf=requestAnimationFrame(loop)
        },options)
        window.addEventListener('pointermove',e=>{
            if(id===e.pointerId&&(e.clientX!==press[0]||e.clientY!==press[1]))moved=true
        },options)
        for(const type of ['pointerup','pointercancel']){
            window.addEventListener(type,e=>{
                if(id!==e.pointerId)return
                stop=type;frames.push(rect());cancelAnimationFrame(raf);ctrl.abort()
            },options)
        }
        window.__edaDragBox=()=>{
            ctrl.abort();cancelAnimationFrame(raf);delete window.__edaDragBox
            return {origin,frames,held,stop}
        }
    }""", [selector,scroller])


def _take(page, end):
    shot = page.evaluate('()=>window.__edaDragBox()')
    if end not in ('pointerup', 'pointercancel') or shot.get('stop') != end or not shot['held']:
        raise ValueError(f"Need a sampled move before {end}. Observed {shot['held']} frames and {shot.get('stop')}")
    return shot


def collect(page, *, end='pointerup'):
    """Read after release (or deliberate cancel). A missed gesture is not a pass."""
    shot = _take(page, end)
    return Rect(*shot['origin'][:4]), [Rect(*xywh[:4]) for xywh in shot['frames']]


class Sample(NamedTuple):
    board: Rect
    pane_top: float
    scroll: float
    height: float
    extent: float

    @property
    def limit(self):
        return self.extent - self.height


class Motion(NamedTuple):
    dy: float
    pane_dy: float
    scroll_lost: float
    internal_dy: float
    range_lost: float


def collect_scroll(page, *, end='pointerup'):
    """Same sampling as collect(), including the scrolling ancestor named in watch()."""
    shot = _take(page, end)
    def sample(r):
        if len(r) != 8:
            raise ValueError('Start with watch(page, board, scroller=panel)')
        return Sample(Rect(*r[:4]), *r[4:])
    return sample(shot['origin']), [sample(r) for r in shot['frames']]


def explain_scroll(origin, held, *, at_end=True):
    """Decompose CSS-pixel y changes in an unscaled vertical scroller.

    Returns observations, never a pass/fail verdict. Call check_viewport too.
    A fully visible panel can be at its end without any overflow. In that
    case a moving board can reveal the effect of vertical centering.
    """
    frames = list(held)
    if not frames:
        raise ValueError('No frames during the gesture')
    for r in [origin, *frames]:
        if (not all(map(isfinite, (*r.board, *r[1:]))) or r.board.width <= 0
                or r.board.height <= 0 or r.height <= 0 or r.limit < 0
                or not -1 <= r.scroll <= r.limit + 1):
            raise ValueError('Use a visible panel with a normal top-to-bottom scroll range')
    if at_end and origin.limit - origin.scroll > 1:
        raise ValueError('The panel was not at its end on pointerdown')
    out = []
    for r in frames:
        dy = r.board.y - origin.board.y
        pane_dy = r.pane_top - origin.pane_top
        lost = origin.scroll - r.scroll
        out.append(Motion(dy, pane_dy, lost, dy - pane_dy - lost, origin.limit - r.limit))
    return out


def controls():
    """A planned translation, unexplained drift, transient resize and invalid input."""
    a, b, c = Rect(12, 48, 220, 120), Rect(12, 66, 220, 120), Rect(12, 48, 220, 117)
    check_viewport(a, [b, a], offsets=[(0, 18), (0, 0)])
    for kwargs in ({}, {'offsets': [(0, 17), (0, 0), (0, 0)]}):
        try:
            check_viewport(a, [b, c, a], **kwargs)
        except BoardShift as exc:
            assert [v.index for v in exc.shifts] == [0, 1]
            assert exc.shifts[0].dy == (1 if kwargs else 18)
            assert exc.shifts[1].dh == -3
        else:
            raise AssertionError("A recovered shift was lost")
    for frames in ([], [a._replace(width=0)], [a._replace(x=float('nan'))]):
        try:
            check_viewport(a, frames)
        except ValueError:
            continue
        raise AssertionError("Insufficient evidence counted as stable")


def demo(page, path, english=False):
    page.context.set_offline(True)
    page.goto(Path(path).resolve().as_uri())
    if english:
        page.click('#lang')
    for first, mode in [(True, 'insert'), (False, 'reserve')]:
        page.click('#'+mode)
        x,y,pitch = page.locator('#pin').evaluate("""e=>{
            const m=e.getScreenCTM();return [m.e,m.f,60*m.a]
        }""")
        page.mouse.move(x, y)
        watch(page, '#board')
        page.mouse.down()
        page.mouse.move(x+2*pitch, y, steps=5)
        page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
        cx,cy = page.locator('#pin').evaluate("e=>[e.getScreenCTM().e,e.getScreenCTM().f]")
        assert abs(cx-x-2*pitch) < .5
        page.mouse.up()
        origin, held = collect(page)
        try:
            check_viewport(origin, held)
        except BoardShift as exc:
            if not first:
                raise
            peak = max(s.dy for s in exc.shifts)
            assert peak > 1 and abs(peak-(cy-y)) < .5
        else:
            assert not first and abs(cy-y) < .5
            peak = 0
        after = page.locator('#board').bounding_box()
        assert abs(after['y']-origin.y) < .5
        assert page.locator('tr.active td').all_inner_texts()[1:] == ['5',f'{peak:.1f} px']
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        print(mode, 'column 5, peak shift', round(peak,2),'px, final shift 0 px')
    # One extra pass where only the middle of the held gesture moves.
    page.mouse.move(cx, cy)
    watch(page, '#board')
    page.mouse.down()
    page.mouse.move(cx-pitch, cy)
    page.evaluate("""()=>new Promise(ok=>{
        const board=document.getElementById('board')
        board.style.transform='translateY(-8px)'
        requestAnimationFrame(()=>requestAnimationFrame(()=>{
            board.style.transform=''
            requestAnimationFrame(ok)
        }))
    })""")
    page.mouse.up()
    origin, held = collect(page)
    try:
        check_viewport(origin, held)
    except BoardShift as exc:
        assert all(s.dy == -8 for s in exc.shifts) and held[-1] == origin
        print('Recovered mid-drag 8 px excursion detected')
    else:
        raise AssertionError('Missed shift between press and release')


def scroll_controls():
    a = Sample(Rect(5, 20, 120, 100), 10, 120, 250, 370)
    b = Sample(a.board._replace(y=65), 10, 75, 250, 325)
    assert explain_scroll(a, [b, a]) == [Motion(45, 0, 45, 0, 45), Motion(0, 0, 0, 0, 0)]
    # No scroll range at either time. Centering moved the board by 17 px
    # within a parent that itself moved by 3 px.
    fixed = a._replace(scroll=0, extent=250)
    centered = fixed._replace(board=a.board._replace(y=40), pane_top=13)
    assert explain_scroll(fixed, [centered]) == [Motion(20, 3, 0, 17, 0)]
    # Inverse effects can cancel. A stable box alone cannot prove no scrolling.
    assert explain_scroll(a, [b._replace(board=a.board)]) == [Motion(0, 0, 45, -45, 45)]
    for start, frames in [(a, []), (a._replace(scroll=80), [b]),
                          (a, [b._replace(height=0)]), (a, [b._replace(scroll=float('nan'))])]:
        try:
            explain_scroll(start, frames)
        except ValueError:
            continue
        raise AssertionError('An invalid or misplaced trace passed')
    assert explain_scroll(a._replace(scroll=80), [b], at_end=False)[0].scroll_lost == 5


def scroll_demo(page, path, english=False):
    page.context.set_offline(True)
    page.goto(path.resolve().as_uri())
    if english:
        page.click('#lang')
    for mode in ('remove', 'keep'):
        page.click('#'+mode)
        pin = page.locator('#pin')
        pane = page.locator('#pane')
        pin.scroll_into_view_if_needed()
        pane.evaluate('el=>el.scrollTop=el.scrollHeight')
        x,y,pitch = pin.evaluate('el=>{const m=el.getScreenCTM();return [m.e,m.f,60*m.a]}')
        assert 0 < y < page.viewport_size['height']
        grade = page.locator('#grade').bounding_box()['height']
        page.mouse.move(x,y)
        watch(page, '#board', scroller='#pane')
        page.mouse.down()
        page.mouse.move(x+2*pitch, y, steps=4)
        page.evaluate('()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))')
        assert not page.is_visible('#grade')
        assert page.get_attribute('#pin','aria-valuenow')=='6'
        page.mouse.up()
        origin, held = collect_scroll(page)
        motion = explain_scroll(origin, held)
        assert origin.limit > grade
        peak = max(motion, key=lambda f:(abs(f.dy),abs(f.range_lost)))
        try:
            check_viewport(origin.board, [r.board for r in held])
        except BoardShift:
            assert mode == 'remove'
            assert abs(peak.dy-grade)<1 and abs(peak.range_lost-grade)<1
            assert abs(peak.internal_dy)<.5 and abs(peak.scroll_lost-peak.dy)<.5
        else:
            assert mode == 'keep'
            assert all(abs(f.scroll_lost)<.5 and f.range_lost==0 for f in motion)
        assert abs(page.locator('#board').bounding_box()['y']-origin.board.y)<.5
        assert abs(pane.evaluate('el=>el.scrollTop')-origin.scroll)<.5
        assert page.is_visible('#grade') and page.inner_text('#calc')=='6 − 1 = 5 > 4'
        cells=page.locator('tr.active td').all_inner_texts()
        assert cells[1]=='6'
        assert abs(float(cells[2].split()[0])-peak.scroll_lost)<.1
        assert abs(float(cells[3].split()[0])-peak.dy)<.1
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        print(mode, 'column 6, board drop',round(peak.dy,2),'px, lost scroll',round(peak.scroll_lost,2),'px, final shift 0 px')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Path to a local Chromium or Edge executable')
    parser.add_argument('--scroll-only',action='store_true',help='Only try the graded scroll panel')
    args=parser.parse_args()
    controls()
    scroll_controls()
    from playwright.sync_api import sync_playwright
    path=Path(__file__).resolve().parents[1]/'assets/viewport.html'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser)
        try:
            for width in (320,1024):
                for en in (False,True):
                    p=browser.new_page(viewport={'width':width,'height':830})
                    if not args.scroll_only:
                        demo(p,path,en)
                    scroll_demo(p,path.with_name('scroll.html'),en)
                    p.close()
                    print('PASS',width,'en' if en else 'zh')
        finally:
            browser.close()
