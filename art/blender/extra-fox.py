"""Extra townsfolk — Fox, character/extra-fox (#584): a lean, sharp-featured Punland fox
regular for The Three Crows and The Co-op. Russet-orange angular head with cream cheeks,
pointed snout, tall dark-tipped ears, bushy cream-tipped tail, wearing a dusk-blue waxed
coat, poster-red scarf, dark jeans, and tan boots. About 1.54 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-fox.py -- \\
        --out frontend/public/models/characters/extra-fox.glb
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, limb, ring
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin
from lib.townsfolk import add_face, add_tail_chain, outfit_limbs, outfit_torso

COLOURS = {
    "fur": "#C96A3A",
    "cheek": "#EAE4D8",
    "fur-dark": "#26272E",
    "skin": "#26272E",
    "nose": "#1C1D22",
    "top": "#2E3A52",
    "scarf": "#C8483B",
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
    (0.0, 0.60, -0.10),
    (0.0, 0.56, -0.24),
    (0.0, 0.50, -0.40),
    (0.0, 0.48, -0.54),
)

BIPED = Biped(
    spine=(
        (0.0, 0.62, 0.0),
        (0.0, 0.80, 0.004),
        (0.0, 1.00, 0.008),
        (0.0, 1.12, 0.012),
        (0.0, 1.18, 0.016),
        (0.0, 1.42, 0.012),
    ),
    arm=(
        (0.165, 1.03, 0.006),
        (0.195, 0.82, 0.020),
        (0.175, 0.63, 0.056),
        (0.162, 0.56, 0.074),
    ),
    leg=(
        (0.070, 0.61, 0.0),
        (0.072, 0.34, 0.012),
        (0.074, 0.070, -0.006),
        (0.074, 0.018, 0.118),
    ),
    back=(0.0, 0.90, -0.145),
    ears=((0.068, 1.38, 0.005), (0.115, HEIGHT, -0.010)),
    tail=TAIL,
)

STYLE = Style(stride=1.05, knee=1.0, waddle=0.5, head=(-2.0, 3.0, 0.0))


def build(mats):
    rig = armature("extra-fox", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.135,
        d_hip=0.105,
        w_waist=0.125,
        d_waist=0.098,
        w_chest=0.155,
        d_chest=0.115,
        scarf_part="scarf",
        hem_drop=0.08,
    )
    outfit_limbs(body, BIPED, arm_r=(0.039, 0.032, 0.024), leg_r=(0.052, 0.040, 0.031))

    # Lean fox neck & sharp angular diamond-cheeked head
    body.hull(limb((0.0, 1.10, 0.012), (0.0, 1.20, 0.016), 0.060, 0.066, sides=7), "fur", "neck")
    body.hull(
        ring((0.0, 1.18, 0.016), 0.088, 0.095)
        + ring((0.0, 1.28, 0.020), 0.122, 0.105)
        + ring((0.0, 1.38, 0.012), 0.092, 0.092)
        + ring((0.0, 1.43, 0.008), 0.052, 0.056),
        "fur",
        "head",
    )
    # Pale cream lower cheeks & throat ruff
    for sx in (-1, 1):
        body.hull(
            [
                (sx * 0.020, 1.18, 0.065),
                (sx * 0.128, 1.24, 0.040),
                (sx * 0.105, 1.29, 0.082),
                (sx * 0.030, 1.25, 0.120),
                (sx * 0.095, 1.19, 0.015),
            ],
            "cheek",
            "head",
        )
    # Sharp tapered fox snout + black nose tip
    body.hull(
        [
            (-0.052, 1.24, 0.095),
            (0.052, 1.24, 0.095),
            (-0.042, 1.30, 0.095),
            (0.042, 1.30, 0.095),
            (-0.018, 1.24, 0.210),
            (0.018, 1.24, 0.210),
            (-0.014, 1.28, 0.212),
            (0.014, 1.28, 0.212),
        ],
        "fur",
        "head",
    )
    body.hull(
        ring((0.0, 1.255, 0.210), 0.018, 0.014) + ring((0.0, 1.282, 0.216), 0.015, 0.012),
        "nose",
        "head",
    )
    # Tall pointed fox ears with dark tips
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        b, t = mirror(base, sx), mirror(tip, sx)
        mid = ((b[0] + t[0]) * 0.5, (b[1] + t[1]) * 0.5, (b[2] + t[2]) * 0.5)
        body.hull(limb(b, mid, 0.038, 0.024, sides=5), "fur", f"ear_{s}")
        body.hull(limb(mid, t, 0.024, 0.006, sides=5), "fur-dark", f"ear_{s}")

    # Bushy russet fox tail with white tip
    add_tail_chain(body, TAIL, (0.042, 0.072, 0.068, 0.018), "fur", tip_part="cheek")

    add_face(
        body,
        eye_x=0.048,
        eye_y=1.328,
        eye_z=0.118,
        eye_rx=0.024,
        eye_ry=0.024,
        mouth_y=1.242,
        mouth_z=0.185,
        mouth_w=0.024,
        brow_lift=0.030,
        brow_tilt=0.006,
    )

    body.finish("extra-fox-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Fox (character/extra-fox).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
