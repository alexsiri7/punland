"""The Feed (`scene/timeline`): Vintage underground metro concourse & Doomscroll corridor!
An atmospheric Indie Dusk London-Tube / European tiled underground station with a glowing
recessed moving walkway (`belt_chevrons`) pulling everything steadily leftward into imposing
ornate riveted crimson-and-iron DOOM blast doors (`hit_doom`) leaking swirling purple mist
beneath an illuminated cinema/metro marquee transom.

Along the glazed cream-and-teal tiled arched corridor wall glide the 5 interactive Feed
exhibits (`hit_grazers`, `hit_thread`, `hit_hashtag`, `hit_stories`, `hit_suggested`); Three.js
scrolls them continuously leftward into the DOOM doors and loops them smoothly back from the
right across the 7.0 m span (`minX = -2.82 .. maxX = 4.18`).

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

# Vintage Indie Dusk London-Tube / European metro palette harmonized with feed.py
COLOURS = {
    **ONLINE_COLOURS,
    # Glazed ceramic subway tiles & Victorian brick vault
    "tile-cream": "#C9BDA6",       # aged warm ivory metro tiles
    "tile-cream-alt": "#BBB098",   # subtle alternating glazed tile variation
    "tile-cream-hi": "#D4C9B4",    # warm lit upper tile accent
    "tile-teal": "#2B5E59",        # classic deep London Underground teal dado tile
    "tile-teal-alt": "#24504C",    # deeper alternating dado tile
    "tile-teal-dark": "#1B3B39",   # shadow-teal frieze & border courses
    "tile-oxblood": "#722C28",     # Victorian oxblood/burgundy dado & cornice stripe
    "tile-oxblood-hi": "#8A3631",  # warm oxblood highlight band
    "mortar": "#524940",           # recessed tile grout (NO_SHADOW_CAST in look.ts)
    "brick-vault": "#332830",      # dark soot-plum Victorian brick ceiling vault
    "brick-warm": "#4A3638",       # warm brick arch soffit courses
    "brick-arch": "#5A3D39",       # inner blind-arch brickwork accent
    # Riveted cast iron, aged brass & copper conduits
    "iron": "#1D1F26",             # cast-iron tunnel ribs, door frame, cable trays
    "iron-mid": "#2E323D",         # rib flange bevels & rivet plates
    "brass": "#C9A86A",            # glossy brass cages, rails, stanchions (GLOSS_MATERIALS)
    "brass-dark": "#8C6F3F",       # aged bronze brackets & collars
    "copper": "#9E6044",           # overhead copper conduit pipes (GLOSS_MATERIALS)
    # Metro platform floor & recessed glowing travelator
    "platform-slate": "#4B4856",   # honed dark metro slate concourse floor
    "platform-alt": "#42404D",     # alternating flagstone band
    "paving-joints": "#32303B",    # floor joints (NO_SHADOW_CAST in look.ts)
    "platform-edge": "#C2A152",    # vintage ochre tactile warning edge strip
    "tactile-dot": "#D4B668",      # raised tactile warning studs
    "belt-deck": "#1F2028",        # dark moving rubber travelator deck
    "belt-slat": "#2A2C36",        # subtle rubber tread rib
    "belt-rail": "#3B3E4B",        # brushed steel travelator curb
    "lamp-amber": "#F2BA68",       # warm vintage bulkhead & sconce glow (GLOW_MATERIALS)
    "lamp-glow": "#FFE099",        # bright filament core (GLOW_MATERIALS)
    # Distant receding tunnel depth
    "tunnel-deep": "#15161E",      # deep underground darkness behind DOOM & tunnel ends
    "tunnel-mid": "#252935",       # receding arch ring
    "tunnel-haze": "#3B3A52",      # distant twilight-violet underground haze
    # DOOM blast doors & swirling mist
    "doom-iron": "#1B1C22",        # massive bolted vault door frame
    "doom-red": "#962E28",         # ornate crimson blast door steel leaves
    "doom-red-dark": "#611B18",    # recessed coffered door panel
    "doom-mist": "#7D6BA8",        # swirling violet-purple doom mist
    "doom-mist-light": "#A696CE",  # pale upper wispy mist puff
    "doom-glow": "#B84C98",        # faint magenta-purple mist glow inside crack
    # Exhibits & vote plaques
    "upvote": "#C8483B",           # crimson upvote arrow
    "downvote": "#6E6A9C",         # indigo-violet downvote arrow
    "sheep-wool": "#DFD6C7",       # fluffy cream sheep fleece
    "cow-spot": "#8E5238",         # warm russet-brown cow patch
    "yarn-violet": "#7A659E",      # rich twisted wool yarn coil
    "yarn-dark": "#564673",        # deep grooved yarn layer
    "poster-bg": "#EADBB8",        # warm backlit vintage metro poster cream
    "book-blue": "#3F6E9C",        # storybook cover accent
    "book-sage": "#4E7A5B",        # storybook cover accent
}


def _arch_spandrel(body, cx: float, spring_y: float, top_y: float, half_w: float, rx: float, ry: float, z0: float, z1: float, part: str, segs: int = 12) -> None:
    """Solid spandrel wall above an elliptical arch cutout between (cx - half_w .. cx + half_w)."""
    # Build left half and right half polygons so both are simple concave strips with clean caps
    for side in (-1, 1):
        pts: list[tuple[float, float]] = [(cx + side * half_w, spring_y), (cx + side * half_w, top_y), (cx, top_y)]
        # Walk along the arch from top (theta = pi/2) down to springer (0 or pi)
        for i in range(segs + 1):
            t = 0.5 * math.pi * (1.0 - i / segs)
            px = cx + side * rx * math.cos(t)
            py = spring_y + ry * math.sin(t)
            pts.append((px, py))
        if side < 0:
            pts = list(reversed(pts))
        extrude_xy(body, pts, z0, z1, part)


def _cast_iron_arch_rib(body, cx: float, wall_z: float, ceil_y: float, spring_y: float, half_span: float, ry: float, *, rib_w: float = 0.22, vault_z_front: float = 2.6, with_rivets: bool = True) -> None:
    """Riveted vertical cast-iron pilaster rising along a metro wall bay and curving overhead
    into the dark brick ceiling vault."""
    # Stepped plinth base resting flush on floor y = 0
    bevel_box(body, (cx - rib_w * 0.72, 0.0, wall_z - 0.02), (cx + rib_w * 0.72, 0.28, wall_z + 0.24), "iron", bevel=0.014)
    bevel_box(body, (cx - rib_w * 0.62, 0.26, wall_z - 0.01), (cx + rib_w * 0.62, 0.36, wall_z + 0.21), "iron-mid", bevel=0.008)
    # Main vertical I-beam pilaster column
    bevel_box(body, (cx - rib_w * 0.50, 0.34, wall_z - 0.02), (cx + rib_w * 0.50, spring_y + 0.14, wall_z + 0.17), "iron", bevel=0.012)
    bevel_box(body, (cx - rib_w * 0.30, 0.36, wall_z + 0.14), (cx + rib_w * 0.30, spring_y + 0.10, wall_z + 0.20), "iron-mid", bevel=0.006)
    # Decorative dado collar band + capital corbel bracket
    bevel_box(body, (cx - rib_w * 0.66, 1.18, wall_z + 0.02), (cx + rib_w * 0.66, 1.32, wall_z + 0.23), "brass-dark", bevel=0.008)
    bevel_box(body, (cx - rib_w * 0.74, spring_y - 0.08, wall_z + 0.02), (cx + rib_w * 0.74, spring_y + 0.14, wall_z + 0.27), "iron-mid", bevel=0.010)
    bevel_box(body, (cx - rib_w * 0.80, spring_y + 0.10, wall_z + 0.02), (cx + rib_w * 0.80, spring_y + 0.19, wall_z + 0.30), "brass-dark", bevel=0.008)

    # Raised rivet studs running up the pilaster flange
    if with_rivets:
        for ry_pos in (0.50, 0.78, 1.04, 1.48, 1.78, 2.08, 2.38):
            if ry_pos < spring_y - 0.12:
                for ox in (-rib_w * 0.36, rib_w * 0.36):
                    ellipsoid(body, (cx + ox, ry_pos, wall_z + 0.185), (0.016, 0.016, 0.012), "brass-dark", segs=6, rings=3)

    # Overhead curved transverse tunnel rib vaulting across the ceiling above the frame
    segs = 8
    z_span = vault_z_front - wall_z
    pts = []
    for k in range(segs + 1):
        t = k / segs
        pz = wall_z + 0.10 + t * z_span
        py = spring_y + 0.14 + ry * math.sin(math.pi * min(1.0, t * 0.78))
        pts.append((pz, py))
    for a, b in zip(pts, pts[1:]):
        strut(body, (cx, a[1], a[0]), (cx, b[1], b[0]), rib_w * 0.42, rib_w * 0.42, "iron", sides=6)


def _wall_sconce(body, x: float, y: float, z: float, *, dir_z: float = 1.0) -> None:
    """Vintage brass-caged underground metro wall sconce with glowing warm amber globe."""
    # Oval cast-iron backplate & curved brass arm
    ellipsoid(body, (x, y, z + dir_z * 0.02), (0.085, 0.115, 0.028), "iron", segs=10, rings=4, smooth=False)
    strut(body, (x, y + 0.03, z + dir_z * 0.03), (x, y + 0.07, z + dir_z * 0.22), 0.018, 0.016, "brass-dark", sides=6)
    # Flared vintage brass enamel reflector hood
    lathe(body, x, z + dir_z * 0.22, [(y + 0.04, 0.055), (y - 0.01, 0.135), (y - 0.02, 0.142)], "brass", sides=10, smooth=False)
    # Glowing amber glass globe & filament core
    ellipsoid(body, (x, y - 0.09, z + dir_z * 0.22), (0.085, 0.098, 0.085), "lamp-amber", segs=10, rings=5, smooth=False)
    ellipsoid(body, (x, y - 0.08, z + dir_z * 0.22), (0.048, 0.055, 0.048), "lamp-glow", segs=8, rings=4)
    # Delicate protective wire cage ring & bottom finial
    bevel_box(body, (x - 0.098, y - 0.11, z + dir_z * 0.22 - 0.098), (x + 0.098, y - 0.095, z + dir_z * 0.22 + 0.098), "brass-dark", bevel=0.004)
    for ang_deg in (0, 90):
        a = math.radians(ang_deg)
        ox, oz = math.cos(a) * 0.094, math.sin(a) * 0.094
        strut(body, (x + ox, y - 0.02, z + dir_z * 0.22 + oz), (x + ox * 0.65, y - 0.18, z + dir_z * 0.22 + oz * 0.65), 0.008, 0.008, "brass-dark", sides=5)
        strut(body, (x - ox, y - 0.02, z + dir_z * 0.22 - oz), (x - ox * 0.65, y - 0.18, z + dir_z * 0.22 - oz * 0.65), 0.008, 0.008, "brass-dark", sides=5)
    ellipsoid(body, (x, y - 0.20, z + dir_z * 0.22), (0.020, 0.022, 0.020), "brass", segs=6, rings=3)


def _bulkhead_ceiling_lamp(body, x: float, y: float, z: float) -> None:
    """Suspended brass-caged oval bulkhead station lamp hanging from the brick vault."""
    strut(body, (x, y + 0.34, z), (x, y + 0.06, z), 0.016, 0.016, "iron", sides=6)
    bevel_box(body, (x - 0.28, y + 0.01, z - 0.14), (x + 0.28, y + 0.075, z + 0.14), "iron", bevel=0.010)
    bevel_box(body, (x - 0.24, y - 0.04, z - 0.11), (x + 0.24, y + 0.015, z + 0.11), "brass", bevel=0.008)
    ellipsoid(body, (x, y - 0.07, z), (0.21, 0.065, 0.092), "bulbs", segs=12, rings=4, smooth=False)
    for ox in (-0.12, 0.0, 0.12):
        strut(body, (x + ox, y - 0.02, z - 0.10), (x + ox, y - 0.125, z), 0.008, 0.008, "brass-dark", sides=5)
        strut(body, (x + ox, y - 0.02, z + 0.10), (x + ox, y - 0.125, z), 0.008, 0.008, "brass-dark", sides=5)


def _metro_roundel(room: Room, body, x: float, y: float, z: float, label: str, *, scale: float = 1.0, turn_y: float = 0.0) -> None:
    """Vintage London-Tube-inspired oxblood/teal/cream enamel station roundel medallion!"""
    s = scale
    dir_z = -1.0 if abs(turn_y - 180.0) < 1.0 else 1.0

    def _disc(r: float, z_off: float, thick: float, part: str, segs: int = 24) -> None:
        pts = [(x + r * math.cos(2 * math.pi * i / segs), y + r * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
        za, zb = z + dir_z * z_off, z + dir_z * (z_off + thick)
        extrude_xy(body, pts, min(za, zb), max(za, zb), part)

    # Crisp circular brass bezel, oxblood ring, and warm cream center disc
    _disc(0.26 * s, 0.0, 0.022, "brass-dark")
    _disc(0.23 * s, 0.018, 0.020, "tile-oxblood")
    _disc(0.155 * s, 0.032, 0.018, "tile-cream-hi")
    # Horizontal deep-teal station nameplate bar across the roundel
    bevel_box(body, (x - 0.34 * s, y - 0.068 * s, z + dir_z * 0.048 - 0.018), (x + 0.34 * s, y + 0.068 * s, z + dir_z * 0.048 + 0.018), "brass-dark", bevel=0.005 * s)
    bevel_box(body, (x - 0.32 * s, y - 0.055 * s, z + dir_z * 0.062 - 0.014), (x + 0.32 * s, y + 0.055 * s, z + dir_z * 0.062 + 0.014), "tile-teal-dark", bevel=0.004 * s)
    if label:
        room.sign(
            f"roundel-{label.lower().replace(' ', '-')}-{int(x * 10)}-{int(z * 10)}",
            label,
            "cream",
            0.068 * s,
            (x, y, z + dir_z * 0.082),
            turn=(0, turn_y, 0),
            spacing=1.08,
        )


def _tiled_wall_section(body, x0: float, x1: float, z: float, *, dir_z: float = 1.0, top_y: float = 2.86, tile_w: float = 0.44, tile_h: float = 0.22) -> None:
    """Rich glazed Victorian metro wall: brick plinth, deep teal dado tiles, oxblood border band,
    warm glazed cream subway tiles with subtle variation, grout joints, and dark teal frieze."""
    # Base plinth & iron skirting
    bevel_box(body, (x0, 0.0, z - 0.02), (x1, 0.24, z + dir_z * 0.14), "iron", bevel=0.010)
    bevel_box(body, (x0, 0.22, z - 0.02), (x1, 0.30, z + dir_z * 0.11), "tile-teal-dark", bevel=0.008)

    # Lower deep-teal glazed ceramic dado (0.28 .. 1.18)
    dado_top = 1.18
    body.plate(
        [(x0, 0.28, z + dir_z * 0.01), (x1, 0.28, z + dir_z * 0.01),
         (x1, dado_top, z + dir_z * 0.01), (x0, dado_top, z + dir_z * 0.01)],
        "tile-teal",
        (0, 0, dir_z),
    )
    # Alternating recessed teal bricks & mortar course lines for authentic glazed texture
    ny_dado = 4
    dh = (dado_top - 0.28) / ny_dado
    for row in range(ny_dado):
        ry0 = 0.28 + row * dh
        # Horizontal grout seam
        body.plate(
            [(x0, ry0 - 0.007, z + dir_z * 0.015), (x1, ry0 - 0.007, z + dir_z * 0.015),
             (x1, ry0 + 0.007, z + dir_z * 0.015), (x0, ry0 + 0.007, z + dir_z * 0.015)],
            "mortar",
            (0, 0, dir_z),
        )
        # Running-bond staggered alternating tiles
        offset = 0.5 * tile_w if row % 2 else 0.0
        tx = x0 - offset
        col_idx = 0
        while tx < x1:
            ax0 = max(x0, tx + 0.010)
            ax1 = min(x1, tx + tile_w - 0.010)
            if ax1 - ax0 > 0.04 and (col_idx + row) % 2 == 0:
                body.plate(
                    [(ax0, ry0 + 0.010, z + dir_z * 0.014), (ax1, ry0 + 0.010, z + dir_z * 0.014),
                     (ax1, ry0 + dh - 0.010, z + dir_z * 0.014), (ax0, ry0 + dh - 0.010, z + dir_z * 0.014)],
                    "tile-teal-alt",
                    (0, 0, dir_z),
                )
            tx += tile_w
            col_idx += 1

    # Classic Victorian oxblood accent tile stripe & moulded cream dado rail (1.18 .. 1.36)
    bevel_box(body, (x0, 1.18, z - 0.01), (x1, 1.29, z + dir_z * 0.065), "tile-oxblood", bevel=0.008)
    bevel_box(body, (x0, 1.28, z - 0.01), (x1, 1.35, z + dir_z * 0.105), "tile-cream-hi", bevel=0.010)

    # Upper glazed warm cream subway tiles (1.35 .. top_y - 0.28)
    cream_top = top_y - 0.28
    body.plate(
        [(x0, 1.35, z + dir_z * 0.01), (x1, 1.35, z + dir_z * 0.01),
         (x1, cream_top, z + dir_z * 0.01), (x0, cream_top, z + dir_z * 0.01)],
        "tile-cream",
        (0, 0, dir_z),
    )
    row = 0
    ry0 = 1.35
    while ry0 < cream_top - 0.02:
        ry1 = min(cream_top, ry0 + tile_h)
        # Horizontal grout seam
        body.plate(
            [(x0, ry0 - 0.006, z + dir_z * 0.015), (x1, ry0 - 0.006, z + dir_z * 0.015),
             (x1, ry0 + 0.006, z + dir_z * 0.015), (x0, ry0 + 0.006, z + dir_z * 0.015)],
            "mortar",
            (0, 0, dir_z),
        )
        offset = 0.5 * tile_w if row % 2 else 0.0
        tx = x0 - offset
        cidx = 0
        while tx < x1:
            ax0 = max(x0, tx + 0.008)
            ax1 = min(x1, tx + tile_w - 0.008)
            if ax1 - ax0 > 0.04:
                if (cidx * 3 + row * 5) % 4 == 0:
                    body.plate(
                        [(ax0, ry0 + 0.008, z + dir_z * 0.014), (ax1, ry0 + 0.008, z + dir_z * 0.014),
                         (ax1, ry1 - 0.008, z + dir_z * 0.014), (ax0, ry1 - 0.008, z + dir_z * 0.014)],
                        "tile-cream-alt",
                        (0, 0, dir_z),
                    )
                elif (cidx * 2 + row * 3) % 7 == 0:
                    body.plate(
                        [(ax0, ry0 + 0.008, z + dir_z * 0.014), (ax1, ry0 + 0.008, z + dir_z * 0.014),
                         (ax1, ry1 - 0.008, z + dir_z * 0.014), (ax0, ry1 - 0.008, z + dir_z * 0.014)],
                        "tile-cream-hi",
                        (0, 0, dir_z),
                    )
            tx += tile_w
            cidx += 1
        ry0 += tile_h
        row += 1

    # Upper teal & oxblood metro frieze band + projecting cornice moulding
    bevel_box(body, (x0, cream_top, z - 0.01), (x1, cream_top + 0.16, z + dir_z * 0.06), "tile-teal", bevel=0.006)
    bevel_box(body, (x0, cream_top + 0.16, z - 0.01), (x1, cream_top + 0.24, z + dir_z * 0.09), "tile-oxblood", bevel=0.006)
    bevel_box(body, (x0, cream_top + 0.24, z - 0.01), (x1, top_y + 0.08, z + dir_z * 0.18), "iron", bevel=0.012)


def add_vote_arrows(body, x: float, y: float, z: float, scale: float = 1.0) -> None:
    """Stacked bold red Upvote (▲) and violet Downvote (▼) enamel plaque arrows."""
    s = scale
    # Thin brass mounting bar behind both arrows
    bevel_box(body, (x - 0.024 * s, y - 0.28 * s, z - 0.012), (x + 0.024 * s, y + 0.28 * s, z + 0.010), "brass-dark", bevel=0.004 * s)
    up_poly = [
        (x - 0.048 * s, y + 0.07 * s), (x + 0.048 * s, y + 0.07 * s),
        (x + 0.048 * s, y + 0.20 * s), (x + 0.118 * s, y + 0.20 * s),
        (x, y + 0.35 * s),
        (x - 0.118 * s, y + 0.20 * s), (x - 0.048 * s, y + 0.20 * s),
    ]
    extrude_xy(body, up_poly, z, z + 0.046, "upvote")
    dn_poly = [
        (x - 0.048 * s, y - 0.07 * s), (x + 0.048 * s, y - 0.07 * s),
        (x + 0.048 * s, y - 0.20 * s), (x + 0.118 * s, y - 0.20 * s),
        (x, y - 0.35 * s),
        (x - 0.118 * s, y - 0.20 * s), (x - 0.048 * s, y - 0.20 * s),
    ]
    extrude_xy(body, list(reversed(dn_poly)), z, z + 0.046, "downvote")


def build_metro_concourse_and_belt(room: Room, body) -> float:
    """Closed vintage London-Tube underground concourse shell with arched cream-and-teal tiled
    bays, riveted cast-iron ribs, copper conduits, glowing bulkhead ceiling lamps & brass-caged
    wall sconces, distant receding tunnel depth, reverse-view platform wall, and the recessed
    moving travelator (`belt_chevrons`)."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 2.2
    right += 2.2
    back_shell = wall - 1.38
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.15

    # 1. Honed dark slate concourse floor at y = 0 + apron behind cam_main (zero void!)
    room.floor([(-13, wall - 1.35), (13, wall - 1.35), (13, FRONT), (-13, FRONT)], "platform-slate")
    body.plate([(-13, 0, FRONT), (13, 0, FRONT), (13, 0, 8.6), (-13, 0, 8.6)], "platform-slate", UP)

    # Alternating stone flagstone bands & crisp mortar paving joints across the full concourse floor
    # (including the apron behind cam_main so reverse.png shows rich tiled perspective!)
    rev_z = room.front - 0.55
    for ix in range(-9, 10):
        x0 = ix * 0.68
        if ix % 2 == 0:
            body.plate(
                [(x0, 0.001, wall - 1.30), (x0 + 0.66, 0.001, wall - 1.30),
                 (x0 + 0.66, 0.001, -0.04), (x0, 0.001, -0.04)],
                "platform-alt",
                UP,
            )
            body.plate(
                [(x0, 0.001, FRONT), (x0 + 0.66, 0.001, FRONT),
                 (x0 + 0.66, 0.001, rev_z), (x0, 0.001, rev_z)],
                "platform-alt",
                UP,
            )
        body.plate(
            [(x0 - 0.012, 0.002, wall - 1.30), (x0 + 0.012, 0.002, wall - 1.30),
             (x0 + 0.012, 0.002, rev_z), (x0 - 0.012, 0.002, rev_z)],
            "paving-joints",
            UP,
        )
    for pz in (wall - 0.90, wall - 0.30, -1.35, 1.8, 3.6, 5.4, 7.2):
        body.plate([(left, 0.002, pz - 0.012), (right, 0.002, pz - 0.012),
                    (right, 0.002, pz + 0.012), (left, 0.002, pz + 0.012)], "paving-joints", UP)

    # 2. Closed underground brick-vault shell (ceiling single-sided downward so overview stays open)
    room.shell(body, left, right, back_shell - 0.35, ceil_y, "brick-vault", floor="platform-slate", ceiling=None)
    body.plate(
        [(left - 0.2, ceil_y, back_shell - 0.55), (right + 0.2, ceil_y, back_shell - 0.55),
         (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)],
        "brick-vault",
        (0, -1, 0),
    )
    body.hull(box((left, 0.0, back_shell - 0.55), (right, ceil_y, back_shell - 0.20)), "tunnel-deep")

    # 3. Recessed vintage tiled back wall & vaulted blind brick arches!
    spring_y = 2.86
    _tiled_wall_section(body, left + 0.1, right - 0.1, back_shell, dir_z=1.0, top_y=spring_y)

    # Recessed arched blind brick alcoves projecting slightly forward to create rich shadow relief
    bay_centers = (-4.5, -2.7, -0.9, 0.9, 2.7, 4.5)
    bay_half_w = 0.90
    for bx in bay_centers:
        # Brick arch spandrels framing each curved glazed bay
        _arch_spandrel(body, bx, 2.08, spring_y + 0.02, bay_half_w, 0.78, 0.62, back_shell, back_shell + 0.12, "brick-warm", segs=10)
        # Decorative brass/brick arch ring moulding along the arch curve
        for k in range(10):
            t0 = math.pi * k / 10
            t1 = math.pi * (k + 1) / 10
            p0 = (bx + 0.77 * math.cos(t0), 2.08 + 0.61 * math.sin(t0), back_shell + 0.125)
            p1 = (bx + 0.77 * math.cos(t1), 2.08 + 0.61 * math.sin(t1), back_shell + 0.125)
            strut(body, p0, p1, 0.036, 0.036, "tile-oxblood-hi" if k % 2 == 0 else "brick-arch", sides=6)
        # Warm brass-caged metro wall sconce or vintage London-Tube roundel nestled in each bay
        if bx in (-4.5, -0.9, 2.7):
            _wall_sconce(body, bx, 2.52, back_shell + 0.12, dir_z=1.0)
        elif bx == 0.9:
            _metro_roundel(room, body, bx, 2.48, back_shell + 0.135, "FEED LINE", scale=0.88)
        elif bx == 4.5:
            _metro_roundel(room, body, bx, 2.48, back_shell + 0.135, "NO EXIT", scale=0.84)

    # Dark plum Victorian brick vault rising above the cornice (spring_y .. ceil_y)
    body.plate(
        [(left, spring_y + 0.06, back_shell + 0.04), (right, spring_y + 0.06, back_shell + 0.04),
         (right, ceil_y, back_shell + 0.04), (left, ceil_y, back_shell + 0.04)],
        "brick-vault",
        (0, 0, 1),
    )
    # Subtle horizontal brick courses above the cornice
    for vy in (3.18, 3.48, 3.78, 4.10):
        body.plate(
            [(left, vy - 0.012, back_shell + 0.05), (right, vy - 0.012, back_shell + 0.05),
             (right, vy + 0.012, back_shell + 0.05), (left, vy + 0.012, back_shell + 0.05)],
            "brick-warm",
            (0, 0, 1),
        )

    # Overhead running copper conduit pipe + black cable tray along the station cornice
    strut(body, (left + 0.2, spring_y + 0.14, back_shell + 0.22), (right - 0.2, spring_y + 0.14, back_shell + 0.22), 0.036, 0.036, "copper", sides=8)
    strut(body, (left + 0.2, spring_y + 0.26, back_shell + 0.16), (right - 0.2, spring_y + 0.26, back_shell + 0.16), 0.022, 0.022, "iron-mid", sides=6)
    strut(body, (left + 0.2, spring_y + 0.34, back_shell + 0.16), (right - 0.2, spring_y + 0.34, back_shell + 0.16), 0.018, 0.018, "brass-dark", sides=6)

    # Riveted cast-iron arched tunnel ribs dividing the concourse bays & spanning the vault!
    for rx in (-5.4, -3.6, -1.8, 0.0, 1.8, 3.6, 5.4):
        _cast_iron_arch_rib(body, rx, back_shell, ceil_y, spring_y, bay_half_w, 0.85, rib_w=0.22, vault_z_front=1.4, with_rivets=True)

    # Suspended vintage brass-caged bulkhead ceiling lamps hanging along the tunnel vault
    for lx in (-2.7, 0.0, 2.7):
        _bulkhead_ceiling_lamp(body, lx, 3.48, back_shell + 0.92)

    # 4. Distant receding tunnel depth rings on the far LEFT and far RIGHT edges of the concourse
    for side_x, sign_in in ((-5.75, -1.0), (5.75, 1.0)):
        for step, (ox, col, h_off) in enumerate((
            (0.0, "iron", 0.0),
            (0.55, "tunnel-mid", 0.12),
            (1.10, "tunnel-haze", 0.24),
        )):
            rx = side_x + sign_in * ox
            bevel_box(body, (rx - 0.12, 0.0, back_shell - 0.05), (rx + 0.12, spring_y + 0.2 - h_off, wall + 0.35), col, bevel=0.012)
        body.hull(box((side_x + sign_in * 1.4 - 0.3, 0.0, back_shell - 0.25), (side_x + sign_in * 1.4 + 0.3, ceil_y, wall + 0.45)), "tunnel-deep")

    # 5. Side walls & opposite platform wall BEHIND cam_main (zero void in reverse.png / close-ups!)
    # Side walls dressed with teal dado, oxblood stripe & iron pilasters
    for side_x, sign_in in ((left + 0.04, 1.0), (right - 0.04, -1.0)):
        tx0, tx1 = (side_x, side_x + 0.08) if sign_in > 0 else (side_x - 0.08, side_x)
        bevel_box(body, (tx0, 0.0, back_shell), (tx1, 1.18, room.front - 0.1), "tile-teal", bevel=0.004)
        bevel_box(body, (tx0, 1.18, back_shell), (tx1, 1.30, room.front - 0.1), "tile-oxblood", bevel=0.004)
        bevel_box(body, (tx0, 1.30, back_shell), (tx1, 2.68, room.front - 0.1), "tile-cream", bevel=0.004)
        bevel_box(body, (tx0, 2.68, back_shell), (tx1, 2.86, room.front - 0.1), "tile-teal-dark", bevel=0.004)
        for pz in (-2.0, 0.8, 3.6, 6.4):
            bevel_box(body, (tx0 - (0.0 if sign_in > 0 else 0.14), 0.0, pz - 0.12), (tx1 + (0.14 if sign_in > 0 else 0.0), ceil_y, pz + 0.12), "iron", bevel=0.010)

    # Opposite station platform wall strictly behind cam_main (z = room.front - 0.55)
    _tiled_wall_section(body, left + 0.2, right - 0.2, rev_z, dir_z=-1.0, top_y=spring_y)
    # Brick courses & warm bulkhead lamps above the reverse cornice so reverse.png has full vault detail
    for vy in (3.18, 3.48, 3.78, 4.10):
        body.plate(
            [(left, vy - 0.012, rev_z - 0.04), (right, vy - 0.012, rev_z - 0.04),
             (right, vy + 0.012, rev_z - 0.04), (left, vy + 0.012, rev_z - 0.04)],
            "brick-warm",
            (0, 0, -1),
        )
    # Iron pilasters, warm wall sconces, roundels & vintage framed posters on the reverse wall
    for rx in (-4.8, -2.4, 0.0, 2.4, 4.8):
        bevel_box(body, (rx - 0.12, 0.0, rev_z - 0.18), (rx + 0.12, ceil_y, rev_z + 0.02), "iron", bevel=0.012)
        bevel_box(body, (rx - 0.15, 1.18, rev_z - 0.22), (rx + 0.15, 1.32, rev_z + 0.02), "brass-dark", bevel=0.008)
        bevel_box(body, (rx - 0.16, spring_y - 0.04, rev_z - 0.24), (rx + 0.16, spring_y + 0.14, rev_z + 0.02), "iron-mid", bevel=0.008)
    for sx in (-3.6, 0.0, 3.6):
        _wall_sconce(body, sx, 2.48, rev_z - 0.10, dir_z=-1.0)
    # Suspended brass-caged bulkhead lamps along the reverse platform edge
    for lx in (-2.4, 2.4):
        _bulkhead_ceiling_lamp(body, lx, 3.42, rev_z - 1.2)
    # Vintage framed underground metro posters on the opposite wall
    for px, p_col, t1, t2 in (
        (-1.2, "poster-bg", "MIND THE", "SCROLL"),
        (1.2, "tile-teal", "EXIT:", "NOWHERE"),
    ):
        bevel_box(body, (px - 0.58, 1.48, rev_z - 0.09), (px + 0.58, 2.42, rev_z - 0.01), "brass-dark", bevel=0.010)
        bevel_box(body, (px - 0.52, 1.54, rev_z - 0.11), (px + 0.52, 2.36, rev_z - 0.06), p_col, bevel=0.006)
        room.sign(f"rev-p1-{int(px * 10)}", t1, "tile-oxblood" if p_col == "poster-bg" else "bulbs", 0.125, (px, 2.06, rev_z - 0.125), turn=(0, 180, 0), spacing=1.10)
        room.sign(f"rev-p2-{int(px * 10)}", t2, "iron" if p_col == "poster-bg" else "cream", 0.135, (px, 1.84, rev_z - 0.125), turn=(0, 180, 0), spacing=1.12)
    # Metro roundels cleanly proud of the reverse tile wall
    _metro_roundel(room, body, -3.6, 1.92, rev_z - 0.09, "DEAD END", scale=1.05, turn_y=180.0)
    _metro_roundel(room, body, 3.6, 1.92, rev_z - 0.09, "DOOM LINE", scale=1.05, turn_y=180.0)
    # Slatted oak & cast-iron waiting bench against the reverse platform wall
    for bx in (-1.2, 1.2):
        for ox in (-0.42, 0.42):
            bevel_box(body, (bx + ox - 0.035, 0.0, rev_z - 0.42), (bx + ox + 0.035, 0.44, rev_z - 0.12), "iron", bevel=0.006)
        for dz in (-0.34, -0.22):
            bevel_box(body, (bx - 0.50, 0.43, rev_z + dz - 0.045), (bx + 0.50, 0.48, rev_z + dz + 0.045), "wood-warm", bevel=0.006)
    # Copper conduit running along the reverse cornice too
    strut(body, (left + 0.2, spring_y + 0.14, rev_z - 0.20), (right - 0.2, spring_y + 0.14, rev_z - 0.20), 0.034, 0.034, "copper", sides=8)

    # 6. Wide moving underground conveyor travelator (`belt_chevrons`) carrying BOTH Paws and the
    #    5 scrolling Feed stations straight into the gaping DOOM doorway on the left!
    #    Spans z = -1.64 .. +0.02 (Paws walks in front lane z in [-0.82, -0.10]; stations ride right
    #    beside Paws on the back lane z = -1.14) and x = -3.55 (inside DOOM's mouth) .. +6.8!
    bz0, bz1 = -1.64, 0.02
    bx_left, bx_right = -3.55, 6.80
    body.plate([(bx_left, 0.003, bz0), (bx_right, 0.003, bz0), (bx_right, 0.003, bz1), (bx_left, 0.003, bz1)], "belt-deck", UP)

    # Brushed steel conveyor side curbs + glowing teal recessed track strips
    for rail_z in (bz0 - 0.068, bz1 + 0.016):
        bevel_box(body, (bx_left, 0.0, rail_z), (bx_right, 0.056, rail_z + 0.054), "belt-rail", bevel=0.008)
        body.plate(
            [(bx_left + 0.05, 0.059, rail_z + 0.014), (bx_right - 0.05, 0.059, rail_z + 0.014),
             (bx_right - 0.05, 0.059, rail_z + 0.040), (bx_left + 0.05, 0.059, rail_z + 0.040)],
            "screen-glow",
            UP,
        )

    # Vintage metro ochre tactile warning edge stripes bordering both sides of the conveyor
    for warn_z in (bz0 - 0.20, bz1 + 0.08):
        body.plate([(bx_left, 0.0025, warn_z), (bx_right, 0.0025, warn_z),
                    (bx_right, 0.0025, warn_z + 0.12), (bx_left, 0.0025, warn_z + 0.12)], "platform-edge", UP)
        for k in range(25):
            tx = -3.20 + k * 0.42
            body.plate([(tx - 0.05, 0.0045, warn_z + 0.025), (tx + 0.05, 0.0045, warn_z + 0.025),
                        (tx + 0.05, 0.0045, warn_z + 0.095), (tx - 0.05, 0.0045, warn_z + 0.095)], "tactile-dot", UP)

    # Subtle steel divider seam between the front walking lane and back prop-riding lane
    body.plate([(bx_left, 0.005, -0.855), (bx_right, 0.005, -0.855),
                (bx_right, 0.005, -0.825), (bx_left, 0.005, -0.825)], "belt-rail", UP)

    # Dedicated animated chevron & ribbed slat mesh (`belt_chevrons`) pointing LEFT (<<<) straight
    # into DOOM's mouth! Leftmost chevron starts at x = -2.95 so moving by -0.50 slides cleanly
    # INSIDE the DOOM housing (-3.45) without ever poking out the left side.
    # CONTRACT: spaced EXACTLY 0.50 m apart to match `belt.chevronPhase % 0.5` in room.ts!
    chev = room.body()
    for k in range(20):
        cx = -2.95 + k * 0.50
        # Dual synchronized glowing cyan chevron lanes (back lane under stations + front lane under Paws!)
        for lane_z in (-1.22, -0.42):
            rot_box(chev, (cx, 0.010, lane_z - 0.145), (0.054, 0.011, 0.305), (0, -32, 0), "screen-glow", bevel=0.002)
            rot_box(chev, (cx, 0.010, lane_z + 0.145), (0.054, 0.011, 0.305), (0, 32, 0), "screen-glow", bevel=0.002)
        # Full-width dark rubber/steel conveyor tread slat spanning both lanes so it reads as ONE unified belt!
        bevel_box(chev, (cx + 0.22, 0.004, bz0 + 0.03), (cx + 0.28, 0.010, bz1 - 0.03), "belt-slat", bevel=0.001)
    chev.finish("belt_chevrons")

    return wall


