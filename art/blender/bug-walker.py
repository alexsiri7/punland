"""The bug-walker (#345), harried stick insect walking Punland's pet bugs on High Street:
a tall, thin twig-brown stick insect with segmented knobby twig limbs, long antennae, a
harried expression, a teal walker's scarf, crossbody treat pouch and sensible trainers,
clutching a chaotic tangle of colourful leads attached to five pet bugs on the pavement:
two beetles (one indigo stag beetle, one forest-green beetle), a spotted red ladybird, a
scampering ant, and a very slow spiral-shelled snail lagging behind. About 1.68 m tall.

    blender -b --factory-startup --python art/blender/bug-walker.py -- \\
        --out frontend/public/models/characters/bug-walker.glb \\
        [--previews docs/screenshots/blender/bug-walker]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, Rig, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, bones as biped_bones, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "twig": "#7A5E42",          # warm twig-brown stick insect body & limbs
    "twig-joint": "#5A422E",    # darker woody twig nodes, knees & antennae
    "twig-leaf": "#4E6E4A",     # subtle leaf-green thorax bud accents
    "scarf": "#5FA39A",         # STYLE.md Spray teal: windswept bug-walker scarf
    "pouch": "#4A464E",         # STYLE.md Kerb: crossbody treat satchel & waist belt
    "brass": "#E3C58A",         # STYLE.md Sign gold: satchel buckle, whistle & lead clips
    "trainers": "#D9CDB4",      # STYLE.md Flyer paper: sensible walking trainers
    "sole": "#26272E",          # STYLE.md Slot: trainer outsole & ant legs/spots
    "lead-red": "#C8483B",      # STYLE.md Poster red: ladybird shell & lead
    "lead-amber": "#C99A54",    # STYLE.md Lamp amber: snail shell & lead
    "lead-violet": "#8A7FA8",   # STYLE.md Poster violet: lead
    "lead-blue": "#4F6A8A",     # STYLE.md Hoodie blue: beetle #1 carapace & lead
    "beetle-green": "#3E5E44",  # STYLE.md Leaf: beetle #2 shell
    "ant-body": "#5A332D",      # STYLE.md Brick shade: scampering ant
    "snail-body": "#939872",    # soft olive-cream snail foot & stalks
    "snail-band": "#784C34",    # coiled shell spiral stripe
    "pet-eye": "#16161A",       # pet bug eyes (distinct from 'eyes'/'pupils' for face.ts!)
    "eyes": "#E8E4DC",          # stick insect's wide harried eyes
    "pupils": "#16161A",        # harried darting pupils
    "eye-shine": "#FFE3A0",     # catchlight
    "eyelids": "#634B34",       # stick-insect upper lids
    "brows": "#2A1C1A",         # worried angled brows
    "mouth": "#2A1C1A",         # frazzled open-ish "wait up!" grimace
}

HEIGHT = 1.68

BIPED = Biped(
    spine=(
        (0.0, 0.840, -0.010),  # hips (very long thin stick-insect legs!)
        (0.0, 1.030, -0.002),  # spine
        (0.0, 1.240, 0.010),   # chest (slight harried forward lean)
        (0.0, 1.385, 0.022),   # long thin insect neck
        (0.0, 1.460, 0.032),   # small angular stick-insect head
        (0.0, HEIGHT, 0.028),  # crown (top of antennae tips)
    ),
    arm=(
        (0.095, 1.290, 0.014),  # narrow stick shoulder
        (0.165, 1.095, 0.075),  # bent harried elbow
        (0.135, 0.960, 0.215),  # wrist pulled forward by leads!
        (0.105, 0.935, 0.265),  # claw hand clutching tangled leads
    ),
    leg=(
        (0.056, 0.840, -0.010), # narrow stick hip
        (0.070, 0.455, 0.024),  # knobby twig knee
        (0.068, 0.075, -0.008), # ankle
        (0.068, 0.018, 0.116),  # trainer toe
    ),
    back=(0.0, 1.180, -0.095),
    hand=(0.120, 0.945, 0.240),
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
    rings_v: int = 5,
    sides: int = 8,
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
# Stick insect body, wardrobe & harried head
# ---------------------------------------------------------------------------


def build_stick_body(body: Body) -> None:
    """Slender segmented twig-brown stick insect trunk, knobby bamboo-like nodes, windswept
    teal walker's scarf, and crossbody treat satchel."""
    trunk_pts = [
        (0.0, 0.780, -0.025),  # tapered stick abdomen base
        (0.0, 0.875, -0.010),  # hip node
        (0.0, 0.990, -0.004),  # mid-abdomen segment
        (0.0, 1.115, 0.004),   # waist node
        (0.0, 1.245, 0.012),   # slender thorax
        (0.0, 1.355, 0.020),   # long thin prothorax neck
        (0.0, 1.435, 0.028),   # head join
    ]
    trunk_r = [0.032, 0.056, 0.044, 0.054, 0.062, 0.038, 0.030]
    body_skin = blend((0.0, "hips"), (0.98, "spine"), (1.18, "chest"), (1.34, "neck"), (1.42, "head"), soft=0.05)
    add_tube(body, trunk_pts, trunk_r, 10, "twig", body_skin, row_parts={1: "twig-joint", 3: "twig-joint"})

    # Subtle little leafy twig buds sprouting off his back/shoulders (unmistakable stick insect!)
    for bx, by, bz, yaw in ((0.055, 1.210, -0.025, 35.0), (-0.052, 1.075, -0.032, -40.0), (0.044, 0.935, -0.035, 25.0)):
        add_ellipsoid(body, (bx, by, bz), (0.016, 0.036, 0.009), "twig-leaf", body_skin, rot_xyz=(18.0, yaw, 32.0 if bx > 0 else -32.0))

    # Windswept teal walker's scarf wrapped around his thin stick neck with fluttering tail!
    scarf_ring = [(0.054 * math.cos(a), 1.335, 0.020 + 0.052 * math.sin(a)) for a in (2.0 * math.pi * i / 12 for i in range(12))]
    add_tube(body, scarf_ring + [scarf_ring[0]], [0.022] * 13, 6, "scarf", "chest", cap_start=False, cap_end=False)
    # Fluttering scarf tail streaming behind him from being dragged along!
    add_tube(
        body,
        [(0.035, 1.325, -0.022), (0.062, 1.295, -0.105), (0.088, 1.258, -0.195), (0.102, 1.235, -0.255)],
        [(0.024, 0.010), (0.028, 0.010), (0.026, 0.009), (0.014, 0.006)],
        6,
        "scarf",
        "chest",
    )

    # Crossbody bug-walker treat pouch & belt (like protagonist's strap + utility bag!)
    strap_pts = [
        (-0.068, 1.320, 0.032),
        (-0.022, 1.205, 0.072),
        (0.042, 1.055, 0.064),
        (0.082, 0.945, 0.024),
        (0.065, 0.985, -0.062),
        (-0.010, 1.155, -0.072),
        (-0.068, 1.320, 0.032),
    ]
    add_tube(body, strap_pts, [(0.011, 0.005)] * len(strap_pts), 5, "pouch", TORSO_SKIN)
    # Treat satchel resting at left hip (+X) with gleaming brass clasp
    pouch_pts = [
        (0.082 + dx, 0.918 + dy, 0.012 + dz)
        for dx in (-0.028, 0.032)
        for dy in (-0.056, 0.048)
        for dz in (-0.052, 0.052)
    ]
    body.hull(pouch_pts, "pouch", "hips")
    add_ellipsoid(body, (0.114, 0.918, 0.012), (0.007, 0.012, 0.016), "brass", "hips")
    # Tiny brass dog/bug-walker whistle hanging on chest strap!
    add_tube(body, [(-0.018, 1.205, 0.076), (-0.018, 1.165, 0.082)], [0.003, 0.003], 4, "brass", "chest")
    add_ellipsoid(body, (-0.018, 1.152, 0.084), (0.009, 0.015, 0.011), "brass", "chest")


