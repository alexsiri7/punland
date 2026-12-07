"""The trumpet, object/trumpet (#486): one of Act 2's band instruments. A brass trumpet in flat
planes: the mouthpiece and lead pipe, the long loop of tubing, three valves with pearl buttons
and the wide bell, in the palette's brass and sign gold. Held at the valves in the right hand
(`anchor_grip`), the bell forward, the mouthpiece back to the lips; the `trumpet` clip plays it.

    blender -b --factory-startup --python art/blender/trumpet.py -- \\
        --out frontend/public/models/objects/trumpet.glb \\
        [--previews docs/screenshots/blender/trumpet]

Built from scratch every run, <= 2,000 tris, glTF axes, lying on its side with the origin at the
middle of what it rests on; its length runs along z, the bell to +z.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, rest, tube

COLOURS = {"brass": "#C9A86A", "brass-bright": "#E3C58A", "bell-inside": "#C99A54", "pearl": "#E8E4DC"}

#: The height of the main tube over the valves' feet, and the valves' places along z.
Y = 0.07
VALVES = (-0.035, 0.0, 0.035)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # The bell: a flare from the valves forward to a wide rim, its inside a step darker.
    bell = [(0.0, 0.0), (0.0, 0.011), (0.12, 0.013), (0.20, 0.022), (0.24, 0.036), (0.262, 0.058), (0.27, 0.064)]
    lathe(body, bell, "brass", placed((90, 0, 0), (0.0, Y, 0.02)), sides=12)
    lathe(body, [(0.27, 0.060), (0.255, 0.048), (0.24, 0.0)], "bell-inside", placed((90, 0, 0), (0.0, Y, 0.02)), sides=12)
    # The lead pipe back to the mouthpiece, under the bell's tube.
    tube(body, [(0.0, Y - 0.035, 0.05), (0.0, Y - 0.035, -0.10), (0.0, Y - 0.030, -0.18)], 0.0075, "brass", sides=6)
    lathe(body, [(0.0, 0.0), (0.0, 0.006), (0.04, 0.007), (0.05, 0.013), (0.055, 0.0)], "brass-bright", placed((-90, 0, 0), (0.0, Y - 0.030, -0.18)), sides=8)
    # The main loop: from the valves back and round under them.
    tube(
        body,
        [(0.0, Y, 0.02), (0.0, Y, -0.09), (0.0, Y - 0.010, -0.115), (0.0, Y - 0.035, -0.12), (0.0, Y - 0.060, -0.11), (0.0, Y - 0.070, -0.085), (0.0, Y - 0.070, 0.10), (0.0, Y - 0.060, 0.125), (0.0, Y - 0.040, 0.13), (0.0, Y - 0.035, 0.11)],
        0.0075,
        "brass",
        sides=6,
    )
    # The three valves, their casings, slides under them and pearl buttons on top.
    for z in VALVES:
        lathe(body, [(0.0, 0.0), (0.0, 0.010), (0.085, 0.010), (0.085, 0.0)], "brass-bright", placed((0, 0, 0), (0.0, Y - 0.055, z)), sides=8)
        lathe(body, [(0.0, 0.0), (0.0, 0.0035), (0.03, 0.0035), (0.03, 0.0)], "brass", placed((0, 0, 0), (0.0, Y + 0.030, z)), sides=6)
        lathe(body, [(0.0, 0.0), (0.0, 0.009), (0.005, 0.009), (0.007, 0.0)], "pearl", placed((0, 0, 0), (0.0, Y + 0.058, z)), sides=8)
        tube(body, [(0.0, Y - 0.055, z), (0.025, Y - 0.07, z), (0.025, Y - 0.07, z + 0.012)], 0.005, "brass", sides=5)
    # The water key's little lever under the loop.
    tube(body, [(0.0, Y - 0.078, -0.10), (0.0, Y - 0.082, -0.07)], 0.0025, "brass-bright", sides=4)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("trumpet")
    # Held at the valves: the right hand's fingers on the buttons, the bell to the holder's front.
    grip = anchor("anchor_grip", (0.0, Y - 0.030, 0.0))
    grip.location += rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.5)


if __name__ == "__main__":
    main()
