"""The music shop's owner, Mr P. Ano: several round green peas stacked on top of each other inside
one long buttoned trench coat, like kids in a trench coat, so it reads as a single shopkeeper made
of peas. The top pea is his head with kindly expressive eyes, a warm smile, and small round brass
spectacles; stacked green peas peek out at the open split-pod collar and lapels in rich pod green
and from the wide hollow cuffed sleeves; and a subtle piano-key pocket square nods to his name.
About 1.40 m to the tip of his curled pea-stem crown.

    blender -b --factory-startup --python art/blender/shop-owner.py -- \\
        --out frontend/public/models/characters/shop-owner.glb \\
        [--previews docs/screenshots/blender/shop-owner]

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

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts:
# warm classic camel-khaki trench coat, rich botanical pod-green split-pod lapels & collar, and
# fresh garden-pea green peas that pop cleanly against the music shop's oak counter (#8A5A34) and
# deep dusk-blue wall (#2E3A52).
COLOURS = {
    "pea": "#7BA85A",          # fresh garden-pea green (warm-muted to fit STYLE.md)
    "pea-light": "#9EC278",    # tender pale inner-pod cradle & soft pea hilum accent
    "pea-shade": "#5E8646",    # deeper fresh pea green for soft upper eyelids & cheek dimples
    "pod": "#3E5E44",          # STYLE.md Leaf: split pea-pod shell collar, lapels & cuff trim
    "pod-stem": "#2F4A36",     # STYLE.md Stem: pod seam rim, inner collar shadow, brows, smile & legs
    "eyes": "#F4EFE6",         # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",       # deep ink pupils
    "eye-shine": "#FFE3A0",    # STYLE.md Bulb: warm upper-left catchlight
    "glasses": "#E3C58A",      # STYLE.md Sign gold: small round antique-brass spectacles & lapel pin
    "brass": "#C99A54",        # STYLE.md Lamp amber: belt buckle, cuff clasps & button rivets
    "coat": "#CBB38C",         # warm classic gabardine trench-coat khaki-tan
    "coat-trim": "#AE946F",    # richer khaki-taupe belt, storm flap, epaulettes, pockets & cuffs
    "coat-inner": "#62523F",   # deep warm shadowed trench interior inside cuffs & lower hem
    "buttons": "#4A3A30",      # dark walnut/horn double-breasted trench coat buttons
    "piano-white": "#E8E4DC",  # STYLE.md UI text: crisp ivory piano-key pocket square
    "piano-black": "#26272E",  # STYLE.md Slot: ebony piano keys on pocket square
    "shoes": "#6E4038",        # STYLE.md Brick: warm russet leather shopkeeper oxfords
    "shoe-trim": "#5A332D",    # STYLE.md Brick shade: oxford toe-cap & heel counter
    "shoe-sole": "#1C1D22",    # STYLE.md UI ground: sturdy dark rubber shoe soles
}

#: Metres, to the tip of the curled crown pea stem; the registry's `height` for character/shop-owner.
HEIGHT = 1.4

# Balanced, sturdy shopkeeper-in-a-trench-coat posture: high cozy trench shoulders cradling the
# stacked collar pea cleanly, gently rounded stacked-pea fullness inside a belted long A-line
# trench coat, wide cuffed sleeves clearing the hips, and sturdy stem legs in oxfords flat on y = 0.
BIPED = Biped(
    spine=(
        (0.0, 0.480, 0.000),  # hips (lower-mid trench coat)
        (0.0, 0.675, 0.006),  # spine (belted trench waist)
        (0.0, 0.875, 0.012),  # chest (upper coat & collar base)
        (0.0, 1.030, 0.018),  # neck (stacked collar pea level)
        (0.0, 1.110, 0.022),  # head (pivot directly beneath the top Head Pea)
        (0.0, 1.398, 0.018),  # crown (top of Head Pea & curled stem)
    ),
    arm=(
        (0.188, 0.985, 0.004),  # cozy high raglan trench shoulder
        (0.246, 0.785, -0.004), # relaxed elbow clearing belted coat skirt cleanly
        (0.244, 0.602, 0.028),  # wide trench coat cuff wrist
        (0.240, 0.506, 0.044),  # sleeve pea hand tip
    ),
    leg=(
        (0.076, 0.480, 0.000),  # hip
        (0.076, 0.260, 0.010),  # knee (inside lower coat skirt)
        (0.076, 0.078, -0.004), # ankle (visible stem leg below long coat hem)
        (0.076, 0.020, 0.128),  # oxford toe
    ),
    back=(0.0, 0.860, -0.180),
    hand=(0.240, 0.540, 0.038),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)


def smoothstep(edge0: float, edge1: float, val: float) -> float:
    t = max(0.0, min(1.0, (val - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def coat_skin(p: Vector) -> dict[str, float]:
    """Smooth trench-coat skinning: upper coat follows spine/chest, while the long lower coat
    skirt below the hips blends smoothly left/right onto thigh_l / thigh_r so walking and crouching
    swing the coat hem naturally with the legs with zero leg poke-through."""
    y = p.y
    if y >= 0.545:
        return TORSO_SKIN(p)
    leg_t = smoothstep(0.545, 0.240, y)
    side_l = smoothstep(-0.095, 0.095, p.x)
    side_r = 1.0 - side_l
    weights: dict[str, float] = {"hips": 1.0 - 0.84 * leg_t}
    if side_l > 1e-4:
        weights["thigh_l"] = 0.84 * leg_t * side_l
    if side_r > 1e-4:
        weights["thigh_r"] = 0.84 * leg_t * side_r
    return weights


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    """Evaluates `skin` once at `point` so a rigid pea, button, or buckle moves cleanly with its
    supporting surface without shearing or flattening."""
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


# Long buttoned classic A-line trench coat profile: (y, half_width, front_z, back_z)
COAT_PROFILE = [
    (0.205, 0.230, 0.172, -0.168),  # long flared A-line trench coat hem
    (0.295, 0.222, 0.174, -0.166),  # lower coat skirt (smooth walk bend ring)
    (0.395, 0.218, 0.181, -0.166),  # subtle lower-stack pea roundness
    (0.495, 0.222, 0.190, -0.170),  # cozy lower stacked-pea belly swell inside coat
    (0.610, 0.206, 0.176, -0.156),  # tapering smoothly into belted trench waist
    (0.715, 0.178, 0.152, -0.136),  # crisp belted trench waist cinch
    (0.800, 0.205, 0.182, -0.154),  # plump mid-stack pea swell puffing softly above belt
    (0.895, 0.214, 0.184, -0.156),  # broad cozy upper chest
    (0.978, 0.202, 0.164, -0.144),  # classic high raglan trench shoulders
    (1.036, 0.164, 0.132, -0.118),  # upper shoulder slope cradling Pea #2 closely
    (1.078, 0.124, 0.104, -0.096),  # snug collar neckline rim hugging Pea #2
]

# Vertical pea stack visible above & inside the open split-pod collar:
# Pea #1 (Head Pea): smooth plump garden pea with kindly spectacled shopkeeper face
HEAD_CENTER = (0.0, 1.236, 0.022)
HEAD_RADII = (0.146, 0.139, 0.142)

# Pea #2 (Collar Pea): stacked directly underneath Pea #1 inside the split-pod collar!
COLLAR_PEA_CENTER = (0.0, 1.024, 0.040)
COLLAR_PEA_RADII = (0.120, 0.110, 0.116)

# Pea #3 (Lower V-neck Pea): full matching-width round pea tucked right beneath Pea #2 so its
# smooth curved upper dome fills the lower pod-lapel V cleanly with zero peanut-pinch!
LOWER_COLLAR_PEA_CENTER = (0.0, 0.864, 0.064)
LOWER_COLLAR_PEA_RADII = (0.114, 0.102, 0.108)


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
    flat_rows: set[int] | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth closed tube through `rings` (each ring having equal length `n >= 3`)."""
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
    inner_part: str | None = None,
    rim_part: str | None = None,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Builds a watertight solid shell between outer and inner (rows x cols) grids."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        band_part = row_parts.get(r, part) if row_parts else part
        in_part = inner_part if inner_part is not None else band_part
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            fi = bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
            faces.extend((fo, fi))
            if band_part != part:
                face_band.append((fo, band_part))
            if in_part != part:
                face_band.append((fi, in_part))

    top_part = rim_part or (row_parts.get(0, part) if row_parts else part)
    bot_part = rim_part or (row_parts.get(rows - 2, part) if row_parts else part)
    for c in range(u_range):
        cn = (c + 1) % cols
        ft = bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn]))
        fb = bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c]))
        rim_faces.extend((ft, fb))
        if top_part != part:
            face_band.append((ft, top_part))
        if bot_part != part:
            face_band.append((fb, bot_part))

    if not close_u:
        for r in range(rows - 1):
            band_part = rim_part or (row_parts.get(r, part) if row_parts else part)
            fl = bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]))
            fr = bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1]))
            rim_faces.extend((fl, fr))
            if band_part != part:
                face_band.append((fl, band_part))
                face_band.append((fr, band_part))

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_band:
        f.material_index = _ensure_slot(body, bpart)
    for f in rim_faces:
        f.smooth = False
    return all_faces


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
    """Smooth oriented ellipsoid."""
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
        cap_start=True,
        cap_end=True,
        pole_start=xform(0.0, -ry, 0.0),
        pole_end=xform(0.0, ry, 0.0),
        smooth=smooth,
    )


