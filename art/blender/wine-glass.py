"""The pub wine glass with drink states, object/wine-glass (#584): an angular indie-dusk stemmed
wine glass with `state_full`, `state_half`, and `state_empty` child nodes and `anchor_grip` at
the stem. Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF
axes.

    timeout 900 blender -b --factory-startup --python art/blender/wine-glass.py -- \\
        --out frontend/public/models/objects/wine-glass.glb
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

COLOURS = {
    "glass": "#A9C0BE",
    "glass-rim": "#D8E4E0",
    "wine": "#7A2838",
    "wine-top": "#983648",
}

SIDES = 12
WALL = 0.0024

BOWL_OUT = [
    (0.095, 0.012),
    (0.105, 0.026),
    (0.122, 0.036),
    (0.142, 0.038),
    (0.164, 0.035),
    (0.184, 0.031),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _bowl_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(BOWL_OUT, BOWL_OUT[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return BOWL_OUT[-1][1]


def _lathe(body: Body, profile: list[tuple[float, float]], part: str, sides: int = SIDES) -> None:
    bm = body.bm
    slot = _slot(body, part)
    rings = []
    for y, r in profile:
        if r == 0:
            rings.append([bm.verts.new(blender((0.0, y, 0.0)))])
            continue
        rings.append(
            [
                bm.verts.new(
                    blender((r * math.sin(2 * math.pi * k / sides), y, r * math.cos(2 * math.pi * k / sides)))
                )
                for k in range(sides)
            ]
        )
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                quad = (a[0], b[j], b[k])
            elif len(b) == 1:
                quad = (a[k], a[j], b[0])
            else:
                quad = (a[k], a[j], b[j], b[k])
            face = bm.faces.new(quad)
            face.material_index = slot
            face.smooth = False


def _wine_fill(body: Body, y0: float, y1: float) -> None:
    """Wine filling the bowl from `y0` to `y1`, both an outer shell just proud of the glass and
    a slightly brighter meniscus disc inside so it reads cleanly from every angle."""
    off = 0.0009
    mid = [(y, _bowl_r(y) + off) for y, _ in BOWL_OUT if y0 < y < y1]
    r0 = _bowl_r(y0) + off
    r1 = _bowl_r(y1) + off
    _lathe(body, [(y0, r0 - 0.0005), (y0, r0), *mid, (y1, r1), (y1, r1 - 0.0005)], "wine")
    r_in = max(0.004, _bowl_r(y1) - WALL - 0.0004)
    _lathe(body, [(y1, r_in), (y1 + 0.001, 0.0)], "wine-top")


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Foot, slender stem, and outer tulip bowl.
    stem = [
        (0.0, 0.0),
        (0.0, 0.032),
        (0.005, 0.031),
        (0.010, 0.011),
        (0.018, 0.0055),
        (0.088, 0.0050),
    ]
    _lathe(body, [*stem, *BOWL_OUT], "glass")
    rim_y, rim_r = BOWL_OUT[-1]
    _lathe(body, [(rim_y, rim_r), (rim_y, rim_r - WALL)], "glass-rim")
    inside = [(y, max(0.004, r - WALL)) for y, r in BOWL_OUT[1:]]
    _lathe(body, [(rim_y, rim_r - WALL), *reversed(inside), (0.102, 0.0)], "glass")
    return body.finish("wine-glass")


def build_state(mats: dict[str, bpy.types.Material], parent: bpy.types.Object, name: str, y0: float, y1: float) -> bpy.types.Object:
    body = Body(mats)
    _wine_fill(body, y0, y1)
    obj = body.finish(name)
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the wine glass prop with full/half/empty states (object/wine-glass).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state(mats, root, "state_full", 0.103, 0.150)
    build_state(mats, root, "state_half", 0.103, 0.128)
    build_state(mats, root, "state_empty", 0.103, 0.110)
    anchor("anchor_grip", (0.0, 0.075, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
