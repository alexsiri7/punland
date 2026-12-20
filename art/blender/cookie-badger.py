"""Cookie Badger, character/cookie-badger: the overly cheerful Girl-Scout-style badger blocking
the Cookie-Bridge into Punland's Online World with a towering trolley of cookies. Adapted from
extra-badger's sculpted badger cranium and broad biped rig, dressed in a crisp khaki scout
uniform with rolled sleeves, diagonal spray-teal merit sash studded with golden cookie badges,
jaunty scout beret, neckerchief, and a beaming open-mouth smile. About 1.54 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/cookie-badger.py -- \\
        --out frontend/public/models/characters/cookie-badger.glb \\
        [--previews docs/screenshots/blender/cookie-badger]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, blend
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin
from lib.townsfolk import (
    add_curved_tube,
    add_ellipsoid,
    add_face,
    add_loft,
    add_solid_sheet,
    loft_profile,
    outfit_limbs,
    outfit_torso,
    profile_point,
)

COLOURS = {
    "fur-white": "#EAE4D8",
    "fur-dark": "#26272E",
    "inner-ear": "#5A4E58",
    "skin": "#3A3C46",
    "nose": "#1C1D22",
    "top": "#A89872",         # crisp khaki-olive scout tunic
    "lapel": "#887A58",       # deeper khaki collar & pocket flaps
    "shirt": "#5FA39A",       # spray-teal scout neckerchief / collar accent
    "sash": "#3E6F69",        # rich scout sash
    "badge-gold": "#E3C58A",  # golden cookie merit badges
    "badge-chip": "#6E4628",  # tiny cookie badge chocolate chips
    "beret": "#3E6F69",       # jaunty tilted teal scout beret
    "buttons": "#E3C58A",
    "trousers": "#5E533E",    # warm khaki scout shorts/trousers
    "cuff": "#EAE4D8",        # crisp knee-sock cuffs
    "shoes": "#4A3224",       # sturdy brown scout lace-ups
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#26272E",
    "brows": "#1C1D22",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.54

BIPED = Biped(
    spine=(
        (0.0, 0.56, 0.0),
        (0.0, 0.76, 0.008),
        (0.0, 0.98, 0.016),
        (0.0, 1.12, 0.020),
        (0.0, 1.20, 0.022),
        (0.0, HEIGHT, 0.016),
    ),
    arm=(
        (0.192, 1.030, 0.014),
        (0.236, 0.815, 0.032),
        (0.208, 0.625, 0.076),
        (0.192, 0.545, 0.098),
    ),
    leg=(
        (0.084, 0.55, 0.0),
        (0.086, 0.31, 0.012),
        (0.088, 0.072, -0.006),
        (0.088, 0.018, 0.122),
    ),
    back=(0.0, 0.88, -0.168),
    ears=((0.090, 1.452, 0.004), (0.124, 1.530, -0.006)),
)

STYLE = Style(stride=0.98, knee=0.96, waddle=3.4, head=(4.0, 0.0, 0.0))

HEAD_PROFILE = [
    (1.180, 0.076, 0.086, -0.056),
    (1.230, 0.114, 0.116, -0.080),
    (1.295, 0.130, 0.128, -0.094),
    (1.360, 0.122, 0.124, -0.096),
    (1.425, 0.102, 0.106, -0.086),
    (1.475, 0.074, 0.076, -0.066),
    (1.504, 0.042, 0.044, -0.036),
]


def _add_badger_head(body: Body) -> None:
    """Sculpted badger head with bold charcoal stripes, jaunty scout beret, and huge beaming smile."""
    neck_skin = blend((1.09, "chest"), (1.14, "neck"), (1.21, "head"), soft=0.035)
    add_curved_tube(
        body,
        [(0.0, 1.095, 0.014), (0.0, 1.155, 0.018), (0.0, 1.220, 0.020)],
        [(0.078, 0.082), (0.076, 0.080), (0.076, 0.080)],
        "fur-white",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    loft_profile(body, HEAD_PROFILE, "fur-white", "head", segs=14, squircle=0.08, smooth=True)

    # Tapered badger snout (loft rings matching extra-badger.py)
    snout_stations = [
        (0.098, 1.280, 0.070, 0.054, 0.046),
        (0.132, 1.278, 0.058, 0.046, 0.040),
        (0.165, 1.276, 0.046, 0.036, 0.032),
        (0.194, 1.276, 0.032, 0.026, 0.024),
        (0.212, 1.278, 0.020, 0.018, 0.016),
    ]
    snout_rings: list[list[Point]] = []
    for z, cy, rx, rt, rb in snout_stations:
        r_pts = []
        for i in range(10):
            ang = 2.0 * math.pi * i / 10
            cs, sn = math.cos(ang), math.sin(ang)
            r_pts.append((rx * cs, cy + (rt if sn >= 0 else rb) * sn, z))
        snout_rings.append(r_pts)
    add_loft(
        body,
        snout_rings,
        "fur-white",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.280, 0.218),
        smooth=True,
    )

    # Wet dark button nose at snout tip
    add_ellipsoid(body, (0.0, 1.290, 0.224), (0.022, 0.016, 0.015), "nose", "head", u_segs=8, v_segs=4)

    # Iconic sweeping charcoal badger facial stripes on both sides
    for sx in (-1, 1):
        stripe_pts: list[Point] = [
            (sx * 0.024, 1.300, 0.184),
            (sx * 0.054, 1.340, 0.126),
            (sx * 0.066, 1.374, 0.106),
            (sx * 0.078, 1.425, 0.068),
            (sx * 0.084, 1.462, -0.008),
            (sx * 0.074, 1.410, -0.084),
        ]
        add_curved_tube(
            body,
            stripe_pts,
            [(0.014, 0.012), (0.026, 0.014), (0.032, 0.014), (0.030, 0.014), (0.026, 0.014), (0.022, 0.014)],
            "fur-dark",
            "head",
            sides=8,
            up_hint=(0.0, 1.0, 0.0),
        )

    # Rounded white-rimmed badger ears
    for side, sx in (("l", -1), ("r", 1)):
        ear_skin = f"ear_{side}"
        b, t = mirror(BIPED.ears[0], sx), mirror(BIPED.ears[1], sx)
        add_curved_tube(
            body,
            [b, ((b[0] + t[0]) * 0.5, (b[1] + t[1]) * 0.5 + 0.008, (b[2] + t[2]) * 0.5), t],
            [(0.030, 0.022), (0.034, 0.020), (0.024, 0.012)],
            "fur-dark",
            ear_skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
        )
        add_ellipsoid(
            body,
            (t[0], t[1] + 0.004, t[2]),
            (0.024, 0.016, 0.014),
            "fur-white",
            ear_skin,
            u_segs=8,
            v_segs=4,
        )
        ic_x = b[0] + (t[0] - b[0]) * 0.45
        ic_y = b[1] + (t[1] - b[1]) * 0.45
        ic_z = b[2] + (t[2] - b[2]) * 0.45 + 0.014
        add_ellipsoid(
            body,
            (ic_x, ic_y, ic_z),
            (0.017, 0.022, 0.007),
            "inner-ear",
            ear_skin,
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, sx * 18.0, sx * -15.0),
        )

    # Jaunty tilted teal Girl-Scout beret perched on crown!
    add_ellipsoid(
        body,
        (-0.018, 1.505, -0.006),
        (0.118, 0.040, 0.112),
        "beret",
        "head",
        u_segs=12,
        v_segs=5,
        rot_xyz=(-6.0, 0.0, 14.0),
        smooth=False,
    )
    add_ellipsoid(
        body,
        (-0.028, 1.544, -0.008),
        (0.018, 0.016, 0.018),
        "badge-gold",
        "head",
        u_segs=6,
        v_segs=3,
        smooth=False,
    )

    # Overly cheerful wide-eyed, huge-grin scout expression!
    add_face(
        body,
        eye_x=0.056,
        eye_y=1.358,
        eye_z=0.118,
        eye_rx=0.024,
        eye_ry=0.025,
        eye_rz=0.010,
        eye_yaw_deg=18.0,
        mouth_y=1.254,
        mouth_z=0.194,
        mouth_w=0.032,
        mouth_smile=0.014,
        mouth_curve_z=0.010,
        brow_lift=0.036,
        brow_tilt=0.006,
        brow_arch=0.006,
        brow_z_off=0.008,
        lid_hood=0.18,
        whiskers=(
            (0.044, 1.272, 0.172, 0.052, 0.006),
            (0.044, 1.260, 0.170, 0.048, -0.002),
        ),
    )


def _add_scout_sash_and_badges(body: Body, profile) -> None:
    """Diagonal spray-teal scout sash studded with golden chocolate-chip cookie merit badges!"""
    sash_pts: list[Point] = []
    # Diagonal wrap across chest from right shoulder (+X) down to left hip (-X)
    for k in range(7):
        t = k / 6.0
        y = 1.07 - t * 0.44
        ang = math.radians(52.0 - t * 108.0)
        sash_pts.append(profile_point(profile, y, ang, 0.016))
    add_curved_tube(
        body,
        sash_pts,
        [(0.034, 0.012)] * len(sash_pts),
        "sash",
        "chest",
        sides=8,
        up_hint=(0.0, 0.0, 1.0),
    )
    # Four shiny circular cookie merit badges pinned along the sash
    for idx in (1, 2, 3, 4):
        bx, by, bz = sash_pts[idx]
        add_ellipsoid(
            body,
            (bx, by, bz + 0.012),
            (0.021, 0.021, 0.007),
            "badge-gold",
            "chest",
            u_segs=8,
            v_segs=3,
            smooth=False,
        )
        add_ellipsoid(
            body,
            (bx + 0.005, by + 0.004, bz + 0.018),
            (0.005, 0.005, 0.004),
            "badge-chip",
            "chest",
            u_segs=5,
            v_segs=2,
            smooth=False,
        )
    # Scout neckerchief knot at throat
    add_ellipsoid(body, (0.0, 1.070, 0.132), (0.038, 0.032, 0.024), "shirt", "chest", u_segs=8, v_segs=4, smooth=False)


def build(mats):
    rig = armature("cookie-badger", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.055)

    profile = outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.162,
        d_hip=0.128,
        w_waist=0.154,
        d_waist=0.122,
        w_chest=0.188,
        d_chest=0.138,
        hem_drop=0.042,
        collar_part="shirt",
        collar_style="shirt",
        lapel_part="lapel",
        open_front=False,
        buttons_part="buttons",
        button_count=3,
        pockets=True,
        pocket_part="lapel",
    )
    _add_scout_sash_and_badges(body, profile)

    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.048, 0.042, 0.032),
        leg_r=(0.062, 0.048, 0.038),
        cuff_part="lapel",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="workboot",
    )

    _add_badger_head(body)

    body.finish("cookie-badger-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build Cookie Badger (character/cookie-badger).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
