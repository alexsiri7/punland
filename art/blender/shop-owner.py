"""The music shop's owner: a warm, stout honey-brown bear in a rolled-sleeve teal knit cardigan,
cream work shirt, and tailored canvas-and-leather luthier's shop apron with brass reading glasses,
a polishing cloth at her hip, and a tuning fork, pencil, and guitar picks tucked into her pockets.
About 1.40 m to the tops of her rounded bear ears.

    blender -b --factory-startup --python art/blender/shop-owner.py -- \\
        --out frontend/public/models/characters/shop-owner.glb \\
        [--previews docs/screenshots/blender/shop-owner]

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
from lib.clips import Style, clips
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts, chosen to pop
# warmly against the music shop's oak counter (#8A5A34) and deep dusk-blue wall (#2E3A52).
COLOURS = {
    "fur": "#CFA072",            # warm honey-biscuit bear coat (echoes placeholder cream-tan)
    "fur-tuft": "#B37E52",       # richer honey-caramel crown forelock & soft upper eyelids
    "brows": "#8A5A34",          # STYLE.md Guitar oak: warm readable expressive bear brows
    "muzzle": "#EBC9A4",         # STYLE.md Protagonist muzzle: soft cream bear snout & chin
    "inner-ear": "#9E6458",      # warm muted dusty-rose inner ear hollow (consistent with cast)
    "nose": "#26272E",           # STYLE.md Slot: sculpted dark charcoal-brown bear nose
    "mouth": "#3A2418",          # warm dark umber smile, philtrum & upper lash line
    "eyes": "#F4EFE6",           # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",         # deep ink pupils
    "eye-shine": "#FFE3A0",      # STYLE.md Bulb: warm upper-left catchlight
    "glasses": "#E3C58A",        # STYLE.md Sign gold: delicate round antique-brass spectacles
    "brass": "#C99A54",          # STYLE.md Lamp amber: apron rivets, ferrule & tuning fork stem
    "cardigan": "#5FA39A",       # STYLE.md Spray teal: cozy knit shopkeeper cardigan
    "cardigan-trim": "#3F706A",  # deeper dusk-teal shawl collar, rolled cuffs & ribbed hem
    "shirt": "#E8E4DC",          # STYLE.md UI text: crisp warm cream work shirt under cardigan
    "apron": "#D9CDB4",          # STYLE.md Flyer paper: sturdy canvas luthier's shop apron
    "apron-trim": "#C4B69C",     # warm woven canvas waistband, back bow & pocket body
    "leather": "#6E4628",        # STYLE.md Guitar shade: stitched chestnut leather straps & piping
    "cloth": "#C8483B",          # STYLE.md Poster red: guitar polishing cloth & red pick
    "cloth-stripe": "#E8E4DC",   # STYLE.md UI text: woven cream stripe on polishing cloth
    "pick-gold": "#E3C58A",      # STYLE.md Sign gold: teardrop guitar pick & pencil shaft
    "trousers": "#26262C",       # STYLE.md Jeans: dark charcoal shop trousers
    "trouser-cuff": "#3A3C46",   # STYLE.md Slot edge: neatly turned trouser cuffs
    "boots": "#6E4038",          # STYLE.md Brick: sturdy russet-brown leather workshop boots
    "boot-sole": "#1C1D22",      # STYLE.md UI ground: thick dark rubber work-boot soles
}

#: Metres, to the tops of the rounded bear ears; the registry's `height` for character/shop-owner.
HEIGHT = 1.4

#: Cute rounded bear pom-pom tail nestled snugly against the lower cardigan back.
TAIL = [
    (0.0, 0.562, -0.125),
    (0.0, 0.556, -0.162),
    (0.0, 0.552, -0.194),
]

# Stout, kindly, grounded bear posture: comfortable rounded waist, cozy naturally sloped shoulders,
# sturdy arms clearing the full hips cleanly, plantigrade work boots flat on y = 0, and twin small
# rounded bear ears rigged as ear_l / ear_r.
BIPED = Biped(
    spine=(
        (0.0, 0.540, 0.000),  # hips
        (0.0, 0.685, 0.006),  # spine
        (0.0, 0.855, 0.012),  # chest
        (0.0, 1.015, 0.018),  # neck
        (0.0, 1.080, 0.022),  # head
        (0.0, 1.345, 0.018),  # crown
    ),
    arm=(
        (0.192, 0.946, 0.006),  # cozy smoothly sloped shoulder
        (0.242, 0.765, -0.002), # relaxed elbow clearing hip
        (0.236, 0.585, 0.030),  # furry wrist
        (0.230, 0.490, 0.042),  # bear paw tip
    ),
    leg=(
        (0.088, 0.540, 0.000),  # hip
        (0.088, 0.305, 0.012),  # knee
        (0.088, 0.085, -0.004), # ankle
        (0.088, 0.022, 0.132),  # toe
    ),
    back=(0.0, 0.840, -0.165),
    ears=((0.094, 1.298, 0.003), (0.124, 1.398, -0.002)),
    tail=tuple(TAIL),
    hand=(0.232, 0.530, 0.040),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)

# Stout cozy cardigan torso profile: (y, half_width, front_z, back_z)
CARDIGAN_PROFILE = [
    (0.498, 0.192, 0.138, -0.130),  # inner bottom tuck
    (0.515, 0.212, 0.155, -0.144),  # ribbed cardigan hem lower swell
    (0.548, 0.216, 0.162, -0.148),  # top of ribbed hem band
    (0.610, 0.222, 0.172, -0.152),  # full comfortable bear hips & lower belly
    (0.700, 0.220, 0.174, -0.150),  # cozy soft belly curve under apron sash
    (0.790, 0.212, 0.168, -0.144),  # upper waist
    (0.880, 0.204, 0.160, -0.136),  # broad warm chest
    (0.955, 0.184, 0.142, -0.120),  # cozy sloping shoulders
    (1.005, 0.138, 0.110, -0.090),  # upper shoulder slope into collar
    (1.032, 0.094, 0.084, -0.066),  # neckline base
]

# Smooth, plush storybook bear skull profile (relative to HEAD_ORIGIN): (dy, rx, front_dz, back_dz)
HEAD_ORIGIN = (0.0, 1.072, 0.022)
HEAD_PROFILE = [
    (-0.004, 0.080, 0.066, -0.060),  # warm soft chin underside blending to neck
    (0.020, 0.120, 0.096, -0.086),   # smooth rounded jawline
    (0.046, 0.143, 0.112, -0.104),   # plush lower bear cheeks (zero corner kink!)
    (0.078, 0.150, 0.118, -0.114),   # fullest friendly bear cheeks
    (0.114, 0.146, 0.118, -0.120),   # mid cheeks & rounded occiput
    (0.152, 0.135, 0.112, -0.120),   # eye & temple level
    (0.190, 0.119, 0.100, -0.114),   # gentle brow & full back crown
    (0.226, 0.094, 0.078, -0.094),   # rounded bear forehead
    (0.256, 0.056, 0.048, -0.058),   # soft domed crown cap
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
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Builds a watertight solid cloth shell between outer and inner (rows x cols) grids."""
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

    top_part = row_parts.get(0, part) if row_parts else part
    bot_part = row_parts.get(rows - 2, part) if row_parts else part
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
            band_part = row_parts.get(r, part) if row_parts else part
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
    u_segs: int = 8,
    v_segs: int = 4,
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


