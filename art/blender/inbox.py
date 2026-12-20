"""The Inbox (`scene/inbox`, redesigned for Act 3): a cozy, hushed late-night WhatsApp-style chat
lounge! Hidden on the Phone Home Screen until Act 3 starts; Pidge Hilton is removed.
Features sage-teal and warm-cream faceted speech-bubble acoustic wall tiles, dark timber
wainscoting, warm amber pendant lamps, glowing teal double-checkmark (✓✓) sconces, a live red-
and-brass split-flap `unread-count` sign (`hit_unread`), retro `SEEN` CRT monitor (`hit_seen`),
nervous `• • •` typing pigeon (`hit_typing`), discreet wooden message cubbies (`hit_pigeonholes`
for the bartender's loyal note), and facing WhatsApp-green curved sofas across a coffee table
with `seat_sofa_left` (Paws), `seat_sofa_right_1` (Starchy), and `seat_sofa_right_2` (Husk)!

    blender -b --factory-startup --python art/blender/inbox.py -- \\
        --out frontend/public/models/scenes/inbox.glb \\
        [--previews docs/screenshots/blender/inbox]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import (
    ONLINE_COLOURS,
    _mini_pigeon,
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
    "lounge-wall": "#DDD5C4",    # warm hushed cream plaster
    "lounge-floor": "#5C473C",   # rich dark timber lounge floorboards
    "wa-tile": "#5FA39A",        # WhatsApp sage-teal speech-bubble wall tile
    "wa-tile-dark": "#3E6F69",   # deeper sage-teal acoustic tile
    "wa-cream": "#EAE4D6",       # cream incoming-message bubble tile
    "sofa-teal": "#4A8B78",      # plush WhatsApp-green sofa upholstery
    "sofa-cushion": "#62A490",   # sunlit sofa seat cushion
    "wainscot": "#4A3122",       # warm dark mahogany wainscoting
    "wainscot-trim": "#6E4628",  # bevelled chair rail
}


def _speech_tile(body, cx: float, cy: float, z: float, col: str, flip: bool = False) -> None:
    """Rounded-feel faceted speech-bubble acoustic wall tile."""
    bevel_box(body, (cx - 0.34, cy - 0.21, z), (cx + 0.34, cy + 0.21, z + 0.065), col, bevel=0.016)
    sx = -1.0 if flip else 1.0
    tail = [(cx + sx * 0.14, cy - 0.20), (cx + sx * 0.28, cy - 0.20), (cx + sx * 0.34, cy - 0.30)]
    if flip:
        tail = list(reversed(tail))
    extrude_xy(body, tail, z + 0.005, z + 0.060, col)


def build_whatsapp_lounge(room: Room, body) -> float:
    """Cozy speech-bubble tiled room shell, wainscoting, amber pendants, and glowing ✓✓ sconces."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 1.6
    right += 1.6
    back_shell = wall - 1.25
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.0

    # Walkable warm wooden lounge floor at y = 0 + apron
    room.floor([(-12, wall - 1.1), (12, wall - 1.1), (12, FRONT), (-12, FRONT)], "lounge-floor")
    body.plate([(-12, 0, FRONT), (12, 0, FRONT), (12, 0, 5.5), (-12, 0, 5.5)], "lounge-floor", UP)

    # Closed lounge interior shell
    room.shell(body, left, right, back_shell, ceil_y, "lounge-wall", floor="lounge-floor", ceiling=None)
    body.plate([(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
                (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)], "wainscot", (0, -1, 0))
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "lounge-wall")

    # Dark mahogany wainscoting + bevelled chair rail around back & side walls
    bevel_box(body, (left, 0.0, back_shell), (right, 0.96, back_shell + 0.08), "wainscot", bevel=0.012)
    bevel_box(body, (left, 0.94, back_shell), (right, 1.04, back_shell + 0.13), "wainscot-trim", bevel=0.010)
    for side_x in (left + 0.04, right - 0.04):
        bevel_box(body, (side_x - 0.06, 0.0, back_shell), (side_x + 0.06, 0.98, room.front), "wainscot", bevel=0.010)

    # Alternating checkerboard of WhatsApp sage-teal & cream speech-bubble acoustic tiles!
    for r, ty in enumerate((1.38, 1.94, 2.50)):
        for c in range(9):
            tx = -3.36 + c * 0.84
            # Leave clean visual breathing space for the central UNREAD sign
            if r == 2 and -1.1 < tx < 1.1:
                continue
            col = "wa-tile" if (r + c) % 3 == 0 else ("wa-cream" if (r + c) % 3 == 1 else "wa-tile-dark")
            _speech_tile(body, tx, ty, back_shell + 0.01, col, flip=(c % 2 == 0))

    # Glowing spray-teal double-checkmark (✓✓) wall sconces on left & right!
    for sx in (-3.35, 3.35):
        for off in (-0.11, 0.11):
            strut(body, (sx + off - 0.11, 1.88, back_shell + 0.11), (sx + off - 0.02, 1.72, back_shell + 0.11), 0.024, 0.024, "screen-glow", sides=6)
            strut(body, (sx + off - 0.02, 1.72, back_shell + 0.11), (sx + off + 0.14, 2.04, back_shell + 0.11), 0.024, 0.024, "screen-glow", sides=6)

    # Two warm hanging brass pendant lamps framing the sofa booth!
    for lx in (-1.35, 1.35):
        strut(body, (lx, 2.38, wall - 0.45), (lx, ceil_y, wall - 0.45), 0.014, 0.014, "brass", sides=6)
        lathe(body, lx, wall - 0.45, [(2.24, 0.22), (2.34, 0.14), (2.40, 0.06)], "gold", sides=12, smooth=False)
        ellipsoid(body, (lx, 2.22, wall - 0.45), (0.08, 0.06, 0.08), "bulbs", segs=8, rings=4)

    return wall


