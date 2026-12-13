"""The fallen guitar, object/guitar-fallen: object/guitar lying on its back on the ground, where it
fell off the cat's back as he ran from the pub steps at the end of Act 2.

Built from guitar.py's parts, turned to lie flat with the soundboard up and the neck pointing back
and a little to the left, so it reads as dropped rather than stood up.

    blender -b --factory-startup --python art/blender/guitar-fallen.py -- \\
        --out frontend/public/models/objects/guitar-fallen.glb \\
        [--previews docs/screenshots/blender/guitar-fallen]

Its origin is the middle of what it lies on, at y = 0. It has no anchor_grip: nobody holds it.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix

import guitar as upright
from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

#: How far it is turned from pointing straight away from the camera, about the up axis.
YAW = math.radians(28)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in upright.COLOURS.items()}
    body = Body(materials)
    upright.add_body_shell(body)
    upright.add_strings(body, upright.add_neck(body))
    mesh = body.finish("guitar-fallen")
    # Lie it on its back: the soundboard (Blender -Y) turns to face up, the neck (+Z) to point back.
    turn = Matrix.Rotation(YAW, 4, "Z") @ Matrix.Rotation(-math.pi / 2, 4, "X")
    mesh.data.transform(turn)
    vs = mesh.data.vertices
    low = min(v.co.z for v in vs)
    cx = (min(v.co.x for v in vs) + max(v.co.x for v in vs)) / 2
    cy = (min(v.co.y for v in vs) + max(v.co.y for v in vs)) / 2
    for v in vs:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= low
    mesh.data.update()
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(mesh, os.path.abspath(args.previews), 0.9, "opening", "guitar-fallen")


if __name__ == "__main__":
    main()
