"""Husk (#343), the eager Siberian husky half of private detectives Starchy & Husk (Act 3 lead):
a tall, sculpted grey-and-white Siberian husky with cupped perked ears, a dark husky forehead
blaze and white facial mask, swept layered cheek ruffs, expressive hooded ice-blue eyes, an
eager grin with a tiny pink tongue peek, a plush sweeping curled husky plume tail, wearing a
tailored tweed detective's flat cap between his ears, a fitted notched-hem tweed waistcoat with
welt pockets, brass buttons and pocket-watch chain over a rolled-sleeve cream shirt and
slate-blue tie, creased dark trousers and laced brown brogues, holding a turned-walnut and
brass magnifying glass in his right paw. About 1.58 m tall to his ear tips.

    blender -b --factory-startup --python art/blender/husk.py -- \\
        --out frontend/public/models/characters/husk.glb \\
        [--previews docs/screenshots/blender/husk]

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

COLOURS = {
    "fur-grey": "#586274",      # classic Siberian husky slate-grey coat
    "fur-dark": "#3A404E",      # husky ear tips, nose, paw pads & tail dorsal accent
    "fur-white": "#E8E4DC",     # STYLE.md UI text: creamy-white husky mask, cheek ruffs & belly
    "ear-inner": "#B88A88",     # muted warm inner ear
    "tongue": "#C46A68",        # friendly eager husky grin tongue peek
    "tweed": "#6C5E52",         # warm dusk detective tweed waistcoat & flat cap
    "tweed-dark": "#4A403A",    # cap peak, waistcoat trim, welt pockets & belt
    "shirt": "#D9CDB4",         # STYLE.md Flyer paper: rolled-sleeve detective shirt
    "tie": "#4F6A8A",           # STYLE.md Hoodie blue: slate-blue detective tie
    "pants": "#2F2D35",         # STYLE.md Road: dark detective slacks
    "shoes": "#785038",         # warm polished brown leather detective brogues
    "shoes-dark": "#5A3A28",    # brogue toe-cap, heel counter & leather welt accent
    "sole": "#1C1D22",          # STYLE.md UI ground: outsole & heel block
    "brass": "#E3C58A",         # STYLE.md Sign gold: magnifying glass rim, buttons, buckle & watch chain
    "walnut": "#5A332D",        # STYLE.md Brick shade: turned magnifying glass handle
    "lens": "#8BB5B8",          # stylized opaque two-tone magnifying glass lens
    "lens-shine": "#E8E4DC",    # crisp diagonal specular highlight on lens
    "iris-ice": "#70B4CC",      # bright arctic Siberian husky ice-blue iris
    "eyes": "#E8E4DC",          # bright friendly sclera
    "pupils": "#16161A",        # crisp dark pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm catchlight
    "eyelids": "#4A5262",       # husky hooded upper lids
    "brows": "#E8E4DC",         # signature white husky eyebrow pips
    "mouth": "#26272E",         # eager friendly grin line
}

HEIGHT = 1.58

# Plush curled Siberian husky tail sweeping cheerfully up behind him
TAIL = [
    (0.0, 0.725, -0.112),
    (0.0, 0.790, -0.220),
    (0.0, 0.915, -0.268),
    (0.0, 1.015, -0.228),
]

BIPED = Biped(
    spine=(
        (0.0, 0.725, -0.004),  # hips
        (0.0, 0.885, 0.002),   # spine
        (0.0, 1.055, 0.008),   # chest
        (0.0, 1.195, 0.014),   # neck
        (0.0, 1.275, 0.020),   # head
        (0.0, 1.465, 0.014),   # crown (top of flat cap)
    ),
    arm=(
        (0.175, 1.120, 0.002),  # athletic shoulder
        (0.224, 0.925, 0.028),  # elbow (rolled sleeve)
        (0.195, 0.775, 0.115),  # wrist angled eagerly forward
        (0.175, 0.710, 0.168),  # husky paw tip
    ),
    leg=(
        (0.075, 0.720, -0.004),  # hip
        (0.078, 0.410, 0.015),   # knee
        (0.080, 0.088, -0.006),  # ankle
        (0.080, 0.020, 0.130),   # brogue toe
    ),
    back=(0.0, 1.020, -0.140),
    ears=((0.068, 1.410, -0.004), (0.108, HEIGHT, 0.012)),
    tail=tuple(TAIL),
    hand=(0.185, 0.742, 0.142),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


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
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    bm_rings = [[bm.verts.new(blender(p)) for p in ring] for ring in rings]
    n = len(bm_rings[0])
    buckets: dict[str, list[bmesh.types.BMFace]] = {}
    all_faces: list[bmesh.types.BMFace] = []
    for row_i, (r0, r1) in enumerate(zip(bm_rings, bm_rings[1:], strict=False)):
        p_name = row_parts.get(row_i, part) if row_parts else part
        bucket = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                bucket.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if cap_start and n >= 3:
        c0 = Vector(pole_start) if pole_start else sum((Vector(p) for p in rings[0]), Vector((0.0, 0.0, 0.0))) / n
        vc = bm.verts.new(blender(tuple(c0)))
        p_name = row_parts.get(0, part) if row_parts else part
        bucket = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((vc, bm_rings[0][j], bm_rings[0][i]))
                bucket.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if cap_end and n >= 3:
        c1 = Vector(pole_end) if pole_end else sum((Vector(p) for p in rings[-1]), Vector((0.0, 0.0, 0.0))) / n
        vc = bm.verts.new(blender(tuple(c1)))
        p_name = row_parts.get(len(rings) - 2, part) if row_parts else part
        bucket = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((vc, bm_rings[-1][i], bm_rings[-1][j]))
                bucket.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if all_faces:
        bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    for p_name, fl in buckets.items():
        _assign_part_and_skin(body, fl, p_name, skin, smooth=smooth, recalc_normals=False)
    return all_faces


def add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    smooth: bool = True,
    close_u: bool = False,
    rim_part: str | None = None,
) -> list[bmesh.types.BMFace]:
    """Watertight thick shell between matching outer and inner grids (rows x cols)."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    main_faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    u_lim = cols if close_u else cols - 1
    for r in range(rows - 1):
        for c in range(u_lim):
            cn = (c + 1) % cols
            main_faces.append(bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c])))
            main_faces.append(bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn])))
    for c in range(u_lim):
        cn = (c + 1) % cols
        rim_faces.append(bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn])))
        rim_faces.append(bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c])))
    if not close_u:
        for r in range(rows - 1):
            rim_faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
            rim_faces.append(bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1])))
    all_faces = main_faces + rim_faces
    bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    _assign_part_and_skin(body, main_faces, part, skin, smooth=smooth, recalc_normals=False)
    _assign_part_and_skin(body, rim_faces, rim_part or part, skin, smooth=False, recalc_normals=False)
    return all_faces


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    sides: int,
    part: str,
    skin: Skin | None,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    rings: list[list[Point]] = []
    prev_n = None
    for idx, p in enumerate(pts):
        if idx == 0:
            t = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[idx + 1] - pts[idx - 1]).normalized()
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            n_vec = t.cross(ref).normalized()
        else:
            n_vec = prev_n - t * prev_n.dot(t)
            if n_vec.length < 1e-5:
                ref = Vector((0.0, 1.0, 0.0)) if abs(t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
                n_vec = t.cross(ref).normalized()
            else:
                n_vec.normalize()
        b_vec = t.cross(n_vec).normalized()
        prev_n = n_vec
        r = radii[idx]
        ra, rb = (r, r) if isinstance(r, (int, float)) else r
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            v = p + n_vec * (math.cos(ang) * ra) + b_vec * (math.sin(ang) * rb)
            ring.append((v.x, v.y, v.z))
        rings.append(ring)
    return add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=smooth, row_parts=row_parts)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    rings_v: int = 6,
    sides: int = 10,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    tx, ty, tz = (math.radians(a) for a in rot_xyz)
    cosx, sinx = math.cos(tx), math.sin(tx)
    cosy, siny = math.cos(ty), math.sin(ty)
    cosz, sinz = math.cos(tz), math.sin(tz)

    def xform(x: float, y: float, z: float) -> Point:
        x1 = x * cosz - y * sinz
        y1 = x * sinz + y * cosz
        y2 = y1 * cosx - z * sinx
        z2 = y1 * sinx + z * cosx
        x3 = x1 * cosy + z2 * siny
        z3 = -x1 * siny + z2 * cosy
        return (cx + x3, cy + y2, cz + z3)

    rings: list[list[Point]] = []
    for i in range(1, rings_v):
        phi = -0.5 * math.pi + math.pi * i / rings_v
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for s in range(sides):
            th = 2.0 * math.pi * s / sides
            ring.append(xform(rx * cp * math.cos(th), ry * sp, rz * cp * math.sin(th)))
        rings.append(ring)
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        smooth=smooth,
        pole_start=xform(0.0, -ry, 0.0),
        pole_end=xform(0.0, ry, 0.0),
    )


