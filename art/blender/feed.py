"""The Bird Place (`scene/feed`, rebuilt as a real Punland park square with Twitter quirks):
An atmospheric Indie Dusk cobbled square where town meets park:
- Left backdrop: Weathered red-brick & cream-stucco terrace house with warm amber mullioned
  windows, stone sills, cornice trim, slate roof, timber shop/square plaque ("THE BIRD PLACE"),
  wrought-iron wall lantern, and potted boxwood planters.
- Center-back backdrop: Low stone balustrade & wrought-iron park railings opening onto a dusk
  park with layered sculpted plane trees, a carved stone birdbath fountain, distant city spires in
  twilight haze, Victorian wrought-iron streetlamps, and warm festoon string lights.
- Quirks woven naturally into the real square: ornate oversized blue birdhouses mounted atop the
  lampposts and nestled in the trees, telephone wires draped from the brick eaves lined with
  plump chattering bluebirds, a weathered soapbox + brass megaphone at Speakers' Corner
  (`hit_speakers-corner`), and an oak-and-slate parish noticeboard (`hit_noticeboard`) covered in
  140-character sticky notes.
- Right corner (two states toggled by `page-made`):
  - Before creating the page (`hit_create-page`): an unclaimed cobbled/turf corner plot with a
    weathered wooden "CLAIM PLOT / NEW PAGE" stake sign, stacked timber fence pickets, and a
    wooden mallet waiting for Paws.
  - After creating the page (`hit_page`, `hit_likes`, `hit_troll`): Paws's fenced allotment Band
    Page with `band-name` marquee, `follower-sub`, 4 Polaroid holders aligned to
    `PAGE_FRAME_XS = [0.76, 1.36, 1.96, 2.56]` at `PAGE_FRAME_Y = 1.28`, mechanical brass heart
    tally counter (`hit_likes`), and a grumpy moss-green comment troll peeking under the fence
    (`hit_troll`).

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
    bevel_box,
    ellipsoid,
    extrude_xy,
    heart_outline,
    lathe,
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

# Indie Dusk real-place palette harmonized with high-street.py & opening.py, plus bird-square quirks
COLOURS = {
    **ONLINE_COLOURS,
    # Dusk sky & distant city silhouettes
    "sky-dusk": "#2F354C",
    "sky-horizon": "#5B5A76",
    "city-far": "#4C4E68",
    "city-mid": "#3D4158",
    # Cobbled square & stonework
    "pavement": "#5E5A62",
    "pavement-alt": "#55515B",
    "paving-joints": "#46424C",
    "kerb": "#4A464E",
    "stone": "#A69D8C",
    "stone-shade": "#847D70",
    "stone-dark": "#656058",
    # Left brick & stucco townhouse
    "brick": "#6E4038",
    "brick-warm": "#7E4B40",
    "mortar": "#58322B",
    "stucco": "#96805F",
    "stucco-trim": "#ABA08E",
    "roof-slate": "#383B46",
    "fascia": "#1C2B24",
    "window-glow": "#E8B566",
    "window-inner": "#D49B4C",
    "window-frame": "#C9C0AE",
    "curtain": "#B37E3E",
    "dark-pane": "#2B364C",
    "iron": "#1E2026",
    "iron-teal": "#3D6A64",
    # Dusk park foliage & earth
    "park-grass": "#354B3A",
    "park-grass-lit": "#455E47",
    "foliage-dark": "#263B32",
    "foliage-mid": "#345243",
    "foliage-lit": "#486B55",
    "trunk": "#4A362A",
    "terracotta": "#9C553E",
    # Twitter / bird quirks
    "bird-blue": "#4F91CC",
    "bird-dark": "#33638F",
    "birdhouse-blue": "#467EA8",
    "birdhouse-roof": "#2E4F6B",
    "troll-green": "#5D874E",
    "troll-dark": "#3D5B34",
    # Day/Light mode sun & sunny sky (toggled on by the Day/Night button!)
    "sky-day-top": "#6FB7E8",
    "sky-day-low": "#C8E8F8",
    "sun-gold": "#FFD84D",
    "sun-ray": "#FFF099",
}


def _blue_bird(body, x: float, y: float, z: float, facing: float = 1.0, scale: float = 0.9) -> None:
    """Sculpted plump bluebird with tail, wing tuft, and golden beak."""
    s = scale
    ellipsoid(body, (x, y + 0.068 * s, z), (0.082 * s, 0.062 * s, 0.058 * s), "bird-blue", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + facing * 0.062 * s, y + 0.130 * s, z), (0.048 * s, 0.046 * s, 0.044 * s), "bird-blue", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - facing * 0.015 * s, y + 0.072 * s, z + 0.052 * s), (0.046 * s, 0.032 * s, 0.018 * s), "bird-dark", segs=6, rings=3, smooth=False)
    strut(body, (x - facing * 0.058 * s, y + 0.068 * s, z), (x - facing * 0.155 * s, y + 0.042 * s, z), 0.028 * s, 0.011 * s, "bird-dark", sides=5)
    strut(body, (x + facing * 0.098 * s, y + 0.130 * s, z), (x + facing * 0.160 * s, y + 0.120 * s, z), 0.015 * s, 0.005 * s, "gold", sides=5)


def _birdhouse(body, x: float, y: float, z: float, scale: float = 1.0, yaw: float = 0.0) -> None:
    """Quirky painted blue wooden birdhouse with pitched roof, perch peg, and round entry hole."""
    s = scale
    bevel_box(body, (x - 0.17 * s, y, z - 0.15 * s), (x + 0.17 * s, y + 0.34 * s, z + 0.15 * s), "birdhouse-blue", bevel=0.010 * s)
    bevel_box(body, (x - 0.21 * s, y - 0.03 * s, z - 0.18 * s), (x + 0.21 * s, y + 0.01 * s, z + 0.18 * s), "birdhouse-roof", bevel=0.008 * s)
    extrude_xy(
        body,
        [(x - 0.24 * s, y + 0.32 * s), (x + 0.24 * s, y + 0.32 * s), (x, y + 0.56 * s)],
        z - 0.19 * s,
        z + 0.19 * s,
        "birdhouse-roof",
    )
    # Dark round entry hole & tiny perch peg
    ellipsoid(body, (x, y + 0.21 * s, z + 0.150 * s), (0.048 * s, 0.048 * s, 0.015 * s), "iron", segs=8, rings=4)
    strut(body, (x, y + 0.11 * s, z + 0.14 * s), (x, y + 0.105 * s, z + 0.24 * s), 0.012 * s, 0.010 * s, "wood-warm", sides=6)


def _lamppost(body, x: float, z: float, height: float = 3.05, with_birdhouse: bool = True) -> None:
    """Victorian cast-iron streetlamp with warm lantern glow and a cheeky rooftop birdhouse."""
    lathe(
        body,
        x,
        z,
        [(0.0, 0.16), (0.14, 0.14), (0.48, 0.085), (0.62, 0.068), (2.25, 0.044), (2.45, 0.068), (2.52, 0.048)],
        "iron",
        sides=10,
    )
    # Four-sided lantern cage & glowing amber glass
    ly0, ly1 = 2.52, 2.94
    bevel_box(body, (x - 0.11, ly0, z - 0.11), (x + 0.11, ly0 + 0.05, z + 0.11), "iron", bevel=0.008)
    bevel_box(body, (x - 0.095, ly0 + 0.05, z - 0.095), (x + 0.095, ly1 - 0.04, z + 0.095), "bulbs", bevel=0.008)
    for sx in (-1, 1):
        for sz in (-1, 1):
            strut(body, (x + sx * 0.105, ly0 + 0.04, z + sz * 0.105), (x + sx * 0.135, ly1 - 0.02, z + sz * 0.135), 0.012, 0.012, "iron", sides=5)
    lathe(body, x, z, [(ly1 - 0.03, 0.17), (ly1 + 0.10, 0.07), (ly1 + 0.16, 0.02)], "iron", sides=8)
    if with_birdhouse:
        # Side bracket holding a bluebird apartment house right below the lantern!
        strut(body, (x, 2.28, z), (x + 0.28, 2.32, z), 0.018, 0.015, "iron", sides=6)
        _birdhouse(body, x + 0.34, 2.22, z, scale=0.72)


def _park_tree(body, x: float, z: float, height: float = 3.6, crown_r: float = 1.05) -> None:
    """Sculpted dusk plane/oak tree with organic branching trunk and layered low-poly canopy."""
    strut(body, (x, 0.0, z), (x + 0.04, height * 0.52, z), 0.17, 0.10, "trunk", sides=7)
    strut(body, (x + 0.03, height * 0.45, z), (x - 0.38, height * 0.72, z + 0.08), 0.08, 0.045, "trunk", sides=6)
    strut(body, (x + 0.03, height * 0.48, z), (x + 0.42, height * 0.75, z - 0.05), 0.08, 0.045, "trunk", sides=6)
    # Layered canopy puffs (dark under-crown, mid body, warm-lit upper-left cap)
    ellipsoid(body, (x, height * 0.76, z), (crown_r * 0.95, crown_r * 0.56, crown_r * 0.78), "foliage-dark", segs=9, rings=5, smooth=False)
    ellipsoid(body, (x - 0.42 * crown_r, height * 0.80, z + 0.12), (crown_r * 0.62, crown_r * 0.48, crown_r * 0.58), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + 0.40 * crown_r, height * 0.82, z - 0.08), (crown_r * 0.60, crown_r * 0.46, crown_r * 0.56), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - 0.12 * crown_r, height * 0.96, z + 0.10), (crown_r * 0.68, crown_r * 0.45, crown_r * 0.60), "foliage-lit", segs=8, rings=4, smooth=False)


def _mullioned_window(body, cx: float, cy: float, z: float, w: float = 0.84, h: float = 1.06, lit: bool = True) -> None:
    """Real townhouse window with projecting stone sill, lintel, warm glowing amber pane, curtains, and mullions."""
    # Stone sill & lintel
    bevel_box(body, (cx - w * 0.58, cy - h * 0.54, z - 0.02), (cx + w * 0.58, cy - h * 0.45, z + 0.12), "stone", bevel=0.010)
    bevel_box(body, (cx - w * 0.56, cy + h * 0.47, z - 0.02), (cx + w * 0.56, cy + h * 0.56, z + 0.10), "stone", bevel=0.010)
    # Warm glowing amber glass pane in front of brick face (not occluded by frame!)
    pane_col = "bulbs" if lit else "dark-pane"
    bevel_box(body, (cx - w * 0.46, cy - h * 0.44, z - 0.01), (cx + w * 0.46, cy + h * 0.44, z + 0.038), pane_col, bevel=0.004)
    if lit:
        # Warm golden inner window tone + curtains framing left & right edges
        bevel_box(body, (cx - w * 0.44, cy - h * 0.42, z + 0.036), (cx + w * 0.44, cy + h * 0.42, z + 0.044), "window-glow", bevel=0.002)
        bevel_box(body, (cx - w * 0.44, cy - h * 0.42, z + 0.042), (cx - w * 0.27, cy + h * 0.42, z + 0.056), "curtain", bevel=0.004)
        bevel_box(body, (cx + w * 0.27, cy - h * 0.42, z + 0.042), (cx + w * 0.44, cy + h * 0.42, z + 0.056), "curtain", bevel=0.004)
    # 4-piece outer cream frame bars around the glass + cross mullions
    fw = 0.055
    bevel_box(body, (cx - w * 0.52, cy - h * 0.48, z + 0.02), (cx - w * 0.52 + fw, cy + h * 0.48, z + 0.072), "window-frame", bevel=0.005)
    bevel_box(body, (cx + w * 0.52 - fw, cy - h * 0.48, z + 0.02), (cx + w * 0.52, cy + h * 0.48, z + 0.072), "window-frame", bevel=0.005)
    bevel_box(body, (cx - w * 0.52, cy + h * 0.48 - fw, z + 0.02), (cx + w * 0.52, cy + h * 0.48, z + 0.072), "window-frame", bevel=0.005)
    bevel_box(body, (cx - w * 0.52, cy - h * 0.48, z + 0.02), (cx + w * 0.52, cy - h * 0.48 + fw, z + 0.072), "window-frame", bevel=0.005)
    bevel_box(body, (cx - 0.022, cy - h * 0.44, z + 0.046), (cx + 0.022, cy + h * 0.44, z + 0.070), "window-frame", bevel=0.004)
    bevel_box(body, (cx - w * 0.46, cy - 0.022, z + 0.046), (cx + w * 0.46, cy + 0.022, z + 0.070), "window-frame", bevel=0.004)


def build_real_park_square(room: Room, body) -> float:
    """Real cobbled Punland dusk park square: historic brick terrace on the left, stone
    balustrade & lush park with trees and birdbath across the back, distant dusk skyline,
    festoon lights, Victorian lampposts with birdhouses, and chattering bluebirds on wires."""
    lens = room.lens
    wall = lens.depth_at(496)
    left, right = room.sides(wall)
    left -= 2.2
    right += 2.2
    back_shell = wall - 7.8
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 2.2

    # 1. Cobbled stone courtyard floor at y = 0 + apron behind camera (zero void!)
    room.floor([(-14, wall - 1.5), (14, wall - 1.5), (14, FRONT), (-14, FRONT)], "pavement")
    body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, 5.8), (-14, 0, 5.8)], "pavement", UP)
    # Alternating flagstone bands & paving joints for grounded tactile paving
    for ix in range(-7, 8):
        x0 = ix * 0.72
        if ix % 2 == 0:
            body.plate([(x0, 0.001, wall - 1.4), (x0 + 0.70, 0.001, wall - 1.4),
                        (x0 + 0.70, 0.001, -0.18), (x0, 0.001, -0.18)], "pavement-alt", UP)
        body.plate([(x0 - 0.014, 0.002, wall - 1.4), (x0 + 0.014, 0.002, wall - 1.4),
                    (x0 + 0.014, 0.002, FRONT), (x0 - 0.014, 0.002, FRONT)], "paving-joints", UP)
    for pz in (wall - 1.15, wall - 0.55, -0.62, -0.16):
        body.plate([(left, 0.002, pz - 0.014), (right, 0.002, pz - 0.014),
                    (right, 0.002, pz + 0.014), (left, 0.002, pz + 0.014)], "paving-joints", UP)
    # Front stone kerb lip
    bevel_box(body, (-9.0, -0.02, -0.06), (9.0, 0.025, 0.04), "kerb", bevel=0.008)

    # 2. Closed Indie Dusk sky dome/shell + distant twilight Punland skyline
    room.shell(body, left, right, back_shell, ceil_y, "sky-dusk", floor="park-grass", ceiling="sky-dusk")
    # Warm lower twilight horizon band
    body.plate([(left, 0.0, back_shell + 0.05), (right, 0.0, back_shell + 0.05),
                (right, 2.8, back_shell + 0.05), (left, 2.8, back_shell + 0.05)], "sky-horizon", (0, 0, 1))
    # Distant silhouetted Punland rooftops & church spires across the park
    for bx0, bx1, bh, spire, col in (
        (-5.8, -4.1, 2.7, False, "city-far"),
        (-4.0, -2.5, 3.1, True, "city-mid"),
        (-2.3, -0.9, 2.5, False, "city-far"),
        (-0.8, 0.6, 2.9, False, "city-mid"),
        (0.7, 2.2, 3.3, True, "city-far"),
        (2.3, 3.9, 2.6, False, "city-mid"),
        (4.0, 5.8, 3.0, False, "city-far"),
    ):
        bz = back_shell + (0.6 if col == "city-far" else 1.2)
        bevel_box(body, (bx0, 0.0, bz - 0.3), (bx1, bh, bz + 0.3), col, bevel=0.02)
        if spire:
            mx = 0.5 * (bx0 + bx1)
            extrude_xy(body, [(mx - 0.36, bh), (mx + 0.36, bh), (mx, bh + 1.15)], bz - 0.25, bz + 0.25, col)

    # 3. Park ground behind the square balustrade (lush dusk lawn + stone path)
    park_z = wall - 1.50
    body.plate([(left, 0.01, back_shell), (right, 0.01, back_shell),
                (right, 0.01, park_z), (left, 0.01, park_z)], "park-grass", UP)
    body.plate([(-2.8, 0.015, back_shell + 1.5), (3.8, 0.015, back_shell + 1.5),
                (3.8, 0.015, park_z + 0.1), (-2.8, 0.015, park_z + 0.1)], "park-grass-lit", UP)

    # 4. Left-side real historic Brick & Stucco Terrace House (frames x = -5.4 .. -1.35!)
    # Gives instant architectural warmth, glowing windows, cornice, and a real "place" anchor!
    h_z = wall - 1.15
    bevel_box(body, (-5.6, 0.0, h_z - 1.8), (-1.38, 4.35, h_z), "brick", bevel=0.02)
    # Stone plinth, stringcourse belt, cornice, and corner quoins
    bevel_box(body, (-5.65, 0.0, h_z - 0.06), (-1.33, 0.42, h_z + 0.08), "stone-shade", bevel=0.012)
    bevel_box(body, (-5.65, 2.38, h_z - 0.04), (-1.32, 2.52, h_z + 0.12), "stone", bevel=0.012)
    bevel_box(body, (-5.68, 4.18, h_z - 0.06), (-1.30, 4.38, h_z + 0.18), "stone", bevel=0.014)
    # Stone corner quoins up the right edge of the brick facade
    for qy in (0.60, 1.05, 1.50, 1.95, 2.75, 3.20, 3.65):
        bevel_box(body, (-1.58, qy, h_z - 0.04), (-1.35, qy + 0.28, h_z + 0.05), "stone", bevel=0.008)
    # Subtle warm brick accent patches
    for bx, by in ((-3.9, 1.65), (-2.8, 0.85), (-2.1, 2.05), (-3.5, 3.15), (-1.9, 3.45)):
        bevel_box(body, (bx - 0.20, by - 0.07, h_z - 0.01), (bx + 0.20, by + 0.07, h_z + 0.02), "brick-warm", bevel=0.004)
    # Two upper glowing windows + one ground-floor café/parlour bay window
    _mullioned_window(body, -3.55, 3.28, h_z, w=0.82, h=1.02, lit=True)
    _mullioned_window(body, -2.18, 3.28, h_z, w=0.82, h=1.02, lit=True)
    _mullioned_window(body, -3.55, 1.48, h_z, w=1.06, h=1.18, lit=True)
    # Handsome carved fascia sign plaque on the brick wall: "THE BIRD PLACE"
    bevel_box(body, (-4.18, 2.18, h_z + 0.02), (-1.52, 2.66, h_z + 0.14), "fascia", bevel=0.014)
    bevel_box(body, (-4.14, 2.22, h_z + 0.11), (-1.56, 2.62, h_z + 0.15), "iron-teal", bevel=0.006)
    bevel_box(body, (-4.08, 2.26, h_z + 0.13), (-1.62, 2.58, h_z + 0.17), "fascia", bevel=0.006)
    room.sign("bird-place-hdr", "THE BIRD PLACE", "gold", 0.20, (-2.85, 2.42, h_z + 0.19), spacing=1.16)
    # Wall-mounted brass & glass lantern beside the corner
    strut(body, (-1.45, 2.15, h_z), (-1.45, 2.15, h_z + 0.24), 0.020, 0.018, "iron", sides=6)
    bevel_box(body, (-1.54, 1.92, h_z + 0.16), (-1.36, 2.14, h_z + 0.34), "bulbs", bevel=0.008)
    lathe(body, -1.45, h_z + 0.25, [(2.13, 0.13), (2.24, 0.04)], "iron", sides=6)
    # Terracotta planter with trimmed boxwood shrub beside the brick building
    lathe(body, -1.56, h_z + 0.24, [(0.0, 0.14), (0.34, 0.20), (0.38, 0.22)], "terracotta", sides=10)
    ellipsoid(body, (-1.56, 0.56, h_z + 0.24), (0.24, 0.24, 0.22), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (-1.62, 0.68, h_z + 0.28), (0.14, 0.14, 0.13), "foliage-lit", segs=7, rings=3, smooth=False)

    # 5. Center-to-Right Low Stone Park Wall + Wrought-Iron Railings + Stone Gate Piers
    rail_z = wall - 1.38
    bevel_box(body, (-1.38, 0.0, rail_z - 0.16), (5.2, 0.54, rail_z + 0.16), "stone-shade", bevel=0.014)
    bevel_box(body, (-1.42, 0.52, rail_z - 0.20), (5.25, 0.62, rail_z + 0.20), "stone", bevel=0.010)
    # Wrought-iron railings & finial spears along the stone coping
    bevel_box(body, (-1.35, 1.32, rail_z - 0.025), (5.1, 1.37, rail_z + 0.025), "iron", bevel=0.005)
    bevel_box(body, (-1.35, 0.72, rail_z - 0.020), (5.1, 0.76, rail_z + 0.020), "iron", bevel=0.005)
    for k in range(36):
        rx = -1.25 + k * 0.18
        strut(body, (rx, 0.60, rail_z), (rx, 1.44, rail_z), 0.014, 0.012, "iron", sides=5)
        lathe(body, rx, rail_z, [(1.43, 0.022), (1.51, 0.004)], "gold", sides=5)
    # Stone piers with carved ball caps framing the park edge
    for px in (-1.28, 0.30, 3.68):
        bevel_box(body, (px - 0.20, 0.0, rail_z - 0.22), (px + 0.20, 1.54, rail_z + 0.22), "stone-shade", bevel=0.014)
        bevel_box(body, (px - 0.24, 1.52, rail_z - 0.26), (px + 0.24, 1.64, rail_z + 0.26), "stone", bevel=0.010)
        ellipsoid(body, (px, 1.80, rail_z), (0.15, 0.16, 0.15), "stone", segs=10, rings=5, smooth=False)

    # 6. Lush Dusk Park Trees, Stone Birdbath Fountain, Park Bench & Quirky Birdhouses!
    _park_tree(body, -0.55, wall - 2.65, height=3.85, crown_r=1.22)
    _park_tree(body, 1.45, wall - 3.35, height=4.10, crown_r=1.28)
    _park_tree(body, 3.10, wall - 2.65, height=3.55, crown_r=1.02)
    # Quirky blue birdhouses tucked cleanly into the upper park tree branches!
    _birdhouse(body, -0.22, 2.56, wall - 2.35, scale=0.78)
    _birdhouse(body, 2.35, 2.88, wall - 2.95, scale=0.75)

    # Classic carved stone birdbath fountain in the center-left park clearing (pure real-place charm)
    fx, fz = -0.45, wall - 1.95
    lathe(
        body,
        fx,
        fz,
        [
            (0.0, 0.42),
            (0.10, 0.38),
            (0.18, 0.18),
            (0.76, 0.13),
            (0.88, 0.24),
            (0.98, 0.50),
            (1.10, 0.54),
            (1.12, 0.46),
            (1.04, 0.42),
        ],
        "stone",
        sides=12,
    )
    ellipsoid(body, (fx, 1.07, fz), (0.42, 0.03, 0.42), "teal", segs=12, rings=3)
    _blue_bird(body, fx - 0.34, 1.11, fz + 0.16, facing=1.0, scale=0.85)
    _blue_bird(body, fx + 0.32, 1.11, fz + 0.12, facing=-1.0, scale=0.82)

    # Slatted timber & cast-iron park bench tucked near the balustrade (-0.50)
    bx, bz = -0.48, wall - 0.96
    for sx in (-0.52, 0.52):
        bevel_box(body, (bx + sx - 0.04, 0.0, bz - 0.22), (bx + sx + 0.04, 0.46, bz + 0.22), "iron", bevel=0.006)
        strut(body, (bx + sx, 0.44, bz - 0.18), (bx + sx, 0.92, bz - 0.24), 0.028, 0.025, "iron", sides=6)
    for dz in (-0.12, 0.0, 0.12):
        bevel_box(body, (bx - 0.62, 0.44, bz + dz - 0.042), (bx + 0.62, 0.49, bz + dz + 0.042), "wood-warm", bevel=0.006)
    for dy, dz in ((0.64, -0.20), (0.80, -0.22)):
        bevel_box(body, (bx - 0.62, dy - 0.045, bz + dz - 0.025), (bx + 0.62, dy + 0.045, bz + dz + 0.025), "wood", bevel=0.006)

    # Victorian cast-iron lampposts (left-center & far-right) with warm lanterns + birdhouses!
    _lamppost(body, -1.05, wall - 1.05, with_birdhouse=True)
    _lamppost(body, 3.65, wall - 1.02, with_birdhouse=True)

    # 7. Warm Festoon String Lights + Telephone/Chirp Wires packed with Bluebirds!
    # Draped gracefully from the brick townhouse eaves across to the right lamppost
    for wire_y, wire_z, sag, bulbs in (
        (3.12, wall - 0.85, 0.34, True),
        (2.86, wall - 0.55, 0.22, False),
    ):
        pts = [(-3.9 + 7.6 * k / 14, wire_y - sag * math.sin(math.pi * k / 14), wire_z) for k in range(15)]
        for idx, (a, b) in enumerate(zip(pts, pts[1:])):
            strut(body, a, b, 0.010, 0.010, "iron", sides=5)
            if bulbs and idx in (1, 3, 5, 7, 9, 11, 13):
                mx = 0.5 * (a[0] + b[0])
                my = 0.5 * (a[1] + b[1]) - 0.045
                ellipsoid(body, (mx, my, wire_z), (0.036, 0.044, 0.036), "bulbs", segs=8, rings=4)
    # Plump chattering bluebirds perched along the lower wire!
    for bx, by_w, face in (
        (-2.95, 2.77, 1.0),
        (-2.55, 2.74, -1.0),
        (-0.85, 2.66, 1.0),
        (-0.35, 2.65, -1.0),
        (1.65, 2.69, -1.0),
        (2.45, 2.74, 1.0),
        (3.05, 2.78, -1.0),
    ):
        _blue_bird(body, bx, by_w, wall - 0.55, facing=face, scale=0.92)

    # Warm far-side park railings + lanterns BEHIND cam_main (visible only in reverse/close-up shots, never blocking cam_main!)
    back_opp_z = room.front - 0.55
    bevel_box(body, (-7.0, 0.0, back_opp_z - 0.14), (7.0, 0.56, back_opp_z + 0.14), "stone-shade", bevel=0.014)
    bevel_box(body, (-7.0, 0.54, back_opp_z - 0.18), (7.0, 0.64, back_opp_z + 0.18), "stone", bevel=0.010)
    bevel_box(body, (-7.0, 1.30, back_opp_z - 0.02), (7.0, 1.35, back_opp_z + 0.02), "iron", bevel=0.005)
    for k in range(34):
        rx = -6.2 + k * 0.37
        strut(body, (rx, 0.60, back_opp_z), (rx, 1.42, back_opp_z), 0.014, 0.012, "iron", sides=5)
    _lamppost(body, -2.0, back_opp_z - 0.35, with_birdhouse=False)
    _lamppost(body, 2.2, back_opp_z - 0.35, with_birdhouse=False)

    # Toggleable Day/Light Mode bright sky (`sky_day`): hidden in Night/Dark Mode, revealed in Day Mode.
    sky_day = room.body()
    day_z = back_shell + 0.14
    sky_day.plate([(left - 4.0, 2.0, day_z), (right + 4.0, 2.0, day_z), (right + 4.0, ceil_y + 1.0, day_z), (left - 4.0, ceil_y + 1.0, day_z)], "sky-day-top", (0, 0, 1))
    sky_day.plate([(left - 4.0, 0.0, day_z), (right + 4.0, 0.0, day_z), (right + 4.0, 2.05, day_z), (left - 4.0, 2.05, day_z)], "sky-day-low", (0, 0, 1))
    sky_day.finish("sky_day")

    # Clickable Sky Celestial Pair in the wide-open upper-right sky corner (below the HUD bar):
    # Clicking `hit_moon` transforms it into `hit_sun` (Day / Light Mode) and vice versa!
    orb_z = back_shell + 2.2
    orb = lens.at(1200, 138, orb_z)
    ox, oy = orb.x, orb.y

    # 1. `hit_sun`: Radiant golden Sun with 10 rays (visible in Day / Light Mode)
    sun = room.body()
    ellipsoid(sun, (ox, oy, orb_z), (0.46, 0.46, 0.14), "sun-gold", segs=16, rings=6, smooth=False)
    for k in range(10):
        ang = math.radians(k * 36)
        ax, ay = math.cos(ang), math.sin(ang)
        px, py = -ay * 0.10, ax * 0.10
        extrude_xy(
            sun,
            [
                (ox + ax * 0.48 + px, oy + ay * 0.48 + py),
                (ox + ax * 0.48 - px, oy + ay * 0.48 - py),
                (ox + ax * 0.84, oy + ay * 0.84),
            ],
            orb_z - 0.05,
            orb_z + 0.05,
            "sun-ray",
        )
    sun_proxy = room.body()
    sun_proxy.hull(box((ox - 0.86, oy - 0.86, orb_z - 0.18), (ox + 0.86, oy + 0.86, orb_z + 0.18)), "sun-gold")
    room.hotspot("sun", sun.finish("sun"), sun_proxy.finish("proxy_sun"), strict=False)

    # 2. `hit_moon`: Glowing sculpted crescent Moon + 3 twinkling companion stars (visible in Night / Dark Mode)
    moon = room.body()
    # Sculpted crescent polygon built from outer arc + offset inner arc (true 3D crescent, never flat!)
    crescent = []
    outer_r = 0.50
    for k in range(17):
        a = math.radians(48 + k * (264 / 16))
        crescent.append((ox + outer_r * math.cos(a), oy + outer_r * math.sin(a)))
    inner_cx, inner_cy, inner_r = ox + 0.22, oy + 0.08, 0.40
    for k in range(15, -1, -1):
        a = math.radians(78 + k * (204 / 15))
        crescent.append((inner_cx + inner_r * math.cos(a), inner_cy + inner_r * math.sin(a)))
    extrude_xy(moon, crescent, orb_z - 0.08, orb_z + 0.08, "bulbs")
    # Three little diamond twinkling stars beside the crescent moon
    for sx, sy, sr in ((ox + 0.44, oy + 0.34, 0.085), (ox + 0.58, oy - 0.06, 0.065), (ox + 0.22, oy - 0.44, 0.055)):
        extrude_xy(
            moon,
            [(sx, sy + sr), (sx + sr * 0.45, sy), (sx, sy - sr), (sx - sr * 0.45, sy)],
            orb_z - 0.04,
            orb_z + 0.04,
            "sun-ray",
        )
        extrude_xy(
            moon,
            [(sx + sr, sy), (sx, sy + sr * 0.45), (sx - sr, sy), (sx, sy - sr * 0.45)],
            orb_z - 0.04,
            orb_z + 0.04,
            "sun-ray",
        )
    moon_proxy = room.body()
    moon_proxy.hull(box((ox - 0.72, oy - 0.72, orb_z - 0.18), (ox + 0.78, oy + 0.72, orb_z + 0.18)), "bulbs")
    room.hotspot("moon", moon.finish("moon"), moon_proxy.finish("proxy_moon"), strict=False)

    return wall


def build_square_left(room: Room, wall: float) -> None:
    """Left square interactive props: Speakers' Corner soapbox + brass megaphone (`hit_speakers-corner`)
    and oak-and-slate parish town noticeboard (`hit_noticeboard`)."""
    # 1. `hit_speakers-corner` at far left (-3.12)
    sc = room.body()
    sx, sz = -3.12, wall - 0.22
    bevel_box(sc, (sx - 0.42, 0.0, sz - 0.30), (sx + 0.42, 0.48, sz + 0.30), "wood", bevel=0.012)
    for py in (0.10, 0.24, 0.38):
        bevel_box(sc, (sx - 0.44, py - 0.045, sz + 0.28), (sx + 0.44, py + 0.045, sz + 0.32), "wood-warm", bevel=0.006)
    # Tripod brass megaphone stand right beside the crate
    mx, mz = sx - 0.50, sz + 0.12
    for deg in (30, 150, 270):
        a = math.radians(deg)
        strut(sc, (mx, 0.42, mz), (mx + 0.24 * math.cos(a), 0.0, mz + 0.24 * math.sin(a)), 0.018, 0.015, "iron", sides=6)
    strut(sc, (mx, 0.38, mz), (mx, 1.32, mz), 0.022, 0.020, "chrome-light", sides=8)
    strut(sc, (mx - 0.08, 1.36, mz), (mx + 0.34, 1.44, mz), 0.055, 0.21, "brass", sides=14)
    strut(sc, (mx + 0.30, 1.43, mz), (mx + 0.36, 1.445, mz), 0.19, 0.19, "wood-dark", sides=12)
    # Cheeky bluebird perched right on top of the brass megaphone!
    _blue_bird(sc, mx + 0.18, 1.59, mz, facing=1.0, scale=0.72)
    sc_s1 = room.sign("sc-lbl-1", "SPEAKERS'", "wood-dark", 0.095, (sx, 0.31, sz + 0.34), spacing=1.08)
    sc_s2 = room.sign("sc-lbl-2", "CORNER", "wood-dark", 0.095, (sx, 0.17, sz + 0.34), spacing=1.10)
    room.hotspot("speakers-corner", sc.finish("speakers-corner"), sc_s1, sc_s2, strict=False)

    # 2. `hit_noticeboard` at (-2.02) in front of the brick facade
    nb = room.body()
    nx, nz = -2.02, wall - 0.36
    for px in (nx - 0.52, nx + 0.52):
        strut(nb, (px, 0.0, nz), (px, 1.88, nz), 0.048, 0.044, "wood-dark", sides=8)
    bevel_box(nb, (nx - 0.64, 0.86, nz - 0.06), (nx + 0.64, 1.82, nz + 0.05), "wood", bevel=0.012)
    bevel_box(nb, (nx - 0.56, 0.94, nz + 0.03), (nx + 0.56, 1.74, nz + 0.08), "sepia", bevel=0.008)
    # Pitched slate parish-board roof
    extrude_xy(nb, [(nx - 0.74, 1.80), (nx + 0.74, 1.80), (nx, 2.04)], nz - 0.18, nz + 0.18, "roof-slate")
    for dx, dy, yaw, col in (
        (-0.34, 1.50, 6, "cream"), (-0.02, 1.54, -4, "gold"), (0.30, 1.48, 8, "teal"),
        (-0.28, 1.18, -7, "paper"), (0.08, 1.22, 5, "red"), (0.36, 1.16, -3, "cream"),
    ):
        rot_box(nb, (nx + dx, dy, nz + 0.095), (0.22, 0.24, 0.018), (0, 0, yaw), col, bevel=0.003)
        ellipsoid(nb, (nx + dx, dy + 0.09, nz + 0.108), (0.018, 0.018, 0.012), "red", segs=6, rings=3)
    room.hotspot("noticeboard", nb.finish("noticeboard"), strict=False)


def build_create_page_plot(room: Room, wall: float) -> None:
    """Right-hand corner BEFORE `page-made` (`hit_create-page`): an unclaimed stone-edged turf
    allotment plot with a weathered wooden 'CLAIM PLOT / NEW PAGE' stake sign, stacked fence
    pickets, and a wooden mallet waiting for Paws to build the band's page."""
    cp = room.body()
    x0, x1 = 0.44, 2.88
    # Stone-edged unclaimed corner turf patch
    bevel_box(cp, (x0 - 0.10, 0.0, wall - 1.26), (x1 + 0.10, 0.09, wall + 0.02), "stone-shade", bevel=0.012)
    bevel_box(cp, (x0 - 0.02, 0.08, wall - 1.18), (x1 + 0.02, 0.14, wall - 0.06), "park-grass-lit", bevel=0.008)

    # Weathered wooden "CLAIM PLOT / NEW PAGE" stake sign in the center of the empty plot
    sx, sz = 1.66, wall - 0.36
    strut(cp, (sx, 0.10, sz), (sx, 1.46, sz), 0.048, 0.044, "wood-dark", sides=8)
    bevel_box(cp, (sx - 0.62, 0.94, sz - 0.04), (sx + 0.62, 1.52, sz + 0.05), "wood", bevel=0.012)
    bevel_box(cp, (sx - 0.56, 1.00, sz + 0.03), (sx + 0.56, 1.46, sz + 0.065), "cream", bevel=0.006)

    # Neat stack of waiting timber fence pickets + a wooden mallet resting on the left of the plot
    for i, dy in enumerate((0.18, 0.27, 0.36)):
        rot_box(cp, (0.98 + i * 0.03, dy, wall - 0.42), (0.72, 0.075, 0.095), (0, 8 - i * 4, 0), "wood-warm", bevel=0.006)
    # Wooden mallet propped against the pickets
    strut(cp, (2.28, 0.16, wall - 0.32), (2.46, 0.62, wall - 0.32), 0.022, 0.020, "wood-warm", sides=6)
    rot_box(cp, (2.48, 0.64, wall - 0.32), (0.24, 0.12, 0.12), (0, 0, -22), "wood-dark", bevel=0.010)
    # A curious bluebird perched on top of the "NEW PAGE" sign waiting to follow!
    _blue_bird(cp, sx + 0.34, 1.52, sz + 0.02, facing=-1.0, scale=0.88)

    s1 = room.sign("claim-lbl-1", "CLAIM PLOT", "fascia", 0.16, (sx, 1.32, sz + 0.085), spacing=1.10)
    s2 = room.sign("claim-lbl-2", "CREATE BAND PAGE", "wood-dark", 0.095, (sx, 1.12, sz + 0.085), spacing=1.12)
    cp_proxy = room.body()
    cp_proxy.hull(box((x0 - 0.08, 0.0, wall - 0.85), (x1 + 0.08, 1.56, wall + 0.04)), "fascia")
    room.hotspot("create-page", cp.finish("create-page"), s1, s2, cp_proxy.finish("proxy_create-page"), strict=False)


