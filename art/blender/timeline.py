"""The Feed (`scene/timeline`, redesigned): Instagram / Reddit hybrid & endless Doomscrolling
corridor! A sleek retro-modern gallery corridor with a full-width moving airport travelator
(`belt_chevrons`) pulling everything steadily leftward into towering glowing crimson/iron double
doors labeled "DOOM" (`hit_doom`) leaking eerie violet mist. Along the back gallery wall glide
the 5 interactive Feed stations (`hit_grazers`, `hit_thread`, `hit_hashtag`, `hit_stories`,
`hit_suggested`) framed by red Upvote (▲) and violet Downvote (▼) arrows; Three.js scrolls them
continuously into the DOOM doors and cycles them smoothly back from the right!

    blender -b --factory-startup --python art/blender/timeline.py -- \\
        --out frontend/public/models/scenes/timeline.glb \\
        [--previews docs/screenshots/blender/timeline]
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
    "corridor-wall": "#DDD5C6",   # warm gallery cream
    "corridor-rib": "#B8AE9E",    # architectural steel/plaster ribs
    "corridor-floor": "#8E879C",  # muted violet-slate side apron
    "belt-deck": "#26272E",       # dark moving travelator rubber deck
    "belt-rail": "#4A4A5E",       # brushed metallic travelator curb
    "doom-iron": "#1C1D22",       # ominous heavy door frame
    "doom-red": "#A8362D",        # dramatic crimson DOOM doors
    "doom-mist": "#8A7FA8",       # swirling eerie violet doom mist
    "upvote": "#C8483B",          # Reddit/Feed red-orange upvote arrow
    "downvote": "#6E6A9C",        # violet-blue downvote arrow
}


def add_vote_arrows(body, x: float, y: float, z: float, scale: float = 1.0) -> None:
    """Stacked bold red Upvote (▲) and violet Downvote (▼) arrows."""
    s = scale
    up_poly = [
        (x - 0.055 * s, y + 0.08 * s), (x + 0.055 * s, y + 0.08 * s),
        (x + 0.055 * s, y + 0.22 * s), (x + 0.135 * s, y + 0.22 * s),
        (x, y + 0.39 * s),
        (x - 0.135 * s, y + 0.22 * s), (x - 0.055 * s, y + 0.22 * s),
    ]
    extrude_xy(body, up_poly, z, z + 0.05, "upvote")
    dn_poly = [
        (x - 0.055 * s, y - 0.08 * s), (x + 0.055 * s, y - 0.08 * s),
        (x + 0.055 * s, y - 0.22 * s), (x + 0.135 * s, y - 0.22 * s),
        (x, y - 0.39 * s),
        (x - 0.135 * s, y - 0.22 * s), (x - 0.055 * s, y - 0.22 * s),
    ]
    extrude_xy(body, list(reversed(dn_poly)), z, z + 0.05, "downvote")


def build_corridor_and_belt(room: Room, body) -> float:
    """Closed retro-modern gallery corridor + full-width travelator floor + `belt_chevrons`."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 1.8
    right += 1.8
    back_shell = wall - 1.35
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.0

    # Walkable flat travelator floor at y = 0 + front apron
    room.floor([(-12, wall - 1.1), (12, wall - 1.1), (12, FRONT), (-12, FRONT)], "corridor-floor")
    body.plate([(-12, 0, FRONT), (12, 0, FRONT), (12, 0, 5.5), (-12, 0, 5.5)], "corridor-floor", UP)

    # Closed corridor interior shell
    room.shell(body, left, right, back_shell, ceil_y, "corridor-wall", floor="corridor-floor", ceiling=None)
    body.plate([(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
                (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)], "corridor-rib", (0, -1, 0))
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "corridor-wall")

    # Repeating architectural corridor ribs & ceiling light strips for endless tunnel feel!
    for rx in (-3.8, -2.1, -0.4, 1.3, 3.0, 4.7):
        bevel_box(body, (rx - 0.14, 0.0, back_shell - 0.02), (rx + 0.14, ceil_y, back_shell + 0.18), "corridor-rib", bevel=0.016)
        bevel_box(body, (rx + 0.35, 2.72, back_shell + 0.02), (rx + 1.15, 2.82, back_shell + 0.10), "bulbs", bevel=0.008)
    # Crisp violet trim dado rail running along corridor wall
    bevel_box(body, (left, 2.88, back_shell + 0.02), (right, 3.02, back_shell + 0.16), "violet-dark", bevel=0.010)
    bevel_box(body, (left, 0.0, back_shell + 0.02), (right, 0.22, back_shell + 0.16), "belt-rail", bevel=0.010)

    # Full-width moving airport travelator deck under walkable strip (-3.6..4.4, z = -0.92..-0.06)
    bz0, bz1 = -0.90, -0.06
    body.plate([(-3.8, 0.003, bz0), (4.6, 0.003, bz0), (4.6, 0.003, bz1), (-3.8, 0.003, bz1)], "belt-deck", UP)
    for rail_z in (bz0 - 0.06, bz1 + 0.02):
        bevel_box(body, (-3.8, 0.0, rail_z), (4.6, 0.055, rail_z + 0.06), "belt-rail", bevel=0.008)
        body.plate([(-3.75, 0.058, rail_z + 0.015), (4.55, 0.058, rail_z + 0.015),
                    (4.55, 0.058, rail_z + 0.045), (-3.75, 0.058, rail_z + 0.045)], "screen-glow", UP)

    # Dedicated animated chevron mesh (`belt_chevrons`) pointing LEFT (<<<) toward DOOM!
    chev = room.body()
    bm_z = 0.5 * (bz0 + bz1)
    for k in range(18):
        cx = -3.6 + k * 0.50
        rot_box(chev, (cx, 0.010, bm_z - 0.14), (0.055, 0.012, 0.30), (0, -32, 0), "screen-glow", bevel=0.002)
        rot_box(chev, (cx, 0.010, bm_z + 0.14), (0.055, 0.012, 0.30), (0, 32, 0), "screen-glow", bevel=0.002)
    chev.finish("belt_chevrons")

    return wall


