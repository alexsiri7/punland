"""Husk (#343), the eager Siberian husky half of private detectives Starchy & Husk on High
Street: a tall, friendly grey-and-white Siberian husky with tall perked triangular ears,
distinctive dark cap and white husky facial mask, bright ice-blue eyes, a happy grin, a
plush curled tail ready to wag professionally, wearing a tweed detective's flat cap between
his ears, a buttoned tweed waistcoat with brass watch chain over a rolled-sleeve cream shirt
and slate-blue tie, dark trousers and brown brogues, holding a brass-rimmed magnifying glass
eagerly in his right paw. About 1.58 m tall to his ear tips.

    blender -b --factory-startup --python art/blender/husk.py -- \\
        --out frontend/public/models/characters/husk.glb \\
        [--previews docs/screenshots/blender/husk]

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
    "fur-grey": "#586274",      # classic Siberian husky slate-grey coat
    "fur-dark": "#3A404E",      # husky ear tips, nose & tail dorsal accent
    "fur-white": "#E8E4DC",     # STYLE.md UI text: creamy-white husky mask, cheek ruffs & belly
    "ear-inner": "#B88A88",     # muted warm inner ear
    "tongue": "#C46A68",        # friendly eager husky grin tongue peek
    "tweed": "#6C5E52",         # warm dusk detective tweed waistcoat & flat cap
    "tweed-dark": "#4A403A",    # cap peak, waistcoat trim & welt pockets
    "shirt": "#D9CDB4",         # STYLE.md Flyer paper: rolled-sleeve detective shirt
    "tie": "#4F6A8A",           # STYLE.md Hoodie blue: slate-blue detective tie
    "pants": "#2F2D35",         # STYLE.md Road: dark detective slacks
    "shoes": "#785038",         # warm polished brown leather detective shoes
    "sole": "#1C1D22",          # STYLE.md UI ground: outsole
    "brass": "#E3C58A",         # STYLE.md Sign gold: magnifying glass rim, buttons & watch chain
    "walnut": "#5A332D",        # STYLE.md Brick shade: magnifying glass handle
    "lens": "#8BB5B8",          # stylized opaque two-tone magnifying glass lens
    "lens-shine": "#E8E4DC",    # crisp diagonal specular highlight on lens
    "iris-ice": "#70B4CC",      # bright arctic Siberian husky ice-blue iris!
    "eyes": "#E8E4DC",          # bright friendly sclera
    "pupils": "#16161A",        # crisp dark pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm catchlight
    "eyelids": "#4A5262",       # husky upper lids
    "brows": "#E8E4DC",         # signature white husky eyebrow dots/arches!
    "mouth": "#26272E",         # eager friendly grin line
}

HEIGHT = 1.58

# Plush curled Siberian husky tail sweeping cheerfully up behind him!
TAIL = [
    (0.0, 0.725, -0.112),
    (0.0, 0.790, -0.220),
    (0.0, 0.915, -0.268),
    (0.0, 1.015, -0.228),
]

BIPED = Biped(
    spine=(
        (0.0, 0.725, -0.004),  # hips
        (0.0, 0.885, 0.002),   # spine
        (0.0, 1.055, 0.008),   # chest
        (0.0, 1.195, 0.014),   # neck
        (0.0, 1.275, 0.020),   # head
        (0.0, 1.465, 0.014),   # crown (top of flat cap)
    ),
    arm=(
        (0.175, 1.120, 0.002),  # athletic shoulder
        (0.224, 0.925, 0.028),  # elbow (rolled sleeve)
        (0.195, 0.775, 0.115),  # wrist angled eagerly forward
        (0.175, 0.710, 0.168),  # husky paw tip
    ),
    leg=(
        (0.075, 0.720, -0.004), # hip
        (0.078, 0.410, 0.015),  # knee
        (0.080, 0.088, -0.006), # ankle
        (0.080, 0.020, 0.130),  # brogue toe
    ),
    back=(0.0, 1.020, -0.140),
    ears=((0.068, 1.410, -0.004), (0.108, HEIGHT, 0.012)),
    tail=tuple(TAIL),
    hand=(0.185, 0.742, 0.142),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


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


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    bm_rings = [[bm.verts.new(blender(p)) for p in ring] for ring in rings]
    n = len(bm_rings[0])
    buckets: dict[str, list[bmesh.types.BMFace]] = {}
    all_faces: list[bmesh.types.BMFace] = []
    for row_i, (r0, r1) in enumerate(zip(bm_rings, bm_rings[1:], strict=False)):
        p_name = row_parts.get(row_i, part) if row_parts else part
        bucket = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                bucket.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if cap_start and n >= 3:
        c0 = sum((Vector(p) for p in rings[0]), Vector((0.0, 0.0, 0.0))) / n
        vc = bm.verts.new(blender(tuple(c0)))
        p_name = row_parts.get(0, part) if row_parts else part
        bucket = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((vc, bm_rings[0][j], bm_rings[0][i]))
                bucket.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if cap_end and n >= 3:
        c1 = sum((Vector(p) for p in rings[-1]), Vector((0.0, 0.0, 0.0))) / n
        vc = bm.verts.new(blender(tuple(c1)))
        p_name = row_parts.get(len(rings) - 2, part) if row_parts else part
        bucket = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((vc, bm_rings[-1][i], bm_rings[-1][j]))
                bucket.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if all_faces:
        bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    for p_name, fl in buckets.items():
        _assign_part_and_skin(body, fl, p_name, skin, smooth=smooth, recalc_normals=False)
    return all_faces


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    sides: int,
    part: str,
    skin: Skin | None,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    rings: list[list[Point]] = []
    prev_n = None
    for idx, p in enumerate(pts):
        if idx == 0:
            t = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[idx + 1] - pts[idx - 1]).normalized()
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            n_vec = t.cross(ref).normalized()
        else:
            n_vec = (prev_n - t * prev_n.dot(t)).normalized()
        b_vec = t.cross(n_vec).normalized()
        prev_n = n_vec
        r = radii[idx]
        ra, rb = (r, r) if isinstance(r, (int, float)) else r
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            v = p + n_vec * (math.cos(ang) * ra) + b_vec * (math.sin(ang) * rb)
            ring.append((v.x, v.y, v.z))
        rings.append(ring)
    return add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=smooth, row_parts=row_parts)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    rings_v: int = 7,
    sides: int = 12,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    tx, ty, tz = (math.radians(a) for a in rot_xyz)
    cosx, sinx = math.cos(tx), math.sin(tx)
    cosy, siny = math.cos(ty), math.sin(ty)
    cosz, sinz = math.cos(tz), math.sin(tz)

    def xform(x: float, y: float, z: float) -> Point:
        x1 = x * cosz - y * sinz
        y1 = x * sinz + y * cosz
        y2 = y1 * cosx - z * sinx
        z2 = y1 * sinx + z * cosx
        x3 = x1 * cosy + z2 * siny
        z3 = -x1 * siny + z2 * cosy
        return (cx + x3, cy + y2, cz + z3)

    rings: list[list[Point]] = []
    for i in range(1, rings_v):
        phi = -0.5 * math.pi + math.pi * i / rings_v
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for s in range(sides):
            th = 2.0 * math.pi * s / sides
            ring.append(xform(rx * cp * math.cos(th), ry * sp, rz * cp * math.sin(th)))
        rings.append(ring)
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, smooth=smooth)


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_detective_waistcoat(body: Body) -> None:
    """Tailored detective tweed waistcoat over cream shirt & slate-blue tie, complete with
    brass buttons, welt pockets, brass pocket-watch chain, and fluffy white husky neck ruff."""
    profile = [
        (0.715, 0.145, 0.104, -0.104),  # hip / trousers waistband
        (0.815, 0.136, 0.102, -0.098),  # trim athletic waist
        (0.945, 0.156, 0.118, -0.108),  # deep husky chest
        (1.065, 0.172, 0.120, -0.108),  # shoulders
        (1.148, 0.166, 0.106, -0.102),  # shoulder line
        (1.198, 0.104, 0.082, -0.078),  # collar
    ]
    segs = 18
    rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in profile
    ]
    add_loft(body, rings, "tweed", TORSO_SKIN, smooth=True, row_parts={0: "pants"})

    # Pointed twin waistcoat hem flaps at front
    for sx in (-1, 1):
        body.hull(
            [
                (sx * 0.008, 0.785, 0.108),
                (sx * 0.088, 0.785, 0.104),
                (sx * 0.048, 0.718, 0.114),
                (sx * 0.008, 0.785, 0.090),
                (sx * 0.088, 0.785, 0.086),
                (sx * 0.048, 0.718, 0.096),
            ],
            "tweed",
            "hips",
        )

    # Cream dress shirt V-front & neat folded collar + slate-blue detective tie
    body.hull(
        [
            (0.0, 0.995, 0.124),
            (0.068, 1.158, 0.112),
            (-0.068, 1.158, 0.112),
            (0.060, 1.202, 0.086),
            (-0.060, 1.202, 0.086),
            (0.0, 1.100, 0.128),
            (0.0, 1.100, 0.096),
        ],
        "shirt",
        "chest",
    )
    for sx in (-1, 1):
        # Folded shirt collar points
        body.hull(
            [
                (sx * 0.014, 1.195, 0.095),
                (sx * 0.066, 1.186, 0.098),
                (sx * 0.056, 1.140, 0.120),
                (sx * 0.018, 1.155, 0.120),
                (sx * 0.014, 1.192, 0.082),
                (sx * 0.056, 1.140, 0.108),
            ],
            "shirt",
            blend((1.12, "chest"), (1.20, "neck"), soft=0.04),
        )
        # Waistcoat lapel trim framing V-neck
        add_tube(
            body,
            [(sx * 0.072, 1.168, 0.108), (sx * 0.042, 1.078, 0.124), (sx * 0.008, 0.992, 0.126)],
            [0.012, 0.012, 0.010],
            6,
            "tweed-dark",
            "chest",
        )
        # Lower waistcoat welt pockets
        add_tube(
            body,
            [(sx * 0.048, 0.842, 0.110), (sx * 0.115, 0.842, 0.094)],
            [0.007, 0.007],
            5,
            "tweed-dark",
            TORSO_SKIN,
        )

    # Neat slate-blue detective tie with Windsor knot
    add_ellipsoid(body, (0.0, 1.168, 0.112), (0.018, 0.018, 0.012), "tie", "chest", rings_v=5, sides=8)
    add_tube(
        body,
        [(0.0, 1.160, 0.116), (0.0, 1.078, 0.128), (0.0, 1.005, 0.126)],
        [(0.014, 0.007), (0.022, 0.007), (0.018, 0.006)],
        6,
        "tie",
        "chest",
    )

    # 4 gleaming brass waistcoat buttons + curved brass pocket-watch chain!
    for by, bz in ((0.972, 0.124), (0.912, 0.118), (0.852, 0.112), (0.794, 0.110)):
        add_ellipsoid(body, (0.0, by, bz), (0.010, 0.010, 0.006), "brass", rigid_skin_at(TORSO_SKIN, (0.0, by, bz)), rings_v=5, sides=8)
    add_tube(
        body,
        [(0.004, 0.852, 0.115), (0.036, 0.818, 0.115), (0.072, 0.816, 0.109), (0.098, 0.840, 0.102)],
        [0.004, 0.004, 0.004, 0.004],
        5,
        "brass",
        TORSO_SKIN,
    )

    # Fluffy white Siberian husky neck ruff peeking warmly above shirt collar
    neck_skin = blend((1.14, "chest"), (1.21, "neck"), soft=0.04)
    for sx in (-1, 0, 1):
        add_ellipsoid(body, (sx * 0.048, 1.202, 0.074 - abs(sx) * 0.015), (0.044, 0.036, 0.036), "fur-white", neck_skin, rings_v=5, sides=8)


def build_husky_head_and_flatcap(body: Body) -> None:
    """Unmistakable grey-and-white Siberian husky head with pointed wolfish snout, fluffy white
    cheek ruffs, bright ice-blue eyes, tall perked ears, and a tweed detective's flat cap!"""
    head_skin = blend((1.17, "chest"), (1.22, "neck"), (1.27, "head"), soft=0.04)

    # Grey husky cranium & neck
    cranium_profile = [
        (1.190, 0.072, 0.074, -0.068, 0.008),
        (1.250, 0.092, 0.104, -0.082, 0.016),
        (1.312, 0.104, 0.118, -0.092, 0.018),
        (1.375, 0.098, 0.114, -0.092, 0.014),
        (1.425, 0.080, 0.092, -0.080, 0.008),
    ]
    segs = 16
    rings = [
        [(rx * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + z_off) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, rx, fz, bz, z_off in cranium_profile
    ]
    add_loft(body, rings, "fur-grey", head_skin, smooth=True)

    # Signature bright creamy-white Siberian husky facial mask & fluffy pointed cheek ruffs!
    add_ellipsoid(body, (0.0, 1.320, 0.096), (0.084, 0.062, 0.056), "fur-white", "head", rings_v=7, sides=12)
    for sx in (-1, 1):
        # Fluffy pointed husky cheek ruffs flaring jauntily out at the jaw!
        add_tube(
            body,
            [(sx * 0.078, 1.305, 0.036), (sx * 0.118, 1.292, 0.022), (sx * 0.136, 1.275, 0.008)],
            [0.036, 0.024, 0.008],
            7,
            "fur-white",
            "head",
        )
        # Signature husky dark grey forehead "widow's peak" framing white mask!
        add_ellipsoid(body, (sx * 0.044, 1.392, 0.096), (0.048, 0.034, 0.038), "fur-grey", "head", rings_v=5, sides=8)
    add_ellipsoid(body, (0.0, 1.378, 0.116), (0.024, 0.032, 0.024), "fur-grey", "head", rings_v=5, sides=8)

    # Tapered white husky snout with sleek grey dorsal nose bridge!
    snout_rings = [
        (0.105, 0.062, 1.345, 1.258),
        (0.165, 0.048, 1.338, 1.266),
        (0.215, 0.034, 1.328, 1.276),
        (0.242, 0.020, 1.320, 1.288),
    ]
    s_rings = []
    for z, hw, yt, yb in snout_rings:
        ym, ry = 0.5 * (yt + yb), 0.5 * (yt - yb)
        s_rings.append([(hw * math.cos(2 * math.pi * i / 12), ym + ry * math.sin(2 * math.pi * i / 12), z) for i in range(12)])
    add_loft(body, s_rings, "fur-white", "head", smooth=True)
    # Sleek grey dorsal bridge running down the top of the snout
    add_tube(body, [(0.0, 1.344, 0.118), (0.0, 1.336, 0.178), (0.0, 1.324, 0.228)], [(0.024, 0.011), (0.018, 0.009), (0.011, 0.007)], 6, "fur-grey", "head")
    # Crisp dark canine nose button at tip of snout
    add_ellipsoid(body, (0.0, 1.314, 0.244), (0.021, 0.015, 0.014), "fur-dark", "head", rings_v=5, sides=8)

    # Friendly eager husky grin (`mouth`) with a cheerful little pink tongue peek!
    add_tube(
        body,
        [(-0.048, 1.288, 0.168), (-0.024, 1.275, 0.204), (0.0, 1.274, 0.226), (0.024, 1.275, 0.204), (0.048, 1.288, 0.168)],
        [0.0045, 0.0055, 0.006, 0.0055, 0.0045],
        6,
        "mouth",
        "head",
    )
    add_ellipsoid(body, (0.010, 1.266, 0.214), (0.014, 0.015, 0.010), "tongue", "head", rings_v=5, sides=8, rot_xyz=(28.0, 0.0, -10.0))

    # Bright expressive ICE-BLUE SIBERIAN HUSKY EYES (`eyes`, `iris-ice`, `pupils`, `eye-shine`, `eyelids`, `brows`)!
    for sx in (1, -1):
        ex, ey, ez = sx * 0.052, 1.356, 0.118
        yaw = sx * 22.0
        add_ellipsoid(body, (ex, ey, ez), (0.026, 0.025, 0.014), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        # Vivid arctic ice-blue iris ring!
        add_ellipsoid(body, (ex + sx * 0.004, ey, ez + 0.009), (0.017, 0.018, 0.009), "iris-ice", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.005, ey, ez + 0.014), (0.009, 0.010, 0.006), "pupils", "head", rings_v=5, sides=8, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + 0.005, ey + 0.006, ez + 0.018), (0.0045, 0.0045, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        # Alert slim upper lid
        add_tube(
            body,
            [(ex - sx * 0.022, ey + 0.016, ez + 0.014), (ex, ey + 0.023, ez + 0.015), (ex + sx * 0.024, ey + 0.016, ez + 0.006)],
            [0.004, 0.0055, 0.004],
            5,
            "eyelids",
            "head",
        )
        # Signature friendly white husky eyebrow pips arched high and eager!
        add_ellipsoid(body, (sx * 0.044, 1.394, 0.126), (0.016, 0.009, 0.008), "brows", "head", rings_v=5, sides=8, rot_xyz=(0.0, yaw, sx * -14.0))

    # TALL POINTED PERKED SIBERIAN HUSKY EARS reaching HEIGHT = 1.58 m!
    for side, sx in SIDES.items():
        eb = f"ear_{side}"
        e_pts = [
            (sx * 0.064, 1.402, -0.006),
            (sx * 0.088, 1.472, 0.002),
            (sx * 0.104, 1.535, 0.008),
            (sx * 0.110, 1.578, 0.012),
        ]
        add_tube(body, e_pts, [(0.036, 0.024), (0.030, 0.020), (0.018, 0.013), (0.006, 0.005)], 8, "fur-grey", eb, row_parts={2: "fur-dark"})
        # Warm muted pink inner ear facing forward
        add_tube(
            body,
            [(sx * 0.068, 1.418, 0.014), (sx * 0.088, 1.478, 0.018), (sx * 0.102, 1.532, 0.018)],
            [(0.020, 0.008), (0.016, 0.007), (0.007, 0.004)],
            6,
            "ear-inner",
            eb,
        )

    # CLASSIC TWEED DETECTIVE'S FLAT CAP perched jauntily right between his perked ears!
    cap_c = Vector((0.0, 1.425, 0.018))
    # Rounded tweed crown body sloping gently forward onto the visor
    cap_levels = [
        (0.000, 0.082, 0.098, -0.008),
        (0.022, 0.096, 0.122, 0.008),
        (0.044, 0.092, 0.120, 0.012),
        (0.056, 0.058, 0.078, 0.006),
    ]
    c_rings = [
        [(cap_c.x + rx * math.cos(a), cap_c.y + dy, cap_c.z + zc + rz * math.sin(a)) for a in (2 * math.pi * i / 16 for i in range(16))]
        for dy, rx, rz, zc in cap_levels
    ]
    add_loft(body, c_rings, "tweed", "head", cap_start=True, cap_end=True, smooth=True)
    # Dark tweed flat-cap front visor peak jutting cleanly forward over his forehead!
    body.hull(
        [
            (-0.078, 1.430, 0.085),
            (0.078, 1.430, 0.085),
            (-0.062, 1.418, 0.168),
            (0.062, 1.418, 0.168),
            (0.0, 1.415, 0.184),
            (-0.078, 1.420, 0.085),
            (0.078, 1.420, 0.085),
            (0.0, 1.408, 0.182),
        ],
        "tweed-dark",
        "head",
    )
    # Top tweed button on flat cap crown
    add_ellipsoid(body, (0.0, 1.482, 0.024), (0.012, 0.006, 0.012), "tweed-dark", "head", rings_v=4, sides=8)


def build_arms_and_magnifying_glass(body: Body) -> None:
    """Rolled-up cream shirt sleeves, grey-and-white furry husky forearms & paws, and a
    gleaming brass detective's magnifying glass held eagerly in his right paw!"""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.045)

        # Cream shirt shoulder & upper sleeve down to rolled cuff just past elbow
        add_ellipsoid(
            body,
            tuple(sh + Vector((-0.012 * sx, 0.002, 0.0))),
            (0.048, 0.046, 0.048),
            "shirt",
            blend((sh.y - 0.03, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            rings_v=6,
            sides=10,
        )
        cuff_pt = el.lerp(wr, 0.22)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff_pt)],
            [0.044, 0.040, 0.042, 0.046],
            8,
            "shirt",
            arm_skin,
        )
        # Furry grey husky forearm tapering to white wrist & paw!
        add_tube(
            body,
            [tuple(cuff_pt), tuple(el.lerp(wr, 0.65)), tuple(wr)],
            [0.036, 0.032, 0.026],
            8,
            "fur-grey",
            arm_skin,
            row_parts={1: "fur-white"},
        )
        # Expressive white husky paw with subtle toes
        palm = wr.lerp(tip, 0.45)
        add_ellipsoid(body, tuple(palm), (0.028, 0.024, 0.034), "fur-white", h_b, rings_v=5, sides=8)
        for dx in (-0.012, 0.0, 0.012):
            add_tube(
                body,
                [tuple(palm + Vector((dx, -0.002, 0.014))), tuple(tip + Vector((dx * 1.1, 0.0, 0.008)))],
                [0.009, 0.006],
                5,
                "fur-white",
                h_b,
            )

        # RIGHT PAW (-X): Classic detective's brass magnifying glass held up eagerly!
        if side == "r":
            grip = palm + Vector((-0.008, 0.006, 0.020))
            m_axis = Vector((-0.18, 0.72, 0.67)).normalized()  # pointing up-forward
            m_norm = Vector((0.28, -0.62, 0.73)).normalized()  # lens face normal
            m_side = m_norm.cross(m_axis).normalized()
            m_norm = m_axis.cross(m_side).normalized()

            # Dark walnut turned handle
            h_bot = grip - m_axis * 0.065
            h_top = grip + m_axis * 0.085
            add_tube(body, [tuple(h_bot), tuple(grip), tuple(h_top)], [0.013, 0.011, 0.014], 8, "walnut", h_b)
            # Brass ferrule collar
            add_tube(body, [tuple(h_top), tuple(h_top + m_axis * 0.018)], [0.015, 0.012], 8, "brass", h_b)

            # Circular brass magnifying rim (radius 0.076 m — big, iconic cartoon detective read!)
            lens_r = 0.076
            lens_c = h_top + m_axis * (0.016 + lens_r)
            rim_pts = [
                tuple(lens_c + m_axis * (lens_r * math.cos(a)) + m_side * (lens_r * math.sin(a)))
                for a in (2.0 * math.pi * i / 20 for i in range(20))
            ]
            add_tube(body, rim_pts + [rim_pts[0]], [0.010] * 21, 6, "brass", h_b, cap_start=False, cap_end=False)

            # Stylized opaque two-tone ice-teal glass lens disc inside the brass rim
            l_back = [
                tuple(lens_c + m_axis * ((lens_r - 0.006) * math.cos(a)) + m_side * ((lens_r - 0.006) * math.sin(a)) - m_norm * 0.005)
                for a in (2.0 * math.pi * i / 18 for i in range(18))
            ]
            l_front = [
                tuple(lens_c + m_axis * ((lens_r - 0.006) * math.cos(a)) + m_side * ((lens_r - 0.006) * math.sin(a)) + m_norm * 0.005)
                for a in (2.0 * math.pi * i / 18 for i in range(18))
            ]
            add_loft(body, [l_back, l_front], "lens", h_b, cap_start=True, cap_end=True, smooth=False)

            # Crisp white diagonal glass reflection streaks on BOTH faces of the lens
            for sign_n in (-1.0, 1.0):
                for off, length, w in ((0.018, 0.046, 0.008), (-0.010, 0.032, 0.005)):
                    p0 = lens_c + m_axis * (off - length * 0.5) + m_side * (off + length * 0.45) + m_norm * (sign_n * 0.007)
                    p1 = lens_c + m_axis * (off + length * 0.5) + m_side * (off - length * 0.45) + m_norm * (sign_n * 0.007)
                    add_tube(body, [tuple(p0), tuple(p1)], [w, w], 4, "lens-shine", h_b, smooth=False)


