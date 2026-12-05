"""Snoop Hog (#334), the most relaxed pig in Punland (Coach Station): a tall, lanky
dusty-pink pig with a long beaded dark braided ponytail, sunglasses pushed casually up onto
his forehead above heavy half-lidded chill eyes and a little goatee, wearing an oversized
slate-blue and gold sports jersey over a cream thermal undershirt, chunky gold chain, baggy
charcoal track pants with gold side stripes, retro high-top trainers, and a curly pink pig
tail. About 1.66 m tall.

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
    "hair": "#26272E",          # STYLE.md Slot: braided dark ponytail, goatee & shades frame
    "gold": "#E3C58A",          # STYLE.md Sign gold: jersey trim, chain, braid beads & stripes
    "jersey": "#4F6A8A",        # STYLE.md Hoodie blue: oversized vintage sports jersey
    "jersey-trim": "#E8E4DC",   # STYLE.md UI text: crisp jersey trim & high-top upper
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
    (0.0, 0.775, -0.112),
    (0.0, 0.785, -0.178),
    (0.0, 0.818, -0.215),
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
        (0.074, 0.780, -0.006), # hip
        (0.076, 0.440, 0.016),  # knee
        (0.078, 0.092, -0.006), # ankle
        (0.078, 0.022, 0.136),  # sneaker toe
    ),
    back=(0.0, 1.095, -0.145),
    ears=((0.088, 1.485, 0.005), (0.148, 1.425, 0.075)),
    tail=tuple(TAIL),
    hand=(0.198, 0.690, 0.068),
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
    over a cream thermal shirt, with chest stripe, sporty number bars, and chunky gold chain."""
    jersey_profile = [
        (0.680, 0.174, 0.126, -0.128),  # long baggy jersey hem hanging past hips!
        (0.715, 0.172, 0.124, -0.126),  # gold hem trim band
        (0.835, 0.162, 0.118, -0.120),  # loose boxy waist
        (0.985, 0.165, 0.122, -0.118),  # chest
        (1.135, 0.172, 0.120, -0.114),  # relaxed shoulders
        (1.225, 0.162, 0.104, -0.102),  # jersey shoulder straps
        (1.265, 0.088, 0.074, -0.070),  # thermal shirt collar
    ]
    segs = 18
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in jersey_profile
    ]
    add_loft(body, rings, "jersey", TORSO_SKIN, smooth=True, row_parts={0: "gold", 5: "thermal"})

    # Bold horizontal gold & cream varsity chest band across jersey front and back
    band_r0 = [(0.167 * math.cos(a), 1.035, 0.125 * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    band_r1 = [(0.169 * math.cos(a), 1.075, 0.125 * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    add_loft(body, [band_r0, band_r1], "gold", "chest", cap_start=False, cap_end=False)

    # Bold blocky jersey number "20" on the chest in crisp cream!
    # Digit '2' on right (-X), digit '0' on left (+X)
    # '0' rectangle frame at x = +0.042
    for bx in (0.018, 0.068):
        add_tube(body, [(bx, 0.885, 0.124), (bx, 0.995, 0.126)], [0.0085, 0.0085], 4, "jersey-trim", TORSO_SKIN, smooth=False)
    for by in (0.885, 0.995):
        add_tube(body, [(0.018, by, 0.125), (0.068, by, 0.125)], [0.0085, 0.0085], 4, "jersey-trim", TORSO_SKIN, smooth=False)
    # '2' blocky bars at x = -0.045
    add_tube(body, [(-0.072, 0.995, 0.126), (-0.018, 0.995, 0.126), (-0.018, 0.942, 0.125), (-0.072, 0.942, 0.125), (-0.072, 0.885, 0.124), (-0.018, 0.885, 0.124)], [0.0085] * 6, 4, "jersey-trim", TORSO_SKIN, smooth=False)

    # Jersey V-neck gold trim + chunky hip-hop gold medallion chain!
    add_tube(
        body,
        [(-0.072, 1.245, 0.088), (-0.048, 1.182, 0.118), (0.0, 1.132, 0.126), (0.048, 1.182, 0.118), (0.072, 1.245, 0.088)],
        [0.010] * 5,
        6,
        "gold",
        "chest",
    )
    add_tube(
        body,
        [(-0.054, 1.268, 0.074), (-0.036, 1.158, 0.128), (0.0, 1.078, 0.136), (0.036, 1.158, 0.128), (0.054, 1.268, 0.074)],
        [0.0065] * 5,
        5,
        "gold",
        TORSO_SKIN,
    )
    add_ellipsoid(body, (0.0, 1.062, 0.138), (0.026, 0.026, 0.009), "gold", rigid_skin_at(TORSO_SKIN, (0.0, 1.062, 0.138)), rings_v=5, sides=8)

    # Cute curly pink pig tail poking out behind the jersey hem!
    tail_skin = blend((0.76, "hips"), (0.78, "tail_1"), (0.81, "tail_2"), axis=1, soft=0.04)
    curl_pts = [
        (0.0, 0.775, -0.118),
        (0.0, 0.785, -0.175),
        (0.022, 0.812, -0.205),
        (0.012, 0.838, -0.188),
        (-0.015, 0.822, -0.172),
        (-0.010, 0.798, -0.202),
        (0.012, 0.805, -0.228),
    ]
    add_tube(body, curl_pts, [0.015, 0.013, 0.012, 0.011, 0.010, 0.009, 0.006], 6, "pig-skin", tail_skin)


def build_pig_head_braids_and_shades(body: Body) -> None:
    """Lanky dusty-pink pig head with iconic flat oval pig snout, floppy forward ears,
    ultra-chill half-lidded eyes, sunglasses pushed casually up onto his forehead, and a long
    beaded dark braided ponytail cascading down his back!"""
    head_skin = blend((1.24, "chest"), (1.30, "neck"), (1.36, "head"), soft=0.045)

    # Long slender pig neck & lean elongated pig head
    head_profile = [
        (1.255, 0.062, 0.062, -0.058, 0.012),
        (1.320, 0.066, 0.070, -0.062, 0.018),
        (1.385, 0.092, 0.112, -0.088, 0.024),  # lean pig cheeks
        (1.455, 0.094, 0.118, -0.092, 0.024),  # brow
        (1.525, 0.084, 0.104, -0.086, 0.018),  # forehead under pushed-up shades
        (1.575, 0.064, 0.080, -0.072, 0.010),  # crown
    ]
    segs = 16
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in head_profile
    ]
    add_loft(body, rings, "pig-skin", head_skin, smooth=True)

    # Unmistakable protruding oval pig snout with flat rosy front disc & twin dark nostrils!
    snout_r0 = [(0.056 * math.cos(a), 1.415 + 0.042 * math.sin(a), 0.116) for a in (2 * math.pi * i / 14 for i in range(14))]
    snout_r1 = [(0.050 * math.cos(a), 1.418 + 0.036 * math.sin(a), 0.192) for a in (2 * math.pi * i / 14 for i in range(14))]
    snout_r2 = [(0.044 * math.cos(a), 1.418 + 0.032 * math.sin(a), 0.204) for a in (2 * math.pi * i / 14 for i in range(14))]
    add_loft(body, [snout_r0, snout_r1, snout_r2], "pig-skin", "head", smooth=True, row_parts={1: "pig-snout"})
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.017, 1.418, 0.204), (0.009, 0.013, 0.005), "pig-hoof", "head", rings_v=4, sides=6)

    # Cool easy smirk (`mouth`) & iconic little dark goatee tuft under his chin!
    add_tube(
        body,
        [(-0.048, 1.372, 0.132), (-0.018, 1.366, 0.156), (0.016, 1.367, 0.156), (0.048, 1.376, 0.132)],
        [0.004, 0.005, 0.005, 0.004],
        5,
        "mouth",
        "head",
    )
    add_tube(body, [(0.0, 1.352, 0.146), (0.0, 1.318, 0.152), (0.0, 1.295, 0.144)], [0.014, 0.011, 0.004], 6, "hair", "head")

    # Ultra-chill heavy half-lidded eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.054, 1.462, 0.124
        yaw = sx * 20.0
        add_ellipsoid(body, (ex, ey, ez), (0.024, 0.021, 0.013), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.003, ey - 0.003, ez + 0.010), (0.010, 0.010, 0.006), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.005, ey + 0.003, ez + 0.014), (0.004, 0.004, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        # Very chill drooping heavy upper eyelid!
        add_ellipsoid(body, (ex, ey + 0.012, ez + 0.004), (0.027, 0.013, 0.015), "eyelids", "head", rings_v=5, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_tube(
            body,
            [(sx * 0.026, 1.494, 0.130), (sx * 0.056, 1.500, 0.124), (sx * 0.082, 1.492, 0.110)],
            [0.0045, 0.0055, 0.004],
            5,
            "brows",
            "head",
        )

    # Floppy forward-tipped pig ears
    for side, sx in SIDES.items():
        eb = f"ear_{side}"
        add_tube(
            body,
            [(sx * 0.080, 1.498, 0.006), (sx * 0.124, 1.502, 0.036), (sx * 0.148, 1.462, 0.066), (sx * 0.142, 1.425, 0.082)],
            [(0.024, 0.014), (0.032, 0.016), (0.028, 0.013), (0.010, 0.006)],
            7,
            "pig-skin",
            eb,
        )
        add_tube(
            body,
            [(sx * 0.095, 1.494, 0.022), (sx * 0.130, 1.475, 0.056)],
            [(0.014, 0.006), (0.016, 0.006)],
            5,
            "pig-snout",
            eb,
        )

    # Cornrow hair cap + LONG BEADED BRAIDED PONYTAIL cascading cleanly down his back!
    add_ellipsoid(body, (0.0, 1.538, -0.016), (0.086, 0.068, 0.096), "hair", "head", rings_v=6, sides=12)
    # Gold hair cuff gathering the braided ponytail at the nape
    add_ellipsoid(body, (0.0, 1.445, -0.104), (0.034, 0.028, 0.026), "gold", "head", rings_v=5, sides=8)
    # 3 long dark beaded braids hanging down from the ponytail cuff!
    braid_skin = blend((1.10, "chest"), (1.28, "neck"), (1.38, "head"), soft=0.06)
    for bx_off, dz_off, length in ((0.0, -0.010, 0.36), (0.036, 0.004, 0.32), (-0.036, 0.004, 0.32)):
        b_pts = [
            (bx_off * 0.4, 1.445, -0.104),
            (bx_off * 0.9, 1.350, -0.132 + dz_off),
            (bx_off * 1.15, 1.240, -0.145 + dz_off),
            (bx_off * 1.20, 1.445 - length, -0.138 + dz_off),
        ]
        add_tube(body, b_pts, [0.016, 0.015, 0.014, 0.010], 6, "hair", braid_skin)
        # Little gold & cream beads near each braid tip!
        tip = Vector(b_pts[-1])
        add_ellipsoid(body, (tip.x, tip.y + 0.028, tip.z), (0.015, 0.014, 0.015), "gold", braid_skin, rings_v=4, sides=6)
        add_ellipsoid(body, (tip.x, tip.y + 0.006, tip.z), (0.013, 0.012, 0.013), "jersey-trim", braid_skin, rings_v=4, sides=6)

    # SUNGLASSES PUSHED UP CASUALLY ON HIS FOREHEAD (reaching HEIGHT = 1.66 m!)
    for sx in (-1, 1):
        # Pushed-up tilted dark violet lens resting on his forehead
        lx, ly, lz = sx * 0.044, 1.562, 0.100
        add_ellipsoid(body, (lx, ly, lz), (0.036, 0.022, 0.010), "shades-frame", "head", rings_v=5, sides=10, rot_xyz=(-36.0, sx * 16.0, 0.0))
        add_ellipsoid(body, (lx, ly + 0.002, lz + 0.005), (0.029, 0.016, 0.008), "shades-lens", "head", rings_v=5, sides=10, rot_xyz=(-36.0, sx * 16.0, 0.0))
        # Tiny lilac sheen bar on lens
        add_tube(
            body,
            [(lx - 0.010, ly - 0.004, lz + 0.013), (lx + 0.008, ly + 0.010, lz + 0.011)],
            [0.0045, 0.0045],
            4,
            "shades-sheen",
            "head",
        )
        # Temple arms hugging back into his braids
        add_tube(
            body,
            [(sx * 0.080, 1.556, 0.085), (sx * 0.092, 1.535, 0.018), (sx * 0.084, 1.505, -0.055)],
            [0.006, 0.0055, 0.0045],
            5,
            "hair",
            "head",
        )
    # Sunglasses bridge resting high on forehead
    add_tube(body, [(-0.016, 1.568, 0.112), (0.016, 1.568, 0.112)], [0.006, 0.006], 5, "hair", "head")


def build_lanky_arms_and_legs(body: Body) -> None:
    """Long lanky arms in cream thermal sleeves with trotter hands, and baggy gold-striped
    track pants over retro cream-and-blue high-top sneakers resting cleanly on y = 0."""
    for side, sx in SIDES.items():
        # Arms: short oversized jersey sleeve cap + long cream thermal sleeve + pink wrist + cloven trotter
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.05)

        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.010 * sx, 0.002, 0.0))),
            (0.052, 0.048, 0.052),
            "jersey",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
        )
        jersey_end = sh.lerp(el, 0.42)
        add_tube(
            body,
            [tuple(sh), tuple(jersey_end)],
            [0.048, 0.046],
            8,
            "jersey",
            u_b,
        )
        palm = wr.lerp(tip, 0.32)
        add_tube(
            body,
            [tuple(jersey_end), tuple(el), tuple(el.lerp(wr, 0.85)), tuple(wr), tuple(palm)],
            [0.035, 0.032, 0.029, 0.024, 0.022],
            8,
            "thermal",
            arm_skin,
            row_parts={2: "pig-skin", 3: "pig-skin"},
        )
        # Gold wristband on his left wrist (+X)
        if side == "l":
            add_tube(body, [tuple(el.lerp(wr, 0.84)), tuple(wr)], [0.031, 0.031], 8, "gold", f_b)
        # Pink pig hand with neat cloven dark trotter tips
        add_ellipsoid(body, tuple(palm), (0.025, 0.026, 0.028), "pig-skin", h_b, rings_v=5, sides=8)
        for dx in (-0.010, 0.010):
            add_tube(
                body,
                [tuple(palm + Vector((dx, -0.008, 0.006))), tuple(tip + Vector((dx * 1.1, 0.012, 0.004)))],
                [0.010, 0.007],
                5,
                "pig-hoof",
                h_b,
            )

        # Baggy track trousers with crisp gold outer side stripe!
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.055)

        add_tube(
            body,
            [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(ankle + Vector((0.0, 0.02, 0.0)))],
            [0.068, 0.062, 0.058, 0.056, 0.050],
            8,
            "pants",
            leg_skin,
        )
        # Gold athletic track-pant stripe running down outer leg!
        add_tube(
            body,
            [
                (hip.x + sx * 0.068, hip.y - 0.04, hip.z),
                (knee.x + sx * 0.059, knee.y, knee.z),
                (ankle.x + sx * 0.051, ankle.y + 0.025, ankle.z),
            ],
            [0.008, 0.008, 0.008],
            4,
            "gold",
            leg_skin,
            smooth=False,
        )

        # Retro cream-and-blue high-top sneakers resting flush at y = 0.0!
        fx = ankle.x
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.022)
            for w, z in ((0.038, -0.054), (0.044, 0.016), (0.044, 0.090), (0.028, 0.146))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sole", ft_b)
        shoe_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.038, 0.020, -0.050),
                (0.044, 0.020, 0.088),
                (0.026, 0.020, 0.142),
                (0.038, 0.118, -0.042),
                (0.040, 0.118, 0.034),
                (0.040, 0.064, 0.092),
                (0.022, 0.046, 0.136),
            )
            for s in (-1, 1)
        ]
        body.hull(shoe_pts, "jersey-trim", ft_b)
        # Slate-blue sneaker collar & laces (protagonist high-top detail!)
        add_tube(body, [(fx - 0.038, 0.112, -0.038), (fx - 0.038, 0.112, 0.032), (fx + 0.038, 0.112, 0.032), (fx + 0.038, 0.112, -0.038)], [0.008] * 4, 5, "jersey", ft_b)
        for ly, lz in ((0.088, 0.048), (0.074, 0.068), (0.060, 0.086)):
            add_tube(body, [(fx - 0.016, ly, lz), (fx + 0.016, ly, lz)], [0.004, 0.004], 4, "jersey", ft_b)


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
