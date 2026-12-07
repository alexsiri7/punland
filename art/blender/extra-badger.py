"""Extra townsfolk — Badger, character/extra-badger (#584): a stocky, angular Punland badger
regular for The Three Crows and The Co-op. Cream head with iconic charcoal facial stripes,
pointed snout, small rounded white-tipped ears, wearing a brick-red pub jacket with lapels
over a cream tee, dark trousers, and heavy boots. About 1.56 m tall.

    timeout 900 blender -b --factory-startup --python art/blender/extra-badger.py -- \\
        --out frontend/public/models/characters/extra-badger.glb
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
    "fur-white": "#EAE4D8",
    "fur-dark": "#26272E",
    "skin": "#3A3C46",
    "nose": "#1C1D22",
    "top": "#6E4038",
    "lapel": "#5A332D",
    "shirt": "#D9CDB4",
    "trousers": "#2F2D35",
    "shoes": "#2A1C1A",
    "sole": "#1C1D22",
    "eyes": "#F4EFE6",
    "pupils": "#16161A",
    "eye-shine": "#FFE3A0",
    "eyelids": "#26272E",
    "brows": "#1C1D22",
    "mouth": "#2A1C1A",
}

HEIGHT = 1.56

BIPED = Biped(
    spine=(
        (0.0, 0.58, 0.0),
        (0.0, 0.78, 0.004),
        (0.0, 1.00, 0.008),
        (0.0, 1.14, 0.012),
        (0.0, 1.22, 0.016),
        (0.0, HEIGHT, 0.012),
    ),
    arm=(
        (0.205, 1.04, 0.008),
        (0.235, 0.82, 0.022),
        (0.210, 0.62, 0.062),
        (0.195, 0.55, 0.080),
    ),
    leg=(
        (0.082, 0.57, 0.0),
        (0.084, 0.32, 0.012),
        (0.086, 0.072, -0.006),
        (0.086, 0.018, 0.122),
    ),
    back=(0.0, 0.90, -0.165),
    ears=((0.095, 1.46, 0.005), (0.125, 1.55, -0.005)),
)

STYLE = Style(stride=0.92, knee=0.92, waddle=2.8, head=(2.0, 0.0, 0.0))


def build(mats):
    rig = armature("extra-badger", BIPED)
    body = Body(mats)
    skin = torso_skin(BIPED, soft=0.055)

    outfit_torso(
        body,
        BIPED,
        skin,
        w_hip=0.165,
        d_hip=0.130,
        w_waist=0.162,
        d_waist=0.126,
        w_chest=0.195,
        d_chest=0.142,
        collar_part="shirt",
        lapel_part="lapel",
    )
    outfit_limbs(
        body,
        BIPED,
        arm_r=(0.050, 0.042, 0.032),
        leg_r=(0.064, 0.050, 0.038),
        hand_part="skin",
    )

    # Sturdy neck & angular badger cranium
    body.hull(limb((0.0, 1.12, 0.012), (0.0, 1.24, 0.016), 0.082, 0.088, sides=8), "fur-white", "neck")
    body.hull(
        ring((0.0, 1.22, 0.016), 0.105, 0.108)
        + ring((0.0, 1.35, 0.018), 0.118, 0.116)
        + ring((0.0, 1.47, 0.010), 0.092, 0.098)
        + ring((0.0, 1.52, 0.005), 0.054, 0.062),
        "fur-white",
        "head",
    )
    # Angular tapering badger snout + dark nose tip
    body.hull(
        [
            (-0.062, 1.26, 0.095),
            (0.062, 1.26, 0.095),
            (-0.056, 1.34, 0.098),
            (0.056, 1.34, 0.098),
            (-0.034, 1.27, 0.185),
            (0.034, 1.27, 0.185),
            (-0.028, 1.32, 0.188),
            (0.028, 1.32, 0.188),
        ],
        "fur-white",
        "head",
    )
    body.hull(
        ring((0.0, 1.29, 0.186), 0.028, 0.018) + ring((0.0, 1.325, 0.194), 0.022, 0.016),
        "nose",
        "head",
    )
    # Iconic dark charcoal badger stripes proud on the cheeks, around the eyes, up to the ears
    for sx in (-1, 1):
        body.hull(
            [
                (sx * 0.028, 1.30, 0.138),
                (sx * 0.088, 1.29, 0.122),
                (sx * 0.032, 1.44, 0.118),
                (sx * 0.114, 1.41, 0.094),
                (sx * 0.050, 1.50, 0.025),
                (sx * 0.118, 1.46, 0.010),
                (sx * 0.044, 1.45, -0.055),
                (sx * 0.102, 1.40, -0.055),
            ],
            "fur-dark",
            "head",
        )
    # Small rounded dark ears with cream rims
    base, tip = BIPED.ears
    for s, sx in SIDES.items():
        b, t = mirror(base, sx), mirror(tip, sx)
        body.hull(limb(b, t, 0.034, 0.022, sides=6), "fur-dark", f"ear_{s}")
        body.hull(
            limb((t[0], t[1] - 0.014, t[2]), (t[0] + sx * 0.008, t[1] + 0.012, t[2]), 0.022, 0.010, sides=6),
            "fur-white",
            f"ear_{s}",
        )

    add_face(
        body,
        eye_x=0.056,
        eye_y=1.375,
        eye_z=0.128,
        eye_rx=0.024,
        eye_ry=0.025,
        mouth_y=1.272,
        mouth_z=0.175,
        mouth_w=0.026,
        brow_lift=0.030,
        brow_tilt=-0.004,
    )

    body.finish("extra-badger-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, STYLE)
    sit_clip(rig, BIPED, STYLE)
    return rig


def main() -> None:
    args = arguments("Build extra townsfolk: Badger (character/extra-badger).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    build(mats)
    export_glb(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
