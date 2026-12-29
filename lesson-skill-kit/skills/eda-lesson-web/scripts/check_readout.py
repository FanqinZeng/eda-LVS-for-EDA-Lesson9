"""Check a frozen bilingual explanation and its visible row on a disposable page."""
import argparse
from io import BytesIO
from pathlib import Path

_MEASURE = r"""({row, cell, marker, captions, key, labels, proofId, captionId}) => {
  const errors = [], fields = [], accents = []
  const clean = s => s.trim().replace(/\s+/g,' ')
  const one = selector => document.querySelector(selector)
  for (const selector of [row,marker,...Object.keys(captions)]) {
    const n = document.querySelectorAll(selector).length
    if (n!==1) return {errors:['count '+n+' for '+selector]}
  }
  function rect(name, r, dest) {
    const box = [Math.floor(r.left), Math.floor(r.top), Math.ceil(r.right), Math.ceil(r.bottom)]
    if (!r.width || !r.height || box[0]<0 || box[1]<0 || box[2]>innerWidth || box[3]>innerHeight)
      errors.push('viewport '+name+' '+box)
    dest.push([name,box])
  }
  function text(name, el, want, subtitle=false) {
    const got = clean(el.textContent)
    if (!got || got!==clean(want)) errors.push('text '+name+' '+got+' != '+want)
    const range = document.createRange()
    range.selectNodeContents(el)
    const parts = [...range.getClientRects()].filter(r=>r.width>0 && r.height>0)
    if (!parts.length) errors.push('hidden '+name)
    for (const r of parts) {
      rect(name,r,fields)
      if (subtitle) accents.push(fields.at(-1))
    }
    // A visible equation can still have its result covered. Sample the
    // digits separately, excluding spaces and punctuation.
    if (el.childNodes.length===1 && el.firstChild.nodeType===Node.TEXT_NODE) {
      for (const hit of el.textContent.matchAll(/[0-9]+/g)) {
        range.setStart(el.firstChild,hit.index)
        range.setEnd(el.firstChild,hit.index+hit[0].length)
        for (const r of range.getClientRects()) rect(name,r,fields)
      }
    }
  }
  const proof = one(row), cue = one(marker)
  if (proof.getAttribute(proofId)!==key) errors.push('row id')
  const lines = document.querySelectorAll(cell)
  if (lines.length!==labels.length) errors.push('label count')
  else lines.forEach((el,i)=>text('cell'+i,el,labels[i]))
  const a=cue.getBoundingClientRect()
  rect('marker',a,accents)
  const y=(a.top+a.bottom)/2
  // An SVG group can grow to include a misplaced marker. Use the labels.
  if (y<Math.min(...fields.map(f=>f[1][1])) || y>Math.max(...fields.map(f=>f[1][3])))
    errors.push('marker position')
  for (const [selector,expected] of Object.entries(captions)) {
    const node=one(selector)
    if (node.getAttribute(captionId)!==key) errors.push('caption id '+selector)
    text(selector,node,expected,true)
  }
  for (let i=0;i<fields.length;i++) {
    const [name,[x,y,r,b]]=fields[i]
    for (const [other,[X,Y,R,B]] of fields.slice(0,i))
      if (name!==other && Math.min(r,R)-Math.max(x,X)>2 && Math.min(b,B)-Math.max(y,Y)>2)
        errors.push('overlap '+name+' '+other)
  }
  return {errors,fields,accents}
}"""


def check_readout(page, *, key, row, cells, labels, marker, captions,
                  proof_id='data-proof', caption_id='data-fact',
                  marker_off='visibility:hidden!important',
                  caption_off='text-decoration-color:transparent!important'):
    """Assert one active row, exact independent text, visible ink and visible marks.

    Use CSS selectors on a paused Chromium page. Cells and marker selectors
    are relative to the row. Text items are leaves. See references/readout.md.
    """
    from PIL import Image, ImageChops
    if not (key and row and cells and labels and captions and marker):
        raise ValueError('Specify the fact, row, cells, labels, marker and captions')
    cell = f':is({row}) :is({cells})'
    bar = f':is({row}) :is({marker})'
    subs = ','.join(captions)
    page.evaluate('document.fonts.ready.then(()=>true)')
    result = page.evaluate(_MEASURE, dict(key=key, row=row, cell=cell, labels=labels,
                           marker=bar, captions=captions, proofId=proof_id, captionId=caption_id))
    errors = result['errors']
    if errors:
        raise AssertionError(f'{key}: '+', '.join(dict.fromkeys(errors)))

    def capture(style=None):
        return Image.open(BytesIO(page.screenshot(scale='css',style=style))).convert('RGB')

    # A locator screenshot may scroll the row into view, hiding a defect.
    base = capture()
    fade = '-webkit-text-fill-color:transparent!important;fill:transparent!important;text-shadow:none!important'
    ink = ImageChops.difference(base, capture(f'{cell},{subs}{{{fade}}}'))
    accent = ImageChops.difference(base, capture(f'{bar}{{{marker_off}}}{subs}{{{caption_off}}}'))
    drift = ImageChops.difference(base, capture())
    for group, delta, pad in [('fields',ink,0),('accents',accent,3)]:
        for name,(x,y,r,b) in result[group]:
            box = (x-pad,y-pad,r+pad,b+pad)
            # A repaint can change antialiased edge pixels. Require a stronger
            # signal than the noise floor and compare against the restored view.
            if max(ch[1] for ch in drift.crop(box).getextrema()) > 32:
                errors.append(f'unstable {name}')
            elif max(ch[1] for ch in delta.crop(box).getextrema()) <= 32:
                errors.append(f'unpainted {group} {name}')
    if errors:
        raise AssertionError(f'{key}: '+', '.join(dict.fromkeys(errors)))
    return result


