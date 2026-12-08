"""Golden wheel of cheese under a shiny transparent glass bell cloche with a brass knob and
RESERVED tag, object/cheese-bell (#647): modelled at its pantry top-shelf height (origin on the
floor y = 0, wooden cheese board resting at y = 1.60 m, total cloche height ~0.35 m -> top at
1.95 m) because it stands at (-1.95, -1.95) in the kitchen, on the right of Gordon's pantry.

Reads instantly as precious and shiny within STYLE.md's two-tone indie dusk toon look:
- Separate transparent alpha-blended glass cloche mesh (`cloche-glass`, alpha 0.24) with crisp
  opaque flat specular highlight ribbons (`bulb`) proud of the upper-left curve.
- Warm self-lit golden cheese interior & glow (`window-glow`, `lamp-amber`) paired with toon-shaded
  aged golden rind and recessed Swiss-cheese holes.
- Faceted 3D four-point golden sparkles (`bulb`, which shimmers softly in-game).
- Small tilted cream-and-red RESERVED tag with crisp Bebas Neue lettering.

Built from scratch every run, <= 2,000 tris, origin at floor base centre (y = 0), glTF axes
(+Y up, +Z front), with `anchor_grip` at board height.

    blender -b --factory-startup --python art/blender/cheese-bell.py -- \\
        --out frontend/public/models/objects/cheese-bell.glb \\
        [--previews docs/screenshots/blender/cheese-bell]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO
from lib.props import Place, box, placed, same
from lib.scene import SIGN_FONT

# STYLE.md indie dusk palette + kitchen.py wood/brass tones.
# Glow materials (`window-glow`, `lamp-amber`, `bulb`) match look.ts GLOW_MATERIALS and preview.py!
OPAQUE_COLOURS = {
    "wood-dark": "#3A251A",     # turned walnut cheese board foot & bevel
    "wood-warm": "#7E502D",     # warm oiled oak board top
    "brass": "#D8B36C",         # gleaming brass finial knob & cloche collar
    "brass-dark": "#98733B",    # brass ring groove & easel clip
    "cheese-rind": "#D99238",   # toon-shaded rich golden cheese exterior rind
    "cheese-hole": "#A86822",   # deep recessed Swiss-cheese eyes
    "window-glow": "#F6C95E",   # self-lit warm golden cheese interior & crown glow
    "lamp-amber": "#E8B566",    # warm golden light-pool halo on the board under the cheese
    "bulb": "#FFF4CC",          # crisp unlit flat glass specular highlights & 4-point sparkles
    "card": "#F0E8D4",          # cream RESERVED placard card
    "tag-red": "#C8483B",       # STYLE.md Poster red: RESERVED tag header & border accent
    "ink": "#2A1C1A",           # STYLE.md Architecture ink: RESERVED Bebas Neue lettering
}

GLASS_COLOURS = {
    "cloche-glass": ("#CBE6E4", 0.24),  # transparent cool-tinted glass bell dome
    "cloche-rim": ("#EDF7F6", 0.50),    # crisp translucent glass base rim catching edge light
}

#: Pantry top shelf surface height (metres above floor origin y = 0).
SHELF_Y = 1.60

#: Shared glass dome profile (y relative to SHELF_Y, radius) so the specular highlight bands hug
#: the exact dome curvature 1.5 mm proud of the glass surface.
CLOCHE_PROFILE: list[tuple[float, float]] = [
    (0.028, 0.097),   # flared base rim seated in the board's brass groove
    (0.036, 0.093),
    (0.052, 0.091),
    (0.185, 0.088),   # tall graceful slightly-tapered bell body
    (0.222, 0.083),   # curved dome shoulder
    (0.256, 0.070),
    (0.282, 0.048),
    (0.298, 0.024),
    (0.304, 0.008),   # crown meeting the brass finial collar
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 16,
    cx: float = 0.0,
    cz: float = 0.0,
    place: Place = same,
) -> None:
    """Flat-shaded surface of revolution where each segment `(y, r, part)` takes its ring's material."""
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender(place((cx, y, cz))))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender(
                            place(
                                (
                                    cx + r * math.sin(2 * math.pi * k / sides),
                                    y,
                                    cz + r * math.cos(2 * math.pi * k / sides),
                                )
                            )
                        )
                    )
                    for k in range(sides)
                ]
            )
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


