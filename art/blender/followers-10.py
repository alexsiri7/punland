"""Followers group (10+), object/followers-10: small low-poly group of literal followers (a woolly
sheep and two ducklings in a line) standing behind the band's fence in `scene/feed` once
`followers >= 10` (#357). Angular faceted silhouettes matching STYLE.md (no raw boxes), <= 2,000
tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/followers-10.py -- \\
        --out frontend/public/models/objects/followers-10.glb \\
        [--previews docs/screenshots/blender/followers-10]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround

# STYLE.md indie-dusk palette
COLOURS = {
    "wool": "#E8E4DC",
    "wool-shade": "#D9CDB4",
    "hoof": "#26272E",
    "eye": "#F0ECE2",
    "duck": "#E3C58A",
    "duck-wing": "#D2AF6E",
    "beak": "#D9753B",
    "carrot": "#D96B38",
    "carrot-shade": "#B85328",
    "leaf": "#3E5E44",
    "leaf-light": "#558258",
    "lettuce": "#5FA39A",
    "red": "#C8483B",
    "gold": "#FFE3A0",
}


def hex_ring(centre: Point, rx: float, rz: float, twist: float = 0.0) -> list[Point]:
    """Six-point angular faceted hexagon ring in the XZ plane around `centre`."""
    cx, cy, cz = centre
    return [
        (cx + rx * math.cos(twist + k * math.pi / 3), cy, cz + rz * math.sin(twist + k * math.pi / 3))
        for k in range(6)
    ]


def _place_pts(pts: list[Point], cx: float, cz: float, s: float, yaw_deg: float) -> list[Point]:
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return [(cx + (x * ca + z * sa) * s, y * s, cz + (-x * sa + z * ca) * s) for x, y, z in pts]


def add_sheep(body: Body, cx: float, cz: float, s: float = 1.0, yaw: float = 0.0) -> None:
    """Angular, faceted woolly sheep with tapered legs, barrel fleece, tapered snout, droopy ears,
    wool crown tuft, bobtail, and expressive eyes (~120 tris)."""
    xf = lambda pts: _place_pts(pts, cx, cz, s, yaw)

    # Four slender tapered legs resting cleanly at y = 0
    for lx in (-0.115, 0.115):
        for lz in (-0.135, 0.135):
            body.hull(xf(limb((lx, 0.0, lz), (lx * 0.95, 0.34, lz * 0.95), 0.028, 0.036, sides=4)), "hoof")

    # Faceted barrel-shaped woolly torso
    torso = (
        hex_ring((0.0, 0.32, -0.01), 0.18, 0.21, math.pi / 6)
        + hex_ring((0.0, 0.50, 0.0), 0.235, 0.265, math.pi / 6)
        + hex_ring((0.0, 0.68, 0.0), 0.185, 0.22, math.pi / 6)
    )
    body.hull(xf(torso), "wool")
    # Cute woolly bobtail at rear (-Z)
    tail = hex_ring((0.0, 0.54, -0.25), 0.055, 0.055) + [(0.0, 0.44, -0.32)]
    body.hull(xf(tail), "wool-shade")

    # Angular tapered sheep head & muzzle facing +Z
    head = (
        hex_ring((0.0, 0.60, 0.22), 0.105, 0.095, math.pi / 6)
        + hex_ring((0.0, 0.72, 0.27), 0.112, 0.100, math.pi / 6)
        + hex_ring((0.0, 0.61, 0.39), 0.068, 0.050, math.pi / 6)
    )
    body.hull(xf(head), "hoof")

    # Woolly forehead crown tuft (faceted dome)
    tuft = (
        hex_ring((0.0, 0.75, 0.26), 0.125, 0.105, math.pi / 6)
        + hex_ring((0.0, 0.85, 0.25), 0.095, 0.080, math.pi / 6)
        + [(0.0, 0.89, 0.24)]
    )
    body.hull(xf(tuft), "wool")

    # Droopy angled sheep ears
    for ex in (-1.0, 1.0):
        ear = [
            (ex * 0.10, 0.73, 0.25),
            (ex * 0.18, 0.69, 0.27),
            (ex * 0.20, 0.61, 0.28),
            (ex * 0.14, 0.62, 0.24),
        ]
        body.hull(xf(ear), "hoof")

    # Bright expressive eyes set proud on the front-upper face
    for ex in (-0.054, 0.054):
        eye = [
            (ex - 0.017, 0.695, 0.365),
            (ex + 0.017, 0.695, 0.365),
            (ex, 0.722, 0.368),
            (ex, 0.672, 0.372),
            (ex, 0.698, 0.396),
        ]
        body.hull(xf(eye), "eye")


def add_duckling(body: Body, cx: float, cz: float, s: float = 1.0, yaw: float = 0.0) -> None:
    """Angular faceted duckling with webbed feet, tapered ovoid body, upturned tail tuft, angled
    wings, rounded-faceted head, and flat orange duck bill (~96 tris)."""
    xf = lambda pts: _place_pts(pts, cx, cz, s, yaw)

    # Slender legs + fanned triangular webbed feet resting on y = 0
    for lx in (-0.045, 0.045):
        foot = [
            (lx, 0.0, -0.028),
            (lx - 0.036, 0.0, 0.056),
            (lx + 0.036, 0.0, 0.056),
            (lx - 0.014, 0.095, -0.005),
            (lx + 0.014, 0.095, -0.005),
            (lx, 0.095, 0.010),
        ]
        body.hull(xf(foot), "beak")

    # Plump faceted duckling body + cheeky upturned tail wedge
    torso = (
        hex_ring((0.0, 0.09, -0.01), 0.075, 0.095, math.pi / 6)
        + hex_ring((0.0, 0.18, 0.0), 0.105, 0.125, math.pi / 6)
        + hex_ring((0.0, 0.26, 0.02), 0.070, 0.085, math.pi / 6)
        + [(0.0, 0.25, -0.175)]
    )
    body.hull(xf(torso), "duck")

    # Folded little wing facets on both sides
    for wx in (-1.0, 1.0):
        wing = [
            (wx * 0.090, 0.22, 0.04),
            (wx * 0.120, 0.18, -0.02),
            (wx * 0.096, 0.12, -0.08),
            (wx * 0.080, 0.17, -0.11),
        ]
        body.hull(xf(wing), "duck-wing")

    # Faceted head perched forward on the chest
    head = (
        hex_ring((0.0, 0.24, 0.075), 0.058, 0.058, math.pi / 6)
        + hex_ring((0.0, 0.32, 0.085), 0.076, 0.076, math.pi / 6)
        + hex_ring((0.0, 0.39, 0.080), 0.052, 0.052, math.pi / 6)
        + [(0.0, 0.415, 0.075)]
    )
    body.hull(xf(head), "duck")

    # Flat sculpted orange duck bill
    bill = [
        (-0.044, 0.295, 0.145),
        (0.044, 0.295, 0.145),
        (-0.036, 0.285, 0.228),
        (0.036, 0.285, 0.228),
        (-0.028, 0.328, 0.150),
        (0.028, 0.328, 0.150),
        (0.0, 0.312, 0.230),
    ]
    body.hull(xf(bill), "beak")

    # Bead eyes on sides of the duckling head
    for ex in (-0.052, 0.052):
        eye = [
            (ex, 0.335, 0.132),
            (ex + (0.016 if ex > 0 else -0.016), 0.335, 0.132),
            (ex, 0.352, 0.134),
            (ex, 0.322, 0.148),
        ]
        body.hull(xf(eye), "hoof")


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    add_sheep(body, -0.35, -0.05, 1.0, yaw=8.0)
    add_duckling(body, 0.22, 0.08, 1.0, yaw=-12.0)
    add_duckling(body, 0.56, -0.02, 0.92, yaw=-22.0)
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
        turnaround(obj, args.previews, 1.25)


if __name__ == "__main__":
    main()
