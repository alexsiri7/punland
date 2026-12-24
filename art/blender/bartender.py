"""The bartender at The Three Crows: a young panther behind the bar, black-furred with faint
ghost rosettes, gold eyes and short rounded ears, a long low tail with a curl at its tip. She
wears a teal shirt with its sleeves rolled up past the elbow, dark trousers and boots, a red
waist apron tied on, a striped bar towel over her left shoulder and a brass bar-key pin. She is
built on the protagonist's feline frame (art/blender/protagonist.py), so the two cats share the
game's angular, two-tone, no-outline look (docs/design/STYLE.md), grown a fifth bigger: about
1.76 m to her ear tips, so her shoulders clear the bar.

    blender -b --factory-startup --python art/blender/bartender.py -- \\
        --out frontend/public/models/characters/bartender.glb \\
        [--previews docs/screenshots/blender/bartender]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, her left +X.
"""

import math
import os
import sys
from collections.abc import Callable, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette from docs/design/STYLE.md and board 2 (docs/design/canvas/Character.dc.html).
COLOURS = {
    "fur": "#26272E",  # STYLE.md Slot: black panther fur
    "fur-stripe": "#3A3C46",  # STYLE.md Slot edge: faint ghost rosettes and the lit side's sheen
    "muzzle": "#3A3C46",  # STYLE.md Slot edge: her muzzle, a tone up from the fur
    "nose": "#141218",  # STYLE.md Cast shadow: dark panther nose
    "inner-ear": "#6E6478",  # STYLE.md Haze violet: inner ear
    "eyes": "#E3C58A",  # STYLE.md Sign gold: a panther's gold eyes
    "pupils": "#141218",  # STYLE.md Cast shadow: pupils
    "eye-shine": "#FFE3A0",  # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#141218",  # lid line
    "brows": "#3A3C46",  # brows, a tone up from the fur
    "mouth": "#141218",  # her small knowing smile and whiskers
    "mouth-inside": "#141218",  # STYLE.md Cast shadow: dark interior of open talking mouth
    "hoodie": "#5FA39A",  # STYLE.md Spray teal: her shirt
    "hoodie-band": "#4E8A82",  # the rolled sleeves and the shirt's hem, a tone down
    "hood-inner": "#3E6E68",  # inside the shirt's collar
    "drawstrings": "#CFC9BE",
    "aglets": "#9A968C",
    "badge": "#C99A54",  # STYLE.md Lamp amber: brass bar-key pin
    "strap": "#18181C",
    "brass": "#C99A54",  # STYLE.md Lamp amber
    "apron": "#C8483B",  # STYLE.md Poster red: waist apron
    "apron-straps": "#8E3A32",  # the apron's ties and waistband, a tone down
    "towel": "#F4EFE6",  # folded bar towel
    "towel-stripe": "#2E3A52",  # STYLE.md Dusk blue: woven towel stripes
    "jeans": "#2E3A52",  # STYLE.md Dusk blue: dark work trousers
    "jeans-rip": "#2E3A52",  # (no rip: the same trousers)
    "high-tops": "#4A3A30",  # dark brown work boots
    "shoe-trim": "#3A2E26",  # boot laces and heel tab
    "soles": "#141218",  # boot soles
}

#: Metres, with the ears, after SCALE; the registry's `height` for character/bartender.
HEIGHT = 1.47 * 1.2

#: How much bigger than the cat's frame she is built: a panther, a head taller than the cat.
SCALE = 1.2

#: The tail's joints: low and long, a panther's, sweeping down behind her and curling up at the tip.
TAIL = [
    (0.020, 0.625, -0.100),
    (0.070, 0.470, -0.250),
    (0.120, 0.270, -0.330),
    (0.150, 0.150, -0.285),
    (0.165, 0.225, -0.190),
]

# Lanky teenage posture: narrow shoulders, long relaxed arms with paws past the hem, slight
# forward slouch in spine & neck, plantigrade legs grounded cleanly at y = 0.
BIPED = Biped(
    spine=(
        (0.0, 0.60, 0.00),  # hips
        (0.0, 0.75, 0.004),  # spine
        (0.0, 0.93, 0.015),  # chest
        (0.0, 1.09, 0.030),  # neck
        (0.0, 1.155, 0.038),  # head
        (0.0, 1.370, 0.036),  # crown
    ),
    arm=(
        (0.138, 1.055, 0.024),  # narrow sloped shoulder
        (0.172, 0.835, 0.015),  # relaxed elbow
        (0.176, 0.615, 0.034),  # wrist at ribbed cuff
        (0.172, 0.520, 0.044),  # paw tip past hoodie hem
    ),
    leg=(
        (0.072, 0.62, 0.0),  # hip (PILOT_LEG = 0.62 in lib/clips.py)
        (0.072, 0.36, 0.004),  # knee
        (0.072, 0.09, 0.0),  # ankle
        (0.072, 0.025, 0.135),  # toe
    ),
    back=(0.02, 0.85, -0.17),
    ears=((0.068, 1.325, 0.032), (0.094, 1.405, 0.028)),
    tail=tuple(TAIL),
    hand=(0.174, 0.555, 0.042),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)

#: How much of the cat's ear height a panther's short round ear keeps.
EAR_SQUASH = 0.5

# Hoodie torso profile: (y, half_width, front_z, back_z)
HOODIE_PROFILE = [
    (0.600, 0.140, 0.094, -0.092),  # bottom hem inner tuck
    (0.618, 0.150, 0.102, -0.098),  # ribbed hem lower swell
    (0.642, 0.152, 0.104, -0.099),  # top of ribbed waistband
    (0.652, 0.157, 0.109, -0.102),  # gentle pullover blousing above band
    (0.730, 0.154, 0.108, -0.098),  # lower torso
    (0.830, 0.148, 0.108, -0.092),  # slim waist/midriff
    (0.940, 0.150, 0.114, -0.084),  # chest (slight forward slouch)
    (1.020, 0.146, 0.114, -0.074),  # upper chest
    (1.070, 0.122, 0.104, -0.056),  # sloping shoulders into collar base
    (1.105, 0.088, 0.088, -0.036),  # neckline under folded collar
]

