"""The beetroot cop on duty at Punland Coach Station: a plump crimson beetroot of a body that is
also his head, a tuft of veined beetroot leaves bursting through the top of a British custodian
police helmet, expressive earnest eyes and a lush bobby's walrus moustache, organic stalk arms and
legs, crisp white policeman's gloves, chunky boots, a utility belt with brass buckle, a gold star
badge on chest and helmet, and a wooden truncheon holstered at his hip. The opening's reference art
(docs/design/rooms/opening.svg, `#cop`) is the visual anchor. About 1.2 m to the tips of the leaves.

    blender -b --factory-startup --python art/blender/cop.py -- \\
        --out frontend/public/models/characters/cop.glb \\
        [--previews docs/screenshots/blender/cop]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror

# Palette from docs/design/STYLE.md, frontend/src/presentation/theme.ts, and opening.svg `#cop`.
COLOURS = {
    "beetroot": "#C8483B",       # STYLE.md Poster red: plump beetroot body & taproot (opening.svg)
    "beetroot-deep": "#A23A30",  # opening.svg shade: leaf midribs, eyelids, organic root accents
    "leaves": "#3E5E44",         # STYLE.md Leaf: broad lush beetroot crown leaves
    "stalks": "#2F4A36",         # STYLE.md Stem: stalk limbs & darker backing leaves
    "helmet": "#2E3A52",         # STYLE.md Dusk blue: classic custodian police helmet dome
    "helmet-trim": "#26304A",    # opening.svg: helmet visor brim, band, comb, badge recess, belt
    "badge": "#E3C58A",          # STYLE.md Sign gold: crisp 5-pointed star badges & buckle frame
    "brass": "#C99A54",          # STYLE.md Lamp amber: badge backing rim, rosettes, crown rose
    "belt-dark": "#1C1D22",      # STYLE.md UI ground: recessed buckle leather, soles, chinstrap
    "truncheon": "#6E4628",      # STYLE.md Guitar shade: turned oak police truncheon
    "truncheon-grip": "#4A3A30", # opening.svg wood: ribbed truncheon handle
    "gloves": "#E8E4DC",         # STYLE.md UI text: crisp warm white bobby gloves
    "glove-cuff": "#D9CDB4",     # STYLE.md Flyer paper: tailored glove cuff contrast
    "boots": "#26262C",          # STYLE.md Jeans: polished dark charcoal police boots
    "boot-trim": "#3A3C46",      # STYLE.md Slot edge: subtle rolled boot collar & lace trim
    "eyes": "#F4EFE6",           # warm off-white sclera (consistent with cast)
    "pupils": "#16161A",         # dark ink pupils
    "eye-shine": "#FFE3A0",      # STYLE.md Bulb: warm upper-left eye catchlight
    "eyelids": "#A23A30",        # face.ts: upper lids matching beetroot-deep
    "brows": "#2A1C1A",          # face.ts: earnest bobby brows
    "mouth": "#2A1C1A",          # face.ts: tucked smile beneath the walrus moustache
    "mouth-inside": "#16161A",   # face.ts: dark open-mouth cavity under the moustache
    "moustache": "#2A1C1A",      # STYLE.md Ink: lush walrus moustache
}

#: Metres, to the tips of the leaves; the registry's `height` for character/cop.
HEIGHT = 1.2

# The bulb is body and head at once: the neck and head bones sit beneath the helmet so the face,
# helmet and crown leaves nod cleanly together in idle and talk.
BIPED = Biped(
    spine=(
        (0.0, 0.33, 0.0),    # hips
        (0.0, 0.47, 0.0),    # spine
        (0.0, 0.61, 0.0),    # chest
        (0.0, 0.77, 0.0),    # neck
        (0.0, 0.83, 0.0),    # head
        (0.0, HEIGHT, 0.0),  # crown (top of leaves)
    ),
    arm=(
        (0.212, 0.635, 0.004),  # shoulder nestled into bulb flank
        (0.280, 0.525, 0.014),  # elbow relaxed slightly out
        (0.298, 0.425, 0.044),  # wrist gently forward
        (0.302, 0.345, 0.064),  # gloved fingertip
    ),
    leg=(
        (0.084, 0.332, 0.0),    # hip
        (0.084, 0.192, 0.014),  # knee
        (0.084, 0.065, -0.004), # ankle
        (0.084, 0.0, 0.115),    # toe
    ),
    back=(0.0, 0.62, -0.22),
    hand=(0.300, 0.382, 0.054),
)

#: Unified seamless beetroot profile from curving taproot tip all the way up inside the helmet:
#: (y, half_width_x, front_z, back_z, center_x_offset).
#: Single continuous loft gives ZERO seam between taproot and bulb!
BULB_PROFILE = [
    (0.180, 0.0045, -0.018, -0.026, 0.011),  # delicate curving taproot tip
    (0.204, 0.0115, -0.006, -0.029, 0.013),  # taproot lower curve
    (0.232, 0.0215, 0.012, -0.032, 0.008),   # taproot mid taper
    (0.264, 0.038, 0.035, -0.041, 0.002),    # smooth root-neck flare
    (0.298, 0.092, 0.086, -0.084, 0.0),      # crisp turnip lower flare
    (0.338, 0.150, 0.138, -0.132, 0.0),      # sweeping lower beetroot curve
    (0.388, 0.194, 0.178, -0.168, 0.0),      # plump lower hip swell
    (0.440, 0.218, 0.200, -0.186, 0.0),      # rounded belly under belt
    (0.476, 0.217, 0.202, -0.188, 0.0),      # just below belt
    (0.502, 0.212, 0.200, -0.184, 0.0),      # gentle tailored belt cinch
    (0.542, 0.226, 0.213, -0.194, 0.0),      # puffing proudly above belt
    (0.605, 0.238, 0.228, -0.202, 0.0),      # broadest proud constable chest
    (0.672, 0.232, 0.222, -0.198, 0.0),      # plump round cheeks & moustache plane
    (0.738, 0.216, 0.208, -0.186, 0.0),      # full readable eye plane
    (0.798, 0.194, 0.186, -0.168, 0.0),      # fuller brow & temples under helmet visor
    (0.848, 0.166, 0.160, -0.148, 0.0),      # tucked neatly under helmet brim
    (0.905, 0.124, 0.120, -0.114, 0.0),      # upper crown inside helmet
    (0.950, 0.068, 0.066, -0.064, 0.0),      # bulb apex inside helmet
]

#: Smooth bulb skin: hips -> spine -> chest -> neck -> head, continuous with no seam.
BULB_SKIN = blend(
    (0.0, "hips"),
    (0.47, "spine"),
    (0.61, "chest"),
    (0.77, "neck"),
    (0.83, "head"),
    soft=0.065,
)


def rigid_skin_at(skin: Skin, point: Point) -> Skin:
    """Evaluates `skin` once at `point` so a rigid metal/wood/leather prop moves smoothly with
    the body at its attachment point without squashing or bending like rubber during crouches."""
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
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth closed tube through `rings` (each ring having equal length `n >= 3`)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []

    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                pass

    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)


def add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = True,
    close_u: bool = False,
    row_parts: dict[int, str] | None = None,
    sharp_rim: bool = True,
    include_inner: bool = True,
) -> list[bmesh.types.BMFace]:
    """Builds a solid shell between outer and inner (rows x cols) grids with zero orphan vertices."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    # Allocate inner vertices lazily so `include_inner=False` never leaves orphan unskinned verts!
    vi: list[list[bmesh.types.BMVert | None]] = [[None] * cols for _ in range(rows)]

    def get_vi(r: int, c: int) -> bmesh.types.BMVert:
        v = vi[r][c]
        if v is None:
            v = bm.verts.new(blender(inner_grid[r][c]))
            vi[r][c] = v
        return v

    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        band_part = row_parts.get(r, part) if row_parts else part
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            faces.append(fo)
            if band_part != part:
                face_band.append((fo, band_part))
            if include_inner:
                fi = bm.faces.new(
                    (get_vi(r, cn), get_vi(r, c), get_vi(r + 1, c), get_vi(r + 1, cn))
                )
                faces.append(fi)
                if band_part != part:
                    face_band.append((fi, band_part))

    top_part = row_parts.get(0, part) if row_parts else part
    bot_part = row_parts.get(rows - 2, part) if row_parts else part
    for c in range(u_range):
        cn = (c + 1) % cols
        ft = bm.faces.new((vo[0][cn], vo[0][c], get_vi(0, c), get_vi(0, cn)))
        fb = bm.faces.new((vo[-1][c], vo[-1][cn], get_vi(rows - 1, cn), get_vi(rows - 1, c)))
        rim_faces.extend((ft, fb))
        if top_part != part:
            face_band.append((ft, top_part))
        if bot_part != part:
            face_band.append((fb, bot_part))

    if not close_u:
        for r in range(rows - 1):
            band_part = row_parts.get(r, part) if row_parts else part
            fl = bm.faces.new((vo[r][0], vo[r + 1][0], get_vi(r + 1, 0), get_vi(r, 0)))
            fr = bm.faces.new(
                (vo[r + 1][-1], vo[r][-1], get_vi(r, cols - 1), get_vi(r + 1, cols - 1))
            )
            rim_faces.extend((fl, fr))
            if band_part != part:
                face_band.append((fl, band_part))
                face_band.append((fr, band_part))

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_band:
        f.material_index = _ensure_slot(body, bpart)
    if sharp_rim:
        for f in rim_faces:
            f.smooth = False
    return all_faces


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 8,
    v_segs: int = 4,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Smooth oriented ellipsoid."""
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
        cap_start=True,
        cap_end=True,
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
    pole_start: Point | None = None,
    pole_end: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth (optionally elliptical) tube along a 3D polyline `spine`."""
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
            ref = hint if abs(t_vec.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = (ref - t_vec * ref.dot(t_vec)).normalized()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-5:
                n_vec = Vector((1.0, 0.0, 0.0))
            n_vec.normalize()
        prev_n = n_vec
        b_vec = t_vec.cross(n_vec).normalized()

        r = radii[i]
        rn, rb = (r, r) if isinstance(r, (int, float)) else r
        rings.append([
            tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        pole_start=pole_start,
        pole_end=pole_end,
        smooth=smooth,
    )


def add_star_prism(
    body: Body,
    center: Point,
    normal: Point,
    up_hint: Point,
    outer_r: float,
    inner_r: float,
    depth: float,
    part: str,
    skin: Skin | None,
    *,
    points: int = 5,
    bevel: float = 0.0022,
) -> list[bmesh.types.BMFace]:
    """Sculpts a crisp 3D beveled multi-pointed star emblem standing `depth` proud along `normal`."""
    c = Vector(center)
    n_vec = Vector(normal).normalized()
    u_raw = Vector(up_hint)
    u_vec = (u_raw - n_vec * u_raw.dot(n_vec)).normalized()
    r_vec = u_vec.cross(n_vec).normalized()

    bm = body.bm
    total_v = points * 2
    back_ring = []
    front_ring = []
    front_center = bm.verts.new(blender(tuple(c + n_vec * (depth + bevel))))

    for i in range(total_v):
        ang = math.pi / 2 + math.pi * i / points
        rad = outer_r if i % 2 == 0 else inner_r
        lx = rad * math.cos(ang)
        ly = rad * math.sin(ang)
        base_p = c + r_vec * lx + u_vec * ly
        back_ring.append(bm.verts.new(blender(tuple(base_p - n_vec * 0.003))))
        front_ring.append(bm.verts.new(blender(tuple(base_p + n_vec * depth))))

    faces: list[bmesh.types.BMFace] = []
    for i in range(total_v):
        j = (i + 1) % total_v
        faces.append(bm.faces.new((back_ring[i], back_ring[j], front_ring[j], front_ring[i])))
        faces.append(bm.faces.new((front_ring[i], front_ring[j], front_center)))

    return _assign_part_and_skin(body, faces, part, skin, smooth=False, recalc_normals=True)


def add_beveled_polygon(
    body: Body,
    center: Point,
    normal: Point,
    up_hint: Point,
    outline_2d: Sequence[tuple[float, float]],
    depth: float,
    part: str,
    skin: Skin | None,
    *,
    back_embed: float = 0.005,
    inset: float = 0.88,
    cap_back: bool = False,
) -> list[bmesh.types.BMFace]:
    """Extrudes a crisp beveled 3D shield/plaque from 2D points `(x, y)` on a local surface plane."""
    c = Vector(center)
    n_vec = Vector(normal).normalized()
    u_raw = Vector(up_hint)
    u_vec = (u_raw - n_vec * u_raw.dot(n_vec)).normalized()
    r_vec = u_vec.cross(n_vec).normalized()

    bm = body.bm
    n = len(outline_2d)
    v_back = [
        bm.verts.new(blender(tuple(c + r_vec * x + u_vec * y - n_vec * back_embed)))
        for x, y in outline_2d
    ]
    v_mid = [
        bm.verts.new(blender(tuple(c + r_vec * x + u_vec * y + n_vec * (depth * 0.72))))
        for x, y in outline_2d
    ]
    v_front = [
        bm.verts.new(
            blender(tuple(c + r_vec * (x * inset) + u_vec * (y * inset) + n_vec * depth))
        )
        for x, y in outline_2d
    ]
    fc = bm.verts.new(blender(tuple(c + n_vec * (depth + 0.0008))))
    bc = bm.verts.new(blender(tuple(c - n_vec * back_embed))) if cap_back else None

    faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v_back[i], v_back[j], v_mid[j], v_mid[i])))
        faces.append(bm.faces.new((v_mid[i], v_mid[j], v_front[j], v_front[i])))
        faces.append(bm.faces.new((v_front[i], v_front[j], fc)))
        if bc is not None:
            faces.append(bm.faces.new((v_back[j], v_back[i], bc)))

    return _assign_part_and_skin(body, faces, part, skin, smooth=False, recalc_normals=True)


