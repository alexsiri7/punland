"""Baa-no (#333), rock-star-turned-campaigner sheep on High Street: a fluffy creamy-white
sheep with dark charcoal ovine muzzle and floppy ears, iconic purple wraparound sunglasses,
a tailored black leather biker jacket with brass zippers, epaulets, and campaign lapel pin
worn over his thick wool fleece, slim charcoal rockstar jeans and buckled boots, carrying a
stack of red-headered campaign leaflets under his left arm and offering one in his right
hand. About 1.54 m tall.

    blender -b --factory-startup --python art/blender/baa-no.py -- \\
        --out frontend/public/models/characters/baa-no.glb \\
        [--previews docs/screenshots/blender/baa-no]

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
    "wool": "#E8E4DC",          # STYLE.md UI text: fluffy creamy-white sheep wool
    "wool-warm": "#D9CDB4",     # STYLE.md Flyer paper: warm textured wool tufts
    "face": "#3A3C46",          # STYLE.md Slot edge: dark charcoal-slate sheep muzzle & ears
    "ear-inner": "#6E6478",     # STYLE.md Haze violet: soft muted inner ear
    "jacket": "#26272E",        # STYLE.md Slot: black leather biker jacket
    "lapel": "#1C1D22",         # STYLE.md UI ground: crisp darker leather lapels, cuffs & soles
    "pants": "#2F2D35",         # STYLE.md Road: slim charcoal rockstar jeans
    "boots": "#3A3C46",         # dark leather Chelsea/rocker boots
    "brass": "#E3C58A",         # STYLE.md Sign gold: biker zippers, studs & belt buckle
    "shades-lens": "#8A7FA8",   # STYLE.md Poster violet: purple wraparound sunglasses
    "shades-sheen": "#B7AED2",  # upper-left lens highlight strip
    "shades-frame": "#26272E",  # wraparound frame & temples
    "leaflet": "#D9CDB4",       # STYLE.md Flyer paper: campaign leaflets
    "leaflet-red": "#C8483B",   # STYLE.md Poster red: leaflet header band & campaign badge pin
    "leaflet-ink": "#3A3C46",   # printed text bars on leaflet
    "eyes": "#E8E4DC",          # sclera behind wraparound shades
    "pupils": "#16161A",        # pupils behind shades
    "eye-shine": "#FFE3A0",     # catchlight
    "eyelids": "#2F2D35",       # lids
    "brows": "#26272E",         # earnest rockstar brows visible above shades
    "mouth": "#1C1D22",         # earnest charismatic smirk
}

HEIGHT = 1.54

TAIL = [
    (0.0, 0.725, -0.115),
    (0.0, 0.695, -0.175),
    (0.0, 0.665, -0.215),
]

BIPED = Biped(
    spine=(
        (0.0, 0.735, -0.004),  # hips
        (0.0, 0.895, 0.002),   # spine
        (0.0, 1.065, 0.008),   # chest
        (0.0, 1.210, 0.014),   # neck
        (0.0, 1.290, 0.020),   # head
        (0.0, HEIGHT, 0.010),  # crown (top of fluffy wool tuft)
    ),
    arm=(
        (0.186, 1.135, 0.000),  # broad biker jacket shoulder
        (0.232, 0.935, 0.020),  # elbow
        (0.205, 0.775, 0.095),  # wrist angled forward holding leaflets
        (0.185, 0.705, 0.145),  # hoof hand tip
    ),
    leg=(
        (0.076, 0.730, -0.004), # hip
        (0.078, 0.415, 0.014),  # knee
        (0.080, 0.092, -0.006), # ankle
        (0.080, 0.022, 0.132),  # boot toe
    ),
    back=(0.0, 1.030, -0.140),
    ears=((0.095, 1.355, -0.005), (0.175, 1.275, 0.015)),
    tail=tuple(TAIL),
    hand=(0.195, 0.740, 0.120),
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


def build_jacket_and_wool_torso(body: Body) -> None:
    """Black leather biker jacket (styled with crisp lapels, brass zippers, epaulets, and
    campaign badge pin like the existing cast) worn over a lush fluffy white sheep fleece."""
    # Fluffy woolly lower-hip skirt/fleece peeking slightly under the leather jacket hem
    for i in range(12):
        ang = 2.0 * math.pi * i / 12
        px = 0.145 * math.cos(ang)
        pz = 0.118 * math.sin(ang)
        add_ellipsoid(
            body,
            (px, 0.728, pz),
            (0.056, 0.050, 0.052),
            "wool" if i % 2 == 0 else "wool-warm",
            "hips",
            rings_v=6,
            sides=10,
        )

    # Tailored black leather biker jacket shell
    profile = [
        (0.755, 0.156, 0.122, -0.118),  # leather hem over wool
        (0.840, 0.152, 0.124, -0.116),  # waist
        (0.955, 0.172, 0.136, -0.124),  # chest (plump wool underneath!)
        (1.075, 0.188, 0.132, -0.120),  # broad biker shoulders
        (1.155, 0.184, 0.118, -0.112),  # shoulder line
        (1.205, 0.122, 0.094, -0.090),  # open collar neckline
    ]
    segs = 18
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in profile
    ]
    add_loft(body, rings, "jacket", TORSO_SKIN, smooth=True)

    # Fluffy white sheep wool chest/fleece bulging proudly inside the open biker V-neck!
    wool_chest_puffs = [
        (0.0, 1.155, 0.115, 0.064, 0.052, 0.048, "wool"),
        (-0.044, 1.182, 0.095, 0.050, 0.046, 0.046, "wool-warm"),
        (0.044, 1.182, 0.095, 0.050, 0.046, 0.046, "wool"),
        (0.0, 1.075, 0.128, 0.054, 0.054, 0.040, "wool"),
        (-0.032, 1.115, 0.120, 0.044, 0.042, 0.038, "wool-warm"),
        (0.032, 1.115, 0.120, 0.044, 0.042, 0.038, "wool"),
        (0.0, 1.005, 0.124, 0.040, 0.044, 0.032, "wool-warm"),
        # Back/side fluffy wool collar ruff around neck
        (-0.088, 1.198, 0.015, 0.054, 0.048, 0.054, "wool"),
        (0.088, 1.198, 0.015, 0.054, 0.048, 0.054, "wool"),
        (-0.062, 1.198, -0.078, 0.056, 0.048, 0.052, "wool-warm"),
        (0.062, 1.198, -0.078, 0.056, 0.048, 0.052, "wool"),
        (0.0, 1.202, -0.098, 0.060, 0.050, 0.050, "wool"),
    ]
    neck_skin = blend((1.05, "chest"), (1.18, "neck"), soft=0.045)
    for x, y, z, rx, ry, rz, part in wool_chest_puffs:
        add_ellipsoid(body, (x, y, z), (rx, ry, rz), part, neck_skin, rings_v=6, sides=10)

    # Crisp darker leather biker lapels, shoulder epaulets, and brass zippers (rival-grade tailoring!)
    for sx in (1, -1):
        # Wide angular biker lapel
        body.hull(
            [
                (sx * 0.014, 0.960, 0.136),
                (sx * 0.072, 1.168, 0.126),
                (sx * 0.140, 1.112, 0.130),
                (sx * 0.086, 0.992, 0.142),
                (sx * 0.014, 0.960, 0.118),
                (sx * 0.128, 1.108, 0.112),
            ],
            "lapel",
            "chest",
        )
        # Brass snap stud on lapel corner
        add_ellipsoid(
            body,
            (sx * 0.118, 1.108, 0.133),
            (0.008, 0.008, 0.005),
            "brass",
            "chest",
            rings_v=5,
            sides=8,
        )
        # Shoulder epaulet strap + brass button
        add_tube(
            body,
            [(sx * 0.105, 1.178, 0.008), (sx * 0.184, 1.158, 0.004)],
            [(0.020, 0.007), (0.022, 0.007)],
            6,
            "lapel",
            "chest",
            smooth=False,
        )
        add_ellipsoid(body, (sx * 0.116, 1.184, 0.010), (0.008, 0.006, 0.008), "brass", "chest", rings_v=4, sides=6)

        # Diagonal brass zip pocket on lower front jacket
        add_tube(
            body,
            [(sx * 0.068, 0.892, 0.133), (sx * 0.125, 0.822, 0.114)],
            [0.0045, 0.0045],
            5,
            "brass",
            TORSO_SKIN,
        )

    # Center brass zipper line from open V down to hem
    add_tube(
        body,
        [(0.0, 0.958, 0.138), (0.0, 0.860, 0.129), (0.0, 0.760, 0.126)],
        [0.0055, 0.0055, 0.0055],
        6,
        "brass",
        TORSO_SKIN,
    )

    # Campaign badge pin (poster-red circle with brass rim) on his left lapel (+X)
    add_ellipsoid(body, (0.098, 1.045, 0.138), (0.021, 0.021, 0.006), "brass", "chest", rings_v=5, sides=10)
    add_ellipsoid(body, (0.098, 1.045, 0.141), (0.016, 0.016, 0.005), "leaflet-red", "chest", rings_v=5, sides=10)

    # Biker waist belt with crisp rectangular brass buckle
    belt_pts = [(0.160 * math.cos(a), 0.768, 0.126 * math.sin(a)) for a in (2 * math.pi * i / 18 for i in range(18))]
    add_tube(body, belt_pts + [belt_pts[0]], [0.014] * 19, 6, "lapel", TORSO_SKIN, cap_start=False, cap_end=False)
    b_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.768, 0.134))
    for bx in (-0.022, 0.022):
        add_tube(body, [(bx, 0.748, 0.134), (bx, 0.788, 0.134)], [0.006, 0.006], 4, "brass", b_skin, smooth=False)
    for by in (0.748, 0.788):
        add_tube(body, [(-0.022, by, 0.134), (0.022, by, 0.134)], [0.006, 0.006], 4, "brass", b_skin, smooth=False)

    # Cute fluffy white bobtail peeking out the back
    tail_skin = blend((0.68, "tail_2"), (0.71, "tail_1"), (0.74, "hips"), axis=1, soft=0.04)
    add_ellipsoid(body, (0.0, 0.708, -0.168), (0.056, 0.058, 0.064), "wool", tail_skin, rings_v=6, sides=10)
    add_ellipsoid(body, (0.0, 0.682, -0.205), (0.040, 0.042, 0.044), "wool-warm", tail_skin, rings_v=5, sides=8)


def build_sheep_head_and_shades(body: Body) -> None:
    """Charcoal-slate ovine head & long expressive snout, floppy sheep ears, towering fluffy
    white rockstar wool crown, and unmistakable purple wraparound shades!"""
    head_skin = blend((1.19, "chest"), (1.24, "neck"), (1.29, "head"), soft=0.04)

    # Dark sheep neck & cranium
    cranium_profile = [
        (1.205, 0.072, 0.072, -0.068, 0.008),
        (1.265, 0.086, 0.100, -0.080, 0.016),
        (1.325, 0.094, 0.118, -0.088, 0.020),
        (1.385, 0.092, 0.112, -0.088, 0.016),
        (1.430, 0.078, 0.094, -0.078, 0.010),
    ]
    segs = 14
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in cranium_profile
    ]
    add_loft(body, rings, "face", head_skin, smooth=True)

    # Distinct elongated sheep muzzle protruding forward with gentle Roman-nose bridge
    muzzle_rings = [
        # (z, hw, y_top, y_bot)
        (0.085, 0.066, 1.362, 1.258),
        (0.142, 0.056, 1.352, 1.262),
        (0.188, 0.044, 1.334, 1.268),
        (0.214, 0.030, 1.318, 1.278),
    ]
    m_rings = []
    for z, hw, yt, yb in muzzle_rings:
        ym = 0.5 * (yt + yb)
        ry = 0.5 * (yt - yb)
        m_rings.append([(hw * math.cos(2 * math.pi * i / 12), ym + ry * math.sin(2 * math.pi * i / 12), z) for i in range(12)])
    add_loft(body, m_rings, "face", "head", smooth=True)

    # Cute ovine Y-shaped nose slits & charismatic self-important rockstar smirk (`mouth`)
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.016, 1.304, 0.214), (0.008, 0.005, 0.004), "lapel", "head", rings_v=4, sides=6, rot_xyz=(0.0, sx * 22.0, sx * -20.0))
    add_tube(
        body,
        [(-0.042, 1.280, 0.178), (-0.016, 1.275, 0.205), (0.0, 1.276, 0.214), (0.018, 1.278, 0.205), (0.044, 1.286, 0.178)],
        [0.004, 0.005, 0.0055, 0.005, 0.004],
        6,
        "mouth",
        "head",
    )

    # Floppy dark sheep ears angled outward & slightly down from temples
    for side, sx in SIDES.items():
        eb = f"ear_{side}"
        e_pts = [
            (sx * 0.088, 1.362, -0.002),
            (sx * 0.142, 1.345, 0.010),
            (sx * 0.178, 1.305, 0.018),
            (sx * 0.188, 1.265, 0.016),
        ]
        add_tube(body, e_pts, [(0.022, 0.014), (0.030, 0.016), (0.028, 0.014), (0.012, 0.007)], 8, "face", eb)
        # Soft muted violet-grey inner ear facing slightly forward
        add_tube(
            body,
            [
                (sx * 0.104, 1.355, 0.012),
                (sx * 0.148, 1.336, 0.022),
                (sx * 0.174, 1.298, 0.026),
            ],
            [(0.014, 0.006), (0.018, 0.007), (0.011, 0.005)],
            6,
            "ear-inner",
            eb,
        )

    # Lush sculpted creamy-white sheep wool crown & woolly rockstar quiff reaching HEIGHT = 1.54 m!
    wool_crown = [
        # Center billowing wool crest
        (0.0, 1.468, 0.012, 0.095, 0.072, 0.095, "wool"),
        (-0.042, 1.452, 0.056, 0.068, 0.056, 0.062, "wool-warm"),
        (0.046, 1.458, 0.052, 0.070, 0.058, 0.064, "wool"),
        (0.008, 1.495, 0.022, 0.072, 0.048, 0.068, "wool"),
        # Back & sides wool fleece hugging cranium
        (-0.082, 1.422, -0.012, 0.062, 0.060, 0.068, "wool"),
        (0.082, 1.422, -0.012, 0.062, 0.060, 0.068, "wool-warm"),
        (-0.064, 1.425, -0.075, 0.064, 0.060, 0.062, "wool-warm"),
        (0.064, 1.425, -0.075, 0.064, 0.060, 0.062, "wool"),
        (0.0, 1.438, -0.094, 0.078, 0.068, 0.062, "wool"),
        (0.0, 1.355, -0.098, 0.074, 0.062, 0.056, "wool-warm"),
        (-0.072, 1.325, -0.074, 0.056, 0.054, 0.052, "wool"),
        (0.072, 1.325, -0.074, 0.056, 0.054, 0.052, "wool"),
        # Little wool cheek puffs behind his jaw
        (-0.082, 1.298, -0.012, 0.042, 0.042, 0.046, "wool"),
        (0.082, 1.298, -0.012, 0.042, 0.042, 0.046, "wool"),
    ]
    for x, y, z, rx, ry, rz, part in wool_crown:
        add_ellipsoid(body, (x, y, z), (rx, ry, rz), part, "head", rings_v=6, sides=10)

    # Eyes & lids tucked neatly right behind his wraparound shades so face.ts morphs work cleanly
    for sx in (1, -1):
        ex, ey, ez = sx * 0.046, 1.358, 0.118
        add_ellipsoid(body, (ex, ey, ez), (0.018, 0.016, 0.010), "eyes", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex, ey, ez + 0.008), (0.009, 0.009, 0.005), "pupils", "head", rings_v=4, sides=6)
        add_ellipsoid(body, (ex + 0.003, ey + 0.004, ez + 0.011), (0.003, 0.003, 0.002), "eye-shine", "head", rings_v=4, sides=6)
        add_ellipsoid(body, (ex, ey + 0.009, ez + 0.004), (0.020, 0.009, 0.010), "eyelids", "head", rings_v=4, sides=6)
        # Expressive earnest rockstar brows visible right ABOVE his purple wraparound shades!
        add_tube(
            body,
            [(sx * 0.020, 1.404, 0.130), (sx * 0.052, 1.412, 0.122), (sx * 0.082, 1.400, 0.104)],
            [0.005, 0.0065, 0.0045],
            6,
            "brows",
            "head",
        )

    # ICONIC PURPLE WRAPAROUND SUNGLASSES (sweeping curved visor shield across brow + dark temples!)
    n_arc = 13
    lens_rings_front: list[list[Point]] = []
    lens_rings_back: list[list[Point]] = []
    # Build curved wraparound visor as loft from bottom rim -> center -> top rim across arc -72..+72 deg
    arc_angles = [math.radians(-70.0 + 140.0 * i / (n_arc - 1)) for i in range(n_arc)]
    y_levels = [
        (1.338, 1.00),  # bottom visor rim (dips slightly at cheeks, rises slightly at nose bridge)
        (1.362, 1.03),  # middle curve bulging cleanly forward
        (1.388, 1.00),  # top visor rim
    ]
    # Build closed thick curved visor using 4-point cross-section swept along the arc!
    visor_rings = []
    for ang in arc_angles:
        sa, ca = math.sin(ang), math.cos(ang)
        rx_v, rz_v = 0.114, 0.118
        z_base = 0.044
        # Slight stylish nose-bridge notch at bottom center
        bridge_lift = 0.012 * math.exp(-((ang / 0.24) ** 2))
        y_bot = 1.334 + bridge_lift
        y_top = 1.388
        px_out, pz_out = rx_v * sa, z_base + rz_v * ca
        px_in, pz_in = (rx_v - 0.012) * sa, z_base + (rz_v - 0.012) * ca
        visor_rings.append([
            (px_out, y_bot, pz_out),
            (px_out, y_top, pz_out),
            (px_in, y_top, pz_in),
            (px_in, y_bot, pz_in),
        ])
    add_loft(body, visor_rings, "shades-lens", "head", cap_start=True, cap_end=True, smooth=False)

    # Sleek top & bottom dark wraparound frame rails + temple arms hugging woolly sides
    top_rail = [(0.116 * math.sin(a), 1.391, 0.044 + 0.120 * math.cos(a)) for a in arc_angles]
    add_tube(body, top_rail, [0.0075] * n_arc, 6, "shades-frame", "head")
    bot_rail = [(0.116 * math.sin(a), 1.332 + 0.012 * math.exp(-((a / 0.24) ** 2)), 0.044 + 0.120 * math.cos(a)) for a in arc_angles]
    add_tube(body, bot_rail, [0.0055] * n_arc, 6, "shades-frame", "head")
    for sx in (-1, 1):
        add_tube(
            body,
            [(sx * 0.108, 1.374, 0.082), (sx * 0.112, 1.372, 0.015), (sx * 0.102, 1.362, -0.048)],
            [0.0075, 0.007, 0.005],
            6,
            "shades-frame",
            "head",
        )

    # Diagonal bright lilac sheen reflection bar on upper-left lens (reads instantly under toon shader!)
    for sx_off, w in ((-0.048, 0.014), (0.042, 0.010)):
        ang0 = math.radians(sx_off * 420.0)
        p_bot = (0.119 * math.sin(ang0 - 0.08), 1.348, 0.044 + 0.123 * math.cos(ang0 - 0.08))
        p_top = (0.119 * math.sin(ang0 + 0.10), 1.382, 0.044 + 0.123 * math.cos(ang0 + 0.10))
        add_tube(body, [p_bot, p_top], [w * 0.55, w * 0.55], 4, "shades-sheen", "head", smooth=False)


def build_arms_and_leaflets(body: Body) -> None:
    """Black leather biker sleeves with zipped cuffs, dark cloven hoof hands, a stack of
    campaign leaflets tucked against his left arm, and one leaflet offered in his right hand."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Rounded leather shoulder cap
        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.012 * sx, 0.002, 0.0))),
            (0.052, 0.050, 0.052),
            "jacket",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
        )
        cuff = el.lerp(wr, 0.82)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr)],
            [0.048, 0.042, 0.039, 0.040, 0.035],
            8,
            "jacket",
            arm_skin,
            row_parts={3: "lapel"},
        )
        # Tiny brass sleeve-cuff zip stud
        cuff_stud = cuff + Vector((sx * 0.036, 0.0, 0.006))
        add_ellipsoid(body, tuple(cuff_stud), (0.006, 0.006, 0.006), "brass", f_b, rings_v=4, sides=6)

        # Dark ovine hoof-hand
        palm = wr.lerp(tip, 0.45)
        add_ellipsoid(body, tuple(palm), (0.026, 0.024, 0.034), "face", h_b, rings_v=5, sides=8)
        for dx in (-0.010, 0.010):
            add_tube(
                body,
                [tuple(palm + Vector((dx, -0.004, 0.012))), tuple(tip + Vector((dx * 1.1, 0.0, 0.008)))],
                [0.011, 0.008],
                6,
                "lapel",
                h_b,
            )

        # LEFT ARM (+X): Stack of campaign leaflets held snugly by his left hand/forearm!
        if side == "l":
            sc = Vector((0.205, 0.775, 0.165))
            # Local frame tilted nicely outward so the red header & ink bars read from front/3q!
            u = Vector((0.18, 0.94, -0.28)).normalized()   # up along leaflet height
            w = Vector((0.36, 0.22, 0.90)).normalized()    # facing front-left
            v = w.cross(u).normalized()
            w = u.cross(v).normalized()

            def lf_pt(lu: float, lv: float, lw: float) -> Point:
                p = sc + u * lu + v * lv + w * lw
                return (p.x, p.y, p.z)

            # Thick white/cream stack of ~20 leaflets (height 0.19m, width 0.14m, thickness 0.042m)
            stack_pts = [
                lf_pt(su * 0.095, sv * 0.068, sw * 0.021)
                for su in (-1, 1)
                for sv in (-1, 1)
                for sw in (-1, 1)
            ]
            body.hull(stack_pts, "leaflet", h_b)
            # Bold poster-red campaign header band on top leaflet
            hdr_pts = [
                lf_pt(lu, sv * 0.060, lw)
                for lu in (0.046, 0.084)
                for sv in (-1, 1)
                for lw in (0.019, 0.024)
            ]
            body.hull(hdr_pts, "leaflet-red", h_b)
            # Crisp dark text lines on front leaflet
            for line_u in (0.018, -0.010, -0.038, -0.064):
                w_line = 0.042 if line_u == -0.064 else 0.056
                l_pts = [
                    lf_pt(line_u + du, sv * w_line, lw)
                    for du in (-0.006, 0.006)
                    for sv in (-1, 1)
                    for lw in (0.019, 0.024)
                ]
                body.hull(l_pts, "leaflet-ink", h_b)

        # RIGHT HAND (-X): Single leaflet held forward ready to hand to Paws!
        if side == "r":
            rc = tip + Vector((-0.005, -0.010, 0.052))
            u = Vector((-0.10, 0.86, 0.50)).normalized()
            w = Vector((-0.25, -0.50, 0.83)).normalized()
            v = w.cross(u).normalized()
            w = u.cross(v).normalized()

            def rlf_pt(lu: float, lv: float, lw: float) -> Point:
                p = rc + u * lu + v * lv + w * lw
                return (p.x, p.y, p.z)

            single_pts = [
                rlf_pt(su * 0.088, sv * 0.062, sw * 0.004)
                for su in (-1, 1)
                for sv in (-1, 1)
                for sw in (-1, 1)
            ]
            body.hull(single_pts, "leaflet", h_b)
            rhdr_pts = [
                rlf_pt(lu, sv * 0.055, lw)
                for lu in (0.042, 0.078)
                for sv in (-1, 1)
                for lw in (0.003, 0.007)
            ]
            body.hull(rhdr_pts, "leaflet-red", h_b)


