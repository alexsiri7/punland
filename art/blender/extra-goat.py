"""Extra townsfolk — Goat, character/extra-goat (#584): a lanky, easygoing Punland goat
regular for The Three Crows and The Co-op. Pale-cream & slate angular goat head with swept-back
dark horns, tidy chin beard, and wide floppy ears, wearing a moss-green knit jumper over a
cream collar, warm brown corduroys, and dark boots. About 1.52 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-goat.py -- \\
        --out frontend/public/models/characters/extra-goat.glb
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
from lib.townsfolk import add_face, outfit_limbs, outfit_torso

COLOURS = {
    "fur": "#DFD9CC",
    "fur-shade": "#B8B0A0",
    "skin": "#3A3C46",
    "horn": "#3A3C46",
    "beard": "#A9A6B2",
    "nose": "#26272E",
    "top": "#3E5E44",
    "shirt": "#D9CDB4",
    "trousers": "#6E4628",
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

BIPED = Biped(
    spine=(
        (0.0, 0.59, 0.0),
        (0.0, 0.77, 0.004),
        (0.0, 0.97, 0.008),
        (0.0, 1.10, 0.012),
        (0.0, 1.17, 0.016),
        (0.0, HEIGHT, 0.010),
    ),
    arm=(
        (0.172, 1.00, 0.006),
        (0.202, 0.79, 0.020),
        (0.182, 0.60, 0.056),
        (0.168, 0.53, 0.074),
    ),
    leg=(
        (0.074, 0.58, 0.0),
        (0.076, 0.32, 0.012),
        (0.078, 0.070, -0.006),
        (0.078, 0.018, 0.116),
    ),
    back=(0.0, 0.88, -0.150),
    ears=((0.088, 1.33, -0.002), (0.165, 1.25, -0.022)),
)

STYLE = Style(stride=0.96, knee=0.94, waddle=1.8, head=(0.0, -2.0, 0.0))


def build(mats):
    rig = armature("extra-goat", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.05)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.145,
        d_hip=0.112,
        w_waist=0.140,
        d_waist=0.108,
        w_chest=0.165,
        d_chest=0.122,
        collar_part="shirt",
    )
    outfit_limbs(body, BIPED, arm_r=(0.042, 0.034, 0.026), leg_r=(0.056, 0.043, 0.033))

    # Goat neck & elongated angular head
    body.hull(limb((0.0, 1.08, 0.012), (0.0, 1.19, 0.016), 0.068, 0.072, sides=7), "fur", "neck")
    body.hull(
        ring((0.0, 1.18, 0.018), 0.086, 0.094)
        + ring((0.0, 1.31, 0.018), 0.098, 0.104)
        + ring((0.0, 1.40, 0.008), 0.080, 0.086)
        + ring((0.0, 1.43, 0.002), 0.048, 0.052),
        "fur",
        "head",
    )
    # Long rectangular goat muzzle + dark nose
    body.hull(
        [
            (-0.054, 1.21, 0.095),
            (0.054, 1.21, 0.095),
            (-0.048, 1.30, 0.095),
            (0.048, 1.30, 0.095),
            (-0.036, 1.19, 0.195),
            (0.036, 1.19, 0.195),
            (-0.032, 1.26, 0.195),
            (0.032, 1.26, 0.195),
        ],
        "fur",
        "head",
    )
    body.hull(
        ring((0.0, 1.225, 0.194), 0.024, 0.014) + ring((0.0, 1.255, 0.196), 0.022, 0.014),
        "nose",
        "head",
    )
    # Neat angular goat chin beard!
    body.hull(
        [
            (-0.028, 1.19, 0.175),
            (0.028, 1.19, 0.175),
            (-0.024, 1.18, 0.125),
            (0.024, 1.18, 0.125),
            (0.0, 1.105, 0.165),
            (0.0, 1.125, 0.135),
        ],
        "beard",
        "head",
    )
    # Swept-back curved angular horns rising to HEIGHT = 1.52 m
    for sx in (-1, 1):
        p0 = (sx * 0.042, 1.41, 0.012)
        p1 = (sx * 0.068, 1.49, -0.025)
        p2 = (sx * 0.090, 1.52, -0.095)
        body.hull(limb(p0, p1, 0.022, 0.016, sides=6), "horn", "head")
        body.hull(limb(p1, p2, 0.016, 0.007, sides=6), "horn", "head")
    # Wide drooping goat ears
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        b, t = mirror(base, sx), mirror(tip, sx)
        body.hull(limb(b, t, 0.028, 0.012, sides=5), "fur-shade", f"ear_{s}")

    add_face(
        body,
        eye_x=0.052,
        eye_y=1.338,
        eye_z=0.118,
        eye_rx=0.024,
        eye_ry=0.024,
        mouth_y=1.202,
        mouth_z=0.188,
        mouth_w=0.026,
        brow_lift=0.030,
        brow_tilt=-0.003,
    )

    body.finish("extra-goat-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Goat (character/extra-goat).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
