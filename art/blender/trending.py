"""Trending (`scene/trending`, #356): a treadmill for influencers (#352). Features a wide rolling-drum
stage treadmill with glowing speed chevrons (`hit_treadmill`), an overhead rising-arrows scoreboard,
three brass-trimmed pedestals with 16-pleat county-show blue-tick rosettes (`hit_rosettes`), a
brass-stanchion draped velvet rope barrier (`hit_velvet-rope`), a viral corner with an articulated
sneezing lamp & billowing tissue box (`hit_viral`), and a feeding-trough tab exit back to `timeline`
(`hit_timeline`).

    blender -b --factory-startup --python art/blender/trending.py -- \\
        --out frontend/public/models/scenes/trending.glb \\
        [--previews docs/screenshots/blender/trending]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import (
    ONLINE_COLOURS,
    build_online_base,
    ellipsoid,
    extrude_xy,
    lathe,
    online_content,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def build_treadmill_and_scoreboard(room: Room, body, wall: float) -> None:
    """`hit_treadmill`: wide rolling-drum stage treadmill with glowing speed stripes & ergonomic
    console + overhead rising-arrows scoreboard."""
    tm = room.body()
    tz = wall + 0.15
    x0, x1 = -2.15, 2.05
    # Heavy bevelled treadmill chassis + cylindrical front/back drive rollers + running deck
    tm.hull(box((x0 + 0.10, 0.0, tz - 0.54), (x1 - 0.10, 0.24, tz + 0.54)), "chrome-dark")
    for rx in (x0 + 0.10, x1 - 0.10):
        strut(tm, (rx, 0.13, tz - 0.52), (rx, 0.13, tz + 0.52), 0.13, 0.13, "chrome-light", sides=12)
        strut(tm, (rx, 0.13, tz - 0.54), (rx, 0.13, tz + 0.54), 0.05, 0.05, "brass", sides=10)
    tm.hull(box((x0 + 0.12, 0.22, tz - 0.45), (x1 - 0.12, 0.28, tz + 0.45)), "chrome-mid")
    # Glowing screen-glow speed stripes across the running belt
    for i in range(11):
        bx = x0 + 0.30 + i * 0.36
        if bx > x1 - 0.28:
            break
        tm.hull(box((bx - 0.042, 0.275, tz - 0.40), (bx + 0.042, 0.298, tz + 0.40)), "screen-glow" if i % 2 == 0 else "chrome-light")
    # Left & right tubular handrails with brass grips + angled digital speed console on left end
    for sx in (x0 + 0.10, x1 - 0.10):
        strut(tm, (sx, 0.24, tz + 0.44), (sx, 1.05, tz + 0.44), 0.030, 0.028, "chrome-light", sides=10)
        strut(tm, (sx, 0.24, tz - 0.44), (sx, 1.05, tz - 0.44), 0.030, 0.028, "chrome-light", sides=10)
        strut(tm, (sx, 1.05, tz - 0.44), (sx, 1.05, tz + 0.44), 0.032, 0.032, "brass", sides=10)
    tm.hull(box((x0 - 0.10, 0.96, tz - 0.34), (x0 + 0.26, 1.26, tz + 0.34)), "chrome-dark")
    tm.hull(box((x0 + 0.24, 1.12, tz - 0.24), (x0 + 0.29, 1.21, tz + 0.24)), "screen-glow")
    tm.hull(box((x0 + 0.24, 1.00, tz - 0.22), (x0 + 0.29, 1.08, tz + 0.05)), "red")
    room.hotspot("treadmill", tm.finish("treadmill"), strict=False)

    # Overhead scoreboard of rising arrows (mounted on main room body)
    sz = wall - 0.35
    body.hull(box((-2.18, 2.26, sz - 0.10), (2.08, 2.96, sz + 0.08)), "chrome-dark")
    body.hull(box((-2.11, 2.32, sz + 0.06), (2.01, 2.90, sz + 0.09)), "chrome-mid")
    body.hull(box((-2.20, 2.92, sz - 0.08), (2.10, 2.99, sz + 0.11)), "screen-glow")
    body.hull(box((-2.20, 2.23, sz - 0.08), (2.10, 2.28, sz + 0.10)), "brass")
    # Rising teal & Sign-gold trend bars on both ends
    for gx_base in (-1.92, 1.25):
        for k, h in enumerate((0.14, 0.24, 0.34, 0.46)):
            bx = gx_base + k * 0.14
            body.hull(box((bx, 2.40, sz + 0.085), (bx + 0.09, 2.40 + h, sz + 0.12)), "screen-glow" if k < 3 else "gold")
    room.sign("trending-hdr", "TRENDING", "gold", 0.34, (-0.05, 2.62, sz + 0.115), spacing=1.24)


def build_pedestals_and_rosettes(room: Room, body, wall: float) -> None:
    """Three stepped brass-trimmed influencer pedestals behind the treadmill (left free for
    influencers!) + 16-pleat county-show blue-tick rosettes (`hit_rosettes`) with swallowtail ribbons."""
    pz = wall - 0.72
    ped_xs = (-1.45, -0.05, 1.35)
    for px in ped_xs:
        body.hull(box((px - 0.48, 0.0, pz - 0.42), (px + 0.48, 0.08, pz + 0.42)), "chrome-dark")
        body.hull(box((px - 0.45, 0.08, pz - 0.39), (px + 0.45, 0.25, pz + 0.39)), "chrome-light")
        body.hull(box((px - 0.43, 0.24, pz - 0.37), (px + 0.43, 0.30, pz + 0.37)), "gold")

    # 16-pleat scalloped county-show blue-tick prize rosettes with V-notched swallowtail ribbons
    ros = room.body()
    rz = pz - 0.44
    for px in ped_xs:
        lathe(ros, px, rz, [(0.0, 0.16), (0.05, 0.14), (0.10, 0.06)], "chrome-dark", sides=10)
        strut(ros, (px, 0.08, rz), (px, 1.88, rz), 0.026, 0.024, "chrome-light", sides=8)
        # Scalloped 16-pleat rosette silhouette
        pleats = []
        for k in range(32):
            ang = 2.0 * math.pi * k / 32
            rad = 0.29 if k % 2 == 0 else 0.245
            pleats.append((px + rad * math.cos(ang), 1.78 + rad * math.sin(ang)))
        extrude_xy(ros, pleats, rz + 0.02, rz + 0.095, "blue-tick")
        strut(ros, (px, 1.78, rz + 0.085), (px, 1.78, rz + 0.118), 0.19, 0.19, "gold", sides=16)
        strut(ros, (px, 1.78, rz + 0.105), (px, 1.78, rz + 0.135), 0.155, 0.155, "blue-tick", sides=16)
        # Crisp white checkmark strokes
        strut(ros, (px - 0.08, 1.78, rz + 0.142), (px - 0.01, 1.71, rz + 0.142), 0.025, 0.025, "cream", sides=6)
        strut(ros, (px - 0.01, 1.71, rz + 0.142), (px + 0.10, 1.85, rz + 0.142), 0.025, 0.025, "cream", sides=6)
        # Twin V-notched swallowtail hanging prize ribbon tails
        for sx in (-0.095, 0.095):
            rx0, rx1 = px + sx - 0.052, px + sx + 0.052
            tail_poly = [
                (rx0, 1.26), (px + sx, 1.34), (rx1, 1.26),
                (rx1, 1.62), (rx0, 1.62),
            ]
            extrude_xy(ros, tail_poly, rz + 0.02, rz + 0.055, "blue-tick")
    room.hotspot("rosettes", ros.finish("rosettes"), strict=False)


def build_velvet_rope_and_viral_corner(room: Room, wall: float) -> None:
    # 1. `hit_velvet-rope`: turned brass stanchions with spherical ball finials & 12-seg velvet rope
    vr = room.body()
    vz = wall + 0.65
    for sx in (-3.15, -2.15):
        lathe(vr, sx, vz, [(0.0, 0.18), (0.04, 0.17), (0.09, 0.11), (0.12, 0.05)], "brass", sides=14)
        strut(vr, (sx, 0.10, vz), (sx, 0.94, vz), 0.028, 0.026, "gold", sides=10)
        lathe(vr, sx, vz, [(0.87, 0.055), (0.91, 0.055)], "brass", sides=10)
        ellipsoid(vr, (sx, 0.99, vz), (0.062, 0.062, 0.062), "gold", segs=12, rings=6)
    # Smooth 12-segment catenary draped velvet rope with brass end clasps
    rope_pts = [
        (-3.15 + 1.0 * k / 12, 0.89 - 0.24 * math.sin(math.pi * k / 12), vz)
        for k in range(13)
    ]
    for a, b in zip(rope_pts, rope_pts[1:]):
        strut(vr, a, b, 0.028, 0.028, "velvet", sides=8)
    for sx in (-3.08, -2.22):
        ellipsoid(vr, (sx, 0.87, vz), (0.038, 0.032, 0.032), "brass", segs=8, rings=4)
    room.hotspot("velvet-rope", vr.finish("velvet-rope"), strict=False)

    # 2. `hit_viral`: turned-leg side table + articulated sneezing lamp + billowing tissue box!
    vl = room.body()
    vx, vz = 2.85, wall + 0.28
    # Side table with turned corner legs & lower stretcher shelf
    for lx in (vx - 0.30, vx + 0.30):
        for lz in (vz - 0.22, vz + 0.22):
            strut(vl, (lx, 0.0, lz), (lx, 0.72, lz), 0.032, 0.038, "wood-dark", sides=8)
    vl.hull(box((vx - 0.32, 0.22, vz - 0.22), (vx + 0.32, 0.27, vz + 0.22)), "wood")
    vl.hull(box((vx - 0.38, 0.72, vz - 0.30), (vx + 0.38, 0.79, vz + 0.30)), "wood-warm")
    # Slumped articulated brass sneezing desk lamp with domed red shade & spherical glowing nose bulb!
    lathe(vl, vx - 0.14, vz, [(0.79, 0.13), (0.83, 0.12), (0.86, 0.07)], "chrome-dark", sides=12)
    strut(vl, (vx - 0.14, 0.85, vz), (vx - 0.20, 1.26, vz), 0.022, 0.020, "brass", sides=8)
    ellipsoid(vl, (vx - 0.20, 1.26, vz), (0.034, 0.034, 0.034), "gold", segs=8, rings=4)
    strut(vl, (vx - 0.20, 1.26, vz), (vx - 0.04, 1.45, vz + 0.06), 0.020, 0.020, "brass", sides=8)
    strut(vl, (vx - 0.04, 1.45, vz + 0.06), (vx + 0.07, 1.32, vz + 0.15), 0.055, 0.155, "red", sides=14)
    ellipsoid(vl, (vx + 0.07, 1.31, vz + 0.16), (0.060, 0.060, 0.060), "bulbs", segs=10, rings=5)
    # Bevelled teal tissue box + fluttering pleated cream tissue
    vl.hull(box((vx + 0.04, 0.79, vz - 0.12), (vx + 0.34, 0.95, vz + 0.12)), "teal")
    vl.hull(box((vx + 0.08, 0.945, vz - 0.06), (vx + 0.30, 0.96, vz + 0.06)), "chrome-dark")
    extrude_xy(
        vl,
        [(vx + 0.13, 0.95), (vx + 0.25, 0.95), (vx + 0.29, 1.11), (vx + 0.19, 1.08), (vx + 0.11, 1.13)],
        vz - 0.03,
        vz + 0.03,
        "cream",
    )
    vl_lbl = room.sign("viral-lbl", "VIRAL", "red", 0.14, (vx, 1.64, vz + 0.05), spacing=1.22)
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