def build_doom_doors(room: Room, wall: float) -> None:
    """`hit_doom`: colossal riveted crimson-and-iron underground DOOM blast-door portal straddling
    the LEFT END of the moving conveyor belt, jaws wide open and literally EATING the travelator
    and every scrolling post into a glowing violet chasm!"""
    dm = room.body()
    # Straddles the conveyor belt (z in [-1.64, +0.02]) with mouth opening at x = -2.92 facing +X!
    mouth_x = -2.92
    back_x = -4.55
    z0, z1 = -1.80, 0.14
    zm = 0.5 * (z0 + z1)  # -0.83 (center of the conveyor!)
    arch_h = 2.34

    # 1. Heavy opaque riveted iron vault housing swallowing the left end of the conveyor (-4.55 .. -2.92)
    #    Built hollow on the +X face so the conveyor belt and scrolling props visibly enter the chasm!
    bevel_box(dm, (back_x, 0.0, z0), (back_x + 0.32, arch_h + 0.06, z1), "doom-iron", bevel=0.016)
    bevel_box(dm, (back_x, 0.0, z0 - 0.14), (mouth_x + 0.08, arch_h + 0.06, z0 + 0.14), "doom-iron", bevel=0.016)
    bevel_box(dm, (back_x, 0.0, z1 - 0.12), (mouth_x + 0.06, arch_h + 0.06, z1 + 0.12), "doom-iron", bevel=0.016)
    bevel_box(dm, (back_x - 0.06, arch_h - 0.22, z0 - 0.16), (mouth_x + 0.14, arch_h + 0.10, z1 + 0.14), "doom-iron", bevel=0.018)
    # Solid dark void inner backdrop & vivid glowing purple DOOM throat swallowing the belt!
    bevel_box(dm, (back_x + 0.30, 0.02, z0 + 0.14), (mouth_x - 0.44, arch_h - 0.22, z1 - 0.12), "tunnel-deep", bevel=0.004)
    bevel_box(dm, (mouth_x - 0.45, 0.05, z0 + 0.22), (mouth_x - 0.32, arch_h - 0.32, z1 - 0.22), "doom-glow", bevel=0.006)
    # Eerie glowing purple inner throat ribs receding deeper into DOOM
    for tx in (mouth_x - 0.14, mouth_x - 0.30):
        bevel_box(dm, (tx - 0.04, 0.02, z0 + 0.15), (tx + 0.04, arch_h - 0.24, z0 + 0.22), "doom-mist", bevel=0.004)
        bevel_box(dm, (tx - 0.04, arch_h - 0.30, z0 + 0.15), (tx + 0.04, arch_h - 0.22, z1 - 0.14), "doom-mist", bevel=0.004)

    # Front-facing (+Z) riveted flank wall dressing + brass vault crank wheel
    bevel_box(dm, (back_x + 0.18, 0.22, z1 + 0.09), (mouth_x - 0.10, arch_h - 0.28, z1 + 0.17), "doom-red", bevel=0.014)
    for py in (0.64, 1.54):
        bevel_box(dm, (back_x + 0.32, py - 0.30, z1 + 0.14), (mouth_x - 0.24, py + 0.30, z1 + 0.19), "doom-red-dark", bevel=0.008)
    for sy in (0.28, 1.10, 1.94):
        bevel_box(dm, (back_x + 0.14, sy - 0.04, z1 + 0.15), (mouth_x - 0.06, sy + 0.04, z1 + 0.20), "doom-iron", bevel=0.004)
    wx, wy, wz = 0.5 * (back_x + mouth_x) + 0.16, 1.10, z1 + 0.25
    for i in range(10):
        a0 = 2 * math.pi * i / 10
        a1 = 2 * math.pi * (i + 1) / 10
        strut(dm, (wx + 0.18 * math.cos(a0), wy + 0.18 * math.sin(a0), wz),
              (wx + 0.18 * math.cos(a1), wy + 0.18 * math.sin(a1), wz), 0.018, 0.018, "brass", sides=6)
    for deg in (0, 60, 120):
        a = math.radians(deg)
        strut(dm, (wx - 0.18 * math.cos(a), wy - 0.18 * math.sin(a), wz),
              (wx + 0.18 * math.cos(a), wy + 0.18 * math.sin(a), wz), 0.013, 0.013, "brass-dark", sides=6)
    ellipsoid(dm, (wx, wy, wz), (0.045, 0.045, 0.028), "brass", segs=8, rings=4)

    # 2. Heavy riveted portal mouth frame + industrial intake CHOMPER TEETH & hazard lintel!
    for jz in (z0, z1):
        bevel_box(dm, (mouth_x - 0.04, 0.0, jz - 0.14), (mouth_x + 0.16, arch_h + 0.06, jz + 0.14), "doom-iron", bevel=0.012)
        for ry in (0.30, 0.66, 1.02, 1.38, 1.74, 2.04):
            ellipsoid(dm, (mouth_x + 0.165, ry, jz), (0.016, 0.022, 0.022), "brass-dark", segs=6, rings=3)
    bevel_box(dm, (mouth_x - 0.04, arch_h - 0.24, z0 - 0.14), (mouth_x + 0.22, arch_h + 0.04, z1 + 0.14), "doom-iron", bevel=0.012)
    for k in range(7):
        hz = z0 + 0.14 + k * 0.28
        rot_box(dm, (mouth_x + 0.22, arch_h - 0.10, hz), (0.022, 0.16, 0.12), (24, 0, 0), "platform-edge", bevel=0.002)
    # Jagged industrial iron SHREDDER / JAW TEETH hanging from the upper lintel over the belt!
    for k in range(6):
        tz = z0 + 0.24 + k * 0.295
        extrude_xy(
            dm,
            [(mouth_x + 0.02, arch_h - 0.22), (mouth_x + 0.18, arch_h - 0.22), (mouth_x + 0.11, arch_h - 0.46)],
            tz - 0.09,
            tz + 0.09,
            "iron-mid",
        )
        extrude_xy(
            dm,
            [(mouth_x + 0.06, arch_h - 0.36), (mouth_x + 0.14, arch_h - 0.36), (mouth_x + 0.11, arch_h - 0.48)],
            tz - 0.05,
            tz + 0.05,
            "brass",
        )
    # Heavy ribbed intake roller drum right at belt threshold (y = 0.05) eating the belt surface!
    strut(dm, (mouth_x + 0.06, 0.065, z0 + 0.14), (mouth_x + 0.06, 0.065, z1 - 0.12), 0.055, 0.055, "brass-dark", sides=10)

    # 3. Twin giant crimson BLAST DOORS swung wide open along the conveyor mouth like gaping jaws!
    #    Rear crimson leaf (hinged at z0, angled open toward +X / -Z so its crimson face shows boldly!)
    rot_box(dm, (mouth_x + 0.28, 1.07, z0 - 0.10), (0.62, 2.04, 0.11), (0, -28, 0), "doom-red", bevel=0.014)
    for py in (0.60, 1.50):
        rot_box(dm, (mouth_x + 0.30, py, z0 - 0.04), (0.42, 0.62, 0.032), (0, -28, 0), "doom-red-dark", bevel=0.008)
    for sy in (0.20, 1.06, 1.92):
        rot_box(dm, (mouth_x + 0.29, sy, z0 - 0.03), (0.60, 0.075, 0.028), (0, -28, 0), "doom-iron", bevel=0.005)
    strut(dm, (mouth_x + 0.50, 0.86, z0 + 0.06), (mouth_x + 0.50, 1.30, z0 + 0.06), 0.020, 0.020, "brass", sides=8)

    #    Front crimson leaf (hinged at z1, angled cleanly open forward-left so the glowing purple
    #    chasm and conveyor intake stay WIDE OPEN to cam_main!)
    rot_box(dm, (mouth_x + 0.12, 1.07, z1 + 0.22), (0.44, 2.04, 0.10), (0, 56, 0), "doom-red", bevel=0.014)
    for py in (0.60, 1.50):
        rot_box(dm, (mouth_x + 0.14, py, z1 + 0.25), (0.28, 0.60, 0.030), (0, 56, 0), "doom-red-dark", bevel=0.008)
    for sy in (0.20, 1.06, 1.92):
        rot_box(dm, (mouth_x + 0.13, sy, z1 + 0.25), (0.42, 0.070, 0.026), (0, 56, 0), "doom-iron", bevel=0.005)

    # 4. Swirling layered purple/violet mist pouring right out of the DOOM mouth onto the conveyor!
    for mx, my, mz, rx, ry, rz, col in (
        (mouth_x + 0.02, 0.14, zm - 0.45, 0.28, 0.12, 0.30, "doom-mist"),
        (mouth_x + 0.20, 0.12, zm + 0.02, 0.34, 0.14, 0.36, "doom-mist"),
        (mouth_x + 0.10, 0.11, zm + 0.48, 0.28, 0.11, 0.30, "doom-mist"),
        (mouth_x + 0.30, 0.24, zm - 0.22, 0.22, 0.12, 0.24, "doom-mist-light"),
        (mouth_x + 0.36, 0.20, zm + 0.26, 0.24, 0.11, 0.26, "doom-mist-light"),
        (mouth_x + 0.50, 0.08, zm - 0.05, 0.22, 0.08, 0.24, "doom-mist-light"),
    ):
        ellipsoid(dm, (mx, my, mz), (rx, ry, rz), col, segs=9, rings=4, smooth=False)

    # 5. Iconic bulb-lit crimson `DOOM` transom marquee mounted cleanly over the portal mouth
    #    at z = -1.10, x = -2.84 so all 4 letters ("DOOM") sit 100% uncropped inside cam_main!
    mq_x = mouth_x + 0.06
    mq_z = -1.10
    bevel_box(dm, (mq_x - 0.72, arch_h + 0.06, mq_z - 0.14), (mq_x + 0.72, arch_h + 0.72, mq_z + 0.18), "doom-iron", bevel=0.018)
    bevel_box(dm, (mq_x - 0.68, arch_h + 0.10, mq_z + 0.13), (mq_x + 0.68, arch_h + 0.68, mq_z + 0.21), "brass-dark", bevel=0.010)
    bevel_box(dm, (mq_x - 0.62, arch_h + 0.16, mq_z + 0.16), (mq_x + 0.62, arch_h + 0.62, mq_z + 0.23), "doom-red-dark", bevel=0.006)
    for bx in (-0.60, -0.40, -0.20, 0.0, 0.20, 0.40, 0.60):
        ellipsoid(dm, (mq_x + bx, arch_h + 0.67, mq_z + 0.215), (0.022, 0.022, 0.018), "bulbs", segs=6, rings=3)
        ellipsoid(dm, (mq_x + bx, arch_h + 0.11, mq_z + 0.215), (0.022, 0.022, 0.018), "bulbs", segs=6, rings=3)
    for by in (arch_h + 0.26, arch_h + 0.50):
        ellipsoid(dm, (mq_x - 0.67, by, mq_z + 0.215), (0.022, 0.022, 0.018), "bulbs", segs=6, rings=3)
        ellipsoid(dm, (mq_x + 0.67, by, mq_z + 0.215), (0.022, 0.022, 0.018), "bulbs", segs=6, rings=3)

    doom_lbl = room.sign("doom-lbl", "DOOM", "bulbs", 0.36, (mq_x, arch_h + 0.39, mq_z + 0.25), spacing=1.15)
    room.hotspot("doom", dm.finish("doom"), doom_lbl, strict=False)


