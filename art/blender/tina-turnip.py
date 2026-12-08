"""Tina Turnip (#335), powerhouse tea-kiosk diva in Coach Station: a plump tapered purple-top
white turnip bulb crowned with an enormous sculpted angular folded green-leaf 80s diva mane,
glamorous winged eyes and crimson lipstick, wearing a cinched hourglass gold sequinned stage
mini-dress with pleated shimmer hem under a contoured teal Coach Station tea-kiosk apron with
ruffled trim, pocket towel, back bow and gold badge, leafy stem arms with sculpted hands
gripping a classic red-and-gold ceramic teapot in her right hand and cradling a handled teacup
and saucer in her left, on shaped root-stem legs in strappy crimson stiletto heels.
About 1.46 m tall.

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
    "turnip-purple": "#7A527C",  # muted dusk purple turnip crown & upper bulb
    "turnip-white": "#E4DFD2",   # creamy turnip-white face & lower bulb
    "leaf-dark": "#2F4A36",      # STYLE.md Stem: deep leafy mane base & stem limbs
    "leaf-mid": "#3E5E44",       # STYLE.md Leaf: lush angular folded leaf mane fronds
    "leaf-light": "#5E7E56",     # sunlit leafy mane tips & shoulder bracts
    "dress": "#C99A54",          # STYLE.md Lamp amber: short sequinned stage dress
    "sequin": "#E3C58A",         # STYLE.md Sign gold: sequin shimmer, pleated hem & badge
    "apron": "#5FA39A",          # STYLE.md Spray teal: tea-kiosk apron over dress
    "apron-trim": "#E8E4DC",     # STYLE.md UI text: apron trim, pocket, bow & teacup
    "teapot": "#C8483B",         # STYLE.md Poster red: classic station ceramic teapot & heels
    "tea": "#5A332D",            # STYLE.md Brick shade: hot tea inside teacup
    "sole": "#1C1D22",           # STYLE.md UI ground: outsole
    "eyes": "#F4EFE6",           # expressive diva sclera
    "pupils": "#16161A",         # dark ink pupils
    "eye-shine": "#FFE3A0",      # STYLE.md Bulb: warm catchlight
    "eyelids": "#5A3E62",        # glamorous plum eyeshadow & lashes
    "brows": "#2A1C1A",          # bold arched diva brows
    "mouth": "#C8483B",          # bold belting crimson lipstick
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
        (0.072, 0.555, -0.004),  # hip
        (0.074, 0.315, 0.012),   # knee
        (0.076, 0.076, -0.006),  # ankle
        (0.076, 0.018, 0.120),   # heel toe
    ),
    back=(0.0, 0.850, -0.175),
    hand=(0.195, 0.640, 0.170),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def dress_skirt_skin(p: Vector) -> dict[str, float]:
    """Mini-dress & apron skirt skinning: upper bodice follows spine/chest, while the skirt
    below hip level drapes cleanly over the thighs on the front/sides so sitting (`sit`) and
    walking (`walk`) have zero leg poke-through."""
    if p.y >= 0.635:
        return TORSO_SKIN(p)
    front = smoothstep(-0.04, 0.05, p.z)
    leg_t = smoothstep(0.635, 0.455, p.y) * (0.15 + 0.68 * front)
    side_l = smoothstep(-0.08, 0.08, p.x)
    side_r = 1.0 - side_l
    w: dict[str, float] = {"hips": max(0.06, 1.0 - leg_t)}
    if side_l > 1e-4:
        w["thigh_l"] = leg_t * side_l
    if side_r > 1e-4:
        w["thigh_r"] = leg_t * side_r
    return w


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
    pole_end: Point | None = None,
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
        c1 = Vector(pole_end) if pole_end is not None else sum((Vector(p) for p in rings[-1]), Vector((0.0, 0.0, 0.0))) / n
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


def add_leaf_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    tip_extend: float = 0.016,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Angular folded diamond-section turnip leaf frond with crisp central midrib crease."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    n_hint = Vector(normal_dir).normalized()
    rings: list[list[Point]] = []
    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        n_vec = n_hint - t_vec * n_hint.dot(t_vec)
        if n_vec.length < 1e-4:
            alt = Vector((0.0, 1.0, 0.0)) if abs(t_vec.y) < 0.8 else Vector((0.0, 0.0, 1.0))
            n_vec = alt - t_vec * alt.dot(t_vec)
        n_vec.normalize()
        side_vec = t_vec.cross(n_vec).normalized()
        w, th = widths[i], thicknesses[i]
        # Crisp folded V-leaf cross-section: raised midrib ridge & thin beveled leaf edges
        rings.append([
            tuple(p + side_vec * w + n_vec * (th * 0.25)),
            tuple(p + n_vec * th),
            tuple(p - side_vec * w + n_vec * (th * 0.25)),
            tuple(p - n_vec * (th * 0.65)),
        ])
    end_dir = (pts[-1] - pts[-2]).normalized()
    pole_end = tuple(pts[-1] + end_dir * tip_extend)
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, pole_end=pole_end, smooth=smooth)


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
    """Sculpted hourglass gold sequinned stage mini-dress with crisp faceted shimmer hem
    under a contoured teal Coach Station tea-kiosk apron with curved pocket, tea-towel detail,
    back bow and gold badge."""
    # Hourglass sequinned stage dress (tapered neck -> curved bodice -> cinched waist -> flared skirt!)
    dress_profile = [
        (0.465, 0.214, 0.188, -0.188),  # flared shimmering gold mini-dress hem
        (0.515, 0.204, 0.180, -0.180),  # lower hip flex ring
        (0.585, 0.194, 0.172, -0.172),  # hip curve
        (0.675, 0.176, 0.156, -0.156),  # upper hip
        (0.765, 0.148, 0.136, -0.136),  # cinched diva waist!
        (0.875, 0.174, 0.158, -0.152),  # sculpted upper dress bodice
        (0.945, 0.152, 0.140, -0.136),  # tapered bodice neckline
        (0.985, 0.130, 0.122, -0.118),  # cinched turnip throat collar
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
        dress_skirt_skin,
        cap_start=False,
        smooth=True,
        row_parts={0: "sequin", 2: "sequin", 4: "sequin", 6: "sequin"},
    )
    # Pelvis cap tucked cleanly inside the hip level so nothing looks hollow from below
    add_ellipsoid(body, (0.0, 0.610, -0.004), (0.140, 0.048, 0.122), "dress", "hips", rings_v=5, sides=12)

    # Crisp angular pleated gold sequin skirt-hem ruffle (replaces 28 noisy dot blobs!)
    pleat_r0 = []
    pleat_r1 = []
    n_p = 24
    for i in range(n_p):
        a = 2.0 * math.pi * i / n_p
        ca, sa = math.cos(a), math.sin(a)
        flute = 1.0 + (0.045 if i % 2 == 0 else -0.020)
        pleat_r0.append((0.218 * flute * ca, 0.448, 0.192 * flute * sa))
        pleat_r1.append((0.210 * ca, 0.492, 0.184 * sa))
    add_loft(body, [pleat_r0, pleat_r1], "sequin", dress_skirt_skin, cap_start=False, cap_end=False, smooth=False)

    # Contoured teal Coach Station tea-kiosk apron curving snugly over the hourglass bodice!
    bib_levels = [
        (0.768, 0.104, 0.146),
        (0.865, 0.102, 0.168),
        (0.948, 0.088, 0.150),
    ]
    bib_rings = []
    n_b = 9
    for y, hw, zf in bib_levels:
        ring = []
        for k in range(n_b):
            t = -1.0 + 2.0 * k / (n_b - 1)
            ring.append((hw * t, y, zf - 0.022 * t * t))
        for k in range(n_b - 1, -1, -1):
            t = -1.0 + 2.0 * k / (n_b - 1)
            ring.append((hw * t * 0.94, y, zf - 0.022 * t * t - 0.012))
        bib_rings.append(ring)
    add_loft(body, bib_rings, "apron", "chest", smooth=True)

    # Crisp cream apron bib top edge & side trim pipings
    add_tube(body, [(-0.088, 0.948, 0.130), (0.0, 0.950, 0.152), (0.088, 0.948, 0.130)], [0.007, 0.008, 0.007], 5, "apron-trim", "chest")

    # Apron front skirt panel curving cleanly over the front half of the sequinned mini-dress!
    skirt_levels = [
        (0.505, 0.214, 0.192),  # white bottom trim hem (pleated gold dress peeks below!)
        (0.540, 0.210, 0.188),
        (0.615, 0.198, 0.176),
        (0.695, 0.180, 0.160),
        (0.768, 0.158, 0.146),
    ]
    apron_rings = []
    n_arc = 11
    for y, rx, rz in skirt_levels:
        ring = []
        for k in range(n_arc):
            ang = math.radians(-70.0 + 140.0 * k / (n_arc - 1))
            ring.append((rx * math.sin(ang), y, rz * math.cos(ang)))
        for k in range(n_arc - 1, -1, -1):
            ang = math.radians(-70.0 + 140.0 * k / (n_arc - 1))
            ring.append(((rx - 0.011) * math.sin(ang), y, (rz - 0.011) * math.cos(ang)))
        apron_rings.append(ring)
    add_loft(body, apron_rings, "apron", dress_skirt_skin, smooth=True, row_parts={0: "apron-trim"})

    # Apron neck strap, cinched waist sash & fuller sculpted cream back bow!
    add_tube(body, [(-0.082, 0.946, 0.134), (-0.095, 1.005, 0.025), (0.0, 1.015, -0.125), (0.095, 1.005, 0.025), (0.082, 0.946, 0.134)], [0.009] * 5, 5, "apron-trim", "chest")
    belt_pts = [(0.160 * math.cos(a), 0.768, 0.148 * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))]
    add_tube(body, belt_pts + [belt_pts[0]], [(0.009, 0.015)] * 21, 6, "apron-trim", TORSO_SKIN, cap_start=False, cap_end=False)
    add_ellipsoid(body, (0.0, 0.768, -0.156), (0.022, 0.020, 0.018), "apron-trim", "spine", rings_v=5, sides=8)
    for sx in (-1, 1):
        add_ellipsoid(body, (sx * 0.056, 0.772, -0.168), (0.052, 0.030, 0.018), "apron-trim", "spine", rot_xyz=(0.0, sx * -14.0, sx * 16.0))
        add_tube(body, [(sx * 0.016, 0.760, -0.162), (sx * 0.052, 0.655, -0.186)], [(0.015, 0.007), (0.012, 0.005)], 5, "apron-trim", dress_skirt_skin, smooth=False)

    # Curved flush front apron pocket hugging the apron skirt + gold "SIMPLY THE BEST" badge pin!
    pk_rings = []
    for y, rx, rz in ((0.578, 0.214, 0.194), (0.668, 0.198, 0.180)):
        ring = []
        for k in range(5):
            ang = math.radians(-22.0 + 44.0 * k / 4.0)
            ring.append((rx * math.sin(ang), y, rz * math.cos(ang)))
        for k in range(4, -1, -1):
            ang = math.radians(-22.0 + 44.0 * k / 4.0)
            ring.append(((rx - 0.014) * math.sin(ang), y, (rz - 0.014) * math.cos(ang)))
        pk_rings.append(ring)
    add_loft(body, pk_rings, "apron-trim", dress_skirt_skin, smooth=False)
    # Gold kiosk name badge on upper left bib
    add_ellipsoid(body, (0.052, 0.888, 0.168), (0.022, 0.014, 0.006), "sequin", "chest", rings_v=4, sides=8, smooth=False)


def build_turnip_head_and_leaf_mane(body: Body) -> None:
    """Real tapered purple-top white turnip bulb head (plump globe cheeks tapering crisply to
    neck & leafy stem rosette!) crowned with an ENORMOUS angular folded green-leaf 80s diva mane
    reaching HEIGHT = 1.46 m!"""
    head_skin = blend((0.94, "chest"), (1.02, "neck"), (1.08, "head"), soft=0.045)

    # Authentic tapered purple-and-white turnip bulb silhouette (distinct pinch at neck -> wide
    # globe turnip cheeks -> tapered purple shoulder crown -> leafy rosette!)
    turnip_profile = [
        (0.960, 0.134, 0.126, -0.124),  # pinched lower turnip taproot base into collar
        (1.018, 0.184, 0.174, -0.168),  # plump creamy white lower turnip cheeks
        (1.092, 0.204, 0.192, -0.186),  # fullest round-faceted turnip equator!
        (1.162, 0.182, 0.174, -0.170),  # purple-top turnip shoulder/brow
        (1.220, 0.132, 0.128, -0.126),  # tapered purple turnip crown
        (1.254, 0.068, 0.066, -0.066),  # stem rosette base
    ]
    segs = 20
    t_rings = []
    for idx, (y, hw, fz, bz) in enumerate(turnip_profile):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Subtle organic turnip bulb ribbing on the upper purple crown (keeping face clean!)
            rib = 1.0 + (0.026 * math.cos(6.0 * a) * (1.0 - 0.7 * max(0.0, sa)) if idx in (3, 4) else 0.0)
            z = (fz if sa >= 0 else -bz) * rib * sa + 0.010
            ring.append((hw * rib * ca, y, z))
        t_rings.append(ring)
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
        ex, ey, ez = sx * 0.064, 1.116, 0.190
        yaw = sx * 20.0
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.026, 0.015), "eyes", "head", rings_v=6, sides=10, rot_xyz=(0.0, yaw, 0.0))
        add_ellipsoid(body, (ex + sx * 0.004, ey, ez + 0.011), (0.013, 0.014, 0.007), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.005, ey + 0.006, ez + 0.016), (0.005, 0.005, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        # Glamorous winged plum eyeshadow & lashes (`eyelids`)
        add_tube(
            body,
            [
                (ex - sx * 0.024, ey + 0.016, ez + 0.014),
                (ex, ey + 0.024, ez + 0.016),
                (ex + sx * 0.028, ey + 0.020, ez + 0.006),
                (ex + sx * 0.045, ey + 0.032, ez - 0.008),
            ],
            [0.005, 0.008, 0.007, 0.003],
            5,
            "eyelids",
            "head",
        )
        # Confident arched diva brows
        add_tube(
            body,
            [(ex - sx * 0.018, ey + 0.036, ez + 0.012), (ex + sx * 0.006, ey + 0.046, ez + 0.004), (ex + sx * 0.034, ey + 0.036, ez - 0.010)],
            [0.0045, 0.0065, 0.004],
            5,
            "brows",
            "head",
        )

    # Cute sculpted turnip button nose & bold crimson singing diva lips!
    add_ellipsoid(body, (0.0, 1.082, 0.203), (0.016, 0.013, 0.014), "turnip-white", "head", rings_v=5, sides=8)
    add_tube(
        body,
        [(-0.044, 1.044, 0.188), (-0.018, 1.052, 0.198), (0.0, 1.049, 0.202), (0.018, 1.052, 0.198), (0.044, 1.044, 0.188)],
        [0.006, 0.010, 0.0085, 0.010, 0.006],
        6,
        "mouth",
        "head",
    )
    add_tube(
        body,
        [(-0.040, 1.036, 0.186), (-0.016, 1.030, 0.198), (0.0, 1.028, 0.200), (0.016, 1.030, 0.198), (0.040, 1.036, 0.186)],
        [0.005, 0.0095, 0.011, 0.0095, 0.005],
        6,
        "mouth",
        "head",
    )

    # ENORMOUS ANGULAR FOLDED TURNIP-LEAF 80S DIVA MANE (true crisp folded vegetable leaves!)
    # Sculpted dark leafy stem rosette core + 18 broad angular folded turnip-leaf blades up to HEIGHT = 1.46 m!
    add_ellipsoid(body, (0.0, 1.252, -0.010), (0.140, 0.082, 0.132), "leaf-dark", "head", rings_v=6, sides=12)
    add_ellipsoid(body, (0.0, 1.158, -0.100), (0.162, 0.115, 0.095), "leaf-dark", "head", rings_v=6, sides=12)

    # (spine_pts, widths, thicknesses, normal_dir, part)
    fronds = [
        # Towering spiky crown turnip leaves reaching HEIGHT = 1.46 m!
        ([(-0.020, 1.258, 0.016), (-0.010, 1.352, 0.036), (0.018, 1.418, 0.022), (0.042, 1.448, -0.004)], [0.026, 0.052, 0.038, 0.012], [0.014, 0.012, 0.008, 0.004], (0.0, 0.3, 1.0), "leaf-light"),
        ([(0.040, 1.252, 0.008), (0.092, 1.340, 0.018), (0.142, 1.400, 0.002), (0.172, 1.392, -0.024)], [0.024, 0.048, 0.036, 0.010], [0.014, 0.011, 0.008, 0.004], (0.3, 0.4, 0.85), "leaf-mid"),
        ([(-0.058, 1.252, 0.008), (-0.114, 1.338, 0.020), (-0.164, 1.394, 0.004), (-0.190, 1.384, -0.022)], [0.024, 0.048, 0.036, 0.010], [0.014, 0.011, 0.008, 0.004], (-0.3, 0.4, 0.85), "leaf-mid"),
        ([(0.018, 1.264, -0.044), (0.046, 1.362, -0.088), (0.070, 1.426, -0.126), (0.078, 1.408, -0.156)], [0.026, 0.054, 0.040, 0.012], [0.014, 0.012, 0.008, 0.004], (0.2, 0.7, -0.6), "leaf-light"),
        ([(-0.046, 1.264, -0.044), (-0.080, 1.360, -0.084), (-0.112, 1.418, -0.120), (-0.122, 1.396, -0.150)], [0.026, 0.054, 0.040, 0.012], [0.014, 0.012, 0.008, 0.004], (-0.2, 0.7, -0.6), "leaf-mid"),
        # Sweeping teased spiky leafy fringe across purple forehead!
        ([(-0.074, 1.232, 0.084), (-0.010, 1.256, 0.150), (0.062, 1.240, 0.156), (0.112, 1.210, 0.130)], [0.022, 0.042, 0.032, 0.010], [0.012, 0.010, 0.007, 0.004], (0.0, 0.7, 0.7), "leaf-light"),
        ([(0.050, 1.242, 0.078), (0.122, 1.240, 0.118), (0.180, 1.204, 0.104), (0.212, 1.164, 0.072)], [0.020, 0.038, 0.030, 0.009], [0.012, 0.010, 0.007, 0.004], (0.5, 0.6, 0.6), "leaf-mid"),
        # Huge dramatic side-exploding folded turnip-leaf lion's-mane waves!
        ([(0.120, 1.220, 0.014), (0.214, 1.224, 0.024), (0.274, 1.182, 0.006), (0.294, 1.124, -0.020)], [0.026, 0.054, 0.042, 0.012], [0.014, 0.011, 0.008, 0.004], (0.6, 0.6, 0.5), "leaf-light"),
        ([(-0.120, 1.220, 0.014), (-0.214, 1.226, 0.024), (-0.274, 1.184, 0.006), (-0.294, 1.126, -0.020)], [0.026, 0.054, 0.042, 0.012], [0.014, 0.011, 0.008, 0.004], (-0.6, 0.6, 0.5), "leaf-light"),
        ([(0.138, 1.162, -0.022), (0.228, 1.124, -0.028), (0.274, 1.052, -0.046), (0.264, 0.978, -0.070)], [0.028, 0.056, 0.042, 0.012], [0.014, 0.011, 0.008, 0.004], (0.85, 0.3, 0.4), "leaf-mid"),
        ([(-0.138, 1.162, -0.022), (-0.228, 1.124, -0.028), (-0.274, 1.052, -0.046), (-0.264, 0.978, -0.070)], [0.028, 0.056, 0.042, 0.012], [0.014, 0.011, 0.008, 0.004], (-0.85, 0.3, 0.4), "leaf-mid"),
        ([(0.128, 1.092, -0.056), (0.194, 1.032, -0.074), (0.220, 0.958, -0.090), (0.204, 0.900, -0.104)], [0.024, 0.048, 0.036, 0.010], [0.012, 0.010, 0.007, 0.004], (0.85, 0.2, -0.4), "leaf-dark"),
        ([(-0.128, 1.092, -0.056), (-0.194, 1.032, -0.074), (-0.220, 0.958, -0.090), (-0.204, 0.900, -0.104)], [0.024, 0.048, 0.036, 0.010], [0.012, 0.010, 0.007, 0.004], (-0.85, 0.2, -0.4), "leaf-dark"),
        # Lush back cascading folded turnip-leaf mane
        ([(0.0, 1.220, -0.108), (0.0, 1.190, -0.196), (0.0, 1.110, -0.242), (0.0, 1.018, -0.228)], [0.032, 0.064, 0.048, 0.014], [0.016, 0.013, 0.009, 0.004], (0.0, 0.3, -1.0), "leaf-mid"),
        ([(0.082, 1.192, -0.100), (0.144, 1.140, -0.174), (0.170, 1.060, -0.206), (0.156, 0.978, -0.194)], [0.028, 0.056, 0.042, 0.012], [0.014, 0.012, 0.008, 0.004], (0.4, 0.3, -0.85), "leaf-light"),
        ([(-0.082, 1.192, -0.100), (-0.144, 1.140, -0.174), (-0.170, 1.060, -0.206), (-0.156, 0.978, -0.194)], [0.028, 0.056, 0.042, 0.012], [0.014, 0.012, 0.008, 0.004], (-0.4, 0.3, -0.85), "leaf-light"),
        ([(0.044, 1.112, -0.115), (0.072, 1.036, -0.172), (0.082, 0.952, -0.184), (0.070, 0.892, -0.172)], [0.024, 0.048, 0.036, 0.010], [0.012, 0.010, 0.007, 0.004], (0.2, 0.1, -0.95), "leaf-dark"),
        ([(-0.044, 1.112, -0.115), (-0.072, 1.036, -0.172), (-0.082, 0.952, -0.184), (-0.070, 0.892, -0.172)], [0.024, 0.048, 0.036, 0.010], [0.012, 0.010, 0.007, 0.004], (-0.2, 0.1, -0.95), "leaf-dark"),
    ]
    for spine_pts, ws, ths, n_dir, part in fronds:
        add_leaf_blade(body, spine_pts, ws, ths, n_dir, part, "head", tip_extend=0.020, smooth=False)


def build_arms_teapot_and_heels(body: Body) -> None:
    """Tapered leafy stem arms with leaf-bract shoulder caps, gold cuff bracelets, sculpted
    hands with thumbs & fingers gripping a classic red-and-gold ceramic teapot (right) and
    handled teacup & saucer (left), on shaped root-stem legs in strappy crimson stage heels."""
    for side, sx in SIDES.items():
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        # Cute flared leafy-bract shoulder ruffle where stem arm emerges from bodice!
        add_leaf_blade(
            body,
            [
                tuple(sh + Vector((-sx * 0.020, 0.022, 0.0))),
                tuple(sh + Vector((sx * 0.018, 0.012, 0.006))),
                tuple(sh + Vector((sx * 0.042, -0.024, 0.012))),
            ],
            [0.020, 0.032, 0.016],
            [0.008, 0.007, 0.004],
            (sx * 0.7, 0.7, 0.1),
            "leaf-mid",
            blend((sh.y - 0.02, u_b), (sh.y + 0.02, "chest"), soft=0.03),
            tip_extend=0.010,
            smooth=False,
        )

        palm = wr.lerp(tip, 0.40)
        cuff = el.lerp(wr, 0.78)
        add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff), tuple(wr), tuple(palm)],
            [0.028, 0.024, 0.022, 0.030, 0.021, 0.019],
            8,
            "leaf-dark",
            arm_skin,
            row_parts={3: "sequin"},
        )
        # Sculpted leafy hand with distinct thumb & curled fingers!
        add_ellipsoid(body, tuple(palm), (0.025, 0.022, 0.027), "leaf-dark", h_b, rings_v=5, sides=8)
        th_b = palm + Vector((-sx * 0.016, 0.014, 0.008))
        th_t = th_b + Vector((-sx * 0.012, 0.010, 0.028))
        add_tube(body, [tuple(th_b), tuple(th_t)], [0.009, 0.0065], 5, "leaf-mid", h_b)
        f_dir = (tip - wr).normalized()
        add_tube(
            body,
            [tuple(palm + f_dir * 0.014), tuple(palm + f_dir * 0.034 + Vector((-sx * 0.008, -0.006, 0.008))), tuple(palm + f_dir * 0.044 + Vector((-sx * 0.016, 0.004, 0.002)))],
            [(0.019, 0.011), (0.017, 0.010), (0.012, 0.007)],
            6,
            "leaf-dark",
            h_b,
        )

        # RIGHT HAND (-X): Classic round station ceramic TEAPOT gripped cleanly by its handle!
        if side == "r":
            pc = palm + Vector((-0.026, 0.016, 0.092))
            add_ellipsoid(body, tuple(pc), (0.068, 0.062, 0.072), "teapot", h_b, rings_v=7, sides=12)
            band = [(pc.x + 0.070 * math.cos(a), pc.y + 0.004, pc.z + 0.074 * math.sin(a)) for a in (2 * math.pi * i / 14 for i in range(14))]
            add_tube(body, band + [band[0]], [0.006] * 15, 5, "sequin", h_b, cap_start=False, cap_end=False)
            add_ellipsoid(body, (pc.x, pc.y + 0.056, pc.z), (0.042, 0.018, 0.042), "teapot", h_b, rings_v=5, sides=10)
            add_ellipsoid(body, (pc.x, pc.y + 0.076, pc.z), (0.014, 0.012, 0.014), "sequin", h_b, rings_v=4, sides=8)
            add_tube(
                body,
                [(pc.x, pc.y - 0.010, pc.z + 0.055), (pc.x, pc.y + 0.016, pc.z + 0.108), (pc.x, pc.y + 0.050, pc.z + 0.128)],
                [0.018, 0.013, 0.009],
                7,
                "teapot",
                h_b,
            )
            add_tube(
                body,
                [(pc.x, pc.y + 0.036, pc.z - 0.058), (pc.x + 0.010, pc.y + 0.020, pc.z - 0.098), (pc.x + 0.010, pc.y - 0.020, pc.z - 0.095), (pc.x, pc.y - 0.032, pc.z - 0.056)],
                [0.009, 0.009, 0.009, 0.009],
                6,
                "teapot",
                h_b,
            )

        # LEFT HAND (+X): Cream teacup (with delicate ear handle!) & saucer, clear of apron in sit/idle!
        if side == "l":
            cc = palm + Vector((0.026, 0.028, 0.062))
            add_ellipsoid(body, (cc.x, cc.y - 0.018, cc.z), (0.050, 0.008, 0.050), "apron-trim", h_b, rings_v=4, sides=10)
            c_r0 = [(cc.x + 0.026 * math.cos(a), cc.y - 0.014, cc.z + 0.026 * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
            c_r1 = [(cc.x + 0.035 * math.cos(a), cc.y + 0.034, cc.z + 0.035 * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
            add_loft(body, [c_r0, c_r1], "apron-trim", h_b, smooth=True)
            # Gold rim & cute teacup loop handle
            add_ellipsoid(body, (cc.x, cc.y + 0.030, cc.z), (0.029, 0.006, 0.029), "tea", h_b, rings_v=4, sides=10)
            add_tube(
                body,
                [(cc.x + 0.030, cc.y + 0.024, cc.z), (cc.x + 0.050, cc.y + 0.016, cc.z), (cc.x + 0.048, cc.y - 0.004, cc.z), (cc.x + 0.026, cc.y - 0.006, cc.z)],
                [0.0045] * 4,
                5,
                "apron-trim",
                h_b,
            )

        # Shaped creamy root-stem legs (thigh -> knee -> sculpted calf -> slender ankle!) & strappy crimson heels!
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"
        leg_skin = blend((0.0, ft_b), (ankle.y + 0.02, sh_b), (knee.y, th_b), (hip.y + 0.02, "hips"), axis=1, soft=0.045)

        calf = knee.lerp(ankle, 0.36) + Vector((0.0, 0.0, -0.008))
        add_tube(
            body,
            [tuple(hip + Vector((0.0, 0.02, 0.0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(calf), tuple(ankle)],
            [0.038, 0.033, 0.026, 0.030, 0.019],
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
        # Diva crimson ankle strap with tiny gold clasp
        strap_pts = [(fx + 0.024 * math.cos(a), 0.082, -0.006 + 0.024 * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
        add_tube(body, strap_pts + [strap_pts[0]], [0.0055] * 13, 5, "teapot", ft_b, cap_start=False, cap_end=False)
        add_ellipsoid(body, (fx + sx * 0.026, 0.082, -0.006), (0.005, 0.007, 0.007), "sequin", ft_b, rings_v=4, sides=6, smooth=False)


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
