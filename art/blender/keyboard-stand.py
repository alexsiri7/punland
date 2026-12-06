"""The keyboard stand prop, object/keyboard-stand: an X-brace iron stand holding a retro stage
electric piano / synth for The Holding Pen's full-band stage (#392). <= 2,000 triangles, origin
at base centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/keyboard-stand.py -- \\
        --out frontend/public/models/objects/keyboard-stand.glb \\
        [--previews docs/screenshots/blender/keyboard-stand]
"""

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
    "wood": "#6E4628",
    "ivory": "#E8E4DC",
    "ebony": "#16161A",
    "brass": "#C9A86A",
    "teal": "#5FA39A",
    "red": "#C8483B",
}


def strut(body: Body, a, b, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Steel X-brace stand resting on y = 0
    for z in (-0.16, 0.16):
        # Crossed diagonal legs
        strut(body, (-0.34, 0.02, z), (0.30, 0.78, z), 0.018, 0.018, "iron", sides=6)
        strut(body, (0.34, 0.02, z), (-0.30, 0.78, z), 0.018, 0.018, "iron", sides=6)
    # Bottom rubber feet bars along Z
    for x in (-0.34, 0.34):
        body.hull(box((x - 0.022, 0.0, -0.22), (x + 0.022, 0.032, 0.22)), "iron-mid")
    # Top cradle arms along Z
    for x in (-0.30, 0.30):
        body.hull(box((x - 0.020, 0.77, -0.20), (x + 0.020, 0.80, 0.20)), "iron-mid")
    # Centre pivot axle connecting front & back X-braces
    strut(body, (0.0, 0.40, -0.18), (0.0, 0.40, 0.18), 0.022, 0.022, "brass", sides=8)
    # Sustain pedal on the floor at y = 0
    body.hull(box((-0.05, 0.0, -0.02), (0.05, 0.028, 0.14)), "iron")
    body.hull(box((-0.022, 0.025, 0.01), (0.022, 0.042, 0.16)), "brass")

    # 2. Retro electric stage piano chassis on top of stand (y = 0.80 .. 0.92)
    w = 0.46
    body.hull(box((-w, 0.80, -0.18), (w, 0.91, 0.16)), "iron")
    # Warm mahogany vintage cheek end-caps on left & right
    for x0, x1 in ((-w - 0.032, -w + 0.005), (w - 0.005, w + 0.032)):
        body.hull(box((x0, 0.795, -0.19), (x1, 0.925, 0.175)), "wood")
    # Upper control deck & vintage teal/brass fascia strip
    body.hull(box((-w + 0.01, 0.905, -0.17), (w - 0.01, 0.932, -0.02)), "iron-mid")
    body.hull(box((-w + 0.02, 0.928, -0.155), (w - 0.02, 0.938, -0.125)), "teal")
    # Knobs & power indicator on control deck
    for kx in (-0.34, -0.26, -0.18, 0.24, 0.32):
        body.hull(box((kx - 0.014, 0.932, -0.095), (kx + 0.014, 0.954, -0.067)), "brass")
    body.hull(box((-0.40, 0.932, -0.090), (-0.38, 0.946, -0.072)), "red")

    # 3. Recessed keybed: ivory white keys + grouped ebony black sharps
    body.hull(box((-w + 0.02, 0.875, -0.01), (w - 0.02, 0.912, 0.155)), "ivory")
    # Key seams & black sharp keys across ~3 octaves (21 white keys)
    n_white = 21
    kw = (2 * (w - 0.025)) / n_white
    # Pattern of black keys in an octave (after keys 0,1, 3,4,5)
    for i in range(n_white - 1):
        if (i % 7) in (0, 1, 3, 4, 5):
            bx = -(w - 0.025) + (i + 1) * kw
            body.hull(box((bx - kw * 0.28, 0.910, -0.005), (bx + kw * 0.28, 0.930, 0.095)), "ebony")

    # 4. Angled sheet-music wire rest at the back
    for sx in (-0.14, 0.14):
        strut(body, (sx, 0.93, -0.16), (sx, 1.12, -0.22), 0.006, 0.006, "iron-mid", sides=5)
    strut(body, (-0.16, 1.12, -0.22), (0.16, 1.12, -0.22), 0.006, 0.006, "iron-mid", sides=5)
    strut(body, (-0.16, 0.96, -0.17), (0.16, 0.96, -0.17), 0.006, 0.006, "iron-mid", sides=5)

    return body


def main() -> None:
    args = arguments("Build the keyboard stand prop (object/keyboard-stand).")
    empty_scene()
    obj = build().finish("keyboard-stand")
    export_glb(args.out)
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.15)


if __name__ == "__main__":
    main()
