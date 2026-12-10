"""The broken glass, object/broken-glass: one of the wreck props of the Song Master's flat as a crime
scene (Act 3). His wine glass smashed on the floorboards the night he was taken: the foot and snapped
stem lying on their side, two curved pieces of the bowl, and a scatter of shards, a few of them still
wet with the dark red of the beetroot juice he drank from it.

    blender -b --factory-startup --python art/blender/broken-glass.py -- \\
        --out frontend/public/models/objects/broken-glass.glb \\
        [--previews docs/screenshots/blender/broken-glass]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, plate, rest

# The wine glass's own colours (wine-glass.py), so the pieces read as that glass.
GLASS = {
    "glass": ("#BEDAD8", 0.30),  # clear bowl glass
    "glass-stem": ("#B0CECC", 0.55),  # denser foot and stem
    "glass-rim": ("#EEF8F7", 0.70),  # bright fracture edges and the rim lip
}
OPAQUE = {
    "juice": "#781E32",  # the wine glass's `wine` red: beetroot juice dried on the pieces
}

AT, TURN = (1.25, -0.7), -25.0
#: The bowl's outer profile (height above the stem, radius), as wine-glass.py's.
BOWL = [(0.0, 0.009), (0.008, 0.023), (0.024, 0.034), (0.044, 0.0385), (0.066, 0.0365), (0.086, 0.0315)]


def foot_and_stem(body: Body) -> None:
    """The foot and the stem snapped off under the bowl, lying on their side on the boards."""
    lying = placed((0, 0, 90), (0.0, 0.0, 0.0))
    lathe(
        body,
        [(0.0, 0.0), (0.0, 0.036), (0.004, 0.036), (0.007, 0.030), (0.012, 0.010), (0.016, 0.0045)],
        "glass-stem",
        lying,
        sides=12,
    )
    # The stem, a knop, then the jagged snap where the bowl broke off.
    lathe(body, [(0.016, 0.0042), (0.060, 0.0036), (0.066, 0.0062), (0.072, 0.0036), (0.088, 0.0040)], "glass-stem", lying, sides=8)
    lathe(body, [(0.088, 0.0040), (0.094, 0.0090), (0.096, 0.0)], "glass-rim", lying, sides=8)


def bowl_piece(body: Body, turn, move, sweep, rows: int) -> None:
    """A curved piece of the bowl, lying where it fell, its rim lip bright."""
    place = placed(turn, move)
    outer = BOWL[:rows]
    lathe(body, outer, "glass", place, sides=5, sweep=sweep)
    top_y, top_r = outer[-1]
    lathe(body, [(top_y, top_r), (top_y + 0.003, top_r - 0.0015)], "glass-rim", place, sides=5, sweep=sweep)
    # The juice dried in the bottom of the bowl's curve.
    y0, r0 = outer[1]
    y1, r1 = outer[2]
    lathe(body, [(y0 + 0.001, r0 - 0.002), (y1 - 0.004, r1 - 0.004)], "juice", place, sides=3, sweep=(sweep[0] + 0.02, sweep[0] + 0.12))


def build() -> Body:
    mats = {k: material(k, v, alpha=a) for k, (v, a) in GLASS.items()}
    mats.update({k: material(k, v) for k, v in OPAQUE.items()})
    body = Body(mats)

    foot_and_stem(body)
    # Two big curved pieces of the bowl, one rocked on its back, one on its side.
    bowl_piece(body, (180, 30, 0), (0.15, 0.09, 0.05), (0.05, 0.40), rows=5)
    bowl_piece(body, (75, -60, 10), (-0.10, 0.03, 0.12), (0.55, 0.80), rows=6)

    # The shards, sprayed away from the foot; the ones nearest the puddle with juice on them.
    rng = random.Random(7)
    for idx in range(16):
        a = rng.uniform(-0.4, 3.6)
        d = rng.uniform(0.06, 0.34)
        x, z = d * math.cos(a), d * math.sin(a) * 0.8
        s = rng.uniform(0.010, 0.026) * (1.0 - 0.4 * d)
        turn = rng.uniform(0, 2 * math.pi)
        part = ("glass", "glass-rim", "glass")[idx % 3]
        if idx % 5 == 0:
            part = "juice"
        plate(
            body,
            [(x + s * math.cos(turn + t), z + s * math.sin(turn + t) * rng.uniform(0.45, 1.0)) for t in (0.0, 2.2, 4.0)],
            part,
            thick=0.003,
        )
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("broken-glass")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 0.8)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
