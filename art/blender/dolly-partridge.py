"""Dolly Partridge, big-hearted waitress at The Three Crows (and later Paws's co-worker in the
kitchen): a round chestnut-brown partridge with a towering golden-blonde feather bouffant tied
with a dusty-rose ribbon, warm expressive eyes with flicked lashes, a neat golden beak, a muted
dusty-pink waitress apron with scalloped white pocket and back tie bow, an order notepad and pencil
tucked behind her left wing, layered chestnut partridge wings, and digitigrade avian legs.
About 1.45 m to the peak of her blonde feather bouffant.

    blender -b --factory-startup --python art/blender/dolly-partridge.py -- \\
        --out frontend/public/models/characters/dolly-partridge.glb \\
        [--previews docs/screenshots/blender/dolly-partridge]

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
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts:
# warm earthy partridge browns, dusty muted rose-pink apron (shifted toward violet-grey, not candy
# pastel), and warm window-glow / sign-gold blonde feather bouffant.
COLOURS = {
    "plumage": "#8A5A34",       # STYLE.md Guitar base: rich warm chestnut-brown partridge plumage
    "plumage-dark": "#6E4628",  # STYLE.md Guitar shade: darker wing coverts, flank bars & tail
    "plumage-deep": "#5A332D",  # STYLE.md Brick shade: flight feather primaries & partridge barring
    "breast": "#D9CDB4",        # STYLE.md Flyer paper: warm buff-cream speckled partridge breast
    "face-buff": "#C99A54",     # STYLE.md Lamp amber: warm russet-buff partridge cheek patch
    "bouffant": "#E3C58A",      # STYLE.md Sign gold: towering golden-blonde feather bouffant
    "bouffant-warm": "#E8B566", # STYLE.md Window glow: rich golden curl waves & lower bouffant
    "bouffant-hi": "#FFE3A0",   # STYLE.md Bulb: soft sunlit top-wave blonde curl accents
    "apron": "#B86E78",         # muted indie-dusk dusty-rose pink waitress apron
    "apron-trim": "#9C5A64",    # deeper rose-plum waistband, straps, bow & stitched seam
    "apron-white": "#E8E4DC",   # STYLE.md UI text: crisp ruffled apron hem, collar trim & pocket
    "beak": "#E3C58A",          # STYLE.md Sign gold: neat partridge upper beak
    "beak-lower": "#C99A54",    # STYLE.md Lamp amber: lower beak
    "eyes": "#F4EFE6",          # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left eye catchlight
    "eyelids": "#6E4628",       # warm brown eyelids & lashes
    "brows": "#5A332D",         # warm dark chestnut expressive brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: cheerful smile beak line
    "legs": "#C99A54",          # STYLE.md Lamp amber: avian shanks & toes
    "claws": "#2A1C1A",         # STYLE.md Ink: dark keratin claws
    "pad-paper": "#E8E4DC",     # STYLE.md UI text: waitress order notepad pages
    "pad-back": "#4A3A30",      # dark cardboard notepad backing & spiral binding
    "pad-lines": "#8E8B98",     # STYLE.md Label text: ruled order-pad lines
    "pencil": "#E8B566",        # STYLE.md Window glow: yellow-gold country songwriting pencil
    "pencil-tip": "#2A1C1A",    # STYLE.md Ink: graphite pencil point
}

#: Metres, to the peak of her towering blonde feather bouffant; registry `height` for dolly-partridge.
HEIGHT = 1.45

#: Short fanned chestnut partridge tail feathers behind the apron bow.
TAIL = [
    (0.0, 0.560, -0.175),
    (0.0, 0.520, -0.255),
    (0.0, 0.465, -0.320),
]

# Plump, round, warm-hearted partridge build: generous pear-shaped body, graceful expressive
# partridge wings, short jaunty tail, digitigrade bird legs flat on y = 0, and a proud head
# topped by a towering blonde feather bouffant reaching HEIGHT = 1.45 m.
BIPED = Biped(
    spine=(
        (0.0, 0.520, -0.008),  # hips
        (0.0, 0.680, 0.004),   # spine (apron waist)
        (0.0, 0.850, 0.016),   # chest (round proud partridge breast)
        (0.0, 1.005, 0.024),   # neck
        (0.0, 1.085, 0.028),   # head
        (0.0, HEIGHT, 0.014),  # crown (top of towering bouffant)
    ),
    arm=(
        (0.184, 0.925, 0.004),  # shoulder nested smoothly into plump body
        (0.248, 0.760, -0.018), # elbow curved softly around round flank
        (0.242, 0.595, 0.024),  # wrist gently forward
        (0.228, 0.455, -0.006), # primary wingtips
    ),
    leg=(
        (0.088, 0.520, -0.006), # hip
        (0.088, 0.345, 0.048),  # knee forward
        (0.088, 0.160, -0.036), # hock back
        (0.088, 0.026, 0.026),  # foot ball
        (0.088, 0.012, 0.125),  # toe tip
    ),
    back=(0.0, 0.820, -0.200),
    tail=tuple(TAIL),
    hand=(0.236, 0.525, 0.016),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.06)


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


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
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    overrides: list[tuple[bmesh.types.BMFace, str]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        r_part = row_parts.get(r_idx, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                continue
            faces.append(f)
            if r_part != part:
                overrides.append((f, r_part))

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                continue

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                continue

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, p_name in overrides:
        f.material_index = _ensure_slot(body, p_name)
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
    rim_part: str | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    overrides: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        r_part = row_parts.get(r, part) if row_parts else part
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            fi = bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
            faces.extend((fo, fi))
            if r_part != part:
                overrides.extend(((fo, r_part), (fi, r_part)))

    for c in range(u_range):
        cn = (c + 1) % cols
        ft = bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn]))
        fb = bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c]))
        rim_faces.extend((ft, fb))
        if rim_part and rim_part != part:
            overrides.extend(((ft, rim_part), (fb, rim_part)))

    if not close_u:
        for r in range(rows - 1):
            fl = bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]))
            fr = bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1]))
            rim_faces.extend((fl, fr))
            if rim_part and rim_part != part:
                overrides.extend(((fl, rim_part), (fr, rim_part)))

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, p_name in overrides:
        f.material_index = _ensure_slot(body, p_name)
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
) -> list[bmesh.types.BMFace]:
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
            n_vec = hint - t_vec * hint.dot(t_vec)
            if n_vec.length < 1e-4:
                alt = Vector((1.0, 0.0, 0.0)) if abs(t_vec.x) < 0.8 else Vector((0.0, 1.0, 0.0))
                n_vec = alt - t_vec * alt.dot(t_vec)
            n_vec.normalize()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-4:
                n_vec = prev_n
            n_vec.normalize()
        b_vec = t_vec.cross(n_vec).normalized()
        prev_n = n_vec

        r_spec = radii[i]
        ra, rb = r_spec if isinstance(r_spec, tuple) else (r_spec, r_spec)
        rings.append([
            tuple(p + ra * math.cos(a) * b_vec + rb * math.sin(a) * n_vec)
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        row_parts=row_parts,
    )


def add_feather_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    tip_extend: float = 0.008,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    n_hint = Vector(normal_dir).normalized()
    rings: list[list[Point]] = []

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        n_vec = n_hint - t_vec * n_hint.dot(t_vec)
        if n_vec.length < 1e-4:
            alt = Vector((0.0, 1.0, 0.0)) if abs(t_vec.y) < 0.8 else Vector((0.0, 0.0, 1.0))
            n_vec = alt - t_vec * alt.dot(t_vec)
        n_vec.normalize()
        side_vec = t_vec.cross(n_vec).normalized()
        w, th = widths[i], thicknesses[i]
        rings.append([
            tuple(p + side_vec * w),
            tuple(p + n_vec * th),
            tuple(p - side_vec * w),
            tuple(p - n_vec * (th * 0.7)),
        ])

    end_dir = (pts[-1] - pts[-2]).normalized()
    pole_end = tuple(pts[-1] + end_dir * tip_extend)
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, pole_end=pole_end, smooth=smooth)


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    partridge_body_and_head(body)
    partridge_face_and_beak(body)
    blonde_feather_bouffant(body)
    pink_waitress_apron(body)
    for side, x_sign in SIDES.items():
        partridge_wing(body, side, x_sign)
        avian_leg(body, side, x_sign)
    notepad_and_pencil(body)
    partridge_tail(body)


def partridge_body_and_head(body: Body) -> None:
    """Unified seamless plump round partridge body + warm neck + rounded songbird head, with a
    warm buff-cream breast bib and chestnut flank markings."""
    profile = [
        # (y, half_width, front_z, back_z)
        (0.415, 0.135, 0.088, -0.115),  # rounded undertail belly
        (0.470, 0.196, 0.150, -0.165),  # plump round lower partridge rump
        (0.555, 0.236, 0.192, -0.195),  # fullest round partridge belly
        (0.655, 0.244, 0.205, -0.192),  # warm round hips & belly
        (0.755, 0.232, 0.198, -0.175),  # gentle waist under apron tie
        (0.855, 0.228, 0.206, -0.162),  # proud round country-singer chest
        (0.945, 0.194, 0.174, -0.138),  # warm sloping bird shoulders
        (1.015, 0.132, 0.125, -0.095),  # snug feathered neck base
        (1.065, 0.106, 0.112, -0.078),  # neck throat
        (1.105, 0.120, 0.132, -0.088),  # soft lower cheek swell
        (1.148, 0.128, 0.144, -0.098),  # plump partridge cheeks
        (1.192, 0.124, 0.140, -0.100),  # eye & temple plane
        (1.235, 0.104, 0.116, -0.088),  # forehead tucked beneath blonde bouffant
        (1.268, 0.068, 0.078, -0.062),  # crown under bouffant
    ]
    full_skin = blend(
        (0.0, "hips"),
        (BIPED.spine[1][1], "spine"),
        (BIPED.spine[2][1], "chest"),
        (BIPED.spine[3][1], "neck"),
        (BIPED.spine[4][1], "head"),
        soft=0.055,
    )

    segs = 14
    rings: list[list[Point]] = []
    for y, hw, fz, bz in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            z = fz * sa if sa >= 0 else -bz * sa
            ring.append((hw * ca, y, z))
        rings.append(ring)
    add_loft(body, rings, "plumage", full_skin, smooth=False)

    # Warm buff-cream speckled partridge breast bib peeking above & around the apron bib
    bib_profile = [
        (0.840, 0.138, 0.208),
        (0.910, 0.142, 0.192),
        (0.975, 0.118, 0.156),
        (1.035, 0.092, 0.124),
        (1.080, 0.082, 0.124),
    ]
    bib_rings: list[list[Point]] = []
    for y, hw, fz in bib_profile:
        bib_rings.append([
            (hw * math.sin(a), y, fz * math.cos(a))
            for a in (math.radians(-62 + 124 * k / 6) for k in range(7))
        ])
    inner_bib = [[(p[0] * 0.85, p[1], p[2] - 0.020) for p in row] for row in bib_rings]
    add_solid_sheet(body, bib_rings, inner_bib, "breast", full_skin, smooth=False)

    # Warm russet-buff cheek blushes (flush against her partridge cheeks)
    for sx in (1, -1):
        add_ellipsoid(
            body,
            (sx * 0.072, 1.132, 0.088),
            (0.040, 0.036, 0.042),
            "face-buff",
            "head",
            u_segs=7,
            v_segs=4,
            rot_xyz=(0.0, sx * 25.0, 0.0),
            smooth=False,
        )
        # Subtle partridge flank scallop barring patches on lower back sides
        for dy in (0.64, 0.72, 0.80):
            add_ellipsoid(
                body,
                (sx * 0.195, dy, -0.080),
                (0.025, 0.014, 0.042),
                "plumage-dark",
                TORSO_SKIN,
                u_segs=6,
                v_segs=3,
                rot_xyz=(0.0, sx * -20.0, 0.0),
                smooth=False,
            )


def partridge_face_and_beak(body: Body) -> None:
    """Warm, friendly partridge beak with cheerful smile + big expressive eyes (`eyes`, `pupils`,
    `eye-shine`, `eyelids`, `brows`, `mouth`) compatible with `three3d/face.ts`."""
    # Neat, slightly upturned golden partridge upper beak
    upper_beak = [
        # (z, half_w, y_top, y_bot)
        (0.122, 0.040, 1.158, 1.124),
        (0.160, 0.030, 1.154, 1.125),
        (0.196, 0.016, 1.145, 1.126),
        (0.216, 0.005, 1.135, 1.128),
    ]
    u_rings = [
        [(0.0, yt, z), (hw, (yt + yb) * 0.5, z), (0.0, yb, z), (-hw, (yt + yb) * 0.5, z)]
        for z, hw, yt, yb in upper_beak
    ]
    add_loft(body, u_rings, "beak", "head", smooth=False, pole_end=(0.0, 1.131, 0.224))

    # Lower beak mandible
    lower_beak = [
        (0.122, 0.032, 1.125, 1.102),
        (0.156, 0.024, 1.124, 1.106),
        (0.186, 0.012, 1.125, 1.114),
    ]
    l_rings = [
        [(0.0, yt, z), (hw, (yt + yb) * 0.5, z), (0.0, yb, z), (-hw, (yt + yb) * 0.5, z)]
        for z, hw, yt, yb in lower_beak
    ]
    add_loft(body, l_rings, "beak-lower", "head", smooth=False, pole_end=(0.0, 1.120, 0.198))

    # Cheerful dark smile seam between upper & lower beak (`mouth` for face.ts)
    add_curved_tube(
        body,
        [(-0.034, 1.130, 0.132), (-0.016, 1.124, 0.162), (0.0, 1.125, 0.175), (0.016, 1.124, 0.162), (0.034, 1.130, 0.132)],
        [0.0035, 0.0040, 0.0040, 0.0040, 0.0035],
        "mouth",
        "head",
        sides=4,
    )

    # Big warm expressive eyes on left & right of the beak
    for sx in (1, -1):
        ex, ey, ez = sx * 0.056, 1.178, 0.118
        yaw = sx * 24.0
        # Sclera (`eyes`)
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.028, 0.031, 0.016),
            "eyes",
            "head",
            u_segs=10,
            v_segs=6,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Pupil (`pupils`) slightly forward and warmly centered
        px = ex + sx * 0.004
        pz = ez + 0.013
        add_ellipsoid(
            body,
            (px, ey - 0.001, pz),
            (0.015, 0.018, 0.008),
            "pupils",
            "head",
            u_segs=8,
            v_segs=5,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Warm upper-left catchlight (`eye-shine`)
        add_ellipsoid(
            body,
            (px - 0.005, ey + 0.007, pz + 0.006),
            (0.0055, 0.0065, 0.004),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Upper eyelid hood + cute flicked country-star eyelash wing (`eyelids`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.022, ey + 0.018, ez + 0.014),
                (ex, ey + 0.027, ez + 0.016),
                (ex + sx * 0.024, ey + 0.022, ez + 0.006),
                (ex + sx * 0.038, ey + 0.030, ez - 0.002),  # flicked lash tip!
            ],
            [0.005, 0.007, 0.007, 0.003],
            "eyelids",
            "head",
            sides=5,
        )
        # Warm arched expressive brow (`brows`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.020, ey + 0.036, ez + 0.012),
                (ex + sx * 0.004, ey + 0.044, ez + 0.010),
                (ex + sx * 0.028, ey + 0.037, ez - 0.002),
            ],
            [0.0045, 0.0065, 0.0040],
            "brows",
            "head",
            sides=5,
        )


def blonde_feather_bouffant(body: Body) -> None:
    """Towering golden-blonde feather bouffant ('hair as big as her heart'): grand faceted
    beehive updo built from cohesive sweeping blonde feather waves hugging her head & nape
    seamlessly, crowned with a sunlit top swirl and dusty-rose ribbon bow."""
    dome_profile = [
        (1.195, 0.140, 0.125, -0.128, 0.002),
        (1.248, 0.172, 0.150, -0.152, -0.002),
        (1.305, 0.180, 0.156, -0.160, -0.008),
        (1.362, 0.162, 0.140, -0.148, -0.014),
        (1.410, 0.124, 0.110, -0.118, -0.018),
        (1.442, 0.078, 0.072, -0.076, -0.018),
        (1.456, 0.034, 0.032, -0.034, -0.018),
    ]
    segs = 14
    rings: list[list[Point]] = []
    for y, rx, fz, bz, z_off in dome_profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            wave = 1.0 + 0.045 * math.cos(6 * a)
            z = (fz * sa if sa >= 0 else -bz * sa) * wave + z_off
            ring.append((rx * ca * wave, y, z))
        rings.append(ring)
    add_loft(body, rings, "bouffant", "head", smooth=False)

    # Sweeping tapered blonde feather curl cascade down the nape (blends organically, no blocky shelf!)
    nape_curls = [
        (0.000, -0.148, -0.138, 0.068, "bouffant-warm"),
        (-0.068, -0.132, -0.118, 0.058, "bouffant"),
        (0.068, -0.132, -0.118, 0.058, "bouffant"),
        (-0.124, -0.088, -0.068, 0.050, "bouffant-warm"),
        (0.124, -0.088, -0.068, 0.050, "bouffant-warm"),
    ]
    for cx, cz_top, cz_bot, w_curl, mat_c in nape_curls:
        add_feather_blade(
            body,
            [
                (cx * 0.90, 1.248, cz_top),
                (cx * 1.04, 1.175, cz_top - 0.014),
                (cx * 1.00, 1.095, cz_bot),
                (cx * 0.85, 1.048, cz_bot + 0.022),
            ],
            widths=[w_curl * 0.85, w_curl, w_curl * 0.90, w_curl * 0.55],
            thicknesses=[0.024, 0.026, 0.022, 0.012],
            normal_dir=(cx * 3.0, -0.1, -1.0),
            part=mat_c,
            skin="head",
            tip_extend=0.010,
            smooth=False,
        )

    # Dusty-rose ribbon headband nestled cleanly around the lower bouffant
    band_pts = [
        (0.160 * math.cos(a), 1.242 - 0.015 * math.sin(a), 0.148 * math.sin(a) - 0.002)
        for a in (2 * math.pi * i / 14 for i in range(14))
    ]
    add_curved_tube(
        body,
        band_pts + [band_pts[0]],
        [0.012] * 15,
        "apron",
        "head",
        sides=5,
        cap_start=False,
        cap_end=False,
        smooth=False,
    )
    # Rose ribbon bow perched jauntily on the left side of the bouffant band
    add_ellipsoid(body, (0.146, 1.248, 0.056), (0.022, 0.018, 0.014), "apron-trim", "head", u_segs=6, v_segs=4, smooth=False)
    for dy, dz, rot in ((0.022, 0.014, 24.0), (-0.016, -0.016, -28.0)):
        add_ellipsoid(
            body,
            (0.158, 1.248 + dy, 0.056 + dz),
            (0.016, 0.030, 0.018),
            "apron",
            "head",
            u_segs=6,
            v_segs=4,
            rot_xyz=(rot, 18.0, 12.0),
            smooth=False,
        )

    # Lush swept front blonde feather bangs framing her brow & cheeks
    add_feather_blade(
        body,
        [(-0.085, 1.262, 0.118), (-0.010, 1.280, 0.160), (0.092, 1.252, 0.140), (0.148, 1.196, 0.088)],
        widths=[0.030, 0.044, 0.042, 0.022],
        thicknesses=[0.018, 0.020, 0.018, 0.010],
        normal_dir=(0.0, 0.4, 0.92),
        part="bouffant-hi",
        skin="head",
        tip_extend=0.014,
        smooth=False,
    )
    add_feather_blade(
        body,
        [(0.045, 1.258, 0.125), (-0.035, 1.265, 0.152), (-0.118, 1.228, 0.115), (-0.148, 1.175, 0.068)],
        widths=[0.024, 0.038, 0.036, 0.020],
        thicknesses=[0.016, 0.018, 0.016, 0.010],
        normal_dir=(0.0, 0.4, 0.92),
        part="bouffant-warm",
        skin="head",
        tip_extend=0.012,
        smooth=False,
    )

    # Big bouncy curled side feather locks hugging her cheeks cleanly
    for sx in (1, -1):
        add_feather_blade(
            body,
            [
                (sx * 0.138, 1.265, 0.040),
                (sx * 0.168, 1.195, 0.034),
                (sx * 0.158, 1.115, 0.044),
                (sx * 0.122, 1.062, 0.056),
            ],
            widths=[0.034, 0.046, 0.040, 0.022],
            thicknesses=[0.020, 0.022, 0.018, 0.010],
            normal_dir=(sx * 0.9, 0.1, 0.4),
            part="bouffant-warm",
            skin="head",
            tip_extend=0.012,
            smooth=False,
        )

    # Sculpted golden top-crest swirl
    add_ellipsoid(
        body,
        (0.012, 1.402, 0.020),
        (0.116, 0.052, 0.105),
        "bouffant-hi",
        "head",
        u_segs=9,
        v_segs=4,
        rot_xyz=(-10.0, 8.0, 6.0),
        smooth=False,
    )


def pink_waitress_apron(body: Body) -> None:
    """Muted dusty-rose pink diner/pub waitress apron with crisp ruffled white hem, ruffled white
    bib wings, front scalloped pocket, waistband, and charming back bow."""
    rows = 5
    cols = 11
    outer_skirt: list[list[Point]] = []
    inner_skirt: list[list[Point]] = []
    skirt_profile = [
        (0.760, 0.244, 0.212),  # cinched waist
        (0.690, 0.264, 0.230),
        (0.610, 0.274, 0.238),
        (0.530, 0.270, 0.234),
        (0.478, 0.270, 0.234),  # ruffled white lower hem
    ]
    for r, (y, rx, rz) in enumerate(skirt_profile):
        o_row: list[Point] = []
        i_row: list[Point] = []
        for c in range(cols):
            u = c / (cols - 1)
            ang = math.radians(-105.0 + u * 210.0)
            sa, ca = math.sin(ang), math.cos(ang)
            ruffle = 0.008 * math.sin(u * math.pi * 6.0) if r == rows - 1 else 0.0
            ox = (rx + ruffle) * sa
            oz = (rz + ruffle) * ca
            thick = 0.012
            ix = (rx - thick) * sa
            iz = (rz - thick) * ca
            o_row.append((ox, y + (0.005 * math.cos(u * math.pi * 6.0) if r == rows - 1 else 0.0), oz))
            i_row.append((ix, y, iz))
        outer_skirt.append(o_row)
        inner_skirt.append(i_row)

    add_solid_sheet(
        body,
        outer_skirt,
        inner_skirt,
        "apron",
        TORSO_SKIN,
        smooth=True,
        row_parts={3: "apron-white"},
    )

    # Apron bib standing cleanly proud of her round partridge breast + white shoulder-bib ruffles!
    bib_outer: list[list[Point]] = []
    bib_inner: list[list[Point]] = []
    bib_rows = [
        (0.755, 0.148, 0.220),
        (0.830, 0.142, 0.232),
        (0.905, 0.122, 0.220),
        (0.962, 0.094, 0.188),
    ]
    for y, hw, rz in bib_rows:
        o_row = []
        i_row = []
        for k in range(7):
            ang = math.radians(-34.0 + 68.0 * k / 6)
            sa, ca = math.sin(ang), math.cos(ang)
            ox = hw * (k / 3 - 1.0)
            oz = rz * (0.94 + 0.08 * ca)
            o_row.append((ox, y, oz))
            i_row.append((ox * 0.92, y, oz - 0.014))
        bib_outer.append(o_row)
        bib_inner.append(i_row)
    add_solid_sheet(
        body,
        bib_outer,
        bib_inner,
        "apron",
        TORSO_SKIN,
        smooth=True,
        rim_part="apron-trim",
    )
    # Crisp white country-diner ruffle trim along the left & right edges of her apron bib!
    for sx in (1, -1):
        add_feather_blade(
            body,
            [
                (sx * 0.096, 0.958, 0.178),
                (sx * 0.128, 0.895, 0.208),
                (sx * 0.148, 0.822, 0.218),
                (sx * 0.152, 0.760, 0.208),
            ],
            widths=[0.014, 0.020, 0.020, 0.014],
            thicknesses=[0.008, 0.009, 0.009, 0.007],
            normal_dir=(sx * 0.4, 0.0, 0.92),
            part="apron-white",
            skin=TORSO_SKIN,
            tip_extend=0.004,
            smooth=False,
        )

    # Neck halter straps curving from top corners of the bib around her shoulders/neck
    for sx in (1, -1):
        add_curved_tube(
            body,
            [
                (sx * 0.082, 0.955, 0.148),
                (sx * 0.105, 1.010, 0.075),
                (sx * 0.086, 1.022, -0.025),
                (sx * 0.032, 1.005, -0.095),
            ],
            [0.010, 0.010, 0.010, 0.009],
            "apron-trim",
            blend((0.92, "chest"), (1.01, "neck"), soft=0.04),
            sides=5,
        )

    # Crisp white diner pocket on the front-right of her apron skirt
    p_skin = rigid_skin_at(TORSO_SKIN, (-0.065, 0.625, 0.240))
    p_out = [
        [(-0.118, 0.675, 0.224), (-0.065, 0.675, 0.244), (-0.012, 0.675, 0.250)],
        [(-0.114, 0.610, 0.228), (-0.064, 0.605, 0.248), (-0.014, 0.610, 0.252)],
        [(-0.098, 0.578, 0.228), (-0.064, 0.572, 0.246), (-0.028, 0.578, 0.250)],
    ]
    p_in = [[(x * 0.95, y, z - 0.014) for x, y, z in row] for row in p_out]
    add_solid_sheet(body, p_out, p_in, "apron-white", p_skin, smooth=False, rim_part="apron-trim")

    # Waistband sash wrapping all the way around to a big bow in the back
    band_pts = [
        (0.244 * math.cos(a), 0.758, (0.212 if math.sin(a) >= 0 else 0.184) * math.sin(a))
        for a in (2 * math.pi * i / 18 for i in range(18))
    ]
    add_curved_tube(
        body,
        band_pts + [band_pts[0]],
        [(0.012, 0.018)] * 19,
        "apron-trim",
        TORSO_SKIN,
        sides=6,
        cap_start=False,
        cap_end=False,
    )

    # Big cheerful waitress apron bow tied at the back of her waist
    bow_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.755, -0.195))
    add_ellipsoid(body, (0.0, 0.755, -0.196), (0.028, 0.026, 0.022), "apron-trim", bow_skin, u_segs=6, v_segs=4)
    for sx in (1, -1):
        add_ellipsoid(
            body,
            (sx * 0.062, 0.762, -0.205),
            (0.052, 0.032, 0.018),
            "apron",
            bow_skin,
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, sx * -18.0, sx * 12.0),
        )
        # Hanging bow ribbon tails
        add_feather_blade(
            body,
            [(sx * 0.018, 0.742, -0.198), (sx * 0.048, 0.675, -0.212), (sx * 0.068, 0.610, -0.215)],
            widths=[0.018, 0.026, 0.022],
            thicknesses=[0.008, 0.007, 0.005],
            normal_dir=(0.0, 0.0, -1.0),
            part="apron",
            skin=TORSO_SKIN,
            tip_extend=0.004,
        )


def partridge_wing(body: Body, side: str, x_sign: int) -> None:
    """Layered chestnut-brown partridge wing with warm darker coverts and primary feathers."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    wing_skin = blend(
        (0.0, hand_b),
        (wr.y, fore_b),
        (el.y, upper_b),
        (sh.y + 0.02, "chest"),
        axis=1,
        soft=0.05,
    )

    # Full rounded wing shoulder pad merging smoothly into the plump partridge body
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.016 * x_sign, 0.0, 0.0))),
        (0.062, 0.064, 0.068),
        "plumage",
        blend((sh.y - 0.04, upper_b), (sh.y + 0.02, "chest"), soft=0.035),
        u_segs=8,
        v_segs=5,
    )

    # Sculpted curved wing arm body (faceted blade cross-section + thumb alula feather!)
    mid_u = sh.lerp(el, 0.5)
    mid_f = el.lerp(wr, 0.5)
    add_curved_tube(
        body,
        [tuple(sh), tuple(mid_u), tuple(el), tuple(mid_f), tuple(wr)],
        [(0.046, 0.066), (0.040, 0.064), (0.036, 0.062), (0.030, 0.056), (0.024, 0.048)],
        "plumage",
        wing_skin,
        sides=7,
        up_hint=(0.0, 0.0, 1.0),
        smooth=False,
    )
    # Distinct articulated thumb-alula feather at leading wrist edge
    add_feather_blade(
        body,
        [
            tuple(wr + Vector((0.008 * x_sign, 0.016, 0.032))),
            tuple(wr + Vector((0.004 * x_sign, -0.020, 0.064))),
            tuple(wr + Vector((-0.006 * x_sign, -0.048, 0.072))),
        ],
        widths=[0.013, 0.016, 0.008],
        thicknesses=[0.008, 0.007, 0.004],
        normal_dir=(x_sign * 0.9, 0.0, 0.4),
        part="plumage-dark",
        skin=hand_b,
        tip_extend=0.008,
        smooth=False,
    )

    # Layered chestnut covert feathers along the mid-wing
    for k, dz in enumerate((-0.028, -0.008, 0.012, 0.028)):
        c0 = el + Vector((0.018 * x_sign, 0.022, dz))
        c1 = el.lerp(wr, 0.65) + Vector((0.020 * x_sign, 0.0, dz * 1.05))
        c2 = wr + Vector((0.012 * x_sign, -0.018, dz * 0.9))
        add_feather_blade(
            body,
            [tuple(c0), tuple(c1), tuple(c2)],
            widths=[0.014, 0.018, 0.010],
            thicknesses=[0.008, 0.007, 0.004],
            normal_dir=(x_sign * 0.95, 0.0, 0.3),
            part="plumage-dark" if k % 2 == 0 else "plumage",
            skin=wing_skin,
            tip_extend=0.008,
            smooth=False,
        )

    # 5 primary wingtip flight feathers fanning cleanly down from the wrist
    for k, (dz0, dz1, scale) in enumerate((
        (0.030, 0.048, 0.86),
        (0.015, 0.022, 0.96),
        (0.000, -0.002, 1.04),
        (-0.016, -0.028, 0.96),
        (-0.030, -0.050, 0.84),
    )):
        f0 = wr + Vector((0.004 * x_sign, 0.012, dz0))
        f2 = wr + (tip - wr) * scale + Vector((-0.008 * x_sign, 0.0, dz1))
        f1 = f0.lerp(f2, 0.5) + Vector((0.010 * x_sign, 0.0, 0.0))
        add_feather_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.014, 0.019, 0.010],
            thicknesses=[0.008, 0.007, 0.004],
            normal_dir=(x_sign * 0.95, 0.0, 0.25),
            part="plumage-deep" if k % 2 == 0 else "plumage-dark",
            skin=hand_b,
            tip_extend=0.010,
            smooth=False,
        )


