"""Pidge Hilton (#363), Online Inbox heiress pigeon: a plump dove-grey pigeon with classic
charcoal wing bars and shimmering iridescent emerald-teal & orchid-violet neck plumage, a
dainty Sign-gold heiress tiara and pearl necklace, HUGE oversized glamorous sunglasses, perched
daintily on a plush burgundy-velvet & Sign-gold hotel stool (`skin='root'`, y=0..0.380), and
carrying a tiny quilted dusty-rose designer handbag on her left wing with an EVEN TINIER pigeon
peeking right out of it! About 1.48 m tall (including velvet stool).

    blender -b --factory-startup --python art/blender/pidge-hilton.py -- \\
        --out frontend/public/models/characters/pidge-hilton.glb \\
        [--previews docs/screenshots/blender/pidge-hilton]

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
    "pidge-grey": "#959CA8",   # plump dove-grey pigeon plumage
    "pidge-light": "#B4BAC6",  # soft light dove-grey chest/crown highlight
    "pidge-dark": "#4B505E",   # iconic dark charcoal pigeon wing bars & tail band
    "irid-green": "#4E9A8A",   # shimmering iridescent Spray-teal green pigeon neck sheen
    "irid-violet": "#8A7FA8",  # shimmering iridescent Poster-violet pigeon neck sheen
    "beak": "#383640",         # dainty dark pigeon beak
    "cere": "#EAE6DE",         # authentic pale white pigeon cere + pearl necklace
    "feet": "#C86F74",         # classic pink pigeon feet perched on velvet stool
    "shades": "#231B2E",       # huge oversized glamorous smoked sunglasses lenses
    "shades-glint": "#8C7CAA", # violet screen-glow reflection across big sunglasses
    "gold": "#E3C58A",         # STYLE.md Sign gold: sunglasses frames, tiara, stool legs & handbag clasp
    "handbag": "#C47088",      # chic quilted dusty-rose designer mini handbag
    "handbag-trim": "#9E4F66", # deeper dusty-rose handbag piping & gusset
    "velvet": "#7D3750",       # plush burgundy-rose velvet hotel stool cushion
    "velvet-dark": "#562236",  # deep velvet piping & base trim
    "eyes": "#EAE6DE",         # Pidge Hilton's own eyes (face.ts)
    "pupils": "#15141C",       # Pidge Hilton's own pupils (face.ts)
    "eye-shine": "#FFE3A0",    # warm glint (face.ts)
    "eyelids": "#7D8594",      # dove eyelids behind shades (face.ts)
    "brows": "#4B505E",        # glamorous arched brows peeking over shades (face.ts)
    "mouth": "#24222A",        # subtle beak parting line (face.ts)
    "mini-eye": "#EAE6DE",     # distinct material name for the tiny handbag pigeon (NOT "eyes"!)
    "mini-pupil": "#15141C",   # distinct material name for the tiny handbag pigeon (NOT "pupils"!)
}

STOOL_TOP = 0.380
HEIGHT = 1.48

BIPED = Biped(
    spine=(
        (0.0, STOOL_TOP + 0.355, -0.012),  # hips (plump pigeon silhouette perched on stool!)
        (0.0, STOOL_TOP + 0.515, -0.002),  # spine
        (0.0, STOOL_TOP + 0.695, 0.015),   # puffed-out glamorous pigeon chest
        (0.0, STOOL_TOP + 0.840, 0.024),   # shimmering iridescent neck
        (0.0, STOOL_TOP + 0.935, 0.032),   # pigeon head
        (0.0, HEIGHT, 0.025),              # crown (top of Sign-gold heiress tiara!)
    ),
    arm=(
        (0.185, STOOL_TOP + 0.720, 0.008), # shoulder
        (0.270, STOOL_TOP + 0.560, 0.068), # elbow (glamorous handbag-carrying wing crook!)
        (0.250, STOOL_TOP + 0.545, 0.180), # wrist (left wing holds tiny handbag + tiny pigeon!)
        (0.220, STOOL_TOP + 0.565, 0.248), # wingtip
    ),
    leg=(
        (0.082, STOOL_TOP + 0.335, -0.004),# hip
        (0.086, STOOL_TOP + 0.180, 0.012), # knee
        (0.086, STOOL_TOP + 0.045, 0.002), # ankle
        (0.086, STOOL_TOP + 0.010, 0.085), # pink pigeon toes perched atop velvet stool
    ),
    back=(0.0, STOOL_TOP + 0.680, -0.155),
    tail=((0.0, STOOL_TOP + 0.335, -0.155), (0.0, STOOL_TOP + 0.235, -0.275), (0.0, STOOL_TOP + 0.165, -0.365)),
    hand=(0.235, STOOL_TOP + 0.555, 0.214),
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
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    vert_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    n = len(vert_rings[0])
    faces: list[bmesh.types.BMFace] = []
    overrides: list[tuple[bmesh.types.BMFace, str]] = []
    for r_idx, (r0, r1) in enumerate(zip(vert_rings[:-1], vert_rings[1:])):
        r_part = row_parts.get(r_idx, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                continue
            faces.append(f)
            if r_part != part:
                overrides.append((f, r_part))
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
    _assign_part_and_skin(body, faces, part, skin, smooth=smooth)
    for f, p_name in overrides:
        f.material_index = _ensure_slot(body, p_name)
    return faces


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


def add_velvet_stool(body: Body) -> None:
    """Plush burgundy-velvet & Sign-gold boutique hotel stool (`skin='root'`, y=0..STOOL_TOP)
    with crisply faceted velvet cushion, braided gold trim, tapered brass legs & stretcher ring."""
    for i in range(4):
        ang = math.radians(45 + 90 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        _add_tube(body, [(0.235 * ca, 0.008, 0.235 * sa), (0.175 * ca, 0.265, 0.175 * sa)], [0.013, 0.017], "gold", "root", sides=6, smooth=False)
        _add_ellipsoid(body, (0.235 * ca, 0.010, 0.235 * sa), 0.017, 0.010, 0.017, "velvet-dark", "root", segs=6, rings=3, smooth=False)

    ring_pts = [(0.208 * math.cos(2.0 * math.pi * i / 12), 0.125, 0.208 * math.sin(2.0 * math.pi * i / 12)) for i in range(13)]
    _add_tube(body, ring_pts, [0.011] * len(ring_pts), "gold", "root", sides=5, smooth=False)

    cushion_levels = [
        (0.250, 0.228, 0.228, 0.0),
        (0.285, 0.256, 0.256, 0.0),
        (0.348, 0.260, 0.260, 0.0),
        (STOOL_TOP, 0.230, 0.230, 0.0),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in cushion_levels], "velvet", "root", smooth=False)
    _add_loft(body, [_oval_ring(0.256, 0.248, 0.248, 0.0, n=12), _oval_ring(0.280, 0.258, 0.258, 0.0, n=12)], "gold", "root", smooth=False)
    _add_loft(body, [_oval_ring(0.352, 0.262, 0.262, 0.0, n=12), _oval_ring(0.368, 0.254, 0.254, 0.0, n=12)], "velvet-dark", "root", smooth=False)


def add_pigeon_head_shades_and_tiara(body: Body) -> None:
    """Graceful S-curved iridescent rock-dove neck, pearl necklace, sculpted dove-grey pigeon head,
    dainty beak & pale cere with `mouth` line, full `face.ts` eye & arched brow materials,
    HUGE faceted butterfly diva sunglasses, and a dainty multi-pointed Sign-gold heiress tiara."""
    y0 = STOOL_TOP
    neck_skin = blend((y0 + 0.78, "chest"), (y0 + 0.85, "neck"), (y0 + 0.92, "head"), soft=0.03)

    # Continuous graceful S-curved rock-dove neck with layered iridescent emerald-teal & orchid-violet bands!
    neck_levels = [
        (y0 + 0.750, 0.136, 0.128, 0.018),
        (y0 + 0.805, 0.112, 0.106, 0.024),
        (y0 + 0.858, 0.094, 0.090, 0.030),
        (y0 + 0.902, 0.084, 0.084, 0.034),
        (y0 + 0.932, 0.080, 0.082, 0.034),
    ]
    _add_loft(
        body,
        [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in neck_levels],
        "irid-green",
        neck_skin,
        smooth=False,
        row_parts={1: "irid-violet", 2: "irid-green", 3: "pidge-grey"},
    )

    # Glamorous heiress pearl necklace nestled on her shimmering iridescent neck
    for i in range(11):
        ang = math.radians(-92 + 184 * i / 10)
        px = 0.122 * math.sin(ang)
        pz = 0.022 + 0.118 * math.cos(ang)
        py = y0 + 0.794 - 0.020 * math.cos(ang)
        _add_ellipsoid(body, (px, py, pz), 0.014, 0.014, 0.014, "cere", "chest", segs=6, rings=3, smooth=False)

    # Angular sculpted dove-grey pigeon head
    head_rings = [
        _oval_ring(y0 + 0.918, 0.076, 0.084, 0.034, n=12),
        _oval_ring(y0 + 0.968, 0.094, 0.104, 0.036, n=12),
        _oval_ring(y0 + 1.022, 0.092, 0.100, 0.032, n=12),
        _oval_ring(y0 + 1.064, 0.070, 0.076, 0.026, n=12),
        _oval_ring(y0 + 1.084, 0.036, 0.040, 0.024, n=12),
    ]
    _add_loft(body, head_rings, "pidge-grey", "head", smooth=False)

    # Dainty multi-pointed Sign-gold heiress tiara with tiny pearl tips (reaches HEIGHT = 1.48!)
    tiara_pts = [
        (-0.052, y0 + 1.064, 0.046),
        (-0.034, y0 + 1.082, 0.068),
        (0.000, y0 + 1.088, 0.076),
        (0.034, y0 + 1.082, 0.068),
        (0.052, y0 + 1.064, 0.046),
    ]
    _add_tube(body, tiara_pts, [0.007] * 5, "gold", "head", sides=5, smooth=False)
    for tx, ty_top, tz in ((0.0, HEIGHT - 0.006, 0.078), (-0.030, HEIGHT - 0.018, 0.068), (0.030, HEIGHT - 0.018, 0.068)):
        _add_tube(body, [(tx, y0 + 1.082, tz), (tx, ty_top, tz)], [0.010, 0.004], "gold", "head", sides=4, smooth=False)
        _add_ellipsoid(body, (tx, ty_top + 0.005, tz), 0.006, 0.006, 0.006, "cere", "head", segs=5, rings=3, smooth=False)

    # Dainty sculpted dark pigeon beak + classic pale white pigeon cere + `mouth` parting line!
    beak_top = [
        (-0.016, y0 + 0.964, 0.130), (0.016, y0 + 0.964, 0.130),
        (0.0, y0 + 0.980, 0.132),
        (-0.010, y0 + 0.958, 0.184), (0.010, y0 + 0.958, 0.184),
        (0.0, y0 + 0.966, 0.186),
        (0.0, y0 + 0.946, 0.220),
    ]
    body.hull(beak_top, "beak", "head")
    beak_bot = [
        (-0.013, y0 + 0.952, 0.130), (0.013, y0 + 0.952, 0.130),
        (-0.008, y0 + 0.946, 0.180), (0.008, y0 + 0.946, 0.180),
        (0.0, y0 + 0.944, 0.205),
    ]
    body.hull(beak_bot, "beak", "head")
    _add_ellipsoid(body, (0.0, y0 + 0.978, 0.146), 0.020, 0.012, 0.015, "cere", "head", segs=7, rings=4, smooth=False)
    _add_tube(body, [(-0.012, y0 + 0.958, 0.146), (0.0, y0 + 0.954, 0.172), (0.012, y0 + 0.958, 0.146)], [0.0035, 0.004, 0.0035], "mouth", "head", sides=4, smooth=False)

    # Full face.ts eye & brow materials (glamorous arched brows peeking cleanly over her butterfly shades!)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.048, y0 + 1.005, 0.120
        _add_ellipsoid(body, (ex, ey, ez), 0.015, 0.016, 0.010, "eyes", "head", segs=7, rings=4, tilt_y=-sx * 0.30)
        _add_ellipsoid(body, (ex, ey + 0.008, ez + 0.003), 0.016, 0.009, 0.011, "eyelids", "head", segs=7, rings=3, tilt_y=-sx * 0.30)
        _add_ellipsoid(body, (ex, ey, ez + 0.008), 0.008, 0.009, 0.005, "pupils", "head", segs=6, rings=3)
        _add_ellipsoid(body, (ex + sx * 0.003, ey + 0.004, ez + 0.011), 0.003, 0.003, 0.0025, "eye-shine", "head", segs=5, rings=3)
        # Glamorous arched brows peeking expressively right above the huge shades (`brows`!)
        _add_tube(
            body,
            [(sx * 0.022, y0 + 1.052, 0.122), (sx * 0.056, y0 + 1.062, 0.114), (sx * 0.088, y0 + 1.050, 0.092)],
            [0.005, 0.006, 0.004],
            "brows",
            "head",
            sides=4,
            smooth=False,
        )

    # HUGE oversized faceted gold-rimmed butterfly diva sunglasses
    for sx in (1, -1):
        gx, gy, gz = sx * 0.064, y0 + 1.006, 0.148
        _add_ellipsoid(body, (gx, gy, gz), 0.058, 0.044, 0.012, "gold", "head", segs=8, rings=4, tilt_y=-sx * 0.25, tilt_z=sx * 0.16, smooth=False)
        _add_box(body, (gx + sx * 0.048, gy + 0.026, gz - 0.012), 0.014, 0.008, 0.006, "gold", "head", yaw=-sx * 0.25, roll=sx * 0.32)
        _add_ellipsoid(body, (gx, gy, gz + 0.005), 0.051, 0.038, 0.010, "shades", "head", segs=8, rings=4, tilt_y=-sx * 0.25, tilt_z=sx * 0.16, smooth=False)
        _add_box(body, (gx + sx * 0.012, gy + 0.014, gz + 0.014), 0.022, 0.008, 0.002, "shades-glint", "head", yaw=-sx * 0.25, roll=sx * 0.24)
        _add_tube(body, [(sx * 0.114, y0 + 1.016, 0.130), (sx * 0.102, y0 + 1.016, 0.036)], [0.007, 0.005], "gold", "head", sides=4, smooth=False)
    _add_tube(body, [(-0.025, y0 + 1.012, 0.158), (0.0, y0 + 1.016, 0.164), (0.025, y0 + 1.012, 0.158)], [0.007, 0.008, 0.007], "gold", "head", sides=4, smooth=False)


def add_plump_pigeon_torso(body: Body) -> None:
    """Plump, regal, puffed-chest dove-grey pigeon torso with crisp feather planes and a 5-feather
    banded grey-and-charcoal fan tail."""
    y0 = STOOL_TOP
    torso_levels = [
        (y0 + 0.245, 0.096, 0.100, -0.022),
        (y0 + 0.305, 0.156, 0.152, -0.022),
        (y0 + 0.430, 0.198, 0.190, -0.014),
        (y0 + 0.585, 0.208, 0.200, 0.006),   # proud puffed-out pigeon breast!
        (y0 + 0.725, 0.174, 0.164, 0.014),
        (y0 + 0.785, 0.132, 0.124, 0.018),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in torso_levels], "pidge-grey", TORSO_SKIN, smooth=True)

    # Classic 5-feather banded rock-dove fan tail behind her on the velvet stool!
    for tx, tz_len in ((0.0, 0.235), (0.042, 0.218), (-0.042, 0.218), (0.082, 0.192), (-0.082, 0.192)):
        p0 = (tx * 0.32, y0 + 0.335, -0.150)
        pm = (tx * 0.74, y0 + 0.258, -0.150 - tz_len * 0.62)
        p1 = (tx, y0 + 0.212, -0.150 - tz_len)
        _add_tube(body, [p0, pm], [0.030, 0.026], "pidge-grey", "tail_1", sides=5, smooth=False)
        _add_tube(body, [pm, p1], [0.026, 0.012], "pidge-dark", "tail_1", sides=5, smooth=False)


def add_wings_handbag_with_mini_pigeon_and_feet(body: Body) -> None:
    """Dove-grey pigeon wings with flush double charcoal rock-dove wing bars & layered primary
    feathers, left wing carrying a sculpted quilted dusty-rose couture handbag WITH AN EVEN TINIER
    PIGEON (wearing mini tiara & shades!) peeking out, and pink pigeon toes perched on the stool."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        _add_ellipsoid(body, tuple(sh), 0.062, 0.066, 0.060, "pidge-grey", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        # Sculpted upper wing with integrated double charcoal rock-dove wing bars!
        p1 = sh.lerp(el, 0.34)
        p2 = sh.lerp(el, 0.48)
        p3 = sh.lerp(el, 0.64)
        p4 = sh.lerp(el, 0.78)
        _add_tube(body, [tuple(sh), tuple(p1)], [0.056, 0.052], "pidge-grey", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(p1), tuple(p2)], [0.055, 0.053], "pidge-dark", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(p2), tuple(p3)], [0.050, 0.048], "pidge-grey", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(p3), tuple(p4)], [0.051, 0.049], "pidge-dark", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(p4), tuple(el)], [0.047, 0.045], "pidge-grey", u_arm, sides=7, smooth=False)

        palm = wr.lerp(ft, 0.48)
        _add_tube(body, [tuple(el), tuple(wr), tuple(palm)], [0.044, 0.030, 0.028], "pidge-grey", f_arm, sides=7, smooth=False)
        _add_ellipsoid(body, tuple(palm), 0.030, 0.026, 0.036, "pidge-dark", hand_b, segs=6, rings=4, smooth=False)

        w_dir = (ft - wr).normalized()
        alula = wr.lerp(palm, 0.5) + Vector((-sx * 0.012, 0.018, 0.008))
        _add_tube(body, [tuple(alula), tuple(alula + w_dir * 0.045 + Vector((-sx * 0.010, 0.018, 0.0)))], [0.010, 0.004], "pidge-grey", hand_b, sides=4, smooth=False)
        for dy_f, flen in ((0.016, 0.082), (0.004, 0.098), (-0.008, 0.090), (-0.020, 0.072)):
            fb = palm + Vector((0, dy_f * 0.45, 0))
            _add_tube(body, [tuple(fb), tuple(fb + w_dir * flen + Vector((0, dy_f, 0)))], [0.013, 0.003], "pidge-dark", hand_b, sides=5, smooth=False)

        # === SCULPTED COUTURE HANDBAG WITH EVEN TINIER BABY PIGEON (`side == "l"`, left wing) ===
        if side == "l":
            hb = wr + Vector((0.044, -0.155, 0.028))
            for sz_h in (-0.034, 0.034):
                _add_tube(
                    body,
                    [
                        (hb.x - 0.045, hb.y + 0.056, hb.z + sz_h),
                        (hb.x - 0.035, hb.y + 0.148, hb.z + sz_h * 0.7),
                        (wr.x + 0.012, wr.y + 0.018, wr.z + sz_h * 0.4),
                        (hb.x + 0.042, hb.y + 0.140, hb.z + sz_h * 0.7),
                        (hb.x + 0.045, hb.y + 0.056, hb.z + sz_h),
                    ],
                    [0.006] * 5,
                    "gold",
                    hand_b,
                    sides=5,
                    smooth=False,
                )
            # Sculpted trapezoidal couture dusty-rose designer tote (wider base, tailored top!)
            bag_rings = [
                _oval_ring(hb.y - 0.066, 0.088, 0.058, hb.z, hb.x, n=8),
                _oval_ring(hb.y - 0.012, 0.084, 0.056, hb.z, hb.x, n=8),
                _oval_ring(hb.y + 0.056, 0.074, 0.048, hb.z, hb.x, n=8),
            ]
            _add_loft(body, bag_rings, "handbag", hand_b, smooth=False)
            # Couture deeper-rose base trim + Sign-gold frame & turn-lock clasp
            _add_loft(
                body,
                [_oval_ring(hb.y - 0.070, 0.090, 0.060, hb.z, hb.x, n=8), _oval_ring(hb.y - 0.050, 0.089, 0.059, hb.z, hb.x, n=8)],
                "handbag-trim",
                hand_b,
                smooth=False,
            )
            _add_loft(
                body,
                [_oval_ring(hb.y + 0.054, 0.078, 0.052, hb.z, hb.x, n=8), _oval_ring(hb.y + 0.066, 0.076, 0.050, hb.z, hb.x, n=8)],
                "gold",
                hand_b,
                smooth=False,
            )
            _add_box(body, (hb.x + 0.008, hb.y + 0.015, hb.z + 0.056), 0.018, 0.015, 0.006, "gold", hand_b, yaw=0.14)

            # === EVEN TINIER BABY PIGEON PEEKING HAPPILY OUT OF THE HANDBAG ===
            # Uses 'mini-eye' & 'mini-pupil' (NEVER 'eyes'/'pupils') so face.ts only animates Pidge!
            mp = hb + Vector((0.006, 0.078, 0.006))
            _add_ellipsoid(body, (mp.x, mp.y - 0.008, mp.z), 0.044, 0.036, 0.042, "pidge-grey", hand_b, segs=7, rings=4, smooth=False)
            _add_ellipsoid(body, (mp.x, mp.y + 0.022, mp.z + 0.004), 0.034, 0.016, 0.032, "irid-green", hand_b, segs=7, rings=3, smooth=False)
            mh = mp + Vector((0.0, 0.054, 0.008))
            _add_ellipsoid(body, tuple(mh), 0.034, 0.034, 0.036, "pidge-grey", hand_b, segs=7, rings=4, smooth=False)
            _add_tube(body, [tuple(mh + Vector((0, -0.002, 0.030))), tuple(mh + Vector((0, -0.006, 0.060)))], [0.010, 0.003], "beak", hand_b, sides=5, smooth=False)
            _add_ellipsoid(body, tuple(mh + Vector((0, 0.006, 0.033))), 0.009, 0.006, 0.007, "cere", hand_b, segs=5, rings=3, smooth=False)
            for msx in (-1, 1):
                _add_ellipsoid(body, tuple(mh + Vector((msx * 0.018, 0.008, 0.026))), 0.009, 0.009, 0.006, "mini-eye", hand_b, segs=5, rings=3, smooth=False)
                _add_ellipsoid(body, tuple(mh + Vector((msx * 0.018, 0.008, 0.031))), 0.005, 0.005, 0.004, "mini-pupil", hand_b, segs=5, rings=3, smooth=False)
            # Tiny matching Sign-gold mini-tiara!
            _add_tube(body, [tuple(mh + Vector((-0.014, 0.030, 0.014))), tuple(mh + Vector((0.0, 0.044, 0.016))), tuple(mh + Vector((0.014, 0.030, 0.014)))], [0.005, 0.007, 0.005], "gold", hand_b, sides=4, smooth=False)

        # Plump pigeon thighs & pink pigeon toes perched cleanly on STOOL_TOP
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.04, 0))), tuple(knee)], [0.062, 0.036], "pidge-grey", thigh_b, sides=7, smooth=False)
        _add_tube(body, [tuple(knee), (ank.x, STOOL_TOP + 0.016, ank.z)], [0.022, 0.016], "feet", shin_b, sides=6, smooth=False)
        for sp_x, tlen in ((-0.028, 0.084), (0.000, 0.098), (0.028, 0.084)):
            _add_tube(body, [(ank.x, STOOL_TOP + 0.014, ank.z), (ank.x + sp_x, STOOL_TOP + 0.008, ank.z + tlen)], [0.011, 0.005], "feet", foot_b, sides=5, smooth=False)
        _add_tube(body, [(ank.x, STOOL_TOP + 0.014, ank.z), (ank.x, STOOL_TOP + 0.008, ank.z - 0.050)], [0.010, 0.005], "feet", foot_b, sides=5, smooth=False)


