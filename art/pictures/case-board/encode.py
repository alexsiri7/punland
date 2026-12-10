"""Encodes render.mjs's 2048 x 1536 PNGs as WebP at quality 82, as the other case-board photos are.

    python3 art/pictures/case-board/encode.py <png dir> frontend/public/pictures/detectives-office
"""

import sys
from pathlib import Path

from PIL import Image

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
for png in sorted(src.glob("*.png")):
    image = Image.open(png).convert("RGB")
    assert image.size == (2048, 1536), f"{png} is {image.size}"
    image.save(dst / f"{png.stem}.webp", "WEBP", quality=82, method=6)
    print("wrote", dst / f"{png.stem}.webp")
