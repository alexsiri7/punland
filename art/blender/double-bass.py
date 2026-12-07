"""The double bass, object/double-bass (#486): one of Act 2's band instruments, played upright. A
clay-varnished body with its waist and sloping shoulders, darker ribs, f-holes, a bridge and a
black tailpiece and fingerboard, four strings up the long neck to the pegbox and scroll, and the
chrome endpin it stands on. Two-handed like the guitars (`anchor_grip` on the holder's front): it
stands on the floor at the holder's front left, leaning back to them; the `bass` clip plays it.

    blender -b --factory-startup --python art/blender/double-bass.py -- \\
        --out frontend/public/models/objects/double-bass.glb \\
        [--previews docs/screenshots/blender/double-bass]

Built from scratch every run, <= 2,000 tris, glTF axes, standing on its endpin, its front to +z,
with the origin at the middle of what it rests on.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, plate, tube

COLOURS = {
    "top": "#C98A6C",
    "ribs": "#8A5A44",
    "ebony": "#26272E",
    "bridge": "#D9CDB4",
    "chrome": "#A4A2AE",
    "strings": "#E3C58A",
}

#: The body's right half, (x, height) from the bottom up; the left mirrors it.
HALF = [
    (0.0, 0.12), (0.14, 0.13), (0.23, 0.18), (0.27, 0.27), (0.27, 0.40), (0.24, 0.50),
    (0.18, 0.57), (0.165, 0.63), (0.19, 0.70), (0.21, 0.80), (0.19, 0.90), (0.13, 0.98), (0.07, 1.04),
]
#: The body's depth front to back, and the lean back to the holder and the turn to their right.
DEPTH = 0.16
LEAN, TURN = -10, -15
#: Where the holder's front point (`anchor_grip` of a two-handed object) is, from the endpin, for
#: the protagonist: up at the belly, back and to the right of the bass.
GRIP = (-0.18, 0.67, -0.21)


def outline(half: list[tuple[float, float]], scale: float = 1.0) -> list[tuple[float, float]]:
    """The whole outline as (x, z) of a plate stood up by `upright` (z = -height)."""
    mid = 0.58
    right = [(x * scale, -(mid + (h - mid) * scale)) for x, h in half]
    left = [(-x, z) for x, z in reversed(right[1:-1])]
    return right + [(0.0, right[-1][1])] + left


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    lean = placed((LEAN, TURN, 0))

    def at(turn=(0, 0, 0), move=(0, 0, 0)):
        inner = placed(turn, move)
        return lambda p: lean(inner(p))

    # The body: the ribs as a slab through the outline, the varnished top a step in on its front.
    upright = at((90, 0, 0))
    plate(body, outline(HALF), "ribs", upright, thick=DEPTH, lift=-DEPTH / 2)
    plate(body, outline(HALF, 0.965), "top", upright, thick=0.006, lift=DEPTH / 2)
    # The f-holes, either side of the bridge.
    for side in (-1, 1):
        f = [(0.085, -0.43), (0.105, -0.45), (0.10, -0.60), (0.08, -0.62), (0.09, -0.60), (0.093, -0.45)]
        plate(body, [(side * x, z) for x, z in f], "ebony", upright, thick=0.002, lift=DEPTH / 2 + 0.006)
    # The tailpiece, the bridge, the fingerboard over the body and up the neck.
    front = DEPTH / 2 + 0.006
    body.hull([lean(p) for p in ((-0.05, 0.18, front), (0.05, 0.18, front), (-0.03, 0.40, front + 0.03), (0.03, 0.40, front + 0.03), (-0.05, 0.18, front + 0.015), (0.05, 0.18, front + 0.015), (-0.03, 0.40, front + 0.045), (0.03, 0.40, front + 0.045))], "ebony")
    body.hull([lean(p) for p in ((-0.075, 0.465, front), (0.075, 0.465, front), (-0.05, 0.465, front + 0.075), (0.05, 0.465, front + 0.075), (-0.075, 0.48, front), (0.075, 0.48, front), (-0.05, 0.475, front + 0.075), (0.05, 0.475, front + 0.075))], "bridge")
    body.hull([lean(p) for p in ((-0.048, 0.58, front + 0.030), (0.048, 0.58, front + 0.030), (-0.048, 0.58, front + 0.050), (0.048, 0.58, front + 0.050), (-0.028, 1.42, 0.030), (0.028, 1.42, 0.030), (-0.028, 1.42, 0.050), (0.028, 1.42, 0.050))], "ebony")
    # The neck, the pegbox with its pegs, and the scroll.
    body.hull([lean(p) for p in ((-0.035, 0.98, -0.04), (0.035, 0.98, -0.04), (-0.035, 1.04, 0.07), (0.035, 1.04, 0.07), (-0.026, 1.42, -0.02), (0.026, 1.42, -0.02), (-0.026, 1.42, 0.03), (0.026, 1.42, 0.03))], "ribs")
    box(body, (-0.030, 1.42, -0.035), (0.030, 1.53, 0.035), "ribs", lean)
    lathe(body, [(-0.028, 0.0), (-0.028, 0.045), (0.028, 0.045), (0.028, 0.0)], "ribs", at((0, 0, 90), (0.0, 1.565, -0.010)), sides=8)
    lathe(body, [(-0.030, 0.0), (-0.030, 0.018), (0.030, 0.018), (0.030, 0.0)], "ebony", at((0, 0, 90), (0.0, 1.565, -0.010)), sides=6)
    for y in (1.445, 1.495):
        for side in (-1, 1):
            tube(body, [lean((side * 0.030, y, 0.0)), lean((side * 0.070, y, 0.0))], 0.006, "chrome", sides=4)
            box(body, (-0.008, -0.014, -0.004), (0.008, 0.014, 0.004), "chrome", at((0, 0, 0), (side * 0.078, y, 0.0)))
    # The strings: from the tailpiece over the bridge to the nut.
    for x in (-0.027, -0.009, 0.009, 0.027):
        tube(body, [lean((x * 0.8, 0.40, front + 0.046)), lean((x * 1.6, 0.47, front + 0.077)), lean((x * 0.6, 1.42, 0.052))], 0.0022, "strings", sides=3)
    # The endpin it stands on, and the button it comes out of.
    lathe(body, [(0.0, 0.0), (0.0, 0.005), (0.10, 0.008), (0.10, 0.022), (0.135, 0.022), (0.135, 0.0)], "chrome", lean, sides=6)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("double-bass")
    # The endpin's tip is the origin: the lean turns about it (lifted the hair its rim dips).
    low = min(v.co.z for v in obj.data.vertices)
    for v in obj.data.vertices:
        v.co.z -= low
    anchor("anchor_grip", GRIP)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 1.75)


if __name__ == "__main__":
    main()
