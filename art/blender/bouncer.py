"""The Bouncer (`character/bouncer`): the big, slow-talking European badger in a tight black
T-shirt guarding the stairs down to The Holding Pen's open mic (`story/annie/character/the-bouncer.md`).
Broad-shouldered barrel chest, angular sculpted badger wedge snout, bold twin black eye-mask
stripes sweeping past heavy-lidded sceptical eyes to low-set white-rimmed ears, coiled security
earpiece, fitted black bouncer tee with chamfered brass security bar, heavy leather belt & jeans,
laced combat boots, sculpted clawed badger paws, and a guest-list clipboard gripped in his left
paw. About 1.76 m tall.

    blender -b --factory-startup --python art/blender/bouncer.py -- \\
        --out frontend/public/models/characters/bouncer.glb \\
        [--previews docs/screenshots/blender/bouncer]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Euler, Matrix, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette from docs/design/STYLE.md — indie-dusk base tones (two-step toon ramp adds shade).
COLOURS = {
    "fur-white": "#EAE4D8",     # warm ivory badger facial blaze, cheeks & white ear rims
    "fur-black": "#1E1F26",     # bold European badger eye-mask stripes, paws & lower ears
    "fur-grey": "#74737E",      # grizzled silver-grey badger coat on crown, nape, forearms & tail
    "fur-dark": "#4B4B56",      # darker grizzled nape/wrist transition & cheek shadow accent
    "inner-ear": "#4A4652",     # muted slate-violet inner ear hollow
    "nose": "#18171E",          # dark leathery badger snout tip
    "eyes": "#F4EFE6",          # sclera (face.ts expression morph target)
    "pupils": "#18171E",        # dark focused ink pupils (face.ts)
    "eye-shine": "#FFE3A0",     # STYLE.md bulb: warm upper-left catchlight (face.ts)
    "eyelids": "#282934",       # heavy unimpressed drooping upper lids (face.ts)
    "brows": "#5A5C6E",         # furrowed sceptical brows catching upper-left light (face.ts)
    "mouth": "#18171E",         # stoic flat mouth line & subtle philtrum (face.ts)
    "claws": "#C9C2B6",         # blunt ivory badger claws
    "tee": "#26272E",           # STYLE.md Slot: tight fitted black security T-shirt
    "tee-collar": "#363844",    # STYLE.md Slot edge: rib-knit crew neckline, sleeve cuffs & hem
    "badge-gold": "#E3C58A",    # STYLE.md Sign gold: brass security plate, belt buckle & clip
    "badge-trim": "#C99A54",    # STYLE.md Lamp amber: badge emblem bar & buckle detail
    "jeans": "#2E3A52",         # STYLE.md Dusk blue: heavy dark work jeans
    "jeans-cuff": "#3E4C68",    # turned-up denim cuff & belt loops
    "belt": "#3A2820",          # thick dark mahogany leather belt
    "boots": "#1E1F26",         # rugged black combat boots
    "boot-trim": "#34363F",     # STYLE.md Divider: boot laces, eyelets & heel pull-tab
    "boot-sole": "#2E2C36",     # thick sculpted lug sole
    "earpiece": "#A9A6B2",      # STYLE.md Muted text: coiled security earpiece wire
    "board": "#6E4628",         # chamfered mahogany guest-list clipboard
    "paper": "#D9CDB4",         # STYLE.md Flyer paper: guest-list sheet
    "ink": "#2A1C1A",           # STYLE.md Ink: guest-list lines
}

HEIGHT = 1.76

BIPED = Biped(
    spine=(
        (0.0, 0.780, -0.010),   # heavy hips
        (0.0, 0.990, 0.004),    # broad waist
        (0.0, 1.250, 0.022),    # barrel bouncer chest
        (0.0, 1.430, 0.030),    # thick bull neck
        (0.0, 1.545, 0.040),    # badger head
        (0.0, HEIGHT, 0.032),   # crown / top of ears
    ),
    arm=(
        (0.245, 1.290, 0.012),  # broad muscular shoulder
        (0.305, 1.035, 0.018),  # muscular elbow (clean silhouette gap)
        (0.292, 0.790, 0.048),  # heavy wrist (clear of hip/jeans)
        (0.280, 0.695, 0.064),  # paw tips
    ),
    leg=(
        (0.118, 0.755, -0.005), # wide planted hip
        (0.124, 0.405, 0.016),  # sturdy knee
        (0.124, 0.110, -0.006), # ankle
        (0.124, 0.024, 0.125),  # combat boot toe
    ),
    back=(0.0, 1.240, -0.195),
    tail=((0.0, 0.765, -0.155), (0.0, 0.700, -0.235), (0.0, 0.630, -0.275)),
    hand=(0.286, 0.740, 0.058),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)

# Broad muscular barrel-chest T-shirt profile: (y, half_width, front_z, back_z)
TORSO_PROFILE = [
    (0.775, 0.198, 0.136, -0.140),  # ribbed tee hem lower lip over belt
    (0.805, 0.204, 0.142, -0.144),  # ribbed tee hem top
    (0.870, 0.202, 0.146, -0.142),  # trim athletic lower waist
    (0.960, 0.214, 0.158, -0.144),  # mid waist flaring into lats
    (1.060, 0.236, 0.174, -0.150),  # lower ribcage / broad lats
    (1.160, 0.262, 0.194, -0.156),  # full barrel chest / proud pecs
    (1.245, 0.274, 0.198, -0.156),  # broadest muscular chest & upper back
    (1.315, 0.258, 0.178, -0.142),  # deltoid & trapezius slope
    (1.365, 0.206, 0.148, -0.114),  # heavy bull-neck trapezius rise
    (1.400, 0.140, 0.120, -0.082),  # crew-neck rib collar base
    (1.420, 0.126, 0.112, -0.072),  # crew-neck collar rim
]

# Sculpted European badger skull profile relative to HEAD_ORIGIN: (dy, rx, front_dz, back_dz)
# Lower, sleeker wedge-shaped cranium (NOT a round panda ball!)
HEAD_ORIGIN = (0.0, 1.458, 0.036)
HEAD_PROFILE = [
    (0.000, 0.072, 0.074, -0.064),  # throat / underside of jaw
    (0.026, 0.112, 0.104, -0.092),  # strong lower jaw & cheek base
    (0.062, 0.138, 0.120, -0.114),  # broad angular badger cheeks
    (0.102, 0.142, 0.124, -0.124),  # widest cheekbones & eye socket level
    (0.142, 0.132, 0.114, -0.122),  # brow ridge & temples
    (0.180, 0.114, 0.094, -0.106),  # flatter badger forehead slope
    (0.212, 0.086, 0.068, -0.080),  # upper crown
    (0.234, 0.048, 0.038, -0.046),  # crown cap (y ≈ 1.692; ears reach 1.758)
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

    for idx, (pt, rad) in enumerate(zip(vecs, radii, strict=True)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == n_pts - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[idx + 1] - vecs[idx - 1]).normalized()

        if prev_n is None:
            ref = hint if abs(tang.dot(hint.normalized())) < 0.92 else Vector((1.0, 0.0, 0.0))
            nrm = ref - tang * ref.dot(tang)
            if nrm.length < 1e-6:
                nrm = tang.cross(Vector((0.0, 1.0, 0.0)))
            nrm.normalize()
        else:
            nrm = prev_n - tang * prev_n.dot(tang)
            if nrm.length < 1e-6:
                ref = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.85 else Vector((0.0, 1.0, 0.0))
                nrm = tang.cross(ref).normalized()
            else:
                nrm.normalize()
        prev_n = nrm
        binrm = tang.cross(nrm).normalized()
        r1, r2 = rad if isinstance(rad, tuple) else (rad, rad)
        rings.append(
            [
                tuple(
                    pt
                    + nrm * (r1 * math.cos(2 * math.pi * k / sides))
                    + binrm * (r2 * math.sin(2 * math.pi * k / sides))
                )
                for k in range(sides)
            ]
        )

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

    def xf(lx: float, ly: float, lz: float) -> Point:
        v = rot @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    bm = body.bm
    bot = bm.verts.new(blender(xf(0.0, -ry, 0.0)))
    top = bm.verts.new(blender(xf(0.0, ry, 0.0)))
    lat: list[list[bmesh.types.BMVert]] = []
    for ir in range(1, v_segs):
        phi = -0.5 * math.pi + math.pi * ir / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        lat.append(
            [
                bm.verts.new(
                    blender(
                        xf(
                            rx * cp * math.sin(2 * math.pi * k / u_segs),
                            ry * sp,
                            rz * cp * math.cos(2 * math.pi * k / u_segs),
                        )
                    )
                )
                for k in range(u_segs)
            ]
        )

    faces: list[bmesh.types.BMFace] = []
    for i in range(u_segs):
        j = (i + 1) % u_segs
        faces.append(bm.faces.new((bot, lat[0][i], lat[0][j])))
    for r0, r1 in zip(lat[:-1], lat[1:], strict=False):
        for i in range(u_segs):
            j = (i + 1) % u_segs
            faces.append(bm.faces.new((r0[i], r1[i], r1[j], r0[j])))
    for i in range(u_segs):
        j = (i + 1) % u_segs
        faces.append(bm.faces.new((lat[-1][i], top, lat[-1][j])))
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _sample_profile(profile: Sequence[tuple[float, float, float, float]], y: float) -> tuple[float, float, float]:
    if y <= profile[0][0]:
        return profile[0][1], profile[0][2], profile[0][3]
    if y >= profile[-1][0]:
        return profile[-1][1], profile[-1][2], profile[-1][3]
    for a, b in zip(profile, profile[1:], strict=False):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / max(1e-6, b[0] - a[0])
            return (
                a[1] + (b[1] - a[1]) * t,
                a[2] + (b[2] - a[2]) * t,
                a[3] + (b[3] - a[3]) * t,
            )
    return profile[-1][1], profile[-1][2], profile[-1][3]


def torso_surface_point(y: float, ang: float, lift: float = 0.0) -> Point:
    """Point on the bouncer's muscular torso at height `y`, azimuth `ang` (0 = +Z front, pi/2 = +X left)."""
    hw, fz, bz = _sample_profile(TORSO_PROFILE, y)
    s, c = math.sin(ang), math.cos(ang)
    # Muscular super-elliptical chest/back contour (subtle squared-off shoulders & proud pec plane)
    sq = 1.0 + 0.055 * (abs(s * c) ** 1.2)
    rx = (hw * sq + lift)
    z_depth = (fz if c >= 0 else -bz) * sq + lift
    return (rx * s, y, z_depth * c)


