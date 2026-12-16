"""A small brass padlock key on a split ring, object/stall-key (#950): the key to the bathroom's
last stall padlock that Bark Anthony wears on his collar on stage. Holdable (`anchor_grip` at the
top brass ring) so the key hangs cleanly from the paw or collar, with a chamfered hexagonal brass
bow, pierced collar hole, grooved blade and crisp serrated bitting teeth.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/stall-key.py -- \\
        --out frontend/public/models/objects/stall-key.glb \\
        [--previews docs/screenshots/blender/stall-key]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, pipe, prism
from lib.palette import material
from lib.props import placed, rest

# STYLE.md indie-dusk warm brass tones (matching cop-keys.py & stall-padlock.py).
COLOURS = {
    "brass": "#E3C58A",       # STYLE.md Sign gold: bright brass ring & key bow highlight
    "brass-warm": "#C99A54",  # STYLE.md Lamp amber: key bow body & grooved blade
    "brass-deep": "#9A6E38",  # Tarnished antique brass: recessed bow panel, collar & groove
}

#: Centre of the brass split key ring before resting on y = 0.
RING_Y = 0.112
RING_R = 0.019


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Brass split key ring at the top (XY plane around RING_Y)
    ring_pts = []
    sides = 14
    for k in range(sides + 3):
        a = 2.0 * math.pi * k / sides
        z = -0.0018 + 0.0036 * (k / (sides + 2))
        ring_pts.append((RING_R * math.cos(a), RING_Y + RING_R * math.sin(a), z))
    pipe(body, ring_pts, 0.0032, "brass", sides=6, closed=False)

    # Small brass jump-ring connecting the top of the key bow to the split ring (turned 90 deg in YZ)
    jump_y = RING_Y - RING_R - 0.003
    jump_pts = [
        (0.0, jump_y + 0.0068 * math.sin(2 * math.pi * k / 10), 0.0068 * math.cos(2 * math.pi * k / 10))
        for k in range(10)
    ]
    pipe(body, jump_pts, 0.0022, "brass-warm", sides=5, closed=True)

    # 2. Chunky hexagonal/trefoil brass padlock-key bow (head) hanging below the jump ring
    bow_y = jump_y - 0.022
    bow_outline = [
        (-0.012, 0.019),
        (0.012, 0.019),
        (0.022, 0.006),
        (0.020, -0.010),
        (0.010, -0.019),
        (-0.010, -0.019),
        (-0.020, -0.010),
        (-0.022, 0.006),
    ]
    p_bow = placed(move=(0.0, bow_y, 0.0))
    prism(body, bow_outline, -0.0034, 0.0034, "brass-warm", place=p_bow, bevel=0.0014)
    # Embossed bright-brass outer rim bead & antique recessed centre boss on both front & back
    inner_bow = [(x * 0.68, y * 0.68) for x, y in bow_outline]
    prism(body, inner_bow, -0.0040, 0.0040, "brass", place=p_bow, bevel=0.0008)
    # Pierced-look antique eyelet collar near top of bow
    eye_pts = [
        (0.0045 * math.cos(2 * math.pi * k / 8), bow_y + 0.011 + 0.0045 * math.sin(2 * math.pi * k / 8), 0.0)
        for k in range(8)
    ]
    pipe(body, eye_pts, 0.0022, "brass-deep", sides=4, closed=True)

    # 3. Stepped brass shoulder collar + grooved flat key blade running down to y = 0
    collar_y = bow_y - 0.021
    block(body, (-0.0105, collar_y - 0.005, -0.0042), (0.0105, collar_y + 0.004, 0.0042), "brass", chamfer=0.0014)

    blade_top = collar_y - 0.004
    blade_bot = 0.002
    # Main flat bevelled brass key spine
    block(body, (-0.0062, blade_bot, -0.0026), (0.0045, blade_top, 0.0026), "brass-warm", chamfer=0.0009)
    # Central longitudinal dark-brass keyway milling groove along both sides of the blade
    block(body, (-0.0022, blade_bot + 0.004, -0.0030), (0.0012, blade_top - 0.003, 0.0030), "brass-deep", chamfer=0.0004)
    # Bevelled tip point at bottom of blade
    tip = [(-0.0060, blade_bot + 0.004), (0.0045, blade_bot + 0.004), (0.0020, 0.000), (-0.0045, 0.000)]
    prism(body, tip, -0.0022, 0.0022, "brass", bevel=0.0006)

    # 4. Crisp serrated brass bitting teeth along the +X edge of the blade
    teeth = [
        # (y_lo, y_hi, x_tip)
        (0.006, 0.014, 0.0155),
        (0.017, 0.024, 0.0120),
        (0.027, 0.036, 0.0170),
        (0.039, 0.046, 0.0135),
    ]
    for y0, y1, xt in teeth:
        tooth = [(0.003, y0 - 0.001), (xt, y0 + 0.001), (xt, y1 - 0.001), (0.003, y1 + 0.001)]
        prism(body, tooth, -0.0022, 0.0022, "brass", bevel=0.0006)

    return body


def main() -> None:
    args = arguments("Build the small brass stall key on a split ring (object/stall-key).")
    empty_scene()
    obj = build().finish("stall-key")
    shift = rest(obj)
    # `anchor_grip` at the top brass split ring so the key hangs cleanly from a paw or collar!
    ring_world = gltf(blender((0.0, RING_Y, 0.0)) + shift)
    anchor("anchor_grip", (ring_world.x, ring_world.y, ring_world.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"stall-key: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.16, held=True)


if __name__ == "__main__":
    main()