def build_board(body: Body, place: Place) -> None:
    """Turned round wooden cheese platter (r = 0.114 m, h = 0.028 m) with stepped dark foot,
    inlaid brass cloche seating ring, and a warm golden glow pool right under the cheese."""
    profile = [
        (0.000, 0.000, "wood-dark"),
        (0.000, 0.098, "wood-dark"),
        (0.008, 0.104, "wood-dark"),
        (0.014, 0.114, "wood-warm"),
        (0.024, 0.114, "wood-warm"),
        (0.028, 0.108, "wood-warm"),
        (0.028, 0.099, "brass"),
        (0.031, 0.099, "brass"),
        (0.031, 0.093, "brass-dark"),
        (0.028, 0.093, "wood-warm"),
        (0.028, 0.084, "lamp-amber"),   # warm glowing golden light pool beneath the cheese!
        (0.029, 0.084, "lamp-amber"),
        (0.029, 0.000, "lamp-amber"),
    ]
    add_lathe_bands(body, profile, sides=16, place=place)


def build_cheese_wheel(body: Body, place: Place) -> None:
    """Precious golden wheel of cheese (r = 0.074 m, h = 0.122 m) with a crisp 48-degree wedge
    cut out facing the viewer so its self-lit warm golden interior (`window-glow`) and faceted
    cheese holes shine brilliantly through the glass cloche."""
    bm = body.bm
    r = 0.074
    r_bev = 0.068
    y0 = 0.029
    y1 = 0.148
    bev = 0.008

    # Cut wedge opens between azimuth a_start and a_end (front-left, facing +Z and slightly -X).
    a_start = math.radians(14.0)    # right cut face (slightly right of +Z)
    a_end = math.radians(-36.0)     # left cut face (toward front-left)
    # Sweep around the solid ~310 deg of the wheel from a_start counter-clockwise to a_end + 2*pi.
    segs = 12
    span = 2 * math.pi - (a_start - a_end)
    angles = [a_start + span * k / segs for k in range(segs + 1)]

    # 4 vertical levels on the curved rind (bottom bevel -> lower side -> upper side -> top bevel).
    levels = (
        (y0, r_bev),
        (y0 + bev, r),
        (y1 - bev, r),
        (y1, r_bev),
    )
    rind_rings = [
        [bm.verts.new(blender(place((rad * math.sin(a), y, rad * math.cos(a))))) for a in angles]
        for y, rad in levels
    ]
    c_bot = bm.verts.new(blender(place((0.0, y0, 0.0))))
    c_top = bm.verts.new(blender(place((0.0, y1, 0.0))))

    slot_rind = _slot(body, "cheese-rind")
    slot_glow = _slot(body, "window-glow")
    faces = []

    # Outer curved golden rind (toon-shaded for rich 3D volume).
    for r_lo, r_hi in zip(rind_rings, rind_rings[1:]):
        for k in range(segs):
            f = bm.faces.new((r_lo[k], r_lo[k + 1], r_hi[k + 1], r_hi[k]))
            f.material_index = slot_rind
            f.smooth = False
            faces.append(f)

    # Bottom cap (rind) & top glowing crown (`window-glow` so top catches warm golden light!).
    for k in range(segs):
        fb = bm.faces.new((c_bot, rind_rings[0][k + 1], rind_rings[0][k]))
        fb.material_index = slot_rind
        fb.smooth = False
        faces.append(fb)
        ft = bm.faces.new((c_top, rind_rings[-1][k], rind_rings[-1][k + 1]))
        ft.material_index = slot_glow
        ft.smooth = False
        faces.append(ft)

    # Two flat cut interior faces (`window-glow` so the cut cheese glows warmly from within!).
    # Right cut face at index 0; left cut face at index -1.
    f_right = bm.faces.new((c_bot, rind_rings[0][0], rind_rings[1][0], rind_rings[2][0], rind_rings[3][0], c_top))
    f_right.material_index = slot_glow
    f_right.smooth = False
    faces.append(f_right)

    f_left = bm.faces.new((c_top, rind_rings[3][-1], rind_rings[2][-1], rind_rings[1][-1], rind_rings[0][-1], c_bot))
    f_left.material_index = slot_glow
    f_left.smooth = False
    faces.append(f_left)

    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Faceted dark-amber Swiss-cheese eyes laid proud on both cut interior faces & top crown!
    def add_eye_on_cut(angle: float, normal_sign: float, radial: float, y: float, er: float) -> None:
        # Tangent along radial outward (sin a, 0, cos a), normal perpendicular in XZ.
        tx, tz = math.sin(angle), math.cos(angle)
        nx, nz = normal_sign * math.cos(angle), -normal_sign * math.sin(angle)
        lift = 0.0014
        cx, cz = radial * tx + lift * nx, radial * tz + lift * nz
        pts = [
            bm.verts.new(
                blender(
                    place(
                        (
                            cx + er * math.cos(2 * math.pi * k / 6) * tx,
                            y + er * math.sin(2 * math.pi * k / 6),
                            cz + er * math.cos(2 * math.pi * k / 6) * tz,
                        )
                    )
                )
            )
            for k in range(6)
        ]
        f = bm.faces.new(pts)
        f.normal_update()
        target_n = blender(place((nx, 0.0, nz))) - blender(place((0.0, 0.0, 0.0)))
        if f.normal.dot(target_n) < 0:
            f.normal_flip()
        f.material_index = _slot(body, "cheese-hole")
        f.smooth = False

    # Right cut face (faces into the cut wedge, normal_sign = -1).
    for rad, ey, er in ((0.032, 0.095, 0.011), (0.052, 0.064, 0.009), (0.022, 0.056, 0.007)):
        add_eye_on_cut(a_start, -1.0, rad, ey, er)
    # Left cut face (faces into the cut wedge, normal_sign = +1).
    for rad, ey, er in ((0.036, 0.105, 0.011), (0.052, 0.072, 0.008), (0.020, 0.062, 0.007)):
        add_eye_on_cut(a_end, 1.0, rad, ey, er)

    # Three subtle cheese eyes on the glowing top crown.
    for ex, ez, er in ((-0.030, -0.022, 0.010), (0.032, -0.014, 0.008), (0.005, -0.042, 0.009)):
        pts = [
            bm.verts.new(
                blender(place((ex + er * math.cos(2 * math.pi * k / 6), y1 + 0.0014, ez + er * math.sin(2 * math.pi * k / 6))))
            )
            for k in range(6)
        ]
        f = bm.faces.new(pts)
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        f.material_index = _slot(body, "cheese-hole")
        f.smooth = False


