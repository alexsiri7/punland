"""The Dobermann doorman (`character/dobermann`): a big, stern-but-comic Dobermann bouncer
guarding the top of The Three Crows' stairs on show night. Imposing top-heavy inverted-triangle
silhouette: broad puffed-out black MA-1 bomber jacket with ribbed collar, cuffs and cinched hem,
heavy brass front zip & sleeve utility pocket, sleek angular black-and-tan Dobermann head with
long chiselled wedge snout, iconic rust-tan muzzle & furrowed eyebrow pips, tall sharp pointed
ears, coiled security earpiece tucked into his right ear, trim dark work trousers, chunky laced
security boots, short docked tail stub, and a guest-list clipboard gripped in his left paw.
About 1.84 m tall to his ear tips.

    blender -b --factory-startup --python art/blender/dobermann.py -- \\
        --out frontend/public/models/characters/dobermann.glb \\
        [--previews docs/screenshots/blender/dobermann]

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
    "fur-black": "#22232B",     # sleek charcoal-black Dobermann coat (never pure black)
    "fur-tan": "#B86E3E",       # classic rich rust-tan Dobermann muzzle, cheeks, chest & paws
    "fur-tan-hi": "#CE834E",    # warm lit rust-tan Dobermann eyebrow pips & muzzle accent
    "inner-ear": "#5A3832",     # muted dark terracotta inner ear hollow
    "nose": "#141418",          # sleek dark canine nose pad
    "eyes": "#F4EFE6",          # warm ivory sclera (face.ts expression morph target)
    "pupils": "#16161C",        # sharp narrowed ink pupils (face.ts)
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight (face.ts)
    "eyelids": "#2B2C36",       # heavy stern drooping upper eyelids (face.ts)
    "brows": "#C87A46",         # iconic Dobermann rust-tan furrowed brows (face.ts)
    "mouth": "#16161A",         # deadpan stern jowl / frown line (face.ts)
    "mouth-inside": "#1C1416",  # dark open talking mouth (`face_mouth_open`)
    "claws": "#2E2C36",         # dark blunt canine nails
    "bomber": "#26272E",        # STYLE.md Slot: puffed black MA-1 bomber jacket body & sleeves
    "bomber-rib": "#363844",    # STYLE.md Slot edge: rib-knit bomber collar, cuffs & waistband
    "bomber-lining": "#6E3830", # subtle muted crimson MA-1 lining flash at collar/pocket tag
    "tee": "#34363F",           # dark slate crew undershirt inside unzipped bomber collar
    "brass": "#C99A54",         # STYLE.md Lamp amber: heavy front zipper, sleeve zip & buckle
    "brass-hi": "#E3C58A",      # STYLE.md Sign gold: zip pull, clipboard clip & security bar
    "earpiece": "#A9A6B2",      # STYLE.md Muted text: coiled security acoustic tube
    "earpiece-bud": "#3A3C46",  # dark radio earbud
    "trousers": "#2E3A52",      # STYLE.md Dusk blue: trim tactical/work trousers
    "trouser-trim": "#3E4C68",  # knee seam & pocket welts
    "belt": "#3A2820",          # thick dark mahogany leather belt
    "boots": "#1E1F26",         # chunky black laced security boots
    "boot-trim": "#34363F",     # laces & ankle collar
    "boot-sole": "#2E2C36",     # thick sculpted lug sole
    "board": "#5A3828",         # chamfered dark mahogany guest-list clipboard
    "paper": "#D9CDB4",         # STYLE.md Flyer paper: guest-list sheet
    "ink": "#2A1C1A",           # STYLE.md Ink: guest-list entries
    "check-red": "#C8483B",     # STYLE.md Poster red: stern red X / bomber pocket tag
}

HEIGHT = 1.84

# Imposing, top-heavy comic bouncer proportions: big puffed bomber shoulders & broad chest tapering
# sharply into a cinched bomber waist over trim athletic legs, topped by a sleek narrow Dobermann
# head and tall radar-sharp pointed ears reaching 1.84 m!
BIPED = Biped(
    spine=(
        (0.0, 0.805, -0.008),   # hips
        (0.0, 1.005, 0.004),    # cinched bomber waist
        (0.0, 1.245, 0.020),    # broad puffed bomber chest
        (0.0, 1.405, 0.026),    # strong neck emerging from ribbed bomber collar
        (0.0, 1.500, 0.036),    # angular Dobermann skull
        (0.0, 1.675, 0.028),    # skull crown (ears tower above to 1.84 m!)
    ),
    arm=(
        (0.258, 1.290, 0.012),  # big puffed bomber shoulder
        (0.326, 1.030, 0.018),  # wide puffed elbow (clean silhouette gap!)
        (0.304, 0.785, 0.052),  # wrist clear of waist & hip
        (0.292, 0.690, 0.068),  # paw tips
    ),
    leg=(
        (0.102, 0.790, -0.004), # athletic planted hip
        (0.106, 0.425, 0.016),  # knee
        (0.108, 0.112, -0.006), # ankle
        (0.108, 0.024, 0.130),  # stompy boot toe
    ),
    back=(0.0, 1.225, -0.205),
    ears=((0.068, 1.635, 0.014), (0.098, HEIGHT, -0.004)),
    tail=((0.0, 0.795, -0.145), (0.0, 0.835, -0.210), (0.0, 0.870, -0.245)),
    hand=(0.298, 0.735, 0.060),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.060)

# Comic top-heavy MA-1 bomber jacket profile: (y, half_w, front_z, back_z)
# Cinched ribbed waistband flaring boldly into a puffed barrel chest and broad shoulders!
BOMBER_PROFILE = [
    (0.795, 0.184, 0.134, -0.136),  # cinched rib-knit waist hem bottom
    (0.845, 0.194, 0.144, -0.142),  # rib-knit waistband top (puffed jacket blossoms above!)
    (0.915, 0.222, 0.172, -0.158),  # puffed lower bomber blouse
    (1.015, 0.246, 0.192, -0.166),  # full mid-bomber barrel
    (1.125, 0.270, 0.206, -0.170),  # broad heroic bomber chest
    (1.225, 0.284, 0.208, -0.168),  # widest puffed upper chest & shoulder root
    (1.298, 0.274, 0.188, -0.154),  # smooth puffed deltoid crown
    (1.348, 0.224, 0.156, -0.126),  # strong trapezius slope
    (1.385, 0.140, 0.122, -0.088),  # ribbed bomber stand-collar base
    (1.425, 0.124, 0.110, -0.074),  # ribbed bomber stand-collar rim
]

HEAD_ORIGIN = (0.0, 1.445, 0.036)
# Sleek, angular, narrow Dobermann cranium: high proud brow ridge, lean cheeks, crisp planes!
HEAD_PROFILE = [
    (0.000, 0.066, 0.068, -0.060),  # throat / underside of jaw
    (0.032, 0.090, 0.088, -0.082),  # lean jaw angle
    (0.072, 0.106, 0.100, -0.098),  # chiselled cheekbones
    (0.115, 0.110, 0.102, -0.106),  # brow ridge / eye sockets
    (0.158, 0.100, 0.090, -0.102),  # proud narrow Dobermann forehead
    (0.196, 0.080, 0.066, -0.082),  # upper skull taper
    (0.224, 0.048, 0.036, -0.048),  # sleek crown peak (y ≈ 1.669; ears tower to 1.84!)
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
        start_part = row_parts.get(0, part) if row_parts else part
        if pole_start is not None:
            pv = bm.verts.new(blender(pole_start))
            for i in range(n):
                j = (i + 1) % n
                try:
                    f = bm.faces.new((pv, v_rings[0][j], v_rings[0][i]))
                    faces.append(f)
                    if start_part != part:
                        face_overrides.append((f, start_part))
                except ValueError:
                    pass
        else:
            try:
                f = bm.faces.new(list(reversed(v_rings[0])))
                faces.append(f)
                if start_part != part:
                    face_overrides.append((f, start_part))
            except ValueError:
                pass

    if cap_end:
        end_part = row_parts.get(len(v_rings) - 1, part) if row_parts else part
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            for i in range(n):
                j = (i + 1) % n
                try:
                    f = bm.faces.new((pv, v_rings[-1][i], v_rings[-1][j]))
                    faces.append(f)
                    if end_part != part:
                        face_overrides.append((f, end_part))
                except ValueError:
                    pass
        else:
            try:
                f = bm.faces.new(list(v_rings[-1]))
                faces.append(f)
                if end_part != part:
                    face_overrides.append((f, end_part))
            except ValueError:
                pass

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth)
    for f, p_name in face_overrides:
        if f.is_valid:
            f.material_index = _ensure_slot(body, p_name)
    for f in flat_faces:
        if f.is_valid:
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
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    rows, cols = len(outer_grid), len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            for quad in (
                (vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c]),
                (vi[r][c], vi[r + 1][c], vi[r + 1][c + 1], vi[r][c + 1]),
            ):
                try:
                    faces.append(bm.faces.new(quad))
                except ValueError:
                    pass
    for c in range(cols - 1):
        for quad in (
            (vo[0][c], vi[0][c], vi[0][c + 1], vo[0][c + 1]),
            (vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c]),
        ):
            try:
                faces.append(bm.faces.new(quad))
            except ValueError:
                pass
    for r in range(rows - 1):
        for quad in (
            (vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]),
            (vo[r][-1], vi[r][-1], vi[r + 1][-1], vo[r + 1][-1]),
        ):
            try:
                faces.append(bm.faces.new(quad))
            except ValueError:
                pass
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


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
    pts = [Vector(p) for p in points]
    n = len(pts)
    hint = Vector(up_hint)
    rings: list[list[Point]] = []
    prev_u: Vector | None = None

    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_u is None:
            ref = hint if abs(t.dot(hint.normalized())) < 0.92 else Vector((1.0, 0.0, 0.0))
            u = t.cross(ref).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            if u.length < 1e-6:
                ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.9 else Vector((0.0, 1.0, 0.0))
                u = t.cross(ref)
            u.normalize()
        v = t.cross(u).normalized()
        prev_u = u
        r = radii[i]
        ru, rv = (r, r) if isinstance(r, (int, float)) else r
        ring = [
            tuple(p + u * (ru * math.cos(2 * math.pi * k / sides)) + v * (rv * math.sin(2 * math.pi * k / sides)))
            for k in range(sides)
        ]
        rings.append(ring)

    pole_end = None
    if pole_end_extend > 0.0 and n >= 2:
        t_end = (pts[-1] - pts[-2]).normalized()
        pole_end = tuple(pts[-1] + t_end * pole_end_extend)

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
    centre: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 10,
    v_segs: int = 5,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = centre
    rx, ry, rz = radii
    rot = Euler(tuple(math.radians(a) for a in rot_xyz), "XYZ").to_matrix()

    def pt(lx: float, ly: float, lz: float) -> Point:
        v = Vector((cx, cy, cz)) + rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -0.5 * math.pi + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append(
            [
                pt(rx * cp * math.sin(2 * math.pi * iu / u_segs), ry * sp, rz * cp * math.cos(2 * math.pi * iu / u_segs))
                for iu in range(u_segs)
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=pt(0.0, -ry, 0.0),
        pole_end=pt(0.0, ry, 0.0),
        smooth=smooth,
    )


def add_chamfered_slab(
    body: Body,
    origin: Vector,
    rot: Matrix,
    hw: float,
    hh: float,
    z0: float,
    z1: float,
    part: str,
    skin: Skin | None,
    chamfer: float = 0.006,
) -> list[bmesh.types.BMFace]:
    c = min(chamfer, hw * 0.25, hh * 0.25)
    ring_xy = [
        (hw - c, hh),
        (hw, hh - c),
        (hw, -hh + c),
        (hw - c, -hh),
        (-hw + c, -hh),
        (-hw, -hh + c),
        (-hw, hh - c),
        (-hw + c, hh),
    ]

    def pt(lx: float, ly: float, lz: float) -> Point:
        v = origin + rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    r_back = [pt(x, y, z0) for x, y in ring_xy]
    r_mid_b = [pt(x * 1.02, y * 1.02, z0 + (z1 - z0) * 0.22) for x, y in ring_xy]
    r_mid_f = [pt(x * 1.02, y * 1.02, z0 + (z1 - z0) * 0.78) for x, y in ring_xy]
    r_front = [pt(x, y, z1) for x, y in ring_xy]
    return add_loft(body, [r_back, r_mid_b, r_mid_f, r_front], part, skin, smooth=False)


# ---------------------------------------------------------------------------
# Torso: puffed black MA-1 bomber jacket, ribbed trim, brass zip, belt & hips
# ---------------------------------------------------------------------------


def _bomber_point(y: float, angle: float, radial_pad: float = 0.0) -> Point:
    prof = BOMBER_PROFILE
    if y <= prof[0][0]:
        _, hw, fz, bz = prof[0]
    elif y >= prof[-1][0]:
        _, hw, fz, bz = prof[-1]
    else:
        for (y0, w0, f0, b0), (y1, w1, f1, b1) in zip(prof, prof[1:], strict=False):
            if y0 <= y <= y1:
                t = (y - y0) / (y1 - y0)
                hw = w0 + (w1 - w0) * t
                fz = f0 + (f1 - f0) * t
                bz = b0 + (b1 - b0) * t
                break
        else:
            _, hw, fz, bz = prof[-1]
    zc = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s, c = math.sin(angle), math.cos(angle)
    # Crisp angular chest planes so the two-step toon ramp catches the bomber's broad bulk
    sq = 1.0 + 0.06 * (s * s * c * c)
    return ((hw + radial_pad) * sq * s, y, zc + (rz + radial_pad) * sq * c)


def _head_point(dy: float, angle: float, radial_pad: float = 0.0) -> Point:
    ox, oy, oz = HEAD_ORIGIN
    prof = HEAD_PROFILE
    if dy <= prof[0][0]:
        _, rx, fz, bz = prof[0]
    elif dy >= prof[-1][0]:
        _, rx, fz, bz = prof[-1]
    else:
        for (d0, r0, f0, b0), (d1, r1, f1, b1) in zip(prof, prof[1:], strict=False):
            if d0 <= dy <= d1:
                t = (dy - d0) / (d1 - d0)
                rx = r0 + (r1 - r0) * t
                fz = f0 + (f1 - f0) * t
                bz = b0 + (b1 - b0) * t
                break
        else:
            _, rx, fz, bz = prof[-1]
    zc = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s, c = math.sin(angle), math.cos(angle)
    return (ox + (rx + radial_pad) * s, oy + dy, oz + zc + (rz + radial_pad) * c)


def build_torso(body: Body) -> None:
    """Puffed black MA-1 bomber jacket with ribbed waistband & stand-collar, heavy brass front
    zipper, crimson collar lining accent, dark crew tee with rust-tan Dobermann throat patch,
    slanted snap pockets, brass security bar, heavy leather belt & trim trouser pelvis."""
    # 1. Main puffed MA-1 bomber jacket body (ribbed hem row 0, bomber body rows 1..7, ribbed collar row 8)
    b_segs = 16
    bomber_rings = [
        [_bomber_point(y, 2 * math.pi * i / b_segs) for i in range(b_segs)]
        for y, _, _, _ in BOMBER_PROFILE
    ]
    add_loft(
        body,
        bomber_rings,
        "bomber",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.790, 0.0),
        pole_end=(0.0, 1.425, 0.020),
        smooth=True,
        row_parts={0: "bomber-rib", 8: "bomber-rib"},
        flat_rows={0, 8},
    )

    # Slight V-panel at upper front chest revealing dark crew tee & crimson MA-1 lining rim
    v_skin = blend((1.22, "chest"), (1.38, "neck"), soft=0.03)
    v_o, v_i = [], []
    for y, max_deg in ((1.280, 6.0), (1.345, 16.0), (1.395, 24.0), (1.428, 28.0)):
        ro, ri = [], []
        for k in range(5):
            u = -1.0 + 2.0 * k / 4.0
            ang = math.radians(u * max_deg)
            ro.append(_bomber_point(y, ang, radial_pad=0.005))
            ri.append(_bomber_point(y, ang, radial_pad=-0.006))
        v_o.append(ro)
        v_i.append(ri)
    add_solid_sheet(body, v_o, v_i, "tee", v_skin, smooth=False)

    # Subtle crimson MA-1 inner lining edge framing the open V-collar (flush against jacket!)
    for sx in SIDES.values():
        lin_pts = [
            _bomber_point(1.282, math.radians(sx * 7.5), 0.0048),
            _bomber_point(1.345, math.radians(sx * 18.0), 0.0052),
            _bomber_point(1.412, math.radians(sx * 28.0), 0.0050),
        ]
        add_curved_tube(body, lin_pts, [0.0038, 0.0042, 0.0038], "bomber-lining", v_skin, sides=4)

    # Strong muscular Dobermann neck rising out of bomber collar (charcoal-black back, rust-tan throat!)
    neck_skin = blend((1.36, "chest"), (1.41, "neck"), (1.47, "head"), soft=0.030)
    n_segs = 12
    neck_stations = [
        (1.375, 0.098, 0.088, 0.026),
        (1.425, 0.092, 0.084, 0.030),
        (1.475, 0.086, 0.080, 0.034),
    ]
    neck_rings = [
        [
            (rx * math.sin(2 * math.pi * i / n_segs), y, zc + rz * math.cos(2 * math.pi * i / n_segs))
            for i in range(n_segs)
        ]
        for y, rx, rz, zc in neck_stations
    ]
    neck_faces = add_loft(body, neck_rings, "fur-black", neck_skin, cap_start=True, cap_end=True, smooth=True)
    # Paint classic rust-tan Dobermann throat marking on the front of the neck!
    tan_slot = _ensure_slot(body, "fur-tan")
    for f in neck_faces:
        c = gltf(f.calc_center_median())
        if c.z > 0.055 and abs(c.x) < 0.062:
            f.material_index = tan_slot

    # 2. Heavy antique-brass front bomber zipper track + chunky pull tab (flush & crisp!)
    zip_pts = [
        _bomber_point(y, 0.0, 0.0032)
        for y in (0.805, 0.875, 0.960, 1.055, 1.155, 1.240, 1.285)
    ]
    add_curved_tube(
        body,
        zip_pts,
        [(0.0072, 0.0040)] * len(zip_pts),
        "brass",
        TORSO_SKIN,
        sides=4,
        smooth=False,
        up_hint=(1.0, 0.0, 0.0),
    )
    # Prominent gold zip slider & pull tab at top of zipper
    zp = _bomber_point(1.274, 0.0, 0.0068)
    add_chamfered_slab(
        body,
        Vector(zp),
        Euler((math.radians(-10.0), 0.0, 0.0), "XYZ").to_matrix(),
        0.0095,
        0.016,
        -0.003,
        0.0045,
        "brass-hi",
        "chest",
        chamfer=0.002,
    )

    # Slanted MA-1 bomber hand-warmer welt pockets with brass snaps on lower front
    for sx in SIDES.values():
        p_pts = [
            _bomber_point(0.915, math.radians(sx * 24.0), 0.008),
            _bomber_point(0.985, math.radians(sx * 36.0), 0.009),
            _bomber_point(1.045, math.radians(sx * 46.0), 0.008),
        ]
        add_curved_tube(body, p_pts, [(0.011, 0.006)] * 3, "bomber-rib", TORSO_SKIN, sides=4, smooth=False)
        snap = _bomber_point(0.985, math.radians(sx * 36.0), 0.014)
        add_ellipsoid(body, snap, (0.0075, 0.0075, 0.0045), "brass-hi", TORSO_SKIN, u_segs=6, v_segs=3)

    # Crisp brass security ID bar pinned on left chest (+X)
    bx, by, bz = _bomber_point(1.195, math.radians(22.0), 0.008)
    b_rot = Euler((math.radians(-6.0), math.radians(22.0), 0.0), "XYZ").to_matrix()
    add_chamfered_slab(body, Vector((bx, by, bz)), b_rot, 0.036, 0.013, -0.003, 0.006, "brass-hi", "chest", chamfer=0.003)
    add_chamfered_slab(
        body,
        Vector((bx, by, bz)) + b_rot @ Vector((0.0, 0.0, 0.006)),
        b_rot,
        0.025,
        0.0035,
        -0.001,
        0.002,
        "ink",
        "chest",
        chamfer=0.0008,
    )

    # 3. Trim athletic trouser pelvis & thick dark leather belt + brass buckle peeking under bomber hem
    pelvis_stations = [
        (0.680, 0.172, 0.120, -0.122),
        (0.745, 0.178, 0.124, -0.126),
        (0.805, 0.180, 0.126, -0.128),
    ]
    p_segs = 14
    pelvis_rings = []
    for y, hw, fz, bz in pelvis_stations:
        zc, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
        pelvis_rings.append(
            [
                (hw * math.sin(2 * math.pi * i / p_segs), y, zc + rz * math.cos(2 * math.pi * i / p_segs))
                for i in range(p_segs)
            ]
        )
    add_loft(body, pelvis_rings, "trousers", "hips", cap_start=True, cap_end=True, smooth=True)

    # Heavy leather belt & brass buckle right below bomber waistband
    belt_rings = [
        [
            (0.184 * math.sin(2 * math.pi * i / p_segs), y, 0.130 * math.cos(2 * math.pi * i / p_segs))
            for i in range(p_segs)
        ]
        for y in (0.764, 0.800)
    ]
    add_loft(body, belt_rings, "belt", "hips", cap_start=True, cap_end=True, smooth=False)
    add_chamfered_slab(
        body,
        Vector((0.0, 0.782, 0.136)),
        Matrix.Identity(3),
        0.030,
        0.021,
        -0.005,
        0.007,
        "brass-hi",
        "hips",
        chamfer=0.004,
    )


# ---------------------------------------------------------------------------
# Angular black-and-tan Dobermann head, tall pointed ears, earpiece, face
# ---------------------------------------------------------------------------


def build_head(body: Body) -> None:
    """Chiselled, stern-but-comic black-and-tan Dobermann head: sleek angular charcoal-black
    cranium, long tapered canine wedge snout with black bridge & rust-tan cheeks/muzzle/jaw,
    tall bolt-upright pointed Dobermann ears (skinned to `ear_l`/`ear_r` with one tip cocked
    ever so slightly for comic personality!), iconic rust-tan eyebrow pips doubling as stern
    furrowed brows, narrowed half-lidded eyes, deadpan downturned jowl mouth, and a coiled
    security earpiece tucked into his right ear."""
    ox, oy, oz = HEAD_ORIGIN

    # 1. Main sculpted angular Dobermann cranium (charcoal-black skull, rust-tan lower cheeks!)
    h_segs = 14
    head_rings = [
        [_head_point(dy, 2 * math.pi * i / h_segs) for i in range(h_segs)]
        for dy, _, _, _ in HEAD_PROFILE
    ]
    skull_faces = add_loft(
        body,
        head_rings,
        "fur-black",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=(ox, oy - 0.008, oz + 0.004),
        pole_end=(ox, oy + 0.232, oz - 0.006),
        smooth=True,
    )
    # Paint warm rust-tan Dobermann cheek patches on lower front cheeks!
    tan_slot = _ensure_slot(body, "fur-tan")
    for f in skull_faces:
        c = gltf(f.calc_center_median())
        if c.y < oy + 0.095 and c.z > oz + 0.015:
            f.material_index = tan_slot

    # 2. Long, proud, chiselled Dobermann wedge snout projecting cleanly forward (+Z)!
    #    Flat crisp top nasal bridge in charcoal-black, lower muzzle & jowls in warm rust-tan!
    snout_stations = [
        # (z_abs, y_center, half_w, top_h, bot_h)
        (oz + 0.072, oy + 0.080, 0.068, 0.048, 0.040),  # snout root at stop
        (oz + 0.125, oy + 0.077, 0.056, 0.041, 0.036),  # mid nasal bridge
        (oz + 0.178, oy + 0.074, 0.046, 0.034, 0.032),  # sleek long Dobermann muzzle
        (oz + 0.218, oy + 0.072, 0.036, 0.027, 0.026),  # chiselled front muzzle pad
    ]
    sn_segs = 10
    snout_rings = []
    for z, yc, hw, th, bh in snout_stations:
        ring = []
        for i in range(sn_segs):
            ang = 2 * math.pi * i / sn_segs  # 0 = top (+Y), pi/2 = +X
            s, c = math.sin(ang), math.cos(ang)
            yh = th if c >= 0 else bh
            # Flatten top nasal bridge cleanly like a classic noble Dobermann!
            y_val = yc + yh * c * (0.86 if c > 0.45 else 1.0)
            ring.append((ox + hw * s, y_val, z))
        snout_rings.append(ring)
    snout_faces = add_loft(
        body,
        snout_rings,
        "fur-black",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.074, oz + 0.230),
        smooth=False,
    )
    # Paint lower half & sides of the long snout in warm rust-tan Dobermann markings!
    for f in snout_faces:
        c = gltf(f.calc_center_median())
        if c.y < oy + 0.082:
            f.material_index = tan_slot

    # 3. Strong, slightly stern square Dobermann lower jaw & chin (rust-tan)
    jaw_stations = [
        (oz + 0.068, oy + 0.028, 0.056, 0.024),
        (oz + 0.122, oy + 0.030, 0.046, 0.022),
        (oz + 0.174, oy + 0.034, 0.036, 0.018),
        (oz + 0.204, oy + 0.038, 0.025, 0.014),
    ]
    j_segs = 8
    jaw_rings = [
        [
            (ox + hw * math.sin(2 * math.pi * i / j_segs), yc + hh * math.cos(2 * math.pi * i / j_segs), z)
            for i in range(j_segs)
        ]
        for z, yc, hw, hh in jaw_stations
    ]
    add_loft(
        body,
        jaw_rings,
        "fur-tan",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(ox, oy + 0.040, oz + 0.214),
        smooth=False,
    )

    # 4. Sleek angular black canine nose pad at the tip of the long snout
    nose_stations = [
        (oz + 0.214, oy + 0.098, oy + 0.068, 0.028),
        (oz + 0.234, oy + 0.097, oy + 0.070, 0.026),
        (oz + 0.244, oy + 0.093, oy + 0.074, 0.017),
    ]
    n_rings = []
    for z, yt, yb, hw in nose_stations:
        ym = 0.5 * (yt + yb)
        n_rings.append(
            [
                (0.0, yt, z),
                (hw * 0.88, yt - 0.003, z),
                (hw, ym + 0.002, z),
                (hw * 0.48, yb + 0.002, z),
                (0.0, yb, z),
                (-hw * 0.48, yb + 0.002, z),
                (-hw, ym + 0.002, z),
                (-hw * 0.88, yt - 0.003, z),
            ]
        )
    add_loft(
        body,
        n_rings,
        "nose",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, oy + 0.084, oz + 0.250),
        smooth=False,
    )

    # 5. Tall, razor-sharp, bolt-upright cropped Dobermann ears (skinned to `ear_l`/`ear_r`!)
    #    Towering to y = 1.840 m — the single boldest silhouette feature on the entire character!
    #    Give the left ear a subtle 4-degree comic cock outward at the tip for personality.
    for side, sx in SIDES.items():
        ear_bone = f"ear_{side}"
        ear_skin = blend((1.62, "head"), (1.665, ear_bone), soft=0.022)
        comic_tip = 0.010 if side == "l" else 0.0
        yaw = math.radians(-16.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        ear_stations = [
            # (y, cx, cz, hw, dz, cup)
            (1.622, 0.066, 0.018, 0.036, 0.022, 0.005),
            (1.678, 0.078, 0.014, 0.034, 0.019, 0.006),
            (1.738, 0.088, 0.008, 0.026, 0.015, 0.005),
            (1.792, 0.095 + comic_tip * 0.5, 0.002, 0.016, 0.010, 0.003),
            (1.832, 0.099 + comic_tip, -0.003, 0.007, 0.006, 0.001),
        ]
        e_rings = []
        for y, cx, cz, hw, dz, cup in ear_stations:
            pts_local = [
                (0.0, dz - cup),
                (hw * 0.72, dz * 0.68),
                (hw, 0.0),
                (hw * 0.65, -dz * 0.85),
                (0.0, -dz),
                (-hw * 0.65, -dz * 0.85),
                (-hw, 0.0),
                (-hw * 0.72, dz * 0.68),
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
            pole_end=(sx * (0.100 + comic_tip), HEIGHT, -0.004),
            smooth=False,
        )
        # Tall slender cupped inner ear hollow facing forward-outward
        add_ellipsoid(
            body,
            (sx * 0.084, 1.720, 0.024),
            (0.016, 0.068, 0.006),
            "inner-ear",
            ear_skin,
            u_segs=8,
            v_segs=4,
            rot_xyz=(-4.0, sx * 16.0, -sx * 8.0),
        )

    # 6. Stern-but-comic Dobermann face — full `face.ts` material set:
    #    `eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`
    for sx in SIDES.values():
        ex, ey, ez = sx * 0.052, oy + 0.124, oz + 0.114
        yaw = sx * 22.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Crisp ivory sclera
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0235, 0.0210, 0.0145),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Small sharp focused dark pupil (reads intensely serious!)
        p_c = eye_c + tx_vec * (-sx * 0.002) + up_vec * (-0.001) + fwd_vec * 0.0126
        add_ellipsoid(
            body,
            tuple(p_c),
            (0.0110, 0.0118, 0.0046),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Warm upper-left catchlight
        c_c = p_c + tx_vec * (-0.0040) + up_vec * 0.0042 + fwd_vec * 0.0032
        add_ellipsoid(
            body,
            tuple(c_c),
            (0.0038, 0.0038, 0.0022),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(-3.0, yaw, 0.0),
        )

        # Heavy sculpted scowling upper eyelid sloped down toward the nose bridge!
        lid_o, lid_i = [], []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                # Inner edge (u*sx < 0) lowered sharply = classic stern bouncer glare!
                slant = 0.0055 * (u * sx)
                edge_y = 0.0075 - 0.0030 * (u * u) + slant
                top_y = 0.0235 - 0.0042 * (u * u) + slant * 0.5
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0255 * (1.0 - 0.08 * row_t)
                dome_r2 = (lx / 0.027) ** 2 + (ly / 0.025) ** 2
                lz_surf = 0.0155 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0036)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0026)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Iconic Dobermann rust-tan eyebrow pips sculpted into thick stern furrowed V-brows!
        brow_pts = [
            tuple(eye_c + tx_vec * (-sx * 0.025) + up_vec * 0.021 + fwd_vec * 0.016),
            tuple(eye_c + tx_vec * (sx * 0.000) + up_vec * 0.028 + fwd_vec * 0.017),
            tuple(eye_c + tx_vec * (sx * 0.026) + up_vec * 0.032 + fwd_vec * 0.013),
        ]
        add_curved_tube(
            body,
            brow_pts,
            [(0.0058, 0.0072), (0.0068, 0.0080), (0.0048, 0.0058)],
            "brows",
            "head",
            sides=5,
        )

    # Stern downturned deadpan Dobermann mouth & philtrum line on the long snout
    mouth_pts = [
        (-0.034, oy + 0.044, oz + 0.194),
        (-0.018, oy + 0.050, oz + 0.214),
        (0.000, oy + 0.052, oz + 0.220),
        (0.018, oy + 0.050, oz + 0.214),
        (0.034, oy + 0.044, oz + 0.194),
    ]
    add_curved_tube(body, mouth_pts, [0.0024, 0.0032, 0.0035, 0.0032, 0.0024], "mouth", "head", sides=4)
    add_curved_tube(
        body,
        [(0.0, oy + 0.070, oz + 0.228), (0.0, oy + 0.053, oz + 0.220)],
        [0.0020, 0.0022],
        "mouth",
        "head",
        sides=3,
    )

    # 7. Coiled security earpiece tucked cleanly at his RIGHT ear (-X), spiralling neatly down
    #    behind his jaw and into the ribbed black bomber collar!
    earbud_p = (-0.094, 1.622, 0.022)
    add_ellipsoid(body, earbud_p, (0.010, 0.012, 0.010), "earpiece-bud", "head", u_segs=7, v_segs=4)
    coil_skin = blend((1.39, "chest"), (1.45, "neck"), (1.52, "head"), soft=0.04)
    coil_pts: list[Point] = [
        (-0.100, 1.616, 0.018),
        (-0.118, 1.592, 0.008),
    ]
    n_coil = 18
    for i in range(n_coil):
        t = i / (n_coil - 1)
        y = 1.582 - t * 0.168
        cx = -0.118 + 0.004 * t
        cz = 0.006 - 0.014 * math.sin(math.pi * t) + 0.010 * t
        phase = t * 5.0 * 2.0 * math.pi
        r_coil = 0.0065 * math.sin(math.pi * min(1.0, max(0.05, t)))
        coil_pts.append((cx + r_coil * math.cos(phase), y, cz + r_coil * math.sin(phase)))
    coil_pts.append((-0.106, 1.402, 0.014))
    add_curved_tube(body, coil_pts, [0.0036] * len(coil_pts), "earpiece", coil_skin, sides=4)


def build_mouth_open(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Dedicated `face_mouth_open` node on `head`, tucked cleanly on the front-lower Dobermann
    muzzle so talking reads unmistakably at room distance."""
    ox, oy, oz = HEAD_ORIGIN
    center = (ox, oy + 0.049, oz + 0.219)
    rx, ry_top, ry_bot = 0.022, 0.009, 0.015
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
# Puffed bomber sleeves, sleeve utility pocket, Dobermann paws, clipboard, legs & boots
# ---------------------------------------------------------------------------


