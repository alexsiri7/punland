"""A block of butter in a half-open paper wrapper, object/butter (#729): the butter for Gordon's
omelette, carried in the bag and the hand. A bevelled pale-yellow block; its left half still in
its cream greaseproof wrapper with a poster-red band and BUTTER in Bebas Neue, the right half bare,
the wrapper's top flap peeled back and standing up and its sides splayed under the bare end.
`anchor_grip` sits under the block's middle, so the paw holds it from below.

    blender -b --factory-startup --python art/blender/butter.py -- \\
        --out frontend/public/models/objects/butter.glb \\
        [--previews docs/screenshots/blender/butter]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, lettering
from lib.palette import material
from lib.props import placed, rest

# butter-dish.py's butter tones; STYLE.md UI-text cream for the paper, Poster red for its band.
COLOURS = {
    "butter": "#F2DC86",  # butter-dish.py: pale yellow butter
    "butter-cut": "#F7E7A4",  # butter-dish.py: the bare, cut end
    "wrapper": "#E8E4DC",  # STYLE.md UI text cream: greaseproof paper
    "wrapper-fold": "#D9CDB4",  # STYLE.md Flyer paper: the paper's inside and its folds
    "band": "#C8483B",  # STYLE.md Poster red: the printed band
    "print": "#E3C58A",  # STYLE.md Sign gold: the band's lettering and pin-stripes
}

#: The block, half-sizes (drawn a little larger than a 250 g block so it reads in the paw).
HX, HY, HZ = 0.060, 0.026, 0.034
#: Where the wrapper stops: it covers x from -HX to here.
EDGE = 0.004
#: The paper's thickness off the butter.
PAPER = 0.0022
GRIP = (0.0, 0.0, 0.0)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # The butter, its bare end a touch paler where it was cut.
    block(body, (-HX, 0.0, -HZ), (HX, 2 * HY, HZ), "butter", chamfer=0.006)
    block(body, (HX - 0.002, 0.005, -HZ + 0.005), (HX + 0.0008, 2 * HY - 0.005, HZ - 0.005), "butter-cut", chamfer=0.0015)
    # The wrapped half: the paper round the left of the block, a little proud of it.
    w0, w1 = -HX - PAPER, EDGE
    block(body, (w0, -PAPER, -HZ - PAPER), (w1, 2 * HY + PAPER, HZ + PAPER), "wrapper", chamfer=0.005)
    # The end fold on the left: the paper's folded triangle flaps.
    flat(
        body,
        [(-HZ, 0.004), (HZ, 0.004), (0.0, HY * 1.1)],
        w0 - 0.0012,
        w0 + 0.0004,
        "wrapper-fold",
        place=placed(turn=(0, 90, 0)),
    )
    # The printed band round the wrapped half, with gold pin-stripes and the lettering.
    b0, b1 = -0.057, -0.001
    block(body, (b0, -PAPER - 0.0006, -HZ - PAPER - 0.0006), (b1, 2 * HY + PAPER + 0.0006, HZ + PAPER + 0.0006), "band", chamfer=0.004)
    for x in (b0 - 0.003, b1 + 0.003):
        block(body, (x - 0.0011, -PAPER - 0.0004, -HZ - PAPER - 0.0004), (x + 0.0011, 2 * HY + PAPER + 0.0004, HZ + PAPER + 0.0004), "print", chamfer=0.001)
    lettering(
        body,
        "BUTTER",
        "print",
        0.0105,
        place=placed(move=((b0 + b1) / 2, HY, HZ + PAPER + 0.0008)),
        spacing=1.0,
    )
    lettering(
        body,
        "BUTTER",
        "print",
        0.0095,
        place=placed(turn=(-90, 0, 0), move=((b0 + b1) / 2, 2 * HY + PAPER + 0.0008, 0.0)),
        spacing=1.0,
    )
    # Under the bare end the paper runs on, its sides splayed open like a boat.
    bare = HX + 0.010
    block(body, (EDGE - 0.002, -PAPER, -HZ - PAPER), (bare, -0.0002, HZ + PAPER), "wrapper", chamfer=0.0012)
    for sz in (-1, 1):
        z_in = sz * (HZ + PAPER)
        z_out = sz * (HZ + 0.007)
        side = [(EDGE, z_in, -PAPER), (bare, z_in, -PAPER), (bare, z_out, 0.009), (EDGE, z_out * 0.6 + z_in * 0.4, 0.012)]
        body.hull(
            [(x, y, z) for x, z, y in side] + [(x, y + 0.0014, z) for x, z, y in side],
            "wrapper",
        )
    # The top flap, peeled back from the wrapper's edge and standing up over the wrapped half.
    hinge_y = 2 * HY + PAPER
    flap = [(0.0, -HZ - PAPER), (0.0, HZ + PAPER), (0.046, HZ - 0.004), (0.050, -HZ + 0.006)]
    lift = placed(turn=(0, 0, 118), move=(EDGE, hinge_y, 0.0))
    points = []
    for along, z in flap:
        points += [lift((along, 0.0, z)), lift((along, 0.0016, z))]
    body.hull(points, "wrapper")
    # A crease where the flap bends back.
    block(body, (EDGE - 0.002, hinge_y - 0.001, -HZ - PAPER), (EDGE + 0.0015, hinge_y + 0.0022, HZ + PAPER), "wrapper-fold", chamfer=0.0008)
    return body


def main() -> None:
    args = arguments("Build the block of butter in its half-open wrapper (object/butter).")
    empty_scene()
    obj = build().finish("butter")
    shift = rest(obj)
    grip = gltf(blender(GRIP) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.13)


if __name__ == "__main__":
    main()
