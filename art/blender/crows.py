"""The Three Crows on their feet, walking the pub: Sheryl Caw, Edgar Allan Caw and Russell Caw,
each a tall standing crow (the build the crow bartender had: a graceful tapering body, gold beak
and eyes, layered wings for arms) made recognisable by its own plumage, build and accessories:

- Sheryl Caw (`--crow sheryl`): slate plumage with a violet sheen, a string of pearls, and a red
  bow pinned by her crest. She judges the guitar.
- Edgar Allan Caw (`--crow edgar`): blue-black and slim, round gold spectacles and a dusk-blue
  bow tie. The poet; he judges the song.
- Russell Caw (`--crow russell`): grey and stocky, a flat cap instead of a crest. The hard one;
  he doesn't vouch for tourists.

The perched crow on its bar stool (art/blender/crow.py, character/crow) stays for the crowd.
About 1.55 m to the tips of the crest.

    blender -b --factory-startup --python art/blender/crows.py -- --crow sheryl \\
        --out frontend/public/models/characters/sheryl-caw.glb \\
        [--previews docs/screenshots/blender/sheryl-caw]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, its left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

#: Which of the three this run builds: `--crow sheryl|edgar|russell`.
CROWS = ("sheryl", "edgar", "russell")
if "--crow" not in sys.argv or sys.argv.index("--crow") + 1 >= len(sys.argv) or sys.argv[sys.argv.index("--crow") + 1] not in CROWS:
    raise SystemExit(f"crows.py needs --crow {'|'.join(CROWS)}")
CROW = sys.argv[sys.argv.index("--crow") + 1]
del sys.argv[sys.argv.index("--crow") : sys.argv.index("--crow") + 2]

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, Rig, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette from docs/design/STYLE.md, frontend/src/presentation/theme.ts, and pub.svg.
COLOURS = {
    "feathers": "#3A3C46",        # STYLE.md Slot edge: rich midnight-slate crow plumage
    "plumage-sheen": "#4A4A5E",   # STYLE.md Skyline: subtle cool dusk sheen on layered coverts
    "flight-feathers": "#2E3A52", # STYLE.md Dusk blue: deep iridescent crow primaries & tail
    "beak": "#E3C58A",            # STYLE.md Sign gold: upper mandible (pub.svg)
    "beak-lower": "#C99A54",      # STYLE.md Lamp amber: lower mandible (pub.svg)
    "mouth": "#141218",           # STYLE.md Cast shadow: dark open beak interior (`face.ts`)
    "legs": "#C99A54",            # STYLE.md Lamp amber: avian shanks & toes
    "claws": "#2A1C1A",           # STYLE.md Ink: dark keratin claws
    "eyes": "#F4EFE6",            # pub.svg: warm off-white sclera
    "pupils": "#16161A",          # pub.svg: dark ink pupils & beak line
    "eye-shine": "#FFE3A0",       # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#26272E",         # STYLE.md Slot: darkest local plumage for lids
    "brows": "#26272E",           # face.ts: darkest local plumage for expressive brows
    "apron": "#D9CDB4",           # STYLE.md Flyer paper: warm canvas bib apron (pub.svg)
    "apron-straps": "#C9C0AE",    # pub.svg: straps, waistband, trim, pocket, back bow
    "apron-piping": "#8A5A34",    # STYLE.md/pub.svg warm oak tan: subtle pocket piping & stitch
    "brass": "#C99A54",           # STYLE.md Lamp amber: strap clasps & bar-key ring
    "towel": "#F4EFE6",           # pub.svg: folded bar towel
    "towel-stripe": "#C8483B",    # STYLE.md Poster red: woven pub towel stripes
}

#: Each crow's own plumage and accessories' colours, over COLOURS.
PLUMAGE = {
    "sheryl": {
        "plumage-sheen": "#6E6478",  # STYLE.md Haze violet: her violet sheen
        "pearls": "#F4EFE6",  # a string of pearls
        "bow": "#C8483B",  # STYLE.md Poster red: the bow by her crest
        "shawl": "#564A64",  # rich dusk-plum feathered shawl collar
        "shawl-trim": "#E3C58A",  # sign-gold clasp pin
    },
    "edgar": {
        "feathers": "#2E3A52",  # STYLE.md Dusk blue: blue-black plumage
        "plumage-sheen": "#3A3C46",
        "flight-feathers": "#26272E",
        "spectacles": "#E3C58A",  # STYLE.md Sign gold: round wire spectacles
        "bow": "#5FA39A",  # STYLE.md Spray teal: bow tie
        "waistcoat": "#26272E",  # tailored poet's charcoal waistcoat
        "waistcoat-lapel": "#3A3C46",  # crisp satin-slate lapels & hem trim
        "buttons": "#E3C58A",  # brass waistcoat buttons
    },
    "russell": {
        "feathers": "#5E5A62",  # STYLE.md Pavement: grey, weathered plumage
        "plumage-sheen": "#6E6478",
        "flight-feathers": "#3A3C46",
        "cap": "#6E4628",  # oak brown flat cap
        "cap-band": "#4A3A30",  # its band and peak's underside
        "scarf": "#6E4038",  # STYLE.md Brick: rugged knit pub scarf
        "scarf-stripe": "#C99A54",  # STYLE.md Lamp amber: woven scarf stripes
    },
}[CROW]
COLOURS = {**COLOURS, **PLUMAGE}

#: How much wider (or slimmer) each crow's body is than the shared build, below the neck.
BUILD = {"sheryl": 1.0, "edgar": 0.92, "russell": 1.1}[CROW]

#: Metres, to the tips of the crest; the registry's `height` for character/bartender.
HEIGHT = 1.55 if CROW != "russell" else 1.48

#: The tail's joints, sweeping proudly back from under the feathered rump.
TAIL = [
    (0.0, 0.565, -0.145),
    (0.0, 0.485, -0.260),
    (0.0, 0.390, -0.365),
]

# Graceful standing crow posture: subtle forward avian S-curve, full smoothly curved wings,
# digitigrade bird legs grounded cleanly at y = 0, and twin windswept crest plumes rigged as ears.
BIPED = Biped(
    spine=(
        (0.0, 0.56, -0.01),   # hips
        (0.0, 0.74, 0.005),   # spine
        (0.0, 0.94, 0.02),    # chest
        (0.0, 1.12, 0.03),    # neck
        (0.0, 1.23, 0.038),   # head
        (0.0, 1.455, 0.030),  # crown
    ),
    arm=(
        (0.156, 1.055, 0.005), # shoulder merged smoothly into sloped crow mantle
        (0.228, 0.875, -0.020),# elbow softly curved outward for continuous bird-wing arc
        (0.222, 0.675, 0.022), # wrist relaxed gently forward near hip
        (0.212, 0.505, -0.010),# primary wingtips sweeping gracefully down & slightly back
    ),
    leg=(
        (0.082, 0.56, -0.005), # hip
        (0.082, 0.37, 0.055),  # knee forward under body
        (0.082, 0.17, -0.040), # hock back
        (0.082, 0.028, 0.028), # ball / foot base
        (0.082, 0.012, 0.130), # toe tip
    ),
    back=(0.0, 0.88, -0.17),
    ears=((0.016, 1.43, 0.012), (0.028, 1.55, -0.058)),
    tail=tuple(TAIL),
    hand=(0.218, 0.585, 0.018),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)

# Unified seamless body + neck + head profile: (y, half_width, front_z, back_z)
# One continuous loft from feathered undertail through proud breast, sloping crow shoulders,
# graceful neck, rounded cheeks, broad temples, and smooth crown -> ZERO neck seam!
BODY_HEAD_PROFILE = [
    (0.430, 0.118, 0.070, -0.105),  # smooth feathered undertail curve
    (0.470, 0.165, 0.125, -0.150),  # rounded lower belly & rump swell
    (0.550, 0.198, 0.156, -0.168),  # full rounded bird rump & hips
    (0.670, 0.206, 0.166, -0.162),  # broadest lower body
    (0.790, 0.196, 0.165, -0.150),  # gentle waist under apron sash
    (0.910, 0.198, 0.175, -0.140),  # proud crow breast swelling forward
    (1.010, 0.178, 0.158, -0.120),  # sloping bird shoulders
    (1.080, 0.140, 0.126, -0.092),  # soft feathered mantle collar swell
    (1.135, 0.098, 0.102, -0.066),  # neck base
    (1.185, 0.084, 0.097, -0.054),  # mid neck
    (1.222, 0.096, 0.114, -0.064),  # smooth throat & nape flare into skull
    (1.255, 0.114, 0.130, -0.080),  # soft lower cheek contour
    (1.292, 0.124, 0.140, -0.092),  # full rounded cheeks
    (1.336, 0.126, 0.144, -0.098),  # broad temples & occiput
    (1.380, 0.114, 0.131, -0.092),  # smooth arched brow & upper temples
    (1.422, 0.089, 0.102, -0.074),  # rounded forehead & crown
    (1.452, 0.052, 0.064, -0.045),  # crown cap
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
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth closed tube through `rings` (each ring having equal length `n >= 3`)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []

    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                pass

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
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Builds a watertight solid cloth shell between outer and inner (rows x cols) grids.
    Optional `row_parts` maps row-band index `r` (0..rows-2) to a contrast material part name."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        band_part = row_parts.get(r, part) if row_parts else part
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            fi = bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
            faces.extend((fo, fi))
            if band_part != part:
                face_band.append((fo, band_part))
                face_band.append((fi, band_part))

    top_part = row_parts.get(0, part) if row_parts else part
    bot_part = row_parts.get(rows - 2, part) if row_parts else part
    for c in range(u_range):
        cn = (c + 1) % cols
        ft = bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn]))
        fb = bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c]))
        rim_faces.extend((ft, fb))
        if top_part != part:
            face_band.append((ft, top_part))
        if bot_part != part:
            face_band.append((fb, bot_part))

    if not close_u:
        for r in range(rows - 1):
            band_part = row_parts.get(r, part) if row_parts else part
            fl = bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]))
            fr = bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1]))
            rim_faces.extend((fl, fr))
            if band_part != part:
                face_band.append((fl, band_part))
                face_band.append((fr, band_part))

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_band:
        f.material_index = _ensure_slot(body, bpart)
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
    tip_extend: float = 0.011,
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
        tuple(pts[0] - (pts[1] - pts[0]).normalized() * 0.012) if root_taper else None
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


BODY_HEAD_PROFILE = [(y, w * (BUILD if y < 1.12 else 1.0), fz, bz) for y, w, fz, bz in BODY_HEAD_PROFILE]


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


def torso_surface_point(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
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
    body_and_head(body)
    neck_hackles(body)
    beak(body)
    eyes_and_brows(body)
    if CROW != "russell":
        crest(body)
    accessories(body)
    for side, x in SIDES.items():
        wing(body, side, x)
        leg(body, side, x)
    tail(body)


def neck_hackles(body: Body) -> None:
    """Staggered corvid throat & breast ruff feathers breaking up the chest contour with crisp
    feathered planes (matching the perched crow's craftsmanship)."""
    hackle_skin = blend((0.0, "chest"), (1.08, "neck"), (1.20, "head"), soft=0.04)
    specs = [
        (-62.0, 1.132, 0.068),
        (-42.0, 1.140, 0.078),
        (-21.0, 1.146, 0.086),
        (0.0, 1.148, 0.090),
        (21.0, 1.146, 0.086),
        (42.0, 1.140, 0.078),
        (62.0, 1.132, 0.068),
    ]
    for deg, y_top, drop in specs:
        ang = math.radians(deg)
        p0 = torso_surface_point(y_top, ang, -0.004)
        p1 = torso_surface_point(y_top - drop * 0.52, ang, 0.0065)
        p2 = torso_surface_point(y_top - drop, ang, 0.0025)
        add_feather_blade(
            body,
            [p0, p1, p2],
            widths=[0.018, 0.023, 0.009],
            thicknesses=[0.0048, 0.0058, 0.0024],
            normal_dir=(math.sin(ang), 0.14, math.cos(ang)),
            part="feathers",
            skin=hackle_skin,
            sides=4,
            smooth=True,
            root_taper=True,
            tip_extend=0.006,
        )


def body_and_head(body: Body) -> None:
    """Single seamless continuous loft from feathered undertail through proud crow breast,
    sloping shoulders, graceful neck, rounded cheeks, broad temples, and smooth crown."""
    segs = 16
    rings = [
        [torso_surface_point(y, 2 * math.pi * i / segs) for i in range(segs)]
        for y, _, _, _ in BODY_HEAD_PROFILE
    ]

    full_skin = blend(
        (0.0, "hips"),
        (BIPED.spine[1][1], "spine"),
        (BIPED.spine[2][1], "chest"),
        (1.10, "neck"),
        (1.22, "head"),
        soft=0.055,
    )
    add_loft(
        body,
        rings,
        "feathers",
        full_skin,
        cap_start=True,
        cap_end=True,
        pole_start=(0.0, 0.40, -0.02),
        pole_end=(0.0, 1.468, 0.010),
        smooth=True,
    )


#: Hinge of the lower beak (`jaw` node origin), tucked inside the cheek near the beak base.
JAW_HINGE: Point = (0.0, 1.290, 0.122)
#: Origin of `face_mouth_open`, near the beak's throat/roof so uniform scaling tracks the jaw.
MOUTH_OPEN_CENTER: Point = (0.0, 1.289, 0.155)


def beak(body: Body) -> None:
    """Upper half of the sculpted corvid beak on the main body: proud arched Sign Gold upper
    mandible, feathered nasal cere, and crisp dark mouth seam. The lower mandible is a separate
    hinged `jaw` node so `three3d/face.ts` can flap the beak open when speaking."""
    upper_stations = [
        (0.100, 1.358, 1.300, 0.048),
        (0.138, 1.355, 1.298, 0.041),
        (0.185, 1.347, 1.298, 0.029),
        (0.236, 1.334, 1.299, 0.019),
        (0.285, 1.315, 1.295, 0.010),
        (0.315, 1.298, 1.290, 0.004),
    ]
    u_rings: list[list[Point]] = []
    for z, yt, yb, hw in upper_stations:
        ym = 0.5 * (yt + yb)
        hh = 0.5 * (yt - yb)
        u_rings.append([
            (0.0, yt, z),
            (hw * 0.58, yt - hh * 0.24, z),
            (hw, ym - hh * 0.12, z),
            (hw * 0.72, yb, z),
            (0.0, yb - hh * 0.04, z),
            (-hw * 0.72, yb, z),
            (-hw, ym - hh * 0.12, z),
            (-hw * 0.58, yt - hh * 0.24, z),
        ])

    add_loft(
        body,
        u_rings,
        "beak",
        "head",
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.288, 0.326),
        smooth=True,
    )

    add_ellipsoid(
        body,
        (0.0, 1.354, 0.140),
        (0.024, 0.0085, 0.022),
        "feathers",
        "head",
        u_segs=8,
        v_segs=4,
        rot_xyz=(14.0, 0.0, 0.0),
    )

    seam_pts = [
        (-0.032, 1.298, 0.132),
        (-0.023, 1.298, 0.205),
        (0.0, 1.293, 0.296),
        (0.023, 1.298, 0.205),
        (0.032, 1.298, 0.132),
    ]
    add_curved_tube(
        body,
        seam_pts,
        [0.0028, 0.0028, 0.0019, 0.0028, 0.0028],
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
    """Lower beak (`jaw` node): trim Lamp Amber mandible whose origin is at `JAW_HINGE`
    so rotating about local +X (+0.35 rad) swings the beak cleanly open."""
    jaw_body = Body(materials)
    lower_stations = [
        (0.095, 1.298, 1.270, 0.036),
        (0.138, 1.296, 1.272, 0.030),
        (0.185, 1.296, 1.276, 0.022),
        (0.234, 1.296, 1.281, 0.013),
        (0.278, 1.292, 1.285, 0.0065),
        (0.300, 1.289, 1.286, 0.0028),
    ]
    l_rings: list[list[Point]] = []
    for z, yt, yb, hw in lower_stations:
        ym = 0.5 * (yt + yb)
        hh = 0.5 * (yt - yb)
        l_rings.append([
            (0.0, yt, z),
            (hw * 0.80, yt - hh * 0.14, z),
            (hw * 0.86, ym, z),
            (0.0, yb, z),
            (-hw * 0.86, ym, z),
            (-hw * 0.80, yt - hh * 0.14, z),
        ])

    add_loft(
        jaw_body,
        l_rings,
        "beak-lower",
        None,
        cap_start=True,
        cap_end=True,
        pole_end=(0.0, 1.287, 0.308),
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
        (0.122, 1.304, 1.274, 0.029, 0.024),
        (0.158, 1.303, 1.269, 0.024, 0.019),
        (0.198, 1.302, 1.261, 0.017, 0.013),
        (0.236, 1.301, 1.251, 0.011, 0.0080),
        (0.266, 1.297, 1.242, 0.0052, 0.0038),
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
        pole_end=at_rest((0.0, 1.266, 0.278)),
        smooth=True,
    )
    obj = _finish_head_node(mouth_body, "face_mouth_open", rig, MOUTH_OPEN_CENTER)
    obj.hide_render = True
    return obj


def eyes_and_brows(body: Body) -> None:
    """Warm, dry, quietly kind knowing half-lidded eyes with bright readable off-white sclera,
    softly arched friendly brows (pub.svg), clean round pupils, and warm catchlights."""
    for x in SIDES.values():
        ex, ey, ez = x * 0.058, 1.358, 0.107
        yaw = x * 24.0
        rad_y = math.radians(yaw)
        tx_vec = Vector((math.cos(rad_y), 0.0, -math.sin(rad_y)))
        up_vec = Vector((0.0, 1.0, 0.0))
        fwd_vec = Vector((math.sin(rad_y), 0.0, math.cos(rad_y)))
        eye_c = Vector((ex, ey, ez))

        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.0275, 0.028, 0.017),
            "eyes",
            "head",
            u_segs=12,
            v_segs=6,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        p_center = eye_c + tx_vec * (-x * 0.0028) + up_vec * (-0.001) + fwd_vec * 0.0145
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0124, 0.0132, 0.0052),
            "pupils",
            "head",
            u_segs=10,
            v_segs=4,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        c_center = p_center + tx_vec * (-0.0044) + up_vec * 0.0044 + fwd_vec * 0.0038
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0036, 0.0036, 0.0024),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=4,
            rot_xyz=(-2.0, yaw, 0.0),
        )

        lid_outer: list[list[Point]] = []
        lid_inner: list[list[Point]] = []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                inward = -u * x
                edge_y = 0.0142 + 0.0028 * inward - 0.0058 * (u * u)
                top_y = 0.0285 - 0.0070 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.029 * (1.0 - 0.14 * row_t)
                dome_r2 = (lx / 0.0305) ** 2 + (ly / 0.0305) ** 2
                lz_surf = 0.0185 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf + 0.004)))
                ri.append(tuple(eye_c + tx_vec * lx + up_vec * ly + fwd_vec * (lz_surf - 0.002)))
            lid_outer.append(ro)
            lid_inner.append(ri)
        add_solid_sheet(body, lid_outer, lid_inner, "eyelids", "head", smooth=True)

        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            by = 0.0325 + 0.0018 * inward - 0.0082 * (u * u)
            bx = u * 0.029
            bz = 0.0165 * math.sqrt(max(0.15, 1.0 - 0.55 * u * u)) + 0.003
            brow_pts.append(tuple(eye_c + tx_vec * bx + up_vec * by + fwd_vec * bz))
            brow_rads.append((0.0036 * (1.0 - 0.3 * u * u), 0.0042 * (1.0 - 0.3 * u * u)))
        add_curved_tube(body, brow_pts, brow_rads, "brows", "head", sides=4)


