"""Bob Marrow (#332), laid-back reggae busker on High Street: a long striped green marrow
(big courgette) with dreadlocked vines spilling from under a slouchy knitted red-gold-green
tam hat, mellow half-lidded eyes, slender vine limbs in worn leather sandals, strumming a
battered gaffer-taped ukulele across his front, with an open velvet-lined busking case
holding scattered coins on the pavement beside him. About 1.52 m tall.

    blender -b --factory-startup --python art/blender/bob-marrow.py -- \\
        --out frontend/public/models/characters/bob-marrow.glb \\
        [--previews docs/screenshots/blender/bob-marrow]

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
    "marrow-dark": "#2F4A36",   # STYLE.md Stem: deep marrow green stripes
    "marrow-light": "#617E59",  # muted sage-marrow light stripes
    "marrow-stem": "#48543B",   # woody marrow vine arms, legs & dreads
    "vine-leaf": "#3E5E44",     # STYLE.md Leaf: vine tendril leaves & tam green band
    "tam-red": "#A8443A",       # muted STYLE.md Poster red: knitted tam band
    "tam-gold": "#C99A54",      # STYLE.md Lamp amber: knitted tam band & coin gold
    "tam-band": "#26272E",      # STYLE.md Slot: dark knitted tam cuff
    "strap": "#D9CDB4",         # STYLE.md Flyer paper: woven hemp uke strap & wristband
    "uke-wood": "#8A5A34",      # STYLE.md Guitar wood: ukulele body back & sides
    "uke-top": "#C4955A",       # warm spruce ukulele soundboard
    "uke-neck": "#5A332D",      # STYLE.md Brick shade: fretboard, bridge & sandal leather
    "uke-hole": "#26272E",      # soundhole interior
    "uke-tape": "#A9A6B2",      # STYLE.md Muted text: battered gaffer-tape patch on uke
    "strings": "#E8E4DC",       # ukulele strings & tuning pegs
    "case-outer": "#3A3C46",    # STYLE.md Slot edge: open hardshell busking case
    "case-lining": "#7D3936",   # muted crimson velvet lining inside busking case
    "coin-gold": "#E3C58A",     # STYLE.md Sign gold: coins & brass clasps
    "coin-copper": "#B6734C",   # warm copper coins
    "sandal-sole": "#2F2D35",   # STYLE.md Road: worn sandal sole
    "eyes": "#E8E4DC",          # STYLE.md UI text: mellow warm ivory eyes
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm catchlight
    "eyelids": "#2F4A36",       # heavy chill half-closed lids
    "brows": "#2A1C1A",         # STYLE.md Ink: relaxed brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: easy warm smile
}

HEIGHT = 1.52

BIPED = Biped(
    spine=(
        (0.0, 0.440, -0.005),  # hips (lower marrow)
        (0.0, 0.660, 0.000),   # spine (mid marrow)
        (0.0, 0.880, 0.004),   # chest (upper marrow)
        (0.0, 1.040, 0.008),   # neck (marrow brow/face base)
        (0.0, 1.120, 0.010),   # head (face + tam)
        (0.0, HEIGHT, -0.010), # crown (top of knitted tam)
    ),
    arm=(
        (0.165, 0.900, 0.010),  # vine shoulder emerging from marrow flank
        (0.215, 0.745, 0.075),  # relaxed elbow
        (0.165, 0.675, 0.165),  # wrist near ukulele
        (0.115, 0.680, 0.215),  # fingertip
    ),
    leg=(
        (0.075, 0.410, 0.000),  # hip inside marrow base
        (0.082, 0.220, 0.015),  # knee
        (0.084, 0.055, -0.005), # ankle
        (0.084, 0.018, 0.118),  # sandal toe
    ),
    back=(0.0, 0.860, -0.155),
    hand=(0.140, 0.678, 0.190),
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
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    bm_rings = [[bm.verts.new(blender(p)) for p in ring] for ring in rings]
    n = len(bm_rings[0])
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(bm_rings, bm_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
    if cap_start and n >= 3:
        c0 = Vector((0.0, 0.0, 0.0))
        for p in rings[0]:
            c0 += Vector(p)
        c0 /= n
        vc = bm.verts.new(blender(tuple(c0)))
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((vc, bm_rings[0][j], bm_rings[0][i])))
            except ValueError:
                pass
    if cap_end and n >= 3:
        c1 = Vector((0.0, 0.0, 0.0))
        for p in rings[-1]:
            c1 += Vector(p)
        c1 /= n
        vc = bm.verts.new(blender(tuple(c1)))
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((vc, bm_rings[-1][i], bm_rings[-1][j])))
            except ValueError:
                pass
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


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
    return add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    rings_v: int = 7,
    sides: int = 12,
    tilt_x: float = 0.0,
    tilt_y: float = 0.0,
    tilt_z: float = 0.0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    tx, ty, tz = math.radians(tilt_x), math.radians(tilt_y), math.radians(tilt_z)
    cosx, sinx = math.cos(tx), math.sin(tx)
    cosy, siny = math.cos(ty), math.sin(ty)
    cosz, sinz = math.cos(tz), math.sin(tz)

    def xform(x: float, y: float, z: float) -> Point:
        # rot Z, then X, then Y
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


def add_box(
    body: Body,
    center: Point,
    half: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    yaw: float = 0.0,
    pitch: float = 0.0,
    roll: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    hx, hy, hz = half
    ya, pi, ro = math.radians(yaw), math.radians(pitch), math.radians(roll)
    cy_, sy_ = math.cos(ya), math.sin(ya)
    cp, sp = math.cos(pi), math.sin(pi)
    cr, sr = math.cos(ro), math.sin(ro)

    def xf(x: float, y: float, z: float) -> Point:
        # roll (Z), pitch (X), yaw (Y)
        x1 = x * cr - y * sr
        y1 = x * sr + y * cr
        y2 = y1 * cp - z * sp
        z2 = y1 * sp + z * cp
        x3 = x1 * cy_ + z2 * sy_
        z3 = -x1 * sy_ + z2 * cy_
        return (cx + x3, cy + y2, cz + z3)

    pts = [
        xf(sx * hx, sy * hy, sz * hz)
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]
    faces = body.hull(pts, part, skin)
    for f in faces:
        f.smooth = smooth
    return faces


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_marrow_body(body: Body) -> None:
    """Long striped green marrow body with subtle courgette ribbing & alternating dark/light
    stripes running from lower belly up into his head crown."""
    # Profile: (y, rx, rz, z_center) — organic pear-bellied marrow with tapered upper trunk
    profile = [
        (0.352, 0.068, 0.064, -0.006),  # tapered rounded base
        (0.415, 0.132, 0.122, -0.006),  # lower marrow swell
        (0.515, 0.178, 0.160, -0.004),  # plump courgette belly
        (0.635, 0.180, 0.162, -0.002),  # widest belly
        (0.765, 0.158, 0.144, 0.002),   # gently tapered waist/trunk
        (0.895, 0.146, 0.134, 0.005),   # upper marrow shoulders
        (1.015, 0.140, 0.132, 0.009),   # cheek / jaw zone
        (1.125, 0.134, 0.128, 0.011),   # eye / face zone
        (1.225, 0.120, 0.115, 0.008),   # forehead under tam rim
        (1.285, 0.084, 0.080, 0.004),   # rounded crown inside tam
    ]
    skin = blend(
        (0.0, "hips"),
        (0.56, "spine"),
        (0.78, "chest"),
        (0.99, "neck"),
        (1.06, "head"),
        soft=0.065,
    )
    n_sides = 24  # 12 alternating stripes of 2 quads each
    bm = body.bm
    bm_rings: list[list[bmesh.types.BMVert]] = []
    for y, rx, rz, zc in profile:
        ring = []
        for s in range(n_sides):
            ang = 2.0 * math.pi * s / n_sides
            # Pronounced organic marrow rib fluting that catches the toon ramp cleanly
            face_soften = 0.45 if (1.02 <= y <= 1.19 and math.cos(ang) > 0.55) else 1.0
            rib = 1.0 + 0.032 * face_soften * math.cos(12.0 * ang)
            x = rx * rib * math.sin(ang)
            z = zc + rz * rib * math.cos(ang)
            ring.append(bm.verts.new(blender((x, y, z))))
        bm_rings.append(ring)

    dark_faces: list[bmesh.types.BMFace] = []
    light_faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(bm_rings, bm_rings[1:], strict=False):
        for i in range(n_sides):
            j = (i + 1) % n_sides
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            stripe_idx = ((i + 1) // 2) % 2
            if stripe_idx == 0:
                dark_faces.append(f)
            else:
                light_faces.append(f)

    # Cap bottom and top
    c_bot = bm.verts.new(blender((0.0, 0.338, -0.006)))
    c_top = bm.verts.new(blender((0.0, 1.305, 0.002)))
    for i in range(n_sides):
        j = (i + 1) % n_sides
        stripe_idx = ((i + 1) // 2) % 2
        f_bot = bm.faces.new((c_bot, bm_rings[0][j], bm_rings[0][i]))
        f_top = bm.faces.new((c_top, bm_rings[-1][i], bm_rings[-1][j]))
        (dark_faces if stripe_idx == 0 else light_faces).extend((f_bot, f_top))

    _assign_part_and_skin(body, dark_faces, "marrow-dark", skin, smooth=False)
    _assign_part_and_skin(body, light_faces, "marrow-light", skin, smooth=False)

    # Sculpted star-shaped woody blossom calyx at base of marrow
    add_ellipsoid(body, (0.0, 0.342, -0.006), (0.028, 0.012, 0.028), "marrow-stem", "hips", rings_v=4, sides=6, smooth=False)


def build_tam_and_dreads(body: Body) -> None:
    """Knitted red-gold-green slouchy reggae tam hat over trailing vine dreads."""
    # One continuous loft for the entire tam (cuff -> green -> gold -> red -> crown),
    # assigning material per band so there are zero gaps or normal flips.
    # (y, rx, rz, z_center, slouch_x, part_of_segment_above)
    levels = [
        (1.185, 0.146, 0.140, 0.006, 0.000),   # 0: cuff bottom
        (1.225, 0.152, 0.146, 0.002, 0.002),   # 1: cuff top
        (1.268, 0.178, 0.174, -0.012, 0.008),  # 2: green band mid
        (1.310, 0.198, 0.194, -0.028, 0.014),  # 3: green -> gold boundary
        (1.372, 0.208, 0.208, -0.048, 0.020),  # 4: gold -> red boundary
        (1.435, 0.196, 0.198, -0.064, 0.024),  # 5: upper red dome
        (1.488, 0.132, 0.136, -0.068, 0.024),  # 6: crown taper
        (1.516, 0.044, 0.046, -0.064, 0.022),  # 7: crown tip
    ]
    seg_parts = [
        "tam-band",   # 0->1
        "vine-leaf",  # 1->2
        "vine-leaf",  # 2->3
        "tam-gold",   # 3->4
        "tam-red",    # 4->5
        "tam-red",    # 5->6
        "tam-red",    # 6->7
    ]
    n_sides = 18
    bm = body.bm
    bm_rings: list[list[bmesh.types.BMVert]] = []
    for li, (y, rx, rz, zc, sx_off) in enumerate(levels):
        ring = []
        tilt_amt = 0.024 * (1.0 - li / (len(levels) - 1))
        for s in range(n_sides):
            ang = 2.0 * math.pi * s / n_sides
            y_t = y - tilt_amt * math.cos(ang + math.pi)
            ring.append(bm.verts.new(blender((sx_off + rx * math.sin(ang), y_t, zc + rz * math.cos(ang)))))
        bm_rings.append(ring)

    faces_by_part: dict[str, list[bmesh.types.BMFace]] = {}
    for seg_i, part in enumerate(seg_parts):
        r0, r1 = bm_rings[seg_i], bm_rings[seg_i + 1]
        bucket = faces_by_part.setdefault(part, [])
        for i in range(n_sides):
            j = (i + 1) % n_sides
            bucket.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))

    # Cap bottom inside head and top crown
    c_bot = bm.verts.new(blender((0.0, 1.185, 0.006)))
    c_top = bm.verts.new(blender((0.022, 1.520, -0.064)))
    for i in range(n_sides):
        j = (i + 1) % n_sides
        faces_by_part["tam-band"].append(bm.faces.new((c_bot, bm_rings[0][j], bm_rings[0][i])))
        faces_by_part["tam-red"].append(bm.faces.new((c_top, bm_rings[-1][i], bm_rings[-1][j])))

    all_tam_faces = [f for fl in faces_by_part.values() for f in fl]
    bmesh.ops.recalc_face_normals(bm, faces=all_tam_faces)
    for part, fl in faces_by_part.items():
        _assign_part_and_skin(body, fl, part, "head", smooth=True, recalc_normals=False)

    # Vine dreads spilling out from under the tam cuff around sides and back
    dread_angles_deg = [62, 82, 104, 128, 152, 174, -166, -142, -118, -96, -76, -58]
    dread_skin = blend((0.86, "chest"), (1.04, "neck"), (1.12, "head"), soft=0.055)
    for idx, deg in enumerate(dread_angles_deg):
        ang = math.radians(deg)
        sx = math.sin(ang)
        sz = math.cos(ang)
        length = 0.27 + 0.06 * ((idx % 3) / 2.0)
        wave_sign = 1.0 if idx % 2 == 0 else -1.0
        pts: list[Point] = []
        rads: list[float] = []
        for step in range(6):
            t = step / 5.0
            r_out = 0.152 + 0.034 * math.sin(t * math.pi * 0.85) + 0.012 * t
            y = 1.195 - 0.022 * (-sz) - length * t
            wiggle = 0.012 * wave_sign * math.sin(t * math.pi * 2.2)
            px = r_out * sx + (-sz) * wiggle
            pz = -0.002 + r_out * sz + sx * wiggle
            pts.append((px, y, pz))
            rads.append(0.016 * (1.0 - 0.35 * t))
        add_tube(body, pts, rads, 6, "marrow-stem", dread_skin)

        # Tiny curled vine leaf on every other dread tip
        if idx % 2 == 0:
            tip = Vector(pts[-1])
            leaf_dir = Vector((sx * 0.022, -0.026, sz * 0.022))
            p_mid = tip + leaf_dir * 0.55
            p_end = tip + leaf_dir
            add_ellipsoid(
                body,
                (p_mid.x, p_mid.y, p_mid.z),
                (0.015, 0.024, 0.008),
                "vine-leaf",
                dread_skin,
                rings_v=5,
                sides=6,
                tilt_y=deg,
                tilt_x=22.0,
            )
            if idx in (0, 2, 9, 11):
                t_pts = [
                    tuple(p_end),
                    (p_end.x + sx * 0.016, p_end.y - 0.010, p_end.z + sz * 0.016),
                    (p_end.x + sx * 0.022, p_end.y + 0.004, p_end.z + sz * 0.010),
                    (p_end.x + sx * 0.008, p_end.y + 0.010, p_end.z + sz * 0.004),
                ]
                add_tube(body, t_pts, [0.005, 0.004, 0.0035, 0.003], 5, "vine-leaf", dread_skin)


def build_face(body: Body) -> None:
    """Mellow, warm reggae busker face on the upper front of the marrow."""
    for sx in (1, -1):
        # Relaxed slightly wide-set oval eyes
        ex, ey, ez = sx * 0.048, 1.118, 0.132
        add_ellipsoid(body, (ex, ey, ez), (0.024, 0.022, 0.014), "eyes", "head", tilt_y=sx * 16.0)
        # Calm dark pupil slightly low under half-lidded gaze
        add_ellipsoid(
            body,
            (sx * 0.050, 1.114, 0.144),
            (0.010, 0.011, 0.006),
            "pupils",
            "head",
            rings_v=5,
            sides=8,
            tilt_y=sx * 16.0,
        )
        # Warm upper-left catchlight
        add_ellipsoid(
            body,
            (sx * 0.050 + 0.005, 1.119, 0.149),
            (0.004, 0.004, 0.003),
            "eye-shine",
            "head",
            rings_v=4,
            sides=6,
        )
        # Heavy chill half-closed eyelid covering upper half of eye
        add_ellipsoid(
            body,
            (sx * 0.048, 1.131, 0.136),
            (0.027, 0.014, 0.016),
            "eyelids",
            "head",
            rings_v=5,
            sides=10,
            tilt_y=sx * 16.0,
            tilt_z=-sx * 6.0,
        )
        # Gentle arched mellow brow
        brow_pts = [
            (sx * 0.022, 1.156, 0.139),
            (sx * 0.048, 1.163, 0.136),
            (sx * 0.072, 1.153, 0.126),
        ]
        add_tube(body, brow_pts, [0.005, 0.0065, 0.0045], 6, "brows", "head")

    # Small organic marrow ridge nose
    add_ellipsoid(body, (0.0, 1.078, 0.146), (0.015, 0.018, 0.016), "marrow-light", "head")

    # Wide laid-back grin
    mouth_pts = [
        (-0.046, 1.044, 0.134),
        (-0.024, 1.031, 0.142),
        (0.000, 1.028, 0.145),
        (0.024, 1.031, 0.142),
        (0.046, 1.044, 0.134),
    ]
    add_tube(body, mouth_pts, [0.0045, 0.006, 0.0065, 0.006, 0.0045], 6, "mouth", "head")


def build_arms_and_ukulele(body: Body) -> None:
    """Organic knotted vine arms with leafy shoulder calyxes and sculpted 4-finger+thumb hands,
    body-hugging hemp strap, and battered ukulele across his front."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        tip = Vector(mirror(BIPED.arm[3], sx))

        u_bone = f"upper_arm_{side}"
        f_bone = f"forearm_{side}"
        h_bone = f"hand_{side}"
        arm_skin = blend((0.0, h_bone), (wr.y, f_bone), (el.y, u_bone), (sh.y + 0.01, "chest"), axis=1, soft=0.03)

        # Sculpted 4-petal leafy marrow calyx flaring around shoulder joint
        add_ellipsoid(body, tuple(sh), (0.030, 0.032, 0.028), "vine-leaf", "chest", rings_v=4, sides=6, smooth=False)
        for la in (-0.8, 0.0, 0.8):
            lp = sh + Vector((sx * 0.014, 0.026 * math.cos(la), 0.026 * math.sin(la)))
            body.hull(
                [
                    tuple(sh + Vector((0, 0.010 * math.cos(la), 0.010 * math.sin(la)))),
                    tuple(lp + Vector((sx * 0.022, 0.014 * math.cos(la), 0.014 * math.sin(la)))),
                    tuple(lp + Vector((sx * 0.006, 0.018 * math.cos(la + 0.5), 0.018 * math.sin(la + 0.5)))),
                    tuple(lp + Vector((sx * 0.006, 0.018 * math.cos(la - 0.5), 0.018 * math.sin(la - 0.5)))),
                ],
                "vine-leaf",
                "chest",
            )

        # Organic knotted vine upper arm + elbow node + tapered forearm
        mid_u = sh.lerp(el, 0.5)
        add_tube(body, [tuple(sh), tuple(mid_u), tuple(el)], [0.026, 0.021, 0.023], 6, "marrow-stem", arm_skin, smooth=False)
        mid_f = el.lerp(wr, 0.5)
        add_tube(body, [tuple(el), tuple(mid_f), tuple(wr)], [0.022, 0.018, 0.016], 6, "marrow-stem", arm_skin, smooth=False)

        # Woven Rasta wristband on left wrist & hemp band on right wrist
        w_dir = (wr - el).normalized()
        add_tube(
            body,
            [tuple(wr - w_dir * 0.026), tuple(wr - w_dir * 0.004)],
            [0.022, 0.021],
            7,
            "tam-red" if side == "l" else "tam-gold",
            f_bone,
            smooth=False,
        )

        # Sculpted faceted vine palm, opposable thumb, and 3 curved fingers!
        palm = wr.lerp(tip, 0.45)
        hand_dir = (tip - wr).normalized()
        add_tube(body, [tuple(wr), tuple(palm)], [(0.018, 0.015), (0.025, 0.019)], 6, "marrow-stem", h_bone, smooth=False)
        # Opposable thumb rising inward/upward toward ukulele neck/body
        t0 = palm + Vector((-sx * 0.014, 0.012, 0.006))
        t1 = palm + Vector((-sx * 0.026, 0.032, 0.020))
        add_tube(body, [tuple(t0), tuple(t1)], [0.009, 0.006], 5, "marrow-stem", h_bone, smooth=False)
        # Three distinct articulated fingers curling softly forward
        for f_off, f_len in ((-0.015, 0.92), (0.0, 1.05), (0.015, 0.90)):
            f0 = palm + Vector((0.0, f_off, 0.008))
            f1 = palm + hand_dir * (0.028 * f_len) + Vector((-sx * 0.006, f_off * 0.85, 0.012))
            f2 = tip + Vector((-sx * 0.014, f_off * 0.70, 0.014))
            add_tube(body, [tuple(f0), tuple(f1), tuple(f2)], [0.008, 0.0065, 0.0045], 5, "marrow-stem", h_bone, smooth=False)

    # Woven hemp ukulele strap hugging Bob's marrow contours cleanly (zero floating gap)
    strap_pts = [
        (-0.130, 0.924, 0.064),
        (-0.084, 0.862, 0.120),
        (-0.020, 0.778, 0.146),
        (0.056, 0.712, 0.146),
        (0.114, 0.688, 0.116),
        (0.154, 0.702, 0.042),
        (0.152, 0.742, -0.056),
        (0.100, 0.798, -0.118),
        (0.006, 0.860, -0.138),
        (-0.094, 0.916, -0.102),
        (-0.140, 0.934, -0.018),
        (-0.130, 0.924, 0.064),
    ]
    add_tube(body, strap_pts, [(0.012, 0.005)] * len(strap_pts), 5, "strap", "chest", smooth=False)

    # Battered ukulele held diagonally across his belly (neck pointing up-left +X/+Y, body on right -X)
    uke_origin = Vector((-0.048, 0.668, 0.198))
    u_axis = Vector((0.91, 0.40, -0.10)).normalized()
    w_axis = Vector((-0.08, 0.14, 0.987)).normalized()
    v_axis = w_axis.cross(u_axis).normalized()
    w_axis = u_axis.cross(v_axis).normalized()

    def uke_pt(u: float, v: float, w: float) -> Point:
        p = uke_origin + u_axis * u + v_axis * v + w_axis * w
        return (p.x, p.y, p.z)

    # Figure-8 ukulele silhouette along u from -0.145 (tail) to +0.115 (neck join)
    uke_outline = [
        (-0.145, 0.025),
        (-0.130, 0.068),
        (-0.095, 0.095),
        (-0.045, 0.092),
        (-0.005, 0.064),
        (0.035, 0.076),
        (0.078, 0.070),
        (0.108, 0.042),
        (0.118, 0.018),
    ]
    perimeter: list[tuple[float, float]] = list(uke_outline) + [
        (u, -v) for u, v in reversed(uke_outline)
    ]
    uke_skin = "chest"
    ring_back = [uke_pt(u, v, -0.028) for u, v in perimeter]
    ring_mid = [uke_pt(u, v, 0.016) for u, v in perimeter]
    ring_front = [uke_pt(u * 0.96, v * 0.96, 0.024) for u, v in perimeter]
    add_loft(body, [ring_back, ring_mid], "uke-wood", uke_skin, cap_start=True, cap_end=False, smooth=False)
    add_loft(body, [ring_mid, ring_front], "uke-top", uke_skin, cap_start=False, cap_end=True, smooth=False)

    # Soundhole with warm rosette border ring
    ros_0 = [uke_pt(0.028 + 0.037 * math.cos(2 * math.pi * i / 12), 0.037 * math.sin(2 * math.pi * i / 12), 0.023) for i in range(12)]
    ros_1 = [uke_pt(0.028 + 0.037 * math.cos(2 * math.pi * i / 12), 0.037 * math.sin(2 * math.pi * i / 12), 0.026) for i in range(12)]
    add_loft(body, [ros_0, ros_1], "tam-gold", uke_skin, cap_start=False, cap_end=True, smooth=False)
    hole_ring0 = [
        uke_pt(0.028 + 0.028 * math.cos(2 * math.pi * i / 12), 0.028 * math.sin(2 * math.pi * i / 12), 0.025)
        for i in range(12)
    ]
    hole_ring1 = [
        uke_pt(0.028 + 0.028 * math.cos(2 * math.pi * i / 12), 0.028 * math.sin(2 * math.pi * i / 12), 0.029)
        for i in range(12)
    ]
    add_loft(body, [hole_ring0, hole_ring1], "uke-hole", uke_skin, cap_start=False, cap_end=True, smooth=False)

    # Bridge on lower bout
    bridge_pts = [
        uke_pt(u, v, w)
        for u in (-0.068, -0.048)
        for v in (-0.036, 0.036)
        for w in (0.022, 0.033)
    ]
    body.hull(bridge_pts, "uke-neck", uke_skin)

    # Battered grey gaffer-tape patch across lower-right bout
    tape_pts = [
        uke_pt(u, v, w)
        for u, v in ((-0.125, -0.055), (-0.088, -0.085), (-0.055, -0.045), (-0.092, -0.015))
        for w in (0.022, 0.029)
    ]
    body.hull(tape_pts, "uke-tape", uke_skin)

    # Neck & fretboard extending from u=0.110 to u=0.315
    neck_back = [
        uke_pt(0.105, -0.019, -0.008),
        uke_pt(0.105, 0.019, -0.008),
        uke_pt(0.105, 0.018, 0.026),
        uke_pt(0.105, -0.018, 0.026),
    ]
    neck_tip = [
        uke_pt(0.315, -0.015, -0.004),
        uke_pt(0.315, 0.015, -0.004),
        uke_pt(0.315, 0.014, 0.026),
        uke_pt(0.315, -0.014, 0.026),
    ]
    add_loft(body, [neck_back, neck_tip], "uke-neck", uke_skin, cap_start=True, cap_end=True, smooth=False)

    # Headstock with 4 ivory tuning pegs
    head_base = [
        uke_pt(0.315, -0.022, -0.005),
        uke_pt(0.315, 0.022, -0.005),
        uke_pt(0.315, 0.022, 0.022),
        uke_pt(0.315, -0.022, 0.022),
    ]
    head_end = [
        uke_pt(0.382, -0.026, -0.012),
        uke_pt(0.382, 0.026, -0.012),
        uke_pt(0.382, 0.026, 0.014),
        uke_pt(0.382, -0.026, 0.014),
    ]
    add_loft(body, [head_base, head_end], "uke-wood", uke_skin, cap_start=True, cap_end=True, smooth=False)
    for pu in (0.338, 0.366):
        for pv_s in (-1, 1):
            p0 = uke_pt(pu, pv_s * 0.022, 0.005)
            p1 = uke_pt(pu, pv_s * 0.038, 0.005)
            add_tube(body, [p0, p1], [0.005, 0.007], 5, "strings", uke_skin, smooth=False)

    # 4 ukulele strings from bridge to nut
    for sv in (-0.012, -0.004, 0.004, 0.012):
        add_tube(
            body,
            [uke_pt(-0.056, sv * 1.4, 0.032), uke_pt(0.312, sv, 0.029)],
            [0.0022, 0.0022],
            4,
            "strings",
            uke_skin,
            smooth=False,
        )


