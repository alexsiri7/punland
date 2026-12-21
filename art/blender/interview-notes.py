"""Reporter's interview notes prop, object/interview-notes (items.json: interview-notes): a
flip-top pocket reporter's notepad with a dark-teal bevelled hardcover backing, silver spiral
wire rings across the top edge, cream lined pages with bold dark scribbled interview reminders,
poster-red header rule & emphasis marks, and a crisply folded dog-eared corner, plus `anchor_grip`.

    blender -b --factory-startup --python art/blender/interview-notes.py -- \\
        --out frontend/public/models/objects/interview-notes.glb \\
        [--previews docs/screenshots/blender/interview-notes]

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, pipe, prism, rounded_rect
from lib.palette import material
from lib.props import placed, rest

# STYLE.md indie-dusk palette — dark teal hardcover to distinguish cleanly from cheese-notepad.
COLOURS = {
    "cover": "#2A5458",       # Deep dusk teal reporter's hardcover backing
    "cover-trim": "#3B7074",  # Lighter bevelled teal cover trim & spine strip
    "paper-edge": "#CFC2A8",  # Stacked cream notepad page edges & dog-ear underside
    "paper": "#EBE2CE",       # Crisp warm cream front page
    "rule": "#8E8B98",        # STYLE.md Label text: horizontal ruled lines
    "accent": "#C8483B",      # STYLE.md Poster red: header rule, star & warning underline
    "ink": "#2A1C1A",         # STYLE.md Ink: bold scribbled interview notes & punched holes
    "wire": "#B8B5C0",        # Bright pewter-silver top spiral wire rings
    "label": "#D9CDB4",       # STYLE.md Flyer paper: back cover press label
}

#: Upright flip-top reporter's notepad dimensions (metres), standing on y = 0, facing +Z.
W = 0.056   # 11.2 cm wide
H = 0.148   # 14.8 cm tall (+ spiral rings arching above top edge to ~16.2 cm)
COVER_T = 0.0046
PAGES_T = 0.0110
FRONT_Z = COVER_T + PAGES_T  # front page Z before rest()


def add_cover_and_pages(body: Body) -> None:
    """Dark-teal bevelled hardcover backing, stacked page block, top cream page with dog-ear."""
    # Rigid dark-teal hardcover backing extending slightly past the page block on sides & bottom
    cover_outline = [(x, y + H * 0.5) for x, y in rounded_rect(W + 0.0045, H * 0.5 + 0.003, 0.0055, segs=2)]
    prism(body, cover_outline, 0.0, COVER_T, "cover", bevel=0.0014)

    # Subtle lighter-teal raised spine header band across the back top & neat cream press label on back
    block(body, (-W - 0.003, H - 0.018, -0.0008), (W + 0.003, H + 0.002, 0.0008), "cover-trim", chamfer=0.0005)
    block(body, (-0.032, 0.068, -0.0010), (0.032, 0.098, 0.0004), "label", chamfer=0.0004)
    block(body, (-0.024, 0.085, -0.0014), (0.022, 0.089, -0.0008), "accent", chamfer=0.0002)
    block(body, (-0.024, 0.076, -0.0014), (0.016, 0.079, -0.0008), "ink", chamfer=0.0002)

    # Stacked page block resting against the front of the hardcover
    block(body, (-W, 0.003, COVER_T - 0.0004), (W, H - 0.002, FRONT_Z - 0.0022), "paper-edge", chamfer=0.0008)

    # Subtle recessed sheet grooves along the left/right edges of the page stack
    for k in (1, 2, 3):
        gz = COVER_T + (PAGES_T - 0.002) * (k / 4.0)
        block(body, (-W - 0.0004, 0.005, gz - 0.0004), (W + 0.0004, H - 0.004, gz + 0.0004), "rule", chamfer=0.0001)

    # Top cream sheet with bottom-right corner clipped cleanly for a crisp dog-ear fold
    ear = 0.024
    sheet_outline = [
        (-W, 0.003),
        (W - ear, 0.003),
        (W, 0.003 + ear),
        (W, H - 0.002),
        (-W, H - 0.002),
    ]
    flat(body, sheet_outline, FRONT_Z - 0.0024, FRONT_Z, "paper")

    # Folded-up triangular dog-ear flap curling forward over the bottom-right crease
    crease_a = (W - ear, 0.003, FRONT_Z + 0.0002)
    crease_b = (W, 0.003 + ear, FRONT_Z + 0.0002)
    tip = (W - ear * 0.78, 0.003 + ear * 0.78, FRONT_Z + 0.0085)
    body.hull(
        [
            crease_a,
            crease_b,
            tip,
            (crease_a[0], crease_a[1], crease_a[2] - 0.0018),
            (crease_b[0], crease_b[1], crease_b[2] - 0.0018),
            (tip[0], tip[1], tip[2] - 0.0018),
        ],
        "paper-edge",
    )


def add_spiral_binding(body: Body) -> None:
    """Seven silver spiral wire loops arching across the top edge through punched holes."""
    for i in range(7):
        x = -0.042 + i * 0.014
        # Punched dark binding hole near top of the front cream sheet
        hole = [
            (x + 0.0026 * math.cos(2 * math.pi * k / 6), H - 0.0095 + 0.0026 * math.sin(2 * math.pi * k / 6))
            for k in range(6)
        ]
        flat(body, hole, FRONT_Z - 0.0002, FRONT_Z + 0.0006, "ink")

        # Continuous flat-shaded wire coil wrapping over the top from front hole to back cover
        z_mid = FRONT_Z * 0.5
        coil = [
            (
                x,
                H - 0.002 + 0.0115 * math.sin(a),
                z_mid + (FRONT_Z * 0.5 + 0.0055) * math.cos(a),
            )
            for a in (2 * math.pi * k / 8 for k in range(8))
        ]
        pipe(body, coil, 0.0020, "wire", sides=4, closed=True)


def add_ruled_notes(body: Body) -> None:
    """Ruled lines, poster-red double header bar, bulleted bold dark scribbles & warning star."""
    z0, z1 = FRONT_Z, FRONT_Z + 0.0007

    # Double poster-red header line beneath the punched holes
    flat(body, [(-W + 0.006, H - 0.022), (W - 0.006, H - 0.022), (W - 0.006, H - 0.0195), (-W + 0.006, H - 0.0195)], z0, z1, "accent")
    flat(body, [(-W + 0.006, H - 0.0255), (W - 0.006, H - 0.0255), (W - 0.006, H - 0.0240), (-W + 0.006, H - 0.0240)], z0, z1, "accent")

    # Faint horizontal notebook rules down the cream sheet (stopping clear of dog-ear corner)
    for row in range(8):
        y = H - 0.038 - row * 0.0135
        x_end = W - 0.006 if y > 0.032 else W - 0.026
        flat(body, [(-W + 0.006, y), (x_end, y), (x_end, y + 0.0011), (-W + 0.006, y + 0.0011)], z0, z0 + 0.0004, "rule")

    # Bold handwritten interview reminders ("Be humble / Mention Mum / NO BEETROOT!")
    # Three bullet points with dark ink scribble strokes
    bullets_y = (H - 0.034, H - 0.061, H - 0.088)
    for idx, by in enumerate(bullets_y):
        dot_part = "accent" if idx == 2 else "ink"
        flat(body, [(-W + 0.010, by - 0.0024), (-W + 0.015, by - 0.0024), (-W + 0.015, by + 0.0024), (-W + 0.010, by + 0.0024)], z0, z1 + 0.0004, dot_part)

    # Scribble segments: (x_left, y_mid, length, tilt_deg, part)
    scribbles = [
        # Bullet 1: "Be humble."
        (-0.036, H - 0.034, 0.022, 2.0, "ink"),
        (-0.010, H - 0.035, 0.038, -1.8, "ink"),
        (-0.035, H - 0.048, 0.048, 1.2, "ink"),
        (0.018, H - 0.047, 0.024, -2.5, "ink"),
        # Bullet 2: "Mention Mum."
        (-0.036, H - 0.061, 0.042, -1.2, "ink"),
        (0.011, H - 0.062, 0.030, 2.4, "ink"),
        (-0.035, H - 0.075, 0.032, 1.5, "ink"),
        (0.002, H - 0.074, 0.036, -1.6, "ink"),
        # Bullet 3: "Do NOT mention the beetroot!" (heavy bold strokes + red double-underline)
        (-0.036, H - 0.088, 0.026, 2.0, "ink"),
        (-0.005, H - 0.089, 0.046, -1.5, "ink"),
        (-0.035, H - 0.102, 0.056, 1.0, "ink"),
        # Red emphatic underline beneath the beetroot warning
        (-0.036, H - 0.108, 0.058, -1.5, "accent"),
        # Short final reminder line above dog-ear
        (-0.042, H - 0.122, 0.044, 1.8, "ink"),
    ]
    for xl, ym, length, tilt, part in scribbles:
        p = placed((0, 0, tilt), (xl + length * 0.5, ym, 0.0))
        flat(body, [(-length * 0.5, -0.0020), (length * 0.5, -0.0020), (length * 0.5, 0.0020), (-length * 0.5, 0.0020)], z0, z1 + 0.0005, part, place=p)

    # Little poster-red exclamation mark in the right margin beside Bullet 3
    flat(body, [(0.043, H - 0.098), (0.0465, H - 0.098), (0.0475, H - 0.083), (0.042, H - 0.083)], z0, z1 + 0.0005, "accent")
    flat(body, [(0.043, H - 0.104), (0.0465, H - 0.104), (0.0465, H - 0.1005), (0.043, H - 0.1005)], z0, z1 + 0.0005, "accent")


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    add_cover_and_pages(body)
    add_spiral_binding(body)
    add_ruled_notes(body)
    return body


def main() -> None:
    args = arguments("Build the reporter's interview notes prop (object/interview-notes).")
    empty_scene()
    obj = build().finish("interview-notes")
    shift = rest(obj)
    grip = gltf(blender((0.0, 0.068, FRONT_Z * 0.5)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"interview-notes: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.20, held=True)


if __name__ == "__main__":
    main()