def crest(body: Body) -> None:
    """Jaunty windswept twin crow crest plumes sweeping harmoniously back-and-slightly-left
    (like pub.svg's staggered pair) with clear separation in front, 3/4, side, and back views."""
    # Taller front-left plume sweeping smoothly up & back to 1.55 m
    add_feather_blade(
        body,
        [
            (0.004, 1.430, 0.022),
            (0.014, 1.475, 0.004),
            (0.024, 1.518, -0.024),
            (0.034, 1.545, -0.062),
        ],
        widths=[0.017, 0.019, 0.013, 0.004],
        thicknesses=[0.007, 0.007, 0.005, 0.002],
        normal_dir=(0.75, 0.25, 0.60),
        part="feathers",
        skin="ear_l",
        sides=6,
        smooth=True,
    )
    # Distinct companion plume fanned slightly right & sweeping harmonically back so BOTH
    # crest feathers read unmistakably from dead-front AND 3/4/side!
    add_feather_blade(
        body,
        [
            (-0.015, 1.428, 0.008),
            (-0.020, 1.468, -0.014),
            (-0.022, 1.506, -0.044),
            (-0.020, 1.530, -0.078),
        ],
        widths=[0.016, 0.017, 0.011, 0.004],
        thicknesses=[0.0065, 0.0065, 0.0045, 0.002],
        normal_dir=(-0.65, 0.25, 0.70),
        part="feathers",
        skin="ear_r",
        sides=6,
        smooth=True,
    )
    # Small dusk-blue nape tuft tucked behind the twin crest for extra silhouette depth
    add_feather_blade(
        body,
        [
            (0.002, 1.424, -0.016),
            (0.008, 1.454, -0.048),
            (0.016, 1.478, -0.084),
        ],
        widths=[0.014, 0.014, 0.004],
        thicknesses=[0.005, 0.005, 0.002],
        normal_dir=(0.70, 0.20, 0.65),
        part="flight-feathers",
        skin="ear_r",
        sides=4,
        smooth=True,
    )


