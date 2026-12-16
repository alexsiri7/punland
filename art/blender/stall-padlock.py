"""A chunky padlock and hasp for the last bathroom stall door, object/stall-padlock (#950):
a heavy dark wrought-iron hinged hasp strap with four rivets and staple loop bolted flat across
the stall door edge, with a chunky vintage brass padlock and steel U-shackle hanging from the
staple, plus recessed dark-iron keyhole escutcheon.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0, straddling z = 0
so it mounts cleanly onto `place_stall-lock`), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/stall-padlock.py -- \\
        --out frontend/public/models/objects/stall-padlock.glb \\
        [--previews docs/screenshots/blender/stall-padlock]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, pipe, prism, rounded_rect
from lib.palette import material
from lib.props import placed

# STYLE.md indie-dusk + bathroom brass/iron hardware palette.
COLOURS = {
    "iron": "#26272E",       # STYLE.md Slot: heavy wrought-iron hasp & mounting plate
    "iron-mid": "#3A3C46",   # STYLE.md Slot edge: bevelled hinge barrel & staple
    "shackle": "#B8B5BE",    # Hardened brushed steel U-shackle
    "brass": "#C99A54",      # STYLE.md Lamp amber: chunky antique brass padlock body
    "brass-hi": "#E3C58A",   # STYLE.md Sign gold: bevelled brass face & rivets
    "brass-deep": "#9A6E38", # Recessed brass body ribs & trim
    "keyhole": "#141218",    # Deep dark keyhole slot
}


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Wrought-iron hasp assembly mounted flat at z = -0.004..+0.010, y = 0.145..0.225
    hy = 0.184
    # Left hinged mounting leaf bolted to the door stile (x = -0.105..-0.025)
    block(body, (-0.105, hy - 0.036, -0.004), (-0.026, hy + 0.036, 0.008), "iron", chamfer=0.003)
    # Hinge knuckle barrel joining left mounting plate to swinging hasp strap
    block(body, (-0.030, hy - 0.038, -0.002), (-0.016, hy + 0.038, 0.016), "iron-mid", chamfer=0.003)
    # Right staple mounting backplate bolted to the door jamb (x = +0.024..+0.095)
    block(body, (0.022, hy - 0.036, -0.004), (0.096, hy + 0.036, 0.007), "iron", chamfer=0.003)
    # Swinging iron hasp strap bridging across the gap & over the staple loop
    block(body, (-0.022, hy - 0.026, 0.008), (0.088, hy + 0.026, 0.018), "iron-mid", chamfer=0.003)
    # Four chunky round brass mounting rivets/screws on the left & right mounting plates
    for rx, ry in ((-0.086, hy + 0.020), (-0.086, hy - 0.020), (-0.048, hy + 0.020), (-0.048, hy - 0.020), (0.080, hy + 0.020), (0.080, hy - 0.020)):
        ellipsoid(body, (rx, ry, 0.008), (0.0065, 0.0065, 0.0045), "brass-hi", segs=6, rings=3)

    # Projecting U-shaped wrought-iron staple loop sticking out +Z through the hasp strap
    staple_x = 0.032
    staple_pts = [
        (staple_x, hy - 0.016, 0.004),
        (staple_x, hy - 0.018, 0.038),
        (staple_x, hy, 0.050),
        (staple_x, hy + 0.018, 0.038),
        (staple_x, hy + 0.016, 0.004),
    ]
    pipe(body, staple_pts, 0.0062, "iron", sides=6, closed=False)

    # 2. Heavy steel U-shackle looping cleanly through the iron staple and down into the padlock body
    pad_x = 0.012
    pad_z = 0.030
    shackle_pts = []
    # Right leg rising from padlock shoulder (y = 0.105) up into top arch (y = 0.190) and back down left leg
    shackle_pts.append((pad_x + 0.030, 0.102, pad_z))
    shackle_pts.append((pad_x + 0.030, 0.150, pad_z))
    for k in range(9):
        a = math.pi * k / 8.0
        shackle_pts.append((pad_x + 0.030 * math.cos(a), 0.152 + 0.036 * math.sin(a), pad_z))
    shackle_pts.append((pad_x - 0.030, 0.102, pad_z))
    pipe(body, shackle_pts, 0.0095, "shackle", sides=8, closed=False)

    # 3. Chunky vintage bevelled brass padlock body resting cleanly at y = 0.000..0.114
    body_outline = rounded_rect(0.054, 0.056, 0.014, segs=2)
    p_body = placed(move=(pad_x, 0.056, pad_z))
    prism(body, body_outline, -0.022, 0.022, "brass", place=p_body, bevel=0.006)
    # Recessed brass front face medallion plate (bright gold)
    face_outline = rounded_rect(0.042, 0.044, 0.010, segs=2)
    prism(body, face_outline, 0.020, 0.025, "brass-hi", place=p_body, bevel=0.002)
    # Twin horizontal heavy dark-brass bumper ribs wrapping the body sides
    for ry in (-0.028, 0.028):
        block(body, (pad_x - 0.057, 0.056 + ry - 0.006, pad_z - 0.018), (pad_x + 0.057, 0.056 + ry + 0.006, pad_z + 0.018), "brass-deep", chamfer=0.002)
    # Four tiny corner iron rivets on the brass front face
    for rx in (-0.031, 0.031):
        for ry in (-0.033, 0.033):
            ellipsoid(body, (pad_x + rx, 0.056 + ry, pad_z + 0.025), (0.0042, 0.0042, 0.0028), "iron-mid", segs=6, rings=2)

    # 4. Crisp dark wrought-iron keyhole escutcheon & classic keyhole slot right on the front face!
    esc_outline = rounded_rect(0.018, 0.024, 0.008, segs=2)
    prism(body, esc_outline, 0.024, 0.028, "iron", place=p_body, bevel=0.0015)
    # Classic keyhole silhouette: round upper bore + tapered lower blade slot
    ellipsoid(body, (pad_x, 0.064, pad_z + 0.0285), (0.0080, 0.0080, 0.0020), "keyhole", segs=8, rings=2)
    key_slot = [(-0.0042, 0.006), (0.0042, 0.006), (0.0064, -0.015), (-0.0064, -0.015)]
    prism(body, key_slot, 0.027, 0.0305, "keyhole", place=p_body)

    return body


def main() -> None:
    args = arguments("Build the chunky brass padlock and iron hasp for the stall door (object/stall-padlock).")
    empty_scene()
    obj = build().finish("stall-padlock")
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"stall-padlock: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        import bpy

        from lib.build import blender
        from lib.preview import REPO, SCENE_HEIGHT, SCENE_WIDTH, camera, ground, render, stage, toon, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.28)
        # In-scene shot mounted on `place_stall-lock` on the last stall door in `scene/bathroom`
        fl.hide_render = True
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models/scenes/bathroom.glb"))
        imported = set(bpy.data.objects) - before
        for mat in bpy.data.materials:
            if mat.node_tree and any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                toon(mat)
        for o in imported:
            if o.name.startswith("hit_last-stall-open") or (o.parent and o.parent.name.startswith("hit_last-stall-open")):
                o.hide_render = True
        place_anchor = next(o for o in imported if o.name == "place_stall-lock")
        cam_main = next(o for o in imported if o.type == "CAMERA")
        obj.matrix_world = place_anchor.matrix_world.copy()
        render(os.path.join(folder, "scene-bathroom.png"), cam_main, SCENE_WIDTH, SCENE_HEIGHT)
        loc = place_anchor.matrix_world.translation
        cam_close = camera("stall-closeup", loc + blender((-0.35, 0.16, 1.55)), loc + blender((0.0, 0.12, 0.0)), ortho=0.85)
        render(os.path.join(folder, "scene-bathroom-closeup.png"), cam_close)


if __name__ == "__main__":
    main()
