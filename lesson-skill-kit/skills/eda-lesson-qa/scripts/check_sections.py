"""Exercise an offline course through its actual links or compact menu."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Failure(Exception):
    pass


def need(condition, message):
    if not condition:
        raise Failure(message)


def materials(page, plan, folder):
    config = plan.get("assets")
    if not config:
        return 0
    hrefs = page.locator(config["selector"]).evaluate_all(
        "nodes=>nodes.filter(n=>n.getClientRects().length).map(n=>n.href)")
    seen = set()
    for href in hrefs:
        u = urlsplit(href)
        need(u.scheme == "file" and not u.netloc, "Expected a local asset: " + href)
        path = Path(unquote(u.path)).resolve()
        need(folder in path.parents and path.is_file(), "Missing or outside package: " + str(path))
        rel = path.relative_to(folder).as_posix()
        seen.add(rel)
        with path.open("rb") as stream:
            head = stream.read(512)
        need(head.strip() and not head.lstrip().lower().startswith((b"<html", b"<!doctype html")),
             "Empty or HTML fallback: " + rel)
        ext = path.suffix.lower()
        if ext == ".json":
            json.loads(path.read_text(encoding="utf-8-sig"))
        if ext == ".pdf":
            need(head.startswith(b"%PDF-"), "Not PDF: " + rel)
        if ext == ".mp4":
            need(head[4:8] == b"ftyp", "Not MP4: " + rel)
        if ext == ".vtt":
            need(head.decode("utf-8-sig", "ignore").startswith("WEBVTT"), "Not WebVTT: " + rel)
        expected = config.get("sha256", {}).get(rel)
        if expected:
            need(hashlib.sha256(path.read_bytes()).hexdigest() == expected, "Wrong digest: " + rel)
    required = set(config.get("required", [])) | set(config.get("sha256", {}))
    need(seen and required <= seen, "Missing download entries: " + str(sorted(required - seen)))
    return len(seen)


def state(page, plan, seeded=False):
    values = []
    for item in plan.get("watch", []):
        selector = item["selector"]
        node = page.locator(selector)
        need(node.count() == 1, "Expected one state witness: " + selector)
        attr = item.get("attr", "value")
        value = node.input_value() if attr == "value" else (
            node.inner_text() if attr == "text" else node.get_attribute(attr))
        need(value is not None, "Missing attribute " + attr + " on " + selector)
        if seeded and "expected" in item:
            need(value == item["expected"], "Initial operation had no effect: " + selector)
        values.append(value)
    return values


def one(browser, target, folder, plan, width):
    page = browser.new_page(viewport={"width": width, "height": 850}, service_workers="block")
    page.context.set_offline(True)
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.add_init_script("""window.__sectionsPlayback=0;
        const original=HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play=function(...args){
            window.__sectionsPlayback++;return original.apply(this,args)
        };
        if(window.speechSynthesis){
            const speak=speechSynthesis.speak.bind(speechSynthesis);
            speechSynthesis.speak=(...args)=>{window.__sectionsPlayback++;return speak(...args)};
        }
        document.addEventListener('playing',()=>window.__sectionsPlayback++,true);
    """)
    page.goto(target)
    page.add_style_tag(content="html{scroll-behavior:auto!important}")
    def settle():
        page.wait_for_timeout(plan.get("settle_ms", 100))
        need(not errors, "Document error: " + str(errors[:1]))
        need(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), "Horizontal overflow")
        need(page.evaluate("window.__sectionsPlayback===0"), "Unexpected media or speech start")
    settle()
    for action in plan.get("seed", []):
        loc = page.locator(action["selector"])
        if "choose" in action:
            loc.select_option(value=action["choose"])
        elif "fill" in action:
            loc.fill(action["fill"])
        else:
            loc.click()
    settle()
    before = state(page, plan, seeded=True)
    def unchanged(label):
        settle()
        for item, old, new in zip(plan.get("watch", []), before, state(page, plan)):
            need(old == new, "Lost state after " + label + ": " + item["selector"])
    def visit(item):
        key = item["id"]
        section = page.locator("#" + key)
        need(section.count() == 1, "Missing or duplicate section: " + key)
        menu = plan.get("menu")
        if menu and page.locator(menu).is_visible():
            control = page.locator(menu)
            need(control.locator('option[value="' + key + '"]').count() == 1, "Menu target: " + key)
            control.select_option(value=key)
        else:
            link = page.locator(plan["nav"] + ' a[href="#' + key + '"]')
            need(link.count() == 1 and link.is_visible(), "Missing visible navigation link: " + key)
            link.click()
        unchanged(key)
        need(unquote(urlsplit(page.url).fragment) == key, "Wrong destination: " + key)
        sticky = plan.get("sticky")
        top = 0
        if sticky and page.locator(sticky).is_visible():
            top = page.locator(sticky).evaluate("n=>Math.max(0,n.getBoundingClientRect().bottom)")
        box = section.evaluate("n=>{const r=n.getBoundingClientRect();return [r.top,r.width,r.left]}")
        need(top - 2 <= box[0] < 840 and box[2] >= -1 and box[2]+box[1] <= width+1,
             "Hidden or clipped section: " + key + " " + str(box))
        probe = section.locator(item["probe"]).first
        need(probe.is_visible(), "Missing visible content: " + key)
        if item.get("interactive"):
            probe.click(trial=True)
    try:
        for item in plan["sections"]:
            visit(item)
        count = materials(page, plan, folder)
        if plan.get("switch"):
            selector = plan["switch"]
            marker = page.locator("html").get_attribute("lang")
            page.locator(selector).click()
            unchanged("language")
            need(page.locator("html").get_attribute("lang") != marker, "Language did not change")
            for item in reversed(plan["sections"]):
                visit(item)
            count += materials(page, plan, folder)
        print("PASS", width, "sections", len(plan["sections"]), "witnesses", len(before),
              "asset checks", count, flush=True)
    finally:
        page.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("page", type=Path, help="Local HTML within a trusted, extracted course")
    ap.add_argument("plan", type=Path, help="JSON section manifest, see references/sections.md")
    ap.add_argument("--browser", help="Optional local Chromium executable")
    ap.add_argument("--widths", default="320,1180", help="Comma-separated CSS widths")
    ap.add_argument("--query", default="", help="Optional URL query, e.g. lang=en")
    args = ap.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        ids = [s["id"] for s in plan["sections"]]
        need(ids and len(ids) == len(set(ids)), "Plan requires distinct section IDs")
        need(args.page.is_file(), "Missing local page")
        target = args.page.resolve().as_uri()
        if args.query:
            target += "?" + args.query.lstrip("?")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, executable_path=args.browser)
            for width in args.widths.split(","):
                one(browser, target, args.page.resolve().parent, plan, int(width))
            browser.close()
    except Exception as error:
        print("FAIL", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
