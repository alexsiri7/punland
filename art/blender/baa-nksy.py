"""Baa-nksy: Punland's elusive Banksy-style street-artist sheep. A dark-muzzled creamy-white
woolly sheep with floppy ears peeking out from under a pulled-up charcoal pullover hoodie, a
knotted poster-red bandana around the neck, baggy kangaroo-pocket hoodie with a teal spray can
tucked in the pocket, dark streetwear cargo trousers, cute fluffy bobtail, and paint-splattered
high-top sneakers. About 1.52 m tall.

    blender -b --factory-startup --python art/blender/baa-nksy.py -- \\
        --out frontend/public/models/characters/baa-nksy.glb \\
        [--previews docs/screenshots/blender/baa-nksy]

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

# Palette anchored strictly in docs/design/STYLE.md (indie dusk, no primaries or candy pastels)
COLOURS = {
    "wool": "#E8E4DC",          # STYLE.md UI text: fluffy creamy-white sheep wool
    "wool-warm": "#D9CDB4",     # STYLE.md Flyer paper: warm textured wool curls
    "face": "#3A3C46",          # STYLE.md Slot edge: dark charcoal-slate sheep muzzle & ears
    "ear-inner": "#6E6478",     # STYLE.md Haze violet: soft muted inner ear
    "hoof": "#1C1D22",          # STYLE.md UI ground: dark keratin cloven hoof-hands
    "hoodie": "#26272E",        # STYLE.md Slot: dark street-artist pullover hoodie
    "hoodie-shade": "#1C1D22",  # STYLE.md UI ground: hood lining, ribbed cuffs & pocket shadows
    "hoodie-trim": "#3A3C46",   # subtle charcoal seam panels, kangaroo pocket & hood outer rim
    "drawstring": "#D9CDB4",    # STYLE.md Flyer paper: dangling hoodie drawstrings
    "bandana": "#C8483B",       # STYLE.md Poster red: street-artist bandana around neck
    "bandana-mark": "#E8E4DC",  # crisp cream geometric stencil motif on bandana
    "pants": "#2F2D35",         # STYLE.md Road: dark charcoal streetwear trousers
    "pocket": "#3A3C46",        # cargo side pocket flaps & trouser seams
    "sneaker": "#E8E4DC",       # off-white high-top sneaker canvas & foxing
    "sneaker-sole": "#C9C3B6",  # worn light sole sidewall (matching protagonist high-tops)
    "sneaker-trim": "#26272E",  # dark sneaker collar, laces & tongue
    "paint-teal": "#5FA39A",    # STYLE.md Spray teal: paint splatters & spray-can cap
    "paint-red": "#C8483B",     # STYLE.md Poster red: paint splatters
    "paint-gold": "#E3C58A",    # STYLE.md Sign gold: paint flecks & spray-can collar
    "paint-violet": "#8A7FA8",  # STYLE.md Poster violet: paint splatters
    "can-body": "#A9A6B2",      # STYLE.md Muted text: brushed aluminium spray-paint can
    "eyes": "#E8E4DC",          # sclera
    "pupils": "#16161A",        # pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: catchlight
    "eyelids": "#2F2D35",       # cool half-lidded street-artist eyelids
    "brows": "#1C1D22",         # expressive mysterious brows
    "mouth": "#1C1D22",         # wry knowing smirk
}

HEIGHT = 1.52

TAIL = [
    (0.0, 0.720, -0.120),
    (0.0, 0.692, -0.180),
    (0.0, 0.664, -0.220),
]

BIPED = Biped(
    spine=(
        (0.0, 0.730, -0.004),  # hips
        (0.0, 0.890, 0.004),   # spine
        (0.0, 1.055, 0.012),   # chest (subtle street-artist slouch)
        (0.0, 1.198, 0.018),   # neck
        (0.0, 1.278, 0.024),   # head
        (0.0, HEIGHT, 0.012),  # crown (top of pulled-up hood)
    ),
    arm=(
        (0.184, 1.122, 0.004),  # relaxed hoodie shoulder
        (0.224, 0.922, 0.024),  # elbow
        (0.198, 0.752, 0.068),  # wrist
        (0.186, 0.676, 0.095),  # cloven hoof-hand tip
    ),
    leg=(
        (0.078, 0.725, -0.004), # hip
        (0.080, 0.410, 0.014),  # knee
        (0.082, 0.090, -0.006), # ankle
        (0.082, 0.022, 0.136),  # sneaker toe
    ),
    back=(0.0, 1.020, -0.145),
    ears=((0.094, 1.340, 0.000), (0.186, 1.262, 0.022)),
    tail=tuple(TAIL),
    hand=(0.192, 0.715, 0.082),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _assign_part_and_skin(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    skin: Skin | None,
    smooth: bool = False,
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
    smooth: bool = False,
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
    smooth: bool = False,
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
    rings_v: int = 5,
    sides: int = 8,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = False,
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


def build_hoodie_torso_and_bandana(body: Body) -> None:
    """Relaxed dark street-artist pullover hoodie with ribbed hem, front kangaroo pouch pocket,
    dangling drawstrings, tucked teal spray-paint can, colourful paint splatters, fluffy sheep
    bobtail, and knotted poster-red street-artist bandana around the neck."""
    # Relaxed pullover hoodie silhouette with ribbed hem tucked cleanly above hip bend for sitting
    profile = [
        (0.735, 0.148, 0.118, -0.116),  # ribbed hem bottom
        (0.785, 0.162, 0.130, -0.126),  # relaxed baggy blouson above hem
        (0.880, 0.166, 0.136, -0.128),  # mid-torso / kangaroo pocket zone
        (0.995, 0.178, 0.140, -0.126),  # chest
        (1.095, 0.192, 0.134, -0.122),  # broad casual hoodie shoulders
        (1.162, 0.180, 0.118, -0.114),  # shoulder slope
        (1.205, 0.118, 0.098, -0.096),  # hoodie neckline
    ]
    segs = 14
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in profile
    ]
    add_loft(body, rings, "hoodie", TORSO_SKIN, row_parts={0: "hoodie-shade"})

    # Raglan shoulder seam trim bands (adds crisp two-tone streetwear silhouette!)
    for sx in (-1, 1):
        add_tube(
            body,
            [(sx * 0.092, 1.188, 0.088), (sx * 0.158, 1.132, 0.096), (sx * 0.188, 1.078, 0.068)],
            [0.008, 0.009, 0.008],
            4,
            "hoodie-trim",
            "chest",
        )
        add_tube(
            body,
            [(sx * 0.092, 1.188, -0.082), (sx * 0.158, 1.132, -0.090), (sx * 0.188, 1.078, -0.064)],
            [0.008, 0.009, 0.008],
            4,
            "hoodie-trim",
            "chest",
        )

    # Front kangaroo pouch pocket (angled streetwear trapezoid proud of lower front torso)
    body.hull(
        [
            (-0.116, 0.790, 0.126), (0.116, 0.790, 0.126),
            (-0.110, 0.790, 0.152), (0.110, 0.790, 0.152),
            (-0.130, 0.855, 0.122), (0.130, 0.855, 0.122),
            (-0.118, 0.855, 0.154), (0.118, 0.855, 0.154),
            (-0.084, 0.930, 0.126), (0.084, 0.930, 0.126),
            (-0.078, 0.928, 0.150), (0.078, 0.928, 0.150),
        ],
        "hoodie-trim",
        TORSO_SKIN,
    )
    # Dark shadowed side pocket entry slits
    for sx in (-1, 1):
        add_tube(
            body,
            [(sx * 0.086, 0.924, 0.146), (sx * 0.122, 0.856, 0.148), (sx * 0.116, 0.800, 0.144)],
            [0.006, 0.007, 0.006],
            4,
            "hoodie-shade",
            TORSO_SKIN,
        )

    # Spray-paint can tucked neatly into the left side of the kangaroo pocket (+X)!
    can_skin = blend((0.80, "hips"), (0.94, "spine"), soft=0.05)
    can_base = Vector((0.095, 0.865, 0.148))
    can_dir = Vector((0.18, 0.96, 0.20)).normalized()
    p0 = can_base
    p1 = can_base + can_dir * 0.085
    p2 = can_base + can_dir * 0.105
    p3 = can_base + can_dir * 0.128
    p4 = can_base + can_dir * 0.142
    add_tube(
        body,
        [tuple(p0), tuple(p1), tuple(p2), tuple(p3), tuple(p4)],
        [0.024, 0.024, 0.018, 0.018, 0.007],
        8,
        "can-body",
        can_skin,
        row_parts={1: "paint-gold", 2: "paint-teal", 3: "wool"},
    )

    # Dangling cream hoodie drawstrings hanging down the front chest
    for sx, length, sway in ((-1, 0.16, -0.010), (1, 0.18, 0.012)):
        pts = [
            (sx * 0.044, 1.158, 0.132),
            (sx * 0.048 + sway * 0.5, 1.078, 0.146),
            (sx * 0.044 + sway, 1.158 - length, 0.146),
        ]
        add_tube(body, pts, [0.005, 0.005, 0.005], 4, "drawstring", "chest")
        # Dark aglet tip
        add_ellipsoid(body, pts[-1], (0.007, 0.012, 0.007), "hoodie-shade", "chest", rings_v=4, sides=5)

    # Playful artist paint splatters across the hoodie pocket & hem
    splatters = [
        (-0.072, 0.875, 0.155, 0.015, 0.012, 0.004, "paint-teal"),
        (-0.048, 0.842, 0.155, 0.009, 0.011, 0.004, "paint-red"),
        (0.018, 0.822, 0.154, 0.013, 0.009, 0.004, "paint-gold"),
        (-0.095, 0.772, 0.134, 0.011, 0.010, 0.004, "paint-violet"),
        (0.068, 0.992, 0.142, 0.010, 0.009, 0.004, "paint-teal"),
        (-0.088, 1.028, 0.140, 0.008, 0.008, 0.004, "paint-red"),
    ]
    for x, y, z, rx, ry, rz, mat in splatters:
        add_ellipsoid(body, (x, y, z), (rx, ry, rz), mat, TORSO_SKIN, rings_v=4, sides=6)

    # Street-artist poster-red bandana knotted around his neck with triangular front drape!
    neck_skin = blend((1.08, "chest"), (1.19, "neck"), soft=0.045)
    collar_pts = [
        (0.112 * math.cos(a), 1.195 - 0.018 * max(0.0, math.sin(a)), 0.106 * math.sin(a) + 0.010)
        for a in (2.0 * math.pi * i / 12 for i in range(13))
    ]
    add_tube(body, collar_pts, [0.022] * 13, 6, "bandana", neck_skin, cap_start=False, cap_end=False)
    # Crisp triangular bandana front bib pointing down over the chest
    body.hull(
        [
            (-0.106, 1.190, 0.076), (0.106, 1.190, 0.076),
            (-0.086, 1.178, 0.128), (0.086, 1.178, 0.128),
            (0.000, 1.072, 0.148),
            (0.000, 1.085, 0.122),
            (-0.042, 1.132, 0.140), (0.042, 1.132, 0.140),
        ],
        "bandana",
        neck_skin,
    )
    # Crisp cream bandana geometric stencil dots/diamonds on front bib
    for bx, by, bz in ((0.0, 1.142, 0.142), (-0.038, 1.160, 0.136), (0.038, 1.160, 0.136), (0.0, 1.106, 0.146)):
        add_ellipsoid(body, (bx, by, bz), (0.010, 0.010, 0.004), "bandana-mark", neck_skin, rings_v=4, sides=5)
    # Knotted bandana tails peeking slightly at the back collar
    for sx in (-1, 1):
        add_tube(
            body,
            [(sx * 0.014, 1.186, -0.098), (sx * 0.048, 1.160, -0.126), (sx * 0.068, 1.124, -0.132)],
            [0.012, 0.014, 0.007],
            4,
            "bandana",
            neck_skin,
        )

    # Cute fluffy white sheep bobtail tucked cleanly behind the lower hoodie hem (hidden from front gap)
    tail_skin = blend((0.70, "tail_2"), (0.73, "tail_1"), (0.76, "hips"), axis=1, soft=0.04)
    add_ellipsoid(body, (0.0, 0.742, -0.168), (0.052, 0.052, 0.058), "wool", tail_skin, rings_v=4, sides=7)
    add_ellipsoid(body, (0.0, 0.718, -0.205), (0.036, 0.036, 0.038), "wool-warm", tail_skin, rings_v=4, sides=6)


def build_hooded_sheep_head(body: Body) -> None:
    """Charcoal-slate sculpted ovine head & Roman-nose muzzle with expressive cool half-lidded
    eyes, fluffy creamy-white wool fleece bursting out the brow, floppy cupped sheep ears poking
    out the sides, and a deep pulled-up street-artist charcoal hood framing the silhouette."""
    head_skin = blend((1.18, "chest"), (1.23, "neck"), (1.28, "head"), soft=0.04)

    # Sculpted angular sheep cranium & neck
    cranium_profile = [
        (1.195, 0.068, 0.068, -0.064, 0.012),
        (1.255, 0.086, 0.100, -0.078, 0.018),
        (1.315, 0.095, 0.118, -0.086, 0.022),
        (1.375, 0.090, 0.110, -0.086, 0.018),
        (1.418, 0.074, 0.090, -0.074, 0.012),
    ]
    segs = 10
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in cranium_profile
    ]
    add_loft(body, rings, "face", head_skin)

    # Distinct angular Roman-nose sheep muzzle projecting forward with defined nasal bridge & chin
    muzzle_rings = [
        (0.088, 0.068, 1.352, 1.244),
        (0.146, 0.055, 1.342, 1.250),
        (0.194, 0.041, 1.324, 1.256),
        (0.222, 0.027, 1.306, 1.268),
    ]
    m_rings = []
    for z, hw, yt, yb in muzzle_rings:
        ym = 0.5 * (yt + yb)
        ry = 0.5 * (yt - yb)
        m_rings.append([(hw * math.cos(2 * math.pi * i / 8), ym + ry * math.sin(2 * math.pi * i / 8), z) for i in range(8)])
    add_loft(body, m_rings, "face", "head")

    # Sculpted angular lower jaw/chin under muzzle
    body.hull(
        [
            (-0.040, 1.256, 0.118), (0.040, 1.256, 0.118),
            (-0.025, 1.252, 0.190), (0.025, 1.252, 0.190),
            (-0.030, 1.236, 0.128), (0.030, 1.236, 0.128),
            (-0.017, 1.238, 0.184), (0.017, 1.238, 0.184),
        ],
        "face",
        "head",
    )

    # Crisp ovine V-shaped nose slits & cool wry street-artist smirk (`mouth`)
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.014, 1.294, 0.222), (0.008, 0.005, 0.004), "hoof", "head", rings_v=4, sides=5, rot_xyz=(0.0, sx * 22.0, sx * -20.0))
    add_tube(
        body,
        [(-0.038, 1.268, 0.184), (-0.015, 1.264, 0.210), (0.002, 1.266, 0.220), (0.020, 1.270, 0.210), (0.044, 1.280, 0.184)],
        [0.004, 0.005, 0.0055, 0.005, 0.004],
        5,
        "mouth",
        "head",
    )

    # Expressive cool half-lidded eyes & slanted knowing brows (visible right under the hood & wool!)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.048, 1.348, 0.122
        add_ellipsoid(body, (ex, ey, ez), (0.020, 0.018, 0.011), "eyes", "head", rings_v=4, sides=7)
        add_ellipsoid(body, (ex, ey - 0.001, ez + 0.009), (0.010, 0.011, 0.005), "pupils", "head", rings_v=4, sides=6)
        add_ellipsoid(body, (ex + 0.004, ey + 0.004, ez + 0.012), (0.0035, 0.0035, 0.002), "eye-shine", "head", rings_v=3, sides=5)
        # Cool relaxed street-artist half-lid
        add_ellipsoid(body, (ex, ey + 0.009, ez + 0.006), (0.022, 0.010, 0.011), "eyelids", "head", rings_v=4, sides=6, rot_xyz=(0.0, 0.0, sx * -6.0))
        # Expressive slanted brows
        add_tube(
            body,
            [(sx * 0.022, 1.374, 0.130), (sx * 0.052, 1.382, 0.124), (sx * 0.082, 1.372, 0.106)],
            [0.0045, 0.0065, 0.004],
            5,
            "brows",
            "head",
        )

    # Fluffy creamy-white sheep wool curls bursting proudly out the front brow under the hood!
    wool_tufts = [
        (0.000, 1.426, 0.092, 0.066, 0.042, 0.050, "wool"),
        (-0.048, 1.412, 0.092, 0.050, 0.038, 0.046, "wool-warm"),
        (0.050, 1.415, 0.092, 0.052, 0.040, 0.046, "wool"),
        (0.008, 1.446, 0.072, 0.056, 0.034, 0.044, "wool"),
        (-0.072, 1.386, 0.076, 0.034, 0.032, 0.036, "wool"),
        (0.072, 1.386, 0.076, 0.034, 0.032, 0.036, "wool-warm"),
    ]
    for x, y, z, rx, ry, rz, part in wool_tufts:
        add_ellipsoid(body, (x, y, z), (rx, ry, rz), part, "head", rings_v=4, sides=7)

    # Sculpted angular cupped floppy sheep ears poking cleanly out the sides of the pulled-up hood!
    for side, sx in SIDES.items():
        eb = f"ear_{side}"
        e_pts = [
            (sx * 0.096, 1.346, 0.006),
            (sx * 0.158, 1.330, 0.018),
            (sx * 0.198, 1.288, 0.026),
            (sx * 0.208, 1.246, 0.022),
        ]
        add_tube(body, e_pts, [(0.020, 0.012), (0.033, 0.014), (0.028, 0.012), (0.009, 0.005)], 6, "face", eb)
        # Soft muted violet-grey inner ear facing slightly forward
        add_tube(
            body,
            [
                (sx * 0.114, 1.339, 0.018),
                (sx * 0.164, 1.320, 0.030),
                (sx * 0.194, 1.280, 0.034),
            ],
            [(0.014, 0.005), (0.018, 0.006), (0.010, 0.004)],
            5,
            "ear-inner",
            eb,
        )

    # DEEP PULLED-UP STREET-ARTIST HOODIE HOOD (cleanly closed sculpted cloth cowl wrapping
    # smoothly over the crown & back of the head down to the collar, reaching HEIGHT = 1.52 m,
    # with zero concave cap artifacts!)
    hood_skin = blend((1.19, "chest"), (1.25, "neck"), (1.30, "head"), soft=0.045)
    n_arc = 11

    def hood_arc(zc: float, rx: float, yb: float, yt: float, half_deg: float) -> list[Point]:
        ym = 0.5 * (yb + yt)
        ry = 0.5 * (yt - yb)
        pts = []
        for k in range(n_arc):
            ang = math.radians(-half_deg + 2.0 * half_deg * k / (n_arc - 1))
            pts.append((rx * math.sin(ang), ym + ry * math.cos(ang), zc))
        return pts

    # Closed oval back-to-crown hood dome (clean convex rings from back peak forward to front brow)
    dome_slices = [
        # (z, rx, y_bot, y_top)
        (-0.155, 0.026, 1.300, 1.365),  # crisp pointed streetwear hood back pleat
        (-0.132, 0.088, 1.230, 1.452),  # upper back drape
        (-0.085, 0.130, 1.198, 1.502),  # full rear crown
        (-0.018, 0.142, 1.195, 1.520),  # peak crown (HEIGHT = 1.52 m)
        (0.056, 0.134, 1.202, 1.504),   # cheek framing cowl
        (0.112, 0.120, 1.218, 1.472),   # front hood rim edge
    ]
    # Build outer hood as a smooth draped open-front cowl with closed back point
    outer_arcs = [hood_arc(z, rx, yb, yt, 118.0 if i >= 3 else (145.0 if i == 2 else 168.0)) for i, (z, rx, yb, yt) in enumerate(dome_slices)]
    # Add closed back dome shell (first 4 rings fully closed around the back of the head)
    back_rings = []
    for z, rx, yb, yt in dome_slices[:4]:
        ym = 0.5 * (yb + yt)
        ry = 0.5 * (yt - yb)
        back_rings.append([(rx * math.sin(2.0 * math.pi * k / 12), ym + ry * math.cos(2.0 * math.pi * k / 12), z) for k in range(12)])
    add_loft(body, back_rings, "hoodie", hood_skin, cap_start=True, cap_end=False)

    # Forward framing hood sides & brow overhang (outer + tucked dark cloth lip, connected cleanly)
    cowl_rings = []
    for z, rx, yb, yt in dome_slices[2:]:
        out_r = hood_arc(z, rx, yb, yt, 112.0)
        in_r = hood_arc(z, rx - 0.018, yb + 0.010, yt - 0.016, 112.0)
        cowl_rings.append(out_r + list(reversed(in_r)))
    add_loft(body, cowl_rings, "hoodie", hood_skin, cap_start=False, cap_end=True, row_parts={2: "hoodie-trim"})

    # Crisp front hood rim fold framing the wool curls & face
    rim_pts = hood_arc(0.114, 0.121, 1.220, 1.474, 108.0)
    add_tube(body, rim_pts, [0.012] * len(rim_pts), 5, "hoodie-trim", "head")
    # Draped cloth folds at back of neck joining hood smoothly into hoodie shoulders
    add_tube(
        body,
        [(-0.085, 1.225, -0.088), (-0.042, 1.202, -0.122), (0.0, 1.196, -0.130), (0.042, 1.202, -0.122), (0.085, 1.225, -0.088)],
        [0.022, 0.028, 0.032, 0.028, 0.022],
        6,
        "hoodie-shade",
        hood_skin,
    )


def build_arms_and_hooves(body: Body) -> None:
    """Relaxed dark hoodie sleeves with ribbed cuffs, subtle paint splatters, and sculpted cloven
    sheep hoof-hands (tapered wrist, inner thumb, twin cloven digits — zero box hands!)."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Relaxed hoodie shoulder drape
        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.010 * sx, 0.002, 0.0))),
            (0.056, 0.052, 0.054),
            "hoodie",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=4,
            sides=7,
        )
        cuff = el.lerp(wr, 0.80)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr)],
            [0.050, 0.045, 0.043, 0.045, 0.035],
            7,
            "hoodie",
            arm_skin,
            row_parts={3: "hoodie-shade"},
        )
        # Paint flecks on cuffs (teal on right sleeve, red & gold on left sleeve)
        cuff_pt = cuff + Vector((sx * 0.040, -0.004, 0.014))
        add_ellipsoid(
            body,
            tuple(cuff_pt),
            (0.010, 0.012, 0.008),
            "paint-teal" if side == "r" else "paint-red",
            f_b,
            rings_v=4,
            sides=6,
        )
        if side == "l":
            add_ellipsoid(
                body,
                tuple(cuff + Vector((sx * 0.032, 0.020, 0.024))),
                (0.008, 0.008, 0.006),
                "paint-gold",
                f_b,
                rings_v=4,
                sides=5,
            )

        # Sculpted cloven hoof-hand: tapered charcoal wrist -> palm -> inner thumb -> twin cloven digits
        palm = wr.lerp(tip, 0.44)
        add_tube(body, [tuple(wr), tuple(palm)], [(0.022, 0.020), (0.028, 0.022)], 6, "face", h_b)
        thumb_base = palm + Vector((-sx * 0.018, 0.004, 0.010))
        thumb_tip = palm + Vector((-sx * 0.034, -0.006, 0.030))
        add_tube(body, [tuple(thumb_base), tuple(thumb_tip)], [0.010, 0.007], 5, "hoof", h_b)
        for dx in (-0.012, 0.012):
            f0 = palm + Vector((dx, -0.004, 0.010))
            f1 = tip + Vector((dx * 1.15, -0.006, 0.014))
            add_tube(body, [tuple(f0), tuple(f1)], [0.012, 0.008], 5, "hoof", h_b)


