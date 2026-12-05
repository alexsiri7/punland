"""Elvis Parsley, a retired rock'n'roll crooner at The Three Crows: a tall green sprig of parsley
with a sweeping glossy-black pompadour quiff of leaves, gold-rimmed aviator shades, a curled
crooner smirk, slightly wilting leaf edges, a high-collared white Vegas jumpsuit with gold-and-red
studs and flared trousers, and blue suede shoes over subtle parsley roots ("don't step on my blue
suede roots"). About 1.65 m to the tip of his quiff.

    blender -b --factory-startup --python art/blender/elvis-parsley.py -- \\
        --out frontend/public/models/characters/elvis-parsley.glb \\
        [--previews docs/screenshots/blender/elvis-parsley]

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

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts.
COLOURS = {
    "parsley": "#4D7349",       # rich garden parsley green (harmonized with STYLE.md Leaf)
    "leaf": "#3E5E44",          # STYLE.md Leaf: curled parsley frills & sprig leaves
    "stem": "#2F4A36",          # STYLE.md Stem: ribbed stalk, deep leaf veins & cuffs interior
    "wilt": "#8A8250",          # muted olive-gold wilting leaflet edge tips
    "quiff": "#22242C",         # glossy dark charcoal-ink pompadour leaf quiff
    "quiff-sheen": "#3A3C46",   # STYLE.md Slot edge: pompadour crest highlight leaf layer
    "jumpsuit": "#E8E4DC",      # STYLE.md UI text: iconic warm cream-white Vegas jumpsuit
    "jumpsuit-trim": "#D9CDB4", # STYLE.md Flyer paper: collar fold, pocket & lapel contrast
    "gold": "#E3C58A",          # STYLE.md Sign gold: shades rims, collar lining, belt buckle, studs
    "amber": "#C99A54",         # STYLE.md Lamp amber: belt hardware & deeper gold accents
    "gem-red": "#C8483B",       # STYLE.md Poster red: Vegas rhinestone studs & trouser gussets
    "gem-teal": "#5FA39A",      # STYLE.md Spray teal: turquoise accent studs
    "lenses": "#2E3A52",        # STYLE.md Dusk blue: cool tinted aviator sunglasses lenses
    "lens-glint": "#A9A6B2",    # STYLE.md Muted text: crisp diagonal specular lens shine
    "suede": "#4F6A8A",         # STYLE.md Hoodie blue: iconic blue suede shoes
    "suede-trim": "#3E5572",    # STYLE.md Hoodie shade: suede toe cap & heel counter
    "roots": "#7C6E50",         # subtle dried parsley root tendrils at the ankle cuffs
    "sole": "#26262C",          # STYLE.md Jeans: dark rubber outsole
    "brows": "#2A1C1A",         # STYLE.md Ink: cocked crooner brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: classic curled crooner smirk
}

#: Metres, to the peak of his pompadour leaf quiff; the registry's `height` for character/elvis-parsley.
HEIGHT = 1.65

# Tall, swaggering rock'n'roll stance: narrow hips, broad flared collar shoulders, relaxed arms,
# long bell-bottom legs planted cleanly in blue suede shoes at y = 0.
BIPED = Biped(
    spine=(
        (0.0, 0.74, -0.006),   # hips
        (0.0, 0.90, 0.000),    # spine (belted waist)
        (0.0, 1.08, 0.006),    # chest
        (0.0, 1.23, 0.010),    # neck (inside high popped collar)
        (0.0, 1.31, 0.014),    # head (parsley sprig head)
        (0.0, HEIGHT, 0.020),  # crown (peak of pompadour quiff)
    ),
    arm=(
        (0.184, 1.155, -0.002), # shoulder
        (0.236, 0.945, -0.014), # elbow
        (0.228, 0.750, 0.022),  # wrist (flared jumpsuit cuff)
        (0.220, 0.635, 0.040),  # leafy fingertip
    ),
    leg=(
        (0.078, 0.740, -0.004), # hip
        (0.080, 0.420, 0.014),  # knee
        (0.082, 0.082, -0.006), # ankle
        (0.082, 0.022, 0.145),  # blue suede toe
    ),
    back=(0.0, 1.04, -0.14),
    hand=(0.224, 0.680, 0.032),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    """Evaluates `skin` once at `point` so buckles, studs, and trim stay rigid."""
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
        c_part = row_parts.get(-1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                overrides.append((f, c_part))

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
                overrides.append((f, c_part))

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
    inner_part: str | None = None,
    rim_part: str | None = None,
) -> list[bmesh.types.BMFace]:
    """Builds a watertight thick shell between outer and inner (rows x cols) grids."""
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
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            fi = bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
            faces.extend((fo, fi))
            if inner_part and inner_part != part:
                overrides.append((fi, inner_part))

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
        ring_pts = [
            tuple(p + ra * math.cos(a) * b_vec + rb * math.sin(a) * n_vec)
            for a in (2 * math.pi * k / sides for k in range(sides))
        ]
        rings.append(ring_pts)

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


def add_leaf_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    tip_extend: float = 0.010,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Angular faceted botanical leaf blade along `spine` (diamond cross-section)."""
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