def main(args):
    from playwright.sync_api import sync_playwright

    def inspect(key):
        labels, zh, en = {
            'a': (['输入 A','3 ns'],'A 在 3 ns 到达。','A arrives at 3 ns.'),
            'b': (['输入 B',f'{b} ns'],f'B 在 {b} ns 到达。',f'B arrives at {b} ns.'),
            'q': (['输出 Q',f'{t} + 2 = {q} ns'],f'等到 {t} ns，再加门延迟，Q 在 {q} ns 稳定。',
                  f'Both inputs are ready at {t} ns. Add the gate delay to get {q} ns at Q.')
        }[key]
        return check_readout(page, key=key, row='[data-proof][aria-current=true]',
                             cells='b,strong', labels=labels, marker='i',
                             captions={'#zh [aria-current]':zh,'#en [aria-current]':en})

    source=(Path(__file__).resolve().parents[1]/'assets/arrival.html').as_uri()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser,headless=True)
        print('Chromium',browser.version)
        for w,h in ((1280,800),(320,568)):
            page=browser.new_page(viewport={'width':w,'height':h})
            page.context.set_offline(True)
            page.goto(source)
            page.set_default_timeout(3000)
            # Hand-computed results for an earlier, later and tied input B.
            for b,t,q in ((2,3,5),(5,5,7),(3,3,5)):
                page.select_option('#arrival',str(b))
                for key in ('q','a','b'):
                    if key!='q':
                        page.click(f'[data-proof="{key}"]')
                    inspect(key)
            print('PASS',w,h,'9 facts')
            if args.pictures:
                args.pictures.mkdir(exist_ok=True,parents=True)
                page.screenshot(path=args.pictures/f'arrival-{w}.png')

        # A and B now share their arrival time. Independently break one cue.
        faults = {
            'count 2': 'document.querySelector("[data-proof=a]").setAttribute("aria-current","true")',
            'row id': 'proof.dataset.proof="a"',
            'text cell1': 'value.textContent="13 ns"',
            'text #en': 'en.textContent="A arrives at 3 ns."',
            'caption id': 'en.dataset.fact="a"',
            'unpainted fields cell1': 'value.style.opacity=0',
            'unpainted fields #en': 'en.style.clipPath="inset(100%)"',
            'unpainted accents #zh': 'zh.style.textDecoration="none"',
            'unpainted accents marker': 'mark.style.opacity=0',
            'marker position': 'mark.style.transform="translateY(-50px)"',
            'viewport cell0': 'proof.style.transform="translateY(-500px)"',
            'digit': """const r=document.createRange()
            r.setStart(value.firstChild,0); r.setEnd(value.firstChild,1)
            cover(r.getBoundingClientRect())""",
            'cover': 'cover(value.getBoundingClientRect())',
        }
        for name,inject in faults.items():
            page.reload()
            page.select_option('#arrival','3')
            page.click('[data-proof=b]')
            page.evaluate("""() => {
                const proof=document.querySelector('[data-proof=b]'), mark=proof.querySelector('i'),
                  value=proof.querySelector('strong'), zh=document.querySelector('#zh [aria-current]'),
                  en=document.querySelector('#en [aria-current]')
                function cover(b) {
                  const mask=document.createElement('div')
                  mask.style.cssText='position:fixed;pointer-events:none;background:white;inset:'+
                    (b.top-2)+'px auto auto '+(b.left-2)+'px;width:'+(b.width+4)+'px;height:'+(b.height+4)+'px'
                  document.body.append(mask)
                }
                """+inject+'}')
            expected='unpainted fields cell1' if name in ('cover','digit') else name
            try:
                inspect('b')
            except AssertionError as err:
                if expected not in str(err):
                    raise
                print('CAUGHT',name,str(err))
            else:
                raise AssertionError('missed '+name)
        print('PASS',len(faults),'controls')
        browser.close()


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Path to a local Chromium executable')
    parser.add_argument('--pictures',type=Path,help='Save example viewport screenshots')
    main(parser.parse_args())