def ring(centre: Vector, right: Vector, up: Vector, radius: float, n: int = 14) -> list[Point]:
    """A closed circle of points round `centre`, in the plane of `right` and `up`."""
    return [tuple(centre + right * (radius * math.cos(2 * math.pi * i / n)) + up * (radius * math.sin(2 * math.pi * i / n))) for i in range(n + 1)]


def accessories(body: Body) -> None:
    """Distinct silhouettes and garments that tell the three crows apart at game size:
    - Sheryl: draped plum shawl-capelet with gold clasp, string of pearls, and red crest bow.
    - Edgar: open-frame gold spectacles (showing his eyes), teal bow tie, and tailored poet's waistcoat.
    - Russell: sculpted faceted flat cap and chunky brick-red pub scarf with amber stripes."""
    if CROW == "sheryl":
        # Draped feathered plum shawl-capelet over her shoulders, giving a sleek stylish collar silhouette.
        shawl_skin = blend((0.0, "chest"), (1.06, "neck"), soft=0.045)
        rows_o, rows_i = [], []
        n_u = 16
        for r_t, y_base, lift in ((0.0, 1.115, 0.008), (0.5, 1.035, 0.015), (1.0, 0.945, 0.019)):
            ro, ri = [], []
            for iu in range(n_u):
                ang = 2.0 * math.pi * iu / n_u
                # Gentle dip in front & back (V-drape) and lift over shoulders
                v_dip = 0.042 * (abs(math.cos(ang)) ** 1.4) * r_t
                y_pt = y_base - v_dip
                ro.append(torso_surface_point(y_pt, ang, lift))
                ri.append(torso_surface_point(y_pt, ang, max(0.001, lift - 0.010)))
            rows_o.append(ro)
            rows_i.append(ri)
        add_solid_sheet(body, rows_o, rows_i, "shawl", shawl_skin, smooth=True, close_u=True)
        # Gold shawl brooch pin at front V-point
        brooch = torso_surface_point(0.985, 0.0, 0.022)
        add_ellipsoid(body, brooch, (0.014, 0.014, 0.006), "shawl-trim", "chest", u_segs=8, v_segs=4)

        # Pearls round the base of her neck, resting cleanly above the shawl collar.
        n = 16
        for i in range(n):
            ang = 2 * math.pi * i / n
            drop = 0.022 * (1 + math.cos(ang)) / 2
            add_ellipsoid(body, torso_surface_point(1.132 - drop, ang, 0.012), (0.0105, 0.0105, 0.0105), "pearls", "neck", u_segs=8, v_segs=4)
        # Sculpted red ribbon bow pinned at the left of her crest, with two small fluttering tails.
        for side in (-1, 1):
            add_ellipsoid(body, (0.062 + side * 0.030, 1.436, 0.020), (0.034, 0.020, 0.010), "bow", "head", u_segs=8, v_segs=4, rot_xyz=(0.0, 0.0, side * 24.0))
            add_curved_tube(
                body,
                [(0.062 + side * 0.008, 1.430, 0.020), (0.062 + side * 0.022, 1.402, 0.016), (0.062 + side * 0.032, 1.380, 0.012)],
                [(0.009, 0.003), (0.011, 0.003), (0.007, 0.002)],
                "bow",
                "head",
                sides=4,
            )
        add_ellipsoid(body, (0.062, 1.436, 0.026), (0.014, 0.014, 0.012), "bow", "head", u_segs=8, v_segs=4)

    elif CROW == "edgar":
        # Open-frame round wire spectacles so his expressive eyes & blinks stay completely readable!
        for x in SIDES.values():
            yaw = math.radians(x * 24.0)
            right = Vector((math.cos(yaw), 0.0, -math.sin(yaw)))
            forward = Vector((math.sin(yaw), 0.0, math.cos(yaw)))
            centre = Vector((x * 0.060, 1.360, 0.112)) + forward * 0.025
            add_curved_tube(body, ring(centre, right, Vector((0, 1, 0)), 0.032), [0.0044] * 15, "spectacles", "head", sides=4, cap_start=False, cap_end=False)
            hinge = centre + right * (x * 0.032)
            add_curved_tube(body, [tuple(hinge), (x * 0.120, 1.366, 0.040), (x * 0.124, 1.358, -0.032)], [0.0036] * 3, "spectacles", "head", sides=4)
        add_curved_tube(body, [(-0.030, 1.372, 0.150), (0.0, 1.382, 0.166), (0.030, 1.372, 0.150)], [0.0040] * 3, "spectacles", "head", sides=4)
        # Crisp poet's bow tie at his throat.
        knot = torso_surface_point(1.150, 0.0, 0.012)
        for side in (-1, 1):
            add_ellipsoid(body, (knot[0] + side * 0.031, knot[1], knot[2] - 0.004), (0.032, 0.019, 0.010), "bow", "neck", u_segs=8, v_segs=4, rot_xyz=(0.0, side * -10.0, 0.0))
        add_ellipsoid(body, knot, (0.012, 0.012, 0.010), "bow", "neck", u_segs=8, v_segs=4)

        # Tailored charcoal poet's waistcoat hugging his slim torso: notched front V-neck,
        # pointed bottom waistcoat hem, crisp satin-slate lapels, and 3 brass buttons.
        vest_o, vest_i = [], []
        n_v = 15
        for y_v, lift, v_open_deg in (
            (1.030, 0.010, 44.0),
            (0.935, 0.011, 20.0),
            (0.820, 0.011, 4.0),
            (0.710, 0.011, 4.0),
            (0.625, 0.012, 14.0),
        ):
            ro, ri = [], []
            a0 = math.radians(v_open_deg)
            a1 = 2.0 * math.pi - a0
            for ic in range(n_v):
                ang = a0 + (a1 - a0) * ic / (n_v - 1)
                # Pointed waistcoat front tips dipping slightly at hem
                front_k = max(0.0, math.cos(ang))
                y_pt = y_v - (0.024 * front_k if y_v < 0.65 else 0.0)
                ro.append(torso_surface_point(y_pt, ang, lift))
                ri.append(torso_surface_point(y_pt, ang, -0.003))
            vest_o.append(ro)
            vest_i.append(ri)
        add_solid_sheet(body, vest_o, vest_i, "waistcoat", TORSO_SKIN, smooth=True, close_u=False)
        # Crisp waistcoat lapel rims framing the V-neck
        for sx in (-1, 1):
            lapel_pts = [
                torso_surface_point(1.032, sx * math.radians(44.0), 0.014),
                torso_surface_point(0.950, sx * math.radians(24.0), 0.015),
                torso_surface_point(0.865, sx * math.radians(8.0), 0.015),
            ]
            add_curved_tube(body, lapel_pts, [(0.011, 0.0045)] * 3, "waistcoat-lapel", "chest", sides=4, up_hint=(0.0, 0.0, 1.0))
        # Three gleaming brass waistcoat buttons down the front placket
        for by in (0.855, 0.775, 0.695):
            bp = torso_surface_point(by, 0.0, 0.015)
            add_ellipsoid(body, bp, (0.0095, 0.0095, 0.005), "buttons", TORSO_SKIN, u_segs=6, v_segs=3)

    else:
        # Sculpted faceted flat cap (proper peaked newsboy crown, band, and stiff angled visor)
        cap_rings = []
        c_segs = 14
        for y_c, rx, rz, cz, tilt_z in (
            (1.404, 0.118, 0.118, 0.014, 0.000),
            (1.422, 0.132, 0.138, 0.020, 0.008),
            (1.448, 0.136, 0.146, 0.024, 0.012),
            (1.468, 0.114, 0.122, 0.020, 0.006),
            (1.478, 0.068, 0.072, 0.016, 0.000),
        ):
            cap_rings.append([
                (rx * math.sin(2 * math.pi * k / c_segs), y_c - tilt_z * math.cos(2 * math.pi * k / c_segs), cz + rz * math.cos(2 * math.pi * k / c_segs))
                for k in range(c_segs)
            ])
        add_loft(body, cap_rings, "cap", "head", cap_start=True, cap_end=True, pole_end=(0.0, 1.482, 0.016), smooth=True)
        # Cap sweatband & top button
        band_pts = [
            (0.122 * math.sin(2 * math.pi * k / 14), 1.406 - 0.006 * math.cos(2 * math.pi * k / 14), 0.015 + 0.122 * math.cos(2 * math.pi * k / 14))
            for k in range(15)
        ]
        add_curved_tube(body, band_pts, [0.0085] * len(band_pts), "cap-band", "head", sides=4, up_hint=(0.0, 1.0, 0.0))
        add_ellipsoid(body, (0.0, 1.483, 0.018), (0.013, 0.006, 0.013), "cap-band", "head", u_segs=8, v_segs=3)
        # Stiff flat-cap visor peak projecting cleanly over his brows
        peak_o, peak_i = [], []
        for r_t, rad_f, drop in ((0.0, 0.116, 0.0), (0.5, 0.158, 0.010), (1.0, 0.190, 0.024)):
            ro, ri = [], []
            for iu in range(9):
                ang = math.radians(-68.0 + 136.0 * iu / 8)
                s, c = math.sin(ang), math.cos(ang)
                rad = 0.118 + (rad_f - 0.118) * (max(0.0, c) ** 0.7)
                y_p = 1.404 - drop * (max(0.0, c) ** 1.1)
                ro.append((rad * s, y_p + 0.005, 0.016 + rad * c))
                ri.append((rad * s, y_p - 0.004, 0.016 + rad * c))
            peak_o.append(ro)
            peak_i.append(ri)
        add_solid_sheet(body, peak_o, peak_i, "cap", "head", smooth=False)

        # Chunky brick-red knit pub scarf wrapped snugly around his thick neck with one hanging end
        scarf_skin = blend((0.0, "chest"), (1.10, "neck"), soft=0.04)
        sc_segs = 16
        sc_pts = [
            torso_surface_point(1.132 - 0.018 * math.cos(2 * math.pi * k / sc_segs), 2 * math.pi * k / sc_segs, 0.018)
            for k in range(sc_segs + 1)
        ]
        add_curved_tube(body, sc_pts, [(0.026, 0.020)] * len(sc_pts), "scarf", scarf_skin, sides=6, up_hint=(0.0, 1.0, 0.0))
        # Hanging front scarf tail over his left breast with woven amber stripes
        tail_pts = [
            torso_surface_point(1.110, math.radians(24.0), 0.024),
            torso_surface_point(1.010, math.radians(26.0), 0.022),
            torso_surface_point(0.910, math.radians(28.0), 0.020),
            torso_surface_point(0.835, math.radians(28.0), 0.018),
            torso_surface_point(0.790, math.radians(28.0), 0.016),
        ]
        # Build scarf tail with amber stripe near its hem
        add_curved_tube(body, tail_pts[:4], [(0.036, 0.010)] * 4, "scarf", TORSO_SKIN, sides=4, up_hint=(0.0, 0.0, 1.0))
        add_curved_tube(body, tail_pts[3:], [(0.037, 0.011), (0.035, 0.010)], "scarf-stripe", TORSO_SKIN, sides=4, up_hint=(0.0, 0.0, 1.0))


