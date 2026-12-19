"""Colonel Tom Pike, imposing, slick northern-pike record-label mogul who owns Pike Sound
Studios: a distinguished river-olive freshwater pike (~1.72 m) with a broad flattened duck-billed
snout, sculpted gill plates (`operculum`), sleek dorsal nape crest, sharp predatory golden eyes,
hinged toothy pike jaw (`jaw` + `face_mouth_open`), webbed bronze-amber pectoral-fin hands with
sculpted fin rays, and a forked pike tail peeking from his coat vent. Dressed in his spotless
warm-white / cream-ivory double-breasted Southern-colonel suit with wide peaked lapels, six brass
buttons, a tailored stone-ivory waistcoat crossed by a draped gold pocket-watch chain and fob, a
dark charcoal silk string/bolo tie with gold clasp, crimson silk pocket square, starched cuffs
with gold cufflinks, crisp creased cuffed trousers, polished two-tone dark spectator brogues, and
a rakishly tilted wide-brim cream Panama hat with a charcoal grosgrain ribbon band.

    blender -b --factory-startup --python art/blender/colonel.py -- \\
        --out frontend/public/models/characters/colonel.glb \\
        [--previews docs/screenshots/blender/colonel]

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

# Indie-dusk palette strictly harmonized with docs/design/STYLE.md (no blinding pure white).
COLOURS = {
    "pike-scale": "#456249",    # distinguished freshwater northern pike river-olive scales
    "pike-dark": "#2F4A36",     # STYLE.md Stem: gill-slit shadow, nostrils & dorsal crest shading
    "pike-spot": "#9EA874",     # flush river-gold mottled pike cheek & flank dashes
    "pike-jaw": "#DDD2BC",      # warm parchment-cream lower pike jaw & chin
    "pike-fin": "#7C5336",      # weathered bronze-amber spotted pike fins & tail
    "pike-fin-dark": "#5A332D", # STYLE.md Brick shade: sculpted fin rays & mottling
    "teeth": "#F2ECE0",         # crisp ivory sharp pike teeth
    "suit": "#E8E4DC",          # STYLE.md UI text: spotless warm-white / cream-ivory colonel suit
    "suit-lapel": "#DDD7C9",    # subtle warm satin-ivory peaked lapels so lapel silhouette pops
    "suit-shade": "#C8C1B2",    # warm stone-ivory waistcoat, welt trim, cuffs & vent depth
    "shirt": "#F3EFE7",         # crisp starched off-white dress shirt collar & cuffs
    "tie": "#26272E",           # STYLE.md Slot: dark charcoal silk Southern string/bolo tie
    "gold": "#E3C58A",          # STYLE.md Sign gold: brass buttons, pocket-watch chain & tie clasp
    "amber": "#C99A54",         # STYLE.md Lamp amber: watch fob accent & cufflink bezel
    "pocket-sq": "#C8483B",     # STYLE.md Poster red: folded crimson silk pocket square
    "hat": "#E5DEC9",           # warm woven cream-ivory Panama hat crown & brim
    "hat-under": "#C8BFAE",     # shadowed underside of wide Panama hat brim
    "hat-band": "#26272E",      # STYLE.md Slot: charcoal grosgrain hat ribbon band
    "shoe-dark": "#26272E",     # STYLE.md Slot: polished dark leather brogue wingtip & heel
    "shoe-white": "#DFD9CE",    # cream-ivory two-tone spectator brogue quarter panels
    "sole": "#1C1D22",          # STYLE.md UI ground: dress shoe welt & stacked heel
    "eyes": "#E8B566",          # STYLE.md Window glow: sharp predatory golden-amber pike eyes
    "pupils": "#141218",        # STYLE.md Cast shadow: calculating dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#2F4A36",       # STYLE.md Stem: heavy sly calculating pike eyelids
    "brows": "#2A1C1A",         # STYLE.md Ink: sharp angled mogul brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: wide sly pike grin seam
    "mouth-inside": "#181216",  # deep dark oral cavity inside open talking jaw
}

#: Metres, to the top of the Panama hat crown; registry `height` for character/colonel.
HEIGHT = 1.72

#: Forked pike tail peeking cleanly from his coat's rear vent.
TAIL = [
    (0.0, 0.725, -0.132),
    (0.0, 0.665, -0.246),
    (0.0, 0.605, -0.358),
]

#: Hinged lower-jaw pivot tucked inside the cheek near the snout base.
JAW_HINGE: Point = (0.0, 1.366, 0.106)
#: Centre of `face_mouth_open`, scaled 1.6x while talking as jaw swings +0.35 rad about local +X.
MOUTH_OPEN_CENTER: Point = (0.0, 1.360, 0.174)

BIPED = Biped(
    spine=(
        (0.0, 0.770, -0.004),  # hips
        (0.0, 0.945, 0.002),   # spine
        (0.0, 1.125, 0.008),   # chest
        (0.0, 1.285, 0.014),   # neck
        (0.0, 1.370, 0.018),   # head
        (0.0, HEIGHT, 0.006),  # crown (Panama hat peak)
    ),
    arm=(
        (0.200, 1.186, -0.002),  # broad tailored Southern-colonel shoulder
        (0.260, 0.968, -0.008),  # elbow
        (0.258, 0.776, 0.036),   # crisp white shirt cuff wrist
        (0.248, 0.654, 0.066),   # webbed pectoral fin fingertip
    ),
    leg=(
        (0.086, 0.770, -0.004),  # hip
        (0.088, 0.440, 0.014),   # knee
        (0.090, 0.095, -0.006),  # ankle
        (0.090, 0.022, 0.154),   # spectator brogue wingtip toe
    ),
    back=(0.0, 1.080, -0.155),
    tail=tuple(TAIL),
    hand=(0.238, 0.708, 0.046),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


# ---------------------------------------------------------------------------
# Skinning & sculpting helpers
# ---------------------------------------------------------------------------


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def jacket_skin(p: Vector) -> dict[str, float]:
    """Double-breasted suit jacket skinning: upper torso follows spine/chest, while lower skirt
    below hip level drapes cleanly over both thighs during `sit` and `walk` with zero clipping."""
    if p.y >= 0.815:
        return TORSO_SKIN(p)
    front = smoothstep(-0.04, 0.06, p.z)
    leg_t = smoothstep(0.815, 0.665, p.y) * (0.20 + 0.74 * front)
    side_l = smoothstep(-0.085, 0.085, p.x)
    side_r = 1.0 - side_l
    w: dict[str, float] = {"hips": max(0.05, 1.0 - leg_t)}
    if side_l > 1e-4:
        w["thigh_l"] = leg_t * side_l
    if side_r > 1e-4:
        w["thigh_r"] = leg_t * side_r
    return w


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    """Pins a small rigid detail (button, fob, clasp, pocket flap) to a single bone-weight set."""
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
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    row_parts: dict[int, str] | None = None,
    cap_start_part: str | None = None,
    cap_end_part: str | None = None,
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
        spart = cap_start_part or (row_parts.get(-1, part) if row_parts else part)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
            except ValueError:
                continue
            faces.append(f)
            if spart != part:
                overrides.append((f, spart))

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        epart = cap_end_part or (row_parts.get(len(rings) - 1, part) if row_parts else part)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
            except ValueError:
                continue
            faces.append(f)
            if epart != part:
                overrides.append((f, epart))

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
) -> list[bmesh.types.BMFace]:
    """Watertight solid shell between outer and inner (rows x cols) grids (e.g., wide hat brim)."""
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

    if not close_u:
        for r in range(rows - 1):
            fl = bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]))
            fr = bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1]))
            rim_faces.extend((fl, fr))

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
    v_segs: int = 5,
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


def add_blade(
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
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_end=pole_end,
        smooth=smooth,
    )


# ---------------------------------------------------------------------------
# Character build
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    colonel_suit_torso(body)
    pike_head_and_snout(body)
    panama_colonel_hat(body)
    for side, x_sign in SIDES.items():
        suit_arm_and_pike_fin(body, side, x_sign)
        tailored_trouser_and_brogue(body, side, x_sign)
    pike_tail(body)


def colonel_suit_torso(body: Body) -> None:
    """Imposing warm-white double-breasted Southern-colonel tailored suit jacket: commanding
    broad shoulders, prosperous tailored torso, overlapping front closure with 6 gold brass
    buttons, sharp wide peaked lapels, ivory-stone waistcoat with draped gold pocket-watch chain
    and fob, crisp dress shirt collar with dark charcoal Southern string/bolo tie & gold clasp,
    crimson silk pocket square, hip pocket flaps, and back center vent."""
    # (y, half_width, front_z, back_z) — imposing mogul build with crisp Savile Row shoulders
    profile = [
        (0.655, 0.174, 0.122, -0.116),  # tailored double-breasted jacket hem
        (0.700, 0.172, 0.126, -0.116),  # smooth lap-bend skirt ring
        (0.745, 0.170, 0.128, -0.116),  # hips
        (0.835, 0.164, 0.130, -0.112),  # prosperous lower waist
        (0.915, 0.158, 0.128, -0.106),  # sculpted executive waist
        (1.015, 0.178, 0.136, -0.114),  # full barrel chest
        (1.125, 0.198, 0.140, -0.118),  # broad commanding upper chest
        (1.192, 0.210, 0.130, -0.112),  # clean structured suit shoulder corner
        (1.232, 0.168, 0.108, -0.098),  # smooth tailored shoulder slope
        (1.262, 0.112, 0.084, -0.080),  # crisp collar neckline
    ]
    segs = 18
    rings: list[list[Point]] = []
    for idx, (y, hw, fz, bz) in enumerate(profile):
        ring: list[Point] = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Squared-off classic double-breasted hem with subtle rear vent notch
            y_mod = y + (0.012 * max(0.0, -sa) ** 4 if idx == 0 else 0.0)
            z = (fz if sa >= 0 else -bz) * sa
            ring.append((hw * ca, y_mod, z))
        rings.append(ring)
    add_loft(body, rings, "suit", jacket_skin, smooth=True)

    # Clean smooth tailored jacket collar wrap around the nape (no mottled step!)
    collar_pts = [
        (0.092 * math.sin(a), 1.268 - 0.008 * max(0.0, math.cos(a)), 0.078 * math.cos(a) - 0.004)
        for a in (math.radians(deg) for deg in range(52, 312, 26))
    ]
    add_curved_tube(
        body,
        collar_pts,
        [(0.013, 0.018)] * len(collar_pts),
        "suit-lapel",
        blend((1.16, "chest"), (1.26, "neck"), soft=0.04),
        sides=6,
        smooth=True,
    )

    # Back tailoring: center seam + crisp center vent shadow line (reads sharp from behind)
    add_curved_tube(
        body,
        [(0.0, 1.215, -0.116), (0.0, 0.915, -0.110), (0.0, 0.668, -0.120)],
        [(0.007, 0.005), (0.008, 0.005), (0.011, 0.005)],
        "suit-shade",
        jacket_skin,
        sides=4,
        smooth=False,
    )

    # Double-breasted front overlap placket edge (subtle stone-ivory vertical seam down left-front)
    add_curved_tube(
        body,
        [
            (0.036, 0.960, 0.136),
            (0.038, 0.850, 0.135),
            (0.038, 0.745, 0.133),
            (0.036, 0.664, 0.127),
        ],
        [(0.006, 0.005)] * 4,
        "suit-shade",
        jacket_skin,
        sides=4,
        smooth=False,
    )

    # Tailored stone-ivory waistcoat nestled inside the upper chest V-opening (classic 3-piece!)
    body.hull(
        [
            (0.0, 0.938, 0.138),
            (0.068, 1.075, 0.140),
            (-0.068, 1.075, 0.140),
            (0.062, 1.158, 0.134),
            (-0.062, 1.158, 0.134),
            (0.0, 1.040, 0.145),
            (0.0, 1.040, 0.112),
        ],
        "suit-shade",
        TORSO_SKIN,
    )
    # Waistcoat center seam & two tiny vest buttons
    for vy, vz in ((1.032, 0.146), (0.985, 0.144)):
        add_ellipsoid(
            body,
            (0.0, vy, vz),
            (0.0075, 0.0075, 0.0045),
            "gold",
            rigid_skin_at(TORSO_SKIN, (0.0, vy, vz)),
            u_segs=6,
            v_segs=3,
            smooth=False,
        )

    # Draped gold pocket-watch chain sweeping gracefully across the waistcoat + octagonal watch fob!
    # ("The Colonel checks his pocket watch. 'Clock's ticking, kitten.'")
    chain_pts = [
        (0.000, 1.032, 0.149),
        (0.025, 1.005, 0.151),
        (0.054, 0.994, 0.149),
        (0.078, 1.008, 0.143),
    ]
    add_curved_tube(
        body,
        chain_pts,
        [0.0058, 0.0062, 0.0062, 0.0054],
        "gold",
        "chest",
        sides=5,
        smooth=True,
    )
    # Counter-drape chain loop on his right side for rich mogul waistcoat detail
    chain_r = [
        (0.000, 1.032, 0.149),
        (-0.024, 1.010, 0.150),
        (-0.050, 1.004, 0.147),
        (-0.072, 1.016, 0.141),
    ]
    add_curved_tube(
        body,
        chain_r,
        [0.0052, 0.0058, 0.0058, 0.0050],
        "gold",
        "chest",
        sides=5,
        smooth=True,
    )
    # Hanging gold pocket-watch fob / charm at center waistcoat button
    add_curved_tube(
        body,
        [(0.0, 1.028, 0.149), (0.0, 0.994, 0.151)],
        [0.0035, 0.0035],
        "gold",
        "chest",
        sides=4,
        smooth=False,
    )
    fob_r0 = [
        (0.013 * math.cos(a), 0.980 + 0.015 * math.sin(a), 0.148)
        for a in (2 * math.pi * i / 6 for i in range(6))
    ]
    fob_r1 = [
        (0.010 * math.cos(a), 0.980 + 0.012 * math.sin(a), 0.155)
        for a in (2 * math.pi * i / 6 for i in range(6))
    ]
    add_loft(body, [fob_r0, fob_r1], "gold", "chest", smooth=False)
    add_ellipsoid(
        body,
        (0.0, 0.980, 0.156),
        (0.0055, 0.0065, 0.003),
        "amber",
        "chest",
        u_segs=6,
        v_segs=3,
        smooth=False,
    )

    # Crisp starched off-white dress shirt front inside the waistcoat V
    body.hull(
        [
            (0.0, 1.062, 0.142),
            (0.056, 1.198, 0.130),
            (-0.056, 1.198, 0.130),
            (0.058, 1.264, 0.094),
            (-0.058, 1.264, 0.094),
            (0.0, 1.168, 0.138),
            (0.0, 1.168, 0.106),
        ],
        "shirt",
        blend((1.10, "chest"), (1.26, "neck"), soft=0.045),
    )

    # Starched pointed dress-shirt collar wings framing his throat
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.010, 1.246, 0.106),
                (sx * 0.068, 1.266, 0.090),
                (sx * 0.072, 1.220, 0.118),
                (sx * 0.022, 1.206, 0.132),
                (sx * 0.010, 1.240, 0.090),
                (sx * 0.062, 1.218, 0.102),
            ],
            "shirt",
            blend((1.18, "chest"), (1.27, "neck"), soft=0.035),
        )

    # Iconic dark charcoal silk Southern Colonel string / bolo tie + gleaming gold clasp!
    tie_skin = blend((1.12, "chest"), (1.24, "neck"), soft=0.04)
    # Crisp horizontal bow loops under the starched collar
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.008, 1.214, 0.130),
                (sx * 0.054, 1.226, 0.128),
                (sx * 0.058, 1.204, 0.132),
                (sx * 0.008, 1.200, 0.134),
                (sx * 0.008, 1.208, 0.118),
                (sx * 0.048, 1.214, 0.118),
            ],
            "tie",
            tie_skin,
        )
        # Slender dangling black silk ribbon tails draping down his shirt front
        add_blade(
            body,
            [
                (sx * 0.010, 1.204, 0.136),
                (sx * 0.022, 1.150, 0.146),
                (sx * 0.030, 1.092, 0.148),
            ],
            widths=[0.009, 0.012, 0.014],
            thicknesses=[0.005, 0.005, 0.004],
            normal_dir=(0.0, 0.1, 1.0),
            part="tie",
            skin=tie_skin,
            tip_extend=0.012,
            smooth=False,
        )
    # Gleaming gold bolo/string-tie clasp medallion at center knot
    add_ellipsoid(
        body,
        (0.0, 1.208, 0.140),
        (0.014, 0.013, 0.008),
        "gold",
        rigid_skin_at(tie_skin, (0.0, 1.208, 0.140)),
        u_segs=8,
        v_segs=4,
        smooth=False,
    )

    # Wide, bold, sharp double-breasted PEAKED LAPELS (`suit-lapel` satin-ivory contrast so the
    # iconic angular peak silhouette reads razor-sharp against the warm-white jacket!) + hip flaps
    for sx in (1, -1):
        # Satin-ivory peaked lapel face sweeping dramatically to a sharp angular point!
        body.hull(
            [
                (sx * 0.014, 0.942, 0.141),
                (sx * 0.068, 1.216, 0.132),
                (sx * 0.160, 1.150, 0.138),
                (sx * 0.128, 1.084, 0.145),
                (sx * 0.088, 0.978, 0.143),
                (sx * 0.014, 0.942, 0.120),
                (sx * 0.136, 1.142, 0.116),
            ],
            "suit-lapel",
            "chest",
        )
        # Subtle stone-ivory inner lapel fold crease
        add_curved_tube(
            body,
            [
                (sx * 0.018, 0.944, 0.144),
                (sx * 0.064, 1.072, 0.147),
                (sx * 0.072, 1.214, 0.135),
            ],
            [0.005, 0.0055, 0.005],
            "suit-shade",
            "chest",
            sides=4,
            smooth=False,
        )
        # Tailored angled hip pocket flaps hugging the lower jacket sides cleanly
        a1, a2 = math.radians(sx * 24.0), math.radians(sx * 56.0)
        p_mid = (0.172 * math.sin(0.5 * (a1 + a2)), 0.752, 0.130 * math.cos(0.5 * (a1 + a2)))
        p_skin = rigid_skin_at(jacket_skin, p_mid)
        body.hull(
            [
                (0.174 * math.sin(a1), 0.770, 0.132 * math.cos(a1)),
                (0.174 * math.sin(a2), 0.758, 0.132 * math.cos(a2)),
                (0.178 * math.sin(a2), 0.732, 0.134 * math.cos(a2)),
                (0.178 * math.sin(a1), 0.744, 0.134 * math.cos(a1)),
                (0.156 * math.sin(a1), 0.766, 0.116 * math.cos(a1)),
                (0.156 * math.sin(a2), 0.754, 0.116 * math.cos(a2)),
            ],
            "suit-shade",
            p_skin,
        )

    # Left breast pocket welt (`suit-shade`) + sharp two-peak folded crimson silk pocket square
    add_curved_tube(
        body,
        [(0.074, 1.042, 0.136), (0.140, 1.048, 0.123)],
        [0.0065, 0.0065],
        "suit-shade",
        "chest",
        sides=4,
        smooth=False,
    )
    body.hull(
        [
            (0.080, 1.046, 0.137),
            (0.136, 1.050, 0.125),
            (0.122, 1.100, 0.134),
            (0.092, 1.092, 0.141),
            (0.080, 1.046, 0.124),
            (0.136, 1.050, 0.114),
        ],
        "pocket-sq",
        "chest",
    )

    # Classic 6x2 DOUBLE-BREASTED brass suit buttons (2 columns x 3 rows, gleaming gold!)
    button_rows = [
        (0.922, 0.056, 0.136),  # top show row (angled slightly wider, classic DB V-stance)
        (0.842, 0.044, 0.135),  # middle button row
        (0.762, 0.044, 0.134),  # lower button row
    ]
    for by, bx_abs, bz in button_rows:
        for sx in (1, -1):
            bp = (sx * bx_abs, by, bz)
            add_ellipsoid(
                body,
                bp,
                (0.0115, 0.0115, 0.0065),
                "gold",
                rigid_skin_at(jacket_skin, bp),
                u_segs=8,
                v_segs=4,
                smooth=True,
            )


def pike_head_and_snout(body: Body) -> None:
    """Distinguished northern pike head: angular river-olive cranium & neck, sculpted cheek
    gill-cover plates (`operculum`) with recessed gill-slit shadows, flush mottled river-gold
    cheek markings, sleek slicked-back dorsal nape scale crest peeking out below his Panama hat,
    broad flattened 8-point duck-billed upper pike snout with sharp upper teeth & sly grin seam,
    and sharp predatory golden eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`).
    Lower pike jaw is a separate hinged `jaw` node so his mouth visibly opens when speaking."""
    head_skin = blend((1.24, "chest"), (1.30, "neck"), (1.365, "head"), soft=0.04)

    # Muscular river-pike neck & angular cranium (shifted +1.6 cm so head-to-hat proportion is sleek!)
    profile = [
        (1.246, 0.074, 0.074, -0.072, 0.010),
        (1.310, 0.088, 0.098, -0.082, 0.014),
        (1.370, 0.104, 0.124, -0.096, 0.016),  # wide angular gill/cheek plane
        (1.430, 0.104, 0.126, -0.100, 0.014),  # predatory brow ridge plane
        (1.484, 0.094, 0.110, -0.096, 0.008),
        (1.522, 0.068, 0.084, -0.076, 0.002),  # tucked neatly inside the Panama hat crown
    ]
    segs = 14
    rings = [
        [
            (
                rx * math.cos(a),
                y,
                (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off,
            )
            for a in (2 * math.pi * i / segs for i in range(segs))
        ]
        for y, rx, fz, bz, z_off in profile
    ]
    add_loft(body, rings, "pike-scale", head_skin, smooth=True)

    # Sculpted angular pike gill-cover plates (`operculum`), gill-slit grooves & flush cheek spots
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.098, 1.410, 0.048),
                (sx * 0.114, 1.384, 0.012),
                (sx * 0.110, 1.328, -0.020),
                (sx * 0.092, 1.312, 0.036),
                (sx * 0.084, 1.390, 0.006),
                (sx * 0.080, 1.328, -0.016),
            ],
            "pike-scale",
            head_skin,
        )
        # Recessed dark gill-slit shadow groove along trailing edge of operculum
        add_curved_tube(
            body,
            [
                (sx * 0.106, 1.400, -0.006),
                (sx * 0.112, 1.356, -0.024),
                (sx * 0.096, 1.312, -0.008),
            ],
            [0.0045, 0.005, 0.0038],
            "pike-dark",
            head_skin,
            sides=4,
            smooth=False,
        )
        # Flush river-gold mottled pike flank dashes hugging the cheek plates
        for sy, sz, sx_w in ((1.404, 0.068, 0.097), (1.372, 0.046, 0.107), (1.418, 0.020, 0.104)):
            add_ellipsoid(
                body,
                (sx * sx_w, sy, sz),
                (0.0045, 0.009, 0.019),
                "pike-spot",
                "head",
                u_segs=6,
                v_segs=3,
                rot_xyz=(0.0, sx * 12.0, 0.0),
            )

    # Sleek, cohesive slicked-back dorsal nape fin crest hugging the back of his head/neck cleanly
    # (angular faceted river-pike silhouette — zero twiggy sticks!)
    body.hull(
        [
            (0.0, 1.480, -0.084),
            (0.0, 1.445, -0.118),
            (0.0, 1.378, -0.116),
            (0.0, 1.300, -0.092),
            (0.0, 1.280, -0.072),
            (0.012, 1.442, -0.086),
            (-0.012, 1.442, -0.086),
            (0.014, 1.374, -0.084),
            (-0.014, 1.374, -0.084),
            (0.010, 1.304, -0.076),
            (-0.010, 1.304, -0.076),
        ],
        "pike-dark",
        head_skin,
    )

    # Iconic BROAD, FLATTENED, CHAMFERED DUCK-BILLED NORTHERN PIKE UPPER SNOUT!
    # 8-point angular flattened octagon cross-section so it reads broad & duck-billed from ALL angles.
    upper_snout = [
        # (z, hw, top_w, y_top, y_mid, y_bot)
        (0.096, 0.086, 0.052, 1.422, 1.400, 1.372),
        (0.160, 0.075, 0.046, 1.414, 1.395, 1.373),
        (0.220, 0.060, 0.036, 1.404, 1.389, 1.375),
        (0.264, 0.038, 0.022, 1.393, 1.384, 1.376),
    ]
    u_rings = [
        [
            (tw, yt, z),
            (hw, ym, z),
            (hw * 0.88, yb, z),
            (0.0, yb - 0.002, z),
            (-hw * 0.88, yb, z),
            (-hw, ym, z),
            (-tw, yt, z),
            (0.0, yt + 0.004, z),
        ]
        for z, hw, tw, yt, ym, yb in upper_snout
    ]
    add_loft(body, u_rings, "pike-scale", "head", smooth=False, pole_end=(0.0, 1.384, 0.278))

    # Recessed dark northern pike nostrils on the flattened snout deck
    for sx in (-1, 1):
        add_ellipsoid(
            body,
            (sx * 0.030, 1.413, 0.190),
            (0.0065, 0.004, 0.010),
            "pike-dark",
            "head",
            u_segs=6,
            v_segs=3,
        )

    # Sly wide predatory pike grin seam (`mouth` material — used by three3d/face.ts!)
    add_curved_tube(
        body,
        [
            (-0.076, 1.372, 0.118),
            (-0.066, 1.373, 0.188),
            (-0.036, 1.375, 0.254),
            (0.000, 1.376, 0.270),
            (0.036, 1.375, 0.254),
            (0.066, 1.373, 0.188),
            (0.076, 1.372, 0.118),
        ],
        [0.0036] * 7,
        "mouth",
        "head",
        sides=4,
    )

    # Sharp gleaming ivory upper pike teeth along the snout rim (subtly visible when closed,
    # dramatically exposed when the hinged jaw drops open!)
    for sx in (1, -1):
        for tz, tx, drop in (
            (0.148, 0.068, 0.015),
            (0.188, 0.060, 0.018),
            (0.226, 0.048, 0.016),
            (0.254, 0.030, 0.013),
        ):
            body.hull(
                [
                    (sx * tx, 1.376, tz - 0.006),
                    (sx * tx, 1.376, tz + 0.006),
                    (sx * (tx + 0.006), 1.376, tz),
                    (sx * (tx + 0.002), 1.376 - drop, tz),
                ],
                "teeth",
                "head",
            )

    # Sharp, calculating predatory golden-amber pike eyes (`eyes`, `pupils`, `eye-shine`,
    # `eyelids`, `brows`) positioned cleanly below the Panama hat brim with clear sightlines!
    for sx in (1, -1):
        ex, ey, ez = sx * 0.072, 1.444, 0.110
        yaw = sx * 28.0
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.030, 0.025, 0.016),
            "eyes",
            "head",
            u_segs=9,
            v_segs=5,
            rot_xyz=(0.0, yaw, 0.0),
        )
        px, pz = ex + sx * 0.006, ez + 0.013
        add_ellipsoid(
            body,
            (px, ey - 0.001, pz),
            (0.0125, 0.0145, 0.008),
            "pupils",
            "head",
            u_segs=7,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
        )
        add_ellipsoid(
            body,
            (px - 0.004, ey + 0.005, pz + 0.006),
            (0.0045, 0.0045, 0.003),
            "eye-shine",
            "head",
            u_segs=5,
            v_segs=3,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Heavy sly hooded mogul eyelids
        add_ellipsoid(
            body,
            (ex + sx * 0.002, ey + 0.013, ez + 0.005),
            (0.032, 0.015, 0.017),
            "eyelids",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(10.0, yaw, sx * -14.0),
        )
        # Sharply angled shrewd colonel eyebrows
        add_curved_tube(
            body,
            [
                (ex - sx * 0.018, ey + 0.028, ez + 0.016),
                (ex + sx * 0.006, ey + 0.036, ez + 0.006),
                (ex + sx * 0.032, ey + 0.024, ez - 0.008),
            ],
            [0.0055, 0.0072, 0.0045],
            "brows",
            "head",
            sides=4,
        )


def panama_colonel_hat(body: Body) -> None:
    """Signature wide-brim cream-ivory Southern-colonel Panama hat tilted rakishly over his brow:
    sculpted center-dent pinched fedora-Panama crown, watertight sweeping curved brim (dipped at
    front, gently upturned at back and sides, with shadowed underside), and dark charcoal silk
    grosgrain ribbon band with folded bow knot and gold pin on the left temple."""
    # Pivot centered atop his cranium, tilted rakishly: slight forward dip (+5 deg X) and
    # confident tilt to his right (-5.5 deg Z) — keeps eyes 100% visible from cam_main!
    pivot = Vector((0.0, 1.522, 0.014))
    tilt = (
        Matrix.Rotation(math.radians(-5.5), 3, "Z")
        @ Matrix.Rotation(math.radians(5.0), 3, "X")
    )

    def hat_pt(x: float, y: float, z: float) -> Point:
        v = pivot + tilt @ Vector((x, y, z))
        return (v.x, v.y, v.z)

    # 1. Sculpted sleek pinched Panama/fedora crown (classic refined height reaching HEIGHT ~ 1.71 m!)
    crown_stations = [
        # (y_loc, rx, rz, pinch_amt, dent_depth)
        (-0.012, 0.112, 0.132, 0.00, 0.000),  # inner crown seat hugging head
        (0.006, 0.115, 0.137, 0.00, 0.000),   # ribbon band bottom
        (0.050, 0.112, 0.134, 0.04, 0.000),   # ribbon band top
        (0.104, 0.104, 0.128, 0.20, 0.000),   # mid crown with classic front pinches
        (0.152, 0.090, 0.118, 0.30, 0.000),   # upper crown shoulder ridge
        (0.174, 0.068, 0.102, 0.26, 0.016),   # crown rim around center crease
        (0.156, 0.020, 0.072, 0.10, 0.022),   # sculpted center-dent valley
    ]
    c_segs = 16
    c_rings: list[list[Point]] = []
    for yl, rx, rz, pinch, dent in crown_stations:
        ring: list[Point] = []
        for i in range(c_segs):
            a = 2.0 * math.pi * i / c_segs
            sa, ca = math.sin(a), math.cos(a)  # ca = +Z (front), sa = +X (left)
            front_side = max(0.0, ca) * (abs(sa) ** 1.3)
            rx_eff = rx * (1.0 - pinch * front_side)
            y_slope = 0.011 * ca
            y_dent = -dent * (1.0 - min(1.0, abs(sa) * 1.4))
            ring.append(hat_pt(rx_eff * sa, yl + y_slope + y_dent, rz * ca))
        c_rings.append(ring)

    add_loft(
        body,
        c_rings,
        "hat",
        "head",
        cap_start=True,
        cap_end=True,
        pole_start=hat_pt(0.0, -0.016, 0.0),
        pole_end=hat_pt(0.0, 0.152, 0.0),
        smooth=False,
    )

    # 2. Wide sweeping watertight Panama hat brim (`add_solid_sheet`: `hat` top, `hat-under` bottom)
    b_segs = 18
    brim_radii = [
        # (rx, rz, dy_base, front_dip, back_curl, side_curl, thick)
        (0.106, 0.128, 0.004, 0.000, 0.000, 0.000, 0.012),  # tucked seamlessly into crown base
        (0.162, 0.184, 0.000, -0.010, 0.008, 0.004, 0.010),  # inner brim sweep
        (0.218, 0.236, -0.004, -0.022, 0.022, 0.011, 0.008),  # mid wide brim
        (0.256, 0.270, -0.006, -0.028, 0.038, 0.019, 0.006),  # crisp sweeping outer brim edge
    ]
    outer_grid: list[list[Point]] = []
    inner_grid: list[list[Point]] = []
    for rx, rz, dy, fdip, bcurl, scurl, th in brim_radii:
        row_o: list[Point] = []
        row_i: list[Point] = []
        for i in range(b_segs):
            a = 2.0 * math.pi * i / b_segs
            sa, ca = math.sin(a), math.cos(a)
            # Iconic Southern-colonel brim wave: jaunty gentle dip over the snout, confident
            # swooping curl upward at the rear and sides!
            wave = (
                fdip * (max(0.0, ca) ** 1.6)
                + bcurl * (max(0.0, -ca) ** 1.5)
                + scurl * (abs(sa) ** 2.2)
            )
            y_top = dy + wave + th * 0.5
            y_bot = dy + wave - th * 0.5
            row_o.append(hat_pt(rx * sa, y_top, rz * ca))
            row_i.append(hat_pt(rx * sa, y_bot, rz * ca))
        outer_grid.append(row_o)
        inner_grid.append(row_i)

    add_solid_sheet(
        body,
        outer_grid,
        inner_grid,
        "hat",
        "head",
        smooth=False,
        close_u=True,
        inner_part="hat-under",
    )

    # 3. Crisp dark charcoal silk grosgrain ribbon band wrapping the crown base + bow + gold pin
    band_rings: list[list[Point]] = []
    for yl, rx, rz in ((0.004, 0.119, 0.141), (0.048, 0.116, 0.138)):
        band_rings.append([
            hat_pt(rx * math.sin(a), yl + 0.006 * math.cos(a), rz * math.cos(a))
            for a in (2.0 * math.pi * i / c_segs for i in range(c_segs))
        ])
    add_loft(
        body,
        band_rings,
        "hat-band",
        "head",
        cap_start=False,
        cap_end=False,
        smooth=False,
    )
    # Tailored folded hatband bow knot & gleaming gold pin on left side (+X)
    body.hull(
        [
            hat_pt(0.114, 0.012, -0.022),
            hat_pt(0.125, 0.012, -0.022),
            hat_pt(0.125, 0.044, -0.022),
            hat_pt(0.114, 0.044, -0.022),
            hat_pt(0.114, 0.012, 0.026),
            hat_pt(0.125, 0.012, 0.026),
            hat_pt(0.125, 0.044, 0.026),
            hat_pt(0.114, 0.044, 0.026),
        ],
        "hat-band",
        "head",
    )
    add_ellipsoid(
        body,
        hat_pt(0.126, 0.028, 0.012),
        (0.005, 0.010, 0.012),
        "gold",
        "head",
        u_segs=6,
        v_segs=3,
        smooth=False,
    )


def suit_arm_and_pike_fin(body: Body, side: str, x_sign: int) -> None:
    """Warm-white tailored suit sleeve with structured shoulder cap, crisp starched white shirt
    cuff peeking out, gold cufflink, and sculpted webbed bronze-amber northern pike pectoral fin
    hand with opposable thumb-ray and 4 radiating darker fin rays."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend(
        (0.0, hand_b), (wr.y, fore_b), (el.y, upper_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045
    )
    # Tailored suit shoulder cap nestled cleanly inside the shoulder slope (zero bumpy ridges!)
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.020 * x_sign, -0.008, 0.0))),
        (0.052, 0.046, 0.054),
        "suit",
        blend((sh.y - 0.04, upper_b), (sh.y + 0.02, "chest"), soft=0.03),
        u_segs=8,
        v_segs=4,
    )
    # Tailored tapered suit sleeve ending just above the crisp peeking white shirt cuff
    sleeve_end = el.lerp(wr, 0.88)
    shirt_cuff = wr + Vector((0.0, -0.006, 0.004))
    add_curved_tube(
        body,
        [
            tuple(sh),
            tuple(sh.lerp(el, 0.5)),
            tuple(el),
            tuple(el.lerp(wr, 0.62)),
            tuple(sleeve_end),
            tuple(shirt_cuff),
        ],
        [0.052, 0.046, 0.043, 0.041, 0.040, 0.036],
        "suit",
        arm_skin,
        sides=8,
        row_parts={4: "shirt"},
    )
    # Crisp gold sleeve buttons / cufflink on outer wrist
    cl_pos = sleeve_end.lerp(shirt_cuff, 0.45) + Vector((x_sign * 0.038, 0.0, 0.008))
    add_ellipsoid(
        body,
        tuple(cl_pos),
        (0.007, 0.009, 0.009),
        "gold",
        fore_b,
        u_segs=6,
        v_segs=3,
        smooth=False,
    )

    # Sculpted WEBBED northern pike pectoral fin hand (tapered bronze-amber palm + thumb-ray + 4 rays)
    palm_c = wr.lerp(tip, 0.44)
    add_blade(
        body,
        [tuple(wr), tuple(palm_c), tuple(tip + Vector((0.0, 0.010, 0.004)))],
        widths=[0.024, 0.036, 0.025],
        thicknesses=[0.012, 0.009, 0.005],
        normal_dir=(x_sign * 0.85, 0.10, 0.50),
        part="pike-fin",
        skin=hand_b,
        tip_extend=0.006,
        smooth=False,
    )
    # Distinct opposable forward thumb-fin ray
    th_tip = palm_c + Vector((-x_sign * 0.018, -0.010, 0.036))
    add_blade(
        body,
        [tuple(wr + Vector((-x_sign * 0.006, -0.006, 0.014))), tuple(th_tip)],
        widths=[0.010, 0.005],
        thicknesses=[0.006, 0.003],
        normal_dir=(x_sign * 0.7, 0.2, 0.7),
        part="pike-fin-dark",
        skin=hand_b,
        tip_extend=0.006,
        smooth=False,
    )
    # 4 crisp radiating darker pike fin-rays across the webbed palm
    for df, z_off, scale in (
        (-0.018, -0.012, 0.82),
        (-0.006, -0.002, 0.98),
        (0.006, 0.010, 1.05),
        (0.016, 0.020, 0.88),
    ):
        f0 = wr + Vector((df * 0.35 * x_sign, 0.0, z_off * 0.4))
        f2 = tip + Vector((df * 1.15 * x_sign, -0.008 * scale, z_off * 1.25))
        f1 = f0.lerp(f2, 0.5) + Vector((0.008 * x_sign, 0.0, 0.0))
        add_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.007, 0.009, 0.004],
            thicknesses=[0.007, 0.006, 0.003],
            normal_dir=(x_sign * 0.85, 0.1, 0.5),
            part="pike-fin-dark",
            skin=hand_b,
            tip_extend=0.008,
            smooth=False,
        )


def tailored_trouser_and_brogue(body: Body, side: str, x_sign: int) -> None:
    """Crisp straight-drape warm-white tailored trousers with pressed front creases and turned-up
    cuffs over polished two-tone dark & cream spectator brogues resting flush on y = 0."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    leg_skin = blend(
        (0.0, foot_b), (ankle.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"),
        axis=1,
        soft=0.055,
    )

    # Classic straight-drape cuffed trousers with crisp front pressed crease (no bell-bottoms!)
    stations = [
        (hip + Vector((0.0, 0.032, 0.0)), 0.074, 0.078),
        (hip.lerp(knee, 0.48), 0.066, 0.070),
        (knee, 0.058, 0.062),
        (knee.lerp(ankle, 0.68), 0.053, 0.058),
        (Vector((ankle.x, 0.136, ankle.z + 0.002)), 0.052, 0.056),  # top of turned-up cuff
        (Vector((ankle.x, 0.134, ankle.z + 0.002)), 0.058, 0.062),  # cuff step outward
        (Vector((ankle.x, 0.092, ankle.z + 0.004)), 0.057, 0.061),  # crisp trouser cuff hem
    ]
    segs = 8
    t_rings: list[list[Point]] = []
    for c_pt, rx, rz in stations:
        ring: list[Point] = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            sa, ca = math.sin(a), math.cos(a)  # ca = +Z (front), sa = +X
            # Crisp subtle pressed front/back trouser crease!
            crease = 1.0 + 0.10 * (abs(ca) ** 3)
            ring.append((c_pt.x + rx * sa, c_pt.y, c_pt.z + rz * ca * crease))
        t_rings.append(ring)
    add_loft(
        body,
        t_rings,
        "suit",
        leg_skin,
        smooth=False,
        row_parts={4: "suit-shade"},
    )

    # Polished TWO-TONE DARK & CREAM SPECTATOR BROGUES resting flush at y = 0.000!
    fx = ankle.x
    # Stacked dress-shoe heel block (y = 0.000 to 0.030)
    heel_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.030)
        for w, z in ((0.036, -0.058), (0.038, 0.002))
        for sx in (-1, 1)
    ]
    body.hull(heel_pts, "sole", foot_b)
    # Crisp thin leather welt forefoot sole (y = 0.000 to 0.018)
    fore_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.018)
        for w, z in ((0.041, 0.026), (0.044, 0.096), (0.026, 0.158))
        for sx in (-1, 1)
    ]
    body.hull(fore_pts, "sole", foot_b)
    # Sculpted arch waist connecting heel & forefoot
    arch_pts = [
        (fx + sx * w, y, z)
        for y in (0.012, 0.028)
        for w, z in ((0.033, -0.002), (0.036, 0.034))
        for sx in (-1, 1)
    ]
    body.hull(arch_pts, "sole", foot_b)

    # Cream-ivory spectator shoe quarter panels (mid-body of shoe)
    quarter_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.038, 0.024, -0.010),
            (0.042, 0.018, 0.088),
            (0.034, 0.092, -0.012),
            (0.035, 0.074, 0.042),
            (0.032, 0.058, 0.092),
        )
        for sx in (-1, 1)
    ]
    body.hull(quarter_pts, "shoe-white", foot_b)

    # Polished dark charcoal leather wingtip toe cap (sleek tapered dress shoe front!)
    toe_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.043, 0.018, 0.082),
            (0.038, 0.018, 0.122),
            (0.024, 0.018, 0.158),
            (0.034, 0.060, 0.082),
            (0.028, 0.048, 0.122),
            (0.016, 0.036, 0.154),
        )
        for sx in (-1, 1)
    ]
    body.hull(toe_pts, "shoe-dark", foot_b)

    # Polished dark charcoal leather heel counter & lacing vamp
    heel_upper_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.036, 0.028, -0.056),
            (0.039, 0.026, -0.004),
            (0.033, 0.094, -0.046),
            (0.036, 0.094, -0.004),
        )
        for sx in (-1, 1)
    ]
    body.hull(heel_upper_pts, "shoe-dark", foot_b)
    # Dark brogue vamp / lacing saddle across the instep
    add_curved_tube(
        body,
        [(fx - 0.032, 0.070, 0.034), (fx, 0.072, 0.056), (fx + 0.032, 0.070, 0.034)],
        [(0.008, 0.014)] * 3,
        "shoe-dark",
        foot_b,
        sides=4,
        smooth=False,
    )


def pike_tail(body: Body) -> None:
    """Distinguished river-olive and bronze-amber forked northern pike tail peeking cleanly from
    his coat's back vent, complete with far-back pike dorsal finlet and sculpted caudal fin rays."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.57, "tail_2"), (0.66, "tail_1"), (0.73, "hips"), axis=1, soft=0.05)

    add_curved_tube(
        body,
        [(0.0, 0.730, -0.108), tuple(t0), tuple(t1), tuple(t2)],
        [0.044, 0.035, 0.025, 0.017],
        "pike-scale",
        tail_skin,
        sides=7,
    )
    # Characteristic far-back northern pike dorsal finlet near the tail peduncle
    d_base = t0.lerp(t1, 0.55)
    add_blade(
        body,
        [
            tuple(d_base + Vector((0.0, 0.020, 0.0))),
            tuple(d_base + Vector((0.0, 0.064, -0.042))),
            tuple(d_base + Vector((0.0, 0.054, -0.090))),
        ],
        widths=[0.014, 0.022, 0.008],
        thicknesses=[0.007, 0.005, 0.003],
        normal_dir=(1.0, 0.0, 0.0),
        part="pike-fin",
        skin=tail_skin,
        tip_extend=0.010,
    )
    # Sculpted forked bronze-amber pike caudal lobes with darker fin rays
    for dy, dz in ((0.108, -0.090), (-0.102, -0.082)):
        add_blade(
            body,
            [
                tuple(t2),
                tuple(t2 + Vector((0.0, dy * 0.55, dz * 0.55))),
                tuple(t2 + Vector((0.0, dy, dz))),
            ],
            widths=[0.020, 0.044, 0.018],
            thicknesses=[0.010, 0.008, 0.004],
            normal_dir=(1.0, 0.0, 0.0),
            part="pike-fin",
            skin=tail_skin,
            tip_extend=0.014,
        )
        add_blade(
            body,
            [
                tuple(t2),
                tuple(t2 + Vector((0.0, dy * 0.58, dz * 0.58))),
                tuple(t2 + Vector((0.0, dy * 0.94, dz * 0.94))),
            ],
            widths=[0.008, 0.014, 0.005],
            thicknesses=[0.012, 0.010, 0.005],
            normal_dir=(1.0, 0.0, 0.0),
            part="pike-fin-dark",
            skin=tail_skin,
            tip_extend=0.010,
        )


# ---------------------------------------------------------------------------
# Hinged talking jaw (`jaw`) and dark oral cavity (`face_mouth_open`)
# ---------------------------------------------------------------------------


def _finish_head_node(
    part_body: Body, name: str, rig, origin: Point
) -> bpy.types.Object:
    """Finishes `part_body` as a standalone mesh named `name` parented to the `head` bone,
    with its local origin at glTF `origin` and identity world axes (so rotating +0.35 rad about
    local +X swings the pike jaw straight downward in both Three.js and Blender)."""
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


def build_jaw(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Sculpted broad duck-billed lower pike jaw (`jaw` node): pale parchment-cream underside
    matching the upper snout's broad octagonal profile, with subtle lower ivory teeth along the
    inner rim. At rest (0 rad) it seals cleanly beneath the sly pike grin; rotated +0.35 rad
    about local +X it swings downward ~5.5 cm at the tip so his mouth reads unmistakably open
    even from room distance!"""
    jaw_body = Body(materials)
    lower_jaw = [
        # (z, hw, bot_w, y_top, y_mid, y_bot)
        (0.098, 0.076, 0.044, 1.371, 1.352, 1.332),
        (0.160, 0.068, 0.040, 1.371, 1.356, 1.340),
        (0.220, 0.054, 0.032, 1.373, 1.360, 1.349),
        (0.260, 0.034, 0.020, 1.375, 1.366, 1.359),
    ]
    l_rings = [
        [
            (hw * 0.88, yt, z),
            (hw, ym, z),
            (tw, yb, z),
            (0.0, yb - 0.002, z),
            (-tw, yb, z),
            (-hw, ym, z),
            (-hw * 0.88, yt, z),
            (0.0, yt, z),
        ]
        for z, hw, tw, yt, ym, yb in lower_jaw
    ]
    add_loft(
        jaw_body,
        l_rings,
        "pike-jaw",
        None,
        smooth=False,
        pole_start=(0.0, 1.352, 0.088),
        pole_end=(0.0, 1.367, 0.272),
    )

    # Lower ivory pike teeth tucked slightly inside the rim (hidden at rest, gleaming when open!)
    for sx in (1, -1):
        for tz, tx, rise in (
            (0.168, 0.056, 0.012),
            (0.208, 0.046, 0.013),
            (0.242, 0.032, 0.011),
        ):
            jaw_body.hull(
                [
                    (sx * tx, 1.371, tz - 0.005),
                    (sx * tx, 1.371, tz + 0.005),
                    (sx * (tx - 0.006), 1.371, tz),
                    (sx * (tx - 0.002), 1.371 + rise, tz),
                ],
                "teeth",
                None,
            )

    return _finish_head_node(jaw_body, "jaw", rig, JAW_HINGE)


def build_mouth_open(rig, materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Dark oral cavity (`face_mouth_open` node, material `mouth-inside`) inside the broad pike
    snout. Modelled at 1/1.6 of its max-open size so when `three3d/face.ts` scales it up to 1.6x
    while swinging `jaw` +0.35 rad open, it fills the gaping mouth cleanly from front and 3/4
    without poking out the sides or roof."""
    mouth_body = Body(materials)
    cx, cy, cz = MOUTH_OPEN_CENTER
    inv = 1.0 / 1.6

    def at_rest(p: Point) -> Point:
        return (cx + (p[0] - cx) * inv, cy + (p[1] - cy) * inv, cz + (p[2] - cz) * inv)

    # Target max-open (1.6x) cavity fitted between upper snout (y~1.374) and dropped jaw (+0.35 rad):
    max_stations = [
        # (z, y_top, y_bot, hw_top, hw_bot)
        (0.114, 1.373, 1.353, 0.060, 0.050),
        (0.160, 1.373, 1.340, 0.056, 0.046),
        (0.210, 1.374, 1.329, 0.046, 0.038),
        (0.246, 1.374, 1.325, 0.028, 0.022),
    ]
    m_rings: list[list[Point]] = []
    for z, yt, yb, hwt, hwb in max_stations:
        ym = 0.5 * (yt + yb)
        hwm = 0.5 * (hwt + hwb)
        ring_max = [
            (0.0, yt, z),
            (hwt * 0.72, yt - (yt - ym) * 0.16, z),
            (hwm, ym, z),
            (hwb * 0.72, yb + (ym - yb) * 0.16, z),
            (0.0, yb, z),
            (-hwb * 0.72, yb + (ym - yb) * 0.16, z),
            (-hwm, ym, z),
            (-hwt * 0.72, yt - (yt - ym) * 0.16, z),
        ]
        m_rings.append([at_rest(p) for p in ring_max])

    add_loft(
        mouth_body,
        m_rings,
        "mouth-inside",
        None,
        cap_start=True,
        cap_end=True,
        pole_start=at_rest((0.0, 1.362, 0.104)),
        pole_end=at_rest((0.0, 1.350, 0.256)),
        smooth=True,
    )
    obj = _finish_head_node(mouth_body, "face_mouth_open", rig, MOUTH_OPEN_CENTER)
    obj.hide_render = True
    return obj


# ---------------------------------------------------------------------------
# Talk preview helper (shut vs open side-by-side + open mouth on talk-2)
# ---------------------------------------------------------------------------


def _combine_side_by_side(left_path: str, right_path: str, out_path: str) -> None:
    import numpy as np

    img_l = bpy.data.images.load(left_path)
    img_r = bpy.data.images.load(right_path)
    img_l.colorspace_settings.name = "Non-Color"
    img_r.colorspace_settings.name = "Non-Color"
    w, h = img_l.size[0], img_l.size[1]
    arr_l = np.empty(w * h * 4, dtype=np.float32)
    arr_r = np.empty(w * h * 4, dtype=np.float32)
    img_l.pixels.foreach_get(arr_l)
    img_r.pixels.foreach_get(arr_r)
    joined = np.concatenate((arr_l.reshape(h, w, 4), arr_r.reshape(h, w, 4)), axis=1)
    combined = bpy.data.images.new("talk_combined", width=w * 2, height=h, alpha=True)
    combined.colorspace_settings.name = "Non-Color"
    combined.pixels.foreach_set(joined.ravel())
    combined.filepath_raw = out_path
    combined.file_format = "PNG"
    combined.save()
    for im in (img_l, img_r, combined):
        bpy.data.images.remove(im)
    for tmp in (left_path, right_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def render_talk_previews(
    rig,
    jaw: bpy.types.Object,
    mouth_open: bpy.types.Object,
    folder: str,
) -> None:
    """Renders `talk.png` (side-by-side close-up: shut vs open jaw + cavity at 3/4-front angle)
    and re-renders `talk-2.png` with his jaw swung open (+0.35 rad) and `face_mouth_open` shown
    at 1.6x so room-distance talking readability is directly visible in `talk-2.png` too."""
    from lib.preview import SIZE, camera, render

    jaw_rest = jaw.matrix_basis.copy()

    # 1. Close-up side-by-side `talk.png` (shut vs open)
    rig.play(bpy.data.actions["idle"], 0)
    rig.object.rotation_euler = (0.0, 0.0, math.radians(-24.0))
    bpy.context.view_layer.update()

    look_at = blender((0.0, 1.42, 0.12))
    cam = camera("talk_face", look_at + blender((0.0, 0.16, 2.2)), look_at, ortho=0.60)
    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")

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
    _combine_side_by_side(shut_path, open_path, os.path.join(folder, "talk.png"))

    # 2. Full-body `talk-2.png` with open talking mouth so room-distance readability is verified
    action = bpy.data.actions["talk"]
    start, end = action.frame_range
    rig.play(action, start + (end - start) * 1 / 4)
    rig.object.rotation_euler = (0.0, 0.0, math.radians(-30.0))
    mouth_open.hide_render = False
    mouth_open.scale = (1.6, 1.6, 1.6)
    jaw.matrix_basis = jaw_rest @ Matrix.Rotation(0.35, 4, "X")
    bpy.context.view_layer.update()

    centre = blender((0, HEIGHT / 2, 0))
    full_cam = camera(
        "talk_full", centre + blender((0, 0.25, 6)), centre + blender((0, 0.05, 0)), ortho=HEIGHT * 1.18
    )
    render(os.path.join(folder, "talk-2.png"), full_cam, SIZE, SIZE)

    # Restore rest state
    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    jaw.matrix_basis = jaw_rest
    rig.object.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("colonel", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("colonel-body", rig.object)
    jaw = build_jaw(rig, materials)
    mouth_open = build_mouth_open(rig, materials)
    anchors(rig, BIPED)
    # Measured, unhurried, authoritative mogul stride and slight lordly chin-up poise
    style = Style(stride=0.78, knee=0.82, waddle=1.8, head=(-5, -4, 0))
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
            room="studio",
            clips=("idle", "talk", "walk", "sit"),
            entity="colonel",
        )
        render_talk_previews(rig, jaw, mouth_open, os.path.abspath(args.previews))


main()
