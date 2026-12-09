"""Followers group (100+), object/followers-100: medium low-poly group of literal followers (sheep,
ducklings in a line, a faceted carrot and a leafy lettuce) gathering behind the band's fence in
`scene/feed` once `followers >= 100` (#357). Angular faceted silhouettes matching STYLE.md (no raw
boxes), <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/followers-100.py -- \\
        --out frontend/public/models/objects/followers-100.glb \\
        [--previews docs/screenshots/blender/followers-100]
"""

import importlib.util
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround

_spec = importlib.util.spec_from_file_location("f10", os.path.join(os.path.dirname(os.path.abspath(__file__)), "followers-10.py"))
f10 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(f10)


def _place_pts(pts: list[Point], cx: float, cz: float, s: float, yaw_deg: float) -> list[Point]:
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return [(cx + (x * ca + z * sa) * s, y * s, cz + (-x * sa + z * ca) * s) for x, y, z in pts]


def add_veggie(body: Body, cx: float, cz: float, kind: str = "carrot", s: float = 1.0, yaw: float = 0.0) -> None:
    """Angular faceted Punland vegetable fan: tapered ridged carrot with leafy frond crown, or
    rosette-leafed crisp lettuce, each on little tapered legs with eyes (~86 tris)."""
    xf = lambda pts: _place_pts(pts, cx, cz, s, yaw)

    # Slender legs + stubby toes combined into two crisp hulls resting on y = 0
    for lx in (-0.058, 0.058):
        leg = [
            (lx - 0.026, 0.0, -0.024),
            (lx + 0.026, 0.0, -0.024),
            (lx - 0.024, 0.0, 0.056),
            (lx + 0.024, 0.0, 0.056),
            (lx - 0.022, 0.25, -0.018),
            (lx + 0.022, 0.25, -0.018),
            (lx, 0.25, 0.022),
        ]
        body.hull(xf(leg), "hoof")

    if kind == "carrot":
        # Tapered faceted carrot root: pointed lower tip widening to plump shoulders
        root = (
            [(0.0, 0.16, 0.0)]
            + f10.hex_ring((0.0, 0.28, 0.0), 0.058, 0.058, math.pi / 6)
            + f10.hex_ring((0.0, 0.52, 0.0), 0.105, 0.102, math.pi / 6)
            + f10.hex_ring((0.0, 0.73, 0.0), 0.122, 0.118, math.pi / 6)
            + f10.hex_ring((0.0, 0.79, 0.0), 0.088, 0.085, math.pi / 6)
        )
        body.hull(xf(root), "carrot")
        # Crown of 4 flaring angular frond leaves
        for ang_deg, tilt, lh, part in ((-28, 0.07, 0.23, "leaf"), (22, 0.06, 0.25, "leaf-light"), (115, 0.08, 0.21, "leaf"), (-125, 0.07, 0.22, "leaf-light")):
            a = math.radians(ang_deg)
            dx, dz = math.sin(a), math.cos(a)
            px, pz = math.cos(a), -math.sin(a)
            leaf = [
                (0.0, 0.77, 0.0),
                (dx * tilt + px * 0.045, 0.77 + lh * 0.55, dz * tilt + pz * 0.045),
                (dx * tilt - px * 0.045, 0.77 + lh * 0.55, dz * tilt - pz * 0.045),
                (dx * (tilt * 1.45), 0.77 + lh, dz * (tilt * 1.45)),
            ]
            body.hull(xf(leaf), part)
        eye_y, eye_z = 0.64, 0.114
    else:
        # Plump faceted lettuce head wrapped in 4 overlapping angled leaves
        core = (
            f10.hex_ring((0.0, 0.24, 0.0), 0.115, 0.110, math.pi / 6)
            + f10.hex_ring((0.0, 0.45, 0.0), 0.175, 0.165, math.pi / 6)
            + f10.hex_ring((0.0, 0.65, 0.0), 0.145, 0.135, math.pi / 6)
            + [(0.0, 0.72, 0.0)]
        )
        body.hull(xf(core), "lettuce")
        for i in range(4):
            a = math.radians(i * 90 + 30)
            dx, dz = math.sin(a), math.cos(a)
            px, pz = math.cos(a), -math.sin(a)
            part = "leaf-light" if i % 2 == 0 else "leaf"
            petal = [
                (dx * 0.10, 0.38, dz * 0.10),
                (dx * 0.19 + px * 0.08, 0.56, dz * 0.19 + pz * 0.08),
                (dx * 0.19 - px * 0.08, 0.56, dz * 0.19 - pz * 0.08),
                (dx * 0.16, 0.78, dz * 0.16),
            ]
            body.hull(xf(petal), part)
        eye_y, eye_z = 0.50, 0.162

    # Expressive little eyes facing forward (+Z)
    for ex in (-0.044, 0.044):
        eye = [
            (ex - 0.015, eye_y, eye_z),
            (ex + 0.015, eye_y, eye_z),
            (ex, eye_y + 0.018, eye_z),
            (ex, eye_y - 0.008, eye_z + 0.018),
        ]
        body.hull(xf(eye), "hoof")


def build() -> Body:
    mats = {k: material(k, v) for k, v in f10.COLOURS.items()}
    body = Body(mats)
    f10.add_sheep(body, -0.95, -0.05, 1.0, yaw=12.0)
    f10.add_sheep(body, 0.42, -0.10, 0.94, yaw=-8.0)
    add_veggie(body, -0.32, 0.02, "carrot", 1.0, yaw=5.0)
    add_veggie(body, 1.05, 0.04, "lettuce", 1.0, yaw=-14.0)
    f10.add_duckling(body, -0.58, 0.24, 0.95, yaw=10.0)
    f10.add_duckling(body, -0.18, 0.28, 0.90, yaw=-5.0)
    f10.add_duckling(body, 0.16, 0.24, 0.88, yaw=-16.0)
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
        turnaround(obj, args.previews, 2.3)


if __name__ == "__main__":
    main()
