"""The rival: a dog, a singer, always one step ahead of the cat. Smug and stylish where the cat is
scruffy: a tailored black leather biker jacket with its collar popped and notched lapels over a
cream shirt, a slicked rockabilly quiff, plush drop ears, narrow trousers, pointed Chelsea boots,
and a sleek hound tail. The music shop's reference art (docs/design/rooms/music-shop.svg, `#rival`)
is the reference: a big charismatic head with a beveled square muzzle, drop ears hanging past the
jaw, half-shut smug eyes, and the jacket open in a crisp V. About 1.6 m to the top of the quiff.

    blender -b --factory-startup --python art/blender/rival.py -- \\
        --out frontend/public/models/characters/rival.glb \\
        [--previews docs/screenshots/blender/rival]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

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
from lib.clips import REST_ARMS, Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md, frontend/src/presentation/theme.ts, and music-shop.svg.
COLOURS = {
    "fur": "#C98A6C",           # STYLE.md Horizon clay: warm hound coat (music-shop.svg)
    "muzzle": "#A86E54",        # music-shop.svg: deeper warm tan snout & hooded upper eyelids
    "nose": "#26272E",          # STYLE.md Slot: sleek dark hound nose
    "mouth": "#2A1C1A",         # STYLE.md Ink: crisp smirk line
    "mouth-inside": "#1C1416",  # deep dark cavity for open talking mouth (`face_mouth_open`)
    "eyelids": "#2A1C1A",       # face.ts: crisp dark upper lash & lid line
    "brows": "#5A332D",         # face.ts: expressive mahogany eyebrows
    "ears": "#6E4038",          # STYLE.md Brick: rich mahogany drop ears & tail tip
    "quiff": "#5A332D",         # STYLE.md Brick shade: slicked rockabilly pompadour & hair
    "eyes": "#F4EFE6",          # warm off-white sclera
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left eye catchlight
    "jacket": "#3A3C46",        # STYLE.md Slot edge: rich charcoal-black leather jacket body
    "collar": "#26272E",        # STYLE.md Slot: deep black leather lapels, popped collar, cuffs & belt
    "hardware": "#C99A54",      # STYLE.md Lamp amber: antique brass zipper, snaps, buckle & studs
    "shirt": "#D9CDB4",         # STYLE.md Flyer paper: crisp cream shirt (music-shop.svg)
    "shirt-trim": "#C9C0AE",    # subtle cream shirt crewneck trim
    "trousers": "#26272E",      # STYLE.md Slot: slim tailored dark charcoal trousers
    "shoes": "#1C1D22",         # STYLE.md UI ground: sleek pointed black Chelsea boots
    "shoe-sole": "#2A1C1A",     # STYLE.md Ink: dark stacked Cuban heel & welt sole
}

# The Act 3 stall key round his neck, `worn_stall-key`: the same brass as object/stall-key
# (art/blender/stall-key.py), so the key on the chain is plainly the one for the padlock.
STALL_KEY = {
    "brass": "#E3C58A",       # STYLE.md Sign gold: bright brass bow and chain highlight
    "brass-warm": "#C99A54",  # STYLE.md Lamp amber: blade and chain
    "brass-deep": "#9A6E38",  # tarnished brass: collar and bit
}

#: Metres, to the top of the quiff; the registry's `height` for character/rival.
HEIGHT = 1.6

#: Proud, sleek hound tail curving cleanly out and upward from under the back hem of the leather
#: jacket (stays completely clear above his swinging hands in idle, talk, smug, and walk!).
TAIL = [
    (0.000, 0.720, -0.092),
    (0.008, 0.718, -0.165),
    (0.022, 0.768, -0.224),
    (0.036, 0.855, -0.248),
]

# Tall, lean, confident rockstar posture: long slim legs, athletic V-taper torso, naturally sloped
# shoulders, big expressive hound head seated confidently over a short strong neck, plush drop
# ears framing the cheeks, and a graceful sweeping tail.
BIPED = Biped(
    spine=(
        (0.0, 0.74, 0.0),     # hips
        (0.0, 0.89, 0.004),   # spine
        (0.0, 1.06, 0.010),   # chest
        (0.0, 1.23, 0.010),   # neck
        (0.0, 1.285, 0.010),  # head
        (0.0, HEIGHT, 0.010), # crown / quiff top
    ),
    arm=(
        (0.172, 1.168, -0.004), # natural sloped shoulder joint tucked smoothly inside jacket
        (0.214, 0.950, -0.014), # relaxed elbow
        (0.222, 0.768, 0.016),  # wrist
        (0.216, 0.682, 0.024),  # fingertips
    ),
    leg=(
        (0.076, 0.74, 0.0),     # hip
        (0.076, 0.42, 0.012),   # knee
        (0.076, 0.088, -0.004), # ankle
        (0.076, 0.014, 0.175),  # pointed boot toe
    ),
    back=(0.0, 1.0, -0.155),
    ears=((0.104, 1.490, -0.024), (0.146, 1.268, -0.010)),
    tail=tuple(TAIL),
    hand=(0.220, 0.716, 0.020),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.06)

# Athletic V-taper leather jacket profile: (y, half_width, front_z, back_z)
# Broad confident chest & smoothly rounded sloped shoulders tapering cleanly into a trim waist
# with subtle hem clearance over the trouser hips for clean walk-stride deformation.
JACKET_PROFILE = [
    (0.715, 0.146, 0.104, -0.100),  # crisp waist hem with walk-stride clearance
    (0.758, 0.140, 0.102, -0.098),  # cinched tailored waist
    (0.840, 0.148, 0.109, -0.102),  # sleek mid-torso taper
    (0.950, 0.166, 0.118, -0.108),  # ribcage flare / V bottom
    (1.064, 0.184, 0.125, -0.112),  # broad athletic chest
    (1.148, 0.190, 0.120, -0.108),  # full upper chest / underarm
    (1.190, 0.184, 0.108, -0.100),  # smooth rounded shoulder crown
    (1.218, 0.156, 0.092, -0.088),  # natural trapezius slope
    (1.240, 0.122, 0.080, -0.078),  # upper shoulder line
    (1.258, 0.095, 0.070, -0.072),  # crisp neckline / collar base
]

# Jacket front V-opening: crisp, sharp biker V from collar down to chest zip at y = 0.958.
V_TOP = 1.258
V_BOTTOM = 0.958


def v_open_angle(y: float) -> float:
    """Half-angle (radians from front +Z) of the leather jacket's crisp open V at height `y`."""
    if y <= V_BOTTOM:
        return 0.0
    t = min(1.0, (y - V_BOTTOM) / (V_TOP - V_BOTTOM))
    return math.radians(1.2 + 25.8 * (t ** 0.92))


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
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        bpart = row_parts.get(r_idx, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                faces.append(f)
                if bpart != part:
                    face_band.append((f, bpart))
            except ValueError:
                pass

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        bpart = row_parts.get(0, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
                faces.append(f)
                if bpart != part:
                    face_band.append((f, bpart))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        bpart = row_parts.get(len(v_rings) - 2, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
                faces.append(f)
                if bpart != part:
                    face_band.append((f, bpart))
            except ValueError:
                pass

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_band:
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
    row_parts: dict[int, str] | None = None,
    rim_smooth: bool = False,
    weld_rows: set[int] | None = None,
    build_inner: bool = True,
) -> list[bmesh.types.BMFace]:
    """Builds a solid shell between outer and inner (rows x cols) grids.
    Set `build_inner=False` for relief strips or fitted caps backed by solid geometry to save
    unseen triangles while preserving full beveled outer rims."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    weld_rows = weld_rows or set()

    vo: list[list[bmesh.types.BMVert]] = []
    vi: list[list[bmesh.types.BMVert]] = []
    for r in range(rows):
        row_o = [bm.verts.new(blender(p)) for p in outer_grid[r]]
        row_i = [bm.verts.new(blender(p)) for p in inner_grid[r]]
        if r in weld_rows:
            row_o[-1] = row_o[0]
            row_i[-1] = row_i[0]
        vo.append(row_o)
        vi.append(row_i)

    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        band_part = row_parts.get(r, part) if row_parts else part
        for c in range(u_range):
            cn = (c + 1) % cols
            quads = [(vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c])]
            if build_inner:
                quads.append((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
            for verts_f in quads:
                if len(set(verts_f)) < 3:
                    continue
                try:
                    f = bm.faces.new(verts_f)
                    faces.append(f)
                    if band_part != part:
                        face_band.append((f, band_part))
                except ValueError:
                    pass

    top_part = row_parts.get(0, part) if row_parts else part
    bot_part = row_parts.get(rows - 2, part) if row_parts else part
    for c in range(u_range):
        cn = (c + 1) % cols
        try:
            ft = bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn]))
            rim_faces.append(ft)
            if top_part != part:
                face_band.append((ft, top_part))
        except ValueError:
            pass
        try:
            fb = bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c]))
            rim_faces.append(fb)
            if bot_part != part:
                face_band.append((fb, bot_part))
        except ValueError:
            pass

    if not close_u:
        for r in range(rows - 1):
            if r in weld_rows and (r + 1) in weld_rows:
                continue
            band_part = row_parts.get(r, part) if row_parts else part
            for verts_r in (
                (vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]),
                (vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1]),
            ):
                uniq = list(dict.fromkeys(verts_r))
                if len(uniq) < 3:
                    continue
                try:
                    fr = bm.faces.new(uniq)
                    rim_faces.append(fr)
                    if band_part != part:
                        face_band.append((fr, band_part))
                except ValueError:
                    pass

    # Clean up unused interior vertices when build_inner is False
    if not build_inner:
        unused = list({v for row in vi for v in row if not v.link_faces})
        if unused:
            bmesh.ops.delete(bm, geom=unused, context="VERTS")

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_band:
        f.material_index = _ensure_slot(body, bpart)
    for f in rim_faces:
        f.smooth = rim_smooth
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
    pole_start: Point | None = None,
    pole_end: Point | None = None,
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
        row_parts=row_parts,
    )


def add_torso_strip(
    body: Body,
    samples: Sequence[tuple[float, float]],
    half_width_rad: float,
    outer_offset: float,
    inner_offset: float,
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Lays a crisp, ultra-flush front+rim relief strip tightly conforming to `torso_point` along
    vertical or diagonal `(y, angle_deg)` stations (no hidden back faces inside the jacket)."""
    outer_g: list[list[Point]] = []
    inner_g: list[list[Point]] = []
    for y, ang_deg in samples:
        a = math.radians(ang_deg)
        outer_g.append([
            torso_point(y, a - half_width_rad, offset=outer_offset),
            torso_point(y, a + half_width_rad, offset=outer_offset),
        ])
        inner_g.append([
            torso_point(y, a - half_width_rad, offset=inner_offset),
            torso_point(y, a + half_width_rad, offset=inner_offset),
        ])
    return add_solid_sheet(
        body, outer_g, inner_g, part, skin, smooth=smooth, rim_smooth=False, build_inner=False
    )


def add_torso_band(
    body: Body,
    y_bot: float,
    y_top: float,
    angles_deg: Sequence[float],
    outer_offset: float,
    inner_offset: float,
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Lays a crisp horizontal front+rim relief band conforming to `torso_point` across `angles_deg`."""
    outer_g = [[torso_point(y, math.radians(a), offset=outer_offset) for a in angles_deg] for y in (y_bot, y_top)]
    inner_g = [[torso_point(y, math.radians(a), offset=inner_offset) for a in angles_deg] for y in (y_bot, y_top)]
    return add_solid_sheet(
        body, outer_g, inner_g, part, skin, smooth=smooth, rim_smooth=False, build_inner=False
    )


def add_rounded_rect_ring(
    center: Point,
    half_w: float,
    half_h: float,
    corner_exp: float = 2.6,
    segs: int = 12,
    plane: str = "xy",
) -> list[Point]:
    """Superellipse cross-section: crisp beveled rectangular feel with silky rounded corners."""
    cx, cy, cz = center
    pts: list[Point] = []
    p = 2.0 / corner_exp
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        u = math.copysign(abs(ca) ** p, ca) * half_w
        v = math.copysign(abs(sa) ** p, sa) * half_h
        if plane == "xy":
            pts.append((cx + u, cy + v, cz))
        elif plane == "xz":
            pts.append((cx + u, cy, cz + v))
        else:
            pts.append((cx, cy + v, cz + u))
    return pts


def sample_jacket_profile(y: float) -> tuple[float, float, float]:
    """Smoothly interpolates (half_width, front_z, back_z) along the athletic jacket torso."""
    if y <= JACKET_PROFILE[0][0]:
        _, w, fz, bz = JACKET_PROFILE[0]
        return w, fz, bz
    if y >= JACKET_PROFILE[-1][0]:
        _, w, fz, bz = JACKET_PROFILE[-1]
        return w, fz, bz
    for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(
        JACKET_PROFILE, JACKET_PROFILE[1:], strict=False
    ):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t)
            return w0 + (w1 - w0) * t, f0 + (f1 - f0) * t, b0 + (b1 - b0) * t
    _, w, fz, bz = JACKET_PROFILE[-1]
    return w, fz, bz


def torso_point(y: float, angle_from_front: float, offset: float = 0.0, squircle: float = 0.88) -> Point:
    """Point on the athletic leather-jacket torso at height `y` and azimuth `angle_from_front`."""
    w, fz, bz = sample_jacket_profile(y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    sx = math.copysign(abs(s) ** squircle, s)
    sz = math.copysign(abs(c) ** squircle, c)
    return ((w + offset) * sx, y, cz + (rz + offset) * sz)


# Shared hound cranium contour: seated lower & confidently over a strong short neck so his jaw
# rests right into the popped leather collar, and tucked cleanly in front so the sculpted beveled
# hound muzzle forms the TRUE lower face & chin (ZERO light-tan under-chin!).
SKULL_PROFILE = [
    (1.290, 0.054, 0.032, -0.058, 0.000, 0.96),  # clean rear throat tuck well behind muzzle chin
    (1.318, 0.084, 0.060, -0.084, 0.004, 0.94),  # sleek tapered hound rear jaw
    (1.358, 0.108, 0.092, -0.102, 0.009, 0.92),  # sculpted angular cheekbones
    (1.404, 0.114, 0.102, -0.110, 0.007, 0.92),  # charismatic upper cheeks & zygomatic arch
    (1.448, 0.112, 0.104, -0.112, 0.002, 0.94),  # eye plane & full rounded occiput
    (1.488, 0.107, 0.105, -0.107, 0.000, 0.94),  # confident brow ridge
    (1.522, 0.092, 0.093, -0.092, 0.000, 0.96),  # sloped forehead curve
    (1.546, 0.064, 0.065, -0.064, 0.000, 0.98),  # smooth rounded crown
]


def sample_skull_profile(y: float) -> tuple[float, float, float, float, float]:
    """Interpolates (half_w, front_z, back_z, bulge, squircle) along the hound cranium."""
    if y <= SKULL_PROFILE[0][0]:
        return SKULL_PROFILE[0][1:]
    if y >= SKULL_PROFILE[-1][0]:
        return SKULL_PROFILE[-1][1:]
    for a, b in zip(SKULL_PROFILE, SKULL_PROFILE[1:], strict=False):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            t = t * t * (3 - 2 * t)
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(1, 6))  # type: ignore[return-value]
    return SKULL_PROFILE[-1][1:]


def skull_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Exact point on the sculpted hound skull at height `y` and azimuth `angle_from_front`."""
    hw, fz, bz, bulge, sq = sample_skull_profile(y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s, c = math.sin(angle_from_front), math.cos(angle_from_front)
    sx = math.copysign(abs(s) ** sq, s)
    sz = math.copysign(abs(c) ** sq, c)
    cheek = bulge * max(0.0, c) * (s * s)
    return ((hw + cheek + offset) * sx, y, cz + (rz + offset) * sz)


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    head(body)
    torso(body)
    for side, x in SIDES.items():
        arm(body, side, x)
        leg(body, side, x)
    tail(body)


def head(body: Body) -> None:
    """Charismatic sculpted hound head seated confidently over a short strong neck:
    - Sleek canine cranium with clean tapered jaw (zero protruding light-tan under-chin)
    - Proud beveled-square canine muzzle forming the entire lower snout & chin (music-shop.svg)
    - Sculpted dark shield-nose, crisp effortless asymmetric smug smirk, half-shut bedroom eyes
    - Plush contoured mahogany drop ears framing the face with charismatic silhouette
    - Sculpted ocean-wave rockabilly pompadour crest peaking at HEIGHT = 1.60 m."""
    # 1. Strong, short confident fur neck tucked neatly inside the crewneck & popped collar
    neck_skin = blend((0.0, "chest"), (1.22, "neck"), (1.285, "head"), soft=0.032)
    neck_stations = [
        (1.200, 0.066, 0.060, 0.008),
        (1.240, 0.062, 0.056, 0.007),
        (1.275, 0.060, 0.054, 0.004),
        (1.312, 0.063, 0.056, 0.000),
    ]
    neck_rings = [
        [
            (rx * math.sin(a), y, zc + rz * math.cos(a))
            for a in (2 * math.pi * i / 8 for i in range(8))
        ]
        for y, rx, rz, zc in neck_stations
    ]
    add_loft(body, neck_rings, "fur", neck_skin, cap_start=True, cap_end=True, smooth=True)

    # 2. Sculpted hound cranium using exact shared SKULL_PROFILE
    segs = 14
    skull_rings = [
        [skull_point(row[0], 2 * math.pi * i / segs) for i in range(segs)]
        for row in SKULL_PROFILE
    ]
    add_loft(
        body,
        skull_rings,
        "fur",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 1.284, -0.010),
        pole_end=(0.0, 1.552, 0.000),
        smooth=True,
    )

    # 3. Proud, sleek beveled-square hound muzzle forming the ENTIRE lower snout & jaw!
    #    Stations along +Z: (z, y_bot, y_top, half_w, corner_exp, chin_taper)
    muzzle_stations = [
        (0.022, 1.286, 1.390, 0.073, 2.4, 0.18),  # seamless root into lower cheeks & throat
        (0.076, 1.282, 1.392, 0.072, 2.7, 0.16),  # broad cheek-to-muzzle bridge
        (0.132, 1.283, 1.395, 0.064, 3.0, 0.17),  # crisp beveled-square mid-snout
        (0.180, 1.288, 1.398, 0.055, 3.2, 0.19),  # proud noble front muzzle plane
        (0.208, 1.296, 1.396, 0.044, 2.8, 0.21),  # clean beveled snout corner
        (0.221, 1.308, 1.388, 0.025, 2.3, 0.18),  # subtle rounded front muzzle cap
    ]
    muzzle_rings: list[list[Point]] = []
    for z, yb, yt, hw, exp, c_taper in muzzle_stations:
        ym = 0.5 * (yb + yt)
        hh = 0.5 * (yt - yb)
        pts = add_rounded_rect_ring((0.0, ym, z), hw, hh, corner_exp=exp, segs=12, plane="xy")
        sculpted = []
        for px, py, pz in pts:
            dy = py - ym
            if dy < 0:
                frac = -dy / hh
                px *= 1.0 - c_taper * (frac ** 1.2)
                pz -= 0.014 * frac * max(0.0, (z - 0.07) / 0.15)
            else:
                frac = dy / hh
                px *= 1.0 - 0.14 * (frac ** 1.4)
            sculpted.append((px, py, pz))
        muzzle_rings.append(sculpted)

    add_loft(
        body,
        muzzle_rings,
        "muzzle",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.349, 0.226),
        smooth=True,
    )

    # 4. Crisp sculpted canine shield-nose perched proudly at the upper snout tip
    nose_stations = [
        (0.180, 1.384, 1.409, 0.027, 2.4),
        (0.210, 1.382, 1.414, 0.034, 2.7),
        (0.231, 1.385, 1.412, 0.027, 2.5),
        (0.240, 1.390, 1.407, 0.014, 2.2),
    ]
    nose_rings = []
    for z, yb, yt, hw, exp in nose_stations:
        ym = 0.5 * (yb + yt)
        hh = 0.5 * (yt - yb)
        ring_pts = []
        for i in range(10):
            a = 2 * math.pi * i / 10
            ca, sa = math.cos(a), math.sin(a)
            taper = 1.08 if sa >= 0 else 0.56 + 0.44 * (1.0 + sa)
            u = math.copysign(abs(ca) ** (2.0 / exp), ca) * hw * taper
            v = math.copysign(abs(sa) ** (2.0 / exp), sa) * hh
            ring_pts.append((u, ym + v, z))
        nose_rings.append(ring_pts)

    add_loft(
        body,
        nose_rings,
        "nose",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.398, 0.244),
        smooth=True,
    )

    # 5. Effortless, unmistakable rockstar asymmetric smirk wrapping cleanly along the snout
    #    (clean short canine philtrum notch under the nose — no heavy anchor line!)
    smirk_pts = [
        (-0.020, 1.320, 0.211),
        (-0.002, 1.319, 0.218),
        (0.019, 1.323, 0.215),
        (0.042, 1.333, 0.201),
        (0.058, 1.345, 0.175),
    ]
    add_curved_tube(
        body,
        smirk_pts,
        [0.0018, 0.0028, 0.0035, 0.0040, 0.0020],
        "mouth",
        "head",
        sides=4,
    )
    add_curved_tube(
        body,
        [(0.0, 1.384, 0.223), (0.0, 1.364, 0.224)],
        [0.0018, 0.0012],
        "mouth",
        "head",
        sides=4,
    )

    # 6. Signature smug half-shut eyes, crisp lash lines, warm catchlights & asymmetric brows
    eyes_and_brows(body)

    # 7. Plush sculpted mahogany drop ears framing the face with charismatic hound silhouette
    for side, x in SIDES.items():
        ear(body, side, x)

    # 8. Showstopping sculpted rockabilly pompadour wave & seamless fitted hair cap
    quiff(body)


def eyes_and_brows(body: Body) -> None:
    """Signature smug half-shut eyes seated cleanly into the brow/cheek contour (flush in side
    profile!), with crisp off-white sclera, cool side-glancing dark pupils, warm upper-left
    catchlights, heavy hooded eyelids, crisp dark lash rims, and expressive asymmetric brows."""
    for x in SIDES.values():
        ex, ey, ez = x * 0.049, 1.437, 0.088
        yaw = x * 18.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Sclera eyeball seated cleanly into skull
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0290, 0.0240, 0.0145),
            "eyes",
            "head",
            u_segs=10,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )

        # Cool side-eye pupil
        p_center = eye_c + tx_vec * (-0.0052) + up_vec * (-0.0028) + fwd_vec * 0.0124
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0120, 0.0124, 0.0044),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )

        # Warm upper-left catchlight sparkle
        c_center = p_center + tx_vec * (-0.0040) + up_vec * 0.0038 + fwd_vec * 0.0034
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0036, 0.0036, 0.0020),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(-3.0, yaw, 0.0),
        )

        # Heavy half-shut upper eyelid hood cleanly following the eye curvature
        lid_outer: list[list[Point]] = []
        lid_inner: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        cock = 0.0042 if x > 0 else 0.0
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                inward = -u * x
                edge_y = 0.0028 + cock * (0.5 + 0.5 * u * x) - 0.0026 * inward - 0.0025 * (u * u)
                top_y = 0.0250 - 0.0052 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0305 * (1.0 - 0.10 * row_t)
                dome_r2 = (lx / 0.032) ** 2 + (ly / 0.026) ** 2
                lz_surf = 0.0160 * math.sqrt(max(0.08, 1.0 - min(0.92, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0040)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0018)))
            lid_outer.append(ro)
            lid_inner.append(ri)
        add_solid_sheet(body, lid_outer, lid_inner, "muzzle", "head", smooth=True, build_inner=False)

        # Crisp dark upper lash rim
        lash_pts = []
        for u in (-1.0, -0.5, 0.0, 0.5, 1.0):
            inward = -u * x
            ly = 0.0022 + cock * (0.5 + 0.5 * u * x) - 0.0026 * inward - 0.0025 * (u * u)
            lx = u * 0.0315
            dome_r2 = (lx / 0.033) ** 2 + (ly / 0.027) ** 2
            lz_surf = 0.0167 * math.sqrt(max(0.08, 1.0 - min(0.92, dome_r2)))
            lash_pts.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0044)))
        add_curved_tube(body, lash_pts, [0.0026, 0.0038, 0.0042, 0.0038, 0.0026], "eyelids", "head", sides=4)

        # Bold expressive mahogany eyebrows: right brow steady/cool, left brow cocked in smug arch
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            if x > 0:
                by = 0.0315 + 0.0088 * (1.0 - u * u) - 0.0038 * inward
            else:
                by = 0.0265 - 0.0035 * inward - 0.0032 * (u * u)
            bx = u * 0.0305
            bz = 0.0150 * math.sqrt(max(0.18, 1.0 - 0.50 * u * u)) + 0.0056
            brow_pts.append(tuple(eye_c + tx_vec * bx + up_vec * by + fwd_vec * bz))
            taper = 1.0 - 0.32 * (u * u)
            brow_rads.append((0.0052 * taper, 0.0046 * taper))
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=4)


