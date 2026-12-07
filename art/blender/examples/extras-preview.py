"""CPU preview renders of character glbs (#584): renders a side-by-side lineup of all named
character glbs (`lineup.png`) plus an individual 3-angle turnaround (`<out>/<id>/turnaround.png`)
for each one, using Cycles on the CPU (never EEVEE). Not shipped.

    timeout 900 blender -b --factory-startup --python art/blender/examples/extras-preview.py -- \\
        --models frontend/public/models/characters/extra-leek.glb,... \\
        --out docs/screenshots/blender/extras
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

SIZE = 380


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True, help="comma-separated character glb paths")
    parser.add_argument("--out", required=True, help="output folder")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])


def setup_cycles(width: int, height: int) -> bpy.types.Object:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("backdrop")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.04, 0.04, 0.06, 1.0)
    bg.inputs["Strength"].default_value = 0.6
    scene.world = world

    sun_data = bpy.data.lights.new("key", "SUN")
    sun_data.energy = 2.6
    sun_data.angle = 0.02
    sun = bpy.data.objects.new("key", sun_data)
    sun.rotation_euler = Vector((6, 2, -9)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)

    bpy.ops.mesh.primitive_plane_add(size=18.0)
    ground = bpy.context.object
    gmat = bpy.data.materials.new("_ground")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.16, 0.15, 0.18, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    ground.data.materials.append(gmat)

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def strip(paths: list[str], path: str) -> None:
    images = [bpy.data.images.load(p) for p in paths]
    w, h = images[0].size
    out = bpy.data.images.new("strip", w * len(images), h)
    rows = []
    for y in range(h):
        for image in images:
            px = image.pixels
            rows.extend(px[(y * w) * 4 : (y * w + w) * 4])
    out.pixels = rows
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()


def pose_idle(objs) -> None:
    """Switch imported rigs to their `idle` action at frame 0 (glTF import defaults to the first
    alphabetical action, `bass`)."""
    for o in objs:
        if o.type == "ARMATURE" and o.animation_data:
            idle = next((a for a in bpy.data.actions if a.name == "idle" or a.name.startswith("idle.")), None)
            if idle is not None:
                o.animation_data.action = idle
                if getattr(idle, "slots", None):
                    o.animation_data.action_slot = idle.slots[0]
            else:
                o.animation_data.action = None
    bpy.context.scene.frame_set(0)


def main() -> None:
    opts = args()
    models = [os.path.abspath(m.strip()) for m in opts.models.split(",") if m.strip()]
    out = os.path.abspath(opts.out)
    os.makedirs(out, exist_ok=True)

    # 1. Group lineup render showing all extras side by side!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = setup_cycles(1440, 560)
    spacing = 0.72
    start_x = -0.5 * (len(models) - 1) * spacing
    for i, path in enumerate(models):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        added = set(bpy.data.objects) - before
        pose_idle(added)
        roots = [o for o in added if o.parent is None]
        for r in roots:
            r.location.x += start_x + i * spacing
            r.rotation_euler.z = math.radians(-18 if i % 2 == 0 else 18)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = len(models) * spacing + 0.85
    target = Vector((0.0, 0.0, 0.80))
    cam.location = target + Vector((0.0, -5.0, 0.45))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = os.path.join(out, "lineup.png")
    bpy.ops.render.render(write_still=True)

    # 2. Individual front / 3/4 / back turnaround strip for each extra.
    for path in models:
        name = os.path.splitext(os.path.basename(path))[0]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=path)
        pose_idle(bpy.data.objects)
        roots = [o for o in bpy.data.objects if o.parent is None]
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        height = max((o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box)
        cam = setup_cycles(SIZE, SIZE)
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = height * 1.18
        target = Vector((0.0, 0.0, height * 0.50))
        cam.location = target + Vector((0.0, -4.0, height * 0.14))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        tmp = []
        for idx, deg in enumerate((0, 38, 180)):
            rad = math.radians(deg)
            cam.location = target + Vector((4.0 * math.sin(rad), -4.0 * math.cos(rad), height * 0.14))
            cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(out, f".{name}-{idx}.png")
            bpy.context.scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tmp.append(p)
        strip(tmp, os.path.join(out, f"{name}.png"))
        for p in tmp:
            os.remove(p)


if __name__ == "__main__":
    main()
