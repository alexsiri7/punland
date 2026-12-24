"""The keyboard stand prop, object/keyboard-stand: an X-brace iron stand with circular brass
clutch pivot, rubber-capped tubular feet, hinged sustain pedal with cable, and a retro stage
electric piano / synth with bevelled mahogany wood end-cheeks, slanted control deck, cylindrical
knurled brass knobs, pitch/mod wheels, 3-octave recessed keybed, and angled wire sheet-music
rest for The Holding Pen's full-band stage (#392, #631).

Built from scratch every run, <= 2,000 triangles, origin at base centre (y = 0), glTF axes
(+Y up). +Z is the audience's side, the back of the keyboard; its player stands behind it at -Z,
facing +Z, as object/drum-kit's does.

    blender -b --factory-startup --python art/blender/keyboard-stand.py -- \\
        --out frontend/public/models/objects/keyboard-stand.glb \\
        [--previews docs/screenshots/blender/keyboard-stand]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix

from lib.build import Body, limb
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, plate, tube

COLOURS = {
    "iron": "#1C1D22",      # STYLE.md UI ground ink: X-brace legs & synth chassis
    "iron-mid": "#34363F",  # STYLE.md Divider: slanted control panel, rubber caps, music rest
    "wood": "#6E4628",      # STYLE.md Guitar shade: sculpted vintage mahogany cheek end-caps
    "ivory": "#E8E4DC",     # STYLE.md UI text cream: white piano keys
    "ebony": "#16161A",     # deep ink: black sharp keys & pitch/mod wheels
    "brass": "#E3C58A",     # STYLE.md Sign gold: rotary knobs, clutch disc, sustain pedal
    "teal": "#5FA39A",      # STYLE.md Spray teal: vintage synth fascia stripe
    "red": "#C8483B",       # STYLE.md Poster red: glowing power indicator jewel
}


def strut(body: Body, a, b, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Steel X-brace stand resting cleanly on y = 0 with tubular rubber-capped feet & clutch disc
    for z in (-0.155, 0.155):
        strut(body, (-0.34, 0.022, z), (0.30, 0.785, z), 0.017, 0.017, "iron", sides=6)
        strut(body, (0.34, 0.022, z), (-0.30, 0.785, z), 0.017, 0.017, "iron", sides=6)
        # Circular brass pivot clutch disc at each X-intersection
        lathe(
            body,
            [(-0.012, 0.0), (-0.012, 0.040), (0.012, 0.040), (0.012, 0.0)],
            "brass",
            placed((90, 0, 0), (0.0, 0.404, z)),
            sides=10,
        )
    # Central cross-axle connecting front & back clutch hubs
    strut(body, (0.0, 0.404, -0.172), (0.0, 0.404, 0.172), 0.018, 0.018, "iron-mid", sides=8)

    # Bottom tubular horizontal foot bars with rounded rubber end-caps resting flush on y = 0
    for x in (-0.34, 0.34):
        strut(body, (x, 0.020, -0.205), (x, 0.020, 0.205), 0.018, 0.018, "iron", sides=8)
        for z_end in (-0.215, 0.215):
            lathe(
                body,
                [(-0.022, 0.0), (-0.022, 0.020), (0.018, 0.020), (0.024, 0.014), (0.024, 0.0)],
                "iron-mid",
                placed((90 if z_end > 0 else -90, 0, 0), (x, 0.020, z_end)),
                sides=8,
            )

    # Top tubular cradle support arms with rubber grip sleeves
    for x in (-0.30, 0.30):
        strut(body, (x, 0.785, -0.195), (x, 0.785, 0.195), 0.016, 0.016, "iron-mid", sides=8)

    # Bevelled hinged brass sustain pedal on the floor + coiled cable up to rear jack
    plate(body, [(-0.048, -0.02), (0.048, -0.02), (0.044, 0.13), (-0.044, 0.13)], "iron", thick=0.022, lift=0.0)
    plate(body, [(-0.022, -0.005), (0.022, -0.005), (0.020, 0.145), (-0.020, 0.145)], "brass", placed((8, 0, 0), (0.0, 0.024, 0.005)), thick=0.010)
    tube(
        body,
        [(0.0, 0.012, -0.02), (0.0, 0.012, -0.11), (-0.06, 0.22, -0.17), (-0.12, 0.56, -0.19), (-0.16, 0.83, -0.18)],
        0.0045,
        "iron-mid",
        sides=4,
    )

    # 2. Retro electric stage piano / synth chassis (y = 0.80 .. 0.94)
    w = 0.455
    # Contoured vintage chassis profile extruded across X (angled front keybed lip + slanted control deck!)
    chassis_prof = [
        (-0.185, 0.800),
        (0.165, 0.800),
        (0.168, 0.878),
        (0.005, 0.878),
        (-0.018, 0.928),
        (-0.178, 0.946),
        (-0.188, 0.930),
    ]
    # Extrude chassis_prof along X via plate rotated +90° about Z: local (x, y, z) -> (-y, x, z),
    # so local x -> world +Y, local y (thick) -> world -X (from +w to -w).
    plate(
        body,
        [(py, pz) for pz, py in chassis_prof],
        "iron",
        placed((0, 0, 90), (w, 0.0, 0.0)),
        thick=2 * w,
        lift=0.0,
    )

    # Sculpted bevelled mahogany vintage end-cheeks proud of the chassis on left & right!
    cheek_prof = [
        (-0.194, 0.794),
        (0.176, 0.794),
        (0.180, 0.892),
        (0.155, 0.916),
        (-0.010, 0.936),
        (-0.182, 0.956),
        (-0.196, 0.942),
    ]
    for x_right in (-w, w + 0.032):
        plate(
            body,
            [(py, pz) for pz, py in cheek_prof],
            "wood",
            placed((0, 0, 90), (x_right, 0.0, 0.0)),
            thick=0.032,
            lift=0.0,
        )

    # Slanted dark-slate control deck fascia + Spray-teal vintage accent stripe
    plate(body, [(-w + 0.012, -0.170), (w - 0.012, -0.170), (w - 0.012, -0.022), (-w + 0.012, -0.022)], "iron-mid", placed((6.5, 0, 0), (0.0, 0.929, 0.0)), thick=0.006)
    plate(body, [(-w + 0.020, -0.162), (w - 0.020, -0.162), (w - 0.020, -0.130), (-w + 0.020, -0.130)], "teal", placed((6.5, 0, 0), (0.0, 0.935, 0.0)), thick=0.004)

    # Cylindrical knurled brass rotary knobs (NOT raw cubes!), slider caps & round red power jewel
    for kx in (-0.33, -0.26, -0.19, 0.22, 0.29, 0.36):
        lathe(body, [(0.0, 0.0), (0.0, 0.013), (0.006, 0.012), (0.006, 0.0)], "ebony", placed((6.5, 0, 0), (kx, 0.934, -0.082)), sides=8)
        lathe(body, [(0.005, 0.0), (0.005, 0.011), (0.021, 0.0095), (0.023, 0.0)], "brass", placed((6.5, 0, 0), (kx, 0.934, -0.082)), sides=8)
    # Three vertical fader slots & brass caps in the middle of the control deck
    for fx, fz in ((-0.06, -0.075), (0.0, -0.095), (0.06, -0.065)):
        plate(body, [(fx - 0.005, -0.115), (fx + 0.005, -0.115), (fx + 0.005, -0.048), (fx - 0.005, -0.048)], "ebony", placed((6.5, 0, 0), (0.0, 0.935, 0.0)), thick=0.003)
        plate(body, [(fx - 0.010, fz - 0.007), (fx + 0.010, fz - 0.007), (fx + 0.010, fz + 0.007), (fx - 0.010, fz + 0.007)], "brass", placed((6.5, 0, 0), (0.0, 0.938, 0.0)), thick=0.011)
    # Round red power indicator jewel
    lathe(body, [(0.0, 0.0), (0.0, 0.0085), (0.009, 0.0075), (0.012, 0.0)], "red", placed((6.5, 0, 0), (-0.405, 0.934, -0.082)), sides=8)

    # Twin pitch-bend & modulation wheels on the left side of the keybed!
    for wx in (-0.422, -0.394):
        lathe(body, [(-0.008, 0.0), (-0.008, 0.024), (0.008, 0.024), (0.008, 0.0)], "ebony", placed((0, 0, 90), (wx, 0.896, 0.055)), sides=10)

    # 3. Recessed keybed: bevelled ivory white keybed + 15 grouped bevelled ebony sharp keys
    kb_x0, kb_x1 = -0.365, w - 0.018
    # White keybed with slight front overhang lip
    plate(body, [(kb_x0, -0.008), (kb_x1, -0.008), (kb_x1, 0.158), (kb_x0, 0.158)], "ivory", thick=0.032, lift=0.878)
    # Red felt keybed rail along the back edge of the keys
    plate(body, [(kb_x0, -0.014), (kb_x1, -0.014), (kb_x1, -0.004), (kb_x0, -0.004)], "red", thick=0.006, lift=0.908)

    n_white = 21
    kw = (kb_x1 - kb_x0) / n_white
    for i in range(n_white - 1):
        if (i % 7) in (0, 1, 3, 4, 5):
            bx = kb_x0 + (i + 1) * kw
            bw = kw * 0.27
            # Tapered sharp-key profile (sloped front face)
            plate(
                body,
                [(bx - bw, -0.004), (bx + bw, -0.004), (bx + bw * 0.88, 0.094), (bx - bw * 0.88, 0.094)],
                "ebony",
                thick=0.019,
                lift=0.910,
            )

    # 4. Refined angled sheet-music wire rest at the back with bottom lip ledge
    for sx in (-0.15, 0.15):
        strut(body, (sx, 0.942, -0.155), (sx, 1.125, -0.222), 0.0055, 0.0055, "iron-mid", sides=5)
    strut(body, (-0.175, 1.125, -0.222), (0.175, 1.125, -0.222), 0.0055, 0.0055, "iron-mid", sides=5)
    strut(body, (-0.175, 0.962, -0.162), (0.175, 0.962, -0.162), 0.0065, 0.0065, "iron-mid", sides=5)
    # Forward lip ledge so sheet music could rest cleanly on it
    strut(body, (-0.175, 0.962, -0.162), (-0.175, 0.970, -0.132), 0.005, 0.005, "iron-mid", sides=4)
    strut(body, (0.175, 0.962, -0.162), (0.175, 0.970, -0.132), 0.005, 0.005, "iron-mid", sides=4)
    strut(body, (-0.175, 0.970, -0.132), (0.175, 0.970, -0.132), 0.005, 0.005, "iron-mid", sides=4)

    return body


def main() -> None:
    args = arguments("Build the keyboard stand prop (object/keyboard-stand).")
    empty_scene()
    obj = build().finish("keyboard-stand")
    # build() lays the keys out on +Z; the player's side is -Z.
    obj.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 1.15, "holding-pen")


if __name__ == "__main__":
    main()
