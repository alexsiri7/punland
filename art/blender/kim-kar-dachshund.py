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
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "fur-black": "#292734",   # glossy black dachshund coat & floppy ears (lifted slightly for dark Online readability)
    "fur-tan": "#B87A45",     # warm rich dachshund tan markings (muzzle, brows, chest, paws, belly)
    "nose": "#121116",        # shiny wet black dog nose
    "coat": "#3E2E46",        # glamorous muted dusk-plum satin coat (online violet-dusk family)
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
    "eyes": "#EAE6DE",        # sclera behind shades (used by face.ts)
    "pupils": "#15141A",      # dark pupils (used by face.ts)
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
        (0.228, PED_TOP + 0.680, 0.115), # elbow (chic posing angle)
        (0.185, PED_TOP + 0.690, 0.230), # wrist (left paw holds glowing selfie phone!)
        (0.155, PED_TOP + 0.725, 0.275), # fingertips / paw tip
    ),
    leg=(
        (0.076, PED_TOP + 0.440, 0.068), # hip (front standing legs on pedestal)
        (0.080, PED_TOP + 0.235, 0.092), # knee
        (0.080, PED_TOP + 0.055, 0.082), # ankle
        (0.080, PED_TOP + 0.012, 0.150), # front tan paws on pedestal
    ),
    back=(0.0, PED_TOP + 0.785, -0.045),
    tail=(
        (0.0, PED_TOP + 0.340, -0.105),  # start of impossibly long draped sausage-dog back!
        (0.0, PED_TOP + 0.245, -0.320),  # far end of draped glossy back on pedestal
        (0.0, PED_TOP + 0.385, -0.455),  # curled "con-tail" sweeping proudly upward
    ),
    hand=(0.170, PED_TOP + 0.708, 0.252),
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


def add_trending_pedestal(body: Body) -> None:
    """Extra-long oval dark-UI chrome Trending pedestal (`skin='root'`, y=0..0.240) built to
    support her famously long draped sausage-dog body, with Spray-teal rim and scalloped
    Verified Blue-Tick Rosette on the front face (+Z)."""
    z_mid = -0.105
    _add_loft(
        body,
        [_oval_ring(0.000, 0.305, 0.425, z_mid, n=14), _oval_ring(0.055, 0.295, 0.415, z_mid, n=14)],
        "ped-edge",
        "root",
    )
    _add_loft(
        body,
        [_oval_ring(0.055, 0.268, 0.388, z_mid, n=14), _oval_ring(0.218, 0.262, 0.380, z_mid, n=14)],
        "pedestal",
        "root",
    )
    _add_loft(
        body,
        [_oval_ring(0.218, 0.276, 0.396, z_mid, n=14), _oval_ring(PED_TOP, 0.268, 0.388, z_mid, n=14)],
        "screen",
        "root",
    )

    # Verified Blue-Tick Rosette on front face (+Z)
    rz_front = z_mid + 0.388
    rc = (0.0, 0.136, rz_front + 0.004)
    _add_ellipsoid(body, rc, 0.064, 0.064, 0.016, "tick-blue", "root", segs=10, rings=5)
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        _add_ellipsoid(
            body,
            (rc[0] + 0.056 * math.cos(ang), rc[1] + 0.056 * math.sin(ang), rc[2] - 0.002),
            0.022,
            0.022,
            0.013,
            "tick-blue",
            "root",
            segs=6,
            rings=4,
        )
    for sx in (-1, 1):
        _add_box(body, (sx * 0.026, 0.056, rz_front + 0.006), 0.016, 0.044, 0.006, "tick-blue", "root", roll=sx * 0.18)
    _add_tube(
        body,
        [(-0.028, 0.138, rz_front + 0.019), (-0.006, 0.114, rz_front + 0.021), (0.034, 0.160, rz_front + 0.019)],
        [0.008, 0.009, 0.008],
        "tick-white",
        "root",
        sides=6,
    )


