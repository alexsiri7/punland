"""Crops each clue photo (shoot.mjs's 4:3 jpgs) round its clue and encodes it as the picture view's
2048 x 1536 WebP:  python3 crop.py <raw dir> <out dir> [name...]"""
import os
import sys
from PIL import Image

# name: (centre x, centre y, share of the width kept), as fractions of the photo.
CROPS = {
    "paw-print": ("print", 0.47, 0.45, 0.45),
    "old-page": ("page", 0.52, 0.50, 0.62),
    "fridge": ("fridge", 0.50, 0.45, 0.90),
    "notepad": ("notepad", 0.48, 0.52, 0.48),
    "handcuffs": ("cuffs", 0.72, 0.56, 0.42),
    "broken-glass": ("glass", 0.50, 0.50, 0.45),
    "bark": ("bark", 0.50, 0.31, 0.50),
}

raw, out, only = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(out, exist_ok=True)
for name, (src, cx, cy, keep) in CROPS.items():
    if only and name not in only:
        continue
    im = Image.open(f"{raw}/{src}.jpg").convert("RGB")
    w, h = im.size
    cw, ch = w * keep, h * keep
    left = min(max(cx * w - cw / 2, 0), w - cw)
    top = min(max(cy * h - ch / 2, 0), h - ch)
    im = im.crop((round(left), round(top), round(left + cw), round(top + ch))).resize((2048, 1536), Image.LANCZOS)
    im.save(f"{out}/{name}.webp", "WEBP", quality=78, method=6)
    print(name)
