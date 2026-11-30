"""The opening room: the street outside The Three Crows, the big leaning Victorian corner pub
up the road from the coach station. docs/design/STYLE.md, board 3 (docs/design/canvas/Pub.dc.html),
is the reference, and its SVG, docs/design/rooms/opening.svg, the layout: the green shopfront
with its lit arched windows, the door, the fascia, the chalkboard, the High Street and coach station
signs on the pavement, the steps down to The Holding Pen, the lamp post, and the side street running back
past the pub's corner to the city.

    blender -b --factory-startup --python art/blender/opening.py -- \\
        --out frontend/public/models/scenes/opening.glb \\
        [--previews docs/screenshots/blender/opening]

Built from scratch every run, in glTF axes, metres. Front-on things are placed in the reference
art's scene pixels through `cam_main` (lib/scene.py), the side street's in metres along it.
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
from lib.scene import FRONT, UP, Room, Wall

# STYLE.md's palette, frontend/src/presentation/theme.ts, and docs/design/rooms/opening.svg tones.
COLOURS = {
    "pavement": "#5E5A62",
    "pavement-seam": "#55515A",
    "kerb": "#4A464E",
    "road": "#2F2D35",
    "road-marking": "#8A8478",
    "facade": "#8A7558",
    "facade-warm": "#96805F",
    "facade-shade": "#7A6750",
    "brick-marks": "#74644C",
    "cornice": "#A89F8E",
    "roof-slate": "#3A3C46",
    "shopfront": "#23382F",
    "shopfront-trim": "#2A4236",
    "shopfront-deep": "#1E3029",
    "fascia": "#1A2822",
    "pilaster": "#1A2822",
    "door": "#1A2822",
    "door-surround": "#142019",
    "door-step": "#4A464E",
    "brass": "#C9A86A",
    "sign-gold": "#E3C58A",
    "window-glow": "#E8B566",
    "lamp-amber": "#C99A54",
    "window-frame": "#C9C0AE",
    "sill": "#A89F8E",
    "dark-pane": "#2E3A52",
    "glass-sheen": "#4A4A5E",
    "patrons": "#8A5A34",
    "shelf": "#6E4628",
    "bulbs": "#FFE3A0",
    "wire": "#1A1820",
    "iron": "#16161A",
    "ink": "#2A1C1A",
    "board": "#1E1E1E",
    "easel": "#4A3A30",
    "chalk": "#E8E4DC",
    "small-print": "#CFC9BE",
    "stairwell": "#141218",
    "lamp-post": "#1E1E24",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "flyer-paper": "#D9CDB4",
    "spray-teal": "#5FA39A",
    "leaf": "#3E5E44",
    "brick": "#6E4038",
    "brick-shade": "#5A332D",
    "terrace-mid": "#5A5068",
    "dark-window": "#3A2A2A",
    "side-wall": "#3E3A44",
    "side-wall-shade": "#34303A",
    "shutter": "#5E5A62",
    "shutter-slats": "#4A464E",
    "awning": "#2A2830",
    "dusk": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
}

#: The pub's height to its cornice, and the right end of its front, past the edge of the view.
PUB_TOP = 7.5
PUB_RIGHT = 5.0
#: The side street runs back past the corner, turned to the left (its vanishing point in the art).
SIDE = (-0.29, -0.957)
#: Across the side street, out from the pub's side wall: its pavement, road and far pavement.
SIDE_PAVEMENT, SIDE_ROAD, SIDE_WIDTH = 1.0, 2.9, 3.6
KERB = 0.12
LEAN = math.tan(math.radians(2.5))


# ---------------------------------------------------------------------------
# Sculpted BMesh builders writing directly into lib.build.Body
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
    smooth: bool = False,
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = [f for f in faces if f.is_valid]
    idx = _slot(body, part)
    for f in faces:
        f.material_index = idx
        f.smooth = smooth
    if recalc and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def _create_cube_mat(
    body: Body,
    mat: Matrix,
    part: str,
    *,
    bevel: float = 0.0,
    max_dim: float = 1.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    ret = bmesh.ops.create_cube(body.bm, size=1.0, matrix=mat)
    vset = set(ret["verts"])
    faces = [f for f in body.bm.faces if all(v in vset for v in f.verts)]
    _paint(body, faces, part, smooth=smooth, recalc=False)
    if bevel > 0.0:
        edges = [e for e in body.bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        b_ret = bmesh.ops.bevel(
            body.bm,
            geom=edges,
            offset=min(bevel, max_dim * 0.45),
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = list({f for v in b_ret["verts"] for f in v.link_faces if f.is_valid})
    return _paint(body, faces, part, smooth=smooth, recalc=True)


def add_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned box in glTF coordinates, optionally beveled on all edges."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    sx, sy, sz = max(1e-5, x1 - x0), max(1e-5, y1 - y0), max(1e-5, z1 - z0)
    mat = Matrix.Translation(blender((cx, cy, cz))) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    return _create_cube_mat(
        body, mat, part, bevel=bevel, max_dim=min(sx, sy, sz), segments=segments, smooth=smooth
    )


def add_wall_box(
    body: Body,
    wall: Wall,
    s_range: tuple[float, float],
    y_range: tuple[float, float],
    out_range: tuple[float, float],
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Oriented box in a Wall's (along, up, out) coordinates, with optional edge bevels."""
    s0, s1 = min(s_range), max(s_range)
    y0, y1 = min(y_range), max(y_range)
    o0, o1 = min(out_range), max(out_range)
    sc, yc, oc = (s0 + s1) / 2, (y0 + y1) / 2, (o0 + o1) / 2
    ds, dy, do = max(1e-5, s1 - s0), max(1e-5, y1 - y0), max(1e-5, o1 - o0)
    origin_b = blender(wall.point(sc, yc, oc))
    ex = blender(tuple(wall.along))
    ey = blender(tuple(wall.out))
    ez = blender(UP)
    rot = Matrix((ex, ey, ez)).transposed().to_4x4()
    if rot.determinant() < 0:
        rot = Matrix((ex, -ey, ez)).transposed().to_4x4()
    mat = Matrix.Translation(origin_b) @ rot @ Matrix.Diagonal((ds, do, dy, 1.0))
    return _create_cube_mat(
        body, mat, part, bevel=bevel, max_dim=min(ds, dy, do), segments=segments, smooth=smooth
    )


def add_rotated_box(
    body: Body,
    low: Point,
    high: Point,
    degrees_z: float,
    origin: Point,
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Box in local glTF coords rotated `degrees_z` around glTF +Z and placed at `origin`."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    sx, sy, sz = max(1e-5, x1 - x0), max(1e-5, y1 - y0), max(1e-5, z1 - z0)
    rot = Matrix.Rotation(math.radians(-degrees_z), 4, "Y")
    mat = (
        Matrix.Translation(blender(origin))
        @ rot
        @ Matrix.Translation(blender((cx, cy, cz)))
        @ Matrix.Diagonal((sx, sz, sy, 1.0))
    )
    return _create_cube_mat(
        body, mat, part, bevel=bevel, max_dim=min(sx, sy, sz), segments=segments, smooth=smooth
    )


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
    """Lofts a watertight tube through equal-length rings in glTF coordinates."""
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
        c = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(c))
        r0 = v_rings[0]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((pv, r0[j], r0[i])))
            except ValueError:
                pass
    if cap_end:
        c = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(c))
        rn = v_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((rn[i], rn[j], pv)))
            except ValueError:
                pass
    return _paint(body, faces, part, smooth=smooth, recalc=True)


