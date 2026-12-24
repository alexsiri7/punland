"""Official Punland Busking Permit, object/busking-permit: a heavy cream parchment civic
certificate with a dark Punland-green border and gilt pinline, bold "BUSKING PERMIT" header,
official ink clauses, an angled red "APPROVED" stamp, and an embossed crimson wax seal with
ribbons.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/busking-permit.py -- \\
        --out frontend/public/models/objects/busking-permit.glb \\
        [--previews docs/screenshots/blender/busking-permit]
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
    "parchment": "#F2EAD8",   # official warm cream civic parchment
    "green": "#2F4A36",       # Punland civic dark green border & header banner
    "gilt": "#C9A86A",        # subtle gilt inner border & corner accents
    "ink": "#2A1C1A",         # crisp official dark ink lettering & rules
    "seal": "#C8483B",        # embossed crimson wax seal & APPROVED stamp
    "seal-deep": "#8E342D",   # recessed inner ring of the wax seal
}

W, D = 0.095, 0.068  # ~19.0 x 13.6 cm official permit certificate
THICK = 0.0038


def _circle_poly(cx: float, cz: float, r: float, sides: int = 14) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(2 * math.pi * k / sides), cz + r * math.sin(2 * math.pi * k / sides))
        for k in range(sides)
    ]


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    # 1. Official cream parchment card base with chamfered corners.
    c = 0.0045
    outline = [
        (-W + c, -D), (W - c, -D),
        (W, -D + c), (W, D - c),
        (W - c, D), (-W + c, D),
        (-W, D - c), (-W, -D + c),
    ]
    plate(body, outline, "parchment", lift=0.0, thick=THICK)

    y = THICK
    # 2. Dark green civic border frame around all 4 edges (4 clean strips).
    m = 0.0045
    bw = 0.0042
    plate(body, [(-W + m, -D + m), (W - m, -D + m), (W - m, -D + m + bw), (-W + m, -D + m + bw)], "green", lift=y, thick=0.0005)
    plate(body, [(-W + m, D - m - bw), (W - m, D - m - bw), (W - m, D - m), (-W + m, D - m)], "green", lift=y, thick=0.0005)
    plate(body, [(-W + m, -D + m + bw), (-W + m + bw, -D + m + bw), (-W + m + bw, D - m - bw), (-W + m, D - m - bw)], "green", lift=y, thick=0.0005)
    plate(body, [(W - m - bw, -D + m + bw), (W - m, -D + m + bw), (W - m, D - m - bw), (W - m - bw, D - m - bw)], "green", lift=y, thick=0.0005)

    # Thin gilt inner pinline border.
    gm = m + bw + 0.0022
    gw = 0.0014
    plate(body, [(-W + gm, -D + gm), (W - gm, -D + gm), (W - gm, -D + gm + gw), (-W + gm, -D + gm + gw)], "gilt", lift=y, thick=0.0004)
    plate(body, [(-W + gm, D - gm - gw), (W - gm, D - gm - gw), (W - gm, D - gm), (-W + gm, D - gm)], "gilt", lift=y, thick=0.0004)
    plate(body, [(-W + gm, -D + gm + gw), (-W + gm + gw, -D + gm + gw), (-W + gm + gw, D - gm - gw), (-W + gm, D - gm - gw)], "gilt", lift=y, thick=0.0004)
    plate(body, [(W - gm - gw, -D + gm + gw), (W - gm, -D + gm + gw), (W - gm, D - gm - gw), (W - gm - gw, D - gm - gw)], "gilt", lift=y, thick=0.0004)

    # 3. Top dark green official header banner strip + gilt underline.
    hx = W - gm - 0.004
    plate(body, [(-hx, -D + 0.014), (hx, -D + 0.014), (hx, -D + 0.032), (-hx, -D + 0.032)], "green", lift=y, thick=0.0007)
    plate(body, [(-hx, -D + 0.034), (hx, -D + 0.034), (hx, -D + 0.036), (-hx, -D + 0.036)], "gilt", lift=y, thick=0.0005)

    # 4. Crisp official ink rule lines (body clauses + signature line on bottom-left).
    lx0, lx1 = -W + 0.018, W - 0.018
    for row_z, end_x in (
        (-D + 0.056, lx1 - 0.004),
        (-D + 0.068, lx1 - 0.014),
        (-D + 0.080, lx1 - 0.044),
        (D - 0.022, -0.008),  # signature rule on bottom-left
    ):
        plate(body, [(lx0, row_z), (end_x, row_z), (end_x, row_z + 0.0022), (lx0, row_z + 0.0022)], "ink", lift=y, thick=0.0004)

    # 5. Angled red "APPROVED" ink stamp frame on bottom-left.
    st = placed((0, 10, 0), (-W + 0.044, 0.0, D - 0.034))
    plate(body, [(-0.024, -0.0085), (0.024, -0.0085), (0.024, 0.0085), (-0.024, 0.0085)], "seal", place=st, lift=y + 0.0003, thick=0.0005)
    plate(body, [(-0.0215, -0.0062), (0.0215, -0.0062), (0.0215, 0.0062), (-0.0215, 0.0062)], "parchment", place=st, lift=y + 0.0008, thick=0.0004)

    # 6. Embossed crimson wax seal with twin hanging ribbon tails on bottom-right.
    sx, sz = W - 0.031, D - 0.032
    for side, ang in ((-1, -18), (1, 18)):
        rp = placed((0, ang, 0), (sx + side * 0.005, 0.0, sz + 0.013))
        plate(body, [(-0.0035, -0.009), (0.0035, -0.009), (0.0042, 0.009), (-0.0042, 0.009)], "seal-deep", place=rp, lift=y + 0.0002, thick=0.0006)
    plate(body, _circle_poly(sx, sz, 0.0145, sides=14), "seal", lift=y + 0.0006, thick=0.0022)
    plate(body, _circle_poly(sx, sz, 0.0108, sides=12), "seal-deep", lift=y + 0.0024, thick=0.0008)
    plate(body, _circle_poly(sx, sz, 0.0072, sides=10), "seal", lift=y + 0.0028, thick=0.0010)

    return body


def add_flat_text(
    text: str,
    x: float,
    z: float,
    height: float,
    mat: bpy.types.Material,
    *,
    y: float = THICK + 0.0013,
    align_x: str = "CENTER",
    rot_y_deg: float = 0.0,
) -> bpy.types.Object:
    """Flat lettering resting cleanly on the top (+Y) face of the permit."""
    curve = bpy.data.curves.new(f"txt-{text}", "FONT")
    curve.body = text
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = height / 0.7
    curve.space_character = 1.08
    curve.align_x = align_x
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.materials.append(mat)
    obj = bpy.data.objects.new(f"txt-{text}", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = blender((x, y, z))
    if abs(rot_y_deg) > 1e-4:
        obj.rotation_euler = (0.0, 0.0, math.radians(rot_y_deg))
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def main() -> None:
    args = arguments("Build the official Punland Busking Permit prop (object/busking-permit).")
    empty_scene()
    body = build()
    card = body.finish("busking-permit")

    texts = [
        add_flat_text("BUSKING PERMIT", 0.0, -D + 0.023, 0.0112, body.materials["parchment"], y=THICK + 0.0011),
        add_flat_text("PUNLAND CITY HALL", 0.0, -D + 0.046, 0.0086, body.materials["ink"], y=THICK + 0.0009),
        add_flat_text("APPROVED", -W + 0.044, D - 0.034, 0.0074, body.materials["seal"], y=THICK + 0.0016, rot_y_deg=10.0),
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
    print(f"busking-permit: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(card, folder, 0.24)
        cam = camera("above", Vector((0.0, -0.05, 0.45)), Vector((0.0, 0.0, 0.0)), ortho=0.22)
        render(os.path.join(folder, "above.png"), cam)
        fl.hide_render = True
        inventory(card, folder)
        fl.hide_render = False
        in_hand(card, folder)


if __name__ == "__main__":
    main()