def head_surface_point(dy: float, ang: float, lift: float = 0.0) -> Point:
    """Point on the badger skull at relative height `dy`, azimuth `ang` (0 = +Z front)."""
    ox, oy, oz = HEAD_ORIGIN
    rx, fz, bz = _sample_profile(HEAD_PROFILE, dy)
    s, c = math.sin(ang), math.cos(ang)
    # Subtle angular cheekbone flare on front-sides, slightly flattened crown sides
    cheek = 1.0 + 0.05 * math.exp(-((dy - 0.088) / 0.045) ** 2) * (abs(s) ** 1.4)
    x = ox + (rx * cheek + lift) * s
    z_r = (fz if c >= 0 else -bz) + lift
    return (x, oy + dy, oz + z_r * c)


# ---------------------------------------------------------------------------
# Body builders
# ---------------------------------------------------------------------------


def build_torso(body: Body) -> None:
    """Broad-shouldered barrel-chested tight black security tee, thick bull-neck, chamfered brass
    security nameplate, heavy leather belt with loops & bevelled brass buckle, and tailored jeans
    pelvis with back pockets."""
    # 1. Main fitted security T-shirt loft (16-seg muscular profile; row 0 = hem rib, row 9 = crew collar)
    segs = 16
    rings = [
        [torso_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in TORSO_PROFILE
    ]
    add_loft(
        body,
        rings,
        "tee",
        TORSO_SKIN,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.772, 0.0),
        pole_end=(0.0, 1.422, 0.020),
        smooth=True,
        row_parts={-1: "tee-collar", 0: "tee-collar", 9: "tee-collar", 10: "tee-collar"},
        flat_rows={0, 9},
    )

    # 2. Rib-knit crew-neck collar ring wrapping cleanly around the neckline
    collar_skin = blend((1.34, "chest"), (1.42, "neck"), soft=0.03)
    c_segs = 14
    collar_pts: list[Point] = []
    for i in range(c_segs + 1):
        ang = 2 * math.pi * (i % c_segs) / c_segs
        p = torso_surface_point(1.412, ang, 0.004)
        collar_pts.append((p[0], p[1] - 0.010 * math.cos(ang), p[2]))
    add_curved_tube(
        body,
        collar_pts,
        [(0.014, 0.012)] * len(collar_pts),
        "tee-collar",
        collar_skin,
        sides=5,
        cap_start=False,
        cap_end=False,
        up_hint=(0.0, 1.0, 0.0),
    )

    # 3. Thick grizzled badger bull-neck emerging smoothly from collar into skull base
    neck_skin = blend((1.38, "chest"), (1.44, "neck"), (1.50, "head"), soft=0.035)
    neck_levels = [
        (1.385, 0.114, 0.098, 0.022),
        (1.425, 0.112, 0.098, 0.026),
        (1.465, 0.108, 0.096, 0.030),
        (1.505, 0.102, 0.092, 0.034),
    ]
    n_segs = 12
    neck_rings = [
        [
            (
                rx * math.sin(2 * math.pi * k / n_segs),
                y,
                zc + rz * math.cos(2 * math.pi * k / n_segs),
            )
            for k in range(n_segs)
        ]
        for y, rx, rz, zc in neck_levels
    ]
    add_loft(body, neck_rings, "fur-grey", neck_skin, cap_start=True, cap_end=True, smooth=True)

    # 4. Chamfered brass security nameplate bar hugging upper-left chest (+X)
    badge_o: list[list[Point]] = []
    badge_i: list[list[Point]] = []
    for y in (1.236, 1.244, 1.264, 1.272):
        ro, ri = [], []
        for deg in (18.0, 22.0, 34.0, 38.0):
            edge_t = 0.0055 if (y in (1.236, 1.272) or deg in (18.0, 38.0)) else 0.0105
            ro.append(torso_surface_point(y, math.radians(deg), edge_t))
            ri.append(torso_surface_point(y, math.radians(deg), -0.003))
        badge_o.append(ro)
        badge_i.append(ri)
    add_solid_sheet(body, badge_o, badge_i, "badge-gold", "chest", smooth=False)
    # Recessed amber emblem stripe across centre of security bar
    em_pts = [
        torso_surface_point(1.254, math.radians(deg), 0.0125)
        for deg in (22.0, 28.0, 34.0)
    ]
    add_curved_tube(body, em_pts, [(0.0030, 0.0020)] * 3, "badge-trim", "chest", sides=4)

    # 5. Heavy dark leather belt wrapping waist + 4 denim belt loops + sculpted bevelled brass buckle
    belt_skin = blend((0.72, "hips"), (0.83, "spine"), soft=0.045)
    b_segs = 16
    belt_levels = [
        (0.742, 0.007),
        (0.752, 0.011),
        (0.790, 0.011),
        (0.800, 0.007),
    ]
    belt_rings = [
        [torso_surface_point(0.775, 2 * math.pi * i / b_segs, lift) for i in range(b_segs)]
        for _, lift in belt_levels
    ]
    belt_rings = [
        [(p[0], y, p[2]) for p in ring]
        for (y, _), ring in zip(belt_levels, belt_rings, strict=True)
    ]
    add_loft(
        body,
        belt_rings,
        "belt",
        belt_skin,
        cap_start=True,
        cap_end=True,
        smooth=True,
        flat_rows={0, 2},
    )

    # 4 denim belt loops gripping the belt
    for deg in (-38.0, 38.0, -135.0, 135.0):
        a = math.radians(deg)
        p_bot = torso_surface_point(0.775, a, 0.0135)
        loop_pts = [
            (p_bot[0], 0.736, p_bot[2]),
            (p_bot[0], 0.771, p_bot[2] + 0.002 * math.cos(a)),
            (p_bot[0], 0.806, p_bot[2]),
        ]
        add_curved_tube(body, loop_pts, [(0.006, 0.009)] * 3, "jeans-cuff", belt_skin, sides=4)

    # Bevelled brass belt buckle frame + tongue at front centre
    bk_o: list[list[Point]] = []
    bk_i: list[list[Point]] = []
    for y in (0.742, 0.750, 0.792, 0.800):
        ro, ri = [], []
        for deg in (-11.0, -8.0, 8.0, 11.0):
            lift = 0.013 if (y in (0.742, 0.800) or deg in (-11.0, 11.0)) else 0.019
            p_out = torso_surface_point(0.775, math.radians(deg), lift)
            p_in = torso_surface_point(0.775, math.radians(deg), 0.005)
            ro.append((p_out[0], y, p_out[2]))
            ri.append((p_in[0], y, p_in[2]))
        bk_o.append(ro)
        bk_i.append(ri)
    add_solid_sheet(body, bk_o, bk_i, "badge-gold", "hips", smooth=False)
    # Recessed buckle inner bar
    bar_pts = [
        (p[0], 0.771, p[2])
        for p in (torso_surface_point(0.775, math.radians(d), 0.0205) for d in (-6.5, 0.0, 6.5))
    ]
    add_curved_tube(body, bar_pts, [(0.0035, 0.0035)] * 3, "badge-trim", "hips", sides=4)

    # 6. Tailored jeans pelvis smoothly bridging belt down into thighs (zero back shelf!)
    pelvis_levels = [
        (0.625, 0.168, 0.110, -0.114),
        (0.675, 0.194, 0.132, -0.138),
        (0.735, 0.202, 0.140, -0.144),
        (0.775, 0.200, 0.138, -0.142),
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
    add_loft(body, pelvis_rings, "jeans", "hips", cap_start=True, cap_end=True, smooth=True)

    # Subtle curved denim back pockets on hips
    for sx in (-1, 1):
        pk_o, pk_i = [], []
        for y in (0.660, 0.728):
            ro, ri = [], []
            for deg_off in (148.0, 160.0, 170.0):
                ang = math.radians(sx * deg_off)
                s, c = math.sin(ang), math.cos(ang)
                ro.append((0.198 * s, y, 0.145 * c))
                ri.append((0.190 * s, y, 0.135 * c))
            pk_o.append(ro)
            pk_i.append(ri)
        add_solid_sheet(body, pk_o, pk_i, "jeans-cuff", "hips", smooth=False)


def build_head(body: Body) -> None:
    """True angular European badger head: sleek lower cranium with white facial blaze & grizzled
    silver-grey nape, tapered wedge snout projecting cleanly forward, broad angular cheek ruffs,
    twin sweeping jet-black eye-mask bands hugging the skull surface, low-set white-rimmed cupped
    badger ears, expressive face.ts eyes/pupils/eye-shine/eyelids/brows/mouth, and a genuinely
    coiled security earpiece tucked behind his right ear."""
    ox, oy, oz = HEAD_ORIGIN

    # 1. Main sculpted badger skull loft (14-seg angular profile; white front/blaze, silver-grey nape!)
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
        pole_end=(ox, oy + 0.242, oz - 0.008),
        smooth=True,
    )
    # Colour back-of-head & rear temples grizzled silver-grey seamlessly right on the skull mesh!
    grey_slot = _ensure_slot(body, "fur-grey")
    for f in skull_faces:
        c = gltf(f.calc_center_median())
        if c.z < oz - 0.015:
            f.material_index = grey_slot

    # 2. Tapered European badger wedge snout projecting cleanly forward (+Z)
    # Longer, flatter top bridge, crisp tapered sides, subtle upper lip fullness
    snout_stations = [
        # (z_abs, y_center, half_w, top_h, bot_h)
        (oz + 0.088, oy + 0.072, 0.078, 0.056, 0.044),  # root blending inside cheeks
        (oz + 0.132, oy + 0.068, 0.068, 0.048, 0.038),  # mid-bridge
        (oz + 0.174, oy + 0.064, 0.054, 0.039, 0.030),  # tapering nose bridge
        (oz + 0.204, oy + 0.061, 0.038, 0.028, 0.022),  # front muzzle pad
    ]
    sn_segs = 10
    snout_rings: list[list[Point]] = []
    for z, yc, hw, th, bh in snout_stations:
        ring = []
        for i in range(sn_segs):
            ang = 2 * math.pi * i / sn_segs  # 0 = top (+Y), pi/2 = +X
            s, c = math.sin(ang), math.cos(ang)
            yh = th if c >= 0 else bh
            # Flatten top bridge slightly for crisp badger snout plane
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
        pole_end=(ox, oy + 0.062, oz + 0.214),
        smooth=True,
    )

    # 3. Sculpted lower jaw & dark-trimmed badger chin (cleanly tucked under muzzle, NOT a floating blob)
    jaw_stations = [
        (oz + 0.075, oy + 0.024, 0.068, 0.024),
        (oz + 0.125, oy + 0.026, 0.056, 0.022),
        (oz + 0.168, oy + 0.029, 0.040, 0.017),
        (oz + 0.190, oy + 0.032, 0.024, 0.012),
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
        pole_end=(ox, oy + 0.033, oz + 0.197),
        smooth=True,
    )

    # 4. Prominent broad sculpted badger nose pad at tip of snout
    nose_stations = [
        (oz + 0.196, oy + 0.086, oy + 0.056, 0.032),
        (oz + 0.216, oy + 0.085, oy + 0.058, 0.030),
        (oz + 0.226, oy + 0.081, oy + 0.062, 0.020),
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
        pole_end=(0.0, oy + 0.072, oz + 0.232),
        smooth=True,
    )

    # 5. Swept angular white badger cheek ruffs (signature badger side silhouette!)
    for sx in SIDES.values():
        ruff_pts = [
            (sx * 0.082, oy + 0.056, oz + 0.094),
            (sx * 0.122, oy + 0.052, oz + 0.044),
            (sx * 0.134, oy + 0.048, oz - 0.004),
            (sx * 0.116, oy + 0.052, oz - 0.048),
        ]
        add_curved_tube(
            body,
            ruff_pts,
            [(0.024, 0.020), (0.029, 0.022), (0.022, 0.016), (0.010, 0.008)],
            "fur-white",
            "head",
            sides=6,
            up_hint=(0.0, 1.0, 0.0),
            pole_end_extend=0.010,
        )

    # 6. Iconic twin jet-black European badger eye-mask bands sweeping smoothly from snout sides,
    #    widening across the eyes & temples, and sweeping back past the ears into the nape!
    for sx in SIDES.values():
        # Build a sleek curved band hugging the snout & skull surface tightly (zero zig-zag, zero bulge!)
        band_o: list[list[Point]] = []
        band_i: list[list[Point]] = []
        stations = [
            # (centre_pt, half_h, normal_dir, lift_scale)
            ((sx * 0.042, oy + 0.084, oz + 0.184), 0.013, (sx * 0.55, 0.35, 0.75), 0.7),
            ((sx * 0.058, oy + 0.104, oz + 0.140), 0.027, (sx * 0.50, 0.20, 0.84), 0.8),
            ((sx * 0.084, oy + 0.122, oz + 0.098), 0.036, (sx * 0.68, 0.15, 0.72), 1.0),
            ((sx * 0.114, oy + 0.146, oz + 0.054), 0.038, (sx * 0.85, 0.20, 0.48), 1.0),
            ((sx * 0.118, oy + 0.172, oz + 0.002), 0.034, (sx * 0.90, 0.35, 0.05), 0.9),
            ((sx * 0.094, oy + 0.174, oz - 0.052), 0.026, (sx * 0.72, 0.42, -0.55), 0.6),
            ((sx * 0.058, oy + 0.154, oz - 0.090), 0.016, (sx * 0.45, 0.30, -0.84), 0.0),
        ]
        v_steps = (-1.0, -0.45, 0.45, 1.0)
        for (px, py, pz), hh, (nx, ny, nz), lsc in stations:
            n_vec = Vector((nx, ny, nz)).normalized()
            up_b = Vector((-sx * 0.18, 0.98, 0.0)).normalized()
            up_b = (up_b - n_vec * up_b.dot(n_vec)).normalized()
            ro, ri = [], []
            for v in v_steps:
                edge_lift = (0.0025 if abs(v) > 0.9 else 0.0065) * lsc
                base_p = Vector((px, py, pz)) + up_b * (v * hh)
                ro.append(tuple(base_p + n_vec * edge_lift))
                ri.append(tuple(base_p - n_vec * 0.016))
            band_o.append(ro)
            band_i.append(ri)
        add_solid_sheet(body, band_o, band_i, "fur-black", "head", smooth=True)

    # 7. Low-set rounded-triangular European badger ears: black base, crisp snowy-white upper rim,
    #    and cupped slate-violet inner hollow! Top reaches y = 1.758 m (matching HEIGHT = 1.76 m).
    for sx in SIDES.values():
        yaw = math.radians(-18.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        ear_stations = [
            # (y, cx, cz, hw, dz, cup)
            (1.648, 0.100, 0.012, 0.036, 0.022, 0.004),
            (1.682, 0.114, 0.010, 0.041, 0.022, 0.006),
            (1.716, 0.122, 0.008, 0.036, 0.018, 0.005),
            (1.742, 0.124, 0.008, 0.023, 0.013, 0.003),
            (1.756, 0.122, 0.008, 0.010, 0.008, 0.001),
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
            "head",
            cap_start=True,
            cap_end=True,
            pole_end=(sx * 0.120, 1.760, 0.008),
            smooth=True,
            row_parts={2: "fur-white", 3: "fur-white", 4: "fur-white"},
        )
        # Cupped dark slate inner ear hollow facing slightly forward/outward
        add_ellipsoid(
            body,
            (sx * 0.115, 1.700, 0.022),
            (0.022, 0.026, 0.008),
            "inner-ear",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-6.0, sx * 18.0, -sx * 12.0),
        )

    # 8. Expressive sceptical bouncer face — full `face.ts` material set:
    #    `eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`!
    #    Positioned clearly proud of the black eye-mask so eyes & expressions read at 256 px!
    for sx in SIDES.values():
        ex, ey, ez = sx * 0.062, oy + 0.118, oz + 0.138
        yaw = sx * 24.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        # Sclera sitting cleanly proud on the black eye-mask
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0245, 0.0220, 0.0155),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(-4.0, yaw, 0.0),
        )
        # Focused sceptical dark pupil
        p_c = eye_c + tx_vec * (-sx * 0.002) + up_vec * (-0.001) + fwd_vec * 0.0132
        add_ellipsoid(
            body,
            tuple(p_c),
            (0.0125, 0.0130, 0.0050),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(-4.0, yaw, 0.0),
        )
        # Warm upper-left catchlight
        c_c = p_c + tx_vec * (-0.0046) + up_vec * 0.0046 + fwd_vec * 0.0036
        add_ellipsoid(
            body,
            tuple(c_c),
            (0.0042, 0.0042, 0.0024),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(-4.0, yaw, 0.0),
        )

        # Heavy sculpted drooping upper eyelid hooding top ~30% of eye (classic unimpressed stare!)
        lid_o: list[list[Point]] = []
        lid_i: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                slant = -0.0040 * (u * sx)
                edge_y = 0.0095 - 0.0040 * (u * u) + slant
                top_y = 0.0245 - 0.0050 * (u * u) + slant * 0.5
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0265 * (1.0 - 0.10 * row_t)
                dome_r2 = (lx / 0.028) ** 2 + (ly / 0.026) ** 2
                lz_surf = 0.0165 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.0038)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.0028)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Furrowed sculpted brow bar angled slightly down toward bridge of nose
        brow_pts = [
            tuple(eye_c + tx_vec * (-sx * 0.026) + up_vec * 0.026 + fwd_vec * 0.017),
            tuple(eye_c + tx_vec * (sx * 0.000) + up_vec * 0.031 + fwd_vec * 0.018),
            tuple(eye_c + tx_vec * (sx * 0.028) + up_vec * 0.028 + fwd_vec * 0.014),
        ]
        add_curved_tube(
            body,
            brow_pts,
            [(0.0045, 0.0058), (0.0052, 0.0064), (0.0040, 0.0050)],
            "brows",
            "head",
            sides=5,
        )

    # Stoic deadpan/slight-frown mouth tucked under snout + subtle philtrum (for face.ts smileOf!)
    mouth_pts = [
        (-0.032, oy + 0.040, oz + 0.194),
        (-0.016, oy + 0.043, oz + 0.203),
        (0.000, oy + 0.044, oz + 0.206),
        (0.016, oy + 0.043, oz + 0.203),
        (0.032, oy + 0.040, oz + 0.194),
    ]
    add_curved_tube(body, mouth_pts, [0.0024, 0.0032, 0.0034, 0.0032, 0.0024], "mouth", "head", sides=4)
    # Short subtle philtrum line up to nose so face.ts `smileOf` cleanly isolates the mouth center
    add_curved_tube(
        body,
        [(0.0, oy + 0.058, oz + 0.208), (0.0, oy + 0.045, oz + 0.206)],
        [0.0018, 0.0020],
        "mouth",
        "head",
        sides=3,
    )

    # 9. Coiled security earpiece tucked cleanly into his RIGHT ear (-X), spiralling neatly down
    #    the side of his bull-neck and tucking into the crew-neck collar (zero neck clipping!)
    earbud_p = (-0.116, 1.678, 0.024)
    add_ellipsoid(body, earbud_p, (0.010, 0.012, 0.010), "earpiece", "head", u_segs=7, v_segs=4)
    coil_skin = blend((1.40, "chest"), (1.46, "neck"), (1.53, "head"), soft=0.04)
    coil_pts: list[Point] = [
        (-0.122, 1.672, 0.022),
        (-0.138, 1.648, 0.016),
    ]
    # Tight security corkscrew coil hugging outside the right side of the neck (x ≈ -0.132..-0.144)
    n_coil = 18
    for i in range(n_coil):
        t = i / (n_coil - 1)
        y = 1.638 - t * 0.212
        # Gentle curve from behind cheek down to collar rim
        cx = -0.140 + 0.016 * t
        cz = 0.008 - 0.012 * math.sin(math.pi * t) + 0.012 * t
        phase = t * 5.0 * 2.0 * math.pi
        r_coil = 0.0065 * math.sin(math.pi * min(1.0, max(0.05, t)))
        coil_pts.append((cx + r_coil * math.cos(phase), y, cz + r_coil * math.sin(phase)))
    coil_pts.append((-0.118, 1.410, 0.018))
    add_curved_tube(body, coil_pts, [0.0036] * len(coil_pts), "earpiece", coil_skin, sides=4)


