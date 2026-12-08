"""The Act 3 disguise, object/incognito-glasses (#611): SuperMeow's thick square-rimmed Clark-Kent
horn-rimmed frames with bevelled outer facets, silver brow rivets and temple hinges, sculpted
saddle bridge and nose pads, semi-transparent tinted lenses with diagonal specular glints, and
ergonomically curved temple arms resting level on y = 0. <= 2,000 tris, origin at the middle of
its resting base (y = 0), glTF axes (+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/incognito-glasses.py -- \\
        --out frontend/public/models/objects/incognito-glasses.glb \\
        [--previews docs/screenshots/blender/incognito-glasses]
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

# Readable dark slate-charcoal horn-rims with bright silver-cream rivets & cool glass lenses
COLOURS = {
    "frames": "#2E303C",      # Rich dusk charcoal acetate (reads cleanly against dark UI ground)
    "frames-in": "#20222B",   # Darker inner rim bevel for depth
    "hinge": "#D8D2C6",       # Classic silver-cream horn-rim brow rivets & metal hinges
    "glint": "#E8F0F8",       # Crisp diagonal glass reflection strip
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_swept_arm(body: Body, nodes: list[tuple[Point, float, float]], part: str) -> None:
    """Cleanly lofted bevelled rectangular temple arm along `nodes` = [(pt, half_h, half_w)]."""
    bm = body.bm
    slot = _slot(body, part)
    rings = []
    for i, (pt, hh, hw) in enumerate(nodes):
        p = Vector(pt)
        if i == 0:
            t = (Vector(nodes[1][0]) - p).normalized()
        elif i == len(nodes) - 1:
            t = (p - Vector(nodes[-2][0])).normalized()
        else:
            t = (Vector(nodes[i + 1][0]) - Vector(nodes[i - 1][0])).normalized()
        up = Vector((0, 1, 0))
        side = t.cross(up)
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        u_vec = side.cross(t).normalized()
        # 6-point chamfered cross-section so temple arms catch toon highlights cleanly
        profile = [
            (-hw, -hh * 0.7),
            (hw, -hh * 0.7),
            (hw, hh * 0.7),
            (hw * 0.55, hh),
            (-hw * 0.55, hh),
            (-hw, hh * 0.7),
        ]
        rings.append([bm.verts.new(blender(tuple(p + side * sx + u_vec * sy))) for sx, sy in profile])
    faces = []
    n_p = 6
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n_p):
            j = (k + 1) % n_p
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def build() -> tuple[Body, float]:
    mats = {part: material(part, colour) for part, colour in COLOURS.items()}
    mats["lens"] = material("lens", "#92B4C8", alpha=0.28)
    body = Body(mats)

    ey = 0.038   # centre of lenses so lowest rim edge rests cleanly on y = 0.0
    ez = 0.088   # front frame sits forward (+Z), temples sweep back to -Z (centred around z = 0)
    depth = 0.011
    yaw = math.radians(9.0)
    cy, sy = math.cos(yaw), math.sin(yaw)

    # Classic thick square Clark-Kent horn-rim contour in local (u outward from bridge, v up)
    outer_uv = [
        (0.044, 0.036),   # top-outer upper
        (0.039, 0.041),   # top-outer brow corner
        (-0.034, 0.041),  # top-inner brow corner
        (-0.039, 0.035),  # top-inner side
        (-0.039, -0.022), # bottom-inner side
        (-0.028, -0.038), # bottom-inner chamfer
        (0.031, -0.038),  # bottom-outer base
        (0.042, -0.024),  # bottom-outer side
    ]
    inner_uv = [
        (0.031, 0.024),
        (0.027, 0.027),
        (-0.025, 0.027),
        (-0.029, 0.023),
        (-0.029, -0.018),
        (-0.022, -0.027),
        (0.024, -0.027),
        (0.031, -0.019),
    ]

    for side in (-1, 1):
        cx = side * 0.050

        def rim(u: float, v: float, w: float, _cx: float = cx, _side: int = side) -> Point:
            return (_cx + _side * (u * cy + w * sy), ey + v, ez - u * sy + w * cy)

        # Bevelled thick square rim (8 segments with subtle front chamfer so edges catch toon light)
        n = len(outer_uv)
        for k in range(n):
            kn = (k + 1) % n
            pts = [
                rim(u, v, w)
                for u, v in (outer_uv[k], outer_uv[kn], inner_uv[kn], inner_uv[k])
                for w in (0.0, depth * 0.85)
            ] + [
                rim(u * 0.96, v * 0.96, depth)
                for u, v in (outer_uv[k], outer_uv[kn])
            ]
            body.hull(pts, "frames")

        # Semi-transparent tinted glass lens + diagonal specular reflection strip
        bm = body.bm
        slot_lens = _slot(body, "lens")
        lf = [bm.verts.new(blender(rim(u * 1.03, v * 1.03, depth * 0.60))) for u, v in inner_uv]
        lb = [bm.verts.new(blender(rim(u * 1.03, v * 1.03, depth * 0.42))) for u, v in inner_uv]
        f1 = bm.faces.new(lf)
        f2 = bm.faces.new(list(reversed(lb)))
        bmesh.ops.recalc_face_normals(bm, faces=[f1, f2])
        for f in (f1, f2):
            f.material_index = slot_lens
            f.smooth = False

        # Diagonal white-blue glass glint stripe across each lens
        glint = [
            rim(-0.016, 0.019, depth * 0.72),
            rim(-0.005, 0.021, depth * 0.72),
            rim(0.015, -0.016, depth * 0.72),
            rim(0.004, -0.018, depth * 0.72),
        ]
        body.plate(glint, "glint", (0, 0, 1))

        # Sculpted nose pad behind lower inner corner
        pad = [
            rim(-0.032, -0.004, -0.009),
            rim(-0.032, 0.010, -0.009),
            rim(-0.036, 0.008, 0.001),
            rim(-0.036, -0.006, 0.001),
            rim(-0.029, 0.002, -0.005),
        ]
        body.hull(pad, "hinge")

        # Classic horn-rim upper-outer endpiece wing + silver brow rivet pin
        wing = [
            rim(u, v, w)
            for u, v in ((0.040, 0.041), (0.052, 0.039), (0.050, 0.022), (0.042, 0.022))
            for w in (0.0, depth * 0.92)
        ]
        body.hull(wing, "frames")
        # Dual horizontal silver Clark-Kent pins on front of brow wing
        for py in (0.0345, 0.0285):
            pin = [
                rim(u, v, w)
                for u, v in ((0.041, py + 0.0018), (0.049, py + 0.0018), (0.049, py - 0.0018), (0.041, py - 0.0018))
                for w in (depth * 0.85, depth + 0.0022)
            ]
            body.hull(pin, "hinge")

        # Metal temple hinge barrel behind endpiece
        hinge_box = [
            rim(u, v, w)
            for u, v in ((0.044, 0.036), (0.051, 0.036), (0.051, 0.025), (0.044, 0.025))
            for w in (-0.008, 0.001)
        ]
        body.hull(hinge_box, "hinge")

        # Ergonomically curved temple arm sweeping back and hooking gently down to y = 0.004
        hinge_start = rim(0.048, 0.031, -0.004)
        arm_nodes: list[tuple[Point, float, float]] = [
            (hinge_start, 0.0062, 0.0036),
            ((side * 0.104, 0.068, 0.032), 0.0056, 0.0034),
            ((side * 0.108, 0.066, -0.024), 0.0050, 0.0032),
            ((side * 0.102, 0.062, -0.068), 0.0046, 0.0030),
            ((side * 0.094, 0.042, -0.092), 0.0046, 0.0030),
            ((side * 0.088, 0.016, -0.104), 0.0048, 0.0032),
            ((side * 0.085, 0.005, -0.108), 0.0044, 0.0030),
        ]
        add_swept_arm(body, arm_nodes, "frames")

    # Heavy Clark-Kent keyhole saddle bridge joining both square rims across the nose
    inner_z = ez + 0.037 * sy
    bridge = [
        (x, ey + v, inner_z + w)
        for x in (-0.015, 0.015)
        for v in (0.015, 0.030)
        for w in (0.0, depth * 0.92)
    ] + [
        (x, ey + 0.033, inner_z + w)
        for x in (-0.010, 0.010)
        for w in (0.001, depth * 0.96)
    ]
    body.hull(bridge, "frames")

    return body, 0.079


def main() -> None:
    args = arguments(
        "Build the Act 3 disguise prop, object/incognito-glasses: thick black square-rimmed glasses."
    )
    empty_scene()
    body, height = build()
    obj = body.finish("incognito-glasses")
    min_z_bl = min(v.co.z for v in obj.data.vertices)
    if abs(min_z_bl) > 1e-4:
        for v in obj.data.vertices:
            v.co.z -= min_z_bl
        obj.data.update()
    anchor("anchor_grip", (0.0, height * 0.5, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.28)
        cam = camera("above", Vector((0.0, -0.34, 0.34)), Vector((0.0, 0.0, 0.03)), ortho=0.30)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
