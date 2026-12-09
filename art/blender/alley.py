"""Builds scene/alley: the back alley behind The Three Crows, where Act 3 starts.

A PLACEHOLDER (registry "placeholder": true), made so the room has its own model until the
proper scene is built and passed (punland #705, docs/design/MODEL_QUALITY.md). A narrow alley at
night: the pub's brick back wall with its side door under a buzzing lamp, bins, a fire escape,
peeling posters, wet cobbles, and the way out to the street at the back left (`hit_door`).
`hit_bins`, `hit_poster` and `hit_lamp` are there for look-at hotspots later.

    blender -b --factory-startup --python art/blender/alley.py -- \\
        --out frontend/public/models/scenes/alley.glb \\
        [--previews docs/screenshots/blender/alley]
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

_spec = importlib.util.spec_from_file_location("paws_room", os.path.join(os.path.dirname(os.path.abspath(__file__)), "paws-room.py"))
paws = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paws)
add_box, add_bevel_box, add_lathe = paws.add_box, paws.add_bevel_box, paws.add_lathe

COLOURS = {
    "cobble": "#3A3742",
    "cobble-alt": "#46424F",
    "puddle": "#5A6A86",
    "brick": "#5A3A36",
    "brick-alt": "#4A2F2C",
    "mortar": "#3A2A2A",
    "brick-far": "#4A4A5E",
    "stone": "#6E6A82",
    "door": "#2F4A46",
    "door-frame": "#2A1C1A",
    "iron": "#2F2D35",
    "iron-mid": "#43424E",
    "bin": "#3F5A52",
    "bin-lid": "#34493F",
    "bin-bag": "#222128",
    "crate": "#7B5D4A",
    "paper": "#D9CDB4",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "poster-violet": "#8A7FA8",
    "ink": "#2A1C1A",
    "bulb": "#FFE3A0",  # self-lit glow (look.ts GLOW_MATERIALS)
    "window-glow": "#E8B566",  # self-lit glow
    "neon": "#F26B9E",  # self-lit glow: the street's light at the alley mouth
    "night": "#1E2233",
    "brass": "#C9A86A",
}

#: The room as Annie has it (room `alley`), for the camera and the floor.
CONTENT = {
    "world": "street",
    "model": "scene/alley",
    "label": "PUNLAND · BACK ALLEY",
    "place": {"verb": "In", "name": "A back alley"},
    "start": {"x": 0.0, "z": -1.2},
    "walkable": [{"x": -4.2, "z": -2.6}, {"x": 4.2, "z": -2.6}, {"x": 3.2, "z": 0.0}, {"x": -3.2, "z": 0.0}],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.4, "z": -2.3}},
        {"id": "bins", "target": {"node": "bins"}, "walkTo": {"x": 2.6, "z": -2.2}},
        {"id": "poster", "target": {"node": "poster"}, "walkTo": {"x": 0.8, "z": -2.4}},
        {"id": "lamp", "target": {"node": "lamp"}, "walkTo": {"x": -0.9, "z": -2.4}},
    ],
}

BACK = -3.4  # the pub's back wall face
LEFT, RIGHT = -9.5, 9.5
TOP = 7.0


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("alley", COLOURS, content=CONTENT)
    body = room.body()
    front = room.front

    # Ground: wet cobbles, a gutter and puddles
    room.floor([(LEFT, BACK), (RIGHT, BACK), (RIGHT, FRONT), (LEFT, FRONT)], "cobble")
    body.plate([(LEFT, 0, FRONT), (RIGHT, 0, FRONT), (RIGHT, 0, front + 0.1), (LEFT, 0, front + 0.1)], "cobble", UP)
    z, row = BACK, 0
    while z < front:
        x = LEFT + (row % 2) * 0.25
        while x < RIGHT:
            if (int(x * 4) + row) % 3 == 0:
                body.plate([(x + 0.02, 0.002, z + 0.02), (x + 0.46, 0.002, z + 0.02), (x + 0.46, 0.002, z + 0.26), (x + 0.02, 0.002, z + 0.26)], "cobble-alt", UP)
            x += 0.5
        z += 0.3
        row += 1
    for px, pz, w, d in ((-1.6, -1.1, 1.2, 0.5), (1.4, -0.5, 0.8, 0.35), (3.4, -1.8, 0.6, 0.3)):
        body.plate([(px - w / 2, 0.004, pz - d / 2), (px + w / 2, 0.004, pz - d / 2), (px + w / 2, 0.004, pz + d / 2), (px - w / 2, 0.004, pz + d / 2)], "puddle", UP)

    # The pub's brick back wall, with a gap at the back left: the way out to the street
    gap0, gap1 = -4.4, -2.6
    for x0, x1 in ((LEFT, gap0), (gap1, RIGHT)):
        add_box(body, (x0, 0.0, BACK - 0.4), (x1, TOP, BACK), "brick")
        y = 0.12
        k = 0
        while y < TOP - 0.2:
            x = x0 + (0.0 if k % 2 == 0 else 0.22)
            while x < x1 - 0.4:
                if (int(x * 3) + k) % 4 == 0:
                    add_box(body, (x, y, BACK), (x + 0.4, y + 0.14, BACK + 0.012), "brick-alt")
                x += 0.44
            add_box(body, (x0, y - 0.02, BACK), (x1, y, BACK + 0.006), "mortar")
            y += 0.18
            k += 1
    # Through the gap: the lit street and the buildings across it
    add_box(body, (gap0 - 1.0, 0.0, BACK - 6.0), (gap1 + 1.0, TOP + 2, BACK - 5.9), "night")
    add_box(body, (gap0 - 0.6, 0.0, BACK - 5.0), (gap1 + 0.4, 3.6, BACK - 4.8), "brick-far")
    for wx in (gap0 - 0.2, gap0 + 0.6):
        add_box(body, (wx, 1.6, BACK - 4.78), (wx + 0.4, 2.2, BACK - 4.76), "window-glow")
    add_box(body, (gap0 - 1.0, 0.0, BACK - 6.0), (gap1 + 1.0, 0.001, BACK), "cobble-alt")
    add_box(body, (gap0 + 0.3, 2.6, BACK - 4.7), (gap1 - 0.3, 2.8, BACK - 4.68), "neon")
    # Side walls of the gap so it reads as a passage
    add_box(body, (gap0 - 0.4, 0.0, BACK - 4.8), (gap0, TOP, BACK), "brick-alt")
    add_box(body, (gap1, 0.0, BACK - 4.8), (gap1 + 0.4, TOP, BACK), "brick-alt")

    # Stone kerb along the wall
    add_box(body, (gap1, 0.0, BACK), (RIGHT, 0.12, BACK + 0.18), "stone")
    add_box(body, (LEFT, 0.0, BACK), (gap0, 0.12, BACK + 0.18), "stone")

    # The pub's side door (no hotspot yet) and a lit upstairs window
    add_box(body, (-1.55, 0.0, BACK), (-0.35, 2.4, BACK + 0.08), "door-frame")
    add_box(body, (-1.45, 0.0, BACK + 0.08), (-0.45, 2.3, BACK + 0.12), "door")
    add_box(body, (-0.62, 1.05, BACK + 0.12), (-0.55, 1.15, BACK + 0.18), "brass")
    room.sign("staff-door", "STAFF ONLY", "paper", 0.12, (-0.95, 2.0, BACK + 0.125))
    add_box(body, (3.3, 3.3, BACK + 0.0), (4.2, 4.3, BACK + 0.06), "door-frame")
    add_box(body, (3.36, 3.36, BACK + 0.06), (4.14, 4.24, BACK + 0.07), "window-glow")

    # Fire escape on the right
    fx0, fx1 = 2.2, 5.2
    for y in (2.9, 5.2):
        add_box(body, (fx0, y, BACK), (fx1, y + 0.06, BACK + 0.9), "iron")
        add_box(body, (fx0, y + 0.9, BACK + 0.86), (fx1, y + 0.94, BACK + 0.9), "iron-mid")
        x = fx0
        while x <= fx1:
            add_box(body, (x, y, BACK + 0.86), (x + 0.03, y + 0.92, BACK + 0.9), "iron-mid")
            x += 0.3
    for i in range(10):
        add_box(body, (fx0 + 0.2 + i * 0.12, 2.96 + i * 0.22, BACK + 0.1), (fx0 + 0.34 + i * 0.12, 2.99 + i * 0.22, BACK + 0.8), "iron-mid")
    # The drop ladder down to a man's height
    for lx in (fx1 - 0.6, fx1 - 0.2):
        add_box(body, (lx, 1.7, BACK + 0.84), (lx + 0.04, 2.9, BACK + 0.88), "iron-mid")
    for k in range(5):
        add_box(body, (fx1 - 0.6, 1.8 + k * 0.24, BACK + 0.84), (fx1 - 0.16, 1.83 + k * 0.24, BACK + 0.88), "iron-mid")
    body.finish("alley-set")

    # The buzzing lamp over the side door (`hit_lamp`)
    lamp = room.body()
    add_box(lamp, (-1.0, 2.75, BACK), (-0.9, 2.8, BACK + 0.45), "iron")
    add_box(lamp, (-1.18, 2.6, BACK + 0.32), (-0.72, 2.75, BACK + 0.62), "iron-mid")
    add_box(lamp, (-1.1, 2.56, BACK + 0.38), (-0.8, 2.6, BACK + 0.56), "bulb")
    room.hotspot("lamp", lamp.finish("lamp"))

    # Bins, bags and a crate (`hit_bins`)
    bins = room.body()
    for bx in (2.1, 3.1):
        add_bevel_box(bins, (bx, 0.0, BACK + 0.25), (bx + 0.8, 1.05, BACK + 0.95), "bin", bevel=0.03)
        add_bevel_box(bins, (bx - 0.03, 1.05, BACK + 0.22), (bx + 0.83, 1.13, BACK + 0.98), "bin-lid", bevel=0.02)
    for bx, bz, h in ((4.1, BACK + 0.6, 0.5), (4.5, BACK + 0.4, 0.42), (1.7, BACK + 1.0, 0.38)):
        add_bevel_box(bins, (bx - 0.25, 0.0, bz - 0.22), (bx + 0.25, h, bz + 0.22), "bin-bag", bevel=0.08)
    add_box(bins, (4.7, 0.0, BACK + 0.95), (5.3, 0.45, BACK + 1.45), "crate")
    room.hotspot("bins", bins.finish("bins"))

    # Peeling posters on the brick (`hit_poster`)
    poster = room.body()
    for cx, cy, w, h, tilt, col in ((0.5, 1.7, 0.6, 0.8, 3, "poster-red"), (1.15, 1.55, 0.5, 0.7, -4, "poster-teal"), (0.85, 2.35, 0.45, 0.5, 6, "poster-violet")):
        piv = (cx, cy, BACK + 0.01)
        add_box(poster, (cx - w / 2, cy - h / 2, BACK + 0.005), (cx + w / 2, cy + h / 2, BACK + 0.015), "paper", rot_z_deg=tilt, pivot=piv)
        add_box(poster, (cx - w / 2 + 0.04, cy, BACK + 0.015), (cx + w / 2 - 0.04, cy + h / 2 - 0.05, BACK + 0.02), col, rot_z_deg=tilt, pivot=piv)
    sign = room.sign("poster-gig", "LIVE TONIGHT", "ink", 0.06, (0.5, 1.48, BACK + 0.022), turn=(0, 0, 3))
    room.hotspot("poster", poster.finish("poster"), sign)

    # The way out (`hit_door`): an arch of dark brick over the gap
    door = room.body()
    add_box(door, (gap0 - 0.4, 2.9, BACK - 0.4), (gap1 + 0.4, 3.2, BACK + 0.02), "brick-alt")
    add_box(door, (gap0, 0.0, BACK - 0.02), (gap1, 0.003, BACK + 0.4), "cobble-alt")
    room.hotspot("door", door.finish("door"))

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