def build_legs_and_sneakers(body: Body) -> None:
    """Dark streetwear cargo trousers with side utility pockets & cuffed hems, and sculpted
    paint-splattered high-top sneakers with contoured sole, toe cap, tongue, and criss-cross laces."""
    for side, sx in SIDES.items():
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        # Relaxed-taper streetwear trousers with folded ankle cuff
        add_tube(
            body,
            [
                tuple(hip + Vector((0.0, 0.02, 0.0))),
                tuple(hip.lerp(knee, 0.5)),
                tuple(knee),
                tuple(knee.lerp(ankle, 0.48)),
                tuple(ankle + Vector((0.0, 0.058, 0.0))),
                tuple(ankle + Vector((0.0, 0.034, 0.0))),
            ],
            [0.068, 0.060, 0.052, 0.048, 0.044, 0.047],
            7,
            "pants",
            leg_skin,
            row_parts={4: "pocket"},
        )

        # Outer thigh cargo pocket + flap
        p_mid = hip.lerp(knee, 0.52)
        px = p_mid.x + sx * 0.056
        body.hull(
            [
                (px - sx * 0.008, p_mid.y - 0.055, p_mid.z - 0.036),
                (px + sx * 0.016, p_mid.y - 0.050, p_mid.z - 0.032),
                (px - sx * 0.008, p_mid.y - 0.055, p_mid.z + 0.036),
                (px + sx * 0.016, p_mid.y - 0.050, p_mid.z + 0.032),
                (px - sx * 0.008, p_mid.y + 0.048, p_mid.z - 0.036),
                (px + sx * 0.016, p_mid.y + 0.044, p_mid.z - 0.032),
                (px - sx * 0.008, p_mid.y + 0.048, p_mid.z + 0.036),
                (px + sx * 0.016, p_mid.y + 0.044, p_mid.z + 0.032),
            ],
            "pocket",
            th_b,
        )

        # Subtle paint dab on trouser knee
        add_ellipsoid(
            body,
            (knee.x + sx * 0.012, knee.y + 0.010, knee.z + 0.050),
            (0.014, 0.010, 0.005),
            "paint-teal" if side == "l" else "paint-gold",
            th_b,
            rings_v=4,
            sides=6,
        )

        # SCULPTED PAINT-SPLATTERED HIGH-TOP SNEAKERS (resting cleanly at y = 0.0!)
        fx = ankle.x
        # Contoured vulcanized rubber sole with raised toe bumper
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.024)
            for w, z in ((0.038, -0.056), (0.043, 0.020), (0.044, 0.094), (0.030, 0.148))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sneaker-sole", ft_b)
        # Crisp dark rubber foxing stripe around mid-sole
        fox_pts = [
            (fx + s * w, y, z)
            for y in (0.020, 0.026)
            for w, z in ((0.039, -0.055), (0.045, 0.094), (0.031, 0.149))
            for s in (-1, 1)
        ]
        body.hull(fox_pts, "sneaker-trim", ft_b)

        # Sculpted high-top canvas upper & tapered vamp
        upper_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.036, 0.024, -0.052),
                (0.042, 0.024, 0.092),
                (0.026, 0.024, 0.144),
                (0.038, 0.122, -0.044),
                (0.038, 0.122, 0.032),
                (0.038, 0.068, 0.088),
                (0.022, 0.048, 0.138),
            )
            for s in (-1, 1)
        ]
        body.hull(upper_pts, "sneaker", ft_b)

        # Padded dark ankle collar & raised tongue
        collar_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.040, 0.112, -0.046),
                (0.041, 0.112, 0.034),
                (0.038, 0.134, -0.042),
                (0.036, 0.138, 0.038),
            )
            for s in (-1, 1)
        ]
        body.hull(collar_pts, "sneaker-trim", ft_b)
        # Criss-cross dark lace bars across the instep (proud so they read crisply from front & 3/4!)
        for ly, lz, lw in ((0.066, 0.092, 0.026), (0.084, 0.074, 0.028), (0.102, 0.056, 0.028)):
            add_tube(body, [(fx - lw, ly, lz), (fx + lw, ly, lz)], [0.0055, 0.0055], 4, "sneaker-trim", ft_b)

        # Vivid asymmetric street-artist paint splatters splashed boldly over the high-top sneakers!
        if side == "l":
            shoe_splats = [
                (fx + 0.016, 0.044, 0.128, 0.020, 0.012, 0.018, "paint-teal"),
                (fx - 0.014, 0.050, 0.114, 0.015, 0.011, 0.014, "paint-red"),
                (fx + 0.042, 0.058, 0.048, 0.007, 0.018, 0.020, "paint-violet"),
                (fx + 0.040, 0.092, 0.012, 0.007, 0.013, 0.014, "paint-gold"),
                (fx + 0.004, 0.036, 0.140, 0.012, 0.009, 0.008, "paint-gold"),
            ]
        else:
            shoe_splats = [
                (fx - 0.016, 0.044, 0.128, 0.020, 0.012, 0.018, "paint-red"),
                (fx + 0.014, 0.050, 0.114, 0.015, 0.011, 0.014, "paint-gold"),
                (fx - 0.042, 0.058, 0.046, 0.007, 0.018, 0.020, "paint-teal"),
                (fx - 0.040, 0.090, 0.008, 0.007, 0.013, 0.014, "paint-violet"),
                (fx - 0.004, 0.036, 0.140, 0.012, 0.009, 0.008, "paint-teal"),
            ]
        for x, y, z, rx, ry, rz, mat in shoe_splats:
            add_ellipsoid(body, (x, y, z), (rx, ry, rz), mat, ft_b, rings_v=4, sides=6)


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_hoodie_torso_and_bandana(body)
    build_hooded_sheep_head(body)
    build_arms_and_hooves(body)
    build_legs_and_sneakers(body)

    rig = armature("baa-nksy-rig", BIPED)
    mesh_obj = body.finish("baa-nksy", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=0.95, knee=0.90, waddle=2.0, head=(-3.0, 5.0, 2.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Baa-nksy.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="alley", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
