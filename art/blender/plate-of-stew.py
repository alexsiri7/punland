"""Pub bowl-plate of hearty stew with meal states, object/plate-of-stew (#584): deep cream
stoneware bowl-plate with bevelled wide rim & spray-teal heritage pinstripe (matching object/plate),
`state_full` (rich stew, faceted potato chunks, round carrot coins, braised beef pieces, diamond
herb leaves, sculpted crusty farmhouse bread slice + dished soup spoon), `state_half` (lower stew,
fewer chunks, half bread slice + spoon), and `state_empty` (crumbs, gravy smear, and resting soup
spoon), plus `anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/plate-of-stew.py -- \\
        --out frontend/public/models/objects/plate-of-stew.glb \\
        [--previews docs/screenshots/blender/plate-of-stew]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed

COLOURS = {
    "ceramic": "#EFECE4",
    "ceramic-shade": "#D9D2C4",
    "ceramic-rim": "#5FA39A",
    "stew": "#542C1A",
    "stew-sheen": "#6B3A22",
    "stew-rich": "#7A4226",
    "carrot": "#D47B38",
    "potato": "#E9D6A8",
    "herb": "#3E6B42",
    "bread": "#DFC498",
    "crust": "#8E5528",
    "silver": "#B4B1BC",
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
    sides: int = 16,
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


def _spoon(body: Body, x: float, y: float, z: float, yaw: float, pitch: float = 0.0) -> None:
    """Sculpted soup spoon with tapered handle and faceted oval spoon bowl (no raw boxes)."""
    p: Place = placed(turn=(pitch, yaw, 0), move=(x, y, z))
    # Tapered handle
    body.hull(
        [
            p((-0.0052, 0.000, -0.068)),
            p((0.0052, 0.000, -0.068)),
            p((0.0044, 0.0042, -0.066)),
            p((-0.0044, 0.0042, -0.066)),
            p((-0.0028, 0.000, 0.016)),
            p((0.0028, 0.000, 0.016)),
            p((0.0024, 0.0038, 0.016)),
            p((-0.0024, 0.0038, 0.016)),
        ],
        "silver",
    )
    # Sculpted oval dished spoon bowl
    bowl_pts = []
    for k in range(8):
        a = 2 * math.pi * k / 8
        rx, rz = 0.0135 * math.cos(a), 0.0205 * math.sin(a)
        bowl_pts.append(p((rx, 0.0042, 0.036 + rz)))
        bowl_pts.append(p((rx * 0.72, -0.0028, 0.036 + rz * 0.76)))
    body.hull(bowl_pts, "silver")


def _potato_chunk(body: Body, pos: tuple[float, float, float], r: float, yaw: float) -> None:
    """Irregular faceted potato chunk poking out of the stew (zero sharp cubes)."""
    p = placed(turn=(12, yaw, -8), move=pos)
    body.hull(
        [
            p((-r * 0.95, 0.0, -r * 0.65)),
            p((r * 0.85, 0.0, -r * 0.82)),
            p((r * 1.05, 0.002, r * 0.55)),
            p((-r * 0.75, 0.001, r * 0.88)),
            p((-r * 0.65, r * 0.92, -r * 0.35)),
            p((r * 0.62, r * 1.02, -r * 0.40)),
            p((r * 0.52, r * 0.88, r * 0.50)),
            p((-r * 0.45, r * 0.96, r * 0.45)),
        ],
        "potato",
    )


def _carrot_coin(body: Body, pos: tuple[float, float, float], r: float, yaw: float, tilt: float = 16.0) -> None:
    """Bevelled tilted carrot slice (round faceted disc, instantly readable as sliced carrot)."""
    p = placed(turn=(tilt, yaw, 8), move=pos)
    pts = []
    for k in range(7):
        a = 2 * math.pi * k / 7
        pts.append(p((r * math.cos(a), 0.0, r * math.sin(a))))
        pts.append(p((r * 0.86 * math.cos(a), 0.0068, r * 0.86 * math.sin(a))))
    body.hull(pts, "carrot")


def _meat_chunk(body: Body, pos: tuple[float, float, float], r: float, yaw: float) -> None:
    """Tender faceted braised stew chunk."""
    p = placed(turn=(-10, yaw, 14), move=pos)
    body.hull(
        [
            p((-r, 0.0, -r * 0.7)),
            p((r * 0.9, 0.0, -r * 0.75)),
            p((r * 0.95, 0.002, r * 0.7)),
            p((-r * 0.85, 0.001, r * 0.78)),
            p((-r * 0.55, r * 0.85, -r * 0.4)),
            p((r * 0.60, r * 0.92, -r * 0.3)),
            p((r * 0.45, r * 0.82, r * 0.45)),
            p((-r * 0.50, r * 0.78, r * 0.35)),
        ],
        "stew-rich",
    )


def _herb_leaf(body: Body, pos: tuple[float, float, float], yaw: float) -> None:
    """Crisp diamond herb/parsley leaf floating atop the stew."""
    p = placed(turn=(6, yaw, -4), move=pos)
    body.hull(
        [
            p((0.0, 0.0, -0.011)),
            p((0.0065, 0.0015, 0.0)),
            p((0.0, 0.0008, 0.012)),
            p((-0.0065, 0.0015, 0.0)),
            p((0.0, 0.0032, 0.0)),
        ],
        "herb",
    )


def _bread_slice(body: Body, x: float, y: float, z: float, yaw: float, scale: float = 1.0) -> None:
    """Sculpted thick slice of crusty artisan farmhouse bloomer (rounded crusty arch + pale crumb
    interior), leaning naturally against the bowl rim."""
    p = placed(turn=(12, yaw, -8), move=(x, y, z), scale=scale)
    # Soft pale crumb cross-section (arched dome slice, 2.2 cm thick).
    arch = [
        (-0.032, 0.000),
        (0.032, 0.000),
        (0.034, 0.012),
        (0.026, 0.026),
        (0.010, 0.033),
        (-0.010, 0.033),
        (-0.026, 0.026),
        (-0.034, 0.012),
    ]
    body.hull([p((ax, ay, sz * 0.011)) for ax, ay in arch for sz in (-1, 1)], "bread")
    # Rich dark golden crust wrapping cleanly over the arched top crown!
    crust_arch = [
        (-0.0355, 0.010),
        (-0.0285, 0.027),
        (-0.0110, 0.0365),
        (0.0110, 0.0365),
        (0.0285, 0.027),
        (0.0355, 0.010),
        (0.0280, 0.010),
        (-0.0280, 0.010),
    ]
    body.hull([p((ax, ay, sz * 0.0122)) for ax, ay in crust_arch for sz in (-1, 1)], "crust")


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Deep cream stoneware stew bowl-plate (25.4 cm wide rim, 4.8 cm tall) matching object/plate.
    add_lathe_bands(
        body,
        0.0,
        0.0,
        [
            (0.0000, 0.000, "ceramic-shade"),
            (0.0000, 0.072, "ceramic-shade"),
            (0.0110, 0.088, "ceramic"),
            (0.0330, 0.104, "ceramic"),
            (0.0440, 0.125, "ceramic-rim"),
            (0.0480, 0.127, "ceramic-rim"),
            (0.0480, 0.118, "ceramic-rim"),
            (0.0445, 0.114, "ceramic"),
            (0.0320, 0.096, "ceramic-shade"),
            (0.0140, 0.076, "ceramic"),
            (0.0140, 0.000, "ceramic"),
        ],
        sides=18,
    )
    return body.finish("plate-of-stew")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Rich dark stew filling the deep well with subtle glossy sheen ring.
    add_lathe_bands(
        body,
        0.0,
        0.0,
        [
            (0.0340, 0.097, "stew"),
            (0.0365, 0.086, "stew-sheen"),
            (0.0376, 0.056, "stew"),
            (0.0382, 0.000, "stew"),
        ],
        sides=16,
    )
    # Organic faceted stew pieces: potatoes, sliced carrot coins, tender beef, herbs!
    _potato_chunk(body, (-0.028, 0.033, -0.018), 0.014, 22)
    _potato_chunk(body, (0.008, 0.034, 0.006), 0.015, 74)
    _potato_chunk(body, (0.026, 0.033, 0.034), 0.012, -32)
    _carrot_coin(body, (0.020, 0.035, -0.028), 0.012, 40)
    _carrot_coin(body, (-0.012, 0.035, 0.032), 0.0115, -24)
    _carrot_coin(body, (-0.004, 0.036, -0.044), 0.0105, 85)
    _meat_chunk(body, (-0.038, 0.033, 0.018), 0.014, -30)
    _meat_chunk(body, (0.036, 0.033, 0.010), 0.013, 18)
    _herb_leaf(body, (-0.016, 0.0378, 0.006), 15)
    _herb_leaf(body, (0.018, 0.0378, -0.008), 64)
    _herb_leaf(body, (-0.002, 0.0378, 0.022), -28)

    # Sculpted crusty farmhouse bread wedge resting on the back-left rim + soup spoon on the right.
    _bread_slice(body, -0.068, 0.041, -0.044, 34, scale=1.0)
    _spoon(body, 0.088, 0.048, 0.004, -12)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_half(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    add_lathe_bands(
        body,
        0.0,
        0.0,
        [
            (0.0230, 0.084, "stew"),
            (0.0248, 0.072, "stew-sheen"),
            (0.0258, 0.000, "stew"),
        ],
        sides=14,
    )
    _potato_chunk(body, (-0.022, 0.022, -0.012), 0.013, 25)
    _carrot_coin(body, (0.018, 0.023, 0.014), 0.0115, -35)
    _meat_chunk(body, (-0.008, 0.022, 0.026), 0.013, 50)
    _herb_leaf(body, (0.010, 0.0255, -0.018), 12)
    _bread_slice(body, -0.068, 0.041, -0.044, 40, scale=0.62)
    _spoon(body, 0.082, 0.046, 0.006, -18)
    obj = body.finish("state_half")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Faint gravy streak at the bottom of the well.
    add_lathe_bands(
        body,
        -0.012,
        0.008,
        [(0.0145, 0.044, "stew"), (0.0158, 0.030, "stew-sheen"), (0.0162, 0.000, "stew")],
        sides=10,
    )
    # Scattered bread crumbs on the rim and bowl floor.
    for i, (cx, cy, cz, r, part) in enumerate(
        (
            (-0.086, 0.045, -0.066, 0.006, "bread"),
            (-0.074, 0.045, -0.080, 0.005, "crust"),
            (0.022, 0.015, -0.024, 0.006, "bread"),
            (-0.026, 0.015, 0.026, 0.005, "crust"),
            (-0.042, 0.015, -0.012, 0.005, "bread"),
        )
    ):
        p = placed(turn=(10, i * 41, -8), move=(cx, cy, cz))
        body.hull(
            [
                p((-r, 0.0, -r * 0.7)),
                p((r, 0.0, -r * 0.7)),
                p((r * 0.8, 0.0, r * 0.8)),
                p((-r * 0.8, 0.0, r * 0.8)),
                p((0.0, r * 0.85, 0.0)),
            ],
            part,
        )
    _spoon(body, 0.020, 0.020, 0.004, -34, pitch=5)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the plate of stew prop with full/half/empty states (object/plate-of-stew).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    s_full = build_state_full(mats, root)
    s_half = build_state_half(mats, root)
    s_empty = build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.018, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_half, s_empty) for p in o.data.polygons)
    print(f"plate-of-stew: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        for o in (s_half, s_empty):
            o.hide_render = True
        turnaround(root, folder, 0.32)
        centre = blender((0.0, 0.042, 0.0))
        cam = camera("above", centre + blender((0.0, 0.95, 0.95)), centre, ortho=0.33)
        root.rotation_euler = (0.0, 0.0, math.radians(-24))
        render(os.path.join(folder, "above.png"), cam)
        for name, shown in (("state-half", s_half), ("state-empty", s_empty)):
            for o in (s_full, s_half, s_empty):
                o.hide_render = o is not shown
            render(os.path.join(folder, f"{name}.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
