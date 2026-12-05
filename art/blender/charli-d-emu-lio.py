"""Charli D'Emu-lio (#361), Online Feed dance-trend star emu: a tall, lanky shaggy grey-brown
emu with pale slate-blue emu neck skin, fluffy crown feather crest, Poster-violet & Spray-teal
cropped streetwear hoodie, fluttering mid-dance emu wings, lanky legs in striped athletic socks
and HUGE chunky platform streetwear trainers, plus a glowing tripod ring light with a mounted
recording smartphone standing beside her (`skin='root'`, grounded at y=0). About 1.72 m tall.

    blender -b --factory-startup --python art/blender/charli-d-emu-lio.py -- \\
        --out frontend/public/models/characters/charli-d-emu-lio.glb \\
        [--previews docs/screenshots/blender/charli-d-emu-lio]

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
    "emu-feather": "#72685F",  # shaggy grey-brown emu plumage (torso, rump, shaggy crown)
    "emu-dark": "#4B443E",     # darker brown-grey feather tips & shaggy bustle streaks
    "emu-skin": "#798996",     # authentic pale slate-blue emu upper neck skin
    "emu-leg": "#6E655B",      # lanky scaly grey-brown emu shins
    "beak": "#38363B",         # broad flat dark-slate emu bill
    "hoodie": "#8A7FA8",       # STYLE.md Poster violet: trendy cropped streetwear hoodie
    "hoodie-trim": "#5FA39A",  # STYLE.md Spray teal: drawstrings, stripe & chunky trainer accents
    "hoodie-red": "#C8483B",   # STYLE.md Poster red: trainer pop accent & phone REC indicator
    "sock": "#E8E4DC",         # STYLE.md UI text: crisp white crew socks & chunky trainer soles
    "shoe-body": "#2A2B36",    # dark UI-chrome streetwear trainer upper panels
    "stand": "#26272E",        # STYLE.md Slot: matte dark-chrome ring-light tripod & housing
    "stand-metal": "#4A4D5A",  # telescoping stand collar & phone clamp
    "ring-glow": "#F2EFE8",    # luminous soft-white ring light LED ring
    "eyes": "#F2EFE8",         # bright energetic teenage eyes
    "pupils": "#15141C",       # dark pupils
    "eye-shine": "#FFE3A0",    # ring-light catchlight in her eyes
}

HEIGHT = 1.72

BIPED = Biped(
    spine=(
        (0.0, 0.900, -0.015),  # hips (tall lanky emu legs!)
        (0.0, 1.075, -0.004),  # spine
        (0.0, 1.245, 0.012),   # chest
        (0.0, 1.445, 0.042),   # long slender emu neck
        (0.0, 1.565, 0.068),   # emu head
        (0.0, HEIGHT, 0.055),  # crown (top of bouncy shaggy emu tuft!)
    ),
    arm=(
        (0.155, 1.285, 0.014), # shoulder
        (0.275, 1.240, 0.088), # elbow (dynamic viral dance-challenge pose!)
        (0.325, 1.385, 0.165), # wrist (wings up mid-dance!)
        (0.355, 1.465, 0.195), # wingtip
    ),
    leg=(
        (0.088, 0.875, -0.008),# hip
        (0.132, 0.495, 0.045), # lanky outward dance-stance knee!
        (0.118, 0.125, -0.005),# ankle in high crew sock
        (0.128, 0.020, 0.135), # huge chunky platform trainer toe
    ),
    back=(0.0, 1.235, -0.140),
    tail=((0.0, 0.885, -0.145), (0.0, 0.820, -0.240), (0.0, 0.760, -0.310)),
    hand=(0.340, 1.425, 0.180),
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


def add_ring_light_stand(body: Body) -> None:
    """Glowing tripod ring light on a stand right beside Charli (`skin='root'`, grounded at y=0),
    angled slightly toward her with a mounted smartphone recording her dance challenge!"""
    sx_c, sz_c = -0.56, 0.22
    hub_y = 0.42
    top_y = 1.26

    # Three angled tripod legs grounded cleanly at y = 0.0!
    for i in range(3):
        ang = math.radians(30 + 120 * i)
        fx = sx_c + 0.175 * math.cos(ang)
        fz = sz_c + 0.175 * math.sin(ang)
        _add_tube(body, [(fx, 0.008, fz), (sx_c, hub_y, sz_c)], [0.011, 0.013], "stand", "root", sides=6)
        _add_ellipsoid(body, (fx, 0.009, fz), 0.014, 0.009, 0.014, "stand-metal", "root", segs=6, rings=4)

    # Central telescoping tripod pole + height-lock collars
    _add_tube(body, [(sx_c, hub_y - 0.05, sz_c), (sx_c, top_y, sz_c)], [0.016, 0.012], "stand", "root", sides=7)
    _add_tube(body, [(sx_c, hub_y - 0.01, sz_c), (sx_c, hub_y + 0.04, sz_c)], [0.024, 0.022], "stand-metal", "root", sides=7)
    _add_tube(body, [(sx_c, 0.86, sz_c), (sx_c, 0.90, sz_c)], [0.020, 0.020], "stand-metal", "root", sides=7)

    # Large circular glowing ring light (angled ~28 deg toward Charli!)
    ring_y = top_y + 0.165
    ring_r = 0.155
    yaw = math.radians(-30)  # angled slightly inward toward Charli (+X)
    cy, sy = math.cos(yaw), math.sin(yaw)

    def _ring_pt(theta: float, r: float, dz: float = 0.0) -> Point:
        lx = r * math.cos(theta)
        ly = r * math.sin(theta)
        return (sx_c + lx * cy + dz * sy, ring_y + ly, sz_c - lx * sy + dz * cy)

    # Back dark-chrome ring housing + glowing front LED ring + Spray-teal rim halo!
    n_seg = 15
    back_pts = [_ring_pt(2.0 * math.pi * i / (n_seg - 1), ring_r, dz=-0.012) for i in range(n_seg)]
    front_pts = [_ring_pt(2.0 * math.pi * i / (n_seg - 1), ring_r, dz=0.008) for i in range(n_seg)]
    _add_tube(body, back_pts, [0.018] * n_seg, "stand", "root", sides=6)
    _add_tube(body, front_pts, [0.016] * n_seg, "ring-glow", "root", sides=6)

    # Tiny smartphone mounted on flexible goose-neck right in the center of the ring light!
    _add_tube(body, [(sx_c, top_y + 0.01, sz_c), (sx_c, ring_y - 0.025, sz_c)], [0.008, 0.007], "stand-metal", "root", sides=5)
    _add_box(body, (sx_c, ring_y, sz_c), 0.032, 0.056, 0.008, "stand", "root", yaw=yaw)
    _add_box(body, (sx_c + 0.005 * sy, ring_y, sz_c + 0.005 * cy), 0.026, 0.048, 0.004, "hoodie-trim", "root", yaw=yaw)
    # Glowing Poster-red REC dot on the phone!
    _add_ellipsoid(body, (sx_c + 0.010 * sy, ring_y + 0.034, sz_c + 0.010 * cy), 0.007, 0.007, 0.005, "hoodie-red", "root", segs=6, rings=3)


def add_emu_head_and_neck(body: Body) -> None:
    """Long slender S-curved emu neck (pale slate-blue skin + shaggy grey-brown feathers),
    narrow expressive emu head with fluffy shaggy hair-tuft, bright hyper eyes, and flat emu bill!"""
    # Long slender emu neck curving gently forward!
    neck_pts = [
        (0.0, 1.275, 0.018),
        (0.0, 1.355, 0.026),
        (0.0, 1.445, 0.045),
        (0.0, 1.525, 0.064),
        (0.0, 1.575, 0.070),
    ]
    neck_skin = blend((1.28, "chest"), (1.42, "neck"), (1.55, "head"), soft=0.05)
    _add_tube(body, neck_pts, [0.066, 0.050, 0.044, 0.046, 0.052], "emu-skin", neck_skin, sides=8)
    # Shaggy feathered collar tufts along back & base of neck (authentic emu plumage!)
    _add_tube(
        body,
        [(0.0, 1.290, -0.022), (0.0, 1.385, -0.006), (0.0, 1.485, 0.018), (0.0, 1.565, 0.025)],
        [0.052, 0.040, 0.036, 0.038],
        "emu-feather",
        neck_skin,
        sides=7,
    )

    # Expressive slender emu head
    head_rings = [
        _oval_ring(1.555, 0.052, 0.066, 0.072, n=14),
        _oval_ring(1.605, 0.066, 0.082, 0.074, n=14),
        _oval_ring(1.655, 0.064, 0.078, 0.068, n=14),
        _oval_ring(1.690, 0.044, 0.052, 0.060, n=14),
    ]
    _add_loft(body, head_rings, "emu-feather", "head")

    # Iconic wild, fluffy shaggy EMU CROWN HAIR-TUFT bouncing up to HEIGHT = 1.72!
    tuft_specs = [
        ((0.000, 1.675, 0.064), (0.004, HEIGHT, 0.052), 0.028, "emu-dark"),
        ((-0.026, 1.665, 0.058), (-0.058, 1.712, 0.045), 0.022, "emu-feather"),
        ((0.026, 1.665, 0.058), (0.058, 1.708, 0.048), 0.022, "emu-feather"),
        ((0.000, 1.665, 0.030), (0.000, 1.695, -0.032), 0.026, "emu-dark"),
        ((-0.022, 1.645, 0.020), (-0.052, 1.640, -0.025), 0.020, "emu-feather"),
        ((0.022, 1.645, 0.020), (0.052, 1.640, -0.025), 0.020, "emu-feather"),
    ]
    for p0, p1, r0, mat in tuft_specs:
        _add_tube(body, [p0, p1], [r0, 0.006], mat, "head", sides=6)

    # Broad flat dark-slate emu bill (slightly parted in a joyful energetic smile!)
    _add_ellipsoid(body, (0.0, 1.610, 0.168), 0.036, 0.015, 0.056, "beak", "head", segs=8, rings=5, tilt_x=0.06)
    _add_ellipsoid(body, (0.0, 1.584, 0.156), 0.030, 0.011, 0.046, "beak", "head", segs=8, rings=4, tilt_x=-0.16)

    # Big bright hyper teenage emu eyes + expressive brows!
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.628, 0.128
        _add_ellipsoid(body, (ex, ey, ez), 0.019, 0.022, 0.013, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.42)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.009), 0.011, 0.012, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.42)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.007, ez + 0.013), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        _add_tube(body, [(sx * 0.022, 1.656, 0.132), (sx * 0.048, 1.662, 0.124), (sx * 0.066, 1.652, 0.106)], [0.005, 0.006, 0.004], "emu-dark", "head", sides=5)


def add_cropped_hoodie_and_emu_body(body: Body) -> None:
    """Shaggy grey-brown plump emu torso & feathery tail bustle wearing a trendy cropped
    Poster-violet streetwear hoodie with Spray-teal drawstrings and folded hood!"""
    # Shaggy feathered lower emu body & plump hips peeking below the cropped hoodie!
    emu_levels = [
        (0.815, 0.125, 0.135, -0.025),
        (0.915, 0.148, 0.156, -0.022),
        (1.035, 0.140, 0.142, -0.010),
        (1.135, 0.125, 0.122, 0.002),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in emu_levels], "emu-feather", TORSO_SKIN)

    # Shaggy drooping emu tail bustle ("feathery skirt" at the back!)
    for tx, ty, tz, rad, mat in (
        (0.0, 0.855, -0.175, 0.078, "emu-feather"),
        (-0.055, 0.835, -0.158, 0.056, "emu-dark"),
        (0.055, 0.835, -0.158, 0.056, "emu-dark"),
        (0.0, 0.785, -0.228, 0.058, "emu-dark"),
    ):
        _add_ellipsoid(body, (tx, ty, tz), rad, rad * 1.15, rad * 0.95, mat, "tail_1", segs=8, rings=5, tilt_x=0.35)

    # === TRENDY CROPPED POSTER-VIOLET STREETWEAR HOODIE (cropped crisp at y = 1.07!) ===
    hoodie_levels = [
        (1.068, 0.162, 0.146, 0.000),  # crisp cropped boxy hem!
        (1.150, 0.160, 0.142, 0.006),
        (1.245, 0.154, 0.134, 0.012),
        (1.310, 0.118, 0.106, 0.016),
        (1.340, 0.082, 0.078, 0.020),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in hoodie_levels], "hoodie", TORSO_SKIN)

    # Spray-teal sporty bottom ribbed trim + chest stripe across cropped hoodie!
    _add_loft(
        body,
        [_oval_ring(1.055, 0.158, 0.142, 0.000, n=14), _oval_ring(1.080, 0.164, 0.148, 0.000, n=14)],
        "hoodie-trim",
        TORSO_SKIN,
    )
    _add_loft(
        body,
        [_oval_ring(1.185, 0.161, 0.143, 0.008, n=14), _oval_ring(1.215, 0.160, 0.142, 0.010, n=14)],
        "hoodie-trim",
        TORSO_SKIN,
    )

    # Bouncy Spray-teal hoodie drawstrings swinging from the collar + cozy draped hood behind neck!
    for sx in (1, -1):
        _add_tube(
            body,
            [(sx * 0.042, 1.318, 0.092), (sx * 0.056, 1.225, 0.146), (sx * 0.068, 1.155, 0.152)],
            [0.007, 0.006, 0.008],
            "hoodie-trim",
            TORSO_SKIN,
            sides=5,
        )
    _add_tube(
        body,
        [(-0.085, 1.320, 0.042), (-0.095, 1.330, -0.052), (0.0, 1.320, -0.108), (0.095, 1.330, -0.052), (0.085, 1.320, 0.042)],
        [0.026, 0.036, 0.042, 0.036, 0.026],
        "hoodie",
        blend((1.25, "chest"), (1.35, "neck"), soft=0.04),
        sides=7,
    )


def add_dancing_wings_lanky_legs_and_huge_trainers(body: Body) -> None:
    """Baggy cropped-hoodie sleeves with fluttering emu wings raised mid-dance, plus long lanky
    emu legs in striped white crew socks and HUGE chunky platform streetwear trainers!"""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Oversized baggy streetwear hoodie sleeves with Spray-teal ribbed cuffs
        _add_ellipsoid(body, tuple(sh), 0.056, 0.056, 0.054, "hoodie", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(el)], [0.052, 0.048], "hoodie", u_arm, sides=8)
        cuff_a = el.lerp(wr, 0.78)
        _add_tube(body, [tuple(el), tuple(cuff_a)], [0.046, 0.042], "hoodie", f_arm, sides=8)
        _add_tube(body, [tuple(cuff_a), tuple(wr)], [0.038, 0.036], "hoodie-trim", f_arm, sides=8)

        # Cute fluttering shaggy grey-brown emu wingtips popping out mid-dance!
        palm = wr.lerp(ft, 0.48)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.034, 0.024, "emu-feather", hand_b, segs=7, rings=4)
        w_dir = (ft - wr).normalized()
        for off_x, flen, mat in ((-0.016, 0.068, "emu-dark"), (0.0, 0.082, "emu-feather"), (0.016, 0.065, "emu-dark")):
            fb = palm + Vector((sx * off_x, 0, 0))
            _add_tube(body, [tuple(fb), tuple(fb + w_dir * flen + Vector((sx * off_x * 1.4, 0, 0)))], [0.011, 0.004], mat, hand_b, sides=5)

        # === LANKY EMU LEGS IN STRIPED CREW SOCKS ===
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Feathered upper emu drumstick tapering to lanky scaly leg!
        mid_thigh = hip.lerp(knee, 0.42)
        _add_tube(body, [tuple(hip + Vector((0, 0.04, 0))), tuple(mid_thigh)], [0.066, 0.042], "emu-feather", thigh_b, sides=8)
        _add_tube(body, [tuple(mid_thigh), tuple(knee)], [0.034, 0.026], "emu-leg", thigh_b, sides=8)
        # Long lanky shin down to crew sock top!
        sock_top = knee.lerp(ank, 0.52)
        _add_tube(body, [tuple(knee), tuple(sock_top)], [0.025, 0.022], "emu-leg", shin_b, sides=8)
        # White athletic crew sock with Spray-teal & Poster-violet sport stripes!
        _add_tube(body, [tuple(sock_top), tuple(ank + Vector((0, -0.02, 0)))], [0.030, 0.032], "sock", shin_b, sides=8)
        stripe_y = sock_top.lerp(ank, 0.16)
        _add_tube(body, [tuple(stripe_y + Vector((0, 0.010, 0))), tuple(stripe_y + Vector((0, -0.010, 0)))], [0.032, 0.032], "hoodie-trim", shin_b, sides=8)

        # === HUGE CHUNKY PLATFORM STREETWEAR TRAINERS (iconic silhouette, grounded cleanly at y = 0.0!) ===
        fx, fz = ank.x + sx * 0.008, ank.z + 0.048
        # Thick oversized chunky white platform sole (y = 0.000 -> 0.055!)
        _add_loft(
            body,
            [
                _oval_ring(0.000, 0.072, 0.148, fz, fx, n=12),
                _oval_ring(0.028, 0.076, 0.156, fz + 0.004, fx, n=12),
                _oval_ring(0.056, 0.070, 0.146, fz, fx, n=12),
            ],
            "sock",
            foot_b,
        )
        # Sculpted dark streetwear trainer upper + puffy tongue
        _add_loft(
            body,
            [
                _oval_ring(0.054, 0.066, 0.138, fz - 0.004, fx, n=12),
                _oval_ring(0.105, 0.058, 0.114, fz - 0.012, fx, n=12),
                _oval_ring(0.136, 0.044, 0.068, fz - 0.036, fx, n=12),
            ],
            "shoe-body",
            foot_b,
        )
        # Vibrant Spray-teal toe bumper + Poster-violet heel counter + Poster-red side swoosh accent!
        _add_ellipsoid(body, (fx, 0.082, fz + 0.102), 0.054, 0.032, 0.044, "hoodie-trim", foot_b, segs=8, rings=4)
        _add_ellipsoid(body, (fx, 0.094, fz - 0.098), 0.054, 0.036, 0.038, "hoodie", foot_b, segs=8, rings=4)
        _add_box(body, (fx + sx * 0.060, 0.082, fz + 0.010), 0.009, 0.014, 0.046, "hoodie-red", foot_b, yaw=sx * 0.08, pitch=0.14)
        # Crisp white trainer laces across the chunky vamp
        for lz_off, ly_off in ((0.028, 0.122), (0.054, 0.112), (0.078, 0.102)):
            _add_tube(
                body,
                [(fx - 0.028, ly_off, fz + lz_off), (fx + 0.028, ly_off, fz + lz_off)],
                [0.006, 0.006],
                "sock",
                foot_b,
                sides=5,
            )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("charli-d-emu-lio", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_ring_light_stand(body)
    add_emu_head_and_neck(body)
    add_cropped_hoodie_and_emu_body(body)
    add_dancing_wings_lanky_legs_and_huge_trainers(body)

    body.finish("charli-d-emu-lio", rig.object)

    style = Style(stride=1.05, knee=1.05, waddle=6.5, head=(6.0, -6.5, 5.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Charli D'Emu-lio (#361), Online Feed dance-trend star emu.")
    build(args.out, args.previews)
