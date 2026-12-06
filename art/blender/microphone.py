"""The vintage stage microphone prop, object/microphone: a handheld / stand-top ribbed-chrome
Shure-55 style vocal microphone for band singers (#405, #392). Built from scratch every run,
<= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/microphone.py -- \\
        --out frontend/public/models/objects/microphone.glb \\
        [--previews docs/screenshots/blender/microphone]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround
from lib.scene import box

COLOURS = {
    "iron": "#1E1E24",
    "chrome": "#A4A2AE",
    "piping": "#E8E4DC",
    "brass": "#C9A86A",
    "red": "#C8483B",
}


def add_lathe(body: Body, cx: float, cz: float, prof: list[tuple[float, float]], part: str, sides: int = 14) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    rings = [
        [bm.verts.new(blender((cx + r * math.cos(2 * math.pi * k / sides), y, cz + r * math.sin(2 * math.pi * k / sides)))) for k in range(sides)]
        for y, r in prof
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = (len(f.verts) == 4)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Tapered handheld grip shaft + brass XLR collar
    add_lathe(body, 0.0, 0.0, [(0.0, 0.015), (0.018, 0.017)], "brass", sides=12)
    add_lathe(body, 0.0, 0.0, [(0.018, 0.015), (0.145, 0.020), (0.165, 0.025)], "iron", sides=14)
    # On/off slide switch
    body.hull(box((-0.006, 0.088, 0.017), (0.006, 0.112, 0.025)), "red")
    # Chrome collar & vintage ribbed capsule head
    add_lathe(body, 0.0, 0.0, [(0.165, 0.027), (0.180, 0.027)], "brass", sides=14)
    add_lathe(body, 0.0, 0.0, [(0.180, 0.026), (0.200, 0.040), (0.240, 0.044), (0.268, 0.036), (0.282, 0.018)], "chrome", sides=16)
    # Three crisp horizontal vintage grille ribs
    for ry in (0.208, 0.228, 0.248):
        add_lathe(body, 0.0, 0.0, [(ry - 0.005, 0.046), (ry + 0.005, 0.046)], "piping", sides=16)

    return body


def main() -> None:
    args = arguments("Build the vintage stage microphone prop (object/microphone).")
    empty_scene()
    obj = build().finish("microphone")
    anchor("anchor_grip", (0.0, 0.095, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.34)


if __name__ == "__main__":
    main()
