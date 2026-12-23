"""The stoneware mixing bowl, object/mixing-bowl: a heavy glazed stoneware kitchen mixing bowl
from The Three Crows kitchen counter (items.json: mixing-bowl), used to combine egg, herbs,
butter, and Milktini for Gordon Ram-sey's herb omelette test.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/mixing-bowl.py -- \\
        --out frontend/public/models/objects/mixing-bowl.glb \\
        [--previews docs/screenshots/blender/mixing-bowl]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

COLOURS = {
    "stone": "#DFD4C0",        # warm stoneware cream body
    "stone-foot": "#BFA98A",   # unglazed stoneware foot ring
    "band-teal": "#5FA39A",    # STYLE.md spray-teal kitchen crockery band
    "band-ochre": "#D49B4B",   # warm mustard-ochre stoneware stripe
    "glaze-in": "#F5F1E8",     # bright glazed cream interior
    "glaze-shade": "#E5DDD0",  # inner bottom shadow tone
}

SIDES = 20


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_bands(
    body: Body,
    profile: Sequence[tuple[float, float, str]],
    sides: int = SIDES,
) -> None:
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((0.0, y, 0.0)))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender((r * math.sin(2 * math.pi * k / sides), y, r * math.cos(2 * math.pi * k / sides)))
                    )
                    for k in range(sides)
                ]
            )
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        slot = _slot(body, profile[idx][2])
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False


def build() -> bpy.types.Object:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Heavy stoneware bowl (~24 cm diameter, ~12 cm tall), closed manifold from underside ->
    # outer belly with ochre & teal stripes -> rolled lip -> smooth hollow glazed interior.
    prof = [
        (0.004, 0.000, "stone-foot"),
        (0.004, 0.056, "stone-foot"),
        (0.000, 0.060, "stone-foot"),
        (0.000, 0.068, "stone-foot"),
        (0.010, 0.074, "stone"),
        (0.032, 0.095, "stone"),
        (0.052, 0.108, "band-ochre"),
        (0.064, 0.113, "stone"),
        (0.072, 0.116, "band-teal"),
        (0.088, 0.119, "stone"),
        (0.106, 0.121, "stone"),
        (0.118, 0.125, "glaze-in"),  # flared rolled rim
        (0.122, 0.120, "glaze-in"),
        (0.120, 0.112, "glaze-in"),
        (0.102, 0.108, "glaze-in"),
        (0.068, 0.098, "glaze-in"),
        (0.034, 0.078, "glaze-shade"),
        (0.016, 0.050, "glaze-shade"),
        (0.014, 0.000, "glaze-shade"),
    ]
    add_lathe_bands(body, prof, sides=SIDES)
    return body.finish("mixing-bowl")


def main() -> None:
    args = arguments("Build the stoneware mixing bowl prop (object/mixing-bowl).")
    empty_scene()
    obj = build()
    anchor("anchor_grip", (0.0, 0.065, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"mixing-bowl: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.34)
        centre = blender((0.0, 0.06, 0.0))
        cam = camera("above", centre + blender((0.0, 0.85, 0.85)), centre, ortho=0.34)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
