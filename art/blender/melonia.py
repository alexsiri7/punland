"""Melonia, a rich, glamorous, make-up-covered melon at The Three Crows (cameo from Alex's Starchy
& Husk stories): a plump ribbed green-gold honeydew melon with dramatic heavy make-up (violet
eyeshadow lids, sweeping lashes, arched brows, rosy rouge cheeks, plush crimson lipstick), a
generous strand of luminous pearls and pearl drop earrings, a grand tilted plum-velvet feathered
picture hat with sweeping ivory-and-crimson plumes, a deep plum-violet draped evening gown with
long ivory opera gloves and vintage kitten heels, and a jewelled gold-clasped handbag on her left
forearm with her adorable small green pet caterpillar peeking curiously out the top.
About 1.48 m to the crest of her hat plumes.

    blender -b --factory-startup --python art/blender/melonia.py -- \\
        --out frontend/public/models/characters/melonia.glb \\
        [--previews docs/screenshots/blender/melonia]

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

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts:
# warm sun-ripened green-gold honeydew rind, opulent poster-violet/plum evening gown & feathered
# hat, luminous ivory pearls & opera gloves, ruby/emerald/gold jewelled handbag, and a fresh
# pea-green pet caterpillar (using its own `caterpillar-eye` material so `three3d/face.ts` only
# morphs Melonia's own `eyes` & `pupils`!).
COLOURS = {
    "melon": "#A6B86A",          # warm sun-ripened green-gold honeydew melon rind
    "melon-rib": "#849852",      # subtle botanical melon flute ribbing
    "melon-gold": "#C5B46C",     # warm sun-kissed golden melon sheen
    "vine": "#3E5E44",           # STYLE.md Leaf: slender vine-green upper arms & ankles
    "gown": "#5C4968",           # rich dusk plum-violet velvet evening gown
    "gown-trim": "#8A7FA8",      # STYLE.md Poster violet: satin bodice trim, stole & hat ribbon
    "hat": "#4A3A54",            # deep plum-velvet grand picture hat
    "plume-ivory": "#E8E4DC",    # STYLE.md UI text: sweeping ivory ostrich hat plume
    "plume-red": "#C8483B",      # STYLE.md Poster red: dramatic crimson accent hat plume
    "pearls": "#F4EFE6",         # luminous warm ivory pearl necklace & drop earrings
    "gloves": "#E8E4DC",         # STYLE.md UI text: long ivory satin opera gloves
    "glove-trim": "#D9CDB4",     # STYLE.md Flyer paper: subtle satin glove cuff
    "gold": "#E3C58A",           # STYLE.md Sign gold: handbag clasp, frame, hat brooch, heel buckle
    "amber": "#C99A54",          # STYLE.md Lamp amber: handbag chain & warm brass accents
    "bag": "#2E3A52",            # STYLE.md Dusk blue: midnight-sapphire jewelled velvet handbag
    "bag-inner": "#1C1D22",      # STYLE.md UI ground: shadowed handbag opening interior
    "gem-ruby": "#C8483B",       # STYLE.md Poster red: ruby handbag jewels
    "gem-emerald": "#5FA39A",    # STYLE.md Spray teal: emerald-teal handbag jewels
    "gem-violet": "#8A7FA8",     # STYLE.md Poster violet: amethyst handbag jewels
    "rouge": "#C67474",          # glamorous muted coral-rose cheek rouge blush
    "eyes": "#F4EFE6",           # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",         # dark ink pupils
    "eye-shine": "#FFE3A0",      # STYLE.md Bulb: warm upper-left eye catchlight
    "eyelids": "#8A7FA8",        # STYLE.md Poster violet: bold glamorous plum-violet eyeshadow lids!
    "lashes": "#1C1D22",         # dramatic sweeping mascara eyelashes & beauty mark
    "brows": "#2A1C1A",          # STYLE.md Ink: high arched pencilled socialite brows
    "mouth": "#C8483B",          # STYLE.md Poster red: plush crimson lipstick lips!
    "heels": "#4A3A54",          # deep plum vintage kitten-heel pumps
    "sole": "#1C1D22",           # STYLE.md UI ground: dark pump sole
    "caterpillar": "#6FA354",    # bright fresh pea-green pet caterpillar body
    "caterpillar-hi": "#96C274", # plump pale-green caterpillar back segments
    "caterpillar-dark": "#2F4A36", # STYLE.md Stem: tiny caterpillar antennae & smile
    "caterpillar-eye": "#16161A",  # separate material from `eyes`/`pupils` for face.ts safety!
}

#: Metres, to the peak of her sweeping hat plumes; registry `height` for character/melonia.
HEIGHT = 1.48

# Grand, poised socialite silhouette: round green-gold melon body/head draped in a sleek plum
# evening gown with flared lower skirt, slender vine legs in kitten heels on y = 0, graceful opera-
# gloved arms (her left forearm bent gracefully to carry her jewelled caterpillar handbag!).
BIPED = Biped(
    spine=(
        (0.0, 0.480, 0.000),   # hips (inside draped evening skirt)
        (0.0, 0.655, 0.004),   # spine (gown empire waist / lower melon)
        (0.0, 0.840, 0.008),   # chest (plump green-gold melon middle)
        (0.0, 1.015, 0.010),   # neck (upper melon / pearl necklace plane)
        (0.0, 1.095, 0.012),   # head (face & grand feathered hat)
        (0.0, HEIGHT, 0.004),  # crown (top of sweeping hat plumes)
    ),
    arm=(
        (0.228, 0.900, 0.006), # graceful shoulder emerging from velvet wrap
        (0.296, 0.755, 0.024), # poised elbow clearing gown smoothly
        (0.278, 0.650, 0.095), # opera-gloved wrist poised forward (carries handbag on left!)
        (0.256, 0.595, 0.148), # dainty gloved fingertip
    ),
    leg=(
        (0.072, 0.480, 0.000), # hip
        (0.072, 0.255, 0.010), # knee inside skirt
        (0.072, 0.088, -0.006),# slender vine ankle
        (0.072, 0.018, 0.128), # vintage kitten-heel toe
    ),
    back=(0.0, 0.850, -0.240),
    hand=(0.268, 0.620, 0.122),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)


def smoothstep(edge0: float, edge1: float, val: float) -> float:
    t = max(0.0, min(1.0, (val - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def skirt_skin(p: Vector) -> dict[str, float]:
    """Smooth evening-gown skirt skinning so walking/sitting drapes cleanly without pinching."""
    y = p.y
    if y >= 0.540:
        return TORSO_SKIN(p)
    thigh_t = smoothstep(0.540, 0.340, y)
    shin_t = smoothstep(0.320, 0.185, y)
    side_l = smoothstep(-0.090, 0.090, p.x)
    side_r = 1.0 - side_l
    hip_w = 1.0 - 0.85 * thigh_t
    leg_w = 0.85 * thigh_t
    th_w = leg_w * (1.0 - 0.55 * shin_t)
    sh_w = leg_w * (0.55 * shin_t)
    weights: dict[str, float] = {}
    if hip_w > 1e-4:
        weights["hips"] = hip_w
    if side_l > 1e-4:
        if th_w > 1e-4:
            weights["thigh_l"] = th_w * side_l
        if sh_w > 1e-4:
            weights["shin_l"] = sh_w * side_l
    if side_r > 1e-4:
        if th_w > 1e-4:
            weights["thigh_r"] = th_w * side_r
        if sh_w > 1e-4:
            weights["shin_r"] = sh_w * side_r
    return weights


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    if isinstance(skin, str):
        return skin
    fixed = skin(Vector(point))
    return lambda _p: fixed


# ---------------------------------------------------------------------------
# Sculpting helpers writing cleanly into lib.build.Body's bmesh
# ---------------------------------------------------------------------------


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
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    overrides: list[tuple[bmesh.types.BMFace, str]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        r_part = row_parts.get(r_idx, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                continue
            faces.append(f)
            if r_part != part:
                overrides.append((f, r_part))

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        c_part = row_parts.get(-1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                overrides.append((f, c_part))

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        c_part = row_parts.get(len(rings) - 1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                overrides.append((f, c_part))

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, p_name in overrides:
        f.material_index = _ensure_slot(body, p_name)
    return faces


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 10,
    v_segs: int = 6,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    ax, ay, az = (math.radians(a) for a in rot_xyz)

    def xform(x: float, y: float, z: float) -> Point:
        y1 = y * math.cos(ax) - z * math.sin(ax)
        z1 = y * math.sin(ax) + z * math.cos(ax)
        x2 = x * math.cos(ay) + z1 * math.sin(ay)
        z2 = -x * math.sin(ay) + z1 * math.cos(ay)
        x3 = x2 * math.cos(az) - y1 * math.sin(az)
        y3 = x2 * math.sin(az) + y1 * math.cos(az)
        return (cx + x3, cy + y3, cz + z2)

    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -math.pi / 2 + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append([
            xform(rx * cp * math.cos(t), ry * sp, rz * cp * math.sin(t))
            for t in (2 * math.pi * iu / u_segs for iu in range(u_segs))
        ])
    return add_loft(
        body,
        rings,
        part,
        skin,
        pole_start=xform(0.0, -ry, 0.0),
        pole_end=xform(0.0, ry, 0.0),
        smooth=smooth,
    )


def add_curved_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    sides: int = 6,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n = None

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()

        if prev_n is None:
            n_vec = hint - t_vec * hint.dot(t_vec)
            if n_vec.length < 1e-4:
                alt = Vector((1.0, 0.0, 0.0)) if abs(t_vec.x) < 0.8 else Vector((0.0, 1.0, 0.0))
                n_vec = alt - t_vec * alt.dot(t_vec)
            n_vec.normalize()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-4:
                n_vec = prev_n
            n_vec.normalize()
        b_vec = t_vec.cross(n_vec).normalized()
        prev_n = n_vec

        r_spec = radii[i]
        ra, rb = r_spec if isinstance(r_spec, tuple) else (r_spec, r_spec)
        rings.append([
            tuple(p + ra * math.cos(a) * b_vec + rb * math.sin(a) * n_vec)
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        row_parts=row_parts,
    )


def add_plume_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    tip_extend: float = 0.012,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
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
        rings.append([
            tuple(p + side_vec * w),
            tuple(p + n_vec * th),
            tuple(p - side_vec * w),
            tuple(p - n_vec * (th * 0.7)),
        ])

    end_dir = (pts[-1] - pts[-2]).normalized()
    pole_end = tuple(pts[-1] + end_dir * tip_extend)
    return add_loft(body, rings, part, skin, cap_start=True, cap_end=True, pole_end=pole_end, smooth=smooth)


# ---------------------------------------------------------------------------
# Character geometry builders
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    melon_body_and_gown(body)
    pearl_necklace_and_earrings(body)
    glamorous_makeup_face(body)
    grand_feathered_hat(body)
    for side, x_sign in SIDES.items():
        opera_gloved_arm(body, side, x_sign)
        vine_leg_and_heel(body, side, x_sign)
    jewelled_handbag_with_caterpillar(body)


def melon_body_and_gown(body: Body) -> None:
    """Round ribbed green-gold honeydew melon upper body/head rising proudly out of a sleek,
    flared plum-violet velvet evening gown skirt."""
    melon_skin = blend(
        (0.70, "spine"),
        (0.84, "chest"),
        (1.01, "neck"),
        (1.09, "head"),
        soft=0.06,
    )

    # Round green-gold melon body & head (one generous sculpted ribbed sphere-ovoid, y = 0.72 to 1.29)
    melon_cy = 1.005
    melon_rx, melon_ry, melon_rz = 0.258, 0.282, 0.242
    u_segs = 18
    v_segs = 10
    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -math.pi / 2 + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        y = melon_cy + melon_ry * sp
        ring: list[Point] = []
        for iu in range(u_segs):
            a = 2 * math.pi * iu / u_segs
            ca, sa = math.cos(a), math.sin(a)
            # Signature cantaloupe/honeydew botanical melon ribs (9 crisp flutes!)
            rib = 1.0 + 0.032 * math.cos(9 * a) * cp
            ring.append((melon_rx * cp * ca * rib, y, melon_rz * cp * sa * rib + 0.008))
        rings.append(ring)
    add_loft(
        body,
        rings,
        "melon",
        melon_skin,
        pole_start=(0.0, melon_cy - melon_ry, 0.008),
        pole_end=(0.0, melon_cy + melon_ry, 0.008),
        smooth=True,
    )

    # Subtle darker green botanical melon flute ribs running along the sides & back
    for rib_deg in (-160, -120, -80, -45, 45, 80, 120, 160):
        rad = math.radians(rib_deg)
        sx, sz = math.sin(rad), math.cos(rad)
        spine = []
        for k in range(6):
            phi = math.radians(-26 + 102 * k / 5)
            cp, sp = math.cos(phi), math.sin(phi)
            spine.append((melon_rx * 0.995 * cp * sx, melon_cy + melon_ry * sp, melon_rz * 0.995 * cp * sz + 0.008))
        add_curved_tube(body, spine, [0.007, 0.009, 0.010, 0.010, 0.009, 0.006], "melon-rib", melon_skin, sides=4, smooth=False)

    # Opulent plum-violet velvet evening gown hugging the lower melon curve & sweeping down
    gown_profile = [
        # (y, rx, fz, bz)
        (0.185, 0.258, 0.228, -0.242),  # sweeping opera-gown hem clearing kitten heels cleanly
        (0.295, 0.214, 0.190, -0.198),  # mermaid silhouette taper at knees
        (0.420, 0.200, 0.180, -0.186),  # tailored evening hips
        (0.550, 0.218, 0.194, -0.194),  # sculpted waist cinch
        (0.670, 0.242, 0.218, -0.212),  # expanding smoothly onto melon curve
        (0.775, 0.256, 0.236, -0.226),  # snug upper bodice hugging the round melon
        (0.855, 0.244, 0.226, -0.218),  # curved neckline tapering softly into the melon (no lip!)
    ]
    g_segs = 16
    g_rings: list[list[Point]] = []
    for y, rx, fz, bz in gown_profile:
        ring = []
        for i in range(g_segs):
            a = 2 * math.pi * i / g_segs
            ca, sa = math.cos(a), math.sin(a)
            pleat = (1.0 + 0.055 * math.cos(8 * a)) if y < 0.30 else 1.0
            # Sweetheart dip at the front center of the bodice neckline!
            dip = -0.026 * max(0.0, sa) ** 2 if y > 0.80 else 0.0
            z = (fz * sa if sa >= 0 else -bz * sa) * pleat + 0.008
            ring.append((rx * ca * pleat, y + dip, z))
        g_rings.append(ring)
    add_loft(
        body,
        g_rings,
        "gown",
        skirt_skin,
        cap_start=True,
        cap_end=False,
        smooth=True,
        row_parts={5: "gown-trim"},
    )

    # Plush rolled satin opera stole draping softly along the sweetheart neckline
    stole_pts = [
        (0.254 * math.cos(a), 0.858 - 0.036 * max(0.0, math.sin(a)) ** 1.5, 0.238 * math.sin(a) + 0.008)
        for a in (2 * math.pi * i / 18 for i in range(18))
    ]
    add_curved_tube(
        body,
        stole_pts + [stole_pts[0]],
        [0.020] * 19,
        "gown-trim",
        TORSO_SKIN,
        sides=7,
        cap_start=False,
        cap_end=False,
        smooth=False,
    )
    # Gleaming gold & ruby evening brooch sitting proudly in front of the sweetheart dip!
    b_skin = rigid_skin_at(TORSO_SKIN, (0.0, 0.822, 0.266))
    add_ellipsoid(body, (0.0, 0.822, 0.266), (0.030, 0.024, 0.012), "gold", b_skin, u_segs=8, v_segs=4, smooth=False)
    add_ellipsoid(body, (0.0, 0.822, 0.276), (0.016, 0.014, 0.006), "gem-ruby", b_skin, u_segs=6, v_segs=3, smooth=False)


def pearl_necklace_and_earrings(body: Body) -> None:
    """Generous strand of luminous warm ivory pearls draped regally over her velvet neckline, plus
    matching pearl drop earrings."""
    n_pearls = 18
    for i in range(n_pearls):
        a = 2 * math.pi * i / n_pearls
        sa, ca = math.sin(a), math.cos(a)
        py = 0.932 - 0.042 * max(0.0, sa)
        rx = 0.264
        rz = 0.252
        px = rx * ca
        pz = rz * sa + 0.010
        r = 0.020 + 0.004 * max(0.0, sa)
        add_ellipsoid(
            body,
            (px, py, pz),
            (r, r, r),
            "pearls",
            rigid_skin_at(TORSO_SKIN, (px, py, pz)),
            u_segs=7,
            v_segs=4,
        )

    # Matching pearl drop earrings hanging gracefully at both sides of her melon head
    for sx in (1, -1):
        add_ellipsoid(body, (sx * 0.252, 1.072, 0.032), (0.012, 0.012, 0.012), "gold", "head", u_segs=6, v_segs=3)
        add_ellipsoid(body, (sx * 0.258, 1.042, 0.032), (0.019, 0.023, 0.019), "pearls", "head", u_segs=7, v_segs=4)


def glamorous_makeup_face(body: Body) -> None:
    """Heavy vintage-glamour make-up on Melonia's green-gold melon face: almond eyes (`eyes`,
    `pupils`, `eye-shine`), bold violet eyeshadow lids (`eyelids`), sweeping dark mascara lashes,
    high arched pencilled brows (`brows`), rosy coral cheek rouge, a tiny beauty mark, and plush
    crimson lipstick lips (`mouth`)."""
    # Almond eyes + heavy violet eyeshadow + dramatic mascara lashes
    for sx in (1, -1):
        ex, ey, ez = sx * 0.078, 1.108, 0.228
        yaw = sx * 20.0
        # Sclera (`eyes`)
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.032, 0.024, 0.016),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Pupils (`pupils`)
        px = ex + sx * 0.004
        pz = ez + 0.013
        add_ellipsoid(
            body,
            (px, ey - 0.001, pz),
            (0.015, 0.015, 0.008),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Eye shine (`eye-shine`)
        add_ellipsoid(
            body,
            (px - 0.005, ey + 0.006, pz + 0.006),
            (0.0055, 0.0060, 0.0035),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Bold glamorous violet eyeshadow upper lids (`eyelids`)!
        add_ellipsoid(
            body,
            (ex + sx * 0.003, ey + 0.012, ez + 0.005),
            (0.036, 0.019, 0.018),
            "eyelids",
            "head",
            u_segs=9,
            v_segs=4,
            rot_xyz=(6.0, yaw, sx * -8.0),
        )
        # Dramatic winged black eyeliner & sweeping mascara lashes (`lashes`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.028, ey + 0.008, ez + 0.016),
                (ex, ey + 0.014, ez + 0.018),
                (ex + sx * 0.028, ey + 0.012, ez + 0.010),
                (ex + sx * 0.048, ey + 0.024, ez - 0.002),  # winged cat-eye mascara flick!
            ],
            [0.0045, 0.0062, 0.0065, 0.0028],
            "lashes",
            "head",
            sides=4,
        )
        # Extra dramatic outer lash fan tufts
        for dy_l, dz_l in ((0.032, -0.006), (0.014, -0.008)):
            add_curved_tube(
                body,
                [(ex + sx * 0.026, ey + 0.010, ez + 0.009), (ex + sx * 0.046, ey + dy_l, ez + dz_l)],
                [0.004, 0.0018],
                "lashes",
                "head",
                sides=4,
            )
        # High, haughty arched pencilled socialite brows (`brows`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.026, ey + 0.036, ez + 0.014),
                (ex + sx * 0.004, ey + 0.048, ez + 0.010),
                (ex + sx * 0.036, ey + 0.038, ez - 0.008),
            ],
            [0.0045, 0.0055, 0.0032],
            "brows",
            "head",
            sides=4,
        )
        # Glamorous rosy coral-pink cheek rouge circles
        add_ellipsoid(
            body,
            (sx * 0.118, 1.046, 0.212),
            (0.036, 0.026, 0.014),
            "rouge",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, sx * 30.0, 0.0),
        )

    # Classic Hollywood socialite beauty mark near her left cheek
    add_ellipsoid(body, (0.068, 1.032, 0.242), (0.006, 0.006, 0.005), "lashes", "head", u_segs=5, v_segs=3)

    # Plush sculpted crimson-red lipstick lips (`mouth` for face.ts!)
    add_curved_tube(
        body,
        [
            (-0.046, 1.022, 0.242),
            (-0.018, 1.034, 0.252),
            (0.000, 1.028, 0.254),
            (0.018, 1.034, 0.252),
            (0.046, 1.022, 0.242),
        ],
        [0.006, 0.012, 0.010, 0.012, 0.006],
        "mouth",
        "head",
        sides=6,
    )
    add_curved_tube(
        body,
        [
            (-0.042, 1.020, 0.242),
            (-0.016, 1.012, 0.252),
            (0.000, 1.010, 0.255),
            (0.016, 1.012, 0.252),
            (0.042, 1.020, 0.242),
        ],
        [0.005, 0.011, 0.013, 0.011, 0.005],
        "mouth",
        "head",
        sides=6,
    )


def grand_feathered_hat(body: Body) -> None:
    """Grand tilted plum-velvet wide-brimmed vintage picture hat with poster-violet satin ribbon,
    gold jewel brooch, and two dramatic sweeping ostrich plumes rising cleanly above the melon."""
    cx, cy, cz = -0.008, 1.272, 0.008
    roll = math.radians(8.5)    # perched jauntily tilted without melon crown poking through back!
    pitch = math.radians(-3.5)  # subtle lift off brow so eyeshadow & brows shine!

    def hf(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * math.cos(roll) - ly * math.sin(roll)
        y1 = lx * math.sin(roll) + ly * math.cos(roll)
        y2 = y1 * math.cos(pitch) - lz * math.sin(pitch)
        z2 = y1 * math.sin(pitch) + lz * math.cos(pitch)
        return (cx + x1, cy + y2, cz + z2)

    segs = 18
    # Dramatic sweeping wide picture-hat brim with graceful sinuous wave
    brim_profile = [
        (0.115, 0.000),
        (0.195, 0.004),
        (0.278, -0.008),
        (0.276, -0.020),
        (0.120, -0.012),
    ]
    brim_rings: list[list[Point]] = []
    for r, dy in brim_profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Elegant socialite brim ripple (dips slightly on right, lifts on left!)
            wave = (0.022 * math.sin(a + 0.5) + 0.012 * math.cos(2 * a)) * (r / 0.28)
            ring.append(hf(r * 1.06 * ca, dy + wave, r * 0.96 * sa))
        brim_rings.append(ring)
    add_loft(body, brim_rings, "hat", "head", cap_start=False, cap_end=False, smooth=False)

    # Pillbox / domed velvet hat crown with poster-violet satin ribbon band
    crown_profile = [
        (-0.004, 0.132),
        (0.028, 0.134),
        (0.068, 0.124),
        (0.096, 0.096),
        (0.106, 0.048),
    ]
    crown_rings = [
        [hf(r * math.cos(a), ly, r * math.sin(a)) for a in (2 * math.pi * i / segs for i in range(segs))]
        for ly, r in crown_profile
    ]
    add_loft(
        body,
        crown_rings,
        "hat",
        "head",
        cap_start=False,
        cap_end=True,
        pole_end=hf(0.0, 0.110, 0.0),
        smooth=False,
        row_parts={0: "gown-trim"},
    )

    # Gold & emerald brooch pinned on the front-left of the hatband anchoring the grand plumes
    add_ellipsoid(body, hf(0.116, 0.022, 0.072), (0.024, 0.022, 0.014), "gold", "head", u_segs=7, v_segs=4, rot_xyz=(0.0, 32.0, 0.0), smooth=False)
    add_ellipsoid(body, hf(0.122, 0.022, 0.080), (0.013, 0.013, 0.008), "gem-emerald", "head", u_segs=6, v_segs=3, rot_xyz=(0.0, 32.0, 0.0), smooth=False)

    # Dramatic sweeping ostrich plumes curving proudly up to y = 1.48 m!
    # Main grand ivory plume
    add_plume_blade(
        body,
        [
            hf(0.112, 0.028, 0.064),
            hf(0.155, 0.125, 0.040),
            hf(0.115, 0.210, -0.025),
            hf(0.025, 0.232, -0.105),
            hf(-0.065, 0.205, -0.165),
        ],
        widths=[0.018, 0.042, 0.054, 0.044, 0.018],
        thicknesses=[0.014, 0.016, 0.015, 0.012, 0.006],
        normal_dir=(0.25, 0.85, 0.45),
        part="plume-ivory",
        skin="head",
        tip_extend=0.018,
        smooth=False,
    )
    # Secondary crimson-red dramatic accent plume curling gracefully alongside
    add_plume_blade(
        body,
        [
            hf(0.108, 0.026, 0.056),
            hf(0.185, 0.105, 0.022),
            hf(0.192, 0.175, -0.048),
            hf(0.140, 0.188, -0.125),
        ],
        widths=[0.016, 0.036, 0.042, 0.018],
        thicknesses=[0.012, 0.014, 0.012, 0.005],
        normal_dir=(0.45, 0.80, 0.35),
        part="plume-red",
        skin="head",
        tip_extend=0.016,
        smooth=False,
    )


def opera_gloved_arm(body: Body, side: str, x_sign: int) -> None:
    """Slender vine-green upper arm slipping into a long ivory satin opera glove with dainty
    poised fingers."""
    sh, el, wr, tip = (Vector(mirror(p, x_sign)) for p in BIPED.arm)
    upper_b, fore_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"

    arm_skin = blend(
        (0.0, hand_b),
        (wr.y, fore_b),
        (el.y, upper_b),
        (sh.y + 0.02, "chest"),
        axis=1,
        soft=0.045,
    )

    # Vine upper arm -> ivory opera glove starting above the elbow
    mid_u = sh.lerp(el, 0.55)
    cuff = sh.lerp(el, 0.72)
    mid_f = el.lerp(wr, 0.55)
    add_curved_tube(
        body,
        [tuple(sh), tuple(mid_u), tuple(cuff), tuple(el), tuple(mid_f), tuple(wr)],
        [0.026, 0.022, 0.026, 0.024, 0.021, 0.019],
        "gloves",
        arm_skin,
        sides=7,
        smooth=False,
        row_parts={0: "vine", 1: "vine", 2: "glove-trim"},
    )

    # Sculpted dainty ivory-gloved hand with angular palm, thumb, and graceful fingers
    fwd = (tip - wr).normalized()
    side_v = Vector((x_sign, 0.0, 0.0))
    up_v = fwd.cross(side_v).normalized()
    side_v = up_v.cross(fwd).normalized()
    palm = wr.lerp(tip, 0.45)
    palm_pts = [
        tuple(wr + side_v * (a * 0.015) + up_v * (b * 0.018))
        for a in (-1, 1)
        for b in (-1, 1)
    ] + [
        tuple(palm + fwd * 0.014 + side_v * (a * 0.014) + up_v * (b * 0.022))
        for a in (-1, 1)
        for b in (-1, 1)
    ]
    body.hull(palm_pts, "gloves", hand_b)
    # 3 dainty poised gloved fingers
    for idx, f_off in enumerate((-0.013, 0.0, 0.013)):
        fb = palm + fwd * 0.012 + up_v * f_off
        flen = 0.038 if idx == 1 else 0.033
        fm = fb + fwd * (flen * 0.55) + up_v * (f_off * 0.3)
        fe = fb + fwd * flen + up_v * (f_off * 0.6) - side_v * (x_sign * 0.006)
        add_curved_tube(body, [tuple(fb), tuple(fm), tuple(fe)], [0.0065, 0.0052, 0.0034], "gloves", hand_b, sides=5, smooth=False)
    # Dainty thumb
    add_curved_tube(
        body,
        [tuple(palm + Vector((-0.010 * x_sign, 0.006, 0.008))), tuple(palm + Vector((-0.022 * x_sign, 0.014, 0.028)))],
        [0.0075, 0.0045],
        "gloves",
        hand_b,
        sides=5,
        smooth=False,
    )


def vine_leg_and_heel(body: Body, side: str, x_sign: int) -> None:
    """Slender vine-green legs emerging beneath her evening gown hem into classic plum vintage
    kitten-heel pumps with gold buckles resting cleanly on y = 0."""
    hip, knee, ankle, toe = (Vector(mirror(p, x_sign)) for p in BIPED.leg)
    thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

    # Lower vine calf/ankle emerging cleanly under her evening gown hem (no upper-leg clipping!)
    leg_skin = blend((ankle.y, foot_b), (knee.y, shin_b), soft=0.035)
    add_curved_tube(
        body,
        [(ankle.x, 0.245, ankle.z + 0.006), tuple(ankle), (ankle.x, 0.045, ankle.z + 0.004)],
        [0.025, 0.020, 0.019],
        "vine",
        leg_skin,
        sides=7,
        smooth=False,
    )

    fx = ankle.x
    # Vintage kitten heel + sleek pointed pump sole resting cleanly at y = 0
    # Heel post at back
    add_curved_tube(
        body,
        [(fx, 0.042, -0.036), (fx, 0.000, -0.040)],
        [0.014, 0.009],
        "heels",
        foot_b,
        sides=6,
        smooth=False,
    )
    # Front sole pad resting flat on y = 0
    sole_pts = [
        (fx + sx * w, y, z)
        for y in (0.000, 0.012)
        for w, z in ((0.028, 0.020), (0.034, 0.072), (0.016, 0.132))
        for sx in (-1, 1)
    ]
    body.hull(sole_pts, "sole", foot_b)

    # Sculpted plum evening pump upper
    pump_pts = [
        (fx + sx * w, y, z)
        for (w, y, z) in (
            (0.024, 0.036, -0.044),
            (0.028, 0.022, 0.006),
            (0.034, 0.012, 0.074),
            (0.014, 0.012, 0.134),
            (0.024, 0.068, -0.036),
            (0.026, 0.046, 0.032),
            (0.026, 0.038, 0.082),
            (0.010, 0.024, 0.130),
        )
        for sx in (-1, 1)
    ]
    body.hull(pump_pts, "heels", foot_b)
    # Gold shoe buckle on vamp
    add_ellipsoid(body, (fx, 0.040, 0.088), (0.018, 0.008, 0.012), "gold", foot_b, u_segs=6, v_segs=3, smooth=False)


def jewelled_handbag_with_caterpillar(body: Body) -> None:
    """Opulent sapphire-velvet & gold-framed jewelled clutch handbag hanging gracefully from
    Melonia's left wrist (`forearm_l`), encrusted with ruby/emerald/amethyst jewels, with her
    adorable bright-green pet caterpillar peeking curiously out the open top!"""
    # Hang directly from her left forearm/wrist (+X side) so it swings naturally and is super
    # clearly visible in front, 3/4, side, and pub scene views!
    wr = Vector(BIPED.arm[2])
    bx, by, bz = wr.x + 0.048, wr.y - 0.145, wr.z + 0.018
    skin = "forearm_l"

    # Curved gold handbag handle looping right over her gloved left wrist!
    handle_pts = [
        (bx, by + 0.072, bz - 0.048),
        (wr.x + 0.018, wr.y + 0.024, wr.z - 0.018),
        (wr.x + 0.006, wr.y + 0.032, wr.z + 0.004),
        (wr.x + 0.018, wr.y + 0.024, wr.z + 0.024),
        (bx, by + 0.072, bz + 0.052),
    ]
    add_curved_tube(body, handle_pts, [0.007, 0.008, 0.008, 0.008, 0.007], "gold", skin, sides=5, smooth=False)

    # Structured trapezoidal vintage jewelled handbag body (slightly wider at bottom, pinched top)
    bag_profile = [
        # (dy, rx_thick, rz_width)
        (-0.088, 0.046, 0.102),  # bottom base
        (-0.050, 0.058, 0.114),  # plump lower pouch
        (0.015, 0.056, 0.108),   # mid pouch
        (0.068, 0.044, 0.094),   # tapered top opening
        (0.082, 0.042, 0.090),   # gold clasp frame lip
    ]
    segs = 12
    bag_rings = [
        [
            (bx + rx * math.cos(a), by + dy, bz + rz * math.sin(a))
            for a in (2 * math.pi * i / segs for i in range(segs))
        ]
        for dy, rx, rz in bag_profile
    ]
    add_loft(
        body,
        bag_rings,
        "bag",
        skin,
        smooth=False,
        row_parts={3: "gold", 4: "bag-inner"},
    )

    # Gold clasp frame rim & double kiss-lock gold knobs at top of handbag
    frame_pts = [
        (bx + 0.044 * math.cos(a), by + 0.080, bz + 0.094 * math.sin(a))
        for a in (2 * math.pi * i / 12 for i in range(12))
    ]
    add_curved_tube(body, frame_pts + [frame_pts[0]], [0.008] * 13, "gold", skin, sides=5, cap_start=False, cap_end=False, smooth=False)
    for dz_k in (-0.016, 0.016):
        add_ellipsoid(body, (bx + 0.036, by + 0.092, bz + dz_k), (0.010, 0.010, 0.010), "gold", skin, u_segs=6, v_segs=3, smooth=False)

    # Faceted sparkling gemstones studded across the outer & front sides of the jewelled handbag!
    gems = [
        # (dx, dy, dz, part, size)
        (0.058, 0.018, 0.000, "gem-ruby", 0.016),
        (0.054, 0.022, 0.052, "gem-emerald", 0.014),
        (0.054, 0.022, -0.052, "gem-emerald", 0.014),
        (0.058, -0.032, 0.032, "gold", 0.013),
        (0.058, -0.032, -0.032, "gold", 0.013),
        (0.054, -0.038, 0.072, "gem-violet", 0.012),
        (0.054, -0.038, -0.072, "gem-violet", 0.012),
        (0.022, 0.010, 0.108, "gem-ruby", 0.015),     # visible from straight front!
        (-0.018, -0.028, 0.110, "gem-emerald", 0.014),# visible from straight front!
        (0.028, -0.035, 0.106, "gold", 0.013),        # visible from straight front!
    ]
    for dx, dy, dz, part, sz in gems:
        add_ellipsoid(body, (bx + dx, by + dy, bz + dz), (sz * 0.75, sz, sz * 0.85), part, skin, u_segs=6, v_segs=3, smooth=False)

    # ADORABLE SMALL GREEN PET CATERPILLAR peeking curiously out of the open handbag!
    # Curving up & forward over the front-outer lip of the bag so it's unmistakable in every view!
    cat_segs = [
        # (dx, dy, dz, radius, part)
        (0.004, 0.076, 0.012, 0.024, "caterpillar"),     # lower segment tucked inside bag
        (0.014, 0.104, 0.028, 0.026, "caterpillar-hi"),  # plump arched mid segment
        (0.024, 0.132, 0.048, 0.026, "caterpillar"),     # rising neck segment
        (0.032, 0.160, 0.068, 0.030, "caterpillar-hi"),  # cute round caterpillar head!
    ]
    for dx, dy, dz, r, part in cat_segs:
        add_ellipsoid(body, (bx + dx, by + dy, bz + dz), (r, r * 0.94, r), part, skin, u_segs=8, v_segs=5)

    # Cute little caterpillar bead eyes (`caterpillar-eye`, NOT `eyes`/`pupils`!) + tiny antennae!
    hx, hy, hz = bx + 0.032, by + 0.160, bz + 0.068
    for sx in (1, -1):
        # Bead eyes looking slightly forward & outward
        add_ellipsoid(body, (hx + sx * 0.013, hy + 0.006, hz + 0.026), (0.0065, 0.0075, 0.0055), "caterpillar-eye", skin, u_segs=6, v_segs=3)
        # Cute curled caterpillar antennae!
        a0 = (hx + sx * 0.010, hy + 0.024, hz + 0.006)
        a1 = (hx + sx * 0.022, hy + 0.050, hz + 0.016)
        a2 = (hx + sx * 0.028, hy + 0.058, hz + 0.024)
        add_curved_tube(body, [a0, a1, a2], [0.0038, 0.0030, 0.0045], "caterpillar-dark", skin, sides=4)
    # Tiny happy caterpillar smile
    add_curved_tube(
        body,
        [(hx - 0.010, hy - 0.008, hz + 0.028), (hx, hy - 0.012, hz + 0.030), (hx + 0.010, hy - 0.008, hz + 0.028)],
        [0.0028, 0.0030, 0.0028],
        "caterpillar-dark",
        skin,
        sides=4,
    )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("melonia", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("melonia-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.72, knee=0.80, waddle=2.2, head=(-6, 6, 3))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="pub",
            clips=("idle", "talk", "walk", "sit"),
        )


main()
