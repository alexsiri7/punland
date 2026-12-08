"""The beet-juice paw print floor decal, object/beet-print (#612): a flat floor decal (a few mm high)
showing a splattered puddle of dark red beetroot juice with one unmistakable dog's paw print
(trilobed heel pad, four oval toe pads and four sharp canine claw marks) stamped in it. No grip.
Origin at the centre of its base (y = 0).

    blender -b --factory-startup --python art/blender/beet-print.py -- \\
        --out frontend/public/models/objects/beet-print.glb \\
        [--previews docs/screenshots/blender/beet-print]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, plate, rest

# Rich dark beetroot-juice tones tuned to STYLE.md's dusk palette (based on Poster Red #C8483B
# darkened toward deep crimson-violet beetroot stain).
COLOURS = {
    "juice": "#7A1E28",        # Main puddle of dark red beetroot juice
    "juice-sheen": "#A62F3A",  # Upper-left liquid sheen & outer wet meniscus
    "juice-rim": "#C4474B",    # Displaced crimson juice rim outlining the pressed paw print
    "paw-print": "#300B12",    # Deep burgundy-crimson pressed dog paw pads & claw marks
}


def oval_outline(cx: float, cz: float, rx: float, rz: float, sides: int = 10, angle_deg: float = 0.0) -> list[tuple[float, float]]:
    """Low-poly ellipse in (x, z) rotated by `angle_deg`."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    pts = []
    for k in range(sides):
        t = 2 * math.pi * k / sides
        x = rx * math.cos(t)
        z = rz * math.sin(t)
        pts.append((cx + x * ca - z * sa, cz + x * sa + z * ca))
    return pts


def puddle_outline(radius: float, sides: int = 28) -> list[tuple[float, float]]:
    """Organic multi-lobed puddle polygon in (x, z)."""
    pts = []
    for k in range(sides):
        a = 2 * math.pi * k / sides
        # Deterministic organic lobes so it reads like a spilled puddle, not a circle.
        w = (
            1.0
            + 0.17 * math.sin(2 * a + 0.5)
            + 0.13 * math.cos(3 * a - 0.8)
            + 0.07 * math.sin(5 * a + 1.2)
            - 0.05 * math.cos(4 * a + 0.2)
        )
        pts.append((radius * w * math.cos(a), radius * 0.92 * w * math.sin(a)))
    return pts


def add_puddle(body: Body) -> None:
    """Flat dark-red beetroot juice puddle (~2.4 mm thick) with wet sheen and splatter droplets."""
    # Main puddle body resting flush on y = 0.
    main_poly = puddle_outline(0.185, sides=28)
    plate(body, main_poly, "juice", thick=0.0022, lift=0.0)

    # Subtle glossy liquid sheen crescent on upper-left of puddle (matching STYLE.md key light).
    sheen_poly = [
        (-0.135, -0.055),
        (-0.112, -0.108),
        (-0.058, -0.138),
        (-0.008, -0.136),
        (-0.052, -0.102),
        (-0.095, -0.068),
        (-0.114, -0.018),
    ]
    plate(body, sheen_poly, "juice-sheen", thick=0.0005, lift=0.0022)

    # Smaller secondary sheen dot on lower-right lobe.
    plate(body, oval_outline(0.118, 0.078, 0.022, 0.011, sides=8, angle_deg=-32), "juice-sheen", thick=0.0004, lift=0.0022)

    # Detached beetroot-juice splatter droplets around the puddle.
    drops = [
        (0.210, -0.065, 0.018, 0.014, 20),
        (0.185, -0.132, 0.011, 0.009, -15),
        (-0.205, 0.072, 0.016, 0.012, 35),
        (-0.178, 0.145, 0.010, 0.008, -25),
        (0.088, 0.186, 0.015, 0.011, 10),
        (-0.125, -0.182, 0.012, 0.009, 45),
    ]
    for dx, dz, rx, rz, ang in drops:
        plate(body, oval_outline(dx, dz, rx, rz, sides=8, angle_deg=ang), "juice", thick=0.0018, lift=0.0)


