"""The music shop's owner, Mr P. Ano: several round green peas stacked on top of each other inside
one long split green pea pod worn like a trench coat, the way "kids in a trench coat" are stacked
in a coat. The top pea is his head with kindly expressive eyes, a warm smile, and small round brass
spectacles; the pod's two glossy green halves part along a gently curved front seam so stacked
bright-green peas peek through like coat buttons, with a botanical calyx and curled stem at the
collar, a tapered dorsal pod tip curving at the back hem, pod-shoot sleeves with peas peeking from
the hollow cuffs, and a small antique-brass eighth-note pin nodding to his shop.
About 1.40 m to the tip of his curled pea-stem crown.

    blender -b --factory-startup --python art/blender/shop-owner.py -- \\
        --out frontend/public/models/characters/shop-owner.glb \\
        [--previews docs/screenshots/blender/shop-owner]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import importlib
import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts:
# fresh glossy botanical pea-pod green outer shell, deep STYLE.md Leaf & Stem green seams/calyx,
# tender pale inner-pod cradle lining, and bright garden-pea green peas that pop cleanly against
# the pod shell, the music shop's oak counter (#8A5A34), and the dusk-blue wall (#2E3A52).
COLOURS = {
    "pea": "#7BA85A",          # fresh garden-pea green (warm-muted to fit STYLE.md)
    "pea-light": "#A6C882",    # tender pale inner-pod cradle lining & soft pea hilum accent
    "pea-shade": "#5E8646",    # deeper fresh pea green for soft upper eyelids & cheek dimples
    "pod-shell": "#487643",    # glossy fresh pea-pod green outer coat shell & pod sleeves
    "pod": "#3E5E44",          # STYLE.md Leaf: calyx sepals, dorsal/ventral pod seam ribs & cuff lips
    "pod-stem": "#2F4A36",     # STYLE.md Stem: curved pod stem, curled tips, inner shadow, brows, smile & legs
    "eyes": "#F4EFE6",         # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",       # deep ink pupils
    "eye-shine": "#FFE3A0",    # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#5E8646",      # face.ts: soft upper eyelids matching pea-shade
    "brows": "#2F4A36",        # face.ts: warm arched eyebrows matching pod-stem
    "mouth": "#2F4A36",        # face.ts: kindly shopkeeper smile
    "mouth-inside": "#1A2B20", # deep botanical dark cavity for open talking mouth (`face_mouth_open`)
    "glasses": "#E3C58A",      # STYLE.md Sign gold: small round antique-brass spectacles & eighth-note pin
    "shoes": "#6E4038",        # STYLE.md Brick: warm russet leather shopkeeper oxfords
    "shoe-trim": "#5A332D",    # STYLE.md Brick shade: oxford toe-cap & heel counter
    "shoe-sole": "#1C1D22",    # STYLE.md UI ground: sturdy dark rubber shoe soles
    "shoelace": "#D9CDB4",     # STYLE.md Flyer paper: crisp warm-cream oxford laces
}

#: Metres, to the tip of the curled crown pea stem; the registry's `height` for character/shop-owner.
HEIGHT = 1.4

# Balanced, sturdy shopkeeper-in-a-pea-pod posture: kept identical to the original rig so all
# animations, anchors, and placement in the music shop remain unchanged.
BIPED = Biped(
    spine=(
        (0.0, 0.480, 0.000),  # hips (lower-mid pea pod)
        (0.0, 0.675, 0.006),  # spine (mid pea pod)
        (0.0, 0.875, 0.012),  # chest (upper pod & collar base)
        (0.0, 1.030, 0.018),  # neck (stacked collar pea level)
        (0.0, 1.110, 0.022),  # head (pivot directly beneath the top Head Pea)
        (0.0, 1.398, 0.018),  # crown (top of Head Pea & curled stem)
    ),
    arm=(
        (0.188, 0.985, 0.004),  # cozy high pod shoulder
        (0.246, 0.785, -0.004), # relaxed elbow clearing pod shell cleanly
        (0.244, 0.602, 0.028),  # wide pod sleeve cuff wrist
        (0.240, 0.506, 0.044),  # sleeve pea hand tip
    ),
    leg=(
        (0.076, 0.480, 0.000),  # hip
        (0.076, 0.260, 0.010),  # knee (inside lower pod skirt)
        (0.076, 0.078, -0.004), # ankle (visible stem leg below tapered pod hem)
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
    """Smooth pea-pod skinning: upper pod follows spine/chest, while the tapered lower pod shell
    below the hips blends smoothly left/right onto thigh_l / thigh_r so walking and crouching
    swing the pod halves naturally with the legs with zero leg poke-through."""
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
    """Evaluates `skin` once at `point` so a rigid pea or pin moves cleanly with its supporting
    surface without shearing or flattening."""
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


# Long rounded pea-pod coat profile: (y, half_width, front_z, back_z)
# Smooth convex botanical pod silhouette tapering gracefully at both the shoulders/calyx and the
# rounded lower hem, with a lush arched dorsal curve so the two-tone toon terminator reads cleanly.
POD_PROFILE = [
    (0.210, 0.158, 0.128, -0.118),  # smoothly tapered rounded lower pod hem
    (0.285, 0.188, 0.162, -0.158),  # curving gracefully outward into lower pod belly
    (0.375, 0.205, 0.184, -0.184),  # lower rounded pod belly
    (0.475, 0.212, 0.193, -0.198),  # swelling into plump mid-lower pod
    (0.585, 0.214, 0.196, -0.204),  # fullest lush mid-pod arch
    (0.695, 0.213, 0.195, -0.200),  # plump upper-mid pod
    (0.795, 0.210, 0.190, -0.190),  # tapering smoothly into upper chest
    (0.865, 0.208, 0.186, -0.180),  # upper chest (back_z aligns with anchor_back)
    (0.945, 0.198, 0.168, -0.158),  # curving into smooth pod shoulders
    (1.018, 0.172, 0.140, -0.132),  # shoulder taper approaching calyx
    (1.076, 0.138, 0.114, -0.112),  # pod neck cradling Collar Pea #2
]

# Vertical stack of plump garden peas inside the split pea pod:
# Pea #1 (Head Pea): smooth plump garden pea with kindly spectacled shopkeeper face (unchanged)
HEAD_CENTER = (0.0, 1.236, 0.022)
HEAD_RADII = (0.146, 0.139, 0.142)

# Pea #2 (Collar Pea): stacked directly underneath Pea #1 inside the open pod calyx & collar
COLLAR_PEA_CENTER = (0.0, 1.024, 0.038)
COLLAR_PEA_RADII = (0.116, 0.104, 0.112)

# Pea #3 (Chest Pea): nestled cleanly inside the upper parted pod opening (visible above counter!)
CHEST_PEA_CENTER = (0.010, 0.858, 0.068)
CHEST_PEA_RADII = (0.104, 0.088, 0.104)


def seam_curve_deg(y: float) -> float:
    """Gentle natural crescent curve (degrees) of the pod's front seam from collar to hem."""
    t = max(0.0, min(1.0, (y - 0.210) / (1.076 - 0.210)))
    return 7.5 * math.sin(math.pi * t)