def build_brass_knob(body: Body, place: Place) -> None:
    """Turned brass finial knob seated atop the glass cloche crown (y = 0.300 .. 0.352 m)."""
    profile = [
        (0.298, 0.000, "brass-dark"),
        (0.298, 0.024, "brass-dark"),
        (0.305, 0.024, "brass"),
        (0.309, 0.016, "brass-dark"),
        (0.314, 0.009, "brass"),
        (0.322, 0.019, "brass"),
        (0.334, 0.021, "brass"),
        (0.344, 0.014, "brass"),
        (0.348, 0.006, "bulb"),   # tiny gleaming specular cap on the brass finial!
        (0.352, 0.000, "bulb"),
    ]
    add_lathe_bands(body, profile, sides=14, place=place)


def _cloche_r(y: float) -> float:
    for (ya, ra), (yb, rb) in zip(CLOCHE_PROFILE, CLOCHE_PROFILE[1:]):
        if ya <= y <= yb:
            t = (y - ya) / (yb - ya)
            return ra + (rb - ra) * t
    return CLOCHE_PROFILE[-1][1]


def add_glass_highlight_strip(
    body: Body,
    stations: Sequence[tuple[float, float, float]],
    place: Place,
    part: str = "bulb",
) -> None:
    """Flat unlit specular reflection ribbon hugging 1.5 mm proud of the glass dome surface.
    Each station is `(y, center_azimuth_deg, half_width_deg)`."""
    bm = body.bm
    slot = _slot(body, part)
    offset = 0.0018
    pairs = []
    for y, az_deg, hw_deg in stations:
        r = _cloche_r(y) + offset
        a0 = math.radians(az_deg - hw_deg)
        a1 = math.radians(az_deg + hw_deg)
        v0 = bm.verts.new(blender(place((r * math.sin(a0), y, r * math.cos(a0)))))
        v1 = bm.verts.new(blender(place((r * math.sin(a1), y, r * math.cos(a1)))))
        pairs.append((v0, v1))
    for (a0, a1), (b0, b1) in zip(pairs, pairs[1:]):
        f = bm.faces.new((a0, a1, b1, b0))
        f.normal_update()
        # Ensure normal points outward from dome axis.
        mid = (a0.co + a1.co + b0.co + b1.co) * 0.25
        outward = Vector((mid.x, mid.y, 0.0))
        if f.normal.dot(outward) < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def build_highlights_and_sparkles(body: Body, place: Place) -> None:
    """Strong flat toon specular ribbons on the upper-left curve of the glass bell plus two
    3D four-point golden sparkle stars (`bulb`) so the cloche reads instantly as shiny & precious."""
    # 1. Primary bold curved specular highlight ribbon down the upper-left shoulder & flank.
    #    Azimuth -32 deg sits on the front-left catching the upper-left key light cleanly!
    main_ribbon = [
        (0.072, -34.0, 2.2),
        (0.115, -34.0, 5.2),
        (0.178, -34.0, 5.6),
        (0.218, -34.0, 6.2),
        (0.252, -34.0, 6.4),
        (0.278, -34.0, 5.2),
        (0.292, -34.0, 2.0),
    ]
    add_glass_highlight_strip(body, main_ribbon, place)

    # 2. Secondary slender accent highlight bar tucked just right of the main crescent.
    twin_ribbon = [
        (0.130, -21.0, 1.4),
        (0.180, -21.0, 2.2),
        (0.228, -21.0, 2.4),
        (0.262, -21.0, 1.2),
    ]
    add_glass_highlight_strip(body, twin_ribbon, place)

    # 3. Crisp small counter-reflection glint near the lower-right rim of the glass bell.
    rim_glint = [
        (0.056, 36.0, 2.4),
        (0.088, 36.0, 3.6),
        (0.116, 36.0, 1.8),
    ]
    add_glass_highlight_strip(body, rim_glint, place)

    # 4. Faceted 3D four-point sparkle stars (`bulb` — unlit + gentle shimmer in-game!).
    def add_sparkle(centre: Point, size: float, thick: float) -> None:
        cx, cy, cz = centre
        # Four diamond rays along +Y/-Y and +X/-X, plus crossed Z rays so it reads from every angle.
        pts = [
            (cx, cy + size, cz),
            (cx, cy - size, cz),
            (cx + size * 0.85, cy, cz),
            (cx - size * 0.85, cy, cz),
            (cx, cy, cz + size * 0.55),
            (cx, cy, cz - size * 0.55),
        ]
        # Build 3 slender crossed octahedra (vertical, horizontal X, depth Z) -> unmistakable 4-point star!
        for rx, ry, rz in (
            (thick, size, thick),
            (size * 0.88, thick, thick),
            (thick, thick, size * 0.55),
        ):
            body.hull(
                [
                    place((cx + rx, cy, cz)),
                    place((cx - rx, cy, cz)),
                    place((cx, cy + ry, cz)),
                    place((cx, cy - ry, cz)),
                    place((cx, cy, cz + rz)),
                    place((cx, cy, cz - rz)),
                ],
                "bulb",
            )
        _ = pts

    # Hero sparkle floating right off the upper-left highlight shoulder of the bell!
    add_sparkle((-0.092, 0.278, 0.068), size=0.036, thick=0.0055)
    # Smaller companion twinkle near the upper-right of the brass knob.
    add_sparkle((0.064, 0.326, 0.048), size=0.022, thick=0.0038)


