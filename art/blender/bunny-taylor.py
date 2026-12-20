"""Bunny Taylor (character/bunny-taylor): Punland's raspy-voiced 80s power-ballad rock queen
(pun on Bonnie Tyler). A cream-furred rabbit with tall expressive ears rising through towering
teased golden-blonde 80s rock curls, dramatic midnight-charcoal shoulder-padded leather jacket
studded with Sign-gold hardware, flowing crimson stage scarf, slim indigo rock trousers, stacked
boots, and a fluffy cotton tail. About 1.72 m tall to ear tips.

    timeout 900 blender -b --factory-startup --python art/blender/bunny-taylor.py -- \\
        --out frontend/public/models/characters/bunny-taylor.glb \\
        [--previews docs/screenshots/blender/bunny-taylor]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, Point, blend
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin
from lib.townsfolk import (
    add_curved_tube,
    add_ellipsoid,
    add_face,
    add_loft,
    loft_profile,
    outfit_limbs,
    outfit_torso,
    profile_point,
)

COLOURS = {
    "fur": "#EAE4D8",          # soft warm cream rabbit fur
    "fur-light": "#F5F1E8",    # bright ivory cheek tufts, muzzle & cotton tail
    "inner-ear": "#C9898D",    # dusty-rose inner ears
    "nose": "#C86E74",         # warm rose-pink rabbit nose
    "hair": "#E3C58A",         # STYLE.md Sign gold — iconic 80s feathered blonde rock hair
    "hair-shadow": "#C99A54",  # warm amber-blonde depth curls
    "top": "#26272E",          # dramatic midnight-charcoal 80s leather jacket
    "lapel": "#3A3C46",        # structured leather lapels, cuffs & power shoulders
    "shirt": "#5FA39A",        # spray-teal satin stage blouse under open jacket
    "scarf": "#C8483B",        # STYLE.md Poster red — dramatic crimson rock scarf
    "gold": "#E3C58A",         # gold jacket studs, buckles & hoop earrings
    "buttons": "#E3C58A",
    "trousers": "#3B394F",     # deep dusk-indigo slim rock trousers
    "cuff": "#26272E",         # leather boot tops
    "shoes": "#26272E",        # rock-star boots
    "sole": "#141218",
    "skin": "#EAE4D8",         # rabbit paws
    "eyes": "#F4EFE6",
    "pupils": "#1A171C",
    "eye-shine": "#FFE3A0",
    "eyelids": "#8A7FA8",      # subtle 80s violet eyeshadow (`face.ts`)
    "brows": "#6A5038",        # expressive warm-blonde brows
    "mouth": "#A83B3A",        # dramatic rock-ballad crimson lip
}

HEIGHT = 1.72

BIPED = Biped(
    spine=(
        (0.0, 0.740, -0.004),  # hips
        (0.0, 0.920, 0.002),   # slim waist
        (0.0, 1.115, 0.008),   # chest
        (0.0, 1.245, 0.012),   # neck
        (0.0, 1.310, 0.014),   # head
        (0.0, 1.465, 0.008),   # crown
    ),
    arm=(
        (0.168, 1.185, 0.004),  # bold 80s power-shoulder
        (0.215, 0.975, 0.020),  # elbow
        (0.200, 0.785, 0.062),  # wrist
        (0.188, 0.705, 0.082),  # paw tip
    ),
    leg=(
        (0.072, 0.725, 0.000),  # hip
        (0.076, 0.400, 0.014),  # knee
        (0.078, 0.088, -0.008), # ankle
        (0.078, 0.020, 0.128),  # boot toe
    ),
    back=(0.0, 1.095, -0.118),
    ears=((0.044, 1.445, -0.008), (0.082, HEIGHT, -0.052)),
    tail=((0.0, 0.750, -0.098), (0.0, 0.775, -0.175)),
    hand=(0.194, 0.745, 0.072),
)

STYLE = Style(stride=1.02, knee=0.98, waddle=2.4, head=(3.0, 0.0, 0.0))

HEAD_PROFILE = [
    (1.275, 0.064, 0.072, -0.050),
    (1.315, 0.096, 0.098, -0.072),
    (1.365, 0.106, 0.104, -0.082),
    (1.415, 0.098, 0.098, -0.084),
    (1.455, 0.076, 0.078, -0.070),
    (1.482, 0.046, 0.048, -0.042),
]


def _add_bunny_head_and_hair(body: Body) -> None:
    """Sculpted cream rabbit head, dramatic feathered 80s rock mane, and tall expressive ears."""
    neck_skin = blend((1.20, "chest"), (1.25, "neck"), (1.31, "head"), soft=0.032)
    add_curved_tube(
        body,
        [(0.0, 1.195, 0.008), (0.0, 1.250, 0.012), (0.0, 1.310, 0.014)],
        [(0.052, 0.056), (0.048, 0.052), (0.050, 0.054)],
        "fur",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    loft_profile(body, HEAD_PROFILE, "fur", "head", segs=14, squircle=0.10, smooth=True)

    # Soft rabbit muzzle & fluffy cheek puffs
    snout_stations = [
        (0.082, 1.335, 0.060, 0.044, 0.038),
        (0.114, 1.334, 0.046, 0.034, 0.030),
        (0.140, 1.334, 0.030, 0.024, 0.022),
        (0.156, 1.336, 0.018, 0.016, 0.014),
    ]
    snout_rings: list[list[Point]] = []
    for z, cy, rx, rt, rb in snout_stations:
        pts = []
        for i in range(10):
            ang = 2.0 * math.pi * i / 10
            cs, sn = math.cos(ang), math.sin(ang)
            pts.append((rx * cs, cy + (rt if sn >= 0 else rb) * sn, z))
        snout_rings.append(pts)
    add_loft(body, snout_rings, "fur-light", "head", cap_start=True, cap_end=True, pole_end=(0.0, 1.338, 0.162), smooth=True)

    # Cheek fluff tufts + cute pink rabbit nose
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.068, 1.330, 0.078), (0.038, 0.030, 0.034), "fur-light", "head", u_segs=8, v_segs=4)
    add_ellipsoid(body, (0.0, 1.346, 0.164), (0.017, 0.013, 0.012), "nose", "head", u_segs=8, v_segs=4)

    # Tall sculpted bunny ears sweeping gracefully up and slightly back
    for side, sx in (("l", -1), ("r", 1)):
        ear_skin = f"ear_{side}"
        b = mirror(BIPED.ears[0], sx)
        t = mirror(BIPED.ears[1], sx)
        m1 = (b[0] + (t[0] - b[0]) * 0.36 + sx * 0.008, b[1] + (t[1] - b[1]) * 0.40, b[2] + (t[2] - b[2]) * 0.30)
        m2 = (b[0] + (t[0] - b[0]) * 0.72 + sx * 0.010, b[1] + (t[1] - b[1]) * 0.76, b[2] + (t[2] - b[2]) * 0.68)
        add_curved_tube(
            body,
            [b, m1, m2, t],
            [(0.024, 0.014), (0.034, 0.015), (0.029, 0.012), (0.012, 0.007)],
            "fur",
            ear_skin,
            sides=10,
            up_hint=(0.0, 0.0, 1.0),
        )
        # Dusty-rose inner ear lining
        add_ellipsoid(
            body,
            (m1[0], (m1[1] + m2[1]) * 0.5, (m1[2] + m2[2]) * 0.5 + 0.012),
            (0.018, 0.072, 0.006),
            "inner-ear",
            ear_skin,
            u_segs=8,
            v_segs=4,
            rot_xyz=(-12.0, sx * 12.0, sx * -10.0),
        )
        # Gold hoop rock earring near ear base!
        add_ellipsoid(
            body,
            (sx * 0.105, 1.320, 0.012),
            (0.010, 0.022, 0.022),
            "gold",
            "head",
            u_segs=8,
            v_segs=4,
            smooth=False,
        )

    # Iconic 80s feathered golden-blonde rock-ballad hair! Big windswept side waves + crown fluff + cascading back mane!
    hair_puffs = [
        # Crown tease & windswept fringe
        (0.0, 1.482, 0.044, 0.088, 0.044, 0.068, "hair", (14.0, 0.0, 0.0)),
        (-0.045, 1.466, 0.076, 0.064, 0.038, 0.050, "hair", (18.0, 12.0, 22.0)),
        (0.052, 1.462, 0.074, 0.062, 0.036, 0.048, "hair-shadow", (18.0, -12.0, -24.0)),
        # Dramatic feathered side wings (left & right)
        (-0.124, 1.410, 0.018, 0.062, 0.082, 0.074, "hair", (6.0, 10.0, 18.0)),
        (0.124, 1.410, 0.018, 0.062, 0.082, 0.074, "hair", (6.0, -10.0, -18.0)),
        (-0.142, 1.325, -0.018, 0.056, 0.088, 0.072, "hair-shadow", (0.0, 14.0, 24.0)),
        (0.142, 1.325, -0.018, 0.056, 0.088, 0.072, "hair-shadow", (0.0, -14.0, -24.0)),
        (-0.126, 1.242, -0.042, 0.052, 0.074, 0.064, "hair", (0.0, 12.0, 16.0)),
        (0.126, 1.242, -0.042, 0.052, 0.074, 0.064, "hair", (0.0, -12.0, -16.0)),
        # Full cascading back mane over shoulders
        (0.0, 1.430, -0.072, 0.118, 0.088, 0.068, "hair", (-10.0, 0.0, 0.0)),
        (0.0, 1.320, -0.095, 0.132, 0.105, 0.068, "hair-shadow", (-6.0, 0.0, 0.0)),
        (0.0, 1.215, -0.104, 0.142, 0.090, 0.062, "hair", (0.0, 0.0, 0.0)),
    ]
    for hx, hy, hz, rx, ry, rz, col, rot in hair_puffs:
        add_ellipsoid(body, (hx, hy, hz), (rx, ry, rz), col, "head", u_segs=8, v_segs=4, rot_xyz=rot, smooth=False)

    # Expressive rock-star eyes, violet eyeshadow lids, arched brows, crimson smile & whiskers
    add_face(
        body,
        eye_x=0.048,
        eye_y=1.390,
        eye_z=0.096,
        eye_rx=0.023,
        eye_ry=0.024,
        eye_rz=0.010,
        eye_yaw_deg=18.0,
        mouth_y=1.312,
        mouth_z=0.142,
        mouth_w=0.026,
        mouth_smile=0.010,
        mouth_curve_z=0.008,
        brow_lift=0.034,
        brow_tilt=0.005,
        brow_arch=0.007,
        brow_z_off=0.007,
        lid_hood=0.30,
        whiskers=(
            (0.040, 1.334, 0.126, 0.052, 0.005),
            (0.040, 1.324, 0.124, 0.048, -0.004),
        ),
    )


def _add_rock_jacket_details(body: Body, profile) -> None:
    """Bold 80s power-shoulder pads with gold studs, flowing crimson scarf, and fluffy cotton tail."""
    # Dramatic padded 80s shoulders with gold rock studs
    for sx in (-1, 1):
        add_ellipsoid(
            body,
            (sx * 0.174, 1.192, 0.004),
            (0.062, 0.036, 0.058),
            "lapel",
            "chest",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, 0.0, sx * -12.0),
            smooth=False,
        )
        for st_off in (-0.018, 0.0, 0.018):
            add_ellipsoid(
                body,
                (sx * (0.168 + st_off * 0.4), 1.224, 0.006 + st_off),
                (0.010, 0.008, 0.010),
                "gold",
                "chest",
                u_segs=6,
                v_segs=3,
                smooth=False,
            )

    # Dramatic crimson stage scarf wrapped snugly around neck with flowing chest tail
    scarf_ring: list[Point] = []
    for k in range(13):
        ang = math.radians(-180.0 + k * 30.0)
        scarf_ring.append((0.072 * math.sin(ang), 1.215 - 0.012 * math.cos(ang), 0.012 + 0.074 * math.cos(ang)))
    add_curved_tube(body, scarf_ring, [(0.020, 0.018)] * len(scarf_ring), "scarf", "chest", sides=8, up_hint=(0.0, 1.0, 0.0))
    # Trailing crimson scarf tail fluttering down left chest
    add_curved_tube(
        body,
        [(-0.044, 1.198, 0.088), (-0.064, 1.095, 0.132), (-0.082, 0.980, 0.140), (-0.094, 0.875, 0.142)],
        [(0.022, 0.010), (0.028, 0.010), (0.032, 0.009), (0.024, 0.008)],
        "scarf",
        "chest",
        sides=8,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Fluffy round cotton bunny tail!
    add_ellipsoid(
        body,
        (0.0, 0.768, -0.145),
        (0.056, 0.056, 0.052),
        "fur-light",
        "tail",
        u_segs=8,
        v_segs=4,
    )


def build(mats):
    rig = armature("bunny-taylor", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.055)

    profile = outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.142,
        d_hip=0.112,
        w_waist=0.120,
        d_waist=0.096,
        w_chest=0.162,
        d_chest=0.120,
        hem_drop=0.038,
        collar_part="shirt",
        collar_style="shirt",
        lapel_part="lapel",
        open_front=True,
        buttons_part="buttons",
        button_count=2,
        pockets=True,
        pocket_part="lapel",
    )
    _add_rock_jacket_details(body, profile)

    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.042, 0.036, 0.028),
        leg_r=(0.056, 0.044, 0.034),
        cuff_part="lapel",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="workboot",
    )

    _add_bunny_head_and_hair(body)

    body.finish("bunny-taylor-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build Bunny Taylor (character/bunny-taylor).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
