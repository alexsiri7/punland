"""The fallen picture frame, object/fallen-frame (#485): one of the wreck props of the Song Master's
flat as a crime scene (Act 3). A framed gig poster of his, torn off the wall (one the flat's
walls don't show, so it isn't a copy of the frames still hanging, art/blender/flat.py): a gold sun
and a guitar on poster violet, in the flat's dark moulding. It lies face up on the floor, propped at one end on the book it landed on, the
glass cracked in a star from where it hit, a corner of the frame sprung apart, the hanging wire
loose and shards of glass beside it. Content places it in the `flat` room with `presentWhen`.

    blender -b --factory-startup --python art/blender/fallen-frame.py -- \\
        --out frontend/public/models/objects/fallen-frame.glb \\
        [--previews docs/screenshots/blender/fallen-frame]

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
from lib.props import Place, box, placed, plate, rest, tube

# The flat's frame moulding (art/blender/flat.py), the poster's violet, gold and ink, and the
# glass cracks in pale paper.
COLOURS = {
    "frame": "#2A1C1A",
    "mount": "#8A7FA8",
    "gold": "#E3C58A",
    "ink": "#2A1C1A",
    "brass": "#C9A86A",
    "glass-crack": "#E8E4DC",
    "book-red": "#C8483B",
    "paper": "#D9CDB4",
}

#: The frame, half its width and height (lying, along x and z), its moulding and depth.
FW, FH, MOULD, DEPTH = 0.30, 0.40, 0.05, 0.035
#: Where it lies in the flat, (x, z) metres, and its turn: for the previews.
AT, TURN = (1.95, -1.25), -15.0
#: Where the glass took the blow, on the frame (x, z).
HIT = (0.09, 0.02)


def frame(body: Body, place: Place) -> None:
    """The frame lying face up in its own frame, its top towards -z."""
    w, h, m, d = FW, FH, MOULD, DEPTH
    # The moulding: four sides, the bottom right corner sprung open.
    box(body, (-w, 0.0, -h), (w, d, -h + m), "frame", place)
    box(body, (-w, 0.0, h - m), (w - 0.05, d, h), "frame", place)
    box(body, (-w, 0.0, -h + m), (-w + m, d, h - m), "frame", place)
    sprung = placed((0, -9, 0), (0.012, 0.0, 0.02))
    box(body, (w - m, 0.0, -h + m), (w, d, h - 0.02), "frame", lambda p: place(sprung(p)))
    # The backing and the poster: a gold sun over a guitar, a band of gold for its title.
    box(body, (-w + m, 0.0, -h + m), (w - m, 0.010, h - m), "frame", place)
    plate(body, [(-w + m, -h + m), (w - m, -h + m), (w - m, h - m), (-w + m, h - m)], "mount", place, lift=0.0105)
    plate(body, [(0.11 * math.cos(t), -0.12 + 0.11 * math.sin(t)) for t in (2 * math.pi * i / 16 for i in range(16))], "gold", place, lift=0.011)
    # The guitar, in ink across the sun: its body two lobes, its neck up to the top.
    for cx, cz, r in ((0.0, 0.17, 0.105), (0.0, 0.03, 0.078)):
        plate(body, [(cx + r * math.cos(t), cz + r * 0.95 * math.sin(t)) for t in (2 * math.pi * i / 12 for i in range(12))], "ink", place, lift=0.0115)
    plate(body, [(0.03 * math.cos(t), 0.075 + 0.03 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(10))], "gold", place, lift=0.012)
    plate(body, [(-0.013, -0.02), (0.013, -0.02), (0.012, -0.27), (-0.012, -0.27)], "ink", place, lift=0.0115)
    plate(body, [(-0.026, -0.27), (0.026, -0.27), (0.022, -0.32), (-0.022, -0.32)], "ink", place, lift=0.0115)
    plate(body, [(-0.15, 0.29), (0.15, 0.29), (0.15, 0.32), (-0.15, 0.32)], "gold", place, lift=0.011)
    # The glass's cracks: a star of jagged lines out of the blow, with a ring round it.
    rng = random.Random(5)
    hx, hz = HIT
    top = d + 0.001
    for k in range(9):
        a = 2 * math.pi * k / 9 + rng.uniform(-0.2, 0.2)
        length = rng.uniform(0.09, 0.22)
        x, z = hx, hz
        for step in range(3):
            r = length / 3
            a2 = a + rng.uniform(-0.35, 0.35)
            nx, nz = x + r * math.cos(a2), z + r * math.sin(a2)
            nx, nz = max(-w + m, min(w - m, nx)), max(-h + m, min(h - m, nz))
            dx, dz = nz - z, -(nx - x)
            n = math.hypot(dx, dz) or 1.0
            t = 0.0028 * (1 - step / 3)
            plate(body, [(x + dx / n * t, z + dz / n * t), (nx, nz), (x - dx / n * t, z - dz / n * t)], "glass-crack", place, lift=top)
            x, z = nx, nz
    ring = [(hx + 0.045 * math.cos(t), hz + 0.045 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(11))]
    for (x0, z0), (x1, z1) in zip(ring, ring[1:]):
        plate(body, [(x0, z0), (x1, z1), (x1 * 0.985 + hx * 0.015, z1 * 0.985 + hz * 0.015), (x0 * 0.985 + hx * 0.015, z0 * 0.985 + hz * 0.015)], "glass-crack", place, lift=top)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # A fat book under its top edge, which it landed on.
    book = placed((0, 20, 0), (0.0, 0.0, -FH + 0.03))
    box(body, (-0.12, 0.0, -0.085), (0.12, 0.045, 0.085), "book-red", book)
    box(body, (-0.115, 0.004, -0.080), (0.122, 0.041, 0.080), "paper", book)
    # The frame, its top edge propped on the book, its bottom edge on the floor.
    tilt = math.degrees(math.atan2(0.045, 2 * FH - 0.10))
    frame(body, placed((tilt, 0, 0), (0.0, FH * math.sin(math.radians(tilt)), 0.0)))
    # The hanging wire, sprung loose off the back and over the side.
    tube(body, [(-FW, 0.012, -0.05), (-FW - 0.06, 0.006, 0.02), (-FW - 0.03, 0.003, 0.14), (-FW + 0.02, 0.012, 0.18)], 0.003, "brass", sides=4)
    # Shards of glass on the floor round it.
    rng = random.Random(9)
    for _ in range(8):
        x = rng.choice((-1, 1)) * rng.uniform(FW + 0.03, FW + 0.20)
        z = rng.uniform(-FH, FH)
        s = rng.uniform(0.014, 0.034)
        a = rng.uniform(0, 2 * math.pi)
        plate(body, [(x + s * math.cos(a + o), z + s * math.sin(a + o) * rng.uniform(0.5, 1.0)) for o in (0, 2.2, 4.0)], "glass-crack", thick=0.003)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("fallen-frame")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from mathutils import Vector

        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 0.9)
        cam = camera("above", Vector((0, -1.6, 2.2)), Vector((0, 0, 0)), ortho=1.2)
        render(os.path.join(folder, "above.png"), cam)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
