"""Jimi's lead guitar, object/jimi-guitar (#487): the electric guitar Jimi won't play lead without,
in pawn at the start of Act 2. A double-cutaway solid body with long horns in a loud stepped
sunburst (amber heart, poster-red ring, dark edge: flat bands, no gradient), a cream pickguard with
three single-coil pickups, a whammy bar, a maple neck with a dark board and a big headstock swept
the "wrong" way (she plays a right-handed guitar flipped), and stickers slapped on the lower bout.
It reads as hers beside Paws's acoustic (art/blender/guitar.py) and Bark Anthony's red guitar
(art/blender/electric-guitar.py).

    blender -b --factory-startup --python art/blender/jimi-guitar.py -- \\
        --out frontend/public/models/objects/jimi-guitar.glb \\
        [--previews docs/screenshots/blender/jimi-guitar]

Built from scratch every run. Points are in glTF axes, metres: +Y up, the top facing +Z, resting
on the bottom of its body with the base centred at the origin. Its `anchor_grip` is where the back
of the body meets the holder's belly, turned so the neck rises up to the holder's left, like the
other guitars (docs/ARCHITECTURE.md section 8, "Object nodes").
"""

import importlib.util
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

#: The protagonist's script, for its loft, tube and ellipsoid helpers: importing it builds nothing.
_spec = importlib.util.spec_from_file_location(
    "protagonist", os.path.join(os.path.dirname(os.path.abspath(__file__)), "protagonist.py")
)
_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helpers)
add_loft, add_curved_tube, add_ellipsoid = _helpers.add_loft, _helpers.add_curved_tube, _helpers.add_ellipsoid

# STYLE.md palette.
COLOURS = {
    "sunburst-edge": "#2A1C1A",  # Architecture ink: the burst's dark edge, sides and back
    "sunburst-red": "#C8483B",  # Poster red: the burst's ring
    "sunburst": "#E8B566",  # Window glow: the burst's amber heart
    "pickguard": "#E2DDD2",  # High-tops cream
    "pickups": "#1C1D22",  # UI ground ink: pickup covers and knobs
    "chrome": "#CFC9BE",  # Icon stroke: bridge, frets, pegs, whammy bar
    "jimi-neck": "#C99A54",  # Lamp amber: maple neck and headstock
    "fretboard": "#3A2E26",  # dark rosewood board, as the other guitars
    "strings": "#E2DDD2",
    "sticker-teal": "#5FA39A",  # Spray teal: a star
    "sticker-violet": "#8A7FA8",  # Poster violet: a round band sticker
    "sticker-gold": "#E3C58A",  # Sign gold: a lightning bolt
    "sticker-paper": "#D9CDB4",  # Flyer paper: a torn gig sticker
}

#: The body's outline round its front (x, y), anticlockwise from the bottom middle; the horn to
#: the holder's left (+x) the longer.
OUTLINE = [
    (0.000, 0.000),
    (0.080, 0.010),
    (0.135, 0.050),
    (0.156, 0.110),
    (0.146, 0.170),
    (0.122, 0.215),
    (0.126, 0.262),
    (0.140, 0.318),
    (0.136, 0.368),
    (0.112, 0.398),
    (0.088, 0.380),
    (0.070, 0.338),
    (0.042, 0.302),
    (0.000, 0.296),
    (-0.042, 0.302),
    (-0.064, 0.326),
    (-0.082, 0.352),
    (-0.102, 0.362),
    (-0.124, 0.336),
    (-0.126, 0.282),
    (-0.116, 0.222),
    (-0.132, 0.170),
    (-0.152, 0.110),
    (-0.134, 0.050),
    (-0.080, 0.010),
]
#: The outline is drawn at 1:1.12, so the body reads against the long neck.
SIZE = 1.12
OUTLINE = [(x * SIZE, y * SIZE) for x, y in OUTLINE]
#: The body's middle, which its caps fan out from, and its depth.
MIDDLE = (0.0, 0.200)
DEPTH = 0.044
#: The neck: from its heel on the body up to the nut, then the headstock.
HEEL_Y, NUT_Y, HEAD_Y = 0.320, 0.790, 0.950
BOARD_Z = DEPTH + 0.014
BRIDGE_Y = 0.090
#: How far the neck leans off upright as it is played, towards the holder's left.
ROLL = 60.0


