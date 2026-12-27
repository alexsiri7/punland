"""The Inbox (`scene/inbox`, rebuilt as a sumptuous late-night velvet jazz/chat lounge with
messaging quirks): an intimate Act 3 emerald-teal & mahogany lounge where Paws meets Starchy &
Husk across the coffee table.
- Architecture: deep forest-teal wallpapered upper walls with brass-trimmed mahogany wainscoting,
  moulded baseboards & chair rails, fluted mahogany pilasters with brass capitals, coffered dark
  walnut ceiling beams with crown cornice frieze, patterned warm-wood parquet floor, and a plush
  woven burgundy/emerald Persian lounge rug under the seating group.
- Flanking rainy dusk leaded-glass bay windows framed by draped burgundy velvet curtains with gold
  rope tie-backs, looking out to a moody indigo twilight skyline with twinkling distant windows
  and delicate diagonal rain streaks.
- Quirks woven seamlessly into the lounge: glowing teal double-tick (`✓✓`) brass wall sconces,
  subtle framed vintage speech-bubble wall reliefs, warm hanging emerald-and-brass speakeasy
  pendant lamps, lush potted parlor palms in fluted brass planters, and art-deco amber sconces.
- Interactive hotspots (exact contract preserved):
  - `hit_unread` (containing `unread-count`): ornate brass-framed crimson split-flap counter
    suspended on twin collared brass rods from the crown frieze.
  - `hit_seen`: retro walnut-and-brass CRT monitor suspended on twin brass ceiling pipes with
    judgmental half-lidded eyes and glowing `SEEN` caption.
  - `hit_typing`: nervous carrier pigeon frozen beneath a pulsing `• • •` speech bubble on a
    carved mahogany & brass-corbel wall shelf.
  - `hit_pigeonholes`: handsome mahogany mail-cubby cabinet with real recessed 3×2 cubbies, brass
    drawer pulls, glowing miniature banker's desk lamp, and wax-sealed envelopes.
- Facing tufted Chesterfield emerald-teal velvet sofas (`seat_sofa_left`, `seat_sofa_right_1`,
  `seat_sofa_right_2`) across a low mahogany coffee table with coasters, ceramic mugs, and steam.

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
    # Walls, damask & woodwork
    "wall-teal": "#264844",        # deep sumptuous forest-teal velvet wallpaper
    "wall-panel": "#1F3B38",       # darker recessed wall panel shade
    "wall-relief": "#315D57",      # subtle raised speech-bubble damask relief
    "wainscot": "#3B2118",         # rich dark mahogany wainscoting panel
    "wainscot-mid": "#553022",     # warm mahogany stiles, pilasters & rails
    "wainscot-trim": "#6E3E2A",    # burnished mahogany mouldings & tabletop
    "ceiling-dark": "#231713",     # cozy dark walnut ceiling
    "beam-wood": "#351E15",        # coffered mahogany ceiling beams
    # Parquet floor & Persian lounge rug
    "parquet-dark": "#422A1E",     # deep walnut floorboard
    "parquet-warm": "#66412B",     # warm amber-oak parquet band
    "parquet-seam": "#2A1A13",     # dark floor inlay joint
    "rug-field": "#5B2226",        # plush oxblood-burgundy Persian rug field
    "rug-border": "#2C5E57",       # emerald-teal inner border & medallion
    "rug-gold": "#C8A25A",         # woven antique gold rug stripe
    "rug-fringe": "#DFD2B8",       # soft cream tassel fringe
    # Emerald-teal tufted velvet sofas & pillows
    "sofa-teal": "#1F5B50",        # deep emerald-teal velvet upholstery
    "sofa-cushion": "#2F7A6B",     # lit plush velvet seat cushion
    "sofa-tuft": "#143E37",        # deep velvet button-tuft & shadow crease
    "pillow-wine": "#74262B",      # burgundy velvet throw pillow
    "pillow-gold": "#C99D4E",      # warm ochre-gold velvet throw pillow
    # Curtains & rainy dusk windows
    "curtain-dark": "#4D1B21",     # draped velvet curtain shadow fold
    "curtain-lit": "#6D2A32",      # draped velvet curtain lit fold
    "sky-indigo": "#233050",       # rainy dusk twilight sky
    "sky-haze": "#3E4D75",         # moody horizon haze
    "city-dark": "#131A2B",        # distant city rooftops silhouette
    "rain-streak": "#8DA6CC",      # delicate diagonal rain streaks
    # Warm lighting, brass & foliage
    "brass": "#C8A45C",            # burnished antique brass
    "gold": "#E5C680",             # bright brass/gold highlight
    "lamp-amber": "#F5C773",       # self-lit warm milk-glass amber glow
    "lamp-shade-green": "#1D4F44", # emerald banker/speakeasy shade
    "unread-red": "#8F2622",       # deep oxblood crimson split-flap face
    "crt-screen": "#143430",       # moody dark-teal CRT phosphor glass
    "coffee-dark": "#2E1A12",      # rich espresso inside mugs
    "steam-wisp": "#CFC6B8",       # delicate translucent-feel mug steam
    "palm-dark": "#244932",        # deep parlor palm shadow frond
    "palm-mid": "#336645",         # mid parlor palm frond
    "palm-lit": "#4A855C",         # warm-lit parlor palm tip
    "soil": "#2D2118",             # dark potting soil
}


def _pilaster(body, x: float, bz: float, ceil_y: float, *, depth: float = 0.14, width: float = 0.22) -> None:
    """Fluted mahogany wall pilaster with stepped plinth, brass collar bands, and carved capital."""
    hw = width * 0.5
    # Moulded base plinth resting on y = 0
    bevel_box(body, (x - hw - 0.04, 0.0, bz - 0.02), (x + hw + 0.04, 0.20, bz + depth + 0.06), "wainscot", bevel=0.010)
    bevel_box(body, (x - hw - 0.02, 0.19, bz - 0.01), (x + hw + 0.02, 0.30, bz + depth + 0.04), "wainscot-trim", bevel=0.008)
    # Main pilaster shaft
    bevel_box(body, (x - hw, 0.28, bz - 0.01), (x + hw, ceil_y - 0.62, bz + depth), "wainscot-mid", bevel=0.010)
    # Recessed flute strips
    for fx in (-hw * 0.45, 0.0, hw * 0.45):
        bevel_box(body, (x + fx - 0.014, 0.42, bz + depth - 0.01), (x + fx + 0.014, ceil_y - 0.78, bz + depth + 0.014), "wainscot", bevel=0.003)
    # Brass chair-rail & upper collar trim
    for by in (1.02, 1.12, ceil_y - 0.72):
        bevel_box(body, (x - hw - 0.025, by - 0.020, bz - 0.01), (x + hw + 0.025, by + 0.020, bz + depth + 0.032), "brass", bevel=0.005)
    # Stepped capital meeting the crown frieze
    bevel_box(body, (x - hw - 0.035, ceil_y - 0.68, bz - 0.01), (x + hw + 0.035, ceil_y - 0.56, bz + depth + 0.045), "wainscot-trim", bevel=0.009)
    bevel_box(body, (x - hw - 0.055, ceil_y - 0.58, bz - 0.01), (x + hw + 0.055, ceil_y - 0.46, bz + depth + 0.075), "wainscot", bevel=0.010)


def _wainscot_section(body, x0: float, x1: float, bz: float, *, panel_count: int = 2) -> None:
    """Mahogany wainscoting bay with moulded baseboard, raised recessed panels, and dado chair rail."""
    # Backboard
    bevel_box(body, (x0, 0.0, bz - 0.02), (x1, 1.02, bz + 0.055), "wainscot-mid", bevel=0.006)
    # Baseboard / skirting + brass kick strip
    bevel_box(body, (x0, 0.0, bz + 0.04), (x1, 0.16, bz + 0.092), "wainscot", bevel=0.008)
    bevel_box(body, (x0, 0.015, bz + 0.088), (x1, 0.038, bz + 0.098), "brass", bevel=0.002)
    # Moulded dado / chair rail cap
    bevel_box(body, (x0, 0.96, bz + 0.03), (x1, 1.03, bz + 0.115), "wainscot-trim", bevel=0.009)
    bevel_box(body, (x0, 1.025, bz + 0.03), (x1, 1.09, bz + 0.145), "wainscot", bevel=0.009)
    bevel_box(body, (x0, 1.06, bz + 0.132), (x1, 1.08, bz + 0.150), "brass", bevel=0.002)
    # Raised inner mahogany panels with recessed dark frames
    span = (x1 - x0) / max(1, panel_count)
    for i in range(panel_count):
        px0 = x0 + i * span + 0.10
        px1 = x0 + (i + 1) * span - 0.10
        if px1 - px0 < 0.18:
            continue
        bevel_box(body, (px0, 0.25, bz + 0.048), (px1, 0.87, bz + 0.072), "wainscot", bevel=0.006)
        bevel_box(body, (px0 + 0.06, 0.31, bz + 0.066), (px1 - 0.06, 0.81, bz + 0.086), "wainscot-trim", bevel=0.008)


def _brass_panel_frame(body, x0: float, y0: float, x1: float, y1: float, z: float, *, bar: float = 0.028) -> None:
    """Delicate brass picture-frame moulding recessed onto the deep forest-teal upper wallpaper."""
    bevel_box(body, (x0, y0, z), (x1, y1, z + 0.018), "wall-panel", bevel=0.004)
    bevel_box(body, (x0, y1 - bar, z + 0.014), (x1, y1, z + 0.040), "brass", bevel=0.004)
    bevel_box(body, (x0, y0, z + 0.014), (x1, y0 + bar, z + 0.040), "brass", bevel=0.004)
    bevel_box(body, (x0, y0, z + 0.014), (x0 + bar, y1, z + 0.040), "brass", bevel=0.004)
    bevel_box(body, (x1 - bar, y0, z + 0.014), (x1, y1, z + 0.040), "brass", bevel=0.004)
    # Corner brass rosette pips
    for cx in (x0 + bar * 0.5, x1 - bar * 0.5):
        for cy in (y0 + bar * 0.5, y1 - bar * 0.5):
            ellipsoid(body, (cx, cy, z + 0.042), (0.024, 0.024, 0.014), "gold", segs=8, rings=3)


def _speech_bubble_relief(
    body, cx: float, cy: float, z: float, w: float = 0.62, h: float = 0.36, *, flip: bool = False
) -> None:
    """Tasteful vintage embossed speech-bubble relief subtly inset in the velvet wall panel."""
    hw, hh = w * 0.5, h * 0.5
    bevel_box(body, (cx - hw, cy - hh, z), (cx + hw, cy + hh, z + 0.024), "brass", bevel=0.012)
    bevel_box(body, (cx - hw + 0.022, cy - hh + 0.022, z + 0.018), (cx + hw - 0.022, cy + hh - 0.022, z + 0.036), "wall-relief", bevel=0.010)
    sx = -1.0 if flip else 1.0
    tail_outer = [(cx + sx * hw * 0.34, cy - hh + 0.01), (cx + sx * hw * 0.68, cy - hh + 0.01), (cx + sx * hw * 0.80, cy - hh - 0.11)]
    tail_inner = [(cx + sx * hw * 0.40, cy - hh + 0.02), (cx + sx * hw * 0.62, cy - hh + 0.02), (cx + sx * hw * 0.72, cy - hh - 0.07)]
    if flip:
        tail_outer.reverse()
        tail_inner.reverse()
    extrude_xy(body, tail_outer, z + 0.002, z + 0.022, "brass")
    extrude_xy(body, tail_inner, z + 0.018, z + 0.034, "wall-relief")
    # Two subtle horizontal embossed message lines inside the relief
    for ry, rw in ((cy + 0.04, w * 0.56), (cy - 0.05, w * 0.36)):
        bevel_box(body, (cx - w * 0.28, ry - 0.015, z + 0.034), (cx - w * 0.28 + rw, ry + 0.015, z + 0.042), "wall-panel", bevel=0.003)


def _rainy_bay_window(body, cx: float, cy: float, z: float, w: float = 1.56, h: float = 2.18) -> None:
    """Tall rainy dusk leaded-glass bay window with city silhouettes, rain streaks, and velvet curtains."""
    hw, hh = w * 0.5, h * 0.5
    x0, x1 = cx - hw, cx + hw
    y0, y1 = cy - hh, cy + hh

    # Moody indigo twilight sky backing + warm horizon haze band
    bevel_box(body, (x0, y0, z - 0.01), (x1, y1, z + 0.022), "sky-indigo", bevel=0.004)
    bevel_box(body, (x0 + 0.02, y0 + 0.02, z + 0.016), (x1 - 0.02, y0 + h * 0.42, z + 0.028), "sky-haze", bevel=0.002)

    # Distant silhouette skyline buildings + twinkling tiny warm windows outside the glass!
    seed_b = (
        (-0.46, -0.22, 0.72), (-0.24, 0.02, 1.08), (0.00, 0.24, 0.84),
        (0.22, 0.46, 1.18),
    )
    for bx0, bx1, bh_frac in seed_b:
        b_left = cx + bx0 * w
        b_right = cx + bx1 * w
        b_top = y0 + bh_frac * h * 0.58
        bevel_box(body, (b_left, y0 + 0.02, z + 0.024), (b_right, b_top, z + 0.036), "city-dark", bevel=0.004)
        # Tiny amber glowing apartment lights in the rain
        mid_x = 0.5 * (b_left + b_right)
        for wy in (y0 + 0.26, y0 + 0.48, y0 + 0.70, y0 + 0.90):
            if wy < b_top - 0.12:
                for ox in (-0.065, 0.065):
                    if (int((wy * 17 + ox * 31) * 10) % 3) != 0:
                        bevel_box(body, (mid_x + ox - 0.024, wy - 0.024, z + 0.034), (mid_x + ox + 0.024, wy + 0.024, z + 0.042), "lamp-amber", bevel=0.002)

    # Delicate diagonal rain streaks glistening across the dusk glass
    for rx_off, ry_top, rlen in (
        (-0.38, 0.78, 0.34), (-0.24, 0.56, 0.28), (-0.08, 0.82, 0.36),
        (0.10, 0.64, 0.30), (0.28, 0.80, 0.32), (-0.30, 0.36, 0.26),
        (0.02, 0.42, 0.28), (0.34, 0.44, 0.28), (-0.14, 0.24, 0.22),
        (0.18, 0.28, 0.24),
    ):
        px0 = cx + rx_off * w
        py0 = y0 + ry_top * h
        strut(body, (px0, py0, z + 0.044), (px0 - 0.08, py0 - rlen, z + 0.044), 0.005, 0.004, "rain-streak", sides=4)

    # Crisp leaded-glass mahogany frame & mullions
    fw = 0.075
    bevel_box(body, (x0 - fw, y0 - 0.06, z + 0.01), (x1 + fw, y0 + 0.03, z + 0.16), "wainscot-trim", bevel=0.010) # sill
    bevel_box(body, (x0 - fw - 0.03, y1 - 0.02, z + 0.01), (x1 + fw + 0.03, y1 + 0.10, z + 0.14), "wainscot", bevel=0.012) # lintel
    bevel_box(body, (x0 - fw, y1 + 0.08, z + 0.02), (x1 + fw, y1 + 0.14, z + 0.17), "wainscot-trim", bevel=0.009) # cornice cap
    bevel_box(body, (x0 - fw, y0, z + 0.01), (x0 + 0.02, y1, z + 0.10), "wainscot", bevel=0.008)
    bevel_box(body, (x1 - 0.02, y0, z + 0.01), (x1 + fw, y1, z + 0.10), "wainscot", bevel=0.008)
    # Cross mullions (2 vertical, 3 horizontal leaded bars)
    for mx in (cx - w * 0.17, cx + w * 0.17):
        bevel_box(body, (mx - 0.018, y0, z + 0.042), (mx + 0.018, y1, z + 0.072), "wainscot", bevel=0.004)
    for my in (y0 + h * 0.25, y0 + h * 0.52, y0 + h * 0.78):
        bevel_box(body, (x0, my - 0.018, z + 0.042), (x1, my + 0.018, z + 0.072), "wainscot", bevel=0.004)

    # Brass curtain rod with glowing spherical finial orbs
    rod_y = y1 + 0.18
    rod_z = z + 0.19
    strut(body, (x0 - 0.30, rod_y, rod_z), (x1 + 0.30, rod_y, rod_z), 0.022, 0.022, "brass", sides=8)
    for fx in (x0 - 0.32, x1 + 0.32):
        ellipsoid(body, (fx, rod_y, rod_z), (0.048, 0.048, 0.048), "gold", segs=10, rings=5)

    # Sumptuous draped burgundy-plum velvet curtains gathered with gold rope tie-backs!
    for side in (-1.0, 1.0):
        edge_x = cx + side * (hw + 0.08)
        inner_top = cx + side * (hw - 0.36)
        inner_tie = cx + side * (hw - 0.12)
        for fold, foff in enumerate((-0.09, 0.0, 0.09)):
            col = "curtain-lit" if fold == 1 else "curtain-dark"
            fx_top = 0.5 * (edge_x + inner_top) + foff * side * 0.7
            fx_mid = 0.5 * (edge_x + inner_tie) + foff * side * 0.55
            fx_bot = 0.5 * (edge_x + inner_top) + foff * side * 0.85
            fz = rod_z - 0.01 + (0.024 if fold == 1 else 0.0)
            strut(body, (fx_top, rod_y - 0.02, fz), (fx_mid, cy - 0.24, fz + 0.01), 0.072, 0.056, col, sides=8)
            strut(body, (fx_mid, cy - 0.24, fz + 0.01), (fx_bot, y0 - 0.08, fz - 0.01), 0.058, 0.086, col, sides=8)
        # Golden rope tie-back cuff + tassel
        tie_x = 0.5 * (edge_x + inner_tie)
        bevel_box(body, (tie_x - 0.14, cy - 0.28, rod_z - 0.04), (tie_x + 0.14, cy - 0.21, rod_z + 0.09), "brass", bevel=0.010)
        ellipsoid(body, (tie_x - side * 0.11, cy - 0.34, rod_z + 0.05), (0.032, 0.068, 0.032), "gold", segs=8, rings=4)


def _double_tick_sconce(body, sx: float, sy: float, bz: float) -> None:
    """Ornate mahogany-and-brass wall sconce bearing two crisp separated glowing double-checkmark (`✓✓`) neon tubes."""
    bevel_box(body, (sx - 0.30, sy - 0.28, bz), (sx + 0.30, sy + 0.28, bz + 0.048), "wainscot", bevel=0.014)
    bevel_box(body, (sx - 0.26, sy - 0.24, bz + 0.042), (sx + 0.26, sy + 0.24, bz + 0.068), "brass", bevel=0.010)
    bevel_box(body, (sx - 0.23, sy - 0.21, bz + 0.062), (sx + 0.23, sy + 0.21, bz + 0.078), "wall-panel", bevel=0.008)
    # Two clearly separated glowing teal checkmarks `✓ ✓` (wide gap so they never merge into a W!)
    for off in (-0.115, 0.115):
        strut(body, (sx + off - 0.068, sy + 0.005, bz + 0.105), (sx + off - 0.018, sy - 0.090, bz + 0.105), 0.017, 0.017, "screen-glow", sides=8)
        strut(body, (sx + off - 0.018, sy - 0.090, bz + 0.105), (sx + off + 0.068, sy + 0.105, bz + 0.105), 0.017, 0.017, "screen-glow", sides=8)
    # Subtle vertical brass hairline accent dividing the pair so it reads unmistakably as double-tick
    bevel_box(body, (sx - 0.008, sy - 0.14, bz + 0.072), (sx + 0.008, sy + 0.14, bz + 0.088), "wainscot", bevel=0.002)
    # Warm brass candle-glow caps top & bottom so it casts golden lounge warmth
    for dy in (-0.30, 0.30):
        ellipsoid(body, (sx, sy + dy, bz + 0.088), (0.042, 0.036, 0.042), "lamp-amber", segs=8, rings=4)
        bevel_box(body, (sx - 0.065, sy + dy - 0.018, bz + 0.02), (sx + 0.065, sy + dy + 0.018, bz + 0.105), "brass", bevel=0.005)


def _art_deco_sconce(body, sx: float, sy: float, bz: float) -> None:
    """Sleek ribbed amber-glowing art-deco brass sconce flanking the central alcove pilasters."""
    bevel_box(body, (sx - 0.095, sy - 0.22, bz), (sx + 0.095, sy + 0.22, bz + 0.042), "brass", bevel=0.010)
    # Glowing stacked amber milk-glass flute cylinders
    for fx, r, h0, h1 in ((-0.042, 0.026, -0.14, 0.14), (0.0, 0.032, -0.18, 0.20), (0.042, 0.026, -0.14, 0.14)):
        strut(body, (sx + fx, sy + h0, bz + 0.068), (sx + fx, sy + h1, bz + 0.068), r, r * 0.92, "lamp-amber", sides=8)
    bevel_box(body, (sx - 0.082, sy - 0.02, bz + 0.04), (sx + 0.082, sy + 0.02, bz + 0.106), "gold", bevel=0.004)
    bevel_box(body, (sx - 0.082, sy - 0.16, bz + 0.04), (sx + 0.082, sy - 0.12, bz + 0.104), "brass", bevel=0.004)


def _pendant_lamp(body, lx: float, lz: float, ceil_y: float, shade_y: float) -> None:
    """Warm hanging emerald-and-brass speakeasy pendant lamp with glowing milk-glass diffuser."""
    # Ceiling brass canopy rosette
    lathe(body, lx, lz, [(ceil_y - 0.08, 0.042), (ceil_y - 0.03, 0.115), (ceil_y, 0.125)], "brass", sides=12, smooth=False)
    # Suspension rod & upper brass collar
    strut(body, (lx, shade_y + 0.18, lz), (lx, ceil_y - 0.04, lz), 0.015, 0.015, "brass", sides=8)
    lathe(body, lx, lz, [(shade_y + 0.16, 0.055), (shade_y + 0.24, 0.045), (shade_y + 0.28, 0.028)], "gold", sides=10, smooth=False)
    # Sculpted emerald dome shade with bright brass bottom rim
    lathe(
        body,
        lx,
        lz,
        [
            (shade_y, 0.285),
            (shade_y + 0.02, 0.295),
            (shade_y + 0.10, 0.215),
            (shade_y + 0.17, 0.110),
            (shade_y + 0.20, 0.058),
        ],
        "lamp-shade-green",
        sides=16,
        smooth=False,
    )
    lathe(body, lx, lz, [(shade_y - 0.018, 0.285), (shade_y + 0.010, 0.298)], "brass", sides=16, smooth=False)
    # Warm glowing amber milk-glass diffuser globe tucked inside the shade rim
    ellipsoid(body, (lx, shade_y - 0.015, lz), (0.14, 0.085, 0.14), "lamp-amber", segs=12, rings=6)
    ellipsoid(body, (lx, shade_y - 0.045, lz), (0.075, 0.055, 0.075), "bulbs", segs=10, rings=4)


def _parlor_palm(body, x: float, z: float, scale: float = 1.0) -> None:
    """Lush potted parlor palm in a fluted brass planter on a dark walnut tripod stand."""
    s = scale
    # Walnut ring-stand legs
    for deg in (30, 150, 270):
        a = math.radians(deg)
        strut(
            body,
            (x + 0.22 * s * math.cos(a), 0.0, z + 0.22 * s * math.sin(a)),
            (x + 0.16 * s * math.cos(a), 0.34 * s, z + 0.16 * s * math.sin(a)),
            0.024 * s,
            0.028 * s,
            "wainscot",
            sides=6,
        )
    # Fluted antique brass planter bowl + dark decorative rim bands + dark soil bed
    lathe(
        body,
        x,
        z,
        [
            (0.24 * s, 0.14 * s),
            (0.32 * s, 0.22 * s),
            (0.56 * s, 0.26 * s),
            (0.64 * s, 0.24 * s),
            (0.68 * s, 0.275 * s),
        ],
        "brass",
        sides=12,
        smooth=False,
    )
    lathe(body, x, z, [(0.42 * s, 0.254 * s), (0.455 * s, 0.258 * s)], "wainscot", sides=12, smooth=False)
    lathe(body, x, z, [(0.625 * s, 0.252 * s), (0.655 * s, 0.266 * s)], "wainscot", sides=12, smooth=False)
    ellipsoid(body, (x, 0.65 * s, z), (0.22 * s, 0.03 * s, 0.22 * s), "soil", segs=10, rings=3)
    # Graceful arching palm stems & layered low-poly fronds
    fronds = (
        (0, 0.56, 0.42, "palm-dark"),
        (52, 0.50, 0.46, "palm-mid"),
        (108, 0.58, 0.40, "palm-dark"),
        (165, 0.48, 0.50, "palm-mid"),
        (225, 0.56, 0.44, "palm-dark"),
        (292, 0.52, 0.48, "palm-mid"),
        (26, 0.32, 0.62, "palm-lit"),
        (142, 0.34, 0.64, "palm-lit"),
        (258, 0.30, 0.66, "palm-lit"),
    )
    for deg, reach, lift, col in fronds:
        a = math.radians(deg)
        dx, dz = math.cos(a), math.sin(a)
        mid = (x + dx * reach * 0.55 * s, (0.66 + lift * 0.85) * s, z + dz * reach * 0.55 * s)
        tip = (x + dx * reach * s, (0.66 + lift * 0.72) * s, z + dz * reach * s)
        strut(body, (x, 0.64 * s, z), mid, 0.018 * s, 0.012 * s, "palm-dark", sides=5)
        strut(body, mid, tip, 0.012 * s, 0.005 * s, col, sides=5)
        # Sculpted frond leaf diamond blades flanking the stem
        px, pz = -dz, dx
        for t, w_blade in ((0.42, 0.10), (0.68, 0.13), (0.90, 0.09)):
            bx = x + dx * reach * t * s
            by = (0.66 + lift * (0.92 - 0.18 * (t - 0.5) ** 2)) * s
            bz = z + dz * reach * t * s
            yaw = -deg
            rot_box(
                body,
                (bx + px * 0.03 * s, by, bz + pz * 0.03 * s),
                (0.22 * s, 0.022 * s, w_blade * s),
                (14 if t < 0.7 else 24, yaw, -18),
                col,
                bevel=0.004 * s,
            )


def _velvet_pillow(
    body, centre: tuple[float, float, float], size: tuple[float, float, float], rot_deg: tuple[float, float, float], col: str
) -> None:
    """Plump chamfered velvet throw pillow with subtle corner piping feel."""
    rot_box(body, centre, size, rot_deg, col, bevel=0.028)


def _framed_lounge_print(body, cx: float, cy: float, z: float, *, vertical: bool = True, facing: float = 1.0) -> None:
    """Framed vintage jazz/chat lounge print for side & reverse walls (axis along Z if facing=0, else X)."""
    w, h = 0.78, 1.06
    if vertical:  # mounted on X=const side wall, facing along +X/-X
        in_x = facing
        x0, x1 = (z, z + 0.045) if in_x > 0 else (z - 0.045, z)
        bevel_box(body, (x0, cy - h * 0.5, cx - w * 0.5), (x1, cy + h * 0.5, cx + w * 0.5), "brass", bevel=0.008)
        mx0, mx1 = (z + 0.032, z + 0.056) if in_x > 0 else (z - 0.056, z - 0.032)
        bevel_box(body, (mx0, cy - h * 0.44, cx - w * 0.43), (mx1, cy + h * 0.44, cx + w * 0.43), "cream", bevel=0.004)
        px0, px1 = (z + 0.050, z + 0.064) if in_x > 0 else (z - 0.064, z - 0.050)
        bevel_box(body, (px0, cy - h * 0.36, cx - w * 0.35), (px1, cy + h * 0.36, cx + w * 0.35), "wall-panel", bevel=0.003)
        # Abstract speech-bubble motif inside the art print
        ax0, ax1 = (z + 0.060, z + 0.072) if in_x > 0 else (z - 0.072, z - 0.060)
        bevel_box(body, (ax0, cy - 0.02, cx - 0.18), (ax1, cy + 0.20, cx + 0.18), "sofa-cushion", bevel=0.006)
        bevel_box(body, (ax0, cy - 0.22, cx - 0.12), (ax1, cy - 0.08, cx + 0.20), "pillow-gold", bevel=0.005)
    else:  # mounted on Z=const rear wall, facing toward -Z
        bevel_box(body, (cx - w * 0.5, cy - h * 0.5, z - 0.045), (cx + w * 0.5, cy + h * 0.5, z), "brass", bevel=0.008)
        bevel_box(body, (cx - w * 0.43, cy - h * 0.44, z - 0.056), (cx + w * 0.43, cy + h * 0.44, z - 0.032), "cream", bevel=0.004)
        bevel_box(body, (cx - w * 0.35, cy - h * 0.36, z - 0.064), (cx + w * 0.35, cy + h * 0.36, z - 0.050), "wall-panel", bevel=0.003)
        bevel_box(body, (cx - 0.18, cy - 0.02, z - 0.072), (cx + 0.18, cy + 0.20, z - 0.060), "sofa-cushion", bevel=0.006)
        bevel_box(body, (cx - 0.20, cy - 0.22, z - 0.072), (cx + 0.12, cy - 0.08, z - 0.060), "pillow-gold", bevel=0.005)


def build_whatsapp_lounge(room: Room, body) -> float:
    """Sumptuous late-night emerald-velvet chat lounge shell, parquet floor, Persian rug,
    pilasters, wainscoting, rainy dusk bay windows, vintage speech reliefs, and pendant lamps."""
    lens = room.lens
    wall = lens.depth_at(485)
    left, right = room.sides(wall)
    left -= 1.6
    right += 1.6
    back_shell = wall - 1.25
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 0.46  # cozy intimate lounge ceiling height (~4.32 m)

    # 1. Patterned warm-wood parquet floor (walkable floor flat at y = 0 + apron behind camera)
    room.floor([(-12, wall - 1.25), (12, wall - 1.25), (12, FRONT), (-12, FRONT)], "parquet-dark")
    body.plate([(-12, 0, FRONT), (12, 0, FRONT), (12, 0, 5.5), (-12, 0, 5.5)], "parquet-dark", UP)

    # Alternating warm amber-oak parquet checkerboard tiles & crisp inlay seams across floor
    tile_w, tile_d = 0.72, 0.72
    z_start = back_shell
    row = 0
    while z_start < room.front - 0.6:
        z_end = min(z_start + tile_d, room.front - 0.6)
        for col in range(-12, 13):
            x0, x1 = col * tile_w, (col + 1) * tile_w
            if x1 < left or x0 > right:
                continue
            if (row + col) % 2 == 0:
                body.plate([(x0 + 0.012, 0.001, z_start + 0.012), (x1 - 0.012, 0.001, z_start + 0.012),
                            (x1 - 0.012, 0.001, z_end - 0.012), (x0 + 0.012, 0.001, z_end - 0.012)], "parquet-warm", UP)
        body.plate([(left, 0.002, z_start - 0.010), (right, 0.002, z_start - 0.010),
                    (right, 0.002, z_start + 0.010), (left, 0.002, z_start + 0.010)], "parquet-seam", UP)
        z_start += tile_d
        row += 1
    for col in range(-12, 13):
        lx = col * tile_w
        if left <= lx <= right:
            body.plate([(lx - 0.010, 0.002, back_shell), (lx + 0.010, 0.002, back_shell),
                        (lx + 0.010, 0.002, room.front - 0.6), (lx - 0.010, 0.002, room.front - 0.6)], "parquet-seam", UP)

    # 2. Plush woven Persian / emerald-burgundy lounge rug under the seating group!
    rx0, rx1, rz0, rz1 = -2.52, 2.58, wall - 0.88, wall + 1.05
    body.plate([(rx0, 0.004, rz0), (rx1, 0.004, rz0), (rx1, 0.004, rz1), (rx0, 0.004, rz1)], "rug-field", UP)
    # Antique gold outer framing band
    bw = 0.09
    for bq in (
        [(rx0 + 0.08, 0.0055, rz0 + 0.08), (rx1 - 0.08, 0.0055, rz0 + 0.08), (rx1 - 0.08, 0.0055, rz0 + 0.08 + bw), (rx0 + 0.08, 0.0055, rz0 + 0.08 + bw)],
        [(rx0 + 0.08, 0.0055, rz1 - 0.08 - bw), (rx1 - 0.08, 0.0055, rz1 - 0.08 - bw), (rx1 - 0.08, 0.0055, rz1 - 0.08), (rx0 + 0.08, 0.0055, rz1 - 0.08)],
        [(rx0 + 0.08, 0.0055, rz0 + 0.08), (rx0 + 0.08 + bw, 0.0055, rz0 + 0.08), (rx0 + 0.08 + bw, 0.0055, rz1 - 0.08), (rx0 + 0.08, 0.0055, rz1 - 0.08)],
        [(rx1 - 0.08 - bw, 0.0055, rz0 + 0.08), (rx1 - 0.08, 0.0055, rz0 + 0.08), (rx1 - 0.08, 0.0055, rz1 - 0.08), (rx1 - 0.08 - bw, 0.0055, rz1 - 0.08)],
    ):
        body.plate(bq, "rug-gold", UP)
    # Emerald-teal inner field border & central woven diamond medallion
    body.plate([(rx0 + 0.28, 0.005, rz0 + 0.28), (rx1 - 0.28, 0.005, rz0 + 0.28),
                (rx1 - 0.28, 0.005, rz1 - 0.28), (rx0 + 0.28, 0.005, rz1 - 0.28)], "rug-border", UP)
    body.plate([(rx0 + 0.36, 0.006, rz0 + 0.36), (rx1 - 0.36, 0.006, rz0 + 0.36),
                (rx1 - 0.36, 0.006, rz1 - 0.36), (rx0 + 0.36, 0.006, rz1 - 0.36)], "rug-field", UP)
    rcx, rcz = 0.5 * (rx0 + rx1), 0.5 * (rz0 + rz1)
    body.plate([(rcx, 0.007, rcz - 0.42), (rcx + 0.68, 0.007, rcz), (rcx, 0.007, rcz + 0.42), (rcx - 0.68, 0.007, rcz)], "rug-gold", UP)
    body.plate([(rcx, 0.008, rcz - 0.32), (rcx + 0.52, 0.008, rcz), (rcx, 0.008, rcz + 0.32), (rcx - 0.52, 0.008, rcz)], "rug-border", UP)
    # Subtle cream tassel fringe on left and right rug ends
    tz = rz0 + 0.06
    while tz < rz1 - 0.04:
        for fx0, fx1 in ((rx0 - 0.11, rx0), (rx1, rx1 + 0.11)):
            body.plate([(fx0, 0.004, tz), (fx1, 0.004, tz), (fx1, 0.004, tz + 0.048), (fx0, 0.004, tz + 0.048)], "rug-fringe", UP)
        tz += 0.12

    # 3. Closed interior lounge shell (zero void in scene.png, overview.png, or reverse.png!)
    room.shell(body, left, right, back_shell, ceil_y, "wall-teal", floor="parquet-dark", ceiling=None)
    body.plate(
        [(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
         (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)],
        "ceiling-dark",
        (0, -1, 0),
    )
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "wall-teal")

    # Coffered dark mahogany ceiling beams & stepped crown moulding frieze across top of back wall!
    bevel_box(body, (left, ceil_y - 0.48, back_shell), (right, ceil_y, back_shell + 0.16), "wainscot", bevel=0.012)
    bevel_box(body, (left, ceil_y - 0.58, back_shell), (right, ceil_y - 0.46, back_shell + 0.22), "wainscot-trim", bevel=0.010)
    bevel_box(body, (left, ceil_y - 0.62, back_shell), (right, ceil_y - 0.57, back_shell + 0.19), "brass", bevel=0.004)
    # Cross beams running from back wall to rear wall
    for bx in (-5.35, -3.28, -1.55, 1.55, 3.28, 5.35):
        bevel_box(body, (bx - 0.11, ceil_y - 0.32, back_shell), (bx + 0.11, ceil_y, room.front), "beam-wood", bevel=0.012)
    for bz_beam in (-2.2, 0.8, 3.8, 6.8):
        bevel_box(body, (left, ceil_y - 0.26, bz_beam - 0.09), (right, ceil_y, bz_beam + 0.09), "beam-wood", bevel=0.010)

    # 4. Back wall architectural rhythm: 5 bays separated by fluted mahogany pilasters!
    pilasters = (-5.35, -3.28, -1.55, 1.55, 3.28, 5.35)
    for px in pilasters:
        _pilaster(body, px, back_shell, ceil_y)
    # Wainscoting filling every bay (including far outer wings out to left/right)
    _wainscot_section(body, left, -5.35, back_shell, panel_count=3)
    _wainscot_section(body, -5.35, -3.28, back_shell, panel_count=2)
    _wainscot_section(body, -3.28, -1.55, back_shell, panel_count=2)
    _wainscot_section(body, -1.55, 1.55, back_shell, panel_count=3)
    _wainscot_section(body, 1.55, 3.28, back_shell, panel_count=2)
    _wainscot_section(body, 3.28, 5.35, back_shell, panel_count=2)
    _wainscot_section(body, 5.35, right, back_shell, panel_count=3)

    # Recessed brass-trimmed wallpaper panels & tasteful vintage speech-bubble wall reliefs!
    _brass_panel_frame(body, -3.02, 1.24, -1.80, 3.48, back_shell + 0.008)
    _brass_panel_frame(body, -1.30, 1.24, 1.30, 3.48, back_shell + 0.008)
    _brass_panel_frame(body, 1.80, 1.24, 3.02, 3.48, back_shell + 0.008)
    # Subtle embossed speech-bubble reliefs tucked inside the velvet wall bays (centered cleanly between SEEN rods!)
    _speech_bubble_relief(body, -2.35, 3.04, back_shell + 0.02, w=0.58, h=0.32, flip=False)
    _speech_bubble_relief(body, -0.68, 1.72, back_shell + 0.02, w=0.58, h=0.32, flip=True)
    _speech_bubble_relief(body, 0.68, 1.72, back_shell + 0.02, w=0.58, h=0.32, flip=False)
    _speech_bubble_relief(body, 2.38, 3.04, back_shell + 0.02, w=0.58, h=0.32, flip=True)

    # 5. Flanking Rainy Dusk Leaded-Glass Bay Windows with draped velvet curtains!
    _rainy_bay_window(body, -4.31, 2.26, back_shell + 0.01, w=1.42, h=2.04)
    _rainy_bay_window(body, 4.31, 2.26, back_shell + 0.01, w=1.42, h=2.04)

    # 6. Hero glowing double-tick (`✓✓`) brass wall sconces on outer pilasters + art-deco sconces clearly below pendants!
    for sx in (-3.28, 3.28):
        _double_tick_sconce(body, sx, 2.26, back_shell + 0.12)
    for sx in (-1.55, 1.55):
        _art_deco_sconce(body, sx, 1.88, back_shell + 0.12)

    # 7. Two warm emerald-and-brass speakeasy pendant lamps framing the seating area!
    for lx in (-1.38, 1.38):
        _pendant_lamp(body, lx, wall - 0.35, ceil_y, 2.42)

    # 8. Tall lush potted parlor palms in fluted brass planters framing the left & right lounge edges!
    _parlor_palm(body, -2.96, wall - 0.56, scale=0.96)
    _parlor_palm(body, 3.06, wall - 0.56, scale=0.96)

    # 9. Dressed side walls (for closeups and overview shots!)
    for side_x, sign_in in ((left + 0.02, 1.0), (right - 0.02, -1.0)):
        wx0, wx1 = (side_x, side_x + 0.07) if sign_in > 0 else (side_x - 0.07, side_x)
        bevel_box(body, (wx0, 0.0, back_shell), (wx1, 1.04, room.front), "wainscot", bevel=0.008)
        rx0, rx1 = (side_x, side_x + 0.12) if sign_in > 0 else (side_x - 0.12, side_x)
        bevel_box(body, (rx0, 1.00, back_shell), (rx1, 1.08, room.front), "wainscot-trim", bevel=0.006)
        bevel_box(body, (rx0, ceil_y - 0.54, back_shell), (rx1, ceil_y, room.front), "wainscot", bevel=0.008)
        for z_art in (-2.0, 1.0, 4.0, 6.6):
            _framed_lounge_print(body, z_art, 2.22, side_x, vertical=True, facing=sign_in)
        # Warm brass wall sconces between the side-wall prints for cozy close-ups
        for z_sc in (-0.5, 2.5, 5.3):
            sx0, sx1 = (side_x, side_x + 0.06) if sign_in > 0 else (side_x - 0.06, side_x)
            bevel_box(body, (sx0, 2.02, z_sc - 0.08), (sx1, 2.38, z_sc + 0.08), "brass", bevel=0.008)
            gx = side_x + (0.08 if sign_in > 0 else -0.08)
            strut(body, (gx, 2.06, z_sc), (gx, 2.36, z_sc), 0.032, 0.026, "lamp-amber", sides=8)

    # 10. Dressed rear wall behind cam_main (strictly behind room.front - 0.55 = 8.355 so zero occlusion!)
    rev_z = room.front - 0.50
    bevel_box(body, (left, 0.0, rev_z), (right, 1.04, rev_z + 0.10), "wainscot", bevel=0.008)
    bevel_box(body, (left, 1.00, rev_z - 0.04), (right, 1.08, rev_z + 0.10), "wainscot-trim", bevel=0.006)
    bevel_box(body, (left, ceil_y - 0.56, rev_z - 0.04), (right, ceil_y, rev_z + 0.10), "wainscot", bevel=0.008)
    # Fluted pilasters framing the rear speakeasy entrance bay
    for rpx in (-4.4, -1.25, 1.25, 4.4):
        bevel_box(body, (rpx - 0.11, 0.0, rev_z - 0.10), (rpx + 0.11, ceil_y - 0.50, rev_z + 0.02), "wainscot-mid", bevel=0.010)
        bevel_box(body, (rpx - 0.13, 1.00, rev_z - 0.12), (rpx + 0.13, 1.08, rev_z + 0.02), "brass", bevel=0.005)
    # Handsome speakeasy mahogany entrance door centered on the rear wall
    bevel_box(body, (-0.82, 0.0, rev_z - 0.08), (0.82, 2.52, rev_z + 0.06), "wainscot-trim", bevel=0.012)
    bevel_box(body, (-0.70, 0.0, rev_z - 0.12), (0.70, 2.40, rev_z + 0.02), "wainscot", bevel=0.010)
    # Recessed lower & upper moulded door panels
    for py0, py1 in ((0.18, 0.92), (1.16, 2.24)):
        bevel_box(body, (-0.52, py0, rev_z - 0.132), (0.52, py1, rev_z - 0.11), "wainscot-trim", bevel=0.008)
    # Glowing amber arched speakeasy porthole glass + brass handle
    ellipsoid(body, (0.0, 1.72, rev_z - 0.14), (0.24, 0.30, 0.03), "brass", segs=12, rings=4)
    ellipsoid(body, (0.0, 1.72, rev_z - 0.155), (0.18, 0.24, 0.025), "lamp-amber", segs=12, rings=4)
    ellipsoid(body, (0.50, 1.08, rev_z - 0.16), (0.045, 0.045, 0.045), "brass", segs=8, rings=4)
    # Flanking vintage framed lounge prints & brass wall sconces on rear wall
    for rx_art in (-3.2, -1.9, 1.9, 3.2):
        _framed_lounge_print(body, rx_art, 2.18, rev_z, vertical=False)
    for rx_sc in (-2.55, 2.55):
        bevel_box(body, (rx_sc - 0.09, 2.02, rev_z - 0.06), (rx_sc + 0.09, 2.38, rev_z), "brass", bevel=0.008)
        strut(body, (rx_sc, 2.06, rev_z - 0.08), (rx_sc, 2.36, rev_z - 0.08), 0.034, 0.028, "lamp-amber", sides=8)

    return wall


def build_sofas_and_table(room: Room, body, wall: float) -> None:
    """Tufted emerald-teal Chesterfield velvet sofas + ornate mahogany coffee table with coasters,
    steaming coffee mugs, registering `seat_sofa_left`, `seat_sofa_right_1`, and `seat_sofa_right_2`!"""
    sz = wall - 0.35

    # --- Left plush tufted velvet armchair/sofa (Paws faces right toward Starchy & Husk) ---
    lx = -1.45
    # Base plinth frame + brass tack trim
    bevel_box(body, (lx - 0.58, 0.10, sz - 0.44), (lx + 0.50, 0.38, sz + 0.44), "sofa-teal", bevel=0.024)
    bevel_box(body, (lx - 0.58, 0.15, sz + 0.42), (lx + 0.50, 0.18, sz + 0.455), "brass", bevel=0.003)
    # Plump bevelled velvet seat cushion with subtle seam tufting
    bevel_box(body, (lx - 0.46, 0.35, sz - 0.36), (lx + 0.47, 0.485, sz + 0.37), "sofa-cushion", bevel=0.028)
    for tx, tz in ((lx - 0.18, sz - 0.08), (lx + 0.14, sz - 0.08), (lx - 0.18, sz + 0.14), (lx + 0.14, sz + 0.14)):
        ellipsoid(body, (tx, 0.48, tz), (0.024, 0.012, 0.024), "sofa-tuft", segs=8, rings=3)
    # Sculpted Chesterfield back & rolled left armrest!
    bevel_box(body, (lx - 0.58, 0.36, sz - 0.44), (lx + 0.48, 0.98, sz - 0.22), "sofa-teal", bevel=0.032)
    strut(body, (lx - 0.56, 0.98, sz - 0.33), (lx + 0.48, 0.98, sz - 0.33), 0.125, 0.125, "sofa-teal", sides=10)
    # Button tufts across backrest
    for bx in (lx - 0.24, lx + 0.04, lx + 0.30):
        for by in (0.62, 0.82):
            ellipsoid(body, (bx, by, sz - 0.215), (0.022, 0.022, 0.012), "sofa-tuft", segs=6, rings=3)
    bevel_box(body, (lx - 0.60, 0.36, sz - 0.44), (lx - 0.34, 0.88, sz + 0.44), "sofa-teal", bevel=0.028)
    strut(body, (lx - 0.48, 0.88, sz - 0.44), (lx - 0.48, 0.88, sz + 0.44), 0.135, 0.135, "sofa-teal", sides=10)
    # Rolled front armrest smooth brass ring + recessed velvet button cap
    ellipsoid(body, (lx - 0.48, 0.88, sz + 0.445), (0.068, 0.068, 0.018), "brass", segs=14, rings=4)
    ellipsoid(body, (lx - 0.48, 0.88, sz + 0.456), (0.042, 0.042, 0.014), "sofa-tuft", segs=12, rings=3)
    # Cozy velvet throw pillows tucked into corner
    _velvet_pillow(body, (lx - 0.24, 0.64, sz - 0.06), (0.28, 0.28, 0.095), (12, 34, -8), "pillow-wine")
    _velvet_pillow(body, (lx - 0.06, 0.60, sz - 0.16), (0.22, 0.22, 0.082), (16, -12, 10), "pillow-gold")
    # Turned mahogany legs with antique brass ferrules
    for fx in (lx - 0.48, lx + 0.40):
        for fz in (sz - 0.34, sz + 0.34):
            lathe(body, fx, fz, [(0.0, 0.024), (0.045, 0.028)], "brass", sides=8, smooth=False)
            lathe(body, fx, fz, [(0.042, 0.028), (0.12, 0.044)], "wainscot", sides=8, smooth=False)
    # Seats are at the cushions' front edges, turned only part of the way to each other, so the
    # sitters' legs hang down in front of the sofas instead of through the cushions; whoever talks
    # twists the rest of the way.
    room.seat("sofa_left", (lx + 0.10, 0.48, sz + 0.42), facing=28, kind="banquette")

    # --- Right plush tufted two-seater Chesterfield velvet sofa (Starchy & Husk face left!) ---
    rx = 1.48
    bevel_box(body, (rx - 0.62, 0.10, sz - 0.44), (rx + 0.68, 0.38, sz + 0.44), "sofa-teal", bevel=0.024)
    bevel_box(body, (rx - 0.62, 0.15, sz + 0.42), (rx + 0.68, 0.18, sz + 0.455), "brass", bevel=0.003)
    # Split double plush velvet seat cushions
    bevel_box(body, (rx - 0.56, 0.35, sz - 0.37), (rx + 0.01, 0.485, sz + 0.38), "sofa-cushion", bevel=0.028)
    bevel_box(body, (rx + 0.03, 0.35, sz - 0.37), (rx + 0.60, 0.485, sz + 0.38), "sofa-cushion", bevel=0.028)
    for tx, tz in ((rx - 0.30, sz - 0.08), (rx - 0.30, sz + 0.14), (rx + 0.30, sz - 0.08), (rx + 0.30, sz + 0.14)):
        ellipsoid(body, (tx, 0.48, tz), (0.024, 0.012, 0.024), "sofa-tuft", segs=8, rings=3)
    # Rolled Chesterfield backrest & right armrest
    bevel_box(body, (rx - 0.62, 0.36, sz - 0.46), (rx + 0.68, 0.98, sz - 0.24), "sofa-teal", bevel=0.032)
    strut(body, (rx - 0.62, 0.98, sz - 0.35), (rx + 0.68, 0.98, sz - 0.35), 0.125, 0.125, "sofa-teal", sides=10)
    for bx in (rx - 0.42, rx - 0.12, rx + 0.18, rx + 0.44):
        for by in (0.62, 0.82):
            ellipsoid(body, (bx, by, sz - 0.235), (0.022, 0.022, 0.012), "sofa-tuft", segs=6, rings=3)
    bevel_box(body, (rx + 0.46, 0.36, sz - 0.46), (rx + 0.72, 0.88, sz + 0.44), "sofa-teal", bevel=0.028)
    strut(body, (rx + 0.59, 0.88, sz - 0.46), (rx + 0.59, 0.88, sz + 0.44), 0.135, 0.135, "sofa-teal", sides=10)
    ellipsoid(body, (rx + 0.59, 0.88, sz + 0.445), (0.068, 0.068, 0.018), "brass", segs=14, rings=4)
    ellipsoid(body, (rx + 0.59, 0.88, sz + 0.456), (0.042, 0.042, 0.014), "sofa-tuft", segs=12, rings=3)
    # Throw pillows tucked cleanly into the right corner
    _velvet_pillow(body, (rx + 0.34, 0.64, sz - 0.06), (0.28, 0.28, 0.095), (12, -34, 8), "pillow-gold")
    _velvet_pillow(body, (rx + 0.12, 0.60, sz - 0.17), (0.22, 0.22, 0.082), (16, 14, -10), "pillow-wine")
    # Turned mahogany legs with brass ferrules
    for fx in (rx - 0.52, rx + 0.58):
        for fz in (sz - 0.36, sz + 0.36):
            lathe(body, fx, fz, [(0.0, 0.024), (0.045, 0.028)], "brass", sides=8, smooth=False)
            lathe(body, fx, fz, [(0.042, 0.028), (0.12, 0.044)], "wainscot", sides=8, smooth=False)
    room.seat("sofa_right_1", (rx - 0.27, 0.48, sz + 0.42), facing=-28, kind="banquette")
    room.seat("sofa_right_2", (rx + 0.22, 0.48, sz + 0.42), facing=-32, kind="banquette")

    # --- Low ornate mahogany coffee table with coasters, ceramic coffee mugs & steam wisps ---
    tx, tz = 0.0, sz + 0.10
    for dx in (-0.44, 0.44):
        for dz in (-0.25, 0.25):
            lathe(body, tx + dx, tz + dz, [(0.0, 0.022), (0.05, 0.026)], "brass", sides=8, smooth=False)
            lathe(body, tx + dx, tz + dz, [(0.048, 0.026), (0.39, 0.036)], "wainscot", sides=8, smooth=False)
    # Lower stretcher shelf + apron frame
    bevel_box(body, (tx - 0.46, 0.14, tz - 0.24), (tx + 0.46, 0.175, tz + 0.24), "wainscot", bevel=0.008)
    bevel_box(body, (tx - 0.50, 0.34, tz - 0.29), (tx + 0.50, 0.40, tz + 0.29), "wainscot", bevel=0.008)
    # Burnished mahogany tabletop with antique brass edge inlay
    bevel_box(body, (tx - 0.56, 0.395, tz - 0.35), (tx + 0.56, 0.448, tz + 0.35), "brass", bevel=0.014)
    bevel_box(body, (tx - 0.545, 0.41, tz - 0.335), (tx + 0.545, 0.456, tz + 0.335), "wainscot-trim", bevel=0.012)
    # Small brass serving tray under the two detectives' mugs + third mug for Paws
    bevel_box(body, (tx + 0.06, 0.454, tz - 0.16), (tx + 0.44, 0.468, tz + 0.20), "brass", bevel=0.006)
    bevel_box(body, (tx + 0.08, 0.464, tz - 0.14), (tx + 0.42, 0.472, tz + 0.18), "wainscot", bevel=0.004)
    for mx, mz, h_off, steam in ((-0.28, 0.06, 0.0, True), (0.19, -0.04, 0.016, True), (0.33, 0.10, 0.016, False)):
        base_y = 0.456 + h_off
        # Woven coaster disc
        lathe(body, tx + mx, tz + mz, [(base_y, 0.068), (base_y + 0.010, 0.066)], "rug-gold", sides=10, smooth=False)
        # Cream ceramic mug + dark coffee surface + loop handle
        lathe(body, tx + mx, tz + mz, [(base_y + 0.008, 0.046), (base_y + 0.112, 0.052)], "cream", sides=12, smooth=False)
        ellipsoid(body, (tx + mx, base_y + 0.108, tz + mz), (0.044, 0.010, 0.044), "coffee-dark", segs=10, rings=3)
        strut(body, (tx + mx + 0.046, base_y + 0.088, tz + mz), (tx + mx + 0.072, base_y + 0.068, tz + mz), 0.010, 0.010, "cream", sides=5)
        strut(body, (tx + mx + 0.072, base_y + 0.068, tz + mz), (tx + mx + 0.044, base_y + 0.036, tz + mz), 0.010, 0.010, "cream", sides=5)
        if steam:
            ellipsoid(body, (tx + mx - 0.01, base_y + 0.165, tz + mz), (0.016, 0.034, 0.016), "steam-wisp", segs=6, rings=3)
            ellipsoid(body, (tx + mx + 0.015, base_y + 0.215, tz + mz), (0.012, 0.026, 0.012), "steam-wisp", segs=6, rings=3)


def build_inbox_hotspots(room: Room, wall: float) -> None:
    """Interactive lounge hotspots preserving exact contract names: `hit_unread` (`unread-count`),
    `hit_seen`, `hit_typing`, and `hit_pigeonholes`."""
    bz = wall - 1.12
    ceil_y = room.lens.at(640, -10, wall).y + 0.46

    # 1. `hit_unread`: ornate mahogany-and-brass split-flap counter with dynamic `unread-count`!
    un = room.body()
    # Twin collared brass suspension rods anchored cleanly into the upper frieze beam!
    for sx in (-0.62, 0.62):
        strut(un, (sx, 2.94, bz + 0.10), (sx, ceil_y - 0.46, bz + 0.10), 0.026, 0.026, "brass", sides=8)
        lathe(un, sx, bz + 0.10, [(2.94, 0.052), (3.00, 0.046)], "gold", sides=10, smooth=False)
        lathe(un, sx, bz + 0.10, [(ceil_y - 0.56, 0.052), (ceil_y - 0.48, 0.068)], "gold", sides=10, smooth=False)
    # Stepped mahogany backing + burnished antique brass outer bezel
    bevel_box(un, (-1.08, 2.26, bz - 0.04), (1.08, 2.98, bz + 0.12), "wainscot", bevel=0.018)
    bevel_box(un, (-1.02, 2.32, bz + 0.06), (1.02, 2.92, bz + 0.17), "brass", bevel=0.016)
    # Deep crimson oxblood split-flap display face (wide & tall enough for three3d/signs.ts live canvas!)
    bevel_box(un, (-0.94, 2.40, bz + 0.12), (0.94, 2.84, bz + 0.21), "unread-red", bevel=0.010)
    # Subtle split-flap horizontal seam bar behind text + corner brass rivets
    bevel_box(un, (-0.93, 2.612, bz + 0.205), (0.93, 2.628, bz + 0.216), "wainscot", bevel=0.002)
    for rx in (-0.98, 0.98):
        for ry in (2.36, 2.88):
            ellipsoid(un, (rx, ry, bz + 0.18), (0.022, 0.022, 0.014), "gold", segs=8, rings=3)
    # Warm glowing marquee pips along top brass lip
    for bx in (-0.72, -0.36, 0.0, 0.36, 0.72):
        ellipsoid(un, (bx, 2.95, bz + 0.16), (0.026, 0.026, 0.022), "bulbs", segs=8, rings=4)
    cnt = room.sign("unread-count", "42 UNREAD", "cream", 0.26, (0.0, 2.62, bz + 0.235), spacing=1.18)
    room.hotspot("unread", un.finish("unread"), cnt, strict=False)

    # 2. `hit_seen`: retro walnut-and-brass CRT monitor with suspicious half-lidded eyes!
    sn = room.body()
    ex, ey, ez = -2.35, 2.08, bz + 0.16
    # Twin sturdy brass suspension pipes spaced wide to frame the upper speech-bubble relief cleanly!
    for dx_p in (-0.42, 0.42):
        strut(sn, (ex + dx_p, ey + 0.36, ez - 0.02), (ex + dx_p, ceil_y - 0.46, ez - 0.02), 0.022, 0.022, "brass", sides=8)
        lathe(sn, ex + dx_p, ez - 0.02, [(ey + 0.35, 0.044), (ey + 0.42, 0.036)], "gold", sides=8, smooth=False)
    # Retro walnut wooden cabinet + brass trim bezel + recessed dark phosphor CRT tube
    bevel_box(sn, (ex - 0.56, ey - 0.38, ez - 0.24), (ex + 0.56, ey + 0.38, ez + 0.14), "wainscot", bevel=0.026)
    bevel_box(sn, (ex - 0.52, ey - 0.34, ez + 0.08), (ex + 0.52, ey + 0.34, ez + 0.17), "brass", bevel=0.018)
    bevel_box(sn, (ex - 0.45, ey - 0.27, ez + 0.13), (ex + 0.45, ey + 0.27, ez + 0.20), "crt-screen", bevel=0.012)
    # Tiny red standby LED at bottom-right of bezel
    ellipsoid(sn, (ex + 0.41, ey - 0.305, ez + 0.178), (0.018, 0.018, 0.012), "red", segs=6, rings=3)
    # Judgmental half-lidded eyes with separate `seen_pupils` mesh that tracks Paws at runtime!
    pupils = room.body()
    for dx in (-0.185, 0.185):
        ellipsoid(sn, (ex + dx, ey + 0.08, ez + 0.208), (0.128, 0.078, 0.020), "cream", segs=10, rings=4)
        ellipsoid(pupils, (ex + dx, ey + 0.068, ez + 0.226), (0.044, 0.044, 0.012), "chrome-dark", segs=8, rings=3)
        ellipsoid(pupils, (ex + dx - 0.014, ey + 0.082, ez + 0.236), (0.012, 0.012, 0.006), "cream", segs=6, rings=3)
        bevel_box(sn, (ex + dx - 0.136, ey + 0.114, ez + 0.214), (ex + dx + 0.136, ey + 0.172, ez + 0.244), "crt-screen", bevel=0.004)
        bevel_box(sn, (ex + dx - 0.128, ey + 0.106, ez + 0.238), (ex + dx + 0.128, ey + 0.126, ez + 0.250), "brass", bevel=0.003)
    seen_txt = room.sign("seen-txt", "SEEN", "screen-glow", 0.145, (ex, ey - 0.145, ez + 0.225), spacing=1.22)
    room.hotspot("seen", sn.finish("seen"), seen_txt, pupils.finish("seen_pupils"), strict=False)

    # 3. `hit_typing`: nervous carrier pigeon under `• • •` bubble perched on carved mahogany/brass shelf!
    ty = room.body()
    px, py, pz = 2.38, 1.56, bz + 0.24
    # Carved mahogany wall shelf with twin antique brass scroll corbels
    bevel_box(ty, (px - 0.42, py - 0.045, pz - 0.22), (px + 0.42, py + 0.025, pz + 0.18), "wainscot-trim", bevel=0.010)
    bevel_box(ty, (px - 0.44, py - 0.01, pz + 0.165), (px + 0.44, py + 0.018, pz + 0.19), "brass", bevel=0.003)
    for cx_b in (px - 0.28, px + 0.28):
        strut(ty, (cx_b, py - 0.24, bz + 0.03), (cx_b, py - 0.035, pz + 0.10), 0.026, 0.022, "brass", sides=6)
        strut(ty, (cx_b, py - 0.26, bz + 0.02), (cx_b, py - 0.03, bz + 0.02), 0.028, 0.028, "brass", sides=6)
    # Nervous pigeon perched cleanly on the shelf
    _mini_pigeon(ty, px - 0.06, py + 0.025, pz, facing=-1.0, scale=1.06)
    # Tiny brass inkwell & quill cup on the right side of the shelf
    lathe(ty, px + 0.28, pz - 0.02, [(py + 0.025, 0.042), (py + 0.088, 0.032), (py + 0.102, 0.036)], "brass", sides=8, smooth=False)
    strut(ty, (px + 0.28, py + 0.09, pz - 0.02), (px + 0.34, py + 0.24, pz - 0.04), 0.008, 0.004, "cream", sides=5)
    # Sculpted cream typing speech bubble with crisp tail + pulsing `• • •` dots!
    bevel_box(ty, (px - 0.34, py + 0.44, pz - 0.06), (px + 0.32, py + 0.74, pz + 0.06), "brass", bevel=0.018)
    bevel_box(ty, (px - 0.31, py + 0.47, pz - 0.04), (px + 0.29, py + 0.71, pz + 0.085), "cream", bevel=0.016)
    extrude_xy(ty, [(px - 0.12, py + 0.47), (px + 0.02, py + 0.47), (px - 0.05, py + 0.35)], pz - 0.03, pz + 0.08, "cream")
    for dx, r_dot in ((-0.145, 0.038), (-0.01, 0.044), (0.125, 0.038)):
        ellipsoid(ty, (px + dx, py + 0.59, pz + 0.096), (r_dot, r_dot, 0.018), "sofa-teal", segs=10, rings=4)
    room.hotspot("typing", ty.finish("typing"), strict=False)

    # 4. `hit_pigeonholes`: handsome mahogany mail-cubby cabinet with real recessed 3×2 cubbies!
    ph = room.body()
    # Plinth base + main dark mahogany carcass + bevelled crown ledge
    bevel_box(ph, (-0.78, 0.0, bz - 0.04), (0.78, 0.10, bz + 0.28), "wainscot", bevel=0.010)
    bevel_box(ph, (-0.74, 0.08, bz - 0.04), (0.74, 1.08, bz + 0.26), "wainscot", bevel=0.012)
    bevel_box(ph, (-0.80, 1.06, bz - 0.04), (0.80, 1.14, bz + 0.30), "wainscot-trim", bevel=0.012)
    bevel_box(ph, (-0.78, 1.05, bz + 0.28), (0.78, 1.072, bz + 0.305), "brass", bevel=0.003)
    # Two lower mahogany drawers with antique brass cup-pulls
    for dx in (-0.34, 0.34):
        bevel_box(ph, (dx - 0.31, 0.14, bz + 0.23), (dx + 0.31, 0.42, bz + 0.28), "wainscot-trim", bevel=0.008)
        bevel_box(ph, (dx - 0.08, 0.26, bz + 0.275), (dx + 0.08, 0.31, bz + 0.305), "brass", bevel=0.006)
    # Upper recessed 3×2 pigeonhole mail cubby grid with warm brass dividers & label plates!
    bevel_box(ph, (-0.68, 0.48, bz + 0.08), (0.68, 1.02, bz + 0.21), "ceiling-dark", bevel=0.006)
    # Horizontal shelf divider & top/bottom frame lips
    for hy in (0.48, 0.74, 1.01):
        bevel_box(ph, (-0.69, hy - 0.022, bz + 0.08), (0.69, hy + 0.022, bz + 0.275), "wainscot-trim", bevel=0.004)
    for vx in (-0.68, -0.23, 0.23, 0.68):
        bevel_box(ph, (vx - 0.022, 0.48, bz + 0.08), (vx + 0.022, 1.02, bz + 0.275), "wainscot-trim", bevel=0.004)
    # Brass label-holder plates under cubby bays
    for cx_l in (-0.455, 0.0, 0.455):
        for cy_l in (0.48, 0.74):
            bevel_box(ph, (cx_l - 0.09, cy_l - 0.014, bz + 0.272), (cx_l + 0.09, cy_l + 0.014, bz + 0.286), "brass", bevel=0.002)
    # Wax-sealed cream envelopes tucked visibly into the cubbies + resting on the top crown ledge!
    for ox, oy, yaw in ((-0.45, 0.56, 4), (0.0, 0.82, -5), (0.45, 0.56, 6)):
        rot_box(ph, (ox, oy, bz + 0.24), (0.24, 0.032, 0.16), (12, yaw, 0), "cream", bevel=0.004)
        ellipsoid(ph, (ox, oy + 0.018, bz + 0.27), (0.022, 0.018, 0.016), "red", segs=6, rings=3)
    for ox, yaw in ((-0.16, 10), (0.14, -7), (0.44, 5)):
        rot_box(ph, (ox, 1.158, bz + 0.14), (0.24, 0.028, 0.17), (0, yaw, 0), "cream", bevel=0.004)
        ellipsoid(ph, (ox, 1.174, bz + 0.16), (0.024, 0.012, 0.024), "red", segs=6, rings=3)
    # Charming miniature brass-and-emerald banker's desk lamp glowing on the left corner of the cabinet!
    bx_l, bz_l = -0.56, bz + 0.12
    lathe(ph, bx_l, bz_l, [(1.14, 0.092), (1.168, 0.072), (1.19, 0.032)], "brass", sides=10, smooth=False)
    strut(ph, (bx_l, 1.18, bz_l), (bx_l, 1.40, bz_l), 0.016, 0.014, "brass", sides=8)
    strut(ph, (bx_l - 0.11, 1.41, bz_l + 0.02), (bx_l + 0.11, 1.41, bz_l + 0.02), 0.068, 0.068, "lamp-shade-green", sides=10)
    ellipsoid(ph, (bx_l, 1.355, bz_l + 0.02), (0.088, 0.042, 0.048), "lamp-amber", segs=10, rings=4)
    room.hotspot("pigeonholes", ph.finish("pigeonholes"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("starchy", 1.21, -3.28), ("husk", 1.70, -3.28)], walkable_z=(-2.95, 0.0))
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