def heel_pad_outline(scale: float = 1.0) -> list[tuple[float, float]]:
    """Classic canine trilobed metacarpal (heel) pad pointing toward -Z (forward)."""
    # Concave notched base at +Z, rounded apex at -Z.
    raw = [
        (0.000, -0.036),   # front apex
        (0.022, -0.028),
        (0.040, -0.008),
        (0.048, 0.014),    # right lobe outer
        (0.040, 0.032),
        (0.022, 0.036),    # right lobe bottom
        (0.008, 0.026),    # central rear notch
        (0.000, 0.023),
        (-0.008, 0.026),
        (-0.022, 0.036),   # left lobe bottom
        (-0.040, 0.032),
        (-0.048, 0.014),   # left lobe outer
        (-0.040, -0.008),
        (-0.022, -0.028),
    ]
    return [(x * scale, z * scale) for x, z in raw]


def add_dog_paw_print(body: Body, place: Place) -> None:
    """One crisp dog's paw print (heel pad, 4 arched oval toes, 4 sharp claw marks) in the puddle."""
    # Displaced lighter-crimson rim (y = 0.0022 .. 0.0033) + deep dark pressed pad (y = 0.0033 .. 0.0046).
    # Heel pad (centred around z = +0.028).
    heel_shift = lambda pts: [(x, z + 0.030) for x, z in pts]
    plate(body, heel_shift(heel_pad_outline(1.16)), "juice-rim", place=place, thick=0.0010, lift=0.0022)
    plate(body, heel_shift(heel_pad_outline(0.95)), "paw-print", place=place, thick=0.0012, lift=0.0032)

    # Four canine toe pads in an arch in front of the heel pad (-Z is forward).
    # (cx, cz, rx, rz, angle_deg, claw_dx, claw_dz)
    toes = [
        (-0.058, -0.020, 0.0165, 0.024, -22.0, -0.010, -0.025),  # outer left toe
        (-0.022, -0.048, 0.0170, 0.026, -7.0, -0.003, -0.027),   # inner left toe
        (0.022, -0.048, 0.0170, 0.026, 7.0, 0.003, -0.027),      # inner right toe
        (0.058, -0.020, 0.0165, 0.024, 22.0, 0.010, -0.025),     # outer right toe
    ]
    for cx, cz, rx, rz, ang, cdx, cdz in toes:
        # Brighter displaced juice halo around toe pad.
        plate(
            body,
            oval_outline(cx, cz, rx * 1.24, rz * 1.18, sides=10, angle_deg=ang),
            "juice-rim",
            place=place,
            thick=0.0010,
            lift=0.0022,
        )
        # Dark pressed toe pad.
        plate(
            body,
            oval_outline(cx, cz, rx, rz, sides=10, angle_deg=ang),
            "paw-print",
            place=place,
            thick=0.0012,
            lift=0.0032,
        )

        # Sharp triangular canine claw mark protruding ahead of the toe pad!
        rad = math.radians(ang)
        # Direction vector forward along toe axis (-Z rotated by ang).
        fx, fz = math.sin(rad), -math.cos(rad)
        px, pz = math.cos(rad), math.sin(rad)
        base_x = cx + fx * (rz + 0.002)
        base_z = cz + fz * (rz + 0.002)
        tip_x = base_x + fx * 0.022
        tip_z = base_z + fz * 0.022
        hw_rim = 0.0075
        hw_claw = 0.0048
        claw_rim = [
            (base_x - px * hw_rim, base_z - pz * hw_rim),
            (base_x + px * hw_rim, base_z + pz * hw_rim),
            (tip_x + fx * 0.004, tip_z + fz * 0.004),
        ]
        claw_dark = [
            (base_x - px * hw_claw, base_z - pz * hw_claw),
            (base_x + px * hw_claw, base_z + pz * hw_claw),
            (tip_x, tip_z),
        ]
        plate(body, claw_rim, "juice-rim", place=place, thick=0.0009, lift=0.0022)
        plate(body, claw_dark, "paw-print", place=place, thick=0.0011, lift=0.0031)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    add_puddle(body)
    # Stamp the dog's paw print naturally angled slightly inside the puddle.
    add_dog_paw_print(body, placed((0, -18, 0), (0.006, 0.0, 0.008)))
    return body


def main() -> None:
    args = arguments("Build the beet-juice paw print floor decal (object/beet-print).")
    empty_scene()
    obj = build().finish("beet-print")
    rest(obj)
    # No anchor_grip (floor decal).
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.45)
        # Straight-down / high-angle view so the puddle & dog's paw print read clearly.
        cam = camera("above", Vector((0.0, -0.35, 0.85)), Vector((0.0, 0.0, 0.0)), ortho=0.52)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
