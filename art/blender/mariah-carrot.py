"""Mariah Carrot (#338), Holding Pen crowd diva: a tall muted-orange carrot with subtle root
ridges, an enormous sculpted green leafy top styled into a voluminous 90s blow-dry wave,
glamorous winged lashes and ruby lips, a floor-length sparkly wine-crimson mermaid gown
studded with gold and diamond sequins, opera gloves, gold heels, and her own glittering
gold-and-silver stage microphone held ready for her whistle register. About 1.70 m tall.

    blender -b --factory-startup --python art/blender/mariah-carrot.py -- \\
        --out frontend/public/models/characters/mariah-carrot.glb \\
        [--previews docs/screenshots/blender/mariah-carrot]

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
    "carrot": "#C96A3B",       # rich muted dusk-orange carrot
    "carrot-ring": "#9A4A28",  # recessed carrot root growth rings
    "leaf-main": "#3E5E44",    # STYLE.md Leaf: voluminous green blow-dry frond waves
    "leaf-light": "#61845C",   # highlighted outer blow-dry frond curls
    "leaf-dark": "#29402E",    # deep underside frond shadows
    "gown": "#7E3242",         # deep dusk wine-crimson mermaid diva gown
    "gown-trim": "#A34A5B",    # satin sweetheart neckline & mermaid flare lining
    "glove": "#5B2533",        # long dark-plum satin diva opera gloves
    "gold": "#D9B468",         # STYLE.md Sign gold: waist sash, earrings, mic body & heels
    "sparkle": "#F0ECE2",      # gleaming crystal/diamond gown sequins & mic band
    "mic-mesh": "#B9B8C2",     # silver microphone grille head
    "shoe-sole": "#26272E",    # dark heel sole
    "eyes": "#EAE6DE",         # warm ivory sclera (face.ts)
    "pupils": "#1A1820",       # deep ink pupils (face.ts)
    "eye-shine": "#FFE3A0",    # warm stage catchlight (face.ts)
    "eyelids": "#9C6E49",      # warm golden-bronze diva eyeshadow lid (face.ts)
    "brows": "#2E211E",        # high arched diva brows (face.ts)
    "lashes": "#1A171C",       # sweeping winged eyeliner/lashes (separate from brows!)
    "mouth": "#B23542",        # glossy ruby diva lips (face.ts)
}

HEIGHT = 1.70

BIPED = Biped(
    spine=(
        (0.0, 0.720, -0.005),  # hips (mermaid gown curve)
        (0.0, 0.900, 0.000),   # spine (cinched sequined waist)
        (0.0, 1.090, 0.005),   # chest (sweetheart bodice)
        (0.0, 1.240, 0.008),   # neck (upper carrot taper)
        (0.0, 1.320, 0.010),   # head (carrot face)
        (0.0, HEIGHT, -0.010), # crown (top of leafy green blow-dry)
    ),
    arm=(
        (0.130, 1.138, 0.005),  # shoulder
        (0.215, 0.985, 0.060),  # diva elbow lifted gracefully out
        (0.195, 1.095, 0.185),  # wrist raised out in front (mic stays clear of chest in talk!)
        (0.165, 1.142, 0.232),  # fingertip
    ),
    leg=(
        (0.068, 0.700, 0.000),  # hip inside mermaid gown
        (0.072, 0.390, 0.012),  # knee
        (0.072, 0.075, -0.008), # ankle
        (0.072, 0.016, 0.118),  # stiletto toe
    ),
    back=(0.0, 1.070, -0.120),
    hand=(0.180, 1.120, 0.210),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)


def _smoothstep(edge0: float, edge1: float, val: float) -> float:
    t = max(0.0, min(1.0, (val - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def gown_skin(p: Vector) -> dict[str, float]:
    """Smooth mermaid gown skinning so walking and sitting move the skirt cleanly with the legs
    without bare knees ever poking through the front of the dress."""
    y = p.y
    if y >= 0.700:
        return TORSO_SKIN(p)
    # Blend from hips -> thighs -> shins smoothly down the mermaid skirt!
    thigh_t = _smoothstep(0.700, 0.440, y)
    shin_t = _smoothstep(0.410, 0.180, y)
    side_l = _smoothstep(-0.085, 0.085, p.x)
    side_r = 1.0 - side_l
    hip_w = 1.0 - 0.88 * thigh_t
    leg_w = 0.88 * thigh_t
    th_w = leg_w * (1.0 - 0.65 * shin_t)
    sh_w = leg_w * (0.65 * shin_t)
    weights: dict[str, float] = {}
    if hip_w > 1e-4:
        weights["hips"] = hip_w
    if side_l > 1e-4:
        if th_w > 1e-4:
            weights["thigh_l"] = th_w * side_l
        if sh_w > 1e-4:
            weights["shin_l"] = sh_w * side_l
    if side_r > 1e-4:
        if th_w > 1e-4:
            weights["thigh_r"] = th_w * side_r
        if sh_w > 1e-4:
            weights["shin_r"] = sh_w * side_r
    return weights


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
    n: int = 12,
    pleat: float = 0.0,
    pleat_freq: int = 7,
) -> list[Point]:
    n = min(n, 14)
    pts: list[Point] = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        s = 1.0 + pleat * math.cos(pleat_freq * ang) if pleat else 1.0
        pts.append((x_off + rx * s * math.cos(ang), y, z_off + rz * s * math.sin(ang)))
    return pts


def _add_frond_wave(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thick: float,
    normal_hint: Point,
    part: str,
    skin: Skin,
) -> None:
    """Angular feathered leafy carrot-frond wave blade for Mariah's voluminous 90s blow-dry."""
    pts = [Vector(p) for p in spine]
    nh = Vector(normal_hint).normalized()
    rings: list[list[Point]] = []
    for idx, (pt, w) in enumerate(zip(pts, widths)):
        if idx == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[idx + 1] - pts[idx - 1]).normalized()
        n_vec = nh - t_vec * nh.dot(t_vec)
        if n_vec.length < 1e-4:
            alt = Vector((0.0, 0.0, 1.0)) if abs(t_vec.z) < 0.85 else Vector((1.0, 0.0, 0.0))
            n_vec = alt - t_vec * alt.dot(t_vec)
        n_vec.normalize()
        s_vec = t_vec.cross(n_vec).normalized()
        # Faceted diamond/leaf cross-section with crisp central rib
        rings.append([
            tuple(pt - s_vec * w),
            tuple(pt - s_vec * (w * 0.35) + n_vec * thick),
            tuple(pt + s_vec * (w * 0.35) + n_vec * thick),
            tuple(pt + s_vec * w),
            tuple(pt + s_vec * (w * 0.35) - n_vec * thick),
            tuple(pt - s_vec * (w * 0.35) - n_vec * thick),
        ])
    _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=False)


