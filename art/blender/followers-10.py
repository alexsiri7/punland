"""Followers group (10+), object/followers-10: small low-poly group of literal followers (a woolly
sheep and two ducklings in a line) standing behind the band's fence in `scene/feed` once
`followers >= 10` (#357). <= 2,000 tris, origin at base centre (y = 0), glTF axes.

    blender -b --factory-startup --python art/blender/followers-10.py -- \\
        --out frontend/public/models/objects/followers-10.glb \\
        [--previews docs/screenshots/blender/followers-10]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround
from lib.scene import box

COLOURS = {
    "wool": "#E8E4DC",
    "wool-shade": "#D9CDB4",
    "hoof": "#26272E",
    "duck": "#E3C58A",
    "beak": "#D9753B",
    "carrot": "#D96B38",
    "leaf": "#4E8248",
    "lettuce": "#5FA39A",
    "red": "#C8483B",
    "gold": "#FFE3A0",
}


def add_sheep(body: Body, cx: float, cz: float, s: float = 1.0) -> None:
    for lx in (-0.12, 0.12):
        for lz in (-0.14, 0.14):
            body.hull(box((cx + (lx - 0.035) * s, 0.0, cz + (lz - 0.035) * s), (cx + (lx + 0.035) * s, 0.34 * s, cz + (lz + 0.035) * s)), "hoof")
    body.hull(box((cx - 0.22 * s, 0.30 * s, cz - 0.24 * s), (cx + 0.22 * s, 0.72 * s, cz + 0.24 * s)), "wool")
    body.hull(box((cx - 0.13 * s, 0.56 * s, cz + 0.20 * s), (cx + 0.13 * s, 0.80 * s, cz + 0.42 * s)), "hoof")
    body.hull(box((cx - 0.14 * s, 0.76 * s, cz + 0.20 * s), (cx + 0.14 * s, 0.88 * s, cz + 0.36 * s)), "wool")
    for ex in (-0.15, 0.15):
        body.hull(box((cx + (ex - 0.04) * s, 0.68 * s, cz + 0.26 * s), (cx + (ex + 0.04) * s, 0.75 * s, cz + 0.32 * s)), "hoof")


def add_duckling(body: Body, cx: float, cz: float, s: float = 1.0) -> None:
    for lx in (-0.045, 0.045):
        body.hull(box((cx + (lx - 0.025) * s, 0.0, cz - 0.04 * s), (cx + (lx + 0.025) * s, 0.09 * s, cz + 0.06 * s)), "beak")
    body.hull(box((cx - 0.10 * s, 0.08 * s, cz - 0.12 * s), (cx + 0.10 * s, 0.26 * s, cz + 0.12 * s)), "duck")
    body.hull(box((cx - 0.075 * s, 0.24 * s, cz + 0.02 * s), (cx + 0.075 * s, 0.38 * s, cz + 0.16 * s)), "duck")
    body.hull(box((cx - 0.04 * s, 0.28 * s, cz + 0.15 * s), (cx + 0.04 * s, 0.32 * s, cz + 0.23 * s)), "beak")


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    add_sheep(body, -0.35, -0.05, 1.0)
    add_duckling(body, 0.22, 0.08, 1.0)
    add_duckling(body, 0.56, -0.02, 0.92)
    return body


def main() -> None:
    args = arguments("Build the small followers crowd prop (object/followers-10).")
    empty_scene()
    obj = build().finish("followers-10")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.1)


if __name__ == "__main__":
    main()
