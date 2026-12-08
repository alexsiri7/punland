"""Eggy Pop (#350), Co-op security guard rooster: a scrawny, sinewy, half-plucked rooster with
wild staring eyes ("he hasn't blinked yet"), flowing punk straw-blond hackle feathers escaping
beneath a peaked dark-navy Co-op security cap with silver shield badge, a muted high-vis
yellow-green vest with fitted silver reflective bands worn wide open over his bare plucked
chest, skinny black security trousers with a studded belt and walkie-talkie, heavy laced
combat boots, scraggly arched tail feathers, gripping a heavy Maglite security torch in his
right hand. About 1.66 m tall.

    blender -b --factory-startup --python art/blender/eggy-pop.py -- \\
        --out frontend/public/models/characters/eggy-pop.glb \\
        [--previews docs/screenshots/blender/eggy-pop]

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
    "plucked": "#C6987D",     # sinewy half-plucked tan-peach rooster skin
    "plucked-sh": "#A87B63",  # rib, collarbone & claw sinew contour accents
    "feather": "#8C7B68",     # wild straggly brownish-grey punk rooster feathers
    "feather-lt": "#CCC0AD",  # messy pale straw-blond punk hackle locks
    "comb": "#A83B3A",        # jagged crimson rooster comb & floppy wattles
    "beak": "#CFA04C",        # sharp alert golden-ochre beak
    "cap": "#272C3B",         # dark-navy peaked Co-op security guard cap
    "cap-visor": "#1C1E26",   # glossy dark cap peak & combat boot lug soles
    "hivis": "#B8B252",       # muted dusk high-vis yellow-chartreuse security vest
    "reflect": "#D6D8DE",     # silver-grey reflective high-vis bands & cap shield
    "vest-trim": "#31333E",   # dark vest piping, belt leather & boot laces
    "trousers": "#262730",    # ultra-skinny dark punk security trousers
    "boot": "#22232B",        # heavy black laced security combat boots
    "torch": "#2E303A",       # heavy cylindrical black Maglite security torch
    "torch-lens": "#FFE3A0",  # STYLE.md Bulb: glowing torch lens
    "eyes": "#F0ECE4",        # huge wide unblinking sclera ("he hasn't blinked yet")
    "pupils": "#141418",      # tiny intense staring pinpoint pupils
    "eye-shine": "#FFE3A0",   # STYLE.md Bulb: sharp manic catchlight
    "eyelids": "#B4866B",     # tense pulled-back upper eyelids (ready for face.ts blink/expressions!)
    "brows": "#4A3A32",       # wild manic eyebrows
    "mouth": "#2A1C1A",       # dark inner beak parting line for face.ts
}

HEIGHT = 1.66

BIPED = Biped(
    spine=(
        (0.0, 0.750, -0.012),  # hips (wiry long-legged stance)
        (0.0, 0.930, -0.004),  # skinny sinewy waist
        (0.0, 1.110, 0.012),   # hunched-forward punk chest
        (0.0, 1.255, 0.024),   # scrawny craned neck
        (0.0, 1.335, 0.030),   # wild-eyed head
        (0.0, HEIGHT, 0.015),  # crown (top of security cap & wild comb)
    ),
    arm=(
        (0.148, 1.155, 0.012),  # wiry bony shoulder
        (0.222, 0.965, 0.055),  # tense angular elbow
        (0.188, 0.875, 0.175),  # wiry wrist (right hand holds torch alertly!)
        (0.165, 0.865, 0.235),  # wing-claw tip
    ),
    leg=(
        (0.072, 0.735, -0.008),  # wiry hip
        (0.080, 0.415, 0.022),   # bony knee
        (0.082, 0.090, -0.010),  # ankle
        (0.082, 0.020, 0.132),   # combat boot toe
    ),
    back=(0.0, 1.100, -0.105),
    tail=((0.0, 0.760, -0.095), (0.0, 0.840, -0.220), (0.0, 0.895, -0.310)),
    hand=(0.176, 0.870, 0.205),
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
    row_parts: dict[int, str] | None = None,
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
        row_parts=row_parts,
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


def add_scrawny_head_and_security_cap(body: Body) -> None:
    """Scrawny craned half-plucked rooster head with expressive manic wide eyes (`eyes`,
    `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`), flowing punk straw-blond feather locks
    sweeping cleanly from under a peaked dark-navy Co-op security cap with bevelled shield
    badge and rebellious crimson comb."""
    # Lean sinewy craned rooster neck with prominent throat/tendon line
    neck_rings = [
        _oval_ring(1.182, 0.052, 0.048, 0.015, n=12),
        _oval_ring(1.248, 0.043, 0.041, 0.024, n=12),
        _oval_ring(1.300, 0.045, 0.044, 0.028, n=12),
        _oval_ring(1.340, 0.054, 0.058, 0.032, n=12),
    ]
    _add_loft(body, neck_rings, "plucked", blend((1.19, "chest"), (1.25, "neck"), (1.32, "head"), soft=0.03))
    # Subtle neck Adam's-apple / sinew cord
    _add_tube(body, [(0.0, 1.210, 0.056), (0.0, 1.275, 0.064), (0.0, 1.325, 0.072)], [0.008, 0.010, 0.008], "plucked-sh", blend((1.20, "chest"), (1.26, "neck"), (1.32, "head"), soft=0.03), sides=5)

    # Angular gaunt punk rooster skull with cheekbones & brow plane
    head_profile = [
        (1.334, 0.056, 0.064, 0.034),
        (1.380, 0.076, 0.088, 0.036),
        (1.428, 0.082, 0.092, 0.030),
        (1.474, 0.080, 0.088, 0.024),
        (1.508, 0.070, 0.078, 0.018),
        (1.536, 0.046, 0.052, 0.014),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in head_profile], "plucked", "head")

    # === LAYERED FLOWING PUNK-ROCK STRAW-BLOND FEATHER LOCKS ESCAPING BELOW CAP ===
    # Anchored tightly inside the cap rim and sweeping organically down around his jaw/neck!
    wild_skin = blend((1.22, "chest"), (1.36, "head"), soft=0.06)
    for sx in (1, -1):
        locks = [
            # Front cheek-framing Iggy rockstar lock sweeping down & slightly forward
            (
                [(sx * 0.074, 1.484, 0.024), (sx * 0.106, 1.412, 0.022), (sx * 0.122, 1.328, 0.012), (sx * 0.114, 1.252, 0.016)],
                [(0.022, 0.012), (0.020, 0.011), (0.015, 0.008), (0.004, 0.003)],
                "feather-lt",
            ),
            # Mid side layered lock flaring outward slightly
            (
                [(sx * 0.076, 1.480, -0.006), (sx * 0.118, 1.396, -0.022), (sx * 0.136, 1.300, -0.036), (sx * 0.126, 1.218, -0.032)],
                [(0.024, 0.013), (0.022, 0.012), (0.016, 0.009), (0.004, 0.003)],
                "feather",
            ),
            # Rear side mullet layer cascading behind shoulders
            (
                [(sx * 0.062, 1.474, -0.038), (sx * 0.098, 1.376, -0.068), (sx * 0.108, 1.272, -0.080), (sx * 0.094, 1.198, -0.074)],
                [(0.024, 0.013), (0.021, 0.011), (0.015, 0.008), (0.004, 0.003)],
                "feather-lt",
            ),
            # Upper-back neck feather lock
            (
                [(sx * 0.032, 1.472, -0.056), (sx * 0.056, 1.368, -0.092), (sx * 0.062, 1.258, -0.098), (sx * 0.052, 1.192, -0.090)],
                [(0.022, 0.012), (0.020, 0.011), (0.014, 0.008), (0.004, 0.003)],
                "feather",
            ),
        ]
        for pts, rads, mat in locks:
            _add_tube(body, pts, rads, mat, wild_skin, sides=6)
    # Center back punk feather cascade
    _add_tube(
        body,
        [(0.0, 1.474, -0.060), (0.004, 1.372, -0.098), (-0.006, 1.268, -0.106), (-0.010, 1.192, -0.098)],
        [(0.026, 0.013), (0.024, 0.012), (0.017, 0.009), (0.005, 0.003)],
        "feather-lt",
        wild_skin,
        sides=6,
    )

    # === SCULPTED PEAKED DARK-NAVY CO-OP SECURITY GUARD CAP ===
    cap_rings = [
        _oval_ring(1.478, 0.086, 0.096, 0.022, n=16),
        _oval_ring(1.504, 0.089, 0.099, 0.020, n=16),  # cap band top
        _oval_ring(1.542, 0.098, 0.108, 0.018, n=16),  # rising flared crown
        _oval_ring(1.586, 0.112, 0.118, 0.016, n=16),  # bold peaked security crown rim
        _oval_ring(1.606, 0.088, 0.094, 0.012, n=16),
        _oval_ring(1.610, 0.036, 0.040, 0.010, n=16),
    ]
    _add_loft(body, cap_rings, "cap", "head", row_parts={0: "reflect"})
    # Dark chin-strap cord with brass/silver side buttons above visor
    strap_pts = [
        (0.092 * math.sin(a), 1.494 + 0.005 * math.cos(a), 0.020 + 0.102 * math.cos(a))
        for a in (math.radians(-78 + 156 * i / 8) for i in range(9))
    ]
    _add_tube(body, strap_pts, [0.0045] * len(strap_pts), "cap-visor", "head", sides=5, smooth=False)
    # Sculpted heraldic silver Co-op security shield badge on cap front!
    body.hull(
        [
            (-0.020, 1.568, 0.120), (0.020, 1.568, 0.120),
            (-0.022, 1.540, 0.126), (0.022, 1.540, 0.126),
            (0.0, 1.516, 0.128),
            (-0.018, 1.566, 0.108), (0.018, 1.566, 0.108),
            (0.0, 1.516, 0.112),
        ],
        "reflect",
        "head",
    )
    # Curved glossy dark security cap visor jutting sharply forward
    v_outer, v_inner = [], []
    for rt in (0.0, 0.5, 1.0):
        ro, ri = [], []
        for c in range(9):
            u = (c / 8.0) * 2.0 - 1.0
            ang = u * math.radians(66.0)
            rad = 0.094 + rt * (0.098 * math.cos(ang * 0.7))
            vx = rad * math.sin(ang)
            vz = 0.020 + rad * math.cos(ang)
            vy = 1.484 - 0.018 * rt - 0.007 * (u * u) * rt
            ro.append((vx, vy, vz))
            ri.append((vx, vy - 0.009 * (1.0 - 0.3 * rt), vz))
        v_outer.append(ro)
        v_inner.append(ri)
    _add_solid_sheet(body, v_outer, v_inner, "cap-visor", "head", smooth=False)

    # Rebellious jagged 4-point crimson rooster comb bursting out the top of his security cap (HEIGHT = 1.66!)
    comb_spikes = [
        ((0.008, 1.594, 0.044), (0.012, 1.632, 0.056), (0.014, HEIGHT, 0.052), 0.016),
        ((-0.004, 1.598, 0.010), (-0.006, 1.634, 0.012), (-0.008, 1.656, 0.004), 0.017),
        ((0.010, 1.596, -0.026), (0.014, 1.628, -0.036), (0.018, 1.644, -0.046), 0.015),
        ((0.004, 1.588, -0.058), (0.008, 1.612, -0.072), (0.010, 1.624, -0.084), 0.013),
    ]
    for p0, p1, p2, r0 in comb_spikes:
        _add_tube(body, [p0, p1, p2], [(r0 * 0.55, r0), (r0 * 0.45, r0 * 0.72), (0.003, 0.004)], "comb", "head", sides=6)

    # === HUGE UNBLINKING WILD EYES with crisp `eye-shine` & tense `eyelids`! ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.045, 1.430, 0.104
        yaw = -sx * 0.28
        # Extra-large wide-open staring sclera
        _add_ellipsoid(body, (ex, ey, ez), 0.025, 0.027, 0.017, "eyes", "head", segs=10, rings=5, tilt_y=yaw)
        # Small intense pinpoint staring pupil
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.014), 0.0088, 0.0092, 0.006, "pupils", "head", segs=8, rings=4, tilt_y=yaw)
        # Sharp amber catchlight (`eye-shine`) bringing manic life to his stare
        _add_ellipsoid(body, (ex - 0.004, ey + 0.005, ez + 0.0175), 0.0040, 0.0040, 0.0025, "eye-shine", "head", segs=6, rings=3)
        # Slim tense pulled-back upper eyelid rim (`eyelids`) so his eyes stay wide in neutral & animate cleanly!
        _add_tube(
            body,
            [(ex - sx * 0.022, ey + 0.019, ez + 0.011), (ex, ey + 0.026, ez + 0.013), (ex + sx * 0.022, ey + 0.018, ez + 0.005)],
            [0.0038, 0.0048, 0.0038],
            "eyelids",
            "head",
            sides=5,
        )
        # Asymmetric manic brows (left cocked sky-high, right intensely furrowed)
        tilt_b = 0.012 if sx == 1 else -0.004
        _add_tube(
            body,
            [(sx * 0.018, 1.464 + tilt_b * 0.3, 0.112), (sx * 0.046, 1.471 + tilt_b, 0.109), (sx * 0.074, 1.460, 0.090)],
            [0.005, 0.0065, 0.0045],
            "brows",
            "head",
            sides=5,
        )

    # Sharp sculpted hooked rooster beak + dark inner `mouth` + twin crimson wattles
    _add_tube(body, [(0.0, 1.404, 0.104), (0.0, 1.398, 0.158), (0.0, 1.384, 0.204)], [(0.024, 0.020), (0.015, 0.012), (0.003, 0.003)], "beak", "head", sides=7, smooth=False)
    _add_tube(body, [(0.0, 1.376, 0.102), (0.0, 1.367, 0.148), (0.0, 1.362, 0.178)], [(0.018, 0.014), (0.011, 0.009), (0.003, 0.003)], "beak", "head", sides=7, smooth=False)
    # Dark inner beak mouth opening (`mouth` for face.ts!)
    _add_tube(body, [(-0.016, 1.385, 0.118), (0.0, 1.382, 0.152), (0.016, 1.385, 0.118)], [0.005, 0.007, 0.005], "mouth", "head", sides=5)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.017, 1.340, 0.114), 0.013, 0.027, 0.012, "comb", "head", segs=7, rings=4, tilt_z=-sx * 0.18)


def add_sinewy_torso_and_open_hivis_vest(body: Body) -> None:
    """Scrawny bare half-plucked sinewy rooster torso wearing a tailored high-vis security
    vest with FITTED flat silver reflective safety bands WIDE OPEN over his bare ribs."""
    torso_levels = [
        (0.770, 0.100, 0.078, -0.008),
        (0.875, 0.092, 0.072, -0.002),  # ultra-lean Iggy waist
        (0.995, 0.112, 0.086, 0.006),   # ribcage
        (1.115, 0.124, 0.090, 0.012),   # wiry chest & pectoral plane
        (1.168, 0.104, 0.076, 0.014),   # collarbone slope
        (1.198, 0.064, 0.056, 0.015),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in torso_levels], "plucked", TORSO_SKIN)

    # Defined sinewy rib ridges + angular collarbones
    for sx in (1, -1):
        _add_tube(body, [(sx * 0.014, 1.158, 0.080), (sx * 0.096, 1.162, 0.054)], [0.007, 0.006], "plucked-sh", "chest", sides=5)
        for ry, rx_r, rz_r in ((1.038, 0.064, 0.088), (0.986, 0.060, 0.084), (0.936, 0.054, 0.078)):
            _add_tube(body, [(sx * 0.018, ry, rz_r), (sx * rx_r, ry - 0.010, rz_r - 0.016)], [0.0055, 0.0045], "plucked-sh", TORSO_SKIN, sides=5)

    # Low-slung skinny dark security trousers pelvis + studded belt + belt walkie-talkie
    pelvis_rings = [
        _oval_ring(0.675, 0.106, 0.084, -0.010, n=14),
        _oval_ring(0.755, 0.109, 0.086, -0.008, n=14),
        _oval_ring(0.812, 0.105, 0.082, -0.006, n=14),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN)
    _add_loft(body, [_oval_ring(0.788, 0.111, 0.089, -0.006, n=14), _oval_ring(0.822, 0.111, 0.089, -0.006, n=14)], "vest-trim", TORSO_SKIN, smooth=False)
    # Silver belt buckle & punk belt studs
    _add_box(body, (0.0, 0.805, 0.087), 0.022, 0.018, 0.007, "reflect", TORSO_SKIN)
    for deg in (-55, -30, 30, 55, 110, -110):
        a = math.radians(deg)
        _add_ellipsoid(body, (0.113 * math.sin(a), 0.805, -0.006 + 0.091 * math.cos(a)), 0.005, 0.005, 0.004, "reflect", TORSO_SKIN, segs=5, rings=3, smooth=False)
    # Security walkie-talkie clipped to left hip of belt
    _add_box(body, (0.118, 0.785, 0.010), 0.017, 0.042, 0.023, "torch", "hips")
    _add_box(body, (0.134, 0.798, 0.010), 0.003, 0.014, 0.012, "reflect", "hips")
    _add_tube(body, [(0.122, 0.826, 0.010), (0.126, 0.920, 0.004)], [0.004, 0.0025], "torch", "hips", sides=5)

    # === HIGH-VIS YELLOW-GREEN SECURITY VEST WITH FITTED FLUSH REFLECTIVE BANDS! ===
    # Build vest + embedded flush reflective tape rows cleanly in one watertight shell so NOTHING floats!
    v_levels = [
        # (y, rx, rz, z_off, gap_deg, row_material)
        (0.816, 0.122, 0.098, -0.004, 48, "vest-trim"),  # dark bottom piping trim
        (0.830, 0.122, 0.098, -0.003, 47, "hivis"),
        (0.868, 0.121, 0.098, -0.002, 46, "reflect"),    # lower flush reflective band!
        (0.902, 0.121, 0.098, -0.001, 45, "hivis"),
        (0.968, 0.126, 0.101, 0.003, 44, "reflect"),     # upper flush reflective band!
        (1.002, 0.129, 0.103, 0.005, 43, "hivis"),
        (1.085, 0.136, 0.105, 0.008, 42, "hivis"),
        (1.148, 0.138, 0.104, 0.010, 42, "hivis"),
        (1.188, 0.090, 0.080, 0.012, 46, "vest-trim"),   # collar edge
    ]
    bm = body.bm
    n_arc = 16
    outer_rows, inner_rows = [], []
    thk = 0.008
    for y, vrx, vrz, z_off, gap_deg, mat_r in v_levels:
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        bump = 0.0022 if mat_r == "reflect" else 0.0
        o_row, i_row = [], []
        for i in range(n_arc + 1):
            ang = a_start + (i / n_arc) * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            o_row.append(bm.verts.new(blender(((vrx + bump) * sa, y, z_off + (vrz + bump) * ca))))
            i_row.append(bm.verts.new(blender(((vrx - thk) * sa, y, z_off + (vrz - thk) * ca))))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    buckets: dict[str, list[bmesh.types.BMFace]] = {}
    all_vfaces: list[bmesh.types.BMFace] = []
    for r in range(len(v_levels) - 1):
        row_mat = v_levels[r][5]
        for i in range(n_arc):
            fo = bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i]))
            fi = bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1]))
            buckets.setdefault(row_mat, []).append(fo)
            buckets.setdefault("hivis", []).append(fi)
            all_vfaces.extend((fo, fi))
    for i in range(n_arc):
        fb = bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1]))
        ft = bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i]))
        buckets.setdefault("vest-trim", []).extend((fb, ft))
        all_vfaces.extend((fb, ft))
    for r in range(len(v_levels) - 1):
        fl = bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0]))
        fr = bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1]))
        buckets.setdefault("vest-trim", []).extend((fl, fr))
        all_vfaces.extend((fl, fr))
    bmesh.ops.recalc_face_normals(bm, faces=all_vfaces)
    for m_name, fl in buckets.items():
        _assign_part_and_skin(body, fl, m_name, TORSO_SKIN, smooth=(m_name == "hivis"), recalc_normals=False)

    # Flush vertical reflective shoulder stripes hugging the vest shoulders cleanly!
    for sx in (1, -1):
        _add_tube(
            body,
            [
                (sx * 0.094, 1.000, 0.080),
                (sx * 0.096, 1.135, 0.078),
                (sx * 0.086, 1.186, 0.012),
                (sx * 0.096, 1.130, -0.072),
                (sx * 0.094, 1.000, -0.082),
            ],
            [(0.013, 0.004)] * 5,
            "reflect",
            TORSO_SKIN,
            sides=4,
            smooth=False,
        )


def add_scrawny_arms_and_torch(body: Body) -> None:
    """Bony half-plucked sinewy rooster arms with sculpted clawed hands (thumb + 4 curled
    fingers) gripping a heavy black Maglite security torch in his right hand."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        arm_skin = blend((0.0, hand_b), (wr.y, f_arm), (el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        # Bony plucked shoulder & sinewy arm with smooth elbow joint
        _add_ellipsoid(body, tuple(sh), 0.032, 0.032, 0.030, "plucked", blend((sh.y - 0.03, u_arm), (sh.y + 0.02, "chest"), soft=0.03), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.027, 0.023, 0.023], "plucked", arm_skin, sides=8)
        palm = wr.lerp(ft, 0.44)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr), tuple(palm)], [0.023, 0.020, 0.018, 0.020], "plucked", arm_skin, sides=8)

        # Tidy swept-back punk elbow feather tuft (integrated along back of elbow!)
        e_base = el + Vector((sx * 0.008, -0.004, -0.016))
        _add_tube(body, [tuple(e_base), tuple(e_base + Vector((sx * 0.022, -0.012, -0.036)))], [0.008, 0.0025], "feather", f_arm, sides=5)

        # Sculpted bony chicken-claw hand: palm + opposable thumb + 4 curved fingers!
        h_dir = (ft - wr).normalized()
        up_h = Vector((0.0, 1.0, 0.0))
        side_h = h_dir.cross(up_h).normalized()
        up_h = side_h.cross(h_dir).normalized()

        _add_ellipsoid(body, tuple(palm), 0.022, 0.020, 0.025, "plucked", hand_b, segs=8, rings=5)
        curl = 0.024 if side == "r" else 0.014
        for lat, flen in ((-0.014, 0.044), (-0.005, 0.050), (0.005, 0.048), (0.014, 0.040)):
            f0 = palm + h_dir * 0.018 + side_h * (sx * lat)
            f1 = f0 + h_dir * (flen * 0.55) - up_h * (curl * 0.4)
            f2 = f1 + h_dir * (flen * 0.45) - up_h * curl
            _add_tube(body, [tuple(f0), tuple(f1), tuple(f2)], [0.0062, 0.0050, 0.0032], "plucked-sh", hand_b, sides=5)
        # Opposable thumb
        t0 = palm + h_dir * 0.004 - side_h * (sx * 0.018) + up_h * 0.008
        t1 = t0 + h_dir * 0.020 - side_h * (sx * 0.010) + up_h * 0.006
        t2 = t1 + h_dir * 0.015 - up_h * 0.004
        _add_tube(body, [tuple(t0), tuple(t1), tuple(t2)], [0.0070, 0.0055, 0.0035], "plucked-sh", hand_b, sides=5)

        # === HEAVY BLACK SECURITY TORCH (Maglite) in RIGHT hand (`side == "r"`) ===
        if side == "r":
            t_dir = Vector((-0.10, 0.22, 0.97)).normalized()
            grip_c = palm + h_dir * 0.018 - up_h * 0.008
            t_back = grip_c - t_dir * 0.140
            t_mid = grip_c + t_dir * 0.072
            t_head = grip_c + t_dir * 0.124
            _add_tube(
                body,
                [tuple(t_back), tuple(t_back + t_dir * 0.015), tuple(t_mid), tuple(t_mid + t_dir * 0.014), tuple(t_head)],
                [0.018, 0.021, 0.021, 0.026, 0.036],
                "torch",
                hand_b,
                sides=10,
                smooth=False,
                row_parts={0: "reflect", 3: "reflect"},
            )
            # Glowing warm-amber bulb lens on front
            _add_ellipsoid(body, tuple(t_head + t_dir * 0.003), 0.030, 0.030, 0.010, "torch-lens", hand_b, segs=10, rings=4, smooth=False)


