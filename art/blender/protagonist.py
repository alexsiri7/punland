"""The protagonist: a lanky ginger cat in his mid-twenties, in a slate hoodie, skinny dark jeans and worn
high-tops, with his broken acoustic guitar slung across his back. docs/design/STYLE.md and board 2
(docs/design/canvas/Character.dc.html) are the reference: about 5.5 heads and 1.5 m tall with the
ears, narrow shoulders, long arms (hands past the hem), a slight forward slouch, hood down around
the collar, tabby markings, vinyl pin badge, and snapped taped guitar with dangling headstock.
His disguise, a flat cap pulled low and thick round glasses, is the node `worn_cap-and-glasses`,
drawn only while he wears object/cap-and-glasses (#484); its previews are in `<previews>/disguise`.
His Act 3 disguise, thick black square-rimmed Clark-Kent glasses matching SuperMeow, is the node
`worn_incognito-glasses`, drawn only while he wears object/incognito-glasses (#611); its previews
are in `<previews>/incognito-glasses`.

    blender -b --factory-startup --python art/blender/protagonist.py -- \\
        --out frontend/public/models/characters/protagonist.glb \\
        [--previews docs/screenshots/blender/protagonist]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Callable, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import clips, lie_clip, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette from docs/design/STYLE.md and board 2 (docs/design/canvas/Character.dc.html).
COLOURS = {
    "fur": "#D88A4A",  # STYLE.md / Board 2: ginger cat fur base
    "fur-stripe": "#B86A34",  # Board 2: warm darker ginger tabby markings
    "muzzle": "#EBC9A4",  # STYLE.md / Board 2: cream feline muzzle
    "nose": "#9E5A5A",  # Board 2: terracotta-rose nose
    "inner-ear": "#B97A6E",  # Board 2: muted warm rose inner ear
    "eyes": "#F4EFE6",  # Board 2: warm off-white sclera
    "pupils": "#16161A",  # Board 2: deep ink pupils
    "eye-shine": "#FFE3A0",  # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#3A2418",  # Board 2: upper lash & lid line
    "brows": "#7A4524",  # Board 2: warm brown eyebrows
    "mouth": "#5A3020",  # Board 2: cat smile & delicate whiskers
    "mouth-inside": "#2A1C1A",  # STYLE.md Ink: dark interior of open talking mouth
    "hoodie": "#4F6A8A",  # STYLE.md / Board 2: slate hoodie body & sleeves
    "hoodie-band": "#46607E",  # Board 2: ribbed hem, cuffs & kangaroo pocket
    "hood-inner": "#34496A",  # Board 2: deep folded hood interior & badge hole
    "drawstrings": "#CFC9BE",  # Board 2: hoodie drawstrings
    "aglets": "#9A968C",  # Board 2: drawstring tips, sneaker trim, frets
    "badge": "#E3C58A",  # STYLE.md Sign gold: chest vinyl pin badge (Board 2)
    "strap": "#18181C",  # Board 2: guitar strap
    "brass": "#C99A54",  # STYLE.md Lamp amber: strap buckle & rosette ring
    "jeans": "#26262C",  # STYLE.md / Board 2: skinny dark jeans
    "jeans-rip": "#3E3E48",  # Board 2: worn ripped right knee patch
    "high-tops": "#E2DDD2",  # STYLE.md / Board 2: worn off-white canvas high-tops
    "shoe-trim": "#8A8478",  # Board 2: laces, heel pull tab & knee fray threads
    "soles": "#2A2A30",  # Board 2: dark rubber sneaker soles
    "guitar": "#8A5A34",  # STYLE.md / Board 2: acoustic guitar soundboard
    "guitar-side": "#6E4628",  # Board 2: deeper oak guitar ribs & back
    "guitar-neck": "#4A3A30",  # Board 2: dark wood guitar neck
    "headstock": "#3A2E26",  # Board 2: snapped dangling headstock & bridge
    "tape": "#9A968C",  # Board 2: gaffer tape on snapped neck
    "patch": "#5FA39A",  # STYLE.md Spray teal: rectangular guitar sticker
    "sticker-red": "#C8483B",  # STYLE.md Poster red: round guitar sticker (Board 2)
    "soundhole": "#2A1C1A",  # STYLE.md Ink: soundhole cavity
    "crack": "#3A2418",  # Board 2: zig-zag soundboard crack
    "strings": "#CFC9BE",  # Board 2: guitar strings & curled loose string
    "pegs": "#B9B2A4",  # Board 2: tuning pegs on dangling headstock
}

#: Metres, with the ears; the registry's `height` for character/protagonist.
HEIGHT = 1.5

#: The tail's joints, emerging from under the hem down his left side with a lively S-curve
#: and curled tip, staying well clear of the legs, heels, and swinging left paw in walk.
TAIL = [
    (0.025, 0.630, -0.100),
    (0.086, 0.530, -0.200),
    (0.148, 0.420, -0.228),
    (0.184, 0.335, -0.172),
    (0.152, 0.398, -0.115),
]

# Lanky posture: narrow shoulders, long relaxed arms with paws past the hem, slight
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
    ears=((0.068, 1.325, 0.032), (0.096, 1.500, 0.028)),
    tail=tuple(TAIL),
    hand=(0.174, 0.555, 0.042),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)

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
    """Everything but the guitar on his back: `carried_guitar`, its own mesh (see main)."""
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
                0.0013 if 0 < t < 1 else -0.002,
            )
            for t in (0.0, 0.38, 0.74, 1.0)
        ]
        add_curved_tube(
            body,
            b_pts,
            [(0.0014, 0.0040), (0.0015, 0.0062), (0.0015, 0.0058), (0.0012, 0.0032)],
            "fur-stripe",
            "head",
            sides=3,
            up_hint=(0.0, 0.0, -1.0),
        )


def face_details(body: Body) -> None:
    """Warm, friendly, subtly mischievous cat expression: single seamless cream muzzle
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
        pole_end=(x * 0.097, 1.500, 0.028),
        smooth=True,
    )

    inner_stations = [
        (1.335, 0.074, 0.049, 0.025, 0.009),
        (1.376, 0.080, 0.047, 0.024, 0.009),
        (1.420, 0.087, 0.041, 0.016, 0.007),
        (1.458, 0.092, 0.035, 0.007, 0.004),
    ]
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
        pole_end=(x * 0.095, 1.473, 0.032),
        smooth=True,
    )


