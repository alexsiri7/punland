"""The no-foxes sign, object/no-foxes-sign: the Co-op's enamel notice screwed to the wall (inside
beside the FREE RANGE, FAIR PRICES poster, and outside on the Co-op shopfront), put up by its
security hen, Eggy Pop. Built with three `state_*` variants:
- `state_clean` (default, first): cream enamel plate with russet fox face struck through with a red
  X over NO FOXES, held by four iron screws.
- `state_graffiti`: Paws's spray-paint vandalism — a bright teal blob over the F with a chunky L
  ("NO LOXES") and a simple sketchy fish painted right on top of the fox's face.
- `state_shielded`: sparkling clean NO FOXES encased in Co-op anti-graffiti technology (chrome
  frame, translucent cyan shield panel, and a glowing red security sensor dome on top).

    blender -b --factory-startup --python art/blender/no-foxes-sign.py -- \\
        --out frontend/public/models/objects/no-foxes-sign.glb \\
        [--previews docs/screenshots/blender/no-foxes-sign]

Built from scratch every run, glTF axes (+Y up, the notice facing +Z). It hangs on a wall: the plate
is modelled at its height on the wall, about 1.9 m up, with the origin on the floor beneath the
middle of its back (the asset contract's rule for a wall or shelf object).
"""

import math
import os
import sys
from collections.abc import Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy
from mathutils import Vector

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, plate
from lib.scene import REPO, SIGN_FONT

# Palette from docs/design/STYLE.md, theme.ts and the fox extra (art/blender/extra-fox.py).
COLOURS = {
    "enamel": "#EAE4D8",  # fox cheek cream: the plate's enamel
    "rim": "#C8483B",  # STYLE.md Accents: Poster red
    "iron": "#2A2B33",  # the screws' heads
    "iron-light": "#4A4C57",  # their rims, catching the key light
    "fur": "#C96A3A",  # the fox's russet
    "fur-dark": "#26272E",  # ear tips, eyes
    "cheek": "#F4EFE6",  # cheek ruff, a touch brighter than the enamel
    "nose": "#1C1D22",
    "cross": "#B33A2F",  # the X: a deeper red than the rim, so it reads over it
    "ink": "#2A1C1A",  # STYLE.md Ink: the lettering
    "spray-teal": "#5FA39A",  # Paws's spray-paint graffiti (fish & L)
    "spray-dark": "#264642",  # fish outline / eye / fin line
    "spray-cream": "#F4EFE6",  # paint blob covering the F + fish belly
    "chrome": "#B8C4CC",  # anti-graffiti tech housing & frame
    "chrome-dark": "#4A545E",  # sensor collar & bracket
    "bulb": "#FF4A3D",  # glowing red security sensor LED (GLOW_MATERIALS)
}

SHIELD_GLASS = ("shield-glass", "#7FE3EC", 0.28)

#: The plate: its centre height and half size; the rim shows RIM round the enamel.
PLATE_Y = 1.90
HALF = 0.28
RIM = 0.035
#: The fox's face: its centre and scale on the plate.
FACE_Y = PLATE_Y + 0.045
FACE = 0.78
#: The lettering's centre height and cap height.
TEXT_Y = PLATE_Y - HALF + RIM + 0.042
TEXT_H = 0.05


def face_plate(body: Body, points: Sequence[tuple[float, float]], part: str, z: float, thick: float = 0.004) -> None:
    """A flat piece over the (x, y) outline on the plate, its front at depth `z`, facing +Z."""
    plate(body, [(x, -y) for x, y in points], part, placed((90, 0, 0), (0, 0, z - thick)), thick=thick)


def chamfered(half_w: float, half_h: float, cut: float, cy: float) -> list[tuple[float, float]]:
    return [
        (-half_w + cut, cy - half_h),
        (half_w - cut, cy - half_h),
        (half_w, cy - half_h + cut),
        (half_w, cy + half_h - cut),
        (half_w - cut, cy + half_h),
        (-half_w + cut, cy + half_h),
        (-half_w, cy + half_h - cut),
        (-half_w, cy - half_h + cut),
    ]


