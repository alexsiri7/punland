"""The disguise, object/cap-and-glasses (#484): Paws's dusk slate-blue 8-panel newsboy cap with
darker curved peak, stitched band and sign-gold crown button, plus the thick round disguise glasses
pushed up onto its front resting on the peak's edge, with tinted lenses and swept temple arms.
<= 2,000 tris, origin at the middle of its resting base (y = 0), glTF axes (+Y up, +Z front),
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

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import camera, ground, render, stage, turnaround

# Matches protagonist.py DISGUISE palette, with subtle contrast & glass lenses
COLOURS = {
    "cap": "#3E5876",         # Dusk slate-blue newsboy cap crown
    "cap-seam": "#314761",    # Subtle panel piping & stitched headband
    "cap-peak": "#2B3D52",    # Darker curved front visor peak
    "cap-button": "#E3C58A",  # STYLE.md Sign gold crown button & glasses hinges
    "frames": "#262834",      # Thick round dark disguise frames (readable against dark UI)
    "glint": "#E8F0F8",       # Specular highlight strip on lenses
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_oval(
    body: Body,
    rings_spec: list[tuple[float, float, float, float]],
    part: str,
    sides: int = 16,
    cap_bottom: bool = True,
    cap_top: bool = True,
) -> None:
    """Revolves an oval profile `(y, rx, rz, cz)` around the vertical axis with crisp flat facets."""
    bm = body.bm
    slot = _slot(body, part)
    rings = []
    for y, rx, rz, cz in rings_spec:
        if rx <= 1e-6 and rz <= 1e-6:
            rings.append([bm.verts.new(blender((0.0, y, cz)))])
        else:
            rings.append([
                bm.verts.new(blender((rx * math.sin(2 * math.pi * k / sides), y, cz + rz * math.cos(2 * math.pi * k / sides))))
                for k in range(sides)
            ])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        n = max(len(r0), len(r1))
        for k in range(n):
            j = (k + 1) % n
            if len(r0) == 1:
                faces.append(bm.faces.new((r0[0], r1[j], r1[k])))
            elif len(r1) == 1:
                faces.append(bm.faces.new((r0[k], r0[j], r1[0])))
            else:
                faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_bottom and len(rings[0]) > 1:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_top and len(rings[-1]) > 1:
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_tube(body: Body, pts: list[Point], r: float, part: str, sides: int = 6) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bpts = [blender(p) for p in pts]
    rings = []
    prev_u: Vector | None = None
    for i, p in enumerate(bpts):
        t = (bpts[min(i + 1, len(bpts) - 1)] - bpts[max(i - 1, 0)]).normalized()
        if prev_u is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            u = u.normalized() if u.length > 1e-5 else t.cross(Vector((0, 0, 1))).normalized()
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
        f.smooth = False


def build_cap(body: Body) -> None:
    """8-panel faceted newsboy cap resting cleanly on y = 0, facing +Z."""
    # 1. Lower stitched headband rim (resting cleanly on y = 0)
    add_lathe_oval(
        body,
        [
            (0.000, 0.114, 0.124, -0.012),
            (0.022, 0.118, 0.128, -0.012),
        ],
        "cap-seam",
        sides=16,
    )
    # 2. Puffed domed newsboy crown overhanging forward slightly toward the peak
    add_lathe_oval(
        body,
        [
            (0.018, 0.118, 0.128, -0.012),
            (0.044, 0.140, 0.152, 0.004),
            (0.072, 0.144, 0.154, 0.010),
            (0.098, 0.124, 0.132, 0.004),
            (0.114, 0.078, 0.084, -0.002),
            (0.120, 0.000, 0.000, -0.004),
        ],
        "cap",
        sides=16,
        cap_bottom=False,
    )
    # 3. Eight subtle radiating seam ridges from the crown button down the panels
    for k in range(8):
        a = 2 * math.pi * k / 8
        pts = [
            (0.012 * math.sin(a), 0.120, -0.004 + 0.012 * math.cos(a)),
            (0.080 * math.sin(a), 0.114, -0.002 + 0.086 * math.cos(a)),
            (0.126 * math.sin(a), 0.097, 0.004 + 0.134 * math.cos(a)),
            (0.145 * math.sin(a), 0.072, 0.010 + 0.155 * math.cos(a)),
            (0.140 * math.sin(a), 0.044, 0.004 + 0.152 * math.cos(a)),
        ]
        add_tube(body, pts, 0.0024, "cap-seam", sides=4)

    # 4. Faceted octagonal sign-gold button perched on the crown apex
    add_lathe_oval(
        body,
        [
            (0.117, 0.014, 0.014, -0.004),
            (0.123, 0.016, 0.016, -0.004),
            (0.129, 0.012, 0.012, -0.004),
            (0.131, 0.000, 0.000, -0.004),
        ],
        "cap-button",
        sides=8,
    )

    # 5. Curved dark-slate front peak / visor dipping gracefully toward +Z
    bm = body.bm
    slot_p = _slot(body, "cap-peak")
    n_arc = 10
    n_rad = 3
    top_grid, bot_grid = [], []
    for ir in range(n_rad + 1):
        fr = ir / n_rad  # 0 at headband, 1 at peak outer edge
        tr, br = [], []
        for ia in range(n_arc + 1):
            ang = -math.pi * 0.44 + math.pi * 0.88 * ia / n_arc
            ca, sa = math.cos(ang), math.sin(ang)
            r_in_x, r_in_z = 0.112, 0.118
            # Peak projects furthest at centre front (+Z), tapering cleanly into the sides
            reach = 0.086 * (ca ** 0.75)
            x = (r_in_x + reach * fr * 0.18) * sa
            z = -0.012 + (r_in_z * ca) + reach * fr
            # Slight authentic curved arch across the brim + gentle forward dip
            y = 0.020 - 0.014 * fr + 0.007 * (ca * ca) * fr
            thick = 0.0085 - 0.0030 * fr
            tr.append(bm.verts.new(blender((x, y, z))))
            br.append(bm.verts.new(blender((x, max(0.001, y - thick), z))))
        top_grid.append(tr)
        bot_grid.append(br)
    faces = []
    for ir in range(n_rad):
        for ia in range(n_arc):
            faces.append(bm.faces.new((top_grid[ir][ia], top_grid[ir][ia + 1], top_grid[ir + 1][ia + 1], top_grid[ir + 1][ia])))
            faces.append(bm.faces.new((bot_grid[ir][ia + 1], bot_grid[ir][ia], bot_grid[ir + 1][ia], bot_grid[ir + 1][ia + 1])))
    for ia in range(n_arc):
        faces.append(bm.faces.new((top_grid[n_rad][ia], top_grid[n_rad][ia + 1], bot_grid[n_rad][ia + 1], bot_grid[n_rad][ia])))
        faces.append(bm.faces.new((top_grid[0][ia + 1], top_grid[0][ia], bot_grid[0][ia], bot_grid[0][ia + 1])))
    for ir in range(n_rad):
        faces.append(bm.faces.new((top_grid[ir][0], top_grid[ir + 1][0], bot_grid[ir + 1][0], bot_grid[ir][0])))
        faces.append(bm.faces.new((top_grid[ir + 1][n_arc], top_grid[ir][n_arc], bot_grid[ir][n_arc], bot_grid[ir + 1][n_arc])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot_p
        f.smooth = False


def build_glasses(body: Body) -> None:
    """Round thick-rimmed disguise glasses perched jauntily on the front of the cap's crown & peak."""
    ey, ez = 0.062, 0.156
    outer, inner, depth = 0.036, 0.0265, 0.0095
    tilt_x = math.radians(-22.0)  # tilted back slightly to hug the sloping cap brow
    ct, st = math.cos(tilt_x), math.sin(tilt_x)

    for side in (-1, 1):
        cx = side * 0.048
        yaw = math.radians(side * 16.0)
        cy, sy = math.cos(yaw), math.sin(yaw)

        def rim(u: float, v: float, w: float, _cx: float = cx, _cy: float = cy, _sy: float = sy) -> Point:
            # First tilt local (v, w) back by tilt_x, then yaw outward around the cap brow
            v1 = v * ct - w * st
            w1 = v * st + w * ct
            return (_cx + u * _cy + w1 * _sy, ey + v1, ez - u * _sy + w1 * _cy)

        # Round faceted thick rim (12 segments)
        n = 12
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            body.hull(
                [rim(r * math.cos(a), r * math.sin(a), w) for a in (a0, a1) for r in (inner, outer) for w in (0.0, depth)],
                "frames",
            )

        # Semi-transparent tinted glass lens + diagonal specular glint strip
        bm = body.bm
        slot_lens = _slot(body, "lens")
        lf = [bm.verts.new(blender(rim(inner * 1.02 * math.cos(2 * math.pi * k / n), inner * 1.02 * math.sin(2 * math.pi * k / n), depth * 0.58))) for k in range(n)]
        lb = [bm.verts.new(blender(rim(inner * 1.02 * math.cos(2 * math.pi * k / n), inner * 1.02 * math.sin(2 * math.pi * k / n), depth * 0.42))) for k in range(n)]
        f1 = bm.faces.new(lf)
        f2 = bm.faces.new(list(reversed(lb)))
        bmesh.ops.recalc_face_normals(bm, faces=[f1, f2])
        for f in (f1, f2):
            f.material_index = slot_lens
            f.smooth = False
        # Crisp diagonal specular glint strip across upper-left of each lens
        glint_pts = [
            rim(-0.014, 0.015, depth * 0.70),
            rim(-0.006, 0.018, depth * 0.70),
            rim(0.012, -0.008, depth * 0.70),
            rim(0.004, -0.011, depth * 0.70),
        ]
        body.plate(glint_pts, "glint", (0, 0, 1))

        # Gold hinge pin on outer rim shoulder
        body.hull(
            [rim(side * (outer + du), 0.004 + dv, depth * 0.5 + dw) for du in (-0.002, 0.007) for dv in (-0.004, 0.004) for dw in (-0.004, 0.004)],
            "cap-button",
        )

        # Swept temple arm hugging the side of the cap crown cleanly
        h_pt = rim(side * (outer + 0.005), 0.004, depth * 0.35)
        arm_pts = [
            h_pt,
            (side * 0.132, 0.056, 0.105),
            (side * 0.146, 0.048, 0.025),
            (side * 0.136, 0.036, -0.055),
            (side * 0.114, 0.024, -0.102),
        ]
        add_tube(body, arm_pts, 0.0042, "frames", sides=5)

    # Arched keyhole nose bridge joining both round rims
    bridge_pts = [
        (-0.015, ey + 0.008, ez + 0.006),
        (-0.007, ey + 0.014, ez + 0.009),
        (0.007, ey + 0.014, ez + 0.009),
        (0.015, ey + 0.008, ez + 0.006),
    ]
    add_tube(body, bridge_pts, 0.0045, "frames", sides=5)


def build() -> Body:
    mats = {part: material(part, colour) for part, colour in COLOURS.items()}
    mats["lens"] = material("lens", "#92B4C8", alpha=0.28)
    body = Body(mats)
    build_cap(body)
    build_glasses(body)
    return body


def main() -> None:
    args = arguments("Build the disguise prop, object/cap-and-glasses: Paws's newsboy cap and round glasses.")
    empty_scene()
    obj = build().finish("cap-and-glasses")
    min_z_bl = min(v.co.z for v in obj.data.vertices)
    if abs(min_z_bl) > 1e-4:
        for v in obj.data.vertices:
            v.co.z -= min_z_bl
        obj.data.update()
    anchor("anchor_grip", (0.0, 0.060, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.36)
        cam = camera("above", Vector((0.0, -0.45, 0.45)), Vector((0.0, 0.0, 0.05)), ortho=0.40)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
