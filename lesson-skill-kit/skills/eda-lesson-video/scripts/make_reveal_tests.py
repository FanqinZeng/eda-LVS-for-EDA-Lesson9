"""Create local timing fixtures for a path-delay prediction. The sound is test noise, not a voice."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import wave

RATE, FPS = 24000, 24
WIDTH, HEIGHT = 768, 432
# Total length, caption and *individual WAVs* are identical. Move half a
# second from after the answer to before it. Both onsets miss a tick by one sample.
LINES = [
    ("ask", 30001, "One path gets shorter. Does the maximum fall? "),
    ("score", 28800, "The maximum is still 9 ns. "),
    ("reason", 38000, "The second path still takes 6 plus 3 ns."),
]
BOX = [613, 276, 657, 329]
FILES = {"original": 43, "revised": 55, "stale": 43, "early": 54,
         "late": 56, "flash": 55, "reverted": 55, "unknown": 55, "both": 55}


def artwork(answer, caption):
    im = Image.new("RGB", (WIDTH, HEIGHT), "#0e2130")
    pen = ImageDraw.Draw(im)
    mint, gold, light, dim = "#74e5c7", "#ffce76", "#f3f8fc", "#b3cbd9"

    def label(x, y, message, size=21, color=light, align="lm"):
        pen.text((x, y), message, fill=color, font=ImageFont.load_default(size=size), anchor=align)

    label(32, 36, "PATH DELAY", 18, mint)
    label(734, 36, "Maximum of two arrivals", 18, dim, "rm")
    pen.line((32, 60, 736, 60), fill="#335267", width=2)
    label(56, 93, "Delays in ns", 16, dim)
    label(268, 93, "Path A", 16, dim, "mm")
    label(453, 93, "Path B", 16, dim, "mm")
    label(652, 93, "Maximum", 16, dim, "mm")
    for y, name, n, value in [(168, "Before", 4, "9"), (302, "After", 2, answer)]:
        pen.rounded_rectangle((32, y-49, 736, y+49), radius=14, fill="#1d394b")
        label(56, y, name, 22, light)
        for x, a, b, color in [(198, 5, n, gold), (383, 6, 3, mint)]:
            label(x+70, y-10, f"{a} + {b}", 24, color, "mm")
            pen.rounded_rectangle((x, y+18, x+15*a-3, y+28), 3, color)
            pen.rounded_rectangle((x+15*a, y+18, x+15*(a+b)-3, y+28), 3, color)
        pen.line((560, y-29, 560, y+29), fill="#355368", width=2)
        label(635, y, value, 44, light, "mm")
        label(662, y+4, "ns", 20, dim)
    pen.rectangle((0, 375, 768, HEIGHT), fill="#071725")
    label(384, 403, caption.strip(), 20, light, "mm")
    return im


def example(folder, original):
    from timeline import compose
    parts = []
    for (key, _, text), pause in zip(LINES, (500, 800, 0) if original else (1000, 300, 0)):
        parts.append(dict(id=key, caption=text, wav=key+".wav", pauseMs=pause))
    form = folder/("first.json" if original else "retake.json")
    form.write_text(json.dumps(dict(cues=[dict(sceneId="fork", cueId="paths", parts=parts,
                                               pauseMs=250)]), indent=2)+"\n", encoding="utf-8")
    out = folder/("first" if original else "retake")
    compose(form, out, FPS)
    return json.loads((out/"timeline.json").read_text(encoding="utf-8"))


def generate(folder, exe):
    folder.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(203)
    for key, length, _ in LINES:
        with wave.open(str(folder/(key+".wav")), "wb") as output:
            output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            noise = rng.normal(size=length)*np.hanning(length)*2100
            output.writeframes(noise.astype("<i2").tobytes())
    first, retake = example(folder, True), example(folder, False)
    if (first["samples"] != retake["samples"] or first["samples"] != 134001
            or first["cues"][0]["caption"] != retake["cues"][0]["caption"]):
        raise AssertionError("Example must move only the internal pauses")
    paintings = {(s, i): artwork(s, line[2]) for s in "?97" for i, line in enumerate(LINES)}
    paintings["?", 0].save(folder/"ask.png")
    paintings["9", 1].save(folder/"answer.png")
    paintings["7", 1].save(folder/"shorter.png")
    frames = {k: im.tobytes() for k, im in paintings.items()}
    spec = [dict(name="after-max", cueId="paths", revealPart="score", box=BOX,
                 before="ask.png", after="answer.png")]
    (folder/"cells.json").write_text(json.dumps(spec, indent=2)+"\n", encoding="utf-8")
    # Shorter path A is a plausible wrong answer. Keep it out of the
    # two-template test as a blind control, then check it by name.
    known = dict(spec[0], reject={"path-A-only": "shorter.png"})
    for name, trial in (("known", known), ("wide", dict(known, box=[569, 251, 730, 353]))):
        (folder/(name+".json")).write_text(json.dumps([trial], indent=2)+"\n", encoding="utf-8")
    for name, at in FILES.items():
        original = name == "original"
        audio = folder/("first" if original else "retake")/"narration.wav"
        cmd = [exe, "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "pipe:0", "-i", str(audio),
               "-pix_fmt", "yuv420p", "-threads", "2", "-preset", "veryfast", "-crf", "15",
               "-c:v", "libx264", "-c:a", "aac", "-b:a", "96k", str(folder/(name+".mp4"))]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for n in range(retake["frameCount"]):
                # Keep caption, prior row and audio correct in every fault.
                line = 2 if n >= 91 else int(n >= (43 if original else 55))
                cell = "9" if n >= at else "?"
                if name in ("flash", "both") and n == 37:
                    cell = "9"
                if name in ("reverted", "both") and n == 70:
                    cell = "?"
                if name == "unknown" and n == 60:
                    cell = "7"
                proc.stdin.write(frames[cell, line])
        if proc.returncode:
            raise RuntimeError(f"FFmpeg failed to encode {name}")


def verify(folder, exe):
    script = Path(__file__).with_name("check_reveal.py")
    want = {"original": [], "revised": [], "early": [("early", 54, 54)],
            "stale": [("early", 43, 54)], "late": [("late", 55, 55)],
            "flash": [("early", 37, 37)], "reverted": [("reverted", 70, 70)],
            "unknown": [("unrecognized", 60, 60)],
            "both": [("early", 37, 37), ("reverted", 70, 70)]}
    for name, targets in want.items():
        root = folder/("first" if name == "original" else "retake")
        run = subprocess.run([sys.executable, "-B", str(script), root/"timeline.json",
                              folder/(name+".mp4"), folder/"cells.json", "--json",
                              "--ffmpeg", exe], capture_output=True, text=True)
        report = json.loads(run.stdout)
        expected = "REVIEW" if name == "unknown" else "FAIL" if targets else "PASS"
        if report["status"] != expected or run.returncode != {"PASS": 0, "FAIL": 1, "REVIEW": 3}[expected]:
            raise AssertionError((name, report))
        c = report["cells"][0]
        observed = [(r["kind"], r["first"], r["last"]) for r in c["exceptions"]]
        if (c["checked"] != 134 or c["expected"] != (43 if name == "original" else 55)
                or c["firstVisible"] != (37 if name in ("flash", "both") else FILES[name])
                or c["firstOnOrAfter"] != max(c["expected"], FILES[name]) or observed != targets):
            raise AssertionError((name, c))
        print(name, expected, observed, "OK")
    for name, spec, code in (("revised", "known", 0), ("unknown", "known", 1),
                              ("unknown", "wide", 2)):
        run = subprocess.run([sys.executable, "-B", str(script), folder/"retake/timeline.json",
                              folder/(name+".mp4"), folder/(spec+".json"), "--json",
                              "--ffmpeg", exe], capture_output=True, text=True)
        report = json.loads(run.stdout)
        if run.returncode != code or report["status"] != ("PASS", "FAIL", "ERROR")[code]:
            raise AssertionError((name, spec, report))
        if code == 2:
            if "indistinct references" not in report.get("error", ""):
                raise AssertionError(report)
            print(spec, report["error"], "OK")
            continue
        c = report["cells"][0]
        if code == 1:
            run, = c["exceptions"]
            if ((run["kind"], run.get("matched"), run["first"], run["last"]) !=
                    ("wrong-value", "path-A-only", 60, 60)):
                raise AssertionError(c)
        elif not all(p["mae"] <= c["maxMae"] for p in c["worstExpected"].values()):
            raise AssertionError(c)
        print(spec, name, report["status"], c["closestPair"], c["worstExpected"], "OK")
    print("PASS: same text and 134001 samples; first answer 43 -> 55; other row unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Create this new directory")
    parser.add_argument("--ffmpeg")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    exe = args.ffmpeg or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    generate(args.output, exe)
    if args.check:
        verify(args.output, exe)
