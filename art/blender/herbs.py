"""A small bunch of fresh green herbs tied with string, object/herbs (#729): Bob Marrow's herbs
for Gordon's omelette, carried in the bag and the hand. Seven sprigs (flat parsley, a basil top
and thyme-thin stems) gathered at the bottom, fanning out into leafy tops, with a twine wrap and
bow round the gather where `anchor_grip` sits, so the paw holds the bunch by its string.

    blender -b --factory-startup --python art/blender/herbs.py -- \\
        --out frontend/public/models/objects/herbs.glb \\
        [--previews docs/screenshots/blender/herbs]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import pipe
from lib.palette import material
from lib.props import rest

# STYLE.md palette: Leaf and Stem greens, a lighter leaf for the young tops, flyer-paper twine.
COLOURS = {
    "stems": "#2F4A36",  # STYLE.md Stem
    "leaf": "#3E5E44",  # STYLE.md Leaf
    "leaf-light": "#527858",  # online.py grass-light: the young tops, so the bunch reads in greens
    "parsley": "#4D7349",  # elvis-parsley.py: garden parsley green
    "cut": "#8E9A6A",  # pale green of the cut stem ends
    "twine": "#D9CDB4",  # STYLE.md Flyer paper: the string
}

#: Where the stems are gathered and tied.
TIE_Y = 0.064
#: The paw holds the stems just under the tie, so the bow shows above it.
GRIP = (0.0, TIE_Y - 0.030, 0.0)

#: Each sprig: (top x, top y, top z, part of its leaves, leaf count, leaf length).
SPRIGS = [
    (0.000, 0.225, 0.010, "leaf-light", 8, 0.046),
    (-0.050, 0.200, 0.014, "parsley", 7, 0.042),
    (0.052, 0.205, 0.006, "parsley", 7, 0.044),
    (-0.024, 0.212, -0.036, "leaf-light", 6, 0.040),
    (0.028, 0.192, 0.042, "leaf-light", 7, 0.040),
    (-0.072, 0.160, -0.010, "leaf-light", 6, 0.038),
    (0.074, 0.166, -0.020, "parsley", 6, 0.038),
]


def leaf(
    body: Body, base: Vector, direction: Vector, facing: Vector, length: float, width: float, part: str
) -> None:
    """A pointed oval leaf from `base` along `direction`, its flat face turned to `facing`, with a
    raised midrib."""
    d = direction.normalized()
    side = d.cross(facing)
    if side.length < 1e-4:
        side = d.cross(Vector((0, 1, 0)) if abs(d.y) < 0.95 else Vector((1, 0, 0)))
    side.normalize()
    normal = side.cross(d).normalized()
    if normal.dot(facing) < 0:
        normal = -normal
    points = [
        base,
        base + d * length * 0.38 + side * width,
        base + d * length * 0.38 - side * width,
        base + d * length * 0.72 + side * width * 0.7,
        base + d * length * 0.72 - side * width * 0.7,
        base + d * length,
        base + d * length * 0.45 + normal * width * 0.28,
        base + d * length * 0.45 - normal * width * 0.12,
    ]
    body.hull([tuple(p) for p in points], part)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    for i, (tx, ty, tz, part, count, length) in enumerate(SPRIGS):
        # Each stem starts a little apart at the bottom, squeezes through the tie and fans out.
        a = 2 * math.pi * i / len(SPRIGS)
        foot = Vector((0.010 * math.cos(a), 0.0, 0.010 * math.sin(a)))
        tie = Vector((0.006 * math.cos(a), TIE_Y, 0.006 * math.sin(a)))
        top = Vector((tx, ty, tz))
        bend = tie + (top - tie) * 0.5 + Vector((tx * 0.12, 0.0, tz * 0.12))
        spine = [foot, tie, bend, top]
        pipe(body, [tuple(p) for p in spine], [0.0026, 0.0024, 0.0020, 0.0014], "stems", sides=5)
        # The cut end, a paler disc under the stem.
        pipe(body, [tuple(foot - Vector((0, 0.0012, 0))), tuple(foot + Vector((0, 0.0006, 0)))], 0.0028, "cut", sides=5)
        # Leaves up the upper stem, alternating sides, and a crown of three at the tip.
        up = (top - bend).normalized()
        out = Vector((tx, 0.0, tz))
        out = out.normalized() if out.length > 1e-4 else Vector((0, 0, 1))
        across = up.cross(out).normalized()
        facing = (out + Vector((0, 0, 0.8))).normalized()
        for k in range(count - 3):
            share = 0.15 + 0.7 * k / max(1, count - 4)
            base = bend + (top - bend) * share
            sideways = across * (1 if k % 2 else -1)
            leaf_part = "leaf" if k % 2 else part
            leaf(body, base, sideways * 0.9 + up * 0.75 + out * 0.3, facing, length * 0.85, length * 0.42, leaf_part)
        for turn, lift in ((-1, 0.45), (1, 0.45), (-0.4, 1.0), (0.4, 1.0)):
            direction = up * lift + across * turn * 0.8 + out * 0.3
            leaf(body, top, direction, facing, length, length * 0.44, part)
    # The twine: two turns round the gather, a knot, a bow's loops and two loose tails.
    for y in (TIE_Y - 0.006, TIE_Y + 0.004):
        ring = [(0.0125 * math.cos(t), y + 0.0015 * math.sin(t), 0.0125 * math.sin(t))
                for t in (2 * math.pi * k / 10 for k in range(10))]
        pipe(body, ring, 0.0024, "twine", sides=5, closed=True)
    knot = (0.0, TIE_Y - 0.001, 0.0145)
    pipe(body, [knot, (0.0, TIE_Y - 0.001, 0.0175)], 0.0042, "twine", sides=6)
    for sx in (-1, 1):
        loop = [
            (sx * 0.002, TIE_Y, 0.017),
            (sx * 0.015, TIE_Y + 0.013, 0.021),
            (sx * 0.029, TIE_Y + 0.008, 0.021),
            (sx * 0.026, TIE_Y - 0.003, 0.020),
            (sx * 0.012, TIE_Y - 0.003, 0.018),
        ]
        pipe(body, loop, 0.0021, "twine", sides=4, closed=True)
        tail = [(sx * 0.002, TIE_Y - 0.002, 0.018), (sx * 0.010, TIE_Y - 0.018, 0.021), (sx * 0.014, TIE_Y - 0.034, 0.020)]
        pipe(body, tail, [0.0020, 0.0018, 0.0015], "twine", sides=4)
    return body


def main() -> None:
    args = arguments("Build the bunch of herbs tied with string (object/herbs).")
    empty_scene()
    obj = build().finish("herbs")
    shift = rest(obj)
    grip = gltf(blender(GRIP) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.25)


if __name__ == "__main__":
    main()
