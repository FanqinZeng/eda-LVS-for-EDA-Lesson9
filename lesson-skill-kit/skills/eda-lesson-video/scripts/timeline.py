"""Compose mono PCM16 speech cues into an audio master, captions and a frame map."""
import argparse
import html
import json
import wave
from pathlib import Path


def tick(samples, rate, scale):
    """Round cumulative boundaries to the nearest tick, ties up."""
    return (2 * samples * scale + rate) // (2 * rate)


def timestamp(ms):
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, rem = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{rem:03d}"


def line(obj, key):
    s = obj.get(key)
    if not isinstance(s, str) or not s.strip():
        raise ValueError(f"Missing {key}")
    return " ".join(s.split())


def _pause(row, token):
    ms = row.get("pauseMs", 0)
    if type(ms) is not int or ms < 0:
        raise ValueError(f"Invalid pauseMs for {token}")
    return ms


def _record(source, cue, token, rate):
    """Use the WAVs we actually append to timestamp each line, including a thinking pause."""
    split = "parts" in cue
    lines = cue.get("parts", [cue])
    if not isinstance(lines, list) or not lines or (split and "wav" in cue):
        raise ValueError(f"{token}: use one wav or a non-empty parts array")
    seen, chunks, parts = set(), [], []
    cursor = 0
    for i, row in enumerate(lines):
        if not isinstance(row, dict):
            raise ValueError(f"{token}: expected a recording object")
        key = line(row, "id") if split else "whole"
        if key in seen:
            raise ValueError(f"{token}: duplicate part {key}")
        seen.add(key)
        text = line(row, "caption")
        if split:
            text = row["caption"]  # Preserve spaces between phrases.
            if "\r" in text or "\n" in text:
                raise ValueError(f"{token}/{key}: use a single caption line")
        path = (source.parent / line(row, "wav")).resolve()
        if source.parent.resolve() not in path.parents:
            raise ValueError("Place WAV files inside the cue manifest folder")
        with wave.open(str(path), "rb") as wav:
            rate = rate or wav.getframerate()
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(),
                    wav.getcomptype()) != (1, 2, rate, "NONE"):
                raise ValueError(f"{token}/{key} needs mono PCM16 at {rate} Hz")
            n = wav.getnframes()
            pcm = wav.readframes(n)
            if n < 1 or len(pcm) != n * 2 or not any(pcm):
                raise ValueError(f"{token}/{key} has empty, truncated or silent audio")
        parts.append(dict(id=key, caption=text, offset=cursor, speechSamples=n))
        pause = _pause(row, token) if split else 0
        if i == len(lines)-1 and pause:
            raise ValueError(f"{token}: use cue pauseMs for the final pause")
        gap = tick(pause, 1000, rate)
        chunks.extend((pcm, bytes(2*gap)))
        cursor += n+gap
    caption = "".join(p["caption"] for p in parts)
    if split and "caption" in cue and cue["caption"] != caption:
        raise ValueError(f"{token}: stale cue caption")
    return rate, chunks, cursor, caption, parts


def compose(source, dest, fps):
    if type(fps) is not int or not 1 <= fps <= 240:
        raise ValueError("Expected an integer frame rate from 1 to 240")
    data = json.loads(source.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or not isinstance(data.get("cues"), list)
            or not data["cues"] or not all(isinstance(c, dict) for c in data["cues"])):
        raise ValueError("Expected a non-empty cues array")
    rate = None
    offset = 0
    seen = set()
    frames, chapters, audio = [], [], []
    vtt = ["WEBVTT", ""]
    # Keep legacy whole-cue rounding. When lines are split use the same
    # ceiling for every subtitle boundary, including adjacent whole cues.
    split = any("parts" in cue for cue in data["cues"])
    count = 0
    for index, cue in enumerate(data["cues"]):
        token = line(cue, "cueId")
        if token in seen:
            raise ValueError(f"Duplicate cueId {token}")
        seen.add(token)
        scene = line(cue, "sceneId")
        rate, chunks, n, text, parts = _record(source, cue, token, rate)
        pause = _pause(cue, token)
        end = offset + n + tick(pause, 1000, rate)
        first, stop = tick(offset, rate, fps), tick(end, rate, fps)
        if stop <= first:
            raise ValueError(f"{token} is shorter than a frame")
        begin_ms = tick(offset, rate, 1000)
        if "chapter" in cue:
            chapters.append(dict(title=line(cue, "chapter"), sceneId=scene,
                                 startMs=begin_ms, firstFrame=first))
        frames.append(dict(cueId=token, sceneId=scene, eventIds=cue.get("eventIds", []),
                           startSample=offset, speechSamples=n, stopSample=end,
                           firstFrame=first, stopFrame=stop, caption=text))
        if "parts" in cue:
            frames[-1]["recordedParts"] = parts
        for j, part in enumerate(parts):
            a = offset+part["offset"]
            b = offset+(parts[j+1]["offset"] if j+1 < len(parts) else n)
            if split:
                visible = (a*fps+rate-1)//rate
                if visible*rate >= b*fps or (index == len(data["cues"])-1 and visible >= stop):
                    raise ValueError(f"{token}/{part['id']}: no display frame at {fps} fps")
                ams, bms = ((s*1000+rate-1)//rate for s in (a, b))
                if ams >= bms:
                    raise ValueError(f"{token}/{part['id']}: no visible millisecond in WebVTT")
            else:
                ams, bms = begin_ms, tick(b, rate, 1000)
            count += 1
            vtt.extend([str(count), timestamp(ams)+" --> "+timestamp(bms),
                        html.escape(part["caption"].strip(), quote=False), ""])
        audio.extend(chunks)
        audio.append(bytes(2 * (end - offset - n)))
        offset = end
    result = dict(sampleRate=rate, fps=fps, samples=offset, durationSeconds=offset/rate,
                  frameCount=frames[-1]["stopFrame"], chapters=chapters, cues=frames)
    dest.mkdir(parents=True, exist_ok=False)
    with wave.open(str(dest/"narration.wav"), "wb") as out:
        out.setparams((1, 2, rate, offset, "NONE", "not compressed"))
        for chunk in audio:
            out.writeframesraw(chunk)
    (dest/"captions.vtt").write_text("\n".join(vtt)+"\n", encoding="utf-8")
    (dest/"timeline.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"{len(frames)} cues, {result['durationSeconds']:.3f} s, {result['frameCount']} frames")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path, help="New directory for output")
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    try:
        compose(args.manifest, args.output, args.fps)
    except (ValueError, OSError, wave.Error, EOFError) as exc:
        parser.error(str(exc))
