"""The Song Master's song scroll prop, object/master-song (items.json: master-song).
An ornate rolled parchment musical manuscript with dark-mahogany wooden dowels, gilded finials,
and a crimson velvet ribbon with a stamped wax seal.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/master-song.py -- \\
        --out frontend/public/models/objects/master-song.glb \\
        [--previews docs/screenshots/blender/master-song]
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
    "parchment": "#EFE2C4",
    "parchment-inner": "#D9C59E",
    "wood": "#4A2E1E",
    "gilt": "#DCA943",
    "ribbon": "#9E2A2B",
    "seal": "#C43430",
    "ink": "#2B222C",
}


def add_x_lathe(body: Body, cy: float, cz: float, prof: list[tuple[float, float]], part: str, sides: int = 16) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    rings = [
        [
            bm.verts.new(blender((x, cy + r * math.cos(2 * math.pi * k / sides), cz + r * math.sin(2 * math.pi * k / sides))))
            for k in range(sides)
        ]
        for x, r in prof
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


def add_box(body: Body, lo: tuple[float, float, float], hi: tuple[float, float, float], part: str) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    verts = [
        bm.verts.new(blender((x, y, z)))
        for x, y, z in (
            (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
            (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1),
        )
    ]
    faces = [
        bm.faces.new((verts[0], verts[3], verts[2], verts[1])),
        bm.faces.new((verts[4], verts[5], verts[6], verts[7])),
        bm.faces.new((verts[0], verts[1], verts[5], verts[4])),
        bm.faces.new((verts[2], verts[3], verts[7], verts[6])),
        bm.faces.new((verts[0], verts[4], verts[7], verts[3])),
        bm.faces.new((verts[1], verts[2], verts[6], verts[5])),
    ]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    cy = 0.032
    # Main parchment scroll cylinder resting neatly on y = 0
    add_x_lathe(body, cy, 0.0, [(-0.125, 0.030), (-0.118, 0.032), (0.118, 0.032), (0.125, 0.030)], "parchment", sides=18)
    # Recessed dark-parchment end rings
    add_x_lathe(body, cy, 0.0, [(-0.128, 0.025), (-0.124, 0.025)], "parchment-inner", sides=16)
    add_x_lathe(body, cy, 0.0, [(0.124, 0.025), (0.128, 0.025)], "parchment-inner", sides=16)

    # Turned mahogany scroll rod & gilded end finials sticking out both sides
    for sgn in (-1, 1):
        xs = [sgn * x for x in (0.124, 0.145, 0.152, 0.165, 0.172)]
        rs = [0.011, 0.011, 0.016, 0.013, 0.005]
        prof = list(zip(xs, rs)) if sgn > 0 else list(reversed(list(zip(xs, rs))))
        add_x_lathe(body, cy, 0.0, prof[:2] if sgn > 0 else prof[3:], "wood", sides=12)
        add_x_lathe(body, cy, 0.0, prof[1:] if sgn > 0 else prof[:4], "gilt", sides=12)

    # Crimson velvet ribbon band around the centre + stamped wax seal medallion on front (+Z)
    add_x_lathe(body, cy, 0.0, [(-0.017, 0.0345), (0.017, 0.0345)], "ribbon", sides=18)
    # Gilt trim edges beside the ribbon
    add_x_lathe(body, cy, 0.0, [(-0.020, 0.0335), (-0.017, 0.0335)], "gilt", sides=18)
    add_x_lathe(body, cy, 0.0, [(0.017, 0.0335), (0.020, 0.0335)], "gilt", sides=18)

    # Stamped crimson wax seal on top-front face of ribbon
    bm = body.bm
    if "seal" not in body.slots:
        body.slots.append("seal")
    seal_slot = body.slots.index("seal")
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=0.019, radius2=0.017, depth=0.008)
    c = blender((0.0, cy + 0.034, 0.004))
    for vert in ret["verts"]:
        vert.co += c
    for f in bm.faces:
        if all(vert in ret["verts"] for vert in f.verts):
            f.material_index = seal_slot
            f.smooth = False

    # Flowing ribbon tails peeking forward on the floor
    add_box(body, (-0.014, 0.001, 0.024), (-0.002, 0.004, 0.068), "ribbon")
    add_box(body, (0.003, 0.001, 0.024), (0.015, 0.004, 0.060), "ribbon")

    return body


def main() -> None:
    args = arguments("Build the Song Master's manuscript scroll prop (object/master-song).")
    empty_scene()
    obj = build().finish("master-song")
    anchor("anchor_grip", (0.0, 0.032, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.34)


if __name__ == "__main__":
    main()
