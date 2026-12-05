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
    "brows": "#4A1E1C",        # expressive showman brows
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
    """Red-and-gold cockerel head with golden neck hackles, tall crimson comb slicked into a
    glorious 50s rock-and-roll pompadour, grinning golden beak, and twin wattles."""
    # Golden hackle-feathered cockerel neck
    neck_rings = [
        _oval_ring(1.160, 0.072, 0.066, 0.008, n=12),
        _oval_ring(1.225, 0.062, 0.058, 0.012, n=12),
        _oval_ring(1.285, 0.064, 0.062, 0.016, n=12),
    ]
    _add_loft(body, neck_rings, "feather-gold", blend((1.16, "chest"), (1.22, "neck"), (1.28, "head"), soft=0.03))

    # Golden scalloped hackle collar feathers fanning slightly at base of neck
    for deg in (-150, -110, -70, 70, 110, 150, 180):
        ang = math.radians(deg)
        _add_tube(
            body,
            [(0.064 * math.sin(ang), 1.245, 0.012 + 0.060 * math.cos(ang)),
             (0.088 * math.sin(ang), 1.175, 0.010 + 0.082 * math.cos(ang))],
            [0.018, 0.006],
            "feather-gold",
            blend((1.16, "chest"), (1.23, "neck"), soft=0.03),
            sides=6,
        )

    # Rust-red cockerel head
    head_rings = [
        _oval_ring(1.285, 0.068, 0.072, 0.020, n=14),
        _oval_ring(1.335, 0.088, 0.094, 0.020, n=14),
        _oval_ring(1.390, 0.090, 0.096, 0.016, n=14),
        _oval_ring(1.445, 0.078, 0.084, 0.010, n=14),
        _oval_ring(1.478, 0.048, 0.054, 0.004, n=14),
    ]
    _add_loft(body, head_rings, "feather-red", "head")

    # === TALL CRIMSON COMB SLICKED INTO A 1950s ROCK-AND-ROLL POMPADOUR (reaches HEIGHT = 1.64!) ===
    # Sweeping glossy forward-crested wave pompadour sculpted like a comb + classic 50s quiff!
    pomp_pts = [
        (0.0, 1.460, -0.078),
        (0.0, 1.525, -0.040),
        (0.0, 1.585, 0.018),
        (0.0, 1.615, 0.085),
        (0.0, 1.572, 0.132),
        (0.0, 1.515, 0.125),
    ]
    _add_tube(body, pomp_pts, [0.024, 0.036, 0.046, 0.048, 0.036, 0.016], "comb", "head", sides=8)
    # Subtle scalloped comb-ridge notches along the top crest of the pompadour (up to 1.64 m!)
    for cz, cy, ry_n in ((0.080, 1.622, 0.020), (0.035, 1.618, 0.022), (-0.012, 1.585, 0.020), (-0.052, 1.535, 0.018)):
        _add_ellipsoid(body, (0.0, cy, cz), 0.016, ry_n, 0.024, "comb", "head", segs=7, rings=4)
    # Slicked-back side feather wings framing his temples (ducktail / Elvis-Chuck Berry side sweep!)
    for sx in (1, -1):
        _add_tube(
            body,
            [(sx * 0.078, 1.430, 0.055), (sx * 0.095, 1.445, 0.000), (sx * 0.082, 1.425, -0.068), (sx * 0.025, 1.410, -0.102)],
            [0.018, 0.024, 0.022, 0.014],
            "feather-gold",
            "head",
            sides=6,
        )

    # === GRINNING GOLDEN COCKEREL BEAK + LONG CRIMSON WATTLES ===
    _add_tube(body, [(0.0, 1.358, 0.098), (0.0, 1.352, 0.155), (0.0, 1.340, 0.194)], [0.028, 0.016, 0.004], "beak", "head", sides=7)
    _add_tube(body, [(0.0, 1.334, 0.095), (0.0, 1.324, 0.145), (0.0, 1.320, 0.172)], [0.020, 0.012, 0.003], "beak", "head", sides=7)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.018, 1.298, 0.108), 0.014, 0.028, 0.014, "comb", "head", segs=7, rings=4, tilt_z=-sx * 0.12)

    # === CHARISMATIC SHOWMAN EYES ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.048, 1.384, 0.094
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.022, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.35)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.35)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.006, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        brow_pts = [
            (sx * 0.024, 1.408, 0.102),
            (sx * 0.050, 1.416, 0.096),
            (sx * 0.076, 1.408, 0.078),
        ]
        _add_tube(body, brow_pts, [0.005, 0.0065, 0.0045], "brows", "head", sides=5)


