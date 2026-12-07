"""A preview, not a model: the five wreck props of #485 (overturned chair, scattered sheet music,
smashed lamp, fallen frame, toppled music stand) together in the Song Master's flat, seen from its
`cam_main`, each where its own script's previews put it. Content places them for the game (with
`presentWhen`), and may put them elsewhere. Run after their scripts have exported their glbs.

    blender -b --factory-startup --python art/blender/examples/flat-wreck.py -- \\
        --out docs/screenshots/blender/flat-wreck/scene-flat.png
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import bpy

from lib.export import arguments, empty_scene
from lib.preview import REPO, in_room, stage

PROPS = ("overturned-chair", "scattered-sheet-music", "smashed-lamp", "fallen-frame", "toppled-music-stand")


def placing(prop: str):
    """The prop's (x, z) and turn in the flat, from its script (importing it builds nothing)."""
    spec = importlib.util.spec_from_file_location(prop.replace("-", "_"), os.path.join(HERE, f"{prop}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.AT, module.TURN


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    targets = []
    for prop in PROPS:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models/objects", f"{prop}.glb"))
        obj = next(o for o in set(bpy.data.objects) - before if o.type == "MESH")
        obj.rotation_mode = "XYZ"
        at, turn = placing(prop)
        targets.append((obj, at, turn))
    stage()
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    in_room(targets, out, "flat")


if __name__ == "__main__":
    main()
