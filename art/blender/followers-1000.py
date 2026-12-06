"""Followers group (1000+), object/followers-1000: big packed crowd of literal followers (sheep,
ducklings in a line, cheering vegetables, and little red heart fan signs) lining the fence in
`scene/feed` once `followers >= 1000` (#357). <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/followers-1000.py -- \\
        --out frontend/public/models/objects/followers-1000.glb \\
        [--previews docs/screenshots/blender/followers-1000]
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

_base = os.path.dirname(os.path.abspath(__file__))
_s10 = importlib.util.spec_from_file_location("f10", os.path.join(_base, "followers-10.py"))
f10 = importlib.util.module_from_spec(_s10)
_s10.loader.exec_module(f10)

_s100 = importlib.util.spec_from_file_location("f100", os.path.join(_base, "followers-100.py"))
f100 = importlib.util.module_from_spec(_s100)
_s100.loader.exec_module(f100)


def add_fan_sign(body: Body, cx: float, cz: float, top_y: float = 1.25) -> None:
    body.hull(box((cx - 0.02, 0.50, cz - 0.02), (cx + 0.02, top_y, cz + 0.02)), "wool-shade")
    body.hull(box((cx - 0.16, top_y - 0.12, cz - 0.03), (cx + 0.16, top_y + 0.16, cz + 0.03)), "red")
    body.hull(box((cx - 0.08, top_y - 0.04, cz + 0.025), (cx + 0.08, top_y + 0.08, cz + 0.045)), "gold")


def build() -> Body:
    mats = {k: material(k, v) for k, v in f10.COLOURS.items()}
    body = Body(mats)
    # Back row: sheep & veggies packed across 3.4 m behind the fence
    f10.add_sheep(body, -1.55, -0.25, 1.02)
    f100.add_veggie(body, -0.95, -0.22, "carrot")
    f10.add_sheep(body, -0.35, -0.28, 0.98)
    f100.add_veggie(body, 0.30, -0.20, "lettuce")
    f10.add_sheep(body, 0.92, -0.26, 1.0)
    f100.add_veggie(body, 1.52, -0.22, "carrot")
    # Front row: line of enthusiastic ducklings + a second lettuce
    for i, dx in enumerate((-1.25, -0.70, -0.10, 0.52, 1.18)):
        f10.add_duckling(body, dx, 0.18 + (i % 2) * 0.05, 0.95)
    # Raised fan signs cheering over the crowd!
    add_fan_sign(body, -0.95, -0.18, 1.28)
    add_fan_sign(body, 0.30, -0.16, 1.32)
    add_fan_sign(body, 1.52, -0.18, 1.24)
    return body


def main() -> None:
    args = arguments("Build the large followers crowd prop (object/followers-1000).")
    empty_scene()
    obj = build().finish("followers-1000")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 2.2)


if __name__ == "__main__":
    main()