def build_sofas_and_table(room: Room, body, wall: float) -> None:
    """Facing plush WhatsApp-green curved sofas + low wooden coffee table with mugs,
    registering `seat_sofa_left`, `seat_sofa_right_1`, and `seat_sofa_right_2`!"""
    sz = wall - 0.35

    # Left sofa (Paws sits here facing right toward Starchy & Husk)
    lx = -1.45
    bevel_box(body, (lx - 0.56, 0.08, sz - 0.42), (lx + 0.50, 0.42, sz + 0.42), "sofa-teal", bevel=0.024)
    bevel_box(body, (lx - 0.48, 0.36, sz - 0.36), (lx + 0.46, 0.48, sz + 0.36), "sofa-cushion", bevel=0.020)
    bevel_box(body, (lx - 0.58, 0.40, sz - 0.42), (lx - 0.34, 1.02, sz + 0.42), "sofa-teal", bevel=0.026)
    bevel_box(body, (lx - 0.54, 0.40, sz - 0.44), (lx + 0.46, 0.94, sz - 0.24), "sofa-teal", bevel=0.024)
    for fx in (lx - 0.46, lx + 0.38):
        for fz in (sz - 0.34, sz + 0.34):
            strut(body, (fx, 0.0, fz), (fx, 0.12, fz), 0.032, 0.032, "wood-dark", sides=6)
    room.seat("sofa_left", (lx + 0.18, 0.48, sz + 0.05), facing=math.radians(65), kind="banquette")

    # Right sofa (wider: Starchy sits inner-left, Husk sits outer-right, facing left toward Paws)
    rx = 1.48
    bevel_box(body, (rx - 0.62, 0.08, sz - 0.44), (rx + 0.68, 0.42, sz + 0.44), "sofa-teal", bevel=0.024)
    bevel_box(body, (rx - 0.56, 0.36, sz - 0.38), (rx + 0.60, 0.48, sz + 0.38), "sofa-cushion", bevel=0.020)
    bevel_box(body, (rx + 0.46, 0.40, sz - 0.44), (rx + 0.70, 1.02, sz + 0.44), "sofa-teal", bevel=0.026)
    bevel_box(body, (rx - 0.60, 0.40, sz - 0.46), (rx + 0.66, 0.94, sz - 0.26), "sofa-teal", bevel=0.024)
    for fx in (rx - 0.52, rx + 0.58):
        for fz in (sz - 0.36, sz + 0.36):
            strut(body, (fx, 0.0, fz), (fx, 0.12, fz), 0.032, 0.032, "wood-dark", sides=6)
    room.seat("sofa_right_1", (rx - 0.24, 0.48, sz + 0.04), facing=math.radians(-60), kind="banquette")
    room.seat("sofa_right_2", (rx + 0.26, 0.48, sz + 0.10), facing=math.radians(-68), kind="banquette")

    # Low wooden coffee table between the facing sofas with 3 warm ceramic mugs
    tx, tz = 0.0, sz + 0.10
    for dx in (-0.42, 0.42):
        for dz in (-0.24, 0.24):
            strut(body, (tx + dx, 0.0, tz + dz), (tx + dx, 0.40, tz + dz), 0.028, 0.032, "wood-dark", sides=6)
    bevel_box(body, (tx - 0.54, 0.39, tz - 0.34), (tx + 0.54, 0.45, tz + 0.34), "wood-warm", bevel=0.014)
    for mx, mz in ((-0.26, 0.06), (0.20, -0.06), (0.32, 0.12)):
        lathe(body, tx + mx, tz + mz, [(0.45, 0.048), (0.55, 0.052)], "cream", sides=10, smooth=False)


