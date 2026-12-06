"""The band's page (`scene/feed`, rebuilt for #357): social media made literal (#352). A little
grassy plot of land in the online void fronted by wooden fence posts topped with empty post frames,
a Sign-gold [BAND NAME] banner behind the fence, an empty avatar frame on a post, a heart-shaped
mechanical tally counter at 0 (`hit_likes`), and floor-edge tab-icon exits (`hit_timeline`,
`hit_inbox`, `hit_photo-booth`). Preserves `hit_page`, `hit_likes`, and `feed.json`'s walkable
scroll-bar floor.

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
    build_online_base,
    ellipsoid,
    extrude_xy,
    lathe,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def build_band_plot(room: Room, wall: float) -> None:
    """`hit_page`: the grassy plot of land, literal chamfered wooden fence posts with pyramid
    finials topped with framed polaroid post holders, riveted Sign-gold [BAND NAME] banner on
    turned poles behind the fence, and a hanging brass-bracketed empty avatar frame."""
    page = room.body()
    # Stepped timber kerb + brass corner brackets + lush grass plot behind the scroll bar
    page.hull(box((-2.60, 0.0, wall - 1.40), (2.50, 0.06, wall + 0.08)), "chrome-dark")
    page.hull(box((-2.54, 0.04, wall - 1.34), (2.44, 0.11, wall + 0.04)), "wood-dark")
    page.hull(box((-2.46, 0.10, wall - 1.26), (2.36, 0.16, wall - 0.02)), "grass")
    for cx in (-2.54, 2.44):
        for cz in (wall - 1.34, wall + 0.04):
            page.hull(box((cx - 0.04, 0.04, cz - 0.04), (cx + 0.04, 0.12, cz + 0.04)), "brass")

    # Timber fence posts along the front of the plot (5 posts with bevelled pyramid caps + 2 rails)
    post_xs = (-2.20, -1.15, -0.10, 0.95, 2.00)
    fz = wall - 0.08
    for px in post_xs:
        page.hull(box((px - 0.085, 0.0, fz - 0.085), (px + 0.085, 0.14, fz + 0.085)), "wood-dark")
        page.hull(box((px - 0.072, 0.12, fz - 0.072), (px + 0.072, 1.12, fz + 0.072)), "wood")
        # Bevelled wood collar + pyramidal timber cap
        page.hull(box((px - 0.095, 1.11, fz - 0.095), (px + 0.095, 1.165, fz + 0.095)), "wood-warm")
        page.hull(
            [
                (px - 0.082, 1.165, fz - 0.082), (px + 0.082, 1.165, fz - 0.082),
                (px + 0.082, 1.165, fz + 0.082), (px - 0.082, 1.165, fz + 0.082),
                (px, 1.23, fz),
            ],
            "wood-warm",
        )
        # Brass nail studs fixing the rails to each post
        for ry in (0.42, 0.86):
            ellipsoid(page, (px, ry, fz + 0.076), (0.016, 0.016, 0.010), "brass", segs=6, rings=3)
    for ry in (0.42, 0.86):
        page.hull(box((-2.22, ry - 0.055, fz - 0.032), (2.02, ry + 0.055, fz + 0.032)), "wood-warm")
        page.hull(box((-2.22, ry + 0.042, fz - 0.038), (2.02, ry + 0.062, fz + 0.038)), "wood-dark")

    # Four framed polaroid-style empty post holders mounted atop the fence bays
    for i in range(4):
        cx = 0.5 * (post_xs[i] + post_xs[i + 1])
        page.hull(box((cx - 0.045, 0.88, fz - 0.045), (cx + 0.045, 1.12, fz + 0.045)), "wood-dark")
        page.hull(box((cx - 0.36, 1.09, fz - 0.055), (cx + 0.36, 1.67, fz + 0.045)), "chrome-dark")
        page.hull(box((cx - 0.34, 1.11, fz - 0.04), (cx + 0.34, 1.65, fz + 0.058)), "chrome-light")
        page.hull(box((cx - 0.28, 1.18, fz + 0.048), (cx + 0.28, 1.60, fz + 0.072)), "chrome-mid")
        # Glowing corner indicator dot + bevelled "+" icon
        page.hull(box((cx + 0.22, 1.54, fz + 0.068), (cx + 0.27, 1.59, fz + 0.085)), "screen-glow")
        page.hull(box((cx - 0.11, 1.37, fz + 0.072), (cx + 0.11, 1.41, fz + 0.095)), "slate")
        page.hull(box((cx - 0.02, 1.28, fz + 0.072), (cx + 0.02, 1.50, fz + 0.095)), "slate")

    # Hanging empty avatar frame on the leftmost post with wrought-iron bracket & twin brass chains
    ax, ay, az = -2.44, 1.36, fz + 0.07
    strut(page, (-2.20, 1.12, fz), (-2.20, 1.84, fz), 0.042, 0.038, "wood", sides=8)
    ellipsoid(page, (-2.20, 1.87, fz), (0.052, 0.052, 0.052), "gold", segs=8, rings=4)
    strut(page, (-2.20, 1.78, fz), (-2.74, 1.78, az), 0.024, 0.022, "chrome-dark", sides=6)
    strut(page, (-2.20, 1.56, fz), (-2.42, 1.78, az), 0.016, 0.016, "brass", sides=6)
    for dx in (-0.18, 0.18):
        strut(page, (ax + dx, 1.78, az), (ax + dx, ay + 0.28, az), 0.010, 0.010, "brass", sides=6)
    page.hull(box((ax - 0.30, ay - 0.30, az - 0.045), (ax + 0.30, ay + 0.30, az + 0.04)), "wood-dark")
    page.hull(box((ax - 0.28, ay - 0.28, az - 0.03), (ax + 0.28, ay + 0.28, az + 0.05)), "gold")
    page.hull(box((ax - 0.22, ay - 0.22, az + 0.04), (ax + 0.22, ay + 0.22, az + 0.068)), "chrome-mid")

    # Tall Sign-gold [BAND NAME] banner strung on turned poles behind the fence
    bz = wall - 0.95
    for px in (-1.85, 1.75):
        strut(page, (px, 0.08, bz), (px, 2.74, bz), 0.048, 0.042, "wood-dark", sides=8)
        lathe(page, px, bz, [(2.72, 0.052), (2.77, 0.072), (2.84, 0.065), (2.89, 0.020)], "gold", sides=10)
    page.hull(box((-1.92, 2.02, bz - 0.065), (1.82, 2.64, bz + 0.05)), "chrome-dark")
    # Stepped Sign-gold frame rails + corner brass rivets
    page.hull(box((-1.96, 2.61, bz - 0.04), (1.86, 2.68, bz + 0.085)), "gold")
    page.hull(box((-1.96, 1.98, bz - 0.04), (1.86, 2.05, bz + 0.085)), "gold")
    for rx in (-1.88, 1.78):
        for ry in (2.015, 2.645):
            ellipsoid(page, (rx, ry, bz + 0.086), (0.024, 0.024, 0.015), "brass", segs=8, rings=3)

    signs = [
        room.sign("band-name", "[BAND NAME]", "gold", 0.36, (-0.05, 2.38, bz + 0.07), spacing=1.22),
        room.sign("follower-sub", "0 FOLLOWERS · 0 POSTS", "muted", 0.13, (-0.05, 2.13, bz + 0.07), spacing=1.18),
        room.sign("avatar-mark", "?", "slate", 0.26, (ax, ay, az + 0.08)),
    ]
    room.hotspot("page", page.finish("page"), *signs)


def build_like_counter(room: Room, wall: float) -> None:
    """`hit_likes`: sculpted twin-lobed 3D red heart mechanical tally counter on a turned
    cast-iron pedestal with brass side crank and recessed counter drum."""
    like = room.body()
    cx, cz = 2.55, wall + 0.12
    # Stepped lathed cast-iron pedestal stand + brass collar
    lathe(like, cx, cz, [(0.0, 0.30), (0.06, 0.28), (0.11, 0.20), (0.16, 0.10)], "chrome-dark", sides=14)
    lathe(like, cx, cz, [(0.15, 0.075), (0.20, 0.075)], "brass", sides=12)
    strut(like, (cx, 0.18, cz), (cx, 0.64, cz), 0.054, 0.048, "chrome-light", sides=10)
    lathe(like, cx, cz, [(0.56, 0.085), (0.63, 0.070)], "brass", sides=12)

    # True smooth twin-lobed 3D heart silhouette (parametric heart curve, CCW)
    def heart_outline(scale: float) -> list[tuple[float, float]]:
        pts = []
        n = 28
        for i in range(n):
            t = 2.0 * math.pi * i / n
            hx = 16.0 * (math.sin(t) ** 3)
            hy = 13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((cx + hx * scale, 0.98 + hy * scale))
        return list(reversed(pts))

    # Outer gold bezel rim + rich crimson sculpted heart body
    extrude_xy(like, heart_outline(0.0275), cz - 0.13, cz + 0.11, "brass", smooth=False)
    extrude_xy(like, heart_outline(0.0255), cz - 0.15, cz + 0.145, "red", smooth=False)

    # Mechanical clicker crank arm on the right side with turned wooden grip knob
    strut(like, (cx + 0.36, 0.96, cz), (cx + 0.54, 1.07, cz), 0.024, 0.020, "brass", sides=8)
    ellipsoid(like, (cx + 0.55, 1.08, cz), (0.062, 0.062, 0.062), "gold", segs=10, rings=5)

    # Recessed brass-bezelled mechanical tally drum window showing 0
    like.hull(box((cx - 0.23, 0.79, cz + 0.135), (cx + 0.23, 1.09, cz + 0.175)), "brass")
    like.hull(box((cx - 0.20, 0.82, cz + 0.155), (cx + 0.20, 1.06, cz + 0.188)), "chrome-dark")
    like.hull(box((cx - 0.16, 0.845, cz + 0.182), (cx + 0.16, 1.035, cz + 0.200)), "cream")
    count = room.sign("like-count", "0", "chrome-dark", 0.165, (cx, 0.94, cz + 0.212))
    room.hotspot("likes", like.finish("likes"), count)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("feed", ONLINE_COLOURS)
    body = room.body()
    wall, _ = build_online_base(room, body, wall_row=496)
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
