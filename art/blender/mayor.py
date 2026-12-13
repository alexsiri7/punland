"""The Mayor of Punland: a mare, tall and dignified, with a long gold mane (she makes the cat a
guitar string out of it, so it has to read), and a red sash of office from her right shoulder to
her left hip with a gold medal on it. The Mayor's office reference art
(docs/design/rooms/mayors-office.svg, `#mayor`) is the reference: a chestnut coat, a long head with
its ears up, the mane falling over her right shoulder, dark hooves. About 1.8 m to the tips of the
ears: the tallest of the cast.

    blender -b --factory-startup --python art/blender/mayor.py -- \\
        --out frontend/public/models/characters/mayor.glb \\
        [--previews docs/screenshots/blender/mayor]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, her left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette strictly from docs/design/STYLE.md, mayors-office.svg, and mayors-office.py.
COLOURS = {
    "coat": "#6E4038",          # STYLE.md Brick: rich chestnut mare coat
    "coat-points": "#5A332D",   # STYLE.md Brick shade: deeper chestnut lower fetlocks & ear tips
    "muzzle": "#5A332D",        # STYLE.md Brick shade: velvety dark chestnut equine muzzle
    "inner-ear": "#9E6458",     # mayors-office.svg: warm dusty clay inner ear hollow
    "hooves": "#2F2D35",        # STYLE.md Road: dark charcoal hooves
    "hoof-band": "#3A3C46",     # STYLE.md Slot edge: subtle slate coronet rim
    "eyes": "#F4EFE6",          # mayors-office.svg: warm off-white sclera
    "pupils": "#16161A",        # face.ts: crisp ink pupils ONLY
    "ink": "#16161A",           # nostril hollows (unaffected by blink)
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#2A1C1A",       # face.ts: dignified winged lashes
    "brows": "#2A1C1A",         # face.ts: softly arched benevolent brows
    "mouth": "#2A1C1A",         # face.ts: gentle closed-mouth smile
    "mouth-inside": "#16161A",  # face.ts: dark open-mouth cavity inside the horse muzzle
    "mane": "#E3C58A",          # STYLE.md Sign gold: primary luminous golden mane & tail
    "mane-mid": "#E8B566",      # STYLE.md Window glow: warm sunlit gold hair wave mid-tone
    "mane-lock": "#C99A54",     # STYLE.md Lamp amber: deep amber-gold under-locks
    "sash": "#C8483B",          # STYLE.md Poster red: ceremonial sash of office
    "sash-fold": "#A23A30",     # mayors-office.svg flag shade: crimson rosette inner folds
    "sash-trim": "#E3C58A",     # STYLE.md Sign gold: woven gold sash border & fringe
    "medal": "#E3C58A",         # STYLE.md Sign gold: sculpted mayoral medallion & sunburst
    "medal-shade": "#C99A54",   # STYLE.md Lamp amber: recessed gold inner bezel & clasp accent
    "medal-enamel": "#2E3A52",  # STYLE.md Dusk blue: civic enamel field matching office portrait
}

#: Metres, to the tips of the ears; the registry's `height` for character/mayor.
HEIGHT = 1.8

#: The tail's joints, sweeping in a graceful continuous equine arch behind her legs.
TAIL = [
    (0.0, 0.855, -0.118),
    (0.0, 0.790, -0.232),
    (0.0, 0.615, -0.300),
    (0.0, 0.430, -0.312),
]

# Tall, stately standing mare: noble horse head on an elegantly arched equine neck,
# seamless organically sloped shoulders, slender waist, shapely hips, long athletic
# thoroughbred legs grounded flat at y = 0, and alert upright cupped ears reaching 1.80 m.
BIPED = Biped(
    spine=(
        (0.0, 0.84, 0.0),      # hips
        (0.0, 1.00, 0.005),    # spine (waist)
        (0.0, 1.17, 0.012),    # chest
        (0.0, 1.35, 0.005),    # neck base
        (0.0, 1.525, 0.024),   # head pivot (throatlatch)
        (0.0, 1.69, 0.012),    # crown / poll
    ),
    arm=(
        (0.148, 1.252, -0.006),  # shoulder nestled smoothly inside sloped shoulder mantle
        (0.194, 1.015, -0.022),  # elbow with gentle relaxed curve
        (0.204, 0.802, 0.018),   # wrist relaxed gently forward
        (0.205, 0.724, 0.028),   # refined dark hoof-hand tip
    ),
    leg=(
        (0.080, 0.84, 0.0),      # hip
        (0.075, 0.47, 0.026),    # knee (graceful subtle thoroughbred taper)
        (0.073, 0.095, -0.010),  # ankle / fetlock
        (0.073, 0.0, 0.090),     # hoof toe
    ),
    back=(0.0, 1.17, -0.14),
    ears=((0.050, 1.670, -0.004), (0.068, HEIGHT, 0.010)),
    tail=tuple(TAIL),
    hand=(0.205, 0.764, 0.024),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.06)

# Unified continuous torso + smoothly sloped shoulders + elegant arched equine neck:
# (y, half_width, front_z, back_z)
TORSO_NECK_PROFILE = [
    (0.750, 0.050, 0.044, -0.068),  # smooth rounded pelvis arch flowing cleanly into hamstrings
    (0.790, 0.128, 0.092, -0.104),  # full rounded lower haunches
    (0.848, 0.156, 0.106, -0.118),  # shapely feminine equine hips & rounded croup
    (0.922, 0.132, 0.098, -0.106),  # lower waist taper
    (0.995, 0.112, 0.094, -0.094),  # graceful slender waist
    (1.075, 0.136, 0.114, -0.104),  # lower ribcage flare
    (1.160, 0.158, 0.132, -0.114),  # proud stately chest
    (1.224, 0.162, 0.124, -0.114),  # upper chest breadth
    (1.266, 0.154, 0.110, -0.104),  # smoothly sloping shoulder mantle
    (1.298, 0.134, 0.098, -0.094),  # seamless upper trapezius transition
    (1.328, 0.106, 0.088, -0.084),  # graceful collarbone & withers slope
    (1.360, 0.082, 0.082, -0.076),  # refined equine neck base
    (1.422, 0.067, 0.082, -0.066),  # proud arched mid-neck
    (1.484, 0.060, 0.084, -0.052),  # sleek arched upper equine neck
    (1.545, 0.058, 0.078, -0.040),  # refined throatlatch tucking cleanly inside jowl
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
    ring_parts: dict[int, str] | None = None,
    cap_start_part: str | None = None,
    cap_end_part: str | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth closed tube through `rings` (each ring having equal length `n >= 3`)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    face_overrides: list[tuple[bmesh.types.BMFace, str]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        bpart = ring_parts.get(r_idx, part) if ring_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                faces.append(f)
                if bpart != part:
                    face_overrides.append((f, bpart))
            except ValueError:
                pass

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        spart = cap_start_part or (ring_parts.get(0, part) if ring_parts else part)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
                faces.append(f)
                if spart != part:
                    face_overrides.append((f, spart))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        epart = cap_end_part or (ring_parts.get(len(rings) - 2, part) if ring_parts else part)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
                faces.append(f)
                if epart != part:
                    face_overrides.append((f, epart))
            except ValueError:
                pass

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, override in face_overrides:
        f.material_index = _ensure_slot(body, override)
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
    close_v: bool = False,
    row_parts: dict[int, str] | None = None,
    col_parts: dict[int, str] | None = None,
    inner_part: str | None = None,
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

    v_range = rows if close_v else rows - 1
    u_range = cols if close_u else cols - 1

    def cell_part(r: int, c: int) -> str:
        if row_parts and r in row_parts:
            return row_parts[r]
        if col_parts and c in col_parts:
            return col_parts[c]
        return part

    for r in range(v_range):
        rn = (r + 1) % rows
        for c in range(u_range):
            cn = (c + 1) % cols
            bp = cell_part(r, c)
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[rn][cn], vo[rn][c]))
            fi = bm.faces.new((vi[r][cn], vi[r][c], vi[rn][c], vi[rn][cn]))
            faces.extend((fo, fi))
            if bp != part:
                face_band.append((fo, bp))
                face_band.append((fi, inner_part or bp))
            elif inner_part and inner_part != part:
                face_band.append((fi, inner_part))

    if not close_v:
        for c in range(u_range):
            cn = (c + 1) % cols
            tp = cell_part(0, c)
            bp = cell_part(rows - 2, c)
            ft = bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn]))
            fb = bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c]))
            rim_faces.extend((ft, fb))
            if tp != part:
                face_band.append((ft, tp))
            if bp != part:
                face_band.append((fb, bp))

    if not close_u:
        for r in range(v_range):
            rn = (r + 1) % rows
            lp = cell_part(r, 0)
            rp = cell_part(r, cols - 2)
            fl = bm.faces.new((vo[r][0], vo[rn][0], vi[rn][0], vi[r][0]))
            fr = bm.faces.new((vo[rn][-1], vo[r][-1], vi[r][-1], vi[rn][-1]))
            rim_faces.extend((fl, fr))
            if lp != part:
                face_band.append((fl, lp))
            if rp != part:
                face_band.append((fr, rp))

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
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    ring_parts: dict[int, str] | None = None,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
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
        rings.append([
            tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        pole_start=pole_start,
        pole_end=pole_end,
        smooth=smooth,
        ring_parts=ring_parts,
    )


def add_hair_ribbon(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: Point,
    part: str,
    skin: Skin | None,
    *,
    sides: int = 6,
    smooth: bool = True,
    root_taper: bool = True,
    tip_extend: float = 0.020,
) -> list[bmesh.types.BMFace]:
    """Sculpts a silky, full-bodied curved hair lock along `spine` with soft organic taper."""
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

        w = widths[i]
        th = thicknesses[i]
        rings.append([
            tuple(p + w_vec * (w * math.cos(ang)) + n_vec * (th * math.sin(ang)))
            for ang in (2 * math.pi * k / sides for k in range(sides))
        ])

    start_pole = (
        tuple(pts[0] - (pts[1] - pts[0]).normalized() * 0.015) if root_taper else None
    )
    end_dir = (pts[-1] - pts[-2]).normalized()
    tip_pole = tuple(pts[-1] + end_dir * tip_extend)
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=start_pole,
        pole_end=tip_pole,
        smooth=smooth,
    )


def sample_torso_profile(y: float) -> tuple[float, float, float]:
    """Smoothly interpolates (half_width, front_z, back_z) along the unified torso & neck loft."""
    if y <= TORSO_NECK_PROFILE[0][0]:
        _, w, fz, bz = TORSO_NECK_PROFILE[0]
        return w, fz, bz
    if y >= TORSO_NECK_PROFILE[-1][0]:
        _, w, fz, bz = TORSO_NECK_PROFILE[-1]
        return w, fz, bz
    for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(
        TORSO_NECK_PROFILE, TORSO_NECK_PROFILE[1:], strict=False
    ):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t)
            return w0 + (w1 - w0) * t, f0 + (f1 - f0) * t, b0 + (b1 - b0) * t
    _, w, fz, bz = TORSO_NECK_PROFILE[-1]
    return w, fz, bz


def torso_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the sculpted mare torso/neck at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz = sample_torso_profile(y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    return ((w + offset) * s, y, cz + (rz + offset) * c)


def torso_surface_normal(y: float, angle_from_front: float) -> Vector:
    """Approximate outward unit normal on the torso at `(y, angle_from_front)`."""
    p0 = Vector(torso_surface_point(y, angle_from_front, 0.0))
    p1 = Vector(torso_surface_point(y, angle_from_front, 0.01))
    v = p1 - p0
    return v.normalized() if v.length > 1e-6 else Vector((0.0, 0.0, 1.0))


def sash_center_y(theta: float) -> float:
    """Height along the tailored diagonal sash wrapping from right shoulder to front-left hip."""
    # Phase-shifted so highest point sits neatly atop her right shoulder (theta ~ -102 deg)
    # and lowest point reaches her left hip cleanly (theta ~ +78 deg).
    th = theta + math.radians(12.0)
    s_th = math.sin(th)
    shoulder_boost = 0.016 * max(0.0, -s_th) ** 2
    return 1.112 - 0.198 * s_th + shoulder_boost


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    torso_and_neck(body)
    head(body)
    mane(body)
    sash_and_medal(body)
    for side, x in SIDES.items():
        arm(body, side, x)
        leg(body, side, x)
    tail(body)


def torso_and_neck(body: Body) -> None:
    """Single seamless loft from rounded equine hips through slender waist, proud chest,
    organically sloped shoulders, and elegant arched equine neck."""
    segs = 14
    rings = [
        [torso_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in TORSO_NECK_PROFILE
    ]

    full_skin = blend(
        (0.0, "hips"),
        (BIPED.spine[1][1], "spine"),
        (BIPED.spine[2][1], "chest"),
        (BIPED.spine[3][1], "neck"),
        (BIPED.spine[4][1], "head"),
        soft=0.055,
    )
    add_loft(
        body,
        rings,
        "coat",
        full_skin,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.740, -0.008),
        pole_end=(0.0, 1.572, 0.022),
        smooth=True,
    )


def head(body: Body) -> None:
    """Noble, sculpted thoroughbred mare head: compact cranium tucked cleanly inside the mane
    (zero exposed rear spike!), graceful curved equine jowl & cheek, broad brow framing
    warm forward-readable eyes cleanly inside the front silhouette, sleek tapered bridge,
    and soft velvety dark chestnut muzzle with sculpted nostrils and dignified gentle smile."""
    # (z, y_center, half_width, y_top_off, y_bot_off, jowl_bias)
    stations = [
        (-0.048, 1.608, 0.045, 0.054, 0.072, 0.12),   # 0: compact occiput hidden inside nape mane
        (-0.006, 1.592, 0.077, 0.082, 0.112, 0.24),   # 1: rear cranium & sculpted rounded jowl
        (0.036, 1.592, 0.087, 0.090, 0.112, 0.25),    # 2: poll & full noble equine cheek/jowl
        (0.080, 1.596, 0.086, 0.084, 0.086, 0.06),    # 3: broad brow & smooth orbital arch
        (0.128, 1.570, 0.059, 0.059, 0.062, 0.02),    # 4: upper nasal bridge framing front of eyes
        (0.184, 1.542, 0.045, 0.044, 0.050, 0.00),    # 5: sleek gently-dished aristocratic bridge
        (0.232, 1.518, 0.049, 0.046, 0.038, 0.02),    # 6: coat -> velvety upper muzzle transition
        (0.270, 1.504, 0.057, 0.049, 0.031, 0.04),    # 7: full velvety upper muzzle above jaw line
        (0.300, 1.498, 0.041, 0.034, 0.025, 0.02),    # 8: refined upper lip & soft nose front
    ]

    segs = 14
    rings: list[list[Point]] = []
    for z, yc, rx, yt, yb, jowl in stations:
        ring_pts: list[Point] = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            s = math.sin(ang)
            c = math.cos(ang)
            ry = yt if c >= 0 else yb
            width_mod = 1.0 + jowl * max(0.0, -c) * (1.0 - 0.35 * abs(c))
            # Refine upper nasal ridge gracefully forward of the eyes while keeping brow broad
            top_refine = 1.0 - 0.17 * max(0.0, c) if z > 0.11 else 1.0
            px = rx * width_mod * top_refine * s
            py = yc + ry * c
            pz = z + (0.011 * c if z > 0.08 else 0.0)
            ring_pts.append((px, py, pz))
        rings.append(ring_pts)

    add_loft(
        body,
        rings,
        "coat",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 1.608, -0.062),
        pole_end=(0.0, 1.498, 0.316),
        smooth=True,
        ring_parts={6: "muzzle", 7: "muzzle"},
        cap_end_part="muzzle",
    )

    # Warm, confident, dignified closed-mouth smile riding cleanly ON the velvety muzzle surface
    # with softly lifted corners and slender center curve so it reads warm even dead-front!
    smile_pts = [
        (-0.048, 1.497, 0.244),
        (-0.054, 1.486, 0.272),
        (-0.035, 1.480, 0.299),
        (0.000, 1.479, 0.310),
        (0.035, 1.480, 0.299),
        (0.054, 1.486, 0.272),
        (0.048, 1.497, 0.244),
    ]
    add_curved_tube(
        body,
        smile_pts,
        [0.0019, 0.0025, 0.0025, 0.0023, 0.0025, 0.0025, 0.0019],
        "mouth",
        "head",
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Sculpted equine nostrils (soft flare wing + crisp teardrop hollow)
    for x in SIDES.values():
        add_ellipsoid(
            body,
            (x * 0.033, 1.522, 0.284),
            (0.0125, 0.0115, 0.0145),
            "muzzle",
            "head",
            u_segs=6,
            v_segs=4,
            rot_xyz=(10.0, x * 30.0, 0.0),
        )
        add_ellipsoid(
            body,
            (x * 0.030, 1.520, 0.295),
            (0.0085, 0.0105, 0.0058),
            "ink",
            "head",
            u_segs=6,
            v_segs=4,
            rot_xyz=(16.0, x * 34.0, x * -18.0),
        )

    eyes_and_brows(body)
    for side, x in SIDES.items():
        ear(body, side, x)


def eyes_and_brows(body: Body) -> None:
    """Warm, charismatic, dignified mare eyes angled cleanly along the orbital plane (~22 deg yaw)
    with pupils centered in the visible almond sclera (balanced white inner & outer margins,
    zero cross-eye!), delicate upper-left catchlights, warm chestnut upper lids with crisp
    winged ink lashes, and softly arched benevolent brows."""
    for x in SIDES.values():
        ex, ey, ez = x * 0.048, 1.613, 0.110
        yaw = x * 22.0
        pitch = 2.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Generous warm off-white sclera cleanly seated inside the orbital plane
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0265, 0.0255, 0.0140),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(pitch, yaw, 0.0),
        )

        # Expressive dark pupil centered cleanly in the VISIBLE sclera (balanced inner & outer!)
        p_center = eye_c + tx_vec * (x * 0.0060) + up_vec * (-0.0014) + fwd_vec * 0.0114
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0118, 0.0130, 0.0046),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(pitch, yaw, 0.0),
        )

        # Delicate warm upper-left jewel catchlight (never swallows the dark pupil!)
        c_center = p_center + tx_vec * (-0.0030) + up_vec * 0.0042 + fwd_vec * 0.0034
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0030, 0.0030, 0.0019),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(pitch, yaw, 0.0),
        )

        # Warm chestnut-shaded upper eyelid hood (never a heavy black smudge!)
        lid_outer: list[list[Point]] = []
        lid_inner: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                outward = u * x
                edge_y = 0.0146 + 0.0016 * outward - 0.0056 * (u * u)
                top_y = 0.0262 - 0.0060 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0276 * (1.0 - 0.14 * row_t)
                dome_r2 = (lx / 0.0292) ** 2 + (ly / 0.0282) ** 2
                lz_surf = 0.0146 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0028)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0020)))
            lid_outer.append(ro)
            lid_inner.append(ri)
        add_solid_sheet(body, lid_outer, lid_inner, "coat-points", "head", smooth=True)

        # Crisp graceful winged ink lash line hugging the lid edge cleanly (no side-profile spike!)
        lash_pts = [
            tuple(eye_c + tx_vec * (x * -0.022) + up_vec * 0.0086 + fwd_vec * 0.0108),
            tuple(eye_c + tx_vec * (x * 0.000) + up_vec * 0.0150 + fwd_vec * 0.0152),
            tuple(eye_c + tx_vec * (x * 0.022) + up_vec * 0.0124 + fwd_vec * 0.0106),
            tuple(eye_c + tx_vec * (x * 0.029) + up_vec * 0.0154 + fwd_vec * 0.0052),
        ]
        add_curved_tube(
            body,
            lash_pts,
            [0.0018, 0.0028, 0.0033, 0.0014],
            "eyelids",
            "head",
            sides=4,
            up_hint=(0.0, 1.0, 0.0),
        )

        # Warm, softly arched benevolent eyebrow (higher gentle center arch, soft outer taper)
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            by = 0.0360 + 0.0014 * inward - 0.0098 * (u * u)
            bx = u * 0.0250
            bz = 0.0138 * math.sqrt(max(0.15, 1.0 - 0.50 * u * u)) + 0.0032
            brow_pts.append(tuple(eye_c + tx_vec * bx + up_vec * by + fwd_vec * bz))
            brow_rads.append((0.0026 * (1.0 - 0.30 * u * u), 0.0032 * (1.0 - 0.30 * u * u)))
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=4)


def ear(body: Body, side: str, x: int) -> None:
    """Alert upright cupped tulip-curved mare ears reaching HEIGHT = 1.80 m, with warm dusty-clay
    inner hollow and deeper chestnut ear-tip points."""
    base, tip = (Vector(mirror(p, x)) for p in BIPED.ears)
    bone = f"ear_{side}"

    rows_t = [0.0, 0.26, 0.58, 0.84, 1.0]
    half_widths = [0.024, 0.031, 0.028, 0.016, 0.0024]
    cup_depths = [0.011, 0.018, 0.017, 0.010, 0.0016]
    thicks = [0.013, 0.011, 0.0095, 0.0060, 0.0022]

    axis = tip - base
    e_len = axis.length
    up_e = axis.normalized()
    face_ang = math.radians(x * 22.0)
    fwd_e = Vector((math.sin(face_ang), 0.0, math.cos(face_ang)))
    fwd_e = (fwd_e - up_e * fwd_e.dot(up_e)).normalized()
    lat_e = up_e.cross(fwd_e).normalized()

    outer_grid: list[list[Point]] = []
    inner_grid: list[list[Point]] = []
    u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
    for t, hw, cup, th in zip(rows_t, half_widths, cup_depths, thicks, strict=True):
        tulip = -x * 0.009 * math.sin(t * math.pi)
        p_mid = base + up_e * (t * e_len) + Vector((tulip, 0.0, 0.0))
        ro, ri = [], []
        for u in u_vals:
            cup_curve = cup * (1.0 - u * u)
            p_inner = p_mid + lat_e * (u * hw) - fwd_e * (cup_curve * 0.65)
            p_outer = p_mid + lat_e * (u * hw) - fwd_e * (cup_curve * 0.65 + th * (1.0 - 0.35 * u * u))
            ro.append(tuple(p_outer))
            ri.append(tuple(p_inner))
        outer_grid.append(ro)
        inner_grid.append(ri)

    add_solid_sheet(
        body,
        outer_grid,
        inner_grid,
        "coat",
        bone,
        smooth=True,
        row_parts={3: "coat-points"},
        inner_part="inner-ear",
    )


def mane(body: Body) -> None:
    """Signature lush, long, sculpted 3-tone golden mane:
    - Regal swept royal forelock lifting cleanly between her ears & hugging her right temple
      (ZERO crease, ZERO ear clip, ZERO back-view bump, BOTH eyes 100% open & readable!),
    - Sinuous layered back mane flowing seamlessly from poll across her arched neck & upper back
      in alternating Sign Gold, Window Glow, and Lamp Amber waves,
    - Dramatic interwoven 5-lock S-curved golden waterfall cascading over her right shoulder
      down to waist height with vivid graphic 3-tone ribbon separation from EVERY angle."""
    mane_skin = blend(
        (0.0, "chest"),
        (1.34, "neck"),
        (1.50, "head"),
        soft=0.055,
    )

    # 1. Regal Swept Royal Forelock (flowing smoothly from poll between ears -> tight around
    #    right temple -> tucking seamlessly into right-shoulder waterfall -> ZERO dangling tab!)
    add_hair_ribbon(
        body,
        [
            (0.012, 1.696, -0.016),
            (0.002, 1.716, 0.026),
            (-0.022, 1.718, 0.066),
            (-0.060, 1.696, 0.080),
            (-0.084, 1.638, 0.048),
            (-0.088, 1.555, 0.004),
        ],
        widths=[0.025, 0.031, 0.034, 0.031, 0.024, 0.014],
        thicknesses=[0.015, 0.019, 0.020, 0.018, 0.014, 0.008],
        normal_dir=(-0.34, 0.58, 0.74),
        part="mane",
        skin="head",
        sides=6,
        root_taper=False,
        tip_extend=0.014,
    )
    # Sunlit Window Glow companion wave lifted cleanly proud of the forehead (zero brow clip!)
    add_hair_ribbon(
        body,
        [
            (0.006, 1.690, 0.030),
            (-0.030, 1.704, 0.080),
            (-0.074, 1.672, 0.074),
            (-0.090, 1.596, 0.032),
        ],
        widths=[0.014, 0.022, 0.019, 0.010],
        thicknesses=[0.009, 0.013, 0.011, 0.006],
        normal_dir=(-0.44, 0.42, 0.79),
        part="mane-mid",
        skin="head",
        sides=6,
        tip_extend=0.012,
    )

    # 2. Sinuous Layered Back Mane hugging poll & arched equine neck (4 interwoven locks)
    # Main sinuous center-right back wave sweeping gracefully down her upper back
    add_hair_ribbon(
        body,
        [
            (0.000, 1.696, -0.010),
            (-0.004, 1.652, -0.068),
            (-0.014, 1.548, -0.096),
            (-0.030, 1.425, -0.120),
            (-0.042, 1.295, -0.138),
            (-0.020, 1.168, -0.144),
            (0.004, 1.064, -0.128),
        ],
        widths=[0.042, 0.058, 0.064, 0.066, 0.058, 0.040, 0.016],
        thicknesses=[0.023, 0.031, 0.034, 0.034, 0.029, 0.020, 0.008],
        normal_dir=(0.0, 0.22, -0.97),
        part="mane",
        skin=mane_skin,
        sides=6,
        root_taper=False,
        tip_extend=0.024,
    )
    # Left-side sunlit nape wave rooted cleanly BEHIND left ear & curving across left back
    add_hair_ribbon(
        body,
        [
            (0.034, 1.662, -0.036),
            (0.058, 1.580, -0.064),
            (0.066, 1.468, -0.092),
            (0.058, 1.350, -0.116),
            (0.038, 1.235, -0.132),
            (0.022, 1.142, -0.126),
        ],
        widths=[0.026, 0.042, 0.048, 0.044, 0.030, 0.014],
        thicknesses=[0.015, 0.023, 0.025, 0.022, 0.015, 0.007],
        normal_dir=(0.56, 0.14, -0.82),
        part="mane-mid",
        skin=mane_skin,
        sides=6,
        root_taper=False,
        tip_extend=0.020,
    )
    # Deep amber far-left framing wave peeking softly along her left neck contour
    add_hair_ribbon(
        body,
        [
            (0.050, 1.626, -0.040),
            (0.072, 1.535, -0.064),
            (0.074, 1.422, -0.088),
            (0.060, 1.312, -0.110),
            (0.048, 1.225, -0.120),
        ],
        widths=[0.020, 0.030, 0.034, 0.028, 0.013],
        thicknesses=[0.012, 0.018, 0.019, 0.015, 0.007],
        normal_dir=(0.78, 0.10, -0.62),
        part="mane-lock",
        skin=mane_skin,
        sides=5,
        root_taper=False,
        tip_extend=0.018,
    )
    # Right-back amber cascade bridging back crest smoothly into right-shoulder waterfall
    add_hair_ribbon(
        body,
        [
            (-0.040, 1.652, -0.040),
            (-0.072, 1.540, -0.076),
            (-0.094, 1.415, -0.102),
            (-0.098, 1.288, -0.122),
            (-0.078, 1.168, -0.132),
            (-0.054, 1.078, -0.120),
        ],
        widths=[0.028, 0.044, 0.048, 0.044, 0.030, 0.014],
        thicknesses=[0.015, 0.022, 0.024, 0.021, 0.014, 0.007],
        normal_dir=(-0.54, 0.14, -0.83),
        part="mane-lock",
        skin=mane_skin,
        sides=6,
        root_taper=False,
        tip_extend=0.020,
    )

    # 3. Signature Long Right-Shoulder Golden Waterfall: 5 interwoven sinuous S-wave locks
    #    horizontally & depth-staggered across Sign Gold, Window Glow, and Lamp Amber so rich
    #    storybook hair-wave ribbons read vividly from front, 3/4, side, AND room camera!
    # Lock A: Main luminous Sign Gold S-wave sweeping gracefully over shoulder & curling inward
    add_hair_ribbon(
        body,
        [
            (-0.042, 1.648, -0.014),
            (-0.082, 1.535, -0.006),
            (-0.118, 1.412, 0.038),
            (-0.148, 1.290, 0.098),
            (-0.142, 1.168, 0.142),
            (-0.108, 1.048, 0.154),
            (-0.094, 0.946, 0.138),
            (-0.118, 0.878, 0.116),
        ],
        widths=[0.026, 0.036, 0.041, 0.043, 0.040, 0.033, 0.022, 0.010],
        thicknesses=[0.016, 0.022, 0.025, 0.026, 0.023, 0.018, 0.012, 0.006],
        normal_dir=(-0.44, 0.12, 0.89),
        part="mane",
        skin=mane_skin,
        sides=6,
        tip_extend=0.022,
    )
    # Lock B: Sunlit Window Glow outer S-ribbon peaking visibly along outer shoulder wave!
    add_hair_ribbon(
        body,
        [
            (-0.056, 1.622, -0.034),
            (-0.106, 1.500, -0.020),
            (-0.154, 1.372, 0.026),
            (-0.180, 1.248, 0.082),
            (-0.172, 1.126, 0.124),
            (-0.146, 1.014, 0.128),
            (-0.130, 0.924, 0.108),
        ],
        widths=[0.024, 0.034, 0.038, 0.040, 0.035, 0.026, 0.012],
        thicknesses=[0.014, 0.020, 0.022, 0.022, 0.018, 0.014, 0.006],
        normal_dir=(-0.78, 0.08, 0.62),
        part="mane-mid",
        skin=mane_skin,
        sides=6,
        tip_extend=0.020,
    )
    # Lock C: Inner warm Window Glow ribbon curling visibly down the inner collarbone/chest edge
    #         (creates crisp 2-tone gold stripe contrast beside Lock A, clear of the medal!)
    add_hair_ribbon(
        body,
        [
            (-0.036, 1.572, 0.012),
            (-0.064, 1.454, 0.056),
            (-0.084, 1.338, 0.106),
            (-0.098, 1.224, 0.150),
            (-0.082, 1.116, 0.158),
            (-0.072, 1.032, 0.142),
        ],
        widths=[0.016, 0.024, 0.027, 0.026, 0.020, 0.009],
        thicknesses=[0.010, 0.014, 0.016, 0.015, 0.011, 0.005],
        normal_dir=(-0.20, 0.14, 0.97),
        part="mane-mid",
        skin=mane_skin,
        sides=6,
        tip_extend=0.016,
    )
    # Lock D: Deep Lamp Amber under-cascade sculpting rich shadow contour along right shoulder/arm
    add_hair_ribbon(
        body,
        [
            (-0.060, 1.592, -0.054),
            (-0.112, 1.465, -0.042),
            (-0.152, 1.335, 0.000),
            (-0.174, 1.212, 0.048),
            (-0.168, 1.092, 0.088),
            (-0.148, 0.986, 0.094),
            (-0.136, 0.908, 0.080),
        ],
        widths=[0.022, 0.032, 0.038, 0.038, 0.032, 0.023, 0.011],
        thicknesses=[0.013, 0.018, 0.020, 0.020, 0.017, 0.012, 0.006],
        normal_dir=(-0.92, 0.05, 0.38),
        part="mane-lock",
        skin=mane_skin,
        sides=6,
        tip_extend=0.018,
    )
    # Lock E: Rich Lamp Amber nested accent curl weaving cleanly along the lower-front S-trough
    #         (gives cohesive tapered wave rhythm rather than a forked spike!)
    add_hair_ribbon(
        body,
        [
            (-0.114, 1.268, 0.128),
            (-0.126, 1.152, 0.154),
            (-0.116, 1.044, 0.156),
            (-0.116, 0.946, 0.134),
            (-0.130, 0.888, 0.112),
        ],
        widths=[0.016, 0.022, 0.022, 0.016, 0.007],
        thicknesses=[0.009, 0.012, 0.012, 0.009, 0.004],
        normal_dir=(-0.55, 0.08, 0.83),
        part="mane-lock",
        skin=mane_skin,
        sides=5,
        tip_extend=0.016,
    )


def sash_and_medal(body: Body) -> None:
    """Tailored 3D ceremonial red sash of office with woven Sign Gold borders wrapping cleanly
    from her right shoulder diagonally down to her left hip (front and back), crowned by a
    prominent centered Mayoral Medallion of Office and a front-left pleated hip rosette with
    draped gold-fringed tails completely clear of her left arm, thighs, and back silhouette."""
    n_steps = 22
    col_fracs = (-1.0, -0.72, 0.0, 0.72, 1.0)
    sash_half_y = 0.045
    sash_lift = 0.0095
    sash_thick = 0.0075

    outer_grid: list[list[Point]] = []
    inner_grid: list[list[Point]] = []

    for i in range(n_steps):
        u = i / n_steps
        theta = -0.5 * math.pi + 2.0 * math.pi * u
        y_center = sash_center_y(theta)

        th_shifted = theta + math.radians(12.0)
        c_th = math.cos(th_shifted)
        w_loc, fz_loc, bz_loc = sample_torso_profile(y_center)
        r_loc = 0.5 * (w_loc + 0.5 * (fz_loc - bz_loc))
        dy_ds = (-0.198 * c_th) / max(0.08, r_loc)
        inv_len = 1.0 / math.hypot(dy_ds, 1.0)
        n_ang = (-dy_ds * inv_len) / max(0.08, r_loc)
        n_y = 1.0 * inv_len

        ro, ri = [], []
        for frac in col_fracs:
            dy = frac * sash_half_y * n_y
            dang = frac * sash_half_y * n_ang
            crown = 0.0024 * (1.0 - frac * frac)
            ro.append(torso_surface_point(y_center + dy, theta + dang, sash_lift + crown))
            ri.append(torso_surface_point(y_center + dy, theta + dang, sash_lift - sash_thick))
        outer_grid.append(ro)
        inner_grid.append(ri)

    sash_skin = blend(
        (0.0, "hips"),
        (BIPED.spine[1][1], "spine"),
        (BIPED.spine[2][1], "chest"),
        (BIPED.spine[3][1] + 0.02, "neck"),
        soft=0.055,
    )
    add_solid_sheet(
        body,
        outer_grid,
        inner_grid,
        "sash",
        sash_skin,
        smooth=True,
        close_v=True,
        col_parts={0: "sash-trim", 3: "sash-trim"},
    )

    # 2. Prominent sculpted Mayoral Medallion centered cleanly on upper chest (clear of mane!)
    m_theta = 0.02
    m_y = sash_center_y(m_theta)
    m_center = Vector(torso_surface_point(m_y, m_theta, sash_lift + 0.004))
    m_fwd = torso_surface_normal(m_y, m_theta)
    m_fwd = (m_fwd + Vector((0.0, -0.04, 0.0))).normalized()
    m_right = Vector((0.0, 1.0, 0.0)).cross(m_fwd).normalized()
    m_up = m_fwd.cross(m_right).normalized()

    def medal_ring(radius: float, z_off: float, sides: int = 12) -> list[Point]:
        return [
            tuple(
                m_center
                + m_right * (radius * math.cos(a))
                + m_up * (radius * math.sin(a))
                + m_fwd * z_off
            )
            for a in (2 * math.pi * k / sides for k in range(sides))
        ]

    # Outer beveled Sign Gold medallion body
    add_loft(
        body,
        [
            medal_ring(0.052, -0.003, 12),
            medal_ring(0.054, 0.005, 12),
            medal_ring(0.047, 0.011, 12),
        ],
        "medal",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_end=tuple(m_center + m_fwd * 0.012),
        smooth=False,
    )
    # Recessed Lamp Amber inner bevel ring framing the enamel
    add_loft(
        body,
        [
            medal_ring(0.042, 0.010, 12),
            medal_ring(0.040, 0.0135, 12),
        ],
        "medal-shade",
        TORSO_SKIN,
        cap_start=False,
        cap_end=True,
        pole_end=tuple(m_center + m_fwd * 0.014),
        smooth=False,
    )
    # Civic Dusk Blue enamel field matching her portrait canvas
    add_loft(
        body,
        [
            medal_ring(0.035, 0.012, 12),
            medal_ring(0.034, 0.0155, 12),
        ],
        "medal-enamel",
        TORSO_SKIN,
        cap_start=False,
        cap_end=True,
        pole_end=tuple(m_center + m_fwd * 0.016),
        smooth=False,
    )
    # Raised crisp 8-point golden Punland sunburst seal
    star_back: list[Point] = []
    star_front: list[Point] = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        r_s = 0.025 if k % 2 == 0 else 0.012
        star_back.append(
            tuple(m_center + m_right * (r_s * math.cos(a)) + m_up * (r_s * math.sin(a)) + m_fwd * 0.015)
        )
        star_front.append(
            tuple(
                m_center
                + m_right * (r_s * 0.78 * math.cos(a))
                + m_up * (r_s * 0.78 * math.sin(a))
                + m_fwd * 0.0205
            )
        )
    add_loft(
        body,
        [star_back, star_front],
        "medal",
        TORSO_SKIN,
        cap_start=False,
        cap_end=True,
        pole_end=tuple(m_center + m_fwd * 0.023),
        smooth=False,
    )
    # Sculpted top bar clasp pinning the medallion cleanly to the sash
    clasp_c = m_center + m_up * 0.055 + m_fwd * 0.006
    add_ellipsoid(
        body,
        tuple(clasp_c),
        (0.024, 0.008, 0.008),
        "medal-shade",
        TORSO_SKIN,
        u_segs=6,
        v_segs=3,
        smooth=False,
    )

    # 3. Pleated Front-Left Hip Rosette & Draped Fringed Tails nestled cleanly at 41 deg
    #    (forward of her left arm, clear of her thigh during walk, tucked clean from behind!)
    ros_theta = math.radians(41.0)
    ros_y = sash_center_y(ros_theta)
    ros_c = Vector(torso_surface_point(ros_y, ros_theta, sash_lift + 0.008))
    ros_out = torso_surface_normal(ros_y, ros_theta)
    ros_fwd = Vector((0.0, 1.0, 0.0)).cross(ros_out).normalized()
    ros_up = ros_out.cross(ros_fwd).normalized()

    for k in range(6):
        a = 2 * math.pi * k / 6
        p_dir = ros_fwd * math.cos(a) + ros_up * math.sin(a)
        p_pos = ros_c + p_dir * 0.020 + ros_out * (0.004 + 0.002 * (k % 2))
        add_ellipsoid(
            body,
            tuple(p_pos),
            (0.010, 0.016, 0.016),
            "sash" if k % 2 == 0 else "sash-fold",
            "hips",
            u_segs=4,
            v_segs=3,
        )
    add_ellipsoid(
        body,
        tuple(ros_c + ros_out * 0.013),
        (0.011, 0.015, 0.015),
        "medal",
        "hips",
        u_segs=6,
        v_segs=4,
    )

    # Two tailored, gently diagonal-cut gold-fringed ribbon tails hugging front-left hip
    tail_specs = [
        (30.0, 0.168, 0.020, 0.014, "sash"),
        (43.0, 0.136, 0.015, -0.012, "sash-fold"),
    ]
    for ang_deg, t_len, flare, bias_cut, t_part in tail_specs:
        ang_c = math.radians(ang_deg)
        rows_o, rows_i = [], []
        n_vr = 5
        n_hu = 4
        for ir in range(n_vr):
            t = ir / (n_vr - 1)
            y_base = ros_y - 0.014 - t * t_len
            lift_r = sash_lift + 0.010 + flare * (t ** 0.85)
            sway_ang = ang_c + math.radians(2.8 * math.sin(t * math.pi))
            half_w_ang = math.radians(7.0 + 3.2 * t)
            ro, ri = [], []
            for iu in range(n_hu):
                u = -1.0 + 2.0 * iu / (n_hu - 1)
                a_u = sway_ang + u * half_w_ang
                y_r = y_base + bias_cut * u * (t ** 1.4)
                wave = 0.0025 * t * math.cos(u * math.pi)
                p_ref = torso_surface_point(max(0.840, y_r), a_u, lift_r + wave)
                ro.append((p_ref[0], y_r, p_ref[2]))
                p_in = torso_surface_point(max(0.840, y_r), a_u, lift_r + wave - 0.005)
                ri.append((p_in[0], y_r, p_in[2]))
            rows_o.append(ro)
            rows_i.append(ri)
        add_solid_sheet(
            body,
            rows_o,
            rows_i,
            t_part,
            "hips",
            smooth=True,
            row_parts={n_vr - 2: "sash-trim"},
        )

    # Ceremonial Mayoral Chain of Office draped gracefully over her collarbone & shoulders:
    # continuous golden collar cord studded with alternating sculpted gold links & civic enamel clasp.
    chain_skin = blend((0.0, "chest"), (1.33, "neck"), soft=0.04)
    n_links = 18
    chain_pts: list[Point] = []
    for i in range(n_links):
        ang = math.radians(-115.0 + 230.0 * i / (n_links - 1))
        front_k = max(0.0, math.cos(ang))
        y_l = 1.326 - 0.088 * (front_k ** 1.25)
        lift = 0.012 + 0.004 * front_k
        lp = torso_surface_point(y_l, ang, lift)
        chain_pts.append(lp)
        part_l = "medal" if i % 2 == 0 else "medal-shade"
        add_ellipsoid(
            body,
            lp,
            (0.0115, 0.0090, 0.0072),
            part_l,
            chain_skin,
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, math.degrees(ang), 0.0),
        )
    add_curved_tube(
        body,
        chain_pts,
        [0.0046] * len(chain_pts),
        "medal-shade",
        chain_skin,
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )
    # Civic gold & enamel pendant medallion suspended cleanly at the front dip of the chain
    pend_c = Vector(torso_surface_point(1.224, 0.0, 0.019))
    add_ellipsoid(body, tuple(pend_c), (0.022, 0.024, 0.0075), "medal", "chest", u_segs=10, v_segs=4)
    add_ellipsoid(body, tuple(pend_c + Vector((0.0, 0.0, 0.0055))), (0.014, 0.016, 0.0040), "medal-enamel", "chest", u_segs=8, v_segs=3)
    add_ellipsoid(body, tuple(pend_c + Vector((0.0, 0.0, 0.0082))), (0.006, 0.006, 0.0028), "medal", "chest", u_segs=6, v_segs=3)


def arm(body: Body, side: str, x: int) -> None:
    """Graceful sculpted equine arm flowing organically out of the sloped shoulder mantle
    (convex continuous shoulder-to-deltoid arc -> ZERO sharp shoulder shelf or corner!)
    down a slender tapered forearm into a sleek dark sculpted hoof-hand."""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    arm_skin = blend(
        (0.0, h_bone),
        (wrist.y - 0.01, f_bone),
        (elbow.y, u_bone),
        (shoulder.y + 0.012, "chest"),
        soft=0.055,
    )

    # Continuous convex shoulder-to-wrist contour seamlessly nested inside the trapezius slope
    arm_stations = [
        # (center_point, rx, rz)
        (Vector((0.090 * x, 1.300, -0.005)), 0.022, 0.030),
        (Vector((0.122 * x, 1.278, -0.006)), 0.041, 0.047),
        (Vector((0.145 * x, 1.248, -0.007)), 0.048, 0.052),
        (Vector((0.163 * x, 1.202, -0.010)), 0.046, 0.049),
        (shoulder.lerp(elbow, 0.48) + Vector((0.003 * x, 0.0, -0.002)), 0.041, 0.043),
        (shoulder.lerp(elbow, 0.80), 0.037, 0.039),
        (elbow, 0.035, 0.037),
        (elbow.lerp(wrist, 0.45), 0.031, 0.034),
        (elbow.lerp(wrist, 0.82), 0.026, 0.029),
        (wrist + Vector((0.0, 0.004, 0.0)), 0.027, 0.030),
    ]
    segs = 8
    arm_rings: list[list[Point]] = []
    for c_pt, rx, rz in arm_stations:
        arm_rings.append([
            (c_pt.x + rx * math.sin(a), c_pt.y, c_pt.z + rz * math.cos(a))
            for a in (2 * math.pi * i / segs for i in range(segs))
        ])

    add_loft(
        body,
        arm_rings,
        "coat",
        arm_skin,
        cap_start=True,
        cap_end=True,
        pole_start=(0.086 * x, 1.314, -0.005),
        pole_end=tuple(wrist + Vector((0.0, -0.004, 0.0))),
        smooth=True,
        ring_parts={8: "coat-points"},
    )

    # Delicate rear wrist fetlock tuft
    tuft_base = wrist + Vector((0.0, 0.010, -0.020))
    tuft_tip = wrist + Vector((0.0, -0.018, -0.034))
    add_hair_ribbon(
        body,
        [tuple(tuft_base), tuple(tuft_base.lerp(tuft_tip, 0.55)), tuple(tuft_tip)],
        widths=[0.011, 0.010, 0.004],
        thicknesses=[0.006, 0.005, 0.003],
        normal_dir=(0.0, 0.2, -1.0),
        part="coat-points",
        skin=f_bone,
        sides=4,
        tip_extend=0.006,
    )

    # Sculpted angled equine hand-hoof: crisp slate coronet collar, gracefully sloped front
    # hoof wall tapering gently inward at the heel, and rounded faceted hoof tip (never a flat can!)
    wx, wy, wz = wrist
    h_levels = [
        # (dy, rx, fz, bz)
        (0.008, 0.026, 0.029, -0.028),   # coronet top (hoof-band)
        (-0.004, 0.028, 0.032, -0.029),  # coronet rim
        (-0.032, 0.030, 0.040, -0.027),  # sloped front hoof wall
        (-0.064, 0.031, 0.046, -0.024),  # flared hoof edge
        (-0.078, 0.025, 0.041, -0.020),  # bevelled sole rim
    ]
    h_segs = 10
    hh_rings: list[list[Point]] = []
    for dy, rx, fz, bz in h_levels:
        cz = wz + 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        ring_pts: list[Point] = []
        for i in range(h_segs):
            a = 2 * math.pi * i / h_segs
            s, c = math.sin(a), math.cos(a)
            heel_flat = 0.86 if c < -0.4 else 1.0
            ring_pts.append((wx + rx * s, wy + dy, cz + rz * c * heel_flat))
        hh_rings.append(ring_pts)
    add_loft(
        body,
        hh_rings,
        "hooves",
        h_bone,
        cap_start=True,
        cap_end=True,
        pole_start=(wx, wy + 0.011, wz),
        pole_end=(wx, wy - 0.081, wz + 0.010),
        smooth=True,
        ring_parts={0: "hoof-band"},
        cap_start_part="hoof-band",
    )


def leg(body: Body, side: str, x: int) -> None:
    """Long, graceful, athletic thoroughbred mare leg: full sculpted haunch & hamstring flowing
    seamlessly from the rounded croup (eliminating BOTH the front clothespin gap AND side
    croup undercut!), feminine thigh taper, shapely gaskin/calf sweep into a sleek taut cannon
    bone, delicate fetlock swell with rear tuft, and refined dark sculpted hoof at y = 0.000."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    leg_skin = blend(
        (0.0, foot_b),
        (ankle.y + 0.005, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.01, "hips"),
        soft=0.055,
    )

    # Sculpted S-curved thoroughbred leg profile with full continuous croup-to-hamstring flow
    leg_spine = [
        tuple(hip + Vector((-0.020 * x, 0.048, -0.014))),                # deep seamless haunch root
        tuple(hip + Vector((-0.008 * x, -0.018, -0.012))),               # full sculpted upper thigh
        tuple(hip.lerp(knee, 0.34) + Vector((-0.002 * x, 0.0, 0.002))),  # athletic thigh & hamstring
        tuple(hip.lerp(knee, 0.72) + Vector((0.0, 0.0, 0.008))),         # sleek tapered lower thigh
        tuple(knee),                                                     # refined equine knee
        tuple(knee.lerp(ankle, 0.28) + Vector((0.0, 0.0, -0.014))),      # shapely gaskin / calf sweep
        tuple(knee.lerp(ankle, 0.68) + Vector((0.0, 0.0, -0.011))),      # sleek taut cannon bone
        tuple(ankle + Vector((0.0, 0.032, -0.004))),                     # delicate fetlock swell
        tuple(ankle + Vector((0.0, -0.006, 0.010))),                     # forward-angled pastern
    ]
    # (z-depth_r, x-width_r)
    leg_radii = [
        (0.098, 0.084),  # full haunch closing croup & pelvis seamlessly
        (0.090, 0.075),  # full upper thigh & rounded hamstring
        (0.074, 0.056),  # shapely athletic mid-thigh
        (0.052, 0.042),  # graceful lower-thigh taper
        (0.044, 0.038),  # refined knee
        (0.046, 0.039),  # shapely gaskin curve
        (0.031, 0.029),  # slender taut equine cannon bone
        (0.036, 0.033),  # sculpted fetlock joint
        (0.034, 0.032),  # pastern entering coronet band
    ]
    add_curved_tube(
        body,
        leg_spine,
        leg_radii,
        "coat",
        leg_skin,
        sides=8,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
        ring_parts={7: "coat-points"},
    )

    # Delicate sculpted equine fetlock hair tuft at the back of the ankle
    ft_base = ankle + Vector((0.0, 0.030, -0.027))
    ft_tip = ankle + Vector((0.0, -0.014, -0.052))
    add_hair_ribbon(
        body,
        [tuple(ft_base), tuple(ft_base.lerp(ft_tip, 0.55)), tuple(ft_tip)],
        widths=[0.015, 0.014, 0.005],
        thicknesses=[0.008, 0.007, 0.003],
        normal_dir=(0.0, 0.25, -0.96),
        part="coat-points",
        skin=shin_b,
        sides=4,
        tip_extend=0.008,
    )

    # Sculpted grounded horse hoof: flat flush sole at y = 0.000, sloped thoroughbred toe wall,
    # crisp straight heel wall, and subtle dark-slate coronet collar
    hx = ankle.x
    hz = ankle.z + 0.016
    hoof_levels = [
        (0.000, 0.046, 0.088, -0.042),
        (0.014, 0.047, 0.086, -0.042),
        (0.056, 0.040, 0.064, -0.039),
        (0.082, 0.036, 0.048, -0.035),
        (0.095, 0.035, 0.042, -0.034),
    ]
    h_segs = 10
    h_rings: list[list[Point]] = []
    for y, rx, fz, bz in hoof_levels:
        cz = hz + 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        pts: list[Point] = []
        for i in range(h_segs):
            a = 2 * math.pi * i / h_segs
            s, c = math.sin(a), math.cos(a)
            heel_flat = 0.88 if c < -0.5 else 1.0
            pts.append((hx + rx * s, y, cz + rz * c * heel_flat))
        h_rings.append(pts)

    add_loft(
        body,
        h_rings,
        "hooves",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_start=(hx, 0.000, hz + 0.016),
        pole_end=(hx, 0.099, hz + 0.004),
        smooth=True,
        ring_parts={3: "hoof-band"},
        cap_end_part="hoof-band",
    )