def ear(body: Body, side: str, x: int) -> None:
    """Plush, full-bodied mahogany hound drop ear curving smoothly downward off the temple
    (zero boxy upper corner!) into a charismatic velvety lobe draping past the jaw."""
    ear_skin = blend((0.0, f"ear_{side}"), (1.475, "head"), soft=0.035)
    stations = [
        # (cx_left, cy, cz, half_depth_z, half_thick_x, tilt_z_deg)
        (0.088, 1.486, -0.026, 0.025, 0.015, -58.0),  # deep seamless root tucked cleanly into hair
        (0.110, 1.472, -0.024, 0.036, 0.020, -34.0),  # silky curved downward temple drape
        (0.132, 1.424, -0.019, 0.047, 0.024, -12.0),  # smooth widening upper ear sweep
        (0.145, 1.366, -0.014, 0.052, 0.025, 0.0),    # lush fullest hound velvet lobe
        (0.143, 1.312, -0.010, 0.042, 0.020, 8.0),    # graceful lower drape past jawline
        (0.134, 1.278, -0.011, 0.024, 0.013, 12.0),   # soft rounded velvet tip clearing shoulder snaps
    ]
    segs = 8
    rings: list[list[Point]] = []
    for px, py, pz, rz, rx, tilt_deg in stations:
        tilt = math.radians(tilt_deg)
        ring_pts = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            local_x = rx * ca * (0.58 if ca < 0 else 1.0)
            local_z = rz * sa
            dx = local_x * math.cos(tilt)
            dy = -local_x * math.sin(tilt)
            ring_pts.append((x * (px + dx), py + dy, pz + local_z))
        rings.append(ring_pts)

    add_loft(
        body,
        rings,
        "ears",
        ear_skin,
        cap_start=True,
        cap_end=True,
        pole_end=(x * 0.128, 1.266, -0.012),
        smooth=True,
    )


