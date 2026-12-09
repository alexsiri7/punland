"""The photo booth (`scene/photo-booth`, #355, quality pass #636): a literal photography studio in
the online world (#352). Features a studio roller stand with painted Punland dusk skyline backdrop
(`hit_backdrop`), a smooth circular hoop-of-bulbs ring light with central phone-clip mount
(`hit_ring-light`), bevelled coloured glass filter panes plus an unobstructed pour-over ceramic mug,
fluted paper coffee filter & gooseneck kettle (`hit_filters`), a vintage pleated-bellows box camera
with dark focusing cloth on a brass-collared wooden tripod (`hit_camera`), a gnarled wooden selfie
stick with a framed sketched cat-face polaroid (`hit_selfie-stick`), and a house tab exit back to
`feed` (`hit_feed`).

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


def build_backdrop(room: Room, wall: float) -> None:
    """`hit_backdrop`: studio roller stand with brass locking collars, pull-chain tassel, rolled
    canvas drum, and richly painted Punland dusk skyline (gables, clock tower, verdigris dome,
    crescent moon & stars)."""
    bd = room.body()
    bz = wall - 0.55
    # Twin studio T-stands with weighted tripod bases, brass height collars & rolled top canvas drum
    for sx in (-1.96, 1.76):
        lathe(bd, sx, bz, [(0.0, 0.24), (0.045, 0.20), (0.10, 0.085)], "chrome-dark", sides=12)
        strut(bd, (sx, 0.08, bz), (sx, 2.58, bz), 0.034, 0.028, "chrome-light", sides=8)
        for cy in (1.08, 1.92):
            lathe(bd, sx, bz, [(cy, 0.048), (cy + 0.065, 0.048)], "brass", sides=10, smooth=False)
    # Rolled studio canvas drum & end-caps + pull-chain tassel on right side
    strut(bd, (-2.10, 2.55, bz), (1.90, 2.55, bz), 0.058, 0.058, "paper", sides=12)
    for ex_cap in (-2.10, 1.88):
        strut(bd, (ex_cap, 2.55, bz), (ex_cap + 0.04, 2.55, bz), 0.068, 0.068, "brass", sides=12)
    strut(bd, (1.84, 2.55, bz + 0.05), (1.84, 1.62, bz + 0.05), 0.008, 0.008, "brass", sides=6)
    lathe(bd, 1.84, bz + 0.05, [(1.52, 0.038), (1.59, 0.022), (1.63, 0.012)], "gold", sides=8)

    # Backdrop canvas sheet + weighted bottom hem bar & subtle floor paper sweep
    bevel_box(bd, (-1.86, 0.06, bz - 0.032), (1.66, 2.52, bz + 0.032), "depth-1", bevel=0.008)
    bevel_box(bd, (-1.86, 0.04, bz + 0.02), (1.66, 0.095, bz + 0.068), "chrome-dark", bevel=0.010)
    # Painted horizon glow strip + dusk sky band at top of canvas
    bd.hull(box((-1.82, 0.095, bz + 0.026), (1.62, 0.44, bz + 0.050)), "chrome-light")
    bd.hull(box((-1.82, 0.44, bz + 0.026), (1.62, 0.88, bz + 0.044)), "clay")

    # Painted Punland dusk skyline silhouettes (varied roofs, spire, clock tower & verdigris dome!)
    skyline = (
        (-1.68, -1.16, 1.48, "depth-2", "gable"),
        (-1.12, -0.58, 1.92, "depth-3", "clock"),
        (-0.52, 0.22, 1.66, "depth-2", "gable"),
        (0.28, 0.96, 1.98, "depth-3", "dome"),
        (1.02, 1.54, 1.56, "depth-2", "parapet"),
    )
    for x0, x1, top, col, roof_kind in skyline:
        bd.hull(box((x0, 0.44, bz + 0.032), (x1, top, bz + 0.060)), col)
        mx = 0.5 * (x0 + x1)
        if roof_kind == "gable":
            extrude_xy(bd, [(x0 - 0.03, top), (x1 + 0.03, top), (mx, top + 0.24)], bz + 0.034, bz + 0.066, "chrome-dark")
        elif roof_kind == "clock":
            extrude_xy(bd, [(x0 - 0.02, top), (x1 + 0.02, top), (mx, top + 0.34)], bz + 0.034, bz + 0.066, "teal-dark")
            ellipsoid(bd, (mx, top - 0.16, bz + 0.066), (0.11, 0.11, 0.016), "bulbs", segs=10, rings=3)
            bd.hull(box((mx - 0.012, top - 0.17, bz + 0.075), (mx + 0.012, top - 0.08, bz + 0.086)), "chrome-dark")
            bd.hull(box((mx - 0.01, top - 0.17, bz + 0.075), (mx + 0.07, top - 0.145, bz + 0.086)), "chrome-dark")
        elif roof_kind == "dome":
            # Painted verdigris Music Hall / Town Hall dome silhouette
            dome_pts = [(mx + 0.30 * math.cos(math.pi * k / 10), top + 0.28 * math.sin(math.pi * k / 10)) for k in range(11)]
            extrude_xy(bd, dome_pts, bz + 0.036, bz + 0.066, "teal")
            bd.hull(box((mx - 0.016, top + 0.26, bz + 0.042), (mx + 0.016, top + 0.38, bz + 0.066)), "gold")
        else:
            bd.hull(box((x0 - 0.02, top - 0.04, bz + 0.036), (x1 + 0.02, top + 0.025, bz + 0.068)), "chrome-light")
        # Warm glowing multi-pane dusk windows
        for wy in (0.68, 1.06, 1.40):
            if wy < top - 0.28:
                for wx_off in (-0.11, 0.11):
                    if x0 + 0.08 < mx + wx_off < x1 - 0.08:
                        bd.hull(box((mx + wx_off - 0.055, wy, bz + 0.058), (mx + wx_off + 0.055, wy + 0.13, bz + 0.074)), "gold")

    # Painted crescent moon & little stars in the top corners of the studio backdrop
    ellipsoid(bd, (1.32, 2.22, bz + 0.048), (0.11, 0.11, 0.012), "bulbs", segs=12, rings=3)
    ellipsoid(bd, (1.37, 2.25, bz + 0.056), (0.092, 0.092, 0.012), "depth-1", segs=12, rings=3)
    for st_x, st_y in ((-1.48, 2.18), (-1.22, 2.28), (1.02, 2.26), (1.48, 2.02)):
        rot_box(bd, (st_x, st_y, bz + 0.054), (0.042, 0.042, 0.014), (0, 0, 45), "gold")

    lbl = room.sign("backdrop-lbl", "PUNLAND SKYLINE", "chrome-dark", 0.14, (-0.10, 2.36, bz + 0.072), spacing=1.22)
    room.hotspot("backdrop", bd.finish("backdrop"), lbl, strict=False)


def build_ring_light(room: Room, wall: float) -> None:
    """`hit_ring-light`: smooth 20-segment studio hoop of spherical glowing bulbs on a tripod with
    spreader struts, central smartphone clamp & trailing floor power cord."""
    rl = room.body()
    cx, cy, cz = -0.10, 1.56, wall + 0.05
    # Tripod legs with rubber feet, spreader struts & brass hub collars
    for deg in (90, 210, 330):
        a = math.radians(deg)
        fx, fz = cx + 0.38 * math.cos(a), cz + 0.38 * math.sin(a)
        strut(rl, (cx, 0.28, cz), (fx, 0.0, fz), 0.020, 0.016, "chrome-dark", sides=8)
        strut(rl, (cx, 0.14, cz), (cx + 0.22 * math.cos(a), 0.12, cz + 0.22 * math.sin(a)), 0.012, 0.012, "chrome-light", sides=6)
        ellipsoid(rl, (fx, 0.016, fz), (0.028, 0.018, 0.028), "chrome-dark", segs=8, rings=3)
    lathe(rl, cx, cz, [(0.24, 0.054), (0.31, 0.054)], "brass", sides=10, smooth=False)
    strut(rl, (cx, 0.10, cz), (cx, cy - 0.62, cz), 0.028, 0.024, "chrome-light", sides=10)
    lathe(rl, cx, cz, [(cy - 0.68, 0.048), (cy - 0.60, 0.048)], "brass", sides=10, smooth=False)

    # Central gooseneck phone clamp inside the ring light!
    strut(rl, (cx, cy - 0.62, cz), (cx, cy - 0.16, cz + 0.03), 0.016, 0.014, "chrome-dark", sides=8)
    bevel_box(rl, (cx - 0.085, cy - 0.18, cz - 0.01), (cx + 0.085, cy + 0.04, cz + 0.052), "brass", bevel=0.008)
    bevel_box(rl, (cx - 0.068, cy - 0.15, cz + 0.02), (cx + 0.068, cy + 0.015, cz + 0.065), "chrome-dark", bevel=0.005)
    rl.hull(box((cx - 0.052, cy - 0.13, cz + 0.058), (cx + 0.052, cy - 0.005, cz + 0.072)), "screen-glow")

    # Smooth 20-segment dark-chrome hoop + 16 spherical glowing vanity bulbs in brass sockets
    rad = 0.64
    segs = 20
    for k in range(segs):
        a0 = 2 * math.pi * k / segs
        a1 = 2 * math.pi * (k + 1) / segs
        p0 = (cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz)
        p1 = (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz)
        strut(rl, p0, p1, 0.038, 0.038, "chrome-dark", sides=8)
    for k in range(16):
        am = 2 * math.pi * k / 16
        bx, by = cx + rad * math.cos(am), cy + rad * math.sin(am)
        ellipsoid(rl, (bx, by, cz + 0.022), (0.046, 0.046, 0.026), "brass", segs=8, rings=3)
        ellipsoid(rl, (bx, by, cz + 0.054), (0.044, 0.044, 0.044), "bulbs", segs=10, rings=5)

    # Trailing black power cord curving neatly on the floor from the tripod base
    cord = [
        (cx, 0.12, cz), (cx + 0.12, 0.02, cz + 0.12), (cx + 0.34, 0.015, cz + 0.08),
        (cx + 0.56, 0.015, cz - 0.06), (cx + 0.82, 0.015, cz - 0.14),
    ]
    for a, b in zip(cord, cord[1:]):
        strut(rl, a, b, 0.012, 0.012, "chrome-dark", sides=6)
    room.hotspot("ring-light", rl.finish("ring-light"), strict=False)


def build_filters(room: Room, wall: float) -> None:
    """`hit_filters`: four bevelled coloured studio gel filter stands with cross-mullions & clamps,
    plus an unobstructed pour-over coffee filter side table (fluted paper filter cone, ceramic mug,
    gooseneck kettle & steam wisps) shifted clear of Paws's silhouette!"""
    fl = room.body()
    panes = (
        (-3.18, wall + 0.34, "teal"),
        (-2.76, wall + 0.14, "violet"),
        (-2.34, wall + 0.34, "clay"),
        (-1.92, wall + 0.14, "sepia"),
    )
    for fx, fz, col in panes:
        # Bevelled weighted timber base + corner braces
        bevel_box(fl, (fx - 0.23, 0.0, fz - 0.13), (fx + 0.23, 0.085, fz + 0.13), "wood-dark", bevel=0.010)
        # Bevelled timber gallery frame stiles, rails, mid-mullion & brass corner clamps
        bevel_box(fl, (fx - 0.20, 0.08, fz - 0.036), (fx - 0.15, 1.72, fz + 0.036), "wood", bevel=0.008)
        bevel_box(fl, (fx + 0.15, 0.08, fz - 0.036), (fx + 0.20, 1.72, fz + 0.036), "wood", bevel=0.008)
        bevel_box(fl, (fx - 0.21, 1.66, fz - 0.042), (fx + 0.21, 1.735, fz + 0.042), "wood-warm", bevel=0.008)
        bevel_box(fl, (fx - 0.16, 0.88, fz - 0.026), (fx + 0.16, 0.92, fz + 0.026), "wood-dark", bevel=0.005)
        for sx in (-0.18, 0.18):
            bevel_box(fl, (fx + sx - 0.032, 1.65, fz - 0.048), (fx + sx + 0.032, 1.745, fz + 0.048), "brass", bevel=0.006)
        # Coloured studio gel pane
        fl.hull(box((fx - 0.152, 0.11, fz - 0.014), (fx + 0.152, 1.665, fz + 0.014)), col)

    # Unobstructed pour-over coffee-filter table placed between filter panes & ring light (cx = -1.26)
    cx, cz = -1.26, wall + 0.52
    for lx in (cx - 0.28, cx + 0.28):
        for lz in (cz - 0.14, cz + 0.14):
            strut(fl, (lx, 0.0, lz), (lx, 0.72, lz), 0.030, 0.036, "wood-dark", sides=8)
    bevel_box(fl, (cx - 0.30, 0.23, cz - 0.16), (cx + 0.30, 0.285, cz + 0.16), "wood", bevel=0.008)
    bevel_box(fl, (cx - 0.38, 0.715, cz - 0.22), (cx + 0.38, 0.79, cz + 0.22), "wood-warm", bevel=0.012)

    # Smooth lathed ceramic mug + curved handle + fluted V60 paper coffee filter cone!
    mx = cx - 0.11
    lathe(fl, mx, cz, [(0.79, 0.090), (0.81, 0.098), (0.98, 0.100), (1.00, 0.092)], "clay", sides=14)
    strut(fl, (mx + 0.092, 0.96, cz), (mx + 0.155, 0.92, cz), 0.014, 0.014, "clay", sides=6)
    strut(fl, (mx + 0.155, 0.92, cz), (mx + 0.155, 0.86, cz), 0.014, 0.014, "clay", sides=6)
    strut(fl, (mx + 0.155, 0.86, cz), (mx + 0.092, 0.835, cz), 0.014, 0.014, "clay", sides=6)
    # Brass pour-over dripper ring + tall white fluted paper coffee filter cone
    lathe(fl, mx, cz, [(0.985, 0.115), (1.01, 0.115)], "brass", sides=14, smooth=False)
    lathe(fl, mx, cz, [(0.98, 0.044), (1.06, 0.105), (1.21, 0.185), (1.23, 0.178)], "cream", sides=16, smooth=False)
    # Little curled steam wisps rising from the coffee filter!
    for dx_st, dy_st, rad_st in ((-0.03, 1.30, 0.026), (0.03, 1.37, 0.030), (-0.01, 1.45, 0.022)):
        ellipsoid(fl, (mx + dx_st, dy_st, cz), (rad_st, rad_st * 1.1, rad_st * 0.7), "cream", segs=7, rings=3, smooth=False)

    # Miniature gooseneck pour-over kettle on the right side of the table
    kx = cx + 0.17
    lathe(fl, kx, cz, [(0.79, 0.088), (0.84, 0.098), (0.96, 0.072), (0.99, 0.068)], "chrome-dark", sides=12)
    lathe(fl, kx, cz, [(0.98, 0.066), (1.01, 0.045), (1.04, 0.024)], "brass", sides=10)
    strut(fl, (kx - 0.075, 0.84, cz), (kx - 0.145, 0.95, cz), 0.014, 0.010, "chrome-light", sides=6)
    strut(fl, (kx - 0.145, 0.95, cz), (kx - 0.165, 1.02, cz), 0.010, 0.008, "chrome-light", sides=6)
    room.hotspot("filters", fl.finish("filters"), strict=False)


