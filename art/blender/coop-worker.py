"""The Co-op worker (`character/coop-worker`): a stressed, frazzled stick of celery working at
The Co-op, who packs Bark Anthony's nightly cheese sack. Tall, lanky, slightly hunched ribbed
pale-green celery stalk head crowned with a wildly frazzled, asymmetric tuft of serrated celery
leaves (one wilted frond drooping over his brow), wide anxious eyes with upturned worried brows,
crisp rolled-sleeve cream shop shirt with a crooked Co-op tie, teal Co-op bib apron with cream
edging, back waist ties, utility pocket stuffed with a packing slip & marker pen, prominent chest
name badge, dark charcoal work trousers, and worn sensible shop trainers. About 1.56 m tall.

    blender -b --factory-startup --python art/blender/coop-worker.py -- \\
        --out frontend/public/models/characters/coop-worker.glb \\
        [--previews docs/screenshots/blender/coop-worker]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md and art/blender/co-op.py — indie-dusk base tones.
COLOURS = {
    "celery-face": "#D8DFB8",   # pale heart-of-celery face & palms
    "celery-stalk": "#B4C98E",  # crisp ribbed celery stalk sides & forearms
    "celery-rib": "#8AA86B",    # deeper sage-green celery stalk ribs & upper stalk
    "leaf-mid": "#4E7D46",      # mid celery leaf fronds
    "leaf-dark": "#35583A",     # STYLE.md Leaf/Stem family: dark outer celery fronds
    "leaf-tip": "#6E9858",      # lighter wilted leaf accents
    "eyes": "#F4EFE6",          # sclera (face.ts expression morph target)
    "pupils": "#18181E",        # slightly pinned anxious pupils (face.ts)
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight (face.ts)
    "eyelids": "#9FB27D",       # tired celery upper eyelids (face.ts)
    "eye-bag": "#8B9B76",       # subtle overworked under-eye shadow ridge
    "brows": "#2F4A36",         # STYLE.md Stem: worried upturned brows (face.ts)
    "mouth": "#2A1C1A",         # STYLE.md Ink: tight anxious mouth line (face.ts)
    "mouth-inside": "#1C1416",  # dark open talking mouth (`face_mouth_open`)
    "shirt": "#EAE4D8",         # warm cream Co-op button-up work shirt
    "shirt-trim": "#D4CCB8",    # shirt collar, placket & rolled cuff edges
    "tie": "#24473A",           # co-op.py Co-op green: slightly crooked clip-on tie
    "apron": "#457D75",         # cluck-berry.py / STYLE.md Spray teal: Co-op staff bib apron
    "apron-dark": "#24473A",    # co-op.py Co-op green: bib neck strap, waist ties & pocket welt
    "apron-trim": "#D9CDB4",    # STYLE.md Flyer paper: cream apron trim, name badge & notepad
    "badge-gold": "#E3C58A",    # STYLE.md Sign gold: Co-op badge emblem & pen clip
    "ink": "#2A1C1A",           # STYLE.md Ink: badge lettering bars & notepad lines
    "pen": "#C8483B",           # STYLE.md Poster red: packing marker pen in apron pocket
    "trousers": "#34363F",      # STYLE.md Divider: charcoal work trousers
    "trouser-cuff": "#26272E",  # STYLE.md Slot: trouser turn-ups & belt
    "shoes": "#4A3425",         # sensible worn brown work shoes
    "shoe-trim": "#6E4E33",     # tongue, heel counter & lacing panel
    "sole": "#D9CDB4",          # pale rubber trainer-style work sole
    "sole-tread": "#2A1C1A",    # dark grounded rubber tread bottom
}

HEIGHT = 1.56

# Tall, slender, slightly hunched overworked shop-worker build: narrow shoulders, long skinny
# celery arms clear of the apron, subtle nervous forward lean at chest/neck.
BIPED = Biped(
    spine=(
        (0.0, 0.675, -0.008),   # hips
        (0.0, 0.850, 0.000),    # waist
        (0.0, 1.035, 0.014),    # slightly hunched chest
        (0.0, 1.155, 0.026),    # forward-craned stressed neck
        (0.0, 1.215, 0.032),    # celery stalk head base
        (0.0, HEIGHT, 0.022),   # top of frazzled celery leaf crown
    ),
    arm=(
        (0.168, 1.080, 0.010),  # narrow slightly sloped shoulder
        (0.208, 0.855, 0.022),  # skinny elbow (clean gap from apron)
        (0.194, 0.655, 0.058),  # wrist clear of apron pocket
        (0.184, 0.570, 0.074),  # fingertips
    ),
    leg=(
        (0.068, 0.665, -0.006), # slim hip
        (0.070, 0.365, 0.012),  # knee
        (0.072, 0.078, -0.006), # ankle
        (0.072, 0.018, 0.122),  # work shoe toe
    ),
    back=(0.0, 0.960, -0.138),
    hand=(0.189, 0.610, 0.066),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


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
        start_part = row_parts.get(0, part) if row_parts else part
        if pole_start is not None:
            pv = bm.verts.new(blender(pole_start))
            for i in range(n):
                j = (i + 1) % n
                try:
                    f = bm.faces.new((pv, v_rings[0][j], v_rings[0][i]))
                    faces.append(f)
                    if start_part != part:
                        face_overrides.append((f, start_part))
                except ValueError:
                    pass
        else:
            try:
                f = bm.faces.new(list(reversed(v_rings[0])))
                faces.append(f)
                if start_part != part:
                    face_overrides.append((f, start_part))
            except ValueError:
                pass

    if cap_end:
        end_part = row_parts.get(len(v_rings) - 1, part) if row_parts else part
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            for i in range(n):
                j = (i + 1) % n
                try:
                    f = bm.faces.new((pv, v_rings[-1][i], v_rings[-1][j]))
                    faces.append(f)
                    if end_part != part:
                        face_overrides.append((f, end_part))
                except ValueError:
                    pass
        else:
            try:
                f = bm.faces.new(list(v_rings[-1]))
                faces.append(f)
                if end_part != part:
                    face_overrides.append((f, end_part))
            except ValueError:
                pass

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth)
    for f, p_name in face_overrides:
        if f.is_valid:
            f.material_index = _ensure_slot(body, p_name)
    for f in flat_faces:
        if f.is_valid:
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
) -> list[bmesh.types.BMFace]:
    """A closed double-sided shell from matching outer and inner vertex grids."""
    bm = body.bm
    rows, cols = len(outer_grid), len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            for quad in (
                (vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c]),
                (vi[r][c], vi[r + 1][c], vi[r + 1][c + 1], vi[r][c + 1]),
            ):
                try:
                    faces.append(bm.faces.new(quad))
                except ValueError:
                    pass
    for c in range(cols - 1):
        for quad in (
            (vo[0][c], vi[0][c], vi[0][c + 1], vo[0][c + 1]),
            (vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c]),
        ):
            try:
                faces.append(bm.faces.new(quad))
            except ValueError:
                pass
    for r in range(rows - 1):
        for quad in (
            (vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]),
            (vo[r][-1], vi[r][-1], vi[r + 1][-1], vo[r + 1][-1]),
        ):
            try:
                faces.append(bm.faces.new(quad))
            except ValueError:
                pass
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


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
    pts = [Vector(p) for p in points]
    n = len(pts)
    hint = Vector(up_hint)
    rings: list[list[Point]] = []
    prev_u: Vector | None = None

    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_u is None:
            ref = hint if abs(t.dot(hint.normalized())) < 0.92 else Vector((1.0, 0.0, 0.0))
            u = t.cross(ref).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            if u.length < 1e-6:
                ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.9 else Vector((0.0, 1.0, 0.0))
                u = t.cross(ref)
            u.normalize()
        v = t.cross(u).normalized()
        prev_u = u
        r = radii[i]
        ru, rv = (r, r) if isinstance(r, (int, float)) else r
        ring = [
            tuple(p + u * (ru * math.cos(2 * math.pi * k / sides)) + v * (rv * math.sin(2 * math.pi * k / sides)))
            for k in range(sides)
        ]
        rings.append(ring)

    pole_end = None
    if pole_end_extend > 0.0 and n >= 2:
        t_end = (pts[-1] - pts[-2]).normalized()
        pole_end = tuple(pts[-1] + t_end * pole_end_extend)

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

    def pt(lx: float, ly: float, lz: float) -> Point:
        v = Vector((cx, cy, cz)) + rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -0.5 * math.pi + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append(
            [
                pt(rx * cp * math.sin(2 * math.pi * iu / u_segs), ry * sp, rz * cp * math.cos(2 * math.pi * iu / u_segs))
                for iu in range(u_segs)
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=pt(0.0, -ry, 0.0),
        pole_end=pt(0.0, ry, 0.0),
        smooth=smooth,
    )


def add_chamfered_slab(
    body: Body,
    origin: Vector,
    rot: Matrix,
    hw: float,
    hh: float,
    z0: float,
    z1: float,
    part: str,
    skin: Skin | None,
    chamfer: float = 0.005,
) -> list[bmesh.types.BMFace]:
    c = min(chamfer, hw * 0.25, hh * 0.25)
    ring_xy = [
        (hw - c, hh),
        (hw, hh - c),
        (hw, -hh + c),
        (hw - c, -hh),
        (-hw + c, -hh),
        (-hw, -hh + c),
        (-hw, hh - c),
        (-hw + c, hh),
    ]

    def pt(lx: float, ly: float, lz: float) -> Point:
        v = origin + rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    r_back = [pt(x, y, z0) for x, y in ring_xy]
    r_mid_b = [pt(x * 1.02, y * 1.02, z0 + (z1 - z0) * 0.22) for x, y in ring_xy]
    r_mid_f = [pt(x * 1.02, y * 1.02, z0 + (z1 - z0) * 0.78) for x, y in ring_xy]
    r_front = [pt(x, y, z1) for x, y in ring_xy]
    return add_loft(body, [r_back, r_mid_b, r_mid_f, r_front], part, skin, smooth=False)


def add_celery_frond(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thick: Sequence[float],
    part: str,
    skin: Skin | None,
    roll_deg: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """A faceted V-creased celery frond leaf blade along `spine` with a crisply serrated diamond
    silhouette (reads as leafy celery foliage, NOT sleek leek blades)."""
    pts = [Vector(p) for p in spine]
    n = len(pts)
    roll = math.radians(roll_deg)
    rings: list[list[Point]] = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        side = t.cross(ref).normalized()
        normal = side.cross(t).normalized()
        # Apply roll around tangent
        side_r = side * math.cos(roll) + normal * math.sin(roll)
        norm_r = -side * math.sin(roll) + normal * math.cos(roll)
        w = widths[i]
        th = thick[i]
        # 6-point V-folded leaf cross-section with crisp central rib
        ring = [
            tuple(p + norm_r * (th * 0.85)),
            tuple(p + side_r * (w * 0.52) + norm_r * (th * 0.55)),
            tuple(p + side_r * w + norm_r * (th * 0.10)),
            tuple(p + side_r * (w * 0.45) - norm_r * (th * 0.55)),
            tuple(p - norm_r * (th * 0.90)),
            tuple(p - side_r * (w * 0.45) - norm_r * (th * 0.55)),
            tuple(p - side_r * w + norm_r * (th * 0.10)),
            tuple(p - side_r * (w * 0.52) + norm_r * (th * 0.55)),
        ]
        rings.append(ring)
    t_end = (pts[-1] - pts[-2]).normalized()
    pole_end = tuple(pts[-1] + t_end * 0.016)
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, pole_end=pole_end, smooth=False)


# ---------------------------------------------------------------------------
# Torso, Co-op uniform shirt, full bib apron, name badge, pocket props
# ---------------------------------------------------------------------------

# Slim, slightly hunched torso profile: (y, half_w, front_z, back_z)
TORSO_PROFILE = [
    (0.655, 0.130, 0.092, -0.094),  # trouser hip pelvis inside apron
    (0.715, 0.128, 0.096, -0.092),  # slim trouser waist
    (0.805, 0.134, 0.104, -0.092),  # waistband / tucked shirt line
    (0.905, 0.144, 0.114, -0.090),  # lower chest
    (1.005, 0.156, 0.122, -0.088),  # chest (leaning slightly forward)
    (1.068, 0.162, 0.118, -0.085),  # full upper chest / smooth shoulder root
    (1.105, 0.150, 0.111, -0.078),  # rounded shoulder crown
    (1.135, 0.124, 0.100, -0.066),  # natural trapezius slope
    (1.158, 0.088, 0.086, -0.044),  # shirt collar base
]


def _torso_point(y: float, angle: float, radial_pad: float = 0.0) -> Point:
    """Interpolated point on the torso shell at height `y` and azimuth `angle` (0 = +Z front)."""
    prof = TORSO_PROFILE
    if y <= prof[0][0]:
        _, hw, fz, bz = prof[0]
    elif y >= prof[-1][0]:
        _, hw, fz, bz = prof[-1]
    else:
        for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(prof, prof[1:], strict=False):
            if y0 <= y <= y1:
                t = (y - y0) / (y1 - y0)
                hw = w0 + (w1 - w0) * t
                fz = f0 + (f1 - f0) * t
                bz = b0 + (b1 - b0) * t
                break
        else:
            _, hw, fz, bz = prof[-1]
    zc = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s, c = math.sin(angle), math.cos(angle)
    # Softly squared chest/shoulders so fabric planes read cleanly under the toon ramp
    sq = 1.0 + 0.05 * (s * s * c * c)
    return ((hw + radial_pad) * sq * s, y, zc + (rz + radial_pad) * sq * c)


def build_torso(body: Body) -> None:
    """Crisp cream Co-op work shirt with open collar & crooked tie, full teal Co-op bib apron
    with cream trim, neck loop, knotted waist ties at back, front utility pocket stuffed with
    packing slip & red marker pen, and prominent upper-left Co-op name badge."""
    t_segs = 14
    shirt_rings = [
        [_torso_point(y, 2 * math.pi * i / t_segs) for i in range(t_segs)]
        for y, _, _, _ in TORSO_PROFILE
    ]
    add_loft(
        body,
        shirt_rings,
        "shirt",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.648, 0.0),
        pole_end=(0.0, 1.164, 0.022),
        smooth=True,
        row_parts={0: "trousers", 1: "trousers"},
    )

    # 1. Slightly rumpled open shirt collar wings + subtle front button placket
    collar_skin = blend((1.10, "chest"), (1.16, "neck"), soft=0.03)
    for sx in SIDES.values():
        col_o, col_i = [], []
        for y, pad in ((1.148, 0.012), (1.174, 0.008)):
            ro, ri = [], []
            for deg in (22.0, 58.0, 102.0, 148.0, 176.0):
                ang = math.radians(sx * deg)
                p_o = _torso_point(y, ang, radial_pad=pad)
                p_i = _torso_point(y, ang, radial_pad=0.001)
                ro.append(p_o)
                ri.append(p_i)
            col_o.append(ro)
            col_i.append(ri)
        add_solid_sheet(body, col_o, col_i, "shirt-trim", collar_skin, smooth=False)

    # Slightly crooked dark-green Co-op clip-on tie tucking cleanly behind the top of the apron bib!
    tie_skin = blend((0.98, "chest"), (1.15, "neck"), soft=0.03)
    add_chamfered_slab(
        body,
        Vector((0.002, 1.136, 0.110)),
        Euler((math.radians(-14.0), 0.0, math.radians(7.0)), "XYZ").to_matrix(),
        0.015,
        0.015,
        -0.007,
        0.007,
        "tie",
        tie_skin,
        chamfer=0.004,
    )
    add_chamfered_slab(
        body,
        Vector((0.006, 1.098, 0.118)),
        Euler((math.radians(-6.0), 0.0, math.radians(8.0)), "XYZ").to_matrix(),
        0.016,
        0.026,
        -0.005,
        0.005,
        "tie",
        tie_skin,
        chamfer=0.003,
    )

    # 2. Full Co-op teal bib apron:
    #    - Upper bib panel (y = 0.82 to 1.075) across front chest
    #    - Lower skirt wrapping smoothly round front & sides (y = 0.515 to 0.835),
    #      flaring gently away from thighs so walk/sit clips have zero clipping!
    bib_o, bib_i = [], []
    bib_rows = [
        (0.815, 58.0, 0.011),
        (0.895, 50.0, 0.012),
        (0.975, 42.0, 0.013),
        (1.045, 36.0, 0.014),
        (1.076, 33.0, 0.014),
    ]
    for y, max_deg, pad in bib_rows:
        ro, ri = [], []
        for k in range(7):
            u = -1.0 + 2.0 * k / 6.0
            ang = math.radians(u * max_deg)
            ro.append(_torso_point(y, ang, radial_pad=pad))
            ri.append(_torso_point(y, ang, radial_pad=pad - 0.008))
        bib_o.append(ro)
        bib_i.append(ri)
    add_solid_sheet(body, bib_o, bib_i, "apron", TORSO_SKIN, smooth=True)

    # Cream edging strip along top of bib
    trim_o, trim_i = [], []
    for y in (1.064, 1.080):
        ro, ri = [], []
        for k in range(7):
            u = -1.0 + 2.0 * k / 6.0
            ang = math.radians(u * 33.5)
            ro.append(_torso_point(y, ang, radial_pad=0.016))
            ri.append(_torso_point(y, ang, radial_pad=0.007))
        trim_o.append(ro)
        trim_i.append(ri)
    add_solid_sheet(body, trim_o, trim_i, "apron-trim", "chest", smooth=False)

    # Dark Co-op green apron neck loop rising cleanly from bib corners around the shirt collar
    neck_strap_skin = blend((1.05, "chest"), (1.14, "neck"), soft=0.03)
    strap_pts = [
        _torso_point(1.074, math.radians(-30.0), 0.015),
        _torso_point(1.132, math.radians(-58.0), 0.016),
        _torso_point(1.158, math.radians(-118.0), 0.015),
        _torso_point(1.156, math.radians(180.0), 0.014),
        _torso_point(1.158, math.radians(118.0), 0.015),
        _torso_point(1.132, math.radians(58.0), 0.016),
        _torso_point(1.074, math.radians(30.0), 0.015),
    ]
    add_curved_tube(
        body,
        strap_pts,
        [(0.0085, 0.0045)] * len(strap_pts),
        "apron-dark",
        neck_strap_skin,
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Apron lower skirt (y = 0.555 to 0.825): thigh-blended skinning (like bartender.py) so the
    # lower apron flows naturally over swinging thighs in walk and rests cleanly over the lap in sit!
    def skirt_skin(p: Vector) -> dict[str, float]:
        if p.y >= 0.785:
            t_sp = min(1.0, max(0.0, (p.y - 0.785) / 0.055))
            return {"hips": 1.0 - t_sp, "spine": t_sp} if t_sp > 0.01 else {"hips": 1.0}
        t_y = min(1.0, max(0.0, (0.725 - p.y) / 0.155))
        # Stronger thigh influence on the front face so knees never poke through in walk or sit
        front_bias = 0.65 + 0.35 * min(1.0, max(0.0, (p.z + 0.02) / 0.14))
        leg_w = min(0.92, 0.90 * t_y * front_bias)
        if leg_w <= 0.01:
            return {"hips": 1.0}
        s_l = min(1.0, max(0.0, (p.x + 0.045) / 0.09))
        s_r = 1.0 - s_l
        out = {"hips": 1.0 - leg_w}
        if leg_w * s_l > 0.01:
            out["thigh_l"] = leg_w * s_l
        if leg_w * s_r > 0.01:
            out["thigh_r"] = leg_w * s_r
        return out

    skirt_rows = [
        # (y, hw, fz, bz, max_deg)
        (0.555, 0.164, 0.144, -0.114, 102.0),
        (0.595, 0.159, 0.137, -0.110, 106.0),
        (0.655, 0.152, 0.128, -0.106, 110.0),
        (0.715, 0.146, 0.120, -0.103, 114.0),
        (0.775, 0.144, 0.116, -0.102, 116.0),
        (0.825, 0.146, 0.118, -0.103, 114.0),
    ]

    def _skirt_pt(hw: float, fz: float, bz: float, y: float, ang: float, pad: float = 0.0) -> Point:
        zc = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        s, c = math.sin(ang), math.cos(ang)
        return ((hw + pad) * s, y, zc + (rz + pad) * c)

    sk_o, sk_i = [], []
    for y, hw, fz, bz, mdeg in skirt_rows:
        ro, ri = [], []
        for k in range(11):
            u = -1.0 + 2.0 * k / 10.0
            ang = math.radians(u * mdeg)
            ro.append(_skirt_pt(hw, fz, bz, y, ang, 0.0))
            ri.append(_skirt_pt(hw, fz, bz, y, ang, -0.009))
        sk_o.append(ro)
        sk_i.append(ri)
    add_solid_sheet(body, sk_o, sk_i, "apron", skirt_skin, smooth=True)

    # Crisp cream bottom border on apron hem
    hem_o, hem_i = [], []
    for y, hw, fz, bz in ((0.546, 0.166, 0.146, -0.115), (0.568, 0.164, 0.144, -0.114)):
        ro, ri = [], []
        for k in range(11):
            u = -1.0 + 2.0 * k / 10.0
            ang = math.radians(u * 102.5)
            ro.append(_skirt_pt(hw, fz, bz, y, ang, 0.002))
            ri.append(_skirt_pt(hw, fz, bz, y, ang, -0.009))
        hem_o.append(ro)
        hem_i.append(ri)
    add_solid_sheet(body, hem_o, hem_i, "apron-trim", skirt_skin, smooth=False)

    # Dark Co-op green waist tie band wrapping all the way round waist + knotted bow tails at back!
    waist_skin = blend((0.77, "hips"), (0.83, "spine"), soft=0.03)
    w_segs = 16
    w_rings = [
        [_torso_point(y, 2 * math.pi * i / w_segs, radial_pad=0.017) for i in range(w_segs)]
        for y in (0.796, 0.824)
    ]
    add_loft(body, w_rings, "apron-dark", waist_skin, cap_start=True, cap_end=True, smooth=False)

    # Knot & two dangling waist-tie ribbons at the back (distinctive 360-degree turnaround detail!)
    add_ellipsoid(body, (0.0, 0.808, -0.112), (0.022, 0.016, 0.014), "apron-dark", waist_skin, u_segs=7, v_segs=4)
    for sx, x_end, y_end in ((-1, -0.052, 0.645), (1, 0.044, 0.665)):
        ribbon = [
            (sx * 0.010, 0.802, -0.115),
            (sx * 0.032, 0.742, -0.122),
            (x_end, y_end, -0.118),
        ]
        add_curved_tube(
            body,
            ribbon,
            [(0.010, 0.004), (0.012, 0.004), (0.009, 0.003)],
            "apron-dark",
            "hips",
            sides=4,
            up_hint=(0.0, 0.0, -1.0),
        )

    # 3. Front utility apron pocket (y = 0.625..0.742) + cream top welt + cheese-packing slip & red pen!
    pk_o, pk_i = [], []
    for y in (0.625, 0.682, 0.738):
        ro, ri = [], []
        for k in range(7):
            u = -1.0 + 2.0 * k / 6.0
            ang = math.radians(u * 40.0)
            ro.append(_skirt_pt(0.152, 0.128, -0.106, y, ang, 0.012))
            ri.append(_skirt_pt(0.152, 0.128, -0.106, y, ang, 0.001))
        pk_o.append(ro)
        pk_i.append(ri)
    add_solid_sheet(body, pk_o, pk_i, "apron-dark", skirt_skin, smooth=False)

    # Cream pocket trim lip
    pt_o, pt_i = [], []
    for y in (0.730, 0.744):
        ro, ri = [], []
        for k in range(7):
            u = -1.0 + 2.0 * k / 6.0
            ang = math.radians(u * 40.5)
            ro.append(_skirt_pt(0.152, 0.128, -0.106, y, ang, 0.015))
            ri.append(_skirt_pt(0.152, 0.128, -0.106, y, ang, 0.003))
        pt_o.append(ro)
        pt_i.append(ri)
    add_solid_sheet(body, pt_o, pt_i, "apron-trim", skirt_skin, smooth=False)

    # Sticking out of pocket: a slightly skewed cheese-order packing slip + chunky red marker pen!
    slip_o = Vector((-0.036, 0.766, 0.132))
    slip_r = Euler((math.radians(-6.0), math.radians(-14.0), math.radians(8.0)), "XYZ").to_matrix()
    add_chamfered_slab(body, slip_o, slip_r, 0.028, 0.034, -0.003, 0.003, "apron-trim", "hips", chamfer=0.002)
    for dy_l in (0.014, 0.004, -0.006):
        add_chamfered_slab(
            body,
            slip_o + slip_r @ Vector((0.0, dy_l, 0.004)),
            slip_r,
            0.019,
            0.0022,
            -0.001,
            0.0015,
            "ink",
            "hips",
            chamfer=0.0005,
        )
    # Red marker pen angled on the right side of the pocket
    add_curved_tube(
        body,
        [(0.044, 0.722, 0.130), (0.052, 0.788, 0.134)],
        [0.0065, 0.0062],
        "pen",
        "hips",
        sides=6,
        pole_end_extend=0.006,
    )
    add_curved_tube(
        body,
        [(0.049, 0.762, 0.140), (0.053, 0.786, 0.140)],
        [0.0025, 0.0025],
        "badge-gold",
        "hips",
        sides=4,
    )

    # 4. Prominent Co-op name badge pinned to upper-left chest (+X, clearly readable at 256 px!)
    bx, by, bz = _torso_point(0.992, math.radians(17.0), radial_pad=0.018)
    badge_origin = Vector((bx, by, bz))
    badge_rot = Euler((math.radians(-5.0), math.radians(16.0), math.radians(-2.0)), "XYZ").to_matrix()
    # Dark Co-op green backing frame
    add_chamfered_slab(body, badge_origin, badge_rot, 0.041, 0.022, -0.003, 0.004, "apron-dark", "chest", chamfer=0.004)
    # Cream name plaque
    add_chamfered_slab(body, badge_origin, badge_rot, 0.036, 0.017, 0.002, 0.007, "apron-trim", "chest", chamfer=0.003)
    # Gold Co-op logo square on the left side of badge
    add_chamfered_slab(
        body,
        badge_origin + badge_rot @ Vector((-0.021, 0.0, 0.008)),
        badge_rot,
        0.009,
        0.010,
        -0.001,
        0.0025,
        "badge-gold",
        "chest",
        chamfer=0.002,
    )
    # Two crisp ink text bars ("NAME / CO-OP") on the right side of badge
    for dy_b, w_b in ((0.0045, 0.016), (-0.0050, 0.012)):
        add_chamfered_slab(
            body,
            badge_origin + badge_rot @ Vector((0.008, dy_b, 0.008)),
            badge_rot,
            w_b,
            0.0026,
            -0.001,
            0.0020,
            "ink",
            "chest",
            chamfer=0.0006,
        )


# ---------------------------------------------------------------------------
# Frazzled celery stalk head, serrated leaf crown, stressed face + open mouth
# ---------------------------------------------------------------------------

HEAD_ORIGIN = (0.0, 1.215, 0.032)


def build_head(body: Body) -> None:
    """Unmistakable ribbed celery stalk head: slender neck stalk rising into a crescent-fluted
    pale-green celery stalk cranium with distinct vertical ribs around the sides/back, topped by
    a wildly frazzled, dishevelled crown of serrated celery fronds (including one drooping wilted
    sprig hanging over his brow!), plus a stressed face with full `face.ts` materials."""
    ox, oy, oz = HEAD_ORIGIN
    stalk_skin = blend((1.13, "chest"), (1.17, "neck"), (1.23, "head"), soft=0.030)

    # 1. Ribbed celery stalk head loft (y = 1.135 to 1.425)
    #    Deep crisp vertical celery ribs on sides & back, slightly flatter pale-heart face in front!
    #    (y, rx, rz, z_off, rib_depth)
    stations = [
        (1.135, 0.056, 0.054, oz - 0.006, 0.002),  # stalk neck tucked into shirt collar
        (1.185, 0.064, 0.062, oz - 0.002, 0.004),  # lower jaw / stalk pinch
        (1.235, 0.088, 0.080, oz + 0.004, 0.007),  # lower cheek flare (angular celery cross-section)
        (1.290, 0.095, 0.084, oz + 0.006, 0.008),  # mid face / cheekbones
        (1.345, 0.092, 0.082, oz + 0.005, 0.009),  # eye / brow level
        (1.392, 0.096, 0.078, oz + 0.002, 0.011),  # flaring ribbed celery top rim
        (1.425, 0.104, 0.074, oz - 0.002, 0.012),  # fluted celery crown cup
    ]
    segs = 18
    rings: list[list[Point]] = []
    for y, rx, rz, zc, r_amp in stations:
        r_pts = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs  # 0 = +Z front
            s, c = math.sin(ang), math.cos(ang)
            # Smooth front face (c > 0.45), strong characteristic celery stalk ribbing on sides & back!
            side_back = max(0.0, 1.0 - max(0.0, (c - 0.25) / 0.75))
            flute = 1.0 + (r_amp / rx) * math.cos(7.0 * ang) * side_back
            # Subtle crescent concavity on the very back like a real celery petiole!
            back_groove = -0.012 * max(0.0, -c - 0.55)
            r_pts.append((ox + rx * flute * s, y, zc + (rz * flute + back_groove) * c))
        rings.append(r_pts)

    head_faces = add_loft(
        body,
        rings,
        "celery-stalk",
        stalk_skin,
        cap_start=True,
        cap_end=True,
        pole_end=(ox, 1.430, oz - 0.002),
        smooth=False,
    )
    # Paint the smooth front face in lighter heart-of-celery cream-green, and upper/outer ribs in
    # deeper celery-rib sage so the ribbed celery anatomy reads immediately!
    face_slot = _ensure_slot(body, "celery-face")
    rib_slot = _ensure_slot(body, "celery-rib")
    for f in head_faces:
        c = gltf(f.calc_center_median())
        if c.z > oz + 0.042 and 1.195 < c.y < 1.385 and abs(c.x) < 0.076:
            f.material_index = face_slot
        elif c.y > 1.385 or c.z < oz - 0.050:
            f.material_index = rib_slot

    # Raised sculpted vertical celery stalk ribs running up the temples & back (bold silhouette ridges!)
    for rib_deg in (-145.0, -105.0, -68.0, 68.0, 105.0, 145.0):
        ang = math.radians(rib_deg)
        s, c = math.sin(ang), math.cos(ang)
        rib_pts = [
            (ox + 0.078 * s, 1.220, oz + 0.002 + 0.074 * c),
            (ox + 0.094 * s, 1.300, oz + 0.004 + 0.082 * c),
            (ox + 0.096 * s, 1.375, oz + 0.002 + 0.078 * c),
            (ox + 0.106 * s, 1.425, oz - 0.002 + 0.074 * c),
        ]
        add_curved_tube(
            body,
            rib_pts,
            [0.008, 0.011, 0.012, 0.010],
            "celery-rib",
            "head",
            sides=4,
            smooth=False,
            up_hint=(0.0, 1.0, 0.0),
        )

    # 2. Wildly frazzled, dishevelled crown of celery stalks & serrated leaf fronds!
    #    Asymmetric, splayed in all directions like stressed hair, reaching HEIGHT = 1.56 m,
    #    including one exhausted wilted sprig drooping forward-left over his brow!
    fronds = [
        # Tall frazzled central-right cowlick frond peaking at 1.558 m
        (
            [(0.012, 1.415, oz + 0.002), (0.022, 1.472, oz + 0.006), (0.036, 1.525, oz - 0.004), (0.054, 1.552, oz - 0.018)],
            [0.014, 0.034, 0.028, 0.010],
            [0.009, 0.008, 0.006, 0.003],
            "leaf-mid",
            -12.0,
        ),
        # Tall left jagged stressed frond shooting up-left
        (
            [(-0.020, 1.415, oz + 0.008), (-0.054, 1.476, oz + 0.014), (-0.098, 1.522, oz + 0.006), (-0.132, 1.536, oz - 0.010)],
            [0.014, 0.036, 0.030, 0.010],
            [0.009, 0.008, 0.006, 0.003],
            "leaf-dark",
            28.0,
        ),
        # Center-back spiky tufted celery leaf
        (
            [(-0.004, 1.415, oz - 0.024), (-0.014, 1.480, oz - 0.044), (-0.024, 1.532, oz - 0.068), (-0.030, 1.545, oz - 0.092)],
            [0.016, 0.038, 0.032, 0.012],
            [0.009, 0.008, 0.006, 0.003],
            "leaf-dark",
            5.0,
        ),
        # Wild splayed right-side frond jutting cheekily outward
        (
            [(0.052, 1.412, oz - 0.004), (0.104, 1.458, oz - 0.008), (0.156, 1.488, oz - 0.018), (0.194, 1.472, oz - 0.034)],
            [0.013, 0.032, 0.026, 0.009],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-tip",
            -42.0,
        ),
        # Wild splayed left-side frond (wider and slightly lower for asymmetric frazzled silhouette!)
        (
            [(-0.056, 1.410, oz - 0.008), (-0.112, 1.446, oz - 0.014), (-0.168, 1.464, oz - 0.026), (-0.204, 1.440, oz - 0.040)],
            [0.013, 0.032, 0.026, 0.009],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-mid",
            48.0,
        ),
        # Exhausted, wilted celery sprig flopping forward-right over his stressed forehead!
        (
            [(0.036, 1.416, oz + 0.034), (0.064, 1.448, oz + 0.072), (0.088, 1.432, oz + 0.104), (0.098, 1.396, oz + 0.118)],
            [0.011, 0.024, 0.022, 0.008],
            [0.007, 0.006, 0.005, 0.003],
            "leaf-tip",
            -25.0,
        ),
        # Back-right & back-left tufted fronds for rich rear silhouette
        (
            [(0.044, 1.410, oz - 0.038), (0.086, 1.466, oz - 0.064), (0.124, 1.498, oz - 0.088), (0.148, 1.484, oz - 0.110)],
            [0.013, 0.030, 0.024, 0.009],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-dark",
            -30.0,
        ),
        (
            [(-0.046, 1.410, oz - 0.036), (-0.090, 1.462, oz - 0.066), (-0.128, 1.490, oz - 0.094), (-0.152, 1.472, oz - 0.116)],
            [0.013, 0.030, 0.024, 0.009],
            [0.008, 0.007, 0.005, 0.003],
            "leaf-mid",
            32.0,
        ),
        # Short spiky front-left inner tuft
        (
            [(-0.010, 1.418, oz + 0.030), (-0.018, 1.466, oz + 0.056), (-0.028, 1.496, oz + 0.072)],
            [0.011, 0.024, 0.010],
            [0.007, 0.006, 0.003],
            "leaf-mid",
            12.0,
        ),
    ]
    for spine_pts, ws, ths, mat_name, roll_d in fronds:
        add_celery_frond(body, spine_pts, ws, ths, mat_name, "head", roll_deg=roll_d)

    # Small sculpted nose bump right between the eyes so side/3/4 profile has real character!
    add_curved_tube(
        body,
        [(0.0, 1.318, oz + 0.082), (0.0, 1.298, oz + 0.102), (0.0, 1.288, oz + 0.096)],
        [(0.011, 0.010), (0.013, 0.011), (0.010, 0.008)],
        "celery-stalk",
        "head",
        sides=6,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 3. Expressive stressed/frazzled face — full `face.ts` material set:
    #    `eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`
    for sx in SIDES.values():
        ex, ey, ez = sx * 0.038, 1.326, oz + 0.084
        yaw = sx * 16.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Slightly wide wired sclera (big readable eyes at 256 px!)
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0225, 0.0245, 0.0135),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Slightly smaller, caffeinated/stressed dark pupils
        p_c = eye_c + tx_vec * (-sx * 0.002) + up_vec * (-0.001) + fwd_vec * 0.0122
        add_ellipsoid(
            body,
            tuple(p_c),
            (0.0102, 0.0112, 0.0046),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Warm upper-left catchlight
        c_c = p_c + tx_vec * (-0.0038) + up_vec * 0.0042 + fwd_vec * 0.0032
        add_ellipsoid(
            body,
            tuple(c_c),
            (0.0038, 0.0038, 0.0022),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, yaw, 0.0),
        )

        # Slightly angled worried upper eyelid (higher on inner edge, lower on outer corner!)
        lid_o, lid_i = [], []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                # Inner edge (u*sx < 0) lifted higher, outer corner drooping slightly = anxious!
                slant = -0.0045 * (u * sx)
                edge_y = 0.0135 - 0.0042 * (u * u) + slant
                top_y = 0.0265 - 0.0045 * (u * u) + slant * 0.4
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0245 * (1.0 - 0.08 * row_t)
                dome_r2 = (lx / 0.026) ** 2 + (ly / 0.028) ** 2
                lz_surf = 0.0145 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0032)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0025)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Subtle overworked under-eye bag crescent (distinct material so blink morph doesn't squash it!)
        bag_pts = [
            tuple(eye_c + tx_vec * (-sx * 0.018) + up_vec * (-0.021) + fwd_vec * 0.007),
            tuple(eye_c + tx_vec * (sx * 0.000) + up_vec * (-0.026) + fwd_vec * 0.008),
            tuple(eye_c + tx_vec * (sx * 0.019) + up_vec * (-0.022) + fwd_vec * 0.005),
        ]
        add_curved_tube(body, bag_pts, [0.0028, 0.0036, 0.0026], "eye-bag", "head", sides=4)

        # Worried upturned inner brows (inner end high, outer end sloped down!)
        brow_pts = [
            tuple(eye_c + tx_vec * (-sx * 0.022) + up_vec * 0.036 + fwd_vec * 0.012),
            tuple(eye_c + tx_vec * (sx * 0.002) + up_vec * 0.032 + fwd_vec * 0.013),
            tuple(eye_c + tx_vec * (sx * 0.024) + up_vec * 0.023 + fwd_vec * 0.009),
        ]
        add_curved_tube(
            body,
            brow_pts,
            [(0.0044, 0.0052), (0.0048, 0.0056), (0.0038, 0.0044)],
            "brows",
            "head",
            sides=5,
        )

    # Anxious, slightly crooked downturned mouth line (reads stressed & overworked!)
    mouth_pts = [
        (-0.028, 1.248, oz + 0.080),
        (-0.014, 1.255, oz + 0.086),
        (0.000, 1.256, oz + 0.088),
        (0.014, 1.254, oz + 0.086),
        (0.028, 1.246, oz + 0.080),
    ]
    add_curved_tube(body, mouth_pts, [0.0022, 0.0030, 0.0032, 0.0030, 0.0022], "mouth", "head", sides=4)


def build_mouth_open(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Dedicated `face_mouth_open` node on `head`, matching the anxious celery face.
    Hidden while shut; `three3d/face.ts` shows and scales it up to 1.6x while talking."""
    oz = HEAD_ORIGIN[2]
    center = (0.0, 1.252, oz + 0.0875)
    rx, ry_top, ry_bot = 0.019, 0.010, 0.014
    segs = 12

    def outline(scale: float) -> list[tuple[float, float]]:
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            lx = scale * rx * ca
            ly = scale * (ry_top if sa >= 0 else ry_bot) * sa
            pts.append((lx, ly))
        return pts

    def front_z(lx: float, ly: float) -> float:
        return 0.0030 - 0.0042 * ((lx / rx) ** 2) - 0.0018 * ((ly / ry_bot) ** 2)

    bm = bmesh.new()
    inner = [bm.verts.new(blender((lx, ly, front_z(lx, ly)))) for lx, ly in outline(0.76)]
    rim = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.0012))) for lx, ly in outline(1.0)]
    back = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.014))) for lx, ly in outline(0.84)]
    f_pole = bm.verts.new(blender((0.0, 0.0, 0.0030)))
    b_pole = bm.verts.new(blender((0.0, 0.0, -0.016)))

    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((f_pole, inner[i], inner[j]))
        bm.faces.new((inner[i], rim[i], rim[j], inner[j]))
        bm.faces.new((rim[i], back[i], back[j], rim[j]))
        bm.faces.new((b_pole, back[j], back[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("face_mouth_open")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(materials["mouth-inside"])

    obj = bpy.data.objects.new("face_mouth_open", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = rig.object
    obj.parent_type = "BONE"
    obj.parent_bone = "head"
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(blender(center))
    return obj


# ---------------------------------------------------------------------------
# Arms, sculpted celery hands, trousers, and sensible work shoes
# ---------------------------------------------------------------------------


def build_arms_and_legs(body: Body) -> None:
    """Rolled-sleeve cream Co-op shirt arms -> slender pale-celery forearms -> sculpted celery
    hands with articulated thumb & fingers; charcoal work trousers; sensible brown work shoes
    with pale rubber soles strictly grounded at y = 0.000."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        hip, kn, an, _toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        u_bone, f_bone, h_bone = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # 1. Rolled-sleeve shirt upper arm -> cuff roll -> skinny celery forearm -> wrist
        arm_skin = blend(
            (0.0, h_bone),
            (wr.y - 0.008, f_bone),
            (el.y, u_bone),
            (sh.y + 0.012, "chest"),
            soft=0.045,
        )
        s_root = sh + Vector((-0.056 * sx, 0.006, 0.0))
        s_mid = sh + Vector((-0.014 * sx, 0.002, 0.001))
        s_cap = sh + Vector((0.016 * sx, -0.024, 0.002))
        sl_mid = sh.lerp(el, 0.44) + Vector((0.006 * sx, 0.0, 0.002))
        cuff_top = sh.lerp(el, 0.56) + Vector((0.004 * sx, 0.0, 0.002))
        cuff_bot = sh.lerp(el, 0.66) + Vector((0.002 * sx, 0.0, 0.002))
        elbow_p = el
        fore_mid = el.lerp(wr, 0.48)
        wrist_hi = el.lerp(wr, 0.88)
        wrist_lo = wr + Vector((0.0, -0.010, 0.002))

        arm_spine = [s_root, s_mid, s_cap, sl_mid, cuff_top, cuff_bot, elbow_p, fore_mid, wrist_hi, wrist_lo]
        arm_radii = [
            (0.054, 0.058),
            (0.056, 0.060),
            (0.052, 0.055),
            (0.049, 0.051),
            (0.052, 0.054),  # crisp rolled-up sleeve cuff bulge
            (0.036, 0.038),  # skinny celery forearm emerging from sleeve
            (0.032, 0.034),
            (0.029, 0.031),
            (0.025, 0.026),
            (0.023, 0.024),
        ]
        add_curved_tube(
            body,
            [tuple(p) for p in arm_spine],
            arm_radii,
            "shirt",
            arm_skin,
            sides=9,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={
                3: "shirt-trim",
                4: "shirt-trim",
                5: "celery-stalk",
                6: "celery-stalk",
                7: "celery-stalk",
                8: "celery-face",
                9: "celery-face",
            },
        )

        # 2. Sculpted slender celery hand: palm + curled mitten-group fingers + articulated thumb
        hand_skin = blend((0.0, h_bone), (wr.y - 0.005, f_bone), soft=0.018)
        palm_p = wr.lerp(tip, 0.44) + Vector((-0.003 * sx, 0.0, 0.003))
        knuckle_p = wr.lerp(tip, 0.72) + Vector((-0.007 * sx, 0.0, 0.006))
        finger_end = tip + Vector((-0.015 * sx, 0.008, 0.009))
        add_curved_tube(
            body,
            [tuple(wrist_lo), tuple(palm_p), tuple(knuckle_p), tuple(finger_end)],
            [(0.022, 0.022), (0.026, 0.019), (0.025, 0.016), (0.016, 0.010)],
            "celery-face",
            hand_skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.008,
        )
        # Articulated thumb on inner-front edge of palm
        th_root = palm_p + Vector((-0.014 * sx, 0.008, 0.014))
        th_mid = palm_p + Vector((-0.023 * sx, -0.008, 0.024))
        th_tip = palm_p + Vector((-0.021 * sx, -0.022, 0.026))
        add_curved_tube(
            body,
            [tuple(th_root), tuple(th_mid), tuple(th_tip)],
            [0.010, 0.0088, 0.0062],
            "celery-face",
            h_bone,
            sides=6,
            pole_end_extend=0.004,
        )

        # 3. Slim charcoal work trousers with crisp turned-up ankle cuff
        lx = hip.x
        leg_skin = blend(
            (0.0, foot_b),
            (an.y + 0.02, shin_b),
            (kn.y, thigh_b),
            (hip.y + 0.02, "hips"),
            soft=0.050,
        )
        leg_stations = [
            (0.675, hip.z, 0.064, 0.068),
            (0.565, hip.z + 0.004, 0.058, 0.062),
            (0.450, kn.z + 0.006, 0.052, 0.056),
            (0.355, kn.z + 0.006, 0.049, 0.053),
            (0.220, an.z + 0.004, 0.045, 0.048),
            (0.116, an.z, 0.044, 0.046),
            (0.088, an.z, 0.048, 0.050),  # turned-up cuff
            (0.072, an.z, 0.046, 0.048),
        ]
        l_segs = 10
        leg_rings = [
            [
                (lx + rx * math.sin(2 * math.pi * i / l_segs), y, zc + rz * math.cos(2 * math.pi * i / l_segs))
                for i in range(l_segs)
            ]
            for y, zc, rx, rz in leg_stations
        ]
        add_loft(
            body,
            leg_rings,
            "trousers",
            leg_skin,
            cap_start=True,
            cap_end=True,
            smooth=True,
            row_parts={5: "trouser-cuff", 6: "trouser-cuff"},
            flat_rows={5, 6},
        )

        # 4. Sensible worn brown shop-worker shoes with pale rubber sole grounded at y = 0.000
        bz = an.z
        sh_segs = 12
        shoe_stations = [
            (0.022, 0.050, bz + 0.148, bz - 0.058),
            (0.042, 0.052, bz + 0.144, bz - 0.060),
            (0.064, 0.048, bz + 0.112, bz - 0.056),
            (0.084, 0.044, bz + 0.068, bz - 0.050),
            (0.098, 0.040, bz + 0.044, bz - 0.044),
        ]
        shoe_rings = []
        for y, w, fz, bkz in shoe_stations:
            cz = 0.5 * (fz + bkz)
            rz = 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.94 + 0.08 * c)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            shoe_rings.append(ring)
        add_loft(body, shoe_rings, "shoes", foot_b, cap_start=True, cap_end=True, smooth=True)

        # Pale trainer-style sole + dark tread grounded strictly at y = 0.000
        sole_stations = [
            (0.000, 0.052, bz + 0.152, bz - 0.062),
            (0.008, 0.054, bz + 0.154, bz - 0.064),
            (0.024, 0.053, bz + 0.151, bz - 0.061),
        ]
        sole_rings = []
        for y, w, fz, bkz in sole_stations:
            cz = 0.5 * (fz + bkz)
            rz = 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.94 + 0.08 * c)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            sole_rings.append(ring)
        add_loft(
            body,
            sole_rings,
            "sole",
            foot_b,
            cap_start=True,
            cap_end=True,
            pole_start=(lx, 0.000, bz + 0.045),
            pole_end=(lx, 0.024, bz + 0.045),
            smooth=False,
            row_parts={0: "sole-tread"},
        )

        # Crisp tongue & 3 shoe-lace bars across instep
        for ly, lz, hw in ((0.082, bz + 0.066, 0.022), (0.068, bz + 0.088, 0.023), (0.054, bz + 0.108, 0.022)):
            add_curved_tube(
                body,
                [(lx - hw, ly, lz - 0.005), (lx, ly + 0.003, lz + 0.003), (lx + hw, ly, lz - 0.005)],
                [0.0032, 0.0038, 0.0032],
                "shoe-trim",
                foot_b,
                sides=4,
            )


def build_body(body: Body) -> None:
    build_torso(body)
    build_head(body)
    build_arms_and_legs(body)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("coop-worker", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("coop-worker-body", rig.object)
    mouth_open = build_mouth_open(rig, materials)
    anchors(rig, BIPED)
    # Brisk, slightly anxious hurried shop-worker walk & slightly ducked head posture!
    style = Style(stride=0.92, knee=0.95, waddle=1.8, head=(4.0, 0.0, 0.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        mouth_open.hide_render = True
        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="co-op",
            clips=("idle", "talk", "walk", "sit"),
        )


if __name__ == "__main__":
    main()
