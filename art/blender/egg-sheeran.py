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
    "brows": "#8A4123",        # soft ginger brows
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
    """Round fluffy ginger chick head, messy Ed Sheeran ginger mop tuft, big chunky dark-rimmed
    glasses, sweet friendly eyes, and cheerful little beak."""
    # Round egg-shaped ginger chick head sitting cozily on shoulders
    head_rings = [
        _oval_ring(0.745, 0.112, 0.106, 0.008, n=14),
        _oval_ring(0.805, 0.148, 0.142, 0.012, n=14),
        _oval_ring(0.885, 0.162, 0.155, 0.012, n=14),
        _oval_ring(0.960, 0.152, 0.145, 0.008, n=14),
        _oval_ring(1.022, 0.118, 0.114, 0.004, n=14),
        _oval_ring(1.060, 0.068, 0.066, 0.000, n=14),
    ]
    _add_loft(body, head_rings, "ginger", "head")

    # Soft lighter-apricot fluffy cheek puffs
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.125, 0.855, 0.088), 0.044, 0.036, 0.038, "ginger-light", "head", segs=8, rings=5)

    # === MESSY TOUSLED GINGER CHICK MOP (reaching HEIGHT = 1.12!) ===
    mop_tufts = [
        # Scruffy forward fringe swoops & crown locks
        [(0.000, 1.045, 0.015), (-0.025, 1.105, 0.055), (-0.065, 1.070, 0.115)],
        [(0.015, 1.050, 0.010), (0.045, 1.115, 0.042), (0.088, 1.078, 0.102)],
        [(-0.015, 1.052, -0.010), (0.005, 1.118, 0.005), (0.018, 1.102, 0.075)],
        [(0.035, 1.040, -0.025), (0.088, 1.095, -0.022), (0.128, 1.042, 0.015)],
        [(-0.035, 1.040, -0.025), (-0.088, 1.095, -0.022), (-0.128, 1.042, 0.015)],
        [(0.000, 1.040, -0.040), (0.000, 1.088, -0.085), (0.000, 1.028, -0.125)],
        [(0.045, 1.025, -0.045), (0.092, 1.055, -0.085), (0.108, 0.990, -0.112)],
        [(-0.045, 1.025, -0.045), (-0.092, 1.055, -0.085), (-0.108, 0.990, -0.112)],
    ]
    for pts in mop_tufts:
        _add_tube(body, pts, [0.030, 0.026, 0.008], "ginger-mop", "head", sides=6)

    # === SWEET EYES + BIG CHUNKY DARK-FRAMED GLASSES ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.056, 0.902, 0.154
        _add_ellipsoid(body, (ex, ey, ez), 0.025, 0.027, 0.016, "eyes", "head", segs=9, rings=5, tilt_y=-sx * 0.22)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.011), 0.014, 0.015, 0.008, "pupils", "head", segs=8, rings=4, tilt_y=-sx * 0.22)
        _add_ellipsoid(body, (ex + sx * 0.006, ey + 0.007, ez + 0.016), 0.005, 0.005, 0.004, "eye-shine", "head", segs=5, rings=3)
        # Friendly earnest ginger brows
        _add_tube(body, [(sx * 0.026, 0.946, 0.162), (sx * 0.058, 0.952, 0.158), (sx * 0.092, 0.942, 0.140)], [0.005, 0.007, 0.005], "brows", "head", sides=5)

        # BIG chunky oversized rounded-square dark frames right around each eye!
        gx, gy, gz = sx * 0.058, 0.902, 0.174
        yaw_g = -sx * 0.16
        cyw, syw = math.cos(yaw_g), math.sin(yaw_g)
        frame_pts = []
        n_f = 12
        for i in range(n_f + 1):
            ang = 2.0 * math.pi * i / n_f
            # Squircle shape (Ed Sheeran's signature big dark glasses!)
            ca, sa = math.cos(ang), math.sin(ang)
            lx = 0.046 * math.copysign(abs(ca) ** 0.72, ca)
            ly = 0.042 * math.copysign(abs(sa) ** 0.72, sa)
            frame_pts.append((gx + lx * cyw, gy + ly, gz - lx * syw))
        _add_tube(body, frame_pts, [0.0075] * len(frame_pts), "glasses", "head", sides=6)

        # Temple arms going back into ginger fluff
        _add_tube(body, [(gx + sx * 0.045, gy + 0.010, gz - 0.008), (sx * 0.156, gy + 0.010, 0.035)], [0.006, 0.006], "glasses", "head", sides=5)

    # Chunky bridge connecting big glasses
    _add_tube(body, [(-0.014, 0.910, 0.178), (0.0, 0.912, 0.180), (0.014, 0.910, 0.178)], [0.0065, 0.0065, 0.0065], "glasses", "head", sides=5)

    # Small cheerful singing chick beak!
    _add_tube(body, [(0.0, 0.862, 0.156), (0.0, 0.858, 0.194), (0.0, 0.852, 0.214)], [0.022, 0.014, 0.004], "beak", "head", sides=7)
    _add_tube(body, [(0.0, 0.844, 0.154), (0.0, 0.838, 0.186), (0.0, 0.836, 0.200)], [0.017, 0.010, 0.003], "beak", "head", sides=7)


