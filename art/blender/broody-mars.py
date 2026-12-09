"""Broody Mars (#351), Co-op bakery counter broody hen: a plump cinnamon-brown hen wearing a
jaunty tilted charcoal trilby with gold band, a burgundy silk shirt under a cream baker's
apron with Co-op bakery badge and back bow, a chunky 24K gold Cuban-link chain and medallion
draped over her apron, gold-snaffle dancing loafers, plump brown tail feathers, holding a
silver baking tray piled high with warm golden flour-dusted bread rolls. About 1.36 m tall.

    blender -b --factory-startup --python art/blender/broody-mars.py -- \\
        --out frontend/public/models/characters/broody-mars.glb \\
        [--previews docs/screenshots/blender/broody-mars]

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
    "feather": "#80523D",      # plump warm cinnamon-brown hen plumage
    "feather-lt": "#B27F5C",   # soft caramel-brown cheeks, breast fluff & wing highlights
    "feather-dk": "#523226",   # deep chocolate tail plumes & wingtips
    "comb": "#A43A3B",         # crimson hen comb & neat wattle
    "beak": "#D8A24E",         # warm golden beak
    "trilby": "#2A2B35",       # jaunty tilted charcoal-navy Bruno Mars trilby hat
    "gold": "#E0B962",         # STYLE.md Sign gold: chunky 24K chain, medallion, hatband & shoe bits
    "shirt": "#753440",        # smooth burgundy funk shirt beneath apron
    "apron": "#E8E2D4",        # crisp warm-cream baker's apron
    "apron-trim": "#CFC6B4",   # apron pocket & waist-tie bow shade
    "badge-coop": "#477E76",   # Co-op bakery teal badge
    "trousers": "#36333B",     # tailored dark-plum-charcoal trousers
    "loafer": "#3A2420",       # sleek dark-brown dancing loafers
    "sole": "#1E1D24",         # dark loafer sole
    "tray": "#B0B1BC",         # gleaming aluminum bakery sheet tray
    "roll-crust": "#C68646",   # warm golden-brown baked bread rolls
    "roll-flour": "#E6DBC4",   # flour-dusted scored bread-roll tops
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#18181E",       # ink pupils
    "eye-shine": "#FFE3A0",    # warm bakery catchlight
    "eyelids": "#694131",      # smooth confident half-closed eyelids (face.ts material name!)
    "brows": "#3E241C",        # smooth arched showbiz brows
    "mouth": "#2A1C1A",        # beak parting line / smirk (face.ts material name!)
}

HEIGHT = 1.36

BIPED = Biped(
    spine=(
        (0.0, 0.500, -0.008),  # hips (plump broody silhouette!)
        (0.0, 0.665, -0.002),  # spine
        (0.0, 0.835, 0.004),   # chest
        (0.0, 0.965, 0.008),   # neck
        (0.0, 1.045, 0.012),   # head
        (0.0, HEIGHT, 0.000),  # crown (top of tilted trilby!)
    ),
    arm=(
        (0.185, 0.865, 0.005),  # plump shoulder
        (0.245, 0.725, 0.055),  # elbow
        (0.205, 0.695, 0.175),  # wrist (left hand presents tray of bread rolls!)
        (0.165, 0.700, 0.235),  # wingtip
    ),
    leg=(
        (0.088, 0.485, -0.004), # hip
        (0.094, 0.275, 0.015),  # knee
        (0.096, 0.072, -0.008), # ankle
        (0.096, 0.018, 0.122),  # loafer toe
    ),
    back=(0.0, 0.820, -0.165),
    tail=((0.0, 0.520, -0.145), (0.0, 0.585, -0.265)),
    hand=(0.185, 0.698, 0.205),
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


def add_broody_head_and_trilby(body: Body) -> None:
    """Sculpted angular cinnamon-brown hen head with soft caramel cheekbones, expressive half-lidded
    eyes, 3-lobe crimson comb peeking out under a jaunty tilted Bruno Mars trilby with gold band."""
    # Cozy plump feathered hen neck with hackle collar scallops
    neck_rings = [
        _oval_ring(0.935, 0.092, 0.084, 0.008, n=10),
        _oval_ring(0.995, 0.082, 0.078, 0.010, n=10),
        _oval_ring(1.045, 0.092, 0.088, 0.012, n=10),
    ]
    _add_loft(body, neck_rings, "feather", blend((0.94, "chest"), (0.99, "neck"), (1.04, "head"), soft=0.03), smooth=False)

    # Angular sculpted hen head with distinct brow & tapered cheeks
    head_rings = [
        _oval_ring(1.035, 0.092, 0.092, 0.016, n=12),
        _oval_ring(1.095, 0.120, 0.118, 0.018, n=12),
        _oval_ring(1.155, 0.114, 0.114, 0.014, n=12),
        _oval_ring(1.205, 0.096, 0.096, 0.006, n=12),
        _oval_ring(1.238, 0.060, 0.060, 0.000, n=12),
    ]
    _add_loft(body, head_rings, "feather", "head", smooth=False)

    # Sculpted angular caramel cheek puffs & cream throat tuft
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.088, 1.096, 0.070), 0.038, 0.030, 0.034, "feather-lt", "head", segs=7, rings=4, smooth=False)
    _add_ellipsoid(body, (0.0, 1.028, 0.088), 0.044, 0.036, 0.024, "feather-lt", "head", segs=7, rings=4, smooth=False)

    # 3-lobe scalloped crimson hen comb peeking jauntily beneath front-right of her trilby
    for cx_c, cy_c, cz_c, ry_c in ((-0.032, 1.224, 0.056, 0.022), (-0.016, 1.234, 0.080, 0.026), (0.002, 1.226, 0.100, 0.020)):
        _add_ellipsoid(body, (cx_c, cy_c, cz_c), 0.014, ry_c, 0.018, "comb", "head", segs=6, rings=4, smooth=False)

    # === JAUNTY LITTLE TILTED CHARCOAL TRILBY HAT WITH GOLD BAND (reaches HEIGHT = 1.36) ===
    hc = Vector((0.022, 1.242, 0.002))
    roll_h = -0.18
    pitch_h = -0.10
    cr, sr = math.cos(roll_h), math.sin(roll_h)
    cp, sp = math.cos(pitch_h), math.sin(pitch_h)

    def _hat_ring(ly: float, rx: float, rz: float, z_shift: float = 0.0, pinch: float = 0.0) -> list[Point]:
        pts = []
        n = 12
        for i in range(n):
            ang = 2.0 * math.pi * i / n
            lx = rx * math.cos(ang) * (1.0 - pinch * max(0.0, math.sin(ang)))
            lz = z_shift + rz * math.sin(ang)
            y_curv = ly + (0.020 * max(0.0, -math.sin(ang)) if rx > 0.12 else 0.0)
            y1 = y_curv * cp - lz * sp
            z1 = y_curv * sp + lz * cp
            x2 = lx * cr - y1 * sr
            y2 = lx * sr + y1 * cr
            pts.append((hc.x + x2, hc.y + y2, hc.z + z1))
        return pts

    _add_loft(body, [_hat_ring(-0.010, 0.146, 0.164, 0.010), _hat_ring(0.006, 0.142, 0.158, 0.010)], "trilby", "head", smooth=False)
    crown_rings = [
        _hat_ring(0.000, 0.104, 0.118, 0.004, 0.0),
        _hat_ring(0.045, 0.098, 0.112, 0.002, 0.14),
        _hat_ring(0.095, 0.082, 0.096, 0.000, 0.24),
        _hat_ring(0.112, 0.056, 0.074, 0.000, 0.28),
    ]
    _add_loft(body, crown_rings, "trilby", "head", smooth=False)
    _add_loft(body, [_hat_ring(0.005, 0.108, 0.121, 0.004), _hat_ring(0.028, 0.105, 0.118, 0.003)], "gold", "head", smooth=False)
    # Tiny crimson showbiz feather tucked into left hatband
    _add_tube(body, [(0.122, 1.242, 0.038), (0.146, 1.298, 0.008), (0.156, 1.334, -0.024)], [0.007, 0.013, 0.004], "comb", "head", sides=5, smooth=False)

    # === SMOOTH SHOWBIZ EYES, HALF-LIDS (`eyelids`) & GOLDEN BEAK WITH `mouth` ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.052, 1.132, 0.112
        _add_ellipsoid(body, (ex, ey, ez), 0.022, 0.022, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.30, smooth=False)
        _add_ellipsoid(body, (ex, ey + 0.009, ez + 0.005), 0.024, 0.012, 0.014, "eyelids", "head", segs=7, rings=4, tilt_y=-sx * 0.30, smooth=False)
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.002, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=6, rings=4, tilt_y=-sx * 0.30, smooth=False)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.003, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3, smooth=False)
        _add_tube(body, [(sx * 0.026, 1.162, 0.122), (sx * 0.054, 1.168, 0.116), (sx * 0.082, 1.158, 0.098)], [0.005, 0.007, 0.005], "brows", "head", sides=5, smooth=False)

    # Sculpted angular golden hen beak (upper & lower mandibles + dark `mouth` parting line + crimson wattles)
    _add_tube(body, [(0.0, 1.108, 0.116), (0.0, 1.104, 0.168), (0.0, 1.090, 0.204)], [0.030, 0.017, 0.004], "beak", "head", sides=6, smooth=False)
    _add_tube(body, [(0.0, 1.084, 0.114), (0.0, 1.078, 0.156), (0.0, 1.077, 0.180)], [0.020, 0.012, 0.003], "beak", "head", sides=6, smooth=False)
    # Dark beak parting smirk (`mouth`) so face.ts animates expressions cleanly
    _add_tube(
        body,
        [(-0.024, 1.093, 0.130), (-0.012, 1.089, 0.166), (0.0, 1.088, 0.180), (0.012, 1.089, 0.166), (0.024, 1.093, 0.130)],
        [0.004, 0.0045, 0.0045, 0.0045, 0.004],
        "mouth",
        "head",
        sides=4,
        smooth=False,
    )
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.016, 1.056, 0.124), 0.013, 0.020, 0.013, "comb", "head", segs=6, rings=4, smooth=False)


def add_plump_body_apron_and_gold_chain(body: Body) -> None:
    """Plump broody hen torso in a burgundy silk shirt under a tailored open-back baker's apron
    (so her tail never clips it and thighs drape it cleanly when sitting), with Co-op badge,
    back waist bow with tails, and chunky 24K gold Cuban chain + medallion."""
    # Burgundy silk shirt torso with gentle waist cinch & collar
    shirt_levels = [
        (0.560, 0.174, 0.148, -0.006),
        (0.675, 0.172, 0.150, -0.002),  # gentle waist
        (0.830, 0.178, 0.150, 0.004),   # broad chest
        (0.925, 0.142, 0.120, 0.007),
        (0.968, 0.092, 0.086, 0.008),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in shirt_levels], "shirt", TORSO_SKIN, smooth=False)

    # Dark tailored pelvis & rear under the open-back apron
    pelvis_rings = [
        _oval_ring(0.425, 0.154, 0.130, -0.006, n=12),
        _oval_ring(0.515, 0.174, 0.148, -0.006, n=12),
        _oval_ring(0.595, 0.174, 0.148, -0.005, n=12),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN, smooth=False)

    # === OPEN-BACK WRAP BAKER'S APRON (front + sides, open behind for tail, leg-aware skinning for sit!) ===
    def apron_skirt_skin(p: Vector) -> dict[str, float]:
        # Above hip crease -> torso; below hip crease in front -> blends with thighs so sit drapes cleanly!
        if p.y >= 0.55:
            return TORSO_SKIN(p)
        t = min(1.0, max(0.0, (0.55 - p.y) / 0.11))
        front = min(1.0, max(0.0, (p.z + 0.02) / 0.14))
        leg_w = 0.72 * t * front
        hips_w = 1.0 - leg_w
        # Smooth cross-blend near center so walk doesn't twist the apron center seam
        x_t = min(1.0, max(0.0, (p.x + 0.06) / 0.12))
        return {"hips": hips_w, "thigh_l": leg_w * x_t, "thigh_r": leg_w * (1.0 - x_t)}

    bm = body.bm
    # Wrap skirt arc from -128 deg to +128 deg (open in back so hen tail emerges cleanly!)
    skirt_levels = [
        # (y, rx, rz, z_off, half_deg)
        (0.440, 0.196, 0.174, 0.012, 122),
        (0.495, 0.193, 0.171, 0.008, 126),
        (0.585, 0.186, 0.164, 0.004, 130),
        (0.670, 0.178, 0.158, 0.000, 134),
    ]
    n_sk = 12
    sk_out, sk_in = [], []
    for y, srx, srz, zo, hdeg in skirt_levels:
        a0, a1 = math.radians(-hdeg), math.radians(hdeg)
        orow, irow = [], []
        for i in range(n_sk + 1):
            u = i / n_sk
            ang = a0 + u * (a1 - a0)
            sa, ca = math.sin(ang), math.cos(ang)
            orow.append(bm.verts.new(blender((srx * sa, y, zo + srz * ca))))
            irow.append(bm.verts.new(blender(((srx - 0.010) * sa, y, zo + (srz - 0.010) * ca))))
        sk_out.append(orow)
        sk_in.append(irow)

    sk_faces: list[bmesh.types.BMFace] = []
    hem_faces: list[bmesh.types.BMFace] = []
    for r in range(len(skirt_levels) - 1):
        target_list = hem_faces if r == 0 else sk_faces
        for i in range(n_sk):
            target_list.append(bm.faces.new((sk_out[r][i], sk_out[r][i + 1], sk_out[r + 1][i + 1], sk_out[r + 1][i])))
            target_list.append(bm.faces.new((sk_in[r][i + 1], sk_in[r][i], sk_in[r + 1][i], sk_in[r + 1][i + 1])))
    for i in range(n_sk):
        hem_faces.append(bm.faces.new((sk_out[0][i + 1], sk_out[0][i], sk_in[0][i], sk_in[0][i + 1])))
        sk_faces.append(bm.faces.new((sk_out[-1][i], sk_out[-1][i + 1], sk_in[-1][i + 1], sk_in[-1][i])))
    for r in range(len(skirt_levels) - 1):
        sk_faces.append(bm.faces.new((sk_out[r][0], sk_out[r + 1][0], sk_in[r + 1][0], sk_in[r][0])))
        sk_faces.append(bm.faces.new((sk_out[r + 1][-1], sk_out[r][-1], sk_in[r][-1], sk_in[r + 1][-1])))
    _assign_part_and_skin(body, sk_faces, "apron", apron_skirt_skin, smooth=False)
    _assign_part_and_skin(body, hem_faces, "apron-trim", apron_skirt_skin, smooth=False)

    # Front baker's apron bib rising from waist up to chest + apron neck loop
    bib_levels = [
        (0.665, 0.178, 0.158, 0.002, 50),
        (0.775, 0.184, 0.158, 0.005, 42),
        (0.888, 0.164, 0.140, 0.008, 34),
    ]
    n_arc = 8
    o_rows, i_rows = [], []
    for y, brx, brz, z_off, half_deg in bib_levels:
        a0, a1 = math.radians(-half_deg), math.radians(half_deg)
        orow, irow = [], []
        for i in range(n_arc + 1):
            ang = a0 + (i / n_arc) * (a1 - a0)
            sa, ca = math.sin(ang), math.cos(ang)
            orow.append(bm.verts.new(blender((brx * sa, y, z_off + brz * ca))))
            irow.append(bm.verts.new(blender(((brx - 0.010) * sa, y, z_off + (brz - 0.010) * ca))))
        o_rows.append(orow)
        i_rows.append(irow)
    bfaces: list[bmesh.types.BMFace] = []
    for r in range(len(bib_levels) - 1):
        for i in range(n_arc):
            bfaces.append(bm.faces.new((o_rows[r][i], o_rows[r][i + 1], o_rows[r + 1][i + 1], o_rows[r + 1][i])))
            bfaces.append(bm.faces.new((i_rows[r][i + 1], i_rows[r][i], i_rows[r + 1][i], i_rows[r + 1][i + 1])))
    for i in range(n_arc):
        bfaces.append(bm.faces.new((o_rows[-1][i], o_rows[-1][i + 1], i_rows[-1][i + 1], i_rows[-1][i])))
    for r in range(len(bib_levels) - 1):
        bfaces.append(bm.faces.new((o_rows[r][0], o_rows[r + 1][0], i_rows[r + 1][0], i_rows[r][0])))
        bfaces.append(bm.faces.new((o_rows[r + 1][-1], o_rows[r][-1], i_rows[r][-1], i_rows[r + 1][-1])))
    _assign_part_and_skin(body, bfaces, "apron", TORSO_SKIN, smooth=False)

    # Apron neck strap looping neatly behind neck
    strap_pts = [
        (-0.084, 0.880, 0.120),
        (-0.088, 0.960, 0.030),
        (0.000, 0.975, -0.082),
        (0.088, 0.960, 0.030),
        (0.084, 0.880, 0.120),
    ]
    _add_tube(body, strap_pts, [0.010] * len(strap_pts), "apron", blend((0.85, "chest"), (0.96, "neck"), soft=0.03), sides=5, smooth=False)

    # Curved front baker's apron pocket + Co-op teal bakery badge + tidy back waist bow with ribbon tails
    _add_box(body, (0.0, 0.568, 0.172), 0.076, 0.048, 0.010, "apron-trim", apron_skirt_skin)
    _add_box(body, (0.068, 0.838, 0.152), 0.028, 0.015, 0.006, "badge-coop", TORSO_SKIN, yaw=0.35)
    # Waist sash wrapping cleanly all the way around to the back bow ABOVE the tail!
    _add_loft(body, [_oval_ring(0.652, 0.180, 0.158, 0.000, n=12), _oval_ring(0.686, 0.178, 0.156, 0.000, n=12)], "apron-trim", TORSO_SKIN, smooth=False)
    _add_ellipsoid(body, (0.0, 0.668, -0.164), 0.018, 0.018, 0.016, "apron", TORSO_SKIN, segs=6, rings=4, smooth=False)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.042, 0.674, -0.174), 0.036, 0.022, 0.014, "apron", TORSO_SKIN, segs=6, rings=4, tilt_z=sx * 0.25, smooth=False)
        _add_tube(
            body,
            [(sx * 0.014, 0.660, -0.166), (sx * 0.038, 0.618, -0.172), (sx * 0.056, 0.578, -0.170)],
            [0.012, 0.014, 0.010],
            "apron",
            TORSO_SKIN,
            sides=4,
            smooth=False,
        )

    # === CHUNKY 24K GOLD CUBAN-LINK CHAIN + EMBOSSED MEDALLION OVER HER BAKER'S APRON ===
    chain_pts = [
        (-0.095, 0.945, 0.045),
        (-0.098, 0.880, 0.118),
        (-0.068, 0.805, 0.158),
        (0.000, 0.770, 0.170),
        (0.068, 0.805, 0.158),
        (0.098, 0.880, 0.118),
        (0.095, 0.945, 0.045),
    ]
    _add_tube(body, chain_pts, [0.014] * len(chain_pts), "gold", TORSO_SKIN, sides=6, smooth=False)
    _add_ellipsoid(body, (0.0, 0.735, 0.174), 0.036, 0.036, 0.011, "gold", TORSO_SKIN, segs=10, rings=4, smooth=False)
    _add_ellipsoid(body, (0.0, 0.735, 0.181), 0.022, 0.022, 0.006, "beak", TORSO_SKIN, segs=8, rings=3, smooth=False)


def add_arms_and_bread_roll_tray(body: Body) -> None:
    """Smoothly blended rolled burgundy silk shirt sleeves, sculpted feathered hen wing-hands
    with thumb and primary feathers, left wing presenting a gleaming baking tray of rolls."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        sleeve_skin = blend((el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        # Continuous smoothly blended burgundy shirt shoulder & rolled sleeve cuff
        _add_ellipsoid(body, tuple(sh + Vector((-sx * 0.014, 0.004, 0.0))), 0.056, 0.054, 0.052, "shirt", sleeve_skin, segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.55)), tuple(sh.lerp(el, 0.82))], [0.050, 0.046, 0.044], "shirt", sleeve_skin, sides=7, smooth=False)
        # Rolled cuff collar band at elbow
        _add_tube(body, [tuple(sh.lerp(el, 0.76)), tuple(el)], [0.052, 0.050], "shirt", u_arm, sides=7, smooth=False)

        # Tapered cinnamon-brown feathered wing-forearm with covert ridge
        palm = wr.lerp(ft, 0.44)
        arm_dir = (ft - wr).normalized()
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.040, 0.034, 0.028, 0.026], "feather", f_arm, sides=7, smooth=False)
        # Sculpted feathered wing-hand: palm + thumb-pinion + 3 layered primary finger-feathers!
        _add_ellipsoid(body, tuple(palm), 0.030, 0.020, 0.032, "feather-lt", hand_b, segs=7, rings=4, smooth=False)
        # Opposable thumb feather
        t0 = palm + Vector((-sx * 0.018, 0.008, 0.004))
        t1 = palm + Vector((-sx * 0.036, 0.022, 0.028))
        _add_tube(body, [tuple(t0), tuple(t1)], [0.011, 0.006], "feather-lt", hand_b, sides=5, smooth=False)
        # 3 fanned primary wing-fingers
        for fi, (dx_f, dy_f, flen) in enumerate(((-0.016, 0.004, 0.95), (0.0, 0.0, 1.08), (0.016, -0.004, 0.92))):
            f0 = palm + Vector((sx * dx_f, dy_f, 0.012))
            f1 = palm + arm_dir * (0.048 * flen) + Vector((sx * dx_f * 1.2, dy_f - 0.004, 0.016))
            _add_tube(body, [tuple(f0), tuple(f1)], [0.010, 0.005], "feather-dk" if fi == 2 else "feather", hand_b, sides=5, smooth=False)

        # === GLEAMING ALUMINUM BAKING TRAY OF WARM GOLDEN BREAD ROLLS in LEFT hand (`side == "l"`) ===
        if side == "l":
            tc = palm + Vector((0.028, 0.026, 0.038))
            thx, thz = 0.122, 0.092
            _add_box(body, tuple(tc), thx, 0.008, thz, "tray", hand_b, yaw=-0.18)
            for s_lip in (-1, 1):
                _add_box(body, tuple(tc + Vector((0.0, 0.012, s_lip * (thz - 0.006)))), thx, 0.010, 0.006, "tray", hand_b, yaw=-0.18)
                _add_box(body, tuple(tc + Vector((s_lip * (thx - 0.006), 0.012, 0.0))), 0.006, 0.010, thz, "tray", hand_b, yaw=-0.18)

            cyw, syw = math.cos(-0.18), math.sin(-0.18)
            rolls = [
                (-0.070, -0.036), (0.000, -0.036), (0.070, -0.036),
                (-0.070, 0.036),  (0.000, 0.036),  (0.070, 0.036),
            ]
            for dx, dz in rolls:
                rx_r = tc.x + dx * cyw + dz * syw
                rz_r = tc.z - dx * syw + dz * cyw
                ry_r = tc.y + 0.030
                _add_ellipsoid(body, (rx_r, ry_r, rz_r), 0.033, 0.027, 0.033, "roll-crust", hand_b, segs=7, rings=4, smooth=False)
                _add_ellipsoid(body, (rx_r, ry_r + 0.019, rz_r), 0.021, 0.010, 0.015, "roll-flour", hand_b, segs=6, rings=3, smooth=False)


