"""The tambourine, object/tambourine (#486): one of Act 2's band instruments. A round wooden frame
in lamp amber with a cream skin over the top, five pairs of sign-gold jingles in slots round the
rim and a poster-red ribbon tied at the hand. Held up at the rim in the right hand
(`anchor_grip`), the skin to the front; the `tambourine` clip shakes it.

    blender -b --factory-startup --python art/blender/tambourine.py -- \\
        --out frontend/public/models/objects/tambourine.glb \\
        [--previews docs/screenshots/blender/tambourine]

Built from scratch every run, <= 2,000 tris, glTF axes, lying flat with the skin up and the
origin at the middle of what it rests on.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, rest, tube

COLOURS = {
    "frame": "#C99A54",
    "frame-dark": "#8A6A3E",
    "skin": "#E8E4DC",
    "jingle": "#E3C58A",
    "slot": "#26272E",
    "ribbon": "#C8483B",
}

#: The frame's outer and inner radius and its depth; the jingles' angles round the rim, leaving
#: a gap at the bottom (-z) for the hand.
OUTER, INNER, DEPTH = 0.125, 0.112, 0.055
JINGLES = (40, 104, 180, 256, 320)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # The frame: a ring, its rim a step darker top and bottom.
    lathe(body, [(0.0, INNER), (0.0, OUTER), (DEPTH, OUTER), (DEPTH, INNER), (0.0, INNER)], "frame", sides=16)
    lathe(body, [(DEPTH, OUTER + 0.002), (DEPTH + 0.004, OUTER + 0.002), (DEPTH + 0.004, INNER), (DEPTH, INNER)], "frame-dark", sides=16)
    # The skin, stretched over the top.
    lathe(body, [(DEPTH - 0.004, 0.0), (DEPTH - 0.004, INNER), (DEPTH + 0.002, INNER), (DEPTH + 0.002, 0.0)], "skin", sides=16)
    # The jingles: a dark slot through the rim and a pair of discs across it on a pin.
    for degrees in JINGLES:
        a = math.radians(degrees)
        r = OUTER + 0.002
        centre = (r * math.sin(a), DEPTH * 0.5, r * math.cos(a))
        turn = degrees + 90
        box(body, (-0.026, -0.021, -0.010), (0.026, 0.021, 0.006), "slot", placed((0, degrees, 0), centre))
        for side in (-0.0055, 0.0055):
            disc = [(-0.0025, 0.0), (-0.0025, 0.019), (0.0025, 0.015), (0.0025, 0.0)]
            lathe(body, disc, "jingle", placed((90, turn, 0), (centre[0] + side * math.cos(a), centre[1], centre[2] - side * math.sin(a))), sides=8)
    # The ribbon, tied at the bottom of the rim where the hand goes, its two ends trailing.
    low = (0.0, DEPTH * 0.5, -OUTER - 0.004)
    tube(body, [low, (0.03, 0.012, -OUTER - 0.05), (0.05, 0.004, -OUTER - 0.12)], (0.008, 0.007, 0.005), "ribbon", sides=4)
    tube(body, [low, (-0.025, 0.010, -OUTER - 0.06), (-0.02, 0.004, -OUTER - 0.10)], (0.008, 0.007, 0.005), "ribbon", sides=4)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("tambourine")
    # Held at the bottom of the rim: the grip turned so the holder's front (+z) is the skin's
    # face (+y here) and the holder's up the rest of the tambourine, over the hand.
    grip = anchor("anchor_grip", (0.0, DEPTH * 0.5, -OUTER))
    grip.rotation_euler = (-math.pi / 2, 0.0, 0.0)
    grip.location += rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from mathutils import Vector

        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.4)
        # From above and in front, as it lies: the skin and the jingles round the rim.
        cam = camera("above", Vector((0.0, -0.55, 0.75)), Vector((0.0, 0.0, 0.02)), ortho=0.42)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
