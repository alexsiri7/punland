"""The electric guitar, object/electric-guitar: Bark Anthony's guitar, the one the dog plays on the
Holding Pen's stage. A solid offset double-cutaway body in poster red with a cream pickguard, two
ink pickups, a chrome bridge and knobs, a pale wood neck with a dark fretboard and a six-a-side
headstock, and six steel strings: flat planes in the STYLE.md palette, like the cat's guitar
(art/blender/guitar.py) beside it.

    blender -b --factory-startup --python art/blender/electric-guitar.py -- \\
        --out frontend/public/models/objects/electric-guitar.glb \\
        [--previews docs/screenshots/blender/electric-guitar]

Built from scratch every run. Points are in glTF axes, metres: +Y up, the top facing +Z, resting
on the bottom of its body with the base centred at the origin. Its `anchor_grip` is where the back
of the body meets the dog's belly as he plays it, turned so the neck rises up to his left
(docs/ARCHITECTURE.md section 8, "Holding").
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

#: The protagonist's script, for its loft and tube helpers: importing it builds nothing.
_spec = importlib.util.spec_from_file_location("protagonist", os.path.join(os.path.dirname(os.path.abspath(__file__)), "protagonist.py"))
_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helpers)
add_loft, add_curved_tube, add_ellipsoid = _helpers.add_loft, _helpers.add_curved_tube, _helpers.add_ellipsoid

# Palette strictly from docs/design/STYLE.md.
COLOURS = {
    "electric-body": "#C8483B",  # STYLE.md Poster red: the body's top and back
    "electric-edge": "#A23A30",  # Poster red, a step deeper: the body's sides
    "pickguard": "#D9CDB4",  # STYLE.md Flyer paper: cream pickguard
    "pickups": "#16161A",  # STYLE.md Ink: pickup covers and knobs' skirts
    "chrome": "#CFC9BE",  # STYLE.md Inventory icon stroke: bridge, pole pieces, pegs, frets
    "electric-neck": "#C99A54",  # STYLE.md Lamp amber: pale maple neck and headstock
    "fretboard": "#3A2E26",  # STYLE.md Architecture ink: dark rosewood fretboard
    "strings": "#E2DDD2",  # STYLE.md High-tops: steel strings
}

#: The body: its outline round the front (x, y), from the bottom middle anticlockwise seen from
#: the front, the treble horn (to his right, -x) the shorter; its depth.
OUTLINE = [
    (0.000, 0.000),
    (0.075, 0.008),
    (0.128, 0.046),
    (0.146, 0.105),
    (0.128, 0.165),
    (0.114, 0.200),
    (0.128, 0.250),
    (0.132, 0.300),
    (0.114, 0.352),
    (0.086, 0.364),
    (0.066, 0.330),
    (0.042, 0.292),
    (0.000, 0.288),
    (-0.042, 0.290),
    (-0.064, 0.318),
    (-0.090, 0.338),
    (-0.116, 0.318),
    (-0.120, 0.262),
    (-0.106, 0.205),
    (-0.120, 0.160),
    (-0.142, 0.100),
    (-0.128, 0.044),
    (-0.075, 0.008),
]
#: The outline is drawn at 1:1.15, so the body reads well against the long neck.
SIZE = 1.15
OUTLINE = [(x * SIZE, y * SIZE) for x, y in OUTLINE]
#: The body's middle, which its caps fan out from.
MIDDLE = (0.0, 0.195)
DEPTH = 0.042
#: The neck: from its heel on the body up to the nut, then the headstock.
HEEL_Y, NUT_Y, HEAD_Y = 0.300, 0.760, 0.870
#: The fretboard's face, over the body's top.
BOARD_Z = DEPTH + 0.014
#: Where the strings start, on the bridge.
BRIDGE_Y = 0.095
#: How far the neck leans off upright as he plays it, towards his left.
ROLL = 60.0


def standing(p: Point) -> Point:
    """A point of the guitar's own frame (its back at z = 0), standing on its base at the origin."""
    x, y, z = p
    return (x, y, z - DEPTH / 2)


def scaled(outline, s: float, centre=MIDDLE) -> list[tuple[float, float]]:
    cx, cy = centre
    return [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in outline]


