"""Starchy (#342), the potato half of private detectives Starchy & Husk (Act 3 lead):
a lumpy, organically tapered russet-brown potato with recessed potato-skin eye dimples, a
sculpted brow ridge and an unfazed half-lidded noir expression, wearing a jaunty tilted slate
trilby hat with tucked detective card and a comically oversized double-breasted noir trench coat
with upturned lined storm collar, right-chest gun flap, back rain yoke, belted cuffs, brass
buckle and hugged welt pockets, gripping a flip-top detective's notebook and pencil in his right
hand while his tiny segmented woodlouse pal Stone curls up peeking out of his left front pocket.
About 1.24 m tall.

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
    "coat-shade": "#9E8B70",    # trench-coat belt, storm flap, cuffs & pocket trim
    "coat-lining": "#5A4B44",   # dark warm coat collar interior, cuff lining & brogue cap
    "shirt": "#D9CDB4",         # STYLE.md Flyer paper: shirt collar & notebook pages
    "tie": "#6E4038",           # STYLE.md Brick: loosened noir detective tie
    "trilby": "#4A464E",        # STYLE.md Kerb: muted slate-grey noir trilby
    "hatband": "#26272E",       # STYLE.md Slot: dark trilby ribbon, trousers & notebook cover
    "buttons": "#3A3C46",       # STYLE.md Slot edge: double-breasted coat buttons & spiral wire
    "brass": "#E3C58A",         # STYLE.md Sign gold: trench-coat belt buckle, cuff buckles & ferrule
    "pencil": "#C99A54",        # STYLE.md Lamp amber: detective's stubby hexagonal pencil
    "shoes": "#5A332D",         # STYLE.md Brick shade: polished brown leather brogues
    "sole": "#1C1D22",          # STYLE.md UI ground: shoe sole & heel
    "stone-shell": "#6E6A82",   # woodlouse Stone's segmented slate-violet carapace
    "stone-ridge": "#4A4A5E",   # STYLE.md Skyline: Stone's carapace segment bands & antennae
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
        (0.072, 0.420, -0.004),  # hip
        (0.074, 0.245, 0.010),   # knee
        (0.076, 0.068, -0.006),  # ankle
        (0.076, 0.018, 0.118),   # brogue toe
    ),
    back=(0.0, 0.740, -0.160),
    hand=(0.200, 0.510, 0.135),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def coat_skirt_skin(p: Vector) -> dict[str, float]:
    """Trench-coat skinning: upper coat follows spine/chest, while the lower coat skirt below
    the belt drapes naturally over the thighs and knees on the front & sides so sitting (`sit`)
    and striding (`walk`) never let legs or boots poke through the coat."""
    y = p.y
    if y >= 0.49:
        return blend((0.0, "hips"), (0.56, "spine"), (0.74, "chest"), soft=0.06)(p)

    # How strongly the lower coat follows legs: strongest on front/sides, softer in back
    front = smoothstep(-0.08, 0.05, p.z)
    leg_drop = smoothstep(0.49, 0.30, y)
    follow = leg_drop * (0.28 + 0.68 * front)

    # Below knee height (y = 0.25), gradually hand front skirt from thigh to shin so the hem
    # bends downward over seated knees instead of jutting straight out horizontally
    shin_share = smoothstep(0.27, 0.18, y) * (0.20 + 0.65 * front)

    # Split smoothly left/right across x = 0 while keeping the hem smooth with no center pinch
    side_l = smoothstep(-0.10, 0.10, p.x)
    side_r = 1.0 - side_l

    w: dict[str, float] = {"hips": max(0.02, 1.0 - follow)}
    if shin_share < 0.05:
        if side_l > 1e-4:
            w["thigh_l"] = follow * side_l
        if side_r > 1e-4:
            w["thigh_r"] = follow * side_r
    else:
        # Smooth thigh-to-shin handover across both legs (top-4 clamp in _assign_part_and_skin keeps ≤4)
        w["thigh_l"] = follow * (1.0 - shin_share) * side_l
        w["thigh_r"] = follow * (1.0 - shin_share) * side_r
        w["shin_l"] = follow * shin_share * side_l
        w["shin_r"] = follow * shin_share * side_r
    return w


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
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, smooth=smooth)


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_trench_coat_and_stone(body: Body) -> None:
    """Oversized double-breasted noir detective trench coat with continuous lined upturned storm
    collar, right-chest gun flap, back rain yoke, double buttons, tied belt with brass buckle,
    hugged curved hip pockets, and little woodlouse Stone curled snugly inside his left pocket."""
    # Sweeping oversized trench coat from low hem (y=0.165) up to drooping shoulders (y=0.916).
    # Clean convex rings ensure razor-crisp two-tone toon shading with zero concave normal blotches.
    coat_profile = [
        (0.165, 0.236, 0.178, -0.184),  # wide sweeping hem
        (0.245, 0.226, 0.170, -0.174),  # knee-level bend ring (for clean sit drape!)
        (0.340, 0.212, 0.162, -0.164),  # mid-thigh ring
        (0.445, 0.198, 0.154, -0.154),  # hip / pocket level
        (0.540, 0.182, 0.144, -0.144),  # lower waist
        (0.595, 0.172, 0.136, -0.136),  # belted waist cinch
        (0.730, 0.204, 0.154, -0.148),  # generous chest
        (0.865, 0.216, 0.142, -0.140),  # comically too-big shoulders
        (0.916, 0.148, 0.106, -0.104),  # collar base
    ]
    segs = 20
    rings = [
        [
            (hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a))
            for a in (2.0 * math.pi * i / segs for i in range(segs))
        ]
        for y, hw, fz, bz in coat_profile
    ]
    add_loft(body, rings, "coat", coat_skirt_skin, smooth=True)

    # Dark inner hem lining lip peeking just underneath the coat hem so it has real fabric weight
    hem_out = [(0.232 * math.cos(a), 0.162, (0.174 if math.sin(a) >= 0 else 0.180) * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    hem_in = [(0.208 * math.cos(a), 0.178, (0.152 if math.sin(a) >= 0 else 0.158) * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    add_loft(body, [hem_out, hem_in], "coat-lining", coat_skirt_skin, cap_start=False, cap_end=False, smooth=False)

    # Continuous thick upturned noir storm collar with dark inner lining!
    n_c = 15
    c_out_b, c_out_t, c_in_t, c_in_b = [], [], [], []
    for i in range(n_c):
        # Arc from front-right (+50 deg) around back (180 deg) to front-left (310 deg)
        ang = math.radians(50.0 + (260.0 * i / (n_c - 1)))
        sa, ca = math.sin(ang), math.cos(ang)
        y_top = 1.008 - 0.028 * max(0.0, ca)
        c_out_b.append((0.154 * sa, 0.902, 0.116 * ca))
        c_out_t.append((0.176 * sa, y_top, 0.138 * ca))
        c_in_t.append((0.160 * sa, y_top - 0.002, 0.122 * ca))
        c_in_b.append((0.138 * sa, 0.906, 0.102 * ca))
    c_skin = blend((0.86, "chest"), (0.94, "neck"), soft=0.04)
    # Build continuous collar strip around the arc (outer khaki, top bevel khaki, inner dark lining)
    collar_rings = []
    for i in range(n_c):
        collar_rings.append([c_out_b[i], c_out_t[i], c_in_t[i], c_in_b[i]])
    # Loft along the collar arc using 4-point cross-sections; assign inner faces to coat-lining
    bm = body.bm
    bm_c = [[bm.verts.new(blender(p)) for p in r] for r in collar_rings]
    outer_faces, inner_faces = [], []
    for i in range(n_c - 1):
        r0, r1 = bm_c[i], bm_c[i + 1]
        for k, target in ((0, outer_faces), (1, outer_faces), (2, inner_faces), (3, inner_faces)):
            kn = (k + 1) % 4
            target.append(bm.faces.new((r0[k], r1[k], r1[kn], r0[kn])))
    # End caps on front left & right collar tips
    outer_faces.append(bm.faces.new((bm_c[0][0], bm_c[0][3], bm_c[0][2], bm_c[0][1])))
    outer_faces.append(bm.faces.new((bm_c[-1][0], bm_c[-1][1], bm_c[-1][2], bm_c[-1][3])))
    bmesh.ops.recalc_face_normals(bm, faces=outer_faces + inner_faces)
    _assign_part_and_skin(body, outer_faces, "coat", c_skin, smooth=True, recalc_normals=False)
    _assign_part_and_skin(body, inner_faces, "coat-lining", c_skin, smooth=True, recalc_normals=False)

    # Crisp shirt V-front, collar tips & loosened brick-red detective tie with knot
    body.hull(
        [
            (0.0, 0.768, 0.155),
            (0.058, 0.916, 0.116),
            (-0.058, 0.916, 0.116),
            (0.0, 0.855, 0.158),
            (0.0, 0.855, 0.120),
        ],
        "shirt",
        "chest",
    )
    # Shirt collar wings tucked under tie knot
    for sx in (-1, 1):
        body.hull(
            [
                (sx * 0.014, 0.912, 0.122),
                (sx * 0.052, 0.914, 0.116),
                (sx * 0.044, 0.880, 0.146),
                (sx * 0.012, 0.892, 0.144),
                (sx * 0.014, 0.906, 0.110),
            ],
            "shirt",
            "chest",
        )
    # Tie knot + slightly skewed noir detective tie blade
    body.hull(
        [
            (-0.017, 0.910, 0.128),
            (0.017, 0.910, 0.128),
            (0.012, 0.882, 0.152),
            (-0.012, 0.882, 0.152),
            (0.0, 0.898, 0.122),
        ],
        "tie",
        "chest",
    )
    add_tube(
        body,
        [(0.0, 0.890, 0.146), (0.005, 0.842, 0.159), (0.010, 0.778, 0.162)],
        [(0.015, 0.007), (0.021, 0.007), (0.014, 0.005)],
        6,
        "tie",
        "chest",
        smooth=False,
    )

    # Wide notched double-breasted coat lapels + classic RIGHT-CHEST STORM GUN FLAP!
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.016, 0.760, 0.158),
                (sx * 0.070, 0.912, 0.126),
                (sx * 0.158, 0.860, 0.148),
                (sx * 0.110, 0.768, 0.165),
                (sx * 0.016, 0.760, 0.138),
                (sx * 0.142, 0.858, 0.128),
            ],
            "coat-shade",
            "chest",
        )
        # Shoulder epaulet straps with small dark buttons
        add_tube(
            body,
            [(sx * 0.118, 0.896, 0.006), (sx * 0.214, 0.870, 0.002)],
            [(0.021, 0.007), (0.023, 0.007)],
            6,
            "coat-shade",
            "chest",
            smooth=False,
        )
        add_ellipsoid(body, (sx * 0.130, 0.900, 0.008), (0.009, 0.007, 0.009), "buttons", "chest", rings_v=4, sides=6)

    # Classic noir detective storm gun-flap across upper right chest (-X)
    body.hull(
        [
            (-0.048, 0.878, 0.144),
            (-0.174, 0.868, 0.128),
            (-0.186, 0.742, 0.136),
            (-0.056, 0.718, 0.164),
            (-0.048, 0.878, 0.126),
            (-0.174, 0.868, 0.112),
            (-0.186, 0.742, 0.120),
            (-0.056, 0.718, 0.146),
        ],
        "coat-shade",
        "chest",
    )

    # Classic trench-coat BACK RAIN YOKE (storm shield cape cleanly proud of back shoulders!)
    yoke_top_out, yoke_bot_out, yoke_top_in, yoke_bot_in = [], [], [], []
    for i in range(11):
        ang = math.radians(122.0 + 116.0 * i / 10.0)  # cleanly across the back (-Z)
        sa, ca = math.sin(ang), math.cos(ang)
        dip = 0.026 * (1.0 - abs(sa))
        yoke_top_out.append((0.226 * sa, 0.880, 0.152 * ca))
        yoke_bot_out.append((0.218 * sa, 0.722 - dip, 0.164 * ca))
        yoke_top_in.append((0.204 * sa, 0.880, 0.136 * ca))
        yoke_bot_in.append((0.196 * sa, 0.722 - dip, 0.148 * ca))
    yoke_rings = [
        [yoke_top_out[i], yoke_bot_out[i], yoke_bot_in[i], yoke_top_in[i]]
        for i in range(11)
    ]
    add_loft(body, yoke_rings, "coat-shade", "chest", cap_start=True, cap_end=True, smooth=True)
    # Center back vent seam ridge below waist
    add_tube(
        body,
        [(0.0, 0.565, -0.142), (0.0, 0.365, -0.168), (0.0, 0.178, -0.186)],
        [(0.012, 0.006), (0.014, 0.006), (0.016, 0.006)],
        4,
        "coat-shade",
        coat_skirt_skin,
        smooth=False,
    )

    # Double-breasted dark buttons (2 crisp columns x 4 rows!)
    for by, bz in ((0.728, 0.158), (0.654, 0.148), (0.506, 0.154), (0.390, 0.166)):
        for sx in (-1, 1):
            add_ellipsoid(
                body,
                (sx * 0.056, by, bz),
                (0.013, 0.013, 0.007),
                "buttons",
                rigid_skin_at(coat_skirt_skin, (sx * 0.056, by, bz)),
                rings_v=4,
                sides=8,
            )

    # Belted trench waist strap + belt loops + chamfered brass buckle with pin + draped belt tail
    belt_pts = [(0.178 * math.cos(a), 0.595, 0.142 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    add_tube(body, belt_pts + [belt_pts[0]], [(0.010, 0.020)] * 21, 6, "coat-shade", coat_skirt_skin, cap_start=False, cap_end=False, smooth=False)
    for ang_deg in (40, 140, 220, 320):
        a = math.radians(ang_deg)
        lx, lz = 0.184 * math.cos(a), 0.148 * math.sin(a)
        add_tube(body, [(lx, 0.568, lz), (lx, 0.622, lz)], [0.007, 0.007], 4, "coat", rigid_skin_at(coat_skirt_skin, (lx, 0.595, lz)), smooth=False)
    b_skin = rigid_skin_at(coat_skirt_skin, (0.0, 0.595, 0.154))
    for bx in (-0.025, 0.025):
        add_tube(body, [(bx, 0.571, 0.154), (bx, 0.619, 0.154)], [0.006, 0.006], 4, "brass", b_skin, smooth=False)
    for by in (0.571, 0.619):
        add_tube(body, [(-0.025, by, 0.154), (0.025, by, 0.154)], [0.006, 0.006], 4, "brass", b_skin, smooth=False)
    # Buckle prong pin
    add_tube(body, [(0.022, 0.595, 0.156), (-0.012, 0.595, 0.158)], [0.0035, 0.003], 4, "brass", b_skin, smooth=False)
    # Loose dangling trench-coat belt tail hugging front-right hip
    add_tube(
        body,
        [(-0.072, 0.585, 0.142), (-0.104, 0.500, 0.156), (-0.122, 0.410, 0.165)],
        [(0.018, 0.006), (0.018, 0.006), (0.013, 0.005)],
        6,
        "coat-shade",
        coat_skirt_skin,
        smooth=False,
    )

    # Curved, flush-hugged angled trench-coat welt/flap pockets (NOT floating boxes!)
    for sx in (-1, 1):
        # Curve pocket cleanly along front-side coat circumference around 20..46 deg from +Z
        a_in = math.radians(sx * 20.0)
        a_mid = math.radians(sx * 33.0)
        a_out = math.radians(sx * 46.0)
        p_skin = rigid_skin_at(coat_skirt_skin, (0.202 * math.sin(a_mid), 0.462, 0.158 * math.cos(a_mid)))
        pouch_rings = []
        for y, rx_off, rz_off in ((0.408, 0.211, 0.164), (0.500, 0.199, 0.155)):
            ring = []
            for a in (a_in, a_mid, a_out):
                ring.append((rx_off * math.sin(a), y, rz_off * math.cos(a)))
            for a in (a_out, a_mid, a_in):
                ring.append(((rx_off - 0.016) * math.sin(a), y, (rz_off - 0.016) * math.cos(a)))
            pouch_rings.append(ring)
        add_loft(body, pouch_rings, "coat-shade", p_skin, smooth=False)
        # Crisp angled pocket welt flap along top lip
        flap_lift = 0.008 if sx == 1 else 0.0
        flap_rings = []
        for y, rx_off, rz_off in ((0.488 + flap_lift, 0.208, 0.164), (0.510, 0.200, 0.156)):
            ring = []
            for a in (a_in, a_mid, a_out):
                ring.append(((rx_off + 0.007) * math.sin(a), y, (rz_off + 0.007) * math.cos(a)))
            for a in (a_out, a_mid, a_in):
                ring.append(((rx_off - 0.010) * math.sin(a), y, (rz_off - 0.010) * math.cos(a)))
            flap_rings.append(ring)
        add_loft(body, flap_rings, "coat", p_skin, smooth=False)

    # LITTLE WOODLOUSE "STONE" curled snugly inside Starchy's left front pocket (+X, y~0.516)!
    # Uses 'stone-shell', 'stone-ridge', 'stone-eye' (NEVER 'eyes'/'pupils'!)
    a_st = math.radians(33.0)
    sc = Vector((0.203 * math.sin(a_st), 0.516, 0.161 * math.cos(a_st)))
    st_skin = rigid_skin_at(coat_skirt_skin, tuple(sc))
    # Curled pill-bug / woodlouse carapace arc peeking cheerfully over the pocket lip
    add_ellipsoid(body, (sc.x, sc.y, sc.z), (0.038, 0.028, 0.030), "stone-shell", st_skin, rings_v=6, sides=10, rot_xyz=(12.0, 28.0, 0.0))
    # 5 crisp overlapping segmented woodlouse armor plates
    for seg_i, seg_dx in enumerate((-0.022, -0.011, 0.0, 0.011, 0.022)):
        arch_y = 0.006 - abs(seg_dx) * 0.28
        add_ellipsoid(
            body,
            (sc.x + seg_dx * 0.85, sc.y + arch_y, sc.z + 0.004 - seg_dx * 0.35),
            (0.0055, 0.027, 0.029),
            "stone-ridge" if seg_i % 2 == 0 else "stone-shell",
            st_skin,
            rings_v=5,
            sides=8,
            rot_xyz=(12.0, 28.0, 0.0),
        )
    # Stone's tiny dark eyes & curved segmented woodlouse antennae peeking forward-outward
    for side_e in (-1, 1):
        add_ellipsoid(
            body,
            (sc.x + side_e * 0.010 + 0.012, sc.y + 0.007, sc.z + 0.026 - side_e * 0.004),
            (0.0048, 0.0048, 0.0042),
            "stone-eye",
            st_skin,
            rings_v=4,
            sides=6,
        )
        add_tube(
            body,
            [
                (sc.x + side_e * 0.009 + 0.010, sc.y + 0.016, sc.z + 0.022),
                (sc.x + side_e * 0.020 + 0.016, sc.y + 0.034, sc.z + 0.034),
                (sc.x + side_e * 0.028 + 0.022, sc.y + 0.028, sc.z + 0.044),
            ],
            [0.0032, 0.0026, 0.0018],
            5,
            "stone-ridge",
            st_skin,
        )


def build_potato_head_and_trilby(body: Body) -> None:
    """Organically sculpted, lumpy tapered russet potato head (NOT a cylinder!) with subtle
    cheek/jaw/brow planes, flush recessed potato-skin eye dimples, dry unfazed noir eyes/brows,
    and a classic jaunty tilted slate trilby hat with crisp ribbon bow & detective card."""
    head_skin = blend((0.88, "chest"), (0.93, "neck"), (0.98, "head"), soft=0.04)

    # Organic, plump lumpy russet potato head!
    # Rounded oblong tuber silhouette (fullest at cheeks, subtly tapered chin & crown, gentle
    # potato asymmetry — unmistakably a russet spud, neither a cylinder nor a cone!).
    # Profile: (y, rx, fz, bz, x_off, z_off)
    potato_profile = [
        (0.902, 0.084, 0.082, -0.080, 0.000, 0.006),   # tucked potato base in collar
        (0.946, 0.114, 0.112, -0.106, 0.004, 0.012),   # rounded russet chin / jaw
        (1.000, 0.128, 0.124, -0.116, -0.004, 0.016),  # plump slightly asymmetric cheeks
        (1.052, 0.124, 0.122, -0.114, 0.003, 0.016),   # eye & brow plane
        (1.100, 0.114, 0.114, -0.106, 0.005, 0.012),   # softly rounded temple
        (1.138, 0.096, 0.098, -0.094, 0.002, 0.006),   # crown tucked into trilby
        (1.168, 0.062, 0.064, -0.064, 0.000, 0.002),   # tuber crown cap
    ]
    segs = 20
    rings = []
    for idx, (y, rx, fz, bz, xo, zo) in enumerate(potato_profile):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Gentle organic potato tuber swell on sides/back while keeping front face plane clean
            lump = 1.0 + 0.048 * math.sin(2.0 * a + idx * 0.6) * (1.0 - 0.72 * max(0.0, sa))
            rz = fz if sa >= 0 else -bz
            ring.append((xo + rx * lump * ca, y, zo + rz * lump * sa))
        rings.append(ring)
    add_loft(body, rings, "potato", head_skin, smooth=True)

    # Flush, flat russet potato "eyes" & skin dimple patches (hugging the tuber curve cleanly!)
    dimples = [
        # (x, y, z, rx, ry, rz, rot_xyz)
        (0.114, 1.012, 0.062, 0.017, 0.010, 0.006, (0.0, 58.0, 12.0)),
        (-0.118, 0.986, 0.056, 0.019, 0.011, 0.006, (0.0, -60.0, -10.0)),
        (0.098, 0.964, -0.068, 0.019, 0.012, 0.007, (0.0, 128.0, 8.0)),
        (-0.090, 1.058, -0.078, 0.018, 0.011, 0.007, (0.0, -132.0, -6.0)),
        (0.052, 0.955, 0.114, 0.013, 0.007, 0.005, (14.0, 24.0, -8.0)),
        (-0.072, 1.076, 0.096, 0.014, 0.008, 0.005, (-12.0, -36.0, 10.0)),
    ]
    for x, y, z, rx, ry, rz, rot in dimples:
        add_ellipsoid(body, (x, y, z), (rx, ry, rz), "potato-spot", "head", rings_v=4, sides=8, rot_xyz=rot)

    # Dry, unfazed noir detective face (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.032, 0.130
        yaw = sx * 15.0
        add_ellipsoid(body, (ex, ey, ez), (0.023, 0.020, 0.012), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.003, ey - 0.002, ez + 0.010), (0.010, 0.010, 0.006), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.005, ey + 0.004, ez + 0.014), (0.004, 0.004, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        # Heavy flat unfazed noir eyelid covering upper half
        add_ellipsoid(body, (ex, ey + 0.011, ez + 0.004), (0.026, 0.012, 0.014), "eyelids", "head", rings_v=5, sides=10, rot_xyz=(0.0, yaw, 0.0))
        # Dry flat detective brow (slightly asymmetrical — one raised 3 mm in quiet skepticism!)
        skeptic = 0.004 if sx == 1 else 0.0
        add_tube(
            body,
            [(sx * 0.016, 1.059 + skeptic * 0.5, 0.135), (sx * 0.046, 1.064 + skeptic, 0.130), (sx * 0.074, 1.057, 0.118)],
            [0.005, 0.0065, 0.0045],
            6,
            "brows",
            "head",
        )

    # Angular sculpted potato nose & wry deadpan noir smirk
    body.hull(
        [
            (-0.014, 1.014, 0.134),
            (0.014, 1.014, 0.134),
            (-0.018, 0.996, 0.144),
            (0.018, 0.996, 0.144),
            (0.0, 1.004, 0.158),
            (0.0, 0.992, 0.146),
        ],
        "potato",
        "head",
    )
    add_tube(
        body,
        [(-0.032, 0.974, 0.131), (-0.008, 0.972, 0.139), (0.022, 0.974, 0.135), (0.042, 0.980, 0.126)],
        [0.004, 0.005, 0.005, 0.0035],
        5,
        "mouth",
        "head",
    )

    # CLASSIC NOIR DETECTIVE TRILBY HAT tilted jauntily slightly down over his right brow!
    tx, tz = math.radians(7.5), math.radians(-6.5)
    cx_, sx_ = math.cos(tx), math.sin(tx)
    cz_, sz_ = math.cos(tz), math.sin(tz)
    hat_c = Vector((0.005, 1.112, 0.012))

    def hat_pt(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * cz_ - ly * sz_
        y1 = lx * sz_ + ly * cz_
        y2 = y1 * cx_ - lz * sx_
        z2 = y1 * sx_ + lz * cx_
        return (hat_c.x + x1, hat_c.y + y2, hat_c.z + z2)

    # Sculpted curved snap-brim (dips smartly in front, snaps crisply up in back)
    segs_h = 20
    brim_in_b, brim_out_b, brim_out_t, brim_in_t = [], [], [], []
    for i in range(segs_h):
        a = 2.0 * math.pi * i / segs_h
        ca, sa = math.cos(a), math.sin(a)
        brim_y = -0.024 * sa + 0.016 * (sa ** 2)
        brim_in_b.append(hat_pt(0.102 * ca, -0.005, 0.114 * sa))
        brim_out_b.append(hat_pt(0.170 * ca, brim_y - 0.007, 0.188 * sa))
        brim_out_t.append(hat_pt(0.170 * ca, brim_y + 0.005, 0.188 * sa))
        brim_in_t.append(hat_pt(0.102 * ca, 0.006, 0.114 * sa))
    add_loft(body, [brim_in_b, brim_out_b, brim_out_t, brim_in_t], "trilby", "head", cap_start=False, cap_end=False, smooth=True)

    # Pinched noir trilby crown with dark ribbon hatband & crisp top crease
    crown_levels = [
        (0.002, 0.106, 0.118, 0.0),   # base
        (0.032, 0.109, 0.121, 0.0),   # top of dark hatband
        (0.078, 0.098, 0.114, 0.14),  # mid crown with front side-pinch
        (0.118, 0.080, 0.096, 0.24),  # upper pinched crown ridge
        (0.128, 0.052, 0.070, 0.20),  # center crease top
    ]
    c_rings = []
    for ly, rx, rz, pinch in crown_levels:
        ring = []
        for i in range(segs_h):
            a = 2.0 * math.pi * i / segs_h
            ca, sa = math.cos(a), math.sin(a)
            p_factor = 1.0 - pinch * max(0.0, sa) * (abs(ca) ** 0.8)
            y_crease = -0.014 * (1.0 - abs(ca)) if ly > 0.118 else 0.0
            ring.append(hat_pt(rx * p_factor * ca, ly + y_crease, rz * sa))
        c_rings.append(ring)
    add_loft(body, c_rings, "trilby", "head", cap_start=False, cap_end=True, smooth=True, row_parts={0: "hatband"})

    # Ribbon bow knot + crisp cream detective card tucked jauntily into the left hatband!
    add_ellipsoid(body, hat_pt(0.109, 0.018, 0.010), (0.008, 0.014, 0.020), "hatband", "head", rings_v=4, sides=6)
    card_pts = [
        hat_pt(0.108 + dx, 0.026 + dy, 0.036 + dz)
        for dx in (-0.004, 0.005)
        for dy in (-0.014, 0.028)
        for dz in (-0.022, 0.022)
    ]
    body.hull(card_pts, "shirt", "head")


def build_arms_and_notebook(body: Body) -> None:
    """Oversized drooping trench-coat sleeves with belted storm cuffs, dark cuff lining,
    sculpted potato mitten-hands with distinct thumbs & fingers, and a noir detective's
    flip-top notebook & hexagonal pencil gripped cleanly in his right hand."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Oversized drooping trench-coat shoulder & tapered sleeve
        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.010 * sx, 0.004, 0.0))),
            (0.058, 0.056, 0.058),
            "coat",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
        )
        cuff_top = el.lerp(wr, 0.72)
        cuff_mid = el.lerp(wr, 0.86)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff_top), tuple(cuff_mid), tuple(wr)],
            [0.054, 0.050, 0.047, 0.053, 0.054, 0.049],
            8,
            "coat",
            arm_skin,
            row_parts={3: "coat-shade", 4: "coat-shade"},
        )
        # Dark coat lining recessed inside cuff opening + tiny brass wrist-strap buckle on outer cuff
        add_tube(
            body,
            [tuple(cuff_mid), tuple(wr + (tip - wr).normalized() * 0.004)],
            [0.040, 0.038],
            8,
            "coat-lining",
            f_b,
        )
        buckle_pos = cuff_mid + Vector((sx * 0.052, 0.002, 0.006))
        add_ellipsoid(body, tuple(buckle_pos), (0.006, 0.011, 0.012), "brass", f_b, rings_v=4, sides=6, smooth=False)

        # Sculpted stubby potato hand WITH distinct thumb & curled fingers (NOT a plain ball!)
        hand_dir = (tip - wr).normalized()
        palm = wr.lerp(tip, 0.44)
        add_ellipsoid(body, tuple(palm), (0.026, 0.024, 0.030), "potato", h_b, rings_v=5, sides=8)
        # Distinct articulated thumb on inner side
        thumb_base = palm + Vector((-sx * 0.018, 0.012, 0.008))
        thumb_tip = thumb_base + Vector((-sx * 0.018, 0.010, 0.028))
        add_tube(body, [tuple(thumb_base), tuple(thumb_tip)], [0.011, 0.008], 6, "potato", h_b)
        # Curled mitten finger block tapering cleanly at the fingertips
        f_base = palm + hand_dir * 0.016
        f_mid = palm + hand_dir * 0.036 + Vector((-sx * 0.008, -0.006, 0.006))
        f_tip = palm + hand_dir * 0.048 + Vector((-sx * 0.018, -0.004, 0.002))
        add_tube(body, [tuple(f_base), tuple(f_mid), tuple(f_tip)], [(0.022, 0.013), (0.020, 0.011), (0.014, 0.008)], 6, "potato", h_b)

        # RIGHT HAND (-X): Noir detective's flip-top notebook & stubby hexagonal pencil gripped by hand!
        if side == "r":
            nc = palm + Vector((-0.006, 0.010, 0.052))
            u = Vector((0.20, 0.78, 0.59)).normalized()
            w = Vector((0.35, -0.62, 0.70)).normalized()
            v = w.cross(u).normalized()
            w = u.cross(v).normalized()

            def nb_pt(lu: float, lv: float, lw: float) -> Point:
                p = nc + u * lu + v * lv + w * lw
                return (p.x, p.y, p.z)

            # Dark leather flip-top notebook cover
            cover_pts = [
                nb_pt(su * 0.070, sv * 0.050, sw * 0.009)
                for su in (-1, 1)
                for sv in (-1, 1)
                for sw in (-1, 1)
            ]
            body.hull(cover_pts, "hatband", h_b)
            # Cream pages proud on top face
            page_pts = [
                nb_pt(su * 0.063, sv * 0.043, lw)
                for su in (-1, 1)
                for sv in (-1, 1)
                for lw in (0.007, 0.015)
            ]
            body.hull(page_pts, "shirt", h_b)
            # Spiral wire binding rings along top edge
            for lv in (-0.032, -0.016, 0.0, 0.016, 0.032):
                add_ellipsoid(body, nb_pt(0.069, lv, 0.010), (0.007, 0.003, 0.007), "buttons", h_b, rings_v=4, sides=6)
            # Detective's notes lines etched cleanly across the top page
            for lu_line, lv_end in ((0.036, 0.030), (0.016, 0.022), (-0.004, 0.032)):
                add_tube(body, [nb_pt(lu_line, -0.032, 0.0165), nb_pt(lu_line, lv_end, 0.0165)], [0.0022, 0.0022], 4, "buttons", h_b, smooth=False)
            # Stubby hexagonal detective's pencil resting cleanly across the notebook with brass ferrule & graphite tip
            add_tube(
                body,
                [nb_pt(-0.042, -0.034, 0.021), nb_pt(0.044, 0.024, 0.023)],
                [0.0055, 0.0055],
                6,
                "pencil",
                h_b,
                smooth=False,
            )
            # Brass ferrule & eraser end
            add_tube(
                body,
                [nb_pt(-0.054, -0.042, 0.021), nb_pt(-0.042, -0.034, 0.021)],
                [0.0058, 0.0058],
                6,
                "brass",
                h_b,
                smooth=False,
            )
            add_tube(
                body,
                [nb_pt(-0.063, -0.048, 0.021), nb_pt(-0.054, -0.042, 0.021)],
                [0.0052, 0.0055],
                6,
                "tie",
                h_b,
                smooth=False,
            )
            # Sharpened wood & graphite point
            add_tube(
                body,
                [nb_pt(0.044, 0.024, 0.023), nb_pt(0.062, 0.036, 0.023)],
                [0.0052, 0.0014],
                6,
                "hatband",
                h_b,
                smooth=False,
            )


