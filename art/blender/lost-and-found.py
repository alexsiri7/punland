"""Lost-and-found box, object/lost-and-found: the cardboard box at The Three Crows where the
bartender keeps what customers leave behind, LOST & FOUND written on its front in marker, its
flaps open and a jumble of odds and ends showing over the rim (a mitten, a brolly handle, a
paperback). Act 2: Paws drops the forgotten scarf in and comes out with a phone. A low-detail
stand-in until it is polished. <= 2,000 tris, origin at the middle of its base (y = 0), glTF
axes (+Y up, +Z front), with `anchor_grip_front`.

    blender -b --factory-startup --python art/blender/lost-and-found.py -- \\
        --out frontend/public/models/objects/lost-and-found.glb \\
        [--previews docs/screenshots/blender/lost-and-found]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.kit import lettering
from lib.palette import material
from lib.props import box, lathe, placed, rest

COLOURS = {
    "card": "#B98A55",
    "card-dark": "#8C643A",
    "card-edge": "#D2A874",
    "marker": "#2A2A30",
    "mitten": "#B04A4A",
    "brolly": "#2F2B38",
    "book": "#4F7FA0",
    "pages": "#E9E0CC",
}

W, D, H = 0.46, 0.34, 0.30  # the box: width, depth, height
WALL = 0.008


def build(body: Body) -> None:
    hw, hd = W / 2, D / 2
    # Bottom and four walls, a little open box.
    box(body, (-hw, 0.0, -hd), (hw, WALL, hd), "card-dark")
    box(body, (-hw, 0.0, hd - WALL), (hw, H, hd), "card")
    box(body, (-hw, 0.0, -hd), (hw, H, -hd + WALL), "card")
    box(body, (-hw, 0.0, -hd), (-hw + WALL, H, hd), "card-dark")
    box(body, (hw - WALL, 0.0, -hd), (hw, H, hd), "card-dark")
    # Open flaps: front and back fold out and down, the side ones splay out.
    front = placed(turn=(-120, 0, 0), move=(0.0, H, hd))
    box(body, (-hw, 0.0, -WALL), (hw, hd * 0.9, 0.0), "card-edge", front)
    back = placed(turn=(120, 0, 0), move=(0.0, H, -hd))
    box(body, (-hw, 0.0, 0.0), (hw, hd * 0.9, WALL), "card-edge", back)
    left = placed(turn=(0, 0, 35), move=(-hw, H, 0.0))
    box(body, (-WALL, 0.0, -hd), (0.0, hw * 0.7, hd), "card-edge", left)
    right = placed(turn=(0, 0, -35), move=(hw, H, 0.0))
    box(body, (0.0, 0.0, -hd), (WALL, hw * 0.7, hd), "card-edge", right)
    # Odds and ends over the rim.
    mitten = placed(turn=(0, 20, 15), move=(-0.11, H - 0.04, 0.02))
    box(body, (-0.05, 0.0, -0.03), (0.05, 0.13, 0.03), "mitten", mitten)
    box(body, (0.04, 0.03, -0.025), (0.075, 0.09, 0.025), "mitten", mitten)
    book = placed(turn=(0, -15, -20), move=(0.1, H - 0.08, -0.04))
    box(body, (-0.06, 0.0, -0.09), (0.06, 0.13, 0.09), "book", book)
    box(body, (-0.055, 0.003, -0.085), (0.055, 0.127, 0.091), "pages", book)
    brolly = placed(turn=(0, 0, 18), move=(0.02, H - 0.12, -0.08))
    lathe(body, [(0.0, 0.012), (0.26, 0.012)], "brolly", brolly, sides=8)
    hook = placed(turn=(0, 0, 18), move=(0.02 - 0.26 * 0.31, H - 0.12 + 0.26 * 0.95, -0.08))
    box(body, (-0.05, -0.012, -0.012), (0.0, 0.012, 0.012), "brolly", hook)
    # LOST & FOUND in marker on the front.
    lettering(body, "LOST & FOUND", "marker", 0.05, place=placed(move=(0.0, H * 0.55, hd + 0.001)), spacing=1.05)


def main() -> None:
    args = arguments("Build the lost-and-found box, object/lost-and-found.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in COLOURS.items()})
    build(body)
    obj = body.finish("lost-and-found")
    rest(obj)
    anchor("anchor_grip_front", (0.0, H * 0.5, D / 2))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.6)


if __name__ == "__main__":
    main()