def notepad_and_pencil(body: Body) -> None:
    """Waitress order notepad & songwriting pencil tucked behind her left wing (skinned to
    `forearm_l` so they ride naturally with her wing!)."""
    # Positioned neatly behind/against the upper-front edge of her left wing, clearly readable in
    # front, 3/4, and side views without clipping into her apron or feathers.
    skin = "forearm_l"
    # Notepad center near left elbow-to-wrist outer-front wing edge
    cx, cy, cz = 0.228, 0.725, 0.072
    yaw = math.radians(-22.0)
    pitch = math.radians(10.0)
    roll = math.radians(-14.0)

    def xf(lx: float, ly: float, lz: float) -> Point:
        # Roll about Z, pitch about X, yaw about Y
        x1 = lx * math.cos(roll) - ly * math.sin(roll)
        y1 = lx * math.sin(roll) + ly * math.cos(roll)
        y2 = y1 * math.cos(pitch) - lz * math.sin(pitch)
        z2 = y1 * math.sin(pitch) + lz * math.cos(pitch)
        x3 = x1 * math.cos(yaw) + z2 * math.sin(yaw)
        z3 = -x1 * math.sin(yaw) + z2 * math.cos(yaw)
        return (cx + x3, cy + y2, cz + z3)

    # Dark cardboard backing board
    back_pts = [
        xf(sx * 0.044, sy * 0.060, sz)
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-0.010, -0.003)
    ]
    body.hull(back_pts, "pad-back", skin)

    # Cream paper block
    paper_pts = [
        xf(sx * 0.040, sy * 0.056, sz)
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-0.003, 0.009)
    ]
    body.hull(paper_pts, "pad-paper", skin)

    # Dark top spiral binding bar
    add_curved_tube(
        body,
        [xf(-0.040, 0.058, 0.002), xf(0.040, 0.058, 0.002)],
        [0.007, 0.007],
        "pad-back",
        skin,
        sides=5,
    )

    # Three tiny ruled lines on the front page so it reads unmistakably as an order pad
    for ly in (0.028, 0.004, -0.020):
        add_curved_tube(
            body,
            [xf(-0.028, ly, 0.010), xf(0.026, ly, 0.010)],
            [0.0024, 0.0024],
            "pad-lines",
            skin,
            sides=4,
        )

    # Golden-yellow songwriting pencil tucked jauntily diagonally behind her left wing/pad!
    p_bot = xf(0.026, -0.045, 0.015)
    p_top = xf(0.056, 0.088, 0.015)
    v_dir = (Vector(p_top) - Vector(p_bot)).normalized()
    p_tip_base = tuple(Vector(p_top) + v_dir * 0.002)
    p_tip = tuple(Vector(p_top) + v_dir * 0.022)
    p_eraser_bot = tuple(Vector(p_bot) - v_dir * 0.014)

    # Pencil barrel
    add_curved_tube(body, [p_bot, p_tip_base], [0.0068, 0.0068], "pencil", skin, sides=6, smooth=False)
    # Sharpened tip + graphite lead
    add_curved_tube(body, [p_tip_base, p_tip], [0.0064, 0.0014], "pencil-tip", skin, sides=6, smooth=False)
    # Pink eraser cap at bottom
    add_curved_tube(body, [p_eraser_bot, p_bot], [0.0070, 0.0070], "apron", skin, sides=6, smooth=False)


