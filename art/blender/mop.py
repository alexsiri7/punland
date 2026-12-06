"""Galvanised mop bucket with wringer and leaning mop, object/mop (bathroom chore prop).
About 1.1 m tall, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip` on the wooden mop handle so Paws can hold it while mopping.

    blender -b --factory-startup --python art/blender/mop.py -- \\
        --out frontend/public/models/objects/mop.glb \\
        [--previews docs/screenshots/blender/mop]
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

# STYLE.md indie-dusk palette
COLOURS = {
    "galv": "#8E8B98",        # galvanised steel body
    "galv-light": "#B0ACB8",  # rolled rim & raised stiffening ribs
    "galv-dark": "#605E6B",   # inner bucket shadow / base foot
    "iron": "#2E3039",        # wringer clamp hardware, mop jaw & cap
    "wringer": "#C99A54",     # warm lamp-amber metal wringer basket
    "water": "#4E787A",       # murky soapy mop water
    "wood": "#9B6E43",        # turned ash mop handle
    "brass": "#C9A86A",       # ferrule collar & rivets
    "cotton": "#E3DAC8",      # cream mop head strands
    "cotton-wet": "#BEB5A2",  # damp lower mop strands
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    profile_yr: list[tuple[float, float]],
    part: str,
    *,
    sides: int = 14,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = True,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    rings = [
        [
            bm.verts.new(
                blender((cx + r * math.cos(2 * math.pi * k / sides), y, cz + r * math.sin(2 * math.pi * k / sides)))
            )
            for k in range(sides)
        ]
        for y, r in profile_yr
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_bottom:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_top:
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = smooth and (len(f.verts) == 4)


def add_box(
    body: Body,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
    part: str,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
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


def add_tube(
    body: Body,
    pts: list[tuple[float, float, float]],
    radii: float | list[float],
    part: str,
    *,
    sides: int = 6,
    smooth: bool = True,
) -> None:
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
        f.smooth = smooth and (len(f.verts) == 4)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Galvanised steel mop bucket resting cleanly on y = 0, centered at (0, 0)
    # Recessed lower foot ring + tapered bucket wall + rolled top bead + hollow inner wall
    bucket_profile = [
        (0.000, 0.136),
        (0.018, 0.134),
        (0.110, 0.148),
        (0.215, 0.164),
        (0.305, 0.178),
        (0.320, 0.184),  # rolled top rim lip
        (0.324, 0.176),
        (0.312, 0.168),
        (0.210, 0.153),  # interior wall sloping down to water
    ]
    add_lathe(body, 0.0, 0.0, bucket_profile, "galv", sides=16, cap_bottom=True, cap_top=False, smooth=True)

    # Two embossed horizontal stiffening ribs around the galvanised exterior
    for ry, rr in ((0.105, 0.151), (0.220, 0.169)):
        add_lathe(body, 0.0, 0.0, [(ry - 0.007, rr - 0.003), (ry, rr + 0.004), (ry + 0.007, rr - 0.003)], "galv-light", sides=16, cap_bottom=False, cap_top=False)

    # Top rolled steel rim collar highlight
    add_lathe(body, 0.0, 0.0, [(0.312, 0.181), (0.322, 0.186), (0.326, 0.178)], "galv-light", sides=16, cap_bottom=False, cap_top=False)

    # Murky soapy water disc inside bucket
    add_lathe(body, 0.0, 0.0, [(0.212, 0.153), (0.215, 0.153)], "water", sides=14, cap_bottom=False, cap_top=True, smooth=False)

    # Side handle rivet ears & arched wire bail handle resting forward over the front rim
    for sgn in (-1.0, 1.0):
        add_box(body, (sgn * 0.174, 0.275, -0.022), (sgn * 0.194, 0.322, 0.022), "galv-dark")
    bail_pts = []
    for i in range(13):
        a = math.pi * i / 12
        bx = 0.188 * math.cos(a)
        by = 0.298 - 0.135 * math.sin(a)
        bz = 0.175 * math.sin(a) + 0.018
        bail_pts.append((bx, by, bz))
    add_tube(body, bail_pts, 0.006, "iron", sides=6)
    # Wooden grip sleeve at centre of bail handle
    add_tube(body, [(-0.045, 0.165, 0.190), (0.045, 0.165, 0.190)], 0.011, "wood", sides=6)

    # 2. Clamp-on wringer basket mounted on the back-left rim of the bucket (x < 0, z < 0)
    # Main tapered wringer hopper box straddling the rear-left edge
    add_box(body, (-0.175, 0.285, -0.175), (-0.015, 0.435, -0.045), "wringer")
    # Inner dark recess of the wringer press cavity
    add_box(body, (-0.155, 0.310, -0.155), (-0.035, 0.438, -0.065), "galv-dark")
    # Press plate angled inside the wringer
    add_box(body, (-0.150, 0.340, -0.145), (-0.040, 0.430, -0.125), "galv-light")
    # Side vertical drainage slot marks (dark iron ribs on front & left of wringer)
    for k in range(3):
        sx = -0.150 + k * 0.042
        add_box(body, (sx, 0.312, -0.046), (sx + 0.016, 0.405, -0.040), "iron")
    # Mounting clamp brackets gripping bucket lip
    add_box(body, (-0.185, 0.270, -0.135), (-0.168, 0.345, -0.085), "iron")
    add_box(body, (-0.025, 0.270, -0.185), (0.005, 0.345, -0.145), "iron")
    # Wringer squeeze lever arm sticking up-left with dark grip handle
    lever_base = (-0.175, 0.395, -0.110)
    lever_mid = (-0.235, 0.475, -0.095)
    lever_top = (-0.265, 0.565, -0.085)
    add_tube(body, [lever_base, lever_mid], 0.009, "iron", sides=6)
    add_tube(body, [lever_mid, lever_top], 0.014, "galv-dark", sides=6)
    # Pivot boss on wringer side
    add_box(body, (-0.192, 0.378, -0.128), (-0.165, 0.412, -0.092), "iron")

    # 3. Leaning mop resting in the bucket (top handle reaches ~1.10 m tall!)
    # Mop handle axis from head clamp (0.045, 0.375, 0.040) up to (0.135, 1.095, -0.005)
    # Head rests snugly on the rim/wringer edge so the fluffy cream mop strands read clearly!
    p_head = Vector((0.045, 0.375, 0.040))
    p_top = Vector((0.135, 1.095, -0.005))
    axis = (p_top - p_head).normalized()

    # Turned wooden mop handle
    p_ferrule = p_head + axis * 0.055
    p_cap_lo = p_top - axis * 0.055
    add_tube(body, [tuple(p_head), tuple(p_ferrule)], 0.019, "brass", sides=8)
    add_tube(body, [tuple(p_ferrule), tuple(p_cap_lo)], 0.0155, "wood", sides=8)
    add_tube(body, [tuple(p_cap_lo), tuple(p_top)], 0.018, "iron", sides=8)

    # Dark metal mop-head jaw collar right above the rim
    p_jaw_bot = p_head - axis * 0.042
    add_tube(body, [tuple(p_jaw_bot), tuple(p_head + axis * 0.012)], [0.036, 0.022], "iron", sides=8)

    # Draped cotton mop strands bursting visibly out of the jaw and hanging down into & over the rim!
    strand_specs = [
        (0.0,   0.105, 0.195, "cotton"),
        (36.0,  0.115, 0.210, "cotton-wet"),
        (72.0,  0.108, 0.195, "cotton"),
        (108.0, 0.095, 0.215, "cotton-wet"),
        (144.0, 0.088, 0.205, "cotton"),
        (180.0, 0.090, 0.220, "cotton-wet"),
        (216.0, 0.102, 0.210, "cotton"),
        (252.0, 0.110, 0.205, "cotton-wet"),
        (288.0, 0.112, 0.198, "cotton"),
        (324.0, 0.106, 0.205, "cotton-wet"),
    ]
    cx_m, cy_m, cz_m = p_jaw_bot.x, p_jaw_bot.y, p_jaw_bot.z
    for deg, rad, y_end, tone in strand_specs:
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = [
            (cx_m + 0.018 * ca, cy_m + 0.022, cz_m + 0.018 * sa),
            (cx_m + rad * 0.68 * ca, cy_m + 0.014, cz_m + rad * 0.68 * sa),
            (cx_m + rad * 1.02 * ca, (cy_m + y_end) * 0.54, cz_m + rad * 1.02 * sa),
            (cx_m + rad * 0.88 * ca, y_end, cz_m + rad * 0.88 * sa),
        ]
        add_tube(body, pts, [0.018, 0.020, 0.017, 0.012], tone, sides=5, smooth=True)

    # Prominent fluffy cream mop crown tuft right around the mop jaw so it reads immediately as a mop!
    add_lathe(
        body, cx_m, cz_m,
        [(cy_m - 0.020, 0.068), (cy_m + 0.016, 0.078), (cy_m + 0.048, 0.056), (cy_m + 0.060, 0.026)],
        "cotton", sides=10, smooth=True,
    )

    return body


def main() -> None:
    args = arguments("Build the galvanised mop and bucket prop (object/mop).")
    empty_scene()
    obj = build().finish("mop")
    # Grip positioned comfortably along the upper-middle of the leaning wooden handle
    anchor("anchor_grip", (0.095, 0.740, 0.015), roll=-7.0)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.18)


if __name__ == "__main__":
    main()
