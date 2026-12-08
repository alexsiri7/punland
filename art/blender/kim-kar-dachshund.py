"""Kim Kar-dachshund (#360), Online Trending lifestyle-influencer dachshund: a sleek, glossy
black-and-tan dachshund with classic tan eyebrow dots, tan muzzle & floppy velvety ears,
oversized gold-rimmed diva sunglasses, a belted dark-plum satin coat with plush cream faux-fur
collar, cuffs & hem ("faux, she insists"), holding a glowing selfie phone in her paw, with her
famously long glossy black-and-tan sausage-dog back & "con-tail" draped dramatically across her
long dark-UI chrome Trending pedestal bearing a Verified blue-tick rosette. About 1.44 m tall
(including pedestal).

    blender -b --factory-startup --python art/blender/kim-kar-dachshund.py -- \\
        --out frontend/public/models/characters/kim-kar-dachshund.glb \\
        [--previews docs/screenshots/blender/kim-kar-dachshund]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, her left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import PILOT_LEG, REST_ARMS, Style, clips, idle_pose, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "fur-black": "#292734",   # glossy black dachshund coat & floppy ears
    "fur-tan": "#B87A45",     # warm rich dachshund tan markings (muzzle, chest, paws, belly)
    "nose": "#121116",        # shiny wet black dog nose
    "coat": "#43314C",        # glamorous muted dusk-plum satin coat (online violet-dusk family)
    "coat-lapel": "#5A4468",  # lighter satin coat lapel & train edge highlight
    "faux-fur": "#E2D7C6",    # plush creamy-champagne faux-fur collar, cuffs & sweeping trim
    "gold": "#E3C58A",        # STYLE.md Sign gold: sunglasses frames, waist belt buckle & jewelry
    "shades": "#1B1A26",      # oversized dark glossy diva sunglasses lenses
    "shades-tint": "#695A82", # subtle Poster-violet screen reflection on sunglasses
    "phone": "#24252E",       # sleek smartphone body
    "screen": "#5FA39A",      # STYLE.md Spray teal: glowing selfie phone screen & pedestal top rim
    "pedestal": "#26272E",    # STYLE.md Slot: dark UI chrome Trending pedestal
    "ped-edge": "#3A3C46",    # STYLE.md Slot edge: stepped pedestal base
    "tick-blue": "#4D89A8",   # muted dusk-cerulean Verified blue-tick rosette
    "tick-white": "#E8E4DC",  # STYLE.md UI text: verification checkmark
    "eyes": "#EAE6DE",        # sclera behind shades (face.ts)
    "pupils": "#15141A",      # dark pupils (face.ts)
    "eye-shine": "#FFE3A0",   # catchlight behind shades (face.ts)
    "eyelids": "#333042",     # upper lids behind shades (face.ts)
    "brows": "#C4834A",       # iconic dachshund tan eyebrow pips peeking above shades (face.ts)
    "mouth": "#2A1C1A",       # confident diva smirk on muzzle (face.ts)
}

PED_TOP = 0.240
HEIGHT = 1.44

BIPED = Biped(
    spine=(
        (0.0, PED_TOP + 0.455, 0.045),   # hips (front standing torso over pedestal)
        (0.0, PED_TOP + 0.625, 0.062),   # spine (cinched glamorous waist)
        (0.0, PED_TOP + 0.805, 0.075),   # chest
        (0.0, PED_TOP + 0.945, 0.088),   # neck
        (0.0, PED_TOP + 1.035, 0.095),   # head
        (0.0, HEIGHT, 0.082),            # crown
    ),
    arm=(
        (0.140, PED_TOP + 0.835, 0.072), # shoulder
        (0.232, PED_TOP + 0.680, 0.118), # elbow (chic posing angle)
        (0.205, PED_TOP + 0.700, 0.238), # wrist (left paw holds glowing selfie phone!)
        (0.180, PED_TOP + 0.735, 0.285), # fingertips / paw tip
    ),
    leg=(
        (0.076, PED_TOP + 0.440, 0.068), # hip (front standing legs on pedestal)
        (0.080, PED_TOP + 0.235, 0.092), # knee
        (0.080, PED_TOP + 0.055, 0.082), # ankle
        (0.080, PED_TOP + 0.012, 0.150), # front tan paws on pedestal
    ),
    back=(0.0, PED_TOP + 0.785, -0.045),
    tail=(
        (0.0, PED_TOP + 0.280, -0.390),  # curled "con-tail" root at far end of sausage back
        (0.0, PED_TOP + 0.365, -0.468),  # mid upturned tail
        (0.0, PED_TOP + 0.480, -0.450),  # stylish tail tip
    ),
    hand=(0.192, PED_TOP + 0.718, 0.262),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.06)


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


def _add_ear_flap(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thick: float,
    sx: int,
    part: str,
    skin: Skin,
) -> None:
    """Flat sculpted velvety dachshund ear flap with tapered tip (not a sausage tube!)."""
    pts = [Vector(p) for p in spine]
    rings: list[list[Point]] = []
    out_n = Vector((sx * 0.92, 0.0, 0.38)).normalized()
    for idx, (pt, w) in enumerate(zip(pts, widths)):
        if idx == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[idx + 1] - pts[idx - 1]).normalized()
        n_vec = out_n - t_vec * out_n.dot(t_vec)
        n_vec.normalize()
        # Ear blade width spans front-to-back along Z
        f_vec = t_vec.cross(n_vec).normalized()
        rings.append([
            tuple(pt - f_vec * w),
            tuple(pt - f_vec * (w * 0.45) + n_vec * thick),
            tuple(pt + f_vec * (w * 0.45) + n_vec * thick),
            tuple(pt + f_vec * w),
            tuple(pt + f_vec * (w * 0.45) - n_vec * thick),
            tuple(pt - f_vec * (w * 0.45) - n_vec * thick),
        ])
    _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=False)


def _add_paw(body: Body, center: Vector, scale: float, part: str, skin: Skin, raised: bool = False) -> None:
    """Sculpted angular dachshund paw with distinct palm pad and 3 defined toes."""
    cx, cy, cz = center
    # Sculpted paw heel/arch
    paw_pts = [
        (cx - 0.026 * scale, cy - 0.016 * scale, cz - 0.028 * scale),
        (cx + 0.026 * scale, cy - 0.016 * scale, cz - 0.028 * scale),
        (cx - 0.032 * scale, cy - 0.016 * scale, cz + 0.024 * scale),
        (cx + 0.032 * scale, cy - 0.016 * scale, cz + 0.024 * scale),
        (cx - 0.022 * scale, cy + 0.018 * scale, cz - 0.024 * scale),
        (cx + 0.022 * scale, cy + 0.018 * scale, cz - 0.024 * scale),
        (cx - 0.026 * scale, cy + 0.014 * scale, cz + 0.022 * scale),
        (cx + 0.026 * scale, cy + 0.014 * scale, cz + 0.022 * scale),
    ]
    body.hull(paw_pts, part, skin)
    # 3 crisp sculpted front paw toes
    for tx, tlen in ((-0.020, 0.030), (0.0, 0.036), (0.020, 0.030)):
        t0 = (cx + tx * scale, cy - 0.004 * scale, cz + 0.018 * scale)
        t1 = (cx + tx * 1.15 * scale, cy - (0.004 if raised else 0.010) * scale, cz + (0.018 + tlen) * scale)
        _add_tube(body, [t0, t1], [0.011 * scale, 0.008 * scale], part, skin, sides=5, smooth=False)


def add_trending_pedestal(body: Body) -> None:
    """Extra-long oval dark-UI chrome Trending pedestal (`skin='root'`, y=0..0.240) with crisp
    faceted bevels, Spray-teal rim, and Verified Blue-Tick Rosette on the front face (+Z)."""
    z_mid = -0.105
    _add_loft(
        body,
        [
            _oval_ring(0.000, 0.305, 0.425, z_mid, n=14),
            _oval_ring(0.044, 0.298, 0.418, z_mid, n=14),
            _oval_ring(0.058, 0.274, 0.394, z_mid, n=14),
        ],
        "ped-edge",
        "root",
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(0.058, 0.268, 0.388, z_mid, n=14),
            _oval_ring(0.214, 0.262, 0.380, z_mid, n=14),
        ],
        "pedestal",
        "root",
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(0.214, 0.278, 0.398, z_mid, n=14),
            _oval_ring(PED_TOP - 0.004, 0.276, 0.396, z_mid, n=14),
            _oval_ring(PED_TOP, 0.266, 0.386, z_mid, n=14),
        ],
        "screen",
        "root",
        smooth=False,
    )

    rz_front = z_mid + 0.388
    rc = (0.0, 0.136, rz_front + 0.004)
    _add_ellipsoid(body, rc, 0.062, 0.062, 0.015, "tick-blue", "root", segs=8, rings=4, smooth=False)
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        _add_ellipsoid(
            body,
            (rc[0] + 0.055 * math.cos(ang), rc[1] + 0.055 * math.sin(ang), rc[2] - 0.002),
            0.020,
            0.020,
            0.012,
            "tick-blue",
            "root",
            segs=6,
            rings=3,
            smooth=False,
        )
    for sx in (-1, 1):
        _add_box(body, (sx * 0.026, 0.056, rz_front + 0.005), 0.015, 0.042, 0.006, "tick-blue", "root", roll=sx * 0.18)
    _add_tube(
        body,
        [(-0.028, 0.138, rz_front + 0.019), (-0.006, 0.114, rz_front + 0.021), (0.034, 0.160, rz_front + 0.019)],
        [0.008, 0.009, 0.008],
        "tick-white",
        "root",
        sides=5,
        smooth=False,
    )


def add_dachshund_head_and_shades(body: Body) -> None:
    """Angular glossy black-and-tan dachshund head with tapered sculpted snout, tan eyebrow pips
    (`brows`), confident smirk (`mouth`), flat velvety floppy ear flaps, full `face.ts` eye
    materials, and oversized faceted gold-rimmed cat-eye diva sunglasses."""
    y0 = PED_TOP
    # Sleek glossy black neck
    _add_loft(
        body,
        [
            _oval_ring(y0 + 0.895, 0.066, 0.064, 0.082, n=10),
            _oval_ring(y0 + 0.960, 0.054, 0.054, 0.088, n=10),
            _oval_ring(y0 + 1.025, 0.064, 0.066, 0.095, n=10),
        ],
        "fur-black",
        blend((y0 + 0.90, "chest"), (y0 + 0.96, "neck"), (y0 + 1.02, "head"), soft=0.025),
        smooth=False,
    )

    # Angular sculpted dachshund cranium (reaches HEIGHT = 1.44 cleanly!)
    head_rings = [
        _oval_ring(y0 + 1.012, 0.066, 0.076, 0.098, n=10),
        _oval_ring(y0 + 1.068, 0.088, 0.098, 0.096, n=10),
        _oval_ring(y0 + 1.125, 0.088, 0.098, 0.090, n=10),
        _oval_ring(y0 + 1.176, 0.068, 0.078, 0.084, n=10),
        _oval_ring(HEIGHT, 0.032, 0.038, 0.082, n=10),
    ]
    _add_loft(body, head_rings, "fur-black", "head", smooth=False)

    # Sculpted angular long dachshund snout (faceted hull: upper black bridge + tan muzzle jaw!)
    snout_top_pts = [
        (-0.048, y0 + 1.074, 0.168), (0.048, y0 + 1.074, 0.168),
        (-0.042, y0 + 1.124, 0.172), (0.042, y0 + 1.124, 0.172),
        (-0.032, y0 + 1.066, 0.258), (0.032, y0 + 1.066, 0.258),
        (-0.024, y0 + 1.098, 0.258), (0.024, y0 + 1.098, 0.258),
        (-0.018, y0 + 1.060, 0.312), (0.018, y0 + 1.060, 0.312),
        (-0.015, y0 + 1.080, 0.312), (0.015, y0 + 1.080, 0.312),
    ]
    body.hull(snout_top_pts, "fur-black", "head")

    # Warm tan lower muzzle, tapered chin & defined cheek planes
    muzzle_tan_pts = [
        (-0.056, y0 + 1.044, 0.156), (0.056, y0 + 1.044, 0.156),
        (-0.052, y0 + 1.078, 0.162), (0.052, y0 + 1.078, 0.162),
        (-0.034, y0 + 1.036, 0.246), (0.034, y0 + 1.036, 0.246),
        (-0.032, y0 + 1.068, 0.252), (0.032, y0 + 1.068, 0.252),
        (-0.018, y0 + 1.036, 0.298), (0.018, y0 + 1.036, 0.298),
        (-0.016, y0 + 1.062, 0.304), (0.016, y0 + 1.062, 0.304),
    ]
    body.hull(muzzle_tan_pts, "fur-tan", "head")

    # Confident diva smirk (`mouth` for face.ts!) along the tan muzzle
    _add_tube(
        body,
        [
            (-0.030, y0 + 1.050, 0.254),
            (-0.012, y0 + 1.046, 0.288),
            (0.012, y0 + 1.046, 0.288),
            (0.030, y0 + 1.052, 0.254),
        ],
        [0.004, 0.005, 0.005, 0.004],
        "mouth",
        "head",
        sides=5,
        smooth=False,
    )

    # Shiny faceted black button nose at the tip of her long snout
    nose_pts = [
        (-0.019, y0 + 1.064, 0.312), (0.019, y0 + 1.064, 0.312),
        (-0.016, y0 + 1.084, 0.314), (0.016, y0 + 1.084, 0.314),
        (-0.013, y0 + 1.064, 0.332), (0.013, y0 + 1.064, 0.332),
        (0.0, y0 + 1.080, 0.336), (0.0, y0 + 1.056, 0.326),
    ]
    body.hull(nose_pts, "nose", "head")

    # Flat sculpted velvety FLOPPY DACHSHUND EAR FLAPS framing her face (not tubes!)
    for sx in (1, -1):
        _add_ear_flap(
            body,
            [
                (sx * 0.078, y0 + 1.148, 0.082),
                (sx * 0.114, y0 + 1.082, 0.092),
                (sx * 0.128, y0 + 1.000, 0.104),
                (sx * 0.116, y0 + 0.922, 0.112),
            ],
            [0.036, 0.056, 0.060, 0.034],
            0.012,
            sx,
            "fur-black",
            "head",
        )
        # Warm tan ear-lining peek on inner face of floppy ear
        _add_ear_flap(
            body,
            [
                (sx * 0.104, y0 + 1.072, 0.096),
                (sx * 0.114, y0 + 0.992, 0.106),
                (sx * 0.106, y0 + 0.935, 0.112),
            ],
            [0.036, 0.042, 0.022],
            0.006,
            sx,
            "fur-tan",
            "head",
        )
        # Faceted Sign-gold hoop earrings glinting beneath her floppy ears
        hc = Vector((sx * 0.122, y0 + 0.936, 0.132))
        hoop = [(hc.x + sx * 0.004 * math.cos(a), hc.y + 0.020 * math.sin(a), hc.z + 0.020 * math.cos(a)) for a in (2.0 * math.pi * i / 10 for i in range(11))]
        _add_tube(body, hoop, [0.0045] * len(hoop), "gold", "head", sides=4, smooth=False)

    # Full face.ts eye & brow materials (brows = iconic tan dachshund eyebrow pips above shades!)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, y0 + 1.116, 0.174
        _add_ellipsoid(body, (ex, ey, ez), 0.016, 0.016, 0.010, "eyes", "head", segs=7, rings=4, tilt_y=-sx * 0.25)
        _add_ellipsoid(body, (ex, ey + 0.008, ez + 0.003), 0.017, 0.009, 0.011, "eyelids", "head", segs=7, rings=3, tilt_y=-sx * 0.25)
        _add_ellipsoid(body, (ex, ey, ez + 0.008), 0.008, 0.009, 0.005, "pupils", "head", segs=6, rings=4)
        _add_ellipsoid(body, (ex + sx * 0.003, ey + 0.004, ez + 0.011), 0.003, 0.003, 0.0025, "eye-shine", "head", segs=5, rings=3)
        # Signature dachshund tan eyebrow pips (`brows`!) peeking expressively above the shades!
        _add_ellipsoid(body, (sx * 0.038, y0 + 1.154, 0.176), 0.017, 0.011, 0.009, "brows", "head", segs=6, rings=4, tilt_z=sx * 0.18, smooth=False)

    # Oversized angular faceted cat-eye diva sunglasses
    for sx in (1, -1):
        gx, gy, gz = sx * 0.056, y0 + 1.120, 0.200
        # Sculpted cat-eye gold bezel with flared outer wingtip
        _add_ellipsoid(body, (gx, gy, gz), 0.048, 0.034, 0.011, "gold", "head", segs=8, rings=4, tilt_y=-sx * 0.24, tilt_z=sx * 0.20, smooth=False)
        _add_box(body, (gx + sx * 0.042, gy + 0.022, gz - 0.008), 0.014, 0.007, 0.006, "gold", "head", yaw=-sx * 0.24, roll=sx * 0.35)
        # Dark smoked cat-eye lens + crisp violet screen-glow glint
        _add_ellipsoid(body, (gx, gy, gz + 0.004), 0.042, 0.028, 0.009, "shades", "head", segs=8, rings=4, tilt_y=-sx * 0.24, tilt_z=sx * 0.20, smooth=False)
        _add_box(body, (gx + sx * 0.010, gy + 0.010, gz + 0.012), 0.018, 0.006, 0.002, "shades-tint", "head", yaw=-sx * 0.24, roll=sx * 0.28)
        # Gold temple arm back to ear root
        _add_tube(body, [(sx * 0.098, y0 + 1.132, 0.186), (sx * 0.096, y0 + 1.134, 0.095)], [0.006, 0.005], "gold", "head", sides=5, smooth=False)
    _add_tube(body, [(-0.022, y0 + 1.124, 0.206), (0.0, y0 + 1.128, 0.214), (0.022, y0 + 1.124, 0.206)], [0.006, 0.007, 0.006], "gold", "head", sides=5, smooth=False)


def add_couture_torso_and_long_back(body: Body) -> None:
    """Glamorous angular belted fur-trimmed diva coat over her upright waist, sweeping seamlessly
    into her famously long glossy black-and-tan sausage-dog back draped across the oval pedestal,
    with hind paws planted firmly on `PED_TOP` (`skin='root'`) and wagging curled 'con-tail'."""
    y0 = PED_TOP

    # Upright tailored hourglass diva coat (crisp facets + flared couture peplum hem)
    coat_levels = [
        (y0 + 0.400, 0.164, 0.152, 0.040),  # flared couture hem
        (y0 + 0.515, 0.132, 0.118, 0.056),  # low waist
        (y0 + 0.625, 0.102, 0.094, 0.064),  # cinched hourglass waist
        (y0 + 0.765, 0.136, 0.118, 0.072),  # tailored bust/chest
        (y0 + 0.878, 0.134, 0.112, 0.078),  # sharp structured shoulders
        (y0 + 0.930, 0.078, 0.074, 0.084),  # neckline
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in coat_levels], "coat", TORSO_SKIN, smooth=False)

    # Tailored satin coat lapels framing her warm tan chest V-patch!
    _add_ellipsoid(body, (0.0, y0 + 0.858, 0.168), 0.044, 0.058, 0.028, "fur-tan", TORSO_SKIN, segs=7, rings=4, smooth=False)
    for sx in (1, -1):
        lapel_pts = [
            (sx * 0.018, y0 + 0.755, 0.180),
            (sx * 0.064, y0 + 0.845, 0.174),
            (sx * 0.082, y0 + 0.900, 0.156),
            (sx * 0.036, y0 + 0.905, 0.152),
            (sx * 0.016, y0 + 0.755, 0.164),
            (sx * 0.060, y0 + 0.845, 0.158),
        ]
        body.hull(lapel_pts, "coat-lapel", TORSO_SKIN)

    # Cinched Sign-gold couture waist belt + crisp rectangular designer buckle
    _add_loft(
        body,
        [_oval_ring(y0 + 0.600, 0.113, 0.104, 0.064, n=12), _oval_ring(y0 + 0.648, 0.111, 0.102, 0.064, n=12)],
        "gold",
        TORSO_SKIN,
        smooth=False,
    )
    _add_box(body, (0.0, y0 + 0.624, 0.170), 0.028, 0.026, 0.010, "gold", TORSO_SKIN)
    _add_box(body, (0.0, y0 + 0.624, 0.176), 0.014, 0.014, 0.005, "coat", TORSO_SKIN)

    # Plush sculpted multi-faceted faux-fur shawl stole collar ("faux, she insists!")
    collar_pts = [
        (-0.042, y0 + 0.805, 0.178),
        (-0.128, y0 + 0.878, 0.126),
        (-0.152, y0 + 0.912, 0.042),
        (-0.086, y0 + 0.930, -0.028),
        (0.000, y0 + 0.936, -0.046),
        (0.086, y0 + 0.930, -0.028),
        (0.152, y0 + 0.912, 0.042),
        (0.128, y0 + 0.878, 0.126),
        (0.042, y0 + 0.805, 0.178),
    ]
    _add_tube(
        body,
        collar_pts,
        [0.032, 0.050, 0.058, 0.058, 0.062, 0.058, 0.058, 0.050, 0.032],
        "faux-fur",
        blend((y0 + 0.82, "chest"), (y0 + 0.93, "neck"), soft=0.04),
        sides=7,
        smooth=False,
    )

    # Vertical faux-fur coat front trim hugging the flared skirt + crisp hem fur band
    _add_tube(
        body,
        [(0.0, y0 + 0.602, 0.160), (0.0, y0 + 0.515, 0.174), (0.0, y0 + 0.415, 0.192)],
        [0.020, 0.024, 0.028],
        "faux-fur",
        TORSO_SKIN,
        sides=6,
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(y0 + 0.376, 0.174, 0.162, 0.038, n=12),
            _oval_ring(y0 + 0.428, 0.168, 0.156, 0.040, n=12),
        ],
        "faux-fur",
        "hips",
        smooth=False,
    )

    # === FAMOUSLY LONG GLOSSY BLACK-AND-TAN SAUSAGE-DOG BACK DRAPED ACROSS THE PEDESTAL ===
    # Rear haunches & hind legs stay firmly anchored to `root` so walking/idle never floats them off PED_TOP!
    def _long_back_skin(p: Point) -> dict[str, float]:
        z = p[2]
        if z > -0.04:
            return {"hips": 1.0}
        if z > -0.24:
            t = (-0.04 - z) / 0.20
            return {"hips": 1.0 - t, "root": t}
        return {"root": 1.0}

    back_pts = [
        (0.0, y0 + 0.415, 0.015),
        (0.0, y0 + 0.365, -0.072),
        (0.0, y0 + 0.296, -0.168),
        (0.0, y0 + 0.256, -0.268),
        (0.0, y0 + 0.236, -0.368),
        (0.0, y0 + 0.220, -0.432),
    ]
    _add_tube(body, back_pts, [0.118, 0.116, 0.114, 0.112, 0.104, 0.070], "fur-black", _long_back_skin, sides=8, smooth=False)

    # Warm tan sausage-dog underbelly strip
    belly_pts = [(0.0, py - 0.068, pz) for _, py, pz in back_pts[1:-1]]
    _add_tube(body, belly_pts, [0.064, 0.066, 0.066, 0.054], "fur-tan", _long_back_skin, sides=7, smooth=False)

    # Flowing dusk-plum couture coat train draped neatly along her long back + faux-fur trim cuff!
    train_pts = [
        (0.0, y0 + 0.422, 0.015),
        (0.0, y0 + 0.372, -0.075),
        (0.0, y0 + 0.314, -0.175),
        (0.0, y0 + 0.284, -0.255),
    ]
    _add_tube(body, train_pts, [0.128, 0.124, 0.120, 0.108], "coat", _long_back_skin, sides=8, smooth=False)
    _add_tube(
        body,
        [(-0.102, y0 + 0.224, -0.244), (-0.092, y0 + 0.328, -0.256), (0.0, y0 + 0.360, -0.264), (0.092, y0 + 0.328, -0.256), (0.102, y0 + 0.224, -0.244)],
        [0.026, 0.032, 0.034, 0.032, 0.026],
        "faux-fur",
        _long_back_skin,
        sides=7,
        smooth=False,
    )

    # Stubby glossy black-and-tan HIND DACHSHUND LEGS & SCULPTED PAWS firmly planted on PED_TOP!
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.095, y0 + 0.165, -0.355), 0.052, 0.074, 0.064, "fur-black", "root", segs=8, rings=5, smooth=False)
        _add_tube(
            body,
            [(sx * 0.102, y0 + 0.118, -0.366), (sx * 0.110, y0 + 0.038, -0.348)],
            [0.032, 0.024],
            "fur-tan",
            "root",
            sides=7,
            smooth=False,
        )
        _add_paw(body, Vector((sx * 0.112, y0 + 0.016, -0.324)), 0.92, "fur-tan", "root")

    # Sleek glossy black upturned "CON-TAIL" curling stylishly at the far end (rigged to tail_1/tail_2!)
    tail_skin = blend((-0.44, "tail_2"), (-0.39, "tail_1"), axis=2, soft=0.04)
    tail_pts = [
        (0.0, y0 + 0.245, -0.424),
        (0.0, y0 + 0.320, -0.484),
        (0.0, y0 + 0.425, -0.490),
        (0.0, y0 + 0.490, -0.452),
    ]
    _add_tube(body, tail_pts, [0.028, 0.024, 0.018, 0.009], "fur-black", tail_skin, sides=6, smooth=False)


def add_arms_phone_and_front_legs(body: Body) -> None:
    """Tailored fur-cuffed coat sleeves, sculpted tan dachshund front paws with toes (left paw
    holding a glowing Spray-teal selfie smartphone), and glossy black-and-tan front legs on PED_TOP."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        _add_ellipsoid(body, tuple(sh), 0.052, 0.052, 0.050, "coat", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(el)], [0.046, 0.038], "coat", u_arm, sides=7, smooth=False)
        cuff_start = el.lerp(wr, 0.70)
        _add_tube(body, [tuple(el), tuple(cuff_start)], [0.036, 0.032], "coat", f_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(cuff_start), tuple(wr)], [0.046, 0.048], "faux-fur", f_arm, sides=7, smooth=False)

        # Sculpted warm-tan dachshund paw with toes & thumb-dewclaw
        palm = wr.lerp(ft, 0.52)
        _add_paw(body, palm, 0.90, "fur-tan", hand_b, raised=True)
        _add_tube(
            body,
            [tuple(palm + Vector((-sx * 0.018, 0.006, 0.004))), tuple(palm + Vector((-sx * 0.028, 0.018, 0.022)))],
            [0.009, 0.006],
            "fur-tan",
            hand_b,
            sides=5,
            smooth=False,
        )

        # Glowing selfie smartphone held aloft in her LEFT paw (`side == "l"`)
        if side == "l":
            pc = palm + Vector((0.014, 0.050, 0.026))
            _add_box(body, tuple(pc), 0.038, 0.068, 0.008, "phone", hand_b, yaw=-0.40, pitch=0.16)
            _add_box(body, tuple(pc + Vector((-0.004, 0.002, -0.007))), 0.032, 0.058, 0.003, "screen", hand_b, yaw=-0.40, pitch=0.16)
            _add_box(body, tuple(pc + Vector((0.012, 0.036, 0.008))), 0.015, 0.018, 0.005, "gold", hand_b, yaw=-0.40, pitch=0.16)

        # Glossy black-and-tan front legs & sculpted paws standing cleanly on PED_TOP
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.03, 0))), tuple(knee)], [0.058, 0.044], "fur-black", thigh_b, sides=7, smooth=False)
        _add_tube(body, [tuple(knee), (ank.x, PED_TOP + 0.024, ank.z)], [0.038, 0.027], "fur-tan", shin_b, sides=7, smooth=False)
        _add_paw(body, Vector((ank.x, PED_TOP + 0.016, ank.z + 0.028)), 1.05, "fur-tan", foot_b)


