"""Balloon Guitar, object/balloon-guitar: a shiny, puffy, unmistakably knotted red-and-gold
inflatable balloon guitar prop held during fake-glam band photo shoots in the Photo Studio.
Built from inflated balloon sausage loops, pinched balloon knots, glossy specular highlights,
and a knotted balloon neck/headstock. Origin at base centre (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip` matching `electric-guitar.py` so characters hold it across their chest.

    blender -b --factory-startup --python art/blender/balloon-guitar.py -- \\
        --out frontend/public/models/objects/balloon-guitar.glb \\
        [--previews docs/screenshots/blender/balloon-guitar]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.online import ellipsoid, strut
from lib.palette import material
from lib.props import rest

COLOURS = {
    "balloon-red": "#C8483B",     # STYLE.md Poster red: puffy balloon body
    "balloon-shine": "#F2B6A8",   # glossy balloon specular highlight strip
    "balloon-knot": "#8E3028",    # pinched balloon twist joints
    "balloon-neck": "#E3C58A",    # sign-gold inflated neck balloon
    "balloon-teal": "#5FA39A",    # spray-teal balloon headstock & tuning bubbles
}

ROLL = math.radians(52.0)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # Inflated puffy figure-eight guitar body built from thick balloon sausage segments!
    # Lower bout balloon ring
    lower_pts = [
        (0.00, 0.05, 0.00), (0.11, 0.07, 0.00), (0.17, 0.14, 0.00),
        (0.15, 0.23, 0.00), (0.07, 0.28, 0.00), (-0.07, 0.28, 0.00),
        (-0.15, 0.23, 0.00), (-0.17, 0.14, 0.00), (-0.11, 0.07, 0.00),
    ]
    for i in range(len(lower_pts)):
        a = lower_pts[i]
        b = lower_pts[(i + 1) % len(lower_pts)]
        strut(body, a, b, 0.052, 0.052, "balloon-red", sides=10)
    # Puffy belly fill inside lower bout + glossy balloon highlight bubbles
    ellipsoid(body, (0.0, 0.165, 0.0), (0.135, 0.095, 0.052), "balloon-red", segs=12, rings=6, smooth=False)
    ellipsoid(body, (-0.075, 0.195, 0.046), (0.042, 0.022, 0.014), "balloon-shine", segs=8, rings=4, smooth=False)

    # Upper bout balloon ring
    upper_pts = [
        (0.06, 0.29, 0.00), (0.13, 0.34, 0.00), (0.11, 0.42, 0.00),
        (0.00, 0.45, 0.00), (-0.11, 0.42, 0.00), (-0.13, 0.34, 0.00),
        (-0.06, 0.29, 0.00),
    ]
    for i in range(len(upper_pts)):
        a = upper_pts[i]
        b = upper_pts[(i + 1) % len(upper_pts)]
        strut(body, a, b, 0.044, 0.044, "balloon-red", sides=10)
    ellipsoid(body, (0.0, 0.365, 0.0), (0.095, 0.072, 0.044), "balloon-red", segs=10, rings=5, smooth=False)
    ellipsoid(body, (-0.052, 0.395, 0.038), (0.030, 0.018, 0.012), "balloon-shine", segs=6, rings=3, smooth=False)

    # Pinched balloon twist knots at waist and neck joint!
    for kx, ky in ((-0.065, 0.285), (0.065, 0.285), (0.0, 0.455)):
        ellipsoid(body, (kx, ky, 0.0), (0.028, 0.022, 0.028), "balloon-knot", segs=8, rings=4, smooth=False)

    # Inflated sausage neck + pinched knots + balloon headstock with 4 comical tuning bubbles!
    strut(body, (0.0, 0.46, 0.0), (0.0, 0.78, 0.0), 0.034, 0.032, "balloon-neck", sides=10)
    ellipsoid(body, (-0.012, 0.62, 0.028), (0.014, 0.055, 0.010), "balloon-shine", segs=6, rings=3, smooth=False)
    ellipsoid(body, (0.0, 0.79, 0.0), (0.024, 0.020, 0.024), "balloon-knot", segs=8, rings=4, smooth=False)
    # Headstock balloon loop + cute little tied balloon tail at tip!
    ellipsoid(body, (0.0, 0.87, 0.0), (0.052, 0.078, 0.038), "balloon-teal", segs=10, rings=5, smooth=False)
    strut(body, (0.0, 0.94, 0.0), (0.03, 0.99, 0.01), 0.014, 0.006, "balloon-knot", sides=6)
    for sy in (0.84, 0.90):
        for sx in (-0.058, 0.058):
            ellipsoid(body, (sx, sy, 0.0), (0.022, 0.018, 0.020), "balloon-neck", segs=6, rings=3, smooth=False)

    return body


def main() -> None:
    args = arguments("Build Balloon Guitar (object/balloon-guitar).")
    empty_scene()
    obj = build().finish("balloon-guitar")
    rest(obj)
    anchor("anchor_grip", (0.0, 0.24, 0.0), roll=ROLL)
    print(f"balloon-guitar: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 0.95, "photo-booth")


if __name__ == "__main__":
    main()
