"""Pew-Die-Pie (#359), Online Trending gaming-streamer magpie: a sleek black-and-white magpie
with iridescent slate-blue sheen on wings and long tail, an oversized gaming headset with
glowing Spray-teal/Poster-red LED rings and boom mic, dark streamer zip-hoodie worn open
over his white chest plumage, holding a game controller in his right wing, standing inside a
twiggy nest of shiny loot (gold coins, trophy cup, red like-heart, shiny gem) atop a dark-UI
chrome Trending pedestal bearing a Verified blue-tick rosette. About 1.62 m tall (including
pedestal).

    blender -b --factory-startup --python art/blender/pew-die-pie.py -- \\
        --out frontend/public/models/characters/pew-die-pie.glb \\
        [--previews docs/screenshots/blender/pew-die-pie]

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
from lib.clips import PILOT_LEG, REST_ARMS, Style, clips, idle_pose, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "magpie-black": "#2B2E3C", # glossy charcoal-black magpie head, hood & wings (reads over dark void!)
    "magpie-white": "#EFECE4", # crisp white magpie belly & scapular shoulder patches
    "magpie-blue": "#4D82AC",  # vibrant iridescent slate-blue magpie wing, crest & tail sheen
    "beak": "#3A3D4C",         # sleek dark-slate magpie beak & talons
    "headset": "#2F313E",      # oversized gaming headset body & boom mic
    "headset-pad": "#4E5266",  # cushioned ear-cup pads & yoke detail
    "led-red": "#C8483B",      # STYLE.md Poster red: gaming headset ring & stolen like-heart
    "led-teal": "#5FA39A",     # STYLE.md Spray teal: screen-glow headset trim, pedestal rim & gem
    "hoodie": "#424658",       # casual slate streamer zip-hoodie worn open over white chest
    "hoodie-trim": "#5B6076",  # lighter hoodie cuffs, hem, pocket trim & zipper edge
    "nest": "#765036",         # woven angular twig nest around his feet
    "nest-dark": "#523522",    # deeper criss-cross nest twigs
    "gold": "#E3C58A",         # STYLE.md Sign gold: trophy cup & hoarded shiny coins
    "silver": "#C5C7D2",       # shiny silver loot & controller triggers
    "pedestal": "#26272E",     # STYLE.md Slot: dark UI chrome Trending pedestal
    "ped-edge": "#3A3C46",     # STYLE.md Slot edge: stepped pedestal base
    "tick-blue": "#4D89A8",    # muted dusk-cerulean Verified blue-tick rosette
    "tick-white": "#E8E4DC",   # STYLE.md UI text: verification checkmark
    "eyes": "#EAE6DE",         # bright eager sclera (face.ts)
    "pupils": "#14141A",       # dark pupils (face.ts)
    "eye-shine": "#FFE3A0",    # warm screen catchlight (face.ts)
    "eyelids": "#393D4E",      # focused gamer upper eyelids (face.ts)
    "brows": "#5C90BA",        # animated iridescent-blue loud streamer brows (face.ts)
    "mouth": "#1A1820",        # open shouting beak interior line (face.ts)
}

PED_TOP = 0.240
HEIGHT = 1.62

BIPED = Biped(
    spine=(
        (0.0, PED_TOP + 0.560, -0.008),  # hips
        (0.0, PED_TOP + 0.725, -0.002),  # spine
        (0.0, PED_TOP + 0.900, 0.006),   # chest
        (0.0, PED_TOP + 1.045, 0.014),   # neck
        (0.0, PED_TOP + 1.125, 0.018),   # head
        (0.0, HEIGHT, 0.004),            # crown (top of oversized gaming headset!)
    ),
    arm=(
        (0.155, PED_TOP + 0.945, 0.006),  # shoulder
        (0.240, PED_TOP + 0.790, 0.068),  # elbow
        (0.190, PED_TOP + 0.768, 0.198),  # wrist (right wing grips game controller!)
        (0.145, PED_TOP + 0.782, 0.258),  # wingtip
    ),
    leg=(
        (0.072, PED_TOP + 0.540, -0.004), # hip
        (0.078, PED_TOP + 0.290, 0.015),  # knee
        (0.080, PED_TOP + 0.060, 0.000),  # ankle in nest
        (0.080, PED_TOP + 0.010, 0.098),  # magpie talons on pedestal
    ),
    back=(0.0, PED_TOP + 0.890, -0.125),
    tail=((0.0, PED_TOP + 0.540, -0.110), (0.0, PED_TOP + 0.440, -0.275), (0.0, PED_TOP + 0.365, -0.435)),
    hand=(0.168, PED_TOP + 0.775, 0.228),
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
    n: int = 12,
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


def add_pedestal_and_loot_nest(body: Body) -> None:
    """Dark UI-chrome Trending pedestal (`skin='root'`, y=0..0.240) with bevelled edges, Verified
    Blue-Tick Rosette, and a criss-crossed multi-twig angular magpie nest overflowing with hoarded
    shiny loot (two-handled golden trophy cup, faceted crimson heart, glowing teal gem & coins)."""
    _add_loft(
        body,
        [
            _oval_ring(0.000, 0.305, 0.285, 0.0, n=12),
            _oval_ring(0.044, 0.298, 0.278, 0.0, n=12),
            _oval_ring(0.058, 0.274, 0.258, 0.0, n=12),
        ],
        "ped-edge",
        "root",
        smooth=False,
    )
    _add_loft(
        body,
        [_oval_ring(0.058, 0.268, 0.252, 0.0, n=12), _oval_ring(0.214, 0.262, 0.246, 0.0, n=12)],
        "pedestal",
        "root",
        smooth=False,
    )
    _add_loft(
        body,
        [
            _oval_ring(0.214, 0.278, 0.262, 0.0, n=12),
            _oval_ring(PED_TOP - 0.004, 0.276, 0.260, 0.0, n=12),
            _oval_ring(PED_TOP, 0.266, 0.250, 0.0, n=12),
        ],
        "led-teal",
        "root",
        smooth=False,
    )

    # Verified Blue-Tick Rosette on front face (+Z)
    rc = (0.0, 0.136, 0.256)
    _add_ellipsoid(body, rc, 0.062, 0.062, 0.015, "tick-blue", "root", segs=8, rings=4, smooth=False)
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        _add_ellipsoid(body, (rc[0] + 0.055 * math.cos(ang), rc[1] + 0.055 * math.sin(ang), rc[2] - 0.002), 0.020, 0.020, 0.012, "tick-blue", "root", segs=6, rings=3, smooth=False)
    for sx in (-1, 1):
        _add_box(body, (sx * 0.026, 0.056, 0.257), 0.015, 0.042, 0.006, "tick-blue", "root", roll=sx * 0.18)
    _add_tube(body, [(-0.028, 0.138, 0.271), (-0.006, 0.114, 0.273), (0.034, 0.160, 0.271)], [0.008, 0.009, 0.008], "tick-white", "root", sides=5, smooth=False)

    # === WOVEN ANGULAR CRISS-CROSSED TWIG MAGPIE NEST ===
    nest_pts = [
        ((0.228 + 0.012 * math.sin(5.0 * a)) * math.cos(a), PED_TOP + 0.038 + 0.010 * math.cos(4.0 * a), (0.212 + 0.012 * math.sin(5.0 * a)) * math.sin(a))
        for a in (2.0 * math.pi * i / 12 for i in range(13))
    ]
    _add_tube(body, nest_pts, [0.034] * len(nest_pts), "nest", "root", sides=5, smooth=False)
    # Projecting criss-crossing angular twigs sticking out around the nest rim!
    for i in range(10):
        ang = 2.0 * math.pi * i / 10 + 0.18
        ca, sa = math.cos(ang), math.sin(ang)
        t_ca, t_sa = math.cos(ang + 0.55), math.sin(ang + 0.55)
        y_tw = PED_TOP + 0.044 + 0.014 * (1 if i % 2 == 0 else -1)
        _add_tube(
            body,
            [(0.175 * ca, y_tw - 0.012, 0.165 * sa), (0.268 * t_ca, y_tw + 0.022, 0.252 * t_sa)],
            [0.011, 0.005],
            "nest-dark" if i % 2 == 0 else "nest",
            "root",
            sides=4,
            smooth=False,
        )

    # === HOARDED SHINY LOOT ===
    # 1. Two-handled golden streamer trophy cup on his right (-X, front)
    tc = (-0.185, PED_TOP + 0.075, 0.140)
    _add_box(body, (tc[0], PED_TOP + 0.018, tc[2]), 0.034, 0.018, 0.034, "ped-edge", "root")
    _add_tube(body, [(tc[0], PED_TOP + 0.034, tc[2]), (tc[0], tc[1] + 0.032, tc[2])], [0.012, 0.014], "gold", "root", sides=5, smooth=False)
    _add_tube(body, [(tc[0], tc[1] + 0.018, tc[2]), (tc[0], tc[1] + 0.095, tc[2])], [0.024, 0.044], "gold", "root", sides=7, smooth=False)
    for hs in (-1, 1):
        _add_tube(
            body,
            [(tc[0] + hs * 0.034, tc[1] + 0.082, tc[2]), (tc[0] + hs * 0.056, tc[1] + 0.062, tc[2]), (tc[0] + hs * 0.028, tc[1] + 0.038, tc[2])],
            [0.006, 0.006, 0.006],
            "gold",
            "root",
            sides=4,
            smooth=False,
        )
    # 2. Stolen faceted Poster-red "Like" heart token on his left (+X, front)
    hc = (0.190, PED_TOP + 0.078, 0.132)
    _add_ellipsoid(body, (hc[0] - 0.017, hc[1] + 0.014, hc[2]), 0.024, 0.026, 0.016, "led-red", "root", segs=6, rings=3, smooth=False)
    _add_ellipsoid(body, (hc[0] + 0.017, hc[1] + 0.014, hc[2]), 0.024, 0.026, 0.016, "led-red", "root", segs=6, rings=3, smooth=False)
    _add_ellipsoid(body, (hc[0], hc[1] - 0.014, hc[2]), 0.024, 0.024, 0.015, "led-red", "root", segs=6, rings=3, smooth=False)
    # 3. Faceted Sign-gold coins, Spray-teal crystal & silver coins scattered in the nest
    for lx, lz, rad, mat in (
        (-0.085, 0.178, 0.024, "gold"),
        (-0.032, 0.196, 0.020, "silver"),
        (0.035, 0.192, 0.024, "gold"),
        (0.112, 0.170, 0.024, "led-teal"),
        (-0.148, 0.035, 0.024, "silver"),
        (0.165, 0.018, 0.026, "gold"),
        (0.010, -0.172, 0.025, "gold"),
    ):
        _add_ellipsoid(body, (lx, PED_TOP + 0.048, lz), rad, rad * 0.70, rad, mat, "root", segs=5, rings=3, smooth=False)


def add_magpie_head_and_headset(body: Body) -> None:
    """Angular glossy black-and-iridescent-blue magpie head, sharp two-part shouting beak with
    `mouth` line, full `face.ts` eyes/eyelids/brows, and an OVERSIZED faceted gaming headset with
    glowing LED rings, yoke forks, and curved boom mic."""
    y0 = PED_TOP
    _add_loft(
        body,
        [_oval_ring(y0 + 0.995, 0.068, 0.064, 0.010, n=10), _oval_ring(y0 + 1.060, 0.056, 0.054, 0.014, n=10), _oval_ring(y0 + 1.120, 0.068, 0.068, 0.018, n=10)],
        "magpie-black",
        blend((y0 + 1.00, "chest"), (y0 + 1.05, "neck"), (y0 + 1.11, "head"), soft=0.025),
        smooth=False,
    )

    head_rings = [
        _oval_ring(y0 + 1.115, 0.070, 0.076, 0.022, n=10),
        _oval_ring(y0 + 1.168, 0.092, 0.098, 0.022, n=10),
        _oval_ring(y0 + 1.225, 0.092, 0.100, 0.016, n=10),
        _oval_ring(y0 + 1.278, 0.078, 0.086, 0.008, n=10),
        _oval_ring(y0 + 1.312, 0.048, 0.054, 0.002, n=10),
    ]
    _add_loft(body, head_rings, "magpie-black", "head", smooth=False)

    # Swept-back iridescent slate-blue crown feather crest!
    _add_tube(body, [(0.0, y0 + 1.298, 0.048), (0.0, y0 + 1.332, -0.015), (0.0, y0 + 1.300, -0.105)], [0.032, 0.038, 0.010], "magpie-blue", "head", sides=5, smooth=False)

    # Sharp angular two-part shouting magpie beak + dark `mouth` interior line (face.ts!)
    upper_beak = [
        (-0.024, y0 + 1.184, 0.104), (0.024, y0 + 1.184, 0.104),
        (0.0, y0 + 1.214, 0.108),
        (-0.014, y0 + 1.182, 0.184), (0.014, y0 + 1.182, 0.184),
        (0.0, y0 + 1.198, 0.184),
        (0.0, y0 + 1.176, 0.244),
    ]
    body.hull(upper_beak, "beak", "head")
    lower_beak = [
        (-0.018, y0 + 1.160, 0.102), (0.018, y0 + 1.160, 0.102),
        (-0.010, y0 + 1.148, 0.172), (0.010, y0 + 1.148, 0.172),
        (0.0, y0 + 1.158, 0.172),
        (0.0, y0 + 1.144, 0.214),
    ]
    body.hull(lower_beak, "beak", "head")
    _add_tube(body, [(-0.014, y0 + 1.174, 0.128), (0.0, y0 + 1.168, 0.156), (0.014, y0 + 1.174, 0.128)], [0.005, 0.006, 0.005], "mouth", "head", sides=4, smooth=False)

    # Bright eager streamer eyes + lids + animated `brows` (full face.ts contract!)
    for sx in (1, -1):
        ex, ey, ez = sx * 0.050, y0 + 1.216, 0.098
        _add_ellipsoid(body, (ex, ey, ez), 0.022, 0.024, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.36)
        _add_ellipsoid(body, (ex, ey + 0.012, ez + 0.004), 0.024, 0.011, 0.015, "eyelids", "head", segs=8, rings=3, tilt_y=-sx * 0.36)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.36)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.006, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        # Expressive loud streamer brows (`brows` for face.ts!)
        _add_tube(
            body,
            [(sx * 0.022, y0 + 1.244, 0.106), (sx * 0.052, y0 + 1.254, 0.100), (sx * 0.080, y0 + 1.242, 0.080)],
            [0.006, 0.008, 0.005],
            "brows",
            "head",
            sides=4,
            smooth=False,
        )

    # === OVERSIZED FACETED GAMING STREAMER HEADSET + LED RINGS + YOKE + BOOM MIC (HEIGHT=1.62) ===
    band_pts = [
        (-0.120, y0 + 1.210, 0.012),
        (-0.128, y0 + 1.298, 0.012),
        (-0.078, y0 + 1.356, 0.010),
        (0.000, HEIGHT - 0.018, 0.008),
        (0.078, y0 + 1.356, 0.010),
        (0.128, y0 + 1.298, 0.012),
        (0.120, y0 + 1.210, 0.012),
    ]
    _add_tube(body, band_pts, [0.016, 0.018, 0.020, 0.022, 0.020, 0.018, 0.016], "headset", "head", sides=6, smooth=False)
    _add_tube(body, [(-0.070, y0 + 1.364, 0.010), (0.0, HEIGHT - 0.008, 0.008), (0.070, y0 + 1.364, 0.010)], [0.010, 0.012, 0.010], "led-red", "head", sides=5, smooth=False)

    for sx in (1, -1):
        cx, cy, cz = sx * 0.118, y0 + 1.212, 0.014
        _add_tube(body, [(cx - sx * 0.024, cy, cz), (cx + sx * 0.004, cy, cz)], [0.056, 0.058], "headset-pad", "head", sides=8, smooth=False)
        _add_tube(body, [(cx + sx * 0.002, cy, cz), (cx + sx * 0.046, cy, cz)], [0.062, 0.048], "headset", "head", sides=8, smooth=False)
        _add_tube(body, [(cx + sx * 0.044, cy, cz), (cx + sx * 0.052, cy, cz)], [0.038, 0.034], "led-red" if sx == 1 else "led-teal", "head", sides=8, smooth=False)

    mic_pts = [
        (0.140, y0 + 1.182, 0.032),
        (0.130, y0 + 1.158, 0.118),
        (0.084, y0 + 1.154, 0.188),
        (0.036, y0 + 1.160, 0.214),
    ]
    _add_tube(body, mic_pts, [0.007, 0.006, 0.006, 0.006], "headset", "head", sides=5, smooth=False)
    _add_ellipsoid(body, (0.026, y0 + 1.160, 0.220), 0.015, 0.017, 0.015, "headset-pad", "head", segs=6, rings=4, smooth=False)


def add_magpie_body_and_hoodie(body: Body) -> None:
    """High-contrast black-and-white magpie torso wearing a structured open streamer zip-hoodie
    with crisp lighter-slate zipper edges, kangaroo pockets, ribbed hem, hood collar, and
    glowing Spray-teal drawstrings."""
    y0 = PED_TOP
    torso_levels = [
        (y0 + 0.505, 0.118, 0.104, -0.008),
        (y0 + 0.650, 0.136, 0.118, -0.002),
        (y0 + 0.800, 0.144, 0.122, 0.004),
        (y0 + 0.945, 0.134, 0.112, 0.008),
        (y0 + 1.020, 0.078, 0.072, 0.010),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=12) for y, rx, rz, zo in torso_levels], "magpie-white", TORSO_SKIN, smooth=False)

    bib_rings = [
        _oval_ring(y0 + 0.885, 0.142, 0.120, 0.007, n=12),
        _oval_ring(y0 + 0.960, 0.136, 0.114, 0.009, n=12),
        _oval_ring(y0 + 1.022, 0.080, 0.074, 0.010, n=12),
    ]
    _add_loft(body, bib_rings, "magpie-black", TORSO_SKIN, smooth=False)

    bm = body.bm
    h_levels = [
        (y0 + 0.520, 0.145, 0.126, -0.006, 38),
        (y0 + 0.675, 0.152, 0.130, -0.001, 34),
        (y0 + 0.825, 0.158, 0.132, 0.004, 34),
        (y0 + 0.955, 0.150, 0.122, 0.008, 38),
        (y0 + 1.025, 0.094, 0.084, 0.008, 44),
    ]
    n_arc = 12
    o_rows, i_rows = [], []
    thk = 0.011
    for y, hrx, hrz, z_off, gap_deg in h_levels:
        a0, a1 = math.radians(gap_deg), math.radians(360.0 - gap_deg)
        orow, irow = [], []
        for i in range(n_arc + 1):
            ang = a0 + (i / n_arc) * (a1 - a0)
            sa, ca = math.sin(ang), math.cos(ang)
            orow.append(bm.verts.new(blender((hrx * sa, y, z_off + hrz * ca))))
            irow.append(bm.verts.new(blender(((hrx - thk) * sa, y, z_off + (hrz - thk) * ca))))
        o_rows.append(orow)
        i_rows.append(irow)
    hfaces: list[bmesh.types.BMFace] = []
    for r in range(len(h_levels) - 1):
        for i in range(n_arc):
            hfaces.append(bm.faces.new((o_rows[r][i], o_rows[r][i + 1], o_rows[r + 1][i + 1], o_rows[r + 1][i])))
            hfaces.append(bm.faces.new((i_rows[r][i + 1], i_rows[r][i], i_rows[r + 1][i], i_rows[r + 1][i + 1])))
    for i in range(n_arc):
        hfaces.append(bm.faces.new((o_rows[0][i + 1], o_rows[0][i], i_rows[0][i], i_rows[0][i + 1])))
        hfaces.append(bm.faces.new((o_rows[-1][i], o_rows[-1][i + 1], i_rows[-1][i + 1], i_rows[-1][i])))
    for r in range(len(h_levels) - 1):
        hfaces.append(bm.faces.new((o_rows[r][0], o_rows[r + 1][0], i_rows[r + 1][0], i_rows[r][0])))
        hfaces.append(bm.faces.new((o_rows[r + 1][-1], o_rows[r][-1], i_rows[r][-1], i_rows[r + 1][-1])))
    _assign_part_and_skin(body, hfaces, "hoodie", TORSO_SKIN, smooth=False)

    # Crisp lighter-slate hoodie front zipper trim, ribbed hem & kangaroo pockets for dark-room readability!
    hem_pts = [
        (0.148 * math.sin(a), y0 + 0.526, -0.006 + 0.129 * math.cos(a))
        for a in (math.radians(38 + 284 * i / 12) for i in range(13))
    ]
    _add_tube(body, hem_pts, [0.014] * len(hem_pts), "hoodie-trim", TORSO_SKIN, sides=5, smooth=False)
    for sx in (1, -1):
        _add_tube(
            body,
            [(sx * 0.088, y0 + 0.528, 0.098), (sx * 0.086, y0 + 0.780, 0.114), (sx * 0.086, y0 + 0.960, 0.102)],
            [0.011, 0.011, 0.011],
            "hoodie-trim",
            TORSO_SKIN,
            sides=4,
            smooth=False,
        )
        _add_box(body, (sx * 0.116, y0 + 0.618, 0.072), 0.034, 0.044, 0.012, "hoodie-trim", TORSO_SKIN, yaw=sx * 0.65)
        _add_tube(body, [(sx * 0.056, y0 + 0.990, 0.090), (sx * 0.068, y0 + 0.875, 0.124), (sx * 0.072, y0 + 0.785, 0.128)], [0.006, 0.006, 0.008], "led-teal", TORSO_SKIN, sides=4, smooth=False)

    # Folded hood collar behind neck
    _add_tube(
        body,
        [(-0.085, y0 + 1.005, 0.030), (-0.098, y0 + 1.018, -0.055), (0.0, y0 + 1.010, -0.108), (0.098, y0 + 1.018, -0.055), (0.085, y0 + 1.005, 0.030)],
        [0.022, 0.030, 0.034, 0.030, 0.022],
        "hoodie",
        blend((y0 + 0.95, "chest"), (y0 + 1.03, "neck"), soft=0.03),
        sides=6,
        smooth=False,
    )


def add_wings_controller_legs_and_tail(body: Body) -> None:
    """Black-white-and-iridescent-blue layered magpie wings (right wing gripping a sculpted
    ergonomic game controller with grips, D-pad, LED lightbar & buttons), long sweeping
    iridescent tail, and magpie legs perched inside the twiggy loot nest."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Bright white magpie scapular shoulder patch + hoodie sleeve with ribbed cuff
        _add_ellipsoid(body, tuple(sh), 0.052, 0.054, 0.050, "magpie-white", blend((0.0, "chest"), (0.04, u_arm)), segs=7, rings=4, smooth=False)
        _add_tube(body, [tuple(sh), tuple(el)], [0.046, 0.038], "hoodie", u_arm, sides=7, smooth=False)
        cuff_p = el.lerp(wr, 0.22)
        _add_tube(body, [tuple(el), tuple(cuff_p)], [0.040, 0.036], "hoodie-trim", f_arm, sides=7, smooth=False)

        # Glossy iridescent-blue feathered wing forearm + alula thumb + layered primary wingtips!
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(cuff_p), tuple(wr), tuple(palm)], [0.034, 0.026, 0.026], "magpie-blue", f_arm, sides=7, smooth=False)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.024, 0.034, "magpie-black", hand_b, segs=6, rings=4, smooth=False)

        w_dir = (ft - wr).normalized()
        # Alula thumb feather
        alula = wr.lerp(palm, 0.5) + Vector((-sx * 0.012, 0.016, 0.008))
        _add_tube(body, [tuple(alula), tuple(alula + w_dir * 0.045 + Vector((-sx * 0.010, 0.020, 0.0)))], [0.010, 0.004], "magpie-white", hand_b, sides=4, smooth=False)
        for dy_f, flen, mat_f in ((0.018, 0.092, "magpie-blue"), (0.004, 0.110, "magpie-black"), (-0.010, 0.100, "magpie-blue"), (-0.022, 0.080, "magpie-black")):
            fb = palm + Vector((0, dy_f * 0.45, 0))
            _add_tube(body, [tuple(fb), tuple(fb + w_dir * flen + Vector((0, dy_f, 0)))], [0.013, 0.003], mat_f, hand_b, sides=5, smooth=False)

        # === ERGONOMIC WIRELESS STREAMER GAME CONTROLLER gripped in RIGHT wing (`side == "r"`) ===
        if side == "r":
            gc = palm + Vector((0.022, 0.018, 0.036))
            _add_box(body, tuple(gc), 0.068, 0.030, 0.016, "headset", hand_b, yaw=0.28, pitch=-0.35)
            # Glowing Spray-teal top LED light bar & silver shoulder triggers!
            _add_box(body, tuple(gc + Vector((0.000, 0.028, -0.006))), 0.036, 0.006, 0.007, "led-teal", hand_b, yaw=0.28, pitch=-0.35)
            for s_grip in (-1, 1):
                _add_tube(
                    body,
                    [tuple(gc + Vector((s_grip * 0.052, -0.008, 0.004))), tuple(gc + Vector((s_grip * 0.066, -0.056, 0.014)))],
                    [0.020, 0.014],
                    "headset",
                    hand_b,
                    sides=6,
                    smooth=False,
                )
                _add_box(body, tuple(gc + Vector((s_grip * 0.044, 0.028, 0.002))), 0.014, 0.006, 0.010, "silver", hand_b, yaw=0.28, pitch=-0.35)
            # Thumbsticks & ABXY buttons!
            _add_ellipsoid(body, tuple(gc + Vector((-0.026, 0.006, 0.018))), 0.011, 0.011, 0.008, "led-teal", hand_b, segs=6, rings=3, smooth=False)
            _add_ellipsoid(body, tuple(gc + Vector((0.028, 0.006, 0.018))), 0.011, 0.011, 0.008, "led-red", hand_b, segs=6, rings=3, smooth=False)

        # Magpie legs & talons standing in the loot nest on PED_TOP
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.03, 0))), tuple(knee)], [0.054, 0.036], "magpie-black", thigh_b, sides=7, smooth=False)
        _add_tube(body, [tuple(knee), tuple(ank)], [0.022, 0.016], "beak", shin_b, sides=6, smooth=False)

        for sp_x, tlen in ((-0.026, 0.088), (0.000, 0.102), (0.026, 0.088)):
            _add_tube(body, [(ank.x, ank.y - 0.010, ank.z), (ank.x + sp_x, PED_TOP + 0.006, ank.z + tlen)], [0.010, 0.004], "beak", foot_b, sides=5, smooth=False)
        _add_tube(body, [(ank.x, ank.y - 0.008, ank.z), (ank.x, PED_TOP + 0.008, ank.z - 0.056)], [0.010, 0.004], "beak", foot_b, sides=5, smooth=False)

    # Long sweeping iridescent blue-black magpie tail
    y0 = PED_TOP
    for tx, tz_len, mat_t in ((0.0, 0.355, "magpie-blue"), (0.032, 0.305, "magpie-black"), (-0.032, 0.305, "magpie-black")):
        pts = [
            (tx * 0.25, y0 + 0.545, -0.105),
            (tx * 0.60, y0 + 0.455, -0.105 - tz_len * 0.52),
            (tx, y0 + 0.375, -0.105 - tz_len),
        ]
        _add_tube(body, pts, [0.026, 0.022, 0.006], mat_t, "tail_1", sides=5, smooth=False)


