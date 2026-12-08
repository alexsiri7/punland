"""Gordon Ram-sey (#362), Online Feed food-critic ram: a stocky, barrel-chested ram with big
sweeping Catmull-Rom spiral curled ridged horns, messy spiky blonde-wool forelock crest,
furious V-furrowed brows, glaring hooded eyes and roaring scowl, crisp tailored double-breasted
white chef's jacket with black buttons and knotted Poster-red neckerchief, thigh-skinned white
chef's apron (zero leg clipping when seated or walking!) with a folded Spray-teal kitchen towel
over creased dark chef trousers, sculpted cloven kitchen clogs, pointing accusingly forward
with his right hand while brandishing a dished stainless-steel tasting spoon in his left.
About 1.56 m tall.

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
    "ram-nose": "#4A3F3A",     # dark slate-brown ram nose, nostrils & hoof trim
    "ram-wool": "#DFD8CA",     # fluffy warm-ivory fleece ruff & muscular forearms
    "blonde-wool": "#E3C58A",  # STYLE.md Sign gold: Gordon's iconic spiky blonde forelock crest
    "horn": "#B99E72",         # big ribbed spiral curled bighorn ram horns
    "horn-ring": "#8B714C",    # darker horn ridge rings
    "chef-white": "#EEEAE2",   # crisp double-breasted white chef's jacket
    "apron": "#E0DBD2",        # crisp slightly cooler white chef's apron
    "trim-dark": "#262832",    # dark charcoal jacket piping, buttons & chef trousers
    "neckerchief": "#C8483B",  # STYLE.md Poster red: knotted chef's neckerchief
    "towel": "#5FA39A",        # STYLE.md Spray teal: folded kitchen tea towel
    "steel": "#BCC2CC",        # stainless-steel chef's tasting spoon
    "hoof": "#222024",         # sturdy dark cloven ram hooves / kitchen clogs
    "mouth": "#7C2D2E",        # shouting furious open mouth ("IT'S RAW!")
    "eyes": "#F2EFE8",         # intense glaring sclera
    "pupils": "#15141C",       # fierce dark pupils
    "eye-shine": "#FFE3A0",    # STYLE.md Bulb: intense glaring catchlight
    "eyelids": "#B5A798",      # heavy furious angled ram upper eyelids (`face.ts`)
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
        (0.205, 1.150, 0.015),  # broad chef shoulder
        (0.275, 0.985, 0.115),  # muscular elbow
        (0.215, 1.045, 0.295),  # wrist thrust forward (pointing / brandishing!)
        (0.185, 1.065, 0.385),  # pointing fingertips!
    ),
    leg=(
        (0.105, 0.695, -0.005),  # stocky wide stance hip
        (0.112, 0.370, 0.018),   # knee
        (0.112, 0.095, -0.005),  # ankle
        (0.112, 0.018, 0.095),   # sturdy hooves/clogs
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
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    vert_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    n = len(vert_rings[0])
    buckets: dict[str, list[bmesh.types.BMFace]] = {}
    all_faces: list[bmesh.types.BMFace] = []
    for ri, (r0, r1) in enumerate(zip(vert_rings[:-1], vert_rings[1:])):
        p_name = row_parts.get(ri, part) if row_parts else part
        bkt = buckets.setdefault(p_name, [])
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                bkt.append(f)
                all_faces.append(f)
            except ValueError:
                pass
    if cap_bottom and len(vert_rings[0]) >= 3:
        try:
            f = bm.faces.new(list(reversed(vert_rings[0])))
            buckets.setdefault(row_parts.get(0, part) if row_parts else part, []).append(f)
            all_faces.append(f)
        except ValueError:
            pass
    if cap_top and len(vert_rings[-1]) >= 3:
        try:
            f = bm.faces.new(list(vert_rings[-1]))
            buckets.setdefault(row_parts.get(len(vert_rings) - 2, part) if row_parts else part, []).append(f)
            all_faces.append(f)
        except ValueError:
            pass
    if all_faces:
        bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    for p_name, fl in buckets.items():
        _assign_part_and_skin(body, fl, p_name, skin, smooth=smooth, recalc_normals=False)
    return all_faces


def _add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    rows, cols = len(outer_grid), len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            faces.append(bm.faces.new((vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c])))
            faces.append(bm.faces.new((vi[r][c + 1], vi[r][c], vi[r + 1][c], vi[r + 1][c + 1])))
    for c in range(cols - 1):
        faces.append(bm.faces.new((vo[0][c + 1], vo[0][c], vi[0][c], vi[0][c + 1])))
        faces.append(bm.faces.new((vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c])))
    for r in range(rows - 1):
        faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
        faces.append(bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1])))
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
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    sides = min(sides, 10)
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
        ra, rb = rad if isinstance(rad, tuple) else (rad, rad)
        ring_pts = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            p = pt + ra * math.cos(ang) * nrm + rb * math.sin(ang) * binrm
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
        row_parts=row_parts,
    )


def _catmull_rom(pts: Sequence[Point], samples: int = 2) -> list[Vector]:
    vs = [Vector(p) for p in pts]
    padded = [vs[0] + (vs[0] - vs[1])] + vs + [vs[-1] + (vs[-1] - vs[-2])]
    out: list[Vector] = []
    for i in range(len(vs) - 1):
        p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (
                (2.0 * p1) + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            ))
    out.append(vs[-1])
    return out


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
    n = min(n, 16)
    return [
        (
            x_off + rx * math.cos(2.0 * math.pi * i / n),
            y,
            z_off + rz * math.sin(2.0 * math.pi * i / n),
        )
        for i in range(n)
    ]


def add_ram_head_horns_and_scowl(body: Body) -> None:
    """Furious sculpted ram head with sweeping Catmull-Rom ribbed spiral bighorn horns,
    messy spiky Gordon Ramsay blonde wool forelock, deeply furrowed V-brows, glaring hooded
    eyes (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`, `mouth`), and roaring scowl."""
    # Thick woolly muscular ram neck
    _add_loft(
        body,
        [
            _oval_ring(1.200, 0.096, 0.090, 0.024, n=14),
            _oval_ring(1.270, 0.086, 0.084, 0.034, n=14),
            _oval_ring(1.340, 0.090, 0.094, 0.044, n=14),
        ],
        "ram-wool",
        blend((1.21, "chest"), (1.28, "neck"), (1.35, "head"), soft=0.03),
    )

    # Strong angular ram cranium with heavy brow ridge & wide jaw
    head_rings = [
        _oval_ring(1.320, 0.094, 0.110, 0.056, n=16),
        _oval_ring(1.375, 0.112, 0.130, 0.062, n=16),
        _oval_ring(1.435, 0.116, 0.132, 0.056, n=16),
        _oval_ring(1.488, 0.100, 0.112, 0.046, n=16),
        _oval_ring(1.528, 0.068, 0.078, 0.038, n=16),
    ]
    _add_loft(body, head_rings, "ram-face", "head")

    # Sculpted tapered ram snout (Roman-nosed bridge, strong jaw & roaring scowl!)
    snout_stations = [
        (0.125, 0.072, 1.440, 1.335),
        (0.178, 0.058, 1.432, 1.342),
        (0.222, 0.044, 1.422, 1.352),
        (0.252, 0.028, 1.410, 1.366),
    ]
    s_rings = []
    for z, hw, yt, yb in snout_stations:
        ym, ry = 0.5 * (yt + yb), 0.5 * (yt - yb)
        s_rings.append([(hw * math.cos(2 * math.pi * i / 12), ym + ry * math.sin(2 * math.pi * i / 12), z) for i in range(12)])
    _add_loft(body, s_rings, "ram-face", "head")

    # Sculpted dark ram nose pad with Y-cleft & flared nostrils
    body.hull(
        [
            (-0.032, 1.414, 0.244), (0.032, 1.414, 0.244),
            (-0.026, 1.408, 0.262), (0.026, 1.408, 0.262),
            (0.0, 1.416, 0.264), (0.0, 1.388, 0.256),
            (-0.016, 1.392, 0.250), (0.016, 1.392, 0.250),
        ],
        "ram-nose",
        "head",
    )
    # Roaring open mouth scowl (`mouth`) + sculpted upper teeth ridge + strong lower jaw chin!
    _add_ellipsoid(body, (0.0, 1.354, 0.232), 0.044, 0.020, 0.018, "mouth", "head", segs=8, rings=4, tilt_x=-0.10)
    _add_box(body, (0.0, 1.365, 0.244), 0.030, 0.0055, 0.005, "chef-white", "head")
    _add_ellipsoid(body, (0.0, 1.334, 0.214), 0.046, 0.016, 0.030, "ram-face", "head", segs=8, rings=4)

    # === GORDON RAMSAY'S ICONIC MESSY SPIKY BLONDE WOOL FORELOCK CREST (HEIGHT = 1.56!) ===
    # Base tousled blonde wool cap + layered swept-up textured chef hair spikes
    _add_ellipsoid(body, (0.0, 1.515, 0.056), 0.082, 0.028, 0.072, "blonde-wool", "head", segs=10, rings=5)
    hair_tufts = [
        ((0.000, 1.514, 0.098), (0.008, 1.544, 0.126), (0.014, HEIGHT, 0.136), 0.024),
        ((-0.036, 1.510, 0.088), (-0.054, 1.540, 0.114), (-0.064, 1.554, 0.122), 0.022),
        ((0.036, 1.510, 0.088), (0.056, 1.542, 0.114), (0.068, 1.555, 0.120), 0.022),
        ((-0.016, 1.522, 0.056), (-0.022, 1.552, 0.070), (-0.018, 1.558, 0.082), 0.024),
        ((0.022, 1.522, 0.052), (0.030, 1.550, 0.064), (0.034, 1.556, 0.076), 0.024),
        ((0.000, 1.520, 0.018), (0.002, 1.548, 0.006), (0.004, 1.550, -0.014), 0.026),
        ((-0.048, 1.510, 0.032), (-0.072, 1.534, 0.020), (-0.080, 1.536, 0.002), 0.020),
        ((0.048, 1.510, 0.032), (0.072, 1.534, 0.020), (0.080, 1.536, 0.002), 0.020),
    ]
    for p0, p1, p2, r0 in hair_tufts:
        _add_tube(body, [p0, p1, p2], [r0, r0 * 0.72, 0.006], "blonde-wool", "head", sides=6)

    # === BIG SMOOTH CATMULL-ROM RIBBED SPIRAL CURLED BIGHORN RAM HORNS! ===
    for sx in (1, -1):
        horn_ctrl = [
            (sx * 0.054, 1.494, 0.048),
            (sx * 0.132, 1.524, -0.004),
            (sx * 0.200, 1.490, -0.076),
            (sx * 0.232, 1.414, -0.084),
            (sx * 0.234, 1.332, -0.026),
            (sx * 0.214, 1.300, 0.068),
            (sx * 0.188, 1.336, 0.134),
            (sx * 0.180, 1.388, 0.148),
        ]
        h_pts = _catmull_rom(horn_ctrl, samples=2)
        n_h = len(h_pts)
        h_rads = []
        h_row_parts: dict[int, str] = {}
        for i in range(n_h):
            u = i / (n_h - 1)
            base_r = 0.045 * ((1.0 - 0.84 * u) ** 0.92)
            # Subtle sculpted bighorn horn corrugations!
            ridge = 1.08 if (1 <= i <= n_h - 4 and i % 2 == 1) else 0.96
            h_rads.append((base_r * ridge, base_r * ridge * 0.86))
            if 1 <= i <= n_h - 4 and i % 2 == 1:
                h_row_parts[i] = "horn-ring"
        _add_tube(body, [tuple(p) for p in h_pts], h_rads, "horn", "head", sides=8, smooth=False, row_parts=h_row_parts)

        # Sculpted cupped ram ears tucked neatly beneath horn roots
        _add_tube(
            body,
            [(sx * 0.095, 1.430, 0.026), (sx * 0.156, 1.412, 0.016), (sx * 0.184, 1.394, 0.026)],
            [(0.022, 0.012), (0.024, 0.012), (0.008, 0.005)],
            "ram-face",
            "head",
            sides=6,
        )

        # GLARING FURIOUS EYES WITH SCULPTED HOODED `eyelids` + `eye-shine` + DEEP V-BROWS!
        ex, ey, ez = sx * 0.058, 1.440, 0.162
        yaw = -sx * 0.28
        yaw_r = -yaw
        tx_v = Vector((math.cos(yaw_r), 0.0, -math.sin(yaw_r)))
        up_v = Vector((0.0, 1.0, 0.0))
        fwd_v = Vector((math.sin(yaw_r), 0.0, math.cos(yaw_r)))
        eye_c = Vector((ex, ey, ez))

        _add_ellipsoid(body, (ex, ey, ez), 0.021, 0.019, 0.013, "eyes", "head", segs=9, rings=5, tilt_y=yaw)
        _add_ellipsoid(body, (ex - sx * 0.002, ey - 0.001, ez + 0.009), 0.0095, 0.0095, 0.007, "pupils", "head", segs=7, rings=4)
        _add_ellipsoid(body, (ex - 0.005, ey + 0.004, ez + 0.0135), 0.0038, 0.0038, 0.0025, "eye-shine", "head", segs=5, rings=3)

        # Furious angled upper eyelid glaring down toward the nose bridge (`eyelids`!)
        lid_o, lid_i = [], []
        for rt in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in (-1.0, -0.5, 0.0, 0.5, 1.0):
                # Slopes angrily down toward inner eye (u*sx < 0)
                edge_y = 0.0075 - 0.0055 * (u * u) + 0.006 * (u * sx)
                top_y = 0.0220 - 0.0050 * (u * u)
                ly = edge_y + (top_y - edge_y) * rt
                lx = u * 0.023 * (1.0 - 0.12 * rt)
                r2 = (lx / 0.024) ** 2 + (ly / 0.023) ** 2
                lz = 0.0135 * math.sqrt(max(0.06, 1.0 - min(0.94, r2)))
                ro.append(tuple(eye_c + tx_v * lx + up_v * ly + fwd_v * (lz + 0.0030)))
                ri.append(tuple(eye_c + tx_v * lx + up_v * ly + fwd_v * (lz - 0.0020)))
            lid_o.append(ro)
            lid_i.append(ri)
        _add_solid_sheet(body, lid_o, lid_i, "eyelids", "head", smooth=True)

        # Steep furious V-eyebrow crashing down toward the nose bridge
        _add_tube(
            body,
            [(sx * 0.014, 1.452, 0.184), (sx * 0.056, 1.466, 0.174), (sx * 0.096, 1.480, 0.146)],
            [0.011, 0.012, 0.008],
            "brows",
            "head",
            sides=6,
            smooth=False,
        )
    # Classic Gordon Ramsay twin forehead anger wrinkles!
    _add_tube(body, [(-0.044, 1.484, 0.162), (0.0, 1.480, 0.172), (0.044, 1.484, 0.162)], [0.0045, 0.0055, 0.0045], "ram-nose", "head", sides=5)
    _add_tube(body, [(-0.032, 1.498, 0.152), (0.0, 1.495, 0.160), (0.032, 1.498, 0.152)], [0.004, 0.0045, 0.004], "ram-nose", "head", sides=5)


def _apron_skin(p: Vector) -> dict[str, float]:
    """Smart thigh-blended apron skinning: rigid to hips at waist, transitioning smoothly to
    follow the thighs right at the hip fold so legs sit cleanly under the apron in `sit` and `walk`!"""
    if p.y >= 0.770:
        return {"hips": 1.0}
    t_leg = min(1.0, max(0.0, (0.770 - p.y) / 0.080))
    if p.z < -0.04:
        t_leg *= 0.20
    if abs(p.x) < 0.025:
        w_h = 1.0 - t_leg
        return {"hips": w_h, "thigh_l": 0.5 * t_leg, "thigh_r": 0.5 * t_leg} if w_h > 0.01 else {"thigh_l": 0.5, "thigh_r": 0.5}
    th = "thigh_l" if p.x > 0 else "thigh_r"
    w_h = 1.0 - t_leg
    return {"hips": w_h, th: t_leg} if w_h > 0.01 else {th: 1.0}


def add_chefs_whites_and_apron(body: Body) -> None:
    """Athletic broad-shouldered double-breasted white chef's jacket (tapered waist, NOT a boxy
    slab!) with mandarin collar, Poster-red knotted neckerchief, twin rows of black chef buttons,
    thigh-blended bistro apron (zero clipping when seated!), folded Spray-teal kitchen towel,
    and fluffy ram tail."""
    # Athletic tapered double-breasted chef's whites (broad shoulders, muscular chest, tapered waist!)
    jacket_levels = [
        (0.730, 0.184, 0.150, -0.004),
        (0.845, 0.176, 0.146, 0.000),   # tailored waist under apron tie
        (0.955, 0.194, 0.158, 0.008),   # expanding ribcage
        (1.065, 0.214, 0.166, 0.015),   # broad barrel chest
        (1.160, 0.216, 0.160, 0.018),   # powerful chef shoulders
        (1.228, 0.132, 0.114, 0.025),   # collar neckline
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=16) for y, rx, rz, zo in jacket_levels], "chef-white", TORSO_SKIN)

    # Crisp mandarin chef collar + Poster-red knotted neckerchief
    _add_loft(
        body,
        [_oval_ring(1.222, 0.110, 0.102, 0.028, n=16), _oval_ring(1.275, 0.100, 0.094, 0.032, n=16)],
        "chef-white",
        blend((1.21, "chest"), (1.28, "neck"), soft=0.03),
    )
    _add_loft(
        body,
        [_oval_ring(1.220, 0.115, 0.107, 0.030, n=16), _oval_ring(1.258, 0.111, 0.104, 0.033, n=16)],
        "neckerchief",
        blend((1.21, "chest"), (1.28, "neck"), soft=0.03),
    )
    _add_ellipsoid(body, (0.0, 1.228, 0.142), 0.025, 0.023, 0.019, "neckerchief", "chest", segs=7, rings=4)
    for sx in (-1, 1):
        _add_tube(
            body,
            [(sx * 0.012, 1.218, 0.146), (sx * 0.024, 1.178, 0.174), (sx * 0.034, 1.142, 0.180)],
            [(0.015, 0.008), (0.014, 0.007), (0.007, 0.004)],
            "neckerchief",
            "chest",
            sides=5,
            smooth=False,
        )

    # Double-breasted front lapel piping + TWO NEAT VERTICAL ROWS OF BLACK CHEF BUTTONS!
    _add_tube(body, [(0.056, 1.215, 0.140), (0.058, 1.065, 0.180), (0.054, 0.855, 0.148)], [0.0055, 0.0055, 0.0055], "trim-dark", TORSO_SKIN, sides=5, smooth=False)
    for by, bz in ((1.158, 0.172), (1.084, 0.180), (1.008, 0.172), (0.930, 0.160)):
        for bx in (-0.044, 0.044):
            _add_ellipsoid(body, (bx, by, bz), 0.010, 0.010, 0.007, "trim-dark", TORSO_SKIN, segs=6, rings=4, smooth=False)

    # Crisp white chef's bistro half-apron with THIGH-BLENDED SKINNING (drapes over lap in sit!)
    apron_levels = [
        (0.610, 0.194, 0.166, 0.004),
        (0.665, 0.192, 0.164, 0.002),
        (0.720, 0.190, 0.160, 0.000),
        (0.780, 0.186, 0.155, 0.000),
        (0.840, 0.184, 0.152, 0.001),
    ]
    _add_loft(body, [_oval_ring(y, rx, rz, zo, n=16) for y, rx, rz, zo in apron_levels], "apron", _apron_skin)
    # Dark waist apron tie band + knotted strings at back
    _add_loft(
        body,
        [_oval_ring(0.828, 0.190, 0.158, 0.001, n=16), _oval_ring(0.858, 0.190, 0.158, 0.001, n=16)],
        "trim-dark",
        TORSO_SKIN,
        smooth=False,
    )

    # Folded Spray-teal kitchen tea towel with realistic layered hang tucked cleanly on left hip!
    for layer_off, h_t, z_t in ((0.0, 0.108, 0.048), (0.010, 0.092, 0.056)):
        _add_box(body, (0.186 + layer_off, 0.728, z_t), 0.011, h_t, 0.048, "towel", _apron_skin, yaw=0.22, roll=-0.05)

    # Fluffy tufted ram tail poking neatly behind apron
    _add_tube(body, [(0.0, 0.735, -0.145), (0.0, 0.695, -0.218), (0.0, 0.678, -0.258)], [0.042, 0.046, 0.020], "ram-wool", "tail_1", sides=8)


def add_pointing_arms_spoon_and_legs(body: Body) -> None:
    """Rolled-up chef sleeves with turned cuffs, muscular woolly forearms, sculpted ram hands
    (accusingly pointing right hand with curled fist + left hand gripping a dished stainless-steel
    tasting spoon), tailored dark chef trousers, and sculpted cloven kitchen clogs grounded at y=0."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"
        arm_skin = blend((0.0, hand_b), (wr.y, f_arm), (el.y, u_arm), (sh.y + 0.02, "chest"), axis=1, soft=0.04)

        # Crisp white rolled-up chef jacket upper sleeve + turned-back double cuff
        _add_ellipsoid(body, tuple(sh), 0.068, 0.066, 0.064, "chef-white", blend((sh.y - 0.03, u_arm), (sh.y + 0.02, "chest"), soft=0.03), segs=10, rings=5)
        _add_tube(body, [tuple(sh), tuple(sh.lerp(el, 0.5)), tuple(el)], [0.062, 0.057, 0.056], "chef-white", arm_skin, sides=10, smooth=False)
        cuff_p = el.lerp(wr, 0.18)
        _add_tube(body, [tuple(el), tuple(el.lerp(cuff_p, 0.5)), tuple(cuff_p)], [0.061, 0.063, 0.060], "apron", arm_skin, sides=10, smooth=False)

        # Muscular woolly ram forearm tapering into wrist
        _add_tube(body, [tuple(cuff_p), tuple(el.lerp(wr, 0.60)), tuple(wr)], [0.048, 0.042, 0.035], "ram-wool", arm_skin, sides=8)

        # Sculpted ram hand with distinct knuckles, thumb & fingers (NO floating dots!)
        h_dir = (ft - wr).normalized()
        up_h = Vector((0.0, 1.0, 0.0))
        side_h = h_dir.cross(up_h).normalized()
        up_h = side_h.cross(h_dir).normalized()

        palm = wr + h_dir * 0.036
        _add_tube(body, [tuple(wr), tuple(palm), tuple(palm + h_dir * 0.024)], [(0.032, 0.026), (0.038, 0.030), (0.034, 0.026)], "ram-face", hand_b, sides=8)

        if side == "r":
            # === ACCUSINGLY POINTING RIGHT HAND (curled fist + sharp pointing index finger!) ===
            # Extended accusing index finger + dark hoof-nail tip (attached cleanly!)
            idx0 = palm + h_dir * 0.024 - side_h * 0.012 + up_h * 0.010
            idx1 = idx0 + h_dir * 0.052
            idx2 = idx1 + h_dir * 0.038
            _add_tube(body, [tuple(idx0), tuple(idx1), tuple(idx2)], [0.013, 0.011, 0.008], "ram-face", hand_b, sides=6, row_parts={1: "ram-nose"})
            # 3 curled fist fingers underneath
            for lat in (0.002, 0.014, 0.024):
                c0 = palm + h_dir * 0.022 + side_h * lat - up_h * 0.006
                c1 = c0 + h_dir * 0.022 - up_h * 0.016
                c2 = c1 - h_dir * 0.010 - up_h * 0.014
                _add_tube(body, [tuple(c0), tuple(c1), tuple(c2)], [0.011, 0.010, 0.008], "ram-face", hand_b, sides=5)
            # Thumb tucked firmly against side of fist
            th0 = palm + h_dir * 0.008 - side_h * 0.028 + up_h * 0.012
            th1 = th0 + h_dir * 0.026 - side_h * 0.004 + up_h * 0.006
            _add_tube(body, [tuple(th0), tuple(th1)], [0.012, 0.009], "ram-face", hand_b, sides=5)
        else:
            # === LEFT HAND GRIPPING A DISHED STAINLESS-STEEL CHEF'S TASTING SPOON! ===
            # 4 curled gripping fingers + thumb wrapping cleanly around the spoon shaft
            for lat in (-0.016, -0.005, 0.006, 0.017):
                c0 = palm + h_dir * 0.022 + side_h * lat
                c1 = c0 + h_dir * 0.026 - up_h * 0.014
                c2 = c1 - h_dir * 0.008 - up_h * 0.016
                _add_tube(body, [tuple(c0), tuple(c1), tuple(c2)], [0.010, 0.009, 0.007], "ram-face", hand_b, sides=5)
            th0 = palm + h_dir * 0.006 - side_h * 0.026 + up_h * 0.012
            th1 = th0 + h_dir * 0.024 + side_h * 0.006 + up_h * 0.004
            _add_tube(body, [tuple(th0), tuple(th1)], [0.011, 0.009], "ram-face", hand_b, sides=5)

            # Stainless-steel chef's tasting spoon (tapered handle + contoured oval spoon bowl)
            sp_grip = palm + h_dir * 0.024 - up_h * 0.006
            sp_bot = sp_grip + Vector((0.004, -0.070, -0.012))
            sp_neck = sp_grip + Vector((-0.020, 0.195, 0.056))
            _add_tube(body, [tuple(sp_bot), tuple(sp_grip), tuple(sp_neck)], [(0.009, 0.005), (0.007, 0.004), (0.006, 0.0035)], "steel", hand_b, sides=6, smooth=False)
            _add_ellipsoid(body, tuple(sp_neck + Vector((-0.005, 0.042, 0.012))), 0.030, 0.048, 0.011, "steel", hand_b, segs=10, rings=5, tilt_x=0.26)

        # === STOCKY DARK CHEF TROUSERS & SCULPTED CLOVEN KITCHEN CLOGS ===
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"
        leg_skin = blend((0.0, foot_b), (ank.y + 0.02, shin_b), (knee.y, thigh_b), (hip.y + 0.02, "hips"), axis=1, soft=0.05)

        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.04, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee), tuple(knee.lerp(ank, 0.5)), (ank.x, 0.068, ank.z)],
            [0.086, 0.074, 0.064, 0.058, 0.054],
            "trim-dark",
            leg_skin,
            sides=10,
        )

        # Sculpted non-slip kitchen clogs / cloven ram hooves firmly grounded at y = 0.000!
        fx = ank.x
        sh_segs = 10
        # Non-slip thick rubber outsole + heel step (y=0..0.022)
        sole_stations = [
            (0.000, 0.056, 0.140, -0.058),
            (0.014, 0.058, 0.142, -0.060),
            (0.024, 0.056, 0.138, -0.058),
        ]
        sole_rings = []
        for y, w, fz, bz in sole_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            sole_rings.append([
                (fx + w * (0.94 + 0.06 * math.cos(2 * math.pi * i / sh_segs)) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, sole_rings, "ram-nose", foot_b, smooth=False)

        # Contoured chef clog upper with rounded protective toe & subtle cloven cleft!
        clog_stations = [
            (0.022, 0.054, 0.136, -0.055),
            (0.044, 0.054, 0.132, -0.056),
            (0.068, 0.050, 0.104, -0.052),
            (0.088, 0.046, 0.060, -0.044),
        ]
        clog_rings = []
        for y, w, fz, bz in clog_stations:
            cz, rz = 0.5 * (fz + bz), 0.5 * (fz - bz)
            clog_rings.append([
                (fx + w * (0.94 + 0.06 * math.cos(2 * math.pi * i / sh_segs)) * math.sin(2 * math.pi * i / sh_segs), y, cz + rz * math.cos(2 * math.pi * i / sh_segs))
                for i in range(sh_segs)
            ])
        _add_loft(body, clog_rings, "hoof", foot_b)
        # Subtle cloven hoof seam on front toe
        _add_tube(body, [(fx, 0.022, 0.138), (fx, 0.052, 0.130)], [0.004, 0.0035], "ram-nose", foot_b, sides=4, smooth=False)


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
