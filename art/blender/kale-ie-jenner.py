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
from lib.clips import PILOT_LEG, REST_ARMS, Style, clips, idle_pose, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "kale-dark": "#284433",    # deep curly kale leaf body (STYLE.md Stem family)
    "kale-mid": "#3E5E44",     # STYLE.md Leaf: ruffled kale leaf frills
    "kale-frill": "#547B57",   # lighter outer curly kale leaf ridges
    "kale-stalk": "#7B9871",   # pale fibrous kale midrib & slender stalk limbs
    "dress": "#705F84",        # muted dusk Poster-violet influencer bodycon mini-dress
    "dress-trim": "#8A7FA8",   # STYLE.md Poster violet: bodice trim & strappy heels
    "dress-dark": "#4F4260",   # shadow folds, stiletto sole & seam accents
    "gold": "#E3C58A",         # STYLE.md Sign gold: oversized hoop earrings, bangles & belt
    "mouth": "#B55262",        # big plump glossy lip-kit pouty mauve-rose lips (face.ts)
    "phone": "#26272E",        # STYLE.md Slot: sleek dark smartphone chassis
    "screen": "#5FA39A",       # STYLE.md Spray teal: cool online screen glow
    "pedestal": "#26272E",     # STYLE.md Slot: dark UI chrome Trending pedestal
    "ped-edge": "#3A3C46",     # STYLE.md Slot edge: stepped pedestal bevel
    "tick-blue": "#4D89A8",    # muted dusk-cerulean Verified blue-tick rosette
    "tick-white": "#E8E4DC",   # STYLE.md UI text: crisp verification checkmark
    "eyes": "#EAE6DE",         # warm ivory sclera (face.ts)
    "pupils": "#18181E",       # dark pupils (face.ts)
    "eye-shine": "#FFE3A0",    # selfie ring-light catchlight (face.ts)
    "eyelids": "#4A6650",      # bored heavy-lidded glam eyeshadow (face.ts)
    "brows": "#1D2820",        # sleek sculpted arched influencer brows (face.ts)
    "lash": "#1A1920",         # extra-long dramatic sweeping lashes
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
        (0.0, HEIGHT, -0.005),           # top frilly kale crown
    ),
    arm=(
        (0.145, PED_TOP + 1.045, 0.004),  # shoulder
        (0.228, PED_TOP + 0.895, 0.088),  # elbow held poised out to side-front
        (0.225, PED_TOP + 1.015, 0.245),  # wrist extended holding selfie phone clear of face
        (0.205, PED_TOP + 1.072, 0.300),  # fingertip
    ),
    leg=(
        (0.068, PED_TOP + 0.635, 0.000),  # hip
        (0.072, PED_TOP + 0.345, 0.014),  # knee
        (0.074, PED_TOP + 0.068, -0.008), # ankle on pedestal
        (0.074, PED_TOP + 0.014, 0.112),  # heel toe on pedestal
    ),
    back=(0.0, PED_TOP + 0.985, -0.115),
    hand=(0.215, PED_TOP + 1.045, 0.275),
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
    n: int = 12,
    ruffle: float = 0.0,
    ruffle_freq: int = 6,
) -> list[Point]:
    n = min(n, 14)
    pts: list[Point] = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        scale = 1.0 + ruffle * math.cos(ruffle_freq * ang) if ruffle else 1.0
        pts.append((x_off + rx * scale * math.cos(ang), y, z_off + rz * scale * math.sin(ang)))
    return pts


