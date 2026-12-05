"""Gordon Ram-sey (#362), Online Feed food-critic ram: a stocky, barrel-chested ram with big
ribbed spiral curled horns, spiky blonde-wool forelock crest, furious V-furrowed brows and
shouting scowl, crisp double-breasted white chef's jacket with black buttons and Poster-red
neckerchief, white chef's apron with a tucked Spray-teal kitchen towel over dark chef trousers,
pointing accusingly forward with his right arm while brandishing a stainless-steel tasting
spoon in his left. About 1.56 m tall.

    blender -b --factory-startup --python art/blender/gordon-ram-sey.py -- \\
        --out frontend/public/models/characters/gordon-ram-sey.glb \\
        [--previews docs/screenshots/blender/gordon-ram-sey]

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
    "ram-face": "#CFC2B2",     # warm pale-stone ram muzzle & ears
    "ram-nose": "#4A3F3A",     # dark slate-brown ram nose & hoof trim
    "ram-wool": "#DFD8CA",     # fluffy warm-ivory fleece ruff & muscular forearms
    "blonde-wool": "#E3C58A",  # STYLE.md Sign gold: Gordon's iconic spiky blonde forelock crest!
    "horn": "#B99E72",         # big ribbed spiral curled ram horns
    "horn-ring": "#8B714C",    # darker horn ridge accents
    "chef-white": "#EEEAE2",   # crisp double-breasted white chef's jacket
    "apron": "#E0DBD2",        # crisp slightly cooler white chef's apron
    "trim-dark": "#262832",    # dark charcoal jacket piping, buttons & chef trousers
    "neckerchief": "#C8483B",  # STYLE.md Poster red: knotted chef's neckerchief
    "towel": "#5FA39A",        # STYLE.md Spray teal: tucked kitchen tea towel
    "steel": "#BCC2CC",        # stainless-steel chef's tasting spoon
    "hoof": "#222024",         # sturdy dark cloven ram hooves / kitchen clogs
    "mouth": "#7C2D2E",        # shouting furious open mouth ("IT'S RAW!")
    "eyes": "#F2EFE8",         # intense glaring sclera
    "pupils": "#15141C",       # fierce dark pupils
    "brows": "#544638",        # deeply furrowed furious V-brows
}

HEIGHT = 1.56

BIPED = Biped(
    spine=(
        (0.0, 0.720, -0.010),  # stocky hips
        (0.0, 0.905, 0.002),   # barrel waist
        (0.0, 1.115, 0.018),   # broad stocky chef chest
        (0.0, 1.255, 0.032),   # thick muscular neck
        (0.0, 1.355, 0.044),   # head
        (0.0, HEIGHT, 0.036),  # crown (top of spiky blonde wool crest!)
    ),
    arm=(
        (0.205, 1.150, 0.015), # broad chef shoulder
        (0.275, 0.985, 0.115), # muscular elbow
        (0.215, 1.045, 0.295), # wrist thrust forward (pointing / brandishing!)
        (0.185, 1.065, 0.385), # pointing fingertips!
    ),
    leg=(
        (0.105, 0.695, -0.005),# stocky wide stance hip
        (0.112, 0.370, 0.018), # knee
        (0.112, 0.095, -0.005),# ankle
        (0.112, 0.018, 0.095), # sturdy hooves/clogs
    ),
    back=(0.0, 1.105, -0.165),
    tail=((0.0, 0.725, -0.165), (0.0, 0.690, -0.235), (0.0, 0.665, -0.285)),
    hand=(0.200, 1.055, 0.340),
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
    n: int = 14,
) -> list[Point]:
    n = min(n, 14)
    return [
        (
            x_off + rx * math.cos(2.0 * math.pi * i / n),
            y,
            z_off + rz * math.sin(2.0 * math.pi * i / n),
        )
        for i in range(n)
    ]


def add_ram_head_horns_and_scowl(body: Body) -> None:
    """Furious stocky ram head with BIG ribbed spiral curled horns, Gordon's iconic spiky blonde
    wool forelock crest, deeply furrowed angry V-brows, glaring eyes, and shouting scowl!"""
    # Thick stocky wool neck
    _add_loft(
        body,
        [_oval_ring(1.205, 0.092, 0.088, 0.025, n=12), _oval_ring(1.275, 0.084, 0.082, 0.034, n=12), _oval_ring(1.345, 0.088, 0.092, 0.044, n=12)],
        "ram-wool",
        blend((1.21, "chest"), (1.28, "neck"), (1.35, "head"), soft=0.03),
    )

    # Strong squarish ram head
    head_rings = [
        _oval_ring(1.325, 0.096, 0.112, 0.056, n=14),
        _oval_ring(1.385, 0.112, 0.128, 0.062, n=14),
        _oval_ring(1.455, 0.114, 0.126, 0.052, n=14),
        _oval_ring(1.505, 0.092, 0.104, 0.042, n=14),
        _oval_ring(1.535, 0.058, 0.068, 0.036, n=14),
    ]
    _add_loft(body, head_rings, "ram-face", "head")

    # Strong blocky ram snout & shouting furious mouth ("IT'S RAW!!")
    _add_ellipsoid(body, (0.0, 1.388, 0.185), 0.066, 0.048, 0.072, "ram-face", "head", segs=9, rings=5, tilt_x=0.10)
    # Dark ram nose pad & nostrils at front of snout
    _add_ellipsoid(body, (0.0, 1.404, 0.248), 0.034, 0.020, 0.016, "ram-nose", "head", segs=8, rings=4)
    # Wide open shouting mouth scowl + crisp upper teeth bar!
    _add_ellipsoid(body, (0.0, 1.348, 0.228), 0.044, 0.022, 0.020, "mouth", "head", segs=8, rings=4, tilt_x=-0.12)
    _add_box(body, (0.0, 1.360, 0.240), 0.032, 0.006, 0.006, "chef-white", "head")

    # === GORDON RAMSAY'S ICONIC SPIKY BLONDE WOOL FORELOCK CREST (reaches HEIGHT = 1.56!) ===
    spikes = [
        ((0.000, 1.505, 0.088), (0.004, HEIGHT, 0.126), 0.036),
        ((-0.034, 1.498, 0.078), (-0.056, 1.552, 0.112), 0.030),
        ((0.034, 1.498, 0.078), (0.058, 1.554, 0.114), 0.030),
        ((0.000, 1.515, 0.035), (0.000, 1.556, 0.025), 0.040),
        ((-0.038, 1.505, 0.032), (-0.062, 1.540, 0.018), 0.032),
        ((0.038, 1.505, 0.032), (0.062, 1.540, 0.018), 0.032),
    ]
    for p0, p1, r0 in spikes:
        _add_tube(body, [p0, p1], [r0, 0.010], "blonde-wool", "head", sides=6)

    # === BIG RIBBED SPIRAL CURLED RAM HORNS sweeping dramatically around both sides of his head! ===
    for sx in (1, -1):
        horn_pts = [
            (sx * 0.058, 1.492, 0.046),
            (sx * 0.132, 1.520, -0.008),
            (sx * 0.195, 1.488, -0.075),
            (sx * 0.228, 1.415, -0.082),
            (sx * 0.232, 1.335, -0.025),
            (sx * 0.214, 1.305, 0.068),
            (sx * 0.188, 1.338, 0.132),
            (sx * 0.182, 1.385, 0.145),
        ]
        horn_r = [0.044, 0.042, 0.038, 0.034, 0.030, 0.024, 0.016, 0.007]
        _add_tube(body, horn_pts, horn_r, "horn", "head", sides=8)
        # Decorative dark horn ridge rings along the upper sweep
        for idx in (1, 2, 3, 4):
            _add_ellipsoid(body, horn_pts[idx], horn_r[idx] * 1.06, horn_r[idx] * 1.06, horn_r[idx] * 0.45, "horn-ring", "head", segs=7, rings=4)

        # Tufted ram ears poking out neatly right beneath the curled horn roots
        _add_tube(
            body,
            [(sx * 0.095, 1.430, 0.025), (sx * 0.158, 1.412, 0.015), (sx * 0.185, 1.392, 0.028)],
            [0.020, 0.022, 0.010],
            "ram-face",
            "head",
            sides=6,
        )

        # Glaring furious eyes + DEEP ANGRY V-FURROWED BROWS!
        ex, ey, ez = sx * 0.058, 1.440, 0.165
        _add_ellipsoid(body, (ex, ey, ez), 0.021, 0.019, 0.013, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.28)
        _add_ellipsoid(body, (ex - sx * 0.002, ey, ez + 0.009), 0.010, 0.010, 0.007, "pupils", "head", segs=7, rings=4)
        # Steep furious angled V-eyebrow crashing down toward the nose bridge!
        _add_tube(
            body,
            [(sx * 0.016, 1.452, 0.186), (sx * 0.056, 1.466, 0.176), (sx * 0.095, 1.478, 0.148)],
            [0.011, 0.012, 0.008],
            "brows",
            "head",
            sides=6,
        )
    # Classic Gordon Ramsay forehead anger crease wrinkles!
    _add_tube(body, [(-0.044, 1.482, 0.164), (0.0, 1.478, 0.174), (0.044, 1.482, 0.164)], [0.005, 0.006, 0.005], "ram-nose", "head", sides=5)


def add_chefs_whites_and_apron(body: Body) -> None:
    """Stocky barrel-chested double-breasted white chef's jacket with mandarin collar, twin rows
    of black buttons, Poster-red knotted neckerchief, crisp white chef's apron, tucked Spray-teal
    kitchen towel, and fluffy ram tail poking out the back."""
    # Stocky barrel-chested double-breasted chef's whites!
    jacket_levels = [
        (0.730, 0.190, 0.158, -0.004),
        (0.875, 0.194, 0.160, 0.002),
        (1.035, 0.212, 0.168, 0.012),
        (1.165, 0.210, 0.162, 0.018),
        (1.235, 0.135, 0.118, 0.025),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in jacket_levels], "chef-white", TORSO_SKIN)

    # Crisp mandarin chef collar + Poster-red knotted neckerchief!
    _add_loft(
        body,
        [_oval_ring(1.225, 0.112, 0.104, 0.028, n=14), _oval_ring(1.275, 0.102, 0.096, 0.032, n=14)],
        "chef-white",
        blend((1.21, "chest"), (1.28, "neck"), soft=0.03),
    )
    _add_loft(
        body,
        [_oval_ring(1.222, 0.116, 0.108, 0.030, n=14), _oval_ring(1.258, 0.112, 0.105, 0.033, n=14)],
        "neckerchief",
        blend((1.21, "chest"), (1.28, "neck"), soft=0.03),
    )
    # Neckerchief knot & crisp hanging tails at front of throat!
    _add_ellipsoid(body, (0.0, 1.228, 0.144), 0.026, 0.024, 0.020, "neckerchief", "chest", segs=7, rings=4)
    for sx in (-1, 1):
        _add_tube(body, [(sx * 0.012, 1.218, 0.148), (sx * 0.028, 1.150, 0.175)], [0.015, 0.010], "neckerchief", "chest", sides=5)

    # Double-breasted front lapel piping + TWO NEAT VERTICAL ROWS OF BLACK CHEF BUTTONS!
    _add_tube(body, [(0.048, 1.215, 0.148), (0.048, 1.035, 0.179), (0.048, 0.875, 0.165)], [0.006, 0.006, 0.006], "trim-dark", TORSO_SKIN, sides=5)
    for by, bz in ((1.150, 0.178), (1.070, 0.184), (0.990, 0.180), (0.915, 0.170)):
        for bx in (-0.044, 0.044):
            _add_ellipsoid(body, (bx, by, bz), 0.011, 0.011, 0.008, "trim-dark", TORSO_SKIN, segs=6, rings=4)

    # Crisp white chef's half-apron wrapped from waist down to mid-thigh + dark waist tie!
    apron_levels = [
        (0.515, 0.198, 0.168, -0.004),
        (0.675, 0.196, 0.165, -0.002),
        (0.845, 0.198, 0.164, 0.002),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in apron_levels], "apron", "hips")
    _add_loft(
        body,
        [_oval_ring(0.830, 0.204, 0.170, 0.002, n=14), _oval_ring(0.862, 0.204, 0.170, 0.002, n=14)],
        "trim-dark",
        TORSO_SKIN,
    )

    # Tucked Spray-teal kitchen tea towel draped crisply over his left hip (`+X`)!
    _add_box(body, (0.196, 0.725, 0.052), 0.022, 0.115, 0.056, "towel", "hips", yaw=0.22, roll=-0.06, smooth=True)

    # Fluffy tufted little ram tail poking out behind his apron!
    _add_tube(body, [(0.0, 0.735, -0.155), (0.0, 0.695, -0.228), (0.0, 0.675, -0.268)], [0.044, 0.048, 0.022], "ram-wool", "tail_1", sides=7)


def add_pointing_arms_spoon_and_legs(body: Body) -> None:
    """Rolled-up chef sleeves, furious right arm pointing accusingly straight forward (`+Z`) at
    someone's lunch, left arm brandishing a stainless-steel chef's tasting spoon, and stocky
    dark chef's trousers with sturdy cloven hooves/clogs!"""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Crisp white rolled-up chef jacket upper sleeve + turned-back cuff
        _add_ellipsoid(body, tuple(sh), 0.068, 0.068, 0.064, "chef-white", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(el)], [0.062, 0.056], "chef-white", u_arm, sides=8)
        cuff_p = el.lerp(wr, 0.16)
        _add_tube(body, [tuple(el), tuple(cuff_p)], [0.060, 0.058], "apron", f_arm, sides=8)

        # Muscular woolly ram forearm (sleeves rolled up for kitchen battle!)
        _add_tube(body, [tuple(cuff_p), tuple(wr)], [0.048, 0.038], "ram-wool", f_arm, sides=8)

        palm = wr.lerp(ft, 0.45)
        _add_ellipsoid(body, tuple(palm), 0.040, 0.036, 0.044, "ram-face", hand_b, segs=8, rings=5)

        if side == "r":
            # === ACCUSINGLY POINTING RIGHT HAND ("LOOK AT THIS — IT'S RAW!!") ===
            p_dir = (ft - wr).normalized()
            _add_tube(body, [tuple(palm), tuple(palm + p_dir * 0.105)], [0.016, 0.010], "ram-face", hand_b, sides=6)
            _add_ellipsoid(body, tuple(palm + p_dir * 0.108), 0.011, 0.010, 0.014, "ram-nose", hand_b, segs=6, rings=4)
        else:
            # === STAINLESS-STEEL CHEF'S TASTING SPOON brandished in his LEFT hand! ===
            sp_bot = palm + Vector((0.0, -0.065, 0.015))
            sp_top = palm + Vector((-0.025, 0.215, 0.065))
            _add_tube(body, [tuple(sp_bot), tuple(sp_top)], [0.008, 0.007], "steel", hand_b, sides=6)
            _add_ellipsoid(body, tuple(sp_top + Vector((-0.005, 0.036, 0.010))), 0.028, 0.044, 0.012, "steel", hand_b, segs=8, rings=5, tilt_x=0.25)

        # === STOCKY DARK CHEF TROUSERS & STURDY KITCHEN CLOGS / HOOVES ===
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.04, 0))), tuple(knee)], [0.088, 0.068], "trim-dark", thigh_b, sides=8)
        _add_tube(body, [tuple(knee), (ank.x, 0.055, ank.z)], [0.064, 0.052], "trim-dark", shin_b, sides=8)
        # Sturdy dark non-slip chef's clogs / cloven ram hooves firmly grounded at y = 0.0!
        _add_loft(
            body,
            [
                _oval_ring(0.000, 0.056, 0.108, ank.z + 0.036, ank.x, n=12),
                _oval_ring(0.042, 0.058, 0.108, ank.z + 0.032, ank.x, n=12),
                _oval_ring(0.072, 0.050, 0.076, ank.z + 0.008, ank.x, n=12),
            ],
            "hoof",
            foot_b,
        )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("gordon-ram-sey", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_ram_head_horns_and_scowl(body)
    add_chefs_whites_and_apron(body)
    add_pointing_arms_spoon_and_legs(body)

    body.finish("gordon-ram-sey", rig.object)

    style = Style(stride=0.80, knee=0.82, waddle=5.0, head=(5.5, -4.0, 4.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Gordon Ram-sey (#362), Online Feed food-critic ram.")
    build(args.out, args.previews)
