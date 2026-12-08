"""The glass of milk prop, object/glass-of-milk: Paws's signature chilled glass of milk from The
Three Crows bar (items.json: glass-of-milk). Transparent open-topped tapered pub tumbler with
heavy glass foot, flat specular highlight ribbons, creamy chilled milk inside (readable from side
and above), resting on a cream-and-teal pub coaster.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/glass-of-milk.py -- \\
        --out frontend/public/models/objects/glass-of-milk.glb \\
        [--previews docs/screenshots/blender/glass-of-milk]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

OPAQUE_COLOURS = {
    "milk": "#F4F1EA",        # chilled creamy milk body
    "milk-top": "#FCFBF7",    # bright cream meniscus surface
    "coaster": "#D9CDB4",     # STYLE.md flyer paper pub coaster
    "rim": "#5FA39A",         # STYLE.md spray-teal coaster accent ring
}

GLASS_COLOURS = {
    "glass": ("#C4DFDD", 0.22),       # cool-tinted clear glass tumbler walls
    "glass-base": ("#B2D0CE", 0.50),  # heavy thick glass tumbler foot
    "glass-rim": ("#EEF8F7", 0.58),   # crisp luminous upper glass lip
    "bulb": ("#F8FCFA", 0.90),        # shadow-free unlit flat glass specular highlight ribbon
}

SIDES = 16
COASTER_H = 0.0045
WALL = 0.0032

# Outer tumbler profile (y above floor, radius) resting cleanly atop the coaster.
TUMBLER_OUT: list[tuple[float, float]] = [
    (COASTER_H + 0.000, 0.034),
    (COASTER_H + 0.004, 0.036),
    (COASTER_H + 0.022, 0.038),
    (COASTER_H + 0.095, 0.044),
    (COASTER_H + 0.162, 0.049),
    (COASTER_H + 0.169, 0.0495),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _tumbler_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(TUMBLER_OUT, TUMBLER_OUT[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return TUMBLER_OUT[-1][1]


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
) -> None:
    """Flat-shaded surface of revolution where each segment `(y, r, part)` takes its lower ring's
    material. Faces point outwards where profile rises and inwards where it descends."""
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
    offset: float = 0.0012,
) -> None:
    """Crisp flat unlit specular reflection ribbon hugging just proud of the outer glass wall."""
    bm = body.bm
    slot = _slot(body, part)
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _tumbler_r(y) + offset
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


def build_opaque() -> bpy.types.Object:
    mats = {k: material(k, v) for k, v in OPAQUE_COLOURS.items()}
    body = Body(mats)

    # 1. Round pub paper coaster (radius 5.0 cm) with bevelled edge and spray-teal heritage ring.
    coaster_prof = [
        (0.0000, 0.0000, "coaster"),
        (0.0000, 0.0485, "coaster"),
        (0.0012, 0.0500, "coaster"),
        (0.0038, 0.0500, "coaster"),
        (COASTER_H, 0.0488, "coaster"),
        (COASTER_H, 0.0445, "rim"),
        (COASTER_H + 0.0004, 0.0445, "rim"),
        (COASTER_H + 0.0004, 0.0390, "rim"),
        (COASTER_H, 0.0390, "coaster"),
        (COASTER_H, 0.0000, "coaster"),
    ]
    add_lathe_bands(body, coaster_prof, sides=16)

    # 2. Chilled milk column nestled cleanly INSIDE the transparent tumbler walls (zero z-fighting!).
    y_bot = COASTER_H + 0.022
    y_top = COASTER_H + 0.143
    r_bot = _tumbler_r(y_bot) - WALL - 0.0008
    r_mid = _tumbler_r((y_bot + y_top) * 0.5) - WALL - 0.0008
    r_top = _tumbler_r(y_top) - WALL - 0.0008
    milk_prof = [
        (y_bot, 0.0000, "milk"),
        (y_bot, r_bot, "milk"),
        ((y_bot + y_top) * 0.5, r_mid, "milk"),
        (y_top - 0.002, r_top, "milk"),
        (y_top + 0.0015, r_top, "milk-top"),       # gentle meniscus climbing the inner glass wall
        (y_top, r_top * 0.88, "milk-top"),
        (y_top - 0.0008, 0.0000, "milk-top"),
    ]
    add_lathe_bands(body, milk_prof, sides=SIDES)
    return body.finish("glass-of-milk")


def build_glass() -> bpy.types.Object:
    """Separate transparent glass tumbler mesh (including shadow-free specular highlights) so
    Three.js disables shadow casting on the glass and blends it smoothly over the milk inside."""
    mats = {k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    rim_y, rim_r = TUMBLER_OUT[-1]
    glass_prof = [
        (COASTER_H, 0.0000, "glass-base"),
        (TUMBLER_OUT[0][0], TUMBLER_OUT[0][1], "glass-base"),
        (TUMBLER_OUT[1][0], TUMBLER_OUT[1][1], "glass-base"),
        (TUMBLER_OUT[2][0], TUMBLER_OUT[2][1], "glass"),
        (TUMBLER_OUT[3][0], TUMBLER_OUT[3][1], "glass"),
        (TUMBLER_OUT[4][0], TUMBLER_OUT[4][1], "glass-rim"),
        (rim_y, rim_r, "glass-rim"),
        (rim_y, rim_r - WALL, "glass-rim"),
        # Inner glass wall descending to just below the milk meniscus (open top reads cleanly!)
        (COASTER_H + 0.135, _tumbler_r(COASTER_H + 0.135) - WALL, "glass"),
    ]
    add_lathe_bands(body, glass_prof, sides=SIDES)
    # Shadow-free flat unlit specular ribbons hugging the upper-left curve + subtle right rim glint.
    add_highlight_strip(
        body,
        [
            (COASTER_H + 0.028, -32.0, 2.2),
            (COASTER_H + 0.055, -32.0, 5.2),
            (COASTER_H + 0.115, -32.0, 5.4),
            (COASTER_H + 0.155, -32.0, 4.6),
            (COASTER_H + 0.165, -32.0, 2.0),
        ],
    )
    add_highlight_strip(
        body,
        [
            (COASTER_H + 0.075, -18.0, 1.4),
            (COASTER_H + 0.125, -18.0, 2.0),
            (COASTER_H + 0.152, -18.0, 1.2),
        ],
    )
    add_highlight_strip(
        body,
        [
            (COASTER_H + 0.036, 42.0, 1.8),
            (COASTER_H + 0.070, 42.0, 2.6),
            (COASTER_H + 0.095, 42.0, 1.4),
        ],
    )
    return body.finish("glass-of-milk-glass")


def main() -> None:
    args = arguments("Build the glass of milk prop (object/glass-of-milk).")
    empty_scene()
    root = build_opaque()
    glass = build_glass()
    glass.parent = root
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, glass) for p in o.data.polygons)
    print(f"glass-of-milk: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(root, folder, 0.24)
        centre = blender((0.0, 0.09, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.95)), centre, ortho=0.25)
        root.rotation_euler = (0.0, 0.0, math.radians(-28))
        render(os.path.join(folder, "above.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
