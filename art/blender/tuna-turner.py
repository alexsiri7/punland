"""Tuna Turner, Queen of Rock 'n' Sole: a fierce, glamorous bluefin tuna rockstar diva with
towering spiky auburn-gold rock hair, sleek silver-blue scales, expressive singing eyes and red
lips, a shimmering tiered gold-and-amber fringed mini-dress, gold cuff bracelets, long athletic
stage legs in crimson stiletto heels, and a sweeping crescent bluefin tail fin. About 1.56 m to
the peaks of her teased rockstar mane.

    blender -b --factory-startup --python art/blender/tuna-turner.py -- \\
        --out frontend/public/models/characters/tuna-turner.glb \\
        [--previews docs/screenshots/blender/tuna-turner]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, her left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "tuna-blue": "#364B6B",     # rich bluefin tuna indigo-slate dorsal & shoulders
    "tuna-mid": "#4F6A8A",      # STYLE.md Hoodie blue: sleek metallic-blue flanks & limbs
    "tuna-silver": "#B4BCC8",   # shimmering silver-slate cheeks, throat & lower belly
    "tuna-fin": "#2E3A52",      # STYLE.md Dusk blue: sleek sickle pectoral & crescent tail fins
    "hair-base": "#8A5A34",     # STYLE.md Guitar base: rich teased auburn-bronze rock hair
    "hair-gold": "#C99A54",     # STYLE.md Lamp amber: spiky golden highlights in mane
    "hair-hi": "#E8B566",       # STYLE.md Window glow: sunlit rockstar hair tips
    "dress": "#C99A54",         # STYLE.md Lamp amber: iconic shimmering gold fringe mini-dress
    "dress-gold": "#E3C58A",    # STYLE.md Sign gold: tiered metallic fringe tassels & belt
    "dress-dark": "#26272E",    # STYLE.md Slot: rockstar bodice leather/sequin contrast
    "heels": "#C8483B",         # STYLE.md Poster red: fierce crimson rockstar stage heels
    "sole": "#1C1D22",          # STYLE.md UI ground: outsole
    "eyes": "#F4EFE6",          # warm off-white sclera
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#2E3A52",       # bold smoky dusk-blue eyeshadow & winged lashes
    "brows": "#2A1C1A",         # STYLE.md Ink: fierce rockstar brows
    "mouth": "#C8483B",         # STYLE.md Poster red: bold singing crimson lipstick lips
}

HEIGHT = 1.56

TAIL = [
    (0.0, 0.720, -0.120),
    (0.0, 0.670, -0.225),
    (0.0, 0.625, -0.325),
]

BIPED = Biped(
    spine=(
        (0.0, 0.730, -0.004),  # hips
        (0.0, 0.880, 0.002),   # spine (cinched waist)
        (0.0, 1.045, 0.008),   # chest
        (0.0, 1.185, 0.014),   # neck
        (0.0, 1.255, 0.018),   # head
        (0.0, HEIGHT, 0.012),  # crown (peaks of big spiky mane)
    ),
    arm=(
        (0.168, 1.115, 0.002),  # strong stage shoulder
        (0.226, 0.925, -0.014), # poised elbow
        (0.218, 0.750, 0.032),  # gold-cuffed wrist
        (0.205, 0.635, 0.056),  # sickle pectoral fin tip
    ),
    leg=(
        (0.076, 0.730, -0.004), # hip
        (0.078, 0.425, 0.014),  # knee
        (0.078, 0.095, -0.008), # ankle
        (0.078, 0.016, 0.132),  # stiletto toe
    ),
    back=(0.0, 1.010, -0.140),
    tail=tuple(TAIL),
    hand=(0.212, 0.685, 0.046),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _assign_part_and_skin(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    skin: Skin | None,
    smooth: bool = True,
    recalc_normals: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    slot_idx = _ensure_slot(body, part)
    for f in faces:
        f.material_index = slot_idx
        f.smooth = smooth
    if recalc_normals and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    if skin is not None:
        verts = {v for f in faces for v in f.verts}
        for vert in verts:
            weights = {skin: 1.0} if isinstance(skin, str) else skin(gltf(vert.co))
            if len(weights) > 4:
                weights = dict(sorted(weights.items(), key=lambda kv: -kv[1])[:4])
            total = sum(weights.values())
            if total <= 0:
                continue
            for bone, weight in weights.items():
                if bone not in body.bones:
                    body.bones.append(bone)
                vert[body.deform][body.bones.index(bone)] = weight / total
    return faces


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    overrides: list[tuple[bmesh.types.BMFace, str]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        r_part = row_parts.get(r_idx, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                continue
            faces.append(f)
            if r_part != part:
                overrides.append((f, r_part))

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                continue

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                continue

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, p_name in overrides:
        f.material_index = _ensure_slot(body, p_name)
    return faces


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 10,
    v_segs: int = 6,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    ax, ay, az = (math.radians(a) for a in rot_xyz)

    def xform(x: float, y: float, z: float) -> Point:
        y1 = y * math.cos(ax) - z * math.sin(ax)
        z1 = y * math.sin(ax) + z * math.cos(ax)
        x2 = x * math.cos(ay) + z1 * math.sin(ay)
        z2 = -x * math.sin(ay) + z1 * math.cos(ay)
        x3 = x2 * math.cos(az) - y1 * math.sin(az)
        y3 = x2 * math.sin(az) + y1 * math.cos(az)
        return (cx + x3, cy + y3, cz + z2)

    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -math.pi / 2 + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append([
            xform(rx * cp * math.cos(t), ry * sp, rz * cp * math.sin(t))
            for t in (2 * math.pi * iu / u_segs for iu in range(u_segs))
        ])
    return add_loft(
        body,
        rings,
        part,
        skin,
        pole_start=xform(0.0, -ry, 0.0),
        pole_end=xform(0.0, ry, 0.0),
        smooth=smooth,
    )


def add_curved_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    sides: int = 6,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n = None

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            n_vec = hint - t_vec * hint.dot(t_vec)
            if n_vec.length < 1e-4:
                alt = Vector((1.0, 0.0, 0.0)) if abs(t_vec.x) < 0.8 else Vector((0.0, 1.0, 0.0))
                n_vec = alt - t_vec * alt.dot(t_vec)
            n_vec.normalize()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-4:
                n_vec = prev_n
            n_vec.normalize()
        b_vec = t_vec.cross(n_vec).normalized()
        prev_n = n_vec

        r_spec = radii[i]
        ra, rb = r_spec if isinstance(r_spec, tuple) else (r_spec, r_spec)
        rings.append([
            tuple(p + ra * math.cos(a) * b_vec + rb * math.sin(a) * n_vec)
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    return add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=smooth, row_parts=row_parts)


def add_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    tip_extend: float = 0.010,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    n_hint = Vector(normal_dir).normalized()
    rings: list[list[Point]] = []

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        n_vec = n_hint - t_vec * n_hint.dot(t_vec)
        if n_vec.length < 1e-4:
            alt = Vector((0.0, 1.0, 0.0)) if abs(t_vec.y) < 0.8 else Vector((0.0, 0.0, 1.0))
            n_vec = alt - t_vec * alt.dot(t_vec)
        n_vec.normalize()
        side_vec = t_vec.cross(n_vec).normalized()
        w, th = widths[i], thicknesses[i]
        rings.append([
            tuple(p + side_vec * w),
            tuple(p + n_vec * th),
            tuple(p - side_vec * w),
            tuple(p - n_vec * (th * 0.7)),
        ])

    end_dir = (pts[-1] - pts[-2]).normalized()
    pole_end = tuple(pts[-1] + end_dir * tip_extend)
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, pole_end=pole_end, smooth=smooth)


def build_body(body: Body) -> None:
    fringed_dress_and_torso(body)
    tuna_head_and_face(body)
    spiky_rockstar_mane(body)
    for side, x_sign in SIDES.items():
        fin_arm(body, side, x_sign)
        stage_leg_and_heel(body, side, x_sign)
    crescent_tuna_tail(body)


def fringed_dress_and_torso(body: Body) -> None:
    """Tailored shimmering gold-and-amber fringed rockstar mini-dress over sleek bluefin shoulders."""
    # Upper bare bluefin neck & collarbone above the asymmetric rockstar bodice
    neck_profile = [
        (1.060, 0.142, 0.096, -0.094),
        (1.135, 0.130, 0.090, -0.088),
        (1.195, 0.078, 0.070, -0.068),
    ]
    segs = 18
    n_rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in neck_profile
    ]
    add_loft(body, n_rings, "tuna-blue", blend((1.05, "chest"), (1.18, "neck"), soft=0.04), smooth=True)

    # Smooth hourglass cocktail/stage mini-dress (y = 0.56 to 1.08)
    dress_profile = [
        (0.565, 0.174, 0.136, -0.136),  # flared mini-dress hem
        (0.640, 0.162, 0.126, -0.126),  # lower hip
        (0.735, 0.154, 0.118, -0.118),  # hip curve
        (0.845, 0.116, 0.092, -0.092),  # cinched rockstar waist
        (0.955, 0.146, 0.118, -0.102),  # sculpted bodice bust
        (1.045, 0.154, 0.110, -0.100),  # sweetheart bodice top
        (1.085, 0.144, 0.096, -0.094),  # upper neckline trim
    ]
    d_rings: list[list[Point]] = []
    for y, hw, fz, bz in dress_profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Gentle sweetheart neckline dip at front center
            y_mod = y - (0.022 * max(0.0, sa) ** 2 if y > 1.03 else 0.0)
            z = fz * sa if sa >= 0 else -bz * sa
            ring.append((hw * ca, y_mod, z))
        d_rings.append(ring)
    add_loft(
        body,
        d_rings,
        "dress",
        TORSO_SKIN,
        smooth=True,
        row_parts={0: "dress-gold", 1: "dress", 2: "dress-gold", 4: "dress-dark", 5: "dress-gold"},
    )

    # Diagonal gold stage shoulder straps hugging collarbone
    for sx in (-1, 1):
        add_curved_tube(
            body,
            [
                (sx * 0.088, 1.055, 0.096),
                (sx * 0.118, 1.132, 0.030),
                (sx * 0.112, 1.125, -0.055),
                (sx * 0.085, 1.045, -0.095),
            ],
            [0.011, 0.012, 0.012, 0.011],
            "dress-gold",
            blend((1.02, "chest"), (1.16, "neck"), soft=0.04),
            sides=6,
            smooth=True,
        )

    # Delicate tapered fringe strands hugging the lower skirt hem and hip tier
    for tier_y, rx, rz, length, part in (
        (0.610, 0.168, 0.132, 0.072, "dress-gold"),
        (0.735, 0.156, 0.120, 0.064, "dress"),
    ):
        n_tassels = 18
        for k in range(n_tassels):
            a = 2 * math.pi * k / n_tassels + (0.18 if tier_y > 0.7 else 0.0)
            ca, sa = math.cos(a), math.sin(a)
            p0 = (rx * ca, tier_y, rz * sa)
            p1 = (rx * 1.04 * ca, tier_y - length * 0.55, rz * 1.04 * sa)
            p2 = (rx * 1.07 * ca, tier_y - length, rz * 1.07 * sa)
            add_curved_tube(
                body,
                [p0, p1, p2],
                [0.0085, 0.007, 0.0025],
                part,
                TORSO_SKIN,
                sides=5,
                smooth=True,
            )

    # Tailored dark rockstar waist belt with crisp gold buckle
    belt_pts = [
        (0.122 * math.cos(a), 0.845, 0.098 * math.sin(a))
        for a in (2 * math.pi * i / 18 for i in range(18))
    ]
    add_curved_tube(body, belt_pts + [belt_pts[0]], [0.014] * 19, "dress-dark", TORSO_SKIN, sides=6, cap_start=False, cap_end=False, smooth=True)
    # Crisp rectangular gold buckle frame at front center
    b_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.845, 0.106))
    for bx in (-0.020, 0.020):
        add_curved_tube(body, [(bx, 0.824, 0.106), (bx, 0.866, 0.106)], [0.006, 0.006], "dress-gold", b_skin, sides=4, smooth=False)
    for by in (0.824, 0.866):
        add_curved_tube(body, [(-0.020, by, 0.106), (0.020, by, 0.106)], [0.006, 0.006], "dress-gold", b_skin, sides=4, smooth=False)
    # Chunky gold necklace choker
    choker_pts = [
        (0.084 * math.cos(a), 1.192, 0.074 * math.sin(a) + 0.008)
        for a in (2 * math.pi * i / 16 for i in range(16))
    ]
    add_curved_tube(body, choker_pts + [choker_pts[0]], [0.009] * 17, "dress-gold", "neck", sides=5, cap_start=False, cap_end=False, smooth=True)


def tuna_head_and_face(body: Body) -> None:
    """Sleek streamlined bluefin tuna head with metallic silver lower cheeks/chin, fierce smoky-
    lidded eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`), and bold singing crimson
    lipstick lips (`mouth`)."""
    head_skin = blend((1.16, "chest"), (1.21, "neck"), (1.26, "head"), soft=0.035)
    profile = [
        (1.180, 0.076, 0.072, -0.068, 0.010),
        (1.225, 0.088, 0.102, -0.078, 0.016),
        (1.268, 0.102, 0.154, -0.088, 0.022),  # sleek protruding bluefin snout!
        (1.312, 0.104, 0.146, -0.092, 0.020),  # eye & cheek plane
        (1.356, 0.094, 0.118, -0.088, 0.014),  # brow under wild mane
        (1.392, 0.068, 0.084, -0.068, 0.006),  # crown inside rockstar mane
    ]
    segs = 14
    rings = [
        [
            (rx * math.cos(a) * (0.84 if math.sin(a) > 0.5 else 1.0), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off)
            for a in (2 * math.pi * i / segs for i in range(segs))
        ]
        for y, rx, fz, bz, z_off in profile
    ]
    add_loft(body, rings, "tuna-blue", head_skin, smooth=True, row_parts={0: "tuna-mid", 1: "tuna-silver"})

    # Silver lower cheek & chin contour
    add_ellipsoid(body, (0.0, 1.258, 0.108), (0.078, 0.038, 0.068), "tuna-silver", "head", u_segs=8, v_segs=4)

    # Bold singing crimson lipstick lips wrapping cleanly around the tuna snout (`mouth`)
    add_curved_tube(
        body,
        [(-0.052, 1.266, 0.148), (-0.020, 1.276, 0.178), (0.0, 1.272, 0.184), (0.020, 1.276, 0.178), (0.052, 1.266, 0.148)],
        [0.006, 0.012, 0.010, 0.012, 0.006],
        "mouth",
        "head",
        sides=6,
    )
    add_curved_tube(
        body,
        [(-0.048, 1.254, 0.146), (-0.018, 1.250, 0.174), (0.0, 1.248, 0.180), (0.018, 1.250, 0.174), (0.048, 1.254, 0.146)],
        [0.005, 0.010, 0.012, 0.010, 0.005],
        "mouth",
        "head",
        sides=6,
    )

    # Fierce expressive diva eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.064, 1.318, 0.122
        yaw = sx * 28.0
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.026, 0.015), "eyes", "head", u_segs=10, v_segs=5, rot_xyz=(0.0, yaw, 0.0))
        px, pz = ex + sx * 0.005, ez + 0.012
        add_ellipsoid(body, (px, ey, pz), (0.014, 0.015, 0.008), "pupils", "head", u_segs=8, v_segs=4, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (px - 0.004, ey + 0.006, pz + 0.006), (0.005, 0.006, 0.0035), "eye-shine", "head", u_segs=6, v_segs=3, rot_xyz=(0.0, yaw, 0.0))
        # Smoky dusk-blue lid & fierce winged lash (`eyelids`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.024, ey + 0.014, ez + 0.014),
                (ex, ey + 0.022, ez + 0.016),
                (ex + sx * 0.026, ey + 0.018, ez + 0.008),
                (ex + sx * 0.042, ey + 0.028, ez - 0.004),
            ],
            [0.005, 0.007, 0.007, 0.003],
            "eyelids",
            "head",
            sides=4,
        )
        # Confident arched diva brows (`brows`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.018, ey + 0.032, ez + 0.014),
                (ex + sx * 0.006, ey + 0.042, ez + 0.008),
                (ex + sx * 0.030, ey + 0.034, ez - 0.006),
            ],
            [0.0045, 0.006, 0.0035],
            "brows",
            "head",
            sides=4,
        )


def spiky_rockstar_mane(body: Body) -> None:
    """Lush, sculpted Tina Turner 1980s teased rockstar lion's mane: smooth layered auburn and
    honey-gold sweeping curls and feathered crown waves (matching the sculpted mane quality of
    the existing cast) rising up to HEIGHT = 1.56 m."""
    # Smooth voluminous teased hair core hugging crown, temples & nape
    add_ellipsoid(body, (0.004, 1.396, -0.018), (0.146, 0.114, 0.134), "hair-base", "head", u_segs=14, v_segs=7, smooth=True)
    add_ellipsoid(body, (-0.010, 1.434, 0.006), (0.118, 0.072, 0.108), "hair-gold", "head", u_segs=12, v_segs=6, rot_xyz=(0.0, 0.0, 8.0), smooth=True)
    add_ellipsoid(body, (0.000, 1.298, -0.068), (0.152, 0.110, 0.098), "hair-base", "head", u_segs=12, v_segs=6, smooth=True)

    # Smooth sculpted sweeping 80s teased curls: (start, mid1, mid2, tip, r_base, r_mid, part)
    curls = [
        # Towering teased crown curls reaching HEIGHT = 1.56 m
        ((-0.020, 1.430, 0.015), (-0.010, 1.495, 0.032), (0.025, 1.538, 0.024), (0.052, 1.555, 0.005), 0.044, 0.036, "hair-hi"),
        ((0.045, 1.425, -0.005), (0.088, 1.480, 0.005), (0.120, 1.515, -0.008), (0.135, 1.505, -0.028), 0.042, 0.032, "hair-gold"),
        ((-0.065, 1.422, 0.004), (-0.110, 1.475, 0.016), (-0.140, 1.505, 0.006), (-0.152, 1.492, -0.012), 0.042, 0.032, "hair-gold"),
        ((0.015, 1.438, -0.048), (0.032, 1.502, -0.072), (0.048, 1.535, -0.102), (0.056, 1.520, -0.124), 0.044, 0.034, "hair-base"),
        ((-0.048, 1.435, -0.046), (-0.074, 1.498, -0.068), (-0.092, 1.525, -0.096), (-0.096, 1.508, -0.118), 0.044, 0.034, "hair-base"),
        # Feathered sweeping rock bangs framing forehead
        ((-0.062, 1.402, 0.068), (-0.012, 1.416, 0.112), (0.042, 1.404, 0.116), (0.082, 1.385, 0.096), 0.034, 0.026, "hair-hi"),
        ((0.035, 1.412, 0.068), (0.082, 1.406, 0.098), (0.118, 1.384, 0.088), (0.136, 1.356, 0.066), 0.032, 0.024, "hair-gold"),
        # Full cascading rock-shag side waves curving gracefully outward & down past jaw
        ((0.105, 1.385, 0.022), (0.168, 1.372, 0.032), (0.196, 1.335, 0.018), (0.205, 1.298, -0.006), 0.042, 0.032, "hair-hi"),
        ((-0.105, 1.385, 0.022), (-0.168, 1.374, 0.032), (-0.196, 1.338, 0.018), (-0.205, 1.300, -0.006), 0.042, 0.032, "hair-hi"),
        ((0.112, 1.335, -0.006), (0.172, 1.298, -0.010), (0.192, 1.242, -0.024), (0.184, 1.192, -0.042), 0.044, 0.034, "hair-gold"),
        ((-0.112, 1.335, -0.006), (-0.172, 1.298, -0.010), (-0.192, 1.242, -0.024), (-0.184, 1.192, -0.042), 0.044, 0.034, "hair-gold"),
        ((0.098, 1.275, -0.035), (0.145, 1.225, -0.045), (0.158, 1.168, -0.056), (0.148, 1.125, -0.066), 0.040, 0.030, "hair-base"),
        ((-0.098, 1.275, -0.035), (-0.145, 1.225, -0.045), (-0.158, 1.168, -0.056), (-0.148, 1.125, -0.066), 0.040, 0.030, "hair-base"),
        # Back-of-head layered flowing rock mane
        ((0.000, 1.385, -0.095), (0.000, 1.355, -0.155), (0.000, 1.290, -0.182), (0.000, 1.225, -0.178), 0.052, 0.042, "hair-gold"),
        ((0.072, 1.355, -0.085), (0.112, 1.310, -0.138), (0.128, 1.245, -0.158), (0.118, 1.182, -0.152), 0.046, 0.036, "hair-base"),
        ((-0.072, 1.355, -0.085), (-0.112, 1.310, -0.138), (-0.128, 1.245, -0.158), (-0.118, 1.182, -0.152), 0.046, 0.036, "hair-base"),
        ((0.040, 1.268, -0.095), (0.064, 1.212, -0.138), (0.072, 1.152, -0.148), (0.062, 1.105, -0.138), 0.042, 0.032, "hair-gold"),
        ((-0.040, 1.268, -0.095), (-0.064, 1.212, -0.138), (-0.072, 1.152, -0.148), (-0.062, 1.105, -0.138), 0.042, 0.032, "hair-gold"),
    ]
    for p0, p1, p2, p3, rb, rm, part in curls:
        add_curved_tube(
            body,
            [p0, p1, p2, p3],
            [(rb * 0.9, rb * 0.7), (rm, rm * 0.78), (rm * 0.65, rm * 0.55), (0.007, 0.006)],
            part,
            "head",
            sides=7,
            smooth=True,
        )


def fin_arm(body: Body, side: str, x_sign: int) -> None:
    """Sleek athletic metallic-blue tuna arm with rounded shoulder cap, chunky gold stage cuff
    bracelet, sickle pectoral fin hand, and classic stage microphone in her right hand."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend((0.0, hand_b), (wr.y, fore_b), (el.y, upper_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)
    # Rounded bluefin shoulder deltoid blending smoothly into torso
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.018 * x_sign, 0.004, 0.0))),
        (0.046, 0.044, 0.046),
        "tuna-blue",
        blend((sh.y - 0.03, upper_b), (sh.y + 0.02, "chest"), soft=0.03),
        u_segs=8,
        v_segs=5,
    )
    cuff = el.lerp(wr, 0.78)
    add_curved_tube(
        body,
        [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr)],
        [0.036, 0.031, 0.028, 0.034, 0.025],
        "tuna-mid",
        arm_skin,
        sides=8,
        row_parts={3: "dress-gold"},
    )
    # Sleek sickle bluefin pectoral fin hand
    for df, scale in ((-0.012, 0.85), (0.0, 1.05), (0.012, 0.82)):
        f0 = wr + Vector((df * 0.5 * x_sign, 0.0, 0.004))
        f2 = tip + Vector((df * 1.3 * x_sign, 0.0, 0.008 * scale))
        f1 = f0.lerp(f2, 0.5) + Vector((0.008 * x_sign, 0.0, 0.0))
        add_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.010, 0.016, 0.006],
            thicknesses=[0.006, 0.005, 0.003],
            normal_dir=(x_sign * 0.85, 0.1, 0.5),
            part="tuna-fin",
            skin=hand_b,
            tip_extend=0.010,
            smooth=True,
        )

    # Classic rockstar stage microphone held in her right hand (-X)
    if side == "r":
        grip_c = wr.lerp(tip, 0.45) + Vector((0.0, 0.0, 0.015))
        mic_dir = Vector((0.28, 0.58, 0.76)).normalized()
        m_bot = grip_c - mic_dir * 0.065
        m_top = grip_c + mic_dir * 0.095
        add_curved_tube(body, [tuple(m_bot), tuple(grip_c), tuple(m_top)], [0.010, 0.012, 0.015], "dress-dark", hand_b, sides=8, smooth=True)
        # Gold collar ring
        m_ring = grip_c + mic_dir * 0.092
        add_curved_tube(body, [tuple(m_ring), tuple(m_ring + mic_dir * 0.012)], [0.017, 0.018], "dress-gold", hand_b, sides=8, smooth=True)
        # Metallic silver mesh ball grille
        m_ball = grip_c + mic_dir * 0.125
        add_ellipsoid(body, tuple(m_ball), (0.028, 0.028, 0.028), "tuna-silver", hand_b, u_segs=10, v_segs=6, smooth=True)


def stage_leg_and_heel(body: Body, side: str, x_sign: int) -> None:
    """Long athletic metallic-blue stage legs in fierce crimson stiletto heels resting cleanly on y = 0."""
    hip, knee, ankle, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    leg_skin = blend((ankle.y, foot_b), (knee.y, shin_b), (hip.y, thigh_b), soft=0.05)
    add_curved_tube(
        body,
        [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(ankle)],
        [0.052, 0.044, 0.036, 0.030, 0.023],
        "tuna-mid",
        leg_skin,
        sides=8,
    )

    fx = ankle.x
    # Sleek crimson stiletto heel post touching y = 0
    add_curved_tube(body, [(fx, 0.056, -0.036), (fx, 0.000, -0.044)], [0.012, 0.007], "heels", foot_b, sides=5, smooth=False)
    # Front sole touching y = 0
    sole_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.012)
        for w, z in ((0.026, 0.024), (0.032, 0.075), (0.014, 0.136))
        for sx in (-1, 1)
    ]
    body.hull(sole_pts, "sole", foot_b)
    # Crimson stage pump upper
    pump_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.024, 0.048, -0.044),
            (0.026, 0.026, 0.010),
            (0.032, 0.012, 0.076),
            (0.012, 0.012, 0.138),
            (0.024, 0.082, -0.034),
            (0.026, 0.048, 0.038),
            (0.025, 0.038, 0.086),
            (0.010, 0.024, 0.134),
        )
        for sx in (-1, 1)
    ]
    body.hull(pump_pts, "heels", foot_b)


def crescent_tuna_tail(body: Body) -> None:
    """Signature lunate/crescent bluefin tuna tail fin sweeping proudly behind her gold fringe dress!"""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.60, "tail_2"), (0.67, "tail_1"), (0.72, "hips"), axis=1, soft=0.05)

    # Tapered bluefin caudal peduncle with tiny yellow-gold finlets!
    add_curved_tube(body, [(0.0, 0.725, -0.095), tuple(t0), tuple(t1), tuple(t2)], [0.042, 0.032, 0.022, 0.014], "tuna-blue", tail_skin, sides=7)
    for frac in (0.35, 0.65):
        fp = t0.lerp(t2, frac)
        add_ellipsoid(body, (0.0, fp.y + 0.022, fp.z), (0.007, 0.012, 0.014), "dress-gold", tail_skin, u_segs=5, v_segs=3, smooth=False)

    # Sweeping vertical crescent bluefin caudal lobes!
    for dy, dz in ((0.145, -0.068), (-0.135, -0.058)):
        add_blade(
            body,
            [tuple(t2), tuple(t2 + Vector((0.0, dy * 0.55, dz * 0.45))), tuple(t2 + Vector((0.0, dy, dz)))],
            widths=[0.014, 0.032, 0.010],
            thicknesses=[0.010, 0.008, 0.004],
            normal_dir=(1.0, 0.0, 0.0),
            part="tuna-fin",
            skin=tail_skin,
            tip_extend=0.018,
        )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("tuna-turner", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("tuna-turner-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.95, knee=0.95, waddle=2.8, head=(-6, 6, 4))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="pub",
            clips=("idle", "talk", "walk", "sit"),
        )


main()