def add_beveled_frame(
    body: Body,
    center: Point,
    outer_w: float,
    outer_h: float,
    inner_w: float,
    inner_h: float,
    depth: float,
    curve_r: float,
    part: str,
    skin: Skin | None,
    chamfer: float = 0.007,
) -> list[bmesh.types.BMFace]:
    """Builds a solid curved-in-X, straight-in-Y chamfered brass buckle frame facing +Z cleanly."""
    cx, cy, cz = center
    bm = body.bm

    def pt(x: float, y: float, z_off: float) -> Vector:
        bend = curve_r - math.sqrt(max(0.01, curve_r * curve_r - x * x))
        return blender((cx + x, cy + y, cz + z_off - bend))

    ox, oy = outer_w, outer_h
    ix, iy = inner_w, inner_h
    ch = chamfer
    ci = chamfer * 0.55
    outer_pts = [
        (-ox + ch, -oy), (ox - ch, -oy), (ox, -oy + ch), (ox, oy - ch),
        (ox - ch, oy), (-ox + ch, oy), (-ox, oy - ch), (-ox, -oy + ch),
    ]
    inner_pts = [
        (-ix + ci, -iy), (ix - ci, -iy), (ix, -iy + ci), (ix, iy - ci),
        (ix - ci, iy), (-ix + ci, iy), (-ix, iy - ci), (-ix, -iy + ci),
    ]

    vo_b = [bm.verts.new(pt(x, y, -0.008)) for x, y in outer_pts]
    vo_f = [bm.verts.new(pt(x, y, depth)) for x, y in outer_pts]
    vi_b = [bm.verts.new(pt(x, y, -0.004)) for x, y in inner_pts]
    vi_f = [bm.verts.new(pt(x, y, depth)) for x, y in inner_pts]

    n = len(outer_pts)
    faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((vo_f[i], vo_f[j], vi_f[j], vi_f[i])))
        faces.append(bm.faces.new((vo_b[i], vo_b[j], vo_f[j], vo_f[i])))
        faces.append(bm.faces.new((vi_f[i], vi_f[j], vi_b[j], vi_b[i])))

    return _assign_part_and_skin(body, faces, part, skin, smooth=False, recalc_normals=True)


