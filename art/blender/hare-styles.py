"""Hare Styles (#337), pop heartthrob in The Holding Pen crowd: a lean tawny-brown hare with
tall dark-tipped ears (a dangling pearl earring on his left ear), tousled brown hair tuft,
a tailored muted dusk-lavender 70s suit with flared trousers and crisp cream shirt, a pearl
necklace, a lush draped dusky-pink feather boa, fluffy bobbed hare tail, and stacked-heel
cream Chelsea boots. About 1.74 m tall (to ear tips).

    blender -b --factory-startup --python art/blender/hare-styles.py -- \\
        --out frontend/public/models/characters/hare-styles.glb \\
        [--previews docs/screenshots/blender/hare-styles]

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
    "fur": "#9C7154",         # warm muted tawny-brown hare fur
    "fur-light": "#D6C1A9",   # cream-buff muzzle, inner ears, cheek fluff & tail underside
    "fur-dark": "#4B352C",    # dark brown hare ear tips & tousled wave hair
    "nose": "#B66F6D",        # muted dusty-rose hare nose
    "suit": "#8C82A6",        # muted dusk-lavender suit (STYLE.md Poster violet family)
    "suit-lapel": "#A69BBF",  # softer dusty-lilac satin peak lapels & trouser flare trim
    "shirt": "#E5DFD2",       # crisp warm cream open-collar silk shirt & pocket square
    "boa-main": "#B96C7E",    # muted dusky-rose pink feather boa
    "boa-light": "#D48FA0",   # lighter frosted-rose boa plume tips
    "pearl": "#EFECE4",       # luminous ivory pearl earring, necklace & suit buttons
    "gold": "#C99A54",        # STYLE.md Lamp amber: earring clasp, rings & belt buckle
    "boot": "#D8CEBC",        # sleek cream-taupe Chelsea boots
    "boot-sole": "#2F2D35",   # STYLE.md Road: stacked dark heel & sole
    "eyes": "#EAE6DE",        # warm ivory sclera
    "pupils": "#262023",      # deep warm espresso-ink pupils
    "eye-shine": "#FFE3A0",   # warm stage catchlight
    "eyelids": "#825C43",     # charismatic relaxed pop-star eyelids (`face.ts`)
    "brows": "#3D2A24",       # expressive dark brows
    "mouth": "#3A2322",       # charming heartthrob smirk
}

HEIGHT = 1.74

BIPED = Biped(
    spine=(
        (0.0, 0.780, -0.005),  # hips (long lean legs)
        (0.0, 0.960, 0.000),   # spine (slim waist)
        (0.0, 1.150, 0.006),   # chest
        (0.0, 1.280, 0.010),   # neck
        (0.0, 1.345, 0.014),   # head
        (0.0, 1.500, 0.005),   # crown
    ),
    arm=(
        (0.150, 1.220, 0.002),  # lean tailored shoulder
        (0.205, 1.005, 0.015),  # elbow
        (0.200, 0.815, 0.055),  # wrist (poised slightly forward)
        (0.190, 0.735, 0.075),  # fingertip
    ),
    leg=(
        (0.074, 0.765, 0.000),  # hip
        (0.080, 0.420, 0.018),  # knee
        (0.082, 0.095, -0.012), # ankle
        (0.082, 0.022, 0.135),  # pointed Chelsea boot toe
    ),
    back=(0.0, 1.130, -0.118),
    ears=((0.048, 1.470, -0.010), (0.074, HEIGHT, -0.036)),
    tail=((0.0, 0.785, -0.095), (0.0, 0.815, -0.172)),
    hand=(0.194, 0.775, 0.065),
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


def add_head_and_ears(body: Body) -> None:
    """Lean sculpted brown hare head, tapered muzzle, tousled hair wave, long dark-tipped ears,
    and a dangling pearl earring on his left ear."""
    # Slender tawny-brown neck
    neck_rings = [
        _oval_ring(1.245, 0.052, 0.048, 0.008, n=12),
        _oval_ring(1.300, 0.046, 0.044, 0.010, n=12),
        _oval_ring(1.350, 0.048, 0.046, 0.012, n=12),
    ]
    _add_loft(body, neck_rings, "fur", blend((1.25, "chest"), (1.29, "neck"), (1.34, "head"), soft=0.025))

    # Angular lean hare cranium (narrower cheekbones, elongated jawline)
    head_rings = [
        _oval_ring(1.335, 0.052, 0.056, 0.024, n=14),  # chin/jaw
        _oval_ring(1.368, 0.072, 0.078, 0.022, n=14),  # cheeks
        _oval_ring(1.408, 0.078, 0.086, 0.016, n=14),  # eyes level
        _oval_ring(1.452, 0.074, 0.082, 0.008, n=14),  # brow
        _oval_ring(1.488, 0.054, 0.062, 0.000, n=14),  # crown
        _oval_ring(1.504, 0.020, 0.024, -0.004, n=14),
    ]
    _add_loft(body, head_rings, "fur", "head")

    # Sculpted slender hare muzzle + cream chin/whisker pads
    muzzle_pts = [
        (0.0, 1.384, 0.066),
        (0.0, 1.376, 0.114),
        (0.0, 1.368, 0.146),
    ]
    _add_tube(body, muzzle_pts, [0.046, 0.035, 0.022], "fur", "head", sides=8)
    # Soft cream whisker-pad cheeks + lower chin + sleek swept-back cheek fur tufts!
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.020, 1.363, 0.132), 0.020, 0.016, 0.022, "fur-light", "head", segs=8, rings=5)
        # Sleek tapered cheek-fluff locks sweeping back along jaw (no round cheek-balls!)
        _add_tube(
            body,
            [(sx * 0.062, 1.374, 0.046), (sx * 0.084, 1.368, 0.016), (sx * 0.088, 1.362, -0.016)],
            [0.016, 0.012, 0.004],
            "fur-light",
            "head",
            sides=6,
        )
    _add_ellipsoid(body, (0.0, 1.348, 0.116), 0.024, 0.015, 0.024, "fur-light", "head", segs=8, rings=5)

    # Muted dusty-rose Y-nose at snout tip
    _add_ellipsoid(body, (0.0, 1.374, 0.154), 0.013, 0.009, 0.010, "nose", "head", segs=8, rings=5)

    # Charming crooked heartthrob smile
    mouth_pts = [
        (-0.024, 1.356, 0.133),
        (-0.004, 1.352, 0.145),
        (0.016, 1.355, 0.143),
        (0.030, 1.362, 0.130),
    ]
    _add_tube(body, mouth_pts, [0.003, 0.0045, 0.0045, 0.003], "mouth", "head", sides=6)

    # Expressive warm heartthrob eyes with relaxed half-lidded `eyelids` + dark brows!
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.416, 0.088
        yaw = -sx * 0.36
        _add_ellipsoid(body, (ex, ey, ez), 0.018, 0.022, 0.014, "eyes", "head", segs=10, rings=6, tilt_y=yaw)
        _add_ellipsoid(body, (ex + sx * 0.002, ey - 0.001, ez + 0.010), 0.010, 0.012, 0.007, "pupils", "head", segs=8, rings=5, tilt_y=yaw)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.006, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=6, rings=4)
        # Relaxed charismatic pop-star upper eyelid (`eyelids` for face.ts blink/expressions!)
        _add_ellipsoid(
            body,
            (ex + sx * 0.001, ey + 0.012, ez + 0.004),
            0.019,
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
        # Expressive dark brow (left slightly cocked charmingly!)
        cock = 0.005 if sx == 1 else 0.0
        brow_pts = [
            (sx * 0.024, 1.442 + cock * 0.4, 0.094),
            (sx * 0.046, 1.448 + cock, 0.090),
            (sx * 0.068, 1.440 + cock * 0.5, 0.072),
        ]
        _add_tube(body, brow_pts, [0.005, 0.0065, 0.0045], "brows", "head", sides=6)

    # Tousled wavy brown rockstar hair crest swept across crown & forehead
    hair_waves = [
        # Main sweeping forelock wave
        [(-0.028, 1.495, 0.010), (0.005, 1.514, 0.048), (0.042, 1.498, 0.078), (0.066, 1.474, 0.076)],
        # Secondary lush top wave
        [(-0.044, 1.482, 0.024), (-0.018, 1.512, 0.056), (0.015, 1.502, 0.088), (0.036, 1.482, 0.092)],
        # Opposite soft tuck curl
        [(0.010, 1.496, 0.004), (-0.028, 1.504, 0.038), (-0.058, 1.480, 0.064), (-0.072, 1.454, 0.058)],
        # Back-crown tousled curls
        [(0.0, 1.502, -0.020), (0.018, 1.490, -0.058), (0.010, 1.456, -0.078)],
        [(-0.025, 1.492, -0.025), (-0.040, 1.472, -0.064), (-0.032, 1.442, -0.078)],
    ]
    for wave in hair_waves:
        rads = [0.022, 0.025, 0.018, 0.008][: len(wave)]
        _add_tube(body, wave, rads, "fur-dark", "head", sides=7)

    # === LONG TALL DARK-TIPPED HARE EARS (rigged to ear_l / ear_r!) ===
    for side, sx in SIDES.items():
        ear_b = f"ear_{side}"
        # Right ear slightly jauntier cant, left ear tall & graceful showing off the pearl earring!
        x_cant = 0.026 if sx == 1 else 0.042
        z_cant = -0.026 if sx == 1 else -0.040
        ear_levels = [
            (0.00, 0.022, 0.016, 0.000, 0.000),
            (0.055, 0.028, 0.017, 0.006, -0.006),
            (0.130, 0.031, 0.016, 0.014, -0.014),
            (0.205, 0.027, 0.013, 0.022, -0.022),
            (0.258, 0.016, 0.009, 0.028, -0.030),
            (0.280, 0.006, 0.005, 0.031, -0.034),
        ]
        # Build main brown ear (levels 0..3) and dark hare tip (levels 3..5)
        bx0, by0, bz0 = sx * 0.046, 1.462, -0.008

        def _ear_ring(dy: float, rx_e: float, rz_e: float, dx: float, dz: float) -> list[Point]:
            cx = bx0 + sx * (dx + x_cant * (dy / 0.28))
            cy = by0 + dy
            cz = bz0 + dz + z_cant * (dy / 0.28)
            yaw_e = sx * 0.26
            cyw, syw = math.cos(yaw_e), math.sin(yaw_e)
            pts = []
            for i in range(10):
                ang = 2.0 * math.pi * i / 10
                lx = rx_e * math.cos(ang)
                lz = rz_e * math.sin(ang)
                pts.append((cx + lx * cyw + lz * syw, cy, cz - lx * syw + lz * cyw))
            return pts

        lower_rings = [_ear_ring(*lvl) for lvl in ear_levels[:4]]
        tip_rings = [_ear_ring(*lvl) for lvl in ear_levels[3:]]
        _add_loft(body, lower_rings, "fur", ear_b, cap_bottom=True, cap_top=False)
        _add_loft(body, tip_rings, "fur-dark", ear_b, cap_bottom=False, cap_top=True)

        # Pale cream inner ear scoop facing slightly forward
        inner_pts = [
            (bx0 + sx * 0.006, by0 + 0.038, bz0 + 0.011),
            (bx0 + sx * (0.018 + x_cant * 0.42), by0 + 0.118, bz0 - 0.002 + z_cant * 0.42),
            (bx0 + sx * (0.024 + x_cant * 0.68), by0 + 0.190, bz0 - 0.010 + z_cant * 0.68),
        ]
        _add_tube(body, inner_pts, [0.012, 0.016, 0.009], "fur-light", ear_b, sides=6)

    # === DANGLING PEARL DROP EARRING on his LEFT ear (+X, ear_l)! ===
    # Gold hoop piercing near outer lower edge of left ear + gleaming drop pearl
    er_x, er_y, er_z = 0.080, 1.498, -0.004
    _add_ellipsoid(body, (er_x, er_y, er_z), 0.008, 0.010, 0.006, "gold", "ear_l", segs=7, rings=4)
    _add_tube(body, [(er_x + 0.005, er_y - 0.006, er_z), (er_x + 0.008, er_y - 0.024, er_z + 0.002)], [0.003, 0.003], "gold", "ear_l", sides=5)
    _add_ellipsoid(body, (er_x + 0.009, er_y - 0.035, er_z + 0.003), 0.012, 0.016, 0.012, "pearl", "ear_l", segs=8, rings=6)


def add_suit_and_boa(body: Body) -> None:
    """Tailored muted dusk-lavender 70s suit jacket, open cream silk shirt, pearl necklace,
    wide satin peak lapels, pocket square, and a lush draped dusky-pink feather boa."""
    # === CREAM SILK SHIRT (open V-neck showing collarbone + pearls) ===
    shirt_rings = [
        _oval_ring(0.860, 0.100, 0.074, 0.002, n=12),
        _oval_ring(0.980, 0.098, 0.074, 0.004, n=12),
        _oval_ring(1.110, 0.118, 0.084, 0.007, n=12),
        _oval_ring(1.225, 0.122, 0.082, 0.008, n=12),
        _oval_ring(1.265, 0.068, 0.056, 0.008, n=12),
    ]
    _add_loft(body, shirt_rings, "shirt", TORSO_SKIN)

    # Open pointed 70s shirt collar wings
    for sx in (1, -1):
        col_pts = [
            (sx * 0.032, 1.258, 0.056),
            (sx * 0.074, 1.242, 0.068),
            (sx * 0.088, 1.202, 0.078),
        ]
        _add_tube(body, col_pts, [0.012, 0.014, 0.007], "shirt", blend((1.20, "chest"), (1.27, "neck"), soft=0.025), sides=6)

    # === PEARL NECKLACE sitting gleaming at open shirt collar ===
    n_pearls = 9
    for i in range(n_pearls):
        t = (i / (n_pearls - 1)) * 2.0 - 1.0  # -1..1
        ang = t * 1.15
        px = 0.056 * math.sin(ang)
        pz = 0.012 + 0.058 * math.cos(ang)
        py = 1.248 - 0.026 * math.cos(ang)
        _add_ellipsoid(body, (px, py, pz), 0.0075, 0.0075, 0.0075, "pearl", blend((1.20, "chest"), (1.27, "neck"), soft=0.025), segs=6, rings=4)

    # === TAILORED DUSK-LAVENDER SUIT JACKET ===
    # Tapered 70s silhouette: sleek narrow waist, crisp flared skirt over hips, open V-front
    bm = body.bm
    jacket_levels = [
        (0.680, 0.132, 0.098, -0.004, 24),   # flared jacket skirt hem
        (0.785, 0.120, 0.090, -0.002, 18),   # hip
        (0.915, 0.106, 0.082, 0.002, 14),    # cinched waist
        (1.035, 0.120, 0.088, 0.005, 19),    # ribcage
        (1.155, 0.144, 0.096, 0.006, 26),    # broad tailored chest
        (1.235, 0.140, 0.088, 0.004, 30),    # shoulder line
        (1.268, 0.082, 0.066, 0.000, 38),    # collar base
    ]
    n_arc = 14
    outer_rows = []
    inner_rows = []
    thk = 0.009
    for y, jrx, jrz, z_off, gap_deg in jacket_levels:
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
    for r in range(len(jacket_levels) - 1):
        for i in range(n_arc):
            jfaces.append(bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i])))
            jfaces.append(bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1])))
    for i in range(n_arc):
        jfaces.append(bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1])))
        jfaces.append(bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i])))
    for r in range(len(jacket_levels) - 1):
        jfaces.append(bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0])))
        jfaces.append(bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1])))
    _assign_part_and_skin(body, jfaces, "suit", TORSO_SKIN, smooth=True)

    # Wide 70s satin peak lapels in softer dusty-lilac (sharp tailored planes!) + pearl buttons
    for sx in (1, -1):
        body.hull(
            [
                (sx * 0.020, 0.945, 0.090),
                (sx * 0.068, 1.085, 0.100),
                (sx * 0.114, 1.188, 0.096),  # wide sharp 70s peak lapel tip!
                (sx * 0.068, 1.248, 0.072),
                (sx * 0.020, 0.945, 0.078),
                (sx * 0.102, 1.184, 0.084),
            ],
            "suit-lapel",
            TORSO_SKIN,
        )
        # Double-breasted pearl buttons at waist
        for by in (0.935, 0.855):
            _add_ellipsoid(body, (sx * 0.036, by, 0.090), 0.007, 0.007, 0.005, "pearl", TORSO_SKIN, segs=6, rings=4, smooth=False)

    # Crisp cream pocket square peeking from left breast pocket
    _add_tube(body, [(0.062, 1.118, 0.094), (0.095, 1.124, 0.088)], [0.009, 0.008], "shirt", TORSO_SKIN, sides=6)

    # High-waisted trousers waist/pelvis under the jacket hem
    pelvis_rings = [
        _oval_ring(0.690, 0.114, 0.086, -0.004, n=12),
        _oval_ring(0.770, 0.116, 0.088, -0.002, n=12),
        _oval_ring(0.865, 0.104, 0.078, 0.000, n=12),
    ]
    _add_loft(body, pelvis_rings, "suit", TORSO_SKIN)

    # === LUSH DRAPED DUSKY-PINK FEATHER BOA ===
    # Wraps richly behind neck, cascades over BOTH shoulders, with a long dramatic asymmetric drape down
    # his front-left hip and a shorter bouncy drape down his front-right chest!
    boa_spine = [
        # Long cascading front-left tail (+X)
        (0.112, 0.780, 0.115),
        (0.118, 0.905, 0.125),
        (0.114, 1.045, 0.126),
        (0.108, 1.175, 0.110),
        (0.104, 1.258, 0.048),
        # Wrapping warmly behind neck
        (0.064, 1.280, -0.042),
        (0.000, 1.282, -0.072),
        (-0.064, 1.280, -0.042),
        # Over right shoulder (-X) and cascading down chest
        (-0.104, 1.255, 0.048),
        (-0.108, 1.170, 0.112),
        (-0.095, 1.055, 0.128),
        (-0.072, 0.955, 0.124),
    ]
    boa_skin = blend((0.76, "hips"), (0.94, "spine"), (1.10, "chest"), (1.27, "neck"), soft=0.06)
    boa_rads = [0.032, 0.040, 0.044, 0.046, 0.046, 0.044, 0.042, 0.044, 0.046, 0.045, 0.042, 0.032]
    _add_tube(body, boa_spine, boa_rads, "boa-main", boa_skin, sides=8)

    # Layered overlapping angled FEATHER PLUMES cascading along the boa spine (lush glam silhouette!)
    for idx in range(len(boa_spine)):
        v = Vector(boa_spine[idx])
        tang = (Vector(boa_spine[min(idx + 1, len(boa_spine) - 1)]) - Vector(boa_spine[max(idx - 1, 0)])).normalized()
        for k in (0, 1):
            ang = idx * 1.7 + k * math.pi
            side_off = Vector((0.026 * math.cos(ang), -0.014, 0.024 * math.sin(ang)))
            p0 = v + side_off * 0.45
            p1 = v + side_off * 1.15 + Vector((0.0, -0.024, 0.006))
            p2 = p1 + side_off * 0.55 + Vector((0.0, -0.032, 0.004))
            mat = "boa-light" if (idx + k) % 2 == 0 else "boa-main"
            _add_tube(body, [tuple(p0), tuple(p1), tuple(p2)], [0.020, 0.016, 0.004], mat, boa_skin, sides=5)


def add_arms(body: Body) -> None:
    """Smooth continuous tailored lavender sleeves (zero elbow kink!), cream French cuffs with
    pearl cufflinks, and sculpted lean hare hands (thumb + 4 curved fingers + gold rings)."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        arm_skin = blend((0.0, hand_b), (wr.y, f_arm), (el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Smooth shoulder cap & continuous tailored 70s sleeve from shoulder through elbow to cuff!
        _add_ellipsoid(body, tuple(sh), 0.043, 0.043, 0.043, "suit", blend((sh.y - 0.03, u_arm), (sh.y + 0.02, "chest"), soft=0.03), segs=8, rings=5)
        cuff_pos = el.lerp(wr, 0.89)
        _add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(el.lerp(cuff_pos, 0.5)), tuple(cuff_pos)],
            [0.042, 0.036, 0.034, 0.032, 0.034],
            "suit",
            arm_skin,
            sides=8,
        )
        # Crisp cream shirt cuff peeking out + pearl cufflink
        _add_tube(body, [tuple(cuff_pos), tuple(wr)], [0.027, 0.026], "shirt", f_arm, sides=8, smooth=False)
        _add_ellipsoid(body, tuple(cuff_pos + Vector((sx * 0.030, 0.0, -0.008))), 0.005, 0.005, 0.005, "pearl", f_arm, segs=6, rings=4)

        # Sculpted lean hare hand: palm + opposable thumb + 4 graceful fingers + gold rings!
        h_dir = (ft - wr).normalized()
        palm = wr.lerp(ft, 0.42)
        _add_tube(body, [tuple(wr), tuple(palm), tuple(palm + h_dir * 0.020)], [0.021, 0.023, 0.020], "fur", hand_b, sides=7)
        for df, z_off, flen in ((-0.014, 0.002, 0.038), (-0.005, 0.006, 0.044), (0.005, 0.005, 0.042), (0.014, 0.000, 0.034)):
            f0 = palm + Vector((sx * df, -0.010, z_off))
            f1 = f0 + h_dir * (flen * 0.55) + Vector((-sx * 0.004, 0.0, 0.008))
            f2 = f1 + h_dir * (flen * 0.45) + Vector((-sx * 0.005, 0.0, 0.008))
            _add_tube(body, [tuple(f0), tuple(f1), tuple(f2)], [0.0062, 0.0052, 0.0034], "fur", hand_b, sides=5)
        # Thumb
        _add_tube(
            body,
            [tuple(palm + Vector((-sx * 0.016, 0.004, 0.010))), tuple(palm + Vector((-sx * 0.025, -0.016, 0.022))), tuple(palm + Vector((-sx * 0.022, -0.030, 0.026)))],
            [0.008, 0.0065, 0.0042],
            "fur",
            hand_b,
            sides=5,
        )
        # Signature chunky gold rockstar ring glinting on hand
        _add_ellipsoid(body, tuple(palm + h_dir * 0.030 + Vector((0, 0, 0.012))), 0.0065, 0.0065, 0.005, "gold", hand_b, segs=6, rings=4, smooth=False)


