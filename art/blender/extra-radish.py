"""Extra townsfolk — Radish, character/extra-radish (#584, quality pass #624): a compact,
sprightly, cheerful Punland vegetable regular for The Three Crows and The Co-op. Sculpted
two-tone crimson-to-cream tapered radish bulb head with organic root-skin contour and a lush
rosette of arching V-folded green radish leaves, wearing a tailored charcoal waistcoat with
brass buttons over rolled-up cream shirt sleeves, a warm mustard scarf with fringe, slate
cuffed trousers, and sturdy burgundy-brown laced work boots. About 1.28 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-radish.py -- \\
        --out frontend/public/models/characters/extra-radish.glb \\
        [--previews docs/screenshots/blender/extra-radish]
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
    add_ellipsoid,
    add_face,
    add_leaf_blade,
    add_loft,
    outfit_limbs,
    outfit_torso,
)

COLOURS = {
    "radish-red": "#B8424A",
    "radish-shade": "#9C343C",
    "skin": "#EAE4D8",
    "leaf-mid": "#3E5E44",
    "leaf-dark": "#2F4A36",
    "top": "#3A3C46",
    "waistcoat-trim": "#2C2E38",
    "shirt": "#D9CDB4",
    "scarf": "#C99A54",
    "buttons": "#E3C58A",
    "trousers": "#26272E",
    "cuff": "#34363F",
    "shoes": "#5A332D",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#9C343C",
    "brows": "#2A1C1A",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.28

# Shortest, compact, sprightly regular: energetic slightly wide stance, waistcoat + rolled sleeves!
BIPED = Biped(
    spine=(
        (0.0, 0.45, 0.0),
        (0.0, 0.60, 0.006),
        (0.0, 0.77, 0.012),
        (0.0, 0.88, 0.016),
        (0.0, 0.94, 0.018),
        (0.0, HEIGHT, 0.012),
    ),
    arm=(
        (0.172, 0.800, 0.010),
        (0.208, 0.625, 0.028),
        (0.188, 0.480, 0.068),
        (0.176, 0.415, 0.088),
    ),
    leg=(
        (0.076, 0.44, 0.0),
        (0.078, 0.25, 0.012),
        (0.080, 0.065, -0.006),
        (0.080, 0.018, 0.114),
    ),
    back=(0.0, 0.70, -0.152),
)

STYLE = Style(stride=0.85, knee=0.90, waddle=3.5, head=(-2.0, 0.0, 0.0))


def _add_radish_head(body: Body) -> None:
    """Authentic two-tone sculpted radish bulb head: creamy-white tapered lower root chin blending
    organically into a plump crimson radish globe, crowned with a lively radial rosette of 7 curved
    V-folded green radish leaves rising cleanly to 1.28 m."""
    neck_skin = blend((0.86, "chest"), (0.90, "neck"), (0.95, "head"), soft=0.028)
    add_curved_tube(
        body,
        [(0.0, 0.860, 0.014), (0.0, 0.905, 0.016), (0.0, 0.945, 0.018)],
        [0.064, 0.068, 0.074],
        "skin",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Continuous sculpted radish bulb: tapered cream root jaw -> rosy transition -> plump crimson globe!
    # (y, rx, rz, zc)
    bulb_stations = [
        (0.918, 0.068, 0.064, 0.018),  # tapered creamy root base
        (0.952, 0.106, 0.100, 0.018),  # creamy lower cheeks
        (0.986, 0.134, 0.126, 0.018),  # cream-to-crimson radish waist!
        (1.032, 0.146, 0.136, 0.018),  # fullest plump crimson cheeks
        (1.084, 0.142, 0.132, 0.016),  # plump upper radish shoulders
        (1.132, 0.116, 0.108, 0.014),  # rounded crimson crown dome
        (1.164, 0.074, 0.070, 0.012),  # dimpled stem shoulder
        (1.178, 0.036, 0.034, 0.012),  # leafy rosette crown base
    ]
    segs = 14
    rings: list[list[Point]] = []
    for y, rx, rz, zc in bulb_stations:
        r_pts = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            # Very gentle natural organic radish fullness
            r_pts.append((rx * math.sin(ang), y, zc + rz * math.cos(ang)))
        rings.append(r_pts)
    add_loft(
        body,
        rings,
        "radish-red",
        "head",
        cap_start=True,
        cap_end=True,
        smooth=True,
        row_parts={-1: "skin", 0: "skin", 1: "skin", 6: "radish-shade", 7: "leaf-dark"},
    )

    # Subtle horizontal radish root-ring striation accents on flanks & back
    for ry, rrx, rrz, ang_a, ang_b in (
        (1.012, 0.143, 0.134, 62, 126),
        (1.012, 0.143, 0.134, -126, -62),
        (1.070, 0.144, 0.134, 136, 224),
    ):
        pts = []
        for k in range(5):
            a = math.radians(ang_a + (ang_b - ang_a) * k / 4.0)
            pts.append((rrx * math.sin(a), ry, 0.016 + rrz * math.cos(a)))
        add_curved_tube(body, pts, [0.0028] * 5, "radish-shade", "head", sides=4)

    # Crisp dark-green stem rosette hub at the top of the radish crown
    add_ellipsoid(
        body,
        (0.0, 1.180, 0.012),
        (0.044, 0.018, 0.042),
        "leaf-dark",
        "head",
        u_segs=8,
        v_segs=4,
    )

    # Lush radial rosette of 7 arching V-folded radish leaves rising cleanly to HEIGHT = 1.28 m!
    rosette = [
        # Center upright perky top leaf (reaches 1.28 m)
        (
            [(0.0, 1.178, 0.012), (0.0, 1.224, 0.016), (0.0, 1.262, 0.012), (0.0, 1.274, 0.004)],
            [0.022, 0.040, 0.036, 0.014],
            [0.009, 0.009, 0.007, 0.003],
            "leaf-mid",
            0.0,
        ),
        # Left & right broad upper rosette leaves
        (
            [(0.018, 1.176, 0.016), (0.060, 1.220, 0.026), (0.106, 1.250, 0.022), (0.138, 1.252, 0.012)],
            [0.020, 0.038, 0.034, 0.012],
            [0.008, 0.008, 0.006, 0.003],
            "leaf-dark",
            -24.0,
        ),
        (
            [(-0.018, 1.176, 0.016), (-0.060, 1.220, 0.026), (-0.106, 1.250, 0.022), (-0.138, 1.252, 0.012)],
            [0.020, 0.038, 0.034, 0.012],
            [0.008, 0.008, 0.006, 0.003],
            "leaf-dark",
            24.0,
        ),
        # Lower flaring outer side leaves
        (
            [(0.028, 1.172, 0.006), (0.086, 1.202, 0.000), (0.138, 1.208, -0.014), (0.168, 1.192, -0.024)],
            [0.018, 0.034, 0.028, 0.010],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-mid",
            -42.0,
        ),
        (
            [(-0.028, 1.172, 0.006), (-0.086, 1.202, 0.000), (-0.138, 1.208, -0.014), (-0.168, 1.192, -0.024)],
            [0.018, 0.034, 0.028, 0.010],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-mid",
            42.0,
        ),
        # Rear arching rosette leaves for full 360-degree silhouette
        (
            [(0.016, 1.174, -0.006), (0.048, 1.216, -0.042), (0.076, 1.238, -0.082), (0.092, 1.228, -0.108)],
            [0.020, 0.034, 0.028, 0.010],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-mid",
            -18.0,
        ),
        (
            [(-0.016, 1.174, -0.006), (-0.048, 1.216, -0.042), (-0.076, 1.238, -0.082), (-0.092, 1.228, -0.108)],
            [0.020, 0.034, 0.028, 0.010],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-mid",
            18.0,
        ),
    ]
    for sp_pts, ws, ths, mat, roll in rosette:
        add_leaf_blade(body, sp_pts, ws, ths, mat, "head", roll_deg=roll, fold_v=0.28)

    # Cheerful, sprightly friendly radish face seated flush on the bulb
    add_face(
        body,
        eye_x=0.048,
        eye_y=1.046,
        eye_z=0.136,
        eye_rx=0.024,
        eye_ry=0.025,
        eye_rz=0.010,
        eye_yaw_deg=20.0,
        mouth_y=0.976,
        mouth_z=0.136,
        mouth_w=0.028,
        mouth_smile=0.009,
        mouth_curve_z=0.007,
        brow_lift=0.032,
        brow_tilt=-0.003,
        brow_arch=0.005,
        brow_z_off=0.005,
        lid_hood=0.74,
    )


def build(mats):
    rig = armature("extra-radish", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.045)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.154,
        d_hip=0.122,
        w_waist=0.152,
        d_waist=0.120,
        w_chest=0.164,
        d_chest=0.128,
        hem_part="waistcoat-trim",
        hem_drop=0.035,
        scarf_part="scarf",
        buttons_part="buttons",
        button_count=4,
        pockets=True,
        pocket_part="waistcoat-trim",
    )
    # Crisp rolled-up cream shirt sleeves emerging from the charcoal waistcoat!
    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.042, 0.035, 0.027),
        leg_r=(0.056, 0.045, 0.035),
        sleeve_part="shirt",
        cuff_part="shirt",
        forearm_part="skin",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="workboot",
        rolled_sleeves=True,
    )

    _add_radish_head(body)

    body.finish("extra-radish-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Radish (character/extra-radish).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="pub", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
