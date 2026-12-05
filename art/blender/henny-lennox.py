"""Henny Lennox (#347), Co-op store manager: a sleek warm-white hen with a short spiky
burnt-orange feather crop crest, sharp golden beak, cool composed expression, an 80s
broad-shouldered black tailored power suit over a crisp white shirt and crimson power tie,
a Co-op teal manager name badge on her lapel, sleek white tail feathers, polished black
heels, holding a wooden rota clipboard in her left hand and a pen in her right. About 1.60 m tall.

    blender -b --factory-startup --python art/blender/henny-lennox.py -- \\
        --out frontend/public/models/characters/henny-lennox.glb \\
        [--previews docs/screenshots/blender/henny-lennox]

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
    "feather": "#E5E1D8",      # sleek warm-white hen plumage
    "feather-sh": "#CBC5BA",   # subtle cool-grey-white wing & tail accents
    "crest": "#C96532",        # iconic short spiky burnt-orange Annie Lennox crest
    "crest-tip": "#DF854E",    # lighter copper spiky crest tips
    "beak": "#CE9546",         # crisp golden-ochre hen beak
    "wattle": "#A43D3E",       # small neat crimson hen wattle
    "suit": "#25262E",         # razor-sharp tailored charcoal-black power suit
    "suit-lapel": "#363844",   # subtle satin peak lapels & trouser crease contrast
    "shirt": "#EEEBE3",        # crisp white manager button-up shirt & cuffs
    "tie": "#8E363D",          # muted crimson-burgundy 80s power tie
    "badge-coop": "#4C877E",   # STYLE.md Spray teal family: Co-op manager badge
    "gold": "#C99A54",         # STYLE.md Lamp amber: tie pin, buttons & pen clip
    "clip-wood": "#8A5A34",    # STYLE.md Guitar wood: wooden clipboard
    "clip-paper": "#EAE5DA",   # white Co-op rota sheet on clipboard
    "clip-ink": "#484B58",     # printed rota lines & pen barrel
    "clip-metal": "#B4B3BE",   # brushed steel clipboard clip
    "shoe": "#1E1F26",         # polished dark leather manager shoes
    "eyes": "#EAE6DE",         # cool ivory sclera
    "pupils": "#181920",       # sharp focused ink pupils
    "eye-shine": "#FFE3A0",    # crisp catchlight
    "brows": "#8C4828",        # sleek rust-brown arched manager brows
}

HEIGHT = 1.60

BIPED = Biped(
    spine=(
        (0.0, 0.720, -0.005),  # hips
        (0.0, 0.895, 0.000),   # spine (cinched tailored waist)
        (0.0, 1.080, 0.004),   # chest (sharp 80s power shoulders)
        (0.0, 1.225, 0.008),   # neck
        (0.0, 1.300, 0.012),   # head
        (0.0, HEIGHT, 0.002),  # crown (top of spiky orange crest)
    ),
    arm=(
        (0.165, 1.150, 0.004),  # sharp 80s padded shoulder
        (0.215, 0.960, 0.038),  # poised elbow
        (0.165, 0.945, 0.160),  # crisp forearm forward holding clipboard / pen
        (0.125, 0.955, 0.218),  # fingertip
    ),
    leg=(
        (0.074, 0.705, 0.000),  # hip
        (0.078, 0.395, 0.014),  # knee
        (0.080, 0.085, -0.010), # ankle
        (0.080, 0.018, 0.132),  # pointed manager shoe toe
    ),
    back=(0.0, 1.070, -0.120),
    tail=((0.0, 0.735, -0.105), (0.0, 0.770, -0.220)),
    hand=(0.145, 0.950, 0.190),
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


def add_hen_head_and_orange_crest(body: Body) -> None:
    """Sleek warm-white hen head with sharp golden beak, cool piercing eyes, and iconic short
    spiky burnt-orange Annie Lennox feather crop crest."""
    # Slender poised white hen neck
    neck_rings = [
        _oval_ring(1.175, 0.056, 0.052, 0.008, n=12),
        _oval_ring(1.240, 0.048, 0.046, 0.010, n=12),
        _oval_ring(1.300, 0.054, 0.054, 0.014, n=12),
    ]
    _add_loft(body, neck_rings, "feather", blend((1.18, "chest"), (1.23, "neck"), (1.29, "head"), soft=0.025))

    # Sleek angular sculpted white hen head
    head_rings = [
        _oval_ring(1.295, 0.064, 0.068, 0.018, n=14),
        _oval_ring(1.345, 0.082, 0.088, 0.018, n=14),
        _oval_ring(1.400, 0.084, 0.090, 0.014, n=14),
        _oval_ring(1.452, 0.072, 0.078, 0.008, n=14),
        _oval_ring(1.488, 0.046, 0.052, 0.002, n=14),
    ]
    _add_loft(body, head_rings, "feather", "head")

    # === SHORT SPIKY BURNT-ORANGE ANNIE LENNOX FEATHER CROP CREST (up to HEIGHT = 1.60!) ===
    # Swept razor-sharp angular orange crop cap + dynamic pointed spikes along crown ridge!
    crop_rings = [
        _oval_ring(1.438, 0.082, 0.086, 0.002, n=14),
        _oval_ring(1.472, 0.078, 0.082, -0.002, n=14),
        _oval_ring(1.502, 0.058, 0.064, -0.006, n=14),
    ]
    _add_loft(body, crop_rings, "crest", "head")

    # 11 crisp angular swept-up orange feather spikes!
    spikes = [
        # Central spiky crest ridge (front to back, tallest front-peak reaching HEIGHT = 1.60!)
        ((0.000, 1.480, 0.048), (0.000, 1.545, 0.058), (0.000, 1.592, 0.036), 0.024, "crest-tip"),
        ((0.000, 1.490, 0.012), (0.000, 1.562, 0.010), (0.000, 1.600, -0.014), 0.026, "crest"),
        ((0.000, 1.485, -0.028), (0.000, 1.548, -0.042), (0.000, 1.576, -0.072), 0.024, "crest-tip"),
        ((0.000, 1.462, -0.062), (0.000, 1.502, -0.088), (0.000, 1.515, -0.112), 0.020, "crest"),
        # Side swept spiky crop tufts (sharp 80s crop texture!)
        ((0.038, 1.472, 0.035), (0.054, 1.532, 0.038), (0.060, 1.565, 0.018), 0.020, "crest"),
        ((-0.038, 1.472, 0.035), (-0.054, 1.532, 0.038), (-0.060, 1.565, 0.018), 0.020, "crest"),
        ((0.052, 1.468, -0.005), (0.078, 1.522, -0.018), (0.088, 1.548, -0.040), 0.020, "crest-tip"),
        ((-0.052, 1.468, -0.005), (-0.078, 1.522, -0.018), (-0.088, 1.548, -0.040), 0.020, "crest-tip"),
        ((0.048, 1.448, -0.045), (0.072, 1.488, -0.072), (0.080, 1.505, -0.095), 0.018, "crest"),
        ((-0.048, 1.448, -0.045), (-0.072, 1.488, -0.072), (-0.080, 1.505, -0.095), 0.018, "crest"),
    ]
    for p0, p1, p2, r0, mat in spikes:
        _add_tube(body, [p0, p1, p2], [r0, r0 * 0.65, 0.004], mat, "head", sides=6)

    # === SHARP GOLDEN BEAK + NEAT SMALL CRIMSON WATTLE ===
    _add_tube(body, [(0.0, 1.362, 0.092), (0.0, 1.356, 0.145), (0.0, 1.346, 0.180)], [0.024, 0.014, 0.003], "beak", "head", sides=7)
    _add_tube(body, [(0.0, 1.344, 0.090), (0.0, 1.339, 0.136), (0.0, 1.338, 0.162)], [0.018, 0.010, 0.003], "beak", "head", sides=7)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.013, 1.320, 0.100), 0.010, 0.016, 0.010, "wattle", "head", segs=6, rings=4)

    # === COOL COMPOSED MANAGER EYES & SHARP ARCHED BROWS ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.388, 0.088
        _add_ellipsoid(body, (ex, ey, ez), 0.018, 0.019, 0.013, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.34)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.009), 0.010, 0.011, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.34)
        _add_ellipsoid(body, (ex + sx * 0.004, ey + 0.005, ez + 0.013), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        # Sharp cool arched brow
        brow_pts = [
            (sx * 0.020, 1.412, 0.095),
            (sx * 0.046, 1.420, 0.090),
            (sx * 0.070, 1.410, 0.074),
        ]
        _add_tube(body, brow_pts, [0.0045, 0.006, 0.004], "brows", "head", sides=5)


def add_power_suit(body: Body) -> None:
    """Razor-sharp 80s black tailored power suit with broad structured shoulders, peaked lapels,
    crisp white shirt, crimson power tie + gold tie-pin, and teal Co-op manager badge."""
    # Crisp white shirt underneath V-front
    shirt_rings = [
        _oval_ring(0.840, 0.106, 0.082, 0.002, n=12),
        _oval_ring(0.980, 0.114, 0.086, 0.005, n=12),
        _oval_ring(1.115, 0.128, 0.092, 0.007, n=12),
        _oval_ring(1.185, 0.072, 0.064, 0.008, n=12),
    ]
    _add_loft(body, shirt_rings, "shirt", TORSO_SKIN)

    # Crisp folded white shirt collar + narrow crimson 80s power tie + gold tie pin!
    for sx in (1, -1):
        _add_tube(body, [(sx * 0.020, 1.184, 0.066), (sx * 0.056, 1.168, 0.074)], [0.011, 0.009], "shirt", blend((1.13, "chest"), (1.19, "neck"), soft=0.025), sides=6)
    _add_ellipsoid(body, (0.0, 1.168, 0.078), 0.014, 0.014, 0.010, "tie", TORSO_SKIN, segs=6, rings=4)
    _add_tube(
        body,
        [(0.0, 1.160, 0.082), (0.0, 1.060, 0.098), (0.0, 0.945, 0.094), (0.0, 0.895, 0.090)],
        [0.012, 0.016, 0.020, 0.006],
        "tie",
        TORSO_SKIN,
        sides=6,
    )
    # Tiny gold tie bar
    _add_box(body, (0.0, 1.032, 0.106), 0.018, 0.004, 0.004, "gold", TORSO_SKIN)

    # Pelvis in tailored black suit trousers
    pelvis_rings = [
        _oval_ring(0.625, 0.118, 0.092, -0.005, n=12),
        _oval_ring(0.720, 0.124, 0.096, -0.003, n=12),
        _oval_ring(0.835, 0.112, 0.086, 0.000, n=12),
    ]
    _add_loft(body, pelvis_rings, "suit", TORSO_SKIN)

    # === RAZOR-SHARP 80s TAILORED BLACK SUIT JACKET ===
    bm = body.bm
    j_levels = [
        (0.635, 0.140, 0.108, -0.004, 22),   # crisp tailored coat hem
        (0.745, 0.132, 0.102, -0.002, 16),   # hip
        (0.885, 0.114, 0.090, 0.002, 10),    # sharply cinched power waist
        (1.015, 0.136, 0.100, 0.006, 18),    # chest
        (1.135, 0.168, 0.106, 0.006, 26),    # iconic broad 80s padded power shoulders!
        (1.188, 0.090, 0.076, 0.004, 34),    # crisp collar base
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
    _assign_part_and_skin(body, jfaces, "suit", TORSO_SKIN, smooth=True)

    # Sharp satin peak lapels + tailored waist buttons
    for sx in (1, -1):
        lap_pts = [
            (sx * 0.022, 0.900, 0.094),
            (sx * 0.068, 1.030, 0.104),
            (sx * 0.104, 1.120, 0.102),
            (sx * 0.068, 1.178, 0.076),
        ]
        _add_tube(body, lap_pts, [0.010, 0.022, 0.026, 0.012], "suit-lapel", TORSO_SKIN, sides=6)
    for by in (0.875, 0.800):
        _add_ellipsoid(body, (0.022, by, 0.096), 0.007, 0.007, 0.005, "gold", TORSO_SKIN, segs=6, rings=4)

    # Co-op store manager teal name badge pinned cleanly on left lapel (+X)!
    _add_box(body, (0.092, 1.062, 0.102), 0.024, 0.013, 0.004, "badge-coop", TORSO_SKIN, yaw=0.35)
    _add_box(body, (0.093, 1.062, 0.105), 0.017, 0.004, 0.003, "shirt", TORSO_SKIN, yaw=0.35)


def add_arms_and_clipboard(body: Body) -> None:
    """Tailored black power-suit sleeves, crisp white shirt cuffs, white feathered wing-hands,
    a wooden Co-op rota clipboard in her left hand, and a sleek pen in her right hand."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Structured 80s shoulder pad cap
        _add_ellipsoid(body, tuple(sh), 0.050, 0.044, 0.048, "suit", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.045, 0.040, 0.036], "suit", u_arm, sides=8)

        cuff_p = el.lerp(wr, 0.88)
        _add_tube(body, [tuple(el), tuple(el.lerp(cuff_p, 0.5)), tuple(cuff_p)], [0.036, 0.033, 0.034], "suit", f_arm, sides=8)
        _add_tube(body, [tuple(cuff_p), tuple(wr)], [0.028, 0.027], "shirt", f_arm, sides=7)

        # Sleek white feathered hen hand
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(wr), tuple(palm)], [0.022, 0.024], "feather", hand_b, sides=7)
        _add_ellipsoid(body, tuple(palm), 0.026, 0.024, 0.030, "feather", hand_b, segs=7, rings=5)
        _add_tube(body, [tuple(palm), tuple(wr.lerp(ft, 0.90))], [0.018, 0.010], "feather-sh", hand_b, sides=6)

        # === WOODEN CO-OP ROTA CLIPBOARD held crisply in her LEFT hand (`side == "l"`) ===
        if side == "l":
            cb_c = palm + Vector((-0.038, 0.068, 0.032))
            # Wooden board angled slightly toward her / viewer
            _add_box(body, tuple(cb_c), 0.088, 0.118, 0.008, "clip-wood", hand_b, yaw=-0.28, pitch=-0.22)
            # Crisp white rota paper sheet
            _add_box(body, tuple(cb_c + Vector((-0.003, -0.004, 0.007))), 0.074, 0.096, 0.003, "clip-paper", hand_b, yaw=-0.28, pitch=-0.22)
            # Printed rota schedule lines on paper
            for dy_l, w_l in ((0.048, 0.052), (0.022, 0.056), (-0.004, 0.046), (-0.030, 0.054), (-0.056, 0.040)):
                _add_box(body, tuple(cb_c + Vector((-0.004, dy_l, 0.010 - dy_l * 0.22))), w_l, 0.004, 0.002, "clip-ink", hand_b, yaw=-0.28, pitch=-0.22)
            # Brushed steel spring clip at top of clipboard
            _add_box(body, tuple(cb_c + Vector((-0.004, 0.098, -0.010))), 0.034, 0.016, 0.010, "clip-metal", hand_b, yaw=-0.28, pitch=-0.22)

        # === SLEEK MANAGER PEN poised in her RIGHT hand (`side == "r"`) ===
        if side == "r":
            pen_dir = Vector((0.45, 0.65, 0.60)).normalized()
            p_a = palm - pen_dir * 0.055
            p_b = palm + pen_dir * 0.085
            _add_tube(body, [tuple(p_a), tuple(p_b)], [0.006, 0.006], "clip-ink", hand_b, sides=6)
            _add_tube(body, [tuple(p_b), tuple(p_b + pen_dir * 0.022)], [0.006, 0.002], "gold", hand_b, sides=6)


