"""Trending (`scene/trending`, redesigned): a clean, dramatic twilight TV game-show / clout arena
with ZERO nonsensical viral lamp and ZERO foreground raycast overlaps!
- Wide, unobstructed walkable runway in front (`z = -0.82..0.0`).
- Left: Brass-stanchion VIP velvet rope (`hit_velvet-rope`) framing the live Punland Charts bay.
- Center-Back: Steel lighting trusses, diagonal teal & violet spotlight panels, Sign-gold
  "TRENDING" rising-bar marquee, elevated 3-lane motorized treadmill (`hit_treadmill`) with analog
  speed-dial console, and 3 giant county-show blue-tick prize rosettes (`hit_rosettes`).
- Far Right End of Treadmill: Dramatic open hinged trapdoor chute labeled "OLD NEWS" (`hit_old-news`)
  with caution stripes and discarded yesterday's fads tumbling down.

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
    ellipsoid,
    extrude_xy,
    lathe,
    online_content,
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

COLOURS = {
    **ONLINE_COLOURS,
    "stage-wall": "#343646",      # twilight TV studio slate backdrop
    "stage-truss": "#525568",     # steel overhead rigging trusses
    "stage-floor": "#545262",     # sleek studio runway tiles
    "stage-seam": "#3E3C4A",      # runway panel joints
    "spot-teal": "#5FA39A",       # teal spotlight accent
    "spot-violet": "#8A7FA8",     # violet spotlight accent
    "caution-gold": "#E3C58A",    # hazard stripe gold on OLD NEWS chute
}


def build_arena_shell(room: Room, body) -> float:
    """Twilight game-show studio shell, steel rigging trusses, overhead lights & TRENDING marquee."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 1.8
    right += 1.8
    back_shell = wall - 1.65
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.2

    # Wide unobstructed studio runway floor at y = 0 + front apron
    room.floor([(-12, wall - 1.4), (12, wall - 1.4), (12, FRONT), (-12, FRONT)], "stage-floor")
    body.plate([(-12, 0, FRONT), (12, 0, FRONT), (12, 0, 5.5), (-12, 0, 5.5)], "stage-floor", UP)
    for gx in range(-5, 6):
        body.plate([(gx * 1.1 - 0.015, 0.002, wall - 1.3), (gx * 1.1 + 0.015, 0.002, wall - 1.3),
                    (gx * 1.1 + 0.015, 0.002, FRONT), (gx * 1.1 - 0.015, 0.002, FRONT)], "stage-seam", UP)

    # Closed studio soundstage shell
    room.shell(body, left, right, back_shell, ceil_y, "stage-wall", floor="stage-floor", ceiling=None)
    body.plate([(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
                (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)], "chrome-dark", (0, -1, 0))
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "stage-wall")

    # Steel lighting trusses framing the stage
    tz = back_shell + 0.25
    for tx in (-2.4, 2.4):
        strut(body, (tx - 0.12, 0.0, tz), (tx - 0.12, ceil_y, tz), 0.032, 0.032, "stage-truss", sides=6)
        strut(body, (tx + 0.12, 0.0, tz), (tx + 0.12, ceil_y, tz), 0.032, 0.032, "stage-truss", sides=6)
        for ky in range(6):
            strut(body, (tx - 0.12, ky * 0.55, tz), (tx + 0.12, (ky + 1) * 0.55, tz), 0.016, 0.016, "stage-truss", sides=5)
    strut(body, (-4.2, 2.95, tz), (4.2, 2.95, tz), 0.042, 0.042, "stage-truss", sides=6)
    strut(body, (-4.2, 3.18, tz), (4.2, 3.18, tz), 0.042, 0.042, "stage-truss", sides=6)

    # Overhead studio spotlights cleanly below the TRENDING marquee
    for lx, col in ((-1.15, "spot-teal"), (0.05, "bulbs"), (1.25, "spot-violet")):
        bevel_box(body, (lx - 0.13, 2.42, tz + 0.06), (lx + 0.13, 2.64, tz + 0.24), "chrome-dark", bevel=0.012)
        ellipsoid(body, (lx, 2.43, tz + 0.18), (0.08, 0.06, 0.08), col, segs=8, rings=4)

    # Overhead gold-framed "TRENDING" marquee with rising bar-chart arrows
    mz = tz + 0.12
    bevel_box(body, (-1.85, 2.74, mz - 0.08), (1.95, 3.36, mz + 0.08), "gold", bevel=0.016)
    bevel_box(body, (-1.78, 2.80, mz + 0.04), (1.88, 3.30, mz + 0.12), "chrome-dark", bevel=0.010)
    for gx_base in (-1.58, 1.15):
        for k, h in enumerate((0.10, 0.18, 0.26, 0.34)):
            bx = gx_base + k * 0.12
            bevel_box(body, (bx, 2.86, mz + 0.10), (bx + 0.08, 2.86 + h, mz + 0.14), "screen-glow" if k < 3 else "gold", bevel=0.004)
    room.sign("trending-hdr", "TRENDING", "gold", 0.32, (0.05, 3.05, mz + 0.15), spacing=1.22)

    return wall


