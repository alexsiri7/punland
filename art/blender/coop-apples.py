"""Co-op shelf-dressing apple tray prop, object/coop-apples (#584): a slatted wooden Co-op shelf
tray heaped with crisp red and green apples (with stems and leaves), for dressing Co-op shelves
and counters, with `anchor_grip`. Built from scratch every run, <= 2,000 tris, origin at base
centre (y = 0), glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/coop-apples.py -- \\
        --out frontend/public/models/objects/coop-apples.glb
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed

COLOURS = {
    "wood-mid": "#724E33",
    "wood-light": "#986B46",
    "wood-dark": "#4A3425",
    "apple-red": "#C8483B",
    "apple-rose": "#B24844",
    "apple-green": "#4E7E46",
    "stem": "#3A2C22",
    "leaf": "#3E5E44",
    "cream": "#EAE4D8",
}


def _apple(body: Body, cx: float, y: float, cz: float, col: str, yaw: float, r: float = 0.036, leaf: bool = False) -> None:
    p = placed(turn=(0, yaw, 0), move=(cx, y + r * 0.92, cz))
    body.hull(
        [
            p((0, -r * 0.92, 0)),
            p((0, r * 0.86, 0)),
            *[
                p((r * math.sin(2 * math.pi * k / 7), r * dy, r * math.cos(2 * math.pi * k / 7)))
                for dy in (-0.36, 0.34)
                for k in range(7)
            ],
        ],
        col,
    )
    box(body, (-0.003, r * 0.78, -0.003), (0.003, r * 1.24, 0.003), "stem", place=p)
    if leaf:
        body.hull(
            [
                p((0.002, r * 1.05, 0.0)),
                p((0.018, r * 1.22, 0.010)),
                p((0.030, r * 1.12, 0.0)),
                p((0.016, r * 1.02, -0.008)),
            ],
            "leaf",
        )


def build(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Slatted wooden Co-op produce tray (34 cm x 24 cm x 8.5 cm).
    w, d, h = 0.170, 0.120, 0.085
    # Base boards
    box(body, (-w, 0.0, -d), (w, 0.014, d), "wood-mid")
    # Corner posts (slightly proud so they never z-fight with the slats)
    for sx in (-1, 1):
        for sz in (-1, 1):
            box(body, (sx * (w - 0.018), 0.014, sz * (d - 0.018)), (sx * (w + 0.002), h + 0.002, sz * (d + 0.002)), "wood-dark")
    # Front/back slats (inset neatly between corner posts)
    for sz in (-1, 1):
        z0 = sz * (d - 0.012)
        z1 = sz * d
        for sy in (0.022, 0.056):
            box(body, (-(w - 0.017), sy, min(z0, z1)), (w - 0.017, sy + 0.024, max(z0, z1)), "wood-light")
    # Left/right slats (inset neatly between corner posts)
    for sx in (-1, 1):
        x0 = sx * (w - 0.012)
        x1 = sx * w
        for sy in (0.022, 0.056):
            box(body, (min(x0, x1), sy, -(d - 0.017)), (max(x0, x1), sy + 0.024, d - 0.017), "wood-light")
    # Small cream price card on front slat.
    box(body, (-0.044, 0.028, d), (0.044, 0.068, d + 0.006), "cream")

    # Bottom row of 8 crisp red & green apples.
    bottom = [
        (-0.112, 0.014, -0.055, "apple-red", 12, True),
        (-0.038, 0.014, -0.058, "apple-green", 45, False),
        (0.038, 0.014, -0.054, "apple-rose", 80, True),
        (0.112, 0.014, -0.056, "apple-red", 24, False),
        (-0.110, 0.014, 0.048, "apple-green", -30, False),
        (-0.036, 0.014, 0.052, "apple-red", 15, True),
        (0.038, 0.014, 0.050, "apple-green", 64, False),
        (0.110, 0.014, 0.048, "apple-rose", -18, True),
    ]
    for cx, y, cz, col, yaw, leaf in bottom:
        _apple(body, cx, y, cz, col, yaw, r=0.036, leaf=leaf)

    # Top pyramid layer of 5 apples peeking above the slats.
    top = [
        (-0.074, 0.068, -0.004, "apple-red", 28, True),
        (0.000, 0.070, -0.008, "apple-green", -40, True),
        (0.074, 0.068, -0.002, "apple-red", 52, False),
        (-0.036, 0.072, 0.042, "apple-rose", 14, False),
        (0.038, 0.072, 0.040, "apple-green", -22, True),
    ]
    for cx, y, cz, col, yaw, leaf in top:
        _apple(body, cx, y, cz, col, yaw, r=0.035, leaf=leaf)

    return body.finish("coop-apples")


def main() -> None:
    args = arguments("Build the Co-op shelf apples tray prop (object/coop-apples).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    anchor("anchor_grip", (0.0, 0.045, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
