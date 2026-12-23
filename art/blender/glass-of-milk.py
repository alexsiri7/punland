"""The Milktini prop, object/glass-of-milk: Nina's signature house Milktini from The Three Crows
bar (items.json: glass-of-milk). Sleek transparent V-shaped martini cocktail glass resting on a
cream-and-teal pub coaster, filled with shaken frothy cream, topped with an airy foam cap, and
garnished with a tiny silvery pickled anchovy speared on a wooden cocktail stick resting across
the rim.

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

import bpy
from mathutils import Vector

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed

OPAQUE_COLOURS = {
    "cream": "#F4EFE4",         # shaken frothy cream body
    "foam": "#FFFDF8",          # airy bright white shaken froth cap
    "coaster": "#D9CDB4",       # STYLE.md flyer paper pub coaster
    "rim": "#5FA39A",           # STYLE.md spray-teal coaster accent ring
    "stick": "#D4A76A",         # wooden cocktail pick
    "stick-tip": "#C8483B",     # red cocktail-pick bead at the top end
    "anchovy": "#6E8294",       # silvery-blue pickled anchovy back
    "anchovy-belly": "#BCC7CF", # pale silver anchovy belly
    "anchovy-eye": "#1E2228",   # tiny dark anchovy eye
}

GLASS_COLOURS = {
    "glass": ("#C4DFDD", 0.24),       # cool-tinted clear martini glass bowl
    "glass-stem": ("#B2D0CE", 0.48),  # solid glass stem & foot
    "glass-rim": ("#EEF8F7", 0.62),   # crisp luminous upper martini lip
    "bulb": ("#F8FCFA", 0.90),        # shadow-free flat specular highlight ribbon
}

SIDES = 18
COASTER_H = 0.0045
WALL = 0.0028

# Outer martini glass profile (y above floor, radius) resting cleanly atop the coaster.
# Foot -> slender stem -> flared V-bowl -> crisp rim.
GLASS_OUT: list[tuple[float, float]] = [
    (COASTER_H + 0.000, 0.036),
    (COASTER_H + 0.004, 0.036),
    (COASTER_H + 0.009, 0.012),
    (COASTER_H + 0.015, 0.0055),
    (COASTER_H + 0.082, 0.0050),
    (COASTER_H + 0.092, 0.0095),
    (COASTER_H + 0.106, 0.022),
    (COASTER_H + 0.140, 0.047),
    (COASTER_H + 0.168, 0.064),
    (COASTER_H + 0.172, 0.065),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _glass_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(GLASS_OUT, GLASS_OUT[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return GLASS_OUT[-1][1]


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
) -> None:
    """Flat-shaded surface of revolution where each segment `(y, r, part)` takes its lower ring's
    material."""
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
        r = _glass_r(y) + offset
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


def build_garnish(body: Body) -> None:
    """Wooden cocktail stick resting diagonally across the martini rim with a red finial bead
    and a tiny curved silvery anchovy speared through the middle."""
    # Place the cocktail stick tilted across the rim from inside-left to proud-right.
    stick_y = COASTER_H + 0.166
    stick_place = placed(turn=(0.0, 12.0, -32.0), move=(0.010, stick_y, 0.008))

    # Slender cocktail pick (length ~11 cm, radius 1.5 mm).
    lathe(
        body,
        [
            (-0.055, 0.0002),
            (-0.048, 0.0015),
            (0.050, 0.0016),
            (0.054, 0.0005),
        ],
        "stick",
        stick_place,
        sides=6,
    )
    # Little red cocktail-pick bead at the upper tip.
    lathe(
        body,
        [
            (0.050, 0.000),
            (0.052, 0.0038),
            (0.056, 0.0044),
            (0.060, 0.0034),
            (0.062, 0.000),
        ],
        "stick-tip",
        stick_place,
        sides=8,
    )

    # Tiny pickled anchovy speared near the middle of the stick, slightly curled.
    fish_place = placed(turn=(12.0, 22.0, -18.0), move=(0.012, stick_y + 0.006, 0.010))
    # Fish body along local X (head at -X, forked tail at +X).
    fish_axis = placed(turn=(0.0, 0.0, -90.0), move=(0.0, 0.0, 0.0))

    def fp(pt: tuple[float, float, float]) -> tuple[float, float, float]:
        return fish_place(fish_axis(pt))

    lathe(
        body,
        [
            (-0.022, 0.000),
            (-0.018, 0.0042),
            (-0.010, 0.0065),
            (0.002, 0.0068),
            (0.012, 0.0045),
            (0.020, 0.0022),
            (0.024, 0.000),
        ],
        "anchovy",
        fp,
        sides=8,
    )
    # Pale silver belly stripe underneath the anchovy.
    box(body, (-0.014, -0.0068, -0.0035), (0.012, -0.0032, 0.0035), "anchovy-belly", fish_place)
    # Forked tail fin at +X (two-sided via thin extruded box fins in fish_place coordinates).
    box(body, (0.018, 0.000, -0.0012), (0.029, 0.0075, 0.0012), "anchovy", fish_place)
    box(body, (0.018, -0.0075, -0.0012), (0.029, 0.000, 0.0012), "anchovy", fish_place)
    # Tiny dark eye on both sides of the head.
    for sz in (-1, 1):
        box(body, (-0.016, 0.001, sz * 0.0038), (-0.013, 0.0038, sz * 0.0052), "anchovy-eye", fish_place)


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

    # 2. Shaken frothy cream nestled cleanly inside the martini V-bowl with a soft mounded foam cap.
    y_bot = COASTER_H + 0.100
    y_mid = COASTER_H + 0.132
    y_top = COASTER_H + 0.155
    r_bot = max(0.004, _glass_r(y_bot) - WALL - 0.0012)
    r_mid = _glass_r(y_mid) - WALL - 0.0012
    r_top = _glass_r(y_top) - WALL - 0.0012
    cream_prof = [
        (y_bot, 0.0000, "cream"),
        (y_bot, r_bot, "cream"),
        (y_mid, r_mid, "cream"),
        (y_top - 0.003, r_top, "cream"),
        (y_top + 0.002, r_top * 0.99, "foam"),
        (y_top + 0.006, r_top * 0.72, "foam"),
        (y_top + 0.0085, r_top * 0.35, "foam"),
        (y_top + 0.0092, 0.0000, "foam"),
    ]
    add_lathe_bands(body, cream_prof, sides=SIDES)

    # 3. Cocktail stick & tiny anchovy garnish across the rim.
    build_garnish(body)

    return body.finish("glass-of-milk")


def build_glass() -> bpy.types.Object:
    """Separate transparent martini glass mesh (stem, foot, V-bowl, specular highlights) so
    Three.js disables shadow casting on the glass and blends it cleanly over the cream inside."""
    mats = {k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    rim_y, rim_r = GLASS_OUT[-1]
    glass_prof = [
        (COASTER_H, 0.0000, "glass-stem"),
        (GLASS_OUT[0][0], GLASS_OUT[0][1], "glass-stem"),
        (GLASS_OUT[1][0], GLASS_OUT[1][1], "glass-stem"),
        (GLASS_OUT[2][0], GLASS_OUT[2][1], "glass-stem"),
        (GLASS_OUT[3][0], GLASS_OUT[3][1], "glass-stem"),
        (GLASS_OUT[4][0], GLASS_OUT[4][1], "glass-stem"),
        (GLASS_OUT[5][0], GLASS_OUT[5][1], "glass-stem"),
        (GLASS_OUT[6][0], GLASS_OUT[6][1], "glass"),
        (GLASS_OUT[7][0], GLASS_OUT[7][1], "glass"),
        (GLASS_OUT[8][0], GLASS_OUT[8][1], "glass-rim"),
        (rim_y, rim_r, "glass-rim"),
        (rim_y, rim_r - WALL, "glass-rim"),
        (COASTER_H + 0.148, _glass_r(COASTER_H + 0.148) - WALL, "glass"),
    ]
    add_lathe_bands(body, glass_prof, sides=SIDES)

    # Crisp flat unlit specular reflection ribbons along the conical bowl.
    add_highlight_strip(
        body,
        [
            (COASTER_H + 0.106, -32.0, 3.0),
            (COASTER_H + 0.132, -32.0, 5.2),
            (COASTER_H + 0.158, -32.0, 4.8),
            (COASTER_H + 0.170, -32.0, 2.2),
        ],
    )
    add_highlight_strip(
        body,
        [
            (COASTER_H + 0.118, 42.0, 2.2),
            (COASTER_H + 0.145, 42.0, 2.8),
            (COASTER_H + 0.162, 42.0, 1.6),
        ],
    )
    return body.finish("glass-of-milk-glass")


def main() -> None:
    args = arguments("Build the Milktini prop (object/glass-of-milk).")
    empty_scene()
    root = build_opaque()
    glass = build_glass()
    glass.parent = root
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, glass) for p in o.data.polygons)
    print(f"glass-of-milk (Milktini): {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(root, folder, 0.26)
        centre = blender((0.0, 0.10, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.95)), centre, ortho=0.26)
        root.rotation_euler = (0.0, 0.0, math.radians(-28))
        render(os.path.join(folder, "above.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