def add_skinny_legs_tail_and_boots(body: Body) -> None:
    """Ultra-skinny black punk security trousers, sculpted lace-up chunky combat boots grounded
    flush at y=0 (separate lug sole, toe cap, ankle shaft & laces), and layered arched tail feathers."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"
        leg_skin = blend((0.0, foot_b), (ank.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        # Ultra-skinny punk trousers with knee & ankle taper
        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ank, 0.5)), tuple(ank + Vector((0, 0.04, 0)))],
            [0.050, 0.043, 0.039, 0.036, 0.034],
            "trousers",
            leg_skin,
            sides=10,
        )

        # SCULPTED CHUNKY LACE-UP COMBAT BOOTS grounded flush at y = 0.000!
        bx = ank.x
        ankle_skin = blend((0.0, foot_b), (0.105, shin_b), soft=0.025)
        # Tall laced boot shaft
        shaft_rings = [
            _oval_ring(0.058, 0.043, 0.048, ank.z + 0.006, bx, n=10),
            _oval_ring(0.105, 0.042, 0.046, ank.z + 0.002, bx, n=10),
            _oval_ring(0.155, 0.044, 0.046, ank.z, bx, n=10),
        ]
        _add_loft(body, shaft_rings, "boot", ankle_skin)

        # Sculpted boot vamp & chunky rounded combat toe box
        boot_stations = [
            (0.024, 0.046, 0.146, -0.052),
            (0.042, 0.047, 0.144, -0.054),
            (0.062, 0.044, 0.120, -0.050),
            (0.082, 0.040, 0.072, -0.044),
        ]
        sh_segs = 10
        boot_rings = []
        for y, w, fz, bz in boot_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            boot_rings.append([
                (bx + w * (0.90 + 0.10 * math.cos(2 * math.pi * i / sh_segs)) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, boot_rings, "boot", foot_b)

        # Chunky lugged combat outsole & heel step flush at y = 0.000!
        sole_stations = [
            (0.000, 0.049, 0.151, -0.056),
            (0.015, 0.050, 0.152, -0.057),
            (0.026, 0.049, 0.149, -0.055),
        ]
        sole_rings = []
        for y, w, fz, bz in sole_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            sole_rings.append([
                (bx + w * (0.90 + 0.10 * math.cos(2 * math.pi * i / sh_segs)) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, sole_rings, "cap-visor", foot_b, smooth=False)

        # Crisp punk combat boot laces & silver eyelets!
        for ly, lz, hw, l_skin in (
            (0.136, 0.044, 0.020, ankle_skin),
            (0.114, 0.046, 0.021, ankle_skin),
            (0.092, 0.054, 0.022, ankle_skin),
            (0.072, 0.082, 0.024, foot_b),
        ):
            _add_tube(body, [(bx - hw, ly, lz - 0.004), (bx, ly + 0.003, lz + 0.004), (bx + hw, ly, lz - 0.004)], [0.0032, 0.0036, 0.0032], "reflect", l_skin, sides=4, smooth=False)

    # 4 arched crooked punk rooster tail feathers fanning cleanly off tail_1!
    for tx, ty_p, tz_b, mat_t in (
        (0.004, 0.180, 0.235, "feather"),
        (0.052, 0.130, 0.205, "feather-lt"),
        (-0.048, 0.115, 0.195, "feather-lt"),
        (0.018, 0.065, 0.180, "feather"),
    ):
        _add_tube(
            body,
            [
                (0.0, 0.755, -0.090),
                (tx * 0.45, 0.755 + ty_p * 0.65, -0.090 - tz_b * 0.48),
                (tx * 0.85, 0.755 + ty_p * 0.96, -0.090 - tz_b * 0.82),
                (tx, 0.755 + ty_p * 0.88, -0.090 - tz_b),
            ],
            [(0.018, 0.010), (0.016, 0.009), (0.011, 0.006), (0.003, 0.002)],
            mat_t,
            "tail_1",
            sides=6,
        )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("eggy-pop", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_scrawny_head_and_security_cap(body)
    add_sinewy_torso_and_open_hivis_vest(body)
    add_scrawny_arms_and_torch(body)
    add_skinny_legs_tail_and_boots(body)

    body.finish("eggy-pop", rig.object)

    style = Style(stride=1.00, knee=0.95, waddle=5.5, head=(5.0, -6.0, 4.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Eggy Pop (#350), Co-op security guard rooster.")
    build(args.out, args.previews)