# Cat head profile (relative to HEAD_ORIGIN): (dy, rx, front_dz, back_dz)
HEAD_ORIGIN = (0.0, 1.140, 0.040)
HEAD_PROFILE = [
    (-0.004, 0.052, 0.050, -0.044),  # chin underside blending cleanly to neck
    (0.018, 0.088, 0.084, -0.070),  # soft rounded jawline
    (0.050, 0.116, 0.100, -0.088),  # rounded feline lower cheeks
    (0.086, 0.125, 0.106, -0.099),  # fullest friendly cat cheeks
    (0.124, 0.120, 0.104, -0.104),  # eye & temple level
    (0.162, 0.107, 0.095, -0.098),  # brow & upper temples
    (0.196, 0.084, 0.076, -0.082),  # upper forehead
    (0.220, 0.050, 0.046, -0.050),  # crown cap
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
        rings.append(
            [
                xform(rx * cp * math.cos(t), ry * sp, rz * cp * math.sin(t))
                for t in (2 * math.pi * iu / u_segs for iu in range(u_segs))
            ]
        )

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
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
    pole_end_extend: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth (optionally elliptical) tube along a 3D polyline `spine`."""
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
        rings.append(
            [
                tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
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


def hoodie_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the hoodie torso at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz = sample_profile(HOODIE_PROFILE, y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    sq = 1.0 + 0.05 * (s * s * c * c)
    return ((w * sq + offset) * s, y, cz + (rz * sq + offset) * c)


def head_surface_point(dy: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the sculpted cat skull at relative height `dy` and azimuth `angle_from_front`."""
    ox, oy, oz = HEAD_ORIGIN
    w, fz, bz = sample_profile(HEAD_PROFILE, dy)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    return (ox + (w + offset) * s, oy + dy, oz + cz + (rz + offset) * c)


def catmull_rom(
    points: Sequence[Point], subdivisions: int = 3, closed: bool = False
) -> list[Vector]:
    """Subdivides a 3D control polyline with smooth Catmull-Rom splines."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return pts
    if closed:
        out: list[Vector] = []
        for i in range(n):
            p0 = pts[(i - 1) % n]
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            p3 = pts[(i + 2) % n]
            for k in range(subdivisions):
                t = k / subdivisions
                t2 = t * t
                t3 = t2 * t
                pt = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                out.append(pt)
        return out
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        steps = subdivisions if i < len(ext) - 3 else subdivisions + 1
        for k in range(steps):
            t = k / subdivisions
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pt)
    return out


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    """Her fur, face, ears, shirt, arms, legs and tail; the apron and towel go on in main."""
    head_and_neck(body)
    face_details(body)
    for side, x in SIDES.items():
        ear(body, side, x)
    torso_and_hood(body)
    for side, x in SIDES.items():
        arm(body, side, x)
        leg(body, side, x)
    tail(body)


def head_and_neck(body: Body) -> None:
    """Slender ginger neck emerging from the folded hoodie collar, smooth sculpted cat head
    with soft feline cheek curve, sleek flush tabby forehead & temple stripes, and playful crown
    tuft."""
    # 1. Smooth ginger neck blending cleanly from chest -> neck -> head
    neck_skin = blend((0.0, "chest"), (1.08, "neck"), (1.145, "head"), soft=0.03)
    neck_stations = [
        (1.065, 0.052, 0.048, 0.028),
        (1.098, 0.047, 0.045, 0.034),
        (1.128, 0.045, 0.044, 0.038),
        (1.158, 0.050, 0.048, 0.040),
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

    # 2. Smooth 16-segment sculpted feline head (warm rounded oval with gentle cheek fullness)
    h_segs = 16
    head_rings: list[list[Point]] = []
    for dy, _, _, _ in HEAD_PROFILE:
        ring_pts = []
        for i in range(h_segs):
            ang = 2 * math.pi * i / h_segs
            side_w = (abs(math.sin(ang)) ** 3) * math.exp(-(((dy - 0.078) / 0.036) ** 2))
            ring_pts.append(head_surface_point(dy, ang, 0.0045 * side_w))
        head_rings.append(ring_pts)

    ox, oy, oz = HEAD_ORIGIN
    add_loft(
        body,
        head_rings,
        "fur",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(ox, oy - 0.012, oz + 0.005),
        pole_end=(ox, oy + 0.232, oz - 0.002),
        smooth=True,
    )

    # 3. Sleek flush tabby forehead scalloped M-marking (hugging skull closely, Board 2!)
    for ang_deg, dy_bot, dy_top, hw in (
        (0.0, 0.168, 0.219, 0.010),
        (19.0, 0.175, 0.216, 0.008),
        (-19.0, 0.175, 0.216, 0.008),
    ):
        ang = math.radians(ang_deg)
        pts = [
            head_surface_point(
                dy_bot + (dy_top - dy_bot) * t, ang, 0.0018 if 0 < t < 1 else -0.0015
            )
            for t in (0.0, 0.4, 0.78, 1.0)
        ]
        add_curved_tube(
            body,
            pts,
            [(0.0020, hw * 0.55), (0.0024, hw), (0.0024, hw * 0.9), (0.0018, hw * 0.5)],
            "fur-stripe",
            "head",
            sides=4,
            up_hint=(0.0, 0.0, 1.0),
        )

    # 4. Playful tiny crown hair-tuft lock (subtle, readable in front & 3/4)
    add_curved_tube(
        body,
        [
            head_surface_point(0.210, math.radians(6.0), -0.004),
            (0.011, oy + 0.236, oz + 0.018),
            (0.022, oy + 0.244, oz + 0.030),
        ],
        [(0.009, 0.008), (0.0065, 0.005), (0.002, 0.002)],
        "fur-stripe",
        "head",
        sides=4,
        pole_end_extend=0.003,
    )

    # 5. Subtle flush temple & 3 curved back-of-head tabby stripes (Board 2 side & back views!)
    for x in SIDES.values():
        pts = [
            head_surface_point(
                0.150 - 0.064 * t,
                x * math.radians(104.0 - 8.0 * math.sin(t * math.pi)),
                0.0014 if 0 < t < 1 else -0.002,
            )
            for t in (0.0, 0.35, 0.7, 1.0)
        ]
        add_curved_tube(
            body,
            pts,
            [(0.0015, 0.0040), (0.0016, 0.0065), (0.0016, 0.0060), (0.0013, 0.0035)],
            "fur-stripe",
            "head",
            sides=3,
            up_hint=(x, 0.0, 0.0),
        )
    for back_deg, dy0, dy1 in (
        (180.0, 0.205, 0.130),
        (156.0, 0.194, 0.122),
        (-156.0, 0.194, 0.122),
    ):
        b_pts = [
            head_surface_point(
                dy0 + (dy1 - dy0) * t,
                math.radians(back_deg + (4.0 if back_deg > 0 else -4.0) * math.sin(t * math.pi)),
                0.0007 if 0 < t < 1 else -0.003,
            )
            for t in (0.0, 0.38, 0.74, 1.0)
        ]
        add_curved_tube(
            body,
            b_pts,
            [(0.0012, 0.0035), (0.0012, 0.0055), (0.0012, 0.0052), (0.0010, 0.0028)],
            "fur-stripe",
            "head",
            sides=3,
            up_hint=(0.0, 0.0, -1.0),
        )


def face_details(body: Body) -> None:
    """Warm, friendly, subtly mischievous teenage cat expression: single seamless cream muzzle
    loft with soft feline cheek-pads, cute terracotta nose, warm small smile, sleek whiskers,
    expressive seated eyes with subtle upper lids, warm catchlights, and snugly hugged brows."""
    ox, oy, oz = HEAD_ORIGIN

    # 1. Single seamless sculpted cream feline muzzle (subtle twin whisker-pad contour, zero seams!)
    m_stations = [
        # (dz_from_origin, y_center, half_w, half_h, pad_indent)
        (0.064, 0.056, 0.062, 0.044, 0.000),  # blends inside cheeks
        (0.095, 0.055, 0.063, 0.043, 0.002),  # main soft muzzle curve
        (0.122, 0.053, 0.054, 0.036, 0.005),  # twin whisker-pad fullness
        (0.139, 0.052, 0.036, 0.025, 0.004),  # rounded snout front
    ]
    m_segs = 10
    m_rings: list[list[Point]] = []
    for dz, yc, hw, hh, indent in m_stations:
        ring_pts = []
        for i in range(m_segs):
            ang = 2 * math.pi * i / m_segs  # 0 = top (+Y), pi/2 = left (+X)
            s = math.sin(ang)
            c = math.cos(ang)
            # Subtle twin feline whisker-pad fullness at lower cheeks, gentle center philtrum dip
            pad_z = indent * (s * s) * (0.4 + 0.6 * max(0.0, -c))
            # Slightly flatter chin taper at bottom
            y_scale = 0.88 if c < 0 else 1.0
            ring_pts.append((ox + hw * s, oy + yc + hh * y_scale * c, oz + dz + pad_z))
        m_rings.append(ring_pts)

    add_loft(
        body,
        m_rings,
        "muzzle",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.053, oz + 0.146),
        smooth=True,
    )

    # 2. Cute sculpted rounded-triangular feline nose
    nose_stations = [
        (oz + 0.124, oy + 0.082, oy + 0.065, 0.020),
        (oz + 0.142, oy + 0.081, oy + 0.064, 0.019),
        (oz + 0.149, oy + 0.078, oy + 0.066, 0.012),
    ]
    n_rings = []
    for z, yt, yb, hw in nose_stations:
        ym = 0.5 * (yt + yb)
        n_rings.append(
            [
                (0.0, yt, z),
                (hw, ym + 0.004, z),
                (hw * 0.42, yb + 0.002, z),
                (0.0, yb, z),
                (-hw * 0.42, yb + 0.002, z),
                (-hw, ym + 0.004, z),
            ]
        )
    add_loft(
        body,
        n_rings,
        "nose",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, oy + 0.073, oz + 0.153),
        smooth=True,
    )

    # 3. Warm friendly slightly mischievous cat smile (Board 2!)
    smile_pts = [
        (-0.028, oy + 0.042, oz + 0.137),
        (-0.014, oy + 0.034, oz + 0.143),
        (0.000, oy + 0.032, oz + 0.144),
        (0.015, oy + 0.034, oz + 0.143),
        (0.031, oy + 0.044, oz + 0.136),
    ]
    add_curved_tube(
        body,
        smile_pts,
        [0.0020, 0.0028, 0.0030, 0.0028, 0.0018],
        "mouth",
        "head",
        sides=3,
    )
    # Subtle philtrum line from nose to smile
    add_curved_tube(
        body,
        [
            (0.0, oy + 0.065, oz + 0.144),
            (0.0, oy + 0.048, oz + 0.146),
            (0.0, oy + 0.034, oz + 0.144),
        ],
        [0.0016, 0.0018, 0.0016],
        "mouth",
        "head",
        sides=3,
    )

    # 4. Sleek delicate cat whiskers (2 per cheek, crisp 3-sided filaments, Board 2!)
    for x in SIDES.values():
        for dy0, dy1, dze, rx in ((0.058, 0.065, -0.015, 0.092), (0.045, 0.041, -0.012, 0.088)):
            p0 = (x * 0.040, oy + dy0, oz + 0.124)
            p1 = (x * (0.040 + rx * 0.52), oy + (dy0 + dy1) * 0.5 + 0.003, oz + 0.124 + dze * 0.45)
            p2 = (x * (0.040 + rx), oy + dy1, oz + 0.124 + dze)
            add_curved_tube(
                body,
                [p0, p1, p2],
                [0.0021, 0.0015, 0.0007],
                "mouth",
                "head",
                sides=3,
                up_hint=(0.0, 1.0, 0.0),
            )

    # 5. Warm expressive eyes seated cleanly in the skull (no side-profile bulge!), richer pupils,
    #    warm catchlights, friendly relaxed upper lash arc, and skull-hugging friendly brows!
    for x in SIDES.values():
        ex, ey, ez = x * 0.047, oy + 0.114, oz + 0.087
        yaw = x * 19.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Sclera (clean almond-oval seated nicely in skull contour)
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0245, 0.0275, 0.015),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(-4.0, yaw, 0.0),
        )

        # Warm lively pupil (slightly larger & softer — confident friendly look, never startled!)
        p_center = eye_c + tx_vec * (-x * 0.0015) + up_vec * (-0.0005) + fwd_vec * 0.0128
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0150, 0.0168, 0.0050),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-4.0, yaw, 0.0),
        )

        # Warm upper-left catchlight
        c_center = p_center + tx_vec * (-0.0052) + up_vec * 0.0056 + fwd_vec * 0.0036
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0042, 0.0044, 0.0022),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(-4.0, yaw, 0.0),
        )

        # Soft upper eyelid hooding top ~16% of eye (relaxed warm friendly smile-eye!)
        lid_outer: list[list[Point]] = []
        lid_inner: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                edge_y = 0.0205 - 0.0100 * (u * u)
                top_y = 0.0285 - 0.0075 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.026 * (1.0 - 0.12 * row_t)
                dome_r2 = (lx / 0.028) ** 2 + (ly / 0.030) ** 2
                lz_surf = 0.0160 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0032)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0025)))
            lid_outer.append(ro)
            lid_inner.append(ri)
        add_solid_sheet(body, lid_outer, lid_inner, "eyelids", "head", smooth=True)

        # Skull-hugging friendly warm eyebrows (projected directly onto head surface -> zero floating!)
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            # Sample directly on head_surface_point above each eye!
            ang_deg = x * (25.5 + 14.5 * u * x)
            dy_brow = 0.1515 - 0.0065 * (u * u) + 0.0015 * (-u * x)
            brow_pts.append(head_surface_point(dy_brow, math.radians(ang_deg), 0.0028))
            brow_rads.append((0.0026 * (1.0 - 0.25 * u * u), 0.0040 * (1.0 - 0.25 * u * u)))
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=4)


def ear(body: Body, side: str, x: int) -> None:
    """Tall pointed sculpted cat ear reaching 1.50 m with gracefully curved outer edge,
    cupped hollow inner ear in muted rose, and smooth skull attachment."""
    ear_bone = f"ear_{side}"
    ear_skin = blend((0.0, "head"), (1.335, ear_bone), soft=0.02)

    ear_stations = [
        (1.310, 0.069, 0.032, 0.048, 0.034, 0.006),
        (1.352, 0.077, 0.031, 0.044, 0.030, 0.008),
        (1.400, 0.085, 0.030, 0.033, 0.023, 0.007),
        (1.448, 0.091, 0.029, 0.020, 0.015, 0.004),
        (1.484, 0.095, 0.028, 0.008, 0.007, 0.001),
    ]
    # A panther's: short and round, the cat's ear squashed towards the skull and widened.
    ear_stations = [(1.31 + (y - 1.31) * EAR_SQUASH, cx, cz, hw * 1.32, dz, cup) for y, cx, cz, hw, dz, cup in ear_stations]
    outer_rings: list[list[Point]] = []
    yaw = math.radians(-14.0)
    cy_a, sy_a = math.cos(yaw), math.sin(yaw)
    for y, cx, cz, hw, dz, cup in ear_stations:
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
        ring_pts = []
        for lx, lz in pts_local:
            rx = lx * cy_a + lz * sy_a
            rz = -lx * sy_a + lz * cy_a
            ring_pts.append((x * (cx + rx), y, cz + rz))
        outer_rings.append(ring_pts)

    add_loft(
        body,
        outer_rings,
        "fur",
        ear_skin,
        cap_start=True,
        cap_end=True,
        pole_end=(x * 0.097, 1.31 + 0.19 * EAR_SQUASH, 0.028),
        smooth=True,
    )

    inner_stations = [
        (1.335, 0.074, 0.049, 0.025, 0.009),
        (1.376, 0.080, 0.047, 0.024, 0.009),
        (1.420, 0.087, 0.041, 0.016, 0.007),
        (1.458, 0.092, 0.035, 0.007, 0.004),
    ]
    inner_stations = [(1.31 + (y - 1.31) * EAR_SQUASH, cx, cz, hw * 1.32, dz) for y, cx, cz, hw, dz in inner_stations]
    inner_rings: list[list[Point]] = []
    for y, cx, cz, hw, dz in inner_stations:
        pts_local = [
            (0.0, dz),
            (hw * 0.85, dz * 0.35),
            (hw, -dz * 0.4),
            (0.0, -dz * 0.8),
            (-hw, -dz * 0.4),
            (-hw * 0.85, dz * 0.35),
        ]
        ring_pts = []
        for lx, lz in pts_local:
            rx = lx * cy_a + lz * sy_a
            rz = -lx * sy_a + lz * cy_a
            ring_pts.append((x * (cx + rx), y, cz + rz))
        inner_rings.append(ring_pts)

    add_loft(
        body,
        inner_rings,
        "inner-ear",
        ear_skin,
        cap_start=True,
        cap_end=True,
        pole_end=(x * 0.095, 1.31 + 0.163 * EAR_SQUASH, 0.032),
        smooth=True,
    )


def torso_and_hood(body: Body) -> None:
    """Her shirt: the fitted torso with its hem, a rolled collar round the neck, and a brass
    bar-key pin on her right chest."""
    # 1. Main hoodie torso loft (14-seg smooth profile; rows 0..1 are ribbed waistband)
    segs = 14
    rings = [
        [hoodie_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in HOODIE_PROFILE
    ]
    add_loft(
        body,
        rings,
        "hoodie",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.598, 0.0),
        pole_end=(0.0, 1.112, 0.028),
        smooth=True,
        row_parts={-1: "hoodie-band", 0: "hoodie-band", 1: "hoodie-band"},
    )

    # 3. Plush rolled hoodie collar wrapping snugly around the neck (hood DOWN, Board 2)
    collar_skin = blend((0.0, "chest"), (1.105, "neck"), soft=0.03)
    c_segs = 10
    collar_pts: list[Point] = []
    collar_rads: list[tuple[float, float]] = []
    for i in range(c_segs + 1):
        ang = 2 * math.pi * (i % c_segs) / c_segs
        c_val = math.cos(ang)
        s_val = math.sin(ang)
        y = 1.100 - 0.022 * c_val + 0.012 * (1.0 - c_val) * 0.5
        rx = 0.088 + 0.012 * (1.0 - abs(c_val))
        rz = 0.072 + 0.018 * (1.0 - c_val) * 0.5
        zc = 0.024 - 0.012 * (1.0 - c_val) * 0.5
        collar_pts.append((rx * s_val, y, zc + rz * c_val))
        r_v = 0.020 + 0.010 * (1.0 - c_val) * 0.5
        collar_rads.append((r_v, r_v * 0.85))
    add_curved_tube(
        body,
        collar_pts,
        collar_rads,
        "hoodie",
        collar_skin,
        sides=5,
        cap_start=False,
        cap_end=False,
        up_hint=(0.0, 1.0, 0.0),
    )
    add_ellipsoid(
        body,
        (0.0, 1.102, 0.026),
        (0.076, 0.020, 0.064),
        "hood-inner",
        collar_skin,
        u_segs=8,
        v_segs=3,
    )

    # 6. Crisp round Sign-Gold vinyl-record pin badge on his right chest (-X, Board 2!)
    badge_ang = math.radians(-29.0)
    badge_p = hoodie_surface_point(0.985, badge_ang, 0.007)
    add_ellipsoid(
        body,
        badge_p,
        (0.020, 0.020, 0.0050),
        "badge",
        "chest",
        u_segs=12,
        v_segs=4,
        rot_xyz=(-4.0, -29.0, 0.0),
    )


def arm(body: Body, side: str, x: int) -> None:
    """Teal shirt sleeve rolled up neatly past the elbow with a folded cuff, slim tapered black
    panther forearm, and sculpted feline paw with three fingers and thumb."""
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

    s_root = shoulder + Vector((-0.040 * x, 0.004, -0.004))
    s_cap = shoulder + Vector((0.004 * x, 0.002, 0.0))
    u_mid = shoulder.lerp(elbow, 0.48) + Vector((0.005 * x, 0.0, -0.003))
    cuff_top = shoulder.lerp(elbow, 0.86) + Vector((0.004 * x, 0.0, -0.002))
    cuff_bot = elbow.lerp(wrist, 0.24) + Vector((0.003 * x, 0.0, 0.001))
    fore_top = elbow.lerp(wrist, 0.28) + Vector((0.003 * x, 0.0, 0.002))
    fore_mid = elbow.lerp(wrist, 0.64) + Vector((0.001 * x, 0.0, 0.003))
    wrist_end = wrist + Vector((0.0, -0.018, 0.002))

    # Rolled teal shirt sleeve + distinct turned-back cuff
    sleeve_spine = [s_root, s_cap, u_mid, cuff_top, cuff_bot]
    sleeve_radii = [
        (0.044, 0.048),
        (0.048, 0.051),
        (0.044, 0.046),
        (0.045, 0.047),
        (0.043, 0.045),
    ]
    add_curved_tube(
        body,
        [tuple(p) for p in sleeve_spine],
        sleeve_radii,
        "hoodie",
        arm_skin,
        sides=8,
        up_hint=(0.0, 0.0, 1.0),
        row_parts={3: "hoodie-band"},
    )

    # Slender tapered black panther forearm emerging from inside the rolled cuff
    forearm_spine = [cuff_top, fore_top, fore_mid, wrist_end]
    forearm_radii = [
        (0.032, 0.033),
        (0.033, 0.034),
        (0.028, 0.029),
        (0.023, 0.022),
    ]
    add_curved_tube(
        body,
        [tuple(p) for p in forearm_spine],
        forearm_radii,
        "fur",
        arm_skin,
        sides=8,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Sculpted panther paw with palm, three curled digits and thumb
    hand_skin = blend((0.0, h_bone), (wrist.y - 0.008, f_bone), soft=0.018)
    wrist_p = wrist + Vector((0.0, -0.014, 0.002))
    palm_mid = wrist.lerp(tip, 0.34) + Vector((-0.001 * x, 0.0, 0.002))
    knuckle_p = wrist.lerp(tip, 0.60) + Vector((-0.003 * x, 0.0, 0.004))

    add_curved_tube(
        body,
        [tuple(wrist_p), tuple(palm_mid), tuple(knuckle_p)],
        [(0.022, 0.021), (0.028, 0.021), (0.025, 0.017)],
        "fur",
        hand_skin,
        sides=7,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.006,
    )
    for z_off, y_len, r_base in ((0.014, 0.036, 0.0082), (0.000, 0.041, 0.0085), (-0.014, 0.034, 0.0078)):
        f0 = knuckle_p + Vector((0.002 * x, 0.004, z_off))
        f1 = knuckle_p + Vector((-0.002 * x, -y_len * 0.55, z_off * 0.96 + 0.002))
        f2 = knuckle_p + Vector((-0.008 * x, -y_len, z_off * 0.88 + 0.003))
        add_curved_tube(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            [r_base, r_base * 0.86, r_base * 0.58],
            "fur",
            hand_skin,
            sides=4,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.004,
        )
    thumb_root = palm_mid + Vector((-0.010 * x, 0.006, 0.013))
    thumb_mid = palm_mid + Vector((-0.020 * x, -0.010, 0.024))
    thumb_tip = palm_mid + Vector((-0.019 * x, -0.025, 0.026))
    add_curved_tube(
        body,
        [tuple(thumb_root), tuple(thumb_mid), tuple(thumb_tip)],
        [0.010, 0.009, 0.0066],
        "fur",
        hand_skin,
        sides=5,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.004,
    )


def leg(body: Body, side: str, x: int) -> None:
    """Sculpted dark skinny jeans (with flush ripped right knee patch from Board 2) and iconic
    worn off-white canvas high-top sneakers grounded strictly at y = 0."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    if side == "l":
        add_ellipsoid(
            body,
            (0.0, 0.620, 0.0),
            (0.128, 0.070, 0.080),
            "jeans",
            "hips",
            u_segs=8,
            v_segs=4,
        )

    leg_skin = blend(
        (0.0, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.01, "hips"),
        soft=0.055,
    )
    lx = hip.x
    jean_stations = [
        (0.640, 0.000, 0.056, 0.058),
        (0.495, 0.002, 0.050, 0.052),
        (0.365, 0.006, 0.043, 0.046),  # knee
        (0.245, 0.002, 0.041, 0.044),  # slim calf
        (0.162, 0.000, 0.040, 0.043),  # top of cuffed jeans hem
        (0.146, 0.000, 0.044, 0.047),  # subtle rolled denim hem cuff over high-top collar!
        (0.130, 0.000, 0.038, 0.041),  # tucked cleanly into sneaker shaft
    ]
    j_segs = 8
    jean_rings = [
        [
            (
                lx + rx * math.sin(2 * math.pi * i / j_segs),
                y,
                zc + rz * math.cos(2 * math.pi * i / j_segs),
            )
            for i in range(j_segs)
        ]
        for y, zc, rx, rz in jean_stations
    ]
    add_loft(
        body,
        jean_rings,
        "jeans",
        leg_skin,
        cap_start=True,
        cap_end=True,
        smooth=True,
        row_parts={4: "jeans-rip", 5: "jeans-rip"},  # subtle lighter-slate turned-up denim cuff!
    )

    # Dark work boot (replaces protagonist's canvas high-top patch with a stitched boot collar
    # and heeled sole)
    ankle_skin = blend((0.0, foot_b), (0.095, shin_b), soft=0.025)

    shaft_stations = [
        (0.148, -0.002, 0.042, 0.046),
        (0.125, 0.000, 0.043, 0.048),
        (0.095, 0.004, 0.044, 0.052),
        (0.072, 0.008, 0.045, 0.056),
    ]
    s_segs = 8
    shaft_rings = [
        [
            (
                lx + rx * math.sin(2 * math.pi * i / s_segs),
                y,
                zc + rz * math.cos(2 * math.pi * i / s_segs),
            )
            for i in range(s_segs)
        ]
        for y, zc, rx, rz in shaft_stations
    ]
    add_loft(body, shaft_rings, "high-tops", ankle_skin, cap_start=True, cap_end=True, smooth=True)

    # Back heel pull-tab (Board 2!)
    add_curved_tube(
        body,
        [(lx, 0.156, -0.045), (lx, 0.130, -0.048), (lx, 0.105, -0.047)],
        [(0.004, 0.011), (0.0045, 0.012), (0.004, 0.011)],
        "shoe-trim",
        ankle_skin,
        sides=4,
        up_hint=(0.0, 0.0, -1.0),
    )

    shoe_stations = [
        (0.022, 0.047, 0.144, -0.052),
        (0.040, 0.048, 0.142, -0.054),
        (0.062, 0.045, 0.120, -0.050),
        (0.082, 0.041, 0.074, -0.044),
        (0.098, 0.036, 0.048, -0.036),
    ]
    sh_segs = 10
    shoe_rings = []
    for y, w, fz, bz in shoe_stations:
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        ring_pts = []
        for i in range(sh_segs):
            ang = 2 * math.pi * i / sh_segs
            s, c = math.sin(ang), math.cos(ang)
            w_mod = w * (0.94 + 0.08 * c)
            ring_pts.append((lx + w_mod * s, y, cz + rz * c))
        shoe_rings.append(ring_pts)
    add_loft(body, shoe_rings, "high-tops", foot_b, cap_start=True, cap_end=True, smooth=True)

    sole_stations = [
        (0.000, 0.050, 0.149, -0.056),
        (0.012, 0.051, 0.150, -0.057),
        (0.023, 0.050, 0.148, -0.055),
    ]
    sole_rings = []
    for y, w, fz, bz in sole_stations:
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        ring_pts = []
        for i in range(sh_segs):
            ang = 2 * math.pi * i / sh_segs
            s, c = math.sin(ang), math.cos(ang)
            w_mod = w * (0.94 + 0.08 * c)
            ring_pts.append((lx + w_mod * s, y, cz + rz * c))
        sole_rings.append(ring_pts)
    add_loft(
        body,
        sole_rings,
        "soles",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_start=(lx, 0.000, 0.045),
        pole_end=(lx, 0.023, 0.045),
        smooth=True,
        flat_rows={0, 1},
    )

    # Canvas laces across instep & ankle collar
    for ly, lz, hw, l_skin in (
        (0.132, 0.047, 0.022, ankle_skin),
        (0.112, 0.050, 0.023, ankle_skin),
        (0.092, 0.062, 0.024, ankle_skin),
        (0.072, 0.095, 0.026, foot_b),
    ):
        add_curved_tube(
            body,
            [(lx - hw, ly, lz - 0.006), (lx, ly + 0.003, lz + 0.003), (lx + hw, ly, lz - 0.006)],
            [0.0034, 0.0038, 0.0034],
            "shoe-trim",
            l_skin,
            sides=3,
        )

    # Work-boot welt / toe-cap seam & subtle leather ankle collar (no sneaker patch)
    cap_pts = [
        (lx - 0.044, 0.036, 0.098),
        (lx - 0.024, 0.052, 0.114),
        (lx, 0.057, 0.119),
        (lx + 0.024, 0.052, 0.114),
        (lx + 0.044, 0.036, 0.098),
    ]
    add_curved_tube(body, cap_pts, [0.0024] * len(cap_pts), "shoe-trim", foot_b, sides=3)

    collar_pts = [
        (lx + 0.044 * math.sin(2 * math.pi * i / 8), 0.146, -0.002 + 0.048 * math.cos(2 * math.pi * i / 8))
        for i in range(9)
    ]
    add_curved_tube(body, collar_pts, [0.0045] * len(collar_pts), "shoe-trim", ankle_skin, sides=4, up_hint=(0.0, 1.0, 0.0))


def tail(body: Body) -> None:
    """Graceful S-curved plush ginger cat tail with warm tabby bands, smoothly subdivided
    along the 5 tail joints (plus a silky rounded hook guide at the tip) and blended cleanly
    across hips & tail_1..tail_4."""
    # Start cleanly inside the rear hips under the shirt hem so the tail emerges organically
    # clear of the apron tie knot.
    tail_ctrl = [(0.010, 0.618, -0.068), *TAIL]
    smooth_pts = catmull_rom(tail_ctrl, subdivisions=2)
    n = len(smooth_pts)

    dists = [0.0]
    for a, b in zip(smooth_pts, smooth_pts[1:], strict=False):
        dists.append(dists[-1] + (b - a).length)
    total_len = dists[-1] or 1.0

    joint_vecs = [Vector(p) for p in TAIL]
    joint_s = [0.0]
    for a, b in zip(joint_vecs, joint_vecs[1:], strict=False):
        joint_s.append(joint_s[-1] + (b - a).length)
    j_total = joint_s[-1] or 1.0
    joint_u = [s / j_total for s in joint_s]
    bone_names = ["hips", "tail_1", "tail_2", "tail_3", "tail_4"]

    def tail_skin(p: Vector) -> dict[str, float]:
        best_i = min(range(n), key=lambda i: (smooth_pts[i] - p).length_squared)
        u = dists[best_i] / total_len
        weights: dict[str, float] = {}
        soft = 0.14
        for idx, bname in enumerate(bone_names):
            start = 0.0 if idx == 0 else joint_u[idx - 1]
            end = joint_u[idx] if idx < len(bone_names) - 1 else 2.0
            lo = 1.0 if idx == 0 else min(1.0, max(0.0, (u - start + soft) / (2 * soft)))
            hi = (
                1.0
                if idx == len(bone_names) - 1
                else min(1.0, max(0.0, (end + soft - u) / (2 * soft)))
            )
            w = min(lo, hi)
            if w > 0.0:
                weights[bname] = w
        return weights or {"tail_1": 1.0}

    radii = [
        0.042 * (1.0 - 0.32 * (dists[i] / total_len))
        + 0.002 * math.sin((dists[i] / total_len) * math.pi)
        for i in range(n)
    ]
    stripe_rows: dict[int, str] = {}

    add_curved_tube(
        body,
        [tuple(p) for p in smooth_pts],
        radii,
        "fur",
        tail_skin,
        sides=7,
        up_hint=(0.0, 0.0, 1.0),
        row_parts=stripe_rows,
        pole_end_extend=0.012,
    )


def apron(body: Body) -> None:
    """A red waist apron tied on over the shirt's hem: a waistband hugging her waist with its
    ties knotted neatly at her back, and the apron hanging over her thighs with soft thigh-blended
    skinning so her legs never clip through while walking."""
    # The waistband, seated snugly round her waist just over the shirt's hem.
    band_y = 0.655
    segs = 16
    band = [hoodie_surface_point(band_y, 2 * math.pi * i / segs, 0.002) for i in range(segs + 1)]
    add_curved_tube(body, band, [0.0095] * len(band), "apron-straps", "hips", sides=5, up_hint=(0.0, 1.0, 0.0))
    # Neat compact tie knot and short bow tails resting flush against the lower back above the tail.
    knot = hoodie_surface_point(band_y, math.pi, 0.006)
    add_ellipsoid(body, knot, (0.018, 0.013, 0.009), "apron-straps", "hips", u_segs=8, v_segs=4)
    for side in (-1, 1):
        tail_pts = [
            (knot[0] + side * 0.005, knot[1] - 0.006, knot[2] - 0.001),
            (knot[0] + side * 0.022, knot[1] - 0.036, knot[2] + 0.002),
            (knot[0] + side * 0.034, knot[1] - 0.072, knot[2] + 0.004),
        ]
        add_curved_tube(body, tail_pts, [(0.011, 0.003)] * 3, "apron-straps", "hips", sides=4, up_hint=(0.0, 0.0, 1.0))

    # Soft apron skinning: top stays anchored to hips, lower panel gently yields to each thigh
    # during stride so the trousers never poke through the apron fabric.
    def apron_skin(p: Vector) -> dict[str, float]:
        t_y = min(1.0, max(0.0, (0.625 - p.y) / 0.19))
        leg_w = 0.55 * t_y
        if leg_w <= 0.01:
            return {"hips": 1.0}
        # Smooth left/right handoff across x = 0
        s_l = min(1.0, max(0.0, (p.x + 0.045) / 0.09))
        s_r = 1.0 - s_l
        out = {"hips": 1.0 - leg_w}
        if leg_w * s_l > 0.01:
            out["thigh_l"] = leg_w * s_l
        if leg_w * s_r > 0.01:
            out["thigh_r"] = leg_w * s_r
        return out

    # The apron, a curved sheet across her front from the waistband to mid-thigh.
    rows_o: list[list[Point]] = []
    rows_i: list[list[Point]] = []
    for y, half, front, flare in (
        (0.650, 0.150, 0.108, 0.000),
        (0.560, 0.156, 0.118, 0.008),
        (0.470, 0.162, 0.128, 0.016),
        (0.420, 0.165, 0.134, 0.022),
    ):
        ro, ri = [], []
        for iu in range(9):
            u = -1.0 + 2.0 * iu / 8
            ang = u * math.radians(78.0)
            x = half * math.sin(ang) * (1.0 + flare)
            z = front * math.cos(ang) - 0.010 * (1.0 - math.cos(ang)) + flare * 0.45
            ro.append((x, y, z + 0.004))
            ri.append((x * 0.985, y, z - 0.005))
        rows_o.append(ro)
        rows_i.append(ri)
    add_solid_sheet(body, rows_o, rows_i, "apron", apron_skin, smooth=True)
    # Its pocket, a patch on the front following the same apron skin.
    pocket_o, pocket_i = [], []
    for y, front in ((0.585, 0.116), (0.520, 0.124)):
        ro, ri = [], []
        for iu in range(5):
            ang = math.radians(-26.0 + 52.0 * iu / 4)
            x = 0.156 * math.sin(ang)
            z = front * math.cos(ang) + 0.006
            ro.append((x, y, z + 0.005))
            ri.append((x, y, z - 0.001))
        pocket_o.append(ro)
        pocket_i.append(ri)
    add_solid_sheet(body, pocket_o, pocket_i, "apron-straps", apron_skin, smooth=False)


def towel(body: Body) -> None:
    """A folded bar towel, cream with two dusk-blue stripes, draped snugly over her left shoulder:
    hugging her chest in front and shoulder blade behind with no air gap."""
    path = [
        hoodie_surface_point(0.895, math.radians(34.0), 0.008),
        hoodie_surface_point(0.965, math.radians(36.0), 0.009),
        hoodie_surface_point(1.030, math.radians(38.0), 0.011),
        (0.098, 1.082, 0.072),
        (0.098, 1.104, 0.022),
        (0.098, 1.096, -0.028),
        (0.096, 1.064, -0.068),
        hoodie_surface_point(1.010, math.radians(136.0), 0.010),
        hoodie_surface_point(0.935, math.radians(140.0), 0.008),
    ]
    rows = {1: "towel-stripe", 7: "towel-stripe"}
    add_curved_tube(
        body,
        path,
        [(0.034, 0.008)] * len(path),
        "towel",
        "chest",
        sides=4,
        up_hint=(1.0, 0.0, 0.0),
        row_parts=rows,
    )


def open_mouth(rig, mat, scale: float = 1.0) -> object:
    """The open talking mouth (`face_mouth_open`): a dark curved oval/D-shape fitted to the front
    of her muzzle, centred on her smile and parented to the `head` bone so `three3d/face.ts` can
    hide it while shut and scale it up to 1.6x while speaking."""
    import bpy
    from mathutils import Matrix

    ox, oy, oz = HEAD_ORIGIN
    at = (ox * scale, (oy + 0.036) * scale, (oz + 0.1425) * scale)
    bm = bmesh.new()
    center = bm.verts.new(blender((0.0, -0.0010 * scale, 0.0062 * scale)))
    n_segs = 12
    rx, ry_top, ry_bot = 0.0175 * scale, 0.0105 * scale, 0.0115 * scale
    rim = []
    for i in range(n_segs):
        ang = 2.0 * math.pi * i / n_segs
        s, c = math.sin(ang), math.cos(ang)
        lx = rx * s * (1.0 - 0.06 * c)
        ly = (ry_top if c >= 0.0 else ry_bot) * c
        lz = (0.0038 * max(0.0, c) - 0.0080 * max(0.0, -c) + 0.0005 * (s * s)) * scale
        rim.append(bm.verts.new(blender((lx, ly, lz))))
    front = blender((0.0, 0.0, 1.0))
    for i in range(n_segs):
        f = bm.faces.new((center, rim[(i + 1) % n_segs], rim[i]))
        f.smooth = True
        f.normal_update()
        if f.normal.dot(front) < 0.0:
            f.normal_flip()
    mesh = bpy.data.meshes.new("face_mouth_open")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("face_mouth_open", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = rig.object
    obj.parent_type = "BONE"
    obj.parent_bone = "head"
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(blender(at))
    obj.hide_render = True
    return obj


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("bartender", BIPED)
    body = Body(materials)
    build_body(body)
    apron(body)
    towel(body)
    body.finish("bartender-body", rig.object)
    anchors(rig, BIPED)
    clips(rig, BIPED, scale=SCALE)
    sit_clip(rig, BIPED)
    # Built on the cat's frame, then grown to a young panther's size: tall enough that her
    # shoulders clear the bar she stands behind.
    # The asset contract wants no scaled nodes: the scale goes into the rig and the meshes.
    import bpy

    rig.object.scale = (SCALE, SCALE, SCALE)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [rig.object, *rig.object.children_recursive]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig.object
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    open_mouth(rig, materials["mouth-inside"], scale=SCALE)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="pub",
            clips=("idle", "talk", "walk"),
            entity="bartender",
        )


if __name__ == "__main__":
    main()
