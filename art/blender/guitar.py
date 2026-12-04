"""The guitar, object/guitar: the cat's own acoustic guitar fixed, the one he plays on stage. It is
the guitar on his back (art/blender/protagonist.py `broken_guitar`, the same parts) with its neck
whole to a straight headstock, the gaffer tape still round the old snap, and four strings, one of
them the gold string from the Mayor's mane. docs/design/STYLE.md and board 2 are the references.

    blender -b --factory-startup --python art/blender/guitar.py -- \\
        --out frontend/public/models/objects/guitar.glb \\
        [--previews docs/screenshots/blender/guitar]

Built from scratch every run. Points are in glTF axes, metres: +Y up, the soundboard facing +Z,
resting on the bottom of its body with the base centred at the origin. Its `anchor_grip` is where
the back of the body meets the cat's belly as he plays it, turned so the neck rises up to his left
(docs/ARCHITECTURE.md section 8, "Holding").
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

#: The protagonist's script, for its guitar: importing it builds nothing.
_spec = importlib.util.spec_from_file_location("protagonist", os.path.join(os.path.dirname(os.path.abspath(__file__)), "protagonist.py"))
protagonist = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(protagonist)

#: The guitar's own frame: the bottom of its body at y = -0.122, its back at z = 0, 66 mm deep.
BOTTOM, DEPTH = -0.122, 0.066
#: The protagonist's colours and the Mayor's gold mane, for the string she gave him.
COLOURS = {**protagonist.COLOURS, "mane": protagonist.MANE}
#: How far the neck leans off upright as he plays it, towards his left.
ROLL = 60.0


def standing(p: Point) -> Point:
    """A point of the guitar's own frame, the guitar standing on its base at the origin."""
    x, y, z = p
    return (x, y - BOTTOM, z - DEPTH / 2)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    body = Body(materials)
    protagonist.broken_guitar(body, place=standing, skin=None, whole=True)
    guitar = body.finish("guitar")
    # The back of the body at its waist (y = 0.098 in its own frame).
    anchor("anchor_grip", standing((0.0, 0.098, 0.0)), roll=ROLL)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(guitar, os.path.abspath(args.previews), 0.9, "holding-pen")


main()
