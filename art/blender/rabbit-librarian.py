"""Bunny Holly (`character/rabbit-librarian`): the Punland Burrow Library's bookish rabbit
librarian, wearing thick black-rimmed Buddy-Holly glasses, a warm oatmeal-brown tweed cardigan
with elbow patches over a cream Oxford shirt and crimson bow tie, olive-slate corduroy trousers,
and dark leather brogues. Tall expressive rabbit ears, fluffy cotton tail, angular indie-dusk
proportions (`docs/design/STYLE.md`). About 1.68 m tall (to ear tips).

    blender -b --factory-startup --python art/blender/rabbit-librarian.py -- \\
        --out frontend/public/models/characters/rabbit-librarian.glb \\
        [--previews docs/screenshots/blender/rabbit-librarian]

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

# STYLE.md indie-dusk palette
COLOURS = {
    "fur": "#B69C84",           # soft warm sandy-taupe rabbit fur
    "fur-light": "#E8DCC8",     # cream muzzle, cheek tufts, inner ears & cotton tail
    "fur-dark": "#7A6250",      # darker rabbit ear tips & nape shading
    "hair": "#46342A",          # neat Buddy-Holly side-parted hair tuft
    "nose": "#C87A78",          # muted dusty-rose bunny nose
    "glasses": "#1A1B22",       # signature thick black Buddy-Holly frames
    "brass": "#C9A86A",         # temple hinges, cardigan buttons & pocket pen clip
    "cardigan": "#6F5A46",      # warm oatmeal-brown tweed cardigan
    "cardigan-trim": "#4A3A2E", # dark shawl collar, button placket, cuffs & elbow patches
    "cardigan-fleck": "#8E7358",# tweed pockets & heather texture strips
    "shirt": "#EDE5D6",         # crisp cream Oxford shirt & cuffs
    "bowtie": "#A83B35",        # classic dark-crimson librarian bow tie
    "trousers": "#3F4A44",      # muted olive-slate corduroy trousers
    "shoes": "#3A2820",         # dark walnut leather brogues
    "sole": "#241D1B",          # dark leather sole & heel
    "eyes": "#F2EDE4",          # sclera (face.ts expression morph target)
    "pupils": "#221D24",        # warm ink pupils
    "eye-shine": "#FFE3A0",     # warm lamplight catchlight
    "brows": "#46342A",         # expressive librarian brows
    "mouth": "#3A2322",         # gentle helpful smile
}

HEIGHT = 1.68

BIPED = Biped(
    spine=(
        (0.0, 0.720, -0.008),   # hips
        (0.0, 0.900, 0.000),    # spine
        (0.0, 1.095, 0.010),    # chest (slight scholarly forward poise)
        (0.0, 1.225, 0.016),    # neck
        (0.0, 1.295, 0.022),    # head
        (0.0, 1.445, 0.016),    # crown
    ),
    arm=(
        (0.155, 1.155, 0.006),  # cardigan shoulder
        (0.205, 0.950, 0.022),  # elbow (with patch!)
        (0.195, 0.765, 0.062),  # wrist
        (0.185, 0.685, 0.080),  # paw tip
    ),
    leg=(
        (0.074, 0.705, -0.004), # hip
        (0.078, 0.380, 0.018),  # knee
        (0.080, 0.095, -0.010), # ankle
        (0.080, 0.020, 0.130),  # brogue toe
    ),
    back=(0.0, 1.080, -0.128),
    ears=((0.044, 1.415, -0.004), (0.068, HEIGHT, -0.024)),
    tail=((0.0, 0.725, -0.095), (0.0, 0.755, -0.175)),
    hand=(0.190, 0.725, 0.070),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.060)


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
    faces = [f for f in faces if f.is_valid]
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
    vr = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    n = len(vr[0])
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(vr[:-1], vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
    if cap_bottom and len(vr[0]) >= 3:
        try:
            faces.append(bm.faces.new(list(reversed(vr[0]))))
        except ValueError:
            pass
    if cap_top and len(vr[-1]) >= 3:
        try:
            faces.append(bm.faces.new(list(vr[-1])))
        except ValueError:
            pass
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _oval_ring(y: float, rx: float, rz: float, z_off: float = 0.0, n: int = 12, x_off: float = 0.0) -> list[Point]:
    return [
        (x_off + rx * math.cos(2 * math.pi * k / n), y, z_off + rz * math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]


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
    cx, cy, cz = centre
    cxs, sxs = math.cos(tilt_x), math.sin(tilt_x)
    cys, sys_ = math.cos(tilt_y), math.sin(tilt_y)
    czs, szs = math.cos(tilt_z), math.sin(tilt_z)

    def _xf(lx: float, ly: float, lz: float) -> Point:
        y1 = ly * cxs - lz * sxs
        z1 = ly * sxs + lz * cxs
        x2 = lx * czs - y1 * szs
        y2 = lx * szs + y1 * czs
        x3 = x2 * cys + z1 * sys_
        z3 = -x2 * sys_ + z1 * cys
        return (cx + x3, cy + y2, cz + z3)

    bm = body.bm
    bot = bm.verts.new(blender(_xf(0.0, -ry, 0.0)))
    top = bm.verts.new(blender(_xf(0.0, ry, 0.0)))
    lat = []
    for ir in range(1, rings):
        phi = -0.5 * math.pi + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        lat.append([
            bm.verts.new(blender(_xf(rx * cp * math.cos(2 * math.pi * k / segs), ry * sp, rz * cp * math.sin(2 * math.pi * k / segs))))
            for k in range(segs)
        ])
    faces: list[bmesh.types.BMFace] = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bot, lat[0][j], lat[0][i])))
    for r0, r1 in zip(lat[:-1], lat[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat[-1][i], lat[-1][j], top)))
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_tube(
    body: Body,
    points: Sequence[Point],
    radii: Sequence[float],
    part: str,
    skin: Skin | None,
    sides: int = 8,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    vecs = [Vector(p) for p in points]
    rings: list[list[Point]] = []
    prev_n: Vector | None = None
    for idx, (pt, rad) in enumerate(zip(vecs, radii)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[idx + 1] - vecs[idx - 1]).normalized()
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
        rings.append([
            tuple(pt + (nrm * math.cos(2 * math.pi * k / sides) + binrm * math.sin(2 * math.pi * k / sides)) * rad)
            for k in range(sides)
        ])
    return _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=smooth)


def _add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    skin: Skin | None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    vs = [
        bm.verts.new(blender((x, y, z)))
        for x, y, z in (
            (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
            (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1),
        )
    ]
    faces = [
        bm.faces.new((vs[0], vs[3], vs[2], vs[1])),
        bm.faces.new((vs[4], vs[5], vs[6], vs[7])),
        bm.faces.new((vs[0], vs[1], vs[5], vs[4])),
        bm.faces.new((vs[2], vs[3], vs[7], vs[6])),
        bm.faces.new((vs[0], vs[4], vs[7], vs[3])),
        bm.faces.new((vs[1], vs[2], vs[6], vs[5])),
    ]
    return _assign_part_and_skin(body, faces, part, skin, smooth=False)


def build_torso(body: Body) -> None:
    """Warm oatmeal-brown tweed cardigan over cream Oxford shirt & crimson bow tie, corduroy hips."""
    # Cream Oxford shirt core underneath V-neck cardigan
    shirt_rings = [
        _oval_ring(0.800, 0.104, 0.080, 0.004, n=12),
        _oval_ring(0.950, 0.108, 0.084, 0.008, n=12),
        _oval_ring(1.095, 0.122, 0.092, 0.012, n=12),
        _oval_ring(1.185, 0.105, 0.078, 0.015, n=12),
        _oval_ring(1.235, 0.062, 0.056, 0.016, n=12),
    ]
    _add_loft(body, shirt_rings, "shirt", TORSO_SKIN)

    # Crisp shirt collar & classic crimson Buddy-Holly / librarian bow tie!
    neck_skin = blend((1.14, "chest"), (1.23, "neck"), soft=0.03)
    for sx in (1, -1):
        _add_tube(body, [(sx * 0.018, 1.215, 0.068), (sx * 0.056, 1.198, 0.080), (sx * 0.068, 1.175, 0.072)], [0.011, 0.012, 0.007], "shirt", neck_skin, sides=6)
        # Prominent crimson bow tie wings clearly proud of shirt front
        _add_ellipsoid(body, (sx * 0.028, 1.186, 0.095), 0.026, 0.018, 0.011, "bowtie", neck_skin, segs=8, rings=5, tilt_z=sx * 0.14)
    _add_ellipsoid(body, (0.0, 1.186, 0.100), 0.012, 0.013, 0.011, "bowtie", neck_skin, segs=6, rings=4)

    # Warm tweed cardigan wrapping chest & waist with open V-neck front
    bm = body.bm
    card_levels = [
        (0.655, 0.132, 0.104, -0.002, 5),   # ribbed cardigan bottom hem (buttoned shut)
        (0.750, 0.130, 0.102, 0.002, 5),    # hip pocket zone (buttoned shut)
        (0.895, 0.124, 0.098, 0.006, 6),    # cozy waist (buttoned shut)
        (1.035, 0.136, 0.104, 0.010, 15),   # chest V-opening begins
        (1.145, 0.150, 0.102, 0.010, 26),   # broad cozy shoulders
        (1.205, 0.122, 0.084, 0.010, 34),   # shawl collar base
    ]
    n_arc = 14
    o_rows, i_rows = [], []
    thk = 0.010
    for y, crx, crz, z_off, gap_deg in card_levels:
        a0 = math.radians(gap_deg)
        a1 = math.radians(360.0 - gap_deg)
        o_r, i_r = [], []
        for k in range(n_arc + 1):
            a = a0 + (k / n_arc) * (a1 - a0)
            sa, ca = math.sin(a), math.cos(a)
            o_r.append(bm.verts.new(blender((crx * sa, y, z_off + crz * ca))))
            i_r.append(bm.verts.new(blender(((crx - thk) * sa, y, z_off + (crz - thk) * ca))))
        o_rows.append(o_r)
        i_rows.append(i_r)
    cfaces: list[bmesh.types.BMFace] = []
    for r in range(len(card_levels) - 1):
        for k in range(n_arc):
            cfaces.append(bm.faces.new((o_rows[r][k], o_rows[r][k + 1], o_rows[r + 1][k + 1], o_rows[r + 1][k])))
            cfaces.append(bm.faces.new((i_rows[r][k + 1], i_rows[r][k], i_rows[r + 1][k], i_rows[r + 1][k + 1])))
    for k in range(n_arc):
        cfaces.append(bm.faces.new((o_rows[0][k + 1], o_rows[0][k], i_rows[0][k], i_rows[0][k + 1])))
        cfaces.append(bm.faces.new((o_rows[-1][k], o_rows[-1][k + 1], i_rows[-1][k + 1], i_rows[-1][k])))
    for r in range(len(card_levels) - 1):
        cfaces.append(bm.faces.new((o_rows[r][0], o_rows[r + 1][0], i_rows[r + 1][0], i_rows[r][0])))
        cfaces.append(bm.faces.new((o_rows[r + 1][-1], o_rows[r][-1], i_rows[r][-1], i_rows[r + 1][-1])))
    _assign_part_and_skin(body, cfaces, "cardigan", TORSO_SKIN, smooth=True)

    # Dark knitted shawl collar & front button placket trim + 4 brass/horn cardigan buttons
    for sx in (1, -1):
        placket = [
            (sx * 0.022, 0.665, 0.104),
            (sx * 0.024, 0.895, 0.106),
            (sx * 0.044, 1.045, 0.108),
            (sx * 0.072, 1.155, 0.098),
            (sx * 0.068, 1.212, 0.056),
            (sx * 0.036, 1.225, -0.028),
        ]
        _add_tube(body, placket, [0.014, 0.014, 0.016, 0.019, 0.019, 0.016], "cardigan-trim", TORSO_SKIN, sides=6)
        # Patch hip pocket with heather flap on each side
        _add_box(body, (sx * 0.055, 0.705, 0.082), (sx * 0.115, 0.805, 0.104), "cardigan-fleck", TORSO_SKIN)
        _add_box(body, (sx * 0.053, 0.790, 0.084), (sx * 0.117, 0.810, 0.108), "cardigan-trim", TORSO_SKIN)

    # Ribbed lower cardigan hem band
    hem_rings = [
        _oval_ring(0.642, 0.133, 0.105, -0.002, n=12),
        _oval_ring(0.672, 0.133, 0.105, -0.002, n=12),
    ]
    _add_loft(body, hem_rings, "cardigan-trim", TORSO_SKIN)

    # 4 warm horn/brass buttons down the cardigan front + tiny brass pen clipped in left breast pocket!
    for by in (0.720, 0.805, 0.890, 0.975):
        _add_ellipsoid(body, (0.018, by, 0.112), 0.0085, 0.0085, 0.006, "brass", TORSO_SKIN, segs=6, rings=4)
    _add_box(body, (0.056, 1.045, 0.095), (0.106, 1.062, 0.108), "cardigan-trim", TORSO_SKIN)
    _add_tube(body, [(0.082, 1.055, 0.106), (0.088, 1.110, 0.108)], [0.005, 0.004], "brass", TORSO_SKIN, sides=5)

    # Olive-slate corduroy trousers pelvis under cardigan
    pelvis_rings = [
        _oval_ring(0.640, 0.118, 0.090, -0.004, n=12),
        _oval_ring(0.720, 0.120, 0.092, -0.002, n=12),
        _oval_ring(0.795, 0.112, 0.084, 0.000, n=12),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN)

    # Fluffy cream cotton bunny tail poking cleanly behind cardigan hem!
    tail_skin = "tail_1"
    _add_ellipsoid(body, (0.0, 0.742, -0.136), 0.056, 0.054, 0.058, "fur-light", tail_skin, segs=9, rings=6)
    _add_ellipsoid(body, (0.0, 0.768, -0.158), 0.036, 0.034, 0.036, "fur-light", tail_skin, segs=7, rings=5)


def build_head(body: Body) -> None:
    """Angular rabbit head, cream muzzle & cheeks, tall expressive rabbit ears, Buddy-Holly
    side-parted hair tuft, open thick black-rimmed glasses, and face.ts expression eyes/brows/mouth."""
    neck_skin = blend((1.19, "chest"), (1.25, "neck"), (1.30, "head"), soft=0.03)
    _add_loft(
        body,
        [
            _oval_ring(1.205, 0.054, 0.050, 0.014, n=10),
            _oval_ring(1.285, 0.052, 0.048, 0.018, n=10),
        ],
        "fur",
        neck_skin,
    )

    # Sculpted angular rabbit cranium & snout (slightly tapered jaw, lively cheeks)
    _add_ellipsoid(body, (0.0, 1.352, 0.022), 0.088, 0.096, 0.094, "fur", "head", segs=10, rings=6)
    # Fluffy cream cheek tufts & angular bunny muzzle
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.064, 1.315, 0.064), 0.044, 0.034, 0.044, "fur-light", "head", segs=8, rings=5, tilt_y=sx * 0.25)
    _add_ellipsoid(body, (0.0, 1.312, 0.106), 0.048, 0.034, 0.042, "fur-light", "head", segs=8, rings=5)
    # Chin & dusty-rose bunny nose + cute bucktooth hint
    _add_ellipsoid(body, (0.0, 1.278, 0.088), 0.032, 0.020, 0.030, "fur-light", "head", segs=7, rings=4)
    _add_ellipsoid(body, (0.0, 1.322, 0.144), 0.017, 0.013, 0.013, "nose", "head", segs=7, rings=4)

    # Neat Buddy-Holly dark-brown side-parted hair wave between the tall ears
    _add_ellipsoid(body, (0.014, 1.438, 0.044), 0.058, 0.028, 0.056, "hair", "head", segs=8, rings=5, tilt_z=-0.18, tilt_x=0.15)
    _add_ellipsoid(body, (-0.036, 1.432, 0.036), 0.034, 0.022, 0.042, "hair", "head", segs=7, rings=4, tilt_z=0.22)

    # Tall expressive rabbit ears skinned to ear_l / ear_r (slightly swept back & outward, dark tips!)
    for side, sx in SIDES.items():
        ebone = f"ear_{side}"
        base = Vector(mirror(BIPED.ears[0], sx))
        tip = Vector(mirror(BIPED.ears[1], sx))
        ear_rings = []
        # Tapered flattened ear blade profile
        ear_specs = [
            (0.00, 0.026, 0.018),
            (0.25, 0.034, 0.017),
            (0.58, 0.036, 0.015),
            (0.84, 0.026, 0.012),
            (1.00, 0.010, 0.007),
        ]
        for t, rw, rd in ear_specs:
            p = base.lerp(tip, t)
            # Gentle graceful outward flare & slight cup facing forward
            p.x += sx * 0.012 * math.sin(math.pi * t)
            p.z += 0.010 * math.sin(math.pi * t)
            ear_rings.append([
                (p.x + rw * math.cos(2 * math.pi * k / 8), p.y, p.z + rd * math.sin(2 * math.pi * k / 8))
                for k in range(8)
            ])
        _add_loft(body, ear_rings, "fur", ebone)
        # Cream inner ear hollow strip on front (+Z) face of each ear
        inner_mid = base.lerp(tip, 0.48) + Vector((sx * 0.010, 0.0, 0.016))
        _add_ellipsoid(body, tuple(inner_mid), 0.018, 0.095, 0.008, "fur-light", ebone, segs=7, rings=5, tilt_z=-sx * 0.09, tilt_x=-0.08)
        # Dark ear tip accent
        _add_ellipsoid(body, tuple(base.lerp(tip, 0.94)), 0.016, 0.024, 0.010, "fur-dark", ebone, segs=7, rings=4, tilt_z=-sx * 0.09)

    # Expressive face parts (`eyes`, `pupils`, `eye-shine`, `brows`, `mouth`) clearly visible THROUGH
    # the open thick black Buddy-Holly frames!
    ey, ez = 1.358, 0.106
    for sx in (1, -1):
        ex = sx * 0.042
        _add_ellipsoid(body, (ex, ey, ez), 0.018, 0.020, 0.011, "eyes", "head", segs=8, rings=5)
        _add_ellipsoid(body, (ex, ey - 0.001, ez + 0.009), 0.009, 0.011, 0.006, "pupils", "head", segs=7, rings=4)
        _add_ellipsoid(body, (ex - 0.004, ey + 0.005, ez + 0.013), 0.0038, 0.0038, 0.003, "eye-shine", "head", segs=6, rings=3)
        # Scholarly arched eyebrows peeking just above the thick Buddy-Holly brow-line
        _add_tube(
            body,
            [(sx * 0.020, ey + 0.036, ez + 0.004), (sx * 0.044, ey + 0.041, ez + 0.002), (sx * 0.066, ey + 0.034, ez - 0.008)],
            [0.005, 0.006, 0.0045],
            "brows",
            "head",
            sides=5,
        )
    # Gentle warm librarian smile
    _add_tube(
        body,
        [(-0.022, 1.298, 0.130), (0.0, 1.292, 0.138), (0.022, 1.298, 0.130)],
        [0.004, 0.0045, 0.004],
        "mouth",
        "head",
        sides=5,
    )

    # SIGNATURE THICK BLACK-RIMMED BUDDY-HOLLY GLASSES!
    # Open rectangular-rounded horn rims sitting cleanly in front of the eyes so eyes read clearly!
    gz0, gz1 = ez + 0.014, ez + 0.026
    for sx in (1, -1):
        gx_in = sx * 0.014
        gx_out = sx * 0.074
        x0, x1 = min(gx_in, gx_out), max(gx_in, gx_out)
        # Heavy top Buddy-Holly brow bar (extra chunky!)
        _add_box(body, (x0 - 0.004, ey + 0.018, gz0), (x1 + 0.005, ey + 0.030, gz1), "glasses", "head")
        # Lower frame bar
        _add_box(body, (x0 - 0.003, ey - 0.028, gz0), (x1 + 0.003, ey - 0.018, gz1), "glasses", "head")
        # Inner & outer vertical frame bars
        _add_box(body, (x0 - 0.004, ey - 0.026, gz0), (x0 + 0.006, ey + 0.026, gz1), "glasses", "head")
        _add_box(body, (x1 - 0.006, ey - 0.026, gz0), (x1 + 0.005, ey + 0.026, gz1), "glasses", "head")
        # Classic Buddy-Holly brass temple corner rivet dot!
        _add_box(body, (sx * 0.072, ey + 0.020, gz1 - 0.001), (sx * 0.079, ey + 0.026, gz1 + 0.003), "brass", "head")
        # Swept black temple arms hugging back along the sides of the rabbit's head
        _add_tube(
            body,
            [
                (sx * 0.076, ey + 0.022, gz0 + 0.004),
                (sx * 0.092, ey + 0.022, 0.068),
                (sx * 0.090, ey + 0.016, 0.008),
                (sx * 0.078, ey + 0.004, -0.024),
            ],
            [0.0065, 0.006, 0.0055, 0.005],
            "glasses",
            "head",
            sides=6,
        )
    # Chunky keyhole nose bridge joining the two Buddy-Holly rims
    _add_box(body, (-0.016, ey + 0.008, gz0), (0.016, ey + 0.020, gz1), "glasses", "head")


def build_limbs(body: Body) -> None:
    """Warm tweed cardigan sleeves with dark elbow patches & ribbed cuffs, olive corduroy trousers,
    and dark leather brogues standing cleanly on y = 0."""
    for side, sx in SIDES.items():
        sh, el, wr, ft = [Vector(mirror(p, sx)) for p in BIPED.arm]
        hip, kn, an, toe = [Vector(mirror(p, sx)) for p in BIPED.leg]

        u_arm, f_arm, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # Cozy cardigan shoulder & upper sleeve
        _add_ellipsoid(body, tuple(sh), 0.048, 0.048, 0.048, "cardigan", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        arm_skin = blend((wr.y, f_arm), (el.y, u_arm), soft=0.05, axis=1)
        cuff_top = el.lerp(wr, 0.84)
        _add_tube(body, [tuple(sh), tuple(el), tuple(cuff_top)], [0.046, 0.040, 0.036], "cardigan", arm_skin, sides=8)
        # Signature librarian suede/leather elbow patch on back of each elbow!
        _add_ellipsoid(body, tuple(el + Vector((sx * 0.014, 0.0, -0.034))), 0.024, 0.034, 0.014, "cardigan-trim", arm_skin, segs=7, rings=4)
        # Dark ribbed cardigan cuff + cream shirt cuff peek
        _add_tube(body, [tuple(cuff_top), tuple(wr)], [0.037, 0.033], "cardigan-trim", f_arm, sides=8)
        # Rabbit paw hand
        palm = wr.lerp(ft, 0.48)
        _add_tube(body, [tuple(wr), tuple(palm)], [0.023, 0.025], "fur", hand_b, sides=7)
        _add_ellipsoid(body, tuple(palm), 0.026, 0.034, 0.020, "fur", hand_b, segs=8, rings=5)
        _add_tube(body, [tuple(palm), tuple(ft)], [0.020, 0.012], "fur-light", hand_b, sides=6)

        # Olive-slate corduroy trousers legs
        leg_skin = blend((an.y, shin_b), (kn.y, thigh_b), soft=0.05, axis=1)
        _add_tube(body, [tuple(hip), tuple(kn), tuple(an)], [0.068, 0.056, 0.046], "trousers", leg_skin, sides=8)
        # Turned-up trouser cuff right above brogue
        _add_tube(body, [tuple(an + Vector((0, 0.036, 0))), tuple(an + Vector((0, 0.006, 0)))], [0.050, 0.050], "trousers", shin_b, sides=8)

        # Dark leather librarian brogue resting squarely on y = 0.0
        bx, bz = an.x, an.z
        _add_box(body, (bx - 0.048, 0.0, bz - 0.055), (bx + 0.048, 0.024, bz + 0.145), "sole", foot_b)
        _add_box(body, (bx - 0.044, 0.024, bz - 0.050), (bx + 0.044, 0.095, bz + 0.125), "shoes", foot_b)
        _add_ellipsoid(body, (bx, 0.048, bz + 0.120), 0.042, 0.032, 0.042, "shoes", foot_b, segs=8, rings=5)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("rabbit-librarian", BIPED)
    body = Body(materials)
    build_torso(body)
    build_head(body)
    build_limbs(body)
    body.finish("rabbit-librarian-body", rig.object)
    anchors(rig, BIPED)
    # Scholarly, poised rabbit librarian style — gentle stride, attentive head tilt
    style = Style(stride=0.88, knee=0.92, waddle=1.8, head=(-3.0, 2.0, 0.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="opening",
            clips=("idle", "talk", "walk", "sit"),
        )


if __name__ == "__main__":
    main()