def add_dachshund_head_and_shades(body: Body) -> None:
    """Glossy black-and-tan dachshund head with long elegant snout, tan eyebrow dots, tan cheeks,
    long velvety floppy ears, and oversized gold-rimmed diva sunglasses!"""
    y0 = PED_TOP
    # Sleek glossy black neck with warm tan throat patch
    _add_loft(
        body,
        [
            _oval_ring(y0 + 0.895, 0.066, 0.064, 0.082, n=12),
            _oval_ring(y0 + 0.960, 0.056, 0.056, 0.088, n=12),
            _oval_ring(y0 + 1.025, 0.064, 0.066, 0.095, n=12),
        ],
        "fur-black",
        blend((y0 + 0.90, "chest"), (y0 + 0.96, "neck"), (y0 + 1.02, "head"), soft=0.025),
    )

    # Smooth domed glossy black dachshund cranium (reaches HEIGHT = 1.44!)
    head_rings = [
        _oval_ring(y0 + 1.015, 0.068, 0.078, 0.098, n=14),
        _oval_ring(y0 + 1.068, 0.086, 0.098, 0.096, n=14),
        _oval_ring(y0 + 1.125, 0.088, 0.098, 0.090, n=14),
        _oval_ring(y0 + 1.175, 0.072, 0.080, 0.084, n=14),
        _oval_ring(HEIGHT, 0.034, 0.040, 0.082, n=14),
    ]
    _add_loft(body, head_rings, "fur-black", "head")

    # Iconic long sleek dachshund snout (glossy black bridge + warm tan muzzle sides & chin!)
    _add_tube(
        body,
        [(0.0, y0 + 1.095, 0.175), (0.0, y0 + 1.078, 0.250), (0.0, y0 + 1.064, 0.305)],
        [0.052, 0.038, 0.025],
        "fur-black",
        "head",
        sides=8,
    )
    # Warm tan lower muzzle & cheeks + confident diva smirk
    _add_tube(
        body,
        [(0.0, y0 + 1.066, 0.168), (0.0, y0 + 1.055, 0.242), (0.0, y0 + 1.046, 0.292)],
        [0.046, 0.033, 0.020],
        "fur-tan",
        "head",
        sides=8,
    )
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.056, y0 + 1.072, 0.156), 0.028, 0.024, 0.030, "fur-tan", "head", segs=7, rings=4)
        # Signature dachshund tan eyebrow pips peeking above the sunglasses!
        _add_ellipsoid(body, (sx * 0.036, y0 + 1.148, 0.174), 0.014, 0.010, 0.008, "fur-tan", "head", segs=6, rings=4)

    # Shiny wet black button nose at the tip of the long snout
    _add_ellipsoid(body, (0.0, y0 + 1.070, 0.318), 0.020, 0.015, 0.016, "nose", "head", segs=8, rings=5)

    # Long, velvety, glossy black FLOPPY DACHSHUND EARS framing her face!
    for sx in (1, -1):
        ear_pts = [
            (sx * 0.076, y0 + 1.140, 0.078),
            (sx * 0.112, y0 + 1.082, 0.088),
            (sx * 0.122, y0 + 1.005, 0.098),
            (sx * 0.108, y0 + 0.935, 0.104),
        ]
        _add_tube(body, ear_pts, [0.024, 0.040, 0.044, 0.028], "fur-black", "head", sides=8)
        # Warm tan ear-lining peek on inner edge
        _add_tube(
            body,
            [(sx * 0.092, y0 + 1.078, 0.100), (sx * 0.100, y0 + 0.990, 0.110)],
            [0.018, 0.018],
            "fur-tan",
            "head",
            sides=6,
        )
        # Tiny Sign-gold hoop earrings glinting beneath her floppy ears!
        _add_ellipsoid(body, (sx * 0.114, y0 + 0.945, 0.126), 0.012, 0.016, 0.012, "gold", "head", segs=6, rings=4)

    # Eyes positioned cleanly behind the oversized diva sunglasses (keeps face.ts happy)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, y0 + 1.116, 0.174
        _add_ellipsoid(body, (ex, ey, ez), 0.015, 0.016, 0.010, "eyes", "head", segs=7, rings=4, tilt_y=-sx * 0.25)
        _add_ellipsoid(body, (ex, ey, ez + 0.008), 0.008, 0.009, 0.005, "pupils", "head", segs=6, rings=4)

    # === OVERSIZED GLAMOROUS CAT-EYE DIVA SUNGLASSES ===
    for sx in (1, -1):
        gx, gy, gz = sx * 0.056, y0 + 1.118, 0.198
        # Gold outer cat-eye bezel
        _add_ellipsoid(body, (gx, gy, gz), 0.044, 0.033, 0.012, "gold", "head", segs=8, rings=4, tilt_y=-sx * 0.24, tilt_z=sx * 0.14)
        # Dark glossy smoked lens
        _add_ellipsoid(body, (gx, gy, gz + 0.004), 0.039, 0.028, 0.010, "shades", "head", segs=8, rings=4, tilt_y=-sx * 0.24, tilt_z=sx * 0.14)
        # Chic subtle violet screen-glow glint across top edge of lens
        _add_ellipsoid(body, (gx + sx * 0.010, gy + 0.010, gz + 0.011), 0.018, 0.007, 0.004, "shades-tint", "head", segs=6, rings=3, tilt_y=-sx * 0.24, tilt_z=sx * 0.14)
        # Sleek gold temple arm going back over ear root
        _add_tube(body, [(sx * 0.094, y0 + 1.124, 0.186), (sx * 0.098, y0 + 1.132, 0.095)], [0.006, 0.005], "gold", "head", sides=5)
    # Gold nose bridge
    _add_tube(body, [(-0.024, y0 + 1.124, 0.205), (0.0, y0 + 1.128, 0.212), (0.024, y0 + 1.124, 0.205)], [0.006, 0.007, 0.006], "gold", "head", sides=5)


