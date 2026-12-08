"""Tuna Turner, Queen of Rock 'n' Sole: a fierce, glamorous bluefin tuna rockstar diva with
an angular sculpted bluefin snout and gill plates, towering feathered spiky auburn-gold 80s
rock hair blades, expressive smoky singing eyes and refined crimson lips, a shimmering tiered
gold-and-amber fringed mini-dress with faceted tassels, gold cuff bracelets, webbed pectoral
fin hands gripping a stage microphone, sculpted athletic stage legs in strappy crimson stiletto
heels, and a sweeping crescent bluefin tail fin with gold finlets. About 1.56 m tall.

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


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def mini_dress_skin(p: Vector) -> dict[str, float]:
    """Fringed mini-dress skinning: upper bodice follows spine/chest, while the lower skirt &
    fringe tiers below hip level drape smoothly over the thighs on the front/sides so sitting
    (`sit`) and walking (`walk`) have zero leg poke-through."""
    if p.y >= 0.785:
        return TORSO_SKIN(p)
    front = smoothstep(-0.03, 0.04, p.z)
    leg_t = smoothstep(0.785, 0.600, p.y) * (0.14 + 0.84 * front)
    side_l = smoothstep(-0.075, 0.075, p.x)
    side_r = 1.0 - side_l
    w: dict[str, float] = {"hips": max(0.02, 1.0 - leg_t)}
    if side_l > 1e-4:
        w["thigh_l"] = leg_t * side_l
    if side_r > 1e-4:
        w["thigh_r"] = leg_t * side_r
    return w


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
    tip_extend: float = 0.012,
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
    """Tailored shimmering gold-and-amber fringed rockstar mini-dress with crisp faceted
    fringe tassels over sleek bluefin shoulders, belted waist & gold choker."""
    neck_profile = [
        (1.060, 0.142, 0.096, -0.094),
        (1.135, 0.130, 0.090, -0.088),
        (1.195, 0.076, 0.068, -0.066),
    ]
    segs = 18
    n_rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in neck_profile
    ]
    add_loft(body, n_rings, "tuna-blue", blend((1.05, "chest"), (1.18, "neck"), soft=0.04), smooth=True)

    # Smooth hourglass stage mini-dress (y = 0.565..1.085) with open bottom & hip pelvis cap!
    dress_profile = [
        (0.565, 0.174, 0.136, -0.136),  # flared mini-dress hem
        (0.640, 0.164, 0.128, -0.128),  # lower hip flex ring
        (0.735, 0.154, 0.118, -0.118),  # hip curve
        (0.845, 0.116, 0.092, -0.092),  # cinched rockstar waist
        (0.955, 0.148, 0.118, -0.102),  # sculpted bodice bust
        (1.045, 0.154, 0.110, -0.100),  # sweetheart bodice top
        (1.085, 0.142, 0.096, -0.094),  # upper neckline trim
    ]
    d_rings: list[list[Point]] = []
    for y, hw, fz, bz in dress_profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            y_mod = y - (0.024 * max(0.0, sa) ** 2 if y > 1.03 else 0.0)
            z = fz * sa if sa >= 0 else -bz * sa
            ring.append((hw * ca, y_mod, z))
        d_rings.append(ring)
    add_loft(
        body,
        d_rings,
        "dress",
        mini_dress_skin,
        cap_start=False,
        smooth=True,
        row_parts={0: "dress-gold", 1: "dress", 2: "dress-gold", 4: "dress-dark", 5: "dress-gold"},
    )
    # Pelvis plug inside hips so hollow skirt never gaps from below
    add_ellipsoid(body, (0.0, 0.725, -0.004), (0.134, 0.056, 0.100), "dress-dark", "hips", u_segs=12, v_segs=5)

    # Flush contoured flat gold bodice shoulder straps hugging her collarbone
    for sx in (-1, 1):
        add_blade(
            body,
            [
                (sx * 0.088, 1.058, 0.095),
                (sx * 0.114, 1.132, 0.028),
                (sx * 0.108, 1.124, -0.054),
                (sx * 0.084, 1.048, -0.094),
            ],
            [0.011, 0.012, 0.012, 0.010],
            [0.005, 0.005, 0.005, 0.005],
            (sx * 0.3, 0.9, 0.2),
            "dress-gold",
            blend((1.02, "chest"), (1.16, "neck"), soft=0.04),
            tip_extend=0.004,
            smooth=False,
        )

    # Crisp angular flat-faceted tiered gold fringe tassels hugging the skirt (and moving with sit!)
    for tier_y, rx, rz, length, part in (
        (0.618, 0.172, 0.134, 0.080, "dress-gold"),
        (0.735, 0.158, 0.122, 0.072, "dress"),
    ):
        n_tassels = 16
        for k in range(n_tassels):
            a = 2 * math.pi * k / n_tassels + (0.20 if tier_y > 0.7 else 0.0)
            ca, sa = math.cos(a), math.sin(a)
            p0 = (rx * ca, tier_y, rz * sa)
            p1 = (rx * 1.05 * ca, tier_y - length * 0.55, rz * 1.05 * sa)
            p2 = (rx * 1.09 * ca, tier_y - length, rz * 1.09 * sa)
            add_blade(
                body,
                [p0, p1, p2],
                [0.014, 0.012, 0.004],
                [0.005, 0.004, 0.002],
                (ca, 0.0, sa),
                part,
                rigid_skin_at(mini_dress_skin, p0),
                tip_extend=0.010,
                smooth=False,
            )

    # Tailored dark rockstar waist belt with crisp gold buckle & prong
    belt_pts = [(0.122 * math.cos(a), 0.845, 0.098 * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    add_curved_tube(body, belt_pts + [belt_pts[0]], [(0.008, 0.015)] * 19, "dress-dark", TORSO_SKIN, sides=6, cap_start=False, cap_end=False, smooth=False)
    b_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.845, 0.106))
    for bx in (-0.021, 0.021):
        add_curved_tube(body, [(bx, 0.824, 0.106), (bx, 0.866, 0.106)], [0.006, 0.006], "dress-gold", b_skin, sides=4, smooth=False)
    for by in (0.824, 0.866):
        add_curved_tube(body, [(-0.021, by, 0.106), (0.021, by, 0.106)], [0.006, 0.006], "dress-gold", b_skin, sides=4, smooth=False)
    # Chunky gold necklace choker
    choker_pts = [(0.082 * math.cos(a), 1.192, 0.072 * math.sin(a) + 0.008) for a in (2 * math.pi * i / 16 for i in range(16))]
    add_curved_tube(body, choker_pts + [choker_pts[0]], [0.0095] * 17, "dress-gold", "neck", sides=6, cap_start=False, cap_end=False, smooth=False)


def tuna_head_and_face(body: Body) -> None:
    """Sleek streamlined angular bluefin tuna head with crisp dorsal snout ridge, sculpted
    metallic-silver gill-cover plates (`operculum`), fierce smoky-lidded diva eyes (`eyes`,
    `pupils`, `eye-shine`, `eyelids`, `brows`), and refined crimson singing lips (`mouth`)."""
    head_skin = blend((1.16, "chest"), (1.21, "neck"), (1.26, "head"), soft=0.035)
    # Streamlined tapered bluefin snout & angular cheekbones!
    profile = [
        (1.180, 0.074, 0.072, -0.068, 0.010),
        (1.225, 0.086, 0.108, -0.078, 0.016),
        (1.268, 0.102, 0.172, -0.088, 0.024),  # sleek pointed bluefin tuna snout!
        (1.312, 0.104, 0.152, -0.092, 0.020),  # angular eye & cheek plane
        (1.356, 0.094, 0.118, -0.088, 0.014),  # brow under feathered mane
        (1.392, 0.068, 0.084, -0.068, 0.006),  # crown inside rockstar mane
    ]
    segs = 14
    rings = [
        [
            (rx * math.cos(a) * (0.76 if math.sin(a) > 0.55 else 1.0), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off)
            for a in (2 * math.pi * i / segs for i in range(segs))
        ]
        for y, rx, fz, bz, z_off in profile
    ]
    add_loft(body, rings, "tuna-blue", head_skin, smooth=True, row_parts={0: "tuna-mid", 1: "tuna-silver"})

    # Sculpted silver-blue gill-cover plates (operculum) framing both tuna cheeks!
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.094, 1.304, 0.056),
                (sx * 0.110, 1.280, 0.016),
                (sx * 0.100, 1.230, -0.014),
                (sx * 0.082, 1.222, 0.044),
                (sx * 0.080, 1.284, 0.012),
                (sx * 0.076, 1.232, -0.012),
            ],
            "tuna-silver",
            head_skin,
        )
        add_curved_tube(
            body,
            [(sx * 0.104, 1.298, 0.002), (sx * 0.106, 1.258, -0.016), (sx * 0.088, 1.220, -0.002)],
            [0.0038, 0.0042, 0.0032],
            "tuna-fin",
            head_skin,
            sides=4,
            smooth=False,
        )

    # Silver lower cheek & chin contour
    add_ellipsoid(body, (0.0, 1.256, 0.118), (0.072, 0.036, 0.072), "tuna-silver", "head", u_segs=8, v_segs=4)

    # Refined glamorous singing crimson lipstick lips hugging the sleek tuna snout (`mouth`)
    add_curved_tube(
        body,
        [(-0.044, 1.266, 0.164), (-0.018, 1.275, 0.194), (0.0, 1.272, 0.200), (0.018, 1.275, 0.194), (0.044, 1.266, 0.164)],
        [0.005, 0.009, 0.008, 0.009, 0.005],
        "mouth",
        "head",
        sides=6,
    )
    add_curved_tube(
        body,
        [(-0.040, 1.257, 0.162), (-0.016, 1.253, 0.190), (0.0, 1.251, 0.196), (0.016, 1.253, 0.190), (0.040, 1.257, 0.162)],
        [0.0045, 0.0085, 0.0095, 0.0085, 0.0045],
        "mouth",
        "head",
        sides=6,
    )

    # Fierce expressive diva eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.064, 1.318, 0.126
        yaw = sx * 28.0
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.026, 0.015), "eyes", "head", u_segs=10, v_segs=5, rot_xyz=(0.0, yaw, 0.0))
        px, pz = ex + sx * 0.005, ez + 0.012
        add_ellipsoid(body, (px, ey, pz), (0.014, 0.015, 0.008), "pupils", "head", u_segs=8, v_segs=4, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (px - 0.004, ey + 0.006, pz + 0.006), (0.005, 0.006, 0.0035), "eye-shine", "head", u_segs=6, v_segs=3, rot_xyz=(0.0, yaw, 0.0))
        add_curved_tube(
            body,
            [
                (ex - sx * 0.024, ey + 0.014, ez + 0.014),
                (ex, ey + 0.022, ez + 0.016),
                (ex + sx * 0.026, ey + 0.018, ez + 0.008),
                (ex + sx * 0.044, ey + 0.030, ez - 0.004),
            ],
            [0.005, 0.0075, 0.007, 0.003],
            "eyelids",
            "head",
            sides=4,
        )
        add_curved_tube(
            body,
            [
                (ex - sx * 0.018, ey + 0.033, ez + 0.014),
                (ex + sx * 0.006, ey + 0.044, ez + 0.008),
                (ex + sx * 0.032, ey + 0.035, ez - 0.006),
            ],
            [0.0045, 0.006, 0.0035],
            "brows",
            "head",
            sides=4,
        )


def spiky_rockstar_mane(body: Body) -> None:
    """Fierce, angular 1980s Tina Turner feathered rockstar lion's mane: sculpted hair volume
    crowned with 20 sharp, layered feathered hair-lock blades fanning dramatically upward and
    outward up to HEIGHT = 1.56 m (NO lumpy sausage tubes!)."""
    # Sculpted layered hair core hugging crown, temples & nape (lush rockstar volume!)
    add_ellipsoid(body, (0.004, 1.394, -0.018), (0.156, 0.112, 0.132), "hair-base", "head", u_segs=14, v_segs=7, smooth=True)
    add_ellipsoid(body, (-0.008, 1.434, 0.006), (0.124, 0.074, 0.108), "hair-gold", "head", u_segs=12, v_segs=6, rot_xyz=(0.0, 0.0, 8.0), smooth=True)
    add_ellipsoid(body, (0.000, 1.298, -0.068), (0.162, 0.110, 0.098), "hair-base", "head", u_segs=12, v_segs=6, smooth=True)

    # Sharp angular feathered hair-lock blades overlapping tightly into a lush wild 80s mane!
    locks = [
        # Towering spiky teased crown spikes reaching HEIGHT = 1.56 m!
        ([(-0.020, 1.425, 0.016), (-0.008, 1.494, 0.032), (0.026, 1.538, 0.022), (0.052, 1.552, 0.002)], [0.032, 0.054, 0.038, 0.012], [0.016, 0.014, 0.010, 0.004], (0.0, 0.3, 1.0), "hair-hi"),
        ([(0.044, 1.420, -0.004), (0.090, 1.480, 0.006), (0.124, 1.516, -0.008), (0.142, 1.504, -0.028)], [0.030, 0.052, 0.036, 0.011], [0.015, 0.013, 0.009, 0.004], (0.3, 0.4, 0.85), "hair-gold"),
        ([(-0.062, 1.418, 0.004), (-0.110, 1.476, 0.016), (-0.142, 1.506, 0.004), (-0.158, 1.492, -0.014)], [0.030, 0.052, 0.036, 0.011], [0.015, 0.013, 0.009, 0.004], (-0.3, 0.4, 0.85), "hair-gold"),
        ([(0.016, 1.432, -0.048), (0.034, 1.502, -0.074), (0.052, 1.536, -0.106), (0.062, 1.518, -0.130)], [0.032, 0.054, 0.038, 0.012], [0.016, 0.014, 0.010, 0.004], (0.2, 0.7, -0.6), "hair-base"),
        ([(-0.046, 1.430, -0.046), (-0.074, 1.498, -0.070), (-0.096, 1.526, -0.100), (-0.104, 1.506, -0.124)], [0.032, 0.054, 0.038, 0.012], [0.016, 0.014, 0.010, 0.004], (-0.2, 0.7, -0.6), "hair-base"),
        # Sweeping feathered rock bangs across forehead
        ([(-0.066, 1.398, 0.068), (-0.010, 1.416, 0.116), (0.046, 1.404, 0.120), (0.092, 1.384, 0.098)], [0.026, 0.044, 0.032, 0.010], [0.014, 0.012, 0.008, 0.004], (0.0, 0.7, 0.7), "hair-hi"),
        ([(0.034, 1.408, 0.068), (0.086, 1.406, 0.100), (0.128, 1.382, 0.088), (0.148, 1.350, 0.064)], [0.024, 0.040, 0.028, 0.009], [0.014, 0.012, 0.008, 0.004], (0.5, 0.6, 0.6), "hair-gold"),
        # Lush cascading feathered 80s rock-shag side wings (overlapping tightly, no spider gaps!)
        ([(0.096, 1.388, 0.022), (0.156, 1.376, 0.028), (0.188, 1.334, 0.012), (0.194, 1.288, -0.010)], [0.036, 0.060, 0.044, 0.014], [0.018, 0.015, 0.010, 0.005], (0.55, 0.45, 0.70), "hair-hi"),
        ([(-0.096, 1.388, 0.022), (-0.156, 1.378, 0.028), (-0.188, 1.336, 0.012), (-0.194, 1.290, -0.010)], [0.036, 0.060, 0.044, 0.014], [0.018, 0.015, 0.010, 0.005], (-0.55, 0.45, 0.70), "hair-hi"),
        ([(0.104, 1.338, -0.006), (0.166, 1.298, -0.012), (0.188, 1.236, -0.028), (0.178, 1.182, -0.048)], [0.038, 0.062, 0.046, 0.014], [0.018, 0.015, 0.010, 0.005], (0.75, 0.25, 0.60), "hair-gold"),
        ([(-0.104, 1.338, -0.006), (-0.166, 1.298, -0.012), (-0.188, 1.236, -0.028), (-0.178, 1.182, -0.048)], [0.038, 0.062, 0.046, 0.014], [0.018, 0.015, 0.010, 0.005], (-0.75, 0.25, 0.60), "hair-gold"),
        ([(0.094, 1.276, -0.035), (0.144, 1.224, -0.046), (0.160, 1.160, -0.058), (0.150, 1.114, -0.068)], [0.032, 0.054, 0.038, 0.012], [0.016, 0.013, 0.009, 0.004], (0.85, 0.2, -0.4), "hair-base"),
        ([(-0.094, 1.276, -0.035), (-0.144, 1.224, -0.046), (-0.160, 1.160, -0.058), (-0.150, 1.114, -0.068)], [0.032, 0.054, 0.038, 0.012], [0.016, 0.013, 0.009, 0.004], (-0.85, 0.2, -0.4), "hair-base"),
        # Back-of-head sweeping layered rock mane blades
        ([(0.000, 1.384, -0.092), (0.000, 1.352, -0.156), (0.000, 1.284, -0.188), (0.000, 1.212, -0.182)], [0.036, 0.064, 0.046, 0.014], [0.018, 0.015, 0.010, 0.005], (0.0, 0.3, -1.0), "hair-gold"),
        ([(0.072, 1.352, -0.084), (0.114, 1.306, -0.140), (0.132, 1.238, -0.162), (0.122, 1.170, -0.156)], [0.032, 0.056, 0.040, 0.012], [0.016, 0.013, 0.009, 0.004], (0.4, 0.3, -0.85), "hair-base"),
        ([(-0.072, 1.352, -0.084), (-0.114, 1.306, -0.140), (-0.132, 1.238, -0.162), (-0.122, 1.170, -0.156)], [0.032, 0.056, 0.040, 0.012], [0.016, 0.013, 0.009, 0.004], (-0.4, 0.3, -0.85), "hair-base"),
        ([(0.042, 1.266, -0.094), (0.066, 1.208, -0.140), (0.076, 1.142, -0.152), (0.066, 1.092, -0.140)], [0.028, 0.048, 0.034, 0.010], [0.014, 0.012, 0.008, 0.004], (0.2, 0.1, -0.95), "hair-gold"),
        ([(-0.042, 1.266, -0.094), (-0.066, 1.208, -0.140), (-0.076, 1.142, -0.152), (-0.066, 1.092, -0.140)], [0.028, 0.048, 0.034, 0.010], [0.014, 0.012, 0.008, 0.004], (-0.2, 0.1, -0.95), "hair-gold"),
    ]
    for spine_pts, ws, ths, n_dir, part in locks:
        add_blade(body, spine_pts, ws, ths, n_dir, part, "head", tip_extend=0.018, smooth=False)


def fin_arm(body: Body, side: str, x_sign: int) -> None:
    """Sleek athletic metallic-blue tuna arm with rounded shoulder cap, chunky gold stage cuff
    bracelet, sculpted webbed sickle pectoral fin hand (with thumb-fin!), and stage microphone
    gripped cleanly in her right hand."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend((0.0, hand_b), (wr.y, fore_b), (el.y, upper_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)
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
        [0.036, 0.031, 0.028, 0.035, 0.026],
        "tuna-mid",
        arm_skin,
        sides=8,
        row_parts={3: "dress-gold"},
    )
    # Sculpted WEBBED sickle bluefin pectoral fin hand (contoured fin palm + thumb-fin + fin-rays!)
    palm_c = wr.lerp(tip, 0.44)
    add_blade(
        body,
        [tuple(wr), tuple(palm_c), tuple(tip + Vector((0.0, 0.010, 0.004)))],
        widths=[0.020, 0.032, 0.020],
        thicknesses=[0.011, 0.008, 0.004],
        normal_dir=(x_sign * 0.85, 0.1, 0.5),
        part="tuna-blue",
        skin=hand_b,
        tip_extend=0.006,
        smooth=False,
    )
    # Distinct forward thumb-fin wrapping around microphone on right hand
    th_tip = palm_c + Vector((-x_sign * 0.018, -0.006, 0.032))
    add_blade(
        body,
        [tuple(wr + Vector((-x_sign * 0.005, -0.004, 0.012))), tuple(th_tip)],
        widths=[0.009, 0.005],
        thicknesses=[0.006, 0.003],
        normal_dir=(x_sign * 0.6, 0.2, 0.75),
        part="tuna-fin",
        skin=hand_b,
        tip_extend=0.006,
        smooth=False,
    )
    for df, z_off, scale in ((-0.013, -0.008, 0.84), (0.0, 0.004, 1.05), (0.013, 0.016, 0.84)):
        f0 = wr + Vector((df * 0.4 * x_sign, 0.0, z_off * 0.4))
        f2 = tip + Vector((df * 1.2 * x_sign, -0.006 * scale, z_off * 1.15))
        f1 = f0.lerp(f2, 0.5) + Vector((0.007 * x_sign, 0.0, 0.0))
        add_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.007, 0.010, 0.004],
            thicknesses=[0.007, 0.006, 0.003],
            normal_dir=(x_sign * 0.85, 0.1, 0.5),
            part="tuna-fin",
            skin=hand_b,
            tip_extend=0.008,
            smooth=False,
        )

    # Classic rockstar stage microphone gripped cleanly in her right hand (-X)
    if side == "r":
        grip_c = palm_c + Vector((0.004, 0.002, 0.018))
        mic_dir = Vector((0.28, 0.58, 0.76)).normalized()
        m_bot = grip_c - mic_dir * 0.068
        m_top = grip_c + mic_dir * 0.098
        add_curved_tube(body, [tuple(m_bot), tuple(grip_c), tuple(m_top)], [0.010, 0.012, 0.016], "dress-dark", hand_b, sides=8, smooth=True)
        m_ring = grip_c + mic_dir * 0.094
        add_curved_tube(body, [tuple(m_ring), tuple(m_ring + mic_dir * 0.014)], [0.018, 0.019], "dress-gold", hand_b, sides=8, smooth=False)
        m_ball = grip_c + mic_dir * 0.128
        add_ellipsoid(body, tuple(m_ball), (0.029, 0.029, 0.029), "tuna-silver", hand_b, u_segs=10, v_segs=6, smooth=True)