def build_legs_and_tail(body: Body) -> None:
    """Dark detective slacks, warm brown laced brogues on y = 0, and a big plush curled
    grey-and-white Siberian husky tail sweeping up behind him!"""
    for side, sx in SIDES.items():
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        add_tube(
            body,
            [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ankle, 0.55)), tuple(ankle + Vector((0.0, 0.02, 0.0)))],
            [0.062, 0.054, 0.046, 0.042, 0.038],
            8,
            "pants",
            leg_skin,
        )

        fx = ankle.x
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.020)
            for w, z in ((0.036, -0.052), (0.042, 0.015), (0.042, 0.088), (0.026, 0.140))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sole", ft_b)
        shoe_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.036, 0.018, -0.048),
                (0.042, 0.018, 0.086),
                (0.024, 0.018, 0.136),
                (0.036, 0.102, -0.040),
                (0.038, 0.102, 0.034),
                (0.038, 0.064, 0.088),
                (0.020, 0.046, 0.130),
            )
            for s in (-1, 1)
        ]
        body.hull(shoe_pts, "shoes", ft_b)
        for ly, lz in ((0.082, 0.052), (0.070, 0.070)):
            add_tube(body, [(fx - 0.015, ly, lz), (fx + 0.015, ly, lz)], [0.0035, 0.0035], 4, "shirt", ft_b)

    # Big plush curled Siberian husky tail (grey outer arch + creamy-white fluffy plume tip!)
    tail_skin = blend((0.74, "hips"), (0.80, "tail_1"), (0.91, "tail_2"), (0.98, "tail_3"), axis=1, soft=0.05)
    t_pts = [
        (0.0, 0.725, -0.105),
        (0.0, 0.768, -0.190),
        (0.0, 0.855, -0.258),
        (0.0, 0.958, -0.268),
        (0.0, 1.028, -0.220),
        (0.0, 1.032, -0.172),
    ]
    add_tube(
        body,
        t_pts,
        [0.036, 0.054, 0.068, 0.064, 0.046, 0.018],
        10,
        "fur-grey",
        tail_skin,
        row_parts={3: "fur-white", 4: "fur-white"},
    )


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_detective_waistcoat(body)
    build_husky_head_and_flatcap(body)
    build_arms_and_magnifying_glass(body)
    build_legs_and_tail(body)

    rig = armature("husk-rig", BIPED)
    mesh_obj = body.finish("husk", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=1.05, knee=1.0, waddle=2.5, head=(-4.0, 6.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Husk.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
