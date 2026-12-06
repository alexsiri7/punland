"""The electric bass guitar prop, object/bass-guitar: a vintage Spray-teal 4-string P-bass with
cream pickguard, maple neck, brass bridge & chrome tuning pegs for recruited band bassists
(#405, #392). Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF
axes (+Y up, +Z front), with `anchor_grip` at roll=60 matching object/guitar.

    blender -b --factory-startup --python art/blender/bass-guitar.py -- \\
        --out frontend/public/models/objects/bass-guitar.glb \\
        [--previews docs/screenshots/blender/bass-guitar]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround
from lib.scene import box

COLOURS = {
    "body": "#5FA39A",
    "pickguard": "#E8E4DC",
    "neck": "#C99A54",
    "fretboard": "#3B281B",
    "chrome": "#A4A2AE",
    "iron": "#1E1E24",
    "strings": "#D9CDB4",
}


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Offset P-bass solid body (resting cleanly on y = 0, ~0.44 m tall, 0.044 m thick)
    body.hull(box((-0.165, 0.0, -0.022), (0.165, 0.24, 0.022)), "body")
    body.hull(box((-0.135, 0.22, -0.022), (0.135, 0.36, 0.022)), "body")
    # Classic upper & lower horns
    body.hull(box((-0.155, 0.32, -0.020), (-0.075, 0.44, 0.020)), "body")
    body.hull(box((0.075, 0.32, -0.020), (0.145, 0.40, 0.020)), "body")

    # 2. Cream pickguard, split-coil black pickups, chrome bridge & knobs on +Z face
    body.hull(box((-0.125, 0.07, 0.020), (0.125, 0.34, 0.026)), "pickguard")
    body.hull(box((-0.055, 0.16, 0.024), (0.005, 0.20, 0.036)), "iron")
    body.hull(box((0.005, 0.19, 0.024), (0.055, 0.23, 0.036)), "iron")
    body.hull(box((-0.055, 0.06, 0.022), (0.055, 0.10, 0.034)), "chrome")
    for ky in (0.09, 0.14):
        body.hull(box((0.085, ky - 0.015, 0.024), (0.115, ky + 0.015, 0.040)), "chrome")

    # 3. Long maple bass neck & rosewood fretboard (y = 0.34 .. 0.94)
    body.hull(box((-0.030, 0.34, -0.018), (0.030, 0.94, 0.012)), "neck")
    body.hull(box((-0.028, 0.34, 0.012), (0.028, 0.94, 0.022)), "fretboard")
    # 4 heavy bass strings running from bridge to nut
    for i in range(4):
        sx = -0.018 + i * 0.012
        body.hull(limb((sx, 0.08, 0.030), (sx, 0.94, 0.026), 0.0022, 0.0018, 4), "strings")

    # 4. Headstock & 4 big clover-leaf chrome bass tuners (y = 0.94 .. 1.09)
    body.hull(box((-0.042, 0.94, -0.014), (0.038, 1.09, 0.012)), "neck")
    for i in range(4):
        ty = 0.968 + i * 0.032
        body.hull(box((-0.078, ty - 0.008, -0.006), (-0.038, ty + 0.008, 0.006)), "chrome")

    return body


def main() -> None:
    args = arguments("Build the electric bass guitar prop (object/bass-guitar).")
    empty_scene()
    obj = build().finish("bass-guitar")
    anchor("anchor_grip", (0.0, 0.24, 0.0), roll=60.0)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.15)


if __name__ == "__main__":
    main()
