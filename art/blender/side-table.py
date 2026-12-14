"""The side table, object/side-table: the Song Master's small round lamp table by the window, in
the flat's warm woods (art/blender/flat.py `chair` and `chair-trim`): a dished round top with a
moulded edge, a turned baluster pedestal and three splayed cabriole feet. object/table-lamp is
this table with his brass-and-ceramic lamp on it (Acts 1 and 2); in Act 3 the table stands bare
and the lamp lies smashed on the floor beside it (object/smashed-lamp).

    blender -b --factory-startup --python art/blender/side-table.py -- \\
        --out frontend/public/models/objects/side-table.glb \\
        [--previews docs/screenshots/blender/side-table]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, lathe, rest, same, tube

COLOURS = {
    "chair": "#8A5A34",
    "chair-trim": "#6E4628",
    "chair-dark": "#4F311C",
}

#: The table top's height, where the lamp stands.
TOP = 0.56
#: Where it stands in the flat, (x, z) metres, and its turn about +Y: for the previews.
AT, TURN = (-1.2, -1.95), 0.0


def side_table(body: Body, place: Place = same) -> None:
    """The round pedestal table in its own frame, standing on y = 0, its top at TOP."""
    # Dished round top with a moulded, stepped edge that catches the upper-left light.
    lathe(
        body,
        [(TOP - 0.040, 0.0), (TOP - 0.040, 0.205), (TOP - 0.028, 0.222), (TOP - 0.010, 0.226), (TOP, 0.218), (TOP, 0.0)],
        "chair",
        place,
        sides=20,
    )
    lathe(body, [(TOP - 0.062, 0.0), (TOP - 0.062, 0.150), (TOP - 0.040, 0.165), (TOP - 0.040, 0.0)], "chair-trim", place, sides=12)
    # Turned baluster pedestal: collar, urn, slender neck, ring.
    lathe(
        body,
        [
            (0.150, 0.0),
            (0.150, 0.046),
            (0.175, 0.052),
            (0.230, 0.040),
            (0.300, 0.060),
            (0.345, 0.048),
            (0.395, 0.026),
            (0.440, 0.034),
            (0.455, 0.024),
            (TOP - 0.062, 0.030),
            (TOP - 0.062, 0.0),
        ],
        "chair",
        place,
        sides=12,
    )
    lathe(body, [(0.205, 0.050), (0.215, 0.057), (0.225, 0.050)], "chair-trim", place, sides=12)
    # Three splayed cabriole feet with dark pads.
    for k in range(3):
        a = math.radians(90 + 120 * k)
        ca, sa = math.cos(a), math.sin(a)
        spine = [
            (0.030 * ca, 0.175, 0.030 * sa),
            (0.105 * ca, 0.135, 0.105 * sa),
            (0.175 * ca, 0.060, 0.175 * sa),
            (0.205 * ca, 0.018, 0.205 * sa),
        ]
        tube(body, spine, [0.026, 0.022, 0.018, 0.016], "chair", place, sides=6)
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.024), (0.018, 0.022), (0.022, 0.0)],
            "chair-dark",
            place,
            sides=6,
            centre=(0.212 * ca, 0.0, 0.212 * sa),
        )


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    side_table(body)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("side-table")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 0.7)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