def add_surface_strap(
    body: Body,
    samples: Sequence[tuple[float, float, float]],
    half_width: float,
    half_thick: float,
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a flat, zero-twist strap tightly conforming to `torso_surface_point(y, ang, off)`
    so its flat face always lies flush along the torso surface normal (never twisting edge-on!)."""
    pts = [Vector(torso_surface_point(y, ang, off)) for y, ang, off in samples]
    rings: list[list[Point]] = []
    n = len(pts)
    for i, (y, ang, _off) in enumerate(samples):
        p = pts[i]
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        p_out = Vector(torso_surface_point(y, ang, 0.02))
        p_in = Vector(torso_surface_point(y, ang, 0.0))
        rad_n = (p_out - p_in).normalized()
        if y > 0.985:
            rad_n = (rad_n + Vector((0.0, 0.75 * (y - 0.985) / 0.03, 0.0))).normalized()
        n_vec = rad_n - t_vec * rad_n.dot(t_vec)
        if n_vec.length < 1e-4:
            n_vec = Vector((math.sin(ang), 0.3, math.cos(ang)))
        n_vec.normalize()
        w_vec = t_vec.cross(n_vec).normalized()
        rings.append([
            tuple(p + w_vec * half_width + n_vec * half_thick),
            tuple(p - w_vec * half_width + n_vec * half_thick),
            tuple(p - w_vec * half_width - n_vec * half_thick),
            tuple(p + w_vec * half_width - n_vec * half_thick),
        ])
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, smooth=smooth)


def add_ribbon(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: Point,
    part: str,
    skin: Skin | None,
    *,
    sides: int = 4,
    smooth: bool = True,
    tip_extend: float = 0.008,
) -> list[bmesh.types.BMFace]:
    """Sculpts a soft tapered cloth ribbon or strap along `spine`."""
    pts = [Vector(p) for p in spine]
    n_hint = Vector(normal_dir).normalized()
    rings: list[list[Point]] = []
    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        w_vec = t_vec.cross(n_hint)
        if w_vec.length < 1e-5:
            w_vec = t_vec.cross(Vector((0.0, 1.0, 0.0)))
        w_vec.normalize()
        n_vec = w_vec.cross(t_vec).normalized()
        w, th = widths[i], thicknesses[i]
        rings.append([
            tuple(p + w_vec * (w * math.cos(a)) + n_vec * (th * math.sin(a)))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])
    tip = pts[-1] + (pts[-1] - pts[-2]).normalized() * tip_extend
    return add_loft(
        body, rings, part, skin, cap_start=True, cap_end=True, pole_end=tuple(tip), smooth=smooth
    )


def add_guitar_pick(
    body: Body,
    center: Point,
    width: float,
    height: float,
    thickness: float,
    yaw_deg: float,
    tilt_deg: float,
    part: str,
    skin: Skin | None,
) -> list[bmesh.types.BMFace]:
    """Sculpts a classic rounded-triangle teardrop guitar pick with crisp beveled thickness."""
    cx, cy, cz = center
    ry = math.radians(yaw_deg)
    rz = math.radians(tilt_deg)
    cy_v, sy_v = math.cos(ry), math.sin(ry)
    cz_v, sz_v = math.cos(rz), math.sin(rz)

    outline = [
        (0.0, height * 0.52),
        (width * 0.44, height * 0.42),
        (width * 0.48, height * 0.08),
        (0.0, -height * 0.52),
        (-width * 0.48, height * 0.08),
        (-width * 0.44, height * 0.42),
    ]

    def xf(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * cz_v - ly * sz_v
        y1 = lx * sz_v + ly * cz_v
        x2 = x1 * cy_v + lz * sy_v
        z2 = -x1 * sy_v + lz * cy_v
        return (cx + x2, cy + y1, cz + z2)

    hz = thickness * 0.5
    rings = [
        [xf(px, py, -hz) for px, py in outline],
        [xf(px, py, hz) for px, py in outline],
    ]
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, smooth=False)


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


def torso_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the stout cardigan torso at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz = sample_profile(CARDIGAN_PROFILE, y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    sq = 1.0 + 0.04 * (s * s * c * c)
    return ((w * sq + offset) * s, y, cz + (rz * sq + offset) * c)


def head_surface_point(dy: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the sculpted bear skull at relative height `dy` and azimuth `angle_from_front`."""
    ox, oy, oz = HEAD_ORIGIN
    w, fz, bz = sample_profile(HEAD_PROFILE, dy)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    return (ox + (w + offset) * s, oy + dy, oz + cz + (rz + offset) * c)


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    head_and_neck(body)
    face_and_glasses(body)
    for side, x in SIDES.items():
        ear(body, side, x)
    torso_and_cardigan(body)
    apron_and_tools(body)
    polishing_cloth(body)
    for side, x in SIDES.items():
        arm(body, side, x)
        leg_and_boot(body, side, x)
    tail(body)


def head_and_neck(body: Body) -> None:
    """Plump honey-brown bear neck blending smoothly into a single seamless plush bear head with
    softly rounded cheeks, full rounded occiput, and a gentle swept bear crown forelock."""
    neck_skin = blend((0.0, "chest"), (1.01, "neck"), (1.075, "head"), soft=0.035)
    neck_stations = [
        (0.990, 0.086, 0.076, 0.015),
        (1.042, 0.078, 0.072, 0.019),
        (1.094, 0.088, 0.080, 0.022),
    ]
    n_segs = 8
    neck_rings = [
        [
            (
                rx * math.sin(2 * math.pi * i / n_segs),
                y,
                zc + rz * math.cos(2 * math.pi * i / n_segs),
            )
            for i in range(n_segs)
        ]
        for y, rx, rz, zc in neck_stations
    ]
    add_loft(body, neck_rings, "fur", neck_skin, cap_start=True, cap_end=True, smooth=True)

    h_segs = 16
    head_rings: list[list[Point]] = []
    for dy, _, _, _ in HEAD_PROFILE:
        ring_pts = []
        for i in range(h_segs):
            ang = 2 * math.pi * i / h_segs
            s = abs(math.sin(ang))
            cheek_w = (s ** 2.0) * math.exp(-(((dy - 0.075) / 0.048) ** 2))
            ring_pts.append(head_surface_point(dy, ang, 0.005 * cheek_w))
        head_rings.append(ring_pts)

    ox, oy, oz = HEAD_ORIGIN
    add_loft(
        body,
        head_rings,
        "fur",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(ox, oy - 0.012, oz + 0.004),
        pole_end=(ox, oy + 0.270, oz - 0.006),
        smooth=True,
    )

    # Soft, low, smoothly embedded twin-lock bear crown forelock curving warmly over forehead
    add_curved_tube(
        body,
        [
            (-0.036, oy + 0.242, oz + 0.008),
            (-0.006, oy + 0.258, oz + 0.028),
            (0.024, oy + 0.254, oz + 0.046),
            (0.044, oy + 0.238, oz + 0.054),
        ],
        [(0.014, 0.010), (0.016, 0.012), (0.014, 0.010), (0.006, 0.005)],
        "fur-tuft",
        "head",
        sides=5,
        pole_end_extend=0.004,
        up_hint=(0.0, 1.0, 0.0),
    )
    add_curved_tube(
        body,
        [
            (-0.014, oy + 0.250, oz - 0.008),
            (0.014, oy + 0.259, oz + 0.006),
            (0.040, oy + 0.247, oz + 0.020),
        ],
        [(0.011, 0.009), (0.013, 0.010), (0.005, 0.004)],
        "fur-tuft",
        "head",
        sides=4,
        pole_end_extend=0.003,
        up_hint=(0.0, 1.0, 0.0),
    )


def ear(body: Body, side: str, x: int) -> None:
    """Classic smooth rounded bear ear with plump profile and warm recessed inner ear hollow."""
    base = Vector(mirror(BIPED.ears[0], x))
    tip = Vector(mirror(BIPED.ears[1], x))
    ear_bone = f"ear_{side}"
    ear_skin = blend((base.y - 0.015, "head"), (base.y + 0.022, ear_bone), soft=0.022)

    center = base.lerp(tip, 0.48) + Vector((0.002 * x, 0.002, 0.0))
    tilt_z = math.radians(-x * 26.0)
    yaw_y = math.radians(x * 12.0)
    cz_t, sz_t = math.cos(tilt_z), math.sin(tilt_z)
    cy_t, sy_t = math.cos(yaw_y), math.sin(yaw_y)

    def ear_pt(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * cz_t - ly * sz_t
        y1 = lx * sz_t + ly * cz_t
        x2 = x1 * cy_t + lz * sy_t
        z2 = -x1 * sy_t + lz * cy_t
        return (center.x + x2, center.y + y1, center.z + z2)

    e_segs = 14
    e_rings = []
    for dz, r_scale in ((-0.022, 0.62), (-0.009, 0.98), (0.009, 0.98), (0.021, 0.62)):
        e_rings.append([
            ear_pt(0.048 * r_scale * math.cos(a), 0.048 * r_scale * math.sin(a), dz)
            for a in (2 * math.pi * k / e_segs for k in range(e_segs))
        ])
    add_loft(
        body,
        e_rings,
        "fur",
        ear_skin,
        cap_start=True,
        cap_end=True,
        pole_start=ear_pt(0.0, 0.0, -0.027),
        pole_end=ear_pt(0.0, 0.0, 0.025),
        smooth=True,
    )

    in_rings = []
    for dz, r_scale in ((0.015, 0.92), (0.024, 0.72)):
        in_rings.append([
            ear_pt(-0.003 * x + 0.029 * r_scale * math.cos(a), -0.004 + 0.029 * r_scale * math.sin(a), dz)
            for a in (2 * math.pi * k / 8 for k in range(8))
        ])
    add_loft(
        body,
        in_rings,
        "inner-ear",
        ear_skin,
        cap_start=True,
        cap_end=True,
        pole_end=ear_pt(-0.003 * x, -0.004, 0.028),
        smooth=True,
    )


def face_and_glasses(body: Body) -> None:
    """Warm cream bear muzzle, sculpted broad bear nose, friendly upturned smile, kind expressive
    eyes with soft upper eyelids & readable arched brows, and sleek round antique-brass specs."""
    ox, oy, oz = HEAD_ORIGIN

    # 1. Sculpted cream bear muzzle projecting warmly forward with soft rounded jaw
    m_stations = [
        (0.074, 0.078, 0.076, 0.056),
        (0.108, 0.076, 0.073, 0.054),
        (0.140, 0.074, 0.062, 0.046),
        (0.162, 0.073, 0.045, 0.034),
    ]
    m_segs = 10
    m_rings: list[list[Point]] = []
    for dz, yc, hw, hh in m_stations:
        ring_pts = []
        for i in range(m_segs):
            ang = 2 * math.pi * i / m_segs
            s, c = math.sin(ang), math.cos(ang)
            y_mod = 0.90 if c < 0 else 1.05
            x_mod = 1.05 if c < 0 else 0.94
            ring_pts.append((ox + hw * x_mod * s, oy + yc + hh * y_mod * c, oz + dz))
        m_rings.append(ring_pts)

    add_loft(
        body,
        m_rings,
        "muzzle",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.074, oz + 0.172),
        smooth=True,
    )

    # 2. Classic rounded-shield bear nose sitting cleanly atop the snout tip
    nose_stations = [
        (oz + 0.146, oy + 0.112, oy + 0.086, 0.028),
        (oz + 0.165, oy + 0.111, oy + 0.085, 0.029),
        (oz + 0.175, oy + 0.107, oy + 0.088, 0.020),
    ]
    n_rings = []
    for z, yt, yb, hw in nose_stations:
        ym = 0.5 * (yt + yb)
        n_rings.append([
            (0.0, yt, z),
            (hw * 0.72, yt - 0.003, z),
            (hw, ym + 0.004, z),
            (hw * 0.62, yb + 0.004, z),
            (0.0, yb, z),
            (-hw * 0.62, yb + 0.004, z),
            (-hw, ym + 0.004, z),
            (-hw * 0.72, yt - 0.003, z),
        ])
    add_loft(
        body,
        n_rings,
        "nose",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, oy + 0.098, oz + 0.180),
        smooth=True,
    )

    # 3. Philtrum & warm, kindly upturned bear smile
    add_curved_tube(
        body,
        [
            (0.0, oy + 0.087, oz + 0.170),
            (0.0, oy + 0.072, oz + 0.173),
            (0.0, oy + 0.056, oz + 0.168),
        ],
        [0.0020, 0.0022, 0.0020],
        "mouth",
        "head",
        sides=3,
    )
    smile_pts = [
        (-0.042, oy + 0.069, oz + 0.152),
        (-0.022, oy + 0.055, oz + 0.165),
        (0.000, oy + 0.052, oz + 0.168),
        (0.022, oy + 0.055, oz + 0.165),
        (0.042, oy + 0.069, oz + 0.152),
    ]
    add_curved_tube(
        body,
        smile_pts,
        [0.0022, 0.0032, 0.0034, 0.0032, 0.0022],
        "mouth",
        "head",
        sides=3,
    )

    # 4. Warm expressive eyes, soft upper eyelids, and rich readable arched bear brows
    for x in SIDES.values():
        ex, ey, ez = x * 0.050, oy + 0.148, oz + 0.098
        yaw = x * 18.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0255, 0.0275, 0.017),
            "eyes",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-2.0, yaw, 0.0),
        )
        p_center = eye_c + tx_vec * (-x * 0.002) + up_vec * (-0.001) + fwd_vec * 0.0145
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0128, 0.0140, 0.0052),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-2.0, yaw, 0.0),
        )
        c_center = p_center + tx_vec * (-0.0042) + up_vec * 0.0046 + fwd_vec * 0.0038
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0038, 0.0038, 0.0024),
            "eye-shine",
            "head",
            u_segs=5,
            v_segs=3,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        # Warm soft upper eyelid sheet giving kind, gentle shopkeeper expression
        lid_o, lid_i = [], []
        u_vals = (-1.0, -0.45, 0.0, 0.45, 1.0)
        for row_t in (0.0, 1.0):
            ro, ri = [], []
            for u in u_vals:
                inward = -u * x
                edge_y = 0.0148 + 0.0020 * inward - 0.0068 * (u * u)
                top_y = 0.0270 - 0.0072 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0275 * (1.0 - 0.12 * row_t)
                dome_r2 = (lx / 0.029) ** 2 + (ly / 0.029) ** 2
                lz_s = 0.0175 * math.sqrt(max(0.08, 1.0 - min(0.92, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_s + 0.0035)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_s - 0.002)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "fur-tuft", "head", smooth=True)

        lash_pts = []
        for u in (-1.0, -0.45, 0.0, 0.45, 1.0):
            inward = -u * x
            ly = 0.0148 + 0.0020 * inward - 0.0068 * (u * u)
            lx = u * 0.0265
            lz = 0.0168 * math.sqrt(max(0.12, 1.0 - 0.65 * u * u)) + 0.0024
            lash_pts.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * lz))
        add_curved_tube(
            body, lash_pts, [0.0022, 0.0030, 0.0032, 0.0030, 0.0022], "mouth", "head", sides=3
        )

        # Warm rich oak-brown arched bear eyebrows
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            by = 0.0390 + 0.0030 * inward - 0.0085 * (u * u)
            bx = u * 0.029
            bz = 0.0145 * math.sqrt(max(0.15, 1.0 - 0.50 * u * u)) + 0.004
            brow_pts.append(tuple(eye_c + tx_vec * bx + up_vec * by + fwd_vec * bz))
            r_scale = 1.0 - 0.28 * (u * u)
            brow_rads.append((0.0048 * r_scale, 0.0056 * r_scale))
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=3)

        # 5. Sleek round antique-brass spectacles curving snugly back along the temples
        lens_c = Vector((x * 0.052, oy + 0.140, oz + 0.119))
        rx_g, ry_g = 0.032, 0.0295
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
            [0.0035] * len(rim_pts),
            "glasses",
            "head",
            sides=4,
            closed=True,
            up_hint=tuple(g_fwd),
        )

        outer_hinge = lens_c + g_tx * (x * rx_g) + g_up * 0.003
        temple_mid = head_surface_point(0.146, x * math.radians(56.0), 0.003)
        temple_back = head_surface_point(0.151, x * math.radians(88.0), 0.002)
        temple_hook = head_surface_point(0.138, x * math.radians(108.0), 0.000)
        add_curved_tube(
            body,
            [tuple(outer_hinge), temple_mid, temple_back, temple_hook],
            [0.0028, 0.0024, 0.0023, 0.0019],
            "glasses",
            "head",
            sides=3,
            up_hint=(0.0, 1.0, 0.0),
        )

    bridge_pts = [
        (-0.021, oy + 0.144, oz + 0.126),
        (-0.010, oy + 0.150, oz + 0.131),
        (0.000, oy + 0.152, oz + 0.133),
        (0.010, oy + 0.150, oz + 0.131),
        (0.021, oy + 0.144, oz + 0.126),
    ]
    add_curved_tube(body, bridge_pts, [0.0033] * len(bridge_pts), "glasses", "head", sides=3)


