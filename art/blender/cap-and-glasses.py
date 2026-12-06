"""The bartender's disguise prop, object/cap-and-glasses (Act 3 Claws Kent / SuperMeow gag).
A structured dusk-navy baseball cap with a curved visor, panelled crown seams, and a pair of
chunky thick black-rimmed glasses resting prominently across the brim/front so both the cap and
glasses read unmistakably at 64 px in a bag tile and when held.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip`.

    blender -b --factory-startup --python art/blender/cap-and-glasses.py -- \\
        --out frontend/public/models/objects/cap-and-glasses.glb \\
        [--previews docs/screenshots/blender/cap-and-glasses]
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
    "cap": "#3E5876",         # dusk slate-blue baseball cap crown
    "cap-visor": "#2B3D52",   # darker visor & rear strap
    "cap-trim": "#E3C58A",    # sign-gold top button & front patch emblem
    "cap-inner": "#242834",   # dark interior sweatband
    "frame": "#18191F",       # bold thick black-rimmed glasses
    "lens": "#B8D4E2",        # pale reflective glass lenses (high contrast!)
    "hinge": "#C9A86A",       # tiny brass temple hinges
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_loft(
    body: Body,
    rings: list[list[tuple[float, float, float]]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    n = len(rings[0])
    vr = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces = []
    for r0, r1 in zip(vr, vr[1:]):
        for k in range(n):
            j = (k + 1) % n
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(vr[0]))))
    if cap_end:
        faces.append(bm.faces.new(vr[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = smooth and (len(f.verts) == 4)


def add_box(
    body: Body,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
    part: str,
    *,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    pivot: tuple[float, float, float] | None = None,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    px, py, pz = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    rx, ry = math.radians(rot_x_deg), math.radians(rot_y_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)

    def xf(x: float, y: float, z: float) -> tuple[float, float, float]:
        dx, dy, dz = x - px, y - py, z - pz
        if abs(rot_x_deg) > 1e-4:
            dy, dz = dy * cx - dz * sx, dy * sx + dz * cx
        if abs(rot_y_deg) > 1e-4:
            dx, dz = dx * cy + dz * sy, -dx * sy + dz * cy
        return (px + dx, py + dy, pz + dz)

    verts = [
        bm.verts.new(blender(xf(x, y, z)))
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
    r: float,
    part: str,
    sides: int = 6,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bpts = [blender(p) for p in pts]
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
        f.smooth = (len(f.verts) == 4)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Structured baseball cap crown resting on y = 0 (shifted slightly back so overall Z spans 0 cleanly!)
    cz = -0.025
    sides = 16
    crown_levels = [
        (0.000, 0.098, 0.112),
        (0.032, 0.100, 0.114),
        (0.068, 0.094, 0.106),
        (0.102, 0.074, 0.084),
        (0.126, 0.044, 0.050),
        (0.136, 0.012, 0.014),
    ]
    crown_rings = [
        [
            (rx * math.cos(2 * math.pi * k / sides), y, cz + rz * math.sin(2 * math.pi * k / sides))
            for k in range(sides)
        ]
        for y, rx, rz in crown_levels
    ]
    add_loft(body, crown_rings, "cap", cap_start=True, cap_end=True, smooth=True)

    # Top crown squatchee button
    btn_rings = [
        [(0.014 * math.cos(2 * math.pi * k / 10), 0.134, cz + 0.014 * math.sin(2 * math.pi * k / 10)) for k in range(10)],
        [(0.013 * math.cos(2 * math.pi * k / 10), 0.144, cz + 0.013 * math.sin(2 * math.pi * k / 10)) for k in range(10)],
    ]
    add_loft(body, btn_rings, "cap-trim", cap_start=False, cap_end=True, smooth=True)

    # Rear adjuster strap buckle detail
    add_box(body, (-0.038, 0.006, cz - 0.116), (0.038, 0.024, cz - 0.108), "cap-visor")
    add_box(body, (-0.010, 0.005, cz - 0.119), (0.010, 0.025, cz - 0.114), "cap-trim")

    # 2. Curved baseball cap visor/bill extending cleanly forward (+Z) from crown front
    # Built as a gently arched, tapered slab (5 cross-sections along +Z)
    visor_rings = []
    for z_v, hw, y_mid, arch in (
        (cz + 0.095, 0.092, 0.018, 0.014),
        (cz + 0.125, 0.094, 0.015, 0.016),
        (cz + 0.160, 0.086, 0.011, 0.015),
        (cz + 0.192, 0.068, 0.007, 0.011),
        (cz + 0.210, 0.038, 0.005, 0.005),
    ):
        t = 0.009
        # 6-point cross-section (top left->mid->right, bottom right->mid->left)
        visor_rings.append([
            (-hw, max(0.002, y_mid - arch * 0.5) + t, z_v),
            (0.0, y_mid + arch + t, z_v),
            (hw, max(0.002, y_mid - arch * 0.5) + t, z_v),
            (hw, max(0.002, y_mid - arch * 0.5), z_v),
            (0.0, y_mid + arch, z_v),
            (-hw, max(0.002, y_mid - arch * 0.5), z_v),
        ])
    add_loft(body, visor_rings, "cap-visor", cap_start=True, cap_end=True, smooth=True)

    # 3. THICK BLACK-RIMMED GLASSES resting prominently across the front visor/crown!
    # Tilted slightly backward (~26 deg) leaning naturally against the cap's front crown & perched on the brim
    # so the two chunky black frames & bright pale-blue lenses read IMMEDIATELY from front and 3/4 views!
    g_piv = (0.0, 0.048, cz + 0.132)
    tilt_x = -24.0  # leans top of glasses gently back onto the cap forehead!

    # Helper to place thick frame bars & lenses in glasses-local space then tilt by tilt_x around g_piv
    def gbox(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, part: str) -> None:
        add_box(
            body,
            (g_piv[0] + x0, g_piv[1] + y0, g_piv[2] + z0),
            (g_piv[0] + x1, g_piv[1] + y1, g_piv[2] + z1),
            part,
            rot_x_deg=tilt_x,
            pivot=g_piv,
        )

    # Left & right thick rectangular black rims (chunky Buddy-Holly / Clark Kent style!)
    rim_t = 0.011
    lens_w = 0.056
    lens_h = 0.042
    gap_half = 0.014
    for sgn in (-1.0, 1.0):
        lx0 = sgn * gap_half if sgn > 0 else -(gap_half + lens_w)
        lx1 = (gap_half + lens_w) if sgn > 0 else -gap_half
        ly0 = -lens_h * 0.5
        ly1 = lens_h * 0.5
        # Top, bottom, inner, outer thick frame bars
        gbox(lx0 - rim_t * 0.5, ly1 - rim_t, -0.006, lx1 + rim_t * 0.5, ly1 + 0.002, 0.008, "frame")
        gbox(lx0 - rim_t * 0.5, ly0 - 0.002, -0.006, lx1 + rim_t * 0.5, ly0 + rim_t * 0.85, 0.008, "frame")
        gbox(lx0 - rim_t * 0.5, ly0, -0.006, lx0 + rim_t * 0.75, ly1, 0.008, "frame")
        gbox(lx1 - rim_t * 0.75, ly0, -0.006, lx1 + rim_t * 0.5, ly1, 0.008, "frame")
        # Bright pale-blue glass lens filling the thick black frame
        gbox(lx0 + 0.005, ly0 + 0.005, -0.002, lx1 - 0.005, ly1 - 0.005, 0.004, "lens")
        # Outer temple hinge lug + brass rivet pin
        ox = sgn * (gap_half + lens_w + rim_t * 0.5)
        gbox(min(ox, ox + sgn * 0.012), ly1 - 0.014, -0.007, max(ox, ox + sgn * 0.012), ly1 - 0.001, 0.007, "frame")
        gbox(min(ox + sgn * 0.002, ox + sgn * 0.008), ly1 - 0.010, 0.006, max(ox + sgn * 0.002, ox + sgn * 0.008), ly1 - 0.005, 0.010, "hinge")

    # Chunky black nose bridge connecting both rims
    gbox(-gap_half - 0.003, 0.004, -0.005, gap_half + 0.003, 0.016, 0.008, "frame")

    # Swept black temple arms hugging back along both sides of the cap crown!
    rad = math.radians(tilt_x)
    for sgn in (-1.0, 1.0):
        # Hinge world position
        hx_l = sgn * (gap_half + lens_w + rim_t * 0.7)
        hy_l = lens_h * 0.5 - 0.008
        hz_l = -0.004
        hy_w = g_piv[1] + hy_l * math.cos(rad) - hz_l * math.sin(rad)
        hz_w = g_piv[2] + hy_l * math.sin(rad) + hz_l * math.cos(rad)
        arm_pts = [
            (hx_l, hy_w, hz_w),
            (sgn * 0.104, hy_w - 0.006, cz + 0.055),
            (sgn * 0.106, hy_w - 0.012, cz - 0.025),
            (sgn * 0.095, hy_w - 0.028, cz - 0.075),
        ]
        add_tube(body, arm_pts, 0.0055, "frame", sides=6)

    return body


def main() -> None:
    args = arguments("Build the bartender's cap-and-glasses disguise prop (object/cap-and-glasses).")
    empty_scene()
    obj = build().finish("cap-and-glasses")
    anchor("anchor_grip", (0.0, 0.070, 0.010))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.28)


if __name__ == "__main__":
    main()