def catmull_rom(pts: Sequence[Point], samples_per_seg: int = 2) -> list[Vector]:
    """Smooth Catmull-Rom subdivision of a 3D control polyline."""
    vs = [Vector(p) for p in pts]
    if len(vs) < 2:
        return vs
    padded = [vs[0] + (vs[0] - vs[1])] + vs + [vs[-1] + (vs[-1] - vs[-2])]
    out: list[Vector] = []
    for i in range(len(vs) - 1):
        p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
        for k in range(samples_per_seg):
            t = k / samples_per_seg
            t2, t3 = t * t, t * t * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pos)
    out.append(vs[-1])
    return out


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_detective_waistcoat(body: Body) -> None:
    """Tailored Edwardian detective tweed waistcoat with notched front hem, welt pockets,
    brass buttons & watch chain with fob over a crisp cream shirt, folded collar, slate-blue
    tie, dark belt & brass buckle, and a layered feathery white husky neck ruff."""
    # Dark detective trouser pelvis & upper hip block (cleanly seated under waistcoat)
    pelvis_profile = [
        (0.675, 0.136, 0.098, -0.098),
        (0.735, 0.142, 0.102, -0.102),
        (0.805, 0.134, 0.098, -0.096),
        (0.845, 0.130, 0.096, -0.094),
    ]
    segs = 16
    p_rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in pelvis_profile
    ]
    add_loft(body, p_rings, "pants", TORSO_SKIN, smooth=True)

    # Dark leather belt with gleaming brass buckle peeking neatly at the waistcoat notch
    belt_y = 0.788
    belt_skin = rigid_skin_at(TORSO_SKIN, (0.0, belt_y, 0.0))
    b_rings = [
        [(rx * math.cos(a), belt_y + dy, rz * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for dy, rx, rz in ((-0.017, 0.141, 0.103), (0.017, 0.140, 0.102))
    ]
    add_loft(body, b_rings, "tweed-dark", belt_skin, smooth=False)
    add_ellipsoid(body, (0.0, belt_y, 0.104), (0.020, 0.016, 0.008), "brass", belt_skin, rings_v=4, sides=6, smooth=False)

    # Cream dress shirt torso core (shows cleanly in V-neck and below shoulders)
    shirt_profile = [
        (0.820, 0.128, 0.098, -0.092),
        (0.960, 0.146, 0.114, -0.102),
        (1.080, 0.160, 0.116, -0.102),
        (1.160, 0.146, 0.100, -0.094),
        (1.208, 0.092, 0.076, -0.074),
    ]
    s_rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / 14 for i in range(14))]
        for y, hw, fz, bz in shirt_profile
    ]
    add_loft(body, s_rings, "shirt", TORSO_SKIN, smooth=True)

    # Fitted tailored tweed waistcoat loft with sculpted notched front hem (no floating triangles!)
    # Angles around torso: a=0 is +X, pi/2 is +Z front, pi is -X, 3pi/2 is -Z back.
    w_segs = 20
    w_levels = [
        # (y_base, hw, fz, bz, front_notch_drop, center_cutout)
        (0.768, 0.146, 0.110, -0.104, -0.038, 0.026),  # tailored notched hem points on front left/right!
        (0.818, 0.142, 0.109, -0.102, 0.000, 0.000),   # fitted athletic waist
        (0.900, 0.149, 0.116, -0.106, 0.000, 0.000),   # mid torso
        (1.000, 0.164, 0.125, -0.112, 0.000, 0.000),   # deep chest
        (1.095, 0.172, 0.124, -0.110, 0.000, 0.000),   # broad shoulders
        (1.162, 0.156, 0.106, -0.102, 0.000, 0.000),   # shoulder slope
        (1.196, 0.102, 0.082, -0.078, 0.000, 0.000),   # collar line
    ]
    # Build waistcoat as a solid open-front shell at the V-neck and closed below y=0.995
    # Using a contoured loft for the waist/chest plus crisp V-neck lapel shell
    vest_rings: list[list[Point]] = []
    for lvl_i, (yb, hw, fz, bz, drop, cutout) in enumerate(w_levels):
        ring: list[Point] = []
        for i in range(w_segs):
            a = 2.0 * math.pi * i / w_segs
            ca, sa = math.cos(a), math.sin(a)
            y = yb
            if lvl_i == 0 and sa > 0.2:
                # Two sleek pointed waistcoat tips at ca ~ +-0.45, notched up at center front (ca=0)
                tip_weight = math.exp(-((abs(ca) - 0.44) / 0.24) ** 2) * sa
                center_notch = math.exp(-(ca / 0.18) ** 2) * sa
                y = yb + drop * tip_weight + cutout * center_notch
            z = (fz if sa >= 0 else -bz) * sa
            x = hw * ca
            # Pull front-center of upper rows slightly back so cream shirt V-front shows cleanly
            if lvl_i >= 4 and sa > 0.55 and abs(ca) < 0.52:
                z -= 0.022 * ((lvl_i - 3) / 3.0) * (1.0 - abs(ca) / 0.55)
            ring.append((x, y, z))
        vest_rings.append(ring)
    add_loft(body, vest_rings, "tweed", TORSO_SKIN, smooth=True)

    # Crisp folded cream shirt collar points & front V-placket standing proud over waistcoat V
    body.hull(
        [
            (0.0, 0.995, 0.126),
            (0.068, 1.158, 0.114),
            (-0.068, 1.158, 0.114),
            (0.058, 1.206, 0.086),
            (-0.058, 1.206, 0.086),
            (0.0, 1.100, 0.130),
            (0.0, 1.100, 0.096),
        ],
        "shirt",
        "chest",
    )
    collar_skin = blend((1.12, "chest"), (1.20, "neck"), soft=0.04)
    for sx in (-1, 1):
        # Sharp angled shirt collar wings
        body.hull(
            [
                (sx * 0.015, 1.200, 0.095),
                (sx * 0.070, 1.190, 0.094),
                (sx * 0.058, 1.142, 0.122),
                (sx * 0.020, 1.158, 0.122),
                (sx * 0.015, 1.194, 0.080),
                (sx * 0.058, 1.142, 0.106),
            ],
            "shirt",
            collar_skin,
        )
        # Tailored dark-tweed waistcoat V-neck lapels framing the shirt & tie cleanly
        add_tube(
            body,
            [
                (sx * 0.074, 1.178, 0.096),
                (sx * 0.068, 1.132, 0.119),
                (sx * 0.040, 1.058, 0.130),
                (sx * 0.008, 0.985, 0.131),
            ],
            [(0.013, 0.009), (0.017, 0.010), (0.015, 0.009), (0.010, 0.008)],
            6,
            "tweed-dark",
            "chest",
        )
        # Upper & lower tailored waistcoat welt pockets
        add_tube(
            body,
            [(sx * 0.048, 0.850, 0.113), (sx * 0.118, 0.854, 0.094)],
            [0.007, 0.007],
            5,
            "tweed-dark",
            TORSO_SKIN,
            smooth=False,
        )
        add_tube(
            body,
            [(sx * 0.058, 0.968, 0.120), (sx * 0.112, 0.974, 0.104)],
            [0.0055, 0.0055],
            5,
            "tweed-dark",
            "chest",
            smooth=False,
        )
        # Subtle dark tweed hem trim along front waistcoat points
        add_tube(
            body,
            [(sx * 0.016, 0.794, 0.112), (sx * 0.064, 0.735, 0.106), (sx * 0.128, 0.768, 0.062)],
            [0.0055, 0.006, 0.0055],
            5,
            "tweed-dark",
            TORSO_SKIN,
            smooth=False,
        )

    # Crisp slate-blue detective tie with sculpted Windsor knot & tapered blade
    add_ellipsoid(body, (0.0, 1.168, 0.114), (0.018, 0.017, 0.012), "tie", "chest", rings_v=5, sides=8, smooth=False)
    add_tube(
        body,
        [(0.0, 1.158, 0.118), (0.0, 1.080, 0.132), (0.0, 1.005, 0.130)],
        [(0.013, 0.006), (0.022, 0.007), (0.018, 0.006)],
        6,
        "tie",
        "chest",
        smooth=False,
    )

    # 4 gleaming brass waistcoat buttons + curved double-loop brass pocket-watch chain & fob!
    for by, bz in ((0.974, 0.129), (0.916, 0.124), (0.858, 0.117), (0.806, 0.113)):
        bs = rigid_skin_at(TORSO_SKIN, (0.0, by, bz))
        add_ellipsoid(body, (0.0, by, bz), (0.010, 0.010, 0.006), "brass", bs, rings_v=4, sides=8, smooth=False)
    chain_pts = catmull_rom(
        [(0.006, 0.858, 0.120), (0.036, 0.822, 0.120), (0.072, 0.818, 0.114), (0.104, 0.848, 0.102)],
        samples_per_seg=2,
    )
    add_tube(body, [tuple(p) for p in chain_pts], [0.0042] * len(chain_pts), 5, "brass", TORSO_SKIN, smooth=False)
    # Tiny dangling brass watch fob T-bar off center button
    add_tube(
        body,
        [(0.004, 0.858, 0.120), (-0.014, 0.822, 0.118)],
        [0.0035, 0.0045],
        5,
        "brass",
        TORSO_SKIN,
        smooth=False,
    )
    add_ellipsoid(body, (-0.016, 0.816, 0.118), (0.007, 0.010, 0.005), "brass", TORSO_SKIN, rings_v=4, sides=6, smooth=False)

    # Layered feathery white Siberian husky neck ruff flowing organically above his shirt collar!
    neck_skin = blend((1.15, "chest"), (1.21, "neck"), soft=0.04)
    ruff_tufts = [
        ((0.000, 1.218, 0.068), (0.000, 1.196, 0.098), (0.000, 1.184, 0.102), 0.024),
        ((0.038, 1.218, 0.058), (0.058, 1.200, 0.082), (0.070, 1.186, 0.080), 0.022),
        ((-0.038, 1.218, 0.058), (-0.058, 1.200, 0.082), (-0.070, 1.186, 0.080), 0.022),
        ((0.068, 1.218, 0.024), (0.092, 1.202, 0.028), (0.102, 1.190, 0.014), 0.020),
        ((-0.068, 1.218, 0.024), (-0.092, 1.202, 0.028), (-0.102, 1.190, 0.014), 0.020),
    ]
    for p0, p1, p2, r0 in ruff_tufts:
        add_tube(body, [p0, p1, p2], [r0, r0 * 0.72, 0.005], 6, "fur-white", neck_skin)