def torso_and_hood(body: Body) -> None:
    """Relaxed sculpted pullover hoodie with ribbed hem cuff, padded kangaroo pocket,
    plush folded collar + draped back hood (DOWN, matching Board 2), asymmetric drawstrings
    with aglets, gold vinyl pin badge, and clean continuous 3D guitar strap."""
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

    # 2. Padded 3D kangaroo front pocket with softly sloped hand openings & crisp top welt
    pok_specs = [
        (0.646, 45.0, 0.012),
        (0.692, 44.0, 0.014),
        (0.742, 37.0, 0.013),
        (0.790, 27.0, 0.012),
    ]
    n_pu = 5
    pok_o, pok_i = [], []
    for y, max_deg, lift in pok_specs:
        max_ang = math.radians(max_deg)
        ro, ri = [], []
        for iu in range(n_pu):
            u = -1.0 + 2.0 * iu / (n_pu - 1)
            ang = u * max_ang
            belly = 0.003 * (1.0 - u * u)
            ro.append(hoodie_surface_point(y, ang, lift + belly))
            ri.append(hoodie_surface_point(y, ang, lift - 0.012))
        pok_o.append(ro)
        pok_i.append(ri)
    add_solid_sheet(body, pok_o, pok_i, "hoodie-band", TORSO_SKIN, smooth=True)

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

    # 4. Draped hood resting cleanly down on upper back (rounded U-cowl with clean inner scoop)
    hood_rows = [
        (1.124, 52.0, 0.044, 0.016),
        (1.078, 50.0, 0.056, 0.017),
        (1.024, 40.0, 0.050, 0.016),
        (0.972, 24.0, 0.032, 0.013),
        (0.942, 8.0, 0.018, 0.009),
    ]
    n_hu = 6
    hd_o, hd_i = [], []
    for y, max_deg, lift, th in hood_rows:
        ro, ri = [], []
        for iu in range(n_hu):
            u = -1.0 + 2.0 * iu / (n_hu - 1)
            ang = math.pi + u * math.radians(max_deg)
            scoop = lift * (0.65 + 0.35 * math.cos(u * math.pi * 0.5))
            ro.append(hoodie_surface_point(y, ang, scoop))
            ri.append(hoodie_surface_point(y, ang, max(0.004, scoop - th)))
        hd_o.append(ro)
        hd_i.append(ri)
    add_solid_sheet(
        body,
        hd_o,
        hd_i,
        "hoodie",
        TORSO_SKIN,
        smooth=True,
        inner_part="hood-inner",
    )

    # Clean symmetrical U-shaped inner hood fold nested smoothly inside the outer back cowl
    # (computed directly from outer cowl's interpolated lift + uniform 0.0045 -> zero wave/peaks!)
    def cowl_lift(y_q: float) -> float:
        for (y0, _, l0, _), (y1, _, l1, _) in zip(hood_rows, hood_rows[1:], strict=False):
            if y1 <= y_q <= y0:
                t = (y0 - y_q) / (y0 - y1)
                return l0 + (l1 - l0) * t
        return 0.044

    fold_rows = [
        (1.102, 27.0),
        (1.074, 24.0),
        (1.036, 16.0),
        (1.008, 6.0),
    ]
    fo_g, fi_g = [], []
    for y, max_deg in fold_rows:
        base_l = cowl_lift(y)
        ro, ri = [], []
        for iu in range(5):
            u = -1.0 + 2.0 * iu / 4
            ang = math.pi + u * math.radians(max_deg)
            # Match outer cowl's cosine distribution so thickness stays completely uniform!
            outer_u = u * (max_deg / 50.0)
            scoop = base_l * (0.65 + 0.35 * math.cos(outer_u * math.pi * 0.5))
            ro.append(hoodie_surface_point(y, ang, scoop + 0.0045))
            ri.append(hoodie_surface_point(y, ang, scoop - 0.004))
        fo_g.append(ro)
        fi_g.append(ri)
    add_solid_sheet(body, fo_g, fi_g, "hood-inner", TORSO_SKIN, smooth=True)

    # 5. Asymmetric hoodie drawstrings with metal aglets (spaced cleanly inside chest!)
    for x, drop, sway in ((1, 0.145, 0.006), (-1, 0.168, -0.005)):
        d_pts = []
        for t in (0.0, 0.33, 0.67, 1.0):
            y = 1.072 - drop * t
            ang = x * math.radians(10.5 + 2.5 * t) + sway * math.sin(t * math.pi)
            d_pts.append(hoodie_surface_point(y, ang, 0.011 + 0.004 * (1.0 - t)))
        add_curved_tube(body, d_pts, [0.0040] * 4, "drawstrings", "chest", sides=4)
        end_p = Vector(d_pts[-1])
        add_curved_tube(
            body,
            [tuple(end_p + Vector((0, 0.003, 0))), tuple(end_p + Vector((0, -0.016, 0.001)))],
            [0.0054, 0.0050],
            "aglets",
            "chest",
            sides=4,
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
    hole_p = hoodie_surface_point(0.985, badge_ang, 0.0108)
    add_ellipsoid(
        body,
        hole_p,
        (0.0065, 0.0065, 0.0026),
        "hood-inner",
        "chest",
        u_segs=8,
        v_segs=3,
        rot_xyz=(-4.0, -29.0, 0.0),
    )

    # 7. Flat surface-conforming 3D guitar strap wrapping cleanly OVER his left collar/shoulder
    #    saddle (clearing both rolled collar and sleeve cap!), diagonally across his hoodie chest,
    #    around his right hip, and tucked smoothly inside the guitar lower bout (zero hip nub!).
    strap_nodes = [
        # (point_xyz, outward_normal_xyz)
        ((0.092, 1.005, -0.095), (0.42, 0.12, -0.90)),  # back left into guitar upper heel
        ((0.104, 1.092, -0.046), (0.38, 0.68, -0.62)),  # rising over back of left shoulder
        ((0.108, 1.116, 0.018), (0.30, 0.94, 0.14)),  # cresting cleanly OVER collar/shoulder!
        ((0.098, 1.084, 0.076), (0.48, 0.42, 0.77)),  # front left collarbone (unbroken!)
        (hoodie_surface_point(0.995, math.radians(31.0), 0.009), (0.52, 0.08, 0.85)),
        (hoodie_surface_point(0.905, math.radians(10.0), 0.010), (0.17, 0.0, 0.98)),
        (hoodie_surface_point(0.815, math.radians(-14.0), 0.015), (-0.24, 0.0, 0.97)),
        (hoodie_surface_point(0.730, math.radians(-42.0), 0.016), (-0.67, 0.0, 0.74)),
        (hoodie_surface_point(0.688, math.radians(-70.0), 0.004), (-0.94, 0.0, 0.34)),
        (hoodie_surface_point(0.696, math.radians(-92.0), -0.005), (-0.99, 0.0, -0.04)),
        ((-0.088, 0.712, -0.088), (-0.45, 0.0, -0.89)),  # tucked cleanly inside guitar lower bout!
    ]
    strap_centers = [Vector(p) for p, _ in strap_nodes]
    strap_rings: list[list[Point]] = []
    half_w = 0.0135
    half_t = 0.0032
    for idx, (_p, n_dir) in enumerate(strap_nodes):
        p = strap_centers[idx]
        if idx == 0:
            t_vec = (strap_centers[1] - strap_centers[0]).normalized()
        elif idx == len(strap_centers) - 1:
            t_vec = (strap_centers[-1] - strap_centers[-2]).normalized()
        else:
            t_vec = (strap_centers[idx + 1] - strap_centers[idx - 1]).normalized()
        n_raw = Vector(n_dir).normalized()
        n_out = (n_raw - t_vec * n_raw.dot(t_vec)).normalized()
        w_vec = t_vec.cross(n_out).normalized()
        strap_rings.append(
            [
                tuple(p + w_vec * half_w + n_out * half_t),
                tuple(p + w_vec * half_w - n_out * half_t),
                tuple(p - w_vec * half_w - n_out * half_t),
                tuple(p - w_vec * half_w + n_out * half_t),
            ]
        )
    add_loft(body, strap_rings, "strap", TORSO_SKIN, cap_start=True, cap_end=True, smooth=False)

    # Subtle brass strap-adjuster buckle sitting flat on the upper-left chest strap
    buckle_p = hoodie_surface_point(0.995, math.radians(30.0), 0.013)
    add_ellipsoid(
        body,
        buckle_p,
        (0.016, 0.009, 0.0040),
        "brass",
        "chest",
        u_segs=6,
        v_segs=3,
        rot_xyz=(0.0, 30.0, -38.0),
    )


def arm(body: Body, side: str, x: int) -> None:
    """Smoothly sloped hoodie sleeve curving down to a plush ribbed cuff and sculpted cat paw
    hanging past the hoodie hem."""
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
    e_hi = shoulder.lerp(elbow, 0.88) + Vector((0.004 * x, 0.0, -0.002))
    f_mid = elbow.lerp(wrist, 0.46) + Vector((0.002 * x, 0.0, 0.003))
    f_blouse = wrist + Vector((0.0, 0.028, 0.0))
    cuff_top = wrist + Vector((0.0, 0.014, 0.0))
    cuff_bot = wrist + Vector((0.0, -0.022, 0.002))

    sleeve_spine = [s_root, s_cap, u_mid, e_hi, f_mid, f_blouse, cuff_top, cuff_bot]
    sleeve_radii = [
        (0.044, 0.048),
        (0.048, 0.051),
        (0.045, 0.047),
        (0.042, 0.044),
        (0.044, 0.046),
        (0.047, 0.048),
        (0.041, 0.042),
        (0.037, 0.038),
    ]
    add_curved_tube(
        body,
        [tuple(p) for p in sleeve_spine],
        sleeve_radii,
        "hoodie",
        arm_skin,
        sides=8,
        up_hint=(0.0, 0.0, 1.0),
        row_parts={6: "hoodie-band", 7: "hoodie-band"},
    )

    # Cute sculpted ginger cat paw hanging past the hoodie hem: tapered wrist, sculpted palm,
    # three distinct rounded paw digits, and an articulated thumb.
    hand_skin = blend((0.0, h_bone), (wrist.y - 0.008, f_bone), soft=0.018)
    wrist_p = wrist + Vector((0.0, -0.014, 0.002))
    palm_mid = wrist.lerp(tip, 0.34) + Vector((-0.001 * x, 0.0, 0.002))
    knuckle_p = wrist.lerp(tip, 0.60) + Vector((-0.003 * x, 0.0, 0.004))

    add_curved_tube(
        body,
        [tuple(wrist_p), tuple(palm_mid), tuple(knuckle_p)],
        [(0.023, 0.021), (0.029, 0.021), (0.026, 0.017)],
        "fur",
        hand_skin,
        sides=7,
        up_hint=(0.0, 0.0, 1.0),
        pole_end_extend=0.006,
    )
    # Three sculpted paw fingers curving slightly inward from the knuckle line.
    for z_off, y_len, r_base in ((0.014, 0.036, 0.0085), (0.000, 0.041, 0.0088), (-0.014, 0.034, 0.0080)):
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
        [0.0105, 0.0092, 0.0068],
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

    # Flush ripped knee patch + frayed threads on his RIGHT jeans knee (locked cleanly to thigh_r!)
    if side == "r":
        add_ellipsoid(
            body,
            (lx, 0.392, 0.0475),
            (0.018, 0.009, 0.0038),
            "jeans-rip",
            thigh_b,
            u_segs=6,
            v_segs=3,
        )
        for dy in (-0.0028, 0.0028):
            add_curved_tube(
                body,
                [
                    (lx - 0.015, 0.392 + dy, 0.047),
                    (lx, 0.392 + dy, 0.0518),
                    (lx + 0.015, 0.392 + dy, 0.047),
                ],
                [0.0012, 0.0014, 0.0012],
                "shoe-trim",
                thigh_b,
                sides=3,
            )

    # Iconic worn canvas high-top sneaker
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

    # Toe-cap bumper line + outer ankle patch
    cap_pts = [
        (lx - 0.044, 0.036, 0.098),
        (lx - 0.024, 0.052, 0.114),
        (lx, 0.057, 0.119),
        (lx + 0.024, 0.052, 0.114),
        (lx + 0.044, 0.036, 0.098),
    ]
    add_curved_tube(body, cap_pts, [0.0024] * len(cap_pts), "aglets", foot_b, sides=3)

    add_ellipsoid(
        body,
        (lx + x * 0.042, 0.116, -0.002),
        (0.0035, 0.014, 0.014),
        "aglets",
        ankle_skin,
        u_segs=6,
        v_segs=3,
    )


def tail(body: Body) -> None:
    """Graceful S-curved plush ginger cat tail with warm tabby bands, smoothly subdivided
    along the 5 tail joints (plus a silky rounded hook guide at the tip) and blended cleanly
    across hips & tail_1..tail_4."""
    # Start the tail root cleanly tucked inside the rear hips under the hoodie hem so the join
    # never pinches or floats from the side or back, then follow the 5 tail joints into the hook.
    tail_ctrl = [
        (0.012, 0.636, -0.068),
        TAIL[0],
        TAIL[1],
        TAIL[2],
        (0.184, 0.348, -0.194),
        TAIL[3],
        (0.174, 0.352, -0.132),
        TAIL[4],
    ]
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
        0.027 * (1.0 - 0.34 * (dists[i] / total_len))
        + 0.002 * math.sin((dists[i] / total_len) * math.pi)
        for i in range(n)
    ]
    stripe_rows = {2: "fur-stripe", 5: "fur-stripe", 8: "fur-stripe"}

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


