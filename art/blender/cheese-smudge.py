"""A greasy yellow cheese smudge dragged across the floorboards by the door of the Song Master's
flat in Act 3, object/cheese-smudge: he was dragged out, and refused to let go of his cheese.

Built from scratch every run, <= 300 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z
front).

    blender -b --factory-startup --python art/blender/cheese-smudge.py -- \\
        --out frontend/public/models/objects/cheese-smudge.glb \\
        [--previews docs/screenshots/blender/cheese-smudge]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed, plate, rest

COLOURS = {
    "cheese": "#E8B566",
    "cheese-rind": "#D99238",
    "cheese-pale": "#F6C95E",
}


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Main smeared drag-streak across the floorboards toward the door
    plate(
        body,
        [
            (-0.34, -0.05),
            (-0.18, -0.09),
            (0.08, -0.07),
            (0.32, -0.03),
            (0.36, 0.04),
            (0.14, 0.08),
            (-0.14, 0.07),
            (-0.32, 0.03),
        ],
        "cheese",
        placed((0, 0, 0), (0, 0.005, 0)),
        thick=0.006,
    )
    # Second thinner smear ridge on top so it catches light cleanly
    plate(
        body,
        [(-0.22, -0.025), (0.04, -0.035), (0.24, -0.005), (0.20, 0.03), (-0.08, 0.035), (-0.24, 0.015)],
        "cheese-pale",
        placed((0, 0, 0), (0, 0.011, 0)),
        thick=0.004,
    )
    # Scattered little gouda crumbs beside the drag trail
    for cx, cz, r in (
        (-0.28, 0.11, 0.022),
        (-0.06, -0.11, 0.018),
        (0.16, 0.10, 0.020),
        (0.29, -0.08, 0.016),
        (0.02, 0.05, 0.014),
    ):
        box(body, (cx - r, 0.004, cz - r), (cx + r, 0.004 + r * 0.9, cz + r), "cheese-rind")
    return body


def main() -> None:
    args = arguments("Build the Act 3 cheese smudge beside the Song Master's door (object/cheese-smudge).")
    empty_scene()
    body = build()
    smudge = body.finish("cheese-smudge")
    rest(smudge)
    tris = sum(len(p.vertices) - 2 for p in smudge.data.polygons)
    print(f"cheese-smudge: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage
        from lib.build import blender

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        centre = blender((0.0, 0.02, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.75)), centre, ortho=0.95)
        render(os.path.join(folder, "top-three-quarter.png"), cam)


if __name__ == "__main__":
    main()