def build_husky_head_and_flatcap(body: Body) -> None:
    """Sculpted grey-and-white Siberian husky head: defined wolfish muzzle with grey dorsal
    blaze, layered swept-back white cheek ruffs, expressive hooded arctic ice-blue eyes,
    cupped perked ears with dark tips, and a stitched tweed detective's flat cap."""
    head_skin = blend((1.17, "chest"), (1.22, "neck"), (1.27, "head"), soft=0.04)

    # Sculpted Siberian husky neck & angular canine cranium with cheek & brow planes
    cranium_profile = [
        (1.185, 0.068, 0.070, -0.066, 0.008, 0.00),
        (1.242, 0.086, 0.096, -0.078, 0.016, 0.04),
        (1.298, 0.106, 0.114, -0.090, 0.018, 0.10),  # defined jawline & cheekbone flare
        (1.352, 0.102, 0.116, -0.094, 0.018, 0.08),  # eye & brow plane
        (1.402, 0.092, 0.108, -0.090, 0.014, 0.04),  # forehead
        (1.438, 0.072, 0.086, -0.076, 0.008, 0.00),  # crown beneath cap
    ]
    segs = 18
    rings = []
    for y, rx, fz, bz, z_off, cheek_flare in cranium_profile:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Subtle angular cheekbone prominence at +-70 deg
            flare = 1.0 + cheek_flare * (abs(ca) ** 2) * max(0.0, 0.5 + 0.5 * sa)
            z = (fz if sa >= 0 else -bz) * sa + z_off
            ring.append((rx * ca * flare, y, z))
        rings.append(ring)
    add_loft(body, rings, "fur-grey", head_skin, smooth=True)

    # Creamy-white husky facial mask hugging the cheekbones & eyes cleanly
    add_ellipsoid(body, (0.0, 1.324, 0.094), (0.084, 0.060, 0.056), "fur-white", "head", rings_v=7, sides=12)
    # Husky slate-grey widow's-peak forehead cap framing the white mask
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.046, 1.396, 0.094), (0.048, 0.032, 0.040), "fur-grey", "head", rings_v=5, sides=8)
    add_ellipsoid(body, (0.0, 1.380, 0.116), (0.022, 0.034, 0.024), "fur-grey", "head", rings_v=5, sides=8)

    # Layered, swept-back sculpted Siberian husky cheek ruffs (integrated organically into jawline!)
    for sx in (-1, 1):
        cheek_locks = [
            # Upper sweep from cheekbone flowing back
            (
                [(sx * 0.072, 1.326, 0.062), (sx * 0.110, 1.314, 0.030), (sx * 0.128, 1.298, -0.004)],
                [(0.026, 0.018), (0.020, 0.014), (0.006, 0.005)],
                "fur-white",
            ),
            # Mid fuller jaw ruff sweeping back & slightly down
            (
                [(sx * 0.068, 1.298, 0.058), (sx * 0.108, 1.284, 0.022), (sx * 0.122, 1.268, -0.014)],
                [(0.028, 0.020), (0.022, 0.015), (0.006, 0.005)],
                "fur-white",
            ),
            # Subtle grey upper-sideburn transition lock blending mask into cheek
            (
                [(sx * 0.080, 1.346, 0.034), (sx * 0.106, 1.334, -0.002), (sx * 0.114, 1.320, -0.032)],
                [(0.020, 0.014), (0.015, 0.011), (0.005, 0.004)],
                "fur-grey",
            ),
        ]
        for pts, rads, mat in cheek_locks:
            add_tube(body, pts, rads, 6, mat, "head")

    # Sculpted tapered white canine snout with sleek grey dorsal nose bridge & whisker pads!
    snout_rings = [
        (0.100, 0.064, 1.346, 1.258),
        (0.148, 0.052, 1.341, 1.264),
        (0.194, 0.038, 1.333, 1.273),
        (0.228, 0.026, 1.326, 1.284),
        (0.246, 0.015, 1.320, 1.294),
    ]
    s_rings = []
    for z, hw, yt, yb in snout_rings:
        ym, ry = 0.5 * (yt + yb), 0.5 * (yt - yb)
        ring = []
        for i in range(14):
            ang = 2.0 * math.pi * i / 14
            ca, sa = math.cos(ang), math.sin(ang)
            # Slightly flatter bridge on top, fuller whisker cheeks at lower sides
            w_mod = hw * (1.06 if sa < 0 else 0.92)
            ring.append((w_mod * ca, ym + ry * sa, z))
        s_rings.append(ring)
    add_loft(body, s_rings, "fur-white", "head", smooth=True)

    # Sleek slate-grey dorsal nose bridge tapering cleanly to the dark nose pad
    add_tube(
        body,
        [(0.0, 1.350, 0.114), (0.0, 1.341, 0.168), (0.0, 1.330, 0.218), (0.0, 1.322, 0.238)],
        [(0.026, 0.011), (0.020, 0.009), (0.013, 0.007), (0.008, 0.005)],
        6,
        "fur-grey",
        "head",
    )
    # Sculpted triangular canine nose pad + nostrils at snout tip
    body.hull(
        [
            (-0.020, 1.322, 0.236),
            (0.020, 1.322, 0.236),
            (-0.016, 1.318, 0.252),
            (0.016, 1.318, 0.252),
            (0.0, 1.324, 0.255),
            (0.0, 1.300, 0.246),
            (-0.011, 1.304, 0.242),
            (0.011, 1.304, 0.242),
        ],
        "fur-dark",
        "head",
    )

    # Friendly eager husky grin (`mouth`) with a cheerful pink tongue peek!
    add_tube(
        body,
        [
            (-0.050, 1.292, 0.164),
            (-0.026, 1.277, 0.204),
            (0.0, 1.276, 0.228),
            (0.026, 1.277, 0.204),
            (0.050, 1.292, 0.164),
        ],
        [0.0042, 0.0054, 0.0058, 0.0054, 0.0042],
        6,
        "mouth",
        "head",
    )
    # Subtle lower-jaw chin under grin + cute pink tongue peek
    add_ellipsoid(body, (0.0, 1.266, 0.194), (0.032, 0.014, 0.032), "fur-white", "head", rings_v=5, sides=8)
    add_ellipsoid(
        body,
        (0.010, 1.268, 0.216),
        (0.013, 0.015, 0.009),
        "tongue",
        "head",
        rings_v=5,
        sides=8,
        rot_xyz=(30.0, 0.0, -10.0),
    )

    # Expressive ICE-BLUE SIBERIAN HUSKY EYES with sculpted curved eyelids sheet!
    # (`eyes`, `iris-ice`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.052, 1.356, 0.116
        yaw = sx * 22.0
        yaw_r = math.radians(yaw)
        # Local eye basis (aligned with yaw about +Y)
        tx_vec = Vector((math.cos(yaw_r), 0.0, -math.sin(yaw_r)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(yaw_r), 0.0, math.cos(yaw_r)))
        eye_c = Vector((ex, ey, ez))

        add_ellipsoid(body, (ex, ey, ez), (0.025, 0.024, 0.014), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        # Vivid arctic ice-blue iris ring
        iris_c = eye_c + fwd_vec * 0.009 + tx_vec * (sx * 0.001)
        add_ellipsoid(body, tuple(iris_c), (0.0165, 0.0175, 0.009), "iris-ice", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        # Crisp dark pupil
        pup_c = eye_c + fwd_vec * 0.0135 + tx_vec * (sx * 0.001)
        add_ellipsoid(body, tuple(pup_c), (0.009, 0.010, 0.006), "pupils", "head", rings_v=5, sides=8, rot_xyz=(0.0, yaw, 0.0))
        # Warm upper-left catchlight
        shine_c = pup_c + tx_vec * (-0.0045) + up_vec * 0.0055 + fwd_vec * 0.0045
        add_ellipsoid(body, tuple(shine_c), (0.0044, 0.0044, 0.0025), "eye-shine", "head", rings_v=4, sides=6)

        # Sculpted curved upper eyelid hooding top ~20% of eye (alert, warm detective gaze!)
        lid_outer: list[list[Point]] = []
        lid_inner: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                edge_y = 0.0155 - 0.0095 * (u * u)
                top_y = 0.0265 - 0.0070 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.026 * (1.0 - 0.12 * row_t)
                dome_r2 = (lx / 0.028) ** 2 + (ly / 0.028) ** 2
                lz_surf = 0.0145 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0034)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0022)))
            lid_outer.append(ro)
            lid_inner.append(ri)
        add_solid_sheet(body, lid_outer, lid_inner, "eyelids", "head", smooth=True)

        # Signature white husky eyebrow pips arched eager & inquisitive!
        add_ellipsoid(
            body,
            (sx * 0.044, 1.394, 0.124),
            (0.016, 0.0085, 0.007),
            "brows",
            "head",
            rings_v=5,
            sides=8,
            rot_xyz=(0.0, yaw, sx * -14.0),
        )

    # CUPPED TALL PERKED SIBERIAN HUSKY EARS (reaching HEIGHT = 1.58 m!)
    for side, sx in SIDES.items():
        eb = f"ear_{side}"
        ear_skin = blend((0.0, "head"), (1.425, eb), soft=0.02)
        ear_stations = [
            # (y, cx, cz, hw, dz, cup)
            (1.400, 0.064, -0.006, 0.039, 0.027, 0.005),
            (1.452, 0.080, 0.000, 0.036, 0.024, 0.008),
            (1.505, 0.094, 0.006, 0.027, 0.018, 0.007),
            (1.548, 0.104, 0.010, 0.015, 0.011, 0.004),
            (1.572, 0.109, 0.012, 0.006, 0.005, 0.001),
        ]
        outer_rings: list[list[Point]] = []
        yaw_e = math.radians(-16.0)
        cy_a, sy_a = math.cos(yaw_e), math.sin(yaw_e)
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
                ring_pts.append((sx * (cx + rx), y, cz + rz))
            outer_rings.append(ring_pts)
        add_loft(
            body,
            outer_rings,
            "fur-grey",
            ear_skin,
            cap_start=True,
            cap_end=True,
            pole_end=(sx * 0.110, HEIGHT, 0.012),
            smooth=True,
            row_parts={2: "fur-dark", 3: "fur-dark"},
        )
        # Warm pink cupped inner ear hollow + tiny white ear-base fluff
        add_tube(
            body,
            [(sx * 0.068, 1.422, 0.015), (sx * 0.086, 1.480, 0.019), (sx * 0.100, 1.534, 0.018)],
            [(0.020, 0.007), (0.016, 0.006), (0.006, 0.003)],
            6,
            "ear-inner",
            ear_skin,
        )
        add_tube(
            body,
            [(sx * 0.056, 1.415, 0.018), (sx * 0.072, 1.440, 0.024)],
            [0.010, 0.004],
            5,
            "fur-white",
            ear_skin,
        )

    # CLASSIC TWEED DETECTIVE'S FLAT CAP perched jauntily right between his perked ears!
    cap_c = Vector((0.0, 1.422, 0.018))
    cap_levels = [
        (0.000, 0.080, 0.096, -0.008),
        (0.018, 0.094, 0.120, 0.008),
        (0.036, 0.096, 0.126, 0.016),
        (0.050, 0.082, 0.108, 0.014),
        (0.060, 0.048, 0.066, 0.008),
    ]
    c_rings = [
        [(cap_c.x + rx * math.cos(a), cap_c.y + dy, cap_c.z + zc + rz * math.sin(a)) for a in (2 * math.pi * i / 16 for i in range(16))]
        for dy, rx, rz, zc in cap_levels
    ]
    add_loft(body, c_rings, "tweed", "head", cap_start=True, cap_end=True, smooth=True)
    # Dark tweed cap band seam at base
    add_loft(
        body,
        [
            [(0.085 * math.cos(a), 1.422, 0.012 + 0.102 * math.sin(a)) for a in (2 * math.pi * i / 16 for i in range(16))],
            [(0.089 * math.cos(a), 1.434, 0.016 + 0.108 * math.sin(a)) for a in (2 * math.pi * i / 16 for i in range(16))],
        ],
        "tweed-dark",
        "head",
        cap_start=False,
        cap_end=False,
        smooth=False,
    )
    # Curved dark-tweed flat-cap visor peak jutting cleanly forward over his brow
    v_outer: list[list[Point]] = []
    v_inner: list[list[Point]] = []
    v_cols = 9
    for rt in (0.0, 0.5, 1.0):
        ro, ri = [], []
        for c in range(v_cols):
            u = (c / (v_cols - 1)) * 2.0 - 1.0  # -1..1
            ang = u * math.radians(64.0)
            rad = 0.092 + rt * (0.088 * math.cos(ang * 0.72))
            vx = rad * math.sin(ang)
            vz = 0.012 + rad * math.cos(ang)
            vy = 1.432 - 0.018 * rt - 0.008 * (u * u) * rt
            ro.append((vx, vy, vz))
            ri.append((vx, vy - 0.009 * (1.0 - 0.35 * rt), vz))
        v_outer.append(ro)
        v_inner.append(ri)
    add_solid_sheet(body, v_outer, v_inner, "tweed-dark", "head", smooth=False)
    # Top tweed button on flat cap crown
    add_ellipsoid(body, (0.0, 1.484, 0.024), (0.012, 0.006, 0.012), "tweed-dark", "head", rings_v=4, sides=8, smooth=False)