def sample_bulb_profile(y: float) -> tuple[float, float, float, float]:
    """Smoothly interpolates (half_width_x, front_z, back_z, cx_offset) along the beetroot bulb."""
    if y <= BULB_PROFILE[0][0]:
        _, w, fz, bz, cx = BULB_PROFILE[0]
        return w, fz, bz, cx
    if y >= BULB_PROFILE[-1][0]:
        _, w, fz, bz, cx = BULB_PROFILE[-1]
        return w, fz, bz, cx
    for (y0, w0, f0, b0, c0), (y1, w1, f1, b1, c1) in zip(
        BULB_PROFILE, BULB_PROFILE[1:], strict=False
    ):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t)
            return (
                w0 + (w1 - w0) * t,
                f0 + (f1 - f0) * t,
                b0 + (b1 - b0) * t,
                c0 + (c1 - c0) * t,
            )
    _, w, fz, bz, cx = BULB_PROFILE[-1]
    return w, fz, bz, cx


def bulb_surface(y: float, angle_from_front: float, offset: float = 0.0) -> Point:
    """Point on the beetroot bulb at height `y` and azimuth `angle_from_front`
    (0 = front +Z, +pi/2 = left +X, -pi/2 = right -X, pi = back -Z)."""
    w, fz, bz, cx = sample_bulb_profile(y)
    cz = 0.5 * (fz + bz)
    rz = 0.5 * (fz - bz)
    s = math.sin(angle_from_front)
    c = math.cos(angle_from_front)
    return (cx + (w + offset) * s, y, cz + (rz + offset) * c)


def bulb_normal(y: float, angle_from_front: float) -> Point:
    """Approximate outward surface normal on the beetroot bulb at `(y, angle_from_front)`."""
    eps_y = 0.008
    eps_a = 0.03
    p_u1 = Vector(bulb_surface(y, angle_from_front + eps_a))
    p_u0 = Vector(bulb_surface(y, angle_from_front - eps_a))
    p_v1 = Vector(bulb_surface(min(BULB_PROFILE[-1][0], y + eps_y), angle_from_front))
    p_v0 = Vector(bulb_surface(max(BULB_PROFILE[0][0], y - eps_y), angle_from_front))
    tu = p_u1 - p_u0
    tv = p_v1 - p_v0
    n = tu.cross(tv)
    if n.length < 1e-6:
        return (math.sin(angle_from_front), 0.0, math.cos(angle_from_front))
    n.normalize()
    out_hint = Vector((math.sin(angle_from_front), 0.0, math.cos(angle_from_front)))
    if n.dot(out_hint) < 0:
        n = -n
    return tuple(n)


# ---------------------------------------------------------------------------
# Character parts
# ---------------------------------------------------------------------------


def build_body(body: Body) -> None:
    beetroot_bulb(body)
    face(body)
    uniform(body)
    helmet(body)
    leaves(body)
    for side, x in SIDES.items():
        arm(body, side, x)
        leg(body, side, x)


def beetroot_bulb(body: Body) -> None:
    """Single seamless continuous crimson beetroot loft from the gently-curving taproot tip up
    through the plump turnip belly, subtle root-skin ridges, waist cinch, proud constable chest,
    and cheeks into the custodian helmet — ZERO seam anywhere on the beetroot body!"""
    segs = 18
    rings = []
    for y, _, _, _, _ in BULB_PROFILE:
        # Subtle organic vertical beetroot skin ridges on the flanks & back (clean on front face/chest)
        env = max(0.0, math.sin(math.pi * max(0.0, min(1.0, (y - 0.28) / 0.56))))
        row = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            front_mask = 1.0 - max(0.0, math.cos(ang)) ** 1.5
            ridge = 0.0024 * env * front_mask * math.cos(6.0 * ang)
            row.append(bulb_surface(y, ang, offset=ridge))
        rings.append(row)
    add_loft(
        body,
        rings,
        "beetroot",
        BULB_SKIN,
        cap_start=True,
        cap_end=False,
        pole_start=(0.008, 0.168, -0.023),
        smooth=True,
    )


