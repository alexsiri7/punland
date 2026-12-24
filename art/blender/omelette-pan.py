"""Cast-iron frying pan holding Gordon Ram-sey's fresh herb omelette, object/omelette-pan:
classic seasoned dark charcoal cast-iron skillet with bevelled rim, helper lug, and long
handle with hanging eyelet, cradling a plump, bevelled folded golden-ochre omelette with
creamy folded edge peek, speckled fresh green herb flecks, crossed chives, and a parsley sprig.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/omelette-pan.py -- \\
        --out frontend/public/models/objects/omelette-pan.glb \\
        [--previews docs/screenshots/blender/omelette-pan]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed

COLOURS = {
    "iron": "#2C2B32",           # seasoned dark charcoal cast-iron body & handle
    "iron-rim": "#3F3E48",       # subtle bevelled cast-iron rim highlight
    "iron-inner": "#222127",     # dark seasoned cooking floor inside the skillet
    "brass": "#C9A86A",          # brass handle rivet / hanging ring detail
    "omelette": "#E6B245",       # plump warm golden-ochre folded omelette body
    "omelette-sear": "#CC8E2E",  # lightly browned golden-ochre fold & seam tone
    "filling": "#F5DC80",        # soft creamy buttery egg-cheese fold peek
    "herb-dark": "#3E5E44",      # STYLE.md Leaf: fresh chopped parsley flecks & leaves
    "herb-bright": "#5F8F4E",    # bright chopped chive flecks & stalks
    "stem": "#2F4A36",           # STYLE.md Stem: parsley sprig stalk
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
    sides: int = 20,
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
                        blender(
                            (
                                cx + r * math.sin(2 * math.pi * k / sides),
                                y,
                                cz + r * math.cos(2 * math.pi * k / sides),
                            )
                        )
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


def build_skillet(body: Body) -> None:
    """Classic ~25 cm cast-iron frying pan centred near x = -0.04 so the overall pan+handle
    bounding box straddles (0, 0) cleanly for the asset contract."""
    cx = -0.042
    # 1. Heavy flat-bottomed skillet body with flared walls and bevelled rim.
    pan_prof = [
        (0.0000, 0.000, "iron"),
        (0.0000, 0.104, "iron"),
        (0.0080, 0.112, "iron"),
        (0.0360, 0.126, "iron"),
        (0.0430, 0.129, "iron-rim"),
        (0.0450, 0.125, "iron-rim"),
        (0.0430, 0.118, "iron-rim"),
        (0.0140, 0.104, "iron-inner"),
        (0.0120, 0.098, "iron-inner"),
        (0.0120, 0.000, "iron-inner"),
    ]
    add_lathe_bands(body, cx, 0.0, pan_prof, sides=20)

    # 2. Small opposing helper tab/lug on the -X side of the rim.
    lx = cx - 0.126
    body.hull(
        [
            (lx + 0.008, 0.034, -0.022),
            (lx + 0.008, 0.034, 0.022),
            (lx + 0.008, 0.044, -0.024),
            (lx + 0.008, 0.044, 0.024),
            (lx - 0.018, 0.038, -0.016),
            (lx - 0.018, 0.038, 0.016),
            (lx - 0.018, 0.045, -0.017),
            (lx - 0.018, 0.045, 0.017),
        ],
        "iron",
    )

    # 3. Sturdy cast-iron handle extending along +X, rising gently with a tapered grip & eyelet end.
    # Gusset collar joining the pan wall to the handle root.
    hx0 = cx + 0.118
    body.hull(
        [
            (hx0 - 0.008, 0.024, -0.020),
            (hx0 - 0.008, 0.024, 0.020),
            (hx0 - 0.008, 0.044, -0.022),
            (hx0 - 0.008, 0.044, 0.022),
            (hx0 + 0.026, 0.034, -0.014),
            (hx0 + 0.026, 0.034, 0.014),
            (hx0 + 0.026, 0.048, -0.015),
            (hx0 + 0.026, 0.048, 0.015),
        ],
        "iron",
    )
    # Main handle shaft lofted cleanly in 3 segments so it has crisp cast-iron bevelled edges.
    bm = body.bm
    slot_iron = _slot(body, "iron")
    slot_rim = _slot(body, "iron-rim")
    stations = (
        (hx0 + 0.022, 0.041, 0.014, 0.0068),
        (hx0 + 0.070, 0.050, 0.012, 0.0060),
        (hx0 + 0.125, 0.060, 0.015, 0.0062),
        (hx0 + 0.158, 0.066, 0.017, 0.0058),
        (hx0 + 0.170, 0.068, 0.010, 0.0050),
    )
    rings = []
    for sx, sy, hw, hh in stations:
        pts = [
            (sx, sy - hh, -hw * 0.72),
            (sx, sy - hh, hw * 0.72),
            (sx, sy, hw),
            (sx, sy + hh, hw * 0.78),
            (sx, sy + hh, -hw * 0.78),
            (sx, sy, -hw),
        ]
        rings.append([bm.verts.new(blender(p)) for p in pts])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(6):
            j = (k + 1) % 6
            f = bm.faces.new((r0[k], r1[k], r1[j], r0[j]))
            f.material_index = slot_rim if k == 3 else slot_iron
            f.smooth = False
            faces.append(f)
    f_end = bm.faces.new(rings[-1])
    f_end.material_index = slot_iron
    f_end.smooth = False
    faces.append(f_end)
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Brass rivet bosses near the handle root & decorative brass hanging-eyelet accent at the tip.
    for rz in (-0.007, 0.007):
        body.hull(
            [
                (hx0 + 0.014, 0.045, rz - 0.003),
                (hx0 + 0.014, 0.045, rz + 0.003),
                (hx0 + 0.020, 0.046, rz - 0.003),
                (hx0 + 0.020, 0.046, rz + 0.003),
                (hx0 + 0.017, 0.050, rz),
            ],
            "brass",
        )
    # Recessed eyelet indicator at handle tip.
    ex = hx0 + 0.150
    body.hull(
        [
            (ex - 0.007, 0.070, -0.005),
            (ex + 0.007, 0.070, -0.005),
            (ex + 0.007, 0.070, 0.005),
            (ex - 0.007, 0.070, 0.005),
            (ex - 0.005, 0.073, -0.003),
            (ex + 0.005, 0.073, -0.003),
            (ex + 0.005, 0.073, 0.003),
            (ex - 0.005, 0.073, 0.003),
        ],
        "brass",
    )


def build_folded_omelette(body: Body, place: Place) -> None:
    """Plump bevelled French-style folded half-moon omelette nestled cleanly inside the skillet."""
    bm = body.bm
    slot_body = _slot(body, "omelette")
    slot_sear = _slot(body, "omelette-sear")

    n_u = 10
    scale = 0.88
    cross_section = (
        (-0.046 * scale, 0.002 * scale),
        (-0.055 * scale, 0.017 * scale),
        (-0.038 * scale, 0.038 * scale),
        (-0.004 * scale, 0.048 * scale),
        (0.032 * scale, 0.040 * scale),
        (0.050 * scale, 0.025 * scale),
        (0.046 * scale, 0.011 * scale),
        (0.018 * scale, 0.000 * scale),
    )

    rings = []
    for i in range(n_u + 1):
        u = -1.0 + 2.0 * i / n_u
        taper = math.sqrt(max(0.0, 1.0 - (u * 0.96) ** 2))
        height_taper = 0.25 + 0.75 * taper
        width_taper = 0.20 + 0.80 * taper
        x = u * 0.092 * scale
        z_curve = -0.018 * scale * (1.0 - u * u)
        ring = []
        for dz, dy in cross_section:
            z = z_curve + dz * width_taper
            y = 0.0125 + dy * height_taper
            ring.append(bm.verts.new(blender(place((x, y, z)))))
        rings.append(ring)

    faces = []
    nc = len(cross_section)
    for i in range(n_u):
        for k in range(nc):
            j = (k + 1) % nc
            f = bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][j], rings[i][j]))
            f.material_index = slot_sear if k in (1, 5) else slot_body
            f.smooth = False
            faces.append(f)

    f_left = bm.faces.new(list(reversed(rings[0])))
    f_left.material_index = slot_sear
    f_left.smooth = False
    faces.append(f_left)
    f_right = bm.faces.new(rings[-1])
    f_right.material_index = slot_sear
    f_right.smooth = False
    faces.append(f_right)

    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Creamy melted filling peeking gently out of the folded front crease.
    for fx, fz, rx, ry, rz in (
        (-0.026, 0.029, 0.019, 0.0050, 0.008),
        (0.012, 0.032, 0.023, 0.0056, 0.009),
        (0.042, 0.023, 0.014, 0.0044, 0.007),
    ):
        body.hull(
            [
                place((fx + rx, 0.025, fz)),
                place((fx - rx, 0.025, fz)),
                place((fx, 0.025 + ry, fz + rz * 0.3)),
                place((fx, 0.025 - ry * 0.7, fz + rz * 0.2)),
                place((fx, 0.025, fz + rz)),
                place((fx, 0.025, fz - rz * 0.5)),
            ],
            "filling",
        )


def _omelette_top_y(x: float, z: float) -> float:
    scale = 0.88
    u = max(-0.95, min(0.95, x / (0.092 * scale)))
    taper = math.sqrt(max(0.0, 1.0 - (u * 0.96) ** 2))
    h_taper = 0.25 + 0.75 * taper
    z_curve = -0.018 * scale * (1.0 - u * u)
    dz = (z - z_curve) / max(0.25, 0.20 + 0.80 * taper)
    dome = max(0.018, 0.048 * scale - 10.2 / scale * (dz + 0.004 * scale) ** 2)
    return 0.0125 + dome * h_taper


def build_herbs_and_garnish(body: Body, place: Place) -> None:
    """Chopped green herb flecks speckled over the omelette + crossed chives & parsley sprig."""
    flecks = (
        (-0.048, -0.004, 0.0058, 22, "herb-dark"),
        (-0.036, 0.010, 0.0050, -35, "herb-bright"),
        (-0.031, -0.021, 0.0060, 48, "herb-dark"),
        (-0.017, 0.007, 0.0054, 14, "herb-bright"),
        (-0.015, -0.014, 0.0062, -62, "herb-dark"),
        (-0.002, 0.017, 0.0052, 30, "herb-bright"),
        (0.012, -0.021, 0.0058, -18, "herb-dark"),
        (0.023, 0.009, 0.0055, 55, "herb-bright"),
        (0.033, -0.009, 0.0060, -42, "herb-dark"),
        (0.045, 0.005, 0.0050, 12, "herb-bright"),
        (0.050, -0.014, 0.0054, 74, "herb-dark"),
        (-0.055, -0.012, 0.0046, -25, "herb-bright"),
        (0.007, 0.002, 0.0050, 82, "herb-dark"),
        (-0.007, -0.026, 0.0052, -50, "herb-bright"),
    )
    for fx, fz, sz, yaw, part in flecks:
        fy = _omelette_top_y(fx, fz) + 0.0016
        fp = placed(turn=(0, yaw, 0), move=(fx, fy, fz))
        body.hull(
            [
                place(fp((-sz * 1.15, -0.0016, -sz * 0.55))),
                place(fp((sz * 1.15, -0.0016, -sz * 0.35))),
                place(fp((sz * 0.85, -0.0016, sz * 0.75))),
                place(fp((-sz * 0.90, -0.0016, sz * 0.60))),
                place(fp((0.0, 0.0034, 0.0))),
            ],
            part,
        )

    top_y = _omelette_top_y(0.0, -0.010) + 0.0035
    for yaw, roll, dz in ((24.0, 4.0, 0.002), (-32.0, -5.0, -0.004)):
        cp = placed(turn=(0.0, yaw, roll), move=(0.002, top_y, -0.010 + dz))
        body.hull(
            [
                place(cp((-0.040, 0.000, -0.0020))),
                place(cp((-0.040, 0.000, 0.0020))),
                place(cp((-0.040, 0.0035, 0.0))),
                place(cp((0.040, 0.001, -0.0016))),
                place(cp((0.040, 0.001, 0.0016))),
                place(cp((0.040, 0.0038, 0.0))),
            ],
            "herb-bright",
        )

    sp = placed(turn=(10.0, -18.0, 6.0), move=(-0.007, top_y + 0.0045, -0.007))
    body.hull(
        [
            place(sp((-0.026, 0.000, -0.0020))),
            place(sp((-0.026, 0.000, 0.0020))),
            place(sp((-0.026, 0.0032, 0.0))),
            place(sp((0.012, 0.007, -0.0016))),
            place(sp((0.012, 0.007, 0.0016))),
            place(sp((0.012, 0.010, 0.0))),
        ],
        "stem",
    )
    leaflets = (
        ((0.010, 0.008, 0.000), (14, 8, -10), 0.026, 0.017, "herb-dark"),
        ((-0.002, 0.006, -0.009), (18, 54, 8), 0.023, 0.015, "herb-bright"),
        ((-0.003, 0.006, 0.010), (12, -50, -6), 0.023, 0.015, "herb-dark"),
    )
    for lpos, lrot, llen, lwid, lpart in leaflets:
        lp = placed(turn=lrot, move=lpos)
        body.hull(
            [
                place(sp(lp((0.0, 0.0, 0.0)))),
                place(sp(lp((llen * 0.45, 0.0040, lwid * 0.55)))),
                place(sp(lp((llen, 0.0018, 0.0)))),
                place(sp(lp((llen * 0.45, 0.0040, -lwid * 0.55)))),
                place(sp(lp((llen * 0.48, 0.0009, 0.0)))),
            ],
            lpart,
        )


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    build_skillet(body)
    om_place = placed(turn=(0.0, -14.0, 0.0), move=(-0.042, 0.0, 0.004))
    build_folded_omelette(body, om_place)
    build_herbs_and_garnish(body, om_place)

    return body


def main() -> None:
    args = arguments("Build the cast-iron frying pan with herb omelette prop (object/omelette-pan).")
    empty_scene()
    obj = build().finish("omelette-pan")
    # Grip right on the cast-iron handle shaft.
    anchor("anchor_grip", (0.165, 0.056, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"omelette-pan: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.44)
        centre = blender((0.02, 0.032, 0.0))
        cam = camera("above", centre + blender((-0.10, 1.05, 0.95)), centre, ortho=0.44)
        obj.rotation_euler = (0.0, 0.0, math.radians(-18))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)


if __name__ == "__main__":
    main()
