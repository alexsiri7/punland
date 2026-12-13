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
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, Rig, Skin, blend, blender, gltf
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
    "eyes": "#F4EFE6",          # warm off-white sclera visible through tinted aviators
    "pupils": "#16161A",        # deep ink crooner pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#3E5E44",       # STYLE.md Leaf: cool half-lidded crooner eyelids
    "brows": "#2A1C1A",         # STYLE.md Ink: cocked crooner brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: classic curled crooner smirk
    "mouth-inside": "#1A1010",  # deeper dark ink interior for `face_mouth_open`
}

# Semi-transparent tinted aviator lenses so his eyes, blinks, and expressions read through the shades.
ALPHA_MATERIALS = {
    "lenses": 0.56,
    "lens-glint": 0.36,
}

#: Centre of `face_mouth_open` (glTF axes, metres), aligned with his curled crooner smirk.
MOUTH_CENTER: Point = (0.002, 1.348, 0.129)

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
    """Athletic tapered white Vegas jumpsuit torso: narrow waist, proud crooner barrel chest,
    broad shoulders, and clean hip contour."""
    profile = [
        # (y, half_width, front_z, back_z)
        (0.675, 0.148, 0.104, -0.102),  # hip seat base
        (0.745, 0.152, 0.112, -0.106),  # hips
        (0.835, 0.134, 0.106, -0.098),  # tailored Vegas waist under belt
        (0.925, 0.150, 0.120, -0.104),  # lower ribcage
        (1.020, 0.176, 0.134, -0.112),  # expanding crooner barrel chest!
        (1.115, 0.196, 0.136, -0.114),  # broad Vegas shoulders
        (1.182, 0.174, 0.112, -0.098),  # upper shoulder slope
        (1.225, 0.102, 0.076, -0.072),  # collar neckline
    ]
    segs = 16
    rings: list[list[Point]] = []
    for y, hw, fz, bz in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            z = fz * sa if sa >= 0 else -bz * sa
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
        (0.0, 0.995, 0.136),
        (0.058, 1.150, 0.136),
        (-0.058, 1.150, 0.136),
        (0.068, 1.225, 0.096),
        (-0.068, 1.225, 0.096),
        (0.0, 1.225, 0.108),
        (0.0, 1.100, 0.145),
        (0.0, 1.050, 0.115),
    ]
    body.hull(v_pts, "parsley", chest_skin)

    # Ribbed stem ridges + curled chest parsley leaf sprig peeking from the open V-neck
    for dx in (-0.018, 0.0, 0.018):
        add_curved_tube(
            body,
            [(dx * 0.5, 1.02, 0.136), (dx, 1.12, 0.140), (dx * 0.9, 1.23, 0.098)],
            [0.006, 0.008, 0.007],
            "stem",
            chest_skin,
            sides=5,
        )
    for (lx, ly, lz, w_l, mat_l) in (
        (0.028, 1.150, 0.142, 0.022, "leaf"),
        (-0.022, 1.128, 0.144, 0.018, "leaf"),
    ):
        add_leaf_blade(
            body,
            [(lx * 0.3, ly - 0.032, lz - 0.012), (lx, ly, lz), (lx * 1.25, ly + 0.022, lz + 0.006)],
            widths=[w_l * 0.5, w_l, w_l * 0.35],
            thicknesses=[0.005, 0.005, 0.003],
            normal_dir=(0.2, 0.3, 0.9),
            part=mat_l,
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
            (sx * 0.016, 0.995, 0.130),
            (sx * 0.074, 1.148, 0.142),
            (sx * 0.120, 1.175, 0.130),
            (sx * 0.098, 1.075, 0.138),
            (sx * 0.014, 0.995, 0.118),
            (sx * 0.068, 1.145, 0.124),
            (sx * 0.110, 1.170, 0.116),
        ]
        body.hull(lapel, "jumpsuit-trim", "chest")