def face(body: Body) -> None:
    """Earnest, proud, slightly pompous yet warm British bobby expression: neatly nestled 3D eyes
    with warm catchlights, calm dignified upper lids, proud gently-arched thick brows, cute round
    beetroot nose, and a lush fused walrus moustache with classic upturned bobby tips."""
    for x in SIDES.values():
        ang = x * math.radians(17.5)
        ey = 0.754
        surf = Vector(bulb_surface(ey, ang, offset=-0.0045))
        fwd = Vector(bulb_normal(ey, ang)).normalized()
        up = Vector((0.0, 1.0, 0.0))
        up = (up - fwd * up.dot(fwd)).normalized()
        tx = up.cross(fwd).normalized()  # points toward +X (cop's left)
        yaw_deg = math.degrees(math.atan2(fwd.x, fwd.z))
        pitch_deg = -math.degrees(math.asin(max(-1.0, min(1.0, fwd.y))))

        eye_c = surf + fwd * 0.001
        add_ellipsoid(
            body,
            tuple(eye_c),
            (0.028, 0.030, 0.015),
            "eyes",
            BULB_SKIN,
            u_segs=10,
            v_segs=5,
            rot_xyz=(pitch_deg, yaw_deg, 0.0),
        )

        # Crisp dark pupil centered with earnest attentive gaze
        p_center = eye_c + tx * (-x * 0.0022) + up * (-0.0008) + fwd * 0.0128
        add_ellipsoid(
            body,
            tuple(p_center),
            (0.0128, 0.0142, 0.0046),
            "pupils",
            BULB_SKIN,
            u_segs=8,
            v_segs=4,
            rot_xyz=(pitch_deg, yaw_deg, 0.0),
        )

        # Warm upper-left catchlight (STYLE.md light direction)
        c_center = p_center + tx * (-0.0044) + up * 0.0046 + fwd * 0.0032
        add_ellipsoid(
            body,
            tuple(c_center),
            (0.0036, 0.0036, 0.0020),
            "eye-shine",
            BULB_SKIN,
            u_segs=6,
            v_segs=3,
            rot_xyz=(pitch_deg, yaw_deg, 0.0),
        )

        # Calm, dignified, slightly pompous upper eyelid (warm & earnest!)
        lid_o, lid_i = [], []
        u_vals = (-1.0, -0.5, 0.0, 0.5, 1.0)
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in u_vals:
                inward = -u * x
                edge_y = 0.0145 + 0.0024 * inward - 0.0052 * (u * u)
                top_y = 0.0305 - 0.0072 * (u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * 0.0298 * (1.0 - 0.14 * row_t)
                dome_r2 = (lx / 0.031) ** 2 + (ly / 0.0325) ** 2
                lz = 0.0165 * math.sqrt(max(0.06, 1.0 - min(0.94, dome_r2)))
                ro.append(tuple(eye_c + tx * lx + up * ly + fwd * (lz + 0.0038)))
                ri.append(tuple(eye_c + tx * lx + up * ly + fwd * (lz - 0.0022)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "eyelids", BULB_SKIN, smooth=True, include_inner=False)

        # Proud, naturally arched thick bobby eyebrows
        brow_pts = []
        brow_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            inward = -u * x
            by = 0.0372 + 0.0024 * inward - 0.0102 * (u * u)
            bx = u * 0.0315
            bz = 0.0150 * math.sqrt(max(0.15, 1.0 - 0.52 * u * u)) + 0.0046
            brow_pts.append(tuple(eye_c + tx * bx + up * by + fwd * bz))
            thick = 1.0 - 0.30 * (u * u) + 0.10 * max(0.0, inward)
            brow_rads.append((0.0058 * thick, 0.0068 * thick))
        add_curved_tube(body, brow_pts, brow_rads, "brows", BULB_SKIN, sides=5)

    # 2. Cute plump sculpted beetroot nose nestled snugly right above the moustache bridge
    nose_c = Vector(bulb_surface(0.715, 0.0, offset=0.008))
    add_ellipsoid(
        body,
        tuple(nose_c),
        (0.019, 0.0145, 0.015),
        "beetroot",
        BULB_SKIN,
        u_segs=8,
        v_segs=4,
        rot_xyz=(6.0, 0.0, 0.0),
    )

    # 3. Glorious lush 3D Bobby Walrus Moustache — seamlessly fused at center, sweeping proudly
    # outward with soft, full upturned bobby tips!
    for x in SIDES.values():
        m_spine = [
            bulb_surface(0.692, -x * math.radians(2.5), offset=0.017),
            bulb_surface(0.695, x * math.radians(8.5), offset=0.023),
            bulb_surface(0.684, x * math.radians(20.0), offset=0.022),
            bulb_surface(0.669, x * math.radians(31.0), offset=0.018),
            bulb_surface(0.675, x * math.radians(38.0), offset=0.015),
        ]
        m_rads = [
            (0.014, 0.015),
            (0.0195, 0.0205),
            (0.020, 0.019),
            (0.014, 0.0135),
            (0.0072, 0.0072),
        ]
        end_tip = bulb_surface(0.682, x * math.radians(40.5), offset=0.013)
        add_curved_tube(
            body,
            m_spine,
            m_rads,
            "moustache",
            BULB_SKIN,
            sides=7,
            smooth=True,
            up_hint=(0.0, 1.0, 0.0),
            pole_end=end_tip,
        )
        sub_spine = [
            bulb_surface(0.679, x * math.radians(2.0), offset=0.013),
            bulb_surface(0.672, x * math.radians(14.0), offset=0.017),
            bulb_surface(0.660, x * math.radians(25.0), offset=0.013),
        ]
        add_curved_tube(
            body,
            sub_spine,
            [(0.011, 0.010), (0.013, 0.011), (0.0055, 0.0055)],
            "moustache",
            BULB_SKIN,
            sides=5,
            smooth=True,
            up_hint=(0.0, 1.0, 0.0),
        )

    # 4. Small earnest mouth tucked just under the moustache bridge (for face.ts expressions)
    mouth_pts = [
        bulb_surface(0.658, math.radians(-8.5), offset=0.006),
        bulb_surface(0.654, math.radians(0.0), offset=0.008),
        bulb_surface(0.658, math.radians(8.5), offset=0.006),
    ]
    add_curved_tube(body, mouth_pts, [0.0024, 0.0030, 0.0024], "mouth", BULB_SKIN, sides=3)


def uniform(body: Body) -> None:
    """Tailored 360-degree police utility belt with rigid flush brass buckle, high-contrast
    gold-on-navy chest warrant star badge, smoothly turned oak truncheon with wrist lanyard
    holstered neatly at his back-left hip, and a buttoned leather notebook pouch on his back-right.
    Solid brass, oak and leather props use rigid attachment-point skinning so they never deform
    like rubber during crouch or walk animations."""
    # 1. Beveled 360-degree police utility belt hugging the cinched waist (y = 0.468..0.536)
    n_b = 18
    belt_rows = [
        (0.468, 0.005),
        (0.478, 0.016),
        (0.526, 0.016),
        (0.536, 0.005),
    ]
    bo, bi = [], []
    for y, lift in belt_rows:
        ro, ri = [], []
        for i in range(n_b):
            ang = 2 * math.pi * i / n_b
            ro.append(bulb_surface(y, ang, offset=lift))
            ri.append(bulb_surface(y, ang, offset=-0.004))
        bo.append(ro)
        bi.append(ri)
    add_solid_sheet(
        body, bo, bi, "helmet-trim", BULB_SKIN, smooth=True, close_u=True, sharp_rim=False, include_inner=False
    )

    # 2. Crisp rigid curved-in-X Brass Belt Buckle (stays 100% rigid even during pickup crouch!)
    by = 0.502
    buckle_skin = rigid_skin_at(BULB_SKIN, (0.0, by, 0.21))
    max_belt_z = max(bulb_surface(y, 0.0, offset=0.016)[2] for y in (0.476, 0.502, 0.528))
    add_beveled_polygon(
        body,
        (0.0, by, max_belt_z - 0.001),
        (0.0, 0.0, 1.0),
        (0.0, 1.0, 0.0),
        [(-0.036, -0.026), (0.036, -0.026), (0.036, 0.026), (-0.036, 0.026)],
        depth=0.005,
        part="belt-dark",
        skin=buckle_skin,
        back_embed=0.008,
        inset=0.95,
    )
    add_beveled_frame(
        body,
        (0.0, by, max_belt_z + 0.002),
        outer_w=0.048,
        outer_h=0.038,
        inner_w=0.032,
        inner_h=0.022,
        depth=0.009,
        curve_r=0.22,
        part="badge",
        skin=buckle_skin,
    )
    add_curved_tube(
        body,
        [(-0.034, by, max_belt_z + 0.007), (0.006, by, max_belt_z + 0.0085)],
        [0.0040, 0.0036],
        "brass",
        buckle_skin,
        sides=4,
    )

    # Belt keeper loops flanking the buckle
    for x in SIDES.values():
        k_ang = x * math.radians(19.5)
        k_pts = [
            bulb_surface(0.467, k_ang, offset=0.017),
            bulb_surface(0.502, k_ang, offset=0.021),
            bulb_surface(0.537, k_ang, offset=0.017),
        ]
        add_curved_tube(body, k_pts, [(0.0045, 0.0085)] * 3, "belt-dark", buckle_skin, sides=4)

    # 3. Rigid high-contrast Chest Warrant Star Badge ("the only star I know about is on my badge")
    badge_ang = math.radians(28.0)
    badge_y = 0.606
    badge_c = Vector(bulb_surface(badge_y, badge_ang, offset=0.001))
    badge_n = Vector(bulb_normal(badge_y, badge_ang)).normalized()
    badge_skin = rigid_skin_at(BULB_SKIN, tuple(badge_c))
    shield_outline = [
        (0.0, 0.041),
        (0.029, 0.030),
        (0.033, 0.002),
        (0.022, -0.028),
        (0.0, -0.043),
        (-0.022, -0.028),
        (-0.033, 0.002),
        (-0.029, 0.030),
    ]
    add_beveled_polygon(
        body,
        tuple(badge_c),
        tuple(badge_n),
        (0.0, 1.0, 0.0),
        shield_outline,
        depth=0.007,
        part="brass",
        skin=badge_skin,
        inset=0.88,
    )
    inner_shield = [(px * 0.78, py * 0.78) for px, py in shield_outline]
    add_beveled_polygon(
        body,
        tuple(badge_c + badge_n * 0.0055),
        tuple(badge_n),
        (0.0, 1.0, 0.0),
        inner_shield,
        depth=0.004,
        part="helmet-trim",
        skin=badge_skin,
        inset=0.92,
    )
    add_star_prism(
        body,
        tuple(badge_c + badge_n * 0.0085),
        tuple(badge_n),
        (0.0, 1.0, 0.0),
        outer_r=0.026,
        inner_r=0.0105,
        depth=0.0075,
        part="badge",
        skin=badge_skin,
        points=5,
    )

    # 4. Rigid turned-wood British Bobby Truncheon tucked neatly at his back-left hip
    tr_ang = math.radians(126.0)
    ring_c = Vector(bulb_surface(0.495, tr_ang, offset=0.026))
    tr_skin = rigid_skin_at(BULB_SKIN, tuple(ring_c))
    holster_pts = [
        bulb_surface(0.528, tr_ang, offset=0.015),
        bulb_surface(0.502, tr_ang, offset=0.024),
        bulb_surface(0.472, tr_ang, offset=0.024),
    ]
    add_curved_tube(body, holster_pts, [(0.0055, 0.011)] * 3, "belt-dark", tr_skin, sides=4)
    add_ellipsoid(
        body,
        tuple(ring_c),
        (0.020, 0.008, 0.020),
        "brass",
        tr_skin,
        u_segs=7,
        v_segs=3,
        rot_xyz=(-14.0, 0.0, 6.0),
    )
    axis = Vector((0.05, -0.955, -0.29)).normalized()
    top_handle = ring_c - axis * 0.066
    grip_end = ring_c + axis * 0.010
    mid_shaft = ring_c + axis * 0.110
    tip_shoulder = ring_c + axis * 0.196
    tip_round = ring_c + axis * 0.210
    add_curved_tube(
        body,
        [tuple(top_handle), tuple(ring_c - axis * 0.044), tuple(grip_end)],
        [0.014, 0.0115, 0.014],
        "truncheon-grip",
        tr_skin,
        sides=7,
        smooth=True,
        pole_start=tuple(top_handle - axis * 0.007),
    )
    add_curved_tube(
        body,
        [tuple(grip_end), tuple(mid_shaft), tuple(tip_shoulder), tuple(tip_round)],
        [0.0148, 0.0185, 0.0205, 0.0135],
        "truncheon",
        tr_skin,
        sides=8,
        smooth=True,
        pole_end=tuple(tip_round + axis * 0.008),
    )
    pommel = top_handle - axis * 0.006
    add_ellipsoid(body, tuple(pommel), (0.0085, 0.0085, 0.0085), "brass", tr_skin, u_segs=5, v_segs=3)
    lan_pts = [
        tuple(pommel),
        tuple(pommel + Vector((0.016, -0.012, -0.020))),
        tuple(pommel + Vector((0.020, -0.042, -0.026))),
        tuple(pommel + Vector((0.008, -0.050, -0.010))),
        tuple(pommel + Vector((0.003, -0.018, -0.004))),
    ]
    add_curved_tube(body, lan_pts, [0.0032] * len(lan_pts), "belt-dark", tr_skin, sides=4)

    # 5. Rigid buttoned leather utility pouch on back-right hip
    p_ang = math.radians(-128.0)
    pc = Vector(bulb_surface(0.492, p_ang, offset=0.015))
    pn = Vector(bulb_normal(0.492, p_ang)).normalized()
    pouch_skin = rigid_skin_at(BULB_SKIN, tuple(pc))
    pouch_outline = [
        (-0.032, 0.034),
        (0.032, 0.034),
        (0.037, 0.020),
        (0.037, -0.028),
        (0.026, -0.042),
        (-0.026, -0.042),
        (-0.037, -0.028),
        (-0.037, 0.020),
    ]
    add_beveled_polygon(
        body,
        tuple(pc),
        tuple(pn),
        (0.0, 1.0, 0.0),
        pouch_outline,
        depth=0.024,
        part="boots",
        skin=pouch_skin,
        inset=0.86,
    )
    flap_outline = [
        (-0.035, 0.035),
        (0.035, 0.035),
        (0.035, 0.006),
        (0.0, -0.005),
        (-0.035, 0.006),
    ]
    add_beveled_polygon(
        body,
        tuple(pc + pn * 0.005),
        tuple(pn),
        (0.0, 1.0, 0.0),
        flap_outline,
        depth=0.022,
        part="belt-dark",
        skin=pouch_skin,
        inset=0.88,
    )
    add_ellipsoid(
        body,
        tuple(pc + pn * 0.028 + Vector((0.0, 0.004, 0.0))),
        (0.006, 0.006, 0.0045),
        "brass",
        pouch_skin,
        u_segs=5,
        v_segs=3,
    )


def helmet(body: Body) -> None:
    """Tall, authoritative British custodian police helmet: beveled swept visor peak dipping
    cleanly over the brows, tailored trim band, front chinstrap with brass temple rosettes,
    graceful tall navy dome with sleek rear comb ridge, brass-rimmed recessed crown eyelet hole
    for the beetroot leaves, and a high-contrast gold-on-navy 3D star plate on the brow."""
    segs = 18

    # 1. Thick sculpted custodian brim/visor sweeping gracefully over the brow
    brim_inner_top = []
    brim_outer_top = []
    brim_outer_bot = []
    brim_inner_bot = []
    for i in range(segs):
        ang = 2 * math.pi * i / segs
        s, c = math.sin(ang), math.cos(ang)
        front_k = max(0.0, c)
        back_k = max(0.0, -c)
        rx_in, rz_in = 0.164, 0.160
        rx_out = 0.190 + 0.010 * (front_k ** 1.6)
        rz_out = 0.186 + 0.058 * (front_k ** 1.6) + 0.018 * (back_k ** 1.6)
        y_base = 0.862 - 0.011 * front_k + 0.006 * back_k
        y_tip = 0.854 - 0.036 * (front_k ** 1.45) - 0.002 * (back_k ** 1.4)
        thick = 0.012
        brim_inner_top.append((rx_in * s, y_base + thick * 0.5, rz_in * c))
        brim_outer_top.append((rx_out * s, y_tip + thick * 0.42, rz_out * c))
        brim_outer_bot.append((rx_out * s, y_tip - thick * 0.52, rz_out * c))
        brim_inner_bot.append((rx_in * s, y_base - thick * 0.60, rz_in * c))

    add_solid_sheet(
        body,
        [brim_inner_top, brim_outer_top],
        [brim_inner_bot, brim_outer_bot],
        "helmet-trim",
        "head",
        smooth=True,
        close_u=True,
        sharp_rim=False,
    )

    # 2. Tailored helmet trim band around the base of the dome
    band_rings = []
    for y, rx, rz in ((0.858, 0.175, 0.174), (0.874, 0.176, 0.175), (0.888, 0.171, 0.171)):
        band_rings.append([
            (rx * math.sin(2 * math.pi * i / segs), y, rz * math.cos(2 * math.pi * i / segs))
            for i in range(segs)
        ])
    add_loft(body, band_rings, "helmet-trim", "head", cap_start=False, cap_end=False, smooth=True)

    # 3. Graceful tall British custodian helmet dome
    dome_stations = [
        (0.880, 0.168, 0.168),
        (0.920, 0.162, 0.165),
        (0.962, 0.148, 0.152),
        (1.000, 0.123, 0.127),
        (1.028, 0.088, 0.091),
        (1.048, 0.050, 0.052),
        (1.057, 0.025, 0.026),
    ]
    dome_rings = []
    for y, rx, rz in dome_stations:
        dome_rings.append([
            (rx * math.sin(2 * math.pi * i / segs), y, rz * math.cos(2 * math.pi * i / segs))
            for i in range(segs)
        ])
    add_loft(
        body,
        dome_rings,
        "helmet",
        "head",
        cap_start=False,
        cap_end=False,
        smooth=True,
    )

    # 4. Sleek custodian rear-to-crown comb ridge
    comb_pts = [
        (0.0, 1.054, -0.020),
        (0.0, 1.038, -0.072),
        (0.0, 1.004, -0.120),
        (0.0, 0.954, -0.152),
        (0.0, 0.888, -0.168),
    ]
    comb_rads = [
        (0.008, 0.011),
        (0.009, 0.013),
        (0.009, 0.0125),
        (0.008, 0.0115),
        (0.006, 0.009),
    ]
    add_curved_tube(
        body, comb_pts, comb_rads, "helmet-trim", "head", sides=4, smooth=True, up_hint=(1.0, 0.0, 0.0)
    )

    # 5. Front visor chinstrap + twin crisp brass temple rosette buttons
    strap_pts = []
    for i in range(9):
        ang = math.radians(-86.0 + 172.0 * i / 8)
        s, c = math.sin(ang), math.cos(ang)
        y = 0.874 - 0.011 * max(0.0, c)
        r = 0.178 + 0.006 * max(0.0, c)
        strap_pts.append((r * s, y, r * c))
    add_curved_tube(
        body, strap_pts, [(0.0052, 0.0062)] * len(strap_pts), "belt-dark", "head", sides=4, up_hint=(0.0, 1.0, 0.0)
    )
    for x in SIDES.values():
        add_ellipsoid(
            body,
            (x * 0.177, 0.875, 0.010),
            (0.007, 0.011, 0.011),
            "badge",
            "head",
            u_segs=5,
            v_segs=3,
        )

    # 6. Two-part crown eyelet boss: navy base collar + antique-brass rim + dark shadowed inner hole
    collar_rings = [
        [(0.039 * math.sin(2 * math.pi * i / 10), 1.050, 0.039 * math.cos(2 * math.pi * i / 10)) for i in range(10)],
        [(0.034 * math.sin(2 * math.pi * i / 10), 1.060, 0.034 * math.cos(2 * math.pi * i / 10)) for i in range(10)],
    ]
    add_loft(body, collar_rings, "helmet-trim", "head", cap_start=False, cap_end=False, smooth=True)
    # Dark shadowed recessed opening cap cleanly above dome top so leaf stalks emerge from a real hole
    hole_rings = [
        [(0.031 * math.sin(2 * math.pi * i / 8), 1.061, 0.031 * math.cos(2 * math.pi * i / 8)) for i in range(8)],
        [(0.012 * math.sin(2 * math.pi * i / 8), 1.059, 0.012 * math.cos(2 * math.pi * i / 8)) for i in range(8)],
    ]
    add_loft(body, hole_rings, "belt-dark", "head", cap_start=False, cap_end=True, smooth=False)
    rim_pts = [
        (0.033 * math.sin(2 * math.pi * i / 8), 1.062, 0.033 * math.cos(2 * math.pi * i / 8))
        for i in range(9)
    ]
    add_curved_tube(body, rim_pts, [0.0042] * len(rim_pts), "brass", "head", sides=4, up_hint=(0.0, 1.0, 0.0))

    # 7. High-contrast British Custodian Helmet Star Plate (brass border + navy recess + Sign Gold star!)
    plate_c = (0.0, 0.952, 0.151)
    plate_n = (0.0, 0.25, 0.968)
    plate_outline = [
        (0.0, 0.049),
        (0.028, 0.038),
        (0.042, 0.012),
        (0.037, -0.024),
        (0.018, -0.043),
        (0.0, -0.048),
        (-0.018, -0.043),
        (-0.037, -0.024),
        (-0.042, 0.012),
        (-0.028, 0.038),
    ]
    add_beveled_polygon(
        body,
        plate_c,
        plate_n,
        (0.0, 1.0, 0.0),
        plate_outline,
        depth=0.007,
        part="brass",
        skin="head",
        inset=0.88,
    )
    inner_plate = [(px * 0.78, py * 0.78) for px, py in plate_outline]
    add_beveled_polygon(
        body,
        (0.0, 0.9535, 0.1565),
        plate_n,
        (0.0, 1.0, 0.0),
        inner_plate,
        depth=0.004,
        part="helmet-trim",
        skin="head",
        inset=0.92,
    )
    add_star_prism(
        body,
        (0.0, 0.9545, 0.1595),
        plate_n,
        (0.0, 1.0, 0.0),
        outer_r=0.033,
        inner_r=0.013,
        depth=0.008,
        part="badge",
        skin="head",
        points=5,
    )


def _add_beetroot_leaf(
    body: Body,
    base: Point,
    yaw_deg: float,
    tilt_deg: float,
    stalk_len: float,
    blade_len: float,
    max_width: float,
    arch_deg: float,
    part: str,
    roll_deg: float = 0.0,
) -> None:
    """Sculpts one curved, cupped, crisp spade-shaped beetroot leaf with a sleek crimson petiole
    stalk and delicately tapered crimson midrib vein."""
    yaw = math.radians(yaw_deg)
    tilt = math.radians(tilt_deg)
    arch = math.radians(arch_deg)
    roll = math.radians(roll_deg)

    rad = Vector((math.sin(yaw), 0.0, math.cos(yaw)))
    side0 = Vector((math.cos(yaw), 0.0, -math.sin(yaw)))
    up = Vector((0.0, 1.0, 0.0))

    dir0 = (up * math.cos(tilt) + rad * math.sin(tilt)).normalized()
    norm0_raw = side0.cross(dir0).normalized()

    p0 = Vector(base)
    p_stalk_mid = p0 + dir0 * (stalk_len * 0.55) + norm0_raw * 0.002
    p_blade_start = p0 + dir0 * stalk_len + norm0_raw * 0.004

    midrib_pts = [tuple(p0), tuple(p_stalk_mid), tuple(p_blade_start)]
    midrib_rads = [0.0076, 0.0062, 0.0050]

    s_vals = [0.0, 0.24, 0.50, 0.78, 1.0]
    width_profile = [0.14, 0.78, 1.00, 0.56, 0.04]
    u_vals = [-1.0, -0.36, 0.36, 1.0]

    outer_grid: list[list[Point]] = []
    inner_grid: list[list[Point]] = []
    spine_pts: list[Vector] = []

    cr, sr = math.cos(roll), math.sin(roll)
    for idx, s in enumerate(s_vals):
        ang_s = tilt + arch * (s ** 1.35)
        d_s = (up * math.cos(ang_s) + rad * math.sin(ang_s)).normalized()
        n_raw = side0.cross(d_s).normalized()
        side_s = (side0 * cr + n_raw * sr).normalized()
        n_s = (-side0 * sr + n_raw * cr).normalized()

        if idx == 0:
            pt = p_blade_start
        else:
            prev_s = s_vals[idx - 1]
            step = blade_len * (s - prev_s)
            ang_mid = tilt + arch * (((s + prev_s) * 0.5) ** 1.35)
            d_mid = (up * math.cos(ang_mid) + rad * math.sin(ang_mid)).normalized()
            pt = spine_pts[-1] + d_mid * step
        spine_pts.append(pt)

        if 0 < idx <= 3:
            midrib_pts.append(tuple(pt + n_s * 0.0014))
            midrib_rads.append(0.0040 * (1.0 - 0.60 * s))

        w = max_width * width_profile[idx]
        thick = 0.0058 * (1.0 - 0.42 * s)
        ro, ri = [], []
        for u in u_vals:
            cup = 0.009 * width_profile[idx] * (u * u)
            edge_t = thick * (0.42 + 0.58 * (1.0 - u * u))
            p_mid = pt + side_s * (u * w) - n_s * cup
            ro.append(tuple(p_mid + n_s * (edge_t * 0.55)))
            ri.append(tuple(p_mid - n_s * (edge_t * 0.45)))
        outer_grid.append(ro)
        inner_grid.append(ri)

    add_solid_sheet(body, outer_grid, inner_grid, part, "head", smooth=True, sharp_rim=False)
    add_curved_tube(body, midrib_pts, midrib_rads, "beetroot-deep", "head", sides=4, smooth=True)


def leaves(body: Body) -> None:
    """Iconic wide-fanned botanical crown of 5 crisp, crimson-veined beetroot leaves bursting
    triumphantly out of the custodian helmet: clear V-shaped negative space separates the 3 tall
    hero spade leaves in front/back/in-scene, while 2 flared dark-green accent leaves enrich side
    and 3/4 silhouettes! Tallest tip lands cleanly at HEIGHT = 1.20 m."""
    base = (0.0, 1.052, 0.0)
    # 1. Stately central hero leaf (roll=180 turns its cupped face & crimson midrib cleanly to +Z!)
    _add_beetroot_leaf(
        body, base, yaw_deg=180.0, tilt_deg=5.0, stalk_len=0.036,
        blade_len=0.115, max_width=0.046, arch_deg=18.0, part="leaves", roll_deg=180.0,
    )
    # 2. Bold wide-fanned LEFT hero leaf with crisp negative space from center leaf!
    _add_beetroot_leaf(
        body, base, yaw_deg=86.0, tilt_deg=52.0, stalk_len=0.042,
        blade_len=0.118, max_width=0.043, arch_deg=18.0, part="leaves", roll_deg=68.0,
    )
    # 3. Bold wide-fanned RIGHT hero leaf (subtle organic asymmetry!)
    _add_beetroot_leaf(
        body, base, yaw_deg=-92.0, tilt_deg=48.0, stalk_len=0.042,
        blade_len=0.120, max_width=0.044, arch_deg=17.0, part="leaves", roll_deg=-66.0,
    )
    # 4. Forward-flared dark-green accent leaf (turned cleanly for balanced side-profile volume!)
    _add_beetroot_leaf(
        body, base, yaw_deg=-10.0, tilt_deg=46.0, stalk_len=0.032,
        blade_len=0.088, max_width=0.034, arch_deg=22.0, part="stalks", roll_deg=22.0,
    )
    # 5. Rear-flared dark-green accent leaf (balances side & back silhouettes cleanly!)
    _add_beetroot_leaf(
        body, base, yaw_deg=164.0, tilt_deg=48.0, stalk_len=0.032,
        blade_len=0.092, max_width=0.034, arch_deg=22.0, part="stalks", roll_deg=-58.0,
    )


def arm(body: Body, side: str, x: int) -> None:
    """Continuous smoothly-skinned organic stalk arm emerging cleanly from the bulb flank with
    zero shoulder protrusion, ending in a tailored crisp white bobby glove with flared cuff,
    unified smooth palm-to-fingers mitten loft, and articulated curved thumb."""
    shoulder, elbow, wrist, tip = (Vector(mirror(p, x)) for p in BIPED.arm)
    u_bone = f"upper_arm_{side}"
    f_bone = f"forearm_{side}"
    h_bone = f"hand_{side}"

    arm_skin = blend(
        (0.0, f_bone),
        (elbow.y, u_bone),
        (shoulder.y + 0.01, "chest"),
        soft=0.052,
    )

    # Continuous smoothly-curved plant-stalk arm emerging seamlessly from inside the beetroot flank
    arm_spine = [
        tuple(shoulder + Vector((-0.024 * x, 0.008, 0.0))),
        tuple(shoulder + Vector((0.012 * x, -0.012, 0.002))),
        tuple(shoulder.lerp(elbow, 0.78) + Vector((0.006 * x, 0.0, 0.002))),
        tuple(elbow + Vector((0.004 * x, 0.0, 0.002))),
        tuple(elbow.lerp(wrist, 0.22) + Vector((0.004 * x, 0.0, 0.003))),
        tuple(elbow.lerp(wrist, 0.65) + Vector((0.002 * x, 0.0, 0.004))),
        tuple(wrist + Vector((0.0, 0.004, 0.0))),
    ]
    arm_rads = [0.0285, 0.025, 0.0235, 0.023, 0.0225, 0.0215, 0.0205]
    add_curved_tube(body, arm_spine, arm_rads, "stalks", arm_skin, sides=8, cap_start=False, smooth=True)

    # Tailored flared policeman's white glove cuff overlapping the stalk wrist
    hand_skin = blend((0.0, h_bone), (wrist.y + 0.012, f_bone), soft=0.025)
    cuff_top = wrist + Vector((-0.003 * x, 0.022, -0.005))
    cuff_mid = wrist + Vector((0.0, 0.005, 0.0))
    cuff_bot = wrist + Vector((0.002 * x, -0.012, 0.005))
    add_curved_tube(
        body,
        [tuple(cuff_top), tuple(cuff_mid), tuple(cuff_bot)],
        [(0.031, 0.028), (0.028, 0.026), (0.025, 0.024)],
        "glove-cuff",
        hand_skin,
        sides=8,
        smooth=True,
    )
    add_ellipsoid(
        body,
        tuple(wrist + Vector((0.028 * x, 0.008, -0.002))),
        (0.0045, 0.0055, 0.0055),
        "brass",
        hand_skin,
        u_segs=5,
        v_segs=3,
    )

    # Sculpted crisp white bobby gloved hand: palm + three curled fingers + articulated thumb
    palm_mid = wrist.lerp(tip, 0.34) + Vector((0.001 * x, 0.0, 0.004))
    knuckle_p = wrist.lerp(tip, 0.58) + Vector((-0.001 * x, 0.0, 0.006))
    hand_spine = [
        tuple(wrist + Vector((0.001 * x, -0.008, 0.004))),
        tuple(palm_mid),
        tuple(knuckle_p),
    ]
    hand_rads = [
        (0.021, 0.022),
        (0.024, 0.030),
        (0.020, 0.027),
    ]
    add_curved_tube(
        body,
        hand_spine,
        hand_rads,
        "gloves",
        h_bone,
        sides=8,
        cap_start=False,
        smooth=True,
        up_hint=(x * 1.0, 0.0, 0.0),
        pole_end=tuple(knuckle_p + Vector((-0.003 * x, -0.008, 0.003))),
    )
    for z_off, y_len, r_base in ((0.016, 0.034, 0.0092), (0.000, 0.038, 0.0095), (-0.016, 0.032, 0.0088)):
        f0 = knuckle_p + Vector((0.002 * x, 0.004, z_off))
        f1 = knuckle_p + Vector((-0.003 * x, -y_len * 0.52, z_off * 0.96 + 0.003))
        f2 = knuckle_p + Vector((-0.011 * x, -y_len, z_off * 0.88 + 0.004))
        add_curved_tube(
            body,
            [tuple(f0), tuple(f1), tuple(f2)],
            [r_base, r_base * 0.86, r_base * 0.62],
            "gloves",
            h_bone,
            sides=4,
            smooth=True,
            up_hint=(x * 1.0, 0.0, 0.0),
            pole_end=tuple(f2 + Vector((-0.003 * x, -0.004, 0.0))),
        )

    # Articulated sculpted white-gloved thumb sweeping cleanly forward & gently inward
    palm_c = wrist.lerp(tip, 0.36)
    thumb_spine = [
        tuple(palm_c + Vector((-0.008 * x, 0.006, 0.015))),
        tuple(palm_c + Vector((-0.016 * x, -0.008, 0.032))),
        tuple(palm_c + Vector((-0.018 * x, -0.023, 0.039))),
    ]
    add_curved_tube(
        body,
        thumb_spine,
        [0.0125, 0.0115, 0.0090],
        "gloves",
        h_bone,
        sides=6,
        cap_start=False,
        smooth=True,
        pole_end=tuple(palm_c + Vector((-0.017 * x, -0.030, 0.040))),
    )


def leg(body: Body, side: str, x: int) -> None:
    """Smooth organic green stalk legs grounded cleanly in sleek chunky polished bobby police
    boots with thick lugged soles, distinct heels, subtle rolled leather cuffs, and rounded
    toe-caps."""
    hip, knee, ankle, _toe = (Vector(mirror(p, x)) for p in BIPED.leg)
    thigh_b = f"thigh_{side}"
    shin_b = f"shin_{side}"
    foot_b = f"foot_{side}"

    leg_skin = blend(
        (0.0, shin_b),
        (knee.y, thigh_b),
        (hip.y - 0.01, "hips"),
        soft=0.042,
    )

    # Subtle green stem-node cup seamlessly joining each stalk leg under the lower beetroot bulb
    add_ellipsoid(
        body,
        tuple(hip + Vector((0.0, 0.012, 0.0))),
        (0.036, 0.022, 0.036),
        "stalks",
        "hips",
        u_segs=7,
        v_segs=3,
    )

    # Smooth continuous stalk leg with clean knee articulation stations
    leg_spine = [
        tuple(hip + Vector((0.0, 0.014, 0.0))),
        tuple(hip.lerp(knee, 0.72)),
        tuple(knee),
        tuple(knee.lerp(ankle, 0.28)),
        tuple(ankle + Vector((0.0, 0.012, 0.0))),
    ]
    add_curved_tube(
        body,
        leg_spine,
        [0.031, 0.027, 0.026, 0.026, 0.026],
        "stalks",
        leg_skin,
        sides=8,
        cap_start=False,
        cap_end=False,
        smooth=True,
    )

    # Sleek chunky sculpted British bobby police boot!
    bx = ankle.x
    az = ankle.z

    # 1. Tailored snug boot ankle shaft (y = 0.064..0.106) with refined rolled cuff trim
    collar_skin = blend((0.0, foot_b), (0.088, shin_b), soft=0.018)
    c_segs = 10
    collar_rings = []
    for y, rx, fz, bz in (
        (0.064, 0.042, az + 0.047, az - 0.047),
        (0.088, 0.037, az + 0.041, az - 0.042),
        (0.106, 0.034, az + 0.036, az - 0.037),
    ):
        cz = 0.5 * (fz + bz)
        rz = 0.5 * (fz - bz)
        collar_rings.append([
            (bx + rx * math.sin(2 * math.pi * i / c_segs), y, cz + rz * math.cos(2 * math.pi * i / c_segs))
            for i in range(c_segs)
        ])
    add_loft(body, collar_rings, "boots", collar_skin, cap_start=False, cap_end=True, smooth=True)

    # Crisp thin rolled leather cuff ring hugging the top opening of the boot
    cuff_pts = [
        (bx + 0.0355 * math.sin(2 * math.pi * i / 8), 0.107, az - 0.0005 + 0.0375 * math.cos(2 * math.pi * i / 8))
        for i in range(9)
    ]
    add_curved_tube(
        body, cuff_pts, [0.0044] * len(cuff_pts), "boot-trim", collar_skin, sides=4, up_hint=(0.0, 1.0, 0.0)
    )

    # Two clean horizontal lace bars on front ankle for subtle constable craftsmanship
    for ly, lz in ((0.095, az + 0.041), (0.082, az + 0.045)):
        add_curved_tube(
            body,
            [(bx - 0.012, ly, lz), (bx + 0.012, ly, lz)],
            [0.0026, 0.0026],
            "boot-trim",
            collar_skin,
            sides=4,
        )

    # 2. Sculpted boot vamp & plump polished rounded bobby toe-cap
    boot_stations = [
        (az - 0.058, 0.022, 0.070, 0.041),
        (az - 0.030, 0.022, 0.078, 0.045),
        (az + 0.010, 0.022, 0.078, 0.046),
        (az + 0.058, 0.022, 0.068, 0.047),
        (az + 0.100, 0.022, 0.060, 0.045),
        (az + 0.126, 0.024, 0.045, 0.031),
    ]
    b_rings = []
    for z, yb, yt, hw in boot_stations:
        ym = 0.5 * (yb + yt)
        hh = 0.5 * (yt - yb)
        b_rings.append([
            (bx, yt, z),
            (bx + hw * 0.72, yt - hh * 0.18, z),
            (bx + hw, ym - hh * 0.08, z),
            (bx + hw * 0.90, yb, z),
            (bx, yb, z),
            (bx - hw * 0.90, yb, z),
            (bx - hw, ym - hh * 0.08, z),
            (bx - hw * 0.72, yt - hh * 0.18, z),
        ])
    add_loft(
        body,
        b_rings,
        "boots",
        foot_b,
        cap_start=True,
        cap_end=True,
        pole_start=(bx, 0.045, az - 0.065),
        pole_end=(bx, 0.034, az + 0.134),
        smooth=True,
    )

    # 3. Thick chunky police boot sole & heel block grounded cleanly at y = 0.000
    sole_stations = [
        (az - 0.062, 0.000, 0.024, 0.044),
        (az - 0.022, 0.000, 0.024, 0.047),
        (az + 0.006, 0.008, 0.024, 0.044),
        (az + 0.036, 0.000, 0.024, 0.049),
        (az + 0.104, 0.000, 0.024, 0.048),
        (az + 0.132, 0.003, 0.023, 0.032),
    ]
    s_rings = []
    for z, yb, yt, hw in sole_stations:
        s_rings.append([
            (bx, yt, z),
            (bx + hw, yt, z),
            (bx + hw, yb, z),
            (bx, yb, z),
            (bx - hw, yb, z),
            (bx - hw, yt, z),
        ])
    add_loft(body, s_rings, "belt-dark", foot_b, cap_start=True, cap_end=True, smooth=False)


def build_mouth_open(rig, mat: bpy.types.Material) -> bpy.types.Object:
    """Sculpts the cop's `face_mouth_open` node: a rounded-D dark open-mouth cavity nested right
    beneath the walrus moustache, curved to hug the beetroot bulb surface with zero z-fighting.
    Modelled at 1.0x ("ah") so the engine's 0..1.6x scale opens cleanly under the moustache's lower
    edge without overlapping the moustache or badge. Parented to `chest` because the beetroot bulb
    is body+head and the face at y = 0.65 rides `chest` (within ~2.5 mm across talk/nod/headshake,
    whereas `head` sits up at y = 0.83 under the helmet)."""
    origin_y = 0.648
    origin = bulb_surface(origin_y, 0.0, offset=0.0)
    ox, oy, oz = origin

    # Rounded-D contour in local (x, y) around origin: slightly flatter upper arch tucking right
    # beneath the moustache bridge, fuller rounded lower curve so it reads clearly at 256 px.
    rx = 0.031
    ry_top = 0.015
    ry_bot = 0.020
    segs = 12

    def contour_xy(i: int, scale: float = 1.0) -> tuple[float, float]:
        ang = 2.0 * math.pi * i / segs
        s = math.sin(ang)
        c = math.cos(ang)
        ry = ry_top if s >= 0.0 else ry_bot
        # Gentle flattening along the top lip edge under the moustache
        y_flat = (1.0 - 0.14 * (c * c)) if s > 0.0 else 1.0
        return (rx * c * scale, ry * s * y_flat * scale)

    def bulb_dz(lx: float, ly: float) -> float:
        # Local Z curvature matching the beetroot bulb surface around (0, origin_y, oz)
        ang = math.asin(max(-0.9, min(0.9, lx / 0.235)))
        _, _, sz = bulb_surface(origin_y + ly, ang, offset=0.0)
        return sz - oz

    bm = bmesh.new()
    # Back embedded ring -> thin flush rim -> gentle flat front (avoids convex highlight on top edge)
    ring_back = [
        bm.verts.new(blender((lx, ly, bulb_dz(lx, ly) - 0.011)))
        for lx, ly in (contour_xy(i, 0.92) for i in range(segs))
    ]
    ring_rim = [
        bm.verts.new(blender((lx, ly, bulb_dz(lx, ly) + 0.0032)))
        for lx, ly in (contour_xy(i, 1.0) for i in range(segs))
    ]
    ring_mid = [
        bm.verts.new(blender((lx, ly, bulb_dz(lx, ly) + 0.0046)))
        for lx, ly in (contour_xy(i, 0.60) for i in range(segs))
    ]
    front_pole = bm.verts.new(blender((0.0, -0.002, 0.0052)))
    back_pole = bm.verts.new(blender((0.0, -0.002, -0.012)))

    faces: list[bmesh.types.BMFace] = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((ring_back[i], ring_back[j], ring_rim[j], ring_rim[i])))
        faces.append(bm.faces.new((ring_rim[i], ring_rim[j], ring_mid[j], ring_mid[i])))
        faces.append(bm.faces.new((ring_mid[i], ring_mid[j], front_pole)))
        faces.append(bm.faces.new((back_pole, ring_back[j], ring_back[i])))

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("face_mouth_open")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("face_mouth_open", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = rig.object
    obj.parent_type = "BONE"
    obj.parent_bone = "chest"
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(blender(origin))
    return obj


def _combine_side_by_side(left_path: str, right_path: str, out_path: str) -> None:
    """Stitches two equal-sized PNGs side by side into `out_path` using Blender + numpy."""
    import numpy as np

    img_l = bpy.data.images.load(left_path)
    img_r = bpy.data.images.load(right_path)
    w, h = img_l.size[0], img_l.size[1]
    arr_l = np.empty(w * h * 4, dtype=np.float32)
    arr_r = np.empty(w * h * 4, dtype=np.float32)
    img_l.pixels.foreach_get(arr_l)
    img_r.pixels.foreach_get(arr_r)
    arr_l = arr_l.reshape((h, w, 4))
    arr_r = arr_r.reshape((h, w, 4))
    combined = np.concatenate((arr_l, arr_r), axis=1).ravel()

    out_img = bpy.data.images.new("talk_combined", width=w * 2, height=h, alpha=True)
    out_img.pixels.foreach_set(combined)
    out_img.filepath_raw = out_path
    out_img.file_format = "PNG"
    out_img.save()

    for im in (img_l, img_r, out_img):
        bpy.data.images.remove(im)
    for tmp in (left_path, right_path):
        if os.path.exists(tmp):
            os.remove(tmp)


def talk_preview(rig, mouth_open: bpy.types.Object, folder: str) -> None:
    """Renders `talk.png`: face close-up twice side by side, mouth shut (hidden) vs open (1.6x)."""
    from lib.preview import SIZE, camera, render

    rig.play(bpy.data.actions["idle"], 0)
    rig.object.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Face close-up from front, slightly above (matching cam_main's angle)
    look_at = blender((0.0, 0.70, 0.18))
    look_from = look_at + blender((0.0, 0.36, 2.2))
    cam = camera("talk_face", look_from, look_at, ortho=0.46)

    shut_path = os.path.join(folder, "_talk_shut.png")
    open_path = os.path.join(folder, "_talk_open.png")

    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    render(shut_path, cam, SIZE, SIZE)

    mouth_open.hide_render = False
    mouth_open.scale = (1.6, 1.6, 1.6)
    render(open_path, cam, SIZE, SIZE)

    mouth_open.hide_render = True
    mouth_open.scale = (1.0, 1.0, 1.0)
    _combine_side_by_side(shut_path, open_path, os.path.join(folder, "talk.png"))


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    rig = armature("cop", BIPED)
    body = Body(materials)
    build_body(body)
    body.finish("cop-body", rig.object)
    mouth_open = build_mouth_open(rig, materials["mouth-inside"])
    anchors(rig, BIPED)
    style = Style(stride=0.7, knee=0.8, waddle=5.5, head=(-1.5, 0.0, 0.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import previews

        mouth_open.hide_render = True
        previews(
            rig,
            os.path.abspath(args.previews),
            HEIGHT,
            clips=("idle", "talk", "walk"),
            entity="cop",
        )
        talk_preview(rig, mouth_open, os.path.abspath(args.previews))


main()