def wing(body: Body, side: str, x: int) -> None:
    """Full, shapely, smoothly arched crow wing: plump feathered shoulder mantle seamlessly
    flowing down a rounded bird-wing curve (no elbow kink or skinny gap!), tapered overlapping
    covert feathers, alula thumb-feather, and sleek rounded-tip dusk-blue primary flight feathers."""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    arm_skin = blend(
        (0.0, h_bone),
        (wrist.y - 0.03, f_bone),
        (elbow.y, u_bone),
        (shoulder.y + 0.02, "chest"),
        soft=0.055,
    )

    # 1. Smoothly curved 7-station airfoil wing blade (plump shoulder-patagium, soft elbow curve)
    s_top = shoulder + Vector((-0.042 * x, 0.052, 0.0))
    s_mid = shoulder.lerp(elbow, 0.42) + Vector((0.004 * x, 0.0, -0.004))
    e_hi = shoulder.lerp(elbow, 0.80) + Vector((0.009 * x, 0.0, -0.008))
    e_lo = elbow.lerp(wrist, 0.22) + Vector((0.010 * x, 0.0, -0.005))
    f_mid = elbow.lerp(wrist, 0.60) + Vector((0.007 * x, 0.0, 0.004))
    w_pt = wrist + Vector((0.0, -0.015, 0.0))

    wing_stations = [
        (s_top, 0.040, 0.056, -0.064),
        (shoulder, 0.062, 0.080, -0.100),  # fuller plumed shoulder merging into torso!
        (s_mid, 0.056, 0.076, -0.110),     # plump feathered upper wing (closes armpit gap!)
        (e_hi, 0.049, 0.070, -0.114),      # smooth rounded upper-elbow sweep
        (e_lo, 0.042, 0.065, -0.110),      # smooth rounded lower-elbow sweep
        (f_mid, 0.033, 0.058, -0.098),
        (w_pt, 0.024, 0.048, -0.078),
    ]

    wing_rings: list[list[Point]] = []
    segs = 10
    for center, rx, fz, bz in wing_stations:
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        ring_pts = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            s, c = math.sin(ang), math.cos(ang)
            taper_back = 0.50 + 0.50 * (0.5 * (c + 1.0))
            camber_x = 0.008 * x * (1.0 - c * c)
            ring_pts.append((center.x + rx * taper_back * s + camber_x, center.y, center.z + cz + rz * c))
        wing_rings.append(ring_pts)

    add_loft(
        body,
        wing_rings,
        "feathers",
        arm_skin,
        cap_start=True,
        cap_end=True,
        pole_start=tuple(s_top + Vector((-0.02 * x, 0.016, 0.0))),
        pole_end=tuple(w_pt + Vector((0.0, -0.030, -0.012))),
        smooth=True,
    )

    # 2. Sleek tapered secondary/greater covert feathers hugging the lower wing cleanly
    covert_specs = [
        (0.024, 0.135, 0.025, 0.039, 0.028),
        (-0.014, 0.148, 0.027, 0.040, 0.028),
        (-0.052, 0.142, 0.026, 0.036, 0.024),
        (-0.084, 0.125, 0.023, 0.030, 0.018),
    ]
    for z_off, drop, w_val, xm, xt in covert_specs:
        p0 = elbow.lerp(wrist, 0.12) + Vector((0.018 * x, 0.028, z_off))
        p1 = elbow.lerp(wrist, 0.56) + Vector((xm * x, 0.006, z_off - 0.006))
        p2 = elbow.lerp(wrist, 0.56) + Vector((xt * x, -drop * 0.62, z_off - 0.014))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[w_val * 0.40, w_val, w_val * 0.42],
            thicknesses=[0.004, 0.008, 0.003],
            normal_dir=(x, 0.0, 0.08),
            part="plumage-sheen",
            skin=arm_skin,
            sides=4,
            smooth=True,
            root_taper=True,
            tip_extend=0.008,
        )

    # 3. Alula / thumb-feather on leading edge of wrist
    primary_skin = blend((0.0, h_bone), (wrist.y + 0.015, f_bone), soft=0.045)
    alula_base = wrist + Vector((0.014 * x, 0.040, 0.044))
    alula_mid = wrist + Vector((0.012 * x, -0.012, 0.064))
    alula_tip = wrist + Vector((0.002 * x, -0.066, 0.055))
    add_feather_blade(
        body,
        [tuple(alula_base), tuple(alula_mid), tuple(alula_tip)],
        widths=[0.018, 0.020, 0.008],
        thicknesses=[0.006, 0.006, 0.0025],
        normal_dir=(x * 0.85, 0.0, 0.48),
        part="flight-feathers",
        skin=primary_skin,
        sides=4,
        smooth=True,
        tip_extend=0.007,
    )

    # 4. Five broad, closely overlapping sculpted primary flight feathers forming a cohesive
    # rounded avian wing-hand fan (no comb-teeth gaps even in 3/4 and walk!)
    primaries = [
        # (z_root, z_tip_off, length, width, x_layer, tip_flare_x)
        (0.034, -0.004, 0.138, 0.034, 0.014, -0.002),
        (0.012, -0.014, 0.172, 0.036, 0.010, -0.005),
        (-0.010, -0.024, 0.192, 0.037, 0.006, -0.008),
        (-0.034, -0.034, 0.178, 0.036, 0.002, -0.010),
        (-0.056, -0.042, 0.150, 0.033, -0.002, -0.012),
    ]
    for z_root, z_tip, length, w_val, x_layer, flare_x in primaries:
        p0 = wrist + Vector((x_layer * x, 0.046, z_root))
        p1 = wrist + Vector(((x_layer + 0.004) * x, -length * 0.45, z_root + z_tip * 0.48))
        p2 = wrist + Vector(((x_layer + flare_x) * x, -length, z_root + z_tip))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[w_val * 0.92, w_val, w_val * 0.56],
            thicknesses=[0.010, 0.009, 0.0045],
            normal_dir=(x * 0.94, 0.0, 0.28),
            part="flight-feathers",
            skin=primary_skin,
            sides=4,
            smooth=True,
            tip_extend=0.009,
        )


