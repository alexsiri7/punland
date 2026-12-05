"""Kale-ie Jenner (#358), Online Trending beauty influencer: a tall frilly dark-green curly
kale leaf with pale sage midrib, ruffled curly leaf edges, bored half-lidded eyes with long
dramatic lashes, big glossy pouty lip-kit lips, oversized gold hoop earrings, a sleek muted
dusk-violet mini-dress and heels, holding a glowing selfie smartphone at arm's length,
standing atop a dark-UI chrome Trending pedestal bearing a Verified blue-tick rosette.
About 1.74 m tall (including pedestal).

    blender -b --factory-startup --python art/blender/kale-ie-jenner.py -- \\
        --out frontend/public/models/characters/kale-ie-jenner.glb \\
        [--previews docs/screenshots/blender/kale-ie-jenner]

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
    "kale-dark": "#284433",    # deep curly kale leaf body (STYLE.md Stem family)
    "kale-mid": "#3E5E44",     # STYLE.md Leaf: ruffled kale leaf frills
    "kale-frill": "#527855",   # lighter outer curly kale leaf ridges
    "kale-stalk": "#78956E",   # pale fibrous kale midrib & slender stalk limbs
    "dress": "#705F84",        # muted dusk Poster-violet influencer bodycon mini-dress
    "dress-trim": "#8A7FA8",   # STYLE.md Poster violet: bodice trim & strappy heels
    "gold": "#E3C58A",         # STYLE.md Sign gold: oversized hoop earrings & belt accent
    "lips": "#B55262",         # big plump glossy lip-kit pouty mauve-rose lips
    "lip-gloss": "#DFA0AB",    # glossy highlight accent on lower lip
    "phone": "#26272E",        # STYLE.md Slot: sleek dark smartphone chassis
    "screen": "#5FA39A",       # STYLE.md Spray teal: cool online screen glow
    "pedestal": "#26272E",     # STYLE.md Slot: dark UI chrome Trending pedestal
    "ped-edge": "#3A3C46",     # STYLE.md Slot edge: stepped pedestal bevel
    "tick-blue": "#4D89A8",    # muted dusk-cerulean Verified blue-tick rosette
    "tick-white": "#E8E4DC",   # STYLE.md UI text: crisp verification checkmark
    "eyes": "#EAE6DE",         # warm ivory sclera
    "pupils": "#18181E",       # dark pupils
    "eye-shine": "#FFE3A0",    # selfie ring-light catchlight
    "lid": "#3A5440",          # bored heavy-lidded glam eyeshadow
    "lash": "#1A1920",         # extra-long dramatic sweeping lashes & brows
}

PED_TOP = 0.240
HEIGHT = 1.74

BIPED = Biped(
    spine=(
        (0.0, PED_TOP + 0.650, -0.005),  # hips
        (0.0, PED_TOP + 0.820, 0.000),   # cinched waist
        (0.0, PED_TOP + 1.000, 0.005),   # chest
        (0.0, PED_TOP + 1.135, 0.008),   # neck
        (0.0, PED_TOP + 1.215, 0.012),   # kale face
        (0.0, HEIGHT, -0.005),           # top frilly kale crown!
    ),
    arm=(
        (0.145, PED_TOP + 1.045, 0.004),  # shoulder
        (0.215, PED_TOP + 0.945, 0.115),  # elbow raised forward
        (0.165, PED_TOP + 1.095, 0.275),  # wrist extended at arm's length holding selfie phone!
        (0.125, PED_TOP + 1.145, 0.325),  # fingertip
    ),
    leg=(
        (0.068, PED_TOP + 0.635, 0.000),  # hip
        (0.072, PED_TOP + 0.345, 0.014),  # knee
        (0.074, PED_TOP + 0.068, -0.008), # ankle on pedestal
        (0.074, PED_TOP + 0.014, 0.112),  # heel toe on pedestal
    ),
    back=(0.0, PED_TOP + 0.985, -0.115),
    hand=(0.145, PED_TOP + 1.120, 0.300),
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


def add_verified_pedestal(body: Body) -> None:
    """Dark UI-chrome Trending influencer pedestal (`skin='root'`, flush at y=0.000 to PED_TOP=0.240)
    with cool Spray-teal top glow ring and a prominent Verified Blue-Tick Rosette on the front!"""
    # Stepped circular dark UI pedestal base (y=0.000..0.055) + main drum (0.055..0.220) + teal rim (0.220..0.240)
    _add_loft(body, [_oval_ring(0.000, 0.270, 0.250, 0.0, n=14), _oval_ring(0.055, 0.260, 0.240, 0.0, n=14)], "ped-edge", "root")
    _add_loft(body, [_oval_ring(0.055, 0.235, 0.220, 0.0, n=14), _oval_ring(0.218, 0.230, 0.215, 0.0, n=14)], "pedestal", "root")
    _add_loft(body, [_oval_ring(0.218, 0.242, 0.226, 0.0, n=14), _oval_ring(PED_TOP, 0.236, 0.220, 0.0, n=14)], "screen", "root")

    # === VERIFIED BLUE-TICK ROSETTE mounted proudly on the front (+Z) face of the pedestal! ===
    rc = (0.0, 0.136, 0.224)
    # Central medallion disc
    _add_ellipsoid(body, rc, 0.064, 0.064, 0.016, "tick-blue", "root", segs=10, rings=5)
    # 8 scalloped rosette petals around perimeter!
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        _add_ellipsoid(
            body,
            (rc[0] + 0.056 * math.cos(ang), rc[1] + 0.056 * math.sin(ang), rc[2] - 0.002),
            0.022,
            0.022,
            0.013,
            "tick-blue",
            "root",
            segs=6,
            rings=4,
        )
    # Two trailing rosette prize ribbons hanging below medallion
    for sx in (-1, 1):
        _add_box(body, (sx * 0.026, 0.056, 0.226), 0.016, 0.044, 0.006, "tick-blue", "root", roll=sx * 0.18)
    # Crisp white verification checkmark tick inside medallion!
    _add_tube(
        body,
        [(-0.028, 0.138, 0.239), (-0.006, 0.114, 0.241), (0.034, 0.160, 0.239)],
        [0.008, 0.009, 0.008],
        "tick-white",
        "root",
        sides=6,
    )


def add_frilly_kale_head_and_glam(body: Body) -> None:
    """Tall frilly dark-green curly kale leaf head with pale midrib stalk, lush ruffled outer
    kale frills, bored long-lashed eyes, big glossy pouty lip-kit lips, and oversized gold hoops!"""
    y0 = PED_TOP
    # Pale sage kale stalk neck
    _add_loft(
        body,
        [_oval_ring(y0 + 1.075, 0.046, 0.042, 0.008, n=12), _oval_ring(y0 + 1.150, 0.040, 0.038, 0.010, n=12), _oval_ring(y0 + 1.210, 0.054, 0.048, 0.012, n=12)],
        "kale-stalk",
        blend((y0 + 1.08, "chest"), (y0 + 1.14, "neck"), (y0 + 1.20, "head"), soft=0.025),
    )

    # Tall flat-ovoid dark-green curly kale leaf face-blade (y0 + 1.20 .. 1.46)
    leaf_rings = [
        _oval_ring(y0 + 1.200, 0.068, 0.056, 0.014, n=14),
        _oval_ring(y0 + 1.265, 0.105, 0.072, 0.014, n=14),
        _oval_ring(y0 + 1.340, 0.118, 0.074, 0.010, n=14),
        _oval_ring(y0 + 1.410, 0.108, 0.068, 0.004, n=14),
        _oval_ring(y0 + 1.462, 0.074, 0.052, -0.002, n=14),
    ]
    _add_loft(body, leaf_rings, "kale-dark", "head")

    # Prominent pale-sage central kale midrib running up the back of her leaf!
    _add_tube(
        body,
        [(0.0, y0 + 1.135, -0.025), (0.0, y0 + 1.280, -0.062), (0.0, y0 + 1.425, -0.064), (0.0, y0 + 1.480, -0.045)],
        [0.024, 0.020, 0.014, 0.006],
        "kale-stalk",
        "head",
        sides=6,
    )

    # === LUSH FRILLY CURLY KALE LEAF RUFFLES FRAMING HER HEAD & TOP CROWN (up to HEIGHT = 1.74!) ===
    frill_puffs = [
        # Top curly kale crown crests (reaching y = 1.74!)
        (0.000, HEIGHT - 0.036, -0.006, 0.066, 0.042, 0.052, "kale-frill"),
        (0.068, HEIGHT - 0.056, -0.008, 0.058, 0.046, 0.050, "kale-mid"),
        (-0.068, HEIGHT - 0.056, -0.008, 0.058, 0.046, 0.050, "kale-mid"),
        (0.118, y0 + 1.415, -0.012, 0.058, 0.056, 0.052, "kale-frill"),
        (-0.118, y0 + 1.415, -0.012, 0.058, 0.056, 0.052, "kale-frill"),
        # Curly frilly side leaf cascading down past her cheekbones & shoulders!
        (0.142, y0 + 1.335, -0.018, 0.060, 0.062, 0.054, "kale-mid"),
        (-0.142, y0 + 1.335, -0.018, 0.060, 0.062, 0.054, "kale-mid"),
        (0.135, y0 + 1.245, -0.026, 0.056, 0.058, 0.052, "kale-frill"),
        (-0.135, y0 + 1.245, -0.026, 0.056, 0.058, 0.052, "kale-frill"),
        (0.118, y0 + 1.155, -0.035, 0.050, 0.052, 0.048, "kale-mid"),
        (-0.118, y0 + 1.155, -0.035, 0.050, 0.052, 0.048, "kale-mid"),
        # Back curly leaf fullness
        (0.065, y0 + 1.365, -0.065, 0.056, 0.060, 0.044, "kale-dark"),
        (-0.065, y0 + 1.365, -0.065, 0.056, 0.060, 0.044, "kale-dark"),
    ]
    frill_skin = blend((y0 + 1.12, "chest"), (y0 + 1.24, "head"), soft=0.06)
    for cx, cy, cz, rx, ry, rz, mat in frill_puffs:
        _add_ellipsoid(body, (cx, cy, cz), rx, ry, rz, mat, frill_skin, segs=8, rings=5)

    # === OVERSIZED GOLD HOOP EARRINGS framing her frilly cheeks! ===
    for sx in (1, -1):
        hc = Vector((sx * 0.128, y0 + 1.245, 0.022))
        hoop_pts = []
        for i in range(13):
            ang = 2.0 * math.pi * i / 12
            hoop_pts.append((hc.x + sx * 0.008 * math.cos(ang), hc.y + 0.038 * math.sin(ang), hc.z + 0.038 * math.cos(ang)))
        _add_tube(body, hoop_pts, [0.0055] * len(hoop_pts), "gold", "head", sides=5)

    # === BORED GLAMOROUS INFLUENCER FACE: LONG LASHES + BIG GLOSSY POUTY LIPS ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.046, y0 + 1.335, 0.076
        _add_ellipsoid(body, (ex, ey, ez), 0.020, 0.020, 0.012, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.24)
        # Bored heavy half-lidded glam upper eyelid
        _add_ellipsoid(body, (ex, ey + 0.010, ez + 0.004), 0.022, 0.012, 0.013, "lid", "head", segs=8, rings=4, tilt_y=-sx * 0.24)
        _add_ellipsoid(body, (ex + sx * 0.001, ey - 0.002, ez + 0.009), 0.010, 0.011, 0.006, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.24)
        _add_ellipsoid(body, (ex + sx * 0.004, ey + 0.002, ez + 0.013), 0.0035, 0.0035, 0.003, "eye-shine", "head", segs=5, rings=3)
        # EXTRA-LONG dramatic sweeping mascara lashes!
        for ly_off, lz_out, lx_out in ((0.014, 0.016, 0.038), (0.010, 0.010, 0.044), (0.004, 0.004, 0.040)):
            _add_tube(
                body,
                [(ex + sx * 0.012, ey + 0.006, ez + 0.010), (ex + sx * lx_out, ey + ly_off + 0.008, ez + lz_out - 0.012)],
                [0.004, 0.002],
                "lash",
                "head",
                sides=5,
            )
        # Sleek sculpted arched influencer brow
        _add_tube(body, [(sx * 0.020, y0 + 1.370, 0.084), (sx * 0.050, y0 + 1.380, 0.080), (sx * 0.078, y0 + 1.368, 0.064)], [0.004, 0.0055, 0.0035], "lash", "head", sides=5)

    # BIG PLUMP GLOSSY LIP-KIT POUTY LIPS!
    # Upper cupid's-bow pout
    _add_tube(
        body,
        [(-0.036, y0 + 1.266, 0.076), (-0.014, y0 + 1.278, 0.094), (0.000, y0 + 1.273, 0.095), (0.014, y0 + 1.278, 0.094), (0.036, y0 + 1.266, 0.076)],
        [0.007, 0.013, 0.012, 0.013, 0.007],
        "lips",
        "head",
        sides=7,
    )
    # Extra-plump glossy lower lip + highlight gloss sheen!
    _add_tube(
        body,
        [(-0.034, y0 + 1.262, 0.076), (-0.014, y0 + 1.250, 0.096), (0.014, y0 + 1.250, 0.096), (0.034, y0 + 1.262, 0.076)],
        [0.007, 0.015, 0.015, 0.007],
        "lips",
        "head",
        sides=7,
    )
    _add_ellipsoid(body, (0.008, y0 + 1.252, 0.108), 0.014, 0.005, 0.004, "lip-gloss", "head", segs=6, rings=3)


def add_bodycon_dress_and_kale_ruffles(body: Body) -> None:
    """Sleek muted dusk-violet influencer bodycon mini-dress trimmed in gold, with curly kale leaf
    flank ruffles framing her back silhouette."""
    y0 = PED_TOP
    # Hourglass bodycon mini-dress from upper thigh (y0+0.44) up to collarbone (y0+1.06)
    dress_levels = [
        (y0 + 0.445, 0.128, 0.098, -0.004),
        (y0 + 0.565, 0.142, 0.110, -0.004),  # sculpted hips
        (y0 + 0.680, 0.132, 0.102, -0.002),
        (y0 + 0.815, 0.096, 0.078, 0.002),   # cinched waist
        (y0 + 0.945, 0.124, 0.096, 0.006),   # bust
        (y0 + 1.045, 0.122, 0.088, 0.006),   # off-shoulder neckline
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in dress_levels], "dress", TORSO_SKIN)

    # Gold waist chain belt & Poster-violet neckline trim
    _add_loft(body, [_oval_ring(y0 + 0.805, 0.100, 0.082, 0.002, n=14), _oval_ring(y0 + 0.828, 0.100, 0.082, 0.002, n=14)], "gold", TORSO_SKIN)
    _add_loft(body, [_oval_ring(y0 + 1.032, 0.125, 0.091, 0.006, n=14), _oval_ring(y0 + 1.055, 0.124, 0.090, 0.006, n=14)], "dress-trim", TORSO_SKIN)

    # Frilly curly kale leaf cape-edges flaring subtly behind her shoulders & hips!
    for sx in (1, -1):
        for py, px, mat in ((y0 + 0.98, 0.135, "kale-dark"), (y0 + 0.84, 0.122, "kale-mid"), (y0 + 0.68, 0.145, "kale-frill")):
            _add_ellipsoid(body, (sx * px, py, -0.078), 0.048, 0.072, 0.036, mat, TORSO_SKIN, segs=7, rings=4)


def add_arms_and_selfie_phone(body: Body) -> None:
    """Slender pale-sage stalk arms with gold bangle bracelets, right arm extended at arm's length
    holding a glowing Spray-teal selfie smartphone aimed right back at her pouty face!"""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        _add_ellipsoid(body, tuple(sh), 0.034, 0.034, 0.032, "kale-stalk", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4)
        _add_tube(body, [tuple(sh), tuple(el)], [0.028, 0.024], "kale-stalk", u_arm, sides=7)
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(wr), tuple(palm)], [0.024, 0.019, 0.020], "kale-stalk", f_arm, sides=7)
        _add_ellipsoid(body, tuple(palm), 0.022, 0.024, 0.024, "kale-stalk", hand_b, segs=7, rings=4)
        # Gold bangle bracelet at wrist!
        _add_tube(body, [tuple(el.lerp(wr, 0.86)), tuple(wr)], [0.024, 0.024], "gold", f_arm, sides=7)

        # === GLOWING SELFIE SMARTPHONE held at arm's length in her RIGHT hand (`side == "r"`)! ===
        if side == "r":
            pc = palm + Vector((0.020, 0.048, 0.022))
            # Dark sleek smartphone angled slightly inward toward her face!
            _add_box(body, tuple(pc), 0.036, 0.068, 0.007, "phone", hand_b, yaw=0.35, pitch=-0.20)
            # Glowing Spray-teal selfie screen facing BACK toward Kale-ie (-Z)!
            _add_box(body, tuple(pc + Vector((0.003, 0.000, -0.006))), 0.030, 0.058, 0.003, "screen", hand_b, yaw=0.35, pitch=-0.20)
            # Triple rear influencer camera bump facing out (+Z) with gold rings!
            _add_box(body, tuple(pc + Vector((-0.012, 0.036, 0.008))), 0.014, 0.016, 0.004, "ped-edge", hand_b, yaw=0.35, pitch=-0.20)
            _add_ellipsoid(body, tuple(pc + Vector((-0.014, 0.040, 0.012))), 0.005, 0.005, 0.004, "gold", hand_b, segs=5, rings=3)
            _add_ellipsoid(body, tuple(pc + Vector((-0.008, 0.028, 0.012))), 0.005, 0.005, 0.004, "gold", hand_b, segs=5, rings=3)


def add_stalk_legs_and_heels(body: Body) -> None:
    """Slender pale-sage kale stalk legs and strappy muted-violet heels standing cleanly on PED_TOP."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip), tuple(knee)], [0.044, 0.032], "kale-stalk", thigh_b, sides=7)
        _add_tube(body, [tuple(knee), tuple(ank)], [0.031, 0.022], "kale-stalk", shin_b, sides=7)

        # Strappy Poster-violet heels resting cleanly on top of pedestal (y = PED_TOP)
        bx = ank.x
        y0 = PED_TOP
        shoe_pts = [
            (bx - 0.026, y0 + 0.010, -0.026), (bx + 0.026, y0 + 0.010, -0.026),
            (bx - 0.032, y0 + 0.010, 0.048),  (bx + 0.032, y0 + 0.010, 0.048),
            (bx - 0.018, y0 + 0.010, 0.114),  (bx + 0.018, y0 + 0.010, 0.114),
            (bx, y0 + 0.012, 0.128),
            (bx - 0.024, y0 + 0.044, -0.022), (bx + 0.024, y0 + 0.044, -0.022),
            (bx - 0.026, y0 + 0.038, 0.048),  (bx + 0.026, y0 + 0.038, 0.048),
            (bx, y0 + 0.026, 0.120),
        ]
        faces = body.hull(shoe_pts, "dress-trim", foot_b)
        for f in faces:
            f.smooth = True
        # Stiletto heel post + forefoot sole flush on PED_TOP
        _add_tube(body, [(bx, y0, -0.022), (bx, y0 + 0.028, -0.022)], [0.007, 0.011], "dress", foot_b, sides=6)
        _add_box(body, (bx, y0 + 0.006, 0.082), 0.026, 0.006, 0.042, "pedestal", foot_b)
        # Ankle strap in Sign gold
        _add_tube(body, [(bx - 0.024, y0 + 0.068, ank.z), (bx + 0.024, y0 + 0.068, ank.z)], [0.005, 0.005], "gold", foot_b, sides=5)


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("kale-ie-jenner", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_verified_pedestal(body)
    add_frilly_kale_head_and_glam(body)
    add_bodycon_dress_and_kale_ruffles(body)
    add_arms_and_selfie_phone(body)
    add_stalk_legs_and_heels(body)

    body.finish("kale-ie-jenner", rig.object)

    style = Style(stride=0.75, knee=0.80, waddle=2.5, head=(2.5, -3.5, 2.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Kale-ie Jenner (#358), Online Trending curly-kale influencer.")
    build(args.out, args.previews)
