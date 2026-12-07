"""The empty pint glass, object/empty-glass, and a tray of them, object/glass-tray (#488): Act 2's
closing-up at The Three Crows. A nonic pint (the straight British pub pint with the bulge under
the rim), drunk dry: a last finger of ale in the bottom and rings of foam lacing left down the
inside, which read through the glass as pale bands. Open at the top, so a look from above sees
the dregs. Built from scratch every run, <= 2,000 tris each, origin at the middle of the resting
base (y = 0), glTF axes, with `anchor_grip` (and `anchor_grip_front` on the tray, carried in both
hands). The tray is the waitress's round pub tray (art/blender/tray.py) stacked with three empties.

    blender -b --factory-startup --python art/blender/empty-glass.py -- \\
        --out frontend/public/models/objects/empty-glass.glb \\
        [--tray frontend/public/models/objects/glass-tray.glb] \\
        [--previews docs/screenshots/blender/empty-glass]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from lib.build import Body, anchor, blender
from lib.export import empty_scene, export_glb
from lib.palette import material

# The tray's own glass, ale and froth (art/blender/tray.py), so the pub's glasses match.
COLOURS = {
    "glass": "#A9C0BE",
    "glass-rim": "#D8E4E0",
    "foam": "#F0EAE0",
    "beer": "#C98532",
    "wood": "#5A3822",
    "wood-dark": "#321E12",
    "brass": "#C9A86A",
    "cloth": "#D9CDB4",
}

SIDES = 14
#: The nonic pint's outside, (height, radius) from the foot up: a heavy foot, a straight taper,
#: the bulge three-quarters up and the rim. Inside, the walls are WALL thick.
OUTSIDE = [
    (0.000, 0.029),
    (0.012, 0.030),
    (0.105, 0.038),
    (0.118, 0.043),
    (0.128, 0.043),
    (0.138, 0.040),
    (0.158, 0.042),
]
WALL = 0.0035
FOOT = 0.016


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _lathe(
    body: Body,
    centre: tuple[float, float, float],
    profile: list[tuple[float, float]],
    part: str,
    sides: int = SIDES,
    wobble: float = 0.0,
    phase: float = 0.0,
) -> None:
    """A surface of revolution about the vertical line through `centre`, through the (height,
    radius) `profile` in order. A radius of 0 at either end closes it to a point; faces point
    outwards where the profile runs up, inwards where it runs back down. `wobble` lifts each
    ring's points up and down a little round it, for a ragged edge such as foam lacing."""
    bm = body.bm
    slot = _slot(body, part)
    cx, cy, cz = centre
    rings = []
    for i, (y, r) in enumerate(profile):
        if r == 0:
            rings.append([bm.verts.new(blender((cx, cy + y, cz)))])
            continue
        ring = []
        for k in range(sides):
            t = 2 * math.pi * k / sides
            lift = wobble * math.sin(3 * t + phase + i) * (1 if i % 2 else -1) if wobble else 0.0
            ring.append(
                bm.verts.new(blender((cx + r * math.sin(t), cy + y + lift, cz + r * math.cos(t))))
            )
        rings.append(ring)
    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                quad = (a[0], b[j], b[k])
            elif len(b) == 1:
                quad = (a[k], a[j], b[0])
            else:
                quad = (a[k], a[j], b[j], b[k])
            faces.append(bm.faces.new(quad))
    for f in faces:
        f.material_index = slot
        f.smooth = False


def pint(
    body: Body,
    at: tuple[float, float, float] = (0.0, 0.0, 0.0),
    phase: float = 0.0,
    sides: int = SIDES,
    lean: bool = False,
) -> None:
    """One empty nonic pint standing at `at`, round in `sides` facets; a `lean` one (on a tray)
    has no underside and two lines of lacing, to keep the tray in its budget."""

    def lathe(*args, **kwargs) -> None:
        _lathe(*args, sides=sides, **kwargs)

    inside = [(y, r - WALL) for y, r in OUTSIDE if y > FOOT]
    rim = OUTSIDE[-1][0]
    # The outer wall up from the centre of the foot, then the rim.
    lathe(body, at, OUTSIDE if lean else [(0.0, 0.0), *OUTSIDE], "glass")
    lathe(body, at, [(rim, OUTSIDE[-1][1]), (rim, OUTSIDE[-1][1] - WALL)], "glass-rim")
    # The inner wall back down to the floor of the glass (faces turned inwards).
    floor = FOOT
    inner = [(rim, OUTSIDE[-1][1] - WALL), *reversed(inside), (floor, 0.025)]
    lathe(body, at, inner, "glass")
    # The dregs: a finger of ale on the floor, with a skin of foam on it.
    dregs = floor + 0.010
    lathe(body, at, [(floor, 0.025), (dregs, 0.0262), (dregs, 0.0)], "beer")
    lathe(body, at, [(dregs + 0.0005, 0.0262), (dregs + 0.0025, 0.018), (dregs + 0.003, 0.0)], "foam")
    # The dregs seen through the glass, just proud of its outside: a band of ale over the foot.
    lathe(
        body,
        at,
        [(FOOT - 0.002, _radius(FOOT - 0.002) + 0.0002), (FOOT - 0.002, _radius(FOOT - 0.002) + 0.0008),
         (dregs, _radius(dregs) + 0.0008), (dregs, _radius(dregs) + 0.0002)],
        "beer",
    )
    lathe(
        body,
        at,
        [(dregs, _radius(dregs) + 0.0002), (dregs, _radius(dregs) + 0.0009),
         (dregs + 0.004, _radius(dregs + 0.004) + 0.0009), (dregs + 0.004, _radius(dregs + 0.004) + 0.0002)],
        "foam",
    )
    # Foam lacing: a ragged pale line round part of the glass where each mouthful stopped, with
    # drips hanging off it, seen through the glass, so laid just proud of the outside.
    lines = ((0.052, 0.4, 0.55, 2), (0.080, 2.1, 0.7, 3), (0.108, 4.0, 0.8, 3))
    for y, start, span, drips in lines[1:] if lean else lines:
        lacing(body, at, y, phase + start, span, drips, sides)
    # Foam clinging under the rim, inside: what is seen first from above.
    y0, y1 = rim - 0.018, rim - 0.006
    lathe(
        body,
        at,
        [(y1, _radius(y1) - WALL - 0.0004), (y0, _radius(y0) - WALL - 0.0004)],
        "foam",
    )


