"""Kurt Cobb-ain (#339), Holding Pen grunge corn-on-the-cob: a yellow corn cob with sculpted
kernel rows, dried-blonde corn husks parted down the middle like lank 90s grunge hair,
heavy-lidded sulking eyes and corn-silk stubble, an oversized moth-eaten moss-green knit
cardigan over a faded striped grunge tee, ripped indigo jeans showing knees through the
tears, and battered black-and-cream canvas high-top sneakers. About 1.56 m tall.

    blender -b --factory-startup --python art/blender/kurt-cobbain.py -- \\
        --out frontend/public/models/characters/kurt-cobbain.glb \\
        [--previews docs/screenshots/blender/kurt-cobbain]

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
    "cob-main": "#D2AE54",     # warm muted dusk butter-corn yellow
    "cob-kernel": "#E2C36E",   # plump raised golden corn kernels
    "cob-shade": "#AF893D",    # deep kernel crevices & cob stem
    "husk-blonde": "#CFC282",  # lank dried-blonde grunge corn-husk hair
    "husk-green": "#7D8B56",   # muted olive-husk underside & lower leaf veins
    "cardigan": "#5A6C50",     # moth-eaten 90s moss-olive knit cardigan
    "cardigan-rib": "#47573F", # darker ribbed placket, cuffs & cardigan pocket trim
    "moth-hole": "#2B2D35",    # dark moth-eaten holes showing undershirt depth
    "button": "#3D2B24",       # mismatched dark horn cardigan buttons
    "tee-dark": "#3A3C46",     # faded charcoal grunge undershirt
    "tee-stripe": "#C8C2B4",   # faded cream stripe across grunge tee
    "jeans": "#475B75",        # faded worn 90s blue denim jeans
    "fray": "#C9C5BD",         # frayed pale denim threads around knee rips
    "sneaker": "#2A2B33",      # battered black canvas high-top uppers
    "rubber": "#DCD6C8",       # scuffed cream rubber toe-caps, laces & foxing
    "sole": "#1E1F25",         # dark sneaker outsole
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#18181E",       # tired ink pupils
    "eye-shine": "#FFE3A0",    # faint catchlight
    "lid": "#BA9643",          # heavy sulking half-closed eyelids
    "brows": "#544728",        # low sceptical brows & subtle chin silk stubble
    "mouth": "#3A2822",        # dry unimpressed flat frown
}

HEIGHT = 1.56

BIPED = Biped(
    spine=(
        (0.0, 0.720, -0.008),  # hips
        (0.0, 0.885, -0.004),  # spine (slight grunge slouch)
        (0.0, 1.055, 0.008),   # chest (slouched slightly forward)
        (0.0, 1.185, 0.018),   # neck
        (0.0, 1.250, 0.022),   # head (corn cob)
        (0.0, HEIGHT, 0.008),  # crown (top of corn cob & husk part)
    ),
    arm=(
        (0.165, 1.095, 0.010),  # slouched cardigan shoulder
        (0.205, 0.900, 0.022),  # elbow
        (0.168, 0.735, 0.068),  # wrist tucked close to cardigan pocket
        (0.145, 0.675, 0.088),  # fingertip
    ),
    leg=(
        (0.080, 0.710, -0.005), # hip
        (0.086, 0.390, 0.016),  # knee (ripped jeans!)
        (0.088, 0.085, -0.010), # ankle
        (0.088, 0.020, 0.130),  # Chuck Taylor toe
    ),
    back=(0.0, 1.040, -0.135),
    hand=(0.155, 0.705, 0.078),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)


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


def _add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    vert_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    n = len(vert_rings[0])
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(vert_rings[:-1], vert_rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
    if cap_bottom and len(vert_rings[0]) >= 3:
        try:
            faces.append(bm.faces.new(list(reversed(vert_rings[0]))))
        except ValueError:
            pass
    if cap_top and len(vert_rings[-1]) >= 3:
        try:
            faces.append(bm.faces.new(list(vert_rings[-1])))
        except ValueError:
            pass
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_ellipsoid(
    body: Body,
    centre: Point,
    rx: float,
    ry: float,
    rz: float,
    part: str,
    skin: Skin | None,
    segs: int = 10,
    rings: int = 6,
    tilt_x: float = 0.0,
    tilt_y: float = 0.0,
    tilt_z: float = 0.0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    segs = min(segs, 10)
    rings = min(rings, 6)
    cx, cy, cz = centre
    cxs, sxs = math.cos(tilt_x), math.sin(tilt_x)
    cys, sys_ = math.cos(tilt_y), math.sin(tilt_y)
    czs, szs = math.cos(tilt_z), math.sin(tilt_z)

    def _xform(lx: float, ly: float, lz: float) -> Point:
        y1 = ly * cxs - lz * sxs
        z1 = ly * sxs + lz * cxs
        x2 = lx * czs - y1 * szs
        y2 = lx * szs + y1 * czs
        x3 = x2 * cys + z1 * sys_
        z3 = -x2 * sys_ + z1 * cys
        return (cx + x3, cy + y2, cz + z3)

    bm = body.bm
    bottom = bm.verts.new(blender(_xform(0.0, -ry, 0.0)))
    top = bm.verts.new(blender(_xform(0.0, ry, 0.0)))
    lat_rings = []
    for ir in range(1, rings):
        phi = -0.5 * math.pi + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        ring_v = []
        for iseg in range(segs):
            th = 2.0 * math.pi * iseg / segs
            p = _xform(rx * cp * math.cos(th), ry * sp, rz * cp * math.sin(th))
            ring_v.append(bm.verts.new(blender(p)))
        lat_rings.append(ring_v)

    faces: list[bmesh.types.BMFace] = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bottom, lat_rings[0][j], lat_rings[0][i])))
    for r0, r1 in zip(lat_rings[:-1], lat_rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat_rings[-1][i], lat_rings[-1][j], top)))
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_tube(
    body: Body,
    points: Sequence[Point],
    radii: Sequence[float],
    part: str,
    skin: Skin | None,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    sides = min(sides, 8)
    vecs = [Vector(p) for p in points]
    rings: list[list[Point]] = []
    prev_n: Vector | None = None
    for idx, (pt, rad) in enumerate(zip(vecs, radii)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            t1 = (vecs[idx] - vecs[idx - 1]).normalized()
            t2 = (vecs[idx + 1] - vecs[idx]).normalized()
            tang = t1 + t2
            tang = tang.normalized() if tang.length > 1e-6 else t2

        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(tang.z) < 0.85 else Vector((1, 0, 0))
            nrm = tang.cross(ref).normalized()
        else:
            nrm = prev_n - tang * prev_n.dot(tang)
            if nrm.length < 1e-6:
                ref = Vector((0, 1, 0)) if abs(tang.y) < 0.85 else Vector((1, 0, 0))
                nrm = tang.cross(ref).normalized()
            else:
                nrm.normalize()
        prev_n = nrm
        binrm = tang.cross(nrm).normalized()
        ring_pts = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            p = pt + rad * (math.cos(ang) * nrm + math.sin(ang) * binrm)
            ring_pts.append((p.x, p.y, p.z))
        rings.append(ring_pts)
    return _add_loft(
        body,
        rings,
        part,
        skin,
        cap_bottom=cap_start,
        cap_top=cap_end,
        smooth=smooth,
    )


def _oval_ring(
    y: float,
    rx: float,
    rz: float,
    z_off: float = 0.0,
    x_off: float = 0.0,
    n: int = 14,
) -> list[Point]:
    n = min(n, 14)
    return [
        (
            x_off + rx * math.cos(2.0 * math.pi * i / n),
            y,
            z_off + rz * math.sin(2.0 * math.pi * i / n),
        )
        for i in range(n)
    ]


def _add_husk_blade(
    body: Body,
    spine_pts: Sequence[Point],
    widths: Sequence[float],
    thick: float,
    part: str,
    skin: Skin,
) -> None:
    """Create a flat, lank, tapered corn-husk ribbon hanging like straight 90s grunge hair."""
    vecs = [Vector(p) for p in spine_pts]
    bm = body.bm
    rings: list[list[Point]] = []
    for idx, (pt, w) in enumerate(zip(vecs, widths)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[idx + 1] - vecs[idx - 1]).normalized()
        # Outward radial direction from cob axis (0, pt.y, 0.015)
        rad_out = Vector((pt.x, 0.0, pt.z - 0.015))
        if rad_out.length < 1e-4:
            rad_out = Vector((1.0, 0.0, 0.0))
        else:
            rad_out.normalize()
        # Ribbon width runs tangent to the head circumference
        side_dir = tang.cross(rad_out)
        if side_dir.length < 1e-4:
            side_dir = Vector((1.0, 0.0, 0.0))
        else:
            side_dir.normalize()
        nrm = side_dir.cross(tang).normalized()
        # 6-point flat lenticular blade cross-section
        p_l = pt - side_dir * w
        p_r = pt + side_dir * w
        p_f1 = pt - side_dir * (w * 0.48) + nrm * thick
        p_f2 = pt + side_dir * (w * 0.48) + nrm * thick
        p_b2 = pt + side_dir * (w * 0.48) - nrm * thick
        p_b1 = pt - side_dir * (w * 0.48) - nrm * thick
        rings.append([(q.x, q.y, q.z) for q in (p_l, p_f1, p_f2, p_r, p_b2, p_b1)])
    _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=True)


def add_corn_head_and_husks(body: Body) -> None:
    """Yellow corn-on-the-cob head with plump kernel rows, lank dried-blonde husk curtains parted
    down the middle like 90s grunge hair, and a bored, heavy-lidded sulking expression."""
    # Cob stem neck
    neck_rings = [
        _oval_ring(1.135, 0.072, 0.068, 0.014, n=12),
        _oval_ring(1.195, 0.074, 0.070, 0.018, n=12),
        _oval_ring(1.245, 0.088, 0.084, 0.020, n=12),
    ]
    _add_loft(body, neck_rings, "cob-shade", blend((1.14, "chest"), (1.19, "neck"), (1.24, "head"), soft=0.03))

    # Tall rounded cylindrical-tapered yellow corn cob head (y = 1.23 .. 1.545)
    cob_levels = [
        (1.230, 0.082, 0.078, 0.020),
        (1.275, 0.104, 0.100, 0.022),
        (1.345, 0.112, 0.108, 0.022),
        (1.425, 0.110, 0.106, 0.018),
        (1.488, 0.096, 0.092, 0.014),
        (1.530, 0.068, 0.066, 0.010),
        (1.552, 0.026, 0.026, 0.008),
    ]
    cob_rings = [_oval_ring(y, rx, rz, z_off, n=14) for y, rx, rz, z_off in cob_levels]
    _add_loft(body, cob_rings, "cob-main", "head")

    # Sculpted plump corn-kernel bands around forehead, cheeks & crown so the cob texture pops!
    # Keep eye/mouth zone clear so facial expression reads crisply.
    kernel_rows = [
        (1.472, 0.102, 0.098, 0.015, [-150, -110, -70, -30, 10, 50, 90, 130, 170]),
        (1.430, 0.111, 0.107, 0.018, [-145, -105, -65, -20, 20, 65, 105, 145, 180]),
        (1.385, 0.113, 0.109, 0.020, [-150, -110, -75, 75, 110, 150, 180]),
        (1.335, 0.112, 0.108, 0.022, [-145, -105, -70, 70, 105, 145, 180]),
        (1.288, 0.106, 0.102, 0.022, [-140, -100, -60, -25, 25, 60, 100, 140, 180]),
    ]
    for ky, krx, krz, kz0, degs in kernel_rows:
        for deg in degs:
            ang = math.radians(deg)
            px = krx * math.sin(ang)
            pz = kz0 + krz * math.cos(ang)
            _add_ellipsoid(
                body,
                (px, ky, pz),
                0.019,
                0.016,
                0.014,
                "cob-kernel",
                "head",
                segs=6,
                rings=4,
                tilt_y=-ang,
            )

    # === LANK BLONDE CORN-HUSK GRUNGE HAIR (centre-parted curtain blades hanging to shoulders!) ===
    husk_skin = blend((1.12, "chest"), (1.26, "head"), soft=0.06)

    # Centre-part crown ridge where the husks split left & right
    _add_tube(
        body,
        [(0.0, 1.540, 0.052), (0.0, 1.560, 0.010), (0.0, 1.545, -0.042)],
        [0.018, 0.022, 0.020],
        "husk-blonde",
        "head",
        sides=6,
    )

    # Front-curtain lank grunge husk locks framing his face (one straggly lock dipping near right eye!)
    husk_blades = [
        # Right front straggly curtain (dips coolly past right brow/temple!)
        ([(-0.008, 1.552, 0.038), (-0.068, 1.515, 0.088), (-0.112, 1.395, 0.106), (-0.128, 1.255, 0.095), (-0.118, 1.155, 0.082)],
         [0.028, 0.040, 0.042, 0.032, 0.010], "husk-blonde"),
        # Left front curtain
        ([(0.008, 1.552, 0.038), (0.072, 1.518, 0.082), (0.118, 1.400, 0.096), (0.132, 1.265, 0.085), (0.122, 1.168, 0.072)],
         [0.028, 0.040, 0.042, 0.032, 0.010], "husk-blonde"),
        # Stray wispy grunge lock drooping over right forehead
        ([(-0.005, 1.545, 0.056), (-0.042, 1.495, 0.112), (-0.064, 1.425, 0.122)],
         [0.016, 0.020, 0.006], "husk-blonde"),
        # Mid-side hanging husk curtains (left & right)
        ([(0.015, 1.552, 0.005), (0.105, 1.500, 0.025), (0.145, 1.365, 0.020), (0.152, 1.215, 0.010), (0.138, 1.115, 0.005)],
         [0.030, 0.044, 0.048, 0.036, 0.012], "husk-blonde"),
        ([(-0.015, 1.552, 0.005), (-0.105, 1.500, 0.025), (-0.145, 1.365, 0.020), (-0.152, 1.215, 0.010), (-0.138, 1.115, 0.005)],
         [0.030, 0.044, 0.048, 0.036, 0.012], "husk-blonde"),
        # Rear-side greenish-blonde outer husk leaves draping down back of shoulders
        ([(0.015, 1.545, -0.025), (0.095, 1.485, -0.055), (0.125, 1.340, -0.085), (0.122, 1.190, -0.095), (0.108, 1.090, -0.088)],
         [0.030, 0.046, 0.050, 0.040, 0.014], "husk-green"),
        ([(-0.015, 1.545, -0.025), (-0.095, 1.485, -0.055), (-0.125, 1.340, -0.085), (-0.122, 1.190, -0.095), (-0.108, 1.090, -0.088)],
         [0.030, 0.046, 0.050, 0.040, 0.014], "husk-green"),
        # Back-centre full straight grunge curtain (blonde outer + sage under-layer)
        ([(0.000, 1.548, -0.032), (0.000, 1.475, -0.098), (0.000, 1.320, -0.125), (0.000, 1.170, -0.122), (0.000, 1.075, -0.105)],
         [0.038, 0.056, 0.062, 0.048, 0.016], "husk-blonde"),
    ]
    for pts, widths, mat in husk_blades:
        _add_husk_blade(body, pts, widths, 0.009, mat, husk_skin)

    # === SULKING HEAVY-LIDDED 90s GRUNGE FACE ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.042, 1.375, 0.118
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.018, 0.012, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.25)
        # Heavy bored half-closed upper eyelid
        _add_ellipsoid(body, (ex, ey + 0.008, ez + 0.005), 0.023, 0.012, 0.014, "lid", "head", segs=8, rings=5, tilt_y=-sx * 0.25)
        # Pupil + faint catchlight
        _add_ellipsoid(body, (ex + sx * 0.001, ey - 0.002, ez + 0.009), 0.010, 0.010, 0.006, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.25)
        _add_ellipsoid(body, (ex + sx * 0.004, ey + 0.002, ez + 0.013), 0.0035, 0.0035, 0.003, "eye-shine", "head", segs=5, rings=3)
        # Low, flat, slightly sceptical eyebrows
        brow_pts = [
            (sx * 0.020, 1.396, 0.128),
            (sx * 0.044, 1.400, 0.125),
            (sx * 0.068, 1.394, 0.112),
        ]
        _add_tube(body, brow_pts, [0.005, 0.006, 0.0045], "brows", "head", sides=5)

    # Small cob nose
    _add_ellipsoid(body, (0.0, 1.348, 0.130), 0.012, 0.011, 0.012, "cob-main", "head", segs=7, rings=4)

    # Flat unimpressed grunge frown
    mouth_pts = [
        (-0.028, 1.312, 0.118),
        (-0.008, 1.316, 0.126),
        (0.012, 1.316, 0.126),
        (0.028, 1.311, 0.118),
    ]
    _add_tube(body, mouth_pts, [0.004, 0.0055, 0.0055, 0.004], "mouth", "head", sides=6)

    # Subtle scraggly corn-silk chin stubble tuft
    _add_ellipsoid(body, (0.0, 1.288, 0.118), 0.018, 0.010, 0.009, "brows", "head", segs=6, rings=4)


def add_cardigan_and_tee(body: Body) -> None:
    """Faded striped grunge T-shirt under an oversized, slouchy, moth-eaten moss-green knit
    cardigan with ribbed placket, sagging pockets, mismatched horn buttons, and moth holes."""
    # === FADED STRIPED CHARCOAL/CREAM GRUNGE UNDERSHIRT ===
    tee_levels = [
        (0.750, 0.122, 0.094, 0.000),
        (0.865, 0.125, 0.096, 0.002),
        (0.960, 0.132, 0.100, 0.006),
        (1.060, 0.142, 0.102, 0.010),
        (1.135, 0.126, 0.092, 0.012),
        (1.170, 0.080, 0.072, 0.014),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in tee_levels], "tee-dark", TORSO_SKIN)

    # Faded cream grunge chest stripe on tee
    stripe_rings = [
        _oval_ring(0.955, 0.135, 0.103, 0.006, n=12),
        _oval_ring(1.015, 0.140, 0.105, 0.008, n=12),
    ]
    _add_loft(body, stripe_rings, "tee-stripe", TORSO_SKIN)

    # Jeans pelvis beneath cardigan hem
    pelvis_rings = [
        _oval_ring(0.665, 0.124, 0.096, -0.006, n=12),
        _oval_ring(0.750, 0.128, 0.098, -0.004, n=12),
        _oval_ring(0.825, 0.124, 0.094, -0.002, n=12),
    ]
    _add_loft(body, pelvis_rings, "jeans", TORSO_SKIN)

    # === OVERSIZED MOTH-EATEN MOSS-GREEN KNIT CARDIGAN ===
    # Slouchy, hangs down past hips, deep V-neck front opening
    bm = body.bm
    card_levels = [
        (0.655, 0.154, 0.122, -0.004, 24),  # loose slouchy cardigan hem
        (0.755, 0.148, 0.118, -0.002, 20),
        (0.875, 0.144, 0.114, 0.002, 18),
        (0.995, 0.154, 0.118, 0.007, 22),
        (1.095, 0.160, 0.116, 0.010, 30),   # wide slouchy cardigan shoulders
        (1.158, 0.104, 0.088, 0.010, 38),
    ]
    n_arc = 14
    outer_rows, inner_rows = [], []
    thk = 0.012
    for y, crx, crz, z_off, gap_deg in card_levels:
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        o_row, i_row = [], []
        for i in range(n_arc + 1):
            ang = a_start + (i / n_arc) * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            o_row.append(bm.verts.new(blender((crx * sa, y, z_off + crz * ca))))
            i_row.append(bm.verts.new(blender(((crx - thk) * sa, y, z_off + (crz - thk) * ca))))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    cfaces: list[bmesh.types.BMFace] = []
    for r in range(len(card_levels) - 1):
        for i in range(n_arc):
            cfaces.append(bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i])))
            cfaces.append(bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1])))
    for i in range(n_arc):
        cfaces.append(bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1])))
        cfaces.append(bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i])))
    for r in range(len(card_levels) - 1):
        cfaces.append(bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0])))
        cfaces.append(bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1])))
    _assign_part_and_skin(body, cfaces, "cardigan", TORSO_SKIN, smooth=True)

    # Ribbed cardigan front V-placket + mismatched buttons + sagging hip pockets
    for sx in (1, -1):
        placket_pts = [
            (sx * 0.064, 0.665, 0.114),
            (sx * 0.052, 0.875, 0.114),
            (sx * 0.068, 1.040, 0.114),
            (sx * 0.072, 1.150, 0.078),
        ]
        _add_tube(body, placket_pts, [0.013, 0.013, 0.013, 0.012], "cardigan-rib", TORSO_SKIN, sides=6)
        # Sagging knit hip pocket
        _add_ellipsoid(body, (sx * 0.104, 0.745, 0.088), 0.036, 0.042, 0.016, "cardigan-rib", TORSO_SKIN, segs=7, rings=4, tilt_y=-sx * 0.55)

    # 3 dark horn buttons down left placket (leaving bottom undone/missing for authentic grunge look!)
    for by, bz in ((0.960, 0.123), (0.870, 0.123), (0.780, 0.121)):
        _add_ellipsoid(body, (0.055, by, bz), 0.008, 0.008, 0.006, "button", TORSO_SKIN, segs=6, rings=4)

    # === MOTH-EATEN HOLES on cardigan (flush dark recessed spots!) ===
    def _card_surface(sy: float, deg: float) -> Point:
        ang = math.radians(deg)
        for (y0, rx0, rz0, z0, _), (y1, rx1, rz1, z1, _) in zip(card_levels[:-1], card_levels[1:]):
            if y0 <= sy <= y1:
                t = (sy - y0) / max(y1 - y0, 1e-6)
                rx = rx0 + t * (rx1 - rx0)
                rz = rz0 + t * (rz1 - rz0)
                zo = z0 + t * (z1 - z0)
                return (rx * math.sin(ang), sy, zo + rz * math.cos(ang))
        return (0.0, sy, 0.12)

    moth_holes = [
        (0.715, -44, 0.015, 0.011),
        (0.915, 58, 0.012, 0.010),
        (1.020, -48, 0.013, 0.009),
        (0.790, 145, 0.016, 0.012),
        (0.985, -135, 0.014, 0.011),
    ]
    for my, deg, rx_h, ry_h in moth_holes:
        _add_ellipsoid(
            body,
            _card_surface(my, deg),
            rx_h,
            ry_h,
            0.006,
            "moth-hole",
            TORSO_SKIN,
            segs=6,
            rings=4,
            tilt_y=-math.radians(deg),
        )


def add_arms(body: Body) -> None:
    """Slouchy oversized moss-green cardigan sleeves (too long, bunched at wrists) + yellow corn hands."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Dropped slouchy knit shoulder
        _add_ellipsoid(body, tuple(sh), 0.052, 0.050, 0.050, "cardigan", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)

        # Baggy knit upper sleeve
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.050, 0.048, 0.046], "cardigan", u_arm, sides=8)

        # Moth-hole patch on right elbow!
        if side == "r":
            _add_ellipsoid(body, tuple(el + Vector((-0.036, 0.0, -0.022))), 0.014, 0.016, 0.010, "moth-hole", u_arm, segs=6, rings=4)

        # Baggy knit forearm sleeve extending right over wrist
        cuff_pos = el.lerp(wr, 0.88)
        _add_tube(body, [tuple(el), tuple(el.lerp(cuff_pos, 0.5)), tuple(cuff_pos)], [0.046, 0.044, 0.045], "cardigan", f_arm, sides=8)
        # Stretched ribbed cuff bunched over wrist
        _add_tube(body, [tuple(cuff_pos), tuple(wr.lerp(ft, 0.18))], [0.043, 0.040], "cardigan-rib", f_arm, sides=8)

        # Yellow cob-skin hands peeking casually out of too-long cardigan sleeves
        palm = wr.lerp(ft, 0.52)
        _add_tube(body, [tuple(wr), tuple(palm)], [0.024, 0.025], "cob-main", hand_b, sides=7)
        _add_ellipsoid(body, tuple(palm), 0.024, 0.028, 0.020, "cob-main", hand_b, segs=7, rings=5)
        _add_tube(body, [tuple(palm), tuple(wr.lerp(ft, 0.94))], [0.020, 0.012], "cob-main", hand_b, sides=6)