def build_reserved_tag(body: Body, place: Place) -> tuple[Place, float, float]:
    """Small cream-and-red RESERVED tent card propped cleanly in front of the cheese board,
    tilted toward the camera with zero clipping against the wooden platter rim."""
    tag_local = placed(turn=(-18.0, -8.0, 0.0), move=(0.038, 0.025, 0.128))

    def tp(pt: Point) -> Point:
        return place(tag_local(pt))

    hw, hh, ht = 0.056, 0.024, 0.0028
    # Cream placard face completely clear of the r = 0.114 board rim (bottom sits at y = 0.002).
    box(body, (-hw, -hh, -ht), (hw, hh, ht), "card", place=tp)
    # Poster-red top banner & thin bottom border accent.
    box(body, (-hw + 0.003, hh - 0.0062, ht), (hw - 0.003, hh - 0.0018, ht + 0.0014), "tag-red", place=tp)
    box(body, (-hw + 0.003, -hh + 0.0018, ht), (hw - 0.003, -hh + 0.0052, ht + 0.0014), "tag-red", place=tp)
    # Rear folded easel prop leg resting cleanly against the board's front bevel.
    easel_p = placed(turn=(22.0, -8.0, 0.0), move=(0.039, 0.023, 0.115))
    box(body, (-0.040, -0.018, -0.002), (0.040, 0.018, 0.002), "card", place=lambda p: place(easel_p(p)))
    # Tiny brass clip pinching the top centre of the RESERVED card.
    box(body, (-0.008, hh - 0.004, -0.004), (0.008, hh + 0.005, 0.005), "brass-dark", place=tp)
    return tp, ht + 0.0018, hw * 2