def standing(p: Point) -> Point:
    """A point of the guitar's own frame (its back at z = 0), standing on its base at the origin."""
    x, y, z = p
    return (x, y, z - DEPTH / 2)


def scaled(outline, s: float, centre=MIDDLE) -> list[tuple[float, float]]:
    cx, cy = centre
    return [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in outline]


def plate(body: Body, outline, z: float, thick: float, part: str) -> None:
    """A flat part over the outline (x, y) on the body's top, `thick` proud of it."""
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    rings = [[standing((x, y, z)) for x, y in outline], [standing((x, y, z + thick)) for x, y in outline]]
    add_loft(
        body, rings, part, None, pole_start=standing((cx, cy, z)), pole_end=standing((cx, cy, z + thick)), smooth=False
    )


def body_shell(body: Body) -> None:
    """The solid body, bevelled, dark all over; then the burst's two lighter bands on its top."""
    rings = [
        [standing((x, y, 0.000)) for x, y in scaled(OUTLINE, 0.95)],
        [standing((x, y, 0.006)) for x, y in OUTLINE],
        [standing((x, y, DEPTH - 0.006)) for x, y in OUTLINE],
        [standing((x, y, DEPTH)) for x, y in scaled(OUTLINE, 0.95)],
    ]
    add_loft(
        body,
        rings,
        "sunburst-edge",
        None,
        pole_start=standing((*MIDDLE, -0.001)),
        pole_end=standing((*MIDDLE, DEPTH + 0.001)),
        smooth=False,
    )
    plate(body, scaled(OUTLINE, 0.84, (0.0, 0.17)), DEPTH, 0.0008, "sunburst-red")
    plate(body, scaled(OUTLINE, 0.60, (0.0, 0.14)), DEPTH + 0.0008, 0.0008, "sunburst")


TOP = DEPTH + 0.0016


def hardware(body: Body) -> None:
    """The pickguard, three single coils, the bridge, the whammy bar, the knobs and the jack."""
    plate(
        body,
        [
            (-0.040, 0.335), (0.040, 0.335), (0.056, 0.300), (0.054, 0.170),
            (0.040, 0.128), (-0.030, 0.128), (-0.050, 0.160), (-0.056, 0.300),
        ],
        TOP,
        0.003,
        "pickguard",
    )
    guard = TOP + 0.003
    for py, slant in ((0.160, 0.008), (0.220, 0.0), (0.280, 0.0)):
        plate(
            body,
            [(-0.034, py - 0.008 - slant), (0.034, py - 0.008 + slant), (0.034, py + 0.008 + slant), (-0.034, py + 0.008 - slant)],
            guard,
            0.006,
            "pickups",
        )
    plate(body, [(-0.036, BRIDGE_Y - 0.014), (0.036, BRIDGE_Y - 0.014), (0.036, BRIDGE_Y + 0.012), (-0.036, BRIDGE_Y + 0.012)], TOP, 0.009, "chrome")
    # 5-way pickup selector blade switch on lower pickguard edge (clear of bridge pickup)
    plate(body, [(0.044, 0.132), (0.052, 0.135), (0.047, 0.160), (0.039, 0.157)], guard, 0.003, "pickups")
    add_curved_tube(body, [standing((0.045, 0.146, guard + 0.002)), standing((0.049, 0.151, guard + 0.013))], [0.0024, 0.0040], "pickguard", None, sides=5)
    # The whammy bar, out of the bridge and swept down past the knobs.
    add_curved_tube(
        body,
        [standing((0.030, BRIDGE_Y - 0.004, TOP + 0.009)), standing((0.034, BRIDGE_Y - 0.010, TOP + 0.030)), standing((0.050, BRIDGE_Y - 0.060, TOP + 0.036)), standing((0.058, BRIDGE_Y - 0.085, TOP + 0.034))],
        [0.0022, 0.0022, 0.0022, 0.0028],
        "chrome",
        None,
        sides=5,
    )
    for kx, ky in ((0.104, 0.120), (0.094, 0.086), (0.076, 0.058)):
        add_curved_tube(body, [standing((kx, ky, TOP)), standing((kx, ky, TOP + 0.012))], [0.009, 0.008], "pickups", None, sides=8, cap_start=False)
        add_ellipsoid(body, standing((kx, ky, TOP + 0.013)), (0.0075, 0.0075, 0.0025), "chrome", None, u_segs=8, v_segs=2)
    add_curved_tube(body, [standing((0.050, 0.040, TOP)), standing((0.050, 0.040, TOP + 0.004))], [0.008, 0.008], "chrome", None, sides=6)
    # Chrome strap buttons on upper horn tip and bottom bout
    add_curved_tube(body, [standing((0.125, 0.440, DEPTH * 0.5)), standing((0.132, 0.454, DEPTH * 0.5))], [0.004, 0.0065], "chrome", None, sides=6)
    add_curved_tube(body, [standing((0.0, 0.002, DEPTH * 0.5)), standing((0.0, -0.006, DEPTH * 0.5))], [0.004, 0.0065], "chrome", None, sides=6)