def build_doom_doors(room: Room, wall: float) -> None:
    """`hit_doom`: towering ominous crimson-and-iron double doors on the far left leaking violet mist!"""
    dm = room.body()
    dx, dz = -3.45, wall - 0.35
    # Heavy dark-iron door frame & dark interior recess
    bevel_box(dm, (dx - 0.78, 0.0, dz - 0.18), (dx + 0.78, 2.32, dz + 0.22), "doom-iron", bevel=0.024)
    bevel_box(dm, (dx - 0.62, 0.02, dz - 0.12), (dx + 0.62, 2.16, dz + 0.06), "violet-dark", bevel=0.006)
    # Slightly ajar twin crimson steel doors with vertical handles
    rot_box(dm, (dx - 0.34, 1.08, dz + 0.14), (0.50, 2.10, 0.09), (0, 14, 0), "doom-red", bevel=0.014)
    rot_box(dm, (dx + 0.34, 1.08, dz + 0.14), (0.50, 2.10, 0.09), (0, -14, 0), "doom-red", bevel=0.014)
    for hx in (dx - 0.14, dx + 0.14):
        strut(dm, (hx, 0.86, dz + 0.24), (hx, 1.24, dz + 0.24), 0.022, 0.022, "chrome-light", sides=6)
    # Swirling low-poly violet mist puffs spilling out onto the left end of the travelator!
    for mx, my, mz, rx, ry in (
        (dx + 0.0, 0.32, dz + 0.32, 0.42, 0.22),
        (dx + 0.45, 0.14, dz + 0.42, 0.36, 0.12),
        (dx - 0.22, 0.56, dz + 0.24, 0.24, 0.24),
        (dx + 0.20, 0.46, dz + 0.28, 0.28, 0.22),
    ):
        ellipsoid(dm, (mx, my, mz), (rx, ry, 0.22), "doom-mist", segs=8, rings=4, smooth=False)
    # Glowing overhead DOOM sign!
    bevel_box(dm, (dx - 0.68, 2.34, dz - 0.06), (dx + 0.68, 2.94, dz + 0.24), "doom-iron", bevel=0.016)
    doom_lbl = room.sign("doom-lbl", "DOOM", "red", 0.42, (dx, 2.64, dz + 0.28), spacing=1.18)
    room.hotspot("doom", dm.finish("doom"), doom_lbl, strict=False)