def add_disc_button(
    body: Body,
    center: Point,
    radius: float,
    thickness: float,
    yaw_deg: float,
    part: str,
    skin: Skin | None,
    *,
    sides: int = 8,
) -> list[bmesh.types.BMFace]:
    """Crisp circular front-facing trench button (true round XY disc extruded along local Z)."""
    cx, cy, cz = center
    ry = math.radians(yaw_deg)
    cy_v, sy_v = math.cos(ry), math.sin(ry)

    def xf(lx: float, ly: float, lz: float) -> Point:
        return (cx + lx * cy_v + lz * sy_v, cy + ly, cz - lx * sy_v + lz * cy_v)

    hz = thickness * 0.5
    rings = [
        [xf(radius * math.cos(a), radius * math.sin(a), -hz) for a in (2 * math.pi * k / sides for k in range(sides))],
        [xf(radius * math.cos(a), radius * math.sin(a), hz) for a in (2 * math.pi * k / sides for k in range(sides))],
    ]
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=False,
        cap_end=True,
        pole_end=xf(0.0, 0.0, hz + thickness * 0.18),
        smooth=True,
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
    closed: bool = False,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
    pole_end_extend: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth (optionally elliptical or closed-loop) tube along a 3D polyline `spine`."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n = None

    for i, p in enumerate(pts):
        if closed:
            t_vec = (pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]).normalized()
        elif i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()

        if prev_n is None:
            ref = hint if abs(t_vec.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = (ref - t_vec * ref.dot(t_vec)).normalized()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-5:
                n_vec = Vector((1.0, 0.0, 0.0))
            n_vec.normalize()
        prev_n = n_vec
        b_vec = t_vec.cross(n_vec).normalized()

        r = radii[i]
        rn, rb = (r, r) if isinstance(r, (int, float)) else r
        rings.append([
            tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    if closed:
        rings.append(rings[0])
        return add_loft(
            body,
            rings,
            part,
            skin,
            cap_start=False,
            cap_end=False,
            smooth=smooth,
            row_parts=row_parts,
        )

    end_pole = (
        tuple(pts[-1] + (pts[-1] - pts[-2]).normalized() * pole_end_extend)
        if pole_end_extend > 0
        else None
    )
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        pole_end=end_pole,
        smooth=smooth,
        row_parts=row_parts,
    )


def sample_profile(
    profile: Sequence[tuple[float, float, float, float]], y: float
) -> tuple[float, float, float]:
    """Smoothly interpolates (half_width, front_z, back_z) along a 4-tuple profile."""
    if y <= profile[0][0]:
        _, w, fz, bz = profile[0]
        return w, fz, bz
    if y >= profile[-1][0]:
        _, w, fz, bz = profile[-1]
        return w, fz, bz
    for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(profile, profile[1:], strict=False):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t)
            return w0 + (w1 - w0) * t, f0 + (f1 - f0) * t, b0 + (b1 - b0) * t
    _, w, fz, bz = profile[-1]
    return w, fz, bz


def coat_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the long buttoned trench coat at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz = sample_profile(COAT_PROFILE, y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    sq = 1.0 + 0.025 * (s * s * c * c)
    return ((w * sq + offset) * s, y, cz + (rz * sq + offset) * c)


def head_pea_surface(theta_y: float, phi_elev: float, offset: float = 0.0) -> Point:
    """Point on the top Head Pea sphere given azimuth `theta_y` (0 = front +Z, +pi/2 = +X)
    and elevation `phi_elev` (-pi/2 = bottom, +pi/2 = top)."""
    cx, cy, cz = HEAD_CENTER
    rx, ry, rz = HEAD_RADII
    cp, sp = math.cos(phi_elev), math.sin(phi_elev)
    st, ct = math.sin(theta_y), math.cos(theta_y)
    return (
        cx + (rx + offset) * cp * st,
        cy + (ry + offset) * sp,
        cz + (rz + offset) * cp * ct,
    )


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    head_pea_and_face(body)
    collar_pea_stack(body)
    split_pod_collar_and_lapels(body)
    trench_coat_and_details(body)
    for side, x in SIDES.items():
        sleeve_and_peas(body, side, x)
        leg_and_oxford(body, side, x)


def head_pea_and_face(body: Body) -> None:
    """Top round green pea (Mr P. Ano's head) with silky circular silhouette, jaunty curly green
    pea-stem crown, kindly expressive eyes, warm shopkeeper smile, and small round brass spectacles."""
    cx, cy, cz = HEAD_CENTER
    rx, ry, rz = HEAD_RADII

    # 1. Butter-smooth plump round garden pea sphere
    add_ellipsoid(
        body,
        HEAD_CENTER,
        HEAD_RADII,
        "pea",
        "head",
        u_segs=20,
        v_segs=10,
        smooth=True,
    )

    # 2. Clean botanical crown calyx cup, tiny sepal leaf & bold curled pea-stem rising to ~1.40 m
    calyx_y = cy + ry - 0.005
    add_ellipsoid(
        body,
        (cx, calyx_y, cz - 0.006),
        (0.026, 0.010, 0.024),
        "pod",
        "head",
        u_segs=8,
        v_segs=3,
    )
    stem_pts = [
        (cx, calyx_y + 0.002, cz - 0.006),
        (cx + 0.003, calyx_y + 0.020, cz - 0.008),
        (cx + 0.016, calyx_y + 0.032, cz - 0.005),
        (cx + 0.032, calyx_y + 0.029, cz + 0.000),
        (cx + 0.036, calyx_y + 0.016, cz + 0.004),
    ]
    add_curved_tube(
        body,
        stem_pts,
        [0.0082, 0.0072, 0.0060, 0.0048, 0.0034],
        "pod-stem",
        "head",
        sides=4,
        pole_end_extend=0.002,
    )
    add_curved_tube(
        body,
        [
            (cx - 0.002, calyx_y + 0.010, cz - 0.007),
            (cx - 0.024, calyx_y + 0.018, cz - 0.004),
            (cx - 0.042, calyx_y + 0.013, cz + 0.001),
        ],
        [(0.0045, 0.007), (0.0055, 0.0115), (0.002, 0.003)],
        "pod",
        "head",
        sides=4,
        pole_end_extend=0.004,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 3. Expressive kindly eyes, soft upper pea-green lids, crisp dark-stem lashes & arched brows
    for x in SIDES.values():
        yaw = x * 19.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))

        ex = cx + x * 0.048
        ey = cy + 0.021
        ez = cz + 0.123
        eye_c = Vector((ex, ey, ez))

        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0245, 0.0265, 0.0165),
            "eyes",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        p_center = eye_c + tx_vec * (-x * 0.002) + up_vec * (-0.001) + fwd_vec * 0.0138
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0124, 0.0136, 0.0050),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        c_center = p_center + tx_vec * (-0.0040) + up_vec * 0.0044 + fwd_vec * 0.0038
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0038, 0.0038, 0.0024),
            "eye-shine",
            "head",
            u_segs=5,
            v_segs=2,
            rot_xyz=(-3.0, yaw, 0.0),
        )

        # Gentle curved upper eyelid in pea-shade
        lid_o, lid_i = [], []
        u_vals = (-1.0, -0.35, 0.35, 1.0)
        for row_t in (0.0, 1.0):
            ro, ri = [], []
            for u in u_vals:
                inward = -u * x
                edge_y = 0.0138 + 0.0022 * inward - 0.0068 * (u * u)
                top_y = 0.0265 - 0.0072 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0265 * (1.0 - 0.12 * row_t)
                dome_r2 = (lx / 0.028) ** 2 + (ly / 0.028) ** 2
                lz_s = 0.0170 * math.sqrt(max(0.08, 1.0 - min(0.92, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_s + 0.0032)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_s - 0.0025)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "pea-shade", "head", smooth=True)

        # Crisp dark-stem upper lash arc
        lash_pts = []
        for u in (-1.0, -0.45, 0.0, 0.45, 1.0):
            inward = -u * x
            ly = 0.0138 + 0.0022 * inward - 0.0068 * (u * u)
            lx = u * 0.0255
            lz = 0.0165 * math.sqrt(max(0.12, 1.0 - 0.65 * u * u)) + 0.0022
            lash_pts.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * lz))
        add_curved_tube(
            body, lash_pts, [0.0021, 0.0029, 0.0031, 0.0029, 0.0021], "pod-stem", "head", sides=3
        )

        # Warm arched expressive eyebrows hugging the upper pea brow
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            by = 0.0402 + 0.0036 * inward - 0.0088 * (u * u)
            bx = u * 0.0285
            bz = 0.0115 * math.sqrt(max(0.15, 1.0 - 0.55 * u * u)) + 0.002
            brow_pts.append(tuple(eye_c + tx_vec * bx + up_vec * by + fwd_vec * bz))
            r_scale = 1.0 - 0.28 * (u * u)
            brow_rads.append((0.0044 * r_scale, 0.0052 * r_scale))
        add_curved_tube(body, brow_pts, brow_rads, "pod-stem", "head", sides=3)

        # 4. Crisp small round antique-brass spectacles with curved temple hooks
        lens_c = Vector((cx + x * 0.050, cy + 0.017, cz + 0.144))
        rx_g, ry_g = 0.032, 0.031
        g_yaw = math.radians(x * 16.0)
        g_tx = Vector((math.cos(g_yaw), 0.0, -math.sin(g_yaw)))
        g_up = Vector((0.0, 1.0, 0.0))
        g_fwd = Vector((math.sin(g_yaw), 0.0, math.cos(g_yaw)))

        rim_pts = [
            tuple(lens_c + g_tx * (rx_g * math.cos(a)) + g_up * (ry_g * math.sin(a)))
            for a in (2 * math.pi * k / 12 for k in range(12))
        ]
        add_curved_tube(
            body,
            rim_pts,
            [0.0042] * len(rim_pts),
            "glasses",
            "head",
            sides=3,
            closed=True,
            up_hint=tuple(g_fwd),
        )
        outer_hinge = lens_c + g_tx * (x * rx_g) + g_up * 0.002
        temple_mid = head_pea_surface(x * math.radians(52.0), math.radians(8.0), 0.004)
        temple_back = head_pea_surface(x * math.radians(84.0), math.radians(9.0), 0.003)
        temple_hook = head_pea_surface(x * math.radians(104.0), math.radians(-8.0), 0.001)
        add_curved_tube(
            body,
            [tuple(outer_hinge), temple_mid, temple_back, temple_hook],
            [0.0030, 0.0025, 0.0023, 0.0019],
            "glasses",
            "head",
            sides=3,
            up_hint=(0.0, 1.0, 0.0),
        )

    # Arched antique-brass spectacles bridge
    bridge_pts = [
        (cx - 0.020, cy + 0.020, cz + 0.150),
        (cx - 0.010, cy + 0.026, cz + 0.155),
        (cx + 0.000, cy + 0.028, cz + 0.156),
        (cx + 0.010, cy + 0.026, cz + 0.155),
        (cx + 0.020, cy + 0.020, cz + 0.150),
    ]
    add_curved_tube(body, bridge_pts, [0.0038] * len(bridge_pts), "glasses", "head", sides=3)

    # 5. Subtle smooth pea button nose beneath spectacles bridge + warm broad shopkeeper smile
    add_ellipsoid(
        body,
        (cx, cy - 0.004, cz + 0.143),
        (0.012, 0.0095, 0.010),
        "pea",
        "head",
        u_segs=6,
        v_segs=4,
    )
    smile_pts = [
        head_pea_surface(math.radians(-27.0), math.radians(-16.5), 0.0015),
        head_pea_surface(math.radians(-13.5), math.radians(-24.2), 0.0024),
        head_pea_surface(math.radians(0.0), math.radians(-26.5), 0.0028),
        head_pea_surface(math.radians(13.5), math.radians(-24.2), 0.0024),
        head_pea_surface(math.radians(27.0), math.radians(-16.5), 0.0015),
    ]
    add_curved_tube(
        body,
        smile_pts,
        [0.0024, 0.0040, 0.0044, 0.0040, 0.0024],
        "pod-stem",
        "head",
        sides=3,
    )
    for sx in (-1, 1):
        d_pt = head_pea_surface(math.radians(sx * 29.0), math.radians(-14.5), 0.001)
        add_ellipsoid(
            body, d_pt, (0.0044, 0.0064, 0.003), "pea-shade", "head", u_segs=5, v_segs=2
        )


