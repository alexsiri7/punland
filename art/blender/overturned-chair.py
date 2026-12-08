"""The overturned chair, object/overturned-chair (#485): one of the wreck props of the Song Master's
flat as a crime scene (Act 3). A turned-wood Windsor/pub chair like the flat's lesson chair
(art/blender/flat.py `chair`, in its `chair` and `chair-trim` woods), knocked over backwards:
lying on its back with turned legs, contoured saddle seat, arched crest rail and three slender
turned spindles, one front leg and its stretcher snapped cleanly off with pale wood splinters and
the broken leg piece lying on the floor beside it.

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
from lib.props import Place, box, lathe, placed, rest, tube

# The flat's warm wood palette (art/blender/flat.py) + crisp pale-wood splinter tone.
COLOURS = {
    "chair": "#8A5A34",
    "chair-trim": "#6E4628",
    "chair-dark": "#4F311C",
    "splinter": "#D9B273",
}

SEAT = 0.46
#: Where it lies in the flat, (x, z) metres, and its turn about +Y: for the previews.
AT, TURN = (-0.7, -0.6), 30.0


def add_turned_leg(body: Body, top, foot, place: Place, broken: bool = False) -> None:
    """Turned tapered wooden chair leg with a decorative mid-baluster ring."""
    tx, ty, tz = top
    fx, fy, fz = foot

    def lerp(u: float):
        return (tx + (fx - tx) * u, ty + (fy - ty) * u, tz + (fz - tz) * u)

    if broken:
        # Snapped cleanly 52% down from the seat with jagged pale-wood splinters
        p0, p1, p2, p3 = lerp(0.0), lerp(0.22), lerp(0.32), lerp(0.52)
        tube(body, [p0, p1, p2, p3], [0.022, 0.020, 0.024, 0.019], "chair", place, sides=6)
        sx, sy, sz = p3
        body.hull(
            [
                place((sx + dx, sy - dy, sz + dz))
                for dx, dy, dz in (
                    (0.015, 0.0, 0.004),
                    (-0.014, 0.0, 0.008),
                    (0.002, 0.0, -0.015),
                    (0.006, 0.036, 0.004),
                    (-0.009, 0.022, -0.006),
                    (0.0, 0.014, 0.012),
                )
            ],
            "splinter",
        )
        return

    pts = [lerp(u) for u in (0.0, 0.24, 0.34, 0.44, 0.72, 1.0)]
    radii = [0.022, 0.019, 0.024, 0.019, 0.017, 0.014]
    tube(body, pts, radii, "chair", place, sides=6)
    # Dark turned foot ferrule
    tube(body, [lerp(0.92), lerp(1.0)], [0.015, 0.014], "chair-dark", place, sides=6)


def chair(body: Body, place: Place) -> None:
    """Turned wooden chair upright in its own frame, back toward -z; front-left leg snapped."""
    for sx in (-1, 1):
        for sz in (-1, 1):
            top = (sx * 0.195, SEAT - 0.03, sz * 0.175)
            foot = (sx * 0.225, 0.0, sz * 0.205)
            add_turned_leg(body, top, foot, place, broken=(sx < 0 and sz > 0))

    # Side stretchers: intact on right (+X), snapped off mid-way on the broken left (-X) side!
    tube(body, [(0.212, 0.165, -0.190), (0.212, 0.165, 0.0), (0.212, 0.165, 0.190)], [0.012, 0.015, 0.012], "chair-trim", place, sides=6)
    # Broken left stretcher ends right past the cross-stretcher with a splintered stub (no floating bar!)
    tube(body, [(-0.212, 0.165, -0.190), (-0.212, 0.165, 0.015)], [0.012, 0.014], "chair-trim", place, sides=6)
    body.hull(
        [
            place((-0.212 + dx, 0.165 + dy, 0.015 + dz))
            for dx, dy, dz in ((-0.010, -0.008, 0.0), (0.010, -0.008, 0.0), (0.0, 0.010, 0.0), (0.004, 0.002, 0.032))
        ],
        "splinter",
    )
    # Central H-stretcher joining left and right rails
    tube(body, [(-0.210, 0.165, 0.0), (0.0, 0.165, 0.0), (0.210, 0.165, 0.0)], [0.012, 0.016, 0.012], "chair-trim", place, sides=6)

    # Under-seat mortised apron rails
    box(body, (-0.205, SEAT - 0.068, -0.185), (0.205, SEAT - 0.026, 0.185), "chair-trim", place)
    # Contoured, bevelled wooden saddle seat pan (stepped chamfered rim catching toon highlights)
    seat_pts = []
    for dy, scale in ((-0.030, 0.96), (-0.014, 1.02), (0.004, 1.00), (0.012, 0.93)):
        for i in range(14):
            a = 2 * math.pi * i / 14
            ca, sa = math.cos(a), math.sin(a)
            seat_pts.append(
                place((
                    0.248 * scale * math.copysign(abs(ca) ** 0.52, ca),
                    SEAT + dy,
                    0.228 * scale * math.copysign(abs(sa) ** 0.52, sa),
                ))
            )
    body.hull(seat_pts, "chair")
    # Subtle dark seat trim groove / recessed centre cushion pad
    pad_pts = [
        place((0.185 * math.copysign(abs(math.cos(a)) ** 0.55, math.cos(a)), SEAT + dy, 0.165 * math.copysign(abs(math.sin(a)) ** 0.55, math.sin(a))))
        for a in (2 * math.pi * i / 10 for i in range(10))
        for dy in (0.008, 0.016)
    ]
    body.hull(pad_pts, "chair-trim")

    # Backrest: two turned leaning stiles with decorative finials, curved arched crest rail,
    # lower cross-rail, and 3 slender turned vertical spindles!
    for sx in (-1, 1):
        tube(
            body,
            [
                (sx * 0.195, SEAT - 0.01, -0.175),
                (sx * 0.204, SEAT + 0.18, -0.198),
                (sx * 0.212, SEAT + 0.36, -0.222),
                (sx * 0.218, SEAT + 0.535, -0.244),
            ],
            [0.021, 0.018, 0.022, 0.016],
            "chair",
            place,
            sides=6,
        )
        # Small turned top finial knob on each stile
        lathe(
            body,
            [(0.0, 0.016), (0.014, 0.022), (0.032, 0.014), (0.042, 0.0)],
            "chair-trim",
            place,
            sides=6,
            centre=(sx * 0.219, SEAT + 0.532, -0.244),
        )

    # Curved arched top crest rail (bevelled slab segments following a subtle lumbar bow)
    crest_t = (-1.0, -0.5, 0.0, 0.5, 1.0)
    crest_pts = [(t * 0.222, SEAT + 0.455 + 0.052 * (1 - t * t), -0.232 - 0.028 * (1 - t * t)) for t in crest_t]
    for a, b in zip(crest_pts, crest_pts[1:]):
        body.hull(
            [
                place((p[0], p[1] + dy, p[2] + dz))
                for p in (a, b)
                for dy, dz in ((-0.040, -0.010), (-0.040, 0.010), (0.042, -0.012), (0.042, 0.012), (0.050, 0.0))
            ],
            "chair",
        )
    # Lower backrest rail
    tube(
        body,
        [(-0.198, SEAT + 0.100, -0.186), (0.0, SEAT + 0.104, -0.202), (0.198, SEAT + 0.100, -0.186)],
        [0.015, 0.017, 0.015],
        "chair-trim",
        place,
        sides=6,
    )
    # Three slender turned backrest spindles (replacing the old blocky plank!)
    for sx_off, bow in ((-0.105, -0.016), (0.0, -0.024), (0.105, -0.016)):
        tube(
            body,
            [
                (sx_off, SEAT + 0.102, -0.186 + bow * 0.6),
                (sx_off, SEAT + 0.280, -0.212 + bow),
                (sx_off, SEAT + 0.465, -0.236 + bow),
            ],
            [0.010, 0.014, 0.010],
            "chair-trim" if sx_off == 0.0 else "chair",
            place,
            sides=6,
        )


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Tipped over backwards: rests on top of its back and back feet, seat facing front, legs up.
    chair(body, placed((-74, 0, 0)))

    # Measure the overturned chair's actual resting floor level (Blender +Z == glTF +Y)
    # so the snapped-off leg piece lies dead-flat on the floor beside the chair, never floating!
    floor_y = min(v.co.z for v in body.bm.verts)

    # Snapped-off lower piece of the front leg lying flat on the floor beside the chair
    piece = placed((0, 36, 90), (0.34, floor_y + 0.020, 0.10))
    tube(
        body,
        [(0.0, 0.0, 0.0), (0.0, 0.08, 0.0), (0.0, 0.15, 0.0), (0.0, 0.22, 0.0)],
        [0.014, 0.017, 0.022, 0.019],
        "chair",
        piece,
        sides=6,
    )
    tube(body, [(0.0, 0.0, 0.0), (0.0, 0.025, 0.0)], [0.014, 0.015], "chair-dark", piece, sides=6)
    body.hull(
        [
            piece((dx, 0.22 + dy, dz))
            for dx, dy, dz in (
                (0.014, 0.0, 0.0),
                (-0.014, 0.0, 0.008),
                (0.0, 0.0, -0.014),
                (-0.004, 0.036, 0.004),
                (0.008, 0.020, 0.006),
            )
        ],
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