def build_scrolling_feed_stations(room: Room, wall: float) -> None:
    """5 cleanly separated freestanding feed exhibits along the corridor wall that Three.js scrolls
    leftward into the DOOM doors and cycles back from the right!"""
    fz = wall - 0.52

    # 1. `hit_grazers` at x = -1.65: compact wooden feed trough + angular cow & goat + Insta frame
    gr = room.body()
    gx = -1.65
    # Back Insta/Reddit framed post with vote arrows
    bevel_box(gr, (gx - 0.54, 1.18, fz - 0.42), (gx + 0.54, 2.46, fz - 0.32), "chrome-dark", bevel=0.012)
    bevel_box(gr, (gx - 0.48, 1.24, fz - 0.34), (gx + 0.48, 2.40, fz - 0.28), "cream", bevel=0.008)
    bevel_box(gr, (gx - 0.40, 1.48, fz - 0.30), (gx + 0.40, 2.26, fz - 0.25), "teal", bevel=0.006)
    add_vote_arrows(gr, gx + 0.72, 1.82, fz - 0.32, scale=0.82)
    # Wooden grazing trough + 2 compact low-poly grazers (cow + goat)
    bevel_box(gr, (gx - 0.64, 0.38, fz - 0.12), (gx + 0.64, 0.76, fz + 0.26), "wood-warm", bevel=0.012)
    for lx in (gx - 0.52, gx + 0.52):
        strut(gr, (lx, 0.0, fz - 0.06), (lx, 0.40, fz - 0.06), 0.04, 0.04, "wood-dark", sides=6)
        strut(gr, (lx, 0.0, fz + 0.20), (lx, 0.40, fz + 0.20), 0.04, 0.04, "wood-dark", sides=6)
    bevel_box(gr, (gx - 0.56, 0.72, fz - 0.06), (gx + 0.56, 0.80, fz + 0.20), "screen-glow", bevel=0.006)
    # Compact cow (left) & goat (right) leaning over trough
    for ox, coat, snout in ((-0.32, "cream", "spam-pink"), (0.32, "paper", "sepia")):
        ellipsoid(gr, (gx + ox, 0.96, fz - 0.20), (0.19, 0.20, 0.24), coat, segs=8, rings=4, smooth=False)
        ellipsoid(gr, (gx + ox, 1.06, fz + 0.04), (0.12, 0.12, 0.13), coat, segs=8, rings=4, smooth=False)
        bevel_box(gr, (gx + ox - 0.09, 0.96, fz + 0.12), (gx + ox + 0.09, 1.06, fz + 0.24), snout, bevel=0.012)
        for ex in (-0.055, 0.055):
            ellipsoid(gr, (gx + ox + ex, 1.10, fz + 0.16), (0.022, 0.022, 0.014), "chrome-dark", segs=6, rings=3)
    room.hotspot("grazers", gr.finish("grazers"), strict=False)

    # 2. `hit_thread` at x = -0.15: giant ribbed violet yarn spool labeled THREAD + unwinding loops
    th = room.body()
    tx = -0.15
    lathe(th, tx, fz, [(0.0, 0.36), (0.06, 0.36), (0.10, 0.26)], "wood", sides=14)
    prof = []
    for k in range(7):
        y0 = 0.10 + k * 0.11
        prof.extend([(y0, 0.24), (y0 + 0.055, 0.285), (y0 + 0.105, 0.245)])
    lathe(th, tx, fz, prof, "violet", sides=14)
    lathe(th, tx, fz, [(0.87, 0.26), (0.92, 0.36), (0.98, 0.35)], "wood-warm", sides=14)
    bevel_box(th, (tx - 0.28, 0.38, fz + 0.26), (tx + 0.28, 0.64, fz + 0.32), "cream", bevel=0.008)
    # Unwinding yarn tail curling toward DOOM!
    for a, b in zip(
        [(tx - 0.24, 0.26, fz + 0.18), (tx - 0.44, 0.08, fz + 0.28), (tx - 0.68, 0.04, fz + 0.22)],
        [(tx - 0.44, 0.08, fz + 0.28), (tx - 0.68, 0.04, fz + 0.22), (tx - 0.90, 0.04, fz + 0.30)],
    ):
        strut(th, a, b, 0.024, 0.024, "violet", sides=6)
    th_lbl = room.sign("thread-lbl", "THREAD", "chrome-dark", 0.11, (tx, 0.51, fz + 0.34), spacing=1.10)
    room.hotspot("thread", th.finish("thread"), th_lbl, strict=False)

    # 3. `hit_hashtag` at x = 1.15: glossy framed Insta/Reddit # post panel + giant vote arrows
    hg = room.body()
    hx = 1.15
    bevel_box(hg, (hx - 0.54, 0.92, fz - 0.42), (hx + 0.54, 2.42, fz - 0.30), "chrome-dark", bevel=0.014)
    bevel_box(hg, (hx - 0.48, 0.98, fz - 0.32), (hx + 0.48, 2.36, fz - 0.26), "cream", bevel=0.008)
    bevel_box(hg, (hx - 0.40, 1.24, fz - 0.28), (hx + 0.40, 2.22, fz - 0.22), "chrome-mid", bevel=0.006)
    # Bold glowing # bars inside the post frame
    for off in (-0.12, 0.12):
        bevel_box(hg, (hx + off - 0.032, 1.38, fz - 0.22), (hx + off + 0.032, 2.08, fz - 0.18), "screen-glow", bevel=0.004)
        bevel_box(hg, (hx - 0.30, 1.73 + off - 0.032, fz - 0.22), (hx + 0.30, 1.73 + off + 0.032, fz - 0.18), "screen-glow", bevel=0.004)
    add_vote_arrows(hg, hx + 0.70, 1.68, fz - 0.30, scale=0.88)
    room.hotspot("hashtag", hg.finish("hashtag"), strict=False)

    # 4. `hit_stories` at x = 2.45: spinning brass storybook carousel rack (radially symmetric!)
    st = room.body()
    rx = 2.45
    lathe(st, rx, fz, [(0.0, 0.32), (0.08, 0.20), (0.14, 0.08)], "chrome-dark", sides=12)
    strut(st, (rx, 0.12, fz), (rx, 1.74, fz), 0.035, 0.032, "brass", sides=10)
    for tier_y in (0.54, 1.10):
        bevel_box(st, (rx - 0.28, tier_y - 0.03, fz - 0.28), (rx + 0.28, tier_y + 0.02, fz + 0.28), "brass", bevel=0.008)
        bevel_box(st, (rx - 0.20, tier_y + 0.02, fz - 0.20), (rx + 0.20, tier_y + 0.42, fz + 0.20), "wood-dark", bevel=0.008)
        for dx_b, dz_b, col in ((0.0, 0.24, "red"), (0.0, -0.24, "teal"), (0.24, 0.0, "gold"), (-0.24, 0.0, "violet")):
            if abs(dz_b) > 0:
                bevel_box(st, (rx - 0.12, tier_y + 0.03, fz + dz_b - 0.03), (rx + 0.12, tier_y + 0.40, fz + dz_b + 0.03), col, bevel=0.005)
            else:
                bevel_box(st, (rx + dx_b - 0.03, tier_y + 0.03, fz - 0.12), (rx + dx_b + 0.03, tier_y + 0.40, fz + 0.12), col, bevel=0.005)
    st_sign = room.sign("stories-lbl", "STORIES", "red-dark", 0.12, (rx, 1.96, fz + 0.04), spacing=1.14)
    room.hotspot("stories", st.finish("stories"), st_sign, strict=False)

    # 5. `hit_suggested` at x = 3.55: radiant Sign-gold glowing "INTERESTING / SUGGESTED" post!
    sg = room.body()
    sx = 3.55
    lathe(sg, sx, fz - 0.12, [(0.0, 0.24), (0.06, 0.20), (0.12, 0.08)], "brass", sides=12)
    strut(sg, (sx, 0.10, fz - 0.12), (sx, 0.92, fz - 0.12), 0.042, 0.038, "gold", sides=8)
    bevel_box(sg, (sx - 0.50, 0.90, fz - 0.20), (sx + 0.50, 2.28, fz - 0.04), "gold", bevel=0.018)
    bevel_box(sg, (sx - 0.42, 0.98, fz - 0.06), (sx + 0.42, 2.20, fz + 0.00), "bulbs", bevel=0.010)
    s1 = room.sign("suggested-1", "SUGGESTED", "wood-dark", 0.12, (sx, 1.78, fz + 0.02), spacing=1.10)
    s2 = room.sign("suggested-2", "FOR YOU", "red", 0.12, (sx, 1.54, fz + 0.02), spacing=1.12)
    room.hotspot("suggested", sg.finish("suggested"), s1, s2, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(walkable_z=(-0.82, -0.10))
    room = Room("timeline", COLOURS, content=fallback)
    body = room.body()
    wall = build_corridor_and_belt(room, body)
    body.finish("timeline")

    build_doom_doors(room, wall)
    build_scrolling_feed_stations(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
