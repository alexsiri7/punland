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
    "cob-kernel": "#E3C56F",   # crisp faceted golden corn kernels
    "cob-shade": "#AF893D",    # deep kernel crevices & cob stem
    "husk-blonde": "#CFC282",  # lank dried-blonde grunge corn-husk hair
    "husk-green": "#6C7D4B",   # muted olive-husk collar leaves & outer husks
    "cardigan": "#5A6C50",     # moth-eaten 90s moss-olive knit cardigan
    "cardigan-rib": "#45553D", # darker ribbed placket, lapels, cuffs & pocket trim
    "moth-hole": "#2B2D35",    # dark moth-eaten holes showing undershirt depth
    "button": "#3D2B24",       # mismatched dark horn cardigan buttons
    "tee-dark": "#3A3C46",     # faded charcoal grunge undershirt
    "tee-stripe": "#C8C2B4",   # faded cream stripe across grunge tee
    "jeans": "#475B75",        # faded worn 90s blue denim jeans
    "jeans-dark": "#35455A",   # cuffed hem & shadow seam accent
    "fray": "#C9C5BD",         # frayed pale denim threads around knee rips
    "sneaker": "#2A2B33",      # battered black canvas high-top uppers
    "rubber": "#DCD6C8",       # scuffed cream rubber toe-caps, laces & foxing
    "sole": "#1E1F25",         # dark sneaker outsole
    "eyes": "#EAE6DE",         # warm ivory sclera (face.ts)
    "pupils": "#18181E",       # tired ink pupils (face.ts)
    "eye-shine": "#FFE3A0",    # faint catchlight (face.ts)
    "eyelids": "#BA9643",      # heavy sulking half-closed eyelids (face.ts)
    "brows": "#544728",        # low sceptical brows (face.ts)
    "stubble": "#7D6B3C",      # scraggly corn-silk chin stubble (separate from brows!)
    "mouth": "#3A2822",        # dry unimpressed flat frown (face.ts)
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
        (0.172, 0.735, 0.068),  # wrist near cardigan pocket
        (0.150, 0.668, 0.092),  # fingertip
    ),
    leg=(
        (0.080, 0.710, -0.005), # hip
        (0.086, 0.390, 0.016),  # knee (ripped jeans!)
        (0.088, 0.085, -0.010), # ankle
        (0.088, 0.020, 0.130),  # high-top sneaker toe
    ),
    back=(0.0, 1.040, -0.135),
    hand=(0.160, 0.702, 0.080),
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


