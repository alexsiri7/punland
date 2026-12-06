"""The inbox (`scene/inbox`, #354): DMs by pigeon (#352). A sorting-office wall of wooden
pigeonholes (`hit_pigeonholes`) with roosting pigeons and an overhead letter-delivery line, a heap
of literal Spam tins (`hit_spam`), a pub-sign red gold-edged `0` unread badge (`hit_unread`), a
`SEEN` sign with two watching eyes (`hit_seen`), a frozen `typing...` pigeon with three floating
dots (`hit_typing`), and a house tab exit back to `feed` (`hit_feed`).

    blender -b --factory-startup --python art/blender/inbox.py -- \\
        --out frontend/public/models/scenes/inbox.glb \\
        [--previews docs/screenshots/blender/inbox]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import ONLINE_COLOURS, build_online_base, online_content, strut, tab_exit
from lib.scene import Room, box


def add_pigeon(body, x: float, y: float, z: float, *, facing: float = 1.0) -> None:
    """Compact low-poly pigeon perched at (x, y, z)."""
    body.hull(box((x - 0.11, y, z - 0.08), (x + 0.11, y + 0.14, z + 0.08)), "pigeon-grey")
    body.hull(box((x + facing * 0.04, y + 0.12, z - 0.06), (x + facing * 0.14, y + 0.23, z + 0.06)), "pigeon-neck")
    body.hull(box((x + facing * 0.12, y + 0.16, z - 0.025), (x + facing * 0.19, y + 0.20, z + 0.025)), "gold")
    body.hull(box((x - facing * 0.16, y + 0.04, z - 0.05), (x - facing * 0.08, y + 0.12, z + 0.05)), "pigeon-dark")


def build_pigeonholes(room: Room, body, wall: float) -> None:
    """`hit_pigeonholes`: sorting-office wall of wooden cubbies with roosting pigeons + overhead
    wire delivery line."""
    ph = room.body()
    x0, x1 = -1.75, 1.55
    y0, y1 = 0.0, 2.35
    pz = wall - 0.20
    # Backboard & outer sorting cabinet
    ph.hull(box((x0, y0, pz - 0.38), (x1, y1, pz - 0.30)), "wood-dark")
    # Counter ledge at waist height
    ph.hull(box((x0 - 0.08, 0.72, pz - 0.38), (x1 + 0.08, 0.80, pz + 0.18)), "wood-warm")
    ph.hull(box((x0, 0.0, pz - 0.36), (x1, 0.72, pz + 0.06)), "wood")
    # 5x4 grid of wooden pigeonhole cubbies above the counter
    cols, rows = 5, 4
    cw = (x1 - x0) / cols
    ch = (y1 - 0.80) / rows
    for c in range(cols + 1):
        cx = x0 + c * cw
        ph.hull(box((cx - 0.025, 0.80, pz - 0.32), (cx + 0.025, y1, pz + 0.05)), "wood")
    for r in range(rows + 1):
        ry = 0.80 + r * ch
        ph.hull(box((x0 - 0.02, ry - 0.025, pz - 0.32), (x1 + 0.02, ry + 0.025, pz + 0.06)), "wood-warm")
    # Envelopes tucked in a few cubbies + roosting pigeons in two cubbies
    for c, r in ((0, 1), (2, 2), (4, 0), (1, 3)):
        ex = x0 + (c + 0.5) * cw
        ey = 0.80 + r * ch + 0.03
        ph.hull(box((ex - 0.16, ey, pz - 0.16), (ex + 0.16, ey + 0.04, pz + 0.08)), "cream")
        ph.hull(box((ex - 0.04, ey + 0.035, pz - 0.04), (ex + 0.04, ey + 0.05, pz + 0.04)), "red")
    add_pigeon(ph, x0 + 1.5 * cw, 0.80 + 1 * ch + 0.025, pz - 0.05, facing=1.0)
    add_pigeon(ph, x0 + 3.5 * cw, 0.80 + 2 * ch + 0.025, pz - 0.05, facing=-1.0)

    # Overhead delivery wire across the room with carrier pigeon holding a letter (clear of header!)
    strut(body, (-3.6, 2.84, wall + 0.10), (3.6, 2.84, wall + 0.10), 0.014, 0.014, "chrome-light", sides=6)
    add_pigeon(body, -0.55, 2.85, wall + 0.10, facing=1.0)
    body.hull(box((-0.44, 2.75, wall + 0.06), (-0.26, 2.85, wall + 0.14)), "cream")

    hdr = room.sign("inbox-hdr", "INBOX · PIGEONHOLES", "gold", 0.18, (-0.10, y1 + 0.18, pz + 0.04), spacing=1.22)
    room.hotspot("pigeonholes", ph.finish("pigeonholes"), hdr, strict=False)


def build_props(room: Room, wall: float) -> None:
    # 1. `hit_spam`: pyramid heap of literal blue/pink/gold tins of SPAM on the left
    sp = room.body()
    sx, sz = -2.75, wall + 0.20
    tin_spots = (
        (-0.28, 0.0, 0.0), (0.0, 0.0, 0.02), (0.28, 0.0, -0.02),
        (-0.14, 0.22, 0.01), (0.14, 0.22, -0.01),
        (0.0, 0.44, 0.0),
        (-0.42, 0.0, 0.26), (0.34, 0.0, 0.24),
    )
    for dx, dy, dz in tin_spots:
        tx, ty, tz = sx + dx, dy, sz + dz
        sp.hull(box((tx - 0.11, ty, tz - 0.07), (tx + 0.11, ty + 0.21, tz + 0.07)), "spam-blue")
        sp.hull(box((tx - 0.115, ty + 0.19, tz - 0.075), (tx + 0.115, ty + 0.22, tz + 0.075)), "chrome-light")
        sp.hull(box((tx - 0.08, ty + 0.07, tz + 0.065), (tx + 0.08, ty + 0.15, tz + 0.08)), "gold")
    sp_sign = room.sign("spam-lbl", "SPAM", "gold", 0.14, (sx, 0.78, sz + 0.06), spacing=1.25)
    room.hotspot("spam", sp.finish("spam"), sp_sign, strict=False)

    # 2. `hit_typing`: frozen "typing..." pigeon on a wooden perch on left with 3 floating dots!
    ty = room.body()
    px, pz = -2.30, wall - 0.05
    strut(ty, (px, 0.0, pz), (px, 1.38, pz), 0.032, 0.028, "wood-dark", sides=6)
    ty.hull(box((px - 0.22, 1.36, pz - 0.05), (px + 0.22, 1.42, pz + 0.05)), "wood-warm")
    add_pigeon(ty, px, 1.42, pz, facing=1.0)
    # Speech bubble tablet + three floating typing dots above the frozen pigeon
    ty.hull(box((px - 0.24, 1.76, pz - 0.03), (px + 0.24, 1.98, pz + 0.03)), "chrome-dark")
    for dx in (-0.12, 0.0, 0.12):
        ty.hull(box((px + dx - 0.035, 1.835, pz + 0.02), (px + dx + 0.035, 1.905, pz + 0.06)), "teal")
    room.hotspot("typing", ty.finish("typing"), strict=False)

    # 3. `hit_unread`: big pub-sign red gold-edged unread dot reading "0" hanging on right
    un = room.body()
    ux, uy, uz = 2.40, 2.02, wall + 0.05
    strut(un, (1.55, uy + 0.42, uz), (ux + 0.18, uy + 0.42, uz), 0.026, 0.026, "chrome-dark", sides=6)
    strut(un, (ux, uy + 0.34, uz), (ux, uy + 0.42, uz), 0.016, 0.016, "brass", sides=6)
    strut(un, (ux, uy, uz - 0.05), (ux, uy, uz + 0.05), 0.36, 0.36, "gold", sides=14)
    strut(un, (ux, uy, uz - 0.06), (ux, uy, uz + 0.06), 0.31, 0.31, "red", sides=14)
    zero = room.sign("unread-zero", "0", "cream", 0.34, (ux, uy, uz + 0.075))
    room.hotspot("unread", un.finish("unread"), zero, strict=False)

    # 4. `hit_seen`: "SEEN" sign with two wide watching eyes mounted on right
    sn = room.body()
    ex, ey, ez = 2.48, 1.12, wall + 0.10
    strut(sn, (ex, 0.0, ez), (ex, ey - 0.22, ez), 0.035, 0.035, "chrome-light", sides=6)
    sn.hull(box((ex - 0.44, ey - 0.24, ez - 0.05), (ex + 0.44, ey + 0.24, ez + 0.05)), "chrome-dark")
    sn.hull(box((ex - 0.41, ey - 0.21, ez + 0.04), (ex + 0.41, ey + 0.21, ez + 0.06)), "teal")
    for dx in (-0.18, 0.18):
        sn.hull(box((ex + dx - 0.11, ey - 0.02, ez + 0.055), (ex + dx + 0.11, ey + 0.14, ez + 0.085)), "cream")
        sn.hull(box((ex + dx - 0.045, ey + 0.02, ez + 0.080), (ex + dx + 0.045, ey + 0.10, ez + 0.10)), "chrome-dark")
    seen_txt = room.sign("seen-txt", "SEEN", "chrome-dark", 0.13, (ex, ey - 0.12, ez + 0.08), spacing=1.22)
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
