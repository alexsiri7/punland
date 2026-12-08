"""The Punland charts ranking board, object/ranking-board: a gig-poster-style A-frame walnut easel
showing the Top 10 acts in Punland (#392), standing next to The Holding Pen stage. Features
chamfered easel legs, brass apex hinges & support stays, a chalk-tray ledge with chalk and eraser,
a framed gig-poster with Bebas Neue "TOP 10", flanking stars, gold #1 star badge, varied chart bars
with score dots, and bevelled brass corner tacks. <= 2,000 triangles, origin at base centre (y = 0),
glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/ranking-board.py -- \\
        --out frontend/public/models/objects/ranking-board.glb \\
        [--previews docs/screenshots/blender/ranking-board]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, ground, stage, turnaround
from lib.scene import SIGN_FONT, box

# STYLE.md indie-dusk palette
COLOURS = {
    "wood-dark": "#3A271D",   # Warm dark walnut easel frame (reads cleanly against dusk rooms)
    "wood-mid": "#6E4628",    # Chamfered crossbars, moulding trim & ledge
    "fascia": "#1E3029",      # Deep Holding Pen green highlight for #1 slot
    "paper": "#E6D9C0",       # Warm gig-poster cream parchment
    "poster-red": "#C8483B",  # STYLE.md Poster red header banner & top-3 rank pips
    "sign-gold": "#E3C58A",   # STYLE.md Sign gold lettering, #1 star & frame fillet
    "brass": "#C99A54",       # Brass hinges, stays & corner tacks
    "ink": "#26272E",         # Chart bars & chalkboard eraser felt
    "teal": "#5FA39A",        # STYLE.md Spray teal rank pips
    "chalk": "#EFECE4",       # White chalk stick on the ledge
}


def strut(body: Body, a, b, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def add_star_z(body: Body, cx: float, cy: float, z0: float, z1: float, r_out: float, r_in: float, part: str, points: int = 5) -> None:
    """Crisp faceted star badge on the board face (+Z)."""
    for k in range(points):
        a_mid = math.pi / 2 + 2 * math.pi * k / points
        a_l = a_mid - math.pi / points
        a_r = a_mid + math.pi / points
        tri = [
            (cx, cy),
            (cx + r_in * math.cos(a_l), cy + r_in * math.sin(a_l)),
            (cx + r_out * math.cos(a_mid), cy + r_out * math.sin(a_mid)),
            (cx + r_in * math.cos(a_r), cy + r_in * math.sin(a_r)),
        ]
        body.hull([(x, y, z) for x, y in tri for z in (z0, z1)], part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Sturdy dark-walnut A-frame easel resting cleanly on y = 0 with rubber foot caps
    for s in (-1, 1):
        strut(body, (s * 0.34, 0.0, 0.20), (s * 0.28, 1.56, -0.02), 0.025, 0.022, "wood-dark", sides=6)
        strut(body, (s * 0.34, 0.0, 0.20), (s * 0.338, 0.04, 0.194), 0.028, 0.027, "ink", sides=6)
    # Rear prop leg angled back with foot cap & brass hinge crown
    strut(body, (0.0, 1.50, -0.02), (0.0, 0.0, -0.34), 0.022, 0.025, "wood-dark", sides=6)
    strut(body, (0.0, 0.0, -0.34), (0.0, 0.04, -0.332), 0.028, 0.027, "ink", sides=6)
    # Top decorative crossbar & brass hinge plate
    body.hull(box((-0.32, 1.49, -0.055), (0.32, 1.555, 0.015)), "wood-mid")
    body.hull(box((-0.05, 1.485, -0.062), (0.05, 1.562, 0.022)), "brass")
    # Lower easel support crossbar + proud chalk-tray ledge in front
    body.hull(box((-0.38, 0.34, 0.13), (0.38, 0.405, 0.20)), "wood-mid")
    body.hull(box((-0.37, 0.375, 0.195), (0.37, 0.405, 0.255)), "wood-mid")
    body.hull(box((-0.37, 0.405, 0.240), (0.37, 0.422, 0.256)), "wood-dark")  # front lip on chalk tray
    # Stick of white chalk & wood-backed felt eraser resting on the ledge!
    strut(body, (-0.22, 0.415, 0.222), (-0.11, 0.415, 0.225), 0.0085, 0.0080, "chalk", sides=6)
    body.hull(box((0.14, 0.405, 0.205), (0.25, 0.422, 0.238)), "ink")
    body.hull(box((0.142, 0.422, 0.207), (0.248, 0.440, 0.236)), "wood-mid")
    # Brass support stays linking rear leg to front legs
    for s in (-1, 1):
        strut(body, (s * 0.25, 0.37, 0.15), (0.0, 0.37, -0.24), 0.008, 0.008, "brass", sides=5)

    # 2. Stepped bevelled wooden frame & framed gig-poster chart board
    bw = 0.345
    # Outer walnut frame rails (stepped around recessed poster for genuine depth!)
    body.hull(box((-bw - 0.040, 0.405, 0.125), (bw + 0.040, 1.485, 0.174)), "wood-dark")
    # Proud chamfered outer moulding rails framing the poster
    body.hull(box((-bw - 0.042, 1.445, 0.168), (bw + 0.042, 1.490, 0.198)), "wood-mid")  # top rail
    body.hull(box((-bw - 0.042, 0.402, 0.168), (bw + 0.042, 0.445, 0.198)), "wood-mid")  # bottom rail
    body.hull(box((-bw - 0.042, 0.440, 0.168), (-bw - 0.002, 1.450, 0.198)), "wood-mid")  # left stile
    body.hull(box((bw + 0.002, 0.440, 0.168), (bw + 0.042, 1.450, 0.198)), "wood-mid")  # right stile
    # Cream gig-poster sheet + subtle inner gold pinstripe border
    body.hull(box((-bw, 0.445, 0.172), (bw, 1.445, 0.186)), "paper")
    # Poster-red TOP 10 header banner
    body.hull(box((-bw + 0.018, 1.245, 0.184), (bw - 0.018, 1.415, 0.196)), "poster-red")
    # Flanking gold stars beside TOP 10
    for sx in (-bw + 0.072, bw - 0.072):
        add_star_z(body, sx, 1.330, 0.194, 0.203, 0.032, 0.014, "sign-gold", points=4)
    # Gold pinstripe rule under header
    body.hull(box((-bw + 0.022, 1.210, 0.184), (bw - 0.022, 1.226, 0.194)), "sign-gold")

    # 3. Top-10 ranked chart bars (#1 highlighted in deep fascia green + gold star + gold bar!)
    body.hull(box((-bw + 0.026, 1.100, 0.184), (bw - 0.026, 1.190, 0.194)), "fascia")
    add_star_z(body, -bw + 0.076, 1.145, 0.192, 0.202, 0.030, 0.013, "sign-gold", points=5)
    body.hull(box((-bw + 0.130, 1.130, 0.192), (bw - 0.095, 1.160, 0.200)), "sign-gold")
    body.hull(box((bw - 0.075, 1.132, 0.192), (bw - 0.042, 1.158, 0.200)), "poster-red")  # #1 score pill

    # Ranks #2..#10 crisp chart bars with rank pips, varied band-name widths, and right score ticks
    widths = (0.68, 0.56, 0.64, 0.48, 0.60, 0.45, 0.54, 0.50, 0.42)
    for idx, frac in enumerate(widths):
        ry = 1.050 - idx * 0.064
        pip_col = "poster-red" if idx < 2 else "teal"
        body.hull(box((-bw + 0.048, ry - 0.016, 0.185), (-bw + 0.100, ry + 0.016, 0.193)), pip_col)
        bar_end = (-bw + 0.130) + (2 * bw - 0.250) * frac
        body.hull(box((-bw + 0.130, ry - 0.012, 0.185), (bar_end, ry + 0.012, 0.192)), "ink")
        # Right-column compact score bar
        body.hull(box((bw - 0.082, ry - 0.010, 0.185), (bw - 0.040, ry + 0.010, 0.192)), "brass")

    # Faceted brass corner tacks pinning the poster inside the frame
    for cx in (-bw + 0.022, bw - 0.022):
        for cy in (0.468, 1.422):
            strut(body, (cx, cy, 0.186), (cx, cy, 0.202), 0.013, 0.008, "brass", sides=6)

    return body


def add_header_text(mat_gold: bpy.types.Material) -> bpy.types.Object:
    """Crisp extruded Bebas Neue 'TOP 10' sign on the red header banner."""
    curve = bpy.data.curves.new("top10", "FONT")
    curve.body = "TOP 10"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.115
    curve.space_character = 1.22
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.004
    curve.materials.append(mat_gold)
    obj = bpy.data.objects.new("top10", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (0.0, -0.200, 1.330)
    obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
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
