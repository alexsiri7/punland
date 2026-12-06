"""Trending (`scene/trending`, #356): a treadmill for influencers (#352). Features a wide running-belt
treadmill across the stage (`hit_treadmill`), an overhead scoreboard of rising arrows, three low
pedestals behind it with county-show blue-tick rosettes (`hit_rosettes`), a velvet rope stanchion
barrier ("For verified only", `hit_velvet-rope`), a viral corner with a sneezing lamp and tissue
box (`hit_viral`), and a feeding-trough tab exit back to `timeline` (`hit_timeline`).

    blender -b --factory-startup --python art/blender/trending.py -- \\
        --out frontend/public/models/scenes/trending.glb \\
        [--previews docs/screenshots/blender/trending]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import ONLINE_COLOURS, build_online_base, online_content, strut, tab_exit
from lib.scene import Room, box


def build_treadmill_and_scoreboard(room: Room, body, wall: float) -> None:
    """`hit_treadmill`: wide running-belt stage treadmill + overhead rising-arrows scoreboard."""
    tm = room.body()
    tz = wall + 0.15
    x0, x1 = -2.15, 2.05
    # Heavy metallic treadmill chassis + rolling drum ends + ribbed running belt
    tm.hull(box((x0, 0.0, tz - 0.52), (x1, 0.24, tz + 0.52)), "chrome-dark")
    tm.hull(box((x0 + 0.12, 0.22, tz - 0.44), (x1 - 0.12, 0.28, tz + 0.44)), "chrome-light")
    # Chevron speed stripes across the running belt
    for i in range(11):
        bx = x0 + 0.30 + i * 0.36
        if bx > x1 - 0.28:
            break
        tm.hull(box((bx - 0.04, 0.275, tz - 0.40), (bx + 0.04, 0.295, tz + 0.40)), "teal" if i % 2 == 0 else "chrome-mid")
    # Left & right handrails + digital speed console on left end
    for sx in (x0 + 0.10, x1 - 0.10):
        strut(tm, (sx, 0.24, tz + 0.44), (sx, 1.05, tz + 0.44), 0.028, 0.028, "chrome-light", sides=8)
        strut(tm, (sx, 0.24, tz - 0.44), (sx, 1.05, tz - 0.44), 0.028, 0.028, "chrome-light", sides=8)
        strut(tm, (sx, 1.05, tz - 0.44), (sx, 1.05, tz + 0.44), 0.028, 0.028, "brass", sides=8)
    tm.hull(box((x0 - 0.08, 0.96, tz - 0.32), (x0 + 0.24, 1.24, tz + 0.32)), "chrome-dark")
    tm.hull(box((x0 + 0.22, 1.02, tz - 0.22), (x0 + 0.27, 1.18, tz + 0.22)), "red")
    room.hotspot("treadmill", tm.finish("treadmill"), strict=False)

    # Overhead scoreboard of rising arrows (mounted on main room body)
    sz = wall - 0.35
    body.hull(box((-2.15, 2.28, sz - 0.10), (2.05, 2.94, sz + 0.08)), "chrome-dark")
    body.hull(box((-2.10, 2.33, sz + 0.06), (2.00, 2.89, sz + 0.09)), "chrome-mid")
    body.hull(box((-2.17, 2.91, sz - 0.08), (2.07, 2.97, sz + 0.10)), "teal")
    # Rising green/teal trend arrow graph bars on both ends
    for gx_base in (-1.92, 1.25):
        for k, h in enumerate((0.14, 0.24, 0.34, 0.46)):
            bx = gx_base + k * 0.14
            body.hull(box((bx, 2.40, sz + 0.085), (bx + 0.09, 2.40 + h, sz + 0.115)), "teal" if k < 3 else "gold")
    room.sign("trending-hdr", "TRENDING", "gold", 0.34, (-0.05, 2.62, sz + 0.11), spacing=1.24)


def build_pedestals_and_rosettes(room: Room, body, wall: float) -> None:
    """Three low influencer pedestals behind the treadmill (left free for influencers!) + county-show
    blue-tick rosettes (`hit_rosettes`)."""
    pz = wall - 0.72
    ped_xs = (-1.45, -0.05, 1.35)
    for px in ped_xs:
        body.hull(box((px - 0.46, 0.0, pz - 0.40), (px + 0.46, 0.26, pz + 0.40)), "chrome-light")
        body.hull(box((px - 0.42, 0.24, pz - 0.36), (px + 0.42, 0.29, pz + 0.36)), "gold")

    # County-show blue-tick prize rosettes pinned on a velvet display rail behind the pedestals
    ros = room.body()
    rz = pz - 0.44
    for px in ped_xs:
        strut(ros, (px, 0.0, rz), (px, 1.88, rz), 0.025, 0.025, "chrome-light", sides=6)
        # Blue-tick scalloped badge + twin hanging ribbon tails + white tick mark
        strut(ros, (px, 1.78, rz + 0.02), (px, 1.78, rz + 0.09), 0.26, 0.26, "blue-tick", sides=14)
        strut(ros, (px, 1.78, rz + 0.08), (px, 1.78, rz + 0.11), 0.18, 0.18, "gold", sides=12)
        strut(ros, (px, 1.78, rz + 0.10), (px, 1.78, rz + 0.13), 0.15, 0.15, "blue-tick", sides=12)
        # White checkmark strokes
        strut(ros, (px - 0.08, 1.78, rz + 0.135), (px - 0.01, 1.71, rz + 0.135), 0.024, 0.024, "cream", sides=6)
        strut(ros, (px - 0.01, 1.71, rz + 0.135), (px + 0.10, 1.85, rz + 0.135), 0.024, 0.024, "cream", sides=6)
        # Hanging prize ribbon tails
        for sx in (-0.09, 0.09):
            ros.hull(box((px + sx - 0.045, 1.32, rz + 0.02), (px + sx + 0.045, 1.62, rz + 0.05)), "blue-tick")
    room.hotspot("rosettes", ros.finish("rosettes"), strict=False)


def build_velvet_rope_and_viral_corner(room: Room, wall: float) -> None:
    # 1. `hit_velvet-rope`: brass stanchions + draped velvet rope ("For verified only") on left
    vr = room.body()
    vz = wall + 0.65
    for sx in (-3.15, -2.15):
        strut(vr, (sx, 0.0, vz), (sx, 0.06, vz), 0.16, 0.14, "brass", sides=10)
        strut(vr, (sx, 0.06, vz), (sx, 0.94, vz), 0.028, 0.026, "gold", sides=8)
        strut(vr, (sx, 0.94, vz), (sx, 1.02, vz), 0.055, 0.055, "gold", sides=8)
    # Draped catenary rope between posts
    rope_pts = [
        (-3.15 + 1.0 * k / 6, 0.88 - 0.22 * math.sin(math.pi * k / 6), vz)
        for k in range(7)
    ]
    for a, b in zip(rope_pts, rope_pts[1:]):
        strut(vr, a, b, 0.026, 0.026, "velvet", sides=6)
    room.hotspot("velvet-rope", vr.finish("velvet-rope"), strict=False)

    # 2. `hit_viral`: literal sneezing lamp + box of tissues on a small side table on right!
    vl = room.body()
    vx, vz = 2.85, wall + 0.28
    # Side table
    vl.hull(box((vx - 0.34, 0.0, vz - 0.26), (vx + 0.34, 0.72, vz + 0.26)), "wood-dark")
    vl.hull(box((vx - 0.38, 0.72, vz - 0.30), (vx + 0.38, 0.78, vz + 0.30)), "wood-warm")
    # Slumped sneezing desk lamp with glowing nose bulb + drooping tissues!
    strut(vl, (vx - 0.14, 0.78, vz), (vx - 0.14, 0.84, vz), 0.12, 0.10, "chrome-dark", sides=10)
    strut(vl, (vx - 0.14, 0.84, vz), (vx - 0.20, 1.26, vz), 0.022, 0.020, "brass", sides=6)
    strut(vl, (vx - 0.20, 1.26, vz), (vx - 0.04, 1.44, vz + 0.06), 0.020, 0.020, "brass", sides=6)
    strut(vl, (vx - 0.04, 1.44, vz + 0.06), (vx + 0.06, 1.32, vz + 0.14), 0.06, 0.15, "red", sides=12)
    vl.hull(box((vx + 0.01, 1.26, vz + 0.12), (vx + 0.11, 1.36, vz + 0.20)), "bulbs")
    # Box of tissues sitting right beside the sneezing lamp
    vl.hull(box((vx + 0.04, 0.78, vz - 0.12), (vx + 0.32, 0.94, vz + 0.12)), "teal")
    vl.hull(box((vx + 0.12, 0.94, vz - 0.04), (vx + 0.24, 1.09, vz + 0.04)), "cream")
    vl_lbl = room.sign("viral-lbl", "VIRAL", "red", 0.14, (vx, 1.62, vz + 0.05), spacing=1.22)
    room.hotspot("viral", vl.finish("viral"), vl_lbl, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(
        entities=[
            ("kale-ie-jenner", -1.45, -1.95),
            ("pew-die-pie", -0.05, -1.95),
            ("kim-kar-dachshund", 1.35, -1.95),
        ]
    )
    room = Room("trending", ONLINE_COLOURS, content=fallback)
    body = room.body()
    wall, _ = build_online_base(room, body, wall_row=485)
    build_treadmill_and_scoreboard(room, body, wall)
    build_pedestals_and_rosettes(room, body, wall)
    body.finish("trending")

    build_velvet_rope_and_viral_corner(room, wall)
    tab_exit(room, "timeline", "trough", -2.55, -0.05, label="FEED")

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
