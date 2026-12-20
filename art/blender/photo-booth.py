"""The Photo Studio (`scene/photo-booth`, redesigned): a warm backstage fake-glam vanity loft!
Blends exposed brick, timber rafters, Hollywood-bulb vanity mirror, and sequined wardrobe rack
with hilariously fake cutout sets: a clearly taped-up cardboard "PRIVATE JET" & Punland Skyline
backdrop propped on struts & sandbags (`hit_backdrop`), giant glowing cartwheel ring light
(`hit_ring-light`), tall stained-glass gel filter panes + steaming pour-over coffee filter
(`hit_filters`), vintage pleated-bellows tripod camera (`hit_camera`), and literal gnarled wooden
branch selfie stick (`hit_selfie-stick`). Choosing a filter applies a live color tint to the screen!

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
    "loft-brick": "#7E4B40",     # warm exposed attic studio brick
    "loft-plaster": "#DDD4C4",   # bright cream studio plaster back wall
    "loft-floor": "#8C6544",     # warm studio timber floorboards
    "cardboard": "#B89362",      # raw corrugated cardboard edge of fake set!
    "tape": "#E8DFC8",           # masking tape holding the fake set together
    "jet-wall": "#E4DDD0",       # fake private jet interior wall
    "jet-seat": "#CBBFA8",       # painted luxury leather plane seat
    "jet-sky": "#8BAEB6",        # painted blue sky through cardboard plane windows
    "mirror-glass": "#C6DCD8",   # vanity mirror glass
}


def build_loft_shell(room: Room, body) -> float:
    """Warm attic loft with timber rafters, brick side walls, Hollywood mirror, wardrobe rack & floor tape."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 1.6
    right += 1.6
    back_shell = wall - 1.35
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.2

    # Flat studio timber floor at y = 0 + apron
    room.floor([(-12, wall - 1.2), (12, wall - 1.2), (12, FRONT), (-12, FRONT)], "loft-floor")
    body.plate([(-12, 0, FRONT), (12, 0, FRONT), (12, 0, 5.5), (-12, 0, 5.5)], "loft-floor", UP)

    # Masking-tape X-marks on the floor for band staging!
    for mx, mz, col in ((-0.95, -0.45, "tape"), (0.05, -0.32, "red"), (1.05, -0.45, "tape")):
        rot_box(body, (mx, 0.005, mz), (0.24, 0.006, 0.036), (0, 45, 0), col)
        rot_box(body, (mx, 0.005, mz), (0.24, 0.006, 0.036), (0, -45, 0), col)

    # Closed studio loft shell (plaster back wall, brick side walls, timber rafter ceiling)
    room.shell(body, left, right, back_shell, ceil_y, "loft-brick", floor="loft-floor", ceiling=None)
    body.plate([(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
                (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)], "wood-dark", (0, -1, 0))
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "loft-plaster")

    # Exposed timber attic rafters & hanging studio barn-door lamps
    for rx in (-3.2, -1.6, 0.0, 1.6, 3.2):
        strut(body, (rx, 3.05, back_shell), (rx, 3.05, room.front - 1.0), 0.075, 0.075, "wood-dark", sides=6)
    bevel_box(body, (left, 2.95, back_shell), (right, 3.16, back_shell + 0.22), "wood-dark", bevel=0.014)
    for lx in (-2.0, 2.0):
        strut(body, (lx, 2.66, wall - 0.25), (lx, 3.12, wall - 0.25), 0.022, 0.022, "chrome-dark", sides=6)
        bevel_box(body, (lx - 0.16, 2.48, wall - 0.42), (lx + 0.16, 2.70, wall - 0.10), "chrome-dark", bevel=0.012)
        ellipsoid(body, (lx, 2.52, wall - 0.08), (0.10, 0.09, 0.05), "bulbs", segs=8, rings=4)

    # Glowing Hollywood-bulb vanity mirror & dressing table tucked on far left
    vx, vz = -3.45, wall - 0.55
    bevel_box(body, (vx - 0.45, 0.0, vz - 0.26), (vx + 0.45, 0.78, vz + 0.26), "wood", bevel=0.012)
    bevel_box(body, (vx - 0.42, 0.80, vz - 0.08), (vx + 0.42, 2.04, vz + 0.06), "wood-warm", bevel=0.014)
    bevel_box(body, (vx - 0.34, 0.88, vz + 0.04), (vx + 0.34, 1.96, vz + 0.09), "mirror-glass", bevel=0.006)
    for by in (0.98, 1.32, 1.66, 1.94):
        for bx_off in (-0.36, 0.36):
            ellipsoid(body, (vx + bx_off, by, vz + 0.09), (0.032, 0.032, 0.024), "bulbs", segs=6, rings=3)

    # Wardrobe clothes rail with colorful stage jackets tucked back-left behind the fake jet set
    wx, wz = -2.25, wall - 0.95
    strut(body, (wx - 0.52, 0.0, wz), (wx - 0.52, 1.72, wz), 0.024, 0.022, "chrome-light", sides=8)
    strut(body, (wx + 0.52, 0.0, wz), (wx + 0.52, 1.72, wz), 0.024, 0.022, "chrome-light", sides=8)
    strut(body, (wx - 0.54, 1.70, wz), (wx + 0.54, 1.70, wz), 0.024, 0.024, "chrome-light", sides=8)
    for idx, col in enumerate(("teal", "gold", "violet", "red", "blue-tick")):
        jx = wx - 0.36 + idx * 0.18
        bevel_box(body, (jx - 0.075, 0.96, wz - 0.08), (jx + 0.075, 1.62, wz + 0.08), col, bevel=0.012)

    return wall


