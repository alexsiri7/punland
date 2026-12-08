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
from lib.clips import PILOT_LEG, REST_ARMS, Style, clips, idle_pose, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "owl-main": "#70665F",      # muted dusk grey-brown owl plumage
    "owl-light": "#BEB2A5",     # soft cream-taupe facial disc & speckled belly
    "owl-dark": "#453E3B",      # deeper grey-brown wing bars, talons & chest mottling
    "mane": "#24252E",          # long straight dark-ebony heavy-metal feather mane
    "mane-hi": "#3D3F4F",       # subtle dusk-slate mane highlights
    "cape": "#21222A",          # Prince-of-Darkness charcoal-black cape
    "cape-lining": "#563352",   # muted dark-plum velvet cape inner lining
    "lens-purple": "#7E5E9B",   # iconic round purple-tinted Ozzy sunglasses
    "lens-glint": "#AE95C7",    # crisp pale-violet lens reflection facet
    "silver": "#B8B7C4",        # spectacle rims, chain, gothic cross & amp hardware
    "beak": "#A68652",          # muted dusk-ochre hooked owl beak & talons
    "cab-tolex": "#272830",     # speaker cabinet black tolex casing
    "cab-grille": "#3B3D48",    # woven dark speaker grille cloth
    "cab-cone": "#1B1C22",      # deep subwoofer speaker cones
    "cab-gold": "#C99A54",      # STYLE.md Lamp amber: amp faceplate
    "eyes": "#EAE6DE",          # subtle nocturnal sclera (face.ts)
    "pupils": "#18181E",        # dark pupils (face.ts)
    "eye-shine": "#FFE3A0",     # nocturnal catchlight (face.ts)
    "eyelids": "#59504B",       # brooding heavy owl lids (face.ts)
    "brows": "#25242B",         # brooding owl brows (face.ts)
    "mouth": "#2A1C1A",         # dark hooked beak parting line (face.ts)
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
        (0.275, SPEAKER_TOP + 0.480, 0.052),  # elbow flared rockstar-style
        (0.245, SPEAKER_TOP + 0.420, 0.148),  # wing wrist
        (0.220, SPEAKER_TOP + 0.435, 0.215),  # wing-tip feathers
    ),
    leg=(
        (0.088, SPEAKER_TOP + 0.245, 0.000),  # owl hip
        (0.094, SPEAKER_TOP + 0.130, 0.018),  # knee
        (0.096, SPEAKER_TOP + 0.036, 0.012),  # ankle gripping speaker top
        (0.096, SPEAKER_TOP + 0.006, 0.095),  # front owl talons
    ),
    back=(0.0, SPEAKER_TOP + 0.580, -0.155),
    ears=((0.068, SPEAKER_TOP + 0.960, 0.000), (0.112, HEIGHT, -0.020)),
    tail=((0.0, SPEAKER_TOP + 0.250, -0.125), (0.0, SPEAKER_TOP + 0.115, -0.220)),
    hand=(0.232, SPEAKER_TOP + 0.428, 0.182),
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
    n: int = 12,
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


def _add_mane_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thick: float,
    normal_hint: Point,
    part: str,
    skin: Skin,
) -> None:
    """Flat, tapered, angular heavy-metal hair/feather blade with stable outward normal (no twist!)."""
    vecs = [Vector(p) for p in spine]
    nh = Vector(normal_hint).normalized()
    rings: list[list[Point]] = []
    for idx, (pt, w) in enumerate(zip(vecs, widths)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[idx + 1] - vecs[idx - 1]).normalized()
        nrm = nh - tang * nh.dot(tang)
        if nrm.length < 1e-4:
            alt = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.85 else Vector((1.0, 0.0, 0.0))
            nrm = alt - tang * alt.dot(tang)
        nrm.normalize()
        side_dir = tang.cross(nrm).normalized()
        rings.append([
            tuple(pt - side_dir * w),
            tuple(pt - side_dir * (w * 0.45) + nrm * thick),
            tuple(pt + side_dir * (w * 0.45) + nrm * thick),
            tuple(pt + side_dir * w),
            tuple(pt + side_dir * (w * 0.45) - nrm * thick),
            tuple(pt - side_dir * (w * 0.45) - nrm * thick),
        ])
    _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=False)


