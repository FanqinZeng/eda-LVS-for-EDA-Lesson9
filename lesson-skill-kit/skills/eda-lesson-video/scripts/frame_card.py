"""Write one portable HTML exercise from the exact comparison pixels."""
from base64 import b64encode
import json
from pathlib import Path
import struct
import zlib


def png(rgb):
    """Lossless 8-bit RGB. Do not introduce a second JPEG round trip."""
    def chunk(tag, data):
        return struct.pack(">I", len(data))+tag+data+struct.pack(">I", zlib.crc32(tag+data))
    h, w, _ = rgb.shape
    head = struct.pack(">2I5B", w, h, 8, 2, 0, 0, 0)
    rows = b"".join(b"\0"+row.tobytes() for row in rgb.astype("uint8", copy=False))
    bits = b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", head)+chunk(b"IDAT", zlib.compress(rows))+chunk(b"IEND", b"")
    return "data:image/png;base64,"+b64encode(bits).decode("ascii")


def save_card(path, name, fps, actual, details):
    source = Path(__file__).resolve().parents[1]/"assets"/"frame-check.html"
    template = source.read_text(encoding="utf-8")
    left = template.index('<script type="application/json" id="data">') + len('<script type="application/json" id="data">')
    right = template.index("</script>", left)
    refs, images, rows = {}, [], []
    for cue, probe, ref in details:
        key = probe["reference"]
        if key not in refs:
            refs[key] = len(images)
            images.append(png(ref))
        rows.append(dict(probe, cue=cue, image=refs[key]))
    obj = dict(media=name, fps=fps, actual=png(actual), images=images, rows=rows)
    # Names and IDs may contain HTML markup. Keep them in inert JSON and
    # use textContent for display, never as script, CSS or image source.
    data = json.dumps(obj, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    with path.open("x", encoding="utf-8") as out:
        out.write(template[:left]+data+template[right:])