def collar_pea_stack(body: Body) -> None:
    """Clean vertical pea-pod stack nestled snugly inside the high trench-coat shoulders and open
    split-pod collar: Pea #2 stacked directly underneath Mr P. Ano's head, with Pea #3's full-width
    rounded green dome peeking cleanly in the lower pod-lapel V right above the coat buttons!"""
    # Pea #2: main stacked collar pea right beneath Pea #1
    pea2_skin = rigid_skin_at(blend((0.0, "chest"), (1.03, "neck"), soft=0.05), COLLAR_PEA_CENTER)
    add_ellipsoid(
        body,
        COLLAR_PEA_CENTER,
        COLLAR_PEA_RADII,
        "pea",
        pea2_skin,
        u_segs=14,
        v_segs=8,
        smooth=True,
    )
    # Flush glossy botanical hilum accent on Pea #2 (never bumps the side profile!)
    cx2, cy2, cz2 = COLLAR_PEA_CENTER
    add_ellipsoid(
        body,
        (cx2 - 0.028, cy2 + 0.012, cz2 + 0.107),
        (0.014, 0.008, 0.0035),
        "pea-light",
        pea2_skin,
        u_segs=6,
        v_segs=2,
        rot_xyz=(0.0, -16.0, 12.0),
    )

    # Pea #3: full-width matching round green pea directly below Pea #2 filling the lower collar V
    pea3_skin = rigid_skin_at(TORSO_SKIN, LOWER_COLLAR_PEA_CENTER)
    add_ellipsoid(
        body,
        LOWER_COLLAR_PEA_CENTER,
        LOWER_COLLAR_PEA_RADII,
        "pea",
        pea3_skin,
        u_segs=12,
        v_segs=6,
        smooth=True,
    )