def body_shell(body: Body) -> None:
    """The solid body: a bevelled slab, red top and back with deeper red sides."""
    rings = [
        [standing((x, y, 0.000)) for x, y in scaled(OUTLINE, 0.95)],
        [standing((x, y, 0.006)) for x, y in OUTLINE],
        [standing((x, y, DEPTH - 0.006)) for x, y in OUTLINE],
        [standing((x, y, DEPTH)) for x, y in scaled(OUTLINE, 0.95)],
    ]
    add_loft(
        body,
        rings,
        "electric-edge",
        None,
        pole_start=standing((*MIDDLE, -0.001)),
        pole_end=standing((*MIDDLE, DEPTH + 0.001)),
        smooth=False,
        row_parts={-1: "electric-body", 0: "electric-body", 2: "electric-body", 3: "electric-body"},
    )


def plate(body: Body, outline, z: float, thick: float, part: str) -> None:
    """A flat part over the outline (x, y) on the body's top, `thick` proud of it."""
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    rings = [[standing((x, y, z)) for x, y in outline], [standing((x, y, z + thick)) for x, y in outline]]
    add_loft(body, rings, part, None, pole_start=standing((cx, cy, z)), pole_end=standing((cx, cy, z + thick)), smooth=False)


def hardware(body: Body) -> None:
    """Pickguard, two pickups with pole pieces, the bridge, the knobs and the jack."""
    plate(
        body,
        [(x * SIZE, y * SIZE) for x, y in ((-0.050, 0.290), (0.040, 0.290), (0.070, 0.250), (0.085, 0.180), (0.070, 0.120), (0.020, 0.080), (-0.030, 0.105), (-0.060, 0.150), (-0.075, 0.230))],
        DEPTH,
        0.003,
        "pickguard",
    )
    for py in (0.172, 0.270):
        plate(body, [(-0.036, py - 0.011), (0.036, py - 0.011), (0.036, py + 0.011), (-0.036, py + 0.011)], DEPTH + 0.003, 0.008, "pickups")
        for i in range(6):
            add_ellipsoid(body, standing((-0.025 + 0.010 * i, py, DEPTH + 0.0115)), (0.0028, 0.0028, 0.0015), "chrome", None, u_segs=5, v_segs=2)
    plate(body, [(-0.034, BRIDGE_Y - 0.012), (0.034, BRIDGE_Y - 0.012), (0.034, BRIDGE_Y + 0.012), (-0.034, BRIDGE_Y + 0.012)], DEPTH, 0.010, "chrome")
    # Six individual bridge saddle bars
    for i in range(6):
        sx = -0.0125 + 0.005 * i
        plate(body, [(sx - 0.0018, BRIDGE_Y - 0.004), (sx + 0.0018, BRIDGE_Y - 0.004), (sx + 0.0018, BRIDGE_Y + 0.005), (sx - 0.0018, BRIDGE_Y + 0.005)], DEPTH + 0.010, 0.003, "strings")
    # 3-way chrome/cream toggle selector switch on the upper treble bout
    add_curved_tube(body, [standing((-0.095, 0.305, DEPTH)), standing((-0.095, 0.305, DEPTH + 0.006))], [0.0085, 0.0075], "chrome", None, sides=8, cap_start=False)
    add_curved_tube(body, [standing((-0.095, 0.305, DEPTH + 0.005)), standing((-0.092, 0.312, DEPTH + 0.017))], [0.0025, 0.0042], "pickguard", None, sides=6)
    for kx, ky in ((0.104, 0.126), (0.115, 0.080), (0.078, 0.058)):
        add_curved_tube(body, [standing((kx, ky, DEPTH)), standing((kx, ky, DEPTH + 0.014))], [0.011, 0.010], "pickups", None, sides=8, cap_start=False)
        add_ellipsoid(body, standing((kx, ky, DEPTH + 0.015)), (0.009, 0.009, 0.003), "chrome", None, u_segs=8, v_segs=2)
    add_curved_tube(body, [standing((0.127, 0.035, DEPTH * 0.5)), standing((0.136, 0.025, DEPTH * 0.5))], [0.007, 0.007], "chrome", None, sides=6)
    # Chrome strap buttons on the upper horn tip and bottom bout
    add_curved_tube(body, [standing((0.100, 0.415, DEPTH * 0.5)), standing((0.105, 0.428, DEPTH * 0.5))], [0.004, 0.0065], "chrome", None, sides=6)
    add_curved_tube(body, [standing((0.0, 0.002, DEPTH * 0.5)), standing((0.0, -0.006, DEPTH * 0.5))], [0.004, 0.0065], "chrome", None, sides=6)


