"""The Song Master: a wise old rat who gives everyone the same songwriting lesson. Old and stooped,
in a lilac cardigan buttoned down the front, with big round ears, a long pointed snout with white
whiskers and bushy white brows over eyes narrowed in thought, and a long bare tail. He holds a
conductor's baton. The flat's reference art (docs/design/rooms/flat.svg, `#song-master`) is the
reference: grey fur, pink ears, nose and tail tip, the cardigan widest at the hem, the head carried
low and forward. About 1.2 m to the top of the ears.

    blender -b --factory-startup --python art/blender/song-master.py -- \\
        --out frontend/public/models/characters/song-master.glb \\
        [--previews docs/screenshots/blender/song-master]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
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

# Palette from docs/design/STYLE.md, frontend/src/presentation/theme.ts, and flat.svg.
COLOURS = {
    "fur": "#8E879C",             # STYLE.md depth ramp / flat.svg: cool grey-lilac rat fur
    "fur-light": "#A9A6B2",       # STYLE.md Muted text: soft frosted elder muzzle & cheek tint
    "eyelids": "#6E6A82",         # STYLE.md depth ramp: darker fur tone for thoughtful eyelids
    "ears": "#C98A6C",            # STYLE.md Horizon clay / flat.svg: dusty pink rat ears
    "inner-ear": "#A86E54",       # flat.svg: deeper rose-terracotta ear bowl
    "nose": "#C98A6C",            # STYLE.md Horizon clay: warm dusty-pink rat nose
    "paws": "#C98A6C",            # STYLE.md Horizon clay: bare pink paws & feet
    "tail": "#C98A6C",            # STYLE.md Horizon clay: bare pink rat tail
    "claws": "#5E5A62",           # STYLE.md Pavement: subtle grey-taupe toe nails
    "eyes": "#F4EFE6",            # warm off-white sclera (matching protagonist & bartender)
    "pupils": "#16161A",          # face.ts: deep ink pupils ONLY
    "ink": "#16161A",             # deep ink nostrils & sheet-music notes (unaffected by blink)
    "mouth": "#16161A",           # face.ts: quiet elder smile
    "mouth-inside": "#141218",    # STYLE.md Cast shadow ink: dark open-mouth interior
    "brows": "#E8E4DC",           # face.ts: bushy white elder brows
    "eye-shine": "#FFE3A0",       # STYLE.md String-light bulb: warm upper-left catchlight
    "whiskers": "#E8E4DC",        # STYLE.md UI text: silky white whiskers
    "cardigan": "#8A7FA8",        # STYLE.md Poster violet / flat.svg: cozy lilac cardigan
    "cardigan-band": "#6E6478",   # STYLE.md Haze violet: shawl collar, cuffs, hem, placket, patches
    "cardigan-deep": "#4A4A5E",   # STYLE.md Skyline: pocket welt accent
    "shirt": "#D9CDB4",           # STYLE.md Flyer paper: warm cream collared shirt & lyric sheet
    "buttons": "#E3C58A",         # STYLE.md Sign gold: chunky cardigan buttons & baton ferrule
    "brass": "#C99A54",           # STYLE.md Lamp amber: gleaming pocket tuning fork & button dimples
    "baton": "#E8E4DC",           # STYLE.md UI text: tapered ivory conductor's baton shaft
    "baton-grip": "#4A3A30",      # flat.py wood: sculpted walnut/cork baton grip
}

#: Metres, to the top of the ears; the registry's `height` for character/song-master.
HEIGHT = 1.2

#: The tail's joints, emerging cleanly from beneath the curved cardigan back hem, sweeping smoothly
#: down across the floorboards to his left and curling gracefully upward at the tip.
TAIL = [
    (0.0, 0.365, -0.095),
    (0.044, 0.225, -0.210),
    (0.128, 0.068, -0.320),
    (0.248, 0.028, -0.422),
    (0.372, 0.046, -0.468),
    (0.456, 0.136, -0.452),
]

# Short stooped elder rat proportions: gentle forward spine lean, head carried low and forward,
# softly sloping knitted shoulders, clearly separated relaxed arms (zero pocket clip in walk!),
# bent knees, and cupped ears.
BIPED = Biped(
    spine=(
        (0.0, 0.395, -0.015),  # hips
        (0.0, 0.530, 0.002),   # spine
        (0.0, 0.670, 0.040),   # chest
        (0.0, 0.795, 0.088),   # neck
        (0.0, 0.872, 0.128),   # head
        (0.0, 1.074, 0.118),   # crown
    ),
    arm=(
        (0.140, 0.728, 0.048), # softly drooping raglan shoulder
        (0.192, 0.580, 0.056), # relaxed elbow (clean negative space from torso!)
        (0.200, 0.452, 0.098), # wrist (fully clear of left pocket & props in walk!)
        (0.200, 0.382, 0.116), # fingertip
    ),
    leg=(
        (0.068, 0.405, -0.006),# hip
        (0.068, 0.222, 0.040), # gently bent knee
        (0.068, 0.048, 0.002), # ankle
        (0.068, 0.010, 0.148), # toe tip
    ),
    back=(0.0, 0.65, -0.150),
    ears=((0.070, 1.032, 0.094), (0.126, HEIGHT, 0.086)),
    tail=tuple(TAIL),
    hand=(0.200, 0.414, 0.110),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)

# Cozy stooped elder bell-line cardigan profile: (y, half_width, front_z, back_z)
# Widest & softly flared at the bottom ribbed hem (per flat.svg), trim mid-chest for crisp sleeve
# separation, silky-smooth continuous C2 rounded elder upper-back stoop (zero polygonal back kink!),
# and clean neckline sitting below the cream shirt collar so zero lilac ever peeks at his throat.
CARDIGAN_PROFILE = [
    (0.352, 0.175, 0.135, -0.143),  # tucked rounded lower lip of ribbed hem
    (0.362, 0.184, 0.144, -0.152),  # widest flared ribbed hem crest
    (0.398, 0.180, 0.148, -0.152),  # top of ribbed hem band
    (0.450, 0.172, 0.154, -0.152),  # gentle bell waist flare & cozy belly
    (0.510, 0.163, 0.158, -0.149),  # rounded elder mid-belly
    (0.570, 0.154, 0.161, -0.142),  # trim lower chest & smooth lower stoop curve
    (0.625, 0.147, 0.162, -0.131),  # mid chest & smooth swelling mid-back arch
    (0.675, 0.140, 0.159, -0.114),  # continuous curving upper-mid back stoop
    (0.718, 0.130, 0.152, -0.090),  # seamless shoulder stoop arch (zero back kink!)
    (0.752, 0.116, 0.142, -0.058),  # softly sloping knitted shoulder yoke
    (0.780, 0.094, 0.128, -0.022),  # continuous collar-to-shoulder arch
    (0.800, 0.070, 0.112, 0.008),   # upper nape collar tuck (well behind front shirt collar!)
    (0.812, 0.054, 0.098, 0.026),   # clean neckline hidden inside shirt & shawl collar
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
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth closed tube through `rings` (each ring having equal length `n >= 3`)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    face_overrides: list[tuple[bmesh.types.BMFace, str]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        bpart = row_parts.get(r_idx, part) if row_parts else part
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
        start_part = row_parts.get(0, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
                faces.append(f)
                if start_part != part:
                    face_overrides.append((f, start_part))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        end_part = row_parts.get(len(v_rings) - 2, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
                faces.append(f)
                if end_part != part:
                    face_overrides.append((f, end_part))
            except ValueError:
                pass

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_overrides:
        f.material_index = _ensure_slot(body, bpart)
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
    back_faces: bool = True,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Builds a solid shell between outer and inner (rows x cols) grids. Set `back_faces=False`
    when the inner side is deeply buried inside another solid mesh to avoid wasted hidden tris
    (only perimeter inner vertices are allocated so zero loose unskinned vertices remain)."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi: list[list[bmesh.types.BMVert | None]] = [[None] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            on_rim = r in (0, rows - 1) or (not close_u and c in (0, cols - 1))
            if back_faces or on_rim:
                vi[r][c] = bm.verts.new(blender(inner_grid[r][c]))

    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        band_part = row_parts.get(r, part) if row_parts else part
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            faces.append(fo)
            if band_part != part:
                face_band.append((fo, band_part))
            if back_faces:
                fi = bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
                faces.append(fi)
                if band_part != part:
                    face_band.append((fi, band_part))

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
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    pole_start_ext: float = 0.0,
    pole_end_ext: float = 0.0,
    row_parts: dict[int, str] | None = None,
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

    p_start = (
        tuple(pts[0] - (pts[1] - pts[0]).normalized() * pole_start_ext)
        if pole_start_ext > 0
        else None
    )
    p_end = (
        tuple(pts[-1] + (pts[-1] - pts[-2]).normalized() * pole_end_ext)
        if pole_end_ext > 0
        else None
    )
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        pole_start=p_start,
        pole_end=p_end,
        smooth=smooth,
        row_parts=row_parts,
    )


def catmull_rom(points: Sequence[Point], samples_per_seg: int = 4) -> list[Vector]:
    """Smooth Catmull-Rom spline sampling through control `points`."""
    pts = [Vector(p) for p in points]
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out: list[Vector] = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2, t3 = t * t, t * t * t
            v = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(v)
    out.append(pts[-1])
    return out


def sample_cardigan_profile(y: float) -> tuple[float, float, float]:
    """Smoothly interpolates (half_width, front_z, back_z) along the stooped cardigan loft."""
    if y <= CARDIGAN_PROFILE[0][0]:
        _, w, fz, bz = CARDIGAN_PROFILE[0]
        return w, fz, bz
    if y >= CARDIGAN_PROFILE[-1][0]:
        _, w, fz, bz = CARDIGAN_PROFILE[-1]
        return w, fz, bz
    for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(
        CARDIGAN_PROFILE, CARDIGAN_PROFILE[1:], strict=False
    ):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3.0 - 2.0 * t)
            return w0 + (w1 - w0) * t, f0 + (f1 - f0) * t, b0 + (b1 - b0) * t
    _, w, fz, bz = CARDIGAN_PROFILE[-1]
    return w, fz, bz


def cardigan_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the stooped cardigan body at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz = sample_cardigan_profile(y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    return ((w + offset) * s, y, cz + (rz + offset) * c)


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    head_and_neck(body)
    torso(body)
    for side, x in SIDES.items():
        arm(body, side, x)
        leg(body, side, x)
    tail(body)
    baton(body)


def head_and_neck(body: Body) -> None:
    """Sculpted wise old rat head: warm elder pear-shaped cranium & cheeks with subtle stylised
    cheek-fur tufts, gracefully curved storybook rat snout flowing into a charming teardrop
    dusty-pink nose, soft frosted elder muzzle pads & tiny chin tuft, perceptive narrowed-in-thought
    half-lidded eyes with dark lash rim & catchlights, lush bushy tufted white elder brows framing
    the eyes closely, smoothly swept curved whiskers, and sleek cupped pink rat ears."""
    # 1. Smooth continuous stooped neck -> rounded warm elder rat cranium & full cheeks
    head_profile = [
        # (y, half_width, front_z, back_z)
        (0.750, 0.056, 0.140, 0.028),   # seated deeply inside open shirt collar throat
        (0.802, 0.058, 0.144, 0.042),   # clean fur throat rising from shirt V
        (0.848, 0.068, 0.156, 0.050),   # upper neck flaring warmly into jaw
        (0.888, 0.098, 0.184, 0.044),   # full soft elder cheeks & warm jaw
        (0.928, 0.112, 0.204, 0.034),   # broad charismatic rodent cheekbones
        (0.968, 0.106, 0.208, 0.028),   # eye socket & orbital plane
        (1.004, 0.095, 0.200, 0.032),   # brow ridge & temples
        (1.034, 0.081, 0.185, 0.040),   # gently curved forehead & rounded occiput
        (1.057, 0.062, 0.165, 0.058),   # smooth crown swell
        (1.074, 0.038, 0.143, 0.080),   # crown top
        (1.083, 0.016, 0.125, 0.099),   # crown cap
    ]
    segs = 16
    head_rings: list[list[Point]] = []
    for y, w, fz, bz in head_profile:
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        cheek_env = math.exp(-(((y - 0.924) / 0.042) ** 2))
        ring_pts = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            s, c = math.sin(ang), math.cos(ang)
            # Fuller lower-outer cheeks tapering cleanly toward the muzzle & temples
            cheek = 1.0 + 0.055 * cheek_env * (s * s) * (0.55 + 0.45 * max(0.0, c))
            ring_pts.append((w * cheek * s, y, cz + rz * c))
        head_rings.append(ring_pts)

    neck_head_skin = blend((0.0, "chest"), (0.79, "neck"), (0.865, "head"), soft=0.034)
    add_loft(
        body,
        head_rings,
        "fur",
        neck_head_skin,
        cap_start=False,
        cap_end=True,
        pole_end=(0.0, 1.086, 0.112),
        smooth=True,
    )

    # 2. Gracefully curved storybook rat snout flowing cleanly from broad cheeks to perked nose
    snout_stations = [
        # (z, y_top, y_bot, half_width)
        (0.148, 0.978, 0.880, 0.090),   # seated broadly & seamlessly inside cheeks
        (0.194, 0.970, 0.880, 0.074),   # full muzzle bridge root
        (0.236, 0.950, 0.884, 0.054),   # gentle concave dip under brow line
        (0.276, 0.934, 0.890, 0.038),   # sleek confident snout taper
        (0.312, 0.922, 0.896, 0.025),   # subtly perked elder muzzle tip
        (0.336, 0.916, 0.898, 0.016),   # seamless collar seat for pink rat nose
    ]
    snout_rings: list[list[Point]] = []
    snout_segs = 10
    for z, yt, yb, hw in snout_stations:
        ym = 0.5 * (yt + yb)
        hh = 0.5 * (yt - yb)
        ring_pts = []
        for i in range(snout_segs):
            ang = 2 * math.pi * i / snout_segs
            sa, ca = math.sin(ang), math.cos(ang)
            # Slightly fuller lower whisker-pad cheeks, sleek arched dorsal nose bridge
            width_mod = 1.0 + 0.11 * max(0.0, -ca) - 0.06 * max(0.0, ca)
            ring_pts.append((hw * width_mod * sa, ym + hh * ca, z))
        snout_rings.append(ring_pts)
    add_loft(
        body,
        snout_rings,
        "fur",
        "head",
        cap_start=False,
        cap_end=True,
        pole_end=(0.0, 0.907, 0.346),
        smooth=True,
    )

    # Soft frosted elder whisker pads nestled organically into the lower-front muzzle
    for x in SIDES.values():
        add_ellipsoid(
            body,
            (x * 0.020, 0.903, 0.274),
            (0.017, 0.0115, 0.024),
            "fur-light",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(5.0, x * 24.0, 0.0),
        )

    # Smooth rounded lower jaw/chin in matching fur nestled cleanly beneath his wry smile
    add_ellipsoid(
        body,
        (0.0, 0.887, 0.244),
        (0.028, 0.0095, 0.034),
        "fur",
        "head",
        u_segs=6,
        v_segs=3,
        rot_xyz=(-6.0, 0.0, 0.0),
    )

    # Warm, faintly wry elder maestro smile tucked cleanly beneath the whisker pads
    smile_pts = [
        (-0.032, 0.901, 0.256),
        (-0.016, 0.892, 0.285),
        (0.0, 0.890, 0.296),
        (0.016, 0.892, 0.285),
        (0.032, 0.901, 0.256),
    ]
    add_curved_tube(
        body, smile_pts, [0.0017, 0.0021, 0.0022, 0.0021, 0.0017], "mouth", "head", sides=4
    )

    # Adorable sculpted teardrop/heart-shaped dusty-pink rat button nose capping the snout tip
    nose_rings = [
        [
            (0.0, 0.9175, 0.330),
            (0.014, 0.914, 0.332),
            (0.0165, 0.905, 0.334),
            (0.0095, 0.897, 0.334),
            (0.0, 0.895, 0.334),
            (-0.0095, 0.897, 0.334),
            (-0.0165, 0.905, 0.334),
            (-0.014, 0.914, 0.332),
        ],
        [
            (0.0, 0.916, 0.343),
            (0.0155, 0.9125, 0.344),
            (0.015, 0.9035, 0.345),
            (0.0075, 0.896, 0.343),
            (0.0, 0.8945, 0.342),
            (-0.0075, 0.896, 0.343),
            (-0.015, 0.9035, 0.345),
            (-0.0155, 0.9125, 0.344),
        ],
        [
            (0.0, 0.911, 0.352),
            (0.0095, 0.9085, 0.352),
            (0.0085, 0.902, 0.351),
            (0.004, 0.898, 0.350),
            (0.0, 0.8975, 0.349),
            (-0.004, 0.898, 0.350),
            (-0.0085, 0.902, 0.351),
            (-0.0095, 0.9085, 0.352),
        ],
    ]
    add_loft(
        body,
        nose_rings,
        "nose",
        "head",
        cap_start=False,
        cap_end=True,
        pole_end=(0.0, 0.905, 0.356),
        smooth=True,
    )
    for x in SIDES.values():
        add_ellipsoid(
            body,
            (x * 0.0062, 0.9005, 0.349),
            (0.0021, 0.0016, 0.0018),
            "ink",
            "head",
            u_segs=4,
            v_segs=2,
        )

    # 3. Perceptive wise eyes, bushy tufted elder brows, silky curved whiskers, and cupped ears
    for side, x in SIDES.items():
        eye_and_brow(body, x)
        whiskers(body, x)
        ear(body, side, x)


def eye_and_brow(body: Body, x: int) -> None:
    """Warm, shrewd, narrowed-in-thought elder maestro eyes seated comfortably inside the skull
    contour (zero far-eye bulge in 3/4 view!), crisp dark upper lash line, warmly smiling lower
    cheek pouch, attentive dark pupils with warm catchlights, and lush bushy tufted white brows
    closely framing the eyes."""
    ex, ey, ez = x * 0.0445, 0.980, 0.189
    yaw = x * 19.0
    pitch = -2.0
    rad_y = math.radians(yaw)
    tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
    up_vec = Vector((0.0, 1.0, 0.0))
    fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
    eye_c = Vector((ex, ey, ez))

    # Readable warm off-white eyeball tucked neatly into socket
    add_ellipsoid(
        body,
        (ex, ey, ez),
        (0.0245, 0.0235, 0.0152),
        "eyes",
        "head",
        u_segs=8,
        v_segs=3,
        rot_xyz=(pitch, yaw, 0.0),
    )

    # Focused dark pupil looking calmly & warmly forward (+Z)
    p_center = eye_c + tx_vec * (-x * 0.0040) + up_vec * (-0.0010) + fwd_vec * 0.0132
    add_ellipsoid(
        body,
        tuple(p_center),
        (0.0112, 0.0118, 0.0045),
        "pupils",
        "head",
        u_segs=8,
        v_segs=3,
        rot_xyz=(pitch, yaw * 0.35, 0.0),
    )

    # Warm upper-left catchlight giving lively sparkle & musical wit
    c_center = p_center + tx_vec * (-0.0036) + up_vec * 0.0038 + fwd_vec * 0.0038
    add_ellipsoid(
        body,
        tuple(c_center),
        (0.0035, 0.0035, 0.0018),
        "eye-shine",
        "head",
        u_segs=4,
        v_segs=2,
        rot_xyz=(pitch, yaw * 0.35, 0.0),
    )

    # Thoughtful half-lidded upper eyelid hood (warm, gently arched sage expression: narrowed in
    # thought without looking stern or grumpy, keeping pupil + catchlight crisp and bright!)
    lid_outer: list[list[Point]] = []
    lid_inner: list[list[Point]] = []
    lash_pts: list[Point] = []
    u_vals = (-1.0, -0.45, 0.0, 0.45, 1.0)
    for row_t in (0.0, 0.55, 1.0):
        ro, ri = [], []
        for u in u_vals:
            inward = -u * x
            edge_y = 0.0076 + 0.0024 * inward - 0.0040 * (u * u)
            top_y = 0.0252 - 0.0050 * (u * u)
            ly = edge_y + (top_y - edge_y) * row_t
            lx = u * 0.0265 * (1.0 - 0.12 * row_t)
            dome_r2 = (lx / 0.0278) ** 2 + (ly / 0.0265) ** 2
            lz_surf = 0.0168 * math.sqrt(max(0.08, 1.0 - min(0.92, dome_r2)))
            pt_o = tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0038))
            ro.append(pt_o)
            ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0020)))
            if row_t == 0.0:
                lash_pts.append(
                    tuple(
                        eye_c + tx_vec * lx + up_vec * (ly - 0.0007) + fwd_vec * (lz_surf + 0.0045)
                    )
                )
        lid_outer.append(ro)
        lid_inner.append(ri)
    add_solid_sheet(body, lid_outer, lid_inner, "eyelids", "head", smooth=True, back_faces=False)

    # Crisp thin upper eyelid crease/lash rim moving with the eyelid hood during blink/surprise
    add_curved_tube(
        body,
        lash_pts,
        [0.0017, 0.0023, 0.0025, 0.0023, 0.0017],
        "eyelids",
        "head",
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Warm gently smiling lower-lid cheek pouch curving smoothly up under the eye
    cheek_pts = []
    for u in (-0.95, -0.35, 0.35, 0.95):
        lx = u * 0.0235
        ly = -0.0108 + 0.0020 * (1.0 - u * u) - 0.0022 * (u * u)
        lz = 0.0148 * math.sqrt(max(0.14, 1.0 - 0.62 * u * u)) + 0.0022
        cheek_pts.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * lz))
    add_curved_tube(body, cheek_pts, [0.0028, 0.0042, 0.0042, 0.0028], "fur", "head", sides=4)

    # Lush, warm, kindly arched bushy white elder eyebrows sitting right over the eyelid hood
    # (gently higher at the inner end so he reads as sage & wry rather than stern!)
    brow_main = [
        # (ang_deg, y, lift_from_skull, r_height, r_depth)
        (11.0, 1.010, 0.006, 0.0078, 0.0068),
        (23.0, 1.014, 0.0085, 0.0114, 0.0088),
        (37.0, 1.012, 0.0085, 0.0118, 0.0086),
        (50.0, 1.004, 0.0055, 0.0088, 0.0066),
        (60.0, 0.996, 0.0025, 0.0040, 0.0030),
    ]

    def skull_pt(ang_deg: float, by: float, lift: float) -> Point:
        if by <= 1.004:
            u = (by - 0.968) / 0.036
            w = 0.106 + (0.095 - 0.106) * u
            fz = 0.208 + (0.200 - 0.208) * u
            bz = 0.028 + (0.032 - 0.028) * u
        else:
            u = (by - 1.004) / 0.030
            w = 0.095 + (0.081 - 0.095) * u
            fz = 0.200 + (0.185 - 0.200) * u
            bz = 0.032 + (0.040 - 0.032) * u
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        a = x * math.radians(ang_deg)
        return ((w + lift) * math.sin(a), by, cz + (rz + lift) * math.cos(a))

    add_curved_tube(
        body,
        [skull_pt(a, by, lift) for a, by, lift, _, _ in brow_main],
        [(rh, rd) for _, _, _, rh, rd in brow_main],
        "brows",
        "head",
        sides=6,
        pole_start_ext=0.004,
        pole_end_ext=0.006,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Expressive wispy upper-outer elder brow tuft giving organic maestro bushiness
    brow_tuft = [
        (26.0, 1.017, 0.008, 0.0062, 0.0054),
        (40.0, 1.020, 0.0085, 0.0068, 0.0052),
        (54.0, 1.015, 0.0065, 0.0034, 0.0028),
    ]
    add_curved_tube(
        body,
        [skull_pt(a, by, lift) for a, by, lift, _, _ in brow_tuft],
        [(rh, rd) for _, _, _, rh, rd in brow_tuft],
        "brows",
        "head",
        sides=5,
        cap_start=False,
        pole_end_ext=0.005,
        up_hint=(0.0, 1.0, 0.0),
    )


def whiskers(body: Body, x: int) -> None:
    """Three silky, organically curved white whiskers emerging from the frosted muzzle pads and
    sweeping gracefully outward and gently back — cleanly fanned in front, 3/4, side, back, and
    walk views with zero stray prongs dropping under the snout tip."""
    specs = [
        # (y0, z0, y_mid1, z_mid1, y_mid2, z_mid2, y_tip, z_tip, reach)
        (0.006, 0.004, 0.009, -0.010, 0.008, -0.034, 0.002, -0.066, 0.130),
        (0.001, -0.003, 0.000, -0.018, -0.004, -0.044, -0.011, -0.074, 0.144),
        (-0.0035, -0.009, -0.008, -0.024, -0.015, -0.048, -0.024, -0.072, 0.122),
    ]
    for yo, zo, ym1, zm1, ym2, zm2, yt, zt, reach in specs:
        base_x = 0.026
        base_y = 0.903
        base_z = 0.268
        pts = [
            (x * base_x, base_y + yo, base_z + zo),
            (x * (base_x + reach * 0.34), base_y + ym1, base_z + zm1),
            (x * (base_x + reach * 0.70), base_y + ym2, base_z + zm2),
            (x * (base_x + reach), base_y + yt, base_z + zt),
        ]
        add_curved_tube(
            body,
            pts,
            [0.0023, 0.0020, 0.0014, 0.0007],
            "whiskers",
            "head",
            sides=4,
            cap_start=False,
            pole_end_ext=0.004,
            up_hint=(0.0, 1.0, 0.0),
        )


def ear(body: Body, side: str, x: int) -> None:
    """Sleek, expressive big round cupped pink rat ear nestled seamlessly into the upper-outer
    temple: 18-seg ovoid shell tilted outward & subtly swept back for graceful side profile,
    crisp rolled dusty-pink helix rim, deep warm rose-terracotta concha bowl, subtle tragus fold,
    and clean back dome with ZERO awkward grey root bolt-bumps."""
    ear_bone = f"ear_{side}"
    ear_skin = blend((1.030, "head"), (1.072, ear_bone), axis=1, soft=0.020)

    # Reaching cleanly ~HEIGHT = 1.20 m at the top edge of the rolled helix rim
    center = Vector((x * 0.112, 1.113, 0.072))
    fwd = Vector((x * 0.44, 0.14, 0.887)).normalized()
    up_ref = Vector((x * 0.46, 0.88, -0.13)).normalized()
    right_v = up_ref.cross(fwd).normalized()
    up_v = fwd.cross(right_v).normalized()

    n_ang = 18
    r_x = 0.071
    r_y = 0.087

    # Sleeker front-to-back shell thickness so side profile looks delicate and refined!
    stations = [
        (0.20, -0.004),  # inner concha deep center
        (0.56, 0.000),   # smooth inner concha bowl
        (0.81, 0.011),   # inner rise into rolled helix rim
        (0.95, 0.0135),  # front crest of rolled helix rim
        (1.03, 0.004),   # outer silhouette rim
        (0.91, -0.008),  # back rim shoulder
        (0.54, -0.016),  # smooth sleek back dome mid
    ]
    ear_rings: list[list[Point]] = []
    for sr, z_off in stations:
        ring_pts = []
        for i in range(n_ang):
            ang = 2 * math.pi * i / n_ang
            ca, sa = math.cos(ang), math.sin(ang)
            out_dir = ca * x
            shape = 1.0 - 0.22 * max(0.0, -sa) + 0.07 * max(0.0, sa) * max(0.0, out_dir)
            rx_i = r_x * sr * shape
            ry_i = r_y * sr * (1.0 - 0.15 * max(0.0, -sa))
            cup = 0.006 * (1.0 - sr * sr)
            sweep = -0.007 * max(0.0, out_dir) * sr
            pt = center + right_v * (rx_i * ca) + up_v * (ry_i * sa) + fwd * (z_off - cup + sweep)
            ring_pts.append(tuple(pt))
        ear_rings.append(ring_pts)

    add_loft(
        body,
        ear_rings,
        "ears",
        ear_skin,
        cap_start=True,
        cap_end=True,
        pole_start=tuple(center + fwd * (-0.008)),
        pole_end=tuple(center + fwd * (-0.020)),
        smooth=True,
        row_parts={0: "inner-ear", 1: "inner-ear"},
    )

    # Subtle sculpted tragus fold inside the lower ear opening
    tragus_c = center + right_v * (-x * 0.020) + up_v * (-0.036) + fwd * 0.005
    add_ellipsoid(
        body,
        tuple(tragus_c),
        (0.014, 0.017, 0.008),
        "ears",
        ear_skin,
        u_segs=6,
        v_segs=3,
        rot_xyz=(0.0, x * 24.0, -x * 25.0),
    )


def torso(body: Body) -> None:
    """Cozy stooped bell-line lilac cardigan with silky-smooth continuous elder stoop, softly
    beveled flared ribbed hem with subtle center parting notch, crisp open-collar warm cream dress
    shirt (ZERO lilac throat bleed!), draped flat-folded shawl collar hugging his stooped nape,
    3D button placket with 4 smooth vintage sign-gold buttons, rounded-bottom knitted patch
    pockets, and crisp folded sheet music + brass tuning fork clear of the arms."""
    # 1. Silky-smooth sculpted stooped bell-line cardigan loft (rows 0..1 = plush ribbed bottom hem)
    # Zero high-frequency ripples so the hard 2-step toon terminator sweeps cleanly like poster art!
    segs = 18
    rings: list[list[Point]] = []
    for idx, (y, _, _, _) in enumerate(CARDIGAN_PROFILE):
        hem_lip = 0.005 if idx == 1 else (0.003 if idx == 2 else 0.0)
        ring_pts = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            # Subtle gentle lift on sides + crisp subtle center-front cardigan parting notch at hem
            front_align = max(0.0, math.cos(ang)) ** 10
            hem_notch = 0.014 * front_align if idx == 0 else (0.005 * front_align if idx == 1 else 0.0)
            hem_curve = 0.004 * (math.sin(ang) ** 2) if idx <= 1 else 0.0
            ring_pts.append(cardigan_surface_point(y + hem_curve + hem_notch, ang, hem_lip))
        rings.append(ring_pts)

    add_loft(
        body,
        rings,
        "cardigan",
        TORSO_SKIN,
        cap_start=True,
        cap_end=False,
        pole_start=(0.0, 0.354, -0.004),
        smooth=True,
        row_parts={0: "cardigan-band", 1: "cardigan-band"},
    )

    # 2. Crisp open-neck tailored warm cream dress shirt filling the V-neck cleanly up around his
    # grey fur throat so ZERO lilac cardigan ever peeks above the shirt collar!
    shirt_skin = blend((0.0, "chest"), (0.79, "neck"), soft=0.03)
    shirt_o, shirt_i = [], []
    for y, span_deg in (
        (0.668, 8.0),
        (0.712, 17.0),
        (0.754, 27.0),
        (0.790, 38.0),
        (0.812, 46.0),
    ):
        ro, ri = [], []
        for iu in range(5):
            u = -1.0 + 2.0 * iu / 4.0
            ang = u * math.radians(span_deg)
            # Clean gentle collar dip at front center while rising high along neck sides
            y_dip = -0.016 * (1.0 - u * u) if y >= 0.788 else (-0.006 * (1.0 - u * u) if y >= 0.750 else 0.0)
            ro.append(cardigan_surface_point(y + y_dip, ang, 0.008))
            ri.append(cardigan_surface_point(y + y_dip, ang, -0.006))
        shirt_o.append(ro)
        shirt_i.append(ri)
    add_solid_sheet(body, shirt_o, shirt_i, "shirt", shirt_skin, smooth=True, back_faces=False)

    # Two crisp tailored folded dress-shirt collar wings cleanly nested INSIDE the shawl collar V
    for x in SIDES.values():
        col_o, col_i = [], []
        top_row = [
            (x * 0.016, 0.790, 0.147),  # inner throat V corner
            (x * 0.044, 0.804, 0.124),  # side-neck crease nestled under shawl
            (x * 0.054, 0.806, 0.090),  # tucked cleanly beneath shawl collar
        ]
        bot_row = [
            (x * 0.036, 0.752, 0.163),  # crisp pointed dress-shirt collar tip on chest
            (x * 0.056, 0.778, 0.142),  # outer collar blade tucked inside shawl
            (x * 0.060, 0.792, 0.100),  # tucked cleanly under shawl collar
        ]
        for row in (top_row, bot_row):
            ro, ri = [], []
            for px, py, pz in row:
                v = Vector((px, 0.0, pz - 0.088))
                n = v.normalized() if v.length > 1e-5 else Vector((0.0, 0.0, 1.0))
                ro.append((px + n.x * 0.0055, py, pz + n.z * 0.0055))
                ri.append((px - n.x * 0.003, py, pz - n.z * 0.003))
            col_o.append(ro)
            col_i.append(ri)
        add_solid_sheet(body, col_o, col_i, "shirt", shirt_skin, smooth=True, back_faces=False)

    # Tiny gleaming gold collar button sitting neatly below the open shirt V
    sb_p = cardigan_surface_point(0.752, 0.0, 0.011)
    add_ellipsoid(
        body, sb_p, (0.0056, 0.0056, 0.0030), "buttons", shirt_skin, u_segs=6, v_segs=2
    )

    # 3. Sculpted 3D vertical button placket hugging the front cardigan curve (y = 0.366..0.680)
    placket_ys = [0.366, 0.470, 0.575, 0.680]
    p_outer, p_inner = [], []
    for y in placket_ys:
        ro, ri = [], []
        for u in (-1.0, 0.0, 1.0):
            ang = u * math.radians(9.4)
            lift = 0.010 + 0.002 * (1.0 - u * u)
            ro.append(cardigan_surface_point(y, ang, lift))
            ri.append(cardigan_surface_point(y, ang, -0.004))
        p_outer.append(ro)
        p_inner.append(ri)
    add_solid_sheet(
        body, p_outer, p_inner, "cardigan-band", TORSO_SKIN, smooth=True, back_faces=False
    )

    # Four truly circular vintage beveled sign-gold cardigan buttons facing +Z (crisp round
    # beveled discs with warm brass center pip — zero diamond faceting!)
    btn_sides = 10
    for y in (0.422, 0.502, 0.582, 0.660):
        bp = Vector(cardigan_surface_point(y, 0.0, 0.0135))
        r_outer, r_bevel, r_pip = 0.0142, 0.0108, 0.0048
        ring_base = [
            (bp.x + r_outer * math.cos(a), bp.y + r_outer * math.sin(a), bp.z - 0.001)
            for a in (2 * math.pi * i / btn_sides for i in range(btn_sides))
        ]
        ring_face = [
            (bp.x + r_bevel * math.cos(a), bp.y + r_bevel * math.sin(a), bp.z + 0.0056)
            for a in (2 * math.pi * i / btn_sides for i in range(btn_sides))
        ]
        add_loft(
            body,
            [ring_base, ring_face],
            "buttons",
            TORSO_SKIN,
            cap_start=False,
            cap_end=True,
            pole_end=(bp.x, bp.y, bp.z + 0.0066),
            smooth=True,
        )
        # Subtle crisp circular warm brass center pip on front face
        pip_ring = [
            (bp.x + r_pip * math.cos(a), bp.y + r_pip * math.sin(a), bp.z + 0.0068)
            for a in (2 * math.pi * i / 5 for i in range(5))
        ]
        pip_back = [
            (bp.x + r_pip * math.cos(a), bp.y + r_pip * math.sin(a), bp.z + 0.0046)
            for a in (2 * math.pi * i / 5 for i in range(5))
        ]
        add_loft(
            body,
            [pip_back, pip_ring],
            "brass",
            TORSO_SKIN,
            cap_start=False,
            cap_end=True,
            pole_end=(bp.x, bp.y, bp.z + 0.0076),
            smooth=True,
        )

    # 4. Draped flat-folded knitted shawl collar sweeping down the V-neck and hugging his stooped
    # nape smoothly (zero shelf lip poking backward in side or back views!)
    collar_skin = blend((0.0, "chest"), (0.80, "neck"), soft=0.04)
    left_collar_pts = [
        cardigan_surface_point(0.674, math.radians(7.0), 0.011),
        cardigan_surface_point(0.718, math.radians(17.5), 0.012),
        cardigan_surface_point(0.758, math.radians(30.5), 0.012),
        cardigan_surface_point(0.786, math.radians(52.0), 0.010),
        (0.064, 0.804, 0.082),
        (0.046, 0.802, 0.036),
        (0.024, 0.798, 0.016),
    ]
    left_collar_rads: list[tuple[float, float]] = [
        (0.010, 0.014),
        (0.014, 0.020),
        (0.015, 0.023),
        (0.014, 0.022),
        (0.013, 0.019),
        (0.013, 0.018),
        (0.013, 0.018),
    ]
    collar_pts = (
        left_collar_pts
        + [(0.0, 0.796, 0.010)]
        + [(-p[0], p[1], p[2]) for p in reversed(left_collar_pts)]
    )
    collar_rads = left_collar_rads + [(0.013, 0.018)] + list(reversed(left_collar_rads))
    add_curved_tube(
        body,
        collar_pts,
        collar_rads,
        "cardigan-band",
        collar_skin,
        sides=7,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 5. Soft rounded-bottom 3D knitted patch pockets set cleanly on front-left & front-right
    # (gently tapered rounded lower corners instead of boxy rectangles, well clear of swinging arms!)
    for x in SIDES.values():
        pok_specs = [
            # (y, half_span_deg, pouch_lift)
            (0.408, 10.5, 0.000),  # softly rounded lower pocket base
            (0.422, 13.8, 0.004),  # gently curved lower pocket corner
            (0.464, 14.5, 0.006),  # full mid pocket pouch
            (0.486, 14.5, 0.007),  # bottom of top ribbed welt
            (0.502, 14.8, 0.009),  # top lip of ribbed pocket welt
        ]
        pok_o, pok_i = [], []
        for iy, (y, half_span, p_lift) in enumerate(pok_specs):
            ro, ri = [], []
            for iu in range(4):
                u = -1.0 + 2.0 * iu / 3.0
                ang = x * math.radians(33.5) + u * math.radians(half_span)
                pouch = p_lift * (0.55 + 0.45 * (1.0 - u * u))
                ro.append(cardigan_surface_point(y, ang, 0.0085 + pouch))
                ri.append(cardigan_surface_point(y, ang, -0.004))
            pok_o.append(ro)
            pok_i.append(ri)
        add_solid_sheet(
            body,
            pok_o,
            pok_i,
            "cardigan-band",
            TORSO_SKIN,
            smooth=True,
            back_faces=False,
            row_parts={3: "cardigan-deep"},
        )

    # 6. Storytelling maestro props cleanly tucked INSIDE his left pocket (+X): cleanly separated
    # brass tuning fork on inner corner + crisp folded lyric sheet with bold musical staves & note!
    sheet_o, sheet_i = [], []
    sheet_rows = [
        (0.492, 0.006, 0.000),  # tucked cleanly behind pocket welt
        (0.510, 0.010, 0.002),  # exiting cleanly above welt
        (0.558, 0.015, 0.008),  # crisp tilted lyric-sheet top corner
    ]
    for y, lift, lean in sheet_rows:
        ro, ri = [], []
        for u in (-1.0, 0.0, 1.0):
            ang = math.radians(36.5) + u * math.radians(7.6) + lean * 1.6
            curl = 0.0016 * (u * u)
            ro.append(cardigan_surface_point(y, ang, lift + curl))
            ri.append(cardigan_surface_point(y, ang, lift + curl - 0.0036))
        sheet_o.append(ro)
        sheet_i.append(ri)
    add_solid_sheet(body, sheet_o, sheet_i, "shirt", TORSO_SKIN, smooth=True)

    # Three crisp musical stave bars + two asymmetrically staggered musical noteheads (reading
    # unmistakably as sheet music rather than a centered cross!)
    for sy in (0.520, 0.534, 0.548):
        t_s = (sy - 0.510) / (0.558 - 0.510)
        lift_s = 0.010 + t_s * 0.005 + 0.0018
        lean_s = 0.002 + t_s * 0.006
        stave_pts = [
            cardigan_surface_point(
                sy, math.radians(36.5) + u * math.radians(5.2) + lean_s * 1.6, lift_s
            )
            for u in (-1.0, 1.0)
        ]
        add_curved_tube(body, stave_pts, [0.0013, 0.0013], "ink", TORSO_SKIN, sides=4)

    for sy, u_note in ((0.524, -0.42), (0.541, 0.40)):
        t_n = (sy - 0.510) / (0.558 - 0.510)
        n_ang = math.radians(36.5) + u_note * math.radians(5.2) + (0.002 + t_n * 0.006) * 1.6
        np = cardigan_surface_point(sy, n_ang, 0.010 + t_n * 0.005 + 0.0024)
        add_ellipsoid(body, np, (0.0036, 0.0028, 0.0019), "ink", TORSO_SKIN, u_segs=4, v_segs=2)

    # Sleek gleaming brass tuning fork cleanly separated on the inner edge of left pocket
    tf_base = Vector(cardigan_surface_point(0.488, math.radians(22.5), 0.008))
    tf_up = Vector((-0.18, 0.97, 0.14)).normalized()
    tf_side = Vector((0.92, 0.10, -0.38)).normalized()
    tf_fork = tf_base + tf_up * 0.028
    add_curved_tube(
        body,
        [tuple(tf_base), tuple(tf_fork)],
        [0.0030, 0.0032],
        "brass",
        TORSO_SKIN,
        sides=4,
        cap_start=False,
        up_hint=(0.0, 0.0, 1.0),
    )
    u_pts = [
        tuple(tf_fork - tf_side * 0.009 + tf_up * 0.046),
        tuple(tf_fork - tf_side * 0.009 + tf_up * 0.013),
        tuple(tf_fork),
        tuple(tf_fork + tf_side * 0.009 + tf_up * 0.013),
        tuple(tf_fork + tf_side * 0.009 + tf_up * 0.046),
    ]
    add_curved_tube(
        body,
        u_pts,
        [0.0026, 0.0028, 0.0032, 0.0028, 0.0026],
        "brass",
        TORSO_SKIN,
        sides=4,
        up_hint=(0.0, 0.0, 1.0),
    )


def arm(body: Body, side: str, x: int) -> None:
    """Distinct drooping raglan knitted cardigan sleeve curving gracefully out from the shoulder
    yoke (creating crisp readable arm-to-torso negative space AND 100% zero pocket clipping during
    walk!), smooth oval stitched elbow patch, chunky folded ribbed cuff, and expressive pink paw."""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    sleeve_skin = blend(
        (0.0, f_bone),
        (elbow.y, u_bone),
        (shoulder.y - 0.008, "chest"),
        soft=0.048,
    )

    # Flowing sloping shoulder arch transitioning cleanly into a distinctly separated drooping sleeve
    s_root = Vector((x * 0.068, 0.746, 0.044))
    s_slope = Vector((x * 0.118, 0.728, 0.047))
    s_deltoid = Vector((x * 0.158, 0.692, 0.050))
    u_mid = Vector((x * 0.184, 0.638, 0.052))
    e_hi = elbow + Vector((0.002 * x, 0.022, -0.003))
    e_lo = elbow + Vector((0.002 * x, -0.026, 0.004))
    f_mid = elbow.lerp(wrist, 0.62) + Vector((0.001 * x, 0.0, 0.002))
    cuff_top = wrist + Vector((0.0, 0.042, -0.010))
    cuff_bot = wrist + Vector((0.0, -0.004, 0.002))

    add_curved_tube(
        body,
        [
            tuple(s_root),
            tuple(s_slope),
            tuple(s_deltoid),
            tuple(u_mid),
            tuple(e_hi),
            tuple(e_lo),
            tuple(f_mid),
            tuple(cuff_top),
        ],
        [0.039, 0.043, 0.044, 0.043, 0.042, 0.040, 0.038, 0.038],
        "cardigan",
        sleeve_skin,
        sides=8,
        cap_start=False,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Smooth oval flush stitched elbow patch hugging the outer-rear elbow (zero 3/4 silhouette bump!)
    ec = elbow + Vector((0.001 * x, -0.002, 0.000))
    n_patch = 8
    p_outer_ring: list[Point] = []
    p_inner_ring: list[Point] = []
    for i in range(n_patch):
        a = 2 * math.pi * i / n_patch
        ca, sa = math.cos(a), math.sin(a)
        ang = x * math.radians(148.0) + ca * math.radians(30.0)
        py = ec.y + sa * 0.031
        pz_shift = -0.005 * sa
        s_a, c_a = math.sin(ang), math.cos(ang)
        p_outer_ring.append((ec.x + 0.0418 * s_a, py, ec.z + pz_shift + 0.0418 * c_a))
        p_inner_ring.append((ec.x + 0.0345 * s_a, py, ec.z + pz_shift + 0.0345 * c_a))
    ang_c = x * math.radians(148.0)
    patch_apex = (ec.x + 0.0430 * math.sin(ang_c), ec.y, ec.z + 0.0430 * math.cos(ang_c))
    add_loft(
        body,
        [p_inner_ring, p_outer_ring],
        "cardigan-band",
        sleeve_skin,
        cap_start=False,
        cap_end=True,
        pole_end=patch_apex,
        smooth=True,
    )

    # Chunky folded-back ribbed sleeve cuff aligned cleanly with the forearm axis
    fore_dir = (wrist - elbow).normalized()
    c0 = wrist - fore_dir * 0.046
    c1 = wrist - fore_dir * 0.022
    c2 = wrist + fore_dir * 0.004
    add_curved_tube(
        body,
        [tuple(c0), tuple(c1), tuple(c2)],
        [0.042, 0.045, 0.041],
        "cardigan-band",
        f_bone,
        sides=8,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Expressive pink rat paw: wrist -> plush rounded palm -> opposable thumb + 3 sculpted fingers
    # Right paw wraps organically around the conductor's baton grip; left paw relaxes gracefully!
    palm_c = wrist.lerp(tip, 0.44) + Vector((0.0, 0.0, 0.005))
    add_curved_tube(
        body,
        [tuple(wrist + Vector((0.0, 0.014, 0.0))), tuple(palm_c)],
        [(0.023, 0.023), (0.024, 0.022)],
        "paws",
        h_bone,
        sides=6,
        cap_start=False,
        cap_end=False,
        up_hint=(0.0, 0.0, 1.0),
    )
    add_ellipsoid(
        body,
        tuple(palm_c),
        (0.023, 0.028, 0.026),
        "paws",
        h_bone,
        u_segs=6,
        v_segs=4,
        rot_xyz=(-10.0, 0.0, 0.0),
    )

    if side == "r":
        # Thumb braced naturally along the top/inner edge of the baton cork grip
        thumb_pts = [
            tuple(palm_c + Vector((0.011, 0.007, 0.013))),
            tuple(palm_c + Vector((0.012, -0.003, 0.026))),
            tuple(palm_c + Vector((0.003, -0.011, 0.032))),
        ]
        add_curved_tube(
            body,
            thumb_pts,
            [0.0090, 0.0078, 0.0062],
            "paws",
            h_bone,
            sides=5,
            cap_start=False,
            pole_end_ext=0.004,
            up_hint=(0.0, 1.0, 0.0),
        )
        # Three fingers curled snugly around the pear-shaped walnut baton handle!
        for z_off, length in ((0.012, 0.034), (0.000, 0.037), (-0.011, 0.031)):
            f0 = palm_c + Vector((-0.005, -0.014, z_off))
            f1 = palm_c + Vector((-0.006, -0.014 - length * 0.50, z_off + 0.010))
            f2 = palm_c + Vector((0.011, -0.014 - length * 0.72, z_off + 0.018))
            add_curved_tube(
                body,
                [tuple(f0), tuple(f1), tuple(f2)],
                [0.0086, 0.0074, 0.0058],
                "paws",
                h_bone,
                sides=4,
                cap_start=False,
                pole_end_ext=0.003,
                up_hint=(0.0, 0.0, 1.0),
            )
    else:
        # Relaxed expressive left paw with gently curved thumb and gracefully arched fingers
        thumb_pts = [
            tuple(palm_c + Vector((-0.011, 0.006, 0.014))),
            tuple(palm_c + Vector((-0.015, -0.007, 0.025))),
            tuple(palm_c + Vector((-0.008, -0.018, 0.029))),
        ]
        add_curved_tube(
            body,
            thumb_pts,
            [0.0088, 0.0076, 0.0060],
            "paws",
            h_bone,
            sides=5,
            cap_start=False,
            pole_end_ext=0.004,
            up_hint=(0.0, 1.0, 0.0),
        )
        for z_off, length in ((0.011, 0.033), (0.000, 0.036), (-0.011, 0.030)):
            f0 = palm_c + Vector((0.003, -0.015, z_off))
            f1 = palm_c + Vector((0.004, -0.015 - length * 0.54, z_off + 0.005))
            f2 = palm_c + Vector((-0.008, -0.015 - length * 0.94, z_off + 0.011))
            add_curved_tube(
                body,
                [tuple(f0), tuple(f1), tuple(f2)],
                [0.0085, 0.0073, 0.0056],
                "paws",
                h_bone,
                sides=4,
                cap_start=False,
                pole_end_ext=0.003,
                up_hint=(0.0, 0.0, 1.0),
            )


def leg(body: Body, side: str, x: int) -> None:
    """Continuous smooth furred elder rat leg with organic haunch-to-calf-to-ankle anatomy,
    silky knee articulation, soft ankle fur transition, and plush arched bare pink rat foot
    with rounded heel cup and 4 grounded spreading toes resting cleanly flat at y = 0."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    leg_skin = blend(
        (0.0, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.015, "hips"),
        soft=0.056,
    )

    # Organic furred hind leg: warm haunch -> smooth rounded knee -> subtle calf -> plush ankle cuff
    leg_spine = [
        tuple(hip + Vector((0.0, 0.044, -0.004))),
        tuple(hip.lerp(knee, 0.44) + Vector((0.0, 0.0, 0.003))),
        tuple(knee + Vector((0.0, 0.024, 0.006))),
        tuple(knee + Vector((0.0, 0.000, 0.008))),
        tuple(knee + Vector((0.0, -0.026, 0.004))),
        tuple(knee.lerp(ankle, 0.52) + Vector((0.0, 0.0, -0.004))),
        tuple(ankle + Vector((0.0, 0.022, 0.001))),
        tuple(ankle + Vector((0.0, 0.011, 0.001))),
    ]
    add_curved_tube(
        body,
        leg_spine,
        [0.060, 0.052, 0.044, 0.041, 0.040, 0.036, 0.029, 0.026],
        "fur",
        leg_skin,
        sides=9,
        cap_start=False,
        smooth=True,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Smooth bare pink ankle-to-foot bridge tucked seamlessly inside the furred ankle cuff
    ax, ay, az = ankle
    foot_skin = blend((0.0, foot_b), (ay + 0.006, shin_b), soft=0.020)
    add_curved_tube(
        body,
        [(ax, ay + 0.018, az + 0.001), (ax, 0.028, az + 0.007)],
        [0.023, 0.024],
        "paws",
        foot_skin,
        sides=8,
        cap_start=False,
        cap_end=False,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Gently splayed natural standing stance (~8 deg outward) for grounded organic posture
    splay = math.radians(x * 8.0)
    cs, ss = math.cos(splay), math.sin(splay)

    def foot_pt(lx: float, ly: float, lz: float) -> Point:
        return (ax + lx * cs + lz * ss, ly, az - lx * ss + lz * cs)

    # Plush sculpted arched rat foot with rounded heel cup & raised instep resting flat on y = 0.0
    foot_stations = [
        # (local_z, y_top, y_bot, half_w)
        (-0.044, 0.028, 0.004, 0.017),   # rounded heel cup
        (-0.026, 0.038, 0.000, 0.024),   # heel sole contact
        (-0.004, 0.044, 0.000, 0.028),   # plush ankle/instep arch peak
        (0.036, 0.037, 0.000, 0.032),    # graceful midfoot arch
        (0.078, 0.027, 0.000, 0.036),    # broad padded metatarsal ball
        (0.102, 0.019, 0.000, 0.032),    # toe root bridge
    ]
    foot_rings: list[list[Point]] = []
    for lz, yt, yb, hw in foot_stations:
        ym = 0.5 * (yt + yb)
        foot_rings.append([
            foot_pt(0.0, yt, lz),
            foot_pt(hw * 0.72, yt - (yt - ym) * 0.24, lz),
            foot_pt(hw, ym - 0.001, lz),
            foot_pt(hw * 0.85, yb, lz),
            foot_pt(0.0, yb, lz),
            foot_pt(-hw * 0.85, yb, lz),
            foot_pt(-hw, ym - 0.001, lz),
            foot_pt(-hw * 0.72, yt - (yt - ym) * 0.24, lz),
        ])
    add_loft(
        body,
        foot_rings,
        "paws",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_start=foot_pt(0.0, 0.017, -0.052),
        pole_end=foot_pt(0.0, 0.010, 0.110),
        smooth=True,
    )

    # Four plump arched rat toes grounded cleanly at y = 0.0 with neatly nestled subtle nails
    toe_specs = [
        # (x_base, x_tip, length, rad)
        (-0.022, -0.031, 0.034, 0.0090),
        (-0.0075, -0.0105, 0.045, 0.0096),
        (0.0075, 0.0105, 0.045, 0.0096),
        (0.022, 0.031, 0.034, 0.0090),
    ]
    for bx_o, tx_o, tlen, rad in toe_specs:
        p0 = foot_pt(bx_o, rad * 1.05, 0.092)
        p1 = foot_pt(0.5 * (bx_o + tx_o), rad * 1.02, 0.092 + tlen * 0.54)
        p2 = foot_pt(tx_o, rad * 0.84, 0.092 + tlen)
        add_curved_tube(
            body,
            [p0, p1, p2],
            [rad, rad * 0.92, rad * 0.72],
            "paws",
            foot_b,
            sides=4,
            cap_start=False,
            pole_end_ext=0.004,
            up_hint=(0.0, 1.0, 0.0),
        )
        nail_c = foot_pt(tx_o, rad * 0.55, 0.092 + tlen + 0.0032)
        add_ellipsoid(
            body,
            nail_c,
            (rad * 0.42, rad * 0.34, 0.0045),
            "claws",
            foot_b,
            u_segs=4,
            v_segs=2,
            rot_xyz=(0.0, x * 8.0, 0.0),
        )


def tail(body: Body) -> None:
    """One continuous, buttery-smooth organic bare pink rat tail emerging cleanly from under the
    curved cardigan back hem, sweeping down along a silky 5-samples/seg Catmull-Rom S-curve to his
    left and curling gracefully upward at the tip."""
    spine_vecs = catmull_rom(TAIL, samples_per_seg=5)
    n_pts = len(spine_vecs)

    radii: list[float] = []
    for i in range(n_pts):
        t = i / (n_pts - 1)
        r = 0.028 * ((1.0 - t) ** 1.18) + 0.0040 * t
        radii.append(r)

    bone_pts = [Vector(p) for p in TAIL]
    seg_vecs = [b - a for a, b in zip(bone_pts, bone_pts[1:], strict=False)]
    seg_lens = [v.length for v in seg_vecs]
    cum = [0.0]
    for sl in seg_lens:
        cum.append(cum[-1] + sl)
    total_len = cum[-1]

    def tail_skin(p: Vector) -> dict[str, float]:
        best_d2 = float("inf")
        best_s = 0.0
        for i, (a, ab, sl) in enumerate(zip(bone_pts, seg_vecs, seg_lens, strict=False)):
            t = max(0.0, min(1.0, (p - a).dot(ab) / (sl * sl)))
            proj = a + ab * t
            d2 = (p - proj).length_squared
            if d2 < best_d2:
                best_d2 = d2
                best_s = cum[i] + t * sl
        soft = 0.048
        stops = [(0.0, "hips"), (0.03, "tail_1")] + [
            (cum[i], f"tail_{i + 1}") for i in range(1, len(bone_pts) - 1)
        ]
        out: dict[str, float] = {}
        for i, (start, bone) in enumerate(stops):
            end = stops[i + 1][0] if i + 1 < len(stops) else total_len + 1.0
            lo = 1.0 if i == 0 else min(1.0, max(0.0, (best_s - start + soft) / (2 * soft)))
            hi = (
                1.0
                if i == len(stops) - 1
                else min(1.0, max(0.0, (end + soft - best_s) / (2 * soft)))
            )
            w = min(lo, hi)
            if w > 0:
                out[bone] = w
        return out

    add_curved_tube(
        body,
        [tuple(v) for v in spine_vecs],
        radii,
        "tail",
        tail_skin,
        sides=7,
        cap_start=False,
        smooth=True,
        pole_end_ext=0.010,
        up_hint=(0.0, 1.0, 0.0),
    )


def baton(body: Body) -> None:
    """Refined maestro's conductor's baton gripped authentically inside his curled right paw:
    sculpted dark walnut/cork pear handle with gleaming gold pommel bead & ferrule collar, and
    slender tapered ivory shaft angled gracefully forward-and-outward at rest and raising proudly
    in `talk`."""
    base = Vector((-0.197, 0.415, 0.114))
    direction = Vector((-0.26, -0.25, 0.932)).normalized()

    def pt(dist: float) -> Point:
        return tuple(base + direction * dist)

    # Tiny gleaming gold pommel bead at the base of the baton handle
    add_ellipsoid(
        body, pt(-0.024), (0.0075, 0.0075, 0.0075), "buttons", "hand_r", u_segs=5, v_segs=2
    )

    # Sculpted pear-shaped walnut/cork grip nestled securely inside his curled right fingers
    add_curved_tube(
        body,
        [pt(-0.020), pt(0.004), pt(0.028), pt(0.052)],
        [0.0088, 0.0146, 0.0132, 0.0084],
        "baton-grip",
        "hand_r",
        sides=5,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Gleaming sign-gold ferrule collar
    add_curved_tube(
        body,
        [pt(0.048), pt(0.064)],
        [0.0098, 0.0080],
        "buttons",
        "hand_r",
        sides=5,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Elegant tapered ivory conductor's shaft
    add_curved_tube(
        body,
        [pt(0.060), pt(0.160), pt(0.270), pt(0.335)],
        [0.0066, 0.0052, 0.0038, 0.0024],
        "baton",
        "hand_r",
        sides=5,
        smooth=True,
        pole_end_ext=0.006,
        up_hint=(0.0, 1.0, 0.0),
    )


def open_mouth(rig, mat: bpy.types.Material) -> bpy.types.Object:
    """Sculpted dark open-mouth mesh (`face_mouth_open`) riding the `head` bone.

    Modelled at normal "ah" size around its own origin (the mouth centre), contoured to wrap
    cleanly beneath the Song Master's whisker pads and pointed rat snout without poking through
    the nose or floating at the corners. The engine hides it while shut and scales it up to 1.6x.
    """
    center = (0.0, 0.887, 0.278)
    rx = 0.0185
    ry_top = 0.0065
    ry_bot = 0.0122
    rz_front = 0.0145
    rz_back = 0.024
    curve_z = 0.015
    pitch = math.radians(22.0)
    cp, sp = math.cos(pitch), math.sin(pitch)
    u_segs = 14

    def mouth_pt(scale_xy: float, local_z: float, ang: float) -> Point:
        ux, uy_raw = math.cos(ang), math.sin(ang)
        if uy_raw >= 0.0:
            y0 = ry_top * (uy_raw ** 0.78) * scale_xy
            x0 = rx * ux * scale_xy
        else:
            down = -uy_raw
            y0 = -ry_bot * (down ** 0.88) * scale_xy
            x0 = rx * ux * (1.0 - 0.14 * down) * scale_xy
        z0 = local_z - curve_z * (ux * ux) * scale_xy
        # Pitch slightly around local X so the lower opening follows the chin slope cleanly.
        yr = y0 * cp - z0 * sp
        zr = y0 * sp + z0 * cp
        return (x0, yr, zr)

    bm = bmesh.new()
    slices = [
        (0.55, -rz_back * 0.75),
        (0.92, -rz_back * 0.15),
        (1.00, rz_front * 0.45),
        (0.70, rz_front * 0.88),
    ]
    v_rings = [
        [bm.verts.new(blender(mouth_pt(s_xy, lz, 2.0 * math.pi * i / u_segs))) for i in range(u_segs)]
        for s_xy, lz in slices
    ]
    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(u_segs):
            j = (i + 1) % u_segs
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    def pole(local_z: float) -> Point:
        y0 = -0.18 * (ry_bot - ry_top)
        return (0.0, y0 * cp - local_z * sp, y0 * sp + local_z * cp)

    p_back = bm.verts.new(blender(pole(-rz_back)))
    p_front = bm.verts.new(blender(pole(rz_front)))
    for i in range(u_segs):
        j = (i + 1) % u_segs
        bm.faces.new((p_back, v_rings[0][j], v_rings[0][i]))
        bm.faces.new((v_rings[-1][i], v_rings[-1][j], p_front))

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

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
    obj.matrix_world = Matrix.Translation(blender(center))
    return obj


def talk_preview(rig, mouth_obj: bpy.types.Object, folder: str) -> None:
    """Renders `talk.png`: face close-up side by side, mouth shut (hidden) vs open (1.6x scale),
    from `cam_main`'s slightly-above front angle."""
    import numpy as np

    from lib.preview import camera, render

    rig.play(bpy.data.actions["idle"], 0)
    rig.object.rotation_euler = (0, 0, math.radians(-16))
    face = Vector(blender((0.0, 0.945, 0.220)))
    cam = camera("talk", face + Vector(blender((0.0, 0.38, 3.0))), face, ortho=0.42)

    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")
    base_scale = mouth_obj.scale.copy()

    mouth_obj.hide_render = True
    render(shut_path, cam, 512, 512)

    mouth_obj.hide_render = False
    mouth_obj.scale = base_scale * 1.6
    bpy.context.view_layer.update()
    render(open_path, cam, 512, 512)

    mouth_obj.scale = base_scale
    mouth_obj.hide_render = True
    rig.object.rotation_euler = (0, 0, 0)

    left_img = bpy.data.images.load(shut_path)
    right_img = bpy.data.images.load(open_path)
    w, h = left_img.size[0], left_img.size[1]
    l_px = np.array(left_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    r_px = np.array(right_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    combo = np.concatenate((l_px, r_px), axis=1)
    out_img = bpy.data.images.new("talk_preview", width=w * 2, height=h, alpha=True)
    out_img.pixels.foreach_set(combo.ravel())
    out_img.filepath_raw = os.path.join(folder, "talk.png")
    out_img.file_format = "PNG"
    out_img.save()
    for img in (left_img, right_img, out_img):
        bpy.data.images.remove(img)
    for tmp in (shut_path, open_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("song-master", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("song-master-body", rig.object)
    anchors(rig, BIPED)
    mouth_obj = open_mouth(rig, materials["mouth-inside"])
    # The baton fills his right paw, so what he's given to hold (his glass) goes in the left
    # (glTF extras `busy`, frontend holdingHand).
    next(c for c in rig.object.children if c.name == "anchor_hand_r")["busy"] = True
    style = Style(stride=0.6, knee=0.7, head=(8, 0, 0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        folder = os.path.abspath(args.previews)
        mouth_obj.hide_render = True
        previews(
            rig,
            folder,
            HEIGHT,
            room="flat",
            clips=("idle", "talk", "walk"),
            entity="song-master",
        )
        talk_preview(rig, mouth_obj, folder)


main()