def build_legs_and_brogues(body: Body) -> None:
    """Short stubby trouser legs and sculpted brown leather detective brogues with heel notch,
    toe-cap, ankle collar and crisp laces, planted cleanly on y = 0."""
    for side, sx in SIDES.items():
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.04)

        add_tube(
            body,
            [tuple(hip), tuple(knee), tuple(ankle + Vector((0.0, 0.015, 0.0)))],
            [0.045, 0.037, 0.033],
            8,
            "hatband",
            leg_skin,
        )

        fx = ankle.x
        # Distinct brogue heel block + front sole with arch notch, resting flush on y = 0.0!
        heel_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.022)
            for w, z in ((0.033, -0.048), (0.036, 0.004))
            for s in (-1, 1)
        ]
        body.hull(heel_pts, "sole", ft_b)
        fore_sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.016)
            for w, z in ((0.036, 0.026), (0.041, 0.082), (0.024, 0.130))
            for s in (-1, 1)
        ]
        body.hull(fore_sole_pts, "sole", ft_b)
        # Raised arch bridge connecting heel & forefoot sole
        arch_pts = [
            (fx + s * w, y, z)
            for y in (0.010, 0.022)
            for w, z in ((0.032, 0.000), (0.034, 0.030))
            for s in (-1, 1)
        ]
        body.hull(arch_pts, "sole", ft_b)

        # Sculpted brown brogue leather upper (tapered ankle collar + rounded vamp + toe)
        shoe_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.033, 0.020, -0.045),
                (0.040, 0.016, 0.082),
                (0.023, 0.016, 0.128),
                (0.033, 0.090, -0.036),
                (0.035, 0.090, 0.030),
                (0.036, 0.058, 0.080),
                (0.018, 0.040, 0.122),
            )
            for s in (-1, 1)
        ]
        body.hull(shoe_pts, "shoes", ft_b)
        # Darker stitched brogue toe-cap accent
        cap_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.039, 0.016, 0.086),
                (0.024, 0.016, 0.130),
                (0.035, 0.056, 0.086),
                (0.018, 0.042, 0.124),
            )
            for s in (-1, 1)
        ]
        body.hull(cap_pts, "coat-lining", ft_b)
        # Crisp laces across instep
        for ly, lz in ((0.078, 0.044), (0.068, 0.060), (0.058, 0.074)):
            add_tube(body, [(fx - 0.015, ly, lz), (fx + 0.015, ly, lz)], [0.0038, 0.0038], 4, "shirt", ft_b, smooth=False)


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