def vegas_belt_and_studs(body: Body) -> None:
    """Showy white-and-gold Vegas belt snug against the waist with ornate oval gold buckle,
    side medallions, and geometric chest rhinestones."""
    belt_y = 0.842
    belt_skin = rigid_skin_at(TORSO_SKIN, (0.0, belt_y, 0.0))

    # Wide fitted Vegas belt band hugging the waist cleanly (no floating side gap!)
    segs = 16
    rings: list[list[Point]] = []
    for dy, rx, rz in ((-0.036, 0.141, 0.112), (0.0, 0.144, 0.115), (0.036, 0.141, 0.112)):
        rings.append([
            (rx * math.cos(a), belt_y + dy, rz * math.sin(a))
            for a in (2 * math.pi * i / segs for i in range(segs))
        ])
    add_loft(body, rings, "jumpsuit-trim", belt_skin, smooth=False)

    # Gold upper & lower belt edging rims
    for dy in (-0.037, 0.037):
        rim_pts = [
            (0.143 * math.cos(a), belt_y + dy, 0.114 * math.sin(a))
            for a in (2 * math.pi * i / segs for i in range(segs))
        ]
        add_curved_tube(body, rim_pts + [rim_pts[0]], [0.0055] * (segs + 1), "gold", belt_skin, sides=4, cap_start=False, cap_end=False)

    # Big showy Vegas buckle in front
    add_ellipsoid(body, (0.0, belt_y, 0.118), (0.056, 0.044, 0.015), "gold", belt_skin, u_segs=8, v_segs=4, smooth=False)
    add_ellipsoid(body, (0.0, belt_y, 0.130), (0.026, 0.022, 0.008), "gem-red", belt_skin, u_segs=6, v_segs=3, smooth=False)

    # Side gold medallions along the belt
    for deg in (-65, -35, 35, 65, 115, -115):
        rad = math.radians(deg)
        mx = 0.145 * math.sin(rad)
        mz = 0.116 * math.cos(rad)
        add_ellipsoid(body, (mx, belt_y, mz), (0.018, 0.020, 0.009), "amber", belt_skin, u_segs=6, v_segs=3, rot_xyz=(0.0, deg, 0.0), smooth=False)

    # Hanging gold belt chain loops at the front hips
    for sx in (1, -1):
        add_curved_tube(
            body,
            [(sx * 0.045, belt_y - 0.025, 0.116), (sx * 0.088, belt_y - 0.068, 0.110), (sx * 0.125, belt_y - 0.025, 0.076)],
            [0.0055, 0.0065, 0.0055],
            "gold",
            belt_skin,
            sides=4,
            smooth=False,
        )

    # Geometric Vegas chest studs along the V-chevron
    stud_coords = [
        (0.095, 1.115, 0.134, "gold"),
        (0.118, 1.070, 0.128, "gem-red"),
        (0.085, 1.035, 0.135, "gold"),
        (0.062, 0.990, 0.130, "gem-teal"),
        (0.110, 0.960, 0.122, "gold"),
    ]
    for sx in (1, -1):
        for x, y, z, mat_name in stud_coords:
            add_ellipsoid(
                body,
                (sx * x, y, z),
                (0.011, 0.011, 0.007),
                mat_name,
                rigid_skin_at(TORSO_SKIN, (sx * x, y, z)),
                u_segs=6,
                v_segs=3,
                smooth=False,
            )


