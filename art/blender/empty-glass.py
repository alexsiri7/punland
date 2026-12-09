"""The empty pint glass, object/empty-glass, and a tray of them, object/glass-tray (#488): Act 2's
closing-up at The Three Crows. A classic British nonic pint glass with transparent walls, heavy
luminous glass foot, flat specular highlight ribbons, amber dregs cleanly inside the bottom, and
dripping foam lacing clinging inside the walls (zero z-fighting).

The tray (`object/glass-tray`) is the round mahogany pub waitress tray with recessed walnut deck,
brass gallery rim, a soft striped pub bar cloth draped over the back lip, and three empty pints.
Built from scratch every run, <= 2,000 tris each, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip` (and `anchor_grip_front` on the tray for two-handed carrying).

    blender -b --factory-startup --python art/blender/empty-glass.py -- \\
        --out frontend/public/models/objects/empty-glass.glb \\
        [--tray frontend/public/models/objects/glass-tray.glb] \\
        [--previews docs/screenshots/blender/empty-glass]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, anchor, blender
from lib.export import empty_scene, export_glb
from lib.palette import material

OPAQUE_COLOURS = {
    "foam": "#F4EFE4",
    "foam-shade": "#DDD4C2",
    "beer": "#C9751E",
    "wood": "#5A3822",
    "wood-dark": "#321E12",
    "brass": "#D2AE6A",
    "brass-dark": "#96733B",
    "cloth": "#EDE5D5",
    "stripe-red": "#C8483B",
}

GLASS_COLOURS = {
    "glass": ("#BEDAD8", 0.21),
    "glass-base": ("#ABC9C7", 0.48),
    "glass-rim": ("#EAF5F4", 0.56),
    "bulb": ("#FFF8E6", 0.90),
}

SIDES = 14
WALL = 0.0032
FOOT = 0.015

#: Nonic British pint outside profile (y, radius), matching art/blender/pint.py.
OUTSIDE: list[tuple[float, float]] = [
    (0.000, 0.0285),
    (0.004, 0.0295),
    (0.015, 0.0305),
    (0.105, 0.0380),
    (0.118, 0.0432),
    (0.128, 0.0432),
    (0.138, 0.0400),
    (0.155, 0.0418),
    (0.158, 0.0422),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _radius(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(OUTSIDE, OUTSIDE[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return OUTSIDE[-1][1]


def add_lathe_bands(
    body: Body,
    centre: tuple[float, float, float],
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
    wobble: float = 0.0,
    phase: float = 0.0,
) -> None:
    bm = body.bm
    cx, cy, cz = centre
    rings = []
    for idx, (y, r, _) in enumerate(profile):
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((cx, cy + y, cz)))])
        else:
            ring = []
            for k in range(sides):
                t = 2 * math.pi * k / sides
                lift = wobble * math.sin(3 * t + phase + idx) if wobble else 0.0
                ring.append(bm.verts.new(blender((cx + r * math.sin(t), cy + y + lift, cz + r * math.cos(t)))))
            rings.append(ring)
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


def add_highlight_strip(
    body: Body,
    centre: tuple[float, float, float],
    stations: Sequence[tuple[float, float, float]],
    part: str = "bulb",
    offset: float = 0.0010,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    cx, cy, cz = centre
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _radius(y) + offset
        a0 = math.radians(az_deg - hw_deg)
        a1 = math.radians(az_deg + hw_deg)
        v0 = bm.verts.new(blender((cx + r * math.sin(a0), cy + y, cz + r * math.cos(a0))))
        v1 = bm.verts.new(blender((cx + r * math.sin(a1), cy + y, cz + r * math.cos(a1))))
        pairs.append((v0, v1))
    b_centre = blender((cx, cy, cz))
    for (a0, a1), (b0, b1) in zip(pairs, pairs[1:]):
        f = bm.faces.new((a0, a1, b1, b0))
        f.normal_update()
        mid = (a0.co + a1.co + b0.co + b1.co) * 0.25 - b_centre
        if f.normal.dot(Vector((mid.x, mid.y, 0.0))) < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def _lacing_inside(
    body: Body,
    at: tuple[float, float, float],
    y: float,
    start: float,
    span: float,
    drips: int,
    sides: int = SIDES,
    double_sided: bool = True,
) -> None:
    """Foam lacing clinging cleanly inside the glass wall (visible through the transparent glass
    and from above)."""
    bm = body.bm
    slot_out = _slot(body, "foam")
    slot_in = _slot(body, "foam-shade")
    cx, cy, cz = at
    steps = max(4, round(sides * 1.25 * span))
    r_off = WALL + 0.0007
    top_o, bot_o, top_i, bot_i = [], [], [], []
    for i in range(steps + 1):
        u = i / steps
        t = start + 2 * math.pi * span * u
        thick = 0.0040 * math.sin(math.pi * u) + 0.0014
        drip = 0.011 * (max(0.0, math.cos(math.pi * drips * u * 2)) ** 6) * math.sin(math.pi * u)
        y_top = y + 0.0015 * math.sin(6 * t)
        y_bot = y_top - thick - drip
        for arr_o, arr_i, h in ((top_o, top_i, y_top), (bot_o, bot_i, y_bot)):
            ro = _radius(h) - r_off
            ri = ro - 0.0006
            arr_o.append(bm.verts.new(blender((cx + ro * math.sin(t), cy + h, cz + ro * math.cos(t)))))
            if double_sided:
                arr_i.append(bm.verts.new(blender((cx + ri * math.sin(t), cy + h, cz + ri * math.cos(t)))))
    for i in range(steps):
        fo = bm.faces.new((bot_o[i], bot_o[i + 1], top_o[i + 1], top_o[i]))
        fo.material_index = slot_out
        fo.smooth = False
        if double_sided:
            fi = bm.faces.new((bot_i[i + 1], bot_i[i], top_i[i], top_i[i + 1]))
            fi.material_index = slot_in
            fi.smooth = False


def add_empty_pint(
    opaque: Body,
    glass: Body,
    at: tuple[float, float, float] = (0.0, 0.0, 0.0),
    phase: float = 0.0,
    sides: int = SIDES,
    lean: bool = False,
) -> None:
    """Adds one empty nonic pint at `at`: opaque dregs, inside foam lacing, and specular highlights
    into `opaque`, and transparent nonic glass shell into `glass`."""
    rim_y, rim_r = OUTSIDE[-1]
    # 1. Transparent glass shell (outer wall, rim lip, inner hollow wall down to glass foot).
    if lean:
        glass_prof = [
            (OUTSIDE[0][0], OUTSIDE[0][1], "glass-base"),
            (OUTSIDE[2][0], OUTSIDE[2][1], "glass"),
            (OUTSIDE[3][0], OUTSIDE[3][1], "glass"),
            (OUTSIDE[4][0], OUTSIDE[4][1], "glass"),
            (OUTSIDE[5][0], OUTSIDE[5][1], "glass"),
            (OUTSIDE[6][0], OUTSIDE[6][1], "glass"),
            (rim_y, rim_r, "glass-rim"),
            (rim_y, rim_r - WALL, "glass-rim"),
            (0.138, _radius(0.138) - WALL, "glass"),
            (FOOT, 0.0265, "glass-base"),
        ]
    else:
        glass_prof = [
            (0.000, 0.0000, "glass-base"),
            (OUTSIDE[0][0], OUTSIDE[0][1], "glass-base"),
            (OUTSIDE[1][0], OUTSIDE[1][1], "glass-base"),
            (OUTSIDE[2][0], OUTSIDE[2][1], "glass"),
            (OUTSIDE[3][0], OUTSIDE[3][1], "glass"),
            (OUTSIDE[4][0], OUTSIDE[4][1], "glass"),
            (OUTSIDE[5][0], OUTSIDE[5][1], "glass"),
            (OUTSIDE[6][0], OUTSIDE[6][1], "glass"),
            (OUTSIDE[7][0], OUTSIDE[7][1], "glass-rim"),
            (rim_y, rim_r, "glass-rim"),
            (rim_y, rim_r - WALL, "glass-rim"),
            (0.138, _radius(0.138) - WALL, "glass"),
            (0.123, _radius(0.123) - WALL, "glass"),
            (FOOT, 0.0265, "glass-base"),
            (FOOT, 0.0000, "glass-base"),
        ]
    add_lathe_bands(glass, at, glass_prof, sides=sides)

    # 2. Opaque amber dregs + foam skin cleanly INSIDE the floor of the glass.
    dregs = FOOT + 0.011
    r_f = _radius(FOOT) - WALL - 0.0007
    r_d = _radius(dregs) - WALL - 0.0007
    add_lathe_bands(
        opaque,
        at,
        [
            (FOOT + 0.001, 0.0, "beer"),
            (FOOT + 0.001, r_f, "beer"),
            (dregs, r_d, "beer"),
            (dregs + 0.0032, r_d * 0.96, "foam"),
            (dregs + 0.0038, r_d * 0.52, "foam"),
            (dregs + 0.0032, 0.0, "foam"),
        ],
        sides=sides,
        wobble=0.0005,
        phase=phase,
    )

    # 3. Organic dripping foam lacing clinging inside the glass walls.
    lines = ((0.056, 0.4, 0.56, 2), (0.088, 2.2, 0.68, 3), (0.118, 4.1, 0.76, 3))
    for y, start, span, drips in lines[1:] if lean else lines:
        _lacing_inside(opaque, at, y, phase + start, span, drips, sides=sides, double_sided=not lean)

    # 4. Crisp shadow-free flat specular highlight ribbons on the transparent glass mesh.
    add_highlight_strip(
        glass,
        at,
        [
            (0.032, -34.0, 2.2),
            (0.104, -34.0, 5.0),
            (0.123, -34.0, 6.0),
            (0.148, -34.0, 3.2),
        ]
        if lean
        else [
            (0.024, -34.0, 2.0),
            (0.058, -34.0, 4.8),
            (0.104, -34.0, 5.2),
            (0.118, -34.0, 6.2),
            (0.128, -34.0, 6.2),
            (0.138, -34.0, 4.6),
            (0.153, -34.0, 2.4),
        ],
    )
    if not lean:
        add_highlight_strip(
            glass,
            at,
            [(0.112, 42.0, 2.0), (0.125, 42.0, 3.2), (0.136, 42.0, 1.6)],
        )


def _add_draped_bar_cloth(body: Body) -> None:
    """Folded cream-and-crimson striped pub bar cloth draped cleanly over the rear gallery rim."""
    bm = body.bm
    # Width across X with classic crimson stripe columns matching art/blender/bar-cloth.py.
    xs = [-0.072, -0.052, -0.038, 0.038, 0.052, 0.072]
    col_mats = ["cloth", "stripe-red", "cloth", "stripe-red", "cloth"]
    # Profile sweeping from inside rear deck (clear of all 3 pints!) -> over brass rim -> down back.
    spine_yz = [
        (0.019, -0.116),
        (0.022, -0.144),
        (0.038, -0.170),
        (0.043, -0.184),
        (0.034, -0.194),
        (0.010, -0.199),
    ]
    half_t = 0.0042
    n_s = len(spine_yz)
    upper, lower = [], []
    for idx, (sy, sz) in enumerate(spine_yz):
        yp, zp = spine_yz[max(0, idx - 1)]
        yn, zn = spine_yz[min(n_s - 1, idx + 1)]
        dy, dz = yn - yp, zn - zp
        ln = math.hypot(dy, dz) or 1.0
        ny, nz = dz / ln, -dy / ln
        ru, rl = [], []
        for x in xs:
            u = x / 0.072
            sag = -0.0025 * (u * u)
            ru.append(bm.verts.new(blender((x, max(0.001, sy + sag + ny * half_t), sz + nz * half_t))))
            rl.append(bm.verts.new(blender((x, max(0.001, sy + sag - ny * half_t), sz - nz * half_t))))
        upper.append(ru)
        lower.append(rl)

    faces = []
    for i in range(n_s - 1):
        for ix, part in enumerate(col_mats):
            slot = _slot(body, part)
            f1 = bm.faces.new((upper[i][ix], upper[i][ix + 1], upper[i + 1][ix + 1], upper[i + 1][ix]))
            f2 = bm.faces.new((lower[i][ix], lower[i + 1][ix], lower[i + 1][ix + 1], lower[i][ix + 1]))
            for f in (f1, f2):
                f.material_index = slot
                f.smooth = False
                faces.append(f)
    s_edge = _slot(body, "cloth")
    for i in range(n_s - 1):
        for quad in (
            (lower[i][0], upper[i][0], upper[i + 1][0], lower[i + 1][0]),
            (upper[i][-1], lower[i][-1], lower[i + 1][-1], upper[i + 1][-1]),
        ):
            f = bm.faces.new(quad)
            f.material_index = s_edge
            f.smooth = False
            faces.append(f)
    for ix, part in enumerate(col_mats):
        slot = _slot(body, part)
        for quad in (
            (lower[0][ix], lower[0][ix + 1], upper[0][ix + 1], upper[0][ix]),
            (upper[-1][ix], upper[-1][ix + 1], lower[-1][ix + 1], lower[-1][ix]),
        ):
            f = bm.faces.new(quad)
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def build_empty_glass() -> tuple[bpy.types.Object, bpy.types.Object]:
    opaque = Body({k: material(k, v) for k, v in OPAQUE_COLOURS.items()})
    glass = Body({k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()})
    add_empty_pint(opaque, glass, at=(0.0, 0.0, 0.0), sides=SIDES, lean=False)
    root = opaque.finish("empty-glass")
    g_obj = glass.finish("empty-glass-glass")
    g_obj.parent = root
    return root, g_obj


def build_glass_tray() -> tuple[bpy.types.Object, bpy.types.Object]:
    """Round mahogany pub waitress tray with recessed walnut deck, open brass gallery rim, striped
    bar towel draped over the rear rim, and three transparent empty pints."""
    opaque = Body({k: material(k, v) for k, v in OPAQUE_COLOURS.items()})
    glass = Body({k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()})

    # 1. Sculpted round mahogany tray (open recessed deck, never capped across the middle!).
    tray_prof = [
        (0.000, 0.000, "wood-dark"),
        (0.000, 0.164, "wood-dark"),
        (0.007, 0.172, "wood"),
        (0.016, 0.180, "wood"),
        (0.030, 0.185, "wood"),
        (0.031, 0.186, "brass"),
        (0.036, 0.186, "brass"),
        (0.037, 0.179, "brass"),
        (0.036, 0.173, "brass-dark"),
        (0.030, 0.172, "wood"),
        (0.017, 0.164, "wood"),
        (0.016, 0.152, "brass-dark"),
        (0.0165, 0.148, "wood-dark"),
        (0.0165, 0.000, "wood-dark"),
    ]
    add_lathe_bands(opaque, (0.0, 0.0, 0.0), tray_prof, sides=20)

    # 2. Three transparent empty nonic pints arranged naturally on the deck, well clear of the cloth.
    for i, (x, z) in enumerate(((-0.072, 0.046), (0.068, 0.052), (-0.004, -0.052))):
        add_empty_pint(opaque, glass, at=(x, 0.0165, z), phase=1.7 * i, sides=10, lean=True)

    # 3. Striped cream-and-crimson pub bar cloth draped cleanly over the rear rim.
    _add_draped_bar_cloth(opaque)

    root = opaque.finish("glass-tray")
    g_obj = glass.finish("glass-tray-glass")
    g_obj.parent = root
    return root, g_obj


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Build the empty pint glass and the glass tray.")
    parser.add_argument("--out", required=True, help="the empty glass's glb")
    parser.add_argument("--tray", help="the glass tray's glb")
    parser.add_argument("--previews", help="a folder for the preview images (tray in <folder>/../glass-tray)")
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    args = parser.parse_args(argv)

    for name, make, out, grip_name, grip, size in (
        ("empty-glass", build_empty_glass, args.out, "anchor_grip", (0.0, 0.075, 0.0), 0.22),
        # Held in front in both hands (carry): grip sits below and behind the tray so its base
        # rests on the holder's raised hands clear of the chest.
        ("glass-tray", build_glass_tray, args.tray, "anchor_grip_front", (0.0, -0.19, -0.15), 0.42),
    ):
        if out is None:
            continue
        empty_scene()
        root, g_obj = make()
        anchor(grip_name, grip)
        tris = sum(len(p.vertices) - 2 for o in (root, g_obj) for p in o.data.polygons)
        print(f"{name}: {tris} triangles")
        export_glb(os.path.abspath(out))
        if args.previews:
            from lib.preview import camera, ground, render, stage, turnaround

            folder = args.previews if name == "empty-glass" else os.path.join(os.path.dirname(os.path.abspath(args.previews)), name)
            os.makedirs(folder, exist_ok=True)
            stage()
            ground()
            turnaround(root, os.path.abspath(folder), size)
            centre = blender((0.0, size / 3, 0.0))
            cam = camera("above", centre + blender((0.0, 4.5, 4.5)), centre, ortho=size * 1.25)
            root.rotation_euler = (0.0, 0.0, math.radians(-30))
            render(os.path.join(os.path.abspath(folder), "above.png"), cam)
            root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
