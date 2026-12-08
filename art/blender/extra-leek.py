"""Extra townsfolk — Leek, character/extra-leek (#584, quality pass #624): a tall, slender,
upright Punland vegetable regular for The Three Crows and The Co-op. Sculpted layered pale-cream
leek stalk head with bulbous root base, sage-green overlapping sheath collar, and an architectural
fan of arching V-folded leek leaves, wearing a dusk-teal buttoned cardigan with patch pockets over
a cream collared shirt and knit tie, slim brown slacks, and dark brogues. About 1.62 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-leek.py -- \\
        --out frontend/public/models/characters/extra-leek.glb \\
        [--previews docs/screenshots/blender/extra-leek]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, blend
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import Biped, anchors, armature
from lib.rig import torso as torso_skin
from lib.townsfolk import (
    add_curved_tube,
    add_face,
    add_leaf_blade,
    add_loft,
    outfit_limbs,
    outfit_torso,
    profile_point,
)

COLOURS = {
    "skin": "#EAE4D4",
    "stalk-pale": "#B8C8A4",
    "stalk-mid": "#8FA97E",
    "leaf-mid": "#3E5E44",
    "leaf-dark": "#2F4A36",
    "top": "#5FA39A",
    "top-trim": "#467F78",
    "shirt": "#D9CDB4",
    "tie": "#2F4A36",
    "buttons": "#E3C58A",
    "trousers": "#4A3425",
    "cuff": "#3B291D",
    "shoes": "#2A1C1A",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#B8B2A0",
    "brows": "#2F4A36",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.62

# Tallest, slender, upright gentlemanly silhouette: long slim legs, narrow shoulders, straight spine.
BIPED = Biped(
    spine=(
        (0.0, 0.66, 0.0),
        (0.0, 0.85, 0.002),
        (0.0, 1.06, 0.006),
        (0.0, 1.18, 0.008),
        (0.0, 1.24, 0.010),
        (0.0, HEIGHT, 0.008),
    ),
    arm=(
        (0.156, 1.090, 0.006),
        (0.186, 0.860, 0.018),
        (0.168, 0.660, 0.056),
        (0.156, 0.585, 0.076),
    ),
    leg=(
        (0.068, 0.65, 0.0),
        (0.070, 0.36, 0.010),
        (0.072, 0.070, -0.006),
        (0.072, 0.018, 0.120),
    ),
    back=(0.0, 0.96, -0.142),
)

STYLE = Style(stride=0.95, knee=0.95, waddle=1.0, head=(1.0, 0.0, 0.0))


def _add_leek_head(body: Body) -> None:
    """Authentic sculpted leek stalk head: plump fibrous root-bulb lower jaw tapering into a
    gently fluted pale stalk, layered sage-green sheath collar, and a lush 7-blade architectural
    fan of arching V-folded leek leaves rising cleanly to 1.62 m."""
    stalk_skin = blend((1.15, "chest"), (1.19, "neck"), (1.25, "head"), soft=0.032)

    # Continuous sculpted leek stalk from collar into flaring leaf-sheath crown
    # (y, rx, rz, z_off, flute_amp)
    stations = [
        (1.165, 0.064, 0.064, 0.008, 0.000),  # neck stalk inside collar
        (1.215, 0.080, 0.078, 0.010, 0.002),  # gentle leek bulb swell at lower cheeks
        (1.265, 0.096, 0.092, 0.012, 0.003),  # plump lower leek bulb
        (1.320, 0.092, 0.090, 0.012, 0.003),  # mid face stalk
        (1.375, 0.088, 0.086, 0.012, 0.004),  # upper face stalk
        (1.412, 0.092, 0.084, 0.012, 0.004),  # pale-green transition sheath starts
        (1.448, 0.100, 0.078, 0.010, 0.005),  # overlapping flattened leek sheath flare!
        (1.474, 0.094, 0.066, 0.008, 0.004),  # top of sheath collar where leaves emerge
    ]
    segs = 14
    rings: list[list[Point]] = []
    for y, rx, rz, zc, amp in stations:
        r_pts = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            # Subtle vertical stalk ridges on the sides/back, smooth across front face
            flute = 1.0 + amp * math.cos(6.0 * ang) * (0.25 + 0.75 * abs(math.sin(ang)))
            r_pts.append((rx * flute * math.sin(ang), y, zc + rz * flute * math.cos(ang)))
        rings.append(r_pts)
    add_loft(
        body,
        rings,
        "skin",
        stalk_skin,
        cap_start=True,
        cap_end=True,
        smooth=True,
        row_parts={4: "stalk-pale", 5: "stalk-pale", 6: "stalk-mid", 7: "leaf-dark"},
    )

    # Subtle flush vertical sheath overlap lines on sides of the sage-green leek collar
    for sx in (-1, 1):
        wrap_pts = [
            (sx * 0.072, 1.406, 0.058),
            (sx * 0.092, 1.430, 0.016),
            (sx * 0.072, 1.452, -0.044),
        ]
        add_curved_tube(
            body,
            wrap_pts,
            [0.004, 0.0055, 0.0045],
            "stalk-mid",
            "head",
            sides=4,
            up_hint=(0.0, 1.0, 0.0),
        )

    # Architectural fan of 7 graceful arching V-folded leek leaves (reaching HEIGHT = 1.62 m!)
    # Real leek leaves emerge from the flat sheath and fan cleanly left/right with crisp sweep.
    blades = [
        # Center tall upright flagship blade (peaks at 1.62 m!)
        (
            [(0.0, 1.448, 0.008), (0.0, 1.528, 0.012), (0.0, 1.588, 0.006), (0.0, 1.610, -0.006)],
            [0.034, 0.046, 0.036, 0.014],
            [0.011, 0.010, 0.008, 0.004],
            "leaf-mid",
            0.0,
        ),
        # Tall left & right inner fan blades sweeping gracefully up and out
        (
            [(0.022, 1.446, 0.012), (0.068, 1.528, 0.020), (0.118, 1.586, 0.014), (0.156, 1.608, 0.002)],
            [0.032, 0.044, 0.034, 0.012],
            [0.010, 0.009, 0.007, 0.004],
            "leaf-dark",
            -22.0,
        ),
        (
            [(-0.022, 1.446, 0.012), (-0.068, 1.528, 0.020), (-0.118, 1.586, 0.014), (-0.156, 1.608, 0.002)],
            [0.032, 0.044, 0.034, 0.012],
            [0.010, 0.009, 0.007, 0.004],
            "leaf-dark",
            22.0,
        ),
        # Wide lower outer arching leek leaves giving unmistakable broad crown silhouette!
        (
            [(0.046, 1.440, 0.004), (0.112, 1.504, 0.002), (0.174, 1.538, -0.012), (0.214, 1.520, -0.028)],
            [0.028, 0.040, 0.030, 0.011],
            [0.010, 0.008, 0.006, 0.003],
            "leaf-mid",
            -38.0,
        ),
        (
            [(-0.046, 1.440, 0.004), (-0.112, 1.504, 0.002), (-0.174, 1.538, -0.012), (-0.214, 1.520, -0.028)],
            [0.028, 0.040, 0.030, 0.011],
            [0.010, 0.008, 0.006, 0.003],
            "leaf-mid",
            38.0,
        ),
        # Rear arching blades so side and back turnarounds read as a full layered leek crown!
        (
            [(0.026, 1.444, -0.012), (0.066, 1.518, -0.048), (0.100, 1.564, -0.094), (0.120, 1.556, -0.130)],
            [0.028, 0.038, 0.028, 0.010],
            [0.010, 0.008, 0.006, 0.003],
            "leaf-dark",
            -16.0,
        ),
        (
            [(-0.026, 1.444, -0.012), (-0.066, 1.518, -0.048), (-0.100, 1.564, -0.094), (-0.120, 1.556, -0.130)],
            [0.028, 0.038, 0.028, 0.010],
            [0.010, 0.008, 0.006, 0.003],
            "leaf-dark",
            16.0,
        ),
    ]
    for spine_pts, ws, ths, mat, roll in blades:
        add_leaf_blade(body, spine_pts, ws, ths, mat, "head", roll_deg=roll, fold_v=0.32)

    # Polite, refined gentlemanly leek face seated flush on the stalk
    add_face(
        body,
        eye_x=0.038,
        eye_y=1.348,
        eye_z=0.090,
        eye_rx=0.020,
        eye_ry=0.022,
        eye_rz=0.009,
        eye_yaw_deg=20.0,
        mouth_y=1.280,
        mouth_z=0.106,
        mouth_w=0.024,
        mouth_smile=0.006,
        mouth_curve_z=0.006,
        brow_lift=0.030,
        brow_tilt=0.004,
        brow_arch=0.003,
        brow_z_off=0.005,
        lid_hood=0.70,
    )


def build(mats):
    rig = armature("extra-leek", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    profile = outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.132,
        d_hip=0.102,
        w_waist=0.120,
        d_waist=0.096,
        w_chest=0.150,
        d_chest=0.112,
        hem_part="top-trim",
        ribbed_hem=True,
        collar_part="shirt",
        collar_style="shirt",
        lapel_part="top-trim",
        open_front=True,
        buttons_part="buttons",
        button_count=4,
        pockets=True,
        pocket_part="top-trim",
    )
    # Neat narrow knit tie down the center of his cream shirt!
    tie_pts = [
        profile_point(profile, 1.158, 0.0, 0.015),
        profile_point(profile, 1.080, 0.0, 0.014),
        profile_point(profile, 0.960, 0.0, 0.014),
        profile_point(profile, 0.840, 0.0, 0.014),
        profile_point(profile, 0.770, 0.0, 0.013),
    ]
    add_curved_tube(
        body,
        tie_pts,
        [(0.006, 0.014), (0.005, 0.013), (0.005, 0.018), (0.005, 0.022), (0.003, 0.005)],
        "tie",
        skin,
        sides=4,
        smooth=False,
        up_hint=(0.0, 0.0, 1.0),
    )

    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.039, 0.032, 0.025),
        leg_r=(0.051, 0.040, 0.032),
        cuff_part="top-trim",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="brogue",
    )

    _add_leek_head(body)

    body.finish("extra-leek-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Leek (character/extra-leek).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
