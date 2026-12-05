"""Starchy (#342), the potato half of private detectives Starchy & Husk on High Street:
a lumpy russet-brown potato with potato-skin dimples and an unfazed half-lidded noir
expression, wearing a tilted slate trilby hat and a comically too-big double-breasted
trench coat with upturned storm collar, belt and brass buckle, holding a detective's
notebook and pencil in his right hand while his tiny segmented woodlouse pal Stone curls
up peeking out of his front coat pocket. About 1.24 m tall.

    blender -b --factory-startup --python art/blender/starchy.py -- \\
        --out frontend/public/models/characters/starchy.glb \\
        [--previews docs/screenshots/blender/starchy]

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
    "potato": "#9E7E5A",        # warm lumpy russet-tan potato skin
    "potato-spot": "#785D42",   # recessed potato skin dimples & "eyes"
    "coat": "#BDA88A",          # classic muted dusk trench-coat khaki
    "coat-shade": "#9E8B70",    # trench-coat belt, storm flap & pocket trim
    "coat-lining": "#5A4B44",   # dark warm coat collar interior & cuff inner
    "shirt": "#D9CDB4",         # STYLE.md Flyer paper: shirt collar & notebook pages
    "tie": "#6E4038",           # STYLE.md Brick: loosened noir detective tie
    "trilby": "#4A464E",        # STYLE.md Kerb: muted slate-grey noir trilby
    "hatband": "#26272E",       # STYLE.md Slot: dark trilby ribbon & notebook cover
    "buttons": "#3A3C46",       # STYLE.md Slot edge: double-breasted coat buttons
    "brass": "#E3C58A",         # STYLE.md Sign gold: trench-coat belt buckle & pencil ferrule
    "pencil": "#C99A54",        # STYLE.md Lamp amber: detective's stubby pencil
    "shoes": "#5A332D",         # STYLE.md Brick shade: polished brown brogues
    "sole": "#1C1D22",          # STYLE.md UI ground: shoe sole
    "stone-shell": "#6E6A82",   # woodlouse Stone's segmented slate-violet carapace
    "stone-ridge": "#4A4A5E",   # STYLE.md Skyline: Stone's carapace segment bands
    "stone-eye": "#16161A",     # Stone's tiny eyes (NOT named 'eyes'/'pupils' for face.ts!)
    "eyes": "#E8E4DC",          # Starchy's dry observant eyes
    "pupils": "#16161A",        # Starchy's dark pupils
    "eye-shine": "#FFE3A0",     # warm catchlight
    "eyelids": "#84684B",       # heavy unfazed half-lidded potato lids
    "brows": "#2A1C1A",         # dry flat detective brows
    "mouth": "#2A1C1A",         # dry deadpan detective line
}

HEIGHT = 1.24

BIPED = Biped(
    spine=(
        (0.0, 0.440, -0.004),  # hips
        (0.0, 0.620, 0.000),   # spine
        (0.0, 0.800, 0.004),   # chest
        (0.0, 0.920, 0.008),   # neck
        (0.0, 0.990, 0.012),   # head (lumpy potato)
        (0.0, HEIGHT, 0.004),  # crown (top of tilted trilby)
    ),
    arm=(
        (0.205, 0.845, 0.004),  # too-big drooping trench-coat shoulder
        (0.242, 0.665, 0.032),  # elbow
        (0.215, 0.535, 0.112),  # oversized coat cuff wrist
        (0.185, 0.485, 0.155),  # small potato hand peeking out
    ),
    leg=(
        (0.072, 0.420, -0.004), # hip
        (0.074, 0.245, 0.010),  # knee
        (0.076, 0.068, -0.006), # ankle
        (0.076, 0.018, 0.118),  # brogue toe
    ),
    back=(0.0, 0.740, -0.160),
    hand=(0.200, 0.510, 0.135),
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
        c0 = sum((Vector(p) for p in rings[0]), Vector((0.0, 0.0, 0.0))) / n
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
        c1 = sum((Vector(p) for p in rings[-1]), Vector((0.0, 0.0, 0.0))) / n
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
            n_vec = (prev_n - t * prev_n.dot(t)).normalized()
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
    rings_v: int = 7,
    sides: int = 12,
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
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, smooth=smooth)


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_trench_coat_and_stone(body: Body) -> None:
    """Oversized double-breasted noir detective trench coat (matching shop-owner's tailoring
    detail: upturned storm collar, double buttons, tied belt with brass buckle, pocket flaps,
    and little woodlouse Stone curled snugly inside his left front coat pocket!)."""
    # Sweeping oversized trench coat from low hem (y=0.145) up to drooping shoulders (y=0.90)
    coat_profile = [
        (0.148, 0.238, 0.178, -0.184),  # wide sweeping oversized hem near ankles
        (0.285, 0.220, 0.166, -0.170),  # lower coat skirt
        (0.455, 0.198, 0.154, -0.154),  # hip / pocket level
        (0.595, 0.174, 0.138, -0.138),  # belted waist cinch
        (0.735, 0.204, 0.152, -0.148),  # generous chest
        (0.865, 0.218, 0.142, -0.140),  # comically too-big shoulders
        (0.918, 0.150, 0.106, -0.104),  # collar base
    ]
    segs = 20
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in coat_profile
    ]
    coat_skin = blend((0.0, "hips"), (0.56, "spine"), (0.74, "chest"), soft=0.06)
    add_loft(body, rings, "coat", coat_skin, smooth=True)

    # Big popped/upturned noir storm collar wrapping around the back & sides of his potato chin!
    collar_bot = []
    collar_top = []
    for i in range(15):
        # Arc from front-right (-52 deg) around the back (+180) to front-left (+52 deg)
        ang = math.radians(52.0 + (256.0 * i / 14.0))
        sa, ca = math.sin(ang), math.cos(ang)
        collar_bot.append((0.156 * sa, 0.905, 0.118 * ca))
        collar_top.append((0.176 * sa, 1.005 - 0.020 * max(0.0, ca), 0.138 * ca))
    # Give collar thickness (outer coat, inner dark lining)
    collar_in_top = [(x * 0.90, y, z * 0.90) for x, y, z in collar_top]
    collar_in_bot = [(x * 0.90, y, z * 0.90) for x, y, z in collar_bot]
    c_skin = blend((0.86, "chest"), (0.94, "neck"), soft=0.04)
    # Build closed collar strip
    n_c = len(collar_bot)
    for i in range(n_c - 1):
        # Outer face
        body.hull([collar_bot[i], collar_bot[i + 1], collar_top[i + 1], collar_top[i], collar_in_top[i], collar_in_top[i + 1], collar_in_bot[i + 1], collar_in_bot[i]], "coat", c_skin)

    # Crisp shirt V-front & loosened brick-red detective tie inside the coat collar
    body.hull(
        [
            (0.0, 0.770, 0.154),
            (0.056, 0.918, 0.116),
            (-0.056, 0.918, 0.116),
            (0.0, 0.855, 0.156),
            (0.0, 0.855, 0.120),
        ],
        "shirt",
        "chest",
    )
    add_tube(
        body,
        [(0.0, 0.912, 0.125), (0.004, 0.855, 0.155), (0.008, 0.785, 0.160)],
        [(0.016, 0.008), (0.020, 0.007), (0.014, 0.006)],
        6,
        "tie",
        "chest",
    )

    # Wide double-breasted coat lapels & storm flap
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.018, 0.765, 0.156),
                (sx * 0.072, 0.915, 0.126),
                (sx * 0.152, 0.862, 0.146),
                (sx * 0.105, 0.772, 0.162),
                (sx * 0.018, 0.765, 0.138),
                (sx * 0.140, 0.860, 0.128),
            ],
            "coat-shade",
            "chest",
        )
        # Shoulder epaulet straps (classic detective trench detail)
        add_tube(
            body,
            [(sx * 0.125, 0.892, 0.005), (sx * 0.212, 0.870, 0.002)],
            [(0.020, 0.007), (0.022, 0.007)],
            6,
            "coat-shade",
            "chest",
            smooth=False,
        )

    # Double-breasted dark buttons (2 columns x 4 rows!)
    for by, bz in ((0.730, 0.156), (0.655, 0.148), (0.505, 0.156), (0.375, 0.166)):
        for sx in (-1, 1):
            add_ellipsoid(
                body,
                (sx * 0.056, by, bz),
                (0.013, 0.013, 0.007),
                "buttons",
                rigid_skin_at(coat_skin, (sx * 0.056, by, bz)),
                rings_v=5,
                sides=8,
            )

    # Belted trench waist strap + brass buckle + hanging belt tail!
    belt_pts = [(0.178 * math.cos(a), 0.595, 0.142 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    add_tube(body, belt_pts + [belt_pts[0]], [0.018] * 21, 6, "coat-shade", coat_skin, cap_start=False, cap_end=False)
    b_skin = rigid_skin_at(coat_skin, (0.0, 0.595, 0.152))
    for bx in (-0.024, 0.024):
        add_tube(body, [(bx, 0.572, 0.152), (bx, 0.618, 0.152)], [0.006, 0.006], 4, "brass", b_skin, smooth=False)
    for by in (0.572, 0.618):
        add_tube(body, [(-0.024, by, 0.152), (0.024, by, 0.152)], [0.006, 0.006], 4, "brass", b_skin, smooth=False)
    # Loose dangling trench-coat belt tail on his right-front
    add_tube(
        body,
        [(-0.080, 0.585, 0.145), (-0.115, 0.495, 0.162), (-0.135, 0.405, 0.174)],
        [(0.018, 0.006), (0.018, 0.006), (0.014, 0.005)],
        6,
        "coat-shade",
        coat_skin,
        smooth=False,
    )

    # Big front patch pockets on both hips (left pocket +X holds little woodlouse STONE!)
    for sx in (-1, 1):
        px = sx * 0.126
        pz = 0.136
        p_pts = [
            (px + dx, 0.462 + dy, pz + dz)
            for dx in (-0.048, 0.048)
            for dy in (-0.062, 0.046)
            for dz in (-0.012, 0.022)
        ]
        body.hull(p_pts, "coat-shade", "hips")

    # LITTLE WOODLOUSE "STONE" curled snugly inside Starchy's left front pocket (+X, y~0.52)!
    # Uses 'stone-shell', 'stone-ridge', 'stone-eye' (NEVER 'eyes'/'pupils'!)
    sc = Vector((0.126, 0.520, 0.152))
    # Curled pill-bug / woodlouse body arc peeking cheerfully over the pocket edge
    add_ellipsoid(body, (sc.x, sc.y, sc.z), (0.036, 0.026, 0.028), "stone-shell", "hips", rings_v=6, sides=10, rot_xyz=(14.0, 18.0, 0.0))
    # Segmented armored woodlouse carapace ridges!
    for seg_dx in (-0.020, -0.006, 0.008, 0.020):
        add_ellipsoid(
            body,
            (sc.x + seg_dx, sc.y + 0.004 - abs(seg_dx) * 0.25, sc.z + 0.004),
            (0.006, 0.025, 0.027),
            "stone-ridge",
            "hips",
            rings_v=5,
            sides=8,
            rot_xyz=(14.0, 18.0, 0.0),
        )
    # Tiny beady stone-eyes & cute little woodlouse antennae peeking out the front of Stone!
    for side_e in (-1, 1):
        add_ellipsoid(
            body,
            (sc.x + side_e * 0.011, sc.y + 0.006, sc.z + 0.027),
            (0.0045, 0.0045, 0.004),
            "stone-eye",
            "hips",
            rings_v=4,
            sides=6,
        )
        add_tube(
            body,
            [
                (sc.x + side_e * 0.009, sc.y + 0.014, sc.z + 0.024),
                (sc.x + side_e * 0.020, sc.y + 0.028, sc.z + 0.036),
                (sc.x + side_e * 0.028, sc.y + 0.024, sc.z + 0.044),
            ],
            [0.003, 0.0025, 0.0018],
            5,
            "stone-ridge",
            "hips",
        )


def build_potato_head_and_trilby(body: Body) -> None:
    """Lumpy brown potato head with organic potato bumps & recessed skin dimples, dry unfazed
    noir detective eyes/brows, and a classic tilted slate trilby hat."""
    head_skin = blend((0.88, "chest"), (0.93, "neck"), (0.98, "head"), soft=0.04)

    # Organic slightly asymmetric lumpy russet potato head!
    # Profile: (y, rx, rz, x_off, z_off)
    potato_profile = [
        (0.900, 0.088, 0.084, 0.000, 0.006),
        (0.950, 0.118, 0.114, 0.004, 0.012),   # plump lumpy lower potato jaw
        (1.015, 0.126, 0.122, -0.003, 0.016),  # wide potato cheeks
        (1.080, 0.116, 0.114, 0.005, 0.014),   # slightly lumpy temple
        (1.135, 0.098, 0.098, 0.002, 0.008),   # crown tucked into trilby
        (1.170, 0.068, 0.068, 0.000, 0.004),
    ]
    segs = 18
    rings = []
    for idx, (y, rx, rz, xo, zo) in enumerate(potato_profile):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            # Subtle organic potato lumpiness (keep face front clean so eyes read crisply!)
            lump = 1.0 + 0.045 * math.sin(3.0 * a + idx * 0.7) * (1.0 - 0.65 * max(0.0, math.sin(a)))
            ring.append((xo + rx * lump * math.cos(a), y, zo + rz * lump * math.sin(a)))
        rings.append(ring)
    add_loft(body, rings, "potato", head_skin, smooth=True)

    # Characteristic potato skin "eyes" / dimples & lumpy cheek ridge
    dimples = [
        (0.096, 1.010, 0.072, 0.016, 0.011, 0.012),
        (-0.104, 0.985, 0.062, 0.018, 0.012, 0.012),
        (0.088, 0.960, -0.065, 0.018, 0.014, 0.012),
        (-0.082, 1.052, -0.078, 0.016, 0.012, 0.012),
        (0.036, 0.956, 0.116, 0.011, 0.007, 0.008),
    ]
    for x, y, z, rx, ry, rz in dimples:
        add_ellipsoid(body, (x, y, z), (rx, ry, rz), "potato-spot", "head", rings_v=5, sides=8)

    # Dry, unfazed noir detective face (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.032, 0.125
        add_ellipsoid(body, (ex, ey, ez), (0.022, 0.020, 0.012), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, sx * 14.0, 0.0))
        add_ellipsoid(body, (ex + sx * 0.003, ey - 0.002, ez + 0.010), (0.010, 0.010, 0.006), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.005, ey + 0.004, ez + 0.014), (0.004, 0.004, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        # Heavy flat unfazed noir eyelid covering upper half
        add_ellipsoid(body, (ex, ey + 0.011, ez + 0.004), (0.025, 0.012, 0.014), "eyelids", "head", rings_v=5, sides=10, rot_xyz=(0.0, sx * 14.0, 0.0))
        # Dry flat detective brow
        add_tube(
            body,
            [(sx * 0.018, 1.058, 0.129), (sx * 0.046, 1.062, 0.125), (sx * 0.072, 1.056, 0.114)],
            [0.005, 0.006, 0.0045],
            6,
            "brows",
            "head",
        )

    # Small knobby potato nose & dry deadpan slight-smirk line
    add_ellipsoid(body, (0.0, 1.002, 0.138), (0.018, 0.014, 0.015), "potato", "head", rings_v=5, sides=8)
    add_tube(
        body,
        [(-0.032, 0.974, 0.126), (-0.008, 0.972, 0.134), (0.022, 0.974, 0.130), (0.040, 0.979, 0.122)],
        [0.004, 0.005, 0.005, 0.0035],
        5,
        "mouth",
        "head",
    )

    # CLASSIC NOIR DETECTIVE TRILBY HAT tilted jauntily slightly down over his right brow!
    tx, ty, tz = math.radians(7.0), 0.0, math.radians(-6.0)
    cx_, sx_ = math.cos(tx), math.sin(tx)
    cz_, sz_ = math.cos(tz), math.sin(tz)
    hat_c = Vector((0.006, 1.115, 0.010))

    def hat_pt(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * cz_ - ly * sz_
        y1 = lx * sz_ + ly * cz_
        y2 = y1 * cx_ - lz * sx_
        z2 = y1 * sx_ + lz * cx_
        return (hat_c.x + x1, hat_c.y + y2, hat_c.z + z2)

    # Sculpted curved trilby brim (dips in front, snaps smartly up in back!)
    segs_h = 20
    brim_in_b = []
    brim_out_b = []
    brim_out_t = []
    brim_in_t = []
    for i in range(segs_h):
        a = 2.0 * math.pi * i / segs_h
        ca, sa = math.cos(a), math.sin(a)
        # Snap brim: dipped front (+Z: sa > 0), curled up back (-Z: sa < 0)
        brim_y = -0.020 * sa + 0.014 * (sa ** 2)
        brim_in_b.append(hat_pt(0.106 * ca, -0.004, 0.118 * sa))
        brim_out_b.append(hat_pt(0.168 * ca, brim_y - 0.008, 0.186 * sa))
        brim_out_t.append(hat_pt(0.168 * ca, brim_y + 0.004, 0.186 * sa))
        brim_in_t.append(hat_pt(0.106 * ca, 0.006, 0.118 * sa))
    add_loft(body, [brim_in_b, brim_out_b, brim_out_t, brim_in_t], "trilby", "head", cap_start=False, cap_end=False, smooth=True)

    # Pinched noir trilby crown with dark ribbon hatband
    crown_levels = [
        (0.002, 0.110, 0.122, 0.0),   # base
        (0.030, 0.112, 0.124, 0.0),   # top of dark hatband
        (0.075, 0.102, 0.116, 0.12),  # mid crown with front side-pinch
        (0.115, 0.084, 0.098, 0.22),  # upper pinched crown ridge
        (0.126, 0.056, 0.072, 0.18),  # slight center crease top
    ]
    c_rings = []
    for ly, rx, rz, pinch in crown_levels:
        ring = []
        for i in range(segs_h):
            a = 2.0 * math.pi * i / segs_h
            ca, sa = math.cos(a), math.sin(a)
            # Classic detective trilby front pinch!
            p_factor = 1.0 - pinch * max(0.0, sa) * (abs(ca) ** 0.8)
            # Slight center crease along top
            y_crease = -0.012 * (1.0 - abs(ca)) if ly > 0.118 else 0.0
            ring.append(hat_pt(rx * p_factor * ca, ly + y_crease, rz * sa))
        c_rings.append(ring)
    add_loft(body, c_rings, "trilby", "head", cap_start=False, cap_end=True, smooth=True, row_parts={0: "hatband"})

    # Tiny cream detective card tucked into the left side of the trilby hatband!
    card_pts = [
        hat_pt(0.110 + dx, 0.022 + dy, 0.032 + dz)
        for dx in (-0.004, 0.006)
        for dy in (-0.014, 0.024)
        for dz in (-0.022, 0.022)
    ]
    body.hull(card_pts, "shirt", "head")


def build_arms_and_notebook(body: Body) -> None:
    """Oversized drooping trench-coat sleeves with wide cuffs, small potato hands peeking out,
    and a detective's notebook & stubby pencil in his right hand."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Oversized trench-coat shoulder & wide sleeve
        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.010 * sx, 0.004, 0.0))),
            (0.058, 0.056, 0.058),
            "coat",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
        )
        cuff = el.lerp(wr, 0.78)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr)],
            [0.054, 0.050, 0.048, 0.052, 0.048],
            8,
            "coat",
            arm_skin,
            row_parts={3: "coat-shade"},
        )
        # Small russet potato nub hand peeking out of the comically wide coat sleeve!
        palm = wr.lerp(tip, 0.45)
        add_ellipsoid(body, tuple(palm), (0.026, 0.024, 0.032), "potato", h_b, rings_v=5, sides=8)

        # RIGHT HAND (-X): Detective's notebook & stubby pencil!
        if side == "r":
            nc = tip + Vector((-0.005, 0.005, 0.040))
            u = Vector((0.20, 0.78, 0.59)).normalized()
            w = Vector((0.35, -0.62, 0.70)).normalized()
            v = w.cross(u).normalized()
            w = u.cross(v).normalized()

            def nb_pt(lu: float, lv: float, lw: float) -> Point:
                p = nc + u * lu + v * lv + w * lw
                return (p.x, p.y, p.z)

            # Dark leather notebook cover
            cover_pts = [
                nb_pt(su * 0.068, sv * 0.048, sw * 0.010)
                for su in (-1, 1)
                for sv in (-1, 1)
                for sw in (-1, 1)
            ]
            body.hull(cover_pts, "hatband", h_b)
            # Cream pages proud on top face
            page_pts = [
                nb_pt(su * 0.062, sv * 0.042, lw)
                for su in (-1, 1)
                for sv in (-1, 1)
                for lw in (0.008, 0.015)
            ]
            body.hull(page_pts, "shirt", h_b)
            # Spiral wire binding along top edge
            add_tube(body, [nb_pt(0.068, -0.042, 0.012), nb_pt(0.068, 0.042, 0.012)], [0.005, 0.005], 6, "buttons", h_b)
            # Stubby detective's yellow pencil resting diagonally across the notebook!
            add_tube(
                body,
                [nb_pt(-0.045, -0.035, 0.022), nb_pt(0.048, 0.026, 0.024)],
                [0.0055, 0.0055],
                6,
                "pencil",
                h_b,
            )
            add_tube(
                body,
                [nb_pt(0.048, 0.026, 0.024), nb_pt(0.064, 0.036, 0.024)],
                [0.005, 0.0015],
                5,
                "hatband",
                h_b,
            )


