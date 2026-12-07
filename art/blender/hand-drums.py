"""The hand drums, object/hand-drums (#486): a pair of bongos, one of Act 2's band instruments. Two
wooden shells joined by a block, the bigger one (the hembra) on the holder's right, a step-darker
band round each, cream skins under chrome rims pulled down by four tuning lugs each. Held in front
at the belly (`anchor_grip`, two-handed like the guitars); the `bongos` clip beats them.

    blender -b --factory-startup --python art/blender/hand-drums.py -- \\
        --out frontend/public/models/objects/hand-drums.glb \\
        [--previews docs/screenshots/blender/hand-drums]

Built from scratch every run, <= 2,000 tris, glTF axes, standing on the shells' feet with the
origin at the middle of what they rest on.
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
    "wood": "#C99A54",
    "wood-dark": "#8A6A3E",
    "skin": "#E8E4DC",
    "chrome": "#A4A2AE",
    "iron": "#26272E",
}

#: Each drum: (x of its middle, radius at the top); both are HEIGHT tall. +x is the holder's left.
DRUMS = ((0.105, 0.082), (-0.120, 0.102))
HEIGHT = 0.17


def drum(body: Body, x: float, radius: float) -> None:
    at = placed((0, 0, 0), (x, 0.0, 0.0))
    foot = radius * 0.72
    shell = [(0.0, 0.0), (0.0, foot), (0.04, foot * 1.03), (0.10, radius * 0.92), (HEIGHT - 0.012, radius), (HEIGHT - 0.012, 0.0)]
    lathe(body, shell, "wood", at, sides=12)
    # The darker band round the shell's middle, a touch proud of it.
    def at_height(h: float) -> float:
        return foot * 1.03 + (h - 0.04) / 0.06 * (radius * 0.92 - foot * 1.03)

    low, high = at_height(0.052) + 0.004, at_height(0.084) + 0.004
    lathe(body, [(0.052, low - 0.006), (0.052, low), (0.084, high), (0.084, high - 0.006)], "wood-dark", at, sides=12)
    # The skin, and the chrome rim over its edge.
    lathe(body, [(HEIGHT - 0.012, 0.0), (HEIGHT - 0.012, radius + 0.001), (HEIGHT - 0.004, radius + 0.001), (HEIGHT - 0.004, 0.0)], "skin", at, sides=12)
    lathe(body, [(HEIGHT - 0.018, radius + 0.010), (HEIGHT + 0.002, radius + 0.010), (HEIGHT + 0.002, radius - 0.004), (HEIGHT - 0.018, radius - 0.004), (HEIGHT - 0.018, radius + 0.010)], "chrome", at, sides=12)
    # Four tuning lugs from the rim down to a bracket on the shell.
    for k in range(4):
        a = math.radians(45 + 90 * k)
        top = (x + (radius + 0.012) * math.sin(a), HEIGHT - 0.012, (radius + 0.012) * math.cos(a))
        low = (x + (radius * 0.92 + 0.010) * math.sin(a), 0.095, (radius * 0.92 + 0.010) * math.cos(a))
        tube(body, [top, low], 0.004, "chrome", sides=4)
        box(body, (-0.008, -0.008, -0.006), (0.008, 0.008, 0.006), "iron", placed((0, 45 + 90 * k, 0), low))


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    for x, radius in DRUMS:
        drum(body, x, radius)
    # The block between them, bolted through.
    box(body, (-0.030, 0.070, -0.028), (0.034, 0.130, 0.028), "wood-dark")
    tube(body, [(-0.045, 0.10, 0.0), (0.048, 0.10, 0.0)], 0.006, "chrome", sides=6)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("hand-drums")
    # Held in front at the belly: the grip a little behind the drums and under their skins, so
    # they ride in front of the holder with the skins up by the hands.
    grip = anchor("anchor_grip", (0.0, 0.12, -0.24))
    grip.location += rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from mathutils import Vector

        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.36)
        cam = camera("above", Vector((0.0, -0.6, 0.65)), Vector((0.0, 0.0, 0.07)), ortho=0.5)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