def build_camera_and_selfie_stick(room: Room, wall: float) -> None:
    # 1. `hit_camera`: vintage pleated-bellows box camera with dark focusing cloth on wooden tripod
    cam = room.body()
    cx, cz = 1.95, wall + 0.35
    for deg in (30, 150, 270):
        a = math.radians(deg)
        fx, fz = cx + 0.45 * math.cos(a), cz + 0.45 * math.sin(a)
        strut(cam, (cx, 1.04, cz), (fx, 0.0, fz), 0.030, 0.020, "wood", sides=8)
        strut(cam, (fx, 0.0, fz), (cx + 0.37 * math.cos(a), 0.16, cz + 0.37 * math.sin(a)), 0.026, 0.026, "brass", sides=8)
        # Mid-height brass tripod spider spreader
        strut(cam, (cx, 0.48, cz), (cx + 0.25 * math.cos(a), 0.46, cz + 0.25 * math.sin(a)), 0.012, 0.012, "brass", sides=6)
    lathe(cam, cx, cz, [(0.45, 0.042), (0.51, 0.042)], "brass", sides=10, smooth=False)
    lathe(cam, cx, cz, [(0.95, 0.105), (1.04, 0.17)], "brass", sides=12)
    # Camera mahogany & leather body with bevelled brass corner rails & focusing knob
    bevel_box(cam, (cx - 0.25, 1.02, cz - 0.26), (cx + 0.28, 1.55, cz + 0.26), "chrome-dark", bevel=0.016)
    bevel_box(cam, (cx - 0.27, 1.03, cz - 0.275), (cx + 0.29, 1.10, cz + 0.275), "brass", bevel=0.010)
    bevel_box(cam, (cx - 0.27, 1.48, cz - 0.275), (cx + 0.29, 1.56, cz + 0.275), "brass", bevel=0.010)
    bevel_box(cam, (cx - 0.21, 1.12, cz - 0.272), (cx + 0.21, 1.46, cz + 0.272), "wood", bevel=0.008)
    ellipsoid(cam, (cx + 0.02, 1.16, cz + 0.298), (0.058, 0.058, 0.032), "gold", segs=10, rings=4)
    # Draped velvet dark focusing cloth hanging neatly off the back (+X) of the camera!
    rot_box(cam, (cx + 0.30, 1.24, cz), (0.08, 0.56, 0.44), (0, 0, 8), "velvet", bevel=0.016)
    rot_box(cam, (cx + 0.36, 0.94, cz - 0.04), (0.06, 0.28, 0.38), (0, 0, 14), "velvet", bevel=0.012)
    # Dangling shutter release cable with brass bulb on right side
    cable = [(cx - 0.10, 1.06, cz + 0.24), (cx - 0.14, 0.84, cz + 0.28), (cx - 0.08, 0.68, cz + 0.26)]
    for a, b in zip(cable, cable[1:]):
        strut(cam, a, b, 0.010, 0.010, "chrome-light", sides=6)
    ellipsoid(cam, (cx - 0.08, 0.64, cz + 0.26), (0.034, 0.046, 0.034), "red", segs=8, rings=4)

    # 5-fold true zig-zag pleated accordion bellows tapering toward the lens (-X)
    for k in range(5):
        bx0 = cx - 0.26 - (k + 1) * 0.048
        bx1 = cx - 0.26 - k * 0.048
        rad = 0.205 - k * 0.014 + (0.016 if k % 2 == 0 else -0.010)
        bevel_box(cam, (bx0, 1.28 - rad, cz - rad), (bx1, 1.28 + rad, cz + rad), "wood-dark" if k % 2 == 0 else "chrome-mid", bevel=0.008)
    # Multi-ring brass lens barrel + glowing cyan objective glass + lens hood
    strut(cam, (cx - 0.49, 1.28, cz), (cx - 0.57, 1.28, cz), 0.138, 0.128, "brass", sides=14)
    strut(cam, (cx - 0.57, 1.28, cz), (cx - 0.66, 1.28, cz), 0.118, 0.132, "chrome-dark", sides=14)
    strut(cam, (cx - 0.65, 1.28, cz), (cx - 0.68, 1.28, cz), 0.100, 0.100, "screen-glow", sides=14)
    # Parabolic brass flash reflector dish + spherical glowing flash bulb on top
    strut(cam, (cx, 1.55, cz), (cx, 1.80, cz), 0.024, 0.024, "chrome-light", sides=8)
    strut(cam, (cx + 0.04, 1.88, cz), (cx - 0.10, 1.88, cz), 0.062, 0.18, "brass", sides=14)
    ellipsoid(cam, (cx - 0.08, 1.88, cz), (0.068, 0.068, 0.068), "bulbs", segs=10, rings=5)
    room.hotspot("camera", cam.finish("camera"), strict=False)

    # 2. `hit_selfie-stick`: literal gnarled wooden stick with sprouting twig & leaf, brass clamp &
    # polaroid-style smiling sketched cat face (way better than a plain box!)
    ss = room.body()
    sx, sz = 3.05, wall + 0.20
    # Rubber ferrule tip + 3-segment gently gnarled wooden branch stick
    strut(ss, (sx - 0.18, 0.0, sz + 0.24), (sx - 0.14, 0.14, sz + 0.19), 0.056, 0.058, "chrome-dark", sides=10)
    strut(ss, (sx - 0.14, 0.14, sz + 0.19), (sx + 0.01, 0.84, sz + 0.03), 0.058, 0.048, "wood", sides=10)
    strut(ss, (sx + 0.01, 0.84, sz + 0.03), (sx + 0.14, 1.42, sz - 0.11), 0.048, 0.040, "wood-warm", sides=10)
    strut(ss, (sx + 0.14, 1.42, sz - 0.11), (sx + 0.22, 1.72, sz - 0.20), 0.040, 0.024, "wood", sides=8)
    # Side wooden branch twig sprouting a little green angular leaf!
    strut(ss, (sx - 0.04, 0.64, sz + 0.08), (sx - 0.20, 0.82, sz + 0.12), 0.024, 0.012, "wood-dark", sides=6)
    rot_box(ss, (sx - 0.25, 0.87, sz + 0.13), (0.11, 0.055, 0.016), (12, -15, 32), "grass-light", bevel=0.006)
    strut(ss, (sx + 0.09, 1.12, sz - 0.04), (sx + 0.22, 1.22, sz - 0.08), 0.020, 0.010, "wood-dark", sides=6)

    # Brass phone clamp gripping a bevelled polaroid-framed smiling cat selfie portrait!
    fx, fy, fz = sx + 0.12, 1.42, sz - 0.04
    bevel_box(ss, (fx - 0.20, fy - 0.23, fz - 0.045), (fx + 0.20, fy + 0.21, fz + 0.032), "brass", bevel=0.010)
    bevel_box(ss, (fx - 0.175, fy - 0.205, fz - 0.02), (fx + 0.175, fy + 0.185, fz + 0.048), "cream", bevel=0.008)
    # Inner teal portrait backdrop inside polaroid frame
    bevel_box(ss, (fx - 0.14, fy - 0.12, fz + 0.036), (fx + 0.14, fy + 0.15, fz + 0.058), "teal", bevel=0.004)
    # Cute sketched cat silhouette inside the selfie portrait (head, pointed ears, eyes & smile!)
    ellipsoid(ss, (fx, fy + 0.005, fz + 0.056), (0.088, 0.076, 0.018), "paper", segs=10, rings=4, smooth=False)
    for sx_ear in (-0.055, 0.055):
        extrude_xy(
            ss,
            [(fx + sx_ear - 0.030, fy + 0.062), (fx + sx_ear + 0.030, fy + 0.062), (fx + sx_ear * 1.15, fy + 0.130)],
            fz + 0.046,
            fz + 0.068,
            "paper",
        )
    for dx in (-0.034, 0.034):
        ellipsoid(ss, (fx + dx, fy + 0.022, fz + 0.074), (0.016, 0.018, 0.010), "chrome-dark", segs=8, rings=3)
    # Cute curved smile line + nose dot
    ellipsoid(ss, (fx, fy - 0.004, fz + 0.075), (0.012, 0.009, 0.008), "clay", segs=6, rings=3)
    strut(ss, (fx - 0.036, fy - 0.024, fz + 0.072), (fx, fy - 0.040, fz + 0.072), 0.009, 0.009, "red", sides=6)
    strut(ss, (fx, fy - 0.040, fz + 0.072), (fx + 0.036, fy - 0.024, fz + 0.072), 0.009, 0.009, "red", sides=6)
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