def _add_box(
    body: Body,
    centre: Point,
    hx: float,
    hy: float,
    hz: float,
    part: str,
    skin: Skin | None,
    yaw: float = 0.0,
    pitch: float = 0.0,
    roll: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = centre
    cyw, syw = math.cos(yaw), math.sin(yaw)
    cpt, spt = math.cos(pitch), math.sin(pitch)
    crl, srl = math.cos(roll), math.sin(roll)

    def _xf(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * crl - ly * srl
        y1 = lx * srl + ly * crl
        y2 = y1 * cpt - lz * spt
        z2 = y1 * spt + lz * cpt
        x3 = x1 * cyw + z2 * syw
        z3 = -x1 * syw + z2 * cyw
        return (cx + x3, cy + y2, cz + z3)

    bm = body.bm
    corners = [
        bm.verts.new(blender(_xf(sx * hx, sy * hy, sz * hz)))
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]
    quad_idx = [
        (0, 2, 6, 4), (1, 5, 7, 3),
        (0, 1, 3, 2), (4, 6, 7, 5),
        (0, 4, 5, 1), (2, 3, 7, 6),
    ]
    faces = [bm.faces.new([corners[i] for i in q]) for q in quad_idx]
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _oval_ring(
    y: float,
    rx: float,
    rz: float,
    z_off: float = 0.0,
    x_off: float = 0.0,
    n: int = 12,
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
    """Create an angular, lank, tapered corn-husk ribbon hanging like straight 90s grunge hair."""
    vecs = [Vector(p) for p in spine_pts]
    rings: list[list[Point]] = []
    for idx, (pt, w) in enumerate(zip(vecs, widths)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[idx + 1] - vecs[idx - 1]).normalized()
        rad_out = Vector((pt.x, 0.0, pt.z - 0.015))
        if rad_out.length < 1e-4:
            rad_out = Vector((1.0, 0.0, 0.0))
        else:
            rad_out.normalize()
        side_dir = tang.cross(rad_out)
        if side_dir.length < 1e-4:
            side_dir = Vector((1.0, 0.0, 0.0))
        else:
            side_dir.normalize()
        nrm = side_dir.cross(tang).normalized()
        p_l = pt - side_dir * w
        p_f1 = pt - side_dir * (w * 0.48) + nrm * thick
        p_f2 = pt + side_dir * (w * 0.48) + nrm * thick
        p_r = pt + side_dir * w
        p_b2 = pt + side_dir * (w * 0.48) - nrm * thick
        p_b1 = pt - side_dir * (w * 0.48) - nrm * thick
        rings.append([(q.x, q.y, q.z) for q in (p_l, p_f1, p_f2, p_r, p_b2, p_b1)])
    _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=False)


def add_corn_head_and_husks(body: Body) -> None:
    """Sculpted angular yellow corn-on-the-cob head with flush geometric tiled kernel rows,
    peeling green husk collar leaves at the neck, lank centre-parted dried-blonde grunge husk
    hair, heavy-lidded sulking eyes (full `face.ts` contract), and separate corn-silk stubble."""
    # Cob stem neck
    neck_rings = [
        _oval_ring(1.135, 0.070, 0.066, 0.014, n=10),
        _oval_ring(1.195, 0.072, 0.068, 0.018, n=10),
        _oval_ring(1.245, 0.086, 0.082, 0.020, n=10),
    ]
    _add_loft(body, neck_rings, "cob-shade", blend((1.14, "chest"), (1.19, "neck"), (1.24, "head"), soft=0.03), smooth=False)

    # Peeling green corn-husk collar leaves flaring out neatly around his neck above the tee!
    collar_skin = blend((1.14, "chest"), (1.21, "neck"), soft=0.03)
    for deg in (-145, -80, -32, 32, 80, 145):
        a = math.radians(deg)
        sa, ca = math.sin(a), math.cos(a)
        _add_husk_blade(
            body,
            [
                (0.068 * sa, 1.152, 0.014 + 0.064 * ca),
                (0.098 * sa, 1.196, 0.016 + 0.092 * ca),
                (0.118 * sa, 1.236, 0.016 + 0.110 * ca),
            ],
            [0.024, 0.030, 0.008],
            0.006,
            "husk-green",
            collar_skin,
        )

    # Angular sculpted yellow corn-cob head with subtle stepped kernel-band contour (y = 1.23 .. 1.552)
    cob_levels = [
        (1.230, 0.076, 0.074, 0.020),  # tapered cob chin
        (1.272, 0.100, 0.098, 0.022),  # angular jaw
        (1.345, 0.112, 0.108, 0.022),  # cheekbones
        (1.425, 0.110, 0.106, 0.018),  # brow
        (1.488, 0.094, 0.090, 0.014),  # upper cob taper
        (1.532, 0.066, 0.064, 0.010),  # cob crown taper
        (1.554, 0.026, 0.026, 0.008),  # cob tip
    ]
    cob_rings = [_oval_ring(y, rx, rz, z_off, n=12) for y, rx, rz, z_off in cob_levels]
    _add_loft(body, cob_rings, "cob-main", "head", smooth=False)

    # Clean, flush, tiled rectangular corn-kernel rows across forehead, crown & cheeks (NO pimple balls on chin!)
    kernel_rows = [
        (1.505, 0.082, 0.078, 0.012, [-140, -100, -60, -22, 22, 60, 100, 140, 180], 0.016, 0.014),
        (1.466, 0.101, 0.097, 0.015, [-145, -105, -65, -24, 0, 24, 65, 105, 145, 180], 0.017, 0.014),
        (1.430, 0.110, 0.106, 0.018, [-140, -100, -62, -26, 0, 26, 62, 100, 140, 180], 0.017, 0.014),
        (1.388, 0.112, 0.108, 0.020, [-145, -108, -74, 74, 108, 145, 180], 0.017, 0.014),
        (1.342, 0.111, 0.107, 0.022, [-145, -108, -74, 74, 108, 145, 180], 0.017, 0.014),
        (1.298, 0.104, 0.100, 0.022, [-140, -104, -68, 68, 104, 140, 180], 0.016, 0.013),
    ]
    for ky, krx, krz, kz0, degs, kw, kh in kernel_rows:
        for deg in degs:
            ang = math.radians(deg)
            # Sit flush on the cob surface (slight 0.005 m proud faceted pillow, not a round wart!)
            px = (krx - 0.002) * math.sin(ang)
            pz = kz0 + (krz - 0.002) * math.cos(ang)
            _add_box(body, (px, ky, pz), kw, kh, 0.007, "cob-kernel", "head", yaw=ang)

    # === LANK BLONDE CORN-HUSK GRUNGE HAIR (angular centre-parted curtain blades!) ===
    husk_skin = blend((1.12, "chest"), (1.26, "head"), soft=0.06)

    _add_tube(
        body,
        [(0.0, 1.542, 0.052), (0.0, 1.560, 0.010), (0.0, 1.546, -0.042)],
        [0.016, 0.020, 0.018],
        "husk-blonde",
        "head",
        sides=5,
        smooth=False,
    )

    husk_blades = [
        # Right front straggly curtain dipping past right temple/cheek
        ([(-0.008, 1.552, 0.038), (-0.072, 1.515, 0.088), (-0.116, 1.392, 0.104), (-0.132, 1.250, 0.092), (-0.116, 1.148, 0.078)],
         [0.028, 0.042, 0.044, 0.034, 0.009], "husk-blonde"),
        # Left front curtain
        ([(0.008, 1.552, 0.038), (0.076, 1.518, 0.082), (0.122, 1.398, 0.094), (0.136, 1.260, 0.082), (0.120, 1.162, 0.070)],
         [0.028, 0.042, 0.044, 0.034, 0.009], "husk-blonde"),
        # Messy iconic grunge bang drooping diagonally over right forehead
        ([(-0.006, 1.545, 0.056), (-0.045, 1.495, 0.114), (-0.074, 1.420, 0.124)],
         [0.016, 0.022, 0.006], "husk-blonde"),
        # Second wispy strand on left brow
        ([(0.010, 1.544, 0.054), (0.056, 1.498, 0.106), (0.082, 1.438, 0.114)],
         [0.014, 0.018, 0.005], "husk-blonde"),
        # Mid-side hanging husk curtains (left & right)
        ([(0.015, 1.552, 0.005), (0.110, 1.498, 0.024), (0.150, 1.362, 0.018), (0.156, 1.210, 0.008), (0.138, 1.105, 0.004)],
         [0.030, 0.046, 0.050, 0.038, 0.011], "husk-blonde"),
        ([(-0.015, 1.552, 0.005), (-0.110, 1.498, 0.024), (-0.150, 1.362, 0.018), (-0.156, 1.210, 0.008), (-0.138, 1.105, 0.004)],
         [0.030, 0.046, 0.050, 0.038, 0.011], "husk-blonde"),
        # Rear-side greenish-olive outer husk leaves draping down back of shoulders
        ([(0.015, 1.545, -0.025), (0.098, 1.482, -0.058), (0.128, 1.335, -0.088), (0.124, 1.185, -0.098), (0.106, 1.080, -0.090)],
         [0.030, 0.048, 0.052, 0.042, 0.013], "husk-green"),
        ([(-0.015, 1.545, -0.025), (-0.098, 1.482, -0.058), (-0.128, 1.335, -0.088), (-0.124, 1.185, -0.098), (-0.106, 1.080, -0.090)],
         [0.030, 0.048, 0.052, 0.042, 0.013], "husk-green"),
        # Back-centre full straight grunge curtain
        ([(0.000, 1.548, -0.032), (0.000, 1.472, -0.100), (0.000, 1.318, -0.128), (0.000, 1.168, -0.124), (0.000, 1.068, -0.106)],
         [0.040, 0.060, 0.064, 0.050, 0.015], "husk-blonde"),
    ]
    for pts, widths, mat in husk_blades:
        _add_husk_blade(body, pts, widths, 0.009, mat, husk_skin)

    # === SULKING HEAVY-LIDDED 90s GRUNGE FACE (full face.ts material contract!) ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.042, 1.375, 0.118
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.018, 0.012, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.25)
        # Heavy bored half-closed upper eyelid (`eyelids` for face.ts!)
        _add_ellipsoid(body, (ex, ey + 0.008, ez + 0.005), 0.023, 0.012, 0.014, "eyelids", "head", segs=8, rings=4, tilt_y=-sx * 0.25)
        _add_ellipsoid(body, (ex + sx * 0.001, ey - 0.002, ez + 0.009), 0.010, 0.010, 0.006, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.25)
        _add_ellipsoid(body, (ex + sx * 0.004, ey + 0.002, ez + 0.013), 0.0035, 0.0035, 0.003, "eye-shine", "head", segs=5, rings=3)
        brow_pts = [
            (sx * 0.020, 1.398, 0.128),
            (sx * 0.044, 1.402, 0.125),
            (sx * 0.068, 1.395, 0.112),
        ]
        _add_tube(body, brow_pts, [0.005, 0.0065, 0.0045], "brows", "head", sides=5, smooth=False)

    # Angular sculpted cob nose bridge
    _add_tube(
        body,
        [(0.0, 1.372, 0.124), (0.0, 1.346, 0.136), (0.0, 1.338, 0.128)],
        [0.008, 0.012, 0.008],
        "cob-main",
        "head",
        sides=5,
        smooth=False,
    )

    # Flat unimpressed grunge frown (`mouth` for face.ts)
    mouth_pts = [
        (-0.028, 1.312, 0.118),
        (-0.008, 1.316, 0.126),
        (0.012, 1.316, 0.126),
        (0.028, 1.311, 0.118),
    ]
    _add_tube(body, mouth_pts, [0.004, 0.0055, 0.0055, 0.004], "mouth", "head", sides=5, smooth=False)

    # Subtle scraggly corn-silk chin stubble (`stubble` — separate from `brows`!)
    _add_box(body, (0.0, 1.286, 0.114), 0.014, 0.007, 0.006, "stubble", "head")


def add_cardigan_and_tee(body: Body) -> None:
    """Faded striped grunge T-shirt under an oversized, slouchy, angular moth-eaten moss-green
    knit cardigan with folded V-neck lapels, ribbed hem, sagging patch pockets, mismatched horn
    buttons, and recessed moth holes."""
    tee_levels = [
        (0.750, 0.122, 0.094, 0.000),
        (0.865, 0.125, 0.096, 0.002),
        (0.960, 0.132, 0.100, 0.006),
        (1.060, 0.142, 0.102, 0.010),
        (1.135, 0.126, 0.092, 0.012),
        (1.170, 0.080, 0.072, 0.014),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in tee_levels], "tee-dark", TORSO_SKIN, smooth=False)

    # Faded twin cream grunge stripes across tee
    for y0, y1, rx, rz, zo in ((0.960, 1.005, 0.138, 0.105, 0.007), (0.865, 0.895, 0.129, 0.100, 0.003)):
        _add_loft(body, [_oval_ring(y0, rx, rz, zo, n=12), _oval_ring(y1, rx, rz, zo, n=12)], "tee-stripe", TORSO_SKIN, smooth=False)

    # Jeans pelvis beneath cardigan hem
    pelvis_rings = [
        _oval_ring(0.665, 0.124, 0.096, -0.006, n=12),
        _oval_ring(0.750, 0.128, 0.098, -0.004, n=12),
        _oval_ring(0.825, 0.124, 0.094, -0.002, n=12),
    ]
    _add_loft(body, pelvis_rings, "jeans", TORSO_SKIN, smooth=False)

    # Oversized slouchy moss-green knit cardigan (crisp facets, wider slouch at hem & shoulders!)
    bm = body.bm
    card_levels = [
        (0.648, 0.160, 0.126, -0.004, 24),  # loose slouchy cardigan hem
        (0.755, 0.152, 0.120, -0.002, 20),
        (0.875, 0.146, 0.114, 0.002, 18),
        (0.995, 0.156, 0.118, 0.007, 22),
        (1.095, 0.164, 0.118, 0.010, 30),   # dropped slouchy cardigan shoulders
        (1.158, 0.106, 0.088, 0.010, 38),
    ]
    n_arc = 12
    outer_rows, inner_rows = [], []
    thk = 0.013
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
    _assign_part_and_skin(body, cfaces, "cardigan", TORSO_SKIN, smooth=False)

    # Darker ribbed bottom hem trim around cardigan
    hem_pts = [
        (0.163 * math.sin(a), 0.654, -0.004 + 0.129 * math.cos(a))
        for a in (math.radians(24 + 312 * i / 14) for i in range(15))
    ]
    _add_tube(body, hem_pts, [0.015] * len(hem_pts), "cardigan-rib", TORSO_SKIN, sides=5, smooth=False)

    # Folded ribbed cardigan shawl-collar / V-placket + structured sagging knit pockets!
    for sx in (1, -1):
        placket_pts = [
            (sx * 0.066, 0.658, 0.118),
            (sx * 0.054, 0.875, 0.116),
            (sx * 0.070, 1.040, 0.116),
            (sx * 0.076, 1.152, 0.078),
            (sx * 0.048, 1.162, -0.036),
        ]
        _add_tube(body, placket_pts, [0.015, 0.015, 0.016, 0.015, 0.014], "cardigan-rib", TORSO_SKIN, sides=5, smooth=False)
        # Sagging knit hip patch pocket with folded ribbed top welt
        _add_box(body, (sx * 0.112, 0.742, 0.088), 0.036, 0.044, 0.012, "cardigan-rib", TORSO_SKIN, yaw=sx * 0.62)
        _add_box(body, (sx * 0.114, 0.784, 0.090), 0.038, 0.008, 0.014, "cardigan", TORSO_SKIN, yaw=sx * 0.62)

    # 3 dark horn buttons down left placket (bottom undone for grunge slouch)
    for by, bz in ((0.960, 0.126), (0.870, 0.126), (0.780, 0.124)):
        _add_ellipsoid(body, (0.056, by, bz), 0.009, 0.009, 0.006, "button", TORSO_SKIN, segs=6, rings=3, smooth=False)

    # Moth-eaten holes flush on cardigan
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

    for my, deg, rx_h, ry_h in (
        (0.715, -44, 0.015, 0.011),
        (0.915, 58, 0.012, 0.010),
        (1.020, -48, 0.013, 0.009),
        (0.790, 145, 0.016, 0.012),
        (0.985, -135, 0.014, 0.011),
    ):
        _add_ellipsoid(
            body,
            _card_surface(my, deg),
            rx_h,
            ry_h,
            0.005,
            "moth-hole",
            TORSO_SKIN,
            segs=6,
            rings=3,
            tilt_y=-math.radians(deg),
            smooth=False,
        )


