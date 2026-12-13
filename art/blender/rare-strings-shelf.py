"""The music shop's top shelf of rare strings, object/rare-strings-shelf: a dusty wooden shelf on iron
brackets above the string rack behind the counter, crowded with little paper packets of strings
nobody asks for (harp, lute, banjolele, and somewhere a sub-contra for a double bass), their labels
handwritten, a coil of thick gut string hanging over the edge, and a brass plate: RARE (Act 3).

Modelled in the music shop's own metres, as object/strings-rack-full is: its origin on the floor
straight below the rack's centre at (1.58, -3.48), the shelf against the back wall at about 2.56 m, on top of the rack's board,
reaching right to over Mr P. Ano's stepladder.

    blender -b --factory-startup --python art/blender/rare-strings-shelf.py -- \\
        --out frontend/public/models/objects/rare-strings-shelf.glb \\
        [--previews docs/screenshots/blender/rare-strings-shelf]

Built from scratch every run, <= 2,000 tris, glTF axes.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed, tube

COLOURS = {
    "wood": "#8A5A34",  # the counter's mahogany
    "wood-dark": "#5A3A22",  # its recess: the shelf's underside and edge
    "iron": "#454856",  # brackets
    "paper": "#E8DCC0",  # packets
    "paper-old": "#C9B58A",  # yellowed packets
    "paper-blue": "#8FA3B8",  # a faded blue packet
    "dust": "#B8B2A6",  # dust on the tops
    "ink": "#3A3530",  # handwritten labels
    "gut": "#D8B36C",  # a coil of gut string
    "brass": "#D8B36C",  # the RARE plate
    "brass-dark": "#98733B",
}

#: Where content places it: the floor below the string rack's centre (strings-rack-full.py).
FLOOR_X, FLOOR_Z = 1.58, -3.48
#: The back wall's depth there (music-shop's lens at the art's row 480), and the shelf's top.
WALL_Z = -3.537
SHELF_Y = 2.56
#: The shelf's ends in the shop's x, and how deep it is.
LEFT, RIGHT, DEPTH = 0.98, 2.28, 0.2

AT, TURN = (FLOOR_X, FLOOR_Z), 0.0


def local(x: float, z: float) -> tuple[float, float]:
    return x - FLOOR_X, z - FLOOR_Z


def shelf(body: Body) -> None:
    x0, back = local(LEFT, WALL_Z)
    x1, _ = local(RIGHT, WALL_Z)
    front = back + DEPTH
    box(body, (x0, SHELF_Y - 0.035, back), (x1, SHELF_Y, front), "wood")
    box(body, (x0, SHELF_Y - 0.045, front - 0.012), (x1, SHELF_Y - 0.005, front + 0.004), "wood-dark")
    # Dust along the bare front of the board.
    box(body, (x0 + 0.02, SHELF_Y, front - 0.03), (x1 - 0.02, SHELF_Y + 0.002, front - 0.01), "dust")
    # Two iron brackets: a plate on the wall and a diagonal strut.
    for bx in (x0 + 0.14, x1 - 0.14):
        box(body, (bx - 0.012, SHELF_Y - 0.2, back), (bx + 0.012, SHELF_Y - 0.035, back + 0.012), "iron")
        box(body, (bx - 0.01, SHELF_Y - 0.05, back), (bx + 0.01, SHELF_Y - 0.035, front - 0.03), "iron")
        tube(body, [(bx, SHELF_Y - 0.18, back + 0.01), (bx, SHELF_Y - 0.045, front - 0.05)], 0.008, "iron", sides=4)
    # The brass plate on the front edge, off centre: RARE (its letters as dark bars).
    px = x0 + 0.28
    box(body, (px - 0.07, SHELF_Y - 0.04, front + 0.004), (px + 0.07, SHELF_Y - 0.008, front + 0.01), "brass")
    for k in range(4):
        lx = px - 0.05 + k * 0.033
        box(body, (lx, SHELF_Y - 0.032, front + 0.01), (lx + 0.018, SHELF_Y - 0.016, front + 0.012), "brass-dark")


def packet(body: Body, x: float, z: float, w: float, h: float, lean: float, part: str, rng: random.Random) -> None:
    """A little paper packet standing on the shelf, leaning `lean` degrees, label and dust on it."""
    place = placed((0, rng.uniform(-8, 8), lean), (x, SHELF_Y, z))
    d = 0.012
    box(body, (-w / 2, 0.0, -d), (w / 2, h, d), part, place)
    # A handwritten label: two ink scrawls on the front.
    box(body, (-w * 0.34, h * 0.55, d), (w * 0.3, h * 0.62, d + 0.002), "ink", place)
    box(body, (-w * 0.34, h * 0.38, d), (w * 0.12, h * 0.44, d + 0.002), "ink", place)
    # Dust on its top edge.
    box(body, (-w / 2, h, -d), (w / 2, h + 0.003, d), "dust", place)


def packets(body: Body) -> None:
    rng = random.Random(40)
    x0, back = local(LEFT, WALL_Z)
    x1, _ = local(RIGHT, WALL_Z)
    x = x0 + 0.42
    parts = ("paper", "paper-old", "paper", "paper-blue", "paper-old")
    k = 0
    while x < x1 - 0.06:
        w = rng.uniform(0.06, 0.09)
        h = rng.uniform(0.09, 0.14)
        lean = rng.uniform(-14, 14) if k % 4 != 3 else rng.choice((-32, 30))
        packet(body, x, back + rng.uniform(0.06, 0.12), w, h, lean, parts[k % len(parts)], rng)
        x += w * rng.uniform(0.85, 1.25)
        k += 1
    # A stack of packets lying flat at the left end, by the plate.
    for j in range(3):
        sx = x0 + 0.1 + rng.uniform(-0.01, 0.01)
        box(body, (sx - 0.05, SHELF_Y + j * 0.016, back + 0.05), (sx + 0.05, SHELF_Y + (j + 1) * 0.016, back + 0.15), parts[j + 1])
    box(body, (x0 + 0.05, SHELF_Y + 0.048, back + 0.05), (x0 + 0.15, SHELF_Y + 0.051, back + 0.15), "dust")
    # A coil of thick gut string over the front edge, its tail hanging down.
    cx, cz = x0 + 0.22, back + DEPTH - 0.03
    ring = [
        (cx + 0.045 * math.cos(t * math.tau / 7), SHELF_Y + 0.01, cz - 0.04 + 0.035 * math.sin(t * math.tau / 7))
        for t in range(8)
    ]
    tube(body, ring, 0.006, "gut", sides=4)
    tube(body, [ring[2], (cx + 0.01, SHELF_Y - 0.01, cz + 0.02), (cx + 0.02, SHELF_Y - 0.16, cz + 0.03)], 0.005, "gut", sides=4)


def build() -> bpy.types.Object:
    mats = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(mats)
    shelf(body)
    packets(body)
    return body.finish("rare-strings-shelf")


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build()
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"rare-strings-shelf: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import REPO, SIZE, camera, in_room, render, stage

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        centre = blender(((LEFT + RIGHT) / 2 - FLOOR_X, SHELF_Y + 0.06, WALL_Z - FLOOR_Z + 0.1))
        for view, off in (("front", (0.0, 0.1, 2.5)), ("three-quarter", (-1.2, 0.5, 2.0))):
            cam = camera(f"shelf-{view}", centre + blender(off), centre, ortho=1.45)
            render(os.path.join(folder, f"closeup-{view}.png"), cam, 2 * SIZE, SIZE)
        # The stepladder under it, as the shop has them.
        ladder = None
        path = os.path.join(REPO, "frontend/public/models/objects/stepladder.glb")
        if os.path.exists(path):
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=path)
            ladder = next(o for o in set(bpy.data.objects) - before if o.name == "stepladder")
        targets = [(obj, AT, TURN)] + ([(ladder, (2.2, -3.2), 0.0)] if ladder else [])
        in_room(targets, os.path.join(folder, "scene-music-shop.png"), "music-shop")


if __name__ == "__main__":
    main()
