"""The inbox (`scene/inbox`, #354, quality pass #636): DMs by pigeon (#352). A sorting-office wall
of crowned wooden pigeonholes (`hit_pigeonholes`) with sculpted roosting pigeons, wax-sealed
envelopes, parcels, brass drawer pulls, and a pole-anchored overhead delivery wire; an unobstructed
pyramid of beaded Spam tins (`hit_spam`); a pub-sign brass-bracketed `0` unread badge (`hit_unread`);
a framed `SEEN` plaque with expressive watching eyes (`hit_seen`); a frozen `typing...` pigeon with
bevelled speech-bubble dots (`hit_typing`); and a house tab exit back to `feed` (`hit_feed`).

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


def add_pigeon(body, x: float, y: float, z: float, *, facing: float = 1.0, scale: float = 1.0) -> None:
    """Sculpted angular low-poly carrier pigeon with gripping feet perched at (x, y, z)."""
    _mini_pigeon(body, x, y, z, facing=facing, scale=scale)


def build_pigeonholes(room: Room, body, wall: float) -> None:
    """`hit_pigeonholes`: sorting-office wall of crowned wooden cubbies with fluted side pilasters,
    fielded lower cabinet doors with brass pulls, brass kickplate, sculpted roosting pigeons,
    wax-sealed envelopes & parcels, and a pole-anchored overhead delivery wire."""
    ph = room.body()
    x0, x1 = -1.75, 1.55
    y0, y1 = 0.0, 2.35
    pz = wall - 0.20

    # Backboard, fluted side pilasters & stepped crown cornice with dentil blocks + Sign-gold frieze
    ph.hull(box((x0, y0, pz - 0.38), (x1, y1, pz - 0.30)), "wood-dark")
    for side_x in (x0 - 0.04, x1 + 0.04):
        bevel_box(ph, (side_x - 0.055, 0.0, pz - 0.38), (side_x + 0.055, y1 + 0.02, pz + 0.11), "wood-dark", bevel=0.010)
        bevel_box(ph, (side_x - 0.030, 0.82, pz + 0.07), (side_x + 0.030, y1 - 0.04, pz + 0.125), "wood-warm", bevel=0.006)
    bevel_box(ph, (x0 - 0.10, y1, pz - 0.38), (x1 + 0.10, y1 + 0.085, pz + 0.15), "wood-warm", bevel=0.010)
    bevel_box(ph, (x0 - 0.14, y1 + 0.080, pz - 0.38), (x1 + 0.14, y1 + 0.155, pz + 0.21), "wood-dark", bevel=0.012)
    bevel_box(ph, (x0 - 0.08, y1 + 0.048, pz + 0.125), (x1 + 0.08, y1 + 0.088, pz + 0.175), "gold", bevel=0.006)
    # Little dentil trim blocks under the cornice
    for k in range(13):
        dx = x0 + 0.10 + k * ((x1 - x0 - 0.20) / 12)
        ph.hull(box((dx - 0.035, y1 - 0.032, pz + 0.075), (dx + 0.035, y1 + 0.004, pz + 0.115)), "wood-warm")

    # Lower cabinet with brass kickplate, bevelled overhanging sorting counter, corbels & brass pulls
    bevel_box(ph, (x0, 0.0, pz - 0.36), (x1, 0.72, pz + 0.065), "wood", bevel=0.010)
    bevel_box(ph, (x0 - 0.015, 0.0, pz + 0.045), (x1 + 0.015, 0.085, pz + 0.092), "brass", bevel=0.008)
    bevel_box(ph, (x0 - 0.12, 0.715, pz - 0.38), (x1 + 0.12, 0.815, pz + 0.22), "wood-warm", bevel=0.014)
    for corbel_x in (x0 - 0.04, x1 + 0.04):
        bevel_box(ph, (corbel_x - 0.035, 0.56, pz + 0.05), (corbel_x + 0.035, 0.72, pz + 0.18), "wood-dark", bevel=0.008)
    pw = (x1 - x0 - 0.32) / 3
    for i in range(3):
        px0 = x0 + 0.08 + i * (pw + 0.08)
        px1 = px0 + pw
        pmx = 0.5 * (px0 + px1)
        bevel_box(ph, (px0, 0.135, pz + 0.05), (px1, 0.645, pz + 0.080), "wood-dark", bevel=0.008)
        bevel_box(ph, (px0 + 0.045, 0.180, pz + 0.072), (px1 - 0.045, 0.600, pz + 0.100), "wood-warm", bevel=0.008)
        # Brass cup handle on each cabinet bay
        bevel_box(ph, (pmx - 0.075, 0.515, pz + 0.095), (pmx + 0.075, 0.555, pz + 0.125), "brass", bevel=0.006)
        ellipsoid(ph, (pmx - 0.055, 0.535, pz + 0.126), (0.010, 0.010, 0.008), "gold", segs=6, rings=3)
        ellipsoid(ph, (pmx + 0.055, 0.535, pz + 0.126), (0.010, 0.010, 0.008), "gold", segs=6, rings=3)

    # 5x4 grid of wooden pigeonhole cubbies with brass cubby label tabs
    cols, rows = 5, 4
    cw = (x1 - x0) / cols
    ch = (y1 - 0.81) / rows
    for c in range(cols + 1):
        cx = x0 + c * cw
        bevel_box(ph, (cx - 0.025, 0.81, pz - 0.32), (cx + 0.025, y1, pz + 0.068), "wood", bevel=0.005)
    for r in range(rows + 1):
        ry = 0.81 + r * ch
        bevel_box(ph, (x0 - 0.02, ry - 0.025, pz - 0.32), (x1 + 0.02, ry + 0.025, pz + 0.078), "wood-warm", bevel=0.005)
        if r < rows:
            for c in range(cols):
                tx = x0 + (c + 0.5) * cw
                bevel_box(ph, (tx - 0.060, ry - 0.018, pz + 0.072), (tx + 0.060, ry + 0.018, pz + 0.090), "brass", bevel=0.004)

    # Varied stacks of folded envelopes with wax seals, rolled scrolls & ribboned parcels in cubbies
    envelope_spots = (
        (0, 1, 2, "cream", "red"),
        (2, 2, 3, "paper", "red"),
        (4, 0, 2, "cream", "gold"),
        (1, 3, 1, "cream", "red"),
        (3, 0, 2, "paper", "red"),
        (0, 3, 2, "paper", "gold"),
    )
    for c, r, count, ecol, scol in envelope_spots:
        ex = x0 + (c + 0.5) * cw
        ey = 0.81 + r * ch + 0.026
        for k in range(count):
            yaw = (k - 0.5) * 7.0
            rot_box(ph, (ex, ey + 0.016 + k * 0.032, pz - 0.02 + k * 0.015), (0.34, 0.028, 0.24), (0, yaw, 0), ecol, bevel=0.004)
        ellipsoid(ph, (ex, ey + count * 0.032 + 0.010, pz + 0.04), (0.036, 0.015, 0.036), scol, segs=8, rings=3)

    # Tied kraft parcel in cubby (4, 2) + rolled letter scroll in cubby (2, 0)
    px_p = x0 + 4.5 * cw
    py_p = 0.81 + 2 * ch + 0.026
    bevel_box(ph, (px_p - 0.16, py_p, pz - 0.18), (px_p + 0.16, py_p + 0.15, pz + 0.06), "sepia", bevel=0.008)
    ph.hull(box((px_p - 0.016, py_p - 0.004, pz - 0.185), (px_p + 0.016, py_p + 0.156, pz + 0.068)), "red")
    ph.hull(box((px_p - 0.165, py_p + 0.062, pz - 0.185), (px_p + 0.165, py_p + 0.090, pz + 0.068)), "red")
    rx_s = x0 + 2.5 * cw
    ry_s = 0.81 + 0 * ch + 0.065
    strut(ph, (rx_s - 0.16, ry_s, pz - 0.05), (rx_s + 0.16, ry_s, pz + 0.03), 0.038, 0.038, "paper", sides=10)
    strut(ph, (rx_s - 0.02, ry_s, pz - 0.015), (rx_s + 0.02, ry_s, pz - 0.005), 0.044, 0.044, "teal", sides=10)

    # Small sorting inkpot & rubber stamp resting on the right front ledge of the sorting counter
    ix, iz = x1 - 0.24, pz + 0.14
    lathe(ph, ix, iz, [(0.815, 0.048), (0.86, 0.042), (0.88, 0.024)], "chrome-dark", sides=10, smooth=False)
    lathe(ph, ix, iz, [(0.88, 0.028), (0.91, 0.026)], "brass", sides=10, smooth=False)
    bevel_box(ph, (ix - 0.22, 0.815, iz - 0.05), (ix - 0.08, 0.848, iz + 0.05), "red", bevel=0.005)

    # Sculpted roosting pigeons in cubbies (with gripping feet on shelf!)
    add_pigeon(ph, x0 + 1.5 * cw, 0.81 + 1 * ch + 0.025, pz - 0.02, facing=1.0)
    add_pigeon(ph, x0 + 3.5 * cw, 0.81 + 2 * ch + 0.025, pz - 0.02, facing=-1.0)
    add_pigeon(ph, x0 + 0.5 * cw, 0.81 + 2 * ch + 0.025, pz - 0.02, facing=1.0, scale=0.88)

    # Overhead delivery wire anchored cleanly to tall telegraph insulator poles with gentle catenary sag
    wire_z = wall + 0.10
    for wx in (-3.65, 3.65):
        lathe(body, wx, wire_z, [(0.0, 0.15), (0.06, 0.12), (0.12, 0.06)], "chrome-dark", sides=10, smooth=False)
        strut(body, (wx, 0.10, wire_z), (wx, 3.18, wire_z), 0.036, 0.028, "chrome-light", sides=8)
        bevel_box(body, (wx - 0.16, 3.00, wire_z - 0.03), (wx + 0.16, 3.05, wire_z + 0.03), "wood-dark", bevel=0.006)
        lathe(body, wx, wire_z, [(3.05, 0.044), (3.11, 0.032), (3.17, 0.040), (3.21, 0.015)], "teal", sides=10)
    wire_pts = [
        (-3.65 + 7.30 * k / 16, 3.08 - 0.12 * math.sin(math.pi * k / 16), wire_z)
        for k in range(17)
    ]
    for a, b in zip(wire_pts, wire_pts[1:]):
        strut(body, a, b, 0.014, 0.014, "chrome-light", sides=6)

    # Carrier pigeon perched on the wire with wax-sealed envelopes clear of the header text
    def wire_y(x_pos: float) -> float:
        t = (x_pos + 3.65) / 7.30
        return 3.08 - 0.12 * math.sin(math.pi * t)

    add_pigeon(body, -0.50, wire_y(-0.50) + 0.008, wire_z, facing=1.0)
    for ex, yaw in ((-2.15, 6), (1.35, -7), (2.25, 4)):
        ey = wire_y(ex)
        bevel_box(body, (ex - 0.014, ey - 0.01, wire_z - 0.018), (ex + 0.014, ey + 0.032, wire_z + 0.018), "brass", bevel=0.003)
        rot_box(body, (ex, ey - 0.075, wire_z), (0.21, 0.12, 0.032), (0, yaw, 0), "cream", bevel=0.005)
        ellipsoid(body, (ex, ey - 0.075, wire_z + 0.022), (0.026, 0.026, 0.014), "red", segs=8, rings=3)

    hdr = room.sign("inbox-hdr", "INBOX · PIGEONHOLES", "wood-dark", 0.18, (-0.10, y1 + 0.28, pz + 0.06), spacing=1.22)
    room.hotspot("pigeonholes", ph.finish("pigeonholes"), hdr, strict=False)


def build_props(room: Room, wall: float) -> None:
    # 1. `hit_spam`: unobstructed pyramid heap of bevelled beaded SPAM tins with pull-tabs on far left
    # Placed at sx = -3.12 (clear of Paws at start x = -2.0!) so the entire pyramid & SPAM sign read!
    sp = room.body()
    sx, sz = -3.12, wall + 0.26
    tin_spots = (
        (-0.29, 0.0, 0.0, 4), (0.0, 0.0, 0.02, -3), (0.29, 0.0, -0.01, 5),
        (-0.145, 0.23, 0.01, -4), (0.145, 0.23, -0.01, 3),
        (0.0, 0.46, 0.0, -2),
        (-0.38, 0.0, 0.24, 16), (0.33, 0.0, 0.22, -14),
    )
    for dx, dy, dz, yaw in tin_spots:
        tx, ty, tz = sx + dx, dy, sz + dz
        rot_box(sp, (tx, ty + 0.014, tz), (0.238, 0.028, 0.156), (0, yaw, 0), "chrome-light", bevel=0.008)
        rot_box(sp, (tx, ty + 0.114, tz), (0.226, 0.184, 0.146), (0, yaw, 0), "spam-blue", bevel=0.014)
        rot_box(sp, (tx, ty + 0.214, tz), (0.238, 0.030, 0.156), (0, yaw, 0), "chrome-light", bevel=0.008)
        # Pink ham strip + bold Sign-gold SPAM band + metallic wind-key on top
        rot_box(sp, (tx, ty + 0.064, tz + 0.068), (0.186, 0.042, 0.022), (0, yaw, 0), "spam-pink", bevel=0.004)
        rot_box(sp, (tx, ty + 0.132, tz + 0.070), (0.180, 0.078, 0.024), (0, yaw, 0), "gold", bevel=0.005)
        rot_box(sp, (tx + 0.01, ty + 0.236, tz), (0.095, 0.016, 0.036), (0, yaw + 18, 0), "brass", bevel=0.004)
    # Crisp dark-backed SPAM plaque perched above the pyramid so the sign pops against the void
    bevel_box(sp, (sx - 0.34, 0.77, sz - 0.02), (sx + 0.34, 1.00, sz + 0.045), "chrome-dark", bevel=0.010)
    bevel_box(sp, (sx - 0.31, 0.795, sz + 0.032), (sx + 0.31, 0.975, sz + 0.056), "spam-blue", bevel=0.006)
    sp_sign = room.sign("spam-lbl", "SPAM", "gold", 0.15, (sx, 0.885, sz + 0.070), spacing=1.25)
    room.hotspot("spam", sp.finish("spam"), sp_sign, strict=False)

    # 2. `hit_typing`: turned wooden perch + frozen sculpted pigeon + bevelled glowing speech bubble
    ty = room.body()
    px, pz = -2.35, wall - 0.08
    lathe(ty, px, pz, [(0.0, 0.20), (0.04, 0.19), (0.09, 0.12), (0.13, 0.06)], "wood-dark", sides=12)
    lathe(ty, px, pz, [(0.11, 0.068), (0.16, 0.064)], "brass", sides=10, smooth=False)
    strut(ty, (px, 0.12, pz), (px, 1.46, pz), 0.034, 0.028, "wood", sides=8)
    lathe(ty, px, pz, [(1.38, 0.048), (1.44, 0.048)], "brass", sides=10, smooth=False)
    strut(ty, (px - 0.25, 1.46, pz), (px + 0.25, 1.46, pz), 0.034, 0.034, "wood-warm", sides=8)
    for ex_end in (px - 0.26, px + 0.26):
        ellipsoid(ty, (ex_end, 1.46, pz), (0.040, 0.040, 0.040), "gold", segs=8, rings=4)
    add_pigeon(ty, px, 1.49, pz, facing=1.0)
    # Bevelled glowing-rimmed speech bubble tablet with downward pointer & 3 stepped wave typing dots
    bevel_box(ty, (px - 0.30, 1.88, pz - 0.042), (px + 0.30, 2.15, pz + 0.038), "screen-glow", bevel=0.016)
    bevel_box(ty, (px - 0.275, 1.905, pz - 0.020), (px + 0.275, 2.125, pz + 0.052), "chrome-dark", bevel=0.012)
    extrude_xy(ty, [(px - 0.06, 1.89), (px + 0.02, 1.79), (px + 0.07, 1.89)], pz - 0.028, pz + 0.038, "screen-glow")
    for dx, dy_wave in ((-0.135, -0.012), (0.0, 0.016), (0.135, -0.008)):
        ellipsoid(ty, (px + dx, 2.015 + dy_wave, pz + 0.062), (0.040, 0.040, 0.024), "screen-glow", segs=10, rings=4)
    room.hotspot("typing", ty.finish("typing"), strict=False)

    # 3. `hit_unread`: wrought-iron & brass pub-sign scroll bracket with double-bevelled red "0" badge
    un = room.body()
    ux, uy, uz = 2.40, 2.02, wall + 0.05
    strut(un, (1.55, uy + 0.45, uz), (ux + 0.26, uy + 0.45, uz), 0.028, 0.024, "chrome-dark", sides=8)
    strut(un, (1.55, uy + 0.14, uz), (1.96, uy + 0.45, uz), 0.020, 0.020, "brass", sides=6)
    strut(un, (1.72, uy + 0.28, uz), (2.14, uy + 0.45, uz), 0.014, 0.014, "chrome-light", sides=6)
    ellipsoid(un, (ux + 0.28, uy + 0.45, uz), (0.046, 0.046, 0.046), "gold", segs=8, rings=4)
    for dx_ch in (-0.11, 0.11):
        strut(un, (ux + dx_ch, uy + 0.34, uz), (ux + dx_ch, uy + 0.45, uz), 0.014, 0.014, "brass", sides=6)
        ellipsoid(un, (ux + dx_ch, uy + 0.45, uz), (0.022, 0.022, 0.022), "gold", segs=6, rings=3)
    strut(un, (ux, uy, uz - 0.055), (ux, uy, uz + 0.055), 0.39, 0.39, "brass", sides=20)
    strut(un, (ux, uy, uz - 0.062), (ux, uy, uz + 0.062), 0.36, 0.36, "gold", sides=20)
    strut(un, (ux, uy, uz - 0.072), (ux, uy, uz + 0.072), 0.315, 0.315, "red", sides=20)
    zero = room.sign("unread-zero", "0", "cream", 0.35, (ux, uy, uz + 0.088))
    room.hotspot("unread", un.finish("unread"), zero, strict=False)

    # 4. `hit_seen`: bevelled framed "SEEN" plaque with expressive lidded watching eyes & status LED
    sn = room.body()
    ex, ey, ez = 2.48, 1.12, wall + 0.10
    lathe(sn, ex, ez, [(0.0, 0.22), (0.04, 0.20), (0.09, 0.13), (0.13, 0.07)], "chrome-dark", sides=12)
    lathe(sn, ex, ez, [(0.11, 0.078), (0.16, 0.074)], "brass", sides=10, smooth=False)
    strut(sn, (ex, 0.12, ez), (ex, ey - 0.26, ez), 0.038, 0.034, "chrome-light", sides=8)
    bevel_box(sn, (ex - 0.50, ey - 0.29, ez - 0.065), (ex + 0.50, ey + 0.29, ez + 0.052), "chrome-dark", bevel=0.016)
    bevel_box(sn, (ex - 0.47, ey - 0.26, ez + 0.028), (ex + 0.47, ey + 0.26, ez + 0.062), "chrome-light", bevel=0.010)
    bevel_box(sn, (ex - 0.43, ey - 0.225, ez + 0.046), (ex + 0.43, ey + 0.225, ez + 0.072), "teal", bevel=0.008)
    # Recessed dark lower nameplate strip so SEEN reads crisply
    bevel_box(sn, (ex - 0.34, ey - 0.20, ez + 0.064), (ex + 0.34, ey - 0.055, ez + 0.082), "chrome-dark", bevel=0.005)
    # Glowing status LED in top-right corner
    ellipsoid(sn, (ex + 0.36, ey + 0.165, ez + 0.080), (0.022, 0.022, 0.014), "screen-glow", segs=8, rings=3)
    # Sculpted watching eyes with angular half-lidded brows (STYLE.md character!)
    for dx in (-0.18, 0.18):
        ellipsoid(sn, (ex + dx, ey + 0.075, ez + 0.072), (0.122, 0.092, 0.038), "cream", segs=12, rings=5)
        ellipsoid(sn, (ex + dx + 0.014, ey + 0.068, ez + 0.102), (0.048, 0.048, 0.022), "chrome-dark", segs=10, rings=4)
        ellipsoid(sn, (ex + dx - 0.006, ey + 0.090, ez + 0.120), (0.017, 0.017, 0.010), "bulbs", segs=6, rings=3)
        # Angular dark brow / upper eyelid bar
        rot_box(sn, (ex + dx, ey + 0.165, ez + 0.098), (0.23, 0.034, 0.032), (0, 0, -5 if dx < 0 else 5), "chrome-dark", bevel=0.006)
    seen_txt = room.sign("seen-txt", "SEEN", "screen-glow", 0.128, (ex, ey - 0.128, ez + 0.094), spacing=1.22)
    room.hotspot("seen", sn.finish("seen"), seen_txt, strict=False)


#: Pidge Hilton's velvet hotel stool, where she sits in the inbox: its middle on the floor, and its
#: cushion's top. Her model has no stool of its own, so she walks on the floor everywhere else.
STOOL = (0.6, -0.86)
STOOL_TOP = 0.38


def build_stool(room: Room, body) -> None:
    """Plush burgundy-velvet and Sign-gold hotel stool, with `seat_stool` on its front edge."""
    sx, sz = STOOL
    for i in range(4):
        ang = math.radians(45 + 90 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        strut(body, (sx + 0.235 * ca, 0.008, sz + 0.235 * sa), (sx + 0.175 * ca, 0.265, sz + 0.175 * sa), 0.013, 0.017, "gold", sides=6)
        ellipsoid(body, (sx + 0.235 * ca, 0.010, sz + 0.235 * sa), (0.017, 0.010, 0.017), "velvet", segs=6, rings=3, smooth=False)
    for i in range(12):
        a0, a1 = 2.0 * math.pi * i / 12, 2.0 * math.pi * (i + 1) / 12
        strut(body, (sx + 0.208 * math.cos(a0), 0.125, sz + 0.208 * math.sin(a0)), (sx + 0.208 * math.cos(a1), 0.125, sz + 0.208 * math.sin(a1)), 0.011, 0.011, "brass", sides=5)
    lathe(body, sx, sz, [(0.250, 0.228), (0.285, 0.256), (0.348, 0.260), (STOOL_TOP, 0.230)], "velvet", sides=12, smooth=False)
    lathe(body, sx, sz, [(0.256, 0.250), (0.280, 0.260)], "gold", sides=12, smooth=False)
    room.seat("stool", (sx, STOOL_TOP, sz + 0.20), facing=0.0, kind="stool")


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("pidge-hilton", STOOL[0], STOOL[1] + 0.20)])
    room = Room("inbox", ONLINE_COLOURS, content=fallback)
    body = room.body()
    wall, _ = build_online_base(room, body, wall_row=485)
    build_pigeonholes(room, body, wall)
    build_stool(room, body)
    body.finish("inbox")

    build_props(room, wall)
    tab_exit(room, "feed", "house", -2.55, -0.05, label="PAGE")

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