def leg(body: Body, side: str, x: int) -> None:
    """Shapely avian digitigrade legs: fuller feathered drumsticks tapering to cute feathered
    hock puffs, slender gold-amber tarsi, and 4 articulated toes with curved claws at y = 0."""
    hip, knee, hock, ball, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"
    toe_b = f"toe_{side}"

    upper_leg_skin = blend(
        (0.0, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.02, "hips"),
        soft=0.05,
    )
    leg_spine = [
        tuple(hip + Vector((0.0, 0.03, 0.0))),
        tuple(hip.lerp(knee, 0.45)),
        tuple(knee),
        tuple(knee.lerp(hock, 0.50)),
        tuple(hock + Vector((0.0, 0.015, 0.0))),
    ]
    add_curved_tube(
        body,
        leg_spine,
        [0.078, 0.070, 0.056, 0.041, 0.030],
        "feathers",
        upper_leg_skin,
        sides=8,
        smooth=True,
    )

    add_ellipsoid(
        body,
        tuple(hock + Vector((0.0, 0.019, 0.0))),
        (0.036, 0.022, 0.037),
        "feathers",
        shin_b,
        u_segs=8,
        v_segs=4,
    )

    shank_skin = blend((0.0, foot_b), (hock.y - 0.01, shin_b), soft=0.025)
    shank_spine = [
        tuple(hock + Vector((0.0, 0.012, 0.0))),
        tuple(hock.lerp(ball, 0.30)),
        tuple(hock.lerp(ball, 0.72)),
        tuple(ball + Vector((0.0, -0.004, 0.0))),
    ]
    add_curved_tube(
        body,
        shank_spine,
        [0.019, 0.0155, 0.015, 0.019],
        "legs",
        shank_skin,
        sides=8,
        smooth=True,
    )

    bx, by, bz = ball
    add_ellipsoid(body, (bx, 0.017, bz), (0.022, 0.017, 0.023), "legs", foot_b, u_segs=6, v_segs=4)

    for dx, reach in ((-0.044, 0.090), (0.0, 0.110), (0.044, 0.090)):
        toe_root = (bx + dx * 0.12, 0.014, bz + 0.008)
        toe_mid = (bx + dx * 0.55, 0.012, bz + reach * 0.55)
        toe_tip = (bx + dx, 0.010, bz + reach)
        add_curved_tube(
            body,
            [toe_root, toe_mid, toe_tip],
            [0.013, 0.012, 0.0092],
            "legs",
            toe_b,
            sides=6,
            smooth=True,
            up_hint=(0.0, 1.0, 0.0),
        )
        dir_v = Vector((dx, 0.0, reach)).normalized()
        claw_tip = Vector(toe_tip) + dir_v * 0.022 + Vector((0.0, -0.0085, 0.0))
        add_curved_tube(
            body,
            [tuple(Vector(toe_tip) - dir_v * 0.003), tuple(claw_tip)],
            [0.0072, 0.0018],
            "claws",
            toe_b,
            sides=5,
            smooth=True,
            up_hint=(0.0, 1.0, 0.0),
        )

    rear_tip = (bx, 0.0095, bz - 0.060)
    add_curved_tube(
        body,
        [(bx, 0.014, bz - 0.006), (bx, 0.0115, bz - 0.032), rear_tip],
        [0.0115, 0.010, 0.0082],
        "legs",
        foot_b,
        sides=6,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )
    add_curved_tube(
        body,
        [(bx, 0.0095, bz - 0.056), (bx, 0.0015, bz - 0.078)],
        [0.0068, 0.0016],
        "claws",
        foot_b,
        sides=5,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
    )