def fox(points: Sequence[tuple[float, float]], mirror: bool = False) -> list[tuple[float, float]]:
    """Face points, drawn round (0, 0) at full size, scaled onto the plate (mirrored for the right side)."""
    sign = -1 if mirror else 1
    pts = [(sign * FACE * x, FACE_Y + FACE * y) for x, y in points]
    return list(reversed(pts)) if mirror else pts


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # The plate: a red rimmed back, the enamel face proud of it.
    face_plate(body, chamfered(HALF, HALF, 0.05, PLATE_Y), "rim", 0.0, thick=0.022)
    face_plate(body, chamfered(HALF - RIM, HALF - RIM, 0.035, PLATE_Y), "enamel", 0.004, thick=0.004)
    # Four screws through the rim's corners, holding it to the wall.
    for sx in (-1, 1):
        for sy in (-1, 1):
            at = placed((90, 0, 0), (sx * (HALF - 0.032), PLATE_Y + sy * (HALF - 0.032), 0.0))
            lathe(body, [(0.0, 0.0), (0.0, 0.013), (0.004, 0.012), (0.007, 0.0)], "iron-light", at, sides=8)
            box(body, (-0.009, -0.0015, 0.0), (0.009, 0.0015, 0.0075), "iron", placed((0, 0, 45 * sx * sy), (sx * (HALF - 0.032), PLATE_Y + sy * (HALF - 0.032), 0.0)))
    # The fox: ears, head, cheeks, eyes, nose (each layer a little prouder than the last).
    z = 0.007
    for mirror in (False, True):
        face_plate(body, fox([(-0.19, 0.06), (-0.17, 0.25), (-0.15, 0.27), (-0.06, 0.13)], mirror), "fur", z)
        face_plate(body, fox([(-0.165, 0.15), (-0.16, 0.25), (-0.15, 0.26), (-0.12, 0.21)], mirror), "fur-dark", z + 0.002)
    face_plate(
        body,
        fox([(-0.21, 0.07), (-0.12, 0.14), (0.12, 0.14), (0.21, 0.07), (0.17, -0.02), (0.05, -0.15), (0.0, -0.19), (-0.05, -0.15), (-0.17, -0.02)]),
        "fur",
        z + 0.001,
    )
    for mirror in (False, True):
        face_plate(body, fox([(-0.20, 0.06), (-0.16, -0.03), (-0.04, -0.15), (-0.035, -0.04), (-0.09, 0.0)], mirror), "cheek", z + 0.003)
        face_plate(body, fox([(-0.105, 0.055), (-0.055, 0.03), (-0.04, 0.055), (-0.085, 0.075)], mirror), "fur-dark", z + 0.003)
    face_plate(body, fox([(-0.035, -0.14), (0.035, -0.14), (0.0, -0.19)]), "nose", z + 0.004)
    # The red X, struck through the face, proud of everything.
    length, width = 0.46, 0.055
    for turn in (45, -45):
        box(body, (-length / 2, -width / 2, 0.0), (length / 2, width / 2, 0.008), "cross", placed((0, 0, turn), (0, FACE_Y, z + 0.006)))
    return body


