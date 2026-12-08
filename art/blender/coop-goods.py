"""Co-op shelf-dressing staples prop, object/coop-goods (#584): a ready-to-place cluster of Co-op
groceries — a sculpted crusty farmhouse bloomer loaf with baker's slashes, a chamfered blue-and-
cream gable-top milk carton with pouring spout cap, a small crimson-lidded Co-op jam jar tucked
in front, and a physically seated pyramid of three beaded coloured tins (red, teal, gold) with
pull-tabs — for dressing shelves, counters, and checkout belts, with `anchor_grip`.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/coop-goods.py -- \\
        --out frontend/public/models/objects/coop-goods.glb \\
        [--previews docs/screenshots/blender/coop-goods]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, same

COLOURS = {
    "bread": "#D8A054",
    "bread-crust": "#8E5528",
    "bread-flour": "#EFE6D4",
    "milk": "#EFECE4",
    "milk-cap": "#4D89A8",
    "tin-red": "#C8483B",
    "tin-teal": "#5FA39A",
    "tin-gold": "#DDA64E",
    "jam": "#8A2434",
    "cream": "#EAE4D8",
    "lid": "#B0ADB8",
    "lid-dark": "#7B7884",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_bands(
    body: Body,
    cx: float,
    cz: float,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 12,
) -> None:
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((cx, y, cz)))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender((cx + r * math.sin(2 * math.pi * k / sides), y, cz + r * math.cos(2 * math.pi * k / sides)))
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


def _chamfer_box(body: Body, lo: Point, hi: Point, part: str, c: float = 0.004, place: Place = same) -> None:
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    c = min(c, abs(x1 - x0) * 0.25, abs(y1 - y0) * 0.25, abs(z1 - z0) * 0.25)
    pts = [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0, y1)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0, x1)
        for y in (y0 + c, y1 - c)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0 + c, y1 - c)
        for z in (z0, z1)
    ]
    body.hull(pts, part)


def _tin(body: Body, cx: float, y: float, cz: float, col: str, h: float = 0.110, r: float = 0.041) -> None:
    """Beaded grocery tin with metallic top/bottom crimp collars, cream label band, accent stripe,
    and recessed lid with pull-ring tab."""
    prof = [
        (y, 0.0, "lid-dark"),
        (y, r, "lid"),
        (y + 0.004, r + 0.0014, "lid"),
        (y + 0.006, r, col),
        (y + h * 0.22, r, col),
        (y + h * 0.23, r + 0.0014, "cream"),
        (y + h * 0.44, r + 0.0014, col),
        (y + h * 0.56, r + 0.0016, col),
        (y + h * 0.57, r + 0.0014, "cream"),
        (y + h * 0.78, r + 0.0014, "cream"),
        (y + h * 0.79, r, col),
        (y + h - 0.005, r, "lid"),
        (y + h, r + 0.0016, "lid"),
        (y + h + 0.003, r + 0.0010, "lid"),
        (y + h + 0.003, r - 0.0035, "lid-dark"),
        (y + h, r - 0.0045, "lid"),
        (y + h, 0.0, "lid"),
    ]
    add_lathe_bands(body, cx, cz, prof, sides=12)
    # Tiny silver pull-tab resting on the recessed lid.
    box(body, (cx - 0.006, y + h, cz + 0.006), (cx + 0.006, y + h + 0.003, cz + 0.022), "lid-dark")


def _jam_jar(body: Body, cx: float, y: float, cz: float) -> None:
    """Small Co-op berry preserve jar with cream label and fluted crimson twist lid."""
    prof = [
        (y, 0.0, "jam"),
        (y, 0.028, "jam"),
        (y + 0.006, 0.032, "jam"),
        (y + 0.018, 0.032, "cream"),
        (y + 0.050, 0.032, "cream"),
        (y + 0.052, 0.031, "jam"),
        (y + 0.064, 0.029, "jam"),
        (y + 0.072, 0.024, "lid-dark"),
        (y + 0.074, 0.027, "tin-red"),
        (y + 0.086, 0.027, "tin-red"),
        (y + 0.088, 0.024, "tin-red"),
        (y + 0.088, 0.0, "tin-red"),
    ]
    add_lathe_bands(body, cx, cz, prof, sides=12)


def build(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)

    # 1. Sculpted crusty Co-op farmhouse bloomer loaf on the left (rounded ends, plump domed crust,
    #    diagonal floury baker's score slashes — zero raw rectangular bricks!).
    pl = placed(turn=(0, 14, 0), move=(-0.122, 0.0, 0.016))
    body.hull(
        [
            pl((-0.044, 0.000, -0.094)),
            pl((0.044, 0.000, -0.094)),
            pl((0.044, 0.000, 0.094)),
            pl((-0.044, 0.000, 0.094)),
            pl((-0.054, 0.048, -0.104)),
            pl((0.054, 0.048, -0.104)),
            pl((0.054, 0.048, 0.104)),
            pl((-0.054, 0.048, 0.104)),
            pl((0.0, 0.036, -0.114)),
            pl((0.0, 0.036, 0.114)),
        ],
        "bread",
    )
    body.hull(
        [
            pl((-0.055, 0.046, -0.102)),
            pl((0.055, 0.046, -0.102)),
            pl((0.055, 0.046, 0.102)),
            pl((-0.055, 0.046, 0.102)),
            pl((-0.036, 0.092, -0.086)),
            pl((0.036, 0.092, -0.086)),
            pl((0.036, 0.092, 0.086)),
            pl((-0.036, 0.092, 0.086)),
            pl((0.0, 0.102, -0.072)),
            pl((0.0, 0.102, 0.072)),
        ],
        "bread-crust",
    )
    # Three diagonal pale-flour baker's score slashes across the dome!
    for sz in (-0.048, 0.0, 0.048):
        body.hull(
            [
                pl((-0.028, 0.095, sz - 0.012)),
                pl((0.028, 0.095, sz + 0.008)),
                pl((0.024, 0.103, sz + 0.016)),
                pl((-0.032, 0.103, sz - 0.004)),
            ],
            "bread-flour",
        )

    # 2. Chamfered gable-top milk carton in the centre-back with pouring screw cap & dairy badge!
    pm = placed(turn=(0, -10, 0), move=(0.004, 0.0, -0.042))
    _chamfer_box(body, (-0.040, 0.0, -0.040), (0.040, 0.155, 0.040), "milk", c=0.0045, place=pm)
    box(body, (-0.0415, 0.052, -0.0415), (0.0415, 0.112, 0.0415), "milk-cap", place=pm)
    box(body, (-0.025, 0.068, 0.0405), (0.025, 0.098, 0.0435), "cream", place=pm)
    # Crisp folded gable roof + crimped top seam fin.
    body.hull(
        [
            pm((-0.040, 0.153, -0.040)),
            pm((0.040, 0.153, -0.040)),
            pm((0.040, 0.153, 0.040)),
            pm((-0.040, 0.153, 0.040)),
            pm((-0.039, 0.194, 0.0)),
            pm((0.039, 0.194, 0.0)),
        ],
        "milk",
    )
    _chamfer_box(body, (-0.039, 0.192, -0.0055), (0.039, 0.210, 0.0055), "milk-cap", c=0.002, place=pm)
    # Angled pouring cap spout sitting cleanly on the front gable slope!
    ps = placed(turn=(42, -10, 0), move=(0.004, 0.175, -0.042))
    _chamfer_box(body, (-0.010, 0.012, -0.010), (0.010, 0.027, 0.010), "milk-cap", c=0.003, place=ps)

    # 3. Small berry preserve jam jar tucked neatly in front-centre to unify the grocery cluster!
    _jam_jar(body, 0.008, 0.0, 0.062)

    # 4. Physically seated 3-tin pyramid on the right (red & teal nestled closely so gold rests
    #    solidly across both bottom rims — zero floating!).
    _tin(body, 0.106, 0.0, -0.024, "tin-red")
    _tin(body, 0.132, 0.0, 0.056, "tin-teal")
    _tin(body, 0.119, 0.113, 0.016, "tin-gold")

    return body.finish("coop-goods")


def main() -> None:
    args = arguments("Build the Co-op shelf staples prop (object/coop-goods).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    obj = build(mats)
    anchor("anchor_grip", (0.0, 0.080, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"coop-goods: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.42)
        centre = blender((0.0, 0.10, 0.0))
        cam = camera("above", centre + blender((0.0, 1.25, 1.55)), centre, ortho=0.46)
        obj.rotation_euler = (0.0, 0.0, math.radians(-24))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
