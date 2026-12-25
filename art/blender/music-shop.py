"""Inside the music shop on the High Street. docs/design/rooms/music-shop.svg is the layout: the
green door back out to the street on the left, guitars hanging on the dark blue walls, the
counter, and the rack of strings on the wall behind it, its last string gone. story/CANON.md
(Places) describes it.

    blender -b --factory-startup --python art/blender/music-shop.py -- \\
        --out frontend/public/models/scenes/music-shop.glb \\
        [--previews docs/screenshots/blender/music-shop]

Built from scratch every run, in glTF axes, metres, placed in the reference art's scene pixels
through `cam_main` (lib/scene.py).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

# STYLE.md's indie dusk palette and the music-shop reference tones.
COLOURS = {
    "boards": "#4A3A30",
    "boards-alt": "#43342B",
    "board-seams": "#3A2E26",
    "doormat": "#8A7558",
    "doormat-trim": "#5A4634",
    "wall": "#2E3A52",
    "wall-deep": "#26304A",
    "wainscot": "#4A3A30",
    "wainscot-panel": "#3E3028",
    "pilaster": "#3A2E26",
    "rail": "#6E4628",
    "skirting": "#3A2E26",
    "cornice": "#2A1C1A",
    "door-frame": "#2A1C1A",
    "green-door": "#2F4A36",
    "door-panel": "#23382F",
    "door-trim": "#1E3027",
    "dusk": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "window-glow": "#E8B566",
    "glass-sheen": "#4A5A74",
    "glazing": "#2A1C1A",
    "brass": "#C9A86A",
    "chrome": "#A9A6B2",
    "iron": "#1E1E24",
    "guitar": "#8A5A34",
    "mahogany": "#6E4038",
    "spruce": "#C99A54",
    "red-guitar": "#C8483B",
    "teal-guitar": "#5FA39A",
    "cream-binding": "#E8E4DC",
    "tortoise": "#5A332D",
    "fretboard": "#3A2E26",
    "headstock": "#2A1C1A",
    "sound-hole": "#16161A",
    "pickup": "#16161A",
    "strings-wire": "#CFC9BE",
    "hook": "#16161A",
    "batten": "#6E4628",
    "counter": "#8A5A34",
    "counter-top": "#6E4628",
    "counter-panel": "#6E4628",
    "counter-recess": "#5A3A22",
    "plinth": "#2A1C1A",
    "till": "#5E5A62",
    "till-dark": "#3A3C46",
    "till-keys": "#E8E4DC",
    "till-display": "#5FA39A",
    "rack": "#D9CDB4",
    "rack-frame": "#2A1C1A",
    "rack-slat": "#A9A6B2",
    "ink": "#2A1C1A",
    "peg": "#4A464E",
    "price-tag": "#C8483B",
    "amp": "#1E1E24",
    "amp-grille": "#4A464E",
    "amp-trim": "#C9C0AE",
    "knob": "#E3C58A",
    "jewel-red": "#C8483B",
    "poster": "#8A7FA8",
    "flyer-paper": "#D9CDB4",
    "sign-gold": "#E3C58A",
    "lamp-shade": "#C99A54",
    "lamp-liner": "#E8B566",
    "bulb": "#FFE3A0",
    "cord": "#16161A",
    "vinyl": "#1C1D22",
    "leaf": "#3E5E44",
    "case-leather": "#4A3A30",
    "case-tweed": "#8A7558",
}

#: The room's left side, in pixels at the back wall: where its left wall stands, more than MARGIN
#: (3 m) past the edge of the view (lib/scene.py, Room.sides()). Its right wall is the corner the
#: art shows at 1254, carried on to the front of the room (MusicShop.shell()).
LEFT, RIGHT = -440, 1580
#: The top of the back wall, above the view. There is no ceiling: the renderer's key light
#: shines down from above it, and a ceiling would throw the whole room into its shadow.
TOP = -120
#: The row of the cornice along the back wall, at the top of the view.
CORNICE = 14
#: The row the guitars hang from, on hooks in the batten along the wall.
HOOKS = 140
#: The guitars on the walls, after the art's five: (pixel column, shape, body material).
GUITARS = (
    (294, "dreadnought", "guitar"),
    (390, "flying-v", "red-guitar"),
    (486, "cutaway-acoustic", "spruce"),
    (582, "archtop", "guitar"),
    (1052, "single-cut", "teal-guitar"),
)
#: How much larger than life the guitars hang, as the art draws them, so they read from the door.
GUITAR_SCALE = 1.35
#: The counter's front on the boards (the art's row 520), how deep it is, and its top/underside
#: rows (lowered to ~0.85 m waist height, #397).
COUNTER_ROW, COUNTER_DEPTH, COUNTER_TOP, COUNTER_UNDER = 520, 0.6, 404, 416
#: Where the two lamps hang: their depth, between the counter and the walk line.
LAMP_DEPTH = -1.6


# ---------------------------------------------------------------------------
# Sculpting primitives writing directly into lib.build.Body's bmesh
# ---------------------------------------------------------------------------


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint_faces(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    *,
    smooth: bool = False,
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = [f for f in faces if f.is_valid]
    slot = _ensure_slot(body, part)
    for f in faces:
        f.material_index = slot
        f.smooth = smooth
    if recalc and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def _rot_matrix(rot_xyz: tuple[float, float, float]) -> Matrix:
    """Rotation matrix in glTF axes (X, then Y, then Z, in degrees)."""
    rx, ry, rz = (math.radians(a) for a in rot_xyz)
    return (
        Matrix.Rotation(rz, 3, "Z")
        @ Matrix.Rotation(ry, 3, "Y")
        @ Matrix.Rotation(rx, 3, "X")
    )


def _xform_point(
    p: Point,
    rot_xyz: tuple[float, float, float] | None,
    pivot: Point | None,
) -> Point:
    if rot_xyz is None or rot_xyz == (0.0, 0.0, 0.0):
        return p
    pv = Vector(pivot if pivot is not None else (0.0, 0.0, 0.0))
    v = Vector(p) - pv
    v = _rot_matrix(rot_xyz) @ v + pv
    return (v.x, v.y, v.z)


def add_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    segs: int = 2,
    smooth_bevel: bool = True,
    rot_xyz: tuple[float, float, float] | None = None,
    pivot: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """A solid box in glTF coordinates, optionally bevelled and rotated around `pivot`."""
    bm = body.bm
    existing_faces = set(bm.faces)
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    corners = [
        (x0, y0, z0),
        (x1, y0, z0),
        (x1, y1, z0),
        (x0, y1, z0),
        (x0, y0, z1),
        (x1, y0, z1),
        (x1, y1, z1),
        (x0, y1, z1),
    ]
    pv = pivot if pivot is not None else ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5)
    verts = [bm.verts.new(blender(_xform_point(c, rot_xyz, pv))) for c in corners]
    quad_idx = (
        (0, 3, 2, 1),  # -Z
        (4, 5, 6, 7),  # +Z
        (0, 1, 5, 4),  # -Y
        (2, 3, 7, 6),  # +Y
        (0, 4, 7, 3),  # -X
        (1, 2, 6, 5),  # +X
    )
    orig_faces = [bm.faces.new([verts[i] for i in idx]) for idx in quad_idx]
    slot = _ensure_slot(body, part)
    for f in orig_faces:
        f.material_index = slot
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=orig_faces)

    if bevel > 1e-6:
        max_b = 0.45 * min(x1 - x0, y1 - y0, z1 - z0)
        off = min(bevel, max_b)
        edges = list({e for f in orig_faces for e in f.edges})
        ret = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=off,
            offset_type="OFFSET",
            segments=segs,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        bev_faces = {f for f in ret["faces"] if f.is_valid}
        all_faces = [f for f in bm.faces if f not in existing_faces and f.is_valid]
        _paint_faces(body, all_faces, part, smooth=False, recalc=True)
        if smooth_bevel:
            for f in bev_faces:
                f.smooth = True
        return all_faces

    return _paint_faces(body, orig_faces, part, smooth=False, recalc=True)


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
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

    cap_faces: list[bmesh.types.BMFace] = []
    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                cap_faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                pass

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                cap_faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                pass

    all_faces = faces + cap_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc=True)
    if pole_start is None and pole_end is None:
        for f in cap_faces:
            if f.is_valid:
                f.smooth = False
    return all_faces


def add_lathe(
    body: Body,
    center: Point,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 18,
    axis: str = "y",
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves `(radius, height_along_axis)` pairs around `axis` ('x', 'y', or 'z')."""
    cx, cy, cz = center
    rings: list[list[Point]] = []
    for rad, h in profile:
        r = max(1e-4, rad)
        ring: list[Point] = []
        for i in range(sides):
            t = 2 * math.pi * i / sides
            c, s = r * math.cos(t), r * math.sin(t)
            if axis == "y":
                ring.append((cx + c, cy + h, cz + s))
            elif axis == "z":
                ring.append((cx + c, cy + s, cz + h))
            else:
                ring.append((cx + h, cy + c, cz + s))
        rings.append(ring)

    p0 = (
        (cx, cy + profile[0][1], cz)
        if axis == "y"
        else ((cx, cy, cz + profile[0][1]) if axis == "z" else (cx + profile[0][1], cy, cz))
    )
    p1 = (
        (cx, cy + profile[-1][1], cz)
        if axis == "y"
        else ((cx, cy, cz + profile[-1][1]) if axis == "z" else (cx + profile[-1][1], cy, cz))
    )
    return add_loft(
        body,
        rings,
        part,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        pole_start=p0 if profile[0][0] < 1e-3 else None,
        pole_end=p1 if profile[-1][0] < 1e-3 else None,
    )


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    u_segs: int = 12,
    v_segs: int = 6,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Smooth oriented ellipsoid."""
    cx, cy, cz = center
    rx, ry, rz = radii
    rot = _rot_matrix(rot_xyz)

    def xform(x: float, y: float, z: float) -> Point:
        v = rot @ Vector((x, y, z))
        return (cx + v.x, cy + v.y, cz + v.z)

    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -math.pi / 2 + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append(
            [
                xform(rx * cp * math.cos(t), ry * sp, rz * cp * math.sin(t))
                for t in (2 * math.pi * iu / u_segs for iu in range(u_segs))
            ]
        )

    return add_loft(
        body,
        rings,
        part,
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
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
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
        rings.append(
            [
                tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )

    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def _smooth_closed_2d(
    pts: Sequence[tuple[float, float]], iterations: int = 1
) -> list[tuple[float, float]]:
    """Chaikin corner-cutting subdivision on a closed 2D contour for silky-smooth organic guitar
    and hardcase curves."""
    cur = list(pts)
    for _ in range(iterations):
        n = len(cur)
        nxt: list[tuple[float, float]] = []
        for i in range(n):
            x0, y0 = cur[i]
            x1, y1 = cur[(i + 1) % n]
            nxt.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            nxt.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        cur = nxt
    return cur


def _inset_2d(contour: Sequence[tuple[float, float]], dist: float) -> list[tuple[float, float]]:
    """Offsets a CCW 2D polygon inward by `dist` with miter clamping."""
    n = len(contour)
    # Ensure CCW orientation via signed area
    area = sum(
        contour[i][0] * contour[(i + 1) % n][1] - contour[(i + 1) % n][0] * contour[i][1]
        for i in range(n)
    )
    sign = 1.0 if area >= 0 else -1.0
    out: list[tuple[float, float]] = []
    for i in range(n):
        p_prev = contour[(i - 1) % n]
        p_curr = contour[i]
        p_next = contour[(i + 1) % n]
        e1 = Vector((p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]))
        e2 = Vector((p_next[0] - p_curr[0], p_next[1] - p_curr[1]))
        if e1.length < 1e-7 or e2.length < 1e-7:
            out.append(p_curr)
            continue
        e1.normalize()
        e2.normalize()
        # Inward normals for CCW polygon: (-ey, ex)
        n1 = Vector((-e1.y * sign, e1.x * sign))
        n2 = Vector((-e2.y * sign, e2.x * sign))
        bis = n1 + n2
        if bis.length < 1e-5:
            offset_vec = n1 * dist
        else:
            bis.normalize()
            denom = max(0.45, bis.dot(n1))
            offset_vec = bis * min(dist / denom, dist * 1.8)
        out.append((p_curr[0] + offset_vec.x, p_curr[1] + offset_vec.y))
    return out


def add_extruded_poly(
    body: Body,
    contour_xy: Sequence[tuple[float, float]],
    z_back: float,
    z_front: float,
    part: str,
    *,
    bevel_front: float = 0.0,
    bevel_back: float = 0.0,
    smooth_sides: bool = True,
    rot_xyz: tuple[float, float, float] | None = None,
    pivot: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Extrudes a simple (possibly concave) 2D XY contour from `z_back` to `z_front` with optional
    chamfered front/back rims, cleanly triangulating concave caps."""
    bm = body.bm
    n = len(contour_xy)
    z0, z1 = min(z_back, z_front), max(z_back, z_front)
    bf = min(bevel_front, 0.45 * (z1 - z0)) if bevel_front > 1e-6 else 0.0
    bb = min(bevel_back, 0.45 * (z1 - z0)) if bevel_back > 1e-6 else 0.0

    # Ensure CCW winding in XY
    area = sum(
        contour_xy[i][0] * contour_xy[(i + 1) % n][1]
        - contour_xy[(i + 1) % n][0] * contour_xy[i][1]
        for i in range(n)
    )
    pts = list(contour_xy) if area >= 0 else list(reversed(contour_xy))

    layers: list[tuple[list[tuple[float, float]], float]] = []
    if bb > 0.0:
        layers.append((_inset_2d(pts, bb), z0))
        layers.append((pts, z0 + bb))
    else:
        layers.append((pts, z0))
    if bf > 0.0:
        layers.append((pts, z1 - bf))
        layers.append((_inset_2d(pts, bf), z1))
    else:
        layers.append((pts, z1))

    if pivot is None:
        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n
        pv = (cx, cy, 0.5 * (z0 + z1))
    else:
        pv = pivot

    v_layers = [
        [bm.verts.new(blender(_xform_point((x, y, z), rot_xyz, pv))) for x, y in layer_pts]
        for layer_pts, z in layers
    ]

    side_faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(v_layers, v_layers[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                side_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass

    cap_raw: list[bmesh.types.BMFace] = []
    try:
        f_back = bm.faces.new(list(reversed(v_layers[0])))
        f_back.normal_update()
        cap_raw.append(f_back)
    except ValueError:
        pass
    try:
        f_front = bm.faces.new(v_layers[-1])
        f_front.normal_update()
        cap_raw.append(f_front)
    except ValueError:
        pass

    tri_ret = bmesh.ops.triangulate(bm, faces=cap_raw, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    cap_faces = [f for f in tri_ret["faces"] if f.is_valid]

    all_faces = [f for f in side_faces + cap_faces if f.is_valid]
    _paint_faces(body, all_faces, part, smooth=False, recalc=True)
    if smooth_sides:
        for f in side_faces:
            if f.is_valid:
                f.smooth = True
    return all_faces


def add_moulding_x(
    body: Body,
    x0: float,
    x1: float,
    yz_profile: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Sweeps a closed 2D `(y, z)` architectural moulding profile along X from `x0` to `x1`."""
    lo, hi = min(x0, x1), max(x0, x1)
    r0 = [(lo, y, z) for y, z in yz_profile]
    r1 = [(hi, y, z) for y, z in yz_profile]
    bm = body.bm
    n = len(yz_profile)
    v0 = [bm.verts.new(blender(p)) for p in r0]
    v1 = [bm.verts.new(blender(p)) for p in r1]
    faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v0[i], v0[j], v1[j], v1[i])))
    caps = [bm.faces.new(list(reversed(v0))), bm.faces.new(v1)]
    for f in caps:
        f.normal_update()
    tri = bmesh.ops.triangulate(bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    all_faces = faces + [f for f in tri["faces"] if f.is_valid]
    return _paint_faces(body, all_faces, part, smooth=smooth, recalc=True)


def add_moulding_y(
    body: Body,
    y0: float,
    y1: float,
    xz_profile: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Sweeps a closed 2D `(x, z)` architectural pilaster/casing profile along Y from `y0` to `y1`."""
    lo, hi = min(y0, y1), max(y0, y1)
    r0 = [(x, lo, z) for x, z in xz_profile]
    r1 = [(x, hi, z) for x, z in xz_profile]
    bm = body.bm
    n = len(xz_profile)
    v0 = [bm.verts.new(blender(p)) for p in r0]
    v1 = [bm.verts.new(blender(p)) for p in r1]
    faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v0[i], v0[j], v1[j], v1[i])))
    caps = [bm.faces.new(list(reversed(v0))), bm.faces.new(v1)]
    for f in caps:
        f.normal_update()
    tri = bmesh.ops.triangulate(bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    all_faces = faces + [f for f in tri["faces"] if f.is_valid]
    return _paint_faces(body, all_faces, part, smooth=smooth, recalc=True)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("music-shop", COLOURS)
    shop = MusicShop(room)
    shop.ground()
    shop.walls()
    shop.shell()
    shop.door()
    shop.back_door()
    shop.guitars()
    shop.poster()
    shop.strings()
    shop.counter()
    shop.amps()
    shop.props()
    shop.lamps()
    shop.body.finish("music-shop")
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class MusicShop:
    """The room's set pieces: the shell, the counter and what hangs on the walls in one mesh, and
    the hotspots each on their own."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: The back wall's face, where the floor meets it in the art.
        self.wall = self.lens.depth_at(480)
        self.body = room.body()

    def _finish_part(self, name: str, fn) -> None:
        """Builds a self-contained prop into its own tight-AABB mesh so Three.js raycasting
        and shadow-map fitting cull individual props cleanly."""
        prev = self.body
        part_body = self.room.body()
        self.body = part_body
        try:
            fn()
        finally:
            self.body = prev
        return part_body.finish(name)

    def px(self, x: float, y: float, z: float | None = None) -> Vector:
        return self.lens.at(x, y, self.wall if z is None else z)

    def panel(self, body: Body, points, out: float, depth: float, part: str) -> None:
        """The pixel outline `points`, standing `out` off the back wall and `depth` deep."""
        body.hull(self.lens.outline(points, self.wall + out, depth), part)

    # --- The shell. ------------------------------------------------------------------------------

    def ground(self) -> None:
        """`floor`, the floorboards from the back wall to the front of the walk line, the boards
        on in front of it, varied plank tones with seams, and a woven doormat inside the door."""
        room, wall, body, lens = self.room, self.wall, self.body, self.lens
        fz = room.front
        room.floor([(-14, wall), (14, wall), (14, FRONT), (-14, FRONT)], "boards")
        body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, fz), (-14, 0, fz)], "boards", UP)

        # Subtle alternating floorboard planks carried all the way to the front wall for reverse.png.
        z, row = wall, 0
        while z < fz - 0.05:
            z_next = min(fz, z + 0.62)
            step = 4.0
            for idx, x in enumerate(range(-12 + 2 * (row % 2), 13, 4)):
                if (row + idx) % 2 == 0:
                    x0 = x + (0.8 * row) % 1.7
                    x1 = min(14.0, x0 + step - 0.02)
                    if x1 > x0 + 0.2:
                        body.plate(
                            [
                                (x0, 0.001, z + 0.01),
                                (x1, 0.001, z + 0.01),
                                (x1, 0.001, z_next - 0.01),
                                (x0, 0.001, z_next - 0.01),
                            ],
                            "boards-alt",
                            UP,
                        )
            if z >= 3.0:
                body.plate([(-14, 0.002, z_next - 0.01), (14, 0.002, z_next - 0.01), (14, 0.002, z_next + 0.01), (-14, 0.002, z_next + 0.01)], "board-seams", UP)
            z += 0.64
            row += 1

        room.seams(body, wall, "board-seams")

        # Subtle woven coir doormat neatly inside the door threshold (well behind walkable y=525).
        m_bl = lens.floor(66, 502)
        m_br = lens.floor(214, 502)
        m_tl = lens.floor(72, 482)
        add_box(
            body,
            (m_bl.x, 0.0, m_tl.z),
            (m_br.x, 0.018, m_bl.z),
            "doormat-trim",
            bevel=0.005,
            segs=1,
        )
        add_box(
            body,
            (m_bl.x + 0.06, 0.004, m_tl.z + 0.05),
            (m_br.x - 0.06, 0.022, m_bl.z - 0.05),
            "doormat",
            bevel=0.004,
            segs=1,
        )
        # Subtle dark coir weave lines across doormat center
        for frac in (0.35, 0.65):
            mz = m_tl.z + 0.05 + frac * ((m_bl.z - 0.05) - (m_tl.z + 0.05))
            body.plate(
                [
                    (m_bl.x + 0.12, 0.0228, mz - 0.012),
                    (m_br.x - 0.12, 0.0228, mz - 0.012),
                    (m_br.x - 0.12, 0.0228, mz + 0.012),
                    (m_bl.x + 0.12, 0.0228, mz + 0.012),
                ],
                "doormat-trim",
                UP,
            )

    def shell(self) -> None:
        """The rest of the closed set (#232): the left wall at LEFT, the right wall carried on from
        the art's right-hand corner (behind its angled return) to the front, and the plain front
        wall behind the camera, as high as the back wall, with the floor carried to them. There is
        still no ceiling (TOP). The right wall, which the close-ups at the counter look at, gets
        the back wall's wainscot, a stockroom door, two framed gig photos and a poster; the left
        one the wainscot only."""
        room, lens, body, wall = self.room, self.lens, self.body, self.wall
        left = lens.at(LEFT, 480, wall).x
        right = lens.at(1254, 480, wall).x + 0.6
        if left > room.sides(wall)[0]:
            raise ValueError(f"the left wall {left:.2f} is inside {room.sides(wall)}")
        height = lens.at(640, TOP, wall).y
        room.shell(body, left, right, wall, height, "wall", floor="boards")
        rail, skirting = lens.at(640, 392, wall).y, lens.at(640, 469, wall).y
        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "green-door",
            "door-panel": "door-panel",
            "handle": "brass",
            "frame": "mahogany",
            "picture": "flyer-paper",
            "poster": "poster",
            "poster-mark": "sign-gold",
        }
        trim = {key: parts[key] for key in ("wainscot", "rail", "skirting")}
        room.dress(body, left, wall, 1.0, trim, rail, skirting)
        # Past the angled return wall, which stands on the first 2.8 m from the back corner.
        room.dress(body, right, wall, -1.0, parts, rail, skirting, pictures=(3.4, 4.9, 6.0), poster=7.2)
        # Single-sided downward-facing ceiling plane over the front half (z >= 2.5 to fz) so
        # reverse.png has a closed ceiling while overhead key light still hits the back wall & counter.
        fz = room.front
        body.plate([(left, height, 2.5), (right, height, 2.5), (right, height, fz), (left, height, fz)], "door-frame", (0, -1, 0))
        # Dress the front wall behind cam_main (reverse.png): matching wainscot, dado rail, skirting,
        # pilasters, crown cornice, vinyl display shelf, framed concert poster & gold record plaque.
        add_box(body, (left, 0.0, fz - 0.035), (right, rail, fz), "wainscot")
        add_box(body, (left, 0.0, fz - 0.060), (right, skirting, fz), "skirting", bevel=0.006)
        add_box(body, (left, rail - 0.04, fz - 0.082), (right, rail + 0.055, fz), "rail", bevel=0.010)
        add_box(body, (left, height - 0.14, fz - 0.10), (right, height, fz), "mahogany", bevel=0.008)
        for px in (-4.4, -1.5, 1.5, 4.4):
            add_box(body, (px - 0.075, rail, fz - 0.06), (px + 0.075, height - 0.12, fz), "mahogany", bevel=0.008)
        # 1. Left: framed gig poster matching the shop's LIVE aesthetic
        add_box(body, (-3.45, 1.48, fz - 0.045), (-2.45, 2.62, fz), "mahogany", bevel=0.008)
        add_box(body, (-3.37, 1.56, fz - 0.052), (-2.53, 2.54, fz - 0.034), "poster")
        add_box(body, (-3.29, 2.26, fz - 0.058), (-2.61, 2.46, fz - 0.046), "flyer-paper")
        add_box(body, (-3.25, 1.72, fz - 0.058), (-2.65, 2.18, fz - 0.046), "sign-gold")
        add_box(body, (-3.05, 1.80, fz - 0.064), (-2.85, 2.10, fz - 0.052), "door-frame")
        # 2. Centre: wooden vinyl & sheet-music display ledges with sleeves
        for sy in (1.42, 2.02):
            add_box(body, (-1.18, sy, fz - 0.14), (1.18, sy + 0.045, fz), "rail", bevel=0.006)
            add_box(body, (-1.18, sy + 0.04, fz - 0.14), (1.18, sy + 0.075, fz - 0.11), "mahogany", bevel=0.004)
            for idx_s, sx in enumerate((-0.82, -0.28, 0.28, 0.82)):
                col_s = ("price-tag", "poster", "flyer-paper", "sign-gold")[(idx_s + (1 if sy > 1.8 else 0)) % 4]
                add_box(body, (sx - 0.20, sy + 0.045, fz - 0.105), (sx + 0.20, sy + 0.44, fz - 0.07), col_s, bevel=0.004)
                add_box(body, (sx - 0.14, sy + 0.18, fz - 0.112), (sx + 0.14, sy + 0.34, fz - 0.10), "door-frame")
        # 3. Right: framed gold vinyl plaque & vintage flyer
        add_box(body, (2.35, 1.56, fz - 0.045), (3.15, 2.54, fz), "mahogany", bevel=0.008)
        add_box(body, (2.42, 1.63, fz - 0.052), (3.08, 2.47, fz - 0.036), "green-door")
        add_lathe(body, (2.75, 2.12, fz - 0.058), [(0.22, 0.0), (0.22, 0.008), (0.0, 0.008)], "sign-gold", sides=16, axis="z")
        add_lathe(body, (2.75, 2.12, fz - 0.062), [(0.07, 0.0), (0.07, 0.006), (0.0, 0.006)], "price-tag", sides=12, axis="z")
        add_box(body, (2.56, 1.72, fz - 0.060), (2.94, 1.82, fz - 0.048), "brass", bevel=0.003)

    def walls(self) -> None:
        """The dark blue back wall, stepped Victorian crown cornice and picture rail, vertical
        bay pilasters, recessed panelled wainscot under its profiled chair rail, stepped skirting,
        right-side return corner wall, and chamfered guitar wall battens with brass end bosses."""
        body, lens, wall = self.body, self.lens, self.wall
        x_left = lens.at(LEFT, 480, wall).x
        rx_corner = lens.at(1254, 480, wall).x
        x_right = rx_corner + 0.25
        y_top = lens.at(640, TOP, wall).y

        # Main back wall slab (ends cleanly at the right corner return wall)
        add_box(body, (x_left, 0.0, wall - 0.25), (x_right, y_top, wall), "wall")

        # Stepped Victorian crown cornice along the top edge (shallow projection so key light
        # illuminates the room cleanly without throwing a dark overhang over the guitars).
        y_corn_bot = lens.at(640, CORNICE + 13, wall).y
        y_corn_mid = lens.at(640, CORNICE + 6, wall).y
        y_corn_top = lens.at(640, CORNICE - 4, wall).y
        add_moulding_x(
            body,
            x_left,
            rx_corner,
            [
                (y_corn_bot, wall),
                (y_corn_bot, wall + 0.032),
                (y_corn_mid, wall + 0.068),
                (y_corn_top - 0.03, wall + 0.105),
                (y_corn_top, wall + 0.115),
                (y_corn_top, wall),
            ],
            "cornice",
        )
        # Warm wood frieze lip just under the crown cornice
        add_box(
            body,
            (x_left, y_corn_bot - 0.026, wall),
            (rx_corner, y_corn_bot, wall + 0.036),
            "rail",
            bevel=0.005,
            segs=1,
        )
        # Subtle gold pin-strip running just beneath the cornice frieze
        add_box(
            body,
            (x_left, y_corn_bot - 0.036, wall),
            (rx_corner, y_corn_bot - 0.025, wall + 0.024),
            "brass",
            bevel=0.002,
            segs=1,
        )

        # Architectural wainscot, profiled chair rail, recessed panels, and stepped skirting.
        y_rail_top = lens.at(640, 392, wall).y
        y_rail_bot = lens.at(640, 402, wall).y
        y_skirt_top = lens.at(640, 469, wall).y
        y_panel_top = lens.at(640, 412, wall).y
        y_panel_bot = lens.at(640, 460, wall).y

        for px0, px1 in ((LEFT, 66), (214, 1106), (1238, 1254)):
            wx0 = lens.at(px0, 480, wall).x
            wx1 = min(rx_corner, lens.at(px1, 480, wall).x)
            # Wainscot backing board
            add_box(body, (wx0, 0.0, wall), (wx1, y_rail_bot, wall + 0.032), "wainscot")
            # Profiled stepped chair rail with chamfered bullnose lip
            add_moulding_x(
                body,
                wx0 - 0.02,
                wx1,
                [
                    (y_rail_bot - 0.024, wall + 0.030),
                    (y_rail_bot - 0.016, wall + 0.052),
                    (y_rail_bot + 0.004, wall + 0.068),
                    (y_rail_top - 0.012, wall + 0.078),
                    (y_rail_top, wall + 0.066),
                    (y_rail_top + 0.006, wall),
                    (y_rail_bot - 0.024, wall),
                ],
                "rail",
                smooth=True,
            )
            # Stepped profiled skirting / baseboard
            add_moulding_x(
                body,
                wx0,
                wx1,
                [
                    (0.0, wall),
                    (0.0, wall + 0.064),
                    (y_skirt_top - 0.022, wall + 0.060),
                    (y_skirt_top - 0.008, wall + 0.048),
                    (y_skirt_top, wall + 0.032),
                    (y_skirt_top, wall),
                ],
                "skirting",
            )

        # Recessed bevelled wainscot bays across the shop wall (segs=1 crisp architectural chamfer).
        wainscot_bays = [
            (-50, 46),
            (254, 344),
            (356, 446),
            (458, 548),
            (560, 622),
            (646, 750),
            (762, 868),
            (880, 986),
            (1010, 1096),
        ]
        for bx0, bx1 in wainscot_bays:
            ax0 = lens.at(bx0, 480, wall).x
            ax1 = lens.at(bx1, 480, wall).x
            bar = 0.026
            for lo, hi in (
                ((ax0, y_panel_top - bar, wall + 0.030), (ax1, y_panel_top, wall + 0.046)),
                ((ax0, y_panel_bot, wall + 0.030), (ax1, y_panel_bot + bar, wall + 0.046)),
                ((ax0, y_panel_bot + bar, wall + 0.030), (ax0 + bar, y_panel_top - bar, wall + 0.046)),
                ((ax1 - bar, y_panel_bot + bar, wall + 0.030), (ax1, y_panel_top - bar, wall + 0.046)),
            ):
                add_box(body, lo, hi, "skirting", bevel=0.005, segs=1, smooth_bevel=False)
            add_box(
                body,
                (ax0 + bar, y_panel_bot + bar, wall + 0.030),
                (ax1 - bar, y_panel_top - bar, wall + 0.036),
                "wainscot-panel",
            )

        # Slim architectural vertical bay pilasters dividing the shop wall into curated showcases:
        # Door bay | Left guitar wall | Center poster & strings bay | Right guitar & amp bay.
        for px_col in (244, 634, 998, 1248):
            cx = lens.at(px_col, 480, wall).x
            hw = 0.056
            add_moulding_y(
                body,
                y_rail_top,
                y_corn_bot - 0.036,
                [
                    (cx - hw, wall),
                    (cx - hw, wall + 0.034),
                    (cx - hw * 0.72, wall + 0.052),
                    (cx + hw * 0.72, wall + 0.052),
                    (cx + hw, wall + 0.034),
                    (cx + hw, wall),
                ],
                "pilaster",
            )
            add_box(
                body,
                (cx - hw * 1.25, y_corn_bot - 0.095, wall),
                (cx + hw * 1.25, y_corn_bot - 0.032, wall + 0.072),
                "rail",
                bevel=0.008,
                segs=1,
            )
            add_box(
                body,
                (cx - hw * 1.15, 0.0, wall),
                (cx + hw * 1.15, y_rail_bot, wall + 0.068),
                "pilaster",
                bevel=0.007,
                segs=1,
            )

        # Subtle right-side return wall past the far-right corner pilaster.
        z_fwd = -1.1
        dx_out = 0.55
        self._right_return_wall(
            rx_corner,
            wall,
            z_fwd,
            dx_out,
            y_top,
            y_rail_top,
            y_rail_bot,
            y_skirt_top,
            y_corn_bot,
            y_corn_top,
        )

        # Sculpted chamfered mahogany guitar mounting battens with brass end bosses.
        y_bat_top = lens.at(640, HOOKS - 8, wall).y
        y_bat_bot = lens.at(640, HOOKS + 9, wall).y
        y_bat_mid = 0.5 * (y_bat_top + y_bat_bot)
        for px0, px1 in ((262, 618), (1012, 1094)):
            bx0 = lens.at(px0, HOOKS, wall).x
            bx1 = lens.at(px1, HOOKS, wall).x
            add_moulding_x(
                body,
                bx0,
                bx1,
                [
                    (y_bat_bot, wall),
                    (y_bat_bot, wall + 0.024),
                    (y_bat_bot + 0.018, wall + 0.042),
                    (y_bat_top - 0.018, wall + 0.042),
                    (y_bat_top, wall + 0.024),
                    (y_bat_top, wall),
                ],
                "batten",
                smooth=True,
            )
            # Subtle brass mounting caps at both ends of each guitar batten
            for ex in (bx0 + 0.06, bx1 - 0.06):
                add_lathe(
                    body,
                    (ex, y_bat_mid, wall + 0.042),
                    [(0.022, 0.0), (0.022, 0.008), (0.014, 0.015), (0.0, 0.016)],
                    "brass",
                    sides=12,
                    axis="z",
                    smooth=True,
                )

    def _right_return_wall(
        self,
        rx: float,
        z0: float,
        z1: float,
        dx_out: float,
        y_top: float,
        y_rail_top: float,
        y_rail_bot: float,
        y_skirt_top: float,
        y_corn_bot: float,
        y_corn_top: float,
    ) -> None:
        """Builds an architectural right side wall angled gently outward from (rx, z0) to
        (rx + dx_out, z1) so the room feels like a genuine cozy 3D shop interior."""
        body = self.body
        dz = z1 - z0
        length = math.hypot(dx_out, dz)
        # Tangent along wall (towards camera), inward normal (-X, slight +Z)
        tx, tz = dx_out / length, dz / length
        nx, nz = -tz, tx

        def strip(ya: float, yb: float, out_lo: float, out_hi: float, part: str) -> None:
            pts = [
                (rx + nx * out_lo, ya, z0 + nz * out_lo),
                (rx + dx_out + nx * out_lo, ya, z1 + nz * out_lo),
                (rx + dx_out + nx * out_lo, yb, z1 + nz * out_lo),
                (rx + nx * out_lo, yb, z0 + nz * out_lo),
                (rx + nx * out_hi, ya, z0 + nz * out_hi),
                (rx + dx_out + nx * out_hi, ya, z1 + nz * out_hi),
                (rx + dx_out + nx * out_hi, yb, z1 + nz * out_hi),
                (rx + nx * out_hi, yb, z0 + nz * out_hi),
            ]
            body.hull(pts, part)

        strip(0.0, y_top, -0.22, 0.0, "wall-deep")
        strip(0.0, y_rail_bot, 0.0, 0.032, "wainscot")
        strip(y_rail_bot - 0.01, y_rail_top, 0.0, 0.072, "rail")
        strip(0.0, y_skirt_top, 0.0, 0.060, "skirting")
        strip(y_corn_bot, y_corn_top, 0.0, 0.105, "cornice")

    # --- `hit_door`. -----------------------------------------------------------------------------

    def door(self) -> None:
        """The sculpted green heritage door back out to the High Street, in its stepped timber
        architrave (`hit_door`, exact px bounds 60..220 x 150..480): dusk High Street skyline with
        lit upstairs windows through recessed glazed panes, fielded lower panel with brass
        kickplate, curved brass pull handle on escutcheon plate, and coiled shopkeeper's bell."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        # Key coordinates in world metres matching px (60..220, 150..480) at z = wall + 0.06,
        # matching lib.scene.Room.green_door's exact screen footprint for hit_door!
        z_ref = wall + 0.06
        x_out_l = lens.at(60, 480, z_ref).x
        x_in_l = lens.at(73, 480, z_ref).x
        x_in_r = lens.at(207, 480, z_ref).x
        x_out_r = lens.at(220, 480, z_ref).x
        y_head_top = lens.at(140, 150, z_ref).y
        y_head_in = lens.at(140, 162, z_ref).y
        y_plinth = lens.at(140, 452, z_ref).y

        # Stepped dark timber architrave side jambs + plinth blocks at the floor
        for xl, xr in ((x_out_l, x_in_l), (x_in_r, x_out_r)):
            # Base plinth block
            add_box(
                door,
                (xl, 0.0, wall),
                (xr, y_plinth, wall + 0.066),
                "door-frame",
                bevel=0.006,
                segs=1,
            )
            # Profiled jamb casing
            add_box(
                door,
                (xl, y_plinth, wall),
                (xr, y_head_in, wall + 0.060),
                "door-frame",
                bevel=0.006,
                segs=1,
            )
            # Subtle inner bead step on the casing
            inner_x = xr if xl == x_out_l else xl
            step_x = inner_x - 0.020 if xl == x_out_l else inner_x + 0.020
            add_box(
                door,
                (min(inner_x, step_x), y_plinth, wall + 0.054),
                (max(inner_x, step_x), y_head_in, wall + 0.068),
                "door-frame",
                bevel=0.004,
                segs=1,
            )

        # Projecting sculpted head lintel & modest cornice cap over the door
        # (kept compact within px 60..220 so hit_door screen bounds stay tightly aligned!)
        add_box(
            door,
            (x_out_l, y_head_in, wall),
            (x_out_r, y_head_top, wall + 0.060),
            "door-frame",
            bevel=0.006,
            segs=1,
        )
        add_moulding_x(
            door,
            x_out_l,
            x_out_r,
            [
                (y_head_top - 0.020, wall + 0.056),
                (y_head_top - 0.006, wall + 0.066),
                (y_head_top + 0.010, wall + 0.072),
                (y_head_top + 0.018, wall + 0.072),
                (y_head_top + 0.018, wall),
                (y_head_top - 0.020, wall),
            ],
            "door-frame",
        )

        # Bevelled threshold sill at the bottom of the door
        add_box(
            door,
            (x_in_l, 0.0, wall),
            (x_in_r, 0.028, wall + 0.056),
            "skirting",
            bevel=0.005,
            segs=1,
        )

        # Recessed heritage green door leaf (around window opening px 88..192 x 178..298)
        x_win_l = lens.at(88, 240, z_ref).x
        x_win_r = lens.at(192, 240, z_ref).x
        y_win_top = lens.at(140, 178, z_ref).y
        y_win_bot = lens.at(140, 298, z_ref).y
        z_leaf = wall + 0.042

        # Door stiles, top rail, and deep lower rail (forming a genuine recessed window aperture!)
        add_box(door, (x_in_l, 0.024, wall), (x_win_l, y_head_in, z_leaf), "green-door", bevel=0.004, segs=1)
        add_box(door, (x_win_r, 0.024, wall), (x_in_r, y_head_in, z_leaf), "green-door", bevel=0.004, segs=1)
        add_box(door, (x_win_l, y_win_top, wall), (x_win_r, y_head_in, z_leaf), "green-door", bevel=0.004, segs=1)
        add_box(door, (x_win_l, 0.024, wall), (x_win_r, y_win_bot, z_leaf), "green-door", bevel=0.004, segs=1)

        # Recessed dusk High Street vista behind the upper door glass (z = wall + 0.014)
        z_glass = wall + 0.014
        # Dusk sky gradient bands (dusk -> haze -> faint warm horizon)
        add_box(door, (x_win_l - 0.005, y_win_bot + 0.36, wall), (x_win_r + 0.005, y_win_top + 0.005, z_glass), "dusk")
        add_box(door, (x_win_l - 0.005, y_win_bot + 0.14, wall), (x_win_r + 0.005, y_win_bot + 0.36, z_glass), "haze")
        add_box(door, (x_win_l - 0.005, y_win_bot - 0.005, wall), (x_win_r + 0.005, y_win_bot + 0.14, z_glass), "horizon")

        # Far rooftops across the High Street in depth-2 + near facades in depth-1 with lit windows
        for px0, py0, pw, ph, step, gable in (
            (94, 212, 26, 86, 2, False),
            (142, 224, 28, 74, 2, True),
            (88, 232, 24, 66, 1, True),
            (114, 214, 30, 84, 1, False),
            (148, 242, 18, 56, 1, False),
            (168, 222, 24, 76, 1, True),
        ):
            bx0 = lens.at(px0, 298, z_glass).x
            bx1 = lens.at(px0 + pw, 298, z_glass).x
            by0 = lens.at(px0, 298, z_glass).y
            by1 = lens.at(px0, py0, z_glass).y
            z_b = z_glass + (0.002 if step == 2 else 0.005)
            add_box(door, (bx0, by0, z_glass), (bx1, by1, z_b), f"depth-{step}")
            if gable:
                add_extruded_poly(
                    door,
                    [(bx0, by1 - 0.002), (bx1, by1 - 0.002), (0.5 * (bx0 + bx1), by1 + 0.065)],
                    z_glass,
                    z_b,
                    f"depth-{step}",
                )
        # Warm lit upstairs windows glowing across the dusk High Street
        for wx, wy in ((96, 250), (122, 232), (122, 258), (176, 244)):
            p0 = lens.at(wx, wy + 12, z_glass + 0.006)
            p1 = lens.at(wx + 8, wy, z_glass + 0.006)
            add_box(door, (p0.x, p0.y, z_glass + 0.004), (p1.x, p1.y, z_glass + 0.0075), "window-glow")

        # Subtle flat diagonal window glass sheen highlight on upper-left pane
        sheen_pts = [
            (x_win_l + 0.04, y_win_top - 0.04),
            (x_win_l + 0.14, y_win_top - 0.04),
            (x_win_l + 0.04, y_win_top - 0.24),
        ]
        add_extruded_poly(door, sheen_pts, z_glass + 0.007, z_glass + 0.009, "glass-sheen")

        # Profiled outer glazing sash frame + central vertical mullion + upper transom bar
        bar_w = 0.036
        for lo, hi in (
            ((x_win_l, y_win_top - bar_w, z_glass + 0.008), (x_win_r, y_win_top, z_leaf + 0.010)),
            ((x_win_l, y_win_bot, z_glass + 0.008), (x_win_r, y_win_bot + bar_w, z_leaf + 0.010)),
            ((x_win_l, y_win_bot, z_glass + 0.008), (x_win_l + bar_w, y_win_top, z_leaf + 0.010)),
            ((x_win_r - bar_w, y_win_bot, z_glass + 0.008), (x_win_r, y_win_top, z_leaf + 0.010)),
        ):
            add_box(door, lo, hi, "glazing", bevel=0.004, segs=1)
        x_mid = 0.5 * (x_win_l + x_win_r)
        y_transom = y_win_bot + 0.62 * (y_win_top - y_win_bot)
        add_box(
            door,
            (x_mid - 0.015, y_win_bot + bar_w, z_glass + 0.010),
            (x_mid + 0.015, y_win_top - bar_w, z_leaf + 0.006),
            "glazing",
            bevel=0.003,
            segs=1,
        )
        add_box(
            door,
            (x_win_l + bar_w, y_transom - 0.013, z_glass + 0.010),
            (x_win_r - bar_w, y_transom + 0.013, z_leaf + 0.006),
            "glazing",
            bevel=0.003,
            segs=1,
        )

        # Charming hanging shop sign plaque inside the lower-left window pane
        sg_cx = x_win_l + 0.25 * (x_win_r - x_win_l)
        sg_cy = y_win_bot + 0.22 * (y_win_top - y_win_bot)
        add_curved_tube(
            door,
            [
                (sg_cx - 0.07, sg_cy + 0.045, z_glass + 0.014),
                (sg_cx, sg_cy + 0.115, z_glass + 0.014),
                (sg_cx + 0.07, sg_cy + 0.045, z_glass + 0.014),
            ],
            [0.0025, 0.0025, 0.0025],
            "brass",
            sides=4,
        )
        add_box(
            door,
            (sg_cx - 0.115, sg_cy - 0.055, z_glass + 0.011),
            (sg_cx + 0.115, sg_cy + 0.055, z_glass + 0.020),
            "door-frame",
            bevel=0.003,
            segs=1,
            rot_xyz=(0.0, 0.0, -3.5),
            pivot=(sg_cx, sg_cy, z_glass + 0.015),
        )
        add_box(
            door,
            (sg_cx - 0.100, sg_cy - 0.042, z_glass + 0.019),
            (sg_cx + 0.100, sg_cy + 0.042, z_glass + 0.023),
            "flyer-paper",
            rot_xyz=(0.0, 0.0, -3.5),
            pivot=(sg_cx, sg_cy, z_glass + 0.015),
        )
        add_box(
            door,
            (sg_cx - 0.070, sg_cy - 0.010, z_glass + 0.022),
            (sg_cx + 0.070, sg_cy + 0.012, z_glass + 0.025),
            "price-tag",
            rot_xyz=(0.0, 0.0, -3.5),
            pivot=(sg_cx, sg_cy, z_glass + 0.015),
        )

        # Deeply moulded fielded lower door panel (px 90..190 x 322..452)
        px_l = lens.at(91, 400, z_ref).x
        px_r = lens.at(189, 400, z_ref).x
        py_top = lens.at(140, 322, z_ref).y
        py_bot = lens.at(140, 452, z_ref).y
        mbar = 0.030
        for lo, hi in (
            ((px_l, py_top - mbar, z_leaf - 0.002), (px_r, py_top, z_leaf + 0.014)),
            ((px_l, py_bot, z_leaf - 0.002), (px_r, py_bot + mbar, z_leaf + 0.014)),
            ((px_l, py_bot, z_leaf - 0.002), (px_l + mbar, py_top, z_leaf + 0.014)),
            ((px_r - mbar, py_bot, z_leaf - 0.002), (px_r, py_top, z_leaf + 0.014)),
        ):
            add_box(door, lo, hi, "door-trim", bevel=0.005, segs=1)
        # Bevelled inner raised field panel
        add_box(
            door,
            (px_l + mbar + 0.020, py_bot + mbar + 0.020, z_leaf - 0.002),
            (px_r - mbar - 0.020, py_top - mbar - 0.020, z_leaf + 0.016),
            "door-panel",
            bevel=0.016,
            segs=1,
            smooth_bevel=False,
        )

        # Brushed brass kickplate along the bottom of the shop door
        y_kick_top = lens.at(140, 463, z_leaf).y
        add_box(
            door,
            (x_in_l + 0.04, 0.036, z_leaf - 0.001),
            (x_in_r - 0.04, y_kick_top, z_leaf + 0.007),
            "brass",
            bevel=0.002,
            segs=1,
        )

        # Sculpted brass pull handle on bevelled escutcheon backplate + round deadbolt lock
        hx = lens.at(186, 336, z_leaf).x
        hy_mid = lens.at(186, 336, z_leaf).y
        add_box(
            door,
            (hx - 0.024, hy_mid - 0.145, z_leaf - 0.002),
            (hx + 0.024, hy_mid + 0.145, z_leaf + 0.011),
            "brass",
            bevel=0.004,
            segs=1,
        )
        # Curved tubular brass D-pull handle
        add_curved_tube(
            door,
            [
                (hx, hy_mid + 0.105, z_leaf + 0.008),
                (hx, hy_mid + 0.105, z_leaf + 0.046),
                (hx, hy_mid + 0.075, z_leaf + 0.062),
                (hx, hy_mid - 0.075, z_leaf + 0.062),
                (hx, hy_mid - 0.105, z_leaf + 0.046),
                (hx, hy_mid - 0.105, z_leaf + 0.008),
            ],
            [0.010, 0.011, 0.013, 0.013, 0.011, 0.010],
            "brass",
            sides=10,
            smooth=True,
        )
        # Round brass deadbolt rose above the pull handle
        add_lathe(
            door,
            (hx, hy_mid + 0.190, z_leaf),
            [(0.024, 0.0), (0.024, 0.010), (0.016, 0.018), (0.0, 0.018)],
            "brass",
            sides=12,
            axis="z",
        )

        # Wrought-iron S-scroll spring bracket + lathed brass shopkeeper's bell above the lintel
        bx = lens.at(140, 144, wall).x
        by = y_head_top + 0.016
        bz = wall + 0.070
        # Bracket rosette on wall
        add_box(
            door,
            (bx - 0.026, by - 0.022, wall),
            (bx + 0.026, by + 0.028, bz + 0.010),
            "iron",
            bevel=0.004,
            segs=1,
        )
        # Graceful S-curved wrought-iron spring arm
        bell_top = (bx, by - 0.045, bz + 0.115)
        add_curved_tube(
            door,
            [
                (bx, by + 0.005, bz + 0.005),
                (bx, by + 0.035, bz + 0.055),
                (bx, by + 0.012, bz + 0.105),
                bell_top,
            ],
            [0.006, 0.0055, 0.0055, 0.005],
            "iron",
            sides=8,
        )
        # Smooth lathed brass shop bell with flared lip & tiny clapper ball
        add_lathe(
            door,
            bell_top,
            [
                (0.008, 0.004),
                (0.016, -0.006),
                (0.026, -0.026),
                (0.036, -0.055),
                (0.052, -0.078),
                (0.056, -0.088),
                (0.048, -0.090),
                (0.040, -0.075),
            ],
            "brass",
            sides=16,
            axis="y",
            smooth=True,
        )
        add_ellipsoid(
            door,
            (bell_top[0], bell_top[1] - 0.095, bell_top[2]),
            (0.011, 0.011, 0.011),
            "iron",
            u_segs=8,
            v_segs=4,
        )

        leaf = door.finish("door")
        self.room.hotspot("door", leaf)
        self.room.leaf(leaf, ["green-door"], beyond="street")

    def back_door(self) -> None:
        """The stockroom / rehearsal-room door on the right side of the back wall
        (`hit_back-door`, `leaf_back-door`, `spawn_back-door`, px 1106..1238): dark timber
        architrave matching the front door, solid panelled heritage green leaf with brass
        kickplate and lever handle, and a framed BACK ROOM plaque above the lintel."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        z_ref = wall + 0.06
        x_out_l = lens.at(1106, 480, z_ref).x
        x_in_l = lens.at(1118, 480, z_ref).x
        x_in_r = lens.at(1226, 480, z_ref).x
        x_out_r = lens.at(1238, 480, z_ref).x
        cx = 0.5 * (x_in_l + x_in_r)
        y_head_in = 2.22
        y_head_top = 2.33
        y_plinth = lens.at(1172, 452, z_ref).y

        # Stepped dark timber architrave side jambs + plinth blocks (fixed when leaf swings)
        for xl, xr in ((x_out_l, x_in_l), (x_in_r, x_out_r)):
            add_box(door, (xl, 0.0, wall), (xr, y_plinth, wall + 0.066), "door-frame", bevel=0.006, segs=1)
            add_box(door, (xl, y_plinth, wall), (xr, y_head_in, wall + 0.060), "door-frame", bevel=0.006, segs=1)
            inner_x = xr if xl == x_out_l else xl
            step_x = inner_x - 0.018 if xl == x_out_l else inner_x + 0.018
            add_box(
                door,
                (min(inner_x, step_x), y_plinth, wall + 0.054),
                (max(inner_x, step_x), y_head_in, wall + 0.068),
                "door-frame",
                bevel=0.004,
                segs=1,
            )

        # Head lintel & modest cornice cap
        add_box(door, (x_out_l, y_head_in, wall), (x_out_r, y_head_top, wall + 0.060), "door-frame", bevel=0.006, segs=1)
        add_moulding_x(
            door,
            x_out_l - 0.02,
            x_out_r + 0.02,
            [
                (y_head_top - 0.018, wall + 0.056),
                (y_head_top - 0.004, wall + 0.066),
                (y_head_top + 0.012, wall + 0.074),
                (y_head_top + 0.020, wall + 0.074),
                (y_head_top + 0.020, wall),
                (y_head_top - 0.018, wall),
            ],
            "door-frame",
        )

        # Threshold sill under the leaf
        add_box(door, (x_in_l, 0.0, wall), (x_in_r, 0.024, wall + 0.056), "skirting", bevel=0.004, segs=1)

        # Solid heritage green door leaf (material "green-door" drives Room.leaf bounding box)
        z_leaf = wall + 0.044
        add_box(door, (x_in_l + 0.006, 0.026, wall + 0.002), (x_in_r - 0.006, y_head_in - 0.006, z_leaf), "green-door", bevel=0.004, segs=1)

        # Two moulded recessed/fielded panels (upper & lower) swinging with the leaf
        mbar = 0.026
        px_l, px_r = x_in_l + 0.11, x_in_r - 0.11
        for py_bot, py_top in ((0.22, 0.94), (1.14, 2.04)):
            for lo, hi in (
                ((px_l, py_top - mbar, z_leaf - 0.002), (px_r, py_top, z_leaf + 0.014)),
                ((px_l, py_bot, z_leaf - 0.002), (px_r, py_bot + mbar, z_leaf + 0.014)),
                ((px_l, py_bot, z_leaf - 0.002), (px_l + mbar, py_top, z_leaf + 0.014)),
                ((px_r - mbar, py_bot, z_leaf - 0.002), (px_r, py_top, z_leaf + 0.014)),
            ):
                add_box(door, lo, hi, "door-trim", bevel=0.004, segs=1)
            add_box(
                door,
                (px_l + mbar + 0.018, py_bot + mbar + 0.018, z_leaf - 0.002),
                (px_r - mbar - 0.018, py_top - mbar - 0.018, z_leaf + 0.016),
                "door-panel",
                bevel=0.014,
                segs=1,
                smooth_bevel=False,
            )

        # Brushed brass kickplate along the bottom of the leaf
        add_box(door, (x_in_l + 0.036, 0.036, z_leaf - 0.001), (x_in_r - 0.036, 0.155, z_leaf + 0.007), "brass", bevel=0.002, segs=1)

        # Brass handle escutcheon, lever handle & deadbolt on the right stile (hinge on left)
        hx = x_in_r - 0.095
        hy = 1.03
        add_box(door, (hx - 0.022, hy - 0.090, z_leaf - 0.002), (hx + 0.022, hy + 0.090, z_leaf + 0.010), "brass", bevel=0.003, segs=1)
        add_curved_tube(
            door,
            [
                (hx, hy + 0.020, z_leaf + 0.008),
                (hx, hy + 0.020, z_leaf + 0.056),
                (hx - 0.095, hy + 0.020, z_leaf + 0.056),
            ],
            [0.011, 0.011, 0.009],
            "brass",
            sides=8,
            smooth=True,
        )
        add_lathe(
            door,
            (hx, hy - 0.048, z_leaf),
            [(0.016, 0.0), (0.016, 0.010), (0.010, 0.014), (0.0, 0.014)],
            "iron",
            sides=10,
            axis="z",
        )

        # Small framed "BACK ROOM" plaque above the lintel (fixed on wall, picked with hit_back-door)
        py0, py1 = y_head_top + 0.07, y_head_top + 0.30
        add_box(door, (cx - 0.36, py0, wall), (cx + 0.36, py1, wall + 0.034), "door-frame", bevel=0.006, segs=1)
        add_box(door, (cx - 0.32, py0 + 0.032, wall + 0.024), (cx + 0.32, py1 - 0.032, wall + 0.044), "iron", bevel=0.003, segs=1)
        plaque = self.room.sign(
            "back-door-sign",
            "BACK ROOM",
            "sign-gold",
            0.125,
            (cx, 0.5 * (py0 + py1), wall + 0.048),
            spacing=1.18,
        )

        leaf = door.finish("back-door")
        self.room.hotspot("back-door", leaf, plaque, strict=False)
        self.room.leaf(leaf, ["green-door"], beyond="warm")

    # --- The guitars on the walls. ---------------------------------------------------------------

    def guitars(self) -> None:
        guitar_objs = []
        for idx, (column, shape, part) in enumerate(GUITARS, start=1):
            hook = self.lens.at(column, HOOKS, self.wall + 0.042)
            g_body = self.room.body()
            Guitar(g_body, hook, part).build(shape)
            guitar_objs.append(g_body.finish(f"guitar-{idx}"))
        self.room.hotspot("guitars", *guitar_objs, strict=False)

    def poster(self) -> None:
        """A styled vintage gig poster (`LIVE` over a sculpted tilted electric guitar silhouette)
        pinned with brass thumbtacks between the guitars and strings rack, plus a companion
        framed Gold Record Award plaque balancing the right side of the strings rack."""
        posters = self._finish_part("posters", self._build_posters)
        gold_record = self._finish_part("gold-record", self._build_gold_record)
        self.room.hotspot("posters", posters, gold_record, strict=False)

    def _build_posters(self) -> None:
        room, lens, wall, body = self.room, self.lens, self.wall, self.body

        # --- Left of STRINGS: Stylized LIVE gig poster (px 646..726, y 148..264) ---
        px0 = lens.at(646, 200, wall).x
        px1 = lens.at(726, 200, wall).x
        py_top = lens.at(686, 148, wall).y
        py_bot = lens.at(686, 264, wall).y
        pcx, pcy = 0.5 * (px0 + px1), 0.5 * (py_top + py_bot)
        z_p = wall + 0.008

        # Crisp dark backing border + poster-violet paper sheet
        add_box(body, (px0, py_bot, wall), (px1, py_top, z_p), "ink", bevel=0.003, segs=1)
        add_box(
            body,
            (px0 + 0.014, py_bot + 0.014, z_p - 0.002),
            (px1 - 0.014, py_top - 0.014, z_p + 0.005),
            "poster",
        )
        # Cream hairline inner poster border strips (top & bottom graphic bands)
        add_box(
            body,
            (px0 + 0.042, py_top - 0.052, z_p + 0.003),
            (px1 - 0.042, py_top - 0.040, z_p + 0.008),
            "sign-gold",
        )
        add_box(
            body,
            (px0 + 0.055, py_bot + 0.085, z_p + 0.003),
            (px1 - 0.055, py_bot + 0.118, z_p + 0.009),
            "sign-gold",
        )
        add_box(
            body,
            (px0 + 0.095, py_bot + 0.048, z_p + 0.003),
            (px1 - 0.095, py_bot + 0.068, z_p + 0.008),
            "flyer-paper",
        )

        # Bold Bebas Neue LIVE headline
        room.sign(
            "poster-live",
            "LIVE",
            "sign-gold",
            22 * lens.metres(wall),
            tuple(lens.at(686, 173, z_p + 0.009)),
            spacing=1.35,
        )

        # Crisp sculpted tilted electric-guitar graphic emblem on the poster
        gcx = pcx
        gcy = lens.at(686, 217, wall).y
        gpiv = (gcx, gcy, z_p + 0.008)
        g_body = [
            (gcx - 0.014, gcy + 0.045),
            (gcx - 0.058, gcy + 0.060),
            (gcx - 0.072, gcy + 0.020),
            (gcx - 0.052, gcy - 0.015),
            (gcx - 0.084, gcy - 0.065),
            (gcx - 0.065, gcy - 0.115),
            (gcx, gcy - 0.130),
            (gcx + 0.065, gcy - 0.115),
            (gcx + 0.084, gcy - 0.065),
            (gcx + 0.050, gcy - 0.015),
            (gcx + 0.066, gcy + 0.032),
            (gcx + 0.042, gcy + 0.054),
            (gcx + 0.014, gcy + 0.035),
        ]
        # Subtle golden spotlight halo disc behind the poster's tilted electric guitar
        add_lathe(
            body,
            (gcx, gcy - 0.020, z_p + 0.003),
            [(0.115, 0.0), (0.115, 0.004), (0.0, 0.004)],
            "flyer-paper",
            sides=18,
            axis="z",
        )
        add_extruded_poly(
            body,
            g_body,
            z_p + 0.006,
            z_p + 0.012,
            "ink",
            rot_xyz=(0.0, 0.0, -18.0),
            pivot=gpiv,
        )
        # Poster guitar neck & headstock + tiny gold pickup bars for screen-print detail
        add_box(
            body,
            (gcx - 0.012, gcy + 0.035, z_p + 0.006),
            (gcx + 0.012, gcy + 0.195, z_p + 0.012),
            "ink",
            rot_xyz=(0.0, 0.0, -18.0),
            pivot=gpiv,
        )
        add_box(
            body,
            (gcx - 0.022, gcy + 0.185, z_p + 0.006),
            (gcx + 0.022, gcy + 0.245, z_p + 0.012),
            "ink",
            rot_xyz=(0.0, 0.0, -18.0),
            pivot=gpiv,
        )
        for dy_pk in (-0.025, -0.068):
            add_box(
                body,
                (gcx - 0.028, gcy + dy_pk - 0.009, z_p + 0.011),
                (gcx + 0.028, gcy + dy_pk + 0.009, z_p + 0.0145),
                "sign-gold",
                rot_xyz=(0.0, 0.0, -18.0),
                pivot=gpiv,
            )
        # Brass corner thumbtacks holding the poster to the wall
        for tx in (px0 + 0.036, px1 - 0.036):
            for ty in (py_bot + 0.036, py_top - 0.036):
                add_lathe(
                    body,
                    (tx, ty, z_p + 0.004),
                    [(0.012, 0.0), (0.012, 0.006), (0.005, 0.010), (0.0, 0.010)],
                    "brass",
                    sides=8,
                    axis="z",
                )

        # Companion compact tilted venue flyer pinned below the LIVE poster (px 660..712, y 276..322)
        fx0 = lens.at(660, 298, wall).x
        fx1 = lens.at(712, 298, wall).x
        fy_top = lens.at(686, 276, wall).y
        fy_bot = lens.at(686, 322, wall).y
        fpiv = (0.5 * (fx0 + fx1), 0.5 * (fy_top + fy_bot), wall + 0.008)
        add_box(
            body,
            (fx0, fy_bot, wall),
            (fx1, fy_top, wall + 0.007),
            "flyer-paper",
            rot_xyz=(0.0, 0.0, 4.5),
            pivot=fpiv,
        )
        add_box(
            body,
            (fx0 + 0.030, fy_top - 0.080, wall + 0.005),
            (fx1 - 0.030, fy_top - 0.036, wall + 0.009),
            "price-tag",
            rot_xyz=(0.0, 0.0, 4.5),
            pivot=fpiv,
        )
        add_box(
            body,
            (fx0 + 0.042, fy_top - 0.125, wall + 0.005),
            (fx1 - 0.042, fy_top - 0.098, wall + 0.009),
            "teal-guitar",
            rot_xyz=(0.0, 0.0, 4.5),
            pivot=fpiv,
        )
        for dy_l in (0.165, 0.215):
            add_box(
                body,
                (fx0 + 0.052, fy_top - dy_l - 0.014, wall + 0.005),
                (fx1 - 0.052, fy_top - dy_l, wall + 0.009),
                "ink",
                rot_xyz=(0.0, 0.0, 4.5),
                pivot=fpiv,
            )
        add_lathe(
            body,
            (0.5 * (fx0 + fx1), fy_top - 0.022, wall + 0.007),
            [(0.010, 0.0), (0.010, 0.006), (0.0, 0.008)],
            "price-tag",
            sides=8,
            axis="z",
        )

    def _build_gold_record(self) -> None:
        """Framed Gold Record Award Plaque balancing the right side of the STRINGS rack."""
        lens, wall, body = self.lens, self.wall, self.body
        # --- Right of STRINGS: Framed Gold Record Award Plaque (px 934..986, y 168..264) ---
        # Mirrors the LIVE poster across the STRINGS focal rack, clear of both hit_strings & rival!
        rx0 = lens.at(934, 216, wall).x
        rx1 = lens.at(986, 216, wall).x
        ry_top = lens.at(960, 168, wall).y
        ry_bot = lens.at(960, 266, wall).y
        rcx = 0.5 * (rx0 + rx1)
        fbar = 0.024
        z_rf = wall + 0.032
        # Dark velvet/ebony inner mat + bevelled wood frame
        add_box(body, (rx0 + 0.01, ry_bot + 0.01, wall), (rx1 - 0.01, ry_top - 0.01, wall + 0.016), "door-panel")
        for lo, hi in (
            ((rx0, ry_top - fbar, wall), (rx1, ry_top, z_rf)),
            ((rx0, ry_bot, wall), (rx1, ry_bot + fbar, z_rf)),
            ((rx0, ry_bot, wall), (rx0 + fbar, ry_top, z_rf)),
            ((rx1 - fbar, ry_bot, wall), (rx1, ry_top, z_rf)),
        ):
            add_box(body, lo, hi, "rack-frame", bevel=0.004, segs=1)
        # Sculpted grooved Gold Record LP disc + poster-red center label + spindle
        lp_cy = ry_top - 0.255
        add_lathe(
            body,
            (rcx, lp_cy, wall + 0.015),
            [(0.145, 0.0), (0.145, 0.007), (0.138, 0.009), (0.0, 0.009)],
            "sign-gold",
            sides=20,
            axis="z",
            smooth=True,
        )
        add_lathe(
            body,
            (rcx, lp_cy, wall + 0.023),
            [(0.052, 0.0), (0.052, 0.004), (0.0, 0.004)],
            "price-tag",
            sides=14,
            axis="z",
        )
        add_lathe(
            body,
            (rcx, lp_cy, wall + 0.026),
            [(0.010, 0.0), (0.010, 0.004), (0.0, 0.004)],
            "ink",
            sides=8,
            axis="z",
        )
        # Small brass dedication plaque below the gold LP
        add_box(
            body,
            (rcx - 0.105, ry_bot + 0.068, wall + 0.015),
            (rcx + 0.105, ry_bot + 0.145, wall + 0.024),
            "brass",
            bevel=0.003,
            segs=1,
        )
        add_box(
            body,
            (rcx - 0.078, ry_bot + 0.098, wall + 0.023),
            (rcx + 0.078, ry_bot + 0.114, wall + 0.026),
            "ink",
        )

    # --- `hit_strings`. --------------------------------------------------------------------------

    def strings(self) -> None:
        """The wall-mounted rack of guitar strings behind the counter (`hit_strings`, exact px
        bounds 756..924 x 166..274): bevelled wood display frame with gold inner trim, STRINGS
        header, three metal slat rails with gauge colour markers, 18 smooth upturned J-hook pegs
        — every one bare and empty but the last, where the last pack of strings hangs
        (`hit_last-string`, hidden by the content once the dog has bought it).

        The board stands on its own, outside the hotspot, so it stays on the wall from Act 2 on,
        when `hit_strings` is gone and `object/strings-rack-full` hangs its packs on it. The bare
        pegs are the hotspot's, with a pick-only proxy over the board."""
        room, lens, wall = self.room, self.lens, self.wall
        rack = room.body()
        pegs = room.body()
        proxy = room.body()

        x0 = lens.at(756, 220, wall).x
        x1 = lens.at(924, 220, wall).x
        y_top = lens.at(840, 166, wall).y
        y_bot = lens.at(840, 274, wall).y
        frame_w = 0.034
        z_board = wall + 0.030
        z_frame = wall + 0.056

        # Warm cream recessed display backboard
        add_box(rack, (x0 + 0.015, y_bot + 0.015, wall), (x1 - 0.015, y_top - 0.015, z_board), "rack")

        # Bevelled dark timber outer cabinet frame
        for lo, hi in (
            ((x0, y_top - frame_w, wall), (x1, y_top, z_frame)),
            ((x0, y_bot, wall), (x1, y_bot + frame_w, z_frame)),
            ((x0, y_bot, wall), (x0 + frame_w, y_top, z_frame)),
            ((x1 - frame_w, y_bot, wall), (x1, y_top, z_frame)),
        ):
            add_box(rack, lo, hi, "rack-frame", bevel=0.006, segs=1)

        # Subtle projecting bottom display lip/shelf (completely bare & empty!)
        add_box(
            rack,
            (x0 - 0.008, y_bot - 0.006, wall + 0.020),
            (x1 + 0.008, y_bot + frame_w * 0.72, z_frame + 0.028),
            "rack-frame",
            bevel=0.005,
            segs=1,
        )

        # Crisp gold inner pinstripe accent bordering the backboard
        in_x0, in_x1 = x0 + frame_w, x1 - frame_w
        in_y0, in_y1 = y_bot + frame_w, y_top - frame_w
        pin = 0.009
        for lo, hi in (
            ((in_x0, in_y1 - pin, z_board - 0.002), (in_x1, in_y1, z_board + 0.007)),
            ((in_x0, in_y0, z_board - 0.002), (in_x1, in_y0 + pin, z_board + 0.007)),
            ((in_x0, in_y0, z_board - 0.002), (in_x0 + pin, in_y1, z_board + 0.007)),
            ((in_x1 - pin, in_y0, z_board - 0.002), (in_x1, in_y1, z_board + 0.007)),
        ):
            add_box(rack, lo, hi, "brass")

        # Subtle header rule line beneath STRINGS
        y_rule = lens.at(840, 206, wall).y
        add_box(
            rack,
            (in_x0 + 0.045, y_rule - 0.004, z_board),
            (in_x1 - 0.045, y_rule + 0.004, z_board + 0.005),
            "ink",
        )

        # Crisp Bebas Neue STRINGS lettering
        room.sign(
            "strings-name",
            "STRINGS",
            "ink",
            16 * lens.metres(wall),
            tuple(lens.at(840, 191, z_board + 0.004)),
            spacing=1.5,
        )

        # Three horizontal metallic slatwall tracks + colour-coded string-gauge dots + 18 curved
        # empty J-hook display pegs (compact depth so their shadows stay clean & crisp!)
        gauge_parts = ("red-guitar", "spruce", "teal-guitar", "poster", "brass", "leaf")
        for r_idx, row in enumerate((218, 236, 254)):
            ry = lens.at(840, row, z_board).y
            add_box(
                rack,
                (in_x0 + 0.035, ry - 0.007, z_board),
                (in_x1 - 0.035, ry + 0.007, z_board + 0.006),
                "rack-slat",
                bevel=0.002,
                segs=1,
            )
            for c_idx, column in enumerate(range(784, 900, 22)):
                px = lens.at(column, row, z_board).x
                # Tiny round mounting boss on slat rail
                add_lathe(
                    pegs,
                    (px, ry, z_board + 0.005),
                    [(0.011, 0.0), (0.011, 0.005), (0.006, 0.008), (0.0, 0.008)],
                    "peg",
                    sides=8,
                    axis="z",
                )
                # Smooth upturned curved J-hook display peg
                add_curved_tube(
                    pegs,
                    [
                        (px, ry, z_board + 0.008),
                        (px, ry, z_board + 0.034),
                        (px, ry + 0.007, z_board + 0.043),
                        (px, ry + 0.017, z_board + 0.045),
                    ],
                    [0.0055, 0.0050, 0.0048, 0.0042],
                    "peg",
                    sides=6,
                )
                # Subtle gauge colour-code tab on the top row (classic 6-string gauge colours)
                if r_idx == 0:
                    add_box(
                        pegs,
                        (px - 0.014, ry + 0.015, z_board),
                        (px + 0.014, ry + 0.025, z_board + 0.005),
                        gauge_parts[c_idx % len(gauge_parts)],
                    )

        add_box(proxy, (x0, y_bot, wall), (x1, y_top, z_board), "rack")
        rack.finish("strings-board")
        room.hotspot("strings", pegs.finish("strings"), proxy.finish("proxy_strings"))

        # The last pack of strings (`hit_last-string`), on the second peg of the middle row: a
        # tilted Poster-Red card pack with a cream label, a coil of string and a brass eyelet. Its
        # own node, so the content can hide it once the dog has bought it.
        pack = room.body()
        tag = lens.at(806, 236, z_board + 0.016)
        tag_pivot = (tag.x, tag.y, tag.z)
        add_box(
            pack,
            (tag.x - 0.06, tag.y - 0.15, tag.z - 0.004),
            (tag.x + 0.06, tag.y + 0.008, tag.z + 0.012),
            "price-tag",
            bevel=0.002,
            segs=1,
            rot_xyz=(0.0, 0.0, -9.0),
            pivot=tag_pivot,
        )
        # Cream label across the pack, with a dark coil of string printed on it
        add_box(
            pack,
            (tag.x - 0.046, tag.y - 0.115, tag.z + 0.012),
            (tag.x + 0.046, tag.y - 0.045, tag.z + 0.015),
            "flyer-paper",
            rot_xyz=(0.0, 0.0, -9.0),
            pivot=tag_pivot,
        )
        coil = lens.at(806, 236, z_board + 0.016)
        add_lathe(
            pack,
            (coil.x - 0.012, coil.y - 0.08, coil.z + 0.015),
            [(0.022, 0.0), (0.022, 0.003), (0.012, 0.003), (0.012, 0.0)],
            "ink",
            sides=12,
            axis="z",
        )
        add_lathe(
            pack,
            (tag.x, tag.y - 0.004, tag.z + 0.012),
            [(0.009, 0.0), (0.009, 0.005), (0.0, 0.005)],
            "brass",
            sides=8,
            axis="z",
        )
        room.hotspot("last-string", pack.finish("last-string"))

    # --- The counter. ----------------------------------------------------------------------------

    def counter(self) -> None:
        """The handcrafted wooden shop counter at row 520, split into tight-AABB meshes for the
        counter carcass, overhanging counter-top, vintage cash register, and left-counter service
        bell & accessories."""
        counter = self._finish_part("counter", self._build_counter_carcass)
        top = self._finish_part("counter-top", self._build_counter_top)
        till = self._finish_part("till", self._build_till)
        props = self._finish_part("counter-props", self._build_counter_props)
        self.room.hotspot("counter", counter, top, till, props, strict=False)

    def _build_counter_top(self) -> None:
        """Overhanging bevelled mahogany countertop exported as `counter-top` for height tests."""
        lens, body = self.lens, self.body
        front = lens.depth_at(COUNTER_ROW)
        back = front - COUNTER_DEPTH
        y_under = lens.at(680, COUNTER_UNDER, front).y
        y_top = lens.at(672, COUNTER_TOP, front + 0.05).y
        x_top_l = lens.at(672, COUNTER_TOP, front + 0.05).x
        x_top_r = lens.at(1008, COUNTER_TOP, front + 0.05).x
        z_ov_back = back - 0.04
        z_ov_front = front + 0.052
        add_box(
            body,
            (x_top_l, y_under + 0.018, z_ov_back),
            (x_top_r, y_top, z_ov_front),
            "counter-top",
            bevel=0.014,
            segs=2,
            smooth_bevel=True,
        )

    def _build_counter_carcass(self) -> None:
        lens, body = self.lens, self.body
        front = lens.depth_at(COUNTER_ROW)
        back = front - COUNTER_DEPTH
        x_body_l = lens.at(680, COUNTER_ROW, front).x
        x_body_r = lens.at(1000, COUNTER_ROW, front).x
        y_under = lens.at(680, COUNTER_UNDER, front).y
        x_top_l = lens.at(672, COUNTER_TOP, front + 0.05).x
        x_top_r = lens.at(1008, COUNTER_TOP, front + 0.05).x
        y_plinth = 0.095

        # Main timber carcass (recessed slightly above toe-kick plinth)
        add_box(
            body,
            (x_body_l, y_plinth - 0.01, back),
            (x_body_r, y_under + 0.01, front),
            "counter",
            bevel=0.008,
            segs=1,
        )

        # Recessed dark toe-kick plinth + subtle brass foot trim bar
        add_box(
            body,
            (x_body_l + 0.035, 0.0, back + 0.02),
            (x_body_r - 0.035, y_plinth, front - 0.018),
            "plinth",
            bevel=0.004,
            segs=1,
        )
        add_box(
            body,
            (x_body_l + 0.01, y_plinth - 0.014, front - 0.022),
            (x_body_r - 0.01, y_plinth + 0.008, front + 0.014),
            "brass",
            bevel=0.003,
            segs=1,
        )

        # Stepped cove frieze under the countertop overhang
        add_box(
            body,
            (x_top_l + 0.024, y_under - 0.028, back - 0.015),
            (x_top_r - 0.024, y_under + 0.020, front + 0.026),
            "counter-panel",
            bevel=0.007,
            segs=1,
        )
        # Four carved wooden bracket corbels tucked under the front overhang
        for px_c in (688, 792, 896, 992):
            cx = lens.at(px_c, 382, front).x
            add_extruded_poly(
                body,
                [
                    (cx - 0.020, y_under - 0.088),
                    (cx + 0.020, y_under - 0.088),
                    (cx + 0.024, y_under - 0.015),
                    (cx - 0.024, y_under - 0.015),
                ],
                front - 0.005,
                front + 0.028,
                "counter-panel",
                bevel_front=0.006,
            )

        # Four vertical bevelled pilasters framing the three recessed front bays
        y_pan_bot = y_plinth + 0.055
        y_pan_top = y_under - 0.052
        for px_s in (684, 792, 896, 996):
            sx = lens.at(px_s, 450, front).x
            add_box(
                body,
                (sx - 0.024, y_plinth + 0.006, front - 0.004),
                (sx + 0.024, y_under - 0.018, front + 0.020),
                "counter-panel",
                bevel=0.005,
                segs=1,
            )

        # Three deeply framed fielded panels on the counter front
        for px0, px1 in ((695, 783), (801, 888), (905, 988)):
            ax0 = lens.at(px0, 450, front).x
            ax1 = lens.at(px1, 450, front).x
            bar = 0.026
            # Dark bevelled outer panel moulding
            for lo, hi in (
                ((ax0, y_pan_top - bar, front - 0.002), (ax1, y_pan_top, front + 0.022)),
                ((ax0, y_pan_bot, front - 0.002), (ax1, y_pan_bot + bar, front + 0.022)),
                ((ax0, y_pan_bot, front - 0.002), (ax0 + bar, y_pan_top, front + 0.022)),
                ((ax1 - bar, y_pan_bot, front - 0.002), (ax1, y_pan_top, front + 0.022)),
            ):
                add_box(body, lo, hi, "counter-recess", bevel=0.005, segs=1)
            # Inner shadow reveal
            add_box(
                body,
                (ax0 + bar, y_pan_bot + bar, front - 0.002),
                (ax1 - bar, y_pan_top - bar, front + 0.008),
                "counter-recess",
            )
            # Raised chamfered wooden center field catching crisp 2-tone toon highlights
            add_box(
                body,
                (ax0 + bar + 0.022, y_pan_bot + bar + 0.022, front + 0.005),
                (ax1 - bar - 0.022, y_pan_top - bar - 0.022, front + 0.022),
                "counter",
                bevel=0.014,
                segs=1,
                smooth_bevel=False,
            )

    def _build_till(self) -> None:
        """Sculpted vintage cast-metal cash register / till on the right end of the counter."""
        lens, body = self.lens, self.body
        front = lens.depth_at(COUNTER_ROW)
        y_top = lens.at(672, COUNTER_TOP, front + 0.05).y
        # --- Sculpted Vintage Cash Register / Till (right end of counter) ---
        tx = lens.at(952, COUNTER_TOP, front).x
        tz = front - 0.27
        # Rounded cast-metal drawer base
        add_box(
            body,
            (tx - 0.185, y_top - 0.004, tz - 0.175),
            (tx + 0.185, y_top + 0.105, tz + 0.175),
            "till",
            bevel=0.012,
            segs=2,
        )
        # Recessed cash drawer front panel with brass trim & curved drawer pull
        add_box(
            body,
            (tx - 0.155, y_top + 0.016, tz + 0.168),
            (tx + 0.155, y_top + 0.088, tz + 0.184),
            "till-dark",
            bevel=0.004,
            segs=1,
        )
        add_curved_tube(
            body,
            [
                (tx - 0.042, y_top + 0.052, tz + 0.182),
                (tx - 0.036, y_top + 0.052, tz + 0.204),
                (tx + 0.036, y_top + 0.052, tz + 0.204),
                (tx + 0.042, y_top + 0.052, tz + 0.182),
            ],
            [0.006, 0.0065, 0.0065, 0.006],
            "brass",
            sides=8,
        )
        # Sculpted sloped upper housing (extruded side profile along X)
        add_moulding_x(
            body,
            tx - 0.165,
            tx + 0.165,
            [
                (y_top + 0.100, tz - 0.160),
                (y_top + 0.100, tz + 0.152),
                (y_top + 0.130, tz + 0.152),
                (y_top + 0.248, tz - 0.055),
                (y_top + 0.262, tz - 0.085),
                (y_top + 0.262, tz - 0.155),
                (y_top + 0.242, tz - 0.165),
            ],
            "till",
            smooth=False,
        )
        # Side dark cast trim cheeks framing the sloped keypad
        for side in (-1, 1):
            add_box(
                body,
                (tx + side * 0.158 - 0.014, y_top + 0.102, tz - 0.162),
                (tx + side * 0.158 + 0.014, y_top + 0.256, tz - 0.065),
                "till-dark",
                bevel=0.006,
                segs=1,
            )
        # Recessed dark key-bed + 12 sculpted rounded vintage register keys (+ 1 red TOTAL key)
        for row in range(3):
            for col in range(4):
                kx = tx - 0.096 + 0.064 * col
                kz = tz + 0.108 - 0.066 * row
                ky = y_top + 0.128 + 0.56 * (tz + 0.140 - kz)
                kpart = "price-tag" if (row == 0 and col == 3) else "till-keys"
                add_box(
                    body,
                    (kx - 0.022, ky, kz - 0.020),
                    (kx + 0.022, ky + 0.024, kz + 0.020),
                    kpart,
                    bevel=0.005,
                    segs=1,
                )
        # Framed angled vintage top display hood (dark housing + brass bezel + glowing teal readout)
        add_box(
            body,
            (tx - 0.122, y_top + 0.255, tz - 0.158),
            (tx + 0.122, y_top + 0.362, tz - 0.092),
            "till-dark",
            bevel=0.009,
            segs=2,
        )
        add_box(
            body,
            (tx - 0.105, y_top + 0.270, tz - 0.098),
            (tx + 0.105, y_top + 0.346, tz - 0.086),
            "brass",
            bevel=0.004,
            segs=1,
        )
        add_box(
            body,
            (tx - 0.094, y_top + 0.280, tz - 0.090),
            (tx + 0.094, y_top + 0.336, tz - 0.082),
            "till-display",
        )
        # Curled white paper receipt peeking out the upper-left receipt slot
        add_curved_tube(
            body,
            [
                (tx - 0.115, y_top + 0.245, tz - 0.030),
                (tx - 0.115, y_top + 0.290, tz - 0.015),
                (tx - 0.115, y_top + 0.315, tz + 0.025),
            ],
            [(0.026, 0.004), (0.026, 0.004), (0.026, 0.003)],
            "flyer-paper",
            sides=6,
            up_hint=(1.0, 0.0, 0.0),
        )
        # Brass vintage crank handle on the right side of the till
        add_curved_tube(
            body,
            [
                (tx + 0.168, y_top + 0.165, tz - 0.045),
                (tx + 0.215, y_top + 0.165, tz - 0.045),
                (tx + 0.215, y_top + 0.225, tz - 0.015),
                (tx + 0.248, y_top + 0.225, tz - 0.015),
            ],
            [0.009, 0.008, 0.008, 0.011],
            "brass",
            sides=8,
        )

    def _build_counter_props(self) -> None:
        """Lathed brass service bell, wooden pick cup with colourful picks, and stacked songbooks."""
        lens, body = self.lens, self.body
        front = lens.depth_at(COUNTER_ROW)
        y_top = lens.at(672, COUNTER_TOP, front + 0.05).y
        # --- Sculpted Brass Service Bell (left-center of counter) ---
        bx = lens.at(728, COUNTER_TOP, front).x
        bz = front - 0.21
        # Turned dark-wood base plinth
        add_lathe(
            body,
            (bx, y_top - 0.002, bz),
            [(0.068, 0.0), (0.068, 0.012), (0.060, 0.020), (0.0, 0.020)],
            "plinth",
            sides=16,
            axis="y",
        )
        # Smooth domed brass service bell + top plunger button
        add_lathe(
            body,
            (bx, y_top + 0.018, bz),
            [
                (0.056, 0.0),
                (0.059, 0.008),
                (0.054, 0.024),
                (0.042, 0.042),
                (0.024, 0.054),
                (0.009, 0.058),
                (0.009, 0.068),
                (0.014, 0.072),
                (0.012, 0.077),
                (0.0, 0.078),
            ],
            "brass",
            sides=18,
            axis="y",
            smooth=True,
        )

        # --- Turned Wooden Guitar-Pick Cup with Colourful Picks (left of dog silhouette) ---
        px_cup = lens.at(768, COUNTER_TOP, front).x
        pz_cup = front - 0.26
        add_lathe(
            body,
            (px_cup, y_top - 0.002, pz_cup),
            [
                (0.036, 0.0),
                (0.044, 0.025),
                (0.050, 0.062),
                (0.052, 0.088),
                (0.046, 0.094),
                (0.038, 0.088),
                (0.034, 0.048),
            ],
            "counter-top",
            sides=14,
            axis="y",
            smooth=True,
        )
        # Five colourful miniature guitar picks fanned out of the pick cup
        for dx_p, dz_p, tilt_z, yaw_y, ppart in (
            (-0.020, 0.006, 22.0, -15.0, "red-guitar"),
            (-0.006, -0.010, 8.0, 12.0, "teal-guitar"),
            (0.010, 0.008, -14.0, -8.0, "sign-gold"),
            (0.022, -0.004, -28.0, 20.0, "poster"),
            (0.002, 0.016, 4.0, -25.0, "flyer-paper"),
        ):
            p_cx, p_cy, p_cz = px_cup + dx_p, y_top + 0.104, pz_cup + dz_p
            add_extruded_poly(
                body,
                [
                    (p_cx - 0.015, p_cy + 0.012),
                    (p_cx, p_cy + 0.022),
                    (p_cx + 0.015, p_cy + 0.012),
                    (p_cx + 0.012, p_cy - 0.010),
                    (p_cx, p_cy - 0.026),
                    (p_cx - 0.012, p_cy - 0.010),
                ],
                p_cz - 0.003,
                p_cz + 0.003,
                ppart,
                rot_xyz=(0.0, yaw_y, tilt_z),
                pivot=(p_cx, p_cy, p_cz),
            )

        # --- Neat Stack of Sheet Music / Vintage Songbooks (far left end of counter) ---
        sx = lens.at(690, COUNTER_TOP, front).x
        sz = front - 0.30
        for idx, (dy, yaw, cover_part) in enumerate(
            ((0.0, 6.0, "mahogany"), (0.016, -4.0, "poster"), (0.032, 3.0, "leaf"))
        ):
            add_box(
                body,
                (sx - 0.095, y_top + dy, sz - 0.125),
                (sx + 0.095, y_top + dy + 0.013, sz + 0.125),
                "flyer-paper",
                rot_xyz=(0.0, yaw, 0.0),
                pivot=(sx, y_top + dy, sz),
            )
            add_box(
                body,
                (sx - 0.098, y_top + dy + 0.012, sz - 0.128),
                (sx + 0.098, y_top + dy + 0.016, sz + 0.128),
                cover_part,
                rot_xyz=(0.0, yaw, 0.0),
                pivot=(sx, y_top + dy, sz),
            )
        # Gold emblem stripe on top songbook cover
        add_box(
            body,
            (sx - 0.055, y_top + 0.047, sz - 0.055),
            (sx + 0.055, y_top + 0.051, sz + 0.025),
            "sign-gold",
            rot_xyz=(0.0, 3.0, 0.0),
            pivot=(sx, y_top + 0.048, sz),
        )

    # --- The amps. -------------------------------------------------------------------------------

    def amps(self) -> None:
        """A sculpted vintage 4x12 tube half-stack on the right (with draped instrument cable)
        and a boutique retro combo amp on the left, each in its own tight-AABB mesh."""
        stack = self._finish_part("amp-stack", self._build_amp_stack)
        combo = self._finish_part("amp-combo", self._build_amp_combo)
        self.room.hotspot("amps", stack, combo, strict=False)

    def _build_amp_stack(self) -> None:
        stack = self.lens.at(1052, 480, self.wall).x
        self.amp(stack, 0.68, 0.0, 0.72, 0.38, speakers=4, has_feet=True)
        self.amp(stack, 0.64, 0.72, 0.26, 0.32, speakers=0, has_feet=False)
        # Draped 1/4-inch instrument patch cable connecting amp head down the right flank
        cx = stack + 0.32
        cz = self.wall + 0.24
        add_curved_tube(
            self.body,
            [
                (stack + 0.23, 0.86, self.wall + 0.33),
                (stack + 0.28, 0.85, self.wall + 0.36),
                (cx + 0.03, 0.76, cz + 0.10),
                (cx + 0.04, 0.52, cz + 0.06),
                (cx + 0.02, 0.30, cz + 0.02),
                (cx - 0.02, 0.42, cz - 0.04),
            ],
            [0.0085] * 6,
            "cord",
            sides=8,
        )
        # Brass 1/4" jack plug plugged into the amp head faceplate
        add_lathe(
            self.body,
            (stack + 0.23, 0.86, self.wall + 0.32),
            [(0.010, 0.0), (0.010, 0.024), (0.006, 0.030), (0.0, 0.030)],
            "brass",
            sides=8,
            axis="z",
        )

    def _build_amp_combo(self) -> None:
        combo = self.lens.at(400, 480, self.wall).x
        self.amp(combo, 0.58, 0.0, 0.50, 0.32, speakers=1, has_feet=True, top_panel=True)
        # Prop place on the combo's top, right of its carry handle, where the shop's amp manual
        # lies (`place_amp`, object/amp-manual).
        self.room.place_node("amp", (combo + 0.212, 0.50, self.wall + 0.055 + 0.16), facing=-8)

    def amp(
        self,
        x: float,
        width: float,
        y: float,
        height: float,
        deep: float,
        speakers: int,
        *,
        has_feet: bool = True,
        top_panel: bool = False,
    ) -> None:
        """A sculpted vintage tube amp cabinet or head with rounded tolex edges, chrome corner
        protectors, cream piping bezel, recessed grille cloth & speaker cones, vintage gold
        nameplate, turned control knobs, pilot jewel light, and curved padded carry strap."""
        body, z = self.body, self.wall + 0.055
        foot_h = 0.022 if has_feet else 0.0
        y0 = y + foot_h
        h = height - foot_h
        left, right, front = x - width / 2, x + width / 2, z + deep

        # Rubber feet grounding the cabinet
        if has_feet:
            for fx in (left + 0.065, right - 0.065):
                for fz in (z + 0.055, front - 0.055):
                    add_lathe(
                        body,
                        (fx, y, fz),
                        [(0.028, 0.0), (0.024, foot_h + 0.004)],
                        "iron",
                        sides=10,
                        axis="y",
                    )

        # Rounded-corner dark leatherette tolex cabinet shell
        add_box(
            body,
            (left, y0, z),
            (right, y0 + h, front),
            "amp",
            bevel=0.022,
            segs=2,
            smooth_bevel=True,
        )

        # Sculpted metallic corner protector caps on the four front corners
        cap = 0.034
        for sx in (left, right):
            for sy in (y0, y0 + h):
                cx_c = sx + (0.012 if sx == left else -0.012)
                cy_c = sy + (0.012 if sy == y0 else -0.012)
                add_box(
                    body,
                    (cx_c - cap * 0.5, cy_c - cap * 0.5, front - 0.026),
                    (cx_c + cap * 0.5, cy_c + cap * 0.5, front + 0.006),
                    "chrome",
                    bevel=0.008,
                    segs=1,
                )

        rim = 0.042
        if speakers:
            panel_h = 0.095 if top_panel else 0.0
            g_top = y0 + h - rim - panel_h
            g_bot = y0 + rim
            # Cream piping border framing the recessed grille cloth
            pip = 0.012
            for lo, hi in (
                ((left + rim - pip, g_top, front - 0.006), (right - rim + pip, g_top + pip, front + 0.009)),
                ((left + rim - pip, g_bot - pip, front - 0.006), (right - rim + pip, g_bot, front + 0.009)),
                ((left + rim - pip, g_bot - pip, front - 0.006), (left + rim, g_top + pip, front + 0.009)),
                ((right - rim, g_bot - pip, front - 0.006), (right - rim + pip, g_top + pip, front + 0.009)),
            ):
                add_box(body, lo, hi, "amp-trim", bevel=0.003, segs=1)

            # Woven grille cloth face
            add_box(
                body,
                (left + rim, g_bot, front - 0.004),
                (right - rim, g_top, front + 0.005),
                "amp-grille",
            )

            # Sculpted circular speaker rings & rounded dustcaps subtly visible behind grille
            across = 2 if speakers == 4 else 1
            rows = speakers // across
            gw = (right - rim) - (left + rim)
            gh = g_top - g_bot
            for i in range(speakers):
                cx_s = left + rim + gw * (i % across + 0.5) / across
                cy_s = g_bot + gh * (i // across + 0.5) / rows
                radius = 0.42 * min(gw / across, gh / rows)
                add_lathe(
                    body,
                    (cx_s, cy_s, front + 0.004),
                    [
                        (radius, 0.0),
                        (radius * 0.94, 0.004),
                        (radius * 0.35, 0.006),
                        (radius * 0.28, 0.011),
                        (0.0, 0.012),
                    ],
                    "amp",
                    sides=16,
                    axis="z",
                    smooth=True,
                )

            # Classic vintage gold amp nameplate badge across upper grille
            add_box(
                body,
                (x - 0.088, g_top - 0.052, front + 0.005),
                (x + 0.088, g_top - 0.022, front + 0.016),
                "sign-gold",
                bevel=0.003,
                segs=1,
            )

            # Boutique combo's top brushed-gold control strip
            if top_panel:
                py0 = g_top + 0.024
                py1 = y0 + h - rim + 0.006
                self._amp_controls(left + rim, right - rim, py0, py1, front, count=5)
        else:
            # Dedicated tube amp head: brushed gold control faceplate + upper grille vent
            p_bot = y0 + 0.038
            p_top = y0 + h * 0.54
            self._amp_controls(left + rim, right - rim, p_bot, p_top, front, count=6)
            # Upper vented tube-chassis mesh band + gold emblem bar
            v_bot = p_top + 0.016
            v_top = y0 + h - rim + 0.004
            add_box(
                body,
                (left + rim, v_bot, front - 0.002),
                (right - rim, v_top, front + 0.007),
                "amp-grille",
                bevel=0.002,
                segs=1,
            )
            add_box(
                body,
                (x - 0.095, 0.5 * (v_bot + v_top) - 0.014, front + 0.006),
                (x + 0.095, 0.5 * (v_bot + v_top) + 0.014, front + 0.016),
                "sign-gold",
                bevel=0.003,
                segs=1,
            )

        # Curved padded leather carry handle with chrome end-caps on top of the head / combo
        if speakers != 4:
            htop = y0 + h
            hz = z + deep * 0.5
            for side in (-1, 1):
                add_box(
                    body,
                    (x + side * 0.125 - 0.018, htop - 0.004, hz - 0.018),
                    (x + side * 0.125 + 0.018, htop + 0.020, hz + 0.018),
                    "chrome",
                    bevel=0.005,
                    segs=1,
                )
            add_curved_tube(
                body,
                [
                    (x - 0.120, htop + 0.014, hz),
                    (x - 0.095, htop + 0.044, hz),
                    (x, htop + 0.052, hz),
                    (x + 0.095, htop + 0.044, hz),
                    (x + 0.120, htop + 0.014, hz),
                ],
                [(0.011, 0.016), (0.012, 0.018), (0.013, 0.020), (0.012, 0.018), (0.011, 0.016)],
                "case-leather",
                sides=8,
                up_hint=(0.0, 1.0, 0.0),
            )

    def _amp_controls(
        self, x0: float, x1: float, y0: float, y1: float, front: float, *, count: int
    ) -> None:
        """Brushed gold control faceplate with turned skirted knobs, toggle switches & red pilot."""
        body = self.body
        add_box(
            body,
            (x0, y0, front - 0.002),
            (x1, y1, front + 0.009),
            "amp-trim",
            bevel=0.003,
            segs=1,
        )
        ym = 0.5 * (y0 + y1)
        span = x1 - x0
        # Glowing red pilot jewel indicator on left
        add_ellipsoid(
            body,
            (x0 + 0.032, ym, front + 0.012),
            (0.011, 0.011, 0.010),
            "jewel-red",
            u_segs=8,
            v_segs=4,
        )
        # Tiny metallic power toggle switch next to pilot
        add_curved_tube(
            body,
            [(x0 + 0.064, ym, front + 0.008), (x0 + 0.064, ym + 0.008, front + 0.026)],
            [0.0045, 0.0035],
            "chrome",
            sides=6,
        )
        # Turned skirted vintage amp knobs (black base + gold cap)
        k_start = x0 + 0.115
        k_end = x1 - 0.045
        for i in range(count):
            kx = k_start + (k_end - k_start) * i / max(1, count - 1)
            add_lathe(
                body,
                (kx, ym, front + 0.008),
                [(0.017, 0.0), (0.015, 0.010), (0.013, 0.022)],
                "iron",
                sides=10,
                axis="z",
                smooth=True,
            )
            add_lathe(
                body,
                (kx, ym, front + 0.028),
                [(0.012, 0.0), (0.011, 0.005), (0.0, 0.006)],
                "knob",
                sides=10,
                axis="z",
                smooth=True,
            )

    # --- Curated music-shop storytelling props (all safely behind walkable z = -2.061). ----------

    def props(self) -> None:
        """Lived-in indie music-shop furniture and details placed neatly along the back wall
        and corners without intruding into the walkable floor or character silhouettes:
        - vintage wooden try-out stool beside the combo amp (`x=312`),
        - floor A-frame guitar stand holding an angled acoustic guitar (`x=518`),
        - slatted wooden vinyl & sheet-music browsing crate (`x=602`),
        - wall-mounted floating shelf with a wooden pyramid metronome & coiled cable (`x=495..595`),
        - sculpted contoured vintage hardshell guitar case leaning right of the stack (`x=1225`),
        - wall cable/strap peg rack on the far left of the door (`x=28`),
        - warm flat woven vintage shop rug on the floorboards."""
        self._finish_part("stool", self._try_out_stool)
        self._finish_part("floor-guitar", self._floor_guitar_stand)
        self.room.hotspot("vinyl", self._finish_part("vinyl-crate", self._vinyl_crate), strict=False)
        self._finish_part("wall-shelf", self._wall_metronome_shelf)
        self._finish_part("hardcase", self._guitar_hardcase)
        self._finish_part("left-pegs", self._left_wall_pegs)
        self._finish_part("rug", self._vintage_rug)

    def _try_out_stool(self) -> None:
        """Classic four-legged wooden guitar-shop try-out stool with turned brass footrest ring,
        tucked neatly between Paws' start spot and the left boutique combo amp."""
        body, lens = self.body, self.lens
        z_c = self.wall + 0.34
        cx = lens.at(316, 480, self.wall).x
        seat_y = 0.56
        # Facing the room, for trying a guitar out.
        self.room.seat("stool", (cx, seat_y + 0.06, z_c + 0.15), kind="stool")
        # Rounded wooden stool seat cushion (bevelled turned oak disc)
        add_lathe(
            body,
            (cx, seat_y, z_c),
            [
                (0.155, 0.0),
                (0.172, 0.012),
                (0.175, 0.036),
                (0.165, 0.052),
                (0.135, 0.058),
                (0.0, 0.060),
            ],
            "counter-top",
            sides=16,
            axis="y",
            smooth=True,
        )
        # Four gently splayed tapered wooden legs
        for ang_deg in (35, 125, 215, 305):
            a = math.radians(ang_deg)
            ca, sa = math.cos(a), math.sin(a)
            top_p = (cx + 0.115 * ca, seat_y + 0.008, z_c + 0.115 * sa)
            bot_p = (cx + 0.178 * ca, 0.0, z_c + 0.178 * sa)
            add_curved_tube(body, [bot_p, top_p], [0.014, 0.020], "counter", sides=8)
            # Dark rubber leg tip ferrule
            add_curved_tube(
                body,
                [bot_p, (cx + 0.173 * ca, 0.035, z_c + 0.173 * sa)],
                [0.0155, 0.0155],
                "iron",
                sides=8,
            )
        # Circular brass footrest ring linking all four legs at y = 0.21 m
        ring_y = 0.21
        ring_r = 0.156
        ring_pts = [
            (cx + ring_r * math.cos(2 * math.pi * i / 16), ring_y, z_c + ring_r * math.sin(2 * math.pi * i / 16))
            for i in range(17)
        ]
        add_curved_tube(body, ring_pts, [0.009] * len(ring_pts), "brass", sides=6, cap_start=False, cap_end=False)

    def _floor_guitar_stand(self) -> None:
        """Tubular A-frame floor guitar stand (`x=512`, against the back wall) cradling an
        angled vintage burgundy-mahogany acoustic guitar."""
        body, lens = self.body, self.lens
        cx = lens.at(512, 480, self.wall).x
        cz = self.wall + 0.36

        # Tubular black A-frame stand legs & cradle arms
        for side in (-1, 1):
            add_curved_tube(
                body,
                [
                    (cx + side * 0.19, 0.012, cz + 0.14),
                    (cx + side * 0.15, 0.28, cz + 0.02),
                    (cx + side * 0.08, 0.50, cz - 0.08),
                ],
                [0.011, 0.011, 0.011],
                "iron",
                sides=6,
            )
            # Rear tripod strut
            add_curved_tube(
                body,
                [
                    (cx + side * 0.15, 0.012, cz - 0.17),
                    (cx + side * 0.08, 0.48, cz - 0.08),
                ],
                [0.010, 0.010],
                "iron",
                sides=6,
            )
            # Padded front cradle hooks holding the lower bout
            add_curved_tube(
                body,
                [
                    (cx + side * 0.16, 0.11, cz + 0.08),
                    (cx + side * 0.16, 0.10, cz + 0.19),
                    (cx + side * 0.16, 0.15, cz + 0.22),
                ],
                [0.012, 0.012, 0.011],
                "hook",
                sides=6,
            )
        # Top neck-rest crossbar
        add_curved_tube(
            body,
            [(cx - 0.085, 0.49, cz - 0.08), (cx + 0.085, 0.49, cz - 0.08)],
            [0.012, 0.012],
            "iron",
            sides=6,
        )

        # Tilted sunburst/mahogany guitar resting in the A-frame stand (pitched back 13°, yawed -12°)
        piv = (cx, 0.14, cz + 0.06)
        rot = (-13.0, -12.0, 0.0)
        base_y = 0.12
        # Compact hourglass acoustic silhouette in local coords (centered at cx, base_y)
        g_prof = [
            (0.00, 0.000),
            (0.02, 0.070),
            (0.06, 0.135),
            (0.13, 0.180),
            (0.21, 0.176),
            (0.28, 0.128),
            (0.34, 0.106),  # waist
            (0.41, 0.138),
            (0.47, 0.134),
            (0.51, 0.090),
            (0.53, 0.036),
        ]
        right = [(cx + hw, base_y + h) for h, hw in g_prof]
        left = [(cx - hw, base_y + h) for h, hw in reversed(g_prof) if hw > 1e-4]
        g_contour = _smooth_closed_2d(right + left, iterations=1)
        # Warm honey-spruce acoustic guitar with mahogany back/sides & cream binding (contrasts
        # cleanly with the red Flying V on the wall above!)
        add_extruded_poly(body, g_contour, cz - 0.01, cz + 0.074, "mahogany", bevel_back=0.007, rot_xyz=rot, pivot=piv)
        add_extruded_poly(body, g_contour, cz + 0.072, cz + 0.080, "cream-binding", rot_xyz=rot, pivot=piv)
        add_extruded_poly(
            body,
            _inset_2d(g_contour, 0.005),
            cz + 0.078,
            cz + 0.086,
            "spruce",
            bevel_front=0.003,
            rot_xyz=rot,
            pivot=piv,
        )
        # Teardrop tortoiseshell pickguard on the floor acoustic
        fpg = [
            (cx + 0.044, base_y + 0.37),
            (cx + 0.082, base_y + 0.34),
            (cx + 0.104, base_y + 0.27),
            (cx + 0.092, base_y + 0.21),
            (cx + 0.056, base_y + 0.24),
            (cx + 0.054, base_y + 0.32),
        ]
        add_extruded_poly(body, fpg, cz + 0.084, cz + 0.089, "tortoise", rot_xyz=rot, pivot=piv)
        # Soundhole & rosette + bridge + saddle
        hole_cy = base_y + 0.34
        for rad, z0, z1, mpart in (
            (0.062, cz + 0.085, cz + 0.089, "cream-binding"),
            (0.055, cz + 0.086, cz + 0.090, "mahogany"),
            (0.047, cz + 0.088, cz + 0.093, "sound-hole"),
        ):
            h_pts = [
                (cx + rad * math.cos(2 * math.pi * i / 16), hole_cy + rad * math.sin(2 * math.pi * i / 16))
                for i in range(16)
            ]
            add_extruded_poly(body, h_pts, z0, z1, mpart, rot_xyz=rot, pivot=piv)
        add_box(
            body,
            (cx - 0.066, base_y + 0.165, cz + 0.084),
            (cx + 0.066, base_y + 0.190, cz + 0.099),
            "headstock",
            bevel=0.003,
            segs=1,
            rot_xyz=rot,
            pivot=piv,
        )
        add_box(
            body,
            (cx - 0.040, base_y + 0.178, cz + 0.098),
            (cx + 0.040, base_y + 0.184, cz + 0.103),
            "cream-binding",
            rot_xyz=rot,
            pivot=piv,
        )
        # Neck & fretboard rising cleanly above the body
        add_box(
            body,
            (cx - 0.028, base_y + 0.51, cz + 0.042),
            (cx + 0.028, base_y + 0.90, cz + 0.076),
            "fretboard",
            bevel=0.004,
            segs=1,
            rot_xyz=rot,
            pivot=piv,
        )
        add_box(
            body,
            (cx - 0.046, base_y + 0.89, cz + 0.040),
            (cx + 0.046, base_y + 1.05, cz + 0.068),
            "headstock",
            bevel=0.005,
            segs=1,
            rot_xyz=rot,
            pivot=piv,
        )
        # Tuners on the floor guitar headstock
        for ty in (0.93, 0.98, 1.02):
            for side in (-1, 1):
                p_t = _xform_point((cx + side * 0.058, base_y + ty, cz + 0.054), rot, piv)
                add_ellipsoid(body, p_t, (0.011, 0.012, 0.007), "brass", u_segs=6, v_segs=4)

    def _vinyl_crate(self) -> None:
        """Slatted wooden browsing crate tucked cleanly to the left of the shop counter (`x=610`),
        filled with colourful vintage vinyl LPs and guitar chord books."""
        body, lens = self.body, self.lens
        cx = lens.at(608, 480, self.wall).x
        cz = self.wall + 0.34
        hw, hd, h = 0.21, 0.20, 0.30

        # Four corner posts + slatted crate rails
        for sx in (-1, 1):
            for sz in (-1, 1):
                add_box(
                    body,
                    (cx + sx * (hw - 0.018) - 0.016, 0.0, cz + sz * (hd - 0.018) - 0.016),
                    (cx + sx * (hw - 0.018) + 0.016, h, cz + sz * (hd - 0.018) + 0.016),
                    "counter-top",
                    bevel=0.003,
                    segs=1,
                )
        for ry in (0.03, 0.13, 0.23):
            # Front & back slats
            for sz in (-1, 1):
                add_box(
                    body,
                    (cx - hw, ry, cz + sz * hd - (0.018 if sz > 0 else 0.0)),
                    (cx + hw, ry + 0.068, cz + sz * hd + (0.0 if sz > 0 else 0.018)),
                    "counter",
                    bevel=0.003,
                    segs=1,
                )
            # Side slats
            for sx in (-1, 1):
                add_box(
                    body,
                    (cx + sx * hw - (0.018 if sx > 0 else 0.0), ry, cz - hd + 0.01),
                    (cx + sx * hw + (0.0 if sx > 0 else 0.018), ry + 0.068, cz + hd - 0.01),
                    "counter-panel",
                    bevel=0.003,
                    segs=1,
                )
        # Crate bottom floorboard
        add_box(body, (cx - hw + 0.01, 0.015, cz - hd + 0.01), (cx + hw - 0.01, 0.036, cz + hd - 0.01), "plinth")

        # Colourful vintage vinyl LP sleeves peeking over the crate rim at slightly fanned angles
        sleeves = (
            (-0.11, -10.0, "red-guitar"),
            (-0.06, -5.0, "flyer-paper"),
            (-0.01, 2.0, "teal-guitar"),
            (0.04, 6.0, "poster"),
            (0.09, 10.0, "spruce"),
            (0.13, 14.0, "vinyl"),
        )
        for dz_s, tilt_x, spart in sleeves:
            spiv = (cx, 0.18, cz + dz_s)
            add_box(
                body,
                (cx - 0.165, 0.05, cz + dz_s - 0.009),
                (cx + 0.165, 0.375, cz + dz_s + 0.009),
                spart,
                bevel=0.002,
                segs=1,
                rot_xyz=(tilt_x, 0.0, 0.0),
                pivot=spiv,
            )
        # Front sleeve subtle graphic cover square (gold band) so the front LP looks printed
        add_box(
            body,
            (cx - 0.115, 0.285, cz + 0.145),
            (cx + 0.115, 0.345, cz + 0.155),
            "sign-gold",
            rot_xyz=(14.0, 0.0, 0.0),
            pivot=(cx, 0.18, cz + 0.13),
        )

    def _wall_metronome_shelf(self) -> None:
        """Small floating timber wall shelf tucked on the wainscoting wall space right of the
        left combo amp (`x=462`, `y=362`), holding a vintage pyramid wooden metronome and a
        small red stompbox overdrive pedal."""
        body, lens, wall = self.body, self.lens, self.wall
        sx0 = lens.at(446, 360, wall).x
        sx1 = lens.at(504, 360, wall).x
        sy = lens.at(475, 360, wall).y
        scx = 0.5 * (sx0 + sx1)

        # Chamfered wooden floating wall shelf + two small brass L-brackets underneath
        add_box(
            body,
            (sx0, sy - 0.026, wall),
            (sx1, sy, wall + 0.175),
            "rail",
            bevel=0.005,
            segs=1,
        )
        for bx in (sx0 + 0.065, sx1 - 0.065):
            add_curved_tube(
                body,
                [(bx, sy - 0.095, wall + 0.01), (bx, sy - 0.025, wall + 0.135)],
                [0.008, 0.008],
                "iron",
                sides=6,
            )

        # Classic vintage wooden pyramid metronome on the left side of the shelf
        mx = sx0 + 0.115
        mz = wall + 0.092
        add_loft(
            body,
            [
                [(mx - 0.052, sy, mz - 0.052), (mx + 0.052, sy, mz - 0.052), (mx + 0.052, sy, mz + 0.052), (mx - 0.052, sy, mz + 0.052)],
                [(mx - 0.044, sy + 0.045, mz - 0.044), (mx + 0.044, sy + 0.045, mz - 0.044), (mx + 0.044, sy + 0.045, mz + 0.044), (mx - 0.044, sy + 0.045, mz + 0.044)],
                [(mx - 0.016, sy + 0.185, mz - 0.016), (mx + 0.016, sy + 0.185, mz - 0.016), (mx + 0.016, sy + 0.185, mz + 0.016), (mx - 0.016, sy + 0.185, mz + 0.016)],
            ],
            "mahogany",
            smooth=False,
        )
        # Cream scale faceplate & tilted brass pendulum wand
        add_box(body, (mx - 0.016, sy + 0.045, mz + 0.022), (mx + 0.016, sy + 0.165, mz + 0.042), "flyer-paper")
        add_curved_tube(
            body,
            [(mx, sy + 0.050, mz + 0.044), (mx + 0.022, sy + 0.160, mz + 0.044)],
            [0.004, 0.004],
            "brass",
            sides=6,
        )

        # Cute boutique teal guitar overdrive stompbox pedal beside the metronome
        px = sx1 - 0.110
        pz = wall + 0.095
        add_box(
            body,
            (px - 0.052, sy, pz - 0.062),
            (px + 0.052, sy + 0.042, pz + 0.062),
            "teal-guitar",
            bevel=0.006,
            segs=1,
            rot_xyz=(0.0, -12.0, 0.0),
            pivot=(px, sy, pz),
        )
        add_box(
            body,
            (px - 0.040, sy + 0.040, pz + 0.005),
            (px + 0.040, sy + 0.050, pz + 0.048),
            "iron",
            rot_xyz=(0.0, -12.0, 0.0),
            pivot=(px, sy, pz),
        )
        for dx_k in (-0.024, 0.0, 0.024):
            add_lathe(
                body,
                (px + dx_k, sy + 0.041, pz - 0.028),
                [(0.010, 0.0), (0.009, 0.015), (0.0, 0.016)],
                "knob",
                sides=8,
                axis="y",
            )

    def _guitar_hardcase(self) -> None:
        """Sculpted vintage contoured hardshell guitar case leaning neatly against the angled
        right return wall beside the back door."""
        body, lens = self.body, self.lens
        cx = lens.at(1254, 480, self.wall).x - 0.06
        cz = self.wall + 0.78
        piv = (cx, 0.0, cz)
        rot = (-4.5, -78.0, 0.0)

        # Contoured hardshell teardrop-body + neck-box silhouette (standing ~1.06 m tall)
        prof = [
            (0.00, 0.000),
            (0.03, 0.105),
            (0.09, 0.185),
            (0.20, 0.215),
            (0.32, 0.200),
            (0.42, 0.155),
            (0.54, 0.158),
            (0.64, 0.125),
            (0.72, 0.078),
            (0.96, 0.075),
            (1.03, 0.068),
            (1.05, 0.000),
        ]
        right = [(cx + hw, h) for h, hw in prof]
        left = [(cx - hw, h) for h, hw in reversed(prof) if hw > 1e-4]
        contour = _smooth_closed_2d(right + left, iterations=1)

        # Vintage Fender-style warm tweed hardcase shell with dark leather stitched end-caps
        # & perimeter binding so it pops warmly against the dark corner wainscot!
        add_extruded_poly(
            body,
            contour,
            cz - 0.075,
            cz + 0.075,
            "case-tweed",
            bevel_front=0.018,
            bevel_back=0.016,
            smooth_sides=True,
            rot_xyz=rot,
            pivot=piv,
        )
        # Dark leatherette lid-seam trim band around the full case perimeter
        add_extruded_poly(
            body,
            contour,
            cz + 0.012,
            cz + 0.032,
            "case-leather",
            rot_xyz=rot,
            pivot=piv,
        )
        # Stitched brown leather accent cap on the top neck-end + curved bottom scuff boot
        # (curved boot follows the lower bout contour cleanly with zero square shoulders!)
        add_box(
            body,
            (cx - 0.072, 0.93, cz - 0.079),
            (cx + 0.072, 1.04, cz + 0.079),
            "case-leather",
            bevel=0.010,
            segs=1,
            rot_xyz=rot,
            pivot=piv,
        )
        boot_prof = [(0.00, 0.000), (0.03, 0.108), (0.09, 0.188), (0.14, 0.198)]
        boot_pts = [(cx + hw, h) for h, hw in boot_prof] + [(cx - hw, h) for h, hw in reversed(boot_prof) if hw > 1e-4]
        add_extruded_poly(
            body,
            _smooth_closed_2d(boot_pts, iterations=1),
            cz - 0.078,
            cz + 0.078,
            "case-leather",
            bevel_front=0.016,
            bevel_back=0.014,
            smooth_sides=True,
            rot_xyz=rot,
            pivot=piv,
        )
        # Three little brass drawbolt latches + curved leather handle on the facing left side
        for ly in (0.24, 0.56, 0.86):
            hw = 0.205 if ly < 0.4 else (0.152 if ly < 0.7 else 0.078)
            add_box(
                body,
                (cx - hw - 0.014, ly - 0.022, cz + 0.004),
                (cx - hw + 0.008, ly + 0.022, cz + 0.044),
                "brass",
                bevel=0.003,
                segs=1,
                rot_xyz=rot,
                pivot=piv,
            )
        # Curved leather handle on the facing left waist of the hardcase
        h_pts = [
            _xform_point(p, rot, piv)
            for p in (
                (cx - 0.165, 0.37, cz + 0.01),
                (cx - 0.215, 0.40, cz + 0.01),
                (cx - 0.218, 0.48, cz + 0.01),
                (cx - 0.160, 0.51, cz + 0.01),
            )
        ]
        add_curved_tube(body, h_pts, [0.012, 0.014, 0.014, 0.012], "counter-top", sides=6)

    def _left_wall_pegs(self) -> None:
        """Small wooden wall peg-rack left of the green door (`x=24`) holding a coiled guitar
        instrument cable and a hanging warm guitar strap so the far-left frame feels rich."""
        body, lens, wall = self.body, self.lens, self.wall
        cx = lens.at(26, 260, wall).x
        cy = lens.at(26, 250, wall).y

        # Small bevelled wall plaque with two brass pegs
        add_box(
            body,
            (cx - 0.14, cy - 0.045, wall),
            (cx + 0.14, cy + 0.045, wall + 0.026),
            "batten",
            bevel=0.005,
            segs=1,
        )
        # Coiled dark instrument cable hanging from the right peg
        cpx = cx + 0.055
        add_lathe(
            body,
            (cpx, cy, wall + 0.024),
            [(0.014, 0.0), (0.010, 0.036), (0.014, 0.045), (0.0, 0.046)],
            "brass",
            sides=8,
            axis="z",
        )
        for loop_idx, (rx_l, ry_l, dz_l) in enumerate(((0.088, 0.165, 0.036), (0.098, 0.175, 0.046))):
            pts = [
                (
                    cpx + rx_l * math.sin(2 * math.pi * i / 16),
                    cy - ry_l + ry_l * math.cos(2 * math.pi * i / 16),
                    wall + dz_l,
                )
                for i in range(17)
            ]
            add_curved_tube(body, pts, [0.0085] * len(pts), "cord", sides=6, cap_start=False, cap_end=False)

        # Woven poster-red guitar strap draping down from the left peg
        spx = cx - 0.055
        add_lathe(
            body,
            (spx, cy, wall + 0.024),
            [(0.014, 0.0), (0.010, 0.036), (0.014, 0.045), (0.0, 0.046)],
            "brass",
            sides=8,
            axis="z",
        )
        add_box(
            body,
            (spx - 0.026, cy - 0.48, wall + 0.026),
            (spx + 0.026, cy + 0.005, wall + 0.042),
            "red-guitar",
            bevel=0.003,
            segs=1,
        )
        # Gold woven pattern bars & leather strap end tab
        for dy_s in (0.12, 0.24, 0.36):
            add_box(
                body,
                (spx - 0.024, cy - dy_s - 0.016, wall + 0.040),
                (spx + 0.024, cy - dy_s, wall + 0.045),
                "sign-gold",
            )
        add_box(
            body,
            (spx - 0.022, cy - 0.54, wall + 0.026),
            (spx + 0.022, cy - 0.47, wall + 0.044),
            "case-leather",
            bevel=0.003,
            segs=1,
        )

    def _vintage_rug(self) -> None:
        """Warm flat woven vintage runner rug on the shop floorboards (`y=0.002..0.004`, cleanly
        positioned in front of the Rival Dog's boots at y=535 so he stands squarely on timber
        boards while the rug grounds the walkable foreground)."""
        body, lens = self.body, self.lens
        fl = lens.floor(375, 602)
        fr = lens.floor(915, 602)
        bl = lens.floor(375, 550)
        x0, x1 = fl.x, fr.x
        z0, z1 = bl.z, fl.z
        # Outer warm burgundy-mahogany wool field
        body.plate([(x0, 0.0024, z0), (x1, 0.0024, z0), (x1, 0.0024, z1), (x0, 0.0024, z1)], "mahogany", UP)
        # Subtle muted gold woven border frame + inner navy-dusk stripe
        b = 0.085
        bi = 0.130
        body.plate(
            [(x0 + b, 0.0030, z0 + b), (x1 - b, 0.0030, z0 + b), (x1 - b, 0.0030, z1 - b), (x0 + b, 0.0030, z1 - b)],
            "doormat",
            UP,
        )
        body.plate(
            [(x0 + bi, 0.0035, z0 + bi), (x1 - bi, 0.0035, z0 + bi), (x1 - bi, 0.0035, z1 - bi), (x0 + bi, 0.0035, z1 - bi)],
            "mahogany",
            UP,
        )
        # Woven vintage diamond medallions across the runner center (3-diamond Persian rhythm)
        cx = 0.5 * (x0 + x1)
        cz = 0.5 * (z0 + z1)
        for dx_m, rx_m, rz_m in ((-0.95, 0.24, 0.14), (0.0, 0.44, 0.21), (0.95, 0.24, 0.14)):
            mx = cx + dx_m
            body.plate(
                [(mx, 0.0040, cz - rz_m), (mx + rx_m, 0.0040, cz), (mx, 0.0040, cz + rz_m), (mx - rx_m, 0.0040, cz)],
                "doormat-trim",
                UP,
            )
            body.plate(
                [
                    (mx, 0.0044, cz - rz_m * 0.56),
                    (mx + rx_m * 0.56, 0.0044, cz),
                    (mx, 0.0044, cz + rz_m * 0.56),
                    (mx - rx_m * 0.56, 0.0044, cz),
                ],
                "doormat",
                UP,
            )
        # Soft muted woven tassels along left & right ends of the rug (spaced neatly instead of solid slabs)
        tassels = 11
        for fx0, fx1 in ((x0 - 0.055, x0), (x1, x1 + 0.055)):
            for i in range(tassels):
                tz0 = z0 + 0.03 + (z1 - z0 - 0.06) * (i + 0.15) / tassels
                tz1 = z0 + 0.03 + (z1 - z0 - 0.06) * (i + 0.65) / tassels
                body.plate([(fx0, 0.0022, tz0), (fx1, 0.0022, tz0), (fx1, 0.0022, tz1), (fx0, 0.0022, tz1)], "doormat", UP)

    # --- The lamps. ------------------------------------------------------------------------------

    def lamps(self) -> None:
        """Two sculpted vintage enamel bell pendant lamps hanging on braided cords with turned
        brass socket caps, rolled rims, warm diffuser liners, and rounded glowing bulbs."""
        lens, z = self.lens, LAMP_DEPTH
        metres = lens.metres(z)
        for idx, x in enumerate((420, 860), start=1):
            body = self.room.body()
            top_p = lens.at(x, 56, z)
            bot_p = lens.at(x, 82, z)
            ceil_p = lens.at(x, TOP, z)
            cx = top_p.x
            shade_h = top_p.y - bot_p.y
            r_rim = 38.0 * metres

            # Braided pendant cord rising cleanly out of view
            add_curved_tube(
                body,
                [(cx, ceil_p.y, z), (cx, top_p.y + 0.08, z)],
                [0.0075, 0.0075],
                "cord",
                sides=8,
            )
            # Turned brass cord-grip & stepped socket cap
            add_lathe(
                body,
                (cx, top_p.y, z),
                [
                    (0.011, 0.105),
                    (0.017, 0.088),
                    (0.022, 0.068),
                    (0.036, 0.050),
                    (0.044, 0.022),
                    (0.048, 0.0),
                ],
                "brass",
                sides=16,
                axis="y",
                smooth=True,
            )
            # Smoothly curved vintage enamel barn/bell shade with rolled bottom rim
            add_lathe(
                body,
                (cx, bot_p.y, z),
                [
                    (0.046, shade_h + 0.008),
                    (0.068, shade_h * 0.88),
                    (r_rim * 0.44, shade_h * 0.68),
                    (r_rim * 0.72, shade_h * 0.42),
                    (r_rim * 0.94, shade_h * 0.16),
                    (r_rim * 1.03, shade_h * 0.03),
                    (r_rim * 1.01, -0.008),
                    (r_rim * 0.95, -0.012),
                    (r_rim * 0.91, 0.002),
                ],
                "lamp-shade",
                sides=22,
                axis="y",
                smooth=True,
            )
            # Warm sunlit golden inner shade liner peeking beneath the rim
            add_lathe(
                body,
                (cx, bot_p.y, z),
                [
                    (r_rim * 0.91, 0.003),
                    (r_rim * 0.70, shade_h * 0.25),
                    (0.035, shade_h * 0.72),
                    (0.002, shade_h * 0.72),
                ],
                "lamp-liner",
                sides=18,
                axis="y",
                smooth=True,
            )
            # Warm vintage rounded bulb nestled under the diffuser
            add_lathe(
                body,
                (cx, bot_p.y, z),
                [
                    (0.002, -0.056),
                    (0.026, -0.050),
                    (0.046, -0.032),
                    (0.052, -0.008),
                    (0.038, 0.022),
                    (0.024, 0.048),
                ],
                "bulb",
                sides=14,
                axis="y",
                smooth=True,
            )
            body.finish(f"lamp-{idx}")


def _symmetric_guitar_contour(
    profile: Sequence[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Builds a smooth closed CCW 2D contour from `(down, half_width)` stations along the
    centerline (top to bottom) by mirroring left and right sides."""
    right = [(hw, -d) for d, hw in profile]
    left = [(-hw, -d) for d, hw in reversed(profile) if hw > 1e-4]
    # Remove duplicate top/bottom poles
    if profile[0][1] <= 1e-4:
        right[0] = (0.0, -profile[0][0])
    if profile[-1][1] <= 1e-4:
        right[-1] = (0.0, -profile[-1][0])
    return right + left


class Guitar:
    """A sculpted guitar hanging head-up from its padded U-yoke wall hanger at `hook`, in metres
    from it: across (+X), down (-Y), and out from the wall (+Z)."""

    def __init__(self, body: Body, hook, part: str):
        self.body, self.part = body, part
        self.x, self.y, self.z = hook

    def at(self, across: float, down: float, out: float = 0.0) -> tuple[float, float, float]:
        k = GUITAR_SCALE
        return (self.x + k * across, self.y - k * down, self.z + k * out)

    def xy(self, across: float, down: float) -> tuple[float, float]:
        k = GUITAR_SCALE
        return (self.x + k * across, self.y - k * down)

    def _extrude_local(
        self,
        local_pts: Sequence[tuple[float, float]],
        out_back: float,
        out_front: float,
        part: str,
        *,
        bevel_front: float = 0.0,
        bevel_back: float = 0.0,
        smooth_sides: bool = True,
    ) -> None:
        k = GUITAR_SCALE
        contour = [(self.x + k * ax, self.y + k * ay) for ax, ay in local_pts]
        add_extruded_poly(
            self.body,
            contour,
            self.z + k * out_back,
            self.z + k * out_front,
            part,
            bevel_front=k * bevel_front,
            bevel_back=k * bevel_back,
            smooth_sides=smooth_sides,
        )

    def build(self, shape: str) -> None:
        neck = 0.42
        self.wall_hanger()
        if shape == "flying-v":
            self.head_v()
            self.neck(neck, fret_count=9, bound=False)
            self.flying_v(neck)
        elif shape == "single-cut":
            self.head_classic(trim_part="cream-binding")
            self.neck(neck, fret_count=9, bound=True)
            self.single_cut(neck)
        elif shape == "cutaway-acoustic":
            self.head_classic(trim_part="sign-gold")
            self.neck(neck, fret_count=8, bound=True)
            self.cutaway_acoustic(neck)
        elif shape == "archtop":
            self.head_classic(trim_part="sign-gold")
            self.neck(neck, fret_count=9, bound=True)
            self.archtop(neck)
        else:
            self.head_classic(trim_part="cream-binding")
            self.neck(neck, fret_count=8, bound=True)
            self.dreadnought(neck)

    def wall_hanger(self) -> None:
        """Wall-mounted chamfered dark escutcheon plate bolted onto the batten (`down=0`) with
        a graceful downward stem and curved padded U-yoke cradling the neck under the headstock."""
        k = GUITAR_SCALE
        # Escutcheon backing plate mounted cleanly onto the wooden guitar batten
        add_box(
            self.body,
            self.at(-0.030, 0.035, -0.006),
            self.at(0.030, -0.035, 0.010),
            "iron",
            bevel=0.005 * k,
            segs=1,
        )
        # Brass mounting rivet at top of hanger bracket
        add_lathe(
            self.body,
            self.at(0.0, -0.018, 0.009),
            [(0.007 * k, 0.0), (0.007 * k, 0.004 * k), (0.0, 0.005 * k)],
            "brass",
            sides=8,
            axis="z",
        )
        # Curved iron hanger arm dropping behind the headstock to the nut (down=0.165)
        add_curved_tube(
            self.body,
            [
                self.at(0.0, 0.0, 0.006),
                self.at(0.0, 0.08, 0.009),
                self.at(0.0, 0.165, 0.012),
                self.at(0.0, 0.165, 0.044),
            ],
            [0.0065 * k, 0.0065 * k, 0.0065 * k, 0.0065 * k],
            "iron",
            sides=8,
        )
        # Twin padded U-yoke prongs cradling both sides of the neck under the headstock
        for side in (-1, 1):
            add_curved_tube(
                self.body,
                [
                    self.at(0.0, 0.165, 0.042),
                    self.at(side * 0.028, 0.165, 0.048),
                    self.at(side * 0.035, 0.160, 0.068),
                    self.at(side * 0.031, 0.148, 0.080),
                ],
                [0.0065 * k, 0.007 * k, 0.0072 * k, 0.0058 * k],
                "hook",
                sides=8,
            )

    def head_classic(self, trim_part: str = "cream-binding") -> None:
        """Sculpted softly-waisted classic headstock with 6 turned brass tuning posts & buttons."""
        k = GUITAR_SCALE
        # Smooth classic acoustic/Les-Paul headstock silhouette (down 0.0..0.175)
        contour = _symmetric_guitar_contour(
            [
                (0.000, 0.038),
                (0.006, 0.050),
                (0.040, 0.046),
                (0.095, 0.041),
                (0.145, 0.036),
                (0.172, 0.025),
            ]
        )
        self._extrude_local(contour, 0.014, 0.036, "headstock", bevel_front=0.004, bevel_back=0.003)
        # Subtle headstock crown inlay bar
        add_box(
            self.body,
            self.at(-0.022, 0.034, 0.035),
            self.at(0.022, 0.020, 0.039),
            trim_part,
            bevel=0.0015 * k,
            segs=1,
        )
        # Six tuning pegs (3 up each side): shaft + oval tuner button + front brass post bushing
        for i in range(3):
            down = 0.038 + 0.046 * i
            inner = 0.044 - 0.008 * i / 2.0
            for side in (-1, 1):
                # Front tuning post on headstock face
                add_lathe(
                    self.body,
                    self.at(side * (inner - 0.016), down, 0.035),
                    [(0.0065 * k, 0.0), (0.0065 * k, 0.006 * k), (0.004 * k, 0.014 * k), (0.0, 0.015 * k)],
                    "brass",
                    sides=6,
                    axis="z",
                    smooth=True,
                )
                # Side shaft
                add_curved_tube(
                    self.body,
                    [
                        self.at(side * (inner - 0.005), down, 0.024),
                        self.at(side * (inner + 0.020), down, 0.024),
                    ],
                    [0.0045 * k, 0.004 * k],
                    "brass",
                    sides=5,
                )
                # Sculpted oval tuner button
                add_ellipsoid(
                    self.body,
                    self.at(side * (inner + 0.026), down, 0.024),
                    (0.010 * k, 0.012 * k, 0.006 * k),
                    "brass",
                    u_segs=6,
                    v_segs=4,
                )

    def head_v(self) -> None:
        """Iconic sharp chevron-arrow Flying-V headstock with truss-rod plate and 6 angled tuners."""
        k = GUITAR_SCALE
        contour = _symmetric_guitar_contour(
            [
                (0.000, 0.002),
                (0.032, 0.032),
                (0.088, 0.056),
                (0.140, 0.048),
                (0.172, 0.026),
            ]
        )
        self._extrude_local(contour, 0.014, 0.036, "headstock", bevel_front=0.004, bevel_back=0.003)
        # Cream bell truss-rod cover
        truss = _symmetric_guitar_contour(
            [(0.088, 0.004), (0.115, 0.014), (0.158, 0.016), (0.166, 0.010)]
        )
        self._extrude_local(truss, 0.035, 0.040, "cream-binding", bevel_front=0.001)
        # Six angled tuners along the V slopes
        for i, (down, hw) in enumerate(((0.048, 0.036), (0.090, 0.054), (0.132, 0.049))):
            for side in (-1, 1):
                add_curved_tube(
                    self.body,
                    [
                        self.at(side * (hw - 0.004), down, 0.024),
                        self.at(side * (hw + 0.020), down - 0.006, 0.024),
                    ],
                    [0.0042 * k, 0.004 * k],
                    "brass",
                    sides=6,
                )
                add_ellipsoid(
                    self.body,
                    self.at(side * (hw + 0.026), down - 0.008, 0.024),
                    (0.010 * k, 0.011 * k, 0.006 * k),
                    "brass",
                    u_segs=8,
                    v_segs=4,
                )

    def neck(self, length: float, *, fret_count: int = 8, bound: bool = True) -> None:
        """Rounded tapered guitar neck back, bound dark fretboard, ivory nut, metallic frets,
        and pearl dot inlays."""
        k = GUITAR_SCALE
        # Smooth rounded mahogany neck shaft behind the fretboard
        rings = []
        for t in (0.0, 0.35, 0.70, 1.0):
            down = 0.168 + t * (length - 0.150)
            hw = 0.024 + t * 0.007
            rings.append(
                [
                    self.at(-hw, down, 0.036),
                    self.at(hw, down, 0.036),
                    self.at(hw * 0.85, down, 0.022),
                    self.at(hw * 0.45, down, 0.013),
                    self.at(0.0, down, 0.011),
                    self.at(-hw * 0.45, down, 0.013),
                    self.at(-hw * 0.85, down, 0.022),
                ]
            )
        add_loft(self.body, rings, "mahogany", cap_start=True, cap_end=True, smooth=True)

        # Tapered dark rosewood fretboard
        fb_end = length + 0.035
        fb_contour = [
            (-0.024, -0.170),
            (0.024, -0.170),
            (0.032, -fb_end),
            (-0.032, -fb_end),
        ]
        self._extrude_local(fb_contour, 0.034, 0.047, "fretboard", bevel_front=0.002)

        # Crisp ivory nut at top of fretboard
        add_box(
            self.body,
            self.at(-0.025, 0.175, 0.045),
            self.at(0.025, 0.167, 0.052),
            "cream-binding",
            bevel=0.001 * k,
            segs=1,
        )

        # Subtle cream side binding strips on bound fretboards
        if bound:
            for side in (-1, 1):
                add_curved_tube(
                    self.body,
                    [self.at(side * 0.0245, 0.172, 0.044), self.at(side * 0.0325, fb_end, 0.044)],
                    [0.0022 * k, 0.0022 * k],
                    "cream-binding",
                    sides=4,
                    smooth=False,
                )

        # Metallic frets and subtle pearl position inlay dots
        for i in range(1, fret_count + 1):
            frac = i / (fret_count + 1)
            down = 0.175 + (fb_end - 0.185) * (1.0 - (1.0 - frac * 0.72) ** 1.35) / 0.82
            hw = 0.023 + 0.0075 * ((down - 0.17) / (fb_end - 0.17))
            add_box(
                self.body,
                self.at(-hw, down + 0.0022, 0.046),
                self.at(hw, down - 0.0022, 0.050),
                "chrome",
            )
            if i in (2, 4, 6):
                add_ellipsoid(
                    self.body,
                    self.at(0.0, down - 0.013, 0.048),
                    (0.0045 * k, 0.0045 * k, 0.0022 * k),
                    "cream-binding",
                    u_segs=6,
                    v_segs=3,
                )

    def _strings_band(self, bridge_down: float, z_bridge: float, count: int = 4) -> None:
        """Draws crisp taut metallic guitar strings running from the nut to the bridge."""
        k = GUITAR_SCALE
        for i in range(count):
            u = -1.0 + 2.0 * i / max(1, count - 1)
            x_nut = u * 0.017
            x_br = u * 0.027
            add_curved_tube(
                self.body,
                [self.at(x_nut, 0.171, 0.051), self.at(x_br, bridge_down, z_bridge)],
                [0.0018 * k, 0.0018 * k],
                "strings-wire",
                sides=4,
                smooth=False,
            )

    def _rosette_and_hole(self, hole_down: float, z_face: float, r_hole: float = 0.054) -> None:
        """Recessed dark soundhole encircled by a concentric gold & cream rosette ring."""
        for rad, z_lo, z_hi, mat in (
            (r_hole + 0.017, z_face - 0.001, z_face + 0.0025, "cream-binding"),
            (r_hole + 0.011, z_face, z_face + 0.0038, "sign-gold"),
            (r_hole + 0.004, z_face + 0.001, z_face + 0.0048, "cream-binding"),
            (r_hole, z_face + 0.002, z_face + 0.0062, "sound-hole"),
        ):
            pts = [
                (rad * math.cos(2 * math.pi * i / 16), -hole_down + rad * math.sin(2 * math.pi * i / 16))
                for i in range(16)
            ]
            self._extrude_local(pts, z_lo, z_hi, mat, smooth_sides=True)

    def _acoustic_bridge(self, bridge_down: float, z_face: float) -> None:
        """Sculpted rosewood acoustic belly bridge with ivory saddle and subtle bridge pins."""
        k = GUITAR_SCALE
        pts = [
            (-0.078, -(bridge_down - 0.012)),
            (0.078, -(bridge_down - 0.012)),
            (0.072, -(bridge_down + 0.014)),
            (0.036, -(bridge_down + 0.022)),
            (-0.036, -(bridge_down + 0.022)),
            (-0.072, -(bridge_down + 0.014)),
        ]
        self._extrude_local(pts, z_face - 0.002, z_face + 0.014, "headstock", bevel_front=0.003)
        # Ivory saddle bar
        add_box(
            self.body,
            self.at(-0.044, bridge_down + 0.001, z_face + 0.012),
            self.at(0.044, bridge_down - 0.006, z_face + 0.020),
            "cream-binding",
            bevel=0.0015 * k,
            segs=1,
        )
        # Four cream bridge pins
        for px in (-0.027, -0.009, 0.009, 0.027):
            add_ellipsoid(
                self.body,
                self.at(px, bridge_down + 0.009, z_face + 0.015),
                (0.0042 * k, 0.0042 * k, 0.0035 * k),
                "cream-binding",
                u_segs=6,
                v_segs=3,
            )

    def _humbucker(self, down: float, z_face: float, ring_part: str = "cream-binding") -> None:
        """Humbucker electric pickup: bevelled mounting ring, twin dark bobbins, pole strips."""
        k = GUITAR_SCALE
        add_box(
            self.body,
            self.at(-0.052, down + 0.024, z_face - 0.002),
            self.at(0.052, down - 0.024, z_face + 0.008),
            ring_part,
            bevel=0.0025 * k,
            segs=1,
        )
        for dy in (-0.009, 0.009):
            add_box(
                self.body,
                self.at(-0.042, down + dy + 0.007, z_face + 0.006),
                self.at(0.042, down + dy - 0.007, z_face + 0.015),
                "pickup",
                bevel=0.002 * k,
                segs=1,
            )
            add_box(
                self.body,
                self.at(-0.034, down + dy + 0.0022, z_face + 0.014),
                self.at(0.034, down + dy - 0.0022, z_face + 0.0175),
                "chrome",
            )

    def dreadnought(self, neck: float) -> None:
        """Smooth continuous hourglass dreadnought acoustic with cream binding, rosette soundhole,
        tortoiseshell pickguard, rosewood belly bridge, and strings."""
        z_top = 0.068
        # Smooth continuous hourglass silhouette (down from neck-0.01 to neck+0.49)
        profile = [
            (neck - 0.005, 0.036),
            (neck + 0.012, 0.095),
            (neck + 0.045, 0.136),
            (neck + 0.090, 0.152),
            (neck + 0.135, 0.144),
            (neck + 0.175, 0.118),  # pinched waist
            (neck + 0.210, 0.120),
            (neck + 0.255, 0.164),
            (neck + 0.310, 0.198),
            (neck + 0.370, 0.204),
            (neck + 0.425, 0.184),
            (neck + 0.466, 0.132),
            (neck + 0.488, 0.068),
            (neck + 0.496, 0.000),
        ]
        contour = _smooth_closed_2d(_symmetric_guitar_contour(profile), iterations=1)
        # Mahogany back & deep acoustic rim
        self._extrude_local(contour, -0.002, z_top - 0.011, "mahogany", bevel_back=0.007, smooth_sides=True)
        # Cream body binding band around the top rim (cleanly below soundboard cap)
        self._extrude_local(contour, z_top - 0.012, z_top - 0.003, "cream-binding", smooth_sides=True)
        # Slightly inset warm soundboard top with soft bevel sitting proudly above binding
        top_contour = _inset_2d(contour, 0.0055)
        self._extrude_local(top_contour, z_top - 0.004, z_top + 0.002, self.part, bevel_front=0.003, smooth_sides=True)

        # Teardrop tortoiseshell pickguard on the lower-right of the soundhole
        pg_pts = [
            (0.048, -(neck + 0.118)),
            (0.088, -(neck + 0.145)),
            (0.112, -(neck + 0.198)),
            (0.120, -(neck + 0.262)),
            (0.096, -(neck + 0.305)),
            (0.056, -(neck + 0.282)),
            (0.062, -(neck + 0.228)),
            (0.055, -(neck + 0.172)),
        ]
        self._extrude_local(pg_pts, z_top + 0.001, z_top + 0.0065, "tortoise", bevel_front=0.001)

        self._rosette_and_hole(neck + 0.170, z_top + 0.002, r_hole=0.052)
        self._acoustic_bridge(neck + 0.345, z_top + 0.002)
        self._strings_band(neck + 0.345, z_top + 0.022)

    def cutaway_acoustic(self, neck: float) -> None:
        """Warm natural spruce Venetian-cutaway concert acoustic with mahogany sides, cream
        binding, double rosette, tortoiseshell pickguard, and sculpted bridge."""
        z_top = 0.066
        # Asymmetric smooth contour with graceful Venetian treble cutaway on the right (+X)
        contour = [
            # Right side (with cutaway scoop near neck)
            (0.032, -(neck - 0.002)),
            (0.048, -(neck + 0.068)),
            (0.072, -(neck + 0.088)),
            (0.106, -(neck + 0.072)),
            (0.138, -(neck + 0.092)),
            (0.146, -(neck + 0.132)),
            (0.114, -(neck + 0.180)),  # waist right
            (0.148, -(neck + 0.242)),
            (0.192, -(neck + 0.308)),
            (0.198, -(neck + 0.368)),
            (0.176, -(neck + 0.422)),
            (0.124, -(neck + 0.462)),
            (0.058, -(neck + 0.484)),
            (0.000, -(neck + 0.490)),
            # Left side (full rounded upper bout)
            (-0.058, -(neck + 0.484)),
            (-0.124, -(neck + 0.462)),
            (-0.176, -(neck + 0.422)),
            (-0.198, -(neck + 0.368)),
            (-0.192, -(neck + 0.308)),
            (-0.148, -(neck + 0.242)),
            (-0.112, -(neck + 0.180)),  # waist left
            (-0.140, -(neck + 0.132)),
            (-0.148, -(neck + 0.086)),
            (-0.128, -(neck + 0.042)),
            (-0.086, -(neck + 0.012)),
            (-0.034, -(neck - 0.004)),
        ]
        contour = _smooth_closed_2d(contour, iterations=1)
        self._extrude_local(contour, -0.002, z_top - 0.011, "mahogany", bevel_back=0.007, smooth_sides=True)
        self._extrude_local(contour, z_top - 0.012, z_top - 0.003, "cream-binding", smooth_sides=True)
        top_contour = _inset_2d(contour, 0.0055)
        self._extrude_local(top_contour, z_top - 0.004, z_top + 0.002, self.part, bevel_front=0.003, smooth_sides=True)

        # Sleek dark teardrop pickguard
        pg_pts = [
            (0.046, -(neck + 0.145)),
            (0.084, -(neck + 0.168)),
            (0.106, -(neck + 0.220)),
            (0.110, -(neck + 0.278)),
            (0.086, -(neck + 0.308)),
            (0.054, -(neck + 0.278)),
            (0.060, -(neck + 0.220)),
        ]
        self._extrude_local(pg_pts, z_top + 0.001, z_top + 0.0065, "tortoise", bevel_front=0.001)

        self._rosette_and_hole(neck + 0.172, z_top + 0.002, r_hole=0.050)
        self._acoustic_bridge(neck + 0.342, z_top + 0.002)
        self._strings_band(neck + 0.342, z_top + 0.022)

    def flying_v(self, neck: float) -> None:
        """Iconic bevelled Poster-Red Flying V with sculpted cream chevron pickguard, dual
        humbuckers, Tune-o-matic bridge, brass V-tailpiece, gold knobs, and taut strings."""
        k = GUITAR_SCALE
        z_top = 0.052
        # Continuous concave chevron-V body outline with clean rounded nose & bevelled wingtips
        contour = _symmetric_guitar_contour(
            [
                (neck - 0.036, 0.000),
                (neck - 0.030, 0.044),
                (neck - 0.008, 0.072),
                (neck + 0.180, 0.168),
                (neck + 0.415, 0.268),
                (neck + 0.448, 0.256),
                (neck + 0.464, 0.172),
                (neck + 0.448, 0.148),
                (neck + 0.230, 0.038),
                (neck + 0.200, 0.000),
            ]
        )
        self._extrude_local(
            contour,
            0.0,
            z_top,
            self.part,
            bevel_front=0.010,
            bevel_back=0.007,
            smooth_sides=True,
        )

        # Classic cream angular V-pickguard across the central body & upper wing sweep
        pg = [
            (-0.044, -(neck + 0.008)),
            (0.044, -(neck + 0.008)),
            (0.082, -(neck + 0.068)),
            (0.145, -(neck + 0.205)),
            (0.185, -(neck + 0.345)),
            (0.130, -(neck + 0.345)),
            (0.048, -(neck + 0.190)),
            (-0.048, -(neck + 0.190)),
            (-0.078, -(neck + 0.125)),
            (-0.074, -(neck + 0.058)),
        ]
        self._extrude_local(pg, z_top - 0.001, z_top + 0.0045, "cream-binding", bevel_front=0.001)

        # Dual humbuckers (black rings on cream pickguard)
        self._humbucker(neck + 0.062, z_top + 0.004, ring_part="iron")
        self._humbucker(neck + 0.142, z_top + 0.004, ring_part="iron")

        # Chrome Tune-o-matic bridge + brass V-string-through tailpiece plate
        add_box(
            self.body,
            self.at(-0.046, neck + 0.214, z_top),
            self.at(0.046, neck + 0.200, z_top + 0.014),
            "chrome",
            bevel=0.002 * k,
            segs=1,
        )
        v_tail = _symmetric_guitar_contour(
            [(neck + 0.228, 0.000), (neck + 0.258, 0.032), (neck + 0.278, 0.022), (neck + 0.256, 0.000)]
        )
        self._extrude_local(v_tail, z_top, z_top + 0.008, "brass", bevel_front=0.0015)

        # Three turned gold control knobs cleanly along the right V-wing pickguard
        for ax, dn in ((0.095, 0.205), (0.122, 0.258), (0.148, 0.312)):
            add_lathe(
                self.body,
                self.at(ax, neck + dn, z_top + 0.004),
                [(0.014 * k, 0.0), (0.012 * k, 0.012 * k), (0.010 * k, 0.014 * k), (0.0, 0.014 * k)],
                "knob",
                sides=10,
                axis="z",
                smooth=True,
            )

        self._strings_band(neck + 0.208, z_top + 0.016)

    def single_cut(self, neck: float) -> None:
        """Teal Les-Paul single-cutaway electric with smooth continuous horn silhouette, carved
        domed top, cream binding & curved pickguard, dual humbuckers, chrome bridge & stopbar,
        and 4 gold knobs PROPERLY seated inside the lower-right bout."""
        k = GUITAR_SCALE
        z_top = 0.056
        # Authentic continuous Les-Paul single-cutaway silhouette
        contour = [
            # Treble side (right, +X) with crisp single cutaway horn
            (0.034, -(neck + 0.002)),
            (0.056, -(neck + 0.055)),
            (0.088, -(neck + 0.068)),
            (0.118, -(neck + 0.042)),  # cutaway horn tip
            (0.144, -(neck + 0.068)),
            (0.146, -(neck + 0.118)),
            (0.112, -(neck + 0.172)),  # treble waist
            (0.156, -(neck + 0.232)),
            (0.194, -(neck + 0.296)),
            (0.194, -(neck + 0.358)),
            (0.166, -(neck + 0.412)),
            (0.112, -(neck + 0.448)),
            (0.050, -(neck + 0.464)),
            (0.000, -(neck + 0.468)),
            # Bass side (left, -X) full rounded upper bout
            (-0.050, -(neck + 0.464)),
            (-0.112, -(neck + 0.448)),
            (-0.166, -(neck + 0.412)),
            (-0.194, -(neck + 0.358)),
            (-0.194, -(neck + 0.296)),
            (-0.156, -(neck + 0.232)),
            (-0.112, -(neck + 0.172)),  # bass waist
            (-0.146, -(neck + 0.118)),
            (-0.152, -(neck + 0.064)),
            (-0.132, -(neck + 0.018)),
            (-0.092, -(neck - 0.008)),
            (-0.042, -(neck - 0.004)),
        ]
        contour = _smooth_closed_2d(contour, iterations=1)
        # Dark mahogany body back + cream binding + smoothly carved teal top
        self._extrude_local(contour, 0.0, z_top - 0.013, "mahogany", bevel_back=0.006, smooth_sides=True)
        self._extrude_local(contour, z_top - 0.014, z_top - 0.005, "cream-binding", smooth_sides=True)
        self._extrude_local(
            _inset_2d(contour, 0.0055),
            z_top - 0.007,
            z_top + 0.002,
            self.part,
            bevel_front=0.007,
            smooth_sides=True,
        )
        # Gentle central carved-top crown rise cleanly inside the perimeter
        self._extrude_local(
            _inset_2d(contour, 0.026),
            z_top,
            z_top + 0.007,
            self.part,
            bevel_front=0.005,
            smooth_sides=True,
        )

        # Curved cream floating Les-Paul pickguard on treble side (cleanly spaced off pickups)
        pg = [
            (0.060, -(neck + 0.072)),
            (0.114, -(neck + 0.092)),
            (0.120, -(neck + 0.140)),
            (0.094, -(neck + 0.212)),
            (0.060, -(neck + 0.212)),
        ]
        self._extrude_local(pg, z_top + 0.006, z_top + 0.011, "cream-binding", bevel_front=0.001)

        # Dual chrome-ringed humbuckers
        self._humbucker(neck + 0.082, z_top + 0.007, ring_part="cream-binding")
        self._humbucker(neck + 0.190, z_top + 0.007, ring_part="cream-binding")

        # Tune-o-matic bridge + stopbar tailpiece
        add_box(
            self.body,
            self.at(-0.046, neck + 0.258, z_top + 0.006),
            self.at(0.046, neck + 0.244, z_top + 0.019),
            "chrome",
            bevel=0.002 * k,
            segs=1,
        )
        add_curved_tube(
            self.body,
            [self.at(-0.048, neck + 0.305, z_top + 0.013), self.at(0.048, neck + 0.305, z_top + 0.013)],
            [0.0075 * k, 0.0075 * k],
            "chrome",
            sides=8,
        )

        # Rhythm/treble toggle switch on the upper-left bass bout
        add_lathe(
            self.body,
            self.at(-0.088, neck + 0.064, z_top + 0.004),
            [(0.016 * k, 0.0), (0.016 * k, 0.003 * k), (0.005 * k, 0.005 * k), (0.005 * k, 0.016 * k), (0.0, 0.017 * k)],
            "cream-binding",
            sides=10,
            axis="z",
        )

        # Four turned gold speed knobs cleanly seated WELL INSIDE the carved lower-right face
        for ax, dn in ((0.068, 0.288), (0.112, 0.308), (0.056, 0.345), (0.100, 0.365)):
            add_lathe(
                self.body,
                self.at(ax, neck + dn, z_top + 0.006),
                [(0.014 * k, 0.0), (0.012 * k, 0.014 * k), (0.010 * k, 0.016 * k), (0.0, 0.016 * k)],
                "knob",
                sides=10,
                axis="z",
                smooth=True,
            )

        self._strings_band(neck + 0.252, z_top + 0.020)

    def archtop(self, neck: float) -> None:
        """Vintage hollow-body jazz archtop guitar with silky-smooth carved body, cream binding,
        symmetric twin F-holes, floating rosewood bridge, brass trapeze tailpiece, and single
        gold-trimmed neck pickup."""
        k = GUITAR_SCALE
        z_top = 0.070
        profile = [
            (neck - 0.006, 0.036),
            (neck + 0.014, 0.100),
            (neck + 0.050, 0.142),
            (neck + 0.095, 0.156),
            (neck + 0.142, 0.144),
            (neck + 0.184, 0.116),
            (neck + 0.222, 0.122),
            (neck + 0.268, 0.168),
            (neck + 0.324, 0.204),
            (neck + 0.382, 0.208),
            (neck + 0.434, 0.186),
            (neck + 0.474, 0.132),
            (neck + 0.494, 0.066),
            (neck + 0.500, 0.000),
        ]
        contour = _smooth_closed_2d(_symmetric_guitar_contour(profile), iterations=1)
        self._extrude_local(contour, -0.002, z_top - 0.012, "mahogany", bevel_back=0.008, smooth_sides=True)
        self._extrude_local(contour, z_top - 0.013, z_top - 0.004, "cream-binding", smooth_sides=True)
        self._extrude_local(
            _inset_2d(contour, 0.0055),
            z_top - 0.005,
            z_top + 0.002,
            self.part,
            bevel_front=0.004,
            smooth_sides=True,
        )
        # Carved archtop belly swell
        self._extrude_local(
            _inset_2d(contour, 0.036),
            z_top,
            z_top + 0.008,
            self.part,
            bevel_front=0.005,
            smooth_sides=True,
        )

        # Symmetric twin vintage F-holes left & right of center (kept completely clear of pickguard!)
        for side in (-1, 1):
            f_pts = [
                (side * 0.096, -(neck + 0.232)),
                (side * 0.112, -(neck + 0.236)),
                (side * 0.126, -(neck + 0.285)),
                (side * 0.140, -(neck + 0.348)),
                (side * 0.122, -(neck + 0.354)),
                (side * 0.108, -(neck + 0.295)),
            ]
            self._extrude_local(f_pts, z_top + 0.002, z_top + 0.009, "sound-hole")
            for ex, ed in ((0.102, 0.232), (0.131, 0.350)):
                add_ellipsoid(
                    self.body,
                    self.at(side * ex, neck + ed, z_top + 0.007),
                    (0.011 * k, 0.011 * k, 0.004 * k),
                    "sound-hole",
                    u_segs=8,
                    v_segs=3,
                )

        # Single warm gold-framed jazz neck pickup
        self._humbucker(neck + 0.082, z_top + 0.007, ring_part="brass")

        # Floating jazz rosewood bridge
        add_box(
            self.body,
            self.at(-0.058, neck + 0.285, z_top + 0.006),
            self.at(0.058, neck + 0.266, z_top + 0.022),
            "headstock",
            bevel=0.002 * k,
            segs=1,
        )
        add_box(
            self.body,
            self.at(-0.042, neck + 0.278, z_top + 0.020),
            self.at(0.042, neck + 0.272, z_top + 0.026),
            "cream-binding",
        )

        # Brass jazz trapeze tailpiece sweeping up from bottom edge
        for side in (-1, 1):
            add_curved_tube(
                self.body,
                [
                    self.at(side * 0.022, neck + 0.495, z_top - 0.012),
                    self.at(side * 0.032, neck + 0.460, z_top + 0.014),
                    self.at(side * 0.044, neck + 0.360, z_top + 0.016),
                ],
                [0.0045 * k, 0.0045 * k, 0.0045 * k],
                "brass",
                sides=6,
            )
        add_box(
            self.body,
            self.at(-0.048, neck + 0.372, z_top + 0.010),
            self.at(0.048, neck + 0.352, z_top + 0.020),
            "brass",
            bevel=0.002 * k,
            segs=1,
        )

        # Compact floating tortoiseshell jazz pickguard on upper treble side (cleanly clear of F-hole!)
        pg = [
            (0.056, -(neck + 0.090)),
            (0.114, -(neck + 0.118)),
            (0.118, -(neck + 0.180)),
            (0.082, -(neck + 0.208)),
            (0.058, -(neck + 0.180)),
        ]
        self._extrude_local(pg, z_top + 0.008, z_top + 0.013, "tortoise", bevel_front=0.001)

        self._strings_band(neck + 0.275, z_top + 0.026)


main()
