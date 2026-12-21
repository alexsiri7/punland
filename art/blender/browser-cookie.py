"""Browser Cookie, object/browser-cookie: a warm, chunky chocolate-chip cookie accepted from
the Girl-Scout Cookie Badger on the Cookie-Bridge in the Online World, landing deadpan in
Paws's real inventory. Faceted biscuit disc with irregular baked-edge scallops, dome rise,
chunky dark-chocolate chips nestled into top & rim, and toasted crumb accents. ~0.18 m wide.

    blender -b --factory-startup --python art/blender/browser-cookie.py -- \\
        --out frontend/public/models/objects/browser-cookie.glb \\
        [--previews docs/screenshots/blender/browser-cookie]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.online import ellipsoid
from lib.palette import material
from lib.props import rest

COLOURS = {
    "dough": "#C99A54",       # warm baked golden biscuit (STYLE.md lamp amber)
    "dough-edge": "#A8743B",  # toasted outer baked crust
    "dough-top": "#D8AA64",   # sunlit biscuit crown highlight
    "chip": "#3B281B",        # rich dark chocolate chip
    "chip-gloss": "#5A332D",  # subtle warm cocoa facet
    "crumb": "#E3C58A",       # crisp golden crumb highlight
}


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    bm = body.bm

    # Irregular scalloped baked cookie biscuit (18-sided lobed disc, slightly domed on top)
    segs = 18
    r_base = 0.088
    rings = [
        (0.000, 0.78, 0.015),
        (0.010, 0.98, 0.045),
        (0.022, 1.00, 0.050),
        (0.032, 0.88, 0.030),
        (0.039, 0.56, 0.015),
    ]
    mesh_rings = []
    for y, r_mult, wobble in rings:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            # Organic lumpy hand-baked cookie outline
            r = r_base * r_mult * (1.0 + wobble * (math.sin(3 * a + 0.4) * 0.6 + math.cos(5 * a - 0.8) * 0.4))
            ring.append(bm.verts.new(blender((r * math.cos(a), y, r * math.sin(a)))))
        mesh_rings.append(ring)

    bot_v = bm.verts.new(blender((0.0, 0.0, 0.0)))
    top_v = bm.verts.new(blender((0.0, 0.042, 0.0)))

    body.slots.extend(["dough-edge", "dough", "dough-top"])
    slot_edge = body.slots.index("dough-edge")
    slot_dough = body.slots.index("dough")
    slot_top = body.slots.index("dough-top")

    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((bot_v, mesh_rings[0][j], mesh_rings[0][i]))
        f.material_index = slot_edge
        faces.append(f)

    for idx, (r0, r1) in enumerate(zip(mesh_rings, mesh_rings[1:])):
        slot = slot_edge if idx < 2 else (slot_dough if idx == 2 else slot_top)
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = slot
            f.smooth = False
            faces.append(f)

    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((mesh_rings[-1][i], mesh_rings[-1][j], top_v))
        f.material_index = slot_top
        f.smooth = False
        faces.append(f)

    import bmesh
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Chunky faceted chocolate chips nestled into the cookie dome & rim
    chips = (
        (-0.034, 0.038, -0.022, 0.015, 0.009, "chip"),
        (0.026, 0.039, -0.030, 0.014, 0.009, "chip-gloss"),
        (0.004, 0.042, 0.006, 0.016, 0.010, "chip"),
        (-0.048, 0.033, 0.028, 0.013, 0.008, "chip"),
        (0.046, 0.034, 0.022, 0.014, 0.008, "chip"),
        (-0.008, 0.036, 0.052, 0.013, 0.008, "chip-gloss"),
        (0.010, 0.033, -0.060, 0.012, 0.008, "chip"),
        (-0.066, 0.026, -0.014, 0.011, 0.007, "chip"),
        (0.064, 0.025, -0.018, 0.011, 0.007, "chip-gloss"),
    )
    for cx, cy, cz, r_xz, r_y, col in chips:
        ellipsoid(body, (cx, cy, cz), (r_xz, r_y, r_xz * 0.92), col, segs=6, rings=3, smooth=False)

    # Tiny warm toasted crumb/sugar flecks
    for cx, cy, cz in ((-0.020, 0.040, 0.028), (0.032, 0.038, 0.000), (-0.016, 0.038, -0.044)):
        ellipsoid(body, (cx, cy, cz), (0.006, 0.003, 0.006), "crumb", segs=5, rings=2, smooth=False)

    return body


def main() -> None:
    args = arguments("Build Browser Cookie (object/browser-cookie).")
    empty_scene()
    obj = build().finish("browser-cookie")
    rest(obj)
    anchor("anchor_grip", (0.0, 0.02, 0.0))
    print(f"browser-cookie: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 0.24, "feed")


if __name__ == "__main__":
    main()