def add_carrot_head_and_blowdry(body: Body) -> None:
    """Sculpted angular orange carrot upper body & head with tapered carrot crown shoulders,
    flush recessed root growth rings, full `face.ts` diva make-up, and an enormous feathered
    leafy-green 90s blow-dry frond hairstyle reaching HEIGHT = 1.70."""
    carrot_skin = blend((1.08, "chest"), (1.22, "neck"), (1.30, "head"), soft=0.045)
    # Authentic angular carrot silhouette: broad sculpted shoulders at top (y=1.45), tapering smoothly
    # through cheekbones & pointed jawline into a slender collarbone & strapless bodice!
    carrot_rings = [
        _oval_ring(1.095, 0.112, 0.092, 0.005, n=12),  # inside sweetheart bodice
        _oval_ring(1.175, 0.096, 0.082, 0.006, n=12),  # slender collarbone
        _oval_ring(1.242, 0.068, 0.064, 0.008, n=12),  # slender carrot neck
        _oval_ring(1.298, 0.084, 0.082, 0.012, n=12),  # sculpted jawline
        _oval_ring(1.372, 0.112, 0.104, 0.012, n=12),  # high diva cheekbones
        _oval_ring(1.454, 0.122, 0.110, 0.006, n=12),  # broad iconic carrot crown shoulder
        _oval_ring(1.500, 0.098, 0.090, 0.002, n=12),  # carrot flat crown bevel
        _oval_ring(1.524, 0.048, 0.046, 0.000, n=12),  # leafy frond stem base
    ]
    _add_loft(body, carrot_rings, "carrot", carrot_skin, smooth=True)

    # Flush sculpted horizontal carrot root growth-ring inlays on sides & back
    for ry, rrx, rrz, ang_a, ang_b in (
        (1.225, 0.076, 0.070, 58, 128),
        (1.225, 0.076, 0.070, -128, -58),
        (1.285, 0.081, 0.078, 125, 235),
        (1.345, 0.105, 0.097, 72, 134),
        (1.345, 0.105, 0.097, -134, -72),
        (1.428, 0.118, 0.107, 125, 235),
    ):
        pts = [
            (rrx * math.sin(math.radians(ang_a + (ang_b - ang_a) * i / 4.0)), ry, 0.009 + rrz * math.cos(math.radians(ang_a + (ang_b - ang_a) * i / 4.0)))
            for i in range(5)
        ]
        _add_tube(body, pts, [0.0032] * 5, "carrot-ring", carrot_skin, sides=4, smooth=False)

    # === ENORMOUS 90s DIVA BLOW-DRY GREEN LEAFY CARROT-FROND HAIR (up to HEIGHT = 1.70!) ===
    _add_ellipsoid(body, (0.0, 1.526, 0.000), 0.074, 0.036, 0.068, "leaf-dark", "head", segs=8, rings=4, smooth=False)

    hair_skin = blend((1.15, "chest"), (1.28, "head"), soft=0.07)
    frond_waves = [
        # High sweeping diva side-part crest billowing right (reaches HEIGHT = 1.70!)
        ([(0.025, 1.525, 0.022), (-0.015, 1.648, 0.045), (-0.095, 1.682, 0.032), (-0.178, 1.595, 0.000), (-0.205, 1.445, -0.032), (-0.165, 1.295, -0.052)],
         [0.042, 0.068, 0.074, 0.064, 0.052, 0.018], 0.020, (0.0, 0.2, 1.0), "leaf-light"),
        # Opposite voluminous blow-dry frond wave billowing left (+X)
        ([(-0.010, 1.525, 0.018), (0.062, 1.650, 0.038), (0.148, 1.652, 0.020), (0.210, 1.545, -0.010), (0.218, 1.400, -0.040), (0.172, 1.265, -0.058)],
         [0.042, 0.068, 0.072, 0.062, 0.050, 0.018], 0.020, (0.0, 0.2, 1.0), "leaf-main"),
        # Secondary feathered frond crests peaking cleanly at HEIGHT = 1.70
        ([(0.000, 1.528, -0.010), (0.032, 1.675, -0.008), (0.110, 1.672, -0.050), (0.172, 1.535, -0.092), (0.165, 1.350, -0.102)],
         [0.044, 0.066, 0.064, 0.056, 0.022], 0.018, (0.3, 0.4, 0.85), "leaf-main"),
        ([(0.000, 1.528, -0.010), (-0.048, 1.672, -0.012), (-0.128, 1.652, -0.052), (-0.186, 1.515, -0.092), (-0.175, 1.335, -0.105)],
         [0.044, 0.064, 0.062, 0.054, 0.020], 0.018, (-0.3, 0.4, 0.85), "leaf-light"),
        # Full cascading back leafy waves draping over shoulders
        ([(0.000, 1.530, -0.025), (0.000, 1.622, -0.096), (0.000, 1.470, -0.145), (0.000, 1.290, -0.142), (0.000, 1.135, -0.118)],
         [0.052, 0.076, 0.078, 0.068, 0.024], 0.020, (0.0, 0.0, -1.0), "leaf-dark"),
        ([(0.045, 1.520, -0.025), (0.102, 1.578, -0.098), (0.128, 1.420, -0.132), (0.116, 1.245, -0.128), (0.098, 1.120, -0.108)],
         [0.042, 0.060, 0.062, 0.052, 0.020], 0.018, (0.4, 0.0, -0.9), "leaf-main"),
        ([(-0.045, 1.520, -0.025), (-0.102, 1.578, -0.098), (-0.128, 1.420, -0.132), (-0.116, 1.245, -0.128), (-0.098, 1.120, -0.108)],
         [0.042, 0.060, 0.062, 0.052, 0.020], 0.018, (-0.4, 0.0, -0.9), "leaf-main"),
        # Feathered frond tips curling forward near cheekbones
        ([(0.128, 1.555, 0.036), (0.172, 1.468, 0.058), (0.148, 1.380, 0.064)],
         [0.034, 0.036, 0.010], 0.012, (0.7, 0.0, 0.7), "leaf-light"),
        ([(-0.128, 1.555, 0.036), (-0.172, 1.468, 0.058), (-0.148, 1.380, 0.064)],
         [0.034, 0.036, 0.010], 0.012, (-0.7, 0.0, 0.7), "leaf-light"),
    ]
    for pts, widths, thk, nrm, mat in frond_waves:
        _add_frond_wave(body, pts, widths, thk, nrm, mat, hair_skin)

    # === GLAMOROUS DIVA FACE (clean full face.ts material contract!) ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.396, 0.104
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.021, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.28)
        # Golden-bronze diva eyeshadow upper lid (`eyelids` for face.ts!)
        _add_ellipsoid(body, (ex, ey + 0.010, ez + 0.005), 0.023, 0.012, 0.014, "eyelids", "head", segs=8, rings=4, tilt_y=-sx * 0.28)
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.002, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.28)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.004, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        # Sweeping winged eyeliner / lashes (`lashes` — separate from `brows`!)
        lash_pts = [
            (sx * 0.024, ey + 0.008, ez + 0.014),
            (sx * 0.046, ey + 0.012, ez + 0.012),
            (sx * 0.076, ey + 0.020, ez - 0.002),
        ]
        _add_tube(body, lash_pts, [0.0035, 0.005, 0.0025], "lashes", "head", sides=4, smooth=False)
        # High arched diva brow (`brows` for face.ts!)
        brow_pts = [
            (sx * 0.022, 1.430, 0.114),
            (sx * 0.048, 1.442, 0.108),
            (sx * 0.074, 1.428, 0.088),
        ]
        _add_tube(body, brow_pts, [0.004, 0.0055, 0.0035], "brows", "head", sides=4, smooth=False)
        # Dangling faceted diamond-and-gold chandelier earrings
        _add_ellipsoid(body, (sx * 0.116, 1.356, 0.008), 0.008, 0.010, 0.008, "gold", "head", segs=6, rings=3, smooth=False)
        _add_ellipsoid(body, (sx * 0.120, 1.328, 0.008), 0.011, 0.018, 0.011, "sparkle", "head", segs=6, rings=3, smooth=False)

    # Delicate angular sculpted carrot nose
    _add_tube(body, [(0.0, 1.384, 0.112), (0.0, 1.364, 0.124), (0.0, 1.356, 0.116)], [0.007, 0.010, 0.007], "carrot", "head", sides=5, smooth=False)

    # Full glossy sculpted ruby diva lips (`mouth` for face.ts — NO `pupils` inside mouth!)
    _add_tube(body, [(-0.026, 1.335, 0.104), (-0.010, 1.342, 0.114), (0.000, 1.339, 0.115), (0.010, 1.342, 0.114), (0.026, 1.335, 0.104)], [0.005, 0.009, 0.008, 0.009, 0.005], "mouth", "head", sides=5)
    _add_tube(body, [(-0.024, 1.332, 0.104), (-0.008, 1.322, 0.114), (0.008, 1.322, 0.114), (0.024, 1.332, 0.104)], [0.005, 0.010, 0.010, 0.005], "mouth", "head", sides=5)


