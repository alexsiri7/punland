"""Previews of the band's other instruments being played (#486): the protagonist playing each of
the `trumpet`, `bass`, `tambourine` and `bongos` clips with its object held as the game holds it
(room.ts `hold`: a two-handed object's `anchor_grip` on the holder's front, HOLD_DROP under
`anchor_back` and as far in front as that is behind, riding the chest). Not shipped; it reads the
built object glbs, so build those first.

    blender -b --factory-startup --python art/blender/examples/band-clips.py -- \\
        --out docs/screenshots/blender/band-clips
"""

import argparse
import importlib.util
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.dirname(HERE)
sys.path.insert(0, BLENDER)

from lib.build import blender, gltf  # noqa: E402
from lib.clips import clips, sit_clip  # noqa: E402
from lib.export import empty_scene  # noqa: E402
from lib.palette import material  # noqa: E402
from lib.preview import frames, ground, stage  # noqa: E402
from lib.rig import anchors, armature  # noqa: E402

MODELS = os.path.join(os.path.dirname(os.path.dirname(BLENDER)), "frontend", "public", "models", "objects")
#: room.ts HOLD_DROP.
HOLD_DROP = 0.18
PLAYS = {"trumpet": "trumpet", "bass": "double-bass", "tambourine": "tambourine", "bongos": "hand-drums"}


def protagonist():
    spec = importlib.util.spec_from_file_location("protagonist", os.path.join(BLENDER, "protagonist.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    materials = {part: material(part, hex_colour) for part, hex_colour in module.COLOURS.items()}
    rig = armature("protagonist", module.BIPED)
    body = module.Body(materials)
    module.build_body(body)
    body.finish("protagonist-body", rig.object)
    anchors(rig, module.BIPED)
    clips(rig, module.BIPED)
    sit_clip(rig, module.BIPED)
    return rig, module.HEIGHT


#: room.ts FRONT_HELD: the two-handed objects, held on the front; the rest go in the right hand.
FRONT_HELD = {"double-bass", "hand-drums"}


def held(rig, name: str) -> bpy.types.Object:
    """object/<name> as room.ts holds it: a two-handed object's grip on the holder's front, riding
    the chest; any other's on `anchor_hand_r`, in the holder's axes, riding the hand."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, f"{name}.glb"))
    parts = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(f"held-{name}", None)
    bpy.context.scene.collection.objects.link(root)
    for part in parts:
        if part.parent is None:
            part.parent = root
    bpy.context.view_layer.update()
    grip = next(o for o in parts if o.name.startswith("anchor_grip"))
    if name in FRONT_HELD:
        back = gltf(bpy.data.objects["anchor_back"].matrix_world.translation)
        at, bone = Matrix.Translation(blender((0.0, back[1] - HOLD_DROP, -back[2]))), "chest"
    else:
        at, bone = Matrix.Translation(bpy.data.objects["anchor_hand_r"].matrix_world.translation), "hand_r"
    root.matrix_world = at @ grip.matrix_world.inverted()
    world = root.matrix_world.copy()
    root.parent = rig.object
    root.parent_type = "BONE"
    root.parent_bone = bone
    bpy.context.view_layer.update()
    root.matrix_world = world
    return root


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    folder = os.path.abspath(args.out)
    os.makedirs(folder, exist_ok=True)
    empty_scene()
    rig, height = protagonist()
    stage()
    ground()
    for clip, name in PLAYS.items():
        # Taken at the loop's first frame, as by a band member in the pose `play`.
        rig.play(bpy.data.actions[clip], 0)
        root = held(rig, name)
        frames(rig, folder, height * 1.12, clip, count=4)
        for child in root.children_recursive:
            bpy.data.objects.remove(child)
        bpy.data.objects.remove(root)


if __name__ == "__main__":
    main()