def build_legs_and_brogues(body: Body) -> None:
    """Short stubby trouser legs and brown leather detective brogues peeking out below the
    oversized trench coat, planted cleanly at y = 0."""
    for side, sx in SIDES.items():
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.04)

        add_tube(
            body,
            [tuple(hip), tuple(knee), tuple(ankle + Vector((0.0, 0.015, 0.0)))],
            [0.046, 0.038, 0.034],
            8,
            "hatband",
            leg_skin,
        )

        fx = ankle.x
        # Sole flush on y = 0.0
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.018)
            for w, z in ((0.034, -0.046), (0.040, 0.018), (0.040, 0.082), (0.024, 0.128))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sole", ft_b)
        # Polished brown brogue upper
        shoe_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.034, 0.016, -0.042),
                (0.040, 0.016, 0.080),
                (0.022, 0.016, 0.125),
                (0.034, 0.088, -0.034),
                (0.036, 0.088, 0.034),
                (0.035, 0.056, 0.082),
                (0.018, 0.040, 0.120),
            )
            for s in (-1, 1)
        ]
        body.hull(shoe_pts, "shoes", ft_b)
        # Tiny lace ticks (shop-owner detail!)
        for ly, lz in ((0.072, 0.048), (0.062, 0.064)):
            add_tube(body, [(fx - 0.014, ly, lz), (fx + 0.014, ly, lz)], [0.0035, 0.0035], 4, "shirt", ft_b)


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_trench_coat_and_stone(body)
    build_potato_head_and_trilby(body)
    build_arms_and_notebook(body)
    build_legs_and_brogues(body)

    rig = armature("starchy-rig", BIPED)
    mesh_obj = body.finish("starchy", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=0.72, knee=0.75, waddle=4.2, head=(2.0, -5.0, -2.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Starchy.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