def tail(body: Body) -> None:
    """Proud, high-set, S-curved silky golden horse tail: sculpted chestnut dock flowing
    into 6 layered, fanned golden locks with natural wave movement and delicate curled tips."""
    t0, t1, t2, t3 = (Vector(p) for p in TAIL)
    tail_skin = blend(
        (0.0, "tail_3"),
        (t2.y, "tail_2"),
        (t1.y, "tail_1"),
        (t0.y + 0.01, "hips"),
        axis=1,
        soft=0.065,
    )

    # Smooth arched chestnut tail dock emerging cleanly from rounded croup
    add_curved_tube(
        body,
        [
            (0.0, 0.865, -0.088),
            (0.0, 0.870, -0.138),
            (0.0, 0.850, -0.188),
            (0.0, 0.806, -0.230),
        ],
        [0.038, 0.033, 0.027, 0.021],
        "coat",
        blend((0.0, "tail_1"), (t0.y + 0.01, "hips"), axis=1, soft=0.04),
        sides=6,
        smooth=True,
    )

    # Graceful equine double-arch S-curve (proud high lift -> lush billowing mid-plume -> soft
    # trailing forward-and-downward curl visible cleanly in side, 3/4, and back turnarounds!)
    center_curve = [
        Vector((0.0, 0.870, -0.124)),
        Vector((0.0, 0.868, -0.192)),
        Vector((0.0, 0.818, -0.260)),
        Vector((0.0, 0.722, -0.308)),
        Vector((0.0, 0.606, -0.324)),
        Vector((0.0, 0.496, -0.312)),
        Vector((0.0, 0.408, -0.280)),
    ]

    # 6 interwoven locks with staggered lengths & lively 3-tone S-wave separation
    strands = [
        # (xm_mid, xt_tip, y_off, z_off, w_scale, drop_extra, part)
        (-0.004, -0.012, 0.018, -0.015, 1.15, 0.042, "mane"),
        (-0.036, -0.030, 0.008, -0.005, 0.90, 0.014, "mane-mid"),
        (0.036, 0.028, 0.008, -0.005, 0.90, 0.008, "mane-mid"),
        (-0.024, -0.018, -0.010, 0.014, 0.82, -0.012, "mane-lock"),
        (0.024, 0.018, -0.010, 0.014, 0.82, -0.016, "mane-lock"),
        (0.012, 0.022, 0.002, -0.019, 0.70, 0.024, "mane"),
    ]
    n_c = len(center_curve)
    for xm, xt, yo, zo, ws, drop_ex, part in strands:
        pts: list[Point] = []
        for idx, base_p in enumerate(center_curve):
            u = idx / (n_c - 1)
            spread = math.sin(u * math.pi)
            sx = xm * spread + xt * (u ** 1.5)
            sy = yo * (1.0 - 0.5 * u) - drop_ex * (u ** 2.0)
            sz = zo * (0.4 + 0.6 * spread)
            pts.append(tuple(base_p + Vector((sx, sy, sz))))
        add_hair_ribbon(
            body,
            pts,
            widths=[0.020 * ws, 0.036 * ws, 0.048 * ws, 0.054 * ws, 0.046 * ws, 0.028 * ws, 0.011 * ws],
            thicknesses=[0.013 * ws, 0.020 * ws, 0.026 * ws, 0.028 * ws, 0.023 * ws, 0.014 * ws, 0.006 * ws],
            normal_dir=(xm * 3.5, 0.25, -0.95),
            part=part,
            skin=tail_skin,
            sides=5 if part == "mane-lock" else 6,
            tip_extend=0.026,
        )