def tail(body: Body) -> None:
    """Proud, lifted layered fan of 5 overlapping crow tail feathers emerging from cohesive
    feathered rump coverts — iconic storybook crow side & back silhouette."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend(
        (0.0, "tail_2"),
        (t1.y, "tail_1"),
        (t0.y + 0.02, "hips"),
        axis=1,
        soft=0.06,
    )

    add_ellipsoid(
        body,
        (0.0, t0.y + 0.014, t0.z + 0.018),
        (0.104, 0.064, 0.074),
        "feathers",
        "hips",
        u_segs=8,
        v_segs=5,
        rot_xyz=(-22.0, 0.0, 0.0),
    )

    for sx, lscale in ((-0.034, 0.44), (0.0, 0.48), (0.034, 0.44)):
        dir_vec = (t2 - t0) * lscale
        p0 = t0 + Vector((sx * 0.7, 0.022, 0.020))
        p1 = t0 + dir_vec * 0.55 + Vector((sx * 1.1, 0.022, 0.005))
        p2 = t0 + dir_vec + Vector((sx * 1.4, 0.016, 0.0))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[0.022, 0.028, 0.012],
            thicknesses=[0.008, 0.007, 0.003],
            normal_dir=(0.0, 0.85, -0.52),
            part="plumage-sheen",
            skin=tail_skin,
            sides=4,
            smooth=True,
            root_taper=True,
        )

    feathers = [
        (-0.044, -0.118, 0.88, -0.008, "flight-feathers"),
        (-0.022, -0.060, 0.96, -0.002, "feathers"),
        (0.000, 0.000, 1.05, 0.005, "flight-feathers"),
        (0.022, 0.060, 0.96, -0.002, "feathers"),
        (0.044, 0.118, 0.88, -0.008, "flight-feathers"),
    ]
    for sx0, sx1, lscale, y_lay, part in feathers:
        dir_vec = (t2 - t0) * lscale
        p0 = t0 + Vector((sx0, y_lay + 0.006, 0.022))
        p1 = t0 + dir_vec * 0.45 + Vector((sx0 + (sx1 - sx0) * 0.45, y_lay + 0.014, -0.006))
        p2 = t0 + dir_vec + Vector((sx1, y_lay - 0.004, -0.012))
        add_feather_blade(
            body,
            [tuple(p0), tuple(p1), tuple(p2)],
            widths=[0.034, 0.046, 0.028],
            thicknesses=[0.018, 0.016, 0.009],
            normal_dir=(0.0, 0.86, -0.50),
            part=part,
            skin=tail_skin,
            sides=4,
            smooth=True,
            tip_extend=0.011,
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

    look_at = blender((0.0, 1.335, 0.120))
    cam = camera(
        "talk-closeup",
        look_at + blender((0.0, 0.16, 1.5)),
        look_at,
        ortho=0.48,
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
    rig = armature(f"{CROW}-caw", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish(f"{CROW}-caw-body", rig.object)
    jaw = build_jaw(rig, materials)
    mouth_open = build_mouth_open(rig, materials)
    anchors(rig, BIPED)
    style = {
        "sheryl": Style(stride=0.8, knee=0.85, waddle=2.5, head=(-6, 8, 0)),
        "edgar": Style(stride=0.9, knee=0.9, waddle=1.0, head=(-10, -6, 0)),
        "russell": Style(stride=0.7, knee=0.8, waddle=4.0, head=(4, 0, 0)),
    }[CROW]
    clips(rig, BIPED, style)
    # Seated, for a placement's `pose: sit`: on a banquette, at a table.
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
            entity={"sheryl": "sheryl-caw", "edgar": "second-crow", "russell": "third-crow"}[CROW],
        )
        render_talk_preview(rig, jaw, mouth_open, os.path.abspath(args.previews))


main()