def add_sparkly_gown(body: Body) -> None:
    """Floor-length wine-crimson sparkly mermaid diva gown with pleated floor train, structured
    sweetheart bodice, gold waist sash with trailing ribbons, and faceted diamond/gold sequins.
    Skinned cleanly with `gown_skin` so walking and sitting never clip legs through the dress."""
    # Continuous sculpted hourglass-to-mermaid gown with pleated hem folds!
    gown_levels = [
        (0.036, 0.240, 0.220, -0.020, 0.065),  # dramatic pleated mermaid floor train!
        (0.145, 0.200, 0.180, -0.012, 0.045),
        (0.285, 0.146, 0.132, -0.002, 0.022),  # mermaid pinch near knees
        (0.450, 0.136, 0.118, 0.002, 0.000),
        (0.620, 0.152, 0.124, -0.002, 0.000),  # sculpted hips
        (0.750, 0.144, 0.114, -0.002, 0.000),
        (0.895, 0.104, 0.086, 0.002, 0.000),   # cinched waist
        (1.015, 0.126, 0.100, 0.006, 0.000),   # bust
        (1.115, 0.128, 0.100, 0.006, 0.000),   # strapless bodice top
    ]
    gown_rings = [_oval_ring(y, rx, rz, z_off, n=14, pleat=pl, pleat_freq=7) for y, rx, rz, z_off, pl in gown_levels]
    _add_loft(body, gown_rings, "gown", gown_skin, cap_bottom=True, cap_top=True, smooth=True)

    # Satin mermaid hem lining band
    _add_loft(
        body,
        [
            _oval_ring(0.032, 0.244, 0.224, -0.020, n=14, pleat=0.065, pleat_freq=7),
            _oval_ring(0.058, 0.236, 0.216, -0.018, n=14, pleat=0.058, pleat_freq=7),
        ],
        "gown-trim",
        gown_skin,
        cap_bottom=True,
        cap_top=False,
        smooth=False,
    )

    # Structured sweetheart neckline satin trim along bodice top
    sweet_pts = []
    for i in range(13):
        ang = math.radians(-105.0 + 210.0 * i / 12.0)
        dip = -0.024 * math.exp(-((ang / 0.35) ** 2)) + 0.012 * math.exp(-(((abs(ang) - 0.55) / 0.35) ** 2))
        sweet_pts.append((0.130 * math.sin(ang), 1.116 + dip, 0.006 + 0.102 * math.cos(ang)))
    _add_tube(body, sweet_pts, [0.012] * len(sweet_pts), "gown-trim", "chest", sides=5, smooth=False)

    # Glittering gold waist sash + dramatic bow knot & trailing ribbon tails on left hip!
    sash_rings = [
        _oval_ring(0.874, 0.110, 0.092, 0.002, n=12),
        _oval_ring(0.918, 0.110, 0.092, 0.002, n=12),
    ]
    _add_loft(body, sash_rings, "gold", TORSO_SKIN, smooth=False)
    _add_ellipsoid(body, (0.096, 0.896, 0.056), 0.026, 0.022, 0.020, "gold", TORSO_SKIN, segs=6, rings=3, smooth=False)
    _add_tube(body, [(0.106, 0.885, 0.062), (0.156, 0.765, 0.062), (0.172, 0.640, 0.052)], [0.013, 0.016, 0.007], "gold", gown_skin, sides=5, smooth=False)
    _add_tube(body, [(0.088, 0.885, 0.078), (0.128, 0.785, 0.104), (0.146, 0.690, 0.102)], [0.011, 0.014, 0.006], "gold", gown_skin, sides=5, smooth=False)

    def _gown_surface(sy: float, deg: float) -> Point:
        ang = math.radians(deg)
        for (y0, rx0, rz0, z0, _), (y1, rx1, rz1, z1, _) in zip(gown_levels[:-1], gown_levels[1:]):
            if y0 <= sy <= y1:
                t = (sy - y0) / max(y1 - y0, 1e-6)
                rx = rx0 + t * (rx1 - rx0)
                rz = rz0 + t * (rz1 - rz0)
                zo = z0 + t * (z1 - z0)
                return (rx * math.sin(ang), sy, zo + rz * math.cos(ang))
        return (0.0, sy, 0.10)

    # Faceted shimmering crystal & gold diamond sequin studs hugging bodice & mermaid skirt
    sequin_specs = [
        (1.060, -32, "sparkle"), (1.045, 0, "gold"), (1.060, 32, "sparkle"),
        (0.985, -18, "gold"), (0.985, 22, "sparkle"),
        (0.765, -45, "sparkle"), (0.720, -8, "gold"), (0.755, 36, "sparkle"),
        (0.610, -38, "gold"), (0.575, 8, "sparkle"), (0.620, 48, "gold"),
        (0.445, -26, "sparkle"), (0.425, 26, "gold"),
        (0.220, -40, "sparkle"), (0.175, 5, "gold"), (0.210, 42, "sparkle"),
        (0.095, -52, "gold"), (0.088, 25, "sparkle"), (0.105, 65, "gold"),
        (0.650, 180, "sparkle"), (0.420, -145, "gold"), (0.210, 145, "sparkle"),
    ]
    for sy, deg, mat in sequin_specs:
        _add_ellipsoid(body, _gown_surface(sy, deg), 0.010, 0.010, 0.008, mat, gown_skin, segs=5, rings=3, smooth=False)


