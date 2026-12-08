"""Pike Turner, sharp, lean northern pike soul-funk bandmate of Tuna Turner: an olive-green
and marsh-gold freshwater pike with an unmistakable broad flattened duck-billed snout, sculpted
gill plates, sly golden eyes and cheeky toothed grin, swept-back glossy 70s soul pompadour hair
with highlight waves and sideburns, a flashy tailored plum-violet wide-lapel stage suit over an
unbuttoned amber-gold silk shirt and chunky octagonal gold medallion, hip pocket flaps, gold
cufflinks, creased flared bell-bottoms over chunky stacked-heel platform boots, webbed pectoral
fin hands with fin-rays, and a mottled olive-amber forked pike tail. About 1.64 m tall.

    blender -b --factory-startup --python art/blender/pike-turner.py -- \\
        --out frontend/public/models/characters/pike-turner.glb \\
        [--previews docs/screenshots/blender/pike-turner]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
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
    "pike-olive": "#4D6B4A",    # northern pike marsh-olive head & scales
    "pike-spot": "#8F9A62",     # mottled marsh-gold pike cheek & flank markings
    "pike-jaw": "#D9CDB4",      # STYLE.md Flyer paper: pale cream lower jaw & chin
    "pike-fin": "#8A5A34",      # warm amber-rust spotted pike fins & tail
    "pike-fin-dark": "#5A332D", # STYLE.md Brick shade: fin rays & mottling
    "hair": "#22242C",          # slick swept-back 70s soul hair & sideburns
    "hair-sheen": "#4A4A5E",    # STYLE.md Skyline: readable glossy hair wave highlight
    "suit": "#5C4968",          # deep plum-violet 70s stage suit
    "suit-dark": "#43344E",     # tailored lapel/welt shadow & vent trim
    "suit-lapel": "#8A7FA8",    # STYLE.md Poster violet: wide satin peak lapels & cuffs
    "shirt": "#E8B566",         # STYLE.md Window glow: unbuttoned amber-gold silk stage shirt
    "gold": "#E3C58A",          # STYLE.md Sign gold: chunky medallion, belt buckle & cufflinks
    "amber": "#C99A54",         # STYLE.md Lamp amber: belt strap & boot buckle strap
    "boots": "#26272E",         # STYLE.md Slot: chunky 70s platform stage boots
    "sole": "#1C1D22",          # STYLE.md UI ground: stacked platform sole
    "teeth": "#F4EFE6",         # crisp ivory pike grin teeth
    "eyes": "#E3C58A",          # predatory golden-amber pike eyes
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#3E5E44",       # STYLE.md Leaf: sly heavy-lidded pike eyelids
    "brows": "#2A1C1A",         # STYLE.md Ink: sharp angled brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: long sly pike grin line
}

HEIGHT = 1.64

TAIL = [
    (0.0, 0.720, -0.115),
    (0.0, 0.655, -0.225),
    (0.0, 0.590, -0.330),
]

BIPED = Biped(
    spine=(
        (0.0, 0.740, -0.004),  # hips
        (0.0, 0.905, 0.002),   # spine
        (0.0, 1.080, 0.008),   # chest
        (0.0, 1.230, 0.014),   # neck
        (0.0, 1.310, 0.018),   # head
        (0.0, HEIGHT, 0.012),  # crown (swept-back 70s hair peak)
    ),
    arm=(
        (0.184, 1.155, -0.002),  # sharp 70s suit shoulder
        (0.242, 0.945, -0.006),  # elbow
        (0.244, 0.752, 0.036),   # flared satin cuff wrist
        (0.236, 0.638, 0.062),   # spotted pike fin fingertip
    ),
    leg=(
        (0.078, 0.740, -0.004),  # hip
        (0.080, 0.425, 0.014),   # knee
        (0.082, 0.095, -0.006),  # ankle
        (0.082, 0.025, 0.145),   # platform boot toe
    ),
    back=(0.0, 1.040, -0.145),
    tail=tuple(TAIL),
    hand=(0.222, 0.685, 0.036),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def jacket_skin(p: Vector) -> dict[str, float]:
    """Tailored suit-jacket skinning: upper torso follows spine/chest, while lower coattails
    below hip level drape smoothly over the thighs on the front/sides during `sit` and `walk`."""
    if p.y >= 0.775:
        return TORSO_SKIN(p)
    front = smoothstep(-0.04, 0.05, p.z)
    leg_t = smoothstep(0.775, 0.660, p.y) * (0.22 + 0.68 * front)
    side_l = smoothstep(-0.08, 0.08, p.x)
    side_r = 1.0 - side_l
    w: dict[str, float] = {"hips": max(0.05, 1.0 - leg_t)}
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
    return add_loft(body, rings, part, skin, pole_start=xform(0.0, -ry, 0.0), pole_end=xform(0.0, ry, 0.0), smooth=smooth)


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
    soul_suit_torso(body)
    pike_head_and_snout(body)
    soul_pompadour(body)
    for side, x_sign in SIDES.items():
        suit_arm_and_pike_fin(body, side, x_sign)
        flared_trouser_and_platform(body, side, x_sign)
    pike_tail(body)


def soul_suit_torso(body: Body) -> None:
    """Tailored 70s plum-violet stage suit with crisp satin peak lapels, wide pointed 70s
    amber-gold silk shirt collar, chunky octagonal gold medallion, breast welt + pocket square,
    hip pocket flaps, back center vent, and tailored belt."""
    profile = [
        (0.660, 0.154, 0.102, -0.104),  # flared jacket coattail hem
        (0.730, 0.150, 0.104, -0.104),  # hips
        (0.790, 0.136, 0.098, -0.096),  # lower waist
        (0.845, 0.128, 0.095, -0.092),  # tailored cinched waist
        (0.945, 0.152, 0.110, -0.100),  # chest
        (1.065, 0.184, 0.122, -0.108),  # broad 70s shoulders
        (1.160, 0.196, 0.118, -0.104),  # sharp structured shoulder line
        (1.220, 0.110, 0.080, -0.076),  # neckline
    ]
    segs = 20
    rings = []
    for idx, (y, hw, fz, bz) in enumerate(profile):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Subtle tailored cutaway curve at center front hem
            y_cut = y + (0.024 * max(0.0, sa) ** 3 if idx == 0 else 0.0)
            z = (fz if sa >= 0 else -bz) * sa
            ring.append((hw * ca, y_cut, z))
        rings.append(ring)
    add_loft(body, rings, "suit", jacket_skin, smooth=True)

    # Back jacket seam & center vent detail
    add_curved_tube(
        body,
        [(0.0, 1.155, -0.106), (0.0, 0.855, -0.096), (0.0, 0.672, -0.108)],
        [(0.008, 0.005), (0.009, 0.005), (0.012, 0.005)],
        "suit-dark",
        jacket_skin,
        sides=4,
        smooth=False,
    )

    # Crisp unbuttoned amber-gold silk 70s shirt V-front tucked neatly inside the jacket
    body.hull(
        [
            (0.0, 0.948, 0.116),
            (0.058, 1.162, 0.118),
            (-0.058, 1.162, 0.118),
            (0.060, 1.224, 0.088),
            (-0.060, 1.224, 0.088),
            (0.0, 1.080, 0.124),
            (0.0, 1.080, 0.094),
        ],
        "shirt",
        TORSO_SKIN,
    )
    # Glimpse of olive pike chest/throat inside unbuttoned disco V-neck
    body.hull(
        [
            (0.0, 1.080, 0.126),
            (0.032, 1.224, 0.092),
            (-0.032, 1.224, 0.092),
            (0.0, 1.155, 0.124),
            (0.0, 1.155, 0.100),
        ],
        "pike-olive",
        blend((1.10, "chest"), (1.22, "neck"), soft=0.04),
    )

    # Wide dramatic 70s satin peak lapels + oversized pointed silk collar tips + hip pocket flaps
    for sx in (1, -1):
        # Wide poster-violet satin peak lapels with clean angular peak
        body.hull(
            [
                (sx * 0.008, 0.938, 0.118),
                (sx * 0.060, 1.164, 0.123),
                (sx * 0.142, 1.108, 0.126),
                (sx * 0.112, 1.048, 0.126),
                (sx * 0.072, 0.968, 0.124),
                (sx * 0.008, 0.938, 0.100),
                (sx * 0.124, 1.102, 0.106),
            ],
            "suit-lapel",
            "chest",
        )
        # Dramatic wide pointed 70s disco shirt collar flaring over the jacket shoulders
        body.hull(
            [
                (sx * 0.040, 1.224, 0.088),
                (sx * 0.092, 1.202, 0.096),
                (sx * 0.118, 1.132, 0.126),
                (sx * 0.054, 1.162, 0.125),
                (sx * 0.040, 1.216, 0.074),
                (sx * 0.106, 1.136, 0.112),
            ],
            "shirt",
            blend((1.12, "chest"), (1.22, "neck"), soft=0.04),
        )
        # Tailored angled hip pocket flaps hugging the lower jacket sides
        a1, a2 = math.radians(sx * 24.0), math.radians(sx * 56.0)
        p_skin = rigid_skin_at(jacket_skin, (0.152 * math.sin((a1 + a2) * 0.5), 0.742, 0.106 * math.cos((a1 + a2) * 0.5)))
        body.hull(
            [
                (0.154 * math.sin(a1), 0.758, 0.108 * math.cos(a1)),
                (0.154 * math.sin(a2), 0.746, 0.108 * math.cos(a2)),
                (0.156 * math.sin(a2), 0.722, 0.110 * math.cos(a2)),
                (0.156 * math.sin(a1), 0.734, 0.110 * math.cos(a1)),
                (0.138 * math.sin(a1), 0.754, 0.094 * math.cos(a1)),
                (0.138 * math.sin(a2), 0.742, 0.094 * math.cos(a2)),
            ],
            "suit-lapel",
            p_skin,
        )

    # Breast pocket welt & crisp gold pocket square on left chest (+X)
    add_curved_tube(
        body,
        [(0.068, 1.006, 0.116), (0.124, 1.010, 0.106)],
        [0.006, 0.006],
        "suit-dark",
        "chest",
        sides=4,
        smooth=False,
    )
    body.hull(
        [
            (0.074, 1.010, 0.116),
            (0.120, 1.012, 0.108),
            (0.106, 1.048, 0.116),
            (0.084, 1.040, 0.120),
            (0.074, 1.010, 0.104),
            (0.120, 1.012, 0.098),
        ],
        "shirt",
        "chest",
    )

    # Front suit jacket buttons
    for by, bz in ((0.918, 0.114), (0.780, 0.108)):
        add_ellipsoid(body, (0.0, by, bz), (0.011, 0.011, 0.006), "gold", rigid_skin_at(jacket_skin, (0.0, by, bz)), u_segs=8, v_segs=4, smooth=True)

    # Chunky 70s gold medallion chain & faceted octagonal pendant gleaming on his chest
    add_curved_tube(
        body,
        [(-0.044, 1.216, 0.092), (-0.028, 1.135, 0.130), (0.0, 1.064, 0.136), (0.028, 1.135, 0.130), (0.044, 1.216, 0.092)],
        [0.0055] * 5,
        "gold",
        TORSO_SKIN,
        sides=5,
        smooth=True,
    )
    med_skin = rigid_skin_at(TORSO_SKIN, (0.0, 1.050, 0.138))
    med_r0 = [(0.026 * math.cos(a), 1.050 + 0.026 * math.sin(a), 0.132) for a in (2 * math.pi * i / 8 for i in range(8))]
    med_r1 = [(0.022 * math.cos(a), 1.050 + 0.022 * math.sin(a), 0.142) for a in (2 * math.pi * i / 8 for i in range(8))]
    add_loft(body, [med_r0, med_r1], "gold", med_skin, smooth=False)
    add_ellipsoid(body, (0.0, 1.050, 0.143), (0.011, 0.011, 0.004), "amber", med_skin, u_segs=6, v_segs=3, smooth=False)

    # Tailored amber belt hugging the waist with crisp rectangular gold buckle & prong
    belt_pts = [(0.134 * math.cos(a), 0.844, 0.101 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    add_curved_tube(body, belt_pts + [belt_pts[0]], [(0.008, 0.016)] * 21, "amber", TORSO_SKIN, sides=6, cap_start=False, cap_end=False, smooth=False)
    b_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.844, 0.110))
    for bx in (-0.023, 0.023):
        add_curved_tube(body, [(bx, 0.822, 0.110), (bx, 0.866, 0.110)], [0.006, 0.006], "gold", b_skin, sides=4, smooth=False)
    for by in (0.822, 0.866):
        add_curved_tube(body, [(-0.023, by, 0.110), (0.023, by, 0.110)], [0.006, 0.006], "gold", b_skin, sides=4, smooth=False)
    add_curved_tube(body, [(0.020, 0.844, 0.112), (-0.010, 0.844, 0.114)], [0.0035, 0.003], "gold", b_skin, sides=4, smooth=False)


def pike_head_and_snout(body: Body) -> None:
    """Unmistakable angular northern pike head with broad flattened 8-point duck-billed snout,
    sculpted gill-cover plates (`operculum`), flush mottled marsh-gold markings, sly golden eyes
    (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`), and cheeky toothed grin (`mouth`)."""
    head_skin = blend((1.19, "chest"), (1.25, "neck"), (1.31, "head"), soft=0.04)

    # Lean predatory pike cranium & tapered neck
    profile = [
        (1.202, 0.070, 0.070, -0.068, 0.010),
        (1.262, 0.084, 0.096, -0.078, 0.014),
        (1.320, 0.098, 0.120, -0.090, 0.016),  # wide angular cheek/gill line
        (1.378, 0.098, 0.122, -0.096, 0.014),  # brow plane
        (1.428, 0.088, 0.106, -0.092, 0.008),
        (1.464, 0.062, 0.078, -0.070, 0.002),
    ]
    segs = 14
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in profile
    ]
    add_loft(body, rings, "pike-olive", head_skin, smooth=True)

    # Sculpted angular pike gill-cover plates (operculum) framing both cheeks!
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.094, 1.358, 0.045),
                (sx * 0.106, 1.334, 0.010),
                (sx * 0.102, 1.280, -0.018),
                (sx * 0.086, 1.266, 0.036),
                (sx * 0.080, 1.340, 0.005),
                (sx * 0.076, 1.280, -0.015),
            ],
            "pike-olive",
            head_skin,
        )
        # Subtle dark gill-slit accent groove along trailing edge of operculum
        add_curved_tube(
            body,
            [(sx * 0.100, 1.350, -0.005), (sx * 0.104, 1.308, -0.022), (sx * 0.090, 1.264, -0.006)],
            [0.004, 0.0045, 0.0035],
            "eyelids",
            head_skin,
            sides=4,
            smooth=False,
        )
        # Flush marsh-gold mottled pike flank/cheek dashes (hugging the cheek, NOT warts!)
        for sy, sz, sx_w in ((1.352, 0.064, 0.092), (1.320, 0.044, 0.100), (1.366, 0.018, 0.098)):
            add_ellipsoid(
                body,
                (sx * sx_w, sy, sz),
                (0.005, 0.009, 0.018),
                "pike-spot",
                "head",
                u_segs=6,
                v_segs=3,
                rot_xyz=(0.0, sx * 12.0, 0.0),
            )

    # Iconic BROAD, FLATTENED, CHAMFERED DUCK-BILLED NORTHERN PIKE SNOUT!
    # 8-point flattened octagonal cross-section so it reads broad & duck-billed from the front too!
    upper_snout = [
        # (z, hw, top_w, y_top, y_mid, y_bot)
        (0.098, 0.080, 0.048, 1.374, 1.352, 1.327),
        (0.158, 0.070, 0.042, 1.368, 1.348, 1.329),
        (0.214, 0.056, 0.034, 1.359, 1.344, 1.331),
        (0.252, 0.036, 0.022, 1.348, 1.339, 1.332),
    ]
    u_rings = [
        [
            (tw, yt, z),
            (hw, ym, z),
            (hw * 0.88, yb, z),
            (0.0, yb - 0.002, z),
            (-hw * 0.88, yb, z),
            (-hw, ym, z),
            (-tw, yt, z),
            (0.0, yt + 0.003, z),
        ]
        for z, hw, tw, yt, ym, yb in upper_snout
    ]
    add_loft(body, u_rings, "pike-olive", "head", smooth=False, pole_end=(0.0, 1.339, 0.266))

    # Crisp dark pike nostrils recessed near the snout ridge
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.028, 1.366, 0.184), (0.006, 0.004, 0.009), "eyelids", "head", u_segs=6, v_segs=3)

    # Sculpted pale cream lower pike jaw (broad & tapered, matching duck-bill width!)
    lower_jaw = [
        (0.096, 0.072, 0.042, 1.326, 1.308, 1.290),
        (0.156, 0.064, 0.038, 1.326, 1.312, 1.298),
        (0.212, 0.050, 0.030, 1.328, 1.316, 1.306),
        (0.248, 0.032, 0.018, 1.330, 1.322, 1.316),
    ]
    l_rings = [
        [
            (hw * 0.88, yt, z),
            (hw, ym, z),
            (tw, yb, z),
            (0.0, yb - 0.002, z),
            (-tw, yb, z),
            (-hw, ym, z),
            (-hw * 0.88, yt, z),
            (0.0, yt, z),
        ]
        for z, hw, tw, yt, ym, yb in lower_jaw
    ]
    add_loft(body, l_rings, "pike-jaw", "head", smooth=False, pole_end=(0.0, 1.323, 0.259))

    # Long sly pike grin line (`mouth`) + 6 sharp gleaming ivory pike teeth!
    add_curved_tube(
        body,
        [
            (-0.074, 1.327, 0.114),
            (-0.062, 1.328, 0.184),
            (-0.034, 1.330, 0.246),
            (0.0, 1.331, 0.262),
            (0.034, 1.330, 0.246),
            (0.062, 1.328, 0.184),
            (0.074, 1.327, 0.114),
        ],
        [0.0045] * 7,
        "mouth",
        "head",
        sides=4,
    )
    for sx in (1, -1):
        for tz, tx, drop in ((0.155, 0.062, 0.015), (0.198, 0.052, 0.017), (0.236, 0.035, 0.013)):
            body.hull(
                [
                    (sx * tx, 1.331, tz - 0.006),
                    (sx * tx, 1.331, tz + 0.006),
                    (sx * (tx + 0.007), 1.331, tz),
                    (sx * (tx + 0.003), 1.331 - drop, tz),
                ],
                "teeth",
                "head",
            )

    # Sly narrowed golden-amber pike eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.068, 1.394, 0.106
        yaw = sx * 30.0
        add_ellipsoid(body, (ex, ey, ez), (0.029, 0.024, 0.015), "eyes", "head", u_segs=9, v_segs=5, rot_xyz=(0.0, yaw, 0.0))
        px, pz = ex + sx * 0.006, ez + 0.012
        add_ellipsoid(body, (px, ey - 0.001, pz), (0.013, 0.014, 0.008), "pupils", "head", u_segs=7, v_segs=4, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (px - 0.004, ey + 0.005, pz + 0.006), (0.005, 0.005, 0.003), "eye-shine", "head", u_segs=5, v_segs=3, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.002, ey + 0.013, ez + 0.005), (0.031, 0.014, 0.016), "eyelids", "head", u_segs=8, v_segs=4, rot_xyz=(8.0, yaw, sx * -12.0))
        add_curved_tube(
            body,
            [
                (ex - sx * 0.018, ey + 0.028, ez + 0.015),
                (ex + sx * 0.006, ey + 0.035, ez + 0.006),
                (ex + sx * 0.030, ey + 0.025, ez - 0.008),
            ],
            [0.0055, 0.007, 0.0045],
            "brows",
            "head",
            sides=4,
        )


def soul_pompadour(body: Body) -> None:
    """Dynamic, angular swept-back 70s soul-funk pompadour with bold forward quiff crest,
    clearly readable glossy `hair-sheen` comb-waves, sculpted nape ducktail, and sharp sideburns
    reaching HEIGHT = 1.64 m."""
    # Fitted smooth crown cap hugging temples & nape
    add_ellipsoid(body, (0.0, 1.448, -0.024), (0.102, 0.068, 0.114), "hair", "head", u_segs=14, v_segs=7, smooth=True)
    # Sweeping forward-crested 70s pompadour quiff arching over forehead and sweeping back!
    add_curved_tube(
        body,
        [
            (0.0, 1.448, 0.130),   # bold forward quiff prow!
            (0.0, 1.530, 0.106),   # soaring swept-back front wave
            (0.0, 1.584, 0.026),   # crown peak (reaches ~1.64 m)
            (0.0, 1.558, -0.064),  # back sweep
            (0.0, 1.462, -0.120),  # tapered back wave
            (0.0, 1.348, -0.106),  # crisp 70s ducktail nape
        ],
        [
            (0.072, 0.036),
            (0.104, 0.052),
            (0.114, 0.054),
            (0.104, 0.052),
            (0.082, 0.042),
            (0.048, 0.024),
        ],
        "hair",
        "head",
        sides=12,
        smooth=True,
    )
    # Sculpted side-swept temple wings & sharp 70s sideburns hugging his gill-cheeks
    for sx in (1, -1):
        add_curved_tube(
            body,
            [
                (sx * 0.072, 1.472, 0.088),
                (sx * 0.104, 1.480, 0.014),
                (sx * 0.096, 1.442, -0.074),
                (sx * 0.056, 1.364, -0.106),
            ],
            [(0.026, 0.024), (0.032, 0.028), (0.028, 0.024), (0.016, 0.014)],
            "hair",
            "head",
            sides=8,
            smooth=True,
        )
        # Sharp sculpted 70s sideburns
        add_curved_tube(
            body,
            [(sx * 0.092, 1.444, 0.030), (sx * 0.102, 1.384, 0.042), (sx * 0.098, 1.320, 0.044)],
            [(0.017, 0.009), (0.020, 0.010), (0.010, 0.006)],
            "hair",
            "head",
            sides=6,
            smooth=False,
        )
        # Flush glossy combed side sheen wave hugging the temple sweep
        add_curved_tube(
            body,
            [(sx * 0.072, 1.494, 0.070), (sx * 0.098, 1.498, 0.004), (sx * 0.088, 1.466, -0.064)],
            [(0.012, 0.008), (0.015, 0.010), (0.010, 0.007)],
            "hair-sheen",
            "head",
            sides=6,
            smooth=True,
        )
    # Bold glossy swept-back sheen crest ribbons proud across the pompadour wave so it reads as hair!
    for x_off, w_r in ((-0.028, 0.026), (0.028, 0.024)):
        add_curved_tube(
            body,
            [
                (x_off, 1.480, 0.136),
                (x_off, 1.564, 0.102),
                (x_off * 0.9, 1.616, 0.024),
                (x_off * 0.7, 1.592, -0.062),
                (x_off * 0.4, 1.508, -0.114),
            ],
            [(w_r * 0.80, 0.014), (w_r * 1.05, 0.016), (w_r, 0.016), (w_r * 0.80, 0.014), (w_r * 0.45, 0.010)],
            "hair-sheen",
            "head",
            sides=8,
            smooth=True,
        )


def suit_arm_and_pike_fin(body: Body, side: str, x_sign: int) -> None:
    """Plum-violet 70s suit sleeve with flared satin cuff, gold cufflink, and sculpted webbed
    pectoral fin hand with thumb-ray & darker fin-rays."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend((0.0, hand_b), (wr.y, fore_b), (el.y, upper_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.014 * x_sign, 0.006, 0.0))),
        (0.054, 0.050, 0.054),
        "suit",
        blend((sh.y - 0.04, upper_b), (sh.y + 0.02, "chest"), soft=0.03),
        u_segs=8,
        v_segs=4,
    )
    cuff = el.lerp(wr, 0.78)
    add_curved_tube(
        body,
        [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr)],
        [0.048, 0.041, 0.038, 0.045, 0.054],
        "suit",
        arm_skin,
        sides=8,
        row_parts={3: "suit-lapel"},
    )
    # Crisp gold cufflink on outer cuff
    cl_pos = cuff.lerp(wr, 0.55) + Vector((x_sign * 0.050, 0.0, 0.008))
    add_ellipsoid(body, tuple(cl_pos), (0.007, 0.010, 0.010), "gold", fore_b, u_segs=6, v_segs=3, smooth=False)

    # Sculpted WEBBED pike pectoral fin hand (contoured fin palm + thumb-ray + 4 radiating fin rays!)
    palm_c = wr.lerp(tip, 0.42)
    add_blade(
        body,
        [tuple(wr), tuple(palm_c), tuple(tip + Vector((0.0, 0.010, 0.004)))],
        widths=[0.022, 0.034, 0.024],
        thicknesses=[0.012, 0.009, 0.005],
        normal_dir=(x_sign * 0.85, 0.10, 0.50),
        part="pike-fin",
        skin=hand_b,
        tip_extend=0.006,
        smooth=False,
    )
    # Distinct forward thumb-fin ray
    th_tip = palm_c + Vector((-x_sign * 0.018, -0.010, 0.034))
    add_blade(
        body,
        [tuple(wr + Vector((-x_sign * 0.006, -0.006, 0.014))), tuple(th_tip)],
        widths=[0.010, 0.005],
        thicknesses=[0.006, 0.003],
        normal_dir=(x_sign * 0.7, 0.2, 0.7),
        part="pike-fin-dark",
        skin=hand_b,
        tip_extend=0.006,
        smooth=False,
    )
    # 4 crisp radiating darker pike fin-rays across the webbed palm
    for df, z_off, scale in ((-0.018, -0.012, 0.82), (-0.006, -0.002, 0.98), (0.006, 0.010, 1.05), (0.016, 0.020, 0.88)):
        f0 = wr + Vector((df * 0.35 * x_sign, 0.0, z_off * 0.4))
        f2 = tip + Vector((df * 1.15 * x_sign, -0.008 * scale, z_off * 1.25))
        f1 = f0.lerp(f2, 0.5) + Vector((0.008 * x_sign, 0.0, 0.0))
        add_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.007, 0.009, 0.004],
            thicknesses=[0.007, 0.006, 0.003],
            normal_dir=(x_sign * 0.85, 0.1, 0.5),
            part="pike-fin-dark",
            skin=hand_b,
            tip_extend=0.008,
            smooth=False,
        )


def flared_trouser_and_platform(body: Body, side: str, x_sign: int) -> None:
    """Flared plum-violet 70s bell-bottoms over chunky stacked-heel platform boots on y = 0."""
    hip, knee, ankle, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    leg_skin = blend((0.0, foot_b), (ankle.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.055)
    hem = Vector((ankle.x, 0.095, ankle.z + 0.006))
    add_curved_tube(
        body,
        [tuple(hip + Vector((0.0, 0.03, 0.0))), tuple(hip.lerp(knee, 0.45)), tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(hem)],
        [(0.068, 0.072), (0.058, 0.062), (0.050, 0.054), (0.066, 0.070), (0.086, 0.088)],
        "suit",
        leg_skin,
        sides=8,
    )

    fx = ankle.x
    # Chunky 70s stacked platform heel block + front platform sole resting flush on y = 0!
    heel_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.042)
        for w, z in ((0.038, -0.058), (0.040, 0.002))
        for sx in (-1, 1)
    ]
    body.hull(heel_pts, "sole", foot_b)
    fore_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.032)
        for w, z in ((0.043, 0.028), (0.046, 0.090), (0.030, 0.150))
        for sx in (-1, 1)
    ]
    body.hull(fore_pts, "sole", foot_b)
    arch_pts = [
        (fx + sx * w, y, z)
        for y in (0.018, 0.036)
        for w, z in ((0.036, -0.002), (0.038, 0.034))
        for sx in (-1, 1)
    ]
    body.hull(arch_pts, "sole", foot_b)

    # Platform boot upper
    upper_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.036, 0.038, -0.056),
            (0.042, 0.032, 0.012),
            (0.044, 0.032, 0.090),
            (0.026, 0.032, 0.150),
            (0.032, 0.100, -0.044),
            (0.036, 0.100, 0.020),
            (0.034, 0.068, 0.090),
            (0.019, 0.050, 0.146),
        )
        for sx in (-1, 1)
    ]
    body.hull(upper_pts, "boots", foot_b)
    # Crisp amber boot strap across instep + rectangular gold buckle on outer ankle!
    add_curved_tube(
        body,
        [(fx - 0.036, 0.074, 0.026), (fx, 0.072, 0.050), (fx + 0.036, 0.074, 0.026)],
        [(0.006, 0.009)] * 3,
        "amber",
        foot_b,
        sides=4,
        smooth=False,
    )
    add_ellipsoid(body, (fx + x_sign * 0.038, 0.074, 0.030), (0.006, 0.012, 0.014), "gold", foot_b, u_segs=6, v_segs=3, smooth=False)


def pike_tail(body: Body) -> None:
    """Mottled olive-and-amber forked northern pike tail with dorsal finlet and fin rays."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.56, "tail_2"), (0.65, "tail_1"), (0.72, "hips"), axis=1, soft=0.05)

    add_curved_tube(body, [(0.0, 0.725, -0.095), tuple(t0), tuple(t1), tuple(t2)], [0.042, 0.033, 0.024, 0.016], "pike-olive", tail_skin, sides=7)
    # Characteristic far-back northern pike dorsal finlet near the tail peduncle!
    d_base = t0.lerp(t1, 0.55)
    add_blade(
        body,
        [tuple(d_base + Vector((0.0, 0.020, 0.0))), tuple(d_base + Vector((0.0, 0.062, -0.042))), tuple(d_base + Vector((0.0, 0.052, -0.088)))],
        widths=[0.014, 0.022, 0.008],
        thicknesses=[0.007, 0.005, 0.003],
        normal_dir=(1.0, 0.0, 0.0),
        part="pike-fin",
        skin=tail_skin,
        tip_extend=0.010,
    )
    # Rounded forked pike caudal lobes in warm rust-amber with darker fin rays
    for dy, dz in ((0.104, -0.088), (-0.098, -0.080)):
        add_blade(
            body,
            [tuple(t2), tuple(t2 + Vector((0.0, dy * 0.55, dz * 0.55))), tuple(t2 + Vector((0.0, dy, dz)))],
            widths=[0.020, 0.042, 0.018],
            thicknesses=[0.010, 0.008, 0.004],
            normal_dir=(1.0, 0.0, 0.0),
            part="pike-fin",
            skin=tail_skin,
            tip_extend=0.014,
        )
        add_blade(
            body,
            [tuple(t2), tuple(t2 + Vector((0.0, dy * 0.58, dz * 0.58))), tuple(t2 + Vector((0.0, dy * 0.94, dz * 0.94)))],
            widths=[0.008, 0.014, 0.005],
            thicknesses=[0.012, 0.010, 0.005],
            normal_dir=(1.0, 0.0, 0.0),
            part="pike-fin-dark",
            skin=tail_skin,
            tip_extend=0.010,
        )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("pike-turner", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("pike-turner-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.88, knee=0.90, waddle=1.5, head=(-6, -5, -2))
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
