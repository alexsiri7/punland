"""The pub pint glass with drink states, object/pint (#584): a nonic British pub pint glass
with `state_full` (amber ale + tall creamy foam head), `state_half` (half-drunk ale + lacing),
and `state_empty` (dregs + foam lacing rings), plus `anchor_grip` for carrying. Built from
scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/pint.py -- \\
        --out frontend/public/models/objects/pint.glb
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
    "beer": "#C98532",
    "foam": "#F0EAE0",
}

SIDES = 12
WALL = 0.0032
FOOT = 0.015

OUTSIDE = [
    (0.000, 0.029),
    (0.012, 0.030),
    (0.105, 0.038),
    (0.118, 0.043),
    (0.128, 0.043),
    (0.138, 0.040),
    (0.158, 0.042),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _radius(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(OUTSIDE, OUTSIDE[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return OUTSIDE[-1][1]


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


def _band(body: Body, y0: float, y1: float, part: str, offset: float = 0.0009, sides: int = SIDES) -> None:
    """An outer liquid/foam band sitting just proud of the glass so flat toon shading reads the fill level."""
    r0 = _radius(y0) + offset
    r1 = _radius(y1) + offset
    mid_points = [(y, _radius(y) + offset) for y, _ in OUTSIDE if y0 < y < y1]
    prof = [(y0, r0 - 0.0005), (y0, r0), *mid_points, (y1, r1), (y1, r1 - 0.0005)]
    _lathe(body, prof, part, sides=sides)


def _lacing(body: Body, y: float, start: float, span: float, drips: int, sides: int = SIDES) -> None:
    bm = body.bm
    slot = _slot(body, "foam")
    steps = max(4, round(sides * 1.5 * span))
    top, bottom = [], []
    for i in range(steps + 1):
        u = i / steps
        t = start + 2 * math.pi * span * u
        thick = 0.0038 * math.sin(math.pi * u) + 0.0012
        drip = 0.009 * max(0.0, math.cos(math.pi * drips * u * 2)) ** 6 * math.sin(math.pi * u)
        y_top = y + 0.0014 * math.sin(7 * t)
        y_bot = y_top - thick - drip
        for out, h in ((top, y_top), (bottom, y_bot)):
            r = _radius(h) + 0.0010
            out.append(bm.verts.new(blender((r * math.sin(t), h, r * math.cos(t)))))
    for i in range(steps):
        face = bm.faces.new((bottom[i], bottom[i + 1], top[i + 1], top[i]))
        face.material_index = slot
        face.smooth = False


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    rim = OUTSIDE[-1][0]
    inside = [(y, r - WALL) for y, r in OUTSIDE if y > FOOT]
    _lathe(body, [(0.0, 0.0), *OUTSIDE], "glass")
    _lathe(body, [(rim, OUTSIDE[-1][1]), (rim, OUTSIDE[-1][1] - WALL)], "glass-rim")
    _lathe(body, [(rim, OUTSIDE[-1][1] - WALL), *reversed(inside), (FOOT, 0.025), (FOOT, 0.0)], "glass")
    return body.finish("pint")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Amber ale filling the glass up to 0.138 m, visible both from outside and inside.
    _band(body, FOOT, 0.138, "beer")
    _band(body, 0.138, 0.158, "foam", offset=0.0010)
    # Domed frothy creamy head proud of the rim.
    r_rim = OUTSIDE[-1][1] - WALL * 0.4
    _lathe(
        body,
        [(0.155, r_rim), (0.163, r_rim + 0.001), (0.169, r_rim * 0.72), (0.172, 0.0)],
        "foam",
    )
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_half(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    y_beer = 0.082
    y_foam = 0.094
    _band(body, FOOT, y_beer, "beer")
    _band(body, y_beer, y_foam, "foam", offset=0.0010)
    # Interior beer + foam top disc at half height.
    r_in = _radius(y_foam) - WALL - 0.0005
    _lathe(body, [(y_foam, r_in), (y_foam + 0.003, r_in * 0.65), (y_foam + 0.004, 0.0)], "foam")
    # Foam lacing clinging above the drink line.
    _lacing(body, 0.125, 0.8, 0.65, 3)
    obj = body.finish("state_half")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    dregs = FOOT + 0.009
    # Last finger of ale + foam skin at the bottom, visible from outside and above.
    _band(body, FOOT - 0.001, dregs, "beer")
    _band(body, dregs, dregs + 0.004, "foam", offset=0.0010)
    _lathe(body, [(dregs + 0.001, 0.025), (dregs + 0.003, 0.016), (dregs + 0.004, 0.0)], "foam")
    _lacing(body, 0.068, 0.5, 0.6, 2)
    _lacing(body, 0.112, 2.6, 0.7, 3)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the pint glass prop with full/half/empty states (object/pint).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state_full(mats, root)
    build_state_half(mats, root)
    build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.080, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
