"""The pawn ticket, object/pawn-ticket (#487): the stub that gets Jimi's guitar out of pawn. A small
card tag in poster violet, its corners clipped, a reinforced hole with a loop of string through it
and its ends hanging, the pawnbroker's three gold balls, "PAWN" and a big stamped number in Bebas
Neue on flyer paper. It reads as a different thing from the music shop's repair ticket
(art/blender/repair-ticket.py), a cream tag with a red banner.

    blender -b --factory-startup --python art/blender/pawn-ticket.py -- \\
        --out frontend/public/models/objects/pawn-ticket.glb \\
        [--previews docs/screenshots/blender/pawn-ticket]

Built from scratch every run, <= 2,000 tris, glTF axes. It stands on its bottom edge, its face
to +Z, the origin at the middle of that edge; `anchor_grip` at the middle of the card. The
lettering needs `npm ci` in frontend/ first (the sign face comes from @fontsource/bebas-neue).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIGN_FONT = "frontend/node_modules/@fontsource/bebas-neue/files/bebas-neue-latin-400-normal.woff2"

# STYLE.md palette.
COLOURS = {
    "card": "#8A7FA8",  # Poster violet
    "label": "#D9CDB4",  # Flyer paper: the printed panel
    "ink": "#2A1C1A",  # Architecture ink: the number and the lettering
    "gold": "#E3C58A",  # Sign gold: the three balls and the eyelet
    "string": "#C99A54",  # Lamp amber: the twine
}

#: The card: half its width, its height, half its thickness, and the clipped corners.
W, H, T, CLIP = 0.045, 0.110, 0.0015, 0.018
#: The hole's middle, near the top.
HOLE = (0.0, H - 0.016)


def slab(body: Body, outline: list[tuple[float, float]], z0: float, z1: float, part: str) -> None:
    """A flat prism through the convex (x, y) `outline` from depth `z0` to `z1`."""
    points = [(x, y, z) for x, y in outline for z in (z0, z1)]
    body.hull(points, part)


def tube(body: Body, points: list[tuple[float, float, float]], r: float, part: str, sides: int = 5) -> None:
    for a, b in zip(points, points[1:]):
        ring = []
        axis = (Vector(b) - Vector(a)).normalized()
        side = axis.cross(Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))).normalized()
        up = axis.cross(side)
        for p in (a, b):
            for k in range(sides):
                t = 2 * math.pi * k / sides
                ring.append(tuple(Vector(p) + r * (math.cos(t) * side + math.sin(t) * up)))
        body.hull(ring, part)


def card(body: Body) -> None:
    outline = [(-W, 0.0), (W, 0.0), (W, H - CLIP), (W - CLIP, H), (-W + CLIP, H), (-W, H - CLIP)]
    slab(body, outline, -T, T, "card")
    # The printed panel on both faces, under the hole.
    for z0, z1 in ((T, T + 0.0006), (-T - 0.0006, -T)):
        slab(body, [(-W + 0.007, 0.008), (W - 0.007, 0.008), (W - 0.007, 0.074), (-W + 0.007, 0.074)], z0, z1, "label")
    # The eyelet round the hole, both sides.
    for z0, z1 in ((T, T + 0.0012), (-T - 0.0012, -T)):
        ring = [(HOLE[0] + 0.007 * math.cos(t), HOLE[1] + 0.007 * math.sin(t)) for t in (2 * math.pi * k / 10 for k in range(10))]
        slab(body, ring, z0, z1, "gold")
        hole = [(HOLE[0] + 0.0035 * math.cos(t), HOLE[1] + 0.0035 * math.sin(t)) for t in (2 * math.pi * k / 8 for k in range(8))]
        slab(body, hole, z0 + (0.0006 if z0 > 0 else -0.0006), z1 + (0.0006 if z0 > 0 else -0.0006), "ink")
    # The pawnbroker's sign: three gold balls hanging from a bar, top left of the hole.
    face = T + 0.0006
    bar_y = 0.088
    slab(body, [(-0.036, bar_y), (-0.012, bar_y), (-0.012, bar_y + 0.0025), (-0.036, bar_y + 0.0025)], T, face + 0.0008, "gold")
    for cx, cy in ((-0.031, bar_y - 0.006), (-0.017, bar_y - 0.006), (-0.024, bar_y - 0.016)):
        ball = [(cx + 0.0048 * math.cos(t), cy + 0.0048 * math.sin(t)) for t in (2 * math.pi * k / 8 for k in range(8))]
        slab(body, ball, T, face + 0.0012, "gold")


def lettering(text: str, height: float, at: tuple[float, float, float], name: str) -> bpy.types.Object:
    """`text` in the sign face, `height` tall, centred on `at`, facing +Z, as a mesh in ink."""
    path = os.path.join(REPO, SIGN_FONT)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{SIGN_FONT} is missing: run `npm ci` in frontend/ first")
    curve = bpy.data.curves.new(name, "FONT")
    curve.font = bpy.data.fonts.load(path, check_existing=True)
    curve.body = text
    curve.size = height / 0.7
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 2
    curve.extrude = 0.0003
    letters = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(letters)
    mesh = bpy.data.meshes.new_from_object(letters.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(letters)
    bpy.data.curves.remove(curve)
    mesh.materials.append(bpy.data.materials["ink"])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    # The lettering's own axes are Blender's XY plane facing +Z; glTF's front is Blender's -Y.
    obj.matrix_world = Matrix.Translation(blender(at)) @ Matrix.Rotation(math.radians(90), 4, "X")
    return obj


def build() -> bpy.types.Object:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    card(body)
    # A loop of string through the hole, its two ends hanging down behind the card.
    hx, hy = HOLE
    loop = [
        (hx, hy, 0.004),
        (hx + 0.006, hy + 0.012, 0.006),
        (hx + 0.002, hy + 0.026, 0.002),
        (hx - 0.008, hy + 0.030, -0.002),
        (hx - 0.014, hy + 0.020, -0.006),
        (hx - 0.004, hy + 0.004, -0.004),
        (hx, hy, -0.003),
    ]
    tube(body, loop, 0.0012, "string")
    tail = [(hx - 0.004, hy + 0.004, -0.004), (hx - 0.020, hy - 0.010, -0.006), (hx - 0.030, hy - 0.030, -0.006), (hx - 0.034, hy - 0.052, -0.005)]
    tube(body, tail, 0.0012, "string")
    obj = body.finish("pawn-ticket")
    face = T + 0.0006
    parts = [
        lettering("PAWN", 0.011, (0.018, 0.088, T), "pawn"),
        lettering("No 47", 0.026, (0.0, 0.046, face), "number"),
        lettering("REDEEM BY FRI", 0.0055, (0.0, 0.018, face), "terms"),
    ]
    # One mesh: join the lettering into the card.
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    return obj


def main() -> None:
    args = arguments("Build the pawn ticket (object/pawn-ticket).")
    empty_scene()
    obj = build()
    anchor("anchor_grip", (0.0, H / 2, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, os.path.abspath(args.previews), 0.17)


if __name__ == "__main__":
    main()
