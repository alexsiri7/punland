"""Pub plate of chunky chips with meal states, object/plate-of-chips (#584): cream stoneware
plate with teal rim pinstripe (matching object/plate), `state_full` (generous mound of chunky
golden pub chips + ketchup blob + cutlery), `state_half` (half-eaten scattered chips + cutlery),
and `state_empty` (plate with golden crumbs, sauce smear, and resting cutlery), plus
`anchor_grip`. Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0),
glTF axes.

    timeout 900 blender -b --factory-startup --python art/blender/plate-of-chips.py -- \\
        --out frontend/public/models/objects/plate-of-chips.glb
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
    "chip": "#D9A446",
    "chip-crisp": "#C08232",
    "ketchup": "#C8483B",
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


def _chip(body: Body, pos: tuple[float, float, float], rot: tuple[float, float, float], length: float, crisp: bool = False) -> None:
    p = placed(turn=rot, move=pos)
    hl = length * 0.5
    box(body, (-0.008, -0.006, -hl), (0.008, 0.006, hl), "chip-crisp" if crisp else "chip", place=p)


def _cutlery(body: Body, fork_x: float, fork_z: float, fork_yaw: float, knife_x: float, knife_z: float, knife_yaw: float, y: float) -> None:
    # Fork: handle + head
    pf = placed(turn=(0, fork_yaw, 0), move=(fork_x, y, fork_z))
    box(body, (-0.004, 0.0, -0.068), (0.004, 0.004, 0.028), "silver", place=pf)
    box(body, (-0.010, 0.0, 0.026), (0.010, 0.004, 0.062), "silver", place=pf)
    # Knife: handle + blade
    pk = placed(turn=(0, knife_yaw, 0), move=(knife_x, y, knife_z))
    box(body, (-0.005, 0.0, -0.068), (0.005, 0.005, 0.006), "silver", place=pk)
    box(body, (-0.007, 0.0, 0.005), (0.006, 0.003, 0.068), "silver", place=pk)


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Stoneware pub dinner plate (26 cm diameter, resting on y = 0).
    _lathe(
        body,
        0.0,
        0.0,
        [
            (0.000, 0.0),
            (0.000, 0.082),
            (0.008, 0.098),
            (0.022, 0.130),
            (0.027, 0.133),
            (0.024, 0.122),
            (0.013, 0.088),
            (0.013, 0.0),
        ],
        "ceramic",
        sides=16,
    )
    # Teal heritage pinstripe around rim.
    _lathe(body, 0.0, 0.0, [(0.0255, 0.128), (0.0275, 0.129), (0.0260, 0.121)], "ceramic-rim", sides=16)
    return body.finish("plate-of-chips")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Generous pub mound of chunky golden chips (20 chips layered in a dome).
    chips = [
        # Bottom layer
        ((-0.036, 0.020, -0.018), (4, 24, 6), 0.072, False),
        ((-0.010, 0.020, -0.030), (-3, 78, 4), 0.070, True),
        ((0.020, 0.020, -0.026), (5, -32, -5), 0.068, False),
        ((-0.044, 0.020, 0.016), (-4, 58, 3), 0.068, True),
        ((-0.014, 0.020, 0.028), (3, -15, 5), 0.074, False),
        ((0.018, 0.020, 0.014), (-5, 42, -4), 0.066, False),
        ((-0.026, 0.021, 0.002), (6, 86, 2), 0.074, True),
        ((0.004, 0.021, -0.004), (-4, 12, -3), 0.072, False),
        # Middle layer
        ((-0.030, 0.032, -0.010), (14, 48, 8), 0.070, False),
        ((-0.004, 0.033, -0.016), (-12, -22, 6), 0.072, True),
        ((0.016, 0.031, 0.002), (16, 65, -8), 0.066, False),
        ((-0.022, 0.033, 0.018), (-10, 14, -6), 0.068, False),
        ((0.002, 0.034, 0.014), (11, -54, 4), 0.070, True),
        ((-0.012, 0.035, 0.000), (-8, 82, -5), 0.072, False),
        # Top crown
        ((-0.018, 0.045, -0.004), (18, 28, -10), 0.068, True),
        ((0.006, 0.046, -0.008), (-16, -40, 12), 0.066, False),
        ((-0.006, 0.047, 0.010), (14, 72, 6), 0.066, False),
        ((-0.002, 0.056, 0.000), (-12, 18, -8), 0.064, True),
    ]
    for pos, rot, length, crisp in chips:
        _chip(body, pos, rot, length, crisp)
    # Glossy ketchup dollop on the side of the plate.
    _lathe(body, 0.058, 0.032, [(0.013, 0.024), (0.019, 0.022), (0.024, 0.012), (0.026, 0.0)], "ketchup", sides=10)
    # Fork & knife on the right rim.
    _cutlery(body, 0.090, -0.008, -6, 0.106, 0.004, -10, 0.026)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_half(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Half-eaten scatter of 7 chips.
    chips = [
        ((-0.032, 0.019, -0.016), (3, 32, 4), 0.066, False),
        ((-0.006, 0.019, -0.022), (-4, 82, -3), 0.062, True),
        ((-0.024, 0.020, 0.016), (5, -24, 5), 0.060, False),
        ((0.012, 0.019, 0.012), (-3, 46, -4), 0.056, False),
        ((-0.014, 0.029, -0.004), (12, 16, -6), 0.064, True),
        ((0.004, 0.028, -0.008), (-10, -48, 8), 0.058, False),
        ((-0.036, 0.019, 0.004), (2, 70, 3), 0.050, True),
    ]
    for pos, rot, length, crisp in chips:
        _chip(body, pos, rot, length, crisp)
    # Smaller half-dipped ketchup smear.
    _lathe(body, 0.056, 0.030, [(0.013, 0.020), (0.017, 0.014), (0.018, 0.0)], "ketchup", sides=8)
    _cutlery(body, 0.084, -0.004, -14, 0.098, 0.008, -18, 0.024)
    obj = body.finish("state_half")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Scattered golden crumbs across the empty plate.
    crumbs = [
        (-0.042, 0.015, -0.018, 0.007, False),
        (-0.018, 0.015, 0.024, 0.006, True),
        (0.014, 0.015, -0.032, 0.008, False),
        (-0.028, 0.015, 0.004, 0.005, True),
        (0.026, 0.015, 0.012, 0.006, False),
        (-0.004, 0.015, -0.010, 0.006, True),
        (0.008, 0.015, 0.036, 0.005, False),
    ]
    for i, (x, y, z, s, crisp) in enumerate(crumbs):
        p = placed(turn=(0, i * 37, 0), move=(x, y, z))
        box(body, (-s, 0.0, -s * 0.7), (s, s * 0.65, s * 0.7), "chip-crisp" if crisp else "chip", place=p)
    # Faint ketchup smear.
    _lathe(body, 0.052, 0.028, [(0.0132, 0.018), (0.0146, 0.012), (0.0150, 0.0)], "ketchup", sides=8)
    # Fork & knife laid together across the finished plate (classic "I'm done" pub etiquette).
    _cutlery(body, 0.016, 0.004, -36, 0.034, -0.008, -36, 0.018)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the plate of chips prop with full/half/empty states (object/plate-of-chips).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    build_state_full(mats, root)
    build_state_half(mats, root)
    build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.014, 0.0))
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