def add_graffiti(body: Body) -> None:
    """Paws's hasty spray-paint job over the sign: a simple fish over the fox face, and a teal L
    over the F so NO FOXES becomes NO LOXES."""
    gz = 0.017
    # Simple sketchy fish painted right over the fox's face (swimming left):
    # Oval salmon-fish body + triangle tail fin + little top fin + eye dot.
    body_pts: list[tuple[float, float]] = []
    for k in range(14):
        a = 2.0 * math.pi * k / 14
        body_pts.append((-0.045 + 0.145 * math.cos(a), FACE_Y - 0.005 + 0.078 * math.sin(a)))
    face_plate(body, body_pts, "spray-teal", gz, thick=0.004)
    # Inner lighter highlight oval on the fish belly so the silhouette pops against the red X.
    belly_pts: list[tuple[float, float]] = []
    for k in range(10):
        a = 2.0 * math.pi * k / 10
        belly_pts.append((-0.05 + 0.10 * math.cos(a), FACE_Y - 0.015 + 0.042 * math.sin(a)))
    face_plate(body, belly_pts, "spray-cream", gz + 0.0025, thick=0.003)
    # Simple triangle tail fin on the right.
    face_plate(
        body,
        [(0.075, FACE_Y - 0.005), (0.195, FACE_Y + 0.078), (0.195, FACE_Y - 0.088)],
        "spray-teal",
        gz + 0.001,
        thick=0.004,
    )
    # Little dorsal fin on top.
    face_plate(
        body,
        [(-0.08, FACE_Y + 0.065), (-0.01, FACE_Y + 0.115), (0.03, FACE_Y + 0.062)],
        "spray-teal",
        gz + 0.001,
        thick=0.004,
    )
    # Fish eye + tiny gill/smile curve.
    eye_pts = [(-0.125 + 0.018 * math.cos(2 * math.pi * k / 8), FACE_Y + 0.014 + 0.018 * math.sin(2 * math.pi * k / 8)) for k in range(8)]
    face_plate(body, eye_pts, "spray-dark", gz + 0.005, thick=0.003)
    face_plate(
        body,
        [(-0.075, FACE_Y + 0.035), (-0.062, FACE_Y - 0.005), (-0.075, FACE_Y - 0.042), (-0.086, FACE_Y - 0.038), (-0.075, FACE_Y - 0.005), (-0.086, FACE_Y + 0.032)],
        "spray-dark",
        gz + 0.0045,
        thick=0.0025,
    )
    # Sloppy cream paint dab covering the 'F' in NO FOXES (just left of centre, around x = -0.048..0.0).
    face_plate(
        body,
        [(-0.052, TEXT_Y - 0.032), (-0.002, TEXT_Y - 0.032), (-0.002, TEXT_Y + 0.032), (-0.052, TEXT_Y + 0.032)],
        "spray-cream",
        gz - 0.003,
        thick=0.003,
    )
    # Chunky spray-teal 'L' over the covered 'F' -> "NO LOXES".
    face_plate(
        body,
        [
            (-0.044, TEXT_Y + 0.028),
            (-0.032, TEXT_Y + 0.028),
            (-0.032, TEXT_Y - 0.016),
            (-0.008, TEXT_Y - 0.016),
            (-0.008, TEXT_Y - 0.028),
            (-0.044, TEXT_Y - 0.028),
        ],
        "spray-teal",
        gz + 0.001,
        thick=0.004,
    )


def add_anti_graffiti_tech(body: Body) -> None:
    """Co-op Anti-Graffiti Tech Mk. II: brushed chrome shield frame, side nozzles, and glowing red
    security sensor dome on top of the plate."""
    # Top sensor pod & glowing red LED beacon
    top_y = PLATE_Y + HALF + 0.004
    box(body, (-0.065, top_y, -0.024), (0.065, top_y + 0.036, 0.024), "chrome-dark")
    box(body, (-0.052, top_y + 0.036, -0.018), (0.052, top_y + 0.052, 0.018), "chrome")
    lathe(
        body,
        [(top_y + 0.052, 0.022), (top_y + 0.068, 0.020), (top_y + 0.082, 0.012), (top_y + 0.088, 0.0)],
        "bulb",
        sides=12,
    )
    # Sleek chrome armoured brackets gripping the left and right edges of the sign
    for sx in (-1, 1):
        x0, x1 = (sx * (HALF + 0.002), sx * (HALF + 0.034))
        lo, hi = min(x0, x1), max(x0, x1)
        box(body, (lo, PLATE_Y - 0.16, -0.024), (hi, PLATE_Y + 0.16, 0.028), "chrome")
        box(body, (lo - 0.003, PLATE_Y - 0.04, 0.020), (hi + 0.003, PLATE_Y + 0.04, 0.036), "chrome-dark")


