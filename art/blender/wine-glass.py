"""The pub wine glass with drink states, object/wine-glass (#584): an angular indie-dusk stemmed
Bordeaux wine glass with transparent glass bowl, crisp bevelled foot & knop stem, specular
highlight ribbons, and `state_full`, `state_half`, `state_empty` child nodes cleanly inside the
bowl, plus `anchor_grip` at the stem.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/wine-glass.py -- \\
        --out frontend/public/models/objects/wine-glass.glb \\
        [--previews docs/screenshots/blender/wine-glass]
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
    "wine": "#781E32",        # deep velvety ruby red wine
    "wine-top": "#A43048",    # luminous ruby meniscus surface
}

GLASS_COLOURS = {
    "glass": ("#BEDAD8", 0.21),       # clear wine glass bowl
    "glass-stem": ("#B0CECC", 0.50),  # denser refracting glass foot & stem
    "glass-rim": ("#EEF8F7", 0.56),   # crisp luminous rim lip
    "bulb": ("#FAF6F2", 0.90),        # shadow-free unlit glass specular highlight ribbon
}

SIDES = 14
WALL = 0.0022

BOWL_OUT: list[tuple[float, float]] = [
    (0.094, 0.009),
    (0.102, 0.023),
    (0.118, 0.034),
    (0.138, 0.0385),
    (0.160, 0.0365),
    (0.180, 0.0315),
    (0.184, 0.0310),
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
    offset: float = 0.0010,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _bowl_r(y) + offset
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


def _wine_fill(body: Body, y0: float, y1: float) -> None:
    """Ruby wine filling cleanly INSIDE the transparent bowl from y0 to y1."""
    inset = WALL + 0.0007
    mids = [(y, max(0.003, _bowl_r(y) - inset), "wine") for y, _ in BOWL_OUT if y0 < y < y1]
    r0 = max(0.003, _bowl_r(y0) - inset)
    r1 = max(0.004, _bowl_r(y1) - inset)
    prof = [
        (y0, 0.0, "wine"),
        (y0, r0, "wine"),
        *mids,
        (y1 - 0.0015, r1, "wine"),
        (y1 + 0.0010, r1, "wine-top"),
        (y1, r1 * 0.85, "wine-top"),
        (y1 - 0.0008, 0.0, "wine-top"),
    ]
    add_lathe_bands(body, prof, sides=SIDES)


def build_base() -> bpy.types.Object:
    """Root transparent stemmed wine glass mesh (including shadow-free specular highlights)."""
    mats = {k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    rim_y, rim_r = BOWL_OUT[-1]
    stem = [
        (0.000, 0.0000, "glass-stem"),
        (0.000, 0.0320, "glass-stem"),
        (0.003, 0.0330, "glass-stem"),
        (0.006, 0.0300, "glass-stem"),
        (0.011, 0.0115, "glass-stem"),
        (0.018, 0.0052, "glass-stem"),
        (0.082, 0.0046, "glass-stem"),
        # Delicate decorative stem collar knop where stem meets bowl.
        (0.087, 0.0072, "glass-stem"),
        (0.091, 0.0058, "glass-stem"),
    ]
    bowl_outer = [(y, r, "glass-rim" if y >= 0.180 else "glass") for y, r in BOWL_OUT]
    bowl_inner = [
        (rim_y, rim_r - WALL, "glass-rim"),
        (0.160, _bowl_r(0.160) - WALL, "glass"),
        (0.138, _bowl_r(0.138) - WALL, "glass"),
        (0.118, _bowl_r(0.118) - WALL, "glass"),
        (0.102, max(0.004, _bowl_r(0.102) - WALL), "glass"),
        (0.099, 0.0000, "glass"),
    ]
    add_lathe_bands(body, [*stem, *bowl_outer, *bowl_inner], sides=SIDES)
    # Shadow-free curved specular highlights along the tulip bowl.
    add_highlight_strip(
        body,
        [
            (0.108, -34.0, 2.2),
            (0.122, -34.0, 5.2),
            (0.138, -34.0, 6.0),
            (0.158, -34.0, 5.5),
            (0.176, -34.0, 3.0),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.125, -20.0, 1.4),
            (0.144, -20.0, 2.2),
            (0.164, -20.0, 1.4),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.120, 40.0, 2.0),
            (0.136, 40.0, 3.0),
            (0.150, 40.0, 1.5),
        ],
    )
    return body.finish("wine-glass")


def build_state(
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    name: str,
    y0: float,
    y1: float,
) -> bpy.types.Object:
    body = Body(mats)
    _wine_fill(body, y0, y1)
    obj = body.finish(name)
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the wine glass prop with full/half/empty states (object/wine-glass).")
    empty_scene()
    mats = {k: material(k, v) for k, v in OPAQUE_COLOURS.items()}
    root = build_base()
    s_full = build_state(mats, root, "state_full", 0.100, 0.146)
    s_half = build_state(mats, root, "state_half", 0.100, 0.125)
    s_empty = build_state(mats, root, "state_empty", 0.100, 0.108)
    anchor("anchor_grip", (0.0, 0.075, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_half, s_empty) for p in o.data.polygons)
    print(f"wine-glass: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        for o in (s_half, s_empty):
            o.hide_render = True
        turnaround(root, folder, 0.22)
        centre = blender((0.0, 0.10, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.95)), centre, ortho=0.24)
        root.rotation_euler = (0.0, 0.0, math.radians(-28))
        render(os.path.join(folder, "above.png"), cam)
        for name, shown in (("state-half", s_half), ("state-empty", s_empty)):
            for o in (s_full, s_half, s_empty):
                o.hide_render = o is not shown
            render(os.path.join(folder, f"{name}.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
