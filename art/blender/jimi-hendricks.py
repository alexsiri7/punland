"""Jimi Hen-dricks (#340), Holding Pen psychedelic air-guitar hen: a black-feathered hen with
a voluminous feather-afro crest bound by a red patterned headband with trailing tails, golden
beak and crimson wattle, a deep dusk-purple 60s velvet hussar jacket with gold chest frogging
over a ruffled cream shirt, burgundy velvet bell-bottoms, feathered wing-hands poised mid
air-guitar, fanned black hen tail feathers, and suede rocker boots. About 1.48 m tall.

    blender -b --factory-startup --python art/blender/jimi-hendricks.py -- \\
        --out frontend/public/models/characters/jimi-hendricks.glb \\
        [--previews docs/screenshots/blender/jimi-hendricks]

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
    "feather": "#262832",      # rich charcoal-ebony hen plumage (never pure black)
    "feather-hi": "#3E4152",   # slate-violet iridescent plumage highlights
    "comb": "#9E3638",         # muted crimson hen comb & wattle
    "beak": "#D49E4E",         # warm golden-ochre hen beak & shins
    "beak-dark": "#A87735",    # lower beak shade
    "headband": "#B03E3A",     # muted Poster crimson psychedelic headband
    "pattern-gold": "#DFBC6E", # gold psychedelic headband motifs, hussar braids & buttons
    "pattern-cream": "#E6DEC9",# cream headband dots & ruffled 60s poet shirt
    "velvet": "#5E436C",       # deep dusk-purple psychedelic velvet hussar jacket
    "velvet-trim": "#7A5B8B",  # lighter plum velvet lapel/cuff trim
    "sash": "#C48448",         # warm amber-ochre waist scarf sash
    "trousers": "#4D2E3E",     # deep muted burgundy flared velvet trousers
    "boot": "#5A392E",         # worn brown suede 60s ankle boots
    "boot-sole": "#23232A",    # dark stacked boot heel & sole
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#16161C",       # deep ink pupils
    "eye-shine": "#FFE3A0",    # electric stage catchlight
    "eyelids": "#333644",      # soulful guitar-legend half-closed eyelids (`face.ts`)
    "brows": "#1B1B22",        # wild rockstar brows
    "mouth": "#1A1418",        # dark inner beak mouth opening (`face.ts`)
}

HEIGHT = 1.48

BIPED = Biped(
    spine=(
        (0.0, 0.640, -0.010),  # hips
        (0.0, 0.805, -0.004),  # spine
        (0.0, 0.985, 0.005),   # chest
        (0.0, 1.115, 0.012),   # neck
        (0.0, 1.185, 0.016),   # head
        (0.0, HEIGHT, -0.005), # crown (top of dark feather-afro crest)
    ),
    arm=(
        (0.155, 1.035, 0.005),  # velvet hussar shoulder
        (0.245, 0.905, 0.075),  # elbow flared out mid air-guitar!
        (0.155, 0.875, 0.195),  # wing-wrist poised across air-guitar neck/body
        (0.085, 0.895, 0.255),  # wing-tip feathers shredding!
    ),
    leg=(
        (0.076, 0.625, -0.006), # hip
        (0.084, 0.355, 0.018),  # knee
        (0.086, 0.088, -0.010), # ankle
        (0.086, 0.020, 0.125),  # rocker boot toe
    ),
    back=(0.0, 0.970, -0.130),
    tail=((0.0, 0.660, -0.110), (0.0, 0.720, -0.220), (0.0, 0.770, -0.305)),
    hand=(0.120, 0.885, 0.225),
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


def add_hen_head_and_headband(body: Body) -> None:
    """Black-feathered hen head, sharp golden beak, crimson wattle, voluminous feather-afro crest,
    and Jimi's signature red patterned psychedelic headband with trailing ties."""
    # Feathered hen neck
    neck_rings = [
        _oval_ring(1.070, 0.068, 0.062, 0.010, n=12),
        _oval_ring(1.135, 0.060, 0.056, 0.014, n=12),
        _oval_ring(1.185, 0.066, 0.064, 0.016, n=12),
    ]
    _add_loft(body, neck_rings, "feather", blend((1.08, "chest"), (1.13, "neck"), (1.18, "head"), soft=0.025))

    # Sculpted rounded hen head
    head_rings = [
        _oval_ring(1.180, 0.072, 0.074, 0.020, n=14),
        _oval_ring(1.225, 0.092, 0.095, 0.020, n=14),
        _oval_ring(1.275, 0.094, 0.096, 0.016, n=14),
        _oval_ring(1.320, 0.082, 0.084, 0.010, n=14),
        _oval_ring(1.350, 0.052, 0.054, 0.004, n=14),
    ]
    _add_loft(body, head_rings, "feather", "head")

    # === VOLUMINOUS DARK FEATHER-AFRO CREST (classic Hendrix halo silhouette reaching HEIGHT=1.48!) ===
    afro_puffs = [
        # Main crown dome
        (0.000, 1.385, -0.008, 0.125, 0.088, 0.115, "feather"),
        # Side & upper billowing feather curls
        (0.095, 1.360, -0.005, 0.072, 0.074, 0.076, "feather-hi"),
        (-0.095, 1.360, -0.005, 0.072, 0.074, 0.076, "feather-hi"),
        (0.058, 1.418, -0.012, 0.068, 0.058, 0.068, "feather"),
        (-0.058, 1.418, -0.012, 0.068, 0.058, 0.068, "feather"),
        (0.000, 1.430, 0.015, 0.062, 0.048, 0.058, "feather-hi"),
        # Back fullness
        (0.000, 1.345, -0.088, 0.095, 0.078, 0.068, "feather"),
        (0.080, 1.300, -0.068, 0.062, 0.062, 0.060, "feather-hi"),
        (-0.080, 1.300, -0.068, 0.062, 0.062, 0.060, "feather-hi"),
    ]
    for cx, cy, cz, rx, ry, rz, mat in afro_puffs:
        _add_ellipsoid(body, (cx, cy, cz), rx, ry, rz, mat, "head", segs=9, rings=5)

    # Scalloped crimson hen comb peeking right out of the top-front of her feather-afro!
    for cz_c, cy_c, ry_c in ((0.032, 1.456, 0.022), (0.002, 1.466, 0.024), (-0.028, 1.454, 0.020)):
        _add_ellipsoid(body, (0.0, cy_c, cz_c), 0.012, ry_c, 0.018, "comb", "head", segs=7, rings=4)

    # === RED PATTERNED PSYCHEDELIC HEADBAND + TRAILING TAILS ===
    hb_y = 1.306
    hb_rings = []
    hb_n = 16
    for dy, rad_k in ((-0.020, 1.08), (-0.008, 1.13), (0.008, 1.14), (0.020, 1.09)):
        r_pts = []
        for i in range(hb_n):
            ang = 2.0 * math.pi * i / hb_n
            drop = -0.026 * max(0.0, -math.sin(ang))
            r_pts.append((0.098 * rad_k * math.cos(ang), hb_y + dy + drop, 0.012 + 0.098 * rad_k * math.sin(ang)))
        hb_rings.append(r_pts)
    _add_loft(body, hb_rings, "headband", "head")

    # Alternating gold diamond & cream psychedelic pattern motifs around headband!
    for idx, deg in enumerate((-75, -45, -18, 0, 18, 45, 75, 115, -115)):
        ang = math.radians(deg)
        mx = 0.112 * math.sin(ang)
        mz = 0.012 + 0.112 * math.cos(ang)
        my = hb_y - 0.018 * max(0.0, -math.cos(ang))
        mat = "pattern-gold" if idx % 2 == 0 else "pattern-cream"
        _add_ellipsoid(body, (mx, my, mz), 0.009, 0.010, 0.006, mat, "head", segs=6, rings=4, tilt_y=-ang)

    # Headband knot at back + two fluttering patterned ribbon tails!
    knot = (-0.032, 1.280, -0.105)
    _add_ellipsoid(body, knot, 0.022, 0.018, 0.018, "headband", "head", segs=7, rings=4)
    for sign, drop_l in ((1, 0.155), (-1, 0.130)):
        t_pts = [
            (knot[0] + sign * 0.008, knot[1], knot[2] - 0.005),
            (knot[0] + sign * 0.035, knot[1] - drop_l * 0.45, knot[2] - 0.048),
            (knot[0] + sign * 0.052, knot[1] - drop_l, knot[2] - 0.072),
        ]
        _add_tube(body, t_pts, [0.012, 0.018, 0.006], "headband", "head", sides=6)
        _add_ellipsoid(
            body,
            (knot[0] + sign * 0.036, knot[1] - drop_l * 0.50, knot[2] - 0.056),
            0.006,
            0.006,
            0.006,
            "pattern-gold",
            "head",
            segs=5,
            rings=3,
        )

    # === SHARP HEN BEAK (slightly parted mid guitar-solo!) + CRIMSON WATTLE ===
    # Upper hooked hen beak
    ubeak_pts = [
        (0.0, 1.236, 0.095),
        (0.0, 1.230, 0.145),
        (0.0, 1.216, 0.184),
    ]
    _add_tube(body, ubeak_pts, [0.028, 0.018, 0.004], "beak", "head", sides=7)
    # Lower beak parted slightly open in rock-and-roll ecstasy + dark inner `mouth`!
    lbeak_pts = [
        (0.0, 1.212, 0.092),
        (0.0, 1.202, 0.135),
        (0.0, 1.196, 0.162),
    ]
    _add_tube(body, lbeak_pts, [0.022, 0.014, 0.004], "beak-dark", "head", sides=7)
    _add_tube(body, [(-0.016, 1.218, 0.106), (0.0, 1.216, 0.145), (0.016, 1.218, 0.106)], [0.005, 0.006, 0.005], "mouth", "head", sides=5)
    # Two plump crimson hen wattles hanging beneath chin
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.016, 1.186, 0.104), 0.013, 0.022, 0.013, "comb", "head", segs=7, rings=4, tilt_z=-sx * 0.15)

    # === EXPRESSIVE SOULFUL ROCKSTAR EYES WITH HALF-CLOSED `eyelids`! ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.048, 1.258, 0.092
        yaw = -sx * 0.36
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.022, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=yaw)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=yaw)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.006, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        # Soulful rock-legend upper eyelid (`eyelids` for face.ts blink/expressions!)
        _add_ellipsoid(
            body,
            (ex + sx * 0.001, ey + 0.011, ez + 0.004),
            0.021,
            0.010,
            0.015,
            "eyelids",
            "head",
            segs=8,
            rings=4,
            tilt_x=0.14,
            tilt_y=yaw,
            tilt_z=-sx * 0.08,
        )
        # Spirited tilted brows
        brow_pts = [
            (sx * 0.024, 1.280, 0.100),
            (sx * 0.050, 1.286, 0.094),
            (sx * 0.076, 1.278, 0.076),
        ]
        _add_tube(body, brow_pts, [0.005, 0.0065, 0.0045], "brows", "head", sides=5)


