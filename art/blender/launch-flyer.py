"""Bark Anthony's gig launch flyer, object/launch-flyer (#950): pinned flat on a wall, reading
"BARK ANTHONY - NEW SINGLE LAUNCH - TONIGHT - THE HOLDING PEN" in Bebas Neue lettering on warm
flyer paper with a dark-ink headline banner, poster-red TONIGHT ribbon, sign-gold accent rules,
subtle corner lift, and two red drawing pins, plus `anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0, straddling z = 0
so it pins flat onto any wall or noticeboard `place_*`), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/launch-flyer.py -- \\
        --out frontend/public/models/objects/launch-flyer.glb \\
        [--previews docs/screenshots/blender/launch-flyer]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, lettering, prism
from lib.palette import material
from lib.props import placed

# STYLE.md indie-dusk gig poster palette.
COLOURS = {
    "paper": "#D9CDB4",       # STYLE.md Accents: Flyer paper
    "paper-back": "#C5B9A0",  # Slightly darker reverse parchment
    "ink": "#2A1C1A",         # STYLE.md Ink: header banner & print ink
    "headline": "#C8483B",    # STYLE.md Accents: Poster red ribbon & drawing pins
    "gold": "#E3C58A",        # STYLE.md Light: Sign gold accent text & rules
    "cream": "#EFECE4",       # Crisp warm cream headline lettering
    "pin-metal": "#CFC9BE",   # Silver drawing-pin rim
}

#: Poster envelope (0.30 m wide x 0.40 m tall, standing on y = 0, pinned flat at z = 0).
WIDTH = 0.300
HEIGHT = 0.400


def _flyer_lettering(
    body: Body,
    text: str,
    part: str,
    height: float,
    x: float,
    y: float,
    z: float,
    spacing: float = 1.04,
) -> None:
    """Adds crisp, untouched flat Bebas Neue lettering centred at (x, y, z) facing +Z."""
    lettering(
        body,
        text,
        part,
        height,
        place=placed(move=(x, y, z)),
        spacing=spacing,
        depth=0.0,
    )


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    hw = WIDTH / 2.0
    # 1. Main flyer paper sheet straddling z = 0 (-0.0018..+0.0022) so it pins flat against a wall
    # Slight bevelled outer border on the paper sheet
    block(body, (-hw, 0.0, -0.0018), (hw, HEIGHT, 0.0022), "paper", chamfer=0.0008)

    # Graphic dark-ink inset frame border (top, bottom, left, right thin ink rules)
    fw = 0.006
    m = 0.014
    z_band = 0.0028
    block(body, (-hw + m, HEIGHT - m - fw, 0.0020), (hw - m, HEIGHT - m, z_band), "ink", chamfer=0.0003)
    block(body, (-hw + m, m, 0.0020), (hw - m, m + fw, z_band), "ink", chamfer=0.0003)
    block(body, (-hw + m, m, 0.0020), (-hw + m + fw, HEIGHT - m, z_band), "ink", chamfer=0.0003)
    block(body, (hw - m - fw, m, 0.0020), (hw - m, HEIGHT - m, z_band), "ink", chamfer=0.0003)

    # 2. Bold dark-ink top headline banner for "BARK ANTHONY" (y = 0.285..0.370)
    block(body, (-hw + m + 0.006, 0.286, 0.0022), (hw - m - 0.006, 0.368, 0.0036), "ink", chamfer=0.0006)
    # Sign-gold thin accent rule right beneath the headline banner
    block(body, (-hw + m + 0.012, 0.274, 0.0022), (hw - m - 0.012, 0.281, 0.0034), "gold", chamfer=0.0003)

    # 3. Bold poster-red middle ribbon banner for "TONIGHT" (y = 0.130..0.200)
    block(body, (-hw + m + 0.006, 0.132, 0.0022), (hw - m - 0.006, 0.198, 0.0036), "headline", chamfer=0.0006)
    # Sign-gold star/diamond accent dots flanking "TONIGHT"
    for sx in (-0.098, 0.098):
        star = [(sx, 0.165 + 0.012), (sx + 0.010, 0.165), (sx, 0.165 - 0.012), (sx - 0.010, 0.165)]
        prism(body, star, 0.0032, 0.0046, "gold")

    # Subtle poster-red rule separating "THE HOLDING PEN" from bottom border
    block(body, (-hw + m + 0.022, 0.044, 0.0022), (hw - m - 0.022, 0.050, 0.0034), "headline", chamfer=0.0003)

    # 4. Four crisp lines of Bebas Neue gig-flyer copy (exact wording from issue #950!)
    # Line 1: BARK ANTHONY
    _flyer_lettering(body, "BARK ANTHONY", "cream", 0.039, 0.0, 0.327, 0.0044, spacing=1.02)
    # Line 2: NEW SINGLE LAUNCH
    _flyer_lettering(body, "NEW SINGLE LAUNCH", "ink", 0.028, 0.0, 0.236, 0.0038, spacing=1.02)
    # Line 3: TONIGHT
    _flyer_lettering(body, "TONIGHT", "gold", 0.042, 0.0, 0.165, 0.0044, spacing=1.10)
    # Line 4: THE HOLDING PEN
    _flyer_lettering(body, "THE HOLDING PEN", "ink", 0.032, 0.0, 0.088, 0.0038, spacing=1.04)

    # 5. Two chunky poster-red drawing pins pinning the top corners flat to the wall!
    for px in (-hw + 0.022, hw - 0.022):
        py = HEIGHT - 0.022
        ellipsoid(body, (px, py, 0.0045), (0.0105, 0.0105, 0.0040), "pin-metal", segs=8, rings=2)
        ellipsoid(body, (px, py, 0.0072), (0.0085, 0.0085, 0.0042), "headline", segs=8, rings=3)

    return body


def main() -> None:
    args = arguments("Build Bark Anthony's gig launch flyer (object/launch-flyer).")
    empty_scene()
    obj = build().finish("launch-flyer")
    anchor("anchor_grip", (0.0, HEIGHT * 0.45, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"launch-flyer: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import REPO, SCENE_HEIGHT, SCENE_WIDTH, camera, ground, inventory, render, stage, toon, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.46)
        fl.hide_render = True
        inventory(obj, folder)
        # In-scene shot pinned flat on a wall (`place_noticeboard` in `scene/co-op`)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models/scenes/co-op.glb"))
        imported = set(bpy.data.objects) - before
        for mat in bpy.data.materials:
            if mat.node_tree and any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                toon(mat)
        place_anchor = next(o for o in imported if o.name == "place_noticeboard")
        obj.matrix_world = place_anchor.matrix_world.copy()
        loc = place_anchor.matrix_world.translation
        cam_wall = camera("wall-closeup", loc + blender((0.0, 0.18, 1.85)), loc + blender((0.0, 0.18, 0.0)), ortho=1.15)
        render(os.path.join(folder, "scene-wall.png"), cam_wall, SCENE_WIDTH // 2, SCENE_HEIGHT // 2)


if __name__ == "__main__":
    main()
