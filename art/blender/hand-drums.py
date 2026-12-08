"""The hand drums, object/hand-drums (#486, #631): a pair of bongos, one of Act 2's band
instruments. Two curved-stave wooden shells joined by a chamfered centre block with chrome bolt
caps, the bigger one (the hembra) on the holder's right, a flush darker wood inlay band and dark
rubber foot rim round each shell, cream rawhide skins tucked under bevelled chrome counterhoops
pulled down by four sculpted tuning hooks, threaded rods, and bevelled cast side-plates each.
Held in front at the belly (`anchor_grip`, two-handed like the guitars); the `bongos` clip beats
them.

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
from lib.props import lathe, placed, plate, rest, tube

COLOURS = {
    "wood": "#C99A54",       # STYLE.md Lamp amber: curved wooden bongo staves
    "wood-dark": "#8A6A3E",  # darker inlaid centre stripe & bevelled centre block
    "skin": "#E8E4DC",       # STYLE.md UI text cream: rawhide drumheads
    "chrome": "#CFC9BE",     # STYLE.md icon stroke: bevelled counterhoops, tension hooks & bolts
    "iron": "#26272E",       # STYLE.md Slot ink: cast side-plates & rubber foot rings
}

#: Each drum: (x of its middle, radius at the top); both are HEIGHT tall. +x is the holder's left.
DRUMS = ((0.105, 0.082), (-0.120, 0.102))
HEIGHT = 0.17


def drum(body: Body, x: float, radius: float) -> None:
    at = placed((0, 0, 0), (x, 0.0, 0.0))
    foot = radius * 0.72

    # 1. Protective dark rubber foot rim resting cleanly on y = 0
    foot_ring = [
        (0.000, foot - 0.006),
        (0.000, foot + 0.002),
        (0.012, foot + 0.003),
        (0.014, foot - 0.006),
    ]
    lathe(body, foot_ring, "iron", at, sides=14)

    # 2. Smooth 14-sided barrel-stave wooden shell with gentle taper & curved waist
    shell = [
        (0.012, 0.0),
        (0.012, foot + 0.002),
        (0.048, foot * 1.06),
        (0.095, radius * 0.90),
        (0.135, radius * 0.985),
        (HEIGHT - 0.010, radius),
        (HEIGHT - 0.010, 0.0),
    ]
    lathe(body, shell, "wood", at, sides=14)

    # Flush darker inlaid wood stripe following the shell contour
    low_r = foot * 1.06 + (0.056 - 0.048) / (0.095 - 0.048) * (radius * 0.90 - foot * 1.06) + 0.0022
    high_r = foot * 1.06 + (0.086 - 0.048) / (0.095 - 0.048) * (radius * 0.90 - foot * 1.06) + 0.0022
    lathe(
        body,
        [(0.056, low_r - 0.003), (0.056, low_r), (0.086, high_r), (0.086, high_r - 0.003)],
        "wood-dark",
        at,
        sides=14,
    )

    # 3. Stretched rawhide skin tucked cleanly inside the bevelled counterhoop
    skin_prof = [
        (HEIGHT - 0.010, 0.0),
        (HEIGHT - 0.010, radius + 0.001),
        (HEIGHT - 0.003, radius - 0.002),
        (HEIGHT - 0.002, 0.0),
    ]
    lathe(body, skin_prof, "skin", at, sides=14)

    # Bevelled rounded chrome counterhoop with curved top lip catching the toon ramp
    rim = [
        (HEIGHT - 0.018, radius + 0.0095),
        (HEIGHT - 0.001, radius + 0.0105),
        (HEIGHT + 0.003, radius + 0.0060),
        (HEIGHT + 0.003, radius - 0.0035),
        (HEIGHT - 0.018, radius - 0.0020),
        (HEIGHT - 0.018, radius + 0.0095),
    ]
    lathe(body, rim, "chrome", at, sides=14)

    # 4. Four sculpted tuning hooks, threaded rods, bevelled cast side-plates & bottom tuning nuts
    for k in range(4):
        deg = 45 + 90 * k
        a = math.radians(deg)
        sa, ca = math.sin(a), math.cos(a)
        r_top = radius + 0.0125
        r_mid = radius * 0.935 + 0.011
        hook_top = (x + (radius + 0.004) * sa, HEIGHT + 0.0035, (radius + 0.004) * ca)
        hook_out = (x + r_top * sa, HEIGHT - 0.002, r_top * ca)
        rod_mid = (x + r_mid * sa, 0.095, r_mid * ca)
        rod_bot = (x + r_mid * sa, 0.072, r_mid * ca)
        tube(body, [hook_top, hook_out, rod_mid, rod_bot], (0.0030, 0.0034, 0.0034, 0.0030), "chrome", sides=4)

        bp = (x + (r_mid - 0.003) * sa, 0.095, (r_mid - 0.003) * ca)
        bracket_outline = [(-0.009, -0.007), (0.009, -0.007), (0.011, 0.003), (0.006, 0.009), (-0.006, 0.009), (-0.011, 0.003)]
        plate(body, bracket_outline, "iron", placed((90, deg, 0), bp), thick=0.012, lift=-0.006)
        lathe(body, [(0.0, 0.0), (0.0, 0.0060), (0.008, 0.0060), (0.008, 0.0)], "chrome", placed((0, 0, 0), (rod_bot[0], 0.074, rod_bot[2])), sides=5)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    for x, radius in DRUMS:
        drum(body, x, radius)

    # 5. Bevelled dark-wood centre joining block with chrome washers & domed bolt heads
    block_outline = [(-0.032, -0.024), (0.036, -0.024), (0.042, -0.014), (0.042, 0.014), (0.036, 0.024), (-0.032, 0.024), (-0.038, 0.014), (-0.038, -0.014)]
    plate(body, block_outline, "wood-dark", thick=0.056, lift=0.074)
    # Through-bolt shaft + domed end caps
    tube(body, [(-0.048, 0.102, 0.0), (0.050, 0.102, 0.0)], 0.0055, "chrome", sides=5)
    for bx in (-0.040, 0.044):
        lathe(body, [(-0.004, 0.0), (-0.004, 0.011), (0.005, 0.008), (0.006, 0.0)], "chrome", placed((0, 0, 90 if bx < 0 else -90), (bx, 0.102, 0.0)), sides=6)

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