def add_velvet_hussar_jacket(body: Body) -> None:
    """Deep dusk-purple 60s velvet hussar jacket with gold frogging braids across the chest,
    gold epaulettes, ruffled cream poet shirt underneath, and warm amber waist sash."""
    # Ruffled cream 60s poet shirt underneath
    shirt_rings = [
        _oval_ring(0.700, 0.118, 0.094, 0.000, n=12),
        _oval_ring(0.840, 0.122, 0.098, 0.004, n=12),
        _oval_ring(0.975, 0.132, 0.104, 0.008, n=12),
        _oval_ring(1.075, 0.116, 0.092, 0.010, n=12),
        _oval_ring(1.115, 0.074, 0.068, 0.012, n=12),
    ]
    _add_loft(body, shirt_rings, "pattern-cream", TORSO_SKIN)

    # Vertical ruffled jabot frills down front shirt centre
    for fy in (1.030, 0.975, 0.920):
        _add_ellipsoid(body, (0.0, fy, 0.108), 0.024, 0.020, 0.014, "pattern-cream", TORSO_SKIN, segs=7, rings=4)

    # Burgundy velvet pelvis beneath jacket hem
    pelvis_rings = [
        _oval_ring(0.580, 0.122, 0.098, -0.008, n=12),
        _oval_ring(0.660, 0.128, 0.104, -0.004, n=12),
        _oval_ring(0.735, 0.122, 0.096, 0.000, n=12),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN)

    # Warm amber-ochre woven rocker waist sash + knotted side tails
    sash_rings = [
        _oval_ring(0.708, 0.132, 0.106, -0.001, n=14),
        _oval_ring(0.752, 0.130, 0.104, 0.000, n=14),
    ]
    _add_loft(body, sash_rings, "sash", TORSO_SKIN)
    _add_tube(body, [(0.112, 0.728, 0.055), (0.145, 0.635, 0.078), (0.155, 0.560, 0.088)], [0.016, 0.020, 0.008], "sash", "hips", sides=6)

    # === OPEN DEEP-PURPLE VELVET HUSSAR JACKET ===
    bm = body.bm
    j_levels = [
        (0.685, 0.146, 0.118, -0.004, 24),
        (0.780, 0.140, 0.114, 0.000, 20),
        (0.895, 0.144, 0.118, 0.005, 22),
        (1.015, 0.154, 0.120, 0.008, 25),
        (1.080, 0.142, 0.106, 0.008, 30),
        (1.122, 0.088, 0.080, 0.008, 34),
    ]
    n_arc = 14
    outer_rows, inner_rows = [], []
    thk = 0.010
    for y, jrx, jrz, z_off, gap_deg in j_levels:
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        o_row, i_row = [], []
        for i in range(n_arc + 1):
            ang = a_start + (i / n_arc) * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            o_row.append(bm.verts.new(blender((jrx * sa, y, z_off + jrz * ca))))
            i_row.append(bm.verts.new(blender(((jrx - thk) * sa, y, z_off + (jrz - thk) * ca))))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    jfaces: list[bmesh.types.BMFace] = []
    for r in range(len(j_levels) - 1):
        for i in range(n_arc):
            jfaces.append(bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i])))
            jfaces.append(bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1])))
    for i in range(n_arc):
        jfaces.append(bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1])))
        jfaces.append(bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i])))
    for r in range(len(j_levels) - 1):
        jfaces.append(bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0])))
        jfaces.append(bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1])))
    _assign_part_and_skin(body, jfaces, "velvet", TORSO_SKIN, smooth=True)

    # High mandarin collar trimmed in gold braid
    col_pts = []
    for i in range(11):
        ang = math.radians(36.0 + 288.0 * i / 10.0)
        col_pts.append((0.092 * math.sin(ang), 1.124, 0.008 + 0.084 * math.cos(ang)))
    _add_tube(body, col_pts, [0.012] * len(col_pts), "pattern-gold", blend((1.08, "chest"), (1.13, "neck"), soft=0.025), sides=6)

    # === ICONIC HENDRIX GOLD HUSSAR CHEST FROGGING BRAIDS + EPAULETTES ===
    for sx in (1, -1):
        # Gold braided shoulder epaulette
        ep_pts = [
            (sx * 0.088, 1.106, 0.006),
            (sx * 0.135, 1.095, 0.006),
            (sx * 0.168, 1.076, 0.006),
        ]
        _add_tube(body, ep_pts, [0.012, 0.014, 0.016], "pattern-gold", TORSO_SKIN, sides=6)
        # 4 horizontal gold military frogging cords + buttons across each velvet front panel!
        for by, bz_in, bz_out in (
            (1.032, 0.118, 0.096),
            (0.968, 0.122, 0.100),
            (0.904, 0.120, 0.098),
            (0.840, 0.115, 0.094),
        ):
            _add_tube(
                body,
                [(sx * 0.056, by, bz_in), (sx * 0.108, by, bz_out)],
                [0.0055, 0.0055],
                "pattern-gold",
                TORSO_SKIN,
                sides=5,
            )
            _add_ellipsoid(body, (sx * 0.056, by, bz_in + 0.004), 0.007, 0.007, 0.006, "pattern-gold", TORSO_SKIN, segs=6, rings=4)


