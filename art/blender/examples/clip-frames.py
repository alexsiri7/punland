"""Frames of a built character's clips (#497), from its glb as the game loads it: for each clip
named, one row of `--count` frames evenly through it, seen from the front three-quarters (or `--angle`), as
`<out>/<clip>.png`. Flat colours (each material's base colour, unlit), rendered by Cycles on the
CPU, so it needs no GPU. `--with` an instrument's glb, stood `--ahead` metres in front, shows the
hands on it (docs/ARCHITECTURE.md section 8 has the distances). Not shipped.

    blender -b --factory-startup --python art/blender/examples/clip-frames.py -- \\
        --model frontend/public/models/characters/protagonist.glb --clips give,sit_down,lean \\
        --out docs/screenshots/blender/protagonist/clips
    blender -b --factory-startup --python art/blender/examples/clip-frames.py -- \\
        --model frontend/public/models/characters/kurt-cobbain.glb --clips drum \\
        --with frontend/public/models/objects/drum-kit.glb --ahead 0.40 \\
        --out docs/screenshots/blender/kurt-cobbain/clips
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

SIZE = 360


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="the character's glb")
    parser.add_argument("--clips", required=True, help="clip names, comma separated")
    parser.add_argument("--count", type=int, default=5, help="frames a clip")
    parser.add_argument("--angle", type=float, default=35, help="degrees round from the front, to its right")
    parser.add_argument("--with", dest="instrument", help="an instrument's glb to stand in front")
    parser.add_argument("--ahead", type=float, default=0.0, help="metres from the character to the instrument's origin")
    parser.add_argument("--out", required=True, help="the folder for <clip>.png")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])


def flat() -> None:
    for mat in bpy.data.materials:
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.use_nodes else None
        if bsdf:
            bsdf.inputs["Emission Color"].default_value = bsdf.inputs["Base Color"].default_value
            bsdf.inputs["Emission Strength"].default_value = 1.0


def stand(path: str, ahead: float) -> None:
    """The glb at `path` on the floor, `ahead` metres in front of the origin (glTF +Z, Blender's -Y)."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    for o in set(bpy.data.objects) - old:
        if o.parent is None:
            o.location.y -= ahead


def floor(size: float) -> None:
    """A pale ground, so where the feet are reads."""
    bpy.ops.mesh.primitive_plane_add(size=size)
    mat = bpy.data.materials.new("ground")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Emission Color"].default_value = (0.55, 0.53, 0.6, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.0
    bpy.context.object.data.materials.append(mat)


def strip(paths: list[str], path: str) -> None:
    """The pictures `paths`, side by side, as one at `path`."""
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


def main() -> None:
    opts = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(opts.model))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("worn_")]
    for o in bpy.data.objects:
        if o.name.startswith(("worn_", "carried_", "face_mouth_open")):
            o.hide_render = True
    height = max((o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box)
    if opts.instrument:
        stand(opts.instrument, opts.ahead)
    flat()
    floor(height * 4)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.world = bpy.data.worlds.new("none")
    scene.world.color = (0.12, 0.11, 0.16)
    scene.render.fps = 24
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    # From `--angle` round from the front, to the character's right (glTF +Z is the front, Blender's -Y).
    target = Vector((0.0, 0.0, height * 0.55))
    away = height * 2.0
    a = math.radians(opts.angle)
    cam.location = target + Vector((-math.sin(a) * away, -math.cos(a) * away, height * 0.15))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()

    out = os.path.abspath(opts.out)
    os.makedirs(out, exist_ok=True)
    animation = rig.animation_data or rig.animation_data_create()
    for name in opts.clips.split(","):
        action = bpy.data.actions.get(name)
        if action is None:
            print(f"{opts.model} has no clip {name!r}")
            continue
        animation.action = action
        if getattr(action, "slots", None):
            animation.action_slot = action.slots[0]
        start, end = action.frame_range
        paths = []
        for i in range(opts.count):
            frame = start + (end - start) * i / max(1, opts.count - 1)
            scene.frame_set(int(frame), subframe=frame % 1)
            path = os.path.join(out, f".{name}-{i}.png")
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            paths.append(path)
        strip(paths, os.path.join(out, f"{name}.png"))
        for path in paths:
            os.remove(path)


if __name__ == "__main__":
    main()
