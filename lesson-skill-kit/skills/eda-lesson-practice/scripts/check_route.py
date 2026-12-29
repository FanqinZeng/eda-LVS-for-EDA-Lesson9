"""Probe a changing question menu and the difference between retrying and editing."""
from pathlib import Path
import argparse

if __package__:
    from .check_retry import read_menu, Record
    from .check_reveal import capture, verify
else:
    from check_retry import read_menu, Record
    from check_reveal import capture, verify


def check_route(summary, rows, *, ids, marks, current, expected, choice, selected):
    """rows is an ordered sequence of (observed ID, visible label) pairs.
    ids, marks, expected and selected come from an independent test plan.
    Pass None for choice or selected when no answer is selected.
    """
    ids = list(ids)
    if (not ids or any(not isinstance(k, str) or not k.strip() for k in ids)
            or len(ids) != len(set(ids)) or expected not in ids):
        raise ValueError("Use unique, nonempty task IDs and a known task")
    if not set(marks) <= set(ids) or any(type(ok) is not bool for ok in marks.values()):
        raise ValueError("Only mark submitted tasks, as True or False")
    if selected is not None and expected not in marks:
        raise ValueError("A selected answer needs a submitted mark")
    pairs = list(rows)
    keys = [key for key, _ in pairs]
    if keys != ids:
        raise AssertionError(f"order: {keys} != {ids}")
    actual = read_menu(summary, dict(pairs))
    goal = Record(sum(marks.values()), len(ids), marks)
    if actual != goal:
        raise AssertionError(f"score: {actual} != {goal}")
    if current != expected:
        raise AssertionError(f"step: {current} != {expected}")
    if type(choice) is not type(selected) or choice != selected:
        raise AssertionError(f"choice: {choice!r} != {selected!r}")
    return actual


def controls():
    # Same score, wrong task. A total alone cannot detect the substitution.
    args = dict(summary="1 / 3",rows=[("a",""),("new","✓"),("b","")],
                ids=["a","new","b"], marks={"new":True},current="new",expected="new",
                choice=None,selected=None)
    check_route(**args)
    errors = [
        ("score",dict(summary="1 / 2")),
        ("score",dict(rows=[("a","✓"),("new",""),("b","")])),
        ("order",dict(rows=[("a",""),("new","✓"),("new","")])),
        ("order",dict(rows=[("new","✓"),("a",""),("b","")])),
        ("step",dict(current="b")),
        ("choice",dict(choice="0"))]
    for label, override in errors:
        try:
            check_route(**{**args, **override})
        except AssertionError as exc:
            if str(exc).startswith(label+":"):
                continue
            raise
        raise AssertionError("Missed "+label)
    print("PASS",len(errors),"injected menu, mark, step and selection faults")


def demo(page, html, width):
    page.context.set_offline(True)
    page.set_default_timeout(3500)
    page.goto(html.resolve().as_uri())
    def click(key):
        page.click('#'+key)
    original = ['wire', 'value']
    expanded = ['wire', 'flip', 'value']
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    checks = 0

    def observe(ids, current, marks, selected=None, *, proof='', pattern=''):
        nonlocal checks
        readings = page.evaluate("""() => {
            const keys = selector => [...document.querySelectorAll(selector)].map(b=>b.dataset.key)
            return {rows: [...document.querySelectorAll('#menu button')].map(b=>[b.dataset.key,b.innerText]),
                    summary: document.getElementById('score').innerText,
                    step: keys('#menu [aria-current="true"]'),
                    choice: keys('#options [aria-pressed="true"]'),
                    wide: document.documentElement.scrollWidth>innerWidth}
        }""")
        if len(readings['step']) != 1 or len(readings['choice']) > 1 or readings["wide"]:
            raise AssertionError(readings)
        step = readings['step'][0]
        choice = (readings['choice'] or [None])[0]
        check_route(readings['summary'], readings['rows'], ids=ids, marks=marks,
                    current=step, expected=current, choice=choice, selected=selected)
        if not page.locator('#notes').evaluate('n=>n.open'):
            raise AssertionError('Transcript closed')
        zones = {'caption':'#caption','notes':'#script','options':'#options',
                 'reply':'#feedback','menu':'#menu','inputs':'#values','ask':'#ask'}
        need = {'inputs':[pattern or 'D0 =']}
        if proof:
            need.update(notes=[proof], reply=[proof])
        else:
            if page.inner_text('#feedback') or page.text_content('#out') != 'Y = ?':
                raise AssertionError('Stale answer on page')
            need['notes'] = [page.inner_text('#ask')]
        verify(capture(page, step, zones), expected_step=current,
               phase='answered' if proof else 'question', need=need,
               answers=['选中 D', 'selects D0.', 'selects D1.', 'Y = 0', 'Y = 1'])
        checks += 1

    observe(original,'wire',{})
    click('options button:nth-child(1)')
    observe(original,'wire',{'wire':True},'0',proof='选中 D0')
    click('next')
    observe(original,'value',{'wire':True})
    click('options button:nth-child(1)')
    both = {'wire':True,'value':True}
    observe(original,'value',both,'0',proof='Y = 0')
    click('s')
    observe(expanded,'value',{},pattern='S = 1')
    click('menu [data-key=flip]')
    observe(expanded,'flip',{})
    click('options button:nth-child(2)')
    observe(expanded,'flip',{'flip':False},'1',proof='Y = 0')
    click('lang')
    observe(expanded,'flip',{'flip':False},'1',proof='Suppose S = 0 selects D0')
    click('retry')
    observe(expanded,'flip',{'flip':False})
    click('options button:nth-child(1)')
    observe(expanded,'flip',{'flip':True},'0',proof='Y = 0')
    click('d0')
    observe(expanded,'flip',{},pattern='D0 = 1')
    click('options button:nth-child(2)')
    observe(expanded,'flip',{'flip':True},'1',proof='Y = 1')
    click('retry'); click('next')
    observe(expanded,'value',{'flip':True})
    click('undo')
    observe(expanded,'flip',{'flip':True},'0',proof='Y = 0',pattern='D0 = 0')
    click('undo')
    observe(original,'value',both,'0',proof='Now S = 0 selects D0')
    click('retry')
    observe(original,'value',both)
    click('s'); click('s')
    observe(expanded,'value',{},pattern='S = 0')
    click('reset')
    observe(original,'wire',{})
    if errors:
        raise AssertionError(errors)
    print(width, 'PASS', checks, 'states, insertion, changed answer, retry, skip, two undos, reset')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Installed Chromium or Edge executable')
    parser.add_argument('--demo',type=Path,default=Path(__file__).resolve().parents[1]/'assets/mux.html')
    args = parser.parse_args()
    if not args.demo.is_file():
        parser.error('Demo file missing')
    controls()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=args.browser)
        try:
            for w in (320, 1024):
                p=b.new_page(viewport={'width':w,'height':790})
                demo(p,args.demo,w)
                p.close()
        finally:
            b.close()


if __name__=='__main__':
    main()
