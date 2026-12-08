"""Trending (`scene/trending`, #356, quality pass #636): a treadmill for influencers (#352). Features
a wide rolling-drum stage treadmill with bevelled chrome-light rails and glowing speed chevrons
(`hit_treadmill`), a ceiling-rigged overhead rising-arrows scoreboard, a stepped 1st/2nd/3rd
brass-trimmed influencer rostrum with 16-pleat county-show blue-tick rosettes (`hit_rosettes`), a
brass-stanchion draped velvet rope VIP barrier (`hit_velvet-rope`), a viral corner with an
articulated sneezing lamp, sneeze puff & billowing tissue box (`hit_viral`), and a feeding-trough
tab exit back to `timeline` (`hit_timeline`).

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
    bevel_box,
    build_online_base,
    ellipsoid,
    extrude_xy,
    lathe,
    online_content,
    rot_box,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def build_treadmill_and_scoreboard(room: Room, body, wall: float) -> None:
    """`hit_treadmill`: wide rolling-drum stage treadmill with bright chrome-light side trim,
    glowing speed chevrons & ergonomic digital console + ceiling-rigged rising-arrows scoreboard."""
    tm = room.body()
    tz = wall + 0.15
    x0, x1 = -2.15, 2.05

    # Heavy bevelled treadmill chassis + contrasting chrome-light side rails & glowing runner accent
    bevel_box(tm, (x0 + 0.10, 0.03, tz - 0.54), (x1 - 0.10, 0.24, tz + 0.54), "chrome-dark", bevel=0.018)
    for fx in (x0 + 0.25, -0.05, x1 - 0.25):
        for fz in (tz - 0.46, tz + 0.46):
            lathe(tm, fx, fz, [(0.0, 0.085), (0.04, 0.075)], "chrome-light", sides=10, smooth=False)
    # Crisp front & back side rails in chrome-light + screen-glow racing stripe so chassis pops off floor!
    bevel_box(tm, (x0 + 0.08, 0.13, tz + 0.49), (x1 - 0.08, 0.26, tz + 0.575), "chrome-light", bevel=0.012)
    bevel_box(tm, (x0 + 0.08, 0.13, tz - 0.575), (x1 - 0.08, 0.26, tz - 0.49), "chrome-light", bevel=0.012)
    tm.hull(box((x0 + 0.18, 0.175, tz + 0.562), (x1 - 0.18, 0.212, tz + 0.588)), "screen-glow")
    # Cylindrical ribbed front/back drive rollers with brass axle hubs
    for rx in (x0 + 0.10, x1 - 0.10):
        strut(tm, (rx, 0.145, tz - 0.52), (rx, 0.145, tz + 0.52), 0.135, 0.135, "chrome-light", sides=14)
        strut(tm, (rx, 0.145, tz - 0.585), (rx, 0.145, tz + 0.585), 0.052, 0.052, "brass", sides=10)
    # Running belt deck + crisp glowing angled speed chevrons (>>>) running along the belt!
    bevel_box(tm, (x0 + 0.12, 0.22, tz - 0.46), (x1 - 0.12, 0.285, tz + 0.46), "chrome-mid", bevel=0.008)
    for i in range(9):
        bx = x0 + 0.38 + i * 0.42
        if bx > x1 - 0.34:
            break
        col = "screen-glow" if i % 2 == 0 else "chrome-light"
        rot_box(tm, (bx, 0.292, tz - 0.17), (0.065, 0.018, 0.36), (0, 26, 0), col, bevel=0.003)
        rot_box(tm, (bx, 0.292, tz + 0.17), (0.065, 0.018, 0.36), (0, -26, 0), col, bevel=0.003)

    # Left & right tubular handrails with brass joints + angled digital speed console on left end
    for sx in (x0 + 0.10, x1 - 0.10):
        strut(tm, (sx, 0.24, tz + 0.46), (sx, 1.05, tz + 0.46), 0.032, 0.028, "chrome-light", sides=10)
        strut(tm, (sx, 0.24, tz - 0.46), (sx, 1.05, tz - 0.46), 0.032, 0.028, "chrome-light", sides=10)
        strut(tm, (sx, 1.05, tz - 0.46), (sx, 1.05, tz + 0.46), 0.034, 0.034, "brass", sides=10)
        for hz in (tz - 0.46, tz + 0.46):
            ellipsoid(tm, (sx, 1.05, hz), (0.044, 0.044, 0.044), "gold", segs=8, rings=4)
    # Sleek bevelled digital console housing with readout bars & red emergency stop button
    bevel_box(tm, (x0 - 0.12, 0.94, tz - 0.38), (x0 + 0.28, 1.30, tz + 0.38), "chrome-dark", bevel=0.018)
    bevel_box(tm, (x0 + 0.24, 0.98, tz - 0.33), (x0 + 0.30, 1.26, tz + 0.33), "chrome-light", bevel=0.008)
    bevel_box(tm, (x0 + 0.28, 1.12, tz - 0.28), (x0 + 0.32, 1.23, tz + 0.28), "screen-glow", bevel=0.004)
    bevel_box(tm, (x0 + 0.28, 1.00, tz - 0.24), (x0 + 0.33, 1.08, tz + 0.04), "red", bevel=0.006)
    ellipsoid(tm, (x0 + 0.31, 1.04, tz + 0.18), (0.028, 0.032, 0.032), "gold", segs=8, rings=4)
    room.hotspot("treadmill", tm.finish("treadmill"), strict=False)

    # Overhead ceiling-rigged scoreboard of rising arrows (mounted on main room body)
    sz = wall - 0.35
    # Twin rigging trusses suspending the scoreboard from the ceiling void (no floating in mid-air!)
    for rx_rig in (-1.65, 1.55):
        strut(body, (rx_rig, 2.96, sz), (rx_rig, 4.45, sz), 0.034, 0.034, "chrome-light", sides=8)
        lathe(body, rx_rig, sz, [(2.94, 0.068), (3.02, 0.056)], "brass", sides=10, smooth=False)
    bevel_box(body, (-2.22, 2.24, sz - 0.12), (2.12, 2.98, sz + 0.085), "chrome-dark", bevel=0.018)
    bevel_box(body, (-2.14, 2.31, sz + 0.062), (2.04, 2.91, sz + 0.098), "chrome-mid", bevel=0.008)
    bevel_box(body, (-2.24, 2.93, sz - 0.09), (2.14, 3.01, sz + 0.12), "screen-glow", bevel=0.010)
    bevel_box(body, (-2.24, 2.21, sz - 0.09), (2.14, 2.275, sz + 0.115), "brass", bevel=0.010)
    # Rising teal & Sign-gold trend bars topped with pointed upward arrowheads on both ends!
    for gx_base in (-1.94, 1.24):
        for k, h in enumerate((0.14, 0.23, 0.33, 0.44)):
            bx = gx_base + k * 0.145
            col = "screen-glow" if k < 3 else "gold"
            bevel_box(body, (bx, 2.37, sz + 0.090), (bx + 0.095, 2.37 + h, sz + 0.128), col, bevel=0.005)
            # Crisp upward chevron/arrowhead crowning each rising bar
            if k >= 2:
                top_y = 2.37 + h
                extrude_xy(
                    body,
                    [(bx - 0.025, top_y - 0.01), (bx + 0.120, top_y - 0.01), (bx + 0.0475, top_y + 0.085)],
                    sz + 0.092,
                    sz + 0.132,
                    col,
                )
    room.sign("trending-hdr", "TRENDING", "gold", 0.35, (-0.05, 2.62, sz + 0.120), spacing=1.24)


def build_pedestals_and_rosettes(room: Room, body, wall: float) -> None:
    """Cohesive stepped 1st/2nd/3rd brass-trimmed influencer rostrum behind the treadmill +
    16-pleat county-show blue-tick prize rosettes (`hit_rosettes`) with swallowtail ribbons."""
    pz = wall - 0.72
    # Stepped winner's podium tiers (2nd on left, 1st tallest in center, 3rd on right)
    peds = ((-1.45, 0.30, "2"), (-0.05, 0.40, "1"), (1.35, 0.26, "3"))
    for px, top_h, rank in peds:
        bevel_box(body, (px - 0.50, 0.0, pz - 0.44), (px + 0.50, 0.08, pz + 0.44), "chrome-dark", bevel=0.012)
        bevel_box(body, (px - 0.46, 0.075, pz - 0.40), (px + 0.46, top_h - 0.055, pz + 0.40), "chrome-light", bevel=0.012)
        bevel_box(body, (px - 0.48, top_h - 0.06, pz - 0.42), (px + 0.48, top_h, pz + 0.42), "gold", bevel=0.010)
        # Subtle glowing teal accent strip across front of each rostrum step
        body.hull(box((px - 0.36, 0.085, pz + 0.39), (px + 0.36, 0.115, pz + 0.415)), "screen-glow")
        room.sign(f"podium-rank-{rank}", rank, "chrome-dark", 0.13, (px, top_h * 0.52, pz + 0.418))

    # 16-pleat scalloped county-show blue-tick prize rosettes with gold-piped swallowtail ribbons
    ros = room.body()
    rz = pz - 0.44
    for px, top_h, _ in peds:
        ry_ctr = 1.74 + (top_h - 0.30) * 1.4
        lathe(ros, px, rz, [(0.0, 0.18), (0.04, 0.16), (0.10, 0.07)], "chrome-dark", sides=12)
        lathe(ros, px, rz, [(0.09, 0.075), (0.14, 0.065)], "brass", sides=10, smooth=False)
        strut(ros, (px, 0.12, rz), (px, ry_ctr + 0.12, rz), 0.028, 0.026, "chrome-light", sides=8)
        # Outer 16-pleat scalloped blue-tick rosette + inner brass scalloped ring
        pleats = []
        for k in range(32):
            ang = 2.0 * math.pi * k / 32
            rad = 0.305 if k % 2 == 0 else 0.252
            pleats.append((px + rad * math.cos(ang), ry_ctr + rad * math.sin(ang)))
        extrude_xy(ros, pleats, rz + 0.02, rz + 0.095, "blue-tick")
        strut(ros, (px, ry_ctr, rz + 0.088), (px, ry_ctr, rz + 0.122), 0.20, 0.20, "gold", sides=18)
        strut(ros, (px, ry_ctr, rz + 0.110), (px, ry_ctr, rz + 0.142), 0.162, 0.162, "blue-tick", sides=18)
        # Crisp white checkmark strokes
        strut(ros, (px - 0.085, ry_ctr, rz + 0.150), (px - 0.012, ry_ctr - 0.072, rz + 0.150), 0.026, 0.026, "cream", sides=6)
        strut(ros, (px - 0.012, ry_ctr - 0.072, rz + 0.150), (px + 0.105, ry_ctr + 0.074, rz + 0.150), 0.026, 0.026, "cream", sides=6)
        # Twin V-notched swallowtail hanging prize ribbon tails with gold piping stripe
        for sx in (-0.10, 0.10):
            rx0, rx1 = px + sx - 0.056, px + sx + 0.056
            tail_poly = [
                (rx0, ry_ctr - 0.54), (px + sx, ry_ctr - 0.45), (rx1, ry_ctr - 0.54),
                (rx1, ry_ctr - 0.16), (rx0, ry_ctr - 0.16),
            ]
            extrude_xy(ros, tail_poly, rz + 0.018, rz + 0.056, "blue-tick")
            ros.hull(box((px + sx - 0.010, ry_ctr - 0.44, rz + 0.050), (px + sx + 0.010, ry_ctr - 0.18, rz + 0.064)), "gold")
    room.hotspot("rosettes", ros.finish("rosettes"), strict=False)


def build_velvet_rope_and_viral_corner(room: Room, wall: float) -> None:
    # 1. `hit_velvet-rope`: turned brass stanchions with spherical ball finials, 12-seg velvet rope & VIP tag
    vr = room.body()
    vz = wall + 0.65
    for sx in (-3.20, -2.18):
        lathe(vr, sx, vz, [(0.0, 0.195), (0.035, 0.185), (0.085, 0.12), (0.125, 0.055)], "brass", sides=14)
        strut(vr, (sx, 0.10, vz), (sx, 0.94, vz), 0.030, 0.028, "gold", sides=10)
        lathe(vr, sx, vz, [(0.86, 0.058), (0.91, 0.058)], "brass", sides=10, smooth=False)
        ellipsoid(vr, (sx, 0.99, vz), (0.066, 0.066, 0.066), "gold", segs=12, rings=6)
    rope_pts = [
        (-3.20 + 1.02 * k / 12, 0.89 - 0.24 * math.sin(math.pi * k / 12), vz)
        for k in range(13)
    ]
    for a, b in zip(rope_pts, rope_pts[1:]):
        strut(vr, a, b, 0.030, 0.030, "velvet", sides=8)
    for sx in (-3.12, -2.26):
        ellipsoid(vr, (sx, 0.87, vz), (0.040, 0.034, 0.034), "brass", segs=8, rings=4)
    # Hanging brass VIP plaque dangling from the middle of the velvet rope
    bevel_box(vr, (-2.85, 0.44, vz - 0.018), (-2.53, 0.61, vz + 0.022), "brass", bevel=0.008)
    bevel_box(vr, (-2.82, 0.465, vz + 0.012), (-2.56, 0.585, vz + 0.030), "chrome-dark", bevel=0.004)
    vip_lbl = room.sign("vip-lbl", "VIP", "gold", 0.085, (-2.69, 0.525, vz + 0.040), spacing=1.2)
    room.hotspot("velvet-rope", vr.finish("velvet-rope"), vip_lbl, strict=False)

    # 2. `hit_viral`: bevelled side table + articulated sneezing lamp + sneeze puff + tissues!
    vl = room.body()
    vx, vz = 2.86, wall + 0.28
    # Turned-leg side table with bevelled apron, lower stretcher shelf & tabletop
    for lx in (vx - 0.32, vx + 0.32):
        for lz in (vz - 0.23, vz + 0.23):
            strut(vl, (lx, 0.0, lz), (lx, 0.72, lz), 0.032, 0.038, "wood-dark", sides=8)
    bevel_box(vl, (vx - 0.33, 0.21, vz - 0.23), (vx + 0.33, 0.265, vz + 0.23), "wood", bevel=0.008)
    bevel_box(vl, (vx - 0.34, 0.64, vz - 0.24), (vx + 0.34, 0.72, vz + 0.24), "wood-dark", bevel=0.008)
    bevel_box(vl, (vx - 0.41, 0.715, vz - 0.32), (vx + 0.41, 0.795, vz + 0.32), "wood-warm", bevel=0.014)

    # Slumped articulated brass sneezing desk lamp with domed red shade, nose bulb & comic sneeze puff!
    lathe(vl, vx - 0.16, vz, [(0.795, 0.14), (0.835, 0.13), (0.87, 0.072)], "chrome-dark", sides=12)
    strut(vl, (vx - 0.16, 0.86, vz), (vx - 0.22, 1.26, vz), 0.022, 0.020, "brass", sides=8)
    strut(vl, (vx - 0.12, 0.86, vz), (vx - 0.18, 1.24, vz), 0.012, 0.012, "chrome-light", sides=6)
    ellipsoid(vl, (vx - 0.22, 1.26, vz), (0.038, 0.038, 0.038), "gold", segs=8, rings=4)
    strut(vl, (vx - 0.22, 1.26, vz), (vx - 0.05, 1.46, vz + 0.06), 0.022, 0.020, "brass", sides=8)
    strut(vl, (vx - 0.05, 1.46, vz + 0.06), (vx + 0.07, 1.32, vz + 0.16), 0.056, 0.165, "red", sides=14)
    ellipsoid(vl, (vx + 0.07, 1.31, vz + 0.17), (0.064, 0.064, 0.064), "bulbs", segs=10, rings=5)
    # Sculpted comic sneeze puff bursts shooting from the sneezing lamp toward the tissues!
    for px_s, py_s, pz_s, rad_s in (
        (vx + 0.16, 1.24, vz + 0.21, 0.032),
        (vx + 0.23, 1.19, vz + 0.23, 0.024),
        (vx + 0.14, 1.17, vz + 0.23, 0.020),
    ):
        ellipsoid(vl, (px_s, py_s, pz_s), (rad_s, rad_s * 0.8, rad_s * 0.8), "cream", segs=8, rings=4, smooth=False)

    # Bevelled teal tissue box + fluttering pleated cream tissue + crumpled tissues on table & floor
    bevel_box(vl, (vx + 0.04, 0.795, vz - 0.13), (vx + 0.36, 0.96, vz + 0.13), "teal", bevel=0.014)
    bevel_box(vl, (vx + 0.09, 0.955, vz - 0.06), (vx + 0.31, 0.972, vz + 0.06), "chrome-dark", bevel=0.004)
    extrude_xy(
        vl,
        [(vx + 0.13, 0.96), (vx + 0.26, 0.96), (vx + 0.31, 1.13), (vx + 0.20, 1.09), (vx + 0.11, 1.15)],
        vz - 0.032,
        vz + 0.032,
        "cream",
    )
    # Crumpled used tissues scattered by the box & on the floor beside the table
    for cx_t, cy_t, cz_t, sc_t in (
        (vx - 0.30, 0.825, vz + 0.18, 0.055),
        (vx + 0.44, 0.042, vz + 0.22, 0.065),
        (vx + 0.26, 0.038, vz + 0.34, 0.052),
    ):
        ellipsoid(vl, (cx_t, cy_t, cz_t), (sc_t, sc_t * 0.65, sc_t * 0.85), "cream", segs=6, rings=3, smooth=False)

    # High-contrast bevelled plaque for VIRAL sign so it pops cleanly against the dark screen void!
    bevel_box(vl, (vx - 0.38, 1.56, vz - 0.02), (vx + 0.38, 1.80, vz + 0.042), "red", bevel=0.012)
    bevel_box(vl, (vx - 0.345, 1.59, vz + 0.025), (vx + 0.345, 1.77, vz + 0.056), "chrome-dark", bevel=0.006)
    vl_lbl = room.sign("viral-lbl", "VIRAL", "gold", 0.145, (vx, 1.68, vz + 0.068), spacing=1.24)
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