def split_pod_collar_and_lapels(body: Body) -> None:
    """Sculpted split pea-pod shell in rich botanical pod green (`pod` #3E5E44) forming:
      1. A gracefully curved upturned pod collar wrapping smoothly around the high coat shoulders
         and back of the neck (dark `pod` outside, soft pale `pea-light` inner cradle behind Pea #2,
         crisp rolled `pod-stem` top rim).
      2. Twin organically curved split pea-pod lapels seamlessly fused to the collar notch and
         tucked snugly over the coat V-neck rim so ZERO raw khaki strip peeks inside the collar."""
    collar_skin = blend((0.0, "chest"), (1.04, "neck"), soft=0.05)

    # ------------------------------------------------------------------
    # Part 1: Curved upturned split-pod back/side collar (ang -62° -> 180° -> +62°)
    # Matches outer junction with Part 2 cleanly at y_top = 1.076, off_top = 0.026!
    # ------------------------------------------------------------------
    back_angles = [-62.0, -90.0, -122.0, -152.0, 180.0, 152.0, 122.0, 90.0, 62.0]
    c_outer: list[list[Point]] = []
    c_inner: list[list[Point]] = []
    back_rim: list[Point] = []
    c_thick = 0.013

    for deg in back_angles:
        ang = math.radians(deg)
        back_t = smoothstep(62.0, 180.0, abs(deg))
        y_bot = 1.032 + 0.026 * back_t
        y_top = 1.076 + 0.090 * (back_t ** 0.72)
        off_bot = 0.004
        off_top = 0.026 + 0.028 * (back_t ** 0.85)
        rad_dir = Vector((math.sin(ang), 0.10, math.cos(ang))).normalized()

        ro: list[Point] = []
        ri: list[Point] = []
        for iv in range(3):
            v = iv / 2.0
            y_v = y_bot + (y_top - y_bot) * v
            off_v = off_bot + (off_top - off_bot) * (v ** 1.10)
            cup = 0.008 * math.sin(v * math.pi)
            pt = Vector(coat_surface_point(y_v, ang, off_v + cup))
            ro.append(tuple(pt + rad_dir * (c_thick * 0.55)))
            ri.append(tuple(pt - rad_dir * (c_thick * 0.45)))
        c_outer.append(ro)
        c_inner.append(ri)
        back_rim.append(tuple(Vector(ro[-1])))

    add_solid_sheet(
        body,
        c_outer,
        c_inner,
        "pod",
        collar_skin,
        smooth=True,
        inner_part="pea-light",
        rim_part="pod-stem",
    )
    add_curved_tube(
        body,
        back_rim,
        [0.0052, 0.0064, 0.0072, 0.0076, 0.0078, 0.0076, 0.0072, 0.0064, 0.0052],
        "pod-stem",
        collar_skin,
        sides=3,
        up_hint=(0.0, 1.0, 0.0),
    )

    # ------------------------------------------------------------------
    # Part 2: Twin bold folded split-pod chest lapels in rich `pod` green!
    # ------------------------------------------------------------------
    for x in SIDES.values():
        lapel_stations = [
            # (y_in, ang_in_deg, off_in, y_out, ang_out_deg, off_out, arch_lift)
            (1.036, 62.0, -0.004, 1.076, 72.0, 0.026, 0.004),  # fuses smoothly into back collar!
            (1.008, 47.0, -0.004, 1.036, 68.0, 0.030, 0.009),  # notched upper pod lapel flare
            (0.968, 33.0, -0.004, 0.984, 63.0, 0.033, 0.012),  # wide curved pod-shell peak
            (0.922, 22.0, -0.003, 0.926, 52.0, 0.029, 0.011),  # graceful pod-blade belly
            (0.880, 13.0, -0.002, 0.878, 36.0, 0.022, 0.007),  # snug V-notch framing Pea #3
            (0.850, 3.5,   0.004, 0.848, 15.0, 0.016, 0.003),  # crisp pointed tip at coat placket
        ]
        lo: list[list[Point]] = []
        li: list[list[Point]] = []
        outer_rim_pts: list[Point] = []
        inner_fold_pts: list[Point] = []
        l_thick = 0.011

        for yi, ai_d, oi, yo, ao_d, oo, arch in lapel_stations:
            ai = x * math.radians(ai_d)
            ao = x * math.radians(ao_d)
            p_in = Vector(coat_surface_point(yi, ai, oi))
            p_out = Vector(coat_surface_point(yo, ao, oo))
            mid_ang = 0.5 * (ai + ao)
            n_surf = Vector((math.sin(mid_ang), 0.14, math.cos(mid_ang))).normalized()

            ro: list[Point] = []
            ri: list[Point] = []
            for iu in range(3):
                u = iu / 2.0
                cup = arch * math.sin(u * math.pi)
                pt = p_in.lerp(p_out, u) + n_surf * cup
                ro.append(tuple(pt + n_surf * (l_thick * 0.65)))
                ri.append(tuple(pt - n_surf * (l_thick * 0.35)))
            if x < 0:
                ro.reverse()
                ri.reverse()
            lo.append(ro)
            li.append(ri)
            outer_rim_pts.append(tuple(p_out + n_surf * (l_thick * 0.55)))
            inner_fold_pts.append(tuple(p_in + n_surf * (l_thick * 0.72)))

        add_solid_sheet(
            body,
            lo,
            li,
            "pod",
            collar_skin,
            smooth=True,
            inner_part="pod",
            rim_part="pod-stem",
        )
        add_curved_tube(
            body,
            outer_rim_pts,
            [0.0052, 0.0064, 0.0068, 0.0062, 0.0052, 0.0038],
            "pod-stem",
            collar_skin,
            sides=3,
            up_hint=(0.0, 0.0, 1.0),
        )
        add_curved_tube(
            body,
            inner_fold_pts,
            [0.0032, 0.0040, 0.0042, 0.0038, 0.0032, 0.0024],
            "pea-light",
            collar_skin,
            sides=3,
            up_hint=(0.0, 0.0, 1.0),
        )

    # Gleaming antique-brass eighth-note lapel pin shining boldly against his left dark-pod lapel!
    pin_base = Vector(coat_surface_point(0.935, math.radians(39.0), 0.044))
    add_ellipsoid(
        body,
        tuple(pin_base),
        (0.0115, 0.0085, 0.0055),
        "glasses",
        "chest",
        u_segs=6,
        v_segs=3,
        rot_xyz=(0.0, 34.0, 18.0),
    )
    add_curved_tube(
        body,
        [
            tuple(pin_base + Vector((0.007, 0.002, 0.001))),
            tuple(pin_base + Vector((0.007, 0.030, 0.001))),
            tuple(pin_base + Vector((0.021, 0.024, -0.006))),
        ],
        [0.0030, 0.0030, 0.0025],
        "glasses",
        "chest",
        sides=3,
    )


