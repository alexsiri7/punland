"""Extra townsfolk — Onion, character/extra-onion (#584): a warm, round Punland vegetable
regular for The Three Crows and The Co-op. Papery copper-amber onion head tapering to a crisp
vertical green sprout topknot, wearing a haze-violet coat with lapels over a cream shirt,
dark slacks, and polished shoes. About 1.38 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-onion.py -- \\
        --out frontend/public/models/characters/extra-onion.glb
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, limb, ring
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import Biped, anchors, armature
from lib.rig import torso as torso_skin
from lib.townsfolk import add_face, add_leaf_frond, outfit_limbs, outfit_torso

COLOURS = {
    "skin": "#C98A54",
    "onion-band": "#A86C3C",
    "sprout": "#4E7E46",
    "sprout-dark": "#2F4A36",
    "top": "#6E6478",
    "lapel": "#4A4A5E",
    "shirt": "#E8E4DC",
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

BIPED = Biped(
    spine=(
        (0.0, 0.50, 0.0),
        (0.0, 0.67, 0.004),
        (0.0, 0.85, 0.008),
        (0.0, 0.96, 0.010),
        (0.0, 1.02, 0.012),
        (0.0, HEIGHT, 0.010),
    ),
    arm=(
        (0.175, 0.88, 0.006),
        (0.205, 0.69, 0.022),
        (0.185, 0.53, 0.058),
        (0.172, 0.47, 0.076),
    ),
    leg=(
        (0.072, 0.49, 0.0),
        (0.074, 0.28, 0.012),
        (0.076, 0.068, -0.006),
        (0.076, 0.018, 0.114),
    ),
    back=(0.0, 0.77, -0.150),
)

STYLE = Style(stride=0.90, knee=0.95, waddle=2.5, head=(0.0, 2.0, 0.0))


def build(mats):
    rig = armature("extra-onion", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.148,
        d_hip=0.118,
        w_waist=0.152,
        d_waist=0.122,
        w_chest=0.162,
        d_chest=0.126,
        collar_part="shirt",
        lapel_part="lapel",
    )
    outfit_limbs(body, BIPED, arm_r=(0.042, 0.034, 0.026), leg_r=(0.055, 0.043, 0.034))

    # Short onion neck & teardrop faceted bulb head with vertical papery ribs
    body.hull(limb((0.0, 0.93, 0.010), (0.0, 1.03, 0.012), 0.072, 0.080, sides=8), "skin", "neck")
    body.hull(
        ring((0.0, 0.99, 0.012), 0.092, 0.092)
        + ring((0.0, 1.08, 0.012), 0.136, 0.128)
        + ring((0.0, 1.18, 0.012), 0.112, 0.106)
        + ring((0.0, 1.25, 0.012), 0.048, 0.046),
        "skin",
        "head",
    )
    # Subtle darker onion-skin vertical flank ribs
    for sx in (-1, 1):
        body.hull(
            limb((sx * 0.115, 1.03, 0.012), (sx * 0.072, 1.22, 0.012), 0.026, 0.018, sides=5),
            "onion-band",
            "head",
        )
    # Perky green sprout topknot rising to HEIGHT = 1.38 m
    add_leaf_frond(body, (0.0, 1.24, 0.012), (-0.028, 1.38, 0.018), 0.020, 0.010, "sprout", "head", 10)
    add_leaf_frond(body, (0.0, 1.24, 0.010), (0.036, 1.36, 0.002), 0.018, 0.010, "sprout-dark", "head", -14)

    add_face(
        body,
        eye_x=0.046,
        eye_y=1.115,
        eye_z=0.130,
        mouth_y=1.045,
        mouth_z=0.124,
        brow_tilt=0.005,
    )

    body.finish("extra-onion-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Onion (character/extra-onion).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
