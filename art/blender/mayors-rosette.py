"""The Mayor's prize rosette prop, object/mayors-rosette.
A pleated prize rosette with layered crimson and gold ribbons, a domed gold centre medallion
with a star/crown emblem, and two swallow-tail hanging ribbon tails with gold trim.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip`.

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
    "pin": "#B4B0BC",           # rear metal clasp bar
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
    faces = [
        bm.faces.new(front),
        bm.faces.new(list(reversed(back))),
    ]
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
        f.smooth = (len(f.verts) == 4)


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
    """Ring of angled wedge pleats radiating around (cx, cy)."""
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
        # Alternate slight Z ripple & tone so every pleat catches the two-tone toon ramp!
        z_lift = 0.0025 if i % 2 == 0 else 0.0
        add_poly_slab(body, pts, z_back, z_front + z_lift, part_a if i % 2 == 0 else part_b)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    cy = 0.165  # centre of the rosette medallion; ribbon tails touch y = 0 cleanly!

    # 1. Two angled swallow-tail (V-notched) crimson ribbon tails reaching down to y = 0
    for sgn, length in ((-1.0, 0.165), (1.0, 0.158)):
        ang = math.radians(sgn * 14.0)
        ca, sa = math.cos(ang), math.sin(ang)

        def rt(lx: float, ly: float) -> tuple[float, float]:
            # Origin of tail at (sgn * 0.016, cy - 0.025)
            ox = sgn * 0.016
            oy = cy - 0.025
            return (ox + lx * ca - ly * sa, oy + lx * sa + ly * ca)

        tw = 0.024
        y_end = -length + 0.025
        # Swallow-tail V-notch polygon
        tail_pts = [
            rt(-tw, 0.02),
            rt(tw, 0.02),
            rt(tw, y_end),
            rt(0.0, y_end + 0.026),
            rt(-tw, y_end),
        ]
        add_poly_slab(body, tail_pts, -0.011, -0.003, "crimson")
        # Crisp gold side trim stripe along outer edge of each ribbon tail
        stripe_x0 = tw - 0.007 if sgn > 0 else -tw + 0.002
        stripe_x1 = tw - 0.002 if sgn > 0 else -tw + 0.007
        stripe_pts = [
            rt(stripe_x0, 0.01),
            rt(stripe_x1, 0.01),
            rt(stripe_x1, y_end + 0.006),
            rt(stripe_x0, y_end + 0.006),
        ]
        add_poly_slab(body, stripe_pts, -0.0035, -0.0005, "gold")

    # 2. Solid dark felt backing disc & metal safety pin clasp on back (-Z)
    add_disc_z(body, 0.0, cy, -0.014, -0.007, 0.056, 0.056, "backing", sides=18)
    add_poly_slab(body, [(-0.036, cy - 0.004), (0.036, cy - 0.004), (0.036, cy + 0.004), (-0.036, cy + 0.004)], -0.019, -0.014, "pin")

    # 3. Outer crimson pleated ribbon tier (16 crisp fluted pleats)
    add_pleat_ring(body, 0.0, cy, 0.036, 0.078, -0.007, 0.004, 16, "crimson", "crimson-deep")

    # 4. Inner gold pleated ribbon tier (12 crisp pleats, offset in phase)
    add_pleat_ring(body, 0.0, cy, 0.024, 0.058, 0.003, 0.012, 12, "gold", "gold-deep", phase=math.pi / 12)

    # 5. Raised domed gold centre medallion + embossed 5-point prize star emblem
    add_disc_z(body, 0.0, cy, 0.011, 0.018, 0.041, 0.038, "gold-deep", sides=18)
    add_disc_z(body, 0.0, cy, 0.017, 0.024, 0.035, 0.031, "gold", sides=18)
    # 5-pointed prize star on the centre medallion
    star_pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        r = 0.022 if k % 2 == 0 else 0.010
        star_pts.append((r * math.cos(a), cy + r * math.sin(a)))
    add_poly_slab(body, star_pts, 0.023, 0.028, "gold-bright")

    return body


def main() -> None:
    args = arguments("Build the Mayor's prize rosette prop (object/mayors-rosette).")
    empty_scene()
    obj = build().finish("mayors-rosette")
    # Ensure exact y_min == 0.0 regardless of tail angle trigonometry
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