def add_couture_torso_and_long_back(body: Body) -> None:
    """Glamorous belted fur-trimmed diva coat ("faux, she insists") over her upright chest/waist,
    flowing seamlessly into her FAMOUSLY LONG glossy black-and-tan sausage-dog back draped all the
    way across the Trending pedestal to her curled 'con-tail' and perched hind paws!"""
    y0 = PED_TOP

    # Upright hourglass diva torso in belted dusk-plum satin coat
    coat_levels = [
        (y0 + 0.405, 0.158, 0.148, 0.042),  # glamorous flared hips
        (y0 + 0.515, 0.132, 0.118, 0.056),  # low waist
        (y0 + 0.625, 0.104, 0.096, 0.064),  # cinched hourglass waist!
        (y0 + 0.765, 0.134, 0.118, 0.072),  # tailored bust/chest
        (y0 + 0.875, 0.132, 0.112, 0.078),  # shoulders
        (y0 + 0.930, 0.078, 0.074, 0.084),  # neckline
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in coat_levels], "coat", TORSO_SKIN)

    # Warm tan dachshund chest V-patch peeking at coat neckline
    _add_ellipsoid(body, (0.0, y0 + 0.865, 0.172), 0.042, 0.054, 0.026, "fur-tan", TORSO_SKIN, segs=8, rings=5)

    # Cinched Sign-gold couture waist belt + buckle!
    _add_loft(
        body,
        [_oval_ring(y0 + 0.602, 0.114, 0.104, 0.064, n=14), _oval_ring(y0 + 0.646, 0.112, 0.102, 0.064, n=14)],
        "gold",
        TORSO_SKIN,
    )
    _add_box(body, (0.0, y0 + 0.624, 0.168), 0.026, 0.028, 0.010, "gold", TORSO_SKIN)

    # PLUSH CREAM FAUX-FUR SHAWL COLLAR ("faux, she insists!") wrapping luxuriously around shoulders!
    collar_pts = [
        (-0.042, y0 + 0.815, 0.174),
        (-0.128, y0 + 0.878, 0.125),
        (-0.145, y0 + 0.905, 0.045),
        (-0.082, y0 + 0.922, -0.025),
        (0.000, y0 + 0.928, -0.042),
        (0.082, y0 + 0.922, -0.025),
        (0.145, y0 + 0.905, 0.045),
        (0.128, y0 + 0.878, 0.125),
        (0.042, y0 + 0.815, 0.174),
    ]
    _add_tube(
        body,
        collar_pts,
        [0.032, 0.048, 0.056, 0.056, 0.058, 0.056, 0.056, 0.048, 0.032],
        "faux-fur",
        blend((y0 + 0.82, "chest"), (y0 + 0.93, "neck"), soft=0.04),
        sides=8,
    )

    # Plush vertical faux-fur coat front placket + sweeping faux-fur hem trim!
    _add_tube(
        body,
        [(0.0, y0 + 0.805, 0.178), (0.0, y0 + 0.655, 0.166), (0.0, y0 + 0.435, 0.190)],
        [0.028, 0.022, 0.030],
        "faux-fur",
        TORSO_SKIN,
        sides=7,
    )
    _add_loft(
        body,
        [_oval_ring(y0 + 0.378, 0.168, 0.158, 0.040, n=14), _oval_ring(y0 + 0.428, 0.164, 0.154, 0.042, n=14)],
        "faux-fur",
        "hips",
    )

    # === HER FAMOUSLY LONG GLOSSY BLACK-AND-TAN SAUSAGE-DOG BACK DRAPED ACROSS THE PEDESTAL! ===
    # Sweeps smoothly from her hips backward all the way to the rear of the pedestal ("from here to... there")!
    def _long_back_skin(p: Point) -> dict[str, float]:
        z = p[2]
        if z > -0.02:
            return {"hips": 1.0}
        if z > -0.22:
            t = (-0.02 - z) / 0.20
            return {"hips": 1.0 - t, "tail_1": t}
        if z > -0.38:
            t = (-0.22 - z) / 0.16
            return {"tail_1": 1.0 - t, "tail_2": t}
        return {"tail_2": 1.0}

    back_pts = [
        (0.0, y0 + 0.415, 0.015),
        (0.0, y0 + 0.365, -0.070),
        (0.0, y0 + 0.295, -0.165),
        (0.0, y0 + 0.255, -0.265),
        (0.0, y0 + 0.235, -0.365),
        (0.0, y0 + 0.218, -0.425),
    ]
    # Glossy black long sausage-dog body
    _add_tube(body, back_pts, [0.118, 0.116, 0.114, 0.112, 0.104, 0.072], "fur-black", _long_back_skin, sides=8)

    # Warm tan sausage-dog underbelly strip running along the bottom of her long draped back
    belly_pts = [(0.0, py - 0.068, pz) for _, py, pz in back_pts[1:-1]]
    _add_tube(body, belly_pts, [0.064, 0.066, 0.066, 0.056], "fur-tan", _long_back_skin, sides=7)

    # Flowing dusk-plum fur-trimmed coat train draped smoothly along her long back!
    train_pts = [
        (0.0, y0 + 0.420, 0.015),
        (0.0, y0 + 0.370, -0.075),
        (0.0, y0 + 0.312, -0.175),
        (0.0, y0 + 0.282, -0.255),
    ]
    _add_tube(body, train_pts, [0.126, 0.122, 0.118, 0.106], "coat", _long_back_skin, sides=8)
    # Fluffy faux-fur trim cuff wrapping cleanly around the trailing edge of the coat train!
    _add_tube(
        body,
        [(-0.095, y0 + 0.225, -0.245), (-0.088, y0 + 0.325, -0.255), (0.0, y0 + 0.355, -0.262), (0.088, y0 + 0.325, -0.255), (0.095, y0 + 0.225, -0.245)],
        [0.026, 0.032, 0.034, 0.032, 0.026],
        "faux-fur",
        _long_back_skin,
        sides=7,
    )

    # Adorable stubby glossy black-and-tan HIND DACHSHUND LEGS & PAWS perched at the back of the pedestal!
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.095, y0 + 0.160, -0.355), 0.050, 0.072, 0.062, "fur-black", "tail_2", segs=8, rings=5)
        _add_tube(
            body,
            [(sx * 0.102, y0 + 0.115, -0.365), (sx * 0.110, y0 + 0.042, -0.350)],
            [0.032, 0.024],
            "fur-tan",
            "tail_2",
            sides=7,
        )
        _add_ellipsoid(body, (sx * 0.114, y0 + 0.026, -0.318), 0.030, 0.022, 0.046, "fur-tan", "tail_2", segs=7, rings=4)

    # Sleek, glossy black-and-tan upturned "CON-TAIL" curling stylishly at the far end!
    tail_pts = [
        (0.0, y0 + 0.245, -0.430),
        (0.0, y0 + 0.320, -0.485),
        (0.0, y0 + 0.425, -0.490),
        (0.0, y0 + 0.488, -0.455),
    ]
    _add_tube(body, tail_pts, [0.028, 0.024, 0.018, 0.010], "fur-black", "tail_2", sides=7)


