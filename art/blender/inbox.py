"""The inbox (`scene/inbox`, #354): DMs by pigeon (#352). A sorting-office wall of crowned wooden
pigeonholes (`hit_pigeonholes`) with sculpted roosting pigeons, wax-sealed envelopes, and an
overhead delivery wire; a pyramid of beaded Spam tins (`hit_spam`); a pub-sign brass-bracketed `0`
unread badge (`hit_unread`); a framed `SEEN` plaque with sculpted watching eyes (`hit_seen`); a
frozen `typing...` pigeon with glowing speech-bubble dots (`hit_typing`); and a house tab exit back
to `feed` (`hit_feed`).

    blender -b --factory-startup --python art/blender/inbox.py -- \\
        --out frontend/public/models/scenes/inbox.glb \\
        [--previews docs/screenshots/blender/inbox]
"""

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
    online_content,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def add_pigeon(body, x: float, y: float, z: float, *, facing: float = 1.0) -> None:
    """Plump sculpted low-poly carrier pigeon perched at (x, y, z)."""
    # Rounded breast/body, iridescent neck, round head, fanned tail, folded wing & gold beak
    ellipsoid(body, (x, y + 0.085, z), (0.125, 0.085, 0.085), "pigeon-grey", segs=10, rings=5)
    ellipsoid(body, (x + facing * 0.075, y + 0.165, z), (0.068, 0.062, 0.060), "pigeon-neck", segs=10, rings=4)
    ellipsoid(body, (x + facing * 0.095, y + 0.215, z), (0.056, 0.052, 0.052), "pigeon-grey", segs=10, rings=4)
    # Folded wing plate & fanned tail
    ellipsoid(body, (x - facing * 0.01, y + 0.095, z + 0.068), (0.105, 0.055, 0.025), "pigeon-dark", segs=8, rings=4)
    ellipsoid(body, (x - facing * 0.01, y + 0.095, z - 0.068), (0.105, 0.055, 0.025), "pigeon-dark", segs=8, rings=4)
    strut(body, (x - facing * 0.08, y + 0.08, z), (x - facing * 0.21, y + 0.05, z), 0.045, 0.022, "pigeon-dark", sides=6)
    # Crisp gold beak & bright eye dots
    strut(body, (x + facing * 0.14, y + 0.215, z), (x + facing * 0.21, y + 0.205, z), 0.024, 0.008, "gold", sides=6)
    for sz in (-0.044, 0.044):
        ellipsoid(body, (x + facing * 0.125, y + 0.228, z + sz), (0.014, 0.014, 0.010), "chrome-dark", segs=6, rings=3)


