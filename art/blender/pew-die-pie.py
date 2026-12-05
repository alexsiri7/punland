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
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "magpie-black": "#22242E", # glossy charcoal-black magpie head, hood & wings
    "magpie-white": "#ECE8DF", # crisp white magpie belly & shoulder patches
    "magpie-blue": "#3F6E94",  # iridescent slate-blue magpie wing & tail sheen
    "beak": "#323440",         # sleek dark-slate magpie beak & talons
    "headset": "#2A2B36",      # oversized gaming headset body & boom mic
    "headset-pad": "#424554",  # cushioned ear-cup pads
    "led-red": "#C8483B",      # STYLE.md Poster red: gaming headset ring & stolen like-heart
    "led-teal": "#5FA39A",     # STYLE.md Spray teal: screen-glow headset trim, pedestal rim & gem
    "hoodie": "#363846",       # dark streamer zip-hoodie worn open over white chest
    "nest": "#6E4A32",         # woven twig nest rim around his feet
    "gold": "#E3C58A",         # STYLE.md Sign gold: trophy cup & hoarded shiny coins
    "silver": "#BFC0CA",       # shiny silver loot & controller triggers
    "pedestal": "#26272E",     # STYLE.md Slot: dark UI chrome Trending pedestal
    "ped-edge": "#3A3C46",     # STYLE.md Slot edge: stepped pedestal base
    "tick-blue": "#4D89A8",    # muted dusk-cerulean Verified blue-tick rosette
    "tick-white": "#E8E4DC",   # STYLE.md UI text: verification checkmark
    "eyes": "#EAE6DE",         # bright eager sclera
    "pupils": "#14141A",       # dark pupils
    "eye-shine": "#FFE3A0",    # warm screen catchlight
    "brows": "#1B1C24",        # animated loud streamer brows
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
        (0.235, PED_TOP + 0.790, 0.065),  # elbow
        (0.175, PED_TOP + 0.765, 0.195),  # wrist (right wing grips game controller!)
        (0.125, PED_TOP + 0.780, 0.255),  # wingtip
    ),
    leg=(
        (0.072, PED_TOP + 0.540, -0.004), # hip
        (0.078, PED_TOP + 0.290, 0.015),  # knee
        (0.080, PED_TOP + 0.060, 0.000),  # ankle in nest
        (0.080, PED_TOP + 0.010, 0.098),  # magpie talons on pedestal
    ),
    back=(0.0, PED_TOP + 0.890, -0.125),
    tail=((0.0, PED_TOP + 0.540, -0.110), (0.0, PED_TOP + 0.440, -0.275), (0.0, PED_TOP + 0.365, -0.435)),
    hand=(0.150, PED_TOP + 0.772, 0.225),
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