def add_tabard_and_bowtie(body: Body) -> None:
    """Crisp cream shirt + sleek black 50s bow tie under a teal Co-op staff tabard with cream
    edging, side ties, chest name badge, and twin checkout pockets."""
    # Crisp cream 50s shirt core
    shirt_rings = [
        _oval_ring(0.740, 0.120, 0.094, 0.000, n=12),
        _oval_ring(0.900, 0.126, 0.098, 0.004, n=12),
        _oval_ring(1.060, 0.142, 0.106, 0.006, n=12),
        _oval_ring(1.145, 0.116, 0.090, 0.008, n=12),
        _oval_ring(1.180, 0.076, 0.068, 0.010, n=12),
    ]
    _add_loft(body, shirt_rings, "shirt", TORSO_SKIN)

    # Folded shirt collar + classic showman BLACK BOW TIE!
    for sx in (1, -1):
        _add_tube(body, [(sx * 0.022, 1.178, 0.068), (sx * 0.062, 1.160, 0.076)], [0.012, 0.010], "shirt", blend((1.12, "chest"), (1.18, "neck"), soft=0.025), sides=6)
        # Left & right bow-tie wings
        _add_box(body, (sx * 0.032, 1.158, 0.088), 0.028, 0.016, 0.009, "bowtie", TORSO_SKIN, yaw=sx * 0.25, roll=-sx * 0.15)
    _add_ellipsoid(body, (0.0, 1.158, 0.092), 0.012, 0.013, 0.010, "bowtie", TORSO_SKIN, segs=6, rings=4)

    # Dark 50s trouser pelvis
    pelvis_rings = [
        _oval_ring(0.620, 0.124, 0.098, -0.006, n=12),
        _oval_ring(0.715, 0.130, 0.102, -0.003, n=12),
        _oval_ring(0.805, 0.122, 0.094, 0.000, n=12),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN)

    # === TEAL CO-OP TABARD (front & back apron-vest panels with cream trim + side tie straps!) ===
    # Front tabard panel + back tabard panel connected over shoulders!
    tab_rings = [
        _oval_ring(0.675, 0.136, 0.112, 0.000, n=14),
        _oval_ring(0.790, 0.136, 0.112, 0.002, n=14),
        _oval_ring(0.920, 0.140, 0.114, 0.005, n=14),
        _oval_ring(1.045, 0.148, 0.116, 0.007, n=14),
        _oval_ring(1.132, 0.112, 0.098, 0.007, n=14),
    ]
    _add_loft(body, tab_rings, "tabard", TORSO_SKIN)

    # Cream tabard bottom hem trim + V-neck collar piping + side waist-tie ribbons!
    _add_loft(
        body,
        [_oval_ring(0.668, 0.139, 0.115, 0.000, n=14), _oval_ring(0.686, 0.139, 0.115, 0.000, n=14)],
        "tabard-trim",
        TORSO_SKIN,
    )
    for sx in (1, -1):
        # V-neck trim border showing off the bow tie!
        _add_tube(body, [(0.0, 1.078, 0.118), (sx * 0.068, 1.135, 0.096)], [0.009, 0.009], "tabard-trim", TORSO_SKIN, sides=5)
        # Front Co-op tabard pocket
        _add_box(body, (sx * 0.064, 0.768, 0.116), 0.036, 0.040, 0.010, "tabard-trim", TORSO_SKIN, yaw=sx * 0.25)
        # Side tabard tie knot
        _add_ellipsoid(body, (sx * 0.142, 0.835, 0.005), 0.012, 0.014, 0.018, "tabard-trim", TORSO_SKIN, segs=6, rings=4)

    # Co-op cream chest name badge on left chest
    _add_box(body, (0.068, 1.028, 0.115), 0.026, 0.014, 0.005, "tabard-trim", TORSO_SKIN, yaw=0.28)
    # Spare yellow price-sticker roll peeking out of right tabard pocket!
    _add_tube(body, [(-0.072, 0.812, 0.116), (-0.048, 0.812, 0.120)], [0.018, 0.018], "sticker-roll", TORSO_SKIN, sides=8)


