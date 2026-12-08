"""Folded striped pub bar cloth / tea towel prop, object/bar-cloth (Act 2 table wiping).
A plump, softly draped cream cotton pub tea towel folded in an organic S-fold with woven crimson
and dusk-navy stripes built directly into the flat-shaded cloth mesh (catching STYLE.md's hard
two-tone terminator cleanly), slightly asymmetric draped top flap, and a tiny woven hanging loop
at the back-left corner.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/bar-cloth.py -- \\
        --out frontend/public/models/objects/bar-cloth.glb \\
        [--previews docs/screenshots/blender/bar-cloth]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import tube

# STYLE.md indie-dusk pub tea-towel palette
COLOURS = {
    "cloth": "#EFE7D6",       # warm cream woven cotton
    "cloth-shade": "#D4C9B4", # recessed inner fold cotton
    "stripe-red": "#C8483B",  # classic pub crimson woven stripe
    "stripe-blue": "#3E5572", # secondary dusk-navy pinstripe
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    bm = body.bm

    # X columns defining exact woven pub glass-cloth stripe positions across width [-0.125 .. +0.125]:
    xs = [
        -0.125, -0.098, -0.074, -0.064, -0.056, -0.025,
        0.000,
        0.025, 0.056, 0.064, 0.074, 0.098, 0.125,
    ]
    col_mats = [
        "cloth",        # -0.125 .. -0.098
        "stripe-red",   # -0.098 .. -0.074 (left crimson band)
        "cloth",        # -0.074 .. -0.064
        "stripe-blue",  # -0.064 .. -0.056 (left navy pinstripe)
        "cloth",        # -0.056 .. -0.025
        "cloth",        # -0.025 ..  0.000
        "cloth",        #  0.000 ..  0.025
        "cloth",        #  0.025 ..  0.056
        "stripe-blue",  #  0.056 ..  0.064 (right navy pinstripe)
        "cloth",        #  0.064 ..  0.074
        "stripe-red",   #  0.074 ..  0.098 (right crimson band)
        "cloth",        #  0.098 ..  0.125
    ]

    # Plumper, softer S-fold centreline in (y, z) with rounded bends (never sharp cardboard creases!).
    spine_yz = [
        # Bottom layer (front -> back)
        (0.008,  0.090),
        (0.009,  0.032),
        (0.010, -0.034),
        (0.014, -0.082),
        # Soft rounded back fold bend turning up into middle layer
        (0.024, -0.098),
        (0.036, -0.097),
        (0.044, -0.082),
        # Middle layer (back -> front, slightly pillowed)
        (0.048, -0.028),
        (0.051,  0.034),
        (0.056,  0.082),
        # Soft rounded front fold bend turning up into top draped flap
        (0.067,  0.098),
        (0.081,  0.096),
        (0.090,  0.080),
        # Top draped flap sweeping gently back with soft organic pillow & slight forward tilt
        (0.100,  0.034),
        (0.106, -0.020),
        (0.100, -0.070),
        (0.084, -0.092),
    ]

    half_t = 0.0072
    n_s = len(spine_yz)
    n_x = len(xs)

    upper = []
    lower = []
    for idx, (sy, sz) in enumerate(spine_yz):
        y_prev, z_prev = spine_yz[max(0, idx - 1)]
        y_next, z_next = spine_yz[min(n_s - 1, idx + 1)]
        dy, dz = y_next - y_prev, z_next - z_prev
        ln = math.hypot(dy, dz) or 1.0
        ny, nz = dz / ln, -dy / ln

        # Slight casual twist & organic drape asymmetry on the top draped flap so it looks like
        # freshly tossed pub linen rather than a rigid geometric extrusion!
        flap_w = max(0.0, (idx - 10) / 6.0)
        row_u = []
        row_l = []
        for x in xs:
            u = x / 0.125  # -1..+1
            arch = 0.0075 * (1.0 - u * u) * math.sin(math.pi * idx / (n_s - 1))
            ripple = 0.0024 * math.sin(math.pi * 1.5 * u + idx * 0.45) * (0.35 + 0.65 * flap_w)
            corner_droop = -0.0085 * flap_w * max(0.0, u - 0.15) ** 1.4
            z_skew = 0.011 * flap_w * u + 0.003 * math.cos(math.pi * u) * (1 if idx > 9 else -0.4)
            x_flare = x * (1.0 + 0.035 * flap_w)
            y_c = sy + arch + ripple + corner_droop
            z_c = sz + z_skew
            yu = max(0.0, y_c + ny * half_t)
            zu = z_c + nz * half_t
            yl = max(0.0, y_c - ny * half_t)
            zl = z_c - nz * half_t
            row_u.append(bm.verts.new(blender((x_flare, yu, zu))))
            row_l.append(bm.verts.new(blender((x_flare, yl, zl))))
        upper.append(row_u)
        lower.append(row_l)

    all_faces = []
    for iseg in range(n_s - 1):
        # Transverse woven crimson border hem near the top hem & bottom hem!
        is_hem = iseg in (0, 14)
        for ix in range(n_x - 1):
            part = "stripe-red" if (is_hem and col_mats[ix] == "cloth") else col_mats[ix]
            # Shade the recessed inner fold slightly for crisp visual separation.
            if part == "cloth" and 4 <= iseg <= 8:
                part = "cloth-shade"
            slot = _slot(body, part)
            f1 = bm.faces.new((upper[iseg][ix], upper[iseg][ix + 1], upper[iseg + 1][ix + 1], upper[iseg + 1][ix]))
            f2 = bm.faces.new((lower[iseg][ix], lower[iseg + 1][ix], lower[iseg + 1][ix + 1], lower[iseg][ix + 1]))
            for f in (f1, f2):
                f.material_index = slot
                # Flat shading matches STYLE.md's hard two-tone toon look cleanly!
                f.smooth = False
                all_faces.append(f)

    # Close left & right selvedge edges
    s_edge = _slot(body, "cloth")
    for iseg in range(n_s - 1):
        f_l = bm.faces.new((lower[iseg][0], upper[iseg][0], upper[iseg + 1][0], lower[iseg + 1][0]))
        f_r = bm.faces.new((upper[iseg][-1], lower[iseg][-1], lower[iseg + 1][-1], upper[iseg + 1][-1]))
        for f in (f_l, f_r):
            f.material_index = s_edge
            f.smooth = False
            all_faces.append(f)

    # Close start & end hems
    for ix in range(n_x - 1):
        slot = _slot(body, col_mats[ix])
        f_s = bm.faces.new((lower[0][ix], lower[0][ix + 1], upper[0][ix + 1], upper[0][ix]))
        f_e = bm.faces.new((upper[-1][ix], upper[-1][ix + 1], lower[-1][ix + 1], lower[-1][ix]))
        for f in (f_s, f_e):
            f.material_index = slot
            f.smooth = False
            all_faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=all_faces)

    # Small woven hanging loop tucked cleanly out of the top-left rear corner (authentic tea towel detail!).
    loop_pts = [
        (-0.118, 0.086, -0.092),
        (-0.132, 0.084, -0.104),
        (-0.138, 0.080, -0.092),
        (-0.128, 0.082, -0.078),
        (-0.116, 0.087, -0.084),
    ]
    tube(body, loop_pts, 0.0032, "stripe-blue", sides=5)

    return body


def main() -> None:
    args = arguments("Build the folded striped pub bar cloth prop (object/bar-cloth).")
    empty_scene()
    obj = build().finish("bar-cloth")
    # Snap lowest vertex cleanly to y = 0 (Blender z = 0)
    min_z = min(v.co.z for v in obj.data.vertices)
    if abs(min_z) > 1e-4:
        for v in obj.data.vertices:
            v.co.z -= min_z
        obj.data.update()
    anchor("anchor_grip", (0.0, 0.052, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"bar-cloth: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.28)
        centre = blender((0.0, 0.055, 0.0))
        cam = camera("above", centre + blender((0.0, 0.90, 1.05)), centre, ortho=0.32)
        obj.rotation_euler = (0.0, 0.0, math.radians(-26))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
