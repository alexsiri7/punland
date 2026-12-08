"""Star shades, object/star-shades (#613): the big rock-star sunglasses Paws wears as
`worn_star-shades` (art/blender/protagonist.py `star_shades`), set down upright on their
bottom rims and temple tips as a bag object. Same shapes, materials and colours as the worn
pair. <= 2,000 tris, origin at the middle of its resting base (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/star-shades.py -- \\
        --out frontend/public/models/objects/star-shades.glb \\
        [--previews docs/screenshots/blender/star-shades]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import rest
from protagonist import STAR_SHADES, star_shades


def main() -> None:
    args = arguments("Build the star shades bag object, object/star-shades.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in STAR_SHADES.items()})
    star_shades(body, skinned=False)
    obj = body.finish("star-shades")
    rest(obj)
    anchor("anchor_grip", (0.0, 0.048, 0.058))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.30)


if __name__ == "__main__":
    main()