def build_legs_and_sandals(body: Body) -> None:
    """Organic knotted woody vine legs with sculpted bare toes in worn leather sandals on y=0."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ankle = Vector(mirror(BIPED.leg[2], sx))

        th_bone = f"thigh_{side}"
        sh_bone = f"shin_{side}"
        ft_bone = f"foot_{side}"
        leg_skin = blend((0.0, ft_bone), (ankle.y + 0.015, sh_bone), (knee.y, th_bone), (hip.y + 0.015, "hips"), axis=1, soft=0.03)

        # Tapered woody vine thigh -> knee bulge -> tapered calf/ankle
        add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ankle, 0.45)), tuple(ankle)],
            [0.038, 0.030, 0.031, 0.027, 0.021],
            7,
            "marrow-stem",
            leg_skin,
            smooth=False,
        )

        ax = ankle.x
        # Sculpted bare vine foot (heel -> arch -> forefoot) resting on sandal footbed
        body.hull(
            [
                (ax - 0.026, 0.019, -0.026), (ax + 0.026, 0.019, -0.026),
                (ax - 0.034, 0.019, 0.072), (ax + 0.034, 0.019, 0.072),
                (ax - 0.022, 0.056, -0.020), (ax + 0.022, 0.056, -0.020),
                (ax - 0.028, 0.044, 0.068), (ax + 0.028, 0.044, 0.068),
            ],
            "marrow-stem",
            ft_bone,
        )
        # 4 sculpted bare vine toes peeking cleanly out the front of the sandal!
        toe_specs = [
            (-sx * 0.020, 0.012, 0.114),  # big toe (medial side)
            (-sx * 0.004, 0.009, 0.110),
            (sx * 0.010, 0.0085, 0.104),
            (sx * 0.023, 0.0075, 0.095),
        ]
        for tx_off, tr, tz_tip in toe_specs:
            add_tube(
                body,
                [(ax + tx_off, 0.028, 0.068), (ax + tx_off, 0.025, tz_tip)],
                [tr, tr * 0.82],
                5,
                "marrow-stem",
                ft_bone,
                smooth=False,
            )

        # Contoured sandal sole flush on y = 0.0 (narrower heel, wider forefoot)
        sole_pts_xy = [
            (-0.030, -0.038), (0.030, -0.038),
            (0.036, 0.010), (0.044, 0.076),
            (0.032, 0.122), (0.000, 0.132),
            (-0.032, 0.122), (-0.044, 0.076),
            (-0.036, 0.010),
        ]
        sole_ring0 = [(ax + dx, 0.000, dz) for dx, dz in sole_pts_xy]
        sole_ring1 = [(ax + dx, 0.018, dz) for dx, dz in sole_pts_xy]
        add_loft(body, [sole_ring0, sole_ring1], "sandal-sole", ft_bone, cap_start=True, cap_end=True, smooth=False)

        # Crossed leather sandal straps + small brass buckle on outer side
        add_tube(
            body,
            [(ax - 0.040, 0.018, 0.066), (ax, 0.052, 0.080), (ax + 0.040, 0.018, 0.066)],
            [0.009, 0.010, 0.009],
            5,
            "uke-neck",
            ft_bone,
            smooth=False,
        )
        add_tube(
            body,
            [(ax - 0.035, 0.020, 0.020), (ax, 0.058, 0.034), (ax + 0.035, 0.020, 0.020)],
            [0.009, 0.010, 0.009],
            5,
            "uke-neck",
            ft_bone,
            smooth=False,
        )
        add_ellipsoid(body, (ax + sx * 0.036, 0.038, 0.028), (0.006, 0.009, 0.009), "coin-gold", ft_bone, rings_v=4, sides=5, smooth=False)


def build_busking_case(body: Body) -> None:
    """Open velvet-lined ukulele/guitar busking case resting cleanly to Bob's right (clear of
    his walk stride and sit pose), holding scattered gold and copper coins."""
    cx, cz = -0.415, 0.145
    yaw = math.radians(26.0)
    cy_, sy_ = math.cos(yaw), math.sin(yaw)

    def case_pt(lx: float, ly: float, lz: float) -> Point:
        # lx: along length of case, lz: across width, ly: up
        wx = cx + lx * cy_ + lz * sy_
        wz = cz - lx * sy_ + lz * cy_
        return (wx, ly, wz)

    # Bottom tray shell (length 0.44m, width 0.24m, height 0.075m)
    tray_outline = [
        (-0.22, -0.055),
        (-0.18, -0.105),
        (-0.07, -0.120),
        (0.08, -0.105),
        (0.21, -0.065),
        (0.22, 0.065),
        (0.08, 0.105),
        (-0.07, 0.120),
        (-0.18, 0.105),
        (-0.22, 0.055),
    ]
    r_bot = [case_pt(x, 0.000, z) for x, z in tray_outline]
    r_top = [case_pt(x, 0.072, z) for x, z in tray_outline]
    add_loft(body, [r_bot, r_top], "case-outer", "root", cap_start=True, cap_end=False, smooth=False)

    # Crimson velvet lining bed inside top rim
    r_rim_in = [case_pt(x * 0.86, 0.072, z * 0.84) for x, z in tray_outline]
    r_bed = [case_pt(x * 0.82, 0.056, z * 0.80) for x, z in tray_outline]
    add_loft(body, [r_top, r_rim_in, r_bed], "case-lining", "root", cap_start=False, cap_end=True, smooth=False)

    # Propped-open hinged lid rising up at back edge (z = -0.112), tilted back ~102 deg
    # Positive thickness points forward (+Z) toward the viewer; negative points behind (-Z).
    lid_angle = math.radians(102.0)
    hinge_z = -0.112
    hinge_y = 0.072

    def lid_pt(lx: float, dz_from_hinge: float, front_offset: float) -> Point:
        dy = math.sin(lid_angle) * dz_from_hinge - math.cos(lid_angle) * front_offset
        dz = math.cos(lid_angle) * dz_from_hinge + math.sin(lid_angle) * front_offset
        return case_pt(lx, hinge_y + dy, hinge_z + dz)

    lid_outline = [
        (-0.21, 0.00),
        (-0.17, 0.21),
        (-0.06, 0.23),
        (0.08, 0.21),
        (0.20, 0.16),
        (0.21, 0.00),
    ]
    l_back = [lid_pt(x, d, -0.028) for x, d in lid_outline]
    l_front = [lid_pt(x, d, 0.004) for x, d in lid_outline]
    add_loft(body, [l_back, l_front], "case-outer", "root", cap_start=True, cap_end=True, smooth=False)
    l_velvet_back = [lid_pt(x * 0.88, 0.015 + d * 0.86, 0.003) for x, d in lid_outline]
    l_velvet = [lid_pt(x * 0.88, 0.015 + d * 0.86, 0.010) for x, d in lid_outline]
    add_loft(body, [l_velvet_back, l_velvet], "case-lining", "root", cap_start=True, cap_end=True, smooth=False)

    # Brass clasps on front edge of bottom tray
    for lx in (-0.11, 0.11):
        clasp_pts = [
            case_pt(lx + dx, 0.048 + dy, 0.106 + dz)
            for dx in (-0.014, 0.014)
            for dy in (-0.014, 0.014)
            for dz in (-0.008, 0.010)
        ]
        body.hull(clasp_pts, "coin-gold", "root")

    # Scattered coins gleaming clearly on the crimson velvet bed
    coins = [
        (-0.11, -0.01, 0.020, "coin-gold"),
        (-0.05, 0.04, 0.018, "coin-copper"),
        (0.01, -0.03, 0.021, "coin-gold"),
        (0.07, 0.03, 0.019, "coin-gold"),
        (0.13, -0.01, 0.017, "coin-copper"),
        (-0.01, 0.02, 0.019, "coin-copper"),
        (0.04, 0.05, 0.018, "coin-gold"),
    ]
    for lx, lz, rad, mat in coins:
        c0 = [case_pt(lx + rad * math.cos(2 * math.pi * i / 8), 0.056, lz + rad * math.sin(2 * math.pi * i / 8)) for i in range(8)]
        c1 = [case_pt(lx + rad * math.cos(2 * math.pi * i / 8), 0.068, lz + rad * math.sin(2 * math.pi * i / 8)) for i in range(8)]
        add_loft(body, [c0, c1], mat, "root", cap_start=True, cap_end=True, smooth=False)


def build_character() -> tuple[object, object]:
    materials = {name: material(name, hex_colour) for name, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_marrow_body(body)
    build_tam_and_dreads(body)
    build_face(body)
    build_arms_and_ukulele(body)
    build_legs_and_sandals(body)
    build_busking_case(body)

    rig = armature("bob-marrow-rig", BIPED)
    mesh_obj = body.finish("bob-marrow", rig.object)
    anchors(rig, BIPED)

    style = Style(stride=0.80, knee=0.85, waddle=4.5, head=(2.0, -4.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    return rig, mesh_obj


def main() -> None:
    args = arguments("Build Bob Marrow.")
    empty_scene()
    rig, _mesh = build_character()
    export_glb(args.out)
    if args.previews:
        from lib.preview import previews

        previews(rig, args.previews, HEIGHT, room="high-street", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    main()