def trench_coat_and_details(body: Body) -> None:
    """Classic long double-breasted warm camel-khaki trench coat: A-line skirt down to mid-shin,
    twin columns of true circular walnut-horn buttons, buckled waist belt with keeper loops & flush
    hanging belt tail, tailored right-chest storm gun-flap buttoned to the top right button,
    shoulder epaulettes, back storm capelet, angled hip pockets, and piano-key pocket square."""
    # 1. Main long trench coat body (y = 0.205 .. 1.078), watertight with dark-pod inner collar cap
    segs = 16
    coat_rings: list[list[Point]] = []
    for y, _, _, _ in COAT_PROFILE:
        ring_pts = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            front_c = max(0.0, math.cos(ang))
            v_scoop_y = 0.0
            v_scoop_off = 0.0
            if y > 0.855 and front_c > 0.56:
                t_top = smoothstep(0.855, 1.078, y)
                t_front = smoothstep(0.56, 1.0, front_c)
                v_scoop_y = -0.222 * t_top * (t_front ** 1.15)
                v_scoop_off = -0.024 * t_top * t_front
            ring_pts.append(coat_surface_point(y + v_scoop_y, ang, v_scoop_off))
        coat_rings.append(ring_pts)

    hem_inner = [coat_surface_point(0.212, 2 * math.pi * i / segs, -0.016) for i in range(segs)]
    hem_deep = [coat_surface_point(0.300, 2 * math.pi * i / segs, -0.028) for i in range(segs)]
    all_rings = [hem_deep, hem_inner] + coat_rings
    add_loft(
        body,
        all_rings,
        "coat",
        coat_skin,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.340, 0.002),
        pole_end=(0.0, 0.990, -0.008),
        smooth=True,
        row_parts={
            -1: "coat-inner",
            0: "coat-inner",
            1: "coat-trim",
            len(all_rings) - 2: "pod-stem",
            len(all_rings) - 1: "pod-stem",
        },
    )

    # 2. Classic double-breasted overlapping front trench coat panel aligned flush with hem
    ov_ys = [0.205, 0.320, 0.455, 0.600, 0.715, 0.856]
    ovo, ovi = [], []
    for y in ov_ys:
        ro, ri = [], []
        for u_ang in (-16.0, -5.5, 5.5, 16.0):
            ang = math.radians(u_ang)
            ro.append(coat_surface_point(y, ang, 0.0070))
            ri.append(coat_surface_point(y, ang, -0.002))
        ovo.append(ro)
        ovi.append(ri)
    add_solid_sheet(body, ovo, ovi, "coat", coat_skin, smooth=True, rim_part="coat-trim")

    seam_pts = [coat_surface_point(y, math.radians(-15.8), 0.0082) for y in ov_ys]
    add_curved_tube(body, seam_pts, [0.0024] * len(seam_pts), "coat-trim", coat_skin, sides=3)

    # Double-breasted columns of crisp round walnut-horn buttons (2 x 4 = 8 buttons)
    for by in (0.818, 0.618, 0.480, 0.342):
        for b_deg in (-9.8, 9.8):
            b_pt = coat_surface_point(by, math.radians(b_deg), 0.0125)
            b_skin = rigid_skin_at(coat_skin, b_pt)
            add_disc_button(body, b_pt, 0.0135, 0.0075, b_deg, "buttons", b_skin, sides=8)
            b_dot = coat_surface_point(by, math.radians(b_deg), 0.0165)
            add_disc_button(body, b_dot, 0.0040, 0.0030, b_deg, "brass", b_skin, sides=4)

    # 3. Classic belted trench waist belt (360° strap + brass buckle + keeper loops + flush tail)
    n_belt = 16
    bo, bi = [], []
    for y in (0.690, 0.715, 0.740):
        bulge = 0.0030 if y == 0.715 else 0.0
        ro, ri = [], []
        for iu in range(n_belt):
            ang = 2 * math.pi * iu / n_belt
            ro.append(coat_surface_point(y, ang, 0.0155 + bulge))
            ri.append(coat_surface_point(y, ang, 0.000))
        bo.append(ro)
        bi.append(ri)
    add_solid_sheet(body, bo, bi, "coat-trim", coat_skin, smooth=True, close_u=True)

    for loop_deg in (-62.0, 62.0, 152.0, -152.0):
        lp_pts = [
            coat_surface_point(0.684, math.radians(loop_deg), 0.017),
            coat_surface_point(0.715, math.radians(loop_deg), 0.021),
            coat_surface_point(0.746, math.radians(loop_deg), 0.017),
        ]
        add_curved_tube(
            body, lp_pts, [(0.0058, 0.0034)] * 3, "coat", coat_skin, sides=3, up_hint=(0.0, 0.0, 1.0)
        )

    # Prominent antique-brass trench belt buckle
    buck_c = Vector(coat_surface_point(0.715, math.radians(-0.5), 0.0205))
    buck_skin = rigid_skin_at(coat_skin, tuple(buck_c))
    bw, bh = 0.028, 0.030
    buck_ring = [
        tuple(buck_c + Vector((-bw, -bh, 0.0))),
        tuple(buck_c + Vector((bw, -bh, 0.0))),
        tuple(buck_c + Vector((bw, bh, 0.0))),
        tuple(buck_c + Vector((-bw, bh, 0.0))),
    ]
    add_curved_tube(
        body, buck_ring, [0.0058] * 4, "brass", buck_skin, sides=4, closed=True, smooth=False
    )
    add_curved_tube(
        body,
        [tuple(buck_c + Vector((bw - 0.003, 0.0, 0.002))), tuple(buck_c + Vector((-bw + 0.005, 0.0, 0.002)))],
        [0.0034, 0.0030],
        "brass",
        buck_skin,
        sides=3,
    )
    # Tucked hanging belt end lying neatly flush against the coat skirt to his right of the buttons
    tail_o, tail_i = [], []
    for yt, lift in ((0.712, 0.0185), (0.645, 0.0145), (0.578, 0.0125)):
        ro, ri = [], []
        for deg in (-31.0, -25.0, -19.0):
            ro.append(coat_surface_point(yt, math.radians(deg), lift))
            ri.append(coat_surface_point(yt, math.radians(deg), lift - 0.0065))
        tail_o.append(ro)
        tail_i.append(ri)
    add_solid_sheet(body, tail_o, tail_i, "coat-trim", coat_skin, smooth=True)

    # 4. Authentic tailored right-chest trench storm gun-flap sweeping cleanly to top-right button
    gf_rows = [
        (0.798, 0.806, -56.0, -9.0,  0.0110),
        (0.865, 0.842, -59.0, -14.0, 0.0108),
        (0.942, 0.885, -62.0, -34.0, 0.0102),
    ]
    gfo, gfi = [], []
    for yo, yi, ao, ai, lift in gf_rows:
        ro, ri = [], []
        for iu in range(3):
            u = iu / 2.0
            y_p = yo + (yi - yo) * u
            ang = math.radians(ao + (ai - ao) * u)
            ro.append(coat_surface_point(y_p, ang, lift))
            ri.append(coat_surface_point(y_p, ang, lift - 0.0065))
        gfo.append(ro)
        gfi.append(ri)
    add_solid_sheet(body, gfo, gfi, "coat-trim", TORSO_SKIN, smooth=True)

    # 5. Back storm-yoke capelet (matches COAT_PROFILE shoulder curvature with zero poke-through!)
    yoke_ys = [0.815, 0.900, 0.978, 1.045]
    yo, yi = [], []
    for iy, y in enumerate(yoke_ys):
        t_up = iy / (len(yoke_ys) - 1)
        span_deg = 80.0 - 12.0 * t_up
        ro, ri = [], []
        for iu in range(6):
            u = -1.0 + 2.0 * iu / 5
            ang = math.pi + math.radians(u * span_deg)
            drop = -0.020 * (1.0 - t_up) * (1.0 - u * u)
            lift = 0.0155 - 0.004 * t_up
            ro.append(coat_surface_point(y + drop, ang, lift))
            ri.append(coat_surface_point(y + drop, ang, lift - 0.008))
        yo.append(ro)
        yi.append(ri)
    add_solid_sheet(body, yo, yi, "coat-trim", TORSO_SKIN, smooth=True)

    bv_pts = [coat_surface_point(y, math.pi, 0.005) for y in (0.205, 0.300, 0.395, 0.490)]
    add_curved_tube(body, bv_pts, [(0.004, 0.009)] * 4, "coat-trim", coat_skin, sides=3)

    # 6. Shoulder epaulettes with dark horn buttons
    for x in SIDES.values():
        ep_pts = [
            coat_surface_point(1.042, x * math.radians(82.0), 0.011),
            coat_surface_point(1.015, x * math.radians(86.0), 0.013),
            coat_surface_point(0.985, x * math.radians(90.0), 0.013),
        ]
        add_curved_tube(
            body,
            ep_pts,
            [(0.015, 0.005), (0.017, 0.005), (0.014, 0.004)],
            "coat-trim",
            "chest",
            sides=4,
            up_hint=(x, 0.5, 0.0),
        )
        ep_btn = coat_surface_point(1.035, x * math.radians(82.0), 0.017)
        add_ellipsoid(body, ep_btn, (0.0068, 0.0068, 0.0045), "buttons", "chest", u_segs=6, v_segs=2)

    # 7. Left-chest breast welt pocket with crisp ivory-and-ebony PIANO-KEY pocket square ("Mr P. Ano"!)
    pk_ys = [0.790, 0.810]
    pko, pki = [], []
    for y in pk_ys:
        ro, ri = [], []
        for deg in (24.0, 36.5, 49.0):
            ro.append(coat_surface_point(y, math.radians(deg), 0.0145))
            ri.append(coat_surface_point(y, math.radians(deg), 0.002))
        pko.append(ro)
        pki.append(ri)
    add_solid_sheet(body, pko, pki, "coat-trim", "chest", smooth=False)

    hq_o, hq_i = [], []
    for y, tilt in ((0.806, 0.0), (0.840, 1.0)):
        ro, ri = [], []
        for deg in (26.0, 36.5, 47.0):
            ro.append(coat_surface_point(y + 0.003 * tilt * (deg - 36.5) / 10.0, math.radians(deg), 0.0135 + 0.0025 * tilt))
            ri.append(coat_surface_point(y + 0.003 * tilt * (deg - 36.5) / 10.0, math.radians(deg), 0.0085 + 0.002 * tilt))
        hq_o.append(ro)
        hq_i.append(ri)
    add_solid_sheet(body, hq_o, hq_i, "piano-white", "chest", smooth=False)

    for key_deg in (29.2, 33.4, 41.8):
        k_bot = coat_surface_point(0.819, math.radians(key_deg), 0.0168)
        k_top = coat_surface_point(0.839, math.radians(key_deg), 0.0174)
        add_curved_tube(
            body, [k_bot, k_top], [(0.0030, 0.0018), (0.0030, 0.0018)], "piano-black", "chest", sides=3
        )

    # 8. Tailored angled hip pocket flaps on both sides of the lower trench coat
    for x in SIDES.values():
        fp_o, fp_i = [], []
        for row_i, dy in enumerate((-0.020, 0.002, 0.022)):
            ro, ri = [], []
            for u in (-1.0, 0.0, 1.0):
                ang = x * math.radians(46.0 + u * 15.0)
                y_p = 0.562 + dy - 0.010 * u
                lift = 0.0140 if row_i == 0 else 0.0120
                ro.append(coat_surface_point(y_p, ang, lift))
                ri.append(coat_surface_point(y_p, ang, lift - 0.008))
            fp_o.append(ro)
            fp_i.append(ri)
        add_solid_sheet(body, fp_o, fp_i, "coat-trim", coat_skin, smooth=True)


