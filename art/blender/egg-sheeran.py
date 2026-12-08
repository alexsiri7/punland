"""Egg Sheeran (#349), Co-op shelf-stacking ginger chick: a small round egg-shaped ginger chick
with a messy ginger feather mop, big dark-framed glasses, a teal Co-op staff tabard with
badge over a casual grey tee, worn sneakers, a tiny acoustic guitar slung diagonally across
his back on a woven strap, holding a tin of beans in his right wing-hand beside a Co-op
stocking crate brimming with labelled tins on the floor. About 1.12 m tall.

    blender -b --factory-startup --python art/blender/egg-sheeran.py -- \\
        --out frontend/public/models/characters/egg-sheeran.glb \\
        [--previews docs/screenshots/blender/egg-sheeran]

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
    "ginger": "#CE7942",       # warm muted ginger chick down
    "ginger-light": "#E2A168", # soft apricot-ginger cheeks & wing down
    "ginger-mop": "#B4592E",   # messy tousled Ed Sheeran ginger crown hair-tuft
    "beak": "#DCA54F",         # small cheerful golden-ochre chick beak
    "glasses": "#2C2629",      # big chunky dark tortoiseshell glasses frames
    "tabard": "#457D75",       # STYLE.md Spray teal family: Co-op staff tabard
    "tabard-trim": "#D9CDB4",  # cream Co-op tabard trim, badge & guitar strap
    "tee": "#4A4D58",          # casual charcoal-grey T-shirt sleeves
    "jeans": "#3A465C",        # short casual dark-blue jeans
    "sneaker": "#5A3C32",      # scuffed dusk-brown trainers
    "sole": "#DCD6C8",         # cream trainer soles
    "guitar-top": "#C8985A",   # warm spruce tiny acoustic guitar top
    "guitar-wood": "#8A5A34",  # STYLE.md Guitar wood: acoustic sides, back & neck
    "guitar-dark": "#262326",  # soundhole, fretboard & bridge
    "crate": "#3D5563",        # muted slate-blue supermarket plastic crate
    "tin-metal": "#B6B6C0",    # brushed tin can rims & lids
    "tin-beans": "#578E86",    # Co-op baked beans teal-blue tin labels
    "tin-soup": "#B85C46",     # tomato soup muted-red tin labels
    "tin-corn": "#C99A54",     # sweetcorn amber tin labels
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#18181E",       # friendly ink pupils
    "eye-shine": "#FFE3A0",    # sweet catchlight
    "eyelids": "#AE6031",      # warm ginger chick eyelids (face.ts)
    "brows": "#8A4123",        # soft ginger brows
    "mouth": "#2A1C1A",        # cheerful chick beak smile line (face.ts)
}

HEIGHT = 1.12

BIPED = Biped(
    spine=(
        (0.0, 0.360, -0.005),  # hips (small round chick!)
        (0.0, 0.500, 0.000),   # spine
        (0.0, 0.645, 0.005),   # chest
        (0.0, 0.760, 0.010),   # neck
        (0.0, 0.835, 0.012),   # head
        (0.0, HEIGHT, 0.000),  # crown (top of messy ginger tuft)
    ),
    arm=(
        (0.175, 0.665, 0.005),  # round chick shoulder
        (0.228, 0.545, 0.045),  # elbow
        (0.205, 0.495, 0.135),  # wrist (right hand holds a bean tin!)
        (0.185, 0.490, 0.185),  # wingtip
    ),
    leg=(
        (0.078, 0.350, 0.000),  # hip
        (0.084, 0.195, 0.012),  # knee
        (0.086, 0.062, -0.008), # ankle
        (0.086, 0.018, 0.108),  # sneaker toe
    ),
    back=(0.0, 0.620, -0.170),
    tail=((0.0, 0.380, -0.130), (0.0, 0.415, -0.205)),
    hand=(0.195, 0.492, 0.160),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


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


def add_chick_head_and_glasses(body: Body) -> None:
    """Sculpted faceted egg-shaped ginger chick head, layered tousled Ed Sheeran ginger mop,
    chunky dark-rimmed glasses, full face.ts materials (`eyelids`, `mouth`), and singing beak."""
    head_rings = [
        _oval_ring(0.745, 0.112, 0.106, 0.008, n=12),
        _oval_ring(0.805, 0.150, 0.144, 0.012, n=12),
        _oval_ring(0.885, 0.164, 0.156, 0.012, n=12),
        _oval_ring(0.960, 0.152, 0.145, 0.008, n=12),
        _oval_ring(1.022, 0.118, 0.114, 0.004, n=12),
        _oval_ring(1.060, 0.068, 0.066, 0.000, n=12),
    ]
    _add_loft(body, head_rings, "ginger", "head", smooth=False)

    # Soft lighter-apricot fluffy cheek puffs
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.125, 0.855, 0.088), 0.044, 0.036, 0.038, "ginger-light", "head", segs=7, rings=4, smooth=False)

    # === LAYERED MESSY TOUSLED GINGER CHICK MOP (reaching HEIGHT = 1.12) ===
    mop_tufts = [
        [(0.000, 1.045, 0.018), (-0.025, 1.108, 0.062), (-0.068, 1.062, 0.126)],
        [(0.015, 1.050, 0.014), (0.048, 1.116, 0.050), (0.092, 1.068, 0.112)],
        [(-0.015, 1.052, -0.008), (0.006, 1.118, 0.010), (0.016, 1.088, 0.105)],
        [(0.035, 1.040, -0.022), (0.094, 1.096, -0.018), (0.142, 1.032, 0.022)],
        [(-0.035, 1.040, -0.022), (-0.094, 1.096, -0.018), (-0.142, 1.032, 0.022)],
        [(0.000, 1.040, -0.038), (0.000, 1.092, -0.088), (0.000, 1.022, -0.132)],
        [(0.045, 1.025, -0.042), (0.098, 1.058, -0.085), (0.118, 0.985, -0.118)],
        [(-0.045, 1.025, -0.042), (-0.098, 1.058, -0.085), (-0.118, 0.985, -0.118)],
        # Extra tousled front fringe locks sweeping right above glasses
        [(-0.058, 1.035, 0.052), (-0.096, 1.042, 0.112), (-0.114, 0.992, 0.128)],
        [(0.058, 1.035, 0.052), (0.098, 1.044, 0.112), (0.116, 0.994, 0.128)],
    ]
    for pts in mop_tufts:
        _add_tube(body, pts, [0.032, 0.028, 0.007], "ginger-mop", "head", sides=5, smooth=False)

    # === SWEET EYES (`eyes`, `eyelids`, `pupils`, `eye-shine`, `brows`) + CHUNKY DARK GLASSES ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.056, 0.902, 0.154
        _add_ellipsoid(body, (ex, ey, ez), 0.025, 0.027, 0.016, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.22, smooth=False)
        _add_ellipsoid(body, (ex, ey + 0.015, ez + 0.005), 0.027, 0.011, 0.016, "eyelids", "head", segs=7, rings=4, tilt_y=-sx * 0.22, smooth=False)
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.001, ez + 0.011), 0.014, 0.015, 0.008, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.22, smooth=False)
        _add_ellipsoid(body, (ex + sx * 0.006, ey + 0.007, ez + 0.016), 0.005, 0.005, 0.004, "eye-shine", "head", segs=5, rings=3, smooth=False)
        _add_tube(body, [(sx * 0.026, 0.946, 0.162), (sx * 0.058, 0.952, 0.158), (sx * 0.092, 0.942, 0.140)], [0.005, 0.007, 0.005], "brows", "head", sides=5, smooth=False)

        gx, gy, gz = sx * 0.058, 0.902, 0.174
        yaw_g = -sx * 0.16
        cyw, syw = math.cos(yaw_g), math.sin(yaw_g)
        frame_pts = []
        n_f = 12
        for i in range(n_f + 1):
            ang = 2.0 * math.pi * i / n_f
            ca, sa = math.cos(ang), math.sin(ang)
            lx = 0.046 * math.copysign(abs(ca) ** 0.72, ca)
            ly = 0.042 * math.copysign(abs(sa) ** 0.72, sa)
            frame_pts.append((gx + lx * cyw, gy + ly, gz - lx * syw))
        _add_tube(body, frame_pts, [0.0075] * len(frame_pts), "glasses", "head", sides=5, smooth=False)
        _add_tube(body, [(gx + sx * 0.045, gy + 0.010, gz - 0.008), (sx * 0.156, gy + 0.010, 0.035)], [0.006, 0.006], "glasses", "head", sides=5, smooth=False)

    _add_tube(body, [(-0.014, 0.910, 0.178), (0.0, 0.912, 0.180), (0.014, 0.910, 0.178)], [0.0065, 0.0065, 0.0065], "glasses", "head", sides=5, smooth=False)

    # Small cheerful singing chick beak + dark `mouth` parting seam!
    _add_tube(body, [(0.0, 0.864, 0.156), (0.0, 0.860, 0.194), (0.0, 0.852, 0.216)], [0.023, 0.014, 0.004], "beak", "head", sides=6, smooth=False)
    _add_tube(body, [(0.0, 0.844, 0.154), (0.0, 0.838, 0.186), (0.0, 0.836, 0.200)], [0.017, 0.010, 0.003], "beak", "head", sides=6, smooth=False)
    _add_tube(
        body,
        [(-0.020, 0.851, 0.166), (-0.010, 0.846, 0.190), (0.0, 0.845, 0.202), (0.010, 0.846, 0.190), (0.020, 0.851, 0.166)],
        [0.0035, 0.004, 0.004, 0.004, 0.0035],
        "mouth",
        "head",
        sides=4,
        smooth=False,
    )


def add_round_body_tabard_and_guitar(body: Body) -> None:
    """Round egg-shaped body in a teal Co-op staff tabard with badge, short denim jeans, and
    a crisp figure-8 acoustic folk guitar mounted cleanly above his chick tail (zero clipping!)."""
    tab_levels = [
        (0.380, 0.150, 0.134, -0.006),
        (0.470, 0.172, 0.152, -0.002),
        (0.575, 0.178, 0.156, 0.002),
        (0.675, 0.160, 0.140, 0.005),
        (0.750, 0.118, 0.108, 0.008),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in tab_levels], "tabard", TORSO_SKIN, smooth=False)

    # Cream Co-op tabard hem trim + curved front pocket + collar piping + name badge
    _add_loft(body, [_oval_ring(0.376, 0.153, 0.137, -0.006, n=12), _oval_ring(0.394, 0.154, 0.138, -0.006, n=12)], "tabard-trim", TORSO_SKIN, smooth=False)
    _add_box(body, (0.072, 0.655, 0.142), 0.028, 0.015, 0.006, "tabard-trim", TORSO_SKIN, yaw=0.32)
    _add_box(body, (0.000, 0.458, 0.156), 0.068, 0.044, 0.009, "tabard-trim", TORSO_SKIN)

    # Woven cream guitar strap crossing cleanly over left shoulder (+X) to right hip (-X)
    strap_front = [
        (0.088, 0.742, 0.098),
        (0.045, 0.642, 0.156),
        (-0.025, 0.525, 0.160),
        (-0.112, 0.435, 0.116),
        (-0.148, 0.420, 0.015),
    ]
    _add_tube(body, strap_front, [0.013] * len(strap_front), "tabard-trim", TORSO_SKIN, sides=5, smooth=False)

    pelvis_rings = [
        _oval_ring(0.305, 0.132, 0.116, -0.006, n=12),
        _oval_ring(0.382, 0.148, 0.132, -0.006, n=12),
    ]
    _add_loft(body, pelvis_rings, "jeans", TORSO_SKIN, smooth=False)

    # === CRISP FIGURE-8 3/4-SCALE ACOUSTIC FOLK GUITAR SLUNG HIGH ON HIS BACK (clears tail completely!) ===
    gc = Vector((0.008, 0.618, -0.186))
    tilt = 0.56
    ct, st = math.cos(tilt), math.sin(tilt)

    def _g(lx: float, ly: float, lz: float) -> Point:
        rx = lx * ct - ly * st
        ry = lx * st + ly * ct
        return (gc.x + rx, gc.y + ry, gc.z + lz)

    # True figure-8 acoustic body silhouette (replaces overlapping round balls!)
    half_outline = [
        (0.000, -0.158), (0.056, -0.150), (0.096, -0.118), (0.106, -0.065),
        (0.088, -0.018), (0.064, 0.012),  # waist pinch
        (0.080, 0.056), (0.074, 0.102), (0.042, 0.132), (0.000, 0.138),
    ]
    full_outline = list(half_outline) + [(-x, y) for x, y in reversed(half_outline[1:-1])]
    g_back = [_g(x, y, 0.014) for x, y in full_outline]
    g_mid = [_g(x, y, -0.036) for x, y in full_outline]
    g_front = [_g(x * 0.96, y * 0.96, -0.044) for x, y in full_outline]
    _add_loft(body, [g_back, g_mid], "guitar-wood", "chest", cap_bottom=True, cap_top=False, smooth=False)
    _add_loft(body, [g_mid, g_front], "guitar-top", "chest", cap_bottom=False, cap_top=True, smooth=False)

    # Soundhole & bridge facing out (-Z)
    _add_ellipsoid(body, _g(0.0, 0.025, -0.048), 0.028, 0.028, 0.006, "guitar-dark", "chest", segs=8, rings=3, tilt_z=tilt, smooth=False)
    _add_box(body, _g(0.0, -0.076, -0.050), 0.038, 0.009, 0.006, "guitar-dark", "chest", roll=tilt)
    # Guitar neck, fretboard, strings & headstock peeking jauntily above his left shoulder
    _add_box(body, _g(0.0, 0.228, -0.026), 0.017, 0.118, 0.014, "guitar-wood", "chest", roll=tilt)
    _add_box(body, _g(0.0, 0.224, -0.038), 0.014, 0.114, 0.005, "guitar-dark", "chest", roll=tilt)
    _add_box(body, _g(0.0, 0.372, -0.026), 0.026, 0.042, 0.012, "guitar-wood", "chest", roll=tilt)
    for sx_st in (-0.008, 0.0, 0.008):
        _add_tube(body, [_g(sx_st * 1.6, -0.072, -0.053), _g(sx_st, 0.336, -0.044)], [0.002, 0.002], "tabard-trim", "chest", sides=4, smooth=False)
    for s_peg in (-1, 1):
        for py in (0.354, 0.374, 0.394):
            _add_ellipsoid(body, _g(s_peg * 0.032, py, -0.026), 0.006, 0.006, 0.006, "tin-metal", "chest", segs=5, rings=3, smooth=False)


def add_arms_and_bean_tin(body: Body) -> None:
    """Short casual grey T-shirt sleeves, sculpted ginger chick wing-hands (palm + thumb +
    3 feathered wing-fingers), right wing holding a tin of Co-op baked beans."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        sleeve_skin = blend((el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        _add_ellipsoid(body, tuple(sh), 0.046, 0.045, 0.044, "tee", sleeve_skin, segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.72))], [0.043, 0.039], "tee", sleeve_skin, sides=7, smooth=False)

        palm = wr.lerp(ft, 0.44)
        w_dir = (ft - wr).normalized()
        _add_tube(body, [tuple(sh.lerp(el, 0.68)), tuple(el), tuple(wr), tuple(palm)], [0.032, 0.029, 0.024, 0.024], "ginger", f_arm, sides=7, smooth=False)
        # Sculpted chick wing-hand: palm + thumb-pinion + 3 fanned primary wing-fingers!
        _add_ellipsoid(body, tuple(palm), 0.027, 0.022, 0.030, "ginger-light", hand_b, segs=7, rings=4, smooth=False)
        t0 = palm + Vector((-sx * 0.014, 0.010, 0.006))
        t1 = palm + Vector((-sx * 0.032, 0.024, 0.026))
        _add_tube(body, [tuple(t0), tuple(t1)], [0.010, 0.005], "ginger-light", hand_b, sides=5, smooth=False)
        for dy_f, flen in ((0.012, 0.92), (0.0, 1.05), (-0.012, 0.90)):
            f0 = palm + Vector((0, dy_f, 0.010))
            f1 = palm + w_dir * (0.044 * flen) + Vector((-sx * 0.006, dy_f, 0.014))
            _add_tube(body, [tuple(f0), tuple(f1)], [0.009, 0.0045], "ginger", hand_b, sides=5, smooth=False)

        # Single tin of Co-op baked beans held in his RIGHT wing-hand (`side == "r"`)
        if side == "r":
            tc = palm + Vector((0.006, 0.026, 0.026))
            _add_tube(body, [tuple(tc - Vector((0, 0.042, 0))), tuple(tc + Vector((0, 0.042, 0)))], [0.030, 0.030], "tin-beans", hand_b, sides=8, smooth=False)
            _add_tube(body, [tuple(tc + Vector((0, 0.038, 0))), tuple(tc + Vector((0, 0.046, 0)))], [0.031, 0.031], "tin-metal", hand_b, sides=8, smooth=False)
            _add_tube(body, [tuple(tc - Vector((0, 0.046, 0))), tuple(tc - Vector((0, 0.038, 0)))], [0.031, 0.031], "tin-metal", hand_b, sides=8, smooth=False)