def add_arms_and_pricing_gun(body: Body) -> None:
    """Rolled-up cream shirt sleeves, rust-red & gold cockerel wing-forearms, and a chunky
    Co-op retail pricing gun held diagonally like a guitar!"""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Rolled-up crisp cream shirt sleeves to elbows
        _add_ellipsoid(body, tuple(sh), 0.046, 0.046, 0.044, "shirt", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.044, 0.040, 0.042], "shirt", u_arm, sides=8)
        # Thick rolled sleeve cuff right at elbow
        _add_tube(body, [tuple(sh.lerp(el, 0.82)), tuple(el.lerp(wr, 0.12))], [0.048, 0.046], "shirt", u_arm, sides=8)

        # Rust-red feathered cockerel forearm & gold-tipped wing-hand
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.032, 0.028, 0.024, 0.025], "feather-red", f_arm, sides=8)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.024, 0.032, "feather-red", hand_b, segs=7, rings=5)
        # Golden-tipped wing fingers
        w_dir = (ft - wr).normalized()
        for dy_f in (0.012, 0.0, -0.012):
            _add_tube(body, [tuple(palm + Vector((0, dy_f, 0))), tuple(palm + w_dir * 0.068 + Vector((0, dy_f, 0)))], [0.010, 0.004], "feather-gold", hand_b, sides=5)

    # === CHUNKY CO-OP PRICING GUN HELD LIKE AN ELECTRIC GUITAR (skinned to hand_r!) ===
    # Positioned diagonally across Cluck Berry's waist from right strumming hand (-X) up toward left fretting hand (+X)!
    # Right hand palm is near (-0.130, 0.880, 0.220), left hand palm near (+0.130, 0.880, 0.220)
    gun_c = Vector((-0.020, 0.890, 0.238))
    # Main coral-red chunky pricing-gun chassis tilted slightly upward toward left hand like a guitar!
    _add_box(body, tuple(gun_c + Vector((-0.030, -0.012, 0.0))), 0.115, 0.048, 0.028, "gun-body", "hand_r", roll=0.22)
    # Extended "guitar-neck" pricing barrel reaching smoothly into his left hand!
    _add_box(body, tuple(gun_c + Vector((0.120, 0.022, 0.0))), 0.088, 0.026, 0.024, "gun-body", "hand_r", roll=0.22)
    # Pistol grip handle + silver squeeze trigger cradled in his right hand!
    _add_box(body, tuple(gun_c + Vector((-0.115, -0.062, 0.0))), 0.026, 0.056, 0.024, "gun-body", "hand_r", roll=-0.28)
    _add_box(body, tuple(gun_c + Vector((-0.082, -0.055, 0.0))), 0.014, 0.040, 0.014, "gun-metal", "hand_r", roll=-0.20)
    # Iconic big round yellow PRICE-STICKER ROLL mounted on top of the pricing gun!
    roll_c = gun_c + Vector((-0.018, 0.055, 0.0))
    _add_tube(body, [tuple(roll_c - Vector((0, 0, 0.020))), tuple(roll_c + Vector((0, 0, 0.020)))], [0.048, 0.048], "sticker-roll", "hand_r", sides=10)
    _add_tube(body, [tuple(roll_c - Vector((0, 0, 0.024))), tuple(roll_c + Vector((0, 0, 0.024)))], [0.018, 0.018], "gun-metal", "hand_r", sides=8)
    # Silver roller nozzle + dangling yellow price sticker tag sticking off the tip!
    _add_box(body, tuple(gun_c + Vector((0.208, 0.042, 0.0))), 0.018, 0.020, 0.020, "gun-metal", "hand_r", roll=0.22)
    _add_box(body, tuple(gun_c + Vector((0.238, 0.040, 0.0))), 0.022, 0.012, 0.018, "sticker-roll", "hand_r", roll=-0.12)


