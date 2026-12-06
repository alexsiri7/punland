"""Folded striped pub bar cloth / tea towel prop, object/bar-cloth (Act 2 table wiping).
A softly folded cream cotton tea towel draped in a clean S-fold with woven crimson and dusk-navy
stripes painted directly onto the cloth mesh (zero floating geometry), slightly angled forward
so the striped fabric reads clearly at 64 px in a bag tile and when held.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip`.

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
from lib.preview import ground, stage, turnaround

# STYLE.md indie-dusk pub tea-towel palette
COLOURS = {
    "cloth": "#EDE5D5",       # cream woven cotton
    "cloth-shade": "#D4C9B4", # inner fold cotton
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

    # Single continuous folded-and-draped striped tea towel (swept thick ribbon along an S-fold
    # profile in YZ, extruded across X with banded stripe columns so stripes conform 100% flush!)
    # X columns define exact woven stripe positions across width [-0.125 .. +0.125]:
    xs = [
        -0.125, -0.098, -0.074, -0.064, -0.056, -0.025,
        0.000,
        0.025, 0.056, 0.064, 0.074, 0.098, 0.125,
    ]
    # Material name for each X column span between xs[i] and xs[i+1]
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

    # S-fold centreline in (y, z) resting cleanly on y = 0, gently pitched/puffed so the top draped
    # fold slopes slightly forward toward +Z — making the striped cloth super readable from front & 3/4!
    spine_yz = [
        # Bottom layer (front -> back)
        (0.008,  0.088),
        (0.010,  0.030),
        (0.011, -0.035),
        (0.014, -0.086),
        # Back rounded fold crease turning up into middle layer
        (0.027, -0.098),
        (0.040, -0.084),
        # Middle layer (back -> front, slightly rising)
        (0.044, -0.030),
        (0.048,  0.035),
        (0.052,  0.086),
        # Front rounded fold crease turning up into top draped flap
        (0.068,  0.096),
        (0.084,  0.082),
        # Top draped flap sweeping gently back & slightly arched (like a neatly folded bar cloth)
        (0.096,  0.035),
        (0.104, -0.020),
        (0.102, -0.072),
        (0.086, -0.092),
    ]

    half_t = 0.0075
    n_s = len(spine_yz)
    n_x = len(xs)

    # Compute smooth normals along the 2D spine to thicken the cloth ribbon cleanly
    upper = []  # [is][ix]
    lower = []  # [is][ix]
    for idx, (sy, sz) in enumerate(spine_yz):
        y_prev, z_prev = spine_yz[max(0, idx - 1)]
        y_next, z_next = spine_yz[min(n_s - 1, idx + 1)]
        dy, dz = y_next - y_prev, z_next - z_prev
        ln = math.hypot(dy, dz) or 1.0
        # Perpendicular outward normal in (y, z)
        ny, nz = dz / ln, -dy / ln
        # Ensure consistent thickness around the S-curve
        row_u = []
        row_l = []
        for ix, x in enumerate(xs):
            u = x / 0.125  # -1..+1
            # Subtle organic fabric arch across width so it feels soft, never stiff!
            arch = 0.006 * (1.0 - u * u) * math.sin(math.pi * idx / (n_s - 1))
            y_c = sy + arch
            z_c = sz + 0.003 * math.cos(math.pi * u) * (1 if idx > 8 else -0.5)
            yu = max(0.0, y_c + ny * half_t)
            zu = z_c + nz * half_t
            yl = max(0.0, y_c - ny * half_t)
            zl = z_c - nz * half_t
            row_u.append(bm.verts.new(blender((x, yu, zu))))
            row_l.append(bm.verts.new(blender((x, yl, zl))))
        upper.append(row_u)
        lower.append(row_l)

    all_faces = []
    for iseg in range(n_s - 1):
        # Also weave a subtle transverse crimson border hem near the top front crease & ends!
        is_hem = iseg in (0, 12)
        for ix in range(n_x - 1):
            part = "stripe-red" if (is_hem and col_mats[ix] == "cloth") else col_mats[ix]
            # Slightly shade the inner hidden fold cream to give soft layered contrast
            if part == "cloth" and 3 <= iseg <= 7:
                part = "cloth-shade"
            slot = _slot(body, part)
            f1 = bm.faces.new((upper[iseg][ix], upper[iseg][ix + 1], upper[iseg + 1][ix + 1], upper[iseg + 1][ix]))
            f2 = bm.faces.new((lower[iseg][ix], lower[iseg + 1][ix], lower[iseg + 1][ix + 1], lower[iseg][ix + 1]))
            for f in (f1, f2):
                f.material_index = slot
                f.smooth = True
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
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.28)


if __name__ == "__main__":
    main()
