"""The pub specials chalkboard, object/specials-board: a dark mahogany-framed chalkboard mounted
on the back wall of The Three Crows above the beer taps under the brass wall sconce, advertising
Nina's house special — the Milktini — with a chalk ledge holding a stick of chalk and an eraser,
and a little chalk martini-glass doodle under the lettering.

    blender -b --factory-startup --python art/blender/specials-board.py -- \\
        --out frontend/public/models/objects/specials-board.glb \\
        [--previews docs/screenshots/blender/specials-board]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, facing +Z). Modelled at wall
height (centre at y = 1.74 m, origin on the floor beneath the middle of its back).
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
from lib.props import box
from lib.scene import REPO, SIGN_FONT

COLOURS = {
    "wood": "#4A3122",        # dark pub mahogany outer frame
    "wood-dark": "#332016",   # recessed inner moulding & chalk ledge shadow
    "wood-light": "#6E4628",  # bar-matching bevel highlight on ledge
    "brass": "#C9A255",       # corner studs & hanging brackets
    "slate": "#1E2428",       # matte chalkboard slate surface
    "chalk": "#F4F1EA",       # crisp white chalk lettering & doodle
    "chalk-gold": "#E3C58A",  # warm yellow chalk header & border rule
    "chalk-teal": "#6FA39A",  # subtle teal chalk accent on anchovy doodle
    "eraser-wood": "#9B6D44", # wooden eraser back
    "eraser-felt": "#3A3C42", # dark felt eraser pad
}

#: Wall mounting height (centre of board) and half-dimensions, sized to fit cleanly between
#: the timber post (x = 0.775) and the back-bar gantry (x = 1.286) under the sconce (y = 2.34).
BOARD_Y = 1.74
HALF_W = 0.21
HALF_H = 0.28
FRAME = 0.030
DEPTH = 0.026

#: Where rooms/pub places it: right above the beer taps, flush over the back wall.
AT, TURN = (1.01, -3.89), 0.0


def face_stroke(
    body: Body,
    points: Sequence[tuple[float, float]],
    width: float,
    part: str,
    z: float,
    closed: bool = False,
) -> None:
    """Flat front-facing chalk stroke along `points` at depth `z`, facing +Z."""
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
            scale = min(hw * 1.4, hw / dot)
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


def build_board() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    y0, y1 = BOARD_Y - HALF_H, BOARD_Y + HALF_H

    # Backing slate board.
    box(body, (-HALF_W + 0.010, y0 + 0.010, 0.0), (HALF_W - 0.010, y1 - 0.010, 0.014), "slate")

    # Dark mahogany outer frame rails.
    box(body, (-HALF_W, y1 - FRAME, 0.0), (HALF_W, y1, DEPTH), "wood")
    box(body, (-HALF_W, y0, 0.0), (HALF_W, y0 + FRAME, DEPTH), "wood")
    box(body, (-HALF_W, y0 + FRAME, 0.0), (-HALF_W + FRAME, y1 - FRAME, DEPTH), "wood")
    box(body, (HALF_W - FRAME, y0 + FRAME, 0.0), (HALF_W, y1 - FRAME, DEPTH), "wood")

    # Inner dark-wood bevel lip around the slate opening.
    in_w = HALF_W - FRAME
    in_y0, in_y1 = y0 + FRAME, y1 - FRAME
    lip = 0.007
    box(body, (-in_w, in_y1 - lip, 0.012), (in_w, in_y1, 0.020), "wood-dark")
    box(body, (-in_w, in_y0, 0.012), (in_w, in_y0 + lip, 0.020), "wood-dark")
    box(body, (-in_w, in_y0 + lip, 0.012), (-in_w + lip, in_y1 - lip, 0.020), "wood-dark")
    box(body, (in_w - lip, in_y0 + lip, 0.012), (in_w, in_y1 - lip, 0.020), "wood-dark")

    # Four brass corner studs on the frame.
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * (HALF_W - FRAME * 0.5)
            cy = BOARD_Y + sy * (HALF_H - FRAME * 0.5)
            box(body, (cx - 0.008, cy - 0.008, DEPTH), (cx + 0.008, cy + 0.008, DEPTH + 0.006), "brass")

    # Wooden chalk ledge projecting from the bottom rail.
    ledge_y0, ledge_y1 = y0 + 0.003, y0 + 0.020
    box(body, (-HALF_W + 0.014, ledge_y0, DEPTH), (HALF_W - 0.014, ledge_y1, DEPTH + 0.040), "wood-light")
    box(body, (-HALF_W + 0.014, ledge_y0, DEPTH + 0.034), (HALF_W - 0.014, ledge_y1 + 0.008, DEPTH + 0.040), "wood")

    # Stick of white chalk resting on the left of the ledge.
    box(body, (-0.11, ledge_y1, DEPTH + 0.010), (-0.05, ledge_y1 + 0.009, DEPTH + 0.019), "chalk")

    # Felt chalkboard eraser resting on the right of the ledge.
    box(body, (0.05, ledge_y1, DEPTH + 0.006), (0.125, ledge_y1 + 0.009, DEPTH + 0.029), "eraser-felt")
    box(body, (0.05, ledge_y1 + 0.009, DEPTH + 0.006), (0.125, ledge_y1 + 0.019, DEPTH + 0.029), "eraser-wood")

    # Crisp chalk border rule & divider line on the slate face.
    cz = 0.016
    rx0, rx1 = -in_w + 0.018, in_w - 0.018
    ry0, ry1 = in_y0 + 0.018, in_y1 - 0.018
    face_stroke(body, [(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)], 0.0045, "chalk-gold", cz, closed=True)
    div_y = BOARD_Y + 0.132
    face_stroke(body, [(rx0 + 0.016, div_y), (rx1 - 0.016, div_y)], 0.004, "chalk-gold", cz)

    # Chalk martini glass doodle in the lower half of the board.
    gx, gy = 0.0, BOARD_Y - 0.095
    face_stroke(body, [(gx - 0.056, gy + 0.050), (gx, gy - 0.010), (gx + 0.056, gy + 0.050)], 0.0065, "chalk", cz)
    face_stroke(body, [(gx - 0.058, gy + 0.050), (gx + 0.058, gy + 0.050)], 0.006, "chalk", cz)
    face_stroke(body, [(gx - 0.040, gy + 0.036), (gx + 0.040, gy + 0.036)], 0.005, "chalk-gold", cz)
    face_stroke(body, [(gx, gy - 0.010), (gx, gy - 0.070)], 0.0065, "chalk", cz)
    face_stroke(body, [(gx - 0.035, gy - 0.070), (gx + 0.035, gy - 0.070)], 0.0065, "chalk", cz)
    face_stroke(body, [(gx - 0.030, gy + 0.020), (gx + 0.064, gy + 0.078)], 0.0045, "chalk-gold", cz + 0.001)
    face_stroke(
        body,
        [(gx + 0.008, gy + 0.043), (gx + 0.026, gy + 0.055), (gx + 0.040, gy + 0.048), (gx + 0.025, gy + 0.038)],
        0.007,
        "chalk-teal",
        cz + 0.0015,
        closed=True,
    )

    return body


def add_text_mesh(text: str, y: float, height: float, mat: bpy.types.Material, z: float = 0.017) -> bpy.types.Object:
    curve = bpy.data.curves.new(f"txt-{text}", "FONT")
    curve.body = text
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = height / 0.7
    curve.space_character = 1.06
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.materials.append(mat)
    obj = bpy.data.objects.new(f"txt-{text}", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = blender((0.0, y, z))
    obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def main() -> None:
    args = arguments("Build the pub specials chalkboard (object/specials-board).")
    empty_scene()

    body = build_board()
    board = body.finish("specials-board")
    t1 = add_text_mesh("HOUSE SPECIAL", BOARD_Y + 0.178, 0.032, body.materials["chalk-gold"])
    t2 = add_text_mesh("MILKTINI", BOARD_Y + 0.072, 0.062, body.materials["chalk"])
    t3 = add_text_mesh("ON THE HOUSE", BOARD_Y - 0.200, 0.024, body.materials["chalk-gold"])

    bpy.ops.object.select_all(action="DESELECT")
    for o in (board, t1, t2, t3):
        o.select_set(True)
    bpy.context.view_layer.objects.active = board
    bpy.ops.object.join()

    mesh = board.data
    xs = [v.co.x for v in mesh.vertices]
    shift = Vector((-(min(xs) + max(xs)) / 2, 0.0, 0.0))
    for v in mesh.vertices:
        v.co += shift

    tris = sum(len(p.vertices) - 2 for p in board.data.polygons)
    print(f"specials-board: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(board, folder, 2.3)

        centre = blender((0.0, BOARD_Y, 0.02))
        cam = camera("closeup", centre + blender((0.0, 0.02, 1.5)), centre, ortho=0.72)
        render(os.path.join(folder, "closeup.png"), cam)

        floor.hide_render = True
        in_room([(board, AT, TURN)], os.path.join(folder, "scene-pub.png"), "pub")


if __name__ == "__main__":
    main()
