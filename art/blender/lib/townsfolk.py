"""Shared angular low-poly townsfolk body helpers (#584): torso jackets/jumpers, tapered limbs,
boots/shoes, collars/scarves, and face.ts-compatible Punland faces (`eyes`, `pupils`,
`eye-shine`, `eyelids`, `brows`, `mouth`). Built with `lib/build.py` hulls so crowds stay
lightweight (~1,400–2,200 tris) and read cleanly under the two-tone toon ramp.
"""

import math
from collections.abc import Sequence

from .build import Body, Point, Skin, dome, limb, ring
from .rig import SIDES, Biped, mirror


def outfit_torso(
    body: Body,
    biped: Biped,
    skin: Skin,
    *,
    w_hip: float,
    d_hip: float,
    w_waist: float,
    d_waist: float,
    w_chest: float,
    d_chest: float,
    top_part: str = "top",
    trouser_part: str = "trousers",
    hem_drop: float = 0.04,
    collar_part: str | None = None,
    lapel_part: str | None = None,
    buttons_part: str | None = None,
    scarf_part: str | None = None,
) -> None:
    """Angular tailored torso (pelvis + waist + chest) with optional collar, lapels, buttons or scarf."""
    y_hip = biped.spine[0][1]
    y_sp = biped.spine[1][1]
    y_ch = biped.spine[2][1]
    y_nk = biped.spine[3][1]
    z_hip = biped.spine[0][2]
    z_ch = biped.spine[2][2]
    z_nk = biped.spine[3][2]

    # Pelvis / trouser seat
    body.hull(
        ring((0, y_hip - 0.06, z_hip), w_hip * 0.92, d_hip * 0.90)
        + ring((0, y_hip + 0.05, z_hip), w_hip, d_hip),
        trouser_part,
        "hips",
    )
    # Main jacket/jumper torso (lower hem to shoulder line)
    body.hull(
        ring((0, y_hip - hem_drop, z_hip), w_hip * 1.04, d_hip * 1.04)
        + ring((0, y_sp, (z_hip + z_ch) * 0.5), w_waist, d_waist)
        + ring((0, y_ch + 0.04, z_ch), w_chest, d_chest)
        + ring((0, y_nk - 0.01, z_nk), w_chest * 0.62, d_chest * 0.72),
        top_part,
        skin,
    )
    if collar_part:
        # Crisp V-neck shirt insert + collar tabs at the throat
        body.hull(
            ring((0, y_nk - 0.06, z_nk + d_chest * 0.68), w_chest * 0.24, 0.022)
            + ring((0, y_nk + 0.01, z_nk + d_chest * 0.42), w_chest * 0.30, 0.028),
            collar_part,
            "chest",
        )
    if lapel_part:
        for sx in (-1, 1):
            body.hull(
                [
                    (sx * w_chest * 0.14, y_ch - 0.02, z_ch + d_chest * 0.96),
                    (sx * w_chest * 0.44, y_ch + 0.02, z_ch + d_chest * 0.96),
                    (sx * w_chest * 0.48, y_nk - 0.01, z_nk + d_chest * 0.68),
                    (sx * w_chest * 0.22, y_nk - 0.01, z_nk + d_chest * 0.68),
                    (sx * w_chest * 0.14, y_ch - 0.02, z_ch + d_chest * 0.80),
                    (sx * w_chest * 0.44, y_ch + 0.02, z_ch + d_chest * 0.80),
                ],
                lapel_part,
                "chest",
            )
    if buttons_part:
        for by in (y_sp + 0.02, y_ch - 0.02, y_ch + 0.06):
            body.hull(
                ring((0, by, z_ch + d_chest * 0.98), 0.012, 0.010)
                + ring((0, by + 0.018, z_ch + d_chest * 0.98), 0.012, 0.010),
                buttons_part,
                skin,
            )
    if scarf_part:
        # Chunky wrap scarf around neck + hanging front tail
        body.hull(
            ring((0, y_nk - 0.035, z_nk + 0.005), w_chest * 0.54, d_chest * 0.72)
            + ring((0, y_nk + 0.040, z_nk + 0.005), w_chest * 0.48, d_chest * 0.64),
            scarf_part,
            "chest",
        )
        body.hull(
            [
                (0.015, y_nk - 0.02, z_nk + d_chest * 0.78),
                (0.088, y_nk - 0.02, z_nk + d_chest * 0.74),
                (0.095, y_sp - 0.02, z_ch + d_chest * 1.12),
                (0.022, y_sp - 0.02, z_ch + d_chest * 1.15),
                (0.015, y_nk - 0.02, z_nk + d_chest * 0.56),
                (0.088, y_nk - 0.02, z_nk + d_chest * 0.56),
                (0.095, y_sp - 0.02, z_ch + d_chest * 0.95),
                (0.022, y_sp - 0.02, z_ch + d_chest * 0.95),
            ],
            scarf_part,
            skin,
        )