def build_shield_panel() -> bpy.types.Object:
    """Translucent cyan anti-graffiti forcefield glass pane hovering just proud of the sign."""
    name, hex_col, alpha = SHIELD_GLASS
    body = Body({name: material(name, hex_col, alpha=alpha)})
    face_plate(body, chamfered(HALF + 0.012, HALF + 0.012, 0.052, PLATE_Y), name, 0.028, thick=0.006)
    return body.finish("shield-panel")


def lettering(mat: bpy.types.Material, text: str = "NO FOXES") -> bpy.types.Object:
    """Sign lettering in the sign face, flat on the enamel under the fox."""
    curve = bpy.data.curves.new("no-foxes", "FONT")
    curve.body = text
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = TEXT_H / 0.7
    curve.space_character = 1.12
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.materials.append(mat)
    obj = bpy.data.objects.new("no-foxes", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = blender((0.0, TEXT_Y, 0.0085))
    obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    bpy.context.view_layer.objects.active = None
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)
    return obj


#: Where content places it: on the Co-op's back wall, right of the FREE RANGE poster.
AT, TURN = (-1.47, -4.18), 0.0


def on_wall(obj, shift: Vector | None = None) -> Vector:
    """Centres `obj`'s mesh across and through its depth, leaving its height as built: the origin
    on the floor beneath the middle of the plate."""
    mesh = obj.data
    if shift is None:
        xs = [v.co.x for v in mesh.vertices]
        ys = [v.co.y for v in mesh.vertices]
        shift = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0.0))
    for v in mesh.vertices:
        v.co += shift
    return shift


def _build_variant(
    state_name: str, *, graffiti: bool = False, shielded: bool = False, shift: Vector | None = None
) -> tuple[bpy.types.Object, Vector]:
    body = build()
    if graffiti:
        add_graffiti(body)
    if shielded:
        add_anti_graffiti_tech(body)
    sign = body.finish(state_name)
    text = lettering(body.materials["ink"])
    bpy.ops.object.select_all(action="DESELECT")
    sign.select_set(True)
    text.select_set(True)
    bpy.context.view_layer.objects.active = sign
    bpy.ops.object.join()
    used_shift = on_wall(sign, shift)
    if shielded:
        panel = build_shield_panel()
        on_wall(panel, used_shift)
        panel.parent = sign
    return sign, used_shift


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    root = bpy.data.objects.new("no-foxes-sign", None)
    bpy.context.scene.collection.objects.link(root)

    clean, shift = _build_variant("state_clean")
    clean.parent = root
    graffiti, _ = _build_variant("state_graffiti", graffiti=True, shift=shift)
    graffiti.parent = root
    shielded, _ = _build_variant("state_shielded", shielded=True, shift=shift)
    shielded.parent = root

    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        for obj in (graffiti, shielded):
            obj.hide_render = True
            for c in obj.children:
                c.hide_render = True
        turnaround(root, folder, 2.3)

        # Dedicated previews of the NO LOXES graffiti and anti-graffiti shield variants
        centre = blender((0.0, PLATE_Y, 0.0))
        cam = camera("variant", centre + blender((0.0, 0.05, 1.8)), centre, ortho=0.95)
        clean.hide_render = True
        graffiti.hide_render = False
        render(os.path.join(folder, "state-graffiti.png"), cam)
        graffiti.hide_render = True
        shielded.hide_render = False
        for c in shielded.children:
            c.hide_render = False
        render(os.path.join(folder, "state-shielded.png"), cam)

        shielded.hide_render = True
        for c in shielded.children:
            c.hide_render = True
        clean.hide_render = False
        floor.hide_render = True
        in_room([(root, AT, TURN)], os.path.join(folder, "scene-co-op.png"), "co-op")


if __name__ == "__main__":
    main()