def add_arms_phone_and_front_legs(body: Body) -> None:
    """Fur-cuffed coat sleeves, left paw holding a glowing Spray-teal selfie smartphone,
    right paw poised with diva flair, and glossy black-and-tan front legs on the pedestal."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Tailored dusk-plum coat sleeve + plush faux-fur wrist cuff!
        _add_ellipsoid(body, tuple(sh), 0.052, 0.052, 0.050, "coat", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(el)], [0.046, 0.038], "coat", u_arm, sides=8)
        cuff_start = el.lerp(wr, 0.72)
        _add_tube(body, [tuple(el), tuple(cuff_start)], [0.036, 0.032], "coat", f_arm, sides=8)
        _add_tube(body, [tuple(cuff_start), tuple(wr)], [0.044, 0.046], "faux-fur", f_arm, sides=8)

        # Cute warm-tan dachshund front paw!
        palm = wr.lerp(ft, 0.55)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.026, 0.034, "fur-tan", hand_b, segs=7, rings=5)

        # === GLOWING SELFIE SMARTPHONE held aloft in her LEFT paw (`side == "l"`)! ===
        if side == "l":
            pc = palm + Vector((0.010, 0.048, 0.030))
            _add_box(body, tuple(pc), 0.038, 0.068, 0.008, "phone", hand_b, yaw=-0.38, pitch=0.18)
            _add_box(body, tuple(pc + Vector((-0.004, 0.002, -0.007))), 0.032, 0.058, 0.003, "screen", hand_b, yaw=-0.38, pitch=0.18)
            # Gold triple camera bump on back of phone facing viewer (+Z)
            _add_box(body, tuple(pc + Vector((0.012, 0.036, 0.008))), 0.015, 0.018, 0.005, "gold", hand_b, yaw=-0.38, pitch=0.18)

        # === GLOSSY BLACK & TAN FRONT LEGS STANDING ON PED_TOP ===
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.03, 0))), tuple(knee)], [0.058, 0.044], "fur-black", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), (ank.x, PED_TOP + 0.026, ank.z)], [0.038, 0.028], "fur-tan", shin_b, sides=8)
        # Cute dachshund front paw firmly planted on PED_TOP
        _add_ellipsoid(body, (ank.x, PED_TOP + 0.028, ank.z + 0.032), 0.036, 0.028, 0.056, "fur-tan", foot_b, segs=8, rings=5)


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

    style = Style(stride=0.65, knee=0.75, waddle=4.0, head=(3.0, -5.5, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Kim Kar-dachshund (#360), Online Trending lifestyle-influencer dachshund.")
    build(args.out, args.previews)