def neck(body: Body) -> list[Point]:
    """The neck, its fretboard with frets and dots, and the headstock with six pegs on its top
    side; gives where the six strings end on the headstock."""
    rings = []
    for y, hw in ((HEEL_Y, 0.024), (0.45, 0.022), (NUT_Y, 0.019)):
        rings.append(
            [
                standing((-hw, y, BOARD_Z - 0.006)),
                standing((hw, y, BOARD_Z - 0.006)),
                standing((hw * 0.9, y, DEPTH - 0.012)),
                standing((0.0, y, DEPTH - 0.018)),
                standing((-hw * 0.9, y, DEPTH - 0.012)),
            ]
        )
    add_loft(body, rings, "electric-neck", None, smooth=False)
    board = [(HEEL_Y + 0.02, 0.023), (NUT_Y, 0.019)]
    plate(body, [(-board[0][1], board[0][0]), (board[0][1], board[0][0]), (board[1][1], board[1][0]), (-board[1][1], board[1][0])], BOARD_Z - 0.006, 0.006, "fretboard")
    # Cream bone nut at NUT_Y
    plate(body, [(-0.0195, NUT_Y - 0.003), (0.0195, NUT_Y - 0.003), (0.0195, NUT_Y + 0.003), (-0.0195, NUT_Y + 0.003)], BOARD_Z, 0.0035, "pickguard")
    fret_ys = [NUT_Y]
    for k in range(1, 14):
        fy = NUT_Y - (NUT_Y - BRIDGE_Y) * (1 - 2 ** (-k / 12))
        if fy < HEEL_Y + 0.025:
            break
        fret_ys.append(fy)
        hw = 0.019 + 0.004 * (NUT_Y - fy) / (NUT_Y - HEEL_Y)
        add_curved_tube(body, [standing((-hw, fy, BOARD_Z + 0.0005)), standing((hw, fy, BOARD_Z + 0.0005))], [0.0013, 0.0013], "chrome", None, sides=3)
    for dot_fret in (3, 5, 7, 9, 12):
        if dot_fret < len(fret_ys):
            dy = 0.5 * (fret_ys[dot_fret - 1] + fret_ys[dot_fret])
            add_ellipsoid(body, standing((0.0, dy, BOARD_Z + 0.0006)), (0.0028, 0.0028, 0.0009), "pickguard", None, u_segs=6, v_segs=2)
    # The headstock: a six-a-side blade swept to his left (+x), angled back a little.
    head = [(-0.018, NUT_Y), (0.020, NUT_Y), (0.038, NUT_Y + 0.030), (0.040, HEAD_Y - 0.010), (0.022, HEAD_Y), (-0.006, HEAD_Y - 0.004), (-0.020, NUT_Y + 0.040)]
    plate(body, head, BOARD_Z - 0.016, 0.012, "electric-neck")
    ends = []
    for i in range(6):
        py = NUT_Y + 0.016 + 0.014 * i
        post_x = 0.026 - 0.002 * i
        add_curved_tube(body, [standing((post_x, py, BOARD_Z - 0.004)), standing((post_x, py, BOARD_Z + 0.005))], [0.0028, 0.0026], "chrome", None, sides=5)
        add_curved_tube(body, [standing((0.036, py, BOARD_Z - 0.010)), standing((0.056, py, BOARD_Z - 0.010))], [0.0025, 0.0025], "chrome", None, sides=4)
        add_ellipsoid(body, standing((0.060, py, BOARD_Z - 0.010)), (0.006, 0.004, 0.003), "chrome", None, u_segs=5, v_segs=2)
        ends.append(standing((post_x, py, BOARD_Z + 0.003)))
    return ends


def strings(body: Body, ends: list[Point]) -> None:
    """Six strings from the bridge up the fretboard to the nut and on to their pegs."""
    for i, end in enumerate(ends):
        sx = -0.0125 + 0.005 * i
        nut = standing((sx * 0.8, NUT_Y, BOARD_Z + 0.002))
        add_curved_tube(
            body,
            [standing((sx, BRIDGE_Y, DEPTH + 0.011)), nut, end],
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
    strings(body, neck(body))
    guitar = body.finish("electric-guitar")
    low = min(v.co.z for v in guitar.data.vertices)
    if low < 0.0:
        for v in guitar.data.vertices:
            v.co.z -= low
    # The back of the body at its waist.
    anchor("anchor_grip", standing((0.0, 0.205, 0.0)), roll=ROLL)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(guitar, os.path.abspath(args.previews), 0.95, "holding-pen")


main()
