"""The Bouncer (`character/bouncer`): the big, slow-talking badger in a tight black T-shirt
guarding the stairs down to The Holding Pen's open mic (`story/annie/character/the-bouncer.md`,
`backend/tests/fixtures/characters/bouncer.json`). Broad-shouldered barrel chest, classic
black-and-white striped European badger mask, white-tipped rounded ears, coiled security earpiece,
tight black bouncer tee with gold badge bar, heavy belt & combat boots, holding a guest-list
clipboard in his left paw. About 1.76 m tall.

    blender -b --factory-startup --python art/blender/bouncer.py -- \\
        --out frontend/public/models/characters/bouncer.glb \\
        [--previews docs/screenshots/blender/bouncer]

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
    "fur-white": "#EAE4D8",     # snowy badger facial blaze, cheeks & ear tips
    "fur-black": "#1E1F26",     # bold badger eye-mask stripes & paws
    "fur-grey": "#6E6E78",      # grizzled silver-grey badger coat on forearms, neck & tail
    "nose": "#18171E",          # dark badger snout tip
    "tee": "#22232B",           # tight black bouncer T-shirt
    "tee-collar": "#2F313C",    # rib-knit crew neckline & sleeve cuffs
    "badge-gold": "#E3B85A",    # subtle brass security bar / belt buckle / clipboard clip
    "jeans": "#2D3447",         # heavy dark indigo-slate jeans
    "belt": "#2B211E",          # thick dark leather belt
    "boots": "#1B1B22",         # chunky black combat boots
    "boot-sole": "#32303A",     # thick lug sole
    "earpiece": "#9FA6B2",      # coiled security earpiece wire
    "board": "#6E4628",         # guest-list mahogany clipboard
    "paper": "#F0E6D2",         # guest-list paper sheet
    "ink": "#2C2634",           # guest-list ink lines & pupils
    "eyes": "#F4F0E8",          # sceptical eye sclera
    "eyelid": "#24252E",        # heavy-lidded unimpressed brow
}

HEIGHT = 1.76

BIPED = Biped(
    spine=(
        (0.0, 0.780, -0.010),   # heavy hips
        (0.0, 0.990, 0.004),    # broad waist
        (0.0, 1.250, 0.022),    # barrel bouncer chest
        (0.0, 1.430, 0.030),    # thick bull neck
        (0.0, 1.545, 0.040),    # badger head
        (0.0, HEIGHT, 0.032),   # crown / top of ears
    ),
    arm=(
        (0.245, 1.290, 0.012),  # broad shoulder
        (0.305, 1.035, 0.025),  # muscular elbow
        (0.285, 0.790, 0.055),  # heavy wrist
        (0.270, 0.695, 0.072),  # paw tips
    ),
    leg=(
        (0.118, 0.755, -0.005), # wide planted hip
        (0.124, 0.405, 0.016),  # sturdy knee
        (0.124, 0.110, -0.006), # ankle
        (0.124, 0.024, 0.115),  # combat boot toe
    ),
    back=(0.0, 1.240, -0.195),
    tail=((0.0, 0.770, -0.175), (0.0, 0.735, -0.255), (0.0, 0.715, -0.315)),
    hand=(0.276, 0.740, 0.066),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.065)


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
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    b_rings = [[bm.verts.new(blender(p)) for p in ring] for ring in rings]
    faces: list[bmesh.types.BMFace] = []
    sides = len(b_rings[0])
    for r0, r1 in zip(b_rings, b_rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(b_rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(b_rings[-1]))
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_oval_loft(
    body: Body,
    sections: Sequence[tuple[Point, float, float]],
    part: str,
    skin: Skin | None,
    sides: int = 12,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    rings = []
    for (cx, cy, cz), rx, rz in sections:
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ring.append((cx + rx * math.cos(a), cy, cz + rz * math.sin(a)))
        rings.append(ring)
    return _add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def _add_limb(
    body: Body,
    pts: Sequence[Point],
    radii: Sequence[float],
    part: str,
    skin: Skin | None,
    sides: int = 10,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMFace]:
    bpts = [Vector(p) for p in pts]
    rings = []
    for i, (p, r) in enumerate(zip(bpts, radii)):
        t = (bpts[min(i + 1, len(bpts) - 1)] - bpts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            q = p + (u * math.cos(a) + v * math.sin(a)) * r
            ring.append((q.x, q.y, q.z))
        rings.append(ring)
    return _add_loft(body, rings, part, skin, cap_start=cap_start, cap_end=cap_end, smooth=True)


def _add_ellipsoid(
    body: Body,
    centre: Point,
    radii: Point,
    part: str,
    skin: Skin | None,
    u: int = 12,
    v: int = 8,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    ret = bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    cx, cy, cz = centre
    rx, ry, rz = radii
    for vert in ret["verts"]:
        p = gltf(vert.co)
        vert.co = blender((cx + p[0] * rx, cy + p[1] * ry, cz + p[2] * rz))
    vset = set(ret["verts"])
    faces = [f for f in bm.faces if all(vert in vset for vert in f.verts)]
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    skin: Skin | None,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    verts = [
        bm.verts.new(blender((x, y, z)))
        for x, y, z in (
            (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
            (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1),
        )
    ]
    faces = [
        bm.faces.new((verts[0], verts[3], verts[2], verts[1])),
        bm.faces.new((verts[4], verts[5], verts[6], verts[7])),
        bm.faces.new((verts[0], verts[1], verts[5], verts[4])),
        bm.faces.new((verts[2], verts[3], verts[7], verts[6])),
        bm.faces.new((verts[0], verts[4], verts[7], verts[3])),
        bm.faces.new((verts[1], verts[2], verts[6], verts[5])),
    ]
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def build_torso(body: Body) -> None:
    # Broad, barrel-chested tight black bouncer T-shirt tapering slightly down to belt
    _add_oval_loft(
        body,
        [
            ((0.0, 0.770, -0.008), 0.195, 0.145),
            ((0.0, 0.855, -0.002), 0.200, 0.150),
            ((0.0, 1.015, 0.008), 0.228, 0.168),
            ((0.0, 1.215, 0.020), 0.268, 0.185),
            ((0.0, 1.335, 0.025), 0.242, 0.162),
            ((0.0, 1.400, 0.028), 0.135, 0.115),
        ],
        "tee",
        TORSO_SKIN,
        sides=16,
    )
    # Rib-knit crew-neck collar
    _add_oval_loft(
        body,
        [
            ((0.0, 1.375, 0.030), 0.132, 0.112),
            ((0.0, 1.410, 0.032), 0.126, 0.108),
        ],
        "tee-collar",
        TORSO_SKIN,
        sides=14,
    )
    # Thick badger bull-neck emerging above collar
    _add_oval_loft(
        body,
        [
            ((0.0, 1.395, 0.030), 0.110, 0.098),
            ((0.0, 1.485, 0.036), 0.106, 0.096),
        ],
        "fur-grey",
        TORSO_SKIN,
        sides=12,
    )
    # Subtle brass security nameplate bar on upper-left chest
    _add_box(body, (0.068, 1.245, 0.184), (0.148, 1.275, 0.198), "badge-gold", "chest")

    # Heavy dark leather belt + chunky brass belt buckle at waist
    _add_oval_loft(
        body,
        [
            ((0.0, 0.750, -0.008), 0.204, 0.153),
            ((0.0, 0.805, -0.006), 0.206, 0.154),
        ],
        "belt",
        TORSO_SKIN,
        sides=16,
    )
    _add_box(body, (-0.042, 0.748, 0.138), (0.042, 0.808, 0.162), "badge-gold", "hips")

    # Sturdy jeans pelvis block
    _add_oval_loft(
        body,
        [
            ((0.0, 0.655, -0.008), 0.190, 0.142),
            ((0.0, 0.760, -0.008), 0.202, 0.150),
        ],
        "jeans",
        "hips",
        sides=14,
    )


def build_head(body: Body) -> None:
    # Wide sturdy badger skull (white base fur)
    _add_ellipsoid(body, (0.0, 1.565, 0.036), (0.148, 0.132, 0.140), "fur-white", "head", u=16, v=10)
    # Silver-grey back of head & crown ruff
    _add_ellipsoid(body, (0.0, 1.565, -0.025), (0.146, 0.128, 0.115), "fur-grey", "head", u=14, v=8)
    # Tapered badger muzzle projecting forward (+Z)
    _add_ellipsoid(body, (0.0, 1.528, 0.155), (0.074, 0.062, 0.095), "fur-white", "head", u=14, v=8)
    # Dark jaw / chin trim + stoic flat mouth bar
    _add_ellipsoid(body, (0.0, 1.482, 0.148), (0.062, 0.032, 0.068), "fur-black", "head", u=10, v=6)
    # Prominent dark shiny badger nose pad at tip of snout
    _add_ellipsoid(body, (0.0, 1.540, 0.244), (0.038, 0.026, 0.026), "nose", "head", u=10, v=6)

    # Iconic twin jet-black European badger eye-mask stripes sweeping from muzzle past eyes to ears!
    for sgn in (-1, 1):
        stripe_pts = [
            (sgn * 0.036, 1.545, 0.205),
            (sgn * 0.068, 1.578, 0.150),
            (sgn * 0.092, 1.612, 0.082),
            (sgn * 0.094, 1.635, 0.008),
            (sgn * 0.082, 1.610, -0.055),
        ]
        _add_limb(body, stripe_pts, [0.020, 0.036, 0.044, 0.042, 0.030], "fur-black", "head", sides=8)

        # Rounded low-set badger ears: black base with crisp snowy-white tips
        _add_ellipsoid(body, (sgn * 0.112, 1.688, 0.008), (0.042, 0.048, 0.024), "fur-black", "head", u=10, v=6)
        _add_ellipsoid(body, (sgn * 0.118, 1.716, 0.012), (0.032, 0.026, 0.020), "fur-white", "head", u=10, v=6)

        # Eyes + unimpressed heavy drooping brow lid sitting crisply proud of the black eye-mask
        _add_ellipsoid(body, (sgn * 0.060, 1.580, 0.185), (0.022, 0.019, 0.014), "eyes", "head", u=10, v=6)
        _add_ellipsoid(body, (sgn * 0.058, 1.578, 0.197), (0.011, 0.011, 0.008), "ink", "head", u=8, v=5)
        _add_box(
            body,
            (sgn * 0.060 - 0.027, 1.591, 0.174),
            (sgn * 0.060 + 0.027, 1.606, 0.202),
            "eyelid",
            "head",
        )

    # Coiled security earpiece tucked behind his right ear (-X) running down to collar
    ear_wire = [
        (-0.118, 1.635, 0.020),
        (-0.128, 1.555, -0.010),
        (-0.114, 1.485, -0.005),
        (-0.120, 1.420, 0.010),
    ]
    _add_limb(body, ear_wire, [0.007, 0.006, 0.006, 0.006], "earpiece", "head", sides=6)


def build_arms_and_legs(body: Body) -> None:
    for side, sgn in SIDES.items():
        arm = [mirror(p, sgn) for p in BIPED.arm]
        leg = [mirror(p, sgn) for p in BIPED.leg]
        upper_b, lower_b, hand_b = f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}"
        thigh_b, shin_b, foot_b = f"thigh_{side}", f"shin_{side}", f"foot_{side}"

        # Rounded muscular deltoid shoulder cap + tight black T-shirt short sleeve
        _add_ellipsoid(body, arm[0], (0.092, 0.088, 0.090), "tee", blend((0.0, "chest"), (0.04, upper_b)), u=10, v=7)
        mid_bicep = tuple(0.55 * arm[0][i] + 0.45 * arm[1][i] for i in range(3))
        _add_limb(body, [arm[0], mid_bicep], [0.084, 0.076], "tee", upper_b, sides=10)
        # Sleeve cuff ring
        cuff_end = tuple(0.48 * arm[0][i] + 0.52 * arm[1][i] for i in range(3))
        _add_limb(body, [mid_bicep, cuff_end], [0.078, 0.076], "tee-collar", upper_b, sides=10)

        # Muscular grizzled-grey badger arm below sleeve to wrist
        arm_skin = blend((arm[2][1], lower_b), (arm[1][1], upper_b), soft=0.055, axis=1)
        _add_limb(body, [cuff_end, arm[1], arm[2]], [0.070, 0.066, 0.056], "fur-grey", arm_skin, sides=10)

        # Heavy black badger paw
        _add_ellipsoid(body, arm[3], (0.056, 0.062, 0.052), "fur-black", hand_b, u=10, v=6)

        # Left paw carries the guest-list clipboard!
        if side == "l":
            hx, hy, hz = arm[3]
            _add_box(body, (hx - 0.018, hy - 0.105, hz + 0.012), (hx + 0.012, hy + 0.115, hz + 0.175), "board", hand_b)
            _add_box(body, (hx + 0.008, hy - 0.085, hz + 0.026), (hx + 0.016, hy + 0.095, hz + 0.160), "paper", hand_b)
            _add_box(body, (hx + 0.006, hy + 0.088, hz + 0.068), (hx + 0.022, hy + 0.112, hz + 0.118), "badge-gold", hand_b)
            # Ink guest-list lines on the clipboard sheet
            for row in range(4):
                ry = hy + 0.055 - row * 0.032
                _add_box(body, (hx + 0.015, ry - 0.005, hz + 0.042), (hx + 0.019, ry + 0.005, hz + 0.135), "ink", hand_b)

        # Sturdy dark jeans legs
        leg_skin = blend((leg[2][1], shin_b), (leg[1][1], thigh_b), soft=0.055, axis=1)
        _add_limb(body, [leg[0], leg[1], leg[2]], [0.098, 0.084, 0.074], "jeans", leg_skin, sides=10)

        # Chunky black combat boots resting solidly at y = 0.0
        bx, _, bz = leg[2]
        _add_box(body, (bx - 0.068, 0.0, bz - 0.070), (bx + 0.068, 0.034, bz + 0.162), "boot-sole", foot_b)
        _add_box(body, (bx - 0.064, 0.034, bz - 0.065), (bx + 0.064, 0.125, bz + 0.148), "boots", foot_b)
        _add_ellipsoid(body, (bx, 0.064, bz + 0.136), (0.060, 0.042, 0.048), "boots", foot_b, u=10, v=6)

    # Stubby grizzled badger tail behind hips
    tail_skin = blend((BIPED.tail[2][2], "tail_2"), (BIPED.tail[1][2], "tail_1"), soft=0.045, axis=2)
    _add_limb(body, BIPED.tail, [0.052, 0.044, 0.028], "fur-grey", tail_skin, sides=8)


def build_body(body: Body) -> None:
    build_torso(body)
    build_head(body)
    build_arms_and_legs(body)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("bouncer", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("bouncer-body", rig.object)
    anchors(rig, BIPED)
    style = Style(stride=0.72, knee=0.75, waddle=4.0, head=(-4.0, 0.0, 0.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            room="opening",
            clips=("idle", "talk", "walk", "sit"),
        )


if __name__ == "__main__":
    main()