def quiff(body: Body) -> None:
    """Showstopping sculpted rockabilly pompadour hairstyle:
    - Seamless fitted hair cap hugging SKULL_PROFILE from closed crown down behind the collar
      with a clean arched front hairline (ZERO forehead V-dip!)
    - Naturally domed sculpted rockabilly pompadour crest peaking smoothly at HEIGHT = 1.60 m
      WITHOUT flat clamping -> lush curved rockstar wave silhouette from every angle!
    - Crisp tapered rockabilly sideburns framing the cheeks cleanly in front of the drop ears."""
    # 1. Seamless fitted hair cap hugging SKULL_PROFILE from closed crown down behind collar
    cap_rows = [
        (1.546, 180.0, 0.018),  # fully closed crown overlap right inside pompadour base
        (1.526, 160.0, 0.016),  # lush upper temple wrap
        (1.504, 124.0, 0.014),  # clean arched hairline smoothly above brows
        (1.458, 116.0, 0.013),  # sleek side hair framing ear roots
        (1.406, 110.0, 0.012),  # full smooth occiput
        (1.350, 102.0, 0.010),  # rounded lower back head
        (1.290, 94.0, 0.008),   # tapered nape tucking cleanly behind popped collar!
    ]
    n_u = 12
    cap_o, cap_i = [], []
    for y, span_deg, lift in cap_rows:
        ro, ri = [], []
        for iu in range(n_u):
            u = -1.0 + 2.0 * iu / (n_u - 1)
            ang = math.pi + u * math.radians(span_deg)
            ro.append(skull_point(y, ang, offset=lift))
            ri.append(skull_point(y, ang, offset=-0.006))
        cap_o.append(ro)
        cap_i.append(ri)
    add_solid_sheet(
        body, cap_o, cap_i, "quiff", "head", smooth=True, rim_smooth=True, build_inner=False
    )

    # 2. Naturally domed rockabilly pompadour wave peaking smoothly at y = 1.600 m (NO flat clamp!)
    #    (cx, cy, cz, half_w, half_h, tilt_x_deg, roll_z_deg)
    pomp_stations = [
        (0.000, 1.506, -0.092, 0.084, 0.025, 26.0, 0.0),    # seamless blend inside rear crown
        (0.002, 1.530, -0.054, 0.095, 0.036, 16.0, 2.0),    # smooth swept rear crown rise
        (0.005, 1.544, -0.006, 0.100, 0.042, 4.0, 4.0),     # lush rounded mid-crown dome
        (0.008, 1.548, 0.048, 0.094, 0.042, -8.0, 6.0),     # sculpted curved crest peaking smoothly at 1.60m!
        (0.009, 1.544, 0.096, 0.082, 0.038, -28.0, 6.0),    # proud curved front rockabilly crest
        (0.007, 1.534, 0.123, 0.064, 0.028, -56.0, 4.0),    # lush vertical-ish rolled front face
        (0.003, 1.522, 0.114, 0.042, 0.014, -80.0, 2.0),    # clean underside roll (no forehead V-dip!)
    ]
    segs = 12
    pomp_rings: list[list[Point]] = []
    for cx, cy, cz, hw, hh, tilt_deg, roll_deg in pomp_stations:
        tilt = math.radians(tilt_deg)
        roll = math.radians(roll_deg)
        ring_pts = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Smoothly domed oval wave crest (never flat-topped!)
            vy = hh * sa * (1.0 if sa >= 0 else 0.70)
            vx = hw * ca * (0.86 if sa > 0.45 else 1.0)
            # Dynamic rockabilly wave crest peaking naturally around y = 1.599 m (no flat chop!)
            wave = 0.011 * (max(0.0, sa) ** 1.5) * (0.78 + 0.28 * math.cos(a - 0.55))
            vy += wave
            rx = vx * math.cos(roll) - vy * math.sin(roll)
            ry = vx * math.sin(roll) + vy * math.cos(roll)
            ny = min(HEIGHT, cy + ry * math.cos(tilt))
            nz = cz + ry * math.sin(tilt)
            ring_pts.append((cx + rx, ny, nz))
        pomp_rings.append(ring_pts)

    add_loft(
        body,
        pomp_rings,
        "quiff",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 1.488, -0.098),
        pole_end=(0.002, 1.514, 0.098),
        smooth=True,
    )

    # 3. Crisp tapered rockabilly sideburns framing the cheeks cleanly in front of the drop ears
    for x in SIDES.values():
        sb_pts = [
            skull_point(1.476, x * math.radians(63.0), offset=0.008),
            skull_point(1.436, x * math.radians(61.0), offset=0.007),
            skull_point(1.396, x * math.radians(62.0), offset=0.006),
            skull_point(1.362, x * math.radians(64.0), offset=0.004),
        ]
        add_curved_tube(
            body,
            sb_pts,
            [(0.010, 0.016), (0.009, 0.013), (0.0065, 0.0095), (0.003, 0.0045)],
            "quiff",
            "head",
            sides=4,
            up_hint=(x, 0.0, 0.0),
        )