def add_speaker_stack(body: Body) -> None:
    """Detailed vintage Marshall-style twin-cone heavy-metal speaker cabinet grounded flush at
    y = 0.000 rising to SPEAKER_TOP = 0.560 m (`skin='root'`), with bevelled tolex trim,
    recessed speaker cones, gold amp faceplate, side carry handles, and flush corner protectors."""
    for fx in (-0.215, 0.215):
        for fz in (-0.155, 0.135):
            _add_tube(body, [(fx, 0.000, fz), (fx, 0.022, fz)], [0.024, 0.022], "cab-cone", "root", sides=6, smooth=False)

    cab_y0, cab_y1 = 0.020, SPEAKER_TOP
    cab_cy = 0.5 * (cab_y0 + cab_y1)
    cab_hy = 0.5 * (cab_y1 - cab_y0)
    cab_hx, cab_hz = 0.260, 0.195
    cab_cz = -0.015
    _add_box(body, (0.0, cab_cy, cab_cz), cab_hx, cab_hy, cab_hz, "cab-tolex", "root", bevel=0.018, smooth=False)

    # Recessed dark-slate woven speaker grille cloth + silver piping frame on front (+Z)
    gz = cab_cz + cab_hz - 0.003
    _add_box(body, (0.0, cab_cy - 0.026, gz + 0.001), cab_hx - 0.020, cab_hy - 0.056, 0.006, "silver", "root")
    _add_box(body, (0.0, cab_cy - 0.026, gz + 0.004), cab_hx - 0.028, cab_hy - 0.064, 0.008, "cab-grille", "root")

    # Four chunky bevelled subwoofer speaker cones + central dust domes
    for sx in (-0.106, 0.106):
        for sy in (0.155, 0.358):
            _add_tube(body, [(sx, sy, gz + 0.006), (sx, sy, gz + 0.016)], [0.074, 0.064], "cab-cone", "root", sides=8, smooth=False)
            _add_ellipsoid(body, (sx, sy, gz + 0.016), 0.026, 0.026, 0.012, "cab-grille", "root", segs=7, rings=4, smooth=False)

    # Brushed-gold amp control strip across top-front of cabinet + knobs & toggle
    strip_y = SPEAKER_TOP - 0.044
    _add_box(body, (0.0, strip_y, gz + 0.008), cab_hx - 0.026, 0.028, 0.008, "cab-gold", "root")
    for kx in (-0.175, -0.125, -0.075, -0.025, 0.025, 0.075):
        _add_tube(body, [(kx, strip_y, gz + 0.014), (kx, strip_y, gz + 0.028)], [0.011, 0.009], "cab-cone", "root", sides=6, smooth=False)
    _add_box(body, (0.170, strip_y, gz + 0.018), 0.016, 0.012, 0.008, "lens-purple", "root")

    # Flush bevelled silver corner protectors (not protruding raw cubes!)
    for cx_s in (-1, 1):
        for cy_p in (cab_y0 + 0.018, cab_y1 - 0.018):
            for cz_s in (-1, 1):
                _add_box(
                    body,
                    (cx_s * (cab_hx - 0.014), cy_p, cab_cz + cz_s * (cab_hz - 0.014)),
                    0.020,
                    0.020,
                    0.020,
                    "silver",
                    "root",
                    bevel=0.008,
                )
    # Recessed side roadie carry handles!
    for sx in (-1, 1):
        _add_box(body, (sx * (cab_hx + 0.002), cab_cy + 0.030, cab_cz), 0.008, 0.046, 0.046, "cab-cone", "root")
        _add_tube(body, [(sx * (cab_hx + 0.010), cab_cy + 0.030, cab_cz - 0.032), (sx * (cab_hx + 0.010), cab_cy + 0.030, cab_cz + 0.032)], [0.007, 0.007], "silver", "root", sides=5, smooth=False)


