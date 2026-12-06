"""The Punland charts ranking board, object/ranking-board: a gig-poster-style A-frame easel
showing the Top 10 acts in Punland (#392), standing next to The Holding Pen stage. <= 2,000
triangles, origin at base centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/ranking-board.py -- \\
        --out frontend/public/models/objects/ranking-board.glb \\
        [--previews docs/screenshots/blender/ranking-board]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from lib.build import Body, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, ground, stage, turnaround
from lib.scene import SIGN_FONT, box

COLOURS = {
    "wood-dark": "#2B1F18",
    "wood-mid": "#6E4628",
    "fascia": "#1A2822",
    "paper": "#D9CDB4",
    "poster-red": "#C8483B",
    "sign-gold": "#E3C58A",
    "brass": "#C9A86A",
    "ink": "#26272E",
    "teal": "#5FA39A",
}


def strut(body: Body, a, b, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Sturdy dark-timber A-frame easel resting cleanly on y = 0
    # Front tilted legs + rear brace leg
    for s in (-1, 1):
        strut(body, (s * 0.34, 0.0, 0.20), (s * 0.29, 1.56, -0.02), 0.022, 0.020, "wood-dark", sides=6)
    # Rear prop leg angled back
    strut(body, (0.0, 1.48, -0.02), (0.0, 0.0, -0.32), 0.020, 0.022, "wood-dark", sides=6)
    # Brass hinge bracket at apex & crossbars
    body.hull(box((-0.31, 1.48, -0.05), (0.31, 1.54, 0.01)), "wood-mid")
    body.hull(box((-0.36, 0.34, 0.13), (0.36, 0.40, 0.19)), "wood-mid")
    # Brass stays connecting rear leg to front crossbar
    for s in (-1, 1):
        strut(body, (s * 0.24, 0.37, 0.15), (0.0, 0.37, -0.22), 0.007, 0.007, "brass", sides=5)

    # 2. Framed gig-poster chart board resting cleanly on the front easel ledge (in front of legs!)
    bw = 0.34
    # Solid dark frame backing slab
    body.hull(box((-bw - 0.035, 0.40, 0.12), (bw + 0.035, 1.48, 0.175)), "wood-dark")
    # Recessed cream gig-poster sheet
    body.hull(box((-bw, 0.44, 0.170), (bw, 1.44, 0.185)), "paper")
    # Poster-red TOP 10 header banner
    body.hull(box((-bw + 0.02, 1.24, 0.182), (bw - 0.02, 1.41, 0.194)), "poster-red")
    # Gold pinstripe rule under header
    body.hull(box((-bw + 0.025, 1.205, 0.182), (bw - 0.025, 1.222, 0.192)), "sign-gold")

    # 3. Top-10 ranked chart bars (#1 highlighted in fascia green + sign-gold crown star for Bark Anthony!)
    # Rank #1 highlight band
    body.hull(box((-bw + 0.03, 1.095, 0.183), (bw - 0.03, 1.185, 0.193)), "fascia")
    body.hull(box((-bw + 0.05, 1.115, 0.191), (-bw + 0.11, 1.165, 0.199)), "sign-gold")  # #1 badge
    body.hull(box((-bw + 0.14, 1.125, 0.191), (bw - 0.07, 1.158, 0.199)), "sign-gold")  # Bark Anthony bar

    # Ranks #2..#10 crisp chart bars with rank pips and varied name widths
    widths = (0.72, 0.60, 0.68, 0.52, 0.64, 0.48, 0.58, 0.54, 0.44)
    for idx, frac in enumerate(widths):
        ry = 1.045 - idx * 0.064
        pip_col = "poster-red" if idx < 2 else "teal"
        body.hull(box((-bw + 0.05, ry - 0.016, 0.184), (-bw + 0.10, ry + 0.016, 0.192)), pip_col)
        bar_end = (-bw + 0.13) + (2 * bw - 0.19) * frac
        body.hull(box((-bw + 0.13, ry - 0.012, 0.184), (bar_end, ry + 0.012, 0.191)), "ink")

    # Brass corner pins holding the poster
    for cx in (-bw + 0.025, bw - 0.025):
        for cy in (0.465, 1.415):
            body.hull(box((cx - 0.012, cy - 0.012, 0.190), (cx + 0.012, cy + 0.012, 0.202)), "brass")

    return body


def add_header_text(mat_gold: bpy.types.Material) -> bpy.types.Object:
    """Crisp extruded Bebas Neue 'TOP 10' sign on the red header banner (kept super low-poly)."""
    curve = bpy.data.curves.new("top10", "FONT")
    curve.body = "TOP 10"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.115
    curve.space_character = 1.25
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.004
    curve.materials.append(mat_gold)
    obj = bpy.data.objects.new("top10", curve)
    bpy.context.scene.collection.objects.link(obj)
    # glTF (0, 1.325, 0.198) -> Blender (0, -0.198, 1.325), rotated +90 X to face +Z (Blender -Y)
    obj.location = (0.0, -0.198, 1.325)
    obj.rotation_euler = (1.5707963, 0.0, 0.0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj


def main() -> None:
    args = arguments("Build the Punland charts ranking board prop (object/ranking-board).")
    empty_scene()
    body = build()
    board = body.finish("ranking-board")
    # Join compact low-poly 'TOP 10' lettering into the board mesh (keeps <= 2,000 tris!)
    text_obj = add_header_text(body.materials["sign-gold"])
    bpy.ops.object.select_all(action="DESELECT")
    board.select_set(True)
    text_obj.select_set(True)
    bpy.context.view_layer.objects.active = board
    bpy.ops.object.join()
    export_glb(args.out)
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(board, args.previews, 1.65)


if __name__ == "__main__":
    main()
