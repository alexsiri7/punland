"""The broken guitar, object/broken-guitar: the cat's battered acoustic standing upright on its
lower bout, with its neck snapped and gaffer-taped, jagged wood splinters showing, the headstock
dangling crookedly by its strings, a cracked soundboard with indie stickers, and a snapped string
curling loose.

docs/design/STYLE.md and board 2 (docs/design/canvas/Character.dc.html, "Prop · broken guitar")
are the references.

    blender -b --factory-startup --python art/blender/broken-guitar.py -- \\
        --out frontend/public/models/objects/broken-guitar.glb \\
        [--previews docs/screenshots/blender/broken-guitar]

Built from scratch every run. Points are in glTF axes, metres: +Y up, the soundboard facing +Z,
resting base centred at the origin (y = 0).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix, Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

# Palette strictly from docs/design/STYLE.md and docs/design/canvas/Character.dc.html (board 2).
COLOURS = {
    "guitar": "#8A5A34",          # STYLE.md Guitar base: warm spruce soundboard & back
    "guitar-sides": "#6E4628",    # STYLE.md Guitar shade: rich mahogany ribs & backstrip
    "pickguard": "#5A332D",       # STYLE.md Brick shade: classic tortoiseshell acoustic pickguard
    "binding": "#D9CDB4",         # STYLE.md Flyer paper: slim cream purfling, nut, saddle & pins
    "rosette": "#E3C58A",         # STYLE.md Sign gold: soundhole rosette ring & sticker star
    "soundhole": "#2A1C1A",       # STYLE.md Architecture ink: deep dark interior cavity
    "crack": "#3A2418",           # Character.dc.html: dark split wood fissure on soundboard
    "bridge": "#3A2E26",          # Character.dc.html: dark rosewood bridge, fretboard & headstock
    "guitar-neck": "#4A3A30",     # Character.dc.html: walnut neck shaft, heel & subtle inner label
    "splinter": "#C99A54",        # STYLE.md Lamp amber: raw pale wood splinters & brass fittings
    "tape": "#9A968C",            # Character.dc.html: matte silver-grey gaffer tape
    "tape-band": "#7E7A72",       # Character.dc.html: darker overlapping gaffer tape layer
    "patch": "#5FA39A",           # STYLE.md Spray teal: tilted rectangular sticker on lower bout
    "sticker-red": "#C8483B",     # STYLE.md Poster red: round gig sticker on body
    "hardware": "#CFC9BE",        # STYLE.md Inventory icon stroke: nickel frets & tuning pegs
    "strings": "#E2DDD2",         # STYLE.md High-tops: steel strings
}

# Overall acoustic guitar dimensions (metres), matching original ~0.64 m height and resting origin.
BODY_HEIGHT = 0.346
FRONT_Z = 0.039                   # flat-top spruce soundboard plane
BACK_Z_BOT = -0.042               # authentic acoustic body taper: deeper at lower bout (81 mm)...
BACK_Z_TOP = -0.033               # ...tapering sleekly to 72 mm at the upper neck block
BINDING_WIDTH = 0.0029            # refined slim luthier binding
BINDING_DROP = 0.0026             # crisp chamfer bevel into mahogany side rib

SOUNDHOLE_Y = 0.228
SOUNDHOLE_R = 0.036
ROSETTE_OUTER_R = 0.0435

BRIDGE_Y = 0.104
NECK_BODY_Y = 0.340               # where the neck joins the upper shoulder
NECK_SNAP_Y = 0.586               # where the neck snaps off
NECK_FRONT_Z = FRONT_Z + 0.001

# Anchor where a character grips the neck.
GRIP_Y = 0.468


def back_z_at(y: float) -> float:
    """Authentic linear luthier body-depth taper from lower bout (y=0) to upper shoulder."""
    t = max(0.0, min(1.0, y / BODY_HEIGHT))
    return BACK_Z_BOT + (BACK_Z_TOP - BACK_Z_BOT) * t


# ---------------------------------------------------------------------------
# Low-level sculpting helpers writing cleanly into lib.build.Body's bmesh
# ---------------------------------------------------------------------------


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    *,
    smooth: bool = True,
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    idx = _slot(body, part)
    for f in faces:
        f.material_index = idx
        f.smooth = smooth
    if recalc and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    cap_smooth: bool = False,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed smooth tube through equal-length `rings`."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    side_faces: list[bmesh.types.BMFace] = []
    cap_faces: list[bmesh.types.BMFace] = []

    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                side_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass

    if cap_start:
        c = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(c))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                cap_faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                pass

    if cap_end:
        c = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(c))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                cap_faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                pass

    all_faces = side_faces + cap_faces
    _paint(body, all_faces, part, smooth=smooth, recalc=True)
    for f in cap_faces:
        f.smooth = cap_smooth
    return all_faces


def add_prism(
    body: Body,
    front: Sequence[Point],
    back: Sequence[Point],
    part: str,
    *,
    smooth_sides: bool = False,
    bevel_front: float = 0.0,
    cap_back: bool = True,
) -> list[bmesh.types.BMFace]:
    """Solid extruded polygon from `back` loop to `front` loop (same winding, n >= 3)."""
    bm = body.bm
    n = len(front)
    vf = [bm.verts.new(blender(p)) for p in front]
    vb = [bm.verts.new(blender(p)) for p in back]
    side_faces: list[bmesh.types.BMFace] = []
    cap_faces: list[bmesh.types.BMFace] = []

    for i in range(n):
        j = (i + 1) % n
        try:
            side_faces.append(bm.faces.new((vb[i], vb[j], vf[j], vf[i])))
        except ValueError:
            pass

    if bevel_front > 0.0:
        cf = Vector(tuple(sum(p[k] for p in front) / n for k in range(3)))
        cb = Vector(tuple(sum(p[k] for p in back) / n for k in range(3)))
        out_dir = (cf - cb).normalized()
        v_top = [
            bm.verts.new(
                blender(tuple(cf + (Vector(p) - cf) * (1.0 - bevel_front) + out_dir * 0.0012))
            )
            for p in front
        ]
        for i in range(n):
            j = (i + 1) % n
            try:
                side_faces.append(bm.faces.new((vf[i], vf[j], v_top[j], v_top[i])))
            except ValueError:
                pass
        try:
            cap_faces.append(bm.faces.new(v_top))
        except ValueError:
            pass
    else:
        try:
            cap_faces.append(bm.faces.new(vf))
        except ValueError:
            pass

    if cap_back:
        try:
            cap_faces.append(bm.faces.new(list(reversed(vb))))
        except ValueError:
            pass

    all_faces = side_faces + cap_faces
    _paint(body, all_faces, part, smooth=False, recalc=True)
    if smooth_sides:
        for f in side_faces:
            f.smooth = True
    return all_faces


def add_flat_face(
    body: Body,
    pts: Sequence[Point],
    part: str,
    *,
    facing: Point = (0.0, 0.0, 1.0),
) -> bmesh.types.BMFace:
    """Single ultra-lean flat polygon turned cleanly toward `facing`."""
    bm = body.bm
    face = bm.faces.new([bm.verts.new(blender(p)) for p in pts])
    face.normal_update()
    if face.normal.dot(blender(facing)) < 0:
        face.normal_flip()
    face.material_index = _slot(body, part)
    face.smooth = False
    return face


def add_crowned_bar(
    body: Body,
    x0: float,
    x1: float,
    y: float,
    z_base: float,
    half_y: float,
    height: float,
    part: str,
) -> list[bmesh.types.BMFace]:
    """Crowned triangular-ridge fret wire (6 triangles instead of 10, authentic crowned shape)."""
    bm = body.bm
    v0b = bm.verts.new(blender((x0, y - half_y, z_base)))
    v1b = bm.verts.new(blender((x1, y - half_y, z_base)))
    v1t = bm.verts.new(blender((x1, y + half_y, z_base)))
    v0t = bm.verts.new(blender((x0, y + half_y, z_base)))
    v0c = bm.verts.new(blender((x0, y, z_base + height)))
    v1c = bm.verts.new(blender((x1, y, z_base + height)))
    faces = [
        bm.faces.new((v0b, v1b, v1c, v0c)),
        bm.faces.new((v1t, v0t, v0c, v1c)),
        bm.faces.new((v0t, v0b, v0c)),
        bm.faces.new((v1b, v1t, v1c)),
    ]
    return _paint(body, faces, part, smooth=False, recalc=True)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    *,
    sides: int = 4,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: Point = (0.0, 0.0, 1.0),
) -> list[bmesh.types.BMFace]:
    """Lofts a circular or elliptical tube along a 3D polyline `spine`."""
    pts = [Vector(p) for p in spine]
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n: Vector | None = None

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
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
        rings.append(
            [
                tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
                for a in (2.0 * math.pi * k / sides for k in range(sides))
            ]
        )

    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_box(
    body: Body,
    center: Point,
    half: Point,
    part: str,
    *,
    rot: Matrix | None = None,
    skip_front: bool = False,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned or rotated rectangular box centred at `center`."""
    cx, cy, cz = center
    hx, hy, hz = half
    corners = [
        Vector((sx * hx, sy * hy, sz * hz))
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]
    if rot is not None:
        corners = [rot @ c for c in corners]
    pts = [(cx + c.x, cy + c.y, cz + c.z) for c in corners]
    bm = body.bm
    vs = [bm.verts.new(blender(p)) for p in pts]
    quads = [
        (0, 1, 3, 2),
        (4, 6, 7, 5),
        (0, 4, 5, 1),
        (2, 3, 7, 6),
        (0, 2, 6, 4),
    ]
    if not skip_front:
        quads.append((1, 5, 7, 3))
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    return _paint(body, faces, part, smooth=False, recalc=True)