def _add_hand(body: Body, wr: Vector, ft: Vector, sx: int, hand_b: str) -> None:
    """Sculpted angular hand with palm, distinct thumb, and relaxed curled grunge fingers."""
    fwd = (ft - wr).normalized()
    side_v = Vector((sx, 0.0, 0.0))
    back_v = fwd.cross(side_v).normalized()
    side_v = back_v.cross(fwd).normalized()
    palm = wr.lerp(ft, 0.46)

    palm_pts = [
        tuple(wr + side_v * (a * 0.017) + back_v * (b * 0.022))
        for a in (-1, 1)
        for b in (-1, 1)
    ] + [
        tuple(palm + fwd * 0.014 + side_v * (a * 0.016) + back_v * (b * 0.026))
        for a in (-1, 1)
        for b in (-1, 1)
    ]
    body.hull(palm_pts, "cob-main", hand_b)

    # Distinct thumb extending forward/inward
    tb = wr.lerp(palm, 0.60) + back_v * 0.024 - side_v * (sx * 0.008)
    tm = tb + fwd * 0.022 + back_v * 0.014
    te = tm + fwd * 0.016 + back_v * 0.006 - side_v * (sx * 0.008)
    _add_tube(body, [tuple(tb), tuple(tm), tuple(te)], [0.009, 0.0075, 0.005], "cob-main", hand_b, sides=5, smooth=False)

    # 3 crisp relaxed fingers slightly curled inward
    for idx, f_off in enumerate((-0.016, 0.0, 0.016)):
        fb = palm + fwd * 0.012 + back_v * f_off
        flen = 0.036 if idx == 1 else 0.031
        fm = fb + fwd * (flen * 0.58) - side_v * (sx * 0.006)
        fe = fb + fwd * flen - side_v * (sx * 0.018)
        _add_tube(body, [tuple(fb), tuple(fm), tuple(fe)], [0.0075, 0.0062, 0.0042], "cob-main", hand_b, sides=5, smooth=False)


