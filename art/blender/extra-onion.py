"""Extra townsfolk — Onion, character/extra-onion (#584, quality pass #624): a warm, plump,
round-bellied Punland vegetable regular for The Three Crows and The Co-op. Sculpted fluted
copper-amber teardrop onion bulb head with papery vertical skin ridges, pinched crown collar,
and a playful arching cluster of tubular green onion sprouts, wearing a cozy pear-shaped
haze-violet pub coat with lapels, brass buttons and pocket flaps over a cream collared shirt,
dark slacks, and polished shoes. About 1.38 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-onion.py -- \\
        --out frontend/public/models/characters/extra-onion.glb \\
        [--previews docs/screenshots/blender/extra-onion]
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
    add_loft,
    outfit_limbs,
    outfit_torso,
)

COLOURS = {
    "skin": "#C98A54",
    "onion-band": "#A86C3C",
    "onion-hi": "#DBA06A",
    "sprout": "#4E7E46",
    "sprout-dark": "#2F4A36",
    "top": "#6E6478",
    "lapel": "#4A4A5E",
    "shirt": "#E8E4DC",
    "buttons": "#E3C58A",
    "trousers": "#2F2D35",
    "shoes": "#2A1C1A",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#A86C3C",
    "brows": "#4A3425",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.38

# Shorter, plump, pear-shaped jovial regular: fuller waist/belly than shoulders, cozy waddle.
BIPED = Biped(
    spine=(
        (0.0, 0.50, 0.0),
        (0.0, 0.67, 0.006),
        (0.0, 0.85, 0.010),
        (0.0, 0.96, 0.012),
        (0.0, 1.02, 0.014),
        (0.0, HEIGHT, 0.012),
    ),
    arm=(
        (0.172, 0.885, 0.008),
        (0.214, 0.695, 0.026),
        (0.194, 0.530, 0.064),
        (0.180, 0.460, 0.084),
    ),
    leg=(
        (0.074, 0.49, 0.0),
        (0.076, 0.28, 0.012),
        (0.078, 0.068, -0.006),
        (0.078, 0.018, 0.116),
    ),
    back=(0.0, 0.77, -0.160),
)

STYLE = Style(stride=0.90, knee=0.95, waddle=2.5, head=(0.0, 2.0, 0.0))


def _add_onion_head(body: Body) -> None:
    """Authentic sculpted onion-bulb head: plump fluted teardrop bulb with meridional papery
    skin ribs, pinched papery neck-knot at crown, and a curling cluster of tubular green sprouts."""
    neck_skin = blend((0.93, "chest"), (0.97, "neck"), (1.02, "head"), soft=0.03)
    add_curved_tube(
        body,
        [(0.0, 0.925, 0.010), (0.0, 0.975, 0.012), (0.0, 1.020, 0.014)],
        [0.068, 0.070, 0.074],
        "skin",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Plump teardrop onion bulb with subtle 8-lobe meridional fluting!
    # (y, rx, rz, flute_amp)
    bulb_stations = [
        (0.985, 0.076, 0.074, 0.010),  # rounded bulb base
        (1.025, 0.126, 0.120, 0.024),  # plump lower onion cheeks
        (1.078, 0.148, 0.140, 0.030),  # widest onion belly!
        (1.135, 0.138, 0.132, 0.028),  # upper shoulder of bulb
        (1.186, 0.104, 0.100, 0.024),  # classic teardrop taper
        (1.226, 0.060, 0.058, 0.018),  # pinched papery crown neck
        (1.254, 0.032, 0.030, 0.010),  # top knot where green sprouts emerge
    ]
    segs = 16
    rings: list[list[Point]] = []
    for y, rx, rz, amp in bulb_stations:
        r_pts = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            # Keep face slightly smoother, deepen onion ribbing on flanks & back
            flute = 1.0 + amp * math.cos(8.0 * ang) * (0.35 + 0.65 * (1.0 - max(0.0, math.cos(ang)) ** 2))
            r_pts.append((rx * flute * math.sin(ang), y, 0.014 + rz * flute * math.cos(ang)))
        rings.append(r_pts)
    add_loft(
        body,
        rings,
        "skin",
        "head",
        cap_start=True,
        cap_end=True,
        smooth=True,
        row_parts={5: "onion-band", 6: "onion-band"},
    )

    # Surface-conforming papery meridian skin ribs tracing the onion's curve on sides & back
    for deg in (-145.0, -105.0, -65.0, 65.0, 105.0, 145.0):
        rad = math.radians(deg)
        s_a, c_a = math.sin(rad), math.cos(rad)
        rib_pts = []
        for y, rx, rz, _ in bulb_stations[1:]:
            rib_pts.append(((rx + 0.0035) * s_a, y, 0.014 + (rz + 0.0035) * c_a))
        add_curved_tube(
            body,
            rib_pts,
            [0.004, 0.006, 0.0065, 0.0055, 0.0045, 0.0035],
            "onion-band",
            "head",
            sides=4,
            up_hint=(0.0, 0.0, 1.0),
        )

    # Papery crinkled crown husk ring around the base of the green shoots
    add_ellipsoid(
        body,
        (0.0, 1.254, 0.014),
        (0.036, 0.018, 0.034),
        "onion-band",
        "head",
        u_segs=8,
        v_segs=4,
    )

    # Playful arching cluster of 5 tubular tapered green onion sprouts rising to HEIGHT = 1.38 m!
    sprouts = [
        # Main tall central-left arching shoot reaching 1.38 m
        (
            [(0.0, 1.250, 0.014), (-0.010, 1.308, 0.020), (-0.030, 1.356, 0.022), (-0.054, 1.375, 0.016)],
            [0.015, 0.013, 0.009, 0.004],
            "sprout",
        ),
        # Opposite right-curving tall shoot
        (
            [(0.006, 1.250, 0.012), (0.024, 1.306, 0.014), (0.052, 1.350, 0.008), (0.076, 1.362, -0.002)],
            [0.014, 0.012, 0.0085, 0.0035],
            "sprout-dark",
        ),
        # Perky short forward-left curling shoot
        (
            [(-0.008, 1.250, 0.020), (-0.036, 1.296, 0.034), (-0.068, 1.320, 0.042)],
            [0.012, 0.009, 0.0035],
            "sprout-dark",
        ),
        # Short playful right-front shoot
        (
            [(0.010, 1.250, 0.018), (0.040, 1.290, 0.030), (0.070, 1.304, 0.038)],
            [0.012, 0.009, 0.0035],
            "sprout",
        ),
        # Back-arching shoot for rich side/back silhouette
        (
            [(0.0, 1.250, 0.004), (0.004, 1.304, -0.020), (0.012, 1.344, -0.054)],
            [0.013, 0.010, 0.0035],
            "sprout",
        ),
    ]
    for sp_pts, sp_rads, mat in sprouts:
        add_curved_tube(
            body,
            sp_pts,
            sp_rads,
            mat,
            "head",
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.008,
        )

    # Warm, jovial friendly onion face seated flush on the bulb
    add_face(
        body,
        eye_x=0.048,
        eye_y=1.110,
        eye_z=0.136,
        eye_rx=0.023,
        eye_ry=0.024,
        eye_rz=0.010,
        eye_yaw_deg=20.0,
        mouth_y=1.044,
        mouth_z=0.145,
        mouth_w=0.030,
        mouth_smile=0.009,
        mouth_curve_z=0.008,
        brow_lift=0.032,
        brow_tilt=0.004,
        brow_arch=0.005,
        brow_z_off=0.005,
        lid_hood=0.72,
    )


def build(mats):
    rig = armature("extra-onion", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.160,
        d_hip=0.128,
        w_waist=0.170,
        d_waist=0.136,
        w_chest=0.158,
        d_chest=0.126,
        hem_drop=0.055,
        hem_flare=1.04,
        belly_forward=0.026,
        collar_part="shirt",
        collar_style="shirt",
        lapel_part="lapel",
        open_front=False,
        buttons_part="buttons",
        button_count=3,
        pockets=True,
        pocket_part="lapel",
        squircle=0.08,
    )
    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.043, 0.036, 0.027),
        leg_r=(0.057, 0.045, 0.035),
        cuff_part="lapel",
        hand_part="skin",
        shoe_style="brogue",
    )

    _add_onion_head(body)

    body.finish("extra-onion-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Onion (character/extra-onion).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