def build_legs_and_boots(body: Body) -> None:
    """Slim charcoal rockstar jeans and dark buckled boots resting cleanly on y = 0."""
    for side, sx in SIDES.items():
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        add_tube(
            body,
            [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(ankle + Vector((0.0, 0.02, 0.0)))],
            [0.062, 0.052, 0.044, 0.039, 0.036],
            8,
            "pants",
            leg_skin,
        )

        fx = ankle.x
        # Boot sole flush at y = 0.0
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.022)
            for w, z in ((0.036, -0.054), (0.042, 0.015), (0.042, 0.088), (0.026, 0.142))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "lapel", ft_b)
        # Rocker leather boot upper
        boot_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.036, 0.020, -0.050),
                (0.042, 0.020, 0.086),
                (0.024, 0.020, 0.138),
                (0.038, 0.128, -0.042),
                (0.040, 0.128, 0.032),
                (0.038, 0.068, 0.088),
                (0.020, 0.048, 0.132),
            )
            for s in (-1, 1)
        ]
        body.hull(boot_pts, "boots", ft_b)
        # Small brass boot ankle strap & buckle on outer side
        add_ellipsoid(body, (fx + sx * 0.041, 0.095, 0.008), (0.006, 0.012, 0.014), "brass", ft_b, rings_v=4, sides=6)


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_jacket_and_wool_torso(body)
    build_sheep_head_and_shades(body)
    build_arms_and_leaflets(body)
    build_legs_and_boots(body)

    rig = armature("baa-no-rig", BIPED)
    mesh_obj = body.finish("baa-no", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=0.95, knee=0.90, waddle=2.5, head=(-4.0, 5.0, 2.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Baa-no.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