def _attach_head_mesh(
    rig,
    name: str,
    origin: Point,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Turns `bm` (built in glTF coords relative to `origin`) into a mesh object parented to the
    `head` bone with its local origin at `origin` and identity world axes (so local +X = glTF +X,
    unit scale, positive determinant)."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = rig.object
    obj.parent_type = "BONE"
    obj.parent_bone = "head"
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(blender(origin))
    return obj


def _loft_bmesh(
    bm: bmesh.types.BMesh,
    rings: Sequence[Sequence[Point]],
    origin: Point,
    *,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    smooth: bool = True,
) -> None:
    """Lofts a closed smooth tube in `bm`, converting world glTF points to local coords at `origin`."""
    ox, oy, oz = origin

    def loc(p: Point) -> Vector:
        return blender((p[0] - ox, p[1] - oy, p[2] - oz))

    n = len(rings[0])
    v_rings = [[bm.verts.new(loc(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []

    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))

    c0 = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
    p0 = bm.verts.new(loc(c0))
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((p0, v_rings[0][j], v_rings[0][i])))

    cn = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
    pn = bm.verts.new(loc(cn))
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v_rings[-1][i], v_rings[-1][j], pn)))

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.smooth = smooth


#: Hinge origin for the mare's lower-lip `jaw` (swings open by +0.35 rad about local +X).
JAW_HINGE: Point = (0.0, 1.494, 0.206)


