"""The glass case in Lionel Rent-chie's lobby museum, object/museum-case: a dark wooden plinth, a brass
plaque reading THE CLAW, and under the glass, on a plum cushion, one orange guitar pick stood on its
point. Act 3 only (Annie room `gutter-lobby`).

Built from scratch every run, <= 2,000 tris, origin at the middle of its base on the floor, glTF axes
(+Y up, the plaque facing +Z).

    blender -b --factory-startup --python art/blender/museum-case.py -- \\
        --out frontend/public/models/objects/museum-case.glb \\
        [--previews docs/screenshots/blender/museum-case]

Needs `npm ci` in frontend/ first, for the font.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, flat, lettering, pipe
from lib.palette import material
from lib.props import box, placed

COLOURS = {
    "wood": "#5B3A24",
    "wood-dark": "#3A2620",
    "wood-light": "#8A5A34",
    "brass": "#C9A86A",
    "brass-dark": "#8C6D4E",
    "velvet": "#8E2F3C",
    "ink": "#1C1A20",
    "pick": "#E07B39",
    "pick-edge": "#B85A2A",
}
GLASS = ("case-glass", "#BFE0E4", 0.20)

#: The plinth's half width and top, and the glass's half width and top.
HALF, TOP = 0.23, 0.92
PANE, LID = 0.195, 1.36


def pick(body: Body, y: float) -> None:
    """The guitar pick, point up like a claw."""
    outline = []
    for i in range(18):
        a = 2 * math.pi * i / 18
        r = 0.082 + 0.030 * max(0.0, math.sin(a)) ** 6 - 0.008 * max(0.0, -math.sin(a))
        outline.append((r * math.cos(a) * (0.92 - 0.30 * max(0.0, math.sin(a))), r * math.sin(a) * 1.10))
    at = placed((-10, 0, 8), (0.0, y, 0.0))
    flat(body, [(x * 1.07, yy * 1.07) for x, yy in outline], -0.007, 0.004, "pick-edge", at)
    flat(body, outline, 0.003, 0.009, "pick", at)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    block(body, (-HALF - 0.035, 0.0, -HALF - 0.035), (HALF + 0.035, 0.09, HALF + 0.035), "wood-dark", chamfer=0.014)
    block(body, (-HALF, 0.08, -HALF), (HALF, TOP - 0.05, HALF), "wood", chamfer=0.010)
    block(body, (-HALF + 0.055, 0.15, HALF - 0.004), (HALF - 0.055, 0.60, HALF + 0.012), "wood-light", chamfer=0.008)
    block(body, (-HALF - 0.03, TOP - 0.055, -HALF - 0.03), (HALF + 0.03, TOP, HALF + 0.03), "wood-dark", chamfer=0.012)
    # The plaque, screwed to the front.
    block(body, (-0.185, 0.655, HALF - 0.002), (0.185, 0.825, HALF + 0.012), "brass", chamfer=0.005)
    lettering(body, "THE CLAW", "ink", 0.074, place=placed(move=(0.0, 0.740, HALF + 0.0145)), spacing=1.06)
    # The cushion and what's on it.
    ellipsoid(body, (0.0, TOP + 0.022, 0.0), (0.150, 0.046, 0.125), "velvet", segs=12, rings=6)
    pipe(body, [(0.0, TOP + 0.05, -0.02), (0.0, TOP + 0.125, -0.022)], 0.007, "brass-dark", sides=6)
    pick(body, TOP + 0.195)
    # The brass frame that holds the panes.
    for x in (-PANE, PANE):
        for z in (-PANE, PANE):
            box(body, (x - 0.008, TOP, z - 0.008), (x + 0.008, LID, z + 0.008), "brass")
    for y in (TOP + 0.004, LID):
        for s in (-PANE, PANE):
            box(body, (-PANE - 0.010, y - 0.010, s - 0.010), (PANE + 0.010, y + 0.010, s + 0.010), "brass")
            box(body, (s - 0.010, y - 0.010, -PANE - 0.010), (s + 0.010, y + 0.010, PANE + 0.010), "brass")
    return body


def panes():
    name, colour, alpha = GLASS
    body = Body({name: material(name, colour, alpha=alpha)})
    lo, hi, r = TOP + 0.01, LID, PANE
    body.plate([(-r, lo, r), (r, lo, r), (r, hi, r), (-r, hi, r)], name, (0, 0, 1))
    body.plate([(r, lo, r), (r, lo, -r), (r, hi, -r), (r, hi, r)], name, (1, 0, 0))
    body.plate([(-r, lo, r), (-r, lo, -r), (-r, hi, -r), (-r, hi, r)], name, (-1, 0, 0))
    body.plate([(-r, hi, r), (r, hi, r), (r, hi, -r), (-r, hi, -r)], name, (0, 1, 0))
    return body.finish("case-panes")


def main() -> None:
    args = arguments("Build the museum's glass case (object/museum-case).")
    empty_scene()
    obj = build().finish("museum-case")
    glass = panes()
    glass.parent = obj
    print(f"museum-case: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.45)
        centre = blender((0.0, 1.05, 0.0))
        render(os.path.join(folder, "front-close.png"), camera("close", centre + blender((0.5, 0.35, 3.0)), centre, ortho=0.85))
        floor.hide_render = True
        in_room([(obj, (1.62, -2.75), 0.0)], os.path.join(folder, "scene-gutter-lobby.png"), "gutter-lobby")


if __name__ == "__main__":
    main()
