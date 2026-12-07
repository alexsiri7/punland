"""The Co-op shopping basket with fill states, object/basket (#584): a classic Co-op green & teal
slatted shopping basket with upright twin handles (for carrying by `anchor_grip`), `state_empty`
(clean empty basket liner slip), `state_some` (milk carton, red tin, bread loaf), and
`state_full` (brimming with milk carton, crusty bread loaf, red & teal tins, cereal box, and
crisp apples). Built from scratch every run, <= 2,000 tris total, origin at base centre
(y = 0), glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/basket.py -- \\
        --out frontend/public/models/objects/basket.glb
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed, tube

COLOURS = {
    "coop-green": "#24473A",
    "coop-teal": "#5FA39A",
    "sign-gold": "#E3C58A",
    "handle": "#A9A6B2",
    "handle-grip": "#26272E",
    "milk": "#ECE8E0",
    "milk-cap": "#4D89A8",
    "bread": "#C68D4A",
    "bread-crust": "#8A5428",
    "tin-red": "#C8483B",
    "tin-teal": "#5FA39A",
    "tin-gold": "#D9A452",
    "cereal": "#C98A46",
    "cream": "#EAE4D8",
    "apple-red": "#C8483B",
    "apple-green": "#4E7E46",
    "stem": "#3A2C22",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _cyl(body: Body, cx: float, y0: float, y1: float, cz: float, r: float, part: str, sides: int = 10) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bot = [
        bm.verts.new(blender((cx + r * math.sin(2 * math.pi * k / sides), y0, cz + r * math.cos(2 * math.pi * k / sides))))
        for k in range(sides)
    ]
    top = [
        bm.verts.new(blender((cx + r * math.sin(2 * math.pi * k / sides), y1, cz + r * math.cos(2 * math.pi * k / sides))))
        for k in range(sides)
    ]
    faces = [bm.faces.new((bot[k], bot[(k + 1) % sides], top[(k + 1) % sides], top[k])) for k in range(sides)]
    faces.append(bm.faces.new(list(reversed(bot))))
    faces.append(bm.faces.new(top))
    for f in faces:
        f.material_index = slot
        f.smooth = False


def _milk_carton(body: Body, x: float, y: float, z: float, yaw: float) -> None:
    p = placed(turn=(0, yaw, 0), move=(x, y, z))
    box(body, (-0.036, 0.0, -0.036), (0.036, 0.145, 0.036), "milk", place=p)
    box(body, (-0.038, 0.055, -0.038), (0.038, 0.105, 0.038), "milk-cap", place=p)
    # Gable roof top of milk carton.
    body.hull(
        [
            p((-0.036, 0.145, -0.036)),
            p((0.036, 0.145, -0.036)),
            p((0.036, 0.145, 0.036)),
            p((-0.036, 0.145, 0.036)),
            p((-0.036, 0.180, 0.0)),
            p((0.036, 0.180, 0.0)),
        ],
        "milk",
    )
    box(body, (-0.036, 0.178, -0.005), (0.036, 0.192, 0.005), "milk-cap", place=p)


def _bread_loaf(body: Body, x: float, y: float, z: float, rot: tuple[float, float, float]) -> None:
    p = placed(turn=rot, move=(x, y, z))
    # Angular artisan loaf (warm interior + darker crusty dome).
    box(body, (-0.044, 0.0, -0.095), (0.044, 0.055, 0.095), "bread", place=p)
    body.hull(
        [
            p((-0.046, 0.052, -0.096)),
            p((0.046, 0.052, -0.096)),
            p((0.046, 0.052, 0.096)),
            p((-0.046, 0.052, 0.096)),
            p((-0.032, 0.086, -0.082)),
            p((0.032, 0.086, -0.082)),
            p((0.032, 0.086, 0.082)),
            p((-0.032, 0.086, 0.082)),
        ],
        "bread-crust",
    )


def _tin(body: Body, cx: float, y: float, cz: float, col: str, h: float = 0.105, r: float = 0.038) -> None:
    _cyl(body, cx, y, y + h, cz, r, col, sides=10)
    _cyl(body, cx, y + h * 0.25, y + h * 0.75, cz, r + 0.0015, "cream", sides=10)
    _cyl(body, cx, y + h - 0.004, y + h + 0.003, cz, r + 0.001, "handle", sides=10)


def _apple(body: Body, cx: float, y: float, cz: float, col: str, r: float = 0.034) -> None:
    # Faceted low-poly apple + stem.
    p = placed(move=(cx, y + r, cz))
    body.hull(
        [
            p((0, -r * 0.92, 0)),
            p((0, r * 0.88, 0)),
            *[
                p((r * math.sin(2 * math.pi * k / 7), r * dy, r * math.cos(2 * math.pi * k / 7)))
                for dy in (-0.38, 0.35)
                for k in range(7)
            ],
        ],
        col,
    )
    box(body, (-0.003, r * 0.8, -0.003), (0.003, r * 1.25, 0.003), "stem", place=p)


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Tapered Co-op green basket shell (38 cm x 26 cm at rim, 19 cm tall).
    # Solid base floor.
    box(body, (-0.160, 0.000, -0.105), (0.160, 0.016, 0.105), "coop-green")
    # Four corner pillars + lower and upper horizontal perimeter rails + slatted ribs.
    bx0, bx1 = 0.155, 0.185
    bz0, bz1 = 0.100, 0.128
    h = 0.190
    t = 0.014
    # Front and back walls (angled outwards as they rise) — built from lower apron, upper rim, and vertical ribs.
    for sz in (-1, 1):
        z_bot = sz * bz0
        z_top = sz * bz1
        # Lower solid band
        body.hull(
            [
                (-bx0, 0.014, z_bot),
                (bx0, 0.014, z_bot),
                (bx0, 0.014, z_bot - sz * t),
                (-bx0, 0.014, z_bot - sz * t),
                (-bx0 - 0.008, 0.068, z_bot + sz * 0.008),
                (bx0 + 0.008, 0.068, z_bot + sz * 0.008),
                (bx0 + 0.008, 0.068, z_bot + sz * 0.008 - sz * t),
                (-bx0 - 0.008, 0.068, z_bot + sz * 0.008 - sz * t),
            ],
            "coop-green",
        )
        # Upper rim collar
        body.hull(
            [
                (-bx1, h - 0.026, z_top),
                (bx1, h - 0.026, z_top),
                (bx1, h - 0.026, z_top - sz * (t + 0.006)),
                (-bx1, h - 0.026, z_top - sz * (t + 0.006)),
                (-bx1 - 0.004, h, z_top + sz * 0.004),
                (bx1 + 0.004, h, z_top + sz * 0.004),
                (bx1 + 0.004, h, z_top - sz * (t + 0.006)),
                (-bx1 - 0.004, h, z_top - sz * (t + 0.006)),
            ],
            "coop-teal",
        )
        # Vertical ribs along the long sides (leaving open basket slots).
        for rx in (-0.150, -0.090, -0.030, 0.030, 0.090, 0.150):
            body.hull(
                [
                    (rx - 0.010, 0.064, z_bot + sz * 0.006),
                    (rx + 0.010, 0.064, z_bot + sz * 0.006),
                    (rx + 0.010, 0.064, z_bot + sz * 0.006 - sz * t),
                    (rx - 0.010, 0.064, z_bot + sz * 0.006 - sz * t),
                    (rx * 1.15 - 0.010, h - 0.024, z_top),
                    (rx * 1.15 + 0.010, h - 0.024, z_top),
                    (rx * 1.15 + 0.010, h - 0.024, z_top - sz * t),
                    (rx * 1.15 - 0.010, h - 0.024, z_top - sz * t),
                ],
                "coop-green",
            )
    # Left and right end walls.
    for sx in (-1, 1):
        x_bot = sx * bx0
        x_top = sx * bx1
        body.hull(
            [
                (x_bot, 0.014, -bz0),
                (x_bot, 0.014, bz0),
                (x_bot - sx * t, 0.014, bz0),
                (x_bot - sx * t, 0.014, -bz0),
                (x_bot + sx * 0.008, 0.068, -bz0 - 0.008),
                (x_bot + sx * 0.008, 0.068, bz0 + 0.008),
                (x_bot + sx * 0.008 - sx * t, 0.068, bz0 + 0.008),
                (x_bot + sx * 0.008 - sx * t, 0.068, -bz0 - 0.008),
            ],
            "coop-green",
        )
        body.hull(
            [
                (x_top, h - 0.026, -(bz1 - 0.018)),
                (x_top, h - 0.026, bz1 - 0.018),
                (x_top - sx * (t + 0.006), h - 0.026, bz1 - 0.018),
                (x_top - sx * (t + 0.006), h - 0.026, -(bz1 - 0.018)),
                (x_top + sx * 0.004, h - 0.001, -(bz1 - 0.018)),
                (x_top + sx * 0.004, h - 0.001, bz1 - 0.018),
                (x_top - sx * (t + 0.006), h - 0.001, bz1 - 0.018),
                (x_top - sx * (t + 0.006), h - 0.001, -(bz1 - 0.018)),
            ],
            "coop-teal",
        )
        for rz in (-0.095, -0.032, 0.032, 0.095):
            body.hull(
                [
                    (x_bot + sx * 0.006, 0.064, rz - 0.010),
                    (x_bot + sx * 0.006, 0.064, rz + 0.010),
                    (x_bot + sx * 0.006 - sx * t, 0.064, rz + 0.010),
                    (x_bot + sx * 0.006 - sx * t, 0.064, rz - 0.010),
                    (x_top, h - 0.024, rz * 1.18 - 0.010),
                    (x_top, h - 0.024, rz * 1.18 + 0.010),
                    (x_top - sx * t, h - 0.024, rz * 1.18 + 0.010),
                    (x_top - sx * t, h - 0.024, rz * 1.18 - 0.010),
                ],
                "coop-green",
            )
    # Co-op gold badge plate on the +Z front side.
    box(body, (-0.055, 0.088, 0.115), (0.055, 0.145, 0.126), "sign-gold")
    # Twin upright wire carry handles meeting at top grip (y = 0.305 m).
    for sz in (-1, 1):
        z_piv = sz * 0.116
        z_top = sz * 0.014
        spine = [
            (-0.120, h - 0.010, z_piv),
            (-0.115, h + 0.065, z_piv * 0.65),
            (-0.072, 0.305, z_top),
            (0.072, 0.305, z_top),
            (0.115, h + 0.065, z_piv * 0.65),
            (0.120, h - 0.010, z_piv),
        ]
        tube(body, spine, 0.0055, "handle", sides=6)
    # Dark comfort handle grip sleeve at the top centre.
    box(body, (-0.058, 0.296, -0.022), (0.058, 0.314, 0.022), "handle-grip")
    return body.finish("basket")


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Clean Co-op paper base liner slip so state_empty is a valid mesh node while reading empty.
    box(body, (-0.085, 0.016, -0.048), (0.085, 0.019, 0.048), "coop-teal")
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def build_state_some(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # A few Co-op items nestled inside: milk carton, red tin, and crusty bread loaf.
    _milk_carton(body, -0.085, 0.017, -0.022, 12)
    _tin(body, 0.095, 0.017, 0.030, "tin-red")
    _bread_loaf(body, 0.018, 0.017, -0.006, (8, -18, 4))
    obj = body.finish("state_some")
    obj.parent = parent
    return obj


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Overflowing Co-op haul: cereal box, milk carton, tall loaf sticking out, tins, and apples!
    p_box = placed(turn=(0, 8, -4), move=(-0.096, 0.017, -0.036))
    box(body, (-0.045, 0.0, -0.028), (0.045, 0.215, 0.028), "cereal", place=p_box)
    box(body, (-0.047, 0.110, -0.030), (0.047, 0.155, 0.030), "tin-red", place=p_box)

    _milk_carton(body, -0.082, 0.017, 0.046, -14)
    _bread_loaf(body, 0.062, 0.105, -0.012, (26, -24, 14))
    _tin(body, 0.002, 0.017, -0.038, "tin-teal", h=0.115)
    _tin(body, 0.098, 0.017, 0.048, "tin-red", h=0.105)
    _tin(body, 0.006, 0.017, 0.045, "tin-gold", h=0.100)
    # Bright apples perched on top of the shopping.
    _apple(body, -0.004, 0.125, -0.034, "apple-red", r=0.034)
    _apple(body, 0.048, 0.112, 0.046, "apple-green", r=0.033)
    _apple(body, -0.034, 0.132, 0.012, "apple-red", r=0.031)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the Co-op shopping basket prop with empty/some/full states (object/basket).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state_empty(mats, root)
    build_state_some(mats, root)
    build_state_full(mats, root)
    anchor("anchor_grip", (0.0, 0.305, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