def build_jaw(rig, mat: bpy.types.Material) -> bpy.types.Object:
    """Sculpts the mare's lower-lip & chin `jaw` node in `muzzle` material. At rest (0 rad) it
    completes the exact velvety lower-muzzle silhouette seamlessly beneath the closed smile;
    rotated +0.35 rad about its local +X hinge it swings cleanly downward by ~3.6 cm at the lip."""
    # (z, y_center, half_width, y_top_off, y_bot_off)
    jaw_stations = [
        (0.198, 1.486, 0.038, 0.019, 0.016),  # rear root tucked inside bridge/throat
        (0.232, 1.482, 0.048, 0.021, 0.016),  # mid jaw matching station 6 lower muzzle
        (0.270, 1.471, 0.055, 0.019, 0.021),  # full rounded chin matching station 7 lower muzzle
        (0.295, 1.472, 0.041, 0.016, 0.014),  # sculpted soft lower lip front (seals cleanly when shut)
    ]
    segs = 12
    rings: list[list[Point]] = []
    for z, yc, rx, yt, yb in jaw_stations:
        pts: list[Point] = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            s, c = math.sin(ang), math.cos(ang)
            ry = yt if c >= 0.0 else yb
            pts.append((rx * s, yc + ry * c, z))
        rings.append(pts)

    bm = bmesh.new()
    _loft_bmesh(
        bm,
        rings,
        JAW_HINGE,
        pole_start=(0.0, 1.486, 0.190),
        pole_end=(0.0, 1.474, 0.308),
        smooth=True,
    )
    return _attach_head_mesh(rig, "jaw", JAW_HINGE, bm, mat)


