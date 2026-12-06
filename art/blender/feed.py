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

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import ONLINE_COLOURS, build_online_base, strut, tab_exit
from lib.scene import Room, box, ellipse, rect, rounded


def build_band_plot(room: Room, wall: float) -> None:
    """`hit_page`: the grassy plot of land, literal wooden fence posts topped with four empty
    post frames, Sign-gold [BAND NAME] banner on timber poles behind the fence, and an empty
    avatar picture frame hanging on the left post."""
    page = room.body()
    # Little raised plot of grass/turf behind the scroll bar
    page.hull(box((-2.55, 0.0, wall - 1.35), (2.45, 0.08, wall + 0.05)), "wood-dark")
    page.hull(box((-2.48, 0.08, wall - 1.28), (2.38, 0.14, wall - 0.02)), "grass")

    # Timber fence posts along the front of the plot (5 posts + 2 horizontal rails)
    post_xs = (-2.20, -1.15, -0.10, 0.95, 2.00)
    fz = wall - 0.08
    for px in post_xs:
        page.hull(box((px - 0.075, 0.0, fz - 0.075), (px + 0.075, 1.12, fz + 0.075)), "wood")
        # Bevelled wood post cap
        page.hull(box((px - 0.09, 1.12, fz - 0.09), (px + 0.09, 1.18, fz + 0.09)), "wood-warm")
    for ry in (0.42, 0.86):
        page.hull(box((-2.22, ry - 0.05, fz - 0.03), (2.02, ry + 0.05, fz + 0.03)), "wood-warm")

    # Four empty post frames mounted atop the fence bays (literal "no posts yet"!)
    for i in range(4):
        cx = 0.5 * (post_xs[i] + post_xs[i + 1])
        # Mounting peg + dark UI frame with "+" sign inside
        page.hull(box((cx - 0.04, 0.88, fz - 0.04), (cx + 0.04, 1.12, fz + 0.04)), "wood-dark")
        page.hull(box((cx - 0.34, 1.10, fz - 0.05), (cx + 0.34, 1.66, fz + 0.05)), "chrome-light")
        page.hull(box((cx - 0.29, 1.15, fz + 0.04), (cx + 0.29, 1.61, fz + 0.07)), "chrome-mid")
        # Subtle muted "+" icon in the empty frame
        page.hull(box((cx - 0.10, 1.36, fz + 0.07), (cx + 0.10, 1.40, fz + 0.09)), "slate")
        page.hull(box((cx - 0.02, 1.28, fz + 0.07), (cx + 0.02, 1.48, fz + 0.09)), "slate")

    # Hanging empty avatar frame on the leftmost post (a picture of nobody!)
    ax, ay, az = -2.42, 1.38, fz + 0.06
    strut(page, (-2.20, 1.72, fz), (-2.55, 1.72, az), 0.025, 0.025, "wood-dark", sides=6)
    strut(page, (-2.20, 1.12, fz), (-2.20, 1.78, fz), 0.04, 0.04, "wood", sides=6)
    page.hull(box((ax - 0.28, ay - 0.28, az - 0.04), (ax + 0.28, ay + 0.28, az + 0.04)), "gold")
    page.hull(box((ax - 0.23, ay - 0.23, az + 0.03), (ax + 0.23, ay + 0.23, az + 0.06)), "chrome-mid")

    # Tall Sign-gold [BAND NAME] banner strung on poles behind the fence
    bz = wall - 0.95
    for px in (-1.85, 1.75):
        strut(page, (px, 0.08, bz), (px, 2.75, bz), 0.045, 0.042, "wood-dark", sides=6)
        page.hull(box((px - 0.07, 2.74, bz - 0.07), (px + 0.07, 2.82, bz + 0.07)), "gold")
    page.hull(box((-1.92, 2.02, bz - 0.06), (1.82, 2.64, bz + 0.05)), "chrome-dark")
    # Sign-gold border rails
    page.hull(box((-1.94, 2.61, bz - 0.04), (1.84, 2.67, bz + 0.08)), "gold")
    page.hull(box((-1.94, 1.99, bz - 0.04), (1.84, 2.05, bz + 0.08)), "gold")

    signs = [
        room.sign("band-name", "[BAND NAME]", "gold", 0.36, (-0.05, 2.38, bz + 0.07), spacing=1.22),
        room.sign("follower-sub", "0 FOLLOWERS · 0 POSTS", "muted", 0.13, (-0.05, 2.13, bz + 0.07), spacing=1.18),
        room.sign("avatar-mark", "?", "slate", 0.26, (ax, ay, az + 0.075)),
    ]
    room.hotspot("page", page.finish("page"), *signs)


def build_like_counter(room: Room, wall: float) -> None:
    """`hit_likes`: big heart-shaped floor-standing mechanical tally counter (like a gate clicker)
    stuck at 0."""
    like = room.body()
    cx, cz = 2.55, wall + 0.12
    # Cast-iron pedestal stand
    like.hull(box((cx - 0.28, 0.0, cz - 0.18), (cx + 0.28, 0.12, cz + 0.18)), "chrome-dark")
    strut(like, (cx, 0.10, cz), (cx, 0.62, cz), 0.055, 0.048, "chrome-light", sides=8)
    # Big stylized faceted red heart housing
    like.hull(
        [
            (cx, 0.56, cz - 0.14), (cx, 0.56, cz + 0.14),
            (cx - 0.38, 1.02, cz - 0.14), (cx - 0.38, 1.02, cz + 0.14),
            (cx + 0.38, 1.02, cz - 0.14), (cx + 0.38, 1.02, cz + 0.14),
            (cx - 0.20, 1.24, cz - 0.14), (cx - 0.20, 1.24, cz + 0.14),
            (cx + 0.20, 1.24, cz - 0.14), (cx + 0.20, 1.24, cz + 0.14),
        ],
        "red",
    )
    # Mechanical clicker lever on the right side + gold rim
    strut(like, (cx + 0.34, 0.92, cz), (cx + 0.50, 1.04, cz), 0.022, 0.022, "brass", sides=6)
    like.hull(box((cx + 0.46, 1.01, cz - 0.05), (cx + 0.56, 1.11, cz + 0.05)), "gold")
    # Dark mechanical tally drum window showing 0
    like.hull(box((cx - 0.20, 0.78, cz + 0.12), (cx + 0.20, 1.04, cz + 0.17)), "chrome-dark")
    like.hull(box((cx - 0.16, 0.81, cz + 0.16), (cx + 0.16, 1.01, cz + 0.18)), "cream")
    count = room.sign("like-count", "0", "chrome-dark", 0.16, (cx, 0.91, cz + 0.19))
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
