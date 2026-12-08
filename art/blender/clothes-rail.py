"""Second-hand clothes stall, object/clothes-rail (#613): a wheeled chrome-and-iron market
clothes rail (~1.4 m tall, ~1.2 m wide) standing on the High Street pavement, carrying a
black leather biker jacket on a hanger alongside second-hand vintage garments, a glittery
dusk-pink & sign-gold sequin scarf draped over the top bar, and a pair of gold-rimmed star
shades clipped onto a hand-written cream price card.

<= 2,000 tris (meets both the asset contract and #613), origin at the centre of its resting
base (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/clothes-rail.py -- \\
        --out frontend/public/models/objects/clothes-rail.glb \\
        [--previews docs/screenshots/blender/clothes-rail]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import placed, rest
from protagonist import (
    HEAD_ORIGIN,
    LEATHER_JACKET,
    SEQUIN_SCARF,
    STAR_SHADES,
    _add_box_prism,
    add_curved_tube,
    add_loft,
    add_sequin_diamond,
    add_solid_sheet,
    star_shades,
)

COLOURS = {
    **STAR_SHADES,
    **SEQUIN_SCARF,
    **LEATHER_JACKET,
    "iron": "#26272E",          # STYLE.md Slot: wheeled frame base & rubber casters
    "chrome": "#8E8B98",        # STYLE.md Label: tubular steel uprights & top bar
    "hanger-wood": "#8A5A34",   # STYLE.md Guitar base: wooden coat hangers
    "vintage-teal": "#5FA39A",  # STYLE.md Spray teal: second-hand shirt on hanger
    "vintage-violet": "#8A7FA8",  # STYLE.md Poster violet: second-hand cardigan on hanger
    "vintage-brick": "#6E4038",  # STYLE.md Brick: second-hand jacket collar/cuff detail
    "card-paper": "#D9CDB4",    # STYLE.md Flyer paper: hand-written price card
    "card-red": "#C8483B",      # STYLE.md Poster red: sale tag stripe & clip
    "ink": "#2A1C1A",           # STYLE.md Architecture ink: hand-written price strokes
}

RAIL_Y = 1.36
HALF_W = 0.54
BASE_D = 0.21


def _add_wheel(body: Body, cx: float, cz: float) -> None:
    """Low-poly caster wheel touching y = 0 with a dark iron fork up to the base skid."""
    r = 0.032
    hw = 0.011
    cy = r
    sides = 6
    rings = [
        [(cx - hw, cy + r * math.sin(2 * math.pi * k / sides), cz + r * math.cos(2 * math.pi * k / sides)) for k in range(sides)],
        [(cx + hw, cy + r * math.sin(2 * math.pi * k / sides), cz + r * math.cos(2 * math.pi * k / sides)) for k in range(sides)],
    ]
    add_loft(body, rings, "iron", None, cap_start=True, cap_end=True, smooth=False)
    # Caster fork connecting axle up to the base skid (y = 0.082)
    _add_box_prism(body, (cx, cy, cz), (cx, 0.084, cz), 0.014, 0.014, "chrome", None, (0.0, 0.0, 1.0))


def build_frame(body: Body) -> None:
    """Wheeled metal market clothes rail: ~1.40 m tall, ~1.20 m wide, 4 caster wheels on y = 0."""
    # Four casters at the corners of the base skids
    for sx in (-1, 1):
        for sz in (-1, 1):
            _add_wheel(body, sx * HALF_W, sz * BASE_D)

        # Horizontal base skid running front-to-back
        _add_box_prism(
            body,
            (sx * HALF_W, 0.088, -BASE_D - 0.015),
            (sx * HALF_W, 0.088, BASE_D + 0.015),
            0.015,
            0.014,
            "iron",
            None,
            (0.0, 1.0, 0.0),
        )
        # Main vertical upright pole
        _add_box_prism(
            body,
            (sx * HALF_W, 0.088, 0.0),
            (sx * HALF_W, RAIL_Y + 0.015, 0.0),
            0.014,
            0.014,
            "chrome",
            None,
            (0.0, 0.0, 1.0),
        )
        # Diagonal base gussets front & back for market-stall sturdiness
        for sz in (-1, 1):
            _add_box_prism(
                body,
                (sx * HALF_W, 0.095, sz * 0.14),
                (sx * HALF_W, 0.24, 0.0),
                0.008,
                0.008,
                "iron",
                None,
                (1.0, 0.0, 0.0),
            )

    # Lower twin rack bars connecting left & right bases
    for zb in (-0.06, 0.06):
        _add_box_prism(
            body,
            (-HALF_W, 0.105, zb),
            (HALF_W, 0.105, zb),
            0.010,
            0.010,
            "iron",
            None,
            (0.0, 1.0, 0.0),
        )

    # Top hanging crossbar extending to 1.22 m total width with end stoppers
    _add_box_prism(
        body,
        (-0.61, RAIL_Y, 0.0),
        (0.61, RAIL_Y, 0.0),
        0.014,
        0.014,
        "chrome",
        None,
        (0.0, 1.0, 0.0),
    )
    for sx in (-1, 1):
        _add_box_prism(
            body,
            (sx * 0.595, RAIL_Y, 0.0),
            (sx * 0.625, RAIL_Y, 0.0),
            0.020,
            0.020,
            "iron",
            None,
            (0.0, 1.0, 0.0),
        )


def _hanger_on_bar(body: Body, x: float, yaw_deg: float = 0.0, half_w: float = 0.155) -> None:
    """Wooden coat hanger hooked over the rail bar at (x, RAIL_Y, 0), turned `yaw_deg`."""
    p = placed((0.0, yaw_deg, 0.0), (x, RAIL_Y, 0.0))
    # Hook curving over the rail bar (from y = +0.028 down to hanger apex at y = -0.072)
    hook = ((0.0, 0.024, -0.015), (0.0, 0.030, 0.015), (0.0, -0.012, 0.016), (0.0, -0.072, 0.0))
    for a, b in zip(hook, hook[1:]):
        _add_box_prism(body, p(a), p(b), 0.004, 0.004, "silver", None, (1.0, 0.0, 0.0))
    # Wooden shoulder arms
    apex = p((0.0, -0.072, 0.0))
    for s in (-1, 1):
        _add_box_prism(body, apex, p((s * half_w, -0.128, 0.0)), 0.009, 0.011, "hanger-wood", None, (0.0, 0.0, 1.0))


def build_leather_jacket_on_rail(body: Body, x: float, yaw_deg: float = 12.0) -> None:
    """Stylized low-poly black leather biker jacket with silver zips hanging prominently on the
    rail (same palette & biker features as worn_leather-jacket / object/leather-jacket)."""
    _hanger_on_bar(body, x, yaw_deg=yaw_deg, half_w=0.165)
    p = placed((0.0, yaw_deg, 0.0), (x, RAIL_Y - 0.125, 0.0))

    # Open front biker torso (left panel, back, right panel) built as one compact solid shell
    # Local y = 0 at shoulders down to -0.46 at bottom hem
    rows_spec = (
        # (y, hw, fz, bz, open_x)
        (0.00, 0.158, 0.068, -0.068, 0.056),
        (-0.14, 0.156, 0.076, -0.072, 0.044),
        (-0.30, 0.152, 0.074, -0.070, 0.040),
        (-0.46, 0.154, 0.072, -0.068, 0.042),
    )
    outer_g: list[list[Point]] = []
    inner_g: list[list[Point]] = []
    th = 0.010
    for y, hw, fz, bz, ox in rows_spec:
        # 7 columns wrapping from left front edge -> left side -> back -> right side -> right front edge
        pts_o = [
            (ox, y, fz),
            (hw, y, fz * 0.6),
            (hw, y, bz * 0.6),
            (0.0, y, bz),
            (-hw, y, bz * 0.6),
            (-hw, y, fz * 0.6),
            (-ox, y, fz),
        ]
        pts_i = [
            (ox, y, fz - th),
            (hw - th, y, fz * 0.5),
            (hw - th, y, bz * 0.5),
            (0.0, y, bz + th),
            (-hw + th, y, bz * 0.5),
            (-hw + th, y, fz * 0.5),
            (-ox, y, fz - th),
        ]
        outer_g.append([p(pt) for pt in pts_o])
        inner_g.append([p(pt) for pt in pts_i])
    add_solid_sheet(
        body,
        outer_g,
        inner_g,
        "leather",
        None,
        smooth=False,
        inner_part="leather-lapel",
        row_parts={2: "leather-lapel"},
    )

    # Notched biker lapels, vertical front silver zips, hip pocket zips & silver studs
    for s in (-1, 1):
        # Folded darker lapel wing
        l_pts = [
            p((s * 0.055, -0.01, 0.072)),
            p((s * 0.125, -0.04, 0.076)),
            p((s * 0.110, -0.14, 0.080)),
            p((s * 0.046, -0.17, 0.078)),
        ]
        l_in = [
            p((s * 0.055, -0.01, 0.064)),
            p((s * 0.125, -0.04, 0.068)),
            p((s * 0.110, -0.14, 0.072)),
            p((s * 0.046, -0.17, 0.070)),
        ]
        add_solid_sheet(body, [l_pts[:2], [l_pts[3], l_pts[2]]], [l_in[:2], [l_in[3], l_in[2]]], "leather-lapel", None, smooth=False)
        # Silver lapel stud
        _add_box_prism(body, p((s * 0.105, -0.075, 0.074)), p((s * 0.105, -0.075, 0.084)), 0.007, 0.007, "silver", None, (0.0, 1.0, 0.0))
        # Vertical silver front zip
        _add_box_prism(body, p((s * 0.044, -0.17, 0.078)), p((s * 0.044, -0.45, 0.075)), 0.005, 0.003, "silver", None, (0.0, 0.0, 1.0))
        # Slanted silver hip zip pocket
        _add_box_prism(body, p((s * 0.072, -0.37, 0.076)), p((s * 0.124, -0.31, 0.074)), 0.0045, 0.003, "silver", None, (0.0, 0.0, 1.0))

        # Hanging leather sleeve (6-sided tube hanging straight down)
        s_pts = [
            p((s * 0.155, -0.02, 0.0)),
            p((s * 0.195, -0.14, 0.002)),
            p((s * 0.200, -0.32, 0.006)),
            p((s * 0.195, -0.47, 0.010)),
        ]
        add_curved_tube(
            body,
            s_pts,
            [(0.048, 0.052), (0.046, 0.048), (0.043, 0.045), (0.038, 0.040)],
            "leather",
            None,
            sides=6,
            smooth=False,
            row_parts={2: "leather-lapel"},
        )
        # Silver cuff zip
        _add_box_prism(body, p((s * 0.236, -0.45, 0.012)), p((s * 0.242, -0.37, 0.010)), 0.004, 0.003, "silver", None, (0.0, 0.0, 1.0))

    # Diagonal silver chest zip pocket (+X side) & waist buckle (-X side)
    _add_box_prism(body, p((0.068, -0.21, 0.078)), p((0.126, -0.16, 0.076)), 0.0045, 0.003, "silver", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, p((-0.055, -0.43, 0.076)), p((-0.095, -0.43, 0.076)), 0.012, 0.005, "silver", None, (0.0, 0.0, 1.0))


def build_vintage_garment(
    body: Body,
    x: float,
    yaw_deg: float,
    colour: str,
    trim: str,
    length: float = 0.50,
) -> None:
    """Compact hanging second-hand shirt/cardigan on a wooden hanger (turned sideways/angled on
    the rail so the stall feels genuinely stocked)."""
    _hanger_on_bar(body, x, yaw_deg=yaw_deg, half_w=0.145)
    p = placed((0.0, yaw_deg, 0.0), (x, RAIL_Y - 0.125, 0.0))
    rings = [
        [p((sx * 0.145, 0.0, sz * 0.042)) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))],
        [p((sx * 0.155, -length * 0.48, sz * 0.048)) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))],
        [p((sx * 0.168, -length, sz * 0.052)) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))],
    ]
    add_loft(body, rings, colour, None, cap_start=True, cap_end=True, smooth=False)
    # Sleeves hanging beside body
    for s in (-1, 1):
        _add_box_prism(
            body,
            p((s * 0.152, -0.02, 0.0)),
            p((s * 0.180, -length * 0.88, 0.0)),
            0.032,
            0.032,
            colour,
            None,
            (0.0, 0.0, 1.0),
        )
    # Trim placket / collar strip
    _add_box_prism(body, p((0.0, -0.01, 0.046)), p((0.0, -length + 0.02, 0.054)), 0.014, 0.006, trim, None, (0.0, 0.0, 1.0))


def build_draped_scarf(body: Body, x: float) -> None:
    """Glittery dusk-pink & sign-gold sequin scarf draped right over the top rail bar with both
    sequined, fringed ends hanging cleanly down the front and back."""
    # Draped ribbon wrapping over y = RAIL_Y (z from +0.035 over top to -0.035)
    drape_profile = [
        # (y, z, half_w)
        (0.79, 0.052, 0.046),   # front lower end
        (0.96, 0.048, 0.043),
        (1.14, 0.042, 0.040),
        (1.30, 0.034, 0.038),
        (1.385, 0.000, 0.040),  # cresting cleanly over the chrome top bar!
        (1.30, -0.034, 0.038),
        (1.08, -0.044, 0.042),
        (0.86, -0.050, 0.045),  # back lower end
    ]
    rows_o: list[list[Point]] = []
    rows_i: list[list[Point]] = []
    th = 0.009
    for idx, (y, z, hw) in enumerate(drape_profile):
        # Outward thickness vector (+Z on front, +Y on top, -Z on back)
        if idx < 4:
            dy, dz = 0.0, th
        elif idx == 4:
            dy, dz = th, 0.0
        else:
            dy, dz = 0.0, -th
        sway = 0.010 * math.sin(idx * 0.9)
        rows_o.append([(x - hw + sway, y + dy, z + dz), (x + hw + sway, y + dy, z + dz)])
        rows_i.append([(x - hw + sway, y, z), (x + hw + sway, y, z)])
    add_solid_sheet(body, rows_o, rows_i, "scarf-pink", None, smooth=False)

    # Raised faceted sign-gold & bright bulb-sparkle sequins on front & top of draped scarf
    seq_spots = (
        (0.86, 0.062, -0.016, "scarf-gold"),
        (0.95, 0.058, 0.016, "scarf-sparkle"),
        (1.05, 0.055, -0.014, "scarf-gold"),
        (1.15, 0.052, 0.015, "scarf-sparkle"),
        (1.25, 0.046, -0.012, "scarf-gold"),
        (1.34, 0.040, 0.010, "scarf-sparkle"),
    )
    for sy, sz, dx, part in seq_spots:
        add_sequin_diamond(body, (x + dx, sy, sz), (0.0, 0.05, 1.0), (0.0, 1.0, 0.0), 0.014, 0.006, part, None)

    # Gold fringe tassels along both front and back hanging bottoms
    for y_end, z_end in ((0.79, 0.056), (0.86, -0.054)):
        for k in range(4):
            u = -0.78 + 1.56 * k / 3
            xf = x + u * 0.044
            _add_box_prism(body, (xf, y_end + 0.004, z_end), (xf, y_end - 0.052, z_end), 0.004, 0.003, "scarf-gold", None, (0.0, 0.0, 1.0))


def build_price_card_and_shades(body: Body, x: float) -> None:
    """Hand-written cream price card clipped to the right side of the rail with a pair of
    gold-rimmed star shades clipped cleanly onto its top edge."""
    # Wire hanger clip suspending the price card from the top rail
    _add_box_prism(body, (x, RAIL_Y + 0.018, 0.0), (x, 1.24, 0.018), 0.004, 0.004, "silver", None, (0.0, 0.0, 1.0))
    # Poster-red clip peg at top of card
    _add_box_prism(body, (x, 1.215, 0.014), (x, 1.255, 0.024), 0.014, 0.010, "card-red", None, (0.0, 0.0, 1.0))

    # Hand-written cream cardboard price card, angled slightly toward the viewer
    card_p = placed((0.0, -14.0, 0.0), (x, 1.11, 0.022))
    hw, hh, ht = 0.095, 0.115, 0.005
    c_rings = [
        [card_p((sx * hw, sy * hh, -ht)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
        [card_p((sx * hw, sy * hh, ht)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
    ]
    add_loft(body, c_rings, "card-paper", None, cap_start=True, cap_end=True, smooth=False)

    # Poster-red header bar at top of price card
    _add_box_prism(body, card_p((-hw + 0.01, hh - 0.028, ht + 0.002)), card_p((hw - 0.01, hh - 0.028, ht + 0.002)), 0.014, 0.002, "card-red", None, (0.0, 0.0, 1.0))

    # Bold hand-written ink strokes on the card (reads like hand-lettered "£5" / price scribbles!)
    strokes = (
        ((-0.055, 0.025), (-0.015, 0.025)),   # top of '£'
        ((-0.050, 0.025), (-0.050, -0.045)),  # stem of '£'
        ((-0.062, -0.010), (-0.022, -0.010)), # crossbar of '£'
        ((-0.055, -0.045), (-0.012, -0.045)), # base of '£'
        ((0.012, 0.025), (0.058, 0.025)),     # top of '5'
        ((0.012, 0.025), (0.012, -0.008)),    # left of '5'
        ((0.012, -0.008), (0.056, -0.008)),   # mid of '5'
        ((0.056, -0.008), (0.056, -0.045)),   # right of '5'
        ((0.012, -0.045), (0.056, -0.045)),   # base of '5'
        ((-0.058, -0.078), (0.058, -0.078)),  # hand-drawn underline
    )
    for (x0, y0), (x1, y1) in strokes:
        _add_box_prism(
            body,
            card_p((x0, y0, ht + 0.0025)),
            card_p((x1, y1, ht + 0.0025)),
            0.0045,
            0.002,
            "ink",
            None,
            (0.0, 0.0, 1.0),
        )

    # The exact star shades from protagonist.py clipped cleanly onto the top edge of the price card!
    ox, oy, oz = HEAD_ORIGIN
    shades_ey = oy + 0.110
    shades_ez = oz + 0.1295
    to_card = placed((0.0, -14.0, 0.0), (x, 1.195, 0.036), scale=1.08)

    def place_shades(pt: Point) -> Point:
        return to_card((pt[0], pt[1] - shades_ey, pt[2] - shades_ez))

    star_shades(body, place=place_shades, skinned=False, with_temples=False)


def main() -> None:
    args = arguments("Build the High Street second-hand clothes rail prop, object/clothes-rail.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in COLOURS.items()})
    build_frame(body)
    # Layered vintage garments along the rail: teal shirt, leather biker jacket front-and-center,
    # poster-violet cardigan, empty wire hanger, draped sequin scarf, and price card with star shades.
    build_vintage_garment(body, -0.47, yaw_deg=72.0, colour="vintage-teal", trim="vintage-brick", length=0.52)
    build_leather_jacket_on_rail(body, -0.23, yaw_deg=12.0)
    build_vintage_garment(body, 0.04, yaw_deg=-72.0, colour="vintage-violet", trim="vintage-brick", length=0.48)
    _hanger_on_bar(body, 0.14, yaw_deg=-72.0, half_w=0.135)
    build_draped_scarf(body, 0.27)
    build_price_card_and_shades(body, 0.45)

    obj = body.finish("clothes-rail")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 1.52)


if __name__ == "__main__":
    main()
