"""The velvet rope across the stairs in Lionel Rent-chie's lobby, object/museum-rope: two brass posts
and a plum rope between them, with an admission sign on the right-hand post. In Act 3 Lionel runs the
building as a museum of the crime (Annie rooms `gutter-lobby` and `paws-room`). Two states:
- `state_closed` (default, first): the rope sags from post to post.
- `state_open`: unhooked at the right, hanging down the left post, its brass hook near the floor.

Built from scratch every run, <= 2,000 tris, origin at the floor in the middle of the rope, glTF axes
(+Y up, the sign facing +Z).

    blender -b --factory-startup --python art/blender/museum-rope.py -- \\
        --out frontend/public/models/objects/museum-rope.glb \\
        [--previews docs/screenshots/blender/museum-rope]

Needs `npm ci` in frontend/ first, for the font.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, ellipsoid, lettering, pipe
from lib.palette import material
from lib.props import lathe, placed

COLOURS = {
    "brass": "#C9A86A",
    "brass-dark": "#8C6D4E",
    "velvet": "#8E2F3C",
    "velvet-dark": "#6B2230",
    "frame": "#2A1C1A",
    "paper": "#EAE4D8",
    "ink": "#1C1A20",
    "poster-red": "#C8483B",
}

#: Half the distance between the posts, and how high the rope hooks on, in metres.
HALF, HOOK_Y = 0.56, 0.86
ROPE = 0.026


def post(body: Body, x: float) -> None:
    lathe(body, [(0.0, 0.0), (0.0, 0.150), (0.022, 0.150), (0.040, 0.120), (0.052, 0.040), (0.070, 0.022)], "brass-dark", centre=(x, 0, 0), sides=8)
    lathe(body, [(0.060, 0.021), (0.80, 0.019), (0.81, 0.034), (0.90, 0.034), (0.91, 0.020), (0.935, 0.018)], "brass", centre=(x, 0, 0), sides=8)
    ellipsoid(body, (x, 0.965, 0.0), (0.038, 0.038, 0.038), "brass", segs=8, rings=4)


def closed(body: Body) -> None:
    x0, x1 = -HALF + 0.055, HALF - 0.055
    spine = []
    for i in range(13):
        t = i / 12
        spine.append((x0 + (x1 - x0) * t, HOOK_Y - 0.25 * 4 * t * (1 - t), 0.0))
    pipe(body, spine[1:-1], ROPE, "velvet", sides=6)
    for a, b, x in ((spine[1], spine[0], -HALF), (spine[-2], spine[-1], HALF)):
        pipe(body, [a, b], ROPE + 0.006, "brass", sides=8)
        pipe(body, [b, (x, HOOK_Y + 0.005, 0.0)], 0.010, "brass-dark", sides=6)


def opened(body: Body) -> None:
    x = -HALF
    spine = [(x + 0.055, HOOK_Y, 0.02), (x + 0.082, 0.76, 0.045), (x + 0.088, 0.60, 0.052), (x + 0.084, 0.42, 0.055), (x + 0.092, 0.24, 0.060), (x + 0.100, 0.13, 0.066)]
    pipe(body, spine[1:-1], ROPE, "velvet", sides=6)
    for a, b in ((spine[1], spine[0]), (spine[-2], spine[-1])):
        pipe(body, [a, b], ROPE + 0.006, "brass", sides=8)
    pipe(body, [spine[0], (x, HOOK_Y + 0.005, 0.0)], 0.010, "brass-dark", sides=6)
    x2, y2, z2 = spine[-1]
    pipe(body, [(x2, y2, z2), (x2 + 0.004, 0.085, z2), (x2 + 0.034, 0.070, z2), (x2 + 0.048, 0.100, z2)], 0.009, "brass-dark", sides=6)


def sign(body: Body) -> None:
    """The admission sign standing on the right-hand post, tipped back a little."""
    at = placed((-8, 0, 0), (HALF, 0.99, 0.0))
    block(body, (-0.17, 0.0, -0.014), (0.17, 0.27, 0.010), "frame", chamfer=0.007, place=at)
    block(body, (-0.148, 0.022, 0.006), (0.148, 0.248, 0.014), "paper", chamfer=0.002, place=at)
    tip = lambda y: placed((-8, 0, 0), at((0.0, y, 0.0165)))  # noqa: E731
    lettering(body, "ADMISSION", "ink", 0.044, place=tip(0.200), spacing=1.08)
    lettering(body, "50 PUNDS", "poster-red", 0.066, place=tip(0.098), spacing=1.04)


def build(name: str, rope) -> bpy.types.Object:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    post(body, -HALF)
    post(body, HALF)
    sign(body)
    rope(body)
    return body.finish(name)


def main() -> None:
    args = arguments("Build the museum's velvet rope (object/museum-rope).")
    empty_scene()
    root = bpy.data.objects.new("museum-rope", None)
    bpy.context.scene.collection.objects.link(root)
    shut, unhooked = build("state_closed", closed), build("state_open", opened)
    for obj in (shut, unhooked):
        obj.parent = root
        print(f"{obj.name}: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        unhooked.hide_render = True
        turnaround(root, folder, 1.4)
        shut.hide_render, unhooked.hide_render = True, False
        centre = blender((0.0, 0.62, 0.0))
        render(os.path.join(folder, "state-open.png"), camera("open", centre + blender((0.6, 0.4, 4.0)), centre, ortho=1.6))
        shut.hide_render, unhooked.hide_render = False, True
        floor.hide_render = True
        in_room([(root, (-3.1, -3.27), 0.0)], os.path.join(folder, "scene-gutter-lobby.png"), "gutter-lobby")


if __name__ == "__main__":
    main()