def build_stick_head(body: Body) -> None:
    """Small angular stick-insect head with long swept antennae, huge harried googly bug eyes,
    worried brows, and frazzled 'slow down!' mouth."""
    # Angular elongated stick-insect head tilted slightly forward
    add_ellipsoid(body, (0.0, 1.495, 0.042), (0.062, 0.076, 0.070), "twig", "head", rings_v=7, sides=12, rot_xyz=(14.0, 0.0, 0.0))
    # Pointed chin / mandibles taper
    add_ellipsoid(body, (0.0, 1.438, 0.072), (0.038, 0.032, 0.038), "twig", "head", rings_v=5, sides=8)

    # Long expressive segmented stick-insect antennae reaching HEIGHT = 1.68 m!
    for sx in (-1, 1):
        add_tube(
            body,
            [
                (sx * 0.024, 1.555, 0.068),
                (sx * 0.058, 1.628, 0.082),
                (sx * 0.095, 1.676, 0.052),
                (sx * 0.118, 1.662, 0.012),
            ],
            [0.008, 0.006, 0.0045, 0.003],
            5,
            "twig-joint",
            "head",
        )

    # Big harried wide-open stick-insect eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.046, 1.512, 0.088
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.029, 0.022), "eyes", "head", rings_v=6, sides=10)
        # Slightly harried darting pupils
        add_ellipsoid(body, (ex + sx * 0.004, ey - 0.003, ez + 0.018), (0.010, 0.011, 0.007), "pupils", "head", rings_v=5, sides=8)
        add_ellipsoid(body, (ex + 0.006, ey + 0.006, ez + 0.022), (0.0045, 0.0045, 0.003), "eye-shine", "head", rings_v=4, sides=6)
        add_ellipsoid(body, (ex, ey + 0.018, ez + 0.006), (0.028, 0.010, 0.018), "eyelids", "head", rings_v=5, sides=8)
        # Worried upward-inward harried brows!
        add_tube(
            body,
            [(sx * 0.018, 1.556, 0.098), (sx * 0.046, 1.546, 0.094), (sx * 0.072, 1.532, 0.082)],
            [0.0045, 0.0055, 0.004],
            5,
            "brows",
            "head",
        )

    # Frazzled wavy "wait up!" mouth
    add_tube(
        body,
        [(-0.026, 1.448, 0.098), (-0.010, 1.456, 0.106), (0.008, 1.446, 0.108), (0.026, 1.454, 0.098)],
        [0.004, 0.005, 0.005, 0.004],
        5,
        "mouth",
        "head",
    )


