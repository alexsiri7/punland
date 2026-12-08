"""Followers group (1000+), object/followers-1000: big packed crowd of literal followers (sheep,
ducklings in a line, cheering vegetables, and bevelled fan placards with heart/star emblems) lining
the fence in `scene/feed` once `followers >= 1000` (#357). Angular faceted silhouettes matching
STYLE.md (no raw boxes), <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/followers-1000.py -- \\
        --out frontend/public/models/objects/followers-1000.glb \\
        [--previews docs/screenshots/blender/followers-1000]
"""

import importlib.util
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround

_base = os.path.dirname(os.path.abspath(__file__))
_s10 = importlib.util.spec_from_file_location("f10", os.path.join(_base, "followers-10.py"))
f10 = importlib.util.module_from_spec(_s10)
_s10.loader.exec_module(f10)

_s100 = importlib.util.spec_from_file_location("f100", os.path.join(_base, "followers-100.py"))
f100 = importlib.util.module_from_spec(_s100)
_s100.loader.exec_module(f100)


def add_fan_sign(body: Body, cx: float, cz: float, top_y: float = 1.25, tilt_deg: float = 0.0, emblem: str = "heart") -> None:
    """Angled cheering fan placard on a slender wooden stick with a sculpted gold heart or star."""
    rad = math.radians(tilt_deg)
    ct, st = math.cos(rad), math.sin(rad)

    def xf(lx: float, ly: float, lz: float) -> Point:
        rx = lx * ct - ly * st
        ry = lx * st + ly * ct
        return (cx + rx, top_y + ry, cz + lz)

    # Slender wooden placard pole rising from the crowd
    body.hull([xf(*p) for p in limb((0.0, -0.72, -0.01), (0.0, -0.08, -0.01), 0.015, 0.014, sides=4)], "wool-shade")

    # Chamfered octagonal poster-red fan placard board
    w, h, c, t = 0.17, 0.145, 0.026, 0.016
    outline = [
        (-w + c, -h), (w - c, -h),
        (w, -h + c), (w, h - c),
        (w - c, h), (-w + c, h),
        (-w, h - c), (-w, -h + c),
    ]
    body.hull([xf(x, y, z) for x, y in outline for z in (-t, t)], "red")

    # Sculpted raised gold heart or diamond star emblem on the front (+Z)
    if emblem == "heart":
        # Two crisp angular heart lobes + pointed base (convex hull of each lobe)
        for sx in (-1.0, 1.0):
            lobe = [
                (0.0, -0.075),
                (sx * 0.085, 0.008),
                (sx * 0.075, 0.068),
                (sx * 0.032, 0.080),
                (0.0, 0.036),
            ]
            body.hull([xf(x, y, z) for x, y in lobe for z in (t - 0.002, t + 0.016)], "gold")
    else:
        # 4-point cheering star emblem (two overlapping bevelled diamonds)
        for rx, ry in ((0.095, 0.036), (0.036, 0.095)):
            pts = [(-rx, 0.0), (0.0, -ry), (rx, 0.0), (0.0, ry)]
            body.hull([xf(x, y, z) for x, y in pts for z in (t - 0.002, t + 0.016)], "gold")


def build() -> Body:
    mats = {k: material(k, v) for k, v in f10.COLOURS.items()}
    body = Body(mats)
    # Back row: sheep & veggies packed across 3.4 m behind the fence with lively crowd turns
    f10.add_sheep(body, -1.55, -0.25, 1.02, yaw=16.0)
    f100.add_veggie(body, -0.95, -0.22, "carrot", 1.0, yaw=8.0)
    f10.add_sheep(body, -0.35, -0.28, 0.98, yaw=4.0)
    f100.add_veggie(body, 0.30, -0.20, "lettuce", 1.0, yaw=-6.0)
    f10.add_sheep(body, 0.92, -0.26, 1.0, yaw=-10.0)
    f100.add_veggie(body, 1.52, -0.22, "carrot", 1.0, yaw=-15.0)
    # Front row: enthusiastic line of faceted ducklings bobbing along the fence
    for i, (dx, dyaw) in enumerate(((-1.25, 14.0), (-0.70, 6.0), (-0.10, -4.0), (0.52, -10.0), (1.18, -18.0))):
        f10.add_duckling(body, dx, 0.18 + (i % 2) * 0.05, 0.95, yaw=dyaw)
    # Raised angled cheering fan signs waving over the crowd!
    add_fan_sign(body, -0.95, -0.18, 1.28, tilt_deg=7.0, emblem="heart")
    add_fan_sign(body, 0.30, -0.16, 1.33, tilt_deg=-4.0, emblem="star")
    add_fan_sign(body, 1.52, -0.18, 1.24, tilt_deg=-8.0, emblem="heart")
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
        turnaround(obj, args.previews, 3.2)


if __name__ == "__main__":
    main()
