"""The smashed lamp, object/smashed-lamp (#485): one of the wreck props of the Song Master's flat as
a crime scene (Act 3). His brass-and-ceramic table lamp knocked to the floor: lying on its side,
a stepped brass foot with fluted dusk-brick urn body, brass collar & dangling pull-chain, a caved-in
amber lampshade with gold trim rings and wire spokes with a wedge broken out beside it, a shattered
translucent glass bulb neck with bent filament in the socket, scattered glass shards, and the
kinked power flex ending in a 3-pin plug.

    blender -b --factory-startup --python art/blender/smashed-lamp.py -- \\
        --out frontend/public/models/objects/smashed-lamp.glb \\
        [--previews docs/screenshots/blender/smashed-lamp]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, lathe, placed, plate, rest, tube

# STYLE.md indie-dusk palette harmonized with flat.py
COLOURS = {
    "lamp-shade": "#C99A54",    # STYLE.md Lamp amber lampshade exterior
    "shade-trim": "#E3C58A",    # STYLE.md Sign gold top & bottom shade binding
    "lamp-liner": "#ECE5D6",    # Warm parchment inner shade liner
    "ceramic": "#6E4038",       # STYLE.md Brick: glazed vintage lamp urn body
    "brass": "#C9A86A",         # Antique brass foot, stem, collar & socket
    "brass-dark": "#8F6E3C",    # Recessed socket thread & pull-chain bead
    "cord": "#26272E",          # STYLE.md Slot: dark charcoal power flex & plug
    "glass-shard": "#ECEAE4",   # Bright glass fracture edges
}

AT, TURN = (-1.45, -1.2), 20.0
#: The shade's profile (height, radius), from bottom rim up to top spider ring.
SHADE = [(0.0, 0.175), (0.018, 0.170), (0.088, 0.128), (0.155, 0.080), (0.178, 0.056)]
GAP = (0.12, 0.30)


def lamp(body: Body, place: Place, whole: bool = False) -> None:
    """Turned brass-and-ceramic vintage table lamp in its own upright frame; `whole` builds it as
    it stood before the night it was knocked over (object/table-lamp): bulb and shade unbroken."""
    # 1. Weighted stepped brass foot
    lathe(
        body,
        [(0.0, 0.0), (0.0, 0.105), (0.016, 0.105), (0.026, 0.088), (0.036, 0.068), (0.044, 0.042), (0.048, 0.036)],
        "brass",
        place,
        sides=12,
    )
    # 2. Turned vintage glazed ceramic urn body with brass waist & neck collars
    lathe(
        body,
        [(0.046, 0.038), (0.072, 0.064), (0.118, 0.078), (0.168, 0.066), (0.206, 0.038), (0.222, 0.024)],
        "ceramic",
        place,
        sides=12,
    )
    # Brass neck collar, upper stem, and threaded bulb socket
    lathe(body, [(0.220, 0.026), (0.232, 0.032), (0.244, 0.022), (0.252, 0.014)], "brass", place, sides=10)
    lathe(body, [(0.250, 0.012), (0.335, 0.011)], "brass", place, sides=8)
    lathe(
        body,
        [(0.330, 0.014), (0.338, 0.024), (0.376, 0.024), (0.392, 0.019), (0.398, 0.016), (0.398, 0.0)],
        "brass-dark",
        place,
        sides=10,
    )
    # Dangling brass pull-chain switch hanging off the socket
    tube(body, [(0.022, 0.354, 0.0), (0.036, 0.332, 0.016), (0.042, 0.296, 0.024)], 0.0032, "brass", place, sides=4)
    lathe(body, [(0.0, 0.0), (0.005, 0.008), (0.014, 0.006), (0.018, 0.0)], "shade-trim", place, sides=6, centre=(0.042, 0.280, 0.024))

    if whole:
        # 3. A whole pear-shaped bulb in the socket, and the full shade round it.
        lathe(
            body,
            [(0.398, 0.0), (0.398, 0.014), (0.418, 0.022), (0.440, 0.030), (0.462, 0.026), (0.478, 0.014), (0.484, 0.0)],
            "lamp-liner",
            place,
            sides=10,
        )
        _shade(body, place, (0.0, 1.0))
        return

    # 3. Shattered glass bulb neck jagged in the socket + bent metal filament wire
    rng = random.Random(3)
    for k in range(7):
        t = 2 * math.pi * k / 7
        h = 0.402 + rng.uniform(0.012, 0.038)
        body.hull(
            [place((0.016 * math.sin(t + dt), y, 0.016 * math.cos(t + dt))) for dt in (-0.34, 0.34) for y in (0.396, h)]
            + [place((0.011 * math.sin(t), h + 0.010, 0.011 * math.cos(t)))],
            "glass",
        )
    tube(body, [(0.0, 0.398, 0.0), (0.006, 0.422, 0.004), (-0.005, 0.436, -0.004)], 0.0020, "brass-dark", place, sides=4)

    # 4. Caved-in parchment lampshade (intact sweep minus broken wedge) + gold rim bindings + wire spider
    _shade(body, place, (GAP[1], 1.0 + GAP[0]))


def _shade(body: Body, place: Place, sweep_main: tuple[float, float]) -> None:
    """The parchment lampshade over `sweep_main` of a turn, its gold rim bindings and wire spider."""
    shade = [(0.305 + y, r) for y, r in SHADE]
    liner = [(y + 0.003, r - 0.007) for y, r in reversed(shade)]
    lathe(body, shade, "lamp-shade", place, sides=16, sweep=sweep_main)
    lathe(body, liner, "lamp-liner", place, sides=16, sweep=sweep_main)
    # Decorative gold trim rings at bottom and top shade edges
    lathe(body, [(0.302, 0.177), (0.312, 0.176), (0.312, 0.168)], "shade-trim", place, sides=16, sweep=sweep_main)
    lathe(body, [(0.478, 0.059), (0.486, 0.058), (0.486, 0.050)], "shade-trim", place, sides=16, sweep=sweep_main)
    # Two visible internal brass spider spokes inside the top of the shade
    for ang_deg in (150.0, 265.0):
        a = math.radians(ang_deg)
        tube(body, [(0.0, 0.468, 0.0), (0.056 * math.sin(a), 0.478, 0.056 * math.cos(a))], 0.0032, "brass", place, sides=4)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    mats["glass"] = material("glass", "#C8DEE8", alpha=0.35)
    body = Body(mats)

    # 1. Knocked over onto its side: resting on the shade rim & stepped foot edge
    lamp(body, placed((0, 0, 72), (0.0, 0.125, 0.0), scale=1.25))

    # 2. Broken-out curved wedge of lampshade resting on the floor in front
    piece = placed((8, -12, 166), (-0.38, 0.21, 0.24), scale=1.25)
    lathe(body, [(y, r) for y, r in SHADE[:4]], "lamp-shade", piece, sides=5, sweep=GAP)
    lathe(body, [(y + 0.003, r - 0.007) for y, r in reversed(SHADE[:4])], "lamp-liner", piece, sides=5, sweep=GAP)
    lathe(body, [(-0.003, 0.177), (0.007, 0.176)], "shade-trim", piece, sides=5, sweep=GAP)

    # 3. Scattered broken bulb glass shards (mix of translucent glass & bright shard facets)
    rng = random.Random(11)
    for idx in range(10):
        x, z = rng.uniform(-0.56, 0.14), rng.uniform(-0.04, 0.36)
        s = rng.uniform(0.015, 0.034)
        a = rng.uniform(0, 2 * math.pi)
        part = "glass" if idx % 2 == 0 else "glass-shard"
        plate(
            body,
            [(x + s * math.cos(a + d), z + s * math.sin(a + d) * rng.uniform(0.5, 1.0)) for d in (0, 2.3, 4.1)],
            part,
            thick=0.0035,
        )

    # 4. Sinuous kinked dark power flex trailing off from the foot, ending in a 3-pin plug!
    cord_pts = [
        (0.11, 0.032, -0.03),
        (0.22, 0.010, -0.10),
        (0.34, 0.010, -0.25),
        (0.28, 0.010, -0.41),
        (0.41, 0.012, -0.52),
    ]
    tube(body, cord_pts, 0.0085, "cord", sides=6)
    # Chunky bevelled 3-pin plug + brass prongs at end of cord
    plug = placed((0, -35, 0), (0.43, 0.0, -0.54))
    box(body, (-0.022, 0.0, -0.026), (0.022, 0.026, 0.022), "cord", plug)
    for px, py in ((-0.011, 0.008), (0.011, 0.008), (0.0, 0.019)):
        box(body, (px - 0.003, py - 0.003, -0.044), (px + 0.003, py + 0.003, -0.025), "brass", plug)

    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("smashed-lamp")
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
