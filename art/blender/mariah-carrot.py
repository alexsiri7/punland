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
    "carrot-ring": "#9A4A28",  # subtle recessed carrot skin ridges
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
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#1A1820",       # deep ink pupils
    "eye-shine": "#FFE3A0",    # warm stage catchlight
    "lid": "#9C6E49",          # warm golden-bronze diva eyeshadow lid
    "brows": "#2E211E",        # sculpted dramatic lashes & brows
    "lips": "#A83640",         # glossy ruby diva lips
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
        (0.128, 1.138, 0.005),  # shoulder
        (0.205, 0.990, 0.055),  # diva elbow lifted gracefully
        (0.148, 1.115, 0.160),  # wrist raised toward chest/chin (right hand holds mic!)
        (0.100, 1.158, 0.200),  # fingertip
    ),
    leg=(
        (0.068, 0.700, 0.000),  # hip inside mermaid gown
        (0.072, 0.390, 0.012),  # knee
        (0.072, 0.075, -0.008), # ankle
        (0.072, 0.016, 0.118),  # stiletto toe
    ),
    back=(0.0, 1.070, -0.120),
    hand=(0.130, 1.138, 0.185),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)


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


def add_carrot_head_and_blowdry(body: Body) -> None:
    """Tall tapered orange carrot upper body & head with subtle root ridges, glamorous diva face,
    and an enormous sculpted 90s leafy green blow-dry hair wave."""
    # Upper carrot chest/neck/head continuous graceful organic taper (wider at carrot crown, tapering down!)
    # Classic carrot: plump rounded shoulders at the top (y=1.42..1.48), narrowing gently down through face & neck
    # into the strapless sweetheart gown bodice!
    carrot_skin = blend((1.08, "chest"), (1.22, "neck"), (1.30, "head"), soft=0.045)
    carrot_rings = [
        _oval_ring(1.095, 0.112, 0.092, 0.005, n=14),  # inside sweetheart bodice
        _oval_ring(1.175, 0.102, 0.086, 0.006, n=14),  # upper chest / collarbone
        _oval_ring(1.245, 0.082, 0.076, 0.008, n=14),  # carrot neck
        _oval_ring(1.310, 0.098, 0.092, 0.010, n=14),  # lower cheek
        _oval_ring(1.385, 0.114, 0.106, 0.010, n=14),  # face mid (widest carrot shoulder)
        _oval_ring(1.455, 0.118, 0.108, 0.006, n=14),  # carrot brow/shoulder
        _oval_ring(1.500, 0.095, 0.088, 0.002, n=14),  # carrot flat crown
        _oval_ring(1.522, 0.048, 0.045, 0.000, n=14),  # leaf stem crown base
    ]
    _add_loft(body, carrot_rings, "carrot", carrot_skin)

    # Subtle horizontal carrot root-ridge accent bands on cheeks/neck/back
    for ry, rrx, rrz, ang_a, ang_b in (
        (1.215, 0.093, 0.084, 35, 110),
        (1.215, 0.093, 0.084, -110, -35),
        (1.285, 0.092, 0.088, 125, 235),
        (1.340, 0.108, 0.100, 62, 130),
        (1.340, 0.108, 0.100, -130, -62),
        (1.425, 0.117, 0.107, 130, 230),
    ):
        pts = []
        for i in range(5):
            a = math.radians(ang_a + (ang_b - ang_a) * i / 4.0)
            pts.append((rrx * math.sin(a), ry, 0.008 + rrz * math.cos(a)))
        _add_tube(body, pts, [0.0045] * len(pts), "carrot-ring", carrot_skin, sides=5)

    # === ENORMOUS 90s DIVA BLOW-DRY GREEN LEAFY TOP ===
    # Voluminous parted green frond curls sweeping skyward at crown (up to y=1.70), billowing out wide
    # around temples, and cascading lushly down behind her shoulders!
    # Crown stem collar
    _add_ellipsoid(body, (0.0, 1.526, 0.000), 0.072, 0.036, 0.068, "leaf-dark", "head", segs=10, rings=5)

    # Lush blow-dry curls (pairs + asymmetric diva side-part wave!)
    blowdry_curls = [
        # High sweeping diva side-part crest (left-to-right glamour wave reaching HEIGHT=1.70!)
        ([(0.025, 1.525, 0.020), (-0.015, 1.635, 0.045), (-0.085, 1.665, 0.035), (-0.165, 1.590, 0.005), (-0.185, 1.445, -0.028), (-0.155, 1.320, -0.045)],
         [0.042, 0.056, 0.058, 0.052, 0.044, 0.022], "leaf-light"),
        # Opposite high voluminous wave billowing out on +X
        ([(-0.010, 1.525, 0.018), (0.055, 1.638, 0.038), (0.135, 1.640, 0.022), (0.195, 1.545, -0.008), (0.205, 1.405, -0.035), (0.165, 1.280, -0.052)],
         [0.042, 0.056, 0.058, 0.052, 0.042, 0.020], "leaf-main"),
        # Crown top-peak volume plumes (reaches 1.70 m cleanly!)
        ([(0.000, 1.525, -0.010), (0.025, 1.655, -0.005), (0.095, 1.660, -0.045), (0.155, 1.540, -0.085), (0.155, 1.365, -0.095)],
         [0.045, 0.056, 0.054, 0.048, 0.028], "leaf-main"),
        ([(0.000, 1.525, -0.010), (-0.045, 1.650, -0.012), (-0.118, 1.640, -0.050), (-0.172, 1.520, -0.085), (-0.165, 1.345, -0.098)],
         [0.045, 0.055, 0.052, 0.046, 0.026], "leaf-light"),
        # Full cascading back waves draping over shoulders
        ([(0.000, 1.530, -0.025), (0.000, 1.615, -0.092), (0.000, 1.475, -0.140), (0.000, 1.295, -0.138), (0.000, 1.155, -0.115)],
         [0.048, 0.062, 0.064, 0.056, 0.030], "leaf-dark"),
        ([(0.045, 1.520, -0.025), (0.095, 1.575, -0.095), (0.120, 1.425, -0.128), (0.110, 1.255, -0.125), (0.095, 1.135, -0.105)],
         [0.040, 0.052, 0.054, 0.046, 0.024], "leaf-main"),
        ([(-0.045, 1.520, -0.025), (-0.095, 1.575, -0.095), (-0.120, 1.425, -0.128), (-0.110, 1.255, -0.125), (-0.095, 1.135, -0.105)],
         [0.040, 0.052, 0.054, 0.046, 0.024], "leaf-main"),
        # Feathered frond tips curling playfully forward near cheeks
        ([(0.125, 1.555, 0.035), (0.162, 1.470, 0.055), (0.142, 1.385, 0.062)],
         [0.032, 0.028, 0.014], "leaf-light"),
        ([(-0.125, 1.555, 0.035), (-0.162, 1.470, 0.055), (-0.142, 1.385, 0.062)],
         [0.032, 0.028, 0.014], "leaf-light"),
    ]
    hair_skin = blend((1.15, "chest"), (1.28, "head"), soft=0.07)
    for pts, rads, mat in blowdry_curls:
        _add_tube(body, pts, rads, mat, hair_skin, sides=7)

    # === GLAMOROUS DIVA FACE (sultry winged eyes, golden lids, dramatic brows, parted ruby lips) ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.396, 0.102
        # Sclera
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.021, 0.014, "eyes", "head", segs=10, rings=6, tilt_y=-sx * 0.30)
        # Golden-bronze diva eyeshadow upper lid (sultry half-closed glam look)
        _add_ellipsoid(body, (ex, ey + 0.010, ez + 0.005), 0.022, 0.011, 0.014, "lid", "head", segs=8, rings=5, tilt_y=-sx * 0.30)
        # Pupil + catchlight
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.002, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=8, rings=5, tilt_y=-sx * 0.30)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.004, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=6, rings=4)
        # Sweeping winged eyeliner / lashes
        lash_pts = [
            (sx * 0.024, ey + 0.008, ez + 0.014),
            (sx * 0.046, ey + 0.012, ez + 0.012),
            (sx * 0.074, ey + 0.018, ez - 0.002),
        ]
        _add_tube(body, lash_pts, [0.0035, 0.005, 0.003], "brows", "head", sides=5)
        # High arched diva brow
        brow_pts = [
            (sx * 0.022, 1.430, 0.112),
            (sx * 0.048, 1.440, 0.106),
            (sx * 0.072, 1.428, 0.088),
        ]
        _add_tube(body, brow_pts, [0.004, 0.0055, 0.0035], "brows", "head", sides=5)
        # Dangling diamond-and-gold diva chandelier earrings!
        _add_ellipsoid(body, (sx * 0.114, 1.356, 0.006), 0.007, 0.009, 0.007, "gold", "head", segs=6, rings=4)
        _add_ellipsoid(body, (sx * 0.118, 1.330, 0.006), 0.010, 0.016, 0.010, "sparkle", "head", segs=6, rings=4)

    # Delicate sculpted carrot nose
    _add_ellipsoid(body, (0.0, 1.368, 0.116), 0.011, 0.010, 0.012, "carrot", "head", segs=8, rings=5)

    # Full glossy ruby diva lips parted mid whistle-register note!
    _add_tube(body, [(-0.024, 1.336, 0.104), (0.0, 1.341, 0.113), (0.024, 1.336, 0.104)], [0.005, 0.008, 0.005], "lips", "head", sides=6)
    _add_tube(body, [(-0.022, 1.333, 0.104), (0.0, 1.324, 0.112), (0.022, 1.333, 0.104)], [0.005, 0.008, 0.005], "lips", "head", sides=6)
    _add_ellipsoid(body, (0.0, 1.333, 0.107), 0.011, 0.005, 0.005, "pupils", "head", segs=6, rings=4)


