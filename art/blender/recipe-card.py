"""Gordon Ram-sey's recipe card, object/recipe-card: a heavy cream kitchen index card handed to
Paws in The Three Crows kitchen (items.json: recipe-card), with readable lettering right on the
paper ("HERB OMELETTE", four ingredient checkboxes: 1 FRESH EGG, FRESH HERBS, BUTTER, REAL MILK,
and "MIX IN BOWL - STOVE - CLEAN PLATE"), a red header stripe, a butter smudge, and a red stamp.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/recipe-card.py -- \\
        --out frontend/public/models/objects/recipe-card.glb \\
        [--previews docs/screenshots/blender/recipe-card]
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy
from mathutils import Vector

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import placed, plate, rest
from lib.scene import REPO, SIGN_FONT

COLOURS = {
    "card": "#F2EAD8",       # warm cream kitchen index card
    "red": "#C8483B",        # STYLE.md Poster red: header rule & stamp
    "teal": "#5FA39A",       # STYLE.md spray-teal: faint ruled index lines
    "ink": "#2A1C1A",        # STYLE.md Ink: readable recipe lettering
    "butter": "#EED484",     # tiny kitchen butter thumbprint smudge
}

W, D = 0.092, 0.068  # ~18.4 x 13.6 cm index card
THICK = 0.0035


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # Cream index card base with chamfered corners.
    c = 0.005
    outline = [
        (-W + c, -D), (W - c, -D),
        (W, -D + c), (W, D - c),
        (W - c, D), (-W + c, D),
        (-W, D - c), (-W, -D + c),
    ]
    plate(body, outline, "card", lift=0.0, thick=THICK)

    y = THICK
    # Top red header bar + thin red rule underneath.
    plate(body, [(-W + 0.008, -D + 0.007), (W - 0.008, -D + 0.007), (W - 0.008, -D + 0.025), (-W + 0.008, -D + 0.025)], "red", lift=y, thick=0.0006)
    plate(body, [(-W + 0.008, -D + 0.028), (W - 0.008, -D + 0.028), (W - 0.008, -D + 0.030), (-W + 0.008, -D + 0.030)], "red", lift=y, thick=0.0005)

    # Four teal ruled index lines with crisp ink checkboxes.
    for idx in range(4):
        z = -D + 0.045 + idx * 0.0185
        plate(body, [(-W + 0.010, z + 0.0055), (W - 0.010, z + 0.0055), (W - 0.010, z + 0.0068), (-W + 0.010, z + 0.0068)], "teal", lift=y, thick=0.0003)
        bx = -W + 0.015
        plate(body, [(bx, z - 0.005), (bx + 0.008, z - 0.005), (bx + 0.008, z + 0.003), (bx, z + 0.003)], "ink", lift=y + 0.0003, thick=0.0004)
        plate(body, [(bx + 0.0018, z - 0.0032), (bx + 0.0062, z - 0.0032), (bx + 0.0062, z + 0.0012), (bx + 0.0018, z + 0.0012)], "card", lift=y + 0.0007, thick=0.0003)

    # Tiny round butter smudge near the top-right corner for kitchen character.
    cx, cz, r = W - 0.018, -D + 0.042, 0.009
    smudge = [(cx + r * math.cos(2 * math.pi * k / 10), cz + r * math.sin(2 * math.pi * k / 10)) for k in range(10)]
    plate(body, smudge, "butter", lift=y + 0.0002, thick=0.0002)

    # Red angled "CHEF" border stamp on the right.
    s = placed((0, -12, 0), (W - 0.025, 0.0, D - 0.034))
    plate(body, [(-0.016, -0.007), (0.016, -0.007), (0.016, 0.007), (-0.016, 0.007)], "red", place=s, lift=y + 0.0004, thick=0.0005)
    plate(body, [(-0.0135, -0.0045), (0.0135, -0.0045), (0.0135, 0.0045), (-0.0135, 0.0045)], "card", place=s, lift=y + 0.0009, thick=0.0004)
    plate(body, [(-0.009, -0.0018), (0.009, -0.0018), (0.009, 0.0018), (-0.009, 0.0018)], "red", place=s, lift=y + 0.0013, thick=0.0003)

    return body


def add_flat_text(
    text: str,
    x: float,
    z: float,
    height: float,
    mat: bpy.types.Material,
    *,
    y: float = THICK + 0.0012,
    align_x: str = "LEFT",
) -> bpy.types.Object:
    """Flat lettering resting on the top (+Y) face of the card."""
    curve = bpy.data.curves.new(f"txt-{text}", "FONT")
    curve.body = text
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = height / 0.7
    curve.space_character = 1.06
    curve.align_x = align_x
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.materials.append(mat)
    obj = bpy.data.objects.new(f"txt-{text}", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = blender((x, y, z))
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def main() -> None:
    args = arguments("Build the chef's recipe card prop (object/recipe-card).")
    empty_scene()
    body = build()
    card = body.finish("recipe-card")

    texts = [
        add_flat_text("HERB OMELETTE", 0.0, -D + 0.016, 0.0115, body.materials["card"], y=THICK + 0.0010, align_x="CENTER"),
        add_flat_text("1 FRESH EGG", -W + 0.028, -D + 0.044, 0.0095, body.materials["ink"]),
        add_flat_text("FRESH HERBS", -W + 0.028, -D + 0.0625, 0.0095, body.materials["ink"]),
        add_flat_text("BUTTER", -W + 0.028, -D + 0.081, 0.0095, body.materials["ink"]),
        add_flat_text("REAL MILK", -W + 0.028, -D + 0.0995, 0.0095, body.materials["ink"]),
        add_flat_text("MIX IN BOWL - STOVE - CLEAN PLATE", 0.0, D - 0.013, 0.0072, body.materials["red"], align_x="CENTER"),
    ]

    bpy.ops.object.select_all(action="DESELECT")
    card.select_set(True)
    for t in texts:
        t.select_set(True)
    bpy.context.view_layer.objects.active = card
    bpy.ops.object.join()

    shift = rest(card)
    grip = gltf(blender((0.0, THICK / 2, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in card.data.polygons)
    print(f"recipe-card: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(card, folder, 0.24)
        cam = camera("above", Vector((0.0, -0.05, 0.45)), Vector((0.0, 0.0, 0.0)), ortho=0.22)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