def add_owl_head_glasses_and_mane(body: Body) -> None:
    """Angular grey-brown owl head with sculpted heart-shaped pale facial disc, prominent hooked
    beak with `mouth` line, iconic round purple Ozzy glasses with glint facets, full `face.ts`
    materials, long flat heavy-metal feather mane blades, and fierce horned-owl ear tufts."""
    y0 = SPEAKER_TOP
    head_rings = [
        _oval_ring(y0 + 0.725, 0.118, 0.106, 0.010, n=12),
        _oval_ring(y0 + 0.785, 0.140, 0.122, 0.014, n=12),
        _oval_ring(y0 + 0.855, 0.146, 0.126, 0.012, n=12),
        _oval_ring(y0 + 0.925, 0.132, 0.116, 0.006, n=12),
        _oval_ring(y0 + 0.975, 0.094, 0.088, 0.000, n=12),
        _oval_ring(y0 + 1.005, 0.042, 0.040, -0.004, n=12),
    ]
    _add_loft(body, head_rings, "owl-main", "head", smooth=False)

    # Sculpted heart-shaped pale owl facial disc + dark outer ruff rim!
    for sx in (1, -1):
        _add_ellipsoid(
            body,
            (sx * 0.056, y0 + 0.850, 0.114),
            0.068,
            0.072,
            0.024,
            "owl-light",
            "head",
            segs=8,
            rings=4,
            tilt_y=-sx * 0.26,
            smooth=False,
        )
        # Subtle dark facial-disc border arc framing the cheeks
        _add_tube(
            body,
            [
                (sx * 0.106, y0 + 0.892, 0.095),
                (sx * 0.118, y0 + 0.842, 0.098),
                (sx * 0.085, y0 + 0.788, 0.114),
                (sx * 0.028, y0 + 0.778, 0.126),
            ],
            [0.007, 0.009, 0.008, 0.006],
            "owl-dark",
            "head",
            sides=5,
            smooth=False,
        )

    # Iconic round purple-tinted Ozzy glasses + full face.ts materials behind/above rims
    for sx in (1, -1):
        gx, gy, gz = sx * 0.056, y0 + 0.858, 0.148
        r_lens = 0.042
        yaw_g = -sx * 0.16
        cyw, syw = math.cos(yaw_g), math.sin(yaw_g)
        rim_pts = [
            (gx + r_lens * math.cos(2.0 * math.pi * i / 12) * cyw, gy + r_lens * math.sin(2.0 * math.pi * i / 12), gz - r_lens * math.cos(2.0 * math.pi * i / 12) * syw)
            for i in range(13)
        ]
        _add_tube(body, rim_pts, [0.0055] * len(rim_pts), "silver", "head", sides=5, smooth=False)
        _add_ellipsoid(body, (gx, gy, gz - 0.002), r_lens - 0.003, r_lens - 0.003, 0.007, "lens-purple", "head", segs=8, rings=4, tilt_y=yaw_g, smooth=False)
        # Crisp upper-left lens highlight facet so the purple glasses pop!
        _add_ellipsoid(body, (gx - 0.012, gy + 0.012, gz + 0.005), 0.014, 0.007, 0.003, "lens-glint", "head", segs=5, rings=3, tilt_y=yaw_g, tilt_z=0.4, smooth=False)

        # Eyes, eyelids, pupils, eye-shine (face.ts contract)
        _add_ellipsoid(body, (gx, gy + 0.004, gz - 0.018), 0.018, 0.018, 0.010, "eyes", "head", segs=7, rings=4)
        _add_ellipsoid(body, (gx, gy + 0.012, gz - 0.014), 0.019, 0.010, 0.011, "eyelids", "head", segs=7, rings=3)
        _add_ellipsoid(body, (gx, gy + 0.004, gz - 0.010), 0.009, 0.009, 0.006, "pupils", "head", segs=6, rings=3)
        _add_ellipsoid(body, (gx - 0.004, gy + 0.008, gz - 0.006), 0.0035, 0.0035, 0.003, "eye-shine", "head", segs=5, rings=3)

        # Silver temple arm sweeping back into his dark metal mane
        _add_tube(body, [(gx + sx * r_lens * 0.96, gy + 0.006, gz - 0.005), (sx * 0.132, gy + 0.006, 0.035)], [0.004, 0.004], "silver", "head", sides=4, smooth=False)
        # Fierce brooding owl brows peeking right over the round silver rims (`brows` for face.ts!)
        _add_tube(
            body,
            [(sx * 0.018, y0 + 0.902, 0.144), (sx * 0.058, y0 + 0.914, 0.138), (sx * 0.098, y0 + 0.904, 0.114)],
            [0.008, 0.010, 0.007],
            "brows",
            "head",
            sides=5,
            smooth=False,
        )

    _add_tube(body, [(-0.018, y0 + 0.862, 0.152), (0.0, y0 + 0.868, 0.156), (0.018, y0 + 0.862, 0.152)], [0.0045, 0.0045, 0.0045], "silver", "head", sides=4, smooth=False)

    # Prominent angular hooked owl beak (upper curved raptor hook + lower beak + dark `mouth` line!)
    upper_beak_pts = [
        (-0.022, y0 + 0.844, 0.126), (0.022, y0 + 0.844, 0.126),
        (0.0, y0 + 0.860, 0.132),
        (-0.014, y0 + 0.822, 0.172), (0.014, y0 + 0.822, 0.172),
        (0.0, y0 + 0.834, 0.178),
        (0.0, y0 + 0.782, 0.174),  # sharp downward hooked tip!
    ]
    body.hull(upper_beak_pts, "beak", "head")
    lower_beak_pts = [
        (-0.016, y0 + 0.818, 0.128), (0.016, y0 + 0.818, 0.128),
        (-0.010, y0 + 0.802, 0.160), (0.010, y0 + 0.802, 0.160),
        (0.0, y0 + 0.810, 0.164),
    ]
    body.hull(lower_beak_pts, "beak", "head")
    # Dark beak parting line (`mouth` for face.ts!)
    _add_tube(body, [(-0.014, y0 + 0.818, 0.148), (0.0, y0 + 0.812, 0.164), (0.014, y0 + 0.818, 0.148)], [0.004, 0.0045, 0.004], "mouth", "head", sides=4, smooth=False)

    # === LONG DARK STRAIGHT HEAVY-METAL FEATHER MANE (layered flat angular blades, NO twist!) ===
    mane_skin = blend((y0 + 0.56, "chest"), (y0 + 0.78, "head"), soft=0.07)
    mane_blades = [
        # Front-side long straight dark locks framing his owl cheeks & purple glasses
        ([(0.018, y0 + 1.002, 0.042), (0.112, y0 + 0.942, 0.082), (0.158, y0 + 0.798, 0.074), (0.168, y0 + 0.605, 0.058), (0.146, y0 + 0.468, 0.048)],
         [0.030, 0.046, 0.050, 0.040, 0.012], (0.85, 0.15, 0.50), "mane"),
        ([(-0.018, y0 + 1.002, 0.042), (-0.112, y0 + 0.942, 0.082), (-0.158, y0 + 0.798, 0.074), (-0.168, y0 + 0.605, 0.058), (-0.146, y0 + 0.468, 0.048)],
         [0.030, 0.046, 0.050, 0.040, 0.012], (-0.85, 0.15, 0.50), "mane"),
        # Mid-side cascading heavy-metal feather sheets
        ([(0.022, y0 + 1.004, 0.002), (0.136, y0 + 0.925, 0.008), (0.178, y0 + 0.758, -0.012), (0.180, y0 + 0.570, -0.025), (0.160, y0 + 0.445, -0.030)],
         [0.034, 0.050, 0.054, 0.044, 0.014], (0.96, 0.15, 0.0), "mane-hi"),
        ([(-0.022, y0 + 1.004, 0.002), (-0.136, y0 + 0.925, 0.008), (-0.178, y0 + 0.758, -0.012), (-0.180, y0 + 0.570, -0.025), (-0.160, y0 + 0.445, -0.030)],
         [0.034, 0.050, 0.054, 0.044, 0.014], (-0.96, 0.15, 0.0), "mane-hi"),
        # Back-side & back-centre long dark mane draping over cape collar
        ([(0.020, y0 + 0.996, -0.036), (0.118, y0 + 0.905, -0.090), (0.145, y0 + 0.718, -0.130), (0.134, y0 + 0.515, -0.138)],
         [0.038, 0.054, 0.058, 0.020], (0.65, 0.15, -0.74), "mane"),
        ([(-0.020, y0 + 0.996, -0.036), (-0.118, y0 + 0.905, -0.090), (-0.145, y0 + 0.718, -0.130), (-0.134, y0 + 0.515, -0.138)],
         [0.038, 0.054, 0.058, 0.020], (-0.65, 0.15, -0.74), "mane"),
        ([(0.000, y0 + 0.998, -0.044), (0.000, y0 + 0.892, -0.128), (0.000, y0 + 0.695, -0.155), (0.000, y0 + 0.495, -0.158)],
         [0.046, 0.064, 0.070, 0.024], (0.0, 0.15, -0.98), "mane-hi"),
    ]
    for pts, widths, nrm, mat in mane_blades:
        _add_mane_blade(body, pts, widths, 0.011, nrm, mat, mane_skin)

    # Dramatic pointed horned-owl ear tufts poking devilishly through the mane (reaching HEIGHT=1.62!)
    for side, sx in SIDES.items():
        ear_pts = [
            (sx * 0.062, y0 + 0.955, 0.010),
            (sx * 0.095, y0 + 1.016, -0.006),
            (sx * 0.128, HEIGHT, -0.022),
        ]
        _add_tube(body, ear_pts, [0.026, 0.018, 0.004], "owl-dark", f"ear_{side}", sides=5, smooth=False)