def add_arms(body: Body) -> None:
    """Slouchy oversized moss-green cardigan sleeves (bunched over wrists) + sculpted corn hands."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        _add_ellipsoid(body, tuple(sh), 0.054, 0.050, 0.052, "cardigan", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.052, 0.048, 0.046], "cardigan", u_arm, sides=7, smooth=False)

        if side == "r":
            _add_ellipsoid(body, tuple(el + Vector((-0.036, 0.0, -0.022))), 0.014, 0.016, 0.009, "moth-hole", u_arm, segs=6, rings=3, smooth=False)

        cuff_pos = el.lerp(wr, 0.86)
        _add_tube(body, [tuple(el), tuple(el.lerp(cuff_pos, 0.5)), tuple(cuff_pos)], [0.046, 0.044, 0.046], "cardigan", f_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(cuff_pos), tuple(wr.lerp(ft, 0.14))], [0.044, 0.040], "cardigan-rib", f_arm, sides=7, smooth=False)

        _add_hand(body, wr, ft, sx, hand_b)


def add_ripped_jeans_and_sneakers(body: Body) -> None:
    """Baggy faded 90s ripped jeans with frayed horizontal knee tears, cuffed ankle folds, and
    battered angular black-and-cream canvas high-top sneakers grounded flush at y=0."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)],
            [0.068, 0.062, 0.058],
            "jeans",
            thigh_b,
            sides=7,
            smooth=False,
        )
        _add_tube(
            body,
            [tuple(knee), tuple(knee.lerp(ank, 0.5)), tuple(ank + Vector((0, 0.022, 0)))],
            [0.058, 0.054, 0.058],
            "jeans",
            shin_b,
            sides=7,
            smooth=False,
        )
        # Baggy cuffed denim hem resting over high-top collar
        _add_tube(
            body,
            [tuple(ank + Vector((0, 0.024, 0))), tuple(ank + Vector((0, 0.008, 0)))],
            [0.060, 0.058],
            "jeans-dark",
            shin_b,
            sides=7,
            smooth=False,
        )

        # Signature ripped knee tears showing yellow cob knee + crisp frayed denim threads
        rip_y = knee.y + (0.008 if sx == 1 else -0.018)
        rip_h = 0.024 if sx == 1 else 0.016
        rip_w = 0.044 if sx == 1 else 0.034
        _add_box(body, (knee.x, rip_y, knee.z + 0.052), rip_w, rip_h, 0.010, "cob-main", shin_b)
        for dy_f in (-rip_h * 0.90, 0.0, rip_h * 0.90):
            _add_tube(
                body,
                [(knee.x - rip_w * 0.95, rip_y + dy_f, knee.z + 0.058), (knee.x + rip_w * 0.95, rip_y + dy_f, knee.z + 0.058)],
                [0.004, 0.004],
                "fray",
                shin_b,
                sides=4,
                smooth=False,
            )

        # Battered angular black-and-cream canvas high-top sneakers (grounded flush at y=0.000)
        bx = ank.x
        upper_pts = [
            (bx - 0.042, 0.022, -0.048), (bx + 0.042, 0.022, -0.048),
            (bx - 0.045, 0.022, 0.068),  (bx + 0.045, 0.022, 0.068),
            (bx - 0.040, 0.098, -0.040), (bx + 0.040, 0.098, -0.040),
            (bx - 0.042, 0.064, 0.058),  (bx + 0.042, 0.064, 0.058),
        ]
        body.hull(upper_pts, "sneaker", foot_b)

        # Iconic cream ankle patch on inner side of high-top!
        _add_ellipsoid(body, (bx - sx * 0.042, 0.072, -0.006), 0.004, 0.015, 0.015, "rubber", foot_b, segs=6, rings=3, smooth=False)

        # Classic faceted cream rubber shell toe-cap
        toe_pts = [
            (bx - 0.044, 0.020, 0.064), (bx + 0.044, 0.020, 0.064),
            (bx - 0.036, 0.020, 0.128), (bx + 0.036, 0.020, 0.128),
            (bx, 0.022, 0.144),
            (bx - 0.038, 0.058, 0.064), (bx + 0.038, 0.058, 0.064),
            (bx - 0.028, 0.046, 0.122), (bx + 0.028, 0.046, 0.122),
            (bx, 0.040, 0.138),
        ]
        body.hull(toe_pts, "rubber", foot_b)

        # Vulcanised cream midsole + dark outsole flush at y = 0.000
        mid_pts = [
            (bx - 0.046, 0.007, -0.052), (bx + 0.046, 0.007, -0.052),
            (bx - 0.048, 0.007, 0.068),  (bx + 0.048, 0.007, 0.068),
            (bx - 0.039, 0.007, 0.132),  (bx + 0.039, 0.007, 0.132),
            (bx, 0.007, 0.147),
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
            _add_tube(body, [(bx - 0.022, ly, lz), (bx + 0.022, ly, lz)], [0.004, 0.004], "rubber", foot_b, sides=4, smooth=False)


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
