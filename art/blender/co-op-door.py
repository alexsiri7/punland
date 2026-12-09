"""The Co-op's shop front, object/co-op-door (#729): its doorway on the High Street, matching the
storefront in high-street.py (Co-op green fascia, cream and Sign gold). Two sliding glass doors in
brushed frames, the left one slid half open, with the lit shop behind them (shelves of goods and
a glimpse of the till light); a stone step, cream pilasters, an automatic door sensor with its red
light, and over it all a sign shaped like a chicken coop: a planked green henhouse gable with a
red roof, a ridge, a pop-hole, a hen on the ridge and CO-OP in Bebas Neue.
About 2.6 m wide and 3.5 m tall; a set prop, so no `anchor_grip`.

    blender -b --factory-startup --python art/blender/co-op-door.py -- \\
        --out frontend/public/models/objects/co-op-door.glb \\
        [--previews docs/screenshots/blender/co-op-door]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, flat, lettering, prism
from lib.palette import material
from lib.props import box, placed, rest

# high-street.py's Co-op colours and STYLE.md tokens.
COLOURS = {
    "fascia": "#1E352B",  # high-street.py coop-fascia: the Co-op's green
    "plank": "#2F4A36",  # STYLE.md Stem: the coop sign's planks, a step lighter
    "cream": "#E8E4DC",  # high-street.py coop-cream / STYLE.md UI text: pilasters and trim
    "stone": "#8E8B98",  # STYLE.md Muted slate: the step
    "stone-edge": "#A9A6B2",  # STYLE.md muted: the step's worn nosing
    "frame": "#3A3C46",  # online.py chrome-light: brushed dark door frames
    "glow": "#E8B566",  # STYLE.md Window glow: the lit shop inside
    "shelf": "#AC7A48",  # STYLE.md wood: the shelves inside
    "goods-red": "#C8483B",  # STYLE.md Poster red
    "goods-teal": "#5FA39A",  # STYLE.md Spray teal
    "goods-cream": "#D9CDB4",  # STYLE.md Flyer paper
    "roof": "#C8483B",  # STYLE.md Poster red: the coop's roof
    "roof-edge": "#8E3028",  # online.py red-dark: its ridge and eaves
    "gold": "#E3C58A",  # STYLE.md Sign gold: CO-OP and the hen's comb
    "dark": "#1C1D22",  # online.py chrome-dark: the pop-hole and sensor
    "light": "#C8483B",  # STYLE.md Poster red: the sensor's light
}
GLASS = {"glass": ("#CBE6E4", 0.28)}  # cheese-bell.py's cool glass

#: Half the doorway's width, the doors' height, the step's height.
HALF = 1.10
DOOR_TOP = 2.30
STEP = 0.10


def front(body: Body) -> None:
    """The step, pilasters, header and the lit shop behind the doors."""
    block(body, (-HALF - 0.20, 0.0, -0.10), (HALF + 0.20, STEP, 0.42), "stone", chamfer=0.02)
    block(body, (-HALF - 0.20, STEP - 0.03, 0.36), (HALF + 0.20, STEP + 0.006, 0.43), "stone-edge", chamfer=0.012)
    for sx in (-1, 1):
        x = sx * (HALF + 0.10)
        block(body, (x - 0.12, STEP, -0.12), (x + 0.12, DOOR_TOP + 0.30, 0.16), "cream", chamfer=0.025)
        # A plinth and a capital on each pilaster.
        block(body, (x - 0.14, STEP, -0.12), (x + 0.14, STEP + 0.22, 0.18), "cream", chamfer=0.02)
        block(body, (x - 0.15, DOOR_TOP + 0.24, -0.12), (x + 0.15, DOOR_TOP + 0.32, 0.19), "cream", chamfer=0.02)
        box(body, (x - 0.06, STEP + 0.40, 0.155), (x + 0.06, DOOR_TOP - 0.10, 0.165), "goods-cream")
    # The header beam over the doors, green, with a cream bead under it.
    block(body, (-HALF - 0.02, DOOR_TOP, -0.10), (HALF + 0.02, DOOR_TOP + 0.30, 0.12), "fascia", chamfer=0.02)
    block(body, (-HALF, DOOR_TOP - 0.03, -0.08), (HALF, DOOR_TOP + 0.01, 0.13), "cream", chamfer=0.01)
    # The automatic door sensor, its red light.
    block(body, (-0.16, DOOR_TOP + 0.10, 0.10), (0.16, DOOR_TOP + 0.20, 0.17), "dark", chamfer=0.015)
    ellipsoid(body, (0.11, DOOR_TOP + 0.15, 0.172), (0.014, 0.014, 0.006), "light", segs=6, rings=2)
    # The shop behind the glass: a lit back wall, shelves with goods, and the floor inside.
    block(body, (-HALF, STEP, -0.60), (HALF, DOOR_TOP, -0.55), "glow", chamfer=0.0)
    box(body, (-HALF, STEP, -0.60), (HALF, STEP + 0.005, -0.06), "goods-cream")
    for sx in (-1, 1):
        box(body, (sx * HALF, STEP, -0.60), (sx * (HALF + 0.22), DOOR_TOP + 0.30, -0.10), "fascia")
    for k, y in enumerate((0.72, 1.22, 1.72)):
        box(body, (-HALF + 0.05, y - 0.025, -0.56), (HALF - 0.05, y + 0.015, -0.40), "shelf")
        x = -HALF + 0.12
        n = 0
        while x < HALF - 0.16:
            w = 0.15 + 0.05 * ((n + k) % 3)
            h = 0.16 + 0.07 * ((n * 2 + k) % 3)
            part = ("goods-red", "goods-teal", "goods-cream")[(n + k) % 3]
            box(body, (x, y + 0.015, -0.53), (x + w, y + 0.015 + h, -0.43), part)
            x += w + 0.035
            n += 1


def doors(body: Body, glass: Body) -> None:
    """The two sliding doors: frames, glass, pull bars; the left slid half open behind the right."""
    leaf = HALF - 0.01
    # The left door slid 0.42 m open towards the left, behind the right one's plane.
    for name, (x0, x1, z) in {"left": (-HALF + 0.02, -0.44, -0.05), "right": (0.0, leaf, 0.01)}.items():
        y0, y1 = STEP + 0.005, DOOR_TOP - 0.03
        rail = 0.055
        for low, high in (
            ((x0, y0, z - 0.03), (x1, y0 + 0.14, z + 0.03)),
            ((x0, y1 - rail, z - 0.03), (x1, y1, z + 0.03)),
            ((x0, y0, z - 0.03), (x0 + rail, y1, z + 0.03)),
            ((x1 - rail, y0, z - 0.03), (x1, y1, z + 0.03)),
        ):
            block(body, low, high, "frame", chamfer=0.012)
        glass.hull([(x, y, zz) for x in (x0 + rail, x1 - rail) for y in (y0 + 0.14, y1 - rail) for zz in (z - 0.006, z + 0.006)], "glass")
        # A pull bar near the meeting edge, and a cream glare stripe across the glass.
        bx = x1 - 0.12 if name == "left" else x0 + 0.12
        block(body, (bx - 0.018, 0.85, z + 0.03), (bx + 0.018, 1.45, z + 0.07), "cream", chamfer=0.01)
        glare = [(x0 + rail + 0.08, y0 + 0.75), (x0 + rail + 0.20, y0 + 0.75), (x0 + rail + 0.55, y0 + 1.55), (x0 + rail + 0.43, y0 + 1.55)]
        prism(body, glare, z + 0.007, z + 0.009, "goods-cream", place=lambda p: p)
    # The track along the top that the doors hang from.
    block(body, (-HALF, DOOR_TOP - 0.06, -0.10), (HALF, DOOR_TOP, 0.06), "frame", chamfer=0.01)


def coop_sign(body: Body) -> None:
    """The sign: a chicken coop's gable end in green planks, red roof, a pop-hole with its ramp,
    a hen on the ridge and CO-OP in gold Bebas Neue."""
    base = DOOR_TOP + 0.30
    w, eave, peak = 0.95, base + 0.62, base + 1.02
    z0, z1 = -0.06, 0.08
    # The gable: a pentagon of green, with darker plank seams across it.
    prism(body, [(-w, base), (w, base), (w, eave), (0.0, peak), (-w, eave)], z0, z1, "plank", bevel=0.012)
    for k in range(1, 4):
        y = base + 0.155 * k
        box(body, (-w + 0.02, y - 0.008, z1 - 0.004), (w - 0.02, y + 0.008, z1 + 0.003), "fascia")
    # The roof: two red slabs over the gable, overhanging, and a dark ridge cap.
    for sx in (-1, 1):
        slab = [(0.0, peak + 0.07), (sx * (w + 0.16), eave - 0.08), (sx * (w + 0.16), eave - 0.17), (0.0, peak - 0.02)]
        prism(body, slab if sx > 0 else list(reversed(slab)), z0 - 0.10, z1 + 0.08, "roof", bevel=0.015)
    block(body, (-0.07, peak + 0.02, z0 - 0.11), (0.07, peak + 0.11, z1 + 0.09), "roof-edge", chamfer=0.02)
    # CO-OP in gold across the gable, over a cream plaque.
    block(body, (-0.66, base + 0.13, z1), (0.66, base + 0.51, z1 + 0.025), "cream", chamfer=0.02)
    lettering(body, "CO-OP", "gold", 0.26, place=placed(move=(0.0, base + 0.32, z1 + 0.028)), spacing=1.08)
    block(body, (-0.60, base + 0.16, z1 + 0.024), (0.60, base + 0.48, z1 + 0.026), "fascia", chamfer=0.0)
    # The pop-hole in the gable's top.
    prism(body, [(-0.09, eave - 0.06), (0.09, eave - 0.06), (0.09, eave + 0.08), (0.0, eave + 0.16), (-0.09, eave + 0.08)],
          z1, z1 + 0.01, "dark")
    # A hen on the ridge: a plump body, tail, head, gold comb and beak.
    hen = placed(turn=(0, 25, 0), move=(0.32, 0.0, 0.0))
    ridge_y = peak + 0.07 - 0.32 / (w + 0.16) * (peak - eave + 0.15) - 0.03
    ellipsoid(body, (0.0, ridge_y + 0.12, 0.0), (0.15, 0.11, 0.09), "cream", place=hen, segs=8, rings=4)
    ellipsoid(body, (0.11, ridge_y + 0.25, 0.0), (0.065, 0.07, 0.06), "cream", place=hen, segs=7, rings=3)
    flat(body, [(-0.12, 0.0), (-0.24, 0.16), (-0.20, 0.02), (-0.26, 0.06), (-0.14, -0.04)], -0.02, 0.02, "cream",
         place=lambda p: hen((p[0], p[1] + ridge_y + 0.14, p[2])))
    prism(body, [(0.08, 0.30), (0.10, 0.36), (0.12, 0.31), (0.14, 0.355), (0.16, 0.30)], -0.012, 0.012, "roof",
          place=lambda p: hen((p[0], p[1] + ridge_y, p[2])))
    prism(body, [(0.17, 0.245), (0.22, 0.235), (0.17, 0.22)], -0.012, 0.012, "gold",
          place=lambda p: hen((p[0], p[1] + ridge_y, p[2])))
    ellipsoid(body, (0.14, ridge_y + 0.26, 0.055), (0.012, 0.012, 0.006), "dark", place=hen, segs=5, rings=2)


def main() -> None:
    args = arguments("Build the Co-op's shop front (object/co-op-door).")
    empty_scene()
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    glass = Body({k: material(k, c, alpha=a) for k, (c, a) in GLASS.items()})
    front(body)
    doors(body, glass)
    coop_sign(body)
    obj = body.finish("co-op-door")
    pane = glass.finish("co-op-door-glass")
    shift = rest(obj)
    for v in pane.data.vertices:
        v.co += shift
    pane.parent = obj
    tris = sum(len(p.vertices) - 2 for o in (obj, pane) for p in o.data.polygons)
    print(f"co-op-door: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 3.7, "high-street")


if __name__ == "__main__":
    main()
