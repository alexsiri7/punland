"""Dirty pub plate with congealed gravy smears, crumbs, a half-eaten crust & chip, and crossed
fork and knife resting across the rim, object/dirty-plate.

Matches `art/blender/plate.py`'s stoneware pub plate proportions and spray-teal heritage pinstripe,
re-dressed with messy pub leftovers and crossed cutlery so it reads instantly as a dirty plate both
in the 128px inventory tile and in-hand.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/dirty-plate.py -- \\
        --out frontend/public/models/objects/dirty-plate.glb \\
        [--previews docs/screenshots/blender/dirty-plate]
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
    "ceramic": "#EAE5DA",        # slightly dulled stoneware plate matching plate.py
    "ceramic-shade": "#CFC8B8",  # recessed well & foot ring shadow tone
    "ceramic-rim": "#5FA39A",    # STYLE.md spray-teal heritage crockery pinstripe
    "gravy-dark": "#4E2716",     # thick congealed pub onion gravy
    "gravy-amber": "#7D4422",    # glossy amber-brown sauce smears & streaks
    "gravy-sheen": "#B07542",    # specular highlight streaks on glossy sauce
    "crust": "#C48C42",          # half-eaten golden pie crust edge
    "crust-dark": "#945E26",     # browned crust rim & dark crumbs
    "chip": "#D69E3E",           # half-eaten chunky pub chip stub
    "silver": "#B4B1BC",         # pub cutlery metal
    "silver-dark": "#7B7884",    # cutlery handle accent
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


def _plate_y(x: float, z: float) -> float:
    """Surface height of the stoneware plate well & sloped rim at `(x, z)`."""
    r = math.hypot(x, z)
    if r <= 0.088:
        return 0.0135
    if r <= 0.098:
        return 0.0135 + (0.0155 - 0.0135) * (r - 0.088) / 0.010
    if r <= 0.130:
        return 0.0155 + (0.0250 - 0.0155) * (r - 0.098) / 0.032
    return 0.0285


def add_sauce_smear(
    body: Body,
    outline: Sequence[tuple[float, float]],
    part: str,
    lift: float = 0.0012,
    thick: float = 0.0014,
) -> None:
    """Organic flat-shaded glossy sauce pool or streak conforming cleanly to the plate's concave well."""
    bm = body.bm
    slot = _slot(body, part)
    cx = sum(x for x, _ in outline) / len(outline)
    cz = sum(z for _, z in outline) / len(outline)
    cy = _plate_y(cx, cz) + lift + thick
    c_vert = bm.verts.new(blender((cx, cy, cz)))
    rim_verts = [
        bm.verts.new(blender((x, _plate_y(x, z) + lift, z)))
        for x, z in outline
    ]
    faces = []
    n = len(outline)
    for k in range(n):
        j = (k + 1) % n
        f = bm.faces.new((c_vert, rim_verts[k], rim_verts[j]))
        f.normal_update()
        if f.normal.z < 0:  # Blender +Z is glTF +Y
            f.normal_flip()
        f.material_index = slot
        f.smooth = False
        faces.append(f)


