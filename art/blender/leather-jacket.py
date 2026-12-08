"""Leather biker jacket, object/leather-jacket (#613): the black leather biker jacket with
silver zips Paws wears as `worn_leather-jacket` (art/blender/protagonist.py `leather_jacket`),
draped cleanly on a wooden coat hanger. Same shapes, materials and colours as the worn jacket.
<= 2,000 tris, origin at the middle of its resting base (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip`.

    blender -b --factory-startup --python art/blender/leather-jacket.py -- \\
        --out frontend/public/models/objects/leather-jacket.glb \\
        [--previews docs/screenshots/blender/leather-jacket]
"""

import os
import sys
from collections.abc import Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import rest
from protagonist import LEATHER_JACKET, _add_box_prism, _identity, leather_jacket

#: Extra materials for the coat hanger (STYLE.md warm wood + brushed silver wire hook).
HANGER_COLOURS = {
    **LEATHER_JACKET,
    "hanger-wood": "#8A5A34",
}


def coat_hanger(body: Body, place: Callable[[Point], Point] = _identity) -> None:
    """Classic wooden coat hanger with a curved silver hook rising cleanly from the jacket collar."""
    # Wooden shoulder arms tucked just inside the jacket shoulders (y ≈ 1.07..1.11 in protagonist space)
    apex = (0.0, 1.120, 0.018)
    for side in (-1, 1):
        sh = (side * 0.145, 1.066, 0.018)
        _add_box_prism(body, apex, sh, 0.010, 0.011, "hanger-wood", None, (0.0, 0.0, 1.0), place)
    # Curved silver wire hook above the hanger apex
    hook_pts = (
        (0.0, 1.124, 0.018),
        (0.0, 1.158, 0.018),
        (0.014, 1.182, 0.018),
        (0.002, 1.202, 0.018),
        (-0.018, 1.196, 0.018),
        (-0.022, 1.176, 0.018),
    )
    for a, b in zip(hook_pts, hook_pts[1:]):
        _add_box_prism(body, a, b, 0.0038, 0.0038, "silver", None, (0.0, 0.0, 1.0), place)


def main() -> None:
    args = arguments("Build the leather jacket bag object, object/leather-jacket.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in HANGER_COLOURS.items()})
    leather_jacket(body, skinned=False)
    coat_hanger(body)
    obj = body.finish("leather-jacket")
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
