"""The plate Billy Gruff licked spotless, object/clean-plate: the pub's cream stoneware plate of
`art/blender/dirty-plate.py`, same size and spray-teal pinstripe, with nothing on it but shine
streaks and a glint on the rim, so the bag's tile tells it from the dirty one.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/clean-plate.py -- \\
        --out frontend/public/models/objects/clean-plate.glb \\
        [--previews docs/screenshots/blender/clean-plate]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, plate

COLOURS = {
    "ceramic": "#EFECE4",        # crisp glazed stoneware, as plate.py
    "ceramic-shade": "#D9D2C4",  # foot, and the step down into the well
    "ceramic-rim": "#5FA39A",    # STYLE.md spray-teal heritage crockery pinstripe
    "shine": "#FFFFFF",          # wet shine and the glint
}

# (height, radius) bands from the foot up over the rim and down into the well.
BANDS = [
    ("ceramic-shade", [(0.0, 0.0), (0.0, 0.086), (0.007, 0.098)]),
    ("ceramic", [(0.007, 0.098), (0.020, 0.138), (0.0255, 0.144)]),
    ("ceramic-rim", [(0.0255, 0.144), (0.0285, 0.144), (0.0285, 0.135), (0.025, 0.130)]),
    ("ceramic", [(0.025, 0.130), (0.0155, 0.098)]),
    ("ceramic-shade", [(0.0155, 0.098), (0.0135, 0.088)]),
    ("ceramic", [(0.0135, 0.088), (0.0135, 0.0)]),
]


def streak(body: Body, x: float, half: float, width: float) -> None:
    """A slanted band of shine lying on the flat of the well."""
    plate(
        body,
        [(x - width, half), (x + width, half), (x + width + half, -half), (x - width + half, -half)],
        "shine",
        lift=0.0141,
    )


def glint(body: Body, x: float, y: float, z: float, size: float) -> None:
    """A four-pointed star standing on the rim, turned to the front."""
    outline = []
    for k in range(8):
        reach = size if k % 2 == 0 else size * 0.24
        outline.append((reach * math.sin(k * math.pi / 4), reach * math.cos(k * math.pi / 4)))
    plate(body, outline, "shine", placed(turn=(75, -20, 0), move=(x, y, z)), thick=0.003)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    for part, profile in BANDS:
        lathe(body, profile, part, sides=24)
    streak(body, -0.040, 0.034, 0.009)
    streak(body, -0.010, 0.034, 0.004)
    glint(body, 0.098, 0.052, -0.088, 0.034)
    glint(body, -0.112, 0.040, 0.072, 0.018)
    return body


def main() -> None:
    args = arguments("Build the licked-clean pub plate prop (object/clean-plate).")
    empty_scene()
    obj = build().finish("clean-plate")
    anchor("anchor_grip", (0.0, -0.006, 0.0))
    print(f"clean-plate: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.34)


if __name__ == "__main__":
    main()