def build_fake_backdrop(room: Room, wall: float) -> None:
    """`hit_backdrop`: hilariously taped-up cardboard fake 'PRIVATE JET' luxury cutout propped up
    by wooden struts and sandbags, showing its raw cardboard edges & masking tape!"""
    bd = room.body()
    bz = wall - 0.62
    # Raw corrugated cardboard cutout backing with visible masking tape strips!
    bevel_box(bd, (-1.62, 0.04, bz - 0.05), (1.42, 2.38, bz + 0.03), "cardboard", bevel=0.008)
    # Wooden rear A-frame props & heavy sandbags holding the cardboard upright
    for sx in (-1.45, 1.25):
        strut(bd, (sx, 0.0, bz - 0.55), (sx, 2.05, bz - 0.04), 0.036, 0.032, "wood", sides=6)
        ellipsoid(bd, (sx + (0.18 if sx > 0 else -0.18), 0.14, bz + 0.06), (0.20, 0.13, 0.14), "paper", segs=8, rings=4, smooth=False)
    # Masking tape strips slapped across the cardboard corners
    for tx, ty, ang in ((-1.56, 2.08, 12), (-0.82, 2.36, -4), (0.68, 2.36, 7), (1.36, 1.98, -14)):
        rot_box(bd, (tx, ty, bz + 0.048), (0.26, 0.075, 0.014), (0, 0, ang), "tape", bevel=0.002)

    # Painted fake "PRIVATE JET" interior panel pasted onto the cardboard
    bevel_box(bd, (-1.42, 0.14, bz + 0.02), (1.22, 2.24, bz + 0.055), "jet-wall", bevel=0.006)
    # Two rounded-feel oval airplane windows showing painted Punland Skyline & clouds!
    for wx in (-0.68, 0.48):
        bevel_box(bd, (wx - 0.34, 1.04, bz + 0.045), (wx + 0.34, 1.82, bz + 0.072), "chrome-light", bevel=0.024)
        bevel_box(bd, (wx - 0.27, 1.11, bz + 0.062), (wx + 0.27, 1.75, bz + 0.082), "jet-sky", bevel=0.018)
        # Painted Punland towers visible through plane windows
        bevel_box(bd, (wx - 0.20, 1.12, bz + 0.076), (wx - 0.04, 1.52, bz + 0.090), "depth-3", bevel=0.004)
        bevel_box(bd, (wx + 0.02, 1.12, bz + 0.076), (wx + 0.18, 1.42, bz + 0.090), "depth-2", bevel=0.004)
    # Painted cream leather private-jet armchairs along bottom half
    for ax in (-1.08, 0.92):
        bevel_box(bd, (ax - 0.28, 0.18, bz + 0.05), (ax + 0.28, 1.16, bz + 0.08), "jet-seat", bevel=0.014)
    lbl = room.sign("backdrop-lbl", "PRIVATE JET", "wood-dark", 0.14, (-0.10, 2.22, bz + 0.08), spacing=1.22)
    room.hotspot("backdrop", bd.finish("backdrop"), lbl, strict=False)