def torso_and_cardigan(body: Body) -> None:
    """Stout cozy spray-teal knit cardigan with contrast ribbed hem band, crisp cream work shirt
    V-neck & folded shirt collar, snug shawl collar tucked cleanly under the apron bib, and
    trouser pelvis base."""
    segs = 14
    rings = [
        [torso_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in CARDIGAN_PROFILE
    ]
    add_loft(
        body,
        rings,
        "cardigan",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.492, 0.002),
        pole_end=(0.0, 1.036, 0.014),
        smooth=True,
        row_parts={0: "cardigan-trim", 1: "cardigan-trim"},
    )

    # Cream work shirt chest inset at upper V-neck
    shirt_ys = [0.915, 0.975, 1.033]
    s_o, s_i = [], []
    for y in shirt_ys:
        t_up = (y - 0.915) / (1.033 - 0.915)
        max_ang = math.radians(24.0 + 20.0 * t_up)
        ro, ri = [], []
        for iu in range(5):
            u = -1.0 + 2.0 * iu / 4
            ang = u * max_ang
            ro.append(torso_surface_point(y, ang, 0.008))
            ri.append(torso_surface_point(y, ang, -0.003))
        s_o.append(ro)
        s_i.append(ri)
    add_solid_sheet(body, s_o, s_i, "shirt", TORSO_SKIN, smooth=True)

    # Crisp folded cream shirt collar wings tucked cleanly inside the shawl collar at back
    collar_skin = blend((0.0, "chest"), (1.01, "neck"), soft=0.03)
    for x in SIDES.values():
        c_pts = [
            torso_surface_point(1.028, x * math.radians(130.0), 0.002),
            torso_surface_point(1.028, x * math.radians(84.0), 0.008),
            torso_surface_point(1.020, x * math.radians(44.0), 0.013),
            torso_surface_point(0.996, x * math.radians(18.0), 0.014),
        ]
        add_curved_tube(
            body,
            c_pts,
            [(0.008, 0.005), (0.011, 0.007), (0.014, 0.008), (0.009, 0.006)],
            "shirt",
            collar_skin,
            sides=4,
            up_hint=(0.0, 1.0, 0.0),
        )

    for by_b in (0.992, 0.966):
        add_ellipsoid(
            body,
            torso_surface_point(by_b, 0.0, 0.011),
            (0.0068, 0.0068, 0.0035),
            "brass",
            "chest",
            u_segs=6,
            v_segs=3,
        )

    # Cozy folded deeper-teal knit shawl collar framing the V-neck & wrapping cleanly over back nape
    shawl_left = [
        (0.935, math.radians(26.0), 0.004),
        (0.972, math.radians(35.0), 0.009),
        (1.008, math.radians(52.0), 0.011),
        (1.032, math.radians(96.0), 0.011),
        (1.040, math.radians(146.0), 0.011),
    ]
    shawl_path = [torso_surface_point(y, ang, off) for y, ang, off in shawl_left]
    shawl_path.append(torso_surface_point(1.041, math.pi, 0.011))
    shawl_path.extend(torso_surface_point(y, -ang, off) for y, ang, off in reversed(shawl_left))
    add_curved_tube(
        body,
        shawl_path,
        [(0.010, 0.014)] * len(shawl_path),
        "cardigan-trim",
        collar_skin,
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Grounded charcoal trouser pelvis block extending cleanly down to y = 0.440
    pelvis_rings = [
        [
            (0.150 * math.sin(a), 0.440, 0.106 * math.cos(a))
            for a in (2 * math.pi * i / 8 for i in range(8))
        ],
        [
            (0.178 * math.sin(a), 0.535, 0.125 * math.cos(a))
            for a in (2 * math.pi * i / 8 for i in range(8))
        ],
    ]
    add_loft(body, pelvis_rings, "trousers", "hips", cap_start=True, cap_end=False, smooth=True)


def apron_and_tools(body: Body) -> None:
    """Tailored canvas-and-leather luthier's shop apron: softly pleated skirt cleanly clearing the
    cardigan hem, crisp raised waistband, snug back bow & tails, smooth surface-aligned leather
    cross-back straps, divided front pockets with brass rivets, tuning fork, pencil, and picks."""
    # 1. Apron skirt (y = 0.456..0.742): clears cardigan hem cleanly with zero teal poke-through!
    skirt_ys = [0.456, 0.484, 0.562, 0.652, 0.742]
    n_u = 10
    sk_o, sk_i = [], []
    for y in skirt_ys:
        t_down = 1.0 - (y - 0.456) / (0.742 - 0.456)
        max_ang = math.radians(82.0 - 4.0 * t_down)
        thick = 0.008
        ro, ri = [], []
        for iu in range(n_u):
            u = -1.0 + 2.0 * iu / (n_u - 1)
            ang = u * max_ang
            edge_hug = 1.0 - 0.48 * (u * u)
            base_lift = 0.012 + (0.016 * edge_hug) * (t_down ** 1.2)
            corner_lift = 0.010 * (t_down ** 2.0) * (u ** 4)
            pleat = 0.0042 * (t_down ** 1.2) * math.cos(u * math.pi * 3.0) * edge_hug
            ro.append(torso_surface_point(y + corner_lift, ang, base_lift + pleat))
            ri.append(torso_surface_point(y + corner_lift, ang, base_lift + pleat - thick))
        sk_o.append(ro)
        sk_i.append(ri)
    add_solid_sheet(
        body,
        sk_o,
        sk_i,
        "apron",
        TORSO_SKIN,
        smooth=True,
        row_parts={0: "apron-trim"},
    )

    # 2. Apron bib (y = 0.742..0.958) tucked cleanly INSIDE the raised waistband
    bib_ys = [0.742, 0.828, 0.905, 0.942, 0.958]
    n_bu = 5
    bib_o, bib_i = [], []
    for y in bib_ys:
        t_up = (y - 0.742) / (0.958 - 0.742)
        max_ang = math.radians(50.0 - 17.0 * (t_up ** 0.9))
        lift = 0.0165
        ro, ri = [], []
        for iu in range(n_bu):
            u = -1.0 + 2.0 * iu / (n_bu - 1)
            ang = u * max_ang
            ro.append(torso_surface_point(y, ang, lift))
            ri.append(torso_surface_point(y, ang, lift - 0.008))
        bib_o.append(ro)
        bib_i.append(ri)
    add_solid_sheet(
        body,
        bib_o,
        bib_i,
        "apron",
        TORSO_SKIN,
        smooth=True,
        row_parts={3: "leather"},
    )

    # 3. Full 360-degree wrap-around canvas waistband
    n_wb = 14
    wb_o, wb_i = [], []
    for y in (0.725, 0.743, 0.761):
        bulge = 0.0025 if y == 0.743 else 0.0
        ro, ri = [], []
        for iu in range(n_wb):
            ang = 2 * math.pi * iu / n_wb
            front_w = max(0.0, math.cos(ang))
            outer_off = 0.012 + 0.014 * (front_w ** 0.7) + bulge
            ro.append(torso_surface_point(y, ang, outer_off))
            ri.append(torso_surface_point(y, ang, outer_off - 0.011))
        wb_o.append(ro)
        wb_i.append(ri)
    add_solid_sheet(body, wb_o, wb_i, "apron-trim", TORSO_SKIN, smooth=True, close_u=True)

    # 4. Snug apron back bow + gently draped ribbon tails hugging the cardigan & framing bear tail
    bx, by, bz = torso_surface_point(0.743, math.pi, 0.013)
    add_ellipsoid(
        body, (bx, by, bz - 0.004), (0.018, 0.014, 0.011), "apron-trim", TORSO_SKIN, u_segs=6, v_segs=3
    )
    for x in SIDES.values():
        loop_spine = [
            (bx + x * 0.010, by, bz - 0.002),
            (bx + x * 0.044, by + 0.018, bz - 0.010),
            (bx + x * 0.066, by + 0.004, bz - 0.008),
            (bx + x * 0.050, by - 0.014, bz - 0.007),
            (bx + x * 0.012, by - 0.004, bz - 0.002),
        ]
        add_curved_tube(
            body,
            loop_spine,
            [(0.008, 0.005), (0.013, 0.007), (0.015, 0.007), (0.012, 0.006), (0.008, 0.005)],
            "apron-trim",
            TORSO_SKIN,
            sides=4,
            up_hint=(0.0, 0.0, -1.0),
        )
        extra = 0.012 if x > 0 else 0.0
        tail_spine = [
            torso_surface_point(0.736, math.pi - x * math.radians(5.0), 0.012),
            torso_surface_point(0.698, math.pi - x * math.radians(14.0), 0.008),
            torso_surface_point(0.654 - extra * 0.5, math.pi - x * math.radians(22.0), 0.007),
            torso_surface_point(0.616 - extra, math.pi - x * math.radians(27.0), 0.007),
        ]
        add_ribbon(
            body,
            tail_spine,
            widths=[0.009, 0.013, 0.016, 0.012],
            thicknesses=[0.0035, 0.0035, 0.0030, 0.0025],
            normal_dir=(x * 0.16, 0.0, -1.0),
            part="apron-trim",
            skin=TORSO_SKIN,
            sides=4,
        )

    # 5. Smooth zero-twist surface-aligned flat chestnut-leather cross-back luthier straps
    strap_skin = blend((0.0, "spine"), (0.78, "chest"), (1.01, "neck"), soft=0.05)
    for x in SIDES.values():
        over = 0.0025 if x > 0 else 0.0
        strap_samples = [
            (0.950, x * math.radians(31.0), 0.018),
            (0.985, x * math.radians(42.0), 0.010),
            (1.010, x * math.radians(82.0), 0.006),
            (0.985, x * math.radians(122.0), 0.0045),
            (0.935, x * math.radians(146.0), 0.0045),
            (0.885, x * math.radians(162.0), 0.0045 + over * 0.45),
            (0.838, math.pi, 0.0045 + over),
            (0.792, -x * math.radians(156.0), 0.0045 + over * 0.45),
            (0.748, -x * math.radians(122.0), 0.0045),
        ]
        add_surface_strap(body, strap_samples, 0.0115, 0.0035, "leather", strap_skin, smooth=True)
        add_ellipsoid(
            body,
            torso_surface_point(0.946, x * math.radians(30.5), 0.021),
            (0.010, 0.010, 0.005),
            "brass",
            "chest",
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, x * 28.0, 0.0),
        )

    x_center = torso_surface_point(0.838, math.pi, 0.010)
    add_ellipsoid(body, x_center, (0.016, 0.016, 0.005), "brass", "chest", u_segs=6, v_segs=3)

    # 6. Small chest bib pick-pocket holding twin crisp teardrop guitar picks (Red & Gold!)
    cp_ys = [0.835, 0.876, 0.896, 0.905]
    cp_o, cp_i = [], []
    for iy, y in enumerate(cp_ys):
        ro, ri = [], []
        for iu in range(4):
            u = -1.0 + 2.0 * iu / 3
            ang = math.radians(-16.0 + u * 14.0)
            lift = 0.022 + (0.002 if iy >= 2 else 0.0)
            ro.append(torso_surface_point(y, ang, lift + 0.0025 * (1.0 - u * u)))
            ri.append(torso_surface_point(y, ang, 0.014))
        cp_o.append(ro)
        cp_i.append(ri)
    add_solid_sheet(
        body, cp_o, cp_i, "apron-trim", TORSO_SKIN, smooth=True, row_parts={2: "leather"}
    )

    for ang_deg, tilt, p_part, dz_off in (
        (-21.5, -16.0, "cloth", 0.000),
        (-10.0, 18.0, "pick-gold", 0.003),
    ):
        pc = torso_surface_point(0.912, math.radians(ang_deg), 0.021 + dz_off)
        add_guitar_pick(body, pc, 0.032, 0.038, 0.005, ang_deg, tilt, p_part, "chest")

    # 7. Divided front luthier waist utility pocket with stitched leather top piping + brass rivets
    pok_ys = [0.538, 0.592, 0.642, 0.654]
    n_pu = 5
    pok_o, pok_i = [], []
    for iy, y in enumerate(pok_ys):
        t_down = 1.0 - (y - 0.456) / (0.742 - 0.456)
        max_ang = math.radians(35.0)
        base_lift = 0.022 + 0.016 * (t_down ** 1.2) + (0.0022 if iy >= 2 else 0.0)
        ro, ri = [], []
        for iu in range(n_pu):
            u = -1.0 + 2.0 * iu / (n_pu - 1)
            ang = u * max_ang
            pouch = 0.005 * (1.0 - u * u) - 0.0022 * math.exp(-((u * 4.5) ** 2))
            ro.append(torso_surface_point(y, ang, base_lift + pouch))
            ri.append(torso_surface_point(y, ang, base_lift - 0.008))
        pok_o.append(ro)
        pok_i.append(ri)
    add_solid_sheet(
        body, pok_o, pok_i, "apron-trim", TORSO_SKIN, smooth=True, row_parts={2: "leather"}
    )

    for sx in (-1, 1):
        add_ellipsoid(
            body,
            torso_surface_point(0.648, math.radians(sx * 32.5), 0.029),
            (0.006, 0.006, 0.0035),
            "brass",
            TORSO_SKIN,
            u_segs=5,
            v_segs=3,
        )

    div_pts = [
        torso_surface_point(y, 0.0, 0.024 + 0.016 * ((1.0 - (y - 0.456) / 0.286) ** 1.2))
        for y in (0.544, 0.594, 0.644)
    ]
    add_curved_tube(body, div_pts, [0.0022, 0.0022, 0.0022], "leather", TORSO_SKIN, sides=3)

    # 8. Gleaming brass tuning fork peeking proudly from her left waist pocket
    tf_base = Vector(torso_surface_point(0.650, math.radians(17.5), 0.030))
    add_curved_tube(
        body,
        [tuple(tf_base + Vector((0.0, -0.026, -0.002))), tuple(tf_base + Vector((0.004, 0.010, 0.0)))],
        [0.0042, 0.0042],
        "brass",
        TORSO_SKIN,
        sides=4,
    )
    fork_pts = [
        tuple(tf_base + Vector((-0.012, 0.072, 0.004))),
        tuple(tf_base + Vector((-0.011, 0.026, 0.002))),
        tuple(tf_base + Vector((0.004, 0.010, 0.000))),
        tuple(tf_base + Vector((0.019, 0.024, -0.002))),
        tuple(tf_base + Vector((0.022, 0.070, -0.004))),
    ]
    add_curved_tube(body, fork_pts, [0.0042] * len(fork_pts), "glasses", TORSO_SKIN, sides=4)

    # 9. Luthier's yellow-gold shop pencil with brass ferrule & red eraser in right waist pocket
    p_bot = Vector(torso_surface_point(0.628, math.radians(-14.0), 0.030))
    p_top = Vector(torso_surface_point(0.710, math.radians(-24.0), 0.033))
    p_fer0 = p_bot.lerp(p_top, 0.76)
    p_fer1 = p_bot.lerp(p_top, 0.87)
    add_curved_tube(body, [tuple(p_bot), tuple(p_fer0)], [0.0056, 0.0056], "pick-gold", TORSO_SKIN, sides=4)
    add_curved_tube(body, [tuple(p_fer0), tuple(p_fer1)], [0.0059, 0.0059], "brass", TORSO_SKIN, sides=4)
    add_curved_tube(body, [tuple(p_fer1), tuple(p_top)], [0.0056, 0.0052], "cloth", TORSO_SKIN, sides=4)


