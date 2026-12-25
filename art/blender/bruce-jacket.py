"""The Boss's jacket, object/bruce-jacket: the worn brown leather jacket with singed hems that
Bruce Sproutsteen gives Paws, who wears it as `worn_bruce-jacket` (art/blender/protagonist.py
`leather_jacket` in `BRUCE_JACKET`), on the same wooden hanger as object/leather-jacket.
<= 2,000 tris, origin at the middle of its resting base (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip`.

    blender -b --factory-startup --python art/blender/bruce-jacket.py -- \\
        --out frontend/public/models/objects/bruce-jacket.glb \\
        [--previews docs/screenshots/blender/bruce-jacket]
"""

import os
import sys
from importlib import import_module

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import rest
from protagonist import BRUCE_JACKET, leather_jacket

coat_hanger = import_module("leather-jacket").coat_hanger

COLOURS = {**BRUCE_JACKET, "hanger-wood": "#8A5A34"}


def main() -> None:
    args = arguments("Build the Boss's jacket bag object, object/bruce-jacket.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in COLOURS.items()})
    leather_jacket(body, skinned=False)
    coat_hanger(body)
    obj = body.finish("bruce-jacket")
    shift = rest(obj)
    # Grip at the coat hanger hook (shift is in Blender axes: shift.z is +Y lift)
    anchor("anchor_grip", (0.0, 1.165 + shift.z, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.68)


if __name__ == "__main__":
    main()
