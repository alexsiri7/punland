"""Gordon Ram-sey's fresh herb omelette on a stoneware pub plate, object/herb-omelette:
cream stoneware plate with spray-teal heritage rim pinstripe matching `art/blender/plate.py`,
holding a plump, bevelled folded golden-ochre omelette with creamy folded edge peek, speckled
faceted fresh green herb flecks, and a crisp sprig of parsley & crossed chives crowning the top.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/herb-omelette.py -- \\
        --out frontend/public/models/objects/herb-omelette.glb \\
        [--previews docs/screenshots/blender/herb-omelette]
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
    "ceramic": "#EFECE4",        # stoneware plate matching plate.py
    "ceramic-shade": "#D9D2C4",  # recessed well & foot ring shadow tone
    "ceramic-rim": "#5FA39A",    # STYLE.md spray-teal heritage crockery pinstripe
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


def build_folded_omelette(body: Body, place: Place) -> None:
    """Plump bevelled French-style folded half-moon omelette constructed from sculpted cross-section
    stations along a gently curved crescent spine, with an open folded lip showing creamy filling."""
    bm = body.bm
    slot_body = _slot(body, "omelette")
    slot_sear = _slot(body, "omelette-sear")

    # 11 stations along u in [-1, 1], forming a plump tapered half-moon (~18.6 cm wide, ~10.2 cm deep).
    n_u = 10
    # Cross-section loop in local (z_depth, y_height) relative to spine, 8 bevelled points forming a
    # plump D-shaped folded cushion: flat bottom -> rounded rear -> plump crown -> folded front lip!
    cross_section = (
        (-0.046, 0.002),   # rear bottom heel
        (-0.055, 0.017),   # rear plump shoulder
        (-0.038, 0.038),   # upper rear bevel
        (-0.004, 0.048),   # plump top crown
        (0.032, 0.040),    # upper front bevel
        (0.050, 0.025),    # folded upper lip edge
        (0.046, 0.011),    # folded lower lip tuck
        (0.018, 0.000),    # front bottom base
    )

    rings = []
    for i in range(n_u + 1):
        u = -1.0 + 2.0 * i / n_u
        # Smooth organic oval taper at both ends, staying plump across the middle.
        taper = math.sqrt(max(0.0, 1.0 - (u * 0.96) ** 2))
        height_taper = 0.25 + 0.75 * taper
        width_taper = 0.20 + 0.80 * taper
        x = u * 0.092
        # Gentle crescent curve so the rear arches back and the folded crease faces +Z.
        z_curve = -0.018 * (1.0 - u * u)
        ring = []
        for dz, dy in cross_section:
            z = z_curve + dz * width_taper
            y = 0.0135 + dy * height_taper
            ring.append(bm.verts.new(blender(place((x, y, z)))))
        rings.append(ring)

    faces = []
    nc = len(cross_section)
    for i in range(n_u):
        for k in range(nc):
            j = (k + 1) % nc
            f = bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][j], rings[i][j]))
            # Subtle toasted sear tone along the lower rear fold & tucked front crease!
            f.material_index = slot_sear if k in (1, 5) else slot_body
            f.smooth = False
            faces.append(f)

    # Cap both tapered ends cleanly.
    f_left = bm.faces.new(list(reversed(rings[0])))
    f_left.material_index = slot_sear
    f_left.smooth = False
    faces.append(f_left)
    f_right = bm.faces.new(rings[-1])
    f_right.material_index = slot_sear
    f_right.smooth = False
    faces.append(f_right)

    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Creamy buttery melted filling peeking gently out of the folded front crease!
    for fx, fz, rx, ry, rz in (
        (-0.030, 0.033, 0.022, 0.0055, 0.009),
        (0.014, 0.036, 0.026, 0.0062, 0.010),
        (0.048, 0.026, 0.016, 0.0048, 0.008),
    ):
        body.hull(
            [
                place((fx + rx, 0.027, fz)),
                place((fx - rx, 0.027, fz)),
                place((fx, 0.027 + ry, fz + rz * 0.3)),
                place((fx, 0.027 - ry * 0.7, fz + rz * 0.2)),
                place((fx, 0.027, fz + rz)),
                place((fx, 0.027, fz - rz * 0.5)),
            ],
            "filling",
        )


def _omelette_top_y(x: float, z: float) -> float:
    """Approximate top height of the omelette at `(x, z)` so herb flecks sit right on its surface."""
    u = max(-0.95, min(0.95, x / 0.092))
    taper = math.sqrt(max(0.0, 1.0 - (u * 0.96) ** 2))
    h_taper = 0.25 + 0.75 * taper
    z_curve = -0.018 * (1.0 - u * u)
    dz = (z - z_curve) / max(0.25, 0.20 + 0.80 * taper)
    # Parabolic dome matching cross_section crown (~0.048 at dz = -0.004).
    dome = max(0.020, 0.048 - 10.2 * (dz + 0.004) ** 2)
    return 0.0135 + dome * h_taper


def build_herbs_and_garnish(body: Body, place: Place) -> None:
    """Faceted chopped green herb flecks speckled over the omelette + a crisp fresh parsley sprig
    and crossed chive blades resting proudly atop the crown."""
    # 1. Generous faceted fresh herb flecks scattered across the golden dome!
    flecks = (
        (-0.056, -0.004, 0.0065, 22, "herb-dark"),
        (-0.042, 0.012, 0.0055, -35, "herb-bright"),
        (-0.036, -0.024, 0.0068, 48, "herb-dark"),
        (-0.020, 0.008, 0.0060, 14, "herb-bright"),
        (-0.018, -0.016, 0.0070, -62, "herb-dark"),
        (-0.002, 0.020, 0.0058, 30, "herb-bright"),
        (0.014, -0.024, 0.0066, -18, "herb-dark"),
        (0.026, 0.010, 0.0062, 55, "herb-bright"),
        (0.038, -0.010, 0.0068, -42, "herb-dark"),
        (0.052, 0.006, 0.0056, 12, "herb-bright"),
        (0.058, -0.016, 0.0060, 74, "herb-dark"),
        (-0.064, -0.014, 0.0052, -25, "herb-bright"),
        (0.008, 0.002, 0.0055, 82, "herb-dark"),
        (-0.008, -0.030, 0.0058, -50, "herb-bright"),
    )
    for fx, fz, sz, yaw, part in flecks:
        fy = _omelette_top_y(fx, fz) + 0.0018
        fp = placed(turn=(0, yaw, 0), move=(fx, fy, fz))
        body.hull(
            [
                place(fp((-sz * 1.15, -0.0018, -sz * 0.55))),
                place(fp((sz * 1.15, -0.0018, -sz * 0.35))),
                place(fp((sz * 0.85, -0.0018, sz * 0.75))),
                place(fp((-sz * 0.90, -0.0018, sz * 0.60))),
                place(fp((0.0, 0.0036, 0.0))),
            ],
            part,
        )

    # 2. Crisp crossed chive stalks perched right across the golden crown!
    top_y = _omelette_top_y(0.0, -0.012) + 0.004
    for yaw, roll, dz in ((24.0, 4.0, 0.002), (-32.0, -5.0, -0.004)):
        cp = placed(turn=(0.0, yaw, roll), move=(0.002, top_y, -0.012 + dz))
        body.hull(
            [
                place(cp((-0.046, 0.000, -0.0022))),
                place(cp((-0.046, 0.000, 0.0022))),
                place(cp((-0.046, 0.0038, 0.0))),
                place(cp((0.046, 0.001, -0.0018))),
                place(cp((0.046, 0.001, 0.0018))),
                place(cp((0.046, 0.0042, 0.0))),
            ],
            "herb-bright",
        )

    # 3. Sculpted fresh parsley sprig (tapered stem + 3 crisp angular folded leaflets) on top!
    sp = placed(turn=(10.0, -18.0, 6.0), move=(-0.008, top_y + 0.005, -0.008))
    # Stem
    body.hull(
        [
            place(sp((-0.030, 0.000, -0.0022))),
            place(sp((-0.030, 0.000, 0.0022))),
            place(sp((-0.030, 0.0036, 0.0))),
            place(sp((0.014, 0.008, -0.0018))),
            place(sp((0.014, 0.008, 0.0018))),
            place(sp((0.014, 0.011, 0.0))),
        ],
        "stem",
    )
    # Three fanned angular diamond parsley leaflets catching the upper-left light.
    leaflets = (
        ((0.012, 0.009, 0.000), (14, 8, -10), 0.030, 0.019, "herb-dark"),
        ((-0.002, 0.007, -0.010), (18, 54, 8), 0.026, 0.017, "herb-bright"),
        ((-0.004, 0.007, 0.011), (12, -50, -6), 0.026, 0.017, "herb-dark"),
    )
    for lpos, lrot, llen, lwid, lpart in leaflets:
        lp = placed(turn=lrot, move=lpos)
        body.hull(
            [
                place(sp(lp((0.0, 0.0, 0.0)))),
                place(sp(lp((llen * 0.45, 0.0045, lwid * 0.55)))),
                place(sp(lp((llen, 0.0020, 0.0)))),
                place(sp(lp((llen * 0.45, 0.0045, -lwid * 0.55)))),
                place(sp(lp((llen * 0.48, 0.0010, 0.0)))),
            ],
            lpart,
        )


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Cream stoneware pub dinner plate matching art/blender/plate.py (28.6 cm diameter).
    plate_prof = [
        (0.0000, 0.000, "ceramic-shade"),
        (0.0000, 0.086, "ceramic-shade"),
        (0.0070, 0.098, "ceramic"),
        (0.0200, 0.138, "ceramic"),
        (0.0255, 0.144, "ceramic-rim"),
        (0.0285, 0.144, "ceramic-rim"),
        (0.0285, 0.135, "ceramic-rim"),
        (0.0250, 0.130, "ceramic"),
        (0.0155, 0.098, "ceramic-shade"),
        (0.0135, 0.088, "ceramic"),
        (0.0135, 0.000, "ceramic"),
    ]
    add_lathe_bands(body, 0.0, 0.0, plate_prof, sides=20)

    # 2. Plump folded herb omelette angled slightly so its folded golden crease faces front-left!
    om_place = placed(turn=(0.0, -14.0, 0.0), move=(0.0, 0.0, 0.004))
    build_folded_omelette(body, om_place)
    build_herbs_and_garnish(body, om_place)

    return body


def main() -> None:
    args = arguments("Build the herb omelette on a pub plate prop (object/herb-omelette).")
    empty_scene()
    obj = build().finish("herb-omelette")
    anchor("anchor_grip", (0.0, 0.002, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"herb-omelette: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.34)
        centre = blender((0.0, 0.032, 0.0))
        cam = camera("above", centre + blender((-0.10, 0.95, 0.95)), centre, ortho=0.34)
        obj.rotation_euler = (0.0, 0.0, math.radians(-18))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)


if __name__ == "__main__":
    main()