def lacing(body: Body, at, y: float, start: float, span: float, drips: int, sides: int = SIDES) -> None:
    """One line of foam lacing at height `y`, from angle `start` round `span` of the glass (a
    share of the whole turn), its lower edge dipping into `drips` drips."""
    bm = body.bm
    slot = _slot(body, "foam")
    steps = max(4, round(sides * 2 * span))
    cx, cy, cz = at
    top, bottom = [], []
    for i in range(steps + 1):
        u = i / steps
        t = start + 2 * math.pi * span * u
        # A thick line in the middle, thinning to the ends; each drip a deeper point.
        thick = 0.004 * math.sin(math.pi * u) + 0.0012
        drip = 0.010 * max(0.0, math.cos(math.pi * drips * u * 2)) ** 6 * math.sin(math.pi * u)
        y_top = y + 0.0015 * math.sin(7 * t)
        y_bot = y_top - thick - drip
        for out, h in ((top, y_top), (bottom, y_bot)):
            r = _radius(h) + 0.0009
            out.append(bm.verts.new(blender((cx + r * math.sin(t), cy + h, cz + r * math.cos(t)))))
    for i in range(steps):
        face = bm.faces.new((bottom[i], bottom[i + 1], top[i + 1], top[i]))
        face.material_index = slot
        face.smooth = False


def _radius(y: float) -> float:
    """The outside's radius at height `y`."""
    for (ya, ra), (yb, rb) in zip(OUTSIDE, OUTSIDE[1:]):
        if ya <= y <= yb:
            return ra + (rb - ra) * (y - ya) / (yb - ya)
    return OUTSIDE[-1][1]


def glass() -> bpy.types.Object:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    pint(body)
    return body.finish("empty-glass")


def tray() -> bpy.types.Object:
    """The round pub tray, its gallery rim, a bar towel folded over one side, and three
    empties."""
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    _lathe(
        body,
        (0, 0, 0),
        [(0.0, 0.0), (0.0, 0.168), (0.014, 0.178), (0.032, 0.184), (0.032, 0.170), (0.016, 0.164), (0.016, 0.0)],
        "wood",
        sides=20,
    )
    _lathe(body, (0, 0, 0), [(0.030, 0.185), (0.036, 0.186), (0.036, 0.174), (0.030, 0.173)], "brass", sides=20)
    _lathe(body, (0, 0, 0), [(0.0162, 0.150), (0.0162, 0.146)], "wood-dark", sides=20)
    for i, (x, z) in enumerate(((-0.070, 0.040), (0.062, 0.058), (0.010, -0.070))):
        pint(body, (x, 0.016, z), phase=1.7 * i, sides=10, lean=True)
    # A bar towel thrown over the gallery at the back.
    body.hull(
        [
            (sx * 0.075, y, z)
            for sx in (-1, 1)
            for y, z in ((0.017, -0.115), (0.022, -0.115), (0.038, -0.180), (0.044, -0.176), (0.0, -0.196), (0.006, -0.200))
        ],
        "cloth",
    )
    return body.finish("glass-tray")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Build the empty pint glass and the glass tray.")
    parser.add_argument("--out", required=True, help="the empty glass's glb")
    parser.add_argument("--tray", help="the glass tray's glb")
    parser.add_argument("--previews", help="a folder for the preview images (tray in <folder>/../glass-tray)")
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    args = parser.parse_args(argv)

    for name, make, out, grip_name, grip, size in (
        ("empty-glass", glass, args.out, "anchor_grip", (0.0, 0.075, 0.0), 0.2),
        # Held in front in both hands (carry): grip sits below and behind the tray so its base
        # rests on the holder's raised hands clear of the chest.
        ("glass-tray", tray, args.tray, "anchor_grip_front", (0.0, -0.19, -0.15), 0.42),
    ):
        if out is None:
            continue
        empty_scene()
        obj = make()
        anchor(grip_name, grip)
        export_glb(os.path.abspath(out))
        if args.previews:
            from lib.preview import camera, ground, render, stage, turnaround

            folder = args.previews if name == "empty-glass" else os.path.join(os.path.dirname(os.path.abspath(args.previews)), name)
            os.makedirs(folder, exist_ok=True)
            stage()
            ground()
            turnaround(obj, os.path.abspath(folder), size)
            # From above, as a table is seen: the dregs and the lacing inside.
            centre = blender((0, size / 3, 0))
            cam = camera("above", centre + blender((0, 4.5, 4.5)), centre, ortho=size * 1.25)
            obj.rotation_euler = (0, 0, math.radians(-30))
            render(os.path.join(os.path.abspath(folder), "above.png"), cam)


if __name__ == "__main__":
    main()
