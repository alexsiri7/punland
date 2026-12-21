"""A teal aerosol spray-paint can, object/spray-can: found in the back alley off the High Street
and used by Paws to graffiti the Co-op's NO FOXES sign into NO LOXES.

Built from scratch every run, <= 800 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z
front), with `anchor_grip` at mid-body.

    blender -b --factory-startup --python art/blender/spray-can.py -- \\
        --out frontend/public/models/objects/spray-can.glb \\
        [--previews docs/screenshots/blender/spray-can]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, rest

COLOURS = {
    "tin": "#B6C0C8",
    "tin-dark": "#56606A",
    "spray-teal": "#5FA39A",
    "label-cream": "#F0E8D4",
    "nozzle": "#F4EFE6",
    "ink": "#2A1C1A",
}


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Base chime + metallic lower rim
    lathe(body, [(0.0, 0.0), (0.0, 0.052), (0.014, 0.055), (0.022, 0.055)], "tin-dark", sides=14)
    # Teal painted can body
    lathe(body, [(0.022, 0.055), (0.185, 0.055)], "spray-teal", sides=14)
    # Cream horizontal wrap band in the middle of the can
    lathe(body, [(0.072, 0.0565), (0.132, 0.0565)], "label-cream", sides=14)
    # Little teal paint-drop stripe on the front of the label
    box(body, (-0.016, 0.088, 0.054), (0.016, 0.118, 0.059), "spray-teal")
    box(body, (-0.008, 0.118, 0.054), (0.008, 0.128, 0.059), "spray-teal")
    # Domed tin shoulder & collar
    lathe(
        body,
        [(0.185, 0.055), (0.200, 0.048), (0.214, 0.032), (0.220, 0.018), (0.224, 0.018)],
        "tin",
        sides=14,
    )
    # White plastic spray nozzle button with tiny dark spray dot on +Z
    lathe(body, [(0.224, 0.012), (0.244, 0.012), (0.246, 0.0)], "nozzle", sides=12)
    box(body, (-0.003, 0.232, 0.010), (0.003, 0.238, 0.014), "ink")
    # Paint drip running down the teal shoulder
    box(body, (0.014, 0.155, 0.052), (0.024, 0.190, 0.058), "spray-teal", placed((0, 0, -5), (0, 0, 0)))
    return body


def main() -> None:
    args = arguments("Build the back-alley aerosol spray-paint can (object/spray-can).")
    empty_scene()
    body = build()
    can = body.finish("spray-can")
    rest(can)
    anchor("anchor_grip", (0.0, 0.105, 0.0))
    tris = sum(len(p.vertices) - 2 for p in can.data.polygons)
    print(f"spray-can: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import ground, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(can, folder, 0.42)


if __name__ == "__main__":
    main()