def _nest_perched_sit_clips(rig, style: Style) -> None:
    """Keep all 47 clip names (`sit`, `sit_down`, `stand_up`) with Pew-Die-Pie crouched eagerly in
    his loot nest (talons planted on PED_TOP, controller poised, tail bobbing)."""
    k = BIPED.leg_length / PILOT_LEG
    hx, hy, hz = style.head
    rest = idle_pose(k, style)
    perched = {
        **REST_ARMS,
        "hips": {"move": (0.0, -0.026, -0.010), "turn": (6, 0, 0)},
        "thigh_l": {"turn": (-16, 0, 0)},
        "shin_l": {"turn": (28, 0, 0)},
        "foot_l": {"turn": (-12, 0, 0)},
        "thigh_r": {"turn": (-16, 0, 0)},
        "shin_r": {"turn": (28, 0, 0)},
        "foot_r": {"turn": (-12, 0, 0)},
        "spine": {"turn": (8, 0, 0)},
        "chest": {"turn": (6, 0, 0)},
        "upper_arm_r": {"turn": (-8, 0, -6)},
        "forearm_r": {"turn": (-14, 0, 0)},
        "upper_arm_l": {"turn": (-6, 0, 8)},
        "forearm_l": {"turn": (-14, 0, 0)},
    }
    first = {**perched, "head": {"turn": (hx - 2, hy, hz)}, "tail_1": {"turn": (6, 0, 4)}}
    mid = {**perched, "hips": {"move": (0.0, -0.013, -0.005), "turn": (3, 0, 0)}, "head": {"turn": (hx, hy, hz)}}
    rig.clip("sit_down", {0: rest, 10: mid, 20: first})
    rig.clip("stand_up", {0: first, 8: mid, 18: rest})
    rig.clip(
        "sit",
        {
            0: first,
            30: {**perched, "chest": {"turn": (4, 3, 0)}, "head": {"turn": (hx + 2, hy + 11, hz + 3)}, "tail_1": {"turn": (10, 0, -5)}},
            60: {**perched, "chest": {"turn": (8, -3, 0)}, "head": {"turn": (hx - 3, hy - 9, hz - 3)}, "tail_1": {"turn": (4, 0, 6)}},
            96: first,
        },
    )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("pew-die-pie", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_pedestal_and_loot_nest(body)
    add_magpie_head_and_headset(body)
    add_magpie_body_and_hoodie(body)
    add_wings_controller_legs_and_tail(body)

    body.finish("pew-die-pie", rig.object)

    style = Style(stride=0.55, knee=0.65, waddle=3.5, head=(4.5, -5.0, 3.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    _nest_perched_sit_clips(rig, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Pew-Die-Pie (#359), Online Trending gaming-streamer magpie.")
    build(args.out, args.previews)