def stickers(body: Body) -> None:
    """Stickers slapped on the lower bout and the horn."""
    z = TOP
    star = []
    cx, cy = -0.105, 0.125
    for i in range(10):
        r = 0.026 if i % 2 == 0 else 0.011
        t = math.pi / 2 + 2 * math.pi * i / 10 + 0.3
        star.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    plate(body, star, z, 0.0012, "sticker-teal")
    plate(body, [(-0.050 + 0.020 * math.cos(t), 0.040 + 0.020 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(10))], z, 0.0012, "sticker-violet")
    plate(body, [(-0.050 + 0.008 * math.cos(t), 0.040 + 0.008 * math.sin(t)) for t in (2 * math.pi * i / 8 for i in range(8))], z + 0.0012, 0.0008, "sticker-gold")
    bolt = [(0.098, 0.180), (0.120, 0.226), (0.110, 0.224), (0.126, 0.268), (0.090, 0.208), (0.102, 0.210)]
    plate(body, bolt, z, 0.0012, "sticker-gold")
    plate(body, [(0.106, 0.360), (0.136, 0.372), (0.130, 0.408), (0.098, 0.394)], z, 0.0012, "sticker-paper")
    plate(body, [(0.108, 0.378), (0.128, 0.385), (0.126, 0.391), (0.106, 0.384)], z + 0.0012, 0.0006, "sunburst-edge")