def add_sparkly_gown(body: Body) -> None:
    """Floor-length wine-crimson sparkly mermaid diva gown with sweetheart bodice, gold sash,
    and gleaming crystal/gold sequin studs all down the skirt."""
    gown_skin = blend((0.35, "thigh_l"), (0.72, "hips"), (0.90, "spine"), (1.08, "chest"), soft=0.07)
    # Wait: left/right legs move independently during walk, so keep lower skirt smoothly weighted
    # to hips (like dresses on Dolly/Melonia/Tuna) so skirt never tears in the middle!
    dress_skin = blend((0.72, "hips"), (0.90, "spine"), (1.08, "chest"), soft=0.07)

    # Continuous sculpted hourglass-to-mermaid gown from floor flare (y=0.035) to sweetheart bodice (y=1.13)
    gown_levels = [
        (0.032, 0.235, 0.215, -0.022),  # dramatic flared mermaid floor train!
        (0.145, 0.195, 0.175, -0.015),
        (0.285, 0.140, 0.124, -0.006),  # mermaid pinch near knees
        (0.450, 0.128, 0.108, -0.003),
        (0.620, 0.148, 0.118, -0.004),  # sculpted hips
        (0.750, 0.142, 0.112, -0.002),
        (0.895, 0.104, 0.086, 0.002),   # cinched waist
        (1.015, 0.124, 0.098, 0.006),   # bust
        (1.115, 0.126, 0.098, 0.006),   # strapless bodice top
    ]
    gown_rings = [_oval_ring(y, rx, rz, z_off, n=14) for y, rx, rz, z_off in gown_levels]
    _add_loft(body, gown_rings, "gown", dress_skin, cap_bottom=True, cap_top=True)

    # Sweetheart neckline satin trim along bodice top
    sweet_pts = []
    for i in range(13):
        ang = math.radians(-105.0 + 210.0 * i / 12.0)
        # Dip slightly in centre front (ang=0) for classic sweetheart curve!
        dip = -0.022 * math.exp(-((ang / 0.35) ** 2)) + 0.010 * math.exp(-(((abs(ang) - 0.55) / 0.35) ** 2))
        sweet_pts.append((0.128 * math.sin(ang), 1.116 + dip, 0.006 + 0.100 * math.cos(ang)))
    _add_tube(body, sweet_pts, [0.011] * len(sweet_pts), "gown-trim", "chest", sides=6)

    # Glittering gold waist sash + dramatic bow knot on left hip
    sash_rings = [
        _oval_ring(0.875, 0.110, 0.092, 0.002, n=14),
        _oval_ring(0.916, 0.110, 0.092, 0.002, n=14),
    ]
    _add_loft(body, sash_rings, "gold", dress_skin)
    _add_ellipsoid(body, (0.095, 0.895, 0.055), 0.024, 0.020, 0.020, "gold", dress_skin, segs=7, rings=4)

    # Helper to place every sequin flush on the exact interpolated mermaid gown surface!
    def _gown_surface(sy: float, deg: float) -> Point:
        ang = math.radians(deg)
        for (y0, rx0, rz0, z0), (y1, rx1, rz1, z1) in zip(gown_levels[:-1], gown_levels[1:]):
            if y0 <= sy <= y1:
                t = (sy - y0) / max(y1 - y0, 1e-6)
                rx = rx0 + t * (rx1 - rx0)
                rz = rz0 + t * (rz1 - rz0)
                zo = z0 + t * (z1 - z0)
                return (rx * math.sin(ang), sy, zo + rz * math.cos(ang))
        return (0.0, sy, 0.10)

    # Shimmering crystal & gold sequin studs hugging bodice & mermaid skirt!
    sequin_specs = [
        # Bodice sparkle
        (1.060, -32, "sparkle"), (1.045, 0, "gold"), (1.060, 32, "sparkle"),
        (0.985, -18, "gold"), (0.985, 22, "sparkle"),
        # Hip & thigh sparkle cascade
        (0.765, -45, "sparkle"), (0.720, -8, "gold"), (0.755, 36, "sparkle"),
        (0.610, -38, "gold"), (0.575, 8, "sparkle"), (0.620, 48, "gold"),
        (0.445, -26, "sparkle"), (0.425, 26, "gold"),
        # Mermaid flare hem sparkles (front + sides + back)
        (0.220, -40, "sparkle"), (0.175, 5, "gold"), (0.210, 42, "sparkle"),
        (0.095, -52, "gold"), (0.088, 25, "sparkle"), (0.105, 65, "gold"),
        (0.650, 180, "sparkle"), (0.420, -145, "gold"), (0.210, 145, "sparkle"),
    ]
    for sy, deg, mat in sequin_specs:
        _add_ellipsoid(body, _gown_surface(sy, deg), 0.009, 0.009, 0.008, mat, dress_skin, segs=6, rings=4)


