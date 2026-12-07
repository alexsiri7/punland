"""Co-op shelf-dressing staples prop, object/coop-goods (#584): a ready-to-place cluster of Co-op
groceries — a crusty artisan bread loaf, a blue-and-cream gable-top milk carton, and a pyramid
of three coloured tins (red, teal, gold) — for dressing shelves, counters, and checkout belts,
with `anchor_grip`. Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0),
glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/coop-goods.py -- \\
        --out frontend/public/models/objects/coop-goods.glb
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed

COLOURS = {
    "bread": "#C68D4A",
    "bread-crust": "#8A5428",
    "milk": "#ECE8E0",
    "milk-cap": "#4D89A8",
    "tin-red": "#C8483B",
    "tin-teal": "#5FA39A",
    "tin-gold": "#D9A452",
    "cream": "#EAE4D8",
    "lid": "#A9A6B2",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _cyl(body: Body, cx: float, y0: float, y1: float, cz: float, r: float, part: str, sides: int = 12) -> None:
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


def _tin(body: Body, cx: float, y: float, cz: float, col: str, h: float = 0.110, r: float = 0.042) -> None:
    _cyl(body, cx, y, y + h, cz, r, col, sides=12)
    _cyl(body, cx, y + h * 0.24, y + h * 0.76, cz, r + 0.0015, "cream", sides=12)
    _cyl(body, cx, y + h - 0.004, y + h + 0.004, cz, r + 0.0012, "lid", sides=12)


def build(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)

    # 1. Crusty Co-op farmhouse bread loaf on the left.
    pl = placed(turn=(0, 14, 0), move=(-0.125, 0.0, 0.015))
    box(body, (-0.052, 0.0, -0.105), (0.052, 0.062, 0.105), "bread", place=pl)
    body.hull(
        [
            pl((-0.054, 0.058, -0.108)),
            pl((0.054, 0.058, -0.108)),
            pl((0.054, 0.058, 0.108)),
            pl((-0.054, 0.058, 0.108)),
            pl((-0.036, 0.102, -0.092)),
            pl((0.036, 0.102, -0.092)),
            pl((0.036, 0.102, 0.092)),
            pl((-0.036, 0.102, 0.092)),
        ],
        "bread-crust",
    )
    # Three diagonal baker's slashes across the crust.
    for sz in (-0.050, 0.0, 0.050):
        ps = placed(turn=(0, 32, 0), move=(-0.125, 0.101, 0.015 + sz))
        box(body, (-0.028, 0.0, -0.006), (0.028, 0.005, 0.006), "bread", place=ps)

    # 2. Gable-top milk carton in the centre-back.
    pm = placed(turn=(0, -10, 0), move=(0.005, 0.0, -0.035))
    box(body, (-0.040, 0.0, -0.040), (0.040, 0.155, 0.040), "milk", place=pm)
    box(body, (-0.042, 0.052, -0.042), (0.042, 0.112, 0.042), "milk-cap", place=pm)
    box(body, (-0.024, 0.068, 0.041), (0.024, 0.098, 0.044), "cream", place=pm)
    body.hull(
        [
            pm((-0.040, 0.155, -0.040)),
            pm((0.040, 0.155, -0.040)),
            pm((0.040, 0.155, 0.040)),
            pm((-0.040, 0.155, 0.040)),
            pm((-0.040, 0.194, 0.0)),
            pm((0.040, 0.194, 0.0)),
        ],
        "milk",
    )
    box(body, (-0.040, 0.192, -0.006), (0.040, 0.208, 0.006), "milk-cap", place=pm)

    # 3. Neat 3-tin display stack on the right (red, teal, gold on top).
    _tin(body, 0.112, 0.0, -0.025, "tin-red")
    _tin(body, 0.145, 0.0, 0.062, "tin-teal")
    _tin(body, 0.128, 0.112, 0.018, "tin-gold")

    return body.finish("coop-goods")


def main() -> None:
    args = arguments("Build the Co-op shelf staples prop (object/coop-goods).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    anchor("anchor_grip", (0.0, 0.080, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