def add_pyramid(
    body: Body,
    base: Sequence[Point],
    tip: Point,
    part: str,
    *,
    cap_base: bool = False,
) -> list[bmesh.types.BMFace]:
    """Sharp faceted pyramid from `base` loop to `tip` (great for raw wood splinters)."""
    bm = body.bm
    vb = [bm.verts.new(blender(p)) for p in base]
    vt = bm.verts.new(blender(tip))
    faces: list[bmesh.types.BMFace] = []
    n = len(vb)
    for i in range(n):
        j = (i + 1) % n
        try:
            faces.append(bm.faces.new((vb[i], vb[j], vt)))
        except ValueError:
            pass
    if cap_base:
        try:
            faces.append(bm.faces.new(list(reversed(vb))))
        except ValueError:
            pass
    return _paint(body, faces, part, smooth=False, recalc=True)


def _catmull_rom_3d(pts: Sequence[Vector], subs: int = 2) -> list[Point]:
    """Smooth open 3D Catmull-Rom curve through `pts`."""
    out: list[Point] = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        for s in range(subs):
            t = s / subs
            t2, t3 = t * t, t * t * t
            q = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(tuple(q))
    out.append(tuple(pts[-1]))
    return out


# ---------------------------------------------------------------------------
# Equal-arc-length silky folk acoustic guitar silhouette (44 vertices)
# ---------------------------------------------------------------------------


def _catmull_rom_closed(pts: Sequence[tuple[float, float]], subs: int = 16) -> list[tuple[float, float]]:
    """Densely subdivides a closed 2D control polygon with Catmull-Rom splines."""
    n = len(pts)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p0 = Vector(pts[(i - 1) % n])
        p1 = Vector(pts[i])
        p2 = Vector(pts[(i + 1) % n])
        p3 = Vector(pts[(i + 2) % n])
        for s in range(subs):
            t = s / subs
            t2, t3 = t * t, t * t * t
            q = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append((q.x, q.y))
    return out