def build_arms_and_magnifying_glass(body: Body) -> None:
    """Rolled-up cream shirt sleeves with folded cuffs, tapered slate-grey husky forearms with
    layered wrist fur transition, sculpted canine paws (thumb + 4 curved fingers), and a turned
    walnut-and-brass detective's magnifying glass held cleanly in his right paw."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Cream shirt shoulder cap & smooth upper sleeve down to folded rolled-up cuff below elbow
        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.012 * sx, 0.002, 0.0))),
            (0.048, 0.046, 0.048),
            "shirt",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
            smooth=False,
        )
        cuff_top = el.lerp(wr, 0.14)
        cuff_bot = el.lerp(wr, 0.30)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.40)), tuple(sh.lerp(el, 0.75)), tuple(el), tuple(cuff_top)],
            [0.045, 0.041, 0.040, 0.041, 0.042],
            10,
            "shirt",
            arm_skin,
            smooth=False,
        )
        # Distinct turned-back rolled-up shirt sleeve cuff ring
        add_tube(
            body,
            [tuple(cuff_top), tuple(cuff_top.lerp(cuff_bot, 0.5)), tuple(cuff_bot)],
            [0.047, 0.049, 0.046],
            10,
            "shirt",
            arm_skin,
            smooth=False,
        )

        # Tapered furry slate-grey husky forearm transitioning smoothly into white wrist & paw!
        fur_mid = el.lerp(wr, 0.62)
        fur_wrist = el.lerp(wr, 0.86)
        add_tube(
            body,
            [tuple(cuff_bot), tuple(fur_mid), tuple(fur_wrist), tuple(wr)],
            [0.037, 0.033, 0.028, 0.025],
            10,
            "fur-grey",
            arm_skin,
            row_parts={1: "fur-white", 2: "fur-white"},
        )
        # Subtle layered wrist fur-tuft transition collar (eliminates abrupt seam look!)
        add_ellipsoid(body, tuple(fur_mid), (0.034, 0.024, 0.034), "fur-grey", f_b, rings_v=4, sides=8)

        # Sculpted canine paw: angled palm + opposable thumb + 4 curved tapered fingers!
        hand_dir = (tip - wr).normalized()
        up_h = Vector((0.0, 1.0, 0.0))
        side_h = hand_dir.cross(up_h).normalized()
        up_h = side_h.cross(hand_dir).normalized()

        palm = wr + hand_dir * 0.032
        add_tube(
            body,
            [tuple(wr), tuple(palm), tuple(palm + hand_dir * 0.024)],
            [(0.024, 0.020), (0.030, 0.022), (0.027, 0.018)],
            8,
            "fur-white",
            h_b,
        )

        # 4 sculpted canine fingers (curled around magnifying glass handle on right paw, relaxed curve on left!)
        curl = 0.026 if side == "r" else 0.012
        for fi, (lat, flen) in enumerate(((-0.017, 0.038), (-0.006, 0.044), (0.006, 0.042), (0.017, 0.034))):
            f0 = palm + hand_dir * 0.022 + side_h * (sx * lat) + up_h * (0.004 - abs(lat) * 0.12)
            f1 = f0 + hand_dir * (flen * 0.55) - up_h * (curl * 0.45) + side_h * (sx * lat * 0.15)
            f2 = f1 + hand_dir * (flen * 0.45) - up_h * curl - side_h * (sx * 0.008 if side == "r" else 0.0)
            add_tube(body, [tuple(f0), tuple(f1), tuple(f2)], [0.0078, 0.0066, 0.0046], 5, "fur-white", h_b)

        # Distinct opposable thumb on inner-upper edge of paw
        th0 = palm + hand_dir * 0.006 - side_h * (sx * 0.022) + up_h * 0.008
        th1 = th0 + hand_dir * 0.020 - side_h * (sx * 0.012) + up_h * (0.008 if side == "r" else 0.004)
        th2 = th1 + hand_dir * 0.016 - side_h * (sx * 0.004) - up_h * (0.006 if side == "r" else 0.002)
        add_tube(body, [tuple(th0), tuple(th1), tuple(th2)], [0.0088, 0.0074, 0.0052], 5, "fur-white", h_b)

        # RIGHT PAW (-X): Classic detective's turned walnut & brass magnifying glass!
        if side == "r":
            grip = palm + hand_dir * 0.020 - up_h * 0.012
            m_axis = Vector((-0.18, 0.72, 0.67)).normalized()  # pointing up-forward
            m_norm = Vector((0.28, -0.62, 0.73)).normalized()  # lens face normal
            m_side = m_norm.cross(m_axis).normalized()
            m_norm = m_axis.cross(m_side).normalized()

            # Turned dark walnut handle with sculpted taper + brass end pommel & ferrule collar
            h_bot = grip - m_axis * 0.068
            h_mid = grip
            h_top = grip + m_axis * 0.086
            add_tube(
                body,
                [
                    tuple(h_bot - m_axis * 0.010),
                    tuple(h_bot),
                    tuple(h_bot.lerp(h_mid, 0.45)),
                    tuple(h_mid),
                    tuple(h_top),
                    tuple(h_top + m_axis * 0.020),
                ],
                [0.010, 0.014, 0.012, 0.011, 0.014, 0.012],
                10,
                "walnut",
                h_b,
                row_parts={0: "brass", 4: "brass"},
            )

            # Bevelled circular brass magnifying rim (radius 0.076 m — unmistakable detective silhouette!)
            lens_r = 0.076
            lens_c = h_top + m_axis * (0.018 + lens_r)
            rim_pts = [
                tuple(lens_c + m_axis * (lens_r * math.cos(a)) + m_side * (lens_r * math.sin(a)))
                for a in (2.0 * math.pi * i / 22 for i in range(22))
            ]
            add_tube(body, rim_pts + [rim_pts[0]], [(0.011, 0.009)] * 23, 6, "brass", h_b, cap_start=False, cap_end=False, smooth=False)

            # Stylized opaque two-tone ice-teal glass lens disc inside the brass rim
            l_back = [
                tuple(lens_c + m_axis * ((lens_r - 0.006) * math.cos(a)) + m_side * ((lens_r - 0.006) * math.sin(a)) - m_norm * 0.005)
                for a in (2.0 * math.pi * i / 18 for i in range(18))
            ]
            l_front = [
                tuple(lens_c + m_axis * ((lens_r - 0.006) * math.cos(a)) + m_side * ((lens_r - 0.006) * math.sin(a)) + m_norm * 0.005)
                for a in (2.0 * math.pi * i / 18 for i in range(18))
            ]
            add_loft(body, [l_back, l_front], "lens", h_b, cap_start=True, cap_end=True, smooth=False)

            # Crisp white diagonal glass reflection streaks on BOTH faces of the lens
            for sign_n in (-1.0, 1.0):
                for off, length, w in ((0.018, 0.048, 0.0075), (-0.012, 0.032, 0.0045)):
                    p0 = lens_c + m_axis * (off - length * 0.5) + m_side * (off + length * 0.45) + m_norm * (sign_n * 0.0065)
                    p1 = lens_c + m_axis * (off + length * 0.5) + m_side * (off - length * 0.45) + m_norm * (sign_n * 0.0065)
                    add_tube(body, [tuple(p0), tuple(p1)], [w, w], 4, "lens-shine", h_b, smooth=False)


def build_legs_and_tail(body: Body) -> None:
    """Tailored creased dark detective slacks, sculpted laced brown Oxford brogues grounded
    flush on y = 0 (separate heel/sole, tapered toe box, darker toe cap & laces), and a lush
    Catmull-Rom curled Siberian husky plume tail."""
    for side, sx in SIDES.items():
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        # Tailored creased dark detective slacks with subtle front/back crease & neat hem cuff
        leg_stations = [
            (hip.y + 0.025, hip.x, hip.z, 0.064, 0.068),
            (hip.y * 0.55 + knee.y * 0.45, (hip.x + knee.x) * 0.5, 0.006, 0.056, 0.060),
            (knee.y, knee.x, knee.z, 0.047, 0.052),
            (knee.y * 0.45 + ankle.y * 0.55, ankle.x, 0.004, 0.043, 0.046),
            (ankle.y + 0.024, ankle.x, ankle.z + 0.002, 0.042, 0.045),
            (ankle.y - 0.002, ankle.x, ankle.z + 0.002, 0.044, 0.047),  # subtle trouser cuff break
        ]
        t_segs = 10
        t_rings = []
        for y, lx, zc, rx, rz in leg_stations:
            ring = []
            for i in range(t_segs):
                a = 2.0 * math.pi * i / t_segs
                ca, sa = math.cos(a), math.sin(a)
                # Crisp tailored trouser crease along front/back (sa = +-1)
                crease = 1.0 + 0.07 * (sa ** 4)
                ring.append((lx + rx * ca, y, zc + rz * sa * crease))
            t_rings.append(ring)
        add_loft(body, t_rings, "pants", leg_skin, cap_start=True, cap_end=True, smooth=True)

        # SCULPTED BROWN LEATHER DETECTIVE OXFORD BROGUE (Bartender/Protagonist quality!)
        fx = ankle.x
        sh_segs = 10
        ankle_skin = blend((0.0, ft_b), (0.095, sh_b), soft=0.025)

        # Low ankle collar & heel quarter
        quarter_stations = [
            (0.098, -0.004, 0.036, 0.044),
            (0.082, -0.002, 0.039, 0.048),
            (0.064, 0.002, 0.041, 0.052),
        ]
        q_rings = [
            [(fx + rx * math.sin(2 * math.pi * i / 8), y, zc + rz * math.cos(2 * math.pi * i / 8)) for i in range(8)]
            for y, zc, rx, rz in quarter_stations
        ]
        add_loft(body, q_rings, "shoes", ankle_skin, cap_start=True, cap_end=True, smooth=True)

        # Sculpted brogue vamp & tapered almond toe box
        shoe_stations = [
            (0.020, 0.043, 0.146, -0.052),
            (0.034, 0.044, 0.144, -0.054),
            (0.050, 0.042, 0.122, -0.050),
            (0.068, 0.039, 0.082, -0.046),
            (0.086, 0.035, 0.044, -0.040),
        ]
        shoe_rings = []
        for y, w, fz, bz in shoe_stations:
            cz = 0.5 * (fz + bz)
            rz = 0.5 * (fz - bz)
            ring_pts = []
            for i in range(sh_segs):
                ang = 2.0 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                # Tapered almond toe at front (c > 0), sculpted waist at midfoot
                taper = 0.72 if c > 0.6 else (0.94 + 0.06 * c)
                ring_pts.append((fx + w * taper * s, y, cz + rz * c))
            shoe_rings.append(ring_pts)
        add_loft(body, shoe_rings, "shoes", ft_b, cap_start=True, cap_end=True, smooth=True)

        # Darker leather brogue toe-cap overlay & heel counter
        cap_stations = [
            (0.021, 0.042, 0.149, 0.088),
            (0.034, 0.041, 0.146, 0.088),
            (0.046, 0.034, 0.126, 0.090),
        ]
        cap_rings = []
        for y, w, fz, bz in cap_stations:
            cz = 0.5 * (fz + bz)
            rz = 0.5 * (fz - bz)
            cap_rings.append([
                (fx + w * (0.72 if math.cos(2 * math.pi * i / 8) > 0.5 else 0.96) * math.sin(2 * math.pi * i / 8), y, cz + rz * math.cos(2 * math.pi * i / 8))
                for i in range(8)
            ])
        add_loft(body, cap_rings, "shoes-dark", ft_b, cap_start=True, cap_end=True, smooth=True)

        # Contoured outsole with distinct heel block + leather welt grounded flush at y = 0.000!
        sole_stations = [
            (0.000, 0.046, 0.151, -0.056),
            (0.013, 0.047, 0.152, -0.057),
            (0.022, 0.046, 0.149, -0.055),
        ]
        sole_rings = []
        for y, w, fz, bz in sole_stations:
            cz = 0.5 * (fz + bz)
            rz = 0.5 * (fz - bz)
            sole_rings.append([
                (fx + w * (0.74 if math.cos(2 * math.pi * i / sh_segs) > 0.6 else 0.96) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        add_loft(body, sole_rings, "sole", ft_b, cap_start=True, cap_end=True, smooth=False, row_parts={1: "shoes-dark"})

        # 3 crisp shoelaces across the Oxford vamp
        for ly, lz, hw in ((0.082, 0.044, 0.018), (0.070, 0.062, 0.020), (0.058, 0.080, 0.021)):
            add_tube(
                body,
                [(fx - hw, ly - 0.003, lz - 0.004), (fx, ly + 0.002, lz + 0.003), (fx + hw, ly - 0.003, lz - 0.004)],
                [0.0030, 0.0034, 0.0030],
                4,
                "shoes-dark",
                ft_b,
                smooth=False,
            )

    # LUSH CURLED SIBERIAN HUSKY PLUME TAIL (smooth Catmull-Rom curve + feathered plume tufts!)
    tail_skin = blend((0.74, "hips"), (0.81, "tail_1"), (0.91, "tail_2"), (0.98, "tail_3"), axis=1, soft=0.055)
    t_ctrl = [
        (0.0, 0.725, -0.100),
        (0.0, 0.768, -0.188),
        (0.0, 0.858, -0.258),
        (0.0, 0.962, -0.264),
        (0.0, 1.032, -0.212),
        (0.0, 1.028, -0.158),
    ]
    t_smooth = catmull_rom(t_ctrl, samples_per_seg=2)
    n_t = len(t_smooth)
    t_rads = []
    row_parts: dict[int, str] = {}
    for i in range(n_t):
        u = i / (n_t - 1)
        # Lush mid-plume swell tapering gracefully to a pointed husky tip
        r_lat = 0.028 + 0.036 * math.sin(u * math.pi) ** 0.75
        r_sag = 0.030 + 0.044 * math.sin(u * math.pi) ** 0.70
        if u > 0.82:
            k = (1.0 - u) / 0.18
            r_lat = max(0.006, r_lat * (0.25 + 0.75 * k))
            r_sag = max(0.006, r_sag * (0.25 + 0.75 * k))
        t_rads.append((r_lat, r_sag))
        if u >= 0.58:
            row_parts[i] = "fur-white"
    add_tube(body, [tuple(p) for p in t_smooth], t_rads, 10, "fur-grey", tail_skin, row_parts=row_parts)
    # Feathered underside plume tufts giving a crisp, iconic husky tail silhouette!
    for idx, off_y, off_z, r_base, t_mat in (
        (3, -0.022, -0.018, 0.022, "fur-grey"),
        (5, -0.016, -0.030, 0.024, "fur-grey"),
        (7, 0.014, -0.028, 0.020, "fur-white"),
    ):
        base = t_smooth[idx] + Vector((0.0, off_y * 0.2, off_z * 0.2))
        add_tube(
            body,
            [tuple(base), tuple(base + Vector((0.0, off_y, off_z))), tuple(base + Vector((0.0, off_y * 1.6, off_z * 1.5)))],
            [r_base, r_base * 0.65, 0.005],
            6,
            t_mat,
            tail_skin,
        )


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_detective_waistcoat(body)
    build_husky_head_and_flatcap(body)
    build_arms_and_magnifying_glass(body)
    build_legs_and_tail(body)

    rig = armature("husk-rig", BIPED)
    mesh_obj = body.finish("husk", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=1.05, knee=1.0, waddle=2.5, head=(-4.0, 6.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Husk.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import in_room, previews

        previews(rig, args.previews, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))
        # Also preview Husk in his Act 3 detectives' office!
        in_room(
            [(rig.object, (-0.55, -0.45), 14.0)],
            os.path.join(args.previews, "scene-detectives-office.png"),
            "detectives-office",
        )


if __name__ == "__main__":
    main()
