"""Trending (`scene/trending`): a dazzling Art-Deco TV-Studio / Music-Hall Talent Arena
with hilarious viral-fame quirks, matching the warmth, depth, and architectural craft of `feed.py`:
- Grand proscenium frame: pleated deep-burgundy & royal-navy velvet theatre curtains cinched
  with gold tassel tie-backs, scalloped gold-trimmed top valance, fluted dark-teal & brass
  Art-Deco pilasters, and a radiating teal-and-gold sunburst backdrop behind the stage.
- Depth wings: two-tier Art-Deco theatre balcony boxes on both sides with brass railings,
  plush burgundy fronts, and glowing frosted sconce globes, plus full auditorium side walls
  (gilded show posters, sconces) and a sound-booth opposite wall behind `cam_main` so `reverse.png`
  and close-ups are completely closed with zero void.
- Stage floor: gleaming warm oak planks with subtle alternating bands, brass apron molding,
  and low clam-shell brass footlights along the front stage kerb.
- Overhead rigging: brass-and-iron lattice lighting truss, glowing theatrical spotlights, and a
  bulb-studded golden Art-Deco "TRENDING" marquee flanked by illuminated equaliser bars.
- Interactive set-pieces (exact hotspot names preserved):
  - Left (`hit_velvet-rope`): plush burgundy velvet rope on turned brass Art-Deco stanchions
    framing the live Punland Charts (`ranking-board` clear spot at `{x: -2.15, z: -0.82}`).
  - Center (`hit_treadmill`): gleaming 3-lane elevated treadmill with brass dividers, glowing
    cyan speed chevrons, and a chunky Art-Deco speed-dial control console with throttle lever.
  - Center Overhead (`hit_rosettes`): three oversized scalloped county-show blue-tick prize
    rosettes hanging on brass rods beneath individual spotlights, topped with #1 / #2 / #3 pips.
  - Right (`hit_old-news`): industrial riveted brass-and-iron trapdoor chute with caution
    stripes, amber beacon, bold "OLD NEWS" hinged lid, and yesterday's viral junk (tiny wooden
    skateboard, crumpled tabloid, tipped trophy, and a sourdough starter jar) peeking out!

    blender -b --factory-startup --python art/blender/trending.py -- \\
        --out frontend/public/models/scenes/trending.glb \\
        [--previews docs/screenshots/blender/trending]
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

# Grand Art-Deco TV-Studio / Music-Hall palette harmonized with indie dusk & Punland Online
COLOURS = {
    **ONLINE_COLOURS,
    # Art-Deco petrol-teal walls & sunburst backdrop
    "hall-teal": "#224249",
    "hall-teal-dark": "#162C32",
    "hall-teal-mid": "#2A5058",
    "hall-teal-lit": "#35646E",
    "deco-ray": "#2F5B63",
    "deco-cream": "#E6D5B0",
    # Warm mahogany wainscot & auditorium trim
    "wainscot": "#4C2C22",
    "wainscot-dark": "#331C15",
    "wainscot-lit": "#62392C",
    # Gleaming polished oak stage floor
    "stage-oak": "#754C2E",
    "stage-oak-warm": "#865836",
    "stage-oak-alt": "#664026",
    "stage-seam": "#442918",
    "stage-apron": "#382114",
    # Rich pleated theatre curtains (burgundy & royal navy)
    "curtain-red": "#7A222C",
    "curtain-red-lit": "#992E3A",
    "curtain-red-deep": "#4E141B",
    "curtain-navy": "#1E2D4A",
    "curtain-navy-lit": "#2C4064",
    "curtain-navy-deep": "#131D30",
    # Metals, truss & theatrical lighting
    "iron": "#1F222B",
    "iron-mid": "#2E3340",
    "truss-brass": "#7E653B",
    "brass-dark": "#8F7039",
    "amber-glow": "#F2B85E",
    "amber-soft": "#D99A44",
    "spot-teal": "#5FA39A",
    "spot-violet": "#9586BA",
    "spot-coral": "#D87058",
    "on-air-red": "#E0483E",
    # Treadmill, chute & quirk props
    "caution-gold": "#E3C58A",
    "caution-dark": "#22232B",
    "tabloid": "#DDD3BE",
    "tabloid-ink": "#44403A",
    "skate-deck": "#B57B48",
    "skate-wheel": "#E8E0CC",
    "jar-glass": "#C6D7D4",
    "starter-dough": "#E4D7B7",
    # Velvet VIP carpet runner & stage accents
    "runner-red": "#6A1E27",
    "runner-trim": "#C9A86A",
}


def _sconce_globe(body, x: float, y: float, z: float, normal_z: float = 1.0, scale: float = 1.0) -> None:
    """Art-Deco brass wall sconce with glowing frosted amber glass globe."""
    s = scale
    bevel_box(
        body,
        (x - 0.065 * s, y - 0.14 * s, z - 0.03 * s),
        (x + 0.065 * s, y + 0.09 * s, z + 0.03 * s),
        "brass",
        bevel=0.008 * s,
    )
    strut(
        body,
        (x, y - 0.02 * s, z),
        (x, y - 0.02 * s, z + normal_z * 0.13 * s),
        0.020 * s,
        0.016 * s,
        "brass-dark",
        sides=8,
    )
    ellipsoid(
        body,
        (x, y + 0.07 * s, z + normal_z * 0.14 * s),
        (0.088 * s, 0.105 * s, 0.088 * s),
        "bulbs",
        segs=10,
        rings=6,
    )
    lathe(
        body,
        x,
        z + normal_z * 0.14 * s,
        [(y - 0.04 * s, 0.055 * s), (y - 0.01 * s, 0.078 * s)],
        "brass",
        sides=10,
    )


def _deco_pilaster(body, x: float, y0: float, y1: float, z: float, width: float = 0.42, depth: float = 0.24) -> None:
    """Tall fluted Art-Deco dark-teal & brass pilaster with stepped ziggurat capital and plinth."""
    hw = width * 0.5
    # Bronze/mahogany plinth base
    bevel_box(body, (x - hw - 0.04, y0, z - depth * 0.5), (x + hw + 0.04, y0 + 0.36, z + depth * 0.62), "wainscot-dark", bevel=0.012)
    bevel_box(body, (x - hw - 0.02, y0 + 0.34, z - depth * 0.45), (x + hw + 0.02, y0 + 0.44, z + depth * 0.66), "brass", bevel=0.009)
    # Main dark-teal shaft
    bevel_box(body, (x - hw, y0 + 0.42, z - depth * 0.5), (x + hw, y1 - 0.38, z + depth * 0.5), "hall-teal-dark", bevel=0.010)
    # Vertical Art-Deco brass & lit-teal flutes
    for fx in (-hw * 0.62, 0.0, hw * 0.62):
        bevel_box(
            body,
            (x + fx - 0.032, y0 + 0.48, z + depth * 0.44),
            (x + fx + 0.032, y1 - 0.44, z + depth * 0.56),
            "brass" if fx == 0.0 else "hall-teal-lit",
            bevel=0.005,
        )
    # Stepped Art-Deco ziggurat capital
    bevel_box(body, (x - hw - 0.02, y1 - 0.40, z - depth * 0.45), (x + hw + 0.02, y1 - 0.28, z + depth * 0.60), "brass-dark", bevel=0.008)
    bevel_box(body, (x - hw - 0.06, y1 - 0.28, z - depth * 0.48), (x + hw + 0.06, y1 - 0.14, z + depth * 0.68), "gold", bevel=0.010)
    bevel_box(body, (x - hw - 0.10, y1 - 0.14, z - depth * 0.50), (x + hw + 0.10, y1, z + depth * 0.74), "brass", bevel=0.010)


def _pleated_curtain(
    body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z: float,
    *,
    pleats: int = 7,
    palette: tuple[str, str, str] = ("curtain-red-deep", "curtain-red", "curtain-red-lit"),
    tie_side: float | None = None,
    tie_y: float = 1.48,
) -> None:
    """Sculpted vertical pleated velvet theatre curtain, optionally cinched by a gold tassel tie-back."""
    span = x1 - x0
    pw = span / pleats
    for i in range(pleats):
        cx = x0 + (i + 0.5) * pw
        # Alternate front/back fold depth and velvet shade for lush drapery contrast
        depth_off = 0.075 if i % 2 == 0 else -0.045
        col = palette[2] if i % 2 == 0 else (palette[0] if i % 3 == 0 else palette[1])
        r = max(0.065, pw * 0.62)
        if tie_side is not None:
            # Split into upper and lower curve pulled slightly toward the wing edge at tie_y
            edge_x = x0 if tie_side < 0 else x1
            pull = 0.26 if tie_side < 0 else 0.26
            mid_x = cx + (edge_x - cx) * pull
            strut(body, (cx, y1, z + depth_off), (mid_x, tie_y, z + depth_off + 0.04), r * 0.92, r * 0.70, col, sides=8)
            strut(body, (mid_x, tie_y, z + depth_off + 0.04), (cx, y0, z + depth_off), r * 0.72, r * 1.02, col, sides=8)
        else:
            strut(body, (cx, y1, z + depth_off), (cx, y0, z + depth_off), r * 0.95, r * 1.02, col, sides=8)
    # Soft gold hem trim along the bottom of the curtain
    bevel_box(body, (x0, y0, z - 0.09), (x1, y0 + 0.06, z + 0.11), "brass-dark", bevel=0.008)
    if tie_side is not None:
        # Twisted gold rope tie-back band & hanging tassel
        band_x0 = x0 - 0.02 if tie_side < 0 else x0 + span * 0.22
        band_x1 = x0 + span * 0.78 if tie_side < 0 else x1 + 0.02
        bevel_box(body, (band_x0, tie_y - 0.06, z - 0.08), (band_x1, tie_y + 0.06, z + 0.16), "gold", bevel=0.014)
        tx = band_x1 if tie_side < 0 else band_x0
        ellipsoid(body, (tx, tie_y - 0.02, z + 0.15), (0.055, 0.062, 0.055), "gold", segs=8, rings=5)
        strut(body, (tx, tie_y - 0.07, z + 0.15), (tx, tie_y - 0.26, z + 0.15), 0.032, 0.058, "brass", sides=8)


def _balcony_box(body, x0: float, x1: float, y_base: float, z: float, inward: float) -> None:
    """Tiered Art-Deco theatre balcony box with burgundy front swag, brass railing & warm sconce."""
    xm = 0.5 * (x0 + x1)
    w = abs(x1 - x0)
    # Deep dark theatre recess behind the box
    bevel_box(body, (x0, y_base, z - 0.95), (x1, y_base + 1.55, z - 0.12), "hall-teal-dark", bevel=0.012)
    bevel_box(body, (x0 + 0.12, y_base + 0.12, z - 0.90), (x1 - 0.12, y_base + 1.40, z - 0.30), "curtain-red-deep", bevel=0.010)
    # Plush velvet parapet front + stepped cream/gold fascia trim
    bevel_box(body, (x0 - 0.06, y_base - 0.10, z - 0.18), (x1 + 0.06, y_base + 0.04, z + 0.24), "wainscot-dark", bevel=0.014)
    bevel_box(body, (x0 - 0.04, y_base + 0.02, z - 0.16), (x1 + 0.04, y_base + 0.56, z + 0.20), "curtain-red", bevel=0.014)
    # Decorative vertical velvet relief panels & gold diamond/chevron accents
    n_panels = 3
    pw = w / n_panels
    for i in range(n_panels):
        px = x0 + (i + 0.5) * pw
        bevel_box(body, (px - pw * 0.34, y_base + 0.12, z + 0.18), (px + pw * 0.34, y_base + 0.46, z + 0.23), "curtain-red-lit", bevel=0.008)
        rot_box(body, (px, y_base + 0.29, z + 0.235), (0.11, 0.11, 0.025), (0, 0, 45), "gold", bevel=0.004)
    # Stepped brass lip & top rail with turned balusters
    bevel_box(body, (x0 - 0.07, y_base + 0.54, z - 0.16), (x1 + 0.07, y_base + 0.62, z + 0.24), "gold", bevel=0.010)
    bevel_box(body, (x0 - 0.04, y_base + 0.78, z + 0.12), (x1 + 0.04, y_base + 0.83, z + 0.20), "brass", bevel=0.008)
    steps = max(4, int(w / 0.22))
    for k in range(steps + 1):
        bx = x0 + k * (w / steps)
        strut(body, (bx, y_base + 0.60, z + 0.16), (bx, y_base + 0.80, z + 0.16), 0.016, 0.014, "brass-dark", sides=6)
    # Tiny glowing stage-box sconce on the inner edge of the balcony
    sx = x1 - 0.18 if inward > 0 else x0 + 0.18
    _sconce_globe(body, sx, y_base + 0.96, z + 0.12, normal_z=1.0, scale=0.82)
    # Subtle little dark silhouettes of balcony seats inside
    for ox in (-0.28 * w, 0.0, 0.28 * w):
        bevel_box(body, (xm + ox - 0.13, y_base + 0.62, z - 0.42), (xm + ox + 0.13, y_base + 1.02, z - 0.28), "curtain-red-deep", bevel=0.016)


def _footlight_hood(body, x: float, z: float) -> None:
    """Classic Art-Deco clam-shell brass footlight housing with warm glowing bulb."""
    bevel_box(body, (x - 0.095, 0.0, z - 0.04), (x + 0.095, 0.032, z + 0.075), "iron", bevel=0.006)
    rot_box(body, (x, 0.056, z + 0.035), (0.16, 0.068, 0.085), (28, 0, 0), "brass", bevel=0.010)
    ellipsoid(body, (x, 0.052, z - 0.018), (0.048, 0.038, 0.036), "bulbs", segs=8, rings=4)


def _spotlight_can(body, x: float, y: float, z: float, yaw_deg: float, pitch_deg: float, lens_col: str) -> None:
    """Theatrical brass-trimmed spotlight can hanging from the overhead truss."""
    # Yoke bracket
    strut(body, (x, y + 0.16, z), (x, y + 0.30, z), 0.016, 0.016, "iron-mid", sides=6)
    bevel_box(body, (x - 0.13, y + 0.13, z - 0.02), (x + 0.13, y + 0.17, z + 0.02), "brass-dark", bevel=0.005)
    # Lamp barrel & bright brass bezel
    rot_box(body, (x, y + 0.03, z + 0.04), (0.21, 0.19, 0.28), (pitch_deg, yaw_deg, 0), "iron", bevel=0.016)
    rot_box(body, (x, y - 0.02, z + 0.14), (0.23, 0.21, 0.06), (pitch_deg, yaw_deg, 0), "brass", bevel=0.010)
    ellipsoid(body, (x, y - 0.03, z + 0.17), (0.085, 0.072, 0.048), lens_col, segs=10, rings=5)


def _show_poster(body, x: float, y: float, z: float, normal_x: float, bg_col: str, accent_col: str) -> None:
    """Framed gilded Art-Deco show poster for auditorium side walls (seen in close-ups)."""
    dx = 0.02 * normal_x
    bevel_box(body, (x - 0.03, y - 0.46, z - 0.34), (x + 0.03, y + 0.46, z + 0.34), "gold", bevel=0.010)
    bevel_box(body, (x + dx - 0.015, y - 0.40, z - 0.28), (x + dx + 0.015, y + 0.40, z + 0.28), bg_col, bevel=0.006)
    bevel_box(body, (x + dx * 1.6 - 0.01, y + 0.14, z - 0.22), (x + dx * 1.6 + 0.01, y + 0.30, z + 0.22), accent_col, bevel=0.004)
    bevel_box(body, (x + dx * 1.6 - 0.01, y - 0.18, z - 0.18), (x + dx * 1.6 + 0.01, y + 0.08, z + 0.18), "deco-cream", bevel=0.004)
    bevel_box(body, (x + dx * 1.6 - 0.01, y - 0.32, z - 0.20), (x + dx * 1.6 + 0.01, y - 0.23, z + 0.20), "gold", bevel=0.004)


def build_arena_shell(room: Room, body) -> float:
    """Grand Art-Deco TV-Studio / Music-Hall Arena shell with pleated velvet curtains,
    tiered balcony boxes, sunburst backdrop, oak plank stage floor, footlights, brass truss,
    glowing spotlights, golden TRENDING marquee, and closed 360° auditorium walls."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 2.2
    right += 2.2
    back_shell = wall - 2.95
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.45

    # 1. Gleaming polished oak plank stage floor + apron extending behind camera (zero void!)
    room.floor([(left - 0.2, back_shell - 0.4), (right + 0.2, back_shell - 0.4), (right + 0.2, FRONT), (left - 0.2, FRONT)], "stage-oak")
    body.plate([(left - 0.2, 0, FRONT), (right + 0.2, 0, FRONT), (right + 0.2, 0, room.front + 0.2), (left - 0.2, 0, room.front + 0.2)], "stage-oak", UP)
    # Alternating warm oak plank bands & crisp dark seam lines
    for ix in range(-9, 10):
        x0 = ix * 0.68
        if ix % 3 == 0:
            body.plate(
                [(x0, 0.001, back_shell - 0.2), (x0 + 0.66, 0.001, back_shell - 0.2),
                 (x0 + 0.66, 0.001, FRONT), (x0, 0.001, FRONT)],
                "stage-oak-warm",
                UP,
            )
        elif ix % 3 == 1:
            body.plate(
                [(x0, 0.001, back_shell - 0.2), (x0 + 0.66, 0.001, back_shell - 0.2),
                 (x0 + 0.66, 0.001, FRONT), (x0, 0.001, FRONT)],
                "stage-oak-alt",
                UP,
            )
        body.plate(
            [(x0 - 0.012, 0.002, back_shell - 0.2), (x0 + 0.012, 0.002, back_shell - 0.2),
             (x0 + 0.012, 0.002, FRONT), (x0 - 0.012, 0.002, FRONT)],
            "stage-seam",
            UP,
        )
    # Cross-plank stage joints for rich herringbone/theatre-deck scale
    for pz in (wall - 1.55, wall - 0.40, -1.75, -0.82, -0.25):
        body.plate(
            [(left, 0.002, pz - 0.011), (right, 0.002, pz - 0.011),
             (right, 0.002, pz + 0.011), (left, 0.002, pz + 0.011)],
            "stage-seam",
            UP,
        )
    # Crimson velvet VIP runner strip framing the left charts & velvet-rope zone (under x = -3.45..-1.65)
    body.plate([(-3.55, 0.003, wall - 0.85), (-1.75, 0.003, wall - 0.85),
                (-1.75, 0.003, -0.58), (-3.55, 0.003, -0.58)], "runner-red", UP)
    for rx in (-3.56, -1.74):
        body.plate([(rx - 0.025, 0.004, wall - 0.85), (rx + 0.025, 0.004, wall - 0.85),
                    (rx + 0.025, 0.004, -0.58), (rx - 0.025, 0.004, -0.58)], "runner-trim", UP)
    # Subtle circular brass floor spotlight medallion right beneath the Ranking Board spot (-2.15, -0.82)
    lathe(body, -2.15, -0.82, [(0.0, 0.42), (0.005, 0.42)], "runner-trim", sides=18)
    lathe(body, -2.15, -0.82, [(0.006, 0.36), (0.008, 0.36)], "stage-oak-warm", sides=18)

    # Low brass apron trim & glowing clam-shell footlights along the front stage kerb (strictly outside walkable!)
    bevel_box(body, (-9.0, -0.02, 0.03), (9.0, 0.026, 0.14), "stage-apron", bevel=0.008)
    bevel_box(body, (-9.0, 0.020, 0.025), (9.0, 0.034, 0.055), "brass-dark", bevel=0.004)
    for fx in (-2.95, -2.10, -1.25, -0.40, 0.45, 1.30, 2.15, 3.00):
        _footlight_hood(body, fx, 0.11)

    # 2. Closed Art-Deco auditorium shell (zero void in scene.png, reverse.png, or closeups!)
    room.shell(body, left, right, back_shell, ceil_y, "hall-teal-dark", floor="stage-oak", ceiling=None)
    # Coffered dark peacock-teal & brass ceiling beams
    body.plate(
        [(left - 0.3, ceil_y, back_shell - 0.3), (right + 0.3, ceil_y, back_shell - 0.3),
         (right + 0.3, ceil_y, room.front + 0.3), (left - 0.3, ceil_y, room.front + 0.3)],
        "hall-teal-dark",
        (0, -1, 0),
    )
    for cz in (-4.8, -2.6, -0.4, 1.8, 4.0, 6.2):
        bevel_box(body, (left, ceil_y - 0.18, cz - 0.12), (right, ceil_y, cz + 0.12), "wainscot-dark", bevel=0.014)
        bevel_box(body, (left, ceil_y - 0.21, cz - 0.06), (right, ceil_y - 0.16, cz + 0.06), "brass-dark", bevel=0.006)

    # 3. Back Wall: Rich peacock-teal paneling, mahogany wainscot, and radiant Art-Deco sunburst fan!
    bz = back_shell + 0.18
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, bz - 0.12)), "hall-teal")
    # Mahogany wainscot dado across the entire back stage wall
    bevel_box(body, (left, 0.0, bz - 0.16), (right, 0.88, bz + 0.04), "wainscot", bevel=0.014)
    bevel_box(body, (left, 0.84, bz - 0.16), (right, 0.94, bz + 0.08), "brass", bevel=0.010)
    bevel_box(body, (left, 0.0, bz - 0.16), (right, 0.16, bz + 0.08), "wainscot-dark", bevel=0.010)
    # Recessed wainscot panels
    for wx in range(-5, 6):
        cx = wx * 1.15
        bevel_box(body, (cx - 0.44, 0.24, bz + 0.02), (cx + 0.44, 0.74, bz + 0.06), "wainscot-lit", bevel=0.008)

    # Grand Art-Deco sunburst fan behind the treadmill & rosettes (centered at x = 0.15, y = 0.88)
    fan_cx, fan_cy, fan_z = 0.15, 0.88, bz + 0.04
    for r_val, col, z_off in ((3.70, "hall-teal-dark", 0.00), (3.15, "hall-teal-mid", 0.03), (2.45, "deco-ray", 0.06)):
        arc = [(fan_cx + r_val * math.cos(math.pi * k / 24), fan_cy + r_val * math.sin(math.pi * k / 24)) for k in range(25)]
        extrude_xy(body, [(fan_cx, fan_cy), *arc], fan_z + z_off, fan_z + z_off + 0.05, col)
    # Alternating gilded sunburst rays radiating cleanly upward
    for k in range(13):
        ang = math.radians(8 + k * (164 / 12))
        da = math.radians(3.0 if k % 2 == 0 else 1.4)
        r_in, r_out = 0.35, 3.85 if k % 2 == 0 else 3.25
        ray_poly = [
            (fan_cx + r_in * math.cos(ang - da), fan_cy + r_in * math.sin(ang - da)),
            (fan_cx + r_out * math.cos(ang - da * 0.45), fan_cy + r_out * math.sin(ang - da * 0.45)),
            (fan_cx + r_out * math.cos(ang + da * 0.45), fan_cy + r_out * math.sin(ang + da * 0.45)),
            (fan_cx + r_in * math.cos(ang + da), fan_cy + r_in * math.sin(ang + da)),
        ]
        extrude_xy(body, ray_poly, fan_z + 0.09, fan_z + 0.13, "brass-dark" if k % 2 == 0 else "deco-cream")
    # Thin golden Art-Deco concentric arc strips
    for r_arc in (2.42, 3.16):
        pts = [(fan_cx + r_arc * math.cos(math.pi * k / 28), fan_cy + r_arc * math.sin(math.pi * k / 28), fan_z + 0.15) for k in range(29)]
        for a, b in zip(pts, pts[1:]):
            strut(body, a, b, 0.022, 0.022, "brass", sides=6)

    # 4. Tiered Art-Deco Theatre Balcony Boxes framing BOTH rear wings (rich depth!)
    balc_z = bz + 0.65
    # Left two-tier boxes
    _balcony_box(body, -4.85, -3.12, 0.96, balc_z, inward=1.0)
    _balcony_box(body, -4.85, -3.12, 2.38, balc_z + 0.08, inward=1.0)
    # Right two-tier boxes
    _balcony_box(body, 3.18, 4.92, 0.96, balc_z, inward=-1.0)
    _balcony_box(body, 3.18, 4.92, 2.38, balc_z + 0.08, inward=-1.0)

    # 5. Tall fluted Art-Deco teal & gold pilasters dividing the proscenium cleanly
    pil_z = wall - 1.38
    for px, pw in ((-3.48, 0.42), (-2.38, 0.34), (2.72, 0.34), (3.62, 0.42)):
        _deco_pilaster(body, px, 0.0, ceil_y - 0.12, pil_z if abs(px) > 3.0 else bz + 0.48, width=pw, depth=0.26)
    # Warm glowing Art-Deco wall sconces flanking the inner pilasters!
    for sx in (-2.38, 2.72):
        _sconce_globe(body, sx, 2.08, bz + 0.64, normal_z=1.0, scale=1.05)

    # 6. Lush pleated Burgundy & Royal-Navy Velvet Theatre Curtains framing the left & right wings
    wing_z = wall - 1.15
    # Back royal-navy wing drapes for layered depth contrast
    _pleated_curtain(
        body, -4.15, -3.28, 0.0, ceil_y - 0.10, wing_z - 0.36,
        pleats=5, palette=("curtain-navy-deep", "curtain-navy", "curtain-navy-lit"), tie_side=None,
    )
    _pleated_curtain(
        body, 3.36, 4.25, 0.0, ceil_y - 0.10, wing_z - 0.36,
        pleats=5, palette=("curtain-navy-deep", "curtain-navy", "curtain-navy-lit"), tie_side=None,
    )
    # Front grand deep-burgundy velvet side drapes cinched with gold tassel tie-backs!
    _pleated_curtain(
        body, -5.85, -3.85, 0.0, ceil_y - 0.05, wing_z + 0.08,
        pleats=8, palette=("curtain-red-deep", "curtain-red", "curtain-red-lit"), tie_side=-1.0, tie_y=1.55,
    )
    _pleated_curtain(
        body, 3.85, 5.85, 0.0, ceil_y - 0.05, wing_z + 0.08,
        pleats=8, palette=("curtain-red-deep", "curtain-red", "curtain-red-lit"), tie_side=1.0, tie_y=1.55,
    )
    # Grand scalloped Burgundy & Gold Pelmet/Valance framing the top edge of the stage!
    val_z = wing_z + 0.24
    bevel_box(body, (-6.0, 3.55, val_z - 0.14), (6.0, ceil_y + 0.05, val_z + 0.14), "curtain-red-deep", bevel=0.014)
    for k in range(28):
        vx = -5.4 + k * 0.40
        col = "curtain-red-lit" if k % 2 == 0 else "curtain-red"
        drop = 0.26 if k % 2 == 0 else 0.16
        ellipsoid(body, (vx, 3.56, val_z + 0.04), (0.24, drop, 0.14), col, segs=8, rings=4, smooth=False)
        ellipsoid(body, (vx, 3.56 - drop * 0.90, val_z + 0.06), (0.045, 0.055, 0.045), "gold", segs=6, rings=3)
    bevel_box(body, (-6.0, 3.56, val_z + 0.10), (6.0, 3.63, val_z + 0.16), "gold", bevel=0.008)

    # 7. Side Walls (dressed with wainscot, pilasters, gilded posters, and sconces for close-ups!)
    for side_x, inward in ((left + 0.12, 1.0), (right - 0.12, -1.0)):
        bevel_box(body, (side_x - 0.08, 0.0, back_shell), (side_x + 0.08, 0.92, room.front), "wainscot", bevel=0.012)
        bevel_box(body, (side_x - 0.10, 0.88, back_shell), (side_x + 0.10, 0.98, room.front), "brass", bevel=0.008)
        for pz in (-3.6, -1.0, 1.6, 4.2, 6.8):
            bevel_box(body, (side_x - 0.14, 0.0, pz - 0.16), (side_x + 0.14, ceil_y, pz + 0.16), "hall-teal-dark", bevel=0.010)
            bevel_box(body, (side_x + inward * 0.10 - 0.03, 0.98, pz - 0.05), (side_x + inward * 0.10 + 0.03, ceil_y - 0.25, pz + 0.05), "brass-dark", bevel=0.006)
        _show_poster(body, side_x + inward * 0.10, 1.95, -2.3, inward, "curtain-navy", "gold")
        _show_poster(body, side_x + inward * 0.10, 1.95, 0.3, inward, "curtain-red", "spot-teal")
        _show_poster(body, side_x + inward * 0.10, 1.95, 2.9, inward, "hall-teal-lit", "spot-coral")
        for sz in (-2.3, 0.3, 2.9, 5.5):
            ellipsoid(body, (side_x + inward * 0.20, 2.72, sz), (0.09, 0.11, 0.09), "bulbs", segs=8, rings=4)
            bevel_box(body, (side_x + inward * 0.06 - 0.04, 2.52, sz - 0.06), (side_x + inward * 0.06 + 0.04, 2.66, sz + 0.06), "brass", bevel=0.006)

    # 8. Rear Auditorium Wall BEHIND cam_main (strictly behind room.front - 0.55!)
    # Gives reverse.png a gorgeous late-night TV studio control-room balcony!
    opp_z = room.front - 0.55
    bevel_box(body, (left, 0.0, opp_z), (right, ceil_y, opp_z + 0.65), "hall-teal", bevel=0.014)
    bevel_box(body, (left, 0.0, opp_z - 0.08), (right, 0.95, opp_z + 0.04), "wainscot", bevel=0.012)
    bevel_box(body, (left, 0.92, opp_z - 0.10), (right, 1.02, opp_z + 0.06), "brass", bevel=0.008)
    # Velvet acoustic panels flanking the sound booth
    for ax in (-4.4, -2.8, 2.8, 4.4):
        bevel_box(body, (ax - 0.58, 1.24, opp_z - 0.08), (ax + 0.58, 2.98, opp_z + 0.02), "gold", bevel=0.010)
        bevel_box(body, (ax - 0.50, 1.32, opp_z - 0.10), (ax + 0.50, 2.90, opp_z + 0.01), "curtain-red", bevel=0.008)
    # Central TV studio control-room window facing the stage + glowing "ON AIR" sign
    bevel_box(body, (-1.92, 1.28, opp_z - 0.08), (1.92, 2.88, opp_z + 0.04), "wainscot-dark", bevel=0.016)
    bevel_box(body, (-1.82, 1.38, opp_z - 0.13), (1.82, 2.78, opp_z - 0.07), "gold", bevel=0.008)
    bevel_box(body, (-1.75, 1.45, opp_z - 0.16), (1.75, 2.72, opp_z - 0.11), "amber-soft", bevel=0.006)
    # Warm console glow bar, mixing desk silhouette, and window mullions (all clearly in front of glass!)
    bevel_box(body, (-1.75, 1.45, opp_z - 0.19), (1.75, 1.82, opp_z - 0.15), "iron", bevel=0.005)
    for lx, col in ((-1.15, "spot-teal"), (-0.75, "gold"), (-0.35, "on-air-red"), (0.35, "spot-teal"), (0.75, "bulbs"), (1.15, "spot-violet")):
        ellipsoid(body, (lx, 1.66, opp_z - 0.20), (0.048, 0.036, 0.025), col, segs=8, rings=4)
    bevel_box(body, (-1.75, 1.82, opp_z - 0.185), (1.75, 1.98, opp_z - 0.155), "amber-glow", bevel=0.004)
    for mx_m in (-0.60, 0.60):
        bevel_box(body, (mx_m - 0.035, 1.45, opp_z - 0.20), (mx_m + 0.035, 2.72, opp_z - 0.15), "wainscot-dark", bevel=0.006)
    # Glowing "ON AIR" red marquee box above the booth facing -Z toward the stage
    bevel_box(body, (-0.54, 2.98, opp_z - 0.16), (0.54, 3.40, opp_z + 0.02), "brass", bevel=0.012)
    bevel_box(body, (-0.48, 3.04, opp_z - 0.19), (0.48, 3.34, opp_z - 0.12), "on-air-red", bevel=0.008)
    room.sign("on-air-back", "ON AIR", "bulbs", 0.17, (0.0, 3.19, opp_z - 0.21), turn=(0, 180, 0), spacing=1.18)
    for sx in (-3.6, -2.0, 2.0, 3.6):
        _sconce_globe(body, sx, 2.25, opp_z - 0.04, normal_z=-1.0, scale=1.05)

    # 9. Brass-and-Iron Overhead Lighting Truss, Spotlights & Golden "TRENDING" Marquee
    tz = wall - 1.18
    for tx in (-2.55, 2.85):
        strut(body, (tx - 0.10, 0.0, tz), (tx - 0.10, ceil_y, tz), 0.028, 0.028, "iron-mid", sides=6)
        strut(body, (tx + 0.10, 0.0, tz), (tx + 0.10, ceil_y, tz), 0.028, 0.028, "iron-mid", sides=6)
        for ky in range(7):
            strut(body, (tx - 0.10, ky * 0.56, tz), (tx + 0.10, (ky + 1) * 0.56, tz), 0.014, 0.014, "truss-brass", sides=5)
    # Double-chord horizontal brass & iron lighting bridge
    strut(body, (-4.1, 2.88, tz), (4.2, 2.88, tz), 0.036, 0.036, "truss-brass", sides=6)
    strut(body, (-4.1, 3.10, tz), (4.2, 3.10, tz), 0.036, 0.036, "iron-mid", sides=6)
    for rx in (-3.6, -2.8, -2.0, 2.2, 3.0, 3.8):
        strut(body, (rx, 2.88, tz), (rx + 0.36, 3.10, tz), 0.016, 0.016, "truss-brass", sides=5)
    # Theatrical hanging spotlights aimed down at the charts bay & the 3 rosettes
    for lx, yaw, col in (
        (-2.12, 6, "bulbs"),       # Ranking-board hero spot
        (-0.95, 4, "spot-teal"),   # Rosette #1 / lane 1
        (0.15, 0, "bulbs"),        # Rosette #2 / lane 2
        (1.25, -4, "spot-violet"), # Rosette #3 / lane 3
    ):
        _spotlight_can(body, lx, 2.61, tz + 0.06, yaw_deg=yaw, pitch_deg=34, lens_col=col)

    # Grand bulb-studded Golden Art-Deco "TRENDING" Marquee Header overhead
    mz = tz + 0.14
    mx_c = 0.15
    # Stepped brass Art-Deco side wings
    bevel_box(body, (mx_c - 2.18, 2.84, mz - 0.10), (mx_c + 2.18, 3.26, mz + 0.04), "brass-dark", bevel=0.014)
    bevel_box(body, (mx_c - 1.98, 2.72, mz - 0.08), (mx_c + 1.98, 3.38, mz + 0.08), "gold", bevel=0.016)
    bevel_box(body, (mx_c - 1.90, 2.78, mz + 0.04), (mx_c + 1.90, 3.32, mz + 0.12), "iron", bevel=0.010)
    # Warm marquee border bulbs along top & bottom edges of the header
    for k in range(13):
        bx = mx_c - 1.80 + k * 0.30
        ellipsoid(body, (bx, 3.34, mz + 0.11), (0.026, 0.026, 0.022), "bulbs", segs=8, rings=4)
        ellipsoid(body, (bx, 2.76, mz + 0.11), (0.026, 0.026, 0.022), "bulbs", segs=8, rings=4)
    # Illuminated rising equaliser bars flanking TRENDING (teal -> screen-glow -> gold -> coral!)
    eq_cols = ("teal", "screen-glow", "gold", "spot-coral")
    for gx_base, heights in ((mx_c - 1.72, (0.12, 0.22, 0.32, 0.40)), (mx_c + 1.24, (0.16, 0.26, 0.34, 0.42))):
        for k, h in enumerate(heights):
            bx = gx_base + k * 0.12
            bevel_box(body, (bx, 2.84, mz + 0.10), (bx + 0.085, 2.84 + h, mz + 0.145), eq_cols[k], bevel=0.005)
            # Crisp peak cap glow bar
            bevel_box(body, (bx, 2.84 + h + 0.025, mz + 0.105), (bx + 0.085, 2.84 + h + 0.055, mz + 0.148), "bulbs", bevel=0.003)
    room.sign("trending-hdr", "TRENDING", "gold", 0.33, (mx_c, 3.05, mz + 0.16), spacing=1.22)

    return wall


