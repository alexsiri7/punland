"""Greenroom Park (`scene/greenroom`): the Online World's physical, walkable musicians' park.
An inviting Indie Dusk park clearing where free musicians stroll the winding gravel paths, sit in
chatting pairs on slatted timber benches (`seat_bench_1`..`seat_bench_5`), and gather around a
warm acoustic bandstand ("GREENROOM PARK") strung with festoon lights. Includes a phone-return
wayfinding signpost (`hit_phone`) leading back to `phone-map`.

    blender -b --factory-startup --python art/blender/greenroom.py -- \\
        --out frontend/public/models/scenes/greenroom.glb \\
        [--previews docs/screenshots/blender/greenroom]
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
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

# Indie Dusk park palette harmonized with STYLE.md & feed.py
COLOURS = {
    **ONLINE_COLOURS,
    # Dusk sky & twilight skyline
    "sky-dusk": "#2E3A52",
    "sky-horizon": "#6E6478",
    "sky-glow": "#C98A6C",
    "city-far": "#6E6A82",
    "city-mid": "#4A4A5E",
    # Grass lawns, gravel paths, stonework
    "park-grass": "#354B3A",
    "park-grass-lit": "#455E47",
    "gravel": "#9B9182",
    "gravel-edge": "#7E766B",
    "stone": "#A69D8C",
    "stone-shade": "#847D70",
    "stone-dark": "#5E5A62",
    # Foliage & flowerbeds
    "foliage-dark": "#263B32",
    "foliage-mid": "#345243",
    "foliage-lit": "#486B55",
    "trunk": "#4A362A",
    "terracotta": "#9C553E",
    # Architecture & bandstand
    "fascia": "#1C2B24",
    "roof-slate": "#383B46",
    "iron": "#1E2026",
    "iron-teal": "#3D6A64",
    "bench-wood": "#8A5E3B",
    "bench-warm": "#A6744B",
    "lamp-amber": "#C99A54",
}


def _park_tree(body, x: float, z: float, height: float = 3.8, crown_r: float = 1.15) -> None:
    """Sculpted dusk park tree with organic branching trunk and layered low-poly canopy."""
    strut(body, (x, 0.0, z), (x + 0.04, height * 0.50, z), 0.18, 0.11, "trunk", sides=7)
    strut(body, (x + 0.03, height * 0.44, z), (x - 0.40, height * 0.72, z + 0.08), 0.085, 0.045, "trunk", sides=6)
    strut(body, (x + 0.03, height * 0.47, z), (x + 0.44, height * 0.75, z - 0.06), 0.085, 0.045, "trunk", sides=6)
    ellipsoid(body, (x, height * 0.76, z), (crown_r * 0.96, crown_r * 0.56, crown_r * 0.80), "foliage-dark", segs=9, rings=5, smooth=False)
    ellipsoid(body, (x - 0.44 * crown_r, height * 0.80, z + 0.12), (crown_r * 0.62, crown_r * 0.48, crown_r * 0.58), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + 0.42 * crown_r, height * 0.82, z - 0.08), (crown_r * 0.60, crown_r * 0.46, crown_r * 0.56), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - 0.14 * crown_r, height * 0.96, z + 0.10), (crown_r * 0.68, crown_r * 0.45, crown_r * 0.60), "foliage-lit", segs=8, rings=4, smooth=False)


def _lamppost(body, x: float, z: float, height: float = 3.0) -> None:
    """Victorian cast-iron park lamp post with warm glowing amber lantern."""
    lathe(
        body,
        x,
        z,
        [(0.0, 0.17), (0.14, 0.14), (0.48, 0.085), (0.62, 0.068), (2.25, 0.044), (2.45, 0.068), (2.52, 0.048)],
        "iron",
        sides=10,
    )
    ly0, ly1 = 2.52, 2.94
    bevel_box(body, (x - 0.11, ly0, z - 0.11), (x + 0.11, ly0 + 0.05, z + 0.11), "iron", bevel=0.008)
    bevel_box(body, (x - 0.095, ly0 + 0.05, z - 0.095), (x + 0.095, ly1 - 0.04, z + 0.095), "bulbs", bevel=0.008)
    for sx in (-1, 1):
        for sz in (-1, 1):
            strut(
                body,
                (x + sx * 0.105, ly0 + 0.04, z + sz * 0.105),
                (x + sx * 0.135, ly1 - 0.02, z + sz * 0.135),
                0.012,
                0.012,
                "iron",
                sides=5,
            )
    lathe(body, x, z, [(ly1 - 0.03, 0.17), (ly1 + 0.10, 0.07), (ly1 + 0.16, 0.02)], "iron", sides=8)


def _hedge(body, x0: float, z0: float, x1: float, z1: float, h: float = 0.72) -> None:
    """Trimmed low park boxwood hedge with soft rounded top puffs."""
    mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
    bevel_box(body, (min(x0, x1), 0.0, min(z0, z1)), (max(x0, x1), h * 0.82, max(z0, z1)), "foliage-dark", bevel=0.04)
    span = math.hypot(x1 - x0, z1 - z0)
    count = max(2, int(span / 0.55))
    for k in range(count):
        t = (k + 0.5) / count
        px = x0 + (x1 - x0) * t
        pz = z0 + (z1 - z0) * t
        col = "foliage-lit" if k % 2 == 0 else "foliage-mid"
        ellipsoid(body, (px, h * 0.80, pz), (0.34, 0.22, 0.28), col, segs=7, rings=3, smooth=False)


def _flower_planter(body, x: float, z: float, bloom_col: str = "violet") -> None:
    """Stone/terracotta park planter with boxwood and dusk blooms."""
    lathe(body, x, z, [(0.0, 0.16), (0.34, 0.22), (0.38, 0.24)], "terracotta", sides=10)
    ellipsoid(body, (x, 0.50, z), (0.24, 0.20, 0.22), "foliage-mid", segs=8, rings=4, smooth=False)
    for dx, dz, dy in ((-0.10, 0.10, 0.62), (0.08, 0.12, 0.58), (0.0, -0.08, 0.64)):
        ellipsoid(body, (x + dx, dy, z + dz), (0.055, 0.055, 0.055), bloom_col, segs=6, rings=3, smooth=False)


def _park_bench(
    room: Room,
    body,
    cx: float,
    cz: float,
    yaw_deg: float,
    width: float,
    seat_specs: list[tuple[str, float]],
) -> None:
    """Slatted timber & cast-iron park bench rotated by `yaw_deg` (degrees about +Y from +Z)
    with named `seat_<id>` anchors along its front edge at seat height `y = 0.45`."""
    rad = math.radians(yaw_deg)
    sin_y, cos_y = math.sin(rad), math.cos(rad)

    def world_pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        # Local +Z points in the bench's facing direction (sin_y, 0, cos_y)
        # Local +X points to the bench's right (cos_y, 0, -sin_y)
        wx = cx + lx * cos_y + lz * sin_y
        wz = cz - lx * sin_y + lz * cos_y
        return (wx, ly, wz)

    hw = width * 0.5
    # Cast-iron side frames & armrests
    for sx in (-hw + 0.12, hw - 0.12):
        # Front & back legs
        strut(body, world_pt(sx, 0.0, 0.18), world_pt(sx, 0.45, 0.18), 0.032, 0.028, "iron", sides=6)
        strut(body, world_pt(sx, 0.0, -0.18), world_pt(sx, 0.45, -0.18), 0.032, 0.028, "iron", sides=6)
        # Seat cross-bar & backrest upright
        strut(body, world_pt(sx, 0.42, -0.20), world_pt(sx, 0.42, 0.22), 0.026, 0.026, "iron", sides=6)
        strut(body, world_pt(sx, 0.42, -0.18), world_pt(sx, 0.92, -0.27), 0.028, 0.024, "iron", sides=6)
        # Armrest loop
        strut(body, world_pt(sx, 0.44, 0.18), world_pt(sx, 0.64, 0.16), 0.022, 0.022, "iron", sides=6)
        strut(body, world_pt(sx, 0.64, 0.16), world_pt(sx, 0.64, -0.20), 0.022, 0.022, "iron", sides=6)

    # Seat wooden slats
    for dz in (-0.12, 0.0, 0.12):
        rot_box(body, world_pt(0.0, 0.445, dz), (width, 0.045, 0.085), (0, yaw_deg, 0), "bench-warm", bevel=0.006)
    # Backrest wooden slats
    for dy, dz in ((0.64, -0.22), (0.80, -0.25)):
        rot_box(body, world_pt(0.0, dy, dz), (width, 0.095, 0.040), (-12, yaw_deg, 0), "bench-wood", bevel=0.006)

    # Named seat anchors at the front-centre edge of each sitting spot (y = 0.45)
    for seat_id, local_x in seat_specs:
        sx, sy, sz = world_pt(local_x, 0.45, 0.20)
        room.seat(seat_id, (sx, sy, sz), facing=yaw_deg, kind="bench")


def _build_bandstand(room: Room, body, cx: float, cz: float) -> None:
    """Charming octagonal acoustic park bandstand / gazebo with stone plinth, timber columns,
    iron balustrade, pitched slate roof, warm hanging lantern, and 'GREENROOM PARK' fascia sign."""
    r = 1.48
    deck_y = 0.42
    eave_y = 2.68
    peak_y = 3.55

    # Octagonal stone base plinth + warm timber deck
    lathe(body, cx, cz, [(0.0, r + 0.14), (0.14, r + 0.10), (deck_y, r + 0.06)], "stone-shade", sides=8)
    lathe(body, cx, cz, [(deck_y - 0.02, r + 0.10), (deck_y + 0.03, r + 0.10)], "stone", sides=8)
    lathe(body, cx, cz, [(deck_y + 0.02, r - 0.02), (deck_y + 0.06, r - 0.02)], "bench-wood", sides=8)

    # Two welcoming front steps leading up to the bandstand
    bevel_box(body, (cx - 0.64, 0.0, cz + r - 0.05), (cx + 0.64, 0.16, cz + r + 0.40), "stone", bevel=0.012)
    bevel_box(body, (cx - 0.56, 0.15, cz + r - 0.12), (cx + 0.56, 0.31, cz + r + 0.22), "stone", bevel=0.012)

    # 6 octagonal corner columns (leaving the front opening wide for musicians & sightline)
    angles = [math.radians(a) for a in (-135, -90, -45, 0, 45, 90, 135, 180)]
    cols = [(cx + (r - 0.12) * math.sin(a), cz + (r - 0.12) * math.cos(a)) for a in angles]
    for idx, (px, pz) in enumerate(cols):
        if idx == 3:
            # Front center (a = 0°) stays open as the entrance!
            continue
        strut(body, (px, deck_y + 0.04, pz), (px, eave_y, pz), 0.062, 0.052, "wood-dark", sides=8)
        lathe(body, px, pz, [(deck_y + 0.04, 0.09), (deck_y + 0.16, 0.075)], "stone", sides=8)
        lathe(body, px, pz, [(eave_y - 0.10, 0.075), (eave_y, 0.10)], "gold", sides=8)

    # Cast-iron balustrade railings between back & side columns (skipping front entrance)
    for i in range(len(cols)):
        j = (i + 1) % len(cols)
        if 3 in (i, j):
            continue
        a, b = cols[i], cols[j]
        strut(body, (a[0], deck_y + 0.72, a[1]), (b[0], deck_y + 0.72, b[1]), 0.024, 0.024, "iron", sides=6)
        strut(body, (a[0], deck_y + 0.18, a[1]), (b[0], deck_y + 0.18, b[1]), 0.018, 0.018, "iron", sides=6)
        for k in range(1, 5):
            t = k / 5
            bx = a[0] + (b[0] - a[0]) * t
            bz = a[1] + (b[1] - a[1]) * t
            strut(body, (bx, deck_y + 0.16, bz), (bx, deck_y + 0.72, bz), 0.013, 0.013, "iron", sides=5)

    # Octagonal cornice fascia & pitched slate roof with golden finial
    lathe(body, cx, cz, [(eave_y - 0.06, r + 0.16), (eave_y + 0.10, r + 0.24)], "fascia", sides=8)
    lathe(body, cx, cz, [(eave_y + 0.08, r + 0.28), (peak_y, 0.16), (peak_y + 0.12, 0.04)], "roof-slate", sides=8)
    lathe(body, cx, cz, [(peak_y + 0.08, 0.08), (peak_y + 0.26, 0.05), (peak_y + 0.42, 0.015)], "gold", sides=8)

    # Warm central hanging lantern inside the bandstand
    strut(body, (cx, eave_y + 0.05, cz), (cx, eave_y - 0.44, cz), 0.016, 0.016, "iron", sides=6)
    ellipsoid(body, (cx, eave_y - 0.56, cz), (0.14, 0.17, 0.14), "bulbs", segs=10, rings=5)
    lathe(body, cx, cz, [(eave_y - 0.44, 0.17), (eave_y - 0.36, 0.05)], "iron", sides=8)

    # Decorative acoustic guitar / music stand silhouette tucked inside the gazebo
    strut(body, (cx - 0.45, deck_y + 0.05, cz - 0.25), (cx - 0.45, deck_y + 1.05, cz - 0.25), 0.018, 0.014, "iron", sides=6)
    rot_box(body, (cx - 0.45, deck_y + 1.12, cz - 0.22), (0.34, 0.24, 0.02), (-25, 12, 0), "wood-dark", bevel=0.004)
    rot_box(body, (cx - 0.45, deck_y + 1.13, cz - 0.20), (0.28, 0.19, 0.012), (-25, 12, 0), "cream", bevel=0.002)

    # Handsome front fascia plaque: "GREENROOM PARK"
    sz = cz + r + 0.08
    bevel_box(body, (cx - 1.18, eave_y - 0.26, sz - 0.06), (cx + 1.18, eave_y + 0.22, sz + 0.06), "fascia", bevel=0.014)
    bevel_box(body, (cx - 1.12, eave_y - 0.20, sz + 0.04), (cx + 1.12, eave_y + 0.16, sz + 0.075), "iron-teal", bevel=0.006)
    bevel_box(body, (cx - 1.06, eave_y - 0.16, sz + 0.06), (cx + 1.06, eave_y + 0.12, sz + 0.09), "fascia", bevel=0.006)
    room.sign("greenroom-hdr", "GREENROOM PARK", "gold", 0.20, (cx, eave_y - 0.02, sz + 0.11), spacing=1.15)


def _build_phone_signpost(room: Room) -> None:
    """Wrought-iron park wayfinding signpost (`hit_phone`) on the front-left path edge
    with a stylized smartphone icon plaque and 'PHONE' lettering -> returns to `phone-map`."""
    sp = room.body()
    px, pz = -3.48, -0.52
    lathe(sp, px, pz, [(0.0, 0.13), (0.08, 0.11), (0.18, 0.055)], "iron", sides=10)
    strut(sp, (px, 0.14, pz), (px, 1.32, pz), 0.038, 0.034, "iron", sides=8)
    lathe(sp, px, pz, [(1.30, 0.05), (1.39, 0.068), (1.46, 0.015)], "gold", sides=8)

    # Cream directional sign board pointing left
    bevel_box(sp, (px - 0.44, 0.80, pz - 0.042), (px + 0.44, 1.24, pz + 0.042), "fascia", bevel=0.012)
    bevel_box(sp, (px - 0.39, 0.85, pz + 0.028), (px + 0.39, 1.19, pz + 0.058), "cream", bevel=0.008)
    # Mini tactile smartphone silhouette on left side of plaque
    bevel_box(sp, (px - 0.33, 0.90, pz + 0.052), (px - 0.17, 1.14, pz + 0.076), "iron", bevel=0.005)
    bevel_box(sp, (px - 0.30, 0.93, pz + 0.070), (px - 0.20, 1.11, pz + 0.082), "teal", bevel=0.003)

    lbl = room.sign("phone-sign-lbl", "PHONE", "fascia", 0.145, (px + 0.11, 1.02, pz + 0.076), spacing=1.12)
    proxy = room.body()
    proxy.hull(box((px - 0.50, 0.0, pz - 0.16), (px + 0.50, 1.48, pz + 0.16)), "fascia")
    room.hotspot("phone", sp.finish("phone"), lbl, proxy.finish("proxy_phone"))


def _build_noticeboard(room: Room) -> None:
    """Freestanding timber park noticeboard (`hit_noticeboard`) angled inward beside the left path,
    advertising the search for the Golden Egg Goose to lead the band."""
    nb = room.body()
    nx, nz = -3.22, -1.78
    yaw_rad = math.radians(20.0)
    # Build in local coords centered on (0, 0, 0), then move/rotate the finished `hit_noticeboard` empty.
    for sx in (-0.42, 0.42):
        bevel_box(nb, (sx - 0.050, 0.0, -0.050), (sx + 0.050, 1.56, 0.050), "bench-wood", bevel=0.010)
        bevel_box(nb, (sx - 0.075, 0.0, -0.075), (sx + 0.075, 0.14, 0.075), "stone-shade", bevel=0.010)
    # Corkboard backing & outer timber frame
    bevel_box(nb, (-0.50, 0.80, -0.052), (0.50, 1.56, 0.052), "bench-wood", bevel=0.014)
    bevel_box(nb, (-0.44, 0.86, 0.032), (0.44, 1.50, 0.066), "bench-warm", bevel=0.008)
    # Pitched slate roof canopy raised clear above the fascia sign strip so "NOTICES" never clips
    rot_box(nb, (0.0, 1.83, -0.08), (1.16, 0.050, 0.25), (24.0, 0.0, 0.0), "roof-slate", bevel=0.010)
    rot_box(nb, (0.0, 1.83, 0.08), (1.16, 0.050, 0.25), (-24.0, 0.0, 0.0), "roof-slate", bevel=0.010)
    bevel_box(nb, (-0.44, 1.56, 0.036), (0.44, 1.76, 0.092), "fascia", bevel=0.010)
    lbl = room.sign("park-notices-lbl", "NOTICES", "gold", 0.105, (0.0, 1.66, 0.108), spacing=1.08)
    # Pinned side gig flyers
    flyers = (
        (-0.40, 1.24, -0.23, 1.46, "teal"),
        (-0.39, 0.94, -0.22, 1.15, "violet"),
        (0.22, 1.20, 0.40, 1.44, "gold"),
        (0.23, 0.92, 0.39, 1.11, "cream"),
    )
    for x0, y0, x1, y1, col in flyers:
        bevel_box(nb, (x0, y0, 0.064), (x1, y1, 0.078), col, bevel=0.004)
        bevel_box(nb, (0.5 * (x0 + x1) - 0.015, y1 - 0.032, 0.076), (0.5 * (x0 + x1) + 0.015, y1 - 0.005, 0.088), "gold", bevel=0.003)
    # Prominent central Golden Egg Goose notice pinned with a white feather!
    bevel_box(nb, (-0.19, 0.95, 0.066), (0.19, 1.46, 0.086), "gold", bevel=0.005)
    bevel_box(nb, (-0.16, 0.98, 0.080), (0.16, 1.43, 0.096), "cream", bevel=0.004)
    # Miniature dark ink lines representing the headline text on the flyer
    for ly in (1.35, 1.28, 1.20, 1.13, 1.06):
        bevel_box(nb, (-0.12, ly, 0.094), (0.12, ly + 0.020, 0.102), "fascia", bevel=0.002)
    # White goose feather pin angled across the top-right corner of the notice
    rot_box(nb, (0.09, 1.41, 0.112), (0.15, 0.042, 0.018), (0.0, 0.0, 32.0), "cream", bevel=0.005)
    rot_box(nb, (0.09, 1.41, 0.120), (0.18, 0.012, 0.010), (0.0, 0.0, 32.0), "gold", bevel=0.002)

    proxy = room.body()
    proxy.hull(box((-0.56, 0.0, -0.20), (0.56, 1.90, 0.20)), "fascia")
    hit = room.hotspot("noticeboard", nb.finish("noticeboard"), lbl, proxy.finish("proxy_noticeboard"), strict=False)
    hit.location = (nx, -nz, 0.0)
    hit.rotation_euler.z = yaw_rad


def build_greenroom_park(room: Room, body) -> None:
    """Lush Indie Dusk walkable park clearing with winding gravel path, 3 benches (5 seats),
    acoustic bandstand, dusk trees, trimmed hedges, Victorian lamp posts, and warm string lights."""
    lens = room.lens
    back_z = -4.2
    left, right = room.sides(back_z)
    left -= 2.5
    right += 2.5
    back_shell = back_z - 6.8
    top_y = lens.at(640, -10, back_z).y
    ceil_y = top_y + 2.4

    # 1. Walkable lush park grass floor at y = 0 + apron behind camera (zero void!)
    room.floor([(-14.0, back_z - 2.0), (14.0, back_z - 2.0), (14.0, FRONT), (-14.0, FRONT)], "park-grass")
    body.plate([(-14.0, 0.0, FRONT), (14.0, 0.0, FRONT), (14.0, 0.0, 6.2), (-14.0, 0.0, 6.2)], "park-grass", UP)

    # Sunlit/lantern-lit grass clearing patch in the center
    ellipsoid(body, (0.0, 0.002, -1.9), (4.6, 0.003, 2.2), "park-grass-lit", segs=18, rings=3, smooth=False)

    # 2. Winding stone/gravel park path & central plaza
    # Central circular plaza at (0, -1.65)
    lathe(body, 0.0, -1.65, [(0.003, 1.56), (0.010, 1.50)], "gravel-edge", sides=20)
    lathe(body, 0.0, -1.65, [(0.006, 1.44), (0.012, 1.40)], "gravel", sides=20)
    # Front entrance path from (0, 0.0) into plaza
    body.plate([(-0.62, 0.008, -0.50), (0.62, 0.008, -0.50), (0.72, 0.008, FRONT), (-0.72, 0.008, FRONT)], "gravel", UP)
    # Curving left path towards left bench & phone signpost
    body.plate([(-3.5, 0.007, -1.35), (-1.1, 0.007, -1.95), (-0.95, 0.007, -1.05), (-3.3, 0.007, -0.62)], "gravel", UP)
    # Curving right path towards right benches
    body.plate([(1.1, 0.007, -1.95), (3.5, 0.007, -1.45), (3.3, 0.007, -0.68), (0.95, 0.007, -1.05)], "gravel", UP)
    # Decorative stepping stones leading to the bandstand
    for sz in (-2.95, -2.55):
        ellipsoid(body, (0.0, 0.009, sz), (0.42, 0.006, 0.16), "stone", segs=10, rings=3, smooth=False)

    # 3. Closed Indie Dusk sky shell & distant twilight skyline
    room.shell(body, left, right, back_shell, ceil_y, "sky-dusk", floor="park-grass", ceiling="sky-dusk")
    body.plate(
        [(left, 0.0, back_shell + 0.05), (right, 0.0, back_shell + 0.05),
         (right, 3.1, back_shell + 0.05), (left, 3.1, back_shell + 0.05)],
        "sky-horizon",
        (0, 0, 1),
    )
    body.plate(
        [(left, 0.0, back_shell + 0.08), (right, 0.0, back_shell + 0.08),
         (right, 1.2, back_shell + 0.08), (left, 1.2, back_shell + 0.08)],
        "sky-glow",
        (0, 0, 1),
    )
    # Far silhouetted Punland skyline behind the park treeline
    for bx0, bx1, bh, spire, col in (
        (-6.2, -4.4, 2.8, False, "city-far"),
        (-4.3, -2.7, 3.2, True, "city-mid"),
        (-2.5, -1.0, 2.6, False, "city-far"),
        (1.0, 2.5, 2.9, False, "city-mid"),
        (2.6, 4.2, 3.4, True, "city-far"),
        (4.3, 6.2, 2.7, False, "city-mid"),
    ):
        bz = back_shell + (0.6 if col == "city-far" else 1.2)
        bevel_box(body, (bx0, 0.0, bz - 0.3), (bx1, bh, bz + 0.3), col, bevel=0.02)
        if spire:
            mx = 0.5 * (bx0 + bx1)
            extrude_xy(body, [(mx - 0.36, bh), (mx + 0.36, bh), (mx, bh + 1.1)], bz - 0.25, bz + 0.25, col)

    # 4. Low stone balustrade & wrought-iron park railings along the back treeline
    rail_z = -4.65
    bevel_box(body, (-7.2, 0.0, rail_z - 0.16), (7.2, 0.48, rail_z + 0.16), "stone-shade", bevel=0.014)
    bevel_box(body, (-7.25, 0.46, rail_z - 0.20), (7.25, 0.56, rail_z + 0.20), "stone", bevel=0.010)
    bevel_box(body, (-7.1, 1.18, rail_z - 0.02), (7.1, 1.23, rail_z + 0.02), "iron", bevel=0.005)
    for k in range(56):
        rx = -6.8 + k * 0.245
        strut(body, (rx, 0.54, rail_z), (rx, 1.28, rail_z), 0.014, 0.012, "iron", sides=5)
    for px in (-4.4, -2.0, 2.0, 4.4):
        bevel_box(body, (px - 0.20, 0.0, rail_z - 0.22), (px + 0.20, 1.38, rail_z + 0.22), "stone-shade", bevel=0.014)
        bevel_box(body, (px - 0.24, 1.36, rail_z - 0.26), (px + 0.24, 1.48, rail_z + 0.26), "stone", bevel=0.010)
        ellipsoid(body, (px, 1.63, rail_z), (0.14, 0.15, 0.14), "stone", segs=10, rings=5, smooth=False)

    # 5. Sculpted Dusk Park Trees & Trimmed Hedges framing the clearing
    _park_tree(body, -4.45, -3.55, height=4.1, crown_r=1.32)
    _park_tree(body, -2.55, -5.25, height=4.3, crown_r=1.35)
    _park_tree(body, 2.55, -5.25, height=4.2, crown_r=1.32)
    _park_tree(body, 4.50, -3.45, height=4.0, crown_r=1.28)
    _hedge(body, -4.6, -3.25, -3.35, -2.75, h=0.72)
    _hedge(body, 3.35, -2.75, 4.6, -3.25, h=0.72)
    _flower_planter(body, -1.72, -3.10, "violet")
    _flower_planter(body, 1.72, -3.10, "teal")
    _flower_planter(body, -4.15, -1.55, "gold")
    _flower_planter(body, 3.90, -1.65, "violet")

    # 6. Center-Back Acoustic Bandstand ("GREENROOM PARK")
    _build_bandstand(room, body, 0.0, -4.35)

    # 7. Three Slatted Park Benches with Named Seat Anchors (`seat_bench_1`..`seat_bench_5`)
    # Bench 1 (left-back): Elvis Parsley & Frank Sinatrout chatting
    _park_bench(room, body, -2.45, -2.55, yaw_deg=18.0, width=1.62, seat_specs=[("bench_1", -0.38), ("bench_2", 0.38)])
    # Bench 2 (right-back): Mariah Carrot & Hare Styles chatting
    _park_bench(room, body, 2.45, -2.55, yaw_deg=-18.0, width=1.62, seat_specs=[("bench_3", -0.38), ("bench_4", 0.38)])
    # Bench 3 (right-foreground): Ozzy Owlsbourne chilling under the warm lamp post
    _park_bench(room, body, 3.35, -0.88, yaw_deg=-42.0, width=1.14, seat_specs=[("bench_5", 0.0)])

    # 8. Victorian Park Lamp Posts & Warm Festoon String Lights!
    _lamppost(body, -3.65, -2.65)
    _lamppost(body, 3.65, -2.65)
    _lamppost(body, 3.85, -0.85)
    # String lights draped from left lamp -> bandstand -> right lamp
    for a_pt, b_pt, sag in (
        ((-3.65, 2.58, -2.65), (-1.15, 2.66, -3.05), 0.32),
        ((1.15, 2.66, -3.05), (3.65, 2.58, -2.65), 0.32),
    ):
        pts = [
            (
                a_pt[0] + (b_pt[0] - a_pt[0]) * k / 10,
                a_pt[1] + (b_pt[1] - a_pt[1]) * k / 10 - sag * math.sin(math.pi * k / 10),
                a_pt[2] + (b_pt[2] - a_pt[2]) * k / 10,
            )
            for k in range(11)
        ]
        for idx, (p0, p1) in enumerate(zip(pts, pts[1:])):
            strut(body, p0, p1, 0.010, 0.010, "iron", sides=5)
            if idx in (1, 3, 5, 7, 9):
                mx = 0.5 * (p0[0] + p1[0])
                my = 0.5 * (p0[1] + p1[1]) - 0.045
                mz = 0.5 * (p0[2] + p1[2])
                ellipsoid(body, (mx, my, mz), (0.036, 0.044, 0.036), "bulbs", segs=8, rings=4)

    # 9. Closed-set dressing behind `cam_main` (for reverse.png & close-up camera angles)
    back_opp_z = room.front - 0.65
    bevel_box(body, (-7.2, 0.0, back_opp_z - 0.14), (7.2, 0.52, back_opp_z + 0.14), "stone-shade", bevel=0.014)
    bevel_box(body, (-7.2, 0.50, back_opp_z - 0.18), (7.2, 0.60, back_opp_z + 0.18), "stone", bevel=0.010)
    bevel_box(body, (-7.2, 1.24, back_opp_z - 0.02), (7.2, 1.29, back_opp_z + 0.02), "iron", bevel=0.005)
    for k in range(36):
        rx = -6.5 + k * 0.37
        strut(body, (rx, 0.56, back_opp_z), (rx, 1.34, back_opp_z), 0.014, 0.012, "iron", sides=5)
    _lamppost(body, -2.2, back_opp_z - 0.35)
    _lamppost(body, 2.2, back_opp_z - 0.35)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("greenroom", COLOURS)
    body = room.body()
    build_greenroom_park(room, body)
    body.finish("greenroom")
    _build_phone_signpost(room)
    _build_noticeboard(room)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
