"""The Bouncer Badger (`character/bouncer-badger`): a burly, broad-shouldered European badger
club/pub bouncer in a tailored black suit and dark tie, matching `dobermann`'s rig, scale
(1.84 m), and animation clip set. Classic black-and-white striped badger head with tapered wedge
snout, white cheek ruffs, low-set white-rimmed cupped ears, dark bouncer sunglasses, coiled
security earpiece tucked into his right ear, crisp white shirt & dark tie with gold tie bar
under a broad-shouldered black suit jacket with notched lapels and pocket square, tailored dark
suit trousers, polished black security shoes, clawed badger paws, and a guest-list clipboard
gripped in his left paw.

    timeout 900 blender -b --factory-startup --python art/blender/bouncer-badger.py -- \\
        --out frontend/public/models/characters/bouncer-badger.glb \\
        [--previews docs/screenshots/blender/bouncer-badger]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md — indie-dusk base tones (two-step toon ramp adds shade).
COLOURS = {
    "fur-white": "#EAE4D8",     # warm ivory badger facial blaze, cheeks & white ear rims
    "fur-black": "#1E1F26",     # bold European badger eye-mask stripes, paws & lower ears
    "fur-grey": "#74737E",      # grizzled silver-grey badger coat on crown, nape & tail
    "fur-dark": "#4B4B56",      # darker grizzled chin/jaw transition
    "inner-ear": "#4A4652",     # muted slate-violet inner ear hollow
    "nose": "#16161C",          # dark leathery badger snout tip
    "eyes": "#F4EFE6",          # warm ivory sclera (face.ts)
    "pupils": "#16161C",        # sharp dark pupils (face.ts)
    "eye-shine": "#FFE3A0",     # warm catchlight (face.ts)
    "eyelids": "#282934",       # heavy stern eyelids (face.ts)
    "brows": "#5A5C6E",         # furrowed stern brows above shades (face.ts)
    "mouth": "#16161A",         # deadpan stern mouth line & philtrum (face.ts)
    "mouth-inside": "#1C1416",  # dark open talking mouth (`face_mouth_open`)
    "claws": "#C9C2B6",         # blunt ivory badger claws
    "suit": "#202128",          # tailored charcoal-black bouncer suit jacket
    "suit-lapel": "#2B2D37",    # slightly lighter satin-sheen suit lapels & pocket flaps
    "shirt": "#EAE4D8",         # crisp white dress shirt V, collar, cuffs & pocket square
    "tie": "#16171E",           # sleek dark charcoal-black necktie
    "tie-knot": "#282A34",      # subtle knot contrast so tie reads at distance
    "trousers": "#24262E",      # tailored dark suit trousers
    "belt": "#3A2820",          # dark leather belt
    "brass": "#C99A54",         # suit buttons, buckle & security pin base
    "brass-hi": "#E3C58A",      # tie bar, clipboard clip & lapel security pin
    "shades-frame": "#181920",  # thick black wayfarer bouncer sunglasses frame
    "shades-lens": "#12151E",   # dark tinted bouncer lenses
    "shades-glint": "#7E90AC",  # crisp diagonal specular highlight on lenses
    "earpiece": "#A9A6B2",      # coiled security acoustic tube
    "earpiece-bud": "#3A3C46",  # dark radio earbud
    "shoes": "#1B1C22",         # polished black security dress boots/derbies
    "shoe-trim": "#32343E",     # subtle welt & lace bars
    "shoe-sole": "#2C2A34",     # sturdy flat-grounded sole
    "board": "#5A3828",         # chamfered dark mahogany guest-list clipboard
    "paper": "#D9CDB4",         # cream guest-list sheet
    "ink": "#2A1C1A",           # guest-list entries
    "check-red": "#C8483B",     # stern red cross-off mark on top entry
}

HEIGHT = 1.84

# Matches `dobermann.py` rig, scale (1.84 m), and bone layout so every clip (`idle`, `walk`,
# `talk`, `nod`, `headshake`, `sit`, etc.) works identically, with a burly stocky badger build.
BIPED = Biped(
    spine=(
        (0.0, 0.805, -0.008),   # heavy hips
        (0.0, 1.005, 0.004),    # broad waist
        (0.0, 1.245, 0.020),    # barrel bouncer suit chest
        (0.0, 1.405, 0.026),    # thick bull neck
        (0.0, 1.500, 0.036),    # badger skull
        (0.0, 1.720, 0.028),    # skull crown (ears reach 1.84 m)
    ),
    arm=(
        (0.264, 1.290, 0.012),  # broad padded suit shoulder
        (0.328, 1.030, 0.018),  # wide elbow with clean silhouette gap
        (0.304, 0.785, 0.052),  # wrist clear of jacket hem
        (0.292, 0.690, 0.068),  # badger paw tips
    ),
    leg=(
        (0.112, 0.790, -0.004), # sturdy planted hip
        (0.116, 0.425, 0.016),  # knee
        (0.116, 0.112, -0.006), # ankle
        (0.116, 0.024, 0.130),  # shoe toe
    ),
    back=(0.0, 1.225, -0.205),
    ears=((0.102, 1.725, 0.012), (0.128, HEIGHT, 0.006)),
    tail=((0.0, 0.785, -0.155), (0.0, 0.720, -0.235), (0.0, 0.655, -0.275)),
    hand=(0.298, 0.735, 0.060),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)

# Burly tailored black suit jacket profile: (y, half_width_x, front_z, back_z)
# Stocky, broad-shouldered bouncer silhouette with clean structured jacket skirt over hips.
TORSO_PROFILE = [
    (0.735, 0.222, 0.156, -0.158),  # tailored suit jacket lower hem
    (0.800, 0.220, 0.154, -0.156),  # lower hip / pocket line
    (0.895, 0.218, 0.156, -0.152),  # structured waist (stocky, not pinched)
    (1.010, 0.236, 0.172, -0.156),  # lower ribcage
    (1.135, 0.268, 0.194, -0.164),  # full barrel bouncer chest
    (1.250, 0.286, 0.198, -0.166),  # broad padded suit shoulders
    (1.320, 0.272, 0.178, -0.152),  # upper shoulder pad line
    (1.375, 0.214, 0.148, -0.122),  # strong trapezius slope
    (1.428, 0.146, 0.122, -0.090),  # suit collar base
    (1.454, 0.130, 0.114, -0.078),  # crisp dress shirt collar top
]

# Sculpted European badger skull profile relative to HEAD_ORIGIN: (dy, rx, front_dz, back_dz)
HEAD_ORIGIN = (0.0, 1.505, 0.038)
HEAD_PROFILE = [
    (0.000, 0.080, 0.078, -0.068),  # throat / jaw base
    (0.028, 0.120, 0.108, -0.096),  # strong lower jaw & cheeks
    (0.068, 0.148, 0.126, -0.118),  # broad angular badger cheeks
    (0.112, 0.152, 0.130, -0.128),  # widest cheekbones & eye level
    (0.156, 0.140, 0.118, -0.126),  # brow ridge & temples
    (0.196, 0.120, 0.098, -0.110),  # flatter badger forehead slope
    (0.230, 0.090, 0.072, -0.084),  # upper crown
    (0.252, 0.050, 0.040, -0.048),  # crown cap (y ≈ 1.757; ears reach 1.840)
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
    faces = [f for f in faces if f.is_valid]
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
) -> list[bmesh.types.BMFace]:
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


def add_curved_tube(
    body: Body,
    points: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: Point = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
    pole_end_extend: float = 0.0,
) -> list[bmesh.types.BMFace]:
    vecs = [Vector(p) for p in points]
    n_pts = len(vecs)
    rings: list[list[Point]] = []
    prev_n: Vector | None = None
    hint = Vector(up_hint)

    for idx, p in enumerate(vecs):
        if idx == 0:
            t = vecs[1] - vecs[0]
        elif idx == n_pts - 1:
            t = vecs[-1] - vecs[-2]
        else:
            t = vecs[idx + 1] - vecs[idx - 1]
        t = t.normalized() if t.length > 1e-7 else Vector((0.0, 1.0, 0.0))

        if prev_n is None:
            ref = hint if abs(t.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = (ref - t * ref.dot(t)).normalized()
        else:
            proj = prev_n - t * prev_n.dot(t)
            n_vec = proj.normalized() if proj.length > 1e-6 else prev_n
        b_vec = t.cross(n_vec).normalized()
        prev_n = n_vec

        rad = radii[idx]
        ra, rb = (rad, rad) if isinstance(rad, (int, float)) else rad
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            off = n_vec * (ra * math.cos(ang)) + b_vec * (rb * math.sin(ang))
            ring.append(tuple(p + off))
        rings.append(ring)

    pole_end = None
    if cap_end and pole_end_extend > 0.0 and n_pts >= 2:
        t_end = (vecs[-1] - vecs[-2]).normalized()
        pole_end = tuple(vecs[-1] + t_end * pole_end_extend)

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        pole_end=pole_end,
        row_parts=row_parts,
    )


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: Point,
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 10,
    v_segs: int = 5,
    rot_xyz: Point = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    rx, ry, rz = radii
    rot = Euler((math.radians(rot_xyz[0]), math.radians(rot_xyz[1]), math.radians(rot_xyz[2])), "XYZ").to_matrix()
    c = Vector(center)
    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -0.5 * math.pi + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for iu in range(u_segs):
            th = 2.0 * math.pi * iu / u_segs
            local = Vector((rx * cp * math.cos(th), ry * sp, rz * cp * math.sin(th)))
            ring.append(tuple(c + rot @ local))
        rings.append(ring)
    pole_s = tuple(c + rot @ Vector((0.0, -ry, 0.0)))
    pole_e = tuple(c + rot @ Vector((0.0, ry, 0.0)))
    return add_loft(body, rings, part, skin, pole_start=pole_s, pole_end=pole_e, smooth=smooth)


def add_chamfered_slab(
    body: Body,
    origin: Vector,
    rot: Matrix,
    hw: float,
    hh: float,
    z_back: float,
    z_front: float,
    part: str,
    skin: Skin | None,
    chamfer: float = 0.004,
) -> list[bmesh.types.BMFace]:
    c = min(chamfer, hw * 0.4, hh * 0.4)
    profile_2d = [
        (hw - c, hh),
        (hw, hh - c),
        (hw, -hh + c),
        (hw - c, -hh),
        (-hw + c, -hh),
        (-hw, -hh + c),
        (-hw, hh - c),
        (-hw + c, hh),
    ]
    rings = [
        [tuple(origin + rot @ Vector((x, y, z_back))) for x, y in profile_2d],
        [tuple(origin + rot @ Vector((x, y, z_front))) for x, y in profile_2d],
    ]
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=tuple(origin + rot @ Vector((0.0, 0.0, z_back))),
        pole_end=tuple(origin + rot @ Vector((0.0, 0.0, z_front))),
        smooth=False,
    )


def _interp_profile(profile: Sequence[tuple[float, float, float, float]], y: float) -> tuple[float, float, float]:
    if y <= profile[0][0]:
        _, hw, fz, bz = profile[0]
        return hw, fz, bz
    for i in range(len(profile) - 1):
        y0, w0, f0, b0 = profile[i]
        y1, w1, f1, b1 = profile[i + 1]
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0) if y1 > y0 else 0.0
            return w0 + (w1 - w0) * t, f0 + (f1 - f0) * t, b0 + (b1 - b0) * t
    _, hw, fz, bz = profile[-1]
    return hw, fz, bz


def torso_surface_point(y: float, angle: float, lift: float = 0.0) -> Point:
    hw, fz, bz = _interp_profile(TORSO_PROFILE, y)
    s, c = math.sin(angle), math.cos(angle)
    zd = fz if c >= 0 else -bz
    squircle = 1.0 + 0.04 * (abs(s * c) ** 1.5)
    return ((hw * squircle + lift) * s, y, (zd * squircle + lift) * c)


def head_surface_point(dy: float, angle: float, lift: float = 0.0) -> Point:
    ox, oy, oz = HEAD_ORIGIN
    rx, fz, bz = _interp_profile(HEAD_PROFILE, dy)
    s, c = math.sin(angle), math.cos(angle)
    zd = fz if c >= 0 else -bz
    return (ox + (rx + lift) * s, oy + dy, oz + (zd + lift) * c)


# ---------------------------------------------------------------------------
# Tailored black bouncer suit torso, white shirt V, dark tie, lapels & belt
# ---------------------------------------------------------------------------


def build_torso(body: Body) -> None:
    """Burly tailored black bouncer suit jacket with broad padded shoulders, open V-neck front
    revealing a crisp white dress shirt & knotted dark tie with gold tie bar, sculpted notched
    lapels, folded white pocket square, brass security lapel pin, side flap pockets, two front
    buttons, and tailored suit trousers bridging into the legs."""
    t_segs = 18
    rings: list[list[Point]] = []
    for y, _, _, _ in TORSO_PROFILE:
        rings.append([torso_surface_point(y, 2 * math.pi * i / t_segs) for i in range(t_segs)])

    torso_faces = add_loft(
        body,
        rings,
        "suit",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.728, 0.0),
        pole_end=(0.0, 1.434, 0.015),
        smooth=True,
        row_parts={8: "shirt", 9: "shirt"},
        flat_rows={0, 8},
    )

    # Crisp white shirt V-front sheet exposed between the open suit lapels (y = 1.01..1.44)
    v_o, v_i = [], []
    for y, deg in (
        (1.445, 32.0),
        (1.360, 26.0),
        (1.260, 20.0),
        (1.160, 14.0),
        (1.060, 8.0),
        (1.005, 3.0),
    ):
        ro, ri = [], []
        for t in (-1.0, -0.5, 0.0, 0.5, 1.0):
            a = math.radians(t * deg)
            ro.append(torso_surface_point(y, a, 0.008))
            ri.append(torso_surface_point(y, a, -0.004))
        v_o.append(ro)
        v_i.append(ri)
    add_solid_sheet(body, v_o, v_i, "shirt", TORSO_SKIN, smooth=True)

    # Thick bull neck rising cleanly out of the crisp white shirt collar
    neck_skin = blend((1.40, "chest"), (1.46, "neck"), (1.52, "head"), soft=0.04)
    add_curved_tube(
        body,
        [(0.0, 1.425, 0.018), (0.0, 1.480, 0.026), (0.0, 1.540, 0.034)],
        [(0.110, 0.104), (0.104, 0.098), (0.100, 0.096)],
        "fur-white",
        neck_skin,
        sides=10,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Crisp folded white shirt collar flaps framing the tie knot
    for sx in SIDES.values():
        col_o, col_i = [], []
        for y, deg_in, deg_out, lift in (
            (1.448, 6.0, 44.0, 0.012),
            (1.405, 8.0, 38.0, 0.015),
            (1.370, 10.0, 22.0, 0.013),
        ):
            ro, ri = [], []
            for t in (0.0, 0.5, 1.0):
                a = math.radians(sx * (deg_in + (deg_out - deg_in) * t))
                ro.append(torso_surface_point(y, a, lift))
                ri.append(torso_surface_point(y, a, 0.002))
            col_o.append(ro)
            col_i.append(ri)
        add_solid_sheet(body, col_o, col_i, "shirt", "chest", smooth=False)

    # Sleek dark bouncer necktie: crisp Windsor knot + tapered blade down the white shirt V + gold tie bar!
    knot_p = torso_surface_point(1.392, 0.0, 0.022)
    add_ellipsoid(
        body,
        knot_p,
        (0.024, 0.022, 0.014),
        "tie-knot",
        "chest",
        u_segs=8,
        v_segs=4,
        smooth=False,
    )
    tie_o, tie_i = [], []
    tie_rows = [
        (1.376, 0.015, 0.019),
        (1.300, 0.021, 0.017),
        (1.210, 0.027, 0.016),
        (1.120, 0.032, 0.016),
        (1.060, 0.022, 0.015),
        (1.022, 0.005, 0.014),
    ]
    for y, hw, lift in tie_rows:
        p_c = torso_surface_point(y, 0.0, lift)
        p_in = torso_surface_point(y, 0.0, 0.004)
        tie_o.append([(p_c[0] - hw, y, p_c[2]), (p_c[0], y, p_c[2] + 0.003), (p_c[0] + hw, y, p_c[2])])
        tie_i.append([(p_in[0] - hw, y, p_in[2]), (p_in[0], y, p_in[2]), (p_in[0] + hw, y, p_in[2])])
    add_solid_sheet(body, tie_o, tie_i, "tie", "chest", smooth=False)

    # Gold tie bar clipped horizontally across the dark tie
    tb_c = torso_surface_point(1.225, 0.0, 0.021)
    add_chamfered_slab(
        body,
        Vector(tb_c),
        Matrix.Identity(3),
        0.028,
        0.0045,
        -0.003,
        0.004,
        "brass-hi",
        "chest",
        chamfer=0.001,
    )

    # Sculpted notched black suit lapels sweeping from collar down to the top button!
    for sx in SIDES.values():
        lap_o, lap_i = [], []
        lap_stations = [
            # (y, inner_deg, outer_deg, lift)
            (1.430, 28.0, 48.0, 0.013),
            (1.360, 22.0, 50.0, 0.016),
            (1.280, 17.0, 46.0, 0.017),
            (1.215, 13.0, 39.0, 0.016),
            (1.140, 9.0, 30.0, 0.014),
            (1.055, 4.0, 18.0, 0.012),
            (1.005, 2.0, 10.0, 0.010),
        ]
        for y, d_in, d_out, lift in lap_stations:
            ro, ri = [], []
            for t in (0.0, 0.5, 1.0):
                a = math.radians(sx * (d_in + (d_out - d_in) * t))
                ro.append(torso_surface_point(y, a, lift))
                ri.append(torso_surface_point(y, a, 0.001))
            lap_o.append(ro)
            lap_i.append(ri)
        add_solid_sheet(body, lap_o, lap_i, "suit-lapel", TORSO_SKIN, smooth=False)

    # Crisp folded white pocket square peeking from left breast pocket (+X)
    ps_p = torso_surface_point(1.205, math.radians(34.0), 0.014)
    add_chamfered_slab(
        body,
        Vector(ps_p),
        Euler((0.0, math.radians(34.0), math.radians(-8.0)), "XYZ").to_matrix(),
        0.028,
        0.013,
        -0.005,
        0.006,
        "shirt",
        "chest",
        chamfer=0.002,
    )
    # Welt strip below pocket square
    pw_p = torso_surface_point(1.190, math.radians(34.0), 0.013)
    add_chamfered_slab(
        body,
        Vector(pw_p),
        Euler((0.0, math.radians(34.0), 0.0), "XYZ").to_matrix(),
        0.034,
        0.007,
        -0.004,
        0.006,
        "suit-lapel",
        "chest",
        chamfer=0.0015,
    )
    # Small brass security lapel pin on left lapel (+X)
    pin_p = torso_surface_point(1.275, math.radians(26.0), 0.020)
    add_ellipsoid(body, pin_p, (0.009, 0.009, 0.005), "brass-hi", "chest", u_segs=6, v_segs=3, smooth=False)

    # Front suit jacket closure placket & 2 buttoned dark/brass suit buttons
    for by in (0.985, 0.895):
        bp = torso_surface_point(by, 0.0, 0.012)
        add_ellipsoid(body, bp, (0.012, 0.012, 0.006), "brass", TORSO_SKIN, u_segs=7, v_segs=3, smooth=False)

    # Two tailored side flap pockets near lower jacket waist
    for sx in SIDES.values():
        pk_o, pk_i = [], []
        for y in (0.855, 0.822):
            ro, ri = [], []
            for deg in (22.0, 38.0, 54.0):
                a = math.radians(sx * deg)
                ro.append(torso_surface_point(y, a, 0.012))
                ri.append(torso_surface_point(y, a, 0.001))
            pk_o.append(ro)
            pk_i.append(ri)
        add_solid_sheet(body, pk_o, pk_i, "suit-lapel", TORSO_SKIN, smooth=False)

    # Tailored black suit trousers pelvis smoothly bridging beneath jacket hem into thighs
    pelvis_levels = [
        (0.650, 0.174, 0.114, -0.118),
        (0.700, 0.198, 0.134, -0.140),
        (0.755, 0.208, 0.142, -0.146),
        (0.790, 0.206, 0.140, -0.144),
    ]
    p_segs = 14
    pelvis_rings = []
    for y, hw, fz, bz in pelvis_levels:
        ring = []
        for i in range(p_segs):
            ang = 2 * math.pi * i / p_segs
            s, c = math.sin(ang), math.cos(ang)
            zd = fz if c >= 0 else -bz
            ring.append((hw * s, y, zd * c))
        pelvis_rings.append(ring)
    add_loft(body, pelvis_rings, "trousers", "hips", cap_start=True, cap_end=True, smooth=True)


# ---------------------------------------------------------------------------
# Sculpted European badger head, sunglasses, coiled earpiece & face.ts
# ---------------------------------------------------------------------------


def build_head(body: Body) -> None:
    """Classic black-and-white striped European badger head with tapered wedge snout, white
    cheek ruffs, low-set white-rimmed cupped ears, dark wayfarer bouncer sunglasses, coiled
    security earpiece on his right ear, and full face.ts material set."""
    ox, oy, oz = HEAD_ORIGIN

    # 1. Sculpted badger skull loft (white front/blaze, grizzled silver-grey nape)
    h_segs = 14
    head_rings = [
        [head_surface_point(dy, 2 * math.pi * i / h_segs) for i in range(h_segs)]
        for dy, _, _, _ in HEAD_PROFILE
    ]
    skull_faces = add_loft(
        body,
        head_rings,
        "fur-white",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(ox, oy - 0.008, oz + 0.005),
        pole_end=(ox, oy + 0.258, oz - 0.008),
        smooth=True,
    )
    grey_slot = _ensure_slot(body, "fur-grey")
    for f in skull_faces:
        c = gltf(f.calc_center_median())
        if c.z < oz - 0.016:
            f.material_index = grey_slot

    # 2. Tapered European badger wedge snout projecting cleanly forward (+Z)
    snout_stations = [
        (oz + 0.092, oy + 0.078, 0.082, 0.058, 0.046),
        (oz + 0.138, oy + 0.074, 0.070, 0.050, 0.040),
        (oz + 0.182, oy + 0.070, 0.056, 0.041, 0.032),
        (oz + 0.214, oy + 0.067, 0.040, 0.030, 0.024),
    ]
    sn_segs = 10
    snout_rings: list[list[Point]] = []
    for z, yc, hw, th, bh in snout_stations:
        ring = []
        for i in range(sn_segs):
            ang = 2 * math.pi * i / sn_segs
            s, c = math.sin(ang), math.cos(ang)
            yh = th if c >= 0 else bh
            y_flat = yc + yh * c * (0.90 if c > 0.5 else 1.0)
            ring.append((ox + hw * s, y_flat, z))
        snout_rings.append(ring)
    add_loft(
        body,
        snout_rings,
        "fur-white",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.068, oz + 0.224),
        smooth=True,
    )

    # 3. Sculpted lower jaw & dark-trimmed badger chin
    jaw_stations = [
        (oz + 0.078, oy + 0.026, 0.072, 0.026),
        (oz + 0.130, oy + 0.028, 0.058, 0.024),
        (oz + 0.175, oy + 0.031, 0.042, 0.018),
        (oz + 0.198, oy + 0.034, 0.026, 0.013),
    ]
    j_segs = 8
    jaw_rings = [
        [
            (
                ox + hw * math.sin(2 * math.pi * i / j_segs),
                yc + hh * math.cos(2 * math.pi * i / j_segs),
                z,
            )
            for i in range(j_segs)
        ]
        for z, yc, hw, hh in jaw_stations
    ]
    add_loft(
        body,
        jaw_rings,
        "fur-dark",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.035, oz + 0.205),
        smooth=True,
    )

    # 4. Prominent sculpted dark badger nose pad at snout tip
    nose_stations = [
        (oz + 0.204, oy + 0.094, oy + 0.062, 0.034),
        (oz + 0.226, oy + 0.093, oy + 0.064, 0.031),
        (oz + 0.236, oy + 0.088, oy + 0.068, 0.021),
    ]
    n_rings = []
    for z, yt, yb, hw in nose_stations:
        ym = 0.5 * (yt + yb)
        n_rings.append(
            [
                (0.0, yt, z),
                (hw * 0.85, yt - 0.004, z),
                (hw, ym, z),
                (hw * 0.50, yb + 0.003, z),
                (0.0, yb, z),
                (-hw * 0.50, yb + 0.003, z),
                (-hw, ym, z),
                (-hw * 0.85, yt - 0.004, z),
            ]
        )
    add_loft(
        body,
        n_rings,
        "nose",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, oy + 0.078, oz + 0.242),
        smooth=True,
    )

    # 5. Swept angular white badger cheek ruffs
    for sx in SIDES.values():
        ruff_pts = [
            (sx * 0.086, oy + 0.060, oz + 0.098),
            (sx * 0.128, oy + 0.056, oz + 0.046),
            (sx * 0.142, oy + 0.052, oz - 0.004),
            (sx * 0.122, oy + 0.056, oz - 0.052),
        ]
        add_curved_tube(
            body,
            ruff_pts,
            [(0.025, 0.021), (0.031, 0.023), (0.024, 0.017), (0.011, 0.009)],
            "fur-white",
            "head",
            sides=6,
            up_hint=(0.0, 1.0, 0.0),
            pole_end_extend=0.010,
        )

    # 6. Iconic twin jet-black European badger eye-mask stripes hugging the skull surface
    for sx in SIDES.values():
        band_o: list[list[Point]] = []
        band_i: list[list[Point]] = []
        stations = [
            ((sx * 0.044, oy + 0.090, oz + 0.192), 0.014, (sx * 0.55, 0.35, 0.75), 0.7),
            ((sx * 0.062, oy + 0.112, oz + 0.146), 0.028, (sx * 0.50, 0.20, 0.84), 0.8),
            ((sx * 0.090, oy + 0.132, oz + 0.102), 0.038, (sx * 0.68, 0.15, 0.72), 1.0),
            ((sx * 0.122, oy + 0.158, oz + 0.056), 0.040, (sx * 0.85, 0.20, 0.48), 1.0),
            ((sx * 0.126, oy + 0.186, oz + 0.002), 0.036, (sx * 0.90, 0.35, 0.05), 0.9),
            ((sx * 0.100, oy + 0.188, oz - 0.055), 0.028, (sx * 0.72, 0.42, -0.55), 0.6),
            ((sx * 0.062, oy + 0.166, oz - 0.095), 0.018, (sx * 0.45, 0.30, -0.84), 0.0),
        ]
        v_steps = (-1.0, -0.45, 0.45, 1.0)
        for (px, py, pz), hh, (nx, ny, nz), lsc in stations:
            n_vec = Vector((nx, ny, nz)).normalized()
            up_b = Vector((-sx * 0.18, 0.98, 0.0)).normalized()
            up_b = (up_b - n_vec * up_b.dot(n_vec)).normalized()
            ro, ri = [], []
            for v in v_steps:
                edge_lift = (0.0025 if abs(v) > 0.9 else 0.0068) * lsc
                base_p = Vector((px, py, pz)) + up_b * (v * hh)
                ro.append(tuple(base_p + n_vec * edge_lift))
                ri.append(tuple(base_p - n_vec * 0.016))
            band_o.append(ro)
            band_i.append(ri)
        add_solid_sheet(body, band_o, band_i, "fur-black", "head", smooth=True)

    # 7. Low-set rounded European badger ears (black base, snowy-white rim, cupped inner ear)
    #    Top reaches y = 1.840 m (matching HEIGHT = 1.84 m and dobermann's ear-tip scale).
    base_ear, tip_ear = BIPED.ears
    for side, sx in SIDES.items():
        ear_skin = blend((0.0, "head"), (base_ear[1] - 0.01, f"ear_{side}"), soft=0.025)
        yaw = math.radians(-18.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        ear_stations = [
            (1.716, 0.104, 0.014, 0.038, 0.023, 0.004),
            (1.754, 0.118, 0.012, 0.044, 0.023, 0.006),
            (1.792, 0.126, 0.010, 0.038, 0.019, 0.005),
            (1.820, 0.128, 0.008, 0.025, 0.014, 0.003),
            (1.836, 0.126, 0.008, 0.011, 0.008, 0.001),
        ]
        e_rings = []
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
            ring = []
            for lx, lz in pts_local:
                rx = lx * cy_a + lz * sy_a
                rz = -lx * sy_a + lz * cy_a
                ring.append((sx * (cx + rx), y, cz + rz))
            e_rings.append(ring)
        add_loft(
            body,
            e_rings,
            "fur-black",
            ear_skin,
            cap_start=True,
            cap_end=True,
            pole_end=(sx * tip_ear[0], HEIGHT, tip_ear[2]),
            smooth=True,
            row_parts={2: "fur-white", 3: "fur-white", 4: "fur-white"},
        )
        add_ellipsoid(
            body,
            (sx * 0.120, 1.772, 0.024),
            (0.023, 0.028, 0.008),
            "inner-ear",
            ear_skin,
            u_segs=8,
            v_segs=4,
            rot_xyz=(-6.0, sx * 18.0, -sx * 12.0),
        )

    # 8. Full `face.ts` material set (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`)
    #    Eyes tucked cleanly behind the sunglasses lenses; stern furrowed brows sit visibly above
    #    the dark frames; deadpan mouth sits cleanly on the snout.
    for sx in SIDES.values():
        ex, ey, ez = sx * 0.064, oy + 0.128, oz + 0.136
        yaw = sx * 22.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        add_ellipsoid(
            body, (ex, ey, ez), (0.022, 0.020, 0.013), "eyes", "head", u_segs=8, v_segs=4, rot_xyz=(-3.0, yaw, 0.0)
        )
        p_c = eye_c + tx_vec * (-sx * 0.002) + fwd_vec * 0.011
        add_ellipsoid(
            body, tuple(p_c), (0.011, 0.011, 0.004), "pupils", "head", u_segs=6, v_segs=3, rot_xyz=(-3.0, yaw, 0.0)
        )
        c_c = p_c + tx_vec * (-0.004) + up_vec * 0.004 + fwd_vec * 0.003
        add_ellipsoid(
            body, tuple(c_c), (0.0035, 0.0035, 0.002), "eye-shine", "head", u_segs=5, v_segs=3, rot_xyz=(-3.0, yaw, 0.0)
        )
        # Heavy upper eyelid
        lid_c = eye_c + up_vec * 0.010 + fwd_vec * 0.006
        add_ellipsoid(
            body, tuple(lid_c), (0.023, 0.010, 0.010), "eyelids", "head", u_segs=8, v_segs=4, rot_xyz=(-3.0, yaw, 0.0)
        )
        # Furrowed stern brows visible right above the sunglasses top bar!
        brow_pts = [
            tuple(eye_c + tx_vec * (-sx * 0.028) + up_vec * 0.036 + fwd_vec * 0.020),
            tuple(eye_c + tx_vec * (sx * 0.002) + up_vec * 0.043 + fwd_vec * 0.020),
            tuple(eye_c + tx_vec * (sx * 0.032) + up_vec * 0.046 + fwd_vec * 0.014),
        ]
        add_curved_tube(
            body,
            brow_pts,
            [(0.0060, 0.0075), (0.0072, 0.0085), (0.0052, 0.0062)],
            "brows",
            "head",
            sides=5,
        )

    # 9. Classic dark bouncer sunglasses sitting cleanly across the snout bridge & eye sockets!
    shades_y = oy + 0.128
    shades_z = oz + 0.162
    # Nose bridge bar
    add_curved_tube(
        body,
        [(-0.026, shades_y + 0.008, shades_z + 0.004), (0.0, shades_y + 0.011, shades_z + 0.009), (0.026, shades_y + 0.008, shades_z + 0.004)],
        [(0.0065, 0.0055)] * 3,
        "shades-frame",
        "head",
        sides=6,
    )
    for sx in SIDES.values():
        lens_rot = Euler((math.radians(-4.0), math.radians(sx * 16.0), math.radians(-sx * 3.0)), "XYZ").to_matrix()
        lens_c = Vector((sx * 0.068, shades_y, shades_z - 0.006))
        # Thick wayfarer frame
        add_chamfered_slab(
            body, lens_c, lens_rot, 0.046, 0.029, -0.006, 0.006, "shades-frame", "head", chamfer=0.010
        )
        # Dark glossy lens inset proudly on front
        add_chamfered_slab(
            body, lens_c, lens_rot, 0.039, 0.022, 0.002, 0.0085, "shades-lens", "head", chamfer=0.008
        )
        # Crisp diagonal specular glint strip on each lens so sunglasses pop unmistakably!
        glint_rot = lens_rot @ Euler((0.0, 0.0, math.radians(-32.0)), "XYZ").to_matrix()
        glint_c = lens_c + lens_rot @ Vector((-0.010, 0.002, 0.0092))
        add_chamfered_slab(
            body, glint_c, glint_rot, 0.0045, 0.016, -0.001, 0.0018, "shades-glint", "head", chamfer=0.001
        )
        # Temple arm wrapping cleanly back along the badger's temple toward the ear
        arm_pts = [
            tuple(lens_c + lens_rot @ Vector((sx * 0.044, 0.012, -0.002))),
            (sx * 0.132, shades_y + 0.016, oz + 0.105),
            (sx * 0.146, shades_y + 0.024, oz + 0.042),
            (sx * 0.130, shades_y + 0.026, oz - 0.008),
        ]
        add_curved_tube(
            body,
            arm_pts,
            [(0.0055, 0.0080), (0.0050, 0.0075), (0.0045, 0.0065), (0.0040, 0.0050)],
            "shades-frame",
            "head",
            sides=5,
            up_hint=(0.0, 1.0, 0.0),
        )

    # Stern downturned deadpan badger mouth & philtrum line on the snout
    mouth_pts = [
        (-0.036, oy + 0.044, oz + 0.198),
        (-0.019, oy + 0.050, oz + 0.218),
        (0.000, oy + 0.052, oz + 0.224),
        (0.019, oy + 0.050, oz + 0.218),
        (0.036, oy + 0.044, oz + 0.198),
    ]
    add_curved_tube(body, mouth_pts, [0.0025, 0.0033, 0.0036, 0.0033, 0.0025], "mouth", "head", sides=4)
    add_curved_tube(
        body,
        [(0.0, oy + 0.068, oz + 0.232), (0.0, oy + 0.053, oz + 0.224)],
        [0.0020, 0.0022],
        "mouth",
        "head",
        sides=3,
    )

    # 10. Coiled security earpiece tucked cleanly at his RIGHT ear (-X), spiralling down
    #     behind his jaw and into the black suit collar!
    earbud_p = (-0.124, 1.710, 0.022)
    add_ellipsoid(body, earbud_p, (0.011, 0.013, 0.011), "earpiece-bud", "head", u_segs=7, v_segs=4)
    coil_skin = blend((1.40, "chest"), (1.47, "neck"), (1.54, "head"), soft=0.04)
    coil_pts: list[Point] = [
        (-0.130, 1.700, 0.016),
        (-0.142, 1.655, 0.004),
    ]
    n_coil = 20
    for i in range(n_coil):
        t = i / (n_coil - 1)
        y = 1.640 - t * 0.225
        cx = -0.140 + 0.026 * t
        cz = 0.004 - 0.014 * math.sin(math.pi * t) + 0.012 * t
        phase = t * 5.5 * 2.0 * math.pi
        r_coil = 0.0068 * math.sin(math.pi * min(1.0, max(0.06, t)))
        coil_pts.append((cx + r_coil * math.cos(phase), y, cz + r_coil * math.sin(phase)))
    coil_pts.append((-0.112, 1.408, 0.016))
    add_curved_tube(body, coil_pts, [0.0038] * len(coil_pts), "earpiece", coil_skin, sides=4)


def build_mouth_open(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Dedicated `face_mouth_open` node on `head`, tucked cleanly on the front-lower badger
    muzzle so talking reads unmistakably at room distance."""
    ox, oy, oz = HEAD_ORIGIN
    center = (ox, oy + 0.049, oz + 0.223)
    rx, ry_top, ry_bot = 0.023, 0.009, 0.015
    segs = 12

    def outline(scale: float) -> list[tuple[float, float]]:
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            lx = scale * rx * ca
            ly = scale * (ry_top if sa >= 0 else ry_bot) * sa
            pts.append((lx, ly))
        return pts

    def front_z(lx: float, ly: float) -> float:
        return 0.0032 + 0.28 * ly - 0.0055 * ((lx / rx) ** 2)

    bm = bmesh.new()
    inner = [bm.verts.new(blender((lx, ly, front_z(lx, ly)))) for lx, ly in outline(0.76)]
    rim = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.0014))) for lx, ly in outline(1.0)]
    back = [bm.verts.new(blender((lx, ly, front_z(lx, ly) - 0.016))) for lx, ly in outline(0.84)]
    f_pole = bm.verts.new(blender((0.0, 0.0, 0.0032)))
    b_pole = bm.verts.new(blender((0.0, 0.0, -0.018)))

    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((f_pole, inner[i], inner[j]))
        bm.faces.new((inner[i], rim[i], rim[j], inner[j]))
        bm.faces.new((rim[i], back[i], back[j], rim[j]))
        bm.faces.new((b_pole, back[j], back[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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


# ---------------------------------------------------------------------------
# Tailored suit sleeves, white cuffs, clawed badger paws, clipboard, trousers & shoes
# ---------------------------------------------------------------------------


def build_arms_and_legs(body: Body) -> None:
    """Tailored black suit sleeves with crisp white shirt cuffs, dark clawed badger paws (left
    paw gripping the guest-list clipboard), tailored black suit trousers, sturdy polished black
    security shoes grounded strictly at y = 0.000, and a short bushy badger tail."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        hip, kn, an, _toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        u_bone, f_bone, h_bone = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # 1. Structured black suit sleeve -> crisp white shirt cuff -> dark badger wrist
        arm_skin = blend(
            (0.0, h_bone),
            (wr.y - 0.008, f_bone),
            (el.y, u_bone),
            (sh.y + 0.015, "chest"),
            soft=0.055,
        )
        s_root = sh + Vector((-0.072 * sx, -0.002, 0.0))
        u_dir = (el - sh).normalized()
        f_dir = (wr - el).normalized()
        arm_pts = [
            tuple(s_root),
            tuple(sh + Vector((0.006 * sx, 0.008, 0.0))),
            tuple(sh + u_dir * 0.095),
            tuple(el - u_dir * 0.035),
            tuple(el + f_dir * 0.045),
            tuple(wr - f_dir * 0.036),
            tuple(wr - f_dir * 0.012),
            tuple(wr + f_dir * 0.006),
            tuple(wr + f_dir * 0.022),
        ]
        arm_r = [
            (0.088, 0.092),
            (0.086, 0.088),
            (0.078, 0.080),
            (0.068, 0.070),
            (0.064, 0.066),
            (0.058, 0.060),
            (0.052, 0.054),
            (0.046, 0.048),
            (0.042, 0.044),
        ]
        add_curved_tube(
            body,
            arm_pts,
            arm_r,
            "suit",
            arm_skin,
            sides=10,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={6: "shirt", 7: "fur-black"},
        )

        # 2. Broad dark clawed badger paw
        hand_skin = blend((wr.y - 0.018, h_bone), (wr.y + 0.020, f_bone), soft=0.018)
        palm_p = wr + (tip - wr) * 0.42
        add_ellipsoid(
            body,
            tuple(palm_p),
            (0.038, 0.046, 0.048),
            "fur-black",
            hand_skin,
            u_segs=8,
            v_segs=4,
            rot_xyz=(10.0, 0.0, sx * -8.0),
        )
        # Sculpted curled badger fingers + blunt ivory claws
        for f_off in (-0.024, -0.008, 0.008, 0.024):
            f_base = palm_p + Vector((sx * -0.006, -0.034, f_off))
            f_mid = f_base + Vector((sx * -0.012, -0.022, 0.004))
            f_tip = f_mid + Vector((sx * -0.014, -0.012, 0.004))
            add_curved_tube(
                body,
                [tuple(f_base), tuple(f_mid), tuple(f_tip)],
                [0.011, 0.009, 0.006],
                "fur-black",
                hand_skin,
                sides=5,
                row_parts={1: "claws"},
                pole_end_extend=0.005,
            )
        # Opposing thumb
        th_base = palm_p + Vector((sx * -0.018, -0.008, 0.030))
        th_tip = th_base + Vector((sx * -0.016, -0.026, 0.016))
        add_curved_tube(
            body,
            [tuple(th_base), tuple((th_base + th_tip) * 0.5), tuple(th_tip)],
            [0.012, 0.010, 0.007],
            "fur-black",
            hand_skin,
            sides=5,
            row_parts={1: "claws"},
            pole_end_extend=0.005,
        )

        # 3. Left paw (`hand_l`) carries the guest-list clipboard!
        if side == "l":
            cb_origin = palm_p + Vector((0.026, -0.008, 0.092))
            cb_rot = Euler((math.radians(-6.0), math.radians(52.0), math.radians(4.0)), "XYZ").to_matrix()

            hw, hh, ht = 0.096, 0.130, 0.010
            add_chamfered_slab(body, cb_origin, cb_rot, hw, hh, -ht, ht, "board", h_bone, chamfer=0.010)
            add_chamfered_slab(
                body, cb_origin, cb_rot, hw - 0.015, hh - 0.019, ht - 0.001, ht + 0.005, "paper", h_bone, chamfer=0.006
            )
            add_chamfered_slab(
                body,
                cb_origin + cb_rot @ Vector((0.0, hh - 0.018, 0.0)),
                cb_rot,
                0.036,
                0.015,
                ht + 0.003,
                ht + 0.014,
                "brass-hi",
                h_bone,
                chamfer=0.004,
            )
            clip_pts = [
                tuple(cb_origin + cb_rot @ Vector((-0.022, hh - 0.002, ht + 0.008))),
                tuple(cb_origin + cb_rot @ Vector((0.0, hh + 0.010, ht + 0.012))),
                tuple(cb_origin + cb_rot @ Vector((0.022, hh - 0.002, ht + 0.008))),
            ]
            add_curved_tube(body, clip_pts, [0.0042, 0.0050, 0.0042], "brass-hi", h_bone, sides=4)
            for idx, (ly, w_line) in enumerate(
                ((0.068, 0.056), (0.042, 0.050), (0.016, 0.060), (-0.010, 0.046), (-0.036, 0.054), (-0.062, 0.042))
            ):
                add_chamfered_slab(
                    body,
                    cb_origin + cb_rot @ Vector((-0.008, ly, ht + 0.006)),
                    cb_rot,
                    w_line,
                    0.0034,
                    -0.001,
                    0.0022,
                    "check-red" if idx == 0 else "ink",
                    h_bone,
                    chamfer=0.0008,
                )

        # 4. Sturdy tailored black suit trousers
        lx = hip.x
        leg_skin = blend(
            (0.0, foot_b),
            (an.y + 0.02, shin_b),
            (kn.y, thigh_b),
            (hip.y + 0.02, "hips"),
            soft=0.055,
        )
        leg_stations = [
            (0.790, hip.z, 0.092, 0.094),
            (0.640, hip.z + 0.004, 0.084, 0.086),
            (0.500, kn.z + 0.006, 0.076, 0.078),
            (0.395, kn.z + 0.006, 0.072, 0.074),
            (0.245, an.z + 0.004, 0.068, 0.070),
            (0.145, an.z, 0.066, 0.068),
        ]
        l_segs = 10
        leg_rings = [
            [
                (lx + rx * math.sin(2 * math.pi * i / l_segs), y, zc + rz * math.cos(2 * math.pi * i / l_segs))
                for i in range(l_segs)
            ]
            for y, zc, rx, rz in leg_stations
        ]
        add_loft(body, leg_rings, "trousers", leg_skin, cap_start=True, cap_end=True, smooth=True)

        # 5. Polished black security dress shoes grounded strictly at y = 0.000
        ankle_skin = blend((0.0, foot_b), (0.118, shin_b), soft=0.028)
        bz = an.z
        shaft_stations = [
            (0.155, bz, 0.062, 0.066),
            (0.112, bz + 0.006, 0.065, 0.074),
            (0.082, bz + 0.012, 0.067, 0.080),
        ]
        s_segs = 10
        shaft_rings = [
            [
                (lx + rx * math.sin(2 * math.pi * i / s_segs), y, zc + rz * math.cos(2 * math.pi * i / s_segs))
                for i in range(s_segs)
            ]
            for y, zc, rx, rz in shaft_stations
        ]
        add_loft(body, shaft_rings, "shoes", ankle_skin, cap_start=True, cap_end=True, smooth=True)

        sh_segs = 12
        shoe_stations = [
            (0.026, 0.066, bz + 0.178, bz - 0.074),
            (0.048, 0.068, bz + 0.174, bz - 0.076),
            (0.072, 0.064, bz + 0.146, bz - 0.072),
            (0.096, 0.059, bz + 0.096, bz - 0.066),
            (0.116, 0.054, bz + 0.064, bz - 0.056),
        ]
        shoe_rings = []
        for y, w, fz, bkz in shoe_stations:
            cz, rz = 0.5 * (fz + bkz), 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.94 + 0.08 * c)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            shoe_rings.append(ring)
        add_loft(body, shoe_rings, "shoes", foot_b, cap_start=True, cap_end=True, smooth=True)

        sole_stations = [
            (0.000, 0.070, bz + 0.184, bz - 0.078),
            (0.014, 0.071, bz + 0.185, bz - 0.079),
            (0.028, 0.068, bz + 0.181, bz - 0.076),
        ]
        sole_rings = []
        for y, w, fz, bkz in sole_stations:
            cz, rz = 0.5 * (fz + bkz), 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.94 + 0.08 * c)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            sole_rings.append(ring)
        add_loft(
            body,
            sole_rings,
            "shoe-sole",
            foot_b,
            cap_start=True,
            cap_end=True,
            pole_start=(lx, 0.000, bz + 0.052),
            pole_end=(lx, 0.028, bz + 0.052),
            smooth=False,
        )

        # Clean dress-shoe lace bars
        for ly, lz, hw in ((0.104, bz + 0.086, 0.028), (0.082, bz + 0.114, 0.029)):
            add_curved_tube(
                body,
                [(lx - hw, ly, lz - 0.006), (lx, ly + 0.004, lz + 0.004), (lx + hw, ly, lz - 0.006)],
                [0.0036, 0.0042, 0.0036],
                "shoe-trim",
                foot_b,
                sides=4,
            )

    # 6. Short bushy grizzled badger tail poking cleanly from beneath the suit jacket hem
    t0, t1, t2 = (Vector(p) for p in BIPED.tail)
    tail_skin = blend(
        (BIPED.tail[2][2], "tail_2"),
        (BIPED.tail[1][2], "tail_1"),
        (BIPED.tail[0][2], "hips"),
        axis=2,
        soft=0.035,
    )
    add_curved_tube(
        body,
        [tuple(t0 + Vector((0.0, 0.010, 0.030))), tuple(t0), tuple(t1), tuple(t2)],
        [0.034, 0.040, 0.034, 0.020],
        "fur-grey",
        tail_skin,
        sides=8,
        up_hint=(0.0, 1.0, 0.0),
        row_parts={2: "fur-white"},
        pole_end_extend=0.014,
    )


def build_body(body: Body) -> None:
    build_torso(body)
    build_head(body)
    build_arms_and_legs(body)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("bouncer-badger", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("bouncer-badger-body", rig.object)
    mouth_open = build_mouth_open(rig, materials)
    anchors(rig, BIPED)
    # Heavy, stern, chin-up bouncer swagger matching dobermann!
    style = Style(stride=0.78, knee=0.80, waddle=3.5, head=(-4.0, 0.0, 0.0))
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
            room="opening",
            clips=("idle", "talk", "walk", "sit"),
        )


if __name__ == "__main__":
    main()
