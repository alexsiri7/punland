"""One of the Three Crows, the one model all three share (Sheryl Caw among them): a crow perched
on a bar stool behind the bar, hunched, its chin up over an angular beak, judging. The pub's
reference art (docs/design/rooms/pub.svg, `#sheryl-caw`) is the reference: a thin stool with a red
cushion, a body widening to the folded wings, a pointed head, gold eyes and beak, one crest
feather. About 1.15 m from the stool's foot to the tip of the crest.

    blender -b --factory-startup --python art/blender/crow.py -- \\
        --out frontend/public/models/characters/crow.glb \\
        [--previews docs/screenshots/blender/crow]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, its left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, Rig, Skin, blend, blender, gltf
from lib.clips import Style, clips, perched_sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette from docs/design/STYLE.md, frontend/src/presentation/theme.ts, and pub.svg,
# harmonized with the bartender so all crows of The Three Crows belong to one cohesive cast.
COLOURS = {
    "feathers": "#3A3C46",        # STYLE.md Slot edge: rich midnight-slate crow plumage
    "plumage-sheen": "#4A4A5E",   # STYLE.md Skyline: subtle cool dusk sheen on layered wing coverts
    "flight-feathers": "#2E3A52", # STYLE.md Dusk blue: iridescent crow primaries & tail
    "eyelids": "#26272E",         # STYLE.md Slot: darkest local plumage for heavy judging lids
    "brows": "#26272E",           # face.ts: sculpted skeptical crow brows
    "beak": "#E3C58A",            # STYLE.md Sign gold: upper mandible (pub.svg)
    "beak-lower": "#C99A54",      # STYLE.md Lamp amber: lower mandible
    "mouth": "#141218",           # STYLE.md Cast shadow: dark open beak interior (`face.ts`)
    "eyes": "#E3C58A",            # STYLE.md Sign gold: luminous golden judging crow eyes (pub.svg)
    "pupils": "#16161A",          # pub.svg: dark ink pupils & beak line
    "eye-shine": "#FFE3A0",       # STYLE.md Bulb: warm upper-left catchlight
    "legs": "#C99A54",            # STYLE.md Lamp amber: avian shanks & toes
    "claws": "#2A1C1A",           # STYLE.md Ink: dark keratin talons
    "stool": "#3A3C46",           # STYLE.md Slot edge: cast-iron bar stool pedestal & column
    "stool-trim": "#26272E",      # STYLE.md Slot: darker iron swivel collar & footrest hub
    "brass": "#C99A54",           # STYLE.md Lamp amber: brass footrest ring & upholstery studs
    "stool-cushion": "#C8483B",   # STYLE.md Poster red: plush crimson leather barstool cushion
    "cushion-piping": "#8A3A30",  # pub.svg crimson shade: leather piping welt & lower band
}

#: Metres, from the stool's foot to the tip of the crest; the registry's `height` for
#: character/crow.
HEIGHT = 1.15

#: The cushion's top, where the crow sits.
SEAT = 0.60

#: The tail's joints, emerging smoothly from the rump above the cushion and sweeping cleanly behind.
TAIL = [
    (0.0, 0.654, -0.108),
    (0.0, 0.580, -0.190),
    (0.0, 0.484, -0.270),
]

# Perched: hips sit warmly on the crimson cushion, short shanks carry three curved toes gripping
# its rounded front rim. Folded wings hug the hunched flanks seamlessly (zero armpit gap) and
# sweep cleanly above the cushion rim — sleek at rest and expressive when lifted forward in `talk`.
BIPED = Biped(
    spine=(
        (0.0, 0.625, -0.015),  # hips
        (0.0, 0.702, -0.005),  # spine
        (0.0, 0.788, 0.018),   # chest
        (0.0, 0.874, 0.042),   # neck
        (0.0, 0.928, 0.054),   # head
        (0.0, 1.072, 0.046),   # crown
    ),
    arm=(
        (0.098, 0.842, 0.000),  # shoulder nested smoothly into hunched mantle
        (0.136, 0.760, -0.022), # elbow hugging flank in continuous smooth folded-wing arc
        (0.128, 0.690, -0.046), # wrist tucked cleanly above rear cushion rim
        (0.108, 0.614, -0.106), # primary wingtips resting cleanly above crimson cushion piping
    ),
    leg=(
        (0.056, 0.652, 0.032),  # hip inside lower belly feathers
        (0.056, 0.640, 0.074),  # knee tucked forward
        (0.056, 0.618, 0.106),  # ankle resting cleanly on cushion shoulder
        (0.056, SEAT, 0.152),   # toe tip gripping rim
    ),
    back=(0.0, 0.77, -0.14),
    tail=tuple(TAIL),
    hand=(0.118, 0.652, -0.075),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.05)

# Unified seamless body + hunched mantle + smooth nape + sculpted corvid head:
# (y, half_width, front_z, back_z) — one smooth continuous loft, zero neck seam.
BODY_HEAD_PROFILE = [
    (0.596, 0.104, 0.084, -0.094),  # cozy perched underbelly settled smoothly on cushion dome
    (0.626, 0.131, 0.113, -0.122),  # plump lower belly & rump swell
    (0.676, 0.142, 0.126, -0.128),  # fullest perched body behind folded wings
    (0.736, 0.138, 0.130, -0.118),  # proud puffed-out crow breast
    (0.796, 0.125, 0.125, -0.100),  # hunched upper back sloping forward
    (0.846, 0.104, 0.115, -0.074),  # feathered mantle collar
    (0.886, 0.082, 0.108, -0.050),  # tucked avian neck base
    (0.916, 0.080, 0.115, -0.044),  # smooth continuous nape curve
    (0.946, 0.090, 0.131, -0.050),  # soft lower cheek & occiput flare
    (0.978, 0.098, 0.140, -0.055),  # full sculpted cheeks & rounded occiput
    (1.010, 0.094, 0.132, -0.049),  # proud corvid brow & broad temples
    (1.040, 0.075, 0.110, -0.030),  # tapered stylish forehead & crown slope
    (1.068, 0.045, 0.078, -0.002),  # peaked corvid crown cap (pub.svg silhouette)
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
    band_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth closed tube through `rings` (each ring having equal length `n >= 3`).
    Optional `band_parts` maps band index `i` (0..len(rings)-2) to a contrast material part name."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    overrides: list[tuple[bmesh.types.BMFace, str]] = []

    for b_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        b_part = band_parts.get(b_idx, part) if band_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                faces.append(f)
                if b_part != part:
                    overrides.append((f, b_part))
            except ValueError:
                pass

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        start_part = band_parts.get(-1, part) if band_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
                faces.append(f)
                if start_part != part:
                    overrides.append((f, start_part))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        end_part = band_parts.get(len(rings) - 1, part) if band_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
                faces.append(f)
                if end_part != part:
                    overrides.append((f, end_part))
            except ValueError:
                pass

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, b_part in overrides:
        f.material_index = _ensure_slot(body, b_part)
    return faces


def add_lathe(
    body: Body,
    profile: Sequence[tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    segs: int = 16,
    center_xz: tuple[float, float] = (0.0, 0.0),
    cap_start: bool = True,
    cap_end: bool = True,
    pole_start_y: float | None = None,
    pole_end_y: float | None = None,
    smooth: bool = True,
    band_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Revolves a (y, radius) profile around vertical axis `(cx, cz)`."""
    cx, cz = center_xz
    rings = [
        [
            (cx + r * math.cos(2 * math.pi * i / segs), y, cz + r * math.sin(2 * math.pi * i / segs))
            for i in range(segs)
        ]
        for y, r in profile
    ]
    p_start = (cx, pole_start_y if pole_start_y is not None else profile[0][0], cz)
    p_end = (cx, pole_end_y if pole_end_y is not None else profile[-1][0], cz)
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
        band_parts=band_parts,
    )