def add_box(
    body: Body,
    center: Point,
    half_extents: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    hx, hy, hz = half_extents
    ax, ay, az = (math.radians(a) for a in rot_xyz)

    def xf(x: float, y: float, z: float) -> Point:
        y1 = y * math.cos(ax) - z * math.sin(ax)
        z1 = y * math.sin(ax) + z * math.cos(ax)
        x2 = x * math.cos(ay) + z1 * math.sin(ay)
        z2 = -x * math.sin(ay) + z1 * math.cos(ay)
        x3 = x2 * math.cos(az) - y1 * math.sin(az)
        y3 = x2 * math.sin(az) + y1 * math.cos(az)
        return (cx + x3, cy + y3, cz + z2)

    pts = [
        xf(sx * hx, sy * hy, sz * hz)
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]
    return body.hull(pts, part, skin)


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    jumpsuit_torso(body)
    high_collar_and_vneck(body)
    vegas_belt_and_studs(body)
    parsley_head_and_face(body)
    pompadour_quiff(body)
    aviator_shades(body)
    for side, x_sign in SIDES.items():
        arm_and_leaf_hand(body, side, x_sign)
        flared_leg_and_suede_shoe(body, side, x_sign)


def jumpsuit_torso(body: Body) -> None:
    """Athletic tapered white Vegas jumpsuit torso: narrow waist, broad crooner chest, hip flare."""
    profile = [
        # (y, half_width, front_z, back_z)
        (0.675, 0.146, 0.095, -0.098),  # hip seat base
        (0.745, 0.150, 0.104, -0.102),  # hips
        (0.835, 0.130, 0.098, -0.092),  # tailored Vegas waist under belt
        (0.925, 0.146, 0.108, -0.096),  # lower ribcage
        (1.020, 0.172, 0.122, -0.104),  # expanding crooner chest
        (1.115, 0.194, 0.125, -0.106),  # broad Vegas shoulders
        (1.182, 0.174, 0.105, -0.094),  # upper shoulder slope
        (1.225, 0.102, 0.072, -0.068),  # collar neckline
    ]
    segs = 14
    rings: list[list[Point]] = []
    for y, hw, fz, bz in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            z = fz * sa if sa >= 0 else -bz * sa
            # Slight angular flattening on chest/back for crisp toon planes
            x = hw * ca
            ring.append((x, y, z))
        rings.append(ring)
    add_loft(body, rings, "jumpsuit", TORSO_SKIN, smooth=True)


def high_collar_and_vneck(body: Body) -> None:
    """Iconic tall popped Elvis jumpsuit collar with warm gold inner lining + deep V-neck revealing
    his ribbed green parsley stalk chest."""
    # Deep V-neck green parsley stalk chest insert standing slightly proud of jumpsuit front
    chest_skin = TORSO_SKIN
    v_pts = [
        (0.0, 0.995, 0.124),
        (0.058, 1.150, 0.125),
        (-0.058, 1.150, 0.125),
        (0.068, 1.225, 0.092),
        (-0.068, 1.225, 0.092),
        (0.0, 1.225, 0.104),
        (0.0, 1.100, 0.134),
        (0.0, 1.050, 0.105),
    ]
    body.hull(v_pts, "parsley", chest_skin)

    # Ribbed stem ridges + tiny chest parsley leaf peeking from the open V-neck
    for dx in (-0.018, 0.0, 0.018):
        add_curved_tube(
            body,
            [(dx * 0.5, 1.02, 0.125), (dx, 1.12, 0.129), (dx * 0.9, 1.23, 0.094)],
            [0.006, 0.008, 0.007],
            "stem",
            chest_skin,
            sides=5,
        )
    add_leaf_blade(
        body,
        [(0.010, 1.115, 0.120), (0.028, 1.150, 0.132), (0.036, 1.170, 0.138)],
        widths=[0.011, 0.020, 0.006],
        thicknesses=[0.005, 0.005, 0.003],
        normal_dir=(0.2, 0.3, 0.9),
        part="leaf",
        skin="chest",
    )

    # Tall popped Elvis collar wrapping from front-left lapel around the back to front-right lapel
    # Angles: from +52 deg (front-left of V-neck) around the back (+180) to +308 deg (front-right)
    cols = 13
    rows = 4
    outer_grid: list[list[Point]] = []
    inner_grid: list[list[Point]] = []
    collar_skin = blend((1.12, "chest"), (1.23, "neck"), soft=0.05)

    for r in range(rows):
        t = r / (rows - 1)  # 0 = collar base at shoulders, 1 = tall popped top edge
        outer_row: list[Point] = []
        inner_row: list[Point] = []
        for c in range(cols):
            u = c / (cols - 1)
            # angle in XZ plane: 0 = +Z front, pi = -Z back
            ang = math.radians(44.0 + u * (360.0 - 88.0))
            sa, ca = math.sin(ang), math.cos(ang)
            # Back rises tallest (up to y = 1.385), sweeping down toward the open V-neck front
            back_factor = 0.5 - 0.5 * ca  # 0 at front, 1 at back
            y_base = 1.160 + 0.045 * back_factor
            collar_h = 0.105 + 0.095 * back_factor
            y = y_base + t * collar_h
            # Flaring proudly outward as it rises
            flare = 0.012 + t * (0.052 + 0.022 * back_factor)
            rx = 0.092 + flare
            rz_front = 0.082 + flare * 0.85
            rz_back = 0.088 + flare * 0.95
            rz = rz_front if ca >= 0 else rz_back
            ox = rx * sa
            oz = rz * ca + 0.006
            thick = 0.016 - 0.004 * t
            ix = (rx - thick) * sa
            iz = (rz - thick) * ca + 0.006
            outer_row.append((ox, y, oz))
            inner_row.append((ix, y - 0.003 * t, iz))
        outer_grid.append(outer_row)
        inner_grid.append(inner_row)

    add_solid_sheet(
        body,
        outer_grid,
        inner_grid,
        "jumpsuit",
        collar_skin,
        smooth=False,
        close_u=False,
        inner_part="gold",
        rim_part="jumpsuit-trim",
    )

    # Folded white front lapel tabs framing the V-neck
    for sx in (1, -1):
        lapel = [
            (sx * 0.016, 0.995, 0.118),
            (sx * 0.072, 1.148, 0.132),
            (sx * 0.118, 1.175, 0.120),
            (sx * 0.096, 1.075, 0.128),
            (sx * 0.014, 0.995, 0.108),
            (sx * 0.066, 1.145, 0.114),
            (sx * 0.108, 1.170, 0.106),
        ]
        body.hull(lapel, "jumpsuit-trim", "chest")


def vegas_belt_and_studs(body: Body) -> None:
    """Showy white-and-gold Vegas belt with ornate oval gold buckle, side medallions, and geometric
    chest rhinestones."""
    belt_y = 0.842
    belt_skin = rigid_skin_at(TORSO_SKIN, (0.0, belt_y, 0.0))

    # Wide Vegas belt band
    segs = 14
    rings: list[list[Point]] = []
    for dy, rx, rz in ((-0.036, 0.140, 0.108), (0.0, 0.144, 0.112), (0.036, 0.140, 0.108)):
        rings.append([
            (rx * math.cos(a), belt_y + dy, rz * math.sin(a))
            for a in (2 * math.pi * i / segs for i in range(segs))
        ])
    add_loft(body, rings, "jumpsuit-trim", belt_skin, smooth=False)

    # Gold upper & lower belt edging rims
    for dy in (-0.037, 0.037):
        rim_pts = [
            (0.143 * math.cos(a), belt_y + dy, 0.111 * math.sin(a))
            for a in (2 * math.pi * i / segs for i in range(segs))
        ]
        add_curved_tube(body, rim_pts + [rim_pts[0]], [0.006] * (segs + 1), "gold", belt_skin, sides=4, cap_start=False, cap_end=False)

    # Big showy Vegas buckle in front
    add_ellipsoid(body, (0.0, belt_y, 0.114), (0.056, 0.044, 0.016), "gold", belt_skin, u_segs=8, v_segs=4, smooth=False)
    add_ellipsoid(body, (0.0, belt_y, 0.126), (0.026, 0.022, 0.008), "gem-red", belt_skin, u_segs=6, v_segs=3, smooth=False)

    # Side gold medallions along the belt
    for deg in (-65, -35, 35, 65, 115, -115):
        rad = math.radians(deg)
        mx = 0.145 * math.sin(rad)
        mz = 0.113 * math.cos(rad)
        add_ellipsoid(body, (mx, belt_y, mz), (0.018, 0.020, 0.010), "amber", belt_skin, u_segs=6, v_segs=3, rot_xyz=(0.0, deg, 0.0), smooth=False)

    # Hanging gold belt chain loops at the front hips
    for sx in (1, -1):
        add_curved_tube(
            body,
            [(sx * 0.045, belt_y - 0.025, 0.112), (sx * 0.088, belt_y - 0.068, 0.106), (sx * 0.125, belt_y - 0.025, 0.072)],
            [0.006, 0.007, 0.006],
            "gold",
            belt_skin,
            sides=4,
            smooth=False,
        )

    # Geometric Vegas chest studs along the V-chevron
    stud_coords = [
        (0.095, 1.115, 0.122, "gold"),
        (0.118, 1.070, 0.118, "gem-red"),
        (0.085, 1.035, 0.124, "gold"),
        (0.062, 0.990, 0.120, "gem-teal"),
        (0.110, 0.960, 0.112, "gold"),
    ]
    for sx in (1, -1):
        for x, y, z, mat_name in stud_coords:
            add_ellipsoid(
                body,
                (sx * x, y, z),
                (0.011, 0.011, 0.008),
                mat_name,
                rigid_skin_at(TORSO_SKIN, (sx * x, y, z)),
                u_segs=6,
                v_segs=3,
                smooth=False,
            )


def parsley_head_and_face(body: Body) -> None:
    """Tall organic ribbed parsley stalk neck expanding into an angular botanical parsley head,
    framed by curled parsley sideburn fronds (with subtly wilting lower tips) and a crooked crooner
    smirk."""
    head_skin = blend((1.20, "chest"), (1.26, "neck"), (1.31, "head"), soft=0.04)

    # Continuous ribbed stalk neck + angular parsley head loft
    profile = [
        # (y, rx, fz, bz, z_off)
        (1.180, 0.056, 0.056, -0.052, 0.010),  # stalk base inside collar
        (1.235, 0.052, 0.054, -0.050, 0.012),  # slender stalk neck
        (1.285, 0.062, 0.064, -0.056, 0.014),  # jawline base
        (1.335, 0.092, 0.098, -0.076, 0.016),  # angular Elvis jaw & chin
        (1.390, 0.106, 0.106, -0.088, 0.014),  # cheekbones
        (1.455, 0.108, 0.104, -0.094, 0.010),  # brow & temples
        (1.515, 0.094, 0.090, -0.086, 0.004),  # upper forehead under quiff
        (1.555, 0.062, 0.060, -0.060, -0.002), # crown inside pompadour
    ]
    segs = 12
    rings: list[list[Point]] = []
    for y, rx, fz, bz, z_off in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Subtle botanical celery/parsley ribbing on stalk & cheeks
            rib = 1.0 + 0.04 * math.cos(6 * a)
            z = (fz * sa if sa >= 0 else -bz * sa) * rib + z_off
            x = rx * ca * rib
            ring.append((x, y, z))
        rings.append(ring)
    add_loft(body, rings, "parsley", head_skin, smooth=True)

    # Sculpted angular Elvis chin cleft / nose ridge
    body.hull(
        [
            (0.0, 1.388, 0.128),
            (0.016, 1.384, 0.106),
            (-0.016, 1.384, 0.106),
            (0.012, 1.432, 0.112),
            (-0.012, 1.432, 0.112),
            (0.0, 1.372, 0.112),
        ],
        "parsley",
        "head",
    )

    # Curled parsley sideburn leaves + back crown fronds (botanical parsley silhouette!)
    sideburn_fronds = [
        # (x_sign, y_base, z_base, dx, dy, dz, width, part)
        (1, 1.445, 0.015, 0.065, 0.020, 0.025, 0.032, "leaf"),
        (1, 1.395, 0.020, 0.072, -0.018, 0.032, 0.034, "leaf"),
        (1, 1.350, 0.015, 0.062, -0.048, 0.022, 0.026, "wilt"),  # wilting edge tip!
        (-1, 1.445, 0.015, -0.065, 0.020, 0.025, 0.032, "leaf"),
        (-1, 1.395, 0.020, -0.072, -0.018, 0.032, 0.034, "leaf"),
        (-1, 1.350, 0.015, -0.064, -0.042, 0.020, 0.026, "leaf"),
    ]
    for sx, yb, zb, dx, dy, dz, w, part in sideburn_fronds:
        p0 = (sx * 0.088, yb, zb)
        p1 = (sx * 0.088 + dx * 0.55, yb + dy * 0.45 + 0.008, zb + dz * 0.6)
        p2 = (sx * 0.088 + dx, yb + dy, zb + dz)
        add_leaf_blade(
            body,
            [p0, p1, p2],
            widths=[w * 0.5, w, w * 0.45],
            thicknesses=[0.010, 0.009, 0.004],
            normal_dir=(sx * 0.3, 0.3, 0.9),
            part=part,
            skin="head",
            tip_extend=0.014,
        )

    # Back parsley leaf crown cluster framing the back of the head cleanly above the high collar
    back_fronds = [
        (-0.065, 1.445, -0.070, -0.055, 0.045, -0.050, "leaf"),
        (0.000, 1.455, -0.082, 0.000, 0.055, -0.062, "parsley"),
        (0.065, 1.445, -0.070, 0.055, 0.045, -0.050, "leaf"),
        (-0.055, 1.415, -0.064, -0.052, 0.012, -0.036, "wilt"),  # wilting edge clearing collar!
        (0.055, 1.415, -0.064, 0.052, 0.015, -0.036, "leaf"),
    ]
    for bx, by, bz, dx, dy, dz, part in back_fronds:
        add_leaf_blade(
            body,
            [(bx, by, bz), (bx + dx * 0.5, by + dy * 0.5, bz + dz * 0.55), (bx + dx, by + dy, bz + dz)],
            widths=[0.018, 0.032, 0.014],
            thicknesses=[0.010, 0.009, 0.004],
            normal_dir=(0.0, 0.4, -0.9),
            part=part,
            skin="head",
            tip_extend=0.012,
        )

    # Expressive cocked crooner brows just above the gold shades rim
    # Left brow arched rakishly higher; right brow cool & level
    add_curved_tube(
        body,
        [(0.016, 1.458, 0.114), (0.046, 1.472, 0.112), (0.078, 1.464, 0.098)],
        [0.006, 0.008, 0.005],
        "brows",
        "head",
        sides=5,
        smooth=False,
    )
    add_curved_tube(
        body,
        [(-0.016, 1.456, 0.114), (-0.046, 1.464, 0.112), (-0.078, 1.456, 0.098)],
        [0.006, 0.008, 0.005],
        "brows",
        "head",
        sides=5,
        smooth=False,
    )

    # Iconic asymmetric curled Elvis smirk ("curls his leaf at everyone")
    add_curved_tube(
        body,
        [
            (-0.036, 1.344, 0.110),
            (-0.010, 1.341, 0.118),
            (0.018, 1.348, 0.117),
            (0.044, 1.362, 0.106),
        ],
        [0.0045, 0.0060, 0.0062, 0.0045],
        "mouth",
        "head",
        sides=5,
        smooth=True,
    )


def pompadour_quiff(body: Body) -> None:
    """Glossy black sweeping pompadour quiff built from sculpted overlapping botanical leaves."""
    # Main sweeping pompadour volume (chunky angular rock'n'roll silhouette swooping up & forward)
    pomp_rings: list[list[Point]] = []
    # Spine runs from back-crown sweeping up and boldly forward past the forehead
    pomp_profile = [
        # (y, z, rx, ry)
        (1.480, -0.095, 0.088, 0.042),
        (1.525, -0.055, 0.108, 0.058),
        (1.568, 0.005, 0.118, 0.068),
        (1.592, 0.072, 0.114, 0.064),
        (1.585, 0.132, 0.094, 0.052),
        (1.555, 0.172, 0.064, 0.036),
        (1.522, 0.184, 0.032, 0.020),
    ]
    segs = 10
    for y, z, rx, ry in pomp_profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Slightly flatter underside over the brow, proud peaked wave on top
            dy = ry * sa * (1.12 if sa > 0 else 0.72)
            ring.append((rx * ca, y + dy, z))
        pomp_rings.append(ring)
    add_loft(body, pomp_rings, "quiff", "head", smooth=False)

    # Layered glossy serrated leaf fronds sculpted along the pompadour crest so it reads as a
    # QUIF OF LEAVES up close and at three-quarter angles!
    crest_leaves = [
        # (x0, y0, z0, x1, y1, z1, x2, y2, z2, w, part)
        (0.000, 1.540, -0.040, 0.005, 1.635, 0.055, 0.012, 1.620, 0.178, 0.048, "quiff-sheen"),
        (0.052, 1.525, -0.025, 0.088, 1.608, 0.060, 0.068, 1.582, 0.165, 0.042, "quiff"),
        (-0.052, 1.525, -0.025, -0.088, 1.608, 0.060, -0.068, 1.582, 0.165, 0.042, "quiff"),
        (0.082, 1.495, -0.030, 0.118, 1.548, 0.035, 0.104, 1.510, 0.118, 0.034, "quiff-sheen"),
        (-0.082, 1.495, -0.030, -0.118, 1.548, 0.035, -0.104, 1.510, 0.118, 0.034, "quiff-sheen"),
        # Back ducktail leaf curls!
        (0.028, 1.475, -0.078, 0.036, 1.455, -0.132, 0.018, 1.425, -0.148, 0.026, "quiff"),
        (-0.028, 1.475, -0.078, -0.036, 1.455, -0.132, -0.018, 1.425, -0.148, 0.026, "quiff"),
    ]
    for x0, y0, z0, x1, y1, z1, x2, y2, z2, w, part in crest_leaves:
        add_leaf_blade(
            body,
            [(x0, y0, z0), (x1, y1, z1), (x2, y2, z2)],
            widths=[w * 0.65, w, w * 0.42],
            thicknesses=[0.014, 0.013, 0.006],
            normal_dir=(0.0, 0.9, 0.4),
            part=part,
            skin="head",
            tip_extend=0.016,
        )


def aviator_shades(body: Body) -> None:
    """Iconic gold-rimmed Elvis aviator sunglasses with double brow bar, dusk-blue lenses,
    and crisp diagonal specular reflection glints."""
    y_eye = 1.416
    z_front = 0.122

    # Double gold bridge (classic Elvis TCB aviator double bar)
    add_curved_tube(
        body,
        [(-0.078, y_eye + 0.026, z_front - 0.008), (0.0, y_eye + 0.030, z_front + 0.006), (0.078, y_eye + 0.026, z_front - 0.008)],
        [0.0045, 0.0052, 0.0045],
        "gold",
        "head",
        sides=5,
        smooth=False,
    )
    add_curved_tube(
        body,
        [(-0.018, y_eye + 0.008, z_front + 0.004), (0.0, y_eye + 0.012, z_front + 0.008), (0.018, y_eye + 0.008, z_front + 0.004)],
        [0.0042, 0.0045, 0.0042],
        "gold",
        "head",
        sides=5,
        smooth=False,
    )

    for sx in (1, -1):
        # Aviator teardrop lens contour in local (u, v)
        lens_uv = [
            (-0.030, 0.022),
            (0.030, 0.024),
            (0.036, 0.004),
            (0.028, -0.024),
            (0.002, -0.032),
            (-0.024, -0.020),
            (-0.034, 0.002),
        ]
        cx = sx * 0.048
        yaw = math.radians(sx * 14.0)
        cy_v, sy_v = math.cos(yaw), math.sin(yaw)

        def to_world(u: float, v: float, dz: float) -> Point:
            lx = sx * u
            wx = cx + lx * cy_v + dz * sy_v
            wz = z_front - lx * sy_v + dz * cy_v
            return (wx, y_eye + v, wz)

        # Gold outer rim loop
        rim_pts = [to_world(u, v, 0.0) for u, v in lens_uv]
        rim_pts.append(rim_pts[0])
        add_curved_tube(
            body,
            rim_pts,
            [0.0055] * len(rim_pts),
            "gold",
            "head",
            sides=5,
            cap_start=False,
            cap_end=False,
            smooth=False,
        )

        # Solid tinted lens plate inside the rim
        lens_pts = [to_world(u * 0.90, v * 0.90, 0.003) for u, v in lens_uv] + [
            to_world(u * 0.90, v * 0.90, -0.005) for u, v in lens_uv
        ]
        body.hull(lens_pts, "lenses", "head")

        # Crisp angled upper-left specular reflection bar on each lens
        glint_pts = [
            to_world(-0.018 * sx, 0.014, 0.0055),
            to_world(-0.006 * sx, 0.016, 0.0055),
            to_world(-0.020 * sx, -0.010, 0.0055),
            to_world(-0.028 * sx, -0.008, 0.0055),
            to_world(-0.018 * sx, 0.014, 0.002),
            to_world(-0.006 * sx, 0.016, 0.002),
            to_world(-0.020 * sx, -0.010, 0.002),
        ]
        body.hull(glint_pts, "lens-glint", "head")

        # Gold temple arm running back to the sideburn leaves
        add_curved_tube(
            body,
            [
                to_world(0.034, 0.016, -0.002),
                (sx * 0.106, y_eye + 0.018, 0.068),
                (sx * 0.102, y_eye + 0.010, -0.005),
            ],
            [0.0055, 0.0055, 0.0045],
            "gold",
            "head",
            sides=4,
            smooth=False,
        )


def arm_and_leaf_hand(body: Body, side: str, x_sign: int) -> None:
    """White Vegas jumpsuit sleeve with gold-trimmed flared cuff, slender green parsley wrist,
    and expressive sculpted parsley-leaf hand."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend(
        (0.0, hand_b),
        (wr.y, fore_b),
        (el.y, upper_b),
        (sh.y - 0.02, "chest"),
        axis=1,
        soft=0.045,
    )

    # Shoulder cap pad merging smoothly into jumpsuit chest
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.012 * x_sign, 0.006, 0.0))),
        (0.056, 0.054, 0.056),
        "jumpsuit",
        blend((sh.y - 0.04, upper_b), (sh.y + 0.02, "chest"), soft=0.03),
        u_segs=8,
        v_segs=5,
    )

    # Sleeve from shoulder -> elbow -> flared Vegas cuff wrist
    p_mid_u = sh.lerp(el, 0.5)
    p_mid_f = el.lerp(wr, 0.55)
    cuff_end = wr + (tip - wr).normalized() * 0.018
    add_curved_tube(
        body,
        [tuple(sh), tuple(p_mid_u), tuple(el), tuple(p_mid_f), tuple(wr), tuple(cuff_end)],
        [0.048, 0.042, 0.040, 0.042, 0.052, 0.058],
        "jumpsuit",
        arm_skin,
        sides=8,
        row_parts={4: "gold"},
    )

    # Green parsley stalk wrist emerging from the flared cuff
    palm = wr.lerp(tip, 0.45)
    add_curved_tube(
        body,
        [tuple(wr), tuple(palm)],
        [0.020, 0.024],
        "stem",
        hand_b,
        sides=6,
    )
    add_ellipsoid(body, tuple(palm), (0.026, 0.030, 0.020), "parsley", hand_b, u_segs=7, v_segs=4)

    # 3 crisp parsley-leaf fingers + thumb
    dir_down = (tip - wr).normalized()
    for df, z_off, w_f in ((-0.016, 0.008, 0.012), (0.0, 0.010, 0.014), (0.016, 0.004, 0.012)):
        f0 = palm + Vector((df * x_sign, -0.012, z_off))
        f1 = f0 + dir_down * 0.032 + Vector((df * 0.5 * x_sign, 0.0, 0.008))
        f2 = f1 + dir_down * 0.028 + Vector((0.0, 0.0, 0.006))
        add_leaf_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[w_f * 0.6, w_f, w_f * 0.45],
            thicknesses=[0.006, 0.005, 0.003],
            normal_dir=(0.2 * x_sign, 0.0, 0.98),
            part="leaf",
            skin=hand_b,
            tip_extend=0.006,
        )
    # Thumb
    t0 = palm + Vector((-0.018 * x_sign, 0.002, 0.016))
    t1 = t0 + Vector((-0.016 * x_sign, -0.020, 0.020))
    add_leaf_blade(
        body,
        [tuple(t0), tuple(t1)],
        widths=[0.010, 0.008],
        thicknesses=[0.006, 0.004],
        normal_dir=(0.0, 0.2, 0.98),
        part="parsley",
        skin=hand_b,
        tip_extend=0.006,
    )


def flared_leg_and_suede_shoe(body: Body, side: str, x_sign: int) -> None:
    """Flared white bell-bottom trouser leg with red-and-gold side gusset, subtle root tendrils at
    the cuff, and iconic pointed blue suede shoe resting flat on y = 0."""
    hip, knee, ankle, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    leg_skin = blend(
        (0.0, foot_b),
        (ankle.y + 0.02, shin_b),
        (knee.y, thigh_b),
        (hip.y + 0.02, "hips"),
        axis=1,
        soft=0.055,
    )

    # Flared Vegas bell-bottom trousers
    p_hi = hip.lerp(knee, 0.45)
    p_lo = knee.lerp(ankle, 0.55)
    hem = Vector((ankle.x, 0.088, ankle.z + 0.006))
    add_curved_tube(
        body,
        [tuple(hip + Vector((0.0, 0.03, 0.0))), tuple(p_hi), tuple(knee), tuple(p_lo), tuple(hem)],
        [(0.068, 0.072), (0.060, 0.064), (0.052, 0.056), (0.066, 0.070), (0.084, 0.088)],
        "jumpsuit",
        leg_skin,
        sides=8,
    )

    # Crimson & gold flared side gusset stripe on the outer trouser flare
    g_pts = [
        (knee.x + x_sign * 0.052, knee.y - 0.05, knee.z + 0.008),
        (knee.x + x_sign * 0.052, knee.y - 0.05, knee.z - 0.008),
        (hem.x + x_sign * 0.086, hem.y + 0.006, hem.z + 0.024),
        (hem.x + x_sign * 0.086, hem.y + 0.006, hem.z - 0.024),
        (hem.x + x_sign * 0.068, hem.y + 0.006, hem.z),
    ]
    body.hull(g_pts, "gem-red", leg_skin)
    add_curved_tube(
        body,
        [(knee.x + x_sign * 0.054, knee.y - 0.04, knee.z), (hem.x + x_sign * 0.088, hem.y + 0.008, hem.z)],
        [0.005, 0.007],
        "gold",
        leg_skin,
        sides=4,
        smooth=False,
    )

    # Parsley stem ankle + tiny curled root tendrils peeking under the bell-bottom cuff
    add_curved_tube(
        body,
        [(ankle.x, 0.110, ankle.z), (ankle.x, 0.052, ankle.z + 0.004)],
        [0.026, 0.024],
        "stem",
        shin_b,
        sides=6,
    )
    for dx_r, dz_r in ((0.024, 0.020), (-0.022, 0.018), (0.018, -0.024)):
        add_curved_tube(
            body,
            [
                (ankle.x + x_sign * dx_r * 0.6, 0.092, ankle.z + dz_r * 0.6),
                (ankle.x + x_sign * dx_r * 1.15, 0.072, ankle.z + dz_r * 1.25),
                (ankle.x + x_sign * dx_r * 1.35, 0.055, ankle.z + dz_r * 1.10),
            ],
            [0.0055, 0.0042, 0.0022],
            "roots",
            foot_b,
            sides=4,
        )

    # Iconic pointed blue suede shoe resting flat on y = 0
    fx = ankle.x
    # Sole & low rock'n'roll Cuban heel (y = 0.0 to 0.018)
    sole_pts = [
        (fx + sx * w, y, z)
        for y in (0.0, 0.016)
        for w, z in (
            (0.036, -0.056),
            (0.044, 0.005),
            (0.046, 0.082),
            (0.026, 0.148),
        )
        for sx in (-1, 1)
    ]
    body.hull(sole_pts, "sole", foot_b)

    # Blue suede upper body
    upper_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.034, 0.016, -0.054),
            (0.042, 0.016, 0.008),
            (0.044, 0.016, 0.084),
            (0.022, 0.016, 0.150),
            (0.030, 0.070, -0.042),
            (0.036, 0.072, 0.016),
            (0.036, 0.052, 0.082),
            (0.016, 0.032, 0.144),
        )
        for sx in (-1, 1)
    ]
    body.hull(upper_pts, "suede", foot_b)

    # Darker blue suede toe-cap accent
    cap_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.038, 0.017, 0.095),
            (0.022, 0.017, 0.153),
            (0.031, 0.044, 0.095),
            (0.015, 0.031, 0.147),
        )
        for sx in (-1, 1)
    ]
    body.hull(cap_pts, "suede-trim", foot_b)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("elvis-parsley", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("elvis-parsley-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.82, knee=0.88, waddle=1.8, head=(-7, 6, 3))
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