def build_mouth_open(rig, mat: bpy.types.Material) -> bpy.types.Object:
    """Sculpts the mare's `face_mouth_open` dark oral cavity (`mouth-inside`), centred between the
    upper muzzle and dropped lower-lip `jaw`. Modelled at 1.0x ("ah") so at 1.6x (simultaneous
    with the jaw's +0.35 rad swing) it fills the front and side opening cleanly without poking
    past the cheeks or nose tip."""
    origin: Point = (0.0, 1.466, 0.272)
    # (z, y_center, half_width, y_top_off, y_bot_off) in world glTF coords at 1.0x
    cavity_stations = [
        (0.246, 1.474, 0.029, 0.013, 0.011),  # deep back corner inside muzzle
        (0.268, 1.468, 0.033, 0.015, 0.015),  # wide mid oral cavity (seals cleanly to upper muzzle)
        (0.286, 1.466, 0.029, 0.014, 0.015),  # forward opening behind front lips
        (0.295, 1.466, 0.021, 0.011, 0.011),  # rounded front face (reaches z~0.309 at 1.6x)
    ]
    segs = 10
    rings: list[list[Point]] = []
    for z, yc, rx, yt, yb in cavity_stations:
        pts: list[Point] = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            s, c = math.sin(ang), math.cos(ang)
            ry = yt if c >= 0.0 else yb
            pts.append((rx * s, yc + ry * c, z))
        rings.append(pts)

    bm = bmesh.new()
    _loft_bmesh(
        bm,
        rings,
        origin,
        pole_start=(0.0, 1.473, 0.242),
        pole_end=(0.0, 1.465, 0.296),
        smooth=True,
    )
    return _attach_head_mesh(rig, "face_mouth_open", origin, bm, mat)


