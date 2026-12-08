"""Sequin scarf, object/sequin-scarf (#613): the glittery dusk-pink and sign-gold sequin scarf
Paws wears as `worn_sequin-scarf` (art/blender/protagonist.py `sequin_scarf`), neatly coiled
into a resting display loop with both fringed, sequined ends cascading forward onto y = 0.
Same materials, colours, faceted sequins and fringe as the worn scarf. <= 2,000 tris, origin
at the middle of its resting base (y = 0), glTF axes (+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/sequin-scarf.py -- \\
        --out frontend/public/models/objects/sequin-scarf.glb \\
        [--previews docs/screenshots/blender/sequin-scarf]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import rest
from protagonist import (
    SEQUIN_SCARF,
    _add_box_prism,
    add_curved_tube,
    add_sequin_diamond,
    add_solid_sheet,
)


def build_folded_scarf(body: Body) -> None:
    """Builds the coiled, resting sequin scarf from the same shapes and materials as the worn one."""
    # 1. Lush coiled neck loop tilted gently toward the viewer so both front & 3/4 read rich
    #    Start/end at the back (ang = pi) and overlap one segment so the front is seamless.
    n_segs = 14
    loop_pts: list[Point] = []
    loop_rads: list[tuple[float, float]] = []
    for i in range(n_segs + 2):
        ang = math.pi + 2 * math.pi * (i % n_segs) / n_segs
        ca, sa = math.cos(ang), math.sin(ang)
        x = 0.095 * sa
        z = -0.025 + 0.078 * ca
        y = 0.054 - 0.020 * ca + 0.010 * (1.0 - abs(sa))
        loop_pts.append((x, y, z))
        loop_rads.append((0.026, 0.018))
    add_curved_tube(
        body,
        loop_pts,
        loop_rads,
        "scarf-pink",
        None,
        sides=5,
        cap_start=False,
        cap_end=False,
        smooth=False,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Faceted gold & bright-sparkle sequins studded along the coiled loop
    for idx, deg in enumerate((-120.0, -75.0, -35.0, 0.0, 35.0, 75.0, 120.0)):
        ang = math.radians(deg)
        ca, sa = math.cos(ang), math.sin(ang)
        x = 0.098 * sa
        z = -0.025 + 0.082 * ca
        y = 0.054 - 0.020 * ca + 0.010 * (1.0 - abs(sa)) + 0.018
        part = "scarf-sparkle" if idx % 3 == 0 else "scarf-gold"
        add_sequin_diamond(body, (x, y, z), (0.3 * sa, 0.9, 0.3 * ca), (0.0, 0.0, -1.0), 0.013, 0.006, part, None)

    # 2. Both cascading front ends draping out from the coil onto the resting surface (+Z)
    tail_specs = (
        # (side, x_start, x_end, z_end, y_lift)
        (1, 0.036, 0.056, 0.175, 0.0),
        (-1, -0.034, -0.058, 0.195, 0.004),
    )
    for side, x0, x1, z_end, y_bump in tail_specs:
        rows_o: list[list[Point]] = []
        rows_i: list[list[Point]] = []
        n_rows = 6
        z_start = 0.032
        for r in range(n_rows):
            t = r / (n_rows - 1)
            xc = x0 + (x1 - x0) * t + side * 0.008 * math.sin(t * math.pi)
            zc = z_start + (z_end - z_start) * t
            # Smoothly arch out of the loop and settle onto the resting plane
            yc = 0.044 * ((1.0 - t) ** 1.6) + 0.010 + y_bump * (1.0 - t)
            hw = 0.032 + 0.006 * t
            th = 0.008
            ro, ri = [], []
            for u in (-1.0, 0.0, 1.0):
                bulge = 0.004 * (1.0 - u * u)
                ro.append((xc + u * hw, yc + bulge, zc))
                ri.append((xc + u * hw, yc + bulge - th, zc))
            rows_o.append(ro)
            rows_i.append(ri)
        add_solid_sheet(body, rows_o, rows_i, "scarf-pink", None, smooth=False)

        # Raised faceted diamond sequins down the top face of each cascading tail
        for r_idx in range(1, n_rows):
            t = (r_idx - 0.45) / (n_rows - 1)
            xc = x0 + (x1 - x0) * t + side * 0.008 * math.sin(t * math.pi)
            zc = z_start + (z_end - z_start) * t
            yc = 0.044 * ((1.0 - t) ** 1.6) + 0.0145 + y_bump * (1.0 - t)
            x_off = 0.012 if (r_idx + (1 if side > 0 else 0)) % 2 == 0 else -0.012
            part = "scarf-sparkle" if (r_idx + (1 if side > 0 else 0)) % 3 == 0 else "scarf-gold"
            add_sequin_diamond(body, (xc + x_off, yc, zc), (0.0, 0.94, 0.34), (0.0, 0.0, -1.0), 0.011, 0.005, part, None)

        # Gold fringe tassels extending forward off the end of each tail
        for k in range(4):
            u = -0.82 + 1.64 * k / 3
            xf = x1 + u * 0.036
            _add_box_prism(
                body,
                (xf, 0.007, z_end - 0.002),
                (xf + side * 0.003, 0.005, z_end + 0.036),
                0.0032,
                0.0028,
                "scarf-gold",
                None,
                (0.0, 1.0, 0.0),
            )


def main() -> None:
    args = arguments("Build the sequin scarf bag object, object/sequin-scarf.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in SEQUIN_SCARF.items()})
    build_folded_scarf(body)
    obj = body.finish("sequin-scarf")
    rest(obj)
    anchor("anchor_grip", (0.0, 0.045, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.34)


if __name__ == "__main__":
    main()