def build_pigeonholes(room: Room, body, wall: float) -> None:
    """`hit_pigeonholes`: sorting-office wall of crowned wooden cubbies with fielded lower panels,
    brass kickplate, sculpted roosting pigeons, wax-sealed envelopes & overhead delivery wire."""
    ph = room.body()
    x0, x1 = -1.75, 1.55
    y0, y1 = 0.0, 2.35
    pz = wall - 0.20
    # Backboard, stepped crown cornice + Sign-gold frieze trim
    ph.hull(box((x0, y0, pz - 0.38), (x1, y1, pz - 0.30)), "wood-dark")
    ph.hull(box((x0 - 0.08, y1, pz - 0.38), (x1 + 0.08, y1 + 0.08, pz + 0.14)), "wood-warm")
    ph.hull(box((x0 - 0.12, y1 + 0.08, pz - 0.38), (x1 + 0.12, y1 + 0.14, pz + 0.20)), "wood-dark")
    ph.hull(box((x0 - 0.06, y1 + 0.05, pz + 0.11), (x1 + 0.06, y1 + 0.085, pz + 0.16)), "gold")

    # Lower cabinet with brass kickplate, overhanging counter ledge & 3 fielded panels
    ph.hull(box((x0, 0.0, pz - 0.36), (x1, 0.72, pz + 0.06)), "wood")
    ph.hull(box((x0 - 0.01, 0.0, pz + 0.04), (x1 + 0.01, 0.08, pz + 0.08)), "brass")
    ph.hull(box((x0 - 0.10, 0.72, pz - 0.38), (x1 + 0.10, 0.81, pz + 0.20)), "wood-warm")
    pw = (x1 - x0 - 0.32) / 3
    for i in range(3):
        px0 = x0 + 0.08 + i * (pw + 0.08)
        px1 = px0 + pw
        ph.hull(box((px0, 0.14, pz + 0.05), (px1, 0.64, pz + 0.075)), "wood-dark")
        ph.hull(box((px0 + 0.04, 0.18, pz + 0.07), (px1 - 0.04, 0.60, pz + 0.095)), "wood-warm")

    # 5x4 grid of wooden pigeonhole cubbies with brass cubby label tabs
    cols, rows = 5, 4
    cw = (x1 - x0) / cols
    ch = (y1 - 0.81) / rows
    for c in range(cols + 1):
        cx = x0 + c * cw
        ph.hull(box((cx - 0.025, 0.81, pz - 0.32), (cx + 0.025, y1, pz + 0.06)), "wood")
    for r in range(rows + 1):
        ry = 0.81 + r * ch
        ph.hull(box((x0 - 0.02, ry - 0.025, pz - 0.32), (x1 + 0.02, ry + 0.025, pz + 0.07)), "wood-warm")
        if r < rows:
            for c in range(cols):
                tx = x0 + (c + 0.5) * cw
                ph.hull(box((tx - 0.055, ry - 0.018, pz + 0.068), (tx + 0.055, ry + 0.016, pz + 0.082)), "brass")

    # Folded envelopes with red wax seals tucked in cubbies + sculpted roosting pigeons
    for c, r in ((0, 1), (2, 2), (4, 0), (1, 3)):
        ex = x0 + (c + 0.5) * cw
        ey = 0.81 + r * ch + 0.028
        ph.hull(box((ex - 0.17, ey, pz - 0.16), (ex + 0.17, ey + 0.042, pz + 0.09)), "cream")
        ellipsoid(ph, (ex, ey + 0.045, pz + 0.01), (0.036, 0.016, 0.036), "red", segs=8, rings=3)
    add_pigeon(ph, x0 + 1.5 * cw, 0.81 + 1 * ch + 0.025, pz - 0.04, facing=1.0)
    add_pigeon(ph, x0 + 3.5 * cw, 0.81 + 2 * ch + 0.025, pz - 0.04, facing=-1.0)

    # Overhead delivery wire across the room with carrier pigeon carrying a wax-sealed letter
    strut(body, (-3.6, 2.86, wall + 0.10), (3.6, 2.86, wall + 0.10), 0.015, 0.015, "chrome-light", sides=6)
    add_pigeon(body, -0.55, 2.87, wall + 0.10, facing=1.0)
    body.hull(box((-0.44, 2.75, wall + 0.06), (-0.24, 2.86, wall + 0.14)), "cream")
    ellipsoid(body, (-0.34, 2.805, wall + 0.145), (0.026, 0.026, 0.014), "red", segs=8, rings=3)

    hdr = room.sign("inbox-hdr", "INBOX · PIGEONHOLES", "wood-dark", 0.18, (-0.10, y1 + 0.28, pz + 0.06), spacing=1.22)
    room.hotspot("pigeonholes", ph.finish("pigeonholes"), hdr, strict=False)