def _resample_open_arc(pts: Sequence[tuple[float, float]], count: int) -> list[tuple[float, float]]:
    """Resamples an open 2D polyline to `count` evenly spaced arc-length samples."""
    cum = [0.0]
    for a, b in zip(pts, pts[1:], strict=False):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = cum[-1]
    out: list[tuple[float, float]] = []
    idx = 0
    for k in range(count):
        target = total * k / (count - 1)
        while idx < len(cum) - 2 and cum[idx + 1] < target:
            idx += 1
        seg = cum[idx + 1] - cum[idx]
        t = (target - cum[idx]) / seg if seg > 1e-9 else 0.0
        x = pts[idx][0] + (pts[idx + 1][0] - pts[idx][0]) * t
        y = pts[idx][1] + (pts[idx + 1][1] - pts[idx][1]) * t
        out.append((x, y))
    return out


def sample_body_contour() -> list[tuple[float, float]]:
    """Returns a buttery-smooth, strictly symmetric, equal-arc-length 48-vertex slope-shoulder
    acoustic guitar hourglass contour (CCW), resting cleanly at y = 0.000, with continuous smooth
    curvature around the lower bout, waist, and upper shoulders."""
    # Include exact bottom (0, 0) and top (0, BODY_HEIGHT) tangents in the closed spline so the
    # spline has horizontal tangent (dy/dx = 0) across x = 0 with zero corner kinks!
    right_interior = [
        (0.058, 0.003),   # plump resting bottom arc
        (0.108, 0.032),   # lower-right curve
        (0.130, 0.092),   # widest lower bout (26.0 cm full width)
        (0.120, 0.152),   # graceful sweep into waist
        (0.086, 0.206),   # smooth acoustic waist (17.2 cm wide)
        (0.098, 0.256),   # sweep out into upper bout
        (0.100, 0.290),   # fullest upper bout (20.0 cm wide)
        (0.089, 0.318),   # buttery upper-bout rounding
        (0.064, 0.337),   # smooth slope-shoulder arc
        (0.030, 0.345),   # blending smoothly into neck block
    ]
    ctrl = (
        [(0.0, 0.0)]
        + right_interior
        + [(0.0, BODY_HEIGHT)]
        + [(-x, y) for x, y in reversed(right_interior)]
    )
    dense = _catmull_rom_closed(ctrl, subs=16)

    # First half of `dense` runs smoothly from exact (0, 0) up the +X side to exact (0, BODY_HEIGHT).
    half = len(dense) // 2
    right_dense = dense[: half + 1]
    sampled_right = _resample_open_arc(right_dense, 26)[1:-1]  # 24 evenly spaced points on +X side
    pts = sampled_right + [(-x, y) for x, y in reversed(sampled_right)]  # 48 symmetric points
    min_y = min(y for _, y in pts)
    return [(x, max(0.0, y - min_y)) for x, y in pts]


def inset_contour(
    contour: Sequence[tuple[float, float]], amount: float
) -> list[tuple[float, float]]:
    """Insets a closed CCW 2D contour inward along averaged vertex normals."""
    n = len(contour)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p_prev = Vector(contour[(i - 1) % n])
        p_curr = Vector(contour[i])
        p_next = Vector(contour[(i + 1) % n])
        e1 = (p_curr - p_prev).normalized()
        e2 = (p_next - p_curr).normalized()
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        avg = n1 + n2
        avg = n1 if avg.length < 1e-5 else avg.normalized()
        scale = min(1.20, 1.0 / max(0.65, avg.dot(n1)))
        p_in = p_curr + avg * (amount * scale)
        out.append((p_in.x, p_in.y))
    return out


# ---------------------------------------------------------------------------
# Guitar construction: tapered body, soundhole/rosette, pickguard, bridge,
# stickers, crack, neck, heel, splinters, tape, headstock & strings
# ---------------------------------------------------------------------------


