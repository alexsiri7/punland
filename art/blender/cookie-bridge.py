"""The Cookie-Bridge (`scene/cookie-bridge`): a charming Punland Indie Dusk cobbled stone arched
European canal footbridge crossing a shimmering dark-teal twilight canal toward THE BIRD PLACE,
completely waylaid in the middle by the Girl-Scout Cookie Badger and her towering 4-tier brass-
and-oak Cookie Trolley ("ACCEPT ALL COOKIES!" / "47 BAKING PARTNERS").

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

# Indie Dusk canal-bridge palette harmonized directly with feed.py so walking through
# THE BIRD PLACE gate feels like crossing the very same twilight Punland neighbourhood.
COLOURS = {
    **ONLINE_COLOURS,
    # Dusk sky & distant city silhouettes
    "sky-dusk": "#2B3148",
    "sky-mid": "#3D4260",
    "sky-horizon": "#746582",
    "sky-mist": "#54526E",
    "city-far": "#464964",
    "city-mid": "#363A52",
    # Shimmering dark-teal twilight canal & reflections
    "canal-deep": "#16353F",
    "canal-mid": "#23525E",
    "canal-ripple": "#3F7C88",
    "canal-reflect-warm": "#8A6B46",
    "canal-reflect-gold": "#DDA85A",
    "canal-reflect-moon": "#97B8C6",
    # Cobbled bridge deck & weathered stonework
    "pavement": "#5D5860",
    "pavement-alt": "#524D56",
    "paving-joints": "#3E3A43",
    "kerb": "#696366",
    "stone": "#A69D8C",
    "stone-warm": "#B4A995",
    "stone-shade": "#81796C",
    "stone-dark": "#5E5951",
    "stone-moss": "#3B4F3E",
    # Wrought iron & heritage fascia matching feed.py
    "iron": "#1E2026",
    "iron-teal": "#386660",
    "fascia": "#1C2B24",
    # Riverside brick & stucco townhouses
    "brick": "#6E4038",
    "brick-warm": "#824D42",
    "stucco": "#96805F",
    "stucco-rose": "#7C5250",
    "stucco-slate": "#4B5266",
    "roof-slate": "#323642",
    "roof-tile": "#683C34",
    "window-glow": "#E8B566",
    "window-frame": "#C9C0AE",
    "curtain": "#B37E3E",
    "dark-pane": "#2B364C",
    # Dusk park trees, planters, boat & Bird Place bluebirds
    "park-grass": "#354B3A",
    "foliage-dark": "#263B32",
    "foliage-mid": "#345243",
    "foliage-lit": "#486B55",
    "trunk": "#4A362A",
    "terracotta": "#9C553E",
    "boat-hull": "#364652",
    "boat-trim": "#9E4C3E",
    "bird-blue": "#4F91CC",
    "bird-dark": "#33638F",
    "birdhouse-blue": "#467EA8",
    "birdhouse-roof": "#2E4F6B",
    # Baked cookies!
    "dough": "#C69049",
    "dough-top": "#D9A860",
    "chip": "#362216",
    "crumb": "#B8823F",
}


def _blue_bird(body, x: float, y: float, z: float, facing: float = 1.0, scale: float = 0.9) -> None:
    """Sculpted plump bluebird (matching feed.py) perched along the Bird Place arch."""
    s = scale
    ellipsoid(body, (x, y + 0.068 * s, z), (0.082 * s, 0.062 * s, 0.058 * s), "bird-blue", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + facing * 0.062 * s, y + 0.130 * s, z), (0.048 * s, 0.046 * s, 0.044 * s), "bird-blue", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - facing * 0.015 * s, y + 0.072 * s, z + 0.052 * s), (0.046 * s, 0.032 * s, 0.018 * s), "bird-dark", segs=6, rings=3, smooth=False)
    strut(body, (x - facing * 0.058 * s, y + 0.068 * s, z), (x - facing * 0.155 * s, y + 0.042 * s, z), 0.028 * s, 0.011 * s, "bird-dark", sides=5)
    strut(body, (x + facing * 0.098 * s, y + 0.130 * s, z), (x + facing * 0.160 * s, y + 0.120 * s, z), 0.015 * s, 0.005 * s, "gold", sides=5)


def _birdhouse(body, x: float, y: float, z: float, scale: float = 0.8) -> None:
    """Quirky painted blue wooden birdhouse welcoming visitors toward The Bird Place."""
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
    ellipsoid(body, (x, y + 0.21 * s, z + 0.150 * s), (0.048 * s, 0.048 * s, 0.015 * s), "iron", segs=8, rings=4)
    strut(body, (x, y + 0.11 * s, z + 0.14 * s), (x, y + 0.105 * s, z + 0.24 * s), 0.012 * s, 0.010 * s, "wood-warm", sides=6)


def _park_tree(body, x: float, y_base: float, z: float, height: float = 3.5, crown_r: float = 1.0) -> None:
    """Sculpted dusk plane tree with branching trunk and layered low-poly canopy."""
    strut(body, (x, y_base, z), (x + 0.04, y_base + height * 0.50, z), 0.16, 0.095, "trunk", sides=7)
    strut(body, (x + 0.03, y_base + height * 0.44, z), (x - 0.36, y_base + height * 0.72, z + 0.08), 0.075, 0.042, "trunk", sides=6)
    strut(body, (x + 0.03, y_base + height * 0.47, z), (x + 0.40, y_base + height * 0.74, z - 0.05), 0.075, 0.042, "trunk", sides=6)
    ellipsoid(body, (x, y_base + height * 0.75, z), (crown_r * 0.94, crown_r * 0.55, crown_r * 0.76), "foliage-dark", segs=9, rings=5, smooth=False)
    ellipsoid(body, (x - 0.40 * crown_r, y_base + height * 0.80, z + 0.12), (crown_r * 0.60, crown_r * 0.46, crown_r * 0.56), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + 0.38 * crown_r, y_base + height * 0.82, z - 0.08), (crown_r * 0.58, crown_r * 0.45, crown_r * 0.54), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - 0.10 * crown_r, y_base + height * 0.95, z + 0.10), (crown_r * 0.66, crown_r * 0.44, crown_r * 0.58), "foliage-lit", segs=8, rings=4, smooth=False)


def _victorian_lantern(body, x: float, y_base: float, z: float, post_h: float = 1.48, scale: float = 1.0) -> None:
    """Victorian cast-iron bridge lantern mounted on a stone pier or lamppost base."""
    s = scale
    lathe(
        body,
        x,
        z,
        [
            (y_base, 0.14 * s),
            (y_base + 0.10 * s, 0.11 * s),
            (y_base + 0.24 * s, 0.068 * s),
            (y_base + post_h, 0.044 * s),
            (y_base + post_h + 0.06 * s, 0.070 * s),
        ],
        "iron",
        sides=10,
    )
    ly0 = y_base + post_h + 0.06 * s
    ly1 = ly0 + 0.42 * s
    bevel_box(body, (x - 0.11 * s, ly0, z - 0.11 * s), (x + 0.11 * s, ly0 + 0.045 * s, z + 0.11 * s), "iron", bevel=0.008 * s)
    bevel_box(body, (x - 0.095 * s, ly0 + 0.045 * s, z - 0.095 * s), (x + 0.095 * s, ly1 - 0.04 * s, z + 0.095 * s), "bulbs", bevel=0.008 * s)
    for sx in (-1, 1):
        for sz in (-1, 1):
            strut(
                body,
                (x + sx * 0.102 * s, ly0 + 0.035 * s, z + sz * 0.102 * s),
                (x + sx * 0.132 * s, ly1 - 0.02 * s, z + sz * 0.132 * s),
                0.012 * s,
                0.012 * s,
                "iron",
                sides=5,
            )
    lathe(body, x, z, [(ly1 - 0.025 * s, 0.175 * s), (ly1 + 0.10 * s, 0.068 * s), (ly1 + 0.18 * s, 0.018 * s)], "iron", sides=8)
    ellipsoid(body, (x, ly1 + 0.19 * s, z), (0.028 * s, 0.028 * s, 0.028 * s), "gold", segs=7, rings=4)


def _mullioned_window(body, cx: float, cy: float, z: float, w: float = 0.72, h: float = 0.96, lit: bool = True, *, flowerbox: bool = False) -> None:
    """Townhouse window facing +Z with stone sill, lintel, warm amber pane, curtains, mullions & optional flowerbox."""
    bevel_box(body, (cx - w * 0.58, cy - h * 0.54, z - 0.02), (cx + w * 0.58, cy - h * 0.45, z + 0.11), "stone", bevel=0.010)
    bevel_box(body, (cx - w * 0.56, cy + h * 0.47, z - 0.02), (cx + w * 0.56, cy + h * 0.56, z + 0.09), "stone", bevel=0.010)
    pane_col = "bulbs" if lit else "dark-pane"
    bevel_box(body, (cx - w * 0.46, cy - h * 0.44, z - 0.01), (cx + w * 0.46, cy + h * 0.44, z + 0.036), pane_col, bevel=0.004)
    if lit:
        bevel_box(body, (cx - w * 0.44, cy - h * 0.42, z + 0.034), (cx + w * 0.44, cy + h * 0.42, z + 0.042), "window-glow", bevel=0.002)
        bevel_box(body, (cx - w * 0.44, cy - h * 0.42, z + 0.040), (cx - w * 0.27, cy + h * 0.42, z + 0.054), "curtain", bevel=0.004)
        bevel_box(body, (cx + w * 0.27, cy - h * 0.42, z + 0.040), (cx + w * 0.44, cy + h * 0.42, z + 0.054), "curtain", bevel=0.004)
    fw = 0.050
    bevel_box(body, (cx - w * 0.52, cy - h * 0.48, z + 0.02), (cx - w * 0.52 + fw, cy + h * 0.48, z + 0.068), "window-frame", bevel=0.004)
    bevel_box(body, (cx + w * 0.52 - fw, cy - h * 0.48, z + 0.02), (cx + w * 0.52, cy + h * 0.48, z + 0.068), "window-frame", bevel=0.004)
    bevel_box(body, (cx - w * 0.52, cy + h * 0.48 - fw, z + 0.02), (cx + w * 0.52, cy + h * 0.48, z + 0.068), "window-frame", bevel=0.004)
    bevel_box(body, (cx - w * 0.52, cy - h * 0.48, z + 0.02), (cx + w * 0.52, cy - h * 0.48 + fw, z + 0.068), "window-frame", bevel=0.004)
    bevel_box(body, (cx - 0.020, cy - h * 0.44, z + 0.044), (cx + 0.020, cy + h * 0.44, z + 0.066), "window-frame", bevel=0.003)
    bevel_box(body, (cx - w * 0.46, cy - 0.020, z + 0.044), (cx + w * 0.46, cy + 0.020, z + 0.066), "window-frame", bevel=0.003)
    if flowerbox:
        bevel_box(body, (cx - w * 0.46, cy - h * 0.49, z + 0.08), (cx + w * 0.46, cy - h * 0.36, z + 0.22), "terracotta", bevel=0.008)
        for dx in (-w * 0.26, 0.0, w * 0.26):
            ellipsoid(body, (cx + dx, cy - h * 0.32, z + 0.15), (0.14, 0.11, 0.10), "foliage-mid", segs=7, rings=3, smooth=False)
            ellipsoid(body, (cx + dx + 0.04, cy - h * 0.28, z + 0.19), (0.045, 0.045, 0.045), "gold" if dx == 0.0 else "red", segs=6, rings=3)


def _side_window(body, x: float, cy: float, cz: float, facing: float, w: float = 0.68, h: float = 0.90, lit: bool = True) -> None:
    """Canal-facing side window (facing +1 for left bank looking +X, -1 for right bank looking -X)."""
    ox = x + facing * 0.02
    bevel_box(body, (x - 0.02, cy - h * 0.52, cz - w * 0.56), (x + facing * 0.10, cy - h * 0.44, cz + w * 0.56), "stone", bevel=0.008)
    bevel_box(body, (x - 0.02, cy + h * 0.46, cz - w * 0.54), (x + facing * 0.08, cy + h * 0.54, cz + w * 0.54), "stone", bevel=0.008)
    pane = "window-glow" if lit else "dark-pane"
    bevel_box(body, (x - 0.01, cy - h * 0.44, cz - w * 0.45), (ox + facing * 0.025, cy + h * 0.44, cz + w * 0.45), pane, bevel=0.004)
    fw = 0.045
    bevel_box(body, (ox, cy - h * 0.46, cz - 0.02), (ox + facing * 0.045, cy + h * 0.46, cz + 0.02), "window-frame", bevel=0.003)
    bevel_box(body, (ox, cy - 0.02, cz - w * 0.46), (ox + facing * 0.045, cy + 0.02, cz + w * 0.46), "window-frame", bevel=0.003)
    bevel_box(body, (ox, cy - h * 0.48, cz - w * 0.50), (ox + facing * 0.045, cy - h * 0.48 + fw, cz + w * 0.50), "window-frame", bevel=0.003)
    bevel_box(body, (ox, cy + h * 0.48 - fw, cz - w * 0.50), (ox + facing * 0.045, cy + h * 0.48, cz + w * 0.50), "window-frame", bevel=0.003)


def _ornate_railing(body, x0: float, x1: float, z: float, y_stone: float = 0.28, y_top: float = 0.90, arch_rise: float = 0.0, *, scrolls: bool = True) -> None:
    """Low carved stone bridge parapet + open ornate wrought-iron balustrade with optional gentle arch."""
    span = x1 - x0
    mid = 0.5 * (x0 + x1)

    def crest(x: float) -> float:
        t = (x - mid) / max(0.01, span * 0.5)
        return arch_rise * max(0.0, 1.0 - t * t)

    # Low stone parapet kerb & coping (kept low so shimmering canal water shines clearly through!)
    bevel_box(body, (x0, -0.10, z - 0.14), (x1, y_stone - 0.05, z + 0.14), "stone-shade", bevel=0.012)
    bevel_box(body, (x0 - 0.03, y_stone - 0.06, z - 0.18), (x1 + 0.03, y_stone + 0.03, z + 0.18), "stone", bevel=0.010)
    # Subtle arched stone coping stones cresting slightly at center
    if arch_rise > 0.01:
        bevel_box(body, (mid - 0.24, y_stone - 0.06, z - 0.20), (mid + 0.24, y_stone + 0.07 + arch_rise * 0.35, z + 0.20), "stone-warm", bevel=0.010)

    # Arched upper & lower iron rails built from crisp segments
    segs = max(8, int(round(span / 0.32)))
    xs = [x0 + span * i / segs for i in range(segs + 1)]
    for a, b in zip(xs, xs[1:]):
        ca, cb = crest(a), crest(b)
        strut(body, (a, y_top + ca, z), (b, y_top + cb, z), 0.024, 0.024, "iron", sides=6)
        strut(body, (a, y_top - 0.12 + ca, z), (b, y_top - 0.12 + cb, z), 0.014, 0.014, "iron", sides=5)
        strut(body, (a, y_stone + 0.10 + ca * 0.25, z), (b, y_stone + 0.10 + cb * 0.25, z), 0.014, 0.014, "iron", sides=5)

    # Forged vertical balusters + ornamental wrought-iron rings in the frieze band
    num_bars = max(4, int(round(span / 0.19)))
    for i in range(1, num_bars):
        bx = x0 + span * i / num_bars
        cy = crest(bx)
        strut(body, (bx, y_stone + 0.02, z), (bx, y_top + cy, z), 0.013, 0.012, "iron", sides=5)
        # Alternating brass collar/finial & decorative frieze scroll ring
        if i % 4 == 0:
            ellipsoid(body, (bx, y_top + cy + 0.032, z), (0.026, 0.026, 0.026), "brass", segs=7, rings=4)
        if scrolls and i < num_bars:
            rx = bx + span / (num_bars * 2)
            ry = y_top - 0.06 + crest(rx)
            for k in range(6):
                a0 = 2.0 * math.pi * k / 6
                a1 = 2.0 * math.pi * (k + 1) / 6
                r = 0.046
                strut(
                    body,
                    (rx + r * math.cos(a0), ry + r * math.sin(a0), z),
                    (rx + r * math.cos(a1), ry + r * math.sin(a1), z),
                    0.008,
                    0.008,
                    "iron",
                    sides=4,
                )


def _canal_townhouse(
    body,
    x0: float,
    x1: float,
    z_front: float,
    z_back: float,
    height: float,
    wall_col: str,
    roof_col: str,
    *,
    facing_canal: float = 0.0,
    gable: bool = True,
    windows_front: int = 2,
    flowerboxes: bool = False,
) -> None:
    """Cozy Punland European canal townhouse with stone plinth, quoins, glowing windows, roof & chimney."""
    cx = 0.5 * (x0 + x1)
    w = x1 - x0
    bevel_box(body, (x0, -0.15, z_back), (x1, height, z_front), wall_col, bevel=0.02)
    # Stone plinth, belt course, cornice
    bevel_box(body, (x0 - 0.05, -0.15, z_back - 0.04), (x1 + 0.05, 0.48, z_front + 0.07), "stone-shade", bevel=0.012)
    bevel_box(body, (x0 - 0.06, 2.30, z_back - 0.04), (x1 + 0.06, 2.43, z_front + 0.09), "stone", bevel=0.010)
    bevel_box(body, (x0 - 0.08, height - 0.14, z_back - 0.06), (x1 + 0.08, height + 0.04, z_front + 0.13), "stone", bevel=0.012)
    # Corner stone quoins on canal-facing corner
    qx = x1 - 0.11 if facing_canal > 0 else x0 + 0.11
    for qy in (0.68, 1.18, 1.68, 2.66, 3.16, 3.66):
        if qy + 0.28 < height - 0.15:
            bevel_box(body, (qx - 0.12, qy, z_front - 0.14), (qx + 0.12, qy + 0.28, z_front + 0.05), "stone", bevel=0.008)

    # Pitched or stepped Dutch-style gable roof + brick chimney pots
    if gable:
        extrude_xy(
            body,
            [(x0 - 0.08, height), (x1 + 0.08, height), (cx, height + min(1.35, w * 0.46))],
            z_back - 0.08,
            z_front + 0.08,
            roof_col,
        )
        # Crisp stone gable coping steps
        extrude_xy(
            body,
            [(x0 - 0.10, height - 0.02), (x0 + 0.08, height - 0.02), (cx, height + min(1.38, w * 0.47)), (cx - 0.12, height + min(1.32, w * 0.44))],
            z_front + 0.03,
            z_front + 0.12,
            "stone",
        )
        extrude_xy(
            body,
            [(x1 - 0.08, height - 0.02), (x1 + 0.10, height - 0.02), (cx + 0.12, height + min(1.32, w * 0.44)), (cx, height + min(1.38, w * 0.47))],
            z_front + 0.03,
            z_front + 0.12,
            "stone",
        )
    else:
        bevel_box(body, (x0 - 0.10, height, z_back - 0.10), (x1 + 0.10, height + 0.45, z_front + 0.06), roof_col, bevel=0.02)

    # Chimney stack + clay pots
    ch_x = x0 + 0.48 if facing_canal > 0 else x1 - 0.48
    bevel_box(body, (ch_x - 0.22, height + 0.15, z_front - 0.90), (ch_x + 0.22, height + 1.15, z_front - 0.46), "brick", bevel=0.012)
    bevel_box(body, (ch_x - 0.27, height + 1.12, z_front - 0.95), (ch_x + 0.27, height + 1.22, z_front - 0.41), "stone", bevel=0.010)
    for dx in (-0.11, 0.11):
        lathe(body, ch_x + dx, z_front - 0.68, [(height + 1.20, 0.065), (height + 1.44, 0.052), (height + 1.48, 0.064)], "terracotta", sides=8)

    # Warm glowing front mullioned windows (upper & ground floor)
    if windows_front >= 2:
        step = w / (windows_front + 1)
        for i in range(windows_front):
            wx = x0 + step * (i + 1)
            if height > 3.8:
                _mullioned_window(body, wx, 3.22, z_front, w=min(0.68, step * 0.62), h=0.98, lit=True, flowerbox=flowerboxes)
            _mullioned_window(body, wx, 1.48, z_front, w=min(0.76, step * 0.66), h=1.08, lit=(i == 0 or windows_front == 2))
    elif windows_front == 1:
        if height > 3.8:
            _mullioned_window(body, cx, 3.22, z_front, w=min(0.72, w * 0.48), h=0.98, lit=True, flowerbox=flowerboxes)
        _mullioned_window(body, cx, 1.48, z_front, w=min(0.80, w * 0.52), h=1.06, lit=True)

    # Side windows glowing out over the canal!
    if facing_canal != 0.0:
        sx = x1 if facing_canal > 0 else x0
        mz = 0.5 * (z_front + z_back)
        for wz in (z_front - 0.85, mz - 0.25):
            if wz > z_back + 0.55:
                if height > 3.8:
                    _side_window(body, sx, 3.18, wz, facing_canal, w=0.64, h=0.92, lit=True)
                _side_window(body, sx, 1.52, wz, facing_canal, w=0.68, h=0.98, lit=(wz == z_front - 0.85))


def _moored_canal_boat(body, cx: float, cz: float) -> None:
    """Tiny storybook moored wooden canal rowboat bobbing softly along the left embankment."""
    y0 = -0.05
    # Tapered dark navy-slate hull with warm rust gunwale stripe
    hull_pts = [
        (cx - 0.36, y0, cz + 0.90), (cx + 0.36, y0, cz + 0.90),
        (cx + 0.45, y0 + 0.25, cz + 0.78), (cx - 0.45, y0 + 0.25, cz + 0.78),
        (cx - 0.38, y0, cz - 0.90), (cx + 0.38, y0, cz - 0.90),
        (cx + 0.46, y0 + 0.25, cz - 0.78), (cx - 0.46, y0 + 0.25, cz - 0.78),
        (cx, y0 + 0.32, cz + 1.24), (cx, y0 + 0.30, cz - 1.22),
    ]
    body.hull(hull_pts, "boat-hull")
    bevel_box(body, (cx - 0.46, y0 + 0.22, cz - 0.80), (cx + 0.46, y0 + 0.28, cz + 0.80), "boat-trim", bevel=0.012)
    # Recessed wooden deck seats (thwarts) & tiny warm glowing bow lantern
    bevel_box(body, (cx - 0.36, y0 + 0.23, cz - 0.66), (cx + 0.36, y0 + 0.265, cz + 0.66), "wood-dark", bevel=0.006)
    for sz in (-0.38, 0.24):
        bevel_box(body, (cx - 0.40, y0 + 0.27, cz + sz - 0.11), (cx + 0.40, y0 + 0.305, cz + sz + 0.11), "wood-warm", bevel=0.006)
    strut(body, (cx, y0 + 0.29, cz + 1.00), (cx, y0 + 0.58, cz + 1.00), 0.016, 0.014, "brass", sides=6)
    ellipsoid(body, (cx, y0 + 0.60, cz + 1.00), (0.058, 0.072, 0.058), "bulbs", segs=8, rings=4)
    # Diagonal mooring rope tying boat bow to left embankment bollard
    strut(body, (cx - 0.10, y0 + 0.28, cz + 0.98), (-2.36, 0.38, cz + 0.65), 0.014, 0.014, "sepia", sides=5)


def _distant_arch_bridge(body, z: float) -> None:
    """Smooth curved European arched stone humpback footbridge spanning the canal for fairytale depth."""
    x0, x1 = -2.95, 2.95
    arch_rx = 1.72
    arch_h = 0.96
    segs = 22

    # Smooth curved stone spandrel outline (extruded cleanly, zero stair-steps!)
    outline = [(x0, -0.15), (x1, -0.15), (x1, 1.18)]
    for i in range(segs, -1, -1):
        t = -1.0 + 2.0 * i / segs
        ax = t * 2.15
        ay = 1.56 - 0.34 * t * t
        outline.append((ax, ay))
    outline.append((x0, 1.18))
    # Build left and right smooth arch spandrel halves + arch opening
    for half_sign in (-1.0, 1.0):
        half = []
        steps = 12
        for i in range(steps + 1):
            frac = i / steps
            ang = math.pi * 0.5 * frac  # 0 at apex -> pi/2 at bank
            ax = half_sign * arch_rx * math.sin(ang)
            ay = max(-0.08, arch_h * math.cos(ang))
            half.append((ax, ay))
        half.append((half_sign * 2.95, -0.08))
        half.append((half_sign * 2.95, 1.18))
        for i in range(steps, -1, -1):
            t = half_sign * (i / steps)
            ax = t * 2.25
            ay = 1.56 - 0.34 * t * t
            half.append((ax, ay))
        if half_sign < 0:
            half.reverse()
        extrude_xy(body, half, z - 0.42, z + 0.42, "stone-shade")

    # Smooth carved stone voussoir arch ring & curved deck coping + wrought-iron top rail
    arc_pts_in = []
    arc_pts_out = []
    deck_pts = []
    for i in range(segs + 1):
        ang = math.pi * i / segs
        t = -1.0 + 2.0 * i / segs
        arc_pts_in.append((arch_rx * math.cos(math.pi - ang), max(-0.06, arch_h * math.sin(math.pi - ang))))
        arc_pts_out.append(((arch_rx + 0.14) * math.cos(math.pi - ang), max(0.06, (arch_h + 0.15) * math.sin(math.pi - ang))))
        deck_pts.append((t * 2.35, 1.56 - 0.34 * t * t))

    for i in range(segs):
        # Smooth voussoir quad ribbon slightly proud of face
        p0, p1 = arc_pts_in[i], arc_pts_in[i + 1]
        q0, q1 = arc_pts_out[i], arc_pts_out[i + 1]
        extrude_xy(body, [p0, p1, q1, q0], z + 0.38, z + 0.47, "stone-warm" if i % 2 == 0 else "stone")
        # Smooth curved coping rail
        d0, d1 = deck_pts[i], deck_pts[i + 1]
        extrude_xy(body, [(d0[0], d0[1] - 0.04), (d1[0], d1[1] - 0.04), (d1[0], d1[1] + 0.07), (d0[0], d0[1] + 0.07)], z - 0.47, z + 0.47, "stone")
        # Sweeping wrought-iron top handrail & slim balusters
        strut(body, (d0[0], d0[1] + 0.50, z + 0.38), (d1[0], d1[1] + 0.50, z + 0.38), 0.018, 0.018, "iron", sides=5)
        if i % 2 == 0:
            strut(body, (d0[0], d0[1] + 0.05, z + 0.38), (d0[0], d0[1] + 0.50, z + 0.38), 0.013, 0.013, "iron", sides=5)

    # Flanking solid bridge abutments on both banks
    bevel_box(body, (x0, -0.15, z - 0.52), (-2.18, 1.24, z + 0.52), "stone-shade", bevel=0.016)
    bevel_box(body, (2.18, -0.15, z - 0.52), (x1, 1.24, z + 0.52), "stone-shade", bevel=0.016)
    # Pair of glowing distant Victorian lamps on the bridge crown flanks
    _victorian_lantern(body, -1.90, 1.20, z + 0.32, post_h=1.18, scale=0.82)
    _victorian_lantern(body, 1.90, 1.20, z + 0.32, post_h=1.18, scale=0.82)


def add_cookie(body, cx: float, cy: float, cz: float, r: float = 0.088, tilt_deg: float = 0.0) -> None:
    """Chunky low-poly golden chocolate-chip cookie with baked rim, sunlit dome, and dark chips."""
    lathe(body, cx, cz, [(cy, r * 0.90), (cy + 0.016, r), (cy + 0.032, r * 0.86)], "dough", sides=8, smooth=False)
    ellipsoid(body, (cx, cy + 0.032, cz), (r * 0.80, 0.010, r * 0.80), "dough-top", segs=7, rings=2, smooth=False)
    ang = math.radians(tilt_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    for dx, dz in ((-r * 0.34, -r * 0.20), (r * 0.30, -r * 0.24), (0.04 * r, r * 0.32), (-r * 0.16, r * 0.08), (r * 0.18, r * 0.05)):
        rx = dx * ca - dz * sa
        rz = dx * sa + dz * ca
        ellipsoid(body, (cx + rx, cy + 0.038, cz + rz), (r * 0.155, 0.009, r * 0.155), "chip", segs=4, rings=2, smooth=False)


def build_canal_bridge_world(room: Room, body) -> float:
    """Real European cobbled canal footbridge at dusk, crossing a shimmering dark-teal twilight
    canal framed by brick-and-stucco townhouses, a distant arched stone bridge, festoon lights,
    and a moored canal boat."""
    back_z = -1.55
    back_shell = -14.8
    left, right = room.sides(back_z)
    left -= 3.4
    right += 3.4
    ceil_y = 7.4

    # 1. Flat walkable cobbled stone bridge deck at y = 0 (strictly preserving contract!)
    # Walkable rect is x in [-3.13, 3.16], z in [-0.82, 0.0].
    room.floor([(-4.6, back_z), (4.6, back_z), (4.6, FRONT), (-4.6, FRONT)], "pavement")
    # Continue cobbled deck behind cam_main up to near parapet so reverse.png is fully grounded
    body.plate([(-4.6, 0.0, FRONT), (4.6, 0.0, FRONT), (4.6, 0.0, room.front - 0.35), (-4.6, 0.0, room.front - 0.35)], "pavement", UP)

    # Tactile alternating stone flagstones & recessed mortar joints across the bridge deck
    for ix in range(-6, 7):
        x0 = ix * 0.68
        if ix % 2 == 0:
            body.plate(
                [(x0 + 0.02, 0.001, back_z + 0.08), (x0 + 0.66, 0.001, back_z + 0.08),
                 (x0 + 0.66, 0.001, -0.05), (x0 + 0.02, 0.001, -0.05)],
                "pavement-alt",
                UP,
            )
            body.plate(
                [(x0 + 0.02, 0.001, 0.05), (x0 + 0.66, 0.001, 0.05),
                 (x0 + 0.66, 0.001, room.front - 0.45), (x0 + 0.02, 0.001, room.front - 0.45)],
                "pavement-alt",
                UP,
            )
        body.plate(
            [(x0 - 0.013, 0.002, back_z + 0.06), (x0 + 0.013, 0.002, back_z + 0.06),
             (x0 + 0.013, 0.002, room.front - 0.40), (x0 - 0.013, 0.002, room.front - 0.40)],
            "paving-joints",
            UP,
        )
    for pz in (-1.18, -0.82, -0.44, -0.06, 0.65, 1.55, 2.55, 3.65, 4.85, 6.10, 7.35):
        body.plate(
            [(-4.6, 0.002, pz - 0.012), (4.6, 0.002, pz - 0.012),
             (4.6, 0.002, pz + 0.012), (-4.6, 0.002, pz + 0.012)],
            "paving-joints",
            UP,
        )
    # Subtle low stone front kerb lip framing the bridge apron without clipping shoes
    bevel_box(body, (-4.6, -0.06, -0.02), (4.6, 0.014, 0.05), "kerb", bevel=0.005)

    # Side stone bridge deck extensions beyond x = ±4.6 connecting smoothly to embankments
    for sx0, sx1 in ((left, -4.6), (4.6, right)):
        body.plate([(sx0, 0.0, back_z), (sx1, 0.0, back_z), (sx1, 0.0, room.front - 0.35), (sx0, 0.0, room.front - 0.35)], "pavement", UP)
    # Lush dusk park lawn behind the right embankment for Bird Place continuity & overview charm
    body.plate([(2.55, 0.345, back_shell + 1.5), (right, 0.345, back_shell + 1.5), (right, 0.345, back_z + 0.04), (2.55, 0.345, back_z + 0.04)], "park-grass", UP)

    # 2. Closed Indie Dusk sky shell (ZERO void in scene.png, reverse.png, or closeups!)
    # Pass floor=None so room.shell does NOT cover our shimmering canal water with a slab at y=-0.002!
    room.shell(body, left, right, back_shell, ceil_y, "sky-dusk", floor=None, ceiling=None)
    # Deep sub-floor safety slab well underneath the canal water & bridge deck
    body.hull(box((left, -0.30, back_shell - 0.2), (right, -0.16, room.front + 0.2)), "canal-deep")
    body.plate(
        [(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2),
         (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)],
        "sky-dusk",
        (0, -1, 0),
    )
    body.hull(box((left, -0.16, back_shell - 0.3), (right, ceil_y, back_shell)), "sky-dusk")
    # Layered luminous twilight horizon bands above the distant arched canal bridge
    body.plate(
        [(left, 2.7, back_shell + 0.05), (right, 2.7, back_shell + 0.05),
         (right, 4.4, back_shell + 0.05), (left, 4.4, back_shell + 0.05)],
        "sky-mid",
        (0, 0, 1),
    )
    body.plate(
        [(left, 1.4, back_shell + 0.06), (right, 1.4, back_shell + 0.06),
         (right, 2.9, back_shell + 0.06), (left, 2.9, back_shell + 0.06)],
        "sky-mist",
        (0, 0, 1),
    )
    body.plate(
        [(left, -0.16, back_shell + 0.07), (right, -0.16, back_shell + 0.07),
         (right, 2.0, back_shell + 0.07), (left, 2.0, back_shell + 0.07)],
        "sky-horizon",
        (0, 0, 1),
    )

    # Sculpted crescent moon & twinkling diamond stars in upper center-left sky (clear of gate sign!)
    mx, my, mz = -0.35, 3.65, back_shell + 0.65
    crescent = []
    for k in range(15):
        a = math.radians(48 + k * (264 / 14))
        crescent.append((mx + 0.48 * math.cos(a), my + 0.48 * math.sin(a)))
    for k in range(13, -1, -1):
        a = math.radians(78 + k * (204 / 13))
        crescent.append((mx + 0.21 + 0.38 * math.cos(a), my + 0.07 + 0.38 * math.sin(a)))
    extrude_xy(body, crescent, mz - 0.06, mz + 0.06, "bulbs")
    for sx, sy, sr in (
        (-1.65, 4.05, 0.075), (-1.12, 3.45, 0.058), (0.62, 3.92, 0.068),
        (1.38, 3.55, 0.052), (0.28, 3.30, 0.048), (-0.85, 4.18, 0.050),
    ):
        extrude_xy(body, [(sx, sy + sr), (sx + sr * 0.45, sy), (sx, sy - sr), (sx - sr * 0.45, sy)], mz - 0.03, mz + 0.03, "bulbs")
        extrude_xy(body, [(sx + sr, sy), (sx, sy + sr * 0.45), (sx - sr, sy), (sx, sy - sr * 0.45)], mz - 0.03, mz + 0.03, "bulbs")

    # Distant silhouetted Punland rooftops, gabled houses, church spires & tiny warm pinprick windows!
    for bx0, bx1, bh, roof, spire, col in (
        (-6.8, -4.8, 3.2, True, False, "city-far"),
        (-4.6, -2.9, 3.6, False, True, "city-mid"),
        (-2.7, -1.2, 2.5, True, False, "city-far"),
        (-1.0, 0.4, 2.1, True, False, "city-mid"),
        (0.55, 2.0, 2.8, False, True, "city-far"),
        (2.2, 3.9, 3.3, True, False, "city-mid"),
        (4.1, 6.6, 3.5, True, False, "city-far"),
    ):
        bz = back_shell + (0.8 if col == "city-far" else 1.45)
        bevel_box(body, (bx0, -0.16, bz - 0.35), (bx1, bh, bz + 0.35), col, bevel=0.02)
        sx = 0.5 * (bx0 + bx1)
        if spire:
            extrude_xy(body, [(sx - 0.42, bh), (sx + 0.42, bh), (sx, bh + 1.40)], bz - 0.25, bz + 0.25, col)
        elif roof:
            extrude_xy(body, [(bx0 - 0.05, bh), (bx1 + 0.05, bh), (sx, bh + 0.65)], bz - 0.28, bz + 0.28, col)
        # Tiny twinkling warm distant townhouse windows
        if bh > 2.0:
            for wy in (1.75, 2.25):
                if wy < bh - 0.2:
                    bevel_box(body, (sx - 0.26, wy, bz + 0.34), (sx - 0.14, wy + 0.18, bz + 0.38), "window-glow", bevel=0.004)
                    bevel_box(body, (sx + 0.12, wy, bz + 0.34), (sx + 0.24, wy + 0.18, bz + 0.38), "window-glow", bevel=0.004)

    # 3. Shimmering Dark-Teal Twilight Canal (NOW cleanly visible above the sub-floor slab!)
    # Base water sheet behind the bridge deck (plus dark ground under the front flanks behind the camera)
    body.plate([(left, -0.06, back_shell), (right, -0.06, back_shell), (right, -0.06, back_z), (left, -0.06, back_z)], "canal-deep", UP)
    body.plate([(left, -0.06, back_z), (right, -0.06, back_z), (right, -0.06, room.front), (left, -0.06, room.front)], "canal-deep", UP)
    # Soft mid-teal current sheen band down the center of the canal
    body.plate([(-1.95, -0.052, back_shell + 0.5), (1.95, -0.052, back_shell + 0.5), (2.28, -0.052, back_z - 0.06), (-2.28, -0.052, back_z - 0.06)], "canal-mid", UP)
    # Gentle moonlight & ripple shimmer strips (varied widths like real rippling twilight water)
    for rz, rw, rx, col in (
        (-2.25, 1.35, -0.14, "canal-ripple"),
        (-2.90, 0.92, 0.34, "canal-ripple"),
        (-3.65, 1.10, -0.22, "canal-reflect-moon"),
        (-4.45, 1.48, 0.12, "canal-ripple"),
        (-5.25, 0.98, -0.32, "canal-reflect-moon"),
        (-6.15, 1.25, -0.06, "canal-ripple"),
        (-6.85, 0.54, -0.18, "canal-reflect-moon"),
        (-7.35, 0.42, -0.20, "canal-reflect-moon"),
        (-7.95, 0.72, -0.14, "canal-reflect-moon"),
        (-8.65, 0.46, -0.22, "canal-reflect-moon"),
        (-9.45, 0.58, -0.16, "canal-reflect-moon"),
        (-10.35, 0.40, -0.20, "canal-reflect-moon"),
        (-11.4, 1.35, -0.05, "canal-ripple"),
    ):
        body.plate(
            [(rx - rw * 0.5, -0.046, rz - 0.085), (rx + rw * 0.5, -0.046, rz - 0.085),
             (rx + rw * 0.5, -0.046, rz + 0.085), (rx - rw * 0.5, -0.046, rz + 0.085)],
            col,
            UP,
        )
    # Warm golden broken reflection glints beneath the bridge lanterns, canal boat & riverside windows!
    for rx, z0, z1, rw, col in (
        (-2.12, -2.08, -2.65, 0.24, "canal-reflect-warm"),
        (-2.10, -2.85, -3.55, 0.18, "canal-reflect-gold"),
        (-2.14, -3.72, -4.15, 0.12, "canal-reflect-warm"),
        (1.98, -2.12, -2.68, 0.24, "canal-reflect-warm"),
        (1.96, -2.88, -3.58, 0.18, "canal-reflect-gold"),
        (2.00, -3.75, -4.15, 0.12, "canal-reflect-warm"),
        (-1.55, -3.05, -3.70, 0.22, "canal-reflect-warm"),
        (-1.53, -3.82, -4.25, 0.12, "canal-reflect-gold"),
        (-1.82, -6.20, -6.85, 0.24, "canal-reflect-warm"),
        (-1.82, -7.05, -7.65, 0.14, "canal-reflect-gold"),
        (1.82, -6.20, -6.85, 0.24, "canal-reflect-warm"),
        (1.82, -7.05, -7.65, 0.14, "canal-reflect-gold"),
    ):
        body.plate(
            [(rx - rw * 0.5, -0.040, z0), (rx + rw * 0.5, -0.040, z0),
             (rx + rw * 0.5, -0.040, z1), (rx - rw * 0.5, -0.040, z1)],
            col,
            UP,
        )

    # 4. Stone Quayside Embankments on BOTH sides of the canal
    for side, x_in, x_out in ((-1, -2.48, left), (1, 2.48, right)):
        lo, hi = (x_out, x_in) if side < 0 else (x_in, x_out)
        bevel_box(body, (lo, -0.15, back_shell + 1.5), (hi, 0.34, back_z + 0.04), "stone-shade", bevel=0.015)
        # Waterline damp stone & mossy band
        mo_lo, mo_hi = (x_in - 0.10, x_in + 0.02) if side < 0 else (x_in - 0.02, x_in + 0.10)
        bevel_box(body, (mo_lo, -0.06, back_shell + 1.5), (mo_hi, 0.11, back_z + 0.04), "stone-moss", bevel=0.008)
        # Light coping lip overhanging the canal
        cp_lo, cp_hi = (x_in - 0.42, x_in + 0.05) if side < 0 else (x_in - 0.05, x_in + 0.42)
        bevel_box(body, (cp_lo, 0.30, back_shell + 1.5), (cp_hi, 0.39, back_z + 0.04), "stone", bevel=0.010)
        # Cast-iron quayside mooring bollards along the canal edge
        bx = x_in - 0.22 if side < 0 else x_in + 0.22
        for bz in (-3.25, -5.85, -7.85):
            lathe(body, bx, bz, [(0.38, 0.11), (0.44, 0.09), (0.62, 0.065), (0.72, 0.105), (0.76, 0.085)], "iron", sides=8)

    # Charming moored wooden canal boat bobbing along the left embankment!
    _moored_canal_boat(body, -1.78, -4.15)

    # 5. Distant Arched Stone Canal Footbridge framing the center view!
    _distant_arch_bridge(body, -9.0)

    # 6. Cozy Brick-and-Stucco Dusk Punland Riverside Townhouses + Dusk Park Trees!
    # Left riverside row: brick terrace right near the bridge, then ochre & slate Dutch-gable houses
    _canal_townhouse(body, -6.4, -2.75, -2.35, -4.95, 4.35, "brick", "roof-slate", facing_canal=1.0, gable=True, windows_front=2, flowerboxes=True)
    _canal_townhouse(body, -6.6, -2.92, -5.15, -7.75, 4.75, "stucco", "roof-tile", facing_canal=1.0, gable=True, windows_front=1)
    _canal_townhouse(body, -6.8, -3.12, -7.95, -10.8, 4.25, "stucco-slate", "roof-slate", facing_canal=1.0, gable=False, windows_front=1)
    # Wall lantern tucked on the fore-left brick corner beside Paws's entrance
    strut(body, (-2.78, 2.08, -2.36), (-2.78, 2.08, -2.08), 0.022, 0.020, "iron", sides=6)
    bevel_box(body, (-2.88, 1.84, -2.18), (-2.68, 2.07, -1.98), "bulbs", bevel=0.008)
    lathe(body, -2.78, -2.08, [(2.06, 0.14), (2.18, 0.04)], "iron", sides=6)

    # Right riverside row behind THE BIRD PLACE gate: lush dusk park trees + cozy canal cottages!
    _park_tree(body, 3.35, 0.34, -3.35, height=3.80, crown_r=1.18)
    _park_tree(body, 4.85, 0.34, -2.55, height=4.05, crown_r=1.22)
    _park_tree(body, 3.15, 0.34, -7.05, height=3.65, crown_r=1.10)
    # Cozy warm brick & rose townhouses rising softly along the right canal bank behind the park trees
    _canal_townhouse(body, 3.12, 6.85, -4.55, -7.15, 4.45, "stucco-rose", "roof-slate", facing_canal=-1.0, gable=True, windows_front=2)
    _canal_townhouse(body, 3.25, 7.10, -7.35, -10.3, 4.10, "brick", "roof-tile", facing_canal=-1.0, gable=True, windows_front=1)
    # Cute painted blue birdhouse on a garden post peeking behind the gate pier!
    strut(body, (2.28, 0.34, -2.85), (2.28, 1.72, -2.85), 0.036, 0.032, "wood-dark", sides=7)
    _birdhouse(body, 2.28, 1.70, -2.85, scale=0.72)

    # 7. Foreground Bridge Back Parapet, Ornate Wrought-Iron Railing, Pier & Lantern!
    # Right railing meets THE BIRD PLACE gate's left pier cleanly (no doubled-up pier/lantern tangle!).
    _ornate_railing(body, -5.0, -2.55, back_z, y_stone=0.30, y_top=0.92, arch_rise=0.0)
    _ornate_railing(body, -2.25, 2.38, back_z, y_stone=0.28, y_top=0.90, arch_rise=0.14)
    _ornate_railing(body, 3.85, right, back_z, y_stone=0.30, y_top=0.92, arch_rise=0.0)
    # Single stately left bridge pier framing the canal opening with Victorian glowing bridge lantern
    px = -2.40
    bevel_box(body, (px - 0.19, -0.10, back_z - 0.21), (px + 0.19, 1.08, back_z + 0.21), "stone-shade", bevel=0.014)
    bevel_box(body, (px - 0.23, 1.06, back_z - 0.25), (px + 0.23, 1.18, back_z + 0.25), "stone-warm", bevel=0.010)
    _victorian_lantern(body, px, 1.17, back_z, post_h=1.22, scale=0.95)

    # Terracotta boxwood planters softening the left bridge pier (keeping Paws's silhouette crisp!)
    for pl_x, pl_z in ((-2.84, back_z + 0.28), (-1.92, back_z + 0.28)):
        lathe(body, pl_x, pl_z, [(0.0, 0.12), (0.30, 0.18), (0.34, 0.20)], "terracotta", sides=10)
        ellipsoid(body, (pl_x, 0.50, pl_z), (0.21, 0.21, 0.20), "foliage-mid", segs=8, rings=4, smooth=False)
        ellipsoid(body, (pl_x - 0.05, 0.62, pl_z + 0.04), (0.12, 0.12, 0.11), "foliage-lit", segs=7, rings=3, smooth=False)

    # Quirky painted cookie-crossing notice bollard cleanly left of Paws's head
    px_s, pz_s = -3.34, back_z + 0.22
    strut(body, (px_s, 0.0, pz_s), (px_s, 1.54, pz_s), 0.032, 0.028, "iron", sides=7)
    bevel_box(body, (px_s - 0.34, 1.18, pz_s - 0.03), (px_s + 0.34, 1.52, pz_s + 0.04), "fascia", bevel=0.010)
    bevel_box(body, (px_s - 0.30, 1.22, pz_s + 0.02), (px_s + 0.30, 1.48, pz_s + 0.055), "cream", bevel=0.006)
    room.sign("toll-lbl-1", "COOKIE TOLL", "wood-dark", 0.088, (px_s, 1.40, pz_s + 0.070), spacing=1.08)
    room.sign("toll-lbl-2", "AHEAD!", "red", 0.095, (px_s, 1.28, pz_s + 0.070), spacing=1.12)

    # 8. Warm Festoon String Lights draped across the dusk bridge & canal!
    # Foreground festoon sweeps cleanly from left brick eaves over the trolley to the Bird Place left gate pier!
    for (x0, y0, z0), (x1, y1, z1), sag, bulb_n in (
        ((-3.30, 2.86, -1.65), (2.48, 2.82, -1.36), 0.32, 9),
        ((-2.72, 2.95, -4.25), (3.18, 2.92, -4.35), 0.42, 7),
    ):
        segs = 16
        pts = [
            (
                x0 + (x1 - x0) * k / segs,
                y0 + (y1 - y0) * k / segs - sag * math.sin(math.pi * k / segs),
                z0 + (z1 - z0) * k / segs,
            )
            for k in range(segs + 1)
        ]
        for idx, (a, b) in enumerate(zip(pts, pts[1:])):
            strut(body, a, b, 0.010, 0.010, "iron", sides=5)
            if idx % max(1, segs // bulb_n) == 1 and idx < segs - 1:
                mx, my, mz_b = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]) - 0.05, 0.5 * (a[2] + b[2])
                ellipsoid(body, (mx, my, mz_b), (0.036, 0.044, 0.036), "bulbs", segs=8, rings=4)

    # 9. Near-side bridge parapet, lanterns & dusk townhouses STRICTLY BEHIND cam_main (room.front - 0.55)
    # Never blocks cam_main, makes reverse.png look just as warm & charming!
    rev_z = room.front - 0.55
    _ornate_railing(body, -5.6, 5.6, rev_z, y_stone=0.34, y_top=0.98, arch_rise=0.0, scrolls=False)
    for lx in (-2.2, 2.2):
        bevel_box(body, (lx - 0.19, 0.0, rev_z - 0.21), (lx + 0.19, 1.08, rev_z + 0.21), "stone-shade", bevel=0.014)
        bevel_box(body, (lx - 0.23, 1.06, rev_z - 0.25), (lx + 0.23, 1.18, rev_z + 0.25), "stone-warm", bevel=0.010)
        _victorian_lantern(body, lx, 1.17, rev_z, post_h=1.22, scale=0.95)
    # Cozy dusk townhouse silhouettes with pitched roofs & warm glowing windows for reverse.png
    for bx0, bx1, bh, col in (
        (-5.2, -2.5, 2.55, "city-mid"),
        (-2.1, 0.8, 2.15, "city-far"),
        (1.1, 4.9, 2.75, "city-mid"),
    ):
        bevel_box(body, (bx0, 0.0, rev_z + 0.26), (bx1, bh, rev_z + 0.44), col, bevel=0.02)
        mx_r = 0.5 * (bx0 + bx1)
        extrude_xy(body, [(bx0 - 0.08, bh), (bx1 + 0.08, bh), (mx_r, bh + 0.72)], rev_z + 0.26, rev_z + 0.44, col)
        for wx in (mx_r - 0.58, mx_r + 0.58):
            bevel_box(body, (wx - 0.19, 1.45, rev_z + 0.22), (wx + 0.19, 1.98, rev_z + 0.28), "window-glow", bevel=0.005)
            bevel_box(body, (wx - 0.02, 1.45, rev_z + 0.20), (wx + 0.02, 1.98, rev_z + 0.26), "iron", bevel=0.002)
            bevel_box(body, (wx - 0.19, 1.70, rev_z + 0.20), (wx + 0.19, 1.74, rev_z + 0.26), "iron", bevel=0.002)

    return back_z


def build_bird_place_gate(room: Room) -> None:
    """`hit_gate`: grand wrought-iron archway gate facing the camera on the right bank leading
    into THE BIRD PLACE, with stone masonry piers, sweeping filigree arch, open double iron gates,
    heritage fascia header plaque, and plump bluebirds perched on the arch!"""
    gt = room.body()
    px0, px1 = 2.48, 3.82
    gx = 0.5 * (px0 + px1)
    gz = -1.36
    pier_h = 2.08

    # Twin carved stone masonry gate piers flanking the open park entrance
    for px in (px0, px1):
        bevel_box(gt, (px - 0.20, 0.0, gz - 0.20), (px + 0.20, 0.28, gz + 0.20), "stone-dark", bevel=0.014)
        bevel_box(gt, (px - 0.16, 0.26, gz - 0.16), (px + 0.16, pier_h, gz + 0.16), "brick", bevel=0.014)
        # Decorative stone quoins up each pier
        for qy in (0.48, 0.88, 1.28, 1.68):
            bevel_box(gt, (px - 0.18, qy, gz - 0.18), (px + 0.18, qy + 0.16, gz + 0.18), "stone-shade", bevel=0.008)
        bevel_box(gt, (px - 0.22, pier_h - 0.04, gz - 0.22), (px + 0.22, pier_h + 0.09, gz + 0.22), "stone-warm", bevel=0.012)
        # Graceful glowing Victorian teal-capped pier lantern standing proud above the pier cap!
        lathe(gt, px, gz, [(pier_h + 0.08, 0.09), (pier_h + 0.18, 0.055), (pier_h + 0.26, 0.085)], "iron", sides=8)
        bevel_box(gt, (px - 0.085, pier_h + 0.26, gz - 0.085), (px + 0.085, pier_h + 0.56, gz + 0.085), "bulbs", bevel=0.006)
        lathe(gt, px, gz, [(pier_h + 0.55, 0.135), (pier_h + 0.68, 0.03)], "iron-teal", sides=6)
        ellipsoid(gt, (px, pier_h + 0.69, gz), (0.026, 0.026, 0.026), "gold", segs=7, rings=4)

    # Grand double sweeping wrought-iron semicircular archway overhead
    r_out = 0.5 * (px1 - px0)
    r_in = r_out - 0.15
    arch_y = pier_h + 0.06
    segs = 18
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        p0o = (gx + r_out * math.cos(a0), arch_y + r_out * math.sin(a0), gz)
        p1o = (gx + r_out * math.cos(a1), arch_y + r_out * math.sin(a1), gz)
        p0i = (gx + r_in * math.cos(a0), arch_y + r_in * math.sin(a0), gz)
        p1i = (gx + r_in * math.cos(a1), arch_y + r_in * math.sin(a1), gz)
        strut(gt, p0o, p1o, 0.026, 0.026, "iron", sides=6)
        strut(gt, p0i, p1i, 0.020, 0.020, "iron-teal", sides=6)
        # Radial filigree spokes & scroll dots connecting inner & outer arch ribs
        if i % 2 == 0:
            strut(gt, p0i, p0o, 0.011, 0.011, "iron", sides=5)
            mx = 0.5 * (p0i[0] + p0o[0])
            my = 0.5 * (p0i[1] + p0o[1])
            ellipsoid(gt, (mx, my, gz), (0.022, 0.022, 0.022), "gold", segs=6, rings=3)

    # Open wrought-iron double gate leaves swung ajar inward framing the park path!
    for side_x, sgn in ((px0 + 0.16, 1.0), (px1 - 0.16, -1.0)):
        leaf_w = 0.36
        # Slight inward ajar angle
        tip_x = side_x + sgn * 0.24
        tip_z = gz - 0.26
        strut(gt, (side_x, 0.16, gz), (tip_x, 0.16, tip_z), 0.018, 0.018, "iron", sides=5)
        strut(gt, (side_x, 1.56, gz), (tip_x, 1.56, tip_z), 0.018, 0.018, "iron", sides=5)
        for k in range(4):
            t = k / 3.0
            bx = side_x + (tip_x - side_x) * t
            bz = gz + (tip_z - gz) * t
            bar_h = 1.66 + 0.14 * t
            strut(gt, (bx, 0.08, bz), (bx, bar_h, bz), 0.014, 0.012, "iron", sides=5)
            lathe(gt, bx, bz, [(bar_h, 0.024), (bar_h + 0.09, 0.004)], "gold", sides=5)

    # Warm inviting park gravel glimpse right behind the archway
    bevel_box(gt, (px0 - 0.08, -0.02, gz - 1.35), (px1 + 0.08, 0.06, gz - 0.06), "stone-shade", bevel=0.010)
    # Heritage fascia plaque mounted cleanly across the arch center (zero overlap with pier lanterns!)
    sign_y = arch_y + 0.56
    bevel_box(gt, (gx - 0.66, sign_y - 0.19, gz - 0.04), (gx + 0.66, sign_y + 0.19, gz + 0.08), "fascia", bevel=0.012)
    bevel_box(gt, (gx - 0.62, sign_y - 0.15, gz + 0.05), (gx + 0.62, sign_y + 0.15, gz + 0.09), "iron-teal", bevel=0.006)
    bevel_box(gt, (gx - 0.58, sign_y - 0.11, gz + 0.07), (gx + 0.58, sign_y + 0.11, gz + 0.11), "fascia", bevel=0.006)
    sign = room.sign("gate-lbl", "THE BIRD PLACE", "gold", 0.145, (gx, sign_y, gz + 0.128), spacing=1.12)

    # Plump chattering bluebirds perched right on the wrought-iron arch & plaque!
    _blue_bird(gt, gx - 0.36, sign_y + 0.19, gz + 0.04, facing=1.0, scale=0.84)
    _blue_bird(gt, gx + 0.02, arch_y + r_out + 0.04, gz + 0.01, facing=-1.0, scale=0.92)
    _blue_bird(gt, gx + 0.38, sign_y + 0.19, gz + 0.04, facing=-1.0, scale=0.80)

    # Subtle invisible/thin proxy bounding volume ensures clicking anywhere in the archway works!
    gate_proxy = room.body()
    gate_proxy.hull(box((px0 - 0.18, 0.0, gz - 0.24), (px1 + 0.18, arch_y + r_out + 0.24, gz + 0.16)), "fascia")
    room.hotspot("gate", gt.finish("gate"), sign, gate_proxy.finish("proxy_gate"), strict=False)


def build_cookie_trolley(room: Room) -> None:
    """`hit_trolley`: whimsical 4-tier brass-and-oak serving trolley piled sky-high with warm
    chocolate-chip cookies, complete with crisp 'ACCEPT ALL COOKIES!', '47 BAKING PARTNERS',
    a tiny 'DECLINE*' tag dangling from the push handle, and fallen crumbs on the cobbles."""
    tr = room.body()
    tx, tz = 1.24, -1.16
    tw, td = 0.56, 0.38

    # Spoked caster wheels & turned fluted brass frame posts with gold ball finials
    for sx in (-tw + 0.05, tw - 0.05):
        for sz in (-td + 0.05, td - 0.05):
            ellipsoid(tr, (tx + sx, 0.058, tz + sz), (0.058, 0.058, 0.026), "chrome-dark", segs=10, rings=4, smooth=False)
            ellipsoid(tr, (tx + sx, 0.058, tz + sz), (0.032, 0.032, 0.030), "brass", segs=8, rings=4, smooth=False)
            strut(tr, (tx + sx, 0.095, tz + sz), (tx + sx, 2.12, tz + sz), 0.026, 0.023, "brass", sides=8)
            for ry in (0.30, 0.88, 1.46, 2.00):
                lathe(tr, tx + sx, tz + sz, [(ry - 0.04, 0.038), (ry, 0.044), (ry + 0.04, 0.038)], "gold", sides=8)
            ellipsoid(tr, (tx + sx, 2.16, tz + sz), (0.046, 0.046, 0.046), "gold", segs=8, rings=4)

    # Ornate curved brass push handle on the right side with warm oak grip
    for sz in (-td + 0.08, td - 0.08):
        strut(tr, (tx + tw - 0.02, 1.04, tz + sz), (tx + tw + 0.16, 1.12, tz + sz), 0.020, 0.018, "brass", sides=6)
    strut(tr, (tx + tw + 0.16, 1.12, tz - td + 0.06), (tx + tw + 0.16, 1.12, tz + td - 0.06), 0.026, 0.026, "wood-warm", sides=8)

    # Cheeky dangling tiny "DECLINE*" brass dark-pattern tag hanging off the push handle!
    strut(tr, (tx + tw + 0.16, 1.11, tz + td - 0.11), (tx + tw + 0.20, 0.94, tz + td - 0.11), 0.006, 0.006, "gold", sides=4)
    bevel_box(tr, (tx + tw + 0.04, 0.80, tz + td - 0.12), (tx + tw + 0.38, 0.94, tz + td - 0.08), "wood-dark", bevel=0.005)
    bevel_box(tr, (tx + tw + 0.06, 0.82, tz + td - 0.10), (tx + tw + 0.36, 0.92, tz + td - 0.065), "muted", bevel=0.004)
    s_decl = room.sign("cookie-sign-decline", "DECLINE*", "wood-dark", 0.054, (tx + tw + 0.21, 0.87, tz + td - 0.052), spacing=1.06)

    # 4 bevelled oak shelves with brass guard rails & lush pyramids of chunky chocolate-chip cookies!
    tier_ys = (0.30, 0.88, 1.44, 1.98)
    for tier_idx, ty in enumerate(tier_ys):
        bevel_box(tr, (tx - tw, ty - 0.036, tz - td), (tx + tw, ty + 0.024, tz + td), "wood-warm", bevel=0.010)
        bevel_box(tr, (tx - tw + 0.02, ty + 0.020, tz - td + 0.02), (tx + tw - 0.02, ty + 0.032, tz + td - 0.02), "wood", bevel=0.004)
        # Brass gallery guard rails around every shelf
        for gz_r in (tz - td + 0.02, tz + td - 0.02):
            strut(tr, (tx - tw + 0.04, ty + 0.075, gz_r), (tx + tw - 0.04, ty + 0.075, gz_r), 0.011, 0.011, "gold", sides=6)
        for sx_r in (tx - tw + 0.04, tx + tw - 0.04):
            strut(tr, (sx_r, ty + 0.075, tz - td + 0.02), (sx_r, ty + 0.075, tz + td - 0.02), 0.011, 0.011, "gold", sides=6)

        # Towering chocolate-chip cookie pyramids (tallest hero pile crowning shelf 4!)
        layers = 4 if tier_idx == 3 else 3
        for ly in range(layers):
            cy = ty + 0.030 + ly * 0.040
            cols = max(1, 4 - ly)
            for c in range(cols):
                cx = tx + (c - (cols - 1) * 0.5) * 0.195
                add_cookie(tr, cx, cy, tz + ((ly + c) % 2 - 0.5) * 0.11, r=0.088, tilt_deg=(tier_idx * 23 + ly * 41 + c * 17))
                if ly < 2:
                    add_cookie(
                        tr,
                        cx * 0.96 + tx * 0.04,
                        cy,
                        tz - 0.15 if (ly + c) % 2 == 0 else tz + 0.15,
                        r=0.082,
                        tilt_deg=(c * 55 + ly * 19),
                    )

    # Extra chunky cookie stack on the far-left front corner of shelf 3 & a tiny crumb trail on the cobbles!
    for i in range(3):
        add_cookie(tr, tx - 0.40, 1.47 + i * 0.036, tz + 0.22, r=0.078, tilt_deg=i * 37)
    add_cookie(tr, tx - 0.34, 0.002, tz + 0.45, r=0.068, tilt_deg=24)
    for dx, dz, r_c in ((-0.26, 0.48, 0.018), (-0.42, 0.40, 0.014), (-0.22, 0.54, 0.012), (-0.46, 0.49, 0.015)):
        ellipsoid(tr, (tx + dx, 0.012, tz + dz), (r_c, r_c * 0.65, r_c * 0.9), "crumb", segs=5, rings=2, smooth=False)

    # Two bold framed cream wooden consent placards mounted cleanly between shelves
    # so the glowing chocolate-chip cookie pyramids stay lushly visible on top & between!
    bevel_box(tr, (tx - 0.46, 1.54, tz + td - 0.01), (tx + 0.46, 1.90, tz + td + 0.05), "wood-dark", bevel=0.008)
    bevel_box(tr, (tx - 0.42, 1.58, tz + td + 0.03), (tx + 0.42, 1.86, tz + td + 0.07), "cream", bevel=0.006)
    for bx_r in (tx - 0.38, tx + 0.38):
        for by_r in (1.62, 1.82):
            ellipsoid(tr, (bx_r, by_r, tz + td + 0.074), (0.014, 0.014, 0.010), "brass", segs=6, rings=3)
    s1 = room.sign("cookie-sign-1", "ACCEPT ALL", "wood-dark", 0.114, (tx, 1.78, tz + td + 0.088), spacing=1.12)
    s2 = room.sign("cookie-sign-2", "COOKIES!", "red", 0.124, (tx, 1.65, tz + td + 0.088), spacing=1.16)

    bevel_box(tr, (tx - 0.46, 0.38, tz + td - 0.01), (tx + 0.46, 0.72, tz + td + 0.05), "wood-dark", bevel=0.008)
    bevel_box(tr, (tx - 0.42, 0.42, tz + td + 0.03), (tx + 0.42, 0.68, tz + td + 0.07), "cream", bevel=0.006)
    for bx_r in (tx - 0.38, tx + 0.38):
        for by_r in (0.46, 0.64):
            ellipsoid(tr, (bx_r, by_r, tz + td + 0.074), (0.014, 0.014, 0.010), "brass", segs=6, rings=3)
    s3 = room.sign("cookie-sign-3", "47 BAKING", "wood-dark", 0.102, (tx, 0.60, tz + td + 0.088), spacing=1.10)
    s4 = room.sign("cookie-sign-4", "PARTNERS", "teal-dark", 0.102, (tx, 0.48, tz + td + 0.088), spacing=1.12)

    # Extra generous upper cookies on a grounded oak riser peeking above the lower placard on shelf 1!
    bevel_box(tr, (tx - 0.44, 0.32, tz + 0.14), (tx + 0.44, 0.72, tz + 0.30), "wood", bevel=0.006)
    for i in range(4):
        add_cookie(tr, tx + (i - 1.5) * 0.22, 0.72, tz + 0.22, r=0.084, tilt_deg=i * 31)
    room.hotspot("trolley", tr.finish("trolley"), s1, s2, s3, s4, s_decl, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("cookie-badger", 0.25, -0.58)], walkable_z=(-0.82, 0.0))
    room = Room("cookie-bridge", COLOURS, content=fallback)
    body = room.body()
    build_canal_bridge_world(room, body)
    body.finish("cookie-bridge")

    build_bird_place_gate(room)
    build_cookie_trolley(room)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