def add_air_guitar_wings(body: Body) -> None:
    """Velvet hussar sleeves with gold-trimmed cuffs + expressive sculpted black hen wing-feathers
    poised mid air-guitar solo!"""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Velvet shoulder & continuous sleeve (smooth elbow blend!)
        arm_skin = blend((0.0, hand_b), (wr.y, f_arm), (el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)
        _add_ellipsoid(body, tuple(sh), 0.048, 0.048, 0.046, "velvet", blend((sh.y - 0.03, u_arm), (sh.y + 0.02, "chest"), soft=0.03), segs=8, rings=5)
        cuff_p = el.lerp(wr, 0.82)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(el.lerp(cuff_p, 0.5)), tuple(cuff_p)], [0.046, 0.042, 0.040, 0.037, 0.042], "velvet", arm_skin, sides=8)
        _add_tube(body, [tuple(cuff_p), tuple(el.lerp(wr, 0.90))], [0.044, 0.045], "pattern-gold", f_arm, sides=8, smooth=False)
        _add_tube(body, [tuple(el.lerp(wr, 0.90)), tuple(wr)], [0.036, 0.032], "pattern-cream", f_arm, sides=7)

        # Sculpted black-feathered hen wing-hand fanning naturally in air-guitar pose!
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(wr), tuple(palm)], [0.025, 0.028], "feather", hand_b, sides=7)
        _add_ellipsoid(body, tuple(palm), 0.032, 0.026, 0.036, "feather", hand_b, segs=8, rings=5)

        # 4 gracefully arched sculpted primary wing feathers + thumb feather!
        wing_dir = (ft - wr).normalized()
        for dy_f, spread, flen, curl_z, mat_f in (
            (0.015, 0.012, 0.088, -0.012, "feather"),
            (0.004, 0.005, 0.102, -0.016, "feather-hi"),
            (-0.009, -0.005, 0.096, -0.015, "feather"),
            (-0.021, -0.014, 0.078, -0.010, "feather-hi"),
        ):
            f_base = palm + Vector((sx * spread, dy_f * 0.5, 0.0))
            f_mid = f_base + wing_dir * (flen * 0.55) + Vector((0.0, dy_f * 0.45, curl_z * 0.4))
            f_tip = f_base + wing_dir * flen + Vector((-sx * 0.006, dy_f * 0.75, curl_z))
            _add_tube(body, [tuple(f_base), tuple(f_mid), tuple(f_tip)], [0.012, 0.010, 0.003], mat_f, hand_b, sides=6)
        # Subtle expressive thumb feather above palm
        th0 = palm + Vector((0.0, 0.020, 0.008))
        th1 = th0 + wing_dir * 0.036 + Vector((0.0, 0.016, -0.006))
        _add_tube(body, [tuple(th0), tuple(th1)], [0.009, 0.0035], "feather-hi", hand_b, sides=5)


