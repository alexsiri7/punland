"""Bunny Holly (`character/rabbit-librarian`): the Punland Burrow Library's bookish rabbit
librarian, wearing sculpted thick black-rimmed Buddy-Holly horn-rim glasses with brass temple
rivets, a warm oatmeal-brown tweed shawl-collar cardigan with suede elbow patches over a crisp
cream Oxford shirt and crimson bow tie, olive-slate corduroy trousers with turned-up cuffs, and
sculpted dark walnut leather brogues. Tall expressive cupped rabbit ears, jaunty side-parted
1950s hair wave, fluffy cotton tail, angular indie-dusk proportions (`docs/design/STYLE.md`).
About 1.68 m tall (to ear tips).

    blender -b --factory-startup --python art/blender/rabbit-librarian.py -- \\
        --out frontend/public/models/characters/rabbit-librarian.glb \\
        [--previews docs/screenshots/blender/rabbit-librarian]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Euler, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette from docs/design/STYLE.md — indie-dusk base tones (two-step toon ramp adds shade).
COLOURS = {
    "fur": "#B69C84",           # soft warm sandy-taupe rabbit fur
    "fur-light": "#E8DCC8",     # cream muzzle, cheek tufts, inner ears & cotton tail
    "fur-dark": "#7A6250",      # darker rabbit ear tips & nape accent
    "hair": "#46342A",          # neat Buddy-Holly side-parted 1950s hair wave
    "nose": "#C87A78",          # muted dusty-rose bunny nose
    "glasses": "#1C1D22",       # STYLE.md UI ground: signature thick black Buddy-Holly frames
    "brass": "#E3C58A",         # STYLE.md Sign gold: temple rivets, cardigan buttons & pen clip
    "cardigan": "#745D49",      # warm oatmeal-brown tweed cardigan
    "cardigan-trim": "#4A3A2E", # dark shawl collar, button placket, hem rib, cuffs & elbow patches
    "cardigan-fleck": "#8E7358",# tweed patch pockets
    "shirt": "#EDE5D6",         # crisp cream Oxford shirt, cuffs & pocket library card
    "bowtie": "#C8483B",        # STYLE.md Poster red: classic crimson librarian bow tie & bookmark
    "trousers": "#3F4A44",      # muted olive-slate corduroy trousers
    "trouser-cuff": "#4E5B54",  # subtle turned-up corduroy cuff highlight
    "shoes": "#3E2B22",         # dark walnut leather brogues
    "shoe-trim": "#2C1E18",     # brogue laces & toe-cap trim
    "sole": "#221C1A",          # dark leather sole & heel
    "eyes": "#F4EFE6",          # warm off-white sclera (face.ts)
    "pupils": "#1E1A22",        # warm deep ink pupils (face.ts)
    "eye-shine": "#FFE3A0",     # STYLE.md bulb: warm lamplight catchlight (face.ts)
    "eyelids": "#967D68",       # soft warm taupe upper lids (face.ts)
    "brows": "#46342A",         # expressive scholarly librarian brows (face.ts)
    "mouth": "#3A2322",         # gentle warm librarian smile & philtrum (face.ts)
}

HEIGHT = 1.68

BIPED = Biped(
    spine=(
        (0.0, 0.720, -0.008),   # hips
        (0.0, 0.900, 0.000),    # spine
        (0.0, 1.095, 0.010),    # chest (gentle scholarly poise)
        (0.0, 1.225, 0.016),    # neck
        (0.0, 1.295, 0.022),    # head
        (0.0, 1.445, 0.016),    # crown
    ),
    arm=(
        (0.155, 1.155, 0.006),  # cardigan shoulder
        (0.206, 0.950, 0.018),  # elbow (with suede patch)
        (0.198, 0.765, 0.056),  # wrist
        (0.188, 0.680, 0.072),  # paw tip
    ),
    leg=(
        (0.074, 0.705, -0.004), # hip
        (0.078, 0.380, 0.018),  # knee
        (0.080, 0.095, -0.010), # ankle
        (0.080, 0.020, 0.130),  # brogue toe
    ),
    back=(0.0, 1.080, -0.128),
    ears=((0.044, 1.415, -0.004), (0.068, HEIGHT, -0.024)),
    tail=((0.0, 0.725, -0.095), (0.0, 0.755, -0.175)),
    hand=(0.192, 0.722, 0.064),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.060)

# Cozy tailored oatmeal tweed cardigan profile: (y, half_width, front_z, back_z)
CARDIGAN_PROFILE = [
    (0.642, 0.132, 0.100, -0.104),  # tucked lower edge of ribbed hem band
    (0.656, 0.138, 0.106, -0.110),  # ribbed hem band crest
    (0.684, 0.137, 0.106, -0.109),  # top of ribbed hem band
    (0.755, 0.134, 0.106, -0.106),  # hip & patch pocket zone
    (0.845, 0.128, 0.105, -0.101),  # gentle waist taper
    (0.935, 0.130, 0.108, -0.098),  # lower chest
    (1.030, 0.138, 0.112, -0.096),  # mid chest / V-neck base
    (1.115, 0.146, 0.110, -0.092),  # full shoulders
    (1.168, 0.130, 0.098, -0.078),  # softly sloped knitted shoulder yoke
    (1.202, 0.094, 0.082, -0.052),  # shawl collar base
    (1.222, 0.066, 0.066, -0.030),  # clean neckline tucked under shirt collar
]

# Sculpted angular rabbit head profile relative to HEAD_ORIGIN: (dy, rx, front_dz, back_dz)
HEAD_ORIGIN = (0.0, 1.268, 0.020)
HEAD_PROFILE = [
    (0.000, 0.048, 0.048, -0.044),  # throat blending cleanly into neck
    (0.022, 0.078, 0.078, -0.066),  # soft tapered rabbit jaw
    (0.052, 0.098, 0.094, -0.084),  # full friendly lower cheeks
    (0.084, 0.096, 0.094, -0.092),  # eye & temple level
    (0.118, 0.088, 0.086, -0.090),  # scholarly brow & upper temples
    (0.148, 0.074, 0.072, -0.078),  # upper forehead
    (0.172, 0.046, 0.044, -0.050),  # crown cap (y ≈ 1.440)
]


# ---------------------------------------------------------------------------
# Sculpting helpers writing cleanly into lib.build.Body's bmesh
# ---------------------------------------------------------------------------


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
    faces = [f for f in faces if f.is_valid]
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
    flat_rows: set[int] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    face_overrides: list[tuple[bmesh.types.BMFace, str]] = []
    flat_faces: list[bmesh.types.BMFace] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        r_part = row_parts.get(r_idx, part) if row_parts else part
        is_flat = bool(flat_rows and r_idx in flat_rows)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                continue
            faces.append(f)
            if r_part != part:
                face_overrides.append((f, r_part))
            if is_flat:
                flat_faces.append(f)

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        c_part = row_parts.get(-1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                face_overrides.append((f, c_part))

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        c_part = row_parts.get(len(rings) - 1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                face_overrides.append((f, c_part))

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, p_name in face_overrides:
        f.material_index = _ensure_slot(body, p_name)
    for f in flat_faces:
        f.smooth = False
    return faces


def add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = True,
    close_u: bool = False,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        for c in range(u_range):
            cn = (c + 1) % cols
            faces.append(bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c])))
            faces.append(bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn])))
    for c in range(u_range):
        cn = (c + 1) % cols
        rim_faces.append(bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn])))
        rim_faces.append(bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c])))
    if not close_u:
        for r in range(rows - 1):
            rim_faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
            rim_faces.append(bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1])))

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f in rim_faces:
        f.smooth = False
    return all_faces


def add_curved_tube(
    body: Body,
    points: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: Point = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
    pole_end_extend: float = 0.0,
) -> list[bmesh.types.BMFace]:
    vecs = [Vector(p) for p in points]
    n_pts = len(vecs)
    rings: list[list[Point]] = []
    prev_n: Vector | None = None
    hint = Vector(up_hint)

    for idx, (pt, rad) in enumerate(zip(vecs, radii, strict=True)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == n_pts - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[idx + 1] - vecs[idx - 1]).normalized()

        if prev_n is None:
            ref = hint if abs(tang.dot(hint.normalized())) < 0.92 else Vector((1.0, 0.0, 0.0))
            nrm = ref - tang * ref.dot(tang)
            if nrm.length < 1e-6:
                nrm = tang.cross(Vector((0.0, 1.0, 0.0)))
            nrm.normalize()
        else:
            nrm = prev_n - tang * prev_n.dot(tang)
            if nrm.length < 1e-6:
                ref = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.85 else Vector((0.0, 1.0, 0.0))
                nrm = tang.cross(ref).normalized()
            else:
                nrm.normalize()
        prev_n = nrm
        binrm = tang.cross(nrm).normalized()
        r1, r2 = rad if isinstance(rad, tuple) else (rad, rad)
        rings.append(
            [
                tuple(
                    pt
                    + nrm * (r1 * math.cos(2 * math.pi * k / sides))
                    + binrm * (r2 * math.sin(2 * math.pi * k / sides))
                )
                for k in range(sides)
            ]
        )

    pole_end = None
    if cap_end and pole_end_extend > 0.0 and n_pts >= 2:
        t_end = (vecs[-1] - vecs[-2]).normalized()
        pole_end = tuple(vecs[-1] + t_end * pole_end_extend)

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        pole_end=pole_end,
        row_parts=row_parts,
    )


def add_ellipsoid(
    body: Body,
    centre: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 10,
    v_segs: int = 5,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = centre
    rx, ry, rz = radii
    rot = Euler(tuple(math.radians(a) for a in rot_xyz), "XYZ").to_matrix()

    def xf(lx: float, ly: float, lz: float) -> Point:
        v = rot @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    bm = body.bm
    bot = bm.verts.new(blender(xf(0.0, -ry, 0.0)))
    top = bm.verts.new(blender(xf(0.0, ry, 0.0)))
    lat: list[list[bmesh.types.BMVert]] = []
    for ir in range(1, v_segs):
        phi = -0.5 * math.pi + math.pi * ir / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        lat.append(
            [
                bm.verts.new(
                    blender(
                        xf(
                            rx * cp * math.sin(2 * math.pi * k / u_segs),
                            ry * sp,
                            rz * cp * math.cos(2 * math.pi * k / u_segs),
                        )
                    )
                )
                for k in range(u_segs)
            ]
        )

    faces: list[bmesh.types.BMFace] = []
    for i in range(u_segs):
        j = (i + 1) % u_segs
        faces.append(bm.faces.new((bot, lat[0][i], lat[0][j])))
    for r0, r1 in zip(lat[:-1], lat[1:], strict=False):
        for i in range(u_segs):
            j = (i + 1) % u_segs
            faces.append(bm.faces.new((r0[i], r1[i], r1[j], r0[j])))
    for i in range(u_segs):
        j = (i + 1) % u_segs
        faces.append(bm.faces.new((lat[-1][i], top, lat[-1][j])))
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _sample_profile(profile: Sequence[tuple[float, float, float, float]], y: float) -> tuple[float, float, float]:
    if y <= profile[0][0]:
        return profile[0][1], profile[0][2], profile[0][3]
    if y >= profile[-1][0]:
        return profile[-1][1], profile[-1][2], profile[-1][3]
    for a, b in zip(profile, profile[1:], strict=False):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / max(1e-6, b[0] - a[0])
            return (
                a[1] + (b[1] - a[1]) * t,
                a[2] + (b[2] - a[2]) * t,
                a[3] + (b[3] - a[3]) * t,
            )
    return profile[-1][1], profile[-1][2], profile[-1][3]


def cardigan_surface_point(y: float, ang: float, lift: float = 0.0) -> Point:
    """Point on the oatmeal tweed cardigan at height `y`, azimuth `ang` (0 = +Z front, pi/2 = +X left)."""
    hw, fz, bz = _sample_profile(CARDIGAN_PROFILE, y)
    s, c = math.sin(ang), math.cos(ang)
    # Soft tailored super-ellipse (clean cardigan drape, never a harsh cylinder)
    sq = 1.0 + 0.04 * (abs(s * c) ** 1.3)
    rx = hw * sq + lift
    zd = (fz if c >= 0 else -bz) * sq + lift
    return (rx * s, y, zd * c)


def head_surface_point(dy: float, ang: float, lift: float = 0.0) -> Point:
    """Point on the angular rabbit skull at relative height `dy`, azimuth `ang` (0 = +Z front)."""
    ox, oy, oz = HEAD_ORIGIN
    rx, fz, bz = _sample_profile(HEAD_PROFILE, dy)
    s, c = math.sin(ang), math.cos(ang)
    cheek = 1.0 + 0.06 * math.exp(-((dy - 0.052) / 0.032) ** 2) * (abs(s) ** 1.3)
    x = ox + (rx * cheek + lift) * s
    zd = (fz if c >= 0 else -bz) + lift
    return (x, oy + dy, oz + zd * c)


# ---------------------------------------------------------------------------
# Body builders
# ---------------------------------------------------------------------------


def build_torso(body: Body) -> None:
    """Cozy tailored oatmeal-brown tweed cardigan with integrated ribbed hem, dark shawl collar &
    button placket, crisp V-neck cream Oxford shirt front with sculpted collar & crimson bow tie,
    4 horn/brass buttons, contoured tweed patch pockets, fountain pen + library card, corduroy
    pelvis, and fluffy multi-tuft cotton tail."""
    # 1. Single seamless cardigan torso loft (zero hem z-fighting, zero shirt poke-through!)
    segs = 16
    card_rings = [
        [cardigan_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in CARDIGAN_PROFILE
    ]
    add_loft(
        body,
        card_rings,
        "cardigan",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.640, 0.0),
        pole_end=(0.0, 1.224, 0.016),
        smooth=True,
        row_parts={-1: "cardigan-trim", 0: "cardigan-trim", 1: "cardigan-trim"},
        flat_rows={0, 1},
    )

    # 2. Clean cream Oxford shirt V-front panel conforming proudly inside the cardigan V-opening!
    #    Spans y = 1.000 (narrow V-point) up to y = 1.218 (shirt collar base) — zero lower poke-through!
    v_levels = [
        (1.000, 6.0),
        (1.045, 13.0),
        (1.095, 20.0),
        (1.148, 28.0),
        (1.192, 34.0),
        (1.220, 42.0),
    ]
    sh_o, sh_i = [], []
    for y, half_deg in v_levels:
        ro, ri = [], []
        for k in range(5):
            deg = -half_deg + (2.0 * half_deg) * (k / 4)
            ang = math.radians(deg)
            ro.append(cardigan_surface_point(y, ang, 0.0045))
            ri.append(cardigan_surface_point(y, ang, -0.006))
        sh_o.append(ro)
        sh_i.append(ri)
    add_solid_sheet(body, sh_o, sh_i, "shirt", TORSO_SKIN, smooth=True)

    # 3. Knitted dark shawl collar & centre button placket framing the V-opening seamlessly down to hem!
    placket_skin = blend((0.64, "hips"), (0.90, "spine"), (1.10, "chest"), (1.22, "neck"), soft=0.05)
    # Single tidy centre button placket strip from ribbed hem up to V-point
    c_placket_o, c_placket_i = [], []
    for y in (0.652, 0.740, 0.835, 0.925, 1.008):
        ro, ri = [], []
        for deg in (-9.0, 0.0, 9.0):
            ro.append(cardigan_surface_point(y, math.radians(deg), 0.0075))
            ri.append(cardigan_surface_point(y, math.radians(deg), -0.004))
        c_placket_o.append(ro)
        c_placket_i.append(ri)
    add_solid_sheet(body, c_placket_o, c_placket_i, "cardigan-trim", placket_skin, smooth=False)

    # Sweeping knitted shawl collar bands hugging both sides of the V-opening up and round the nape
    for sx in SIDES.values():
        shawl_pts = [
            cardigan_surface_point(1.000, math.radians(sx * 5.0), 0.007),
            cardigan_surface_point(1.052, math.radians(sx * 14.0), 0.008),
            cardigan_surface_point(1.110, math.radians(sx * 23.0), 0.009),
            cardigan_surface_point(1.168, math.radians(sx * 32.0), 0.009),
            cardigan_surface_point(1.206, math.radians(sx * 52.0), 0.008),
            cardigan_surface_point(1.216, math.radians(sx * 115.0), 0.008),
            cardigan_surface_point(1.218, math.radians(sx * 176.0), 0.007),
        ]
        add_curved_tube(
            body,
            shawl_pts,
            [
                (0.009, 0.008),
                (0.012, 0.010),
                (0.015, 0.012),
                (0.017, 0.013),
                (0.017, 0.013),
                (0.015, 0.012),
                (0.013, 0.011),
            ],
            "cardigan-trim",
            placket_skin,
            sides=6,
            up_hint=(0.0, 1.0, 0.0),
        )

    # 4. Crisp folded Oxford shirt collar hugging neck + sculpted crimson librarian bow tie!
    neck_skin = blend((1.15, "chest"), (1.23, "neck"), soft=0.03)
    # Neat folded shirt collar band around neck base
    col_segs = 12
    col_ring_lo = [
        (0.064 * math.sin(2 * math.pi * k / col_segs), 1.210, 0.016 + 0.060 * math.cos(2 * math.pi * k / col_segs))
        for k in range(col_segs)
    ]
    col_ring_hi = [
        (0.060 * math.sin(2 * math.pi * k / col_segs), 1.238, 0.016 + 0.056 * math.cos(2 * math.pi * k / col_segs))
        for k in range(col_segs)
    ]
    add_loft(body, [col_ring_lo, col_ring_hi], "shirt", neck_skin, cap_start=True, cap_end=True, smooth=True)

    # Crisp folded triangular Oxford collar points framing the bow tie cleanly (zero throat blobs!)
    for sx in SIDES.values():
        cw_o = [
            [(sx * 0.012, 1.224, 0.072), (sx * 0.044, 1.214, 0.074), (sx * 0.062, 1.202, 0.056)],
            [(sx * 0.016, 1.190, 0.088), (sx * 0.050, 1.178, 0.084), (sx * 0.066, 1.186, 0.060)],
        ]
        cw_i = [
            [(p[0] * 0.92, p[1], p[2] - 0.008) for p in row]
            for row in cw_o
        ]
        add_solid_sheet(body, cw_o, cw_i, "shirt", neck_skin, smooth=False)

    # Sculpted pleated crimson butterfly bow tie sitting cleanly proud of the shirt front!
    for sx in SIDES.values():
        bow_rings = [
            [
                (sx * 0.008, 1.196 + 0.009 * math.cos(a), 0.094 + 0.007 * math.sin(a))
                for a in (2 * math.pi * k / 6 for k in range(6))
            ],
            [
                (sx * 0.026, 1.196 + 0.016 * math.cos(a), 0.095 + 0.008 * math.sin(a))
                for a in (2 * math.pi * k / 6 for k in range(6))
            ],
            [
                (sx * 0.046, 1.197 + 0.021 * math.cos(a), 0.090 + 0.007 * math.sin(a))
                for a in (2 * math.pi * k / 6 for k in range(6))
            ],
        ]
        add_loft(body, bow_rings, "bowtie", neck_skin, cap_start=True, cap_end=True, smooth=False)
    add_ellipsoid(body, (0.0, 1.196, 0.098), (0.011, 0.012, 0.010), "bowtie", neck_skin, u_segs=8, v_segs=4)

    # 5. 4 sculpted warm brass/horn cardigan buttons clearly proud of the placket!
    for by in (0.715, 0.798, 0.882, 0.965):
        bp = cardigan_surface_point(by, 0.0, 0.0125)
        add_ellipsoid(body, bp, (0.010, 0.010, 0.0055), "brass", placket_skin, u_segs=8, v_segs=4)

    # 6. Contoured tweed patch hip pockets hugging the cardigan curve cleanly (NOT raw boxes!)
    for sx in SIDES.values():
        pk_o, pk_i = [], []
        for y in (0.706, 0.792):
            ro, ri = [], []
            for deg_m in (20.0, 34.0, 48.0):
                ang = math.radians(sx * deg_m)
                ro.append(cardigan_surface_point(y, ang, 0.008))
                ri.append(cardigan_surface_point(y, ang, -0.003))
            pk_o.append(ro)
            pk_i.append(ri)
        add_solid_sheet(body, pk_o, pk_i, "cardigan-fleck", TORSO_SKIN, smooth=False)
        # Dark knitted pocket top welt rim
        welt_pts = [
            cardigan_surface_point(0.795, math.radians(sx * d), 0.010)
            for d in (19.0, 34.0, 49.0)
        ]
        add_curved_tube(body, welt_pts, [(0.006, 0.005)] * 3, "cardigan-trim", TORSO_SKIN, sides=4)

    # 7. Left breast pocket welt + gleaming brass fountain pen + cream library card & red bookmark!
    bp_pts = [
        cardigan_surface_point(1.045, math.radians(d), 0.009)
        for d in (24.0, 36.0, 48.0)
    ]
    add_curved_tube(body, bp_pts, [(0.0055, 0.005)] * 3, "cardigan-trim", "chest", sides=4)
    # Brass fountain pen clipped in pocket
    pen_lo = cardigan_surface_point(1.046, math.radians(41.0), 0.011)
    pen_hi = cardigan_surface_point(1.106, math.radians(43.0), 0.012)
    add_curved_tube(body, [pen_lo, pen_hi], [0.0042, 0.0036], "brass", "chest", sides=5)
    # Cream index/library card peeking neatly from breast pocket
    lc_o = [
        [cardigan_surface_point(1.046, math.radians(d), 0.0095) for d in (27.0, 37.0)],
        [cardigan_surface_point(1.096, math.radians(d), 0.0105) for d in (26.0, 36.0)],
    ]
    lc_i = [
        [cardigan_surface_point(1.046, math.radians(d), 0.003) for d in (27.0, 37.0)],
        [cardigan_surface_point(1.096, math.radians(d), 0.004) for d in (26.0, 36.0)],
    ]
    add_solid_sheet(body, lc_o, lc_i, "shirt", "chest", smooth=False)
    # Tiny crimson bookmark corner on card
    bm_pts = [
        cardigan_surface_point(1.050, math.radians(31.0), 0.0115),
        cardigan_surface_point(1.088, math.radians(30.5), 0.0122),
    ]
    add_curved_tube(body, bm_pts, [0.0022, 0.0022], "bowtie", "chest", sides=4)

    # 8. Tailored olive-slate corduroy trousers pelvis tucked cleanly inside cardigan hem
    pelvis_levels = [
        (0.610, 0.106, 0.078, -0.080),
        (0.655, 0.118, 0.088, -0.090),
        (0.715, 0.120, 0.090, -0.092),
        (0.765, 0.114, 0.084, -0.086),
    ]
    p_segs = 12
    pelvis_rings = [
        [
            (
                hw * math.sin(2 * math.pi * k / p_segs),
                y,
                (fz if math.cos(2 * math.pi * k / p_segs) >= 0 else -bz) * math.cos(2 * math.pi * k / p_segs),
            )
            for k in range(p_segs)
        ]
        for y, hw, fz, bz in pelvis_levels
    ]
    add_loft(body, pelvis_rings, "trousers", "hips", cap_start=True, cap_end=True, smooth=True)

    # 9. Fluffy multi-tuft cream cotton bunny tail emerging cleanly behind cardigan hem!
    tail_skin = blend((-0.105, "hips"), (-0.125, "tail_1"), axis=2, soft=0.025)
    # Main sculpted plush cotton puff + subtle clustered fluff lobes (faceted, clean normals!)
    add_ellipsoid(body, (0.0, 0.728, -0.138), (0.056, 0.054, 0.056), "fur-light", tail_skin, u_segs=10, v_segs=6)
    add_ellipsoid(body, (0.0, 0.758, -0.162), (0.038, 0.036, 0.038), "fur-light", tail_skin, u_segs=8, v_segs=5)
    for sx in (-1, 1):
        add_ellipsoid(
            body,
            (sx * 0.030, 0.722, -0.156),
            (0.030, 0.028, 0.030),
            "fur-light",
            tail_skin,
            u_segs=8,
            v_segs=4,
        )


def build_head(body: Body) -> None:
    """Cohesive sculpted angular rabbit head, seamless cream muzzle & whisker-pad cheeks, cute
    dusty-rose nose, jaunty Buddy-Holly side-parted hair wave, tall expressive cupped rabbit ears
    (skinned to ear_l/ear_r), sculpted thick black Buddy-Holly horn-rim glasses with brass temple
    rivets, and full `face.ts` expression parts (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`,
    `mouth`)."""
    ox, oy, oz = HEAD_ORIGIN

    # 1. Smooth rabbit neck bridging shirt collar cleanly into head
    neck_skin = blend((1.19, "chest"), (1.25, "neck"), (1.30, "head"), soft=0.03)
    neck_levels = [
        (1.205, 0.052, 0.048, 0.014),
        (1.248, 0.050, 0.047, 0.017),
        (1.288, 0.050, 0.046, 0.019),
    ]
    n_segs = 10
    neck_rings = [
        [
            (
                rx * math.sin(2 * math.pi * k / n_segs),
                y,
                zc + rz * math.cos(2 * math.pi * k / n_segs),
            )
            for k in range(n_segs)
        ]
        for y, rx, rz, zc in neck_levels
    ]
    add_loft(body, neck_rings, "fur", neck_skin, cap_start=True, cap_end=True, smooth=True)

    # 2. Main sculpted angular rabbit cranium loft (14-seg smooth profile)
    h_segs = 14
    head_rings = [
        [head_surface_point(dy, 2 * math.pi * i / h_segs) for i in range(h_segs)]
        for dy, _, _, _ in HEAD_PROFILE
    ]
    add_loft(
        body,
        head_rings,
        "fur",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(ox, oy - 0.006, oz + 0.004),
        pole_end=(ox, oy + 0.178, oz - 0.004),
        smooth=True,
    )

    # 3. Seamless sculpted cream rabbit muzzle & cheek-fluff loft (zero disjoint chipmunk balls!)
    m_stations = [
        # (dz_from_origin, dy_center, half_w, half_h, pad_indent)
        (0.052, 0.046, 0.088, 0.042, 0.000),  # broad friendly cream cheek fluff
        (0.078, 0.044, 0.078, 0.040, 0.003),  # tapering rabbit cheek pads
        (0.104, 0.044, 0.056, 0.034, 0.006),  # twin bunny whisker pads
        (0.122, 0.045, 0.036, 0.024, 0.004),  # rounded snout front
    ]
    m_segs = 12
    m_rings: list[list[Point]] = []
    for dz, dyc, hw, hh, indent in m_stations:
        ring = []
        for i in range(m_segs):
            ang = 2 * math.pi * i / m_segs  # 0 = top (+Y), pi/2 = +X
            s, c = math.sin(ang), math.cos(ang)
            pad_z = indent * (s * s) * (0.45 + 0.55 * max(0.0, -c))
            y_scale = 0.84 if c < 0 else 1.0
            ring.append((ox + hw * s, oy + dyc + hh * y_scale * c, oz + dz + pad_z))
        m_rings.append(ring)
    add_loft(
        body,
        m_rings,
        "fur-light",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.046, oz + 0.130),
        smooth=True,
    )

    # Subtle angular swept rabbit cheek-tuft tips (clean silhouette accent, NOT round balls!)
    for sx in SIDES.values():
        tuft_pts = [
            (sx * 0.072, oy + 0.046, oz + 0.064),
            (sx * 0.098, oy + 0.044, oz + 0.042),
            (sx * 0.106, oy + 0.042, oz + 0.018),
        ]
        add_curved_tube(
            body,
            tuft_pts,
            [(0.020, 0.016), (0.016, 0.013), (0.006, 0.005)],
            "fur-light",
            "head",
            sides=5,
            pole_end_extend=0.008,
        )

    # 4. Cute sculpted rounded-triangular dusty-rose bunny nose
    nose_stations = [
        (oz + 0.112, oy + 0.068, oy + 0.052, 0.018),
        (oz + 0.128, oy + 0.067, oy + 0.051, 0.017),
        (oz + 0.135, oy + 0.064, oy + 0.053, 0.011),
    ]
    n_rings = []
    for z, yt, yb, hw in nose_stations:
        ym = 0.5 * (yt + yb)
        n_rings.append(
            [
                (0.0, yt, z),
                (hw, ym + 0.003, z),
                (hw * 0.40, yb + 0.002, z),
                (0.0, yb, z),
                (-hw * 0.40, yb + 0.002, z),
                (-hw, ym + 0.003, z),
            ]
        )
    add_loft(
        body,
        n_rings,
        "nose",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, oy + 0.059, oz + 0.139),
        smooth=True,
    )

    # 5. Jaunty sculpted 1950s Buddy-Holly side-parted hair wave nestled between the tall ears!
    #    Built from swept curved hair locks rather than smooth meatballs.
    main_wave = [
        (-0.048, oy + 0.148, oz + 0.024),
        (-0.022, oy + 0.172, oz + 0.048),
        (0.014, oy + 0.178, oz + 0.056),
        (0.044, oy + 0.168, oz + 0.040),
        (0.054, oy + 0.150, oz + 0.010),
    ]
    add_curved_tube(
        body,
        main_wave,
        [(0.016, 0.014), (0.024, 0.020), (0.026, 0.022), (0.022, 0.018), (0.013, 0.011)],
        "hair",
        "head",
        sides=6,
        up_hint=(0.0, 1.0, 0.0),
    )
    # Smaller combed-over right-side part lock
    side_wave = [
        (-0.054, oy + 0.144, oz + 0.018),
        (-0.042, oy + 0.164, oz + 0.036),
        (-0.018, oy + 0.168, oz + 0.024),
    ]
    add_curved_tube(
        body,
        side_wave,
        [(0.012, 0.010), (0.017, 0.014), (0.015, 0.013)],
        "hair",
        "head",
        sides=5,
        up_hint=(0.0, 1.0, 0.0),
    )
    # Rear crown sweep bridging cleanly between ear bases
    crown_lock = [
        (0.010, oy + 0.172, oz + 0.034),
        (0.008, oy + 0.174, oz - 0.002),
        (0.004, oy + 0.156, oz - 0.044),
    ]
    add_curved_tube(
        body,
        crown_lock,
        [(0.020, 0.034), (0.018, 0.032), (0.012, 0.024)],
        "hair",
        "head",
        sides=6,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 6. Tall expressive sculpted cupped rabbit ears (skinned to ear_l / ear_r, reaching y = 1.68 m!)
    #    Subtle natural asymmetry (right ear gently tipped ~4 deg outward for living bunny character!).
    for side, sx in SIDES.items():
        ebone = f"ear_{side}"
        ear_skin = blend((1.395, "head"), (1.440, ebone), soft=0.025)
        base = Vector(mirror(BIPED.ears[0], sx))
        tip = Vector(mirror(BIPED.ears[1], sx))
        yaw = math.radians(-12.0 * sx)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        tip_lean = 0.014 if side == "r" else 0.0  # tiny playful ear tilt

        # Outer cupped rabbit ear loft (6 stations; top station dark-tipped!)
        ear_specs = [
            # (t, hw, dz, cup)
            (0.00, 0.024, 0.018, 0.004),
            (0.20, 0.033, 0.019, 0.008),
            (0.45, 0.038, 0.018, 0.010),
            (0.70, 0.035, 0.015, 0.008),
            (0.88, 0.024, 0.012, 0.004),
            (0.98, 0.010, 0.007, 0.001),
        ]
        outer_rings: list[list[Point]] = []
        for t, hw, dz, cup in ear_specs:
            p = base.lerp(tip, t)
            p.x += sx * (0.014 * math.sin(math.pi * t) + tip_lean * (t * t))
            p.z += 0.010 * math.sin(math.pi * t)
            pts_local = [
                (0.0, dz - cup),
                (hw * 0.72, dz * 0.65),
                (hw, 0.0),
                (hw * 0.68, -dz * 0.85),
                (0.0, -dz),
                (-hw * 0.68, -dz * 0.85),
                (-hw, 0.0),
                (-hw * 0.72, dz * 0.65),
            ]
            ring = []
            for lx, lz in pts_local:
                rx = lx * cy_a + lz * sy_a
                rz = -lx * sy_a + lz * cy_a
                ring.append((p.x + rx, p.y, p.z + rz))
            outer_rings.append(ring)

        tip_p = tip + Vector((sx * tip_lean, 0.0, 0.0))
        add_loft(
            body,
            outer_rings,
            "fur",
            ear_skin,
            cap_start=True,
            cap_end=True,
            pole_end=tuple(tip_p),
            smooth=True,
            row_parts={4: "fur-dark", 5: "fur-dark"},
        )

        # Flush sculpted cream inner ear hollow tucked cleanly inside the front cup (zero floating!)
        inner_specs = [
            (0.12, 0.016, 0.007),
            (0.38, 0.023, 0.008),
            (0.64, 0.021, 0.007),
            (0.82, 0.011, 0.005),
        ]
        inner_rings: list[list[Point]] = []
        for t, hw, dz in inner_specs:
            p = base.lerp(tip, t)
            p.x += sx * (0.014 * math.sin(math.pi * t) + tip_lean * (t * t))
            p.z += 0.010 * math.sin(math.pi * t) + 0.009
            pts_local = [
                (0.0, dz),
                (hw * 0.85, dz * 0.35),
                (hw, -dz * 0.35),
                (0.0, -dz * 0.75),
                (-hw, -dz * 0.35),
                (-hw * 0.85, dz * 0.35),
            ]
            ring = []
            for lx, lz in pts_local:
                rx = lx * cy_a + lz * sy_a
                rz = -lx * sy_a + lz * cy_a
                ring.append((p.x + rx, p.y, p.z + rz))
            inner_rings.append(ring)
        add_loft(
            body,
            inner_rings,
            "fur-light",
            ear_skin,
            cap_start=True,
            cap_end=True,
            smooth=True,
        )

    # 7. Expressive face (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`) clearly
    #    readable THROUGH the open Buddy-Holly horn-rim frames!
    ey, ez = oy + 0.088, oz + 0.082
    for sx in SIDES.values():
        ex = sx * 0.040
        yaw = sx * 14.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Sclera seated cleanly in skull contour
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0195, 0.0220, 0.0125),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Warm attentive ink pupil
        p_c = eye_c + tx_vec * (-sx * 0.001) + up_vec * (-0.0005) + fwd_vec * 0.0102
        add_ellipsoid(
            body,
            tuple(p_c),
            (0.0110, 0.0122, 0.0045),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Warm lamplight upper-left catchlight
        c_c = p_c + tx_vec * (-0.0040) + up_vec * 0.0044 + fwd_vec * 0.0032
        add_ellipsoid(
            body,
            tuple(c_c),
            (0.0036, 0.0038, 0.0020),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(-3.0, yaw, 0.0),
        )

        # Gentle sculpted upper eyelid hooding top ~16% of eye (so face.ts blink & surprised work!)
        lid_o: list[list[Point]] = []
        lid_i: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                edge_y = 0.0165 - 0.0075 * (u * u)
                top_y = 0.0235 - 0.0060 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0210 * (1.0 - 0.12 * row_t)
                dome_r2 = (lx / 0.023) ** 2 + (ly / 0.024) ** 2
                lz_surf = 0.0132 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0026)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0022)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Expressive arched librarian eyebrow sitting neatly just above the thick Buddy-Holly brow bar
        brow_pts = [
            head_surface_point(0.124, math.radians(sx * 14.0), 0.004),
            head_surface_point(0.130, math.radians(sx * 28.0), 0.005),
            head_surface_point(0.122, math.radians(sx * 43.0), 0.003),
        ]
        add_curved_tube(
            body,
            brow_pts,
            [(0.0030, 0.0044), (0.0034, 0.0052), (0.0026, 0.0038)],
            "brows",
            "head",
            sides=4,
        )

    # Gentle warm librarian smile + subtle bunny philtrum + tiny ivory bucktooth hint!
    smile_pts = [
        (-0.024, oy + 0.036, oz + 0.118),
        (-0.012, oy + 0.029, oz + 0.125),
        (0.000, oy + 0.027, oz + 0.127),
        (0.012, oy + 0.029, oz + 0.125),
        (0.024, oy + 0.036, oz + 0.118),
    ]
    add_curved_tube(body, smile_pts, [0.0018, 0.0026, 0.0028, 0.0026, 0.0018], "mouth", "head", sides=4)
    # Subtle philtrum line from rose nose down to smile (helps face.ts smileOf isolate mouth cleanly!)
    add_curved_tube(
        body,
        [(0.0, oy + 0.051, oz + 0.128), (0.0, oy + 0.039, oz + 0.129), (0.0, oy + 0.029, oz + 0.127)],
        [0.0014, 0.0016, 0.0014],
        "mouth",
        "head",
        sides=3,
    )
    # Subtle cute rabbit bucktooth hint peeking cleanly at centre of smile (in `shirt` ivory, NOT `mouth`)
    add_ellipsoid(body, (0.0, oy + 0.025, oz + 0.125), (0.0055, 0.0042, 0.0028), "shirt", "head", u_segs=6, v_segs=3)

    # 8. SIGNATURE SCULPTED THICK BLACK-RIMMED BUDDY-HOLLY HORN-RIM GLASSES (ZERO raw boxes!)
    #    Contoured gently around the rabbit's face just proud of the eyes so eyes read super clearly!
    gz = ez + 0.019
    for sx in SIDES.values():
        # Continuous closed rounded-rectangular horn-rim loop (chunky winged top brow bar, slimmer bottom!)
        rim_local = [
            # (x_from_center, y_from_ey, z_curve_back, rx_tube, ry_tube)
            (0.014,  0.022, -0.001, 0.0055, 0.0068),  # inner-top bridge corner
            (0.042,  0.025,  0.000, 0.0058, 0.0074),  # thick Buddy-Holly brow arch
            (0.068,  0.025, -0.005, 0.0060, 0.0074),  # iconic winged outer-top horn-rim corner!
            (0.072,  0.002, -0.008, 0.0050, 0.0052),  # outer vertical side
            (0.066, -0.020, -0.007, 0.0048, 0.0048),  # outer-bottom rounded corner
            (0.042, -0.024, -0.002, 0.0046, 0.0048),  # bottom rim
            (0.017, -0.019, -0.001, 0.0046, 0.0048),  # inner-bottom corner
            (0.013,  0.002, -0.001, 0.0048, 0.0050),  # inner nose side
        ]
        rim_pts = [(sx * rx, ey + ry, gz + dz) for rx, ry, dz, _, _ in rim_local]
        rim_pts.append(rim_pts[0])
        rim_rads = [(r1, r2) for _, _, _, r1, r2 in rim_local]
        rim_rads.append(rim_rads[0])
        add_curved_tube(
            body,
            rim_pts,
            rim_rads,
            "glasses",
            "head",
            sides=6,
            cap_start=False,
            cap_end=False,
            up_hint=(0.0, 0.0, 1.0),
        )

        # Classic Buddy-Holly brass temple corner rivet diamond/bar!
        add_ellipsoid(
            body,
            (sx * 0.068, ey + 0.024, gz + 0.002),
            (0.0045, 0.0028, 0.0025),
            "brass",
            "head",
            u_segs=6,
            v_segs=3,
        )

        # Swept black temple arms hugging snugly back along the temples behind the ear roots
        arm_pts = [
            (sx * 0.070, ey + 0.023, gz - 0.006),
            (sx * 0.088, ey + 0.022, oz + 0.064),
            (sx * 0.092, ey + 0.018, oz + 0.018),
            (sx * 0.082, ey + 0.010, oz - 0.028),
            (sx * 0.068, ey - 0.004, oz - 0.050),
        ]
        add_curved_tube(
            body,
            arm_pts,
            [(0.0055, 0.0038), (0.0052, 0.0036), (0.0048, 0.0034), (0.0044, 0.0032), (0.0038, 0.0028)],
            "glasses",
            "head",
            sides=5,
            up_hint=(0.0, 1.0, 0.0),
        )

    # Sculpted arched keyhole nose bridge joining the two Buddy-Holly rims cleanly
    bridge_pts = [
        (-0.015, ey + 0.015, gz - 0.001),
        (0.000, ey + 0.019, gz + 0.003),
        (0.015, ey + 0.015, gz - 0.001),
    ]
    add_curved_tube(
        body,
        bridge_pts,
        [(0.0048, 0.0056), (0.0052, 0.0060), (0.0048, 0.0056)],
        "glasses",
        "head",
        sides=5,
        up_hint=(0.0, 0.0, 1.0),
    )


