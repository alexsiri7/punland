"""Photo-booth snapshot of Felix Purrlitzer, object/booth-photo (items.json: booth-photo): a
crisp glossy cream-bordered photo-booth snapshot showing an adorable flat-shaded geometric
portrait of Paws the ginger cat wearing oversized thick black SuperMeow reporter glasses
against a pleated dusk-blue photo-booth curtain, plus `anchor_grip`.

    blender -b --factory-startup --python art/blender/booth-photo.py -- \\
        --out frontend/public/models/objects/booth-photo.glb \\
        [--previews docs/screenshots/blender/booth-photo]

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, prism, rounded_rect
from lib.palette import material
from lib.props import rest

# STYLE.md indie-dusk + protagonist (board 2) canonical colours.
COLOURS = {
    "border": "#F0EAE0",       # Crisp glossy cream photo-booth snapshot border
    "paper-back": "#DDD5C6",   # Warm off-white reverse photo paper
    "watermark": "#C7BEAC",    # Faint reverse photo-paper print stripes
    "curtain": "#2E3A52",      # STYLE.md Dusk blue: photo-booth curtain base
    "curtain-dark": "#222B3E", # Deep curtain pleat shadows
    "curtain-lit": "#3D4D6B",  # Lit curtain pleat ridges
    "rod": "#C99A54",          # STYLE.md Lamp amber: brass curtain rod peek
    "hoodie": "#4F6A8A",       # STYLE.md Protagonist hoodie base
    "hoodie-shade": "#3E5572", # STYLE.md Protagonist hoodie shade / collar fold
    "drawstring": "#E2DDD2",   # STYLE.md High-tops cream: hoodie drawstrings
    "fur": "#D88A4A",          # STYLE.md Protagonist ginger fur
    "fur-shade": "#B86A34",    # STYLE.md Protagonist fur shade: tabby forehead stripes
    "ear-in": "#C97E74",       # Warm dusty-rose inner ears
    "muzzle": "#EBC9A4",       # STYLE.md Protagonist muzzle cream
    "ink": "#2A1C1A",          # STYLE.md Ink: nose, smile, whiskers, pupils
    "frames": "#1E2028",       # Oversized thick black SuperMeow reporter glasses
    "rivet": "#D8D2C6",        # Silver Clark-Kent horn-rim brow rivets
    "lens": "#A6C4D4",         # Subtle cool tinted glass inside the frames
    "eye-white": "#F6F2EA",    # Bright expressive cat eyes behind glasses
    "glint": "#FFFFFF",        # Crisp diagonal glass reflection & eye shine
    "stamp": "#8E8B98",        # STYLE.md Label text: tiny photo-booth bottom corner mark
}

#: Polaroid / photo-booth snapshot envelope (metres), upright on y = 0, facing +Z.
HW = 0.066   # 13.2 cm wide
H = 0.160    # 16.0 cm tall
HT = 0.0022  # 4.4 mm bevelled card thickness

#: Inner portrait window bounds inside the glossy cream border.
WIN_X0, WIN_X1 = -0.056, 0.056
WIN_Y0, WIN_Y1 = 0.032, 0.148


def add_segment(
    body: Body,
    a: tuple[float, float],
    b: tuple[float, float],
    width: float,
    z0: float,
    z1: float,
    part: str,
) -> None:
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


def add_mirror(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return list(reversed([(-x, y) for x, y in pts]))


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # 1. Crisp bevelled glossy cream photo card
    card_outline = [(x, y + H * 0.5) for x, y in rounded_rect(HW, H * 0.5, 0.004, segs=2)]
    prism(body, card_outline, -HT, HT, "border", bevel=0.0009)

    # Subtle reverse photo-paper surface & diagonal watermark stripes (-Z)
    flat(body, [(-HW + 0.003, 0.003), (HW - 0.003, 0.003), (HW - 0.003, H - 0.003), (-HW + 0.003, H - 0.003)], -HT - 0.0003, -HT + 0.0001, "paper-back")
    for wy in (0.034, 0.068, 0.102, 0.132):
        flat(body, [(-0.044, wy), (0.044, wy), (0.044, wy + 0.004), (-0.044, wy + 0.004)], -HT - 0.0006, -HT - 0.0002, "watermark")

    # Small subtle photo-booth print corner stamp bars on the wide bottom cream margin
    flat(body, [(-0.052, 0.014), (-0.022, 0.014), (-0.022, 0.0175), (-0.052, 0.0175)], HT, HT + 0.0004, "stamp")
    flat(body, [(0.034, 0.014), (0.052, 0.014), (0.052, 0.0175), (0.034, 0.0175)], HT, HT + 0.0004, "stamp")

    # 2. Dusk-blue photo-booth curtain backdrop inside the photo window
    z = HT + 0.0003
    flat(body, [(WIN_X0, WIN_Y0), (WIN_X1, WIN_Y0), (WIN_X1, WIN_Y1), (WIN_X0, WIN_Y1)], HT - 0.0001, z, "curtain")

    # Faceted vertical curtain pleats (alternating shadow & lit bands)
    for px in (-0.050, -0.026, -0.002, 0.022, 0.044):
        flat(body, [(px, WIN_Y0), (px + 0.009, WIN_Y0), (px + 0.009, WIN_Y1 - 0.005), (px, WIN_Y1 - 0.005)], z, z + 0.0003, "curtain-dark")
    for px in (-0.038, -0.014, 0.010, 0.034):
        flat(body, [(px, WIN_Y0), (px + 0.008, WIN_Y0), (px + 0.008, WIN_Y1 - 0.005), (px, WIN_Y1 - 0.005)], z, z + 0.0003, "curtain-lit")
    # Slim brass curtain rod along the very top of the booth window
    flat(body, [(WIN_X0, WIN_Y1 - 0.005), (WIN_X1, WIN_Y1 - 0.005), (WIN_X1, WIN_Y1), (WIN_X0, WIN_Y1)], z, z + 0.0005, "rod")

    # 3. Paws's blue hoodie shoulders, collar & cream drawstrings (bottom of portrait)
    z_body = z + 0.0006
    hoodie = [
        (-0.046, WIN_Y0),
        (0.046, WIN_Y0),
        (0.040, 0.052),
        (0.024, 0.062),
        (-0.024, 0.062),
        (-0.040, 0.052),
    ]
    flat(body, hoodie, z, z_body, "hoodie")
    # Hood collar fold
    collar = [
        (-0.026, 0.052),
        (0.0, 0.046),
        (0.026, 0.052),
        (0.022, 0.063),
        (-0.022, 0.063),
    ]
    flat(body, collar, z_body, z_body + 0.0004, "hoodie-shade")
    # Twin cream hoodie drawstrings
    for sx in (-1, 1):
        flat(body, [(sx * 0.009 - 0.0018, 0.034), (sx * 0.009 + 0.0018, 0.034), (sx * 0.009 + 0.0018, 0.051), (sx * 0.009 - 0.0018, 0.051)], z_body + 0.0003, z_body + 0.0007, "drawstring")

    # Ginger neck
    flat(body, [(-0.011, 0.056), (0.011, 0.056), (0.011, 0.072), (-0.011, 0.072)], z_body + 0.0003, z_body + 0.0008, "fur")

    # 4. Paws's angular ginger cat head & tall pointed ears!
    z_head = z_body + 0.0012
    # Pointed ears (left & mirrored right)
    left_ear = [(-0.030, 0.108), (-0.036, 0.141), (-0.031, 0.143), (-0.010, 0.121)]
    left_ear_in = [(-0.027, 0.114), (-0.031, 0.135), (-0.016, 0.122)]
    for ear_pts, inner_pts in ((left_ear, left_ear_in), (add_mirror(left_ear), add_mirror(left_ear_in))):
        flat(body, ear_pts, z_body + 0.0006, z_head, "fur")
        flat(body, inner_pts, z_head, z_head + 0.0004, "ear-in")

    # Angular cat head with tufted cheeks and tapered chin (classic STYLE.md angular cat!)
    head_pts = [
        (-0.024, 0.121),
        (0.024, 0.121),
        (0.033, 0.106),
        (0.037, 0.094),  # right upper cheek tuft
        (0.030, 0.090),
        (0.034, 0.082),  # right lower cheek tuft
        (0.021, 0.072),
        (0.008, 0.065),
        (0.0, 0.063),    # pointed chin
        (-0.008, 0.065),
        (-0.021, 0.072),
        (-0.034, 0.082), # left lower cheek tuft
        (-0.030, 0.090),
        (-0.037, 0.094), # left upper cheek tuft
        (-0.033, 0.106),
    ]
    flat(body, head_pts, z_body + 0.0007, z_head, "fur")

    # Three crisp ginger tabby forehead stripes
    stripes = [
        [(-0.003, 0.111), (0.003, 0.111), (0.004, 0.121), (-0.004, 0.121)],
        [(-0.013, 0.113), (-0.008, 0.112), (-0.007, 0.121), (-0.012, 0.121)],
        [(0.008, 0.112), (0.013, 0.113), (0.012, 0.121), (0.007, 0.121)],
    ]
    for st in stripes:
        flat(body, st, z_head, z_head + 0.0004, "fur-shade")

    # Warm cream-peach muzzle over lower face
    muzzle = [
        (-0.022, 0.084),
        (-0.010, 0.089),
        (0.010, 0.089),
        (0.022, 0.084),
        (0.019, 0.073),
        (0.008, 0.067),
        (0.0, 0.065),
        (-0.008, 0.067),
        (-0.019, 0.073),
    ]
    flat(body, muzzle, z_head, z_head + 0.0005, "muzzle")

    # Triangular dark-ink cat nose & mischievous crooked cat smile + whiskers
    z_face = z_head + 0.0009
    nose = [(-0.0048, 0.085), (0.0048, 0.085), (0.0, 0.0795)]
    flat(body, nose, z_head + 0.0004, z_face, "ink")
    # Mischievous confident smirk
    add_segment(body, (0.0, 0.0795), (0.0, 0.0755), 0.0016, z_head + 0.0004, z_face, "ink")
    add_segment(body, (-0.009, 0.075), (0.0, 0.0755), 0.0017, z_head + 0.0004, z_face, "ink")
    add_segment(body, (0.0, 0.0755), (0.011, 0.0775), 0.0017, z_head + 0.0004, z_face, "ink")
    # Whiskers peeking off the cheeks
    for sx in (-1, 1):
        add_segment(body, (sx * 0.022, 0.082), (sx * 0.041, 0.085), 0.0014, z_head + 0.0004, z_face, "ink")
        add_segment(body, (sx * 0.022, 0.077), (sx * 0.040, 0.075), 0.0014, z_head + 0.0004, z_face, "ink")

    # 5. Oversized thick black SuperMeow reporter glasses + expressive eyes inside!
    z_lens = z_face + 0.0004
    z_eye = z_lens + 0.0004
    z_frame = z_eye + 0.0005
    gy = 0.098

    # Heavy Clark-Kent bridge connecting the two oversized square rims
    block(body, (-0.007, gy + 0.004, z_head + 0.0005), (0.007, gy + 0.010, z_frame), "frames", chamfer=0.0003)

    for sx in (-1, 1):
        cx = sx * 0.0205
        # Soft tinted lens interior
        lens_pts = [(cx + x, gy + y) for x, y in rounded_rect(0.0135, 0.0105, 0.0025, segs=1)]
        flat(body, lens_pts, z_face, z_lens, "lens")

        # Expressive cat eye white, dark pupil & crisp eye-shine peeking clearly inside the glasses!
        eye_pts = [
            (cx - 0.0075, gy + 0.0005),
            (cx - 0.0045, gy + 0.0055),
            (cx + 0.0045, gy + 0.0055),
            (cx + 0.0075, gy + 0.0005),
            (cx + 0.0040, gy - 0.0045),
            (cx - 0.0040, gy - 0.0045),
        ]
        flat(body, eye_pts, z_lens, z_eye, "eye-white")
        # Pupil (looking slightly cheerfully towards camera)
        px = cx - sx * 0.0008
        pupil_pts = [(px + 0.0032 * math.cos(a), gy + 0.0005 + 0.0038 * math.sin(a)) for a in (2 * math.pi * k / 6 for k in range(6))]
        flat(body, pupil_pts, z_eye, z_eye + 0.0003, "ink")
        # Tiny eye-shine dot
        flat(body, [(px - 0.0020, gy + 0.0022), (px - 0.0004, gy + 0.0022), (px - 0.0004, gy + 0.0038), (px - 0.0020, gy + 0.0038)], z_eye + 0.0002, z_eye + 0.0005, "glint")

        # Crisp diagonal glass reflection glint across outer corner of each lens
        glint_pts = [
            (cx + sx * 0.005, gy + 0.0085),
            (cx + sx * 0.009, gy + 0.0085),
            (cx + sx * 0.012, gy + 0.0020),
            (cx + sx * 0.008, gy + 0.0020),
        ]
        flat(body, glint_pts, z_eye + 0.0002, z_eye + 0.0006, "glint")

        # Oversized thick black horn-rim frame (4 bold bevelled bars framing each lens!)
        rw, rh, rim_t = 0.0165, 0.0135, 0.0042
        # Top brow bar (extra thick Clark-Kent brow!)
        block(body, (cx - rw, gy + rh - rim_t - 0.0008, z_face), (cx + rw, gy + rh + 0.0006, z_frame), "frames", chamfer=0.0004)
        # Bottom rim bar
        block(body, (cx - rw + 0.001, gy - rh, z_face), (cx + rw - 0.001, gy - rh + rim_t * 0.85, z_frame), "frames", chamfer=0.0004)
        # Outer rim bar + endpiece wing
        ox0 = cx + (rw - rim_t if sx > 0 else -rw - 0.0032)
        ox1 = cx + (rw + 0.0032 if sx > 0 else -rw + rim_t)
        block(body, (ox0, gy - rh + 0.001, z_face), (ox1, gy + rh + 0.0006, z_frame), "frames", chamfer=0.0004)
        # Inner rim bar
        ix0 = cx + (-rw if sx > 0 else rw - rim_t * 0.9)
        ix1 = cx + (-rw + rim_t * 0.9 if sx > 0 else rw)
        block(body, (ix0, gy - rh + 0.001, z_face), (ix1, gy + rh, z_frame), "frames", chamfer=0.0004)

        # Signature silver Clark-Kent brow rivets on the outer wing of each frame
        rx = cx + sx * (rw + 0.0006)
        flat(body, [(rx - 0.0018, gy + rh - 0.0035), (rx + 0.0018, gy + rh - 0.0035), (rx + 0.0018, gy + rh - 0.0015), (rx - 0.0018, gy + rh - 0.0015)], z_frame, z_frame + 0.0004, "rivet")

    return body


def main() -> None:
    args = arguments("Build the photo-booth snapshot of Felix prop (object/booth-photo).")
    empty_scene()
    obj = build().finish("booth-photo")
    shift = rest(obj)
    grip = gltf(blender((0.0, 0.068, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"booth-photo: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.20, held=True)


if __name__ == "__main__":
    main()