def add_pedestal_and_loot_nest(body: Body) -> None:
    """Dark UI-chrome Trending pedestal (`skin='root'`, y=0..0.240) with Verified Blue-Tick Rosette,
    crowned with a woven magpie nest overflowing with shiny hoarded loot around his talons!"""
    # Trending pedestal (matching Kale-ie Jenner)
    _add_loft(body, [_oval_ring(0.000, 0.305, 0.285, 0.0, n=14), _oval_ring(0.055, 0.295, 0.275, 0.0, n=14)], "ped-edge", "root")
    _add_loft(body, [_oval_ring(0.055, 0.268, 0.252, 0.0, n=14), _oval_ring(0.218, 0.262, 0.246, 0.0, n=14)], "pedestal", "root")
    _add_loft(body, [_oval_ring(0.218, 0.276, 0.260, 0.0, n=14), _oval_ring(PED_TOP, 0.268, 0.252, 0.0, n=14)], "led-teal", "root")

    # Verified Blue-Tick Rosette on front face (+Z)
    rc = (0.0, 0.136, 0.256)
    _add_ellipsoid(body, rc, 0.064, 0.064, 0.016, "tick-blue", "root", segs=10, rings=5)
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        _add_ellipsoid(body, (rc[0] + 0.056 * math.cos(ang), rc[1] + 0.056 * math.sin(ang), rc[2] - 0.002), 0.022, 0.022, 0.013, "tick-blue", "root", segs=6, rings=4)
    for sx in (-1, 1):
        _add_box(body, (sx * 0.026, 0.056, 0.258), 0.016, 0.044, 0.006, "tick-blue", "root", roll=sx * 0.18)
    _add_tube(body, [(-0.028, 0.138, 0.271), (-0.006, 0.114, 0.273), (0.034, 0.160, 0.271)], [0.008, 0.009, 0.008], "tick-white", "root", sides=6)

    # === WOVEN TWIG MAGPIE NEST ENCIRCLING HIS FEET ON TOP OF PEDESTAL ===
    nest_pts = []
    for i in range(15):
        ang = 2.0 * math.pi * i / 14
        wobble = 0.012 * math.sin(5.0 * ang)
        nest_pts.append(((0.228 + wobble) * math.cos(ang), PED_TOP + 0.042 + 0.010 * math.cos(4.0 * ang), (0.212 + wobble) * math.sin(ang)))
    _add_tube(body, nest_pts, [0.038] * len(nest_pts), "nest", "root", sides=7)

    # === HOARDED SHINY LOOT NESTLED ALL AROUND HIS FEET! ===
    # 1. Golden streamer trophy cup on his right (-X, front)!
    tc = (-0.185, PED_TOP + 0.075, 0.140)
    _add_box(body, (tc[0], PED_TOP + 0.018, tc[2]), 0.032, 0.018, 0.032, "ped-edge", "root")
    _add_tube(body, [(tc[0], PED_TOP + 0.034, tc[2]), (tc[0], tc[1] + 0.032, tc[2])], [0.012, 0.014], "gold", "root", sides=6)
    _add_tube(body, [(tc[0], tc[1] + 0.018, tc[2]), (tc[0], tc[1] + 0.092, tc[2])], [0.022, 0.042], "gold", "root", sides=8)
    # 2. Stolen glossy Poster-red "Like" heart token on his left (+X, front)!
    hc = (0.190, PED_TOP + 0.078, 0.132)
    _add_ellipsoid(body, (hc[0] - 0.016, hc[1] + 0.014, hc[2]), 0.024, 0.026, 0.016, "led-red", "root", segs=7, rings=4)
    _add_ellipsoid(body, (hc[0] + 0.016, hc[1] + 0.014, hc[2]), 0.024, 0.026, 0.016, "led-red", "root", segs=7, rings=4)
    _add_ellipsoid(body, (hc[0], hc[1] - 0.014, hc[2]), 0.024, 0.024, 0.015, "led-red", "root", segs=7, rings=4)
    # 3. Gleaming Sign-gold coins, Spray-teal crystal & silver coins scattered in the nest!
    loot_bits = [
        (-0.085, 0.175, 0.024, "gold"),
        (-0.032, 0.195, 0.020, "silver"),
        (0.035, 0.190, 0.024, "gold"),
        (0.112, 0.168, 0.022, "led-teal"),
        (-0.148, 0.035, 0.024, "silver"),
        (0.165, 0.018, 0.026, "gold"),
        (0.010, -0.172, 0.025, "gold"),
    ]
    for lx, lz, rad, mat in loot_bits:
        _add_ellipsoid(body, (lx, PED_TOP + 0.048, lz), rad, rad * 0.65, rad, mat, "root", segs=6, rings=4)