def stage_leg_and_heel(body: Body, side: str, x_sign: int) -> None:
    """Sculpted athletic metallic-blue stage legs (thigh -> knee -> calf -> ankle!) in fierce
    strappy crimson stiletto heels resting cleanly on y = 0."""
    hip, knee, ankle, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    leg_skin = blend((0.0, foot_b), (ankle.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)
    calf = knee.lerp(ankle, 0.36) + Vector((0.0, 0.0, -0.010))
    add_curved_tube(
        body,
        [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(calf), tuple(ankle)],
        [0.054, 0.045, 0.034, 0.039, 0.022],
        "tuna-mid",
        leg_skin,
        sides=8,
    )

    fx = ankle.x
    add_curved_tube(body, [(fx, 0.056, -0.036), (fx, 0.000, -0.044)], [0.012, 0.007], "heels", foot_b, sides=5, smooth=False)
    sole_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.012)
        for w, z in ((0.026, 0.024), (0.032, 0.075), (0.014, 0.136))
        for sx in (-1, 1)
    ]
    body.hull(sole_pts, "sole", foot_b)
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
    # Strappy rockstar ankle strap with tiny gold buckle
    strap_pts = [(fx + 0.026 * math.cos(a), 0.086, -0.008 + 0.026 * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
    add_curved_tube(body, strap_pts + [strap_pts[0]], [0.0055] * 13, "heels", foot_b, sides=5, cap_start=False, cap_end=False)
    add_ellipsoid(body, (fx + x_sign * 0.028, 0.086, -0.008), (0.005, 0.007, 0.007), "dress-gold", foot_b, u_segs=6, v_segs=3, smooth=False)


def crescent_tuna_tail(body: Body) -> None:
    """Signature lunate/crescent bluefin tuna tail fin with authentic dorsal & ventral yellow-gold
    tuna finlets sweeping proudly behind her gold fringe dress!"""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.60, "tail_2"), (0.67, "tail_1"), (0.72, "hips"), axis=1, soft=0.05)

    add_curved_tube(body, [(0.0, 0.725, -0.095), tuple(t0), tuple(t1), tuple(t2)], [0.042, 0.032, 0.022, 0.014], "tuna-blue", tail_skin, sides=7)
    # Authentic bluefin tuna yellow-gold dorsal AND ventral finlets!
    for frac in (0.34, 0.66):
        fp = t0.lerp(t2, frac)
        for sign_y in (1, -1):
            add_blade(
                body,
                [(0.0, fp.y + sign_y * 0.014, fp.z), (0.0, fp.y + sign_y * 0.036, fp.z - 0.018)],
                [0.012, 0.004],
                [0.005, 0.002],
                (1.0, 0.0, 0.0),
                "dress-gold",
                tail_skin,
                tip_extend=0.006,
                smooth=False,
            )

    # Sweeping vertical crescent bluefin caudal lobes!
    for dy, dz in ((0.152, -0.072), (-0.142, -0.062)):
        add_blade(
            body,
            [tuple(t2), tuple(t2 + Vector((0.0, dy * 0.55, dz * 0.45))), tuple(t2 + Vector((0.0, dy, dz)))],
            widths=[0.016, 0.036, 0.011],
            thicknesses=[0.010, 0.008, 0.004],
            normal_dir=(1.0, 0.0, 0.0),
            part="tuna-fin",
            skin=tail_skin,
            tip_extend=0.020,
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