def build_treadmill_and_rosettes(room: Room, wall: float) -> None:
    """Elevated 3-lane Art-Deco stage treadmill (`hit_treadmill`) cleanly behind the Act 3 trio,
    plus 3 giant scalloped county-show blue-tick prize rosettes (`hit_rosettes`) overhead."""
    tz = wall - 0.56
    x0, x1 = -1.52, 1.82

    tm = room.body()
    # Heavy elevated dark-iron & riveted-brass platform base
    bevel_box(tm, (x0, 0.0, tz - 0.48), (x1, 0.28, tz + 0.48), "iron", bevel=0.016)
    bevel_box(tm, (x0 - 0.03, 0.02, tz - 0.50), (x1 + 0.03, 0.09, tz + 0.50), "brass-dark", bevel=0.010)
    # Brushed brass front rail housing the glowing cyan speed strip
    bevel_box(tm, (x0 + 0.04, 0.12, tz + 0.42), (x1 - 0.04, 0.27, tz + 0.51), "brass", bevel=0.010)
    tm.hull(box((x0 + 0.14, 0.175, tz + 0.49), (x1 - 0.14, 0.215, tz + 0.525)), "screen-glow")
    # Decorative corner rivets along the front apron
    for rx in (x0 + 0.10, x0 + 0.85, 0.15, x1 - 0.85, x1 - 0.10):
        ellipsoid(tm, (rx, 0.235, tz + 0.51), (0.018, 0.018, 0.012), "gold", segs=6, rings=3)
    # Running belt surface + 2 thin gleaming brass lane dividers (3 lanes!)
    bevel_box(tm, (x0 + 0.08, 0.24, tz - 0.40), (x1 - 0.08, 0.315, tz + 0.40), "chrome-mid", bevel=0.008)
    for div_z in (tz - 0.135, tz + 0.135):
        bevel_box(tm, (x0 + 0.12, 0.312, div_z - 0.014), (x1 - 0.12, 0.328, div_z + 0.014), "brass-dark", bevel=0.004)
    # Glowing cyan & cream speed chevrons pointing rightward straight into OLD NEWS!
    for i in range(8):
        bx = x0 + 0.28 + i * 0.40
        if bx > x1 - 0.24:
            break
        col = "screen-glow" if i % 2 == 0 else "deco-cream"
        rot_box(tm, (bx, 0.325, tz - 0.15), (0.058, 0.015, 0.28), (0, 28, 0), col, bevel=0.003)
        rot_box(tm, (bx, 0.325, tz + 0.15), (0.058, 0.015, 0.28), (0, -28, 0), col, bevel=0.003)
    # Chunky Art-Deco speed-dial control console on the left end of the treadmill
    cx = x0 - 0.27
    bevel_box(tm, (cx - 0.27, 0.0, tz - 0.36), (cx + 0.27, 1.06, tz + 0.36), "iron", bevel=0.018)
    bevel_box(tm, (cx - 0.29, 0.0, tz - 0.38), (cx + 0.29, 0.12, tz + 0.38), "brass-dark", bevel=0.010)
    bevel_box(tm, (cx - 0.29, 1.02, tz - 0.38), (cx + 0.29, 1.12, tz + 0.38), "brass", bevel=0.012)
    # Illuminated speed dial screen & gauge bezel
    bevel_box(tm, (cx - 0.21, 0.68, tz + 0.30), (cx + 0.21, 0.96, tz + 0.39), "gold", bevel=0.008)
    bevel_box(tm, (cx - 0.18, 0.71, tz + 0.36), (cx + 0.18, 0.93, tz + 0.41), "cream", bevel=0.005)
    # Dial needle arc + redline tick
    strut(tm, (cx, 0.75, tz + 0.42), (cx + 0.09, 0.87, tz + 0.42), 0.012, 0.008, "red", sides=6)
    ellipsoid(tm, (cx, 0.75, tz + 0.42), (0.025, 0.025, 0.015), "iron", segs=8, rings=3)
    # Chunky push buttons + brass speed throttle lever
    for bx, col in ((-0.12, "on-air-red"), (0.0, "gold"), (0.12, "spot-teal")):
        ellipsoid(tm, (cx + bx, 0.54, tz + 0.375), (0.044, 0.044, 0.028), col, segs=10, rings=4)
    strut(tm, (cx + 0.26, 0.78, tz + 0.06), (cx + 0.34, 1.08, tz + 0.12), 0.018, 0.016, "brass", sides=8)
    ellipsoid(tm, (cx + 0.35, 1.10, tz + 0.13), (0.045, 0.045, 0.045), "red", segs=10, rings=5)
    # Short brass-and-iron slide ramp bridging the right end of the treadmill into the OLD NEWS chute!
    rot_box(tm, (x1 + 0.16, 0.26, tz), (0.40, 0.055, 0.72), (0, 0, -14), "brass-dark", bevel=0.008)
    rot_box(tm, (x1 + 0.16, 0.295, tz), (0.36, 0.020, 0.62), (0, 0, -14), "chrome-mid", bevel=0.004)
    room.hotspot("treadmill", tm.finish("treadmill"), strict=False)

    # Three giant scalloped county-show blue-tick prize rosettes suspended cleanly under the 3 spots!
    ros = room.body()
    rz = tz - 0.42
    rank_signs = []
    for idx, (px, ry_ctr, rank_lbl) in enumerate(((-0.95, 1.76, "#1"), (0.15, 1.88, "#2"), (1.25, 1.76, "#3"))):
        # Brass suspension rod + small brass rank medallion above each rosette
        strut(ros, (px, ry_ctr + 0.28, rz), (px, 2.88, rz), 0.020, 0.020, "brass", sides=8)
        strut(ros, (px, ry_ctr + 0.40, rz - 0.02), (px, ry_ctr + 0.40, rz + 0.04), 0.112, 0.112, "gold", sides=14)
        strut(ros, (px, ry_ctr + 0.40, rz + 0.02), (px, ry_ctr + 0.40, rz + 0.055), 0.092, 0.092, "iron", sides=14)
        rank_signs.append(room.sign(f"rosette-rank-{idx + 1}", rank_lbl, "gold", 0.092, (px, ry_ctr + 0.40, rz + 0.072), spacing=1.08))
        # Scalloped blue-tick pleated outer ribbon
        pleats = [
            (px + (0.33 if k % 2 == 0 else 0.265) * math.cos(2 * math.pi * k / 32),
             ry_ctr + (0.33 if k % 2 == 0 else 0.265) * math.sin(2 * math.pi * k / 32))
            for k in range(32)
        ]
        extrude_xy(ros, pleats, rz + 0.01, rz + 0.09, "blue-tick")
        # Gold & royal-blue center emblem with crisp cream checkmark tick
        strut(ros, (px, ry_ctr, rz + 0.08), (px, ry_ctr, rz + 0.125), 0.21, 0.21, "gold", sides=18)
        strut(ros, (px, ry_ctr, rz + 0.115), (px, ry_ctr, rz + 0.148), 0.165, 0.165, "blue-tick", sides=18)
        strut(ros, (px - 0.082, ry_ctr, rz + 0.156), (px - 0.010, ry_ctr - 0.072, rz + 0.156), 0.026, 0.026, "cream", sides=6)
        strut(ros, (px - 0.010, ry_ctr - 0.072, rz + 0.156), (px + 0.105, ry_ctr + 0.074, rz + 0.156), 0.026, 0.026, "cream", sides=6)
        # Twin notched blue silk tails with tiny gold trim tips
        for sx in (-0.105, 0.105):
            tail_poly = [
                (px + sx - 0.058, ry_ctr - 0.56), (px + sx, ry_ctr - 0.46), (px + sx + 0.058, ry_ctr - 0.56),
                (px + sx + 0.058, ry_ctr - 0.16), (px + sx - 0.058, ry_ctr - 0.16),
            ]
            extrude_xy(ros, tail_poly, rz + 0.01, rz + 0.058, "blue-tick")
            strut(ros, (px + sx - 0.048, ry_ctr - 0.48, rz + 0.062), (px + sx + 0.048, ry_ctr - 0.48, rz + 0.062), 0.010, 0.010, "gold", sides=6)
    room.hotspot("rosettes", ros.finish("rosettes"), *rank_signs, strict=False)