def add_legs_tail_and_boots(body: Body) -> None:
    """Flared burgundy velvet 60s bell-bottoms, stacked-heel suede rocker boots grounded flush at y=0,
    and a lush fanned black-feathered hen tail."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Burgundy velvet thigh
        _add_tube(body, [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)], [0.064, 0.054, 0.048], "trousers", thigh_b, sides=8)
        # Dramatic 60s bell-bottom velvet flare!
        hem = ank + Vector((0, -0.015, 0.010))
        _add_tube(body, [tuple(knee), tuple(knee.lerp(hem, 0.5)), tuple(knee.lerp(hem, 0.82)), tuple(hem)], [0.048, 0.052, 0.068, 0.082], "trousers", shin_b, sides=8)

        # SCULPTED 60s STACKED-HEEL BROWN SUEDE ROCKER BOOTS grounded flush at y = 0.000!
        bx = ank.x
        sh_segs = 10
        # Stacked dark Cuban rocker heel + forefoot sole
        _add_loft(body, [_oval_ring(0.000, 0.030, 0.028, -0.038, bx, n=8), _oval_ring(0.030, 0.036, 0.032, -0.034, bx, n=8)], "boot-sole", foot_b, smooth=False)
        sole_stations = [
            (0.000, 0.043, 0.146, 0.012),
            (0.016, 0.044, 0.147, 0.012),
        ]
        sole_rings = []
        for y, w, fz, bz in sole_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            sole_rings.append([
                (bx + w * (0.68 if math.cos(2 * math.pi * i / sh_segs) > 0.65 else 0.96) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, sole_rings, "boot-sole", foot_b, smooth=False)

        # Sculpted suede 60s Beatle/Hendrix rocker boot vamp & tapered almond toe
        boot_stations = [
            (0.016, 0.041, 0.143, -0.048),
            (0.034, 0.042, 0.138, -0.050),
            (0.054, 0.039, 0.112, -0.046),
            (0.076, 0.035, 0.066, -0.042),
            (0.094, 0.033, 0.036, -0.038),
        ]
        boot_rings = []
        for y, w, fz, bz in boot_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            boot_rings.append([
                (bx + w * (0.66 if math.cos(2 * math.pi * i / sh_segs) > 0.65 else 0.95) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, boot_rings, "boot", foot_b)

    # === FANNED BLACK-FEATHERED HEN TAIL (rigged to tail_1 / tail_2) ===
    tail_skin = blend((-0.12, "tail_2"), (-0.19, "tail_1"), axis=2, soft=0.05)
    tail_plumes = [
        (0.000, 0.055, 0.215, "feather"),
        (0.038, 0.045, 0.195, "feather-hi"),
        (-0.038, 0.045, 0.195, "feather-hi"),
        (0.068, 0.022, 0.165, "feather"),
        (-0.068, 0.022, 0.165, "feather"),
    ]
    for tx_tip, ty_up, tz_back, mat_t in tail_plumes:
        pts = [
            (tx_tip * 0.2, 0.655, -0.095),
            (tx_tip * 0.65, 0.655 + ty_up * 0.65, -0.095 - tz_back * 0.55),
            (tx_tip, 0.655 + ty_up, -0.095 - tz_back),
        ]
        _add_tube(body, pts, [0.024, 0.022, 0.006], mat_t, "tail_1", sides=6)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("jimi-hendricks", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_hen_head_and_headband(body)
    add_velvet_hussar_jacket(body)
    add_air_guitar_wings(body)
    add_legs_tail_and_boots(body)

    body.finish("jimi-hendricks", rig.object)

    style = Style(stride=0.88, knee=0.90, waddle=4.5, head=(4.0, -5.0, 3.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Jimi Hen-dricks (#340), Holding Pen air-guitar hen.")
    build(args.out, args.previews)