def outfit_limbs(
    body: Body,
    biped: Biped,
    *,
    arm_r: tuple[float, float, float] = (0.044, 0.036, 0.028),
    leg_r: tuple[float, float, float] = (0.058, 0.044, 0.036),
    sleeve_part: str = "top",
    hand_part: str = "skin",
    trouser_part: str = "trousers",
    shoe_part: str = "shoes",
    sole_part: str = "sole",
) -> None:
    """Tapered sleeves, hands, trousers, and angular shoes resting flat on y = 0."""
    sh, el, wr, tip = biped.arm
    hip, kn, ank, toe = biped.leg
    r_sh, r_el, r_wr = arm_r
    r_hp, r_kn, r_ak = leg_r
    for s, sx in SIDES.items():
        m = lambda p: mirror(p, sx)  # noqa: E731
        # Arms
        body.hull(limb(m(sh), m(el), r_sh, r_el, sides=6), sleeve_part, f"upper_arm_{s}")
        body.hull(limb(m(el), m(wr), r_el * 0.96, r_wr, sides=6), sleeve_part, f"forearm_{s}")
        body.hull(limb(m(wr), m(tip), r_wr * 0.92, r_wr * 0.62, sides=6), hand_part, f"hand_{s}")
        # Legs
        body.hull(limb(m(hip), m(kn), r_hp, r_kn, sides=6), trouser_part, f"thigh_{s}")
        body.hull(limb(m(kn), m(ank), r_kn * 0.96, r_ak, sides=6), trouser_part, f"shin_{s}")
        # Angular boot/shoe flat on y = 0
        ax, ay, az = m(ank)
        tx, _ty, tz = m(toe)
        w = r_ak * 1.15
        heel_z = az - 0.055
        toe_z = tz + 0.025
        # Sole on y = 0..0.018
        body.hull(
            [
                (ax - w, 0.0, heel_z),
                (ax + w, 0.0, heel_z),
                (tx - w * 0.85, 0.0, toe_z),
                (tx + w * 0.85, 0.0, toe_z),
                (ax - w, 0.018, heel_z),
                (ax + w, 0.018, heel_z),
                (tx - w * 0.85, 0.018, toe_z),
                (tx + w * 0.85, 0.018, toe_z),
            ],
            sole_part,
            f"foot_{s}",
        )
        # Upper shoe
        body.hull(
            [
                (ax - w * 0.95, 0.016, heel_z + 0.004),
                (ax + w * 0.95, 0.016, heel_z + 0.004),
                (tx - w * 0.82, 0.016, toe_z - 0.004),
                (tx + w * 0.82, 0.016, toe_z - 0.004),
                (ax - w * 0.85, ay + 0.018, az - 0.036),
                (ax + w * 0.85, ay + 0.018, az - 0.036),
                (ax - w * 0.85, ay + 0.018, az + 0.036),
                (ax + w * 0.85, ay + 0.018, az + 0.036),
                (tx - w * 0.65, 0.052, toe_z - 0.022),
                (tx + w * 0.65, 0.052, toe_z - 0.022),
            ],
            shoe_part,
            f"foot_{s}",
        )


