"""The Cookie-Bridge (`scene/cookie-bridge`): an unavoidable bright pop-up footbridge between the
Phone Home Screen and The Bird Place, completely blocked in the middle by the Girl-Scout Cookie
Badger behind a towering 4-tier brass-and-wood trolley piled sky-high with chocolate-chip cookies
("ACCEPT ALL COOKIES!" / "47 BAKING PARTNERS"). Glass-and-iron bridge spanning a misty cream-and-
lavender digital chasm with floating distant app cubes and an inviting arched spray-teal gate
("THE BIRD PLACE") on the right (`hit_gate`).

    blender -b --factory-startup --python art/blender/cookie-bridge.py -- \\
        --out frontend/public/models/scenes/cookie-bridge.glb \\
        [--previews docs/screenshots/blender/cookie-bridge]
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
    "sky-top": "#D9CDB4",      # bright warm cream digital sky
    "sky-mid": "#E8E4DC",      # luminous screen mist
    "sky-low": "#C8C2D0",      # pale lavender chasm haze
    "bridge-glass": "#B8D6D0", # translucent pale glass walkway deck
    "bridge-iron": "#3A3C46",  # iron bridge railings & deck frame
    "bridge-dark": "#26272E",  # deep iron arch girder
    "dough": "#C99A54",        # baked golden cookies
    "dough-top": "#D8AA64",    # sunlit cookie tops
    "chip": "#3B281B",         # chocolate chips
    "gate-teal": "#4A8B82",    # Bird Place arched ironwork gate
}


def add_cookie(body, cx: float, cy: float, cz: float, r: float = 0.085) -> None:
    """Chunky low-poly chocolate-chip cookie disc stacked on the trolley."""
    lathe(body, cx, cz, [(cy, r * 0.92), (cy + 0.015, r), (cy + 0.032, r * 0.85)], "dough", sides=10, smooth=False)
    for dx, dz in ((-r * 0.35, -r * 0.2), (r * 0.32, -r * 0.25), (0.0, r * 0.32), (-r * 0.15, r * 0.05)):
        ellipsoid(body, (cx + dx, cy + 0.034, cz + dz), (r * 0.16, 0.008, r * 0.16), "chip", segs=5, rings=2, smooth=False)


def build_bridge_shell(room: Room, body) -> float:
    """Closed luminous misty chasm shell + suspended glass-and-iron footbridge."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 1.8
    right += 1.8
    back_shell = wall - 7.5
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.5

    # Walkable flat bridge deck at y = 0 (asset contract) + front apron
    room.floor([(-12.0, wall - 1.2), (12.0, wall - 1.2), (12.0, FRONT), (-12.0, FRONT)], "bridge-glass")
    body.plate([(-12.0, 0.0, FRONT), (12.0, 0.0, FRONT), (12.0, 0.0, 5.5), (-12.0, 0.0, 5.5)], "sky-low", UP)

    # Closed pastel digital-mist sky shell (no dark void in reverse.png or closeups)
    room.shell(body, left, right, back_shell, ceil_y, "sky-mid", floor="sky-low", ceiling=None)
    body.plate(
        [(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
         (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)],
        "sky-top",
        (0, -1, 0),
    )
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "sky-mid")

    # Distant floating poster-depth app-icon cubes & misty cloud bands across the chasm
    for cx, cy, cz, s, col in (
        (-4.8, 2.2, back_shell + 1.0, 0.42, "depth-3"),
        (-2.6, 2.8, back_shell + 0.6, 0.36, "paper"),
        (0.4, 2.9, back_shell + 0.5, 0.32, "depth-3"),
        (3.4, 2.5, back_shell + 0.9, 0.44, "paper"),
        (-3.8, 1.1, back_shell + 1.5, 0.30, "depth-2"),
        (2.2, 1.4, back_shell + 1.4, 0.34, "depth-2"),
    ):
        bevel_box(body, (cx - s, cy - s, cz - 0.12), (cx + s, cy + s, cz + 0.12), col, bevel=0.06)

    # Glass bridge deck mullions & iron edge beams
    deck_z0, deck_z1 = wall - 1.15, 0.05
    for dz in (deck_z0, deck_z1):
        bevel_box(body, (-5.5, -0.14, dz - 0.09), (5.5, 0.06, dz + 0.09), "bridge-iron", bevel=0.015)
    for gx in range(-5, 6):
        x = gx * 0.92
        body.plate([(x - 0.03, 0.004, deck_z0), (x + 0.03, 0.004, deck_z0), (x + 0.03, 0.004, deck_z1), (x - 0.03, 0.004, deck_z1)], "bridge-iron", UP)
        body.plate([(x + 0.05, 0.003, deck_z0 + 0.12), (x + 0.87, 0.003, deck_z0 + 0.12), (x + 0.87, 0.003, deck_z1 - 0.12), (x + 0.05, 0.003, deck_z1 - 0.12)], "screen-glow", UP)

    # Back iron bridge balustrade (balusters + handrails + decorative arch scroll below)
    rz = deck_z0 + 0.02
    bevel_box(body, (-5.2, 0.88, rz - 0.045), (3.1, 0.96, rz + 0.045), "bridge-iron", bevel=0.010)
    bevel_box(body, (-5.2, 0.18, rz - 0.03), (3.1, 0.24, rz + 0.03), "bridge-dark", bevel=0.006)
    for k in range(14):
        px = -4.8 + k * 0.60
        if px > 2.95:
            break
        strut(body, (px, 0.04, rz), (px, 0.90, rz), 0.022, 0.020, "bridge-iron", sides=6)
        if k % 3 == 0:
            ellipsoid(body, (px, 0.98, rz), (0.042, 0.042, 0.042), "brass", segs=8, rings=4)

    return wall


