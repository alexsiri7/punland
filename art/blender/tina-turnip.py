"""Tina Turnip (#335), powerhouse tea-kiosk diva in Coach Station: a plump round purple-and-
white turnip crowned with an enormous sculpted spiky green-leaf 80s diva mane, glamorous
singing eyes and crimson lipstick, wearing a short shimmering gold sequinned mini-dress
under a crisp teal station tea-kiosk apron with cream pocket and gold badge, crimson stage
heels on slender root-stem legs, pouring from a classic red-and-gold ceramic teapot in her
right hand and holding a teacup in her left. About 1.46 m tall.

    blender -b --factory-startup --python art/blender/tina-turnip.py -- \\
        --out frontend/public/models/characters/tina-turnip.glb \\
        [--previews docs/screenshots/blender/tina-turnip]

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
    "turnip-purple": "#7A527C", # muted dusk purple turnip crown & upper bulb
    "turnip-white": "#E4DFD2",  # creamy turnip-white face & lower bulb
    "leaf-dark": "#2F4A36",     # STYLE.md Stem: deep leafy mane base & stem limbs
    "leaf-mid": "#3E5E44",      # STYLE.md Leaf: lush spiky leaf mane fronds
    "leaf-light": "#5E7E56",    # sunlit leafy mane tips
    "dress": "#C99A54",         # STYLE.md Lamp amber: short sequinned stage dress
    "sequin": "#E3C58A",        # STYLE.md Sign gold: sequin shimmer & badge & teapot trim
    "apron": "#5FA39A",         # STYLE.md Spray teal: tea-kiosk apron over dress
    "apron-trim": "#E8E4DC",    # STYLE.md UI text: apron pocket, trim, ties & teacup
    "teapot": "#C8483B",        # STYLE.md Poster red: classic station ceramic teapot & heels
    "tea": "#5A332D",           # STYLE.md Brick shade: hot tea inside teacup
    "sole": "#1C1D22",          # STYLE.md UI ground: outsole
    "eyes": "#F4EFE6",          # expressive diva sclera
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm catchlight
    "eyelids": "#5A3E62",       # glamorous plum eyeshadow & lashes
    "brows": "#2A1C1A",         # bold arched diva brows
    "mouth": "#C8483B",         # bold belting crimson lipstick
}

HEIGHT = 1.46

BIPED = Biped(
    spine=(
        (0.0, 0.560, -0.004),  # hips
        (0.0, 0.720, 0.000),   # spine
        (0.0, 0.895, 0.004),   # chest (lower bulb)
        (0.0, 1.035, 0.008),   # neck (turnip cheek base)
        (0.0, 1.110, 0.012),   # head (purple-and-white turnip bulb)
        (0.0, HEIGHT, 0.000),  # crown (peaks of enormous leaf mane)
    ),
    arm=(
        (0.185, 0.910, 0.006),  # stem shoulder
        (0.232, 0.745, 0.045),  # elbow
        (0.205, 0.655, 0.145),  # wrist angled forward holding teapot / cup
        (0.185, 0.625, 0.195),  # hand tip
    ),
    leg=(
        (0.072, 0.555, -0.004), # hip
        (0.074, 0.315, 0.012),  # knee
        (0.076, 0.076, -0.006), # ankle
        (0.076, 0.018, 0.120),  # heel toe
    ),
    back=(0.0, 0.850, -0.175),
    hand=(0.195, 0.640, 0.170),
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
    rings_v: int = 6,
    sides: int = 10,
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


def build_turnip_body_dress_and_apron(body: Body) -> None:
    """Round purple-and-white turnip diva wearing a short shimmering sequinned gold dress
    under a crisp teal Coach Station tea-kiosk apron."""
    # Short sequinned mini-dress skirt & bodice wrapping the lower plump turnip form (y=0.45..0.97)
    dress_profile = [
        (0.455, 0.212, 0.190, -0.190),  # sequinned mini-dress hem
        (0.540, 0.204, 0.182, -0.182),  # lower hip
        (0.650, 0.192, 0.172, -0.172),  # plump turnip hip
        (0.765, 0.168, 0.152, -0.152),  # cinched apron waist
        (0.875, 0.182, 0.166, -0.160),  # upper dress bodice curve
        (0.945, 0.168, 0.156, -0.150),  # tapered bodice rim hugging turnip
        (0.985, 0.154, 0.144, -0.140),  # tucked seamlessly into turnip cheek
    ]
    segs = 20
    d_rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in dress_profile
    ]
    add_loft(
        body,
        d_rings,
        "dress",
        TORSO_SKIN,
        smooth=True,
        row_parts={0: "sequin", 2: "sequin", 4: "sequin", 5: "sequin"},
    )

    # Sparkly sequin studs gleaming around the visible mini-dress sides & lower hem!
    for sy, rx, rz in ((0.495, 0.216, 0.194), (0.610, 0.200, 0.180)):
        for i in range(14):
            a = 2.0 * math.pi * i / 14
            add_ellipsoid(body, (rx * math.cos(a), sy, rz * math.sin(a)), (0.011, 0.011, 0.011), "sequin", TORSO_SKIN, rings_v=4, sides=6)

    # Crisp teal Coach Station tea-kiosk apron tied OVER the sequinned dress!
    # Front bib (y=0.77..0.97)
    bib_levels = [
        (0.768, 0.112, 0.162),
        (0.865, 0.105, 0.174),
        (0.955, 0.092, 0.164),
    ]
    bib_rings = []
    for y, hw, zf in bib_levels:
        bib_rings.append([
            (-hw, y, zf - 0.018),
            (-hw * 0.5, y, zf + 0.004),
            (hw * 0.5, y, zf + 0.004),
            (hw, y, zf - 0.018),
            (hw, y, zf - 0.032),
            (-hw, y, zf - 0.032),
        ])
    add_loft(body, bib_rings, "apron", "chest", smooth=False)

    # Apron front skirt panel curving cleanly over the front half of the sequinned mini-dress!
    skirt_levels = [
        (0.510, 0.220, 0.202),  # white bottom trim hem (dress sequins peek below!)
        (0.545, 0.216, 0.198),
        (0.655, 0.204, 0.184),
        (0.768, 0.180, 0.162),
    ]
    apron_rings = []
    n_arc = 11
    for y, rx, rz in skirt_levels:
        ring = []
        # Front arc (-76..+76 deg) outer & inner thickness
        for k in range(n_arc):
            ang = math.radians(-74.0 + 148.0 * k / (n_arc - 1))
            ring.append((rx * math.sin(ang), y, rz * math.cos(ang)))
        for k in range(n_arc - 1, -1, -1):
            ang = math.radians(-74.0 + 148.0 * k / (n_arc - 1))
            ring.append(((rx - 0.012) * math.sin(ang), y, (rz - 0.012) * math.cos(ang)))
        apron_rings.append(ring)
    add_loft(body, apron_rings, "apron", TORSO_SKIN, smooth=True, row_parts={0: "apron-trim"})

    # Apron neck strap, waist tie & cute cream back bow!
    add_tube(body, [(-0.082, 0.952, 0.155), (-0.095, 1.025, 0.035), (0.0, 1.038, -0.145), (0.095, 1.025, 0.035), (0.082, 0.952, 0.155)], [0.009] * 5, 5, "apron-trim", "chest")
    belt_pts = [(0.182 * math.cos(a), 0.768, 0.164 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    add_tube(body, belt_pts + [belt_pts[0]], [0.013] * 21, 6, "apron-trim", TORSO_SKIN, cap_start=False, cap_end=False)
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.048, 0.768, -0.175), (0.044, 0.026, 0.016), "apron-trim", "spine", rot_xyz=(0.0, 0.0, sx * 18.0))
        add_tube(body, [(sx * 0.012, 0.762, -0.174), (sx * 0.042, 0.680, -0.184)], [0.012, 0.009], 5, "apron-trim", "hips")

    # Cream front apron pocket & gold "SIMPLY THE BEST" kiosk badge pin!
    pocket_pts = [
        (dx, 0.625 + dy, 0.182 + dz)
        for dx in (-0.068, 0.068)
        for dy in (-0.052, 0.042)
        for dz in (-0.008, 0.016)
    ]
    body.hull(pocket_pts, "apron-trim", TORSO_SKIN)
    add_ellipsoid(body, (0.056, 0.892, 0.176), (0.022, 0.015, 0.006), "sequin", "chest", rings_v=4, sides=8)


def build_turnip_head_and_leaf_mane(body: Body) -> None:
    """Classic round purple-top white turnip head crowned with an ENORMOUS sculpted spiky
    leafy 80s diva mane reaching HEIGHT = 1.46 m!"""
    head_skin = blend((0.92, "chest"), (1.02, "neck"), (1.08, "head"), soft=0.05)

    # Plump classic turnip bulb (creamy white lower cheeks -> purple upper dome!)
    turnip_profile = [
        (0.945, 0.158, 0.148, -0.144),  # lower turnip bulb neck
        (1.015, 0.188, 0.178, -0.172),  # plump creamy white cheeks
        (1.095, 0.196, 0.186, -0.180),  # fullest round turnip equator
        (1.168, 0.178, 0.170, -0.166),  # purple-top turnip brow!
        (1.225, 0.138, 0.132, -0.130),  # purple turnip crown
        (1.258, 0.072, 0.070, -0.070),  # stem rosette base
    ]
    segs = 20
    t_rings = [
        [(hw * math.cos(a), y, (fz if math.sin(a) >= 0 else -bz) * math.sin(a) + 0.010) for a in (2 * math.pi * i / segs for i in range(segs))]
        for y, hw, fz, bz in turnip_profile
    ]
    add_loft(
        body,
        t_rings,
        "turnip-white",
        head_skin,
        smooth=True,
        row_parts={2: "turnip-purple", 3: "turnip-purple", 4: "turnip-purple"},
    )

    # Fierce belting diva face (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.062, 1.118, 0.186
        yaw = sx * 20.0
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.026, 0.015), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.004, ey, ez + 0.011), (0.013, 0.014, 0.007), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.005, ey + 0.006, ez + 0.016), (0.005, 0.005, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        # Glamorous winged eyeshadow & lashes (`eyelids`)
        add_tube(
            body,
            [
                (ex - sx * 0.024, ey + 0.016, ez + 0.014),
                (ex, ey + 0.024, ez + 0.016),
                (ex + sx * 0.028, ey + 0.020, ez + 0.006),
                (ex + sx * 0.044, ey + 0.030, ez - 0.008),
            ],
            [0.005, 0.008, 0.007, 0.003],
            5,
            "eyelids",
            "head",
        )
        # Confident arched diva brows
        add_tube(
            body,
            [(ex - sx * 0.018, ey + 0.036, ez + 0.012), (ex + sx * 0.006, ey + 0.046, ez + 0.004), (ex + sx * 0.032, ey + 0.036, ez - 0.010)],
            [0.0045, 0.0065, 0.004],
            5,
            "brows",
            "head",
        )

    # Cute turnip button nose & bold crimson singing diva lips!
    add_ellipsoid(body, (0.0, 1.084, 0.198), (0.016, 0.013, 0.014), "turnip-white", "head", rings_v=5, sides=8)
    add_tube(
        body,
        [(-0.044, 1.046, 0.184), (-0.018, 1.054, 0.194), (0.0, 1.051, 0.198), (0.018, 1.054, 0.194), (0.044, 1.046, 0.184)],
        [0.006, 0.011, 0.009, 0.011, 0.006],
        6,
        "mouth",
        "head",
    )
    add_tube(
        body,
        [(-0.040, 1.038, 0.182), (-0.016, 1.032, 0.194), (0.0, 1.030, 0.196), (0.016, 1.032, 0.194), (0.040, 1.038, 0.182)],
        [0.005, 0.010, 0.012, 0.010, 0.005],
        6,
        "mouth",
        "head",
    )

    # ENORMOUS SCULPTED SPIKY LEAFY 80S DIVA MANE bursting out from her purple turnip crown!
    # Lush core leaf-rosette cushion + 18 sweeping layered curved leafy fronds up to HEIGHT = 1.46 m!
    add_ellipsoid(body, (0.0, 1.258, -0.012), (0.155, 0.095, 0.145), "leaf-dark", "head", rings_v=6, sides=12)
    add_ellipsoid(body, (0.0, 1.155, -0.102), (0.175, 0.125, 0.105), "leaf-dark", "head", rings_v=6, sides=12)

    fronds = [
        # Towering spiky crown fronds reaching HEIGHT = 1.46 m!
        ((-0.025, 1.268, 0.018), (-0.015, 1.358, 0.036), (0.018, 1.425, 0.022), (0.045, 1.455, -0.002), 0.048, 0.036, "leaf-light"),
        ((0.042, 1.262, 0.008), (0.092, 1.345, 0.018), (0.138, 1.402, 0.002), (0.165, 1.392, -0.022), 0.046, 0.034, "leaf-mid"),
        ((-0.062, 1.262, 0.008), (-0.118, 1.342, 0.020), (-0.162, 1.396, 0.004), (-0.185, 1.384, -0.020), 0.046, 0.034, "leaf-mid"),
        ((0.018, 1.275, -0.048), (0.045, 1.368, -0.088), (0.068, 1.430, -0.125), (0.076, 1.412, -0.152), 0.050, 0.038, "leaf-light"),
        ((-0.048, 1.275, -0.048), (-0.082, 1.365, -0.085), (-0.112, 1.420, -0.118), (-0.120, 1.398, -0.145), 0.050, 0.038, "leaf-mid"),
        # Sweeping teased spiky leafy fringe across forehead!
        ((-0.075, 1.235, 0.088), (-0.012, 1.258, 0.148), (0.058, 1.242, 0.152), (0.105, 1.212, 0.128), 0.038, 0.028, "leaf-light"),
        ((0.055, 1.245, 0.082), (0.125, 1.242, 0.118), (0.178, 1.205, 0.102), (0.205, 1.168, 0.072), 0.036, 0.026, "leaf-mid"),
        # Huge dramatic side-exploding leafy lion's-mane waves!
        ((0.125, 1.225, 0.015), (0.215, 1.225, 0.025), (0.268, 1.185, 0.008), (0.285, 1.132, -0.018), 0.048, 0.036, "leaf-light"),
        ((-0.125, 1.225, 0.015), (-0.215, 1.228, 0.025), (-0.268, 1.188, 0.008), (-0.285, 1.135, -0.018), 0.048, 0.036, "leaf-light"),
        ((0.142, 1.165, -0.022), (0.228, 1.125, -0.028), (0.268, 1.055, -0.045), (0.256, 0.985, -0.068), 0.050, 0.038, "leaf-mid"),
        ((-0.142, 1.165, -0.022), (-0.228, 1.125, -0.028), (-0.268, 1.055, -0.045), (-0.256, 0.985, -0.068), 0.050, 0.038, "leaf-mid"),
        ((0.132, 1.095, -0.055), (0.195, 1.035, -0.072), (0.218, 0.962, -0.088), (0.202, 0.908, -0.102), 0.044, 0.032, "leaf-dark"),
        ((-0.132, 1.095, -0.055), (-0.195, 1.035, -0.072), (-0.218, 0.962, -0.088), (-0.202, 0.908, -0.102), 0.044, 0.032, "leaf-dark"),
        # Huge back cascading leafy mane
        ((0.0, 1.225, -0.115), (0.0, 1.195, -0.198), (0.0, 1.115, -0.238), (0.0, 1.028, -0.225), 0.058, 0.046, "leaf-mid"),
        ((0.085, 1.195, -0.105), (0.142, 1.142, -0.175), (0.165, 1.065, -0.205), (0.152, 0.985, -0.192), 0.050, 0.038, "leaf-light"),
        ((-0.085, 1.195, -0.105), (-0.142, 1.142, -0.175), (-0.165, 1.065, -0.205), (-0.152, 0.985, -0.192), 0.050, 0.038, "leaf-light"),
    ]
    for p0, p1, p2, p3, rb, rm, part in fronds:
        add_tube(
            body,
            [p0, p1, p2, p3],
            [(rb * 0.92, rb * 0.55), (rm, rm * 0.62), (rm * 0.62, rm * 0.42), (0.007, 0.005)],
            7,
            part,
            "head",
        )


def build_arms_teapot_and_heels(body: Body) -> None:
    """Slender stem arms with gold diva cuff bracelets, a classic red-and-gold ceramic teapot
    in her right hand, a steaming teacup in her left hand, and crimson stage heels on y = 0."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        palm = wr.lerp(tip, 0.40)
        cuff = el.lerp(wr, 0.78)
        add_tube(
            body,
            [tuple(sh), tuple(el), tuple(cuff), tuple(wr), tuple(palm)],
            [0.026, 0.022, 0.028, 0.020, 0.018],
            8,
            "leaf-dark",
            arm_skin,
            row_parts={2: "sequin"},
        )
        add_ellipsoid(body, tuple(palm), (0.024, 0.022, 0.026), "leaf-dark", h_b, rings_v=5, sides=8)

        # RIGHT HAND (-X): Classic round station ceramic TEAPOT held proudly ready to pour!
        if side == "r":
            pc = palm + Vector((-0.022, 0.012, 0.088))
            # Plump glazed red teapot body
            add_ellipsoid(body, tuple(pc), (0.068, 0.062, 0.072), "teapot", h_b, rings_v=7, sides=12)
            # Decorative gold equator stripe & lid collar
            band = [(pc.x + 0.070 * math.cos(a), pc.y + 0.004, pc.z + 0.074 * math.sin(a)) for a in (2 * math.pi * i / 14 for i in range(14))]
            add_tube(body, band + [band[0]], [0.006] * 15, 5, "sequin", h_b, cap_start=False, cap_end=False)
            add_ellipsoid(body, (pc.x, pc.y + 0.056, pc.z), (0.042, 0.018, 0.042), "teapot", h_b, rings_v=5, sides=10)
            add_ellipsoid(body, (pc.x, pc.y + 0.076, pc.z), (0.014, 0.012, 0.014), "sequin", h_b, rings_v=4, sides=8)
            # Curved pouring spout jutting forward (+Z)
            add_tube(
                body,
                [(pc.x, pc.y - 0.010, pc.z + 0.055), (pc.x, pc.y + 0.015, pc.z + 0.105), (pc.x, pc.y + 0.048, pc.z + 0.125)],
                [0.018, 0.013, 0.009],
                7,
                "teapot",
                h_b,
            )
            # Curved loop handle tucked cleanly through her hand!
            add_tube(
                body,
                [(pc.x, pc.y + 0.036, pc.z - 0.058), (pc.x + 0.008, pc.y + 0.020, pc.z - 0.098), (pc.x + 0.008, pc.y - 0.020, pc.z - 0.095), (pc.x, pc.y - 0.032, pc.z - 0.056)],
                [0.009, 0.009, 0.009, 0.009],
                6,
                "teapot",
                h_b,
            )

        # LEFT HAND (+X): Cream teacup & saucer ready to hand to travellers!
        if side == "l":
            cc = palm + Vector((0.010, 0.018, 0.045))
            # Saucer
            add_ellipsoid(body, (cc.x, cc.y - 0.018, cc.z), (0.048, 0.008, 0.048), "apron-trim", h_b, rings_v=4, sides=10)
            # Cup body
            c_r0 = [(cc.x + 0.026 * math.cos(a), cc.y - 0.014, cc.z + 0.026 * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
            c_r1 = [(cc.x + 0.034 * math.cos(a), cc.y + 0.032, cc.z + 0.034 * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
            add_loft(body, [c_r0, c_r1], "apron-trim", h_b, smooth=True)
            # Dark tea surface inside cup
            add_ellipsoid(body, (cc.x, cc.y + 0.028, cc.z), (0.028, 0.006, 0.028), "tea", h_b, rings_v=4, sides=10)

        # Legs & fierce crimson stage heels resting cleanly on y = 0!
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.045)

        add_tube(
            body,
            [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(knee), tuple(ankle)],
            [0.034, 0.026, 0.020],
            8,
            "turnip-white",
            leg_skin,
        )

        fx = ankle.x
        # Crimson stiletto heel post touching y = 0
        add_tube(body, [(fx, 0.052, -0.034), (fx, 0.000, -0.042)], [0.011, 0.007], 5, "teapot", ft_b, smooth=False)
        # Front sole touching y = 0
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.012)
            for w, z in ((0.024, 0.020), (0.030, 0.072), (0.014, 0.126))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sole", ft_b)
        pump_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.024, 0.046, -0.042),
                (0.026, 0.024, 0.010),
                (0.030, 0.012, 0.072),
                (0.012, 0.012, 0.128),
                (0.024, 0.078, -0.032),
                (0.025, 0.046, 0.036),
                (0.024, 0.036, 0.082),
                (0.010, 0.022, 0.124),
            )
            for s in (-1, 1)
        ]
        body.hull(pump_pts, "teapot", ft_b)


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_turnip_body_dress_and_apron(body)
    build_turnip_head_and_leaf_mane(body)
    build_arms_teapot_and_heels(body)

    rig = armature("tina-turnip-rig", BIPED)
    mesh_obj = body.finish("tina-turnip", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=0.92, knee=0.90, waddle=4.0, head=(-4.0, 5.0, 3.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Tina Turnip.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="coach-station", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
