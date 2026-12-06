"""Mayor Mane's golden horsehair guitar string prop, object/mane-string (items.json: mane-string).
A gleaming coiled golden string with a machined brass ball-end eyelet and crimson ribbon tie.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/mane-string.py -- \\
        --out frontend/public/models/objects/mane-string.glb \\
        [--previews docs/screenshots/blender/mane-string]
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
    "mane-gold": "#F0C35A",
    "mane-bright": "#FFE18C",
    "brass": "#C9963B",
    "ribbon": "#B63A38",
    "card": "#EDE0C8",
}


def add_tube(body: Body, pts: list[tuple[float, float, float]], radius: float, part: str, sides: int = 8) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    bpts = [blender(p) for p in pts]
    rings = []
    for i, p in enumerate(bpts):
        if i == 0:
            t = (bpts[1] - bpts[0]).normalized()
        elif i == len(bpts) - 1:
            t = (bpts[-1] - bpts[-2]).normalized()
        else:
            t = (bpts[i + 1] - bpts[i - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for k in range(sides):
            ang = 2 * math.pi * k / sides
            ring.append(bm.verts.new(p + (u * math.cos(ang) + v * math.sin(ang)) * radius))
        rings.append(ring)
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
        f.smooth = True


def add_torus(body: Body, centre: tuple[float, float, float], major: float, minor: float, part: str, segs: int = 20, sides: int = 8) -> None:
    pts = []
    cx, cy, cz = centre
    for i in range(segs + 1):
        a = 2 * math.pi * i / segs
        pts.append((cx + major * math.cos(a), cy, cz + major * math.sin(a)))
    add_tube(body, pts, minor, part, sides=sides)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Three stacked concentric golden horsehair coils lying neatly on y = 0 (radius ~0.075 m)
    turns = 3
    steps = 48
    pts = []
    for i in range(steps + 1):
        u = i / steps
        ang = u * turns * 2 * math.pi
        r = 0.068 + 0.011 * math.sin(u * math.pi) + 0.004 * math.cos(ang * 2)
        y = 0.008 + u * 0.022
        pts.append((r * math.cos(ang), y, r * math.sin(ang)))
    add_tube(body, pts, 0.0065, "mane-gold", sides=6)

    # Second gleaming highlight strand wound right alongside
    pts2 = []
    for i in range(34 + 1):
        u = i / 34
        ang = u * 2.1 * 2 * math.pi + 0.4
        r = 0.056 + 0.008 * u
        y = 0.010 + u * 0.018
        pts2.append((r * math.cos(ang), y, r * math.sin(ang)))
    add_tube(body, pts2, 0.0048, "mane-bright", sides=6)

    # Free trailing golden tail end curving gracefully forward with brass ball-end eyelet
    tail_pts = [
        (0.068, 0.030, 0.0),
        (0.088, 0.024, 0.032),
        (0.080, 0.016, 0.074),
        (0.052, 0.012, 0.098),
    ]
    add_tube(body, tail_pts, 0.0055, "mane-gold", sides=6)
    add_torus(body, (0.044, 0.012, 0.104), 0.011, 0.0045, "brass", segs=14, sides=6)

    # Crimson velvet tie wrapping the left side of the coil bundle + twin ribbon tails
    tie_pts = []
    for i in range(15):
        a = 2 * math.pi * i / 14
        tie_pts.append((-0.064 + 0.019 * math.cos(a), 0.018 + 0.015 * math.sin(a), 0.0))
    add_tube(body, tie_pts, 0.0042, "ribbon", sides=6)
    add_tube(body, [(-0.078, 0.022, 0.0), (-0.098, 0.016, 0.024), (-0.112, 0.008, 0.040)], 0.004, "ribbon", sides=5)
    add_tube(body, [(-0.078, 0.022, 0.0), (-0.098, 0.016, -0.024), (-0.112, 0.008, -0.038)], 0.004, "ribbon", sides=5)

    return body


def main() -> None:
    args = arguments("Build the Mayor's golden mane string prop (object/mane-string).")
    empty_scene()
    obj = build().finish("mane-string")
    anchor("anchor_grip", (0.0, 0.018, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.24)


if __name__ == "__main__":
    main()
