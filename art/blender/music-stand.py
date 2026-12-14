"""The music stand, object/music-stand: the Song Master's folding orchestral stand upright by the
piano (Acts 1 and 2), a thick sheaf of his own handwritten songs on its desk. The same stand as
object/toppled-music-stand (art/blender/toppled-music-stand.py `stand`), standing; in Act 3 it
lies knocked flat and the songs are all over the floor (object/scattered-sheet-music).

    blender -b --factory-startup --python art/blender/music-stand.py -- \\
        --out frontend/public/models/objects/music-stand.glb \\
        [--previews docs/screenshots/blender/music-stand]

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
from lib.props import box, placed, rest

_spec = importlib.util.spec_from_file_location("toppled_music_stand", os.path.join(HERE, "toppled-music-stand.py"))
STAND = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(STAND)

COLOURS = {**STAND.COLOURS, "paper-old": "#D9C9A3"}
AT, TURN = (2.9, -1.6), -20.0


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    STAND.stand(body, placed())
    # A sheaf of his songs on the desk's shelf, propped against it: pages a little askew, the
    # older ones yellowed, the top one inked with staves.
    tilt = placed((-16, 0, 0), (0.0, STAND.HEIGHT, 0.024))
    for k, (turn, dx, part) in enumerate(((4, -0.012, "paper-old"), (-3, 0.010, "paper"), (2, -0.004, "paper-old"), (-1, 0.004, "paper"))):
        page = placed((0, 0, turn), (dx, 0.130, 0.024 + 0.006 * k))

        def pg(p, page=page):
            return tilt(page(p))

        box(body, (-0.205, -0.140, -0.002), (0.205, 0.140, 0.002), part, pg)
    top = placed((0, 0, -1), (0.004, 0.130, 0.024 + 0.006 * 3 + 0.003))

    def ink(p):
        return tilt(top(p))

    for side in (-0.102, 0.102):
        for sy in (-0.090, -0.040, 0.010, 0.060, 0.105):
            box(body, (side - 0.088, sy, 0.0), (side + 0.088, sy + 0.008, 0.002), "ink", ink)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("music-stand")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.4)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
