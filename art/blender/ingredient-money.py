"""Twenty Punds banknote stack prop, object/ingredient-money (items.json: ingredient-money): a
crisp folded stack of Punland 20-Pund banknotes in muted sage-teal and cream paper (STYLE.md
palette), with layered bill edges on the open end, a rounded U-fold crease on the left, an
ornamental oval seal, bold Bebas Neue gold numeral 20, and a neat paper currency band with
crimson accent stripes, plus `anchor_grip`.

    blender -b --factory-startup --python art/blender/ingredient-money.py -- \\
        --out frontend/public/models/objects/ingredient-money.glb \\
        [--previews docs/screenshots/blender/ingredient-money]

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

# STYLE.md indie-dusk palette — muted sage-teal & cream Punland currency with sign-gold 20.
COLOURS = {
    "paper": "#EBE2CE",      # Crisp warm cream banknote margin paper
    "paper-edge": "#CFC4AC", # Stacked inner banknote page edges
    "sage": "#5FA39A",       # STYLE.md Spray teal: muted sage-teal engraved note frame
    "sage-deep": "#3F726C",  # Deeper engraved sage-teal seal border & shadow
    "sage-pale": "#C8D9D2",  # Soft sage-tinted inner bill watermark ground
    "gold": "#E3C58A",       # STYLE.md Sign gold: bold numeral 20 & seal medallion ring
    "gold-deep": "#C99A54",  # STYLE.md Lamp amber: embossed crown/emblem & corner pips
    "band": "#E8D4A8",       # Warm cream-buff paper currency wrapper band
    "band-stripe": "#C8483B",# STYLE.md Poster red: neat currency band edge stripes
    "ink": "#2A1C1A",        # STYLE.md Ink: crisp engraved note lines & band print
}

#: Folded stack dimensions (metres), upright on y = 0, facing +Z so the face reads in the bag.
W = 0.132   # 13.2 cm wide (folded bill length)
H = 0.084   # 8.4 cm tall (banknote height)
T = 0.022   # 2.2 cm thick folded wad
HW = W * 0.5
HT = T * 0.5


def add_oval(
    body: Body,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    z0: float,
    z1: float,
    part: str,
    sides: int = 12,
) -> None:
    pts = [(cx + rx * math.cos(2 * math.pi * k / sides), cy + ry * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    flat(body, pts, z0, z1, part)


def add_banknote_face(body: Body, sign: float) -> None:
    """Engraved Punland 20-Pund banknote face on front (+1) or back (-1)."""
    z_base = sign * HT
    step = sign * 0.0005

    def zpair(level: int) -> tuple[float, float]:
        a = z_base + step * (level - 1)
        b = z_base + step * level
        return (a, b) if a < b else (b, a)

    # Outer sage-teal engraved frame inside the cream paper margin
    z0, z1 = zpair(1)
    frame_pts = [(x, y + H * 0.5) for x, y in rounded_rect(HW - 0.006, H * 0.5 - 0.006, 0.004, segs=1)]
    flat(body, frame_pts, z0, z1, "sage")

    # Inner pale sage-cream banknote field with chamfered corners
    z0, z1 = zpair(2)
    inner_pts = [(x, y + H * 0.5) for x, y in rounded_rect(HW - 0.0115, H * 0.5 - 0.0115, 0.005, segs=1)]
    flat(body, inner_pts, z0, z1, "sage-pale")

    # Four subtle corner gold denomination diamond pips
    z0, z1 = zpair(3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * (HW - 0.016), H * 0.5 + sy * (H * 0.5 - 0.016)
            pip = [(px, py + 0.005), (px + 0.006, py), (px, py - 0.005), (px - 0.006, py)]
            flat(body, pip, z0, z1, "gold-deep")

    # Left half: ornamental oval Punland seal medallion (shifted clear of the center currency band)
    seal_x = -0.036 * sign
    seal_y = H * 0.5
    add_oval(body, seal_x, seal_y, 0.0185, 0.0245, *zpair(3), "sage-deep", sides=12)
    add_oval(body, seal_x, seal_y, 0.0155, 0.0210, *zpair(4), "gold", sides=12)
    add_oval(body, seal_x, seal_y, 0.0122, 0.0172, *zpair(5), "paper", sides=12)
    # Stylized Punland musical crown / diamond crest inside the oval seal
    crest = [
        (seal_x - 0.007, seal_y - 0.006),
        (seal_x + 0.007, seal_y - 0.006),
        (seal_x + 0.009, seal_y + 0.005),
        (seal_x + 0.004, seal_y + 0.001),
        (seal_x, seal_y + 0.009),
        (seal_x - 0.004, seal_y + 0.001),
        (seal_x - 0.009, seal_y + 0.005),
    ]
    flat(body, crest, *zpair(6), "gold-deep")

    # Right half: deep sage cartouche backing + bold gold Bebas Neue "20" + engraved rule lines
    num_x = 0.036 * sign
    num_y = H * 0.5 + 0.005
    cartouche = [(x + num_x, y + num_y) for x, y in rounded_rect(0.0185, 0.0185, 0.004, segs=1)]
    flat(body, cartouche, *zpair(3), "sage-deep")

    # Engraved "PUNDS" rule bars beneath the 20 cartouche
    flat(body, [(num_x - 0.015, 0.019), (num_x + 0.015, 0.019), (num_x + 0.015, 0.0218), (num_x - 0.015, 0.0218)], *zpair(3), "sage-deep")
    flat(body, [(num_x - 0.011, 0.0145), (num_x + 0.011, 0.0145), (num_x + 0.011, 0.0168), (num_x - 0.011, 0.0168)], *zpair(3), "ink")

    # Crisp gold Bebas Neue numeral "20" on both front (+Z) and back (-Z)!
    z_text = z_base + sign * 0.0022
    rot = (0.0, 0.0 if sign > 0 else 180.0, 0.0)
    lettering(
        body,
        "20",
        "gold",
        0.027,
        place=placed(rot, (num_x, num_y, z_text)),
        spacing=1.06,
        depth=0.0,
    )


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # 1. Core folded banknote stack with rounded U-fold spine on left (-X) and layered open
    #    note edges on right (+X), top, and bottom!
    # Main crisp outer note block
    block(body, (-HW + 0.008, 0.0, -HT), (HW - 0.002, H, HT), "paper", chamfer=0.0014)

    # Smoothly faceted rounded U-fold spine along the left edge (-X)
    fold_angles = [math.radians(90 + 180 * k / 8) for k in range(9)]
    fold_pts = []
    for y in (0.0005, H - 0.0005):
        for a in fold_angles:
            fold_pts.append((-HW + 0.009 + HT * math.cos(a), y, HT * math.sin(a)))
    body.hull(fold_pts, "paper")
    # Sage-teal printed fold accent wrapping cleanly around the U-fold spine
    fold_sage = []
    for y in (0.007, H - 0.007):
        for a in fold_angles:
            fold_sage.append((-HW + 0.0086 + (HT + 0.0005) * math.cos(a), y, (HT + 0.0005) * math.sin(a)))
    body.hull(fold_sage, "sage")

    # Layered crisp individual note edges along the open right end (+X) & top/bottom edges
    num_sheets = 6
    for i in range(num_sheets):
        frac = -1.0 + 2.0 * (i + 0.5) / num_sheets
        zc = frac * (HT - 0.0025)
        # Alternate cream and subtle sage-tinted bill edges sticking out very slightly!
        protrude = 0.0022 if i % 2 == 0 else 0.0008
        part = "paper" if i % 2 == 0 else "paper-edge"
        block(body, (HW - 0.004, 0.001, zc - 0.0012), (HW + protrude, H - 0.001, zc + 0.0012), part, chamfer=0.0003)
        # Subtle sheet edge lines across the top (+Y) of the folded stack
        block(body, (-HW + 0.010, H - 0.0008, zc - 0.0005), (HW - 0.002, H + 0.0005, zc + 0.0005), "paper-edge", chamfer=0.0001)

    # 2. Front & back Punland "20" banknote engraving
    add_banknote_face(body, +1.0)
    add_banknote_face(body, -1.0)

    # 3. Neat paper currency band wrapping snugly around the center of the folded stack!
    bw = 0.0145  # 2.9 cm wide wrapper band
    bt = HT + 0.0028
    bh = H + 0.0022
    block(body, (-bw, -0.0012, -bt), (bw, bh, bt), "band", chamfer=0.0010)

    # Crisp poster-red border stripes along both vertical edges of the currency band
    for sx in (-1, 1):
        bx0 = sx * (bw - 0.0030) - 0.0012
        bx1 = sx * (bw - 0.0030) + 0.0012
        block(body, (bx0, -0.0016, -bt - 0.0004), (bx1, bh + 0.0004, bt + 0.0004), "band-stripe", chamfer=0.0002)

    # Neat gold bank-strap emblem & ink rule on the front & back of the currency band
    for sign in (+1.0, -1.0):
        za = sign * (bt + 0.0001)
        zb = sign * (bt + 0.0008)
        z0, z1 = (za, zb) if za < zb else (zb, za)
        flat(body, [(-0.008, H * 0.5 - 0.010), (0.008, H * 0.5 - 0.010), (0.008, H * 0.5 + 0.010), (-0.008, H * 0.5 + 0.010)], z0, z1, "gold-deep")
        flat(body, [(-0.005, H * 0.5 - 0.002), (0.005, H * 0.5 - 0.002), (0.005, H * 0.5 + 0.002), (-0.005, H * 0.5 + 0.002)], z0, z1 + sign * 0.0003 if sign > 0 else z1, "ink")

    return body


def main() -> None:
    args = arguments("Build the folded stack of Twenty Punds prop (object/ingredient-money).")
    empty_scene()
    obj = build().finish("ingredient-money")
    shift = rest(obj)
    # Grip right at the currency band in the middle of the folded wad!
    grip = gltf(blender((0.0, H * 0.5, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"ingredient-money: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.16, held=True)


if __name__ == "__main__":
    main()
