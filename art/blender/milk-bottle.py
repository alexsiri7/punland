"""Chunky retro 2-litre (2 kg) glass milk bottle, object/milk-bottle: faceted transparent
glass milk bottle with heavy heel, sweeping retro shoulders, warm cream-white milk fill inside,
subtle rich cream-line layer at the neck, crisp vintage dairy label band with Bebas Neue 'MILK'
lettering, glossy glass specular highlight ribbons, and a classic pleated silver crimped foil cap.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes
(+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/milk-bottle.py -- \\
        --out frontend/public/models/objects/milk-bottle.glb \\
        [--previews docs/screenshots/blender/milk-bottle]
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
from lib.preview import REPO
from lib.scene import SIGN_FONT

OPAQUE_COLOURS = {
    "milk": "#F4EFE4",          # warm cream-white fresh milk body
    "cream-line": "#F2E2B6",    # richer golden-cream top cream line at the bottle neck!
    "label-cream": "#EAE0CC",   # vintage dairy cream label parchment
    "label-blue": "#365B7A",    # retro Co-op / dairy heritage slate blue
    "label-red": "#C8483B",     # STYLE.md Poster red: vintage ribbon accent
    "foil": "#CFD4DC",          # gleaming crimped silver foil milk-bottle cap
    "foil-pleat": "#9BA3B0",    # shaded pleated foil crimp skirt
    "foil-top": "#5FA39A",      # STYLE.md Spray teal: retro Co-op dairy cap top disc
    "ink": "#2A1C1A",           # STYLE.md Ink: crisp Bebas Neue 'MILK' lettering
    "bulb": "#F7FCFC",          # crisp glossy flat glass specular highlights & foil glint
}

GLASS_COLOURS = {
    "milk-glass": ("#D4ECEB", 0.24),  # cool-tinted clear retro bottle glass
    "milk-heel": ("#E8F6F5", 0.44),   # thicker solid-glass heel & lip collar catching light
}

SIDES = 16

#: Outer faceted retro 2-litre glass milk bottle profile (y, radius), ~11.6 cm wide x 28.4 cm tall.
BOTTLE_OUT: list[tuple[float, float]] = [
    (0.000, 0.0520),  # bevelled heavy glass foot
    (0.008, 0.0575),  # sturdy thick heel
    (0.022, 0.0585),  # chunky 2L lower body
    (0.150, 0.0585),  # straight cylindrical belly
    (0.172, 0.0550),  # sweeping retro shoulder
    (0.194, 0.0455),
    (0.214, 0.0345),  # tapered cream-line neck
    (0.236, 0.0265),  # classic wide milk-bottle neck
    (0.258, 0.0255),
    (0.264, 0.0298),  # thick rolled pouring lip ring
    (0.275, 0.0298),
    (0.278, 0.0260),  # lip top rim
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
    pleat_amp: float = 0.0,
    pleat_rings: set[int] | None = None,
) -> None:
    bm = body.bm
    rings = []
    for idx, (y, r, _) in enumerate(profile):
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((0.0, y, 0.0)))])
        else:
            ring = []
            for k in range(sides):
                t = 2.0 * math.pi * k / sides
                rad = r
                if pleat_amp and pleat_rings and idx in pleat_rings:
                    rad += pleat_amp if (k % 2 == 0) else -pleat_amp * 0.7
                ring.append(bm.verts.new(blender((rad * math.sin(t), y, rad * math.cos(t)))))
            rings.append(ring)
    faces = []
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
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def _front_arc(
    body: Body,
    y0: float,
    y1: float,
    r0: float,
    span: float,
    part: str,
    steps: int = 10,
    r1: float | None = None,
) -> None:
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
        f.normal_update()
        mid = (bot[i].co + bot[i + 1].co + top[i + 1].co + top[i].co) * 0.25
        if f.normal.dot(Vector((mid.x, mid.y, 0.0))) < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def add_highlight_strip(
    body: Body,
    stations: Sequence[tuple[float, float, float]],
    part: str = "bulb",
    offset: float = 0.0014,
) -> None:
    """Crisp flat glossy glass specular highlight ribbon hugging the upper-left bottle curve."""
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


def add_milk_label_text(mat_ink: bpy.types.Material, radius: float, y_centre: float) -> bpy.types.Object:
    """Crisp Bebas Neue 'MILK' lettering wrapped onto the curved front vintage label."""
    curve = bpy.data.curves.new("milk-text", "FONT")
    curve.body = "MILK"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.032 / 0.7
    curve.space_character = 1.12
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0
    curve.materials.append(mat_ink)

    obj = bpy.data.objects.new("milk-text", curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(10.0), verts=bm.verts, edges=bm.edges)
    for v in bm.verts:
        ang = v.co.x / radius
        y = y_centre + v.co.y
        v.co = blender((radius * math.sin(ang), y, radius * math.cos(ang)))
    for f in bm.faces:
        f.smooth = False
        f.normal_update()
        mid = sum((v.co for v in f.verts), Vector((0.0, 0.0, 0.0))) / len(f.verts)
        if f.normal.dot(Vector((mid.x, mid.y, 0.0))) < 0:
            f.normal_flip()
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def build_opaque_contents_and_trim(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)

    # 1. Warm cream-white milk fill snugly inside the glass wall (4.5 mm wall thickness)
    #    with a distinct richer golden-cream top cream-line layer in the neck!
    milk_prof = [
        (0.012, 0.0000, "milk"),
        (0.012, 0.0520, "milk"),
        (0.022, 0.0536, "milk"),
        (0.150, 0.0536, "milk"),
        (0.172, 0.0502, "milk"),
        (0.194, 0.0410, "milk"),
        (0.210, 0.0320, "cream-line"),  # subtle vintage cream-line starts here!
        (0.228, 0.0245, "cream-line"),
        (0.236, 0.0224, "cream-line"),
        (0.236, 0.0000, "cream-line"),
    ]
    add_lathe_bands(body, milk_prof, sides=SIDES)

    # 2. Vintage retro dairy label band wrapping the mid-belly proud of the glass!
    r_lbl = 0.0596
    # Full wrap dairy blue base stripe + cream centre panel + poster-red trim bands
    wrap_prof = [
        (0.056, r_lbl, "label-blue"),
        (0.064, r_lbl, "label-red"),
        (0.069, r_lbl, "label-cream"),
        (0.125, r_lbl, "label-cream"),
        (0.130, r_lbl, "label-red"),
        (0.138, r_lbl, "label-blue"),
    ]
    # Use _front_arc full 360? No, open cylinder band via lathe without caps is super clean:
    add_lathe_bands(body, wrap_prof, sides=SIDES)
    # Crisp front badge accent bars framing the MILK wordmark on the +Z front
    _front_arc(body, 0.072, 0.075, r_lbl + 0.0008, math.pi * 0.72, "label-blue", steps=8)
    _front_arc(body, 0.119, 0.122, r_lbl + 0.0008, math.pi * 0.72, "label-blue", steps=8)

    # 3. Classic crimped pleated foil milk-bottle cap gripping the thick pouring lip!
    #    16 alternating pleats around the lower skirt + bright silver foil shoulder + spray-teal top disc!
    cap_prof = [
        (0.256, 0.0285, "foil-pleat"),  # fluted crimped skirt bottom
        (0.265, 0.0324, "foil-pleat"),  # pleated crimp flare over bottle lip
        (0.275, 0.0322, "foil"),        # foil collar shoulder
        (0.281, 0.0285, "foil"),        # bevelled foil rim
        (0.283, 0.0225, "foil-top"),    # vintage teal Co-op dairy cap top disc
        (0.284, 0.0000, "foil-top"),
    ]
    add_lathe_bands(body, cap_prof, sides=16, pleat_amp=0.0020, pleat_rings={0, 1})

    # 4. Crisp flat glossy bottle-glass specular highlight ribbons on the upper-left curve!
    add_highlight_strip(
        body,
        [
            (0.026, -42.0, 2.2),
            (0.052, -42.0, 4.6),
            (0.144, -42.0, 5.2),
            (0.172, -42.0, 6.0),
            (0.194, -42.0, 6.2),
            (0.214, -42.0, 5.4),
            (0.242, -42.0, 3.6),
            (0.252, -42.0, 2.0),
        ],
    )
    add_highlight_strip(
        body,
        [
            (0.162, -26.0, 1.4),
            (0.192, -26.0, 2.4),
            (0.216, -26.0, 1.6),
        ],
    )
    # Subtle lower-right glass rim counter-glint
    add_highlight_strip(
        body,
        [
            (0.022, 42.0, 2.2),
            (0.044, 42.0, 3.4),
            (0.054, 42.0, 1.8),
        ],
    )

    opaque = body.finish("milk-bottle")
    text_obj = add_milk_label_text(mats["ink"], r_lbl + 0.0014, 0.097)
    bpy.ops.object.select_all(action="DESELECT")
    opaque.select_set(True)
    text_obj.select_set(True)
    bpy.context.view_layer.objects.active = opaque
    bpy.ops.object.join()
    return opaque


def build_glass_shell() -> bpy.types.Object:
    """Separate transparent faceted outer glass shell (alpha 0.24) so Three.js disables shadow
    casting on the glass and shows the warm cream-white milk and golden cream line clearly inside."""
    mats = {name: material(name, hex_col, alpha=alpha) for name, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    prof = [
        (0.000, 0.0000, "milk-heel"),
        *[(y, r, "milk-heel" if idx < 2 or idx >= 9 else "milk-glass") for idx, (y, r) in enumerate(BOTTLE_OUT)],
        (0.278, 0.0220, "milk-heel"),
    ]
    add_lathe_bands(body, prof, sides=SIDES)
    return body.finish("milk-glass")


def build() -> tuple[bpy.types.Object, bpy.types.Object]:
    mats = {k: material(k, v) for k, v in OPAQUE_COLOURS.items()}
    opaque = build_opaque_contents_and_trim(mats)
    glass = build_glass_shell()
    glass.parent = opaque
    return opaque, glass


def main() -> None:
    args = arguments("Build the chunky 2-litre retro glass milk bottle prop (object/milk-bottle).")
    empty_scene()
    opaque, glass = build()
    anchor("anchor_grip", (0.0, 0.135, 0.0))

    opaque_tris = sum(len(p.vertices) - 2 for p in opaque.data.polygons)
    glass_tris = sum(len(p.vertices) - 2 for p in glass.data.polygons)
    print(f"milk-bottle: {opaque_tris} opaque + {glass_tris} glass = {opaque_tris + glass_tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        if hasattr(glass, "visible_shadow"):
            glass.visible_shadow = False
        fl = ground()
        turnaround(opaque, folder, 0.34)
        centre = blender((0.0, 0.142, 0.0))
        cam = camera("above", centre + blender((-0.18, 0.55, 1.15)), centre, ortho=0.35)
        opaque.rotation_euler = (0.0, 0.0, math.radians(-18))
        render(os.path.join(folder, "above.png"), cam)
        opaque.rotation_euler = (0.0, 0.0, 0.0)
        fl.hide_render = True
        inventory(opaque, folder)
        fl.hide_render = False
        in_hand(opaque, folder)


if __name__ == "__main__":
    main()