def build_body_shell(body: Body) -> None:
    """Sculpts the equal-arc-length 44-segment hourglass acoustic guitar body with authentic
    acoustic depth taper, flat-top spruce soundboard, slim cream purfling bevels, smooth mahogany
    ribs, true recessed dark soundhole with warm wood lip & gold rosette, subtle muted interior
    luthier label, center backstrip, and teardrop heel cap."""
    bm = body.bm
    outer = sample_body_contour()
    inner = inset_contour(outer, BINDING_WIDTH)
    n = len(outer)

    z_front = FRONT_Z
    z_front_rib = FRONT_Z - BINDING_DROP

    r_back_in = [bm.verts.new(blender((x, y, back_z_at(y)))) for x, y in inner]
    r_back_out = [bm.verts.new(blender((x, y, back_z_at(y) + BINDING_DROP))) for x, y in outer]
    r_front_out = [bm.verts.new(blender((x, y, z_front_rib))) for x, y in outer]
    r_front_in = [bm.verts.new(blender((x, y, z_front))) for x, y in inner]

    back_bind_faces: list[bmesh.types.BMFace] = []
    rib_faces: list[bmesh.types.BMFace] = []
    front_bind_faces: list[bmesh.types.BMFace] = []

    for i in range(n):
        j = (i + 1) % n
        back_bind_faces.append(bm.faces.new((r_back_in[i], r_back_in[j], r_back_out[j], r_back_out[i])))
        rib_faces.append(bm.faces.new((r_back_out[i], r_back_out[j], r_front_out[j], r_front_out[i])))
        front_bind_faces.append(bm.faces.new((r_front_out[i], r_front_out[j], r_front_in[j], r_front_in[i])))

    # Tapered planar back plate (zero diagonal shading artifacts).
    back_pole = bm.verts.new(blender((0.0, 0.175, back_z_at(0.175))))
    back_faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        back_faces.append(bm.faces.new((back_pole, r_back_in[j], r_back_in[i])))

    # Flat front soundboard with true recessed circular soundhole, warm wood lip, and gold rosette.
    angles = [math.atan2(y - SOUNDHOLE_Y, x) for x, y in inner]
    r_ros_out = []
    r_ros_in = []
    r_hole_lip = []
    r_hole_bot = []
    hole_depth = 0.020

    for ang in angles:
        ca, sa = math.cos(ang), math.sin(ang)
        r_ros_out.append(
            bm.verts.new(blender((ROSETTE_OUTER_R * ca, SOUNDHOLE_Y + ROSETTE_OUTER_R * sa, z_front)))
        )
        r_ros_in.append(
            bm.verts.new(blender((SOUNDHOLE_R * ca, SOUNDHOLE_Y + SOUNDHOLE_R * sa, z_front)))
        )
        r_hole_lip.append(
            bm.verts.new(blender((SOUNDHOLE_R * ca, SOUNDHOLE_Y + SOUNDHOLE_R * sa, z_front - 0.0026)))
        )
        r_hole_bot.append(
            bm.verts.new(
                blender((SOUNDHOLE_R * 0.96 * ca, SOUNDHOLE_Y + SOUNDHOLE_R * 0.96 * sa, z_front - hole_depth))
            )
        )

    hole_center = bm.verts.new(blender((0.0, SOUNDHOLE_Y, z_front - hole_depth)))

    top_faces: list[bmesh.types.BMFace] = []
    rosette_faces: list[bmesh.types.BMFace] = []
    lip_faces: list[bmesh.types.BMFace] = []
    cavity_faces: list[bmesh.types.BMFace] = []

    for i in range(n):
        j = (i + 1) % n
        top_faces.append(bm.faces.new((r_front_in[i], r_front_in[j], r_ros_out[j], r_ros_out[i])))
        rosette_faces.append(bm.faces.new((r_ros_out[i], r_ros_out[j], r_ros_in[j], r_ros_in[i])))
        lip_faces.append(bm.faces.new((r_ros_in[i], r_ros_in[j], r_hole_lip[j], r_hole_lip[i])))
        cavity_faces.append(bm.faces.new((r_hole_lip[i], r_hole_lip[j], r_hole_bot[j], r_hole_bot[i])))
        cavity_faces.append(bm.faces.new((r_hole_bot[i], r_hole_bot[j], hole_center)))

    all_shell = (
        back_faces + back_bind_faces + rib_faces + front_bind_faces
        + top_faces + rosette_faces + lip_faces + cavity_faces
    )
    _paint(body, all_shell, "guitar", smooth=False, recalc=True)

    for f in back_bind_faces + front_bind_faces:
        f.material_index = _slot(body, "binding")
        f.smooth = True
    for f in rib_faces:
        f.material_index = _slot(body, "guitar-sides")
        f.smooth = True
    for f in rosette_faces:
        f.material_index = _slot(body, "rosette")
        f.smooth = False
    for f in lip_faces:
        f.material_index = _slot(body, "guitar-sides")
        f.smooth = True
    for f in cavity_faces:
        f.material_index = _slot(body, "soundhole")
        f.smooth = False

    # Subtle antique-toned interior maker's label tucked deep inside the dark soundhole cavity
    # (walnut tone so the soundhole stays boldly dark & readable even at room-camera distance!).
    z_lbl = z_front - hole_depth + 0.0010
    add_flat_face(
        body,
        [
            (-0.013, SOUNDHOLE_Y - 0.007, z_lbl),
            (0.013, SOUNDHOLE_Y - 0.007, z_lbl),
            (0.013, SOUNDHOLE_Y + 0.007, z_lbl),
            (-0.013, SOUNDHOLE_Y + 0.007, z_lbl),
        ],
        "guitar-neck",
        facing=(0.0, 0.0, 1.0),
    )

    # Decorative mahogany center backstrip running cleanly along the tapered back plate.
    back_normal = (0.0, (BACK_Z_BOT - BACK_Z_TOP) / BODY_HEIGHT, -1.0)
    add_flat_face(
        body,
        [
            (-0.0055, 0.009, back_z_at(0.009) - 0.0008),
            (-0.0055, BODY_HEIGHT - 0.008, back_z_at(BODY_HEIGHT - 0.008) - 0.0008),
            (0.0055, BODY_HEIGHT - 0.008, back_z_at(BODY_HEIGHT - 0.008) - 0.0008),
            (0.0055, 0.009, back_z_at(0.009) - 0.0008),
        ],
        "guitar-sides",
        facing=back_normal,
    )

    # Classic acoustic teardrop heel-cap extending cleanly across the upper rim to meet the heel!
    hc_pts = [
        (-0.017, BODY_HEIGHT),
        (0.017, BODY_HEIGHT),
        (0.013, BODY_HEIGHT - 0.018),
        (0.000, BODY_HEIGHT - 0.026),
        (-0.013, BODY_HEIGHT - 0.018),
    ]
    add_prism(
        body,
        [(x, y, back_z_at(y) - 0.0014) for x, y in hc_pts],
        [(x, y, back_z_at(y) + 0.0030) for x, y in hc_pts],
        "bridge",
        cap_back=False,
    )


