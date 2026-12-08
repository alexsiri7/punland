"""The band's page (`scene/feed`, rebuilt for #357, quality pass #636): social media made literal
(#352). A little grassy plot of land in the online void fronted by wooden fence posts topped with
bevelled empty post frames (aligned to `PAGE_FRAME_XS` / `PAGE_FRAME_Y` in `three3d/room.ts`), a
Sign-gold [BAND NAME] banner behind the fence (`band-name`, `follower-sub`), an empty avatar frame
on a wrought-iron scroll bracket, a bevelled heart-shaped mechanical tally counter at 0
(`hit_likes`), and floor-edge tab-icon exits (`hit_timeline`, `hit_inbox`, `hit_photo-booth`).
Preserves `hit_page`, `hit_likes`, and `feed.json`'s walkable scroll-bar floor.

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
    build_online_base,
    ellipsoid,
    extrude_xy,
    heart_outline,
    lathe,
    rot_box,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def build_band_plot(room: Room, wall: float) -> None:
    """`hit_page`: the grassy plot of land with low-poly grass tufts & kerb edging, chamfered
    wooden fence posts with pyramid finials topped with framed polaroid post holders, riveted
    Sign-gold [BAND NAME] banner on turned poles with marquee accent lamps, and a hanging
    wrought-iron-bracketed empty avatar frame."""
    page = room.body()
    # Stepped bevelled chrome + timber kerb edging + brass corner brackets + lush grass plot
    bevel_box(page, (-2.64, 0.0, wall - 1.44), (2.54, 0.065, wall + 0.10), "chrome-dark", bevel=0.014)
    bevel_box(page, (-2.56, 0.045, wall - 1.36), (2.46, 0.120, wall + 0.04), "wood-dark", bevel=0.012)
    bevel_box(page, (-2.47, 0.105, wall - 1.27), (2.37, 0.168, wall - 0.02), "grass", bevel=0.010)
    # Lighter grass inner lawn highlight patch + low-poly angular grass tufts & tiny buds
    bevel_box(page, (-2.26, 0.162, wall - 1.12), (2.16, 0.180, wall - 0.14), "grass-light", bevel=0.006)
    for cx in (-2.54, 2.44):
        for cz in (wall - 1.34, wall + 0.03):
            bevel_box(page, (cx - 0.05, 0.04, cz - 0.05), (cx + 0.05, 0.132, cz + 0.05), "brass", bevel=0.008)
    tuft_spots = (
        (-2.34, wall - 0.20, 0.12), (-1.75, wall - 0.34, 0.10), (-0.82, wall - 0.24, 0.11),
        (0.24, wall - 0.28, 0.11), (1.28, wall - 0.22, 0.10), (2.18, wall - 0.30, 0.12),
        (-1.42, wall - 1.05, 0.12), (0.65, wall - 1.08, 0.11), (1.92, wall - 1.02, 0.12),
    )
    for tx, tz, th in tuft_spots:
        for ang, tilt, col in ((-30, 18, "grass-light"), (10, -14, "grass"), (45, 20, "grass-light")):
            rot_box(page, (tx, 0.17 + th * 0.45, tz), (0.026, th, 0.012), (tilt, ang, 0), col)
    for fx, fz, fcol in ((-2.28, wall - 0.25, "gold"), (1.34, wall - 0.26, "cream"), (2.14, wall - 0.34, "gold")):
        ellipsoid(page, (fx, 0.245, fz), (0.022, 0.016, 0.022), fcol, segs=6, rings=3)

    # Timber fence posts along the front of the plot (5 posts with bevelled pyramid caps + 2 rails)
    post_xs = (-2.20, -1.15, -0.10, 0.95, 2.00)
    fz = wall - 0.08
    for px in post_xs:
        bevel_box(page, (px - 0.092, 0.0, fz - 0.092), (px + 0.092, 0.145, fz + 0.092), "wood-dark", bevel=0.012)
        bevel_box(page, (px - 0.074, 0.125, fz - 0.074), (px + 0.074, 1.12, fz + 0.074), "wood", bevel=0.010)
        # Bevelled wood collar + pyramidal timber cap + brass finial stud
        bevel_box(page, (px - 0.100, 1.105, fz - 0.100), (px + 0.100, 1.168, fz + 0.100), "wood-warm", bevel=0.010)
        page.hull(
            [
                (px - 0.086, 1.168, fz - 0.086), (px + 0.086, 1.168, fz - 0.086),
                (px + 0.086, 1.168, fz + 0.086), (px - 0.086, 1.168, fz + 0.086),
                (px, 1.242, fz),
            ],
            "wood-warm",
        )
        ellipsoid(page, (px, 1.248, fz), (0.018, 0.018, 0.018), "brass", segs=6, rings=3)
        # Iron strap brackets & brass nail studs fixing the rails to each post
        for ry in (0.42, 0.86):
            bevel_box(page, (px - 0.082, ry - 0.062, fz - 0.076), (px + 0.082, ry + 0.062, fz + 0.078), "chrome-dark", bevel=0.005)
            ellipsoid(page, (px, ry, fz + 0.082), (0.018, 0.018, 0.012), "brass", segs=6, rings=3)
    for ry in (0.42, 0.86):
        bevel_box(page, (-2.22, ry - 0.055, fz - 0.032), (2.02, ry + 0.055, fz + 0.032), "wood-warm", bevel=0.008)
        page.hull(box((-2.22, ry + 0.044, fz - 0.036), (2.02, ry + 0.062, fz + 0.036)), "wood-dark")

    # Four framed polaroid-style empty post holders mounted atop the fence bays.
    # Contract: centres match PAGE_FRAME_XS = [-1.675, -0.625, 0.425, 1.475], PAGE_FRAME_Y = 1.39
    # with unobstructed flat front surface for 0.42 x 0.42 band portraits (three3d/room.ts).
    for i in range(4):
        cx = 0.5 * (post_xs[i] + post_xs[i + 1])
        # Wooden mounting stem + brass collar clasping top rail
        bevel_box(page, (cx - 0.055, 0.86, fz - 0.052), (cx + 0.055, 1.11, fz + 0.052), "wood-dark", bevel=0.008)
        bevel_box(page, (cx - 0.075, 1.04, fz - 0.060), (cx + 0.075, 1.095, fz + 0.060), "brass", bevel=0.006)
        # Stepped bevelled polaroid gallery frame (outer dark bezel, mid light rim, inner dark mat)
        bevel_box(page, (cx - 0.375, 1.08, fz - 0.058), (cx + 0.375, 1.70, fz + 0.044), "chrome-dark", bevel=0.014)
        bevel_box(page, (cx - 0.350, 1.105, fz - 0.038), (cx + 0.350, 1.675, fz + 0.060), "chrome-light", bevel=0.012)
        # Subtle glowing teal header bar along top frame rim
        page.hull(box((cx - 0.31, 1.645, fz + 0.055), (cx + 0.31, 1.668, fz + 0.072)), "teal-dark")
        # Inner flat portrait recess centred at (cx, 1.39) — >= 0.56 x 0.46 clear for 0.42 portrait
        bevel_box(page, (cx - 0.285, 1.165, fz + 0.048), (cx + 0.285, 1.615, fz + 0.074), "chrome-mid", bevel=0.006)
        # Glowing corner indicator dot + bevelled "+" icon centred at y = 1.39
        bevel_box(page, (cx + 0.220, 1.545, fz + 0.068), (cx + 0.268, 1.592, fz + 0.086), "screen-glow", bevel=0.005)
        bevel_box(page, (cx - 0.110, 1.370, fz + 0.070), (cx + 0.110, 1.410, fz + 0.094), "slate", bevel=0.006)
        bevel_box(page, (cx - 0.020, 1.280, fz + 0.070), (cx + 0.020, 1.500, fz + 0.094), "slate", bevel=0.006)

    # Hanging empty avatar frame on the leftmost post with wrought-iron scroll bracket & brass chains
    ax, ay, az = -2.48, 1.54, fz + 0.07
    strut(page, (-2.20, 1.12, fz), (-2.20, 2.02, fz), 0.044, 0.038, "wood", sides=8)
    lathe(page, -2.20, fz, [(2.00, 0.048), (2.05, 0.064), (2.11, 0.052), (2.16, 0.016)], "gold", sides=10)
    strut(page, (-2.20, 1.96, fz), (-2.80, 1.96, az), 0.024, 0.022, "chrome-dark", sides=6)
    ellipsoid(page, (-2.82, 1.96, az), (0.036, 0.036, 0.036), "brass", segs=8, rings=4)
    # Decorative curved iron scroll brace under the bracket arm
    strut(page, (-2.20, 1.68, fz), (-2.38, 1.84, az), 0.016, 0.016, "brass", sides=6)
    strut(page, (-2.38, 1.84, az), (-2.56, 1.96, az), 0.016, 0.016, "brass", sides=6)
    for dx in (-0.18, 0.18):
        strut(page, (ax + dx, 1.96, az), (ax + dx, ay + 0.28, az), 0.011, 0.011, "brass", sides=6)
        ellipsoid(page, (ax + dx, 1.96, az), (0.022, 0.022, 0.022), "gold", segs=6, rings=3)
    bevel_box(page, (ax - 0.31, ay - 0.31, az - 0.048), (ax + 0.31, ay + 0.31, az + 0.042), "wood-dark", bevel=0.014)
    bevel_box(page, (ax - 0.285, ay - 0.285, az - 0.030), (ax + 0.285, ay + 0.285, az + 0.052), "gold", bevel=0.012)
    bevel_box(page, (ax - 0.225, ay - 0.225, az + 0.040), (ax + 0.225, ay + 0.225, az + 0.070), "chrome-mid", bevel=0.006)

    # Tall Sign-gold [BAND NAME] banner strung on turned poles behind the fence
    # Contract: `band-name` at (-0.05, 2.38, bz + 0.07), `follower-sub` at (-0.05, 2.13, bz + 0.07)
    bz = wall - 0.95
    for px in (-1.85, 1.75):
        lathe(page, px, bz, [(0.08, 0.11), (0.14, 0.095), (0.20, 0.062)], "chrome-dark", sides=10, smooth=False)
        strut(page, (px, 0.16, bz), (px, 2.74, bz), 0.048, 0.042, "wood-dark", sides=8)
        for collar_y in (1.98, 2.66):
            lathe(page, px, bz, [(collar_y - 0.025, 0.062), (collar_y + 0.025, 0.062)], "brass", sides=10, smooth=False)
        lathe(page, px, bz, [(2.72, 0.054), (2.78, 0.078), (2.86, 0.068), (2.92, 0.018)], "gold", sides=10)
    # Chamfered main banner board + stepped Sign-gold crown & footer rails + brass corner rosettes
    bevel_box(page, (-1.94, 2.00, bz - 0.070), (1.84, 2.66, bz + 0.052), "chrome-dark", bevel=0.016)
    bevel_box(page, (-1.88, 2.05, bz + 0.036), (1.78, 2.61, bz + 0.060), "chrome-mid", bevel=0.008)
    bevel_box(page, (-1.98, 2.61, bz - 0.045), (1.88, 2.69, bz + 0.088), "gold", bevel=0.012)
    bevel_box(page, (-1.98, 1.97, bz - 0.045), (1.88, 2.05, bz + 0.088), "gold", bevel=0.012)
    # Subtle side endcaps & brass corner rivets
    for sx in (-1.94, 1.84):
        bevel_box(page, (sx - 0.032, 2.02, bz - 0.035), (sx + 0.032, 2.64, bz + 0.075), "brass", bevel=0.008)
    for rx in (-1.88, 1.78):
        for ry in (2.01, 2.65):
            ellipsoid(page, (rx, ry, bz + 0.090), (0.028, 0.028, 0.016), "brass", segs=8, rings=3)
    # Row of small warm marquee accent bulbs along the top banner rail
    for bx in (-1.45, -0.75, -0.05, 0.65, 1.35):
        ellipsoid(page, (bx, 2.71, bz + 0.055), (0.026, 0.026, 0.026), "bulbs", segs=8, rings=4)

    signs = [
        room.sign("band-name", "[BAND NAME]", "gold", 0.36, (-0.05, 2.38, bz + 0.07), spacing=1.22),
        room.sign("follower-sub", "0 FOLLOWERS · 0 POSTS", "muted", 0.13, (-0.05, 2.13, bz + 0.07), spacing=1.18),
        room.sign("avatar-mark", "?", "slate", 0.26, (ax, ay, az + 0.08)),
    ]
    room.hotspot("page", page.finish("page"), *signs)


def build_like_counter(room: Room, wall: float) -> None:
    """`hit_likes`: sculpted twin-lobed 3D red heart mechanical tally counter on a turned
    cast-iron pedestal with brass ratchet crank and bevelled recessed counter drum."""
    like = room.body()
    cx, cz = 2.55, wall + 0.12
    # Stepped lathed cast-iron pedestal stand + brass foot ring & collar
    lathe(like, cx, cz, [(0.0, 0.31), (0.03, 0.31), (0.05, 0.29)], "brass", sides=14, smooth=False)
    lathe(like, cx, cz, [(0.04, 0.28), (0.09, 0.24), (0.14, 0.14), (0.18, 0.09)], "chrome-dark", sides=14)
    lathe(like, cx, cz, [(0.17, 0.082), (0.22, 0.082)], "brass", sides=12)
    strut(like, (cx, 0.20, cz), (cx, 0.64, cz), 0.054, 0.048, "chrome-light", sides=10)
    lathe(like, cx, cz, [(0.56, 0.092), (0.63, 0.074)], "brass", sides=12)

    # Multi-stepped chamfered 3D twin-lobed heart (outer brass bezel + crimson body + front stepped bevel)
    extrude_xy(like, heart_outline(cx, 0.98, 0.0285, n=32), cz - 0.135, cz + 0.105, "brass", smooth=False)
    extrude_xy(like, heart_outline(cx, 0.98, 0.0262, n=32), cz - 0.150, cz + 0.140, "red", smooth=False)
    extrude_xy(like, heart_outline(cx, 0.98, 0.0235, n=32), cz + 0.135, cz + 0.156, "red-dark", smooth=False)
    extrude_xy(like, heart_outline(cx, 0.98, 0.0218, n=32), cz + 0.150, cz + 0.164, "red", smooth=False)

    # Mechanical clicker ratchet hub + crank arm + turned Sign-gold grip knob on right side
    strut(like, (cx + 0.35, 0.96, cz - 0.04), (cx + 0.42, 0.96, cz - 0.04), 0.055, 0.055, "chrome-dark", sides=10)
    strut(like, (cx + 0.38, 0.96, cz), (cx + 0.56, 1.09, cz), 0.024, 0.020, "brass", sides=8)
    ellipsoid(like, (cx + 0.57, 1.10, cz), (0.066, 0.066, 0.066), "gold", segs=10, rings=5)
    ellipsoid(like, (cx + 0.57, 1.10, cz + 0.055), (0.022, 0.022, 0.016), "bulbs", segs=6, rings=3)

    # Recessed brass-bezelled mechanical tally drum window showing 0 with drum divider ticks
    bevel_box(like, (cx - 0.24, 0.785, cz + 0.145), (cx + 0.24, 1.105, cz + 0.192), "brass", bevel=0.012)
    bevel_box(like, (cx - 0.205, 0.818, cz + 0.168), (cx + 0.205, 1.072, cz + 0.206), "chrome-dark", bevel=0.008)
    bevel_box(like, (cx - 0.165, 0.845, cz + 0.196), (cx + 0.165, 1.045, cz + 0.216), "cream", bevel=0.006)
    for dx in (-0.115, 0.115):
        like.hull(box((cx + dx - 0.007, 0.855, cz + 0.212), (cx + dx + 0.007, 1.035, cz + 0.222)), "slate")
    count = room.sign("like-count", "0", "chrome-dark", 0.17, (cx, 0.945, cz + 0.228))
    room.hotspot("likes", like.finish("likes"), count)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("feed", ONLINE_COLOURS)
    body = room.body()
    # Place scroll thumb cleanly between FEED and INBOX tabs so there is zero overlap
    wall, _ = build_online_base(room, body, wall_row=496, thumb_rect=(262, 574, 210, 24))
    body.finish("feed")

    build_band_plot(room, wall)
    build_like_counter(room, wall)

    # Literal 3D tab-icon exits along the floor edge (strict=False until Annie exports exits)
    tab_exit(room, "timeline", "trough", -2.55, -0.05, label="FEED")
    tab_exit(room, "inbox", "inbox", 0.05, -0.05, label="INBOX")
    tab_exit(room, "photo-booth", "camera", 2.55, -0.05, label="PHOTO")

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