def add_tube(
    body: Body,
    path: Sequence[Point],
    radii: float | Sequence[float],
    part: str,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Smooth parallel-transport tube along a 3D glTF polyline."""
    pts = [Vector(p) for p in path]
    if isinstance(radii, (int, float)):
        r_list = [float(radii)] * len(pts)
    else:
        r_list = [float(r) for r in radii]
    tangents: list[Vector] = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized()
            if t.length < 1e-6:
                t = pts[i + 1] - pts[i]
        tangents.append(t.normalized())
    t0 = tangents[0]
    ref = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    n_vec = t0.cross(ref).normalized()
    b_vec = t0.cross(n_vec).normalized()
    rings: list[list[Point]] = []
    for i, (pt, tan, r) in enumerate(zip(pts, tangents, r_list, strict=True)):
        if i > 0:
            prev_t = tangents[i - 1]
            axis = prev_t.cross(tan)
            if axis.length > 1e-6:
                angle = prev_t.angle(tan)
                q = Matrix.Rotation(angle, 3, axis.normalized())
                n_vec = (q @ n_vec).normalized()
            n_vec = (n_vec - tan * n_vec.dot(tan)).normalized()
            b_vec = tan.cross(n_vec).normalized()
        ring = [
            tuple(pt + r * (math.cos(a) * n_vec + math.sin(a) * b_vec))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ]
        rings.append(ring)
    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_lathe(
    body: Body,
    origin: Point,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 10,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves a (radius, y_offset) profile around the glTF +Y axis at `origin`."""
    ox, oy, oz = origin
    rings: list[list[Point]] = []
    pole_start = None
    pole_end = None
    pts = list(profile)
    if pts and pts[0][0] <= 1e-5:
        pole_start = (ox, oy + pts[0][1], oz)
        pts = pts[1:]
    if pts and pts[-1][0] <= 1e-5:
        pole_end = (ox, oy + pts[-1][1], oz)
        pts = pts[:-1]
    for r, dy in pts:
        rings.append(
            [
                (ox + r * math.cos(a), oy + dy, oz + r * math.sin(a))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        cap_start=True,
        cap_end=True,
        smooth=smooth,
        pole_start=pole_start,
        pole_end=pole_end,
    )


def add_ellipsoid(
    body: Body,
    centre: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    sides: int = 10,
    rings_n: int = 6,
    turn_z: float = 0.0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Smooth sculpted 3D ellipsoid (optional Z rotation in degrees)."""
    cx, cy, cz = centre
    rx, ry, rz = radii
    t = math.radians(turn_z)
    ct, st = math.cos(t), math.sin(t)

    def xform(lx: float, ly: float, lz: float) -> Point:
        return (cx + lx * ct - ly * st, cy + lx * st + ly * ct, cz + lz)

    rings: list[list[Point]] = []
    for j in range(1, rings_n):
        phi = -math.pi / 2 + math.pi * j / rings_n
        cphi, sphi = math.cos(phi), math.sin(phi)
        rings.append(
            [
                xform(rx * cphi * math.cos(a), ry * sphi, rz * cphi * math.sin(a))
                for a in (2 * math.pi * i / sides for i in range(sides))
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        cap_start=True,
        cap_end=True,
        smooth=smooth,
        pole_start=xform(0, -ry, 0),
        pole_end=xform(0, ry, 0),
    )


def add_wall_ellipsoid(
    body: Body,
    wall: Wall,
    cs: float,
    cy: float,
    cout: float,
    rs: float,
    ry: float,
    rout: float,
    part: str,
    *,
    sides: int = 8,
    rings_n: int = 5,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Ellipsoid oriented cleanly in a Wall's (along, up, out) frame (stays flat inside recesses)."""
    rings: list[list[Point]] = []
    for j in range(1, rings_n):
        phi = -math.pi / 2 + math.pi * j / rings_n
        cphi, sphi = math.cos(phi), math.sin(phi)
        rings.append(
            [
                wall.point(cs + rs * cphi * math.cos(a), cy + ry * sphi, cout + rout * cphi * math.sin(a))
                for a in (2 * math.pi * i / sides for i in range(sides))
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        cap_start=True,
        cap_end=True,
        smooth=smooth,
        pole_start=wall.point(cs, cy - ry, cout),
        pole_end=wall.point(cs, cy + ry, cout),
    )


def add_quad_solid(
    body: Body,
    front_quad: Sequence[Point],
    back_quad: Sequence[Point],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Closed hexahedron connecting a 4-point front quad to a 4-point back quad."""
    bm = body.bm
    vf = [bm.verts.new(blender(p)) for p in front_quad]
    vb = [bm.verts.new(blender(p)) for p in back_quad]
    faces: list[bmesh.types.BMFace] = []
    for loop in (
        (vf[0], vf[1], vf[2], vf[3]),
        (vb[3], vb[2], vb[1], vb[0]),
        (vf[0], vb[0], vb[1], vf[1]),
        (vf[1], vb[1], vb[2], vf[2]),
        (vf[2], vb[2], vb[3], vf[3]),
        (vf[3], vb[3], vb[0], vf[0]),
    ):
        try:
            faces.append(bm.faces.new(loop))
        except ValueError:
            pass
    return _paint(body, faces, part, smooth=smooth, recalc=True)


def add_arch_spandrel_front(
    body: Body,
    x0: float,
    x1: float,
    y_spring: float,
    y_crown: float,
    y_top: float,
    z_back: float,
    z_front: float,
    part: str,
    *,
    steps: int = 16,
) -> list[tuple[float, float]]:
    """Solid wall spandrel above an arched opening on the front (+Z) wall using clean quads."""
    cx = (x0 + x1) / 2
    rx = (x1 - x0) / 2
    ry = y_crown - y_spring
    curve = [
        (cx - rx * math.cos(math.pi * i / steps), y_spring + ry * math.sin(math.pi * i / steps))
        for i in range(steps + 1)
    ]
    bm = body.bm
    front_arch = [bm.verts.new(blender((x, y, z_front))) for x, y in curve]
    back_arch = [bm.verts.new(blender((x, y, z_back))) for x, y in curve]
    front_top = [bm.verts.new(blender((x, y_top, z_front))) for x, _ in curve]
    back_top = [bm.verts.new(blender((x, y_top, z_back))) for x, _ in curve]
    faces: list[bmesh.types.BMFace] = []
    soffit_faces: list[bmesh.types.BMFace] = []
    for i in range(steps):
        faces.append(bm.faces.new((front_arch[i], front_arch[i + 1], front_top[i + 1], front_top[i])))
        faces.append(bm.faces.new((back_arch[i + 1], back_arch[i], back_top[i], back_top[i + 1])))
        faces.append(bm.faces.new((front_top[i], front_top[i + 1], back_top[i + 1], back_top[i])))
        soffit_faces.append(
            bm.faces.new((front_arch[i + 1], front_arch[i], back_arch[i], back_arch[i + 1]))
        )
    faces.append(bm.faces.new((front_arch[0], front_top[0], back_top[0], back_arch[0])))
    faces.append(bm.faces.new((front_arch[-1], back_arch[-1], back_top[-1], front_top[-1])))
    _paint(body, faces + soffit_faces, part, smooth=False, recalc=True)
    for sf in soffit_faces:
        sf.smooth = True
    return curve


def add_arch_spandrel_wall(
    body: Body,
    wall: Wall,
    s0: float,
    s1: float,
    y_spring: float,
    y_crown: float,
    y_top: float,
    out_back: float,
    out_front: float,
    part: str,
    *,
    steps: int = 10,
) -> list[tuple[float, float]]:
    """Solid wall spandrel above an arched opening on an arbitrary `Wall`."""
    cs = (s0 + s1) / 2
    rs = (s1 - s0) / 2
    ry = y_crown - y_spring
    curve = [
        (cs - rs * math.cos(math.pi * i / steps), y_spring + ry * math.sin(math.pi * i / steps))
        for i in range(steps + 1)
    ]
    bm = body.bm
    fa = [bm.verts.new(blender(wall.point(s, y, out_front))) for s, y in curve]
    ba = [bm.verts.new(blender(wall.point(s, y, out_back))) for s, y in curve]
    ft = [bm.verts.new(blender(wall.point(s, y_top, out_front))) for s, _ in curve]
    bt = [bm.verts.new(blender(wall.point(s, y_top, out_back))) for s, _ in curve]
    faces: list[bmesh.types.BMFace] = []
    soffit: list[bmesh.types.BMFace] = []
    for i in range(steps):
        faces.append(bm.faces.new((fa[i], fa[i + 1], ft[i + 1], ft[i])))
        faces.append(bm.faces.new((ba[i + 1], ba[i], bt[i], bt[i + 1])))
        faces.append(bm.faces.new((ft[i], ft[i + 1], bt[i + 1], bt[i])))
        soffit.append(bm.faces.new((fa[i + 1], fa[i], ba[i], ba[i + 1])))
    faces.append(bm.faces.new((fa[0], ft[0], bt[0], ba[0])))
    faces.append(bm.faces.new((fa[-1], ba[-1], bt[-1], ft[-1])))
    _paint(body, faces + soffit, part, smooth=False, recalc=True)
    for sf in soffit:
        sf.smooth = True
    return curve


def add_archivolt_front(
    body: Body,
    curve: Sequence[tuple[float, float]],
    z_base: float,
    width: float,
    depth: float,
    part: str,
    *,
    smooth: bool = True,
) -> None:
    """Sweeps a beveled molded archivolt frame around a front-wall 2D arch curve."""
    cx = (curve[0][0] + curve[-1][0]) / 2
    cy = curve[0][1]
    rings: list[list[Point]] = []
    for x, y in curve:
        rad = Vector((x - cx, y - cy))
        if rad.length < 1e-6:
            rad = Vector((0, 1))
        rad.normalize()
        pts_2d = (
            (-0.006, -0.004),
            (-0.006, depth * 0.65),
            (width * 0.25, depth),
            (width * 0.80, depth),
            (width, depth * 0.55),
            (width, -0.004),
        )
        rings.append([(x + rad.x * dr, y + rad.y * dr, z_base + dz) for dr, dz in pts_2d])
    add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth)


def add_archivolt_wall(
    body: Body,
    wall: Wall,
    curve: Sequence[tuple[float, float]],
    out_base: float,
    width: float,
    depth: float,
    part: str,
    *,
    smooth: bool = True,
) -> None:
    """Sweeps a beveled molded archivolt frame around a `Wall`-space arch curve."""
    cs = (curve[0][0] + curve[-1][0]) / 2
    cy = curve[0][1]
    rings: list[list[Point]] = []
    for s, y in curve:
        rad = Vector((s - cs, y - cy))
        if rad.length < 1e-6:
            rad = Vector((0, 1))
        rad.normalize()
        pts_2d = (
            (-0.005, -0.004),
            (-0.005, depth * 0.65),
            (width * 0.28, depth),
            (width * 0.80, depth),
            (width, depth * 0.55),
            (width, -0.004),
        )
        rings.append([wall.point(s + rad.x * dr, y + rad.y * dr, out_base + dz) for dr, dz in pts_2d])
    add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth)


def add_cornice_front(
    body: Body,
    x0: float,
    x1: float,
    profile_yz: Sequence[tuple[float, float]],
    part: str,
) -> None:
    """Extrudes a 2D (y, z) architectural molding profile along X from x0 to x1."""
    rings = [
        [(x0, y, z) for y, z in profile_yz],
        [(x1, y, z) for y, z in profile_yz],
    ]
    add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=False)


def add_cornice_wall(
    body: Body,
    wall: Wall,
    s0: float,
    s1: float,
    profile_yo: Sequence[tuple[float, float]],
    part: str,
) -> None:
    """Extrudes a 2D (y, out) architectural molding profile along a `Wall` from s0 to s1."""
    rings = [
        [wall.point(s0, y, o) for y, o in profile_yo],
        [wall.point(s1, y, o) for y, o in profile_yo],
    ]
    add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("opening", COLOURS)
    street = Street(room)
    street.ground()
    street.pub_front()
    street.door()
    street.corner()
    street.side_street()
    street.city()
    street.board()
    street.signpost("signpost", "street", 414, "HIGH ST", "sign-gold", -1)
    street.signpost("signpost-station", "station", 1138, "COACHES", "sign-gold", 1)
    street.holding_pen()
    street.lamp_post()
    street.finish_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class Street:
    """The room's set pieces, partitioned into tight spatially localized meshes so frustum
    culling and raycasting stay fast while every architectural zone has rich sculpted detail."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(518)
        #: The pub's corner: its front's left end, the chamfer and the side wall's front end.
        self.corner_a = (self.lens.at(480, 518, self.wall).x, self.wall)
        chamfer = 0.5 / math.sqrt(2)
        self.corner_b = (self.corner_a[0] - chamfer, self.wall - chamfer)
        self.chamfer = Wall((self.corner_a[0], 0, self.corner_a[1]), (-1, -1))
        self.side = Wall((self.corner_b[0], 0, self.corner_b[1]), SIDE)
        #: The fascia's bottom and top, round the pub.
        self.fascia = (self.y(182), self.y(132))
        # Spatially localized pub meshes (all sheared seamlessly by `lean()` at finish)
        self.pub_ground = room.body()
        self.pub_patrons = room.body()
        self.pub_lights = room.body()
        self.pub_upper = room.body()
        self.pub_upper2 = room.body()
        self.pub_roof = room.body()
        self.pub_corner = room.body()
        self.pub_side = room.body()
        # Spatially localized surroundings meshes (no lean)
        self.doorstep = room.body()
        self.terrace_body = room.body()
        self.across_body = room.body()
        self.alley_festoons = room.body()
        self.pen_body = room.body()
        self.lamp_body = room.body()

    # --- Helpers in the reference art's pixels. ------------------------------------------------

    def y(self, row: float) -> float:
        """The height at the pub's wall of a pixel row."""
        return self.lens.at(640, row, self.wall).y

    def x(self, col: float) -> float:
        """The X position at the pub's front wall of a pixel column."""
        return self.lens.at(col, 518, self.wall).x

    def lean_pt(self, p: Point) -> Point:
        """Applies the pub's upper-storey lean to a standalone point (like a sign)."""
        base = self.fascia[1]
        return (p[0] + LEAN * max(0.0, p[1] - base), p[1], p[2])

    def _lean_body(self, body: Body) -> None:
        base = self.fascia[1]
        for vert in body.bm.verts:
            vert.co.x += LEAN * max(0.0, vert.co.z - base)

    def finish_all(self) -> None:
        """Applies the pub's upper-storey lean and finishes every localized mesh."""
        for name, body in (
            ("pub-ground", self.pub_ground),
            ("pub-patrons", self.pub_patrons),
            ("pub-lights", self.pub_lights),
            ("pub-upper", self.pub_upper),
            ("pub-upper2", self.pub_upper2),
            ("pub-roof", self.pub_roof),
            ("pub-corner", self.pub_corner),
            ("pub-side", self.pub_side),
        ):
            self._lean_body(body)
            body.finish(name)
        for name, body in (
            ("doorstep", self.doorstep),
            ("terrace", self.terrace_body),
            ("across", self.across_body),
            ("alley-festoons", self.alley_festoons),
            ("holding-pen", self.pen_body),
            ("lamp-post", self.lamp_body),
        ):
            body.finish(name)

    # --- The ground. ---------------------------------------------------------------------------

    def ground(self) -> None:
        room, side = self.room, self.side
        far = 42
        kerb = side.point(0, 0, SIDE_PAVEMENT)
        t = (FRONT - kerb[2]) / side.along.z
        kerb_front = (kerb[0] + t * side.along.x, FRONT)
        room.floor(
            [
                (PUB_RIGHT + 2, FRONT),
                (PUB_RIGHT + 2, self.wall - 0.3),
                self.corner_a,
                self.corner_b,
                xz(side.point(far, 0)),
                xz(side.point(far, 0, SIDE_PAVEMENT)),
                kerb_front,
            ],
            "pavement",
        )
        road = -KERB
        # Split ground details into road tarmac, High Street kerb/paving, and side-street kerb/paving
        street_road = room.body()
        street_road.plate(
            [
                (-30, road, 6),
                (30, road, 6),
                (30, road, FRONT),
                (kerb_front[0], road, FRONT),
                level(side.point(far, 0, SIDE_PAVEMENT), road),
                level(side.point(far, 0, SIDE_ROAD), road),
                level(side.point(-2, 0, SIDE_ROAD), road),
                (-30, road, side.point(-2, 0, SIDE_ROAD)[2]),
            ],
            "road",
            UP,
        )
        # High Street road centre dashes placed in front of the kerb so they sit visibly on the tarmac!
        for x in (450, 690, 930, 1170):
            a = self.lens.on(x, 635, (0, road, 0), UP)
            b = self.lens.on(x + 84, 639, (0, road, 0), UP)
            street_road.plate(
                [
                    (a.x, road + 0.003, b.z),
                    (b.x, road + 0.003, b.z),
                    (b.x, road + 0.003, a.z),
                    (a.x, road + 0.003, a.z),
                ],
                "road-marking",
                UP,
            )
        # Receding side-street dashed road markings
        mid_road = (SIDE_PAVEMENT + SIDE_ROAD) / 2
        for ds in (0.6, 3.8, 7.6, 12.2, 17.5):
            w_d = 0.055
            street_road.plate(
                [
                    side.point(ds, road + 0.003, mid_road - w_d),
                    side.point(ds + 1.15, road + 0.003, mid_road - w_d),
                    side.point(ds + 1.15, road + 0.003, mid_road + w_d),
                    side.point(ds, road + 0.003, mid_road + w_d),
                ],
                "road-marking",
                UP,
            )
        street_road.finish("street")

        # High Street granite kerb blocks + flagstone paving seams
        front_kerb = room.body()
        # Narrow stone gutter channel right along the base of the High Street kerb
        add_box(
            front_kerb,
            (kerb_front[0] - 0.12, road, FRONT),
            (PUB_RIGHT + 2.0, road + 0.005, FRONT + 0.052),
            "pavement-seam",
        )
        kx = kerb_front[0] + 0.10
        block_len = 0.85
        while kx < PUB_RIGHT + 1.8:
            kx1 = min(PUB_RIGHT + 2.0, kx + block_len - 0.012)
            add_box(front_kerb, (kx, road, FRONT - 0.105), (kx1, 0.008, FRONT + 0.002), "kerb", bevel=0.008)
            kx += block_len
        add_box(
            front_kerb,
            (kerb_front[0] - 0.04, road, FRONT - 0.105),
            (kerb_front[0] + 0.10, 0.008, FRONT + 0.002),
            "kerb",
            bevel=0.010,
        )
        # Flush Victorian flagstone paving slab grid on the High Street pavement
        z_mid = (self.wall + FRONT - 0.105) / 2
        z_back_p = self.wall
        z_front_p = FRONT - 0.108
        front_kerb.plate(
            [
                (kerb_front[0] + 0.15, 0.0022, z_mid - 0.009),
                (PUB_RIGHT + 1.5, 0.0022, z_mid - 0.009),
                (PUB_RIGHT + 1.5, 0.0022, z_mid + 0.009),
                (kerb_front[0] + 0.15, 0.0022, z_mid + 0.009),
            ],
            "pavement-seam",
            UP,
        )
        for za, zb, x_shift in ((z_back_p, z_mid, 0.0), (z_mid, z_front_p, 0.44)):
            sx = kerb_front[0] + 0.45 + x_shift
            while sx < PUB_RIGHT + 1.2:
                front_kerb.plate(
                    [
                        (sx - 0.008, 0.0022, za),
                        (sx + 0.008, 0.0022, za),
                        (sx + 0.008, 0.0022, zb),
                        (sx - 0.008, 0.0022, zb),
                    ],
                    "pavement-seam",
                    UP,
                )
                sx += 0.90
        front_kerb.finish("street-front")

        # Side-street kerbs, far alley pavement, paving joints, and cast-iron alley gutter drain grate
        alley_kerb = room.body()
        ks = t + 0.08
        while ks < 14.0:
            step = 1.15
            add_wall_box(
                alley_kerb,
                side,
                (ks, min(14.0, ks + step - 0.014)),
                (road, 0.008),
                (SIDE_PAVEMENT - 0.105, SIDE_PAVEMENT + 0.002),
                "kerb",
                bevel=0.006 if ks < 8.0 else 0.0,
            )
            ks += step
        add_wall_box(alley_kerb, side, (14.0, far), (road, 0.006), (SIDE_PAVEMENT - 0.10, SIDE_PAVEMENT), "kerb")
        add_wall_box(alley_kerb, side, (-2.0, far), (road, 0.0), (SIDE_ROAD + 0.10, SIDE_WIDTH), "kerb")
        add_wall_box(alley_kerb, side, (-2.0, far), (road, 0.006), (SIDE_ROAD, SIDE_ROAD + 0.105), "kerb")
        for ps in range(0, 18, 1):
            alley_kerb.plate(
                [
                    side.point(ps - 0.008, 0.0022, 0.0),
                    side.point(ps + 0.008, 0.0022, 0.0),
                    side.point(ps + 0.008, 0.0022, SIDE_PAVEMENT - 0.108),
                    side.point(ps - 0.008, 0.0022, SIDE_PAVEMENT - 0.108),
                ],
                "pavement-seam",
                UP,
            )
        # Cast-iron gutter drain grate sitting cleanly in perspective along the side-street gutter!
        gs0, gs1 = 1.55, 2.05
        go0, go1 = SIDE_PAVEMENT + 0.015, SIDE_PAVEMENT + 0.25
        add_wall_box(alley_kerb, side, (gs0, gs1), (road, road + 0.009), (go0, go1), "lamp-post")
        add_wall_box(alley_kerb, side, (gs0 + 0.03, gs1 - 0.03), (road + 0.007, road + 0.010), (go0 + 0.025, go1 - 0.025), "stairwell")
        for k in range(5):
            bs = gs0 + 0.07 + k * ((gs1 - gs0 - 0.14) / 4)
            add_wall_box(alley_kerb, side, (bs - 0.012, bs + 0.012), (road + 0.008, road + 0.014), (go0 + 0.02, go1 - 0.02), "iron")
        alley_kerb.finish("street-alley")

    # --- The pub's front on the High Street. -------------------------------------------------

    def pub_front(self) -> None:
        lens, wall, left = self.lens, self.wall, self.corner_a[0]
        pub_g = self.pub_ground
        pub_u = self.pub_upper
        pub_u2 = self.pub_upper2
        pub_r = self.pub_roof
        fascia_low, fascia_high = self.fascia
        sill_y = self.y(470)
        recess_z = wall - 0.18
        back_z = wall - 0.45

        # 1. Ground floor: real deep recessed arched window bays
        windows = ((502, 608, 250), (806, 954, 248), (994, 1144, 250), (1186, 1300, 252))
        win_m = [(self.x(x0), self.x(x1), self.y(top)) for x0, x1, top in windows]
        door_x0, door_x1 = self.x(634), self.x(776)

        add_box(pub_g, (left, 0.0, back_z), (PUB_RIGHT, fascia_low, recess_z - 0.01), "shopfront")
        add_box(pub_g, (left, 0.0, recess_z - 0.01), (door_x0 + 0.02, sill_y, wall), "shopfront")
        add_box(pub_g, (door_x1 - 0.02, 0.0, recess_z - 0.01), (PUB_RIGHT, sill_y, wall), "shopfront")
        pier_spans = [
            (left, win_m[0][0]),
            (win_m[0][1], door_x0 + 0.02),
            (door_x0, door_x1),
            (door_x1 - 0.02, win_m[1][0]),
            (win_m[1][1], win_m[2][0]),
            (win_m[2][1], win_m[3][0]),
            (win_m[3][1], PUB_RIGHT),
        ]
        for px0, px1 in pier_spans:
            if px1 > px0 + 1e-4:
                z_front = wall - 0.04 if (px0 == door_x0 and px1 == door_x1) else wall
                add_box(pub_g, (px0, sill_y, recess_z - 0.01), (px1, fascia_low, z_front), "shopfront")

        # Arched window recesses, curved soffits, beveled archivolts, keystones, sills & mullions
        bars = ((538, 572), (856, 906), (1044, 1094), (1236,))
        for (_px0, _px1, top_px), (wx0, wx1, y_crown), xs in zip(windows, win_m, bars, strict=True):
            rise_m = self.y(top_px) - self.y(top_px + 48)
            y_spring = y_crown - rise_m
            curve = add_arch_spandrel_front(
                pub_g, wx0, wx1, y_spring, y_crown, fascia_low, recess_z, wall, "shopfront", steps=14
            )
            add_box(
                pub_g,
                (wx0 - 0.02, sill_y - 0.01, recess_z - 0.015),
                (wx1 + 0.02, y_crown + 0.02, recess_z + 0.008),
                "window-glow",
            )
            add_archivolt_front(pub_g, curve, wall, 0.036, 0.030, "pilaster", smooth=True)
            for jx in (wx0 - 0.030, wx1):
                add_box(pub_g, (jx, sill_y, wall - 0.004), (jx + 0.030, y_spring + 0.005, wall + 0.026), "pilaster", bevel=0.005)
            cx = (wx0 + wx1) / 2
            add_quad_solid(
                pub_g,
                [
                    (cx - 0.034, y_crown - 0.010, wall + 0.046),
                    (cx + 0.034, y_crown - 0.010, wall + 0.046),
                    (cx + 0.046, y_crown + 0.066, wall + 0.054),
                    (cx - 0.046, y_crown + 0.066, wall + 0.054),
                ],
                [
                    (cx - 0.030, y_crown - 0.010, wall - 0.005),
                    (cx + 0.030, y_crown - 0.010, wall - 0.005),
                    (cx + 0.040, y_crown + 0.066, wall - 0.005),
                    (cx - 0.040, y_crown + 0.066, wall - 0.005),
                ],
                "shopfront-trim",
            )
            add_box(pub_g, (wx0 - 0.04, sill_y - 0.038, recess_z), (wx1 + 0.04, sill_y + 0.006, wall + 0.052), "fascia", bevel=0.008)
            # Warm hanging pub pendant shade inside top of arch (placed into pub_patrons!)
            pendant_y = y_crown - 0.16
            add_tube(
                self.pub_patrons,
                [(cx, y_crown + 0.01, recess_z + 0.075), (cx, pendant_y + 0.04, recess_z + 0.075)],
                0.005,
                "iron",
                sides=5,
                smooth=False,
            )
            add_lathe(
                self.pub_patrons,
                (cx, pendant_y, recess_z + 0.075),
                [(0.0, 0.055), (0.035, 0.050), (0.095, 0.005), (0.088, 0.0), (0.0, 0.0)],
                "shopfront-trim",
                sides=8,
                smooth=True,
            )
            add_lathe(
                self.pub_patrons,
                (cx, pendant_y - 0.005, recess_z + 0.075),
                [(0.0, 0.012), (0.032, 0.0), (0.024, -0.025), (0.0, -0.032)],
                "bulbs",
                sides=6,
                smooth=True,
            )
            bar_z = wall - 0.042
            transom_y = self.y(334)
            t_pts = [
                (wx0 + (wx1 - wx0) * k / 6, transom_y + 0.022 * math.sin(math.pi * k / 6), bar_z)
                for k in range(7)
            ]
            add_tube(pub_g, t_pts, 0.010, "pilaster", sides=5, smooth=False)
            for bx in xs:
                mx = self.x(bx)
                u = max(-1.0, min(1.0, (mx - cx) / ((wx1 - wx0) / 2)))
                arch_top_y = y_spring + rise_m * math.sqrt(max(0.0, 1.0 - u * u))
                add_box(pub_g, (mx - 0.010, sill_y, bar_z - 0.010), (mx + 0.010, arch_top_y + 0.01, bar_z + 0.010), "pilaster")

        # 2. Stallriser wainscoting below ground windows
        add_box(pub_g, (left, 0.0, wall), (door_x0, 0.075, wall + 0.040), "door-step", bevel=0.006)
        add_box(pub_g, (door_x1, 0.0, wall), (PUB_RIGHT, 0.075, wall + 0.040), "door-step", bevel=0.006)
        add_box(pub_g, (left, 0.075, wall), (door_x0, sill_y, wall + 0.026), "fascia")
        add_box(pub_g, (door_x1, 0.075, wall), (PUB_RIGHT, sill_y, wall + 0.026), "fascia")
        for wx0, wx1, _ in win_m:
            margin = 0.055
            if wx1 - wx0 > 0.25:
                add_box(pub_g, (wx0 + margin, 0.105, wall + 0.022), (wx1 - margin, sill_y - 0.055, wall + 0.040), "shopfront-trim", bevel=0.005)
                add_box(pub_g, (wx0 + margin + 0.032, 0.132, wall + 0.036), (wx1 - margin - 0.032, sill_y - 0.082, wall + 0.048), "fascia")

        # 3. Sculpted Victorian Pilasters (capitals stop cleanly UNDER fascia_low)
        pilasters_px = ((480, 500), (612, 638), (776, 802), (958, 988), (1148, 1180))
        for idx, (x0_px, x1_px) in enumerate(pilasters_px):
            px0, px1 = self.x(x0_px), self.x(x1_px)
            w = px1 - px0
            pcx = (px0 + px1) / 2
            add_box(pub_g, (px0 - 0.014, 0.0, wall), (px1 + 0.014, 0.19, wall + 0.092), "door-step", bevel=0.009)
            add_box(pub_g, (px0 - 0.008, 0.19, wall), (px1 + 0.008, 0.36, wall + 0.078), "fascia", bevel=0.006)
            add_box(pub_g, (px0, 0.36, wall), (px1, fascia_low - 0.16, wall + 0.070), "pilaster", bevel=0.006)
            add_box(pub_g, (px0 + w * 0.24, 0.44, wall + 0.066), (px1 - w * 0.24, fascia_low - 0.24, wall + 0.080), "shopfront-trim")
            add_box(pub_g, (pcx - 0.006, 0.50, wall + 0.078), (pcx + 0.006, fascia_low - 0.30, wall + 0.085), "sign-gold")
            add_box(pub_g, (px0 - 0.012, fascia_low - 0.16, wall), (px1 + 0.012, fascia_low - 0.09, wall + 0.090), "shopfront-trim", bevel=0.006)
            add_box(pub_g, (px0 - 0.022, fascia_low - 0.09, wall), (px1 + 0.022, fascia_low - 0.01, wall + 0.112), "fascia", bevel=0.007)
            add_box(pub_g, (pcx - 0.016, fascia_low - 0.140, wall + 0.088), (pcx + 0.016, fascia_low - 0.108, wall + 0.100), "brass")
            if idx == 0:
                add_box(pub_g, (px0 - 0.016, fascia_low, wall + 0.08), (px1 + 0.008, fascia_high, wall + 0.155), "shopfront-trim", bevel=0.009)
                add_box(pub_g, (px0 - 0.024, fascia_high - 0.06, wall + 0.125), (px1 + 0.016, fascia_high + 0.02, wall + 0.185), "fascia", bevel=0.009)
                add_box(pub_g, (pcx - 0.016, (fascia_low + fascia_high) / 2 - 0.016, wall + 0.152), (pcx + 0.016, (fascia_low + fascia_high) / 2 + 0.016, wall + 0.165), "brass")

        # 4. Grand Stepped Victorian Fascia Entablature & "THE THREE CROWS" Sign
        add_box(pub_g, (left, fascia_low, wall), (PUB_RIGHT, fascia_high, wall + 0.118), "fascia")
        add_cornice_front(
            pub_g,
            left - 0.03,
            PUB_RIGHT,
            [
                (fascia_low - 0.028, wall),
                (fascia_low - 0.028, wall + 0.11),
                (fascia_low, wall + 0.145),
                (fascia_low + 0.020, wall + 0.145),
                (fascia_low + 0.020, wall + 0.115),
                (fascia_low + 0.020, wall),
            ],
            "shopfront-trim",
        )
        add_cornice_front(
            pub_g,
            left - 0.05,
            PUB_RIGHT + 0.04,
            [
                (fascia_high - 0.018, wall),
                (fascia_high - 0.018, wall + 0.135),
                (fascia_high + 0.018, wall + 0.188),
                (fascia_high + 0.056, wall + 0.212),
                (fascia_high + 0.088, wall + 0.212),
                (fascia_high + 0.102, wall + 0.192),
                (fascia_high + 0.102, wall),
            ],
            "fascia",
        )
        for row in (141, 173):
            ry = self.y(row)
            add_box(pub_g, (self.x(502), ry - 0.007, wall + 0.115), (self.x(1276), ry + 0.007, wall + 0.128), "sign-gold")
        mid_f = (fascia_low + fascia_high) / 2
        for rx_px in (560, 1200):
            rx = self.x(rx_px)
            add_rotated_box(pub_g, (-0.022, -0.022, -0.006), (0.022, 0.022, 0.006), 45, (rx, mid_f, wall + 0.124), "sign-gold")
        self.room.sign(
            "pub-name",
            "THE THREE CROWS",
            "sign-gold",
            22 * self.lens.metres(wall),
            tuple(lens.at(880, 157, wall + 0.125)),
            spacing=2.2,
        )

        # 5. First-Floor Upper Facade (visible in cam_main -> pub_upper)
        add_box(pub_u, (left - 0.04, fascia_high + 0.102, wall - 0.02), (PUB_RIGHT + 0.02, fascia_high + 0.172, wall + 0.132), "cornice", bevel=0.010)
        up_base = fascia_high + 0.172
        win_xs_px = (512, 682, 862, 1042, 1212)
        up_win_y0 = self.y(110)
        up_win_y1 = self.y(-70)
        f1_top = 4.62
        add_box(pub_u, (left, up_base, back_z), (PUB_RIGHT, f1_top, recess_z), "facade")
        if up_win_y0 > up_base:
            add_box(pub_u, (left, up_base, recess_z), (PUB_RIGHT, up_win_y0, wall), "facade")
        up_edges = [left]
        for wx_px in win_xs_px:
            up_edges.append(self.x(wx_px))
            up_edges.append(self.x(wx_px + 96))
        up_edges.append(PUB_RIGHT)
        for i in range(0, len(up_edges), 2):
            if up_edges[i + 1] > up_edges[i] + 1e-4:
                add_box(pub_u, (up_edges[i], up_win_y0, recess_z), (up_edges[i + 1], up_win_y1, wall), "facade")
        add_box(pub_u, (left, up_win_y1, recess_z), (PUB_RIGHT, f1_top, wall), "facade")
        for i, wx_px in enumerate(win_xs_px):
            self.sash_rect(pub_u, self.x(wx_px), self.x(wx_px + 96), up_win_y0, up_win_y1, lit=i % 2 == 1, detailed=True)

        # Corner quoins & brick-patch accents on 1st floor
        qy = up_base + 0.08
        qi = 0
        while qy < f1_top - 0.15:
            qh = 0.26
            qw = 0.20 if qi % 2 == 0 else 0.12
            qpart = "facade-warm" if qi % 2 == 0 else "cornice"
            add_box(pub_u, (left - 0.015, qy, wall - 0.01), (left + qw, qy + qh, wall + 0.030), qpart, bevel=0.005)
            qy += qh + 0.048
            qi += 1
        for bx_px, by_px in ((620, 40), (640, 90), (800, 60), (990, 30), (1170, 80), (520, 118)):
            add_box(pub_u, (self.x(bx_px), self.y(by_px + 7), wall - 0.002), (self.x(bx_px + 22), self.y(by_px), wall + 0.014), "brick-marks")

        # 6. Second-Floor Upper Facade (above cam_main -> pub_upper2, fast AABB reject!)
        f2_y0, f2_y1 = 5.05, 6.22
        add_box(pub_u2, (left - 0.03, f1_top, wall - 0.02), (PUB_RIGHT + 0.02, 4.74, wall + 0.085), "cornice")
        add_box(pub_u2, (left, f1_top, back_z), (PUB_RIGHT, PUB_TOP, recess_z), "facade")
        add_box(pub_u2, (left, f1_top, recess_z), (PUB_RIGHT, f2_y0, wall), "facade")
        for i in range(0, len(up_edges), 2):
            if up_edges[i + 1] > up_edges[i] + 1e-4:
                add_box(pub_u2, (up_edges[i], f2_y0, recess_z), (up_edges[i + 1], f2_y1, wall), "facade")
        add_box(pub_u2, (left, f2_y1, recess_z), (PUB_RIGHT, PUB_TOP, wall), "facade")
        for i, wx_px in enumerate(win_xs_px):
            self.sash_rect(pub_u2, self.x(wx_px), self.x(wx_px + 96), f2_y0, f2_y1, lit=i in (0, 3), detailed=False)
        qy = f1_top + 0.16
        while qy < PUB_TOP - 0.25:
            qh = 0.26
            qw = 0.20 if qi % 2 == 0 else 0.12
            add_box(pub_u2, (left - 0.015, qy, wall - 0.01), (left + qw, qy + qh, wall + 0.030), "facade-warm" if qi % 2 == 0 else "cornice")
            qy += qh + 0.048
            qi += 1

        # 7. Rooftop Cornice, Parapet, Welsh Slate Roof & Brick Chimneys (100% above cam_main -> pub_roof!)
        add_cornice_front(
            pub_r,
            left - 0.08,
            PUB_RIGHT + 0.06,
            [
                (PUB_TOP - 0.08, wall - 0.05),
                (PUB_TOP - 0.08, wall + 0.09),
                (PUB_TOP + 0.04, wall + 0.17),
                (PUB_TOP + 0.16, wall + 0.22),
                (PUB_TOP + 0.26, wall + 0.22),
                (PUB_TOP + 0.28, wall - 0.55),
                (PUB_TOP - 0.08, wall - 0.55),
            ],
            "cornice",
        )
        add_box(pub_r, (left - 0.03, PUB_TOP + 0.26, wall - 0.45), (PUB_RIGHT, PUB_TOP + 0.72, wall + 0.02), "facade-shade")
        add_box(pub_r, (left - 0.06, PUB_TOP + 0.72, wall - 0.50), (PUB_RIGHT + 0.04, PUB_TOP + 0.84, wall + 0.07), "cornice")
        roof_z_front = wall - 0.45
        roof_z_ridge = wall - 3.6
        roof_z_back = wall - 6.8
        ridge_y = PUB_TOP + 2.35
        r_ring0 = [
            (left + 0.15, PUB_TOP + 0.30, roof_z_front),
            (left + 0.15, ridge_y, roof_z_ridge),
            (left + 0.15, PUB_TOP + 0.30, roof_z_back),
            (left + 0.15, PUB_TOP - 0.10, roof_z_back),
            (left + 0.15, PUB_TOP - 0.10, roof_z_front),
        ]
        r_ring1 = [(PUB_RIGHT, y, z) for _, y, z in r_ring0]
        add_loft(pub_r, [r_ring0, r_ring1], "roof-slate", smooth=False)
        add_box(pub_r, (left + 0.12, ridge_y - 0.04, roof_z_ridge - 0.10), (PUB_RIGHT + 0.02, ridge_y + 0.12, roof_z_ridge + 0.10), "cornice")
        # Finished right-hand gable end wall with belt course return & chimney breast (for overview!)
        add_box(pub_r, (PUB_RIGHT - 0.45, 0.0, roof_z_back), (PUB_RIGHT, PUB_TOP + 0.30, wall - 0.40), "facade-shade")
        add_box(pub_r, (PUB_RIGHT - 0.04, 4.62, roof_z_back), (PUB_RIGHT + 0.08, 4.74, wall - 0.30), "cornice")
        add_box(pub_r, (PUB_RIGHT - 0.04, 0.0, roof_z_ridge - 0.65), (PUB_RIGHT + 0.22, PUB_TOP + 0.50, roof_z_ridge + 0.65), "brick-marks")
        # Brick chimney stacks with stone corbel caps & terracotta chimney pots
        for cx in (-0.4, 3.2):
            cz = roof_z_ridge - 0.25
            add_box(pub_r, (cx - 0.55, PUB_TOP + 0.6, cz - 0.34), (cx + 0.55, ridge_y + 1.05, cz + 0.34), "brick")
            add_box(pub_r, (cx - 0.63, ridge_y + 1.02, cz - 0.42), (cx + 0.63, ridge_y + 1.18, cz + 0.42), "cornice")
            for dx in (-0.30, 0.0, 0.30):
                add_lathe(
                    pub_r,
                    (cx + dx, ridge_y + 1.18, cz),
                    [(0.0, 0.0), (0.105, 0.0), (0.082, 0.36), (0.100, 0.40), (0.084, 0.46), (0.0, 0.46)],
                    "brick-shade",
                    sides=6,
                    smooth=True,
                )

        self.patrons()
        self.string_lights()

    def sash_rect(
        self, target: Body, x0: float, x1: float, y0: float, y1: float, lit: bool, *, detailed: bool = True
    ) -> None:
        """A deeply recessed Victorian upstairs sash window with molded lintel, keystone,
        double-hung sashes, glazing bars, stone sill with corbel brackets, and pleated curtains."""
        wall = self.wall
        recess_z = wall - 0.16
        w, h = x1 - x0, y1 - y0
        cx = (x0 + x1) / 2
        frame_w = 0.048

        pane = "window-glow" if lit else "dark-pane"
        add_box(target, (x0, y0, recess_z - 0.02), (x1, y1, recess_z + 0.008), pane)

        if lit:
            for side_dir in (-1, 1):
                edge_x = x0 + 0.02 if side_dir < 0 else x1 - 0.02
                rows = 3 if detailed else 2
                rings: list[list[Point]] = []
                for row in range(rows):
                    t = row / max(1, rows - 1)
                    cy = y1 - 0.03 - t * (h - 0.06)
                    width_c = 0.125 - 0.020 * math.sin(math.pi * t)
                    ring = [
                        (
                            edge_x - side_dir * (k / 4 * width_c),
                            cy,
                            recess_z + 0.014 + 0.014 * (0.5 + 0.5 * math.cos(k * math.pi)),
                        )
                        for k in range(5)
                    ] + [
                        (edge_x - side_dir * (k / 4 * width_c), cy, recess_z + 0.005)
                        for k in range(4, -1, -1)
                    ]
                    rings.append(ring)
                add_loft(target, rings, "lamp-amber", smooth=True)
        else:
            add_quad_solid(
                target,
                [
                    (x0 + w * 0.14, y0 + h * 0.12, recess_z + 0.011),
                    (x0 + w * 0.30, y0 + h * 0.12, recess_z + 0.011),
                    (x0 + w * 0.68, y1 - h * 0.12, recess_z + 0.011),
                    (x0 + w * 0.52, y1 - h * 0.12, recess_z + 0.011),
                ],
                [
                    (x0 + w * 0.14, y0 + h * 0.12, recess_z + 0.006),
                    (x0 + w * 0.30, y0 + h * 0.12, recess_z + 0.006),
                    (x0 + w * 0.68, y1 - h * 0.12, recess_z + 0.006),
                    (x0 + w * 0.52, y1 - h * 0.12, recess_z + 0.006),
                ],
                "glass-sheen",
            )

        for fx0, fx1, fy0, fy1 in (
            (x0, x0 + frame_w, y0, y1),
            (x1 - frame_w, x1, y0, y1),
            (x0, x1, y1 - frame_w, y1),
            (x0, x1, y0, y0 + frame_w),
        ):
            add_box(target, (fx0, fy0, recess_z + 0.01), (fx1, fy1, wall + 0.025), "window-frame")

        mid_y = y0 + h * 0.45
        add_box(target, (x0 + frame_w - 0.004, mid_y - 0.018, recess_z + 0.032), (x1 - frame_w + 0.004, mid_y + 0.020, recess_z + 0.068), "window-frame")
        add_box(target, (cx - 0.010, y0 + frame_w, recess_z + 0.024), (cx + 0.010, y1 - frame_w, recess_z + 0.048), "window-frame")

        # Molded projecting stone sill + corbel brackets
        add_box(target, (x0 - 0.065, y0 - 0.072, recess_z), (x1 + 0.065, y0 + 0.008, wall + 0.105), "sill", bevel=0.009 if detailed else 0.0)
        for bx in (x0 + 0.02, x1 - 0.095):
            add_box(target, (bx, y0 - 0.145, wall - 0.01), (bx + 0.075, y0 - 0.068, wall + 0.072), "cornice")

        # Carved stone header lintel + keystone
        add_box(target, (x0 - 0.045, y1 - 0.005, wall - 0.01), (x1 + 0.045, y1 + 0.115, wall + 0.065), "cornice")
        add_quad_solid(
            target,
            [
                (cx - 0.045, y1 - 0.015, wall + 0.088),
                (cx + 0.045, y1 - 0.015, wall + 0.088),
                (cx + 0.060, y1 + 0.140, wall + 0.095),
                (cx - 0.060, y1 + 0.140, wall + 0.095),
            ],
            [
                (cx - 0.040, y1 - 0.015, wall - 0.005),
                (cx + 0.040, y1 - 0.015, wall - 0.005),
                (cx + 0.052, y1 + 0.140, wall - 0.005),
                (cx - 0.052, y1 + 0.140, wall - 0.005),
            ],
            "sill",
        )

    def patrons(self) -> None:
        """Sculpted 3D pub patrons inside the recessed warm-lit ground windows."""
        pub = self.pub_patrons
        z = self.wall - 0.115
        m = self.lens.metres(self.wall)

        def pt(px: float, py: float, dz: float = 0.0) -> Point:
            return (self.x(px), self.y(py), z + dz)

        def pint_glass(px: float, base_py: float, scale: float = 1.0) -> None:
            bx, by, bz = pt(px, base_py, 0.012)
            h = 0.115 * scale
            r0, r1 = 0.024 * scale, 0.034 * scale
            add_lathe(pub, (bx, by, bz), [(0.0, 0.0), (r0, 0.0), (r1, h * 0.80), (r1 * 0.96, h), (0.0, h)], "lamp-amber", sides=7, smooth=True)
            add_lathe(pub, (bx, by + h * 0.82, bz), [(0.0, 0.0), (r1 * 1.02, 0.0), (r1 * 0.95, h * 0.24), (0.0, h * 0.26)], "bulbs", sides=7, smooth=True)

        def patron_torso(
            px: float, base_py: float, profile_rx_dy: Sequence[tuple[float, float]], rz_max: float = 0.046
        ) -> None:
            """Smooth Z-flattened patron torso sitting strictly inside the recessed window bay."""
            cx, base_y = self.x(px), self.y(base_py)
            rings: list[list[Point]] = []
            pole_s = (cx, base_y + profile_rx_dy[0][1], z) if profile_rx_dy[0][0] <= 1e-5 else None
            pole_e = (cx, base_y + profile_rx_dy[-1][1], z) if profile_rx_dy[-1][0] <= 1e-5 else None
            pts = [p for p in profile_rx_dy if p[0] > 1e-5]
            max_rx = max(r for r, _ in pts)
            for rx, dy in pts:
                rz = rz_max * (rx / max_rx)
                rings.append(
                    [
                        (cx + rx * math.cos(a), base_y + dy, z + rz * math.sin(a))
                        for a in (2 * math.pi * k / 10 for k in range(10))
                    ]
                )
            add_loft(pub, rings, "patrons", cap_start=True, cap_end=True, smooth=True, pole_start=pole_s, pole_end=pole_e)

        # Window 1: Bar counter, pint, bottle, graceful bird patron
        add_box(pub, (self.x(500), self.y(444), z - 0.045), (self.x(610), self.y(434), z + 0.045), "shelf")
        pint_glass(588, 434, 1.05)
        bx, by, bz = pt(566, 434, -0.01)
        add_lathe(pub, (bx, by, bz), [(0.0, 0.0), (0.026, 0.0), (0.026, 0.12), (0.011, 0.165), (0.011, 0.215), (0.0, 0.220)], "shelf", sides=7, smooth=True)
        add_ellipsoid(pub, pt(530, 424), (19 * m, 26 * m, 0.042), "patrons", sides=8, rings_n=5)
        add_tube(pub, [pt(536, 405), pt(532, 384), pt(534, 362), pt(542, 342), pt(550, 329)], [0.032, 0.026, 0.022, 0.020, 0.022], "patrons", sides=7, smooth=True)
        add_ellipsoid(pub, pt(554, 326), (13 * m, 9 * m, 0.032), "patrons", sides=8, rings_n=5)
        add_tube(pub, [pt(562, 326), pt(575, 330), pt(587, 335)], [0.022, 0.012, 0.003], "patrons", sides=5, smooth=True)
        for lx in (524, 536):
            add_tube(pub, [pt(lx, 444), pt(lx, 470)], 0.016, "patrons", sides=5, smooth=True)

        # Window 2: Fox & floppy-eared friend across pub table (seamless necks, Z-flattened in bay!)
        patron_torso(858, 472, [(0.0, 0.0), (24 * m, 0.0), (24 * m, 38 * m), (21 * m, 66 * m), (13 * m, 82 * m), (8 * m, 92 * m), (0.0, 96 * m)])
        add_ellipsoid(pub, pt(860, 378), (17 * m, 20 * m, 0.044), "patrons", sides=12, rings_n=6)
        add_tube(pub, [pt(868, 382), pt(884, 388), pt(897, 391)], [0.048, 0.026, 0.005], "patrons", sides=6, smooth=True)
        for ex, tip_x in ((848, 845), (871, 876)):
            add_tube(pub, [pt(ex, 368), pt((ex + tip_x) / 2, 358), pt(tip_x, 348)], [0.038, 0.024, 0.004], "patrons", sides=5, smooth=True)
        add_box(pub, (self.x(878), self.y(424), z - 0.042), (self.x(942), self.y(416), z + 0.042), "shelf")
        add_tube(pub, [pt(910, 424), pt(910, 471)], 0.022, "shelf", sides=6, smooth=True)
        pint_glass(896, 416, 0.95)
        patron_torso(937, 472, [(0.0, 0.0), (19 * m, 0.0), (19 * m, 46 * m), (16 * m, 72 * m), (10 * m, 86 * m), (7 * m, 98 * m), (0.0, 102 * m)])
        add_ellipsoid(pub, pt(937, 372), (15 * m, 16 * m, 0.040), "patrons", sides=12, rings_n=6)
        add_ellipsoid(pub, pt(937, 346), (6 * m, 13 * m, 0.026), "patrons", sides=8, rings_n=5)
        add_ellipsoid(pub, pt(921, 356), (13 * m, 6 * m, 0.026), "patrons", sides=8, rings_n=5, turn_z=35)
        add_ellipsoid(pub, pt(953, 356), (13 * m, 6 * m, 0.026), "patrons", sides=8, rings_n=5, turn_z=-35)

        # Window 3: Tall-eared rabbit & smooth saguaro cactus (seamless neck, Z-flattened in bay!)
        patron_torso(1030, 472, [(0.0, 0.0), (22 * m, 0.0), (22 * m, 38 * m), (18 * m, 66 * m), (11 * m, 82 * m), (7.5 * m, 92 * m), (0.0, 96 * m)])
        add_ellipsoid(pub, pt(1030, 380), (15 * m, 17 * m, 0.040), "patrons", sides=12, rings_n=6)
        add_ellipsoid(pub, pt(1022, 344), (5.5 * m, 22 * m, 0.022), "patrons", sides=8, rings_n=5, turn_z=8)
        add_ellipsoid(pub, pt(1038, 344), (5.5 * m, 22 * m, 0.022), "patrons", sides=8, rings_n=5, turn_z=-10)
        patron_torso(1111, 472, [(0.0, 0.0), (12.0 * m, 0.0), (12.0 * m, 100 * m), (10.5 * m, 114 * m), (6.0 * m, 120 * m), (0.0, 122 * m)], rz_max=0.042)
        add_tube(pub, [pt(1103, 408), pt(1091, 408), pt(1087, 403), pt(1087, 380)], [0.036, 0.034, 0.033, 0.031], "patrons", sides=7, smooth=True)
        add_ellipsoid(pub, pt(1087, 380), (0.031, 0.031, 0.031), "patrons", sides=7, rings_n=4)
        add_tube(pub, [pt(1119, 396), pt(1131, 396), pt(1135, 391), pt(1135, 368)], [0.036, 0.034, 0.033, 0.031], "patrons", sides=7, smooth=True)
        add_ellipsoid(pub, pt(1135, 368), (0.031, 0.031, 0.031), "patrons", sides=7, rings_n=4)

        # Window 4: Vintage microphone on a pedestal stand
        add_tube(pub, [pt(1232, 474), pt(1232, 308)], 0.012, "patrons", sides=6, smooth=True)
        add_lathe(pub, pt(1232, 474), [(0.0, 0.0), (0.085, 0.0), (0.072, 0.025), (0.024, 0.045), (0.0, 0.048)], "patrons", sides=8, smooth=True)
        add_ellipsoid(pub, pt(1232, 297), (8 * m, 11 * m, 0.042), "patrons", sides=8, rings_n=5)

    def string_lights(self) -> None:
        """Festoon bulbs swagged smoothly along under the fascia."""
        lens, pub, z = self.lens, self.pub_lights, self.wall + 0.088
        for x in range(480, 1280, 80):
            swag = [
                tuple(lens.at(x + dx, 200 + 14 * math.sin(math.pi * dx / 80), z))
                for dx in range(0, 81, 20)
            ]
            add_tube(pub, swag, 0.0055, "wire", sides=5, smooth=True)
            bulb(pub, tuple(lens.at(x + 40, 210, z)), 0.035)
            bulb(pub, tuple(lens.at(x + 80, 203, z)), 0.025)

    def door(self) -> None:
        """The pub door, deeply paneled and framed under a radial sunburst fanlight: `hit_door`."""
        lens, wall = self.lens, self.wall
        door = self.room.body()
        dx0, dx1 = self.x(634), self.x(776)
        dy_top = self.y(208)
        dy_transom = self.y(264)
        cx = (dx0 + dx1) / 2
        z_back = wall - 0.06
        z_frame = wall + 0.038

        jamb_w = 0.070
        add_box(door, (dx0, 0.0, z_back), (dx0 + jamb_w, dy_transom, z_frame), "door-surround", bevel=0.007)
        add_box(door, (dx1 - jamb_w, 0.0, z_back), (dx1, dy_transom, z_frame), "door-surround", bevel=0.007)
        add_box(door, (dx0 + jamb_w - 0.010, 0.0, wall - 0.03), (dx0 + jamb_w + 0.018, dy_transom, z_frame + 0.012), "shopfront-trim")
        add_box(door, (dx1 - jamb_w - 0.018, 0.0, wall - 0.03), (dx1 - jamb_w + 0.010, dy_transom, z_frame + 0.012), "shopfront-trim")
        add_box(door, (dx0 - 0.010, dy_transom - 0.025, z_back), (dx1 + 0.010, dy_transom + 0.042, z_frame + 0.024), "door-surround", bevel=0.007)
        add_box(door, (dx0 - 0.016, dy_transom + 0.032, wall), (dx1 + 0.016, dy_transom + 0.056, z_frame + 0.034), "shopfront-trim")

        fan_x0, fan_x1 = dx0 + jamb_w, dx1 - jamb_w
        fan_y0 = dy_transom + 0.042
        fan_crown = dy_top - 0.025
        fan_curve = add_arch_spandrel_front(
            door, fan_x0, fan_x1, fan_y0, fan_crown, dy_top + 0.02, z_back, z_frame, "door-surround", steps=14
        )
        add_box(door, (dx0, dy_transom, z_back), (fan_x0 + 0.005, dy_top + 0.02, z_frame), "door-surround")
        add_box(door, (fan_x1 - 0.005, dy_transom, z_back), (dx1, dy_top + 0.02, z_frame), "door-surround")
        add_archivolt_front(door, fan_curve, z_frame, 0.034, 0.024, "shopfront-trim", smooth=True)
        add_box(door, (fan_x0 - 0.01, fan_y0 - 0.01, z_back - 0.01), (fan_x1 + 0.01, fan_crown + 0.01, wall - 0.015), "window-glow")

        rx_f = (fan_x1 - fan_x0) / 2
        ry_f = fan_crown - fan_y0
        muntin_z = wall + 0.008
        for deg in (32, 62, 90, 118, 148):
            rad = math.radians(deg)
            add_tube(door, [(cx, fan_y0, muntin_z), (cx + rx_f * math.cos(rad), fan_y0 + ry_f * math.sin(rad), muntin_z)], 0.009, "door-surround", sides=5, smooth=False)
        ring_pts = [
            (cx - rx_f * 0.44 * math.cos(math.pi * k / 8), fan_y0 + ry_f * 0.44 * math.sin(math.pi * k / 8), muntin_z)
            for k in range(9)
        ]
        add_tube(door, ring_pts, 0.010, "door-surround", sides=5, smooth=True)

        gap = 0.014
        leaf_z0 = wall - 0.03
        leaf_z1 = wall + 0.022
        y_mid_rail = self.y(388)
        y_kick = 0.135
        for side_idx, (lx0, lx1) in enumerate(((fan_x0 + 0.008, cx - gap / 2), (cx + gap / 2, fan_x1 - 0.008))):
            stile = 0.064
            add_box(door, (lx0, 0.035, leaf_z0), (lx1, y_mid_rail, leaf_z1), "door")
            add_box(door, (lx0, y_mid_rail, leaf_z0), (lx0 + stile, dy_transom - 0.02, leaf_z1), "door")
            add_box(door, (lx1 - stile, y_mid_rail, leaf_z0), (lx1, dy_transom - 0.02, leaf_z1), "door")
            add_box(door, (lx0, dy_transom - 0.09, leaf_z0), (lx1, dy_transom - 0.02, leaf_z1), "door")
            pane_x0, pane_x1 = lx0 + stile - 0.005, lx1 - stile + 0.005
            pane_y0, pane_y1 = y_mid_rail - 0.005, dy_transom - 0.085
            add_box(door, (pane_x0, pane_y0, leaf_z0 - 0.015), (pane_x1, pane_y1, leaf_z0 + 0.012), "window-glow")
            for bx0, bx1, by0, by1 in (
                (pane_x0, pane_x0 + 0.018, pane_y0, pane_y1),
                (pane_x1 - 0.018, pane_x1, pane_y0, pane_y1),
                (pane_x0, pane_x1, pane_y0, pane_y0 + 0.018),
                (pane_x0, pane_x1, pane_y1 - 0.018, pane_y1),
            ):
                add_box(door, (bx0, by0, leaf_z0 + 0.010), (bx1, by1, leaf_z1 + 0.004), "shopfront-trim")

            px0, px1 = lx0 + stile * 1.05, lx1 - stile * 1.05
            py0, py1 = y_kick + 0.045, y_mid_rail - 0.055
            add_box(door, (px0, py0, leaf_z1 - 0.004), (px1, py1, leaf_z1 + 0.010), "shopfront-trim", bevel=0.004)
            add_box(door, (px0 + 0.028, py0 + 0.032, leaf_z1 + 0.006), (px1 - 0.028, py1 - 0.032, leaf_z1 + 0.020), "door-surround", bevel=0.006)
            add_box(door, (lx0 + 0.012, 0.040, leaf_z1 - 0.002), (lx1 - 0.012, y_kick, leaf_z1 + 0.009), "brass")

            hx = lx1 - 0.048 if side_idx == 0 else lx0 + 0.048
            hy_mid = self.y(412)
            add_box(door, (hx - 0.020, hy_mid - 0.105, leaf_z1), (hx + 0.020, hy_mid + 0.105, leaf_z1 + 0.010), "brass")
            add_tube(
                door,
                [
                    (hx, hy_mid - 0.068, leaf_z1 + 0.008),
                    (hx, hy_mid - 0.062, leaf_z1 + 0.048),
                    (hx, hy_mid, leaf_z1 + 0.054),
                    (hx, hy_mid + 0.062, leaf_z1 + 0.048),
                    (hx, hy_mid + 0.068, leaf_z1 + 0.008),
                ],
                [0.011, 0.009, 0.011, 0.009, 0.011],
                "sign-gold",
                sides=6,
                smooth=True,
            )

        add_box(door, (cx - 0.012, 0.038, leaf_z1 - 0.002), (cx + 0.012, dy_transom - 0.022, leaf_z1 + 0.014), "door-surround")
        self.room.hotspot("door", door.finish("door"))

        # Two-tier worn beveled granite doorstep + charming Victorian cast-iron boot scraper
        step_x0, step_x1 = lens.at(622, 518, wall).x, lens.at(788, 518, wall).x
        add_box(self.doorstep, (step_x0, 0.0, wall - 0.02), (step_x1, 0.058, wall + 0.165), "door-step", bevel=0.010)
        add_box(self.doorstep, (step_x0 + 0.04, 0.052, wall - 0.02), (step_x1 - 0.04, 0.080, wall + 0.095), "kerb", bevel=0.007)
        # Wrought-iron boot scraper tucked neatly beside the left edge of the doorstep
        bs_x, bs_z = step_x0 - 0.085, wall + 0.10
        add_box(self.doorstep, (bs_x - 0.065, 0.0, bs_z - 0.045), (bs_x + 0.065, 0.024, bs_z + 0.045), "iron", bevel=0.004)
        for sx in (bs_x - 0.048, bs_x + 0.048):
            add_tube(self.doorstep, [(sx, 0.020, bs_z), (sx, 0.135, bs_z)], 0.009, "iron", sides=6, smooth=True)
            add_ellipsoid(self.doorstep, (sx, 0.145, bs_z), (0.015, 0.015, 0.015), "iron", sides=6, rings_n=4)
        add_box(self.doorstep, (bs_x - 0.048, 0.062, bs_z - 0.004), (bs_x + 0.048, 0.096, bs_z + 0.004), "iron")

    def corner(self) -> None:
        """The chamfered corner: recessed arched window, wrapped stepped fascia, upstairs window,
        stone corner bands, and the ornate wrought-iron hanging pub sign with sculpted crows."""
        pub, chamfer = self.pub_corner, self.chamfer
        width = 0.5
        fascia_low, fascia_high = self.fascia
        sill_y = self.y(470)
        recess = -0.075

        add_wall_box(pub, chamfer, (0.0, width), (0.0, fascia_low), (-0.45, recess), "shopfront")
        add_wall_box(pub, chamfer, (0.0, width), (0.0, sill_y), (recess, 0.0), "shopfront")
        add_wall_box(pub, chamfer, (0.0, 0.085), (sill_y, fascia_low), (recess, 0.0), "shopfront")
        add_wall_box(pub, chamfer, (width - 0.085, width), (sill_y, fascia_low), (recess, 0.0), "shopfront")
        y_crown = self.y(258)
        y_spring = y_crown - 0.14
        curve = add_arch_spandrel_wall(pub, chamfer, 0.085, width - 0.085, y_spring, y_crown, fascia_low, recess, 0.0, "shopfront", steps=10)
        add_wall_box(pub, chamfer, (0.07, width - 0.07), (sill_y - 0.01, y_crown + 0.01), (recess - 0.01, recess + 0.01), "window-glow")
        add_archivolt_wall(pub, chamfer, curve, 0.0, 0.028, 0.024, "pilaster", smooth=True)
        add_wall_box(pub, chamfer, (0.05, width - 0.05), (sill_y - 0.036, sill_y + 0.006), (recess, 0.048), "fascia")

        add_wall_box(pub, chamfer, (-0.02, width + 0.02), (0.0, 0.075), (0.0, 0.040), "door-step")
        add_wall_box(pub, chamfer, (0.0, width), (0.075, sill_y), (0.0, 0.026), "fascia")
        add_wall_box(pub, chamfer, (0.08, width - 0.08), (0.11, sill_y - 0.06), (0.022, 0.040), "shopfront-trim")

        add_wall_box(pub, chamfer, (-0.06, width + 0.06), (fascia_low, fascia_high), (-0.02, 0.12), "fascia")
        add_cornice_wall(
            pub,
            chamfer,
            -0.06,
            width + 0.06,
            [
                (fascia_low - 0.028, 0.0),
                (fascia_low - 0.028, 0.11),
                (fascia_low, 0.145),
                (fascia_low + 0.020, 0.145),
                (fascia_low + 0.020, 0.0),
            ],
            "shopfront-trim",
        )
        add_cornice_wall(
            pub,
            chamfer,
            -0.07,
            width + 0.07,
            [
                (fascia_high - 0.018, 0.0),
                (fascia_high - 0.018, 0.135),
                (fascia_high + 0.018, 0.188),
                (fascia_high + 0.056, 0.212),
                (fascia_high + 0.088, 0.212),
                (fascia_high + 0.102, 0.192),
                (fascia_high + 0.102, 0.0),
            ],
            "fascia",
        )
        add_wall_box(pub, chamfer, (-0.06, width + 0.06), (fascia_high + 0.102, fascia_high + 0.172), (-0.02, 0.132), "cornice")

        up_base = fascia_high + 0.172
        add_wall_box(pub, chamfer, (0.0, width), (up_base, PUB_TOP), (-0.45, 0.0), "facade-shade")
        # Upper corner window framed cleanly beside the sign bracket's stone mounting pier
        add_wall_box(pub, chamfer, (0.05, 0.37), (2.95, 3.60), (-0.01, 0.025), "window-frame")
        add_wall_box(pub, chamfer, (0.09, 0.33), (2.99, 3.56), (0.020, 0.032), "window-glow")
        add_wall_box(pub, chamfer, (0.02, 0.40), (2.88, 2.95), (0.0, 0.075), "sill")
        add_wall_box(pub, chamfer, (-0.05, width + 0.05), (4.62, 4.74), (-0.02, 0.085), "cornice")
        add_cornice_wall(
            self.pub_roof,
            chamfer,
            -0.08,
            width + 0.08,
            [
                (PUB_TOP - 0.08, -0.05),
                (PUB_TOP - 0.08, 0.09),
                (PUB_TOP + 0.04, 0.17),
                (PUB_TOP + 0.16, 0.22),
                (PUB_TOP + 0.26, 0.22),
                (PUB_TOP + 0.28, -0.50),
                (PUB_TOP - 0.08, -0.50),
            ],
            "cornice",
        )
        add_wall_box(self.pub_roof, chamfer, (-0.04, width + 0.04), (PUB_TOP + 0.26, PUB_TOP + 0.72), (-0.45, 0.02), "facade-shade")
        add_wall_box(self.pub_roof, chamfer, (-0.07, width + 0.07), (PUB_TOP + 0.72, PUB_TOP + 0.84), (-0.50, 0.07), "cornice")
        self.hanging_sign()

    def hanging_sign(self) -> None:
        """Ornate Victorian wrought-iron sign bracket bolted into the solid corner pier, with
        silky scrolled finial curl, S-brace, hanging rings, beveled signboard with gold border,
        three sculpted gold crows on a wooden branch, and two sculpted iron crows on top."""
        pub, chamfer = self.pub_corner, self.chamfer
        # Bolt cleanly into the solid corner pier at s = 0.43 (never overlapping the window pane!)
        mount_s = 0.43
        root = chamfer.point(mount_s, 3.35, 0.0)
        tip = chamfer.point(mount_s, 3.35, 0.94)
        v_root, v_tip = Vector(root), Vector(tip)
        v_dir = (v_tip - v_root).normalized()

        def along(t: float, y: float) -> Point:
            p = v_root + t * (v_tip - v_root)
            return (p.x, y, p.z)

        add_wall_box(pub, chamfer, (mount_s - 0.055, mount_s + 0.055), (2.92, 3.44), (-0.01, 0.032), "iron")
        for by in (2.98, 3.38):
            add_wall_box(pub, chamfer, (mount_s - 0.028, mount_s + 0.028), (by - 0.018, by + 0.018), (0.028, 0.048), "brass")

        # Smooth 10-step spiral curl on the outer iron finial
        curl_pts = [along(0.0, 3.35), along(0.90, 3.35)]
        curl_r = [0.018, 0.016]
        c_center = Vector(along(0.92, 3.425))
        for k in range(10):
            ang = math.radians(-90 + 265 * k / 9)
            rad_s = 0.076 * (1.0 - 0.34 * (k / 9))
            pt_c = c_center + rad_s * math.cos(ang) * v_dir + Vector((0, rad_s * math.sin(ang), 0))
            curl_pts.append(tuple(pt_c))
            curl_r.append(0.015 - 0.007 * (k / 9))
        add_tube(pub, curl_pts, curl_r, "iron", sides=6, smooth=True)
        brace_pts = [
            along(0.02, 2.98),
            along(0.14, 3.01),
            along(0.28, 3.10),
            along(0.42, 3.24),
            along(0.56, 3.33),
            along(0.66, 3.35),
        ]
        add_tube(pub, brace_pts, 0.011, "iron", sides=6, smooth=True)
        ring_c = Vector(along(0.20, 3.22))
        ring_pts = [
            tuple(ring_c + 0.075 * math.cos(a) * v_dir + Vector((0, 0.075 * math.sin(a), 0)))
            for a in (2 * math.pi * k / 10 for k in range(11))
        ]
        add_tube(pub, ring_pts, 0.007, "iron", sides=5, smooth=True)

        for t in (0.28, 0.72):
            add_tube(pub, [along(t, 3.35), along(t, 3.24)], 0.007, "iron", sides=5, smooth=True)
            add_ellipsoid(pub, along(t, 3.29), (0.013, 0.022, 0.013), "iron", sides=6, rings_n=4)

        # Two sculpted iron crows facing each other atop the bracket
        crow(pub, along(0.16, 3.365), 0.17, -1, "iron")
        crow(pub, along(0.76, 3.365), 0.17, 1, "iron")

        hang, tilt = along(0.5, 3.25), -3
        add_rotated_box(pub, (-0.265, -0.520, -0.024), (0.265, 0.012, 0.024), tilt, hang, "door-surround", bevel=0.007)
        add_rotated_box(pub, (-0.238, -0.492, -0.028), (0.238, -0.018, 0.028), tilt, hang, "fascia")
        for bx0, bx1, by0, by1 in (
            (-0.222, 0.222, -0.044, -0.032),
            (-0.222, 0.222, -0.478, -0.466),
            (-0.222, -0.210, -0.478, -0.032),
            (0.210, 0.222, -0.478, -0.032),
        ):
            add_rotated_box(pub, (bx0, by0, 0.026), (bx1, by1, 0.033), tilt, hang, "sign-gold")

        branch_pts = [
            rotated_point((-0.195, -0.305, 0.032), tilt, hang),
            rotated_point((-0.070, -0.285, 0.034), tilt, hang),
            rotated_point((0.065, -0.275, 0.034), tilt, hang),
            rotated_point((0.190, -0.258, 0.032), tilt, hang),
        ]
        add_tube(pub, branch_pts, [0.012, 0.010, 0.009, 0.007], "patrons", sides=5, smooth=True)

        for i, (dx, dy) in enumerate(((-0.12, -0.282), (0.0, -0.268), (0.12, -0.258))):
            at = rotated_point((dx, dy, 0.038), tilt, hang)
            crow(pub, at, 0.088, 1 if i < 2 else -1, "sign-gold", flat_z=0.55, detail=False)

        sign_pos = self.lean_pt(rotated_point((0, -0.408, 0.034), tilt, hang))
        self.room.sign("pub-sign", "THE THREE CROWS", "sign-gold", 0.036, sign_pos, turn=(0, 0, tilt), spacing=1.3)

    # --- The side street. ----------------------------------------------------------------------

    def side_street(self) -> None:
        """The pub's side wall down the side street, the brick terrace past it, the dark
        tenement across the alley, overhead wire, and cross-street festoons."""
        pub, side = self.pub_side, self.side
        length = 16.0
        fascia_low, fascia_high = self.fascia
        sill_y = self.y(470)
        recess = -0.055
        back = -0.45

        bays = [(start + 0.6, start + 2.2) for start in range(0, int(length) - 2, 4)]
        add_wall_box(pub, side, (0.0, length), (0.0, fascia_low), (back, recess - 0.01), "shopfront")
        add_wall_box(pub, side, (0.0, length), (0.0, sill_y), (recess - 0.01, 0.0), "shopfront")
        pier_s = [0.0]
        for s0, s1 in bays:
            pier_s.extend((s0, s1))
        pier_s.append(length)
        for i in range(0, len(pier_s), 2):
            if pier_s[i + 1] > pier_s[i] + 1e-4:
                add_wall_box(pub, side, (pier_s[i], pier_s[i + 1]), (sill_y, fascia_low), (recess - 0.01, 0.0), "shopfront")

        add_wall_box(pub, side, (0.0, length), (0.0, 0.075), (0.0, 0.038), "door-step")
        add_wall_box(pub, side, (0.0, length), (0.075, sill_y), (0.0, 0.024), "fascia")

        for b_idx, (s0, s1) in enumerate(bays):
            y_crown, y_spring = 1.95, 1.60
            curve = add_arch_spandrel_wall(pub, side, s0, s1, y_spring, y_crown, fascia_low, recess, 0.0, "shopfront", steps=10)
            add_wall_box(pub, side, (s0 - 0.02, s1 + 0.02), (sill_y - 0.01, y_crown + 0.01), (recess - 0.01, recess + 0.008), "window-glow")
            add_archivolt_wall(pub, side, curve, 0.0, 0.030, 0.024, "pilaster", smooth=True)
            add_wall_box(pub, side, (s0 - 0.04, s1 + 0.04), (sill_y - 0.036, sill_y + 0.006), (recess, 0.046), "fascia")
            add_wall_box(pub, side, (s0 + 0.06, s1 - 0.06), (0.105, sill_y - 0.055), (0.020, 0.038), "shopfront-trim")
            sm = (s0 + s1) / 2
            add_wall_box(pub, side, (sm - 0.012, sm + 0.012), (sill_y, y_crown), (-0.024, -0.006), "pilaster")
            add_wall_box(pub, side, (s0, s1), (1.32, 1.35), (-0.024, -0.006), "pilaster")
            if b_idx > 0:
                ps = s0 - 1.2
                add_wall_box(pub, side, (ps - 0.11, ps + 0.11), (0.0, 0.19), (0.0, 0.085), "door-step")
                add_wall_box(pub, side, (ps - 0.095, ps + 0.095), (0.19, fascia_low - 0.10), (0.0, 0.065), "pilaster")
                add_wall_box(pub, side, (ps - 0.115, ps + 0.115), (fascia_low - 0.10, fascia_low), (0.0, 0.098), "shopfront-trim")

        # Sculpted Cat Patron sitting strictly INSIDE the first side window recess (flattened out_r!)
        cat_s = 1.32
        cat_out = -0.034
        add_wall_ellipsoid(pub, side, cat_s, 0.72, cat_out, 0.17, 0.38, 0.018, "patrons", sides=8, rings_n=5)
        add_wall_ellipsoid(pub, side, cat_s, 1.21, cat_out, 0.105, 0.105, 0.018, "patrons", sides=8, rings_n=5)
        for ear_dir in (-1, 1):
            add_tube(
                pub,
                [side.point(cat_s + ear_dir * 0.052, 1.26, cat_out), side.point(cat_s + ear_dir * 0.082, 1.43, cat_out)],
                [0.020, 0.004],
                "patrons",
                sides=5,
                smooth=True,
            )

        # Wrapped stepped side fascia, gold pinstripes & upper storeys
        add_wall_box(pub, side, (-0.05, length), (fascia_low, fascia_high), (-0.02, 0.12), "fascia")
        add_cornice_wall(
            pub,
            side,
            -0.05,
            length,
            [(fascia_low - 0.028, 0.0), (fascia_low - 0.028, 0.11), (fascia_low, 0.145), (fascia_low + 0.020, 0.145), (fascia_low + 0.020, 0.0)],
            "shopfront-trim",
        )
        add_cornice_wall(
            pub,
            side,
            -0.06,
            length,
            [
                (fascia_high - 0.018, 0.0),
                (fascia_high - 0.018, 0.135),
                (fascia_high + 0.018, 0.188),
                (fascia_high + 0.056, 0.212),
                (fascia_high + 0.088, 0.212),
                (fascia_high + 0.102, 0.192),
                (fascia_high + 0.102, 0.0),
            ],
            "fascia",
        )
        add_wall_box(pub, side, (0.15, length), (fascia_low + 0.055, fascia_low + 0.072), (0.115, 0.130), "sign-gold")
        add_wall_box(pub, side, (0.15, length), (fascia_high - 0.068, fascia_high - 0.052), (0.115, 0.130), "sign-gold")
        add_wall_box(pub, side, (-0.05, length), (fascia_high + 0.102, fascia_high + 0.172), (-0.02, 0.132), "cornice")

        add_wall_box(pub, side, (0.0, length), (fascia_high + 0.172, PUB_TOP), (back, 0.0), "facade-warm")
        add_wall_box(pub, side, (-0.04, length), (4.62, 4.74), (-0.02, 0.085), "cornice")
        for floor, top in ((0, 3.0), (1, 5.15)):
            for i, s in enumerate((0.5, 2.5, 4.5, 6.5, 8.5, 10.5, 12.5)):
                lit = (i + floor) % 3 == 1
                add_wall_box(pub, side, (s, s + 0.72), (top, top + 1.28), (-0.01, 0.045), "window-frame")
                add_wall_box(pub, side, (s + 0.055, s + 0.665), (top + 0.055, top + 1.225), (0.032, 0.048), "window-glow" if lit else "dark-pane")
                if lit:
                    add_wall_box(pub, side, (s + 0.055, s + 0.18), (top + 0.055, top + 1.225), (0.046, 0.054), "lamp-amber")
                add_wall_box(pub, side, (s + 0.04, s + 0.68), (top + 0.60, top + 0.64), (0.045, 0.062), "window-frame")
                add_wall_box(pub, side, (s - 0.07, s + 0.79), (top - 0.085, top), (0.0, 0.095), "sill")
                add_wall_box(pub, side, (s - 0.05, s + 0.77), (top + 1.28, top + 1.38), (0.0, 0.065), "cornice")

        # Side rooftop cornice, parapet & side-wing slate roof (in pub_roof!)
        add_cornice_wall(
            self.pub_roof,
            side,
            -0.06,
            length,
            [
                (PUB_TOP - 0.08, -0.05),
                (PUB_TOP - 0.08, 0.09),
                (PUB_TOP + 0.04, 0.17),
                (PUB_TOP + 0.16, 0.22),
                (PUB_TOP + 0.26, 0.22),
                (PUB_TOP + 0.28, -0.50),
                (PUB_TOP - 0.08, -0.50),
            ],
            "cornice",
        )
        add_wall_box(self.pub_roof, side, (0.0, length), (PUB_TOP + 0.26, PUB_TOP + 0.72), (-0.45, 0.02), "facade-shade")
        add_wall_box(self.pub_roof, side, (-0.05, length), (PUB_TOP + 0.72, PUB_TOP + 0.84), (-0.50, 0.07), "cornice")
        # Side-wing slate pitched roof behind side parapet (closes the L-wing in overview!)
        sr0 = [side.point(3.5, PUB_TOP + 0.30, -0.45), side.point(3.5, PUB_TOP + 2.10, -2.8), side.point(3.5, PUB_TOP + 0.30, -5.0), side.point(3.5, PUB_TOP - 0.10, -5.0), side.point(3.5, PUB_TOP - 0.10, -0.45)]
        sr1 = [side.point(length, PUB_TOP + 0.30, -0.45), side.point(length, PUB_TOP + 2.10, -2.8), side.point(length, PUB_TOP + 0.30, -5.0), side.point(length, PUB_TOP - 0.10, -5.0), side.point(length, PUB_TOP - 0.10, -0.45)]
        add_loft(self.pub_roof, [sr0, sr1], "roof-slate", smooth=False)

        pipe_s = length - 0.22
        add_tube(
            pub,
            [side.point(pipe_s, 0.0, 0.055), side.point(pipe_s, fascia_low - 0.04, 0.055), side.point(pipe_s, fascia_high + 0.22, 0.155), side.point(pipe_s, PUB_TOP - 0.05, 0.055)],
            0.036,
            "lamp-post",
            sides=5,
            smooth=True,
        )
        add_wall_box(pub, side, (pipe_s - 0.11, pipe_s + 0.11), (PUB_TOP - 0.22, PUB_TOP + 0.02), (0.0, 0.14), "lamp-post")

        self.terrace(length)
        self.across()
        self.festoons()

    def terrace(self, start: float) -> None:
        """The Victorian brick terrace and dusky violet townhouse past the pub."""
        body, side = self.terrace_body, self.side
        houses = (
            (6.0, 9.6, "brick", "brick-shade", 0.0),
            (5.5, 8.2, "terrace-mid", "depth-1", 0.14),
        )
        for i, (length, height, wall_part, trim_part, out_off) in enumerate(houses):
            add_wall_box(body, side, (start, start + length), (0.0, height), (-2.2, out_off), wall_part)
            add_wall_box(body, side, (start - 0.04, start + length + 0.04), (height - 0.42, height), (out_off - 0.02, out_off + 0.08), trim_part)
            add_wall_box(body, side, (start - 0.06, start + length + 0.06), (height, height + 0.18), (-0.5, out_off + 0.14), "cornice")
            add_wall_box(body, side, (start, start + length), (2.55, 2.68), (out_off, out_off + 0.07), "cornice")
            cs = start + length * 0.55
            add_wall_box(body, side, (cs - 0.55, cs + 0.55), (height + 0.10, height + 1.15), (-1.2, -0.45), trim_part)
            for ds in (-0.25, 0.25):
                add_lathe(body, side.point(cs + ds, height + 1.15, -0.82), [(0.0, 0.0), (0.10, 0.0), (0.08, 0.35), (0.0, 0.35)], "brick-shade", sides=6, smooth=True)
            if i == 0:
                add_wall_box(body, side, (start + 0.7, start + 3.6), (0.45, 2.25), (out_off - 0.01, out_off + 0.04), "lamp-amber")
                add_wall_box(body, side, (start + 0.65, start + 3.65), (2.25, 2.45), (out_off, out_off + 0.10), "brick-shade")
                add_wall_box(body, side, (start + 2.1, start + 2.18), (0.45, 2.25), (out_off + 0.03, out_off + 0.06), "brick-shade")
            for floor in range(1, int(height // 2.4)):
                for s in range(1, int(length) - 1, 2):
                    lit = (i == 0 and floor == 1 and s == 3) or (i == 1 and floor in (1, 2) and s == 1)
                    wy = 0.75 + 2.35 * floor
                    add_wall_box(body, side, (start + s - 0.06, start + s + 0.88), (wy - 0.08, wy), (out_off, out_off + 0.09), "sill")
                    add_wall_box(body, side, (start + s - 0.04, start + s + 0.86), (wy + 1.24, wy + 1.34), (out_off, out_off + 0.06), "cornice")
                    add_wall_box(body, side, (start + s, start + s + 0.82), (wy, wy + 1.24), (out_off, out_off + 0.03), "window-glow" if lit else "dark-window")
            start += length

    def across(self) -> None:
        """The dark Victorian building across the side street: architectural bays & parapet,
        corrugated roller shutter with roller hood & ribbed sloped awning, sweeping teal & red
        graffiti, layered gig posters, scrolled wrought-iron Juliet balcony, and windows."""
        body, side = self.across_body, self.side
        wall = Wall(side.point(26, 0, SIDE_WIDTH), (-SIDE[0], -SIDE[1]))
        length = 24.0

        add_wall_box(body, wall, (0.0, length), (0.0, 10.2), (-2.2, 0.0), "side-wall")
        add_wall_box(body, wall, (length - 0.5, length), (0.0, 10.2), (-2.6, 0.06), "side-wall-shade")
        for ps in (6.0, 12.2, 18.4, 23.7):
            add_wall_box(body, wall, (ps - 0.16, ps + 0.16), (0.0, 10.0), (-0.02, 0.09), "side-wall-shade")
        for sy in (2.58, 5.20, 7.80):
            add_wall_box(body, wall, (0.0, length + 0.05), (sy, sy + 0.12), (0.0, 0.09), "awning")
        add_wall_box(body, wall, (-0.1, length + 0.1), (9.95, 10.35), (-0.4, 0.24), "awning")
        add_tube(body, [wall.point(18.55, 0.0, 0.08), wall.point(18.55, 9.95, 0.08)], 0.042, "lamp-post", sides=5, smooth=True)

        # Corrugated roller shutter + ribbed sloped awning visible on left side of cam_main
        sh0, sh1 = 17.6, 21.2
        add_wall_box(body, wall, (sh0, sh1), (0.0, 2.15), (-0.02, 0.03), "shutter")
        for gx in (sh0, sh1):
            add_wall_box(body, wall, (gx - 0.06, gx + 0.06), (0.0, 2.20), (0.0, 0.095), "awning")
        for k in range(10):
            ry = 0.14 + 0.20 * k
            add_wall_box(body, wall, (sh0 + 0.04, sh1 - 0.04), (ry, ry + 0.055), (0.025, 0.058), "shutter-slats")
        add_wall_box(body, wall, (sh0 + 0.04, sh1 - 0.04), (0.0, 0.10), (0.02, 0.075), "awning")

        add_wall_box(body, wall, (sh0 - 0.12, sh1 + 0.12), (2.15, 2.44), (0.0, 0.20), "awning")
        awn_front_out = 0.62
        awn_r0 = [wall.point(sh0 - 0.10, 2.38, 0.14), wall.point(sh0 - 0.10, 2.12, awn_front_out), wall.point(sh0 - 0.10, 2.02, awn_front_out), wall.point(sh0 - 0.10, 2.18, 0.14)]
        awn_r1 = [wall.point(sh1 + 0.10, 2.38, 0.14), wall.point(sh1 + 0.10, 2.12, awn_front_out), wall.point(sh1 + 0.10, 2.02, awn_front_out), wall.point(sh1 + 0.10, 2.18, 0.14)]
        add_loft(body, [awn_r0, awn_r1], "awning", smooth=False)
        for k in range(5):
            rs = sh0 + (sh1 - sh0) * k / 4
            add_tube(body, [wall.point(rs, 2.38, 0.16), wall.point(rs, 2.13, awn_front_out + 0.01)], 0.016, "side-wall-shade", sides=5, smooth=False)
        for sx_a in (sh0 - 0.06, sh1 + 0.06):
            add_tube(body, [wall.point(sx_a, 1.80, 0.02), wall.point(sx_a, 2.08, awn_front_out - 0.04)], 0.014, "iron", sides=5, smooth=True)

        # Sweeping teal & red graffiti tags across the shutter
        graffiti_strokes = (
            ("spray-teal", [(17.95, 0.72), (18.30, 1.08), (18.70, 0.78), (19.15, 1.18), (19.65, 0.96), (20.15, 1.28), (20.65, 1.10)], 0.036),
            ("spray-teal", [(18.15, 0.54), (18.95, 0.76), (19.85, 0.92), (20.55, 1.05)], 0.025),
            ("poster-red", [(18.30, 1.28), (18.68, 1.54), (19.05, 1.32), (19.50, 1.58), (19.95, 1.42)], 0.034),
        )
        for colour, pts_sy, rad in graffiti_strokes:
            add_tube(body, [wall.point(ps, py, 0.068) for ps, py in pts_sy], rad, colour, sides=5, smooth=True)

        # Layered gig posters & flyers on the dark alley wall
        for s0, s1, y0, y1, out_p, p_col, bar_col in (
            (16.35, 17.15, 1.15, 1.98, 0.022, "poster-red", "flyer-paper"),
            (15.40, 16.08, 1.28, 1.94, 0.020, "sign-gold", "ink"),
            (15.92, 16.45, 0.88, 1.42, 0.028, "poster-violet", "flyer-paper"),
        ):
            add_wall_box(body, wall, (s0, s1), (y0, y1), (0.0, out_p), p_col)
            ym = y0 + (y1 - y0) * 0.72
            add_wall_box(body, wall, (s0 + 0.06, s1 - 0.06), (ym - 0.05, ym + 0.05), (out_p, out_p + 0.008), bar_col)

        # Wrought-iron Juliet balcony above the shutter
        b_s0, b_s1 = 17.4, 21.5
        b_y0, b_y1, b_out = 2.86, 3.52, 0.62
        add_wall_box(body, wall, (b_s0, b_s1), (b_y0 - 0.06, b_y0), (0.0, b_out), "iron")
        for bs in (17.7, 19.4, 21.1):
            add_tube(body, [wall.point(bs, b_y0 - 0.42, 0.02), wall.point(bs, b_y0 - 0.04, b_out - 0.06)], 0.018, "iron", sides=5, smooth=True)
        for ry in (b_y0 + 0.06, b_y1):
            add_wall_box(body, wall, (b_s0, b_s1), (ry - 0.024, ry + 0.024), (b_out - 0.04, b_out + 0.01), "iron")
            for sx_b in (b_s0, b_s1):
                add_wall_box(body, wall, (sx_b - 0.02, sx_b + 0.02), (ry - 0.024, ry + 0.024), (0.0, b_out), "iron")
        for k in range(11):
            bs = b_s0 + (b_s1 - b_s0) * k / 10
            add_tube(body, [wall.point(bs, b_y0, b_out - 0.02), wall.point(bs, b_y1, b_out - 0.02)], 0.012, "iron", sides=5, smooth=True)

        # Upper tenement windows with sills, lintels, mullions & warm drapes
        for floor in range(3):
            for i, s in enumerate((1.0, 4.0, 7.0, 10.0, 13.0, 16.0, 18.8, 21.6)):
                lit = (i + floor) % 4 == 1 or (floor == 0 and i == 6)
                y = 2.95 + 2.55 * floor
                add_wall_box(body, wall, (s - 0.08, s + 1.08), (y - 0.09, y), (0.0, 0.11), "kerb")
                add_wall_box(body, wall, (s - 0.06, s + 1.06), (y + 1.50, y + 1.62), (0.0, 0.08), "side-wall-shade")
                add_wall_box(body, wall, (s, s + 1.0), (y, y + 1.50), (0.0, 0.03), "window-glow" if lit else "awning")
                if lit:
                    add_wall_box(body, wall, (s, s + 0.22), (y, y + 1.50), (0.028, 0.042), "lamp-amber")
                # Subtle horizontal sash bar on both lit and unlit windows
                add_wall_box(body, wall, (s, s + 1.0), (y + 0.72, y + 0.76), (0.032, 0.046), "side-wall-shade")

    def festoons(self) -> None:
        """High sweeping overhead alley power cable + two glowing strings of festoon bulbs."""
        body, side = self.alley_festoons, self.side
        w_a = side.point(13.2, 5.05, 0.0)
        w_b = side.point(14.5, 4.95, SIDE_WIDTH)
        wire_pts = []
        for k in range(9):
            t = k / 8
            p = [w_a[i] + t * (w_b[i] - w_a[i]) for i in range(3)]
            p[1] -= 0.78 * 4 * t * (1 - t)
            wire_pts.append(tuple(p))
        add_tube(body, wire_pts, 0.012, "wire", sides=5, smooth=True)

        for s, y_a, y_b, sag, n_bulbs in ((3.2, 3.32, 3.65, 0.56, 5), (9.2, 3.15, 3.40, 0.36, 4)):
            a = side.point(s, y_a, 0.0)
            b = side.point(s + 2.4, y_b, SIDE_WIDTH)
            steps = n_bulbs * 2
            points = []
            for k in range(steps + 1):
                t = k / steps
                p = [a[i] + t * (b[i] - a[i]) for i in range(3)]
                p[1] -= sag * 4 * t * (1 - t)
                points.append(tuple(p))
            add_tube(body, points, 0.008, "wire", sides=5, smooth=True)
            for p in points[1:-1:2]:
                bulb(body, (p[0], p[1] - 0.042, p[2]), 0.042)

    # --- The city beyond, in the depth ramp. -------------------------------------------------

    def city(self) -> None:
        """Staggered alley-end blocks with distant glowing windows, the iconic Punland saucer
        radio tower, silhouette construction crane, layered far skyline towers, and dusk sky."""
        room, lens = self.room, self.lens
        city = room.body()
        side = self.side

        # Staggered mid-distant buildings framing the receding end of the side street
        for s0, s1, height, off0, off1 in (
            (27.0, 34.0, 5.4, -4.5, 0.0),
            (33.5, 40.5, 4.0, -4.5, 0.2),
            (26.0, 33.5, 5.8, SIDE_WIDTH, SIDE_WIDTH + 4.5),
            (33.0, 41.0, 4.2, SIDE_WIDTH - 0.2, SIDE_WIDTH + 4.5),
            # Stepped distant cross-street silhouettes instead of a flat single wall
            (40.5, 45.5, 3.1, -5.5, 1.3),
            (41.5, 46.5, 2.2, 1.2, 2.8),
            (40.8, 45.8, 3.6, 2.6, SIDE_WIDTH + 5.5),
        ):
            room.far(city, side.box((s0, s1), (-1.0, height), (off0, off1)))
        # Delicate tiny warm glowing distant windows down at the cross-street end of the alley!
        for off_w, y_w in ((0.42, 1.62), (0.88, 2.22), (1.92, 1.38), (3.02, 1.92), (3.44, 2.52)):
            add_wall_box(city, side, (40.3, 40.5), (y_w, y_w + 0.22), (off_w, off_w + 0.14), "window-glow")

        # Iconic Punland observation / radio tower: sleek slender shaft + 4 crisp saucer decks
        tz = -92.0
        tx = lens.at(194, 150, tz).x
        y_top = lens.at(194, 24, tz).y
        y_spire = lens.at(194, 6, tz).y
        t_part = room.depth(tz)
        add_lathe(
            city,
            (tx, -4.0, tz),
            [
                (0.0, 0.0),
                (0.54, 0.0),
                (0.44, y_top + 4.0),
                (0.44, y_top + 4.6),
                (0.14, y_top + 4.8),
                (0.08, y_spire + 4.0),
                (0.0, y_spire + 4.2),
            ],
            t_part,
            sides=10,
            smooth=True,
        )
        for row, radius, thick in ((38, 2.20, 0.68), (68, 1.72, 0.58), (100, 2.05, 0.65), (132, 1.48, 0.54)):
            dy = lens.at(194, row, tz).y
            add_lathe(
                city,
                (tx, dy, tz),
                [
                    (0.0, -thick * 0.55),
                    (radius * 0.58, -thick * 0.45),
                    (radius, -thick * 0.04),
                    (radius * 0.94, thick * 0.26),
                    (radius * 0.56, thick * 0.46),
                    (0.0, thick * 0.50),
                ],
                t_part,
                sides=10,
                smooth=True,
            )

        # Silhouette construction tower crane positioned squarely in the open alley sky gap
        cz = -96.0
        c_part = room.depth(cz)
        c_mast_x = lens.at(226, 150, cz).x
        c_jib_y = lens.at(226, 62, cz).y
        c_peak_y = lens.at(226, 46, cz).y
        c_jib_l = lens.at(162, 62, cz).x
        c_jib_r = lens.at(264, 62, cz).x
        c_hook_x = lens.at(178, 62, cz).x
        c_hook_y = lens.at(178, 108, cz).y
        add_box(city, (c_mast_x - 0.16, -2.0, cz - 0.16), (c_mast_x + 0.16, c_peak_y, cz + 0.16), c_part)
        add_box(city, (c_jib_l, c_jib_y - 0.15, cz - 0.14), (c_jib_r, c_jib_y + 0.15, cz + 0.14), c_part)
        add_box(city, (c_jib_r - 1.3, c_jib_y - 0.48, cz - 0.30), (c_jib_r - 0.15, c_jib_y + 0.14, cz + 0.30), c_part)
        add_tube(city, [(c_mast_x, c_peak_y, cz), (c_jib_l + 0.3, c_jib_y + 0.12, cz)], 0.06, c_part, sides=4, smooth=False)
        add_tube(city, [(c_mast_x, c_peak_y, cz), (c_jib_r - 0.3, c_jib_y + 0.12, cz)], 0.06, c_part, sides=4, smooth=False)
        add_tube(city, [(c_hook_x, c_jib_y, cz), (c_hook_x, c_hook_y, cz)], 0.055, c_part, sides=4, smooth=False)
        add_box(city, (c_hook_x - 0.18, c_hook_y - 0.32, cz - 0.14), (c_hook_x + 0.18, c_hook_y + 0.05, cz + 0.14), c_part)

        # Layered distant dusk skyline towers with warm window pinpoints
        fz = -116.0
        far_part = room.depth(fz)
        for bx, by, bw, bh in (
            (116, 98, 28, 220),
            (148, 56, 30, 260),
            (236, 86, 26, 240),
            (212, 134, 20, 200),
        ):
            p0 = lens.at(bx, by + bh, fz)
            p1 = lens.at(bx + bw, by, fz)
            add_box(city, (p0.x, p0.y, fz - 6.0), (p1.x, p1.y, fz), far_part)
            add_box(
                city,
                (p0.x + (p1.x - p0.x) * 0.22, p1.y, fz - 4.5),
                (p1.x - (p1.x - p0.x) * 0.22, p1.y + 0.85, fz - 0.4),
                far_part,
            )
        for wx, wy in ((155, 76), (168, 94), (156, 126), (170, 148), (124, 124), (132, 152), (244, 112), (218, 156)):
            p0 = lens.at(wx, wy + 5.0, fz + 0.2)
            p1 = lens.at(wx + 4.0, wy, fz + 0.2)
            add_box(city, (p0.x, p0.y, fz), (p1.x, p1.y, fz + 0.3), "window-glow")

        sky = room.body()
        for part, top_r, bot_r in (("dusk", -220, 82), ("depth-1", 82, 152), ("haze", 152, 245), ("horizon", 245, 520)):
            sky.hull(lens.box(-400, top_r, 2100, bot_r - top_r, -300, 1), part)
        city.finish("city")
        sky.finish("sky")

    # --- The pavement's props: the hotspot `hit_board`, and the rest. --------------------------

    def board(self) -> None:
        """Handcrafted wooden pub A-board (`hit_board`): TONIGHT / OPEN MIC / DOWNSTAIRS 9PM."""
        lens, room = self.lens, self.room
        foot, lean = lens.depth_at(592), 0.12
        height = lens.at(918, 452, foot - lean).y
        bottom = (lens.floor(868, 592).x, lens.floor(968, 592).x)
        top = (lens.at(884, 452, foot - lean).x, lens.at(952, 452, foot - lean).x)
        tilt = math.degrees(math.atan2(lean, height))
        board = room.body()

        def on_front(u: float, v: float, out: float) -> Point:
            left = bottom[0] + (top[0] - bottom[0]) * v
            right = bottom[1] + (top[1] - bottom[1]) * v
            return (left + (right - left) * u, height * v, foot - lean * v + out)

        def on_back(u: float, v: float, out: float) -> Point:
            left = bottom[0] + (top[0] - bottom[0]) * v
            right = bottom[1] + (top[1] - bottom[1]) * v
            return (left + (right - left) * u, height * v, foot - 2 * lean + lean * v + out)

        def frame_bar(p_fn, u0: float, u1: float, v0: float, v1: float, o0: float, o1: float, part: str) -> None:
            fq = [p_fn(u0, v0, o1), p_fn(u1, v0, o1), p_fn(u1, v1, o1), p_fn(u0, v1, o1)]
            bq = [p_fn(u0, v0, o0), p_fn(u1, v0, o0), p_fn(u1, v1, o0), p_fn(u0, v1, o0)]
            add_quad_solid(board, fq, bq, part)

        frame_bar(on_front, 0.0, 0.115, 0.0, 1.0, -0.028, 0.008, "easel")
        frame_bar(on_front, 0.885, 1.0, 0.0, 1.0, -0.028, 0.008, "easel")
        frame_bar(on_front, 0.0, 1.0, 0.925, 1.0, -0.028, 0.010, "easel")
        frame_bar(on_front, 0.06, 0.94, 0.185, 0.245, -0.026, 0.008, "easel")
        frame_bar(on_front, 0.105, 0.132, 0.235, 0.935, -0.006, 0.014, "shelf")
        frame_bar(on_front, 0.868, 0.895, 0.235, 0.935, -0.006, 0.014, "shelf")
        frame_bar(on_front, 0.105, 0.895, 0.910, 0.935, -0.006, 0.014, "shelf")
        frame_bar(on_front, 0.105, 0.895, 0.235, 0.260, -0.006, 0.014, "shelf")
        frame_bar(on_front, 0.11, 0.89, 0.24, 0.93, -0.018, 0.006, "board")
        frame_bar(on_front, 0.11, 0.89, 0.215, 0.245, 0.006, 0.036, "easel")
        add_tube(board, [on_front(0.68, 0.246, 0.022), on_front(0.81, 0.246, 0.022)], 0.0065, "chalk", sides=5, smooth=True)

        frame_bar(on_back, 0.0, 0.105, 0.0, 1.0, -0.026, 0.004, "easel")
        frame_bar(on_back, 0.895, 1.0, 0.0, 1.0, -0.026, 0.004, "easel")
        frame_bar(on_back, 0.06, 0.94, 0.925, 1.0, -0.026, 0.004, "easel")
        frame_bar(on_back, 0.08, 0.92, 0.26, 0.32, -0.022, 0.002, "easel")
        for u_h in (0.18, 0.82):
            hc = on_front(u_h, 0.995, -0.010)
            add_box(board, (hc[0] - 0.022, hc[1] - 0.008, hc[2] - 0.016), (hc[0] + 0.022, hc[1] + 0.012, hc[2] + 0.014), "brass")
        for u_s in (0.04, 0.96):
            p_f = on_front(u_s, 0.38, -0.014)
            p_b = on_back(u_s, 0.38, -0.010)
            mid = ((p_f[0] + p_b[0]) / 2, (p_f[1] + p_b[1]) / 2 - 0.02, (p_f[2] + p_b[2]) / 2)
            add_tube(board, [p_f, mid, p_b], 0.0045, "brass", sides=4, smooth=True)

        metres = self.lens.metres(foot)

        def at_row(row: float, u: float = 0.5, out: float = 0.010) -> Point:
            return on_front(u, (592 - row) / (592 - 452), out)

        signs = [
            room.sign(name, text, part, size * metres, at_row(row), (-tilt, 0, 0), spacing)
            for name, text, part, size, row, spacing in (
                ("board-tonight", "TONIGHT", "chalk", 12.6, 476, 1.25),
                ("board-open-mic", "OPEN MIC", "sign-gold", 11.6, 502, 1.15),
                ("board-downstairs", "DOWNSTAIRS 9PM", "chalk", 8.0, 526, 1.08),
            )
        ]
        add_tube(board, [at_row(489, 0.24, 0.009), at_row(489, 0.76, 0.009)], 0.003, "small-print", sides=4, smooth=True)
        add_tube(board, [at_row(537, 0.5, 0.010), at_row(549, 0.5, 0.010)], 0.0045, "chalk", sides=4, smooth=True)
        add_tube(board, [at_row(545, 0.44, 0.010), at_row(553, 0.5, 0.011), at_row(545, 0.56, 0.010)], 0.0045, "chalk", sides=4, smooth=True)
        room.hotspot("board", board.finish("board"), *signs)

    def signpost(
        self, name: str, node: str, x_px: float, text: str, band: str, pointing: int
    ) -> None:
        """Sculpted Victorian street wayfinding bollard (`hit_<node>`), matching the exact
        screen bounds of `room.signpost` at (x_px, 384, 56x160 px)."""
        lens = self.lens
        front = lens.depth_at(544)
        back = front - 0.14
        x0 = lens.at(x_px, 384, front).x
        x1 = lens.at(x_px + 56, 384, front).x
        top_y = lens.at(x_px, 384, front).y
        cx = (x0 + x1) / 2
        cz = (front + back) / 2
        w = x1 - x0

        post = self.room.body()
        add_box(post, (x0 - 0.010, 0.0, back - 0.010), (x1 + 0.010, 0.11, front + 0.010), "door-step", bevel=0.009)
        add_box(post, (x0 - 0.004, 0.11, back - 0.004), (x1 + 0.004, 0.18, front + 0.004), "door-surround", bevel=0.006)
        cap_y = top_y - 0.055
        add_box(post, (x0 + 0.008, 0.18, back + 0.006), (x1 - 0.008, cap_y, front - 0.004), "fascia", bevel=0.008)

        band_y0 = lens.at(x_px, 428, front).y
        band_y1 = lens.at(x_px, 392, front).y
        add_box(post, (x0 + w * 0.22, 0.25, front - 0.006), (x1 - w * 0.22, band_y0 - 0.06, front + 0.006), "shopfront-trim")
        add_box(post, (cx - 0.008, 0.30, front + 0.004), (cx + 0.008, band_y0 - 0.11, front + 0.010), "brass")
        add_box(post, (x0 - 0.004, band_y0 - 0.036, back - 0.002), (x1 + 0.004, band_y0 - 0.010, front + 0.008), "shopfront-trim")

        px0 = lens.at(x_px + 4, 392, front).x
        px1 = lens.at(x_px + 52, 392, front).x
        add_box(post, (px0 - 0.008, band_y0 - 0.008, front - 0.004), (px1 + 0.008, band_y1 + 0.008, front + 0.008), "iron")
        add_box(post, (px0, band_y0, front + 0.004), (px1, band_y1, front + 0.012), band)
        for rx in (px0 + 0.016, px1 - 0.016):
            for ry in (band_y0 + 0.016, band_y1 - 0.016):
                add_box(post, (rx - 0.005, ry - 0.005, front + 0.010), (rx + 0.005, ry + 0.005, front + 0.016), "fascia")

        add_box(post, (x0 - 0.016, cap_y, back - 0.014), (x1 + 0.016, top_y - 0.012, front + 0.016), "door-surround", bevel=0.007)
        add_quad_solid(
            post,
            [(x0 - 0.008, top_y - 0.012, front + 0.008), (x1 + 0.008, top_y - 0.012, front + 0.008), (cx + 0.035, top_y + 0.022, cz + 0.025), (cx - 0.035, top_y + 0.022, cz + 0.025)],
            [(x0 - 0.008, top_y - 0.012, back - 0.008), (x1 + 0.008, top_y - 0.012, back - 0.008), (cx + 0.035, top_y + 0.022, cz - 0.025), (cx - 0.035, top_y + 0.022, cz - 0.025)],
            "shopfront-trim",
        )
        add_lathe(
            post,
            (cx, top_y + 0.020, cz),
            [(0.0, 0.0), (0.024, 0.0), (0.016, 0.010), (0.026, 0.026), (0.020, 0.042), (0.0, 0.048)],
            "brass",
            sides=8,
            smooth=True,
        )

        # Balanced font sizing so both "HIGH ST" and "COACHES" have clean gold plaque padding
        font_size = 10.2 if len(text) >= 7 else 11.2
        font_spacing = 1.06 if len(text) >= 7 else 1.18
        lettering = self.room.sign(
            f"{node}-sign",
            text,
            "fascia",
            font_size * lens.metres(front),
            tuple(lens.at(x_px + 28, 405, front + 0.014)),
            spacing=font_spacing,
        )
        ends = (lens.at(x_px + 13, 419, front + 0.014), lens.at(x_px + 43, 419, front + 0.014))
        tip, tail = ends if pointing < 0 else ends[::-1]
        add_tube(post, [(tip.x - pointing * 0.018, tip.y, tip.z), (tail.x, tail.y, tail.z)], 0.006, "fascia", sides=5, smooth=True)
        add_quad_solid(
            post,
            [
                (tip.x, tip.y, tip.z + 0.004),
                (tip.x - pointing * 0.034, tip.y + 0.022, tip.z + 0.004),
                (tip.x - pointing * 0.024, tip.y, tip.z + 0.004),
                (tip.x - pointing * 0.034, tip.y - 0.022, tip.z + 0.004),
            ],
            [
                (tip.x, tip.y, tip.z - 0.004),
                (tip.x - pointing * 0.034, tip.y + 0.022, tip.z - 0.004),
                (tip.x - pointing * 0.024, tip.y, tip.z - 0.004),
                (tip.x - pointing * 0.034, tip.y - 0.022, tip.z - 0.004),
            ],
            "fascia",
        )
        self.room.hotspot(node, post.finish(name), lettering)

    def holding_pen(self) -> None:
        """Ornate Victorian wrought-iron basement railings around the steps down to The Holding
        Pen, with stone coping kerb, stepped stairwell treads, urn corner newels, decorative
        ring frieze, spearhead balusters, and unobstructed hanging venue plaque."""
        lens, room, body = self.lens, self.room, self.pen_body
        front = lens.depth_at(536)
        x0, x1 = lens.floor(986, 536).x, lens.floor(1154, 536).x
        height = 0.80

        body.plate([(x0, 0.003, front), (x1, 0.003, front), (x1, 0.003, self.wall), (x0, 0.003, self.wall)], "stairwell", UP)
        for k in range(3):
            z_step = front - 0.08 - k * 0.14
            add_box(body, (x0 + 0.06, 0.004, z_step - 0.05), (x1 - 0.06, 0.020 + 0.008 * k, z_step), "road")
        add_box(body, (x0 + 0.10, 0.004, self.wall + 0.02), (x1 - 0.10, 0.048, self.wall + 0.11), "lamp-amber")

        kerb_h = 0.075
        add_box(body, (x0 - 0.035, 0.0, front - 0.048), (x1 + 0.035, kerb_h, front + 0.022), "door-step", bevel=0.009)
        for sx in (x0, x1):
            add_box(body, (sx - 0.032, 0.0, self.wall), (sx + 0.032, kerb_h, front + 0.015), "door-step")

        for nx in (x0, x1):
            for nz in (front - 0.012, self.wall + 0.04):
                add_box(body, (nx - 0.026, kerb_h - 0.01, nz - 0.026), (nx + 0.026, kerb_h + 0.08, nz + 0.026), "lamp-post")
                add_tube(body, [(nx, kerb_h + 0.06, nz), (nx, height + 0.04, nz)], [0.022, 0.020], "iron", sides=6, smooth=True)
                add_lathe(
                    body,
                    (nx, height + 0.04, nz),
                    [(0.0, 0.0), (0.028, 0.0), (0.018, 0.020), (0.034, 0.055), (0.028, 0.085), (0.012, 0.102), (0.0, 0.118)],
                    "iron",
                    sides=7,
                    smooth=True,
                )

        for y, th in ((kerb_h + 0.035, 0.016), (height - 0.095, 0.014), (height, 0.024)):
            add_box(body, (x0, y - th / 2, front - 0.026), (x1, y + th / 2, front + 0.002), "iron")
            for sx in (x0, x1):
                add_box(body, (sx - 0.014, y - th / 2, self.wall), (sx + 0.014, y + th / 2, front), "iron")

        bars = 13
        for k in range(1, bars - 1):
            bx = x0 + (x1 - x0) * k / (bars - 1)
            add_tube(body, [(bx, kerb_h, front - 0.012), (bx, height + 0.01, front - 0.012)], 0.0085, "iron", sides=5, smooth=True)
            add_lathe(
                body,
                (bx, height + 0.01, front - 0.012),
                [(0.0, 0.0), (0.015, 0.008), (0.009, 0.018), (0.020, 0.036), (0.0, 0.082)],
                "iron",
                sides=5,
                smooth=True,
            )
        frieze_y = height - 0.048
        ring_r = 0.034
        for k in range(bars - 1):
            rx = x0 + (x1 - x0) * (k + 0.5) / (bars - 1)
            r_pts = [(rx + ring_r * math.cos(a), frieze_y + ring_r * math.sin(a), front - 0.012) for a in (2 * math.pi * i / 8 for i in range(9))]
            add_tube(body, r_pts, 0.0055, "iron", sides=4, smooth=True)

        for sx in (x0, x1):
            for k in range(1, 4):
                bz = front + (self.wall - front) * k / 4
                add_tube(body, [(sx, kerb_h, bz), (sx, height + 0.01, bz)], 0.008, "iron", sides=5, smooth=True)
                add_lathe(body, (sx, height + 0.01, bz), [(0.0, 0.0), (0.014, 0.012), (0.018, 0.032), (0.0, 0.072)], "iron", sides=5, smooth=True)

        hang_x = (x0 + x1) / 2 - 0.085
        hang_y = lens.at(1062, 492, front + 0.01).y
        hang = (hang_x, hang_y, front + 0.010)
        tilt = 2.0
        sw, sh = 0.345, 0.148
        for sx_off in (-0.24, 0.24):
            p_bot = rotated_point((sx_off, sh - 0.01, 0.006), tilt, hang)
            add_tube(body, [p_bot, (p_bot[0], height, front - 0.008)], 0.006, "iron", sides=4, smooth=True)
        add_rotated_box(body, (-sw, -sh, -0.006), (sw, sh, 0.012), tilt, hang, "board")
        for bx0, bx1, by0, by1 in (
            (-sw + 0.014, sw - 0.014, sh - 0.022, sh - 0.012),
            (-sw + 0.014, sw - 0.014, -sh + 0.012, -sh + 0.022),
            (-sw + 0.014, -sw + 0.024, -sh + 0.012, sh - 0.012),
            (sw - 0.024, sw - 0.014, -sh + 0.012, sh - 0.012),
        ):
            add_rotated_box(body, (bx0, by0, 0.010), (bx1, by1, 0.017), tilt, hang, "sign-gold")
        for rx in (-sw + 0.036, sw - 0.036):
            for ry in (-sh + 0.032, sh - 0.032):
                add_rotated_box(body, (rx - 0.006, ry - 0.006, 0.011), (rx + 0.006, ry + 0.006, 0.018), tilt, hang, "brass")

        metres = self.lens.metres(front)
        for name, text, part, size, y_off, spacing in (
            ("pen-name", "THE HOLDING PEN", "sign-gold", 11.2, 0.032, 1.12),
            ("pen-below", "LIVE MUSIC BELOW", "small-print", 5.6, -0.072, 1.45),
        ):
            at = rotated_point((0, y_off, 0.018), tilt, hang)
            room.sign(name, text, part, size * metres, at, turn=(0, 0, tilt), spacing=spacing)

    def lamp_post(self) -> None:
        """Hero foreground Victorian cast-iron street lamp: stepped fluted pedestal, gently curved
        column, ladder rest bar, wrapped gig posters, scrolled cradle, framed glowing gas lantern,
        tiered pagoda hood, and a sculpted crow perched proudly on top."""
        body = self.lamp_body
        foot = self.lens.floor(1215, 607)
        x, z = foot.x, foot.z

        add_lathe(
            body,
            (x, 0.0, z),
            [
                (0.0, 0.0),
                (0.115, 0.0),
                (0.115, 0.095),
                (0.102, 0.130),
                (0.092, 0.180),
                (0.084, 0.430),
                (0.090, 0.465),
                (0.076, 0.505),
                (0.068, 0.545),
                (0.056, 0.590),
                (0.050, 0.630),
                (0.0, 0.630),
            ],
            "lamp-post",
            sides=12,
            smooth=True,
        )
        add_box(body, (x - 0.105, 0.0, z - 0.105), (x + 0.105, 0.075, z + 0.105), "iron", bevel=0.010)

        def pole_x(y: float) -> float:
            t = max(0.0, min(1.0, (y - 0.60) / 2.14))
            return x - 0.026 * math.sin(math.pi * t) + 0.018 * math.sin(2 * math.pi * t)

        shaft_ys = [0.60, 0.95, 1.35, 1.75, 2.15, 2.50, 2.74]
        add_tube(body, [(pole_x(py), py, z) for py in shaft_ys], [0.050, 0.044, 0.040, 0.037, 0.034, 0.032, 0.034], "lamp-post", sides=10, smooth=True)

        for cy, cr in ((1.15, 0.052), (2.46, 0.048), (2.72, 0.058)):
            add_lathe(body, (pole_x(cy), cy, z), [(0.0, -0.022), (cr * 0.78, -0.020), (cr, 0.0), (cr * 0.78, 0.020), (0.0, 0.022)], "lamp-post", sides=8, smooth=True)

        ly = 2.48
        lx = pole_x(ly)
        add_tube(body, [(lx - 0.21, ly, z), (lx + 0.21, ly, z)], 0.012, "lamp-post", sides=6, smooth=True)
        for sx_bar in (-0.215, 0.215):
            add_ellipsoid(body, (lx + sx_bar, ly, z), (0.020, 0.020, 0.020), "lamp-post", sides=7, rings_n=4)

        def wrapped_poster(y0: float, y1: float, radius: float, span_deg: float, tilt_deg: float, part: str) -> None:
            ym = (y0 + y1) / 2
            cx_p = pole_x(ym)
            segs = 6
            rings: list[list[Point]] = []
            for py in (y0, y1):
                dx_tilt = (py - ym) * math.tan(math.radians(tilt_deg))
                ring_o, ring_i = [], []
                for k in range(segs + 1):
                    a = math.radians(-span_deg / 2 + span_deg * k / segs)
                    ring_o.append((cx_p + dx_tilt + (radius + 0.006) * math.sin(a), py, z + (radius + 0.006) * math.cos(a)))
                    ring_i.append((cx_p + dx_tilt + (radius - 0.002) * math.sin(a), py, z + (radius - 0.002) * math.cos(a)))
                rings.append(ring_o + list(reversed(ring_i)))
            add_loft(body, rings, part, smooth=False)

        wrapped_poster(1.60, 1.84, 0.042, 130, -5, "poster-red")
        wrapped_poster(1.74, 1.78, 0.046, 85, -5, "flyer-paper")
        wrapped_poster(1.40, 1.54, 0.044, 115, 4, "flyer-paper")
        wrapped_poster(1.48, 1.505, 0.047, 75, 4, "ink")

        lantern = 2.76
        top_x = pole_x(2.74)
        for a_deg in (45, 135, 225, 315):
            a = math.radians(a_deg)
            ca, sa = math.cos(a), math.sin(a)
            add_tube(
                body,
                [(top_x + 0.032 * ca, lantern - 0.14, z + 0.032 * sa), (top_x + 0.088 * ca, lantern - 0.07, z + 0.088 * sa), (top_x + 0.112 * ca, lantern + 0.01, z + 0.112 * sa)],
                0.008,
                "lamp-post",
                sides=5,
                smooth=True,
            )

        r_bot, r_top, l_h = 0.095, 0.142, 0.31
        add_box(body, (top_x - r_bot, lantern - 0.025, z - r_bot), (top_x + r_bot, lantern + 0.020, z + r_bot), "lamp-post", bevel=0.007)
        add_box(body, (top_x - r_top - 0.012, lantern + l_h - 0.018, z - r_top - 0.012), (top_x + r_top + 0.012, lantern + l_h + 0.024, z + r_top + 0.012), "lamp-post", bevel=0.007)

        g_bot, g_top = r_bot * 0.84, r_top * 0.86
        glass_r0 = [(top_x + dx, lantern + 0.018, z + dz) for dx, dz in square(g_bot)]
        glass_r1 = [(top_x + dx, lantern + l_h - 0.012, z + dz) for dx, dz in square(g_top)]
        add_loft(body, [glass_r0, glass_r1], "bulbs", smooth=False)
        add_lathe(body, (top_x, lantern + 0.02, z), [(0.0, 0.0), (0.026, 0.0), (0.016, 0.09), (0.042, 0.16), (0.036, 0.22), (0.0, 0.24)], "window-glow", sides=7, smooth=True)

        for sx_c, sz_c in square(1.0):
            add_tube(
                body,
                [(top_x + sx_c * r_bot * 0.96, lantern + 0.005, z + sz_c * r_bot * 0.96), (top_x + sx_c * r_top * 0.98, lantern + l_h + 0.005, z + sz_c * r_top * 0.98)],
                [0.011, 0.013],
                "lamp-post",
                sides=5,
                smooth=False,
            )

        hood_y = lantern + l_h + 0.020
        h_r0 = [(top_x + dx, hood_y, z + dz) for dx, dz in square(r_top + 0.045)]
        h_r1 = [(top_x + dx, hood_y + 0.038, z + dz) for dx, dz in square(r_top + 0.022)]
        h_r2 = [(top_x + dx, hood_y + 0.135, z + dz) for dx, dz in square(0.052)]
        add_loft(body, [h_r0, h_r1, h_r2], "lamp-post", smooth=False)
        add_lathe(
            body,
            (top_x, hood_y + 0.132, z),
            [(0.0, 0.0), (0.058, 0.0), (0.042, 0.022), (0.055, 0.038), (0.020, 0.058), (0.008, 0.095), (0.0, 0.115)],
            "lamp-post",
            sides=8,
            smooth=True,
        )
        crow(body, (top_x, hood_y + 0.165, z), 0.28, -1, "iron")


# --- Shapes. -------------------------------------------------------------------------------------


def xz(p) -> tuple[float, float]:
    return (p[0], p[2])


def level(p, y: float):
    return (p[0], y, p[2])


def square(r: float):
    return ((r, r), (-r, r), (-r, -r), (r, -r))


def rotated_point(p, degrees, origin):
    """`p` turned `degrees` about +Z, then moved to `origin`."""
    a = math.radians(degrees)
    x, y, z = p
    return (
        origin[0] + x * math.cos(a) - y * math.sin(a),
        origin[1] + x * math.sin(a) + y * math.cos(a),
        origin[2] + z,
    )


def bulb(body: Body, at: Point, radius: float) -> None:
    """A smooth lathed glass festoon bulb hanging from a tiny dark iron socket."""
    x, y, z = at
    r = radius
    add_lathe(body, (x, y + r * 0.82, z), [(0.0, r * 0.52), (r * 0.36, r * 0.48), (r * 0.42, 0.0), (0.0, 0.0)], "iron", sides=5, smooth=True)
    add_lathe(
        body,
        (x, y, z),
        [(0.0, r * 0.85), (r * 0.48, r * 0.62), (r * 0.96, 0.0), (r * 0.82, -r * 0.75), (r * 0.36, -r * 1.26), (0.0, -r * 1.38)],
        "bulbs",
        sides=7,
        smooth=True,
    )


def crow(
    body: Body, at: Point, size: float, facing: int, part: str, *, flat_z: float = 1.0, detail: bool = True
) -> None:
    """A smoothly sculpted perched crow silhouette: proud avian chest, tapered rump, curved head
    with windswept crest, sharp crow beak, folded wings, fanned tail feathers, and legs."""
    x, y, z = at
    s, f = size, facing
    ts = 7 if detail else 5
    rn = 5 if detail else 4

    def p(dx: float, dy: float, dz: float = 0.0) -> Point:
        return (x + f * dx * s, y + dy * s, z + dz * s * flat_z)

    add_tube(
        body,
        [p(-0.28, 0.14), p(-0.14, 0.22), p(0.04, 0.27), p(0.18, 0.32), p(0.24, 0.40)],
        [0.055 * s, 0.125 * s, 0.155 * s, 0.130 * s, 0.088 * s],
        part,
        sides=ts,
        smooth=True,
    )
    add_ellipsoid(body, p(0.26, 0.47), (0.115 * s, 0.105 * s, 0.088 * s * flat_z), part, sides=ts, rings_n=rn)
    add_tube(body, [p(0.22, 0.54), p(0.12, 0.63)], [0.025 * s, 0.005 * s], part, sides=4, smooth=True)
    add_tube(body, [p(0.32, 0.47), p(0.46, 0.455), p(0.59, 0.405)], [0.052 * s, 0.030 * s, 0.005 * s], part, sides=6, smooth=True)
    add_tube(body, [p(-0.22, 0.16), p(-0.42, 0.09), p(-0.62, 0.01)], [0.068 * s, 0.055 * s, 0.018 * s], part, sides=5, smooth=True)
    if detail:
        for wz in (-0.075, 0.075):
            add_ellipsoid(body, p(-0.04, 0.24, wz), (0.18 * s, 0.085 * s, 0.042 * s * flat_z), part, sides=6, rings_n=4, turn_z=-18 * f)
    for dz in (-0.045, 0.045):
        add_tube(body, [p(0.02, 0.14, dz), p(0.05, 0.0, dz)], 0.016 * s, part, sides=4, smooth=True)


main()
