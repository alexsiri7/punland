"""The pub dinner plate, object/plate: a warm cream stoneware plate holding a golden-crust pub
pie, creamy mash, garden peas, and cutlery — carried by Dolly Partridge on her pub patrol round
(#412). Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/plate.py -- \\
        --out frontend/public/models/objects/plate.glb \\
        [--previews docs/screenshots/blender/plate]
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
    "ceramic": "#E8E4DC",
    "ceramic-rim": "#5FA39A",
    "crust": "#C99A54",
    "crust-top": "#A87434",
    "mash": "#F0E5C8",
    "gravy": "#5A3320",
    "peas": "#4E7E46",
    "silver": "#A9A6B2",
}


def add_lathe(body: Body, cx: float, cz: float, prof: list[tuple[float, float]], part: str, sides: int = 16) -> None:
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

    # Sculpted stoneware dinner plate (28 cm wide, resting cleanly on y = 0)
    add_lathe(body, 0.0, 0.0, [(0.0, 0.088), (0.008, 0.105), (0.022, 0.142), (0.028, 0.145), (0.024, 0.132), (0.014, 0.095)], "ceramic", sides=18)
    # Subtle teal heritage pinstripe around rim
    add_lathe(body, 0.0, 0.0, [(0.026, 0.139), (0.029, 0.141), (0.027, 0.131)], "ceramic-rim", sides=18)

    # Golden pub pie (fluted crust + rich domed lid)
    add_lathe(body, -0.032, -0.012, [(0.014, 0.052), (0.048, 0.058), (0.056, 0.062), (0.058, 0.054)], "crust", sides=14)
    add_lathe(body, -0.032, -0.012, [(0.056, 0.056), (0.068, 0.042), (0.072, 0.014)], "crust-top", sides=14)

    # Scoop of creamy mash with a pool of dark gravy
    add_lathe(body, 0.045, -0.020, [(0.014, 0.040), (0.034, 0.042), (0.048, 0.028), (0.052, 0.010)], "mash", sides=12)
    add_lathe(body, 0.045, -0.020, [(0.046, 0.024), (0.053, 0.014)], "gravy", sides=10)

    # Cluster of garden peas
    for px, pz in ((0.012, 0.048), (0.032, 0.052), (0.050, 0.038), (0.025, 0.032), (0.044, 0.058), (0.004, 0.064)):
        add_lathe(body, px, pz, [(0.014, 0.006), (0.021, 0.011), (0.028, 0.005)], "peas", sides=8)

    # Fork resting neatly on the right rim
    body.hull(box((0.088, 0.026, -0.065), (0.098, 0.032, 0.055)), "silver")
    body.hull(box((0.084, 0.026, 0.052), (0.102, 0.032, 0.078)), "silver")

    return body


def main() -> None:
    args = arguments("Build the pub dinner plate prop (object/plate).")
    empty_scene()
    obj = build().finish("plate")
    anchor("anchor_grip", (0.0, 0.005, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.32)


if __name__ == "__main__":
    main()
