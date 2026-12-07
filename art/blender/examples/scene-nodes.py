"""Previews of a built scene's seats and doors (#501), from its glb as the game loads it: from
`cam_main`, `doors.png` with every `leaf_<node>` shut (top) and turned +90 degrees about its +Y
(bottom), and `seats.png` with a red cone at each `seat_<id>`, pointing the way its sitter faces.
Flat colours (each material's base colour, unlit), rendered by Cycles on the CPU, so it needs no
GPU. Not shipped.

    blender -b --factory-startup --python art/blender/examples/scene-nodes.py -- \\
        --scene frontend/public/models/scenes/pub.glb --out docs/screenshots/blender/pub
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Quaternion, Vector

WIDTH, HEIGHT = 1280, 640


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", required=True, help="the scene's glb")
    parser.add_argument("--out", required=True, help="the folder for doors.png and seats.png")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])


def flat() -> None:
    """Every material lit by nothing but its own base colour, as a flat plate."""
    for mat in bpy.data.materials:
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.use_nodes else None
        if bsdf:
            bsdf.inputs["Emission Color"].default_value = bsdf.inputs["Base Color"].default_value
            bsdf.inputs["Emission Strength"].default_value = 1.0


def marker(name: str = "seat-marker", colour: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 1.0)) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Emission Color"].default_value = colour
    bsdf.inputs["Emission Strength"].default_value = 4.0
    return mat


def render(path: str) -> None:
    scene = bpy.context.scene
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def stack(top: str, bottom: str, path: str) -> None:
    """`top` over `bottom`, as one picture at `path`."""
    a, b = bpy.data.images.load(top), bpy.data.images.load(bottom)
    w, h = a.size
    out = bpy.data.images.new("stack", w, 2 * h)
    # Blender's pixels run from the bottom row up.
    out.pixels = list(b.pixels) + list(a.pixels)
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()


def main() -> None:
    opts = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(opts.scene))
    flat()
    scene = bpy.context.scene
    scene.camera = bpy.data.objects["cam_main"]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.world = bpy.data.worlds.new("none")
    scene.world.color = (0.0, 0.0, 0.0)
    out = os.path.abspath(opts.out)
    os.makedirs(out, exist_ok=True)

    leaves = [o for o in bpy.data.objects if o.name.startswith("leaf_")]
    if leaves:
        shut, open_ = os.path.join(out, "doors-shut.tmp.png"), os.path.join(out, "doors-open.tmp.png")
        render(shut)
        for leaf in leaves:
            # glTF's +Y is Blender's +Z, in the leaf's own frame.
            leaf.rotation_mode = "QUATERNION"
            leaf.rotation_quaternion = leaf.rotation_quaternion @ Quaternion((0, 0, 1), math.pi / 2)
        render(open_)
        stack(shut, open_, os.path.join(out, "doors.png"))
        os.remove(shut)
        os.remove(open_)
        for leaf in leaves:
            leaf.rotation_quaternion = leaf.rotation_quaternion @ Quaternion((0, 0, 1), -math.pi / 2)

    seats = [o for o in bpy.data.objects if o.name.startswith("seat_")]
    seat_cones = []
    if seats:
        red = marker("seat-marker", (1.0, 0.0, 0.0, 1.0))
        for seat in seats:
            bpy.ops.mesh.primitive_cone_add(radius1=0.06, depth=0.25, location=seat.matrix_world.translation)
            cone = bpy.context.object
            # The seat's +Z in glTF is its -Y here.
            facing = seat.matrix_world.to_3x3() @ Vector((0.0, -1.0, 0.0))
            cone.rotation_euler = facing.to_track_quat("Z", "Y").to_euler()
            cone.data.materials.append(red)
            seat_cones.append(cone)
        render(os.path.join(out, "seats.png"))

    places = [o for o in bpy.data.objects if o.name.startswith("place_")]
    if places:
        for cone in seat_cones:
            cone.hide_render = True
        teal = marker("place-marker", (0.15, 0.95, 0.80, 1.0))
        for place in places:
            loc = place.matrix_world.translation + Vector((0.0, 0.0, 0.06))
            bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=0.12, location=loc)
            puck = bpy.context.object
            puck.data.materials.append(teal)
        render(os.path.join(out, "places.png"))


if __name__ == "__main__":
    main()
