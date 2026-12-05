"""Eggy Pop (#350), Co-op security guard rooster: a scrawny, sinewy, half-plucked rooster with
wild unblinking eyes, straggly punk hackle feathers escaping beneath a tilted dark-navy
security cap with silver badge, a muted high-vis yellow-green vest with silver reflective
stripes worn wide open over his bare plucked chest, skinny black security trousers with a
studded belt, heavy combat boots, scraggly crooked tail feathers, gripping a heavy security
torch in his right hand. About 1.66 m tall.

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
    "plucked-sh": "#A87B63",  # rib & collarbone sinew contour accents
    "feather": "#8C7B68",     # wild straggly brownish-grey punk rooster feathers
    "feather-lt": "#CCC0AD",  # messy pale hackle tufts poking out wildly
    "comb": "#A83B3A",        # jagged crimson rooster comb & floppy wattles
    "beak": "#CFA04C",        # sharp alert golden-ochre beak
    "cap": "#272C3B",         # dark-navy peaked Co-op security guard cap
    "cap-visor": "#1C1E26",   # glossy dark cap peak & combat boot soles
    "hivis": "#B8B252",       # muted dusk high-vis yellow-chartreuse security vest
    "reflect": "#D6D8DE",     # silver-grey reflective high-vis stripes & cap badge
    "vest-trim": "#31333E",   # dark vest piping & belt leather
    "trousers": "#262730",    # ultra-skinny dark security trousers
    "boot": "#22232B",        # heavy black security combat boots
    "torch": "#2E303A",       # heavy cylindrical black Maglite security torch
    "torch-lens": "#FFE3A0",  # STYLE.md Bulb: glowing torch lens
    "eyes": "#F0ECE4",        # huge wide unblinking sclera ("he hasn't blinked yet")
    "pupils": "#141418",      # tiny intense staring pinpoint pupils
    "brows": "#4A3A32",       # wild manic eyebrows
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
        (0.072, 0.735, -0.008), # wiry hip
        (0.080, 0.415, 0.022),  # bony knee
        (0.082, 0.090, -0.010), # ankle
        (0.082, 0.020, 0.132),  # combat boot toe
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


def add_scrawny_head_and_security_cap(body: Body) -> None:
    """Scrawny craned half-plucked rooster head with huge unblinking wide eyes, wild straggly
    Iggy-style feathers escaping beneath a tilted dark-navy Co-op security cap."""
    # Long scrawny craned plucked rooster neck
    neck_rings = [
        _oval_ring(1.185, 0.048, 0.046, 0.016, n=12),
        _oval_ring(1.255, 0.042, 0.040, 0.024, n=12),
        _oval_ring(1.330, 0.048, 0.046, 0.030, n=12),
    ]
    _add_loft(body, neck_rings, "plucked", blend((1.19, "chest"), (1.25, "neck"), (1.32, "head"), soft=0.03))

    # Lean gaunt angular rooster skull
    head_rings = [
        _oval_ring(1.335, 0.056, 0.062, 0.034, n=14),
        _oval_ring(1.385, 0.078, 0.086, 0.034, n=14),
        _oval_ring(1.440, 0.082, 0.090, 0.028, n=14),
        _oval_ring(1.495, 0.074, 0.082, 0.022, n=14),
        _oval_ring(1.532, 0.048, 0.054, 0.016, n=14),
    ]
    _add_loft(body, head_rings, "plucked", "head")

    # === WILD STRAGGLY IGGY-STYLE PUNK FEATHERS ESCAPING BELOW SECURITY CAP ===
    wild_skin = blend((1.22, "chest"), (1.36, "head"), soft=0.06)
    wild_locks = [
        # Long scraggly side hair-feathers sticking out wildly left & right!
        ([(0.072, 1.470, 0.020), (0.125, 1.385, 0.005), (0.155, 1.280, -0.010), (0.140, 1.195, -0.005)], "feather"),
        ([(-0.072, 1.470, 0.020), (-0.125, 1.385, 0.005), (-0.155, 1.280, -0.010), (-0.140, 1.195, -0.005)], "feather"),
        ([(0.064, 1.455, -0.020), (0.115, 1.345, -0.055), (0.130, 1.225, -0.072)], "feather-lt"),
        ([(-0.064, 1.455, -0.020), (-0.115, 1.345, -0.055), (-0.130, 1.225, -0.072)], "feather-lt"),
        # Back-of-neck messy straggly mullet feathers
        ([(0.000, 1.465, -0.048), (0.010, 1.350, -0.095), (-0.015, 1.210, -0.105)], "feather"),
        ([(0.035, 1.455, -0.045), (0.068, 1.325, -0.092), (0.088, 1.215, -0.085)], "feather-lt"),
        ([(-0.035, 1.455, -0.045), (-0.068, 1.325, -0.092), (-0.088, 1.215, -0.085)], "feather"),
        # Stray crooked feathers poking wildly off cheekbones/neck
        ([(0.062, 1.285, 0.018), (0.112, 1.305, 0.028)], "feather-lt"),
        ([(-0.058, 1.255, 0.022), (-0.105, 1.270, 0.036)], "feather"),
    ]
    for pts, mat in wild_locks:
        rads = [0.020, 0.016, 0.012, 0.004][: len(pts)]
        _add_tube(body, pts, rads, mat, wild_skin, sides=6)

    # === TILTED DARK-NAVY CO-OP SECURITY GUARD CAP (peaked cap + silver badge + jagged comb poking out!) ===
    cap_rings = [
        _oval_ring(1.482, 0.088, 0.098, 0.022, n=14),
        _oval_ring(1.525, 0.092, 0.102, 0.018, n=14),
        _oval_ring(1.582, 0.106, 0.112, 0.015, n=14),  # flared peaked security crown!
        _oval_ring(1.608, 0.082, 0.088, 0.012, n=14),
    ]
    _add_loft(body, cap_rings, "cap", "head")
    # Silver security cap band + shiny silver shield badge on front!
    _add_loft(body, [_oval_ring(1.485, 0.092, 0.101, 0.022, n=14), _oval_ring(1.505, 0.093, 0.102, 0.021, n=14)], "reflect", "head")
    _add_box(body, (0.0, 1.545, 0.124), 0.020, 0.024, 0.008, "reflect", "head")
    # Stiff glossy dark security cap visor jutting forward
    visor_pts = [
        (-0.082, 1.484, 0.085), (0.082, 1.484, 0.085),
        (-0.068, 1.472, 0.185), (0.068, 1.472, 0.185),
        (0.0, 1.470, 0.198),
        (-0.080, 1.498, 0.088), (0.080, 1.498, 0.088),
        (-0.062, 1.482, 0.182), (0.062, 1.482, 0.182),
        (0.0, 1.480, 0.195),
    ]
    body.hull(visor_pts, "cap-visor", "head")

    # Jagged wild crimson comb spikes poking rebelliously out the top/side of his security cap (reaches HEIGHT = 1.66!)
    for dx_c, cz_c, top_y in ((0.012, 0.035, 1.660), (-0.010, -0.005, 1.652), (0.028, -0.042, 1.635)):
        _add_tube(body, [(dx_c, 1.595, cz_c), (dx_c * 1.4, top_y, cz_c + 0.010)], [0.015, 0.004], "comb", "head", sides=5)

    # === HUGE UNBLINKING WILD EYES ("He hasn't blinked yet.") ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.044, 1.430, 0.104
        # Extra-large wide-open staring sclera!
        _add_ellipsoid(body, (ex, ey, ez), 0.026, 0.028, 0.018, "eyes", "head", segs=9, rings=5, tilt_y=-sx * 0.28)
        # Small intense pinpoint staring pupil!
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.014), 0.009, 0.009, 0.006, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.28)
        # Asymmetric manic brows (left cocked sky-high, right intensely furrowed!)
        tilt_b = 0.012 if sx == 1 else -0.004
        _add_tube(
            body,
            [(sx * 0.018, 1.462 + tilt_b * 0.3, 0.114), (sx * 0.046, 1.468 + tilt_b, 0.110), (sx * 0.074, 1.458, 0.092)],
            [0.005, 0.006, 0.0045],
            "brows",
            "head",
            sides=5,
        )

    # Sharp alert slightly open rooster beak + floppy twin wattles
    _add_tube(body, [(0.0, 1.402, 0.108), (0.0, 1.396, 0.165), (0.0, 1.384, 0.204)], [0.026, 0.015, 0.004], "beak", "head", sides=7)
    _add_tube(body, [(0.0, 1.376, 0.104), (0.0, 1.366, 0.152), (0.0, 1.362, 0.178)], [0.019, 0.011, 0.003], "beak", "head", sides=7)
    for sx in (1, -1):
        _add_ellipsoid(body, (sx * 0.018, 1.340, 0.116), 0.014, 0.028, 0.013, "comb", "head", segs=6, rings=4, tilt_z=-sx * 0.18)


def add_sinewy_torso_and_open_hivis_vest(body: Body) -> None:
    """Scrawny bare half-plucked sinewy rooster torso wearing a high-vis yellow-green security
    vest with silver reflective stripes WIDE OPEN over nothing."""
    # Lean wiry bare half-plucked torso (narrow concave waist, prominent sinewy ribcage!)
    torso_levels = [
        (0.770, 0.098, 0.076, -0.008),
        (0.885, 0.092, 0.072, -0.002),  # ultra-lean Iggy waist
        (1.010, 0.110, 0.084, 0.006),   # ribcage
        (1.125, 0.122, 0.088, 0.012),   # bony chest
        (1.195, 0.068, 0.058, 0.015),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in torso_levels], "plucked", TORSO_SKIN)

    # Subtle sinewy rib ridges + collarbone + stray plucked chest feathers!
    for ry, rx_r, rz_r in ((1.035, 0.064, 0.088), (0.985, 0.060, 0.084), (0.935, 0.054, 0.078)):
        for sx in (1, -1):
            _add_tube(body, [(sx * 0.018, ry, rz_r), (sx * rx_r, ry - 0.012, rz_r - 0.014)], [0.006, 0.005], "plucked-sh", TORSO_SKIN, sides=5)
    # Stray scraggly plucked tufts sticking wildly out of bare shoulders/chest
    for p0, p1, mat in (
        ((0.032, 1.135, 0.086), (0.055, 1.160, 0.118), "feather-lt"),
        ((-0.025, 1.075, 0.092), (-0.048, 1.095, 0.122), "feather"),
        ((0.015, 0.960, 0.084), (0.036, 0.940, 0.112), "feather-lt"),
    ):
        _add_tube(body, [p0, p1], [0.007, 0.002], mat, TORSO_SKIN, sides=5)

    # Low-slung skinny dark security trousers pelvis + studded security belt + radio clip!
    pelvis_rings = [
        _oval_ring(0.675, 0.106, 0.084, -0.010, n=12),
        _oval_ring(0.755, 0.108, 0.086, -0.008, n=12),
        _oval_ring(0.810, 0.104, 0.082, -0.006, n=12),
    ]
    _add_loft(body, pelvis_rings, "trousers", TORSO_SKIN)
    _add_loft(body, [_oval_ring(0.790, 0.110, 0.088, -0.006, n=14), _oval_ring(0.822, 0.110, 0.088, -0.006, n=14)], "vest-trim", TORSO_SKIN)
    _add_box(body, (0.0, 0.806, 0.086), 0.022, 0.018, 0.008, "reflect", TORSO_SKIN)
    # Security walkie-talkie clipped to left hip of belt!
    _add_box(body, (0.118, 0.785, 0.010), 0.018, 0.042, 0.024, "torch", "hips")
    _add_tube(body, [(0.122, 0.825, 0.010), (0.126, 0.915, 0.005)], [0.004, 0.003], "torch", "hips", sides=5)

    # === HIGH-VIS YELLOW-GREEN SECURITY VEST WORN WIDE OPEN OVER NOTHING! ===
    bm = body.bm
    v_levels = [
        (0.815, 0.124, 0.100, -0.004, 48),   # wide open front revealing bare sinewy belly/ribs!
        (0.925, 0.122, 0.098, 0.000, 44),
        (1.035, 0.132, 0.104, 0.006, 42),
        (1.138, 0.142, 0.106, 0.010, 42),
        (1.188, 0.092, 0.082, 0.012, 46),
    ]
    n_arc = 14
    outer_rows, inner_rows = [], []
    thk = 0.009
    for y, vrx, vrz, z_off, gap_deg in v_levels:
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        o_row, i_row = [], []
        for i in range(n_arc + 1):
            ang = a_start + (i / n_arc) * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            o_row.append(bm.verts.new(blender((vrx * sa, y, z_off + vrz * ca))))
            i_row.append(bm.verts.new(blender(((vrx - thk) * sa, y, z_off + (vrz - thk) * ca))))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    vfaces: list[bmesh.types.BMFace] = []
    for r in range(len(v_levels) - 1):
        for i in range(n_arc):
            vfaces.append(bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i])))
            vfaces.append(bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1])))
    for i in range(n_arc):
        vfaces.append(bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1])))
        vfaces.append(bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i])))
    for r in range(len(v_levels) - 1):
        vfaces.append(bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0])))
        vfaces.append(bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1])))
    _assign_part_and_skin(body, vfaces, "hivis", TORSO_SKIN, smooth=True)

    # Twin horizontal SILVER REFLECTIVE SAFETY STRIPES wrapping around open high-vis vest!
    for sy, srx, srz, szo in ((0.885, 0.129, 0.104, -0.001), (0.985, 0.134, 0.108, 0.004)):
        pts = []
        for i in range(13):
            ang = math.radians(46.0 + 268.0 * i / 12.0)
            pts.append((srx * math.sin(ang), sy, szo + srz * math.cos(ang)))
        _add_tube(body, pts, [0.013] * len(pts), "reflect", TORSO_SKIN, sides=6)

    # Vertical silver reflective shoulder straps over front & back of vest!
    for sx in (1, -1):
        _add_tube(
            body,
            [(sx * 0.095, 0.990, 0.082), (sx * 0.095, 1.135, 0.080), (sx * 0.088, 1.188, 0.012), (sx * 0.095, 1.125, -0.076), (sx * 0.095, 0.990, -0.088)],
            [0.012] * 5,
            "reflect",
            TORSO_SKIN,
            sides=5,
        )


def add_scrawny_arms_and_torch(body: Body) -> None:
    """Bony half-plucked sinewy rooster arms with stray wild elbow feathers, gripping a heavy
    black Co-op security torch with a glowing amber bulb in his right hand."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Scrawny bony bare plucked upper arm & forearm
        _add_ellipsoid(body, tuple(sh), 0.032, 0.032, 0.030, "plucked", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4)
        _add_tube(body, [tuple(sh), tuple(el)], [0.026, 0.022], "plucked", u_arm, sides=7)
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(wr), tuple(palm)], [0.022, 0.018, 0.020], "plucked", f_arm, sides=7)
        _add_ellipsoid(body, tuple(palm), 0.022, 0.020, 0.026, "plucked", hand_b, segs=7, rings=4)

        # Stray wild half-plucked wing feathers sticking crazily off elbows & forearms!
        for k, (dy_f, dz_f, mat_f) in enumerate(((0.022, -0.042, "feather"), (-0.018, -0.055, "feather-lt"))):
            base = el.lerp(wr, 0.25 + k * 0.30)
            _add_tube(body, [tuple(base), tuple(base + Vector((sx * 0.045, dy_f, dz_f)))], [0.010, 0.003], mat_f, f_arm, sides=5)

        # Bony clawed wing-fingers
        w_dir = (ft - wr).normalized()
        for dy_f in (0.010, 0.0, -0.010):
            _add_tube(body, [tuple(palm + Vector((0, dy_f, 0))), tuple(palm + w_dir * 0.055 + Vector((0, dy_f, 0)))], [0.007, 0.003], "plucked-sh", hand_b, sides=5)

        # === HEAVY BLACK SECURITY TORCH (Maglite) in RIGHT hand (`side == "r"`) ===
        if side == "r":
            t_dir = Vector((-0.10, 0.22, 0.97)).normalized()
            t_back = palm - t_dir * 0.135
            t_mid = palm + t_dir * 0.075
            t_head = palm + t_dir * 0.125
            # Heavy cylindrical black torch handle
            _add_tube(body, [tuple(t_back), tuple(t_mid)], [0.020, 0.022], "torch", hand_b, sides=8)
            # Flared silver-rimmed flashlight bezel head
            _add_tube(body, [tuple(t_mid), tuple(t_head)], [0.024, 0.036], "torch", hand_b, sides=8)
            # Glowing warm-amber bulb lens on front!
            _add_ellipsoid(body, tuple(t_head + t_dir * 0.003), 0.030, 0.030, 0.012, "torch-lens", hand_b, segs=8, rings=4)