def _combine_side_by_side(left_path: str, right_path: str, out_path: str) -> None:
    """Stitches two equal-sized PNGs side by side into `out_path` using Blender + numpy."""
    import numpy as np

    img_l = bpy.data.images.load(left_path)
    img_r = bpy.data.images.load(right_path)
    w, h = img_l.size[0], img_l.size[1]
    arr_l = np.empty(w * h * 4, dtype=np.float32)
    arr_r = np.empty(w * h * 4, dtype=np.float32)
    img_l.pixels.foreach_get(arr_l)
    img_r.pixels.foreach_get(arr_r)
    arr_l = arr_l.reshape((h, w, 4))
    arr_r = arr_r.reshape((h, w, 4))
    combined = np.concatenate((arr_l, arr_r), axis=1).ravel()

    out_img = bpy.data.images.new("talk_combined", width=w * 2, height=h, alpha=True)
    out_img.pixels.foreach_set(combined)
    out_img.filepath_raw = out_path
    out_img.file_format = "PNG"
    out_img.save()

    for im in (img_l, img_r, out_img):
        bpy.data.images.remove(im)
    for tmp in (left_path, right_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def talk_preview(
    rig,
    mouth_open: bpy.types.Object,
    jaw: bpy.types.Object,
    folder: str,
) -> None:
    """Renders `talk.png`: face close-up twice side by side, mouth shut (hidden, jaw at rest)
    vs mouth open (shown at 1.6x, jaw rotated +0.35 rad about local +X)."""
    from lib.preview import SIZE, camera, render

    rig.play(bpy.data.actions["idle"], 0)
    rig.object.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Slight 3/4-front and slightly above (matching cam_main & conversation close-ups on her long muzzle)
    look_at = blender((0.0, 1.54, 0.16))
    look_from = look_at + blender((0.85, 0.34, 2.2))
    cam = camera("talk_face", look_from, look_at, ortho=0.46)

    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")

    jaw_rest = jaw.matrix_world.copy()
    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    render(shut_path, cam, SIZE, SIZE)

    mouth_open.hide_render = False
    mouth_open.scale = (1.6, 1.6, 1.6)
    jaw.matrix_world = jaw_rest @ Matrix.Rotation(0.35, 4, "X")
    bpy.context.view_layer.update()
    render(open_path, cam, SIZE, SIZE)

    jaw.matrix_world = jaw_rest
    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()
    _combine_side_by_side(shut_path, open_path, os.path.join(folder, "talk.png"))


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("mayor", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("mayor-body", rig.object)
    jaw = build_jaw(rig, materials["muzzle"])
    mouth_open = build_mouth_open(rig, materials["mouth-inside"])
    anchors(rig, BIPED)
    style = Style(stride=0.85, knee=0.8, head=(-5, 0, 0))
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
            room="mayors-office",
            clips=("idle", "talk", "walk"),
            entity="mayor",
        )
        talk_preview(rig, mouth_open, jaw, os.path.abspath(args.previews))


main()
