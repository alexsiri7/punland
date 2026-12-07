"""The overturned chair, object/overturned-chair (#485): one of the wreck props of the Song Master's
flat as a crime scene (Act 3). A turned-wood chair like the flat's lesson chair (art/blender/flat.py
`chair`, in its `chair` and `chair-trim` woods), knocked over backwards: lying on its back, its
legs in the air, one front leg snapped off and lying beside it. Content places it in the `flat`
room with `presentWhen`; the room's own model stays as it is.

    blender -b --factory-startup --python art/blender/overturned-chair.py -- \\
        --out frontend/public/models/objects/overturned-chair.glb \\
        [--previews docs/screenshots/blender/overturned-chair]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, rest, tube

# The flat's woods (art/blender/flat.py).
COLOURS = {"chair": "#8A5A34", "chair-trim": "#6E4628", "splinter": "#C99A54"}

SEAT = 0.46
#: Where it lies in the flat, (x, z) metres, and its turn about +Y: for the previews (content
#: places it for the game).
AT, TURN = (-0.7, -0.6), 30.0


def chair(body: Body, place: Place) -> None:
    """The chair upright in its own frame, its back to -z; the front right leg snapped."""
    for sx in (-1, 1):
        for sz in (-1, 1):
            top = (sx * 0.195, SEAT - 0.03, sz * 0.175)
            foot = (sx * 0.222, 0.0, sz * 0.205)
            if sx < 0 and sz > 0:
                # Snapped a third of the way down: a jagged stump left on the chair.
                snap = tuple(t + (f - t) * 0.55 for t, f in zip(top, foot))
                tube(body, [top, snap], [0.020, 0.018], "chair", place, sides=6)
                body.hull(
                    [place((snap[0] + dx, snap[1] - dy, snap[2] + dz)) for dx, dy, dz in ((0.014, 0.0, 0.0), (-0.012, 0.0, 0.008), (0.0, 0.0, -0.014), (0.004, 0.030, 0.004), (-0.008, 0.012, -0.004))],
                    "splinter",
                )
                continue
            middle = tuple(t + (f - t) * 0.5 for t, f in zip(top, foot))
            tube(body, [top, middle, foot], [0.020, 0.023, 0.016], "chair", place, sides=6)
    # Stretchers: the two sides and the middle.
    for sx in (-1, 1):
        tube(body, [(sx * 0.21, 0.165, -0.19), (sx * 0.21, 0.165, 0.19)], 0.012, "chair-trim", place, sides=5)
    tube(body, [(-0.21, 0.165, 0.0), (0.21, 0.165, 0.0)], 0.013, "chair-trim", place, sides=5)
    # The seat: a thick rounded plank over its apron.
    box(body, (-0.205, SEAT - 0.062, -0.185), (0.205, SEAT - 0.026, 0.185), "chair-trim", place)
    body.hull(
        [
            place((0.245 * math.copysign(abs(math.cos(a)) ** 0.55, math.cos(a)), SEAT + dy, 0.225 * math.copysign(abs(math.sin(a)) ** 0.55, math.sin(a))))
            for a in (2 * math.pi * i / 12 for i in range(12))
            for dy in (-0.030, 0.006)
        ],
        "chair",
    )
    # The back: two stiles leaning back, an arched crest rail, a lower rail, the splat.
    for sx in (-1, 1):
        tube(
            body,
            [(sx * 0.195, SEAT - 0.01, -0.175), (sx * 0.208, SEAT + 0.30, -0.212), (sx * 0.218, SEAT + 0.535, -0.242)],
            [0.021, 0.019, 0.015],
            "chair",
            place,
            sides=6,
        )
    crest = [(t * 0.224, SEAT + 0.455 + 0.048 * (1 - t * t), -0.232 - 0.026 * (1 - t * t)) for t in (-1, -0.5, 0, 0.5, 1)]
    tube(body, crest, [0.022, 0.030, 0.034, 0.030, 0.022], "chair", place, sides=6)
    tube(body, [(-0.198, SEAT + 0.095, -0.185), (0.0, SEAT + 0.098, -0.200), (0.198, SEAT + 0.095, -0.185)], 0.014, "chair-trim", place, sides=5)
    splat = [(0.095, 0.046, -0.198), (0.255, 0.062, -0.220), (0.420, 0.040, -0.245), (0.485, 0.052, -0.254)]
    for (y0, w0, z0), (y1, w1, z1) in zip(splat, splat[1:]):
        body.hull(
            [place((sx * w, SEAT + y, z + dz)) for sx in (-1, 1) for y, w, z in ((y0, w0, z0), (y1, w1, z1)) for dz in (-0.010, 0.010)],
            "chair",
        )


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Tipped over backwards: turned 74 degrees about x, so it rests on the top of its back and
    # its back feet, the seat facing the front and the legs up.
    chair(body, placed((-74, 0, 0)))
    # The snapped-off piece of leg on the floor beside it, splintered end and all.
    piece = placed((0, 38, 90), (0.34, 0.017, 0.36))
    tube(body, [(0.0, 0.0, 0.0), (0.0, 0.12, 0.0), (0.0, 0.215, 0.0)], [0.016, 0.022, 0.019], "chair", piece, sides=6)
    body.hull(
        [piece((dx, 0.215 + dy, dz)) for dx, dy, dz in ((0.012, 0.0, 0.0), (-0.012, 0.0, 0.006), (0.0, 0.0, -0.012), (-0.004, 0.032, 0.002), (0.006, 0.016, 0.006))],
        "splinter",
    )
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("overturned-chair")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.0)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
