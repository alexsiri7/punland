"""The toppled music stand, object/toppled-music-stand (#485): one of the wreck props of the Song
Master's flat as a crime scene (Act 3). An iron orchestra stand knocked flat: its shaft lying
along the floor, the tripod foot at one end with a leg kicked up in the air, the desk at the other
end on its edge, bent, and the brass clamp knob that held its height. In the flat's iron and brass
(art/blender/flat.py). Content places it in the `flat` room with `presentWhen`.

    blender -b --factory-startup --python art/blender/toppled-music-stand.py -- \\
        --out frontend/public/models/objects/toppled-music-stand.glb \\
        [--previews docs/screenshots/blender/toppled-music-stand]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, lathe, placed, rest, tube

# The flat's iron and brass (art/blender/flat.py).
COLOURS = {"iron": "#2F2D35", "iron-dark": "#1E1E24", "brass": "#C9A86A"}

#: Where it lies in the flat, (x, z) metres, and its turn: for the previews.
AT, TURN = (0.4, -0.5), 160.0
#: The stand's height to the desk's tilt joint, upright.
HEIGHT = 1.05


def stand(body: Body, place: Place) -> None:
    """The stand upright in its own frame: tripod foot, shaft, clamp, the desk facing +z."""
    # The tripod: three legs off a collar, splayed.
    collar = 0.16
    for k in range(3):
        a = math.radians(90 + 120 * k)
        foot = (0.30 * math.cos(a), 0.0, 0.30 * math.sin(a))
        tube(body, [(0.0, collar, 0.0), foot], [0.012, 0.009], "iron", place, sides=5)
        lathe(body, [(0.0, 0.0), (0.0, 0.016), (0.014, 0.016), (0.014, 0.0)], "iron-dark", place, sides=6, centre=foot)
    lathe(body, [(collar - 0.03, 0.0), (collar - 0.03, 0.022), (collar + 0.03, 0.022), (collar + 0.03, 0.0)], "iron-dark", place, sides=8)
    # The shaft in two tubes, the clamp and its brass knob between them.
    lathe(body, [(collar, 0.0), (collar, 0.015), (0.62, 0.015), (0.62, 0.0)], "iron", place, sides=8)
    lathe(body, [(0.60, 0.0), (0.60, 0.022), (0.66, 0.022), (0.66, 0.0)], "iron-dark", place, sides=8)
    tube(body, [(0.0, 0.63, 0.0), (0.05, 0.63, 0.0)], 0.006, "brass", place, sides=5)
    lathe(body, [(0.0, 0.0), (0.0, 0.016), (0.012, 0.016), (0.012, 0.0)], "brass", place, sides=8, centre=(0.05, 0.618, 0.0))
    lathe(body, [(0.66, 0.0), (0.66, 0.011), (HEIGHT, 0.011), (HEIGHT, 0.0)], "iron", place, sides=8)
    # The desk, tilted back on its joint: a plate with a lip along its foot.
    tilt = placed((-15, 0, 0), (0.0, HEIGHT, 0.02))

    def desk(p):
        return place(tilt(p))

    box(body, (-0.25, -0.02, -0.006), (0.25, 0.32, 0.006), "iron", desk)
    box(body, (-0.25, -0.03, -0.006), (0.25, -0.02, 0.06), "iron", desk)
    for x in (-0.16, 0.0, 0.16):
        box(body, (x - 0.035, 0.02, 0.006), (x + 0.035, 0.27, 0.012), "iron-dark", desk)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Knocked over sideways: resting on two tripod feet and the desk's edge, the third leg up.
    stand(body, placed((0, 150, -84)))
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("toppled-music-stand")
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
