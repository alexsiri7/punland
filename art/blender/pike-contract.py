"""Colonel Pike's contract, object/pike-contract (#729): carried in the bag and the hand, to sign
and hand back or to tear up. A roll of cream paper with the sheet let down from it, CONTRACT in
Bebas Neue over lines of small print, a scaly fish's signature with a flourish on the dotted line,
and a gold seal with red ribbon tails; the sheet's foot curls back up. `anchor_grip` is on the
roll, so the paw holds it up like a proclamation with the sheet hanging in front.

    blender -b --factory-startup --python art/blender/pike-contract.py -- \\
        --out frontend/public/models/objects/pike-contract.glb \\
        [--previews docs/screenshots/blender/pike-contract]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, lettering, pipe, prism
from lib.palette import material
from lib.props import lathe, placed, rest

# STYLE.md palette: UI-text cream paper, Flyer paper for its rolled edges, Sign gold and Lamp amber
# for the seal, Poster red ribbon, the frame-stroke ink and Spray teal for the fish's ink.
COLOURS = {
    "paper": "#E8E4DC",  # STYLE.md UI text: cream paper
    "paper-edge": "#D9CDB4",  # STYLE.md Flyer paper: the roll's spiral ends and the curl
    "ink": "#2A1C1A",  # STYLE.md Architecture frame stroke: print and the flourish
    "fish-ink": "#3E6F69",  # online.py teal-dark: the fishy signature
    "seal": "#E3C58A",  # STYLE.md Sign gold: the seal
    "seal-rim": "#C99A54",  # STYLE.md Lamp amber: the seal's raised ring and crest
    "ribbon": "#C8483B",  # STYLE.md Poster red: the seal's ribbon tails
}

#: The roll's half length and radius, and its centre's height: the sheet hangs from it to y = 0.
HALF = 0.105
ROLL_R = 0.018
ROLL_Y = 0.200
#: The sheet's half width (a little in from the roll's ends) and thickness.
SHEET = 0.090
THICK = 0.0016
#: The sheet hangs this far in front of the roll's axis, from its front.
FRONT = ROLL_R * 0.85


def sheet_z(y: float) -> float:
    """How far forward the hanging sheet is at height `y`: straight down from the roll's front,
    bellying a little forward towards its foot."""
    t = max(0.0, min(1.0, (ROLL_Y - y) / ROLL_Y))
    return FRONT + 0.010 * math.sin(t * math.pi * 0.9)


def on_sheet(x: float, y: float, lift: float = 0.0008):
    """A placement onto the sheet's front at (x, y), raised `lift`."""

    def place(p):
        yy = y + p[1]
        return (x + p[0], yy, sheet_z(yy) + THICK + lift + p[2])

    return place


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    along_x = placed(turn=(0, 0, -90), move=(0.0, ROLL_Y, 0.0))
    # The roll: a cream cylinder, its ends in the paper's spiral edge, bevelled.
    lathe(
        body,
        [(-HALF, 0.0), (-HALF, ROLL_R - 0.003), (-HALF + 0.003, ROLL_R), (HALF - 0.003, ROLL_R), (HALF, ROLL_R - 0.003), (HALF, 0.0)],
        "paper",
        place=along_x,
        sides=10,
    )
    for sx in (-1, 1):
        spiral = [
            (sx * (HALF + 0.0006), ROLL_Y + r * math.sin(t), r * math.cos(t))
            for k in range(14)
            for t, r in [(2 * math.pi * k / 7, 0.004 + 0.0105 * k / 13)]
        ]
        pipe(body, spiral, 0.0009, "paper-edge", sides=3)
    # The sheet: let down from the front of the roll, a thin slab in strips that follow its belly.
    rows = [ROLL_Y - 0.004 - (ROLL_Y - 0.020) * k / 6 for k in range(7)]
    for top, bottom in zip(rows, rows[1:]):
        pts = []
        for y in (top, bottom):
            for x in (-SHEET, SHEET):
                pts += [(x, y, sheet_z(y)), (x, y, sheet_z(y) + THICK)]
        body.hull(pts, "paper")
    # The foot curls back up under itself.
    foot_y = rows[-1]
    curl = placed(turn=(0, 0, -90), move=(0.0, foot_y - 0.009, sheet_z(foot_y) - 0.004))
    lathe(body, [(-SHEET, 0.0), (-SHEET, 0.0095), (SHEET, 0.0095), (SHEET, 0.0)], "paper", place=curl, sides=8)
    for sx in (-1, 1):
        spiral = [
            (sx * (SHEET + 0.0006), foot_y - 0.009 + r * math.sin(t), sheet_z(foot_y) - 0.004 + r * math.cos(t))
            for k in range(10)
            for t, r in [(2 * math.pi * k / 6, 0.002 + 0.0068 * k / 9)]
        ]
        pipe(body, spiral, 0.0007, "paper-edge", sides=3)

    # The heading, a rule under it, and lines of small print.
    lettering(body, "CONTRACT", "ink", 0.020, place=on_sheet(0.0, ROLL_Y - 0.036), spacing=1.25)
    block(body, (-0.062, -0.0008, 0.0), (0.062, 0.0008, 0.0006), "ink", chamfer=0.0002, place=on_sheet(0.0, ROLL_Y - 0.054))
    for k, (x0, x1) in enumerate(((-0.072, 0.070), (-0.072, 0.064), (-0.072, 0.072), (-0.072, 0.040), (-0.072, 0.068), (-0.072, 0.030))):
        y = ROLL_Y - 0.068 - 0.0115 * k
        block(body, (x0, -0.0011, 0.0), (x1, 0.0011, 0.0006), "paper-edge" if k % 3 == 2 else "ink", chamfer=0.0003, place=on_sheet(0.0, y))
    # The signature line, dotted, on the left.
    sig_y = ROLL_Y - 0.150
    for k in range(9):
        x = -0.074 + 0.0085 * k
        block(body, (x, -0.0008, 0.0), (x + 0.005, 0.0008, 0.0006), "ink", chamfer=0.0002, place=on_sheet(0.0, sig_y))
    # The fishy signature over it: a pike, long and lean, with a tail, a fin and an eye, and a
    # flourish trailing off from its tail.
    fish = on_sheet(-0.040, sig_y + 0.010, 0.0012)
    prism(
        body,
        [(-0.022, 0.0), (-0.012, 0.0055), (0.010, 0.0060), (0.020, 0.0020), (0.022, -0.0005), (0.012, -0.0050), (-0.012, -0.0045)],
        0.0,
        0.0012,
        "fish-ink",
        place=fish,
    )
    flat(body, [(-0.020, 0.0), (-0.032, 0.0085), (-0.029, 0.0), (-0.032, -0.0085)], 0.0, 0.0012, "fish-ink", place=fish)
    flat(body, [(-0.004, 0.0055), (0.004, 0.0105), (0.006, 0.0058)], 0.0, 0.0012, "fish-ink", place=fish)
    prism(body, [(0.013, 0.0012), (0.016, 0.0012), (0.016, 0.0030), (0.013, 0.0030)], 0.0, 0.0018, "paper", place=fish)
    pipe(
        body,
        [fish((x, y, 0.0004)) for x, y in ((-0.030, -0.006), (-0.022, -0.012), (-0.008, -0.010), (0.004, -0.014), (0.020, -0.011), (0.034, -0.016))],
        0.0010,
        "ink",
        sides=3,
    )
    # The seal on the right: a scalloped gold rosette, a raised rim and crest, and two ribbon
    # tails hanging from under it.
    seal_place = on_sheet(0.052, sig_y + 0.004, 0.0)
    for tail, (dx, angle) in enumerate(((-0.008, -16), (0.008, 14))):
        rp = placed(turn=(0, 0, angle), move=(dx * 0.6, -0.008, 0.0))
        flat(
            body,
            [(-0.0055, 0.0), (0.0055, 0.0), (0.0055, -0.030), (0.0, -0.025), (-0.0055, -0.030)],
            0.0004,
            0.0016 + 0.0003 * tail,
            "ribbon",
            place=lambda p, rp=rp: seal_place(rp(p)),
        )
    star = []
    for k in range(24):
        a = 2 * math.pi * k / 24
        r = 0.0165 if k % 2 == 0 else 0.0148
        star.append((r * math.cos(a), r * math.sin(a)))
    prism(body, star, 0.0016, 0.0042, "seal", place=seal_place, bevel=0.0008)
    ring = [(0.0105 * math.cos(t), 0.0105 * math.sin(t), 0.0046) for t in (2 * math.pi * k / 12 for k in range(12))]
    pipe(body, [seal_place(p) for p in ring], 0.0011, "seal-rim", sides=4, closed=True)
    # A little crown-and-fish crest in the seal's middle.
    prism(body, [(-0.005, -0.004), (0.005, -0.004), (0.006, 0.002), (0.003, 0.0), (0.0, 0.005), (-0.003, 0.0), (-0.006, 0.002)],
          0.0040, 0.0054, "seal-rim", place=seal_place)
    return body


def main() -> None:
    args = arguments("Build Colonel Pike's contract (object/pike-contract).")
    empty_scene()
    obj = build().finish("pike-contract")
    shift = rest(obj)
    # The paw holds the roll a little left of its middle.
    grip = gltf(blender((-0.030, ROLL_Y, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.25)


if __name__ == "__main__":
    main()
