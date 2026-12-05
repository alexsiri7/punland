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
# The Pack of 5 Pet Bugs & Tangled Leads (grounded cleanly on y = 0, 'root')
# ---------------------------------------------------------------------------


def _add_bug_legs(body: Body, cx: float, cz: float, span_x: float, span_z: float, y_body: float, part: str) -> None:
    for sx in (-1, 1):
        for dz in (-span_z, 0.0, span_z):
            add_tube(
                body,
                [(cx + sx * span_x * 0.45, y_body, cz + dz), (cx + sx * span_x, y_body * 0.75, cz + dz * 1.1), (cx + sx * span_x * 1.15, 0.004, cz + dz * 1.15)],
                [0.0045, 0.004, 0.003],
                4,
                part,
                "root",
            )


def build_pet_bugs_and_tangled_leads(body: Body) -> None:
    """Five adorable pet bugs on the pavement (two beetles, a ladybird, an ant, and a very
    slow snail lagging behind) linked to the bug-walker's hands by a chaotic web of tangled
    colourful leads!"""
    hand_l = Vector((0.115, 0.945, 0.245))
    hand_r = Vector((-0.115, 0.945, 0.245))

    # Tangled lead coils wrapped chaotically around both wrists & looping between hands!
    add_tube(
        body,
        [tuple(hand_l), (0.04, 0.89, 0.26), (-0.03, 0.92, 0.27), tuple(hand_r)],
        [0.007, 0.007, 0.007, 0.007],
        5,
        "lead-red",
        "chest",
    )
    add_tube(
        body,
        [tuple(hand_l + Vector((0.0, 0.01, -0.01))), (0.05, 0.86, 0.22), (-0.04, 0.88, 0.24), tuple(hand_r + Vector((0.0, -0.01, 0.0)))],
        [0.006, 0.006, 0.006, 0.006],
        5,
        "lead-amber",
        "chest",
    )

    # Helper: sagged/tangled lead from a hand down to a bug collar point (blended smoothly so
    # top moves with hand and bottom stays anchored on the bug!)
    def add_lead(start: Vector, end: Vector, mid_bump: Vector, part: str, hand_bone: str) -> None:
        p1 = start.lerp(end, 0.32) + mid_bump
        p2 = start.lerp(end, 0.68) - mid_bump * 0.45 + Vector((0.0, -0.04, 0.0))
        lead_skin = blend((0.25, "root"), (0.78, hand_bone), axis=1, soft=0.18)
        add_tube(body, [tuple(start), tuple(p1), tuple(p2), tuple(end)], [0.0055, 0.005, 0.005, 0.0055], 5, part, lead_skin)
        # Tiny brass leash clip at the bug's collar
        add_ellipsoid(body, tuple(end + Vector((0.0, 0.006, 0.0))), (0.008, 0.008, 0.008), "brass", "root", rings_v=4, sides=6)

    # 1. STAG BEETLE #1 (eagerly pulling forward-left: x=0.29, z=0.42)
    b1x, b1z = 0.29, 0.42
    add_ellipsoid(body, (b1x, 0.046, b1z), (0.052, 0.036, 0.068), "lead-blue", "root", rings_v=6, sides=10, rot_xyz=(0.0, 18.0, 0.0))
    add_ellipsoid(body, (b1x + 0.018, 0.040, b1z + 0.068), (0.032, 0.026, 0.032), "sole", "root", rings_v=5, sides=8)
    for hs in (-1, 1):
        # Little curved stag mandibles!
        add_tube(
            body,
            [(b1x + 0.018 + hs * 0.014, 0.042, b1z + 0.092), (b1x + 0.024 + hs * 0.026, 0.048, b1z + 0.120), (b1x + 0.026 + hs * 0.012, 0.050, b1z + 0.138)],
            [0.006, 0.005, 0.003],
            4,
            "sole",
            "root",
        )
        add_ellipsoid(body, (b1x + 0.018 + hs * 0.022, 0.048, b1z + 0.086), (0.006, 0.006, 0.006), "pet-eye", "root", rings_v=4, sides=6)
    _add_bug_legs(body, b1x, b1z, 0.065, 0.035, 0.026, "sole")
    add_lead(hand_l, Vector((b1x + 0.012, 0.068, b1z + 0.042)), Vector((0.06, -0.05, 0.04)), "lead-blue", "hand_l")

    # 2. FOREST-GREEN SCARAB BEETLE #2 (pulling forward-right: x=-0.24, z=0.45)
    b2x, b2z = -0.24, 0.45
    add_ellipsoid(body, (b2x, 0.044, b2z), (0.050, 0.034, 0.064), "beetle-green", "root", rings_v=6, sides=10, rot_xyz=(0.0, -22.0, 0.0))
    add_ellipsoid(body, (b2x, 0.076, b2z), (0.012, 0.006, 0.056), "brass", "root", rings_v=4, sides=6, rot_xyz=(0.0, -22.0, 0.0))
    add_ellipsoid(body, (b2x - 0.022, 0.038, b2z + 0.062), (0.028, 0.024, 0.028), "sole", "root", rings_v=5, sides=8)
    for hs in (-1, 1):
        add_ellipsoid(body, (b2x - 0.022 + hs * 0.018, 0.044, b2z + 0.080), (0.0055, 0.0055, 0.0055), "pet-eye", "root", rings_v=4, sides=6)
    _add_bug_legs(body, b2x, b2z, 0.062, 0.032, 0.024, "sole")
    add_lead(hand_r, Vector((b2x - 0.012, 0.064, b2z + 0.038)), Vector((-0.04, -0.04, 0.05)), "scarf", "hand_r")

    # 3. SPOTTED RED LADYBIRD (bustling right in front: x=0.03, z=0.38)
    lx, lz = 0.03, 0.38
    add_ellipsoid(body, (lx, 0.040, lz), (0.048, 0.036, 0.052), "lead-red", "root", rings_v=6, sides=10)
    add_ellipsoid(body, (lx, 0.032, lz + 0.048), (0.024, 0.022, 0.024), "sole", "root", rings_v=5, sides=8)
    # Crisp black ladybird spots on domed red shell!
    for sx_s, sz_s in ((-0.024, 0.012), (0.024, 0.012), (-0.020, -0.020), (0.020, -0.020)):
        add_ellipsoid(body, (lx + sx_s, 0.066, lz + sz_s), (0.011, 0.007, 0.011), "sole", "root", rings_v=4, sides=6)
    _add_bug_legs(body, lx, lz, 0.054, 0.024, 0.020, "sole")
    add_lead(hand_l, Vector((lx, 0.062, lz + 0.032)), Vector((-0.05, -0.03, 0.02)), "lead-red", "hand_l")

    # 4. BUSY SCAMPERING ANT (darting right: x=-0.38, z=0.22)
    ax, az = -0.38, 0.22
    # Classic 3-segment ant body (abdomen, thorax, head)
    add_ellipsoid(body, (ax + 0.045, 0.038, az - 0.025), (0.032, 0.028, 0.040), "ant-body", "root", rings_v=5, sides=8, rot_xyz=(0.0, -55.0, 0.0))
    add_ellipsoid(body, (ax, 0.034, az), (0.020, 0.020, 0.028), "ant-body", "root", rings_v=5, sides=8, rot_xyz=(0.0, -55.0, 0.0))
    add_ellipsoid(body, (ax - 0.038, 0.040, az + 0.024), (0.024, 0.022, 0.024), "ant-body", "root", rings_v=5, sides=8)
    for hs in (-1, 1):
        add_tube(body, [(ax - 0.046, 0.052, az + 0.028 + hs * 0.008), (ax - 0.072, 0.074, az + 0.042 + hs * 0.018)], [0.003, 0.002], 4, "sole", "root")
    _add_bug_legs(body, ax, az, 0.048, 0.024, 0.022, "sole")
    add_lead(hand_r, Vector((ax - 0.012, 0.052, az + 0.008)), Vector((0.04, -0.08, 0.03)), "lead-violet", "hand_r")

    # 5. VERY SLOW SNAIL (lagging WAY behind the bug-walker: x=0.28, z=-0.34, stretched taut lead!)
    snx, snz = 0.28, -0.34
    # Soft creamy-olive snail body resting flush on y = 0.0
    add_ellipsoid(body, (snx, 0.020, snz), (0.032, 0.020, 0.072), "snail-body", "root", rings_v=5, sides=8, rot_xyz=(0.0, -14.0, 0.0))
    # Big amber spiral snail shell perched on its back!
    add_ellipsoid(body, (snx + 0.004, 0.068, snz - 0.015), (0.042, 0.048, 0.050), "lead-amber", "root", rings_v=6, sides=10, rot_xyz=(0.0, -14.0, 0.0))
    for hs in (-1, 1):
        add_ellipsoid(body, (snx + 0.004 + hs * 0.038, 0.068, snz - 0.015), (0.010, 0.026, 0.028), "snail-band", "root", rings_v=5, sides=8)
        # Upright adorable snail eye stalks with tiny 'pet-eye' tips!
        add_tube(
            body,
            [(snx - 0.008 + hs * 0.012, 0.032, snz + 0.052), (snx - 0.012 + hs * 0.022, 0.078, snz + 0.074)],
            [0.0045, 0.004],
            5,
            "snail-body",
            "root",
        )
        add_ellipsoid(body, (snx - 0.012 + hs * 0.022, 0.082, snz + 0.076), (0.0065, 0.0065, 0.0065), "pet-eye", "root", rings_v=4, sides=6)
    # Long stretched amber lead going all the way back from left hand around his side to the slow snail!
    add_lead(hand_l, Vector((snx - 0.004, 0.088, snz + 0.018)), Vector((0.08, 0.02, -0.02)), "lead-amber", "hand_l")


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_stick_body(body)
    build_stick_head(body)
    build_stick_limbs_and_trainers(body)
    build_pet_bugs_and_tangled_leads(body)

    rig = armature("bug-walker-rig", BIPED)
    mesh_obj = body.finish("bug-walker", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=1.10, knee=1.05, waddle=2.0, head=(5.0, -4.0, 5.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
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
