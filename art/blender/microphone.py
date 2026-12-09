"""The vintage stage microphone prop, object/microphone: a handheld / stand-top ribbed-chrome
Shure-55 style vocal microphone for band singers (#405, #392, #631). Features a stepped brass
XLR base collar, tapered ergonomic grip barrel with recessed chrome bezel & angled red thumb-slide
toggle switch, brass throat ring with side pivot bosses, recessed dark acoustic mesh core wrapped
in crisp horizontal chrome grille ribs, and a vertical central chrome spine crest.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip` at (0.0, 0.095, 0.0).

    blender -b --factory-startup --python art/blender/microphone.py -- \\
        --out frontend/public/models/objects/microphone.glb \\
        [--previews docs/screenshots/blender/microphone]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, plate, tube

COLOURS = {
    "iron": "#1C1D22",      # STYLE.md UI ground ink: ergonomic grip barrel & XLR boot
    "mesh": "#34363F",      # STYLE.md Divider slate: recessed dark acoustic grille core
    "chrome": "#CFC9BE",    # STYLE.md icon stroke: vintage horizontal ribs, crest & bezel
    "piping": "#E8E4DC",    # STYLE.md UI text cream: highlight crest & rim rings
    "brass": "#C99A54",     # STYLE.md Lamp amber: XLR connector collar & throat ring
    "red": "#C8483B",       # STYLE.md Poster red: angled thumb-slide on/off switch
}


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Stepped XLR base boot & machined brass connector collar resting cleanly on y = 0
    lathe(
        body,
        [(0.000, 0.000), (0.000, 0.012), (0.008, 0.015), (0.012, 0.015), (0.012, 0.000)],
        "iron",
        sides=12,
    )
    lathe(
        body,
        [(0.010, 0.000), (0.010, 0.0165), (0.024, 0.0175), (0.027, 0.0155), (0.027, 0.000)],
        "brass",
        sides=14,
    )

    # 2. Tapered ergonomic dark-iron grip shaft with flared upper throat transition
    shaft = [
        (0.025, 0.000),
        (0.025, 0.0145),
        (0.075, 0.0165),
        (0.132, 0.0195),
        (0.156, 0.0235),
        (0.168, 0.0275),
        (0.168, 0.000),
    ]
    lathe(body, shaft, "iron", sides=14)

    # Bevelled chrome switch bezel plate + sculpted angled red thumb-slide toggle (not a raw box!)
    bezel = [(-0.007, -0.015), (0.007, -0.015), (0.009, -0.009), (0.009, 0.009), (0.007, 0.015), (-0.007, 0.015), (-0.009, 0.009), (-0.009, -0.009)]
    plate(body, bezel, "chrome", placed((86, 0, 0), (0.0, 0.098, 0.0165)), thick=0.0045)
    # Angled red thumb-slide toggle switch proud of the bezel
    sw = [(-0.0048, -0.009), (0.0048, -0.009), (0.0048, 0.009), (-0.0048, 0.009)]
    plate(body, sw, "red", placed((78, 0, 0), (0.0, 0.102, 0.0205)), thick=0.0065)

    # 3. Machined brass throat collar + vintage side pivot bosses (±X)
    throat = [
        (0.166, 0.000),
        (0.166, 0.0285),
        (0.174, 0.0300),
        (0.182, 0.0285),
        (0.182, 0.000),
    ]
    lathe(body, throat, "brass", sides=14)
    for side in (-1, 1):
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.011), (0.007, 0.010), (0.010, 0.007), (0.010, 0.0)],
            "chrome",
            placed((0, 0, -90 * side), (side * 0.026, 0.176, 0.0)),
            sides=8,
        )

    # 4. Vintage Shure-55 ribbed capsule head: dark recessed acoustic mesh core behind bright chrome cage!
    core = [
        (0.180, 0.000),
        (0.180, 0.027),
        (0.198, 0.037),
        (0.224, 0.041),
        (0.252, 0.039),
        (0.272, 0.030),
        (0.281, 0.015),
        (0.283, 0.000),
    ]
    lathe(body, core, "mesh", sides=16)

    # Five crisp wrap-around horizontal chrome grille ribs with dark mesh visible between them!
    rib_specs = [
        (0.194, 0.0385),
        (0.212, 0.0445),
        (0.230, 0.0455),
        (0.248, 0.0435),
        (0.265, 0.0365),
    ]
    for ry, rr in rib_specs:
        rib = [
            (ry - 0.0042, rr - 0.0045),
            (ry - 0.0032, rr),
            (ry + 0.0032, rr),
            (ry + 0.0042, rr - 0.0045),
        ]
        lathe(body, rib, "chrome", sides=16)

    # Top dome crown ring in bright piping highlight
    lathe(
        body,
        [(0.275, 0.024), (0.281, 0.022), (0.285, 0.012), (0.286, 0.000)],
        "piping",
        sides=14,
    )

    # Iconic Shure-55 vertical spine fin sweeping from front throat (+Z), over the crown, to back throat (-Z)!
    spine_pts = [
        (0.0, 0.182, 0.030),
        (0.0, 0.196, 0.041),
        (0.0, 0.214, 0.0465),
        (0.0, 0.232, 0.0475),
        (0.0, 0.250, 0.0450),
        (0.0, 0.268, 0.0370),
        (0.0, 0.281, 0.0200),
        (0.0, 0.287, 0.0000),
        (0.0, 0.281, -0.0200),
        (0.0, 0.268, -0.0370),
        (0.0, 0.250, -0.0450),
        (0.0, 0.232, -0.0475),
        (0.0, 0.214, -0.0465),
        (0.0, 0.196, -0.041),
        (0.0, 0.182, -0.030),
    ]
    tube(body, spine_pts, 0.0052, "piping", sides=6)

    return body


def main() -> None:
    args = arguments("Build the vintage stage microphone prop (object/microphone).")
    empty_scene()
    obj = build().finish("microphone")
    anchor("anchor_grip", (0.0, 0.095, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 0.34, "holding-pen")


if __name__ == "__main__":
    main()