def _add_gloved_hand(body: Body, wr: Vector, ft: Vector, sx: int, hand_b: str, gripping: bool) -> Vector:
    """Sculpted angular opera-gloved hand with thumb and graceful diva fingers."""
    fwd = (ft - wr).normalized()
    up = Vector((0.0, 1.0, 0.0))
    side_v = fwd.cross(up)
    if side_v.length < 1e-4:
        side_v = Vector((1.0, 0.0, 0.0))
    else:
        side_v.normalize()
    up = side_v.cross(fwd).normalized()
    palm = wr.lerp(ft, 0.45)

    palm_pts = [
        tuple(wr + side_v * (a * 0.018) + up * (b * 0.013))
        for a in (-1, 1)
        for b in (-1, 1)
    ] + [
        tuple(palm + fwd * 0.018 + side_v * (a * 0.022) + up * (b * 0.013))
        for a in (-1, 1)
        for b in (-1, 1)
    ]
    body.hull(palm_pts, "glove", hand_b)

    # Distinct gloved thumb
    t_b = wr.lerp(palm, 0.55) - side_v * (sx * 0.016) + up * 0.006
    t_m = t_b + fwd * 0.018 - side_v * (sx * 0.012) + up * 0.014
    t_e = t_m + fwd * 0.014 + up * 0.012
    _add_tube(body, [tuple(t_b), tuple(t_m), tuple(t_e)], [0.008, 0.0068, 0.0042], "glove", hand_b, sides=5, smooth=False)

    # Graceful gloved fingers (wrapped around mic handle on right, poised expressively on left)
    for idx, f_off in enumerate((-0.014, 0.0, 0.014)):
        fb = palm + fwd * 0.014 + side_v * f_off
        if gripping:
            fm = fb + fwd * 0.020 + up * 0.006
            fe = fm + fwd * 0.005 - side_v * (sx * 0.014) + up * 0.014
        else:
            flen = 0.042 if idx == 1 else 0.036
            fm = fb + fwd * (flen * 0.55) + side_v * (f_off * 0.5) + up * 0.006
            fe = fb + fwd * flen + side_v * (f_off * 1.3) + up * 0.002
        _add_tube(body, [tuple(fb), tuple(fm), tuple(fe)], [0.0068, 0.0056, 0.0036], "glove", hand_b, sides=5, smooth=False)
    return palm