def add_magpie_head_and_headset(body: Body) -> None:
    """Sleek black-and-iridescent-blue magpie head, sharp beak, expressive loud streamer eyes,
    and an OVERSIZED gaming headset with glowing LED rings and curved boom mic!"""
    y0 = PED_TOP
    # Sleek black magpie neck
    _add_loft(
        body,
        [_oval_ring(y0 + 0.995, 0.068, 0.064, 0.010, n=12), _oval_ring(y0 + 1.060, 0.058, 0.056, 0.014, n=12), _oval_ring(y0 + 1.120, 0.068, 0.068, 0.018, n=12)],
        "magpie-black",
        blend((y0 + 1.00, "chest"), (y0 + 1.05, "neck"), (y0 + 1.11, "head"), soft=0.025),
    )

    # Angular sleek magpie head
    head_rings = [
        _oval_ring(y0 + 1.115, 0.070, 0.076, 0.022, n=14),
        _oval_ring(y0 + 1.168, 0.090, 0.098, 0.022, n=14),
        _oval_ring(y0 + 1.225, 0.092, 0.100, 0.016, n=14),
        _oval_ring(y0 + 1.278, 0.078, 0.086, 0.008, n=14),
        _oval_ring(y0 + 1.312, 0.048, 0.054, 0.002, n=14),
    ]
    _add_loft(body, head_rings, "magpie-black", "head")

    # Iridescent blue crown feather crest swept sleekly back!
    _add_tube(body, [(0.0, y0 + 1.298, 0.045), (0.0, y0 + 1.326, -0.015), (0.0, y0 + 1.295, -0.095)], [0.032, 0.036, 0.014], "magpie-blue", "head", sides=7)

    # Long sharp charismatic magpie beak (slightly open shouting "SUBSCRIBE!")
    _add_tube(body, [(0.0, y0 + 1.192, 0.108), (0.0, y0 + 1.186, 0.178), (0.0, y0 + 1.174, 0.232)], [0.026, 0.016, 0.004], "beak", "head", sides=7)
    _add_tube(body, [(0.0, y0 + 1.166, 0.104), (0.0, y0 + 1.154, 0.165), (0.0, y0 + 1.148, 0.205)], [0.020, 0.012, 0.003], "beak", "head", sides=7)

    # Bright eager streamer eyes
    for sx in (1, -1):
        ex, ey, ez = sx * 0.050, y0 + 1.214, 0.096
        _add_ellipsoid(body, (ex, ey, ez), 0.021, 0.023, 0.014, "eyes", "head", segs=8, rings=5, tilt_y=-sx * 0.36)
        _add_ellipsoid(body, (ex + sx * 0.002, ey, ez + 0.010), 0.011, 0.012, 0.007, "pupils", "head", segs=7, rings=4, tilt_y=-sx * 0.36)
        _add_ellipsoid(body, (ex + sx * 0.005, ey + 0.006, ez + 0.014), 0.004, 0.004, 0.003, "eye-shine", "head", segs=5, rings=3)
        _add_tube(body, [(sx * 0.024, y0 + 1.240, 0.104), (sx * 0.052, y0 + 1.248, 0.098), (sx * 0.078, y0 + 1.238, 0.080)], [0.005, 0.0065, 0.0045], "magpie-blue", "head", sides=5)

    # === OVERSIZED GAMING STREAMER HEADSET + GLOWING LED RINGS + BOOM MIC (reaches HEIGHT = 1.62!) ===
    # Thick padded arch headband rising cleanly over crown to y = 1.62!
    band_pts = [
        (-0.118, y0 + 1.210, 0.012),
        (-0.125, y0 + 1.298, 0.012),
        (-0.078, y0 + 1.356, 0.010),
        (0.000, HEIGHT - 0.018, 0.008),
        (0.078, y0 + 1.356, 0.010),
        (0.125, y0 + 1.298, 0.012),
        (0.118, y0 + 1.210, 0.012),
    ]
    _add_tube(body, band_pts, [0.016, 0.018, 0.020, 0.022, 0.020, 0.018, 0.016], "headset", "head", sides=7)
    # Glowing Poster-red trim stripe along top of headset headband!
    _add_tube(body, [(-0.070, y0 + 1.364, 0.010), (0.0, HEIGHT - 0.008, 0.008), (0.070, y0 + 1.364, 0.010)], [0.010, 0.012, 0.010], "led-red", "head", sides=6)

    # Huge oversized gaming ear-cups with plush pads & glowing Spray-teal / Poster-red LED rings!
    for sx in (1, -1):
        cx = sx * 0.118
        cy = y0 + 1.212
        cz = 0.014
        # Soft inner ear cushion
        _add_tube(body, [(cx - sx * 0.024, cy, cz), (cx + sx * 0.004, cy, cz)], [0.056, 0.058], "headset-pad", "head", sides=10)
        # Chunky outer ear-cup shell
        _add_tube(body, [(cx + sx * 0.002, cy, cz), (cx + sx * 0.044, cy, cz)], [0.062, 0.050], "headset", "head", sides=10)
        # Glowing LED accent ring on outside of each ear cup!
        _add_tube(body, [(cx + sx * 0.042, cy, cz), (cx + sx * 0.049, cy, cz)], [0.036, 0.032], "led-red" if sx == 1 else "led-teal", "head", sides=10)

    # Curved flexible streamer boom microphone sweeping from left ear-cup right in front of his beak!
    mic_pts = [
        (0.138, y0 + 1.182, 0.032),
        (0.128, y0 + 1.158, 0.115),
        (0.082, y0 + 1.154, 0.185),
        (0.034, y0 + 1.160, 0.212),
    ]
    _add_tube(body, mic_pts, [0.007, 0.006, 0.006, 0.006], "headset", "head", sides=6)
    _add_ellipsoid(body, (0.026, y0 + 1.160, 0.218), 0.014, 0.016, 0.014, "headset-pad", "head", segs=7, rings=4)