def sleeve_and_peas(body: Body, side: str, x: int) -> None:
    """Tailored long trench-coat sleeve with a true recessed hollow pod-lined cuff opening, flush
    belted cuff strap, and plump round green peas peeking cleanly out from inside the sleeve!"""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    arm_skin = blend(
        (0.0, h_bone),
        (wrist.y - 0.02, f_bone),
        (elbow.y, u_bone),
        (shoulder.y + 0.018, "chest"),
        soft=0.055,
    )

    # 1. Gracefully curved raglan trench-coat sleeve with crisp rolled pod-green cuff lip folding
    #    cleanly inside into a dark hollow sleeve cavity (zero brown sliver on back cuff lip!)
    cuff_end = wrist + Vector((0.0, -0.008, 0.004))
    cuff_lip = cuff_end + Vector((0.0, -0.012, 0.003))
    cuff_in_lip = cuff_lip + Vector((0.0, 0.003, 0.000))
    cuff_recess = wrist + Vector((0.0, 0.020, -0.002))
    sleeve_spine = [
        tuple(shoulder + Vector((-0.050 * x, 0.006, 0.0))),
        tuple(shoulder + Vector((-0.006 * x, -0.004, 0.0))),
        tuple(shoulder.lerp(elbow, 0.48) + Vector((0.008 * x, 0.0, -0.002))),
        tuple(elbow),
        tuple(wrist + Vector((0.0, 0.020, -0.002))),
        tuple(cuff_end),
        tuple(cuff_lip),
        tuple(cuff_in_lip),
        tuple(cuff_recess),
    ]
    add_curved_tube(
        body,
        sleeve_spine,
        [0.055, 0.065, 0.060, 0.056, 0.059, 0.066, 0.066, 0.058, 0.046],
        "coat",
        arm_skin,
        sides=10,
        smooth=True,
        row_parts={5: "pod", 6: "pod", 7: "coat-inner", 8: "coat-inner"},
    )

    # 2. Sleek flush trench-coat cuff strap & compact brass clasp (matching sleeve sides=10!)
    cuff_band_top = wrist + Vector((0.0, 0.025, -0.003))
    cuff_band_mid = wrist + Vector((0.0, 0.011, 0.000))
    cuff_band_bot = wrist + Vector((0.0, -0.003, 0.003))
    add_curved_tube(
        body,
        [tuple(cuff_band_top), tuple(cuff_band_mid), tuple(cuff_band_bot)],
        [0.063, 0.066, 0.065],
        "coat-trim",
        arm_skin,
        sides=10,
        smooth=True,
    )
    stud_pt = cuff_band_mid + Vector((x * 0.052, 0.0, 0.036))
    add_ellipsoid(
        body, tuple(stud_pt), (0.0075, 0.0075, 0.0055), "brass", f_bone, u_segs=6, v_segs=2,
        rot_xyz=(0.0, x * 52.0, 0.0),
    )

    # 3. Plump round green peas peeking cleanly out from INSIDE both hollow coat cuffs!
    main_pea_c = wrist.lerp(tip, 0.62) + Vector((-0.006 * x, -0.006, 0.004))
    add_ellipsoid(
        body,
        tuple(main_pea_c),
        (0.046, 0.046, 0.046),
        "pea",
        h_bone,
        u_segs=12,
        v_segs=6,
        smooth=True,
    )
    # Flush glossy hilum accent on main sleeve pea
    add_ellipsoid(
        body,
        tuple(main_pea_c + Vector((0.006 * x, -0.006, 0.042))),
        (0.0085, 0.0055, 0.0028),
        "pea-light",
        h_bone,
        u_segs=5,
        v_segs=2,
    )
    # Cheeky buddy pea emerging cleanly below the rolled pod cuff rim with zero grazing!
    if x > 0:
        buddy_c = cuff_end + Vector((x * 0.025, -0.016, 0.036))
        buddy_r = 0.028
    else:
        buddy_c = cuff_end + Vector((x * 0.022, -0.019, 0.036))
        buddy_r = 0.026
    add_ellipsoid(
        body,
        tuple(buddy_c),
        (buddy_r, buddy_r, buddy_r),
        "pea",
        h_bone,
        u_segs=10,
        v_segs=5,
        smooth=True,
    )


