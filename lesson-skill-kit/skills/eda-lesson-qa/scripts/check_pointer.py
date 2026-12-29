"""A single drag on a disposable Playwright page. Measures geometry, not latency."""
from math import isfinite


_UNSET = object()
_WATCH = """kind => {
    const ac = new AbortController()
    const s = {id:null, n:0, stop:()=>ac.abort()}
    for (const name of ['pointerdown','pointermove','pointerup','pointercancel']) {
        window.addEventListener(name, e => {
            if (!e.isPrimary || e.pointerType !== kind || s.ended) return
            if (name === 'pointerdown' && s.id === null) s.id = e.pointerId
            if (s.id !== e.pointerId) return
            s.n++; s.type=name; s.x=e.clientX; s.y=e.clientY
            s.ended=name==='pointerup'||name==='pointercancel'
        }, {capture:true, passive:true, signal:ac.signal})
    }
    return s
}"""
_ARRIVED = """([s,n,type,x,y]) => s.n>n && (s.ended || (s.type===type &&
    (x===null || (Math.abs(s.x-x)<1 && Math.abs(s.y-y)<1))))"""


def probe_drag(page, *, point, state, offsets, expected=_UNSET, touch=False,
               cancel=False, grab=(0, 0), project=None, tolerance=1, timeout_ms=1000):
    """Check pointer-following geometry, then compare the released or cancelled state.

    point() reads an anchor in viewport CSS pixels. offsets are cumulative from
    pointerdown. Optional project(dx, dy) returns the expected displacement of
    the anchor. state() reads an independent, stable, visible end state.
    """
    from playwright.sync_api import TimeoutError as PlaywrightTimeout

    offsets = [tuple(p) for p in offsets]
    if not any(p != (0, 0) for p in offsets):
        raise ValueError("Include a nonzero displacement")
    if cancel and not touch:
        raise ValueError("Cancellation uses an emulated touch contact")
    if cancel:
        expected = state()
    if expected is _UNSET:
        raise ValueError("Specify an independent post-release expectation")
    if not isfinite(tolerance) or tolerance < 0 or timeout_ms <= 0:
        raise ValueError("Use a finite nonnegative tolerance and a positive timeout")

    x0, y0 = point()
    x, y = x0 + grab[0], y0 + grab[1]
    events = page.evaluate_handle(_WATCH, "touch" if touch else "mouse")
    session = None
    active = False
    sequence = moves = queued = 0
    errors = []

    def receive(kind, tx=None, ty=None):
        nonlocal sequence, queued
        args = [events, sequence, kind, tx, ty]
        if not page.evaluate(_ARRIVED, args):
            if kind == "pointermove":
                queued += 1
            try:
                page.wait_for_function(_ARRIVED, arg=args, timeout=timeout_ms).dispose()
            except PlaywrightTimeout as exc:
                last = events.evaluate("s=>[s.type,s.n,s.x,s.y]")
                raise AssertionError(f"delivery: {kind} at {(tx,ty)}, last {last}") from exc
        sequence, a, b, actual = events.evaluate("s=>[s.n,s.x,s.y,s.type]")
        if actual != kind:
            raise AssertionError(f"interrupted: expected {kind}, received {actual}")
        return a, b

    def finger(action, *xy):
        points = [dict(x=xy[0], y=xy[1])] if xy else []
        session.send("Input.dispatchTouchEvent", {"type": action, "touchPoints": points})

    def frame():
        page.evaluate("()=>new Promise(done=>requestAnimationFrame(()=>done(true)))")

    try:
        if touch:
            session = page.context.new_cdp_session(page)
            finger("touchStart", x, y)
        else:
            page.mouse.move(x, y)
            page.mouse.down()
        active = True
        start = current = receive("pointerdown", x, y)
        previous = (0, 0)
        for sample, (dx, dy) in enumerate(offsets, 1):
            # Consecutive identical samples are holds. Returning to an earlier
            # coordinate after a reversal still requires a fresh event.
            if (dx, dy) != previous:
                tx, ty = x + dx, y + dy
                if touch:
                    finger("touchMove", tx, ty)
                else:
                    page.mouse.move(tx, ty)
                current = receive("pointermove", tx, ty)
                previous = dx, dy
                moves += 1
            frame()
            ended = events.evaluate("s=>s.ended&&s.type")
            if ended:
                raise AssertionError(f"interrupted: {ended} during sample {sample}")
            delta = current[0] - start[0], current[1] - start[1]
            u, v = project(*delta) if project else delta
            px, py = point()
            err = max(abs(px - x0 - u), abs(py - y0 - v))
            if not all(map(isfinite, (px, py, u, v, err))) or err > tolerance:
                raise AssertionError(f"geometry[{sample}]: expected {(x0+u,y0+v)}, got {(px,py)}")
            errors.append(err)
        if touch:
            finger("touchCancel" if cancel else "touchEnd")
        else:
            page.mouse.up()
        active = False
        receive("pointercancel" if cancel else "pointerup")
        frame()
        actual = state()
        outcome = "cancel" if cancel else "drop"
        if actual != expected:
            raise AssertionError(f"{outcome}: expected {expected!r}, got {actual!r}")
        return dict(outcome=outcome, moves=moves, holds=len(errors)-moves,
                    queued=queued, max_error_px=max(errors), final=actual)
    finally:
        if active:
            finger("touchCancel") if touch else page.mouse.up()
        if session:
            session.detach()
        events.evaluate("s=>s.stop()")
        events.dispose()
