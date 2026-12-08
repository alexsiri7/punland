"""The pub serving tray, object/tray: a round mahogany pub waitress tray with recessed walnut deck,
open brass gallery rim (matching glass-tray), two cream-and-teal pub coasters, and two foaming
nonic/tulip pints of golden ale in transparent glasses with specular highlights — for Dolly
Partridge's patrol round (#412).

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip_front` for two-handed carrying.

    blender -b --factory-startup --python art/blender/tray.py -- \\
        --out frontend/public/models/objects/tray.glb \\
        [--previews docs/screenshots/blender/tray]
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
    "wood": "#5A3822",
    "wood-dark": "#321E12",
    "brass": "#D2AE6A",
    "brass-dark": "#96733B",
    "paper": "#E4DAC4",
    "coaster-rim": "#5FA39A",
    "beer": "#C9751E",
    "beer-top": "#E09430",
    "froth": "#F4EFE4",
}

GLASS_COLOURS = {
    "glass": ("#BEDAD8", 0.20),
    "glass-base": ("#ABC9C7", 0.48),
    "glass-rim": ("#EAF5F4", 0.56),
    "bulb": ("#FFF8E6", 0.90),
}

PINT_OUT: list[tuple[float, float]] = [
    (0.000, 0.029),
    (0.004, 0.030),
    (0.016, 0.031),
    (0.088, 0.0365),
    (0.118, 0.0432),
    (0.130, 0.0432),
    (0.142, 0.0402),
    (0.158, 0.0420),
]
WALL = 0.0030
FOOT = 0.016


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _pint_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(PINT_OUT, PINT_OUT[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return PINT_OUT[-1][1]


def add_lathe_bands(
    body: Body,
    centre: tuple[float, float, float],
    profile: Sequence[tuple[float, float, str]],
    sides: int = 16,
    wobble: float = 0.0,
    phase: float = 0.0,
) -> None:
    bm = body.bm
    cx, cy, cz = centre
    rings = []
    for idx, (y, r, _) in enumerate(profile):
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((cx, cy + y, cz)))])
        else:
            ring = []
            for k in range(sides):
                t = 2 * math.pi * k / sides
                lift = wobble * math.sin(3 * t + phase + idx) if wobble else 0.0
                ring.append(bm.verts.new(blender((cx + r * math.sin(t), cy + y + lift, cz + r * math.cos(t)))))
            rings.append(ring)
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
    centre: tuple[float, float, float],
    stations: Sequence[tuple[float, float, float]],
    part: str = "bulb",
    offset: float = 0.0010,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    cx, cy, cz = centre
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _pint_r(y) + offset
        a0 = math.radians(az_deg - hw_deg)
        a1 = math.radians(az_deg + hw_deg)
        v0 = bm.verts.new(blender((cx + r * math.sin(a0), cy + y, cz + r * math.cos(a0))))
        v1 = bm.verts.new(blender((cx + r * math.sin(a1), cy + y, cz + r * math.cos(a1))))
        pairs.append((v0, v1))
    b_centre = blender((cx, cy, cz))
    for (a0, a1), (b0, b1) in zip(pairs, pairs[1:]):
        f = bm.faces.new((a0, a1, b1, b0))
        f.normal_update()
        mid = (a0.co + a1.co + b0.co + b1.co) * 0.25 - b_centre
        if f.normal.dot(Vector((mid.x, mid.y, 0.0))) < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def add_full_pint(
    opaque: Body,
    glass: Body,
    cx: float,
    cz: float,
    base_y: float,
    phase: float = 0.0,
) -> None:
    """Adds a pub coaster and a foaming tulip/nonic pint with transparent glass shell."""
    # 1. Cream paper pub coaster with spray-teal outer border ring.
    coaster_h = 0.004
    add_lathe_bands(
        opaque,
        (cx, base_y, cz),
        [
            (0.000, 0.044, "paper"),
            (coaster_h, 0.044, "paper"),
            (coaster_h, 0.040, "coaster-rim"),
            (coaster_h + 0.0005, 0.040, "coaster-rim"),
            (coaster_h + 0.0005, 0.034, "coaster-rim"),
            (coaster_h, 0.034, "paper"),
            (coaster_h, 0.000, "paper"),
        ],
        sides=12,
    )

    at = (cx, base_y + coaster_h, cz)
    rim_y, rim_r = PINT_OUT[-1]
    inset = WALL + 0.0007

    # 2. Opaque amber ale + tall sculpted creamy head cleanly INSIDE the glass.
    add_lathe_bands(
        opaque,
        at,
        [
            (FOOT + 0.001, 0.0, "beer"),
            (FOOT + 0.001, _pint_r(FOOT) - inset, "beer"),
            (0.088, _pint_r(0.088) - inset, "beer"),
            (0.118, _pint_r(0.118) - inset, "beer"),
            (0.130, _pint_r(0.130) - inset, "beer-top"),
            (0.140, _pint_r(0.140) - inset, "froth"),
            (0.156, _pint_r(0.156) - inset, "froth"),
            (0.160, rim_r - 0.0008, "froth"),
            (0.167, rim_r + 0.0010, "froth"),
            (0.173, rim_r * 0.72, "froth"),
            (0.176, 0.0, "froth"),
        ],
        sides=14,
        wobble=0.0008,
        phase=phase,
    )

    # 3. Transparent pint glass outer shell + thick luminous glass base.
    add_lathe_bands(
        glass,
        at,
        [
            (0.000, PINT_OUT[0][1], "glass-base"),
            (0.004, PINT_OUT[1][1], "glass-base"),
            (0.016, PINT_OUT[2][1], "glass"),
            (0.088, PINT_OUT[3][1], "glass"),
            (0.118, PINT_OUT[4][1], "glass"),
            (0.130, PINT_OUT[5][1], "glass"),
            (0.142, PINT_OUT[6][1], "glass"),
            (rim_y, rim_r, "glass-rim"),
            (rim_y, rim_r - WALL, "glass-rim"),
        ],
        sides=14,
    )

    # 4. Crisp shadow-free curved flat specular highlight ribbon on the transparent glass mesh.
    add_highlight_strip(
        glass,
        at,
        [
            (0.026, -34.0, 2.2),
            (0.088, -34.0, 4.8),
            (0.122, -34.0, 5.8),
            (0.142, -34.0, 4.4),
            (0.155, -34.0, 2.2),
        ],
    )


def build() -> tuple[bpy.types.Object, bpy.types.Object]:
    opaque = Body({k: material(k, v) for k, v in OPAQUE_COLOURS.items()})
    glass = Body({k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()})

    # 1. Sculpted round mahogany pub tray (36 cm diameter) with open recessed walnut deck,
    #    inlaid brass trim line, and bevelled brass gallery rim (never capped over the deck!).
    tray_prof = [
        (0.000, 0.000, "wood-dark"),
        (0.000, 0.164, "wood-dark"),
        (0.007, 0.172, "wood"),
        (0.016, 0.180, "wood"),
        (0.030, 0.185, "wood"),
        (0.031, 0.186, "brass"),
        (0.036, 0.186, "brass"),
        (0.037, 0.179, "brass"),
        (0.036, 0.173, "brass-dark"),
        (0.030, 0.172, "wood"),
        (0.017, 0.164, "wood"),
        (0.016, 0.150, "brass"),
        (0.0166, 0.146, "wood-dark"),
        (0.0166, 0.000, "wood-dark"),
    ]
    add_lathe_bands(opaque, (0.0, 0.0, 0.0), tray_prof, sides=22)

    # 2. Two foaming pub pints resting cleanly on coasters on the dark mahogany deck.
    add_full_pint(opaque, glass, -0.068, 0.022, 0.0166, phase=0.4)
    add_full_pint(opaque, glass, 0.064, -0.024, 0.0166, phase=2.1)

    root = opaque.finish("tray")
    g_obj = glass.finish("tray-glass")
    g_obj.parent = root
    return root, g_obj


def main() -> None:
    args = arguments("Build the pub serving tray prop (object/tray).")
    empty_scene()
    root, g_obj = build()
    # Held in front in both hands (carry): grip sits below and behind the tray so its base
    # rests on the holder's raised hands clear of the chest.
    anchor("anchor_grip_front", (0.0, -0.19, -0.15))
    tris = sum(len(p.vertices) - 2 for o in (root, g_obj) for p in o.data.polygons)
    print(f"tray: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(root, folder, 0.40)
        centre = blender((0.0, 0.10, 0.0))
        cam = camera("above", centre + blender((0.0, 1.4, 1.6)), centre, ortho=0.46)
        root.rotation_euler = (0.0, 0.0, math.radians(-26))
        render(os.path.join(folder, "above.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