def add_legs_tail_and_brogues(body: Body) -> None:
    """Charcoal-slate 50s pleated trousers, two-tone black-and-cream rock-and-roll brogues grounded
    at y=0, and dramatic arcing dark-teal cockerel sickle tail plumes!"""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)], [0.064, 0.054, 0.048], "trousers", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), tuple(knee.lerp(ank, 0.5)), tuple(ank + Vector((0, -0.012, 0)))], [0.048, 0.044, 0.042], "trousers", shin_b, sides=8)

        # Two-tone 50s saddle brogues grounded flush at y = 0.000
        bx = ank.x
        # Cream midfoot saddle
        mid_pts = [
            (bx - 0.038, 0.016, -0.046), (bx + 0.038, 0.016, -0.046),
            (bx - 0.042, 0.016, 0.072),  (bx + 0.042, 0.016, 0.072),
            (bx - 0.034, 0.072, -0.040), (bx + 0.034, 0.072, -0.040),
            (bx - 0.036, 0.056, 0.068),  (bx + 0.036, 0.056, 0.068),
        ]
        faces = body.hull(mid_pts, "shirt", foot_b)
        for f in faces:
            f.smooth = True

        # Sleek black wingtip toe-cap
        toe_pts = [
            (bx - 0.040, 0.016, 0.065), (bx + 0.040, 0.016, 0.065),
            (bx - 0.028, 0.016, 0.130), (bx + 0.028, 0.016, 0.130),
            (bx, 0.018, 0.146),
            (bx - 0.034, 0.054, 0.065), (bx + 0.034, 0.054, 0.065),
            (bx - 0.022, 0.038, 0.124), (bx + 0.022, 0.038, 0.124),
            (bx, 0.032, 0.140),
        ]
        tfaces = body.hull(toe_pts, "bowtie", foot_b)
        for f in tfaces:
            f.smooth = True

        # Dark sole flush at y = 0.000
        sole_pts = [
            (bx - 0.040, 0.000, -0.050), (bx + 0.040, 0.000, -0.050),
            (bx - 0.044, 0.000, 0.070),  (bx + 0.044, 0.000, 0.070),
            (bx - 0.030, 0.000, 0.132),  (bx + 0.030, 0.000, 0.132),
            (bx, 0.000, 0.149),
            (bx - 0.039, 0.018, -0.048), (bx + 0.039, 0.018, -0.048),
            (bx - 0.043, 0.018, 0.070),  (bx + 0.043, 0.018, 0.070),
            (bx - 0.029, 0.018, 0.131),  (bx + 0.029, 0.018, 0.131),
            (bx, 0.018, 0.147),
        ]
        body.hull(sole_pts, "bowtie", foot_b)

    # === DRAMATIC ARCING DARK-TEAL COCKEREL SICKLE TAIL PLUMES ===
    tail_plumes = [
        (0.000, 0.160, 0.285, 0.085, "tail-teal"),
        (0.036, 0.140, 0.255, 0.065, "tail-hi"),
        (-0.036, 0.140, 0.255, 0.065, "tail-hi"),
        (0.064, 0.100, 0.215, 0.035, "tail-teal"),
        (-0.064, 0.100, 0.215, 0.035, "tail-teal"),
    ]
    for tx, peak_up, reach_back, tip_drop, mat_t in tail_plumes:
        pts = [
            (tx * 0.25, 0.720, -0.105),
            (tx * 0.55, 0.720 + peak_up, -0.105 - reach_back * 0.52),
            (tx * 0.85, 0.720 + peak_up * 0.78, -0.105 - reach_back * 0.85),
            (tx, 0.720 + tip_drop, -0.105 - reach_back),
        ]
        _add_tube(body, pts, [0.026, 0.024, 0.018, 0.005], mat_t, "tail_1", sides=6)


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