def torso(body: Body) -> None:
    """Tailored rockstar Perfecto biker leather jacket over a crisp cream crewneck shirt:
    - Single unified watertight leather jacket shell (welded shut below V_BOTTOM, crisp sharp V above!)
    - Ultra-flush center brass zipper stopping neatly above waist belt + sleek slider pull
    - Symmetrical sleek 3D popped biker collar framing his jaw & neck cleanly
    - Bold sculpted notched biker lapels with antique brass peak snaps
    - Sleek flush shoulder epaulette tabs with antique brass snaps along the smooth shoulder slope
    - Ultra-flush densely sampled slanted welt zip pockets, continuous back yoke & center back seam
    - Tailored waist belt with flush curved rectangular brass buckle & twin belt keeper loops
    - Smooth slim trouser pelvis tucked cleanly under the jacket waist."""
    # 1. Inner cream shirt visible crisply inside the open V (tucked above waist bend so extreme
    #    forward crouches like `pickup` NEVER poke cream vertices through the lower jacket!)
    shirt_stations = [
        (0.928, -0.017),
        (0.985, -0.012),
        (1.065, -0.011),
        (1.160, -0.011),
        (1.248, -0.011),
    ]
    shirt_rings = [
        [torso_point(y, 2 * math.pi * i / 12, offset=off) for i in range(12)]
        for y, off in shirt_stations
    ]
    add_loft(
        body,
        shirt_rings,
        "shirt",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.252, 0.008),
        smooth=True,
    )

    # Clean ribbed crewneck collar curving naturally across the top of the cream shirt
    crew_pts = [
        (0.064 * math.sin(a), 1.240 - 0.022 * max(0.0, math.cos(a)), 0.008 + 0.062 * math.cos(a))
        for a in (math.radians(deg) for deg in (-76, -38, 0, 38, 76))
    ]
    add_curved_tube(body, crew_pts, [0.0058] * 5, "shirt-trim", "chest", sides=4)

    # 2. Single unified seamless leather jacket shell (welded shut below V_BOTTOM, crisp V above!)
    j_ys = [0.715, 0.748, 0.808, 0.880, 0.958, 1.028, 1.098, 1.164, 1.214, 1.254]
    n_ju = 17  # 16 quads around -> silky smooth curve matching bartender-neon's 16-seg bar!
    outer_j, inner_j = [], []
    weld_rows: set[int] = set()
    for r_idx, y in enumerate(j_ys):
        open_a = v_open_angle(y)
        if open_a <= 1e-6:
            weld_rows.add(r_idx)
            start_a, end_a = 0.0, 2.0 * math.pi
        else:
            start_a, end_a = open_a, 2.0 * math.pi - open_a
        thick = 0.010
        ro, ri = [], []
        for iu in range(n_ju):
            t = iu / (n_ju - 1)
            ang = start_a + (end_a - start_a) * t
            ro.append(torso_point(y, ang, offset=0.002))
            ri.append(torso_point(y, ang, offset=0.002 - thick))
        outer_j.append(ro)
        inner_j.append(ri)

    add_solid_sheet(
        body,
        outer_j,
        inner_j,
        "jacket",
        TORSO_SKIN,
        smooth=True,
        close_u=False,
        row_parts={0: "collar"},
        weld_rows=weld_rows,
        build_inner=False,  # backed by cream shirt & trousers; full crisp thickness rims along V!
    )

    # 3. Ultra-flush center leather placket & crisp brass zipper stopping neatly above the belt!
    zip_ys = [0.746, 0.790, 0.838, 0.888, 0.935, 0.959]
    add_torso_strip(
        body,
        [(y, 0.0) for y in zip_ys],
        half_width_rad=math.radians(2.6),
        outer_offset=0.0025,
        inner_offset=-0.0015,
        part="collar",
        skin=TORSO_SKIN,
    )
    add_torso_strip(
        body,
        [(y, 0.0) for y in zip_ys[:-1]] + [(0.955, 0.0)],
        half_width_rad=math.radians(0.72),
        outer_offset=0.0029,
        inner_offset=0.0005,
        part="hardware",
        skin=TORSO_SKIN,
    )
    pull_p = Vector(torso_point(0.945, math.radians(-0.8), offset=0.0036))
    add_ellipsoid(body, tuple(pull_p), (0.0032, 0.0064, 0.0015), "hardware", TORSO_SKIN, u_segs=6, v_segs=2)

    # 4. Sleek, symmetrical 3D popped biker collar hugging smoothly around nape & neck sides
    collar_skin = blend((0.0, "chest"), (1.25, "neck"), soft=0.032)
    collar_rows = [
        (1.242, 48.0, 312.0, 0.000, 0.002),
        (1.268, 56.0, 304.0, 0.004, 0.007),
        (1.292, 66.0, 294.0, 0.008, 0.012),
        (1.304, 76.0, 284.0, 0.011, 0.015),
    ]
    n_cu = 10
    col_o, col_i = [], []
    for y, s_deg, e_deg, lift, b_flare in collar_rows:
        ro, ri = [], []
        for iu in range(n_cu):
            t = iu / (n_cu - 1)
            ang = math.radians(s_deg + (e_deg - s_deg) * t)
            back_w = 0.5 * (1.0 - math.cos(ang))
            rx = 0.084 + lift + 0.006 * back_w
            rz_f = 0.058 + lift * 0.35
            rz_b = 0.070 + lift + b_flare
            s, c = math.sin(ang), math.cos(ang)
            rz = rz_f if c >= 0 else rz_b
            yc = y + 0.010 * back_w
            ro.append((rx * s, yc, 0.004 + rz * c))
            ri.append(((rx - 0.008) * s, yc, 0.004 + (rz - 0.008) * c))
        col_o.append(ro)
        col_i.append(ri)
    add_solid_sheet(body, col_o, col_i, "collar", collar_skin, smooth=True, close_u=False)

    # 5. Bold sculpted 3D notched biker lapels + flush shoulder epaulettes + flush welt pockets
    for x in SIDES.values():
        lapel_rows = [
            (0.960, 3.0),
            (1.036, 16.5),
            (1.120, 30.5),
            (1.176, 40.0),  # bold pointed Perfecto biker lapel peak
            (1.210, 17.0),  # crisp unmistakable notched biker collar indent!
            (1.248, 25.0),  # upper collar wing sweeping cleanly into popped collar
        ]
        lap_o, lap_i = [], []
        for y, w_deg in lapel_rows:
            inner_a = x * v_open_angle(y)
            outer_a = inner_a + x * math.radians(w_deg)
            ro, ri = [], []
            for u in (0.0, 0.5, 1.0):
                ang = inner_a + (outer_a - inner_a) * u
                lift = 0.0058 + 0.0040 * u
                ro.append(torso_point(y, ang, offset=lift))
                ri.append(torso_point(y, ang, offset=lift - 0.0065))
            if x < 0:
                ro.reverse()
                ri.reverse()
            lap_o.append(ro)
            lap_i.append(ri)
        add_solid_sheet(body, lap_o, lap_i, "collar", TORSO_SKIN, smooth=True, build_inner=False)

        # Antique brass biker lapel snap stud seated flush on lapel peak
        snap_ang = x * (v_open_angle(1.172) + math.radians(29.5))
        snap_p = torso_point(1.172, snap_ang, offset=0.0102)
        add_ellipsoid(
            body,
            snap_p,
            (0.0058, 0.0058, 0.0022),
            "hardware",
            "chest",
            u_segs=6,
            v_segs=2,
            rot_xyz=(0.0, x * 28.0, 0.0),
        )

        # Sleek biker shoulder epaulette strap strictly above the arm hinge & cleanly clear of ear tips
        ep_ys = [1.248, 1.232, 1.214]
        ep_o, ep_i = [], []
        for y in ep_ys:
            ro, ri = [], []
            for a_deg in (82.0, 90.0, 98.0):
                ang = x * math.radians(a_deg)
                ro.append(torso_point(y, ang, offset=0.0032))
                ri.append(torso_point(y, ang, offset=0.0000))
            if x < 0:
                ro.reverse()
                ri.reverse()
            ep_o.append(ro)
            ep_i.append(ri)
        add_solid_sheet(body, ep_o, ep_i, "collar", "chest", smooth=True, build_inner=False)
        ep_snap = torso_point(1.242, x * math.radians(84.0), offset=0.0032)
        add_ellipsoid(body, ep_snap, (0.0032, 0.0024, 0.0032), "hardware", "chest", u_segs=6, v_segs=2)

        # Densely sampled ultra-flush slanted biker welt zip pockets tucked sleekly on side-front
        pok_samples = [
            (0.896 - 0.082 * t, x * (25.0 + 23.0 * t))
            for t in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
        ]
        add_torso_strip(
            body,
            pok_samples,
            half_width_rad=math.radians(2.2),
            outer_offset=0.0026,
            inner_offset=-0.001,
            part="collar",
            skin=TORSO_SKIN,
        )
        add_torso_strip(
            body,
            pok_samples,
            half_width_rad=math.radians(0.65),
            outer_offset=0.0029,
            inner_offset=0.0005,
            part="hardware",
            skin=TORSO_SKIN,
        )

    # 6. Continuous crisp tailored back yoke & center seam (densely sampled -> ZERO dashing!)
    add_torso_band(
        body,
        1.140,
        1.148,
        [124.0, 142.0, 160.0, 180.0, 200.0, 218.0, 236.0],
        outer_offset=0.0034,
        inner_offset=-0.001,
        part="collar",
        skin="chest",
    )
    add_torso_strip(
        body,
        [(y, 180.0) for y in (0.748, 0.808, 0.880, 0.958, 1.028, 1.098, 1.146)],
        half_width_rad=math.radians(1.1),
        outer_offset=0.0034,
        inner_offset=-0.001,
        part="collar",
        skin=TORSO_SKIN,
    )

    # 7. Sleek leather waist belt, twin keeper loops & ultra-flush curved rectangular brass buckle
    n_belt = 16
    belt_o, belt_i = [], []
    for y in (0.716, 0.744):
        ro, ri = [], []
        for iu in range(n_belt):
            ang = 2 * math.pi * iu / n_belt
            ro.append(torso_point(y, ang, offset=0.0038))
            ri.append(torso_point(y, ang, offset=-0.002))
        belt_o.append(ro)
        belt_i.append(ri)
    add_solid_sheet(body, belt_o, belt_i, "collar", "hips", smooth=True, close_u=True, build_inner=False)

    # Flush-curved rectangular brass buckle hugging the belt (only +0.7 mm proud!)
    for y0, y1 in ((0.716, 0.722), (0.738, 0.744)):
        add_torso_band(
            body, y0, y1, (-7.5, 0.0, 7.5), outer_offset=0.0045, inner_offset=0.0020, part="hardware", skin="hips"
        )
    for a_deg in (-7.5, 7.5):
        add_torso_strip(
            body,
            [(0.716, a_deg), (0.744, a_deg)],
            half_width_rad=math.radians(1.3),
            outer_offset=0.0045,
            inner_offset=0.0020,
            part="hardware",
            skin="hips",
        )
    # Subtle leather belt keeper loops flanking the buckle
    for a_deg in (-14.5, 14.5):
        add_torso_strip(
            body,
            [(0.714, a_deg), (0.746, a_deg)],
            half_width_rad=math.radians(1.8),
            outer_offset=0.0048,
            inner_offset=0.0020,
            part="collar",
            skin="hips",
        )

    # 8. Smooth slim trouser pelvis seamlessly blending into the upper thighs (zero hip crease!)
    pelvis_stations = [
        (0.642, 0.112, 0.072),
        (0.678, 0.130, 0.082),
        (0.714, 0.136, 0.086),
        (0.740, 0.136, 0.086),
    ]
    pelvis_rings = [
        add_rounded_rect_ring((0.0, y, 0.0), hw, hd, corner_exp=2.3, segs=12, plane="xz")
        for y, hw, hd in pelvis_stations
    ]
    add_loft(body, pelvis_rings, "trousers", "hips", cap_start=True, cap_end=True, smooth=True)


