"""Make a four-step grid-route clip and controlled faults for local media tests.

Audio consists only of synthetic, band-limited noise bursts. Use an empty
destination path. Requires NumPy and FFmpeg with libx264 and AAC support.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave

RATE, FPS, WIDTH, HEIGHT = 32000, 20, 480, 270
FAST = 60
ACTIVE = RATE * 88 // 100
IDS = ("start", "east", "north", "finish")
LABELS = ("Choose the start", "Move east", "Turn north", "Reach the target")
ORDER = (0, 1, 2, 3)
SWAP = (0, 2, 1, 3)
REPEAT = (0, 1, 1, 3)


def grid(step):
    """Four stills show the same path growing around two blocked regions."""
    frame = np.full((HEIGHT, WIDTH, 3), (13, 36, 51), np.uint8)
    Y, X = np.ogrid[:HEIGHT, :WIDTH]
    mint, gold = (99, 222, 186), (255, 202, 92)
    x, y = np.arange(10) * 42 + 51, np.arange(5) * 42 + 57
    path = [(x[0], y[-1]), (x[4], y[-1]), (x[4], y[0]), (x[-1], y[0])]
    for i in range(len(IDS)):
        frame[12:19, 15 + i*114:123 + i*114] = mint if i <= step else (44, 77, 93)
    frame[y, x[0]:x[-1]+1] = (39, 73, 90)
    frame[y[0]:y[-1]+1, x] = (39, 73, 90)
    for px in x:
        for py in y:
            frame[py-2:py+3, px-2:px+3] = (78, 113, 133)
    for a, b, bottom in [(1, 3, 3), (5, 8, 4)]:
        frame[y[1]-14:y[bottom]+15, x[a]-14:x[b]+15] = (49, 77, 94)
    for (a,b), (c,d) in zip(path, path[1:step+1]):
        frame[min(b,d)-8:max(b,d)+9, a-8:c+9] = mint
    for i,(a,b) in enumerate(path):
        square = (X-a)**2 + (Y-b)**2
        if i == step or i == len(path)-1:
            frame[square <= 25**2] = (59, 81, 82) if i == step else mint
            frame[square <= 17**2] = gold if i == step else (13, 36, 51)
        elif i < step:
            frame[square <= 12**2] = mint
    return frame.tobytes()


def bursts():
    """Unique aperiodic signals with a 120 ms silent tail in each second."""
    rng = np.random.default_rng(17)
    samples = np.zeros((len(IDS), RATE), dtype="<i2")
    t = np.arange(ACTIVE) / RATE
    for i, row in enumerate(samples):
        noise = np.convolve(rng.standard_normal(ACTIVE), np.hanning(31), "same")
        envelope = sum(np.exp(-((t-c) / 0.075)**2) for c in np.linspace(.15, .72, i+2))
        wavelet = noise * envelope
        row[:ACTIVE] = np.rint(15000 * wavelet / np.max(np.abs(wavelet)))
    return samples


def pcm(path, samples):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(samples.tobytes())


def generate(dest, ffmpeg):
    def encode(data, *args, rate=1):
        cmd = [ffmpeg, "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "rgb24",
               "-video_size", f"{WIDTH}x{HEIGHT}", "-framerate", str(rate), "-i", "pipe:0"]
        subprocess.run([*cmd, *args], input=data, check=True)

    dest.mkdir(parents=True, exist_ok=False)
    frames = [grid(i) for i in ORDER]
    sound = bursts()
    pcm(dest / "narration.wav", sound)
    cues = [dict(sceneId="route", cueId=name, eventIds=[name], caption=LABELS[i],
                 startSample=i*RATE, speechSamples=ACTIVE, stopSample=(i+1)*RATE,
                 firstFrame=i*FPS, stopFrame=(i+1)*FPS) for i,name in enumerate(IDS)]
    timeline = dict(sampleRate=RATE, fps=FPS, samples=len(cues)*RATE,
                    durationSeconds=len(cues), frameCount=len(cues)*FPS, chapters=[], cues=cues)
    (dest / "timeline.json").write_text(json.dumps(timeline, indent=2)+"\n", encoding="utf-8")
    refs, repeated = dest / "frames", dest / "repeat_frames"
    refs.mkdir()
    repeated.mkdir()
    for name, rgb in zip(IDS, frames):
        encode(rgb, "-frames:v", "1", str(refs / (name+".png")))
    for name, i in zip(IDS, REPEAT):
        shutil.copyfile(refs / (IDS[i]+".png"), repeated / (name+".png"))
    probes = [dict(cueId="north", frame=2*FPS, reference="frames/north.png",
                   region=[.41, .13, .50, .29], maxMae=10)]
    (dest / "probes.json").write_text(json.dumps(probes, indent=2)+"\n", encoding="utf-8")

    with tempfile.TemporaryDirectory(dir=dest) as work:
        src = Path(work) / "input.wav"

        def clip(name, order=ORDER, audio=sound, video_seconds=4, rate=1, fps=FPS):
            pcm(src, audio)
            encode(b"".join(frames[i] for i in order), "-i", str(src),
                   "-vf", f"fps={fps},trim=duration={video_seconds}", "-c:v", "libx264",
                   "-pix_fmt", "yuv420p", "-g", str(fps), "-crf", "18", "-threads", "2",
                   "-c:a", "aac", "-b:a", "96k", str(dest / (name+".mp4")), rate=rate)

        clip("good")
        clip("silent", audio=np.zeros_like(sound))
        clip("delay120", audio=np.roll(sound, RATE-ACTIVE, axis=1))
        clip("swap_audio", audio=sound[list(SWAP)])
        clip("swap_frames", SWAP)
        clip("stale", (0,1,2,1))
        clip("repeat", REPEAT)  # Use repeat_frames/ as the correct reference.
        tail = sound.ravel()[:-RATE//5]
        clip("short", audio=tail, video_seconds=3.8)
        clip("short_video", video_seconds=3.8)
        clip("short_audio", audio=tail)
        # The first four frames after the turn still point east.
        clip("late_turn", [0]*FPS+[1]*(FPS+4)+[2]*(FPS-4)+[3]*FPS, rate=FPS)
        # Only the selected node is wrong, too small to trip a whole-frame threshold.
        wrong = np.frombuffer(frames[2], np.uint8).copy().reshape(HEIGHT, WIDTH, 3)
        wrong[39:76, 201:238] = (13, 36, 51)
        frames.append(wrong.tobytes())
        clip("lost_node", (0, 1, 4, 3))
        gap = sound.copy()
        gap[0, RATE*135//1000:RATE*165//1000] = 0
        clip("dip", audio=gap)
        # Same lesson, same audio. Only the first frame of the turn changes.
        turn = 2*FAST
        clip("precise", fps=FAST)
        order = [n//FAST for n in range(4*FAST)]
        order[turn] = 1
        clip("one_late", order, rate=FAST, fps=FAST)
    fast = dict(timeline, fps=FAST, frameCount=4*FAST,
                cues=[dict(q, firstFrame=i*FAST, stopFrame=(i+1)*FAST) for i,q in enumerate(cues)])
    (dest/"fast.json").write_text(json.dumps(fast, indent=2)+"\n", encoding="utf-8")
    # More than 100 disjoint frames. Two regions of the turn have different
    # answers: the start remains correct but the new destination can be late.
    many = [dict(cueId=IDS[n//FAST], frame=n, reference=f"frames/{IDS[n//FAST]}.png")
            for n in range(0, 4*FAST, 2)]
    many[turn//2]["region"] = [.05, .73, .17, .93]
    many.extend(dict(probes[0], frame=n) for n in (turn+1, turn))
    (dest/"many.json").write_text(json.dumps(many, indent=2)+"\n", encoding="utf-8")
    print(f"{dest}: {len(cues)} steps, {FPS} and {FAST} fps, {RATE} Hz, 15 MP4 files", flush=True)


def check(dest, ffmpeg):
    script = Path(__file__).with_name("check_render.py")

    def expect(clip, status, cues=(), reason=None, probes=False):
        refs = "repeat_frames" if clip == "repeat" else "frames"
        fast = clip in ("precise", "one_late")
        clock = "fast.json" if fast else "timeline.json"
        cmd = [sys.executable, "-B", str(script), str(dest/clock), str(dest/(clip+".mp4")),
               "--images", str(dest/refs), "--ffmpeg", ffmpeg, "--json"]
        if probes:
            cmd.extend(["--probes", str(dest/("many.json" if fast else "probes.json"))])
            if clip == "one_late":
                cmd.extend(["--inspect", str(2*FAST), str(dest/"turn.html")])
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if not proc.stdout:
            raise RuntimeError(proc.stderr)
        report = json.loads(proc.stdout)
        code = {"PASS": 0, "FAIL": 1, "REVIEW": 3}[status]
        if proc.returncode != code or report["status"] != status:
            raise RuntimeError(f"{clip}: expected {status}, got {report}")
        issues = {c["cueId"]: c["failures"]+c["review"] for c in report["cues"]}
        if cues:
            flagged = {key for key, values in issues.items() if reason in values}
            if flagged != set(cues):
                raise RuntimeError(f"{clip}: expected {reason} at {cues}, got {issues}")
        elif reason and not any(v.startswith(reason) for v in report["failures"]):
            raise RuntimeError(f"{clip}: missing {reason} in {report}")
        print(clip, "+probe" if probes else "midpoint", "->", status, reason or "", *cues)
        return report

    expect("good", "PASS", probes=True)
    expect("silent", "FAIL", IDS, "audio-quiet")
    expect("delay120", "FAIL", IDS, "audio-mismatch")
    expect("swap_audio", "FAIL", IDS[1:3], "audio-mismatch")
    expect("swap_frames", "FAIL", IDS[1:3], "wrong-frame")
    expect("stale", "FAIL", ["finish"], "wrong-frame")
    expect("repeat", "REVIEW", IDS[1:3], "ambiguous-frame")
    expect("short", "FAIL", reason="frame-count")
    expect("short_video", "FAIL", reason="frame-count")
    expect("short_audio", "FAIL", reason="audio-length")
    expect("dip", "REVIEW", ["start"], "audio-dip")
    for name in ("late_turn", "lost_node"):
        expect(name, "PASS")  # Controlled blind spot without the local, off-midpoint check.
        expect(name, "FAIL", ["north"], "probe-mismatch@40", probes=True)
    expect("one_late", "PASS")
    for name, expected in (("precise", []), ("one_late", [121])):
        report = expect(name, "FAIL" if expected else "PASS", probes=True)
        rows = [p for cue in report["cues"] for p in cue["probes"]]
        failed = [p["index"] for p in rows if p["status"] == "FAIL"]
        if (report["requestedFrames"] != 121 or report["probeCount"] != 122
                or sorted(p["index"] for p in rows) != list(range(122))
                or failed != expected or report["failures"]):
            raise RuntimeError(f"{name}: missing checks or misplaced one-frame error: {failed}")
        print("  frame 120, start and destination:", [p["status"] for p in rows if p["frame"]==120])
    if not (dest/"turn.html").is_file():
        raise RuntimeError("Missing local comparison page")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory")
    parser.add_argument("--ffmpeg", help="FFmpeg executable, otherwise use PATH or imageio-ffmpeg")
    parser.add_argument("--check", action="store_true", help="exercise the neighboring check_render.py")
    args = parser.parse_args()
    import numpy as np
    exe = args.ffmpeg or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    generate(args.output, exe)
    if args.check:
        check(args.output, exe)
