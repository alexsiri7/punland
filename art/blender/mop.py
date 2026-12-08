"""Galvanised mop bucket with sculpted wringer and leaning mop, object/mop (bathroom chore prop).
About 1.1 m tall, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front),
flat-shaded to catch STYLE.md's hard two-tone toon ramp cleanly, with `anchor_grip` on the wooden
mop handle so Paws can hold it while mopping.

    blender -b --factory-startup --python art/blender/mop.py -- \\
        --out frontend/public/models/objects/mop.glb \\
        [--previews docs/screenshots/blender/mop]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, same

# STYLE.md indie-dusk palette
COLOURS = {
    "galv": "#8E8B98",        # galvanised steel body
    "galv-light": "#B4B0BC",  # rolled rim & raised stiffening ribs
    "galv-dark": "#5A5866",   # inner bucket shadow / foot ring / rubber grip
    "iron": "#2E3039",        # wringer clamp hardware, mop jaw & cap
    "wringer": "#C99A54",     # warm lamp-amber metal wringer basket
    "wringer-dark": "#9E7438",# wringer underside / inner bevel
    "water": "#4E787A",       # murky soapy mop water
    "suds": "#EAE6DE",        # floating soap suds bubbles
    "wood": "#9B6E43",        # turned ash mop handle & bail grip
    "brass": "#D2AE6A",       # ferrule collar & rivets
    "cotton": "#ECE4D2",      # cream mop head strands
    "cotton-wet": "#C4BBA8",  # damp lower mop strands
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_bands(
    body: Body,
    cx: float,
    cz: float,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 16,
) -> None:
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((cx, y, cz)))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender((cx + r * math.sin(2 * math.pi * k / sides), y, cz + r * math.cos(2 * math.pi * k / sides)))
                    )
                    for k in range(sides)
                ]
            )
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        slot = _slot(body, profile[idx][2])
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False


def add_chamfer_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    chamfer: float = 0.006,
    place: Place = same,
) -> None:
    """Bevelled chamfered block catching the two-tone toon ramp cleanly (zero sharp raw boxes)."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    c = min(chamfer, abs(x1 - x0) * 0.25, abs(y1 - y0) * 0.25, abs(z1 - z0) * 0.25)
    pts = [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0, y1)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0, x1)
        for y in (y0 + c, y1 - c)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0 + c, y1 - c)
        for z in (z0, z1)
    ]
    body.hull(pts, part)