def add_skinny_legs_tail_and_boots(body: Body) -> None:
    """Ultra-skinny black punk security trousers, heavy chunky lace-up combat boots grounded at
    y=0, and 3 wild crooked half-plucked tail feathers!"""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Ultra-skinny punk trousers
        _add_tube(body, [tuple(hip + Vector((0, 0.02, 0))), tuple(knee)], [0.048, 0.038], "trousers", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), tuple(ank + Vector((0, 0.045, 0)))], [0.038, 0.032], "trousers", shin_b, sides=8)

        # Heavy chunky black combat boots (taller shaft, thick lug sole flush at y = 0.000!)
        bx = ank.x
        _add_loft(
            body,
            [_oval_ring(0.055, 0.042, 0.046, ank.z + 0.006, bx, n=10), _oval_ring(0.145, 0.042, 0.044, ank.z, bx, n=10)],
            "boot",
            foot_b,
        )
        boot_pts = [
            (bx - 0.044, 0.022, -0.050), (bx + 0.044, 0.022, -0.050),
            (bx - 0.048, 0.022, 0.055),  (bx + 0.048, 0.022, 0.055),
            (bx - 0.038, 0.022, 0.130),  (bx + 0.038, 0.022, 0.130),
            (bx, 0.024, 0.146),
            (bx - 0.040, 0.072, -0.042), (bx + 0.040, 0.072, -0.042),
            (bx - 0.042, 0.068, 0.052),  (bx + 0.042, 0.068, 0.052),
            (bx - 0.032, 0.056, 0.120),  (bx + 0.032, 0.056, 0.120),
            (bx, 0.048, 0.138),
        ]
        faces = body.hull(boot_pts, "boot", foot_b)
        for f in faces:
            f.smooth = True

        sole_pts = [
            (bx - 0.046, 0.000, -0.052), (bx + 0.046, 0.000, -0.052),
            (bx - 0.050, 0.000, 0.056),  (bx + 0.050, 0.000, 0.056),
            (bx - 0.040, 0.000, 0.134),  (bx + 0.040, 0.000, 0.134),
            (bx, 0.000, 0.150),
            (bx - 0.045, 0.024, -0.051), (bx + 0.045, 0.024, -0.051),
            (bx - 0.049, 0.024, 0.055),  (bx + 0.049, 0.024, 0.055),
            (bx - 0.039, 0.024, 0.132),  (bx + 0.039, 0.024, 0.132),
            (bx, 0.024, 0.148),
        ]
        body.hull(sole_pts, "cap-visor", foot_b)

    # 3 crooked scraggly wild half-plucked rooster tail feathers!
    for tx, ty_p, tz_b, mat_t in (
        (0.005, 0.165, 0.225, "feather"),
        (0.055, 0.115, 0.195, "feather-lt"),
        (-0.048, 0.075, 0.175, "feather"),
    ):
        _add_tube(
            body,
            [(0.0, 0.755, -0.090), (tx * 0.5, 0.755 + ty_p * 0.7, -0.090 - tz_b * 0.55), (tx, 0.755 + ty_p, -0.090 - tz_b)],
            [0.016, 0.012, 0.003],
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