def avian_leg(body: Body, side: str, x_sign: int) -> None:
    """Feathered partridge drumstick thigh + digitigrade amber-ochre shank and three-toed foot
    resting cleanly on y = 0."""
    hip, knee, hock, ball, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    # Feathered brown drumstick thigh
    add_curved_tube(
        body,
        [tuple(hip + Vector((0.0, 0.03, 0.0))), tuple(hip.lerp(knee, 0.55)), tuple(knee), tuple(knee.lerp(hock, 0.42))],
        [0.068, 0.056, 0.044, 0.028],
        "plumage",
        blend((hock.y, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), soft=0.04),
        sides=8,
    )

    # Sturdy sculpted amber avian shank with ankle/hock joint articulation (reads crisply at 256 px!)
    shank_skin = blend((ball.y, foot_b), (hock.y, shin_b), (knee.y, thigh_b), soft=0.035)
    add_curved_tube(
        body,
        [tuple(knee.lerp(hock, 0.35)), tuple(hock), tuple(hock.lerp(ball, 0.5)), tuple(ball)],
        [0.023, 0.020, 0.017, 0.018],
        "legs",
        shank_skin,
        sides=6,
        smooth=False,
    )

    # Foot ball pad resting on ground
    bx, bz = ball.x, ball.z
    add_ellipsoid(body, (bx, 0.018, bz), (0.026, 0.018, 0.028), "legs", foot_b, u_segs=6, v_segs=4, smooth=False)

    # Three front toes + rear hallux toe resting cleanly on y = 0
    for angle_deg, length in ((-26.0, 0.098), (0.0, 0.114), (26.0, 0.098)):
        rad = math.radians(angle_deg)
        dx, dz = math.sin(rad) * length, math.cos(rad) * length
        t0 = (bx, 0.015, bz + 0.008)
        t1 = (bx + dx * 0.55, 0.013, bz + dz * 0.55)
        t2 = (bx + dx, 0.011, bz + dz)
        add_curved_tube(body, [t0, t1, t2], [0.013, 0.011, 0.0085], "legs", foot_b, sides=5, up_hint=(0.0, 1.0, 0.0), smooth=False)
        c_tip = (bx + dx * 1.18, 0.001, bz + dz * 1.18)
        add_curved_tube(body, [t2, c_tip], [0.007, 0.0018], "claws", foot_b, sides=5, up_hint=(0.0, 1.0, 0.0), smooth=False)

    # Rear hallux toe
    r0 = (bx, 0.015, bz - 0.008)
    r1 = (bx, 0.011, bz - 0.044)
    r2 = (bx, 0.001, bz - 0.066)
    add_curved_tube(body, [r0, r1], [0.012, 0.0085], "legs", foot_b, sides=5, up_hint=(0.0, 1.0, 0.0), smooth=False)
    add_curved_tube(body, [r1, r2], [0.007, 0.0018], "claws", foot_b, sides=5, up_hint=(0.0, 1.0, 0.0), smooth=False)