def add_magpie_body_and_hoodie(body: Body) -> None:
    """Black-and-white magpie torso (gleaming white chest/belly, glossy black hood/back) wearing
    a dark casual streamer zip-hoodie worn open with Spray-teal drawstrings."""
    y0 = PED_TOP
    # Crisp white magpie belly & chest core
    torso_levels = [
        (y0 + 0.505, 0.118, 0.104, -0.008),
        (y0 + 0.650, 0.136, 0.118, -0.002),
        (y0 + 0.800, 0.144, 0.122, 0.004),
        (y0 + 0.945, 0.134, 0.112, 0.008),
        (y0 + 1.020, 0.078, 0.072, 0.010),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=14) for y, rx, rz, zo in torso_levels], "magpie-white", TORSO_SKIN)

    # Glossy black magpie bib across upper chest/collarbone (authentic magpie plumage marking!)
    bib_rings = [
        _oval_ring(y0 + 0.885, 0.142, 0.120, 0.007, n=14),
        _oval_ring(y0 + 0.960, 0.136, 0.114, 0.009, n=14),
        _oval_ring(y0 + 1.022, 0.080, 0.074, 0.010, n=14),
    ]
    _add_loft(body, bib_rings, "magpie-black", TORSO_SKIN)

    # Open dark streamer zip-hoodie over sides & back (open wide down front to show white magpie chest!)
    bm = body.bm
    h_levels = [
        (y0 + 0.525, 0.142, 0.124, -0.006, 38),
        (y0 + 0.675, 0.150, 0.130, -0.001, 34),
        (y0 + 0.825, 0.156, 0.132, 0.004, 34),
        (y0 + 0.955, 0.148, 0.122, 0.008, 38),
        (y0 + 1.025, 0.092, 0.084, 0.008, 44),
    ]
    n_arc = 12
    o_rows, i_rows = [], []
    thk = 0.010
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
    _assign_part_and_skin(body, hfaces, "hoodie", TORSO_SKIN, smooth=True)

    # Spray-teal streamer hoodie drawstrings + folded hood collar behind neck!
    for sx in (1, -1):
        _add_tube(body, [(sx * 0.056, y0 + 0.990, 0.088), (sx * 0.068, y0 + 0.875, 0.122), (sx * 0.072, y0 + 0.790, 0.126)], [0.006, 0.006, 0.007], "led-teal", TORSO_SKIN, sides=5)
    _add_tube(
        body,
        [(-0.085, y0 + 1.005, 0.030), (-0.095, y0 + 1.015, -0.055), (0.0, y0 + 1.005, -0.105), (0.095, y0 + 1.015, -0.055), (0.085, y0 + 1.005, 0.030)],
        [0.022, 0.028, 0.032, 0.028, 0.022],
        "hoodie",
        blend((y0 + 0.95, "chest"), (y0 + 1.03, "neck"), soft=0.03),
        sides=7,
    )


