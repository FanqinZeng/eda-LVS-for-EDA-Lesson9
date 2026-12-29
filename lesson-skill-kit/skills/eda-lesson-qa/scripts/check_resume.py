"""Probe a local, one-utterance-per-step player with synchronous Python Playwright.

Run this file for a shortest-path demo. Import probe and View for another page.
The intercepted utterances are never spoken. Always close the test page afterwards.
"""
import argparse
from pathlib import Path
from typing import NamedTuple


class View(NamedTuple):
    step: str
    value: str
    playing: bool
    caption: str
    status: str = ""  # stable notice, e.g. fallback to captions


# Hold native utterances so old callbacks can be delivered in a known order.
# Observe rather than intercept playback of the initial recorded lesson.
INSTALL = r"""() => {
  const s = window.speechSynthesis;
  if (!s || window.__resumeProbe) throw Error("Use a fresh Web Speech test page");
  const queue = [], active = new Set(), media = [];
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function(...args) {
    media.push(this);
    return play.apply(this, args);
  };
  s.speak = u => { active.add(queue.length); queue.push(u); };
  s.cancel = () => active.clear();
  window.__resumeProbe = {
    snapshot: () => ({
      count: queue.length, active: [...active],
      last: queue.length ? queue[queue.length - 1].text : null,
      starts: media.length, running: media.some(m => !m.paused)
    }),
    fire: (i, type, recorded) => {
      if (recorded) {
        media[i].dispatchEvent(new Event(type));
        return;
      }
      active.delete(i);
      queue[i].dispatchEvent(new Event(type));
    }
  };
}"""


def probe(page, *, read, edit, toggle, undo, finish, changes, resume, final,
          feedback_step="feedback", voice_matches=lambda text, caption: text == caption):
    """Start paused on a noninitial step. edit(0..2) operates the actual controls.

    changes contains three (expected visible input, feedback phrase) pairs.
    resume contains phrases for the third change and then the second after undo.
    final is (last step ID, expected phrase). Read references/resume.md for scope.
    """
    if len(changes) != 3 or len({v for v, _ in changes}) != 3 or len(resume) != 2:
        raise ValueError("Use three distinct observable edits and two resume phrases")
    if not all([final[1], *resume, *(phrase for _, phrase in changes)]):
        raise ValueError("Supply nonempty, independently computed phrases")
    errors, delivered = [], []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.evaluate(INSTALL)

    def audio():
        return page.evaluate("() => window.__resumeProbe.snapshot()")

    def fire(index, event="end", recorded=False):
        delivered.append((index, event))
        page.evaluate("args => window.__resumeProbe.fire(...args)", [index, event, recorded])

    def check(label, ok, actual):
        if not ok or errors:
            raise AssertionError(f"{label}: {actual!r}, JS errors={errors}")

    def speak(label, action, step, value, phrase):
        before = audio()
        action()
        view, now = read(), audio()
        check(label + " screen",
              view.playing and view.step == step and view.value == value and phrase in view.caption,
              view)
        check(label + " speech",
              now["count"] == before["count"] + 1 and now["active"] == [before["count"]]
              and voice_matches(now["last"], view.caption) and not now["running"]
              and now["starts"] == before["starts"], now)
        return before["count"]

    def stale(index, kind, recorded=False):
        before = read(), audio()
        fire(index, kind, recorded)
        after = read(), audio()
        check(f"stale {index} {kind}", before == after, (before, after))

    origin = read()
    check("start paused", not origin.playing and origin.step not in (feedback_step, final[0])
          and origin.value != changes[0][0], origin)
    edit(0)
    first = read()
    check("paused edit", not first.playing and first.step == feedback_step
          and first.value == changes[0][0] and changes[0][1] in first.caption
          and not audio()["count"] and not audio()["starts"], (first, audio()))
    quiet = audio()
    undo()
    check("undo paused edit", read() == origin and audio() == quiet, (read(), audio()))

    toggle()
    playing, track = read(), audio()
    recorded = track["starts"] == 1 and track["running"] and track["count"] == 0
    spoken = (track["starts"] == 0 and track["count"] == 1 and track["active"] == [0]
              and voice_matches(track["last"], playing.caption))
    check("play before editing", playing.playing and playing.step == origin.step
          and playing.value == origin.value and (recorded or spoken), (playing, track))
    ids = []
    for i, (value, feedback) in enumerate(changes):
        ids.append(speak(f"edit {i+1}", lambda: edit(i), feedback_step, value, feedback))
    stale(0, "ended" if recorded else "end", recorded)
    stale(0, "error", recorded)
    stale(ids[1], "error")
    stale(ids[0], "end")
    stale(ids[1], "end")
    speak("resume after edits", lambda: fire(ids[2]), origin.step, changes[2][0], resume[0])
    stale(ids[2], "end")
    ending = speak("last step", finish, final[0], changes[2][0], final[1])

    before = audio()
    undo()
    saved, now = read(), audio()
    check("undo after jump", not saved.playing and saved.step == feedback_step
          and saved.value == changes[1][0] and changes[1][1] in saved.caption
          and not now["active"] and not now["running"] and now["count"] == before["count"]
          and now["starts"] == before["starts"], (saved, now))
    stale(ending, "end")
    replay = speak("replay after undo", toggle, feedback_step, *changes[1])
    stale(ids[1], "end")  # Identical input, same feedback, but an older playback.
    speak("resume after undo", lambda: fire(replay), origin.step, changes[1][0], resume[1])
    return {"step": origin.step, "last": final[0], "after_undo": saved.value,
            "simulated_callbacks": len(delivered), "voice_requests": audio()["count"]}


def demo(executable):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable, headless=True)
        try:
            page = browser.new_page()
            page.goto((Path(__file__).resolve().parents[1]/"assets"/"route.html").as_uri())
            def read():
                return View(page.get_attribute("#stage", "data-step"), page.text_content("#w"),
                            "暂停" in page.inner_text("#play"), page.inner_text("#caption"),
                            page.inner_text("#status"))
            result = probe(
                page, read=read, edit=lambda i: page.click(f'[data-w="{[6,3,8][i]}"]'),
                toggle=lambda: page.click("#play"), undo=lambda: page.click("#undo"),
                finish=lambda: page.click("#last"),
                changes=[("6", "权重改为 6。经过 A 的代价变为 8，直达仍是 7"),
                         ("3", "权重改为 3。经过 A 的代价变为 5，直达仍是 7"),
                         ("8", "权重改为 8。经过 A 的代价变为 10，直达仍是 7")],
                resume=("2 加 8，等于 10。直达的代价是 7。直达，总代价 7",
                        "2 加 3，等于 5。直达的代价是 7。经过 A，总代价 5"),
                final=("summary", "直达，总代价 7"))
            print("PASS", result)
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Local Chromium or Edge executable")
    demo(parser.parse_args().browser)
