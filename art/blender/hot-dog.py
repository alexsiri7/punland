"""Gordon Ram-sey's new dish, object/hot-dog: a hot dog too long for its plate, with the plate's meal
states `state_full` (the whole thing, a zigzag of mustard on it), `state_half` (half of it, the
eaten end bitten off) and `state_empty` (crumbs and a streak of mustard), plus `anchor_grip`. The
plate is the pub's own (art/blender/plate-of-chips.py).

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/hot-dog.py -- \\
        --out frontend/public/models/objects/hot-dog.glb \\
        [--previews docs/screenshots/blender/hot-dog]
"""

import math
import os
import sys
from importlib import import_module

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import ellipsoid, pipe
from lib.palette import material
from lib.props import box, placed

chips = import_module("plate-of-chips")

COLOURS = {
    **{k: v for k, v in chips.COLOURS.items() if k.startswith("ceramic")},
    "bun": "#D59A4C",
    "bun-dark": "#A86A2C",
    "crumb": "#EFD9A6",
    "sausage": "#A8432F",
    "sausage-cut": "#C97A5E",
    "mustard": "#EBC04A",
}

#: The sausage's top runs at this height, over the plate's well.
TOP = 0.052


def bun(body: Body, x0: float, x1: float) -> None:
    """The bun's two sides from `x0` to `x1`, open along the top, its underside toasted."""
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    ellipsoid(body, (mid, 0.026, 0.0), (half * 0.96, 0.012, 0.030), "bun-dark", segs=10, rings=4)
    for side in (-1, 1):
        ellipsoid(body, (mid, 0.036, side * 0.026), (half, 0.021, 0.018), "bun", segs=10, rings=5)


def sausage(body: Body, x0: float, x1: float, bitten: bool) -> None:
    spine = [(x0, TOP + 0.003, 0.0), (x0 + 0.014, TOP - 0.002, 0.0), ((x0 + x1) / 2, TOP - 0.005, 0.0)]
    radii = [0.007, 0.0135, 0.0150]
    if bitten:
        spine.append((x1, TOP - 0.005, 0.0))
        radii.append(0.0148)
    else:
        spine += [(x1 - 0.014, TOP - 0.002, 0.0), (x1, TOP + 0.003, 0.0)]
        radii += [0.0135, 0.007]
    pipe(body, spine, radii, "sausage", sides=8)
    if bitten:
        ellipsoid(body, (x1, TOP - 0.005, 0.0), (0.004, 0.0128, 0.0128), "sausage-cut", segs=8, rings=4)


def mustard(body: Body, x0: float, x1: float, y: float) -> None:
    n = max(3, round((x1 - x0) / 0.018))
    pipe(
        body,
        [(x0 + (x1 - x0) * k / n, y, 0.0072 if k % 2 else -0.0072) for k in range(n + 1)],
        0.0032,
        "mustard",
        sides=5,
    )


def build_states(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> dict[str, bpy.types.Object]:
    full = Body(mats)
    bun(full, -0.128, 0.128)
    # Longer than its bun and its plate, both ends hanging over.
    sausage(full, -0.172, 0.172, False)
    mustard(full, -0.135, 0.135, TOP + 0.0095)

    half = Body(mats)
    bun(half, -0.128, 0.006)
    ellipsoid(half, (0.004, 0.034, 0.0), (0.006, 0.015, 0.034), "crumb", segs=8, rings=4)
    sausage(half, -0.172, 0.016, True)
    mustard(half, -0.135, 0.000, TOP + 0.0095)

    empty = Body(mats)
    for i, (x, z, s) in enumerate(((-0.050, 0.018, 0.0065), (-0.018, -0.030, 0.005), (0.022, 0.026, 0.006), (0.048, -0.012, 0.005), (0.004, 0.006, 0.0045))):
        box(empty, (-s, 0.0, -s * 0.7), (s, s * 0.7, s * 0.7), "bun" if i % 2 else "bun-dark", place=placed(turn=(0, i * 41, 0), move=(x, 0.0135, z)))
    mustard(empty, -0.040, 0.020, 0.0150)

    states = {"state_full": full, "state_half": half, "state_empty": empty}
    out = {}
    for name, body in states.items():
        out[name] = body.finish(name)
        out[name].parent = parent
    return out


def main() -> None:
    args = arguments("Build Gordon's hot dog with full/half/empty states (object/hot-dog).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = chips.build_base(mats)
    root.name = "hot-dog"
    states = build_states(mats, root)
    anchor("anchor_grip", (0.0, 0.014, 0.0))
    print(f"hot-dog: {sum(len(p.vertices) - 2 for o in (root, *states.values()) for p in o.data.polygons)} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()

        def show_only(name: str) -> None:
            for other, obj in states.items():
                obj.hide_render = other != name

        show_only("state_full")
        turnaround(root, folder, 0.36)
        centre = blender((0.0, 0.032, 0.0))
        cam = camera("above", centre + blender((0.0, 0.95, 0.95)), centre, ortho=0.40)
        root.rotation_euler = (0.0, 0.0, math.radians(-24))
        for file, name in (("above", "state_full"), ("state-half", "state_half"), ("state-empty", "state_empty")):
            show_only(name)
            render(os.path.join(folder, f"{file}.png"), cam)


if __name__ == "__main__":
    main()
