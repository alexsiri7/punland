"""Sheet music scattered across the floor, object/scattered-sheet-music (#485): one of the wreck
props of the Song Master's flat as a crime scene (Act 3). His manuscripts flung off the piano: a
spray of pages, drawn half as big again as A4 so they read, over about 2 m of floor, some lying flat, some curled up at a corner, one torn in
half and one screwed up into a ball, all ruled with staves and dotted with notes in ink. One flat
object; content places it in the `flat` room with `presentWhen`.

    blender -b --factory-startup --python art/blender/scattered-sheet-music.py -- \\
        --out frontend/public/models/objects/scattered-sheet-music.glb \\
        [--previews docs/screenshots/blender/scattered-sheet-music]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of the spread.
"""

import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, plate, rest

# The flat's papers and ink (art/blender/flat.py); the staves in muted text grey.
COLOURS = {"paper": "#D9CDB4", "paper-bright": "#E8E4DC", "staff": "#8E8B98", "ink": "#2A1C1A"}

#: A page: A4 drawn half as big again, so it reads across the room.
PW, PH = 0.21 * 1.5, 0.297 * 1.5
#: Where it lies in the flat, (x, z) metres, and its turn: for the previews.
AT, TURN = (0.9, -1.05), 0.0


def page(body: Body, place: Place, part: str, curl: float = 0.0, torn: bool = False, seed: int = 0) -> None:
    """One page lying face up in its own frame (centred, long side along z), its top quarter
    curling up `curl` degrees; a `torn` one is only its lower half, with a ragged edge."""
    rng = random.Random(seed)
    top = 0.0 if torn else PH / 2
    fold = PH / 4 if not torn else 10.0
    lower_top = min(top, fold)
    lower = [(-PW / 2, -PH / 2), (PW / 2, -PH / 2)]
    if torn:
        steps = 6
        lower += [(PW / 2 - PW * i / steps, 0.0 + rng.uniform(-0.027, 0.027)) for i in range(steps + 1)]
    else:
        lower += [(PW / 2, lower_top), (-PW / 2, lower_top)]
    flat = place

    def lifted(p):
        # The curled top: turned about the fold line (x across, at z = -fold).
        x, y, z = p
        a = math.radians(curl)
        dz = -z - fold  # the page's top is towards -z
        return place((x, y + dz * math.sin(a), -fold - dz * math.cos(a)))

    # The page's long side runs along z, its top towards -z: so flip the outline's z.
    plate(body, [(x, -z) for x, z in lower], part, flat, lift=0.002)
    if not torn:
        plate(body, [(-PW / 2, -lower_top), (PW / 2, -lower_top), (PW / 2, -top), (-PW / 2, -top)], part, lifted, lift=0.002)
    # Staves: a grey band each, with note heads, on the part of the page that is there.
    for row in range(6):
        zc = PH / 2 - 0.06 - row * 0.066
        if torn and zc > -0.03:
            continue
        on = lifted if zc > fold else flat
        z0, z1 = -(zc + 0.013), -(zc - 0.013)
        plate(body, [(-PW / 2 + 0.018, z0), (PW / 2 - 0.018, z0), (PW / 2 - 0.018, z1), (-PW / 2 + 0.018, z1)], "staff", on, lift=0.0028)
        for k in range(rng.randint(3, 5)):
            nx = -PW / 2 + 0.045 + k * 0.05 + rng.uniform(-0.006, 0.006)
            nz = -(zc + rng.uniform(-0.010, 0.010))
            plate(body, [(nx - 0.009, nz), (nx, nz - 0.006), (nx + 0.009, nz), (nx, nz + 0.006)], "ink", on, lift=0.0034)
            plate(body, [(nx + 0.006, nz - 0.033), (nx + 0.009, nz - 0.033), (nx + 0.009, nz), (nx + 0.006, nz)], "ink", on, lift=0.0034)
    # The title line on the page's head.
    if not torn:
        plate(body, [(-0.09, -(PH / 2 - 0.026)), (0.09, -(PH / 2 - 0.026)), (0.09, -(PH / 2 - 0.012)), (-0.09, -(PH / 2 - 0.012))], "ink", lifted, lift=0.0034)


def ball(body: Body, place: Place, seed: int) -> None:
    """A page screwed up into a ball: a lumpy hull."""
    rng = random.Random(seed)
    points = []
    for i in range(18):
        u, v = rng.uniform(0, 2 * math.pi), rng.uniform(-1, 1)
        r = rng.uniform(0.045, 0.065)
        s = math.sqrt(1 - v * v)
        points.append(place((r * s * math.cos(u), 0.055 + r * v, r * s * math.sin(u))))
    body.hull(points, "paper-bright")


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # (x, z, turn, curl, part, torn): spread from the piano's side (+x, back) to the front.
    pages = [
        (-0.70, 0.12, 30, 0, "paper", False),
        (-0.40, -0.26, -12, 24, "paper-bright", False),
        (-0.10, 0.22, 70, 0, "paper", False),
        (0.16, -0.12, -40, 0, "paper-bright", False),
        (0.42, 0.28, 15, 30, "paper", False),
        (0.68, -0.26, 100, 0, "paper", False),
        (0.86, 0.16, -65, 0, "paper-bright", True),
        (-0.86, -0.30, 110, 0, "paper-bright", True),
    ]
    for i, (x, z, turn, curl, part, torn) in enumerate(pages):
        # Pages pile up a little: each later one a hair higher.
        page(body, placed((0, turn, 0), (x, 0.0012 * i, z)), part, curl, torn, seed=i)
    ball(body, placed((0, 0, 0), (0.08, 0.0, 0.44)), seed=7)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("scattered-sheet-music")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.0)
        # From above, as it lies.
        cam = camera("above", Vector((0, -3.0, 4.0)), Vector((0, 0, 0)), ortho=2.2)
        render(os.path.join(folder, "above.png"), cam)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
