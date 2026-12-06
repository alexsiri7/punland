"""The ukulele prop, object/ukulele: a warm honey-mahogany soprano ukulele (Bob Marrow's High
Street busking instrument, #405/#409). Built from scratch every run, <= 2,000 tris, origin at
base centre (y = 0), glTF axes (+Y up, +Z front), with `anchor_grip` at roll=55.

    blender -b --factory-startup --python art/blender/ukulele.py -- \\
        --out frontend/public/models/objects/ukulele.glb \\
        [--previews docs/screenshots/blender/ukulele]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround
from lib.scene import box

COLOURS = {
    "wood": "#B87A42",
    "wood-dark": "#6E4628",
    "fretboard": "#3B281B",
    "soundhole": "#1C1D22",
    "rosette": "#E3C58A",
    "cream": "#E8E4DC",
    "strings": "#D9CDB4",
}


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Compact figure-8 mahogany ukulele body (~26 cm tall, resting on y = 0)
    # Lower bout + waist + upper bout
    body.hull(box((-0.105, 0.0, -0.028), (0.105, 0.145, 0.028)), "wood")
    body.hull(box((-0.072, 0.130, -0.028), (0.072, 0.185, 0.028)), "wood")
    body.hull(box((-0.085, 0.175, -0.028), (0.085, 0.275, 0.028)), "wood")
    # Dark side binding trim
    body.hull(box((-0.108, 0.005, -0.014), (0.108, 0.140, 0.014)), "wood-dark")
    # Rosette & soundhole + bridge on +Z face
    body.hull(limb((0.0, 0.178, 0.025), (0.0, 0.178, 0.032), 0.038, 0.038, 12), "rosette")
    body.hull(limb((0.0, 0.178, 0.030), (0.0, 0.178, 0.035), 0.030, 0.030, 12), "soundhole")
    body.hull(box((-0.044, 0.068, 0.026), (0.044, 0.088, 0.038)), "fretboard")
    # Neck, fretboard & headstock (y = 0.27 .. 0.56)
    body.hull(box((-0.022, 0.270, -0.016), (0.022, 0.485, 0.012)), "wood-dark")
    body.hull(box((-0.020, 0.220, 0.012), (0.020, 0.485, 0.022)), "fretboard")
    body.hull(box((-0.032, 0.485, -0.012), (0.032, 0.575, 0.012)), "wood")
    # 4 white tuning pegs (2 each side)
    for sx in (-1, 1):
        for ty in (0.515, 0.548):
            body.hull(box((sx * 0.030, ty - 0.007, -0.007), (sx * 0.052, ty + 0.007, 0.007)), "cream")
    # 4 nylon strings
    for i in range(4):
        sx = -0.013 + i * 0.0086
        body.hull(limb((sx, 0.080, 0.036), (sx, 0.485, 0.025), 0.0014, 0.0014, 4), "strings")

    return body


def main() -> None:
    args = arguments("Build the ukulele prop (object/ukulele).")
    empty_scene()
    obj = build().finish("ukulele")
    anchor("anchor_grip", (0.0, 0.16, 0.0), roll=55.0)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.65)


if __name__ == "__main__":
    main()
