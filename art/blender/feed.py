"""The Bird Place (`scene/feed`, redesigned): Punland's Twitter satire — a bright, airy Victorian
glass-and-teal conservatory square with a clean left/right split:
- Left & Center: Spacious paved plaza with Speakers' Corner crate + brass megaphone
  (`hit_speakers-corner`), town noticeboard (`hit_noticeboard`), overhead wires packed with blue
  birds, and distant layered silhouette birdhouses.
- Right Corner: Paws's compact fenced Band Page allotment (`hit_page` with `band-name`,
  `follower-sub`, 4 framed Polaroid slots aligned to `PAGE_FRAME_XS` in `three3d/room.ts`),
  mechanical heart tally counter (`hit_likes`), and a grumpy green comment troll peeking out from
  beneath the fence (`hit_troll`).
No floor tab plinths — navigation is via the Phone Home Screen (`scene/phone-map`).

    blender -b --factory-startup --python art/blender/feed.py -- \\
        --out frontend/public/models/scenes/feed.glb \\
        [--previews docs/screenshots/blender/feed]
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
    heart_outline,
    lathe,
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

COLOURS = {
    **ONLINE_COLOURS,
    "sky-bright": "#EDE8DC",    # sunlit cream conservatory sky
    "sky-glass": "#D9E4E0",     # pale conservatory glass canopy
    "iron-teal": "#4A827A",     # Victorian wrought-iron spray-teal arches
    "iron-dark": "#2F5854",     # shaded conservatory columns
    "pave-light": "#CFC7B8",    # warm sandstone courtyard paving
    "pave-line": "#ACA496",     # paving joints & kerb
    "bird-blue": "#4F8AC4",     # chattering Twitter blue birds
    "bird-dark": "#35608B",     # wing accent
    "troll-green": "#5D874E",   # grumpy green comment troll under the fence
    "troll-dark": "#3D5B34",    # troll brows & shading
}


def _blue_bird(body, x: float, y: float, z: float, facing: float = 1.0, scale: float = 0.85) -> None:
    s = scale
    ellipsoid(body, (x, y + 0.07 * s, z), (0.085 * s, 0.065 * s, 0.060 * s), "bird-blue", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + facing * 0.065 * s, y + 0.135 * s, z), (0.050 * s, 0.048 * s, 0.046 * s), "bird-blue", segs=8, rings=4, smooth=False)
    strut(body, (x - facing * 0.06 * s, y + 0.07 * s, z), (x - facing * 0.16 * s, y + 0.04 * s, z), 0.030 * s, 0.012 * s, "bird-dark", sides=5)
    strut(body, (x + facing * 0.10 * s, y + 0.135 * s, z), (x + facing * 0.165 * s, y + 0.125 * s, z), 0.016 * s, 0.005 * s, "gold", sides=5)


def build_aviary_square(room: Room, body) -> float:
    """Bright sunlit Victorian glass-and-teal conservatory town square with closed shell."""
    lens = room.lens
    wall = lens.depth_at(496)
    left, right = room.sides(wall)
    left -= 1.8
    right += 1.8
    back_shell = wall - 7.0
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.4

    # Flat paved courtyard floor at y = 0 + apron behind camera
    room.floor([(-14, wall - 1.6), (14, wall - 1.6), (14, FRONT), (-14, FRONT)], "pave-light")
    body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, 5.5), (-14, 0, 5.5)], "pave-light", UP)
    # Subtle stone paving grid lines & front kerb
    for px in range(-6, 7):
        body.plate([(px * 0.85 - 0.015, 0.002, wall - 1.5), (px * 0.85 + 0.015, 0.002, wall - 1.5),
                    (px * 0.85 + 0.015, 0.002, FRONT), (px * 0.85 - 0.015, 0.002, FRONT)], "pave-line", UP)
    for pz in (wall - 0.9, wall - 0.2, -0.45, -0.05):
        body.plate([(left, 0.002, pz - 0.015), (right, 0.002, pz - 0.015),
                    (right, 0.002, pz + 0.015), (left, 0.002, pz + 0.015)], "pave-line", UP)

    # Closed sunlit conservatory shell (zero void in reverse.png or closeups!)
    room.shell(body, left, right, back_shell, ceil_y, "sky-bright", floor="pave-light", ceiling=None)
    body.plate([(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
                (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)], "sky-glass", (0, -1, 0))
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "sky-bright")

    # Distant poster-depth silhouette birdhouses on poles receding into lavender haze
    for bx, bz, bh, col in (
        (-3.6, back_shell + 1.5, 2.3, "depth-3"), (-2.2, back_shell + 0.9, 2.8, "depth-2"),
        (-0.8, back_shell + 1.8, 2.0, "depth-3"), (0.8, back_shell + 1.2, 2.6, "depth-2"),
        (2.4, back_shell + 1.6, 2.2, "depth-3"), (3.8, back_shell + 1.0, 2.7, "depth-2"),
    ):
        strut(body, (bx, 0.0, bz), (bx, bh, bz), 0.045, 0.04, col, sides=6)
        bevel_box(body, (bx - 0.30, bh - 0.10, bz - 0.22), (bx + 0.30, bh + 0.42, bz + 0.22), col, bevel=0.015)
        extrude_xy(body, [(bx - 0.38, bh + 0.40), (bx + 0.38, bh + 0.40), (bx, bh + 0.78)], bz - 0.25, bz + 0.25, col)

    # Victorian spray-teal wrought-iron conservatory columns, arches & glass ribs!
    arch_z = wall - 1.35
    for cx in (-3.8, -1.35, 1.35, 3.8):
        bevel_box(body, (cx - 0.14, 0.0, arch_z - 0.14), (cx + 0.14, 0.32, arch_z + 0.14), "iron-dark", bevel=0.012)
        strut(body, (cx, 0.30, arch_z), (cx, 3.25, arch_z), 0.085, 0.075, "iron-teal", sides=8)
        bevel_box(body, (cx - 0.13, 3.15, arch_z - 0.13), (cx + 0.13, 3.32, arch_z + 0.13), "iron-dark", bevel=0.010)
    # Horizontal iron truss beam & central "THE BIRD PLACE" arch sign!
    bevel_box(body, (-4.2, 3.10, arch_z - 0.10), (4.2, 3.26, arch_z + 0.10), "iron-teal", bevel=0.012)
    bevel_box(body, (-1.45, 2.94, arch_z - 0.06), (1.45, 3.44, arch_z + 0.14), "iron-dark", bevel=0.016)
    bevel_box(body, (-1.38, 3.00, arch_z + 0.08), (1.38, 3.38, arch_z + 0.18), "chrome-dark", bevel=0.010)
    room.sign("bird-place-hdr", "THE BIRD PLACE", "cream", 0.24, (0.0, 3.19, arch_z + 0.20), spacing=1.18)

    # Overhead chirping wires strung across the conservatory packed with sculpted blue birds!
    for wire_y, wire_z, sag in ((2.78, wall - 0.6, 0.14), (3.08, wall - 0.1, 0.18)):
        pts = [(-3.9 + 7.8 * k / 12, wire_y - sag * math.sin(math.pi * k / 12), wire_z) for k in range(13)]
        for a, b in zip(pts, pts[1:]):
            strut(body, a, b, 0.010, 0.010, "chrome-dark", sides=5)
    for bx, by_w, bz_w, face in (
        (-3.1, 2.71, wall - 0.6, 1.0), (-2.6, 2.68, wall - 0.6, -1.0), (-0.7, 2.66, wall - 0.6, 1.0),
        (0.5, 2.66, wall - 0.6, -1.0), (2.4, 2.70, wall - 0.6, -1.0), (3.1, 2.73, wall - 0.6, 1.0),
        (-2.2, 2.94, wall - 0.1, 1.0), (1.9, 2.93, wall - 0.1, -1.0),
    ):
        _blue_bird(body, bx, by_w, bz_w, facing=face, scale=0.88)

    return wall


def build_square_left(room: Room, wall: float) -> None:
    """Left/center Twitter square props: Speakers' Corner crate + megaphone (`hit_speakers-corner`)
    and wooden town noticeboard (`hit_noticeboard`)."""
    # 1. `hit_speakers-corner` at far left (-3.10)
    sc = room.body()
    sx, sz = -3.10, wall - 0.18
    bevel_box(sc, (sx - 0.42, 0.0, sz - 0.30), (sx + 0.42, 0.48, sz + 0.30), "wood", bevel=0.012)
    for py in (0.10, 0.24, 0.38):
        bevel_box(sc, (sx - 0.44, py - 0.045, sz + 0.28), (sx + 0.44, py + 0.045, sz + 0.32), "wood-warm", bevel=0.006)
    # Tripod brass megaphone stand right beside the crate
    mx, mz = sx - 0.52, sz + 0.10
    for deg in (30, 150, 270):
        a = math.radians(deg)
        strut(sc, (mx, 0.42, mz), (mx + 0.24 * math.cos(a), 0.0, mz + 0.24 * math.sin(a)), 0.018, 0.015, "chrome-dark", sides=6)
    strut(sc, (mx, 0.38, mz), (mx, 1.32, mz), 0.022, 0.020, "chrome-light", sides=8)
    # Flared brass horn megaphone facing right across the square!
    strut(sc, (mx - 0.08, 1.36, mz), (mx + 0.34, 1.44, mz), 0.055, 0.21, "brass", sides=14)
    strut(sc, (mx + 0.30, 1.43, mz), (mx + 0.36, 1.445, mz), 0.19, 0.19, "wood-dark", sides=12)
    sc_s1 = room.sign("sc-lbl-1", "SPEAKERS'", "wood-dark", 0.095, (sx, 0.31, sz + 0.34), spacing=1.08)
    sc_s2 = room.sign("sc-lbl-2", "CORNER", "wood-dark", 0.095, (sx, 0.17, sz + 0.34), spacing=1.10)
    room.hotspot("speakers-corner", sc.finish("speakers-corner"), sc_s1, sc_s2, strict=False)

    # 2. `hit_noticeboard` at (-2.00)
    nb = room.body()
    nx, nz = -2.00, wall - 0.38
    for px in (nx - 0.52, nx + 0.52):
        strut(nb, (px, 0.0, nz), (px, 1.88, nz), 0.045, 0.042, "wood-dark", sides=8)
    # Pitched protective mini roof + cork pinboard
    bevel_box(nb, (nx - 0.64, 0.86, nz - 0.06), (nx + 0.64, 1.82, nz + 0.05), "wood", bevel=0.012)
    bevel_box(nb, (nx - 0.56, 0.94, nz + 0.03), (nx + 0.56, 1.74, nz + 0.08), "sepia", bevel=0.008)
    bevel_box(nb, (nx - 0.72, 1.80, nz - 0.14), (nx + 0.72, 1.94, nz + 0.16), "wood-dark", bevel=0.012)
    # Scattered colorful chirping sticky notes pinned to the board
    for dx, dy, yaw, col in (
        (-0.34, 1.50, 6, "cream"), (-0.02, 1.54, -4, "gold"), (0.30, 1.48, 8, "teal"),
        (-0.28, 1.18, -7, "paper"), (0.08, 1.22, 5, "red"), (0.36, 1.16, -3, "cream"),
    ):
        rot_box(nb, (nx + dx, dy, nz + 0.095), (0.22, 0.24, 0.018), (0, 0, yaw), col, bevel=0.003)
        ellipsoid(nb, (nx + dx, dy + 0.09, nz + 0.108), (0.018, 0.018, 0.012), "red", segs=6, rings=3)
    room.hotspot("noticeboard", nb.finish("noticeboard"), strict=False)


def build_band_page_corner(room: Room, wall: float) -> None:
    """Right-hand corner (`hit_page`, `hit_likes`, `hit_troll`): Paws's compact fenced Band Page
    allotment tucked cleanly into the right third of the Bird Place!
    Contract: 4 frame centres match PAGE_FRAME_XS = [0.76, 1.36, 1.96, 2.56], PAGE_FRAME_Y = 1.28."""
    page = room.body()
    fz = wall - 0.12
    x0, x1 = 0.40, 2.92

    # Grassy corner allotment base & timber kerb
    bevel_box(page, (x0 - 0.12, 0.0, wall - 1.32), (x1 + 0.12, 0.08, wall + 0.04), "wood-dark", bevel=0.012)
    bevel_box(page, (x0 - 0.04, 0.07, wall - 1.24), (x1 + 0.04, 0.15, wall - 0.04), "grass", bevel=0.010)
    bevel_box(page, (x0 + 0.10, 0.145, wall - 1.10), (x1 - 0.10, 0.165, wall - 0.14), "grass-light", bevel=0.006)

    # 5 timber fence posts along the front + side return fence + 2 horizontal rails
    post_xs = (0.46, 1.06, 1.66, 2.26, 2.86)
    for px in post_xs:
        bevel_box(page, (px - 0.068, 0.0, fz - 0.068), (px + 0.068, 1.02, fz + 0.068), "wood", bevel=0.009)
        bevel_box(page, (px - 0.085, 1.00, fz - 0.085), (px + 0.085, 1.06, fz + 0.085), "wood-warm", bevel=0.008)
    for ry in (0.36, 0.78):
        bevel_box(page, (0.44, ry - 0.045, fz - 0.025), (2.88, ry + 0.045, fz + 0.025), "wood-warm", bevel=0.006)
    # Left return fence side
    for rz in (wall - 0.55, wall - 1.05):
        bevel_box(page, (0.40, 0.0, rz - 0.06), (0.52, 0.96, rz + 0.06), "wood", bevel=0.008)
    for ry in (0.36, 0.78):
        bevel_box(page, (0.43, ry - 0.04, wall - 1.08), (0.49, ry + 0.04, fz), "wood-warm", bevel=0.006)

    # Four framed Polaroid holders centred at [0.76, 1.36, 1.96, 2.56], y = 1.28
    for i in range(4):
        cx = 0.5 * (post_xs[i] + post_xs[i + 1])
        bevel_box(page, (cx - 0.04, 0.78, fz - 0.04), (cx + 0.04, 1.04, fz + 0.04), "wood-dark", bevel=0.006)
        bevel_box(page, (cx - 0.26, 1.02, fz - 0.04), (cx + 0.26, 1.54, fz + 0.04), "chrome-dark", bevel=0.010)
        bevel_box(page, (cx - 0.23, 1.05, fz + 0.02), (cx + 0.23, 1.51, fz + 0.06), "cream", bevel=0.006)
        bevel_box(page, (cx - 0.19, 1.10, fz + 0.05), (cx + 0.19, 1.46, fz + 0.075), "chrome-mid", bevel=0.004)
        bevel_box(page, (cx - 0.07, 1.265, fz + 0.07), (cx + 0.07, 1.295, fz + 0.088), "slate", bevel=0.004)
        bevel_box(page, (cx - 0.015, 1.21, fz + 0.07), (cx + 0.015, 1.35, fz + 0.088), "slate", bevel=0.004)

    # Tall Sign-gold [BAND NAME] marquee banner over the Band Page corner!
    bz = wall - 0.85
    for px in (0.68, 2.64):
        strut(page, (px, 0.12, bz), (px, 2.58, bz), 0.046, 0.040, "wood-dark", sides=8)
        lathe(page, px, bz, [(2.56, 0.06), (2.64, 0.075), (2.72, 0.02)], "gold", sides=8)
    bevel_box(page, (0.56, 1.88, bz - 0.06), (2.76, 2.52, bz + 0.05), "chrome-dark", bevel=0.014)
    bevel_box(page, (0.62, 1.94, bz + 0.03), (2.70, 2.46, bz + 0.06), "chrome-mid", bevel=0.008)
    bevel_box(page, (0.52, 2.46, bz - 0.04), (2.80, 2.54, bz + 0.08), "gold", bevel=0.010)
    bevel_box(page, (0.52, 1.85, bz - 0.04), (2.80, 1.93, bz + 0.08), "gold", bevel=0.010)
    for bx in (0.82, 1.24, 1.66, 2.08, 2.50):
        ellipsoid(page, (bx, 2.56, bz + 0.05), (0.028, 0.028, 0.028), "bulbs", segs=8, rings=4)
        ellipsoid(page, (bx, 1.83, bz + 0.05), (0.024, 0.024, 0.024), "bulbs", segs=6, rings=3)

    signs = [
        room.sign("band-name", "THE BAND", "gold", 0.30, (1.66, 2.25, bz + 0.075), spacing=1.18),
        room.sign("follower-sub", "0 FOLLOWERS · 0 POSTS", "muted", 0.105, (1.66, 2.02, bz + 0.075), spacing=1.14),
    ]
    room.hotspot("page", page.finish("page"), *signs)

    # Mechanical heart tally counter (`hit_likes`) mounted right beside the Band Page corner (x = 3.24)
    like = room.body()
    cx, cz = 3.24, wall + 0.04
    lathe(like, cx, cz, [(0.0, 0.24), (0.04, 0.22), (0.12, 0.08)], "chrome-dark", sides=12)
    strut(like, (cx, 0.12, cz), (cx, 0.64, cz), 0.045, 0.040, "brass", sides=8)
    extrude_xy(like, heart_outline(cx, 0.94, 0.024, n=28), cz - 0.11, cz + 0.09, "brass")
    extrude_xy(like, heart_outline(cx, 0.94, 0.022, n=28), cz - 0.12, cz + 0.12, "red")
    bevel_box(like, (cx - 0.18, 0.78, cz + 0.11), (cx + 0.18, 1.04, cz + 0.17), "cream", bevel=0.008)
    count = room.sign("like-count", "0", "chrome-dark", 0.15, (cx, 0.91, cz + 0.185))
    room.hotspot("likes", like.finish("likes"), count)

    # Grumpy little green comment troll peeking out from beneath the fence (`hit_troll`)!
    tr = room.body()
    tx, tz = 2.26, fz + 0.12
    # Grumpy faceted green troll head, big pointy ears, heavy scowling brow, & clutching hands!
    ellipsoid(tr, (tx, 0.18, tz), (0.17, 0.14, 0.14), "troll-green", segs=10, rings=5, smooth=False)
    for sx in (-1, 1):
        strut(tr, (tx + sx * 0.14, 0.19, tz), (tx + sx * 0.30, 0.24, tz - 0.02), 0.045, 0.012, "troll-green", sides=5)
        ellipsoid(tr, (tx + sx * 0.065, 0.20, tz + 0.12), (0.032, 0.026, 0.016), "bulbs", segs=7, rings=3, smooth=False)
        ellipsoid(tr, (tx + sx * 0.065, 0.20, tz + 0.135), (0.014, 0.014, 0.010), "chrome-dark", segs=6, rings=3)
        rot_box(tr, (tx + sx * 0.07, 0.245, tz + 0.13), (0.095, 0.024, 0.024), (0, 0, -18 * sx), "troll-dark", bevel=0.004)
        # Little green troll hands gripping the bottom edge of the fence!
        ellipsoid(tr, (tx + sx * 0.24, 0.08, tz + 0.08), (0.065, 0.045, 0.055), "troll-green", segs=7, rings=3, smooth=False)
    ellipsoid(tr, (tx, 0.15, tz + 0.145), (0.042, 0.030, 0.036), "troll-dark", segs=7, rings=3, smooth=False)
    room.hotspot("troll", tr.finish("troll"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("feed", COLOURS)
    body = room.body()
    wall = build_aviary_square(room, body)
    body.finish("feed")

    build_square_left(room, wall)
    build_band_page_corner(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
