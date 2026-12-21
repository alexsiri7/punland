"""The no-foxes sign, object/no-foxes-sign: the Co-op's enamel notice screwed to the back wall
beside the FREE RANGE, FAIR PRICES poster, put up by its security hen, Eggy Pop. A cream enamel
plate in a poster-red rim, held by four iron screws: a russet fox's face with cream cheeks, cupped dark-tipped ears and a black nose,
struck through with a fat red X, over NO FOXES in the sign face (Bebas Neue). It is the clue to the
Act 1 egg: the one thing the hen who fears nothing is afraid of.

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
}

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


def lettering(mat: bpy.types.Material) -> bpy.types.Object:
    """NO FOXES in the sign face, flat on the enamel under the fox."""
    curve = bpy.data.curves.new("no-foxes", "FONT")
    curve.body = "NO FOXES"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = TEXT_H / 0.7
    curve.space_character = 1.12
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 2
    curve.materials.append(mat)
    obj = bpy.data.objects.new("no-foxes", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = blender((0.0, TEXT_Y, 0.0085))
    obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj


#: Where content places it: on the Co-op's back wall, right of the FREE RANGE poster.
AT, TURN = (-1.47, -4.18), 0.0


def on_wall(obj) -> None:
    """Centres `obj`'s mesh across and through its depth, leaving its height as built: the origin
    on the floor beneath the middle of the plate."""
    mesh = obj.data
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    shift = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0.0))
    for v in mesh.vertices:
        v.co += shift


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    body = build()
    sign = body.finish("no-foxes-sign")
    text = lettering(body.materials["ink"])
    bpy.ops.object.select_all(action="DESELECT")
    sign.select_set(True)
    text.select_set(True)
    bpy.context.view_layer.objects.active = sign
    bpy.ops.object.join()
    on_wall(sign)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(sign, folder, 2.3)
        floor.hide_render = True
        in_room([(sign, AT, TURN)], os.path.join(folder, "scene-co-op.png"), "co-op")


if __name__ == "__main__":
    main()