def add_round_body_tabard_and_guitar(body: Body) -> None:
    """Round egg-shaped body in a teal Co-op staff tabard with badge, short denim jeans, and
    a tiny acoustic folk guitar slung diagonally across his back on a woven strap."""
    # Round egg-shaped chick torso wearing the teal Co-op tabard!
    tab_levels = [
        (0.380, 0.152, 0.136, -0.006),
        (0.470, 0.172, 0.152, -0.002),
        (0.575, 0.176, 0.154, 0.002),
        (0.675, 0.160, 0.140, 0.005),
        (0.750, 0.118, 0.108, 0.008),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in tab_levels], "tabard", TORSO_SKIN)

    # Cream Co-op tabard hem trim + front pocket + name badge
    _add_loft(
        body,
        [_oval_ring(0.376, 0.155, 0.139, -0.006, n=14), _oval_ring(0.394, 0.156, 0.140, -0.006, n=14)],
        "tabard-trim",
        TORSO_SKIN,
    )
    _add_box(body, (0.072, 0.655, 0.140), 0.028, 0.015, 0.006, "tabard-trim", TORSO_SKIN, yaw=0.32)
    _add_box(body, (0.000, 0.458, 0.156), 0.068, 0.044, 0.010, "tabard-trim", TORSO_SKIN)

    # Woven cream guitar strap crossing diagonally over his left shoulder (+X) down to right hip (-X)!
    strap_front = [
        (0.088, 0.740, 0.098),
        (0.045, 0.640, 0.156),
        (-0.025, 0.525, 0.160),
        (-0.115, 0.435, 0.115),
        (-0.148, 0.415, 0.015),
    ]
    _add_tube(body, strap_front, [0.013] * len(strap_front), "tabard-trim", TORSO_SKIN, sides=6)

    # Pelvis in dark jeans below tabard hem
    pelvis_rings = [
        _oval_ring(0.305, 0.132, 0.116, -0.006, n=12),
        _oval_ring(0.382, 0.148, 0.132, -0.006, n=12),
    ]
    _add_loft(body, pelvis_rings, "jeans", TORSO_SKIN)

    # === TINY 3/4-SCALE ACOUSTIC FOLK GUITAR SLUNG DIAGONALLY ON HIS BACK (`skin="chest"`) ===
    # Anchored cleanly on his back (z = -0.175), tilted diagonally so headstock peeks jauntily over his left shoulder!
    gc = Vector((0.000, 0.565, -0.188))
    tilt = 0.56  # ~32 deg diagonal sling across his back
    ct, st = math.cos(tilt), math.sin(tilt)

    def _g(lx: float, ly: float, lz: float) -> Point:
        # Local guitar coords: lx = across bout, ly = along neck (up-left), lz = thickness (-Z away from back)
        rx = lx * ct - ly * st
        ry = lx * st + ly * ct
        return (gc.x + rx, gc.y + ry, gc.z + lz)

    # Lower bout + upper bout figure-8 acoustic body (cedar back/sides + warm spruce top facing -Z!)
    _add_ellipsoid(body, _g(0.0, -0.065, -0.024), 0.105, 0.098, 0.032, "guitar-wood", "chest", segs=10, rings=5, tilt_z=tilt)
    _add_ellipsoid(body, _g(0.0, 0.062, -0.024), 0.078, 0.074, 0.030, "guitar-wood", "chest", segs=10, rings=5, tilt_z=tilt)
    # Warm spruce soundboard face facing out (-Z)
    _add_ellipsoid(body, _g(0.0, -0.065, -0.048), 0.098, 0.090, 0.010, "guitar-top", "chest", segs=10, rings=4, tilt_z=tilt)
    _add_ellipsoid(body, _g(0.0, 0.062, -0.048), 0.072, 0.068, 0.010, "guitar-top", "chest", segs=10, rings=4, tilt_z=tilt)
    # Dark soundhole & bridge facing out (-Z)
    _add_ellipsoid(body, _g(0.0, 0.022, -0.056), 0.028, 0.028, 0.006, "guitar-dark", "chest", segs=8, rings=4, tilt_z=tilt)
    _add_box(body, _g(0.0, -0.078, -0.058), 0.036, 0.009, 0.006, "guitar-dark", "chest", roll=tilt)
    # Guitar neck & headstock peeking jauntily above his left shoulder!
    _add_box(body, _g(0.0, 0.210, -0.032), 0.017, 0.125, 0.014, "guitar-wood", "chest", roll=tilt)
    _add_box(body, _g(0.0, 0.205, -0.044), 0.014, 0.120, 0.005, "guitar-dark", "chest", roll=tilt)
    _add_box(body, _g(0.0, 0.360, -0.032), 0.026, 0.042, 0.012, "guitar-wood", "chest", roll=tilt)
    # Little tuning pegs on headstock
    for s_peg in (-1, 1):
        for py in (0.342, 0.362, 0.382):
            _add_ellipsoid(body, _g(s_peg * 0.032, py, -0.032), 0.006, 0.006, 0.006, "tin-metal", "chest", segs=5, rings=3)


