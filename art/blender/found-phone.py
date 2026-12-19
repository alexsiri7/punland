"""The lost smartphone, object/found-phone (items.json: found-phone): a faceted dusk-slate
smartphone with a rounded bevelled body, side power and volume buttons, a rear camera module bump
with twin lenses and amber LED flash, a glowing dusk-teal and warm-amber lock-screen panel, a
cream home pill, and a crisp diagonal screen crack detail, plus `anchor_grip`.

    blender -b --factory-startup --python art/blender/found-phone.py -- \\
        --out frontend/public/models/objects/found-phone.glb \\
        [--previews docs/screenshots/blender/found-phone]

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, lettering, prism, rounded_rect
from lib.palette import material
from lib.props import placed, rest

# STYLE.md indie-dusk palette. `screen-glow` and `lamp-amber` are in GLOW_MATERIALS in both
# frontend/src/presentation/three3d/look.ts and art/blender/lib/preview.py.
COLOURS = {
    "chassis": "#2E3A52",       # STYLE.md Dusk blue: faceted dusk-slate smartphone body
    "chassis-trim": "#5E5A62",  # STYLE.md Pavement: chamfered metallic mid-frame band & lens rings
    "bezel": "#1C1D22",         # STYLE.md UI ground: front screen bezel, earpiece & camera glass
    "camera-bump": "#26272E",   # STYLE.md Slot: raised rear camera island
    "screen-glow": "#5FA39A",   # STYLE.md Spray teal (glowing): dusk-teal lock-screen wallpaper
    "screen-dusk": "#3D7370",   # Deeper teal dusk horizon silhouette on lock screen
    "lamp-amber": "#E8B566",    # STYLE.md Window glow (glowing): warm lock-screen notification card
    "bulb": "#FFE3A0",          # STYLE.md String-light bulb (glowing): lock clock bars & rear flash
    "pill": "#E8E4DC",          # STYLE.md UI text: home pill bar & subtle crack highlight
    "crack": "#1C1D22",         # Crisp jagged screen fracture line
    "lens-glint": "#8CB8B4",    # Soft teal glint inside rear camera lenses
    "emblem": "#4A4A5E",        # STYLE.md Skyline: subtle embossed back mark
}

#: Smartphone dimensions (metres): portrait slab standing upright on y = 0, facing +Z.
HW = 0.041   # 8.2 cm wide
HH = 0.082   # 16.4 cm tall
HT = 0.0056  # 1.12 cm thick
CY = HH


def add_segment(
    body: Body,
    a: tuple[float, float],
    b: tuple[float, float],
    width: float,
    z0: float,
    z1: float,
    part: str,
) -> None:
    """Thin flat strip between 2D screen points `a` and `b` in XY, extruded `z0..z1`."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return
    nx, ny = -dy / length * (width * 0.5), dx / length * (width * 0.5)
    pts = [
        (a[0] + nx, a[1] + ny),
        (b[0] + nx, b[1] + ny),
        (b[0] - nx, b[1] - ny),
        (a[0] - nx, a[1] - ny),
    ]
    flat(body, pts, z0, z1, part)