def add_legs_tail_and_loafers(body: Body) -> None:
    """Tailored dark trousers with knee shaping & cuffs, sleek dancing loafers with distinct heel
    block, instep arch, vamp & gold horsebit snaffle, plus fanned brown hen tail."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"
        leg_skin = blend((0.0, foot_b), (ank.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.04)

        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ank, 0.6)), tuple(ank + Vector((0, 0.012, 0)))],
            [0.068, 0.060, 0.054, 0.049, 0.047],
            "trousers",
            leg_skin,
            sides=7,
            smooth=False,
        )

        # Sleek dancing loafers with separate heel block + instep arch cutout + moccasin apron + gold horsebit
        bx = ank.x
        # Heel block flush at y = 0.000
        heel_pts = [
            (bx + s * w, y, z)
            for y in (0.000, 0.022)
            for w, z in ((0.040, -0.050), (0.042, -0.008))
            for s in (-1, 1)
        ]
        body.hull(heel_pts, "sole", foot_b)
        # Fore-sole flush at y = 0.000
        foresole_pts = [
            (bx + s * w, y, z)
            for y in (0.000, 0.016)
            for w, z in ((0.042, 0.014), (0.046, 0.062), (0.034, 0.122), (0.014, 0.140))
            for s in (-1, 1)
        ]
        body.hull(foresole_pts, "sole", foot_b)
        # Raised arch bridge
        body.hull(
            [(bx + s * 0.036, y, z) for y in (0.010, 0.020) for z in (-0.012, 0.018) for s in (-1, 1)],
            "sole",
            foot_b,
        )
        # Sculpted loafer upper
        shoe_pts = [
            (bx - 0.040, 0.020, -0.046), (bx + 0.040, 0.020, -0.046),
            (bx - 0.044, 0.016, 0.060),  (bx + 0.044, 0.016, 0.060),
            (bx - 0.032, 0.016, 0.120),  (bx + 0.032, 0.016, 0.120),
            (bx, 0.018, 0.136),
            (bx - 0.038, 0.068, -0.040), (bx + 0.038, 0.068, -0.040),
            (bx - 0.038, 0.058, 0.052),  (bx + 0.038, 0.058, 0.052),
            (bx - 0.024, 0.040, 0.114),  (bx + 0.024, 0.040, 0.114),
            (bx, 0.034, 0.130),
        ]
        body.hull(shoe_pts, "loafer", foot_b)
        # Gold horsebit snaffle bar + side rings on instep
        _add_box(body, (bx, 0.056, 0.064), 0.026, 0.006, 0.006, "gold", foot_b)
        for rs in (-1, 1):
            _add_ellipsoid(body, (bx + rs * 0.028, 0.054, 0.064), 0.007, 0.007, 0.008, "gold", foot_b, segs=5, rings=3, smooth=False)

    # Plump fanned broody brown hen tail emerging cleanly BELOW the open-back apron bow!
    for tx, ty_u, tz_b, mat_t in (
        (0.000, 0.075, 0.215, "feather-dk"),
        (0.044, 0.062, 0.195, "feather"),
        (-0.044, 0.062, 0.195, "feather"),
        (0.078, 0.038, 0.165, "feather-lt"),
        (-0.078, 0.038, 0.165, "feather-lt"),
    ):
        _add_tube(
            body,
            [(tx * 0.25, 0.525, -0.145), (tx * 0.65, 0.525 + ty_u * 0.65, -0.145 - tz_b * 0.55), (tx, 0.525 + ty_u, -0.145 - tz_b)],
            [0.028, 0.026, 0.008],
            mat_t,
            "tail_1",
            sides=6,
            smooth=False,
        )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("broody-mars", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_broody_head_and_trilby(body)
    add_plump_body_apron_and_gold_chain(body)
    add_arms_and_bread_roll_tray(body)
    add_legs_tail_and_loafers(body)

    body.finish("broody-mars", rig.object)

    style = Style(stride=0.85, knee=0.88, waddle=5.0, head=(3.0, -4.0, 2.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Broody Mars (#351), Co-op bakery counter broody hen.")
    build(args.out, args.previews)