def build_bird_place_gate(room: Room, wall: float) -> None:
    """`hit_gate`: inviting arched spray-teal ironwork gate on the right end of the bridge."""
    gt = room.body()
    gx, gz = 3.10, wall - 0.40
    # Stone parapet abutment walls flanking the gate (spaced wider so the open archway reads cleanly!)
    bevel_box(gt, (gx - 0.16, 0.0, gz - 0.85), (gx + 0.16, 2.28, gz - 0.58), "gate-teal", bevel=0.014)
    bevel_box(gt, (gx - 0.16, 0.0, gz + 0.58), (gx + 0.16, 2.28, gz + 0.85), "gate-teal", bevel=0.014)
    for dz in (-0.72, 0.72):
        bevel_box(gt, (gx - 0.22, 0.0, gz + dz - 0.18), (gx + 0.22, 0.24, gz + dz + 0.18), "teal-dark", bevel=0.012)
        lathe(gt, gx, gz + dz, [(2.28, 0.16), (2.36, 0.18), (2.44, 0.07)], "gold", sides=10)
    # Bold front-facing header sign cleanly above the pillars (zero finial intersection!)
    bevel_box(gt, (gx - 0.80, 2.52, gz - 0.10), (gx + 0.80, 2.98, gz + 0.12), "teal-dark", bevel=0.014)
    bevel_box(gt, (gx - 0.74, 2.57, gz + 0.04), (gx + 0.74, 2.93, gz + 0.14), "gate-teal", bevel=0.008)
    # Open wrought-iron gate bars on back & front edges
    for bar_z in (-0.42, -0.24, 0.24, 0.42):
        strut(gt, (gx + 0.04, 0.08, gz + bar_z), (gx + 0.04, 2.10, gz + bar_z), 0.018, 0.016, "bridge-dark", sides=6)
    sign = room.sign("gate-lbl", "THE BIRD PLACE", "cream", 0.16, (gx, 2.75, gz + 0.16), spacing=1.15)
    room.hotspot("gate", gt.finish("gate"), sign, strict=False)