def build_studio_props(room: Room, wall: float) -> None:
    """`hit_ring-light`, `hit_filters` (stained-glass screen + coffee filter), `hit_camera`, `hit_selfie-stick`."""
    # 1. `hit_ring-light`: cartwheel Hollywood-bulb ring light suspended overhead / on tripod!
    rl = room.body()
    cx, cy, cz = 0.05, 1.62, wall + 0.04
    for deg in (90, 210, 330):
        a = math.radians(deg)
        strut(rl, (cx, 0.28, cz), (cx + 0.34 * math.cos(a), 0.0, cz + 0.34 * math.sin(a)), 0.018, 0.015, "chrome-dark", sides=8)
    strut(rl, (cx, 0.10, cz), (cx, cy - 0.56, cz), 0.026, 0.022, "brass", sides=10)
    rad = 0.56
    for k in range(18):
        a0, a1 = 2 * math.pi * k / 18, 2 * math.pi * (k + 1) / 18
        strut(rl, (cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz),
              (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz), 0.036, 0.036, "chrome-dark", sides=8)
    for k in range(14):
        am = 2 * math.pi * k / 14
        ellipsoid(rl, (cx + rad * math.cos(am), cy + rad * math.sin(am), cz + 0.045), (0.042, 0.042, 0.042), "bulbs", segs=8, rings=4)
    rl_proxy = room.body()
    rl_proxy.hull(box((cx - 0.56, 0.0, cz - 0.22), (cx + 0.56, cy + 0.58, cz + 0.22)), "chrome-dark")
    room.hotspot("ring-light", rl.finish("ring-light"), rl_proxy.finish("proxy_ring-light"), strict=False)

    # 2. `hit_filters`: tall stained-glass gel filter screen + steaming pour-over coffee filter table!
    fl = room.body()
    fx, fz = -2.42, wall + 0.24
    # Tall stained-glass wooden gel screen (teal, violet, gold, clay)
    bevel_box(fl, (fx - 0.44, 0.0, fz - 0.08), (fx + 0.44, 0.08, fz + 0.08), "wood-dark", bevel=0.010)
    bevel_box(fl, (fx - 0.40, 0.08, fz - 0.04), (fx - 0.34, 1.88, fz + 0.04), "wood", bevel=0.008)
    bevel_box(fl, (fx + 0.34, 0.08, fz - 0.04), (fx + 0.40, 1.88, fz + 0.04), "wood", bevel=0.008)
    bevel_box(fl, (fx - 0.42, 1.84, fz - 0.045), (fx + 0.42, 1.92, fz + 0.045), "wood-warm", bevel=0.008)
    for px0, px1, py0, py1, col in (
        (-0.34, 0.0, 0.12, 0.96, "teal"), (0.0, 0.34, 0.12, 0.96, "clay"),
        (-0.34, 0.0, 0.98, 1.84, "gold"), (0.0, 0.34, 0.98, 1.84, "violet"),
    ):
        fl.hull(box((fx + px0, py0, fz - 0.014), (fx + px1, py1, fz + 0.014)), col)
    # Pour-over coffee filter side table right in front of the gel screen!
    tx, tz = -1.70, wall + 0.38
    for lx in (tx - 0.24, tx + 0.24):
        for lz in (tz - 0.14, tz + 0.14):
            strut(fl, (lx, 0.0, lz), (lx, 0.68, lz), 0.026, 0.030, "wood-dark", sides=6)
    bevel_box(fl, (tx - 0.34, 0.67, tz - 0.20), (tx + 0.34, 0.74, tz + 0.20), "wood-warm", bevel=0.010)
    lathe(fl, tx - 0.08, tz, [(0.74, 0.085), (0.92, 0.090)], "cream", sides=12)
    lathe(fl, tx - 0.08, tz, [(0.92, 0.04), (1.06, 0.12), (1.16, 0.16)], "paper", sides=14, smooth=False)
    for sy_st in (1.24, 1.32, 1.40):
        ellipsoid(fl, (tx - 0.08, sy_st, tz), (0.024, 0.026, 0.020), "cream", segs=6, rings=3, smooth=False)
    bevel_box(fl, (tx + 0.04, 0.74, tz + 0.10), (tx + 0.34, 0.92, tz + 0.18), "cream", bevel=0.006)
    f_lbl = room.sign("filters-lbl", "FILTERS", "wood-dark", 0.082, (tx + 0.19, 0.83, tz + 0.195), spacing=1.06)
    room.hotspot("filters", fl.finish("filters"), f_lbl, strict=False)

    # 3. `hit_camera`: vintage pleated-bellows box camera on brass tripod with velvet focusing cloth
    cam = room.body()
    kx, kz = 1.98, wall + 0.26
    for deg in (30, 150, 270):
        a = math.radians(deg)
        strut(cam, (kx, 1.00, kz), (kx + 0.42 * math.cos(a), 0.0, kz + 0.42 * math.sin(a)), 0.028, 0.020, "wood", sides=8)
    bevel_box(cam, (kx - 0.24, 1.00, kz - 0.24), (kx + 0.26, 1.50, kz + 0.24), "wood-dark", bevel=0.014)
    bevel_box(cam, (kx - 0.26, 1.44, kz - 0.26), (kx + 0.28, 1.52, kz + 0.26), "brass", bevel=0.008)
    rot_box(cam, (kx + 0.28, 1.18, kz), (0.08, 0.56, 0.42), (0, 0, 10), "velvet", bevel=0.014)
    for k in range(5):
        bx0, bx1 = kx - 0.25 - (k + 1) * 0.045, kx - 0.25 - k * 0.045
        rad_b = 0.19 - k * 0.014 + (0.014 if k % 2 == 0 else -0.008)
        bevel_box(cam, (bx0, 1.24 - rad_b, kz - rad_b), (bx1, 1.24 + rad_b, kz + rad_b), "chrome-dark", bevel=0.006)
    strut(cam, (kx - 0.48, 1.24, kz), (kx - 0.62, 1.24, kz), 0.125, 0.115, "brass", sides=14)
    strut(cam, (kx - 0.61, 1.24, kz), (kx - 0.65, 1.24, kz), 0.095, 0.095, "screen-glow", sides=12)
    ellipsoid(cam, (kx - 0.05, 1.74, kz), (0.072, 0.072, 0.072), "bulbs", segs=10, rings=5)
    cam_proxy = room.body()
    cam_proxy.hull(box((kx - 0.65, 0.0, kz - 0.36), (kx + 0.42, 1.78, kz + 0.36)), "chrome-dark")
    room.hotspot("camera", cam.finish("camera"), cam_proxy.finish("proxy_camera"), strict=False)

    # 4. `hit_selfie-stick`: gnarled wooden branch with sprouting leaf & grinning cat Polaroid!
    ss = room.body()
    sx, sz = 3.05, wall + 0.15
    strut(ss, (sx - 0.14, 0.0, sz + 0.18), (sx + 0.04, 0.85, sz + 0.02), 0.052, 0.044, "wood", sides=8)
    strut(ss, (sx + 0.04, 0.85, sz + 0.02), (sx + 0.18, 1.62, sz - 0.12), 0.044, 0.028, "wood-warm", sides=8)
    strut(ss, (sx + 0.08, 1.05, sz - 0.02), (sx + 0.28, 1.22, sz - 0.06), 0.022, 0.010, "wood-dark", sides=6)
    rot_box(ss, (sx + 0.34, 1.26, sz - 0.07), (0.12, 0.06, 0.016), (10, -12, 28), "grass-light", bevel=0.006)
    bevel_box(ss, (sx - 0.04, 1.24, sz - 0.12), (sx + 0.32, 1.66, sz - 0.04), "cream", bevel=0.008)
    bevel_box(ss, (sx + 0.00, 1.34, sz - 0.06), (sx + 0.28, 1.62, sz - 0.02), "teal", bevel=0.004)
    ellipsoid(ss, (sx + 0.14, 1.48, sz - 0.01), (0.08, 0.07, 0.016), "gold", segs=8, rings=4, smooth=False)
    ss_proxy = room.body()
    ss_proxy.hull(box((sx - 0.16, 0.0, sz - 0.18), (sx + 0.38, 1.68, sz + 0.20)), "wood")
    room.hotspot("selfie-stick", ss.finish("selfie-stick"), ss_proxy.finish("proxy_selfie-stick"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(walkable_z=(-0.82, 0.0))
    room = Room("photo-booth", COLOURS, content=fallback)
    body = room.body()
    wall = build_loft_shell(room, body)
    body.finish("photo-booth")

    build_fake_backdrop(room, wall)
    build_studio_props(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
