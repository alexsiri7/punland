"""Extra townsfolk — Fox, character/extra-fox (#584, quality pass #624): a lean, sharp-featured
Punland fox regular for The Three Crows and The Co-op. Sculpted russet-orange diamond-cheeked
head with pale cream cheek ruffs, long tapered pointed snout, tall cupped dark-tipped ears,
lush curved cream-tipped tail, wearing a belted dusk-blue waxed field coat with flared hem,
chunky poster-red scarf, slim dark jeans, dark fox paws, and tan laced boots. About 1.54 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-fox.py -- \\
        --out frontend/public/models/characters/extra-fox.glb \\
        [--previews docs/screenshots/blender/extra-fox]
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
    add_tail_chain,
    loft_profile,
    outfit_limbs,
    outfit_torso,
)

COLOURS = {
    "fur": "#C96A3A",
    "cheek": "#EAE4D8",
    "fur-dark": "#26272E",
    "skin": "#26272E",
    "nose": "#1C1D22",
    "top": "#2E3A52",
    "coat-trim": "#232C40",
    "scarf": "#C8483B",
    "buckle": "#E3C58A",
    "trousers": "#26262C",
    "shoes": "#8A5A34",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#A8542C",
    "brows": "#2A1C1A",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.54

TAIL = (
    (0.0, 0.59, -0.105),
    (0.02, 0.54, -0.245),
    (0.04, 0.50, -0.405),
    (0.03, 0.53, -0.550),
)

# Lean, agile silhouette: narrow shoulders, slender waist, longer flared waxed coat & crisp stride.
BIPED = Biped(
    spine=(
        (0.0, 0.62, 0.0),
        (0.0, 0.80, 0.008),
        (0.0, 1.00, 0.016),
        (0.0, 1.12, 0.022),
        (0.0, 1.18, 0.026),
        (0.0, 1.42, 0.018),
    ),
    arm=(
        (0.156, 1.032, 0.012),
        (0.190, 0.820, 0.028),
        (0.172, 0.630, 0.070),
        (0.160, 0.550, 0.090),
    ),
    leg=(
        (0.068, 0.61, 0.0),
        (0.070, 0.34, 0.012),
        (0.072, 0.070, -0.006),
        (0.072, 0.018, 0.120),
    ),
    back=(0.0, 0.90, -0.145),
    ears=((0.064, 1.375, 0.010), (0.114, HEIGHT, -0.008)),
    tail=TAIL,
)

STYLE = Style(stride=1.05, knee=1.0, waddle=0.5, head=(-2.0, 3.0, 0.0))

# Sharp angular diamond-cheeked fox cranium profile
HEAD_PROFILE = [
    (1.170, 0.062, 0.074, -0.048),  # slim jaw into neck
    (1.225, 0.104, 0.108, -0.072),  # lower cheeks
    (1.275, 0.130, 0.116, -0.084),  # wide angular vulpine cheekbones!
    (1.328, 0.114, 0.112, -0.088),  # eye & temple level
    (1.378, 0.092, 0.094, -0.078),  # narrow tapered brow
    (1.414, 0.064, 0.066, -0.056),  # upper crown
    (1.434, 0.034, 0.036, -0.030),  # crown cap
]


def _add_fox_head(body: Body) -> None:
    """Sculpted vulpine head with high cheekbones, pale cream swept cheek ruffs, long pointed
    snout, tall cupped dark-tipped fox ears, and sly friendly face."""
    neck_skin = blend((1.10, "chest"), (1.14, "neck"), (1.20, "head"), soft=0.032)
    add_curved_tube(
        body,
        [(0.0, 1.100, 0.018), (0.0, 1.155, 0.022), (0.0, 1.210, 0.024)],
        [(0.060, 0.064), (0.058, 0.062), (0.058, 0.060)],
        "fur",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )
    # Pale cream fox throat ruff
    add_ellipsoid(
        body,
        (0.0, 1.168, 0.064),
        (0.054, 0.042, 0.038),
        "cheek",
        neck_skin,
        u_segs=8,
        v_segs=4,
    )

    # Main russet cranium with smooth pale-cream lower cheek transition (rows 0..1)
    loft_profile(
        body,
        HEAD_PROFILE,
        "fur",
        "head",
        segs=14,
        squircle=0.05,
        smooth=True,
        row_parts={-1: "cheek", 0: "cheek"},
    )

    # Single sleek swept-back pale-cream cheek-fur point flaring cleanly off each cheekbone
    for sx in (-1, 1):
        add_curved_tube(
            body,
            [
                (sx * 0.068, 1.242, 0.072),
                (sx * 0.112, 1.246, 0.044),
                (sx * 0.136, 1.250, 0.014),
            ],
            [(0.022, 0.026), (0.018, 0.024), (0.005, 0.006)],
            "cheek",
            "head",
            sides=7,
            up_hint=(0.0, 1.0, 0.0),
            pole_end_extend=0.010,
        )

    # Long sharp tapered fox snout (russet bridge + pale cream underside/chin!)
    snout_stations = [
        # (z, cy, rx, ry_top, ry_bot)
        (0.092, 1.268, 0.064, 0.044, 0.038),
        (0.135, 1.266, 0.048, 0.034, 0.030),
        (0.178, 1.265, 0.032, 0.024, 0.020),
        (0.214, 1.268, 0.018, 0.015, 0.013),
        (0.232, 1.272, 0.011, 0.010, 0.009),
    ]
    sn_segs = 10
    snout_rings: list[list[Point]] = []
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
        "fur",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.274, 0.238),
        smooth=True,
    )
    # Pale cream muzzle underside & chin pad
    add_curved_tube(
        body,
        [(0.0, 1.242, 0.098), (0.0, 1.244, 0.148), (0.0, 1.250, 0.192), (0.0, 1.260, 0.222)],
        [(0.022, 0.046), (0.018, 0.034), (0.013, 0.022), (0.008, 0.011)],
        "cheek",
        "head",
        sides=8,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Perky black fox nose button
    add_ellipsoid(
        body,
        (0.0, 1.278, 0.235),
        (0.015, 0.012, 0.012),
        "nose",
        "head",
        u_segs=8,
        v_segs=4,
    )

    # Tall pointed cupped fox ears with dark charcoal tips & pale cream inner hollows!
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        ear_bone = f"ear_{s}"
        ear_skin = blend((0.0, "head"), (base[1] - 0.005, ear_bone), soft=0.022)
        b = mirror(base, sx)
        t = mirror(tip, sx)
        ear_stations = [
            (0.00, 0.044, 0.028, 0.005),
            (0.28, 0.042, 0.025, 0.008),
            (0.56, 0.032, 0.019, 0.006),
            (0.80, 0.018, 0.012, 0.003),
            (0.95, 0.008, 0.006, 0.001),
        ]
        yaw = math.radians(sx * -16.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        rings = []
        for frac, hw, dz, cup in ear_stations:
            cx = b[0] + (t[0] - b[0]) * frac
            cy = b[1] + (t[1] - b[1]) * frac
            cz = b[2] + (t[2] - b[2]) * frac
            pts_l = [
                (0.0, dz - cup),
                (hw * 0.72, dz * 0.62),
                (hw, 0.0),
                (hw * 0.68, -dz * 0.85),
                (0.0, -dz),
                (-hw * 0.68, -dz * 0.85),
                (-hw, 0.0),
                (-hw * 0.72, dz * 0.62),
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
            "fur",
            ear_skin,
            cap_start=True,
            cap_end=True,
            pole_end=(t[0], t[1], t[2]),
            row_parts={2: "fur-dark", 3: "fur-dark", 4: "fur-dark"},
            smooth=True,
        )
        # Cream inner ear fluff
        inner_rings = []
        for frac, hw, dz in ((0.12, 0.022, 0.008), (0.42, 0.020, 0.008), (0.70, 0.011, 0.005)):
            cx = b[0] + (t[0] - b[0]) * frac
            cy = b[1] + (t[1] - b[1]) * frac
            cz = b[2] + (t[2] - b[2]) * frac + 0.017 * (1.0 - 0.35 * frac)
            pts_l = [
                (0.0, dz),
                (hw * 0.85, dz * 0.3),
                (hw, -dz * 0.4),
                (0.0, -dz * 0.7),
                (-hw, -dz * 0.4),
                (-hw * 0.85, dz * 0.3),
            ]
            r_pts = []
            for lx, lz in pts_l:
                rx = lx * cy_a + lz * sy_a
                rz = -lx * sy_a + lz * cy_a
                r_pts.append((cx + rx, cy, cz + rz))
            inner_rings.append(r_pts)
        add_loft(body, inner_rings, "cheek", ear_skin, cap_start=True, cap_end=True, smooth=True)

    # Sly, alert, friendly fox face seated flush in the skull (no side-profile bulge!)
    add_face(
        body,
        eye_x=0.048,
        eye_y=1.326,
        eye_z=0.103,
        eye_rx=0.022,
        eye_ry=0.022,
        eye_rz=0.010,
        eye_yaw_deg=24.0,
        mouth_y=1.246,
        mouth_z=0.204,
        mouth_w=0.024,
        mouth_smile=0.008,
        mouth_curve_z=0.012,
        brow_lift=0.028,
        brow_tilt=0.006,
        brow_arch=0.004,
        brow_z_off=0.006,
        lid_hood=0.66,
        whiskers=(
            (0.036, 1.262, 0.186, 0.068, 0.008),
            (0.036, 1.252, 0.182, 0.064, -0.005),
        ),
    )


def build(mats):
    rig = armature("extra-fox", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.136,
        d_hip=0.106,
        w_waist=0.120,
        d_waist=0.095,
        w_chest=0.152,
        d_chest=0.114,
        hem_drop=0.115,
        hem_flare=1.15,
        scarf_part="scarf",
        belt_part="coat-trim",
        buckle_part="buckle",
        pockets=True,
        pocket_part="coat-trim",
    )
    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.040, 0.033, 0.025),
        leg_r=(0.052, 0.041, 0.032),
        cuff_part="coat-trim",
        hand_part="skin",
        shoe_style="boot",
    )

    _add_fox_head(body)

    # Lush curved bushy fox tail with fluffy cream tip!
    add_tail_chain(body, TAIL, (0.040, 0.074, 0.078, 0.022), "fur", tip_part="cheek", sides=10)

    body.finish("extra-fox-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Fox (character/extra-fox).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    rig = build(mats)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(rig, os.path.abspath(args.previews), HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
