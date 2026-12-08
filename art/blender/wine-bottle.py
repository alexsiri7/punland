"""The pub wine bottle with full/empty states, object/wine-bottle (#584): a dark-green Bordeaux
bottle with bevelled heel, sleek shoulders, glossy glass specular highlight strip, layered
vintage cream-and-crimson house label with gold crest and neck collar, `state_full` (sealed
burgundy foil capsule + gold band + bevelled cork), and `state_empty` (ragged torn lower foil
collar + open dark hollow neck), plus `anchor_grip` at mid-body.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/wine-bottle.py -- \\
        --out frontend/public/models/objects/wine-bottle.glb \\
        [--previews docs/screenshots/blender/wine-bottle]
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

COLOURS = {
    "bottle": "#254436",       # deep emerald Bordeaux bottle glass
    "bottle-dark": "#172922",  # dark punt & hollow open neck interior
    "label": "#EAE0CC",        # warm vintage parchment label
    "label-ink": "#2A1C1A",    # STYLE.md ink border frame & crest line
    "label-band": "#C8483B",   # STYLE.md poster red crimson banner
    "gold": "#E3C58A",         # STYLE.md sign gold vintage crest & foil trim
    "foil": "#7A2838",         # rich burgundy neck capsule foil
    "cork": "#C99A54",         # warm cork stopper
    "bulb": "#DCECE3",         # crisp glossy bottle-glass specular highlight
}

SIDES = 16

BOTTLE_OUT: list[tuple[float, float]] = [
    (0.000, 0.0345),
    (0.005, 0.0378),
    (0.014, 0.0384),
    (0.178, 0.0384),
    (0.194, 0.0365),
    (0.208, 0.0290),
    (0.220, 0.0195),
    (0.232, 0.0146),
    (0.278, 0.0138),
    (0.281, 0.0166),
    (0.291, 0.0166),
    (0.294, 0.0154),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _bottle_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(BOTTLE_OUT, BOTTLE_OUT[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return BOTTLE_OUT[-1][1]


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
    wobble: float = 0.0,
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
                lift = wobble * math.sin(5 * t + idx) if (wobble and idx == len(profile) - 2) else 0.0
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


def _front_arc(
    body: Body,
    y0: float,
    y1: float,
    r0: float,
    span: float,
    part: str,
    steps: int = 8,
    r1: float | None = None,
) -> None:
    """Curved flat panel wrapping the +Z front of the bottle (supports tapered shoulder arcs)."""
    bm = body.bm
    slot = _slot(body, part)
    r_top = r0 if r1 is None else r1
    bot, top = [], []
    for i in range(steps + 1):
        t = -span * 0.5 + span * i / steps
        bot.append(bm.verts.new(blender((r0 * math.sin(t), y0, r0 * math.cos(t)))))
        top.append(bm.verts.new(blender((r_top * math.sin(t), y1, r_top * math.cos(t)))))
    for i in range(steps):
        f = bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        f.material_index = slot
        f.smooth = False


def _add_diamond_crest(body: Body, yc: float, r: float, w_rad: float, h: float, part: str) -> None:
    """Crisp faceted diamond emblem proud of the +Z front label."""
    bm = body.bm
    slot = _slot(body, part)
    pts = [
        (0.0, yc + h, r),
        (r * math.sin(w_rad), yc, r * math.cos(w_rad)),
        (0.0, yc - h, r),
        (-r * math.sin(w_rad), yc, r * math.cos(w_rad)),
    ]
    verts = [bm.verts.new(blender(p)) for p in pts]
    f = bm.faces.new(verts)
    f.normal_update()
    if f.normal.y > 0:  # Blender -Y is glTF +Z
        f.normal_flip()
    f.material_index = slot
    f.smooth = False


def add_highlight_strip(
    body: Body,
    stations: Sequence[tuple[float, float, float]],
    part: str = "bulb",
    offset: float = 0.0010,
) -> None:
    """Glossy curved specular reflection ribbon hugging the upper-left bottle shoulder & flank."""
    bm = body.bm
    slot = _slot(body, part)
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _bottle_r(y) + offset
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


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)

    # 1. Classic Bordeaux bottle with recessed dark punt, chamfered heel, high shoulders, lip collar.
    prof = [
        (0.008, 0.0000, "bottle-dark"),
        (0.000, 0.0250, "bottle-dark"),
        *[(y, r, "bottle") for y, r in BOTTLE_OUT],
        # Hollow mouth descending into the dark neck interior.
        (0.294, 0.0108, "bottle-dark"),
        (0.260, 0.0098, "bottle-dark"),
        (0.260, 0.0000, "bottle-dark"),
    ]
    add_lathe_bands(body, prof, sides=SIDES)

    # 2. Layered vintage pub house label on the +Z front: dark ink border, cream parchment,
    #    crimson banner, gold diamond emblem & horizontal rule.
    _front_arc(body, 0.052, 0.152, 0.0391, math.pi * 0.88, "label-ink", steps=8)
    _front_arc(body, 0.056, 0.148, 0.0395, math.pi * 0.83, "label", steps=8)
    _front_arc(body, 0.062, 0.082, 0.0400, math.pi * 0.80, "label-band", steps=8)
    _front_arc(body, 0.084, 0.088, 0.0400, math.pi * 0.72, "gold", steps=6)
    _front_arc(body, 0.130, 0.138, 0.0400, math.pi * 0.64, "label-band", steps=6)
    _add_diamond_crest(body, 0.109, 0.0404, 0.28, 0.015, "gold")
    _add_diamond_crest(body, 0.109, 0.0408, 0.15, 0.008, "label-band")

    # Small tapered vintage neck collar crest at the base of the neck.
    _front_arc(body, 0.214, 0.228, _bottle_r(0.214) + 0.0009, math.pi * 0.62, "gold", steps=6, r1=_bottle_r(0.228) + 0.0009)
    _front_arc(body, 0.217, 0.225, _bottle_r(0.217) + 0.0013, math.pi * 0.44, "label-band", steps=4, r1=_bottle_r(0.225) + 0.0013)

    # 3. Glossy bottle-glass specular highlight ribbons hugging the upper-left shoulder & body.
    add_highlight_strip(
        body,
        [
            (0.024, -46.0, 2.2),
            (0.058, -46.0, 4.6),
            (0.155, -46.0, 4.8),
            (0.184, -46.0, 5.2),
            (0.200, -46.0, 6.2),
            (0.214, -46.0, 5.2),
            (0.226, -46.0, 2.6),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.172, -32.0, 1.4),
            (0.198, -32.0, 2.4),
            (0.214, -32.0, 1.4),
        ],
    )
    return body.finish("wine-bottle")


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Sealed burgundy foil capsule over the neck + embossed gold band + flush bevelled cork.
    foil_prof = [
        (0.240, 0.0145, "foil"),
        (0.240, 0.0155, "foil"),
        (0.244, 0.0156, "gold"),
        (0.250, 0.0156, "gold"),
        (0.250, 0.0152, "foil"),
        (0.278, 0.0149, "foil"),
        (0.281, 0.0176, "foil"),
        (0.292, 0.0176, "foil"),
        (0.295, 0.0152, "foil"),
        (0.295, 0.0110, "foil"),
    ]
    add_lathe_bands(body, foil_prof, sides=SIDES)
    # Seated cork cleanly visible in top seal.
    cork_prof = [
        (0.292, 0.0110, "cork"),
        (0.297, 0.0112, "cork"),
        (0.299, 0.0096, "cork"),
        (0.299, 0.0000, "cork"),
    ]
    add_lathe_bands(body, cork_prof, sides=12)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Jagged torn lower burgundy foil collar + gold ring (cork pulled, hollow dark mouth exposed).
    torn_prof = [
        (0.240, 0.0145, "foil"),
        (0.240, 0.0155, "foil"),
        (0.244, 0.0156, "gold"),
        (0.250, 0.0156, "gold"),
        (0.250, 0.0152, "foil"),
        (0.262, 0.0151, "foil"),
        (0.262, 0.0142, "foil"),
    ]
    add_lathe_bands(body, torn_prof, sides=SIDES, wobble=0.0032)
    # Dark inner neck shadow disc clearly showing the uncorked open mouth.
    add_lathe_bands(
        body,
        [(0.286, 0.0106, "bottle-dark"), (0.292, 0.0106, "bottle-dark"), (0.292, 0.0, "bottle-dark")],
        sides=12,
    )
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the wine bottle prop with full/empty states (object/wine-bottle).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    s_full = build_state_full(mats, root)
    s_empty = build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.135, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_empty) for p in o.data.polygons)
    print(f"wine-bottle: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        s_empty.hide_render = True
        turnaround(root, folder, 0.34)
        centre = blender((0.0, 0.15, 0.0))
        cam = camera("above", centre + blender((0.0, 0.95, 1.35)), centre, ortho=0.36)
        root.rotation_euler = (0.0, 0.0, math.radians(-22))
        render(os.path.join(folder, "above.png"), cam)
        s_full.hide_render = True
        s_empty.hide_render = False
        render(os.path.join(folder, "state-empty.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
