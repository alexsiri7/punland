"""Ozzy Owlsbourne (#341), Holding Pen heavy-metal owl perched on a speaker stack: a grey-brown
owl with a pale facial disc, hooked beak, iconic round purple-lensed silver-rimmed glasses,
long centre-parted dark-feathered metal mane with owl ear-tuft horns, a dramatic high-collared
black cape lined in dark plum with a silver gothic medallion, feathered wings, and owl talons
gripping the top of a vintage twin-cone rock speaker cabinet. About 1.62 m tall (including
speaker stack).

    blender -b --factory-startup --python art/blender/ozzy-owlsbourne.py -- \\
        --out frontend/public/models/characters/ozzy-owlsbourne.glb \\
        [--previews docs/screenshots/blender/ozzy-owlsbourne]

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
    "owl-main": "#70665F",      # muted dusk grey-brown owl plumage
    "owl-light": "#BEB2A5",     # soft cream-taupe facial disc & speckled belly
    "owl-dark": "#453E3B",      # deeper grey-brown wing bars & chest mottling
    "mane": "#24252E",          # long straight dark-ebony heavy-metal feather mane
    "mane-hi": "#393A48",       # subtle dusk-slate mane highlights
    "cape": "#21222A",          # Prince-of-Darkness charcoal-black cape
    "cape-lining": "#4D3049",   # muted dark-plum velvet cape inner lining
    "lens-purple": "#7E5E9B",   # iconic round purple-tinted Ozzy sunglasses (opaque toon)
    "silver": "#B5B4BF",        # thin round spectacle rims, chain, medallion & amp trim
    "beak": "#9C7E4E",          # muted dusk-ochre hooked owl beak & talons
    "cab-tolex": "#272830",     # speaker cabinet black tolex casing
    "cab-grille": "#3B3D48",    # woven dark speaker grille cloth
    "cab-cone": "#1B1C22",      # deep subwoofer speaker cones
    "cab-gold": "#C99A54",      # STYLE.md Lamp amber: amp faceplate & power indicator
    "eyes": "#EAE6DE",          # subtle nocturnal sclera peek
    "pupils": "#18181E",        # dark pupils
    "brows": "#25242B",         # brooding owl brows
}

SPEAKER_TOP = 0.560
HEIGHT = 1.62

BIPED = Biped(
    spine=(
        (0.0, SPEAKER_TOP + 0.280, -0.010),  # hips (perched above speaker!)
        (0.0, SPEAKER_TOP + 0.440, -0.004),  # spine
        (0.0, SPEAKER_TOP + 0.610, 0.004),   # chest
        (0.0, SPEAKER_TOP + 0.740, 0.010),   # neck
        (0.0, SPEAKER_TOP + 0.815, 0.014),   # head
        (0.0, HEIGHT, 0.000),                # crown (top of owl ear tufts)
    ),
    arm=(
        (0.185, SPEAKER_TOP + 0.630, 0.005),  # wing shoulder
        (0.270, SPEAKER_TOP + 0.480, 0.050),  # elbow flared slightly rockstar-style
        (0.240, SPEAKER_TOP + 0.420, 0.145),  # wing wrist
        (0.215, SPEAKER_TOP + 0.435, 0.210),  # wing-tip feathers
    ),
    leg=(
        (0.088, SPEAKER_TOP + 0.245, 0.000),  # owl hip
        (0.094, SPEAKER_TOP + 0.130, 0.018),  # knee
        (0.096, SPEAKER_TOP + 0.036, 0.012),  # ankle gripping speaker top
        (0.096, SPEAKER_TOP + 0.006, 0.095),  # front owl talons
    ),
    back=(0.0, SPEAKER_TOP + 0.580, -0.155),
    ears=((0.068, SPEAKER_TOP + 0.960, 0.000), (0.105, HEIGHT, -0.018)),
    tail=((0.0, SPEAKER_TOP + 0.250, -0.125), (0.0, SPEAKER_TOP + 0.115, -0.220)),
    hand=(0.228, SPEAKER_TOP + 0.428, 0.180),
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
    bevel: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = centre
    if bevel > 0.0:
        b = min(bevel, hx * 0.45, hy * 0.45, hz * 0.45)
        pts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    pts.append((cx + sx * (hx - b), cy + sy * hy, cz + sz * (hz - b)))
                    pts.append((cx + sx * hx, cy + sy * (hy - b), cz + sz * (hz - b)))
                    pts.append((cx + sx * (hx - b), cy + sy * (hy - b), cz + sz * hz))
        faces = body.hull(pts, part, skin)
        for f in faces:
            f.smooth = smooth
        return faces

    bm = body.bm
    corners = [
        bm.verts.new(blender((cx + sx * hx, cy + sy * hy, cz + sz * hz)))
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


def add_speaker_stack(body: Body) -> None:
    """Vintage Marshall-style twin-cone heavy-metal speaker cabinet grounded flush at y = 0.000
    rising to SPEAKER_TOP = 0.560 m (`skin='root'`)."""
    # Rubber cabinet feet sitting flush at y = 0.000
    for fx in (-0.215, 0.215):
        for fz in (-0.155, 0.135):
            _add_tube(body, [(fx, 0.000, fz), (fx, 0.022, fz)], [0.024, 0.024], "cab-cone", "root", sides=8)

    # Main black tolex speaker cabinet box (y = 0.020 .. 0.560)
    cab_y0, cab_y1 = 0.020, SPEAKER_TOP
    cab_cy = 0.5 * (cab_y0 + cab_y1)
    cab_hy = 0.5 * (cab_y1 - cab_y0)
    cab_hx, cab_hz = 0.260, 0.195
    cab_cz = -0.015
    _add_box(body, (0.0, cab_cy, cab_cz), cab_hx, cab_hy, cab_hz, "cab-tolex", "root", bevel=0.014, smooth=True)

    # Recessed dark-slate woven speaker grille cloth on front (+Z) face
    gz = cab_cz + cab_hz - 0.004
    _add_box(body, (0.0, cab_cy - 0.022, gz), cab_hx - 0.028, cab_hy - 0.062, 0.010, "cab-grille", "root")

    # Two chunky circular subwoofer speaker cones visible behind the grille!
    for sx in (-0.108, 0.108):
        for sy in (0.160, 0.365):
            _add_tube(body, [(sx, sy, gz + 0.002), (sx, sy, gz + 0.014)], [0.074, 0.068], "cab-cone", "root", sides=10)
            _add_ellipsoid(body, (sx, sy, gz + 0.015), 0.026, 0.026, 0.012, "cab-grille", "root", segs=8, rings=4)

    # Classic brushed-gold amp control strip across top-front of cabinet!
    strip_y = SPEAKER_TOP - 0.044
    _add_box(body, (0.0, strip_y, gz + 0.008), cab_hx - 0.026, 0.026, 0.008, "cab-gold", "root")
    # Control knobs + silver badge
    for kx in (-0.175, -0.125, -0.075, -0.025, 0.025, 0.075):
        _add_tube(body, [(kx, strip_y, gz + 0.014), (kx, strip_y, gz + 0.026)], [0.011, 0.010], "cab-cone", "root", sides=7)
    # Glowing amber power toggle & silver corner bumpers
    _add_box(body, (0.170, strip_y, gz + 0.018), 0.016, 0.012, 0.008, "lens-purple", "root")
    for cx_s in (-1, 1):
        for cy_p in (cab_y0 + 0.020, cab_y1 - 0.020):
            for cz_s in (-1, 1):
                _add_box(
                    body,
                    (cx_s * (cab_hx - 0.008), cy_p, cab_cz + cz_s * (cab_hz - 0.008)),
                    0.022,
                    0.022,
                    0.022,
                    "silver",
                    "root",
                )


def add_owl_head_glasses_and_mane(body: Body) -> None:
    """Broad grey-brown owl head with pale facial disc, hooked beak, iconic round purple-lensed
    Ozzy glasses, owl ear-tuft horns, and a long centre-parted dark-feathered metal mane."""
    y0 = SPEAKER_TOP
    # Broad rounded owl head sitting snugly on owl shoulders
    head_rings = [
        _oval_ring(y0 + 0.725, 0.118, 0.106, 0.010, n=14),
        _oval_ring(y0 + 0.785, 0.138, 0.122, 0.014, n=14),
        _oval_ring(y0 + 0.855, 0.145, 0.126, 0.012, n=14),
        _oval_ring(y0 + 0.925, 0.132, 0.116, 0.006, n=14),
        _oval_ring(y0 + 0.975, 0.095, 0.088, 0.000, n=14),
        _oval_ring(y0 + 1.005, 0.042, 0.040, -0.004, n=14),
    ]
    _add_loft(body, head_rings, "owl-main", "head")

    # Classic heart-shaped pale owl facial discs around both eyes
    for sx in (1, -1):
        _add_ellipsoid(
            body,
            (sx * 0.056, y0 + 0.852, 0.114),
            0.064,
            0.068,
            0.026,
            "owl-light",
            "head",
            segs=10,
            rings=5,
            tilt_y=-sx * 0.26,
        )

    # === ICONIC ROUND PURPLE-TINTED OZZY GLASSES (opaque purple lenses + silver circular rims) ===
    for sx in (1, -1):
        gx = sx * 0.056
        gy = y0 + 0.856
        gz = 0.146
        # Circular silver spectacle rim (ring tube around lens perimeter!)
        rim_pts = []
        n_rim = 12
        r_lens = 0.042
        yaw_g = -sx * 0.16
        cyw, syw = math.cos(yaw_g), math.sin(yaw_g)
        for i in range(n_rim + 1):
            ang = 2.0 * math.pi * i / n_rim
            lx = r_lens * math.cos(ang)
            ly = r_lens * math.sin(ang)
            rim_pts.append((gx + lx * cyw, gy + ly, gz - lx * syw))
        _add_tube(body, rim_pts, [0.0055] * len(rim_pts), "silver", "head", sides=5)

        # Round purple-tinted opaque glass disc inside the rim
        _add_ellipsoid(
            body,
            (gx, gy, gz - 0.002),
            r_lens - 0.003,
            r_lens - 0.003,
            0.007,
            "lens-purple",
            "head",
            segs=10,
            rings=5,
            tilt_y=yaw_g,
        )
        # Subtle brooding eyes peeking behind/over the glasses so `face.ts` finds eyes & pupils cleanly!
        _add_ellipsoid(body, (gx, gy + 0.005, gz - 0.018), 0.018, 0.018, 0.010, "eyes", "head", segs=8, rings=4)
        _add_ellipsoid(body, (gx, gy + 0.005, gz - 0.010), 0.009, 0.009, 0.006, "pupils", "head", segs=6, rings=4)

        # Thin silver temple arm sweeping back into the long dark feather mane
        _add_tube(
            body,
            [(gx + sx * r_lens * 0.96, gy + 0.006, gz - 0.005), (sx * 0.132, gy + 0.006, 0.035)],
            [0.004, 0.004],
            "silver",
            "head",
            sides=5,
        )
        # Heavy brooding owl brows peeking right over the round silver rims
        _add_tube(
            body,
            [(sx * 0.022, y0 + 0.904, 0.140), (sx * 0.058, y0 + 0.910, 0.136), (sx * 0.095, y0 + 0.900, 0.115)],
            [0.007, 0.009, 0.007],
            "brows",
            "head",
            sides=5,
        )

    # Silver nose bridge connecting the round purple glasses
    _add_tube(body, [(-0.018, y0 + 0.862, 0.150), (0.0, y0 + 0.868, 0.154), (0.018, y0 + 0.862, 0.150)], [0.0045, 0.0045, 0.0045], "silver", "head", sides=5)

    # Sharp hooked owl beak nestled neatly between the round lenses!
    beak_pts = [
        (0.0, y0 + 0.842, 0.128),
        (0.0, y0 + 0.822, 0.168),
        (0.0, y0 + 0.790, 0.162),
    ]
    _add_tube(body, beak_pts, [0.024, 0.014, 0.004], "beak", "head", sides=7)

    # === LONG DARK STRAIGHT HEAVY-METAL FEATHER MANE (centre-parted Ozzy curtains!) ===
    mane_skin = blend((y0 + 0.56, "chest"), (y0 + 0.78, "head"), soft=0.07)
    mane_strands = [
        # Front-side long straight dark locks framing his owl cheeks & purple glasses
        ([(0.012, y0 + 1.000, 0.038), (0.108, y0 + 0.940, 0.078), (0.155, y0 + 0.800, 0.070), (0.165, y0 + 0.610, 0.055), (0.148, y0 + 0.480, 0.045)],
         [0.032, 0.044, 0.046, 0.038, 0.014], "mane"),
        ([(-0.012, y0 + 1.000, 0.038), (-0.108, y0 + 0.940, 0.078), (-0.155, y0 + 0.800, 0.070), (-0.165, y0 + 0.610, 0.055), (-0.148, y0 + 0.480, 0.045)],
         [0.032, 0.044, 0.046, 0.038, 0.014], "mane"),
        # Mid-side cascading heavy-metal feather sheets
        ([(0.018, y0 + 1.002, 0.002), (0.132, y0 + 0.925, 0.008), (0.175, y0 + 0.760, -0.012), (0.178, y0 + 0.575, -0.025), (0.162, y0 + 0.455, -0.030)],
         [0.034, 0.046, 0.050, 0.042, 0.016], "mane-hi"),
        ([(-0.018, y0 + 1.002, 0.002), (-0.132, y0 + 0.925, 0.008), (-0.175, y0 + 0.760, -0.012), (-0.178, y0 + 0.575, -0.025), (-0.162, y0 + 0.455, -0.030)],
         [0.034, 0.046, 0.050, 0.042, 0.016], "mane-hi"),
        # Back-side & back-centre long dark mane draping over cape collar
        ([(0.015, y0 + 0.995, -0.035), (0.115, y0 + 0.905, -0.088), (0.142, y0 + 0.720, -0.128), (0.135, y0 + 0.525, -0.135)],
         [0.036, 0.050, 0.054, 0.024], "mane"),
        ([(-0.015, y0 + 0.995, -0.035), (-0.115, y0 + 0.905, -0.088), (-0.142, y0 + 0.720, -0.128), (-0.135, y0 + 0.525, -0.135)],
         [0.036, 0.050, 0.054, 0.024], "mane"),
        ([(0.000, y0 + 0.998, -0.042), (0.000, y0 + 0.895, -0.125), (0.000, y0 + 0.700, -0.152), (0.000, y0 + 0.505, -0.155)],
         [0.044, 0.058, 0.064, 0.028], "mane-hi"),
    ]
    for pts, rads, mat in mane_strands:
        _add_tube(body, pts, rads, mat, mane_skin, sides=7)

    # Pointed horned-owl ear tufts poking devilishly through the mane (rigged to ear_l / ear_r, reaching HEIGHT=1.62!)
    for side, sx in SIDES.items():
        ear_pts = [
            (sx * 0.068, y0 + 0.960, 0.005),
            (sx * 0.092, y0 + 1.018, -0.008),
            (sx * 0.112, HEIGHT, -0.022),
        ]
        _add_tube(body, ear_pts, [0.022, 0.015, 0.004], "owl-dark", f"ear_{side}", sides=6)


def add_owl_body_and_cape(body: Body) -> None:
    """Plump grey-brown owl torso with speckled cream belly, dramatic high-collared black metal
    cape lined in dark plum, silver chain clasp, and chunky heavy-metal medallion."""
    y0 = SPEAKER_TOP
    # Plump rounded nocturnal owl torso
    torso_levels = [
        (y0 + 0.175, 0.122, 0.108, -0.012),
        (y0 + 0.280, 0.168, 0.148, -0.006),
        (y0 + 0.430, 0.184, 0.158, 0.000),
        (y0 + 0.575, 0.176, 0.146, 0.004),
        (y0 + 0.695, 0.146, 0.122, 0.008),
        (y0 + 0.755, 0.116, 0.104, 0.010),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in torso_levels], "owl-main", TORSO_SKIN)

    # Pale mottled cream owl breast/belly front patch
    _add_ellipsoid(body, (0.0, y0 + 0.455, 0.098), 0.132, 0.215, 0.072, "owl-light", TORSO_SKIN, segs=10, rings=6)
    # Dark-brown owl chest mottling chevrons across pale belly
    for my, xs in ((y0 + 0.540, (-0.052, 0.0, 0.052)), (y0 + 0.450, (-0.072, -0.024, 0.024, 0.072)), (y0 + 0.365, (-0.052, 0.0, 0.052))):
        for mx in xs:
            _add_ellipsoid(body, (mx, my, 0.164 - abs(mx) * 0.24), 0.013, 0.008, 0.008, "owl-dark", TORSO_SKIN, segs=6, rings=3)

    # === DRAMATIC HIGH-COLLARED BLACK METAL CAPE (with dark-plum inner lining!) ===
    # Sweeps from a bold standing gothic collar behind his mane, wraps across shoulders, and drapes
    # dramatically down behind his owl body to hang over the back of the speaker stack!
    bm = body.bm
    cape_levels = [
        (y0 + 0.020, 0.265, 0.235, -0.045, 72),   # sweeping hem draping just above speaker top
        (y0 + 0.240, 0.242, 0.212, -0.032, 68),
        (y0 + 0.460, 0.222, 0.190, -0.018, 62),
        (y0 + 0.640, 0.206, 0.168, -0.008, 52),   # shoulder cape mantle
        (y0 + 0.735, 0.152, 0.132, -0.002, 46),   # cape neckline
        (y0 + 0.855, 0.178, 0.155, -0.018, 58),   # dramatic flared gothic high collar!
    ]
    n_arc = 12
    outer_rows, inner_rows = [], []
    thk = 0.012
    cape_skin = blend((y0 + 0.26, "hips"), (y0 + 0.46, "spine"), (y0 + 0.64, "chest"), (y0 + 0.78, "neck"), soft=0.07)
    for y, crx, crz, z_off, gap_deg in cape_levels:
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        o_row, i_row = [], []
        for i in range(n_arc + 1):
            ang = a_start + (i / n_arc) * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            o_row.append(bm.verts.new(blender((crx * sa, y, z_off + crz * ca))))
            i_row.append(bm.verts.new(blender(((crx - thk) * sa, y, z_off + (crz - thk) * ca))))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    outer_faces: list[bmesh.types.BMFace] = []
    inner_faces: list[bmesh.types.BMFace] = []
    for r in range(len(cape_levels) - 1):
        for i in range(n_arc):
            outer_faces.append(bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i])))
            inner_faces.append(bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1])))
    for i in range(n_arc):
        outer_faces.append(bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1])))
        outer_faces.append(bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i])))
    for r in range(len(cape_levels) - 1):
        outer_faces.append(bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0])))
        outer_faces.append(bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1])))
    _assign_part_and_skin(body, outer_faces, "cape", cape_skin, smooth=True)
    _assign_part_and_skin(body, inner_faces, "cape-lining", cape_skin, smooth=True)

    # Silver cape clasp chain across front neck + heavy-metal silver medallion/cross on chest!
    clasp_pts = [
        (-0.105, y0 + 0.720, 0.095),
        (-0.045, y0 + 0.695, 0.132),
        (0.000, y0 + 0.688, 0.142),
        (0.045, y0 + 0.695, 0.132),
        (0.105, y0 + 0.720, 0.095),
    ]
    _add_tube(body, clasp_pts, [0.008] * len(clasp_pts), "silver", TORSO_SKIN, sides=6)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.105, y0 + 0.720, 0.095), 0.016, 0.016, 0.010, "silver", TORSO_SKIN, segs=7, rings=4)
    # Chunky silver heavy-metal pendant necklace dangling over belly
    _add_tube(body, [(-0.065, y0 + 0.715, 0.125), (0.0, y0 + 0.600, 0.164), (0.065, y0 + 0.715, 0.125)], [0.005, 0.005, 0.005], "silver", TORSO_SKIN, sides=5)
    _add_box(body, (0.0, y0 + 0.562, 0.168), 0.010, 0.036, 0.006, "silver", TORSO_SKIN)
    _add_box(body, (0.0, y0 + 0.574, 0.168), 0.026, 0.010, 0.006, "silver", TORSO_SKIN)


def add_wings_tail_and_talons(body: Body) -> None:
    """Feathered grey-brown owl wings, stubby barred owl tail, and sharp ochre owl talons
    gripping the top of the speaker cabinet at y = SPEAKER_TOP."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Plump feathered owl wing shoulder & forearm
        _add_ellipsoid(body, tuple(sh), 0.056, 0.062, 0.058, "owl-main", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.052, 0.048, 0.044], "owl-main", u_arm, sides=8)
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.044, 0.038, 0.030, 0.028], "owl-dark", f_arm, sides=8)

        # Layered feathered owl primary wingtips
        w_dir = (ft - wr).normalized()
        for dy_f, sp, flen, mat_f in (
            (0.018, 0.014, 0.100, "owl-main"),
            (0.004, 0.004, 0.115, "owl-dark"),
            (-0.012, -0.008, 0.105, "owl-main"),
            (-0.026, -0.016, 0.088, "owl-dark"),
        ):
            fb = palm + Vector((sx * sp, dy_f * 0.4, 0.0))
            ftip = fb + w_dir * flen + Vector((0.0, dy_f, 0.0))
            _add_tube(body, [tuple(fb), tuple(fb.lerp(ftip, 0.55)), tuple(ftip)], [0.014, 0.013, 0.004], mat_f, hand_b, sides=6)

        # === OWL LEGS & PERCHED TALONS GRIPPING SPEAKER TOP ===
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Fluffy feathered owl leg breeches
        _add_tube(body, [tuple(hip + Vector((0, 0.03, 0))), tuple(knee)], [0.068, 0.052], "owl-main", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), tuple(ank)], [0.042, 0.024], "owl-light", shin_b, sides=8)

        # Three forward gripping ochre talons + one rear talon resting right on SPEAKER_TOP!
        for spread_x, toe_len in ((-0.028, 0.082), (0.000, 0.096), (0.028, 0.082)):
            t_pts = [
                (ank.x, ank.y - 0.012, ank.z + 0.005),
                (ank.x + spread_x * 0.6, SPEAKER_TOP + 0.014, ank.z + toe_len * 0.65),
                (ank.x + spread_x, SPEAKER_TOP + 0.006, ank.z + toe_len),
            ]
            _add_tube(body, t_pts, [0.012, 0.010, 0.004], "beak", foot_b, sides=6)
        # Rear perch talon
        _add_tube(
            body,
            [(ank.x, ank.y - 0.010, ank.z - 0.005), (ank.x, SPEAKER_TOP + 0.010, ank.z - 0.058)],
            [0.012, 0.005],
            "beak",
            foot_b,
            sides=6,
        )

    # Short barred grey-brown owl tail feathers peeking beneath the cape
    y0 = SPEAKER_TOP
    for tx, mat_t in ((-0.042, "owl-dark"), (0.0, "owl-main"), (0.042, "owl-dark")):
        _add_tube(
            body,
            [(tx * 0.4, y0 + 0.245, -0.115), (tx, y0 + 0.110, -0.215)],
            [0.026, 0.014],
            mat_t,
            "tail_1",
            sides=6,
        )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("ozzy-owlsbourne", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_speaker_stack(body)
    add_owl_head_glasses_and_mane(body)
    add_owl_body_and_cape(body)
    add_wings_tail_and_talons(body)

    body.finish("ozzy-owlsbourne", rig.object)

    style = Style(stride=0.65, knee=0.70, waddle=4.0, head=(6.0, -5.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Ozzy Owlsbourne (#341), Holding Pen heavy-metal owl on speaker stack.")
    build(args.out, args.previews)