def add_legs_tail_and_shoes(body: Body) -> None:
    """Tailored straight-leg black suit trousers, polished dark pointed heels grounded flush at y=0,
    and a neat sleek white hen tail peeking below the coat vents."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)], [0.058, 0.050, 0.044], "suit", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), tuple(knee.lerp(ank, 0.5)), tuple(ank + Vector((0, -0.015, 0)))], [0.044, 0.040, 0.040], "suit", shin_b, sides=8)

        # Sharp pointed dark manager shoes grounded flush at y = 0.000
        bx = ank.x
        shoe_pts = [
            (bx - 0.034, 0.000, -0.048), (bx + 0.034, 0.000, -0.048),
            (bx - 0.038, 0.000, 0.052),  (bx + 0.038, 0.000, 0.052),
            (bx - 0.022, 0.000, 0.132),  (bx + 0.022, 0.000, 0.132),
            (bx, 0.000, 0.148),
            (bx - 0.032, 0.068, -0.042), (bx + 0.032, 0.068, -0.042),
            (bx - 0.034, 0.054, 0.048),  (bx + 0.034, 0.054, 0.048),
            (bx - 0.018, 0.036, 0.125),  (bx + 0.018, 0.036, 0.125),
            (bx, 0.030, 0.142),
        ]
        faces = body.hull(shoe_pts, "shoe", foot_b)
        for f in faces:
            f.smooth = True

    # Sleek crisp white hen tail peeking neatly beneath the tailored black jacket vents
    for tx, mat_t in ((-0.034, "feather-sh"), (0.0, "feather"), (0.034, "feather-sh")):
        _add_tube(body, [(tx * 0.3, 0.725, -0.095), (tx, 0.770, -0.215)], [0.022, 0.006], mat_t, "tail_1", sides=6)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("henny-lennox", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_hen_head_and_orange_crest(body)
    add_power_suit(body)
    add_arms_and_clipboard(body)
    add_legs_tail_and_shoes(body)

    body.finish("henny-lennox", rig.object)

    style = Style(stride=0.90, knee=0.88, waddle=2.0, head=(2.0, -2.5, 1.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Henny Lennox (#347), Co-op store manager hen.")
    build(args.out, args.previews)