def build_sauce_and_leftovers(body: Body) -> None:
    """Glossy amber-brown gravy smears, sheen glints, scattered crumbs, half-eaten pie crust,
    and one lone bitten chunky chip."""
    # 1. Main congealed dark-gravy smear sprawling diagonally across the plate well.
    main_gravy = [
        (-0.068, -0.022),
        (-0.044, -0.056),
        (0.004, -0.062),
        (0.048, -0.036),
        (0.058, 0.008),
        (0.032, 0.044),
        (-0.008, 0.052),
        (-0.046, 0.034),
        (-0.072, 0.008),
    ]
    add_sauce_smear(body, main_gravy, "gravy-amber", lift=0.0008, thick=0.0012)

    # Deeper set-like-concrete dark gravy heart & wiped fork-drag streak!
    dark_pool = [
        (-0.046, -0.018),
        (-0.022, -0.042),
        (0.020, -0.036),
        (0.036, -0.004),
        (0.018, 0.026),
        (-0.022, 0.028),
        (-0.050, 0.006),
    ]
    add_sauce_smear(body, dark_pool, "gravy-dark", lift=0.0018, thick=0.0014)

    # Glossy sauce streak trailing up onto the front-left rim!
    rim_smudge = [
        (-0.072, 0.044),
        (-0.054, 0.052),
        (-0.078, 0.088),
        (-0.098, 0.076),
        (-0.092, 0.054),
    ]
    add_sauce_smear(body, rim_smudge, "gravy-amber", lift=0.0014, thick=0.0010)

    # Secondary organic gravy splatter on the rear-right edge of the well.
    splat_r = [
        (0.056, -0.052),
        (0.068, -0.066),
        (0.084, -0.062),
        (0.092, -0.048),
        (0.082, -0.034),
        (0.066, -0.032),
        (0.054, -0.040),
    ]
    add_sauce_smear(body, splat_r, "gravy-dark", lift=0.0012, thick=0.0010)

    # Glossy amber highlight reflections on the thick gravy pool.
    for sx, sz, rx, rz in (
        (-0.022, -0.014, 0.014, 0.007),
        (0.016, 0.008, 0.012, 0.006),
        (-0.076, 0.066, 0.008, 0.005),
    ):
        pts = [
            (sx + rx * math.cos(2 * math.pi * k / 6), sz + rz * math.sin(2 * math.pi * k / 6))
            for k in range(6)
        ]
        add_sauce_smear(body, pts, "gravy-sheen", lift=0.0028, thick=0.0008)

    # 2. Half-eaten pub pie crust crescent abandoned at the rear-left of the well!
    bm = body.bm
    slot_crust = _slot(body, "crust")
    slot_dark = _slot(body, "crust-dark")
    c_segs = 5
    r_in, r_out = 0.034, 0.056
    cx, cz = -0.022, -0.012
    a0, a1 = math.radians(155.0), math.radians(255.0)
    rings = []
    for i in range(c_segs + 1):
        a = a0 + (a1 - a0) * i / c_segs
        # Slight jagged bite edge along inner radius
        bite = 0.004 * (1 if i % 2 == 0 else -1)
        ri = r_in + bite
        ro = r_out
        sa, ca = math.sin(a), math.cos(a)
        rings.append(
            [
                bm.verts.new(blender((cx + ri * sa, 0.014, cz + ri * ca))),
                bm.verts.new(blender((cx + ro * sa, 0.014, cz + ro * ca))),
                bm.verts.new(blender((cx + ro * sa, 0.030, cz + ro * ca))),
                bm.verts.new(blender((cx + (ro - 0.006) * sa, 0.034, cz + (ro - 0.006) * ca))),
                bm.verts.new(blender((cx + ri * sa, 0.026, cz + ri * ca))),
            ]
        )
    crust_faces = []
    for i in range(c_segs):
        for k in range(5):
            j = (k + 1) % 5
            f = bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][j], rings[i][j]))
            f.material_index = slot_dark if k in (1, 2) else slot_crust
            f.smooth = False
            crust_faces.append(f)
    for end_ring, rev in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(end_ring)) if rev else end_ring)
        f.material_index = slot_crust
        f.smooth = False
        crust_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=crust_faces)

    # 3. Half-eaten chunky chip stub resting beside the gravy pool!
    pc = placed(turn=(6.0, 38.0, -4.0), move=(-0.032, 0.020, 0.044))
    body.hull(
        [
            pc((-0.0075, -0.0055, -0.022)),
            pc((0.0075, -0.0055, -0.022)),
            pc((0.0065, 0.0055, -0.020)),
            pc((-0.0065, 0.0055, -0.020)),
            pc((-0.0070, -0.0050, 0.018)),
            pc((0.0065, -0.0055, 0.014)),
            pc((0.0055, 0.0045, 0.012)),
            pc((-0.0060, 0.0050, 0.016)),
        ],
        "chip",
    )

    # 4. Scattered flaky crumbs across the well and rim.
    crumbs = (
        (-0.056, 0.024, 0.0062, "crust"),
        (-0.016, 0.058, 0.0052, "crust-dark"),
        (0.028, 0.046, 0.0058, "crust"),
        (0.054, -0.018, 0.0048, "crust-dark"),
        (0.008, -0.056, 0.0060, "crust"),
        (-0.038, -0.054, 0.0050, "crust-dark"),
        (0.072, 0.018, 0.0046, "crust"),
        (-0.078, -0.018, 0.0054, "crust-dark"),
    )
    for i, (x, z, s, part) in enumerate(crumbs):
        y = _plate_y(x, z) + 0.0012
        cp = placed(turn=(0, i * 47, 0), move=(x, y, z))
        body.hull(
            [
                cp((-s, 0.0, -s * 0.65)),
                cp((s * 0.9, 0.0, -s * 0.75)),
                cp((s * 0.8, 0.0, s * 0.70)),
                cp((-s * 0.7, 0.0, s * 0.85)),
                cp((0.0, s * 0.75, 0.0)),
            ],
            part,
        )


