"""The champagne flute with drink states, object/champagne-flute (#584): a tall narrow celebratory
flute with transparent glass bowl, bevelled foot & collar knop, flat specular highlight ribbon,
effervescent golden champagne with rising bubble pearls inside (`state_full`, `state_half`,
`state_empty`), and `anchor_grip` at the stem.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/champagne-flute.py -- \\
        --out frontend/public/models/objects/champagne-flute.glb \\
        [--previews docs/screenshots/blender/champagne-flute]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Vector

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

OPAQUE_COLOURS = {
    "champagne": "#E6C174",   # rich celebratory golden champagne
    "bubbles": "#F8F4EA",     # fine fizzy mousse & rising pearls
}

GLASS_COLOURS = {
    "glass": ("#C2DFDD", 0.21),       # clear delicate flute bowl
    "glass-stem": ("#B0CECC", 0.50),  # denser refracting glass foot & stem
    "glass-rim": ("#EEF8F7", 0.56),   # bright fine rim lip
    "bulb": ("#FFF8E6", 0.90),        # shadow-free unlit glass specular highlight ribbon
}

SIDES = 12
WALL = 0.0020

FLUTE_OUT: list[tuple[float, float]] = [
    (0.095, 0.0075),
    (0.112, 0.0165),
    (0.140, 0.0220),
    (0.180, 0.0245),
    (0.214, 0.0230),
    (0.218, 0.0226),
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


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
) -> None:
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((0.0, y, 0.0)))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender((r * math.sin(2 * math.pi * k / sides), y, r * math.cos(2 * math.pi * k / sides)))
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


def add_highlight_strip(
    body: Body,
    stations: Sequence[tuple[float, float, float]],
    part: str = "bulb",
    offset: float = 0.0009,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _flute_r(y) + offset
        a0 = math.radians(az_deg - hw_deg)
        a1 = math.radians(az_deg + hw_deg)
        v0 = bm.verts.new(blender((r * math.sin(a0), y, r * math.cos(a0))))
        v1 = bm.verts.new(blender((r * math.sin(a1), y, r * math.cos(a1))))
        pairs.append((v0, v1))
    for (a0, a1), (b0, b1) in zip(pairs, pairs[1:]):
        f = bm.faces.new((a0, a1, b1, b0))
        f.normal_update()
        mid = (a0.co + a1.co + b0.co + b1.co) * 0.25
        if f.normal.dot(Vector((mid.x, mid.y, 0.0))) < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def _add_bubble(body: Body, cx: float, cy: float, cz: float, r: float) -> None:
    """Tiny faceted octahedral bubble pearl rising in the champagne."""
    body.hull(
        [
            (cx + r, cy, cz),
            (cx - r, cy, cz),
            (cx, cy + r * 1.15, cz),
            (cx, cy - r * 1.15, cz),
            (cx, cy, cz + r),
            (cx, cy, cz - r),
        ],
        "bubbles",
    )


def _fill(body: Body, y0: float, y1: float, foam: float = 0.0, bubbles: Sequence[tuple[float, float, float, float]] = ()) -> None:
    """Golden champagne cleanly INSIDE the transparent flute walls."""
    inset = WALL + 0.0006
    mids = [(y, max(0.0025, _flute_r(y) - inset), "champagne") for y, _ in FLUTE_OUT if y0 < y < y1]
    r0 = max(0.0025, _flute_r(y0) - inset)
    r1 = max(0.0030, _flute_r(y1) - inset)
    prof: list[tuple[float, float, str]] = [(y0, 0.0, "champagne"), (y0, r0, "champagne"), *mids, (y1, r1, "champagne")]
    if foam > 0:
        y2 = y1 + foam
        r2 = max(0.0030, _flute_r(y2) - inset)
        prof.extend(
            [
                (y1, r1, "bubbles"),
                (y2, r2, "bubbles"),
                (y2 + 0.0012, r2 * 0.72, "bubbles"),
                (y2 + 0.0016, 0.0, "bubbles"),
            ]
        )
    else:
        prof.append((y1 + 0.0006, 0.0, "champagne"))
    add_lathe_bands(body, prof, sides=SIDES)
    for bx, by, bz, br in bubbles:
        _add_bubble(body, bx, by, bz, br)


def build_base() -> bpy.types.Object:
    """Root transparent champagne flute mesh (including shadow-free specular highlights)."""
    mats = {k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    rim_y, rim_r = FLUTE_OUT[-1]
    stem = [
        (0.000, 0.0000, "glass-stem"),
        (0.000, 0.0280, "glass-stem"),
        (0.003, 0.0290, "glass-stem"),
        (0.006, 0.0265, "glass-stem"),
        (0.011, 0.0095, "glass-stem"),
        (0.018, 0.0044, "glass-stem"),
        (0.086, 0.0040, "glass-stem"),
        # Delicate stem collar knop under the tapered base of the flute.
        (0.090, 0.0064, "glass-stem"),
        (0.093, 0.0052, "glass-stem"),
    ]
    bowl_outer = [(y, r, "glass-rim" if y >= 0.214 else "glass") for y, r in FLUTE_OUT]
    bowl_inner = [
        (rim_y, rim_r - WALL, "glass-rim"),
        (0.180, _flute_r(0.180) - WALL, "glass"),
        (0.140, _flute_r(0.140) - WALL, "glass"),
        (0.112, max(0.003, _flute_r(0.112) - WALL), "glass"),
        (0.102, 0.0000, "glass"),
    ]
    add_lathe_bands(body, [*stem, *bowl_outer, *bowl_inner], sides=SIDES)
    add_highlight_strip(
        body,
        [
            (0.115, -34.0, 2.5),
            (0.145, -34.0, 6.0),
            (0.180, -34.0, 6.4),
            (0.208, -34.0, 4.8),
            (0.215, -34.0, 2.2),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.150, 42.0, 2.2),
            (0.182, 42.0, 3.2),
            (0.202, 42.0, 1.8),
        ],
    )
    return body.finish("champagne-flute")


def build_state(
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    name: str,
    y0: float,
    y1: float,
    foam: float = 0.0,
    bubbles: Sequence[tuple[float, float, float, float]] = (),
) -> bpy.types.Object:
    body = Body(mats)
    _fill(body, y0, y1, foam=foam, bubbles=bubbles)
    obj = body.finish(name)
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the champagne flute prop with full/half/empty states (object/champagne-flute).")
    empty_scene()
    mats = {k: material(k, v) for k, v in OPAQUE_COLOURS.items()}
    root = build_base()
    # Bubble pearls gently hugging the upper mousse & rising stream.
    full_bubbles = (
        (0.006, 0.203, 0.008, 0.0022),
        (-0.007, 0.205, 0.004, 0.0019),
        (0.001, 0.206, -0.006, 0.0020),
        (0.004, 0.174, 0.015, 0.0018),
        (-0.006, 0.156, 0.014, 0.0016),
    )
    half_bubbles = (
        (0.005, 0.160, 0.006, 0.0018),
        (-0.004, 0.161, -0.004, 0.0016),
    )
    s_full = build_state(mats, root, "state_full", 0.104, 0.193, foam=0.009, bubbles=full_bubbles)
    s_half = build_state(mats, root, "state_half", 0.104, 0.153, foam=0.004, bubbles=half_bubbles)
    s_empty = build_state(mats, root, "state_empty", 0.104, 0.114, foam=0.0)
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_half, s_empty) for p in o.data.polygons)
    print(f"champagne-flute: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        for o in (s_half, s_empty):
            o.hide_render = True
        turnaround(root, folder, 0.25)
        centre = blender((0.0, 0.12, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.95)), centre, ortho=0.27)
        root.rotation_euler = (0.0, 0.0, math.radians(-28))
        render(os.path.join(folder, "above.png"), cam)
        for name, shown in (("state-half", s_half), ("state-empty", s_empty)):
            for o in (s_full, s_half, s_empty):
                o.hide_render = o is not shown
            render(os.path.join(folder, f"{name}.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