def parsley_head_and_face(body: Body) -> None:
    """Richly fluted botanical parsley stalk neck expanding into an angular sculpted parsley head
    (strong Elvis jaw, cheekbones, chin cleft), framed by LUSH RUFFLED MULTI-LOBED PARSLEY LEAF
    CLUSTERS on the temples, sideburns and back crown, plus a crooked crooner smirk."""
    head_skin = blend((1.20, "chest"), (1.26, "neck"), (1.31, "head"), soft=0.04)

    # Continuous fluted botanical stalk neck + fuller 3D angular parsley head loft!
    profile = [
        # (y, rx, fz, bz, z_off)
        (1.180, 0.058, 0.060, -0.054, 0.010),  # stalk base inside collar
        (1.235, 0.054, 0.058, -0.052, 0.012),  # fluted stalk neck
        (1.285, 0.068, 0.072, -0.062, 0.014),  # strong Elvis jawline base
        (1.335, 0.098, 0.110, -0.086, 0.016),  # angular Elvis jaw & proud chin
        (1.390, 0.110, 0.114, -0.098, 0.014),  # sculpted cheekbones
        (1.455, 0.112, 0.110, -0.102, 0.010),  # brow & temples
        (1.515, 0.098, 0.094, -0.092, 0.004),  # upper forehead under quiff
        (1.555, 0.064, 0.064, -0.064, -0.002),  # crown inside pompadour
    ]
    segs = 18
    rings: list[list[Point]] = []
    for y, rx, fz, bz, z_off in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Crisp botanical celery/parsley stalk fluting (stronger on neck & temples!)
            rib_amp = 0.075 if y < 1.32 else 0.045
            rib = 1.0 + rib_amp * math.cos(8 * a)
            z = (fz * sa if sa >= 0 else -bz * sa) * rib + z_off
            x = rx * ca * rib
            ring.append((x, y, z))
        rings.append(ring)
    add_loft(body, rings, "parsley", head_skin, smooth=True)

    # Prominent dark-green botanical stalk ribs running smoothly up his neck into jaw
    for deg in (-55, -20, 20, 55, 140, -140):
        a = math.radians(deg)
        sa, ca = math.sin(a), math.cos(a)
        add_curved_tube(
            body,
            [(0.056 * sa, 1.190, 0.010 + 0.056 * ca), (0.054 * sa, 1.245, 0.012 + 0.056 * ca), (0.070 * sa, 1.298, 0.014 + 0.070 * ca)],
            [0.0055, 0.005, 0.0045],
            "stem",
            head_skin,
            sides=4,
        )

    # Sculpted angular Elvis nose bridge & confident chin prominence
    body.hull(
        [
            (0.0, 1.388, 0.136),
            (0.017, 1.384, 0.112),
            (-0.017, 1.384, 0.112),
            (0.013, 1.434, 0.118),
            (-0.013, 1.434, 0.118),
            (0.0, 1.372, 0.120),
        ],
        "parsley",
        "head",
    )
    add_ellipsoid(body, (0.0, 1.322, 0.110), (0.036, 0.022, 0.022), "parsley", "head", u_segs=8, v_segs=4)

    # LUSH MULTI-LOBED CURLED PARSLEY SIDEBURN CLUSTERS (real botanical sprig texture, not cardboard fins!)
    for sx in (1, -1):
        sideburn_fronds = [
            # (yb, zb, dx, dy, dz, w, part) — upper, mid & lower ruffled triple-lobe parsley sprigs
            (1.462, 0.024, 0.058, 0.026, 0.032, 0.034, "leaf"),
            (1.434, 0.004, 0.072, 0.012, 0.008, 0.036, "parsley"),
            (1.404, 0.026, 0.068, -0.014, 0.036, 0.036, "leaf"),
            (1.376, -0.006, 0.074, -0.022, 0.004, 0.032, "stem"),
            (1.362, 0.024, 0.060, -0.032, 0.028, 0.028, "wilt" if sx == 1 else "leaf"),
            (1.392, -0.026, 0.058, -0.014, -0.018, 0.026, "leaf"),
        ]
        for yb, zb, dx, dy, dz, w, part in sideburn_fronds:
            p0 = (sx * 0.090, yb, zb)
            p1 = (sx * (0.090 + dx * 0.55), yb + dy * 0.45 + 0.010, zb + dz * 0.6)
            p2 = (sx * (0.090 + dx), yb + dy, zb + dz)
            add_leaf_blade(
                body,
                [p0, p1, p2],
                widths=[w * 0.55, w, w * 0.48],
                thicknesses=[0.011, 0.010, 0.004],
                normal_dir=(sx * 0.35, 0.35, 0.85),
                part=part,
                skin="head",
                tip_extend=0.014,
            )

    # Lush multi-tiered back parsley crown cluster framing the back of the head cleanly above the collar
    back_fronds = [
        (-0.072, 1.460, -0.068, -0.062, 0.048, -0.058, "leaf"),
        (-0.032, 1.472, -0.084, -0.028, 0.056, -0.068, "parsley"),
        (0.000, 1.462, -0.088, 0.000, 0.060, -0.072, "leaf"),
        (0.032, 1.472, -0.084, 0.028, 0.056, -0.068, "parsley"),
        (0.072, 1.460, -0.068, 0.062, 0.048, -0.058, "leaf"),
        (-0.058, 1.418, -0.068, -0.058, 0.016, -0.044, "wilt"),
        (0.000, 1.415, -0.078, 0.000, 0.018, -0.054, "stem"),
        (0.058, 1.418, -0.068, 0.058, 0.016, -0.044, "leaf"),
    ]
    for bx, by, bz, dx, dy, dz, part in back_fronds:
        add_leaf_blade(
            body,
            [(bx, by, bz), (bx + dx * 0.5, by + dy * 0.5, bz + dz * 0.55), (bx + dx, by + dy, bz + dz)],
            widths=[0.020, 0.034, 0.015],
            thicknesses=[0.011, 0.010, 0.004],
            normal_dir=(0.0, 0.4, -0.9),
            part=part,
            skin="head",
            tip_extend=0.012,
        )

    # Full face.ts eye parts (`eyes`, `pupils`, `eye-shine`, `eyelids`), both eyes of each part in
    # one material, seated cleanly on the parsley cheekbones behind the tinted aviator lenses.
    for sx in (1, -1):
        ex, ey, ez = sx * 0.047, 1.416, 0.1125
        yaw = sx * 16.0
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.021, 0.017, 0.010),
            "eyes",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
            smooth=True,
        )
        add_ellipsoid(
            body,
            (ex + sx * 0.001, ey - 0.001, ez + 0.0082),
            (0.0095, 0.0105, 0.005),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
            smooth=True,
        )
        add_ellipsoid(
            body,
            (ex - 0.004, ey + 0.004, ez + 0.0112),
            (0.0042, 0.0042, 0.0025),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            smooth=False,
        )
        # Cool relaxed half-lidded crooner upper eyelids (drop cleanly over eyes on blink, lift on surprised)
        add_ellipsoid(
            body,
            (ex, ey + 0.0095, ez + 0.0045),
            (0.0228, 0.010, 0.0110),
            "eyelids",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
            smooth=True,
        )

    # Expressive cocked crooner brows just above the gold shades rim
    add_curved_tube(
        body,
        [(0.016, 1.460, 0.123), (0.048, 1.476, 0.120), (0.080, 1.466, 0.104)],
        [0.006, 0.0085, 0.005],
        "brows",
        "head",
        sides=5,
        smooth=False,
    )
    add_curved_tube(
        body,
        [(-0.016, 1.458, 0.123), (-0.048, 1.466, 0.120), (-0.080, 1.458, 0.104)],
        [0.006, 0.0085, 0.005],
        "brows",
        "head",
        sides=5,
        smooth=False,
    )

    # Iconic asymmetric curled Elvis smirk ("curls his leaf at everyone"), sized inside
    # 0.75 * half-eye-spacing so face.ts surprised morphs tuck the smirk cleanly under face_mouth_open.
    add_curved_tube(
        body,
        [
            (-0.031, 1.345, 0.120),
            (-0.008, 1.343, 0.126),
            (0.014, 1.347, 0.125),
            (0.032, 1.356, 0.119),
        ],
        [0.0042, 0.0060, 0.0062, 0.0042],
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
    """Iconic gold-rimmed Elvis aviator sunglasses with double brow bar, tinted dusk-blue lenses
    (semi-transparent so eyes, blinks, and expressions read through them), and subtle diagonal glints."""
    y_eye = 1.416
    z_front = 0.131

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
        [(-0.018, y_eye + 0.008, z_front + 0.003), (0.0, y_eye + 0.012, z_front + 0.006), (0.018, y_eye + 0.008, z_front + 0.003)],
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
            [0.0050] * len(rim_pts),
            "gold",
            "head",
            sides=5,
            cap_start=False,
            cap_end=False,
            smooth=False,
        )

        # Thin tinted lens plate inside the rim (clears eyes/eyelids behind it in all expressions)
        lens_pts = [to_world(u * 0.92, v * 0.92, 0.0018) for u, v in lens_uv] + [
            to_world(u * 0.92, v * 0.92, -0.0012) for u, v in lens_uv
        ]
        body.hull(lens_pts, "lenses", "head")

        # Subtle angled upper-left specular reflection bar placed clear of the pupil
        glint_pts = [
            to_world(-0.024 * sx, 0.017, 0.0032),
            to_world(-0.015 * sx, 0.018, 0.0032),
            to_world(-0.025 * sx, -0.006, 0.0032),
            to_world(-0.031 * sx, -0.004, 0.0032),
            to_world(-0.024 * sx, 0.017, 0.0016),
            to_world(-0.015 * sx, 0.018, 0.0016),
            to_world(-0.025 * sx, -0.006, 0.0016),
        ]
        body.hull(glint_pts, "lens-glint", "head")

        # Gold temple arm running back to the sideburn leaves
        add_curved_tube(
            body,
            [
                to_world(0.034, 0.016, -0.002),
                (sx * 0.106, y_eye + 0.018, 0.072),
                (sx * 0.102, y_eye + 0.010, -0.005),
            ],
            [0.0055, 0.0055, 0.0045],
            "gold",
            "head",
            sides=4,
            smooth=False,
        )


