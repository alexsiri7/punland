"""Vintage wall-mounted boxy security camera (`object/cctv-camera`), Act 3:
Lionel Rent-chie's cheap Gutter Lane surveillance camera watching Paws's bedsit.

Modelled at wall-corner mounting height (y ≈ 2.25 m) with origin on the floor (y = 0)
directly beneath the back of the mounting bracket (wall-object contract: min_y >= 0,
mesh spans x = 0 and z = 0).

Features dark charcoal steel housing, overhanging glare sunhood, stepped lens barrel
with dark glass lens & glint, wall mounting bracket with bolts & swivel knuckle, coiled
power/coax wire looping back into the wall plate, and a glowing red `REC` LED (`bulb`).

Strictly <= 2,000 tris, glTF axes (+Y up, +Z front), untextured flat palette colours.

    blender -b --factory-startup --python art/blender/cctv-camera.py -- \\
        --out frontend/public/models/objects/cctv-camera.glb \\
        [--previews docs/screenshots/blender/cctv-camera]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import box, lathe, placed, tube

COLOURS = {
    "casing": "#3A3D48",      # Boxy charcoal-slate steel camera housing
    "casing-dark": "#262830", # Recessed rear cap, side vents & lens barrel
    "hood": "#565A68",        # Overhanging top glare/rain visor hood
    "iron": "#2F2D35",        # Wall plate & heavy mounting arm
    "iron-mid": "#464854",    # Swivel joint & collar
    "chrome": "#A4A2B0",      # Bolts, clips, lens trim ring & specular glint
    "glass": "#4B6674",       # Tinted convex CCTV lens glass
    "cord": "#343642",        # Coiled coax/power cable
    "bulb": "#E8423B",        # Self-lit glowing red REC LED (GLOW_MATERIALS)
}

MOUNT_Y = 2.25


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Wall mounting plate centred at x = 0, z = 0 (spans z ∈ [-0.015, +0.016] so origin
    #    at (0, 0, 0) satisfies checkOrigin: min_x < 0 < max_x, min_z < 0 < max_z, min_y >= 0)
    box(body, (-0.072, MOUNT_Y - 0.085, -0.015), (0.072, MOUNT_Y + 0.085, 0.014), "iron")
    box(body, (-0.056, MOUNT_Y - 0.068, 0.014), (0.056, MOUNT_Y + 0.068, 0.024), "iron-mid")

    # 4 corner mounting bolt heads on the wall plate
    for bx in (-0.052, 0.052):
        for by in (MOUNT_Y - 0.062, MOUNT_Y + 0.062):
            box(body, (bx - 0.009, by - 0.009, 0.014), (bx + 0.009, by + 0.009, 0.029), "chrome")

    # Conduit grommet on lower wall plate where coax wire enters the wall
    box(body, (-0.020, MOUNT_Y - 0.074, 0.014), (0.020, MOUNT_Y - 0.044, 0.034), "casing-dark")

    # 2. Swan-neck mounting arm & swivel knuckle projecting forward (+Z)
    tube(
        body,
        [
            (0.0, MOUNT_Y + 0.015, 0.018),
            (0.0, MOUNT_Y + 0.018, 0.095),
            (0.0, MOUNT_Y - 0.022, 0.145),
        ],
        [0.018, 0.016, 0.015],
        "iron",
        sides=6,
    )
    # Swivel ball-joint knuckle & thumbscrew clamp beneath the camera belly
    lathe(
        body,
        [(0.0, 0.0), (0.010, 0.022), (0.032, 0.022), (0.042, 0.0)],
        "iron-mid",
        placed((0, 0, 0), (0.0, MOUNT_Y - 0.046, 0.148)),
        sides=8,
    )
    box(body, (0.016, MOUNT_Y - 0.032, 0.136), (0.048, MOUNT_Y - 0.014, 0.160), "chrome")

    # 3. Boxy vintage CCTV camera housing (pitched downward 18 deg so it peers down into the room!)
    #    Local frame: centred around camera swivel pivot at (0, MOUNT_Y + 0.02, 0.15)
    cam_place = placed(turn=(18.0, 0.0, 0.0), move=(0.0, MOUNT_Y + 0.035, 0.165))

    # Main steel camera body
    box(body, (-0.068, -0.056, -0.105), (0.068, 0.056, 0.125), "casing", cam_place)
    # Recessed dark backplate & front faceplate
    box(body, (-0.058, -0.046, -0.114), (0.058, 0.046, -0.102), "casing-dark", cam_place)
    box(body, (-0.060, -0.048, 0.123), (0.060, 0.048, 0.134), "casing-dark", cam_place)
    # Mounting saddle plate underneath the camera body
    box(body, (-0.040, -0.068, -0.042), (0.040, -0.054, 0.032), "iron", cam_place)

    # Overhanging vintage glare/rain sunhood (top & upper side cheeks projecting past lens)
    box(body, (-0.078, 0.052, -0.112), (0.078, 0.068, 0.188), "hood", cam_place)
    box(body, (-0.078, 0.010, 0.115), (-0.064, 0.056, 0.172), "hood", cam_place)
    box(body, (0.064, 0.010, 0.115), (0.078, 0.056, 0.172), "hood", cam_place)

    # Side ventilation louver slots (3 dark bars per side)
    for sx in (-0.072, 0.066):
        for vz in (-0.072, -0.044, -0.016):
            box(body, (sx, -0.022, vz), (sx + 0.006, 0.028, vz + 0.014), "casing-dark", cam_place)

    # Side hood latch clips
    for sx in (-0.076, 0.066):
        box(body, (sx, 0.034, -0.015), (sx + 0.010, 0.060, 0.015), "chrome", cam_place)

    # Stepped cylindrical glass lens barrel (lathe around local +Y, rotated +90 about X -> +Z)
    lens_place = placed(turn=(108.0, 0.0, 0.0), move=(0.0, MOUNT_Y + 0.035 - 0.130 * math.sin(math.radians(18.0)), 0.165 + 0.130 * math.cos(math.radians(18.0))))
    lathe(
        body,
        [
            (0.000, 0.038),
            (0.028, 0.038),
            (0.030, 0.034),
            (0.052, 0.034),
            (0.054, 0.028),
        ],
        "casing-dark",
        lens_place,
        sides=10,
    )
    # Chrome lens focus ring
    lathe(
        body,
        [(0.026, 0.0395), (0.035, 0.0395)],
        "chrome",
        lens_place,
        sides=10,
    )
    # Recessed dark tinted glass optic & small pale glint bead
    lathe(
        body,
        [(0.048, 0.028), (0.055, 0.025), (0.058, 0.0)],
        "glass",
        lens_place,
        sides=10,
    )
    box(body, (-0.014, 0.006, 0.184), (-0.004, 0.016, 0.192), "chrome", cam_place)

    # Prominent glowing red REC LED (`bulb` material — self-lit in Three.js & previews!)
    box(body, (0.034, 0.022, 0.132), (0.052, 0.040, 0.142), "iron-mid", cam_place)
    box(body, (0.037, 0.025, 0.138), (0.049, 0.037, 0.150), "bulb", cam_place)

    # 4. Coiled power/coax wire looping cleanly from the rear of the housing back to the wall plate
    rear_exit = cam_place((0.0, -0.025, -0.114))
    coil_pts = [
        rear_exit,
        (0.022, rear_exit[1] - 0.038, rear_exit[2] + 0.015),
        (-0.026, rear_exit[1] - 0.075, rear_exit[2] - 0.008),
        (0.024, rear_exit[1] - 0.112, rear_exit[2] - 0.022),
        (-0.020, MOUNT_Y - 0.115, 0.048),
        (0.000, MOUNT_Y - 0.062, 0.028),
    ]
    tube(body, coil_pts, 0.009, "cord", sides=5)

    return body


def main() -> None:
    args = arguments("Build Rent-chie's wall-mounted vintage CCTV camera (object/cctv-camera).")
    empty_scene()
    body = build()
    obj = body.finish("cctv-camera")

    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    xs = [v.co.x for v in obj.data.vertices]
    ys = [-v.co.y for v in obj.data.vertices]  # glTF Z
    zs = [v.co.z for v in obj.data.vertices]   # glTF Y
    print(
        f"cctv-camera: {tris} triangles | glTF bounds "
        f"x=[{min(xs):.3f}, {max(xs):.3f}] y=[{min(zs):.3f}, {max(zs):.3f}] z=[{min(ys):.3f}, {max(ys):.3f}]"
    )
    assert tris <= 2000, f"cctv-camera exceeds 2,000 tri budget: {tris}"

    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, render, stage

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        centre = blender((0.0, MOUNT_Y + 0.01, 0.14))
        for view, deg in (("front", 0), ("three-quarter", -40), ("side", -90), ("back", 180)):
            rad = math.radians(deg)
            dist = 2.0
            eye = centre + blender((dist * math.sin(rad), 0.25, dist * math.cos(rad)))
            cam = camera(f"turn-{view}", eye, centre, ortho=0.52)
            render(os.path.join(folder, f"turnaround-{view}.png"), cam)


if __name__ == "__main__":
    main()
