"""Mr P. Ano's stepladder, object/stepladder: a short wooden A-frame stepladder that stands behind
the music shop's counter, under the top shelf of rare strings (Act 3). He climbs it to hunt for a
sub-contra string, and while he is up there, muttering, the crew pass in his back pocket is within
reach over the counter.

Two treads up the front legs, a top cap with a paint-spattered tray, splayed back legs braced to
the front ones, and a rope spreader. The treads are raised floors the game stands a character on:
`floor_tread1` and `floor_tread2`, just under each tread's top (ARCHITECTURE.md section 8, "A
placed object's raised floors"): a character put over a tread stands on it. In the music shop's
metres, the lower tread is at the ladder's (x, z + 0.16) and the upper one at (x, z).

    blender -b --factory-startup --python art/blender/stepladder.py -- \\
        --out frontend/public/models/objects/stepladder.glb \\
        [--previews docs/screenshots/blender/stepladder]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of its footprint on
the floor, +Z its climbing side.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, tube

# The shop's own woods (music-shop.py's counter), worn pale where feet go, and a few paint spots.
COLOURS = {
    "wood": "#A8784A",  # pine legs, lighter than the counter so the ladder reads against it
    "wood-dark": "#6E4628",  # the counter-top brown: tread edges, the cap's sides, braces
    "wood-worn": "#C9A578",  # treads worn pale by forty years of boots
    "rope": "#D8C7A0",  # the spreader cord
    "steel": "#9E9BA8",  # hinge plates and the tread bolts
    "paint": "#E3C58A",  # Sign gold, spattered on the tray
    "paint-red": "#C4513A",  # an old red drip down one leg
}

#: Where the music shop places it (content's hotspot), behind the counter under the top shelf.
AT, TURN = (2.2, -3.2), 0.0

#: The top cap's height; the front legs run from FRONT_FOOT at the floor to FRONT_TOP under it.
TOP = 1.12
FRONT_FOOT, FRONT_TOP = 0.20, 0.03
BACK_FOOT, BACK_TOP = -0.21, -0.05
HALF = 0.21  # half the width between the legs' centres at the foot
NARROW = 0.17  # ... and at the top
#: The treads' heights (their top faces), and how deep each is.
TREADS = (0.38, 0.76)
TREAD_DEPTH = 0.13


def front_z(y: float) -> float:
    """How far forward the front legs are at height y."""
    return FRONT_FOOT + (FRONT_TOP - FRONT_FOOT) * y / TOP


def half_at(y: float) -> float:
    return HALF + (NARROW - HALF) * y / TOP


def legs(body: Body) -> None:
    for side in (-1, 1):
        # Front legs: square-ish rails, splayed out at the foot.
        tube(
            body,
            [(side * HALF, 0.0, FRONT_FOOT), (side * NARROW, TOP - 0.02, FRONT_TOP)],
            0.022,
            "wood",
            sides=4,
        )
        # Back legs: thinner, braced.
        tube(
            body,
            [(side * HALF, 0.0, BACK_FOOT), (side * NARROW, TOP - 0.03, BACK_TOP)],
            0.018,
            "wood",
            sides=4,
        )
        # Rubber-ish feet: dark blocks.
        box(body, (side * HALF - 0.026, 0.0, FRONT_FOOT - 0.03), (side * HALF + 0.026, 0.025, FRONT_FOOT + 0.03), "wood-dark")
        box(body, (side * HALF - 0.022, 0.0, BACK_FOOT - 0.026), (side * HALF + 0.022, 0.022, BACK_FOOT + 0.026), "wood-dark")
        # Hinge plate where the back leg meets the cap.
        box(body, (side * (NARROW + 0.018) - 0.004, TOP - 0.09, BACK_TOP - 0.03), (side * (NARROW + 0.018) + 0.004, TOP - 0.02, BACK_TOP + 0.03), "steel")
        # The rope spreader between front and back legs, sagging a little.
        y = 0.5
        tube(
            body,
            [
                (side * half_at(y), y, front_z(y) - 0.02),
                (side * half_at(y), y - 0.035, (front_z(y) + BACK_FOOT + (BACK_TOP - BACK_FOOT) * y / TOP) / 2),
                (side * half_at(y), y, BACK_FOOT + (BACK_TOP - BACK_FOOT) * y / TOP + 0.02),
            ],
            0.006,
            "rope",
            sides=4,
        )
    # Back cross-braces.
    for y in (0.28, 0.7):
        z = BACK_FOOT + (BACK_TOP - BACK_FOOT) * y / TOP - 0.005
        box(body, (-half_at(y), y - 0.018, z - 0.008), (half_at(y), y + 0.018, z + 0.008), "wood-dark")
    # An old red drip down the left front leg.
    y0, y1 = 0.62, 0.96
    box(body, (-half_at(y1) - 0.024, y0, front_z(y0) - 0.012), (-half_at(y1) - 0.018, y1, front_z(y1) + 0.012), "paint-red")


def treads(body: Body) -> None:
    for top in TREADS:
        z = front_z(top)
        w = half_at(top) + 0.01
        # The tread: a board with a darker nosing, worn pale in the middle.
        box(body, (-w, top - 0.025, z - TREAD_DEPTH + 0.03), (w, top - 0.004, z + 0.03), "wood")
        box(body, (-w * 0.62, top - 0.004, z - TREAD_DEPTH + 0.04), (w * 0.62, top, z + 0.02), "wood-worn")
        box(body, (-w, top - 0.03, z + 0.025), (w, top - 0.002, z + 0.04), "wood-dark")
        # Bolt heads at each end.
        for side in (-1, 1):
            box(body, (side * (w + 0.002) - 0.006, top - 0.02, z - 0.02), (side * (w + 0.002) + 0.006, top - 0.008, z - 0.008), "steel")


def cap(body: Body) -> None:
    # The top cap, and a paint-spattered tray hanging off the back of it.
    box(body, (-NARROW - 0.04, TOP - 0.04, BACK_TOP - 0.05), (NARROW + 0.04, TOP, FRONT_TOP + 0.05), "wood-dark")
    box(body, (-NARROW - 0.03, TOP, BACK_TOP - 0.04), (NARROW + 0.03, TOP + 0.012, FRONT_TOP + 0.04), "wood")
    # Paint spots on the cap.
    for x, z, r in ((-0.08, 0.0, 0.022), (0.05, -0.03, 0.016), (0.11, 0.02, 0.012)):
        box(body, (x - r, TOP + 0.012, z - r * 0.8), (x + r, TOP + 0.016, z + r * 0.8), "paint")
    # The tray, folded out behind at the spreader's height.
    y = 0.5
    zb = BACK_FOOT + (BACK_TOP - BACK_FOOT) * y / TOP
    box(body, (-0.15, y - 0.012, zb - 0.02), (0.15, y + 0.004, zb + 0.13), "wood")
    box(body, (-0.09, y + 0.004, zb + 0.01), (0.04, y + 0.008, zb + 0.08), "paint")


def raised_floor(name: str, top: float, z0: float, z1: float, half: float) -> bpy.types.Object:
    """A flat quad just under a tread's top, facing up: a raised floor the game stands someone on."""
    mesh = bpy.data.meshes.new(name)
    corners = [(-half, z0), (half, z0), (half, z1), (-half, z1)]
    mesh.from_pydata([blender((x, top - 0.006, z)) for x, z in corners], [], [(0, 3, 2, 1)])
    mesh.update()
    if mesh.polygons[0].normal.z < 0:
        mesh.polygons[0].flip()
    mesh.materials.append(bpy.data.materials["wood"])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build() -> bpy.types.Object:
    mats = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(mats)
    legs(body)
    treads(body)
    cap(body)
    ladder = body.finish("stepladder")
    # The treads' floors, each as wide and deep as its tread, just under its top.
    for k, top in enumerate(TREADS, start=1):
        z = front_z(top)
        floor = raised_floor(f"floor_tread{k}", top, z - TREAD_DEPTH + 0.03, z + 0.04, half_at(top) + 0.01)
        floor.parent = ladder
    return ladder


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build()
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"stepladder: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.25)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-music-shop.png"), "music-shop")


if __name__ == "__main__":
    main()
