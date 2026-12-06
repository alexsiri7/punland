"""The guitar stand prop, object/guitar-stand: tubular tripod stage stand for a bass or second
guitar on The Holding Pen's full-band stage (#392). <= 2,000 triangles, origin at base centre
(y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/guitar-stand.py -- \\
        --out frontend/public/models/objects/guitar-stand.glb \\
        [--previews docs/screenshots/blender/guitar-stand]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround
from lib.scene import box

COLOURS = {
    "iron": "#1E1E24",
    "iron-mid": "#34363F",
    "chrome": "#8E8B98",
    "rubber": "#4A464E",
    "brass": "#C9A86A",
}


def strut(body: Body, a, b, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Three angled tripod legs resting cleanly on y = 0
    for deg in (90, 210, 330):
        a = math.radians(deg)
        fx, fz = 0.22 * math.cos(a), 0.22 * math.sin(a)
        strut(body, (0.0, 0.16, 0.0), (fx, 0.015, fz), 0.011, 0.010, "iron", sides=6)
        body.hull(box((fx - 0.016, 0.0, fz - 0.016), (fx + 0.016, 0.022, fz + 0.016)), "rubber")

    # 2. Central telescoping steel shaft & brass height collar
    strut(body, (0.0, 0.10, 0.0), (0.0, 0.46, 0.0), 0.015, 0.015, "iron", sides=8)
    strut(body, (0.0, 0.44, 0.0), (0.0, 0.49, 0.0), 0.021, 0.021, "brass", sides=8)
    strut(body, (0.0, 0.48, 0.0), (0.0, 0.74, -0.02), 0.011, 0.011, "chrome", sides=8)

    # 3. Lower U-shaped body cradle with rubber foam sleeves (facing +Z)
    strut(body, (0.0, 0.18, 0.0), (0.0, 0.16, 0.10), 0.011, 0.011, "iron", sides=6)
    for s in (-1, 1):
        strut(body, (0.0, 0.16, 0.10), (s * 0.11, 0.16, 0.12), 0.011, 0.011, "iron-mid", sides=6)
        strut(body, (s * 0.11, 0.16, 0.12), (s * 0.12, 0.19, 0.23), 0.014, 0.014, "rubber", sides=8)
        strut(body, (s * 0.12, 0.19, 0.23), (s * 0.12, 0.25, 0.25), 0.014, 0.012, "rubber", sides=8)

    # 4. Upper neck yoke with safety strap
    strut(body, (0.0, 0.74, -0.02), (0.0, 0.75, 0.04), 0.011, 0.011, "iron-mid", sides=6)
    for s in (-1, 1):
        strut(body, (0.0, 0.75, 0.04), (s * 0.042, 0.75, 0.07), 0.011, 0.011, "rubber", sides=6)
        strut(body, (s * 0.042, 0.75, 0.07), (s * 0.042, 0.76, 0.125), 0.011, 0.010, "rubber", sides=6)
    # Little brass locking latch across yoke tips
    strut(body, (-0.042, 0.76, 0.120), (0.042, 0.76, 0.120), 0.005, 0.005, "brass", sides=5)

    return body


def main() -> None:
    args = arguments("Build the guitar stand prop (object/guitar-stand).")
    empty_scene()
    obj = build().finish("guitar-stand")
    export_glb(args.out)
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.85)


if __name__ == "__main__":
    main()
