"""Snoop Hog (#334), the most relaxed pig in Punland (Coach Station): a tall, lanky
dusty-pink pig with a sculpted angular pig jaw, tapered wedge snout, folded triangular ears,
cornrows flowing into a layered beaded braided ponytail, tinted shades pushed casually onto
his forehead above heavy half-lidded chill eyes and a styled goatee, wearing an oversized
slate-blue and gold #20 sports jersey over a cream thermal undershirt, chunky gold chain with
octagonal medallion, baggy charcoal track pants with gold side stripes, sculpted pig-trotter
hands with thumbs, retro cream-and-blue high-top trainers, and a curly pink pig tail.
About 1.66 m tall.

    blender -b --factory-startup --python art/blender/snoop-hog.py -- \\
        --out frontend/public/models/characters/snoop-hog.glb \\
        [--previews docs/screenshots/blender/snoop-hog]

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
    "pig-skin": "#CA9892",      # muted dusky-rose pig skin (STYLE.md: no candy pink!)
    "pig-snout": "#B37A74",     # slightly deeper rosy snout disc & inner ears
    "pig-hoof": "#3A3C46",      # STYLE.md Slot edge: dark trotters & nostrils
    "hair": "#26272E",          # STYLE.md Slot: cornrows, braided ponytail, goatee & frames
    "gold": "#E3C58A",          # STYLE.md Sign gold: jersey trim, chain, braid beads & stripes
    "jersey": "#4F6A8A",        # STYLE.md Hoodie blue: oversized vintage sports jersey
    "jersey-trim": "#E8E4DC",   # STYLE.md UI text: crisp jersey number & high-top upper
    "thermal": "#D9CDB4",       # STYLE.md Flyer paper: relaxed long-sleeve undershirt
    "pants": "#2F2D35",         # STYLE.md Road: baggy laid-back track pants
    "sole": "#1C1D22",          # STYLE.md UI ground: sneaker outsole
    "shades-lens": "#8A7FA8",   # STYLE.md Poster violet: tinted shades pushed up on forehead
    "shades-sheen": "#B8AFD2",  # lens catchlight bar
    "shades-frame": "#26272E",  # pushed-up shades frame
    "eyes": "#E8E4DC",          # ultra-chill half-lidded eyes
    "pupils": "#16161A",        # relaxed pupils
    "eye-shine": "#FFE3A0",     # warm catchlight
    "eyelids": "#B37A74",       # heavy laid-back eyelids
    "brows": "#26272E",         # mellow raised brows
    "mouth": "#2A1C1A",         # cool easy smirk
}

HEIGHT = 1.66

TAIL = [
    (0.0, 0.725, -0.118),
    (0.0, 0.742, -0.184),
    (0.0, 0.778, -0.222),
]

BIPED = Biped(
    spine=(
        (0.0, 0.785, -0.006),  # hips (long lanky legs!)
        (0.0, 0.960, -0.002),  # spine
        (0.0, 1.140, 0.008),   # chest (subtle laid-back slouch)
        (0.0, 1.295, 0.020),   # long thin neck
        (0.0, 1.380, 0.028),   # head
        (0.0, HEIGHT, 0.020),  # crown (top of shades/crown)
    ),
    arm=(
        (0.168, 1.205, 0.006),  # narrow lanky shoulder
        (0.210, 0.965, 0.015),  # long relaxed elbow
        (0.202, 0.745, 0.055),  # long wrist hanging chill
        (0.194, 0.635, 0.082),  # trotter fingertip
    ),
    leg=(
        (0.074, 0.780, -0.006),  # hip
        (0.076, 0.440, 0.016),   # knee
        (0.078, 0.092, -0.006),  # ankle
        (0.078, 0.022, 0.136),   # sneaker toe
    ),
    back=(0.0, 1.095, -0.145),
    ears=((0.088, 1.485, 0.005), (0.148, 1.425, 0.075)),
    tail=tuple(TAIL),
    hand=(0.198, 0.690, 0.068),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def jersey_skin(p: Vector) -> dict[str, float]:
    """Oversized jersey skinning: upper torso follows spine/chest, while the long baggy hem
    below hip level drapes cleanly over the thighs on the front/sides so sitting (`sit`) and
    walking (`walk`) never poke thighs through the jersey."""
    if p.y >= 0.840:
        return TORSO_SKIN(p)
    front = smoothstep(-0.04, 0.04, p.z)
    leg_t = smoothstep(0.840, 0.700, p.y) * (0.12 + 0.84 * front)
    side_l = smoothstep(-0.075, 0.075, p.x)
    side_r = 1.0 - side_l
    w: dict[str, float] = {"hips": max(0.04, 1.0 - leg_t)}
    if side_l > 1e-4:
        w["thigh_l"] = leg_t * side_l
    if side_r > 1e-4:
        w["thigh_r"] = leg_t * side_r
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


def build_oversized_jersey(body: Body) -> None:
    """Baggy oversized vintage slate-blue & gold sports jersey hanging loose past his hips
    over a cream thermal shirt, with chest stripe, flush-hugging number 20, V-neck collar,
    chunky gold chain with octagonal medallion, and curly pink pig tail below the hem."""
    jersey_profile = [
        (0.680, 0.172, 0.126, -0.128),  # long baggy jersey hem hanging past hips
        (0.715, 0.172, 0.125, -0.126),  # gold hem trim band
        (0.785, 0.166, 0.122, -0.122),  # hip flex ring (smooth sit drape!)
        (0.875, 0.158, 0.118, -0.118),  # relaxed waist taper
        (0.990, 0.166, 0.122, -0.118),  # chest
        (1.135, 0.176, 0.120, -0.114),  # dropped relaxed jersey shoulders
        (1.225, 0.160, 0.104, -0.100),  # jersey shoulder yoke
        (1.268, 0.082, 0.072, -0.068),  # cream thermal crew-neck collar
    ]
    segs = 20
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in jersey_profile
    ]
    add_loft(body, rings, "jersey", jersey_skin, cap_start=False, smooth=True, row_parts={0: "gold", 6: "thermal"})
    # Pelvis plug inside jersey at hip level so the hollow hem never reveals a gap from below
    add_ellipsoid(body, (0.0, 0.790, -0.004), (0.145, 0.068, 0.105), "pants", "hips", rings_v=5, sides=12)

    # Bold horizontal gold varsity chest band hugging jersey front & back
    band_r0 = [(0.170 * math.cos(a), 1.032, 0.124 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    band_r1 = [(0.172 * math.cos(a), 1.074, 0.124 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    add_loft(body, [band_r0, band_r1], "gold", "chest", cap_start=False, cap_end=False)

    # Flush-mounted sporty jersey number "20" curving tightly with the chest (NEVER floating!)
    def chest_pt(x: float, y: float) -> Point:
        # Interpolate jersey ellipse at y (~0.875..0.990)
        t = smoothstep(0.875, 0.990, y)
        hw = 0.158 + (0.166 - 0.158) * t
        fz = 0.118 + (0.122 - 0.118) * t
        nx = max(-0.95, min(0.95, x / hw))
        z = fz * math.sqrt(max(0.0, 1.0 - nx * nx)) + 0.004
        return (x, y, z)

    # '0' rectangle frame on left (+X)
    for bx in (0.018, 0.068):
        add_tube(body, [chest_pt(bx, 0.885), chest_pt(bx, 0.940), chest_pt(bx, 0.995)], [(0.007, 0.0035)] * 3, 4, "jersey-trim", TORSO_SKIN, smooth=False)
    for by in (0.885, 0.995):
        add_tube(body, [chest_pt(0.018, by), chest_pt(0.043, by), chest_pt(0.068, by)], [(0.007, 0.0035)] * 3, 4, "jersey-trim", TORSO_SKIN, smooth=False)
    # '2' blocky varsity digit on right (-X)
    segs_2 = [
        (chest_pt(-0.072, 0.995), chest_pt(-0.045, 0.995), chest_pt(-0.018, 0.995)),
        (chest_pt(-0.018, 0.995), chest_pt(-0.018, 0.942)),
        (chest_pt(-0.018, 0.942), chest_pt(-0.045, 0.942), chest_pt(-0.072, 0.942)),
        (chest_pt(-0.072, 0.942), chest_pt(-0.072, 0.885)),
        (chest_pt(-0.072, 0.885), chest_pt(-0.045, 0.885), chest_pt(-0.018, 0.885)),
    ]
    for path in segs_2:
        add_tube(body, path, [(0.007, 0.0035)] * len(path), 4, "jersey-trim", TORSO_SKIN, smooth=False)

    # Jersey V-neck gold trim + chunky hip-hop gold chain & octagonal medallion!
    add_tube(
        body,
        [(-0.074, 1.242, 0.088), (-0.048, 1.182, 0.118), (0.0, 1.132, 0.126), (0.048, 1.182, 0.118), (0.074, 1.242, 0.088)],
        [0.011] * 5,
        6,
        "gold",
        "chest",
    )
    add_tube(
        body,
        [(-0.052, 1.266, 0.072), (-0.036, 1.158, 0.128), (0.0, 1.078, 0.136), (0.036, 1.158, 0.128), (0.052, 1.266, 0.072)],
        [0.007] * 5,
        5,
        "gold",
        TORSO_SKIN,
    )
    med_skin = rigid_skin_at(TORSO_SKIN, (0.0, 1.058, 0.138))
    med_r0 = [(0.029 * math.cos(a), 1.058 + 0.029 * math.sin(a), 0.132) for a in (2 * math.pi * i / 8 for i in range(8))]
    med_r1 = [(0.024 * math.cos(a), 1.058 + 0.024 * math.sin(a), 0.143) for a in (2 * math.pi * i / 8 for i in range(8))]
    add_loft(body, [med_r0, med_r1], "gold", med_skin, smooth=False)
    add_ellipsoid(body, (0.0, 1.058, 0.144), (0.012, 0.012, 0.004), "jersey", med_skin, rings_v=4, sides=6, smooth=False)

    # Cute corkscrew curly pink pig tail emerging cleanly just behind the lower jersey hem!
    tail_skin = blend((0.71, "hips"), (0.74, "tail_1"), (0.77, "tail_2"), axis=1, soft=0.04)
    curl_pts = [
        (0.0, 0.722, -0.122),
        (0.0, 0.735, -0.178),
        (0.026, 0.766, -0.214),
        (0.014, 0.798, -0.194),
        (-0.018, 0.780, -0.178),
        (-0.014, 0.752, -0.212),
        (0.016, 0.762, -0.242),
    ]
    add_tube(body, curl_pts, [0.016, 0.014, 0.013, 0.012, 0.011, 0.0095, 0.006], 6, "pig-skin", tail_skin)


def build_pig_head_braids_and_shades(body: Body) -> None:
    """Charismatic angular dusty-pink pig head with distinct slender neck, defined jawline &
    cheekbones, tapered wedge pig snout with beveled rosy disc & nostrils, angular folded
    triangular pig ears, cornrow ridges flowing into 5 layered beaded braids, chill half-lidded
    eyes, goatee, and bold tinted shades pushed up onto his forehead!"""
    head_skin = blend((1.24, "chest"), (1.30, "neck"), (1.36, "head"), soft=0.04)

    # Slender neck transitioning cleanly into a sculpted pig jaw, wide cheeks & tapered crown!
    # Profile: (y, rx, fz, bz, z_off)
    head_profile = [
        (1.250, 0.056, 0.056, -0.054, 0.010),  # slender neck base
        (1.312, 0.054, 0.058, -0.054, 0.016),  # slim neck under jaw
        (1.345, 0.078, 0.118, -0.072, 0.024),  # crisp angular pig jaw & chin step!
        (1.402, 0.104, 0.128, -0.088, 0.024),  # broad angular pig cheekbones
        (1.462, 0.098, 0.120, -0.092, 0.022),  # brow plane
        (1.526, 0.086, 0.104, -0.086, 0.016),  # forehead under pushed-up shades
        (1.576, 0.062, 0.078, -0.072, 0.008),  # crown
    ]
    segs = 16
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in head_profile
    ]
    add_loft(body, rings, "pig-skin", head_skin, smooth=True)

    # Tapered wedge-shaped pig snout with beveled rosy oval snout disc & recessed dark nostrils!
    snout_levels = [
        (0.114, 0.068, 0.048, 1.412),  # broad snout root blending into cheeks
        (0.158, 0.056, 0.042, 1.416),  # mid snout taper
        (0.196, 0.050, 0.036, 1.418),  # snout rim bevel
        (0.208, 0.044, 0.031, 1.418),  # flat rosy front disc
    ]
    s_rings = []
    for sz, rx, ry, cy in snout_levels:
        s_rings.append([(rx * math.cos(a), cy + ry * math.sin(a), sz) for a in (2 * math.pi * i / 14 for i in range(14))])
    add_loft(body, s_rings, "pig-skin", "head", smooth=True, row_parts={2: "pig-snout"})
    # Rosy front snout cap + twin dark oval nostrils
    add_ellipsoid(body, (0.0, 1.418, 0.205), (0.045, 0.032, 0.006), "pig-snout", "head", rings_v=4, sides=12)
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.017, 1.418, 0.210), (0.009, 0.013, 0.005), "pig-hoof", "head", rings_v=4, sides=6)

    # Cool easy smirk (`mouth`) & styled tapered dark goatee on his sculpted chin!
    add_tube(
        body,
        [(-0.048, 1.374, 0.136), (-0.018, 1.368, 0.158), (0.016, 1.369, 0.158), (0.048, 1.378, 0.136)],
        [0.004, 0.005, 0.005, 0.004],
        5,
        "mouth",
        "head",
    )
    add_tube(
        body,
        [(0.0, 1.356, 0.148), (0.0, 1.324, 0.154), (0.0, 1.294, 0.144)],
        [(0.016, 0.010), (0.012, 0.008), (0.004, 0.003)],
        6,
        "hair",
        "head",
    )

    # Ultra-chill heavy half-lidded eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.056, 1.464, 0.126
        yaw = sx * 22.0
        add_ellipsoid(body, (ex, ey, ez), (0.025, 0.022, 0.013), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.003, ey - 0.003, ez + 0.010), (0.011, 0.011, 0.006), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.005, ey + 0.003, ez + 0.014), (0.0045, 0.0045, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        add_ellipsoid(body, (ex, ey + 0.012, ez + 0.004), (0.028, 0.013, 0.015), "eyelids", "head", rings_v=5, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_tube(
            body,
            [(sx * 0.026, 1.496, 0.132), (sx * 0.058, 1.503, 0.126), (sx * 0.086, 1.494, 0.110)],
            [0.005, 0.006, 0.004],
            5,
            "brows",
            "head",
        )

    # Angular folded-over triangular pig ears (broad faceted flaps, NOT round tubes!)
    for side, sx in SIDES.items():
        eb = f"ear_{side}"
        # Upper ear base rising out & folding crisply forward-downward
        body.hull(
            [
                (sx * 0.076, 1.484, 0.016),
                (sx * 0.078, 1.514, -0.008),
                (sx * 0.134, 1.518, 0.018),
                (sx * 0.126, 1.484, 0.036),
                (sx * 0.086, 1.500, -0.016),
                (sx * 0.138, 1.504, 0.002),
            ],
            "pig-skin",
            eb,
        )
        # Folded triangular forward ear tip (outer dusky-pink plane)
        body.hull(
            [
                (sx * 0.134, 1.518, 0.018),
                (sx * 0.126, 1.484, 0.036),
                (sx * 0.168, 1.466, 0.056),
                (sx * 0.152, 1.412, 0.092),
                (sx * 0.118, 1.448, 0.072),
                (sx * 0.146, 1.472, 0.044),
            ],
            "pig-skin",
            eb,
        )
        # Rosy inner ear underside plane
        body.hull(
            [
                (sx * 0.112, 1.492, 0.030),
                (sx * 0.148, 1.464, 0.056),
                (sx * 0.144, 1.422, 0.084),
                (sx * 0.116, 1.454, 0.068),
                (sx * 0.128, 1.472, 0.052),
            ],
            "pig-snout",
            eb,
        )

    # Sculpted cornrow hair cap with 5 braided scalp ridges + 5 layered beaded braids down his back!
    add_ellipsoid(body, (0.0, 1.536, -0.016), (0.086, 0.068, 0.098), "hair", "head", rings_v=6, sides=12)
    for row_x in (-0.056, -0.028, 0.0, 0.028, 0.056):
        lift = 0.012 * (1.0 - abs(row_x) / 0.07)
        add_tube(
            body,
            [
                (row_x * 0.85, 1.545 + lift * 0.4, 0.068),
                (row_x, 1.592 + lift, 0.008),
                (row_x * 0.92, 1.568 + lift * 0.5, -0.068),
                (row_x * 0.45, 1.460, -0.104),
            ],
            [0.011, 0.013, 0.013, 0.011],
            6,
            "hair",
            "head",
        )
    # Gold ponytail cuff gathering braids at nape
    add_ellipsoid(body, (0.0, 1.450, -0.106), (0.040, 0.028, 0.028), "gold", "head", rings_v=5, sides=8)
    braid_skin = blend((1.06, "chest"), (1.26, "neck"), (1.38, "head"), soft=0.06)
    for bx_off, dz_off, length in (
        (0.0, -0.012, 0.39),
        (0.032, -0.002, 0.35),
        (-0.032, -0.002, 0.35),
        (0.060, 0.010, 0.29),
        (-0.060, 0.010, 0.29),
    ):
        b_pts = [
            (bx_off * 0.35, 1.450, -0.106),
            (bx_off * 0.85, 1.350, -0.136 + dz_off),
            (bx_off * 1.12, 1.245, -0.150 + dz_off),
            (bx_off * 1.22, 1.450 - length, -0.142 + dz_off),
        ]
        add_tube(body, b_pts, [0.015, 0.014, 0.013, 0.0095], 6, "hair", braid_skin)
        tip = Vector(b_pts[-1])
        add_ellipsoid(body, (tip.x, tip.y + 0.030, tip.z), (0.014, 0.013, 0.014), "gold", braid_skin, rings_v=4, sides=6)
        add_ellipsoid(body, (tip.x, tip.y + 0.008, tip.z), (0.012, 0.011, 0.012), "jersey-trim", braid_skin, rings_v=4, sides=6)

    # BOLD TINTED WEST-COAST SUNGLASSES PUSHED UP ON HIS FOREHEAD (reaching HEIGHT = 1.66 m!)
    for sx in (-1, 1):
        lx, ly, lz = sx * 0.046, 1.564, 0.104
        add_ellipsoid(body, (lx, ly, lz), (0.040, 0.025, 0.011), "shades-frame", "head", rings_v=5, sides=10, rot_xyz=(-34.0, sx * 16.0, 0.0))
        add_ellipsoid(body, (lx, ly + 0.002, lz + 0.005), (0.033, 0.019, 0.008), "shades-lens", "head", rings_v=5, sides=10, rot_xyz=(-34.0, sx * 16.0, 0.0))
        add_tube(
            body,
            [(lx - 0.012, ly - 0.005, lz + 0.014), (lx + 0.010, ly + 0.011, lz + 0.011)],
            [0.0045, 0.0045],
            4,
            "shades-sheen",
            "head",
        )
        add_tube(
            body,
            [(sx * 0.084, 1.558, 0.086), (sx * 0.096, 1.535, 0.016), (sx * 0.086, 1.505, -0.058)],
            [0.0065, 0.0055, 0.0045],
            5,
            "shades-frame",
            "head",
        )
    add_tube(body, [(-0.018, 1.572, 0.116), (0.018, 1.572, 0.116)], [0.0065, 0.0065], 5, "shades-frame", "head")


def build_lanky_arms_and_legs(body: Body) -> None:
    """Long lanky arms in cream thermal sleeves with gold cuff/watch and sculpted cloven
    pig-trotter hands (palm + thumb/dewclaw + cloven hooves!), baggy gold-striped track pants,
    and protagonist-grade cream-and-blue retro high-top sneakers resting cleanly on y = 0."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.05)

        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.010 * sx, 0.002, 0.0))),
            (0.054, 0.050, 0.054),
            "jersey",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
        )
        jersey_end = sh.lerp(el, 0.44)
        add_tube(
            body,
            [tuple(sh), tuple(jersey_end)],
            [0.050, 0.048],
            8,
            "jersey",
            u_b,
        )
        # Gold varsity sleeve trim band at bottom of short jersey sleeve
        add_tube(body, [tuple(sh.lerp(el, 0.40)), tuple(sh.lerp(el, 0.46))], [0.050, 0.049], 8, "gold", u_b)

        palm = wr.lerp(tip, 0.34)
        cuff_a = el.lerp(wr, 0.78)
        cuff_b = el.lerp(wr, 0.88)
        add_tube(
            body,
            [tuple(jersey_end), tuple(el), tuple(cuff_a), tuple(cuff_b), tuple(wr), tuple(palm)],
            [0.035, 0.032, 0.031, 0.028, 0.024, 0.023],
            8,
            "thermal",
            arm_skin,
            row_parts={3: "pig-skin", 4: "pig-skin"},
        )
        # Chunky gold watch/bracelet on left wrist (+X)
        if side == "l":
            add_tube(body, [tuple(el.lerp(wr, 0.84)), tuple(wr)], [0.032, 0.032], 8, "gold", f_b, smooth=False)

        # Sculpted pig-trotter hand: contoured palm + distinct inner thumb/dewclaw + beveled cloven hooves!
        add_ellipsoid(body, tuple(palm), (0.028, 0.028, 0.030), "pig-skin", h_b, rings_v=5, sides=8)
        # Inner thumb / dewclaw giving real hand silhouette
        th_root = palm + Vector((-sx * 0.018, 0.002, 0.016))
        th_tip = th_root + Vector((-sx * 0.014, -0.024, 0.024))
        add_tube(body, [tuple(th_root), tuple(th_tip)], [0.011, 0.007], 5, "pig-skin", h_b)
        add_ellipsoid(body, tuple(th_tip), (0.008, 0.009, 0.008), "pig-hoof", h_b, rings_v=4, sides=6, smooth=False)
        # Two sculpted beveled cloven hoof fingers (not tiny sticks!)
        for dx in (-0.013, 0.013):
            f_root = palm + Vector((dx, -0.012, 0.008))
            f_mid = palm.lerp(tip, 0.55) + Vector((dx * 1.1, -0.004, 0.010))
            f_tip = tip + Vector((dx * 1.15, 0.008, 0.006))
            add_tube(body, [tuple(f_root), tuple(f_mid)], [0.013, 0.012], 6, "pig-skin", h_b)
            add_tube(body, [tuple(f_mid), tuple(f_tip)], [(0.012, 0.013), (0.009, 0.011)], 6, "pig-hoof", h_b, smooth=False)

        # Baggy track trousers with crisp gold outer side stripe & subtle ankle bunch!
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.055)

        add_tube(
            body,
            [
                tuple(hip + Vector((0.0, 0.02, 0.0))),
                tuple(hip.lerp(knee, 0.5)),
                tuple(knee),
                tuple(knee.lerp(ankle, 0.65)),
                tuple(ankle + Vector((0.0, 0.048, 0.0))),
                tuple(ankle + Vector((0.0, 0.018, 0.0))),
            ],
            [0.068, 0.062, 0.058, 0.056, 0.058, 0.048],
            8,
            "pants",
            leg_skin,
        )
        # Flush gold athletic stripe running down outer leg
        add_tube(
            body,
            [
                (hip.x + sx * 0.067, hip.y - 0.04, hip.z),
                (knee.x + sx * 0.058, knee.y, knee.z),
                (ankle.x + sx * 0.056, ankle.y + 0.05, ankle.z),
                (ankle.x + sx * 0.048, ankle.y + 0.02, ankle.z),
            ],
            [(0.005, 0.010)] * 4,
            4,
            "gold",
            leg_skin,
            smooth=False,
        )

        # Protagonist-grade retro cream-and-blue high-top sneakers resting flush at y = 0.0!
        fx = ankle.x
        # Chunky vulcanized outsole with distinct heel & toe-bumper cap
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.024)
            for w, z in ((0.039, -0.056), (0.045, 0.016), (0.046, 0.092), (0.030, 0.148))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sole", ft_b)
        # High-top upper with crisp angular vamp & ankle shaft
        shoe_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.038, 0.022, -0.052),
                (0.044, 0.022, 0.090),
                (0.027, 0.022, 0.144),
                (0.038, 0.122, -0.042),
                (0.040, 0.122, 0.034),
                (0.041, 0.064, 0.094),
                (0.023, 0.048, 0.138),
            )
            for s in (-1, 1)
        ]
        body.hull(shoe_pts, "jersey-trim", ft_b)
        # Slate-blue padded ankle collar + raised sneaker tongue + retro gold side chevron!
        add_tube(
            body,
            [(fx - 0.039, 0.116, -0.040), (fx - 0.039, 0.116, 0.034), (fx + 0.039, 0.116, 0.034), (fx + 0.039, 0.116, -0.040), (fx - 0.039, 0.116, -0.040)],
            [0.010] * 5,
            6,
            "jersey",
            ft_b,
        )
        # Sneaker tongue rising slightly proud in front of collar
        body.hull(
            [
                (fx - 0.022, 0.096, 0.034),
                (fx + 0.022, 0.096, 0.034),
                (fx - 0.020, 0.134, 0.046),
                (fx + 0.020, 0.134, 0.046),
                (fx - 0.020, 0.126, 0.032),
                (fx + 0.020, 0.126, 0.032),
            ],
            "jersey",
            ft_b,
        )
        # Retro gold side flash on outer sneaker
        add_tube(
            body,
            [(fx + sx * 0.042, 0.046, -0.026), (fx + sx * 0.044, 0.052, 0.036), (fx + sx * 0.043, 0.038, 0.088)],
            [0.0055, 0.007, 0.005],
            4,
            "gold",
            ft_b,
            smooth=False,
        )
        # Crisp visible high-top laces
        for ly, lz in ((0.104, 0.044), (0.090, 0.060), (0.076, 0.076), (0.062, 0.092)):
            add_tube(body, [(fx - 0.019, ly, lz), (fx + 0.019, ly, lz)], [0.0045, 0.0045], 4, "jersey", ft_b, smooth=False)


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_oversized_jersey(body)
    build_pig_head_braids_and_shades(body)
    build_lanky_arms_and_legs(body)

    rig = armature("snoop-hog-rig", BIPED)
    mesh_obj = body.finish("snoop-hog", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=0.82, knee=0.85, waddle=4.0, head=(-6.0, -5.0, 5.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Snoop Hog.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="coach-station", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