def add_legs_and_boots(body: Body) -> None:
    """High-waisted 70s flared lavender suit trousers + sleek cream-taupe Chelsea boots grounded at y=0."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Slim tailored thigh
        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)],
            [0.056, 0.048, 0.044],
            "suit",
            thigh_b,
            sides=8,
        )
        # Iconic 70s flared bell-bottom shin!
        hem = ank + Vector((0, -0.018, 0.012))
        _add_tube(
            body,
            [tuple(knee), tuple(knee.lerp(hem, 0.48)), tuple(knee.lerp(hem, 0.80)), tuple(hem)],
            [0.044, 0.048, 0.060, 0.072],
            "suit",
            shin_b,
            sides=8,
        )

        # === SLEEK HEELED 70s CREAM-TAUPE GLAM CHELSEA BOOTS (grounded flush at y = 0.000) ===
        bx = ank.x
        sh_segs = 10
        # Stacked dark Cuban heel block (y=0..0.030) + sleek forefoot sole (y=0..0.016)
        _add_loft(body, [_oval_ring(0.000, 0.028, 0.028, -0.038, bx, n=8), _oval_ring(0.030, 0.034, 0.032, -0.034, bx, n=8)], "boot-sole", foot_b, smooth=False)
        sole_stations = [
            (0.000, 0.041, 0.156, 0.010),
            (0.015, 0.042, 0.157, 0.010),
        ]
        sole_rings = []
        for y, w, fz, bz in sole_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            sole_rings.append([
                (bx + w * (0.62 if math.cos(2 * math.pi * i / sh_segs) > 0.65 else 0.96) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, sole_rings, "boot-sole", foot_b, smooth=False)

        # Sculpted sleek pointed-toe cream Chelsea boot upper
        boot_stations = [
            (0.016, 0.039, 0.153, -0.048),
            (0.034, 0.040, 0.148, -0.050),
            (0.054, 0.037, 0.118, -0.046),
            (0.076, 0.034, 0.068, -0.042),
            (0.098, 0.032, 0.036, -0.038),
        ]
        boot_rings = []
        for y, w, fz, bz in boot_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            boot_rings.append([
                (bx + w * (0.60 if math.cos(2 * math.pi * i / sh_segs) > 0.65 else 0.95) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, boot_rings, "boot", foot_b)


def add_hare_tail(body: Body) -> None:
    """Fluffy bobbed brown-and-cream hare tail peeking neatly below the jacket hem."""
    _add_ellipsoid(body, (0.0, 0.785, -0.128), 0.038, 0.042, 0.048, "fur-light", "tail_1", segs=8, rings=5, tilt_x=0.35)
    _add_ellipsoid(body, (0.0, 0.805, -0.135), 0.028, 0.026, 0.038, "fur", "tail_1", segs=8, rings=5, tilt_x=0.35)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("hare-styles", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_head_and_ears(body)
    add_suit_and_boa(body)
    add_arms(body)
    add_legs_and_boots(body)
    add_hare_tail(body)

    body.finish("hare-styles", rig.object)

    style = Style(stride=0.92, knee=0.88, waddle=2.5, head=(3.0, -3.5, 2.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="holding-pen", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Hare Styles (#337), Holding Pen pop-heartthrob hare.")
    build(args.out, args.previews)