def build_arms_and_legs(body: Body) -> None:
    """Puffed MA-1 bomber sleeves with ribbed wrist cuffs & upper-left zippered utility pocket,
    sculpted black-and-tan Dobermann paws (left paw gripping the guest-list clipboard!), trim
    dark tactical trousers, chunky laced combat boots grounded at y = 0.000, and a short docked
    Dobermann tail stub."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        hip, kn, an, _toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        u_bone, f_bone, h_bone = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # 1. Puffed MA-1 bomber sleeve -> cinched rib-knit wrist cuff -> sleek dark wrist
        arm_skin = blend(
            (0.0, h_bone),
            (wr.y - 0.008, f_bone),
            (el.y, u_bone),
            (sh.y + 0.015, "chest"),
            soft=0.055,
        )
        s_root = sh + Vector((-0.072 * sx, -0.002, 0.0))
        s_mid = sh + Vector((-0.018 * sx, -0.008, 0.0))
        s_cap = sh + Vector((0.022 * sx, -0.036, 0.002))
        bicep_mid = sh.lerp(el, 0.45) + Vector((0.012 * sx, 0.0, 0.002))
        elbow_p = el + Vector((0.006 * sx, 0.0, 0.0))
        fore_mid = el.lerp(wr, 0.45) + Vector((0.004 * sx, 0.0, 0.004))
        cuff_top = el.lerp(wr, 0.80)
        cuff_bot = el.lerp(wr, 0.94)
        wrist_lo = wr + Vector((0.0, -0.012, 0.002))

        arm_spine = [s_root, s_mid, s_cap, bicep_mid, elbow_p, fore_mid, cuff_top, cuff_bot, wrist_lo]
        arm_radii = [
            (0.084, 0.090),
            (0.088, 0.094),
            (0.087, 0.092),  # smooth puffed bomber shoulder!
            (0.086, 0.090),  # puffed bicep!
            (0.081, 0.084),  # wide puffed elbow
            (0.075, 0.077),  # bloused forearm sleeve
            (0.058, 0.060),  # cinched rib-knit bomber wrist cuff
            (0.050, 0.052),
            (0.040, 0.042),  # sleek Dobermann wrist emerging
        ]
        add_curved_tube(
            body,
            [tuple(p) for p in arm_spine],
            arm_radii,
            "bomber",
            arm_skin,
            sides=10,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={6: "bomber-rib", 7: "bomber-rib", 8: "fur-black"},
        )

        # Classic MA-1 bomber zippered utility pocket + red "REMOVE BEFORE GIG" tag on left bicep (+X)!
        if side == "l":
            pk_c = sh.lerp(el, 0.42) + Vector((0.094, 0.0, 0.006))
            pk_rot = Euler((0.0, math.radians(82.0), math.radians(-10.0)), "XYZ").to_matrix()
            add_chamfered_slab(body, pk_c, pk_rot, 0.036, 0.048, -0.006, 0.012, "bomber-rib", u_bone, chamfer=0.004)
            # Brass pocket zip vertical strip
            add_chamfered_slab(
                body,
                pk_c + pk_rot @ Vector((0.020, 0.0, 0.012)),
                pk_rot,
                0.004,
                0.036,
                -0.002,
                0.003,
                "brass-hi",
                u_bone,
                chamfer=0.001,
            )
            # Signature red bomber-jacket zipper pull ribbon hanging off the sleeve pocket!
            add_chamfered_slab(
                body,
                pk_c + pk_rot @ Vector((0.020, -0.052, 0.014)),
                pk_rot,
                0.009,
                0.024,
                -0.002,
                0.002,
                "check-red",
                u_bone,
                chamfer=0.001,
            )

        # 2. Sculpted black-and-tan Dobermann paw: broad dark palm + rust-tan fingers + thumb
        hand_skin = blend((0.0, h_bone), (wr.y - 0.006, f_bone), soft=0.020)
        palm_p = wr.lerp(tip, 0.46) + Vector((-0.004 * sx, 0.0, 0.004))
        knuckle_p = wr.lerp(tip, 0.78) + Vector((-0.008 * sx, 0.0, 0.008))
        finger_tip = tip + Vector((-0.016 * sx, 0.008, 0.012))

        add_curved_tube(
            body,
            [tuple(wrist_lo), tuple(palm_p), tuple(knuckle_p), tuple(finger_tip)],
            [(0.038, 0.034), (0.044, 0.032), (0.040, 0.026), (0.026, 0.017)],
            "fur-black",
            hand_skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={2: "fur-tan", 3: "fur-tan"},
            pole_end_extend=0.010,
        )
        # Articulated rust-tan Dobermann thumb on inner-front side
        th_root = palm_p + Vector((-0.022 * sx, 0.012, 0.018))
        th_mid = palm_p + Vector((-0.036 * sx, -0.006, 0.032))
        th_tip = palm_p + Vector((-0.034 * sx, -0.024, 0.036))
        add_curved_tube(
            body,
            [tuple(th_root), tuple(th_mid), tuple(th_tip)],
            [0.016, 0.014, 0.010],
            "fur-tan",
            hand_skin,
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.006,
        )

        # 3. Left paw (`hand_l`) carries the guest-list clipboard!
        #    Angled cleanly so it reads unmistakably from front, 3/4, and side, with zero hip clipping!
        if side == "l":
            cb_origin = palm_p + Vector((0.026, -0.008, 0.092))
            cb_rot = Euler((math.radians(-6.0), math.radians(52.0), math.radians(4.0)), "XYZ").to_matrix()

            hw, hh, ht = 0.096, 0.130, 0.010
            # Chamfered dark mahogany clipboard
            add_chamfered_slab(body, cb_origin, cb_rot, hw, hh, -ht, ht, "board", h_bone, chamfer=0.010)
            # Cream guest-list sheet
            add_chamfered_slab(
                body, cb_origin, cb_rot, hw - 0.015, hh - 0.019, ht - 0.001, ht + 0.005, "paper", h_bone, chamfer=0.006
            )
            # Prominent gold spring clip at top centre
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
            # Clip wire arch
            clip_pts = [
                tuple(cb_origin + cb_rot @ Vector((-0.022, hh - 0.002, ht + 0.008))),
                tuple(cb_origin + cb_rot @ Vector((0.0, hh + 0.010, ht + 0.012))),
                tuple(cb_origin + cb_rot @ Vector((0.022, hh - 0.002, ht + 0.008))),
            ]
            add_curved_tube(body, clip_pts, [0.0042, 0.0050, 0.0042], "brass-hi", h_bone, sides=4)
            # Crisp ink guest-list lines + stern red cross-off mark on top entry!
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

        # 4. Trim athletic dark tactical trousers (creates comic top-heavy contrast with puffed bomber!)
        lx = hip.x
        leg_skin = blend(
            (0.0, foot_b),
            (an.y + 0.02, shin_b),
            (kn.y, thigh_b),
            (hip.y + 0.02, "hips"),
            soft=0.055,
        )
        leg_stations = [
            (0.790, hip.z, 0.084, 0.088),
            (0.640, hip.z + 0.004, 0.076, 0.080),
            (0.500, kn.z + 0.006, 0.068, 0.072),
            (0.395, kn.z + 0.006, 0.064, 0.068),
            (0.245, an.z + 0.004, 0.060, 0.064),
            (0.165, an.z, 0.058, 0.062),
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

        # 5. Chunky stompy laced black security boots grounded strictly at y = 0.000!
        ankle_skin = blend((0.0, foot_b), (0.118, shin_b), soft=0.028)
        bz = an.z
        shaft_stations = [
            (0.188, bz - 0.002, 0.066, 0.070),
            (0.150, bz + 0.000, 0.067, 0.072),
            (0.112, bz + 0.006, 0.068, 0.077),
            (0.084, bz + 0.012, 0.069, 0.082),
        ]
        s_segs = 10
        shaft_rings = [
            [
                (lx + rx * math.sin(2 * math.pi * i / s_segs), y, zc + rz * math.cos(2 * math.pi * i / s_segs))
                for i in range(s_segs)
            ]
            for y, zc, rx, rz in shaft_stations
        ]
        add_loft(
            body,
            shaft_rings,
            "boots",
            ankle_skin,
            cap_start=True,
            cap_end=True,
            smooth=True,
            row_parts={0: "boot-trim"},
        )

        # Sculpted boot upper (rounded steel-toe cap, sloped instep, heel counter)
        sh_segs = 12
        boot_stations = [
            (0.028, 0.066, bz + 0.178, bz - 0.074),
            (0.050, 0.068, bz + 0.176, bz - 0.076),
            (0.074, 0.064, bz + 0.148, bz - 0.072),
            (0.098, 0.060, bz + 0.096, bz - 0.066),
            (0.118, 0.055, bz + 0.064, bz - 0.056),
        ]
        boot_rings = []
        for y, w, fz, bkz in boot_stations:
            cz, rz = 0.5 * (fz + bkz), 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.94 + 0.08 * c)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            boot_rings.append(ring)
        add_loft(body, boot_rings, "boots", foot_b, cap_start=True, cap_end=True, smooth=True)

        # Thick bevelled lug sole strictly grounded at y = 0.000
        sole_stations = [
            (0.000, 0.070, bz + 0.184, bz - 0.078),
            (0.015, 0.072, bz + 0.186, bz - 0.080),
            (0.030, 0.069, bz + 0.182, bz - 0.076),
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
            "boot-sole",
            foot_b,
            cap_start=True,
            cap_end=True,
            pole_start=(lx, 0.000, bz + 0.052),
            pole_end=(lx, 0.030, bz + 0.052),
            smooth=False,
        )

        # 4 crisp boot lace bars across shaft & instep
        for ly, lz, hw, l_skin in (
            (0.156, bz + 0.072, 0.028, ankle_skin),
            (0.130, bz + 0.075, 0.029, ankle_skin),
            (0.106, bz + 0.088, 0.030, ankle_skin),
            (0.084, bz + 0.118, 0.031, foot_b),
        ):
            add_curved_tube(
                body,
                [(lx - hw, ly, lz - 0.007), (lx, ly + 0.004, lz + 0.004), (lx + hw, ly, lz - 0.007)],
                [0.0040, 0.0046, 0.0040],
                "boot-trim",
                l_skin,
                sides=4,
            )

    # 6. Authentic short perky docked Dobermann tail stub poking out just below bomber waist hem!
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
        [tuple(t0 + Vector((0.0, -0.008, 0.025))), tuple(t0), tuple(t1), tuple(t2)],
        [0.026, 0.024, 0.020, 0.015],
        "fur-black",
        tail_skin,
        sides=7,
        up_hint=(0.0, 1.0, 0.0),
        pole_end_extend=0.010,
    )


def build_body(body: Body) -> None:
    build_torso(body)
    build_head(body)
    build_arms_and_legs(body)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("dobermann", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("dobermann-body", rig.object)
    mouth_open = build_mouth_open(rig, materials)
    anchors(rig, BIPED)
    # Heavy, stern, chin-up bouncer swagger!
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