def add_owl_body_and_cape(body: Body) -> None:
    """Angular grey-brown owl torso with flush speckled cream belly chevrons, dramatic gothic
    high-collared black metal cape lined in dark plum, silver chain clasp, and gothic cross."""
    y0 = SPEAKER_TOP
    torso_levels = [
        (y0 + 0.175, 0.122, 0.108, -0.012),
        (y0 + 0.280, 0.168, 0.148, -0.006),
        (y0 + 0.430, 0.184, 0.158, 0.000),
        (y0 + 0.575, 0.176, 0.146, 0.004),
        (y0 + 0.695, 0.146, 0.122, 0.008),
        (y0 + 0.755, 0.116, 0.104, 0.010),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in torso_levels], "owl-main", TORSO_SKIN, smooth=True)

    # Pale mottled cream owl breast/belly front patch
    _add_ellipsoid(body, (0.0, y0 + 0.455, 0.096), 0.132, 0.215, 0.068, "owl-light", TORSO_SKIN, segs=10, rings=6, smooth=True)
    # Flush V-shaped dark owl breast feather chevrons hugging the belly contour (no floating bumps!)
    for my, row_z, xs in (
        (y0 + 0.535, 0.154, (-0.052, 0.0, 0.052)),
        (y0 + 0.450, 0.162, (-0.072, -0.024, 0.024, 0.072)),
        (y0 + 0.365, 0.152, (-0.052, 0.0, 0.052)),
    ):
        for mx in xs:
            mz = row_z - (mx * mx) * 3.8
            _add_box(body, (mx, my, mz), 0.013, 0.006, 0.004, "owl-dark", TORSO_SKIN)

    # === DRAMATIC HIGH-COLLARED BLACK METAL CAPE (crisp faceted folds + peaked Dracula collar!) ===
    bm = body.bm
    cape_levels = [
        (y0 + 0.020, 0.270, 0.238, -0.045, 72, 0.045),  # pleated sweeping hem above speaker
        (y0 + 0.240, 0.244, 0.214, -0.032, 68, 0.030),
        (y0 + 0.460, 0.222, 0.190, -0.018, 62, 0.015),
        (y0 + 0.640, 0.206, 0.168, -0.008, 52, 0.000),  # shoulder cape mantle
        (y0 + 0.735, 0.152, 0.132, -0.002, 46, 0.000),  # cape neckline
        (y0 + 0.875, 0.192, 0.165, -0.020, 56, 0.000),  # dramatic flared gothic high collar!
    ]
    n_arc = 12
    outer_rows, inner_rows = [], []
    thk = 0.012
    cape_skin = blend((y0 + 0.26, "hips"), (y0 + 0.46, "spine"), (y0 + 0.64, "chest"), (y0 + 0.78, "neck"), soft=0.07)
    for y, crx, crz, z_off, gap_deg, flt in cape_levels:
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        o_row, i_row = [], []
        for i in range(n_arc + 1):
            ang = a_start + (i / n_arc) * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            fold = 1.0 + flt * math.cos(6 * ang) if flt else 1.0
            o_row.append(bm.verts.new(blender((crx * fold * sa, y, z_off + crz * fold * ca))))
            i_row.append(bm.verts.new(blender(((crx - thk) * fold * sa, y, z_off + (crz - thk) * fold * ca))))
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
    _assign_part_and_skin(body, outer_faces, "cape", cape_skin, smooth=False)
    _assign_part_and_skin(body, inner_faces, "cape-lining", cape_skin, smooth=False)

    # Silver cape clasp chain + faceted gothic cross medallion on chest
    clasp_pts = [
        (-0.108, y0 + 0.720, 0.095),
        (-0.045, y0 + 0.695, 0.132),
        (0.000, y0 + 0.688, 0.142),
        (0.045, y0 + 0.695, 0.132),
        (0.108, y0 + 0.720, 0.095),
    ]
    _add_tube(body, clasp_pts, [0.008] * len(clasp_pts), "silver", TORSO_SKIN, sides=5, smooth=False)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.108, y0 + 0.720, 0.095), 0.017, 0.017, 0.010, "silver", TORSO_SKIN, segs=6, rings=3, smooth=False)
    _add_tube(body, [(-0.068, y0 + 0.715, 0.125), (0.0, y0 + 0.600, 0.162), (0.068, y0 + 0.715, 0.125)], [0.005, 0.005, 0.005], "silver", TORSO_SKIN, sides=4, smooth=False)
    _add_box(body, (0.0, y0 + 0.562, 0.168), 0.011, 0.040, 0.006, "silver", TORSO_SKIN, bevel=0.002)
    _add_box(body, (0.0, y0 + 0.576, 0.168), 0.030, 0.011, 0.006, "silver", TORSO_SKIN, bevel=0.002)


