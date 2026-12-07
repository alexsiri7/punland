"""CPU preview renders of a built object prop (#584), from its glb as the game loads it:
if the prop has `state_*` child nodes, renders a strip `<out>/states.png` showing each state
in order (full -> half/some -> empty), plus `<out>/turnaround.png` (front, three-quarter, above).
Otherwise renders `<out>/turnaround.png`. Rendered by Cycles on the CPU with a crisp upper-left
key light (never EEVEE), so it needs no GPU. Not shipped.

    timeout 900 blender -b --factory-startup --python art/blender/examples/prop-previews.py -- \\
        --model frontend/public/models/objects/pint.glb --out docs/screenshots/blender/objects/pint
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

SIZE = 360
STATE_ORDER = ("state_full", "state_some", "state_half", "state_empty")


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="the prop's glb")
    parser.add_argument("--out", required=True, help="the folder for turnaround.png / states.png")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])


def setup_scene(size: float) -> tuple[bpy.types.Object, bpy.types.Object]:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("backdrop")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.04, 0.04, 0.06, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    # Upper-left key light matching STYLE.md (-6, 9, 2 in glTF -> (-6, -2, 9) in Blender).
    sun_data = bpy.data.lights.new("key", "SUN")
    sun_data.energy = 2.6
    sun_data.angle = 0.02
    sun = bpy.data.objects.new("key", sun_data)
    sun.rotation_euler = (Vector((6, 2, -9))).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)

    # Subtle neutral floor disc so shadows and resting bases read clearly.
    bpy.ops.mesh.primitive_plane_add(size=max(1.2, size * 6))
    ground = bpy.context.object
    ground.name = "_ground"
    gmat = bpy.data.materials.new("_ground")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.14, 0.13, 0.16, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    ground.data.materials.append(gmat)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = size * 1.35
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam, ground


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


def aim(cam: bpy.types.Object, target: Vector, az_deg: float, el_deg: float, dist: float = 2.5) -> None:
    az, el = math.radians(az_deg), math.radians(el_deg)
    offset = Vector(
        (
            dist * math.cos(el) * math.sin(az),
            -dist * math.cos(el) * math.cos(az),
            dist * math.sin(el),
        )
    )
    cam.location = target + offset
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    opts = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(opts.model))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    xs = [(o.matrix_world @ Vector(c)).x for o in meshes for c in o.bound_box]
    ys = [(o.matrix_world @ Vector(c)).y for o in meshes for c in o.bound_box]
    zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    width = max(max(xs) - min(xs), max(ys) - min(ys))
    height = max(zs) - min(zs)
    size = max(width, height, 0.16)
    target = Vector((0.0, 0.0, height * 0.48))

    cam, _ = setup_scene(size)
    out = os.path.abspath(opts.out)
    os.makedirs(out, exist_ok=True)
    scene = bpy.context.scene

    states = [o for o in bpy.data.objects if o.name.startswith("state_")]
    states.sort(key=lambda o: STATE_ORDER.index(o.name) if o.name in STATE_ORDER else 99)

    def show_only(active: bpy.types.Object | None) -> None:
        for s in states:
            s.hide_render = active is not None and s != active

    # If the prop has states, render a side-by-side states strip (from elevated 3/4 view).
    if states:
        tmp = []
        for idx, s in enumerate(states):
            show_only(s)
            aim(cam, target, -32, 26)
            p = os.path.join(out, f".state-{idx}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tmp.append(p)
        strip(tmp, os.path.join(out, "states.png"))
        for p in tmp:
            os.remove(p)
        # Show the fullest state for the turnaround.
        show_only(states[0])

    # Render 3-angle turnaround strip (front, 3/4, high above).
    views = [(0, 14), (-38, 22), (-25, 52)]
    tmp = []
    for idx, (az, el) in enumerate(views):
        aim(cam, target, az, el)
        p = os.path.join(out, f".view-{idx}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tmp.append(p)
    strip(tmp, os.path.join(out, "turnaround.png"))
    for p in tmp:
        os.remove(p)


if __name__ == "__main__":
    main()