def build_vip_and_old_news(room: Room, wall: float) -> None:
    """Left `hit_velvet-rope` VIP stanchions framing the Punland Charts bay, plus right
    industrial brass-and-iron `hit_old-news` trapdoor chute stuffed with yesterday's viral fads."""
    # 1. `hit_velvet-rope` cleanly positioned left of the ranking-board bay (-3.45..-2.42)
    vr = room.body()
    vz = wall + 0.14
    for sx in (-3.45, -2.42):
        lathe(vr, sx, vz, [(0.0, 0.195), (0.045, 0.185), (0.10, 0.08), (0.14, 0.05)], "brass", sides=14)
        strut(vr, (sx, 0.10, vz), (sx, 0.90, vz), 0.030, 0.026, "gold", sides=10)
        lathe(vr, sx, vz, [(0.82, 0.045), (0.86, 0.035), (0.90, 0.05)], "brass-dark", sides=10)
        ellipsoid(vr, (sx, 0.955, vz), (0.062, 0.062, 0.062), "gold", segs=12, rings=6)
    # Lush draped burgundy velvet rope with brass end cuffs
    rope_pts = [(-3.45 + 1.03 * k / 12, 0.84 - 0.23 * math.sin(math.pi * k / 12), vz) for k in range(13)]
    for idx, (a, b) in enumerate(zip(rope_pts, rope_pts[1:])):
        col = "gold" if idx in (0, len(rope_pts) - 2) else "curtain-red-lit"
        strut(vr, a, b, 0.032, 0.032, col, sides=10)
    # Hanging brass "VIP" placard suspended cleanly from the rope dip
    mx = -2.935
    bevel_box(vr, (mx - 0.18, 0.42, vz - 0.022), (mx + 0.18, 0.60, vz + 0.022), "brass", bevel=0.008)
    bevel_box(vr, (mx - 0.15, 0.45, vz + 0.015), (mx + 0.15, 0.57, vz + 0.030), "iron", bevel=0.005)
    vip_lbl = room.sign("vip-lbl", "VIP", "gold", 0.09, (mx, 0.51, vz + 0.044), spacing=1.24)
    room.hotspot("velvet-rope", vr.finish("velvet-rope"), vip_lbl, strict=False)

    # 2. `hit_old-news`: industrial brass-and-iron trapdoor chute stuffed with yesterday's fads!
    on = room.body()
    ox, oz = 2.66, wall - 0.50
    # Heavy riveted iron hopper body + brass corner trim
    bevel_box(on, (ox - 0.60, 0.0, oz - 0.50), (ox + 0.60, 0.46, oz + 0.50), "iron", bevel=0.016)
    bevel_box(on, (ox - 0.62, 0.0, oz - 0.52), (ox + 0.62, 0.09, oz + 0.52), "brass-dark", bevel=0.010)
    for sx in (-0.58, 0.58):
        bevel_box(on, (ox + sx - 0.035, 0.06, oz + 0.46), (ox + sx + 0.035, 0.48, oz + 0.53), "brass", bevel=0.006)
    # Dark deep chute mouth opening
    bevel_box(on, (ox - 0.48, 0.39, oz - 0.38), (ox + 0.48, 0.48, oz + 0.38), "caution-dark", bevel=0.006)
    # Alternating hazard warning stripes across the front lip
    for k in range(6):
        hx = ox - 0.49 + k * 0.175
        bevel_box(on, (hx, 0.33, oz + 0.46), (hx + 0.105, 0.45, oz + 0.525), "caution-gold" if k % 2 == 0 else "caution-dark", bevel=0.003)
    # Small glowing amber caution beacon lamp on front-right rim
    lathe(on, ox + 0.50, oz + 0.36, [(0.45, 0.065), (0.50, 0.058)], "brass", sides=10)
    ellipsoid(on, (ox + 0.50, 0.56, oz + 0.36), (0.052, 0.068, 0.052), "amber-glow", segs=10, rings=5)

    # Wide-open hinged trapdoor lid tilted back with brass frame & bold "OLD NEWS" signage
    rot_box(on, (ox, 1.00, oz - 0.48), (1.14, 1.04, 0.09), (-10, 0, 0), "brass", bevel=0.014)
    rot_box(on, (ox, 1.00, oz - 0.42), (1.00, 0.90, 0.05), (-10, 0, 0), "iron", bevel=0.008)
    # Hinges linking lid to chute
    for hx in (ox - 0.34, ox + 0.34):
        strut(on, (hx, 0.46, oz - 0.46), (hx, 0.50, oz - 0.40), 0.036, 0.036, "brass-dark", sides=8)

    # Yesterday's viral bin quirks peeking hilariously out of the hopper!
    # (a) Tiny wooden skateboard sticking diagonally out (kept cleanly below the NEWS text!)
    rot_box(on, (ox - 0.28, 0.52, oz + 0.14), (0.17, 0.44, 0.04), (22, 14, 28), "skate-deck", bevel=0.010)
    rot_box(on, (ox - 0.28, 0.52, oz + 0.162), (0.12, 0.34, 0.012), (22, 14, 28), "caution-dark", bevel=0.003)
    for wy, wx in ((0.61, -0.37), (0.61, -0.26), (0.44, -0.29), (0.44, -0.18)):
        ellipsoid(on, (ox + wx, wy, oz + 0.11), (0.028, 0.028, 0.026), "skate-wheel", segs=8, rings=4)
    # (b) Crumpled tabloid newspaper poking over the front edge
    rot_box(on, (ox + 0.04, 0.51, oz + 0.16), (0.28, 0.22, 0.035), (-32, 18, -14), "tabloid", bevel=0.008)
    rot_box(on, (ox + 0.08, 0.55, oz + 0.20), (0.22, 0.16, 0.025), (18, -24, 22), "tabloid", bevel=0.006)
    rot_box(on, (ox + 0.06, 0.54, oz + 0.18), (0.14, 0.04, 0.020), (-26, 14, -12), "tabloid-ink", bevel=0.002)
    # (c) Tipped-over brass novelty trophy cup & sourdough starter jar!
    rot_box(on, (ox + 0.30, 0.52, oz - 0.04), (0.13, 0.22, 0.13), (22, 18, -38), "gold", bevel=0.010)
    ellipsoid(on, (ox - 0.02, 0.49, oz - 0.14), (0.088, 0.088, 0.088), "jar-glass", segs=10, rings=5)
    ellipsoid(on, (ox - 0.02, 0.47, oz - 0.14), (0.070, 0.058, 0.070), "starter-dough", segs=8, rings=4)
    strut(on, (ox - 0.02, 0.55, oz - 0.14), (ox - 0.02, 0.59, oz - 0.14), 0.066, 0.066, "on-air-red", sides=10)

    on_s1 = room.sign("old-news-1", "OLD", "gold", 0.25, (ox, 1.19, oz - 0.34), spacing=1.18)
    on_s2 = room.sign("old-news-2", "NEWS", "gold", 0.25, (ox, 0.89, oz - 0.30), spacing=1.18)
    room.hotspot("old-news", on.finish("old-news"), on_s1, on_s2, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(walkable_z=(-0.82, 0.0))
    room = Room("trending", COLOURS, content=fallback)
    body = room.body()
    wall = build_arena_shell(room, body)
    body.finish("trending")

    build_treadmill_and_rosettes(room, wall)
    build_vip_and_old_news(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