#: The disguise's colours (#484), those of object/cap-and-glasses: a dusk slate-blue cap with a
#: darker peak and a sign-gold button, and thick black frames.
DISGUISE = {"cap": "#3E5876", "cap-peak": "#2B3D52", "cap-button": "#E3C58A", "frames": "#18191F"}


def disguise(body: Body) -> None:
    """The disguise, `worn_cap-and-glasses` (#484): a flat newsboy cap pulled low over the brow,
    the ears poking up through it, and thick round glasses over the eyes, all on the head bone so
    they follow every clip. Cheap, and it fools everyone."""
    ox, oy, oz = HEAD_ORIGIN
    # The cap's crown: its band round the head, low at the front, a puffed rim leaning forward and
    # a flat top, one hull.
    band = []
    for k in range(14):
        a = 2 * math.pi * k / 14
        dy = 0.150 - 0.026 * (1 - math.cos(a)) / 2
        band.append(head_surface_point(dy, a, offset=0.010))

    def oval(y: float, rx: float, rz: float, cz: float, n: int = 14) -> list[Point]:
        return [(rx * math.sin(2 * math.pi * k / n), y, cz + rz * math.cos(2 * math.pi * k / n)) for k in range(n)]

    crown = band + oval(oy + 0.212, 0.150, 0.148, oz + 0.040) + oval(oy + 0.236, 0.122, 0.120, oz + 0.034)
    body.hull(crown, "cap", skin="head")
    # The peak, short and stiff, out over the eyes and dipping a little.
    front = head_surface_point(0.150, 0.0, offset=0.010)
    peak = []
    for k in range(9):
        t = math.pi * k / 8
        x, dz = 0.100 * math.cos(t), 0.085 * math.sin(t)
        y = front[1] + 0.004 - 0.016 * math.sin(t)
        peak += [(x, y, front[2] - 0.012 + dz), (x, y - 0.008, front[2] - 0.012 + dz)]
    body.hull(peak, "cap-peak", skin="head")
    body.hull(
        [(x, oy + 0.234 + h, oz + 0.034 + z) for x in (-0.012, 0.012) for z in (-0.012, 0.012) for h in (0.0, 0.010)],
        "cap-button",
        skin="head",
    )
    # The glasses: a thick round rim over each eye, the bridge between and the arms back along
    # the head to the ears.
    ey, ez = oy + 0.116, oz + 0.118
    outer, inner, depth = 0.037, 0.027, 0.010
    for side in (-1, 1):
        cx, yaw = side * 0.049, math.radians(side * 12)

        def rim(u: float, v: float, w: float) -> Point:
            # (u across, v up, w out of the face) turned by the eye's yaw.
            return (cx + u * math.cos(yaw) + w * math.sin(yaw), ey + v, ez - u * math.sin(yaw) + w * math.cos(yaw))

        n = 12
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            body.hull(
                [rim(r * math.cos(a), r * math.sin(a), w) for a in (a0, a1) for r in (inner, outer) for w in (0.0, depth)],
                "frames",
                skin="head",
            )
        hinge = rim(side * outer, 0.006, depth * 0.5)
        temple = head_surface_point(0.120, side * math.radians(84), offset=0.006)
        back = head_surface_point(0.112, side * math.radians(118), offset=0.004)
        for a, b in ((hinge, temple), (temple, back)):
            body.hull([(p[0], p[1] + dy, p[2] + dz) for p in (a, b) for dy in (-0.004, 0.004) for dz in (-0.003, 0.003)], "frames", skin="head")
    bridge = [(x, ey + 0.010 + dy, ez + 0.004 + dz) for x in (-0.024, 0.024) for dy in (-0.004, 0.004) for dz in (0.0, depth)]
    body.hull(bridge, "frames", skin="head")


# ---------------------------------------------------------------------------
# Act 2 wearable looks (#613): star-shades, sequin-scarf, leather-jacket.
# Each sits cleanly on Paws without clashing with the others or `disguise`,
# and is reused by its bag object script and `clothes-rail.py`.
# ---------------------------------------------------------------------------

#: Star shades colours (#613): STYLE.md Sign gold rims & dark UI-ground lenses.
STAR_SHADES = {
    "star-gold": "#E3C58A",
    "star-lens": "#1C1D22",
}

#: Sequin scarf colours (#613): dusk rose-pink weave with Sign-gold & bulb-gold sequins.
SEQUIN_SCARF = {
    "scarf-pink": "#B96F7C",
    "scarf-gold": "#E3C58A",
    "scarf-sparkle": "#FFE3A0",
}

#: Leather biker jacket colours (#613): black leather (matching baa-no's biker palette) + silver zips.
LEATHER_JACKET = {
    "leather": "#26272E",
    "leather-lapel": "#1C1D22",
    "silver": "#B8BCC8",
}


#: The Boss's jacket: the same cut in worn brown leather, its hem, lapels and cuffs singed black (it
#: has been on fire twice).
BRUCE_JACKET = {
    "leather": "#7A4A2E",
    "leather-lapel": "#33241D",
    "silver": "#D9B66B",
}


def _identity(p: Point) -> Point:
    return (p[0], p[1], p[2])


def _add_box_prism(
    body: Body,
    a: Point,
    b: Point,
    half_w: float,
    half_t: float,
    part: str,
    skin: Skin | None,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    place: Callable[[Point], Point] = _identity,
) -> None:
    """Crisp flat-shaded rectangular bar from `a` to `b` (12 tris)."""
    va, vb = Vector(a), Vector(b)
    t_vec = vb - va
    if t_vec.length < 1e-6:
        return
    t_vec.normalize()
    hint = Vector(up_hint).normalized()
    if abs(t_vec.dot(hint)) > 0.92:
        hint = Vector((1.0, 0.0, 0.0))
    n_vec = (hint - t_vec * hint.dot(t_vec)).normalized()
    w_vec = t_vec.cross(n_vec).normalized()
    rings = []
    for p in (va, vb):
        rings.append(
            [
                place(tuple(p + w_vec * half_w + n_vec * half_t)),
                place(tuple(p + w_vec * half_w - n_vec * half_t)),
                place(tuple(p - w_vec * half_w - n_vec * half_t)),
                place(tuple(p - w_vec * half_w + n_vec * half_t)),
            ]
        )
    add_loft(body, rings, part, skin, cap_start=True, cap_end=True, smooth=False)