def add_circle(
    body: Body,
    cx: float,
    cy: float,
    r: float,
    z0: float,
    z1: float,
    part: str,
    sides: int = 10,
    bevel: float = 0.0,
) -> None:
    pts = [(cx + r * math.cos(2 * math.pi * k / sides), cy + r * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    if bevel > 0.0:
        prism(body, pts, z0, z1, part, bevel=bevel)
    else:
        flat(body, pts, z0, z1, part)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # 1. Rounded bevelled dusk-slate body & metallic mid-frame trim
    body_outline = [(x, y + CY) for x, y in rounded_rect(HW, HH, 0.011, segs=3)]
    prism(body, body_outline, -HT, HT, "chassis", bevel=0.0022)

    trim_outline = [(x, y + CY) for x, y in rounded_rect(HW + 0.0007, HH + 0.0005, 0.0112, segs=3)]
    prism(body, trim_outline, -0.0022, 0.0022, "chassis-trim", bevel=0.0007)

    # Side buttons: right power button, left dual volume buttons, bottom charging port
    block(body, (HW - 0.0005, CY + 0.012, -0.0018), (HW + 0.0032, CY + 0.032, 0.0018), "chassis-trim", chamfer=0.0007)
    block(body, (-HW - 0.0030, CY + 0.022, -0.0017), (-HW + 0.0005, CY + 0.038, 0.0017), "chassis-trim", chamfer=0.0006)
    block(body, (-HW - 0.0030, CY + 0.002, -0.0017), (-HW + 0.0005, CY + 0.017, 0.0017), "chassis-trim", chamfer=0.0006)
    block(body, (-0.007, -0.0003, -0.0016), (0.007, 0.0014, 0.0016), "bezel", chamfer=0.0004)

    # 2. Front dark bezel & recessed glowing dusk-teal lock screen (+Z)
    bezel_outline = [(x, y + CY) for x, y in rounded_rect(HW - 0.0030, HH - 0.0030, 0.0085, segs=2)]
    flat(body, bezel_outline, HT - 0.0004, HT + 0.0006, "bezel")

    sw, sh = HW - 0.0056, HH - 0.0082
    screen_outline = [(x, y + CY) for x, y in rounded_rect(sw, sh, 0.0055, segs=2)]
    flat(body, screen_outline, HT + 0.0005, HT + 0.0011, "screen-glow")

    # Subtle dusk skyline / layered hill band along lower half of the glowing wallpaper
    dusk_band = [
        (-sw + 0.0012, CY - sh + 0.003),
        (sw - 0.0012, CY - sh + 0.003),
        (sw - 0.0012, CY - 0.018),
        (0.016, CY - 0.010),
        (-0.006, CY - 0.024),
        (-0.024, CY - 0.014),
        (-sw + 0.0012, CY - 0.020),
    ]
    flat(body, dusk_band, HT + 0.0010, HT + 0.0014, "screen-dusk")

    # Earpiece speaker pill & selfie lens dot in top bezel
    ear_outline = [(x, y + CY + HH - 0.0056) for x, y in rounded_rect(0.0085, 0.0011, 0.0010, segs=1)]
    flat(body, ear_outline, HT + 0.0005, HT + 0.0010, "chassis-trim")
    add_circle(body, 0.014, CY + HH - 0.0056, 0.0016, HT + 0.0005, HT + 0.0010, "lens-glint", sides=6)

    # Glowing amber lock-screen clock digits + padlock motif at top of screen
    # Tiny padlock icon
    block(body, (-0.0032, CY + 0.056, HT + 0.0010), (0.0032, CY + 0.061, HT + 0.0017), "bulb", chamfer=0.0003)
    # Crisp Bebas Neue lock-screen clock ("9:42") in warm bulb gold
    lettering(
        body,
        "9:42",
        "bulb",
        0.017,
        place=placed(move=(0.0, CY + 0.042, HT + 0.0014)),
        spacing=1.08,
        depth=0.0,
    )

    # Warm glowing amber missed-call / message notification pill on lock screen
    notif = [(x, y + CY + 0.008) for x, y in rounded_rect(0.027, 0.010, 0.0030, segs=2)]
    flat(body, notif, HT + 0.0011, HT + 0.0018, "lamp-amber")
    # Small cream header & text lines inside the amber notification card
    flat(body, [(-0.021, CY + 0.010), (0.006, CY + 0.010), (0.006, CY + 0.013), (-0.021, CY + 0.013)], HT + 0.0017, HT + 0.0021, "bezel")
    flat(body, [(-0.021, CY + 0.003), (0.018, CY + 0.003), (0.018, CY + 0.006), (-0.021, CY + 0.006)], HT + 0.0017, HT + 0.0021, "bezel")

    # Second subtle smaller notification card below
    notif2 = [(x, y + CY - 0.018) for x, y in rounded_rect(0.027, 0.0085, 0.0028, segs=2)]
    flat(body, notif2, HT + 0.0011, HT + 0.0018, "lamp-amber")
    flat(body, [(-0.021, CY - 0.019), (0.014, CY - 0.019), (0.014, CY - 0.016), (-0.021, CY - 0.016)], HT + 0.0017, HT + 0.0021, "bezel")

    # Crisp cream home pill bar at bottom of screen
    pill = [(x, y + CY - sh + 0.0065) for x, y in rounded_rect(0.014, 0.0018, 0.0016, segs=1)]
    flat(body, pill, HT + 0.0014, HT + 0.0021, "pill")

    # 3. Subtle jagged diagonal screen crack with crisp specular edge & delicate hairline forks
    main_crack = [
        (0.031, CY + 0.066),
        (0.019, CY + 0.050),
        (0.014, CY + 0.036),
        (0.001, CY + 0.022),
        (-0.015, CY + 0.008),
        (-0.021, CY - 0.009),
        (-0.032, CY - 0.023),
    ]
    branches = [
        [(0.019, CY + 0.050), (0.031, CY + 0.043)],
        [(0.014, CY + 0.036), (-0.002, CY + 0.041)],
        [(-0.015, CY + 0.008), (0.004, CY - 0.003)],
        [(-0.021, CY - 0.009), (-0.032, CY - 0.002)],
    ]
    z_crack0, z_crack1 = HT + 0.0020, HT + 0.0025
    for p0, p1 in zip(main_crack, main_crack[1:]):
        # Pale fracture catchlight tucked right beside the dark crack
        add_segment(body, (p0[0] + 0.0008, p0[1] - 0.0006), (p1[0] + 0.0008, p1[1] - 0.0006), 0.0008, z_crack0 - 0.0001, z_crack1 - 0.0001, "pill")
        add_segment(body, p0, p1, 0.0011, z_crack0, z_crack1, "crack")
    for br in branches:
        add_segment(body, (br[0][0] + 0.0006, br[0][1] - 0.0004), (br[1][0] + 0.0006, br[1][1] - 0.0004), 0.0006, z_crack0 - 0.0001, z_crack1 - 0.0001, "pill")
        add_segment(body, br[0], br[1], 0.0008, z_crack0, z_crack1, "crack")

    # 4. Rear camera module bump (-Z, top-right from back view / top-left from front)
    cam_cx, cam_cy = 0.016, CY + 0.050
    cam_island = [(x + cam_cx, y + cam_cy) for x, y in rounded_rect(0.017, 0.022, 0.0055, segs=2)]
    prism(body, cam_island, -HT - 0.0036, -HT + 0.0004, "camera-bump", bevel=0.0012)

    # Twin bevelled circular camera lenses stacked vertically inside the bump
    for ly in (cam_cy + 0.0095, cam_cy - 0.0095):
        lx = cam_cx + 0.0045
        add_circle(body, lx, ly, 0.0076, -HT - 0.0052, -HT - 0.0030, "chassis-trim", sides=10, bevel=0.0007)
        add_circle(body, lx, ly, 0.0056, -HT - 0.0056, -HT - 0.0048, "bezel", sides=10)
        add_circle(body, lx - 0.0016, ly + 0.0016, 0.0018, -HT - 0.0059, -HT - 0.0054, "lens-glint", sides=6)

    # Warm amber LED flash & mic dot beside the lenses
    add_circle(body, cam_cx - 0.0085, cam_cy + 0.006, 0.0030, -HT - 0.0044, -HT - 0.0034, "bulb", sides=8)
    add_circle(body, cam_cx - 0.0085, cam_cy - 0.006, 0.0016, -HT - 0.0042, -HT - 0.0034, "bezel", sides=6)

    # Subtle embossed geometric music-note / diamond badge in middle of rear panel
    badge = [(0.0, CY + 0.010), (0.008, CY), (0.0, CY - 0.010), (-0.008, CY)]
    flat(body, badge, -HT - 0.0006, -HT + 0.0002, "emblem")

    return body


def main() -> None:
    args = arguments("Build the lost smartphone prop (object/found-phone).")
    empty_scene()
    obj = build().finish("found-phone")
    shift = rest(obj)
    grip = gltf(blender((0.0, 0.072, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"found-phone: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.20, held=True)


if __name__ == "__main__":
    main()