def build_inbox_hotspots(room: Room, wall: float) -> None:
    """Interactive lounge props: live `unread-count` split-flap sign, `SEEN` CRT monitor,
    nervous `• • •` pigeon, and discreet bartender message cubby (`hit_pigeonholes`)."""
    bz = wall - 1.12

    # 1. `hit_unread`: red-and-brass mechanical split-flap counter with dynamic `unread-count`!
    un = room.body()
    for sx in (-0.56, 0.56):
        strut(un, (sx, 2.74, bz + 0.08), (sx, 3.25, bz + 0.08), 0.030, 0.030, "brass", sides=8)
    bevel_box(un, (-0.98, 2.22, bz - 0.02), (0.98, 2.78, bz + 0.14), "brass", bevel=0.016)
    bevel_box(un, (-0.92, 2.28, bz + 0.08), (0.92, 2.72, bz + 0.18), "red", bevel=0.010)
    cnt = room.sign("unread-count", "42 UNREAD", "cream", 0.26, (0.0, 2.50, bz + 0.20), spacing=1.18)
    room.hotspot("unread", un.finish("unread"), cnt, strict=False)

    # 2. `hit_seen`: retro CRT monitor mounted upper-left with suspicious half-lidded eyes!
    sn = room.body()
    ex, ey, ez = -2.25, 2.02, bz + 0.12
    strut(sn, (ex, ey + 0.36, ez), (ex, 3.20, ez), 0.026, 0.026, "chrome-dark", sides=6)
    bevel_box(sn, (ex - 0.56, ey - 0.38, ez - 0.22), (ex + 0.56, ey + 0.38, ez + 0.14), "chrome-dark", bevel=0.020)
    bevel_box(sn, (ex - 0.46, ey - 0.28, ez + 0.10), (ex + 0.46, ey + 0.28, ez + 0.18), "teal-dark", bevel=0.010)
    for dx in (-0.18, 0.18):
        ellipsoid(sn, (ex + dx, ey + 0.09, ez + 0.19), (0.11, 0.075, 0.022), "cream", segs=10, rings=4)
        ellipsoid(sn, (ex + dx, ey + 0.08, ez + 0.21), (0.044, 0.044, 0.014), "chrome-dark", segs=8, rings=3)
        bevel_box(sn, (ex + dx - 0.12, ey + 0.12, ez + 0.20), (ex + dx + 0.12, ey + 0.17, ez + 0.23), "chrome-dark", bevel=0.004)
    seen_txt = room.sign("seen-txt", "SEEN", "screen-glow", 0.14, (ex, ey - 0.15, ez + 0.21), spacing=1.20)
    room.hotspot("seen", sn.finish("seen"), seen_txt, strict=False)

    # 3. `hit_typing`: small timber wall shelf on far right with nervous pigeon under `• • •` bubble!
    ty = room.body()
    px, py, pz = 2.85, 1.38, bz + 0.18
    bevel_box(ty, (px - 0.32, py - 0.04, pz - 0.16), (px + 0.32, py + 0.02, pz + 0.16), "wood-warm", bevel=0.008)
    _mini_pigeon(ty, px, py + 0.02, pz, facing=-1.0, scale=1.0)
    bevel_box(ty, (px - 0.28, py + 0.42, pz - 0.04), (px + 0.28, py + 0.68, pz + 0.06), "cream", bevel=0.016)
    for dx in (-0.12, 0.0, 0.12):
        ellipsoid(ty, (px + dx, py + 0.55, pz + 0.07), (0.032, 0.032, 0.018), "chrome-dark", segs=8, rings=3)
    room.hotspot("typing", ty.finish("typing"), strict=False)

    # 4. `hit_pigeonholes`: compact mahogany message-cubby cabinet centered on the back wall (for saved notes)
    ph = room.body()
    bevel_box(ph, (-0.64, 0.0, bz - 0.02), (0.64, 1.04, bz + 0.24), "wood-dark", bevel=0.012)
    bevel_box(ph, (-0.58, 0.56, bz + 0.08), (0.58, 0.98, bz + 0.26), "wood", bevel=0.008)
    # Three neatly folded cream envelopes with wax seals resting in the message tray
    for ox, yaw in ((-0.28, 8), (0.0, -5), (0.28, 6)):
        rot_box(ph, (ox, 1.06, bz + 0.14), (0.24, 0.03, 0.18), (0, yaw, 0), "cream", bevel=0.004)
        ellipsoid(ph, (ox, 1.08, bz + 0.16), (0.024, 0.012, 0.024), "red", segs=6, rings=3)
    room.hotspot("pigeonholes", ph.finish("pigeonholes"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("starchy", 1.24, -1.25), ("husk", 1.74, -1.20)], walkable_z=(-0.82, 0.0))
    room = Room("inbox", COLOURS, content=fallback)
    body = room.body()
    wall = build_whatsapp_lounge(room, body)
    build_sofas_and_table(room, body, wall)
    body.finish("inbox")

    build_inbox_hotspots(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