def build_bridge(body: Body) -> list[Point]:
    """Sculpts a classic acoustic belly-bridge with tapered wings, angled bone saddle, and 5 pins.
    Returns the 5 string anchor points across the saddle from bass (-X) to treble (+X)."""
    pts_2d = [
        (-0.052, BRIDGE_Y + 0.007),
        (-0.052, BRIDGE_Y - 0.007),
        (-0.028, BRIDGE_Y - 0.013),
        (0.000, BRIDGE_Y - 0.015),
        (0.028, BRIDGE_Y - 0.013),
        (0.052, BRIDGE_Y - 0.007),
        (0.052, BRIDGE_Y + 0.007),
        (0.026, BRIDGE_Y + 0.009),
        (-0.026, BRIDGE_Y + 0.009),
    ]
    z0 = FRONT_Z - 0.001
    front = [(x, y, FRONT_Z + (0.0075 if abs(x) < 0.032 else 0.0048)) for x, y in pts_2d]
    back = [(x, y, z0) for x, y in pts_2d]
    add_prism(body, front, back, "bridge", bevel_front=0.14, cap_back=False)

    # Compensated angled bone saddle bar sitting proud in the bridge slot.
    sx0, sx1 = -0.027, 0.027
    sy0, sy1 = BRIDGE_Y + 0.0022, BRIDGE_Y + 0.0044
    z_sad = FRONT_Z + 0.0102
    z_sad_b = FRONT_Z + 0.0050
    sad_2d = [
        (sx0, sy0 - 0.0016),
        (sx1, sy1 - 0.0016),
        (sx1, sy1 + 0.0016),
        (sx0, sy0 + 0.0016),
    ]
    add_prism(
        body,
        [(x, y, z_sad) for x, y in sad_2d],
        [(x, y, z_sad_b) for x, y in sad_2d],
        "binding",
        cap_back=False,
    )

    # 5 crisp bone bridge pins behind the saddle + string departure points on the saddle.
    string_anchors: list[Point] = []
    n_strings = 5
    for i in range(n_strings):
        t = i / (n_strings - 1)
        x = sx0 + 0.004 + (sx1 - sx0 - 0.008) * t
        sy = sy0 + (sy1 - sy0) * t
        string_anchors.append((x, sy, z_sad + 0.0006))
        py = BRIDGE_Y - 0.0058
        pz0 = FRONT_Z + 0.0068
        add_pyramid(
            body,
            [
                (x - 0.0020, py - 0.0020, pz0),
                (x + 0.0020, py - 0.0020, pz0),
                (x + 0.0020, py + 0.0020, pz0),
                (x - 0.0020, py + 0.0020, pz0),
            ],
            (x, py, pz0 + 0.0032),
            "binding",
        )

    return string_anchors


