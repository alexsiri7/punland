"""The amp manual, object/amp-manual: the music shop's copy of "AMPLIFIERS: THE MANUAL", a fat
four-hundred-page paperback that lies on top of the shop's combo amp. A deep-blue cover with
chamfered boards and a rounded spine, a poster-red title band with gold lettering bars, a speaker
cone printed on the cover, the shop's cream SHOP COPY. DO NOT REMOVE. sticker stuck on askew, a
cream page block with page lines on its edges, and three coloured sticky tabs poking out of the
fore-edge where someone marked the wiring pages, with `anchor_grip`.

    blender -b --factory-startup --python art/blender/amp-manual.py -- \\
        --out frontend/public/models/objects/amp-manual.glb \\
        [--previews docs/screenshots/blender/amp-manual]

Built from scratch every run, glTF axes (+Y up, +Z front, the spine on -X), lying flat, origin at
base centre (y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

from lib.build import Body, anchor, blender, gltf, ring
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed, plate, rest

# STYLE.md indie-dusk palette.
COLOURS = {
    "cover": "#2F3B57",        # Deep dusk blue cover boards and spine
    "cover-edge": "#25304A",   # The boards' worn edges and the spine's bands
    "band": "#C8483B",         # STYLE.md Poster red: title band
    "gold": "#E3C58A",         # STYLE.md Sign gold: title lettering bars
    "pages": "#EBE2CE",        # Warm cream page block
    "page-line": "#CFC2A8",    # Page lines on the edges
    "sticker": "#D9CDB4",      # STYLE.md Flyer paper: the SHOP COPY sticker
    "ink": "#2A1C1A",          # STYLE.md Ink: speaker cone, sticker print
    "grille": "#8E8B98",       # STYLE.md Label text: the printed speaker's rim
    "tab-a": "#E8B566",        # STYLE.md Window glow: sticky tab
    "tab-b": "#8A7FA8",        # STYLE.md Poster violet: sticky tab
    "tab-c": "#6FA39A",        # Teal sticky tab
}

#: Half width (x, spine to fore-edge), half depth (z) and the boards' thickness.
W, D = 0.105, 0.140
BOARD = 0.006
#: The page block's height between the boards.
PAGES = 0.034
#: Top of the top board.
TOP = BOARD * 2 + PAGES
#: The whole book is built at this size and then scaled by SCALE.
SCALE = 0.72


def board(body: Body, y0: float) -> None:
    """A cover board with chamfered corners and softly bevelled edges, from y0 up BOARD."""
    bevel = 0.0016
    lo = ring((0.0, y0, 0.0), W - bevel, D - bevel, chamfer=0.04)
    mid_lo = ring((0.0, y0 + bevel, 0.0), W, D, chamfer=0.04)
    mid_hi = ring((0.0, y0 + BOARD - bevel, 0.0), W, D, chamfer=0.04)
    hi = ring((0.0, y0 + BOARD, 0.0), W - bevel, D - bevel, chamfer=0.04)
    body.hull(lo + mid_lo + mid_hi + hi, "cover")


def book(body: Body) -> None:
    """Boards, spine and the page block with its page lines."""
    board(body, 0.0)
    board(body, BOARD + PAGES)
    # Page block, set in from the head, tail and fore-edge, flush with the spine side.
    inset = 0.004
    box(body, (-W + 0.006, BOARD - 0.0005, -D + inset), (W - inset, BOARD + PAGES + 0.0005, D - inset), "pages")
    # Page lines round the fore-edge, head and tail.
    for k in range(1, 7):
        y = BOARD + PAGES * k / 7
        box(body, (W - inset - 0.0004, y - 0.0005, -D + inset + 0.002), (W - inset + 0.0004, y + 0.0005, D - inset - 0.002), "page-line")
        for zs in (-1, 1):
            z = zs * (D - inset)
            box(body, (-W + 0.012, y - 0.0005, z - 0.0004), (W - inset - 0.002, y + 0.0005, z + 0.0004), "page-line")
    # Rounded spine wrapping the page block on -X, from board to board, with raised bands.
    spine_x, spine_r = -W + 0.010, TOP / 2

    def half_drum(z0: float, z1: float, r: float, part: str) -> None:
        angles = [math.radians(90 + 180 * k / 10) for k in range(11)]
        body.hull(
            [(spine_x + r * math.cos(a), TOP / 2 + r * math.sin(a), z) for z in (z0, z1) for a in angles],
            part,
        )

    half_drum(-D + 0.001, D - 0.001, spine_r, "cover")
    for z in (-D + 0.025, D - 0.025):
        half_drum(z - 0.0025, z + 0.0025, spine_r + 0.0014, "cover-edge")


def cover(body: Body) -> None:
    """The printed cover: red title band with gold lettering, a speaker cone and the sticker."""
    y = TOP
    # Title band across the head of the cover, gold rules either side.
    plate(body, [(-W + 0.016, -D + 0.020), (W - 0.010, -D + 0.020), (W - 0.010, -D + 0.072), (-W + 0.016, -D + 0.072)], "band", lift=y, thick=0.0006)
    for z in (-D + 0.016, -D + 0.076):
        plate(body, [(-W + 0.016, z - 0.0015), (W - 0.010, z - 0.0015), (W - 0.010, z + 0.0015), (-W + 0.016, z + 0.0015)], "gold", lift=y, thick=0.0006)
    # "AMPLIFIERS" as a row of gold letter blocks, "THE MANUAL" smaller under it.
    x = -W + 0.024
    for width in (0.012, 0.010, 0.010, 0.006, 0.010, 0.006, 0.010, 0.010, 0.010, 0.010):
        plate(body, [(x, -D + 0.030), (x + width, -D + 0.030), (x + width, -D + 0.054), (x, -D + 0.054)], "gold", lift=y + 0.0006, thick=0.0005)
        x += width + 0.0045
    x = -W + 0.050
    for width in (0.016, 0.004, 0.024):
        plate(body, [(x, -D + 0.059), (x + width, -D + 0.059), (x + width, -D + 0.066), (x, -D + 0.066)], "gold", lift=y + 0.0006, thick=0.0005)
        x += width + 0.008
    # A printed speaker: grille rim, cone and dust cap, in the middle of the cover.
    cx, cz = 0.004, 0.022
    for radius, part, lift in ((0.050, "grille", 0.0002), (0.043, "ink", 0.0006), (0.030, "cover-edge", 0.0010), (0.012, "grille", 0.0014)):
        outline = [(cx + radius * math.cos(t), cz + radius * math.sin(t)) for t in (2 * math.pi * k / 20 for k in range(20))]
        plate(body, outline, part, lift=y + lift, thick=0.0004)
    # Four screws round the speaker.
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        px, pz = cx + sx * 0.040, cz + sz * 0.040
        outline = [(px + 0.004 * math.cos(t), pz + 0.004 * math.sin(t)) for t in (2 * math.pi * k / 8 for k in range(8))]
        plate(body, outline, "gold", lift=y + 0.0002, thick=0.0006)
    # The SHOP COPY sticker, stuck on askew by the bottom corner, with two lines of red print.
    s = placed((0, -9, 0), (0.052, 0.0, D - 0.032))
    plate(body, [(-0.036, -0.016), (0.036, -0.016), (0.036, 0.016), (-0.036, 0.016)], "sticker", place=s, lift=y + 0.0004, thick=0.0006)
    plate(body, [(-0.030, -0.011), (0.030, -0.011), (0.030, -0.002), (-0.030, -0.002)], "band", place=s, lift=y + 0.0010, thick=0.0003)
    plate(body, [(-0.024, 0.003), (0.024, 0.003), (0.024, 0.009), (-0.024, 0.009)], "ink", place=s, lift=y + 0.0010, thick=0.0003)


def tabs(body: Body) -> None:
    """Three sticky tabs poking out of the fore-edge at the wiring pages."""
    for z, yk, part in ((-0.070, 0.30, "tab-a"), (-0.010, 0.55, "tab-b"), (0.055, 0.78, "tab-c")):
        y = BOARD + PAGES * yk
        box(body, (W - 0.030, y - 0.0005, z - 0.011), (W + 0.012, y + 0.0005, z + 0.011), part)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    book(body)
    cover(body)
    tabs(body)
    return body


def main() -> None:
    args = arguments("Build the amp manual prop (object/amp-manual).")
    empty_scene()
    obj = build().finish("amp-manual")
    # Built at a hardback's size, then shrunk to a manual's: about 15 x 20 cm, 3.3 cm thick.
    for v in obj.data.vertices:
        v.co *= SCALE
    shift = rest(obj)
    grip = gltf(blender((0.0, TOP * SCALE / 2, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.12)
        cam = camera("above", Vector((0.0, -0.40, 0.55)), Vector((0.0, 0.0, 0.02)), ortho=0.36)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
