"""Gordon Ram-sey's recipe card, object/recipe-card: a heavy cream kitchen index card handed to
Paws in The Three Crows kitchen (items.json: recipe-card), with a red header stripe, four neat
ingredient checklist lines, a little butter smudge, and a red chef's-test corner stamp.

Built from scratch every run, <= 1,500 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/recipe-card.py -- \\
        --out frontend/public/models/objects/recipe-card.glb \\
        [--previews docs/screenshots/blender/recipe-card]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, placed, plate, rest

COLOURS = {
    "card": "#F2EAD8",       # warm cream kitchen index card
    "card-edge": "#D8CCB2",  # card bevel/underside
    "red": "#C8483B",        # STYLE.md Poster red: header rule & stamp
    "teal": "#5FA39A",       # STYLE.md spray-teal: faint ruled index lines
    "ink": "#2A1C1A",        # STYLE.md Ink: handwritten ingredient lines
    "butter": "#EED484",     # tiny kitchen butter thumbprint smudge
}

W, D = 0.088, 0.062  # ~17.6 x 12.4 cm index card
THICK = 0.0035


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # Slightly thicker index card base with gentle chamfered corners.
    c = 0.005
    outline = [
        (-W + c, -D), (W - c, -D),
        (W, -D + c), (W, D - c),
        (W - c, D), (-W + c, D),
        (-W, D - c), (-W, -D + c),
    ]
    plate(body, outline, "card", lift=0.0, thick=THICK)

    y = THICK
    # Top red header bar + thin red double rule underneath.
    plate(body, [(-W + 0.008, -D + 0.007), (W - 0.008, -D + 0.007), (W - 0.008, -D + 0.022), (-W + 0.008, -D + 0.022)], "red", lift=y, thick=0.0006)
    plate(body, [(-W + 0.008, -D + 0.025), (W - 0.008, -D + 0.025), (W - 0.008, -D + 0.027), (-W + 0.008, -D + 0.027)], "red", lift=y, thick=0.0005)
    # Cream title bars on the red header ("HERB OMELETTE").
    x = -W + 0.016
    for w in (0.024, 0.048):
        plate(body, [(x, -D + 0.011), (x + w, -D + 0.011), (x + w, -D + 0.018), (x, -D + 0.018)], "card", lift=y + 0.0006, thick=0.0004)
        x += w + 0.010

    # Four teal ruled index lines with checkbox + ink ingredient strokes (egg, herbs, butter, milk).
    lengths = (0.046, 0.062, 0.052, 0.072)
    for idx, ln in enumerate(lengths):
        z = -D + 0.040 + idx * 0.021
        # Faint teal index rule
        plate(body, [(-W + 0.010, z + 0.006), (W - 0.010, z + 0.006), (W - 0.010, z + 0.0075), (-W + 0.010, z + 0.0075)], "teal", lift=y, thick=0.0003)
        # Small ink checkbox on left
        bx = -W + 0.016
        plate(body, [(bx, z - 0.005), (bx + 0.009, z - 0.005), (bx + 0.009, z + 0.004), (bx, z + 0.004)], "ink", lift=y + 0.0003, thick=0.0004)
        plate(body, [(bx + 0.002, z - 0.003), (bx + 0.007, z - 0.003), (bx + 0.007, z + 0.002), (bx + 0.002, z + 0.002)], "card", lift=y + 0.0007, thick=0.0003)
        # Ink ingredient text bar
        plate(body, [(bx + 0.015, z - 0.003), (bx + 0.015 + ln, z - 0.003), (bx + 0.015 + ln, z + 0.0025), (bx + 0.015, z + 0.0025)], "ink", lift=y + 0.0004, thick=0.0004)

    # Red angled "CHEF" stamp in the bottom-right corner.
    s = placed((0, -14, 0), (W - 0.028, 0.0, D - 0.020))
    plate(body, [(-0.019, -0.009), (0.019, -0.009), (0.019, 0.009), (-0.019, 0.009)], "red", place=s, lift=y + 0.0004, thick=0.0005)
    plate(body, [(-0.016, -0.006), (0.016, -0.006), (0.016, 0.006), (-0.016, 0.006)], "card", place=s, lift=y + 0.0009, thick=0.0004)
    plate(body, [(-0.012, -0.0025), (0.012, -0.0025), (0.012, 0.0025), (-0.012, 0.0025)], "red", place=s, lift=y + 0.0013, thick=0.0003)

    # Tiny round butter smudge near the top-right corner for kitchen character.
    cx, cz, r = W - 0.018, -D + 0.036, 0.009
    smudge = [(cx + r * math.cos(2 * math.pi * k / 10), cz + r * math.sin(2 * math.pi * k / 10)) for k in range(10)]
    plate(body, smudge, "butter", lift=y + 0.0002, thick=0.0002)

    return body


def main() -> None:
    args = arguments("Build the chef's recipe card prop (object/recipe-card).")
    empty_scene()
    obj = build().finish("recipe-card")
    shift = rest(obj)
    grip = gltf(blender((0.0, THICK / 2, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"recipe-card: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.24)
        cam = camera("above", Vector((0.0, -0.25, 0.45)), Vector((0.0, 0.0, 0.0)), ortho=0.24)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