def build_stickers_and_crack(body: Body) -> None:
    """Adds authentic soundboard character details:
    1. Silky-curved classic tortoiseshell teardrop pickguard hugging the right rosette arc
    2. Jagged lightning-bolt crack starting at the left bout rim with a small side fork
    3. Tilted spray-teal indie band sticker with a cream stripe on the lower-left bout
    4. Round poster-red gig sticker with jaunty gold star on the lower-right bout."""
    z_top = FRONT_Z

    # 1. Silky curved acoustic tortoiseshell teardrop pickguard hugging the rosette's right arc!
    pg_arc: list[tuple[float, float]] = []
    r_inner = ROSETTE_OUTER_R + 0.0020
    # Smooth concave inner edge hugging the rosette from -58° up to +40°
    for k in range(7):
        ang = math.radians(-58.0 + 98.0 * k / 6.0)
        pg_arc.append((r_inner * math.cos(ang), SOUNDHOLE_Y + r_inner * math.sin(ang)))
    # Silky outer teardrop belly curving gracefully along the right waist
    pg_arc.extend(
        [
            (0.049, 0.256),
            (0.062, 0.242),
            (0.071, 0.222),
            (0.073, 0.200),
            (0.068, 0.180),
            (0.056, 0.167),
            (0.042, 0.164),
            (0.030, 0.174),
        ]
    )
    add_flat_face(body, [(x, y, z_top + 0.0009) for x, y in pg_arc], "pickguard")

    # 2. Jagged dark wood crack starting cleanly at the left rim (impact damage!).
    crack_path = [
        (-0.092, 0.252),
        (-0.070, 0.236),
        (-0.077, 0.214),
        (-0.056, 0.190),
        (-0.066, 0.168),
        (-0.044, 0.140),
    ]
    crack_widths = [0.0032, 0.0028, 0.0026, 0.0024, 0.0019, 0.0008]
    left_e: list[tuple[float, float]] = []
    right_e: list[tuple[float, float]] = []
    for i, (cx, cy) in enumerate(crack_path):
        if i == 0:
            dx, dy = crack_path[1][0] - cx, crack_path[1][1] - cy
        elif i == len(crack_path) - 1:
            dx, dy = cx - crack_path[-2][0], cy - crack_path[-2][1]
        else:
            dx = crack_path[i + 1][0] - crack_path[i - 1][0]
            dy = crack_path[i + 1][1] - crack_path[i - 1][1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        w = crack_widths[i]
        left_e.append((cx + nx * w, cy + ny * w))
        right_e.append((cx - nx * w, cy - ny * w))

    for i in range(len(crack_path) - 1):
        quad = [left_e[i], right_e[i], right_e[i + 1], left_e[i + 1]]
        add_prism(
            body,
            [(x, y, z_top + 0.0014) for x, y in quad],
            [(x, y, z_top - 0.0006) for x, y in quad],
            "crack",
            cap_back=False,
        )

    # Hairline secondary crack fork branching toward the soundhole.
    fork = [(-0.058, 0.191), (-0.041, 0.195), (-0.040, 0.192), (-0.056, 0.188)]
    add_flat_face(body, [(x, y, z_top + 0.0013) for x, y in fork], "crack")

    # 3. Tilted spray-teal sticker on the lower-left bout (generous margin from binding!) + cream stripe.
    px, py = -0.066, 0.075
    ang = math.radians(-16.0)
    ca, sa = math.cos(ang), math.sin(ang)

    def pt_patch(lx: float, ly: float) -> tuple[float, float]:
        return (px + lx * ca - ly * sa, py + lx * sa + ly * ca)

    hw, hh = 0.025, 0.017
    patch_2d = [pt_patch(lx, ly) for lx, ly in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    add_prism(
        body,
        [(x, y, z_top + 0.0016) for x, y in patch_2d],
        [(x, y, z_top - 0.0004) for x, y in patch_2d],
        "patch",
        cap_back=False,
    )
    stripe_2d = [
        pt_patch(lx, ly)
        for lx, ly in ((-hw * 0.80, -0.0034), (hw * 0.80, -0.0034), (hw * 0.80, 0.0034), (-hw * 0.80, 0.0034))
    ]
    add_flat_face(body, [(x, y, z_top + 0.0022) for x, y in stripe_2d], "binding")

    # 4. Round poster-red gig sticker on the lower-right bout + jaunty tilted gold star!
    rx, ry = 0.074, 0.120
    rad = 0.023
    red_2d = [
        (rx + rad * math.cos(2.0 * math.pi * k / 12), ry + rad * math.sin(2.0 * math.pi * k / 12))
        for k in range(12)
    ]
    add_prism(
        body,
        [(x, y, z_top + 0.0016) for x, y in red_2d],
        [(x, y, z_top - 0.0004) for x, y in red_2d],
        "sticker-red",
        cap_back=False,
    )
    star_2d = []
    for k in range(10):
        r_s = 0.0128 if k % 2 == 0 else 0.0052
        a_s = math.radians(102.0) + 2.0 * math.pi * k / 10.0
        star_2d.append((rx + r_s * math.cos(a_s), ry + r_s * math.sin(a_s)))
    add_flat_face(body, [(x, y, z_top + 0.0022) for x, y in star_2d], "rosette")


def build_neck_and_fretboard(body: Body) -> list[Point]:
    """Sculpts the rounded C/D-profile walnut neck, seamless external acoustic neck heel merging
    cleanly into the tapered body back & teardrop heel cap, brass strap button, rosewood fretboard
    extending onto the soundboard to the rosette, crowned frets, pearloid dots & wood splinters."""
    # Rounded C/D-profile neck shaft (7-point smooth rounded back).
    neck_ys = [NECK_BODY_Y - 0.002, 0.455, NECK_SNAP_Y]
    neck_rings: list[list[Point]] = []
    for y in neck_ys:
        t = max(0.0, min(1.0, (y - NECK_BODY_Y) / (NECK_SNAP_Y - NECK_BODY_Y)))
        hw = 0.0185 - 0.0035 * t
        depth = 0.0195 - 0.0030 * t
        z_f = NECK_FRONT_Z - 0.0030
        neck_rings.append(
            [
                (hw, y, z_f),
                (hw * 0.92, y, z_f - depth * 0.42),
                (hw * 0.62, y, z_f - depth * 0.84),
                (0.0, y, z_f - depth * 1.00),
                (-hw * 0.62, y, z_f - depth * 0.84),
                (-hw * 0.92, y, z_f - depth * 0.42),
                (-hw, y, z_f),
            ]
        )
    add_loft(body, neck_rings, "guitar-neck", cap_start=True, cap_end=True, smooth=True)

    # Seamless sculptural acoustic neck heel flowing down over the top binding directly into the
    # dark teardrop heel cap on the back plate (ZERO white binding slit in back view!).
    z_top_back = back_z_at(BODY_HEIGHT)
    heel_specs = [
        (0.394, 0.0172, NECK_FRONT_Z - 0.0215, 0.56),
        (0.376, 0.0178, NECK_FRONT_Z - 0.0265, 0.60),
        (0.360, 0.0185, 0.0010, 0.66),
        (0.349, 0.0188, z_top_back - 0.0005, 0.78),
        (0.340, 0.0182, z_top_back - 0.0013, 0.85),
    ]
    heel_rings: list[list[Point]] = []
    z_hf = NECK_FRONT_Z - 0.0035
    for y, hw, z_b, shoulder_w in heel_specs:
        d = z_hf - z_b
        heel_rings.append(
            [
                (hw, y, z_hf),
                (hw * 0.92, y, z_hf - d * 0.48),
                (hw * shoulder_w, y, z_b + d * 0.06),
                (0.0, y, z_b),
                (-hw * shoulder_w, y, z_b + d * 0.06),
                (-hw * 0.92, y, z_hf - d * 0.48),
                (-hw, y, z_hf),
            ]
        )
    add_loft(body, heel_rings, "guitar-neck", cap_start=False, cap_end=True, smooth=True)

    # Brass strap button mounted cleanly perpendicular to the curved acoustic neck heel!
    add_tube(
        body,
        [
            (0.0, 0.357, -0.008),
            (0.0, 0.359, -0.020),
            (0.0, 0.360, -0.024),
        ],
        [0.0038, 0.0028, 0.0048],
        "splinter",
        sides=5,
        cap_start=False,
        smooth=True,
    )

    # Rosewood fretboard extending cleanly onto the soundboard down to the gold rosette rim.
    fb_y0 = SOUNDHOLE_Y + ROSETTE_OUTER_R + 0.002
    fb_y1 = NECK_SNAP_Y + 0.003
    fb_hw0 = 0.0205
    fb_hw1 = 0.0155
    fb_z_front = NECK_FRONT_Z + 0.0022
    fb_z_back = NECK_FRONT_Z - 0.0040
    fb_2d = [(-fb_hw0, fb_y0), (fb_hw0, fb_y0), (fb_hw1, fb_y1), (-fb_hw1, fb_y1)]
    add_prism(
        body,
        [(x, y, fb_z_front) for x, y in fb_2d],
        [(x, y, fb_z_back) for x, y in fb_2d],
        "bridge",
        bevel_front=0.06,
        cap_back=False,
    )

    # 8 crowned nickel-silver frets spaced logarithmically up the fretboard right up to the tape!
    fret_ys = [0.292, 0.314, 0.338, 0.364, 0.394, 0.426, 0.461, 0.499]
    for fy in fret_ys:
        t = (fy - fb_y0) / (fb_y1 - fb_y0)
        fhw = (fb_hw0 + (fb_hw1 - fb_hw0) * t) * 0.96
        add_crowned_bar(body, -fhw, fhw, fy, fb_z_front - 0.0001, 0.0016, 0.0018, "hardware")

    # 3 crisp pearloid fretboard inlay dots (between frets 3-4, 5-6, 7-8).
    for dy in (0.351, 0.410, 0.480):
        add_flat_face(
            body,
            [
                (-0.0025, dy - 0.0025, fb_z_front + 0.0011),
                (0.0025, dy - 0.0025, fb_z_front + 0.0011),
                (0.0025, dy + 0.0025, fb_z_front + 0.0011),
                (-0.0025, dy + 0.0025, fb_z_front + 0.0011),
            ],
            "binding",
        )

    # Jagged exposed pale-amber wood splinters bursting out of the top of the snapped neck!
    splinters = [
        (-0.011, NECK_FRONT_Z - 0.006, 0.0055, 0.0050, -0.003, 0.022, 0.001, "splinter"),
        (-0.003, NECK_FRONT_Z - 0.011, 0.0065, 0.0058, 0.001, 0.028, -0.002, "splinter"),
        (0.005, NECK_FRONT_Z - 0.006, 0.0055, 0.0050, 0.003, 0.020, 0.002, "splinter"),
        (0.012, NECK_FRONT_Z - 0.010, 0.0045, 0.0045, 0.004, 0.016, -0.001, "guitar-neck"),
    ]
    y0 = NECK_SNAP_Y - 0.004
    for sx, sz, sw, sd, tdx, tdy, tdz, part in splinters:
        base = [
            (sx - sw, y0, sz - sd),
            (sx + sw, y0, sz - sd),
            (sx + sw, y0, sz + sd),
            (sx - sw, y0, sz + sd),
        ]
        add_pyramid(body, base, (sx + tdx, y0 + tdy, sz + tdz), part)

    # Return string anchors at the snap edge of the fretboard.
    n_strings = 5
    return [
        (-0.0115 + 0.0230 * (i / (n_strings - 1)), NECK_SNAP_Y + 0.002, fb_z_front + 0.0038)
        for i in range(n_strings)
    ]


def build_gaffer_tape(body: Body) -> None:
    """Chunky multi-layered matte silver gaffer tape wrapped unevenly around the broken neck
    in the canonical Character.dc.html tones (#9A968C + #7E7A72), with crisp opposing wrap angles
    and a softly curling peeled tape flap."""
    z_mid = NECK_FRONT_Z - 0.0072
    bands = [
        # (y_center, half_h, tilt_z_deg, rx, rz, part)
        (0.525, 0.014, 9.5, 0.0250, 0.0162, "tape"),
        (0.549, 0.016, -9.0, 0.0268, 0.0174, "tape-band"),
        (0.571, 0.012, 6.5, 0.0242, 0.0156, "tape"),
    ]
    sides = 8
    for yc, hh, tilt_deg, rx, rz, part in bands:
        tilt = math.radians(tilt_deg)
        ct, st = math.cos(tilt), math.sin(tilt)
        rings: list[list[Point]] = []
        for dy, scale in ((-hh, 0.96), (hh, 1.02)):
            ring_pts: list[Point] = []
            for k in range(sides):
                a = 2.0 * math.pi * k / sides
                lx = rx * scale * math.cos(a)
                lz = rz * scale * math.sin(a)
                max_z = NECK_FRONT_Z + 0.0040 - z_mid
                if lz > max_z:
                    lz = max_z
                wx = lx * ct - dy * st
                wy = yc + lx * st + dy * ct
                ring_pts.append((wx, wy, z_mid + lz))
            rings.append(ring_pts)
        add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=True)

    # Two-segment curled peeling gaffer tape tab lifting organically off the right edge!
    t0 = [(0.024, 0.541, z_mid + 0.006), (0.036, 0.537, z_mid + 0.010), (0.038, 0.553, z_mid + 0.009), (0.024, 0.557, z_mid + 0.006)]
    t1 = [(0.036, 0.537, z_mid + 0.010), (0.045, 0.530, z_mid + 0.017), (0.047, 0.546, z_mid + 0.016), (0.038, 0.553, z_mid + 0.009)]
    for seg in (t0, t1):
        back = [(x, y, z - 0.0020) for x, y, z in seg]
        add_prism(body, seg, back, "tape")


def build_dangling_headstock(body: Body) -> list[Point]:
    """Sculpts the snapped-off headstock hanging crookedly down-left (-X) across a clear
    visible fracture gap from the neck break, with exposed splinters, cream nut, subtle gold
    luthier diamond crest, and 6 sleek tuning machines (3 per side)."""
    pivot = Vector((-0.029, 0.610, NECK_FRONT_Z - 0.004))
    rot = (
        Matrix.Rotation(math.radians(124.0), 3, "Z")
        @ Matrix.Rotation(math.radians(14.0), 3, "X")
        @ Matrix.Rotation(math.radians(-12.0), 3, "Y")
    )

    def hs(lx: float, ly: float, lz: float) -> Point:
        v = pivot + rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    hs_2d = [
        (-0.016, 0.000),
        (0.016, 0.000),
        (0.023, 0.016),
        (0.026, 0.088),
        (0.017, 0.098),
        (0.000, 0.100),
        (-0.017, 0.098),
        (-0.026, 0.088),
        (-0.023, 0.016),
    ]
    add_prism(
        body,
        [hs(x, y, 0.0065) for x, y in hs_2d],
        [hs(x, y, -0.0065) for x, y in hs_2d],
        "bridge",
        bevel_front=0.08,
    )

    # Cream bone nut across the base of the headstock.
    nut_2d = [(-0.0165, 0.003), (0.0165, 0.003), (0.0165, 0.0085), (-0.0165, 0.0085)]
    add_prism(
        body,
        [hs(x, y, 0.0105) for x, y in nut_2d],
        [hs(x, y, 0.0055) for x, y in nut_2d],
        "binding",
        cap_back=False,
    )

    # Subtle gold luthier crest diamond inlay near top of headstock face.
    inlay_2d = [(0.0, 0.084), (0.0058, 0.090), (0.0, 0.096), (-0.0058, 0.090)]
    add_flat_face(
        body,
        [hs(x, y, 0.0086) for x, y in inlay_2d],
        "rosette",
        facing=tuple(rot @ Vector((0.0, 0.0, 1.0))),
    )

    # Matching sharp pale-wood splinters sticking out of the broken stub end (ly < 0).
    for sx, sw, tip_len in ((-0.009, 0.0045, 0.019), (0.000, 0.0052, 0.024), (0.009, 0.0045, 0.016)):
        base = [
            hs(sx - sw, 0.003, -0.005),
            hs(sx + sw, 0.003, -0.005),
            hs(sx + sw, 0.003, 0.005),
            hs(sx - sw, 0.003, 0.005),
        ]
        add_pyramid(body, base, hs(sx, -tip_len, 0.0), "splinter")

    # 6 tuning machines (3 per side): front brass capstans + sleek back housings + bold paddle buttons!
    peg_ys = (0.030, 0.056, 0.082)
    post_anchors: list[Point] = []
    for side in (-1.0, 1.0):
        for idx, py in enumerate(peg_ys):
            px = side * 0.015
            add_tube(
                body,
                [hs(px, py, 0.005), hs(px, py, 0.0145)],
                [0.0032, 0.0026],
                "splinter",
                sides=4,
                cap_start=False,
                smooth=False,
            )
            if idx == 0:
                post_anchors.append(hs(px, py, 0.0135))
            add_box(
                body,
                hs(px, py, -0.0084),
                (0.0040, 0.0044, 0.0024),
                "hardware",
                rot=rot,
                skip_front=True,
            )
            edge_x = side * 0.023
            btn_x = side * 0.035
            add_tube(
                body,
                [hs(edge_x, py, -0.004), hs(btn_x, py, -0.004)],
                [0.0019, 0.0019],
                "hardware",
                sides=3,
                cap_start=False,
                cap_end=False,
                smooth=False,
            )
            bx0 = btn_x - side * 0.001
            bx1 = btn_x + side * 0.011
            bm_x = (bx0 + bx1) * 0.5
            pad_2d = [
                (bx0, py - 0.0042),
                (bm_x, py - 0.0068),
                (bx1, py - 0.0042),
                (bx1, py + 0.0042),
                (bm_x, py + 0.0068),
                (bx0, py + 0.0042),
            ]
            if side < 0:
                pad_2d = list(reversed(pad_2d))
            add_prism(
                body,
                [hs(x, y, -0.0010) for x, y in pad_2d],
                [hs(x, y, -0.0070) for x, y in pad_2d],
                "hardware",
            )

    return post_anchors


def build_strings(
    body: Body,
    bridge_pts: Sequence[Point],
    snap_pts: Sequence[Point],
    headstock_posts: Sequence[Point],
) -> None:
    """Adds crisp, lean 3-sided individual strings:
    - 4 taut strings from bridge across the recessed soundhole up the fretboard to the snap
    - 2 distinct slack catenary strings visibly suspending the broken headstock across the gap
    - 1 springy open 3D helical snapped string sweeping gracefully off the bridge (clean curved
      arc in front, 3/4, side AND back views!)
    - 1 lively open-S snapped whip-end curling off the top break."""
    for i in range(4):
        b = Vector(bridge_pts[i])
        s = Vector(snap_pts[i])
        r = 0.00160 - 0.00010 * i
        add_tube(
            body,
            [tuple(b), tuple(s)],
            [r, r],
            "strings",
            sides=3,
            cap_start=False,
            cap_end=False,
            smooth=False,
        )

    post_a, post_b = Vector(headstock_posts[0]), Vector(headstock_posts[1])
    low_post, high_post = (post_a, post_b) if post_a.y < post_b.y else (post_b, post_a)

    connect_pairs = [
        (Vector(snap_pts[0]), low_post, Vector((-0.016, -0.004, 0.016))),
        (Vector(snap_pts[3]), high_post, Vector((-0.008, 0.025, 0.012))),
    ]
    for p0, p1, arch in connect_pairs:
        ctrl = p0.lerp(p1, 0.45) + arch
        spine = [
            tuple((1 - t) ** 2 * p0 + 2 * (1 - t) * t * ctrl + t ** 2 * p1)
            for t in (k / 5 for k in range(6))
        ]
        add_tube(body, spine, [0.0016] * len(spine), "strings", sides=3, smooth=True)

    # Graceful open 3D helical spring leaving the right side of the bridge!
    # Sweeps cleanly outward (+Z and +X), rising into an airy springy curl (zero flat hairpin in side view!).
    b4 = Vector(bridge_pts[4])
    curl_ctrl = [
        b4,
        Vector((0.056, 0.095, FRONT_Z + 0.020)),
        Vector((0.114, 0.096, FRONT_Z + 0.036)),
        Vector((0.158, 0.124, FRONT_Z + 0.036)),
        Vector((0.174, 0.166, FRONT_Z + 0.018)),
        Vector((0.155, 0.200, FRONT_Z - 0.002)),
        Vector((0.128, 0.192, FRONT_Z + 0.008)),
        Vector((0.127, 0.168, FRONT_Z + 0.024)),
        Vector((0.146, 0.163, FRONT_Z + 0.032)),
    ]
    curl_pts = _catmull_rom_3d(curl_ctrl, subs=2)
    add_tube(body, curl_pts, [0.00175] * len(curl_pts), "strings", sides=3, smooth=True)

    # Lively open S-curl whip-end of the snapped string springing out-and-up-right at the neck break!
    s4 = Vector(snap_pts[4])
    whip_ctrl = [
        s4 + Vector((0.0, -0.012, 0.0)),
        s4 + Vector((0.010, 0.008, 0.006)),
        s4 + Vector((0.027, 0.022, 0.010)),
        s4 + Vector((0.044, 0.020, 0.006)),
        s4 + Vector((0.048, 0.006, 0.000)),
        s4 + Vector((0.038, 0.001, 0.006)),
    ]
    whip_pts = _catmull_rom_3d(whip_ctrl, subs=2)
    add_tube(body, whip_pts, [0.00155] * len(whip_pts), "strings", sides=3, smooth=True)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    body = Body(materials)

    build_body_shell(body)
    bridge_pts = build_bridge(body)
    build_stickers_and_crack(body)
    snap_pts = build_neck_and_fretboard(body)
    build_gaffer_tape(body)
    headstock_posts = build_dangling_headstock(body)
    build_strings(body, bridge_pts, snap_pts, headstock_posts)

    guitar_object = body.finish("broken-guitar")
    anchor("anchor_grip", (0.0, GRIP_Y, 0.0))

    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(guitar_object, os.path.abspath(args.previews), 0.75, "opening")


main()
