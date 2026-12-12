"""Woolly scarf, object/woolly-scarf: somebody's striped knitted scarf, left on a table at The
Three Crows after closing (Act 2: Paws clears the tables and finds it among the glasses, and the
bartender sends it to the lost and found). A low-detail stand-in until it is polished: the sequin
scarf's coiled resting shape (art/blender/sequin-scarf.py) in plain wool, mustard with teal
knots where the sequins sit. <= 2,000 tris, origin at the middle of its resting base (y = 0),
glTF axes (+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/woolly-scarf.py -- \\
        --out frontend/public/models/objects/woolly-scarf.glb \\
        [--previews docs/screenshots/blender/woolly-scarf]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import rest
from lib.variant import sibling

#: The sequin scarf's parts, in wool: the body mustard, its sequins knots of teal and cream.
WOOL = {
    "scarf-pink": "#C99A3E",
    "scarf-gold": "#3F7F7A",
    "scarf-sparkle": "#E6DCC6",
}


def main() -> None:
    args = arguments("Build the woolly scarf, object/woolly-scarf.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in WOOL.items()})
    sibling("sequin-scarf.py").build_folded_scarf(body)
    obj = body.finish("woolly-scarf")
    rest(obj)
    anchor("anchor_grip", (0.0, 0.045, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.34)


if __name__ == "__main__":
    main()