def polishing_cloth(body: Body) -> None:
    """Folded warm crimson guitar-polishing cloth with crisp cream stripes draped neatly over her
    front-right apron waistband (never peeking in back view or grazing her arm)."""
    cloth_rows = [
        (0.734, 0.024, 0.78, 0.000),
        (0.762, 0.034, 0.84, 0.002),
        (0.735, 0.041, 0.92, 0.004),
        (0.628, 0.043, 1.00, 0.006),  # stripe 1
        (0.612, 0.044, 1.01, 0.006),
        (0.596, 0.044, 1.02, 0.006),  # stripe 2
        (0.580, 0.045, 1.02, 0.006),
        (0.556, 0.045, 1.03, 0.007),
    ]
    n_u = 4
    center_ang = math.radians(-46.5)
    half_span = math.radians(12.8)
    thick = 0.0085

    og, ig = [], []
    for iy, (y, lift, ws, wv) in enumerate(cloth_rows):
        ro, ri = [], []
        for iu in range(n_u):
            u = -1.0 + 2.0 * iu / (n_u - 1)
            ang = center_ang + u * half_span * ws
            ripple = wv * math.cos(u * math.pi * 1.5)
            hem_w = 0.0035 * math.sin(u * math.pi * 1.3) if iy == len(cloth_rows) - 1 else 0.0
            edge_t = thick * (0.68 + 0.32 * math.cos(u * math.pi * 0.5))
            ro.append(torso_surface_point(y + hem_w, ang, lift + ripple))
            ri.append(torso_surface_point(y + hem_w, ang, lift + ripple - edge_t))
        og.append(ro)
        ig.append(ri)

    add_solid_sheet(
        body,
        og,
        ig,
        "cloth",
        TORSO_SKIN,
        smooth=True,
        row_parts={3: "cloth-stripe", 5: "cloth-stripe"},
    )


