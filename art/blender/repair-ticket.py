"""Mr. P. Ano's music shop claim stub prop, object/repair-ticket (items.json: repair-ticket).
A vintage perforated manila repair tag with notched top corners, crimson shop banner, serial lines,
brass reinforcement grommet, and a looped crimson twine tie.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/repair-ticket.py -- \\
        --out frontend/public/models/objects/repair-ticket.glb \\
        [--previews docs/screenshots/blender/repair-ticket]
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
    "tag": "#E8D3A2",
    "tag-stub": "#D9BE84",
    "crimson": "#B83B35",
    "ink": "#2A2430",
    "brass": "#C9963B",
    "twine": "#9E3B33",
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


def add_tube(body: Body, pts: list[tuple[float, float, float]], r: float, part: str, sides: int = 6) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    bpts = [blender(p) for p in pts]
    rings = []
    for i, p in enumerate(bpts):
        t = (bpts[min(i + 1, len(bpts) - 1)] - bpts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        rings.append([
            bm.verts.new(p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r)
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
        f.smooth = True


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Standing clipped-corner luggage/repair tag resting on y = 0
    # Lower tear-off claim stub (0.0 .. 0.044) + main tag body (0.046 .. 0.140) + tapered shoulder (0.140 .. 0.175)
    add_box(body, (-0.052, 0.0, -0.004), (0.052, 0.044, 0.004), "tag-stub")
    add_box(body, (-0.052, 0.046, -0.004), (0.052, 0.142, 0.004), "tag")
    add_box(body, (-0.036, 0.142, -0.004), (0.036, 0.172, 0.004), "tag")

    # Perforation dots along the tear line (y = 0.045)
    for i in range(7):
        x = -0.042 + i * 0.014
        add_box(body, (x - 0.003, 0.044, -0.0042), (x + 0.003, 0.046, 0.0042), "ink")

    # Crimson header stripe + printed serial & repair lines on both faces (+Z and -Z)
    for sgn in (-1, 1):
        z0, z1 = (0.004, 0.0056) if sgn > 0 else (-0.0056, -0.004)
        add_box(body, (-0.044, 0.114, z0), (0.044, 0.132, z1), "crimson")
        add_box(body, (-0.040, 0.094, z0), (0.036, 0.100, z1), "ink")
        add_box(body, (-0.040, 0.078, z0), (0.022, 0.084, z1), "ink")
        add_box(body, (-0.040, 0.062, z0), (0.040, 0.068, z1), "ink")
        # Claim stub serial box
        add_box(body, (-0.034, 0.015, z0), (0.034, 0.029, z1), "crimson")

    # Brass eyelet ring at top shoulder (y = 0.156)
    eye_pts = [
        (0.011 * math.cos(a), 0.156 + 0.011 * math.sin(a), 0.0)
        for a in (2 * math.pi * k / 14 for k in range(15))
    ]
    add_tube(body, eye_pts, 0.0045, "brass", sides=6)

    # Looped crimson twine tie arching cleanly out the top eyelet
    twine_pts = [
        (0.0, 0.158, 0.005),
        (0.016, 0.188, 0.008),
        (0.022, 0.214, 0.002),
        (0.0, 0.228, -0.002),
        (-0.022, 0.214, -0.004),
        (-0.016, 0.188, -0.006),
        (0.0, 0.158, -0.005),
    ]
    add_tube(body, twine_pts, 0.0028, "twine", sides=6)

    return body


def main() -> None:
    args = arguments("Build Mr. P. Ano's music shop repair ticket prop (object/repair-ticket).")
    empty_scene()
    obj = build().finish("repair-ticket")
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.26)


if __name__ == "__main__":
    main()
