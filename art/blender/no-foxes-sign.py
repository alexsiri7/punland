"""The no-foxes sign, object/no-foxes-sign: the Co-op's enamel notice screwed to the wall (inside
beside the FREE RANGE, FAIR PRICES poster, and outside on the Co-op shopfront), put up by its
security hen, Eggy Pop. Built with three `state_*` variants:
- `state_clean` (default, first): cream enamel plate with russet fox face struck through with a red
  X over NO FOXES, held by four iron screws.
- `state_graffiti`: Paws's hasty vandalism — a sloppy cream dab over the F with a huge chunky
  oversized dark-ink L ("NO LOXES") and a simple black-outline sketchy fish drawn right on top of
  the fox face and red X.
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
    "spray-ink": "#1C1D22",  # bold charcoal-black marker/spray for the sketchy fish & oversized L
    "spray-cream": "#F4EFE6",  # sloppy cream paint dab covering the F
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


def face_stroke(
    body: Body,
    points: Sequence[tuple[float, float]],
    width: float,
    part: str,
    z: float,
    closed: bool = False,
) -> None:
    """A flat front-facing mitered marker stroke along `points` at depth `z`, facing +Z."""
    hw = width * 0.5
    pts = list(points)
    n = len(pts)
    left_pts: list[tuple[float, float]] = []
    right_pts: list[tuple[float, float]] = []
    for i, (x, y) in enumerate(pts):
        if not closed and i == 0:
            dx, dy = pts[1][0] - x, pts[1][1] - y
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            left_pts.append((x + nx * hw, y + ny * hw))
            right_pts.append((x - nx * hw, y - ny * hw))
        elif not closed and i == n - 1:
            dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            left_pts.append((x + nx * hw, y + ny * hw))
            right_pts.append((x - nx * hw, y - ny * hw))
        else:
            prev_p = pts[(i - 1) % n]
            next_p = pts[(i + 1) % n]
            dx0, dy0 = x - prev_p[0], y - prev_p[1]
            l0 = math.hypot(dx0, dy0) or 1.0
            n0x, n0y = -dy0 / l0, dx0 / l0
            dx1, dy1 = next_p[0] - x, next_p[1] - y
            l1 = math.hypot(dx1, dy1) or 1.0
            n1x, n1y = -dy1 / l1, dx1 / l1
            mx, my = n0x + n1x, n0y + n1y
            ml = math.hypot(mx, my)
            if ml < 1e-4:
                mx, my = n0x, n0y
            else:
                mx, my = mx / ml, my / ml
            dot = max(0.55, mx * n0x + my * n0y)
            scale = min(hw * 1.45, hw / dot)
            left_pts.append((x + mx * scale, y + my * scale))
            right_pts.append((x - mx * scale, y - my * scale))
    seg_count = n if closed else n - 1
    for i in range(seg_count):
        j = (i + 1) % n
        quad = [
            (left_pts[i][0], left_pts[i][1], z),
            (right_pts[i][0], right_pts[i][1], z),
            (right_pts[j][0], right_pts[j][1], z),
            (left_pts[j][0], left_pts[j][1], z),
        ]
        body.plate(quad, part, (0, 0, 1))


def add_graffiti(body: Body) -> None:
    """Paws's hasty vandalism over the sign: a simple bold black-outline fish doodle drawn proud
    of the fox face and red X, plus a sloppy cream dab over the F and a huge oversized L so
    NO FOXES reads NO LOXES."""
    # Red X front sits at z = 0.007 + 0.006 + 0.008 = 0.021, so draw the fish proud at gz = 0.024.
    gz = 0.024
    fy = FACE_Y - 0.005
    w = 0.017

    # Single continuous hand-drawn outline fish (swimming left, slight playful upward tilt):
    # Open V-shaped mouth on the left, smooth arched upper & lower teardrop outline crossing on the
    # right into a simple triangular tail fin.
    fish_loop = [
        # Open V mouth -> upper mouth corner
        (-0.114, fy - 0.044),
        (-0.188, fy - 0.010),
        # Smooth arched upper back -> tail cross -> lower tail tip
        (-0.158, fy + 0.042),
        (-0.106, fy + 0.084),
        (-0.042, fy + 0.104),
        (0.022, fy + 0.094),
        (0.074, fy + 0.062),
        (0.112, fy + 0.022),
        (0.162, fy - 0.020),
        (0.205, fy - 0.056),
        # Tail right edge -> upper tail tip
        (0.206, fy + 0.036),
        (0.178, fy + 0.130),
        # Upper tail -> tail cross -> smooth lower belly -> lower mouth corner
        (0.146, fy + 0.086),
        (0.112, fy + 0.022),
        (0.072, fy - 0.048),
        (0.018, fy - 0.100),
        (-0.048, fy - 0.122),
        (-0.110, fy - 0.114),
        (-0.154, fy - 0.092),
    ]
    face_stroke(body, fish_loop, w, "spray-ink", gz, closed=True)

    # Simple sketchy eye dot + curved inner gill mark inside the fish body.
    eye_cx, eye_cy, eye_r = -0.076, fy + 0.020, 0.015
    body.plate(
        [
            (eye_cx + eye_r * math.cos(2 * math.pi * k / 6), eye_cy + eye_r * math.sin(2 * math.pi * k / 6), gz + 0.0015)
            for k in range(6)
        ],
        "spray-ink",
        (0, 0, 1),
    )
    gill = [
        (-0.024, fy + 0.046),
        (-0.006, fy + 0.010),
        (-0.010, fy - 0.024),
        (-0.028, fy - 0.048),
    ]
    face_stroke(body, gill, 0.014, "spray-ink", gz + 0.0015)

    # Sloppy cream paint dab covering only the 'F' in NO FOXES (cleanly clear of 'NO' and 'OXES').
    body.plate(
        [
            (-0.048, TEXT_Y - 0.035, 0.0115),
            (-0.004, TEXT_Y - 0.033, 0.0115),
            (-0.003, TEXT_Y + 0.035, 0.0115),
            (-0.046, TEXT_Y + 0.037, 0.0115),
        ],
        "spray-cream",
        (0, 0, 1),
    )
    # Huge oversized chunky hand-scrawled 'L' towering over the covered 'F' -> "NO LOXES".
    face_stroke(
        body,
        [
            (-0.035, TEXT_Y + 0.068),
            (-0.037, TEXT_Y - 0.030),
            (0.002, TEXT_Y - 0.032),
        ],
        0.018,
        "spray-ink",
        0.014,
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
