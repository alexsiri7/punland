"""Frank Sinatrout, smooth lounge-singer trout in a corner booth of The Three Crows: a silver-pink
rainbow trout in a sharp dark charcoal suit with crisp white dress shirt and loosened askew bow
tie, wearing a tilted slate-grey Sinatra fedora, nursing a glass of water, and sitting inside a
classic rimmed goldfish bowl perched atop a vintage dark-iron-and-brass pub pedestal stand (seat
height ~0.46 m matching the pub banquettes, like crow.py's stool). About 1.32 m to the fedora's
crown.

    blender -b --factory-startup --python art/blender/frank-sinatrout.py -- \\
        --out frontend/public/models/characters/frank-sinatrout.glb \\
        [--previews docs/screenshots/blender/frank-sinatrout]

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
from lib.clips import Style, clips, perched_sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

# Palette grounded in docs/design/STYLE.md and frontend/src/presentation/theme.ts:
# cool silver-lavender & muted dusk-pink trout scales, sleek charcoal tuxedo, dusk-blue/slate
# fedora, and stylized opaque two-tone spray-teal goldfish bowl water with crisp specular strips.
COLOURS = {
    "trout-silver": "#A9A8B6",  # cool muted silver-slate upper trout body & head
    "trout-pink": "#C88A8E",    # muted indie-dusk rose-pink rainbow-trout lateral stripe & cheeks
    "trout-belly": "#D9D4CE",   # pale warm silver-cream throat, jaw & lower face
    "trout-spot": "#4A4A5E",    # STYLE.md Skyline: subtle dark trout dorsal speckles & gill line
    "fin": "#8E879C",           # STYLE.md far depth ramp: translucent-toned silver-violet fins
    "suit": "#26272E",          # STYLE.md Slot: sharp tailored charcoal-black lounge suit
    "suit-lapel": "#3A3C46",    # STYLE.md Slot edge: satin peak lapels & sleeve cuff trim
    "shirt": "#E8E4DC",         # STYLE.md UI text: crisp white dress shirt front & cuffs
    "bowtie": "#2E3A52",        # STYLE.md Dusk blue: loosened lounge-singer bow tie
    "pocket-sq": "#C8483B",     # STYLE.md Poster red: neat folded pocket square
    "fedora": "#4A4A5E",        # STYLE.md Skyline: classic tilted Sinatra felt fedora
    "fedora-band": "#2E3A52",   # STYLE.md Dusk blue: grosgrain hatband
    "fedora-pin": "#E3C58A",    # STYLE.md Sign gold: subtle hatband feather-pin glint
    "water": "#5FA39A",         # STYLE.md Spray teal: stylized opaque fishbowl water volume
    "water-top": "#7EB9B1",     # pale aqua water surface meniscus & rising bubbles
    "glass-rim": "#B6CCC8",     # pale frosted glass bowl rim, base ring & tumbler edge
    "glass-glint": "#E8E4DC",   # STYLE.md UI text: crisp cartoon glass specular highlight crescent
    "gravel": "#6E6478",        # STYLE.md Haze violet: decorative aquarium pebble base band
    "gravel-alt": "#8A7FA8",    # STYLE.md Poster violet: accent pebbles inside bowl base
    "stand": "#26272E",         # STYLE.md Slot: cast-iron pedestal stand matching pub stools
    "stand-wood": "#4A3A30",    # pub dark oak pedestal table top cradle
    "brass": "#C99A54",         # STYLE.md Lamp amber: brass pedestal collars & coaster trim
    "eyes": "#F4EFE6",          # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",        # dark ink pupils
    "eye-shine": "#FFE3A0",     # STYLE.md Bulb: warm upper-left catchlight
    "eyelids": "#6E6A82",       # heavy soulful crooner eyelids
    "brows": "#2A1C1A",         # STYLE.md Ink: wistful crooner brows
    "mouth": "#2A1C1A",         # STYLE.md Ink: smooth crooner trout mouth
}

#: Metres, from the pedestal foot (y = 0) to the crown of his tilted fedora; registry `height`.
HEIGHT = 1.32

#: Pedestal tabletop height (matches the pub banquette seat height ~0.45 m).
SEAT = 0.45

#: Curved trout tail fin peeking playfully up behind the back rim of his fishbowl.
TAIL = [
    (0.0, 0.785, -0.105),
    (0.0, 0.855, -0.175),
    (0.0, 0.925, -0.235),
]

# Seated inside his rimmed goldfish bowl (bowl sits from y = 0.45 to y = 0.86; Frank's sharp
# tuxedo shoulders emerge cleanly above the water meniscus at y = 0.80, with arms/fins resting
# smoothly over the bowl rim, his right fin nursing a glass of water!).
BIPED = Biped(
    spine=(
        (0.0, 0.760, -0.004),  # hips (submerged inside fishbowl)
        (0.0, 0.835, 0.002),   # spine (at bowl rim / water surface)
        (0.0, 0.925, 0.008),   # chest (sharp tuxedo shoulders)
        (0.0, 1.035, 0.014),   # neck (loosened bow tie collar)
        (0.0, 1.095, 0.018),   # head (silver-pink trout head)
        (0.0, HEIGHT, 0.014),  # crown (top of tilted Sinatra fedora)
    ),
    arm=(
        (0.155, 0.975, 0.002),  # tailored suit shoulder
        (0.212, 0.855, 0.018),  # elbow clearing bowl rim smoothly
        (0.205, 0.780, 0.095),  # white shirt cuff resting near bowl front edge
        (0.180, 0.768, 0.165),  # pectoral fin fingertip
    ),
    leg=(
        (0.055, 0.750, 0.000),  # tucked inside bowl (static on root)
        (0.055, 0.660, 0.020),
        (0.055, 0.560, 0.000),
        (0.055, 0.500, 0.045),
    ),
    back=(0.0, 0.920, -0.140),
    tail=tuple(TAIL),
    hand=(0.192, 0.774, 0.135),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.045)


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


def add_lathe(
    body: Body,
    profile: Sequence[tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    segs: int = 16,
    center_xz: tuple[float, float] = (0.0, 0.0),
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    cx, cz = center_xz
    rings = [
        [
            (cx + r * math.cos(2 * math.pi * i / segs), y, cz + r * math.sin(2 * math.pi * i / segs))
            for i in range(segs)
        ]
        for y, r in profile
    ]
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


def add_fin_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicknesses: Sequence[float],
    normal_dir: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    tip_extend: float = 0.008,
    smooth: bool = False,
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
    pedestal_and_fishbowl(body)
    sharp_tuxedo_torso(body)
    trout_head_and_face(body)
    sinatra_fedora(body)
    for side, x_sign in SIDES.items():
        suited_arm_and_fin(body, side, x_sign)
    water_glass_in_right_fin(body)
    trout_tail_fin(body)


def pedestal_and_fishbowl(body: Body) -> None:
    """Vintage dark-iron & brass pub pedestal stand (y = 0 to 0.45) supporting a generously round
    stylized goldfish bowl (y = 0.45 to 0.84) with aquarium gravel band, opaque two-tone spray-teal
    water body, pale frosted glass flared lip, crisp curved glass reflection crescents, and rising
    water bubbles. Skinned to `root` so it sits rock-solid while Frank sways and croons above."""
    # Cast-iron pedestal base & column with brass collars (y = 0.0 to SEAT)
    stand_profile = [
        (0.000, 0.168),  # flat cast-iron foot base on y = 0
        (0.022, 0.158),
        (0.052, 0.072),
        (0.068, 0.054),  # lower brass collar
        (0.088, 0.044),
        (0.180, 0.036),  # slender cast-iron column
        (0.365, 0.038),
        (0.390, 0.058),  # upper brass capital
        (0.415, 0.135),  # dark oak cradle disc under the fishbowl
        (SEAT, 0.155),
    ]
    add_lathe(
        body,
        stand_profile,
        "stand",
        "root",
        segs=14,
        smooth=True,
        row_parts={3: "brass", 7: "brass", 8: "stand-wood", 9: "stand-wood"},
    )
    # Brass footrest ring accent around pedestal WITH 4 radial brass support struts (never floating!)
    foot_ring = [
        (0.122 * math.cos(a), 0.175, 0.122 * math.sin(a))
        for a in (2 * math.pi * i / 20 for i in range(20))
    ]
    add_curved_tube(body, foot_ring + [foot_ring[0]], [0.0095] * 21, "brass", "root", sides=6, cap_start=False, cap_end=False)
    for deg in (0, 90, 180, 270):
        a = math.radians(deg)
        add_curved_tube(
            body,
            [(0.032 * math.cos(a), 0.175, 0.032 * math.sin(a)), (0.120 * math.cos(a), 0.175, 0.120 * math.sin(a))],
            [0.007, 0.006],
            "brass",
            "root",
            sides=5,
        )

    # Classic sleekly curved round goldfish bowl resting on the pedestal (24-seg smooth profile!)
    bowl_profile = [
        (SEAT + 0.000, 0.132),  # frosted glass resting foot
        (SEAT + 0.018, 0.164),  # lower glass base
        (SEAT + 0.042, 0.198),  # subtle pebble gravel band
        (SEAT + 0.075, 0.226),  # lower bowl swell
        (SEAT + 0.120, 0.244),  # widest bulbous goldfish bowl belly
        (SEAT + 0.172, 0.248),  # full mid-water belly
        (SEAT + 0.225, 0.236),  # upper bowl swell
        (SEAT + 0.275, 0.212),  # curving into bowl shoulder
        (SEAT + 0.318, 0.184),  # upper bowl taper
        (SEAT + 0.348, 0.170),  # narrow neck just under flared lip
        (SEAT + 0.372, 0.186),  # iconic flared goldfish bowl glass rim!
        (SEAT + 0.388, 0.192),  # outer rolled lip top
    ]
    add_lathe(
        body,
        bowl_profile,
        "water",
        "root",
        segs=24,
        smooth=True,
        row_parts={
            0: "glass-rim",
            1: "gravel",
            9: "glass-rim",
            10: "glass-rim",
            11: "water-top",  # pale aqua water surface meniscus disc!
        },
    )

    # Thick rolled pale-glass lip ring right on top of the flared goldfish bowl rim
    lip_pts = [
        (0.188 * math.cos(a), SEAT + 0.388, 0.188 * math.sin(a))
        for a in (2 * math.pi * i / 24 for i in range(24))
    ]
    add_curved_tube(body, lip_pts + [lip_pts[0]], [0.011] * 25, "glass-rim", "root", sides=6, cap_start=False, cap_end=False)

    # Crisp curved cartoon glass specular reflection crescents on the front-left of the bowl
    for ang_deg, r_scale, y0, y1, w in (
        (-36.0, 1.012, SEAT + 0.105, SEAT + 0.295, 0.013),
        (-20.0, 1.012, SEAT + 0.225, SEAT + 0.300, 0.0075),
    ):
        rad = math.radians(ang_deg)
        sx, sz = math.sin(rad), math.cos(rad)
        spine = []
        for k in range(7):
            t = k / 6
            y = y0 + (y1 - y0) * t
            mid = SEAT + 0.165
            rad_bowl = 0.248 * math.sqrt(max(0.25, 1.0 - ((y - mid) / 0.215) ** 2))
            spine.append((sx * rad_bowl * r_scale, y, sz * rad_bowl * r_scale))
        add_curved_tube(body, spine, [w * 0.4, w * 0.9, w * 1.1, w * 1.1, w, w * 0.8, w * 0.35], "glass-glint", "root", sides=4, smooth=False)

    # Layered multi-tone aquarium pebbles nestled flush along the gravel bed + rising water bubbles!
    for deg, dy, r_p, part in (
        (-75, 0.030, 0.178, "gravel-alt"),
        (-42, 0.028, 0.176, "gravel-alt"),
        (-12, 0.032, 0.180, "gravel-alt"),
        (22, 0.029, 0.178, "gravel-alt"),
        (56, 0.033, 0.180, "gravel-alt"),
        (95, 0.030, 0.178, "gravel-alt"),
        (145, 0.031, 0.178, "gravel-alt"),
        (-135, 0.031, 0.178, "gravel-alt"),
    ):
        rad = math.radians(deg)
        add_ellipsoid(
            body,
            (r_p * math.sin(rad), SEAT + dy, r_p * math.cos(rad)),
            (0.020, 0.010, 0.014),
            part,
            "root",
            u_segs=6,
            v_segs=3,
        )
    # Three little stylized water bubbles floating near the water surface
    for bx, by, bz, br in ((0.115, SEAT + 0.398, 0.118, 0.013), (0.132, SEAT + 0.422, 0.106, 0.009), (-0.122, SEAT + 0.402, 0.108, 0.011)):
        add_ellipsoid(body, (bx, by, bz), (br, br, br), "water-top", "root", u_segs=6, v_segs=4)


def sharp_tuxedo_torso(body: Body) -> None:
    """Sharp charcoal-black Rat-Pack lounge suit emerging from the fishbowl water surface, with
    satin peak lapels, crisp white shirt V, crimson pocket square, and a loosened askew bow tie."""
    profile = [
        # (y, hw, fz, bz)
        (0.770, 0.138, 0.105, -0.105),  # waist submerged right at water meniscus
        (0.840, 0.146, 0.112, -0.108),  # lower jacket emerging above bowl rim
        (0.915, 0.164, 0.122, -0.112),  # tailored lounge chest
        (0.985, 0.178, 0.116, -0.106),  # crisp tailored Sinatra shoulders
        (1.032, 0.126, 0.090, -0.086),  # collar base
        (1.060, 0.084, 0.072, -0.068),  # shirt collar rim
    ]
    segs = 14
    rings: list[list[Point]] = []
    for y, hw, fz, bz in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            z = fz * sa if sa >= 0 else -bz * sa
            ring.append((hw * ca, y, z))
        rings.append(ring)
    add_loft(body, rings, "suit", TORSO_SKIN, smooth=True)

    # Crisp white tuxedo dress shirt front V-panel
    shirt_pts = [
        (0.0, 0.875, 0.124),
        (0.056, 1.028, 0.106),
        (-0.056, 1.028, 0.106),
        (0.048, 1.064, 0.084),
        (-0.048, 1.064, 0.084),
        (0.0, 0.960, 0.130),
        (0.0, 0.960, 0.095),
    ]
    body.hull(shirt_pts, "shirt", TORSO_SKIN)

    # Open turned-down white shirt collar flaps framing the loosened bow tie
    for sx in (1, -1):
        flap = [
            (sx * 0.012, 1.032, 0.096),
            (sx * 0.066, 1.038, 0.096),
            (sx * 0.074, 1.068, 0.076),
            (sx * 0.022, 1.070, 0.086),
            (sx * 0.012, 1.032, 0.080),
            (sx * 0.062, 1.036, 0.078),
        ]
        body.hull(flap, "shirt", blend((1.00, "chest"), (1.05, "neck"), soft=0.03))

    # Sharp satin peak jacket lapels
    for sx in (1, -1):
        lapel = [
            (sx * 0.010, 0.870, 0.122),
            (sx * 0.058, 1.024, 0.114),
            (sx * 0.108, 0.985, 0.120),
            (sx * 0.072, 0.910, 0.126),
            (sx * 0.010, 0.870, 0.108),
            (sx * 0.096, 0.980, 0.104),
        ]
        body.hull(lapel, "suit-lapel", "chest")

    # Neat folded crimson pocket square on his left breast pocket
    body.hull(
        [
            (0.068, 0.942, 0.118),
            (0.116, 0.946, 0.110),
            (0.098, 0.974, 0.114),
            (0.074, 0.968, 0.122),
            (0.068, 0.942, 0.104),
            (0.114, 0.946, 0.098),
        ],
        "pocket-sq",
        "chest",
    )

    # Iconic LOOSENED, slightly crooked Rat-Pack bow tie ("after midnight" lounge vibe!)
    tie_skin = rigid_skin_at(TORSO_SKIN, (0.0, 1.020, 0.108))
    # Untied / loose neck ribbon looping around the collar
    neck_band = [
        (0.078 * math.sin(a), 1.045 - 0.018 * math.cos(a), 0.082 * math.cos(a) + 0.008)
        for a in (math.radians(-140 + 280 * k / 10) for k in range(11))
    ]
    add_curved_tube(body, neck_band, [0.009] * len(neck_band), "bowtie", blend((1.00, "chest"), (1.05, "neck"), soft=0.03), sides=5)

    # Crooked loosened bow knot sitting slightly off-center and low on the open collar
    knot = (0.008, 1.015, 0.116)
    add_ellipsoid(body, knot, (0.016, 0.014, 0.014), "bowtie", tie_skin, u_segs=6, v_segs=4)
    # One tilted bow wing + one undone dangling ribbon tail (instant visual storytelling!)
    add_ellipsoid(
        body,
        (0.044, 1.022, 0.114),
        (0.034, 0.020, 0.012),
        "bowtie",
        tie_skin,
        u_segs=6,
        v_segs=4,
        rot_xyz=(0.0, -14.0, 14.0),
    )
    add_ellipsoid(
        body,
        (-0.028, 1.005, 0.116),
        (0.030, 0.018, 0.012),
        "bowtie",
        tie_skin,
        u_segs=6,
        v_segs=4,
        rot_xyz=(0.0, 12.0, 18.0),
    )
    # Loose untied end hanging rakishly down his shirt front
    add_fin_blade(
        body,
        [(0.006, 1.008, 0.118), (-0.008, 0.962, 0.128), (-0.016, 0.922, 0.130)],
        widths=[0.012, 0.017, 0.015],
        thicknesses=[0.006, 0.006, 0.004],
        normal_dir=(0.0, 0.1, 0.99),
        part="bowtie",
        skin=tie_skin,
        tip_extend=0.005,
    )


def trout_head_and_face(body: Body) -> None:
    """Sculpted angular silver-pink rainbow trout head with distinct snout, rose-pink lateral
    cheeks, pale silver throat, subtle dorsal trout spots, gill covers, soulful heavy-lidded
    crooner eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`), and smooth trout lips
    (`mouth`)."""
    head_skin = blend((1.02, "chest"), (1.06, "neck"), (1.10, "head"), soft=0.035)

    # Streamlined angular trout head curving forward into a distinct fish snout!
    profile = [
        # (y, rx, fz, bz, z_off)
        (1.020, 0.078, 0.072, -0.070, 0.008),  # neck inside collar
        (1.062, 0.088, 0.095, -0.078, 0.014),  # gill base & throat
        (1.102, 0.104, 0.145, -0.088, 0.022),  # full trout lower jaw & cheeks
        (1.142, 0.108, 0.168, -0.095, 0.024),  # sleek protruding trout snout!
        (1.182, 0.102, 0.146, -0.094, 0.020),  # eye & brow plane
        (1.220, 0.086, 0.112, -0.084, 0.014),  # upper forehead beneath fedora
        (1.250, 0.056, 0.072, -0.058, 0.008),  # crown under hat
    ]
    segs = 14
    rings: list[list[Point]] = []
    for y, rx, fz, bz, z_off in profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Sleeker fish snout taper in front (slightly narrower across the very front tip)
            front_narrow = 0.86 if sa > 0.5 else 1.0
            z = (fz * sa if sa >= 0 else -bz * sa) + z_off
            ring.append((rx * ca * front_narrow, y, z))
        rings.append(ring)
    add_loft(body, rings, "trout-silver", head_skin, smooth=True)

    # Muted rose-pink rainbow-trout lateral stripe sitting flush along both cheeks
    for sx in (1, -1):
        add_curved_tube(
            body,
            [(sx * 0.072, 1.138, 0.098), (sx * 0.090, 1.132, 0.042), (sx * 0.086, 1.124, -0.016)],
            [(0.012, 0.018), (0.014, 0.022), (0.008, 0.015)],
            "trout-pink",
            "head",
            sides=6,
        )
        # Sculpted curved gill-cover (operculum) ridge behind the cheek
        add_curved_tube(
            body,
            [(sx * 0.092, 1.170, 0.004), (sx * 0.107, 1.125, -0.008), (sx * 0.090, 1.076, 0.014)],
            [0.005, 0.0075, 0.005],
            "trout-spot",
            "head",
            sides=4,
        )
        # Subtle rainbow-trout speckles along upper temple/cheek
        for sy, sz in ((1.195, 0.025), (1.180, -0.018), (1.202, -0.042)):
            add_ellipsoid(body, (sx * 0.088, sy, sz), (0.009, 0.008, 0.008), "trout-spot", "head", u_segs=5, v_segs=3)

    # Pale silver-cream chin & lower throat under the trout snout
    add_ellipsoid(body, (0.0, 1.096, 0.118), (0.068, 0.032, 0.062), "trout-belly", "head", u_segs=8, v_segs=4)

    # Expressive smooth trout lips + subtle crooner mouth line (`mouth`)
    # Upper & lower trout lip pads wrapping cleanly around the front snout
    add_curved_tube(
        body,
        [(-0.058, 1.120, 0.155), (-0.026, 1.126, 0.186), (0.0, 1.128, 0.194), (0.026, 1.126, 0.186), (0.058, 1.120, 0.155)],
        [0.008, 0.011, 0.012, 0.011, 0.008],
        "trout-pink",
        "head",
        sides=6,
    )
    add_curved_tube(
        body,
        [(-0.054, 1.106, 0.152), (-0.024, 1.108, 0.180), (0.0, 1.110, 0.188), (0.024, 1.108, 0.180), (0.054, 1.106, 0.152)],
        [0.007, 0.010, 0.011, 0.010, 0.007],
        "trout-belly",
        "head",
        sides=6,
    )
    # Dark wistful lounge-singer smile/crooner mouth seam (`mouth`)
    add_curved_tube(
        body,
        [(-0.052, 1.114, 0.158), (-0.024, 1.116, 0.188), (0.0, 1.118, 0.196), (0.024, 1.117, 0.188), (0.052, 1.118, 0.158)],
        [0.004, 0.0045, 0.0045, 0.0045, 0.004],
        "mouth",
        "head",
        sides=4,
    )

    # Soulful heavy-lidded crooner trout eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.066, 1.174, 0.120
        yaw = sx * 30.0
        add_ellipsoid(
            body,
            (ex, ey, ez),
            (0.030, 0.029, 0.016),
            "eyes",
            "head",
            u_segs=10,
            v_segs=5,
            rot_xyz=(0.0, yaw, 0.0),
        )
        px = ex + sx * 0.006
        pz = ez + 0.012
        add_ellipsoid(
            body,
            (px, ey - 0.002, pz),
            (0.015, 0.016, 0.008),
            "pupils",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(0.0, yaw, 0.0),
        )
        add_ellipsoid(
            body,
            (px - 0.004, ey + 0.006, pz + 0.006),
            (0.0055, 0.0060, 0.0035),
            "eye-shine",
            "head",
            u_segs=6,
            v_segs=3,
            rot_xyz=(0.0, yaw, 0.0),
        )
        # Heavy-lidded, smooth, slightly melancholic Sinatra eyelids (`eyelids`)
        add_ellipsoid(
            body,
            (ex + sx * 0.002, ey + 0.015, ez + 0.005),
            (0.031, 0.014, 0.017),
            "eyelids",
            "head",
            u_segs=8,
            v_segs=4,
            rot_xyz=(8.0, yaw, sx * -10.0),
        )
        # Wistful sloped lounge-singer brows (`brows`)
        add_curved_tube(
            body,
            [
                (ex - sx * 0.016, ey + 0.032, ez + 0.016),
                (ex + sx * 0.006, ey + 0.034, ez + 0.008),
                (ex + sx * 0.026, ey + 0.026, ez - 0.006),
            ],
            [0.0045, 0.0060, 0.0040],
            "brows",
            "head",
            sides=4,
        )

    # Small spiky trout dorsal fin peeking stylishly out at the nape beneath the fedora's back brim
    add_fin_blade(
        body,
        [(0.0, 1.135, -0.072), (0.0, 1.158, -0.128), (0.0, 1.138, -0.158)],
        widths=[0.008, 0.012, 0.005],
        thicknesses=[0.026, 0.034, 0.014],
        normal_dir=(0.0, 0.9, -0.4),
        part="fin",
        skin="head",
        tip_extend=0.012,
    )


def sinatra_fedora(body: Body) -> None:
    """Classic tilted Rat-Pack felt fedora: snapped-down front brim, curled back brim, pinched
    center-creased crown, dusk-blue grosgrain hatband, and subtle gold hatband pin."""
    # Tilt the entire fedora jauntily slightly down over his right eye while keeping both eyes clear
    cx, cy, cz = 0.004, 1.230, 0.014
    roll = math.radians(-5.5)   # cocked jauntily to his right (-X) without blocking the eye
    pitch = math.radians(-5.5)  # tilted smoothly back just a hair

    def hf(lx: float, ly: float, lz: float) -> Point:
        # Roll about Z, pitch about X
        x1 = lx * math.cos(roll) - ly * math.sin(roll)
        y1 = lx * math.sin(roll) + ly * math.cos(roll)
        y2 = y1 * math.cos(pitch) - lz * math.sin(pitch)
        z2 = y1 * math.sin(pitch) + lz * math.cos(pitch)
        return (cx + x1, cy + y2, cz + z2)

    segs = 16
    # Sculpted brim: snapped cleanly down in front (+Z), curled jauntily up in back (-Z)
    brim_profile = [
        # (r_scale, dy_base, front_snap, back_curl)
        (0.088, 0.000, 0.000, 0.000),   # inner crown join
        (0.148, -0.004, -0.016, 0.014), # mid brim
        (0.184, -0.008, -0.028, 0.026), # outer brim top edge
        (0.182, -0.018, -0.028, 0.024), # outer brim underside
        (0.092, -0.012, 0.000, 0.000),  # inner underside
    ]
    brim_rings: list[list[Point]] = []
    for r, dy, fsnap, bcurl in brim_profile:
        ring: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Slightly longer front-to-back oval brim
            lx = r * 0.94 * ca
            lz = r * 1.12 * sa
            curve_y = fsnap * max(0.0, sa) ** 1.4 + bcurl * max(0.0, -sa) ** 1.4
            ring.append(hf(lx, dy + curve_y, lz))
        brim_rings.append(ring)
    add_loft(body, brim_rings, "fedora", "head", cap_start=False, cap_end=False, smooth=True)

    # Pinched teardrop Sinatra fedora crown with crisp center-crease indent!
    crown_levels = [
        # (ly, rx, rz, front_pinch, crease_dip)
        (-0.004, 0.098, 0.114, 0.00, 0.000),  # crown base at brim
        (0.028, 0.100, 0.116, 0.04, 0.000),   # grosgrain ribbon band top
        (0.068, 0.094, 0.110, 0.16, 0.000),   # mid crown with classic front side pinches
        (0.102, 0.078, 0.094, 0.22, 0.012),   # upper crown ridge
        (0.090, 0.032, 0.052, 0.10, 0.018),   # recessed center fedora crease!
    ]
    crown_rings: list[list[Point]] = []
    for ly, rx, rz, pinch, dip in crown_levels:
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Front side pinches (around +-45 deg from +Z)
            pinch_mask = max(0.0, sa) * abs(ca) * 1.6
            px = rx * ca * (1.0 - pinch * pinch_mask)
            pz = rz * sa
            py = ly - dip * (1.0 - abs(ca))
            ring.append(hf(px, py, pz))
        crown_rings.append(ring)
    add_loft(
        body,
        crown_rings,
        "fedora",
        "head",
        cap_start=False,
        cap_end=True,
        pole_end=hf(0.0, 0.088, 0.0),
        smooth=False,
        row_parts={0: "fedora-band"},
    )

    # Subtle gold hatband accent pin on his left side of the grosgrain ribbon
    add_ellipsoid(body, hf(0.100, 0.016, 0.022), (0.008, 0.007, 0.018), "fedora-pin", "head", u_segs=6, v_segs=3, smooth=False)


def suited_arm_and_fin(body: Body, side: str, x_sign: int) -> None:
    """Sharp charcoal lounge-suit sleeve with crisp white French cuff and silver-violet pectoral
    trout fin emerging gracefully over the fishbowl rim."""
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

    # Tailored shoulder pad
    add_ellipsoid(
        body,
        tuple(sh + Vector((-0.012 * x_sign, 0.004, 0.0))),
        (0.050, 0.048, 0.052),
        "suit",
        blend((sh.y - 0.04, upper_b), (sh.y + 0.02, "chest"), soft=0.03),
        u_segs=8,
        v_segs=4,
    )

    # Charcoal suit sleeve ending in crisp white shirt cuff
    cuff_start = el.lerp(wr, 0.78)
    add_curved_tube(
        body,
        [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el), tuple(cuff_start), tuple(wr)],
        [0.044, 0.038, 0.036, 0.034, 0.032],
        "suit",
        arm_skin,
        sides=8,
        row_parts={3: "shirt"},
    )

    # Stylized multi-ray fan-shaped trout pectoral fin hand emerging from the white French cuff!
    for df, dy, scale in (
        (-0.020, 0.016, 0.80),
        (-0.010, 0.008, 0.96),
        (0.000, 0.000, 1.08),
        (0.010, -0.008, 0.95),
        (0.019, -0.016, 0.78),
    ):
        f0 = wr + Vector((df * 0.35 * x_sign, dy * 0.35, 0.008))
        f2 = tip + Vector((df * 1.35 * x_sign, dy * 1.35, 0.010 * scale))
        f1 = f0.lerp(f2, 0.52) + Vector((0.007 * x_sign, 0.004, 0.0))
        add_fin_blade(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            widths=[0.008, 0.012, 0.005],
            thicknesses=[0.005, 0.0045, 0.0025],
            normal_dir=(x_sign * 0.6, 0.7, 0.3),
            part="fin",
            skin=hand_b,
            tip_extend=0.007,
        )


def water_glass_in_right_fin(body: Body) -> None:
    """A neat rocks tumbler of water ('nursing a glass of water, refilled constantly') cradled in
    Frank's right pectoral fin (`hand_r`), so it lifts smoothly when he gestures in `talk`!"""
    # Positioned snugly in Frank's right hand (`-X` side)
    r_hand = Vector(mirror(BIPED.arm[3], -1))
    gx, gy, gz = r_hand.x + 0.006, r_hand.y - 0.030, r_hand.z + 0.008
    skin = "hand_r"

    glass_profile = [
        (gy + 0.000, 0.026),  # heavy glass tumbler base
        (gy + 0.012, 0.027),  # glass base rim
        (gy + 0.016, 0.028),  # water fill bottom
        (gy + 0.068, 0.033),  # water fill top
        (gy + 0.072, 0.033),  # pale aqua water surface
        (gy + 0.088, 0.035),  # pale frosted glass tumbler rim
    ]
    add_lathe(
        body,
        glass_profile,
        "water",
        skin,
        segs=10,
        center_xz=(gx, gz),
        smooth=False,
        row_parts={0: "glass-rim", 4: "glass-rim", 5: "water-top"},
    )
    # Crisp vertical white glass specular glint strip on the left side of the tumbler
    add_curved_tube(
        body,
        [(gx - 0.024, gy + 0.018, gz + 0.020), (gx - 0.028, gy + 0.074, gz + 0.022)],
        [0.004, 0.0045],
        "glass-glint",
        skin,
        sides=4,
        smooth=False,
    )


def trout_tail_fin(body: Body) -> None:
    """Forked rainbow-trout caudal tail fin curving playfully up behind the rear rim of the bowl."""
    t0, t1, t2 = (Vector(p) for p in TAIL)
    tail_skin = blend((0.76, "hips"), (0.84, "tail_1"), (0.90, "tail_2"), axis=1, soft=0.045)

    # Silver-pink tail peduncle curving up out of the back of the water
    add_curved_tube(
        body,
        [(0.0, 0.775, -0.085), tuple(t0), tuple(t1)],
        [0.036, 0.028, 0.020],
        "trout-silver",
        tail_skin,
        sides=7,
    )
    # Forked trout tail lobes (upper and lower caudal fin blades!)
    for dy, dz in ((0.052, -0.058), (-0.018, -0.074)):
        add_fin_blade(
            body,
            [tuple(t1), tuple(t1 + Vector((0.0, dy * 0.55, dz * 0.55))), tuple(t1 + Vector((0.0, dy, dz)))],
            widths=[0.018, 0.030, 0.014],
            thicknesses=[0.008, 0.006, 0.003],
            normal_dir=(1.0, 0.0, 0.0),
            part="fin",
            skin=tail_skin,
            tip_extend=0.012,
        )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("frank-sinatrout", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("frank-sinatrout-body", rig.object)
    anchors(rig, BIPED)
    # Subtle lounge-singer sway & croon while his pedestal & fishbowl stay rock-solid on root
    style = Style(stride=0.14, knee=0.15, waddle=1.0, head=(-5, 8, -3))
    clips(rig, BIPED, style)
    perched_sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="pub",
            clips=("idle", "talk", "walk"),
        )


main()
