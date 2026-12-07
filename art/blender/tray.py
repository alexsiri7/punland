"""The pub serving tray, object/tray: a round mahogany pub waitress tray with a brass gallery rim,
coasters, and two foaming tulip pints of ale — for Dolly Partridge's patrol round (#412). Built
from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/tray.py -- \\
        --out frontend/public/models/objects/tray.glb \\
        [--previews docs/screenshots/blender/tray]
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

COLOURS = {
    "wood": "#5A3822",
    "wood-dark": "#321E12",
    "brass": "#C9A86A",
    "paper": "#D9CDB4",
    "beer": "#C98532",
    "froth": "#F0EAE0",
    "glass": "#A9C0BE",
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


def add_pint(body: Body, cx: float, cz: float, base_y: float) -> None:
    # Coaster
    add_lathe(body, cx, cz, [(base_y, 0.044), (base_y + 0.004, 0.044)], "paper", sides=12)
    # Tulip pint glass foot & amber ale body
    add_lathe(body, cx, cz, [(base_y + 0.004, 0.030), (base_y + 0.022, 0.031)], "glass", sides=14)
    add_lathe(body, cx, cz, [(base_y + 0.022, 0.031), (base_y + 0.088, 0.036), (base_y + 0.125, 0.043), (base_y + 0.145, 0.041)], "beer", sides=14)
    # Foaming creamy pint head
    add_lathe(body, cx, cz, [(base_y + 0.144, 0.041), (base_y + 0.168, 0.042), (base_y + 0.175, 0.036), (base_y + 0.178, 0.015)], "froth", sides=14)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Round mahogany pub tray (36 cm diameter) with raised wooden rim & brass lip
    add_lathe(body, 0.0, 0.0, [(0.0, 0.168), (0.014, 0.178), (0.032, 0.184), (0.032, 0.170), (0.016, 0.164)], "wood", sides=20)
    add_lathe(body, 0.0, 0.0, [(0.030, 0.185), (0.036, 0.186), (0.036, 0.174), (0.030, 0.173)], "brass", sides=20)
    add_lathe(body, 0.0, 0.0, [(0.014, 0.162), (0.018, 0.162)], "wood-dark", sides=20)

    # Two foaming pub pints resting cleanly on the tray
    add_pint(body, -0.068, 0.020, 0.018)
    add_pint(body, 0.064, -0.024, 0.018)

    return body


def main() -> None:
    args = arguments("Build the pub serving tray prop (object/tray).")
    empty_scene()
    obj = build().finish("tray")
    # Held in front in both hands (carry): grip sits below and behind the tray so its base
    # rests on the holder's raised hands clear of the chest.
    anchor("anchor_grip_front", (0.0, -0.19, -0.15))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.36)


if __name__ == "__main__":
    main()
