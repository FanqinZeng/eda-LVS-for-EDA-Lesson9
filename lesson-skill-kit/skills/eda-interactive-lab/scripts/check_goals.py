"""Compare observed laboratory evidence with an independent control.

Run without positional arguments to check the included offline fanout example.
Import Evidence and compare without Playwright to use an external observer.
"""
import argparse
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Evidence:
    """One displayed revision. submitted=None means no score yet."""
    reading: str
    compliant: bool
    task: str
    met: bool
    submitted: Optional[bool]

    def __post_init__(self):
        for name in ('reading', 'task'):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(name + ' must have a reading')
        for name in ('compliant', 'met', 'submitted'):
            value = getattr(self, name)
            if value is None and name == 'submitted':
                continue
            if type(value) is not bool:
                raise ValueError(name + ' requires a boolean')


def compare(expected, observed):
    """Return every mismatched field, without assuming compliance earns credit."""
    if not isinstance(expected, Evidence) or not isinstance(observed, Evidence):
        raise TypeError('Use two Evidence instances')
    return {f.name: (getattr(expected, f.name), getattr(observed, f.name))
            for f in fields(Evidence) if getattr(expected, f.name) != getattr(observed, f.name)}


def observe(page, en):
    """Decode actual labels, never infer a result from another column."""
    values = page.evaluate("""()=>Object.fromEntries(
        ['reading','rule','target','goal','score'].map(id=>{
            const el=document.getElementById(id)
            if(!el.getClientRects().length)throw Error(id+' is hidden')
            return [id,el.innerText]
        }))""")
    rule = {'Pass' if en else '通过': True}
    for side in ('A', 'B'):
        for n in range(1, 4):
            rule[f'{side} over by {n}' if en else f'{side} 超限 {n}'] = False
    live = {'Met':True, 'Not met':False} if en else {'已满足':True, '未满足':False}
    score = {'1 / 1':True, '0 / 1':False, ('Not submitted' if en else '未提交'):None}
    return Evidence(values['reading'], rule[values['rule']], values['target'],
                    live[values['goal']], score[values['score']])


def controls(page, width, path):
    """Check selected input sequences, including the same wiring under opposite goals."""
    page.goto(path.resolve().as_uri())
    page.set_default_timeout(3000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    click = page.tap if width < 500 else page.click
    def verify(a, b, target, valid, met, submitted, en=False):
        labels = (('让一个缓冲器恰好多带一个负载。','让两个缓冲器都不超限。'),
                  ('Exceed the limit by exactly one load on either buffer.',
                   'Keep both buffers within the limit.'))
        expected = Evidence(f'A {a} · B {b}', valid, labels[int(en)][target], met, submitted)
        rule = {(3,3):('通过','Pass'), (4,2):('A 超限 1','A over by 1'),
                (5,1):('A 超限 2','A over by 2'), (2,4):('B 超限 1','B over by 1')}
        if page.inner_text('#rule') != rule[a,b][int(en)]:
            raise AssertionError('Wrong buffer or excess load count')
        failures = compare(expected, observe(page, en))
        if failures:
            raise AssertionError(failures)
        if not page.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth &&
              [...document.querySelectorAll('button,dt,dd')].every(e=>e.scrollWidth<=e.clientWidth+1)"""):
            raise AssertionError('Narrow layout clipped')
    verify(3,3,0,True,False,None)
    click('#check')
    verify(3,3,0,True,False,False)
    click('#L4')
    verify(4,2,0,False,True,None)
    click('#check')
    verify(4,2,0,False,True,True)
    click('#lang')
    verify(4,2,0,False,True,True,True)
    click('#fix')
    verify(4,2,1,False,False,None,True)
    click('#check')
    verify(4,2,1,False,False,False,True)
    click('#undo')
    verify(4,2,0,False,True,True,True)
    click('#L5')
    verify(5,1,0,False,False,None,True)
    click('#reset')
    page.focus('#L1')
    page.keyboard.press('Enter')
    verify(2,4,0,False,True,None,True)
    click('#fix')
    click('#L4')
    click('#check')
    verify(3,3,1,True,True,True,True)
    click('#lang')
    verify(3,3,1,True,True,True)
    # Change one visible cell on a fault that correctly earned a point.
    click('#fault')
    click('#L1')
    click('#check')
    verify(4,2,0,False,True,True)
    truth = Evidence('A 4 · B 2',False,'让一个缓冲器恰好多带一个负载。',True,True)
    for name, selector, fake in [('reading','#reading','A 2 · B 4'), ('compliant','#rule','通过'),
                                 ('task','#target','让两个缓冲器都不超限。'), ('met','#goal','未满足'),
                                 ('submitted','#score','未提交')]:
        saved = page.inner_text(selector)
        page.locator(selector).evaluate('(el,msg)=>el.textContent=msg', fake)
        failed = compare(truth, observe(page, False))
        page.locator(selector).evaluate('(el,msg)=>el.textContent=msg', saved)
        if list(failed) != [name]:
            raise AssertionError((name, failed))
    if errors:
        raise AssertionError(errors)
    print('PASS', width, '13 checks, both tasks and languages, 5 isolated faults')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--browser', help='Local Chromium or Edge executable')
    args = cli.parse_args()
    from playwright.sync_api import sync_playwright
    path = Path(__file__).resolve().parents[1] / 'assets/goals.html'
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=args.browser)
        for width in (320, 980):
            page = b.new_page(viewport=dict(width=width,height=815), has_touch=width<500)
            page.context.set_offline(True)
            controls(page, width, path)
            page.close()
        b.close()


if __name__ == '__main__':
    main()

