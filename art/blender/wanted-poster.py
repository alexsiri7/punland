"""The Act 3 wanted poster made from Baa-nksy's portrait, object/wanted-poster: Paws throwing his ball
of yarn, exactly as on the alley's wall (art/blender/alley.py `stencil_paws`), with the word WANTED
added over it, pasted to a wooden street board on a post, plus `anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/wanted-poster.py -- \\
        --out frontend/public/models/objects/wanted-poster.glb \\
        [--previews docs/screenshots/blender/wanted-poster]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from alley import Stencil, stencil_lunge, stencil_paws
from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, lettering
from lib.palette import material
from lib.props import placed

COLOURS = {
    "post": "#5B3A24",
    "board": "#8A5A34",
    "iron": "#26232B",
    "chalk": "#EAE6DE",
    "ink": "#1C1A20",
    "paper": "#D9CDB4",
    "poster-red": "#C8483B",
    "pin-metal": "#CFC9BE",
}

#: The paper's lower edge and size on the board, in metres.
BASE, WIDTH, HEIGHT = 0.62, 0.74, 0.92
#: The mural is 1.7 m wide on its wall: on the paper it is this much smaller.
SCALE = 0.445


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    hw = WIDTH / 2
    block(body, (-0.045, 0.0, -0.075), (0.045, BASE + HEIGHT + 0.10, -0.012), "post", chamfer=0.010)
    block(body, (-0.17, 0.0, -0.13), (0.17, 0.05, 0.05), "post", chamfer=0.012)
    block(body, (-hw - 0.05, BASE - 0.05, -0.016), (hw + 0.05, BASE + HEIGHT + 0.05, 0.010), "board", chamfer=0.008)
    block(body, (-hw, BASE, 0.008), (hw, BASE + HEIGHT, 0.014), "paper", chamfer=0.0015)

    # The mural's middle is about (1.62, 1.64) on its wall.
    paint = Stencil(body, 0.010, lambda x, y: ((x - 1.63) * SCALE, BASE + 0.040 + (y - 0.88) * SCALE))
    stencil_lunge(paint)
    stencil_paws(paint)

    # Added on top, in another hand and another ink.
    lettering(body, "WANTED", "poster-red", 0.150, place=placed(move=(0.0, BASE + HEIGHT - 0.105, 0.017)), spacing=1.10)
    for px in (-hw + 0.03, hw - 0.03):
        for py in (BASE + 0.03, BASE + HEIGHT - 0.03):
            ellipsoid(body, (px, py, 0.016), (0.013, 0.013, 0.006), "pin-metal", segs=8, rings=3)
    return body


def main() -> None:
    args = arguments("Build the wanted poster of Baa-nksy's portrait (object/wanted-poster).")
    empty_scene()
    obj = build().finish("wanted-poster")
    anchor("anchor_grip", (0.0, BASE * 0.6, 0.0))
    print(f"wanted-poster: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, BASE + HEIGHT + 0.10)


if __name__ == "__main__":
    main()