def arm(body: Body, side: str, x: int) -> None:
    """Silky continuous tailored leather biker sleeve emerging smoothly out of the sloped
    jacket shoulder, bending naturally through the elbow to a sleek snapped cuff and sculpted
    stylized canine paw."""
    shoulder, elbow, wrist, _tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    sleeve_skin = blend(
        (0.0, f_bone),
        (elbow.y - 0.02, u_bone),
        (shoulder.y + 0.008, "chest"),
        soft=0.055,
    )

    sleeve_spine = [
        (x * 0.128, 1.168, -0.004),
        (x * 0.160, 1.162, -0.005),
        (x * 0.184, 1.142, -0.008),
        (x * 0.200, 1.102, -0.011),
        (x * 0.209, 1.026, -0.013),
        tuple(elbow),
        tuple(elbow.lerp(wrist, 0.48)),
        tuple(wrist + Vector((0.0, 0.036, -0.002))),
        tuple(wrist + Vector((0.0, 0.004, 0.000))),
    ]
    sleeve_radii = [
        (0.044, 0.047),
        (0.046, 0.049),
        (0.046, 0.048),
        (0.044, 0.046),
        (0.041, 0.043),
        (0.039, 0.041),
        (0.036, 0.038),
        (0.034, 0.035),
        (0.032, 0.033),
    ]
    add_curved_tube(body, sleeve_spine, sleeve_radii, "jacket", sleeve_skin, sides=8, smooth=True)

    # Sleek tailored biker cuff with antique brass snap
    cuff_top = wrist + Vector((0.0, 0.042, -0.003))
    cuff_bot = wrist + Vector((0.0, 0.002, 0.001))
    add_curved_tube(
        body,
        [tuple(cuff_top), tuple(cuff_top.lerp(cuff_bot, 0.5)), tuple(cuff_bot)],
        [(0.036, 0.037), (0.038, 0.039), (0.036, 0.037)],
        "collar",
        f_bone,
        sides=8,
        smooth=True,
    )
    snap_cuff = wrist + Vector((0.038 * x, 0.020, -0.005))
    add_ellipsoid(body, tuple(snap_cuff), (0.0028, 0.0042, 0.0042), "hardware", f_bone, u_segs=6, v_segs=2)

    # Sculpted stylized canine hand: wrist -> tapered palm -> three slightly curled fingers + thumb
    hand_skin = blend((0.0, h_bone), (wrist.y + 0.004, f_bone), soft=0.018)
    wx, wy, wz = wrist
    hand_stations = [
        (0.000, 0.014, 0.000, 0.020, 0.021),
        (-0.002, -0.014, 0.003, 0.019, 0.028),
        (-0.005, -0.044, 0.006, 0.017, 0.028),
    ]
    hand_rings: list[list[Point]] = []
    for dx, dy, dz, hx, hz in hand_stations:
        pts = add_rounded_rect_ring((wx + x * dx, wy + dy, wz + dz), hx, hz, corner_exp=2.3, segs=8, plane="xz")
        if x < 0:
            pts.reverse()
        hand_rings.append(pts)
    add_loft(
        body,
        hand_rings,
        "fur",
        hand_skin,
        cap_start=True,
        cap_end=True,
        pole_end=(wx - x * 0.008, wy - 0.052, wz + 0.006),
        smooth=True,
    )

    knuckle = Vector((wx - x * 0.005, wy - 0.044, wz + 0.006))
    for z_off, y_len, r_base in ((0.015, 0.042, 0.0084), (0.000, 0.047, 0.0088), (-0.015, 0.039, 0.0078)):
        f0 = knuckle + Vector((0.002 * x, 0.004, z_off))
        f1 = knuckle + Vector((-0.005 * x, -y_len * 0.54, z_off * 0.94 + 0.002))
        f2 = knuckle + Vector((-0.014 * x, -y_len, z_off * 0.86 + 0.002))
        add_curved_tube(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            [r_base, r_base * 0.85, r_base * 0.56],
            "fur",
            h_bone,
            sides=4,
            smooth=True,
        )

    th0 = (wx - x * 0.008, wy - 0.020, wz + 0.022)
    th1 = (wx - x * 0.016, wy - 0.040, wz + 0.034)
    th2 = (wx - x * 0.020, wy - 0.056, wz + 0.031)
    add_curved_tube(
        body,
        [th0, th1, th2],
        [0.0110, 0.0094, 0.0068],
        "fur",
        h_bone,
        sides=5,
        smooth=True,
    )


