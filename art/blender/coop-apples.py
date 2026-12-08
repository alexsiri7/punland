"""Co-op shelf-dressing apple tray prop, object/coop-apples (#584): a chamfered slatted wooden
Co-op produce crate with corner reinforcement posts, brass rivet studs, end hand-grip cutouts,
framed cream-and-red Co-op produce price card, and an organic heap of varied, naturally tilted
red, rose, and green apples with curved stems and crisp faceted leaves.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/coop-apples.py -- \\
        --out frontend/public/models/objects/coop-apples.glb \\
        [--previews docs/screenshots/blender/coop-apples]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, same

COLOURS = {
    "wood-mid": "#724E33",
    "wood-light": "#9D6E46",
    "wood-dark": "#4A3425",
    "brass": "#C9A86A",
    "apple-red": "#C8483B",
    "apple-rose": "#B84C4A",
    "apple-green": "#4E8244",
    "apple-gold": "#D4A046",
    "stem": "#3A2C22",
    "leaf": "#3E6B42",
    "cream": "#EFE7D6",
    "tag-red": "#C8483B",
    "ink": "#2A1C1A",
}


def _chamfer_box(body: Body, lo: Point, hi: Point, part: str, c: float = 0.003, place: Place = same) -> None:
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    c = min(c, abs(x1 - x0) * 0.25, abs(y1 - y0) * 0.25, abs(z1 - z0) * 0.25)
    pts = [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0, y1)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0, x1)
        for y in (y0 + c, y1 - c)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0 + c, y1 - c)
        for z in (z0, z1)
    ]
    body.hull(pts, part)


def _apple(
    body: Body,
    cx: float,
    y: float,
    cz: float,
    col: str,
    rot: tuple[float, float, float],
    r: float = 0.036,
    leaf: bool = False,
) -> None:
    """Organic faceted apple with subtly tapered base, crown shoulder, angled stem, and 3D leaf."""
    p = placed(turn=rot, move=(cx, y + r * 0.90, cz))
    body.hull(
        [
            p((0.0, -r * 0.88, 0.0)),
            p((0.0, r * 0.72, 0.0)),
            *[
                p(
                    (
                        r * (0.90 if dy < 0 else 1.02) * math.sin(2 * math.pi * k / 7),
                        r * dy,
                        r * (0.90 if dy < 0 else 1.02) * math.cos(2 * math.pi * k / 7),
                    )
                )
                for dy in (-0.42, 0.32)
                for k in range(7)
            ],
        ],
        col,
    )
    # Slightly curved angled wooden stem emerging from the crown dimple.
    body.hull(
        [
            p((-0.0026, r * 0.66, -0.0026)),
            p((0.0026, r * 0.66, -0.0026)),
            p((0.0026, r * 0.66, 0.0026)),
            p((-0.0026, r * 0.66, 0.0026)),
            p((0.0010, r * 1.24, -0.0018)),
            p((0.0054, r * 1.24, -0.0018)),
            p((0.0054, r * 1.24, 0.0026)),
            p((0.0010, r * 1.24, 0.0026)),
        ],
        "stem",
    )
    if leaf:
        # Crisp folded diamond leaf catching the light from the upper left.
        body.hull(
            [
                p((0.003, r * 1.02, 0.0)),
                p((0.017, r * 1.24, 0.011)),
                p((0.032, r * 1.12, 0.002)),
                p((0.016, r * 1.06, -0.010)),
                p((0.015, r * 1.18, 0.001)),
            ],
            "leaf",
        )


def build(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Chamfered slatted wooden Co-op produce crate (34 cm x 24 cm x 8.8 cm).
    w, d, h = 0.170, 0.120, 0.088
    # Slatted base floor boards (3 planks with subtle shadows between).
    for bz in (-0.082, 0.0, 0.082):
        box(body, (-w + 0.004, 0.000, bz - 0.036), (w - 0.004, 0.014, bz + 0.036), "wood-mid")
    # Chamfered corner posts + brass nail studs.
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * (w - 0.019), sx * (w + 0.003)))
            z0, z1 = sorted((sz * (d - 0.019), sz * (d + 0.003)))
            _chamfer_box(body, (x0, 0.002, z0), (x1, h + 0.003, z1), "wood-dark", c=0.0035)
    # Front/back slats (chamfered wooden boards) + brass corner rivets.
    for sz in (-1, 1):
        z0, z1 = sorted((sz * (d - 0.012), sz * d))
        for sy in (0.020, 0.056):
            box(body, (-(w - 0.018), sy, z0), (w - 0.018, sy + 0.026, z1), "wood-light")
            for sx in (-1, 1):
                box(
                    body,
                    (sx * (w - 0.012) - 0.003, sy + 0.010, sz * (d + 0.002) - 0.002),
                    (sx * (w - 0.012) + 0.003, sy + 0.016, sz * (d + 0.002) + 0.002),
                    "brass",
                )
    # Left/right end slats (lower full board + split upper boards leaving a hand-grip notch!).
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (w - 0.012), sx * w))
        box(body, (x0, 0.020, -(d - 0.018)), (x1, 0.046, d - 0.018), "wood-light")
        box(body, (x0, 0.056, -(d - 0.018)), (x1, 0.082, -0.036), "wood-light")
        box(body, (x0, 0.056, 0.036), (x1, 0.082, d - 0.018), "wood-light")
        # Top bridge lip over hand-grip slot.
        box(body, (x0, 0.074, -0.040), (x1, 0.084, 0.040), "wood-mid")

    # Framed Co-op cream-and-red produce price tag clipped cleanly on the front slat!
    box(body, (-0.050, 0.025, d), (0.050, 0.074, d + 0.004), "ink")
    box(body, (-0.046, 0.028, d + 0.0035), (0.046, 0.071, d + 0.0065), "cream")
    box(body, (-0.046, 0.058, d + 0.0055), (0.046, 0.070, d + 0.0080), "tag-red")
    box(body, (-0.030, 0.038, d + 0.0062), (0.030, 0.045, d + 0.0082), "ink")

    # Organic heap of 14 varied apples with natural tilts/rolls (never uniform upright grid!).
    bottom = [
        (-0.114, 0.014, -0.054, "apple-red", (10, 14, -8), 0.036, True),
        (-0.038, 0.014, -0.058, "apple-green", (-8, 48, 12), 0.035, False),
        (0.038, 0.014, -0.054, "apple-rose", (12, 82, -6), 0.036, True),
        (0.114, 0.014, -0.056, "apple-red", (-10, 26, 8), 0.035, False),
        (-0.112, 0.014, 0.048, "apple-green", (8, -32, 10), 0.036, False),
        (-0.036, 0.014, 0.052, "apple-red", (-12, 18, -6), 0.036, True),
        (0.038, 0.014, 0.050, "apple-gold", (6, 66, 12), 0.035, False),
        (0.112, 0.014, 0.048, "apple-rose", (-8, -20, -10), 0.036, True),
    ]
    for cx, y, cz, col, rot, r, leaf in bottom:
        _apple(body, cx, y, cz, col, rot, r=r, leaf=leaf)

    # Top pyramid layer of 6 lush apples peeking proudly above the wooden slats!
    top = [
        (-0.078, 0.066, -0.004, "apple-red", (14, 28, -10), 0.036, True),
        (0.002, 0.070, -0.012, "apple-green", (-10, -40, 12), 0.036, True),
        (0.078, 0.066, -0.002, "apple-red", (8, 52, -14), 0.035, False),
        (-0.040, 0.070, 0.040, "apple-rose", (-12, 14, 8), 0.035, False),
        (0.042, 0.070, 0.038, "apple-green", (10, -22, -8), 0.035, True),
        (-0.002, 0.094, 0.014, "apple-red", (16, 42, -12), 0.034, True),
    ]
    for cx, y, cz, col, rot, r, leaf in top:
        _apple(body, cx, y, cz, col, rot, r=r, leaf=leaf)

    return body.finish("coop-apples")


def main() -> None:
    args = arguments("Build the Co-op shelf apples tray prop (object/coop-apples).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    obj = build(mats)
    anchor("anchor_grip", (0.0, 0.045, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"coop-apples: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.38)
        centre = blender((0.0, 0.075, 0.0))
        cam = camera("above", centre + blender((0.0, 1.15, 1.35)), centre, ortho=0.42)
        obj.rotation_euler = (0.0, 0.0, math.radians(-26))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
