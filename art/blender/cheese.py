"""A wedge of yellow cheese with a few holes, object/cheese (#729): Gordon's cheese, borrowed
forever, carried in the bag and the hand. A bevelled wedge cut from a round, its point to the
front right, an amber rind round the curved back, and a few eyes on its cut faces and top, two of
them on its edges. `anchor_grip` sits under the middle of the wedge, where a paw holds it.

    blender -b --factory-startup --python art/blender/cheese.py -- \\
        --out frontend/public/models/objects/cheese.glb \\
        [--previews docs/screenshots/blender/cheese]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.kit import prism
from lib.palette import material
from lib.props import placed, rest

# STYLE.md Window glow for the cheese, Lamp amber for its eyes, cheese-bell.py's rind.
COLOURS = {
    "cheese": "#E8B566",  # STYLE.md Window glow: a warm yellow cheese
    "cheese-top": "#F2C877",  # a touch paler on the top face, where the knife went
    "rind": "#D99238",  # cheese-bell.py cheese-rind: the waxy rind round its back
    "eyes": "#C99A54",  # STYLE.md Lamp amber: the holes' shaded insides
    "eyes-deep": "#9A6E38",  # cop-keys.py tarnished brass: the shadow under each hole's lip
}

#: The wedge: its radius from the point, its height and its angle (drawn a little large to read).
RADIUS = 0.130
HEIGHT = 0.064
SPAN = 46.0
#: The rind's thickness.
RIND = 0.007
#: Bevel on the wedge's edges.
BEVEL = 0.004
#: The wedge's point turns to the front right (as seen from the front) by this much from +Z.
POINT = 30.0


def sector(r: float, y: float, inset: float, steps: int = 6) -> list[tuple[float, float, float]]:
    """The wedge's outline at height `y` in its own frame (point at the origin, the arc behind
    it on -Z), pulled in by `inset` all round."""
    half = math.radians(SPAN / 2)
    pts = [(0.0, y, -inset * 1.8)]
    for k in range(steps + 1):
        a = -half + 2 * half * k / steps
        rr = r - inset
        pts.append((rr * math.sin(a) * (1 - inset / r), y, -rr * math.cos(a)))
    return pts


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    turn = placed(turn=(0, POINT, 0))
    # The cheese: a bevelled wedge (a hull of an inset outline at top and bottom and the full one
    # just inside them), short of the rind.
    inner = RADIUS - RIND
    points = sector(inner, 0.0, BEVEL) + sector(inner, BEVEL, 0.0) + sector(inner, HEIGHT - BEVEL, 0.0)
    body.hull([turn(p) for p in points], "cheese")
    body.hull([turn(p) for p in sector(inner, HEIGHT, BEVEL)] + [turn(p) for p in sector(inner, HEIGHT - 0.0015, BEVEL * 0.6)], "cheese-top")
    # The rind: a band round the arc, bevelled at its top and bottom.
    half = math.radians(SPAN / 2)
    steps = 6
    for k in range(steps):
        a0 = -half + 2 * half * k / steps
        a1 = -half + 2 * half * (k + 1) / steps
        seg = []
        for a in (a0, a1):
            for r, y in ((inner - 0.001, 0.0015), (RADIUS - 0.0015, 0.0), (RADIUS, 0.0025), (RADIUS, HEIGHT - 0.0025),
                         (RADIUS - 0.0015, HEIGHT), (inner - 0.001, HEIGHT - 0.0015)):
                seg.append((r * math.sin(a), y, -r * math.cos(a)))
        body.hull([turn(p) for p in seg], "rind")
    # The eyes: round holes in the two cut faces and the top, each a shallow octagonal disc in
    # the hole's shade with a darker crescent where its upper lip shadows it.
    def eye(centre, normal, size):
        n = Vector(normal).normalized()
        u = Vector((0.0, 1.0, 0.0)).cross(n) if abs(n.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        u.normalize()
        v = n.cross(u).normalized()
        c = Vector(centre)

        def frame(p):
            q = c + u * p[0] + v * p[1] + n * p[2]
            return turn((q.x, q.y, q.z))

        ring = [(size * math.cos(t), size * 0.92 * math.sin(t)) for t in (2 * math.pi * (k + 0.5) / 10 for k in range(10))]
        prism(body, ring, -0.0006, 0.0004, "eyes", place=frame, bevel=0.0002)
        shade = [(x * 0.78, y * 0.55 + size * 0.36) for x, y in ring]
        prism(body, shade, -0.0004, 0.0006, "eyes-deep", place=frame)

    for side, d_share, y_share, size in ((1, 0.30, 0.52, 0.0100), (1, 0.62, 0.28, 0.0075), (1, 0.80, 0.70, 0.0062),
                                         (-1, 0.42, 0.40, 0.0090), (-1, 0.70, 0.68, 0.0068), (-1, 0.86, 0.26, 0.0050)):
        a = side * half
        d = inner * d_share
        normal = (side * math.cos(a), 0.0, side * math.sin(a))
        eye((d * math.sin(a), HEIGHT * y_share, -d * math.cos(a)), normal, size)
    for d_share, across, size in ((0.40, 0.25, 0.0080), (0.70, -0.35, 0.0100), (0.55, 0.62, 0.0055), (0.86, 0.05, 0.0070)):
        d = inner * d_share
        eye((d * math.tan(half) * across, HEIGHT, -d), (0.0, 1.0, 0.0), size)
    return body


def main() -> None:
    args = arguments("Build the wedge of cheese (object/cheese).")
    empty_scene()
    obj = build().finish("cheese")
    rest(obj)
    # The paw holds the wedge from below the middle of its footprint.
    anchor("anchor_grip", (0.0, 0.0, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.16)


if __name__ == "__main__":
    main()
