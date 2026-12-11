"""The Holding Pen amps' patch board (`connect`): four leads with tape labels and four sockets
that carry only a symbol. Drawn flat in the indie dusk palette (STYLE.md), 1024 x 768 WebP.

    python3 art/pictures/amp-pins.py <bebas-neue .woff> frontend/public/pictures/holding-pen
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 768
INK = (29, 26, 36)
PANEL = (52, 48, 60)
PANEL_LIT = (74, 68, 84)
SHADOW = (20, 18, 26)
METAL = (176, 170, 160)
METAL_DARK = (110, 106, 100)
TAPE = (232, 220, 186)
TAPE_DARK = (196, 184, 150)
MARKER = (40, 34, 40)
CABLE = {"bass": (58, 92, 140), "treble": (176, 72, 62), "mic": (210, 160, 60), "mains": (70, 120, 90)}

font_path, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
font = ImageFont.truetype(font_path, 150)


def lead(name: str) -> Image.Image:
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    c = CABLE[name]
    dark = tuple(int(v * 0.7) for v in c)
    # The cable comes in from the top, a hard shadow to its lower right.
    d.rectangle([W // 2 - 30 + 14, 0, W // 2 + 30 + 14, 420 + 14], fill=SHADOW)
    d.rectangle([W // 2 - 30, 0, W // 2 + 30, 420], fill=c)
    d.rectangle([W // 2 + 10, 0, W // 2 + 30, 420], fill=dark)
    # The jack's barrel and tip.
    d.rectangle([W // 2 - 60, 420, W // 2 + 60, 560], fill=METAL)
    d.rectangle([W // 2 + 20, 420, W // 2 + 60, 560], fill=METAL_DARK)
    d.rectangle([W // 2 - 18, 560, W // 2 + 18, 700], fill=METAL)
    d.rectangle([W // 2 + 4, 560, W // 2 + 18, 700], fill=METAL_DARK)
    d.ellipse([W // 2 - 24, 680, W // 2 + 24, 728], fill=METAL)
    # A strip of tape round the cable with the name in marker, taped on crooked.
    tape = Image.new("RGBA", (520, 190), TAPE + (255,))
    td = ImageDraw.Draw(tape)
    td.rectangle([0, 150, 520, 190], fill=TAPE_DARK + (255,))
    td.text((260, 88), name.upper(), font=font, fill=MARKER, anchor="mm")
    tape = tape.rotate(-6 if name in ("bass", "mic") else 5, expand=True, resample=Image.BICUBIC)
    im.paste(tape, (W // 2 - tape.width // 2, 150), tape)
    return im


def socket(shape: str) -> Image.Image:
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    d.rectangle([120 + 18, 90 + 18, W - 120 + 18, H - 90 + 18], fill=SHADOW)
    d.rectangle([120, 90, W - 120, H - 90], fill=PANEL)
    d.rectangle([120, 90, W - 120, 130], fill=PANEL_LIT)
    for x, y in ((160, 150), (W - 160, 150), (160, H - 130), (W - 160, H - 130)):
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=METAL_DARK)
    # The socket: a metal ring round a dark hole.
    cx, cy = W // 2, 470
    d.ellipse([cx - 110, cy - 110, cx + 110, cy + 110], fill=METAL)
    d.ellipse([cx - 110, cy - 110, cx + 110, cy + 110], outline=METAL_DARK, width=14)
    d.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], fill=SHADOW)
    # The symbol, printed above it in worn white.
    sx, sy, r = cx, 250, 62
    ink = (226, 220, 208)
    if shape == "triangle":
        d.polygon([(sx, sy - r), (sx + r, sy + r * 0.8), (sx - r, sy + r * 0.8)], outline=ink, width=14)
    elif shape == "square":
        d.rectangle([sx - r * 0.8, sy - r * 0.8, sx + r * 0.8, sy + r * 0.8], outline=ink, width=14)
    elif shape == "circle":
        d.ellipse([sx - r, sy - r, sx + r, sy + r], outline=ink, width=14)
    elif shape == "star":
        import math

        pts = []
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.42
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((sx + rr * math.cos(a), sy + rr * math.sin(a)))
        d.polygon(pts, outline=ink, width=12)
    return im


for name in CABLE:
    lead(name).save(out / f"lead-{name}.webp", "WEBP", quality=82, method=6)
for shape in ("triangle", "square", "circle", "star"):
    socket(shape).save(out / f"socket-{shape}.webp", "WEBP", quality=82, method=6)
print("wrote", sorted(p.name for p in out.glob("*.webp")))
