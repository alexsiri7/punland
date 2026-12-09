"""Pub plate of chunky chips with meal states, object/plate-of-chips (#584): cream stoneware
plate with bevelled rim, spray-teal heritage pinstripe, and recessed well (matching object/plate),
`state_full` (generous mound of chamfered chunky golden pub chips + glossy ketchup dollop + real
3-tine fork & dinner knife), `state_half` (half-eaten scattered chips + cutlery), and
`state_empty` (golden crumbs, ketchup smear, and resting cutlery), plus `anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/plate-of-chips.py -- \\
        --out frontend/public/models/objects/plate-of-chips.glb \\
        [--previews docs/screenshots/blender/plate-of-chips]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed

COLOURS = {
    "ceramic": "#EFECE4",
    "ceramic-shade": "#D9D2C4",
    "ceramic-rim": "#5FA39A",
    "chip": "#DDA844",
    "chip-crisp": "#BE7E2C",
    "ketchup": "#C8483B",
    "ketchup-hi": "#E46A5A",
    "silver": "#B4B1BC",
    "silver-dark": "#7B7884",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_bands(
    body: Body,
    cx: float,
    cz: float,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 16,
) -> None:
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((cx, y, cz)))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender((cx + r * math.sin(2 * math.pi * k / sides), y, cz + r * math.cos(2 * math.pi * k / sides)))
                    )
                    for k in range(sides)
                ]
            )
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        slot = _slot(body, profile[idx][2])
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False


def _chip(
    body: Body,
    pos: tuple[float, float, float],
    rot: tuple[float, float, float],
    length: float,
    crisp: bool = False,
) -> None:
    """Hand-cut chunky British pub chip with slightly tapered/skewed organic ends (never a raw cube)."""
    p = placed(turn=rot, move=pos)
    hl = length * 0.5
    hw, hh = 0.0082, 0.0062
    part = "chip-crisp" if crisp else "chip"
    body.hull(
        [
            # Slightly asymmetric hand-cut taper at each end so chips catch the toon ramp crisply.
            p((-hw * 0.90, -hh, -hl)),
            p((hw * 0.95, -hh * 0.92, -hl * 0.94)),
            p((hw * 0.82, hh * 0.95, -hl * 0.96)),
            p((-hw * 0.85, hh, -hl * 0.92)),
            p((-hw, -hh * 0.94, hl * 0.95)),
            p((hw * 0.88, -hh, hl)),
            p((hw * 0.80, hh, hl * 0.92)),
            p((-hw * 0.92, hh * 0.90, hl * 0.96)),
        ],
        part,
    )


def _cutlery(
    body: Body,
    fork_x: float,
    fork_z: float,
    fork_yaw: float,
    knife_x: float,
    knife_z: float,
    knife_yaw: float,
    y: float,
) -> None:
    """Sculpted 3-tine silver fork & tapered dinner knife."""
    pf: Place = placed(turn=(0, fork_yaw, 0), move=(fork_x, y, fork_z))
    # Fork handle & shoulder
    body.hull(
        [
            pf((-0.0048, 0.000, -0.064)),
            pf((0.0048, 0.000, -0.064)),
            pf((0.0040, 0.0042, -0.062)),
            pf((-0.0040, 0.0042, -0.062)),
            pf((-0.0028, 0.000, 0.014)),
            pf((0.0028, 0.000, 0.014)),
            pf((0.0024, 0.0040, 0.014)),
            pf((-0.0024, 0.0040, 0.014)),
        ],
        "silver",
    )
    body.hull(
        [
            pf((-0.0028, 0.000, 0.012)),
            pf((0.0028, 0.000, 0.012)),
            pf((0.0024, 0.0040, 0.012)),
            pf((-0.0024, 0.0040, 0.012)),
            pf((-0.0096, 0.001, 0.030)),
            pf((0.0096, 0.001, 0.030)),
            pf((0.0090, 0.0046, 0.030)),
            pf((-0.0090, 0.0046, 0.030)),
        ],
        "silver",
    )
    for tx in (-0.0068, 0.0, 0.0068):
        body.hull(
            [
                pf((tx - 0.0018, 0.001, 0.028)),
                pf((tx + 0.0018, 0.001, 0.028)),
                pf((tx + 0.0015, 0.0046, 0.028)),
                pf((tx - 0.0015, 0.0046, 0.028)),
                pf((tx - 0.0009, 0.0035, 0.058)),
                pf((tx + 0.0009, 0.0035, 0.058)),
                pf((tx + 0.0008, 0.0058, 0.058)),
                pf((tx - 0.0008, 0.0058, 0.058)),
            ],
            "silver",
        )

    # Knife handle & tapered blade
    pk: Place = placed(turn=(0, knife_yaw, 0), move=(knife_x, y, knife_z))
    body.hull(
        [
            pk((-0.0052, 0.000, -0.064)),
            pk((0.0052, 0.000, -0.064)),
            pk((0.0044, 0.0050, -0.062)),
            pk((-0.0044, 0.0050, -0.062)),
            pk((-0.0040, 0.000, 0.004)),
            pk((0.0040, 0.000, 0.004)),
            pk((0.0034, 0.0046, 0.004)),
            pk((-0.0034, 0.0046, 0.004)),
        ],
        "silver-dark",
    )
    body.hull(
        [
            pk((-0.0038, 0.001, 0.002)),
            pk((0.0038, 0.001, 0.002)),
            pk((0.0034, 0.0036, 0.002)),
            pk((-0.0034, 0.0036, 0.002)),
            pk((-0.0060, 0.001, 0.050)),
            pk((0.0050, 0.001, 0.058)),
            pk((0.0018, 0.0024, 0.064)),
            pk((-0.0032, 0.0024, 0.062)),
        ],
        "silver",
    )


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Stoneware pub dinner plate (26.6 cm diameter, resting on y = 0) matching object/plate.
    add_lathe_bands(
        body,
        0.0,
        0.0,
        [
            (0.0000, 0.000, "ceramic-shade"),
            (0.0000, 0.080, "ceramic-shade"),
            (0.0070, 0.094, "ceramic"),
            (0.0205, 0.128, "ceramic"),
            (0.0255, 0.133, "ceramic-rim"),
            (0.0278, 0.133, "ceramic-rim"),
            (0.0278, 0.124, "ceramic-rim"),
            (0.0242, 0.120, "ceramic"),
            (0.0150, 0.092, "ceramic-shade"),
            (0.0130, 0.082, "ceramic"),
            (0.0130, 0.000, "ceramic"),
        ],
        sides=18,
    )
    return body.finish("plate-of-chips")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Generous pub mound of chunky golden chips (18 layered chips).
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
    # Glossy ketchup dollop in a small white china dipping ramekin on the front-right!
    add_lathe_bands(
        body,
        0.054,
        0.034,
        [
            (0.0130, 0.024, "ceramic-shade"),
            (0.0150, 0.026, "ceramic"),
            (0.0310, 0.028, "ceramic"),
            (0.0325, 0.025, "ceramic-rim"),
            (0.0305, 0.024, "ceramic"),
            (0.0285, 0.024, "ketchup"),
            (0.0325, 0.016, "ketchup"),
            (0.0348, 0.007, "ketchup-hi"),
            (0.0355, 0.000, "ketchup-hi"),
        ],
        sides=12,
    )
    _cutlery(body, 0.088, -0.010, -7, 0.106, 0.002, -11, 0.026)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_half(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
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
    # Half-dipped ramekin of ketchup.
    add_lathe_bands(
        body,
        0.054,
        0.034,
        [
            (0.0130, 0.024, "ceramic-shade"),
            (0.0150, 0.026, "ceramic"),
            (0.0310, 0.028, "ceramic"),
            (0.0325, 0.025, "ceramic-rim"),
            (0.0240, 0.023, "ceramic"),
            (0.0230, 0.023, "ketchup"),
            (0.0248, 0.012, "ketchup"),
            (0.0252, 0.000, "ketchup"),
        ],
        sides=10,
    )
    _cutlery(body, 0.084, -0.006, -14, 0.100, 0.006, -18, 0.025)
    obj = body.finish("state_half")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Scattered golden crumbs across the empty plate.
    crumbs = [
        (-0.042, 0.014, -0.018, 0.007, False),
        (-0.018, 0.014, 0.024, 0.006, True),
        (0.014, 0.014, -0.032, 0.008, False),
        (-0.028, 0.014, 0.004, 0.005, True),
        (0.026, 0.014, 0.012, 0.006, False),
        (-0.004, 0.014, -0.010, 0.006, True),
        (0.008, 0.014, 0.036, 0.005, False),
    ]
    for i, (x, y, z, s, crisp) in enumerate(crumbs):
        p = placed(turn=(0, i * 37, 0), move=(x, y, z))
        box(body, (-s, 0.0, -s * 0.7), (s, s * 0.65, s * 0.7), "chip-crisp" if crisp else "chip", place=p)
    # Nearly empty ketchup ramekin with red smudge at bottom.
    add_lathe_bands(
        body,
        0.054,
        0.034,
        [
            (0.0130, 0.024, "ceramic-shade"),
            (0.0150, 0.026, "ceramic"),
            (0.0310, 0.028, "ceramic"),
            (0.0325, 0.025, "ceramic-rim"),
            (0.0180, 0.022, "ceramic"),
            (0.0175, 0.022, "ketchup"),
            (0.0182, 0.000, "ketchup"),
        ],
        sides=10,
    )
    # Fork & knife laid together across the finished plate (pub "I'm done" etiquette).
    _cutlery(body, 0.006, 0.006, -36, 0.026, -0.008, -36, 0.016)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the plate of chips prop with full/half/empty states (object/plate-of-chips).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    s_full = build_state_full(mats, root)
    s_half = build_state_half(mats, root)
    s_empty = build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.014, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_half, s_empty) for p in o.data.polygons)
    print(f"plate-of-chips: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        for o in (s_half, s_empty):
            o.hide_render = True
        turnaround(root, folder, 0.32)
        centre = blender((0.0, 0.032, 0.0))
        cam = camera("above", centre + blender((0.0, 0.95, 0.95)), centre, ortho=0.34)
        root.rotation_euler = (0.0, 0.0, math.radians(-24))
        render(os.path.join(folder, "above.png"), cam)
        for name, shown in (("state-half", s_half), ("state-empty", s_empty)):
            for o in (s_full, s_half, s_empty):
                o.hide_render = o is not shown
            render(os.path.join(folder, f"{name}.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
