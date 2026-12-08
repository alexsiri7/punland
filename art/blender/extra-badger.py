"""Extra townsfolk — Badger, character/extra-badger (#584, quality pass #624): a stocky,
broad-shouldered Punland badger regular for The Three Crows and The Co-op. Sculpted cream
cranium with iconic sweeping charcoal facial stripes, tapered angular snout, rounded cupped
white-rimmed ears, wearing an open brick-red tweed pub jacket with lapels, pockets and brass
buttons over a cream collared shirt, dark cuffed trousers, sturdy badger paws, and heavy
laced work boots. About 1.56 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-badger.py -- \\
        --out frontend/public/models/characters/extra-badger.glb \\
        [--previews docs/screenshots/blender/extra-badger]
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
    "inner-ear": "#4A4854",
    "skin": "#3A3C46",
    "nose": "#1C1D22",
    "top": "#6E4038",
    "lapel": "#5A332D",
    "shirt": "#D9CDB4",
    "buttons": "#E3C58A",
    "trousers": "#2F2D35",
    "cuff": "#3A3C46",
    "shoes": "#3A2520",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#26272E",
    "brows": "#1C1D22",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.56

# Broad, sturdy pub-regular build: wide shoulders, grounded stance, relaxed bent arms.
BIPED = Biped(
    spine=(
        (0.0, 0.58, 0.0),
        (0.0, 0.78, 0.006),
        (0.0, 1.00, 0.014),
        (0.0, 1.14, 0.018),
        (0.0, 1.22, 0.020),
        (0.0, HEIGHT, 0.014),
    ),
    arm=(
        (0.200, 1.045, 0.012),
        (0.242, 0.825, 0.028),
        (0.214, 0.625, 0.068),
        (0.198, 0.545, 0.088),
    ),
    leg=(
        (0.086, 0.57, 0.0),
        (0.088, 0.32, 0.012),
        (0.090, 0.072, -0.006),
        (0.090, 0.018, 0.124),
    ),
    back=(0.0, 0.90, -0.172),
    ears=((0.092, 1.472, 0.004), (0.126, 1.556, -0.006)),
)

STYLE = Style(stride=0.92, knee=0.92, waddle=2.8, head=(2.0, 0.0, 0.0))

# Sculpted badger cranium profile: (y, half_width_x, front_z, back_z)
HEAD_PROFILE = [
    (1.200, 0.078, 0.088, -0.056),  # jaw base blending into sturdy neck
    (1.250, 0.116, 0.118, -0.082),  # broad badger jowls
    (1.315, 0.132, 0.130, -0.096),  # fullest cheek width
    (1.380, 0.124, 0.126, -0.098),  # eye & temple level
    (1.445, 0.104, 0.108, -0.088),  # brow & upper temples
    (1.495, 0.076, 0.078, -0.068),  # rounded upper crown
    (1.524, 0.042, 0.044, -0.036),  # crown cap
]


def _add_badger_head(body: Body) -> None:
    """Sculpted badger head with broad cheeks, tapered snout, sweeping charcoal facial stripes,
    cupped white-rimmed rounded ears, and friendly gruff Punland face."""
    # Sturdy cream badger neck blending smoothly into the jaw and collar
    neck_skin = blend((1.11, "chest"), (1.16, "neck"), (1.23, "head"), soft=0.035)
    add_curved_tube(
        body,
        [(0.0, 1.115, 0.014), (0.0, 1.175, 0.018), (0.0, 1.240, 0.020)],
        [(0.080, 0.084), (0.078, 0.082), (0.078, 0.082)],
        "fur-white",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Main cream badger cranium
    loft_profile(body, HEAD_PROFILE, "fur-white", "head", segs=14, squircle=0.08, smooth=True)

    # Sculpted angular tapering badger snout (6-ring loft with wider muzzle root & rounded jaw)
    snout_stations = [
        # (z, cy, rx, ry_top, ry_bot)
        (0.098, 1.300, 0.074, 0.056, 0.048),
        (0.132, 1.298, 0.062, 0.048, 0.042),
        (0.165, 1.296, 0.048, 0.038, 0.034),
        (0.194, 1.296, 0.034, 0.028, 0.026),
        (0.212, 1.298, 0.022, 0.020, 0.018),
    ]
    snout_rings: list[list[Point]] = []
    sn_segs = 10
    for z, cy, rx, rt, rb in snout_stations:
        r_pts = []
        for i in range(sn_segs):
            ang = 2.0 * math.pi * i / sn_segs
            cs, sn = math.cos(ang), math.sin(ang)
            ry = rt if sn >= 0 else rb
            r_pts.append((rx * cs, cy + ry * sn, z))
        snout_rings.append(r_pts)
    add_loft(
        body,
        snout_rings,
        "fur-white",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.300, 0.218),
        smooth=True,
    )

    # Prominent dark sculpted badger nose pad at snout tip
    add_ellipsoid(
        body,
        (0.0, 1.306, 0.214),
        (0.025, 0.019, 0.016),
        "nose",
        "head",
        u_segs=10,
        v_segs=5,
        rot_xyz=(-10.0, 0.0, 0.0),
    )

    # Iconic dark charcoal badger stripes projected cleanly onto the head profile!
    # Sweeping from upper snout cheeks around each eye and smoothly up to the ears & nape.
    for sx in (-1, 1):
        # (y, inner_deg, outer_deg, lift)
        stripe_rows = [
            (1.275, 22.0, 44.0, 0.007),
            (1.320, 18.0, 56.0, 0.009),
            (1.375, 16.0, 64.0, 0.009),
            (1.430, 19.0, 72.0, 0.008),
            (1.472, 26.0, 86.0, 0.007),
            (1.440, 62.0, 126.0, 0.006),
            (1.375, 86.0, 142.0, 0.006),
        ]
        st_o, st_i = [], []
        for yy, d_in, d_out, lift in stripe_rows:
            ro, ri = [], []
            for t in (0.0, 0.35, 0.70, 1.0):
                deg = d_in + (d_out - d_in) * t
                ang = math.radians(sx * deg)
                ro.append(profile_point(HEAD_PROFILE, yy, ang, lift, squircle=0.08))
                ri.append(profile_point(HEAD_PROFILE, yy, ang, -0.006, squircle=0.08))
            st_o.append(ro)
            st_i.append(ri)
        add_solid_sheet(body, st_o, st_i, "fur-dark", "head", smooth=True)
        # Tapered front snout stripe cheek continuation toward the muzzle bridge
        add_curved_tube(
            body,
            [
                (sx * 0.062, 1.325, 0.112),
                (sx * 0.048, 1.318, 0.148),
                (sx * 0.032, 1.310, 0.180),
            ],
            [(0.014, 0.018), (0.011, 0.014), (0.006, 0.007)],
            "fur-dark",
            "head",
            sides=6,
            up_hint=(0.0, 1.0, 0.0),
        )

    # Rounded cupped dark badger ears with iconic cream outer rims
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        ear_bone = f"ear_{s}"
        ear_skin = blend((0.0, "head"), (base[1] - 0.005, ear_bone), soft=0.02)
        b = mirror(base, sx)
        t = mirror(tip, sx)
        ear_stations = [
            (0.00, 0.036, 0.022, 0.004),
            (0.32, 0.040, 0.022, 0.006),
            (0.66, 0.035, 0.018, 0.005),
            (0.92, 0.022, 0.012, 0.002),
        ]
        yaw = math.radians(sx * -18.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        rings = []
        for frac, hw, dz, cup in ear_stations:
            cx = b[0] + (t[0] - b[0]) * frac
            cy = b[1] + (t[1] - b[1]) * frac
            cz = b[2] + (t[2] - b[2]) * frac
            pts_l = [
                (0.0, dz - cup),
                (hw * 0.72, dz * 0.65),
                (hw, 0.0),
                (hw * 0.68, -dz * 0.85),
                (0.0, -dz),
                (-hw * 0.68, -dz * 0.85),
                (-hw, 0.0),
                (-hw * 0.72, dz * 0.65),
            ]
            r_pts = []
            for lx, lz in pts_l:
                rx = lx * cy_a + lz * sy_a
                rz = -lx * sy_a + lz * cy_a
                r_pts.append((cx + rx, cy, cz + rz))
            rings.append(r_pts)
        add_loft(
            body,
            rings,
            "fur-dark",
            ear_skin,
            cap_start=True,
            cap_end=True,
            pole_end=(t[0], t[1] + 0.004, t[2]),
            row_parts={2: "fur-white", 3: "fur-white"},
            smooth=True,
        )
        # Inner ear cup
        ic_x = b[0] + (t[0] - b[0]) * 0.45
        ic_y = b[1] + (t[1] - b[1]) * 0.45
        ic_z = b[2] + (t[2] - b[2]) * 0.45 + 0.014
        add_ellipsoid(
            body,
            (ic_x, ic_y, ic_z),
            (0.018, 0.024, 0.007),
            "inner-ear",
            ear_skin,
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, sx * 18.0, sx * -15.0),
        )

    # Expressive gruff-but-friendly face seated flush inside the badger stripes
    add_face(
        body,
        eye_x=0.056,
        eye_y=1.376,
        eye_z=0.118,
        eye_rx=0.022,
        eye_ry=0.023,
        eye_rz=0.010,
        eye_yaw_deg=20.0,
        mouth_y=1.274,
        mouth_z=0.194,
        mouth_w=0.025,
        mouth_smile=0.005,
        mouth_curve_z=0.008,
        brow_lift=0.030,
        brow_tilt=-0.004,
        brow_arch=0.003,
        brow_z_off=0.007,
        lid_hood=0.68,
        whiskers=(
            (0.044, 1.292, 0.172, 0.055, 0.004),
            (0.044, 1.280, 0.170, 0.052, -0.006),
        ),
    )


def build(mats):
    rig = armature("extra-badger", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.055)

    profile = outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.168,
        d_hip=0.132,
        w_waist=0.160,
        d_waist=0.126,
        w_chest=0.196,
        d_chest=0.144,
        hem_drop=0.045,
        collar_part="shirt",
        collar_style="shirt",
        lapel_part="lapel",
        open_front=True,
        buttons_part="buttons",
        button_count=3,
        pockets=True,
        pocket_part="lapel",
    )
    # Small cream pocket square in his left breast pocket (+X)
    ps_p = profile_point(profile, 0.992, math.radians(34.0), 0.011)
    add_ellipsoid(
        body,
        ps_p,
        (0.018, 0.012, 0.005),
        "shirt",
        "chest",
        u_segs=6,
        v_segs=3,
        rot_xyz=(0.0, 34.0, 8.0),
        smooth=False,
    )

    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.052, 0.044, 0.034),
        leg_r=(0.066, 0.052, 0.040),
        cuff_part="lapel",
        hand_part="skin",
        trouser_cuff_part="cuff",
        shoe_style="workboot",
    )

    _add_badger_head(body)

    body.finish("extra-badger-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Badger (character/extra-badger).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="pub", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