def build_stick_limbs_and_trainers(body: Body) -> None:
    """Thin knobby twig arms & legs with sensible walking trainers planted cleanly on y = 0."""
    for side, sx in SIDES.items():
        # Twig arms
        sh, el, wr, tip = (Vector(mirror(p, sx)) for p in BIPED.arm)
        u_b, f_b, h_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        arm_skin = blend((0.0, h_b), (wr.y, f_b), (el.y, u_b), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        add_tube(body, [tuple(sh), tuple(el)], [0.022, 0.018], 6, "twig", u_b)
        add_ellipsoid(body, tuple(el), (0.024, 0.024, 0.024), "twig-joint", u_b)
        add_tube(body, [tuple(el), tuple(wr)], [0.018, 0.015], 6, "twig", f_b)
        add_ellipsoid(body, tuple(wr.lerp(tip, 0.45)), (0.020, 0.018, 0.026), "twig-joint", h_b)

        # Long knobby twig legs
        hip, knee, ankle, toe = (Vector(mirror(p, sx)) for p in BIPED.leg)
        th_b, sh_b, ft_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        add_tube(body, [tuple(hip), tuple(knee)], [0.024, 0.019], 6, "twig", th_b)
        add_ellipsoid(body, tuple(knee), (0.026, 0.026, 0.026), "twig-joint", th_b)
        add_tube(body, [tuple(knee), tuple(ankle)], [0.018, 0.015], 6, "twig", sh_b)

        # Sensible canvas walking trainers flush at y = 0.0!
        fx = ankle.x
        sole_pts = [
            (fx + s * w, y, z)
            for y in (0.000, 0.018)
            for w, z in ((0.032, -0.046), (0.038, 0.014), (0.038, 0.082), (0.024, 0.128))
            for s in (-1, 1)
        ]
        body.hull(sole_pts, "sole", ft_b)
        shoe_pts = [
            (fx + s * w, y, z)
            for (w, y, z) in (
                (0.032, 0.016, -0.042),
                (0.038, 0.016, 0.080),
                (0.022, 0.016, 0.124),
                (0.030, 0.082, -0.032),
                (0.032, 0.082, 0.028),
                (0.034, 0.054, 0.080),
                (0.018, 0.038, 0.118),
            )
            for s in (-1, 1)
        ]
        body.hull(shoe_pts, "trainers", ft_b)
        # Teal trainer stripes & laces
        for ly, lz in ((0.068, 0.046), (0.056, 0.064)):
            add_tube(body, [(fx - 0.014, ly, lz), (fx + 0.014, ly, lz)], [0.0035, 0.0035], 4, "scarf", ft_b)


# ---------------------------------------------------------------------------
# The Pack of 5 Pet Bugs & Tangled Leads (lifted on jointed legs, rigged & scurrying!)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BugSpec:
    name: str
    cx: float
    cz: float
    yaw_deg: float
    pivot_y: float
    has_legs: bool = True


BUG_SPECS: tuple[BugSpec, ...] = (
    BugSpec("stag", 0.36, 0.45, 24.0, 0.058, True),
    BugSpec("scarab", -0.30, 0.46, -24.0, 0.056, True),
    BugSpec("ladybird", 0.04, 0.47, 6.0, 0.052, True),
    BugSpec("ant", -0.46, 0.20, -56.0, 0.060, True),
    BugSpec("snail", 0.35, -0.36, -16.0, 0.026, False),
)


def _bug_world(spec: BugSpec, p: Point) -> Point:
    """Transforms a point from a bug's local frame (+Z forward, +Y up, +X left) to glTF world."""
    a = math.radians(spec.yaw_deg)
    ca, sa = math.cos(a), math.sin(a)
    lx, ly, lz = p
    return (spec.cx + lx * ca + lz * sa, ly, spec.cz - lx * sa + lz * ca)


def _bug_ellipsoid(
    body: Body,
    spec: BugSpec,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin,
    rings_v: int = 5,
    sides: int = 8,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    rx, ry, rz = rot_xyz
    return add_ellipsoid(
        body,
        _bug_world(spec, center),
        radii,
        part,
        skin,
        rings_v=rings_v,
        sides=sides,
        rot_xyz=(rx, ry + spec.yaw_deg, rz),
        smooth=smooth,
    )


def _bug_tube(
    body: Body,
    spec: BugSpec,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    sides: int,
    part: str,
    skin: Skin,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = False,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    world_spine = [_bug_world(spec, p) for p in spine]
    return add_tube(
        body,
        world_spine,
        radii,
        sides,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        row_parts=row_parts,
    )


def _add_bug_legs(
    body: Body,
    spec: BugSpec,
    x_hip: float,
    y_hip: float,
    z_hips: tuple[float, float, float],
    knee_out: float,
    knee_y: float,
    foot_out: float,
    z_knees: tuple[float, float, float],
    z_feet: tuple[float, float, float],
    part: str = "sole",
    thickness: float = 1.0,
) -> None:
    """Adds six visible, high-kneed, angular jointed insect legs in an alternating tripod rig:
    Tripod A = FL + MR + BL (`la`, `ra`); Tripod B = ML + FR + BR (`lb`, `rb`)."""
    t = thickness
    for sx in (1, -1):
        for pair_idx in range(3):
            if sx > 0:
                bone = f"bug_{spec.name}_la" if pair_idx in (0, 2) else f"bug_{spec.name}_lb"
            else:
                bone = f"bug_{spec.name}_ra" if pair_idx == 1 else f"bug_{spec.name}_rb"
            z0 = z_hips[pair_idx]
            zk = z_knees[pair_idx]
            zf = z_feet[pair_idx]
            x0 = sx * x_hip
            xk = sx * (x_hip + knee_out)
            xa = sx * (x_hip + foot_out)
            xf = sx * (x_hip + foot_out + 0.015)
            # Coxa -> femur -> pronounced knee knuckle -> angled tibia -> ankle -> tarsus foot pad
            p0 = (x0, y_hip, z0)
            p_f = (x0 + (xk - x0) * 0.65, y_hip + (knee_y - y_hip) * 0.80, z0 + (zk - z0) * 0.65)
            p_k = (xk, knee_y, zk)
            p_a = (xa, 0.012, zf)
            p_t = (xf, 0.004, zf + (0.012 if pair_idx == 0 else (-0.010 if pair_idx == 2 else 0.0)))
            _bug_tube(
                body,
                spec,
                [p0, p_f, p_k, p_a, p_t],
                [0.0075 * t, 0.0085 * t, 0.0095 * t, 0.0062 * t, 0.0045 * t],
                4,
                part,
                bone,
                smooth=False,
            )


def _add_bug_eyes(
    body: Body,
    spec: BugSpec,
    x_off: float,
    y_eye: float,
    z_eye: float,
    skin: Skin,
    r: float = 0.009,
) -> None:
    """Distinct forward-facing eyes (using 'trainers' + 'pet-eye', never touching face.ts slots!)."""
    for sx in (-1, 1):
        _bug_ellipsoid(
            body,
            spec,
            (sx * x_off, y_eye, z_eye),
            (r, r * 1.05, r * 0.85),
            "trainers",
            skin,
            rings_v=4,
            sides=6,
        )
        _bug_ellipsoid(
            body,
            spec,
            (sx * (x_off + 0.0015), y_eye, z_eye + r * 0.62),
            (r * 0.56, r * 0.58, r * 0.45),
            "pet-eye",
            skin,
            rings_v=4,
            sides=6,
        )


def _build_stag_beetle(body: Body, spec: BugSpec) -> Point:
    """Indigo stag beetle: domed faceted wing shell with center seam, distinct thorax shield,
    broad dark head with iconic curved antler mandibles, elbowed antennae, and 6 splayed legs."""
    bone = f"bug_{spec.name}"
    # Elytra (wing shell / abdomen) lifted high off the pavement
    _bug_ellipsoid(body, spec, (0.0, 0.072, -0.026), (0.048, 0.034, 0.066), "lead-blue", bone, rings_v=5, sides=8)
    # Dark ventral belly plate
    _bug_ellipsoid(body, spec, (0.0, 0.048, -0.012), (0.038, 0.014, 0.056), "pouch", bone, rings_v=4, sides=6)
    # Crisp wing-case seam running down the center of the shell
    _bug_tube(
        body,
        spec,
        [(0.0, 0.092, -0.086), (0.0, 0.106, -0.026), (0.0, 0.098, 0.032)],
        [(0.005, 0.004), (0.005, 0.004), (0.005, 0.004)],
        4,
        "sole",
        bone,
    )
    # Recessed waist collar between shell and pronotum
    _bug_ellipsoid(body, spec, (0.0, 0.066, 0.034), (0.036, 0.022, 0.012), "sole", bone, rings_v=4, sides=6)
    # Pronotum (thorax shield)
    _bug_ellipsoid(body, spec, (0.0, 0.068, 0.058), (0.043, 0.027, 0.028), "lead-blue", bone, rings_v=5, sides=8)
    # Broad angular head
    _bug_ellipsoid(body, spec, (0.0, 0.064, 0.096), (0.033, 0.022, 0.024), "sole", bone, rings_v=5, sides=8, rot_xyz=(8.0, 0.0, 0.0))
    _add_bug_eyes(body, spec, 0.028, 0.070, 0.102, bone, r=0.009)
    # Iconic big curved stag antler mandibles + inner teeth + elbowed antennae
    for sx in (-1, 1):
        _bug_tube(
            body,
            spec,
            [
                (sx * 0.016, 0.066, 0.112),
                (sx * 0.040, 0.078, 0.148),
                (sx * 0.038, 0.088, 0.176),
                (sx * 0.014, 0.094, 0.192),
            ],
            [0.0088, 0.0078, 0.0068, 0.0048],
            4,
            "twig",
            bone,
            row_parts={2: "brass"},
        )
        # Inner mandible prong
        _bug_tube(
            body,
            spec,
            [(sx * 0.036, 0.082, 0.158), (sx * 0.018, 0.086, 0.165)],
            [0.0052, 0.0038],
            4,
            "twig",
            bone,
        )
        # Elbowed antennae fanning outward
        _bug_tube(
            body,
            spec,
            [
                (sx * 0.024, 0.074, 0.106),
                (sx * 0.054, 0.094, 0.126),
                (sx * 0.072, 0.090, 0.148),
            ],
            [0.0052, 0.0045, 0.0042],
            4,
            "sole",
            bone,
        )
    # Six high-kneed splayed legs
    _add_bug_legs(
        body,
        spec,
        x_hip=0.036,
        y_hip=0.052,
        z_hips=(0.058, 0.022, -0.020),
        knee_out=0.040,
        knee_y=0.078,
        foot_out=0.060,
        z_knees=(0.088, 0.020, -0.054),
        z_feet=(0.104, 0.018, -0.076),
        part="sole",
        thickness=1.0,
    )
    collar_local = (0.0, 0.098, 0.052)
    _bug_ellipsoid(body, spec, collar_local, (0.010, 0.009, 0.010), "brass", bone, rings_v=4, sides=6)
    return _bug_world(spec, collar_local)


def _build_scarab_beetle(body: Body, spec: BugSpec) -> Point:
    """Forest-green horned scarab beetle: faceted emerald shell with brass dorsal crest,
    lighter leaf-green thorax shield, upturned rhinoceros horn, fanned antennae, 6 splayed legs."""
    bone = f"bug_{spec.name}"
    # Elytra (abdomen shell)
    _bug_ellipsoid(body, spec, (0.0, 0.070, -0.022), (0.050, 0.034, 0.060), "beetle-green", bone, rings_v=5, sides=8)
    _bug_ellipsoid(body, spec, (0.0, 0.046, -0.010), (0.038, 0.014, 0.052), "pouch", bone, rings_v=4, sides=6)
    # Bright brass metallic dorsal crest down the shell
    _bug_tube(
        body,
        spec,
        [(0.0, 0.090, -0.076), (0.0, 0.105, -0.020), (0.0, 0.096, 0.030)],
        [(0.007, 0.005), (0.009, 0.006), (0.007, 0.005)],
        4,
        "brass",
        bone,
    )
    # Waist notch + contrasting lighter green pronotum (thorax)
    _bug_ellipsoid(body, spec, (0.0, 0.064, 0.032), (0.036, 0.021, 0.012), "sole", bone, rings_v=4, sides=6)
    _bug_ellipsoid(body, spec, (0.0, 0.068, 0.054), (0.042, 0.027, 0.027), "twig-leaf", bone, rings_v=5, sides=8)
    # Angular dark head
    _bug_ellipsoid(body, spec, (0.0, 0.062, 0.090), (0.030, 0.021, 0.024), "sole", bone, rings_v=5, sides=8, rot_xyz=(6.0, 0.0, 0.0))
    _add_bug_eyes(body, spec, 0.026, 0.068, 0.096, bone, r=0.0088)
    # Signature upturned scarab / rhino horn!
    _bug_tube(
        body,
        spec,
        [(0.0, 0.066, 0.106), (0.0, 0.084, 0.136), (0.0, 0.118, 0.148)],
        [0.010, 0.008, 0.0045],
        4,
        "sole",
        bone,
        row_parts={1: "brass"},
    )
    # Two clubbed antennae sweeping up & out
    for sx in (-1, 1):
        _bug_tube(
            body,
            spec,
            [(sx * 0.022, 0.072, 0.098), (sx * 0.054, 0.092, 0.118), (sx * 0.070, 0.102, 0.134)],
            [0.005, 0.0045, 0.0068],
            4,
            "sole",
            bone,
        )
    # Six splayed jointed legs
    _add_bug_legs(
        body,
        spec,
        x_hip=0.036,
        y_hip=0.050,
        z_hips=(0.054, 0.018, -0.022),
        knee_out=0.040,
        knee_y=0.076,
        foot_out=0.060,
        z_knees=(0.082, 0.016, -0.052),
        z_feet=(0.098, 0.014, -0.072),
        part="sole",
        thickness=1.0,
    )
    collar_local = (0.0, 0.097, 0.048)
    _bug_ellipsoid(body, spec, collar_local, (0.010, 0.009, 0.010), "brass", bone, rings_v=4, sides=6)
    return _bug_world(spec, collar_local)


def _build_ladybird(body: Body, spec: BugSpec) -> Point:
    """Spotted red ladybird: high domed faceted red wing shell with dark center seam and 6 bold
    spots, distinct black pronotum with pale cheek markings, head with antennae, 6 splayed legs."""
    bone = f"bug_{spec.name}"
    # High domed red elytra shell lifted clearly off the pavement
    _bug_ellipsoid(body, spec, (0.0, 0.068, -0.014), (0.050, 0.038, 0.056), "lead-red", bone, rings_v=5, sides=8)
    # Dark flat belly underside
    _bug_ellipsoid(body, spec, (0.0, 0.040, -0.008), (0.040, 0.012, 0.046), "sole", bone, rings_v=4, sides=6)
    # Crisp black dorsal wing seam down the middle of the red dome
    _bug_tube(
        body,
        spec,
        [(0.0, 0.082, -0.066), (0.0, 0.106, -0.014), (0.0, 0.094, 0.038)],
        [(0.0055, 0.004), (0.0055, 0.004), (0.0055, 0.004)],
        4,
        "sole",
        bone,
    )
    # Six bold dark spots proud of the red dome so they read at 256 px
    for sx_s, sy_s, sz_s, sr in (
        (-0.026, 0.095, 0.014, 0.013),
        (0.026, 0.095, 0.014, 0.013),
        (-0.034, 0.086, -0.020, 0.014),
        (0.034, 0.086, -0.020, 0.014),
        (-0.020, 0.092, -0.048, 0.011),
        (0.020, 0.092, -0.048, 0.011),
    ):
        _bug_ellipsoid(body, spec, (sx_s, sy_s, sz_s), (sr, sr * 0.65, sr), "sole", bone, rings_v=4, sides=6)
    # Distinct black pronotum collar + pale cheek markings
    _bug_ellipsoid(body, spec, (0.0, 0.060, 0.048), (0.036, 0.023, 0.020), "sole", bone, rings_v=4, sides=8)
    for sx in (-1, 1):
        _bug_ellipsoid(body, spec, (sx * 0.026, 0.068, 0.052), (0.009, 0.008, 0.009), "trainers", bone, rings_v=3, sides=6)
    # Distinct head poking forward
    _bug_ellipsoid(body, spec, (0.0, 0.056, 0.074), (0.024, 0.018, 0.018), "sole", bone, rings_v=4, sides=8)
    _add_bug_eyes(body, spec, 0.020, 0.062, 0.080, bone, r=0.0082)
    # Expressive curved antennae
    for sx in (-1, 1):
        _bug_tube(
            body,
            spec,
            [(sx * 0.014, 0.068, 0.084), (sx * 0.034, 0.096, 0.106), (sx * 0.046, 0.102, 0.122)],
            [0.005, 0.0045, 0.0055],
            4,
            "sole",
            bone,
        )
    # Six visibly splayed legs holding the dome off the ground
    _add_bug_legs(
        body,
        spec,
        x_hip=0.036,
        y_hip=0.046,
        z_hips=(0.044, 0.008, -0.026),
        knee_out=0.038,
        knee_y=0.070,
        foot_out=0.056,
        z_knees=(0.070, 0.006, -0.054),
        z_feet=(0.086, 0.004, -0.072),
        part="sole",
        thickness=0.96,
    )
    collar_local = (0.0, 0.086, 0.046)
    _bug_ellipsoid(body, spec, collar_local, (0.0095, 0.0085, 0.0095), "brass", bone, rings_v=4, sides=6)
    return _bug_world(spec, collar_local)


def _build_ant(body: Body, spec: BugSpec) -> Point:
    """Scampering ant: unmistakable 3-part pinched silhouette (tilted pointed gaster, pinched
    petiole & narrow thorax, broad head with mandibles & tall elbowed antennae) high on 6 long legs."""
    bone = f"bug_{spec.name}"
    # 1. Tilted pointed gaster (abdomen) with dark band stripe
    _bug_ellipsoid(body, spec, (0.0, 0.084, -0.068), (0.034, 0.030, 0.048), "ant-body", bone, rings_v=5, sides=8, rot_xyz=(-16.0, 0.0, 0.0))
    _bug_ellipsoid(body, spec, (0.0, 0.085, -0.072), (0.0355, 0.0315, 0.011), "sole", bone, rings_v=4, sides=8, rot_xyz=(-16.0, 0.0, 0.0))
    # 2. Pinched petiole node + slender thorax
    _bug_ellipsoid(body, spec, (0.0, 0.066, -0.018), (0.012, 0.012, 0.014), "ant-body", bone, rings_v=4, sides=6)
    _bug_ellipsoid(body, spec, (0.0, 0.072, 0.018), (0.022, 0.022, 0.034), "ant-body", bone, rings_v=5, sides=8)
    # 3. Distinct faceted ant head with mandibles, eyes & tall elbowed antennae
    _bug_ellipsoid(body, spec, (0.0, 0.078, 0.068), (0.029, 0.025, 0.028), "ant-body", bone, rings_v=5, sides=8, rot_xyz=(14.0, 0.0, 0.0))
    _add_bug_eyes(body, spec, 0.024, 0.084, 0.076, bone, r=0.0085)
    for sx in (-1, 1):
        # Mandibles pinching forward
        _bug_tube(
            body,
            spec,
            [(sx * 0.012, 0.068, 0.090), (sx * 0.016, 0.064, 0.110), (sx * 0.005, 0.062, 0.120)],
            [0.006, 0.005, 0.0035],
            4,
            "sole",
            bone,
        )
        # Tall iconic elbowed ant antennae!
        _bug_tube(
            body,
            spec,
            [
                (sx * 0.012, 0.092, 0.082),
                (sx * 0.034, 0.128, 0.104),
                (sx * 0.056, 0.116, 0.142),
            ],
            [0.0052, 0.0046, 0.0042],
            4,
            "sole",
            bone,
        )
    # Six long, high-kneed, dramatic ant legs
    _add_bug_legs(
        body,
        spec,
        x_hip=0.020,
        y_hip=0.058,
        z_hips=(0.034, 0.016, -0.002),
        knee_out=0.048,
        knee_y=0.094,
        foot_out=0.078,
        z_knees=(0.072, 0.014, -0.052),
        z_feet=(0.094, 0.012, -0.080),
        part="sole",
        thickness=0.92,
    )
    collar_local = (0.0, 0.096, 0.018)
    _bug_ellipsoid(body, spec, collar_local, (0.0095, 0.0085, 0.0095), "brass", bone, rings_v=4, sides=6)
    return _bug_world(spec, collar_local)


def _build_snail(body: Body, spec: BugSpec) -> Point:
    """Very slow spiral-shelled snail: sculpted flat-bottomed muscular body & arched neck/head,
    prominent faceted coiled amber shell with spiral whorls, two tall expressive eye stalks, and
    lower sensory feelers."""
    body_bone = f"bug_{spec.name}"
    head_bone = f"bug_{spec.name}_head"
    # Smooth handoff from gliding foot (`bug_snail`) to peering neck/head (`bug_snail_head`)
    a = math.radians(spec.yaw_deg)
    ca, sa = math.cos(a), math.sin(a)

    def snail_skin(p: Vector) -> dict[str, float]:
        # Project world point onto snail's local +Z axis
        lz = (p.x - spec.cx) * sa + (p.z - spec.cz) * ca
        t = min(1.0, max(0.0, (lz - 0.036) / 0.040))
        if t <= 0.0:
            return {body_bone: 1.0}
        if t >= 1.0:
            return {head_bone: 1.0}
        return {body_bone: 1.0 - t, head_bone: t}

    # Sculpted lofted snail foot & arched neck resting flush at y = 0.002
    foot_sections = [
        # (z, half_w_base, half_w_top, y_base, y_top)
        (-0.098, 0.014, 0.008, 0.002, 0.014),
        (-0.062, 0.032, 0.022, 0.002, 0.028),
        (-0.016, 0.038, 0.028, 0.002, 0.036),
        (0.030, 0.034, 0.025, 0.002, 0.038),
        (0.066, 0.028, 0.022, 0.004, 0.048),
        (0.094, 0.020, 0.018, 0.014, 0.056),
    ]
    foot_rings: list[list[Point]] = []
    for z, wb, wt, yb, yt in foot_sections:
        ym = yb + (yt - yb) * 0.45
        wm = wb * 1.06
        local_ring = [
            (wb, yb, z),
            (wm, ym, z),
            (wt, yt, z),
            (0.0, yt + 0.005, z),
            (-wt, yt, z),
            (-wm, ym, z),
            (-wb, yb, z),
            (0.0, yb, z),
        ]
        foot_rings.append([_bug_world(spec, p) for p in local_ring])
    add_loft(body, foot_rings, "snail-body", snail_skin, cap_start=True, cap_end=True, smooth=False)

    # Rounded head bulb on `bug_snail_head`
    _bug_ellipsoid(body, spec, (0.0, 0.046, 0.090), (0.024, 0.022, 0.024), "snail-body", head_bone, rings_v=5, sides=8)

    # Prominent faceted coiled spiral shell perched on the back
    _bug_ellipsoid(body, spec, (0.0, 0.088, -0.018), (0.046, 0.058, 0.062), "lead-amber", body_bone, rings_v=6, sides=10, rot_xyz=(-12.0, 0.0, 0.0))
    # Shell aperture rim collar where the snail body emerges
    _bug_ellipsoid(body, spec, (0.0, 0.052, 0.028), (0.036, 0.024, 0.018), "snail-band", body_bone, rings_v=4, sides=8, rot_xyz=(25.0, 0.0, 0.0))
    # Dorsal spiral stripe wrapping over the shell crown
    _bug_tube(
        body,
        spec,
        [(0.0, 0.060, -0.078), (0.0, 0.132, -0.052), (0.0, 0.146, -0.008), (0.0, 0.118, 0.036)],
        [(0.012, 0.007), (0.014, 0.008), (0.014, 0.008), (0.011, 0.007)],
        4,
        "snail-band",
        body_bone,
    )
    # Concentric side spiral whorl bosses so the coil reads from every angle
    for sx in (-1, 1):
        _bug_ellipsoid(body, spec, (sx * 0.044, 0.088, -0.018), (0.014, 0.038, 0.040), "snail-band", body_bone, rings_v=4, sides=8)
        _bug_ellipsoid(body, spec, (sx * 0.053, 0.088, -0.016), (0.010, 0.022, 0.023), "lead-amber", body_bone, rings_v=4, sides=8)
        _bug_ellipsoid(body, spec, (sx * 0.060, 0.088, -0.015), (0.007, 0.010, 0.011), "snail-band", body_bone, rings_v=3, sides=6)

        # Tall expressive eye stalks rising high & forward!
        _bug_tube(
            body,
            spec,
            [
                (sx * 0.014, 0.056, 0.094),
                (sx * 0.024, 0.088, 0.106),
                (sx * 0.032, 0.118, 0.118),
            ],
            [0.0075, 0.0062, 0.0058],
            5,
            "snail-body",
            head_bone,
        )
        # Prominent eye bulbs at stalk tips ('trainers' sclera + 'pet-eye' pupil)
        _bug_ellipsoid(body, spec, (sx * 0.033, 0.123, 0.121), (0.0105, 0.0105, 0.0105), "trainers", head_bone, rings_v=4, sides=6)
        _bug_ellipsoid(body, spec, (sx * 0.034, 0.124, 0.129), (0.0062, 0.0062, 0.005), "pet-eye", head_bone, rings_v=4, sides=6)

        # Short lower feeler tentacles near mouth
        _bug_tube(
            body,
            spec,
            [(sx * 0.014, 0.032, 0.104), (sx * 0.026, 0.020, 0.124)],
            [0.005, 0.0038],
            4,
            "snail-body",
            head_bone,
        )

    collar_local = (0.0, 0.132, 0.018)
    _bug_ellipsoid(body, spec, collar_local, (0.010, 0.009, 0.010), "brass", body_bone, rings_v=4, sides=6)
    return _bug_world(spec, collar_local)


def build_pet_bugs_and_tangled_leads(body: Body) -> None:
    """Five sculpted pet bugs lifted on jointed legs (stag beetle, horned green scarab, spotted
    red ladybird, scampering ant, and slow spiral-shelled snail) linked to the bug-walker's hands
    by smooth colourful leads whose lower ends follow each bug's own bone."""
    hand_l = Vector((0.115, 0.945, 0.245))
    hand_r = Vector((-0.115, 0.945, 0.245))

    # Tangled lead coils looping between both hands (blended across X so both ends stay in hands!)
    coil_skin = blend((-1.0, "hand_r"), (0.0, "hand_l"), axis=0, soft=0.10)
    add_tube(
        body,
        [tuple(hand_l), (0.05, 0.895, 0.260), (0.0, 0.885, 0.268), (-0.05, 0.910, 0.265), tuple(hand_r)],
        [0.007, 0.007, 0.007, 0.007, 0.007],
        5,
        "lead-red",
        coil_skin,
    )
    add_tube(
        body,
        [
            tuple(hand_l + Vector((0.0, 0.01, -0.01))),
            (0.055, 0.865, 0.225),
            (0.0, 0.858, 0.232),
            (-0.055, 0.880, 0.238),
            tuple(hand_r + Vector((0.0, -0.01, 0.0))),
        ],
        [0.006, 0.006, 0.006, 0.006, 0.006],
        5,
        "lead-amber",
        coil_skin,
    )

    def add_lead(start: Vector, end: Vector, sag: Vector, part: str, hand_bone: str, bug_bone: str) -> None:
        """Smooth 7-point curved lead skinned from `hand_bone` at top down to `bug_bone` at bottom."""
        pts: list[Point] = []
        for i in range(7):
            t = i / 6.0
            # Natural hanging catenary sag + slight sideways tangle wave
            curve = 4.0 * t * (1.0 - t)
            wave = math.sin(math.pi * 2.0 * t) * 0.25
            p = start.lerp(end, t) + Vector((sag.x * (curve + wave * 0.4), sag.y * curve, sag.z * curve))
            pts.append(tuple(p))
        y_lo = end.y + 0.04
        y_hi = start.y - 0.06
        mid = 0.5 * (y_lo + y_hi)
        half = max(0.10, 0.5 * (y_hi - y_lo))
        lead_skin = blend((0.0, bug_bone), (mid, hand_bone), axis=1, soft=half)
        add_tube(body, pts, [0.0058, 0.0054, 0.0052, 0.0052, 0.0052, 0.0054, 0.0058], 5, part, lead_skin)

    specs = {s.name: s for s in BUG_SPECS}

    c_stag = _build_stag_beetle(body, specs["stag"])
    add_lead(hand_l, Vector(c_stag), Vector((0.05, -0.09, 0.03)), "lead-blue", "hand_l", "bug_stag")

    c_scarab = _build_scarab_beetle(body, specs["scarab"])
    add_lead(hand_r, Vector(c_scarab), Vector((-0.04, -0.08, 0.04)), "scarf", "hand_r", "bug_scarab")

    c_ladybird = _build_ladybird(body, specs["ladybird"])
    add_lead(hand_l, Vector(c_ladybird), Vector((-0.04, -0.07, 0.02)), "lead-red", "hand_l", "bug_ladybird")

    c_ant = _build_ant(body, specs["ant"])
    add_lead(hand_r, Vector(c_ant), Vector((-0.03, -0.11, 0.02)), "lead-violet", "hand_r", "bug_ant")

    c_snail = _build_snail(body, specs["snail"])
    add_lead(hand_l, Vector(c_snail), Vector((0.05, -0.05, -0.03)), "lead-amber", "hand_l", "bug_snail")


# ---------------------------------------------------------------------------
# Pet Bug Skeleton & Procedural Scurry / Creep Animation Across All Clips
# ---------------------------------------------------------------------------


def bug_bones() -> list[tuple[str, Point, Point, str | None]]:
    """Extra bones under `root` for the 5 pet bugs (22 joints total -> 40 joints with biped)."""
    out: list[tuple[str, Point, Point, str | None]] = []
    for spec in BUG_SPECS:
        head = _bug_world(spec, (0.0, spec.pivot_y, 0.0))
        tail = _bug_world(spec, (0.0, spec.pivot_y, 0.06))
        body_bone = f"bug_{spec.name}"
        out.append((body_bone, head, tail, "root"))
        if spec.has_legs:
            for suffix in ("la", "lb", "ra", "rb"):
                out.append((f"{body_bone}_{suffix}", head, tail, body_bone))
        else:
            # Snail peering head & eye stalks bone
            h_head = _bug_world(spec, (0.0, 0.042, 0.056))
            h_tail = _bug_world(spec, (0.0, 0.042, 0.106))
            out.append((f"{body_bone}_head", h_head, h_tail, body_bone))
    return out


# Waypoint loops for stop-and-dart scurrying in standing/talking/sitting clips:
# Each entry is (t_norm, dx_world, dz_world, yaw_delta_deg), looping cleanly 0.0 -> 1.0.
_BUG_DART_PATHS: dict[str, tuple[tuple[float, float, float, float], ...]] = {
    # Stag beetle: eager forward-outward lunges, pauses to flex antlers, darts back
    "stag": (
        (0.00, 0.00, 0.00, 0.0),
        (0.10, 0.00, 0.00, 0.0),
        (0.24, 0.08, 0.06, 18.0),
        (0.40, 0.08, 0.06, -16.0),
        (0.54, -0.02, 0.04, -34.0),
        (0.66, -0.02, 0.04, -22.0),
        (0.80, 0.05, -0.04, 28.0),
        (0.92, 0.00, 0.00, 4.0),
        (1.00, 0.00, 0.00, 0.0),
    ),
    # Green scarab: darts right away on a different phase, inspects ground, darts outward
    "scarab": (
        (0.00, 0.00, 0.00, 0.0),
        (0.16, 0.04, 0.06, 32.0),
        (0.32, 0.04, 0.06, 22.0),
        (0.46, -0.07, 0.01, -36.0),
        (0.60, -0.07, 0.01, -24.0),
        (0.76, -0.02, -0.05, 16.0),
        (0.88, 0.00, 0.00, 0.0),
        (1.00, 0.00, 0.00, 0.0),
    ),
    # Ladybird: bustling zigzag scurry right out front on its own bouncy rhythm
    "ladybird": (
        (0.00, 0.00, 0.00, 0.0),
        (0.06, 0.00, 0.00, 0.0),
        (0.20, -0.045, 0.05, -36.0),
        (0.30, -0.045, 0.05, -22.0),
        (0.48, 0.045, 0.06, 40.0),
        (0.60, 0.045, 0.06, 26.0),
        (0.76, 0.015, -0.035, -20.0),
        (0.90, 0.00, 0.00, 0.0),
        (1.00, 0.00, 0.00, 0.0),
    ),
    # Scampering ant: frantic multi-dart bursts & sharp turns on the fastest rhythm!
    "ant": (
        (0.00, 0.00, 0.00, 0.0),
        (0.12, -0.08, 0.07, -34.0),
        (0.18, -0.08, 0.07, -18.0),
        (0.32, 0.04, 0.09, 46.0),
        (0.40, 0.04, 0.09, 34.0),
        (0.54, -0.07, -0.05, -48.0),
        (0.62, -0.07, -0.05, -36.0),
        (0.76, 0.05, -0.02, 40.0),
        (0.88, -0.03, 0.05, -24.0),
        (1.00, 0.00, 0.00, 0.0),
    ),
}

# Per-bug phase offsets & relative leg-tick speeds so no two bugs ever tick in step
_BUG_RHYTHMS: dict[str, tuple[float, float, float]] = {
    # name: (phase_offset_rad, cycles_per_second, leg_swing_deg)
    "stag": (0.2, 2.3, 22.0),
    "scarab": (2.1, 2.6, 21.0),
    "ladybird": (4.0, 3.1, 24.0),
    "ant": (1.1, 4.4, 26.0),
}


def _eval_waypoints(
    path: Sequence[tuple[float, float, float, float]], t: float
) -> tuple[float, float, float, float]:
    """Evaluates piecewise-smoothstep `(dx, dz, yaw_deg, speed_activity)` at normalized `t in [0, 1]`."""
    t = min(1.0, max(0.0, t))
    for i in range(len(path) - 1):
        t0, x0, z0, y0 = path[i]
        t1, x1, z1, y1 = path[i + 1]
        if t <= t1 or i == len(path) - 2:
            span = max(1e-6, t1 - t0)
            s = min(1.0, max(0.0, (t - t0) / span))
            w = s * s * (3.0 - 2.0 * s)
            dw = 6.0 * s * (1.0 - s) / span
            dx = x0 + (x1 - x0) * w
            dz = z0 + (z1 - z0) * w
            yaw = y0 + (y1 - y0) * w
            dist = math.hypot(x1 - x0, z1 - z0)
            turn = abs(y1 - y0) * 0.0018
            activity = (dist + turn) * dw
            return dx, dz, yaw, activity
    return 0.0, 0.0, 0.0, 0.0


def _set_local_bug_pose(
    bone: bpy.types.PoseBone,
    spec: BugSpec,
    rx_deg: float = 0.0,
    ry_deg: float = 0.0,
    rz_deg: float = 0.0,
    move_world: Point | None = None,
) -> None:
    """Applies local-axis rotation `(rx, ry, rz)` in the bug's rest frame and optional world move."""
    rest = bone.bone.matrix_local.to_3x3()
    a = math.radians(spec.yaw_deg)
    ca, sa = math.cos(a), math.sin(a)
    lx_b = blender((ca, 0.0, -sa))
    ly_b = blender((0.0, 1.0, 0.0))
    lz_b = blender((sa, 0.0, ca))
    rot = (
        Matrix.Rotation(math.radians(rz_deg), 3, lz_b)
        @ Matrix.Rotation(math.radians(ry_deg), 3, ly_b)
        @ Matrix.Rotation(math.radians(rx_deg), 3, lx_b)
    )
    bone.rotation_quaternion = (rest.inverted() @ rot @ rest).to_quaternion()
    if move_world is not None:
        bone.location = rest.inverted() @ blender(move_world)


def _clear_bug_fcurves(action: bpy.types.Action) -> None:
    """Removes any existing keyframes on `bug_*` bones from `action` (Blender 5 slotted & legacy)."""
    if hasattr(action, "layers") and action.layers and getattr(action, "slots", None):
        slot = action.slots[0]
        for layer in action.layers:
            for strip in layer.strips:
                cb = strip.channelbag(slot)
                if cb is None:
                    continue
                for fc in list(cb.fcurves):
                    if fc.data_path.startswith('pose.bones["bug_'):
                        cb.fcurves.remove(fc)
    elif hasattr(action, "fcurves"):
        for fc in list(action.fcurves):
            if fc.data_path.startswith('pose.bones["bug_'):
                action.fcurves.remove(fc)


def animate_bugs_in_action(rig: Rig, action: bpy.types.Action) -> None:
    """Bakes lively, independent scurrying (4 legged bugs) and slow creeping (snail) into `action`."""
    start, end = int(round(action.frame_range[0])), int(round(action.frame_range[1]))
    span = max(2, end - start)
    duration_s = span / 24.0
    name = action.name

    _clear_bug_fcurves(action)

    animation = rig.object.animation_data or rig.object.animation_data_create()
    animation.action = action
    if getattr(action, "slots", None):
        animation.action_slot = action.slots[0]

    # Sample at every 2 frames (matching export_frame_step = 2) and always include `end`
    frames = list(range(start, end + 1, 2))
    if frames[-1] != end:
        frames.append(end)

    is_locomotion = name in ("walk", "run", "carry_tray")
    is_panicked = name == "panicked"
    is_short = span < 30 and not is_locomotion and not is_panicked

    # Pre-evaluate each bug's trajectory & cumulative effort so leg cycles wrap cleanly at t = 1.0
    n_samples = len(frames)
    ts = [(f - start) / span for f in frames]

    bug_trajs: dict[str, list[tuple[float, float, float, float, float]]] = {}
    for spec in BUG_SPECS:
        if not spec.has_legs:
            continue
        phase0, cps, _swing = _BUG_RHYTHMS[spec.name]
        raw: list[tuple[float, float, float, float]] = []
        if is_locomotion:
            # Continuous brisk forward scurry with lively out-of-phase weaving & darting turns
            amp_x = 0.045 if spec.name != "ant" else 0.060
            amp_z = 0.032 if spec.name != "ant" else 0.045
            yaw_a = 18.0 if spec.name != "ant" else 28.0
            for t in ts:
                u = 2.0 * math.pi * t
                dx = amp_x * math.sin(u + phase0)
                dz = amp_z * math.sin(2.0 * u + phase0 * 1.3)
                yaw = yaw_a * math.cos(u + phase0)
                raw.append((dx, dz, yaw, 1.0))
            n_cycles = max(1, round(duration_s * cps * (1.45 if name == "run" else 1.2)))
        elif is_panicked:
            # Frantic fast weaving & scurrying!
            for t in ts:
                u = 2.0 * math.pi * t
                dx = 0.075 * math.sin(u + phase0)
                dz = 0.055 * math.sin(2.0 * u + phase0 * 0.7)
                yaw = 42.0 * math.cos(u + phase0)
                raw.append((dx, dz, yaw, 1.0))
            n_cycles = max(2, round(duration_s * cps * 1.5))
        elif is_short:
            # Short once-clips: one crisp mini-dart & turn that starts/ends cleanly on rest
            scale = 0.65
            side = 1.0 if spec.name in ("stag", "ladybird") else -1.0
            for t in ts:
                env = math.sin(math.pi * t) ** 2
                u = 2.0 * math.pi * t
                dx = scale * 0.055 * side * env * math.cos(0.5 * u + phase0 * 0.25)
                dz = scale * 0.045 * env
                yaw = 24.0 * side * math.sin(u) * (0.4 + 0.6 * env)
                act = 0.15 + 0.85 * abs(math.sin(math.pi * t))
                raw.append((dx, dz, yaw, act))
            n_cycles = max(1, round(duration_s * cps))
        else:
            # Medium/long clips (`idle`, `talk`, `sit`, `listen`, `look`, etc.):
            # Multi-waypoint stop-and-dart scurrying with distinct pause/dart rhythms!
            path = _BUG_DART_PATHS[spec.name]
            for t in ts:
                dx, dz, yaw, act = _eval_waypoints(path, t)
                raw.append((dx, dz, yaw, act))
            n_cycles = max(2, round(duration_s * cps))

        # Build monotonic cumulative effort so leg stride speeds up on darts & wraps by integer 2*pi
        effort = [0.0]
        for i in range(1, n_samples):
            dt = ts[i] - ts[i - 1]
            mid_act = 0.5 * (raw[i - 1][3] + raw[i][3])
            effort.append(effort[-1] + (0.08 + mid_act) * dt)
        total_e = max(1e-6, effort[-1])

        traj: list[tuple[float, float, float, float, float]] = []
        for i, (dx, dz, yaw, act) in enumerate(raw):
            ph = phase0 + 2.0 * math.pi * n_cycles * (effort[i] / total_e)
            leg_amp = 1.0 if (is_locomotion or is_panicked) else min(1.0, act * 2.1)
            traj.append((dx, dz, yaw, ph, leg_amp))
        bug_trajs[spec.name] = traj

    prev_q: dict[str, object] = {}

    def key_bone(bone: bpy.types.PoseBone, frame: int, with_loc: bool) -> None:
        q = bone.rotation_quaternion.copy()
        if bone.name in prev_q:
            q.make_compatible(prev_q[bone.name])
            bone.rotation_quaternion = q
        prev_q[bone.name] = q.copy()
        bone.keyframe_insert("rotation_quaternion", frame=frame)
        if with_loc:
            bone.keyframe_insert("location", frame=frame)

    for idx, frame in enumerate(frames):
        t = ts[idx]
        u = 2.0 * math.pi * t
        for spec in BUG_SPECS:
            body_bone = rig.object.pose.bones[f"bug_{spec.name}"]
            if spec.has_legs:
                dx, dz, yaw_d, ph, leg_amp = bug_trajs[spec.name][idx]
                _, _, swing_max = _BUG_RHYTHMS[spec.name]
                lift_max = 17.0 if spec.name != "ant" else 20.0
                # Tiny lively vertical hop (always >= 0) and subtle scurry roll
                bob_y = leg_amp * 0.005 * abs(math.sin(ph))
                roll_d = leg_amp * 4.5 * math.sin(ph)
                pitch_d = leg_amp * 3.0 * math.cos(2.0 * ph)
                _set_local_bug_pose(
                    body_bone,
                    spec,
                    rx_deg=pitch_d,
                    ry_deg=yaw_d,
                    rz_deg=roll_d,
                    move_world=(dx, bob_y, dz),
                )
                key_bone(body_bone, frame, with_loc=True)

                # Alternating tripod gait: A = (la, ra), B = (lb, rb)
                swing_a = leg_amp * swing_max * math.sin(ph)
                lift_a = leg_amp * lift_max * max(0.0, math.cos(ph))
                swing_b = leg_amp * swing_max * math.sin(ph + math.pi)
                lift_b = leg_amp * lift_max * max(0.0, math.cos(ph + math.pi))

                for suffix, ry_l, rz_l in (
                    ("la", -swing_a, lift_a),
                    ("lb", -swing_b, lift_b),
                    ("ra", swing_a, -lift_a),
                    ("rb", swing_b, -lift_b),
                ):
                    lb = rig.object.pose.bones[f"bug_{spec.name}_{suffix}"]
                    _set_local_bug_pose(lb, spec, ry_deg=ry_l, rz_deg=rz_l)
                    key_bone(lb, frame, with_loc=False)
            else:
                # Snail: slow, serene, unhurried creeping glide + curious peering eye stalks
                creep_scale = 0.55 if is_short else (1.0 if is_locomotion else 0.85)
                dx = creep_scale * 0.022 * math.sin(u)
                dz = creep_scale * 0.036 * (0.5 - 0.5 * math.cos(u))
                yaw_d = creep_scale * 9.0 * math.sin(u)
                # Subtle peristaltic shell bob as the foot inches forward
                pitch_d = creep_scale * 2.5 * math.sin(2.0 * u)
                _set_local_bug_pose(
                    body_bone,
                    spec,
                    rx_deg=pitch_d,
                    ry_deg=yaw_d,
                    rz_deg=0.0,
                    move_world=(dx, 0.0, dz),
                )
                key_bone(body_bone, frame, with_loc=True)

                head_bone = rig.object.pose.bones[f"bug_{spec.name}_head"]
                head_yaw = 15.0 * math.sin(u + 0.8)
                head_pitch = -7.0 * math.sin(2.0 * u + 0.4)
                head_roll = 5.0 * math.cos(u + 0.3)
                _set_local_bug_pose(head_bone, spec, rx_deg=head_pitch, ry_deg=head_yaw, rz_deg=head_roll)
                key_bone(head_bone, frame, with_loc=False)

    animation.action = None
    rig.pose({})


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_stick_body(body)
    build_stick_head(body)
    build_stick_limbs_and_trainers(body)
    build_pet_bugs_and_tangled_leads(body)

    rig = Rig("bug-walker-rig", biped_bones(BIPED) + bug_bones())
    mesh_obj = body.finish("bug-walker", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=1.10, knee=1.05, waddle=2.0, head=(5.0, -4.0, 5.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    # Animate all 5 pet bugs across every clip generated for this character
    for action in bpy.data.actions:
        animate_bugs_in_action(rig, action)

    return rig, mesh_obj


def main() -> None:
    args = arguments("Build The bug-walker.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