def leg_and_oxford(body: Body, side: str, x: int) -> None:
    """Botanical dark pea-stem legs emerging beneath the long trench coat hem into dapper
    russet-brown leather shopkeeper oxfords resting flat on y = 0."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    leg_skin = blend(
        (0.0, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.02, "hips"),
        soft=0.055,
    )

    leg_spine = [
        tuple(hip + Vector((0.0, 0.02, 0.0))),
        tuple(knee),
        tuple(knee.lerp(ankle, 0.55)),
        tuple(ankle + Vector((0.0, -0.015, 0.0))),
    ]
    add_curved_tube(
        body,
        leg_spine,
        [0.052, 0.042, 0.037, 0.034],
        "pod-stem",
        leg_skin,
        sides=7,
        smooth=True,
    )

    add_curved_tube(
        body,
        [
            (ankle.x, ankle.y + 0.026, ankle.z),
            (ankle.x, ankle.y + 0.010, ankle.z),
            (ankle.x, ankle.y - 0.006, ankle.z),
        ],
        [0.038, 0.043, 0.040],
        "pod",
        shin_b,
        sides=7,
        smooth=True,
    )

    # Classic dapper russet leather shopkeeper oxfords resting flat on y = 0
    ax, az = ankle.x, ankle.z
    shoe_stations = [
        (az - 0.054, 0.020, 0.068, 0.041),
        (az - 0.008, 0.020, 0.080, 0.049),
        (az + 0.052, 0.020, 0.066, 0.050),
        (az + 0.106, 0.020, 0.054, 0.045),
        (az + 0.136, 0.022, 0.038, 0.031),
    ]
    b_rings = []
    for z, yb, yt, hw in shoe_stations:
        ym = 0.5 * (yb + yt)
        b_rings.append([
            (ax, yt, z),
            (ax + hw * 0.72, yt - (yt - ym) * 0.25, z),
            (ax + hw, ym, z),
            (ax + hw * 0.88, yb, z),
            (ax, yb, z),
            (ax - hw * 0.88, yb, z),
            (ax - hw, ym, z),
            (ax - hw * 0.72, yt - (yt - ym) * 0.25, z),
        ])
    add_loft(
        body,
        b_rings,
        "shoes",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_end=(ax, 0.031, az + 0.144),
        smooth=True,
        row_parts={3: "shoe-trim", 4: "shoe-trim"},
    )

    sole_stations = [
        (az - 0.060, 0.045),
        (az + 0.012, 0.054),
        (az + 0.092, 0.052),
        (az + 0.142, 0.034),
    ]
    s_rings = []
    for z, hw in sole_stations:
        s_rings.append([
            (ax + hw * 0.92, 0.022, z),
            (ax + hw, 0.011, z),
            (ax + hw * 0.92, 0.000, z),
            (ax - hw * 0.92, 0.000, z),
            (ax - hw, 0.011, z),
            (ax - hw * 0.92, 0.022, z),
        ])
    add_loft(
        body,
        s_rings,
        "shoe-sole",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_end=(ax, 0.011, az + 0.149),
        smooth=False,
    )

    for ly, lz in ((0.077, az + 0.038), (0.066, az + 0.056), (0.056, az + 0.072)):
        add_curved_tube(
            body,
            [(ax - 0.018, ly, lz), (ax, ly + 0.004, lz + 0.003), (ax + 0.018, ly, lz)],
            [0.0030, 0.0032, 0.0030],
            "coat",
            foot_b,
            sides=3,
        )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("shop-owner", BIPED)
    body = Body(materials)
    build_body(body)
    mesh_obj = body.finish("shop-owner-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.72, knee=0.82, waddle=3.6)
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    out_path = os.path.abspath(args.out)
    export_glb(out_path)
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    print(f"Exported {out_path}: {tris} triangles, {os.path.getsize(out_path)} bytes")
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="music-shop",
            clips=("idle", "talk", "walk"),
            entity="shop-owner",
        )


main()
