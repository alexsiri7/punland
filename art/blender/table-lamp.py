"""The table lamp, object/table-lamp: the Song Master's brass-and-ceramic lamp whole, standing on
his round side table by the window (Acts 1 and 2). The same lamp as object/smashed-lamp
(art/blender/smashed-lamp.py `lamp`, built whole) on object/side-table (art/blender/side-table.py),
so the Act 3 crime scene's wreck is visibly what was there before.

    blender -b --factory-startup --python art/blender/table-lamp.py -- \\
        --out frontend/public/models/objects/table-lamp.glb \\
        [--previews docs/screenshots/blender/table-lamp]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import placed, rest


def _script(name: str):
    """Another prop script as a module (importing it builds nothing)."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(HERE, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LAMP = _script("smashed-lamp")
TABLE = _script("side-table")
AT, TURN = TABLE.AT, 0.0


def build() -> Body:
    mats = {k: material(k, v) for k, v in {**TABLE.COLOURS, **LAMP.COLOURS}.items()}
    body = Body(mats)
    TABLE.side_table(body)
    # The same lamp, at the size it lies on the floor in Act 3, standing on the table top.
    LAMP.lamp(body, placed((0, 0, 0), (0.0, TABLE.TOP, 0.0), scale=1.25), whole=True)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("table-lamp")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.2)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