def add_torus(
    body: Body,
    center: Point,
    major_r: float,
    minor_r: float,
    part: str,
    skin: Skin | None,
    *,
    major_segs: int = 18,
    minor_segs: int = 6,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Horizontal torus ring centered at `center` (for barstool footrest ring & piping)."""
    cx, cy, cz = center
    bm = body.bm
    v_rings: list[list[bmesh.types.BMVert]] = []
    for i in range(major_segs):
        theta = 2 * math.pi * i / major_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring_v = []
        for j in range(minor_segs):
            phi = 2 * math.pi * j / minor_segs
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            p = (cx + r * ct, cy + minor_r * sp, cz + r * st)
            ring_v.append(bm.verts.new(blender(p)))
        v_rings.append(ring_v)

    faces: list[bmesh.types.BMFace] = []
    for i in range(major_segs):
        inext = (i + 1) % major_segs
        for j in range(minor_segs):
            jnext = (j + 1) % minor_segs
            faces.append(
                bm.faces.new(
                    (v_rings[i][j], v_rings[inext][j], v_rings[inext][jnext], v_rings[i][jnext])
                )
            )
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)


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
    """Watertight solid thin shell between outer and inner (rows x cols) grids."""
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


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 10,
    v_segs: int = 5,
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

    return add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_feather_blade(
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
    root_taper: bool = False,
    tip_extend: float = 0.009,
) -> list[bmesh.types.BMFace]:
    """Sculpts a tapered, lenticular-section curved bird feather along `spine`."""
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
        tuple(pts[0] - (pts[1] - pts[0]).normalized() * 0.010) if root_taper else None
    )
    tip = pts[-1] + (pts[-1] - pts[-2]).normalized() * tip_extend
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=start_pole,
        pole_end=tuple(tip),
        smooth=smooth,
    )


def sample_body_profile(y: float) -> tuple[float, float, float]:
    """Smoothly interpolates (half_width, front_z, back_z) along the unified body/head loft."""
    if y <= BODY_HEAD_PROFILE[0][0]:
        _, w, fz, bz = BODY_HEAD_PROFILE[0]
        return w, fz, bz
    if y >= BODY_HEAD_PROFILE[-1][0]:
        _, w, fz, bz = BODY_HEAD_PROFILE[-1]
        return w, fz, bz
    for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(
        BODY_HEAD_PROFILE, BODY_HEAD_PROFILE[1:], strict=False
    ):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t)
            return w0 + (w1 - w0) * t, f0 + (f1 - f0) * t, b0 + (b1 - b0) * t
    _, w, fz, bz = BODY_HEAD_PROFILE[-1]
    return w, fz, bz


def body_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the rounded crow body at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz = sample_body_profile(y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    return ((w + offset) * s, y, cz + (rz + offset) * c)


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    stool(body)
    body_and_head(body)
    neck_hackles(body)
    beak(body)
    eyes_and_brows(body)
    crest(body)
    for side, x in SIDES.items():
        wing(body, side, x)
        leg(body, side, x)
    tail(body)


def stool(body: Body) -> None:
    """Classic pub bar stool: stepped cast-iron pedestal base flat at y = 0, turned metal
    column with brass accent collars, smoothly arched 4-spoke brass footrest ring, dark iron
    swivel seat pan, and a plump domed crimson leather cushion with welt piping and brass tacks."""
    # 1. Weighted cast-iron stepped bell base + turned pedestal shaft + swivel pan
    column_profile = [
        (0.000, 0.146),  # flat resting rim on floor (y = 0)
        (0.010, 0.147),  # crisp beveled foot lip
        (0.022, 0.135),  # stepped base ledge
        (0.042, 0.090),  # smooth curved bell dome
        (0.058, 0.042),  # base collar flare
        (0.068, 0.032),  # lower brass accent ring (band 5: brass)
        (0.078, 0.032),  # brass accent upper lip
        (0.086, 0.023),  # lower shaft
        (0.155, 0.021),  # below footrest hub
        (0.165, 0.033),  # footrest spider hub lower bevel (band 9: stool-trim)
        (0.188, 0.033),  # footrest spider hub upper bevel (band 10: stool-trim)
        (0.198, 0.020),  # above footrest hub
        (0.492, 0.019),  # slender upper column
        (0.500, 0.027),  # crisp machined brass swivel collar (band 13: brass)
        (0.511, 0.027),  # brass collar upper edge
        (0.518, 0.025),  # swivel neck (band 15: stool-trim)
        (0.530, 0.072),  # flared under-seat spider mount (band 16: stool-trim)
        (0.543, 0.128),  # seat pan underside
    ]
    add_lathe(
        body,
        column_profile,
        "stool",
        "root",
        segs=14,
        pole_start_y=0.0,
        pole_end_y=0.548,
        smooth=True,
        band_parts={
            5: "brass",
            9: "stool-trim",
            10: "stool-trim",
            13: "brass",
            15: "stool-trim",
            16: "stool-trim",
        },
    )

    # 2. Circular brass footrest ring + 4 smoothly forged curved cast-iron bracket spokes
    footrest_y = 0.215
    footrest_r = 0.118
    add_torus(
        body,
        (0.0, footrest_y, 0.0),
        footrest_r,
        0.0085,
        "brass",
        "root",
        major_segs=18,
        minor_segs=6,
        smooth=True,
    )
    for i in range(4):
        ang = math.radians(45.0 + 90.0 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        add_curved_tube(
            body,
            [
                (0.025 * ca, 0.175, 0.025 * sa),
                (0.058 * ca, 0.177, 0.058 * sa),
                (0.092 * ca, 0.192, 0.092 * sa),
                ((footrest_r - 0.003) * ca, footrest_y - 0.002, (footrest_r - 0.003) * sa),
            ],
            [0.0074, 0.0068, 0.0064, 0.0060],
            "stool",
            "root",
            sides=5,
            up_hint=(0.0, 1.0, 0.0),
        )

    # 3. Plush domed crimson leather barstool cushion with lower crimson skirt & welt piping
    cushion_profile = [
        (0.539, 0.126),  # tucked underside lip
        (0.545, 0.141),  # lower leather skirt band (band 1: cushion-piping)
        (0.556, 0.146),  # skirt transition
        (0.576, 0.148),  # plump side swell
        (0.591, 0.143),  # upper shoulder curve
        (0.599, 0.126),  # plush top cushion bevel
        (0.604, 0.088),  # soft domed seat top
    ]
    add_lathe(
        body,
        cushion_profile,
        "stool-cushion",
        "root",
        segs=18,
        pole_start_y=0.537,
        pole_end_y=0.606,
        smooth=True,
        band_parts={0: "cushion-piping", 1: "cushion-piping"},
    )

    # Tailored leather welt piping ring crowning the cushion's rounded shoulder
    add_torus(
        body,
        (0.0, 0.593, 0.0),
        0.142,
        0.0046,
        "cushion-piping",
        "root",
        major_segs=16,
        minor_segs=5,
        smooth=True,
    )

    # Ring of crisp vintage brass upholstery studs along the lower cushion skirt
    n_studs = 10
    for i in range(n_studs):
        ang = 2 * math.pi * i / n_studs + math.pi / n_studs
        sx = 0.1465 * math.cos(ang)
        sz = 0.1465 * math.sin(ang)
        add_ellipsoid(
            body,
            (sx, 0.556, sz),
            (0.0050, 0.0050, 0.0050),
            "brass",
            "root",
            u_segs=5,
            v_segs=3,
        )


def body_and_head(body: Body) -> None:
    """Single seamless continuous loft from perched underbelly through proud puffed chest,
    hunched upper back, tucked crow neck, rounded cheeks, and stylishly peaked crown."""
    segs = 16
    rings = [
        [body_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in BODY_HEAD_PROFILE
    ]

    full_skin = blend(
        (0.0, "hips"),
        (BIPED.spine[1][1], "spine"),
        (BIPED.spine[2][1], "chest"),
        (0.868, "neck"),
        (0.932, "head"),
        soft=0.042,
    )
    add_loft(
        body,
        rings,
        "feathers",
        full_skin,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.588, -0.006),
        pole_end=(0.0, 1.080, 0.042),
        smooth=True,
    )


def neck_hackles(body: Body) -> None:
    """Cohesive, organically staggered corvid throat ruff in primary plumage — adds crisp
    feathered texture and painterly toon-shading creases right below the chin."""
    hackle_skin = blend((0.0, "chest"), (0.885, "neck"), (0.940, "head"), soft=0.035)
    front_specs = [
        (-56.0, 0.886, 0.046),
        (-36.0, 0.892, 0.052),
        (-18.0, 0.896, 0.057),
        (0.0, 0.898, 0.060),
        (18.0, 0.896, 0.057),
        (36.0, 0.892, 0.052),
        (56.0, 0.886, 0.046),
    ]
    for deg, y_top, drop in front_specs:
        ang = math.radians(deg)
        p0 = body_surface_point(y_top, ang, -0.004)
        p1 = body_surface_point(y_top - drop * 0.52, ang, 0.0055)
        p2 = body_surface_point(y_top - drop, ang, 0.0020)
        add_feather_blade(
            body,
            [p0, p1, p2],
            widths=[0.015, 0.019, 0.007],
            thicknesses=[0.0042, 0.0052, 0.0022],
            normal_dir=(math.sin(ang), 0.14, math.cos(ang)),
            part="feathers",
            skin=hackle_skin,
            sides=4,
            smooth=True,
            root_taper=True,
            tip_extend=0.005,
        )


#: Hinge of the lower beak (`jaw` node origin), tucked inside the cheek near the beak base.
JAW_HINGE: Point = (0.0, 0.942, 0.125)
#: Origin of `face_mouth_open`, near the beak's throat/roof so uniform scaling tracks the jaw.
MOUTH_OPEN_CENTER: Point = (0.0, 0.940, 0.155)


def beak(body: Body) -> None:
    """Upper half of the corvid beak on the main body: arched Sign Gold upper mandible,
    feathered nasal cere, and crisp tucked dark mouth seam. The lower mandible is a separate
    hinged `jaw` node so `three3d/face.ts` can flap the beak open when speaking."""
    upper_stations = [
        (0.114, 0.998, 0.948, 0.038),
        (0.146, 0.996, 0.948, 0.032),
        (0.184, 0.990, 0.949, 0.023),
        (0.222, 0.980, 0.950, 0.0145),
        (0.256, 0.965, 0.947, 0.0075),
        (0.278, 0.950, 0.943, 0.0030),
    ]
    u_rings: list[list[Point]] = []
    for z, yt, yb, hw in upper_stations:
        ym = 0.5 * (yt + yb)
        hh = 0.5 * (yt - yb)
        u_rings.append([
            (0.0, yt, z),
            (hw * 0.54, yt - hh * 0.24, z),
            (hw, ym - hh * 0.10, z),
            (hw * 0.72, yb, z),
            (0.0, yb - hh * 0.04, z),
            (-hw * 0.72, yb, z),
            (-hw, ym - hh * 0.10, z),
            (-hw * 0.54, yt - hh * 0.24, z),
        ])

    add_loft(
        body,
        u_rings,
        "beak",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 0.937, 0.289),
        smooth=True,
    )

    # Small feathered nasal cere blending upper beak seamlessly into forehead
    add_ellipsoid(
        body,
        (0.0, 0.995, 0.144),
        (0.018, 0.0070, 0.016),
        "feathers",
        "head",
        u_segs=8,
        v_segs=4,
        rot_xyz=(14.0, 0.0, 0.0),
    )

    # Crisp dark mouth seam tucked neatly inside the beak corners
    seam_pts = [
        (-0.023, 0.948, 0.144),
        (-0.017, 0.949, 0.196),
        (0.0, 0.945, 0.264),
        (0.017, 0.949, 0.196),
        (0.023, 0.948, 0.144),
    ]
    add_curved_tube(
        body,
        seam_pts,
        [0.0022, 0.0022, 0.0016, 0.0022, 0.0022],
        "claws",
        "head",
        sides=4,
    )


def _finish_head_node(
    part_body: Body, name: str, rig: Rig, origin: Point
) -> bpy.types.Object:
    """Finishes `part_body` as a standalone mesh named `name` parented to the `head` bone
    (like `anchor_head`), with its local origin at glTF `origin` and world-aligned axes."""
    shift = blender(origin)
    for v in part_body.bm.verts:
        v.co -= shift
    obj = part_body.finish(name)
    obj.parent = rig.object
    obj.parent_type = "BONE"
    obj.parent_bone = "head"
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(shift)
    return obj


def build_jaw(rig: Rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Lower beak (`jaw` node): 8-sided Lamp Amber mandible whose origin is at `JAW_HINGE`
    so rotating about local +X (+0.35 rad) swings the beak cleanly open."""
    jaw_body = Body(materials)
    lower_stations = [
        (0.106, 0.947, 0.930, 0.023),
        (0.146, 0.946, 0.932, 0.0185),
        (0.184, 0.947, 0.935, 0.0132),
        (0.220, 0.947, 0.938, 0.0080),
        (0.250, 0.944, 0.940, 0.0038),
        (0.265, 0.942, 0.940, 0.0018),
    ]
    l_rings: list[list[Point]] = []
    for z, yt, yb, hw in lower_stations:
        ym = 0.5 * (yt + yb)
        hh = 0.5 * (yt - yb)
        l_rings.append([
            (0.0, yt, z),
            (hw * 0.72, yt - hh * 0.10, z),
            (hw * 0.90, ym + hh * 0.05, z),
            (hw * 0.58, yb + hh * 0.18, z),
            (0.0, yb, z),
            (-hw * 0.58, yb + hh * 0.18, z),
            (-hw * 0.90, ym + hh * 0.05, z),
            (-hw * 0.72, yt - hh * 0.10, z),
        ])

    add_loft(
        jaw_body,
        l_rings,
        "beak-lower",
        None,
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 0.941, 0.272),
        smooth=True,
    )
    return _finish_head_node(jaw_body, "jaw", rig, JAW_HINGE)