def add_legs_tail_and_crate(body: Body) -> None:
    """Short tapered jeans with cuffs, sculpted dusk-brown sneakers (heel/arch/toe bumper/laces),
    fluffy chick tail puff clear of his back guitar, and Co-op crate clear of his sit/walk stride."""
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
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ank, 0.6)), tuple(ank + Vector((0, 0.018, 0)))],
            [0.058, 0.050, 0.046, 0.043, 0.045],
            "jeans",
            leg_skin,
            sides=7,
            smooth=False,
        )

        # Sculpted dusk-brown sneakers with separate heel/forefoot cream sole, rubber toe cap & laces!
        bx = ank.x
        body.hull([(bx + s * w, y, z) for y in (0.000, 0.022) for w, z in ((0.040, -0.046), (0.042, -0.006)) for s in (-1, 1)], "sole", foot_b)
        body.hull([(bx + s * w, y, z) for y in (0.000, 0.020) for w, z in ((0.043, 0.014), (0.046, 0.056), (0.036, 0.114), (0.014, 0.128)) for s in (-1, 1)], "sole", foot_b)
        body.hull([(bx + s * 0.038, y, z) for y in (0.010, 0.020) for z in (-0.010, 0.018) for s in (-1, 1)], "sole", foot_b)

        upper_pts = [
            (bx - 0.040, 0.018, -0.042), (bx + 0.040, 0.018, -0.042),
            (bx - 0.044, 0.018, 0.052),  (bx + 0.044, 0.018, 0.052),
            (bx - 0.034, 0.018, 0.112),  (bx + 0.034, 0.018, 0.112),
            (bx, 0.020, 0.124),
            (bx - 0.036, 0.068, -0.036), (bx + 0.036, 0.068, -0.036),
            (bx - 0.038, 0.058, 0.048),  (bx + 0.038, 0.058, 0.048),
            (bx - 0.026, 0.044, 0.104),  (bx + 0.026, 0.044, 0.104),
            (bx, 0.038, 0.118),
        ]
        body.hull(upper_pts, "sneaker", foot_b)
        # Cream rubber sneaker toe bumper & laces
        body.hull(
            [(bx + s * w, y, z) for (w, y, z) in ((0.038, 0.019, 0.088), (0.034, 0.019, 0.114), (0.012, 0.022, 0.126), (0.032, 0.048, 0.090), (0.024, 0.042, 0.108), (0.010, 0.038, 0.120)) for s in (-1, 1)],
            "sole",
            foot_b,
        )
        for ly, lz in ((0.064, 0.038), (0.056, 0.056), (0.048, 0.072)):
            _add_box(body, (bx, ly, lz), 0.016, 0.0035, 0.0035, "sole", foot_b)

    # Fluffy little ginger chick tail puff tucked cleanly BELOW the acoustic guitar (zero clipping!)
    _add_ellipsoid(body, (0.0, 0.365, -0.152), 0.042, 0.032, 0.044, "ginger-light", "tail_1", segs=7, rings=4, tilt_x=0.30, smooth=False)

    # === CO-OP SUPERMARKET STOCKING CRATE OF TINS (placed clear of sit & walk stride!) ===
    cx, cz = -0.395, 0.085
    chx, chy, chz = 0.135, 0.088, 0.108
    _add_box(body, (cx, 0.012, cz), chx, 0.012, chz, "crate", "root", yaw=0.14)
    for sy in (0.055, 0.132):
        _add_box(body, (cx, sy, cz + chz - 0.010), chx, 0.024, 0.010, "crate", "root", yaw=0.14)
        _add_box(body, (cx, sy, cz - chz + 0.010), chx, 0.024, 0.010, "crate", "root", yaw=0.14)
        _add_box(body, (cx - chx + 0.010, sy, cz), 0.010, 0.024, chz, "crate", "root", yaw=0.14)
        _add_box(body, (cx + chx - 0.010, sy, cz), 0.010, 0.024, chz, "crate", "root", yaw=0.14)
    for sx_c in (-1, 1):
        for sz_c in (-1, 1):
            _add_box(body, (cx + sx_c * (chx - 0.012), chy, cz + sz_c * (chz - 0.012)), 0.014, chy, 0.014, "crate", "root", yaw=0.14)

    tins = [
        (-0.072, -0.042, 0.118, "tin-beans"),
        (0.000, -0.042, 0.118, "tin-beans"),
        (0.072, -0.042, 0.118, "tin-soup"),
        (-0.072, 0.042, 0.118, "tin-corn"),
        (0.000, 0.042, 0.118, "tin-beans"),
        (0.072, 0.042, 0.118, "tin-soup"),
        (-0.036, 0.000, 0.214, "tin-beans"),
        (0.040, -0.010, 0.214, "tin-corn"),
    ]
    for dx, dz, ty, mat in tins:
        tx_t = cx + dx * math.cos(0.14) + dz * math.sin(0.14)
        tz_t = cz - dx * math.sin(0.14) + dz * math.cos(0.14)
        _add_tube(body, [(tx_t, ty - 0.048, tz_t), (tx_t, ty + 0.048, tz_t)], [0.030, 0.030], mat, "root", sides=8, smooth=False)
        _add_tube(body, [(tx_t, ty + 0.045, tz_t), (tx_t, ty + 0.052, tz_t)], [0.031, 0.031], "tin-metal", "root", sides=8, smooth=False)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("egg-sheeran", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_chick_head_and_glasses(body)
    add_round_body_tabard_and_guitar(body)
    add_arms_and_bean_tin(body)
    add_legs_tail_and_crate(body)

    body.finish("egg-sheeran", rig.object)

    style = Style(stride=0.80, knee=0.85, waddle=5.0, head=(3.0, -3.5, 3.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Egg Sheeran (#349), Co-op shelf-stacking ginger chick.")
    build(args.out, args.previews)