def build_arms_and_legs(body: Body) -> None:
    """Seamless muscular arms in fitted short tee sleeves -> grizzled forearms -> sculpted clawed
    badger paws (left paw gripping chamfered guest-list clipboard), tailored multi-station denim
    trouser legs with rolled cuffs, rugged laced combat boots with heel-arch lug soles, and a
    natural drooping shaggy badger tail."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        hip, kn, an, _toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        u_bone, f_bone, h_bone = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # 1. Seamless muscular arm from shoulder root inside chest -> short tee sleeve -> cuff ->
        #    grizzled muscular forearm -> dark wrist (ZERO wrist gap!)
        arm_skin = blend(
            (0.0, h_bone),
            (wr.y - 0.01, f_bone),
            (el.y, u_bone),
            (sh.y + 0.015, "chest"),
            soft=0.055,
        )
        s_root = sh + Vector((-0.068 * sx, 0.014, 0.0))
        s_mid = sh + Vector((-0.016 * sx, 0.006, 0.0))
        s_cap = sh + Vector((0.022 * sx, -0.022, 0.002))
        bicep_mid = sh.lerp(el, 0.44) + Vector((0.008 * sx, 0.0, 0.002))
        cuff_top = sh.lerp(el, 0.56) + Vector((0.006 * sx, 0.0, 0.002))
        cuff_bot = sh.lerp(el, 0.65) + Vector((0.004 * sx, 0.0, 0.002))
        elbow_p = el + Vector((0.002 * sx, 0.0, 0.0))
        fore_mid = el.lerp(wr, 0.45) + Vector((0.0, 0.0, 0.004))
        wrist_hi = el.lerp(wr, 0.85)
        wrist_lo = wr + Vector((0.0, -0.012, 0.002))

        arm_spine = [s_root, s_mid, s_cap, bicep_mid, cuff_top, cuff_bot, elbow_p, fore_mid, wrist_hi, wrist_lo]
        arm_radii = [
            (0.084, 0.090),
            (0.088, 0.094),
            (0.085, 0.088),
            (0.081, 0.084),
            (0.080, 0.082),
            (0.070, 0.072),
            (0.067, 0.069),
            (0.064, 0.066),
            (0.051, 0.053),
            (0.044, 0.046),
        ]
        add_curved_tube(
            body,
            [tuple(p) for p in arm_spine],
            arm_radii,
            "tee",
            arm_skin,
            sides=10,
            up_hint=(0.0, 0.0, 1.0),
            row_parts={
                3: "tee-collar",
                4: "tee-collar",
                5: "fur-grey",
                6: "fur-grey",
                7: "fur-grey",
                8: "fur-black",
                9: "fur-black",
            },
        )

        # 2. Sculpted muscular badger paw: broad palm + curled mitten fingers + articulated thumb + blunt claws
        hand_skin = blend((0.0, h_bone), (wr.y - 0.006, f_bone), soft=0.020)
        palm_p = wr.lerp(tip, 0.46) + Vector((-0.004 * sx, 0.0, 0.004))
        knuckle_p = wr.lerp(tip, 0.78) + Vector((-0.008 * sx, 0.0, 0.008))
        finger_tip = tip + Vector((-0.016 * sx, 0.008, 0.012))

        add_curved_tube(
            body,
            [tuple(wrist_lo), tuple(palm_p), tuple(knuckle_p), tuple(finger_tip)],
            [(0.040, 0.036), (0.046, 0.034), (0.042, 0.028), (0.028, 0.018)],
            "fur-black",
            hand_skin,
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.010,
        )
        # Articulated badger thumb on inner-front side
        th_root = palm_p + Vector((-0.024 * sx, 0.014, 0.020))
        th_mid = palm_p + Vector((-0.038 * sx, -0.006, 0.034))
        th_tip = palm_p + Vector((-0.036 * sx, -0.026, 0.038))
        add_curved_tube(
            body,
            [tuple(th_root), tuple(th_mid), tuple(th_tip)],
            [0.018, 0.016, 0.011],
            "fur-black",
            hand_skin,
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.006,
        )
        # Short blunt ivory badger claws peeking at paw tip + thumb tip
        for dz_c in (-0.016, 0.0, 0.016):
            c_base = finger_tip + Vector((-0.004 * sx, -0.002, dz_c))
            c_tip = c_base + Vector((-0.006 * sx, -0.016, 0.004))
            add_curved_tube(body, [tuple(c_base), tuple(c_tip)], [0.0055, 0.0022], "claws", h_bone, sides=4)
        add_curved_tube(
            body,
            [tuple(th_tip), tuple(th_tip + Vector((-0.002 * sx, -0.012, 0.005)))],
            [0.0055, 0.0022],
            "claws",
            h_bone,
            sides=4,
        )

        # 3. Left paw (`hand_l`) carries the chamfered mahogany guest-list clipboard!
        #    Angled gracefully (~24 deg yaw) so it reads clearly from front, 3/4, and side,
        #    completely clear of hip & jeans in idle, talk, walk, and sit!
        if side == "l":
            cb_origin = palm_p + Vector((0.020, -0.010, 0.088))
            cb_rot = Euler((math.radians(-8.0), math.radians(-24.0), math.radians(6.0)), "XYZ").to_matrix()

            def cb_pt(lx: float, ly: float, lz: float) -> Point:
                v = cb_origin + cb_rot @ Vector((lx, ly, lz))
                return (v.x, v.y, v.z)

            # Chamfered mahogany board (bevelled rim, NOT a raw box!)
            hw, hh, ht = 0.095, 0.128, 0.010
            bev = 0.012
            # Local board faces along +X (outward) and -X (toward palm); wait: let's orient board
            # with face normal along local +X so it faces outward-front at -24 deg yaw!
            # Actually let's use local Z = board thickness, X = board width (0.19 m), Y = board height (0.256 m),
            # rotated ~62 deg about Y so the front of the clipboard faces outward-and-forward (+X/+Z)!
            cb_rot = Euler((math.radians(-6.0), math.radians(56.0), math.radians(4.0)), "XYZ").to_matrix()

            def cb(lx: float, ly: float, lz: float) -> Point:
                v = cb_origin + cb_rot @ Vector((lx, ly, lz))
                return (v.x, v.y, v.z)

            def add_chamfered_slab(
                w: float, h: float, z0: float, z1: float, mat: str, y_off: float = 0.0
            ) -> None:
                c = min(0.010, w * 0.15, h * 0.15)
                ring_xy = [
                    (w - c, h), (w, h - c), (w, -h + c), (w - c, -h),
                    (-w + c, -h), (-w, -h + c), (-w, h - c), (-w + c, h),
                ]
                r_back = [cb(x, y + y_off, z0) for x, y in ring_xy]
                r_mid_b = [cb(x * 1.02, y * 1.02 + y_off, z0 + (z1 - z0) * 0.22) for x, y in ring_xy]
                r_mid_f = [cb(x * 1.02, y * 1.02 + y_off, z0 + (z1 - z0) * 0.78) for x, y in ring_xy]
                r_front = [cb(x, y + y_off, z1) for x, y in ring_xy]
                add_loft(
                    body,
                    [r_back, r_mid_b, r_mid_f, r_front],
                    mat,
                    h_bone,
                    cap_start=True,
                    cap_end=True,
                    smooth=False,
                )

            add_chamfered_slab(hw, hh, -ht, ht, "board")
            # Cream guest-list sheet resting on front face of board
            add_chamfered_slab(hw - 0.016, hh - 0.020, ht - 0.001, ht + 0.005, "paper")
            # Curved brass spring clip at TOP centre of clipboard
            add_chamfered_slab(0.036, 0.015, ht + 0.003, ht + 0.014, "badge-gold", y_off=hh - 0.018)
            add_curved_tube(
                body,
                [cb(-0.022, hh - 0.002, ht + 0.008), cb(0.0, hh + 0.010, ht + 0.012), cb(0.022, hh - 0.002, ht + 0.008)],
                [0.0045, 0.0055, 0.0045],
                "badge-trim",
                h_bone,
                sides=4,
            )
            # Crisp ink guest-list lines (varied lengths like real names!)
            for ly, x_left, x_right in (
                (0.068, -0.056, 0.048),
                (0.036, -0.056, 0.030),
                (0.004, -0.056, 0.054),
                (-0.028, -0.056, 0.022),
                (-0.060, -0.056, 0.042),
            ):
                add_curved_tube(
                    body,
                    [cb(x_left, ly, ht + 0.007), cb(x_right, ly, ht + 0.007)],
                    [(0.0042, 0.0022), (0.0042, 0.0022)],
                    "ink",
                    h_bone,
                    sides=4,
                )

        # 4. Tailored multi-station denim trouser legs (8 rings -> smooth walk/sit bends, zero streaks!)
        leg_skin = blend(
            (0.0, shin_b),
            (kn.y, thigh_b),
            (hip.y - 0.01, "hips"),
            soft=0.060,
        )
        lx = hip.x
        jean_stations = [
            # (y, zc, rx, rz)
            (0.760, -0.005, 0.098, 0.102),  # hip root blending into pelvis
            (0.640, 0.000, 0.094, 0.098),   # upper thigh
            (0.515, 0.008, 0.088, 0.092),   # mid thigh
            (0.405, 0.016, 0.082, 0.086),   # knee
            (0.285, 0.006, 0.079, 0.083),   # muscular calf
            (0.185, -0.002, 0.075, 0.079),  # top of turned-up denim cuff
            (0.160, -0.004, 0.080, 0.084),  # rolled denim cuff lip over combat boot
            (0.138, -0.005, 0.070, 0.074),  # tucked cleanly into boot shaft
        ]
        j_segs = 10
        jean_rings = [
            [
                (
                    lx + rx * math.sin(2 * math.pi * i / j_segs),
                    y,
                    zc + rz * math.cos(2 * math.pi * i / j_segs),
                )
                for i in range(j_segs)
            ]
            for y, zc, rx, rz in jean_stations
        ]
        add_loft(
            body,
            jean_rings,
            "jeans",
            leg_skin,
            cap_start=True,
            cap_end=True,
            smooth=True,
            row_parts={5: "jeans-cuff", 6: "jeans-cuff"},
            flat_rows={5, 6},
        )

        # 5. Sculpted rugged laced combat boots grounded strictly at y = 0.000!
        ankle_skin = blend((0.0, foot_b), (0.112, shin_b), soft=0.028)
        bz = an.z

        # Boot ankle shaft
        shaft_stations = [
            (0.172, bz - 0.002, 0.068, 0.072),
            (0.142, bz + 0.000, 0.069, 0.074),
            (0.108, bz + 0.006, 0.070, 0.079),
            (0.082, bz + 0.012, 0.071, 0.084),
        ]
        s_segs = 10
        shaft_rings = [
            [
                (
                    lx + rx * math.sin(2 * math.pi * i / s_segs),
                    y,
                    zc + rz * math.cos(2 * math.pi * i / s_segs),
                )
                for i in range(s_segs)
            ]
            for y, zc, rx, rz in shaft_stations
        ]
        add_loft(body, shaft_rings, "boots", ankle_skin, cap_start=True, cap_end=True, smooth=True)

        # Back heel pull-tab loop
        add_curved_tube(
            body,
            [(lx, 0.184, bz - 0.070), (lx, 0.150, bz - 0.075), (lx, 0.118, bz - 0.072)],
            [(0.006, 0.015), (0.007, 0.016), (0.006, 0.015)],
            "boot-trim",
            ankle_skin,
            sides=4,
            up_hint=(0.0, 0.0, -1.0),
        )

        # Sculpted combat boot upper (toe-box, sloped instep, heel counter — zero boxes!)
        boot_stations = [
            # (y, half_w, front_z, back_z)
            (0.028, 0.068, bz + 0.174, bz - 0.074),
            (0.048, 0.070, bz + 0.172, bz - 0.076),
            (0.072, 0.066, bz + 0.146, bz - 0.072),
            (0.096, 0.062, bz + 0.096, bz - 0.066),
            (0.116, 0.056, bz + 0.064, bz - 0.056),
        ]
        sh_segs = 12
        boot_rings = []
        for y, w, fz, bkz in boot_stations:
            cz = 0.5 * (fz + bkz)
            rz = 0.5 * (fz - bkz)
            ring = []
            for i in range(sh_segs):
                ang = 2 * math.pi * i / sh_segs
                s, c = math.sin(ang), math.cos(ang)
                w_mod = w * (0.94 + 0.08 * c)
                ring.append((lx + w_mod * s, y, cz + rz * c))
            boot_rings.append(ring)
        add_loft(body, boot_rings, "boots", foot_b, cap_start=True, cap_end=True, smooth=True)

        # Thick bevelled lug sole strictly grounded at y = 0.000, with subtle heel/arch profile!
        sole_stations = [
            (0.000, 0.072, bz + 0.180, bz - 0.079),
            (0.015, 0.074, bz + 0.182, bz - 0.081),
            (0.030, 0.071, bz + 0.178, bz - 0.077),
        ]
        sole_rings = []
        for y, w, fz, bkz in sole_stations:
            cz = 0.5 * (fz + bkz)
            rz = 0.5 * (fz - bkz)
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
            pole_start=(lx, 0.000, bz + 0.050),
            pole_end=(lx, 0.030, bz + 0.050),
            smooth=True,
            flat_rows={0, 1},
        )

        # 4 heavy boot lace bars across shaft & instep + reinforced toe-cap welt ridge
        for ly, lz, hw, l_skin in (
            (0.152, bz + 0.073, 0.030, ankle_skin),
            (0.128, bz + 0.076, 0.031, ankle_skin),
            (0.104, bz + 0.088, 0.032, ankle_skin),
            (0.082, bz + 0.118, 0.033, foot_b),
        ):
            add_curved_tube(
                body,
                [(lx - hw, ly, lz - 0.008), (lx, ly + 0.004, lz + 0.004), (lx + hw, ly, lz - 0.008)],
                [0.0042, 0.0048, 0.0042],
                "boot-trim",
                l_skin,
                sides=4,
            )
        toe_welt = [
            (lx - 0.064, 0.044, bz + 0.116),
            (lx - 0.034, 0.066, bz + 0.136),
            (lx, 0.072, bz + 0.143),
            (lx + 0.034, 0.066, bz + 0.136),
            (lx + 0.064, 0.044, bz + 0.116),
        ]
        add_curved_tube(body, toe_welt, [0.0035] * len(toe_welt), "boot-trim", foot_b, sides=4)

    # 6. Natural drooping shaggy grizzled badger tail behind hips (NOT a horizontal pipe!)
    t0, t1, t2 = (Vector(p) for p in BIPED.tail)
    tail_pts = [
        tuple(t0 + Vector((0.0, 0.015, 0.030))),
        tuple(t0),
        tuple(t0.lerp(t1, 0.5) + Vector((0.0, 0.004, -0.005))),
        tuple(t1),
        tuple(t1.lerp(t2, 0.55)),
        tuple(t2),
    ]
    tail_skin = blend(
        (BIPED.tail[2][2], "tail_2"),
        (BIPED.tail[1][2], "tail_1"),
        (BIPED.tail[0][2], "hips"),
        axis=2,
        soft=0.050,
    )
    add_curved_tube(
        body,
        tail_pts,
        [(0.044, 0.038), (0.052, 0.044), (0.056, 0.046), (0.048, 0.038), (0.034, 0.028), (0.016, 0.014)],
        "fur-grey",
        tail_skin,
        sides=8,
        up_hint=(0.0, 1.0, 0.0),
        row_parts={4: "fur-white", 5: "fur-white"},
        pole_end_extend=0.016,
    )


def build_body(body: Body) -> None:
    build_torso(body)
    build_head(body)
    build_arms_and_legs(body)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("bouncer", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("bouncer-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.72, knee=0.75, waddle=4.0, head=(-4.0, 0.0, 0.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="opening",
            clips=("idle", "talk", "walk", "sit"),
        )


if __name__ == "__main__":
    main()
