"""Extra townsfolk — Radish, character/extra-radish (#584): a compact, cheerful Punland
vegetable regular for The Three Crows and The Co-op. Plump crimson-and-cream faceted radish
head with a spiky green leafy crown, wearing a warm mustard scarf over a charcoal waistcoat,
slate trousers, and sturdy boots. About 1.28 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-radish.py -- \\
        --out frontend/public/models/characters/extra-radish.glb
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import Body, ring
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import Biped, anchors, armature
from lib.rig import torso as torso_skin
from lib.townsfolk import add_face, add_leaf_frond, outfit_limbs, outfit_torso

COLOURS = {
    "radish-red": "#B8424A",
    "skin": "#EAE4D8",
    "leaf-mid": "#3E5E44",
    "leaf-dark": "#2F4A36",
    "top": "#3A3C46",
    "scarf": "#C99A54",
    "buttons": "#E3C58A",
    "trousers": "#26272E",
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

BIPED = Biped(
    spine=(
        (0.0, 0.45, 0.0),
        (0.0, 0.60, 0.004),
        (0.0, 0.77, 0.008),
        (0.0, 0.88, 0.010),
        (0.0, 0.94, 0.012),
        (0.0, HEIGHT, 0.010),
    ),
    arm=(
        (0.180, 0.80, 0.006),
        (0.205, 0.62, 0.022),
        (0.185, 0.48, 0.062),
        (0.172, 0.42, 0.080),
    ),
    leg=(
        (0.072, 0.44, 0.0),
        (0.074, 0.25, 0.012),
        (0.076, 0.065, -0.006),
        (0.076, 0.018, 0.112),
    ),
    back=(0.0, 0.70, -0.155),
)

STYLE = Style(stride=0.85, knee=0.90, waddle=3.5, head=(-2.0, 0.0, 0.0))


def build(mats):
    rig = armature("extra-radish", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.045)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.155,
        d_hip=0.125,
        w_waist=0.158,
        d_waist=0.128,
        w_chest=0.168,
        d_chest=0.132,
        scarf_part="scarf",
        buttons_part="buttons",
    )
    outfit_limbs(body, BIPED, arm_r=(0.042, 0.034, 0.026), leg_r=(0.056, 0.044, 0.034))

    # Plump two-tone radish bulb head: creamy lower cheek base + rich crimson upper bulb
    body.hull(
        ring((0.0, 0.91, 0.012), 0.088, 0.088) + ring((0.0, 0.985, 0.012), 0.132, 0.124),
        "skin",
        "head",
    )
    body.hull(
        ring((0.0, 0.975, 0.012), 0.134, 0.126)
        + ring((0.0, 1.075, 0.012), 0.138, 0.128)
        + ring((0.0, 1.155, 0.012), 0.095, 0.090)
        + ring((0.0, 1.185, 0.012), 0.042, 0.042),
        "radish-red",
        "head",
    )
    # Spiky leafy radish crown
    for base, tip, w, part, roll in (
        ((0.0, 1.17, 0.012), (0.0, 1.28, 0.010), 0.044, "leaf-mid", 0),
        ((-0.025, 1.16, 0.015), (-0.115, 1.26, 0.025), 0.040, "leaf-dark", 20),
        ((0.025, 1.16, 0.015), (0.115, 1.26, 0.025), 0.040, "leaf-dark", -20),
        ((0.0, 1.16, -0.010), (0.0, 1.25, -0.085), 0.038, "leaf-mid", 45),
    ):
        add_leaf_frond(body, base, tip, w, 0.014, part, "head", roll)

    add_face(
        body,
        eye_x=0.048,
        eye_y=1.045,
        eye_z=0.132,
        eye_rx=0.024,
        eye_ry=0.026,
        mouth_y=0.972,
        mouth_z=0.130,
        brow_tilt=-0.004,
    )

    body.finish("extra-radish-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Radish (character/extra-radish).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
