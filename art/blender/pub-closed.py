"""Builds scene/pub-closed: The Three Crows after closing, where the bartender calls Paws up for
the Encore (Act 4).

Recognisably The Three Crows (art/blender/pub.py) after last orders: the overhead green-enamel
pendant lamps are switched off while warm low amber wall sconces, back-bar under-shelf lighting,
Wall of Fame gallery lamps and banked hearth embers hold the room in an intimate late-night glow.
Every table is cleared and its chairs, stools and communal oak benches are upturned legs-in-the-air
for mopping — except the one bar stool kept down on the floor in front of the bartender (#797).
Freshly washed pint glasses, tumblers and stemmed wine glasses dry upside down on a striped bar
towel on the counter, a galvanised mop bucket waits beside the bar, a CLOSED sign hangs inside the
street door glass, the Holding Pen basement stairs are roped off, and the wall clock reads 12:20.

Keeps `cam_main`, `floor`, and every `hit_*`, `leaf_*`, `spawn_*`, `seat_*` and `place_*` node
from `scene/pub` so Annie and room `pub-closed` need no changes.

    blender -b --factory-startup --python art/blender/pub-closed.py -- \\
        --out frontend/public/models/scenes/pub-closed.glb \\
        [--previews docs/screenshots/blender/pub-closed]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import render
from lib.scene import SCENE_HEIGHT, SCENE_WIDTH, Room
from lib.variant import sibling

base = sibling("pub.py")
add_box = base.add_box
add_bevel_rect_z = base.add_bevel_rect_z
add_ellipsoid = base.add_ellipsoid
add_extrude_x = base.add_extrude_x
add_extrude_z = base.add_extrude_z
add_fielded_panel = base.add_fielded_panel
add_lathe = base.add_lathe
add_loft = base.add_loft
add_oriented_box = base.add_oriented_box
add_tube = base.add_tube
_circle_xy = base._circle_xy
_rot_y = base._rot_y

#: Where room pub-closed stands the bartender behind the bar (frontend/src/content/rooms/pub-closed.json).
BARTENDER_X = 2.9

#: Clean, collision-free positions on the bar counter for the four upturned bar stools:
#: (x, z_offset_from_front, yaw_deg) — clear of beer taps (x <= 1.46), bartender (x ~ 2.9),
#: drying glass towel (x 3.34..4.02) and brass service bell (x ~ 4.18).
UPTURNED_BAR_STOOLS = (
    (1.74, -0.23, 28.0),
    (2.24, -0.21, 61.0),
    (4.50, -0.22, 36.0),
    (5.00, -0.21, 18.0),
)

#: Brass & gold metals stay slightly warmer so they softly catch the low bar light.
WARM_METALS = {"brass", "brass-warm", "sign-gold"}

#: Explicit late-night lighting, midnight sky, and closing-prop materials.
#: Glow names match frontend/src/presentation/three3d/look.ts GLOW_MATERIALS; non-glow names
#: (`bulb-off`, `shade-inner-off`, etc.) catch the two-tone toon ramp naturally.
CLOSED_OVERRIDES = {
    # Low warm active lights (GLOW_MATERIALS — softer, warmer amber than open pub)
    "bulbs": "#E0B268",
    "lamp-amber": "#D99A48",
    "lamp-glow": "#E6B86C",
    "glass-warm": "#AC7A40",
    "stair-glow": "#5E4632",
    "window-glow": "#C6934B",
    "flame": "#C4542E",
    "flame-hot": "#E49044",
    # Switched-off overhead pendant bulbs & enamel shade liners (shaded, non-glow)
    "bulb-off": "#4E4A54",
    "shade-inner-off": "#3E4444",
    "lamp-inner": "#3E4444",
    # Past-midnight sky outside windows & door (no sunset horizon clay)
    "night": "#161E30",
    "haze": "#272C42",
    "horizon": "#39374E",
    # Closing-time props: bar drying towel, galvanised mop bucket & cotton mop
    "towel": "#BCB4A6",
    "towel-stripe": "#96362E",
    "galv": "#5E5C6A",
    "galv-light": "#7A7886",
    "galv-dark": "#3E3C48",
    "water": "#36545C",
    "cotton": "#ACA496",
    "cotton-wet": "#847E72",
    "rope-red": "#8A2B28",
}

#: Transparent materials for the dedicated `drying-glasses` mesh (all alpha < 1 so both
#: Three.js and EEVEE skip cast shadows on glass, matching art/blender/empty-glass.py).
GLASS_COLOURS = {
    "glass": ("#B4D0D4", 0.28),
    "glass-base": ("#9BBAC0", 0.56),
    "glass-rim": ("#DCECEB", 0.68),
    "bulb": ("#F5E8CE", 0.52),
}


def dim_after_hours(tone: str, part: str) -> str:
    """Nudges an open-pub hex colour into after-closing low light without crushing dark wood,
    floorboards or leather banquettes into unreadable black."""
    r, g, b = (int(tone[i : i + 2], 16) for i in (1, 3, 5))
    peak = max(r, g, b)
    if part in WARM_METALS:
        sr, sg, sb = 0.86, 0.82, 0.77
    elif peak < 92:
        # Preserve legibility on dark boards, wainscoting, ceiling and leather seats.
        sr, sg, sb = 0.86, 0.84, 0.90
    elif peak < 150:
        sr, sg, sb = 0.76, 0.73, 0.80
    else:
        # Brighter creams, parchment and posters step down more so warm lights pop.
        sr, sg, sb = 0.72, 0.69, 0.76
    return "#{:02X}{:02X}{:02X}".format(
        min(255, round(r * sr)),
        min(255, round(g * sg)),
        min(255, round(b * sb)),
    )


def closed_colours() -> tuple[dict[str, str], list[list[list[tuple[str, int]]]]]:
    """Builds the closed-pub palette (including Wall of Fame mosaics) with low warm lighting."""
    raw = dict(base.COLOURS)
    pictures = base.fame_mosaics(raw)
    colours = {
        part: CLOSED_OVERRIDES[part] if part in CLOSED_OVERRIDES else dim_after_hours(tone, part)
        for part, tone in raw.items()
    }
    for part, tone in CLOSED_OVERRIDES.items():
        colours[part] = tone
    return colours, pictures


class PubClosed(base.Pub):
    """The Three Crows after closing: every table cleared, seats upturned, low warm lights,
    one bar stool kept down for Paws, and freshly washed glasses drying on the bar."""

    # --- Closed-set shell: dimmed sconces & dartboard light off ---------------------------------

    def shell(self) -> None:
        """Closed interior shell matching scene/pub, with warm low wall sconces and the front
        dartboard overhead light switched off after closing."""
        room, body, wall, top = self.room, self.body, self.wall, self.top
        left, right = base.LEFT_X, base.RIGHT_X
        sides = room.sides(wall)
        if left > sides[0] or right < sides[1]:
            raise ValueError(f"the side walls {left:.2f}, {right:.2f} are inside {sides}")
        room.shell(body, left, right, wall, top, "brick-dark", floor="boards", ceiling="ceiling")
        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "door",
            "door-panel": "door-panel",
            "handle": "brass",
            "frame": "frame",
            "picture": "photo",
            "poster": "poster-red",
            "poster-mark": "cream",
        }
        rail, skirting = self.y(384), self.y(460)
        left_parts = {
            key: parts[key] for key in ("wainscot", "rail", "skirting", "frame", "picture", "poster", "poster-mark")
        }
        room.dress(body, left, wall, 1.0, left_parts, rail, skirting, pictures=(1.1, 3.6), poster=5.4)
        room.dress(body, right, wall, -1.0, parts, rail, skirting, door=2.6, pictures=(0.7, 4.2), poster=5.6)

        # Side-wall pilasters & warm low brass wall sconces
        for sx_w, inward, sz_sc in ((left, 1.0, wall + 2.35), (right, -1.0, wall + 1.85)):
            px0, px1 = (sx_w, sx_w + 0.08) if inward > 0 else (sx_w - 0.08, sx_w)
            add_box(body, (px0, rail, sz_sc - 0.09), (px1, top - 0.14, sz_sc + 0.09), "wood-dark", bevel=0.008)
            bx0, bx1 = (sx_w + 0.07, sx_w + 0.10) if inward > 0 else (sx_w - 0.10, sx_w - 0.07)
            add_box(body, (bx0, 1.94, sz_sc - 0.05), (bx1, 2.10, sz_sc + 0.05), "brass-warm", bevel=0.006)
            add_ellipsoid(
                body, (sx_w + inward * 0.16, 2.07, sz_sc), (0.065, 0.085, 0.065), "lamp-amber", u_segs=8, v_segs=5
            )

        # Front wall behind cam_main (reverse.png): dartboard light switched off, sconces warm low
        fz = room.front
        add_box(body, (left, 0.0, fz - 0.036), (right, rail, fz), "wainscot")
        add_box(body, (left, 0.0, fz - 0.062), (right, skirting, fz), "skirting", bevel=0.006)
        add_box(body, (left, rail - 0.04, fz - 0.084), (right, rail + 0.05, fz), "rail", bevel=0.010)
        add_box(body, (left, top - 0.16, fz - 0.16), (right, top, fz), "wood-dark", bevel=0.010)
        for px in (-10.4, -7.4, -4.4, -1.5, 1.5, 4.4, 7.4, 10.4):
            add_box(body, (px - 0.075, rail, fz - 0.065), (px + 0.075, top - 0.14, fz), "wood-dark", bevel=0.008)

        # Central pub dartboard in open oak cabinet (overhead light switched off after closing)
        dcx, dcy = 0.0, 1.76
        add_box(body, (dcx - 0.44, dcy - 0.44, fz - 0.11), (dcx + 0.44, dcy + 0.44, fz), "wood-dark", bevel=0.010)
        add_box(body, (dcx - 0.38, dcy - 0.38, fz - 0.116), (dcx + 0.38, dcy + 0.38, fz - 0.08), "fascia")
        for sx in (-1, 1):
            dx0 = dcx + (0.44 if sx > 0 else -0.86)
            dx1 = dcx + (0.86 if sx > 0 else -0.44)
            add_box(body, (dx0, dcy - 0.44, fz - 0.065), (dx1, dcy + 0.44, fz), "wood-dark", bevel=0.008)
            add_box(body, (dx0 + 0.05, dcy - 0.37, fz - 0.074), (dx1 - 0.05, dcy + 0.37, fz - 0.055), "fascia")
            for k in range(4):
                ly = dcy + 0.22 - k * 0.14
                add_box(body, (dx0 + 0.09, ly, fz - 0.080), (dx1 - 0.12, ly + 0.025, fz - 0.070), "cream")
        for r_db, col_db, z_off in (
            (0.32, "fascia", 0.125),
            (0.28, "poster-red", 0.132),
            (0.25, "cream", 0.138),
            (0.17, "door", 0.144),
            (0.14, "cream", 0.150),
            (0.055, "door", 0.156),
            (0.026, "poster-red", 0.162),
        ):
            add_extrude_z(
                body,
                fz - z_off,
                fz - z_off + 0.008,
                [
                    (dcx + r_db * math.cos(2 * math.pi * k / 16), dcy + r_db * math.sin(2 * math.pi * k / 16))
                    for k in range(16)
                ],
                col_db,
            )
        add_box(body, (dcx - 0.24, dcy + 0.54, fz - 0.14), (dcx + 0.24, dcy + 0.60, fz), "brass-warm", bevel=0.006)
        add_box(body, (dcx - 0.18, dcy + 0.50, fz - 0.15), (dcx + 0.18, dcy + 0.55, fz - 0.08), "bulb-off")
        for fx_p, col_top, col_mid in (
            (-8.9, "poster-teal", "sign-gold"),
            (-2.95, "poster-red", "sign-gold"),
            (2.95, "door", "brass-warm"),
            (8.9, "poster-violet", "sign-gold"),
        ):
            add_box(body, (fx_p - 0.52, 1.38, fz - 0.05), (fx_p + 0.52, 2.34, fz), "frame", bevel=0.010)
            add_box(body, (fx_p - 0.44, 1.46, fz - 0.058), (fx_p + 0.44, 2.26, fz - 0.038), "cream")
            add_box(body, (fx_p - 0.38, 1.98, fz - 0.064), (fx_p + 0.38, 2.20, fz - 0.052), col_top)
            add_box(body, (fx_p - 0.38, 1.54, fz - 0.064), (fx_p + 0.38, 1.90, fz - 0.052), col_mid)
            add_box(body, (fx_p - 0.22, 1.62, fz - 0.070), (fx_p + 0.22, 1.82, fz - 0.058), "fascia")
        for sx_p in (-7.4, -1.5, 1.5, 7.4):
            add_box(body, (sx_p - 0.06, 1.92, fz - 0.09), (sx_p + 0.06, 2.08, fz - 0.06), "brass-warm", bevel=0.006)
            add_ellipsoid(body, (sx_p, 2.08, fz - 0.15), (0.065, 0.085, 0.065), "lamp-amber", u_segs=8, v_segs=5)

    # --- Windows & late-night street outside -----------------------------------------------------

    def _window(
        self,
        x0: float,
        x1: float,
        y_bot: float,
        y_top: float,
        *,
        ivy_left: bool = False,
        candle_right: bool = False,
    ) -> None:
        """Same Victorian sash window, with candles burned down low (only the centre window's
        stub still flickering softly in amber; outer window candle snuffed)."""
        body, wall = self.body, self.wall
        xm = 0.5 * (x0 + x1)
        ym = 0.5 * (y_top + y_bot)

        casing_t = 0.035
        z_in, z_out = wall - 0.26, wall + 0.015
        add_box(body, (x0, y_top - casing_t, z_in), (x1, y_top, z_out), "window-frame")
        add_box(body, (x0, y_bot, z_in), (x1, y_bot + casing_t, z_out), "window-frame")
        add_box(body, (x0, y_bot, z_in), (x0 + casing_t, y_top, z_out), "window-frame")
        add_box(body, (x1 - casing_t, y_bot, z_in), (x1, y_top, z_out), "window-frame")

        trim_w = 0.042
        for tx0, tx1, ty0, ty1 in (
            (x0 - trim_w, x1 + trim_w, y_top - 0.01, y_top + trim_w * 0.85),
            (x0 - trim_w, x0 + 0.015, y_bot, y_top),
            (x1 - 0.015, x1 + trim_w, y_bot, y_top),
        ):
            add_bevel_rect_z(body, tx0, tx1, ty0, ty1, wall - 0.01, wall + 0.036, 0.008, "window-frame")

        z_sash = wall - 0.14
        bar_w = 0.034
        add_box(
            body, (x0 + 0.02, y_top - 0.055, z_sash - 0.03), (x1 - 0.02, y_top - 0.015, z_sash + 0.035), "window-frame", bevel=0.006
        )
        add_box(
            body, (x0 + 0.02, y_bot + 0.015, z_sash - 0.03), (x1 - 0.02, y_bot + 0.055, z_sash + 0.035), "window-frame", bevel=0.006
        )
        add_box(
            body, (xm - bar_w * 0.5, y_bot + 0.02, z_sash - 0.025), (xm + bar_w * 0.5, y_top - 0.02, z_sash + 0.035), "window-frame", bevel=0.006
        )
        add_box(
            body, (x0 + 0.02, ym - bar_w * 0.65, z_sash - 0.02), (x1 - 0.02, ym + bar_w * 0.65, z_sash + 0.045), "window-frame", bevel=0.007
        )
        add_box(
            body, (xm - 0.024, ym + bar_w * 0.55, z_sash + 0.01), (xm + 0.024, ym + bar_w * 0.55 + 0.028, z_sash + 0.055), "brass", bevel=0.005
        )
        add_ellipsoid(body, (xm, ym + bar_w * 0.55 + 0.034, z_sash + 0.042), (0.014, 0.014, 0.014), "brass-warm", u_segs=6, v_segs=4)

        sx0, sx1 = x0 - 0.145, x1 + 0.145
        sill_top = y_bot + 0.015
        sill_bot = self.y(284)
        sill_prof = [
            (sill_top, wall - 0.27),
            (sill_bot, wall - 0.27),
            (sill_bot, wall + 0.105),
            (sill_bot + 0.018, wall + 0.145),
            (sill_top - 0.028, wall + 0.165),
            (sill_top - 0.008, wall + 0.160),
            (sill_top, wall + 0.138),
        ]
        add_extrude_x(body, sx0, sx1, sill_prof, "sill", smooth=True)
        add_bevel_rect_z(body, sx0 + 0.03, sx1 - 0.03, sill_bot - 0.045, sill_bot + 0.004, wall - 0.01, wall + 0.065, 0.008, "wood-dark")
        for cx in (sx0 + 0.11, sx1 - 0.11):
            corbel = [
                (sill_bot + 0.005, wall),
                (sill_bot - 0.135, wall),
                (sill_bot - 0.125, wall + 0.032),
                (sill_bot - 0.065, wall + 0.055),
                (sill_bot - 0.015, wall + 0.105),
                (sill_bot + 0.005, wall + 0.120),
            ]
            add_extrude_x(body, cx - 0.035, cx + 0.035, corbel, "wood-dark")

        if ivy_left:
            px, pz = x0 + 0.11, wall + 0.02
            pot_prof = [
                (sill_top, 0.038),
                (sill_top + 0.075, 0.054),
                (sill_top + 0.078, 0.062),
                (sill_top + 0.098, 0.062),
                (sill_top + 0.098, 0.046),
            ]
            add_lathe(body, px, pz, pot_prof, "brick-warm", sides=10, smooth=True)
            add_ellipsoid(body, (px, sill_top + 0.092, pz), (0.048, 0.018, 0.048), "wood-dark", u_segs=8, v_segs=4)
            for dx, dy, dz, rx, ry, rz, rot in (
                (-0.025, 0.125, 0.015, 0.044, 0.028, 0.036, (10, 15, 25)),
                (0.028, 0.138, -0.010, 0.046, 0.030, 0.036, (-12, -18, -20)),
                (0.000, 0.160, 0.008, 0.040, 0.032, 0.036, (8, 5, 10)),
                (0.040, 0.102, 0.050, 0.036, 0.022, 0.032, (28, 12, -25)),
                (-0.038, 0.100, 0.045, 0.034, 0.020, 0.030, (25, -15, 30)),
                (0.055, 0.058, 0.105, 0.030, 0.022, 0.022, (40, 20, -35)),
                (0.068, 0.012, 0.145, 0.026, 0.024, 0.018, (55, 15, -20)),
            ):
                add_ellipsoid(
                    body,
                    (px + dx, sill_top + dy, pz + dz),
                    (rx, ry, rz),
                    "bottle-green" if dy > 0.07 else "lamp-shade",
                    u_segs=7,
                    v_segs=4,
                    rot_xyz=rot,
                )

        if candle_right:
            bx, bz = x1 - 0.10, wall + 0.025
            bot_prof = [
                (sill_top, 0.038),
                (sill_top + 0.008, 0.040),
                (sill_top + 0.105, 0.040),
                (sill_top + 0.135, 0.032),
                (sill_top + 0.155, 0.016),
                (sill_top + 0.195, 0.015),
                (sill_top + 0.200, 0.019),
                (sill_top + 0.208, 0.017),
            ]
            add_lathe(body, bx, bz, bot_prof, "bottle-green", sides=10, smooth=True)
            # Burned down shorter late in the night
            wax_prof = [
                (sill_top + 0.188, 0.025),
                (sill_top + 0.205, 0.022),
                (sill_top + 0.214, 0.014),
                (sill_top + 0.244, 0.013),
                (sill_top + 0.250, 0.010),
            ]
            add_lathe(body, bx, bz, wax_prof, "cream", sides=8, smooth=True)
            if x0 > -4.0:
                # Centre window stub still flickering warm amber
                add_ellipsoid(body, (bx, sill_top + 0.268, bz), (0.010, 0.020, 0.010), "lamp-amber", u_segs=6, v_segs=4)
            else:
                # Outer left-wing window candle snuffed out
                add_tube(body, [(bx, sill_top + 0.248, bz), (bx, sill_top + 0.264, bz)], 0.003, "cord", sides=4)

    def outside(self) -> None:
        """Quiet past-midnight Punland street outside the windows: deep midnight sky, far
        silhouettes, and just a few late-night warm amber windows still lit across the road."""
        room, lens = self.room, self.lens
        city = room.body()

        near_z = -16.0
        for x, y, w, gable_h, wins in (
            (328, 198, 28, 14, ((346, 232),)),
            (358, 176, 32, 17, ((368, 218),)),
            (395, 222, 20, 10, ()),
            (419, 190, 35, 15, ((431, 230),)),
        ):
            room.far(city, lens.box(x, y, w, 300 - y, near_z, 4))
            roof_pts = [(x - 2, y + 1), (x + w * 0.5, y - gable_h), (x + w + 2, y + 1)]
            room.far(city, lens.outline(roof_pts, near_z, 4))
            cx_ch = x + w * 0.74
            room.far(city, lens.box(cx_ch, y - gable_h - 4, 5, gable_h + 6, near_z - 0.5, 1.5))
            for wx_p, wy_p in wins:
                city.hull(lens.box(wx_p, wy_p, 5, 7, near_z + 0.08, 0.1), "window-glow")

        for bx0, bw, bh, gable_h, wins in (
            (-15.5, 0.78, 2.05, 0.24, ()),
            (-14.62, 0.84, 2.28, 0.28, ((-14.34, 1.56),)),
            (-13.68, 0.64, 1.72, 0.18, ()),
            (-12.94, 0.88, 2.18, 0.26, ()),
            (-11.96, 0.72, 1.96, 0.22, ((-11.72, 1.62),)),
            (-11.14, 0.86, 2.34, 0.30, ()),
            (-10.18, 0.62, 1.68, 0.18, ()),
            (-9.46, 0.82, 2.14, 0.25, ((-9.10, 1.42),)),
            (-8.54, 0.76, 1.92, 0.22, ()),
            (-7.68, 0.86, 2.26, 0.28, ((-7.38, 1.54),)),
            (-6.72, 0.64, 1.74, 0.20, ()),
            (-5.98, 0.76, 2.08, 0.24, ()),
        ):
            room.far(city, [(x, y, z) for x in (bx0, bx0 + bw) for y in (0.4, bh) for z in (near_z - 3.5, near_z)])
            g_pts = [
                (bx0 - 0.04, bh - 0.02, near_z),
                (bx0 + bw * 0.5, bh + gable_h, near_z),
                (bx0 + bw + 0.04, bh - 0.02, near_z),
                (bx0 - 0.04, bh - 0.02, near_z - 3.5),
                (bx0 + bw * 0.5, bh + gable_h, near_z - 3.5),
                (bx0 + bw + 0.04, bh - 0.02, near_z - 3.5),
            ]
            room.far(city, g_pts)
            cx_ch = bx0 + bw * 0.72
            room.far(
                city,
                [(x, y, z) for x in (cx_ch, cx_ch + 0.11) for y in (bh - 0.04, bh + gable_h + 0.10) for z in (near_z - 1.8, near_z - 0.4)],
            )
            for wx_m, wy_m in wins:
                add_box(city, (wx_m, wy_m, near_z + 0.02), (wx_m + 0.095, wy_m + 0.135, near_z + 0.10), "window-glow")

        far_z = -44.0
        for x, y, w, spire in (
            (338, 152, 18, False),
            (366, 138, 20, True),
            (402, 174, 14, False),
            (432, 144, 24, True),
        ):
            room.far(city, lens.box(x, y, w, 300 - y, far_z, 6))
            if spire:
                room.far(city, lens.outline([(x + 3, y), (x + w * 0.5, y - 16), (x + w - 3, y)], far_z, 4))
        for fx0, fw, fh, spire in (
            (-26.0, 1.15, 3.25, False),
            (-24.2, 1.35, 3.72, True),
            (-22.1, 0.95, 2.55, False),
            (-20.4, 1.40, 3.50, True),
            (-18.2, 1.10, 3.05, False),
            (-16.4, 1.30, 3.65, True),
            (-14.4, 0.95, 2.48, False),
            (-12.8, 1.35, 3.42, True),
        ):
            room.far(city, [(x, y, z) for x in (fx0, fx0 + fw) for y in (-1.0, fh) for z in (far_z - 5.0, far_z)])
            if spire:
                s_pts = [
                    (fx0 + 0.18, fh, far_z),
                    (fx0 + fw * 0.5, fh + 0.62, far_z),
                    (fx0 + fw - 0.18, fh, far_z),
                    (fx0 + 0.18, fh, far_z - 3.5),
                    (fx0 + fw * 0.5, fh + 0.62, far_z - 3.5),
                    (fx0 + fw - 0.18, fh, far_z - 3.5),
                ]
                room.far(city, s_pts)
        city.finish("city")

        sky = room.body()
        sky_z = -150.0
        for part, top_px, bot_px in (("night", 70, 150), ("haze", 150, 194), ("horizon", 194, 300)):
            y1 = lens.at(640, top_px, sky_z).y
            y0 = lens.at(640, bot_px, sky_z).y
            add_box(sky, (-75.0, y0, sky_z - 1.0), (25.0, y1, sky_z), part)
        sky.finish("sky")

    # --- Street door (with hanging CLOSED sign), dimmed kitchen door & roped-off stairs ----------

    def door(self) -> None:
        """The street door (`hit_door`, `leaf_door`, `spawn_door`), with a hanging bottle-green
        and gold CLOSED plaque suspended inside the upper glass pane that swings with the leaf."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        fx0, fx1 = self.wx(60), self.wx(222)
        fy_top, fy_bot = self.y(138), 0.0
        ix0, ix1 = self.wx(74), self.wx(208)
        iy_top = self.y(152)

        plinth_h = self.y(450)
        for jx0, jx1 in ((fx0, ix0), (ix1, fx1)):
            add_bevel_rect_z(door, jx0 - 0.01, jx1 + 0.005, fy_bot, plinth_h, wall - 0.01, wall + 0.082, 0.009, "door-frame")
            add_bevel_rect_z(door, jx0, jx1, plinth_h, iy_top + 0.02, wall - 0.01, wall + 0.068, 0.010, "door-frame")
            stop_x0 = jx1 - 0.028 if jx0 == fx0 else jx0
            stop_x1 = jx1 if jx0 == fx0 else jx0 + 0.028
            add_box(door, (stop_x0, fy_bot, wall + 0.01), (stop_x1, iy_top, wall + 0.052), "wood-dark")

        add_bevel_rect_z(door, fx0 - 0.01, fx1 + 0.01, iy_top, fy_top, wall - 0.01, wall + 0.072, 0.010, "door-frame")
        cornice_prof = [
            (fy_top - 0.015, wall),
            (fy_top - 0.015, wall + 0.078),
            (fy_top + 0.018, wall + 0.115),
            (fy_top + 0.048, wall + 0.125),
            (fy_top + 0.055, wall),
        ]
        add_extrude_x(door, fx0 - 0.045, fx1 + 0.045, cornice_prof, "door-frame", smooth=False)

        gx0, gx1 = self.wx(88), self.wx(194)
        gy_top, gy_bot = self.y(166), self.y(290)
        dz_back, dz_front = wall + 0.004, wall + 0.040
        for rx0, rx1, ry0, ry1 in (
            (ix0, gx0, fy_bot, iy_top),
            (gx1, ix1, fy_bot, iy_top),
            (gx0, gx1, gy_top, iy_top),
            (gx0, gx1, fy_bot, gy_bot),
        ):
            add_bevel_rect_z(door, rx0, rx1, ry0, ry1, dz_back, dz_front, 0.006, "door")

        # Midnight street outside door glass (only one late-night window still lit)
        z_sky = wall + 0.012
        add_box(door, (gx0, gy_bot, z_sky - 0.006), (gx1, gy_top, z_sky), "night")
        add_box(door, (gx0, gy_bot, z_sky - 0.002), (gx1, gy_bot + (gy_top - gy_bot) * 0.34, z_sky + 0.003), "haze")
        for bx_p, by_p, bw_p, bh_p, lit_win in (
            (88, 240, 22, 50, None),
            (112, 220, 28, 70, (120, 236)),
            (142, 236, 18, 54, None),
            (162, 248, 32, 42, None),
        ):
            bx0, bx1 = self.wx(bx_p), self.wx(bx_p + bw_p)
            by0, by1 = self.y(by_p + bh_p), self.y(by_p)
            add_box(door, (bx0, by0, z_sky + 0.002), (bx1, by1, z_sky + 0.008), "depth-1")
            if lit_win:
                wx0, wx1 = self.wx(lit_win[0]), self.wx(lit_win[0] + 6)
                wy0, wy1 = self.y(lit_win[1] + 8), self.y(lit_win[1])
                add_box(door, (wx0, wy0, z_sky + 0.008), (wx1, wy1, z_sky + 0.011), "window-glow")

        # Street festoon wire with soft late-night amber bulbs outside
        z_fest = wall + 0.020
        fest_pts = [
            tuple(lens.at(88 + (194 - 88) * k / 10, 198 + 16 * math.sin(math.pi * k / 10), z_fest))
            for k in range(11)
        ]
        add_tube(door, fest_pts, 0.004, "wire", sides=6, smooth=True)
        for k in (2, 4, 6, 8):
            bp = fest_pts[k]
            add_lathe(door, bp[0], bp[2] + 0.002, [(bp[1] - 0.002, 0.006), (bp[1] - 0.012, 0.006)], "wire", sides=6)
            add_ellipsoid(door, (bp[0], bp[1] - 0.026, bp[2] + 0.003), (0.015, 0.019, 0.013), "lamp-amber", u_segs=6, v_segs=4)

        gxm = 0.5 * (gx0 + gx1)
        gym = gy_bot + (gy_top - gy_bot) * 0.36
        gt = 0.026
        for mx0, mx1, my0, my1 in (
            (gx0, gx1, gy_top - gt, gy_top + 0.006),
            (gx0, gx1, gy_bot - 0.006, gy_bot + gt),
            (gx0 - 0.006, gx0 + gt, gy_bot, gy_top),
            (gx1 - gt, gx1 + 0.006, gy_bot, gy_top),
            (gxm - gt * 0.55, gxm + gt * 0.55, gy_bot, gy_top),
            (gx0, gx1, gym - gt * 0.42, gym + gt * 0.42),
        ):
            add_bevel_rect_z(door, mx0, mx1, my0, my1, z_fest + 0.006, wall + 0.044, 0.005, "glazing")

        # Hanging reversible CLOSED pub sign suspended inside the upper glass on a brass chain
        scx, scy = gxm, gym + 0.16
        sw, sh = 0.25, 0.115
        sz_b, sz_f = wall + 0.044, wall + 0.060
        # Brass hook on central mullion + V-shaped brass hanging chain
        add_ellipsoid(door, (scx, scy + sh + 0.10, sz_b + 0.006), (0.011, 0.011, 0.010), "brass", u_segs=6, v_segs=4)
        for sx_c in (-1, 1):
            add_tube(
                door,
                [(scx, scy + sh + 0.095, sz_b + 0.008), (scx + sx_c * (sw - 0.04), scy + sh - 0.005, sz_f - 0.004)],
                0.0038,
                "brass-warm",
                sides=4,
            )
        # Framed crimson-and-gold CLOSED board (stands out against the dark midnight door glass!)
        add_bevel_rect_z(door, scx - sw, scx + sw, scy - sh, scy + sh, sz_b, sz_f, 0.008, "brass-warm")
        add_bevel_rect_z(door, scx - sw + 0.018, scx + sw - 0.018, scy - sh + 0.018, scy + sh - 0.018, sz_f - 0.004, sz_f + 0.006, 0.004, "poster-red")
        closed_txt = self.room.sign(
            "closed-sign", "CLOSED", "cream", 0.11, (scx, scy, sz_f + 0.009), spacing=1.22
        )

        py_top = self.y(316)
        py_bot = self.y(442)
        p_mid = 0.5 * (gx0 + gx1)
        for px0, px1 in ((gx0 + 0.01, p_mid - 0.028), (p_mid + 0.028, gx1 - 0.01)):
            add_fielded_panel(
                door,
                px0,
                px1,
                py_bot,
                py_top,
                dz_front,
                frame_w=0.024,
                recess_d=0.014,
                field_out=0.016,
                field_bevel=0.014,
                part_recess="glazing",
                part_field="door-panel",
            )

        add_bevel_rect_z(door, ix0 + 0.04, ix1 - 0.04, fy_bot + 0.015, self.y(452), dz_front - 0.002, dz_front + 0.010, 0.004, "brass-warm")

        hx = self.wx(186)
        hy0, hy1 = self.y(366), self.y(324)
        add_bevel_rect_z(door, hx - 0.032, hx + 0.032, hy0 - 0.035, hy1 + 0.035, dz_front, dz_front + 0.012, 0.006, "brass-warm")
        handle_spine = [
            (hx, hy1 + 0.005, dz_front + 0.008),
            (hx, hy1 - 0.005, dz_front + 0.056),
            (hx, 0.5 * (hy0 + hy1), dz_front + 0.068),
            (hx, hy0 + 0.005, dz_front + 0.056),
            (hx, hy0 - 0.005, dz_front + 0.008),
        ]
        add_tube(door, handle_spine, [0.014, 0.015, 0.017, 0.015, 0.014], "brass", sides=10, smooth=True)
        add_ellipsoid(door, (hx, hy0 - 0.075, dz_front + 0.008), (0.018, 0.024, 0.008), "brass", u_segs=8, v_segs=4)
        for hy_p in (210, 415):
            add_lathe(door, ix0 + 0.008, wall + 0.044, [(self.y(hy_p) - 0.045, 0.011), (self.y(hy_p) + 0.045, 0.011)], "brass-warm", sides=8)

        leaf = door.finish("door")
        self.room.hotspot("door", leaf, closed_txt)
        self.room.leaf(leaf, ["door"], margin=0.03, carry=[closed_txt], beyond="street")

    def kitchen_door(self) -> None:
        """The kitchen door (`hit_kitchen`, `leaf_kitchen`, `spawn_kitchen`) with low warm kitchen
        back-light (`glass-warm`) instead of daytime glare."""
        room, wall = self.room, self.wall
        door = room.body()
        x0, x1 = self.wx(1120), self.wx(1120) + 1.0
        high = 2.15
        add_bevel_rect_z(door, x0 - 0.10, x0, 0.0, high + 0.10, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        add_bevel_rect_z(door, x1, x1 + 0.10, 0.0, high + 0.10, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        add_bevel_rect_z(door, x0 - 0.10, x1 + 0.10, high, high + 0.10, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        # Dimmed low kitchen light around the edges and through the porthole
        add_box(door, (x0, 0.0, wall - 0.005), (x1, high, wall + 0.01), "glass-warm")
        add_bevel_rect_z(door, x0 + 0.02, x1 - 0.02, 0.02, high - 0.02, wall + 0.02, wall + 0.06, 0.008, "kitchen-door")
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 0.22, 1.05, wall + 0.06, wall + 0.075, 0.008, "kitchen-door-panel")
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 1.88, high - 0.12, wall + 0.06, wall + 0.075, 0.008, "kitchen-door-panel")
        cx, cy = 0.5 * (x0 + x1), 1.48
        ring = [(cx + 0.2 * math.cos(2 * math.pi * k / 20), cy + 0.2 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
        add_extrude_z(door, wall + 0.06, wall + 0.085, ring, "brass-warm")
        pane = [(cx + 0.165 * math.cos(2 * math.pi * k / 20), cy + 0.165 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
        add_extrude_z(door, wall + 0.06, wall + 0.09, pane, "glass-warm")
        add_extrude_z(
            door,
            wall + 0.09,
            wall + 0.093,
            [(cx - 0.11, cy + 0.02), (cx - 0.07, cy + 0.02), (cx + 0.02, cy + 0.12), (cx - 0.02, cy + 0.12)],
            "cream",
        )
        add_bevel_rect_z(door, x0 + 0.12, x0 + 0.24, 1.0, 1.32, wall + 0.06, wall + 0.072, 0.004, "brass")
        add_bevel_rect_z(door, x0 + 0.06, x1 - 0.06, 0.03, 0.2, wall + 0.06, wall + 0.07, 0.004, "brass-warm")
        py0, py1 = high + 0.16, high + 0.44
        add_bevel_rect_z(door, cx - 0.36, cx + 0.36, py0, py1, wall - 0.005, wall + 0.04, 0.01, "wood-dark")
        add_bevel_rect_z(door, cx - 0.32, cx + 0.32, py0 + 0.04, py1 - 0.04, wall + 0.03, wall + 0.05, 0.006, "fascia")
        plaque = room.sign("kitchen-sign", "KITCHEN", "sign-gold", 0.15, (cx, 0.5 * (py0 + py1), wall + 0.052), spacing=1.2)
        leaf = door.finish("kitchen-door")
        room.hotspot("kitchen", leaf, plaque, strict=False)
        room.leaf(leaf, ["kitchen-door"], beyond="shop")

    def stairs_to_holding_pen(self) -> None:
        """The Holding Pen basement stairwell (`hit_stairs`, `spawn_stairs`): dimmed venue light
        downstairs and a draped velvet closing rope hooked across the archway."""
        room, wall = self.room, self.wall
        stairs = room.body()
        x0, x1 = base.STAIRS_X0, base.STAIRS_X1
        cx = 0.5 * (x0 + x1)
        arch_top = 2.48
        recess = 1.65

        z_back = wall - recess
        add_box(stairs, (x0 - 0.16, -1.25, z_back - 0.14), (x0, arch_top + 0.14, wall), "brick-dark")
        add_box(stairs, (x1, -1.25, z_back - 0.14), (x1 + 0.16, arch_top + 0.14, wall), "brick-dark")
        add_box(stairs, (x0 - 0.16, arch_top, z_back - 0.14), (x1 + 0.16, arch_top + 0.16, wall), "wood-dark")
        add_box(stairs, (x0, -1.25, z_back - 0.24), (x1, arch_top + 0.04, z_back), "brick-dark")
        for sx_d, dx_in in ((x0 + 0.015, 0.025), (x1 - 0.015, -0.025)):
            add_tube(
                stairs,
                [(sx_d + dx_in * 0.5, 1.08, wall - 0.04), (sx_d + dx_in * 0.5, 0.10, z_back + 0.06)],
                0.022,
                "rail",
                sides=6,
            )
        bx0, bx1, by_top = x0 + 0.18, x1 - 0.18, 0.88
        add_bevel_rect_z(stairs, bx0 - 0.07, bx0 + 0.01, -1.20, by_top + 0.08, z_back - 0.02, z_back + 0.06, 0.008, "door-frame")
        add_bevel_rect_z(stairs, bx1 - 0.01, bx1 + 0.07, -1.20, by_top + 0.08, z_back - 0.02, z_back + 0.06, 0.008, "door-frame")
        add_bevel_rect_z(stairs, bx0 - 0.09, bx1 + 0.09, by_top - 0.01, by_top + 0.10, z_back - 0.02, z_back + 0.07, 0.010, "door-frame")
        # Dim late-night safety light in the closed basement venue
        add_box(stairs, (bx0, -1.20, z_back - 0.02), (bx1, by_top, z_back + 0.025), "stair-glow")
        add_box(stairs, (bx0 + 0.01, by_top - 0.18, z_back + 0.022), (bx1 - 0.01, by_top, z_back + 0.032), "brass-warm")
        add_bevel_rect_z(stairs, cx - 0.24, cx + 0.24, 1.08, 1.66, z_back - 0.005, z_back + 0.028, 0.006, "frame")
        add_box(stairs, (cx - 0.20, 1.12, z_back + 0.020), (cx + 0.20, 1.62, z_back + 0.034), "photo")
        add_box(stairs, (cx - 0.17, 1.42, z_back + 0.030), (cx + 0.17, 1.58, z_back + 0.038), "poster-red")
        add_box(stairs, (cx - 0.17, 1.16, z_back + 0.030), (cx + 0.17, 1.34, z_back + 0.038), "poster-teal")
        # Low amber bulkhead night light
        add_box(stairs, (cx - 0.24, 1.88, z_back - 0.02), (cx + 0.24, 2.04, z_back + 0.06), "brass-warm", bevel=0.008)
        add_box(stairs, (cx - 0.18, 1.91, z_back + 0.03), (cx + 0.18, 2.01, z_back + 0.09), "lamp-amber")

        add_box(stairs, (x0 + 0.01, 0.0, wall - 0.02), (x1 - 0.01, 0.010, wall + 0.05), "brass-warm")
        step_n = 6
        step_d = recess / step_n
        step_h = 0.185
        for k in range(step_n):
            sz_front = wall - k * step_d
            sz_back = sz_front - step_d - 0.02
            sy_top = -k * step_h
            add_box(stairs, (x0, sy_top - step_h - 0.04, sz_back), (x1, sy_top, sz_front), "boards-alt")
            add_box(stairs, (x0 + 0.02, sy_top - 0.014, sz_front - 0.035), (x1 - 0.02, sy_top + 0.004, sz_front + 0.004), "brass-warm")

        add_bevel_rect_z(stairs, x0 - 0.12, x0 + 0.02, 0.0, arch_top + 0.12, wall - 0.02, wall + 0.085, 0.012, "door-frame")
        add_bevel_rect_z(stairs, x1 - 0.02, x1 + 0.12, 0.0, arch_top + 0.12, wall - 0.02, wall + 0.085, 0.012, "door-frame")
        add_bevel_rect_z(stairs, x0 - 0.12, x1 + 0.12, arch_top - 0.02, arch_top + 0.14, wall - 0.02, wall + 0.092, 0.012, "door-frame")
        cornice = [
            (arch_top + 0.10, wall),
            (arch_top + 0.10, wall + 0.095),
            (arch_top + 0.15, wall + 0.135),
            (arch_top + 0.19, wall + 0.140),
            (arch_top + 0.19, wall),
        ]
        add_extrude_x(stairs, x0 - 0.16, x1 + 0.16, cornice, "wood-dark")

        add_tube(
            stairs,
            [(x0 + 0.07, 0.96, wall + 0.04), (x0 + 0.07, 0.92, wall - 0.10), (x0 + 0.07, -0.04, z_back + 0.16)],
            0.016,
            "brass",
            sides=8,
        )

        # Draped crimson velvet closing rope anchored cleanly into both oak archway jambs
        rope_pts = [
            (x0 - 0.01 + (x1 - x0 + 0.02) * k / 8, 0.92 - 0.16 * math.sin(math.pi * k / 8), wall + 0.088)
            for k in range(9)
        ]
        add_tube(stairs, rope_pts, 0.017, "rope-red", sides=7, smooth=True)
        for rx_e in (x0 - 0.01, x1 + 0.01):
            add_ellipsoid(stairs, (rx_e, 0.92, wall + 0.088), (0.022, 0.022, 0.022), "brass", u_segs=6, v_segs=4)

        rx = x1 + 0.06
        rz_end = wall + 0.44
        add_box(stairs, (rx - 0.045, 0.0, rz_end - 0.045), (rx + 0.045, 0.96, rz_end + 0.045), "wood-dark", bevel=0.010)
        add_ellipsoid(stairs, (rx, 1.02, rz_end), (0.048, 0.052, 0.048), "brass", u_segs=8, v_segs=5)
        add_tube(stairs, [(rx, 0.90, wall + 0.04), (rx, 0.90, rz_end)], 0.020, "brass", sides=8)
        add_tube(stairs, [(rx, 0.12, wall + 0.04), (rx, 0.12, rz_end)], 0.012, "iron", sides=6)
        for k in range(3):
            bz = wall + 0.11 + k * 0.11
            add_tube(stairs, [(rx, 0.12, bz), (rx, 0.89, bz)], 0.010, "iron", sides=6)

        sy0, sy1 = arch_top + 0.22, arch_top + 0.56
        add_bevel_rect_z(stairs, cx - 0.68, cx + 0.68, sy0, sy1, wall - 0.01, wall + 0.052, 0.010, "wood-dark")
        add_bevel_rect_z(stairs, cx - 0.63, cx + 0.63, sy0 + 0.04, sy1 - 0.04, wall + 0.036, wall + 0.062, 0.006, "fascia")
        sign_main = room.sign("stairs-sign", "THE HOLDING PEN", "sign-gold", 0.125, (cx, 0.5 * (sy0 + sy1) + 0.042, wall + 0.065), spacing=1.15)
        sign_sub = room.sign("stairs-sub", "LIVE MUSIC BELOW", "cream", 0.062, (cx, 0.5 * (sy0 + sy1) - 0.065, wall + 0.065), spacing=1.2)

        room.hotspot("stairs", stairs.finish("stairs"), sign_main, sign_sub, strict=False)
        room.spawn("stairs", (cx, 0.0, wall), (0.0, 0.0, -1.0))

    # --- Upturned furniture across every seating zone --------------------------------------------

    def _upturned_low_stool(self, body: Body, cx: float, cz: float, top: float, yaw_deg: float) -> None:
        """Inverted low pub stool (`pub._stool`) resting cushion-down on a tabletop at `top`:
        red leather cushion, dark wood underside, four splayed oak legs with brass footring."""
        # Plush red cushion resting flat on the table + wood seat base above it
        add_lathe(body, cx, cz, [(top, 0.11), (top + 0.014, 0.160), (top + 0.046, 0.165)], "tap-red", sides=10)
        add_lathe(body, cx, cz, [(top + 0.046, 0.165), (top + 0.068, 0.145)], "wood-dark", sides=10)
        # Four splayed oak legs rising up into the air (total stool height 0.46 m)
        for k in range(4):
            a = math.radians(yaw_deg) + k * math.pi / 2
            base_p = (cx + 0.105 * math.cos(a), top + 0.062, cz + 0.105 * math.sin(a))
            tip_p = (cx + 0.155 * math.cos(a), top + 0.455, cz + 0.155 * math.sin(a))
            add_tube(body, [base_p, tip_p], 0.0155, "wood-mid", sides=5, smooth=False)
        add_lathe(
            body, cx, cz, [(top + 0.285, 0.140), (top + 0.305, 0.140)], "brass", sides=10, cap_bottom=False, cap_top=False
        )

    def _upturned_bar_stool(self, body: Body, cx: float, cz: float, top: float, yaw_deg: float) -> None:
        """Inverted tall pub bar stool (`pub._bar_stool`, height 0.70 m) resting cushion-down on
        the oak bar counter: taller splayed oak legs and raised brass footring."""
        add_lathe(body, cx, cz, [(top, 0.105), (top + 0.014, 0.150), (top + 0.048, 0.155)], "tap-red", sides=10)
        add_lathe(body, cx, cz, [(top + 0.048, 0.155), (top + 0.070, 0.132)], "wood-dark", sides=10)
        for k in range(4):
            a = math.radians(yaw_deg) + k * math.pi / 2
            base_p = (cx + 0.098 * math.cos(a), top + 0.064, cz + 0.098 * math.sin(a))
            tip_p = (cx + 0.148 * math.cos(a), top + 0.690, cz + 0.148 * math.sin(a))
            add_tube(body, [base_p, tip_p], 0.016, "wood-mid", sides=5, smooth=False)
        add_lathe(
            body, cx, cz, [(top + 0.415, 0.130), (top + 0.440, 0.130)], "brass", sides=12, cap_bottom=False, cap_top=False
        )

    def _table(self, body: Body, cx: float, cz: float, radius: float, height: float, pints=()) -> None:
        """Round pub table cleared of drinks, with its two low pub stools upturned side by side
        on the oak top (varying yaws so they feel stacked by hand, not cloned)."""
        super()._table(body, cx, cz, radius, height, ())
        # Deterministic natural rotation per table
        base_yaw = 22.0 if cx < -1.5 else (54.0 if cx < -0.5 else 35.0)
        self._upturned_low_stool(body, cx - 0.172, cz - 0.025, height, base_yaw)
        self._upturned_low_stool(body, cx + 0.172, cz + 0.025, height, base_yaw + 37.0)

    def _stool(self, body: Body, cx: float, cz: float) -> None:
        """All six centre floor stools are upturned on their tables (`_table`)."""

    def bar_stools(self) -> None:
        """Keeps all five `seat_bar-stool-<n>` nodes, leaves the single stool in front of the
        bartender (`x = 3.30`) down on the floor for Paws, and stacks the other four upturned
        along clear sections of the bar counter."""
        stools = self.room.body()
        front = self.lens.depth_at(512)
        top = self.lens.at(748, 385, front + 0.06).y
        cz = front + base.BAR_STOOL_OUT
        for n, cx in enumerate(base.BAR_STOOLS, start=1):
            if abs(cx - BARTENDER_X) < 0.7:
                super()._bar_stool(stools, cx, cz)
            self.room.seat(f"bar-stool-{n}", (cx, base.BAR_SEAT + 0.04, cz - 0.13), facing=180, kind="stool")
        for ux, dz, yaw in UPTURNED_BAR_STOOLS:
            self._upturned_bar_stool(stools, ux, front + dz, top, yaw)
        stools.finish("bar-stools")

    def _pub_chair(self, body: Body, cx: float, cz: float, yaw_deg: float) -> None:
        """Inverts the carved Victorian spindle-back café chair onto its half of the bistro table
        (`height = 0.74`): green leather pad & oak seat frame flat on the top, splayed legs and
        H-stretcher pointing up, arched bentwood backrest & spindles hanging down past the edge."""
        # Table centre sits 0.58 m inward from each chair's open-pub floor position.
        side = 1 if yaw_deg > 0 else -1
        table_cx = cx + side * 0.58
        ucx = table_cx - side * 0.205
        ucz = cz + (0.018 if side > 0 else -0.018)
        yaw_deg = yaw_deg + (6.0 if side > 0 else -4.0)
        top = 0.74
        seat_h = 0.45

        # Inverted cushion & oak seat frame resting on tabletop
        add_oriented_box(body, ucx, ucz, yaw_deg, (-0.17, top, -0.16), (0.17, top + 0.024, 0.16), "leather", bevel=0.008)
        add_oriented_box(body, ucx, ucz, yaw_deg, (-0.20, top + 0.022, -0.19), (0.20, top + 0.056, 0.19), "wood-mid", bevel=0.010)

        # Four splayed tapered oak legs rising up into the air
        for lx, lz in ((-0.17, -0.16), (0.17, -0.16), (-0.17, 0.16), (0.17, 0.16)):
            base_l = _rot_y(ucx, ucz, yaw_deg, lx, top + 0.048, lz)
            tip_l = _rot_y(ucx, ucz, yaw_deg, lx * 1.15, top + seat_h, lz * 1.15)
            add_tube(body, [base_l, tip_l], 0.015, "wood-mid", sides=5, smooth=False)

        # Raised H-stretcher rails
        sy_h = top + seat_h - 0.17
        for sx in (-0.18, 0.18):
            add_tube(
                body,
                [_rot_y(ucx, ucz, yaw_deg, sx, sy_h, -0.16), _rot_y(ucx, ucz, yaw_deg, sx, sy_h, 0.16)],
                0.009,
                "wood-dark",
                sides=4,
            )
        add_tube(
            body,
            [_rot_y(ucx, ucz, yaw_deg, -0.18, sy_h, 0.0), _rot_y(ucx, ucz, yaw_deg, 0.18, sy_h, 0.0)],
            0.009,
            "wood-dark",
            sides=4,
        )

        # Arched bentwood backrest hoop (-Z local, pointing outward past table edge) hanging DOWN
        back_hoop = [
            _rot_y(ucx, ucz, yaw_deg, -0.17, top + 0.03, -0.16),
            _rot_y(ucx, ucz, yaw_deg, -0.18, top - 0.22, -0.20),
            _rot_y(ucx, ucz, yaw_deg, -0.13, top - 0.38, -0.22),
            _rot_y(ucx, ucz, yaw_deg, 0.0, top - 0.42, -0.23),
            _rot_y(ucx, ucz, yaw_deg, 0.13, top - 0.38, -0.22),
            _rot_y(ucx, ucz, yaw_deg, 0.18, top - 0.22, -0.20),
            _rot_y(ucx, ucz, yaw_deg, 0.17, top + 0.03, -0.16),
        ]
        add_tube(body, back_hoop, 0.015, "wood-mid", sides=5, smooth=True)
        for lx in (-0.085, 0.0, 0.085):
            bot_y = top - (0.41 if lx == 0.0 else 0.37)
            add_tube(
                body,
                [_rot_y(ucx, ucz, yaw_deg, lx, top + 0.02, -0.17), _rot_y(ucx, ucz, yaw_deg, lx, bot_y, -0.22)],
                0.008,
                "wood-warm",
                sides=4,
            )

    def _high_stool(self, body: Body, cx: float, cz: float, yaw_deg: float) -> None:
        """Inverts the tall left-wing window backrest bar stool (`pub._high_stool`, height 0.70 m)
        onto its half of the poseur table (`height = 1.02`): green leather cushion on the top,
        dark oak legs & brass footring pointing up, curved bentwood backrest hanging over the edge."""
        side = 1 if yaw_deg > 0 else -1
        table_cx = cx + side * 0.58
        ucx = table_cx - side * 0.185
        ucz = cz - 0.02 + (0.016 if side > 0 else -0.014)
        yaw_deg = yaw_deg + (5.0 if side > 0 else -7.0)
        top = 1.02
        seat_h = 0.70

        add_lathe(body, ucx, ucz, [(top, 0.10), (top + 0.014, 0.155), (top + 0.048, 0.162)], "leather-light", sides=10)
        add_lathe(body, ucx, ucz, [(top + 0.048, 0.162), (top + 0.072, 0.138)], "wood-dark", sides=10)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            base_p = _rot_y(ucx, ucz, yaw_deg, 0.105 * math.cos(a), top + 0.065, 0.105 * math.sin(a))
            tip_p = _rot_y(ucx, ucz, yaw_deg, 0.155 * math.cos(a), top + seat_h, 0.155 * math.sin(a))
            add_tube(body, [base_p, tip_p], 0.015, "wood-dark", sides=5, smooth=False)
        add_lathe(
            body, ucx, ucz, [(top + 0.425, 0.138), (top + 0.450, 0.138)], "brass", sides=10, cap_bottom=False, cap_top=False
        )
        # Curved backrest hoop hanging cleanly down past the outer table edge (-Z local)
        hoop = [
            _rot_y(ucx, ucz, yaw_deg, -0.14, top + 0.03, -0.12),
            _rot_y(ucx, ucz, yaw_deg, -0.16, top - 0.14, -0.16),
            _rot_y(ucx, ucz, yaw_deg, -0.11, top - 0.23, -0.19),
            _rot_y(ucx, ucz, yaw_deg, 0.0, top - 0.25, -0.20),
            _rot_y(ucx, ucz, yaw_deg, 0.11, top - 0.23, -0.19),
            _rot_y(ucx, ucz, yaw_deg, 0.16, top - 0.14, -0.16),
            _rot_y(ucx, ucz, yaw_deg, 0.14, top + 0.03, -0.12),
        ]
        add_tube(body, hoop, 0.014, "wood-mid", sides=5, smooth=True)
        for lx in (-0.06, 0.06):
            add_tube(
                body,
                [_rot_y(ucx, ucz, yaw_deg, lx, top + 0.02, -0.16), _rot_y(ucx, ucz, yaw_deg, lx, top - 0.23, -0.195)],
                0.008,
                "wood-mid",
                sides=4,
            )

    def _long_communal_table(self, body: Body) -> None:
        """The right-wing chunky oak communal table with BOTH oak trestle benches stacked
        upside down lengthwise on top of it so the dining hall floor is clear for mopping."""
        cx, cz = 8.85, -2.65
        length, depth, height = 2.40, 0.88, 0.75
        x0, x1 = cx - length * 0.5, cx + length * 0.5
        z0, z1 = cz - depth * 0.5, cz + depth * 0.5

        plank_d = (depth - 0.024) / 3.0
        for k in range(3):
            pz0 = z0 + k * (plank_d + 0.012)
            pz1 = pz0 + plank_d
            add_box(body, (x0, height - 0.048, pz0), (x1, height, pz1), "bar-top" if k != 1 else "wood-warm", bevel=0.010)
        add_box(body, (x0 + 0.06, height - 0.11, z0 + 0.06), (x1 - 0.06, height - 0.044, z1 - 0.06), "wood-dark")

        for lx in (x0 + 0.30, x1 - 0.30):
            add_box(body, (lx - 0.055, 0.0, z0 + 0.05), (lx + 0.055, 0.085, z1 - 0.05), "wood-dark", bevel=0.012)
            for dz_l in (-0.28, 0.28):
                add_tube(body, [(lx, 0.07, cz + dz_l * 1.15), (lx, height - 0.08, cz + dz_l * 0.85)], 0.044, "wood-mid", sides=6)
            add_box(body, (lx - 0.05, height - 0.14, z0 + 0.07), (lx + 0.05, height - 0.05, z1 - 0.07), "wood-dark", bevel=0.008)
        add_box(body, (x0 + 0.14, 0.20, cz - 0.045), (x1 - 0.14, 0.29, cz + 0.045), "wood-dark", bevel=0.010)
        for px in (x0 + 0.18, x1 - 0.18):
            add_box(body, (px - 0.016, 0.16, cz - 0.025), (px + 0.016, 0.33, cz + 0.025), "brass-warm")

        # Both oak benches upturned side by side lengthwise on the tabletop (legs pointing up)
        b_len, b_d, b_h = 2.20, 0.34, 0.46
        bx0, bx1 = cx - b_len * 0.5, cx + b_len * 0.5
        for bz in (cz - 0.215, cz + 0.215):
            # Seat plank resting on table
            add_box(body, (bx0, height, bz - b_d * 0.5), (bx1, height + 0.042, bz + b_d * 0.5), "wood-warm", bevel=0.010)
            # Underside apron facing up
            add_box(body, (bx0 + 0.08, height + 0.040, bz - b_d * 0.32), (bx1 - 0.08, height + 0.090, bz + b_d * 0.32), "wood-dark")
            # Inverted trestle legs & top foot runners pointing up into the air
            for lx in (bx0 + 0.26, bx1 - 0.26):
                add_box(
                    body,
                    (lx - 0.036, height + b_h - 0.055, bz - b_d * 0.46),
                    (lx + 0.036, height + b_h, bz + b_d * 0.46),
                    "wood-dark",
                    bevel=0.008,
                )
                for dz_b in (-0.11, 0.11):
                    add_tube(
                        body,
                        [(lx, height + 0.06, bz + dz_b * 0.85), (lx, height + b_h - 0.04, bz + dz_b * 1.1)],
                        0.024,
                        "wood-mid",
                        sides=5,
                    )
            add_box(body, (bx0 + 0.20, height + b_h - 0.19, bz - 0.024), (bx1 - 0.20, height + b_h - 0.14, bz + 0.024), "wood-dark")

        # Preserve all 6 seat & place nodes at their pub.py positions
        xs = (cx - 0.70, cx, cx + 0.70)
        for idx, sx in enumerate(xs, start=1):
            self.room.seat(f"long_{idx}", (sx, b_h, cz - 0.71 + b_d * 0.5), facing=0.0, kind="bench")
            self.room.place_node(f"long_{idx}", (sx, height, cz - 0.22), facing=0.0)
        for idx, sx in enumerate(xs, start=4):
            self.room.seat(f"long_{idx}", (sx, b_h, cz + 0.71 - b_d * 0.5), facing=180.0, kind="bench")
            self.room.place_node(f"long_{idx}", (sx, height, cz + 0.22), facing=180.0)

    def _fireside_lounge(self, body: Body) -> None:
        """Far-right fireside snug after closing: the fire has died down to low glowing coals
        and charred logs, and the mantel candlesticks are burned down and snuffed."""
        wall, top = self.wall, self.top
        fx = base.FIRESIDE_X

        add_box(body, (fx - 0.86, 0.0, wall - 0.04), (fx + 0.86, top, wall + 0.42), "brick")
        for r, by in enumerate((1.62, 1.88, 2.16, 2.46, 2.74, 3.04)):
            for dx in ((-0.64, 0.36) if r % 2 == 0 else (-0.42, 0.56)):
                add_box(
                    body,
                    (fx + dx - 0.14, by, wall + 0.415),
                    (fx + dx + 0.14, by + 0.11, wall + 0.432),
                    "brick-warm" if r % 2 == 0 else "mortar",
                )

        add_box(body, (fx - 0.98, 0.0, wall + 0.36), (fx + 0.98, 0.055, wall + 0.88), "iron", bevel=0.010)
        fend_pts = [
            (fx - 0.88, 0.13, wall + 0.44),
            (fx - 0.88, 0.13, wall + 0.82),
            (fx + 0.88, 0.13, wall + 0.82),
            (fx + 0.88, 0.13, wall + 0.44),
        ]
        add_tube(body, fend_pts, 0.015, "brass", sides=8)
        for px, pz in ((fx - 0.88, wall + 0.82), (fx + 0.88, wall + 0.82), (fx - 0.30, wall + 0.82), (fx + 0.30, wall + 0.82)):
            add_tube(body, [(px, 0.05, pz), (px, 0.15, pz)], 0.012, "brass-warm", sides=6)
            add_ellipsoid(body, (px, 0.165, pz), (0.022, 0.022, 0.022), "brass", u_segs=6, v_segs=4)

        mantel_y = 1.34
        for side in (-1, 1):
            jx0, jx1 = (fx + 0.48, fx + 0.78) if side > 0 else (fx - 0.78, fx - 0.48)
            add_bevel_rect_z(body, jx0, jx1, 0.05, mantel_y, wall + 0.40, wall + 0.56, 0.014, "wood-dark")
            add_box(body, (jx0 + 0.08, 0.20, wall + 0.55), (jx1 - 0.08, mantel_y - 0.20, wall + 0.58), "wainscot-field")
        add_bevel_rect_z(body, fx - 0.80, fx + 0.80, 1.02, mantel_y, wall + 0.40, wall + 0.56, 0.014, "wood-dark")
        add_bevel_rect_z(body, fx - 0.42, fx + 0.42, 1.08, mantel_y - 0.06, wall + 0.55, wall + 0.59, 0.008, "wainscot-field")
        add_box(body, (fx - 0.94, mantel_y, wall + 0.38), (fx + 0.94, mantel_y + 0.085, wall + 0.68), "rail", bevel=0.014)

        # Firebox with banked late-night embers & charred logs (no roaring flames)
        add_box(body, (fx - 0.48, 0.05, wall + 0.34), (fx + 0.48, 1.02, wall + 0.46), "iron")
        add_box(body, (fx - 0.40, 0.08, wall + 0.44), (fx + 0.40, 0.94, wall + 0.48), "cord")
        for k in range(5):
            gx = fx - 0.28 + k * 0.14
            add_tube(body, [(gx, 0.14, wall + 0.62), (gx, 0.34, wall + 0.66)], 0.011, "iron", sides=5)
        add_tube(body, [(fx - 0.34, 0.28, wall + 0.65), (fx + 0.34, 0.28, wall + 0.65)], 0.012, "iron", sides=6)
        add_tube(body, [(fx - 0.26, 0.20, wall + 0.54), (fx + 0.24, 0.23, wall + 0.58)], 0.046, "wood-dark", sides=7)
        add_tube(body, [(fx - 0.20, 0.24, wall + 0.60), (fx + 0.26, 0.19, wall + 0.52)], 0.040, "wood-dark", sides=7)
        # Low banked glowing coal bed & soft hearth glow visible above the coffee table
        add_ellipsoid(body, (fx, 0.22, wall + 0.56), (0.29, 0.09, 0.10), "flame", u_segs=8, v_segs=4)
        for dx_e, dy_e, rx_e, ry_e, part_e in (
            (-0.14, 0.30, 0.085, 0.075, "flame"),
            (0.01, 0.35, 0.105, 0.095, "flame-hot"),
            (0.15, 0.29, 0.080, 0.070, "flame"),
            (-0.04, 0.42, 0.055, 0.065, "flame"),
        ):
            add_ellipsoid(body, (fx + dx_e, dy_e, wall + 0.57), (rx_e, ry_e, 0.048), part_e, u_segs=6, v_segs=4)

        # Mantel clock + burned-down snuffed candlesticks
        my = mantel_y + 0.085
        add_box(body, (fx - 0.16, my, wall + 0.46), (fx + 0.16, my + 0.22, wall + 0.60), "wood-dark", bevel=0.014)
        add_extrude_z(body, wall + 0.59, wall + 0.61, _circle_xy(fx, my + 0.12, 0.075, 14), "cream")
        for sx_c in (-0.68, 0.68):
            add_lathe(body, fx + sx_c, wall + 0.54, [(my, 0.048), (my + 0.03, 0.022), (my + 0.14, 0.018), (my + 0.16, 0.032)], "brass", sides=10)
            add_lathe(body, fx + sx_c, wall + 0.54, [(my + 0.16, 0.016), (my + 0.205, 0.014)], "cream", sides=8)
            add_tube(body, [(fx + sx_c, my + 0.203, wall + 0.54), (fx + sx_c, my + 0.220, wall + 0.54)], 0.003, "cord", sides=4)

        add_bevel_rect_z(body, fx - 0.54, fx + 0.54, 1.88, 2.74, wall + 0.41, wall + 0.46, 0.012, "frame")
        add_box(body, (fx - 0.46, 1.96, wall + 0.44), (fx + 0.46, 2.66, wall + 0.465), "night")
        add_box(body, (fx - 0.46, 1.96, wall + 0.45), (fx + 0.46, 2.28, wall + 0.472), "haze")
        add_box(body, (fx - 0.34, 1.96, wall + 0.46), (fx + 0.34, 2.16, wall + 0.478), "horizon")
        add_box(body, (fx - 0.20, 2.02, wall + 0.468), (fx + 0.20, 2.44, wall + 0.482), "door")

        px_st, pz_st = fx - 0.90, wall + 0.62
        add_lathe(body, px_st, pz_st, [(0.055, 0.085), (0.08, 0.075), (0.10, 0.025)], "iron", sides=10)
        add_tube(body, [(px_st, 0.08, pz_st), (px_st, 0.64, pz_st)], 0.012, "brass", sides=6)
        add_ellipsoid(body, (px_st, 0.66, pz_st), (0.024, 0.024, 0.024), "brass-warm", u_segs=6, v_segs=4)

        add_box(body, (fx - 1.32, 0.0, -3.02), (fx + 1.28, 0.008, -1.16), "brick-dark", bevel=0.004)
        add_box(body, (fx - 1.20, 0.006, -2.90), (fx + 1.16, 0.011, -1.28), "poster-red")
        add_box(body, (fx - 1.06, 0.009, -2.76), (fx + 1.02, 0.013, -1.42), "sign-gold")
        add_box(body, (fx - 0.98, 0.011, -2.68), (fx + 0.94, 0.015, -1.50), "brick-dark")

        tcx, tcz = fx, -2.08
        tw, td, th = 0.94, 0.54, 0.52
        add_box(body, (tcx - tw * 0.5, th - 0.042, tcz - td * 0.5), (tcx + tw * 0.5, th, tcz + td * 0.5), "bar-top", bevel=0.012)
        add_box(body, (tcx - tw * 0.45, th - 0.095, tcz - td * 0.43), (tcx + tw * 0.45, th - 0.04, tcz + td * 0.43), "wood-dark")
        add_box(body, (tcx - tw * 0.42, 0.14, tcz - td * 0.38), (tcx + tw * 0.42, 0.17, tcz + td * 0.38), "wood-mid", bevel=0.006)
        for lx in (-tw * 0.42, tw * 0.42):
            for lz in (-td * 0.38, td * 0.38):
                add_lathe(
                    body,
                    tcx + lx,
                    tcz + lz,
                    [(0.0, 0.022), (0.06, 0.028), (0.16, 0.034), (0.28, 0.024), (0.38, 0.036), (th - 0.05, 0.028)],
                    "wood-dark",
                    sides=10,
                )

        for n, acx, acz, yaw, pdx in (
            (1, fx - 0.92, -2.02, 64.0, -0.26),
            (2, fx + 0.92, -2.02, -64.0, 0.26),
        ):
            self._wingback_armchair(body, acx, acz, yaw)
            sx, sy, sz = _rot_y(acx, acz, yaw, 0.0, 0.45, 0.26)
            self.room.seat(f"fireside_{n}", (sx, sy, sz), facing=yaw, kind="chair")
            self.room.place_node(f"fireside_{n}", (tcx + pdx, th, tcz), facing=yaw)

    # --- Back bar & counter: low warm under-shelf glow + glasses drying on the bar ---------------

    def back_bar(self) -> None:
        """The pub's Victorian back bar gantry plus subtle warm amber under-shelf light strips
        giving the bar its cozy after-closing pool of warm light."""
        super().back_bar()
        body, wall = self.body, self.wall
        m_left, m_right = self.wx(904), self.wx(1098)
        g_left, g_right = self.wx(796), m_right + 0.04
        # Warm concealed amber under-shelf lighting strips tucked below both bottle shelves,
        # visible from both cam_main and the bartender close-up.
        for row in (180, 270):
            sy_bot = self.y(row + 12)
            for sx0, sx1 in ((g_left + 0.08, m_left - 0.06), (m_left + 0.08, m_right - 0.08)):
                add_box(body, (sx0, sy_bot - 0.046, wall + 0.04), (sx1, sy_bot - 0.024, wall + 0.085), "lamp-amber")

    def bar(self) -> None:
        """The pub bar counter after closing: same carcass, `counter-top` (`hit_bar`), fielded
        panels, brass foot rail, taps, bell, and all `place_*` nodes — cleared of customer drinks,
        with a ribbed drying mat, cream-and-crimson striped pub tea towel, and freshly washed
        upturned glasses drying right beside the bartender's workspace."""
        lens, body = self.lens, self.body
        front = lens.depth_at(512)
        under = lens.at(748, 411, front).y
        top = lens.at(748, 385, front + 0.06).y
        bar_x0 = lens.at(748, 382, front).x
        top_x0 = lens.at(732, 356, front + 0.06).x
        right = base.BAR_RIGHT_X
        z_back = front - base.BAR_DEPTH

        add_box(body, (bar_x0 + 0.03, 0.0, z_back + 0.02), (right - 0.03, 0.095, front - 0.022), "wood-dark")
        add_box(body, (bar_x0, 0.09, z_back), (right, under, front), "bar")

        top_body = self.room.body()
        bar_top_prof = [
            (under, z_back - 0.04),
            (top, z_back - 0.04),
            (top, front + 0.046),
            (top - 0.012, front + 0.066),
            (top - 0.034, front + 0.072),
            (top - 0.056, front + 0.066),
            (under + 0.022, front + 0.048),
            (under, front + 0.024),
        ]
        add_extrude_x(top_body, top_x0, right + 0.08, bar_top_prof, "bar-top", smooth=True)
        add_box(top_body, (top_x0 - 0.004, under + 0.006, z_back - 0.04), (bar_x0 + 0.04, top, front + 0.058), "bar-top", bevel=0.016)
        add_box(top_body, (right - 0.04, under + 0.006, z_back - 0.04), (right + 0.084, top, front + 0.058), "bar-top", bevel=0.016)
        self.room.hotspot("bar", top_body.finish("counter-top"), strict=False)

        apron_prof = [
            (under, front - 0.02),
            (under, front + 0.036),
            (under - 0.028, front + 0.036),
            (under - 0.048, front + 0.018),
            (under - 0.062, front + 0.004),
            (under - 0.062, front - 0.02),
        ]
        add_extrude_x(body, bar_x0 - 0.015, right + 0.015, apron_prof, "wood-dark", smooth=False)

        panel_y0 = 0.145
        panel_y1 = under - 0.095
        bay_xs = [lens.at(px, 382, front).x for px in (772, 932, 1092, 1252)] + [right - 0.08]
        for i, px_pil in enumerate(bay_xs):
            pw = 0.048
            add_bevel_rect_z(body, px_pil - pw, px_pil + pw, 0.09, under - 0.055, front - 0.005, front + 0.028, 0.008, "wood-dark")
            add_box(body, (px_pil - 0.015, panel_y0 + 0.04, front + 0.024), (px_pil + 0.015, panel_y1 - 0.04, front + 0.034), "bar")
            corb = [
                (under - 0.01, front - 0.01),
                (under - 0.18, front - 0.01),
                (under - 0.17, front + 0.032),
                (under - 0.09, front + 0.046),
                (under - 0.02, front + 0.060),
                (under - 0.01, front + 0.062),
            ]
            add_extrude_x(body, px_pil - 0.032, px_pil + 0.032, corb, "wood-dark")
            if i + 1 < len(bay_xs):
                px_next = bay_xs[i + 1]
                if px_next - px_pil > 0.35:
                    add_fielded_panel(
                        body,
                        px_pil + pw + 0.045,
                        px_next - pw - 0.045,
                        panel_y0,
                        panel_y1,
                        front,
                        frame_w=0.032,
                        recess_d=0.018,
                        field_out=0.018,
                        field_bevel=0.016,
                        part_recess="bar-panel",
                        part_field="bar-field",
                    )

        add_box(body, (bar_x0 - 0.018, panel_y0, z_back + 0.06), (bar_x0 + 0.002, panel_y1, front - 0.06), "bar-panel", bevel=0.010)
        add_box(body, (right - 0.002, panel_y0, z_back + 0.06), (right + 0.018, panel_y1, front - 0.06), "bar-panel", bevel=0.010)

        rail_y = lens.at(760, 492, front + 0.12).y
        rail_z = front + 0.115
        rail_x0 = lens.at(758, 492, rail_z).x
        rail_x1 = right - 0.04
        add_tube(body, [(rail_x0, rail_y, rail_z), (rail_x1, rail_y, rail_z)], 0.024, "brass", sides=12, smooth=True)
        add_ellipsoid(body, (rail_x0 - 0.008, rail_y, rail_z), (0.032, 0.032, 0.032), "brass-warm", u_segs=8, v_segs=5)
        add_ellipsoid(body, (rail_x1 + 0.008, rail_y, rail_z), (0.032, 0.032, 0.032), "brass-warm", u_segs=8, v_segs=5)
        for sx in (1.02, 2.38, 3.74, rail_x1 - 0.10):
            add_ellipsoid(body, (sx, rail_y, rail_z), (0.024, 0.034, 0.034), "brass-warm", u_segs=8, v_segs=5)
            add_tube(body, [(sx, rail_y, front - 0.01), (sx, rail_y, rail_z)], 0.014, "brass-warm", sides=8)
            add_tube(body, [(sx, 0.0, rail_z), (sx, rail_y, rail_z)], 0.015, "brass-warm", sides=8)
            add_lathe(body, sx, rail_z, [(0.0, 0.038), (0.012, 0.036), (0.024, 0.020)], "brass-warm", sides=8)

        # Victorian Brass Beer-Tap Font & Slotted Drip Tray
        tz = front - 0.19
        tx_l = lens.at(786, 356, front).x
        tx_m = lens.at(808, 356, front).x
        tx_r = lens.at(830, 356, front).x
        add_box(body, (tx_l - 0.09, top, tz + 0.055), (tx_r + 0.09, top + 0.020, tz + 0.195), "brass-warm", bevel=0.005)
        add_box(body, (tx_l - 0.075, top + 0.016, tz + 0.070), (tx_r + 0.075, top + 0.023, tz + 0.180), "iron")
        for k in range(5):
            gz = tz + 0.082 + k * 0.022
            add_box(body, (tx_l - 0.070, top + 0.021, gz - 0.004), (tx_r + 0.070, top + 0.026, gz + 0.004), "chrome")

        for tx_p in (tx_l, tx_r):
            col_prof = [
                (top, 0.044),
                (top + 0.018, 0.042),
                (top + 0.038, 0.028),
                (top + 0.052, 0.032),
                (top + 0.068, 0.023),
                (top + 0.240, 0.022),
                (top + 0.258, 0.030),
                (top + 0.275, 0.026),
            ]
            add_lathe(body, tx_p, tz, col_prof, "brass", sides=12, smooth=True)
        add_box(body, (tx_l - 0.065, top + 0.250, tz - 0.036), (tx_r + 0.065, top + 0.312, tz + 0.038), "tap-bar", bevel=0.010)
        add_box(body, (tx_l - 0.070, top + 0.264, tz - 0.039), (tx_r + 0.070, top + 0.298, tz + 0.041), "brass-warm", bevel=0.006)
        for fx_e in (tx_l - 0.082, tx_r + 0.082):
            add_ellipsoid(body, (fx_e, top + 0.281, tz), (0.024, 0.024, 0.024), "brass", u_segs=8, v_segs=5)

        for tx_p, handle_tone, badge_tone in (
            (tx_l, "tap-black", "cream"),
            (tx_m, "tap-red", "sign-gold"),
            (tx_r, "bottle-green", "cream"),
        ):
            spout_pts = [
                (tx_p, top + 0.278, tz + 0.035),
                (tx_p, top + 0.278, tz + 0.095),
                (tx_p, top + 0.262, tz + 0.118),
                (tx_p, top + 0.222, tz + 0.122),
            ]
            add_tube(body, spout_pts, [0.013, 0.011, 0.010, 0.0085], "brass", sides=8, smooth=True)
            add_lathe(body, tx_p, tz + 0.010, [(top + 0.310, 0.018), (top + 0.335, 0.013)], "brass", sides=10)
            h_spec = [
                (0.00, 0.012),
                (0.025, 0.016),
                (0.065, 0.026),
                (0.115, 0.030),
                (0.155, 0.024),
                (0.175, 0.013),
            ]
            h_rings = [
                [
                    (tx_p + r * math.cos(t), top + 0.330 + dy, tz + 0.010 + dy * 0.18 + r * math.sin(t))
                    for t in (2 * math.pi * k / 10 for k in range(10))
                ]
                for dy, r in h_spec
            ]
            add_loft(body, h_rings, handle_tone, smooth=True)
            add_ellipsoid(body, (tx_p, top + 0.512, tz + 0.042), (0.015, 0.016, 0.015), "brass", u_segs=8, v_segs=4)
            add_ellipsoid(body, (tx_p, top + 0.285, tz + 0.048), (0.032, 0.038, 0.010), "brass", u_segs=8, v_segs=4)
            add_ellipsoid(body, (tx_p, top + 0.285, tz + 0.055), (0.025, 0.030, 0.007), badge_tone, u_segs=8, v_segs=4)

        # --- After-closing bar props (zero leftover drinks!) ---
        # Neat folded cream-and-crimson bar cloth left beside the taps after wiping down
        add_box(body, (0.72, top, front - 0.31), (0.91, top + 0.020, front - 0.16), "towel", bevel=0.006)
        add_box(body, (0.72, top + 0.015, front - 0.26), (0.91, top + 0.022, front - 0.24), "towel-stripe")
        add_box(body, (0.72, top + 0.015, front - 0.21), (0.91, top + 0.022, front - 0.19), "towel-stripe")

        # Bartender's clean workspace in front of the one stool kept down (x ~ 2.9):
        # one coaster ready for Paws's milk + a small folded polishing cloth
        add_lathe(body, 3.04, front - 0.10, [(top, 0.056), (top + 0.006, 0.056)], "photo", sides=12)
        add_lathe(body, 3.04, front - 0.10, [(top + 0.005, 0.040), (top + 0.008, 0.040)], "bottle-green", sides=10)
        add_box(body, (2.56, top, front - 0.34), (2.74, top + 0.018, front - 0.20), "towel", bevel=0.005)
        add_box(body, (2.56, top + 0.014, front - 0.28), (2.74, top + 0.020, front - 0.26), "towel-stripe")

        # --- Drying mat & striped tea towel for the freshly washed glasses (x 3.30..4.02) ---
        mx0, mx1 = 3.30, 4.02
        mz0, mz1 = front - 0.45, front - 0.09
        # Dark ribbed rubber bar drying mat underneath
        add_box(body, (mx0, top, mz0), (mx1, top + 0.010, mz1), "iron", bevel=0.004)
        # Cream-and-crimson striped pub drying towel spread flat across the mat
        add_box(body, (mx0 + 0.025, top + 0.008, mz0 + 0.020), (mx1 - 0.025, top + 0.017, mz1 - 0.020), "towel", bevel=0.004)
        for sz_s in (mz0 + 0.052, mz0 + 0.072, mz1 - 0.072, mz1 - 0.052):
            add_box(body, (mx0 + 0.024, top + 0.014, sz_s - 0.006), (mx1 - 0.024, top + 0.019, sz_s + 0.006), "towel-stripe")

        # Brass pub service bell & tidy stack of dry coasters right of the drying mat
        bx_bell = lens.at(1214, 356, front).x
        bz_bell = front - 0.16
        add_lathe(body, bx_bell, bz_bell, [(top, 0.056), (top + 0.014, 0.052)], "iron", sides=12, smooth=True)
        add_lathe(
            body,
            bx_bell,
            bz_bell,
            [(top + 0.012, 0.048), (top + 0.038, 0.046), (top + 0.062, 0.034), (top + 0.072, 0.016)],
            "brass",
            sides=12,
            smooth=True,
        )
        add_lathe(
            body,
            bx_bell,
            bz_bell,
            [(top + 0.070, 0.008), (top + 0.086, 0.008), (top + 0.088, 0.014), (top + 0.094, 0.014)],
            "brass-warm",
            sides=8,
        )
        # Neat stack of dry coasters tucked behind the bell
        for k in range(4):
            cy_c = top + k * 0.006
            add_lathe(body, bx_bell + 0.08, front - 0.30, [(cy_c, 0.052), (cy_c + 0.005, 0.052)], "photo" if k % 2 == 0 else "poster-red", sides=10)

        # Preserve all bar place_* nodes in their exact pub.py positions
        bar_places = (
            ("bar-stool-1", 0.90, front - 0.07, 180),
            ("bar-stool-2", 1.62, front - 0.10, 180),
            ("bar-stool-3", 2.16, front - 0.10, 180),
            ("bar-stool-4", 3.30, front - 0.10, 180),
            ("bar-stool-5", 3.92, front - 0.06, 180),
            ("kitchen-hatch", 4.46, front - 0.16, 0),
        )
        for pid, px, pz, facing in bar_places:
            self.room.place_node(pid, (px, top, pz), facing=facing)

    def drying_glasses(self) -> None:
        """Nine freshly washed upturned glasses drying on the bar towel (`x 3.34..3.98`):
        four British nonic pint glasses in the back row, two heavy tumblers front-left, and three
        stemmed wine glasses front-right with their stems and circular feet pointing up. Built on a
        separate transparent mesh so glass casts no shadow stripes in Three.js or EEVEE."""
        front = self.lens.depth_at(512)
        towel_y = self.lens.at(748, 385, front + 0.06).y + 0.017
        glass_mats = {k: material(k, hex_col, alpha=alpha) for k, (hex_col, alpha) in GLASS_COLOURS.items()}
        glass = Body(glass_mats)

        def add_shine(cx: float, cz: float, y0: float, y1: float, r0: float, r1: float, az_deg: float = -36.0) -> None:
            """Crisp narrow specular highlight ribbon catching upper-left light on the glass."""
            a0, a1 = math.radians(az_deg - 4.0), math.radians(az_deg + 4.0)
            bm = glass.bm
            slot = base._ensure_slot(glass, "bulb")
            pts = [
                (cx + (r0 + 0.0015) * math.sin(a0), y0, cz + (r0 + 0.0015) * math.cos(a0)),
                (cx + (r0 + 0.0015) * math.sin(a1), y0, cz + (r0 + 0.0015) * math.cos(a1)),
                (cx + (r1 + 0.0015) * math.sin(a1), y1, cz + (r1 + 0.0015) * math.cos(a1)),
                (cx + (r1 + 0.0015) * math.sin(a0), y1, cz + (r1 + 0.0015) * math.cos(a0)),
            ]
            f = bm.faces.new([bm.verts.new(blender(p)) for p in pts])
            f.material_index = slot
            f.smooth = False
            f.normal_update()
            b_ctr = blender((cx, 0.5 * (y0 + y1), cz))
            if f.normal.dot(f.calc_center_median() - b_ctr) < 0:
                f.normal_flip()

        # Back row: 4 inverted British nonic pint glasses (rim resting on towel, heavy base up)
        for gx, gz in (
            (3.38, front - 0.36),
            (3.51, front - 0.35),
            (3.64, front - 0.36),
            (3.77, front - 0.35),
        ):
            y0 = towel_y
            add_lathe(glass, gx, gz, [(y0, 0.043), (y0 + 0.012, 0.042)], "glass-rim", sides=10, smooth=False, cap_bottom=False, cap_top=False)
            add_lathe(
                glass,
                gx,
                gz,
                [(y0 + 0.012, 0.042), (y0 + 0.032, 0.045), (y0 + 0.046, 0.044), (y0 + 0.062, 0.039), (y0 + 0.145, 0.032)],
                "glass",
                sides=10,
                smooth=False,
                cap_bottom=False,
                cap_top=False,
            )
            add_lathe(glass, gx, gz, [(y0 + 0.145, 0.032), (y0 + 0.160, 0.030)], "glass-base", sides=10, smooth=False, cap_bottom=False, cap_top=True)
            add_shine(gx, gz, y0 + 0.024, y0 + 0.140, 0.043, 0.033)

        # Front-left: 2 inverted rocks / half-pint tumblers
        for gx, gz in ((3.41, front - 0.19), (3.55, front - 0.20)):
            y0 = towel_y
            add_lathe(glass, gx, gz, [(y0, 0.039), (y0 + 0.010, 0.038)], "glass-rim", sides=10, smooth=False, cap_bottom=False, cap_top=False)
            add_lathe(glass, gx, gz, [(y0 + 0.010, 0.038), (y0 + 0.088, 0.034)], "glass", sides=10, smooth=False, cap_bottom=False, cap_top=False)
            add_lathe(glass, gx, gz, [(y0 + 0.088, 0.034), (y0 + 0.106, 0.032)], "glass-base", sides=10, smooth=False, cap_bottom=False, cap_top=True)
            add_shine(gx, gz, y0 + 0.018, y0 + 0.088, 0.038, 0.034)

        # Front-right: 3 inverted stemmed wine glasses (tulip bowl down, slender stem & foot up!)
        for gx, gz in ((3.72, front - 0.18), (3.84, front - 0.21), (3.95, front - 0.18)):
            y0 = towel_y
            add_lathe(glass, gx, gz, [(y0, 0.033), (y0 + 0.010, 0.035)], "glass-rim", sides=10, smooth=False, cap_bottom=False, cap_top=False)
            add_lathe(
                glass,
                gx,
                gz,
                [(y0 + 0.010, 0.035), (y0 + 0.045, 0.040), (y0 + 0.072, 0.034), (y0 + 0.092, 0.014)],
                "glass",
                sides=10,
                smooth=False,
                cap_bottom=False,
                cap_top=False,
            )
            add_lathe(
                glass,
                gx,
                gz,
                [
                    (y0 + 0.092, 0.014),
                    (y0 + 0.102, 0.006),
                    (y0 + 0.172, 0.0055),
                    (y0 + 0.180, 0.012),
                    (y0 + 0.186, 0.033),
                    (y0 + 0.191, 0.034),
                ],
                "glass-base",
                sides=10,
                smooth=False,
                cap_bottom=False,
                cap_top=True,
            )
            add_shine(gx, gz, y0 + 0.018, y0 + 0.072, 0.037, 0.035)

        glass.finish("drying-glasses")

    # --- Overhead pendant lamps switched off -----------------------------------------------------

    def _pendant_lamp(self, cx: float, z: float, y_top: float, y_bot: float, r_rim: float) -> None:
        """Ceiling green-enamel pendant lamps switched OFF after closing (`shade-inner-off`,
        `bulb-off`), leaving the warm low glow to the wall sconces and back bar."""
        body = self.body
        add_lathe(
            body,
            cx,
            z,
            [
                (self.top, 0.085),
                (self.top - 0.018, 0.082),
                (self.top - 0.042, 0.045),
                (self.top - 0.058, 0.022),
            ],
            "iron",
            sides=10,
            smooth=True,
        )
        add_lathe(body, cx, z, [(self.top - 0.054, 0.028), (self.top - 0.068, 0.020)], "brass", sides=8)
        add_lathe(body, cx, z, [(y_top + 0.085, 0.011), (self.top - 0.062, 0.011)], "cord", sides=6, smooth=True)
        gal_prof = [
            (y_top + 0.095, 0.016),
            (y_top + 0.085, 0.032),
            (y_top + 0.065, 0.028),
            (y_top + 0.052, 0.044),
            (y_top + 0.038, 0.042),
            (y_top + 0.018, 0.064),
            (y_top - 0.002, 0.082),
        ]
        add_lathe(body, cx, z, gal_prof, "brass", sides=10, smooth=True)
        h_sh = y_top - y_bot
        shade_prof = [
            (y_top + 0.005, 0.072),
            (y_top - h_sh * 0.14, r_rim * 0.44),
            (y_top - h_sh * 0.36, r_rim * 0.66),
            (y_top - h_sh * 0.65, r_rim * 0.86),
            (y_top - h_sh * 0.88, r_rim * 0.99),
            (y_bot + 0.008, r_rim * 1.03),
            (y_bot - 0.006, r_rim * 1.01),
            (y_bot - 0.010, r_rim * 0.95),
        ]
        add_lathe(body, cx, z, shade_prof, "lamp-shade", sides=14, smooth=True, cap_bottom=False, cap_top=True)
        inner_prof = [
            (y_bot - 0.008, r_rim * 0.95),
            (y_bot + 0.018, r_rim * 0.86),
            (y_top - h_sh * 0.38, r_rim * 0.56),
            (y_top - h_sh * 0.12, 0.065),
        ]
        add_lathe(body, cx, z, inner_prof, "shade-inner-off", sides=12, smooth=True, cap_bottom=False, cap_top=True)
        bulb_y = y_bot - 0.018
        add_lathe(body, cx, z, [(y_bot + 0.055, 0.028), (y_bot + 0.015, 0.036)], "brass-warm", sides=8)
        add_ellipsoid(body, (cx, bulb_y, z), (0.068, 0.056, 0.068), "bulb-off", u_segs=8, v_segs=5)

    # --- Wall props: clock set to 12:20, switch flipped off, warm low amber sconces --------------

    def wall_props(self) -> None:
        """Pub wall dressing after closing: wall clock past midnight (12:20), main light switch
        flipped down, and brass wall sconces glowing in low warm amber (`lamp-amber`)."""
        body, wall = self.body, self.wall
        m = self.lens.metres(wall)

        clk_x, clk_y = self.wx(276), self.y(178)
        r_out = 26.5 * m
        r_dial = 20.5 * m
        bezel_z_r = [
            (wall - 0.004, r_out * 1.02),
            (wall + 0.034, r_out * 1.02),
            (wall + 0.052, r_out * 0.96),
            (wall + 0.062, r_dial * 1.06),
            (wall + 0.054, r_dial * 0.98),
        ]
        bezel_rings = [
            [(clk_x + r * math.cos(t), clk_y + r * math.sin(t), z_v) for t in (2 * math.pi * k / 20 for k in range(20))]
            for z_v, r in bezel_z_r
        ]
        add_loft(body, bezel_rings, "wood-dark", smooth=True, cap_start=True, cap_end=False)
        brass_z_r = [
            (wall + 0.044, r_dial * 1.06),
            (wall + 0.065, r_dial * 1.04),
            (wall + 0.065, r_dial * 0.96),
            (wall + 0.044, r_dial * 0.96),
        ]
        add_loft(
            body,
            [[(clk_x + r * math.cos(t), clk_y + r * math.sin(t), z_v) for t in (2 * math.pi * k / 20 for k in range(20))] for z_v, r in brass_z_r],
            "brass",
            smooth=True,
            cap_start=False,
            cap_end=False,
        )
        dial_ring = [(clk_x + r_dial * 0.97 * math.cos(t), clk_y + r_dial * 0.97 * math.sin(t)) for t in (2 * math.pi * k / 20 for k in range(20))]
        add_extrude_z(body, wall + 0.030, wall + 0.050, dial_ring, "cream", smooth=False)
        for h in range(12):
            ang = math.radians(90 - h * 30)
            is_q = h % 3 == 0
            r0 = r_dial * (0.72 if is_q else 0.78)
            r1 = r_dial * 0.90
            add_tube(
                body,
                [
                    (clk_x + r0 * math.cos(ang), clk_y + r0 * math.sin(ang), wall + 0.054),
                    (clk_x + r1 * math.cos(ang), clk_y + r1 * math.sin(ang), wall + 0.054),
                ],
                0.0065 if is_q else 0.0042,
                "cord",
                sides=5,
            )
        # Clock hands set to 12:20 (past midnight, after closing!)
        for ang_deg, length, thick in ((90 - (12 + 20 / 60) * 30, r_dial * 0.52, 0.008), (90 - 4 * 30, r_dial * 0.74, 0.006)):
            a = math.radians(ang_deg)
            add_tube(
                body,
                [(clk_x, clk_y, wall + 0.059), (clk_x + length * math.cos(a), clk_y + length * math.sin(a), wall + 0.059)],
                thick,
                "cord",
                sides=6,
            )
        add_ellipsoid(body, (clk_x, clk_y, wall + 0.062), (0.015, 0.015, 0.010), "brass", u_segs=8, v_segs=4)

        # Framed vintage Punland gig poster under the clock
        px0, px1 = self.wx(244), self.wx(308)
        py_top, py_bot = self.y(236), self.y(328)
        add_bevel_rect_z(body, px0 - 0.022, px1 + 0.022, py_bot - 0.022, py_top + 0.022, wall - 0.004, wall + 0.026, 0.007, "frame")
        add_box(body, (px0, py_bot, wall + 0.018), (px1, py_top, wall + 0.032), "photo")
        ph = py_top - py_bot
        add_box(body, (px0 + 0.02, py_top - ph * 0.28, wall + 0.030), (px1 - 0.02, py_top - 0.02, wall + 0.036), "poster-red")
        add_box(body, (px0 + 0.02, py_bot + 0.02, wall + 0.030), (px1 - 0.02, py_bot + ph * 0.24, wall + 0.036), "poster-teal")
        pmx, pmy = 0.5 * (px0 + px1), py_bot + ph * 0.45
        add_ellipsoid(body, (pmx, pmy - 0.055, wall + 0.036), (0.088, 0.074, 0.010), "wood-warm", u_segs=10, v_segs=4)
        add_ellipsoid(body, (pmx, pmy + 0.022, wall + 0.036), (0.064, 0.052, 0.010), "wood-warm", u_segs=10, v_segs=4)
        add_box(body, (pmx - 0.013, pmy + 0.055, wall + 0.032), (pmx + 0.013, pmy + 0.175, wall + 0.042), "wood-dark")
        add_box(body, (pmx - 0.024, pmy + 0.165, wall + 0.032), (pmx + 0.024, pmy + 0.212, wall + 0.042), "wood-dark", bevel=0.004)
        add_ellipsoid(body, (pmx, pmy + 0.004, wall + 0.046), (0.024, 0.024, 0.006), "wood-dark", u_segs=8, v_segs=4)
        add_box(body, (pmx - 0.038, pmy - 0.068, wall + 0.044), (pmx + 0.038, pmy - 0.054, wall + 0.049), "cream")
        add_box(body, (px0 + 0.06, py_top - ph * 0.18, wall + 0.034), (px1 - 0.06, py_top - ph * 0.11, wall + 0.040), "cream")
        add_box(body, (px0 + 0.08, py_bot + ph * 0.10, wall + 0.034), (px1 - 0.08, py_bot + ph * 0.15, wall + 0.040), "sign-gold")

        # Light switch beside the street door toggled DOWN (overhead lights off)
        sw_x, sw_y = self.wx(42), self.y(312)
        add_bevel_rect_z(body, sw_x - 0.042, sw_x + 0.042, sw_y - 0.056, sw_y + 0.056, wall - 0.004, wall + 0.024, 0.008, "wood-dark")
        add_ellipsoid(body, (sw_x, sw_y, wall + 0.028), (0.028, 0.028, 0.012), "brass", u_segs=8, v_segs=4)
        add_ellipsoid(body, (sw_x, sw_y - 0.010, wall + 0.042), (0.009, 0.016, 0.012), "brass-warm", u_segs=6, v_segs=3)

        # Warm glowing brass wall sconce beside the bar (`lamp-glow` warm low bar light)
        sx, sy = self.wx(766), self.y(188)
        add_ellipsoid(body, (sx, sy, wall + 0.008), (0.064, 0.102, 0.018), "wood-dark", u_segs=10, v_segs=5)
        add_ellipsoid(body, (sx, sy, wall + 0.018), (0.050, 0.084, 0.018), "brass-warm", u_segs=10, v_segs=5)
        add_ellipsoid(body, (sx, sy, wall + 0.030), (0.030, 0.052, 0.014), "brass", u_segs=8, v_segs=4)
        sconce_arm = [
            (sx, sy - 0.010, wall + 0.030),
            (sx, sy - 0.038, wall + 0.088),
            (sx, sy - 0.012, wall + 0.145),
            (sx, sy + 0.042, wall + 0.160),
        ]
        add_tube(body, sconce_arm, 0.011, "brass", sides=8, smooth=True)
        s_cx, s_cz = sx, wall + 0.160
        add_lathe(body, s_cx, s_cz, [(sy + 0.032, 0.022), (sy + 0.054, 0.042), (sy + 0.066, 0.034)], "brass", sides=10)
        add_lathe(body, s_cx, s_cz, [(sy + 0.062, 0.036), (sy + 0.072, 0.036)], "iron", sides=10)
        shade_s = [
            (sy + 0.070, 0.034),
            (sy + 0.098, 0.066),
            (sy + 0.140, 0.072),
            (sy + 0.174, 0.060),
            (sy + 0.190, 0.072),
        ]
        add_lathe(body, s_cx, s_cz, shade_s, "lamp-glow", sides=12, smooth=True)
        add_ellipsoid(body, (sx, sy - 0.054, wall + 0.088), (0.014, 0.022, 0.014), "brass", u_segs=6, v_segs=4)

        # Small framed chalkboard above the beer taps
        fx0, fx1 = self.wx(742), self.wx(780)
        fy_top, fy_bot = self.y(236), self.y(288)
        add_bevel_rect_z(body, fx0 - 0.015, fx1 + 0.015, fy_bot - 0.015, fy_top + 0.015, wall - 0.004, wall + 0.022, 0.006, "wood-dark")
        add_box(body, (fx0, fy_bot, wall + 0.016), (fx1, fy_top, wall + 0.026), "iron")
        for k, (lw_f, tone) in enumerate(((0.74, "sign-gold"), (0.58, "cream"), (0.66, "cream"), (0.48, "cream"))):
            ly = fy_top - 0.068 - k * 0.076
            half = (fx1 - fx0) * 0.5 * lw_f
            mx_f = 0.5 * (fx0 + fx1)
            add_box(body, (mx_f - half, ly - 0.011, wall + 0.024), (mx_f + half, ly + 0.011, wall + 0.030), tone)

        # Warm amber wing wall sconces
        def wall_sconce(sc_x: float, sc_y: float) -> None:
            add_ellipsoid(body, (sc_x, sc_y, wall + 0.060), (0.052, 0.084, 0.016), "brass-warm", u_segs=8, v_segs=4)
            add_tube(
                body,
                [(sc_x, sc_y - 0.01, wall + 0.068), (sc_x, sc_y - 0.03, wall + 0.14), (sc_x, sc_y + 0.04, wall + 0.18)],
                0.010,
                "brass",
                sides=6,
            )
            add_lathe(body, sc_x, wall + 0.18, [(sc_y + 0.04, 0.030), (sc_y + 0.11, 0.062), (sc_y + 0.16, 0.054)], "lamp-amber", sides=10, smooth=True)

        for px_sc in (-10.05, -7.35, 7.22, 10.48):
            wall_sconce(px_sc, 2.08)

        # Left-wing mirror & right-wing prints / tankards
        add_bevel_rect_z(body, -12.35, -10.65, 1.56, 2.52, wall - 0.004, wall + 0.046, 0.012, "wood-dark")
        add_box(body, (-12.24, 1.66, wall + 0.032), (-10.76, 2.42, wall + 0.050), "mirror")
        add_box(body, (-12.18, 1.72, wall + 0.048), (-12.00, 2.36, wall + 0.054), "mirror-sheen")
        add_box(body, (-11.62, 1.72, wall + 0.048), (-11.52, 2.36, wall + 0.054), "mirror-sheen")
        add_box(body, (-12.26, 2.40, wall + 0.044), (-10.74, 2.44, wall + 0.056), "brass-warm")

        for px_c, col_top, col_bot in ((8.05, "poster-teal", "sign-gold"), (9.65, "poster-red", "poster-violet")):
            add_bevel_rect_z(body, px_c - 0.42, px_c + 0.42, 1.68, 2.58, wall - 0.004, wall + 0.034, 0.009, "frame")
            add_box(body, (px_c - 0.35, 1.75, wall + 0.024), (px_c + 0.35, 2.51, wall + 0.040), "photo")
            add_box(body, (px_c - 0.30, 2.24, wall + 0.036), (px_c + 0.30, 2.46, wall + 0.045), col_top)
            add_box(body, (px_c - 0.30, 1.82, wall + 0.036), (px_c + 0.30, 2.16, wall + 0.045), col_bot)
            add_box(body, (px_c - 0.16, 1.92, wall + 0.042), (px_c + 0.16, 2.08, wall + 0.050), "fascia")
        add_box(body, (8.55, 1.88, wall - 0.005), (9.15, 1.94, wall + 0.20), "shelf", bevel=0.008)
        for dx_t, col_t in ((-0.18, "brass-warm"), (0.0, "chrome"), (0.18, "brass")):
            add_lathe(body, 8.85 + dx_t, wall + 0.11, [(1.94, 0.042), (2.08, 0.038), (2.10, 0.042)], col_t, sides=10)

    # --- Closing-time floor prop: galvanised mop & bucket beside the bar -------------------------

    def closing_props(self) -> None:
        """Galvanised steel mop bucket with soapy water and a wooden-handled cotton string mop
        leaning inside it, tucked neatly in the non-walkable alcove beside the left end of the bar
        (`x = 0.50, z = -2.68`, well behind the walkable line at `z = -1.92`)."""
        body = self.body
        bx, bz = 0.50, -2.68

        # Tapered galvanised bucket with dark foot ring, rolled rim & soapy water inside
        add_lathe(body, bx, bz, [(0.0, 0.132), (0.018, 0.136)], "galv-dark", sides=12)
        add_lathe(
            body,
            bx,
            bz,
            [(0.018, 0.136), (0.120, 0.150), (0.128, 0.156), (0.136, 0.152), (0.240, 0.168), (0.312, 0.180)],
            "galv",
            sides=12,
            cap_bottom=False,
            cap_top=False,
        )
        add_lathe(
            body,
            bx,
            bz,
            [(0.312, 0.180), (0.324, 0.188), (0.332, 0.184), (0.332, 0.172)],
            "galv-light",
            sides=12,
            cap_bottom=False,
            cap_top=False,
        )
        add_lathe(
            body,
            bx,
            bz,
            [(0.332, 0.172), (0.220, 0.152)],
            "galv-dark",
            sides=12,
            cap_bottom=False,
            cap_top=False,
        )
        add_lathe(body, bx, bz, [(0.218, 0.152), (0.222, 0.152)], "water", sides=12, cap_bottom=False, cap_top=True)

        # Arched wire bail handle draped forward over the bucket rim
        bail = [
            (bx + 0.188 * math.cos(math.pi * i / 8), 0.300 - 0.120 * math.sin(math.pi * i / 8), bz + 0.175 * math.sin(math.pi * i / 8))
            for i in range(9)
        ]
        add_tube(body, bail, 0.005, "iron", sides=4)

        # Leaning wooden mop handle + brass ferrule + iron clamp + fluffy cotton mop strands
        p_head = Vector((bx + 0.03, 0.36, bz + 0.02))
        p_top = Vector((bx + 0.14, 1.24, bz - 0.05))
        axis = (p_top - p_head).normalized()
        add_tube(body, [tuple(p_head), tuple(p_head + axis * 0.06)], [0.020, 0.018], "brass", sides=6)
        add_tube(body, [tuple(p_head + axis * 0.06), tuple(p_top - axis * 0.06)], 0.015, "wood-warm", sides=6)
        add_tube(body, [tuple(p_top - axis * 0.06), tuple(p_top)], [0.018, 0.016], "iron", sides=6)
        # Iron mop jaw + crown + draping cotton strands inside the bucket
        p_jaw = p_head - axis * 0.045
        add_tube(body, [tuple(p_jaw), tuple(p_head + axis * 0.01)], [0.036, 0.022], "iron", sides=6)
        add_lathe(
            body,
            p_jaw.x,
            p_jaw.z,
            [(p_jaw.y - 0.02, 0.062), (p_jaw.y + 0.015, 0.072), (p_jaw.y + 0.045, 0.048)],
            "cotton",
            sides=8,
        )
        for k in range(6):
            a = 2 * math.pi * k / 6
            px = p_jaw.x + 0.065 * math.cos(a)
            pz = p_jaw.z + 0.065 * math.sin(a)
            add_tube(
                body,
                [(p_jaw.x, p_jaw.y, p_jaw.z), (px, p_jaw.y - 0.04, pz), (px * 0.96 + bx * 0.04, 0.22, pz * 0.96 + bz * 0.04)],
                [0.016, 0.019, 0.012],
                "cotton" if k % 2 == 0 else "cotton-wet",
                sides=4,
            )

    # --- Extra preview shot: close-up of the bar, drying glasses & upturned bar stools -----------

    def bar_preview(self, folder: str) -> None:
        """Close-up of the bar counter showing the drying glasses, upturned bar stools, and the
        one bar stool kept down in front of the bartender."""
        cam = self.room.shot("closeup-bar", Vector((3.22, 1.50, -0.65)), Vector((3.62, 1.06, -2.68)), 34.0)
        render(os.path.join(folder, "closeup-bar.png"), cam, SCENE_WIDTH, SCENE_HEIGHT)


def _triangle_count() -> int:
    return sum(
        len(p.vertices) - 2
        for obj in bpy.data.objects
        if obj.type == "MESH"
        for p in obj.data.polygons
    )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    colours, pictures = closed_colours()
    room = Room("pub-closed", colours)
    pub = PubClosed(room, pictures)
    pub.ground()
    pub.walls()
    pub.shell()
    pub.ceiling()
    pub.window()
    pub.door()
    pub.kitchen_door()
    pub.stairs_to_holding_pen()
    pub.furniture()
    pub.extra_furniture()
    pub.fame()
    pub.back_bar()
    pub.bar()
    pub.drying_glasses()
    pub.bar_stools()
    pub.lamps()
    pub.wall_props()
    pub.closing_props()
    pub.outside()
    pub.body.finish("pub")
    room.camera()
    print(f"scene/pub-closed: {_triangle_count()} triangles")
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        folder = os.path.abspath(args.previews)
        room.previews(folder)
        pub.wing_previews(folder)
        pub.bar_preview(folder)


if __name__ == "__main__":
    main()