def add_wings_tail_and_talons(body: Body) -> None:
    """Sculpted layered angular owl wings with primary feathers & alula thumb, barred owl tail,
    and sharp gripping ochre owl talons with dark claw tips resting cleanly on SPEAKER_TOP."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        _add_ellipsoid(body, tuple(sh), 0.056, 0.062, 0.058, "owl-main", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.052, 0.048, 0.044], "owl-main", u_arm, sides=7, smooth=False)
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.044, 0.038, 0.030, 0.028], "owl-dark", f_arm, sides=7, smooth=False)

        # Alula thumb feather + 5 sculpted layered angular owl primary wingtips!
        w_dir = (ft - wr).normalized()
        alula_b = wr.lerp(palm, 0.5) + Vector((-sx * 0.012, 0.018, 0.008))
        _add_tube(body, [tuple(alula_b), tuple(alula_b + w_dir * 0.052 + Vector((-sx * 0.012, 0.024, 0.0)))], [0.012, 0.004], "owl-light", hand_b, sides=4, smooth=False)
        for dy_f, sp, flen, mat_f in (
            (0.024, 0.016, 0.102, "owl-main"),
            (0.010, 0.008, 0.122, "owl-dark"),
            (-0.006, 0.000, 0.118, "owl-main"),
            (-0.022, -0.008, 0.104, "owl-dark"),
            (-0.036, -0.016, 0.082, "owl-main"),
        ):
            fb = palm + Vector((sx * sp, dy_f * 0.4, 0.0))
            ftip = fb + w_dir * flen + Vector((0.0, dy_f, 0.0))
            _add_tube(body, [tuple(fb), tuple(fb.lerp(ftip, 0.55)), tuple(ftip)], [0.014, 0.013, 0.003], mat_f, hand_b, sides=5, smooth=False)

        # Owl leg breeches & sharp gripping talons with dark hooked claws on SPEAKER_TOP
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.03, 0))), tuple(knee)], [0.068, 0.052], "owl-main", thigh_b, sides=7, smooth=False)
        _add_tube(body, [tuple(knee), tuple(ank)], [0.042, 0.024], "owl-light", shin_b, sides=7, smooth=False)

        for spread_x, toe_len in ((-0.030, 0.084), (0.000, 0.098), (0.030, 0.084)):
            t_mid = (ank.x + spread_x * 0.65, SPEAKER_TOP + 0.016, ank.z + toe_len * 0.65)
            t_tip = (ank.x + spread_x, SPEAKER_TOP + 0.008, ank.z + toe_len)
            _add_tube(body, [(ank.x, ank.y - 0.012, ank.z + 0.005), t_mid, t_tip], [0.013, 0.011, 0.006], "beak", foot_b, sides=5, smooth=False)
            # Sharp dark raptor claw tip gripping the speaker top!
            _add_tube(body, [t_tip, (t_tip[0], SPEAKER_TOP + 0.001, t_tip[2] + 0.016)], [0.006, 0.002], "owl-dark", foot_b, sides=4, smooth=False)
        _add_tube(body, [(ank.x, ank.y - 0.010, ank.z - 0.005), (ank.x, SPEAKER_TOP + 0.010, ank.z - 0.058)], [0.012, 0.005], "beak", foot_b, sides=5, smooth=False)

    # Barred grey-brown owl tail feathers peeking beneath the cape
    y0 = SPEAKER_TOP
    for tx, mat_t in ((-0.044, "owl-dark"), (0.0, "owl-main"), (0.044, "owl-dark")):
        _add_tube(body, [(tx * 0.4, y0 + 0.245, -0.115), (tx, y0 + 0.110, -0.215)], [0.026, 0.014], mat_t, "tail_1", sides=5, smooth=False)


def _perched_speaker_sit_clips(rig, style: Style) -> None:
    """Keep all 47 clip names (`sit`, `sit_down`, `stand_up`) with Ozzy hunkered broodily on his
    speaker stack, talons staying firmly planted on SPEAKER_TOP."""
    k = BIPED.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    rest = idle_pose(k, style)
    hunkered = {
        **REST_ARMS,
        "hips": {"move": (0.0, -0.022, 0.0), "turn": (4, 0, 0)},
        "thigh_l": {"turn": (-14, 0, 0)},
        "shin_l": {"turn": (22, 0, 0)},
        "foot_l": {"turn": (-8, 0, 0)},
        "thigh_r": {"turn": (-14, 0, 0)},
        "shin_r": {"turn": (22, 0, 0)},
        "foot_r": {"turn": (-8, 0, 0)},
        "spine": {"turn": (4, 0, 0)},
        "chest": {"turn": (4, 0, 0)},
        "upper_arm_l": {"turn": (6, 0, 10)},
        "upper_arm_r": {"turn": (6, 0, -10)},
        "forearm_l": {"turn": (-18, 0, 0)},
        "forearm_r": {"turn": (-18, 0, 0)},
    }
    first = {**hunkered, "head": {"turn": (hx + 2, hy, hz)}}
    mid = {**hunkered, "hips": {"move": (0.0, -0.011, 0.0), "turn": (2, 0, 0)}, "head": {"turn": (hx, hy, hz)}}
    rig.clip("sit_down", {0: rest, 10: mid, 20: first})
    rig.clip("stand_up", {0: first, 8: mid, 18: rest})
    rig.clip(
        "sit",
        {
            0: first,
            30: {**hunkered, "chest": {"turn": (2, 3, 0)}, "head": {"turn": (hx + 4, hy + 10, hz + 3)}, "ear_r": {"turn": (0, 0, -8)}},
            60: {**hunkered, "chest": {"turn": (5, -3, 0)}, "head": {"turn": (hx, hy - 9, hz - 3)}, "ear_l": {"turn": (0, 0, 8)}},
            96: first,
        },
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

    style = Style(stride=0.45, knee=0.55, waddle=3.0, head=(6.0, -5.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    _perched_speaker_sit_clips(rig, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Ozzy Owlsbourne (#341), Holding Pen heavy-metal owl on speaker stack.")
    build(args.out, args.previews)
