"""A fresh brown hen's egg, object/egg (#729): the egg the player carries for Gordon's omelette,
in the bag and in the hand. A turned egg shape, broad below and narrower on top, in Horizon clay
with a few darker freckles, stood on its broad end, with `anchor_grip` in its lower third so it
sits up in the paw.

    blender -b --factory-startup --python art/blender/egg.py -- \\
        --out frontend/public/models/objects/egg.glb \\
        [--previews docs/screenshots/blender/egg]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import ellipsoid
from lib.palette import material
from lib.props import lathe, placed, rest

# STYLE.md palette: Horizon clay for a brown hen's egg, the clay shade for its freckles.
COLOURS = {
    "shell": "#C98A6C",  # STYLE.md Horizon clay: a warm brown shell
    "freckle": "#B86B4B",  # online.py clay: the darker speckles
}

#: The egg is drawn larger than life (8.8 cm, a real one is 5.7) so it reads in the paw.
HEIGHT = 0.088
RADIUS = 0.032
#: Where the paw holds it: a third of the way up, on its axis.
GRIP = (0.0, HEIGHT * 0.34, 0.0)


def profile(rings: int = 16) -> list[tuple[float, float]]:
    """(height, radius) from the bottom pole to the top one: broadest below the middle."""
    out = []
    for i in range(rings + 1):
        t = math.pi * i / rings
        y = HEIGHT * (1 - math.cos(t)) / 2
        r = RADIUS * math.sin(t) * (1 + 0.16 * math.cos(t))
        out.append((y, 0.0 if i in (0, rings) else r))
    return out


def surface(y: float, angle: float) -> tuple[float, float, float]:
    """The point of the shell at height `y` round `angle` degrees from the front."""
    t = math.acos(1 - 2 * y / HEIGHT)
    r = RADIUS * math.sin(t) * (1 + 0.16 * math.cos(t))
    a = math.radians(angle)
    return (r * math.sin(a), y, r * math.cos(a))


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    lathe(body, profile(), "shell", sides=22)
    # The shell is smooth: shaded flat, the toon ramp's terminator steps across its facets.
    for face in body.bm.faces:
        face.smooth = True
    # A few freckles, flat lentils just proud of the shell, more of them towards the broad end.
    for y_share, angle, size in (
        (0.30, 18, 0.0042),
        (0.46, -34, 0.0034),
        (0.62, 40, 0.0030),
        (0.22, -70, 0.0036),
        (0.72, -8, 0.0026),
        (0.40, 95, 0.0034),
        (0.55, 150, 0.0032),
        (0.28, -140, 0.0038),
        (0.66, -110, 0.0028),
    ):
        x, y, z = surface(HEIGHT * y_share, angle)
        a = math.radians(angle)
        # Turned so its flat side lies on the shell, facing out round the axis.
        ellipsoid(
            body,
            (0, 0, 0),
            (size * 1.15, 0.0011, size),
            "freckle",
            place=placed(turn=(90, angle, 0), move=(x - 0.0004 * math.sin(a), y, z - 0.0004 * math.cos(a))),
            segs=7,
            rings=2,
        )
    return body


def main() -> None:
    args = arguments("Build the brown hen's egg (object/egg).")
    empty_scene()
    obj = build().finish("egg")
    shift = rest(obj)
    grip = gltf(blender(GRIP) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.11)


if __name__ == "__main__":
    main()
