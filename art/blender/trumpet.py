"""The trumpet, object/trumpet (#486, #631): one of Act 2's band instruments. A sculpted brass
trumpet in flat planes: cupped mouthpiece and receiver collar, leadpipe, structural cross-braces,
main tuning slide with hinged water key, three piston valves with bevelled top/bottom caps,
U-shaped valve tuning slides, 3rd-valve finger ring, pinky hook, pearl buttons, and a smooth
flared bell with a rolled wire rim, in the palette's brass and sign gold. Held at the valves in
the right hand (`anchor_grip`), the bell forward, the mouthpiece back to the lips; the `trumpet`
clip plays it.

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

COLOURS = {
    "brass": "#C9A86A",        # warm lacquered brass tubing & bell exterior
    "brass-bright": "#E3C58A", # STYLE.md Sign gold: valve casings, mouthpiece, ferrules, bell rim
    "bell-inside": "#9B6D3E",  # shadowed warm interior bell throat
    "pearl": "#E8E4DC",        # STYLE.md UI text cream: mother-of-pearl valve buttons
    "cork": "#6E4628",         # STYLE.md Guitar shade: water-key cork pad
}

#: Height of the upper bell pipe over the valves' feet, and the three valves' Z coordinates.
Y = 0.072
VALVES = (-0.035, 0.0, 0.035)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # 1. Smoothly flared 16-sided bell (+Z) with rolled bright-brass wire rim & deep interior throat
    bell = [
        (0.000, 0.000),
        (0.000, 0.0095),
        (0.095, 0.0110),
        (0.165, 0.0165),
        (0.212, 0.0265),
        (0.244, 0.0410),
        (0.264, 0.0590),
        (0.272, 0.0645),
        (0.275, 0.0620),
    ]
    lathe(body, bell, "brass", placed((90, 0, 0), (0.0, Y, 0.02)), sides=14)
    # Rolled bright-brass bell rim wire bead
    lathe(
        body,
        [(0.270, 0.0625), (0.273, 0.0655), (0.276, 0.0615), (0.270, 0.0625)],
        "brass-bright",
        placed((90, 0, 0), (0.0, Y, 0.02)),
        sides=14,
    )
    # Deep recessed bell interior cone
    lathe(
        body,
        [(0.273, 0.0600), (0.252, 0.0390), (0.200, 0.000)],
        "bell-inside",
        placed((90, 0, 0), (0.0, Y, 0.02)),
        sides=14,
    )

    # 2. Leadpipe back to receiver collar and sculpted cupped mouthpiece (-Z)
    tube(
        body,
        [(0.0, Y - 0.036, 0.055), (0.0, Y - 0.036, -0.095), (0.0, Y - 0.032, -0.175)],
        0.0072,
        "brass",
        sides=6,
    )
    # Receiver ferrule collar
    lathe(
        body,
        [(0.000, 0.000), (0.000, 0.0095), (0.024, 0.0098), (0.026, 0.000)],
        "brass-bright",
        placed((-90, 0, 0), (0.0, Y - 0.032, -0.162)),
        sides=8,
    )
    # Sculpted trumpet mouthpiece: tapered shank, narrow throat, flared cup, rolled rim, inner cup
    mp = [
        (0.000, 0.000),
        (0.000, 0.0062),
        (0.026, 0.0054),
        (0.038, 0.0080),
        (0.052, 0.0145),
        (0.057, 0.0120),
        (0.047, 0.000),
    ]
    lathe(body, mp, "brass-bright", placed((-90, 0, 0), (0.0, Y - 0.032, -0.184)), sides=10)

    # 3. Main tubing loop: bell back-bow round behind valves and forward into the main tuning slide
    tube(
        body,
        [
            (0.0, Y, 0.022),
            (0.0, Y, -0.090),
            (0.0, Y - 0.012, -0.116),
            (0.0, Y - 0.034, -0.122),
            (0.0, Y - 0.058, -0.114),
            (0.0, Y - 0.068, -0.088),
            (0.0, Y - 0.068, 0.102),
            (0.0, Y - 0.058, 0.130),
            (0.0, Y - 0.042, 0.134),
            (0.0, Y - 0.036, 0.115),
            (0.0, Y - 0.036, 0.050),
        ],
        0.0072,
        "brass",
        sides=6,
    )
    # Bright brass tuning-slide ferrules
    for fy in (Y - 0.068, Y - 0.036):
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0090), (0.016, 0.0090), (0.016, 0.0)],
            "brass-bright",
            placed((90, 0, 0), (0.0, fy, 0.072)),
            sides=6,
        )

    # 4. Structural cross-braces linking the bell pipe to the leadpipe & main tuning slide
    for bz, y_bot, y_top in ((0.095, Y - 0.068, Y - 0.036), (0.112, Y - 0.036, Y), (-0.075, Y - 0.036, Y)):
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0052), (0.006, 0.0032), (y_top - y_bot - 0.006, 0.0032), (y_top - y_bot, 0.0052), (y_top - y_bot, 0.0)],
            "brass-bright",
            placed((0, 0, 0), (0.0, y_bot, bz)),
            sides=5,
        )

    # 5. Three detailed piston valves: casings, bevelled top & bottom caps, stems, pearl buttons
    for idx, z in enumerate(VALVES):
        # Bottom bevelled valve cap
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0085), (0.004, 0.0115), (0.012, 0.0115), (0.012, 0.0)],
            "brass",
            placed((0, 0, 0), (0.0, Y - 0.066, z)),
            sides=8,
        )
        # Tall bright-brass piston casing
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0102), (0.084, 0.0102), (0.084, 0.0)],
            "brass-bright",
            placed((0, 0, 0), (0.0, Y - 0.055, z)),
            sides=8,
        )
        # Bevelled top valve cap
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0118), (0.008, 0.0118), (0.012, 0.0080), (0.012, 0.0)],
            "brass",
            placed((0, 0, 0), (0.0, Y + 0.028, z)),
            sides=8,
        )
        # Valve stem + brass cup + recessed mother-of-pearl finger button
        lathe(body, [(0.0, 0.0), (0.0, 0.0036), (0.026, 0.0036), (0.026, 0.0)], "brass", placed((0, 0, 0), (0.0, Y + 0.039, z)), sides=5)
        lathe(body, [(0.0, 0.0), (0.0, 0.0095), (0.005, 0.0100), (0.005, 0.0)], "brass-bright", placed((0, 0, 0), (0.0, Y + 0.063, z)), sides=8)
        lathe(body, [(0.0, 0.0), (0.0, 0.0082), (0.0035, 0.0082), (0.0045, 0.0)], "pearl", placed((0, 0, 0), (0.0, Y + 0.067, z)), sides=8)

        # Realistic U-shaped valve tuning slides on the side of the casings
        if idx == 0:
            # 1st-valve slide looping backward (-Z) on +X side with thumb saddle U
            tube(body, [(0.008, Y - 0.015, z), (0.020, Y - 0.015, z - 0.012), (0.020, Y - 0.015, z - 0.050), (0.014, Y - 0.028, z - 0.056), (0.014, Y - 0.040, z - 0.048), (0.008, Y - 0.040, z)], 0.0048, "brass", sides=4)
        elif idx == 1:
            # Short 2nd-valve side crook
            tube(body, [(0.009, Y - 0.018, z), (0.028, Y - 0.018, z), (0.034, Y - 0.028, z), (0.028, Y - 0.038, z), (0.009, Y - 0.038, z)], 0.0048, "brass", sides=4)
        else:
            # Long 3rd-valve slide looping forward (+Z) on -X side + finger ring!
            tube(body, [(-0.008, Y - 0.016, z), (-0.020, Y - 0.016, z + 0.014), (-0.020, Y - 0.016, z + 0.072), (-0.016, Y - 0.028, z + 0.080), (-0.016, Y - 0.040, z + 0.070), (-0.008, Y - 0.040, z)], 0.0048, "brass", sides=4)
            # Circular 3rd-valve slide finger ring underneath
            ring_pts = [
                (-0.018, Y - 0.055 + 0.012 * math.cos(2 * math.pi * k / 8), z + 0.045 + 0.012 * math.sin(2 * math.pi * k / 8))
                for k in range(9)
            ]
            tube(body, ring_pts, 0.0024, "brass-bright", sides=3)

    # 6. Iconic pinky finger hook on top of the bell pipe behind the valves
    hook = [
        (0.0, Y + 0.009, -0.068),
        (0.0, Y + 0.026, -0.068),
        (0.0, Y + 0.032, -0.082),
        (0.0, Y + 0.020, -0.095),
    ]
    tube(body, hook, 0.0028, "brass-bright", sides=4)

    # 7. Hinged water key (spit valve) lever with cork pad under the front main tuning bow
    tube(body, [(0.0, Y - 0.076, 0.118), (0.0, Y - 0.084, 0.070)], 0.0024, "brass-bright", sides=3)
    lathe(body, [(0.0, 0.0), (0.0, 0.0042), (0.005, 0.0042), (0.005, 0.0)], "cork", placed((0, 0, 0), (0.0, Y - 0.076, 0.114)), sides=5)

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
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 0.5, "holding-pen")


if __name__ == "__main__":
    main()