def add_arms_and_microphone(body: Body) -> None:
    """Orange carrot upper arms, long dark-plum opera gloves, and Mariah's own gleaming
    gold-and-silver stage microphone held gracefully in her right hand."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Bare slender orange carrot shoulder & upper arm down to mid-bicep
        glove_start = sh.lerp(el, 0.55)
        _add_ellipsoid(body, tuple(sh), 0.036, 0.036, 0.036, "carrot", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(glove_start)], [0.033, 0.028], "carrot", u_arm, sides=8)

        # Gold bangle cuff at top of opera glove
        _add_tube(body, [tuple(glove_start), tuple(sh.lerp(el, 0.63))], [0.032, 0.032], "gold", u_arm, sides=8)

        # Sleek dark-plum diva opera glove covering lower upper-arm, elbow, forearm & hand
        _add_tube(body, [tuple(glove_start), tuple(el)], [0.029, 0.027], "glove", u_arm, sides=8)
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.027, 0.024, 0.020, 0.021], "glove", f_arm, sides=8)
        _add_ellipsoid(body, tuple(palm), 0.023, 0.025, 0.026, "glove", hand_b, segs=8, rings=5)
        # Delicate gloved fingertips
        _add_tube(body, [tuple(palm), tuple(wr.lerp(ft, 0.90))], [0.018, 0.010], "glove", hand_b, sides=6)

        # === MARIAH'S OWN STAGE MICROPHONE in her RIGHT hand (`side == "r"`, `sx == -1`) ===
        if side == "r":
            # Tilted gracefully up toward her lips so she's ready to hit her whistle register!
            mic_dir = Vector((0.32, 0.88, 0.35)).normalized()
            mic_bot = palm - mic_dir * 0.095
            mic_mid = palm + mic_dir * 0.055
            mic_top = palm + mic_dir * 0.115
            # Sparkling gold mic handle
            _add_tube(body, [tuple(mic_bot), tuple(palm), tuple(mic_mid)], [0.011, 0.014, 0.018], "gold", hand_b, sides=8)
            # Diamond crystal ring around grille collar
            _add_tube(body, [tuple(mic_mid), tuple(palm + mic_dir * 0.070)], [0.022, 0.022], "sparkle", hand_b, sides=8)
            # Silver mesh microphone sphere head
            _add_ellipsoid(body, tuple(mic_top), 0.030, 0.032, 0.030, "mic-mesh", hand_b, segs=10, rings=6)
            # Gold equatorial accent band on mic head
            _add_ellipsoid(body, tuple(mic_top), 0.032, 0.006, 0.032, "gold", hand_b, segs=10, rings=4)


def add_legs_and_heels(body: Body) -> None:
    """Slender legs inside mermaid skirt + glittering gold stiletto heels grounded flush at y=0."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip), tuple(knee)], [0.044, 0.034], "carrot", thigh_b, sides=7)
        _add_tube(body, [tuple(knee), tuple(ank)], [0.033, 0.024], "carrot", shin_b, sides=7)

        # Gold stiletto heel peeking under the mermaid gown hem, flush at y = 0.000
        bx = ank.x
        shoe_pts = [
            (bx - 0.026, 0.012, -0.028), (bx + 0.026, 0.012, -0.028),
            (bx - 0.032, 0.012, 0.048),  (bx + 0.032, 0.012, 0.048),
            (bx - 0.020, 0.012, 0.118),  (bx + 0.020, 0.012, 0.118),
            (bx, 0.014, 0.132),
            (bx - 0.022, 0.042, -0.024), (bx + 0.022, 0.042, -0.024),
            (bx - 0.026, 0.038, 0.048),  (bx + 0.026, 0.038, 0.048),
            (bx, 0.028, 0.126),
        ]
        faces = body.hull(shoe_pts, "gold", foot_b)
        for f in faces:
            f.smooth = True

        # Sole flush at y = 0.000 + stiletto heel post
        sole_pts = [
            (bx - 0.028, 0.000, 0.044), (bx + 0.028, 0.000, 0.044),
            (bx - 0.018, 0.000, 0.120), (bx + 0.018, 0.000, 0.120),
            (bx, 0.000, 0.134),
            (bx - 0.028, 0.014, 0.044), (bx + 0.028, 0.014, 0.044),
            (bx - 0.018, 0.014, 0.120), (bx + 0.018, 0.014, 0.120),
            (bx, 0.014, 0.134),
        ]
        body.hull(sole_pts, "shoe-sole", foot_b)
        _add_tube(body, [(bx, 0.000, -0.022), (bx, 0.026, -0.022)], [0.008, 0.012], "gold", foot_b, sides=6)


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

    style = Style(stride=0.78, knee=0.80, waddle=3.0, head=(3.5, -4.0, 2.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Mariah Carrot (#338), Holding Pen diva carrot.")
    build(args.out, args.previews)