def build_band_page_corner(room: Room, wall: float) -> None:
    """Right-hand corner AFTER `page-made` (`hit_page`, `hit_likes`, `hit_troll`): Paws's fenced
    Band Page allotment tucked into the right corner of the square!
    Contract: 4 frame centres match PAGE_FRAME_XS = [0.76, 1.36, 1.96, 2.56], PAGE_FRAME_Y = 1.28."""
    page = room.body()
    fz = wall - 0.12
    x0, x1 = 0.40, 2.92

    # Stone-bordered grassy corner allotment base
    bevel_box(page, (x0 - 0.12, 0.0, wall - 1.30), (x1 + 0.12, 0.09, wall + 0.04), "stone-shade", bevel=0.012)
    bevel_box(page, (x0 - 0.04, 0.08, wall - 1.22), (x1 + 0.04, 0.15, wall - 0.04), "park-grass", bevel=0.010)
    bevel_box(page, (x0 + 0.10, 0.145, wall - 1.08), (x1 - 0.10, 0.165, wall - 0.14), "park-grass-lit", bevel=0.006)

    # 5 weathered timber fence posts along the front + side return fence + 2 horizontal rails
    post_xs = (0.46, 1.06, 1.66, 2.26, 2.86)
    for px in post_xs:
        bevel_box(page, (px - 0.068, 0.0, fz - 0.068), (px + 0.068, 1.02, fz + 0.068), "wood", bevel=0.009)
        bevel_box(page, (px - 0.085, 1.00, fz - 0.085), (px + 0.085, 1.06, fz + 0.085), "wood-warm", bevel=0.008)
    for ry in (0.36, 0.78):
        bevel_box(page, (0.44, ry - 0.045, fz - 0.025), (2.88, ry + 0.045, fz + 0.025), "wood-warm", bevel=0.006)
    for rz in (wall - 0.55, wall - 1.05):
        bevel_box(page, (0.40, 0.0, rz - 0.06), (0.52, 0.96, rz + 0.06), "wood", bevel=0.008)
    for ry in (0.36, 0.78):
        bevel_box(page, (0.43, ry - 0.04, wall - 1.08), (0.49, ry + 0.04, fz), "wood-warm", bevel=0.006)

    # Four framed Polaroid holders centred at [0.76, 1.36, 1.96, 2.56], y = 1.28
    for i in range(4):
        cx = 0.5 * (post_xs[i] + post_xs[i + 1])
        bevel_box(page, (cx - 0.04, 0.78, fz - 0.04), (cx + 0.04, 1.04, fz + 0.04), "wood-dark", bevel=0.006)
        bevel_box(page, (cx - 0.26, 1.02, fz - 0.04), (cx + 0.26, 1.54, fz + 0.04), "iron", bevel=0.010)
        bevel_box(page, (cx - 0.23, 1.05, fz + 0.02), (cx + 0.23, 1.51, fz + 0.06), "cream", bevel=0.006)
        bevel_box(page, (cx - 0.19, 1.10, fz + 0.05), (cx + 0.19, 1.46, fz + 0.075), "fascia", bevel=0.004)
        bevel_box(page, (cx - 0.07, 1.265, fz + 0.07), (cx + 0.07, 1.295, fz + 0.088), "slate", bevel=0.004)
        bevel_box(page, (cx - 0.015, 1.21, fz + 0.07), (cx + 0.015, 1.35, fz + 0.088), "slate", bevel=0.004)

    # Warm pub-sign / marquee timber banner over the Band Page corner!
    bz = wall - 0.85
    for px in (0.68, 2.64):
        strut(page, (px, 0.12, bz), (px, 2.58, bz), 0.048, 0.042, "wood-dark", sides=8)
        lathe(page, px, bz, [(2.56, 0.06), (2.64, 0.075), (2.72, 0.02)], "gold", sides=8)
    bevel_box(page, (0.56, 1.88, bz - 0.06), (2.76, 2.52, bz + 0.05), "fascia", bevel=0.014)
    bevel_box(page, (0.62, 1.94, bz + 0.03), (2.70, 2.46, bz + 0.06), "iron", bevel=0.008)
    bevel_box(page, (0.52, 2.46, bz - 0.04), (2.80, 2.54, bz + 0.08), "gold", bevel=0.010)
    bevel_box(page, (0.52, 1.85, bz - 0.04), (2.80, 1.93, bz + 0.08), "gold", bevel=0.010)
    for bx in (0.82, 1.24, 1.66, 2.08, 2.50):
        ellipsoid(page, (bx, 2.56, bz + 0.05), (0.028, 0.028, 0.028), "bulbs", segs=8, rings=4)
        ellipsoid(page, (bx, 1.83, bz + 0.05), (0.024, 0.024, 0.024), "bulbs", segs=6, rings=3)

    signs = [
        room.sign("band-name", "THE BAND", "gold", 0.30, (1.66, 2.25, bz + 0.075), spacing=1.18),
        room.sign("follower-sub", "0 FOLLOWERS · 0 POSTS", "muted", 0.105, (1.66, 2.02, bz + 0.075), spacing=1.14),
    ]
    room.hotspot("page", page.finish("page"), *signs)

    # Mechanical heart tally counter (`hit_likes`) mounted right beside the Band Page corner (x = 3.24)
    like = room.body()
    cx, cz = 3.24, wall + 0.04
    lathe(like, cx, cz, [(0.0, 0.24), (0.04, 0.22), (0.12, 0.08)], "iron", sides=12)
    strut(like, (cx, 0.12, cz), (cx, 0.64, cz), 0.045, 0.040, "brass", sides=8)
    extrude_xy(like, heart_outline(cx, 0.94, 0.024, n=28), cz - 0.11, cz + 0.09, "brass")
    extrude_xy(like, heart_outline(cx, 0.94, 0.022, n=28), cz - 0.12, cz + 0.12, "red")
    bevel_box(like, (cx - 0.18, 0.78, cz + 0.11), (cx + 0.18, 1.04, cz + 0.17), "cream", bevel=0.008)
    count = room.sign("like-count", "0", "iron", 0.15, (cx, 0.91, cz + 0.185))
    room.hotspot("likes", like.finish("likes"), count)

    # Grumpy little green comment troll peeking out from beneath the fence (`hit_troll`)!
    tr = room.body()
    tx, tz = 2.26, fz + 0.12
    ellipsoid(tr, (tx, 0.18, tz), (0.17, 0.14, 0.14), "troll-green", segs=10, rings=5, smooth=False)
    for sx in (-1, 1):
        strut(tr, (tx + sx * 0.14, 0.19, tz), (tx + sx * 0.30, 0.24, tz - 0.02), 0.045, 0.012, "troll-green", sides=5)
        ellipsoid(tr, (tx + sx * 0.065, 0.20, tz + 0.12), (0.032, 0.026, 0.016), "bulbs", segs=7, rings=3, smooth=False)
        ellipsoid(tr, (tx + sx * 0.065, 0.20, tz + 0.135), (0.014, 0.014, 0.010), "iron", segs=6, rings=3)
        rot_box(tr, (tx + sx * 0.07, 0.245, tz + 0.13), (0.095, 0.024, 0.024), (0, 0, -18 * sx), "troll-dark", bevel=0.004)
        ellipsoid(tr, (tx + sx * 0.24, 0.08, tz + 0.08), (0.065, 0.045, 0.055), "troll-green", segs=7, rings=3, smooth=False)
    ellipsoid(tr, (tx, 0.15, tz + 0.145), (0.042, 0.030, 0.036), "troll-dark", segs=7, rings=3, smooth=False)
    room.hotspot("troll", tr.finish("troll"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("feed", COLOURS)
    body = room.body()
    wall = build_real_park_square(room, body)
    body.finish("feed")

    build_square_left(room, wall)
    build_create_page_plot(room, wall)
    build_band_page_corner(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        import bpy
        # Hide the pre-creation plot & day-mode sky/sun during dusk preview renders.
        for hide_name in ("hit_create-page", "sky_day", "hit_sun"):
            obj = bpy.data.objects.get(hide_name)
            if obj is not None:
                for child in [obj, *obj.children_recursive]:
                    child.hide_render = True
                    child.hide_viewport = True
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