def build_treadmill_and_rosettes(room: Room, body, wall: float) -> None:
    """Elevated 3-lane stage treadmill pushed cleanly behind the foreground walkway (`hit_treadmill`)
    plus 3 giant scalloped blue-tick prize rosettes (`hit_rosettes`)."""
    # Pushed back cleanly so it never collides with foreground walking or raycasts!
    tz = wall - 0.52
    x0, x1 = -1.65, 1.95

    tm = room.body()
    # Heavy elevated treadmill platform + chrome rails + glowing speed chevrons
    bevel_box(tm, (x0, 0.0, tz - 0.46), (x1, 0.28, tz + 0.46), "chrome-dark", bevel=0.016)
    bevel_box(tm, (x0 + 0.06, 0.12, tz + 0.40), (x1 - 0.06, 0.26, tz + 0.49), "chrome-light", bevel=0.010)
    tm.hull(box((x0 + 0.16, 0.17, tz + 0.47), (x1 - 0.16, 0.21, tz + 0.50)), "screen-glow")
    bevel_box(tm, (x0 + 0.08, 0.24, tz - 0.38), (x1 - 0.08, 0.31, tz + 0.38), "chrome-mid", bevel=0.008)
    for i in range(8):
        bx = x0 + 0.30 + i * 0.42
        if bx > x1 - 0.24:
            break
        col = "screen-glow" if i % 2 == 0 else "chrome-light"
        rot_box(tm, (bx, 0.32, tz - 0.14), (0.06, 0.014, 0.30), (0, 26, 0), col, bevel=0.003)
        rot_box(tm, (bx, 0.32, tz + 0.14), (0.06, 0.014, 0.30), (0, -26, 0), col, bevel=0.003)
    # Chunky analog speed-dial control console on the left end of the treadmill
    cx = x0 - 0.22
    bevel_box(tm, (cx - 0.26, 0.0, tz - 0.34), (cx + 0.26, 1.04, tz + 0.34), "chrome-light", bevel=0.016)
    bevel_box(tm, (cx - 0.20, 0.68, tz + 0.28), (cx + 0.20, 0.96, tz + 0.38), "cream", bevel=0.008)
    ellipsoid(tm, (cx - 0.08, 0.52, tz + 0.36), (0.055, 0.055, 0.03), "red", segs=8, rings=3)
    ellipsoid(tm, (cx + 0.08, 0.52, tz + 0.36), (0.055, 0.055, 0.03), "gold", segs=8, rings=3)
    room.hotspot("treadmill", tm.finish("treadmill"), strict=False)

    # Three giant scalloped county-show blue-tick prize rosettes suspended cleanly above the 3 lanes!
    ros = room.body()
    rz = tz - 0.58
    for px, ry_ctr in ((-1.00, 1.88), (0.15, 2.02), (1.30, 1.88)):
        strut(ros, (px, ry_ctr + 0.28, rz), (px, 2.98, rz), 0.022, 0.022, "chrome-light", sides=6)
        pleats = [
            (px + (0.32 if k % 2 == 0 else 0.26) * math.cos(2 * math.pi * k / 32),
             ry_ctr + (0.32 if k % 2 == 0 else 0.26) * math.sin(2 * math.pi * k / 32))
            for k in range(32)
        ]
        extrude_xy(ros, pleats, rz + 0.02, rz + 0.09, "blue-tick")
        strut(ros, (px, ry_ctr, rz + 0.08), (px, ry_ctr, rz + 0.12), 0.20, 0.20, "gold", sides=16)
        strut(ros, (px, ry_ctr, rz + 0.11), (px, ry_ctr, rz + 0.14), 0.16, 0.16, "blue-tick", sides=16)
        strut(ros, (px - 0.08, ry_ctr, rz + 0.15), (px - 0.01, ry_ctr - 0.07, rz + 0.15), 0.026, 0.026, "cream", sides=6)
        strut(ros, (px - 0.01, ry_ctr - 0.07, rz + 0.15), (px + 0.10, ry_ctr + 0.07, rz + 0.15), 0.026, 0.026, "cream", sides=6)
        for sx in (-0.10, 0.10):
            tail_poly = [
                (px + sx - 0.055, ry_ctr - 0.54), (px + sx, ry_ctr - 0.45), (px + sx + 0.055, ry_ctr - 0.54),
                (px + sx + 0.055, ry_ctr - 0.16), (px + sx - 0.055, ry_ctr - 0.16),
            ]
            extrude_xy(ros, tail_poly, rz + 0.02, rz + 0.06, "blue-tick")
    room.hotspot("rosettes", ros.finish("rosettes"), strict=False)