def _add_leaf_frill(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thick: float,
    normal_hint: Point,
    part: str,
    skin: Skin | None,
    crinkle: float = 0.012,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Angular crinkled kale-leaf frond with rippled fluted edges (replaces round meatballs!)."""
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
        side_vec = t_vec.cross(n_vec).normalized()
        # Alternating crinkle wave along the kale-leaf margin so each facet catches toon light!
        wave = crinkle * (1.0 if idx % 2 == 0 else -1.0)
        p_l = pt - side_vec * w + n_vec * wave
        p_f1 = pt - side_vec * (w * 0.42) + n_vec * (thick + wave * 0.35)
        p_f2 = pt + side_vec * (w * 0.42) + n_vec * (thick - wave * 0.35)
        p_r = pt + side_vec * w - n_vec * wave
        p_b2 = pt + side_vec * (w * 0.42) - n_vec * (thick + wave * 0.35)
        p_b1 = pt - side_vec * (w * 0.42) - n_vec * (thick - wave * 0.35)
        rings.append([(q.x, q.y, q.z) for q in (p_l, p_f1, p_f2, p_r, p_b2, p_b1)])
    return _add_loft(body, rings, part, skin, cap_bottom=True, cap_top=True, smooth=smooth)


def add_verified_pedestal(body: Body) -> None:
    """Dark UI-chrome Trending influencer pedestal (`skin='root'`, flush at y=0.000 to PED_TOP=0.240)
    with crisp faceted chrome bevels, cool Spray-teal top glow ring, and a prominent Verified
    Blue-Tick Rosette on the front."""
    _add_loft(
        body,
        [
            _oval_ring(0.000, 0.272, 0.252, 0.0, n=12),
            _oval_ring(0.044, 0.266, 0.246, 0.0, n=12),
            _oval_ring(0.058, 0.242, 0.226, 0.0, n=12),
        ],
        "ped-edge",
        "root",
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(0.058, 0.236, 0.220, 0.0, n=12),
            _oval_ring(0.214, 0.230, 0.214, 0.0, n=12),
        ],
        "pedestal",
        "root",
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(0.214, 0.244, 0.228, 0.0, n=12),
            _oval_ring(PED_TOP - 0.004, 0.242, 0.226, 0.0, n=12),
            _oval_ring(PED_TOP, 0.232, 0.216, 0.0, n=12),
        ],
        "screen",
        "root",
        smooth=False,
    )

    # Verified Blue-Tick Rosette mounted cleanly on front (+Z) face of pedestal
    rc = (0.0, 0.136, 0.224)
    _add_ellipsoid(body, rc, 0.062, 0.062, 0.015, "tick-blue", "root", segs=8, rings=4, smooth=False)
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        _add_ellipsoid(
            body,
            (rc[0] + 0.055 * math.cos(ang), rc[1] + 0.055 * math.sin(ang), rc[2] - 0.002),
            0.020,
            0.020,
            0.012,
            "tick-blue",
            "root",
            segs=6,
            rings=3,
            smooth=False,
        )
    for sx in (-1, 1):
        _add_box(body, (sx * 0.026, 0.056, 0.225), 0.015, 0.042, 0.006, "tick-blue", "root", roll=sx * 0.18)
    _add_tube(
        body,
        [(-0.028, 0.138, 0.239), (-0.006, 0.114, 0.241), (0.034, 0.160, 0.239)],
        [0.008, 0.009, 0.008],
        "tick-white",
        "root",
        sides=5,
        smooth=False,
    )


def add_frilly_kale_head_and_glam(body: Body) -> None:
    """Sculpted dark-green curly kale leaf head with pale sage midrib & radiating veins,
    angular crinkled ruffled kale-frond crown & side waves, bored half-lidded eyes with
    full `face.ts` materials (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`),
    dramatic sweeping lashes, big pouty lip-kit lips, and oversized faceted gold hoops."""
    y0 = PED_TOP
    # Pale sage fibrous kale-stalk neck with crisp taper
    _add_loft(
        body,
        [
            _oval_ring(y0 + 1.060, 0.052, 0.046, 0.008, n=10),
            _oval_ring(y0 + 1.135, 0.038, 0.036, 0.010, n=10),
            _oval_ring(y0 + 1.198, 0.044, 0.042, 0.012, n=10),
        ],
        "kale-stalk",
        blend((y0 + 1.07, "chest"), (y0 + 1.14, "neck"), (y0 + 1.20, "head"), soft=0.025),
        smooth=False,
    )

    # Angular sculpted curly kale leaf face-blade (high cheekbones, tapered jaw/chin, y0+1.19..1.47)
    leaf_rings = [
        _oval_ring(y0 + 1.192, 0.052, 0.048, 0.018, n=10),  # angular pointed chin
        _oval_ring(y0 + 1.245, 0.088, 0.068, 0.018, n=10),  # jawline
        _oval_ring(y0 + 1.318, 0.116, 0.078, 0.014, n=10),  # sculpted high cheekbones
        _oval_ring(y0 + 1.392, 0.112, 0.072, 0.006, n=10),  # brow/forehead
        _oval_ring(y0 + 1.456, 0.082, 0.054, -0.002, n=10), # upper leaf taper
    ]
    _add_loft(body, leaf_rings, "kale-dark", "head", smooth=False)

    # Subtle sculpted angular nose ridge on leaf face
    _add_tube(
        body,
        [(0.0, y0 + 1.345, 0.086), (0.0, y0 + 1.308, 0.098), (0.0, y0 + 1.298, 0.090)],
        [0.007, 0.010, 0.007],
        "kale-mid",
        "head",
        sides=5,
        smooth=False,
    )

    # Prominent pale-sage central kale midrib + radiating side veins up the back of her leaf!
    _add_tube(
        body,
        [(0.0, y0 + 1.135, -0.022), (0.0, y0 + 1.280, -0.064), (0.0, y0 + 1.410, -0.066), (0.0, y0 + 1.482, -0.036)],
        [0.022, 0.018, 0.013, 0.005],
        "kale-stalk",
        "head",
        sides=5,
        smooth=False,
    )
    for sx in (1, -1):
        for vy_base, vy_tip, vx_tip, vz_tip in (
            (y0 + 1.235, y0 + 1.295, 0.112, -0.048),
            (y0 + 1.320, y0 + 1.385, 0.118, -0.044),
            (y0 + 1.395, y0 + 1.460, 0.082, -0.036),
        ):
            _add_tube(
                body,
                [(0.0, vy_base, -0.062), (sx * vx_tip * 0.55, 0.5 * (vy_base + vy_tip), -0.060), (sx * vx_tip, vy_tip, vz_tip)],
                [0.010, 0.008, 0.004],
                "kale-stalk",
                "head",
                sides=4,
                smooth=False,
            )

    # === ANGULAR CRINKLED CURLY KALE LEAF RUFFLES FRAMING CROWN & CHEEKS (up to HEIGHT = 1.74) ===
    frill_skin = blend((y0 + 1.12, "chest"), (y0 + 1.24, "head"), soft=0.06)

    # Central dramatic pleated curly kale crown crest reaching HEIGHT = 1.74 cleanly!
    _add_leaf_frill(
        body,
        [
            (0.0, y0 + 1.430, -0.012),
            (0.0, y0 + 1.465, -0.006),
            (0.0, HEIGHT - 0.016, -0.012),
            (0.0, HEIGHT, -0.028),
        ],
        [0.056, 0.084, 0.072, 0.022],
        0.014,
        (0.0, 0.2, 1.0),
        "kale-frill",
        "head",
        crinkle=0.015,
    )
    # Asymmetric glam side-swept kale crest lobes flanking the crown
    for sx in (1, -1):
        _add_leaf_frill(
            body,
            [
                (sx * 0.040, y0 + 1.420, -0.010),
                (sx * 0.095, y0 + 1.465, -0.008),
                (sx * 0.140, y0 + 1.452, -0.020),
                (sx * 0.168, y0 + 1.395, -0.032),
            ],
            [0.042, 0.062, 0.058, 0.018],
            0.013,
            (sx * 0.4, 0.25, 0.88),
            "kale-mid",
            "head",
            crinkle=0.014,
        )
        # Lush cascading crinkled kale-leaf waves framing cheeks down past shoulders!
        _add_leaf_frill(
            body,
            [
                (sx * 0.105, y0 + 1.425, -0.018),
                (sx * 0.156, y0 + 1.345, -0.018),
                (sx * 0.162, y0 + 1.255, -0.026),
                (sx * 0.138, y0 + 1.155, -0.042),
                (sx * 0.118, y0 + 1.065, -0.058),
            ],
            [0.036, 0.056, 0.054, 0.046, 0.016],
            0.013,
            (sx * 0.72, 0.0, 0.68),
            "kale-frill",
            frill_skin,
            crinkle=0.016,
        )
        # Deeper dark-green layered inner kale wave behind the outer frill for rich silhouette depth
        _add_leaf_frill(
            body,
            [
                (sx * 0.068, y0 + 1.440, -0.042),
                (sx * 0.118, y0 + 1.340, -0.058),
                (sx * 0.125, y0 + 1.220, -0.072),
                (sx * 0.102, y0 + 1.090, -0.082),
            ],
            [0.044, 0.058, 0.054, 0.022],
            0.012,
            (sx * 0.45, 0.0, -0.88),
            "kale-dark",
            frill_skin,
            crinkle=0.012,
        )

    # Oversized faceted Sign-gold hoop earrings framing her cheekbones
    for sx in (1, -1):
        hc = Vector((sx * 0.124, y0 + 1.242, 0.022))
        hoop_pts = []
        for i in range(13):
            ang = 2.0 * math.pi * i / 12
            hoop_pts.append((hc.x + sx * 0.008 * math.cos(ang), hc.y + 0.040 * math.sin(ang), hc.z + 0.040 * math.cos(ang)))
        _add_tube(body, hoop_pts, [0.006] * len(hoop_pts), "gold", "head", sides=5, smooth=False)

    # === BORED GLAMOROUS INFLUENCER FACE (full face.ts material contract!) ===
    for sx in (1, -1):
        ex, ey, ez = sx * 0.046, y0 + 1.335, 0.078
        _add_ellipsoid(body, (ex, ey, ez), 0.021, 0.020, 0.012, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.24)
        # Heavy bored glam upper eyelid (`eyelids` for face.ts!)
        _add_ellipsoid(body, (ex, ey + 0.010, ez + 0.004), 0.024, 0.013, 0.014, "eyelids", "head", segs=8, rings=4, tilt_y=-sx * 0.24)
        _add_ellipsoid(body, (ex + sx * 0.001, ey - 0.002, ez + 0.009), 0.010, 0.011, 0.006, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.24)
        _add_ellipsoid(body, (ex + sx * 0.004, ey + 0.002, ez + 0.013), 0.0038, 0.0038, 0.003, "eye-shine", "head", segs=5, rings=3)
        # Winged eyeliner + sweeping dramatic mascara lashes (`lash`, independent of `brows`)
        _add_tube(
            body,
            [
                (ex - sx * 0.018, ey + 0.007, ez + 0.012),
                (ex + sx * 0.004, ey + 0.010, ez + 0.013),
                (ex + sx * 0.024, ey + 0.010, ez + 0.006),
                (ex + sx * 0.044, ey + 0.020, ez - 0.006),
            ],
            [0.0035, 0.005, 0.005, 0.002],
            "lash",
            "head",
            sides=4,
            smooth=False,
        )
        for ly_off, lz_out, lx_out in ((0.016, 0.002, 0.042), (0.008, -0.004, 0.046)):
            _add_tube(
                body,
                [(ex + sx * 0.016, ey + 0.008, ez + 0.008), (ex + sx * lx_out, ey + ly_off + 0.006, ez + lz_out)],
                [0.0038, 0.0016],
                "lash",
                "head",
                sides=4,
                smooth=False,
            )
        # High arched sculpted influencer eyebrow (`brows` for face.ts!)
        _add_tube(
            body,
            [(sx * 0.018, y0 + 1.372, 0.086), (sx * 0.050, y0 + 1.384, 0.082), (sx * 0.080, y0 + 1.370, 0.064)],
            [0.0045, 0.006, 0.0035],
            "brows",
            "head",
            sides=5,
            smooth=False,
        )

    # Big plump sculpted lip-kit pouty lips (`mouth` for face.ts!)
    _add_tube(
        body,
        [(-0.036, y0 + 1.266, 0.078), (-0.015, y0 + 1.279, 0.095), (0.000, y0 + 1.274, 0.096), (0.015, y0 + 1.279, 0.095), (0.036, y0 + 1.266, 0.078)],
        [0.007, 0.013, 0.012, 0.013, 0.007],
        "mouth",
        "head",
        sides=6,
    )
    _add_tube(
        body,
        [(-0.034, y0 + 1.262, 0.078), (-0.014, y0 + 1.250, 0.097), (0.014, y0 + 1.250, 0.097), (0.034, y0 + 1.262, 0.078)],
        [0.007, 0.015, 0.015, 0.007],
        "mouth",
        "head",
        sides=6,
    )


def add_bodycon_dress_and_kale_ruffles(body: Body) -> None:
    """Sleek angular muted dusk-violet influencer bodycon mini-dress with off-shoulder satin
    collar fold, gold chain belt with faceted clasp, hem slit accent, and sculpted curly-kale
    shoulder-cape blades behind her upper back."""
    y0 = PED_TOP
    # Angular hourglass mini-dress (faceted subtle dress planes + sculpted hem fold)
    dress_levels = [
        (y0 + 0.440, 0.130, 0.100, -0.004, 0.03),  # crisp skirt hem with subtle fold
        (y0 + 0.565, 0.144, 0.112, -0.004, 0.00),  # sculpted hips
        (y0 + 0.680, 0.132, 0.102, -0.002, 0.00),
        (y0 + 0.815, 0.095, 0.078, 0.002, 0.00),   # cinched waist
        (y0 + 0.945, 0.128, 0.098, 0.008, 0.00),   # tailored bust
        (y0 + 1.045, 0.124, 0.090, 0.006, 0.00),   # off-shoulder neckline
    ]
    _add_loft(
        body,
        [_oval_ring(y, rx, rz, zo, n=12, ruffle=rf, ruffle_freq=4) for y, rx, rz, zo, rf in dress_levels],
        "dress",
        TORSO_SKIN,
        smooth=False,
    )

    # Folded off-shoulder Poster-violet satin neckline lapel band + bottom hem trim
    _add_loft(
        body,
        [
            _oval_ring(y0 + 1.022, 0.130, 0.096, 0.007, n=12),
            _oval_ring(y0 + 1.058, 0.128, 0.094, 0.006, n=12),
        ],
        "dress-trim",
        TORSO_SKIN,
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(y0 + 0.436, 0.133, 0.103, -0.004, n=12, ruffle=0.03, ruffle_freq=4),
            _oval_ring(y0 + 0.460, 0.134, 0.104, -0.004, n=12, ruffle=0.03, ruffle_freq=4),
        ],
        "dress-dark",
        TORSO_SKIN,
        smooth=False,
    )

    # Sign-gold couture waist belt + faceted buckle & dangling chain accent on hip!
    _add_loft(
        body,
        [_oval_ring(y0 + 0.802, 0.101, 0.084, 0.002, n=12), _oval_ring(y0 + 0.830, 0.101, 0.084, 0.002, n=12)],
        "gold",
        TORSO_SKIN,
        smooth=False,
    )
    _add_box(body, (0.0, y0 + 0.816, 0.088), 0.022, 0.018, 0.008, "gold", TORSO_SKIN)
    _add_tube(
        body,
        [(0.068, y0 + 0.810, 0.064), (0.118, y0 + 0.750, 0.042), (0.138, y0 + 0.675, 0.015)],
        [0.006, 0.005, 0.006],
        "gold",
        TORSO_SKIN,
        sides=5,
        smooth=False,
    )

    # Sculpted crinkled curly-kale leaf cape-ruffles fanning out cleanly behind shoulders & back!
    for sx in (1, -1):
        _add_leaf_frill(
            body,
            [
                (sx * 0.082, y0 + 1.035, -0.068),
                (sx * 0.148, y0 + 0.960, -0.086),
                (sx * 0.156, y0 + 0.835, -0.095),
                (sx * 0.132, y0 + 0.720, -0.092),
            ],
            [0.036, 0.056, 0.052, 0.018],
            0.012,
            (sx * 0.35, 0.0, -0.92),
            "kale-mid",
            TORSO_SKIN,
            crinkle=0.015,
        )
        _add_leaf_frill(
            body,
            [
                (sx * 0.042, y0 + 1.015, -0.082),
                (sx * 0.085, y0 + 0.895, -0.104),
                (sx * 0.096, y0 + 0.765, -0.106),
            ],
            [0.040, 0.048, 0.018],
            0.011,
            (sx * 0.2, 0.0, -0.96),
            "kale-frill",
            TORSO_SKIN,
            crinkle=0.013,
        )


def _add_hand(body: Body, wr: Vector, ft: Vector, sx: int, hand_b: str, gripping: bool) -> Vector:
    """Sculpted angular hand with palm, thumb, and tapered fingers (no sphere blobs!)."""
    fwd = (ft - wr).normalized()
    up = Vector((0.0, 1.0, 0.0))
    side_v = fwd.cross(up)
    if side_v.length < 1e-4:
        side_v = Vector((1.0, 0.0, 0.0))
    else:
        side_v.normalize()
    up = side_v.cross(fwd).normalized()
    palm = wr.lerp(ft, 0.44)

    # Angular faceted palm hull
    palm_pts = [
        tuple(wr + side_v * (a * 0.018) + up * (b * 0.013))
        for a in (-1, 1)
        for b in (-1, 1)
    ] + [
        tuple(palm + fwd * 0.018 + side_v * (a * 0.022) + up * (b * 0.012))
        for a in (-1, 1)
        for b in (-1, 1)
    ]
    body.hull(palm_pts, "kale-stalk", hand_b)

    # Distinct thumb extending inward/upward
    t_base = wr.lerp(palm, 0.55) - side_v * (sx * 0.016) + up * 0.006
    t_mid = t_base + fwd * 0.020 - side_v * (sx * 0.014) + up * 0.014
    t_tip = t_mid + fwd * 0.016 - side_v * (sx * 0.004) + up * 0.012
    _add_tube(body, [tuple(t_base), tuple(t_mid), tuple(t_tip)], [0.008, 0.007, 0.0045], "kale-stalk", hand_b, sides=5, smooth=False)

    # Sculpted fingers (curled around phone when gripping, poised gracefully on left)
    finger_offsets = (-0.014, 0.0, 0.014)
    for idx, f_off in enumerate(finger_offsets):
        fb = palm + fwd * 0.014 + side_v * f_off
        if gripping:
            fm = fb + fwd * 0.022 + up * 0.008
            fe = fm + fwd * 0.006 - side_v * (sx * 0.012) + up * 0.016
        else:
            splay = f_off * 0.45
            flen = 0.042 if idx == 1 else 0.036
            fm = fb + fwd * (flen * 0.55) + side_v * splay + up * 0.004
            fe = fb + fwd * flen + side_v * (splay * 1.4) - up * 0.006
        _add_tube(body, [tuple(fb), tuple(fm), tuple(fe)], [0.0068, 0.0058, 0.0038], "kale-stalk", hand_b, sides=5, smooth=False)
    return palm


def add_arms_and_selfie_phone(body: Body) -> None:
    """Slender tapered pale-sage stalk arms with stacked gold bangles, sculpted hands with
    thumbs & fingers, and right hand holding a glowing Spray-teal selfie smartphone clearly out
    to the side-front (never clipping her face in talk!)."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        _add_ellipsoid(body, tuple(sh), 0.034, 0.034, 0.032, "kale-stalk", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.030, 0.026, 0.023], "kale-stalk", u_arm, sides=7, smooth=False)
        _add_tube(body, [tuple(el), tuple(el.lerp(wr, 0.5)), tuple(wr)], [0.024, 0.021, 0.017], "kale-stalk", f_arm, sides=7, smooth=False)
        # Stacked faceted Sign-gold influencer bangle bracelets at wrist
        for t0, t1 in ((0.80, 0.86), (0.89, 0.96)):
            _add_tube(body, [tuple(el.lerp(wr, t0)), tuple(el.lerp(wr, t1))], [0.023, 0.023], "gold", f_arm, sides=7, smooth=False)

        palm = _add_hand(body, wr, ft, sx, hand_b, gripping=(side == "r"))

        # Glowing selfie smartphone held in her RIGHT hand (`side == "r"`) angled toward her face
        if side == "r":
            pc = palm + Vector((0.014, 0.050, 0.020))
            _add_box(body, tuple(pc), 0.038, 0.070, 0.007, "phone", hand_b, yaw=0.42, pitch=-0.16)
            # Glowing Spray-teal screen facing back toward Kale-ie (-Z)
            _add_box(body, tuple(pc + Vector((0.003, 0.000, -0.006))), 0.032, 0.060, 0.003, "screen", hand_b, yaw=0.42, pitch=-0.16)
            # Triple rear influencer camera bump facing out (+Z) with Sign-gold rings
            _add_box(body, tuple(pc + Vector((-0.012, 0.038, 0.008))), 0.015, 0.018, 0.004, "ped-edge", hand_b, yaw=0.42, pitch=-0.16)
            for dy_c, dx_c in ((0.044, -0.016), (0.031, -0.016), (0.038, -0.006)):
                _add_ellipsoid(body, tuple(pc + Vector((dx_c, dy_c, 0.012))), 0.005, 0.005, 0.004, "gold", hand_b, segs=5, rings=3, smooth=False)


def add_stalk_legs_and_heels(body: Body) -> None:
    """Tapered pale-sage kale stalk legs with calf shape and crisp angular strappy stiletto
    heels standing cleanly on PED_TOP."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Tapered thigh -> sculpted knee -> subtle calf swell -> narrow ankle
        _add_tube(body, [tuple(hip), tuple(hip.lerp(knee, 0.55)), tuple(knee)], [0.046, 0.038, 0.031], "kale-stalk", thigh_b, sides=7, smooth=False)
        calf = knee.lerp(ank, 0.34) + Vector((0.0, 0.0, -0.008))
        _add_tube(body, [tuple(knee), tuple(calf), tuple(ank)], [0.030, 0.032, 0.020], "kale-stalk", shin_b, sides=7, smooth=False)

        # Crisp sculpted strappy stiletto heels resting cleanly on PED_TOP
        bx = ank.x
        y0 = PED_TOP
        # Pointed stiletto toe-box & sculpted arched upper
        shoe_pts = [
            (bx - 0.025, y0 + 0.034, -0.032), (bx + 0.025, y0 + 0.034, -0.032),
            (bx - 0.028, y0 + 0.016, 0.038),  (bx + 0.028, y0 + 0.016, 0.038),
            (bx - 0.032, y0 + 0.010, 0.088),  (bx + 0.032, y0 + 0.010, 0.088),
            (bx, y0 + 0.012, 0.132),
            (bx - 0.024, y0 + 0.062, -0.028), (bx + 0.024, y0 + 0.062, -0.028),
            (bx - 0.026, y0 + 0.042, 0.056),  (bx + 0.026, y0 + 0.042, 0.056),
            (bx, y0 + 0.028, 0.124),
        ]
        body.hull(shoe_pts, "dress-trim", foot_b)
        # Tall slender stiletto heel post flush on PED_TOP
        _add_tube(body, [(bx, y0, -0.026), (bx, y0 + 0.040, -0.024)], [0.007, 0.012], "dress-dark", foot_b, sides=6, smooth=False)
        # Sculpted forefoot platform sole flush on PED_TOP
        sole_pts = [
            (bx - 0.030, y0, 0.044), (bx + 0.030, y0, 0.044),
            (bx - 0.024, y0, 0.114), (bx + 0.024, y0, 0.114),
            (bx, y0, 0.134),
            (bx - 0.030, y0 + 0.013, 0.044), (bx + 0.030, y0 + 0.013, 0.044),
            (bx - 0.024, y0 + 0.013, 0.114), (bx + 0.024, y0 + 0.013, 0.114),
            (bx, y0 + 0.013, 0.134),
        ]
        body.hull(sole_pts, "dress-dark", foot_b)
        # Sign-gold ankle strap & toe-strap accents
        _add_tube(
            body,
            [(bx - 0.024, y0 + 0.068, ank.z - 0.018), (bx, y0 + 0.068, ank.z + 0.026), (bx + 0.024, y0 + 0.068, ank.z - 0.018)],
            [0.005, 0.0055, 0.005],
            "gold",
            foot_b,
            sides=5,
            smooth=False,
        )
        _add_tube(body, [(bx - 0.028, y0 + 0.036, 0.080), (bx + 0.028, y0 + 0.036, 0.080)], [0.005, 0.005], "gold", foot_b, sides=5, smooth=False)


def _pedestal_sit_clips(rig, style: Style) -> None:
    """Keep all 47 clip names (`sit`, `sit_down`, `stand_up`) while keeping feet planted cleanly
    on the Trending pedestal instead of hovering in mid-air above it."""
    k = BIPED.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    rest = idle_pose(k, style)
    poised = {
        **REST_ARMS,
        "hips": {"move": (0.012, -0.018, 0.0), "turn": (0, 6, 4)},
        "thigh_l": {"turn": (-8, 0, -3)},
        "shin_l": {"turn": (14, 0, 0)},
        "foot_l": {"turn": (-6, 0, 0)},
        "thigh_r": {"turn": (-5, 0, 3)},
        "shin_r": {"turn": (10, 0, 0)},
        "foot_r": {"turn": (-5, 0, 0)},
        "spine": {"turn": (-3, -4, -3)},
        "chest": {"turn": (-2, -2, -2)},
        "upper_arm_r": {"turn": (-4, 0, -6)},
        "forearm_r": {"turn": (-10, 0, 0)},
        "upper_arm_l": {"turn": (6, 0, 12)},
        "forearm_l": {"turn": (-16, 0, 0)},
    }
    first = {**poised, "head": {"turn": (hx - 2, hy + 4, hz + 3)}}
    mid = {**poised, "hips": {"move": (0.006, -0.010, 0.0), "turn": (0, 3, 2)}, "head": {"turn": (hx, hy + 2, hz)}}
    rig.clip("sit_down", {0: rest, 10: mid, 20: first})
    rig.clip("stand_up", {0: first, 8: mid, 18: rest})
    rig.clip(
        "sit",
        {
            0: first,
            30: {**poised, "chest": {"turn": (0, 2, -1)}, "head": {"turn": (hx + 2, hy + 10, hz + 4)}, "forearm_r": {"turn": (-14, 0, 0)}},
            60: {**poised, "chest": {"turn": (-3, -5, -3)}, "head": {"turn": (hx - 2, hy - 8, hz - 2)}, "forearm_l": {"turn": (-22, 0, 0)}},
            96: first,
        },
    )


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

    style = Style(stride=0.55, knee=0.65, waddle=2.5, head=(2.5, -3.5, 2.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    _pedestal_sit_clips(rig, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Kale-ie Jenner (#358), Online Trending curly-kale influencer.")
    build(args.out, args.previews)