def add_reserved_text(mat_ink: bpy.types.Material, tag_place: Place, z_front: float) -> bpy.types.Object:
    """Crisp flat Bebas Neue 'RESERVED' lettering placed flush on the front of the placard."""
    curve = bpy.data.curves.new("reserved-text", "FONT")
    curve.body = "RESERVED"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.024
    curve.space_character = 1.08
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0
    curve.materials.append(mat_ink)

    obj = bpy.data.objects.new("reserved-text", curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(10.0), verts=bm.verts, edges=bm.edges)
    for v in bm.verts:
        v.co = blender(tag_place((v.co.x, v.co.y - 0.0005, z_front)))
    for f in bm.faces:
        f.smooth = False
        f.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def build_glass_cloche(place: Place) -> bpy.types.Object:
    """Separate transparent glass bell mesh (`cloche-glass`, alpha 0.24) so Three.js disables
    shadow casting on the glass dome and blends it cleanly over the glowing golden cheese."""
    mats = {name: material(name, hex_col, alpha=alpha) for name, (hex_col, alpha) in GLASS_COLOURS.items()}
    body = Body(mats)
    profile = [
        (y, r, "cloche-rim" if idx == 0 else "cloche-glass")
        for idx, (y, r) in enumerate(CLOCHE_PROFILE)
    ]
    add_lathe_bands(body, profile, sides=16, place=place)
    return body.finish("cloche-glass")


def build() -> tuple[bpy.types.Object, bpy.types.Object]:
    mats = {name: material(name, hex_col) for name, hex_col in OPAQUE_COLOURS.items()}
    body = Body(mats)
    to_shelf = placed(turn=(0.0, 0.0, 0.0), move=(0.0, SHELF_Y, 0.0))

    build_board(body, to_shelf)
    build_cheese_wheel(body, to_shelf)
    build_brass_knob(body, to_shelf)
    build_highlights_and_sparkles(body, to_shelf)
    tag_place, tag_z, _ = build_reserved_tag(body, to_shelf)

    opaque = body.finish("cheese-bell")
    text_obj = add_reserved_text(mats["ink"], tag_place, tag_z)
    bpy.ops.object.select_all(action="DESELECT")
    opaque.select_set(True)
    text_obj.select_set(True)
    bpy.context.view_layer.objects.active = opaque
    bpy.ops.object.join()

    glass = build_glass_cloche(to_shelf)
    glass.parent = opaque
    return opaque, glass