def part_gap_deg(y: float) -> float:
    """Smooth half-angle (degrees) that the two pod halves part open along the curved front seam.
    Opens gracefully at the collar/chest to show Peas #2 & #3, and stays smoothly parted down the
    front with soft organic swells around Peas #4, #5 and #6 peeking through like coat buttons."""
    # Base smooth silhouette curve for the front pod parting
    if y >= 0.775:
        t = smoothstep(0.775, 1.076, y)
        base = 16.5 + 45.5 * (t ** 1.15)
    elif y <= 0.300:
        t = 1.0 - smoothstep(0.210, 0.300, y)
        base = 16.5 + 11.5 * (t ** 1.4)
    else:
        base = 16.0

    # Gentle organic pea-pocket swell around Peas #4 (0.692), #5 (0.528), #6 (0.365)
    swell = 0.0
    for py, amp in ((0.692, 3.8), (0.528, 4.0), (0.365, 3.6)):
        d = (y - py) / 0.052
        swell += amp * math.exp(-d * d)
    # Slight pinch in the valleys between peeking peas
    pinch = 0.0
    for vy, amp in ((0.610, 2.2), (0.446, 2.2)):
        d = (y - vy) / 0.042
        pinch += amp * math.exp(-d * d)
    return base + swell - pinch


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


