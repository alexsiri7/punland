"""The photo booth (`scene/photo-booth`, #355): a literal photography studio in the online world
(#352). Features a painted Punland skyline backdrop (`hit_backdrop`), a giant hoop-of-bulbs ring
light (`hit_ring-light`), tall panes of coloured glass filters on stands in teal/violet/clay/sepia
plus a literal coffee filter on a shelf (`hit_filters`), a vintage box camera on a wooden tripod
(`hit_camera`), a literal selfie stick with a face drawn on it (`hit_selfie-stick`), and a house
tab exit back to `feed` (`hit_feed`).

    blender -b --factory-startup --python art/blender/photo-booth.py -- \\
        --out frontend/public/models/scenes/photo-booth.glb \\
        [--previews docs/screenshots/blender/photo-booth]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import ONLINE_COLOURS, build_online_base, online_content, strut, tab_exit
from lib.scene import Room, box


def build_backdrop(room: Room, wall: float) -> None:
    """`hit_backdrop`: studio roller stand with a painted Punland skyline (suspiciously spotless!)."""
    bd = room.body()
    bz = wall - 0.55
    # Twin studio T-stands + overhead crossbar
    for sx in (-1.95, 1.75):
        strut(bd, (sx, 0.0, bz), (sx, 2.55, bz), 0.032, 0.028, "chrome-light", sides=8)
        bd.hull(box((sx - 0.24, 0.0, bz - 0.16), (sx + 0.24, 0.05, bz + 0.16)), "chrome-dark")
    strut(bd, (-2.05, 2.52, bz), (1.85, 2.52, bz), 0.035, 0.035, "brass", sides=8)
    # Canvas backdrop sheet + subtle painted dusk skyline silhouettes & glowing windows
    bd.hull(box((-1.85, 0.06, bz - 0.03), (1.65, 2.50, bz + 0.03)), "depth-1")
    bd.hull(box((-1.82, 0.08, bz + 0.025), (1.62, 0.42, bz + 0.045)), "chrome-light")
    skyline = (
        (-1.65, -1.10, 1.55, "depth-2"),
        (-1.05, -0.45, 1.95, "depth-3"),
        (-0.40, 0.25, 1.72, "depth-2"),
        (0.30, 0.95, 2.08, "depth-3"),
        (1.00, 1.50, 1.62, "depth-2"),
    )
    for x0, x1, top, col in skyline:
        bd.hull(box((x0, 0.42, bz + 0.03), (x1, top, bz + 0.055)), col)
        # Spotless golden dusk windows
        wx = 0.5 * (x0 + x1)
        for wy in (0.78, 1.18):
            if wy < top - 0.20:
                bd.hull(box((wx - 0.10, wy, bz + 0.052), (wx + 0.10, wy + 0.16, bz + 0.068)), "gold")
    lbl = room.sign("backdrop-lbl", "PUNLAND SKYLINE", "gold", 0.14, (-0.10, 2.34, bz + 0.065), spacing=1.2)
    room.hotspot("backdrop", bd.finish("backdrop"), lbl, strict=False)


def build_ring_light(room: Room, wall: float) -> None:
    """`hit_ring-light`: a literal giant hoop of glowing bulbs on a studio stand."""
    rl = room.body()
    cx, cy, cz = -0.10, 1.55, wall + 0.05
    # Tripod base + central mast up to hoop bottom
    for deg in (90, 210, 330):
        a = math.radians(deg)
        strut(rl, (cx, 0.22, cz), (cx + 0.34 * math.cos(a), 0.0, cz + 0.34 * math.sin(a)), 0.018, 0.016, "chrome-dark", sides=6)
    strut(rl, (cx, 0.10, cz), (cx, cy - 0.62, cz), 0.028, 0.024, "chrome-light", sides=8)
    # Giant hoop ring of 16 segments + warm bulbs around the circumference
    rad = 0.64
    segs = 16
    for k in range(segs):
        a0 = 2 * math.pi * k / segs
        a1 = 2 * math.pi * (k + 1) / segs
        p0 = (cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz)
        p1 = (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz)
        strut(rl, p0, p1, 0.034, 0.034, "chrome-dark", sides=6)
        am = 0.5 * (a0 + a1)
        bx, by = cx + rad * math.cos(am), cy + rad * math.sin(am)
        rl.hull(box((bx - 0.042, by - 0.042, cz + 0.015), (bx + 0.042, by + 0.042, cz + 0.075)), "bulbs")
    room.hotspot("ring-light", rl.finish("ring-light"), strict=False)


def build_filters(room: Room, wall: float) -> None:
    """`hit_filters`: four tall coloured glass filter panes on stands (teal, violet, clay, sepia)
    plus a literal coffee filter on a little shelf."""
    fl = room.body()
    panes = (
        (-3.05, wall + 0.35, "teal"),
        (-2.55, wall + 0.15, "violet"),
        (-2.05, wall + 0.35, "clay"),
        (-1.55, wall + 0.15, "sepia"),
    )
    for fx, fz, col in panes:
        fl.hull(box((fx - 0.22, 0.0, fz - 0.10), (fx + 0.22, 0.08, fz + 0.10)), "wood-dark")
        # Timber frame around coloured glass pane
        fl.hull(box((fx - 0.21, 0.08, fz - 0.03), (fx - 0.16, 1.72, fz + 0.03)), "wood")
        fl.hull(box((fx + 0.16, 0.08, fz - 0.03), (fx + 0.21, 1.72, fz + 0.03)), "wood")
        fl.hull(box((fx - 0.21, 1.66, fz - 0.03), (fx + 0.21, 1.72, fz + 0.03)), "wood")
        fl.hull(box((fx - 0.16, 0.12, fz - 0.012), (fx + 0.16, 1.66, fz + 0.012)), col)

    # Small side shelf holding a literal paper coffee filter cone!
    cx, cz = -2.30, wall + 0.65
    fl.hull(box((cx - 0.28, 0.0, cz - 0.16), (cx + 0.28, 0.72, cz + 0.16)), "wood-dark")
    fl.hull(box((cx - 0.32, 0.72, cz - 0.18), (cx + 0.32, 0.78, cz + 0.18)), "wood-warm")
    # Coffee mug + white conical paper filter sitting on top
    strut(fl, (cx, 0.78, cz), (cx, 0.96, cz), 0.085, 0.085, "clay", sides=10)
    strut(fl, (cx, 0.95, cz), (cx, 1.15, cz), 0.035, 0.145, "cream", sides=12)
    room.hotspot("filters", fl.finish("filters"), strict=False)


def build_camera_and_selfie_stick(room: Room, wall: float) -> None:
    # 1. `hit_camera`: big vintage box camera on tall wooden tripod on right
    cam = room.body()
    cx, cz = 1.95, wall + 0.35
    for deg in (30, 150, 270):
        a = math.radians(deg)
        strut(cam, (cx, 1.05, cz), (cx + 0.42 * math.cos(a), 0.0, cz + 0.42 * math.sin(a)), 0.026, 0.020, "wood", sides=6)
    cam.hull(box((cx - 0.26, 1.02, cz - 0.26), (cx + 0.26, 1.54, cz + 0.26)), "chrome-dark")
    cam.hull(box((cx - 0.28, 1.04, cz - 0.22), (cx + 0.28, 1.52, cz - 0.16)), "brass")
    # Accordion bellows & brass lens facing toward the backdrop (-X)
    cam.hull(box((cx - 0.48, 1.12, cz - 0.18), (cx - 0.26, 1.44, cz + 0.18)), "wood-dark")
    strut(cam, (cx - 0.46, 1.28, cz), (cx - 0.62, 1.28, cz), 0.13, 0.12, "brass", sides=12)
    strut(cam, (cx - 0.60, 1.28, cz), (cx - 0.64, 1.28, cz), 0.095, 0.095, "teal", sides=12)
    # Flash bulb dish on top
    strut(cam, (cx, 1.54, cz), (cx, 1.76, cz), 0.022, 0.022, "chrome-light", sides=6)
    strut(cam, (cx + 0.02, 1.84, cz), (cx - 0.08, 1.84, cz), 0.16, 0.08, "brass", sides=12)
    cam.hull(box((cx - 0.12, 1.78, cz - 0.05), (cx - 0.04, 1.90, cz + 0.05)), "bulbs")
    room.hotspot("camera", cam.finish("camera"), strict=False)

    # 2. `hit_selfie-stick`: a literal wooden stick leaning in the corner with a drawn face!
    ss = room.body()
    sx, sz = 3.05, wall + 0.20
    strut(ss, (sx - 0.16, 0.0, sz + 0.22), (sx + 0.18, 1.65, sz - 0.18), 0.058, 0.048, "wood-warm", sides=8)
    # Little wooden face badge near the top of the stick (two eyes + grin!)
    fx, fy, fz = sx + 0.12, 1.38, sz - 0.06
    ss.hull(box((fx - 0.12, fy - 0.14, fz - 0.03), (fx + 0.12, fy + 0.14, fz + 0.04)), "paper")
    for dx in (-0.05, 0.05):
        ss.hull(box((fx + dx - 0.02, fy + 0.02, fz + 0.035), (fx + dx + 0.02, fy + 0.06, fz + 0.055)), "chrome-dark")
    ss.hull(box((fx - 0.06, fy - 0.08, fz + 0.035), (fx + 0.06, fy - 0.04, fz + 0.055)), "red")
    room.hotspot("selfie-stick", ss.finish("selfie-stick"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content()
    room = Room("photo-booth", ONLINE_COLOURS, content=fallback)
    body = room.body()
    wall, _ = build_online_base(room, body, wall_row=485)
    body.finish("photo-booth")

    build_backdrop(room, wall)
    build_ring_light(room, wall)
    build_filters(room, wall)
    build_camera_and_selfie_stick(room, wall)
    tab_exit(room, "feed", "house", -2.55, -0.05, label="PAGE")

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
