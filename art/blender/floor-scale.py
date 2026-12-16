"""An old shop floor scale with a big round dial, object/floor-scale (#950): a vintage cast-iron
and Co-op green platform weighing scale for weighing the cheese sack. Heavy chamfered cast-iron
base on four corner levelling feet, ribbed platform deck with brass edge trim, flared rear column
with brass zero-adjust knob and maker's plaque, and a big round cream enamel dial with brass bezel,
radial weight tick marks and a bold crimson pointer needle.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/floor-scale.py -- \\
        --out frontend/public/models/objects/floor-scale.glb \\
        [--previews docs/screenshots/blender/floor-scale]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, prism
from lib.palette import material
from lib.props import box, lathe, placed

# STYLE.md indie-dusk + Co-op vintage shop enamel palette.
COLOURS = {
    "iron": "#26272E",       # STYLE.md Slot: cast-iron frame, column base & feet
    "iron-mid": "#3A3C46",   # STYLE.md Slot edge: weighing platform & bevelled trim
    "enamel": "#24473A",     # Co-op vintage green: painted column & dial drum housing
    "enamel-hi": "#345E4E",  # Lighter green bezel shoulder & collar accents
    "brass": "#C99A54",      # STYLE.md Lamp amber: antique brass dial bezel & plaque
    "brass-hi": "#E3C58A",   # STYLE.md Sign gold: bright brass dial centre hub & trim
    "dial": "#EFECE4",       # Warm cream enamel dial face
    "ink": "#2A1C1A",        # STYLE.md Ink: radial weight ticks & scale markings
    "needle": "#C8483B",     # STYLE.md Poster red: bold weight pointer needle & red zone
    "rubber": "#4A464E",     # STYLE.md Kerb: ribbed rubber platform mat
}


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Four sturdy turned cast-iron levelling feet resting cleanly on y = 0
    for fx in (-0.235, 0.235):
        for fz in (-0.225, 0.225):
            lathe(
                body,
                [(0.000, 0.0), (0.000, 0.028), (0.012, 0.032), (0.034, 0.024), (0.042, 0.020), (0.042, 0.0)],
                "iron",
                placed(move=(fx, 0.0, fz)),
                sides=8,
            )

    # 2. Heavy bevelled cast-iron chassis frame (y = 0.034..0.098)
    block(body, (-0.275, 0.034, -0.265), (0.275, 0.098, 0.265), "iron", chamfer=0.012)
    # Recessed decorative green skirt panels along front and sides of chassis
    block(body, (-0.235, 0.046, 0.260), (0.235, 0.086, 0.272), "enamel", chamfer=0.004)
    for sx in (-1.0, 1.0):
        block(body, (sx * 0.270, 0.046, -0.215), (sx * 0.281, 0.086, 0.215), "enamel", chamfer=0.004)

    # 3. Raised weighing platform deck protruding toward the front (+Z) for the cheese sack
    block(body, (-0.248, 0.098, -0.115), (0.248, 0.128, 0.250), "iron-mid", chamfer=0.008)
    # Brass rim trim along the front & sides of the platform
    block(body, (-0.254, 0.112, 0.244), (0.254, 0.126, 0.256), "brass", chamfer=0.003)
    # Dark ribbed rubber weighing mat on top of the platform (y = 0.128..0.138)
    block(body, (-0.222, 0.126, -0.092), (0.222, 0.136, 0.224), "rubber", chamfer=0.004)
    for rz in (-0.060, -0.010, 0.040, 0.090, 0.140, 0.190):
        box(body, (-0.205, 0.135, rz - 0.011), (0.205, 0.142, rz + 0.011), "iron")

    # 4. Flared vintage cast-iron rear column rising at z = -0.195 (y = 0.096..0.84)
    col_z = -0.195
    # Moulded pedestal plinth at bottom of column
    block(body, (-0.115, 0.094, col_z - 0.068), (0.115, 0.165, col_z + 0.068), "iron", chamfer=0.012)
    block(body, (-0.095, 0.160, col_z - 0.058), (0.095, 0.205, col_z + 0.058), "enamel", chamfer=0.010)
    # Tapered octagonal cast-iron column shaft (flared at bottom, slender at top)
    lathe(
        body,
        [
            (0.200, 0.066),
            (0.240, 0.058),
            (0.500, 0.048),
            (0.750, 0.042),
            (0.785, 0.054),
            (0.815, 0.056),
            (0.845, 0.046),
        ],
        "enamel",
        placed(move=(0.0, 0.0, col_z)),
        sides=8,
    )
    # Brass decorative collar rings mid-column and below the dial
    for cy, cr in ((0.225, 0.064), (0.795, 0.058)):
        lathe(
            body,
            [(cy - 0.010, cr - 0.004), (cy - 0.006, cr), (cy + 0.006, cr), (cy + 0.010, cr - 0.004)],
            "brass",
            placed(move=(0.0, 0.0, col_z)),
            sides=10,
        )

    # Small vintage brass maker's plaque mounted on the front of the column
    block(body, (-0.046, 0.440, col_z + 0.044), (0.046, 0.560, col_z + 0.056), "brass", chamfer=0.004)
    block(body, (-0.036, 0.452, col_z + 0.054), (0.036, 0.548, col_z + 0.060), "iron", chamfer=0.002)
    for py in (0.480, 0.505, 0.528):
        box(body, (-0.026, py - 0.004, col_z + 0.059), (0.026, py + 0.004, col_z + 0.063), "brass-hi")

    # Side brass zero-adjust tare knob sticking out to +X on the upper column
    lathe(
        body,
        [(0.0, 0.012), (0.042, 0.010), (0.048, 0.022), (0.066, 0.024), (0.072, 0.018), (0.072, 0.0)],
        "brass",
        placed(turn=(0, 0, -90), move=(0.036, 0.720, col_z)),
        sides=8,
    )

    # 5. Big round vintage dial head (centre at y = 1.005, z = col_z + 0.01, diameter 0.37 m!)
    dial_y = 1.005
    dial_z = col_z + 0.008
    dial_r = 0.185
    # Lathe axis rotated +90 deg about X puts +Y along +Z (facing front)
    dial_p = placed(turn=(90, 0, 0), move=(0.0, dial_y, dial_z))
    # Rear rounded cast-iron/enamel drum housing
    lathe(
        body,
        [
            (-0.064, 0.0),
            (-0.064, dial_r * 0.62),
            (-0.052, dial_r * 0.90),
            (-0.034, dial_r * 1.00),
            (0.028, dial_r * 1.00),
            (0.038, dial_r * 0.94),
        ],
        "enamel",
        dial_p,
        sides=16,
    )
    # Chunky chamfered antique brass outer bezel framing the round face
    lathe(
        body,
        [
            (0.024, dial_r * 1.01),
            (0.036, dial_r * 1.03),
            (0.054, dial_r * 0.97),
            (0.054, dial_r * 0.87),
            (0.040, dial_r * 0.85),
        ],
        "brass",
        dial_p,
        sides=16,
    )
    # Crisp cream enamel dial face recessed just inside the brass bezel
    face_z = dial_z + 0.042
    lathe(
        body,
        [(0.038, dial_r * 0.88), (0.042, dial_r * 0.86), (0.042, 0.0)],
        "dial",
        dial_p,
        sides=16,
    )

    # Outer weight-scale track ring & 12 bold radial tick marks around the dial face
    # (12 o'clock = 0 kg, sweeping clockwise; red overload zone at 9-11 o'clock)
    for k in range(12):
        ang = math.radians(90.0 - k * 30.0)
        major = k % 3 == 0
        r_in = dial_r * (0.62 if major else 0.70)
        r_out = dial_r * 0.82
        hw = 0.0085 if major else 0.0052
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa * hw, ca * hw
        pts = [
            (r_in * ca - tx, dial_y + r_in * sa - ty),
            (r_out * ca - tx, dial_y + r_out * sa - ty),
            (r_out * ca + tx, dial_y + r_out * sa + ty),
            (r_in * ca + tx, dial_y + r_in * sa + ty),
        ]
        tick_part = "needle" if k in (9, 10, 11) else "ink"
        prism(body, pts, face_z - 0.001, face_z + 0.004, tick_part)

    # Inner decorative brass ring on the dial face
    # Subtle brass top finial crown atop the dial drum (classic Victorian shop scale silhouette!)
    lathe(
        body,
        [
            (0.000, 0.022),
            (0.016, 0.014),
            (0.032, 0.022),
            (0.046, 0.016),
            (0.056, 0.000),
        ],
        "brass",
        placed(move=(0.0, dial_y + dial_r - 0.004, dial_z - 0.004)),
        sides=8,
    )

    # Bold tapered crimson pointer needle (pointing slightly past 0 / ready to tip)
    needle_ang = 52.0  # pointing up-right toward ~2 o'clock so it reads dramatically against the cream dial!
    np_place = placed(turn=(0, 0, needle_ang - 90.0), move=(0.0, dial_y, face_z + 0.008))
    needle_outline = [
        (-0.010, -0.038),
        (0.010, -0.038),
        (0.008, 0.015),
        (0.002, 0.138),
        (-0.002, 0.138),
        (-0.008, 0.015),
    ]
    prism(body, needle_outline, -0.002, 0.004, "needle", place=np_place)
    # Bright brass centre pivot boss over the needle hub
    lathe(
        body,
        [(0.000, 0.020), (0.010, 0.018), (0.016, 0.010), (0.018, 0.0)],
        "brass-hi",
        placed(turn=(90, 0, 0), move=(0.0, dial_y, face_z + 0.008)),
        sides=10,
    )

    return body


def main() -> None:
    args = arguments("Build the vintage shop floor scale with big round dial (object/floor-scale).")
    empty_scene()
    obj = build().finish("floor-scale")
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"floor-scale: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 1.28)
        fl.hide_render = True
        in_room([(obj, (0.55, -1.15), -14.0)], os.path.join(folder, "scene-co-op.png"), "co-op")


if __name__ == "__main__":
    main()
