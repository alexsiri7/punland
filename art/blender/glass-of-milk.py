"""The glass of milk prop, object/glass-of-milk: Paws's signature chilled glass of milk from The
Three Crows bar (items.json: glass-of-milk). Built from scratch every run, <= 2,000 tris, origin
at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/glass-of-milk.py -- \\
        --out frontend/public/models/objects/glass-of-milk.glb \\
        [--previews docs/screenshots/blender/glass-of-milk]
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
    "glass": "#B8CECC",
    "milk": "#F4F1EA",
    "coaster": "#D9CDB4",
    "rim": "#5FA39A",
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
    # Thick glass base
    add_lathe(body, 0.0, 0.0, [(0.0, 0.036), (0.022, 0.038)], "glass", sides=16)
    # Milk-filled body tapering gently up
    add_lathe(body, 0.0, 0.0, [(0.022, 0.038), (0.145, 0.048)], "milk", sides=16)
    # Clear upper glass lip
    add_lathe(body, 0.0, 0.0, [(0.145, 0.048), (0.172, 0.050), (0.174, 0.046), (0.148, 0.044)], "glass", sides=16)
    # Tiny teal coaster band around base
    add_lathe(body, 0.0, 0.0, [(0.002, 0.040), (0.010, 0.040)], "rim", sides=16)
    return body


def main() -> None:
    args = arguments("Build the glass of milk prop (object/glass-of-milk).")
    empty_scene()
    obj = build().finish("glass-of-milk")
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.24)


if __name__ == "__main__":
    main()
