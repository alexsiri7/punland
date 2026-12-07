"""The smashed lamp, object/smashed-lamp (#485): one of the wreck props of the Song Master's flat as
a crime scene (Act 3). His brass table lamp knocked to the floor: lying on its side, its amber
shade (the flat's pendant's enamel, art/blender/flat.py) caved in with a wedge broken out, the
broken piece and shards of bulb glass scattered round it, its bulb's neck jagged in the socket and
the flex trailing off. Content places it in the `flat` room with `presentWhen`.

    blender -b --factory-startup --python art/blender/smashed-lamp.py -- \\
        --out frontend/public/models/objects/smashed-lamp.glb \\
        [--previews docs/screenshots/blender/smashed-lamp]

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
from lib.props import Place, lathe, placed, plate, rest, tube

# The flat's lamp, brass and flex (art/blender/flat.py); the broken glass in pale paper.
COLOURS = {
    "lamp-shade": "#C99A54",
    "lamp-liner": "#E8E4DC",
    "brass": "#C9A86A",
    "cord": "#16161A",
    "glass-shard": "#E8E4DC",
}

#: Where it lies in the flat, (x, z) metres, and its turn: for the previews.
AT, TURN = (-1.45, -1.2), 20.0
#: The shade's outside, (height, radius), from its rim up; the gap knocked out of it.
SHADE = [(0.0, 0.17), (0.02, 0.165), (0.09, 0.12), (0.15, 0.07), (0.17, 0.035)]
GAP = (0.12, 0.30)


def lamp(body: Body, place: Place) -> None:
    """The lamp standing in its own frame: a stepped brass foot, a stem, the socket, the shade."""
    lathe(body, [(0.0, 0.0), (0.0, 0.10), (0.018, 0.10), (0.030, 0.075), (0.042, 0.030), (0.050, 0.016), (0.050, 0.0)], "brass", place, sides=12)
    lathe(body, [(0.050, 0.011), (0.36, 0.009), (0.36, 0.0)], "brass", place, sides=6)
    lathe(body, [(0.33, 0.0), (0.33, 0.020), (0.38, 0.022), (0.40, 0.016), (0.40, 0.0)], "brass", place, sides=8)
    # The bulb's neck, smashed off to a jagged ring.
    rng = random.Random(3)
    for k in range(7):
        t = 2 * math.pi * k / 7
        h = 0.40 + rng.uniform(0.012, 0.035)
        body.hull(
            [place((0.017 * math.sin(t + dt), y, 0.017 * math.cos(t + dt))) for dt in (-0.35, 0.35) for y in (0.398, h)]
            + [place((0.012 * math.sin(t), h + 0.01, 0.012 * math.cos(t)))],
            "glass-shard",
        )
    # The shade over it, caved in: the whole of it bar the gap, outside and the liner inside.
    shade = [(0.30 + y, r) for y, r in SHADE]
    liner = [(y + 0.004, r - 0.006) for y, r in reversed(shade)]
    for start, end in ((GAP[1], 1.0 + GAP[0]),):
        lathe(body, shade, "lamp-shade", place, sides=16, sweep=(start, end))
        lathe(body, liner, "lamp-liner", place, sides=16, sweep=(start, end))


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # On its side: tipped 90 degrees about z, so its foot is to the right, the shade to the left
    # resting on its rim; the foot's edge on the floor.
    lamp(body, placed((0, 0, 72), (0.0, 0.12, 0.0), scale=1.25))
    # The broken-out piece of shade, on the floor in front.
    piece = placed((0, 0, 168), (-0.38, 0.20, 0.24), scale=1.25)
    lathe(body, [(y, r) for y, r in SHADE[:4]], "lamp-shade", piece, sides=4, sweep=GAP)
    lathe(body, [(y + 0.004, r - 0.006) for y, r in reversed(SHADE[:4])], "lamp-liner", piece, sides=4, sweep=GAP)
    # Shards of bulb glass scattered round.
    rng = random.Random(11)
    for _ in range(9):
        x, z = rng.uniform(-0.55, 0.15), rng.uniform(-0.05, 0.35)
        s = rng.uniform(0.012, 0.03)
        a = rng.uniform(0, 2 * math.pi)
        plate(body, [(x + s * math.cos(a + d), z + s * math.sin(a + d) * rng.uniform(0.5, 1.0)) for d in (0, 2.3, 4.1)], "glass-shard", thick=0.003)
    # The flex, out of the foot and trailing off behind.
    tube(body, [(0.10, 0.03, -0.03), (0.22, 0.010, -0.10), (0.34, 0.010, -0.26), (0.28, 0.010, -0.42), (0.42, 0.010, -0.55)], 0.008, "cord", sides=5)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("smashed-lamp")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.2)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