def build_open_mouth(rig: Rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """`face_mouth_open` node riding the `head` bone: a dark sculpted crooner open-mouth 'ah'
    centred at `MOUTH_CENTER` so the engine scales it cleanly from 0 to 1.6x without z-fighting
    or floating."""
    bm = bmesh.new()
    rx, ry = 0.027, 0.0165
    rz_front, rz_back = 0.0065, 0.0075
    u_segs, v_segs = 12, 6

    def mouth_point(nx: float, ny: float, nz: float) -> Point:
        # Subtle crooner smile arch: slight upper-lip flatness and signature right-side (+X) curl
        x = rx * nx
        y = ry * ny + 0.0020 * nx + (0.0018 * (1.0 - nx * nx) if ny > 0 else 0.0)
        # Curve back smoothly along the parsley cheek contour so corners tuck into the face at 1.6x
        cheek_curve = -8.0 * x * x
        z = cheek_curve + (rz_front * nz if nz >= 0 else rz_back * nz)
        return (x, y, z)

    rings: list[list[bmesh.types.BMVert]] = []
    for iv in range(1, v_segs):
        phi = -0.5 * math.pi + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        ring_v: list[bmesh.types.BMVert] = []
        for iu in range(u_segs):
            th = 2.0 * math.pi * iu / u_segs
            p = mouth_point(cp * math.cos(th), sp, cp * math.sin(th))
            ring_v.append(bm.verts.new(blender(p)))
        rings.append(ring_v)

    pole_bot = bm.verts.new(blender(mouth_point(0.0, -1.0, 0.0)))
    pole_top = bm.verts.new(blender(mouth_point(0.0, 1.0, 0.0)))
    faces: list[bmesh.types.BMFace] = []
    for iu in range(u_segs):
        jn = (iu + 1) % u_segs
        faces.append(bm.faces.new((pole_bot, rings[0][jn], rings[0][iu])))
        faces.append(bm.faces.new((rings[-1][iu], rings[-1][jn], pole_top)))
    for r0, r1 in zip(rings[:-1], rings[1:], strict=True):
        for iu in range(u_segs):
            jn = (iu + 1) % u_segs
            faces.append(bm.faces.new((r0[iu], r0[jn], r1[jn], r1[iu])))
    for f in faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=faces)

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
    obj.matrix_world = Matrix.Translation(blender(MOUTH_CENTER))
    return obj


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

    # Green parsley stalk wrist emerging from the flared cuff + sculpted botanical hand!
    palm = wr.lerp(tip, 0.44)
    add_curved_tube(
        body,
        [tuple(wr), tuple(palm), tuple(palm + (tip - wr).normalized() * 0.022)],
        [(0.020, 0.018), (0.027, 0.020), (0.024, 0.016)],
        "parsley",
        hand_b,
        sides=8,
        row_parts={0: "stem"},
    )

    # 4 gracefully curved parsley-leaf fingers + opposable thumb (organic, not 3 flat prongs!)
    dir_down = (tip - wr).normalized()
    for df, z_off, flen in ((-0.018, 0.004, 0.048), (-0.006, 0.009, 0.056), (0.006, 0.008, 0.054), (0.017, 0.002, 0.044)):
        f0 = palm + Vector((df * x_sign, -0.012, z_off))
        f1 = f0 + dir_down * (flen * 0.55) + Vector((-0.004 * x_sign, 0.0, 0.012))
        f2 = f1 + dir_down * (flen * 0.45) + Vector((-0.006 * x_sign, 0.0, 0.014))
        add_curved_tube(body, [tuple(f0), tuple(f1), tuple(f2)], [0.0072, 0.0062, 0.0038], "leaf", hand_b, sides=5)
    # Opposable thumb
    t0 = palm + Vector((-0.020 * x_sign, 0.000, 0.014))
    t1 = t0 + Vector((-0.016 * x_sign, -0.018, 0.018))
    t2 = t1 + Vector((-0.008 * x_sign, -0.014, 0.012))
    add_curved_tube(body, [tuple(t0), tuple(t1), tuple(t2)], [0.0082, 0.0068, 0.0042], "parsley", hand_b, sides=5)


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

    # SCULPTED POINTED BLUE SUEDE ROCK'N'ROLL LOAFERS resting flat on y = 0
    fx = ankle.x
    sh_segs = 10
    # Contoured outsole with distinct Cuban heel step (y = 0.0 to 0.020)
    sole_stations = [
        (0.000, 0.046, 0.156, -0.056),
        (0.012, 0.047, 0.157, -0.057),
        (0.020, 0.045, 0.153, -0.055),
    ]
    sole_rings = []
    for y, w, fz, bz in sole_stations:
        cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
        sole_rings.append([
            (fx + w * (0.64 if math.cos(2 * math.pi * i / sh_segs) > 0.65 else 0.96) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
            for i in range(sh_segs)
        ])
    add_loft(body, sole_rings, "sole", foot_b, smooth=False)

    # Sculpted blue suede loafer vamp & tapered pointed toe box
    shoe_stations = [
        (0.019, 0.043, 0.152, -0.054),
        (0.032, 0.044, 0.148, -0.055),
        (0.048, 0.041, 0.122, -0.050),
        (0.066, 0.037, 0.074, -0.044),
        (0.080, 0.032, 0.036, -0.038),
    ]
    shoe_rings = []
    for y, w, fz, bz in shoe_stations:
        cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
        shoe_rings.append([
            (fx + w * (0.62 if math.cos(2 * math.pi * i / sh_segs) > 0.65 else 0.95) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
            for i in range(sh_segs)
        ])
    add_loft(body, shoe_rings, "suede", foot_b, smooth=True)

    # Darker blue suede pointed toe-cap + gold Elvis loafer horsebit buckle bar across vamp!
    cap_stations = [
        (0.020, 0.040, 0.155, 0.095),
        (0.031, 0.038, 0.150, 0.095),
        (0.042, 0.031, 0.128, 0.096),
    ]
    cap_rings = []
    for y, w, fz, bz in cap_stations:
        cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
        cap_rings.append([
            (fx + w * (0.60 if math.cos(2 * math.pi * i / 8) > 0.5 else 0.94) * math.sin(2 * math.pi * i / 8), y, cz + rz * math.cos(2 * math.pi * i / 8))
            for i in range(8)
        ])
    add_loft(body, cap_rings, "suede-trim", foot_b, smooth=True)
    add_curved_tube(body, [(fx - 0.022, 0.062, 0.074), (fx, 0.066, 0.080), (fx + 0.022, 0.062, 0.074)], [0.004, 0.005, 0.004], "gold", foot_b, sides=4, smooth=False)


def _stitch_side_by_side(paths: Sequence[str], out_path: str) -> None:
    """Stitches same-sized PNG renders horizontally into `out_path` using Blender's image API."""
    imgs = [bpy.data.images.load(p, check_existing=False) for p in paths]
    w, h = imgs[0].size[0], imgs[0].size[1]
    total_w = w * len(imgs)
    combined = bpy.data.images.new("stitched", width=total_w, height=h, alpha=True)
    # Copy row by row (Blender stores pixels bottom-to-top as flat RGBA floats).
    buf = [0.0] * (total_w * h * 4)
    for idx, img in enumerate(imgs):
        px = list(img.pixels)
        x_off = idx * w
        for row in range(h):
            src = row * w * 4
            dst = (row * total_w + x_off) * 4
            buf[dst : dst + w * 4] = px[src : src + w * 4]
        bpy.data.images.remove(img)
    combined.pixels.foreach_set(buf)
    combined.filepath_raw = out_path
    combined.file_format = "PNG"
    combined.save()
    bpy.data.images.remove(combined)


def _render_face_previews(
    rig: Rig,
    body_obj: bpy.types.Object,
    mouth_open: bpy.types.Object,
    folder: str,
) -> None:
    """Renders `talk.png` (shut vs 1.6x open mouth side by side from cam_main's front-above angle)
    and `expressions.png` (neutral, blink, and surprised using the exact three3d/face.ts math)."""
    from lib.preview import camera, render

    rig.play(bpy.data.actions["idle"], 0)
    # Close-up camera matching cam_main's slight downward angle (~8 deg above horizontal)
    look_at = blender((0.0, 1.430, 0.04))
    cam = camera("face-closeup", look_at + blender((0.0, 0.22, 1.5)), look_at, ortho=0.52)

    # 1. talk.png: mouth shut (hidden) vs mouth open (shown at 1.6x scale)
    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")
    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    render(shut_path, cam, 512, 512)
    mouth_open.hide_render = False
    mouth_open.scale = (1.6, 1.6, 1.6)
    render(open_path, cam, 512, 512)
    _stitch_side_by_side([shut_path, open_path], os.path.join(folder, "talk.png"))
    os.remove(shut_path)
    os.remove(open_path)

    # 2. expressions.png: neutral, blink, surprised (exact port of frontend/src/presentation/three3d/face.ts)
    mesh = body_obj.data
    orig_co = [v.co.copy() for v in mesh.vertices]
    mat_names = [m.name.split(".")[0] for m in mesh.materials]
    part_verts: dict[str, set[int]] = {}
    for poly in mesh.polygons:
        mname = mat_names[poly.material_index]
        if mname in ("eyes", "pupils", "eye-shine", "eyelids", "brows", "mouth"):
            part_verts.setdefault(mname, set()).update(poly.vertices)

    def eye_centres(verts: set[int]) -> tuple[Vector, Vector, float]:
        left = [gltf(orig_co[i]) for i in verts if gltf(orig_co[i]).x < 0]
        right = [gltf(orig_co[i]) for i in verts if gltf(orig_co[i]).x >= 0]

        def bounds(pts: list[Vector]) -> tuple[Vector, Vector]:
            lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
            hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
            return lo, hi

        l_lo, l_hi = bounds(left)
        r_lo, r_hi = bounds(right)
        return (l_lo + l_hi) * 0.5, (r_lo + r_hi) * 0.5, l_hi.y - l_lo.y

    eye_l, eye_r, eye_size = eye_centres(part_verts["eyes"])
    pup_l, pup_r, _ = eye_centres(part_verts["pupils"])

    # Smile bounds (matching smileOf in face.ts)
    half = (eye_r.x - eye_l.x) * 0.5
    mouth_mid = [gltf(orig_co[i]) for i in part_verts["mouth"] if abs(gltf(orig_co[i]).x) < 0.75 * half]
    m_min_y = min(p.y for p in mouth_mid)
    m_max_y = max(p.y for p in mouth_mid)
    m_top = m_min_y + 0.5 * (m_max_y - m_min_y)
    smile_pts = [p for p in mouth_mid if p.y <= m_top]
    smile_lo = Vector((min(p.x for p in smile_pts), min(p.y for p in smile_pts), min(p.z for p in smile_pts)))
    smile_hi = Vector((max(p.x for p in smile_pts), max(p.y for p in smile_pts), max(p.z for p in smile_pts)))
    smile_centre = (smile_lo + smile_hi) * 0.5
    smile_centre.z = smile_hi.z

    def scale_about(p: Vector, c: Vector, by: float) -> Vector:
        return (p - c) * by + c

    def squash_y(p: Vector, c: Vector, by: float) -> Vector:
        return Vector((p.x, c.y + (p.y - c.y) * by, p.z))

    def apply_expression(mode: str) -> None:
        for i, v in enumerate(mesh.vertices):
            v.co = orig_co[i].copy()
        if mode == "neutral":
            mouth_open.hide_render = True
            mouth_open.scale = (1.0, 1.0, 1.0)
        elif mode == "blink":
            mouth_open.hide_render = True
            mouth_open.scale = (1.0, 1.0, 1.0)
            for name in ("eyes", "pupils", "eye-shine"):
                for i in part_verts.get(name, ()):
                    p = gltf(orig_co[i])
                    eye = eye_l if p.x < 0 else eye_r
                    mesh.vertices[i].co = blender(squash_y(p, eye, 0.08))
            for i in part_verts.get("eyelids", ()):
                p = gltf(orig_co[i])
                mesh.vertices[i].co = blender(p + Vector((0.0, -0.42 * eye_size, 0.02 * eye_size)))
            for i in part_verts.get("brows", ()):
                p = gltf(orig_co[i])
                mesh.vertices[i].co = blender(p + Vector((0.0, -0.08 * eye_size, 0.0)))
        elif mode == "surprised":
            mouth_open.hide_render = False
            mouth_open.scale = (1.0, 1.0, 1.0)
            for name in ("eyes", "eye-shine"):
                for i in part_verts.get(name, ()):
                    p = gltf(orig_co[i])
                    eye = eye_l if p.x < 0 else eye_r
                    mesh.vertices[i].co = blender(scale_about(p, eye, 1.18))
            for i in part_verts.get("pupils", ()):
                p = gltf(orig_co[i])
                eye = eye_l if p.x < 0 else eye_r
                own = pup_l if p.x < 0 else pup_r
                moved = scale_about(p, own, 0.72) + (scale_about(own, eye, 1.18) - own)
                mesh.vertices[i].co = blender(moved)
            for i in part_verts.get("eyelids", ()):
                p = gltf(orig_co[i])
                eye = eye_l if p.x < 0 else eye_r
                mesh.vertices[i].co = blender(scale_about(p, eye, 1.18) + Vector((0.0, 0.22 * eye_size, 0.0)))
            for i in part_verts.get("brows", ()):
                p = gltf(orig_co[i])
                mesh.vertices[i].co = blender(p + Vector((0.0, 0.30 * eye_size, -0.04 * eye_size)))
            for i in part_verts.get("mouth", ()):
                p = gltf(orig_co[i])
                if abs(p.x) < 0.75 * half and p.y <= m_top:
                    mesh.vertices[i].co = blender(scale_about(p, smile_centre, 0.35))
        mesh.update()

    expr_paths = []
    for mode in ("neutral", "blink", "surprised"):
        apply_expression(mode)
        p = os.path.join(folder, f"_expr_{mode}.png")
        render(p, cam, 512, 512)
        expr_paths.append(p)
    apply_expression("neutral")
    _stitch_side_by_side(expr_paths, os.path.join(folder, "expressions.png"))
    for p in expr_paths:
        os.remove(p)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {
        part: material(part, hex_colour, alpha=ALPHA_MATERIALS.get(part, 1.0))
        for part, hex_colour in COLOURS.items()
    }
    rig = armature("elvis-parsley", BIPED)
    body = Body(materials)
    build_body(body)
    body_obj = body.finish("elvis-parsley-body", rig.object)
    mouth_open = build_open_mouth(rig, materials)
    anchors(rig, BIPED)
    style = Style(stride=0.82, knee=0.88, waddle=1.8, head=(-7, 6, 3))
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
            room="pub",
            clips=("idle", "talk", "walk", "sit"),
        )
        _render_face_previews(rig, body_obj, mouth_open, os.path.abspath(args.previews))


main()