def build_cookie_trolley(room: Room, wall: float) -> None:
    """`hit_trolley`: absurdly towering 4-tier brass-and-oak serving trolley piled sky-high with
    warm chocolate-chip cookies, complete with 'ACCEPT ALL COOKIES!' and '47 BAKING PARTNERS' signs."""
    tr = room.body()
    tx, tz = 1.25, wall - 0.22
    tw, td = 0.58, 0.42

    # Four caster wheels & vertical turned brass frame posts
    for sx in (-tw + 0.05, tw - 0.05):
        for sz in (-td + 0.05, td - 0.05):
            ellipsoid(tr, (tx + sx, 0.055, tz + sz), (0.055, 0.055, 0.032), "chrome-dark", segs=10, rings=4, smooth=False)
            strut(tr, (tx + sx, 0.09, tz + sz), (tx + sx, 2.15, tz + sz), 0.026, 0.024, "brass", sides=8)
            ellipsoid(tr, (tx + sx, 2.18, tz + sz), (0.042, 0.042, 0.042), "gold", segs=8, rings=4)
    # Push handle on right side
    strut(tr, (tx + tw - 0.02, 1.05, tz - td + 0.08), (tx + tw + 0.16, 1.12, tz - td + 0.08), 0.020, 0.020, "brass", sides=6)
    strut(tr, (tx + tw - 0.02, 1.05, tz + td - 0.08), (tx + tw + 0.16, 1.12, tz + td - 0.08), 0.020, 0.020, "brass", sides=6)
    strut(tr, (tx + tw + 0.16, 1.12, tz - td + 0.06), (tx + tw + 0.16, 1.12, tz + td - 0.06), 0.024, 0.024, "wood-warm", sides=8)

    # 4 wooden shelves piled high with pyramids of golden chocolate-chip cookies!
    tier_ys = (0.30, 0.88, 1.46, 2.02)
    for tier_idx, ty in enumerate(tier_ys):
        bevel_box(tr, (tx - tw, ty - 0.035, tz - td), (tx + tw, ty + 0.025, tz + td), "wood-warm", bevel=0.010)
        # Brass guard rail around each shelf
        for gz_r in (tz - td + 0.02, tz + td - 0.02):
            strut(tr, (tx - tw + 0.04, ty + 0.075, gz_r), (tx + tw - 0.04, ty + 0.075, gz_r), 0.011, 0.011, "gold", sides=6)
        # Cookie pyramid layers per shelf
        layers = 4 if tier_idx == 3 else 3
        for ly in range(layers):
            cy = ty + 0.028 + ly * 0.038
            cols = max(1, 4 - ly)
            for c in range(cols):
                cx = tx + (c - (cols - 1) * 0.5) * 0.185
                add_cookie(tr, cx, cy, tz + ((ly + c) % 2 - 0.5) * 0.12, r=0.086)
                if ly < 2:
                    add_cookie(tr, cx * 0.98 + tx * 0.02, cy, tz - 0.16 if (ly + c) % 2 == 0 else tz + 0.16, r=0.082)

    # Two bold hanging cream wooden signs mounted to the front of the trolley!
    bevel_box(tr, (tx - 0.44, 1.56, tz + td - 0.01), (tx + 0.44, 1.94, tz + td + 0.05), "wood-dark", bevel=0.008)
    bevel_box(tr, (tx - 0.41, 1.59, tz + td + 0.03), (tx + 0.41, 1.91, tz + td + 0.07), "cream", bevel=0.006)
    s1 = room.sign("cookie-sign-1", "ACCEPT ALL", "wood-dark", 0.115, (tx, 1.81, tz + td + 0.085), spacing=1.12)
    s2 = room.sign("cookie-sign-2", "COOKIES!", "red", 0.125, (tx, 1.67, tz + td + 0.085), spacing=1.16)

    bevel_box(tr, (tx - 0.44, 0.46, tz + td - 0.01), (tx + 0.44, 0.80, tz + td + 0.05), "wood-dark", bevel=0.008)
    bevel_box(tr, (tx - 0.41, 0.49, tz + td + 0.03), (tx + 0.41, 0.77, tz + td + 0.07), "cream", bevel=0.006)
    s3 = room.sign("cookie-sign-3", "47 BAKING", "wood-dark", 0.105, (tx, 0.69, tz + td + 0.085), spacing=1.10)
    s4 = room.sign("cookie-sign-4", "PARTNERS", "teal-dark", 0.105, (tx, 0.56, tz + td + 0.085), spacing=1.12)

    room.hotspot("trolley", tr.finish("trolley"), s1, s2, s3, s4, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("cookie-badger", 0.25, -0.58)], walkable_z=(-0.82, 0.0))
    room = Room("cookie-bridge", COLOURS, content=fallback)
    body = room.body()
    wall = build_bridge_shell(room, body)
    body.finish("cookie-bridge")

    build_bird_place_gate(room, wall)
    build_cookie_trolley(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