def add_arms_and_bean_tin(body: Body) -> None:
    """Short casual grey T-shirt sleeves, fluffy ginger wing-arms, with his right wing holding a
    tin of Co-op baked beans ready to stack."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Casual short grey T-shirt sleeve
        _add_ellipsoid(body, tuple(sh), 0.044, 0.044, 0.042, "tee", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.72))], [0.042, 0.038], "tee", u_arm, sides=8)

        # Fluffy ginger chick wing-forearm & hand
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(sh.lerp(el, 0.68)), tuple(el), tuple(wr), tuple(palm)], [0.030, 0.028, 0.024, 0.025], "ginger", f_arm, sides=8)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.024, 0.032, "ginger-light", hand_b, segs=7, rings=5)

        # Single tin of Co-op baked beans held in his RIGHT wing-hand (`side == "r"`)!
        if side == "r":
            tc = palm + Vector((0.005, 0.025, 0.024))
            _add_tube(body, [tuple(tc - Vector((0, 0.042, 0))), tuple(tc + Vector((0, 0.042, 0)))], [0.030, 0.030], "tin-beans", hand_b, sides=10)
            _add_tube(body, [tuple(tc + Vector((0, 0.038, 0))), tuple(tc + Vector((0, 0.046, 0)))], [0.031, 0.031], "tin-metal", hand_b, sides=10)
            _add_tube(body, [tuple(tc - Vector((0, 0.046, 0))), tuple(tc - Vector((0, 0.038, 0)))], [0.031, 0.031], "tin-metal", hand_b, sides=10)


def add_legs_tail_and_crate(body: Body) -> None:
    """Short jeans legs, scuffed trainers grounded flush at y=0, fluffy ginger chick tail puff,
    and a Co-op supermarket crate brimming with labelled tins resting on the floor beside him."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.02, 0))), tuple(knee)], [0.058, 0.048], "jeans", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), tuple(ank + Vector((0, 0.008, 0)))], [0.048, 0.042], "jeans", shin_b, sides=8)

        # Scuffed dusk-brown trainers with cream soles flush at y = 0.000
        bx = ank.x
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
        faces = body.hull(upper_pts, "sneaker", foot_b)
        for f in faces:
            f.smooth = True

        sole_pts = [
            (bx - 0.042, 0.000, -0.044), (bx + 0.042, 0.000, -0.044),
            (bx - 0.046, 0.000, 0.052),  (bx + 0.046, 0.000, 0.052),
            (bx - 0.036, 0.000, 0.114),  (bx + 0.036, 0.000, 0.114),
            (bx, 0.000, 0.127),
            (bx - 0.041, 0.020, -0.043), (bx + 0.041, 0.020, -0.043),
            (bx - 0.045, 0.020, 0.052),  (bx + 0.045, 0.020, 0.052),
            (bx - 0.035, 0.020, 0.113),  (bx + 0.035, 0.020, 0.113),
            (bx, 0.020, 0.125),
        ]
        body.hull(sole_pts, "sole", foot_b)

    # Fluffy little ginger chick tail puff
    _add_ellipsoid(body, (0.0, 0.395, -0.165), 0.044, 0.036, 0.052, "ginger-light", "tail_1", segs=8, rings=5, tilt_x=0.35)

    # === CO-OP SUPERMARKET STOCKING CRATE OF TINS ON THE FLOOR BESIDE HIS RIGHT FOOT (`skin="root"`) ===
    cx, cz = -0.340, 0.105
    chx, chy, chz = 0.135, 0.088, 0.108
    # Solid crate floor flush at y = 0.000 + four crisp slatted crate walls!
    _add_box(body, (cx, 0.012, cz), chx, 0.012, chz, "crate", "root", yaw=0.14)
    # Front/back walls (2 horizontal slats each) & left/right walls + corner posts
    for sy in (0.055, 0.132):
        _add_box(body, (cx, sy, cz + chz - 0.010), chx, 0.024, 0.010, "crate", "root", yaw=0.14)
        _add_box(body, (cx, sy, cz - chz + 0.010), chx, 0.024, 0.010, "crate", "root", yaw=0.14)
        _add_box(body, (cx - chx + 0.010, sy, cz), 0.010, 0.024, chz, "crate", "root", yaw=0.14)
        _add_box(body, (cx + chx - 0.010, sy, cz), 0.010, 0.024, chz, "crate", "root", yaw=0.14)
    for sx_c in (-1, 1):
        for sz_c in (-1, 1):
            _add_box(body, (cx + sx_c * (chx - 0.012), chy, cz + sz_c * (chz - 0.012)), 0.014, chy, 0.014, "crate", "root", yaw=0.14)

    # 6 colourful supermarket tins stacked cleanly inside the crate (peeking proudly over the top rim!)
    tins = [
        (-0.072, -0.042, 0.118, "tin-beans"),
        (0.000, -0.042, 0.118, "tin-beans"),
        (0.072, -0.042, 0.118, "tin-soup"),
        (-0.072, 0.042, 0.118, "tin-corn"),
        (0.000, 0.042, 0.118, "tin-beans"),
        (0.072, 0.042, 0.118, "tin-soup"),
        # Second-tier bonus tins stacked on top!
        (-0.036, 0.000, 0.214, "tin-beans"),
        (0.040, -0.010, 0.214, "tin-corn"),
    ]
    for dx, dz, ty, mat in tins:
        tx_t = cx + dx * math.cos(0.14) + dz * math.sin(0.14)
        tz_t = cz - dx * math.sin(0.14) + dz * math.cos(0.14)
        _add_tube(body, [(tx_t, ty - 0.048, tz_t), (tx_t, ty + 0.048, tz_t)], [0.030, 0.030], mat, "root", sides=8)
        _add_tube(body, [(tx_t, ty + 0.045, tz_t), (tx_t, ty + 0.052, tz_t)], [0.031, 0.031], "tin-metal", "root", sides=8)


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
