"""The pub pint glass with drink states, object/pint (#584): a classic British nonic pub pint glass
with transparent glass walls, heavy luminous glass foot, crisp specular highlight strips, and
`state_full` (amber ale + tall sculpted creamy foam head), `state_half` (half-drunk ale + inside
foam lacing), and `state_empty` (dregs + dripping inside foam lacing), plus `anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/pint.py -- \\
        --out frontend/public/models/objects/pint.glb \\
        [--previews docs/screenshots/blender/pint]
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
    "beer": "#C9751E",        # rich warm pub bitter amber ale
    "beer-top": "#E09430",    # golden upper ale sheen
    "foam": "#F4EFE4",        # creamy pub pint head
    "foam-shade": "#E0D7C5",  # underside foam lacing tone
}

GLASS_COLOURS = {
    "glass": ("#BEDAD8", 0.20),       # clear cool-tinted pint glass wall
    "glass-base": ("#ABC9C7", 0.48),  # thick heavy glass foot
    "glass-rim": ("#EAF5F4", 0.56),   # bright glass rim edge
    "bulb": ("#FFF8E6", 0.90),        # shadow-free unlit flat glass specular highlight
}

SIDES = 14
WALL = 0.0032
FOOT = 0.015

#: Nonic British pint outside profile (y, radius): heavy foot, straight taper, grip bulge, rim.
OUTSIDE: list[tuple[float, float]] = [
    (0.000, 0.0285),
    (0.004, 0.0295),
    (0.015, 0.0305),
    (0.105, 0.0380),
    (0.118, 0.0432),
    (0.128, 0.0432),
    (0.138, 0.0400),
    (0.155, 0.0418),
    (0.158, 0.0422),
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


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
    wobble: float = 0.0,
    phase: float = 0.0,
) -> None:
    bm = body.bm
    rings = []
    for idx, (y, r, _) in enumerate(profile):
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((0.0, y, 0.0)))])
        else:
            ring = []
            for k in range(sides):
                t = 2 * math.pi * k / sides
                lift = wobble * math.sin(3 * t + phase + idx) if wobble else 0.0
                ring.append(bm.verts.new(blender((r * math.sin(t), y + lift, r * math.cos(t)))))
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
    stations: Sequence[tuple[float, float, float]],
    part: str = "bulb",
    offset: float = 0.0010,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _radius(y) + offset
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


def _inner_liquid(body: Body, y0: float, y1: float, part: str, inset: float = WALL + 0.0007) -> None:
    """Opaque liquid column cleanly inside the glass walls from y0 to y1."""
    mids = [(y, _radius(y) - inset, part) for y, _ in OUTSIDE if y0 < y < y1]
    r0 = _radius(y0) - inset
    r1 = _radius(y1) - inset
    prof = [(y0, 0.0, part), (y0, r0, part), *mids, (y1, r1, part), (y1, 0.0, part)]
    add_lathe_bands(body, prof, sides=SIDES)


def _lacing_inside(body: Body, y: float, start: float, span: float, drips: int) -> None:
    """Organic foam lacing clinging to the INNER glass wall (visible both from outside through the
    transparent glass and from above inside the glass)."""
    bm = body.bm
    slot_out = _slot(body, "foam")
    slot_in = _slot(body, "foam-shade")
    steps = max(5, round(SIDES * 1.4 * span))
    r_off = WALL + 0.0007
    top_o, bot_o, top_i, bot_i = [], [], [], []
    for i in range(steps + 1):
        u = i / steps
        t = start + 2 * math.pi * span * u
        thick = 0.0042 * math.sin(math.pi * u) + 0.0014
        drip = 0.011 * (max(0.0, math.cos(math.pi * drips * u * 2)) ** 6) * math.sin(math.pi * u)
        y_top = y + 0.0016 * math.sin(6 * t)
        y_bot = y_top - thick - drip
        for arr_o, arr_i, h in ((top_o, top_i, y_top), (bot_o, bot_i, y_bot)):
            ro = _radius(h) - r_off
            ri = ro - 0.0006
            arr_o.append(bm.verts.new(blender((ro * math.sin(t), h, ro * math.cos(t)))))
            arr_i.append(bm.verts.new(blender((ri * math.sin(t), h, ri * math.cos(t)))))
    for i in range(steps):
        # Outward-facing surface (seen through transparent glass wall)
        fo = bm.faces.new((bot_o[i], bot_o[i + 1], top_o[i + 1], top_o[i]))
        fo.material_index = slot_out
        fo.smooth = False
        # Inward-facing surface (seen looking down into the open glass)
        fi = bm.faces.new((bot_i[i + 1], bot_i[i], top_i[i], top_i[i + 1]))
        fi.material_index = slot_in
        fi.smooth = False


def build_base() -> bpy.types.Object:
    """Root transparent nonic pint glass mesh (including shadow-free specular highlight ribbons)."""
    mats = {k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    rim_y, rim_r = OUTSIDE[-1]
    glass_prof = [
        (0.000, 0.0000, "glass-base"),
        (OUTSIDE[0][0], OUTSIDE[0][1], "glass-base"),
        (OUTSIDE[1][0], OUTSIDE[1][1], "glass-base"),
        (OUTSIDE[2][0], OUTSIDE[2][1], "glass"),
        (OUTSIDE[3][0], OUTSIDE[3][1], "glass"),
        (OUTSIDE[4][0], OUTSIDE[4][1], "glass"),
        (OUTSIDE[5][0], OUTSIDE[5][1], "glass"),
        (OUTSIDE[6][0], OUTSIDE[6][1], "glass"),
        (OUTSIDE[7][0], OUTSIDE[7][1], "glass-rim"),
        (rim_y, rim_r, "glass-rim"),
        (rim_y, rim_r - WALL, "glass-rim"),
        # Inner wall descending to the heavy foot floor so empty/half glasses read hollow from above.
        (0.138, _radius(0.138) - WALL, "glass"),
        (0.123, _radius(0.123) - WALL, "glass"),
        (FOOT, 0.0265, "glass-base"),
        (FOOT, 0.0000, "glass-base"),
    ]
    add_lathe_bands(body, glass_prof, sides=SIDES)
    # Shadow-free curved specular highlights along the upper-left flank & bulge.
    add_highlight_strip(
        body,
        [
            (0.024, -34.0, 2.0),
            (0.055, -34.0, 4.8),
            (0.104, -34.0, 5.2),
            (0.118, -34.0, 6.2),
            (0.128, -34.0, 6.2),
            (0.138, -34.0, 4.6),
            (0.153, -34.0, 2.4),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.060, -20.0, 1.4),
            (0.118, -20.0, 2.4),
            (0.134, -20.0, 1.4),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.112, 42.0, 2.0),
            (0.125, 42.0, 3.2),
            (0.136, 42.0, 1.6),
        ],
    )
    return body.finish("pint")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Amber ale cleanly inside the glass walls up to the neck bulge.
    _inner_liquid(body, FOOT + 0.001, 0.134, "beer")
    # Bright golden collar just under the creamy foam head.
    _inner_liquid(body, 0.133, 0.139, "beer-top")
    # Creamy foam layer inside the rim + proud sculpted frothy crown dome.
    r_in = _radius(0.156) - WALL - 0.0006
    r_rim = OUTSIDE[-1][1] - WALL * 0.35
    foam_prof = [
        (0.138, 0.0, "foam"),
        (0.138, _radius(0.138) - WALL - 0.0007, "foam"),
        (0.155, r_in, "foam"),
        (0.158, r_rim, "foam"),
        (0.164, r_rim + 0.0012, "foam"),
        (0.170, r_rim * 0.70, "foam"),
        (0.173, 0.0, "foam"),
    ]
    add_lathe_bands(body, foam_prof, sides=SIDES, wobble=0.0009, phase=0.6)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_half(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    y_beer = 0.082
    y_foam = 0.091
    _inner_liquid(body, FOOT + 0.001, y_beer, "beer")
    r_lo = _radius(y_beer) - WALL - 0.0007
    r_hi = _radius(y_foam) - WALL - 0.0007
    add_lathe_bands(
        body,
        [
            (y_beer, 0.0, "foam"),
            (y_beer, r_lo, "foam"),
            (y_foam, r_hi, "foam"),
            (y_foam + 0.0025, r_hi * 0.65, "foam"),
            (y_foam + 0.0035, 0.0, "foam"),
        ],
        sides=SIDES,
        wobble=0.0007,
        phase=1.2,
    )
    _lacing_inside(body, 0.125, 0.7, 0.68, 3)
    obj = body.finish("state_half")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    dregs = FOOT + 0.011
    _inner_liquid(body, FOOT + 0.001, dregs, "beer")
    r_d = _radius(dregs) - WALL - 0.0007
    add_lathe_bands(
        body,
        [
            (dregs, r_d, "foam"),
            (dregs + 0.0028, r_d * 0.96, "foam"),
            (dregs + 0.0034, r_d * 0.55, "foam"),
            (dregs + 0.0030, 0.0, "foam"),
        ],
        sides=SIDES,
        wobble=0.0006,
        phase=2.0,
    )
    _lacing_inside(body, 0.068, 0.4, 0.62, 2)
    _lacing_inside(body, 0.114, 2.5, 0.72, 3)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the pint glass prop with full/half/empty states (object/pint).")
    empty_scene()
    mats = {k: material(k, v) for k, v in OPAQUE_COLOURS.items()}
    root = build_base()
    s_full = build_state_full(mats, root)
    s_half = build_state_half(mats, root)
    s_empty = build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.080, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_half, s_empty) for p in o.data.polygons)
    print(f"pint: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        # Show only state_full for turnaround & above.
        for o in (s_half, s_empty):
            o.hide_render = True
        turnaround(root, folder, 0.22)
        centre = blender((0.0, 0.09, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.95)), centre, ortho=0.23)
        root.rotation_euler = (0.0, 0.0, math.radians(-28))
        render(os.path.join(folder, "above.png"), cam)
        # Also render state_half and state_empty from the same elevated 3/4 view.
        for name, shown in (("state-half", s_half), ("state-empty", s_empty)):
            for o in (s_full, s_half, s_empty):
                o.hide_render = o is not shown
            render(os.path.join(folder, f"{name}.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