def leg(body: Body, side: str, x: int) -> None:
    """Sleek tailored slim-fit rockabilly trousers tapering smoothly down into razor-clean
    pointed Cuban-heel Chelsea boots grounded cleanly at y = 0.000."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    leg_skin = blend(
        (0.0, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.03, "hips"),
        soft=0.055,
    )

    leg_spine = [
        tuple(hip + Vector((0.0, 0.032, 0.0))),
        tuple(hip.lerp(knee, 0.35)),
        tuple(hip.lerp(knee, 0.72)),
        tuple(knee),
        tuple(knee.lerp(ankle, 0.36) + Vector((0.0, 0.0, -0.005))),
        tuple(knee.lerp(ankle, 0.76) + Vector((0.0, 0.0, -0.003))),
        tuple(ankle + Vector((0.0, 0.012, 0.0))),
    ]
    leg_radii = [
        (0.064, 0.068),
        (0.059, 0.063),
        (0.051, 0.055),
        (0.047, 0.050),
        (0.045, 0.048),
        (0.039, 0.042),
        (0.037, 0.040),
    ]
    add_curved_tube(body, leg_spine, leg_radii, "trousers", leg_skin, sides=8, smooth=True)

    # Sleek Chelsea boot shaft rising cleanly inside the slim trouser hem
    ax, ay, az = ankle
    add_curved_tube(
        body,
        [(ax, ay + 0.022, az), (ax, ay - 0.015, az + 0.002), (ax, 0.038, az + 0.008)],
        [(0.033, 0.037), (0.034, 0.040), (0.037, 0.045)],
        "shoes",
        blend((0.0, foot_b), (ay - 0.005, shin_b), soft=0.025),
        sides=8,
        smooth=True,
    )
    # Subtle Chelsea boot elastic side-gusset panel seated flush on the outer boot ankle
    add_ellipsoid(
        body,
        (ax + x * 0.0315, 0.064, az + 0.004),
        (0.0024, 0.016, 0.011),
        "jacket",
        foot_b,
        u_segs=6,
        v_segs=3,
    )

    # Razor-clean pointed rockabilly Chelsea boot vamp & counter
    boot_stations = [
        (az - 0.050, 0.017, 0.064, 0.026),
        (az - 0.028, 0.016, 0.072, 0.035),
        (az + 0.014, 0.017, 0.073, 0.038),
        (az + 0.066, 0.013, 0.059, 0.039),
        (az + 0.118, 0.013, 0.044, 0.032),
        (az + 0.164, 0.013, 0.030, 0.018),
        (az + 0.188, 0.014, 0.022, 0.008),
    ]
    boot_rings: list[list[Point]] = []
    segs = 8
    for z, yb, yt, hw in boot_stations:
        ym = 0.5 * (yb + yt)
        hh = 0.5 * (yt - yb)
        ring_pts = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            vx = hw * ca
            vy = yb + hh * 0.25 * (1.0 + sa) if sa < 0 else ym + hh * sa
            ring_pts.append((ax + vx, vy, z))
        boot_rings.append(ring_pts)

    add_loft(
        body,
        boot_rings,
        "shoes",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_start=(ax, 0.040, az - 0.055),
        pole_end=(ax, 0.018, az + 0.197),
        smooth=True,
    )

    # Solid welt outsole grounded cleanly at y = 0.000 (both caps closed -> zero hollow sliver!)
    sole_stations = [
        (az + 0.016, 0.005, 0.016, 0.035),
        (az + 0.068, 0.000, 0.014, 0.040),
        (az + 0.120, 0.000, 0.014, 0.034),
        (az + 0.166, 0.000, 0.014, 0.020),
        (az + 0.190, 0.003, 0.015, 0.009),
    ]
    sole_rings = [
        add_rounded_rect_ring((ax, 0.5 * (yb + yt), z), hw, 0.5 * (yt - yb), corner_exp=3.0, segs=6, plane="xy")
        for z, yb, yt, hw in sole_stations
    ]
    add_loft(
        body,
        sole_rings,
        "shoe-sole",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_end=(ax, 0.009, az + 0.198),
        smooth=False,
    )

    # Solid stacked Cuban boot heel flush under rear counter (zero hollow notch!)
    heel_stations = [
        (az - 0.048, 0.000, 0.019, 0.027),
        (az - 0.028, 0.000, 0.019, 0.035),
        (az - 0.006, 0.000, 0.019, 0.035),
    ]
    heel_rings = [
        add_rounded_rect_ring((ax, 0.5 * (yb + yt), z), hw, 0.5 * (yt - yb), corner_exp=3.0, segs=6, plane="xy")
        for z, yb, yt, hw in heel_stations
    ]
    add_loft(body, heel_rings, "shoe-sole", foot_b, cap_start=True, cap_end=True, smooth=False)

    # Subtle antique brass side buckle stud on Chelsea boot
    add_ellipsoid(
        body,
        (ax + x * 0.036, 0.052, az + 0.004),
        (0.0028, 0.0046, 0.0060),
        "hardware",
        foot_b,
        u_segs=6,
        v_segs=2,
    )


def _bezier(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    u = 1.0 - t
    return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3


def tail(body: Body) -> None:
    """Proud, sleek single-mesh hound tail curving smoothly out and upward from under the back hem
    of the leather jacket (cleanly above his swinging hands in all poses), tipped seamlessly in
    rich mahogany matching his drop ears."""
    t0, t1, t2, t3 = (Vector(p) for p in TAIL)
    tail_skin = blend(
        (-0.26, "tail_3"),
        (t2.z, "tail_2"),
        (t1.z, "tail_1"),
        (t0.z - 0.01, "hips"),
        axis=2,
        soft=0.038,
    )
    b0 = Vector((0.000, 0.720, -0.074))
    b1 = Vector((0.008, 0.710, -0.158))
    b2 = Vector((0.022, 0.758, -0.228))
    b3 = Vector((0.038, 0.862, -0.252))

    ts = (0.00, 0.16, 0.32, 0.48, 0.62, 0.75, 0.88, 1.00)
    tail_pts = [tuple(_bezier(b0, b1, b2, b3, t)) for t in ts]
    tail_rads = [0.023, 0.024, 0.022, 0.020, 0.0178, 0.0145, 0.0092, 0.0026]
    add_curved_tube(
        body,
        tail_pts,
        tail_rads,
        "fur",
        tail_skin,
        sides=7,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
        row_parts={4: "ears", 5: "ears", 6: "ears"},
    )


def smug(rig) -> None:
    """The `smug` expression: he leans back slightly, plants his right paw squarely on his hip,
    cocks his head and looks down his nose."""
    pose = {
        **REST_ARMS,
        "spine": {"turn": (-3, 0, 0)},
        "chest": {"turn": (-4, 6, 0)},
        "head": {"turn": (-10, 14, 5)},
        "upper_arm_r": {"turn": (8, 0, -28)},
        "forearm_r": {"turn": (-12, 0, 82)},
        "hand_r": {"turn": (0, 8, -22)},
        "ear_l": {"turn": (0, 0, 6)},
        "tail_2": {"turn": (4, 0, 8)},
        "tail_3": {"turn": (6, 0, 12)},
    }
    rig.clip("smug", {0: REST_ARMS, 8: pose, 20: pose, 28: REST_ARMS})


def build_mouth_open(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Builds the rival's `face_mouth_open` node, parented to the `head` bone and centred on the
    front of his hound muzzle. Modelled at normal open-mouth 'ah' size; the engine hides it while
    shut and scales it up to 1.6x while talking (docs/ARCHITECTURE.md §8)."""
    center = (0.0, 1.326, 0.2206)
    rx = 0.0235
    ry_top = 0.0100
    ry_bot = 0.0155
    segs = 14

    def outline(scale: float) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            lx = scale * rx * ca
            if sa >= 0.0:
                # Crisp slightly flat upper lip matching the beveled hound muzzle
                ly = scale * ry_top * (sa ** 0.72)
            else:
                ly = -scale * ry_bot * ((-sa) ** 0.90)
            pts.append((lx, ly))
        return pts

    def front_z(lx: float, ly: float) -> float:
        # Matches the muzzle's front vertical slope, lower chin tuck, and horizontal curve,
        # clearing the smirk tube cleanly at the center without protruding in side profile.
        if ly < 0.0:
            y_curve = -0.0064 * ((ly / ry_bot) ** 2)
        else:
            y_curve = -0.0024 * ((ly / ry_top) ** 2)
        return 0.0024 + 0.42 * ly + y_curve - 0.0074 * ((lx / rx) ** 2)

    bm = bmesh.new()
    inner_ring = [bm.verts.new(blender((lx, ly, front_z(lx, ly)))) for lx, ly in outline(0.78)]
    rim_ring = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.0014))) for lx, ly in outline(1.0)]
    back_ring = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.018))) for lx, ly in outline(0.85)]
    front_pole = bm.verts.new(blender((0.0, 0.0, 0.0024)))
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