def arm(body: Body, side: str, x: int) -> None:
    """Single continuous rolled-sleeve knit cardigan upper arm flowing seamlessly from a soft
    sloped shoulder into a plump turned-up ribbed cuff, honey-fur forearm, and plush bear paw."""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    arm_skin = blend(
        (0.0, h_bone),
        (wrist.y - 0.02, f_bone),
        (elbow.y, u_bone),
        (shoulder.y + 0.015, "chest"),
        soft=0.055,
    )

    cuff_pt = elbow.lerp(wrist, 0.24)
    sleeve_spine = [
        tuple(shoulder + Vector((-0.055 * x, 0.005, 0.0))),
        tuple(shoulder + Vector((-0.012 * x, -0.005, 0.0))),
        tuple(shoulder.lerp(elbow, 0.35) + Vector((0.012 * x, 0.0, -0.002))),
        tuple(elbow),
        tuple(cuff_pt),
    ]
    add_curved_tube(
        body,
        sleeve_spine,
        [0.052, 0.062, 0.060, 0.055, 0.052],
        "cardigan",
        arm_skin,
        sides=9,
        smooth=True,
    )

    cuff_top = elbow.lerp(wrist, 0.14)
    cuff_mid = elbow.lerp(wrist, 0.24)
    cuff_bot = elbow.lerp(wrist, 0.34)
    add_curved_tube(
        body,
        [tuple(cuff_top), tuple(cuff_mid), tuple(cuff_bot)],
        [0.055, 0.061, 0.054],
        "cardigan-trim",
        arm_skin,
        sides=9,
        smooth=True,
    )

    forearm_skin = blend((0.0, h_bone), (wrist.y - 0.01, f_bone), soft=0.04)
    palm_c = wrist.lerp(tip, 0.42) + Vector((0.0, 0.004, 0.004))
    fore_spine = [
        tuple(elbow.lerp(wrist, 0.26)),
        tuple(elbow.lerp(wrist, 0.58)),
        tuple(wrist),
        tuple(palm_c),
    ]
    add_curved_tube(
        body,
        fore_spine,
        [0.044, 0.040, 0.033, 0.030],
        "fur",
        forearm_skin,
        sides=7,
        smooth=True,
    )

    add_ellipsoid(
        body,
        tuple(palm_c),
        (0.030, 0.044, 0.038),
        "fur",
        h_bone,
        u_segs=8,
        v_segs=4,
        rot_xyz=(6.0, 0.0, -x * 6.0),
    )
    th0 = palm_c + Vector((-0.015 * x, 0.014, 0.020))
    th1 = palm_c + Vector((-0.021 * x, -0.010, 0.034))
    th2 = palm_c + Vector((-0.014 * x, -0.030, 0.030))
    add_curved_tube(
        body,
        [tuple(th0), tuple(th1), tuple(th2)],
        [0.014, 0.012, 0.009],
        "fur",
        h_bone,
        sides=4,
        pole_end_extend=0.004,
    )
    for dz_f, dy_len, dx_f in ((0.015, 0.043, -0.002), (0.001, 0.047, 0.001), (-0.013, 0.041, 0.002)):
        f0 = palm_c + Vector((dx_f * x, -0.018, dz_f))
        f1 = palm_c + Vector(((dx_f - 0.003) * x, -dy_len, dz_f + 0.004))
        add_curved_tube(
            body,
            [tuple(f0), tuple(f1)],
            [0.0125, 0.0095],
            "fur",
            h_bone,
            sides=4,
            pole_end_extend=0.005,
        )