def partridge_tail(body: Body) -> None:
    """Short, jaunty fanned chestnut partridge tail peeking out below the pink apron bow."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.0, "tail_2"), (t1.y, "tail_1"), (t0.y + 0.02, "hips"), axis=1, soft=0.05)

    for sx0, sx1, lscale, part in (
        (-0.040, -0.095, 0.88, "plumage-deep"),
        (-0.020, -0.048, 0.96, "plumage-dark"),
        (0.000, 0.000, 1.04, "plumage-deep"),
        (0.020, 0.048, 0.96, "plumage-dark"),
        (0.040, 0.095, 0.88, "plumage-deep"),
    ):
        dv = (t2 - t0) * lscale
        p0 = t0 + Vector((sx0, 0.0, 0.015))
        p1 = t0 + dv * 0.5 + Vector(((sx0 + sx1) * 0.5, 0.012, 0.0))
        p2 = t0 + dv + Vector((sx1, 0.002, 0.0))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[0.026, 0.036, 0.022],
            thicknesses=[0.012, 0.010, 0.005],
            normal_dir=(0.0, 0.9, -0.4),
            part=part,
            skin=tail_skin,
            tip_extend=0.008,
        )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("dolly-partridge", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("dolly-partridge-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.82, knee=0.90, waddle=3.2, head=(-4, 5, 2))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="pub",
            clips=("idle", "talk", "walk", "sit"),
        )


main()