def build_mouth_open(rig: Rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Dark open-mouth cavity (`face_mouth_open` node, material `mouth`) inside the beak.
    Modelled at normal open-mouth 'ah' (1.0x) so at widest talk (1.6x scale, jaw at +0.35 rad)
    it fills the dark beak gape without poking out the sides, roof or chin."""
    mouth_body = Body(materials)
    cx, cy, cz = MOUTH_OPEN_CENTER
    inv = 1.0 / 1.6

    def at_rest(p: Point) -> Point:
        return (cx + (p[0] - cx) * inv, cy + (p[1] - cy) * inv, cz + (p[2] - cz) * inv)

    # Target max-open (1.6x) cavity stations fitted between upper beak and +0.35 rad jaw:
    # (z, y_top, y_bot, hw_top, hw_bot)
    max_stations = [
        (0.126, 0.952, 0.928, 0.023, 0.017),
        (0.156, 0.951, 0.925, 0.019, 0.014),
        (0.188, 0.950, 0.919, 0.0135, 0.010),
        (0.216, 0.948, 0.911, 0.0080, 0.0060),
        (0.236, 0.944, 0.905, 0.0032, 0.0024),
    ]
    m_rings: list[list[Point]] = []
    for z, yt, yb, hwt, hwb in max_stations:
        ym = 0.5 * (yt + yb)
        hwm = 0.5 * (hwt + hwb)
        ring_max = [
            (0.0, yt, z),
            (hwt * 0.72, yt - (yt - ym) * 0.18, z),
            (hwm, ym, z),
            (hwb * 0.72, yb + (ym - yb) * 0.18, z),
            (0.0, yb, z),
            (-hwb * 0.72, yb + (ym - yb) * 0.18, z),
            (-hwm, ym, z),
            (-hwt * 0.72, yt - (yt - ym) * 0.18, z),
        ]
        m_rings.append([at_rest(p) for p in ring_max])

    add_loft(
        mouth_body,
        m_rings,
        "mouth",
        None,
        cap_start=True,
        cap_end=True,
        pole_end=at_rest((0.0, 0.924, 0.244)),
        smooth=True,
    )
    obj = _finish_head_node(mouth_body, "face_mouth_open", rig, MOUTH_OPEN_CENTER)
    obj.hide_render = True
    return obj


def eyes_and_brows(body: Body) -> None:
    """Signature Three Crows expression: luminous Sign Gold eyes half-shut beneath heavy,
    flat-cut judging lids that cleanly seal both top and bottom rims, sharp ink pupils with
    warm catchlights, and sleek flush brows tuned to read crisply even at pub camera scale."""
    for x in SIDES.values():
        ex, ey, ez = x * 0.048, 0.998, 0.114
        yaw = x * 24.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # 1. Sculpted luminous Sign Gold eye globe (sealed cleanly between upper & lower rims)
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0244, 0.0212, 0.0156),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        # 2. Sharp dark pupil peeking boldly from beneath the heavy judging upper lid
        p_center = eye_c + tx_vec * (-x * 0.0020) + up_vec * (-0.0018) + fwd_vec * 0.0136
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0108, 0.0110, 0.0046),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        # 3. Crisp warm upper-left catchlight positioned right below lid edge
        c_center = p_center + tx_vec * (-0.0038) + up_vec * 0.0022 + fwd_vec * 0.0035
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0035, 0.0035, 0.0022),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=4,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        # 4. Heavy flat-cut judging upper eyelid fully capping the upper eyeball & tucking into skull
        lid_outer: list[list[Point]] = []
        lid_inner: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                inward = -u * x
                edge_y = 0.0070 - 0.0030 * inward - 0.0024 * (u * u)
                top_y = 0.0260 - 0.0042 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0274 * (1.0 - 0.10 * row_t)
                dome_r2 = (lx / 0.0288) ** 2 + (ly / 0.0278) ** 2
                lz_surf = 0.0174 * math.sqrt(max(0.04, 1.0 - min(0.96, dome_r2)))
                tuck_z = -0.0045 * (row_t ** 2)
                ro.append(
                    tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0040 + tuck_z))
                )
                ri.append(
                    tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0030 + tuck_z))
                )
            lid_outer.append(ro)
            lid_inner.append(ri)
        add_solid_sheet(body, lid_outer, lid_inner, "eyelids", "head", smooth=True)

        # 5. Clean lower lid rim sealing the bottom edge of the golden eye snugly into the cheek
        low_pts = []
        low_rads = []
        for u in (-0.98, -0.35, 0.35, 0.98):
            ly = -0.0185 + 0.0046 * (u * u)
            lx = u * 0.0242
            lz = 0.0138 * math.sqrt(max(0.14, 1.0 - 0.58 * u * u)) + 0.0022
            low_pts.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * lz))
            low_rads.append((0.0028 * (1.0 - 0.22 * u * u), 0.0032 * (1.0 - 0.22 * u * u)))
        add_curved_tube(body, low_pts, low_rads, "eyelids", "head", sides=4)

        # 6. Sleek sculpted skeptical brow ridge tucked cleanly along the upper eyelid crest
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            by = 0.0222 - 0.0040 * inward - 0.0046 * (u * u)
            bx = u * 0.0270
            bz = 0.0138 * math.sqrt(max(0.15, 1.0 - 0.58 * u * u)) + 0.0024
            brow_pts.append(tuple(eye_c + tx_vec * bx + up_vec * by + fwd_vec * bz))
            brow_rads.append((0.0034 * (1.0 - 0.28 * u * u), 0.0038 * (1.0 - 0.28 * u * u)))
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=4)


def crest(body: Body) -> None:
    """One bold, sleek, jauntily swept crow crest feather rising from the peaked crown
    to HEIGHT = 1.15 m with fuller sculpted body so it reads unmistakably even in scene-pub."""
    add_feather_blade(
        body,
        [
            (0.000, 1.058, 0.042),
            (0.008, 1.095, 0.024),
            (0.017, 1.128, -0.003),
            (0.025, 1.146, -0.036),
        ],
        widths=[0.020, 0.022, 0.015, 0.0045],
        thicknesses=[0.0080, 0.0075, 0.0052, 0.0022],
        normal_dir=(0.74, 0.22, 0.63),
        part="feathers",
        skin="head",
        sides=6,
        smooth=True,
        tip_extend=0.009,
    )


def wing(body: Body, side: str, x: int) -> None:
    """Plush folded crow wing hugging the hunched flanks seamlessly (zero armpit gap, smooth
    continuous outer teardrop contour) and sweeping cleanly at a balanced ~45-degree avian
    angle above the crimson cushion rim — crisp layered coverts with zero interpenetration,
    sleek in turnaround, and expressive when lifted in talk."""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    arm_skin = blend(
        (0.0, h_bone),
        (wrist.y - 0.018, f_bone),
        (elbow.y, u_bone),
        (shoulder.y + 0.015, "chest"),
        soft=0.045,
    )

    # 1. Smoothly contoured 7-station cambered wing blade hugging tightly into the torso flank
    s_top = shoulder + Vector((-0.032 * x, 0.038, 0.004))
    s_mid = shoulder.lerp(elbow, 0.44) + Vector((0.002 * x, 0.0, -0.003))
    e_hi = shoulder.lerp(elbow, 0.80) + Vector((0.005 * x, 0.0, -0.004))
    e_lo = elbow.lerp(wrist, 0.26) + Vector((0.006 * x, 0.0, -0.004))
    f_mid = elbow.lerp(wrist, 0.66) + Vector((0.004 * x, 0.0, -0.004))
    w_pt = wrist + Vector((0.000, -0.006, -0.006))

    wing_stations = [
        # (center, rx_inward, rx_outward, fz, bz) — fluid outer teardrop, sealed inner flank
        (s_top, 0.038, 0.028, 0.048, -0.056),
        (shoulder, 0.058, 0.041, 0.072, -0.088),
        (s_mid, 0.064, 0.043, 0.074, -0.095),
        (e_hi, 0.062, 0.040, 0.068, -0.096),
        (e_lo, 0.055, 0.035, 0.058, -0.092),
        (f_mid, 0.044, 0.028, 0.046, -0.080),
        (w_pt, 0.032, 0.021, 0.035, -0.064),
    ]

    wing_rings: list[list[Point]] = []
    segs = 10
    for center, rx_in, rx_out, fz, bz in wing_stations:
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        ring_pts = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            s, c = math.sin(ang), math.cos(ang)
            rx = rx_out if (s * x) >= 0 else rx_in
            taper_back = 0.54 + 0.46 * (0.5 * (c + 1.0))
            camber_x = 0.006 * x * (1.0 - c * c)
            ring_pts.append(
                (center.x + rx * taper_back * s + camber_x, center.y, center.z + cz + rz * c)
            )
        wing_rings.append(ring_pts)

    add_loft(
        body,
        wing_rings,
        "feathers",
        arm_skin,
        cap_start=True,
        cap_end=True,
        pole_start=tuple(s_top + Vector((-0.018 * x, 0.012, 0.0))),
        pole_end=tuple(w_pt + Vector((-0.006 * x, -0.012, -0.020))),
        smooth=True,
    )

    # 2. Cleanly seated shingled secondary covert feathers flowing smoothly along the wing's
    # outer contour (zero blade bleed-through in side view & zero bump in front/back views!)
    covert_specs = [
        # (z_off, drop, width, x0, xm, xt, z_sweep)
        (0.020, 0.060, 0.021, 0.028, 0.031, 0.022, -0.030),
        (-0.004, 0.064, 0.022, 0.030, 0.032, 0.022, -0.034),
        (-0.028, 0.061, 0.021, 0.028, 0.030, 0.019, -0.035),
        (-0.050, 0.054, 0.018, 0.024, 0.025, 0.015, -0.033),
    ]
    for z_off, drop, w_val, x0, xm, xt, z_sweep in covert_specs:
        p0 = elbow.lerp(wrist, 0.16) + Vector((x0 * x, 0.016, z_off))
        p1 = elbow.lerp(wrist, 0.56) + Vector((xm * x, 0.001, z_off + z_sweep * 0.48))
        p2 = elbow.lerp(wrist, 0.56) + Vector((xt * x, -drop * 0.52, z_off + z_sweep))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[w_val * 0.46, w_val, w_val * 0.46],
            thicknesses=[0.0042, 0.0068, 0.0032],
            normal_dir=(x * 0.94, 0.06, 0.24),
            part="plumage-sheen",
            skin=arm_skin,
            sides=4,
            smooth=True,
            root_taper=True,
            tip_extend=0.005,
        )

    # 3. Alula / thumb-feather on the leading edge of the folded wrist
    primary_skin = blend((0.0, h_bone), (wrist.y + 0.014, f_bone), soft=0.038)
    alula_base = wrist + Vector((0.012 * x, 0.022, 0.030))
    alula_mid = wrist + Vector((0.010 * x, -0.004, 0.030))
    alula_tip = wrist + Vector((0.001 * x, -0.028, 0.002))
    add_feather_blade(
        body,
        [tuple(alula_base), tuple(alula_mid), tuple(alula_tip)],
        widths=[0.014, 0.015, 0.0065],
        thicknesses=[0.005, 0.005, 0.0024],
        normal_dir=(x * 0.85, 0.05, 0.48),
        part="flight-feathers",
        skin=primary_skin,
        sides=4,
        smooth=True,
        tip_extend=0.005,
    )

    # 4. Five plush broad rounded-tip dusk-blue primary flight feathers sweeping cleanly above
    # the crimson cushion welt piping — lush in back view & expressive when lifted in `talk`!
    primaries = [
        # (z_root, z_tip_sweep, drop, width, x_layer, tip_tuck_x)
        (0.022, -0.048, 0.052, 0.021, 0.013, -0.010),
        (0.002, -0.062, 0.062, 0.022, 0.010, -0.016),
        (-0.016, -0.072, 0.070, 0.022, 0.006, -0.022),
        (-0.034, -0.074, 0.064, 0.021, 0.002, -0.025),
        (-0.050, -0.070, 0.055, 0.019, -0.002, -0.026),
    ]
    for z_root, z_tip, drop, w_val, x_layer, tuck_x in primaries:
        p0 = wrist + Vector((x_layer * x, 0.022, z_root))
        p1 = wrist + Vector(((x_layer + tuck_x * 0.35) * x, -drop * 0.45, z_root + z_tip * 0.48))
        p2 = wrist + Vector(((x_layer + tuck_x) * x, -drop, z_root + z_tip))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[w_val * 0.88, w_val, w_val * 0.50],
            thicknesses=[0.0075, 0.0068, 0.0036],
            normal_dir=(x * 0.78, 0.24, 0.56),
            part="flight-feathers",
            skin=primary_skin,
            sides=4,
            smooth=True,
            tip_extend=0.006,
        )


def leg(body: Body, side: str, x: int) -> None:
    """Perched avian legs: cozy feathered drumstick puffs peeking from under the belly,
    smooth amber shanks, and 3 articulated front toes + 1 rear toe with dark keratin claws
    gripping snugly over the rounded front edge of the crimson cushion."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    # 1. Plump feathered upper leg tucking smoothly into the belly feathers
    add_curved_tube(
        body,
        [tuple(hip), tuple(hip.lerp(knee, 0.55)), tuple(knee + Vector((0.0, -0.002, 0.006)))],
        [0.036, 0.028, 0.020],
        "feathers",
        thigh_b,
        sides=8,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 2. Smooth amber tarsus/shank reaching forward to the cushion edge
    add_curved_tube(
        body,
        [tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(ankle)],
        [0.013, 0.011, 0.012],
        "legs",
        shin_b,
        sides=8,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 3. Rounded ankle/foot pad sitting cleanly on the cushion shoulder
    ax, ay, az = ankle
    add_ellipsoid(
        body,
        (ax, ay - 0.004, az + 0.004),
        (0.015, 0.012, 0.015),
        "legs",
        foot_b,
        u_segs=6,
        v_segs=4,
    )

    # 4. Three curved front toes gripping gently down over the rounded crimson cushion rim
    for dx, reach, drop in ((-0.026, 0.044, 0.024), (0.0, 0.052, 0.028), (0.026, 0.044, 0.024)):
        t0 = Vector((ax + dx * 0.12, ay - 0.005, az + 0.006))
        t1 = Vector((ax + dx * 0.62, ay - 0.008, az + reach * 0.62))
        t2 = Vector((ax + dx, ay - drop, az + reach))
        add_curved_tube(
            body,
            [tuple(t0), tuple(t1), tuple(t2)],
            [0.0092, 0.0082, 0.0064],
            "legs",
            foot_b,
            sides=6,
            smooth=True,
            up_hint=(0.0, 1.0, 0.0),
        )
        # Small dark curved keratin talon hugging the cushion edge
        claw_dir = (t2 - t1).normalized()
        claw_tip = t2 + claw_dir * 0.012 + Vector((0.0, -0.009, -0.003))
        add_curved_tube(
            body,
            [tuple(t2 - claw_dir * 0.002), tuple(claw_tip)],
            [0.0050, 0.0014],
            "claws",
            foot_b,
            sides=5,
            smooth=True,
            up_hint=(0.0, 1.0, 0.0),
        )

    # 5. Rear stabilizing hallux toe tucked back onto the cushion top
    r0 = Vector((ax, ay - 0.006, az - 0.005))
    r1 = Vector((ax, SEAT + 0.006, az - 0.024))
    r2 = Vector((ax, SEAT + 0.004, az - 0.040))
    add_curved_tube(
        body,
        [tuple(r0), tuple(r1), tuple(r2)],
        [0.0080, 0.0070, 0.0055],
        "legs",
        foot_b,
        sides=6,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )
    add_curved_tube(
        body,
        [tuple(r2 + Vector((0.0, 0.0, 0.002))), tuple(r2 + Vector((0.0, -0.003, -0.012)))],
        [0.0044, 0.0012],
        "claws",
        foot_b,
        sides=5,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )


def tail(body: Body) -> None:
    """Lush, smoothly arched fan of 5 overlapping crow tail feathers emerging from feathered
    rump coverts and sweeping gracefully down BEHIND the crimson cushion with zero kink."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend(
        (0.0, "tail_2"),
        (t1.y, "tail_1"),
        (t0.y + 0.01, "hips"),
        axis=1,
        soft=0.05,
    )

    # Plump feathered rump pad bridging lower back into tail root
    add_ellipsoid(
        body,
        (0.0, t0.y + 0.008, t0.z + 0.018),
        (0.084, 0.050, 0.062),
        "feathers",
        "hips",
        u_segs=8,
        v_segs=5,
        rot_xyz=(-26.0, 0.0, 0.0),
    )

    def bezier_point(p_a: Vector, p_b: Vector, p_c: Vector, t: float) -> Vector:
        u = 1.0 - t
        return p_a * (u * u) + p_b * (2.0 * u * t) + p_c * (t * t)

    # Smooth continuous quadratic Bezier control point right behind the cushion upper edge
    ctrl = Vector((0.0, 0.610, -0.200))

    # Three sleek upper tail coverts in cool dusk plumage-sheen
    for sx, max_t in ((-0.026, 0.44), (0.0, 0.48), (0.026, 0.44)):
        pts = [
            tuple(
                bezier_point(t0 + Vector((0.0, 0.016, 0.010)), ctrl + Vector((0.0, 0.014, 0.0)), t2, t)
                + Vector((sx * (0.7 + 0.7 * t / max_t), 0.0, 0.0))
            )
            for t in (0.0, max_t * 0.5, max_t)
        ]
        add_feather_blade(
            body,
            pts,
            widths=[0.017, 0.021, 0.009],
            thicknesses=[0.006, 0.0055, 0.0025],
            normal_dir=(0.0, 0.66, -0.75),
            part="plumage-sheen",
            skin=tail_skin,
            sides=4,
            smooth=True,
            root_taper=True,
            tip_extend=0.006,
        )

    # Five smoothly arched overlapping tail feathers (4-point spline -> zero kink!)
    feathers = [
        # (sx0, sx1, lscale, y_layer, part)
        (-0.028, -0.072, 0.88, -0.004, "flight-feathers"),
        (-0.014, -0.036, 0.96, 0.000, "feathers"),
        (0.000, 0.000, 1.04, 0.005, "flight-feathers"),
        (0.014, 0.036, 0.96, 0.000, "feathers"),
        (0.028, 0.072, 0.88, -0.004, "flight-feathers"),
    ]
    for sx0, sx1, lscale, y_lay, part in feathers:
        end_p = t0 + (t2 - t0) * lscale
        mid_ctrl = t0 + (ctrl - t0) * (0.5 + 0.5 * lscale)
        pts = []
        for s in (0.0, 0.34, 0.68, 1.0):
            bp = bezier_point(t0 + Vector((0.0, 0.0, 0.008)), mid_ctrl, end_p, s)
            sx = sx0 + (sx1 - sx0) * (s ** 1.1)
            pts.append((bp.x + sx, bp.y + y_lay, bp.z - y_lay * 0.6))
        add_feather_blade(
            body,
            pts,
            widths=[0.022, 0.029, 0.028, 0.017],
            thicknesses=[0.010, 0.009, 0.007, 0.004],
            normal_dir=(0.0, 0.64, -0.77),
            part=part,
            skin=tail_skin,
            sides=4,
            smooth=True,
            tip_extend=0.008,
        )


def render_talk_preview(
    rig: Rig,
    jaw: bpy.types.Object,
    mouth_open: bpy.types.Object,
    folder: str,
) -> None:
    """Renders `talk.png`: face close-up side by side — mouth shut (left: `face_mouth_open`
    hidden, `jaw` at rest) and mouth open (right: `face_mouth_open` at 1.6x scale, `jaw` rotated
    +0.35 rad about local X), seen from front and slightly above as `cam_main` sees the face."""
    from lib.preview import SIZE, camera, render

    rig.play(bpy.data.actions["idle"], 0)
    rig.object.rotation_euler = (0.0, 0.0, math.radians(-22.0))
    bpy.context.view_layer.update()

    look_at = blender((0.0, 0.985, 0.115))
    cam = camera(
        "talk-closeup",
        look_at + blender((0.0, 0.14, 1.5)),
        look_at,
        ortho=0.40,
    )

    shut_path = os.path.join(folder, ".talk-shut.png")
    open_path = os.path.join(folder, ".talk-open.png")

    jaw_rest = jaw.matrix_basis.copy()
    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    jaw.matrix_basis = jaw_rest
    bpy.context.view_layer.update()
    render(shut_path, cam, SIZE, SIZE)

    mouth_open.hide_render = False
    mouth_open.scale = (1.6, 1.6, 1.6)
    jaw.matrix_basis = jaw_rest @ Matrix.Rotation(0.35, 4, "X")
    bpy.context.view_layer.update()
    render(open_path, cam, SIZE, SIZE)

    # Restore rest state
    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    jaw.matrix_basis = jaw_rest
    rig.object.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Composite side by side into talk.png (2*SIZE x SIZE)
    img_shut = bpy.data.images.load(shut_path)
    img_open = bpy.data.images.load(open_path)
    w, h = img_shut.size
    shut_px = list(img_shut.pixels)
    open_px = list(img_open.pixels)
    combined = bpy.data.images.new("talk-combined", width=w * 2, height=h, alpha=True)
    combined.colorspace_settings.name = "sRGB"
    out_px = [0.0] * (w * 2 * h * 4)
    row_len = w * 4
    out_row = w * 2 * 4
    for y in range(h):
        src = y * row_len
        dst = y * out_row
        out_px[dst : dst + row_len] = shut_px[src : src + row_len]
        out_px[dst + row_len : dst + out_row] = open_px[src : src + row_len]
    combined.pixels.foreach_set(out_px)
    combined.filepath_raw = os.path.join(folder, "talk.png")
    combined.file_format = "PNG"
    combined.save()
    for img in (img_shut, img_open, combined):
        bpy.data.images.remove(img)
    for tmp in (shut_path, open_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("crow", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("crow-body", rig.object)
    jaw = build_jaw(rig, materials)
    mouth_open = build_mouth_open(rig, materials)
    anchors(rig, BIPED)
    style = Style(stride=0.18, knee=0.25, head=(-8, 10, 0))
    clips(rig, BIPED, style)
    perched_sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="pub",
            clips=("idle", "talk", "walk"),
            entity="sheryl-caw",
        )
        render_talk_preview(rig, jaw, mouth_open, os.path.abspath(args.previews))


main()
