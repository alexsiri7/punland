"""Henny Lennox (#347), Co-op store manager: a sleek warm-white hen with a razor-sharp swept
burnt-orange 80s feather crop crest, crisp golden beak, cool hooded executive eyes, a sharply
tailored 80s broad-shouldered black power suit with satin peak lapels over a crisp white shirt
and crimson power tie, a Co-op teal manager name badge on her lapel, sleek layered white tail
feathers, pointed dark executive heels, holding a bevelled wooden rota clipboard in her left
hand and a sleek fountain pen in her right. About 1.60 m tall.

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
    "suit-lapel": "#363844",   # subtle satin peak lapels, trouser crease & heel accent
    "shirt": "#EEEBE3",        # crisp white manager button-up shirt & cuffs
    "tie": "#8E363D",          # muted crimson-burgundy 80s power tie
    "badge-coop": "#4C877E",   # STYLE.md Spray teal family: Co-op manager badge
    "gold": "#C99A54",         # STYLE.md Lamp amber: tie pin, buttons & pen nib
    "clip-wood": "#8A5A34",    # STYLE.md Guitar wood: wooden clipboard
    "clip-paper": "#EAE5DA",   # white Co-op rota sheet on clipboard
    "clip-ink": "#484B58",     # printed rota lines & pen barrel
    "clip-metal": "#B4B3BE",   # brushed steel clipboard clip
    "shoe": "#1E1F26",         # polished dark leather pointed manager heels
    "eyes": "#EAE6DE",         # cool ivory sclera
    "pupils": "#181920",       # sharp focused ink pupils
    "eye-shine": "#FFE3A0",    # crisp catchlight
    "eyelids": "#CCC5B8",      # cool composed executive eyelids (`face.ts`)
    "brows": "#8C4828",        # sleek rust-brown arched manager brows
    "mouth": "#2A1C1A",        # crisp inner beak parting line (`face.ts`)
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
        (0.074, 0.705, 0.000),   # hip
        (0.078, 0.395, 0.014),   # knee
        (0.080, 0.085, -0.010),  # ankle
        (0.080, 0.018, 0.132),   # pointed manager shoe toe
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
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    vert_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    n = len(vert_rings[0])
    buckets: dict[str, list[bmesh.types.BMFace]] = {}
    all_faces: list[bmesh.types.BMFace] = []
    for ri, (r0, r1) in enumerate(zip(vert_rings[:-1], vert_rings[1:])):
        p_name = row_parts.get(ri, part) if row_parts else part
        bkt = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                bkt.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if cap_bottom and len(vert_rings[0]) >= 3:
        try:
            f = bm.faces.new(list(reversed(vert_rings[0])))
            buckets.setdefault(row_parts.get(0, part) if row_parts else part, []).append(f)
            all_faces.append(f)
        except ValueError:
            pass
    if cap_top and len(vert_rings[-1]) >= 3:
        try:
            f = bm.faces.new(list(vert_rings[-1]))
            buckets.setdefault(row_parts.get(len(vert_rings) - 2, part) if row_parts else part, []).append(f)
            all_faces.append(f)
        except ValueError:
            pass
    if all_faces:
        bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    for p_name, fl in buckets.items():
        _assign_part_and_skin(body, fl, p_name, skin, smooth=smooth, recalc_normals=False)
    return all_faces


def _add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    smooth: bool = True,
    rim_part: str | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    rows, cols = len(outer_grid), len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    main_faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            main_faces.append(bm.faces.new((vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c])))
            main_faces.append(bm.faces.new((vi[r][c + 1], vi[r][c], vi[r + 1][c], vi[r + 1][c + 1])))
    for c in range(cols - 1):
        rim_faces.append(bm.faces.new((vo[0][c + 1], vo[0][c], vi[0][c], vi[0][c + 1])))
        rim_faces.append(bm.faces.new((vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c])))
    for r in range(rows - 1):
        rim_faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
        rim_faces.append(bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1])))
    all_faces = main_faces + rim_faces
    bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    _assign_part_and_skin(body, main_faces, part, skin, smooth=smooth, recalc_normals=False)
    _assign_part_and_skin(body, rim_faces, rim_part or part, skin, smooth=False, recalc_normals=False)
    return all_faces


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
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    sides = min(sides, 10)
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
        ra, rb = rad if isinstance(rad, tuple) else (rad, rad)
        ring_pts = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            p = pt + ra * math.cos(ang) * nrm + rb * math.sin(ang) * binrm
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
    n = min(n, 16)
    return [
        (
            x_off + rx * math.cos(2.0 * math.pi * i / n),
            y,
            z_off + rz * math.sin(2.0 * math.pi * i / n),
        )
        for i in range(n)
    ]


def add_hen_head_and_orange_crest(body: Body) -> None:
    """Sleek warm-white hen head with angular cheekbones, sharp golden beak, cool hooded
    executive eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`), and an iconic
    swept-back 80s burnt-orange Annie Lennox feather crop crest."""
    # Slender poised white hen neck tapering gracefully into jaw
    neck_rings = [
        _oval_ring(1.172, 0.056, 0.052, 0.008, n=12),
        _oval_ring(1.236, 0.047, 0.046, 0.010, n=12),
        _oval_ring(1.298, 0.052, 0.054, 0.014, n=12),
    ]
    _add_loft(body, neck_rings, "feather", blend((1.18, "chest"), (1.23, "neck"), (1.29, "head"), soft=0.025))

    # Sculpted angular white hen skull with sleek cheek feather taper
    head_profile = [
        (1.296, 0.060, 0.068, 0.018),
        (1.338, 0.078, 0.088, 0.020),
        (1.384, 0.084, 0.092, 0.016),
        (1.430, 0.080, 0.088, 0.010),
        (1.468, 0.066, 0.074, 0.004),
        (1.494, 0.042, 0.048, 0.000),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=16) for y, rx, rz, zo in head_profile], "feather", "head")
    # Subtle sleek cheek feather contour hugging jaw back toward nape
    for sx in (1, -1):
        _add_tube(
            body,
            [(sx * 0.064, 1.344, 0.022), (sx * 0.076, 1.340, -0.012), (sx * 0.068, 1.336, -0.044)],
            [(0.014, 0.012), (0.012, 0.010), (0.004, 0.003)],
            "feather-sh",
            "head",
            sides=6,
        )

    # === RAZOR-SHARP SWEPT 80s BURNT-ORANGE ANNIE LENNOX FEATHER CROP CREST (HEIGHT = 1.60!) ===
    # Tapered sculptural burnt-orange crop base hugging the skull sides & nape
    crop_rings = [
        _oval_ring(1.428, 0.083, 0.088, 0.002, n=16),
        _oval_ring(1.458, 0.082, 0.088, -0.002, n=16),
        _oval_ring(1.490, 0.072, 0.080, -0.006, n=16),
        _oval_ring(1.514, 0.048, 0.056, -0.010, n=16),
    ]
    _add_loft(body, crop_rings, "crest", "head")

    # Swept-back dynamic layered flame-orange pompadour/crop blades (graceful 80s silhouette!)
    crop_blades = [
        # Central swept crest plumes peaking cleanly at HEIGHT = 1.60!
        ((0.000, 1.482, 0.056), (0.000, 1.548, 0.056), (0.000, 1.592, 0.022), (0.020, 0.014), "crest-tip"),
        ((0.000, 1.494, 0.020), (0.000, 1.564, 0.010), (0.000, HEIGHT, -0.028), (0.022, 0.016), "crest"),
        ((0.000, 1.488, -0.022), (0.000, 1.550, -0.044), (0.000, 1.576, -0.084), (0.020, 0.014), "crest-tip"),
        ((0.000, 1.464, -0.060), (0.000, 1.506, -0.092), (0.000, 1.516, -0.120), (0.018, 0.012), "crest"),
        # Layered side swept crop locks tapering sleekly along temples
        ((0.036, 1.476, 0.040), (0.050, 1.534, 0.034), (0.054, 1.566, 0.002), (0.018, 0.012), "crest"),
        ((-0.036, 1.476, 0.040), (-0.050, 1.534, 0.034), (-0.054, 1.566, 0.002), (0.018, 0.012), "crest"),
        ((0.052, 1.470, 0.002), (0.074, 1.524, -0.018), (0.078, 1.546, -0.054), (0.018, 0.012), "crest-tip"),
        ((-0.052, 1.470, 0.002), (-0.074, 1.524, -0.018), (-0.078, 1.546, -0.054), (0.018, 0.012), "crest-tip"),
        ((0.050, 1.448, -0.040), (0.070, 1.488, -0.074), (0.074, 1.500, -0.104), (0.016, 0.011), "crest"),
        ((-0.050, 1.448, -0.040), (-0.070, 1.488, -0.074), (-0.074, 1.500, -0.104), (0.016, 0.011), "crest"),
        # Sleek sideburn temple flicks framing forehead
        ((0.068, 1.442, 0.028), (0.080, 1.470, 0.004), (0.078, 1.482, -0.026), (0.013, 0.009), "crest"),
        ((-0.068, 1.442, 0.028), (-0.080, 1.470, 0.004), (-0.078, 1.482, -0.026), (0.013, 0.009), "crest"),
    ]
    for p0, p1, p2, (ra, rb), mat in crop_blades:
        _add_tube(body, [p0, p1, p2], [(ra, rb), (ra * 0.72, rb * 0.72), (0.003, 0.003)], mat, "head", sides=6)

    # === SHARP SCULPTED GOLDEN BEAK + `mouth` + NEAT CRIMSON WATTLES ===
    _add_tube(body, [(0.0, 1.364, 0.090), (0.0, 1.358, 0.144), (0.0, 1.346, 0.184)], [(0.022, 0.018), (0.013, 0.011), (0.003, 0.003)], "beak", "head", sides=7, smooth=False)
    _add_tube(body, [(0.0, 1.344, 0.088), (0.0, 1.339, 0.135), (0.0, 1.338, 0.164)], [(0.017, 0.012), (0.010, 0.008), (0.003, 0.003)], "beak", "head", sides=7, smooth=False)
    # Crisp dark beak parting line (`mouth` for face.ts!)
    _add_tube(body, [(-0.016, 1.349, 0.108), (0.0, 1.348, 0.152), (0.016, 1.349, 0.108)], [0.004, 0.005, 0.004], "mouth", "head", sides=5)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.013, 1.320, 0.098), 0.009, 0.016, 0.009, "wattle", "head", segs=6, rings=4)

    # === COOL COMPOSED EXECUTIVE EYES WITH SCULPTED HOODED `eyelids`! ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.388, 0.088
        yaw = -sx * 0.34
        yaw_r = -yaw
        tx_v = Vector((math.cos(yaw_r), 0.0, -math.sin(yaw_r)))
        up_v = Vector((0.0, 1.0, 0.0))
        fwd_v = Vector((math.sin(yaw_r), 0.0, math.cos(yaw_r)))
        eye_c = Vector((ex, ey, ez))

        _add_ellipsoid(body, (ex, ey, ez), 0.019, 0.020, 0.013, "eyes", "head", segs=10, rings=5, tilt_y=yaw)
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.001, ez + 0.009), 0.010, 0.011, 0.007, "pupils", "head", segs=8, rings=4, tilt_y=yaw)
        _add_ellipsoid(body, (ex - 0.003, ey + 0.004, ez + 0.0135), 0.0038, 0.0038, 0.0025, "eye-shine", "head", segs=6, rings=3)

        # Sleek angled executive upper eyelid sheet (`eyelids`!)
        lid_o, lid_i = [], []
        for rt in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in (-1.0, -0.5, 0.0, 0.5, 1.0):
                edge_y = 0.0085 - 0.0060 * (u * u) - 0.003 * (u * sx)
                top_y = 0.0220 - 0.0055 * (u * u)
                ly = edge_y + (top_y - edge_y) * rt
                lx = u * 0.021 * (1.0 - 0.12 * rt)
                r2 = (lx / 0.022) ** 2 + (ly / 0.023) ** 2
                lz = 0.0135 * math.sqrt(max(0.06, 1.0 - min(0.94, r2)))
                ro.append(tuple(eye_c + tx_v * lx + up_v * ly + fwd_v * (lz + 0.0028)))
                ri.append(tuple(eye_c + tx_v * lx + up_v * ly + fwd_v * (lz - 0.0020)))
            lid_o.append(ro)
            lid_i.append(ri)
        _add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Sharp arched cool executive brow
        brow_pts = [
            (sx * 0.020, 1.412, 0.095),
            (sx * 0.046, 1.422, 0.090),
            (sx * 0.072, 1.410, 0.072),
        ]
        _add_tube(body, brow_pts, [0.0045, 0.0062, 0.0038], "brows", "head", sides=5)


def add_power_suit(body: Body) -> None:
    """Razor-sharp 80s black tailored power suit with crisp angular padded shoulders, sleek
    hourglass waist, clean symmetrical peplum hem, satin peak lapels, white shirt, crimson
    power tie + gold tie-bar, double-breasted gold buttons, and teal Co-op manager badge."""
    # Crisp white dress shirt underneath V-front
    shirt_rings = [
        _oval_ring(0.840, 0.104, 0.080, 0.002, n=12),
        _oval_ring(0.980, 0.112, 0.084, 0.005, n=12),
        _oval_ring(1.115, 0.126, 0.090, 0.007, n=12),
        _oval_ring(1.186, 0.070, 0.062, 0.008, n=12),
    ]
    _add_loft(body, shirt_rings, "shirt", TORSO_SKIN)

    # Crisp folded white shirt collar wings + sculpted crimson 80s power tie + gold tie bar
    collar_skin = blend((1.13, "chest"), (1.19, "neck"), soft=0.025)
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.014, 1.190, 0.072),
                (sx * 0.062, 1.182, 0.074),
                (sx * 0.052, 1.142, 0.096),
                (sx * 0.018, 1.154, 0.096),
                (sx * 0.014, 1.186, 0.060),
                (sx * 0.052, 1.142, 0.082),
            ],
            "shirt",
            collar_skin,
        )
    _add_ellipsoid(body, (0.0, 1.168, 0.082), 0.014, 0.014, 0.010, "tie", TORSO_SKIN, segs=6, rings=4, smooth=False)
    _add_tube(
        body,
        [(0.0, 1.160, 0.086), (0.0, 1.060, 0.099), (0.0, 0.948, 0.094), (0.0, 0.892, 0.090)],
        [(0.011, 0.005), (0.016, 0.006), (0.020, 0.006), (0.005, 0.004)],
        "tie",
        TORSO_SKIN,
        sides=6,
        smooth=False,
    )
    _add_box(body, (0.0, 1.030, 0.106), 0.019, 0.004, 0.004, "gold", TORSO_SKIN)

    # Tailored black suit trouser pelvis
    pelvis_rings = [
        _oval_ring(0.625, 0.116, 0.090, -0.005, n=14),
        _oval_ring(0.720, 0.122, 0.094, -0.003, n=14),
        _oval_ring(0.835, 0.110, 0.084, 0.000, n=14),
    ]
    _add_loft(body, pelvis_rings, "suit", TORSO_SKIN)

    # === RAZOR-SHARP 80s TAILORED BLACK POWER SUIT JACKET ===
    # Clean symmetrical closed double-breasted waist & peplum hem, crisp open V above waist!
    bm = body.bm
    j_levels = [
        (0.648, 0.138, 0.106, -0.004, 10),   # crisp clean tailored coat hem (symmetrical!)
        (0.745, 0.130, 0.100, -0.002, 6),    # hip curve
        (0.880, 0.112, 0.088, 0.002, 4),     # sharply cinched 80s power waist
        (0.960, 0.124, 0.095, 0.005, 16),    # opening V-front
        (1.055, 0.146, 0.102, 0.006, 26),    # tailored chest
        (1.148, 0.174, 0.104, 0.005, 30),    # razor-sharp broad 80s padded power shoulders!
        (1.186, 0.088, 0.074, 0.004, 36),    # crisp collar base
    ]
    n_arc = 16
    outer_rows, inner_rows = [], []
    thk = 0.009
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

    # Sharp satin peak lapels (sculpted flat angular hulls!) + double-breasted gold buttons + welt pockets
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.012, 0.895, 0.094),
                (sx * 0.068, 1.035, 0.106),
                (sx * 0.118, 1.125, 0.100),  # sharp 80s peak lapel tip!
                (sx * 0.072, 1.182, 0.076),
                (sx * 0.012, 0.895, 0.082),
                (sx * 0.104, 1.120, 0.088),
            ],
            "suit-lapel",
            "chest",
        )
        # Double-breasted gold waist buttons (2 x 2)
        for by in (0.875, 0.798):
            _add_ellipsoid(body, (sx * 0.028, by, 0.096), 0.007, 0.007, 0.0045, "gold", TORSO_SKIN, segs=6, rings=4, smooth=False)
        # Angled jacket hip pocket flap
        _add_tube(body, [(sx * 0.054, 0.742, 0.096), (sx * 0.114, 0.752, 0.072)], [0.006, 0.006], "suit-lapel", TORSO_SKIN, sides=4, smooth=False)

    # Co-op store manager teal name badge pinned cleanly on left lapel (+X)
    _add_box(body, (0.094, 1.064, 0.104), 0.024, 0.013, 0.004, "badge-coop", "chest", yaw=0.32)
    _add_box(body, (0.095, 1.064, 0.107), 0.017, 0.004, 0.0025, "shirt", "chest", yaw=0.32)


def add_arms_and_clipboard(body: Body) -> None:
    """Crisp angular 80s padded shoulders flowing seamlessly into tailored sleeves, white French
    cuffs with gold cufflinks, sculpted feathered hen hands (thumb + curled fingers), bevelled
    wooden Co-op rota clipboard in her left hand, and sleek fountain pen in her right hand."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        arm_skin = blend((0.0, hand_b), (wr.y, f_arm), (el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        # Crisp flat-topped 80s structured shoulder pad (NO goofy puff-ball sticking up!)
        body.hull(
            [
                (sh.x - sx * 0.036, sh.y + 0.022, sh.z - 0.042),
                (sh.x + sx * 0.034, sh.y + 0.024, sh.z - 0.038),
                (sh.x - sx * 0.036, sh.y + 0.022, sh.z + 0.042),
                (sh.x + sx * 0.034, sh.y + 0.024, sh.z + 0.038),
                (sh.x - sx * 0.032, sh.y - 0.036, sh.z - 0.040),
                (sh.x + sx * 0.038, sh.y - 0.036, sh.z - 0.036),
                (sh.x - sx * 0.032, sh.y - 0.036, sh.z + 0.040),
                (sh.x + sx * 0.038, sh.y - 0.036, sh.z + 0.036),
            ],
            "suit",
            blend((sh.y - 0.03, u_arm), (sh.y + 0.02, "chest"), soft=0.03),
        )
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.043, 0.038, 0.035], "suit", arm_skin, sides=8, smooth=False)

        cuff_p = el.lerp(wr, 0.86)
        _add_tube(body, [tuple(el), tuple(el.lerp(cuff_p, 0.5)), tuple(cuff_p)], [0.035, 0.032, 0.033], "suit", arm_skin, sides=8, smooth=False)
        _add_tube(body, [tuple(cuff_p), tuple(wr)], [0.027, 0.026], "shirt", f_arm, sides=8, smooth=False)
        _add_ellipsoid(body, tuple(cuff_p + Vector((sx * 0.028, -0.004, 0.0))), 0.005, 0.005, 0.004, "gold", f_arm, segs=6, rings=3, smooth=False)

        # Sculpted sleek white feathered hen hand: tapered palm + opposable thumb + 4 graceful fingers!
        h_dir = (ft - wr).normalized()
        up_h = Vector((0.0, 1.0, 0.0))
        side_h = h_dir.cross(up_h).normalized()
        up_h = side_h.cross(h_dir).normalized()

        palm = wr + h_dir * 0.026
        _add_tube(body, [tuple(wr), tuple(palm), tuple(palm + h_dir * 0.020)], [(0.020, 0.016), (0.024, 0.017), (0.021, 0.014)], "feather", hand_b, sides=8)
        for lat, flen in ((-0.014, 0.034), (-0.005, 0.040), (0.005, 0.038), (0.014, 0.032)):
            f0 = palm + h_dir * 0.018 + side_h * (sx * lat)
            f1 = f0 + h_dir * (flen * 0.55) + up_h * 0.006
            f2 = f1 + h_dir * (flen * 0.45) - up_h * 0.010
            _add_tube(body, [tuple(f0), tuple(f1), tuple(f2)], [0.0062, 0.0050, 0.0032], "feather-sh", hand_b, sides=5)
        th0 = palm + h_dir * 0.004 - side_h * (sx * 0.018) + up_h * 0.008
        th1 = th0 + h_dir * 0.020 - side_h * (sx * 0.008) + up_h * 0.010
        _add_tube(body, [tuple(th0), tuple(th1)], [0.0072, 0.0046], "feather", hand_b, sides=5)

        # === BEVELLED WOODEN CO-OP ROTA CLIPBOARD held crisply in her LEFT hand (`side == "l"`) ===
        if side == "l":
            cb_c = palm + Vector((-0.036, 0.072, 0.028))
            _add_box(body, tuple(cb_c), 0.088, 0.118, 0.008, "clip-wood", hand_b, yaw=-0.26, pitch=-0.20)
            _add_box(body, tuple(cb_c + Vector((-0.003, -0.004, 0.007))), 0.074, 0.096, 0.003, "clip-paper", hand_b, yaw=-0.26, pitch=-0.20)
            # Teal Co-op header stripe + printed rota schedule lines
            _add_box(body, tuple(cb_c + Vector((-0.004, 0.068, 0.010 - 0.068 * 0.20))), 0.062, 0.009, 0.002, "badge-coop", hand_b, yaw=-0.26, pitch=-0.20)
            for dy_l, w_l in ((0.042, 0.054), (0.018, 0.058), (-0.006, 0.048), (-0.030, 0.055), (-0.054, 0.042)):
                _add_box(body, tuple(cb_c + Vector((-0.004, dy_l, 0.010 - dy_l * 0.20))), w_l, 0.0038, 0.002, "clip-ink", hand_b, yaw=-0.26, pitch=-0.20)
            # Sculpted brushed-steel spring clip & loop at top
            _add_box(body, tuple(cb_c + Vector((-0.004, 0.098, -0.008))), 0.036, 0.016, 0.010, "clip-metal", hand_b, yaw=-0.26, pitch=-0.20)
            _add_box(body, tuple(cb_c + Vector((-0.004, 0.112, -0.011))), 0.016, 0.010, 0.006, "clip-metal", hand_b, yaw=-0.26, pitch=-0.20)

        # === SLEEK MANAGER FOUNTAIN PEN poised in her RIGHT hand (`side == "r"`) ===
        if side == "r":
            pen_dir = Vector((0.45, 0.65, 0.60)).normalized()
            p_a = palm - pen_dir * 0.058
            p_b = palm + pen_dir * 0.084
            _add_tube(body, [tuple(p_a), tuple(p_b)], [0.0062, 0.0058], "clip-ink", hand_b, sides=6, smooth=False)
            _add_tube(body, [tuple(palm + pen_dir * 0.020), tuple(palm + pen_dir * 0.028)], [0.0072, 0.0072], "gold", hand_b, sides=6, smooth=False)
            _add_tube(body, [tuple(p_b), tuple(p_b + pen_dir * 0.024)], [0.0058, 0.0018], "gold", hand_b, sides=6, smooth=False)


def add_legs_tail_and_shoes(body: Body) -> None:
    """Tailored creased black suit trousers, sculpted pointed-toe executive heels grounded
    flush at y=0 (distinct heel block, arched sole & tapered vamp), and sleek layered white
    hen tail feathers emerging cleanly beneath the jacket vent."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"
        leg_skin = blend((0.0, foot_b), (ank.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        # Tailored pressed black suit trousers with sharp front/back crease
        leg_stations = [
            (hip.y + 0.020, hip.x, hip.z, 0.058, 0.062),
            (hip.y * 0.5 + knee.y * 0.5, (hip.x + knee.x) * 0.5, 0.006, 0.050, 0.054),
            (knee.y, knee.x, knee.z, 0.044, 0.048),
            (knee.y * 0.5 + ank.y * 0.5, ank.x, 0.002, 0.041, 0.044),
            (ank.y - 0.010, ank.x, ank.z + 0.002, 0.040, 0.044),
        ]
        t_rings = []
        for y, lx, zc, rx, rz in leg_stations:
            t_rings.append([
                (lx + rx * math.cos(2 * math.pi * i / 10), y, zc + rz * math.sin(2 * math.pi * i / 10) * (1.0 + 0.08 * math.sin(2 * math.pi * i / 10) ** 4))
                for i in range(10)
            ])
        _add_loft(body, t_rings, "suit", leg_skin)

        # SCULPTED POINTED-TOE EXECUTIVE HEELS grounded flush at y = 0.000!
        bx = ank.x
        # Block executive heel at back (y=0..0.036)
        _add_loft(
            body,
            [
                _oval_ring(0.000, 0.018, 0.022, -0.040, bx, n=8),
                _oval_ring(0.034, 0.026, 0.028, -0.036, bx, n=8),
            ],
            "suit-lapel",
            foot_b,
            smooth=False,
        )
        # Sleek forefoot outsole pad at front (y=0..0.014)
        sole_pts = [
            (bx - 0.036, 0.000, 0.026), (bx + 0.036, 0.000, 0.026),
            (bx - 0.034, 0.000, 0.088), (bx + 0.034, 0.000, 0.088),
            (bx - 0.014, 0.000, 0.144), (bx + 0.014, 0.000, 0.144),
            (bx, 0.000, 0.156),
            (bx - 0.035, 0.014, 0.026), (bx + 0.035, 0.014, 0.026),
            (bx - 0.033, 0.014, 0.088), (bx + 0.033, 0.014, 0.088),
            (bx, 0.014, 0.155),
        ]
        body.hull(sole_pts, "suit-lapel", foot_b)

        # Tapered pointed leather pump upper + sculpted vamp
        pump_pts = [
            (bx - 0.032, 0.032, -0.048), (bx + 0.032, 0.032, -0.048),
            (bx - 0.036, 0.014, 0.036),  (bx + 0.036, 0.014, 0.036),
            (bx - 0.030, 0.014, 0.098),  (bx + 0.030, 0.014, 0.098),
            (bx - 0.012, 0.014, 0.146),  (bx + 0.012, 0.014, 0.146),
            (bx, 0.016, 0.158),
            (bx - 0.031, 0.078, -0.042), (bx + 0.031, 0.078, -0.042),
            (bx - 0.033, 0.056, 0.036),  (bx + 0.033, 0.056, 0.036),
            (bx - 0.022, 0.042, 0.098),  (bx + 0.022, 0.042, 0.098),
            (bx, 0.028, 0.150),
        ]
        faces = body.hull(pump_pts, "shoe", foot_b)
        for f in faces:
            f.smooth = True

    # Sleek layered white hen tail feathers emerging cleanly from hips/tail_1 (never floating!)
    tail_skin = blend((0.72, "hips"), (0.76, "tail_1"), axis=1, soft=0.03)
    for tx, ty_up, tz_b, mat_t in (
        (0.000, 0.068, 0.215, "feather"),
        (-0.032, 0.052, 0.195, "feather-sh"),
        (0.032, 0.052, 0.195, "feather-sh"),
    ):
        _add_tube(
            body,
            [(tx * 0.2, 0.722, -0.075), (tx * 0.6, 0.722 + ty_up * 0.6, -0.075 - tz_b * 0.55), (tx, 0.722 + ty_up, -0.075 - tz_b)],
            [(0.020, 0.012), (0.018, 0.010), (0.004, 0.003)],
            mat_t,
            tail_skin,
            sides=6,
        )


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
