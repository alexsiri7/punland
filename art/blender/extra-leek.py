"""Extra townsfolk — Leek, character/extra-leek (#584): a tall, lanky Punland vegetable
regular for The Three Crows and The Co-op. Pale-cream layered leek stalk head crowned with a
bold angular fan of dark & mid green leek leaves, wearing a dusk-teal cardigan with brass
buttons over a cream shirt, brown slacks, and dark brogues. About 1.62 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-leek.py -- \\
        --out frontend/public/models/characters/extra-leek.glb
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
    "skin": "#EAE4D4",
    "stalk-pale": "#B8C8A4",
    "leaf-mid": "#3E5E44",
    "leaf-dark": "#2F4A36",
    "top": "#5FA39A",
    "shirt": "#D9CDB4",
    "buttons": "#E3C58A",
    "trousers": "#4A3425",
    "shoes": "#2A1C1A",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#B8B2A0",
    "brows": "#2F4A36",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.62

BIPED = Biped(
    spine=(
        (0.0, 0.66, 0.0),
        (0.0, 0.85, 0.004),
        (0.0, 1.06, 0.008),
        (0.0, 1.18, 0.010),
        (0.0, 1.24, 0.012),
        (0.0, HEIGHT, 0.010),
    ),
    arm=(
        (0.165, 1.09, 0.006),
        (0.195, 0.86, 0.018),
        (0.175, 0.66, 0.055),
        (0.162, 0.59, 0.072),
    ),
    leg=(
        (0.072, 0.65, 0.0),
        (0.074, 0.36, 0.012),
        (0.076, 0.07, -0.006),
        (0.076, 0.018, 0.118),
    ),
    back=(0.0, 0.96, -0.145),
)

STYLE = Style(stride=0.95, knee=0.95, waddle=1.0, head=(1.0, 0.0, 0.0))


def build(mats):
    rig = armature("extra-leek", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.135,
        d_hip=0.105,
        w_waist=0.125,
        d_waist=0.100,
        w_chest=0.155,
        d_chest=0.115,
        collar_part="shirt",
        buttons_part="buttons",
    )
    outfit_limbs(body, BIPED, arm_r=(0.040, 0.032, 0.025), leg_r=(0.052, 0.040, 0.032))

    # Cylindrical pale leek stalk neck & head
    body.hull(limb((0.0, 1.16, 0.010), (0.0, 1.26, 0.012), 0.078, 0.088, sides=8), "skin", "neck")
    body.hull(
        ring((0.0, 1.23, 0.012), 0.090, 0.090)
        + ring((0.0, 1.38, 0.012), 0.092, 0.092)
        + ring((0.0, 1.44, 0.012), 0.082, 0.082),
        "skin",
        "head",
    )
    # Pale green transition band where leek stalk meets leaf fan
    body.hull(
        ring((0.0, 1.41, 0.012), 0.086, 0.086) + ring((0.0, 1.47, 0.012), 0.094, 0.082),
        "stalk-pale",
        "head",
    )
    # Iconic fanned leek leaf crown (5 crisp angular fronds)
    fronds = [
        ((0.0, 1.45, 0.010), (0.0, 1.62, 0.005), 0.050, 0.016, "leaf-mid", 0),
        ((-0.03, 1.45, 0.012), (-0.13, 1.60, 0.020), 0.046, 0.014, "leaf-dark", 18),
        ((0.03, 1.45, 0.012), (0.13, 1.60, 0.020), 0.046, 0.014, "leaf-dark", -18),
        ((-0.02, 1.45, -0.010), (-0.11, 1.56, -0.075), 0.042, 0.014, "leaf-mid", 32),
        ((0.02, 1.45, -0.010), (0.11, 1.56, -0.075), 0.042, 0.014, "leaf-mid", -32),
    ]
    for base, tip, w, th, part, roll in fronds:
        add_leaf_frond(body, base, tip, w, th, part, "head", roll)

    add_face(body, eye_x=0.040, eye_y=1.345, eye_z=0.098, mouth_y=1.285, mouth_z=0.098, brow_tilt=0.004)

    body.finish("extra-leek-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Leek (character/extra-leek).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
