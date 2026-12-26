"""The banner over the stairs in Lionel Rent-chie's lobby, object/museum-banner: a home-made canvas
reading THE KILLER CAT'S LAIR between two cat silhouettes, strung over the FLATS 1-6 plate in Act 3
(Annie room `gutter-lobby`).

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, the banner facing +Z). It hangs on a
wall: the cloth is modelled at its height, about 3 m up, with the origin on the floor beneath the
middle of its back.

    blender -b --factory-startup --python art/blender/museum-banner.py -- \\
        --out frontend/public/models/objects/museum-banner.glb \\
        [--previews docs/screenshots/blender/museum-banner]

Needs `npm ci` in frontend/ first, for the font.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import ellipsoid, flat, lettering, pipe
from lib.palette import material
from lib.props import placed

COLOURS = {
    "canvas": "#D9CDB4",
    "hem": "#8E2F3C",
    "ink": "#1C1A20",
    "poster-red": "#C8483B",
    "brass": "#C9A86A",
    "cord": "#8C6D4E",
    "eyes": "#E8B566",
}

#: The cloth: half its width, its middle and half its height, and where its front is off the wall.
HALF, MID, TALL, FRONT = 0.92, 3.05, 0.27, 0.075


def sag(x: float) -> float:
    """How far the cloth drops at `x`: it hangs from its two top corners."""
    return -0.045 * (1 - (x / HALF) ** 2)


def cloth(body: Body, half: float, tall: float, z0: float, z1: float, part: str) -> None:
    n = 14
    xs = [-half + 2 * half * i / n for i in range(n + 1)]
    outline = [(x, MID - tall + sag(x) + 0.012 * math.sin(7 * x)) for x in xs]
    outline += [(x, MID + tall + sag(x)) for x in reversed(xs)]
    flat(body, outline, z0, z1, part)


def cat(body: Body, x: float, mirror: int) -> None:
    """A black cat's head with narrowed amber eyes."""
    y = MID + sag(x) - 0.01
    head = [(-0.105, 0.035), (-0.112, 0.165), (-0.045, 0.100), (0.045, 0.100), (0.112, 0.165), (0.105, 0.035), (0.090, -0.050), (0.040, -0.105), (-0.040, -0.105), (-0.090, -0.050)]
    flat(body, [(x + px, y + py) for px, py in head], FRONT, FRONT + 0.004, "ink")
    for side in (-1, 1):
        eye = [(0.018, 0.000), (0.074, 0.034), (0.066, -0.006), (0.036, -0.018)]
        flat(body, [(x + side * px, y + py) for px, py in eye], FRONT + 0.004, FRONT + 0.007, "eyes")


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    cloth(body, HALF, TALL, FRONT - 0.018, FRONT - 0.004, "hem")
    cloth(body, HALF - 0.035, TALL - 0.035, FRONT - 0.006, FRONT, "canvas")
    lettering(body, "THE KILLER", "ink", 0.120, place=placed(move=(0.0, MID + 0.092 + sag(0), FRONT + 0.003)), spacing=1.10)
    lettering(body, "CAT'S LAIR", "poster-red", 0.185, place=placed(move=(0.0, MID - 0.092 + sag(0), FRONT + 0.003)), spacing=1.06)
    for side in (-1, 1):
        cat(body, side * 0.685, side)
        # A brass eyelet in each top corner, corded up to a nail in the wall.
        x = side * (HALF - 0.045)
        ellipsoid(body, (x, MID + TALL - 0.040, FRONT), (0.020, 0.020, 0.008), "brass", segs=10, rings=3)
        nail = (side * (HALF + 0.055), MID + TALL + 0.085, 0.030)
        pipe(body, [(x, MID + TALL - 0.040, FRONT + 0.006), (x + side * 0.03, MID + TALL + 0.020, FRONT), nail], 0.008, "cord", sides=6)
        pipe(body, [(nail[0], nail[1], 0.0), (nail[0], nail[1], 0.060)], 0.011, "brass", sides=6)
    return body


def main() -> None:
    args = arguments("Build the museum's banner (object/museum-banner).")
    empty_scene()
    obj = build().finish("museum-banner")
    print(f"museum-banner: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 3.5)
        centre = blender((0.0, MID, 0.0))
        render(os.path.join(folder, "front-close.png"), camera("close", centre + blender((0.0, 0.0, 4.0)), centre, ortho=2.2))
        floor.hide_render = True
        in_room([(obj, (-3.1, -3.48), 0.0)], os.path.join(folder, "scene-gutter-lobby.png"), "gutter-lobby")


if __name__ == "__main__":
    main()