def add_face(
    body: Body,
    *,
    eye_x: float,
    eye_y: float,
    eye_z: float,
    eye_rx: float = 0.024,
    eye_ry: float = 0.026,
    mouth_y: float,
    mouth_z: float,
    mouth_w: float = 0.032,
    brow_lift: float = 0.034,
    brow_tilt: float = 0.005,
    skin: Skin = "head",
) -> None:
    """Adds Punland face features (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`) so
    three3d/face.ts expressions work automatically."""
    for sx in (-1, 1):
        cx = sx * eye_x
        body.hull(dome((cx, eye_y, eye_z), eye_rx, eye_ry, 0.009, sides=8), "eyes", skin)
        body.hull(dome((cx, eye_y - 0.002, eye_z + 0.008), eye_rx * 0.48, eye_ry * 0.50, 0.005, sides=8), "pupils", skin)
        body.hull(
            dome((cx - 0.005, eye_y + 0.006, eye_z + 0.012), eye_rx * 0.22, eye_ry * 0.22, 0.003, sides=6),
            "eye-shine",
            skin,
        )
        # Upper eyelid bar
        ly = eye_y + eye_ry * 0.72
        body.hull(
            [
                (cx - eye_rx * 0.95, ly, eye_z + 0.002),
                (cx + eye_rx * 0.95, ly, eye_z + 0.002),
                (cx - eye_rx * 0.90, ly + 0.011, eye_z + 0.009),
                (cx + eye_rx * 0.90, ly + 0.011, eye_z + 0.009),
                (cx - eye_rx * 0.95, ly, eye_z + 0.010),
                (cx + eye_rx * 0.95, ly, eye_z + 0.010),
            ],
            "eyelids",
            skin,
        )
        # Expressive brow
        by_in = eye_y + brow_lift
        by_out = eye_y + brow_lift + brow_tilt
        x_in = sx * (eye_x - eye_rx * 0.95)
        x_out = sx * (eye_x + eye_rx * 1.05)
        body.hull(
            [
                (x_in, by_in, eye_z + 0.003),
                (x_out, by_out, eye_z + 0.001),
                (x_in, by_in + 0.011, eye_z + 0.011),
                (x_out, by_out + 0.011, eye_z + 0.009),
                (x_in, by_in, eye_z + 0.011),
                (x_out, by_out, eye_z + 0.009),
            ],
            "brows",
            skin,
        )
    # Small angular mouth
    body.hull(
        [
            (-mouth_w, mouth_y, mouth_z),
            (mouth_w, mouth_y, mouth_z),
            (-mouth_w * 0.7, mouth_y - 0.012, mouth_z + 0.007),
            (mouth_w * 0.7, mouth_y - 0.012, mouth_z + 0.007),
            (-mouth_w, mouth_y + 0.005, mouth_z + 0.006),
            (mouth_w, mouth_y + 0.005, mouth_z + 0.006),
        ],
        "mouth",
        skin,
    )


def add_leaf_frond(
    body: Body,
    base: Point,
    tip: Point,
    width: float,
    thick: float,
    part: str,
    skin: Skin = "head",
    roll_deg: float = 0.0,
) -> None:
    """An angular folded vegetable leaf frond tapering from `base` to `tip`."""
    bx, by, bz = base
    tx, ty, tz = tip
    mx, my, mz = (bx + tx) * 0.5, (by + ty) * 0.5, (bz + tz) * 0.5
    rad = math.radians(roll_deg)
    wx, wz = width * math.cos(rad), width * math.sin(rad)
    nx, nz = -thick * math.sin(rad), thick * math.cos(rad)
    body.hull(
        [
            (bx - wx * 0.45, by, bz - wz * 0.45),
            (bx + wx * 0.45, by, bz + wz * 0.45),
            (bx, by, bz + thick),
            (mx - wx, my, mz - wz),
            (mx + wx, my, mz + wz),
            (mx + nx, my, mz + nz),
            (mx - nx, my, mz - nz),
            (tx, ty, tz),
        ],
        part,
        skin,
    )


def add_tail_chain(body: Body, points: Sequence[Point], radii: Sequence[float], part: str, tip_part: str | None = None) -> None:
    """Skinned multi-segment animal tail along `Biped.tail` points."""
    n = len(points) - 1
    for i in range(n):
        p = tip_part if (tip_part and i == n - 1) else part
        body.hull(limb(points[i], points[i + 1], radii[i], radii[i + 1], sides=6), p, f"tail_{i + 1}")
