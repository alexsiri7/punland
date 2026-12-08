"""The Act 3 disguise, object/incognito-glasses (#611): the very glasses Paws wears as
`worn_incognito-glasses` (art/blender/protagonist.py `incognito_glasses`), matching SuperMeow's
thick black square-rimmed Clark-Kent frames, so the bag shows what he puts on. Same shapes, same
materials and colours as the worn ones: this script builds them with protagonist.incognito_glasses
and sets them down resting on their bottom rims and curved temple tips at y = 0, centred on the
origin. <= 2,000 tris, origin at the middle of its resting base (y = 0), glTF axes (+Y up, +Z
front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/incognito-glasses.py -- \\
        --out frontend/public/models/objects/incognito-glasses.glb \\
        [--previews docs/screenshots/blender/incognito-glasses]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from protagonist import INCOGNITO_GLASSES, incognito_glasses


class OffTheHead:
    """Collects protagonist.incognito_glasses's parts, made on Paws's head, and sets them down as
    the standalone object: resting level on y = 0, centred front-to-back on z = 0, nothing skinned."""

    def __init__(self) -> None:
        self.parts: list[tuple[list[Point], str]] = []

    def hull(self, points, part: str, skin=None):
        self.parts.append(([tuple(p) for p in points], part))

    def place_on(self, body: Body) -> tuple[float, float]:
        all_pts = [p for pts, _ in self.parts for p in pts]
        min_y = min(p[1] for p in all_pts)
        max_y = max(p[1] for p in all_pts)
        centre_z = 0.5 * (min(p[2] for p in all_pts) + max(p[2] for p in all_pts))
        for pts, part in self.parts:
            body.hull([(p[0], p[1] - min_y, p[2] - centre_z) for p in pts], part)
        return max_y - min_y, centre_z


def main() -> None:
    args = arguments(
        "Build the Act 3 disguise prop, object/incognito-glasses: thick black square-rimmed glasses."
    )
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in INCOGNITO_GLASSES.items()})
    collected = OffTheHead()
    incognito_glasses(collected)
    height, _ = collected.place_on(body)
    obj = body.finish("incognito-glasses")
    anchor("anchor_grip", (0.0, height * 0.5, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.32)


if __name__ == "__main__":
    main()