def add_arms_and_microphone(body: Body) -> None:
    """Orange carrot upper arms, long dark-plum opera gloves with sculpted hands, and Mariah's
    gleaming gold-and-silver stage microphone held gracefully in her right hand."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        glove_start = sh.lerp(el, 0.55)
        _add_ellipsoid(body, tuple(sh), 0.036, 0.036, 0.036, "carrot", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(glove_start)], [0.033, 0.028], "carrot", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(glove_start), tuple(sh.lerp(el, 0.63))], [0.032, 0.032], "gold", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(glove_start), tuple(el)], [0.029, 0.027], "glove", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr)], [0.027, 0.023, 0.019], "glove", f_arm, sides=7, smooth=False)

        palm = _add_gloved_hand(body, wr, ft, sx, hand_b, gripping=(side == "r"))

        # Mariah's gleaming gold-and-silver stage microphone in her RIGHT hand (`side == "r"`)
        if side == "r":
            mic_dir = Vector((0.26, 0.90, 0.35)).normalized()
            mic_bot = palm - mic_dir * 0.095
            mic_mid = palm + mic_dir * 0.055
            mic_top = palm + mic_dir * 0.115
            _add_tube(body, [tuple(mic_bot), tuple(palm), tuple(mic_mid)], [0.011, 0.014, 0.019], "gold", hand_b, sides=7, smooth=False)
            _add_tube(body, [tuple(mic_mid), tuple(palm + mic_dir * 0.070)], [0.023, 0.023], "sparkle", hand_b, sides=7, smooth=False)
            _add_ellipsoid(body, tuple(mic_top), 0.031, 0.033, 0.031, "mic-mesh", hand_b, segs=8, rings=5, smooth=False)
            _add_ellipsoid(body, tuple(mic_top), 0.033, 0.006, 0.033, "gold", hand_b, segs=8, rings=3, smooth=False)


def add_legs_and_heels(body: Body) -> None:
    """Slender ankles tucked cleanly inside the floor-length mermaid gown + glittering gold
    stiletto heels peeking out flush at y = 0 (no bare knees poking through the gown!)."""
    for side, sx in SIDES.items():
        ank = Vector(mirror(BIPED.leg[2], sx))
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Lower ankle stub inside hem so knees never clip through the floor-length mermaid gown!
        _add_tube(body, [(ank.x, 0.135, ank.z), tuple(ank)], [0.024, 0.020], "carrot", shin_b, sides=6, smooth=False)

        bx = ank.x
        shoe_pts = [
            (bx - 0.026, 0.014, -0.028), (bx + 0.026, 0.014, -0.028),
            (bx - 0.032, 0.014, 0.048),  (bx + 0.032, 0.014, 0.048),
            (bx - 0.020, 0.014, 0.118),  (bx + 0.020, 0.014, 0.118),
            (bx, 0.015, 0.134),
            (bx - 0.022, 0.044, -0.024), (bx + 0.022, 0.044, -0.024),
            (bx - 0.026, 0.038, 0.048),  (bx + 0.026, 0.038, 0.048),
            (bx, 0.028, 0.126),
        ]
        body.hull(shoe_pts, "gold", foot_b)

        sole_pts = [
            (bx - 0.028, 0.000, 0.044), (bx + 0.028, 0.000, 0.044),
            (bx - 0.018, 0.000, 0.120), (bx + 0.018, 0.000, 0.120),
            (bx, 0.000, 0.136),
            (bx - 0.028, 0.015, 0.044), (bx + 0.028, 0.015, 0.044),
            (bx - 0.018, 0.015, 0.120), (bx + 0.018, 0.015, 0.120),
            (bx, 0.015, 0.136),
        ]
        body.hull(sole_pts, "shoe-sole", foot_b)
        _add_tube(body, [(bx, 0.000, -0.022), (bx, 0.032, -0.022)], [0.008, 0.012], "gold", foot_b, sides=6, smooth=False)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("mariah-carrot", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_carrot_head_and_blowdry(body)
    add_sparkly_gown(body)
    add_arms_and_microphone(body)
    add_legs_and_heels(body)

    body.finish("mariah-carrot", rig.object)

    style = Style(stride=0.68, knee=0.72, waddle=2.8, head=(3.5, -4.0, 2.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Mariah Carrot (#338), Holding Pen diva carrot.")
    build(args.out, args.previews)
