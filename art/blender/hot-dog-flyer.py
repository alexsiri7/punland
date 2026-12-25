"""Gordon Ram-sey's flyer for his new dish, object/hot-dog-flyer: pinned flat on the kitchen's
tiles, reading "THE HOT DOG" in Bebas Neue under a picture of it, on warm flyer paper with a
poster-red band and two drawing pins, plus `anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0, straddling z = 0
so it pins flat onto any wall or noticeboard `place_*`), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/hot-dog-flyer.py -- \\
        --out frontend/public/models/objects/hot-dog-flyer.glb \\
        [--previews docs/screenshots/blender/hot-dog-flyer]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, lettering, pipe
from lib.palette import material
from lib.props import placed

# STYLE.md accents: flyer paper, poster red, sign gold, ink.
COLOURS = {
    "paper": "#D9CDB4",
    "ink": "#2A1C1A",
    "headline": "#C8483B",
    "gold": "#E3C58A",
    "cream": "#EFECE4",
    "bun": "#D59A4C",
    "bun-dark": "#A86A2C",
    "sausage": "#A8432F",
    "mustard": "#EBC04A",
    "pin-metal": "#CFC9BE",
}

WIDTH = 0.320
HEIGHT = 0.420


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    hw = WIDTH / 2.0
    block(body, (-hw, 0.0, -0.0018), (hw, HEIGHT, 0.0022), "paper", chamfer=0.0008)
    m, fw = 0.013, 0.006
    for low, high in (
        ((-hw + m, HEIGHT - m - fw), (hw - m, HEIGHT - m)),
        ((-hw + m, m), (hw - m, m + fw)),
        ((-hw + m, m), (-hw + m + fw, HEIGHT - m)),
        ((hw - m - fw, m), (hw - m, HEIGHT - m)),
    ):
        block(body, (*low, 0.0020), (*high, 0.0028), "ink", chamfer=0.0003)

    # THE, over a long hot dog that runs off its bun at both ends, over HOT DOG on a red band.
    lettering(body, "THE", "ink", 0.062, place=placed(move=(0.0, 0.347, 0.0036)), spacing=1.10)
    y = 0.222
    ellipsoid(body, (0.0, y - 0.020, 0.0030), (0.105, 0.030, 0.0050), "bun-dark", segs=12, rings=5)
    pipe(
        body,
        [(-0.134, y + 0.004, 0.0062), (-0.115, y - 0.004, 0.0066), (0.0, y - 0.010, 0.0070), (0.115, y - 0.004, 0.0066), (0.134, y + 0.004, 0.0062)],
        [0.007, 0.0115, 0.0125, 0.0115, 0.007],
        "sausage",
        sides=7,
    )
    ellipsoid(body, (0.0, y + 0.016, 0.0030), (0.100, 0.024, 0.0052), "bun", segs=12, rings=5)
    zig = [(-0.100 + 0.025 * k, y - 0.010 + (0.0055 if k % 2 else -0.0055), 0.0200) for k in range(9)]
    pipe(body, zig, 0.0026, "mustard", sides=5)
    block(body, (-hw + m + 0.010, 0.046, 0.0022), (hw - m - 0.010, 0.150, 0.0036), "headline", chamfer=0.0006)
    lettering(body, "HOT DOG", "cream", 0.070, place=placed(move=(0.0, 0.098, 0.0044)), spacing=1.04)

    for px in (-hw + 0.022, hw - 0.022):
        py = HEIGHT - 0.022
        ellipsoid(body, (px, py, 0.0045), (0.0105, 0.0105, 0.0040), "pin-metal", segs=8, rings=2)
        ellipsoid(body, (px, py, 0.0072), (0.0085, 0.0085, 0.0042), "headline", segs=8, rings=3)
    return body


def main() -> None:
    args = arguments("Build Gordon's hot dog flyer (object/hot-dog-flyer).")
    empty_scene()
    obj = build().finish("hot-dog-flyer")
    # The picture's rounded shapes stop inside the paper, so nothing shows through its back (Blender's +Y is glTF's -Z).
    for vertex in obj.data.vertices:
        if vertex.co.y > 0.0018:
            vertex.co.y = 0.0
    anchor("anchor_grip", (0.0, HEIGHT * 0.45, 0.0))
    print(f"hot-dog-flyer: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import REPO, SCENE_HEIGHT, SCENE_WIDTH, camera, ground, inventory, render, stage, toon, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 0.46)
        floor.hide_render = True
        inventory(obj, folder)
        # Pinned on the kitchen's tiles (`place_kitchen-wall`).
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models/scenes/kitchen.glb"))
        imported = set(bpy.data.objects) - before
        for mat in bpy.data.materials:
            if mat.node_tree and any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                toon(mat)
        wall = next(o for o in imported if o.name == "place_kitchen-wall")
        obj.matrix_world = wall.matrix_world.copy()
        at = wall.matrix_world.translation
        shot = camera("wall-closeup", at + blender((0.0, 0.20, 1.6)), at + blender((0.0, 0.20, 0.0)), ortho=1.6)
        render(os.path.join(folder, "scene-wall.png"), shot, SCENE_WIDTH // 2, SCENE_HEIGHT // 2)


if __name__ == "__main__":
    main()
