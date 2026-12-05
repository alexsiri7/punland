"""Pike Turner, sharp, lean northern pike soul-funk bandmate of Tuna Turner: an olive-green
and marsh-gold freshwater pike with an unmistakable long duck-billed snout, sly narrowed eyes
and cheeky toothed grin, swept-back glossy dark 70s soul pompadour hair with sideburns, a
flashy plum-violet wide-lapel stage suit over an unbuttoned amber-gold silk shirt and chunky
gold medallion, flared bell-bottoms over chunky charcoal platform boots, pectoral fin hands,
and a mottled olive-amber forked pike tail. About 1.64 m tall.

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
    "pike-spot": "#8F9A62",     # mottled marsh-gold pike cheek & flank spots
    "pike-jaw": "#D9CDB4",      # STYLE.md Flyer paper: pale cream lower jaw & chin
    "pike-fin": "#8A5A34",      # warm amber-rust spotted pike fins & tail
    "pike-fin-dark": "#5A332D", # STYLE.md Brick shade: fin rays & mottling
    "hair": "#22242C",          # slick swept-back 70s soul hair & sideburns
    "hair-sheen": "#3A3C46",    # STYLE.md Slot edge: hair wave highlight
    "suit": "#5C4968",          # deep plum-violet 70s stage suit
    "suit-lapel": "#8A7FA8",    # STYLE.md Poster violet: wide satin peak lapels & cuffs
    "shirt": "#E8B566",         # STYLE.md Window glow: unbuttoned amber-gold silk stage shirt
    "gold": "#E3C58A",          # STYLE.md Sign gold: chunky medallion chain & belt buckle
    "amber": "#C99A54",         # STYLE.md Lamp amber: belt strap & boot buckle
    "boots": "#26272E",         # STYLE.md Slot: chunky 70s platform stage boots
    "sole": "#1C1D22",          # STYLE.md UI ground: platform sole
    "teeth": "#F4EFE6",         # crisp ivory pike grin teeth hints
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
        (0.184, 1.155, -0.002), # sharp 70s suit shoulder
        (0.242, 0.945, -0.006), # elbow
        (0.244, 0.752, 0.036),  # flared satin cuff wrist
        (0.236, 0.638, 0.062),  # spotted pike fin fingertip
    ),
    leg=(
        (0.078, 0.740, -0.004), # hip
        (0.080, 0.425, 0.014),  # knee
        (0.082, 0.095, -0.006), # ankle
        (0.082, 0.025, 0.145),  # platform boot toe
    ),
    back=(0.0, 1.040, -0.145),
    tail=tuple(TAIL),
    hand=(0.222, 0.685, 0.036),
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
    """Tailored 70s plum-violet stage suit with crisp satin peak lapels, neat open amber-gold
    silk shirt collar, chunky gold medallion chain, pocket square, jacket buttons, and belt."""
    profile = [
        (0.665, 0.148, 0.098, -0.100),  # jacket coattail hem
        (0.745, 0.146, 0.102, -0.102),  # hips
        (0.840, 0.128, 0.095, -0.092),  # tailored waist
        (0.940, 0.148, 0.108, -0.098),  # chest
        (1.060, 0.178, 0.120, -0.106),  # broad 70s shoulders
        (1.155, 0.192, 0.118, -0.104),  # sharp shoulder line
        (1.220, 0.112, 0.080, -0.076),  # neckline
    ]
    segs = 18
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in profile
    ]
    add_loft(body, rings, "suit", TORSO_SKIN, smooth=True)

    # Crisp unbuttoned amber-gold silk 70s shirt V-front tucked neatly inside the jacket
    body.hull(
        [
            (0.0, 0.952, 0.114),
            (0.056, 1.158, 0.116),
            (-0.056, 1.158, 0.116),
            (0.058, 1.222, 0.086),
            (-0.058, 1.222, 0.086),
            (0.0, 1.080, 0.122),
            (0.0, 1.080, 0.092),
        ],
        "shirt",
        TORSO_SKIN,
    )

    # Crisp tailored lapels & sleek pointed 70s shirt collar resting cleanly over jacket
    for sx in (1, -1):
        # Dramatic wide poster-violet satin peak lapels sitting cleanly proud of chest
        body.hull(
            [
                (sx * 0.008, 0.942, 0.116),
                (sx * 0.062, 1.160, 0.121),
                (sx * 0.128, 1.095, 0.124),
                (sx * 0.074, 0.972, 0.122),
                (sx * 0.008, 0.942, 0.100),
                (sx * 0.116, 1.092, 0.106),
            ],
            "suit-lapel",
            "chest",
        )
        # Clean pointed amber-gold shirt collar tips framing neck cleanly above the lapels
        body.hull(
            [
                (sx * 0.044, 1.222, 0.086),
                (sx * 0.082, 1.202, 0.096),
                (sx * 0.092, 1.150, 0.122),
                (sx * 0.052, 1.168, 0.122),
                (sx * 0.044, 1.216, 0.074),
                (sx * 0.084, 1.150, 0.108),
            ],
            "shirt",
            blend((1.12, "chest"), (1.22, "neck"), soft=0.04),
        )

    # Crisp gold pocket square peeking from left breast pocket
    body.hull(
        [
            (0.072, 1.010, 0.112),
            (0.118, 1.012, 0.106),
            (0.104, 1.044, 0.114),
            (0.084, 1.036, 0.118),
            (0.072, 1.010, 0.102),
            (0.118, 1.012, 0.096),
        ],
        "shirt",
        "chest",
    )

    # Front suit jacket buttons (matching shop-owner/song-master micro-detailing)
    for by, bz in ((0.918, 0.112), (0.780, 0.108)):
        add_ellipsoid(body, (0.0, by, bz), (0.011, 0.011, 0.006), "gold", rigid_skin_at(TORSO_SKIN, (0.0, by, bz)), u_segs=8, v_segs=4, smooth=True)

    # Chunky 70s gold medallion chain gleaming on his unbuttoned chest
    add_curved_tube(
        body,
        [(-0.044, 1.215, 0.090), (-0.028, 1.135, 0.126), (0.0, 1.066, 0.132), (0.028, 1.135, 0.126), (0.044, 1.215, 0.090)],
        [0.005] * 5,
        "gold",
        TORSO_SKIN,
        sides=5,
        smooth=True,
    )
    add_ellipsoid(body, (0.0, 1.055, 0.134), (0.025, 0.025, 0.008), "gold", rigid_skin_at(TORSO_SKIN, (0.0, 1.055, 0.134)), u_segs=10, v_segs=4, smooth=True)

    # Tailored amber belt with crisp rectangular gold buckle frame
    belt_pts = [(0.136 * math.cos(a), 0.842, 0.102 * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    add_curved_tube(body, belt_pts + [belt_pts[0]], [0.014] * 19, "amber", TORSO_SKIN, sides=6, cap_start=False, cap_end=False, smooth=True)
    b_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.842, 0.110))
    for bx in (-0.022, 0.022):
        add_curved_tube(body, [(bx, 0.822, 0.110), (bx, 0.862, 0.110)], [0.006, 0.006], "gold", b_skin, sides=4, smooth=False)
    for by in (0.822, 0.862):
        add_curved_tube(body, [(-0.022, by, 0.110), (0.022, by, 0.110)], [0.006, 0.006], "gold", b_skin, sides=4, smooth=False)


def pike_head_and_snout(body: Body) -> None:
    """Unmistakable lean, angular northern pike head with long protruding duck-billed snout,
    mottled marsh-gold spots, sly golden eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`),
    and cheeky toothed grin (`mouth`)."""
    head_skin = blend((1.19, "chest"), (1.25, "neck"), (1.31, "head"), soft=0.04)

    # Cranium + neck
    profile = [
        (1.205, 0.072, 0.072, -0.068, 0.010),
        (1.265, 0.084, 0.096, -0.078, 0.014),
        (1.320, 0.096, 0.118, -0.090, 0.016),
        (1.375, 0.098, 0.122, -0.095, 0.014),
        (1.425, 0.088, 0.108, -0.090, 0.008),
        (1.462, 0.062, 0.078, -0.068, 0.002),
    ]
    segs = 12
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in profile
    ]
    add_loft(body, rings, "pike-olive", head_skin, smooth=True)

    # Iconic LONG, FLAT, DUCK-BILLED NORTHERN PIKE SNOUT protruding forward to z = 0.255!
    upper_snout = [
        # (z, hw, y_top, y_bot)
        (0.105, 0.074, 1.372, 1.326),
        (0.165, 0.062, 1.366, 1.328),
        (0.220, 0.048, 1.356, 1.330),
        (0.252, 0.028, 1.344, 1.332),
    ]
    u_rings = [
        [(0.0, yt, z), (hw, (yt + yb) * 0.52, z), (0.0, yb, z), (-hw, (yt + yb) * 0.52, z)]
        for z, hw, yt, yb in upper_snout
    ]
    add_loft(body, u_rings, "pike-olive", "head", smooth=False, pole_end=(0.0, 1.338, 0.262))

    # Pale cream lower pike jaw
    lower_jaw = [
        (0.102, 0.066, 1.326, 1.294),
        (0.162, 0.056, 1.326, 1.300),
        (0.218, 0.042, 1.328, 1.308),
        (0.248, 0.024, 1.330, 1.318),
    ]
    l_rings = [
        [(0.0, yt, z), (hw, (yt + yb) * 0.5, z), (0.0, yb, z), (-hw, (yt + yb) * 0.5, z)]
        for z, hw, yt, yb in lower_jaw
    ]
    add_loft(body, l_rings, "pike-jaw", "head", smooth=False, pole_end=(0.0, 1.324, 0.256))

    # Long sly pike mouth line (`mouth`) + subtle ivory canine teeth glints along the jaw!
    add_curved_tube(
        body,
        [(-0.068, 1.326, 0.118), (-0.056, 1.327, 0.185), (0.0, 1.330, 0.256), (0.056, 1.327, 0.185), (0.068, 1.326, 0.118)],
        [0.0045] * 5,
        "mouth",
        "head",
        sides=4,
    )
    for sx in (1, -1):
        for tz, tx in ((0.165, 0.055), (0.205, 0.044)):
            body.hull(
                [
                    (sx * tx, 1.330, tz - 0.006),
                    (sx * tx, 1.330, tz + 0.006),
                    (sx * (tx + 0.006), 1.330, tz),
                    (sx * (tx + 0.002), 1.316, tz),
                ],
                "teeth",
                "head",
            )
        # Mottled marsh-gold northern pike cheek spots
        for sy, sz in ((1.355, 0.058), (1.320, 0.042), (1.368, 0.015)):
            add_ellipsoid(body, (sx * 0.090, sy, sz), (0.012, 0.011, 0.016), "pike-spot", "head", u_segs=6, v_segs=3)

    # Sly narrowed golden-amber pike eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.068, 1.392, 0.105
        yaw = sx * 32.0
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.024, 0.015), "eyes", "head", u_segs=9, v_segs=5, rot_xyz=(0.0, yaw, 0.0))
        px, pz = ex + sx * 0.006, ez + 0.012
        add_ellipsoid(body, (px, ey - 0.001, pz), (0.013, 0.014, 0.008), "pupils", "head", u_segs=7, v_segs=4, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (px - 0.004, ey + 0.005, pz + 0.006), (0.005, 0.005, 0.003), "eye-shine", "head", u_segs=5, v_segs=3, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.002, ey + 0.013, ez + 0.005), (0.030, 0.014, 0.016), "eyelids", "head", u_segs=8, v_segs=4, rot_xyz=(8.0, yaw, sx * -12.0))
        add_curved_tube(
            body,
            [
                (ex - sx * 0.018, ey + 0.028, ez + 0.014),
                (ex + sx * 0.006, ey + 0.034, ez + 0.006),
                (ex + sx * 0.028, ey + 0.024, ez - 0.008),
            ],
            [0.005, 0.0065, 0.004],
            "brows",
            "head",
            sides=4,
        )


def soul_pompadour(body: Body) -> None:
    """Sleek, sculpted swept-back 70s soul-funk dark pompadour hugging the pike crown cleanly
    with glossy highlight wave, nape ducktail, and sharp sideburns reaching HEIGHT = 1.64 m."""
    # Fitted smooth crown cap hugging temples and nape
    add_ellipsoid(body, (0.0, 1.448, -0.026), (0.102, 0.068, 0.114), "hair", "head", u_segs=14, v_segs=7, smooth=True)
    # Sculpted sweeping pompadour roll arching cleanly from forehead back over crown
    add_curved_tube(
        body,
        [
            (0.0, 1.442, 0.104),
            (0.0, 1.522, 0.088),
            (0.0, 1.585, 0.025),
            (0.0, 1.565, -0.055),
            (0.0, 1.468, -0.114),
            (0.0, 1.355, -0.102),
        ],
        [
            (0.058, 0.034),
            (0.088, 0.054),
            (0.104, 0.062),
            (0.096, 0.056),
            (0.082, 0.044),
            (0.056, 0.026),
        ],
        "hair",
        "head",
        sides=12,
        smooth=True,
    )
    # Side-swept temple wings blending pompadour into the sides
    for sx in (1, -1):
        add_curved_tube(
            body,
            [
                (sx * 0.072, 1.462, 0.072),
                (sx * 0.104, 1.472, 0.008),
                (sx * 0.094, 1.438, -0.075),
                (sx * 0.058, 1.372, -0.102),
            ],
            [0.028, 0.034, 0.030, 0.018],
            "hair",
            "head",
            sides=8,
            smooth=True,
        )
        # Sharp sculpted 70s sideburns
        add_curved_tube(
            body,
            [(sx * 0.090, 1.442, 0.024), (sx * 0.098, 1.380, 0.034), (sx * 0.094, 1.320, 0.036)],
            [(0.016, 0.009), (0.018, 0.009), (0.010, 0.006)],
            "hair",
            "head",
            sides=6,
            smooth=True,
        )
    # Glossy swept-back sheen crest wave along the pompadour peak
    add_curved_tube(
        body,
        [(0.016, 1.525, 0.090), (0.018, 1.612, 0.024), (0.012, 1.592, -0.058), (0.0, 1.515, -0.106)],
        [(0.032, 0.016), (0.042, 0.020), (0.034, 0.016), (0.016, 0.010)],
        "hair-sheen",
        "head",
        sides=8,
        smooth=True,
    )


def suit_arm_and_pike_fin(body: Body, side: str, x_sign: int) -> None:
    """Plum-violet 70s suit sleeve with flared satin cuff and warm amber-spotted pike pectoral fin."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend((0.0, hand_b), (wr.y, fore_b), (el.y, upper_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.014 * x_sign, 0.004, 0.0))),
        (0.052, 0.050, 0.052),
        "suit",
        blend((sh.y - 0.04, upper_b), (sh.y + 0.02, "chest"), soft=0.03),
        u_segs=8,
        v_segs=4,
    )
    cuff = el.lerp(wr, 0.80)
    add_curved_tube(
        body,
        [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr)],
        [0.046, 0.040, 0.038, 0.044, 0.052],
        "suit",
        arm_skin,
        sides=8,
        row_parts={3: "suit-lapel"},
    )
    for df, scale in ((-0.015, 0.86), (0.0, 1.05), (0.015, 0.84)):
        f0 = wr + Vector((df * 0.4 * x_sign, 0.0, 0.004))
        f2 = tip + Vector((df * 1.3 * x_sign, 0.0, 0.008 * scale))
        f1 = f0.lerp(f2, 0.5) + Vector((0.008 * x_sign, 0.0, 0.0))
        add_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.012, 0.017, 0.007],
            thicknesses=[0.006, 0.005, 0.003],
            normal_dir=(x_sign * 0.85, 0.1, 0.5),
            part="pike-fin" if df == 0.0 else "pike-fin-dark",
            skin=hand_b,
            tip_extend=0.008,
        )


def flared_trouser_and_platform(body: Body, side: str, x_sign: int) -> None:
    """Flared plum-violet 70s bell-bottoms over chunky charcoal platform stage boots on y = 0."""
    hip, knee, ankle, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    leg_skin = blend((0.0, foot_b), (ankle.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.055)
    hem = Vector((ankle.x, 0.095, ankle.z + 0.006))
    add_curved_tube(
        body,
        [tuple(hip + Vector((0.0, 0.03, 0.0))), tuple(hip.lerp(knee, 0.45)), tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(hem)],
        [(0.068, 0.072), (0.058, 0.062), (0.050, 0.054), (0.064, 0.068), (0.082, 0.086)],
        "suit",
        leg_skin,
        sides=8,
    )

    fx = ankle.x
    # Chunky 70s platform sole resting flat on y = 0 (thickness 0.034 m!)
    sole_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.034)
        for w, z in ((0.038, -0.058), (0.044, 0.010), (0.046, 0.088), (0.030, 0.148))
        for sx in (-1, 1)
    ]
    body.hull(sole_pts, "sole", foot_b)
    # Platform boot upper
    upper_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.036, 0.034, -0.056),
            (0.042, 0.034, 0.012),
            (0.044, 0.034, 0.088),
            (0.026, 0.034, 0.150),
            (0.032, 0.098, -0.044),
            (0.036, 0.098, 0.018),
            (0.034, 0.068, 0.088),
            (0.020, 0.050, 0.146),
        )
        for sx in (-1, 1)
    ]
    body.hull(upper_pts, "boots", foot_b)
    add_ellipsoid(body, (fx + x_sign * 0.034, 0.068, 0.042), (0.008, 0.012, 0.016), "gold", foot_b, u_segs=6, v_segs=3, smooth=False)


def pike_tail(body: Body) -> None:
    """Mottled olive-and-amber forked northern pike tail emerging from behind his jacket coattails."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.56, "tail_2"), (0.65, "tail_1"), (0.72, "hips"), axis=1, soft=0.05)

    add_curved_tube(body, [(0.0, 0.725, -0.095), tuple(t0), tuple(t1), tuple(t2)], [0.042, 0.032, 0.024, 0.016], "pike-olive", tail_skin, sides=7)
    # Rounded forked pike caudal lobes in warm rust-amber
    for dy, dz in ((0.098, -0.082), (-0.092, -0.075)):
        add_blade(
            body,
            [tuple(t2), tuple(t2 + Vector((0.0, dy * 0.55, dz * 0.55))), tuple(t2 + Vector((0.0, dy, dz)))],
            widths=[0.018, 0.038, 0.016],
            thicknesses=[0.010, 0.008, 0.004],
            normal_dir=(1.0, 0.0, 0.0),
            part="pike-fin",
            skin=tail_skin,
            tip_extend=0.014,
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
