"""Paws's own song notebook prop, object/own-song (items.json: own-song).
A well-thumbed spiral songwriting pad with cream staff pages, crimson chord marks, a dog-eared
corner, and a yellow carpenter's pencil resting diagonally across the page.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/own-song.py -- \\
        --out frontend/public/models/objects/own-song.glb \\
        [--previews docs/screenshots/blender/own-song]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector
from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround

COLOURS = {
    "cover": "#3B4A6B",
    "paper": "#F5ECD8",
    "paper-edge": "#D8CCB2",
    "ink": "#2A2430",
    "accent": "#C84B3E",
    "wire": "#8C8D96",
    "pencil": "#E8B647",
    "wood": "#D9A875",
    "eraser": "#D4727A",
}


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


def add_tube(body: Body, pts: list[tuple[float, float, float]], r0: float, r1: float, part: str, sides: int = 6) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    bpts = [blender(p) for p in pts]
    rings = []
    for i, p in enumerate(bpts):
        u = i / max(1, len(bpts) - 1)
        r = r0 + (r1 - r0) * u
        t = (bpts[min(i + 1, len(bpts) - 1)] - bpts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        uu = t.cross(up).normalized()
        vv = t.cross(uu).normalized()
        rings.append([
            bm.verts.new(p + (uu * math.cos(2 * math.pi * k / sides) + vv * math.sin(2 * math.pi * k / sides)) * r)
            for k in range(sides)
        ])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((a[k], a[j], b[j], b[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Indigo cardboard backing + stacked cream pad pages resting flat at y = 0
    add_box(body, (-0.095, 0.0, -0.125), (0.095, 0.005, 0.125), "cover")
    add_box(body, (-0.088, 0.005, -0.118), (0.088, 0.017, 0.118), "paper-edge")
    add_box(body, (-0.088, 0.017, -0.118), (0.088, 0.020, 0.118), "paper")

    # Spiral wire binding rings along top edge (z = -0.122)
    for i in range(9):
        x = -0.072 + i * 0.018
        ring_pts = [
            (x, 0.011 + 0.013 * math.sin(a), -0.121 + 0.012 * math.cos(a))
            for a in (2 * math.pi * k / 10 for k in range(11))
        ]
        add_tube(body, ring_pts, 0.0022, 0.0022, "wire", sides=5)

    # Handwritten title header + 2 musical staves & scribbled lyric bars
    add_box(body, (-0.056, 0.020, -0.092), (0.052, 0.022, -0.080), "accent")
    for staff_z in (-0.052, 0.008):
        for line in range(4):
            z = staff_z + line * 0.0085
            add_box(body, (-0.072, 0.020, z), (0.072, 0.0215, z + 0.002), "ink")
        # Note heads & chord accent dots
        for nx, nz in ((-0.052, 0.006), (-0.020, 0.016), (0.012, 0.008), (0.044, 0.022)):
            add_box(body, (nx - 0.005, 0.020, staff_z + nz - 0.004), (nx + 0.005, 0.023, staff_z + nz + 0.004), "ink")
    # Lyric lines near bottom
    for i, w in enumerate((0.11, 0.13, 0.09)):
        z = 0.060 + i * 0.016
        add_box(body, (-0.068, 0.020, z), (-0.068 + w, 0.0218, z + 0.004), "ink")

    # Yellow hexagonal songwriting pencil resting diagonally across bottom-right corner
    p0 = (-0.020, 0.028, 0.098)
    p1 = (0.088, 0.028, -0.026)
    p2 = (0.104, 0.028, -0.044)
    p3 = (0.112, 0.028, -0.053)
    p_er = (-0.032, 0.028, 0.112)
    add_tube(body, [p_er, p0], 0.006, 0.006, "eraser", sides=6)
    add_tube(body, [p0, p1], 0.006, 0.006, "pencil", sides=6)
    add_tube(body, [p1, p2], 0.006, 0.0022, "wood", sides=6)
    add_tube(body, [p2, p3], 0.0022, 0.0005, "ink", sides=6)

    return body


def main() -> None:
    args = arguments("Build Paws's own song notebook prop (object/own-song).")
    empty_scene()
    obj = build().finish("own-song")
    anchor("anchor_grip", (0.0, 0.018, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.30)


if __name__ == "__main__":
    main()