def _box(body: Body, centre: Point, half: Point, part: str, skin: Skin | None) -> None:
    """An axis-aligned box part, `half` its half sizes."""
    cx, cy, cz = centre
    hx, hy, hz = half
    body.hull(
        [(cx + sx * hx, cy + sy * hy, cz + sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
        part,
        skin,
    )


def stall_key(body: Body) -> None:
    """The padlock's key on a brass chain round his neck (`worn_stall-key`, Act 3): the chain runs
    over the shirt's crewneck and down into the open V of the jacket, where the key hangs bow up on
    the cream shirt, big enough to read from across the Holding Pen and in a zoom on him."""
    skin = blend((0.0, "chest"), (1.24, "neck"), soft=0.03)
    front = 0.138  # just proud of the shirt and the jacket's chest, so nothing pokes through
    bow_y = 1.122
    # The chain: from the back of the neck round both sides and down to the bow's ring.
    for side in (-1, 1):
        chain = [
            (0.0, 1.256, -0.070),
            (side * 0.050, 1.254, -0.058),
            (side * 0.074, 1.248, -0.012),
            (side * 0.070, 1.240, 0.042),
            (side * 0.048, 1.205, 0.098),
            (side * 0.024, 1.165, 0.128),
            (side * 0.008, bow_y + 0.026, front),
        ]
        add_curved_tube(body, chain, [0.0055] * len(chain), "brass-warm", skin, sides=5, smooth=True)
    # The bow: a fat ring facing out, the chain through its top.
    ring = [
        (0.024 * math.sin(a), bow_y + 0.024 * math.cos(a), front)
        for a in (2 * math.pi * i / 12 for i in range(13))
    ]
    add_curved_tube(
        body, ring, [(0.0075, 0.0050)] * len(ring), "brass", "chest", sides=6, cap_start=False, cap_end=False,
        up_hint=(0.0, 0.0, 1.0),
    )
    # Collar, blade and the bit's teeth, hanging straight down.
    _box(body, (0.0, bow_y - 0.031, front), (0.0105, 0.0050, 0.0050), "brass-deep", "chest")
    _box(body, (0.0, bow_y - 0.072, front), (0.0058, 0.0380, 0.0040), "brass", "chest")
    _box(body, (0.0120, bow_y - 0.094, front), (0.0070, 0.0060, 0.0036), "brass-warm", "chest")
    _box(body, (0.0100, bow_y - 0.1135, front), (0.0050, 0.0055, 0.0036), "brass-warm", "chest")


def talk_preview(rig, mouth_open: bpy.types.Object, folder: str) -> None:
    """Renders `talk.png`: face close-up side by side, mouth shut (hidden) and open (1.6x scale)
    from `cam_main`'s front-slightly-above angle."""
    from lib.preview import camera, render

    rig.play(bpy.data.actions["idle"], 0)
    bpy.context.view_layer.update()
    look = blender((0.0, 1.39, 0.08))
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
    rig = armature("rival", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("rival-body", rig.object)
    mouth_open = build_mouth_open(rig, materials)
    # The Act 3 stall key round his neck: drawn only where a hotspot says he wears it (schema 1.96).
    worn = Body({part: material(part, hex_colour) for part, hex_colour in STALL_KEY.items()})
    stall_key(worn)
    worn = worn.finish("worn_stall-key", rig.object)
    worn.hide_render = True
    anchors(rig, BIPED)
    style = Style(stride=1.1, knee=0.9, head=(-6, 12, 0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    smug(rig)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        mouth_open.hide_render = True
        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="music-shop",
            clips=("idle", "talk", "walk", "smug"),
            entity="rival",
        )
        talk_preview(rig, mouth_open, os.path.abspath(args.previews))
        # Act 3: the stall key round his neck, a turnaround and a talk.
        from lib.preview import frames, turnaround

        worn.hide_render = False
        folder = os.path.join(os.path.abspath(args.previews), "stall-key")
        os.makedirs(folder, exist_ok=True)
        rig.play(bpy.data.actions["idle"], 0)
        turnaround(rig.object, folder, HEIGHT)
        frames(rig, folder, HEIGHT, "talk")
        worn.hide_render = True


main()
