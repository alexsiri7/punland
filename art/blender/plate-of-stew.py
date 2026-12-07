"""Pub bowl-plate of hearty stew with meal states, object/plate-of-stew (#584): deep cream
stoneware bowl-plate with teal rim pinstripe (matching object/plate), `state_full` (rich stew,
chunky carrots, potatoes, herbs, crusty bread chunk + spoon), `state_half` (lower stew, fewer
chunks, half bread + spoon), and `state_empty` (crumbs, gravy smear, and resting spoon & fork),
plus `anchor_grip`. Built from scratch every run, <= 2,000 tris total, origin at base centre
(y = 0), glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/plate-of-stew.py -- \\
        --out frontend/public/models/objects/plate-of-stew.glb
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
    "ceramic": "#E8E4DC",
    "ceramic-rim": "#5FA39A",
    "stew": "#5A3320",
    "stew-rich": "#6E4028",
    "carrot": "#C97A3E",
    "potato": "#E3CFA2",
    "herb": "#3E5E44",
    "bread": "#C68D4A",
    "crust": "#8A5428",
    "silver": "#A9A6B2",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _lathe(
    body: Body,
    cx: float,
    cz: float,
    profile: list[tuple[float, float]],
    part: str,
    sides: int = 16,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    rings = []
    for y, r in profile:
        if r == 0:
            rings.append([bm.verts.new(blender((cx, y, cz)))])
            continue
        rings.append(
            [
                bm.verts.new(
                    blender((cx + r * math.sin(2 * math.pi * k / sides), y, cz + r * math.cos(2 * math.pi * k / sides)))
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


def _spoon(body: Body, x: float, y: float, z: float, yaw: float, pitch: float = 0.0) -> None:
    p = placed(turn=(pitch, yaw, 0), move=(x, y, z))
    box(body, (-0.004, 0.0, -0.068), (0.004, 0.004, 0.022), "silver", place=p)
    # Angular spoon bowl.
    box(body, (-0.013, -0.002, 0.020), (0.013, 0.005, 0.056), "silver", place=p)


def _chunk(body: Body, pos: tuple[float, float, float], size: tuple[float, float, float], yaw: float, part: str) -> None:
    p = placed(turn=(0, yaw, 0), move=pos)
    sx, sy, sz = size
    box(body, (-sx, 0.0, -sz), (sx, sy, sz), part, place=p)


def _bread_wedge(body: Body, x: float, y: float, z: float, yaw: float, scale: float = 1.0) -> None:
    p = placed(turn=(6, yaw, -4), move=(x, y, z), scale=scale)
    box(body, (-0.032, 0.0, -0.020), (0.032, 0.024, 0.020), "bread", place=p)
    box(body, (-0.034, 0.022, -0.021), (0.034, 0.030, 0.021), "crust", place=p)


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Deep pub stew bowl-plate (25 cm wide rim, 4.6 cm deep well).
    _lathe(
        body,
        0.0,
        0.0,
        [
            (0.000, 0.0),
            (0.000, 0.072),
            (0.012, 0.088),
            (0.034, 0.104),
            (0.044, 0.125),
            (0.048, 0.127),
            (0.044, 0.114),
            (0.032, 0.095),
            (0.014, 0.076),
            (0.014, 0.0),
        ],
        "ceramic",
        sides=16,
    )
    _lathe(body, 0.0, 0.0, [(0.0465, 0.123), (0.0485, 0.124), (0.0465, 0.115)], "ceramic-rim", sides=16)
    return body.finish("plate-of-stew")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Rich dark stew filling the deep well.
    _lathe(body, 0.0, 0.0, [(0.034, 0.096), (0.037, 0.082), (0.038, 0.0)], "stew", sides=14)
    # Chunky stew pieces: potatoes, carrots, rich meat chunks, and herbs.
    chunks = [
        ((-0.028, 0.033, -0.020), (0.014, 0.015, 0.012), 20, "potato"),
        ((0.018, 0.033, -0.028), (0.013, 0.014, 0.013), 55, "carrot"),
        ((-0.038, 0.033, 0.018), (0.015, 0.014, 0.012), -30, "stew-rich"),
        ((0.006, 0.034, 0.004), (0.015, 0.016, 0.014), 12, "potato"),
        ((-0.010, 0.034, 0.032), (0.012, 0.013, 0.011), 40, "carrot"),
        ((0.034, 0.033, 0.012), (0.013, 0.014, 0.012), -18, "stew-rich"),
        ((-0.004, 0.035, -0.042), (0.011, 0.012, 0.010), 75, "carrot"),
        ((0.024, 0.034, 0.036), (0.012, 0.012, 0.011), 32, "potato"),
        ((-0.018, 0.037, 0.006), (0.008, 0.006, 0.008), 15, "herb"),
        ((0.016, 0.037, -0.008), (0.008, 0.006, 0.007), 62, "herb"),
        ((-0.002, 0.037, 0.020), (0.007, 0.006, 0.008), -25, "herb"),
    ]
    for pos, size, yaw, part in chunks:
        _chunk(body, pos, size, yaw, part)
    # Crusty bread wedge resting on the back-left rim + spoon on the right rim.
    _bread_wedge(body, -0.068, 0.042, -0.045, 32, scale=1.0)
    _spoon(body, 0.088, 0.048, 0.004, -12)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_half(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Lower stew level halfway down the well.
    _lathe(body, 0.0, 0.0, [(0.023, 0.084), (0.025, 0.072), (0.026, 0.0)], "stew", sides=14)
    chunks = [
        ((-0.022, 0.022, -0.012), (0.013, 0.013, 0.011), 25, "potato"),
        ((0.018, 0.022, 0.014), (0.012, 0.012, 0.011), -35, "carrot"),
        ((-0.008, 0.022, 0.026), (0.013, 0.012, 0.011), 50, "stew-rich"),
        ((0.010, 0.024, -0.018), (0.007, 0.005, 0.007), 12, "herb"),
    ]
    for pos, size, yaw, part in chunks:
        _chunk(body, pos, size, yaw, part)
    _bread_wedge(body, -0.068, 0.042, -0.045, 38, scale=0.58)
    _spoon(body, 0.082, 0.046, 0.006, -18)
    obj = body.finish("state_half")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Faint gravy streak at bottom of well.
    _lathe(body, -0.012, 0.008, [(0.0145, 0.044), (0.0158, 0.030), (0.0162, 0.0)], "stew", sides=10)
    # Bread crumbs resting cleanly on the bowl floor and flat outer rim.
    for i, (x, y, z, s, part) in enumerate((
        (-0.088, 0.045, -0.068, 0.006, "bread"),
        (-0.076, 0.045, -0.082, 0.005, "crust"),
        (0.022, 0.015, -0.024, 0.006, "bread"),
        (-0.026, 0.015, 0.026, 0.005, "crust"),
        (-0.042, 0.015, -0.012, 0.005, "bread"),
    )):
        _chunk(body, (x, y, z), (s, s * 0.65, s * 0.75), i * 41, part)
    # Spoon resting flat inside the finished bowl.
    _spoon(body, 0.022, 0.020, 0.004, -34, pitch=5)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the plate of stew prop with full/half/empty states (object/plate-of-stew).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state_full(mats, root)
    build_state_half(mats, root)
    build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.018, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
