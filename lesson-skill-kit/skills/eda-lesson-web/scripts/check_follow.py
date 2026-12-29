"""Verify a compact copy against the active source row, captions and playback control."""
import argparse
from pathlib import Path
from check_readout import check_readout


class Follow:
    """Measure a run of frozen facts after the student has positioned the page."""

    def __init__(self, page, *, control, source, source_cells, pin, cells, marker,
                 source_id='data-proof', pin_id='data-pinned', panel=None, tolerance=1):
        self.page, self.control, self.source = page, control, source
        self.source_cells, self.source_id = source_cells, source_id
        self.pin, self.pin_id = pin, pin_id
        self.cells, self.marker = cells, marker
        self.panel, self.tolerance = panel, tolerance
        page.evaluate('document.fonts.ready.then(()=>true)')
        self.anchor = self._position()

    def _position(self):
        pos = self.page.evaluate("""([selector,panel])=>{
          const nodes=document.querySelectorAll(selector)
          if(nodes.length!==1)return 'control count '+nodes.length
          const b=nodes[0], r=b.getBoundingClientRect()
          for(let p=b;p;p=p.parentElement)if(+getComputedStyle(p).opacity===0)return 'control hidden'
          if(!r.width||!r.height||r.top<0||r.bottom>innerHeight||r.left<0||r.right>innerWidth||
             !b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))return 'control unavailable'
          if(document.documentElement.scrollWidth>innerWidth+1)return 'horizontal overflow'
          const panels=panel?document.querySelectorAll(panel):[]
          if(panel&&panels.length!==1)return 'panel count '+panels.length
          return [scrollX,scrollY,r.left,r.top,panels[0]?.scrollLeft??0,panels[0]?.scrollTop??0,
                  innerWidth,innerHeight]
        }""", [self.control, self.panel])
        if isinstance(pos, str):
            raise AssertionError(pos)
        return pos

    def _steady(self):
        now = self._position()
        if now[-2:] != self.anchor[-2:]:
            raise AssertionError('new viewport, start a new observation')
        axes = ['scroll x','scroll y','button x','button y','panel x','panel y']
        for before, after, label in zip(self.anchor, now, axes):
            if abs(before-after) > self.tolerance:
                raise AssertionError(f'{label} moved {before} → {after}')

    def check(self, *, key, labels, captions, **effects):
        """Pass expected fields from a separate calculation. Source can be offscreen."""
        self._steady()
        problem = self.page.evaluate(r"""({source,sourceId,cells,key,labels})=>{
          const rows=document.querySelectorAll(source)
          if(rows.length!==1)return 'source count '+rows.length
          const row=rows[0], fields=[...row.querySelectorAll(cells)]
          if(row.getAttribute(sourceId)!==key)return 'source id'
          if(fields.length!==labels.length)return 'source field count'
          const clean=s=>s.trim().replace(/\s+/g,' ')
          for(const [i,cell] of fields.entries()){
            const r=cell.getBoundingClientRect()
            if(!r.width||!r.height||getComputedStyle(cell).visibility!=='visible')return 'source hidden'
            for(let p=cell;p;p=p.parentElement)if(+getComputedStyle(p).opacity===0)return 'source hidden'
            if(clean(cell.textContent)!==clean(labels[i]))return 'source field '+i+' '+cell.textContent
          }
        }""", dict(source=self.source, sourceId=self.source_id, cells=self.source_cells,
                   key=key, labels=labels))
        if problem:
            raise AssertionError(f'{key}: {problem}')
        result = check_readout(self.page, key=key, row=self.pin, proof_id=self.pin_id,
                               cells=self.cells, labels=labels, marker=self.marker,
                               captions=captions, **effects)
        self._steady()
        return result

    def cleared(self):
        """Use after leaving the step, when no source or compact fact should remain."""
        problem = self.page.evaluate("""({source,pin,pinId})=>{
          if(document.querySelector(source))return 'source still active'
          const rows=document.querySelectorAll(pin)
          if(rows.length>1)return 'duplicate pin'
          const row=rows[0]
          if(!row)return
          if(row.hasAttribute(pinId)||row.textContent.trim())return 'stale pin'
          if(row.getClientRects().length)return 'pin still shown'
        }""",dict(source=self.source,pin=self.pin,pinId=self.pin_id))
        if problem:
            raise AssertionError(problem)