def leg_and_boot(body: Body, side: str, x: int) -> None:
    """Grounded dark charcoal work trousers with turned cuffs and sturdy russet leather workshop
    boots resting flat on y = 0 with dark rubber soles and crisp cream lace bars."""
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

    cuff_y = ankle.y + 0.042
    trouser_spine = [
        tuple(hip + Vector((0.0, 0.025, 0.0))),
        tuple(knee),
        tuple(knee.lerp(ankle, 0.55)),
        (ankle.x, cuff_y, ankle.z),
    ]
    add_curved_tube(
        body,
        trouser_spine,
        [0.074, 0.063, 0.057, 0.053],
        "trousers",
        leg_skin,
        sides=8,
        smooth=True,
    )

    add_curved_tube(
        body,
        [(ankle.x, cuff_y + 0.014, ankle.z), (ankle.x, cuff_y - 0.008, ankle.z), (ankle.x, cuff_y - 0.026, ankle.z)],
        [0.056, 0.059, 0.055],
        "trouser-cuff",
        shin_b,
        sides=8,
        smooth=True,
    )

    boot_skin = blend((0.0, foot_b), (ankle.y + 0.02, shin_b), soft=0.028)
    add_curved_tube(
        body,
        [(ankle.x, cuff_y - 0.010, ankle.z), (ankle.x, ankle.y, ankle.z), (ankle.x, 0.044, ankle.z + 0.004)],
        [0.048, 0.050, 0.052],
        "boots",
        boot_skin,
        sides=8,
        smooth=True,
    )

    ax, az = ankle.x, ankle.z
    boot_stations = [
        (az - 0.058, 0.022, 0.072, 0.044),
        (az - 0.010, 0.022, 0.088, 0.054),
        (az + 0.056, 0.022, 0.072, 0.056),
        (az + 0.114, 0.022, 0.060, 0.050),
        (az + 0.140, 0.024, 0.044, 0.034),
    ]
    b_rings = []
    for z, yb, yt, hw in boot_stations:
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
        "boots",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_end=(ax, 0.034, az + 0.148),
        smooth=True,
    )

    sole_stations = [
        (az - 0.064, 0.048),
        (az + 0.010, 0.059),
        (az + 0.095, 0.057),
        (az + 0.146, 0.038),
    ]
    s_rings = []
    for z, hw in sole_stations:
        s_rings.append([
            (ax + hw * 0.92, 0.024, z),
            (ax + hw, 0.012, z),
            (ax + hw * 0.92, 0.000, z),
            (ax - hw * 0.92, 0.000, z),
            (ax - hw, 0.012, z),
            (ax - hw * 0.92, 0.024, z),
        ])
    add_loft(
        body,
        s_rings,
        "boot-sole",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_end=(ax, 0.012, az + 0.154),
        smooth=False,
    )

    for ly, lz in ((0.085, az + 0.042), (0.072, az + 0.062), (0.060, az + 0.080)):
        add_curved_tube(
            body,
            [(ax - 0.022, ly, lz), (ax, ly + 0.0045, lz + 0.0035), (ax + 0.022, ly, lz)],
            [0.0035, 0.0037, 0.0035],
            "apron",
            foot_b,
            sides=3,
        )


def tail(body: Body) -> None:
    """Adorable plump rounded bear pom-pom tail nestled snugly against the lower cardigan back."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((t0.z, "hips"), (t1.z, "tail_1"), (t2.z, "tail_2"), axis=2, soft=0.04)
    add_ellipsoid(
        body,
        (0.0, t1.y, -0.154),
        (0.048, 0.046, 0.048),
        "fur",
        tail_skin,
        u_segs=8,
        v_segs=4,
        rot_xyz=(-10.0, 0.0, 0.0),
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
    clips(rig, BIPED, Style(stride=0.80, knee=0.88, waddle=2.8))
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