def pod_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the long rounded pea-pod coat at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z).
    Includes a subtle botanical dorsal keel along the back (`angle ~ pi`) and soft plump pod
    cross-section."""
    w, fz, bz = sample_profile(POD_PROFILE, y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    # Organic rounded pea-pod section with a crisp subtle dorsal keel at the back (c -> -1)
    dorsal = max(0.0, -c) ** 6
    keel = 0.012 * dorsal * smoothstep(0.20, 0.34, y) * (1.0 - 0.55 * smoothstep(0.96, 1.08, y))
    return ((w + offset) * s, y, cz + (rz + offset + keel) * c)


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
    stacked_peas_inside_pod(body)
    pea_pod_coat(body)
    calyx_and_collar_stem(body)
    back_pocket(body)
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
        add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Crisp upper lash arc moving with eyelids
        lash_pts = []
        for u in (-1.0, -0.45, 0.0, 0.45, 1.0):
            inward = -u * x
            ly = 0.0138 + 0.0022 * inward - 0.0068 * (u * u)
            lx = u * 0.0255
            lz = 0.0165 * math.sqrt(max(0.12, 1.0 - 0.65 * u * u)) + 0.0022
            lash_pts.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * lz))
        add_curved_tube(
            body, lash_pts, [0.0021, 0.0029, 0.0031, 0.0029, 0.0021], "eyelids", "head", sides=3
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
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=3)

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
        "mouth",
        "head",
        sides=3,
    )
    for sx in (-1, 1):
        d_pt = head_pea_surface(math.radians(sx * 29.0), math.radians(-14.5), 0.001)
        add_ellipsoid(
            body, d_pt, (0.0044, 0.0064, 0.003), "pea-shade", "head", u_segs=5, v_segs=2
        )


def stacked_peas_inside_pod(body: Body) -> None:
    """A full column of round green peas stacked tightly inside the split pea pod like 'kids in a
    trench coat': Pea #2 sits in the open pod collar right beneath Mr P. Ano's head, Pea #3 fills
    the parted upper chest, and Peas #4, #5 and #6 peek proudly through the gently curved front
    pod seam like organic coat buttons."""
    # Pea #2: main stacked collar pea right beneath Head Pea #1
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
    cx2, cy2, cz2 = COLLAR_PEA_CENTER
    add_ellipsoid(
        body,
        (cx2 - 0.028, cy2 + 0.012, cz2 + 0.107),
        (0.013, 0.0075, 0.0035),
        "pea-light",
        pea2_skin,
        u_segs=6,
        v_segs=2,
        rot_xyz=(0.0, -16.0, 12.0),
    )

    # Pea #3: plump upper-chest pea visible inside the wide split-pod collar opening (above counter)
    pea3_skin = rigid_skin_at(TORSO_SKIN, CHEST_PEA_CENTER)
    add_ellipsoid(
        body,
        CHEST_PEA_CENTER,
        CHEST_PEA_RADII,
        "pea",
        pea3_skin,
        u_segs=16,
        v_segs=8,
        smooth=True,
    )
    cx3, cy3, cz3 = CHEST_PEA_CENTER
    add_ellipsoid(
        body,
        (cx3 - 0.020, cy3 + 0.010, cz3 + 0.097),
        (0.011, 0.0065, 0.0030),
        "pea-light",
        pea3_skin,
        u_segs=6,
        v_segs=2,
        rot_xyz=(0.0, -12.0, 10.0),
    )

    # Peas #4, #5, #6: distinct round garden peas stacked inside the pod and peeking smoothly
    # through the curved parted front seam as organic "buttons" (each centered on `seam_curve_deg`).
    peeking_peas: list[tuple[float, tuple[float, float, float], float, Skin]] = [
        (0.692, (0.094, 0.082, 0.096), 0.105, TORSO_SKIN),   # Pea #4 (upper belly)
        (0.528, (0.095, 0.082, 0.096), 0.106, "hips"),       # Pea #5 (mid belly)
        (0.365, (0.088, 0.076, 0.088), 0.098, coat_skin),    # Pea #6 (lower pod)
    ]
    for py, radii, base_z, base_skin in peeking_peas:
        seam_rad = math.radians(seam_curve_deg(py))
        px = 0.145 * math.sin(seam_rad)
        center = (px, py, base_z)
        p_skin = rigid_skin_at(base_skin, center)
        add_ellipsoid(
            body,
            center,
            radii,
            "pea",
            p_skin,
            u_segs=16,
            v_segs=8,
            smooth=True,
        )
        # Subtle botanical hilum mark on the upper-left cheek of each peeking pea
        add_ellipsoid(
            body,
            (px - 0.016, py + 0.010, base_z + radii[2] - 0.004),
            (0.009, 0.0055, 0.0028),
            "pea-light",
            p_skin,
            u_segs=5,
            v_segs=2,
            rot_xyz=(0.0, -10.0, 14.0),
        )


def pea_pod_coat(body: Body) -> None:
    """Long glossy pea-pod shell worn as Mr P. Ano's coat:
      1. Thick sculpted split pea-pod body wrapping from the left front lip around the back to the
         right front lip, in glossy fresh `pod-shell` green outside, tender pale `pea-light` inner
         pod cradle inside, and rich `pod` leaf green along the cut rim.
      2. Smoothly curved raised botanical fibrous seam ribs along both parted front edges (the
         pod's curved ventral suture) and along the arched dorsal spine down the back.
      3. Graceful tapered curled botanical pod tip (beak) curving smoothly back & upward from the
         lower dorsal hem, plus a recessed dark inner-pod underside cap for watertightness.
      4. Gleaming antique-brass eighth-note pin on his left curled pod collar."""
    # 1. Main split pea-pod coat shell (21 smooth rows bottom -> top, 19 cols left lip -> back -> right lip)
    n_rows = 21
    ys = [0.210 + (1.076 - 0.210) * i / (n_rows - 1) for i in range(n_rows)]
    cols = 19  # odd so index 9 is exact center back (dorsal ridge)
    mid_col = cols // 2
    shell_thick = 0.016

    outer_grid: list[list[Point]] = []
    inner_grid: list[list[Point]] = []
    left_seam_pts: list[Point] = []
    right_seam_pts: list[Point] = []
    dorsal_pts: list[Point] = []
    collar_rim_pts: list[Point] = []

    for r_idx, y in enumerate(ys):
        seam_rad = math.radians(seam_curve_deg(y))
        gap_rad = math.radians(part_gap_deg(y))
        ang_left = seam_rad + gap_rad
        ang_right = 2.0 * math.pi + seam_rad - gap_rad
        # Slight matching counter-curve along dorsal spine for authentic curved-pod silhouette
        ang_back = math.pi - 0.32 * seam_rad

        # Upper collar flares gracefully outward & rises higher at the back to cradle Pea #2
        collar_t = smoothstep(0.84, 1.076, y)
        lip_t_top = smoothstep(0.86, 1.076, y)

        row_o: list[Point] = []
        row_i: list[Point] = []
        for c in range(cols):
            if c <= mid_col:
                u_half = c / mid_col
                ang = ang_left + (ang_back - ang_left) * u_half
            else:
                u_half = (c - mid_col) / (cols - 1 - mid_col)
                ang = ang_back + (ang_right - ang_back) * u_half

            edge_dist = min(c, cols - 1 - c) / mid_col
            back_factor = max(0.0, -math.cos(ang)) ** 1.35

            # Rise higher at the back collar so the split pod scoops up behind Pea #2 cleanly
            y_lift = 0.064 * collar_t * back_factor
            # Gentle tulip-petal curl outward at the upper collar & along the parted chest lips
            edge_curl = 0.020 * lip_t_top * ((1.0 - edge_dist) ** 1.5)
            back_flare = 0.022 * collar_t * back_factor
            # Subtle plump roll along the parted front pod lips
            lip_roll = 0.007 * ((1.0 - edge_dist) ** 3.0) * (1.0 - 0.35 * smoothstep(0.210, 0.290, y))

            # Smooth rounded pod-hem curve: slightly lifted at the front parting and level at the
            # back dorsal hem so nothing dangles below the hem between his legs in the front view
            hem_t = 1.0 - smoothstep(0.210, 0.330, y)
            y_hem_curve = 0.008 * hem_t * back_factor + 0.016 * hem_t * ((1.0 - edge_dist) ** 1.8)

            y_pt = y + y_lift + y_hem_curve
            off_outer = edge_curl + back_flare + lip_roll
            thick_local = shell_thick * (0.82 if r_idx in (0, len(ys) - 1) else 1.0)
            off_inner = off_outer - thick_local

            p_out = pod_surface_point(y_pt, ang, off_outer)
            p_in = pod_surface_point(y_pt, ang, off_inner)
            row_o.append(p_out)
            row_i.append(p_in)

        outer_grid.append(row_o)
        inner_grid.append(row_i)
        left_seam_pts.append(tuple(Vector(row_o[0]).lerp(Vector(row_i[0]), 0.30)))
        right_seam_pts.append(tuple(Vector(row_o[-1]).lerp(Vector(row_i[-1]), 0.30)))
        dorsal_pts.append(row_o[mid_col])
        if r_idx == len(ys) - 1:
            collar_rim_pts = [
                tuple(Vector(row_o[c]).lerp(Vector(row_i[c]), 0.30)) for c in range(cols)
            ]

    add_solid_sheet(
        body,
        outer_grid,
        inner_grid,
        "pod-shell",
        coat_skin,
        smooth=True,
        close_u=False,
        inner_part="pea-light",
        rim_part="pod",
    )

    # 2. Silky rolled fibrous pod-seam ribs (ventral suture) running along both parted front lips
    seam_radii = [
        0.0046 + 0.0020 * math.sin(math.pi * i / (n_rows - 1)) for i in range(n_rows)
    ]
    add_curved_tube(
        body, left_seam_pts, seam_radii, "pod", coat_skin, sides=4, up_hint=(0.0, 0.0, 1.0)
    )
    add_curved_tube(
        body, right_seam_pts, seam_radii, "pod", coat_skin, sides=4, up_hint=(0.0, 0.0, 1.0)
    )

    # Rolled top collar rim uniting the two parted pod halves behind Pea #2
    collar_rads = [
        0.0050 + 0.0024 * math.sin(math.pi * c / (cols - 1)) for c in range(cols)
    ]
    add_curved_tube(
        body,
        collar_rim_pts,
        collar_rads,
        "pod",
        blend((0.0, "chest"), (1.04, "neck"), soft=0.05),
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 3. Dorsal pod spine ridge running down the arched center back, tapering smoothly into a
    #    graceful upturned curled botanical pod tip (blossom-end beak) at the back hem!
    dorsal_radii = [
        0.0080 - 0.0032 * (i / (n_rows - 1)) for i in range(n_rows)
    ]
    add_curved_tube(
        body, dorsal_pts, dorsal_radii, "pod", coat_skin, sides=4, up_hint=(0.0, 0.0, -1.0)
    )

    # Curled tapered pod tip sweeping organically backward & upward from the lower dorsal hem
    # (anchored on the outer dorsal contour so it never pokes through the inner back pod wall!)
    tip_base = Vector(dorsal_pts[0])
    tip_upper = Vector(dorsal_pts[1])
    tip_skin = rigid_skin_at(coat_skin, tuple(tip_base))
    pod_tip_pts = [
        tuple(tip_upper + Vector((0.0, 0.000, -0.004))),
        tuple(tip_base + Vector((0.0, 0.004, -0.014))),
        tuple(tip_base + Vector((0.0, 0.008, -0.048))),
        tuple(tip_base + Vector((0.0, 0.026, -0.082))),
        tuple(tip_base + Vector((0.0, 0.056, -0.094))),
        tuple(tip_base + Vector((0.0, 0.072, -0.080))),
    ]
    add_curved_tube(
        body,
        pod_tip_pts,
        [
            (0.011, 0.014),
            (0.014, 0.018),
            (0.012, 0.015),
            (0.0095, 0.011),
            (0.0060, 0.0070),
            (0.0030, 0.0034),
        ],
        "pod-shell",
        tip_skin,
        sides=6,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
        row_parts={3: "pod", 4: "pod-stem"},
        pole_end_extend=0.006,
    )

    # 4. Recessed dark inner-pod underside closure beneath Pea #6 (y ~ 0.295) so looking up from
    #    a low angle never reveals hollow emptiness inside the pod coat
    cap_y = 0.295
    cap_ring = [
        pod_surface_point(cap_y, 2.0 * math.pi * i / 12, -0.022) for i in range(12)
    ]
    cap_ring_hi = [
        pod_surface_point(cap_y + 0.045, 2.0 * math.pi * i / 12, -0.030) for i in range(12)
    ]
    add_loft(
        body,
        [cap_ring, cap_ring_hi],
        "pod-stem",
        coat_skin,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, cap_y + 0.010, 0.005),
        pole_end=(0.0, cap_y + 0.055, 0.005),
        smooth=False,
    )

    # 5. Gleaming antique-brass eighth-note pin shining cleanly on his left upper pod shell
    #    (visible in front, 3/4, and music-shop conversation close-up above the counter!)
    pin_base = Vector(pod_surface_point(0.920, math.radians(52.0), 0.022))
    add_ellipsoid(
        body,
        tuple(pin_base),
        (0.0120, 0.0090, 0.0058),
        "glasses",
        "chest",
        u_segs=6,
        v_segs=3,
        rot_xyz=(0.0, 44.0, 18.0),
    )
    add_curved_tube(
        body,
        [
            tuple(pin_base + Vector((0.006, 0.002, 0.002))),
            tuple(pin_base + Vector((0.006, 0.032, 0.002))),
            tuple(pin_base + Vector((0.020, 0.025, -0.008))),
        ],
        [0.0032, 0.0032, 0.0026],
        "glasses",
        "chest",
        sides=3,
    )


def calyx_and_collar_stem(body: Body) -> None:
    """Unified botanical pea-pod calyx crown (continuous scalloped leafy collar with 5 pointed
    sepals hugging the upper pod neck & shoulders) plus a jaunty curved woody pod stalk sprouting
    cleanly from the outer calyx — replacing trench-coat epaulettes and storm yoke."""
    calyx_skin = blend((0.0, "chest"), (1.04, "neck"), soft=0.05)

    # 1. Continuous sculpted 5-sepal scalloped calyx crown hugging the upper pod back & shoulders
    #    Wraps smoothly from right front collar (-72°) around the back (180°) to left (+72°).
    #    Five sepal lobes dip down cleanly at -78°, -128°, 180°, +128°, +78°.
    sepal_centers = (-78.0, -128.0, 180.0, 128.0, 78.0)
    c_cols = 25
    c_rows = 4
    c_outer: list[list[Point]] = []
    c_inner: list[list[Point]] = []

    # Map u in [0, 1] across angles -68° -> -180° (180°) -> +68° via [68°, 292°]
    def calyx_angle_deg(u: float) -> float:
        return 68.0 + u * (292.0 - 68.0)

    def sepal_lobe(deg_0_360: float) -> float:
        """Returns 0..1 lobe strength peaking sharply at the 5 pointed sepal tips."""
        best = 0.0
        for sc in sepal_centers:
            sc_pos = sc % 360.0
            diff = abs(((deg_0_360 - sc_pos + 180.0) % 360.0) - 180.0)
            val = max(0.0, 1.0 - diff / 26.0)
            best = max(best, val ** 1.35)
        return best

    for ir in range(c_rows):
        v = ir / (c_rows - 1)  # 0 = top rim snug at collar edge, 1 = pointed scalloped sepal edge
        ro: list[Point] = []
        ri: list[Point] = []
        for ic in range(c_cols):
            u = ic / (c_cols - 1)
            deg = calyx_angle_deg(u)
            ang = math.radians(deg)
            back_factor = max(0.0, -math.cos(ang)) ** 1.35
            lobe = sepal_lobe(deg)

            y_top = 1.076 + 0.064 * back_factor - 0.004
            drop = 0.036 + 0.095 * lobe + 0.014 * back_factor * lobe
            y_v = y_top - drop * (v ** 1.05)

            # Hugs the curved pod shoulders snugly, with a subtle organic leaf-tip lift
            collar_off = 0.022 * back_factor + 0.016 * (1.0 - back_factor) * smoothstep(0.86, 1.076, y_v)
            flare = 0.004 + (0.006 + 0.005 * lobe) * (v ** 1.35)
            thick = 0.0080 * (1.0 - 0.35 * v)

            ro.append(pod_surface_point(y_v, ang, collar_off + flare))
            ri.append(pod_surface_point(y_v, ang, collar_off + flare - thick))
        c_outer.append(ro)
        c_inner.append(ri)

    add_solid_sheet(
        body,
        c_outer,
        c_inner,
        "pod",
        calyx_skin,
        smooth=True,
        inner_part="pod-stem",
        rim_part="pod-stem",
    )

    # 2. Jaunty curved woody pea-pod stem sprouting strictly from the OUTER upper-right-back calyx
    #    (never pokes into the inner collar!), arching cleanly up & to his right so its clipped
    #    stalk silhouette peeks beside his collar in front, 3/4, side and back views.
    stem_ang = math.radians(-128.0)
    stem_back = max(0.0, -math.cos(stem_ang)) ** 1.35
    stem_y = 1.076 + 0.064 * stem_back - 0.016
    stem_root = Vector(pod_surface_point(stem_y, stem_ang, 0.022 * stem_back + 0.016))
    add_ellipsoid(
        body,
        tuple(stem_root),
        (0.018, 0.015, 0.018),
        "pod",
        calyx_skin,
        u_segs=8,
        v_segs=4,
    )
    collar_stem_pts = [
        tuple(stem_root),
        tuple(stem_root + Vector((-0.022, 0.030, -0.018))),
        tuple(stem_root + Vector((-0.048, 0.058, -0.030))),
        tuple(stem_root + Vector((-0.076, 0.070, -0.034))),
        tuple(stem_root + Vector((-0.096, 0.060, -0.030))),
    ]
    add_curved_tube(
        body,
        collar_stem_pts,
        [0.0135, 0.0112, 0.0096, 0.0088, 0.0108],
        "pod-stem",
        calyx_skin,
        sides=6,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
    )


#: The back pocket, on his left: its middle's azimuth, its half width there and its height, metres.
POCKET_ANG = math.radians(148.0)
POCKET_HALF = 0.096
POCKET_Y = (0.452, 0.592)
#: The crew pass out of the pocket: larger than life (1 is object/backstage-pass's own size), to be
#: read from across the shop when he is up the stepladder.
PASS_SCALE = 1.4


def pocket_point(u: float, y: float, off: float) -> Point:
    """A point over the pocket: `u` metres across it from its middle, at height `y`, `off` the coat."""
    w, _front, _back = sample_profile(POD_PROFILE, y)
    return pod_surface_point(y, POCKET_ANG + u / w, off)


def back_pocket(body: Body) -> None:
    """The pocket the crew pass lives in: a leaf-green patch on the back of the pod with a rolled
    hem, standing open a finger's width at the top."""
    y0, y1 = POCKET_Y
    us = [POCKET_HALF * k for k in (-1, -0.86, -0.5, 0, 0.5, 0.86, 1)]
    outer, inner = [], []
    for r in range(5):
        t = r / 4
        half = 0.80 + 0.20 * min(1.0, t * 2.2)  # rounded in at the bottom corners
        row = [
            pocket_point(u * half, y0 + (y1 - y0) * t, 0.006 + 0.034 * t * (1 - (u / POCKET_HALF) ** 8))
            for u in us
        ]
        back = [pocket_point(u * half, y0 + (y1 - y0) * t, -0.003) for u in us]
        outer.append(row)
        inner.append(back)
    add_solid_sheet(body, outer, inner, "pod", coat_skin, smooth=True, rim_part="pod-stem")
    hem = [tuple(Vector(p) + Vector((0.0, -0.004, 0.0))) for p in outer[-1]]
    add_curved_tube(body, hem, [(0.0055, 0.0085)] * len(hem), "pod-stem", coat_skin, sides=5, up_hint=(0.0, 0.0, -1.0))


def drop_hidden(prop: Body, below: float) -> None:
    """Takes off the pass's loose parts nobody sees in the pocket: what is wholly lower than `below`,
    and what lies on its back, against the coat (a worn thing may have 1,000 triangles)."""
    todo = set(prop.bm.verts)
    hidden: list[bmesh.types.BMVert] = []
    while todo:
        part, edge = set(), [todo.pop()]
        while edge:
            vert = edge.pop()
            part.add(vert)
            for near in (e.other_vert(vert) for e in vert.link_edges):
                if near in todo:
                    todo.remove(near)
                    edge.append(near)
        points = [gltf(v.co) for v in part]
        if max(p.y for p in points) < below or max(p.z for p in points) < -0.0012:
            hidden.extend(part)
    bmesh.ops.delete(prop.bm, geom=hidden, context="VERTS")


def pass_in_pocket(rig) -> bpy.types.Object:
    """The crew pass sticking out of his back pocket (`worn_backstage-pass`, Act 3): the very pass
    that goes into the bag (backstage-pass.py), face out, tipped, its lanyard hanging down over the
    pocket. Drawn only while a hotspot says he has it on him."""
    prop = importlib.import_module("backstage-pass").build(lanyard=False)
    drop_hidden(prop, below=0.034)
    y1 = POCKET_Y[1]
    skin = rigid_skin_at(TORSO_SKIN, (0.0, y1, 0.0))
    # Out of the coat at the pocket, up along it, and the axis across the card (its face outward).
    root = Vector(pocket_point(0.0, y1 - 0.052, 0.008))
    top = Vector(pocket_point(0.0, y1 + 0.130, 0.016))
    up = (top - root).normalized()
    out = Vector((math.sin(POCKET_ANG), 0.0, math.cos(POCKET_ANG)))
    across = up.cross(out).normalized()
    out = across.cross(up).normalized()
    tip = math.radians(-9.0)
    side = across * math.cos(tip) + up * math.sin(tip)
    rise = up * math.cos(tip) - across * math.sin(tip)

    def place(p: Vector) -> Vector:
        return root + (side * p.x + rise * p.y + out * p.z) * PASS_SCALE

    for vert in prop.bm.verts:
        vert.co = blender(place(gltf(vert.co)))
        for bone, weight in (skin(Vector()) if callable(skin) else {skin: 1.0}).items():
            if bone not in prop.bones:
                prop.bones.append(bone)
            vert[prop.deform][prop.bones.index(bone)] = weight
    # The lanyard: from the clip's bail, over to the coat's side and down past the pocket in a loop.
    bail = place(Vector((0.0, 0.170, 0.0)))
    loop = [
        tuple(bail),
        pocket_point(0.045, y1 + 0.178, 0.022),
        pocket_point(0.092, y1 + 0.120, 0.016),
        pocket_point(0.108, y1 + 0.020, 0.018),
        pocket_point(0.108, y1 - 0.110, 0.018),
        pocket_point(0.096, y1 - 0.196, 0.018),
        pocket_point(0.074, y1 - 0.216, 0.020),
        pocket_point(0.056, y1 - 0.190, 0.022),
        pocket_point(0.060, y1 - 0.090, 0.030),
        pocket_point(0.082, y1 + 0.030, 0.026),
        pocket_point(0.074, y1 + 0.110, 0.024),
        pocket_point(0.036, y1 + 0.160, 0.028),
        tuple(bail),
    ]
    add_curved_tube(prop, loop, [(0.0030, 0.0088)] * len(loop), "gold", skin, sides=4, smooth=False,
                    up_hint=tuple(out))
    return prop.finish("worn_backstage-pass", rig.object)


def sleeve_and_peas(body: Body, side: str, x: int) -> None:
    """Fresh pea-pod green botanical shoot sleeve with a subtle raised pod seam rib, rolled leafy
    pod cuff opening into a pale inner-pod lining, and plump green peas peeking cleanly out!"""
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

    # 1. Plump curved pea-pod shoot sleeve with rolled Leaf-green cuff rim folding smoothly inside
    #    to a pale tender inner-pod lining and deep shadowed sleeve cavity
    cuff_end = wrist + Vector((0.0, -0.008, 0.004))
    cuff_lip = cuff_end + Vector((0.0, -0.012, 0.003))
    cuff_in_lip = cuff_lip + Vector((0.0, 0.004, 0.000))
    cuff_recess = wrist + Vector((0.0, 0.024, -0.002))
    sleeve_spine = [
        tuple(shoulder + Vector((-0.052 * x, 0.006, 0.0))),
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
        [0.054, 0.064, 0.060, 0.055, 0.058, 0.065, 0.066, 0.056, 0.044],
        "pod-shell",
        arm_skin,
        sides=10,
        smooth=True,
        row_parts={5: "pod", 6: "pod", 7: "pea-light", 8: "pod-stem"},
    )

    # 2. Subtle smooth botanical pod-seam rib hugging the outer curve of each pod sleeve
    rib_spine = [
        tuple(shoulder + Vector((0.054 * x, -0.008, 0.002))),
        tuple(shoulder.lerp(elbow, 0.35) + Vector((0.061 * x, -0.004, 0.000))),
        tuple(shoulder.lerp(elbow, 0.72) + Vector((0.058 * x, 0.000, -0.001))),
        tuple(elbow + Vector((0.054 * x, 0.000, 0.002))),
        tuple(elbow.lerp(wrist, 0.50) + Vector((0.055 * x, 0.006, 0.003))),
        tuple(wrist + Vector((0.057 * x, 0.018, 0.004))),
        tuple(cuff_end + Vector((0.063 * x, -0.002, 0.005))),
    ]
    add_curved_tube(
        body,
        rib_spine,
        [0.0034, 0.0040, 0.0042, 0.0042, 0.0042, 0.0044, 0.0046],
        "pod",
        arm_skin,
        sides=4,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
    )

    # 3. Sculpted plump pea-green shopkeeper hand emerging cleanly from inside each hollow pod cuff:
    #    rounded pea palm, three gently curled fingers and an articulated inner thumb (not floating balls).
    hand_skin = blend((0.0, h_bone), (wrist.y + 0.006, f_bone), soft=0.020)
    wrist_p = wrist + Vector((0.0, 0.004, 0.000))
    palm_p = wrist.lerp(tip, 0.42) + Vector((-0.003 * x, 0.0, 0.004))
    knuckle_p = wrist.lerp(tip, 0.68) + Vector((-0.006 * x, 0.0, 0.007))
    add_curved_tube(
        body,
        [tuple(wrist_p), tuple(palm_p), tuple(knuckle_p)],
        [(0.026, 0.025), (0.032, 0.027), (0.027, 0.021)],
        "pea",
        hand_skin,
        sides=8,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.006,
    )
    add_ellipsoid(
        body,
        tuple(palm_p + Vector((0.016 * x, 0.004, 0.016))),
        (0.0075, 0.0055, 0.0030),
        "pea-light",
        h_bone,
        u_segs=5,
        v_segs=2,
    )
    for z_off, y_len, r_base in ((0.015, 0.034, 0.0095), (0.000, 0.039, 0.0100), (-0.015, 0.032, 0.0090)):
        f0 = knuckle_p + Vector((0.002 * x, 0.004, z_off))
        f1 = knuckle_p + Vector((-0.003 * x, -y_len * 0.54, z_off * 0.94 + 0.003))
        f2 = knuckle_p + Vector((-0.011 * x, -y_len, z_off * 0.86 + 0.004))
        add_curved_tube(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            [r_base, r_base * 0.85, r_base * 0.60],
            "pea",
            h_bone,
            sides=4,
            smooth=True,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.004,
        )
    thumb_root = palm_p + Vector((-0.012 * x, 0.008, 0.016))
    thumb_mid = palm_p + Vector((-0.022 * x, -0.008, 0.028))
    thumb_tip = palm_p + Vector((-0.022 * x, -0.022, 0.031))
    add_curved_tube(
        body,
        [tuple(thumb_root), tuple(thumb_mid), tuple(thumb_tip)],
        [0.0115, 0.0105, 0.0080],
        "pea",
        h_bone,
        sides=5,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.004,
    )


def leg_and_oxford(body: Body, side: str, x: int) -> None:
    """Botanical dark pea-stem legs emerging beneath the tapered pea-pod hem into dapper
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
        (az - 0.060, 0.000, 0.022, 0.045),
        (az - 0.018, 0.000, 0.022, 0.052),
        (az + 0.008, 0.007, 0.022, 0.048),
        (az + 0.036, 0.000, 0.022, 0.054),
        (az + 0.096, 0.000, 0.022, 0.052),
        (az + 0.142, 0.003, 0.021, 0.034),
    ]
    s_rings = []
    for z, yb, yt, hw in sole_stations:
        ym = 0.5 * (yb + yt)
        s_rings.append([
            (ax + hw * 0.92, yt, z),
            (ax + hw, ym, z),
            (ax + hw * 0.92, yb, z),
            (ax - hw * 0.92, yb, z),
            (ax - hw, ym, z),
            (ax - hw * 0.92, yt, z),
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
            "shoelace",
            foot_b,
            sides=3,
        )


def build_mouth_open(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Builds Mr P. Ano's `face_mouth_open` node, parented to the `head` bone and nestled inside
    his kindly smile on the front of his Head Pea. Modelled at normal open-mouth 'ah' size; the
    engine hides it while shut and scales it up to 1.6x while talking (docs/ARCHITECTURE.md §8)."""
    center = (0.0, 1.176, 0.1558)
    rx = 0.026
    ry_top = 0.0095
    ry_bot = 0.0175
    segs = 16

    def outline(scale: float) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            lx = scale * rx * ca
            # Subtle upward smile lift at the corners so his open mouth stays warm and kindly
            corner_lift = 0.0045 * (ca * ca)
            if sa >= 0.0:
                ly = scale * (ry_top * (sa ** 0.72) + corner_lift)
            else:
                ly = scale * (-ry_bot * ((-sa) ** 0.90) + corner_lift * (1.0 + sa))
            pts.append((lx, ly))
        return pts

    def front_z(lx: float, ly: float) -> float:
        # Conforms to the spherical Head Pea surface slope (dz/dy ≈ +0.50) and curvature while
        # clearing the closed smile tube cleanly at the center.
        return 0.0024 + 0.50 * ly - 0.0036 * ((lx / rx) ** 2) - 0.0022 * ((ly / ry_bot) ** 2)

    bm = bmesh.new()
    inner_ring = [bm.verts.new(blender((lx, ly, front_z(lx, ly)))) for lx, ly in outline(0.78)]
    rim_ring = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.0014))) for lx, ly in outline(1.0)]
    back_ring = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.018))) for lx, ly in outline(0.85)]
    front_pole = bm.verts.new(blender((0.0, 0.0, 0.0026)))
    back_pole = bm.verts.new(blender((0.0, 0.0, -0.020)))

    front_faces = []
    rim_faces = []
    for i in range(segs):
        j = (i + 1) % segs
        front_faces.append(bm.faces.new((front_pole, inner_ring[i], inner_ring[j])))
        rim_faces.append(bm.faces.new((inner_ring[i], rim_ring[i], rim_ring[j], inner_ring[j])))
        rim_faces.append(bm.faces.new((rim_ring[i], back_ring[i], back_ring[j], rim_ring[j])))
        rim_faces.append(bm.faces.new((back_pole, back_ring[j], back_ring[i])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in front_faces:
        f.smooth = False
    for f in rim_faces:
        f.smooth = True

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


def talk_preview(rig, mouth_open: bpy.types.Object, folder: str) -> None:
    """Renders `talk.png`: face close-up side by side, mouth shut (hidden) and open (1.6x scale)
    from `cam_main`'s front-slightly-above angle."""
    from lib.preview import camera, render

    rig.play(bpy.data.actions["idle"], 0)
    bpy.context.view_layer.update()
    look = blender((0.0, 1.23, 0.04))
    cam = camera("talk_face", look + blender((0.0, 0.28, 2.8)), look, ortho=0.46)

    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")
    try:
        mouth_open.hide_render = True
        mouth_open.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()
        render(shut_path, cam, 512, 512)

        mouth_open.hide_render = False
        mouth_open.scale = (1.6, 1.6, 1.6)
        bpy.context.view_layer.update()
        render(open_path, cam, 512, 512)

        img_l = bpy.data.images.load(shut_path)
        img_r = bpy.data.images.load(open_path)
        w, h = img_l.size[0], img_l.size[1]
        arr_l = np.array(img_l.pixels[:], dtype=np.float32).reshape((h, w, 4))
        arr_r = np.array(img_r.pixels[:], dtype=np.float32).reshape((h, w, 4))
        combined = np.concatenate((arr_l, arr_r), axis=1)
        out_img = bpy.data.images.new("talk_combined", width=w * 2, height=h, alpha=True)
        out_img.pixels[:] = combined.ravel()
        out_img.filepath_raw = os.path.join(folder, "talk.png")
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        bpy.data.images.remove(img_l)
        bpy.data.images.remove(img_r)
    finally:
        mouth_open.hide_render = True
        mouth_open.scale = (1.0, 1.0, 1.0)
        for p in (shut_path, open_path):
            if os.path.exists(p):
                os.remove(p)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("shop-owner", BIPED)
    body = Body(materials)
    build_body(body)
    mesh_obj = body.finish("shop-owner-body", rig.object)
    mouth_open = build_mouth_open(rig, materials)
    worn = pass_in_pocket(rig)
    worn.hide_render = True
    anchors(rig, BIPED)
    style = Style(stride=0.72, knee=0.82, waddle=3.6)
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    out_path = os.path.abspath(args.out)
    export_glb(out_path)
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    mouth_tris = sum(len(p.vertices) - 2 for p in mouth_open.data.polygons)
    print(f"Exported {out_path}: {tris + mouth_tris} triangles, {os.path.getsize(out_path)} bytes")
    if args.previews:
        from lib.preview import previews

        mouth_open.hide_render = True
        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="music-shop",
            clips=("idle", "talk", "walk"),
            entity="shop-owner",
        )
        talk_preview(rig, mouth_open, os.path.abspath(args.previews))
        # Act 3: the crew pass in his back pocket.
        from lib.preview import turnaround

        worn.hide_render = False
        folder = os.path.join(os.path.abspath(args.previews), "backstage-pass")
        os.makedirs(folder, exist_ok=True)
        rig.play(bpy.data.actions["idle"], 0)
        turnaround(rig.object, folder, HEIGHT)
        worn.hide_render = True


main()
