"""The champagne flute with drink states, object/champagne-flute (#584): a tall narrow celebratory
flute with `state_full`, `state_half`, and `state_empty` child nodes and `anchor_grip` at the
stem. Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF
axes.

    timeout 900 blender -b --factory-startup --python art/blender/champagne-flute.py -- \\
        --out frontend/public/models/objects/champagne-flute.glb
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
    "glass": "#B2C8C6",
    "glass-rim": "#E2ECEA",
    "champagne": "#E3C58A",
    "bubbles": "#F4EFE4",
}

SIDES = 12
WALL = 0.0022

FLUTE_OUT = [
    (0.095, 0.009),
    (0.110, 0.017),
    (0.135, 0.022),
    (0.175, 0.024),
    (0.218, 0.023),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _flute_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(FLUTE_OUT, FLUTE_OUT[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return FLUTE_OUT[-1][1]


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


def _fill(body: Body, y0: float, y1: float, foam: float = 0.0) -> None:
    off = 0.0008
    mid = [(y, _flute_r(y) + off) for y, _ in FLUTE_OUT if y0 < y < y1]
    r0, r1 = _flute_r(y0) + off, _flute_r(y1) + off
    _lathe(body, [(y0, r0 - 0.0004), (y0, r0), *mid, (y1, r1), (y1, r1 - 0.0004)], "champagne")
    top_y = y1
    if foam > 0:
        y2 = y1 + foam
        r2 = _flute_r(y2) + off + 0.0001
        _lathe(body, [(y1, r1 - 0.0004), (y1, r1 + 0.0001), (y2, r2), (y2, r2 - 0.0004)], "bubbles")
        top_y = y2
    r_in = max(0.003, _flute_r(top_y) - WALL - 0.0003)
    _lathe(body, [(top_y, r_in), (top_y + 0.001, 0.0)], "bubbles" if foam > 0 else "champagne")


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    stem = [
        (0.0, 0.0),
        (0.0, 0.028),
        (0.005, 0.027),
        (0.010, 0.009),
        (0.018, 0.0045),
        (0.090, 0.0042),
    ]
    _lathe(body, [*stem, *FLUTE_OUT], "glass")
    rim_y, rim_r = FLUTE_OUT[-1]
    _lathe(body, [(rim_y, rim_r), (rim_y, rim_r - WALL)], "glass-rim")
    inside = [(y, max(0.003, r - WALL)) for y, r in FLUTE_OUT[1:]]
    _lathe(body, [(rim_y, rim_r - WALL), *reversed(inside), (0.104, 0.0)], "glass")
    return body.finish("champagne-flute")


def build_state(
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    name: str,
    y0: float,
    y1: float,
    foam: float = 0.0,
) -> bpy.types.Object:
    body = Body(mats)
    _fill(body, y0, y1, foam=foam)
    obj = body.finish(name)
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the champagne flute prop with full/half/empty states (object/champagne-flute).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state(mats, root, "state_full", 0.105, 0.194, foam=0.009)
    build_state(mats, root, "state_half", 0.105, 0.154, foam=0.004)
    build_state(mats, root, "state_empty", 0.105, 0.114, foam=0.0)
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