def build_props(room: Room, wall: float) -> None:
    # 1. `hit_spam`: pyramid heap of beaded metallic-rim SPAM tins with pull-tabs on left
    sp = room.body()
    sx, sz = -2.75, wall + 0.22
    tin_spots = (
        (-0.28, 0.0, 0.0), (0.0, 0.0, 0.02), (0.28, 0.0, -0.02),
        (-0.14, 0.22, 0.01), (0.14, 0.22, -0.01),
        (0.0, 0.44, 0.0),
        (-0.42, 0.0, 0.26), (0.34, 0.0, 0.24),
    )
    for dx, dy, dz in tin_spots:
        tx, ty, tz = sx + dx, dy, sz + dz
        sp.hull(box((tx - 0.115, ty, tz - 0.075), (tx + 0.115, ty + 0.025, tz + 0.075)), "chrome-light")
        sp.hull(box((tx - 0.11, ty + 0.02, tz - 0.07), (tx + 0.11, ty + 0.20, tz + 0.07)), "spam-blue")
        sp.hull(box((tx - 0.115, ty + 0.195, tz - 0.075), (tx + 0.115, ty + 0.225, tz + 0.075)), "chrome-light")
        # Pink ham accent strip + bold gold SPAM label + metallic opening key on top
        sp.hull(box((tx - 0.09, ty + 0.04, tz + 0.066), (tx + 0.09, ty + 0.08, tz + 0.078)), "spam-pink")
        sp.hull(box((tx - 0.085, ty + 0.09, tz + 0.066), (tx + 0.085, ty + 0.165, tz + 0.082)), "gold")
        sp.hull(box((tx - 0.04, ty + 0.225, tz - 0.02), (tx + 0.05, ty + 0.238, tz + 0.02)), "brass")
    sp_sign = room.sign("spam-lbl", "SPAM", "gold", 0.14, (sx, 0.80, sz + 0.06), spacing=1.25)
    room.hotspot("spam", sp.finish("spam"), sp_sign, strict=False)

    # 2. `hit_typing`: turned wooden perch + frozen sculpted pigeon + glowing speech-bubble dots
    ty = room.body()
    px, pz = -2.30, wall - 0.05
    lathe(ty, px, pz, [(0.0, 0.18), (0.05, 0.15), (0.10, 0.06)], "wood-dark", sides=10)
    strut(ty, (px, 0.08, pz), (px, 1.38, pz), 0.032, 0.026, "wood", sides=8)
    strut(ty, (px - 0.22, 1.38, pz), (px + 0.22, 1.38, pz), 0.032, 0.032, "wood-warm", sides=8)
    add_pigeon(ty, px, 1.40, pz, facing=1.0)
    # Bevelled speech bubble tablet with downward pointer & 3 glowing screen-glow typing dots
    ty.hull(box((px - 0.26, 1.78, pz - 0.035), (px + 0.26, 2.02, pz + 0.035)), "chrome-dark")
    ty.hull(box((px - 0.23, 1.81, pz + 0.025), (px + 0.23, 1.99, pz + 0.045)), "chrome-mid")
    extrude_xy(ty, [(px - 0.05, 1.79), (px + 0.02, 1.71), (px + 0.06, 1.79)], pz - 0.025, pz + 0.03, "chrome-dark")
    for dx in (-0.125, 0.0, 0.125):
        ellipsoid(ty, (px + dx, 1.90, pz + 0.052), (0.036, 0.036, 0.022), "screen-glow", segs=8, rings=4)
    room.hotspot("typing", ty.finish("typing"), strict=False)

    # 3. `hit_unread`: wrought-iron & brass pub-sign bracket with bevelled gold-edged red "0" badge
    un = room.body()
    ux, uy, uz = 2.40, 2.02, wall + 0.05
    strut(un, (1.55, uy + 0.44, uz), (ux + 0.22, uy + 0.44, uz), 0.026, 0.024, "chrome-dark", sides=8)
    strut(un, (1.55, uy + 0.16, uz), (1.92, uy + 0.44, uz), 0.018, 0.018, "brass", sides=6)
    ellipsoid(un, (ux + 0.24, uy + 0.44, uz), (0.042, 0.042, 0.042), "gold", segs=8, rings=4)
    strut(un, (ux, uy + 0.35, uz), (ux, uy + 0.44, uz), 0.016, 0.016, "brass", sides=6)
    strut(un, (ux, uy, uz - 0.055), (ux, uy, uz + 0.055), 0.37, 0.37, "gold", sides=18)
    strut(un, (ux, uy, uz - 0.065), (ux, uy, uz + 0.065), 0.32, 0.32, "red", sides=18)
    zero = room.sign("unread-zero", "0", "cream", 0.34, (ux, uy, uz + 0.08))
    room.hotspot("unread", un.finish("unread"), zero, strict=False)

    # 4. `hit_seen`: framed "SEEN" plaque with round sculpted watching eyes & eye-shine glints
    sn = room.body()
    ex, ey, ez = 2.48, 1.12, wall + 0.10
    lathe(sn, ex, ez, [(0.0, 0.18), (0.05, 0.15), (0.10, 0.07)], "chrome-dark", sides=10)
    strut(sn, (ex, 0.08, ez), (ex, ey - 0.22, ez), 0.036, 0.034, "chrome-light", sides=8)
    sn.hull(box((ex - 0.46, ey - 0.26, ez - 0.055), (ex + 0.46, ey + 0.26, ez + 0.05)), "chrome-dark")
    sn.hull(box((ex - 0.42, ey - 0.22, ez + 0.035), (ex + 0.42, ey + 0.22, ez + 0.065)), "teal")
    for dx in (-0.18, 0.18):
        ellipsoid(sn, (ex + dx, ey + 0.06, ez + 0.065), (0.115, 0.088, 0.035), "cream", segs=12, rings=5)
        ellipsoid(sn, (ex + dx, ey + 0.055, ez + 0.092), (0.048, 0.048, 0.022), "chrome-dark", segs=10, rings=4)
        ellipsoid(sn, (ex + dx - 0.018, ey + 0.075, ez + 0.112), (0.016, 0.016, 0.010), "bulbs", segs=6, rings=3)
    seen_txt = room.sign("seen-txt", "SEEN", "chrome-dark", 0.13, (ex, ey - 0.125, ez + 0.082), spacing=1.22)
    room.hotspot("seen", sn.finish("seen"), seen_txt, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("pidge-hilton", 0.85, -1.05)])
    room = Room("inbox", ONLINE_COLOURS, content=fallback)
    body = room.body()
    wall, _ = build_online_base(room, body, wall_row=485)
    build_pigeonholes(room, body, wall)
    body.finish("inbox")

    build_props(room, wall)
    tab_exit(room, "feed", "house", -2.55, -0.05, label="PAGE")

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
