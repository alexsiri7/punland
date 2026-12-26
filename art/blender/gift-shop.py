"""The gift shop in Lionel Rent-chie's lobby museum, object/gift-shop: a wooden shelf unit with a GIFT
SHOP board on top, two rows of mugs with a black cat's face on, and a row of folded tea towels.
Act 3 only (Annie room `gutter-lobby`).

Built from scratch every run, <= 2,000 tris, origin at the middle of its base on the floor, glTF axes
(+Y up, the shelves facing +Z).

    blender -b --factory-startup --python art/blender/gift-shop.py -- \\
        --out frontend/public/models/objects/gift-shop.glb \\
        [--previews docs/screenshots/blender/gift-shop]

Needs `npm ci` in frontend/ first, for the font.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, lettering, pipe
from lib.palette import material
from lib.props import box, lathe, placed

COLOURS = {
    "wood": "#8A5A34",
    "wood-dark": "#5B3A24",
    "back": "#3A2620",
    "board": "#8E2F3C",
    "cream": "#EAE4D8",
    "mug-teal": "#5FA39A",
    "mug-amber": "#E8B566",
    "ink": "#1C1A20",
    "poster-red": "#C8483B",
}

HALF, DEEP = 0.40, 0.17
#: The tops of the three shelves.
SHELVES = (0.34, 0.76, 1.18)


def mug(body: Body, x: float, y: float, part: str) -> None:
    """A mug with the cat's face on its front and the handle to the right."""
    z = 0.045
    lathe(body, [(0.0, 0.0), (0.0, 0.066), (0.006, 0.072), (0.165, 0.074), (0.170, 0.070), (0.150, 0.062), (0.150, 0.0)], part, centre=(x, y, z), sides=12)
    pipe(body, [(x + 0.066, y + 0.130, z), (x + 0.108, y + 0.120, z), (x + 0.112, y + 0.062, z), (x + 0.066, y + 0.040, z)], 0.011, part, sides=5)
    face = [(-0.040, 0.010), (-0.043, 0.062), (-0.017, 0.036), (0.017, 0.036), (0.043, 0.062), (0.040, 0.010), (0.022, -0.034), (-0.022, -0.034)]
    flat(body, [(x + px, y + 0.080 + py) for px, py in face], z + 0.060, z + 0.080, "ink")
    for side in (-1, 1):
        eye = [(0.007, 0.002), (0.029, 0.015), (0.024, -0.004)]
        flat(body, [(x + side * px, y + 0.080 + py) for px, py in eye], z + 0.079, z + 0.083, "cream")


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    box(body, (-HALF + 0.02, 0.06, -DEEP), (HALF - 0.02, 1.50, -DEEP + 0.02), "back")
    for x in (-HALF, HALF - 0.045):
        block(body, (x, 0.0, -DEEP), (x + 0.045, 1.53, DEEP), "wood-dark", chamfer=0.008)
    for y in SHELVES:
        block(body, (-HALF + 0.03, y - 0.035, -DEEP), (HALF - 0.03, y, DEEP + 0.008), "wood", chamfer=0.006)
    block(body, (-HALF + 0.03, 0.03, -DEEP), (HALF - 0.03, 0.09, DEEP - 0.02), "wood-dark", chamfer=0.006)
    # The board on top.
    block(body, (-HALF - 0.05, 1.51, -0.03), (HALF + 0.05, 1.76, 0.03), "board", chamfer=0.012)
    lettering(body, "GIFT SHOP", "cream", 0.150, place=placed(move=(0.0, 1.635, 0.033)), spacing=1.08)
    for y, parts in ((SHELVES[2], ("mug-teal", "cream", "mug-amber")), (SHELVES[1], ("cream", "mug-amber", "mug-teal"))):
        for x, part in zip((-0.235, -0.010, 0.215), parts, strict=True):
            mug(body, x, y, part)
    # Folded tea towels on the bottom shelf, two piles, each a little out of true.
    for x, parts in ((-0.18, ("cream", "poster-red", "cream")), (0.18, ("mug-teal", "cream", "mug-amber", "poster-red"))):
        for k, part in enumerate(parts):
            at = placed((0, 3 * (-1) ** k, 0), (x, SHELVES[0] + 0.048 * k, 0.0))
            block(body, (-0.135, 0.001, -0.11), (0.135, 0.046, 0.13), part, chamfer=0.016, place=at)
    return body


def main() -> None:
    args = arguments("Build the museum's gift shop (object/gift-shop).")
    empty_scene()
    obj = build().finish("gift-shop")
    print(f"gift-shop: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.85)
        floor.hide_render = True
        in_room([(obj, (4.35, -3.2), 0.0)], os.path.join(folder, "scene-gutter-lobby.png"), "gutter-lobby")


if __name__ == "__main__":
    main()
