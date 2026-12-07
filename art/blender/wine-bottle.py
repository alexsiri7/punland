"""The pub wine bottle with full/empty states, object/wine-bottle (#584): a dark-green Bordeaux
bottle with a cream-and-crimson house label, `state_full` (sealed gold foil capsule + cork +
full wine shimmer band), and `state_empty` (uncorked open dark neck + torn lower foil collar),
plus `anchor_grip` at mid-body. Built from scratch every run, <= 2,000 tris total, origin at
base centre (y = 0), glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/wine-bottle.py -- \\
        --out frontend/public/models/objects/wine-bottle.glb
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
    "bottle": "#2B4638",
    "bottle-dark": "#1E3028",
    "label": "#D9CDB4",
    "label-band": "#C8483B",
    "gold": "#E3C58A",
    "foil": "#7A2838",
    "cork": "#C99A54",
    "wine": "#581C28",
}

SIDES = 14


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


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


def _front_arc(body: Body, y0: float, y1: float, r: float, span: float, part: str, steps: int = 8) -> None:
    """A flat curved label panel on the +Z front of the bottle."""
    bm = body.bm
    slot = _slot(body, part)
    bot, top = [], []
    for i in range(steps + 1):
        t = -span * 0.5 + span * i / steps
        x, z = r * math.sin(t), r * math.cos(t)
        bot.append(bm.verts.new(blender((x, y0, z))))
        top.append(bm.verts.new(blender((x, y1, z))))
    for i in range(steps):
        f = bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        f.material_index = slot
        f.smooth = False


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Classic dark-green Bordeaux wine bottle up to the neck lip (0.29 m tall).
    _lathe(
        body,
        [
            (0.000, 0.0),
            (0.000, 0.036),
            (0.008, 0.038),
            (0.180, 0.038),
            (0.198, 0.036),
            (0.214, 0.024),
            (0.228, 0.015),
            (0.278, 0.014),
            (0.282, 0.0165),
            (0.292, 0.0165),
            (0.294, 0.0155),
            (0.294, 0.011),
            (0.268, 0.010),
            (0.268, 0.0),
        ],
        "bottle",
    )
    # Front cream vintage label with crimson stripe and gold crest bar.
    _front_arc(body, 0.056, 0.148, 0.0390, math.pi * 0.85, "label")
    _front_arc(body, 0.062, 0.082, 0.0396, math.pi * 0.82, "label-band")
    _front_arc(body, 0.128, 0.138, 0.0396, math.pi * 0.60, "gold")
    _front_arc(body, 0.095, 0.118, 0.0396, math.pi * 0.44, "label-band")
    return body.finish("wine-bottle")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Intact burgundy foil capsule over the neck + gold trim ring + cork flush at top.
    _lathe(
        body,
        [
            (0.242, 0.0148),
            (0.242, 0.0154),
            (0.277, 0.0150),
            (0.281, 0.0174),
            (0.293, 0.0174),
            (0.295, 0.0150),
            (0.295, 0.0112),
        ],
        "foil",
    )
    _lathe(body, [(0.244, 0.0156), (0.249, 0.0156)], "gold")
    # Seated cork visible in top seal.
    _lathe(body, [(0.292, 0.0112), (0.298, 0.0110), (0.298, 0.0)], "cork")
    # Subtle deep-red fill ring just under the neck to reinforce fullness.
    _lathe(body, [(0.228, 0.0152), (0.241, 0.0150)], "wine")
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Torn lower foil collar only (cork gone, dark hollow mouth exposed at top).
    _lathe(
        body,
        [
            (0.242, 0.0148),
            (0.242, 0.0154),
            (0.260, 0.0152),
            (0.260, 0.0144),
        ],
        "foil",
    )
    _lathe(body, [(0.244, 0.0156), (0.248, 0.0156)], "gold")
    # Dark inner neck mouth indicator (uncorked empty bottle).
    _lathe(body, [(0.288, 0.0108), (0.293, 0.0108), (0.293, 0.0)], "bottle-dark")
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the wine bottle prop with full/empty states (object/wine-bottle).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state_full(mats, root)
    build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.135, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
