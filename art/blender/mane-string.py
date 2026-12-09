"""Mayor Mane's golden horsehair guitar string prop, object/mane-string (items.json: mane-string,
#631). A gleaming coiled golden horsehair guitar string with a companion highlight strand,
machined brass ball-end eyelet with wound collar, crimson velvet bow with two loops & tapered
ribbon tails, and a small cream luthier tie-tag.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip` at (0.0, 0.018, 0.0).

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
from lib.props import lathe, placed, plate

COLOURS = {
    "mane-gold": "#E3C58A",    # STYLE.md Sign gold: primary coiled horsehair string
    "mane-bright": "#FFE3A0",  # STYLE.md String-light bulb: gleaming highlight strand
    "brass": "#C99A54",        # STYLE.md Lamp amber: machined brass ball-end eyelet & collar
    "ribbon": "#C8483B",       # STYLE.md Poster red: crimson velvet tie bow & tails
    "card": "#D9CDB4",         # STYLE.md Flyer paper: small folded luthier string tag
}


def add_tube(body: Body, pts: list[tuple[float, float, float]], radii: float | list[float], part: str, sides: int = 6) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    bpts = [blender(p) for p in pts]
    rs = [radii] * len(bpts) if isinstance(radii, (int, float)) else list(radii)
    rings = []
    prev_u: Vector | None = None
    for i, (p, r) in enumerate(zip(bpts, rs)):
        if i == 0:
            t = (bpts[1] - bpts[0]).normalized()
        elif i == len(bpts) - 1:
            t = (bpts[-1] - bpts[-2]).normalized()
        else:
            t = (bpts[i + 1] - bpts[i - 1]).normalized()
        if prev_u is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            if u.length < 1e-5:
                u = t.cross(Vector((0, 0, 1))).normalized()
            else:
                u.normalize()
        prev_u = u
        v = t.cross(u).normalized()
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r) for k in range(sides)])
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
        f.smooth = False


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Three neatly stacked concentric golden horsehair coils with clean non-intersecting helix
    turns = 3.0
    steps = 44
    pts = []
    for i in range(steps + 1):
        u = i / steps
        ang = u * turns * 2.0 * math.pi
        r = 0.068 + 0.010 * math.sin(u * math.pi)
        y = 0.007 + u * 0.025 + 0.003 * math.sin(ang)
        pts.append((r * math.cos(ang), y, r * math.sin(ang)))
    add_tube(body, pts, 0.0058, "mane-gold", sides=6)

    # 2. Companion gleaming bright-gold highlight strand wound gracefully inside the coil
    pts2 = []
    for i in range(30 + 1):
        u = i / 30
        ang = u * 2.0 * 2.0 * math.pi + 0.35
        r = 0.056 + 0.007 * u
        y = 0.009 + u * 0.021
        pts2.append((r * math.cos(ang), y, r * math.sin(ang)))
    add_tube(body, pts2, 0.0044, "mane-bright", sides=6)

    # 3. Free trailing golden tail end curving cleanly forward into a machined brass ball-end eyelet
    tail_pts = [
        (0.068, 0.032, 0.000),
        (0.088, 0.024, 0.034),
        (0.082, 0.015, 0.072),
        (0.056, 0.010, 0.096),
    ]
    add_tube(body, tail_pts, [0.0056, 0.0054, 0.0050, 0.0044], "mane-gold", sides=6)
    # Wound silk/brass twist collar leading into the ball-end bead
    add_tube(body, [(0.064, 0.011, 0.090), (0.050, 0.010, 0.100)], 0.0062, "brass", sides=6)
    # Turned machined brass ball-end ring (chamfered hollow eyelet bead)
    bead = [
        (-0.0055, 0.0048),
        (-0.0055, 0.0115),
        (-0.0025, 0.0135),
        (0.0025, 0.0135),
        (0.0055, 0.0115),
        (0.0055, 0.0048),
        (-0.0055, 0.0048),
    ]
    lathe(body, bead, "brass", placed((0, 0, 0), (0.041, 0.010, 0.106)), sides=12)

    # 4. Crimson velvet bow wrapping the left side (-X) of the coil bundle: cuff, knot, twin bow loops & tails!
    tie_pts = []
    for i in range(13):
        a = 2.0 * math.pi * i / 12
        tie_pts.append((-0.064 + 0.019 * math.cos(a), 0.021 + 0.014 * math.sin(a), 0.0))
    add_tube(body, tie_pts, 0.0044, "ribbon", sides=5)
    # Sculpted bow knot on top-left of the cuff
    lathe(body, [(-0.007, 0.0), (-0.007, 0.009), (0.0, 0.012), (0.007, 0.009), (0.007, 0.0)], "ribbon", placed((0, 0, 90), (-0.078, 0.031, 0.0)), sides=6)
    # Twin sculpted bow loops arching up-left and down-left from the knot!
    for sz in (-1, 1):
        loop = [
            (-0.078, 0.031, 0.000),
            (-0.088, 0.044, sz * 0.018),
            (-0.104, 0.040, sz * 0.032),
            (-0.108, 0.025, sz * 0.024),
            (-0.090, 0.024, sz * 0.010),
            (-0.078, 0.030, 0.000),
        ]
        add_tube(body, loop, 0.0046, "ribbon", sides=5)
    # Two flat tapered ribbon tails draping cleanly from the bow down to y = 0.004
    for sz in (-1, 1):
        tail = [
            (0.000, 0.000),
            (-0.008, sz * 0.008),
            (-0.028, sz * 0.032),
            (-0.042, sz * 0.048),
            (-0.032, sz * 0.046),
            (-0.028, sz * 0.054),
            (-0.016, sz * 0.026),
        ]
        plate(body, tail, "ribbon", placed((0, 0, 18), (-0.078, 0.024, 0.0)), thick=0.0030, lift=0.0)

    # 5. Small folded cream luthier tag resting tucked beside the bow on y = 0.002
    tag = [(-0.042, -0.046), (-0.010, -0.056), (-0.002, -0.034), (-0.034, -0.024)]
    plate(body, tag, "card", thick=0.0025, lift=0.002)

    return body


def main() -> None:
    args = arguments("Build the Mayor's golden mane string prop (object/mane-string).")
    empty_scene()
    obj = build().finish("mane-string")
    low = min(v.co.z for v in obj.data.vertices)
    if low < 0.0:
        for v in obj.data.vertices:
            v.co.z -= low
    anchor("anchor_grip", (0.0, 0.018, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.24)
        # Elevated 3/4 view so the golden coils, brass ball-end, crimson bow & tag read clearly.
        cam = camera("above", Vector((0.0, -0.34, 0.36)), Vector((0.0, 0.0, 0.018)), ortho=0.28)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