def star_shades(
    body: Body,
    place: Callable[[Point], Point] = _identity,
    skinned: bool = True,
    with_temples: bool = True,
) -> None:
    """Big rock-star sunglasses (`worn_star-shades`, #613): 5-pointed gold star rims with dark
    lenses, sitting cleanly on his eyes and just ahead of `worn_cap-and-glasses` so both can be
    worn together with zero clashing."""
    ox, oy, oz = HEAD_ORIGIN
    skin: Skin | None = "head" if skinned else None
    ey, ez = oy + 0.110, oz + 0.1295
    outer_r, inner_r = 0.047, 0.024
    hole_scale = 0.75
    depth = 0.0075

    def star_ring_2d(scale: float, tilt_rad: float) -> list[tuple[float, float]]:
        pts = []
        for k in range(10):
            r = (outer_r if k % 2 == 0 else inner_r) * scale
            ang = math.pi / 2 + tilt_rad + 2 * math.pi * k / 10
            pts.append((r * math.cos(ang), r * math.sin(ang)))
        return pts

    bm = body.bm
    for side in (-1, 1):
        cx = side * 0.051
        yaw = math.radians(side * 12.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        tilt = math.radians(-side * 10.0)

        def frame_pt(u: float, v: float, w: float) -> Point:
            return place((cx + u * cy_a + w * sy_a, ey + v, ez - u * sy_a + w * cy_a))

        outer_2d = star_ring_2d(1.0, tilt)
        inner_2d = star_ring_2d(hole_scale, tilt)

        # Watertight 5-pointed star rim (40 quads = 80 tris per eye)
        vo_b = [bm.verts.new(blender(frame_pt(u, v, 0.0))) for u, v in outer_2d]
        vo_f = [bm.verts.new(blender(frame_pt(u, v, depth))) for u, v in outer_2d]
        vi_b = [bm.verts.new(blender(frame_pt(u, v, 0.0))) for u, v in inner_2d]
        vi_f = [bm.verts.new(blender(frame_pt(u, v, depth))) for u, v in inner_2d]
        rim_faces: list[bmesh.types.BMFace] = []
        n = 10
        for k in range(n):
            j = (k + 1) % n
            rim_faces.append(bm.faces.new((vo_f[k], vo_f[j], vi_f[j], vi_f[k])))
            rim_faces.append(bm.faces.new((vi_b[k], vi_b[j], vo_b[j], vo_b[k])))
            rim_faces.append(bm.faces.new((vo_b[k], vo_b[j], vo_f[j], vo_f[k])))
            rim_faces.append(bm.faces.new((vi_f[k], vi_f[j], vi_b[j], vi_b[k])))
        _assign_part_and_skin(body, rim_faces, "star-gold", skin, smooth=False, recalc_normals=True)

        # Dark solid star lens nested cleanly inside the gold rim
        lens_2d = star_ring_2d(hole_scale * 1.04, tilt)
        vl_f = [bm.verts.new(blender(frame_pt(u, v, depth * 0.72))) for u, v in lens_2d]
        vl_b = [bm.verts.new(blender(frame_pt(u, v, depth * 0.28))) for u, v in lens_2d]
        vc_f = bm.verts.new(blender(frame_pt(0.0, 0.0, depth * 0.78)))
        vc_b = bm.verts.new(blender(frame_pt(0.0, 0.0, depth * 0.22)))
        lens_faces: list[bmesh.types.BMFace] = []
        for k in range(n):
            j = (k + 1) % n
            lens_faces.append(bm.faces.new((vc_f, vl_f[k], vl_f[j])))
            lens_faces.append(bm.faces.new((vc_b, vl_b[j], vl_b[k])))
            lens_faces.append(bm.faces.new((vl_b[k], vl_b[j], vl_f[j], vl_f[k])))
        _assign_part_and_skin(body, lens_faces, "star-lens", skin, smooth=False, recalc_normals=True)

        # Gold temple arms running cleanly outside the disguise glasses' arms to behind his ears
        if with_temples:
            hinge_raw = (
                cx + (side * outer_r * 0.88) * cy_a + (depth * 0.45) * sy_a,
                ey + 0.008,
                ez - (side * outer_r * 0.88) * sy_a + (depth * 0.45) * cy_a,
            )
            temple_raw = head_surface_point(0.114, side * math.radians(84.0), offset=0.012)
            ear_raw = head_surface_point(0.104, side * math.radians(118.0), offset=0.009)
            _add_box_prism(body, hinge_raw, temple_raw, 0.0032, 0.0024, "star-gold", skin, (0.0, 1.0, 0.0), place)
            _add_box_prism(body, temple_raw, ear_raw, 0.0030, 0.0022, "star-gold", skin, (0.0, 1.0, 0.0), place)

    # Gold arched nose bridge connecting the two stars
    b_l = (0.020, ey + 0.007, ez + depth * 0.5)
    b_m = (0.0, ey + 0.011, ez + depth * 0.85)
    b_r = (-0.020, ey + 0.007, ez + depth * 0.5)
    _add_box_prism(body, b_l, b_m, 0.0034, 0.0028, "star-gold", skin, (0.0, 0.0, 1.0), place)
    _add_box_prism(body, b_m, b_r, 0.0034, 0.0028, "star-gold", skin, (0.0, 0.0, 1.0), place)


def add_sequin_diamond(
    body: Body,
    center: Point,
    normal: Point,
    up: Point,
    size: float,
    lift: float,
    part: str,
    skin: Skin | None,
    place: Callable[[Point], Point] = _identity,
) -> None:
    """A crisp faceted 4-sided diamond sequin (4 tris) catching the two-tone toon ramp."""
    c = Vector(center)
    n_vec = Vector(normal).normalized()
    u_raw = Vector(up)
    u_vec = (u_raw - n_vec * u_raw.dot(n_vec)).normalized()
    r_vec = u_vec.cross(n_vec).normalized()
    bm = body.bm
    p_ring = [
        place(tuple(c + u_vec * size)),
        place(tuple(c + r_vec * (size * 0.82))),
        place(tuple(c - u_vec * size)),
        place(tuple(c - r_vec * (size * 0.82))),
    ]
    apex = place(tuple(c + n_vec * lift))
    vr = [bm.verts.new(blender(p)) for p in p_ring]
    va = bm.verts.new(blender(apex))
    faces = [
        bm.faces.new((vr[0], vr[1], va)),
        bm.faces.new((vr[1], vr[2], va)),
        bm.faces.new((vr[2], vr[3], va)),
        bm.faces.new((vr[3], vr[0], va)),
    ]
    _assign_part_and_skin(body, faces, part, skin, smooth=False, recalc_normals=True)


def sequin_scarf(
    body: Body,
    place: Callable[[Point], Point] = _identity,
    skinned: bool = True,
) -> None:
    """Long glittery sequin scarf (`worn_sequin-scarf`, #613) in dusk rose-pink and sign-gold,
    wrapped once round the neck with both fringed ends hanging down the front of the hoodie,
    clearing both the hoodie and the open leather jacket."""
    neck_skin: Skin | None = blend((0.0, "chest"), (1.105, "neck"), soft=0.03) if skinned else None
    t_skin: Skin | None = TORSO_SKIN if skinned else None

    # 1. Lush faceted neck wrap hugging outside the hoodie collar & above the leather jacket lapels
    n_segs = 10
    wrap_pts: list[Point] = []
    wrap_rads: list[tuple[float, float]] = []
    for i in range(n_segs + 1):
        ang = 2 * math.pi * (i % n_segs) / n_segs
        ca, sa = math.cos(ang), math.sin(ang)
        # Slightly lower at front where tails cross; higher at sides/back to sit cleanly on collar
        y = 1.096 - 0.020 * ca + 0.008 * (1.0 - ca) * 0.5
        rx = 0.104 + 0.006 * (1.0 - abs(ca))
        rz = 0.088 + 0.012 * max(0.0, ca)
        zc = 0.028
        wrap_pts.append(place((rx * sa, y, zc + rz * ca)))
        wrap_rads.append((0.024 + 0.005 * max(0.0, ca), 0.016))
    add_curved_tube(
        body,
        wrap_pts,
        wrap_rads,
        "scarf-pink",
        neck_skin,
        sides=5,
        cap_start=False,
        cap_end=False,
        smooth=False,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Faceted gold & bright-sparkle sequins studded around the front & sides of the neck wrap
    for idx, deg in enumerate((-70.0, -45.0, -22.0, 0.0, 22.0, 45.0, 70.0)):
        ang = math.radians(deg)
        ca, sa = math.cos(ang), math.sin(ang)
        y = 1.096 - 0.020 * ca + (0.007 if idx % 2 == 0 else -0.006)
        rx = 0.104 + 0.006 * (1.0 - abs(ca)) + 0.015
        rz = 0.088 + 0.012 * max(0.0, ca) + 0.015
        pt = (rx * sa, y, 0.028 + rz * ca)
        part = "scarf-sparkle" if idx % 3 == 0 else "scarf-gold"
        add_sequin_diamond(body, pt, (sa, 0.15, ca), (0.0, 1.0, 0.0), 0.012, 0.0055, part, neck_skin, place)

    # 2. Both hanging front ends draping down the front of the hoodie (and over open jacket edges)
    tail_specs = (
        # (side, y_top, y_bot, base_deg, end_deg, base_lift)
        (1, 1.072, 0.720, 14.0, 17.0, 0.034),   # left hanging end (slightly shorter)
        (-1, 1.066, 0.675, -13.0, -18.0, 0.036),  # right hanging end (crosses slightly over, longer)
    )
    for side, y_top, y_bot, d0, d1, lift0 in tail_specs:
        rows_o: list[list[Point]] = []
        rows_i: list[list[Point]] = []
        centers: list[tuple[Point, float, float]] = []
        n_rows = 5
        for r in range(n_rows):
            t = r / (n_rows - 1)
            y = y_top + (y_bot - y_top) * t
            ang_deg = d0 + (d1 - d0) * t + side * 2.5 * math.sin(t * math.pi)
            ang = math.radians(ang_deg)
            half_ang = math.radians(10.5 + 3.0 * t)
            lift = lift0 + 0.004 * math.sin(t * math.pi)
            th = 0.0065
            ro, ri = [], []
            for u in (-1.0, 0.0, 1.0):
                a_u = ang + u * half_ang
                bulge = 0.003 * (1.0 - u * u)
                ro.append(place(hoodie_surface_point(y, a_u, lift + bulge)))
                ri.append(place(hoodie_surface_point(y, a_u, lift + bulge - th)))
            rows_o.append(ro)
            rows_i.append(ri)
            centers.append((hoodie_surface_point(y, ang, lift + 0.003), ang, t))
        add_solid_sheet(body, rows_o, rows_i, "scarf-pink", t_skin, smooth=False)

        # Glittery alternating gold & bulb-sparkle sequins cascading down each scarf tail
        for r_idx in range(1, n_rows):
            y0 = y_top + (y_bot - y_top) * ((r_idx - 0.5) / (n_rows - 1))
            t_mid = (r_idx - 0.5) / (n_rows - 1)
            ang_mid = math.radians(d0 + (d1 - d0) * t_mid + side * 2.5 * math.sin(t_mid * math.pi))
            lift_m = lift0 + 0.004 * math.sin(t_mid * math.pi) + 0.0035
            for s_off, part_s in ((-0.009, "scarf-gold"), (0.009, "scarf-sparkle")):
                if (r_idx + (1 if s_off > 0 else 0) + (1 if side > 0 else 0)) % 2 != 0:
                    continue
                p_seq = hoodie_surface_point(y0, ang_mid + s_off * 6.0, lift_m)
                add_sequin_diamond(
                    body,
                    p_seq,
                    (math.sin(ang_mid), 0.05, math.cos(ang_mid)),
                    (0.0, 1.0, 0.0),
                    0.0105,
                    0.0045,
                    part_s,
                    t_skin,
                    place,
                )

        # Gold fringe tassels along the bottom edge of each tail (3 per end)
        ang_end = math.radians(d1)
        half_end = math.radians(12.5)
        for k in range(3):
            u = -0.75 + 1.5 * k / 2
            a_f = ang_end + u * half_end
            top_f = hoodie_surface_point(y_bot + 0.004, a_f, lift0 - 0.002)
            bot_f = hoodie_surface_point(y_bot - 0.042, a_f, lift0 - 0.004)
            _add_box_prism(body, top_f, bot_f, 0.0032, 0.0028, "scarf-gold", t_skin, (0.0, 0.0, 1.0), place)


def leather_jacket(
    body: Body,
    place: Callable[[Point], Point] = _identity,
    skinned: bool = True,
) -> None:
    """Black leather biker jacket with silver zips (`worn_leather-jacket`, #613), worn open over
    the slate hoodie so the hood still shows behind the collar, covering the hoodie's torso and
    arms and deforming identically with the arms in every clip."""
    t_skin: Skin | None = TORSO_SKIN if skinned else None
    chest_skin: Skin | None = "chest" if skinned else None

    # 1. Open biker jacket torso shell (solid cloth sheet wrapping left -> back -> right)
    #    Open front V leaves the slate hoodie front & drawstrings visible; upper back tucks
    #    cleanly beneath the draped hoodie hood so the hood sits naturally over the collar!
    torso_rows = [
        # (y, open_deg, front_side_off, back_off)
        (0.625, 25.0, 0.023, 0.015),  # bottom waist belt hem (clears kangaroo pocket!)
        (0.800, 24.0, 0.023, 0.015),  # waist
        (0.905, 26.0, 0.021, 0.014),  # mid chest
        (1.000, 31.0, 0.019, 0.010),  # upper chest (tucking under draped back hood)
        (1.062, 37.0, 0.015, 0.006),  # shoulder / collar base under back hood
    ]
    n_cols = 9
    j_outer: list[list[Point]] = []
    j_inner: list[list[Point]] = []
    thickness = 0.0065
    for y, open_deg, fs_off, bk_off in torso_rows:
        open_rad = math.radians(open_deg)
        ro, ri = [], []
        for ic in range(n_cols):
            # Sweep from +open_rad (left front edge) around +pi (back) to 2*pi - open_rad (right front)
            u = ic / (n_cols - 1)
            ang = open_rad + (2 * math.pi - 2 * open_rad) * u
            # Blend offset between front/sides and back
            back_w = max(0.0, -math.cos(ang)) ** 2
            off = fs_off * (1.0 - back_w) + bk_off * back_w
            # Dip upper back collar slightly under the back hood cowl
            y_adj = y - (0.022 * back_w if y > 0.99 else 0.0)
            ro.append(place(hoodie_surface_point(y_adj, ang, off)))
            ri.append(place(hoodie_surface_point(y_adj, ang, off - thickness)))
        j_outer.append(ro)
        j_inner.append(ri)

    add_solid_sheet(
        body,
        j_outer,
        j_inner,
        "leather",
        t_skin,
        smooth=False,
        inner_part="leather-lapel",
        row_parts={0: "leather-lapel"},  # crisp darker leather waist hem band
    )

    # 2. Classic folded notched biker lapels & side collar (framing the open front, clearing back hood)
    for side in (-1, 1):
        # Upper collar wing rising along side of neck
        c_top_in = hoodie_surface_point(1.078, side * math.radians(52.0), 0.013)
        c_top_out = hoodie_surface_point(1.068, side * math.radians(74.0), 0.021)
        c_mid_in = hoodie_surface_point(1.015, side * math.radians(32.0), 0.020)
        c_mid_out = hoodie_surface_point(1.005, side * math.radians(60.0), 0.027)
        c_bot_in = hoodie_surface_point(0.875, side * math.radians(25.0), 0.020)
        c_bot_out = hoodie_surface_point(0.925, side * math.radians(52.0), 0.026)

        lapel_o = [
            [place(c_top_in), place(c_top_out)],
            [place(c_mid_in), place(c_mid_out)],
            [place(c_bot_in), place(c_bot_out)],
        ]
        lapel_i = [
            [
                place(hoodie_surface_point(1.078, side * math.radians(52.0), 0.007)),
                place(hoodie_surface_point(1.068, side * math.radians(74.0), 0.014)),
            ],
            [
                place(hoodie_surface_point(1.015, side * math.radians(32.0), 0.013)),
                place(hoodie_surface_point(1.005, side * math.radians(60.0), 0.019)),
            ],
            [
                place(hoodie_surface_point(0.875, side * math.radians(25.0), 0.014)),
                place(hoodie_surface_point(0.925, side * math.radians(52.0), 0.019)),
            ],
        ]
        add_solid_sheet(body, lapel_o, lapel_i, "leather-lapel", chest_skin, smooth=False)

        # Vertical silver front opening zip running along the open jacket edge
        z_bot = hoodie_surface_point(0.638, side * math.radians(25.5), 0.0245)
        z_top = hoodie_surface_point(0.895, side * math.radians(26.5), 0.0235)
        _add_box_prism(body, z_bot, z_top, 0.0042, 0.0028, "silver", t_skin, (0.0, 0.0, 1.0), place)

        # Slanted silver hip zip pocket
        hp0 = hoodie_surface_point(0.705, side * math.radians(40.0), 0.0255)
        hp1 = hoodie_surface_point(0.768, side * math.radians(60.0), 0.0250)
        _add_box_prism(body, hp0, hp1, 0.0036, 0.0026, "silver", t_skin, (0.0, 0.0, 1.0), place)

    # Diagonal silver chest biker zip pocket on his left chest (+X)
    cz0 = hoodie_surface_point(0.878, math.radians(36.0), 0.0235)
    cz1 = hoodie_surface_point(0.930, math.radians(56.0), 0.0230)
    _add_box_prism(body, cz0, cz1, 0.0038, 0.0028, "silver", chest_skin, (0.0, 0.0, 1.0), place)

    # Small silver biker belt buckle on his right waist hem (-X)
    bk0 = hoodie_surface_point(0.654, math.radians(-28.0), 0.0255)
    bk1 = hoodie_surface_point(0.654, math.radians(-40.0), 0.0255)
    _add_box_prism(body, bk0, bk1, 0.011, 0.0042, "silver", t_skin, (0.0, 0.0, 1.0), place)

    # 3. Leather sleeves covering the hoodie's arms with identical bone weights so they deform
    #    cleanly with the arms in every clip (idle, walk, talk, pickup, use, sit, strum, ...).
    for side, x in SIDES.items():
        shoulder, elbow, wrist, _tip = (Vector(mirror(p, x)) for p in BIPED.arm)
        u_bone = f"upper_arm_{side}"
        f_bone = f"forearm_{side}"
        h_bone = f"hand_{side}"
        j_arm_skin: Skin | None = (
            blend(
                (0.0, h_bone),
                (wrist.y - 0.02, f_bone),
                (elbow.y, u_bone),
                (shoulder.y + 0.015, "chest"),
                soft=0.055,
            )
            if skinned
            else None
        )

        s_root = shoulder + Vector((-0.036 * x, 0.006, -0.004))
        s_cap = shoulder + Vector((0.005 * x, 0.005, 0.0))
        e_hi = shoulder.lerp(elbow, 0.88) + Vector((0.004 * x, 0.0, -0.002))
        f_mid = elbow.lerp(wrist, 0.48) + Vector((0.002 * x, 0.0, 0.003))
        cuff_top = wrist + Vector((0.0, 0.022, 0.001))
        cuff_bot = wrist + Vector((0.0, -0.022, 0.002))

        j_spine = [place(tuple(p)) for p in (s_root, s_cap, e_hi, f_mid, cuff_top, cuff_bot)]
        j_radii = [
            (0.054, 0.058),
            (0.058, 0.061),
            (0.051, 0.053),
            (0.053, 0.055),
            (0.052, 0.054),
            (0.045, 0.046),
        ]
        add_curved_tube(
            body,
            j_spine,
            j_radii,
            "leather",
            j_arm_skin,
            sides=6,
            cap_start=True,
            cap_end=True,
            smooth=False,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={4: "leather-lapel", 5: "leather-lapel"},
        )

#: The Act 3 disguise's colours (#611), matching SuperMeow's Claws Kent (art/blender/supermeow.py):
#: thick black square-rimmed frames with classic light hinge pins on the outer brow corners.
INCOGNITO_GLASSES = {"frames": "#1F2028", "hinge": "#CFC9BE"}


def incognito_glasses(body: Body) -> None:
    """The Act 3 disguise, `worn_incognito-glasses` (#611): thick black square-rimmed glasses
    matching SuperMeow's Clark-Kent gag (glasses only, no cap), skinned to the head bone so they
    follow every clip. Sized to Paws's face with open frames so his eyes and expressions stay
    readable, and curved temple arms whose tips level with the bottom rims so the standalone
    object rests flat on y = 0."""
    ox, oy, oz = HEAD_ORIGIN
    ey, ez = oy + 0.115, oz + 0.122
    depth = 0.011
    yaw = math.radians(10.0)
    cy, sy = math.cos(yaw), math.sin(yaw)

    # 8-point chamfered thick square rim in local (u outward from bridge, v up), with a heavier
    # Clark-Kent top brow bar and a gentle nose-side lower chamfer so it clears muzzle and nose.
    outer_uv = [
        (0.043, 0.036),   # 0: top-outer upper side
        (0.039, 0.040),   # 1: top-outer brow corner
        (-0.034, 0.040),  # 2: top-inner brow corner
        (-0.038, 0.035),  # 3: top-inner side
        (-0.038, -0.022), # 4: bottom-inner side
        (-0.027, -0.036), # 5: bottom-inner chamfer
        (0.031, -0.036),  # 6: bottom-outer base
        (0.041, -0.024),  # 7: bottom-outer side
    ]
    inner_uv = [
        (0.030, 0.024),   # 0
        (0.027, 0.027),   # 1
        (-0.025, 0.027),  # 2
        (-0.028, 0.024),  # 3
        (-0.028, -0.018), # 4
        (-0.022, -0.026), # 5
        (0.024, -0.026),  # 6
        (0.030, -0.019),  # 7
    ]
    base_y = ey - 0.036  # lowest resting line of the rims (and temple ear-hook tips)

    for side in (-1, 1):
        cx = ox + side * 0.049

        def rim(u: float, v: float, w: float, _cx: float = cx, _side: int = side) -> Point:
            # u runs outward from the nose bridge, v up, w forward out of the frame face.
            return (
                _cx + _side * (u * cy + w * sy),
                ey + v,
                ez - u * sy + w * cy,
            )

        n = len(outer_uv)
        for k in range(n):
            kn = (k + 1) % n
            pts = [
                rim(u, v, w)
                for u, v in (outer_uv[k], outer_uv[kn], inner_uv[kn], inner_uv[k])
                for w in (0.0, depth)
            ]
            body.hull(pts, "frames", skin="head")

        # Classic horn-rim upper-outer endpiece wing where the temple arm hinges.
        wing = [
            rim(u, v, w)
            for u, v in ((0.039, 0.040), (0.049, 0.038), (0.047, 0.023), (0.041, 0.023))
            for w in (0.0, depth)
        ]
        body.hull(wing, "frames", skin="head")

        # Small horizontal rivet pin on the front of the endpiece wing.
        pin = [
            rim(u, v, w)
            for u, v in ((0.041, 0.033), (0.047, 0.033), (0.047, 0.029), (0.041, 0.029))
            for w in (depth - 0.001, depth + 0.0018)
        ]
        body.hull(pin, "hinge", skin="head")

        # Chunky temple arm sweeping back along the head and hooking down to rest at `base_y`.
        hinge = rim(0.046, 0.031, 0.001)
        arm_nodes = [
            (hinge, 0.0055, 0.0036),
            (head_surface_point(0.142, side * math.radians(62), offset=0.008), 0.0050, 0.0034),
            (head_surface_point(0.136, side * math.radians(90), offset=0.008), 0.0046, 0.0032),
            (head_surface_point(0.128, side * math.radians(114), offset=0.008), 0.0042, 0.0030),
            (head_surface_point(0.106, side * math.radians(124), offset=0.008), 0.0040, 0.0030),
            (head_surface_point(base_y - oy + 0.004, side * math.radians(130), offset=0.008), 0.0040, 0.0030),
        ]
        for (p0, h0, t0), (p1, h1, t1) in zip(arm_nodes, arm_nodes[1:], strict=False):
            body.hull(
                [
                    (p[0] + sx, p[1] + dy, p[2] + dz)
                    for p, h, t in ((p0, h0, t0), (p1, h1, t1))
                    for sx in (-t, t)
                    for dy in (-h, h)
                    for dz in (-0.0025, 0.0025)
                ],
                "frames",
                skin="head",
            )

    # Heavy Clark-Kent saddle bridge joining the two square rims across the nose.
    inner_z = ez + 0.036 * sy
    bridge = [
        (ox + x, ey + v, inner_z + w)
        for x in (-0.014, 0.014)
        for v in (0.015, 0.029)
        for w in (0.0, depth)
    ]
    body.hull(bridge, "frames", skin="head")


def on_his_back(p: Point) -> Point:
    """A point of the guitar's own frame (the soundboard facing +Z, the neck up +Y) slung across
    his back. Positive tilt (+24 deg) sends the neck (+ly) toward +X (his LEFT shoulder, matching
    his guitar strap AND Board 2's front/side/back turnaround!)."""
    tilt, pitch = math.radians(24.0), math.radians(5.0)
    ct, st, cp, sp = math.cos(tilt), math.sin(tilt), math.cos(pitch), math.sin(pitch)
    lx, ly, lz = p
    rx = lx * ct - ly * st
    ry = lx * st + ly * ct
    py = ry * cp - lz * sp
    pz = -ry * sp - lz * cp
    return (-0.015 - rx, 0.770 + py, -0.104 + pz)


#: The Mayor's gold mane (art/blender/mayor.py "mane"), for the string she gave him on the fixed guitar.
MANE = "#E3C58A"

#: The fixed guitar's whole neck, up to its nut, in the guitar's own frame (the snap was at 0.545).
NUT_Y = 0.640


def broken_guitar(
    body: Body,
    place: Callable[[Point], Point] = on_his_back,
    skin: Skin | None = "chest",
    whole: bool = False,
) -> None:
    """The cat's battered acoustic guitar slung diagonally across his back: smooth classic
    figure-8 acoustic body with bevelled soundboard, gold rosette & soundhole, bridge, zig-zag
    crack, spray-teal & poster-red stickers, fretted dark neck poking up over his LEFT shoulder
    (+X) matching Board 2, gaffer tape at the snap, dangling headstock with 4 tuning pegs, and
    slender strings with one snapped string curling gracefully.

    `whole`: the same guitar fixed (object/guitar, art/blender/guitar.py): its neck whole to a
    straight headstock, the gaffer tape still round the old snap, and four strings, one of them
    the gold string from the Mayor's mane."""

    # 1. Lush smooth classic figure-8 acoustic guitar outline (22 symmetric keypoints —
    #    velvety rounded lower bout, crisp acoustic waist, rounded upper bout!)
    half_keys = [
        (0.000, 0.258),  # top of upper bout (neck heel)
        (0.056, 0.250),  # upper shoulder curve
        (0.094, 0.218),  # upper bout upper arc
        (0.101, 0.178),  # upper bout widest
        (0.084, 0.132),  # upper waist taper
        (0.068, 0.098),  # classic pinched acoustic waist
        (0.104, 0.056),  # lower bout upper arc
        (0.130, 0.006),  # lower bout upper-mid
        (0.132, -0.038),  # lower bout widest
        (0.114, -0.078),  # lower bout lower arc
        (0.066, -0.110),  # lower bout bottom curve
        (0.000, -0.122),  # bottom center
    ]
    full_keys = [(x, y, 0.0) for x, y in half_keys] + [
        (-x, y, 0.0) for x, y in reversed(half_keys[1:-1])
    ]
    outline_2d = [(x, y) for x, y, _ in full_keys]

    depth = 0.066
    g_rings = [
        [place((x * 0.94, y, 0.000)) for x, y in outline_2d],
        [place((x, y, 0.008)) for x, y in outline_2d],
        [place((x, y, depth - 0.008)) for x, y in outline_2d],
        [place((x * 0.94, y, depth)) for x, y in outline_2d],
    ]
    add_loft(
        body,
        g_rings,
        "guitar-side",
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=place((0.0, 0.060, -0.002)),
        pole_end=place((0.0, 0.060, depth + 0.002)),
        smooth=True,
        row_parts={-1: "guitar-side", 2: "guitar", 3: "guitar"},
    )

    # 2. Soundhole & delicate gold rosette ring
    sh_x, sh_y = 0.0, 0.124
    rosette_r = 0.039
    hole_r = 0.032
    r_segs = 10
    rosette_pts = [
        place(
            (
                sh_x + rosette_r * math.cos(2 * math.pi * i / r_segs),
                sh_y + rosette_r * math.sin(2 * math.pi * i / r_segs),
                depth + 0.0025,
            )
        )
        for i in range(r_segs + 1)
    ]
    add_curved_tube(
        body,
        rosette_pts,
        [0.0025] * len(rosette_pts),
        "brass",
        skin,
        sides=3,
        cap_start=False,
        cap_end=False,
    )

    hole_rings = [
        [
            place(
                (
                    sh_x + hole_r * math.cos(2 * math.pi * i / r_segs),
                    sh_y + hole_r * math.sin(2 * math.pi * i / r_segs),
                    depth - 0.001,
                )
            )
            for i in range(r_segs)
        ],
        [
            place(
                (
                    sh_x + hole_r * math.cos(2 * math.pi * i / r_segs),
                    sh_y + hole_r * math.sin(2 * math.pi * i / r_segs),
                    depth + 0.0028,
                )
            )
            for i in range(r_segs)
        ],
    ]
    add_loft(
        body,
        hole_rings,
        "soundhole",
        skin,
        cap_start=False,
        cap_end=True,
        pole_end=place((sh_x, sh_y, depth + 0.0028)),
        smooth=False,
    )

    # 3. Wooden acoustic bridge + light cream saddle
    br_y = -0.024
    br_rings = [
        [
            place((dx, br_y + dy, depth - 0.001))
            for dx, dy in ((-0.036, -0.011), (0.036, -0.011), (0.036, 0.011), (-0.036, 0.011))
        ],
        [
            place((dx, br_y + dy, depth + 0.008))
            for dx, dy in ((-0.033, -0.009), (0.033, -0.009), (0.033, 0.009), (-0.033, 0.009))
        ],
    ]
    add_loft(body, br_rings, "headstock", skin, cap_start=False, cap_end=True, smooth=False)
    add_curved_tube(
        body,
        [
            place((-0.026, br_y + 0.002, depth + 0.0095)),
            place((0.026, br_y + 0.002, depth + 0.0095)),
        ],
        [0.0020, 0.0020],
        "strings",
        skin,
        sides=3,
    )

    # 4. Zig-zag body crack (Board 2!)
    crack_pts = [
        place((-0.062, 0.025, depth + 0.003)),
        place((-0.020, 0.008, depth + 0.003)),
        place((-0.044, -0.020, depth + 0.003)),
        place((0.008, -0.052, depth + 0.003)),
        place((-0.010, -0.082, depth + 0.003)),
    ]
    add_curved_tube(body, crack_pts, [0.0025] * len(crack_pts), "crack", skin, sides=3)

    # 5. Board 2 stickers: tilted spray-teal rectangle + poster-red circle
    st_ang = math.radians(-14.0)
    cs, ss = math.cos(st_ang), math.sin(st_ang)
    sx0, sy0 = 0.054, 0.165
    teal_rect = [
        (sx0 + dx * cs - dy * ss, sy0 + dx * ss + dy * cs)
        for dx, dy in ((-0.022, -0.017), (0.022, -0.017), (0.022, 0.017), (-0.022, 0.017))
    ]
    add_loft(
        body,
        [
            [place((px, py, depth - 0.001)) for px, py in teal_rect],
            [place((px, py, depth + 0.0032)) for px, py in teal_rect],
        ],
        "patch",
        skin,
        cap_start=False,
        cap_end=True,
        smooth=False,
    )
    rx0, ry0, rr = -0.065, -0.042, 0.022
    red_rings = [
        [
            place(
                (
                    rx0 + rr * math.cos(2 * math.pi * i / 8),
                    ry0 + rr * math.sin(2 * math.pi * i / 8),
                    depth - 0.001,
                )
            )
            for i in range(8)
        ],
        [
            place(
                (
                    rx0 + rr * math.cos(2 * math.pi * i / 8),
                    ry0 + rr * math.sin(2 * math.pi * i / 8),
                    depth + 0.0032,
                )
            )
            for i in range(8)
        ],
    ]
    add_loft(body, red_rings, "sticker-red", skin, cap_start=False, cap_end=True, smooth=False)

    # 6. Slender dark-wood guitar neck & fretboard with subtle frets
    neck_rings = []
    top = ((0.530, 0.018), (NUT_Y, 0.016)) if whole else ((0.530, 0.018), (0.545, 0.015))
    for y, hw in ((0.228, 0.023), (0.380, 0.020), *top):
        neck_rings.append(
            [
                place((-hw, y, depth + 0.004)),
                place((hw, y, depth + 0.004)),
                place((hw * 0.92, y, depth - 0.016)),
                place((0.0, y, depth - 0.024)),
                place((-hw * 0.92, y, depth - 0.016)),
            ]
        )
    add_loft(body, neck_rings, "guitar-neck", skin, cap_start=True, cap_end=True, smooth=False)

    for fy in (0.300, 0.352, 0.404, 0.454, *((0.560, 0.600) if whole else ())):
        add_curved_tube(
            body,
            [place((-0.019, fy, depth + 0.005)), place((0.019, fy, depth + 0.005))],
            [0.0015, 0.0015],
            "aglets",
            skin,
            sides=3,
        )

    # 7. Gaffer tape wrapped snugly around the snapped upper neck
    tape_rings = []
    for y in (0.484, 0.502, 0.520):
        hw = 0.0235
        tape_rings.append(
            [
                place((-hw, y, depth + 0.008)),
                place((hw, y, depth + 0.008)),
                place((hw, y, depth - 0.022)),
                place((0.0, y, depth - 0.029)),
                place((-hw, y, depth - 0.022)),
            ]
        )
    add_loft(body, tape_rings, "tape", skin, cap_start=True, cap_end=True, smooth=False)

    # 8. Dangling snapped headstock hanging cleanly OUTSIDE his left shoulder (+X)! Whole: on
    #    the neck, straight up from the nut.
    hs_origin = Vector((0.0, NUT_Y - 0.002, depth - 0.006)) if whole else Vector((-0.044, 0.522, depth - 0.006))
    hs_tilt = math.radians(0.0 if whole else 150.0)
    ch, sh = math.cos(hs_tilt), math.sin(hs_tilt)

    def hs_pt(lx: float, ly: float, lz: float) -> Point:
        gx = hs_origin.x + lx * ch - ly * sh
        gy = hs_origin.y + lx * sh + ly * ch
        gz = hs_origin.z + lz
        return place((gx, gy, gz))

    hs_rings = []
    for ly, hw in ((0.000, 0.018), (0.016, 0.025), (0.072, 0.026), (0.086, 0.021)):
        hs_rings.append(
            [
                hs_pt(-hw, ly, 0.008),
                hs_pt(hw, ly, 0.008),
                hs_pt(hw, ly, -0.010),
                hs_pt(-hw, ly, -0.010),
            ]
        )
    add_loft(body, hs_rings, "headstock", skin, cap_start=True, cap_end=True, smooth=False)

    # 4 crisp round tuning pegs (lightweight 6-sided discs)
    for side_x in (-1, 1):
        for ly in (0.028, 0.058):
            add_curved_tube(
                body,
                [hs_pt(side_x * 0.022, ly, -0.001), hs_pt(side_x * 0.036, ly, -0.001)],
                [0.0030, 0.0030],
                "pegs",
                skin,
                sides=4,
            )
            add_ellipsoid(
                body,
                hs_pt(side_x * 0.039, ly, -0.001),
                (0.0075, 0.0065, 0.0065),
                "pegs",
                skin,
                u_segs=5,
                v_segs=3,
            )

    # 9. Whole: four strings from the bridge to the nut, the one from the Mayor's mane in gold.
    if whole:
        for sx, part in ((-0.0105, "strings"), (-0.0035, "strings"), (0.0035, "strings"), (0.0105, "mane")):
            add_curved_tube(
                body,
                [place((sx, br_y + 0.004, depth + 0.010)), place((sx * 0.8, NUT_Y, depth + 0.008))],
                [0.0017, 0.0015],
                part,
                skin,
                sides=3,
            )
        return

    # 9. Three slender guitar strings + headstock tether + compact curled snapped string!
    for sx in (-0.011, 0.0, 0.011):
        top_y = 0.498 if sx == 0.0 else 0.542
        add_curved_tube(
            body,
            [place((sx, br_y + 0.004, depth + 0.010)), place((sx * 0.9, top_y, depth + 0.008))],
            [0.0017, 0.0015],
            "strings",
            skin,
            sides=3,
        )

    # Smooth looping string holding the dangling headstock
    tether_ctrl = [
        place((-0.010, 0.542, depth + 0.008)),
        place((-0.028, 0.568, depth + 0.012)),
        place((-0.050, 0.554, depth + 0.010)),
        hs_pt(-0.004, 0.010, 0.006),
    ]
    tether_smooth = catmull_rom(tether_ctrl, subdivisions=2)
    add_curved_tube(
        body,
        [tuple(p) for p in tether_smooth],
        [0.0017] * len(tether_smooth),
        "strings",
        skin,
        sides=3,
    )

    # Compact graceful curling snapped string near the gaffer tape (Board 2!)
    loose_ctrl = [
        place((0.000, 0.498, depth + 0.008)),
        place((-0.022, 0.480, depth + 0.018)),
        place((-0.038, 0.440, depth + 0.020)),
        place((-0.020, 0.405, depth + 0.016)),
        place((-0.034, 0.378, depth + 0.014)),
    ]
    loose_smooth = catmull_rom(loose_ctrl, subdivisions=2)
    add_curved_tube(
        body,
        [tuple(p) for p in loose_smooth],
        [0.0017] * len(loose_smooth),
        "strings",
        skin,
        sides=3,
    )


def open_mouth(rig, mat) -> object:
    """The open talking mouth (`face_mouth_open`): a dark curved oval/D-shape fitted to the front
    of the cat's muzzle, centred on the smile and parented to the `head` bone so `three3d/face.ts`
    can hide it while shut and scale it up to 1.6x while speaking."""
    import bpy
    from mathutils import Matrix

    ox, oy, oz = HEAD_ORIGIN
    at = (ox, oy + 0.036, oz + 0.1425)
    bm = bmesh.new()
    center = bm.verts.new(blender((0.0, -0.0010, 0.0062)))
    n_segs = 12
    rx, ry_top, ry_bot = 0.0175, 0.0105, 0.0115
    rim = []
    for i in range(n_segs):
        ang = 2.0 * math.pi * i / n_segs
        s, c = math.sin(ang), math.cos(ang)
        lx = rx * s * (1.0 - 0.06 * c)
        ly = (ry_top if c >= 0.0 else ry_bot) * c
        lz = 0.0038 * max(0.0, c) - 0.0080 * max(0.0, -c) + 0.0005 * (s * s)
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
    rig = armature("protagonist", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("protagonist-body", rig.object)
    # The guitar on his back is its own mesh, one for each guitar he may carry: `carried_broken-guitar`
    # and, mended, `carried_guitar`. The game shows the one for the item he carries and hides it
    # while he holds object/<name> in front of him (docs/ARCHITECTURE.md section 8, "Holding").
    carried = Body(materials)
    broken_guitar(carried)
    carried.finish("carried_broken-guitar", rig.object)
    mended = Body({**materials, "mane": material("mane", MANE)})
    broken_guitar(mended, whole=True)
    # Left out of the previews, which show him as he starts, with the broken one.
    mended.finish("carried_guitar", rig.object).hide_render = True
    # The disguise (#484) and Act 2 wearable looks (#613), drawn only while he wears their items
    # (the engine's `worn_<item>` nodes), so hidden in the base previews.
    worn = Body({part: material(part, hex_colour) for part, hex_colour in DISGUISE.items()})
    disguise(worn)
    worn = worn.finish("worn_cap-and-glasses", rig.object)
    worn.hide_render = True

    worn_shades_body = Body({part: material(part, hex_colour) for part, hex_colour in STAR_SHADES.items()})
    star_shades(worn_shades_body)
    worn_shades = worn_shades_body.finish("worn_star-shades", rig.object)
    worn_shades.hide_render = True

    worn_scarf_body = Body({part: material(part, hex_colour) for part, hex_colour in SEQUIN_SCARF.items()})
    sequin_scarf(worn_scarf_body)
    worn_scarf = worn_scarf_body.finish("worn_sequin-scarf", rig.object)
    worn_scarf.hide_render = True

    worn_jacket_body = Body({part: material(part, hex_colour) for part, hex_colour in LEATHER_JACKET.items()})
    leather_jacket(worn_jacket_body)
    worn_jacket = worn_jacket_body.finish("worn_leather-jacket", rig.object)
    worn_jacket.hide_render = True

    # Bruce Sproutsteen's jacket, the same cut: his own materials, so it draws as another jacket.
    worn_bruce_body = Body({part: material(f"bruce-{part}", colour) for part, colour in BRUCE_JACKET.items()})
    leather_jacket(worn_bruce_body)
    worn_bruce = worn_bruce_body.finish("worn_bruce-jacket", rig.object)
    worn_bruce.hide_render = True

    # The Act 3 disguise (#611): thick black square-rimmed glasses only (matching SuperMeow),
    # drawn only while he wears object/incognito-glasses. Kept alongside worn_cap-and-glasses so
    # older saves still draw.
    incognito = Body({part: material(part, hex_colour) for part, hex_colour in INCOGNITO_GLASSES.items()})
    incognito_glasses(incognito)
    incognito = incognito.finish("worn_incognito-glasses", rig.object)
    incognito.hide_render = True
    anchors(rig, BIPED)
    open_mouth(rig, materials["mouth-inside"])
    clips(rig, BIPED)
    sit_clip(rig, BIPED)
    lie_clip(rig, BIPED)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            clips=("idle", "talk", "walk", "lie"),
        )
        # In disguise: the cap and glasses shown, the guitar on his back as he would carry it.
        import bpy

        from lib.preview import frames, turnaround

        all_worn = (worn, worn_shades, worn_scarf, worn_jacket, worn_bruce, incognito)

        def show_only(*active) -> None:
            for obj in all_worn:
                obj.hide_render = obj not in active

        show_only(worn)
        folder = os.path.join(os.path.abspath(args.previews), "disguise")
        os.makedirs(folder, exist_ok=True)
        rig.play(bpy.data.actions["idle"], 0)
        turnaround(rig.object, folder, HEIGHT)
        for clip in ("idle", "talk", "walk"):
            frames(rig, folder, HEIGHT, clip)
        # Act 3 disguise: incognito glasses only, turnaround with the glasses worn.
        show_only(incognito)
        incognito_folder = os.path.join(os.path.abspath(args.previews), "incognito-glasses")
        os.makedirs(incognito_folder, exist_ok=True)
        rig.play(bpy.data.actions["idle"], 0)
        turnaround(rig.object, incognito_folder, HEIGHT)

        # Each Act 2 look alone, all three together, and all three with the disguise (#613).
        look_sets = (
            ("star-shades", (worn_shades,), ()),
            ("sequin-scarf", (worn_scarf,), ()),
            ("leather-jacket", (worn_jacket,), ("walk", "talk", "pickup", "use")),
            ("bruce-jacket", (worn_bruce,), ("walk", "talk")),
            ("all-looks", (worn_shades, worn_scarf, worn_jacket), ()),
            ("all-looks-with-disguise", (worn, worn_shades, worn_scarf, worn_jacket), ()),
        )
        for name, active, look_clips in look_sets:
            show_only(*active)
            look_dir = os.path.join(os.path.abspath(args.previews), name)
            os.makedirs(look_dir, exist_ok=True)
            rig.play(bpy.data.actions["idle"], 0)
            turnaround(rig.object, look_dir, HEIGHT)
            for clip in look_clips:
                frames(rig, look_dir, HEIGHT, clip)


if __name__ == "__main__":
    main()
