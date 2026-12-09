"""An Online world tab, object/online-tab (#729): an app tab icon set into the floor of the Online
world that the cat steps on to go to another page (the feed, trending, the inbox, the band page),
in the family of lib/online.py's tab exits. A low dark-chrome bezel sunk flush with the floor,
a pool of screen glow spilling round it, a glowing Spray-teal rim, and in its middle a raised app
icon: a rounded teal tile with a cream browser-tab glyph (a page with its tab and three lines)
and a bold cream arrow pointing on to the next page, a red notification dot on its corner, and
three page dots in front, the middle one lit. Bright against the online world's light screen
(#677). About 0.9 m by 0.66 m and 0.1 m high; a set prop, so no `anchor_grip`.

    blender -b --factory-startup --python art/blender/online-tab.py -- \\
        --out frontend/public/models/objects/online-tab.glb \\
        [--previews docs/screenshots/blender/online-tab]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.kit import flat, prism, rounded_rect
from lib.palette import material
from lib.props import lathe, rest

# lib/online.py's palette (STYLE.md tokens).
COLOURS = {
    "spill": "#64B5AB",  # online.py screen-glow: the glow pooling on the floor
    "bezel": "#3A3C46",  # online.py chrome-light: the bezel
    "well": "#1C1D22",  # online.py chrome-dark: the dark screen the icon sits in
    "rim": "#64B5AB",  # online.py screen-glow: the lit rim
    "tile": "#5FA39A",  # online.py teal: the app icon
    "tile-edge": "#3E6F69",  # online.py teal-dark: the icon's bevelled sides
    "glyph": "#E8E4DC",  # online.py cream: the page and the arrow
    "glyph-line": "#3E6F69",  # online.py teal-dark: the page's lines
    "dot": "#C8483B",  # online.py red: the notification dot
    "page-dot": "#8E8B98",  # online.py slate: the unlit page dots
    "lit-dot": "#FFE3A0",  # online.py bulbs: the lit page dot
}


def lay(y: float):
    """Lays an (x, y) outline drawn as seen from above flat at height `y`: x to the right, the
    outline's y towards the back, its z up."""
    return lambda p: (p[0], y + p[2], -p[1])


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # The glow pooling on the floor round it, the bezel, its dark well and the lit rim.
    prism(body, rounded_rect(0.46, 0.34, 0.12, 3), 0.0, 0.006, "spill", place=lay(0.0))
    prism(body, rounded_rect(0.42, 0.30, 0.09, 3), 0.0, 0.045, "bezel", place=lay(0.0), bevel=0.012)
    prism(body, rounded_rect(0.385, 0.265, 0.075, 3), 0.0, 0.008, "rim", place=lay(0.042), bevel=0.003)
    prism(body, rounded_rect(0.36, 0.24, 0.065, 3), 0.0, 0.008, "well", place=lay(0.046))
    # The app icon: a raised rounded teal tile with bevelled sides.
    top = 0.054
    prism(body, rounded_rect(0.20, 0.17, 0.06, 3), 0.0, 0.030, "tile-edge", place=lay(top), bevel=0.010)
    prism(body, rounded_rect(0.185, 0.155, 0.052, 3), 0.0, 0.006, "tile", place=lay(top + 0.026))
    face = top + 0.032
    # The glyph: a page with its tab on top left, and three lines on it.
    flat(body, [(-0.150, -0.105), (-0.020, -0.105), (-0.020, 0.075), (-0.075, 0.075), (-0.085, 0.100),
                (-0.140, 0.100), (-0.150, 0.075)], 0.0, 0.006, "glyph", place=lay(face))
    for k, (x1) in enumerate((-0.040, -0.055, -0.045)):
        y = 0.040 - 0.045 * k
        prism(body, [(-0.130, y - 0.008), (x1, y - 0.008), (x1, y + 0.008), (-0.130, y + 0.008)], 0.0, 0.003,
              "glyph-line", place=lay(face + 0.006))
    # The arrow on to the next page, pointing right.
    flat(body, [(0.010, -0.022), (0.070, -0.022), (0.070, -0.065), (0.150, 0.0), (0.070, 0.065),
                (0.070, 0.022), (0.010, 0.022)], 0.0, 0.010, "glyph", place=lay(face))
    # The red notification dot on the tile's back right corner, with a cream ring.
    lathe(body, [(0.0, 0.0), (0.0, 0.042), (0.016, 0.042), (0.020, 0.036), (0.020, 0.0)], "glyph",
          place=lambda p: (p[0] + 0.180, p[1] + face - 0.004, p[2] - 0.150), sides=10)
    lathe(body, [(0.0, 0.0), (0.0, 0.034), (0.022, 0.034), (0.025, 0.028), (0.025, 0.0)], "dot",
          place=lambda p: (p[0] + 0.180, p[1] + face - 0.004, p[2] - 0.150), sides=10)
    # Three page dots in front of the icon, the middle one lit.
    for k, x in enumerate((-0.05, 0.0, 0.05)):
        part = "lit-dot" if k == 1 else "page-dot"
        lathe(body, [(0.0, 0.0), (0.0, 0.016), (0.012, 0.016), (0.016, 0.012), (0.016, 0.0)], part,
              place=lambda p, x=x: (p[0] + x, p[1] + 0.046, p[2] + 0.205), sides=8)
    return body


def main() -> None:
    args = arguments("Build the Online world's floor tab (object/online-tab).")
    empty_scene()
    obj = build().finish("online-tab")
    rest(obj)
    print(f"online-tab: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.build import blender
        from lib.preview import camera, object_previews, render

        folder = os.path.abspath(args.previews)
        object_previews(obj, folder, 0.95, "feed")
        # It lies on the floor, so also from above and in front, as the player walks up to it.
        centre = blender((0.0, 0.04, 0.0))
        above = camera("above", centre + blender((-1.2, 3.2, 4.0)), centre, ortho=1.05)
        render(os.path.join(folder, "above.png"), above)


if __name__ == "__main__":
    main()
