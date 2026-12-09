"""The fallen picture frame, object/fallen-frame (#485): one of the wreck props of the Song Master's
flat as a crime scene (Act 3). A framed gig poster of his, torn off the wall: a gold sunburst and
sculpted acoustic guitar on poster violet, inside a stepped bevelled dark-walnut moulding with an
inner gold fillet. Propped on a thick red hardcover book it landed on, one mitered frame corner
sprung open with splinters, semi-transparent shattered glass panes, star crack web, loose brass
hanging wire, and scattered 3D glass shards beside it.

    blender -b --factory-startup --python art/blender/fallen-frame.py -- \\
        --out frontend/public/models/objects/fallen-frame.glb \\
        [--previews docs/screenshots/blender/fallen-frame]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of what it rests on.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, plate, rest, tube

# STYLE.md palette harmonized with flat.py
COLOURS = {
    "frame": "#2E1F1C",        # Deep walnut moulding
    "frame-bevel": "#4B332A",  # Lighter bevelled step edge catching toon light
    "fillet": "#C99A54",       # Inner gilt frame fillet
    "mount": "#8A7FA8",        # STYLE.md Poster violet poster ground
    "mount-band": "#6E6482",   # Dusk violet lower poster footer
    "gold": "#E3C58A",         # STYLE.md Sign gold sun & poster typography
    "sun-glow": "#FFE3A0",     # Bright inner sun highlight
    "ink": "#2A1C1A",          # Guitar silhouette & details
    "brass": "#C9A86A",        # Hanging wire & eye hooks
    "glass-crack": "#ECEAE4",  # Crisp white fracture lines & shard bevels
    "book-red": "#C8483B",     # Hardcover book underneath
    "book-spine": "#9E332B",   # Book spine bands
    "paper": "#E2D6BE",        # Book page block
    "splinter": "#C99A54",     # Sprung wood corner splinter
}

FW, FH, MOULD, DEPTH = 0.30, 0.40, 0.052, 0.038
AT, TURN = (1.95, -1.25), -15.0
HIT = (0.08, 0.02)


def add_moulding_bar(body: Body, x0: float, z0: float, x1: float, z1: float, place: Place) -> None:
    """Two-tier stepped wooden picture-frame moulding bar for crisp bevelled toon highlights."""
    box(body, (x0, 0.0, z0), (x1, DEPTH * 0.72, z1), "frame", place)
    # Stepped inner-raised crown ridge
    dx = (x1 - x0)
    dz = (z1 - z0)
    if abs(dx) > abs(dz):
        box(body, (x0 + 0.008, DEPTH * 0.70, z0 + 0.010), (x1 - 0.008, DEPTH, z1 - 0.010), "frame-bevel", place)
    else:
        box(body, (x0 + 0.010, DEPTH * 0.70, z0 + 0.008), (x1 - 0.010, DEPTH, z1 - 0.008), "frame-bevel", place)


def frame(body: Body, place: Place) -> None:
    """The fallen frame lying face up in its own frame, top towards -z."""
    w, h, m, d = FW, FH, MOULD, DEPTH

    # 1. Stepped bevelled wooden moulding — bottom-right miter corner sprung loose!
    add_moulding_bar(body, -w, -h, w, -h + m, place)                   # top rail
    add_moulding_bar(body, -w, h - m, w - 0.045, h, place)             # bottom rail (shortened at break)
    add_moulding_bar(body, -w, -h + m, -w + m, h - m, place)           # left rail
    sprung = placed((0, -10, 0), (0.016, 0.0, 0.022))
    add_moulding_bar(body, w - m, -h + m, w, h - 0.015, lambda p: place(sprung(p)))  # sprung right rail
    # Splintered dowel joint peeking from the sprung corner
    box(body, (w - 0.052, 0.008, h - 0.032), (w - 0.018, 0.020, h - 0.018), "splinter", place)

    # Inner antique-gold frame fillet inset along the intact 3 sides
    f_w = 0.012
    box(body, (-w + m, 0.010, -h + m), (w - m, 0.020, -h + m + f_w), "fillet", place)
    box(body, (-w + m, 0.010, h - m - f_w), (w - m - 0.03, 0.020, h - m), "fillet", place)
    box(body, (-w + m, 0.010, -h + m + f_w), (-w + m + f_w, 0.020, h - m - f_w), "fillet", place)

    # 2. Backing board & framed Song Master gig poster
    box(body, (-w + m, 0.0, -h + m), (w - m, 0.010, h - m), "frame", place)
    plate(body, [(-w + m, -h + m), (w - m, -h + m), (w - m, h - m), (-w + m, h - m)], "mount", place, lift=0.0105)
    # Lower violet footer panel & gold title bars
    plate(body, [(-w + m + f_w, 0.24), (w - m - 0.01, 0.24), (w - m - 0.01, h - m - f_w), (-w + m + f_w, h - m - f_w)], "mount-band", place, lift=0.0110)
    plate(body, [(-0.15, 0.265), (0.15, 0.265), (0.15, 0.292), (-0.15, 0.292)], "gold", place, lift=0.0118)
    plate(body, [(-0.10, 0.305), (0.10, 0.305), (0.10, 0.318), (-0.10, 0.318)], "sun-glow", place, lift=0.0118)

    # Gold sun disc with bright inner core behind the guitar neck
    plate(body, [(0.125 * math.cos(t), -0.11 + 0.125 * math.sin(t)) for t in (2 * math.pi * i / 16 for i in range(16))], "gold", place, lift=0.0112)
    plate(body, [(0.080 * math.cos(t), -0.11 + 0.080 * math.sin(t)) for t in (2 * math.pi * i / 14 for i in range(14))], "sun-glow", place, lift=0.0116)

    # Sculpted acoustic guitar poster motif: waisted body, gold soundhole & bridge, neck, headstock & tuning pegs
    guitar_body = [
        (0.0, 0.235), (0.068, 0.228), (0.108, 0.185), (0.105, 0.132),
        (0.056, 0.095), (0.084, 0.050), (0.072, -0.005), (0.024, -0.025),
        (-0.024, -0.025), (-0.072, -0.005), (-0.084, 0.050), (-0.056, 0.095),
        (-0.105, 0.132), (-0.108, 0.185), (-0.068, 0.228),
    ]
    plate(body, guitar_body, "ink", place, lift=0.0122)
    # Soundhole rosette & bridge bar
    plate(body, [(0.032 * math.cos(t), 0.075 + 0.032 * math.sin(t)) for t in (2 * math.pi * i / 12 for i in range(12))], "gold", place, lift=0.0128)
    plate(body, [(0.023 * math.cos(t), 0.075 + 0.023 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(10))], "ink", place, lift=0.0132)
    plate(body, [(-0.044, 0.155), (0.044, 0.155), (0.044, 0.172), (-0.044, 0.172)], "gold", place, lift=0.0128)
    # Neck, fretboard & headstock with tuning pegs
    plate(body, [(-0.014, -0.020), (0.014, -0.020), (0.012, -0.255), (-0.012, -0.255)], "ink", place, lift=0.0124)
    plate(body, [(-0.026, -0.255), (0.026, -0.255), (0.021, -0.318), (-0.021, -0.318)], "ink", place, lift=0.0124)
    for px in (-0.032, 0.032):
        for pz in (-0.270, -0.290, -0.308):
            plate(body, [(px - 0.006, pz - 0.004), (px + 0.006, pz - 0.004), (px + 0.006, pz + 0.004), (px - 0.006, pz + 0.004)], "gold", place, lift=0.0126)

    # 3. Semi-transparent glass pane (with a missing broken triangular corner at lower-right!)
    glass_poly = [
        (-w + m + f_w, -h + m + f_w),
        (w - m - 0.008, -h + m + f_w),
        (w - m - 0.008, 0.14),
        (0.06, h - m - f_w),
        (-w + m + f_w, h - m - f_w),
    ]
    plate(body, glass_poly, "glass", place, lift=d - 0.008)

    # 4. Crisp shattered star-crack web & concentric impact ring on the glass
    rng = random.Random(5)
    hx, hz = HIT
    top = d - 0.005
    for k in range(10):
        a = 2 * math.pi * k / 10 + rng.uniform(-0.18, 0.18)
        length = rng.uniform(0.10, 0.24)
        x, z = hx, hz
        for step in range(3):
            r = length / 3
            a2 = a + rng.uniform(-0.32, 0.32)
            nx, nz = x + r * math.cos(a2), z + r * math.sin(a2)
            nx, nz = max(-w + m + f_w, min(w - m - 0.01, nx)), max(-h + m + f_w, min(h - m - f_w, nz))
            dx, dz = nz - z, -(nx - x)
            n = math.hypot(dx, dz) or 1.0
            t = 0.0036 * (1 - step / 3.4)
            plate(body, [(x + dx / n * t, z + dz / n * t), (nx, nz), (x - dx / n * t, z - dz / n * t)], "glass-crack", place, lift=top)
            x, z = nx, nz
    for rad in (0.044, 0.088):
        ring_pts = [(hx + rad * math.cos(t), hz + rad * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(11))]
        for (x0, z0), (x1, z1) in zip(ring_pts, ring_pts[1:]):
            if x0 > w - m - 0.01 or x1 > w - m - 0.01 or z0 > h - m - f_w or z1 > h - m - f_w:
                continue
            plate(
                body,
                [(x0, z0), (x1, z1), (x1 * 0.965 + hx * 0.035, z1 * 0.965 + hz * 0.035), (x0 * 0.965 + hx * 0.035, z0 * 0.965 + hz * 0.035)],
                "glass-crack",
                place,
                lift=top,
            )


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    mats["glass"] = material("glass", "#B8D0DC", alpha=0.22)
    body = Body(mats)

    # 1. Thick hardcover book underneath the frame's top edge (bevelled cover + page block + spine bands)
    book = placed((0, 22, 0), (0.02, 0.0, -FH + 0.02))
    box(body, (-0.130, 0.0, -0.095), (0.130, 0.008, 0.095), "book-red", book)
    box(body, (-0.130, 0.044, -0.095), (0.130, 0.052, 0.095), "book-red", book)
    box(body, (-0.132, 0.0, -0.095), (-0.118, 0.052, 0.095), "book-spine", book)
    box(body, (-0.118, 0.008, -0.088), (0.124, 0.044, 0.088), "paper", book)
    # Gold spine ribs
    for sz in (-0.055, 0.0, 0.055):
        box(body, (-0.136, 0.006, sz - 0.006), (-0.128, 0.046, sz + 0.006), "gold", book)

    # 2. The fallen frame propped up on the book
    tilt = math.degrees(math.atan2(0.050, 2 * FH - 0.10))
    frame(body, placed((tilt, 0, 0), (0.0, FH * math.sin(math.radians(tilt)), 0.0)))

    # 3. Brass hanging wire sprung loose off the left edge + small brass D-ring
    tube(
        body,
        [(-FW + 0.01, 0.015, -0.08), (-FW - 0.065, 0.010, -0.01), (-FW - 0.082, 0.005, 0.08), (-FW - 0.032, 0.004, 0.16), (-FW + 0.02, 0.012, 0.19)],
        0.0035,
        "brass",
        sides=5,
    )

    # 4. Crisp scattered 3D shattered glass shards resting on the floor around the break
    rng = random.Random(9)
    shard_spots = [
        (FW + 0.06, 0.24, 0.046, 0.5, "glass"),
        (FW + 0.12, 0.34, 0.038, 2.1, "glass-crack"),
        (FW + 0.04, 0.42, 0.032, 4.0, "glass-crack"),
        (FW + 0.16, 0.10, 0.028, 1.2, "glass"),
        (FW + 0.09, -0.14, 0.026, 3.2, "glass-crack"),
        (-FW - 0.07, 0.28, 0.030, 0.8, "glass-crack"),
        (-FW - 0.13, -0.18, 0.024, 2.7, "glass-crack"),
        (0.18, FH + 0.06, 0.036, 1.6, "glass-crack"),
        (0.06, FH + 0.09, 0.024, 4.8, "glass"),
    ]
    for sx, sz, s, ang, part in shard_spots:
        poly = [(sx + s * math.cos(ang + o), sz + s * math.sin(ang + o) * rng.uniform(0.45, 0.95)) for o in (0.0, 2.1, 3.9)]
        plate(body, poly, part, thick=0.004)

    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("fallen-frame")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from mathutils import Vector

        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 0.9)
        cam = camera("above", Vector((0, -1.6, 2.2)), Vector((0, 0, 0)), ortho=1.2)
        render(os.path.join(folder, "above.png"), cam)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