def build_scrolling_feed_stations(room: Room, wall: float) -> None:
    """5 charming, sculptural, cleanly separated feed exhibits riding RIGHT ON THE MOVING CONVEYOR
    BELT alongside Paws (`fz = -1.18`, squarely on top of the belt `z in [-1.64, +0.02]`), heading
    straight into the gaping DOOM doorway! Horizontal extents are strictly spaced across the 7.7 m
    loop (`minX = -3.35 .. maxX = 4.35`) without overlapping."""
    fz = -1.18

    # ------------------------------------------------------------------
    # 1. `hit_grazers` at x = -1.70 (riding on the conveyor belt!)
    #    Weathered oak feeding trough + cute sheep & cow + ornate framed post plaque & vote arrows
    # ------------------------------------------------------------------
    gr = room.body()
    gx = -1.70

    # Twin wrought-iron stanchions supporting the framed post plaque behind the trough
    for sx in (gx - 0.42, gx + 0.30):
        strut(gr, (sx, 0.0, fz - 0.28), (sx, 1.32, fz - 0.28), 0.020, 0.018, "iron", sides=6)

    # Ornate brass-and-mahogany framed post plaque (shifted slightly left so vote arrows sit tight!)
    fx0, fx1 = gx - 0.56, gx + 0.38
    bevel_box(gr, (fx0, 1.24, fz - 0.36), (fx1, 2.38, fz - 0.24), "wood-dark", bevel=0.016)
    bevel_box(gr, (fx0 + 0.05, 1.29, fz - 0.27), (fx1 - 0.05, 2.33, fz - 0.21), "brass", bevel=0.008)
    bevel_box(gr, (fx0 + 0.09, 1.33, fz - 0.23), (fx1 - 0.09, 2.29, fz - 0.19), "cream", bevel=0.005)
    # Charming miniature landscape photo inside the post frame (teal dusk sky, warm sun, hills!)
    bevel_box(gr, (fx0 + 0.13, 1.54, fz - 0.20), (fx1 - 0.13, 2.20, fz - 0.175), "teal-dark", bevel=0.003)
    bevel_box(gr, (fx0 + 0.13, 1.54, fz - 0.185), (fx1 - 0.13, 1.76, fz - 0.165), "grass", bevel=0.003)
    extrude_xy(gr, [(fx0 + 0.14, 1.75), (fx0 + 0.42, 1.98), (fx0 + 0.68, 1.75)], fz - 0.182, fz - 0.162, "tile-teal")
    extrude_xy(gr, [(fx0 + 0.34, 1.75), (fx1 - 0.22, 1.92), (fx1 - 0.14, 1.75)], fz - 0.178, fz - 0.160, "grass-light")
    ellipsoid(gr, (fx0 + 0.28, 2.04, fz - 0.165), (0.072, 0.072, 0.018), "bulbs", segs=10, rings=4)
    # Tiny avatar circle + caption bars below the photo
    ellipsoid(gr, (fx0 + 0.20, 1.43, fz - 0.175), (0.044, 0.044, 0.014), "tile-oxblood", segs=8, rings=3)
    bevel_box(gr, (fx0 + 0.28, 1.44, fz - 0.18), (fx1 - 0.20, 1.48, fz - 0.165), "iron-mid", bevel=0.002)
    bevel_box(gr, (fx0 + 0.28, 1.38, fz - 0.18), (fx1 - 0.34, 1.415, fz - 0.165), "slate", bevel=0.002)

    # Compact Upvote / Downvote plaques mounted neatly on the right edge (max x = gx + 0.59)
    add_vote_arrows(gr, gx + 0.49, 1.80, fz - 0.26, scale=0.72)

    # Rustic weathered oak grazing trough with iron corner bands & splayed legs
    bevel_box(gr, (gx - 0.54, 0.38, fz - 0.10), (gx + 0.54, 0.74, fz + 0.28), "wood-warm", bevel=0.012)
    bevel_box(gr, (gx - 0.57, 0.68, fz - 0.13), (gx + 0.57, 0.77, fz + 0.31), "wood", bevel=0.010)
    for bx in (gx - 0.46, gx, gx + 0.46):
        bevel_box(gr, (bx - 0.022, 0.37, fz - 0.12), (bx + 0.022, 0.76, fz + 0.30), "iron", bevel=0.004)
    for lx in (gx - 0.44, gx + 0.44):
        strut(gr, (lx, 0.0, fz - 0.04), (lx, 0.40, fz - 0.04), 0.038, 0.034, "wood-dark", sides=6)
        strut(gr, (lx, 0.0, fz + 0.22), (lx, 0.40, fz + 0.22), 0.038, 0.034, "wood-dark", sides=6)
    # Glowing teal "feed" trough surface + little tilted mini post cards being chewed!
    bevel_box(gr, (gx - 0.48, 0.73, fz - 0.04), (gx + 0.48, 0.79, fz + 0.22), "screen-glow", bevel=0.006)
    for cx_off, yaw, col in ((-0.26, -14, "poster-bg"), (0.04, 8, "red"), (0.30, 16, "gold")):
        rot_box(gr, (gx + cx_off, 0.80, fz + 0.10), (0.11, 0.022, 0.12), (16, yaw, 0), col, bevel=0.003)

    # Cute sculpted mesmerized SHEEP (left)
    sx, sz = gx - 0.28, fz - 0.04
    ellipsoid(gr, (sx, 0.96, sz - 0.14), (0.20, 0.19, 0.22), "sheep-wool", segs=9, rings=4, smooth=False)
    ellipsoid(gr, (sx - 0.08, 1.02, sz - 0.08), (0.13, 0.13, 0.12), "sheep-wool", segs=8, rings=4, smooth=False)
    ellipsoid(gr, (sx + 0.09, 1.02, sz - 0.08), (0.13, 0.13, 0.12), "sheep-wool", segs=8, rings=4, smooth=False)
    ellipsoid(gr, (sx, 1.12, sz + 0.04), (0.11, 0.10, 0.10), "sheep-wool", segs=8, rings=4, smooth=False)  # wool puff tuft
    ellipsoid(gr, (sx, 1.02, sz + 0.07), (0.105, 0.105, 0.125), "iron-mid", segs=8, rings=4, smooth=False)
    for side in (-1, 1):
        # Floppy sheep ears & wide mesmerized eyes
        rot_box(gr, (sx + side * 0.125, 1.03, sz + 0.05), (0.09, 0.036, 0.042), (0, 0, -24 * side), "iron-mid", bevel=0.006)
        ellipsoid(gr, (sx + side * 0.05, 1.045, sz + 0.165), (0.028, 0.028, 0.016), "bulbs", segs=6, rings=3)
        ellipsoid(gr, (sx + side * 0.05, 1.045, sz + 0.178), (0.012, 0.012, 0.010), "iron", segs=6, rings=3)

    # Cute sculpted mesmerized spotted COW (right)
    cx, cz = gx + 0.28, fz - 0.04
    ellipsoid(gr, (cx, 0.96, cz - 0.14), (0.19, 0.19, 0.22), "cream", segs=9, rings=4, smooth=False)
    ellipsoid(gr, (cx + 0.09, 1.03, cz - 0.12), (0.09, 0.08, 0.10), "cow-spot", segs=7, rings=3, smooth=False)
    ellipsoid(gr, (cx, 1.04, cz + 0.04), (0.12, 0.12, 0.13), "cream", segs=8, rings=4, smooth=False)
    bevel_box(gr, (cx - 0.095, 0.92, cz + 0.12), (cx + 0.095, 1.03, cz + 0.24), "spam-pink", bevel=0.016)
    for side in (-1, 1):
        # Little curved brass horns + spotted ears + glazed eyes
        strut(gr, (cx + side * 0.075, 1.13, cz + 0.03), (cx + side * 0.125, 1.22, cz + 0.05), 0.020, 0.008, "brass", sides=6)
        rot_box(gr, (cx + side * 0.14, 1.06, cz + 0.02), (0.08, 0.035, 0.04), (0, 0, -18 * side), "cow-spot", bevel=0.006)
        ellipsoid(gr, (cx + side * 0.055, 1.07, cz + 0.145), (0.026, 0.026, 0.015), "bulbs", segs=6, rings=3)
        ellipsoid(gr, (cx + side * 0.055, 1.07, cz + 0.158), (0.012, 0.012, 0.010), "iron", segs=6, rings=3)
        ellipsoid(gr, (cx + side * 0.036, 0.97, cz + 0.238), (0.014, 0.014, 0.010), "iron", segs=6, rings=3)

    room.hotspot("grazers", gr.finish("grazers"), strict=False)

    # ------------------------------------------------------------------
    # 2. `hit_thread` at x = -0.35 (riding on the conveyor belt!)
    #    Giant turned wooden bobbin/spool of coiled violet yarn + needle + "THREAD" plaque
    # ------------------------------------------------------------------
    th = room.body()
    tx = -0.35
    # Heavy cast-iron & brass spindle stand foot + turned lower timber flange
    lathe(th, tx, fz, [(0.0, 0.34), (0.05, 0.32), (0.09, 0.24)], "iron", sides=14, smooth=False)
    lathe(th, tx, fz, [(0.08, 0.36), (0.14, 0.36), (0.18, 0.25)], "wood-dark", sides=16)
    # Coiled layered violet yarn body (alternating ridge/groove profile for tactile wound texture!)
    prof = []
    for k in range(8):
        y0 = 0.18 + k * 0.10
        prof.extend([(y0, 0.24), (y0 + 0.05, 0.295), (y0 + 0.096, 0.248)])
    lathe(th, tx, fz, prof, "yarn-violet", sides=16, smooth=False)
    # Contrasting recessed dark yarn wrap rings for extra graphic depth
    for k in (1, 3, 5, 7):
        yk = 0.18 + k * 0.10
        lathe(th, tx, fz, [(yk - 0.012, 0.252), (yk + 0.012, 0.252)], "yarn-dark", sides=14, smooth=False)
    # Turned upper timber flange + brass rim cap + little tilted brass darning needle tucked on top!
    lathe(th, tx, fz, [(0.98, 0.25), (1.03, 0.36), (1.10, 0.35), (1.12, 0.26)], "wood-warm", sides=16)
    lathe(th, tx, fz, [(1.10, 0.11), (1.16, 0.09), (1.20, 0.04)], "brass", sides=12)
    strut(th, (tx + 0.08, 1.08, fz + 0.06), (tx + 0.22, 1.44, fz - 0.04), 0.016, 0.005, "brass", sides=6)
    ellipsoid(th, (tx + 0.23, 1.46, fz - 0.05), (0.022, 0.032, 0.012), "iron", segs=8, rings=3)
    # Framed cream-and-brass enamel belly label reading "THREAD"
    bevel_box(th, (tx - 0.29, 0.44, fz + 0.25), (tx + 0.29, 0.72, fz + 0.31), "brass-dark", bevel=0.008)
    bevel_box(th, (tx - 0.26, 0.47, fz + 0.29), (tx + 0.26, 0.69, fz + 0.33), "poster-bg", bevel=0.006)
    # Compact curling unravelling yarn tail looping leftward toward DOOM (stops safely at x - 0.40)
    tail_pts = [
        (tx - 0.22, 0.30, fz + 0.20),
        (tx - 0.34, 0.12, fz + 0.26),
        (tx - 0.38, 0.04, fz + 0.16),
        (tx - 0.24, 0.03, fz + 0.30),
        (tx - 0.40, 0.03, fz + 0.36),
    ]
    for a, b in zip(tail_pts, tail_pts[1:]):
        strut(th, a, b, 0.022, 0.022, "yarn-violet", sides=6)
    th_lbl = room.sign("thread-lbl", "THREAD", "iron", 0.11, (tx, 0.58, fz + 0.345), spacing=1.10)
    room.hotspot("thread", th.finish("thread"), th_lbl, strict=False)

    # ------------------------------------------------------------------
    # 3. `hit_hashtag` at x = 0.95 (riding on the conveyor belt!)
    #    Glowing `#` neon metro lightbox pedestal frame + vote arrows
    # ------------------------------------------------------------------
    hg = room.body()
    hx = 0.95
    # Cast-iron pedestal base + twin fluted brass stanchions
    lathe(hg, hx - 0.28, fz - 0.24, [(0.0, 0.14), (0.06, 0.09)], "iron", sides=10, smooth=False)
    lathe(hg, hx + 0.18, fz - 0.24, [(0.0, 0.14), (0.06, 0.09)], "iron", sides=10, smooth=False)
    for sx in (hx - 0.28, hx + 0.18):
        strut(hg, (sx, 0.05, fz - 0.24), (sx, 0.94, fz - 0.24), 0.030, 0.026, "brass-dark", sides=8)
    # Ornate dark-iron & brass bevelled lightbox frame (x: hx - 0.52 .. hx + 0.38)
    lx0, lx1 = hx - 0.52, hx + 0.38
    bevel_box(hg, (lx0, 0.92, fz - 0.34), (lx1, 2.38, fz - 0.14), "iron", bevel=0.016)
    bevel_box(hg, (lx0 + 0.05, 0.97, fz - 0.18), (lx1 - 0.05, 2.33, fz - 0.11), "brass", bevel=0.008)
    # Deep teal-black enamel backing recessed behind the glowing neon `#` bars
    bevel_box(hg, (lx0 + 0.09, 1.01, fz - 0.14), (lx1 - 0.09, 2.29, fz - 0.09), "tunnel-deep", bevel=0.005)
    # Tiny brass corner rivets on the lightbox bezel
    for rx in (lx0 + 0.03, lx1 - 0.03):
        for ry in (0.95, 2.35):
            ellipsoid(hg, (rx, ry, fz - 0.125), (0.018, 0.018, 0.014), "bulbs", segs=6, rings=3)
    # Bold glowing `#` neon tube bars slightly canted like a real vintage neon sign!
    mx = 0.5 * (lx0 + lx1)
    for off in (-0.11, 0.11):
        rot_box(hg, (mx + off, 1.66, fz - 0.05), (0.062, 0.72, 0.044), (0, 0, -8), "screen-glow", bevel=0.008)
        rot_box(hg, (mx, 1.66 + off, fz - 0.05), (0.60, 0.062, 0.044), (0, 0, 0), "screen-glow", bevel=0.008)
    # Little neon standoffs pinning the glowing glass to the dark enamel panel
    for px, py in ((mx - 0.12, 1.94), (mx + 0.12, 1.94), (mx - 0.12, 1.38), (mx + 0.12, 1.38)):
        strut(hg, (px, py, fz - 0.10), (px, py, fz - 0.05), 0.012, 0.012, "iron-mid", sides=6)

    # Compact Upvote / Downvote plaques tucked right on the lightbox right edge (max x = hx + 0.55)
    add_vote_arrows(hg, hx + 0.48, 1.66, fz - 0.20, scale=0.72)
    room.hotspot("hashtag", hg.finish("hashtag"), strict=False)

    # ------------------------------------------------------------------
    # 4. `hit_stories` at x = 2.25 (riding on the conveyor belt!)
    #    Radially symmetric rotating brass carousel bookstall "STORIES" rack!
    #    (Four-sided crown header so "STORIES" reads cleanly as Three.js spins it!)
    # ------------------------------------------------------------------
    st = room.body()
    rx = 2.25
    lathe(st, rx, fz, [(0.0, 0.34), (0.06, 0.30), (0.12, 0.18), (0.18, 0.09)], "iron", sides=14, smooth=False)
    lathe(st, rx, fz, [(0.16, 0.08), (0.20, 0.06)], "brass", sides=12)
    strut(st, (rx, 0.18, fz), (rx, 2.08, fz), 0.036, 0.032, "brass", sides=12)

    # Two tiered mahogany-and-brass book carousel racks with 8 colorful hardbound storybooks!
    tier_palettes = (
        ("red", "book-blue", "gold", "yarn-violet"),
        ("tile-teal", "book-sage", "clay", "poster-bg"),
    )
    for tier_y, cols in zip((0.52, 1.12), tier_palettes):
        # Octagonal-feeling wooden base tray + delicate brass rim rail
        bevel_box(st, (rx - 0.30, tier_y - 0.035, fz - 0.30), (rx + 0.30, tier_y + 0.025, fz + 0.30), "wood-dark", bevel=0.010)
        bevel_box(st, (rx - 0.32, tier_y + 0.085, fz - 0.32), (rx + 0.32, tier_y + 0.105, fz + 0.32), "brass", bevel=0.005)
        bevel_box(st, (rx - 0.21, tier_y + 0.02, fz - 0.21), (rx + 0.21, tier_y + 0.44, fz + 0.21), "wood", bevel=0.008)
        # 4 faced storybooks with cream page blocks & contrasting gold spine bands!
        for dx_b, dz_b, col in (
            (0.0, 0.245, cols[0]),
            (0.0, -0.245, cols[1]),
            (0.245, 0.0, cols[2]),
            (-0.245, 0.0, cols[3]),
        ):
            if abs(dz_b) > 0:
                bevel_box(st, (rx - 0.135, tier_y + 0.03, fz + dz_b - 0.034), (rx + 0.135, tier_y + 0.43, fz + dz_b + 0.034), col, bevel=0.006)
                bevel_box(st, (rx - 0.10, tier_y + 0.26, fz + dz_b - 0.037), (rx + 0.10, tier_y + 0.34, fz + dz_b + 0.037), "cream", bevel=0.002)
                bevel_box(st, (rx - 0.10, tier_y + 0.14, fz + dz_b - 0.037), (rx + 0.10, tier_y + 0.17, fz + dz_b + 0.037), "brass", bevel=0.002)
            else:
                bevel_box(st, (rx + dx_b - 0.034, tier_y + 0.03, fz - 0.135), (rx + dx_b + 0.034, tier_y + 0.43, fz + 0.135), col, bevel=0.006)
                bevel_box(st, (rx + dx_b - 0.037, tier_y + 0.26, fz - 0.10), (rx + dx_b + 0.037, tier_y + 0.34, fz + 0.10), "cream", bevel=0.002)
                bevel_box(st, (rx + dx_b - 0.037, tier_y + 0.14, fz - 0.10), (rx + dx_b + 0.037, tier_y + 0.17, fz + 0.10), "brass", bevel=0.002)

    # 4-sided scalloped oxblood-and-brass crown header drum + sculpted finial
    bevel_box(st, (rx - 0.26, 1.72, fz - 0.26), (rx + 0.26, 1.98, fz + 0.26), "tile-oxblood", bevel=0.012)
    bevel_box(st, (rx - 0.28, 1.70, fz - 0.28), (rx + 0.28, 1.74, fz + 0.28), "brass", bevel=0.006)
    bevel_box(st, (rx - 0.28, 1.96, fz - 0.28), (rx + 0.28, 2.00, fz + 0.28), "brass", bevel=0.006)
    lathe(st, rx, fz, [(1.99, 0.09), (2.04, 0.045), (2.08, 0.032)], "brass", sides=10)
    ellipsoid(st, (rx, 2.13, fz), (0.068, 0.068, 0.068), "brass", segs=10, rings=5)

    # Four-sided "STORIES" sign labels so the rotating rack stays legible from every angle!
    st_signs = [
        room.sign("stories-lbl-f", "STORIES", "bulbs", 0.095, (rx, 1.85, fz + 0.275), turn=(0, 0, 0), spacing=1.08),
        room.sign("stories-lbl-b", "STORIES", "bulbs", 0.095, (rx, 1.85, fz - 0.275), turn=(0, 180, 0), spacing=1.08),
        room.sign("stories-lbl-r", "STORIES", "bulbs", 0.095, (rx + 0.275, 1.85, fz), turn=(0, 90, 0), spacing=1.08),
        room.sign("stories-lbl-l", "STORIES", "bulbs", 0.095, (rx - 0.275, 1.85, fz), turn=(0, -90, 0), spacing=1.08),
    ]
    room.hotspot("stories", st.finish("stories"), *st_signs, strict=False)

    # ------------------------------------------------------------------
    # 5. `hit_suggested` at x = 3.55 (riding on the conveyor belt!)
    #    Classic vintage backlit London Underground metro ad poster stand!
    # ------------------------------------------------------------------
    sg = room.body()
    sx = 3.55
    lathe(sg, sx, fz - 0.14, [(0.0, 0.28), (0.06, 0.24), (0.12, 0.12)], "iron", sides=12, smooth=False)
    lathe(sg, sx, fz - 0.14, [(0.11, 0.10), (0.16, 0.065)], "brass", sides=10)
    strut(sg, (sx, 0.14, fz - 0.14), (sx, 0.88, fz - 0.14), 0.042, 0.036, "iron", sides=10)

    # Moulded oxblood-and-brass metro poster cabinet + overhanging brass lamp canopy hood
    bevel_box(sg, (sx - 0.46, 0.86, fz - 0.24), (sx + 0.46, 2.28, fz - 0.04), "tile-oxblood", bevel=0.016)
    bevel_box(sg, (sx - 0.48, 2.24, fz - 0.26), (sx + 0.48, 2.34, fz + 0.04), "brass", bevel=0.012)
    bevel_box(sg, (sx - 0.41, 0.92, fz - 0.07), (sx + 0.41, 2.20, fz - 0.01), "brass", bevel=0.008)
    # Warm backlit poster sheet with subtle metro border stripes
    bevel_box(sg, (sx - 0.37, 0.96, fz - 0.03), (sx + 0.37, 2.16, fz + 0.01), "bulbs", bevel=0.006)
    bevel_box(sg, (sx - 0.33, 1.04, fz + 0.002), (sx + 0.33, 1.12, fz + 0.018), "tile-teal", bevel=0.002)
    bevel_box(sg, (sx - 0.33, 2.00, fz + 0.002), (sx + 0.33, 2.08, fz + 0.018), "tile-teal", bevel=0.002)
    # Tiny warm canopy light bulbs underneath the top brass hood
    for bx in (-0.26, 0.0, 0.26):
        ellipsoid(sg, (sx + bx, 2.22, fz + 0.02), (0.022, 0.022, 0.018), "lamp-glow", segs=6, rings=3)
    # Tiny oxblood arrow diamond motif under "FOR YOU"
    extrude_xy(sg, [(sx, 1.24), (sx + 0.09, 1.32), (sx, 1.40), (sx - 0.09, 1.32)], fz + 0.002, fz + 0.020, "tile-oxblood")

    s1 = room.sign("suggested-1", "SUGGESTED", "iron", 0.115, (sx, 1.78, fz + 0.025), spacing=1.08)
    s2 = room.sign("suggested-2", "FOR YOU", "tile-oxblood", 0.12, (sx, 1.54, fz + 0.025), spacing=1.12)
    room.hotspot("suggested", sg.finish("suggested"), s1, s2, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(walkable_z=(-0.82, -0.10))
    room = Room("timeline", COLOURS, content=fallback)
    body = room.body()
    wall = build_metro_concourse_and_belt(room, body)
    body.finish("timeline")

    build_doom_doors(room, wall)
    build_scrolling_feed_stations(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