def add_fork(body: Body, place: Place) -> None:
    """Sculpted silver 3-tine pub fork matching plate.py."""
    body.hull(
        [
            place((-0.0055, 0.000, -0.088)),
            place((0.0055, 0.000, -0.088)),
            place((0.0045, 0.0045, -0.086)),
            place((-0.0045, 0.0045, -0.086)),
            place((-0.0032, 0.000, 0.014)),
            place((0.0032, 0.000, 0.014)),
            place((0.0028, 0.0042, 0.014)),
            place((-0.0028, 0.0042, 0.014)),
        ],
        "silver",
    )
    body.hull(
        [
            place((-0.0032, 0.000, 0.012)),
            place((0.0032, 0.000, 0.012)),
            place((0.0028, 0.0042, 0.012)),
            place((-0.0028, 0.0042, 0.012)),
            place((-0.0110, 0.001, 0.032)),
            place((0.0110, 0.001, 0.032)),
            place((0.0102, 0.0052, 0.032)),
            place((-0.0102, 0.0052, 0.032)),
        ],
        "silver",
    )
    for tx in (-0.0078, 0.0, 0.0078):
        body.hull(
            [
                place((tx - 0.0020, 0.001, 0.030)),
                place((tx + 0.0020, 0.001, 0.030)),
                place((tx + 0.0018, 0.0050, 0.030)),
                place((tx - 0.0018, 0.0050, 0.030)),
                place((tx - 0.0010, 0.004, 0.068)),
                place((tx + 0.0010, 0.004, 0.068)),
                place((tx + 0.0008, 0.0068, 0.068)),
                place((tx - 0.0008, 0.0068, 0.068)),
            ],
            "silver",
        )


def add_knife(body: Body, place: Place) -> None:
    """Sculpted silver dinner knife with a tiny smear of gravy on the blade tip."""
    body.hull(
        [
            place((-0.0058, 0.000, -0.086)),
            place((0.0058, 0.000, -0.086)),
            place((0.0048, 0.0056, -0.084)),
            place((-0.0048, 0.0056, -0.084)),
            place((-0.0046, 0.000, 0.004)),
            place((0.0046, 0.000, 0.004)),
            place((0.0038, 0.0052, 0.004)),
            place((-0.0038, 0.0052, 0.004)),
        ],
        "silver-dark",
    )
    body.hull(
        [
            place((-0.0042, 0.001, 0.002)),
            place((0.0042, 0.001, 0.002)),
            place((0.0038, 0.0040, 0.002)),
            place((-0.0038, 0.0040, 0.002)),
            place((-0.0065, 0.001, 0.060)),
            place((0.0055, 0.001, 0.068)),
            place((0.0020, 0.0026, 0.078)),
            place((-0.0035, 0.0026, 0.076)),
        ],
        "silver",
    )
    # Smudge of gravy on the knife blade tip!
    body.hull(
        [
            place((-0.0042, 0.0032, 0.036)),
            place((0.0038, 0.0032, 0.042)),
            place((0.0022, 0.0044, 0.064)),
            place((-0.0036, 0.0044, 0.060)),
        ],
        "gravy-dark",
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

    # 2. Glossy gravy smears, half-eaten pie crust, chip stub, and scattered crumbs.
    build_sauce_and_leftovers(body)

    # 3. Crossed knife and fork resting cleanly across the right rim & well!
    #    Knife rests lower on the rim/well; fork crosses right over the knife blade cleanly.
    add_knife(body, placed(turn=(-6.0, -48.0, 4.0), move=(0.050, 0.026, 0.016)))
    add_fork(body, placed(turn=(-5.0, 26.0, -4.0), move=(0.044, 0.032, 0.004)))

    return body


def main() -> None:
    args = arguments("Build the dirty pub plate prop (object/dirty-plate).")
    empty_scene()
    obj = build().finish("dirty-plate")
    anchor("anchor_grip", (0.0, -0.006, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"dirty-plate: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.34)
        centre = blender((0.0, 0.030, 0.0))
        cam = camera("above", centre + blender((-0.10, 0.95, 0.95)), centre, ortho=0.35)
        obj.rotation_euler = (0.0, 0.0, math.radians(-18))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)


if __name__ == "__main__":
    main()
