"""The tambourine, object/tambourine (#486, #631): one of Act 2's band instruments. A bevelled
round wooden hoop in lamp amber with dark top/bottom rim bands, brass head-tack rivets holding a
cream skin, five flush-set jingle slots with twin dished sign-gold brass jingles on chrome pins,
and a poster-red ribbon wrapped and knotted at the hand grip with flowing flat ribbon tails.
Held up at the rim in the right hand (`anchor_grip`), the skin to the front; the `tambourine`
clip shakes it.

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
from lib.props import lathe, placed, plate, rest, tube

COLOURS = {
    "frame": "#C99A54",      # STYLE.md Lamp amber: bent-wood hoop
    "frame-dark": "#8A6A3E", # deeper stained rim edge bands
    "skin": "#E8E4DC",       # STYLE.md UI text cream: stretched drumskin
    "jingle": "#E3C58A",     # STYLE.md Sign gold: dished brass jingle pairs & tack rivets
    "chrome": "#CFC9BE",     # STYLE.md icon stroke: jingle cross-pins
    "slot": "#1C1D22",       # STYLE.md UI ground ink: flush recessed jingle window backing
    "ribbon": "#C8483B",     # STYLE.md Poster red: wrapped grip ribbon, knot & tails
}

#: Frame radii, depth, and jingle angles around the rim (gap at -Z / 180° for the hand grip).
OUTER, INNER, DEPTH = 0.125, 0.112, 0.055
JINGLES = (40, 104, 180, 256, 320)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # 1. Smooth 20-sided bevelled wooden hoop with chamfered top & bottom dark trim bands
    hoop = [
        (0.000, INNER + 0.002),
        (0.000, OUTER - 0.002),
        (0.003, OUTER),
        (DEPTH - 0.003, OUTER),
        (DEPTH, INNER),
        (0.000, INNER + 0.002),
    ]
    lathe(body, hoop, "frame", sides=20)

    # Dark stained top & bottom edge collars catching the toon ramp
    lathe(
        body,
        [(DEPTH - 0.004, OUTER + 0.0015), (DEPTH + 0.003, OUTER + 0.0015), (DEPTH + 0.004, INNER - 0.001), (DEPTH - 0.002, INNER - 0.001)],
        "frame-dark",
        sides=20,
    )
    lathe(
        body,
        [(0.000, OUTER - 0.002), (0.000, OUTER + 0.001), (0.006, OUTER + 0.001), (0.006, OUTER - 0.001)],
        "frame-dark",
        sides=20,
    )

    # 2. Stretched cream drumhead skin with subtle recessed edge bevel
    skin_prof = [
        (DEPTH - 0.003, 0.0),
        (DEPTH - 0.003, INNER + 0.001),
        (DEPTH + 0.002, INNER - 0.002),
        (DEPTH + 0.0025, 0.0),
    ]
    lathe(body, skin_prof, "skin", sides=20)

    # 12 decorative brass head-tack rivets spaced evenly around the upper outer rim
    for k in range(12):
        a = 2.0 * math.pi * k / 12.0
        tx = (OUTER + 0.0012) * math.sin(a)
        tz = (OUTER + 0.0012) * math.cos(a)
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0036), (0.0030, 0.0)],
            "jingle",
            placed((90, math.degrees(a), 0), (tx, DEPTH - 0.004, tz)),
            sides=5,
        )

    # 3. Five flush-set jingle windows with twin dished brass jingles on visible chrome pins
    for degrees in JINGLES:
        a = math.radians(degrees)
        # Flush dark window recess hugging the curved hoop (no clunky protruding box!)
        arc_pts = []
        span = math.radians(9.5)
        r_in = OUTER - 0.002
        r_out = OUTER + 0.0025
        for step in (-1.0, 0.0, 1.0):
            ang = a + step * span
            arc_pts.append((r_out * math.sin(ang), r_out * math.cos(ang)))
        for step in (1.0, 0.0, -1.0):
            ang = a + step * span
            arc_pts.append((r_in * math.sin(ang), r_in * math.cos(ang)))
        plate(body, arc_pts, "slot", thick=0.025, lift=DEPTH * 0.5 - 0.0125)

        # Chrome pin spanning the slot vertically
        pin_r = OUTER + 0.0022
        px, pz = pin_r * math.sin(a), pin_r * math.cos(a)
        tube(body, [(px, DEPTH * 0.5 - 0.013, pz), (px, DEPTH * 0.5 + 0.013, pz)], 0.0018, "chrome", sides=4)

        # Pair of dished sign-gold brass jingle discs nestled cleanly in the window (only ~6 mm proud)
        jr = OUTER - 0.0055
        jx, jz = jr * math.sin(a), jr * math.cos(a)
        for dy in (-0.0046, 0.0046):
            disc = [
                (-0.0018, 0.000),
                (-0.0018, 0.0145),
                (0.0018, 0.0125),
                (0.0018, 0.000),
            ]
            lathe(
                body,
                disc,
                "jingle",
                placed((0, degrees, 4 if dy > 0 else -4), (jx, DEPTH * 0.5 + dy, jz)),
                sides=8,
            )

    # 4. Crimson grip ribbon wrapped cleanly around the bottom (-Z) rim with knot & grounded flowing tails
    wrap_r_out = OUTER + 0.0042
    wrap_r_in = INNER - 0.0025
    wrap = [
        (0.008, wrap_r_out),
        (DEPTH - 0.008, wrap_r_out),
        (DEPTH - 0.008, wrap_r_in),
        (0.008, wrap_r_in),
        (0.008, wrap_r_out),
    ]
    lathe(body, wrap, "ribbon", sides=5, sweep=(0.465, 0.535))

    # Sculpted knot bead on the outside of the -Z rim
    knot = (0.0, DEPTH * 0.5, -OUTER - 0.006)
    lathe(body, [(-0.008, 0.0), (-0.008, 0.008), (0.0, 0.011), (0.008, 0.008), (0.008, 0.0)], "ribbon", placed((0, 0, 90), knot), sides=6)

    # Two graceful flat tapered ribbon tails draping gently down from the knot toward y = 0.004
    tail1 = [
        (0.003, 0.000),
        (0.016, -0.002),
        (0.042, -0.052),
        (0.064, -0.108),
        (0.050, -0.104),
        (0.042, -0.114),
        (0.024, -0.058),
    ]
    plate(body, tail1, "ribbon", placed((-11, 0, 0), (0.0, DEPTH * 0.5 - 0.002, -OUTER - 0.006)), thick=0.0032, lift=0.0)
    tail2 = [
        (-0.003, 0.000),
        (-0.016, -0.002),
        (-0.034, -0.048),
        (-0.024, -0.096),
        (-0.012, -0.090),
        (-0.006, -0.100),
        (-0.018, -0.050),
    ]
    plate(body, tail2, "ribbon", placed((-12, 0, 0), (0.0, DEPTH * 0.5 - 0.002, -OUTER - 0.006)), thick=0.0032, lift=0.0)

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
        cam = camera("above", Vector((0.0, -0.55, 0.75)), Vector((0.0, 0.0, 0.02)), ortho=0.42)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