def main() -> None:
    args = arguments("Build the shiny golden cheese under a glass bell prop (object/cheese-bell).")
    empty_scene()
    opaque, glass = build()
    anchor("anchor_grip", (0.0, SHELF_Y + 0.015, 0.0))

    opaque_tris = sum(len(p.vertices) - 2 for p in opaque.data.polygons)
    glass_tris = sum(len(p.vertices) - 2 for p in glass.data.polygons)
    print(f"cheese-bell: {opaque_tris} opaque + {glass_tris} glass = {opaque_tris + glass_tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, render, stage, toon

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        # Glass does not cast a solid black shadow over the glowing cheese inside (matches models.ts).
        if hasattr(glass, "visible_shadow"):
            glass.visible_shadow = False

        # Wooden pantry shelf stand at y = SHELF_Y for clean turnaround shadows.
        mesh = bpy.data.meshes.new("shelf-preview")
        h = 0.7
        mesh.from_pydata(
            [(-h, -h, SHELF_Y), (h, -h, SHELF_Y), (h, h, SHELF_Y), (-h, h, SHELF_Y)],
            [],
            [(0, 1, 2, 3)],
        )
        smat = material("shelf-preview", "#AC7A48")
        toon(smat)
        mesh.materials.append(smat)
        shelf_obj = bpy.data.objects.new("shelf-preview", mesh)
        bpy.context.scene.collection.objects.link(shelf_obj)

        centre = blender((0.0, SHELF_Y + 0.175, 0.0))
        cam = camera("turnaround", centre + blender((0.0, 0.08, 1.5)), centre, ortho=0.44)
        for view, deg in (("front", 0), ("three-quarter", -34), ("side", -90), ("back", 180)):
            opaque.rotation_euler = (0.0, 0.0, math.radians(deg))
            render(os.path.join(folder, f"turnaround-{view}.png"), cam)

        # Hero slightly elevated close-up showing glowing cheese, glass highlights, sparkles & RESERVED tag.
        opaque.rotation_euler = (0.0, 0.0, math.radians(-16))
        hero_cam = camera("closeup", centre + blender((-0.18, 0.42, 1.35)), centre, ortho=0.40)
        render(os.path.join(folder, "closeup.png"), hero_cam)
        opaque.rotation_euler = (0.0, 0.0, 0.0)
        shelf_obj.hide_render = True

        # Combined kitchen shot: pantry (-2.4, -2.0), butter-dish (-2.85, -1.95), cheese-bell (-1.95, -1.95)!
        pantry_glb = os.path.join(REPO, "frontend/public/models/objects/pantry.glb")
        butter_glb = os.path.join(REPO, "frontend/public/models/objects/butter-dish.glb")
        kitchen_glb = os.path.join(REPO, "frontend/public/models/scenes/kitchen.glb")
        if os.path.exists(pantry_glb) and os.path.exists(butter_glb) and os.path.exists(kitchen_glb):
            def import_at(glb_path: str, pos: tuple[float, float] | None = None) -> list[bpy.types.Object]:
                before = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=glb_path)
                added = list(set(bpy.data.objects) - before)
                if pos is not None:
                    x, z = pos
                    for obj in added:
                        if obj.parent is None:
                            obj.location = Vector((x, -z, 0.0))
                return added

            import_at(pantry_glb, (-2.4, -2.0))
            import_at(butter_glb, (-2.85, -1.95))
            kitchen_objs = import_at(kitchen_glb)
            for mat in bpy.data.materials:
                if mat.node_tree and any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                    toon(mat)
            opaque.location = Vector((-1.95, 1.95, 0.0))
            cam_main = next(obj for obj in kitchen_objs if obj.type == "CAMERA")
            render(os.path.join(folder, "scene-kitchen.png"), cam_main, 1024, 512)
            # Also render a zoomed-in close-up of the stocked pantry corner in the kitchen!
            pantry_cam = camera(
                "pantry-closeup",
                blender((-2.25, 1.55, 0.85)),
                blender((-2.40, 1.25, -2.00)),
                ortho=2.35,
            )
            render(os.path.join(folder, "scene-kitchen-pantry.png"), pantry_cam, 768, 768)


if __name__ == "__main__":
    main()