def add_tube(
    body: Body,
    pts: Sequence[Point],
    radii: float | Sequence[float],
    part: str,
    *,
    sides: int = 6,
) -> None:
    """Flat-shaded swept tube along `pts`."""
    bm = body.bm
    slot = _slot(body, part)
    bpts = [blender(p) for p in pts]
    rlist = [radii] * len(bpts) if isinstance(radii, (int, float)) else list(radii)
    rings = []
    prev_u = None
    for i, p in enumerate(bpts):
        if i == 0:
            t = (bpts[1] - bpts[0]).normalized()
        elif i == len(bpts) - 1:
            t = (bpts[-1] - bpts[-2]).normalized()
        else:
            t = (bpts[i + 1] - bpts[i - 1]).normalized()
        if prev_u is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(ref).normalized()
        else:
            u = (prev_u - t * prev_u.dot(t)).normalized()
        v = t.cross(u).normalized()
        prev_u = u
        r = rlist[i]
        rings.append(
            [
                bm.verts.new(p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r)
                for k in range(sides)
            ]
        )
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

    # 1. Galvanised steel mop bucket resting cleanly on y = 0, centered at (0, 0):
    #    bevelled dark foot ring, tapered body with embossed stiffening ribs, rolled rim bead,
    #    hollow interior descending to soapy water!
    bucket_prof = [
        (0.000, 0.000, "galv-dark"),
        (0.000, 0.132, "galv-dark"),
        (0.006, 0.138, "galv-dark"),
        (0.018, 0.136, "galv"),
        (0.100, 0.148, "galv"),
        (0.106, 0.153, "galv-light"),   # lower embossed stiffening rib
        (0.112, 0.149, "galv"),
        (0.214, 0.164, "galv"),
        (0.220, 0.170, "galv-light"),   # upper embossed stiffening rib
        (0.226, 0.166, "galv"),
        (0.308, 0.179, "galv"),
        (0.318, 0.186, "galv-light"),   # rolled steel top lip bead
        (0.326, 0.184, "galv-light"),
        (0.326, 0.174, "galv-light"),
        (0.314, 0.170, "galv-dark"),
        (0.215, 0.154, "galv-dark"),
        (0.215, 0.000, "water"),
    ]
    add_lathe_bands(body, 0.0, 0.0, bucket_prof, sides=16)

    # Soapy teal-grey mop water surface + a few floating white soap suds clusters!
    add_lathe_bands(body, 0.0, 0.0, [(0.217, 0.153, "water"), (0.218, 0.0, "water")], sides=14)
    for sx, sz, sr in (
        (-0.075, 0.065, 0.018),
        (-0.052, 0.088, 0.014),
        (0.086, -0.042, 0.016),
        (0.068, -0.068, 0.012),
        (-0.020, 0.095, 0.013),
    ):
        body.hull(
            [
                (sx + sr, 0.218, sz),
                (sx - sr, 0.218, sz),
                (sx, 0.218, sz + sr),
                (sx, 0.218, sz - sr),
                (sx, 0.218 + sr * 0.72, sz),
            ],
            "suds",
        )

    # Side riveted bail ears + arched wire bail handle resting forward over the front rim.
    for sgn in (-1.0, 1.0):
        add_chamfer_box(body, (sgn * 0.176, 0.278, -0.020), (sgn * 0.194, 0.320, 0.020), "galv-dark", chamfer=0.005)
        add_chamfer_box(body, (sgn * 0.190, 0.292, -0.008), (sgn * 0.199, 0.308, 0.008), "brass", chamfer=0.002)
    bail_pts = []
    for i in range(11):
        a = math.pi * i / 10
        bail_pts.append((0.188 * math.cos(a), 0.298 - 0.132 * math.sin(a), 0.174 * math.sin(a) + 0.018))
    add_tube(body, bail_pts, 0.0055, "iron", sides=6)
    # Turned chamfered wooden bail grip at centre front.
    add_tube(
        body,
        [(-0.046, 0.168, 0.188), (-0.036, 0.167, 0.190), (0.036, 0.167, 0.190), (0.046, 0.168, 0.188)],
        [0.008, 0.0125, 0.0125, 0.008],
        "wood",
        sides=7,
    )

    # 2. Sculpted tapered metal wringer hopper mounted on the rear-left bucket rim (x < 0, z < 0):
    #    NO raw sharp cubes — chamfered flared hopper, recessed press cavity, angled press paddle!
    body.hull(
        [
            # Narrower tapered bottom straddling rim
            (-0.164, 0.282, -0.162),
            (-0.028, 0.282, -0.162),
            (-0.028, 0.282, -0.062),
            (-0.164, 0.282, -0.062),
            # Wider flared top lip of wringer hopper
            (-0.178, 0.432, -0.178),
            (-0.014, 0.432, -0.178),
            (-0.014, 0.432, -0.046),
            (-0.178, 0.432, -0.046),
        ],
        "wringer",
    )
    # Rolled top flange collar around the wringer mouth
    add_chamfer_box(body, (-0.182, 0.424, -0.182), (-0.010, 0.440, -0.042), "wringer-dark", chamfer=0.004)
    # Recessed dark inner press well & angled metal squeeze plate
    add_chamfer_box(body, (-0.160, 0.320, -0.160), (-0.032, 0.442, -0.062), "galv-dark", chamfer=0.004)
    p_plate = placed(turn=(-14, 0, 0), move=(-0.096, 0.390, -0.132))
    add_chamfer_box(body, (-0.056, -0.042, -0.008), (0.056, 0.042, 0.008), "galv-light", chamfer=0.003, place=p_plate)
    # Vertical stamped drainage slot ribs on front face of wringer
    for k in range(3):
        sx = -0.146 + k * 0.042
        add_chamfer_box(body, (sx, 0.312, -0.050), (sx + 0.014, 0.405, -0.041), "iron", chamfer=0.002)
    # Chamfered rim clamp jaws & pivot boss
    add_chamfer_box(body, (-0.186, 0.270, -0.134), (-0.166, 0.344, -0.088), "iron", chamfer=0.004)
    add_chamfer_box(body, (-0.030, 0.270, -0.184), (-0.004, 0.344, -0.148), "iron", chamfer=0.004)
    add_chamfer_box(body, (-0.194, 0.376, -0.128), (-0.166, 0.412, -0.092), "iron", chamfer=0.005)
    # Curved squeeze lever arm with dark chamfered grip sleeve
    add_tube(
        body,
        [(-0.178, 0.394, -0.110), (-0.236, 0.472, -0.096), (-0.268, 0.562, -0.084)],
        [0.009, 0.009, 0.009],
        "iron",
        sides=6,
    )
    add_tube(
        body,
        [(-0.238, 0.476, -0.095), (-0.272, 0.574, -0.083)],
        [0.014, 0.015],
        "galv-dark",
        sides=7,
    )

    # 3. Leaning mop resting naturally in the bucket (top cap at ~1.10 m tall):
    #    wooden ash handle, hanging eyelet cap, brass ferrule, bolted iron clamp jaw,
    #    and organic cascading cotton mop strands plunging down into the bucket!
    p_head = Vector((0.045, 0.365, 0.038))
    p_top = Vector((0.135, 1.095, -0.005))
    axis = (p_top - p_head).normalized()

    p_ferrule = p_head + axis * 0.056
    p_cap_lo = p_top - axis * 0.062
    add_tube(body, [tuple(p_head), tuple(p_ferrule)], [0.020, 0.0185], "brass", sides=8)
    add_tube(body, [tuple(p_ferrule), tuple(p_cap_lo)], [0.0155, 0.0155], "wood", sides=8)
    add_tube(body, [tuple(p_cap_lo), tuple(p_top)], [0.018, 0.016], "iron", sides=8)
    # Hanging ring loop at the top end of the mop handle!
    ring_c = p_top + axis * 0.014
    loop_pts = [
        tuple(ring_c + Vector((0.014 * math.cos(a), 0.014 * math.sin(a), 0.0)))
        for a in [2 * math.pi * k / 7 for k in range(8)]
    ]
    add_tube(body, loop_pts, 0.0038, "iron", sides=5)

    # Sculpted dark iron mop-head jaw collar + brass wingbolt accent
    p_jaw_bot = p_head - axis * 0.044
    add_tube(body, [tuple(p_jaw_bot), tuple(p_head + axis * 0.010)], [0.036, 0.022], "iron", sides=8)
    add_chamfer_box(
        body,
        (p_head.x + 0.018, p_head.y - 0.026, p_head.z - 0.010),
        (p_head.x + 0.036, p_head.y - 0.006, p_head.z + 0.010),
        "brass",
        chamfer=0.003,
    )

    # Organic cascading cotton mop strands bursting from the jaw and draping down INTO the bucket
    # (kept cleanly within the bucket inner radius ~0.145 m so zero strands clip through the steel wall!).
    cx_m, cy_m, cz_m = p_jaw_bot.x, p_jaw_bot.y, p_jaw_bot.z
    strand_specs = [
        (0.0,   0.072, 0.214, "cotton"),
        (36.0,  0.078, 0.205, "cotton-wet"),
        (72.0,  0.082, 0.216, "cotton"),
        (108.0, 0.076, 0.208, "cotton-wet"),
        (144.0, 0.088, 0.212, "cotton"),
        (180.0, 0.095, 0.218, "cotton-wet"),
        (216.0, 0.092, 0.210, "cotton"),
        (252.0, 0.084, 0.206, "cotton-wet"),
        (288.0, 0.086, 0.216, "cotton"),
        (324.0, 0.078, 0.210, "cotton-wet"),
    ]
    for deg, rad, y_end, tone in strand_specs:
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        # Keep every strand well inside the bucket wall (clamp radial reach from bucket centre).
        pts = []
        for frac, y_pos, r_mul in (
            (0.0, cy_m + 0.024, 0.22),
            (0.35, cy_m + 0.008, 0.72),
            (0.70, (cy_m + y_end) * 0.52, 1.00),
            (1.0, y_end, 0.86),
        ):
            px = cx_m + rad * r_mul * ca
            pz = cz_m + rad * r_mul * sa
            dist = math.hypot(px, pz)
            max_r = 0.140 if y_pos < 0.315 else 0.165
            if dist > max_r:
                scale = max_r / dist
                px *= scale
                pz *= scale
            pts.append((px, y_pos, pz))
        add_tube(body, pts, [0.017, 0.020, 0.017, 0.011], tone, sides=5)

    # Full fluffy cotton mop crown collar directly under the metal jaw.
    add_lathe_bands(
        body,
        cx_m,
        cz_m,
        [
            (cy_m - 0.018, 0.064, "cotton-wet"),
            (cy_m + 0.014, 0.074, "cotton"),
            (cy_m + 0.044, 0.052, "cotton"),
            (cy_m + 0.058, 0.024, "cotton"),
        ],
        sides=10,
    )

    return body


def main() -> None:
    args = arguments("Build the galvanised mop and bucket prop (object/mop).")
    empty_scene()
    obj = build().finish("mop")
    # Grip positioned comfortably along the upper-middle of the leaning wooden handle.
    anchor("anchor_grip", (0.095, 0.740, 0.015), roll=-7.0)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"mop: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground(size=8.0)
        turnaround(obj, folder, 1.18)
        centre = blender((0.0, 0.52, 0.0))
        cam = camera("above", centre + blender((0.0, 2.2, 3.0)), centre, ortho=1.28)
        obj.rotation_euler = (0.0, 0.0, math.radians(-26))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