def add_wings_controller_legs_and_tail(body: Body) -> None:
    """Black-white-and-iridescent-blue magpie wings (holding a sleek game controller in right wing),
    long sweeping iridescent blue-black magpie tail, and dark magpie legs perched inside the loot nest."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # White magpie shoulder patch + hoodie upper sleeve
        _add_ellipsoid(body, tuple(sh), 0.050, 0.052, 0.048, "magpie-white", blend((0.0, "chest"), (0.04, u_arm)), segs=8, rings=5)
        _add_tube(body, [tuple(sh), tuple(el)], [0.046, 0.038], "hoodie", u_arm, sides=8)

        # Glossy iridescent-blue & black feathered wing forearm + primary wingtip feathers!
        palm = wr.lerp(ft, 0.45)
        _add_tube(body, [tuple(el), tuple(wr), tuple(palm)], [0.036, 0.026, 0.026], "magpie-blue", f_arm, sides=8)
        _add_ellipsoid(body, tuple(palm), 0.028, 0.024, 0.034, "magpie-black", hand_b, segs=7, rings=5)

        w_dir = (ft - wr).normalized()
        for dy_f, flen, mat_f in ((0.012, 0.088, "magpie-blue"), (0.0, 0.102, "magpie-black"), (-0.014, 0.085, "magpie-blue")):
            fb = palm + Vector((0, dy_f * 0.5, 0))
            _add_tube(body, [tuple(fb), tuple(fb + w_dir * flen + Vector((0, dy_f, 0)))], [0.012, 0.003], mat_f, hand_b, sides=5)

        # === WIRELESS STREAMER GAME CONTROLLER gripped in RIGHT wing (`side == "r"`)! ===
        if side == "r":
            gc = palm + Vector((0.025, 0.018, 0.038))
            _add_box(body, tuple(gc), 0.068, 0.032, 0.016, "headset", hand_b, yaw=0.28, pitch=-0.35)
            for s_grip in (-1, 1):
                _add_ellipsoid(body, tuple(gc + Vector((s_grip * 0.054, -0.022, 0.004))), 0.022, 0.034, 0.018, "headset", hand_b, segs=7, rings=4)
            # Glowing Spray-teal & Poster-red controller thumbsticks/buttons!
            _add_ellipsoid(body, tuple(gc + Vector((-0.026, 0.008, 0.018))), 0.010, 0.010, 0.008, "led-teal", hand_b, segs=6, rings=3)
            _add_ellipsoid(body, tuple(gc + Vector((0.028, 0.008, 0.018))), 0.010, 0.010, 0.008, "led-red", hand_b, segs=6, rings=3)

        # === MAGPIE LEGS & TALONS STANDING IN THE LOOT NEST ON PED_TOP ===
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        _add_tube(body, [tuple(hip + Vector((0, 0.03, 0))), tuple(knee)], [0.054, 0.036], "magpie-black", thigh_b, sides=7)
        _add_tube(body, [tuple(knee), tuple(ank)], [0.022, 0.016], "beak", shin_b, sides=7)

        for sp_x, tlen in ((-0.025, 0.088), (0.000, 0.102), (0.025, 0.088)):
            _add_tube(
                body,
                [(ank.x, ank.y - 0.010, ank.z), (ank.x + sp_x, PED_TOP + 0.006, ank.z + tlen)],
                [0.010, 0.004],
                "beak",
                foot_b,
                sides=5,
            )
        _add_tube(body, [(ank.x, ank.y - 0.008, ank.z), (ank.x, PED_TOP + 0.008, ank.z - 0.056)], [0.010, 0.004], "beak", foot_b, sides=5)

    # === LONG SWEEPING IRIDESCENT BLUE-BLACK MAGPIE TAIL (iconic magpie silhouette!) ===
    y0 = PED_TOP
    for tx, tz_len, mat_t in ((0.0, 0.345, "magpie-blue"), (0.030, 0.295, "magpie-black"), (-0.030, 0.295, "magpie-black")):
        pts = [
            (tx * 0.25, y0 + 0.545, -0.105),
            (tx * 0.60, y0 + 0.455, -0.105 - tz_len * 0.52),
            (tx, y0 + 0.375, -0.105 - tz_len),
        ]
        _add_tube(body, pts, [0.026, 0.022, 0.006], mat_t, "tail_1", sides=6)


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

    style = Style(stride=0.85, knee=0.88, waddle=4.5, head=(4.5, -5.0, 3.5))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="feed", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Pew-Die-Pie (#359), Online Trending gaming-streamer magpie.")
    build(args.out, args.previews)