def _pedestal_sit_clips(rig, style: Style) -> None:
    """Keep all 47 clip names (`sit`, `sit_down`, `stand_up`) with Kim settled gracefully on her
    Trending pedestal (front & hind paws planted, diva pose & wagging con-tail)."""
    k = BIPED.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    rest = idle_pose(k, style)
    poised = {
        **REST_ARMS,
        "hips": {"move": (0.0, -0.016, 0.0), "turn": (0, -4, 0)},
        "thigh_l": {"turn": (-6, 0, 0)},
        "shin_l": {"turn": (10, 0, 0)},
        "foot_l": {"turn": (-4, 0, 0)},
        "thigh_r": {"turn": (-6, 0, 0)},
        "shin_r": {"turn": (10, 0, 0)},
        "foot_r": {"turn": (-4, 0, 0)},
        "spine": {"turn": (-4, 2, 0)},
        "chest": {"turn": (-3, 2, 0)},
        "upper_arm_l": {"turn": (-5, 0, 8)},
        "forearm_l": {"turn": (-12, 0, 0)},
        "upper_arm_r": {"turn": (4, 0, -10)},
        "forearm_r": {"turn": (-14, 0, 0)},
    }
    first = {**poised, "head": {"turn": (hx - 2, hy + 4, hz + 3)}, "tail_1": {"turn": (4, 0, 8)}, "tail_2": {"turn": (0, 0, 10)}}
    mid = {**poised, "hips": {"move": (0.0, -0.008, 0.0), "turn": (0, -2, 0)}, "head": {"turn": (hx, hy, hz)}}
    rig.clip("sit_down", {0: rest, 10: mid, 20: first})
    rig.clip("stand_up", {0: first, 8: mid, 18: rest})
    rig.clip(
        "sit",
        {
            0: first,
            30: {**poised, "chest": {"turn": (-1, 5, 0)}, "head": {"turn": (hx + 2, hy + 10, hz + 4)}, "tail_1": {"turn": (2, 0, -8)}, "tail_2": {"turn": (0, 0, -10)}},
            60: {**poised, "chest": {"turn": (-4, -3, 0)}, "head": {"turn": (hx - 2, hy - 8, hz - 2)}, "tail_1": {"turn": (5, 0, 9)}, "tail_2": {"turn": (0, 0, 12)}},
            96: first,
        },
    )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("kim-kar-dachshund", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_trending_pedestal(body)
    add_dachshund_head_and_shades(body)
    add_couture_torso_and_long_back(body)
    add_arms_phone_and_front_legs(body)

    body.finish("kim-kar-dachshund", rig.object)

    style = Style(stride=0.45, knee=0.55, waddle=3.0, head=(3.0, -5.5, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    _pedestal_sit_clips(rig, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Kim Kar-dachshund (#360), Online Trending lifestyle-influencer dachshund.")
    build(args.out, args.previews)
