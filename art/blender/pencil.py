"""A reporter's wooden pencil prop, object/pencil (items.json: pencil): a classic hexagonal
mustard-gold lacquered pencil with a dusty-rose bevelled eraser, ribbed brass ferrule with
crimped collar rings, scalloped hexagonal paint-to-wood transition, tapered shaved cedar wood
cone, and a crisp dark graphite point, plus `anchor_grip`.

    blender -b --factory-startup --python art/blender/pencil.py -- \\
        --out frontend/public/models/objects/pencil.glb \\
        [--previews docs/screenshots/blender/pencil]

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, lathe, placed, rest

# STYLE.md indie-dusk palette — warm mustard-gold lacquer, brass ferrule, dusty-rose eraser.
COLOURS = {
    "mustard": "#D99F3D",      # Classic hexagonal mustard-gold pencil body
    "mustard-band": "#B97D28", # Subtle darker stamped side accent / heel stripe
    "eraser": "#C87878",       # Dusty-rose bevelled rubber eraser
    "brass": "#C99A54",        # STYLE.md Lamp amber: ferrule sleeve
    "brass-rib": "#E3C58A",    # STYLE.md Sign gold: raised ribbed ferrule rings
    "brass-crimp": "#8D632E",  # Recessed antique brass crimp grooves
    "wood": "#E6C79C",         # Shaved warm cedar wood cone
    "graphite": "#4C505E",     # Crisp slate-graphite lead point (reads cleanly over #26272E bag slot)
    "ink": "#2A1C1A",          # Stamped "HB" / reporter mark band along front hex face
}

#: Axial dimensions in the pencil's upright frame (metres), before tilting into display pose.
#: Chunky stylized indie-dusk proportions so hexagonal facets and ferrule ribs read cleanly at 128 px.
R_HEX = 0.0086
Y_ERASER_0 = 0.000
Y_ERASER_1 = 0.017
Y_FERRULE_1 = 0.036
Y_SHAFT_1 = 0.146
Y_WOOD_1 = 0.175
Y_TIP = 0.194

#: Jaunty diagonal display angle so the pencil fills the 3D bag tile cleanly and reads in hand.
TILT_Z = -34.0  # leans top-right (+X) so eraser base rests sturdily on y = 0


def add_hex_to_cone_transition(body: Body, y0: float, y1: float, r_hex: float, r_tip: float, place: Place) -> None:
    """Scalloped 6-sided cedar wood cone meeting the hexagonal mustard shaft cleanly."""
    # Build as a 6-sided tapered lathe aligned with the hex shaft's exact vertices so every
    # hexagonal facet transitions straight into the tapered shaved wood cone.
    lathe(
        body,
        [(y0, r_hex * 0.99), (y0 + 0.004, r_hex * 0.94), (y1, r_tip)],
        "wood",
        place=place,
        sides=6,
    )


def build() -> tuple[Body, Place]:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Rotate 30 deg about Y so a flat hexagonal facet faces directly +Z (front), then tilt diagonally.
    p = placed((0.0, 30.0, TILT_Z), (0.0, 0.0, 0.0))
    p_stamp = placed((0.0, 0.0, TILT_Z), (0.0, 0.0, 0.0))

    # 1. Dusty-rose bevelled cylindrical eraser at the base
    lathe(
        body,
        [
            (Y_ERASER_0, 0.0),
            (Y_ERASER_0, R_HEX * 0.68),
            (Y_ERASER_0 + 0.0028, R_HEX * 0.90),
            (Y_ERASER_0 + 0.0055, R_HEX * 0.96),
            (Y_ERASER_1 + 0.001, R_HEX * 0.96),
            (Y_ERASER_1 + 0.001, 0.0),
        ],
        "eraser",
        place=p,
        sides=12,
    )

    # 2. Ribbed brass ferrule with raised gold rings and dark crimp bands
    ferrule_profile = [
        (Y_ERASER_1 - 0.001, 0.0),
        (Y_ERASER_1 - 0.001, R_HEX * 1.01),
        (Y_ERASER_1 + 0.003, R_HEX * 1.03),
        (Y_FERRULE_1, R_HEX * 1.03),
        (Y_FERRULE_1 + 0.0015, R_HEX * 0.99),
        (Y_FERRULE_1 + 0.0015, 0.0),
    ]
    lathe(body, ferrule_profile, "brass", place=p, sides=12)

    # Three crisp raised bright-gold ferrule ribs
    for ry in (Y_ERASER_1 + 0.0045, Y_ERASER_1 + 0.0095, Y_ERASER_1 + 0.0145):
        lathe(
            body,
            [
                (ry - 0.0014, R_HEX * 1.01),
                (ry - 0.0007, R_HEX * 1.11),
                (ry + 0.0007, R_HEX * 1.11),
                (ry + 0.0014, R_HEX * 1.01),
            ],
            "brass-rib",
            place=p,
            sides=12,
        )

    # Two dark brass crimp rings between the ribs
    for cy in (Y_ERASER_1 + 0.0070, Y_ERASER_1 + 0.0120):
        lathe(
            body,
            [
                (cy - 0.0008, R_HEX * 1.00),
                (cy - 0.0004, R_HEX * 1.055),
                (cy + 0.0004, R_HEX * 1.055),
                (cy + 0.0008, R_HEX * 1.00),
            ],
            "brass-crimp",
            place=p,
            sides=12,
        )

    # 3. Classic hexagonal mustard-gold lacquered wood barrel (6 crisp flat facets!)
    lathe(
        body,
        [
            (Y_FERRULE_1, 0.0),
            (Y_FERRULE_1, R_HEX),
            (Y_SHAFT_1, R_HEX),
            (Y_SHAFT_1, 0.0),
        ],
        "mustard",
        place=p,
        sides=6,
    )

    # Subtle dark-gold lacquer collar & stamped reporter ink stripe on the front-facing hex facets
    lathe(
        body,
        [
            (Y_FERRULE_1 + 0.001, R_HEX * 1.01),
            (Y_FERRULE_1 + 0.005, R_HEX * 1.01),
        ],
        "mustard-band",
        place=p,
        sides=6,
    )
    # Crisp printed ink dash bars centered on the flat front (+Z) hex face ("PUNLAND NO.2 HB")
    fz = R_HEX * math.cos(math.pi / 6.0)
    for sy0, sy1 in ((0.054, 0.072), (0.078, 0.102), (0.108, 0.118)):
        box(body, (-0.0014, sy0, fz - 0.0002), (0.0014, sy1, fz + 0.0006), "ink", place=p_stamp)

    # 4. Tapered shaved cedar wood cone
    r_lead = 0.0036
    add_hex_to_cone_transition(body, Y_SHAFT_1 - 0.0005, Y_WOOD_1, R_HEX, r_lead, p)

    # 5. Crisp dark graphite point with a bevelled writing tip that reads clearly in the 128px bag tile
    lathe(
        body,
        [
            (Y_WOOD_1 - 0.0004, 0.0),
            (Y_WOOD_1 - 0.0004, r_lead * 1.03),
            (Y_TIP - 0.0018, 0.0013),
            (Y_TIP, 0.0),
        ],
        "graphite",
        place=p,
        sides=8,
    )

    return body, p


def main() -> None:
    args = arguments("Build the reporter's wooden pencil prop (object/pencil).")
    empty_scene()
    body, place = build()
    obj = body.finish("pencil")
    shift = rest(obj)
    # Place anchor_grip right at the mid-shaft finger grip position!
    grip_local = place((0.0, 0.095, 0.0))
    grip = gltf(blender(grip_local) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"pencil: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.20, held=True)


if __name__ == "__main__":
    main()