def main(args):
    from playwright.sync_api import sync_playwright
    url = (Path(__file__).resolve().parents[1]/'assets/wire.html').as_uri()

    def watch():
        return Follow(page, control='#next',source='#rows [aria-current=true]',source_cells='b,strong',
                      pin='#pin',cells='b,strong',marker='i',panel='.diagram')

    def fact(key, b=4, up=3, total=6):
        name, value, zh, en = {
            'x': ('横长','4 − 1 = 3','向右走 3 格。','Move 3 units right.'),
            'y': ('竖长',f'{b} − 1 = {up}',f'向上走 {up} 格。',f'Move {up} units up.'),
            'sum': ('总长',f'3 + {up} = {total}',f'两段相加，共 {total} 格。',
                    f'Add the two lengths to get {total} units.'),
        }[key]
        return dict(key=key,labels=[name,value],
                    captions={'#zh [aria-current]':zh,'#en [aria-current]':en})

    def place(top):
        page.evaluate("y=>scrollBy(0,document.querySelector('#next').getBoundingClientRect().top-y)",top)
        run=watch()
        assert abs(run.anchor[3]-top)<1,run.anchor
        return run

    def tap(selector):
        # Locator.click may scroll, masking a page that moves the controls.
        r=page.locator(selector).bounding_box()
        page.touchscreen.tap(r['x']+r['width']/2,r['y']+r['height']/2)

    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser,headless=True)
        print('Chromium',browser.version)
        page=browser.new_page(viewport={'width':320,'height':568},is_mobile=True,has_touch=True)
        page.context.set_offline(True)
        page.set_default_timeout(3000)
        for top in [340,480]:
            for b,up,total in [(4,3,6),(3,2,5),(6,5,8)]:
                page.goto(url)
                page.select_option('#target',str(b))
                run=place(top)
                for key in ['x','y','sum']:
                    if key!='x':
                        tap('#next')
                    run.check(**fact(key,b,up,total))
                    if args.pictures and b==4 and key=='y':
                        args.pictures.mkdir(exist_ok=True,parents=True)
                        page.screenshot(path=args.pictures/f'wire-{top}.png',scale='css')
                tap('#clear')
                run.cleared()
                tap('#next')
                run.check(**fact('x'))
            print('PASS',top,'12 row checks, 3 exits')

        # Change B while staying on the vertical segment, then resize in both directions.
        tap('#next')
        page.select_option('#target','4')
        place(340).check(**fact('y'))
        page.set_viewport_size({'width':1200,'height':900})
        page.evaluate('scrollTo(0,0)')
        assert not page.is_visible('#pin')
        if args.pictures:
            page.screenshot(path=args.pictures/'wire-desktop.png',scale='css')
        check_readout(page,**fact('y'),row='#rows [aria-current]',cells='b,strong',marker='i')
        page.set_viewport_size({'width':320,'height':568})
        place(340).check(**fact('y'))
        print('PASS edit same object, narrow → desktop → narrow')

        # Horizontal and vertical readings tie. Corrupt only one layer at a time.
        faults={
            'source id': 'src.dataset.proof="x"',
            'source field 1': 'src.querySelector("strong").textContent="4 − 1 = 4"',
            'source count 2': 'src.previousElementSibling.setAttribute("aria-current","true")',
            'source hidden': 'src.style.opacity=0',
            'row id': 'pin.dataset.pinned="x"',
            'count 2': 'const copy=pin.cloneNode(true);copy.hidden=true;pin.after(copy)',
            'text cell0': 'pin.querySelector("b").textContent="横长"',
            'unpainted fields cell1': 'pin.querySelector("strong").style.visibility="hidden"',
            'caption id': 'document.querySelector("#en [aria-current]").dataset.fact="x"',
            'button y moved': 'button.style.transform="translateY(9px)"',
            'control hidden': 'button.style.opacity=0',
            'scroll y moved': 'scrollBy(0,10)',
            'panel y moved': 'document.querySelector(".diagram").scrollTop=20',
            'stale pin': 'clear.click();pin.textContent="3"',
            'source still active': 'clear.click();src.setAttribute("aria-current","true")',
        }
        for expected, change in faults.items():
            page.goto(url)
            if expected=='panel y moved':
                page.evaluate("""()=>{
                  const diagram=document.querySelector('.diagram')
                  diagram.style.height=(diagram.offsetHeight-60)+'px'
                  diagram.style.overflowY='auto'
                }""")
            run=place(340)
            tap('#next')
            page.evaluate("""()=>{
              const src=document.querySelector('#rows [aria-current]'),pin=document.querySelector('#pin'),
                clear=document.querySelector('#clear'),button=document.querySelector('#next')
            """+change+'}')
            try:
                if change.startswith('clear.click()'):
                    run.cleared()
                else:
                    run.check(**fact('y'))
            except AssertionError as exc:
                if expected not in str(exc):
                    raise
                print('CAUGHT',expected)
            else:
                raise AssertionError('missed '+expected)
        print('PASS',len(faults),'controls')
        browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Path to a local Chromium executable')
    parser.add_argument('--pictures',type=Path,help='Save narrow viewport screenshots')
    main(parser.parse_args())
