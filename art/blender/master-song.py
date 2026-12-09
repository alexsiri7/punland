"""The Song Master's song scroll prop, object/master-song (items.json: master-song).
An ornate rolled parchment musical manuscript with a peeking uncurled staff edge, spiral-wound
scroll ends, dark-mahogany wooden dowels with stepped gilded finials, and a crimson satin ribbon
tied with a scalloped wax seal and flowing swallowtail ribbon tails.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z
front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/master-song.py -- \\
        --out frontend/public/models/objects/master-song.glb \\
        [--previews docs/screenshots/blender/master-song]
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
from lib.preview import camera, ground, render, stage, turnaround

# STYLE.md indie-dusk palette
COLOURS = {
    "parchment": "#EFE2C4",
    "parchment-inner": "#D4BF96",
    "wood": "#4A2E1E",
    "gilt": "#E3C58A",
    "gilt-deep": "#C99A54",
    "ribbon": "#9E2A2B",
    "seal": "#C8483B",
    "ink": "#2A1C1A",
    "staff": "#8E8B98",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_x_lathe(
    body: Body,
    cy: float,
    cz: float,
    prof: list[tuple[float, float]],
    part: str,
    sides: int = 16,
    cap_left: bool = True,
    cap_right: bool = True,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    rings = [
        [
            bm.verts.new(
                blender((x, cy + r * math.cos(2 * math.pi * k / sides), cz + r * math.sin(2 * math.pi * k / sides)))
            )
            for k in range(sides)
        ]
        for x, r in prof
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_left:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_right:
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_curved_ribbon(
    body: Body,
    x0: float,
    x1: float,
    profile_yz: list[tuple[float, float]],
    thick: float,
    part: str,
    swallowtail: bool = False,
) -> None:
    """Extruded curved strip running along a (y, z) profile with width [x0, x1]."""
    bm = body.bm
    slot = _slot(body, part)
    ht = thick * 0.5
    top_l, top_r, bot_l, bot_r = [], [], [], []
    n = len(profile_yz)
    for i, (y, z) in enumerate(profile_yz):
        dy = profile_yz[min(i + 1, n - 1)][0] - profile_yz[max(i - 1, 0)][0]
        dz = profile_yz[min(i + 1, n - 1)][1] - profile_yz[max(i - 1, 0)][1]
        ln = math.hypot(dy, dz) or 1.0
        ny, nz = dz / ln, -dy / ln
        if ny < 0:
            ny, nz = -ny, -nz
        top_l.append(bm.verts.new(blender((x0, y + ny * ht, z + nz * ht))))
        top_r.append(bm.verts.new(blender((x1, y + ny * ht, z + nz * ht))))
        bot_l.append(bm.verts.new(blender((x0, y - ny * ht, z - nz * ht))))
        bot_r.append(bm.verts.new(blender((x1, y - ny * ht, z - nz * ht))))

    faces = []
    for i in range(n - 1):
        faces.append(bm.faces.new((top_l[i], top_r[i], top_r[i + 1], top_l[i + 1])))
        faces.append(bm.faces.new((bot_r[i], bot_l[i], bot_l[i + 1], bot_r[i + 1])))
        faces.append(bm.faces.new((bot_l[i], top_l[i], top_l[i + 1], bot_l[i + 1])))
        faces.append(bm.faces.new((top_r[i], bot_r[i], bot_r[i + 1], top_r[i + 1])))
    faces.append(bm.faces.new((bot_l[0], bot_r[0], top_r[0], top_l[0])))

    if swallowtail:
        ym, zm = profile_yz[-1]
        y_prev, z_prev = profile_yz[-2]
        # Notch pulled back slightly toward previous point
        yn = ym * 0.65 + y_prev * 0.35
        zn = zm * 0.65 + z_prev * 0.35
        xm = 0.5 * (x0 + x1)
        nt = bm.verts.new(blender((xm, yn + ht, zn)))
        nb = bm.verts.new(blender((xm, yn - ht, zn)))
        # Extend tips forward
        ye = ym + (ym - y_prev) * 0.55
        ze = zm + (zm - z_prev) * 0.55
        tl_e = bm.verts.new(blender((x0, ye + ht, ze)))
        tr_e = bm.verts.new(blender((x1, ye + ht, ze)))
        bl_e = bm.verts.new(blender((x0, ye - ht, ze)))
        br_e = bm.verts.new(blender((x1, ye - ht, ze)))
        faces.extend([
            bm.faces.new((top_l[-1], nt, tl_e)),
            bm.faces.new((top_r[-1], tr_e, nt)),
            bm.faces.new((top_l[-1], top_r[-1], nt)),
            bm.faces.new((bot_l[-1], bl_e, nb)),
            bm.faces.new((bot_r[-1], nb, br_e)),
            bm.faces.new((bot_r[-1], bot_l[-1], nb)),
            bm.faces.new((bot_l[-1], top_l[-1], tl_e, bl_e)),
            bm.faces.new((top_r[-1], bot_r[-1], br_e, tr_e)),
            bm.faces.new((tl_e, nt, nb, bl_e)),
            bm.faces.new((nt, tr_e, br_e, nb)),
        ])
    else:
        faces.append(bm.faces.new((top_l[-1], top_r[-1], bot_r[-1], bot_l[-1])))

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_seal_medallion(body: Body, cx: float, cy: float, cz: float) -> None:
    """Scalloped crimson wax seal angled slightly forward on top-front of the ribbon with a gold star."""
    bm = body.bm
    tilt = math.radians(-38.0)
    ct, st = math.cos(tilt), math.sin(tilt)

    def xf(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        # Local +Y is normal out of the seal; rotate about X toward +Z
        ry = ly * ct - lz * st
        rz = ly * st + lz * ct
        return (cx + lx, cy + ry, cz + rz)

    def disc_local(y0: float, y1: float, r0: float, r1: float, part: str, sides: int = 16, wavy: float = 0.0) -> None:
        slot = _slot(body, part)
        bot, top = [], []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            w = 1.0 + wavy * math.sin(a * 6.0)
            bot.append(bm.verts.new(blender(xf(r0 * w * math.cos(a), y0, r0 * w * math.sin(a)))))
            top.append(bm.verts.new(blender(xf(r1 * w * math.cos(a), y1, r1 * w * math.sin(a)))))
        faces = [bm.faces.new((bot[k], bot[(k + 1) % sides], top[(k + 1) % sides], top[k])) for k in range(sides)]
        faces.append(bm.faces.new(list(reversed(bot))))
        faces.append(bm.faces.new(top))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.material_index = slot
            f.smooth = False

    disc_local(0.0, 0.0055, 0.0195, 0.0175, "seal", sides=16, wavy=0.08)
    disc_local(0.0052, 0.0074, 0.0130, 0.0120, "ribbon", sides=14)
    # 5-point gold star embossed in the seal centre
    slot_g = _slot(body, "gilt")
    bot_s, top_s = [], []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        r = 0.0095 if k % 2 == 0 else 0.0042
        bot_s.append(bm.verts.new(blender(xf(r * math.cos(a), 0.0070, r * math.sin(a)))))
        top_s.append(bm.verts.new(blender(xf(r * math.cos(a), 0.0090, r * math.sin(a)))))
    faces = [bm.faces.new(top_s), bm.faces.new(list(reversed(bot_s)))]
    for k in range(10):
        j = (k + 1) % 10
        faces.append(bm.faces.new((bot_s[k], bot_s[j], top_s[j], top_s[k])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot_g
        f.smooth = False


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    cy = 0.032
    # 1. Main rolled parchment scroll body (chamfered end lips, resting cleanly on y = 0)
    add_x_lathe(
        body,
        cy,
        0.0,
        [(-0.126, 0.0295), (-0.120, 0.0320), (0.120, 0.0320), (0.126, 0.0295)],
        "parchment",
        sides=16,
    )
    # Concentric stepped parchment spiral layers visible at both open scroll ends
    for sgn in (-1, 1):
        x_in, x_out = (0.125, 0.130) if sgn > 0 else (-0.130, -0.125)
        add_x_lathe(body, cy, 0.0, [(x_in, 0.0255), (x_out, 0.0255)], "parchment-inner", sides=14)
        x_in2, x_out2 = (0.129, 0.133) if sgn > 0 else (-0.133, -0.129)
        add_x_lathe(body, cy, 0.0, [(x_in2, 0.0200), (x_out2, 0.0200)], "parchment", sides=12)
        x_in3, x_out3 = (0.132, 0.135) if sgn > 0 else (-0.135, -0.132)
        add_x_lathe(body, cy, 0.0, [(x_in3, 0.0150), (x_out3, 0.0150)], "parchment-inner", sides=10)

    # 2. Turned mahogany scroll dowels & stepped gilded acorn finials on both ends
    for sgn in (-1, 1):
        wood_pts = [(sgn * x, r) for x, r in ((0.130, 0.0105), (0.146, 0.0105), (0.150, 0.0135), (0.153, 0.0105))]
        gilt_pts = [
            (sgn * x, r)
            for x, r in (
                (0.152, 0.0110),
                (0.155, 0.0165),
                (0.160, 0.0165),
                (0.165, 0.0125),
                (0.171, 0.0070),
                (0.175, 0.0020),
            )
        ]
        if sgn < 0:
            wood_pts.reverse()
            gilt_pts.reverse()
        add_x_lathe(body, cy, 0.0, wood_pts, "wood", sides=10)
        add_x_lathe(body, cy, 0.0, gilt_pts, "gilt", sides=10)

    # 3. Peeking uncurled parchment apron along the lower-front (+Z) with musical staff & gilt border!
    apron_yz = [
        (0.010, 0.022),
        (0.004, 0.036),
        (0.003, 0.052),
        (0.006, 0.065),
        (0.011, 0.072),
    ]
    add_curved_ribbon(body, -0.114, 0.114, apron_yz, 0.0032, "parchment")
    # Gilt manuscript border stripe along the peeking edge
    add_curved_ribbon(body, -0.110, 0.110, [(0.0065, 0.061), (0.0102, 0.067)], 0.0016, "gilt-deep")
    # Two subtle musical staff lines + tiny note heads peeking out on either side of the ribbon
    for side in (-1.0, 1.0):
        xs0, xs1 = (0.026, 0.102) if side > 0 else (-0.102, -0.026)
        add_curved_ribbon(body, xs0, xs1, [(0.0062, 0.041), (0.0058, 0.044)], 0.0014, "staff")
        add_curved_ribbon(body, xs0, xs1, [(0.0055, 0.050), (0.0062, 0.053)], 0.0014, "staff")
        for nx in (side * 0.046, side * 0.074):
            add_curved_ribbon(body, nx - 0.004, nx + 0.004, [(0.0068, 0.044), (0.0066, 0.050)], 0.0018, "ink")

    # 4. Crimson velvet ribbon band around the centre with gilt border trims
    add_x_lathe(body, cy, 0.0, [(-0.017, 0.0345), (0.017, 0.0345)], "ribbon", sides=16)
    add_x_lathe(body, cy, 0.0, [(-0.0205, 0.0338), (-0.0168, 0.0338)], "gilt", sides=16)
    add_x_lathe(body, cy, 0.0, [(0.0168, 0.0338), (0.0205, 0.0338)], "gilt", sides=16)

    # 5. Scalloped crimson wax seal with gold star perched proudly on the top-front of the ribbon
    add_seal_medallion(body, 0.0, cy + 0.030, 0.025)

    # 6. Flowing twin swallowtail crimson ribbon tails draping forward over the parchment apron
    tail_l = [(0.028, 0.029), (0.017, 0.039), (0.011, 0.053), (0.013, 0.068), (0.010, 0.078)]
    tail_r = [(0.026, 0.029), (0.015, 0.038), (0.010, 0.051), (0.011, 0.064), (0.008, 0.072)]
    add_curved_ribbon(body, -0.016, -0.002, tail_l, 0.0024, "ribbon", swallowtail=True)
    add_curved_ribbon(body, 0.003, 0.017, tail_r, 0.0024, "ribbon", swallowtail=True)

    return body


def main() -> None:
    args = arguments("Build the Song Master's manuscript scroll prop (object/master-song).")
    empty_scene()
    obj = build().finish("master-song")
    min_z_bl = min(v.co.z for v in obj.data.vertices)
    if abs(min_z_bl) > 1e-4:
        for v in obj.data.vertices:
            v.co.z -= min_z_bl
        obj.data.update()
    anchor("anchor_grip", (0.0, 0.032, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.34)
        cam = camera("above", Vector((0.0, -0.34, 0.42)), Vector((0.0, 0.0, 0.03)), ortho=0.38)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