def build_limbs(body: Body) -> None:
    """Cozy tweed cardigan sleeves with contoured suede elbow patches, ribbed cuffs, peeking cream
    Oxford shirt cuffs, sculpted rabbit paws with thumbs, multi-station olive-slate corduroy
    trousers with turned-up cuffs, and sculpted dark walnut leather brogues grounded at y = 0."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        hip, kn, an, _toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        u_arm, f_arm, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # 1. Seamless tailored tweed cardigan sleeve -> ribbed cuff -> peeking cream Oxford cuff!
        arm_skin = blend(
            (0.0, hand_b),
            (wr.y - 0.01, f_arm),
            (el.y, u_arm),
            (sh.y + 0.015, "chest"),
            soft=0.055,
        )
        s_root = sh + Vector((-0.046 * sx, 0.006, -0.002))
        s_mid = sh + Vector((-0.012 * sx, -0.003, 0.0))
        s_cap = sh + Vector((0.012 * sx, -0.024, 0.002))
        u_mid = sh.lerp(el, 0.50) + Vector((0.004 * sx, 0.0, 0.0))
        e_p = el + Vector((0.002 * sx, 0.0, 0.0))
        f_mid = el.lerp(wr, 0.48) + Vector((0.0, 0.0, 0.002))
        cuff_top = el.lerp(wr, 0.80)
        cuff_bot = el.lerp(wr, 0.94)
        shirt_cuff = wr + Vector((0.0, -0.004, 0.002))

        sleeve_spine = [s_root, s_mid, s_cap, u_mid, e_p, f_mid, cuff_top, cuff_bot, shirt_cuff]
        sleeve_radii = [
            (0.044, 0.046),
            (0.046, 0.048),
            (0.044, 0.046),
            (0.042, 0.044),
            (0.041, 0.043),
            (0.039, 0.041),
            (0.040, 0.041),
            (0.035, 0.036),
            (0.031, 0.032),
        ]
        add_curved_tube(
            body,
            [tuple(p) for p in sleeve_spine],
            sleeve_radii,
            "cardigan",
            arm_skin,
            sides=10,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={6: "cardigan-trim", 7: "shirt"},
        )

        # Signature librarian suede elbow patch hugging the back of each elbow cleanly!
        patch_skin = blend((wr.y, f_arm), (el.y, u_arm), soft=0.04, axis=1)
        ep_c = el + Vector((sx * 0.012, 0.0, -0.036))
        add_ellipsoid(
            body,
            tuple(ep_c),
            (0.025, 0.036, 0.012),
            "cardigan-trim",
            patch_skin,
            u_segs=8,
            v_segs=5,
            rot_xyz=(6.0, sx * 22.0, 0.0),
        )

        # 2. Sculpted rabbit paw hand (soft mitten with articulated thumb — ZERO pointy cones!)
        hand_skin = blend((0.0, hand_b), (wr.y - 0.006, f_arm), soft=0.018)
        wrist_p = wr + Vector((0.0, -0.006, 0.002))
        palm_p = wr.lerp(tip, 0.46) + Vector((-0.002 * sx, 0.0, 0.003))
        fingers_p = tip + Vector((-0.006 * sx, 0.008, 0.006))

        add_curved_tube(
            body,
            [tuple(wrist_p), tuple(palm_p), tuple(fingers_p)],
            [(0.025, 0.023), (0.029, 0.022), (0.020, 0.014)],
            "fur",
            hand_skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={1: "fur-light"},
            pole_end_extend=0.009,
        )
        # Articulated rabbit thumb
        th_root = palm_p + Vector((-0.012 * sx, 0.010, 0.012))
        th_mid = palm_p + Vector((-0.021 * sx, -0.005, 0.020))
        th_tip = palm_p + Vector((-0.019 * sx, -0.018, 0.021))
        add_curved_tube(
            body,
            [tuple(th_root), tuple(th_mid), tuple(th_tip)],
            [0.011, 0.010, 0.007],
            "fur",
            hand_skin,
            sides=5,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.004,
        )

        # 3. Tailored multi-station olive-slate corduroy trousers legs (8 rings -> zero shading streaks!)
        leg_skin = blend(
            (0.0, shin_b),
            (kn.y, thigh_b),
            (hip.y - 0.01, "hips"),
            soft=0.055,
        )
        lx = hip.x
        trouser_stations = [
            (0.710, -0.004, 0.068, 0.070),  # hip root blending into pelvis
            (0.585, 0.002, 0.064, 0.066),   # upper thigh
            (0.475, 0.010, 0.059, 0.061),   # mid thigh
            (0.380, 0.018, 0.054, 0.057),   # knee
            (0.260, 0.006, 0.051, 0.054),   # calf
            (0.148, -0.005, 0.048, 0.050),  # top of turned-up corduroy cuff
            (0.122, -0.008, 0.053, 0.055),  # crisp turned-up trouser cuff lip
            (0.102, -0.009, 0.044, 0.046),  # tucked cleanly into brogue collar
        ]
        t_segs = 10
        trouser_rings = [
            [
                (
                    lx + rx * math.sin(2 * math.pi * i / t_segs),
                    y,
                    zc + rz * math.cos(2 * math.pi * i / t_segs),
                )
                for i in range(t_segs)
            ]
            for y, zc, rx, rz in trouser_stations
        ]
        add_loft(
            body,
            trouser_rings,
            "trousers",
            leg_skin,
            cap_start=True,
            cap_end=True,
            smooth=True,
            row_parts={5: "trouser-cuff", 6: "trouser-cuff"},
            flat_rows={5, 6},
        )

        # 4. Sculpted walnut leather librarian brogues grounded strictly at y = 0.000 (ZERO boxes!)
        ankle_skin = blend((0.0, foot_b), (0.095, shin_b), soft=0.025)
        bz = an.z

        # Low oxford ankle collar
        collar_stations = [
            (0.112, bz - 0.002, 0.044, 0.048),
            (0.090, bz + 0.002, 0.045, 0.052),
            (0.068, bz + 0.008, 0.046, 0.056),
        ]
        c_segs = 10
        collar_rings = [
            [
                (
                    lx + rx * math.sin(2 * math.pi * i / c_segs),
                    y,
                    zc + rz * math.cos(2 * math.pi * i / c_segs),
                )
                for i in range(c_segs)
            ]
            for y, zc, rx, rz in collar_stations
        ]
        add_loft(body, collar_rings, "shoes", ankle_skin, cap_start=True, cap_end=True, smooth=True)

        # Sculpted brogue leather upper (tapered almond toe, sloped instep, curved heel counter)
        shoe_stations = [
            # (y, half_w, front_z, back_z)
            (0.020, 0.047, bz + 0.146, bz - 0.054),
            (0.036, 0.048, bz + 0.144, bz - 0.056),
            (0.056, 0.045, bz + 0.118, bz - 0.052),
            (0.076, 0.042, bz + 0.072, bz - 0.046),
            (0.092, 0.038, bz + 0.046, bz - 0.038),
        ]
        sh_segs = 12
        shoe_rings = []
        for y, w, fz, bkz in shoe_stations:
            cz = 0.5 * (fz + bkz)
            rz = 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                # Slightly sleeker tapered almond brogue toe
                w_mod = w * (0.90 + 0.10 * c - 0.08 * max(0.0, c) ** 2)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            shoe_rings.append(ring)
        add_loft(body, shoe_rings, "shoes", foot_b, cap_start=True, cap_end=True, smooth=True)

        # Sleek dark leather sole & defined low brogue heel resting squarely on y = 0.000
        sole_stations = [
            (0.000, 0.050, bz + 0.151, bz - 0.058),
            (0.011, 0.051, bz + 0.152, bz - 0.059),
            (0.021, 0.049, bz + 0.149, bz - 0.056),
        ]
        sole_rings = []
        for y, w, fz, bkz in sole_stations:
            cz = 0.5 * (fz + bkz)
            rz = 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.90 + 0.10 * c - 0.08 * max(0.0, c) ** 2)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            sole_rings.append(ring)
        add_loft(
            body,
            sole_rings,
            "sole",
            foot_b,
            cap_start=True,
            cap_end=True,
            pole_start=(lx, 0.000, bz + 0.046),
            pole_end=(lx, 0.021, bz + 0.046),
            smooth=True,
            flat_rows={0, 1},
        )

        # 3 neat oxford lace bars + classic brogue stitched wingtip toe-cap line!
        for ly, lz, hw, l_skin in (
            (0.094, bz + 0.048, 0.021, ankle_skin),
            (0.078, bz + 0.064, 0.022, foot_b),
            (0.062, bz + 0.084, 0.023, foot_b),
        ):
            add_curved_tube(
                body,
                [(lx - hw, ly, lz - 0.005), (lx, ly + 0.003, lz + 0.003), (lx + hw, ly, lz - 0.005)],
                [0.0028, 0.0032, 0.0028],
                "shoe-trim",
                l_skin,
                sides=4,
            )
        wingtip = [
            (lx - 0.043, 0.032, bz + 0.096),
            (lx - 0.022, 0.048, bz + 0.114),
            (lx, 0.052, bz + 0.120),
            (lx + 0.022, 0.048, bz + 0.114),
            (lx + 0.043, 0.032, bz + 0.096),
        ]
        add_curved_tube(body, wingtip, [0.0025] * len(wingtip), "shoe-trim", foot_b, sides=4)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("rabbit-librarian", BIPED)
    body = Body(materials)
    build_torso(body)
    build_head(body)
    build_limbs(body)
    body.finish("rabbit-librarian-body", rig.object)
    anchors(rig, BIPED)
    # Scholarly, poised rabbit librarian style — gentle stride, attentive head tilt
    style = Style(stride=0.88, knee=0.92, waddle=1.8, head=(-3.0, 2.0, 0.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import in_room, previews

        out_dir = os.path.abspath(args.previews)
        previews(
            rig,
            out_dir,
            HEIGHT,
            room="opening",
            clips=("idle", "talk", "walk", "sit"),
        )
        in_room(
            [(rig.object, (0.25, -0.85), -14.0)],
            os.path.join(out_dir, "scene-burrow-library.png"),
            "burrow-library",
        )


if __name__ == "__main__":
    main()
