"""The disguise, object/cap-and-glasses (#484): the very cap and glasses Paws wears as
`worn_cap-and-glasses` (art/blender/protagonist.py `disguise`), so the bag shows what he puts on.
A flat newsboy cap in dusk slate-blue, its short darker peak and sign-gold button, with the thick
round black glasses pushed up onto its front, resting on the peak's edge. Same shapes, same
materials and colours as the worn one: this script builds them with protagonist.disguise and
moves them off his head. <= 2,000 tris, origin at the middle of its resting base (y = 0), glTF
axes (+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/cap-and-glasses.py -- \\
        --out frontend/public/models/objects/cap-and-glasses.glb \\
        [--previews docs/screenshots/blender/cap-and-glasses]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from protagonist import DISGUISE, disguise

#: Where the worn cap's crown sits on his head (glTF metres, from protagonist.disguise): the
#: lowest point of its band and the middle of the band, front to back.
CAP_BASE_Y = 1.264
CAP_CENTRE_Z = 0.037
#: The glasses pushed up off his eyes onto the cap's front, just clear of the puffed crown and
#: sitting on the edge of the peak.
GLASSES_LIFT = (0.0, 0.078, 0.082)


class OffTheHead:
    """A Body that takes protagonist.disguise's parts, made on his head, and sets them down as
    the object: the cap on its band at y = 0, the glasses pushed up onto it, nothing skinned."""

    def __init__(self, body: Body):
        self.body = body

    def hull(self, points, part: str, skin=None):
        lift = GLASSES_LIFT if part == "frames" else (0.0, 0.0, 0.0)

        def move(p: Point) -> Point:
            return (p[0] + lift[0], p[1] + lift[1] - CAP_BASE_Y, p[2] + lift[2] - CAP_CENTRE_Z)

        return self.body.hull([move(p) for p in points], part)


def main() -> None:
    args = arguments("Build the disguise prop, object/cap-and-glasses: Paws's newsboy cap and round glasses.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in DISGUISE.items()})
    disguise(OffTheHead(body))
    obj = body.finish("cap-and-glasses")
    anchor("anchor_grip", (0.0, 0.060, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.20)


if __name__ == "__main__":
    main()