def build_vip_and_old_news(room: Room, wall: float) -> None:
    """`hit_velvet-rope` on far left + dramatic open `hit_old-news` trapdoor chute at right end of treadmill!"""
    # 1. `hit_velvet-rope` at far left (-3.35..-2.35)
    vr = room.body()
    vz = wall + 0.25
    for sx in (-3.35, -2.35):
        lathe(vr, sx, vz, [(0.0, 0.18), (0.04, 0.17), (0.11, 0.06)], "brass", sides=12)
        strut(vr, (sx, 0.08, vz), (sx, 0.90, vz), 0.028, 0.026, "gold", sides=8)
        ellipsoid(vr, (sx, 0.95, vz), (0.06, 0.06, 0.06), "gold", segs=10, rings=5)
    rope_pts = [(-3.35 + 1.00 * k / 10, 0.85 - 0.22 * math.sin(math.pi * k / 10), vz) for k in range(11)]
    for a, b in zip(rope_pts, rope_pts[1:]):
        strut(vr, a, b, 0.028, 0.028, "velvet", sides=8)
    bevel_box(vr, (-3.02, 0.42, vz - 0.02), (-2.68, 0.59, vz + 0.02), "brass", bevel=0.008)
    vip_lbl = room.sign("vip-lbl", "VIP", "chrome-dark", 0.085, (-2.85, 0.505, vz + 0.035), spacing=1.2)
    room.hotspot("velvet-rope", vr.finish("velvet-rope"), vip_lbl, strict=False)

    # 2. `hit_old-news`: open hinged steel trapdoor chute right at the end of the treadmill!
    on = room.body()
    ox, oz = 2.68, wall - 0.46
    # Heavy steel chute hopper & dark void mouth
    bevel_box(on, (ox - 0.58, 0.0, oz - 0.48), (ox + 0.58, 0.44, oz + 0.48), "chrome-light", bevel=0.014)
    bevel_box(on, (ox - 0.46, 0.38, oz - 0.36), (ox + 0.46, 0.46, oz + 0.36), "chrome-dark", bevel=0.006)
    # Caution gold & dark hazard stripes across the front rim
    for k in range(5):
        hx = ox - 0.44 + k * 0.22
        bevel_box(on, (hx, 0.34, oz + 0.44), (hx + 0.11, 0.44, oz + 0.50), "caution-gold", bevel=0.003)
    # Wide-open hinged trapdoor lid tilted back with bold "OLD NEWS" signage!
    rot_box(on, (ox, 0.92, oz - 0.48), (1.06, 0.96, 0.08), (-12, 0, 0), "chrome-light", bevel=0.014)
    rot_box(on, (ox, 0.92, oz - 0.43), (0.94, 0.84, 0.04), (-12, 0, 0), "chrome-dark", bevel=0.008)
    # Discarded yesterday's trophy poking sideways out of the chute!
    rot_box(on, (ox + 0.16, 0.52, oz + 0.05), (0.14, 0.26, 0.14), (24, 15, -35), "brass", bevel=0.008)
    on_s1 = room.sign("old-news-1", "OLD", "gold", 0.24, (ox, 1.06, oz - 0.36), spacing=1.16)
    on_s2 = room.sign("old-news-2", "NEWS", "gold", 0.24, (ox, 0.78, oz - 0.32), spacing=1.16)
    room.hotspot("old-news", on.finish("old-news"), on_s1, on_s2, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(walkable_z=(-0.82, 0.0))
    room = Room("trending", COLOURS, content=fallback)
    body = room.body()
    wall = build_arena_shell(room, body)
    build_treadmill_and_rosettes(room, body, wall)
    body.finish("trending")

    build_vip_and_old_news(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
