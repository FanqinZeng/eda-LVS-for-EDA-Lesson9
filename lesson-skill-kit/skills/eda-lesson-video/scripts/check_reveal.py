"""Verify when an answer first appears and whether it stays in a fixed cell.

Compare each marked cell to its waiting and revealed PNGs and, optionally,
named wrong alternatives. All are full-size independent references.
"""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

from check_render import DecodeError, check_clock, decoder, frame_selector, pauses, read_timeline


def plan(t, spec):
    def unique_keys(pairs):
        # A duplicate alternative would silently discard the first image.
        out = dict(pairs)
        if len(out) != len(pairs):
            raise ValueError("Repeated field or alternative name in cell list")
        return out
    rows = json.loads(spec.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Use a nonempty JSON array of answer cells")
    cues = {q["cueId"]: q for q in t["cues"]}
    labels = set()
    for row in rows:
        required = {"name", "cueId", "revealPart", "box", "before", "after"}
        if not isinstance(row, dict) or not required <= row.keys():
            raise ValueError(f"Each check needs {sorted(required)}")
        extra = set(row) - required - {"fromPart", "untilPart", "maxMae", "reject"}
        if extra:
            raise ValueError(f"Unexpected fields: {sorted(extra)}")
        for key in row.keys() - {"box", "maxMae", "reject"}:
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError(f"Invalid {key}")
        label = row["name"]
        reject = row.get("reject", {})
        if not isinstance(reject, dict) or any(
                not key.strip() or key.strip() in ("before", "after") or
                not isinstance(value, str) or not value.strip() for key, value in reject.items()):
            raise ValueError(f"{label}: reject needs distinct names mapped to PNG paths")
        if label in labels:
            raise ValueError(f"Repeated cell name: {label}")
        labels.add(label)
        q = cues.get(row["cueId"])
        if not q or not q.get("recordedParts"):
            raise ValueError(f"{label}: need a cue with recordedParts")
        list(pauses(q))  # Check order, unique IDs and complete coverage.
        rate, fps = t["sampleRate"], t["fps"]
        samples = {p["id"]: q["startSample"] + p["offset"] for p in q["recordedParts"]}

        def boundary(key, default):
            if key not in row:
                return default
            if row[key] not in samples:
                raise ValueError(f"{label}: unknown {key} {row[key]}")
            return (samples[row[key]] * fps + rate - 1) // rate

        start = boundary("fromPart", (q["startSample"] * fps + rate - 1) // rate)
        reveal = boundary("revealPart", None)
        stop = boundary("untilPart", q["stopFrame"])
        if not q["firstFrame"] <= start < reveal < stop <= q["stopFrame"]:
            raise ValueError(f"{label}: need visible frames before and after the reveal")
        rect = row["box"]
        if not (isinstance(rect, list) and len(rect) == 4 and
                all(type(v) is int and v >= 0 for v in rect) and
                rect[0] < rect[2] and rect[1] < rect[3]):
            raise ValueError(f"{label}: box needs left, top, right, bottom in pixels")
        limit = row.get("maxMae", 6)
        if type(limit) not in (int, float) or not 0 <= limit < 127.5:
            raise ValueError(f"{label}: bad maxMae")
        yield dict(name=label, cueId=q["cueId"], revealPart=row["revealPart"],
                   sample=samples[row["revealPart"]], start=start, expected=reveal,
                   stop=stop, box=rect, maxMae=limit, before=row["before"], after=row["after"],
                   reject=reject, worstExpected={}, firstVisible=None, firstOnOrAfter=None,
                   checked=0, exceptions=[])


def reference(path, root, box, decode):
    path = (root/path).resolve()
    if root.resolve() not in path.parents or not path.is_file():
        raise ValueError("Place reference PNGs next to or below the manifest")
    with path.open("rb") as f:
        header = f.read(24)
    if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
        raise ValueError(f"{path.name}: expected a PNG")
    size = struct.unpack(">II", header[16:])
    x, y, r, b = box
    if r > size[0] or b > size[1]:
        raise ValueError(f"{path.name}: box outside the reference")
    raw, _ = decode(path, "-map", "0:v:0", "-frames:v", "1", "-vf",
                    f"format=rgb24,crop={r-x}:{b-y}:{x}:{y}:exact=1", "-f", "rawvideo")
    return size, np.frombuffer(raw, np.uint8).reshape(b-y, r-x, 3).astype(np.int16)


def observe(cell, rgb, refs, n):
    """Consecutive exceptions are grouped. A one-frame flash is still a run."""
    before, after, *others = [float(np.abs(rgb - ref).mean()) for ref in refs]
    slot, loss = ("before", before) if n < cell["expected"] else ("after", after)
    worst = cell.setdefault("worstExpected", {})
    if slot not in worst or loss > worst[slot]["mae"]:
        worst[slot] = dict(frame=n, mae=loss)
    cell["checked"] += 1
    shown = after <= cell["maxMae"]
    if shown and cell["firstVisible"] is None:
        cell["firstVisible"] = n
    # A flash during the question and a retraction after a correct reveal
    # can coexist. Do not use the former as the start of the answer period.
    if shown and n >= cell["expected"] and cell["firstOnOrAfter"] is None:
        cell["firstOnOrAfter"] = n
    wrong = next(((name, mae) for name, mae in zip(cell.get("reject", {}), others)
                  if mae <= cell["maxMae"]), None)
    if wrong:
        why = "wrong-value"
    elif min(before, after) > cell["maxMae"]:
        why = "unrecognized"
    elif n < cell["expected"]:
        if not shown:
            return
        why = "early"
    elif not shown:
        why = "late" if cell["firstOnOrAfter"] is None else "reverted"
    else:
        return
    runs = cell["exceptions"]
    if (runs and runs[-1]["kind"] == why and runs[-1]["last"] == n-1
            and (not wrong or runs[-1]["matched"] == wrong[0])):
        runs[-1]["last"] = n
    else:
        runs.append(dict(kind=why, first=n, last=n, firstMae=[round(before, 3), round(after, 3)]))
        if wrong:
            runs[-1].update(matched=wrong[0], matchedMae=round(wrong[1], 3))


def check(args):
    global np
    import numpy as np
    t = read_timeline(args.timeline, args.media)
    cells = list(plan(t, args.spec))
    decode = decoder(args)
    size = None
    templates = []
    for cell in cells:
        refs = []
        paths = {"before": cell["before"], "after": cell["after"], **cell["reject"]}
        closest = float("inf")
        for key, path in paths.items():
            shape, image = reference(path, args.spec.parent, cell["box"], decode)
            size = size or shape
            if shape != size:
                raise ValueError("All reference PNGs must match the original video dimensions")
            # Disjoint closed MAE balls make the classification unambiguous.
            # Even the wrong alternatives must be distinguishable from one another.
            for tag, other in zip(paths, refs):
                distance = float(np.abs(image-other).mean())
                if key == "after":
                    cell["referenceMae"] = round(distance, 4)
                if distance < closest:
                    closest = distance
                    cell["closestPair"] = [tag, key]
            refs.append(image)
        cell["closestMae"] = round(closest, 4)
        if closest <= 2*cell["maxMae"]:
            raise ValueError(f"{cell['name']}: indistinct references {cell['closestPair']} (MAE {closest:.3f}); "
                             "isolate the changing glyph or calibrate the error limit")
        templates.append(refs)

    requested = sorted({n for c in cells for n in range(c["start"], c["stop"])})
    expr = frame_selector(requested)
    select = f"select={expr}," if expr else ""
    # Only stream the bounding box of the requested cells. Crop after RGB
    # conversion to keep odd pixel coordinates exact with subsampled video.
    left = min(c["box"][0] for c in cells)
    top = min(c["box"][1] for c in cells)
    width = max(c["box"][2] for c in cells)-left
    height = max(c["box"][3] for c in cells)-top
    length = width*height*3

    def consume(stream):
        count = 0
        while raw := stream.read(length):
            if len(raw) != length or (expr and count >= len(requested)):
                raise DecodeError("Unexpected frame size or extra frame")
            n = requested[count] if expr else count
            count += 1
            image = np.frombuffer(raw, np.uint8).reshape(height, width, 3)
            for c, refs in zip(cells, templates):
                if c["start"] <= n < c["stop"]:
                    x, y, r, b = c["box"]
                    observe(c, image[y-top:b-top, x-left:r-left], refs, n)
        return count

    vf = f"showinfo=checksum=0,{select}format=rgb24,crop={width}:{height}:{left}:{top}:exact=1"
    count, log = decode(args.media, "-map", "0:v:0", "-an", "-vf", vf,
                        "-fps_mode", "passthrough", "-f", "rawvideo", info=True, consume=consume)
    result = dict(media=args.media.name, fps=t["fps"], sampleRate=t["sampleRate"],
                  cells=cells, failures=[])
    total = check_clock(log, t, result)
    dimensions = {tuple(map(int, v)) for v in re.findall(r"showinfo[^\n]*?\bs:(\d+)x(\d+)\b", log)}
    if dimensions != {size}:
        raise ValueError(f"Expected {size} reference and video dimensions. Video: {dimensions}")
    if count != (len(requested) if expr else total):
        result["failures"].append("unexpected number of decoded frames")
    for c in cells:
        if c["checked"] != c["stop"]-c["start"]:
            c["status"] = "FAIL"
        elif any(r["kind"] != "unrecognized" for r in c["exceptions"]):
            c["status"] = "FAIL"
        else:
            c["status"] = "REVIEW" if c["exceptions"] else "PASS"
        for peak in c["worstExpected"].values():
            peak["mae"] = round(peak["mae"], 4)
    states = {c["status"] for c in cells}
    result["status"] = ("FAIL" if result["failures"] or "FAIL" in states else
                        "REVIEW" if "REVIEW" in states else "PASS")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timeline", type=Path)
    cli.add_argument("media", type=Path)
    cli.add_argument("spec", type=Path, help="JSON cells with before/after PNGs and optional reject map")
    cli.add_argument("--ffmpeg")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    try:
        report = check(args)
    except (ValueError, OSError, DecodeError, ImportError, TypeError, OverflowError) as e:
        report = dict(status="ERROR", error=str(e))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    else:
        print(report["status"], report.get("error", args.media.name))
        for c in report.get("cells", []):
            print(c["status"], c["name"], "expected", c["expected"],
                  "first visible", c["firstVisible"], "frames checked", c["checked"])
            print("  closest pair", c["closestPair"], "MAE", c["closestMae"],
                  "peak MAE by expected state", c["worstExpected"])
            for run in c["exceptions"]:
                print("  ", run["kind"], run["first"], "through", run["last"], run.get("matched", ""))
        for error in report.get("failures", []):
            print(" -", error)
    return {"PASS": 0, "FAIL": 1, "ERROR": 2, "REVIEW": 3}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
