"""The key to the player's room on Gutter Lane, object/gutter-lane-key (#729): an old iron door
key on a paper tag reading GUTTER LANE, carried in the bag and the hand. A trefoil bow, a collar,
a long round shank and a chunky warded bit, in dark iron; a flyer-paper luggage tag with a red
reinforced hole, tied to the bow with string and lettered in Bebas Neue. `anchor_grip` is at the
bow, so the key hangs from the paw with its tag beside it.

    blender -b --factory-startup --python art/blender/gutter-lane-key.py -- \\
        --out frontend/public/models/objects/gutter-lane-key.glb \\
        [--previews docs/screenshots/blender/gutter-lane-key]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, lettering, pipe, prism
from lib.palette import material
from lib.props import lathe, placed, rest

# STYLE.md palette: Kerb and Label-text greys for old iron, Flyer paper for the tag, Poster red
# for its eyelet, frame-stroke ink for its lettering, UI-text cream for the string.
COLOURS = {
    "iron": "#5E5A62",  # STYLE.md Pavement: the key's dark iron
    "iron-worn": "#8E8B98",  # STYLE.md Label text: rubbed-bright iron on the bow and collar
    "tag": "#D9CDB4",  # STYLE.md Flyer paper: the luggage tag
    "eyelet": "#C8483B",  # STYLE.md Poster red: the tag's reinforced hole
    "ink": "#2A1C1A",  # STYLE.md Architecture frame stroke: the handwriting-dark lettering
    "string": "#E8E4DC",  # STYLE.md UI text cream: the tag's string
}

#: The key stands on its bit: the shank runs up from y = 0 to the bow's centre at BOW_Y.
SHANK = 0.105
BOW_Y = SHANK + 0.030
BOW_R = 0.026


def trefoil(cy: float, r: float, n: int = 18) -> list[tuple[float, float, float]]:
    """The bow's centre line: three lobes round (0, cy), its bottom lobe opening into the shank."""
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        rr = r * (1 + 0.22 * math.cos(3 * (t - math.pi / 2)))
        pts.append((rr * math.cos(t), cy + rr * math.sin(t) * 0.92, 0.0))
    return pts


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # The bow: a trefoil ring of iron, worn bright, with a boss where it meets the shank.
    pipe(body, trefoil(BOW_Y, BOW_R), 0.0052, "iron-worn", sides=6, closed=True)
    # The collar and shank, turned, with a ridge or two.
    lathe(
        body,
        [
            (0.008, 0.0),
            (0.008, 0.0050),
            (0.014, 0.0052),
            (SHANK - 0.022, 0.0050),
            (SHANK - 0.020, 0.0074),
            (SHANK - 0.015, 0.0074),
            (SHANK - 0.013, 0.0058),
            (SHANK - 0.009, 0.0058),
            (SHANK - 0.007, 0.0080),
            (SHANK - 0.002, 0.0072),
            (SHANK + 0.002, 0.0),
        ],
        "iron",
        sides=8,
    )
    lathe(body, [(SHANK - 0.020, 0.0076), (SHANK - 0.015, 0.0076)], "iron-worn", sides=8)
    # The bit: a stepped, warded plate on the bottom of the shank, sticking out to +X.
    block(body, (0.002, 0.004, -0.0028), (0.022, 0.030, 0.0028), "iron", chamfer=0.0015)
    for y0, y1, x1 in ((0.004, 0.011, 0.028), (0.016, 0.022, 0.030), (0.025, 0.030, 0.026)):
        block(body, (0.018, y0, -0.0028), (x1, y1, 0.0028), "iron", chamfer=0.0012)
    # A small round end on the shank's tip.
    lathe(body, [(0.0, 0.0), (0.0, 0.0056), (0.008, 0.0056)], "iron", sides=8)

    # The tag: a luggage tag, its square end down and its clipped end up, hanging to the key's
    # left and a little in front, tied to the bow's left lobe.
    tag_turn = placed(turn=(0, 0, 14), move=(-0.050, 0.068, 0.012))
    half_w, half_h, clip = 0.025, 0.044, 0.011
    outline = [
        (-half_w, -half_h),
        (half_w, -half_h),
        (half_w, half_h - clip),
        (half_w - clip, half_h),
        (-half_w + clip, half_h),
        (-half_w, half_h - clip),
    ]
    prism(body, outline, -0.0010, 0.0010, "tag", place=tag_turn, bevel=0.0006)
    hole_y = half_h - 0.010
    pipe(
        body,
        [(0.0045 * math.cos(t), hole_y + 0.0045 * math.sin(t), 0.0012) for t in (2 * math.pi * k / 8 for k in range(8))],
        0.0016,
        "eyelet",
        place=tag_turn,
        sides=4,
        closed=True,
    )
    lettering(body, "GUTTER", "ink", 0.0115, place=_on(tag_turn, 0.0, 0.004), spacing=1.0)
    lettering(body, "LANE", "ink", 0.0115, place=_on(tag_turn, 0.0, -0.013), spacing=1.1)
    block(body, (-0.014, -0.0255, 0.0008), (0.014, -0.0240, 0.0014), "ink", chamfer=0.0003, place=tag_turn)
    # The string: from the tag's hole up through the bow's left lobe and back, a loose loop.
    hole = tag_turn((0.0, hole_y, 0.0))
    lobe = (-BOW_R * 1.12, BOW_Y + 0.002, 0.0)
    pipe(
        body,
        [
            (hole[0] + 0.002, hole[1] + 0.003, hole[2] + 0.002),
            ((hole[0] + lobe[0]) / 2 + 0.006, (hole[1] + lobe[1]) / 2, 0.006),
            (lobe[0] + 0.004, lobe[1] + 0.004, 0.004),
            (lobe[0] - 0.002, lobe[1] + 0.006, -0.002),
            (lobe[0] - 0.006, lobe[1] - 0.002, -0.004),
            ((hole[0] + lobe[0]) / 2 - 0.004, (hole[1] + lobe[1]) / 2, 0.002),
            (hole[0] - 0.002, hole[1] + 0.002, hole[2] - 0.002),
        ],
        0.0012,
        "string",
        sides=4,
    )
    return body


def _on(tag_turn, x: float, y: float):
    """The placement of lettering on the tag's front at (x, y) of the tag."""

    def place(p):
        return tag_turn((p[0] + x, p[1] + y, p[2] + 0.0011))

    return place


def main() -> None:
    args = arguments("Build the Gutter Lane key on its paper tag (object/gutter-lane-key).")
    empty_scene()
    obj = build().finish("gutter-lane-key")
    shift = rest(obj)
    # The paw holds the key by its bow, its axes the holder's: the key hangs down in front.
    grip = gltf(blender((0.0, BOW_Y + 0.010, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.19)


if __name__ == "__main__":
    main()