def _stool_perched_sit_clips(rig, style: Style) -> None:
    """Keep all 47 clip names (`sit`, `sit_down`, `stand_up`) with Pidge settled regally on her
    velvet hotel stool (pink feet staying cleanly planted on STOOL_TOP)."""
    k = BIPED.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    rest = idle_pose(k, style)
    regal = {
        **REST_ARMS,
        "hips": {"move": (0.0, -0.020, -0.006), "turn": (-2, 4, 0)},
        "thigh_l": {"turn": (-12, 0, 0)},
        "shin_l": {"turn": (20, 0, 0)},
        "foot_l": {"turn": (-8, 0, 0)},
        "thigh_r": {"turn": (-12, 0, 0)},
        "shin_r": {"turn": (20, 0, 0)},
        "foot_r": {"turn": (-8, 0, 0)},
        "spine": {"turn": (-4, -2, 0)},
        "chest": {"turn": (-3, -2, 0)},
        "upper_arm_l": {"turn": (4, 0, 8)},
        "forearm_l": {"turn": (-12, 0, 0)},
        "upper_arm_r": {"turn": (6, 0, -10)},
        "forearm_r": {"turn": (-16, 0, 0)},
    }
    first = {**regal, "head": {"turn": (hx - 3, hy + 4, hz + 3)}, "tail_1": {"turn": (4, 0, 4)}}
    mid = {**regal, "hips": {"move": (0.0, -0.010, -0.003), "turn": (-1, 2, 0)}, "head": {"turn": (hx, hy, hz)}}
    rig.clip("sit_down", {0: rest, 10: mid, 20: first})
    rig.clip("stand_up", {0: first, 8: mid, 18: rest})
    rig.clip(
        "sit",
        {
            0: first,
            30: {**regal, "chest": {"turn": (-1, 3, 0)}, "head": {"turn": (hx + 1, hy + 11, hz + 4)}, "tail_1": {"turn": (6, 0, -4)}},
            60: {**regal, "chest": {"turn": (-4, -4, 0)}, "head": {"turn": (hx - 3, hy - 8, hz - 3)}, "tail_1": {"turn": (2, 0, 5)}},
            96: first,
        },
    )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("pidge-hilton", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_velvet_stool(body)
    add_pigeon_head_shades_and_tiara(body)
    add_plump_pigeon_torso(body)
    add_wings_handbag_with_mini_pigeon_and_feet(body)

    body.finish("pidge-hilton", rig.object)

    style = Style(stride=0.45, knee=0.55, waddle=3.5, head=(3.5, -5.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    _stool_perched_sit_clips(rig, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Pidge Hilton (#363), Online Inbox heiress pigeon.")
    build(args.out, args.previews)
