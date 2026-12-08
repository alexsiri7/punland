"""Extra townsfolk — Goat, character/extra-goat (#584, quality pass #624): a lanky, easygoing
Punland goat regular for The Three Crows and The Co-op. Sculpted elongated pale-cream goat head
with long tapered muzzle, layered tufted chin beard, curved ridged swept-back dark horns, and
broad cupped drooping ears, wearing a relaxed moss-green ribbed knit jumper with elbow patches
over a crisp cream shirt collar, warm brown cuffed corduroys, and dark laced boots. About 1.52 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-goat.py -- \\
        --out frontend/public/models/characters/extra-goat.glb \\
        [--previews docs/screenshots/blender/extra-goat]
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
    loft_profile,
    outfit_limbs,
    outfit_torso,
)

COLOURS = {
    "fur": "#DFD9CC",
    "fur-shade": "#B8B0A0",
    "skin": "#3A3C46",
    "horn": "#3A3C46",
    "horn-ring": "#26272E",
    "beard": "#A9A6B2",
    "nose": "#26272E",
    "top": "#3E5E44",
    "knit-rib": "#2F4A36",
    "patch": "#6E4628",
    "shirt": "#D9CDB4",
    "trousers": "#6E4628",
    "cuff": "#58371F",
    "shoes": "#2A1C1A",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#B8B0A0",
    "brows": "#3A3C46",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.52

# Lanky, slightly slouched easygoing pub regular: long legs, relaxed forward head & slouch.
BIPED = Biped(
    spine=(
        (0.0, 0.59, -0.004),
        (0.0, 0.77, 0.004),
        (0.0, 0.97, 0.018),
        (0.0, 1.10, 0.032),
        (0.0, 1.17, 0.038),
        (0.0, HEIGHT, 0.018),
    ),
    arm=(
        (0.166, 1.000, 0.018),
        (0.200, 0.790, 0.034),
        (0.180, 0.600, 0.072),
        (0.166, 0.520, 0.090),
    ),
    leg=(
        (0.074, 0.58, 0.0),
        (0.076, 0.32, 0.012),
        (0.078, 0.070, -0.006),
        (0.078, 0.018, 0.118),
    ),
    back=(0.0, 0.88, -0.145),
    ears=((0.082, 1.326, 0.018), (0.172, 1.242, 0.004)),
)

STYLE = Style(stride=0.96, knee=0.94, waddle=1.8, head=(0.0, -2.0, 0.0))

# Elongated sculpted goat cranium profile (shifted slightly forward with the relaxed slouch)
HEAD_PROFILE = [
    (1.160, 0.062, 0.098, -0.028),  # slim throat/jaw base
    (1.215, 0.086, 0.118, -0.048),  # narrow caprine lower cheeks
    (1.275, 0.098, 0.128, -0.062),  # cheekbones
    (1.335, 0.096, 0.126, -0.068),  # eye & brow level
    (1.385, 0.082, 0.110, -0.064),  # narrow sloping forehead
    (1.420, 0.060, 0.084, -0.052),  # crown between horn bases
    (1.438, 0.032, 0.056, -0.032),  # crown cap
]


def _add_goat_head(body: Body) -> None:
    """Sculpted goat head with elongated muzzle, layered goatee beard, curved ridged dark horns,
    broad cupped lop ears, and easygoing Punland face."""
    neck_skin = blend((1.08, "chest"), (1.13, "neck"), (1.20, "head"), soft=0.035)
    add_curved_tube(
        body,
        [(0.0, 1.080, 0.026), (0.0, 1.140, 0.034), (0.0, 1.200, 0.038)],
        [(0.066, 0.070), (0.062, 0.066), (0.060, 0.064)],
        "fur",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Main goat cranium
    loft_profile(body, HEAD_PROFILE, "fur", "head", segs=12, squircle=0.06, smooth=True)

    # Elongated gently downward-angled goat muzzle with sculpted bridge and broad soft lip
    muzzle_stations = [
        # (z, cy, rx, ry_top, ry_bot)
        (0.112, 1.268, 0.060, 0.052, 0.044),
        (0.148, 1.254, 0.050, 0.044, 0.038),
        (0.184, 1.242, 0.042, 0.038, 0.034),
        (0.214, 1.236, 0.036, 0.032, 0.028),
        (0.230, 1.234, 0.024, 0.022, 0.018),
    ]
    m_segs = 10
    muzzle_rings: list[list[Point]] = []
    for z, cy, rx, rt, rb in muzzle_stations:
        r_pts = []
        for i in range(m_segs):
            ang = 2.0 * math.pi * i / m_segs
            cs, sn = math.cos(ang), math.sin(ang)
            ry = rt if sn >= 0 else rb
            r_pts.append((rx * cs, cy + ry * sn, z))
        muzzle_rings.append(r_pts)
    add_loft(
        body,
        muzzle_rings,
        "fur",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.234, 0.236),
        smooth=True,
    )

    # Sculpted dark goat nose pad
    add_ellipsoid(
        body,
        (0.0, 1.246, 0.232),
        (0.024, 0.015, 0.011),
        "nose",
        "head",
        u_segs=8,
        v_segs=4,
        rot_xyz=(-12.0, 0.0, 0.0),
    )

    # Layered tufted goat goatee chin beard (central long tuft + two flanking tufts!)
    add_curved_tube(
        body,
        [
            (0.0, 1.210, 0.194),
            (0.0, 1.168, 0.204),
            (0.0, 1.124, 0.196),
            (0.0, 1.088, 0.184),
        ],
        [(0.024, 0.028), (0.022, 0.025), (0.014, 0.016), (0.005, 0.006)],
        "beard",
        "head",
        sides=7,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.012,
    )
    for sx in (-1, 1):
        add_curved_tube(
            body,
            [
                (sx * 0.016, 1.206, 0.184),
                (sx * 0.024, 1.166, 0.184),
                (sx * 0.018, 1.132, 0.174),
            ],
            [0.016, 0.013, 0.005],
            "beard",
            "head",
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.008,
        )

    # Curved swept-back sculpted dark horns with growth ridges rising to HEIGHT = 1.52 m!
    for sx in (-1, 1):
        h_pts = [
            (sx * 0.036, 1.404, 0.044),
            (sx * 0.052, 1.464, 0.024),
            (sx * 0.072, 1.504, -0.014),
            (sx * 0.092, 1.518, -0.062),
            (sx * 0.104, 1.500, -0.106),
        ]
        add_curved_tube(
            body,
            h_pts,
            [0.023, 0.019, 0.015, 0.010, 0.004],
            "horn",
            "head",
            sides=8,
            up_hint=(0.0, 1.0, 0.0),
            pole_end_extend=0.010,
        )
        # Subtle annular horn growth rings
        for frac, rad in ((0.20, 0.023), (0.42, 0.019), (0.65, 0.015)):
            i0 = min(len(h_pts) - 2, int(frac * (len(h_pts) - 1)))
            t_loc = frac * (len(h_pts) - 1) - i0
            cx = h_pts[i0][0] + (h_pts[i0 + 1][0] - h_pts[i0][0]) * t_loc
            cy = h_pts[i0][1] + (h_pts[i0 + 1][1] - h_pts[i0][1]) * t_loc
            cz = h_pts[i0][2] + (h_pts[i0 + 1][2] - h_pts[i0][2]) * t_loc
            add_ellipsoid(
                body,
                (cx, cy, cz),
                (rad, rad * 0.45, rad),
                "horn-ring",
                "head",
                u_segs=8,
                v_segs=3,
                rot_xyz=(35.0, sx * -15.0, 0.0),
            )

    # Broad cupped drooping lop goat ears flaring out and down
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        ear_bone = f"ear_{s}"
        ear_skin = blend((0.0, "head"), (base[1] - 0.005, ear_bone), soft=0.025)
        b = mirror(base, sx)
        t = mirror(tip, sx)
        mid1 = (b[0] + (t[0] - b[0]) * 0.35, b[1] + (t[1] - b[1]) * 0.25 + 0.008, b[2] + 0.004)
        mid2 = (b[0] + (t[0] - b[0]) * 0.72, b[1] + (t[1] - b[1]) * 0.68, b[2] + 0.002)
        add_curved_tube(
            body,
            [b, mid1, mid2, t],
            [(0.012, 0.022), (0.011, 0.032), (0.009, 0.028), (0.005, 0.014)],
            "fur",
            ear_skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.010,
        )
        # Shaded inner-ear hollow facing forward/down
        add_curved_tube(
            body,
            [
                (b[0] + sx * 0.015, b[1] - 0.008, b[2] + 0.010),
                (mid1[0], mid1[1] - 0.006, mid1[2] + 0.009),
                (mid2[0], mid2[1] - 0.005, mid2[2] + 0.007),
            ],
            [(0.005, 0.016), (0.005, 0.020), (0.004, 0.014)],
            "fur-shade",
            ear_skin,
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
        )

    # Relaxed, easygoing friendly goat face seated cleanly in the head contour
    add_face(
        body,
        eye_x=0.052,
        eye_y=1.334,
        eye_z=0.117,
        eye_rx=0.022,
        eye_ry=0.022,
        eye_rz=0.010,
        eye_yaw_deg=26.0,
        mouth_y=1.216,
        mouth_z=0.222,
        mouth_w=0.024,
        mouth_smile=0.006,
        mouth_curve_z=0.009,
        brow_lift=0.029,
        brow_tilt=-0.003,
        brow_arch=0.003,
        brow_z_off=0.006,
        lid_hood=0.64,
    )


def build(mats):
    rig = armature("extra-goat", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.146,
        d_hip=0.112,
        w_waist=0.140,
        d_waist=0.108,
        w_chest=0.164,
        d_chest=0.122,
        hem_part="knit-rib",
        ribbed_hem=True,
        collar_part="shirt",
        collar_style="shirt",
    )
    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.043, 0.036, 0.028),
        leg_r=(0.057, 0.045, 0.035),
        cuff_part="knit-rib",
        elbow_patch_part="patch",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="boot",
    )

    _add_goat_head(body)

    body.finish("extra-goat-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Goat (character/extra-goat).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="pub", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
