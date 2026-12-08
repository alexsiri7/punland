"""The photo booth (`scene/photo-booth`, #355): a literal photography studio in the online world
(#352). Features a studio roller stand with painted Punland skyline backdrop (`hit_backdrop`), a
smooth circular hoop-of-bulbs ring light (`hit_ring-light`), bevelled coloured glass filter panes
plus a ceramic mug & fluted paper coffee filter on a pour-over stand (`hit_filters`), a vintage
accordion-bellows box camera on a brass-collared wooden tripod (`hit_camera`), a carved wooden
selfie stick with framed face (`hit_selfie-stick`), and a house tab exit back to `feed` (`hit_feed`).

    blender -b --factory-startup --python art/blender/photo-booth.py -- \\
        --out frontend/public/models/scenes/photo-booth.glb \\
        [--previews docs/screenshots/blender/photo-booth]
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
    lathe,
    online_content,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def build_backdrop(room: Room, wall: float) -> None:
    """`hit_backdrop`: studio roller stand with brass locking collars & painted Punland skyline
    with warm glowing dusk windows."""
    bd = room.body()
    bz = wall - 0.55
    # Twin studio T-stands with brass height collars & rolled top canvas drum
    for sx in (-1.95, 1.75):
        lathe(bd, sx, bz, [(0.0, 0.22), (0.05, 0.18), (0.10, 0.08)], "chrome-dark", sides=10)
        strut(bd, (sx, 0.08, bz), (sx, 2.55, bz), 0.032, 0.026, "chrome-light", sides=8)
        for cy in (1.10, 1.95):
            lathe(bd, sx, bz, [(cy, 0.046), (cy + 0.06, 0.046)], "brass", sides=10)
    strut(bd, (-2.08, 2.53, bz), (1.88, 2.53, bz), 0.044, 0.044, "brass", sides=10)
    # Canvas backdrop sheet + skyline silhouettes & warm glowing dusk windows
    bd.hull(box((-1.85, 0.06, bz - 0.03), (1.65, 2.50, bz + 0.03)), "depth-1")
    bd.hull(box((-1.82, 0.08, bz + 0.025), (1.62, 0.42, bz + 0.048)), "chrome-light")
    skyline = (
        (-1.65, -1.10, 1.55, "depth-2"),
        (-1.05, -0.45, 1.95, "depth-3"),
        (-0.40, 0.25, 1.72, "depth-2"),
        (0.30, 0.95, 2.08, "depth-3"),
        (1.00, 1.50, 1.62, "depth-2"),
    )
    for x0, x1, top, col in skyline:
        bd.hull(box((x0, 0.42, bz + 0.03), (x1, top, bz + 0.058)), col)
        # Bevelled rooftop parapet + warm glowing dusk windows
        bd.hull(box((x0 - 0.02, top - 0.04, bz + 0.035), (x1 + 0.02, top + 0.02, bz + 0.068)), "chrome-light")
        wx = 0.5 * (x0 + x1)
        for wy in (0.78, 1.18):
            if wy < top - 0.22:
                bd.hull(box((wx - 0.10, wy, bz + 0.055), (wx + 0.10, wy + 0.16, bz + 0.072)), "gold")
    lbl = room.sign("backdrop-lbl", "PUNLAND SKYLINE", "chrome-dark", 0.14, (-0.10, 2.34, bz + 0.068), spacing=1.2)
    room.hotspot("backdrop", bd.finish("backdrop"), lbl, strict=False)


def build_ring_light(room: Room, wall: float) -> None:
    """`hit_ring-light`: smooth 20-segment studio hoop of spherical glowing bulbs on a tripod."""
    rl = room.body()
    cx, cy, cz = -0.10, 1.55, wall + 0.05
    # Tripod legs with rubber feet + brass hub collar + central mast
    for deg in (90, 210, 330):
        a = math.radians(deg)
        strut(rl, (cx, 0.24, cz), (cx + 0.36 * math.cos(a), 0.0, cz + 0.36 * math.sin(a)), 0.020, 0.016, "chrome-dark", sides=8)
    lathe(rl, cx, cz, [(0.20, 0.052), (0.28, 0.052)], "brass", sides=10)
    strut(rl, (cx, 0.10, cz), (cx, cy - 0.62, cz), 0.028, 0.024, "chrome-light", sides=10)
    lathe(rl, cx, cz, [(cy - 0.68, 0.046), (cy - 0.60, 0.046)], "brass", sides=10)

    # Smooth 20-segment dark-chrome hoop + 16 spherical glowing vanity bulbs in brass sockets
    rad = 0.64
    segs = 20
    for k in range(segs):
        a0 = 2 * math.pi * k / segs
        a1 = 2 * math.pi * (k + 1) / segs
        p0 = (cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz)
        p1 = (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz)
        strut(rl, p0, p1, 0.036, 0.036, "chrome-dark", sides=8)
    for k in range(16):
        am = 2 * math.pi * k / 16
        bx, by = cx + rad * math.cos(am), cy + rad * math.sin(am)
        ellipsoid(rl, (bx, by, cz + 0.022), (0.044, 0.044, 0.026), "brass", segs=8, rings=3)
        ellipsoid(rl, (bx, by, cz + 0.052), (0.042, 0.042, 0.042), "bulbs", segs=10, rings=5)
    room.hotspot("ring-light", rl.finish("ring-light"), strict=False)


def build_filters(room: Room, wall: float) -> None:
    """`hit_filters`: four tall bevelled coloured glass filter panes on stands with brass corner
    brackets, plus a sculpted ceramic mug & fluted paper coffee filter on a side shelf."""
    fl = room.body()
    panes = (
        (-3.05, wall + 0.35, "teal"),
        (-2.55, wall + 0.15, "violet"),
        (-2.05, wall + 0.35, "clay"),
        (-1.55, wall + 0.15, "sepia"),
    )
    for fx, fz, col in panes:
        fl.hull(box((fx - 0.24, 0.0, fz - 0.12), (fx + 0.24, 0.08, fz + 0.12)), "wood-dark")
        # Bevelled timber gallery frame + brass corner brackets
        fl.hull(box((fx - 0.21, 0.08, fz - 0.035), (fx - 0.16, 1.72, fz + 0.035)), "wood")
        fl.hull(box((fx + 0.16, 0.08, fz - 0.035), (fx + 0.21, 1.72, fz + 0.035)), "wood")
        fl.hull(box((fx - 0.22, 1.66, fz - 0.04), (fx + 0.22, 1.73, fz + 0.04)), "wood-warm")
        for sx in (-0.19, 0.19):
            fl.hull(box((fx + sx - 0.03, 1.65, fz - 0.045), (fx + sx + 0.03, 1.74, fz + 0.045)), "brass")
        fl.hull(box((fx - 0.16, 0.12, fz - 0.014), (fx + 0.16, 1.66, fz + 0.014)), col)

    # Side shelf with turned corner legs, ceramic mug with handle, and fluted paper coffee filter cone!
    cx, cz = -2.30, wall + 0.65
    for lx in (cx - 0.24, cx + 0.24):
        for lz in (cz - 0.12, cz + 0.12):
            strut(fl, (lx, 0.0, lz), (lx, 0.72, lz), 0.032, 0.038, "wood-dark", sides=8)
    fl.hull(box((cx - 0.28, 0.24, cz - 0.14), (cx + 0.28, 0.30, cz + 0.14)), "wood")
    fl.hull(box((cx - 0.33, 0.72, cz - 0.19), (cx + 0.33, 0.79, cz + 0.19)), "wood-warm")
    # Smooth lathed ceramic mug + curved handle + fluted V60 paper filter cone
    lathe(fl, cx, cz, [(0.79, 0.085), (0.81, 0.092), (0.96, 0.094), (0.98, 0.088)], "clay", sides=14)
    strut(fl, (cx + 0.085, 0.94, cz), (cx + 0.145, 0.90, cz), 0.014, 0.014, "clay", sides=6)
    strut(fl, (cx + 0.145, 0.90, cz), (cx + 0.145, 0.85, cz), 0.014, 0.014, "clay", sides=6)
    strut(fl, (cx + 0.145, 0.85, cz), (cx + 0.085, 0.83, cz), 0.014, 0.014, "clay", sides=6)
    lathe(fl, cx, cz, [(0.96, 0.042), (1.03, 0.095), (1.16, 0.165), (1.18, 0.160)], "cream", sides=16)
    room.hotspot("filters", fl.finish("filters"), strict=False)


def build_camera_and_selfie_stick(room: Room, wall: float) -> None:
    # 1. `hit_camera`: vintage pleated-bellows box camera on brass-ferruled wooden tripod
    cam = room.body()
    cx, cz = 1.95, wall + 0.35
    for deg in (30, 150, 270):
        a = math.radians(deg)
        fx, fz = cx + 0.44 * math.cos(a), cz + 0.44 * math.sin(a)
        strut(cam, (cx, 1.04, cz), (fx, 0.0, fz), 0.028, 0.020, "wood", sides=8)
        strut(cam, (fx, 0.0, fz), (cx + 0.37 * math.cos(a), 0.14, cz + 0.37 * math.sin(a)), 0.026, 0.026, "brass", sides=8)
    lathe(cam, cx, cz, [(0.96, 0.10), (1.04, 0.16)], "brass", sides=12)
    # Camera mahogany & leather body with brass corner rails & focusing knob
    cam.hull(box((cx - 0.25, 1.02, cz - 0.26), (cx + 0.27, 1.54, cz + 0.26)), "chrome-dark")
    cam.hull(box((cx - 0.27, 1.04, cz - 0.27), (cx + 0.28, 1.10, cz + 0.27)), "brass")
    cam.hull(box((cx - 0.27, 1.48, cz - 0.27), (cx + 0.28, 1.55, cz + 0.27)), "brass")
    ellipsoid(cam, (cx + 0.02, 1.14, cz + 0.29), (0.055, 0.055, 0.030), "gold", segs=10, rings=4)
    # 4-fold pleated accordion bellows tapering toward the lens (-X)
    for k in range(4):
        bx0 = cx - 0.26 - (k + 1) * 0.058
        bx1 = cx - 0.26 - k * 0.058
        rad_y = 0.195 - k * 0.015
        rad_z = 0.195 - k * 0.015
        cam.hull(box((bx0, 1.28 - rad_y, cz - rad_z), (bx1, 1.28 + rad_y, cz + rad_z)), "wood-dark" if k % 2 == 0 else "chrome-mid")
    # Multi-ring brass lens barrel + teal objective glass + lens hood
    strut(cam, (cx - 0.48, 1.28, cz), (cx - 0.56, 1.28, cz), 0.135, 0.125, "brass", sides=14)
    strut(cam, (cx - 0.56, 1.28, cz), (cx - 0.65, 1.28, cz), 0.115, 0.128, "chrome-dark", sides=14)
    strut(cam, (cx - 0.64, 1.28, cz), (cx - 0.67, 1.28, cz), 0.098, 0.098, "screen-glow", sides=14)
    # Parabolic brass flash reflector dish + spherical glowing flash bulb on top
    strut(cam, (cx, 1.54, cz), (cx, 1.78, cz), 0.022, 0.022, "chrome-light", sides=8)
    strut(cam, (cx + 0.04, 1.86, cz), (cx - 0.09, 1.86, cz), 0.06, 0.17, "brass", sides=14)
    ellipsoid(cam, (cx - 0.07, 1.86, cz), (0.065, 0.065, 0.065), "bulbs", segs=10, rings=5)
    room.hotspot("camera", cam.finish("camera"), strict=False)

    # 2. `hit_selfie-stick`: carved knotted wooden stick leaning in corner with framed smiling face
    ss = room.body()
    sx, sz = 3.05, wall + 0.20
    strut(ss, (sx - 0.16, 0.0, sz + 0.22), (sx + 0.02, 0.85, sz + 0.02), 0.062, 0.052, "wood", sides=10)
    strut(ss, (sx + 0.02, 0.85, sz + 0.02), (sx + 0.18, 1.66, sz - 0.18), 0.052, 0.044, "wood-warm", sides=10)
    # Little wooden branch knot + brass phone clamp holding the drawn face card!
    strut(ss, (sx - 0.03, 0.62, sz + 0.08), (sx - 0.12, 0.72, sz + 0.10), 0.025, 0.015, "wood-dark", sides=6)
    fx, fy, fz = sx + 0.12, 1.38, sz - 0.05
    ss.hull(box((fx - 0.15, fy - 0.17, fz - 0.04), (fx + 0.15, fy + 0.17, fz + 0.03)), "brass")
    ss.hull(box((fx - 0.125, fy - 0.145, fz - 0.02), (fx + 0.125, fy + 0.145, fz + 0.048)), "paper")
    for dx in (-0.05, 0.05):
        ellipsoid(ss, (fx + dx, fy + 0.04, fz + 0.054), (0.022, 0.024, 0.014), "chrome-dark", segs=8, rings=4)
    ss.hull(box((fx - 0.065, fy - 0.08, fz + 0.044), (fx + 0.065, fy - 0.045, fz + 0.062)), "red")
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