def neck(body: Body) -> list[Point]:
    """The neck, its board with frets, and the big headstock swept to the holder's right (-x) with
    six pegs along its top side; gives where the six strings end on it."""
    rings = []
    for y, hw in ((HEEL_Y, 0.025), (0.46, 0.023), (NUT_Y, 0.020)):
        rings.append(
            [
                standing((-hw, y, BOARD_Z - 0.006)),
                standing((hw, y, BOARD_Z - 0.006)),
                standing((hw * 0.9, y, DEPTH - 0.012)),
                standing((0.0, y, DEPTH - 0.018)),
                standing((-hw * 0.9, y, DEPTH - 0.012)),
            ]
        )
    add_loft(body, rings, "jimi-neck", None, smooth=False)
    plate(body, [(-0.024, HEEL_Y + 0.02), (0.024, HEEL_Y + 0.02), (0.020, NUT_Y), (-0.020, NUT_Y)], BOARD_Z - 0.006, 0.006, "fretboard")
    # Cream bone nut at NUT_Y
    plate(body, [(-0.0205, NUT_Y - 0.003), (0.0205, NUT_Y - 0.003), (0.0205, NUT_Y + 0.003), (-0.0205, NUT_Y + 0.003)], BOARD_Z, 0.0035, "pickguard")
    fret_ys = [NUT_Y]
    for k in range(1, 15):
        fy = NUT_Y - (NUT_Y - BRIDGE_Y) * (1 - 2 ** (-k / 12))
        if fy < HEEL_Y + 0.025:
            break
        fret_ys.append(fy)
        hw = 0.020 + 0.004 * (NUT_Y - fy) / (NUT_Y - HEEL_Y)
        add_curved_tube(body, [standing((-hw, fy, BOARD_Z + 0.0005)), standing((hw, fy, BOARD_Z + 0.0005))], [0.0013, 0.0013], "chrome", None, sides=3)
    for dot_fret in (3, 5, 7, 9, 12):
        if dot_fret < len(fret_ys):
            dy = 0.5 * (fret_ys[dot_fret - 1] + fret_ys[dot_fret])
            add_ellipsoid(body, standing((0.0, dy, BOARD_Z + 0.0006)), (0.0028, 0.0028, 0.0009), "pickguard", None, u_segs=6, v_segs=2)
    head = [
        (0.020, NUT_Y), (-0.022, NUT_Y), (-0.040, NUT_Y + 0.030), (-0.048, NUT_Y + 0.090),
        (-0.040, HEAD_Y - 0.004), (-0.018, HEAD_Y), (0.002, HEAD_Y - 0.020), (0.010, NUT_Y + 0.070),
        (0.026, NUT_Y + 0.030),
    ]
    plate(body, head, BOARD_Z - 0.016, 0.012, "jimi-neck")
    ends = []
    for i in range(6):
        py = NUT_Y + 0.020 + 0.022 * i
        x0 = -0.036 - 0.003 * math.sin(math.pi * i / 5)
        add_curved_tube(body, [standing((x0, py, BOARD_Z - 0.004)), standing((x0, py, BOARD_Z + 0.006))], [0.0035, 0.0035], "chrome", None, sides=5)
        add_ellipsoid(body, standing((x0 - 0.018, py, BOARD_Z - 0.010)), (0.008, 0.004, 0.003), "chrome", None, u_segs=5, v_segs=2)
        add_curved_tube(body, [standing((x0 - 0.004, py, BOARD_Z - 0.010)), standing((x0 - 0.012, py, BOARD_Z - 0.010))], [0.002, 0.002], "chrome", None, sides=4)
        ends.append(standing((x0, py, BOARD_Z + 0.004)))
    return ends


def strings(body: Body, ends: list[Point]) -> None:
    """Six strings from the bridge up the board to the nut and on to their pegs."""
    for i, end in enumerate(ends):
        sx = 0.0125 - 0.005 * i
        nut = standing((sx * 0.8, NUT_Y, BOARD_Z + 0.002))
        add_curved_tube(
            body,
            [standing((sx, BRIDGE_Y, TOP + 0.010)), nut, end],
            [0.0011, 0.0011, 0.0011],
            "strings",
            None,
            sides=3,
            cap_start=False,
            cap_end=False,
            smooth=False,
        )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    body = Body(materials)
    body_shell(body)
    hardware(body)
    stickers(body)
    strings(body, neck(body))
    guitar = body.finish("jimi-guitar")
    low = min(v.co.z for v in guitar.data.vertices)
    if low < 0.0:
        for v in guitar.data.vertices:
            v.co.z -= low
    # The back of the body at its waist.
    anchor("anchor_grip", standing((0.0, 0.230, 0.0)), roll=ROLL)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(guitar, os.path.abspath(args.previews), 1.0, "music-shop")


if __name__ == "__main__":
    main()
