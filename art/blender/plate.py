"""The pub dinner plate, object/plate: a warm cream stoneware plate with bevelled lip, spray-teal
heritage pinstripe, and recessed well holding a golden crimped-crust pub pie with steam vents,
swirled creamy mash with dark gravy pool, a cluster of garden peas, and a sculpted silver knife
and 3-tine fork — carried by Dolly Partridge on her pub patrol round (#412).

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/plate.py -- \\
        --out frontend/public/models/objects/plate.glb \\
        [--previews docs/screenshots/blender/plate]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed

COLOURS = {
    "ceramic": "#EFECE4",        # crisp glazed stoneware matching butter-dish.py
    "ceramic-shade": "#D9D2C4",  # recessed well & underside foot shadow tone
    "ceramic-rim": "#5FA39A",    # STYLE.md spray-teal heritage crockery pinstripe
    "crust": "#CE984A",          # golden baked pie wall & crimped rim
    "crust-top": "#B0752E",      # richly glazed browned pie dome
    "mash": "#F4EAD0",           # creamy whipped mash potato
    "gravy": "#542C1A",          # rich pub onion gravy pool & pie vent fill
    "peas": "#4E8244",           # bright garden peas
    "silver": "#B4B1BC",         # pub cutlery metal
    "silver-dark": "#7B7884",    # cutlery handle accent
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_lathe_bands(
    body: Body,
    cx: float,
    cz: float,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 18,
    scallop_amp: float = 0.0,
    scallop_freq: int = 0,
    wobble: float = 0.0,
    phase: float = 0.0,
) -> None:
    """Flat-shaded surface of revolution; each segment `(y, r, part)` takes its lower ring's
    material. Faces point outwards where profile rises and inwards where it descends (never
    accidentally capping open rims)."""
    bm = body.bm
    rings = []
    for idx, (y, r, _) in enumerate(profile):
        if r <= 1e-6:
            rings.append([bm.verts.new(blender((cx, y, cz)))])
        else:
            ring = []
            for k in range(sides):
                t = 2 * math.pi * k / sides
                rad = r + (scallop_amp * math.sin(scallop_freq * t) if scallop_freq else 0.0)
                lift = wobble * math.sin(3 * t + phase + idx) if wobble else 0.0
                ring.append(bm.verts.new(blender((cx + rad * math.sin(t), y + lift, cz + rad * math.cos(t)))))
            rings.append(ring)
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        slot = _slot(body, profile[idx][2])
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False


def add_pea(body: Body, cx: float, y: float, cz: float, r: float = 0.0085) -> None:
    """Crisp faceted octahedral/diamond garden pea."""
    body.hull(
        [
            (cx + r, y + r * 0.85, cz),
            (cx - r, y + r * 0.85, cz),
            (cx, y + r * 1.72, cz),
            (cx, y + 0.0005, cz),
            (cx, y + r * 0.85, cz + r),
            (cx, y + r * 0.85, cz - r),
        ],
        "peas",
    )


def add_fork(body: Body, place: Place) -> None:
    """Sculpted silver pub fork with tapered handle, neck, shoulder, and 3 distinct tines."""
    # Tapered handle (handle tail -> waist -> shoulder).
    body.hull(
        [
            place((-0.0055, 0.000, -0.072)),
            place((0.0055, 0.000, -0.072)),
            place((0.0045, 0.0045, -0.070)),
            place((-0.0045, 0.0045, -0.070)),
            place((-0.0032, 0.000, 0.014)),
            place((0.0032, 0.000, 0.014)),
            place((0.0028, 0.0042, 0.014)),
            place((-0.0028, 0.0042, 0.014)),
        ],
        "silver",
    )
    # Curved shoulder base of fork head.
    body.hull(
        [
            place((-0.0032, 0.000, 0.012)),
            place((0.0032, 0.000, 0.012)),
            place((0.0028, 0.0042, 0.012)),
            place((-0.0028, 0.0042, 0.012)),
            place((-0.0110, 0.001, 0.032)),
            place((0.0110, 0.001, 0.032)),
            place((0.0102, 0.0052, 0.032)),
            place((-0.0102, 0.0052, 0.032)),
        ],
        "silver",
    )
    # Three crisp tapered fork tines!
    for tx in (-0.0078, 0.0, 0.0078):
        body.hull(
            [
                place((tx - 0.0020, 0.001, 0.030)),
                place((tx + 0.0020, 0.001, 0.030)),
                place((tx + 0.0018, 0.0050, 0.030)),
                place((tx - 0.0018, 0.0050, 0.030)),
                place((tx - 0.0010, 0.004, 0.066)),
                place((tx + 0.0010, 0.004, 0.066)),
                place((tx + 0.0008, 0.0068, 0.066)),
                place((tx - 0.0008, 0.0068, 0.066)),
            ],
            "silver",
        )


def add_knife(body: Body, place: Place) -> None:
    """Sculpted silver pub dinner knife with bevelled handle and rounded-tip blade."""
    # Handle
    body.hull(
        [
            place((-0.0058, 0.000, -0.072)),
            place((0.0058, 0.000, -0.072)),
            place((0.0048, 0.0056, -0.070)),
            place((-0.0048, 0.0056, -0.070)),
            place((-0.0046, 0.000, 0.004)),
            place((0.0046, 0.000, 0.004)),
            place((0.0038, 0.0052, 0.004)),
            place((-0.0038, 0.0052, 0.004)),
        ],
        "silver-dark",
    )
    # Tapered dinner blade
    body.hull(
        [
            place((-0.0042, 0.001, 0.002)),
            place((0.0042, 0.001, 0.002)),
            place((0.0038, 0.0040, 0.002)),
            place((-0.0038, 0.0040, 0.002)),
            place((-0.0065, 0.001, 0.056)),
            place((0.0055, 0.001, 0.064)),
            place((0.0020, 0.0026, 0.072)),
            place((-0.0035, 0.0026, 0.070)),
        ],
        "silver",
    )


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Sculpted cream stoneware dinner plate (28.6 cm wide, resting cleanly on y = 0) with
    #    recessed foot ring, bevelled lip, crisp spray-teal heritage pinstripe, and open concave well!
    plate_prof = [
        (0.0000, 0.000, "ceramic-shade"),
        (0.0000, 0.086, "ceramic-shade"),
        (0.0070, 0.098, "ceramic"),
        (0.0200, 0.138, "ceramic"),
        (0.0255, 0.144, "ceramic-rim"),
        (0.0285, 0.144, "ceramic-rim"),
        (0.0285, 0.135, "ceramic-rim"),
        (0.0250, 0.130, "ceramic"),
        (0.0155, 0.098, "ceramic-shade"),
        (0.0135, 0.088, "ceramic"),
        (0.0135, 0.000, "ceramic"),
    ]
    add_lathe_bands(body, 0.0, 0.0, plate_prof, sides=20)

    # 2. Hero golden-crust pub pie on the left-rear (-0.036, -0.014) with crimped scalloped pastry
    #    edge, browned domed lid, crisp X-cut steam vent showing dark gravy, and pastry leaf!
    px, pz = -0.036, -0.014
    pie_prof = [
        (0.0135, 0.050, "crust"),
        (0.0440, 0.056, "crust"),
        (0.0500, 0.062, "crust"),
        (0.0560, 0.063, "crust"),
        (0.0585, 0.055, "crust-top"),
        (0.0665, 0.044, "crust-top"),
        (0.0720, 0.024, "crust-top"),
        (0.0735, 0.000, "crust-top"),
    ]
    add_lathe_bands(body, px, pz, pie_prof, sides=16, scallop_amp=0.0024, scallop_freq=8)
    # Dark steaming X-cut vent slash atop the pie dome.
    for yaw in (28.0, -62.0):
        pv = placed(turn=(0, yaw, 0), move=(px, 0.0725, pz))
        box(body, (-0.018, -0.001, -0.0028), (0.018, 0.0022, 0.0028), "gravy", place=pv)
    # Small decorative golden pastry leaf resting beside the vent.
    pl = placed(turn=(10, 42, -6), move=(px + 0.016, 0.070, pz + 0.012))
    body.hull(
        [
            pl((0.0, 0.0, -0.012)),
            pl((0.007, 0.0025, 0.0)),
            pl((0.0, 0.0015, 0.013)),
            pl((-0.007, 0.0025, 0.0)),
            pl((0.0, 0.0045, 0.0)),
        ],
        "crust",
    )

    # 3. Swirled creamy mash potato mound on the right-rear (0.046, -0.022) with rich dark gravy
    #    pooled in its crown dimple and trickling into the well!
    mx, mz = 0.046, -0.022
    mash_prof = [
        (0.0135, 0.044, "mash"),
        (0.0260, 0.046, "mash"),
        (0.0390, 0.038, "mash"),
        (0.0485, 0.026, "mash"),
        (0.0525, 0.018, "mash"),
        (0.0480, 0.014, "gravy"),
        (0.0470, 0.000, "gravy"),
    ]
    add_lathe_bands(body, mx, mz, mash_prof, sides=14, wobble=0.0022, phase=0.8)
    # Rich gravy pool nestled between the pie and the mash!
    add_lathe_bands(
        body,
        0.016,
        -0.010,
        [(0.0140, 0.034, "gravy"), (0.0156, 0.026, "gravy"), (0.0162, 0.000, "gravy")],
        sides=12,
    )
    # Glossy gravy puddle sitting atop the mash crater.
    add_lathe_bands(
        body,
        mx,
        mz,
        [(0.049, 0.020, "gravy"), (0.0522, 0.016, "gravy"), (0.0528, 0.000, "gravy")],
        sides=10,
    )

    # 4. Generous lively cluster of bright green garden peas in the front-right of the well.
    pea_coords = (
        (-0.006, 0.054, 0.0085),
        (0.010, 0.046, 0.0090),
        (0.026, 0.052, 0.0085),
        (0.044, 0.044, 0.0088),
        (0.058, 0.032, 0.0082),
        (0.018, 0.064, 0.0084),
        (0.036, 0.062, 0.0086),
        (0.004, 0.068, 0.0078),
        (0.050, 0.054, 0.0080),
        # Second-layer perched peas for natural heap volume!
        (0.020, 0.054, 0.0080),
        (0.036, 0.048, 0.0078),
    )
    for i, (gx, gz, gr) in enumerate(pea_coords):
        py = 0.0235 if i >= 9 else 0.0135
        add_pea(body, gx, py, gz, r=gr)

    # 5. Sculpted silver fork & knife resting cleanly on the right rim.
    add_fork(body, placed(turn=(0.0, -8.0, -2.0), move=(0.094, 0.025, 0.002)))
    add_knife(body, placed(turn=(0.0, -13.0, -3.0), move=(0.114, 0.027, -0.004)))

    return body


def main() -> None:
    args = arguments("Build the pub dinner plate prop (object/plate).")
    empty_scene()
    obj = build().finish("plate")
    anchor("anchor_grip", (0.0, 0.005, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"plate: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.34)
        centre = blender((0.0, 0.035, 0.0))
        cam = camera("above", centre + blender((0.0, 1.0, 1.0)), centre, ortho=0.36)
        obj.rotation_euler = (0.0, 0.0, math.radians(-24))
        render(os.path.join(folder, "above.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
