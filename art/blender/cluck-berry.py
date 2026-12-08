"""Cluck Berry (#348), Co-op checkout cockerel: a charismatic rust-red and burnished-gold
cockerel with a tall crimson comb slicked into a 1950s pompadour, golden neck hackles,
a teal Co-op tabard with cream side-ties and badge over a crisp shirt and bow tie, dark
pleated trousers, two-tone 50s brogues, sweeping dark-teal cockerel sickle tail feathers,
cradling a chunky retail pricing gun across his front like an electric guitar. About 1.64 m tall.

    blender -b --factory-startup --python art/blender/cluck-berry.py -- \\
        --out frontend/public/models/characters/cluck-berry.glb \\
        [--previews docs/screenshots/blender/cluck-berry]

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
    "feather-red": "#A34136",  # rich rust-red cockerel plumage
    "feather-gold": "#CFA04E", # gleaming burnished-gold cockerel hackles & wing accents
    "comb": "#B83D3A",         # tall crimson comb slicked into a pompadour + wattles
    "tail-teal": "#2B4C48",    # deep dark-teal iridescent cockerel sickle tail plumes
    "tail-hi": "#416C65",      # lighter teal tail highlight plumes
    "beak": "#D8A650",         # golden cockerel beak
    "tabard": "#457D75",       # STYLE.md Spray teal family: Co-op staff tabard
    "tabard-trim": "#D9CDB4",  # cream Co-op tabard edging, side-ties & name badge
    "shirt": "#ECE7DC",        # crisp cream 50s button-up shirt & brogue saddles
    "bowtie": "#25262E",       # sleek black showman bow tie & shoe tips
    "trousers": "#363844",     # charcoal-slate 50s pleated trousers
    "gun-body": "#B34B42",     # chunky retro coral-red Co-op pricing gun body
    "gun-metal": "#9E9EA8",    # silver trigger, feeder mechanism & buckle
    "sticker-roll": "#E5D28A", # yellow price-sticker label roll & tag tongue
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#18181E",       # ink pupils
    "eye-shine": "#FFE3A0",    # 50s stage catchlight
    "eyelids": "#86322A",      # rust-red cockerel upper eyelids (face.ts)
    "brows": "#4A1E1C",        # expressive showman brows
    "mouth": "#2A1C1A",        # grinning beak parting line (face.ts)
}

HEIGHT = 1.64

BIPED = Biped(
    spine=(
        (0.0, 0.710, -0.006),  # hips
        (0.0, 0.885, 0.000),   # spine
        (0.0, 1.065, 0.006),   # chest
        (0.0, 1.210, 0.012),   # neck
        (0.0, 1.290, 0.016),   # head
        (0.0, HEIGHT, 0.010),  # crown (top of slicked pompadour comb)
    ),
    arm=(
        (0.165, 1.115, 0.005),  # shoulder
        (0.240, 0.945, 0.068),  # elbow bent outward strumming!
        (0.165, 0.875, 0.195),  # wrist forward cradling pricing-gun guitar
        (0.095, 0.885, 0.245),  # fingertip
    ),
    leg=(
        (0.080, 0.695, -0.004), # hip
        (0.086, 0.385, 0.018),  # knee (ready for the duck-walk!)
        (0.088, 0.085, -0.010), # ankle
        (0.088, 0.020, 0.132),  # two-tone brogue toe
    ),
    back=(0.0, 1.040, -0.130),
    tail=((0.0, 0.720, -0.115), (0.0, 0.820, -0.250), (0.0, 0.785, -0.365)),
    hand=(0.130, 0.880, 0.220),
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


def add_cockerel_head_and_pompadour(body: Body) -> None:
    """Angular faceted red-and-gold cockerel head with layered golden neck hackles, tall crimson
    pompadour comb, grinning golden beak with `mouth`, `eyelids`, and twin wattles."""
    neck_rings = [
        _oval_ring(1.160, 0.072, 0.066, 0.008, n=10),
        _oval_ring(1.225, 0.062, 0.058, 0.012, n=10),
        _oval_ring(1.285, 0.064, 0.062, 0.016, n=10),
    ]
    _add_loft(body, neck_rings, "feather-gold", blend((1.16, "chest"), (1.22, "neck"), (1.28, "head"), soft=0.03), smooth=False)

    # Lush golden scalloped hackle collar feathers fanning around neck base
    for deg in (-160, -125, -90, -55, 55, 90, 125, 160, 180):
        ang = math.radians(deg)
        _add_tube(
            body,
            [(0.062 * math.sin(ang), 1.248, 0.012 + 0.058 * math.cos(ang)),
             (0.092 * math.sin(ang), 1.174, 0.010 + 0.086 * math.cos(ang))],
            [0.020, 0.005],
            "feather-gold",
            blend((1.16, "chest"), (1.23, "neck"), soft=0.03),
            sides=5,
            smooth=False,
        )

    # Angular sculpted rust-red cockerel head with brow & cheek planes
    head_rings = [
        _oval_ring(1.285, 0.068, 0.072, 0.020, n=10),
        _oval_ring(1.335, 0.092, 0.096, 0.020, n=10),
        _oval_ring(1.390, 0.090, 0.096, 0.016, n=10),
        _oval_ring(1.445, 0.076, 0.082, 0.010, n=10),
        _oval_ring(1.478, 0.046, 0.052, 0.004, n=10),
    ]
    _add_loft(body, head_rings, "feather-red", "head", smooth=False)

    # === TALL CRIMSON COMB SLICKED INTO A 1950s ROCK-AND-ROLL POMPADOUR (reaches HEIGHT = 1.64) ===
    pomp_pts = [
        (0.0, 1.460, -0.080),
        (0.0, 1.528, -0.042),
        (0.0, 1.588, 0.018),
        (0.0, 1.616, 0.088),
        (0.0, 1.572, 0.136),
        (0.0, 1.515, 0.126),
    ]
    _add_tube(body, pomp_pts, [0.024, 0.038, 0.048, 0.050, 0.036, 0.015], "comb", "head", sides=7, smooth=False)
    for cz, cy, ry_n in ((0.082, 1.622, 0.020), (0.035, 1.618, 0.022), (-0.012, 1.585, 0.020), (-0.052, 1.535, 0.018)):
        _add_ellipsoid(body, (0.0, cy, cz), 0.016, ry_n, 0.024, "comb", "head", segs=6, rings=4, smooth=False)
    # Slicked-back golden rock'n'roll ducktail side feather wings
    for sx in (1, -1):
        _add_tube(
            body,
            [(sx * 0.078, 1.430, 0.055), (sx * 0.098, 1.448, 0.000), (sx * 0.084, 1.425, -0.068), (sx * 0.025, 1.410, -0.104)],
            [0.018, 0.026, 0.024, 0.014],
            "feather-gold",
            "head",
            sides=5,
            smooth=False,
        )

    # === GRINNING GOLDEN COCKEREL BEAK + DARK `mouth` PARTING SEAM + TWIN WATTLES ===
    _add_tube(body, [(0.0, 1.360, 0.098), (0.0, 1.354, 0.156), (0.0, 1.340, 0.198)], [0.029, 0.017, 0.004], "beak", "head", sides=6, smooth=False)
    _add_tube(body, [(0.0, 1.334, 0.095), (0.0, 1.324, 0.145), (0.0, 1.320, 0.174)], [0.020, 0.012, 0.003], "beak", "head", sides=6, smooth=False)
    _add_tube(
        body,
        [(-0.024, 1.344, 0.112), (-0.012, 1.337, 0.150), (0.0, 1.336, 0.168), (0.012, 1.337, 0.150), (0.024, 1.344, 0.112)],
        [0.004, 0.0045, 0.0045, 0.0045, 0.004],
        "mouth",
        "head",
        sides=4,
        smooth=False,
    )
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.018, 1.298, 0.108), 0.014, 0.028, 0.014, "comb", "head", segs=6, rings=4, tilt_z=-sx * 0.12, smooth=False)

    # === CHARISMATIC SHOWMAN EYES (full face.ts set including `eyelids`) ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.048, 1.384, 0.094
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.022, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.35, smooth=False)
        _add_ellipsoid(body, (ex, ey + 0.011, ez + 0.004), 0.022, 0.010, 0.014, "eyelids", "head", segs=7, rings=4, tilt_y=-sx * 0.35, smooth=False)
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.001, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=6, rings=4, tilt_y=-sx * 0.35, smooth=False)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.006, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3, smooth=False)
        brow_pts = [
            (sx * 0.024, 1.409, 0.102),
            (sx * 0.050, 1.418, 0.096),
            (sx * 0.076, 1.409, 0.078),
        ]
        _add_tube(body, brow_pts, [0.005, 0.0068, 0.0045], "brows", "head", sides=5, smooth=False)


def add_tabard_and_bowtie(body: Body) -> None:
    """Crisp cream shirt + sleek black 50s bow tie under a tailored teal Co-op staff tabard
    with clean waist taper and high back hem so his sickle tail feathers NEVER clip it!"""
    shirt_rings = [
        _oval_ring(0.740, 0.118, 0.092, 0.000, n=12),
        _oval_ring(0.900, 0.122, 0.096, 0.004, n=12),
        _oval_ring(1.060, 0.144, 0.108, 0.006, n=12),
        _oval_ring(1.145, 0.116, 0.090, 0.008, n=12),
        _oval_ring(1.180, 0.076, 0.068, 0.010, n=12),
    ]
    _add_loft(body, shirt_rings, "shirt", TORSO_SKIN, smooth=False)

    # Folded shirt collar + classic showman BLACK BOW TIE
    for sx in (1, -1):
        _add_tube(body, [(sx * 0.022, 1.178, 0.068), (sx * 0.064, 1.158, 0.078)], [0.012, 0.010], "shirt", blend((1.12, "chest"), (1.18, "neck"), soft=0.025), sides=5, smooth=False)
        _add_box(body, (sx * 0.032, 1.158, 0.088), 0.028, 0.016, 0.009, "bowtie", TORSO_SKIN, yaw=sx * 0.25, roll=-sx * 0.15)
    _add_ellipsoid(body, (0.0, 1.158, 0.092), 0.012, 0.013, 0.010, "bowtie", TORSO_SKIN, segs=6, rings=4, smooth=False)

    # Dark 50s trouser pelvis with sleek belt
    pelvis_rings = [
        _oval_ring(0.620, 0.124, 0.098, -0.006, n=12),
        _oval_ring(0.715, 0.132, 0.104, -0.003, n=12),
        _oval_ring(0.805, 0.122, 0.094, 0.000, n=12),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN, smooth=False)

    # === TAILORED TEAL CO-OP TABARD (cinched waist, back hem arched cleanly ABOVE his sickle tail!) ===
    def _tabard_ring(y: float, rx: float, rz: float, zo: float, back_lift: float = 0.0) -> list[Point]:
        n = 14
        pts = []
        for i in range(n):
            ang = 2.0 * math.pi * i / n
            ca, sa = math.cos(ang), math.sin(ang)
            # Lift back hem smoothly above the tail feathers (sa < 0 is -Z back!)
            dy_lift = back_lift * (max(0.0, -sa) ** 1.4)
            pts.append((rx * ca, y + dy_lift, zo + rz * sa))
        return pts

    tab_rings = [
        _tabard_ring(0.680, 0.138, 0.114, 0.000, back_lift=0.095),  # arches neatly OVER tail root at y=0.72!
        _tabard_ring(0.790, 0.132, 0.108, 0.002, back_lift=0.032),  # tailored 50s waist cinch
        _tabard_ring(0.920, 0.142, 0.114, 0.005, back_lift=0.008),
        _tabard_ring(1.045, 0.152, 0.118, 0.007, back_lift=0.000),  # broad rock'n'roll chest
        _tabard_ring(1.132, 0.112, 0.098, 0.007, back_lift=0.000),
    ]
    _add_loft(body, tab_rings, "tabard", TORSO_SKIN, smooth=False)

    # Cream tabard bottom hem trim following the arched hem cleanly
    _add_loft(
        body,
        [
            _tabard_ring(0.674, 0.141, 0.117, 0.000, back_lift=0.095),
            _tabard_ring(0.692, 0.140, 0.116, 0.000, back_lift=0.095),
        ],
        "tabard-trim",
        TORSO_SKIN,
        smooth=False,
    )
    for sx in (1, -1):
        _add_tube(body, [(0.0, 1.078, 0.120), (sx * 0.068, 1.135, 0.098)], [0.009, 0.009], "tabard-trim", TORSO_SKIN, sides=5, smooth=False)
        _add_box(body, (sx * 0.064, 0.768, 0.116), 0.036, 0.040, 0.010, "tabard-trim", TORSO_SKIN, yaw=sx * 0.25)
        # Side tabard tie knot + little ribbon ends
        _add_ellipsoid(body, (sx * 0.138, 0.835, 0.005), 0.012, 0.014, 0.018, "tabard-trim", TORSO_SKIN, segs=5, rings=4, smooth=False)
        _add_tube(body, [(sx * 0.140, 0.830, 0.005), (sx * 0.154, 0.785, 0.012)], [0.007, 0.004], "tabard-trim", TORSO_SKIN, sides=4, smooth=False)

    # Co-op cream chest name badge + spare yellow sticker roll in right pocket
    _add_box(body, (0.068, 1.028, 0.118), 0.028, 0.015, 0.005, "tabard-trim", TORSO_SKIN, yaw=0.28)
    _add_tube(body, [(-0.072, 0.812, 0.116), (-0.048, 0.812, 0.120)], [0.018, 0.018], "sticker-roll", TORSO_SKIN, sides=8, smooth=False)


def add_arms_and_pricing_gun(body: Body) -> None:
    """Smoothly blended rolled-up cream shirt sleeves, sculpted rust-red & gold cockerel
    wing-hands (with thumb + layered primary feathers), and a sculpted retro Co-op pricing gun!"""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        sleeve_skin = blend((el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        _add_ellipsoid(body, tuple(sh + Vector((-sx * 0.010, 0.004, 0.0))), 0.048, 0.048, 0.046, "shirt", sleeve_skin, segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.045, 0.041, 0.042], "shirt", sleeve_skin, sides=7, smooth=False)
        _add_tube(body, [tuple(sh.lerp(el, 0.80)), tuple(el.lerp(wr, 0.12))], [0.049, 0.046], "shirt", u_arm, sides=7, smooth=False)

        # Rust-red feathered cockerel forearm & sculpted gold-tipped wing-hand with thumb-pinion!
        palm = wr.lerp(ft, 0.45)
        w_dir = (ft - wr).normalized()
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.034, 0.028, 0.024, 0.025], "feather-red", f_arm, sides=7, smooth=False)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.024, 0.032, "feather-red", hand_b, segs=7, rings=4, smooth=False)
        # Sculpted opposable thumb-feather
        t0 = palm + Vector((-sx * 0.012, 0.014, 0.006))
        t1 = palm + Vector((-sx * 0.028, 0.034, 0.022))
        _add_tube(body, [tuple(t0), tuple(t1)], [0.010, 0.005], "feather-gold", hand_b, sides=5, smooth=False)
        # 3 fanned golden-tipped primary wing-fingers
        for dy_f, flen in ((0.014, 0.94), (0.0, 1.06), (-0.014, 0.92)):
            _add_tube(body, [tuple(palm + Vector((0, dy_f, 0))), tuple(palm + w_dir * (0.068 * flen) + Vector((0, dy_f, 0)))], [0.010, 0.004], "feather-gold", hand_b, sides=5, smooth=False)

    # === SCULPTED RETRO CO-OP PRICING GUN HELD LIKE AN ELECTRIC GUITAR (beveled chassis + spoked reel) ===
    gun_c = Vector((-0.020, 0.892, 0.238))
    roll_g = 0.22
    cr, sr = math.cos(roll_g), math.sin(roll_g)

    def _gp(lx: float, ly: float, lz: float) -> Point:
        return (gun_c.x + lx * cr - ly * sr, gun_c.y + lx * sr + ly * cr, gun_c.z + lz)

    # Chamfered contoured retro pricing-gun body (replaces raw box!)
    gun_profile = [
        (-0.140, 0.024, -0.044, 0.028),
        (-0.080, 0.028, -0.050, 0.046),
        (0.040, 0.028, -0.038, 0.044),
        (0.095, 0.024, -0.026, 0.028),
        (0.205, 0.020, -0.020, 0.022),
    ]
    gun_rings = [
        [
            _gp(x, yt, -hw * 0.72), _gp(x, yt * 0.6 + yb * 0.4, -hw),
            _gp(x, yb, -hw * 0.72), _gp(x, yb, hw * 0.72),
            _gp(x, yt * 0.6 + yb * 0.4, hw), _gp(x, yt, hw * 0.72),
        ]
        for x, hw, yb, yt in gun_profile
    ]
    _add_loft(body, gun_rings, "gun-body", "hand_r", smooth=False)

    # Angled contoured pistol grip + curved silver squeeze trigger + trigger guard
    _add_tube(body, [_gp(-0.095, -0.025, 0.0), _gp(-0.118, -0.072, 0.0), _gp(-0.132, -0.112, 0.0)], [0.022, 0.024, 0.020], "gun-body", "hand_r", sides=6, smooth=False)
    _add_tube(body, [_gp(-0.055, -0.026, 0.0), _gp(-0.072, -0.068, 0.0), _gp(-0.088, -0.095, 0.0)], [0.011, 0.012, 0.010], "gun-metal", "hand_r", sides=5, smooth=False)
    # Iconic round yellow price-sticker reel + silver hub + feed strip
    roll_c = gun_c + Vector((-0.018, 0.056, 0.0))
    _add_tube(body, [tuple(roll_c - Vector((0, 0, 0.020))), tuple(roll_c + Vector((0, 0, 0.020)))], [0.048, 0.048], "sticker-roll", "hand_r", sides=10, smooth=False)
    _add_tube(body, [tuple(roll_c - Vector((0, 0, 0.024))), tuple(roll_c + Vector((0, 0, 0.024)))], [0.018, 0.018], "gun-metal", "hand_r", sides=7, smooth=False)
    # Silver roller nozzle + curling yellow price-tag tongue at tip
    _add_tube(body, [_gp(0.208, 0.002, -0.020), _gp(0.208, 0.002, 0.020)], [0.018, 0.018], "gun-metal", "hand_r", sides=7, smooth=False)
    _add_box(body, _gp(0.238, -0.006, 0.0), 0.022, 0.008, 0.018, "sticker-roll", "hand_r", roll=-0.16)


def add_legs_tail_and_brogues(body: Body) -> None:
    """Tailored charcoal-slate 50s trousers with cuffs, sleek two-tone black-and-cream rock'n'roll
    brogues with distinct heel/instep arch, and arcing dark-teal cockerel sickle tail plumes!"""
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
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ank, 0.5)), tuple(ank + Vector((0, 0.016, 0))), tuple(ank + Vector((0, -0.006, 0)))],
            [0.066, 0.056, 0.048, 0.045, 0.043, 0.046],
            "trousers",
            leg_skin,
            sides=7,
            smooth=False,
        )

        # Two-tone 50s saddle brogues with separate heel block, instep arch, black heel counter & wingtip toe!
        bx = ank.x
        # Separate heel block & fore-sole flush at y = 0.000
        body.hull([(bx + s * w, y, z) for y in (0.000, 0.022) for w, z in ((0.038, -0.052), (0.040, -0.008)) for s in (-1, 1)], "bowtie", foot_b)
        body.hull([(bx + s * w, y, z) for y in (0.000, 0.016) for w, z in ((0.041, 0.014), (0.044, 0.072), (0.030, 0.132), (0.012, 0.149)) for s in (-1, 1)], "bowtie", foot_b)
        body.hull([(bx + s * 0.034, y, z) for y in (0.010, 0.018) for z in (-0.012, 0.018) for s in (-1, 1)], "bowtie", foot_b)

        # Sleek black heel counter
        body.hull(
            [(bx + s * w, y, z) for (w, y, z) in ((0.038, 0.020, -0.048), (0.040, 0.018, -0.004), (0.034, 0.074, -0.040), (0.036, 0.068, -0.004)) for s in (-1, 1)],
            "bowtie",
            foot_b,
        )
        # Cream midfoot saddle
        mid_pts = [
            (bx - 0.040, 0.016, -0.008), (bx + 0.040, 0.016, -0.008),
            (bx - 0.042, 0.016, 0.072),  (bx + 0.042, 0.016, 0.072),
            (bx - 0.035, 0.068, -0.006), (bx + 0.035, 0.068, -0.006),
            (bx - 0.036, 0.056, 0.068),  (bx + 0.036, 0.056, 0.068),
        ]
        body.hull(mid_pts, "shirt", foot_b)
        # Sleek black wingtip toe-cap
        toe_pts = [
            (bx - 0.040, 0.016, 0.065), (bx + 0.040, 0.016, 0.065),
            (bx - 0.028, 0.016, 0.130), (bx + 0.028, 0.016, 0.130),
            (bx, 0.018, 0.146),
            (bx - 0.034, 0.054, 0.065), (bx + 0.034, 0.054, 0.065),
            (bx - 0.022, 0.038, 0.124), (bx + 0.022, 0.038, 0.124),
            (bx, 0.032, 0.140),
        ]
        body.hull(toe_pts, "bowtie", foot_b)
        # Crisp black laces over cream saddle
        for ly, lz in ((0.064, 0.032), (0.058, 0.048)):
            _add_box(body, (bx, ly, lz), 0.018, 0.0035, 0.0035, "bowtie", foot_b)

    # === DRAMATIC ARCING DARK-TEAL COCKEREL SICKLE TAIL PLUMES (emerging cleanly below arched back hem!) ===
    tail_plumes = [
        (0.000, 0.155, 0.285, 0.078, "tail-teal"),
        (0.036, 0.136, 0.255, 0.060, "tail-hi"),
        (-0.036, 0.136, 0.255, 0.060, "tail-hi"),
        (0.064, 0.096, 0.215, 0.030, "tail-teal"),
        (-0.064, 0.096, 0.215, 0.030, "tail-teal"),
    ]
    for tx, peak_up, reach_back, tip_drop, mat_t in tail_plumes:
        pts = [
            (tx * 0.25, 0.708, -0.105),
            (tx * 0.55, 0.708 + peak_up, -0.105 - reach_back * 0.52),
            (tx * 0.85, 0.708 + peak_up * 0.78, -0.105 - reach_back * 0.85),
            (tx, 0.708 + tip_drop, -0.105 - reach_back),
        ]
        _add_tube(body, pts, [0.026, 0.024, 0.018, 0.005], mat_t, "tail_1", sides=5, smooth=False)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("cluck-berry", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_cockerel_head_and_pompadour(body)
    add_tabard_and_bowtie(body)
    add_arms_and_pricing_gun(body)
    add_legs_tail_and_brogues(body)

    body.finish("cluck-berry", rig.object)

    style = Style(stride=0.95, knee=0.95, waddle=4.5, head=(3.5, -4.5, 3.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Cluck Berry (#348), Co-op checkout cockerel.")
    build(args.out, args.previews)
