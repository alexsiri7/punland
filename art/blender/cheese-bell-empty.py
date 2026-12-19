"""Empty glass bell cloche with wooden platter, RESERVED tag, and a few tiny golden cheese crumbs,
object/cheese-bell-empty: replaces `object/cheese-bell` on Gordon's kitchen pantry top shelf once
Paws swipes the whole wheel of cheese in Act 1.

Matches `art/blender/cheese-bell.py`'s exact dimensions, origin (floor y = 0, board at SHELF_Y =
1.60 m, top at 1.95 m), turned walnut/oak platter, brass groove, RESERVED tent card with Bebas Neue
lettering, bevelled transparent glass cloche dome, glossy specular ribbons, and brass finial knob —
with the cheese wheel, golden glow pool, and magic sparkles completely gone, leaving only the bare
platter and four tiny faceted golden cheese crumbs under the glass dome.

Built from scratch every run, <= 2,000 tris, origin at floor base centre (y = 0), glTF axes
(+Y up, +Z front), with `anchor_grip` at board height.

    blender -b --factory-startup --python art/blender/cheese-bell-empty.py -- \\
        --out frontend/public/models/objects/cheese-bell-empty.glb \\
        [--previews docs/screenshots/blender/cheese-bell-empty]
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

OPAQUE_COLOURS = {
    "wood-dark": "#3A251A",     # turned walnut cheese board foot & bevel
    "wood-warm": "#7E502D",     # warm oiled oak board top
    "wood-mark": "#6B4223",     # subtle oiled ring left where the cheese wheel sat
    "brass": "#D8B36C",         # gleaming brass finial knob & cloche collar
    "brass-dark": "#98733B",    # brass ring groove & easel clip
    "cheese-rind": "#D99238",   # golden cheese crumb tone matching cheese-bell.py
    "cheese-crumb": "#F0BE59",  # lighter golden interior crumb tone
    "bulb": "#FFF4CC",          # crisp unlit flat glass specular highlights & finial glint
    "card": "#F0E8D4",          # cream RESERVED placard card
    "tag-red": "#C8483B",       # STYLE.md Poster red: RESERVED tag header & border accent
    "ink": "#2A1C1A",           # STYLE.md Architecture ink: RESERVED Bebas Neue lettering
}

GLASS_COLOURS = {
    "cloche-glass": ("#CBE6E4", 0.24),  # transparent cool-tinted glass bell dome
    "cloche-rim": ("#EDF7F6", 0.50),    # crisp translucent glass base rim catching edge light
}

#: Pantry top shelf surface height (metres above floor origin y = 0), matching cheese-bell.py.
SHELF_Y = 1.60

#: Shared glass dome profile (y relative to SHELF_Y, radius), identical to cheese-bell.py.
CLOCHE_PROFILE: list[tuple[float, float]] = [
    (0.028, 0.097),
    (0.036, 0.093),
    (0.052, 0.091),
    (0.185, 0.088),
    (0.222, 0.083),
    (0.256, 0.070),
    (0.282, 0.048),
    (0.298, 0.024),
    (0.304, 0.008),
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
    """Turned round wooden cheese platter (r = 0.114 m, h = 0.028 m) identical to cheese-bell.py,
    with bare oiled oak centre and subtle ghost circle where the cheese wheel used to sit."""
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
        (0.028, 0.074, "wood-mark"),
        (0.0285, 0.074, "wood-mark"),
        (0.0285, 0.000, "wood-mark"),
    ]
    add_lathe_bands(body, profile, sides=16, place=place)


def build_cheese_crumbs(body: Body, place: Place) -> None:
    """Four tiny faceted golden cheese crumbs left behind on the bare wooden platter."""
    crumbs = (
        (-0.028, 0.0285, 0.022, 0.0085, 0.0062, 0.0072, (8, 24, -6), "cheese-crumb"),
        (0.018, 0.0285, -0.014, 0.0072, 0.0052, 0.0065, (-6, 112, 10), "cheese-rind"),
        (0.034, 0.0285, 0.030, 0.0058, 0.0044, 0.0052, (12, -45, 4), "cheese-crumb"),
        (-0.008, 0.0285, -0.034, 0.0066, 0.0048, 0.0058, (-10, 68, -8), "cheese-rind"),
    )
    for cx, cy, cz, sx, sy, sz, rot, part in crumbs:
        cp = placed(turn=rot, move=(cx, cy, cz))
        # Irregular angular faceted cheese-crumb polyhedron resting flat on the platter.
        pts = [
            place(cp((-sx, 0.0, -sz * 0.7))),
            place(cp((sx * 0.9, 0.0, -sz * 0.85))),
            place(cp((sx, 0.0, sz * 0.65))),
            place(cp((-sx * 0.6, 0.0, sz))),
            place(cp((-sx * 0.45, sy, -sz * 0.2))),
            place(cp((sx * 0.5, sy * 0.85, sz * 0.3))),
            place(cp((0.0, sy * 1.15, -sz * 0.1))),
        ]
        body.hull(pts, part)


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
        (0.348, 0.006, "bulb"),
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
    """Flat unlit specular reflection ribbon hugging 1.8 mm proud of the glass dome surface."""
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
        mid = (a0.co + a1.co + b0.co + b1.co) * 0.25
        outward = Vector((mid.x, mid.y, 0.0))
        if f.normal.dot(outward) < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def build_highlights(body: Body, place: Place) -> None:
    """Crisp flat toon specular ribbons on the glass bell (no floating magic sparkles now that
    the cheese is gone!)."""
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

    twin_ribbon = [
        (0.130, -21.0, 1.4),
        (0.180, -21.0, 2.2),
        (0.228, -21.0, 2.4),
        (0.262, -21.0, 1.2),
    ]
    add_glass_highlight_strip(body, twin_ribbon, place)

    rim_glint = [
        (0.056, 36.0, 2.4),
        (0.088, 36.0, 3.6),
        (0.116, 36.0, 1.8),
    ]
    add_glass_highlight_strip(body, rim_glint, place)


def build_reserved_tag(body: Body, place: Place) -> tuple[Place, float, float]:
    """Small cream-and-red RESERVED tent card identical to cheese-bell.py."""
    tag_local = placed(turn=(-18.0, -8.0, 0.0), move=(0.038, 0.025, 0.128))

    def tp(pt: Point) -> Point:
        return place(tag_local(pt))

    hw, hh, ht = 0.056, 0.024, 0.0028
    box(body, (-hw, -hh, -ht), (hw, hh, ht), "card", place=tp)
    box(body, (-hw + 0.003, hh - 0.0062, ht), (hw - 0.003, hh - 0.0018, ht + 0.0014), "tag-red", place=tp)
    box(body, (-hw + 0.003, -hh + 0.0018, ht), (hw - 0.003, -hh + 0.0052, ht + 0.0014), "tag-red", place=tp)
    easel_p = placed(turn=(22.0, -8.0, 0.0), move=(0.039, 0.023, 0.115))
    box(body, (-0.040, -0.018, -0.002), (0.040, 0.018, 0.002), "card", place=lambda p: place(easel_p(p)))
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
    """Separate transparent glass bell mesh (`cloche-glass`, alpha 0.24)."""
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
    build_cheese_crumbs(body, to_shelf)
    build_brass_knob(body, to_shelf)
    build_highlights(body, to_shelf)
    tag_place, tag_z, _ = build_reserved_tag(body, to_shelf)

    opaque = body.finish("cheese-bell-empty")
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
    args = arguments("Build the empty glass cheese bell prop (object/cheese-bell-empty).")
    empty_scene()
    opaque, glass = build()
    anchor("anchor_grip", (0.0, SHELF_Y + 0.015, 0.0))

    opaque_tris = sum(len(p.vertices) - 2 for p in opaque.data.polygons)
    glass_tris = sum(len(p.vertices) - 2 for p in glass.data.polygons)
    print(f"cheese-bell-empty: {opaque_tris} opaque + {glass_tris} glass = {opaque_tris + glass_tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, render, stage, toon

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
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

        opaque.rotation_euler = (0.0, 0.0, math.radians(-16))
        hero_cam = camera("closeup", centre + blender((-0.18, 0.42, 1.35)), centre, ortho=0.40)
        render(os.path.join(folder, "closeup.png"), hero_cam)
        opaque.rotation_euler = (0.0, 0.0, 0.0)
        shelf_obj.hide_render = True

        # Combined kitchen pantry preview showing the emptied cloche in context!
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
            pantry_cam = camera(
                "pantry-closeup",
                blender((-2.25, 1.55, 0.85)),
                blender((-2.40, 1.25, -2.00)),
                ortho=2.35,
            )
            render(os.path.join(folder, "scene-kitchen-pantry.png"), pantry_cam, 768, 768)


if __name__ == "__main__":
    main()
