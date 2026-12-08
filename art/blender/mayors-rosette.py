"""The Mayor's prize rosette prop, object/mayors-rosette.
A pleated prize rosette with layered crimson and gold fluted ribbons, a bevelled domed gold centre
medallion with an embossed 5-point star emblem, two gently waving swallow-tail hanging ribbon tails
with gold trim, and a rear felt backing with safety-pin clasp.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z
front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/mayors-rosette.py -- \\
        --out frontend/public/models/objects/mayors-rosette.glb \\
        [--previews docs/screenshots/blender/mayors-rosette]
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
    "crimson": "#C8483B",       # outer pleated ribbon & tails
    "crimson-deep": "#962D28",  # alternating pleat shade for graphic depth
    "gold": "#E8B858",          # inner gold pleats, centre dome & tail stripes
    "gold-bright": "#FFE3A0",   # embossed centre emblem highlight
    "gold-deep": "#B88432",     # medallion bezel ring
    "backing": "#2A1C1A",       # felt backing disc
    "pin": "#B4B0BC",           # rear metal safety-pin clasp
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_poly_slab(
    body: Body,
    pts_xy: list[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    n = len(pts_xy)
    back = [bm.verts.new(blender((x, y, z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in pts_xy]
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_disc_z(
    body: Body,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    r0: float,
    r1: float,
    part: str,
    sides: int = 18,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    back = [
        bm.verts.new(blender((cx + r0 * math.cos(2 * math.pi * k / sides), cy + r0 * math.sin(2 * math.pi * k / sides), z0)))
        for k in range(sides)
    ]
    front = [
        bm.verts.new(blender((cx + r1 * math.cos(2 * math.pi * k / sides), cy + r1 * math.sin(2 * math.pi * k / sides), z1)))
        for k in range(sides)
    ]
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((back[k], back[j], front[j], front[k])))
    faces.append(bm.faces.new(list(reversed(back))))
    faces.append(bm.faces.new(front))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_waving_tail(
    body: Body,
    sgn: float,
    cy: float,
    length: float,
    tw: float,
    part: str,
    stripe_part: str,
) -> None:
    """Swallow-tail ribbon with a graceful 3D S-wave drape so side and 3/4 views look soft & tactile."""
    bm = body.bm
    ang = math.radians(sgn * 14.0)
    ca, sa = math.cos(ang), math.sin(ang)
    ox = sgn * 0.016
    oy = cy - 0.025

    def rt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (ox + lx * ca - ly * sa, oy + lx * sa + ly * ca, lz)

    def wave_z(frac: float) -> float:
        # Gentle fluttering S-curve along the hanging ribbon
        return -0.007 + 0.0055 * math.sin(frac * math.pi * 1.45 + (0.0 if sgn < 0 else 0.7))

    segs = 5
    y_start = 0.02
    y_end = -length + 0.025
    y_notch = y_end + 0.026
    ht = 0.0034

    # Build ribbon body down to y_notch in `segs` curved panels
    slot = _slot(body, part)
    f_l, f_r, b_l, b_r = [], [], [], []
    for i in range(segs + 1):
        frac = i / segs
        ly = y_start + (y_notch - y_start) * frac
        zc = wave_z(frac)
        f_l.append(bm.verts.new(blender(rt(-tw, ly, zc + ht))))
        f_r.append(bm.verts.new(blender(rt(tw, ly, zc + ht))))
        b_l.append(bm.verts.new(blender(rt(-tw, ly, zc - ht))))
        b_r.append(bm.verts.new(blender(rt(tw, ly, zc - ht))))

    faces = []
    for i in range(segs):
        faces.append(bm.faces.new((f_l[i], f_r[i], f_r[i + 1], f_l[i + 1])))
        faces.append(bm.faces.new((b_r[i], b_l[i], b_l[i + 1], b_r[i + 1])))
        faces.append(bm.faces.new((b_l[i], f_l[i], f_l[i + 1], b_l[i + 1])))
        faces.append(bm.faces.new((f_r[i], b_r[i], b_r[i + 1], f_r[i + 1])))
    faces.append(bm.faces.new((b_l[0], b_r[0], f_r[0], f_l[0])))

    # Swallow-tail V-notch tips continuing the wave cleanly
    zc_n = wave_z(1.0)
    zc_e = wave_z(1.16)
    f_mid = bm.verts.new(blender(rt(0.0, y_notch, zc_n + ht)))
    b_mid = bm.verts.new(blender(rt(0.0, y_notch, zc_n - ht)))
    f_tl = bm.verts.new(blender(rt(-tw, y_end, zc_e + ht)))
    b_tl = bm.verts.new(blender(rt(-tw, y_end, zc_e - ht)))
    f_tr = bm.verts.new(blender(rt(tw, y_end, zc_e + ht)))
    b_tr = bm.verts.new(blender(rt(tw, y_end, zc_e - ht)))
    faces.extend([
        bm.faces.new((f_l[-1], f_mid, f_tl)),
        bm.faces.new((f_r[-1], f_tr, f_mid)),
        bm.faces.new((b_l[-1], b_tl, b_mid)),
        bm.faces.new((b_r[-1], b_mid, b_tr)),
        bm.faces.new((b_l[-1], f_l[-1], f_tl, b_tl)),
        bm.faces.new((f_r[-1], b_r[-1], b_tr, f_tr)),
        bm.faces.new((f_tl, f_mid, b_mid, b_tl)),
        bm.faces.new((f_mid, f_tr, b_tr, b_mid)),
    ])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False

    # Gold outer side trim stripe following the exact same 3D wave
    slot_s = _slot(body, stripe_part)
    sx0 = tw - 0.0075 if sgn > 0 else -tw + 0.0020
    sx1 = tw - 0.0020 if sgn > 0 else -tw + 0.0075
    sf_l, sf_r, sb_l, sb_r = [], [], [], []
    for i in range(segs + 2):
        frac = min(1.12, i / segs * 1.12)
        ly = y_start + (y_end + 0.006 - y_start) * (i / (segs + 1))
        zc = wave_z(frac)
        sf_l.append(bm.verts.new(blender(rt(sx0, ly, zc + ht + 0.0014))))
        sf_r.append(bm.verts.new(blender(rt(sx1, ly, zc + ht + 0.0014))))
        sb_l.append(bm.verts.new(blender(rt(sx0, ly, zc + ht - 0.0005))))
        sb_r.append(bm.verts.new(blender(rt(sx1, ly, zc + ht - 0.0005))))
    sfaces = []
    for i in range(segs + 1):
        sfaces.append(bm.faces.new((sf_l[i], sf_r[i], sf_r[i + 1], sf_l[i + 1])))
        sfaces.append(bm.faces.new((sb_l[i], sf_l[i], sf_l[i + 1], sb_l[i + 1])))
        sfaces.append(bm.faces.new((sf_r[i], sb_r[i], sb_r[i + 1], sf_r[i + 1])))
    sfaces.append(bm.faces.new((sb_l[0], sb_r[0], sf_r[0], sf_l[0])))
    sfaces.append(bm.faces.new((sf_l[-1], sf_r[-1], sb_r[-1], sb_l[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=sfaces)
    for f in sfaces:
        f.material_index = slot_s
        f.smooth = False


def add_pleat_ring(
    body: Body,
    cx: float,
    cy: float,
    r_in: float,
    r_out: float,
    z_back: float,
    z_front: float,
    count: int,
    part_a: str,
    part_b: str,
    *,
    phase: float = 0.0,
) -> None:
    step = 2 * math.pi / count
    for i in range(count):
        a0 = phase + i * step
        a_mid = a0 + step * 0.5
        a1 = a0 + step * 0.94
        pts = [
            (cx + r_in * math.cos(a0), cy + r_in * math.sin(a0)),
            (cx + r_out * 0.92 * math.cos(a0 + step * 0.08), cy + r_out * 0.92 * math.sin(a0 + step * 0.08)),
            (cx + r_out * math.cos(a_mid), cy + r_out * math.sin(a_mid)),
            (cx + r_out * 0.92 * math.cos(a1 - step * 0.08), cy + r_out * 0.92 * math.sin(a1 - step * 0.08)),
            (cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)),
        ]
        z_lift = 0.0028 if i % 2 == 0 else 0.0
        add_poly_slab(body, pts, z_back, z_front + z_lift, part_a if i % 2 == 0 else part_b)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    cy = 0.165

    # 1. Two waving swallow-tail crimson ribbon tails with gold side trim
    add_waving_tail(body, -1.0, cy, 0.165, 0.024, "crimson", "gold")
    add_waving_tail(body, 1.0, cy, 0.158, 0.024, "crimson", "gold")

    # 2. Felt backing disc & sculpted metal safety-pin clasp (hinge barrel, wire bar, catch hook)
    add_disc_z(body, 0.0, cy, -0.014, -0.007, 0.056, 0.054, "backing", sides=18)
    add_poly_slab(body, [(-0.036, cy - 0.003), (0.036, cy - 0.003), (0.036, cy + 0.003), (-0.036, cy + 0.003)], -0.021, -0.017, "pin")
    add_poly_slab(body, [(-0.038, cy - 0.007), (-0.026, cy - 0.007), (-0.026, cy + 0.007), (-0.038, cy + 0.007)], -0.023, -0.013, "pin")
    add_poly_slab(body, [(0.028, cy - 0.006), (0.038, cy - 0.006), (0.038, cy + 0.006), (0.028, cy + 0.006)], -0.022, -0.013, "pin")

    # 3. Outer crimson pleated ribbon tier (16 fluted pleats)
    add_pleat_ring(body, 0.0, cy, 0.036, 0.078, -0.007, 0.004, 16, "crimson", "crimson-deep")

    # 4. Inner gold pleated ribbon tier (12 fluted pleats)
    add_pleat_ring(body, 0.0, cy, 0.024, 0.058, 0.003, 0.012, 12, "gold", "gold-deep", phase=math.pi / 12)

    # 5. Stepped bevelled gold centre medallion + crimson inner ring + embossed 5-point star
    add_disc_z(body, 0.0, cy, 0.011, 0.019, 0.042, 0.038, "gold-deep", sides=18)
    add_disc_z(body, 0.0, cy, 0.018, 0.024, 0.036, 0.032, "gold", sides=18)
    add_disc_z(body, 0.0, cy, 0.023, 0.0255, 0.029, 0.027, "crimson-deep", sides=16)
    add_disc_z(body, 0.0, cy, 0.0245, 0.0275, 0.025, 0.023, "gold", sides=16)
    star_pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        r = 0.021 if k % 2 == 0 else 0.0095
        star_pts.append((r * math.cos(a), cy + r * math.sin(a)))
    add_poly_slab(body, star_pts, 0.0265, 0.032, "gold-bright")

    return body


def main() -> None:
    args = arguments("Build the Mayor's prize rosette prop (object/mayors-rosette).")
    empty_scene()
    obj = build().finish("mayors-rosette")
    min_z_bl = min(v.co.z for v in obj.data.vertices)
    if abs(min_z_bl) > 1e-4:
        for v in obj.data.vertices:
            v.co.z -= min_z_bl
        obj.data.update()
    anchor("anchor_grip", (0.0, 0.145, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.28)


if __name__ == "__main__":
    main()
