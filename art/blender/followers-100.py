"""Followers group (100+), object/followers-100: medium low-poly group of literal followers (sheep,
ducklings in a line, a carrot and a leafy lettuce) gathering behind the band's fence in `scene/feed`
once `followers >= 100` (#357). <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/followers-100.py -- \\
        --out frontend/public/models/objects/followers-100.glb \\
        [--previews docs/screenshots/blender/followers-100]
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround
from lib.scene import box

_spec = importlib.util.spec_from_file_location("f10", os.path.join(os.path.dirname(os.path.abspath(__file__)), "followers-10.py"))
f10 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(f10)


def add_veggie(body: Body, cx: float, cz: float, kind: str = "carrot") -> None:
    for lx in (-0.06, 0.06):
        body.hull(box((cx + lx - 0.028, 0.0, cz - 0.03), (cx + lx + 0.028, 0.26, cz + 0.03)), "hoof")
    if kind == "carrot":
        body.hull(box((cx - 0.11, 0.24, cz - 0.11), (cx + 0.11, 0.78, cz + 0.11)), "carrot")
        body.hull(box((cx - 0.10, 0.78, cz - 0.08), (cx + 0.10, 0.96, cz + 0.08)), "leaf")
    else:
        body.hull(box((cx - 0.18, 0.24, cz - 0.16), (cx + 0.18, 0.66, cz + 0.16)), "lettuce")
        body.hull(box((cx - 0.14, 0.62, cz - 0.12), (cx + 0.14, 0.78, cz + 0.12)), "leaf")


def build() -> Body:
    mats = {k: material(k, v) for k, v in f10.COLOURS.items()}
    body = Body(mats)
    f10.add_sheep(body, -0.95, -0.05, 1.0)
    f10.add_sheep(body, 0.42, -0.10, 0.94)
    add_veggie(body, -0.32, 0.02, "carrot")
    add_veggie(body, 1.05, 0.04, "lettuce")
    f10.add_duckling(body, -0.58, 0.24, 0.95)
    f10.add_duckling(body, -0.18, 0.28, 0.90)
    f10.add_duckling(body, 0.16, 0.24, 0.88)
    return body


def main() -> None:
    args = arguments("Build the medium followers crowd prop (object/followers-100).")
    empty_scene()
    obj = build().finish("followers-100")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.4)


if __name__ == "__main__":
    main()