def add_ripped_jeans_and_sneakers(body: Body) -> None:
    """Baggy faded 90s ripped jeans with frayed horizontal knee tears showing yellow cob knees +
    scuffed black-and-cream canvas high-top sneakers grounded flush at y=0."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Relaxed baggy 90s jeans thigh
        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)],
            [0.068, 0.062, 0.058],
            "jeans",
            thigh_b,
            sides=8,
        )
        # Baggy shin with slight slouch over high-top sneakers
        _add_tube(
            body,
            [tuple(knee), tuple(knee.lerp(ank, 0.5)), tuple(ank + Vector((0, 0.015, 0)))],
            [0.058, 0.054, 0.056],
            "jeans",
            shin_b,
            sides=8,
        )

        # === SIGNATURE RIPPED KNEE TEARS (big tear on left knee, smaller slash on right knee!) ===
        rip_y = knee.y + (0.008 if sx == 1 else -0.018)
        rip_h = 0.024 if sx == 1 else 0.016
        rip_w = 0.044 if sx == 1 else 0.034
        # Yellow cob knee peeking through the rip
        _add_ellipsoid(
            body,
            (knee.x, rip_y, knee.z + 0.052),
            rip_w,
            rip_h,
            0.014,
            "cob-main",
            shin_b,
            segs=8,
            rings=5,
        )
        # Pale frayed horizontal denim threads across the rip top & bottom edges!
        for dy_f in (-rip_h * 0.85, 0.0, rip_h * 0.85):
            _add_tube(
                body,
                [(knee.x - rip_w * 0.92, rip_y + dy_f, knee.z + 0.058), (knee.x + rip_w * 0.92, rip_y + dy_f, knee.z + 0.058)],
                [0.004, 0.004],
                "fray",
                shin_b,
                sides=5,
            )

        # === BATTERED BLACK-AND-CREAM CANVAS HIGH-TOP SNEAKERS (grounded flush at y=0.000) ===
        bx = ank.x
        # High-top black canvas upper
        upper_pts = [
            (bx - 0.042, 0.022, -0.048), (bx + 0.042, 0.022, -0.048),
            (bx - 0.045, 0.022, 0.068),  (bx + 0.045, 0.022, 0.068),
            (bx - 0.040, 0.095, -0.040), (bx + 0.040, 0.095, -0.040),
            (bx - 0.042, 0.062, 0.058),  (bx + 0.042, 0.062, 0.058),
        ]
        faces = body.hull(upper_pts, "sneaker", foot_b)
        for f in faces:
            f.smooth = True

        # Classic cream rubber shell toe-cap!
        toe_pts = [
            (bx - 0.044, 0.020, 0.064), (bx + 0.044, 0.020, 0.064),
            (bx - 0.036, 0.020, 0.128), (bx + 0.036, 0.020, 0.128),
            (bx, 0.022, 0.144),
            (bx - 0.038, 0.058, 0.064), (bx + 0.038, 0.058, 0.064),
            (bx - 0.028, 0.046, 0.122), (bx + 0.028, 0.046, 0.122),
            (bx, 0.040, 0.138),
        ]
        tfaces = body.hull(toe_pts, "rubber", foot_b)
        for f in tfaces:
            f.smooth = True

        # Thick cream vulcanised foxing midsole + dark outsole flush at y = 0.000
        mid_pts = [
            (bx - 0.046, 0.006, -0.052), (bx + 0.046, 0.006, -0.052),
            (bx - 0.048, 0.006, 0.068),  (bx + 0.048, 0.006, 0.068),
            (bx - 0.039, 0.006, 0.132),  (bx + 0.039, 0.006, 0.132),
            (bx, 0.006, 0.147),
            (bx - 0.045, 0.024, -0.050), (bx + 0.045, 0.024, -0.050),
            (bx - 0.047, 0.024, 0.068),  (bx + 0.047, 0.024, 0.068),
            (bx - 0.038, 0.024, 0.130),  (bx + 0.038, 0.024, 0.130),
            (bx, 0.024, 0.145),
        ]
        body.hull(mid_pts, "rubber", foot_b)

        out_pts = [
            (bx - 0.046, 0.000, -0.052), (bx + 0.046, 0.000, -0.052),
            (bx - 0.048, 0.000, 0.068),  (bx + 0.048, 0.000, 0.068),
            (bx - 0.039, 0.000, 0.132),  (bx + 0.039, 0.000, 0.132),
            (bx, 0.000, 0.147),
            (bx - 0.046, 0.008, -0.052), (bx + 0.046, 0.008, -0.052),
            (bx - 0.048, 0.008, 0.068),  (bx + 0.048, 0.008, 0.068),
            (bx - 0.039, 0.008, 0.132),  (bx + 0.039, 0.008, 0.132),
            (bx, 0.008, 0.147),
        ]
        body.hull(out_pts, "sole", foot_b)

        # Cream laces across vamp
        for ly, lz in ((0.054, 0.056), (0.068, 0.046), (0.082, 0.036)):
            _add_tube(body, [(bx - 0.022, ly, lz), (bx + 0.022, ly, lz)], [0.004, 0.004], "rubber", foot_b, sides=5)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("kurt-cobbain", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_corn_head_and_husks(body)
    add_cardigan_and_tee(body)
    add_arms(body)
    add_ripped_jeans_and_sneakers(body)

    body.finish("kurt-cobbain", rig.object)

    style = Style(stride=0.82, knee=0.84, waddle=3.5, head=(4.5, -2.5, 2.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Kurt Cobb-ain (#339), Holding Pen grunge corn-on-the-cob.")
    build(args.out, args.previews)
