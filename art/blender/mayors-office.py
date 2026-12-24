"""The Mayor's office, reached via the map (#364), where the Mayor makes the cat a guitar string from her
mane. docs/design/rooms/mayors-office.svg is the layout: the green door out on the left, panelled
walls, a gilt portrait of the Mayor, a long wooden desk, and a red flag on its pole. story/CANON.md
(Places) places it as a civic, slightly pompous office whose Mayor champions Punland's arts.

    blender -b --factory-startup --python art/blender/mayors-office.py -- \\
        --out frontend/public/models/scenes/mayors-office.glb \\
        [--previews docs/screenshots/blender/mayors-office]

Built from scratch every run, in glTF axes, metres, aligned to the reference art's scene pixels
through `cam_main` (lib/scene.py).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

# Palette from docs/design/STYLE.md, frontend/src/presentation/theme.ts,
# docs/design/rooms/mayors-office.svg, and art/blender/mayor.py.
COLOURS = {
    # Floor & architectural woodwork
    "boards": "#4A3A30",
    "boards-alt": "#524035",
    "board-seams": "#3A2E26",
    "wainscot": "#4A3A30",
    "wainscot-panel": "#3A2E26",
    "wainscot-raised": "#584437",
    "rail": "#6E4628",
    "skirting": "#3A2E26",
    "cornice": "#2A1C1A",
    "cornice-mid": "#4A3A30",
    # Walls & plaster mouldings
    "wall": "#96805F",
    "wall-panel": "#8A7558",
    "pilaster": "#7E6B50",
    "pilaster-flute": "#6E5D46",
    # Metals & warm interior light
    "gilt": "#E3C58A",
    "brass": "#C9A86A",
    "lamp-amber": "#C99A54",
    "window-glow": "#E8B566",
    "bulb": "#FFE3A0",
    # Door, leather & greenery
    "door-frame": "#2A1C1A",
    "green-door": "#2F4A36",
    "door-panel": "#23382F",
    "door-raised": "#385640",
    "leather": "#2F4A36",
    "lamp-shade": "#3E5E44",
    "leaf": "#3E5E44",
    "leaf-dark": "#2F4A36",
    "pot": "#6E4038",
    # Portrait, charter & desk/chair/flag
    "canvas": "#2E3A52",
    "coat": "#6E4038",
    "muzzle": "#5A332D",
    "mane": "#E3C58A",
    "mane-lock": "#C99A54",
    "sash": "#C8483B",
    "eyes": "#2F2D35",
    "paper": "#D9CDB4",
    "paper-warm": "#E8E4DC",
    "ink": "#2A1C1A",
    "seal": "#C8483B",
    "desk": "#8A5A34",
    "desk-top": "#6E4628",
    "desk-dark": "#4A3A30",
    "plinth": "#2A1C1A",
    "plaque": "#2A1C1A",
    "chair": "#6E4628",
    "velvet": "#C8483B",
    "velvet-deep": "#8E342D",
    "flag": "#C8483B",
    "flagpole": "#2F2D35",
    # Woven rug
    "rug": "#5A332D",
    "rug-border": "#6E4038",
    "rug-accent": "#2E3A52",
    # Dusk window & city skyline (STYLE.md)
    "dusk": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "skyline": "#4A4A5E",
    "skyline-far": "#6E6A82",
    # Books on bookcase & console
    "book-teal": "#5FA39A",
    "book-violet": "#8A7FA8",
    "book-blue": "#2E3A52",
    "book-red": "#C8483B",
    "book-green": "#3E5E44",
    "book-ochre": "#C99A54",
}

#: Room horizontal span in metres at back wall, where its side walls stand: more than MARGIN (3 m)
#: past the camera's edges (+/-5.16 m; lib/scene.py, Room.sides()), so the left wall's shadow
#: under the key light falls short of the view.
WALL_LEFT, WALL_RIGHT = -8.6, 8.6
#: Top of the back wall in metres (above visible ceiling cornice at ~3.75m). No ceiling mesh:
#: the renderer's key light shines from above-left, so a ceiling would shadow the whole room.
WALL_TOP = 4.65
#: Wainscot chair rail height in metres (reference art row 354).
RAIL_Y = 1.01
#: Cornice band base height in metres (near top of view, ~row 16).
CORNICE_Y = 3.63
#: Door opening in reference art pixels (kept locked for hit_door bounds).
DOOR_PX = (60, 150, 160, 330)
#: Portrait frame pixel rect on the back wall.
PORTRAIT = (560, 90, 160, 200)
#: Framed charter pixel rect on the back wall.
CHARTER = (337, 168, 120, 112)
#: Desk geometry constants (front row keeps walkable floor clear; tall standing desk at 1.15m).
DESK, DESK_ROW, DESK_DEPTH, DESK_HEIGHT = (420, 860), 518, 0.72, 1.15
#: The visitor's chair in front of the desk, facing it (x, z of its middle on the floor): left of
#: the nameplate, at the back of the walkable floor, clear of the ways to the door and the Mayor.
VISITOR = (-0.6, -1.8)
#: Flagpole column and offset from back wall.
POLE, POLE_OUT, FLAG = 1094, 0.30, (1000, 120, 90, 140)
#: Pilaster world-X positions framing the architectural bays symmetrically around x = 0.
PILASTER_XS = (-5.02, -3.14, -1.04, 1.04, 3.88, 5.26)
#: Tall arched Victorian dusk window opening on the back wall (world metres), cleanly separated
#: from Pilaster 3 on the left and The Mayor's standing silhouette on the right.
WIN_X0, WIN_X1 = 1.33, 2.19
WIN_Y0, WIN_SPRING = 1.14, 2.70
WIN_RAD = (WIN_X1 - WIN_X0) / 2.0  # 0.43m -> arch crown at 3.13m


# ---------------------------------------------------------------------------
# Reusable BMesh sculpting primitives (writing cleanly into lib.build.Body)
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
    recalc_normals: bool = True,
) -> list[bmesh.types.BMFace]:
    flist = [f for f in faces if f.is_valid]
    slot = _ensure_slot(body, part)
    for f in flist:
        f.material_index = slot
        f.smooth = smooth
    if recalc_normals and flist:
        bmesh.ops.recalc_face_normals(body.bm, faces=flist)
    return flist


def add_bevel_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.012,
    segs: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned solid box with chamfered/beveled edges in glTF coords."""
    x0, y0, z0 = low
    x1, y1, z1 = high
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    if z0 > z1:
        z0, z1 = z1, z0
    bm = body.bm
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
    vs = [bm.verts.new(blender(p)) for p in corners]
    quads = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (2, 3, 7, 6),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
    ]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    _paint_faces(body, faces, part, smooth=smooth, recalc_normals=True)

    max_b = min(x1 - x0, y1 - y0, z1 - z0) * 0.42
    b = min(bevel, max_b)
    if b > 1e-4:
        edges = list({e for f in faces for e in f.edges})
        ret = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=b,
            offset_type="OFFSET",
            segments=segs,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        # Bevel replaces the 6 original faces with shrunken ones linked to ret["verts"]
        all_box_faces = {f for v in ret["verts"] if v.is_valid for f in v.link_faces if f.is_valid}
        all_box_faces |= {f for f in ret["faces"] if f.is_valid}
        faces = list(all_box_faces)
        return _paint_faces(body, faces, part, smooth=smooth, recalc_normals=True)

    return faces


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
    flat_caps: bool = False,
) -> list[bmesh.types.BMFace]:
    """Lofts a watertight tube through equal-length 3D rings."""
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
        if pole_start is None and flat_caps:
            try:
                cap_faces.append(bm.faces.new(list(reversed(v_rings[0]))))
            except ValueError:
                pass
        else:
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
        if pole_end is None and flat_caps:
            try:
                cap_faces.append(bm.faces.new(list(v_rings[-1])))
            except ValueError:
                pass
        else:
            center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
            pv = bm.verts.new(blender(center))
            rn = v_rings[-1]
            for i in range(n):
                j = (i + 1) % n
                try:
                    cap_faces.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass

    all_faces = side_faces + cap_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc_normals=True)
    if flat_caps:
        for f in cap_faces:
            f.smooth = False
    return all_faces


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    profile_yr: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 16,
    smooth: bool = True,
    cap_bottom: bool = True,
    cap_top: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves a (y, radius) profile around vertical axis (cx, *, cz)."""
    rings: list[list[Point]] = []
    for y, r in profile_yr:
        rr = max(r, 1e-4)
        rings.append([
            (cx + rr * math.cos(2 * math.pi * i / sides), y, cz + rr * math.sin(2 * math.pi * i / sides))
            for i in range(sides)
        ])
    return add_loft(
        body,
        rings,
        part,
        cap_start=cap_bottom,
        cap_end=cap_top,
        smooth=smooth,
        flat_caps=True,
    )


def add_profile_extrude_x(
    body: Body,
    x0: float,
    x1: float,
    profile_yz: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Extrudes a closed 2D (y, z) moulding profile along X from x0 to x1."""
    r0 = [(x0, y, z) for y, z in profile_yz]
    r1 = [(x1, y, z) for y, z in profile_yz]
    return add_loft(body, [r0, r1], part, cap_start=True, cap_end=True, smooth=smooth, flat_caps=True)


def add_moulded_frame(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_back: float,
    profile_iz: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Sweeps a closed 2D (inward_offset, z_offset) moulding profile around a mitered rectangle."""
    bm = body.bm
    corners_xy = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    inward_dirs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    m = len(profile_iz)
    corner_rings: list[list[bmesh.types.BMVert]] = []
    for (cx, cy), (ix, iy) in zip(corners_xy, inward_dirs, strict=True):
        ring_v = [
            bm.verts.new(blender((cx + ix * d_in, cy + iy * d_in, z_back + dz)))
            for d_in, dz in profile_iz
        ]
        corner_rings.append(ring_v)

    faces: list[bmesh.types.BMFace] = []
    for c in range(4):
        r0 = corner_rings[c]
        r1 = corner_rings[(c + 1) % 4]
        for i in range(m):
            j = (i + 1) % m
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
    return _paint_faces(body, faces, part, smooth=smooth, recalc_normals=True)


def add_raised_panel(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_base: float,
    *,
    mould_w: float = 0.025,
    bevel_w: float = 0.032,
    depth_frame: float = 0.018,
    depth_recess: float = 0.004,
    depth_field: float = 0.020,
    part_frame: str,
    part_bevel: str,
    part_field: str,
) -> None:
    """Classic architectural raised fielded panel: moulded surround, recessed groove, angled bevel,
    and proud raised central field."""
    # Outer moulded frame (mitered 3D bolection profile)
    prof = [
        (0.0, 0.0),
        (0.0, depth_frame * 0.72),
        (mould_w * 0.35, depth_frame),
        (mould_w * 0.78, depth_frame),
        (mould_w, depth_recess),
        (mould_w, 0.0),
    ]
    add_moulded_frame(body, x0, x1, y0, y1, z_base, prof, part_frame, smooth=False)

    # Recessed groove backing
    ix0, ix1 = x0 + mould_w, x1 - mould_w
    iy0, iy1 = y0 + mould_w, y1 - mould_w
    if ix1 - ix0 <= 2 * bevel_w + 0.02 or iy1 - iy0 <= 2 * bevel_w + 0.02:
        return
    fx0, fx1 = ix0 + bevel_w, ix1 - bevel_w
    fy0, fy1 = iy0 + bevel_w, iy1 - bevel_w

    bm = body.bm
    z_rec = z_base + depth_recess
    z_fld = z_base + depth_field
    outer_v = [
        bm.verts.new(blender((ix0, iy0, z_rec))),
        bm.verts.new(blender((ix1, iy0, z_rec))),
        bm.verts.new(blender((ix1, iy1, z_rec))),
        bm.verts.new(blender((ix0, iy1, z_rec))),
    ]
    inner_v = [
        bm.verts.new(blender((fx0, fy0, z_fld))),
        bm.verts.new(blender((fx1, fy0, z_fld))),
        bm.verts.new(blender((fx1, fy1, z_fld))),
        bm.verts.new(blender((fx0, fy1, z_fld))),
    ]
    bevel_faces: list[bmesh.types.BMFace] = []
    for i in range(4):
        j = (i + 1) % 4
        bevel_faces.append(bm.faces.new((outer_v[i], outer_v[j], inner_v[j], inner_v[i])))
    field_face = bm.faces.new(inner_v)

    # Ensure outward +Z normals explicitly (open front relief anchored on solid backing)
    fwd = blender((0, 0, 1))
    for f in bevel_faces + [field_face]:
        f.normal_update()
        if f.normal.dot(fwd) < 0:
            f.normal_flip()
    _paint_faces(body, bevel_faces, part_bevel, smooth=False, recalc_normals=False)
    _paint_faces(body, [field_face], part_field, smooth=False, recalc_normals=False)


def add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    *,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Watertight solid shell between matching outer and inner (rows x cols) point grids."""
    bm = body.bm
    rows, cols = len(outer_grid), len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []

    for r in range(rows - 1):
        for c in range(cols - 1):
            faces.append(bm.faces.new((vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c])))
            faces.append(bm.faces.new((vi[r][c + 1], vi[r][c], vi[r + 1][c], vi[r + 1][c + 1])))

    for c in range(cols - 1):
        rim_faces.append(bm.faces.new((vo[0][c + 1], vo[0][c], vi[0][c], vi[0][c + 1])))
        rim_faces.append(bm.faces.new((vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c])))
    for r in range(rows - 1):
        rim_faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
        rim_faces.append(bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1])))

    all_faces = faces + rim_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc_normals=True)
    for f in rim_faces:
        f.smooth = False
    return all_faces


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
    """Lofts a smooth (optionally elliptical) tube along a 3D polyline using parallel transport."""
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

    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_arch_spandrel(
    body: Body,
    x0: float,
    x1: float,
    y_spring: float,
    y_top: float,
    z_front: float,
    depth: float,
    part: str,
    *,
    segs: int = 16,
) -> None:
    """Solid wall section above a semicircular arch opening between x0 and x1."""
    cx = 0.5 * (x0 + x1)
    r = 0.5 * (x1 - x0)
    bm = body.bm
    z_back = z_front - depth
    # Split arch into quad wedges radiating from the arc to the outer rectangular boundary
    for i in range(segs):
        a0 = math.pi * (1.0 - i / segs)
        a1 = math.pi * (1.0 - (i + 1) / segs)
        ix0, iy0 = cx + r * math.cos(a0), y_spring + r * math.sin(a0)
        ix1, iy1 = cx + r * math.cos(a1), y_spring + r * math.sin(a1)
        # Project outer boundary along rectangle [x0, x1] x [y_spring, y_top]
        if i < segs // 4:
            ox0 = x0
            oy0 = y_spring + (y_top - y_spring) * (i / (segs // 4))
            ox1 = x0
            oy1 = y_spring + (y_top - y_spring) * ((i + 1) / (segs // 4))
        elif i >= segs - segs // 4:
            k0 = i - (segs - segs // 4)
            k1 = k0 + 1
            ox0 = x1
            oy0 = y_top - (y_top - y_spring) * (k0 / (segs // 4))
            ox1 = x1
            oy1 = y_top - (y_top - y_spring) * (k1 / (segs // 4))
        else:
            span = segs - 2 * (segs // 4)
            t0 = (i - segs // 4) / span
            t1 = (i + 1 - segs // 4) / span
            ox0, oy0 = x0 + (x1 - x0) * t0, y_top
            ox1, oy1 = x0 + (x1 - x0) * t1, y_top

        f_pts = [(ix0, iy0, z_front), (ix1, iy1, z_front), (ox1, oy1, z_front), (ox0, oy0, z_front)]
        b_pts = [(ix0, iy0, z_back), (ix1, iy1, z_back), (ox1, oy1, z_back), (ox0, oy0, z_back)]
        vf = [bm.verts.new(blender(p)) for p in f_pts]
        vb = [bm.verts.new(blender(p)) for p in b_pts]
        faces = [
            bm.faces.new((vf[0], vf[1], vf[2], vf[3])),
            bm.faces.new((vb[3], vb[2], vb[1], vb[0])),
            bm.faces.new((vf[0], vb[0], vb[1], vf[1])),  # arch soffit reveal!
            bm.faces.new((vf[2], vb[2], vb[3], vf[3])),
            bm.faces.new((vf[3], vb[3], vb[0], vf[0])),
            bm.faces.new((vf[1], vb[1], vb[2], vf[2])),
        ]
        _paint_faces(body, faces, part, smooth=False, recalc_normals=True)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("mayors-office", COLOURS)
    office = MayorsOffice(room)
    office.ground()
    office.walls()
    office.shell()
    office.window()
    office.outside()
    office.door()
    office.sconces()
    office.portrait()
    office.charter()
    office.desk()
    office.flag()
    office.console()
    office.bookcase()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class MayorsOffice:
    """The Mayor's office: each architectural zone and set piece is finished as its own tightly
    bounded mesh so Three.js raycasting (picking and shadow-map fitting) skips unrelated geometry."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: The back wall's face, where the floor meets it in the reference art (row 480).
        self.wall = self.lens.depth_at(480)
        self.body = room.body()
        # Door world bounds derived cleanly from DOOR_PX at wall depth (plumb 3D metres, tight
        # match to original hit_door screen bounds [60..222] x [150..480]).
        dx, dy, dw, _dh = DOOR_PX
        self.door_x0 = self.lens.at(dx, 240, self.wall).x
        self.door_x1 = self.lens.at(dx + dw, 480, self.wall).x
        self.door_h = self.lens.at(dx, dy, self.wall).y

    def _begin(self) -> Body:
        """Start a fresh tightly-bounded mesh body for one set piece."""
        self.body = self.room.body()
        return self.body

    def wx(self, px: float) -> float:
        return self.lens.at(px, 480, self.wall).x

    def wy(self, py: float) -> float:
        return self.lens.at(640, py, self.wall).y

    # --- The floor and woven civic rug. ---------------------------------------------------------

    def ground(self) -> None:
        """`floor` at y = 0, oak floorboards with subtle plank tone bands & seams, and a woven
        civic rug with geometric borders and fringe in front of the desk."""
        room, wall = self.room, self.wall
        room.floor([(-14, wall), (14, wall), (14, FRONT), (-14, FRONT)], "boards")
        boards = self._begin()
        fz = room.front
        boards.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, fz), (-14, 0, fz)], "boards", UP)

        # Subtle alternating plank tone variation before seams
        z, row = wall, 0
        while z < fz:
            z_next = min(z + 0.62, fz)
            if row % 2 == 1:
                boards.plate(
                    [(-14, 0.001, z), (14, 0.001, z), (14, 0.001, z_next), (-14, 0.001, z_next)],
                    "boards-alt",
                    UP,
                )
            # Extend plank seams all the way to the front wall (room.seams stops at z = 3)
            if z >= 3.0:
                boards.plate(
                    [(-14, 0.002, z), (14, 0.002, z), (14, 0.002, z + 0.02), (-14, 0.002, z + 0.02)],
                    "board-seams",
                    UP,
                )
                for x in range(-12 + 2 * (row % 2), 13, 4):
                    joint = x + (0.8 * row) % 1.7
                    boards.plate(
                        [(joint, 0.002, z - 0.62), (joint + 0.02, 0.002, z - 0.62), (joint + 0.02, 0.002, z), (joint, 0.002, z)],
                        "board-seams",
                        UP,
                    )
            z += 0.64
            row += 1
        room.seams(boards, wall, "board-seams")
        boards.finish("boards")

        # Patterned civic rug before the desk (kept ultra-thin y <= 0.0088 so characters walk cleanly)
        rug = self._begin()
        cx = self.desk_centre()
        back = self.lens.depth_at(DESK_ROW) + 0.08
        front = self.lens.depth_at(562)
        hw = 2.18

        def rug_rect(x0: float, x1: float, z0: float, z1: float, y: float, part: str) -> None:
            rug.plate([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], part, UP)

        # Layered woven rug borders: dark binding, gold outer trim, navy border, brick field, gilt pinline, deep centre
        layers = [
            (0.00, 0.0032, "cornice"),
            (0.025, 0.0040, "gilt"),
            (0.085, 0.0048, "rug-accent"),
            (0.155, 0.0056, "gilt"),
            (0.185, 0.0064, "rug-border"),
            (0.285, 0.0072, "rug"),
        ]
        for inset, y, part in layers:
            rug_rect(cx - hw + inset, cx + hw - inset, back + inset, front - inset, y, part)

        # Subtle woven corner blocks in gold + central woven civic diamond medallion
        for sx in (-1, 1):
            for sz_val in (back + 0.12, front - 0.12):
                bx = cx + sx * (hw - 0.12)
                rug_rect(bx - 0.045, bx + 0.045, sz_val - 0.04, sz_val + 0.04, 0.0076, "gilt")
        cz = 0.5 * (back + front)
        for rx_d, rz_d, y_d, part_d in (
            (0.46, 0.21, 0.0076, "gilt"),
            (0.41, 0.18, 0.0080, "rug-accent"),
            (0.24, 0.10, 0.0084, "gilt"),
            (0.18, 0.075, 0.0088, "rug-border"),
        ):
            rug.plate(
                [(cx, y_d, cz - rz_d), (cx + rx_d, y_d, cz), (cx, y_d, cz + rz_d), (cx - rx_d, y_d, cz)],
                part_d,
                UP,
            )

        # Sculpted tassels/fringe along both short ends of the rug
        fringe_count = 16
        for side in (-1, 1):
            edge_x = cx + side * hw
            outer_x = edge_x + side * 0.075
            for i in range(fringe_count):
                t = (i + 0.5) / fringe_count
                fz = back + 0.03 + (front - back - 0.06) * t
                x0, x1 = (edge_x, outer_x) if side > 0 else (outer_x, edge_x)
                rug_rect(x0, x1, fz - 0.011, fz + 0.011, 0.0036, "paper")
        rug.finish("rug")

    # --- Architectural walls, crown cornice, fluted pilasters, wainscoting & boiserie. ----------

    def shell(self) -> None:
        """The rest of the closed set (#232): the side walls at WALL_LEFT and WALL_RIGHT and the
        dressed front wall behind the camera, in plaster, with the floor carried to them; still no
        ceiling over the room (WALL_TOP) so the key light illuminates cleanly. The right wall,
        which the close-up on the Mayor looks at, gets wainscot, cornice, outer-office door,
        detailed framed civic art, campaign poster and brass sconces; the front wall gets matching
        pilasters, fielded wainscot, a civic plaque and a tufted waiting bench for reverse.png."""
        room, wall = self.room, self.wall
        sides = room.sides(wall)
        if WALL_LEFT > sides[0] or WALL_RIGHT < sides[1]:
            raise ValueError(f"the side walls {WALL_LEFT}, {WALL_RIGHT} are inside {sides}")
        fz = room.front
        body = self._begin()
        room.shell(body, WALL_LEFT, WALL_RIGHT, wall, WALL_TOP, "wall", floor="boards")
        # Raise front wall and far-front side walls (z >= 2.5, shadows fall well short of walkable)
        # to y = 6.6 so reverse.png shows zero sky while overview.png keeps an open look inside.
        add_bevel_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (WALL_RIGHT + 0.2, 6.6, fz + 0.2), "wall", bevel=0.0)
        add_bevel_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.5), (WALL_LEFT, 6.6, fz + 0.2), "wall", bevel=0.0)
        add_bevel_box(body, (WALL_RIGHT, WALL_TOP, 2.5), (WALL_RIGHT + 0.2, 6.6, fz + 0.2), "wall", bevel=0.0)

        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "green-door",
            "door-panel": "door-panel",
            "handle": "brass",
            "frame": "gilt",
            "picture": "paper-warm",
            "poster": "flag",
            "poster-mark": "gilt",
        }
        trim = {key: parts[key] for key in ("wainscot", "rail", "skirting")}
        room.dress(body, WALL_LEFT, wall, 1.0, trim, RAIL_Y, 0.165)
        room.dress(body, WALL_RIGHT, wall, -1.0, parts, RAIL_Y, 0.165, door=2.2, pictures=(0.6, 3.8), poster=5.2)

        # Crown cornice & frieze along left and right side walls
        for sx, inward in ((WALL_LEFT, 1.0), (WALL_RIGHT, -1.0)):
            x0, x1 = (sx, sx + 0.14) if inward > 0 else (sx - 0.14, sx)
            add_bevel_box(body, (x0, CORNICE_Y - 0.02, wall), (x1, CORNICE_Y + 0.22, fz), "cornice", bevel=0.0)
            xf0, xf1 = (sx, sx + 0.05) if inward > 0 else (sx - 0.05, sx)
            add_bevel_box(body, (xf0, CORNICE_Y - 0.13, wall), (xf1, CORNICE_Y - 0.02, fz), "cornice-mid", bevel=0.0)

        # Detailed artwork inside the right wall's two gilt frames (so closeup-mayor.png has rich
        # framed civic art instead of blank white rectangles)
        # Frame 1 at z = wall + 0.6 .. wall + 1.3 (visible right beside the Mayor in closeup-mayor.png):
        # framed dusk Town Hall skyline print with gilt title bar
        z1_0, z1_1 = wall + 0.67, wall + 1.23
        add_bevel_box(body, (WALL_RIGHT - 0.056, 1.66, z1_0), (WALL_RIGHT - 0.048, 2.24, z1_1), "canvas", bevel=0.0)
        # Horizon clay glow & layered skyline silhouettes inside Frame 1
        add_bevel_box(body, (WALL_RIGHT - 0.060, 1.68, z1_0 + 0.03), (WALL_RIGHT - 0.054, 1.84, z1_1 - 0.03), "horizon", bevel=0.0)
        for bz0, bz1, bh in ((0.06, 0.18, 0.24), (0.16, 0.34, 0.36), (0.32, 0.48, 0.28)):
            add_bevel_box(
                body,
                (WALL_RIGHT - 0.064, 1.68, z1_0 + bz0),
                (WALL_RIGHT - 0.057, 1.68 + bh, z1_0 + bz1),
                "skyline",
                bevel=0.0,
            )
        for wz, wy in ((0.21, 1.88), (0.27, 1.88), (0.24, 1.96), (0.38, 1.82)):
            add_bevel_box(
                body,
                (WALL_RIGHT - 0.067, wy, z1_0 + wz),
                (WALL_RIGHT - 0.062, wy + 0.04, z1_0 + wz + 0.03),
                "window-glow",
                bevel=0.0,
            )
        add_bevel_box(body, (WALL_RIGHT - 0.062, 1.60, z1_0 + 0.12), (WALL_RIGHT - 0.052, 1.64, z1_1 - 0.12), "gilt", bevel=0.0)

        # Frame 2 at z = wall + 3.8 .. wall + 4.5: framed proclamation with ink text bars & red wax seal
        z2_0, z2_1 = wall + 3.87, wall + 4.43
        for line_i, wy in enumerate((2.18, 2.11, 2.04, 1.97, 1.90, 1.83)):
            inset = 0.06 if line_i > 0 else 0.11
            add_bevel_box(
                body,
                (WALL_RIGHT - 0.056, wy, z2_0 + inset),
                (WALL_RIGHT - 0.050, wy + 0.018, z2_1 - inset),
                "ink" if line_i > 0 else "seal",
                bevel=0.0,
            )
        add_bevel_box(body, (WALL_RIGHT - 0.060, 1.69, z2_1 - 0.16), (WALL_RIGHT - 0.050, 1.77, z2_1 - 0.08), "seal", bevel=0.008)

        # Warm brass wall sconces on right wall flanking the frames
        for sz in (wall + 1.65, wall + 4.90):
            add_bevel_box(body, (WALL_RIGHT - 0.04, 1.90, sz - 0.05), (WALL_RIGHT, 2.10, sz + 0.05), "brass", bevel=0.008)
            add_bevel_box(body, (WALL_RIGHT - 0.16, 1.97, sz - 0.015), (WALL_RIGHT - 0.03, 2.01, sz + 0.015), "brass", bevel=0.004)
            add_lathe(body, WALL_RIGHT - 0.14, sz, [(2.01, 0.032), (2.11, 0.058), (2.18, 0.048)], "bulb", sides=10)

        # Front wall (facing -Z toward reverse.png): full wainscot, fielded panels, dado rail,
        # skirting, crown cornice + frieze + gilt bead, classical pilasters, civic plaque & bench
        add_bevel_box(body, (WALL_LEFT, 0.0, fz - 0.034), (WALL_RIGHT, RAIL_Y - 0.04, fz), "wainscot", bevel=0.0)
        add_bevel_box(body, (WALL_LEFT, RAIL_Y - 0.05, fz - 0.085), (WALL_RIGHT, RAIL_Y + 0.035, fz), "rail", bevel=0.009)
        add_bevel_box(body, (WALL_LEFT, 0.0, fz - 0.068), (WALL_RIGHT, 0.165, fz), "skirting", bevel=0.007)
        add_bevel_box(body, (WALL_LEFT, CORNICE_Y - 0.02, fz - 0.15), (WALL_RIGHT, CORNICE_Y + 0.22, fz), "cornice", bevel=0.0)
        add_bevel_box(body, (WALL_LEFT, CORNICE_Y - 0.11, fz - 0.04), (WALL_RIGHT, CORNICE_Y - 0.02, fz), "cornice-mid", bevel=0.0)
        add_bevel_box(body, (WALL_LEFT, CORNICE_Y - 0.135, fz - 0.06), (WALL_RIGHT, CORNICE_Y - 0.105, fz), "gilt", bevel=0.005)

        # Fielded wainscot panels across the front wall
        px = WALL_LEFT + 0.35
        while px + 0.72 < WALL_RIGHT - 0.25:
            px1 = px + 0.66
            add_bevel_box(body, (px, 0.21, fz - 0.048), (px1, RAIL_Y - 0.10, fz - 0.030), "wainscot-panel", bevel=0.005)
            add_bevel_box(body, (px + 0.055, 0.26, fz - 0.058), (px1 - 0.055, RAIL_Y - 0.15, fz - 0.040), "wainscot-raised", bevel=0.007)
            px = px1 + 0.14

        # Classical pilasters framing the front wall bays
        for pil_x in (-4.8, -1.85, 1.85, 4.8):
            add_bevel_box(body, (pil_x - 0.16, 0.0, fz - 0.12), (pil_x + 0.16, RAIL_Y + 0.04, fz), "wainscot-panel", bevel=0.008)
            add_bevel_box(body, (pil_x - 0.13, RAIL_Y + 0.04, fz - 0.095), (pil_x + 0.13, CORNICE_Y - 0.28, fz), "pilaster", bevel=0.006)
            add_bevel_box(body, (pil_x - 0.18, CORNICE_Y - 0.28, fz - 0.13), (pil_x + 0.18, CORNICE_Y - 0.13, fz), "gilt", bevel=0.008)

        # Central gilt-framed civic plaque on the front wall
        add_bevel_box(body, (-1.45, 1.66, fz - 0.065), (1.45, 2.58, fz), "gilt", bevel=0.012)
        add_bevel_box(body, (-1.35, 1.76, fz - 0.072), (1.35, 2.48, fz - 0.045), "canvas", bevel=0.0)
        add_bevel_box(body, (-1.05, 2.09, fz - 0.078), (1.05, 2.115, fz - 0.068), "gilt", bevel=0.0)
        room.sign("mayor-front-title", "OFFICE OF THE MAYOR", "gilt", 0.18, (0.0, 2.28, fz - 0.078), turn=(0.0, 180.0, 0.0), spacing=1.10)
        room.sign("mayor-front-sub", "PUNLAND TOWN HALL", "paper-warm", 0.115, (0.0, 1.92, fz - 0.078), turn=(0.0, 180.0, 0.0), spacing=1.12)

        # Flanking framed civic proclamations & brass sconces on the front wall
        for side_x in (-3.32, 3.32):
            add_bevel_box(body, (side_x - 0.48, 1.60, fz - 0.055), (side_x + 0.48, 2.60, fz), "gilt", bevel=0.010)
            add_bevel_box(body, (side_x - 0.40, 1.68, fz - 0.062), (side_x + 0.40, 2.52, fz - 0.040), "paper-warm", bevel=0.0)
            for li, ly in enumerate((2.38, 2.28, 2.18, 2.08, 1.98, 1.88)):
                hw = 0.24 if li == 0 else 0.30
                add_bevel_box(body, (side_x - hw, ly, fz - 0.066), (side_x + hw, ly + 0.022, fz - 0.058), "seal" if li == 0 else "ink", bevel=0.0)
            add_bevel_box(body, (side_x + 0.16, 1.74, fz - 0.068), (side_x + 0.28, 1.84, fz - 0.058), "seal", bevel=0.010)
        for sc_x in (-1.85, 1.85):
            add_bevel_box(body, (sc_x - 0.05, 1.94, fz - 0.13), (sc_x + 0.05, 2.14, fz - 0.09), "brass", bevel=0.008)
            add_lathe(body, sc_x, fz - 0.18, [(2.04, 0.035), (2.15, 0.062), (2.23, 0.052)], "bulb", sides=10)

        # Tufted crimson velvet waiting bench against the front wall (grounded cleanly at y = 0)
        bx0, bx1, bz0, bz1 = -1.65, 1.65, fz - 0.68, fz - 0.10
        add_bevel_box(body, (bx0, 0.38, bz0), (bx1, 0.46, bz1), "desk-dark", bevel=0.008)
        add_bevel_box(body, (bx0 + 0.04, 0.45, bz0 + 0.02), (bx1 - 0.04, 0.56, bz1 - 0.02), "velvet", bevel=0.020)
        add_bevel_box(body, (bx0 + 0.04, 0.54, bz1 - 0.12), (bx1 - 0.04, 0.96, bz1), "velvet-deep", bevel=0.022)
        for lx in (bx0 + 0.14, 0.0, bx1 - 0.14):
            for lz in (bz0 + 0.08, bz1 - 0.08):
                add_bevel_box(body, (lx - 0.032, 0.0, lz - 0.032), (lx + 0.032, 0.40, lz + 0.032), "plinth", bevel=0.006)
        for sx in (-1, 1):
            ax = bx0 + 0.06 if sx < 0 else bx1 - 0.06
            add_bevel_box(body, (ax - 0.06, 0.46, bz0 + 0.02), (ax + 0.06, 0.72, bz1 - 0.02), "velvet", bevel=0.020)

        body.finish("shell")

    def walls(self) -> None:
        """Back wall built in true 3D metres around the arched dusk window opening, split into
        tightly-bounded architectural sub-meshes (plaster wall, cornice, pilasters, wainscot,
        boiserie, and door pediment)."""
        wall = self.wall
        body = self._begin()
        depth = 0.28

        # Main plaster wall sections framing the arched window opening
        wall_blocks = [
            (WALL_LEFT, WIN_X0, 0.0, WALL_TOP),
            (WIN_X1, WALL_RIGHT, 0.0, WALL_TOP),
            (WIN_X0, WIN_X1, 0.0, WIN_Y0),
            (WIN_X0, WIN_X1, WIN_SPRING + WIN_RAD, WALL_TOP),
        ]
        for x0, x1, y0, y1 in wall_blocks:
            add_bevel_box(body, (x0, y0, wall - depth), (x1, y1, wall), "wall", bevel=0.0)
        add_arch_spandrel(
            body, WIN_X0, WIN_X1, WIN_SPRING, WIN_SPRING + WIN_RAD, wall, depth, "wall", segs=18
        )
        body.finish("back-wall")

        # Multi-stepped Victorian crown cornice across the full room width (tight Y band!)
        body = self._begin()
        cornice_prof = [
            (CORNICE_Y - 0.02, wall - 0.01),
            (CORNICE_Y - 0.02, wall + 0.055),
            (CORNICE_Y + 0.02, wall + 0.075),
            (CORNICE_Y + 0.075, wall + 0.095),
            (CORNICE_Y + 0.115, wall + 0.145),
            (CORNICE_Y + 0.175, wall + 0.165),
            (CORNICE_Y + 0.22, wall + 0.165),
            (CORNICE_Y + 0.22, wall - 0.01),
        ]
        add_profile_extrude_x(body, WALL_LEFT, WALL_RIGHT, cornice_prof, "cornice")

        # Carved warm mahogany frieze band + gilt bead moulding under the cornice
        frieze_prof = [
            (CORNICE_Y - 0.11, wall - 0.005),
            (CORNICE_Y - 0.11, wall + 0.032),
            (CORNICE_Y - 0.02, wall + 0.032),
            (CORNICE_Y - 0.02, wall - 0.005),
        ]
        add_profile_extrude_x(body, WALL_LEFT, WALL_RIGHT, frieze_prof, "cornice-mid")

        gilt_bead = [
            (CORNICE_Y - 0.135, wall - 0.005),
            (CORNICE_Y - 0.135, wall + 0.052),
            (CORNICE_Y - 0.118, wall + 0.064),
            (CORNICE_Y - 0.102, wall + 0.052),
            (CORNICE_Y - 0.102, wall - 0.005),
        ]
        add_profile_extrude_x(body, WALL_LEFT, WALL_RIGHT, gilt_bead, "gilt")

        # Classical dentil blocks marching along under the cornice soffit
        dx = -5.4
        while dx <= 5.4:
            add_bevel_box(
                body,
                (dx - 0.032, CORNICE_Y - 0.068, wall + 0.028),
                (dx + 0.032, CORNICE_Y - 0.015, wall + 0.088),
                "gilt",
                bevel=0.0,
            )
            dx += 0.16
        body.finish("cornice")

        # Classical fluted pilasters — each finished on its own tight vertical bounding box!
        for idx, px in enumerate(PILASTER_XS):
            self._begin()
            self._pilaster(px)
            self.body.finish(f"pilaster-{idx}")

        # Wainscoting (broken cleanly by the door), moulded chair rail & stepped skirting
        body = self._begin()
        for x0, x1 in ((WALL_LEFT, self.door_x0), (self.door_x1, WALL_RIGHT)):
            # Backing panelling
            add_bevel_box(
                body, (x0, 0.0, wall - 0.005), (x1, RAIL_Y - 0.04, wall + 0.032), "wainscot", bevel=0.0
            )
            # Moulded bullnose & cove chair rail profile
            rail_prof = [
                (RAIL_Y - 0.06, wall - 0.005),
                (RAIL_Y - 0.06, wall + 0.048),
                (RAIL_Y - 0.035, wall + 0.062),
                (RAIL_Y - 0.010, wall + 0.082),
                (RAIL_Y + 0.022, wall + 0.082),
                (RAIL_Y + 0.034, wall + 0.066),
                (RAIL_Y + 0.034, wall - 0.005),
            ]
            add_profile_extrude_x(body, x0 - 0.02, x1 + 0.02, rail_prof, "rail")

            # Stepped skirting (baseboard) with shoe moulding
            skirt_prof = [
                (0.0, wall - 0.005),
                (0.0, wall + 0.072),
                (0.028, wall + 0.064),
                (0.038, wall + 0.056),
                (0.135, wall + 0.056),
                (0.165, wall + 0.036),
                (0.165, wall - 0.005),
            ]
            add_profile_extrude_x(body, x0, x1, skirt_prof, "skirting")
        body.finish("wainscot-rails")

        # Deeply recessed raised fielded wainscot panels — one tight mesh per bay!
        wainscot_bays = [
            (self.door_x1 + 0.06, PILASTER_XS[1] - 0.14),
            (PILASTER_XS[1] + 0.15, PILASTER_XS[2] - 0.15),
            (PILASTER_XS[2] + 0.15, PILASTER_XS[3] - 0.15),
            (PILASTER_XS[3] + 0.15, PILASTER_XS[4] - 0.15),
            (PILASTER_XS[4] + 0.15, PILASTER_XS[5] - 0.15),
        ]
        for bay_i, (bx0, bx1) in enumerate(wainscot_bays):
            span = bx1 - bx0
            if span < 0.35:
                continue
            body = self._begin()
            n_panels = max(1, round(span / 0.68))
            gap = 0.075
            pw = (span - gap * (n_panels + 1)) / n_panels
            for k in range(n_panels):
                px0 = bx0 + gap + k * (pw + gap)
                px1 = px0 + pw
                add_raised_panel(
                    body,
                    px0,
                    px1,
                    0.20,
                    RAIL_Y - 0.10,
                    wall + 0.032,
                    mould_w=0.026,
                    bevel_w=0.036,
                    depth_frame=0.018,
                    depth_recess=0.003,
                    depth_field=0.022,
                    part_frame="wainscot-panel",
                    part_bevel="wainscot-panel",
                    part_field="wainscot-raised",
                )
            body.finish(f"wainscot-bay-{bay_i}")

        # Subtle upper-wall boiserie plaster panel trim in each clean wall bay
        boiserie_bays = [
            (PILASTER_XS[1] + 0.19, PILASTER_XS[2] - 0.19, 1.18, 3.38),
            (PILASTER_XS[2] + 0.19, PILASTER_XS[3] - 0.19, 1.18, 3.38),
            (WIN_X1 + 0.20, PILASTER_XS[4] - 0.19, 1.18, 3.38),
        ]
        boiserie_prof = [
            (0.0, 0.0),
            (0.0, 0.016),
            (0.014, 0.022),
            (0.030, 0.014),
            (0.030, 0.0),
        ]
        for b_i, (x0, x1, y0, y1) in enumerate(boiserie_bays):
            body = self._begin()
            add_moulded_frame(body, x0, x1, y0, y1, wall, boiserie_prof, "wall-panel")
            body.finish(f"boiserie-{b_i}")

        # Architectural overdoor pediment & frieze above the green door (tight box, separate from hit_door)
        self._begin()
        self._door_pediment()
        self.body.finish("door-pediment")

    def _pilaster(self, px: float) -> None:
        """Fluted classical pilaster with moulded plinth, base torus, fluted shaft, necking, and
        gilt-trimmed capital."""
        wall, body = self.wall, self.body
        hw = 0.115
        # Lower dado pedestal block (y = 0 .. RAIL_Y)
        add_bevel_box(
            body,
            (px - hw - 0.03, 0.0, wall - 0.005),
            (px + hw + 0.03, 0.18, wall + 0.095),
            "skirting",
            bevel=0.008,
        )
        add_bevel_box(
            body,
            (px - hw - 0.015, 0.18, wall - 0.005),
            (px + hw + 0.015, RAIL_Y - 0.05, wall + 0.075),
            "wainscot",
            bevel=0.006,
        )
        add_bevel_box(
            body,
            (px - hw - 0.04, RAIL_Y - 0.05, wall - 0.005),
            (px + hw + 0.04, RAIL_Y + 0.045, wall + 0.105),
            "rail",
            bevel=0.010,
        )

        # Base moulding above chair rail
        y_base = RAIL_Y + 0.045
        add_bevel_box(
            body,
            (px - hw - 0.028, y_base, wall - 0.005),
            (px + hw + 0.028, y_base + 0.075, wall + 0.098),
            "pilaster",
            bevel=0.010,
        )
        add_bevel_box(
            body,
            (px - hw - 0.016, y_base + 0.075, wall - 0.005),
            (px + hw + 0.016, y_base + 0.125, wall + 0.088),
            "gilt",
            bevel=0.008,
        )

        # Main shaft + 3 sculpted vertical flute channels (ribbed piers catching upper-left light)
        y_s0 = y_base + 0.125
        y_s1 = CORNICE_Y - 0.30
        add_bevel_box(
            body,
            (px - hw, y_s0, wall - 0.005),
            (px + hw, y_s1, wall + 0.068),
            "pilaster",
            bevel=0.008,
        )
        # Proud vertical fillets creating 3 clean architectural flutes
        for rx in (-0.086, -0.029, 0.029, 0.086):
            add_bevel_box(
                body,
                (px + rx - 0.015, y_s0 + 0.06, wall + 0.064),
                (px + rx + 0.015, y_s1 - 0.06, wall + 0.084),
                "pilaster",
                bevel=0.004,
            )
        for fx in (-0.057, 0.0, 0.057):
            add_bevel_box(
                body,
                (px + fx - 0.013, y_s0 + 0.08, wall + 0.062),
                (px + fx + 0.013, y_s1 - 0.08, wall + 0.071),
                "pilaster-flute",
                bevel=0.002,
            )

        # Classical capital: astragal necking ring, flared echinus, scrolled corner ears, abacus
        add_bevel_box(
            body,
            (px - hw - 0.018, y_s1, wall - 0.005),
            (px + hw + 0.018, y_s1 + 0.036, wall + 0.092),
            "gilt",
            bevel=0.008,
        )
        # Flared echinus loft
        r_bot = [
            (px - hw - 0.008, y_s1 + 0.036, wall),
            (px + hw + 0.008, y_s1 + 0.036, wall),
            (px + hw + 0.008, y_s1 + 0.036, wall + 0.082),
            (px - hw - 0.008, y_s1 + 0.036, wall + 0.082),
        ]
        r_top = [
            (px - hw - 0.048, y_s1 + 0.128, wall),
            (px + hw + 0.048, y_s1 + 0.128, wall),
            (px + hw + 0.048, y_s1 + 0.128, wall + 0.118),
            (px - hw - 0.048, y_s1 + 0.128, wall + 0.118),
        ]
        add_loft(body, [r_bot, r_top], "pilaster", smooth=False, flat_caps=True)

        # Ionic-inspired gilded volute drums on both capital corners
        for sx in (-1, 1):
            add_ellipsoid(
                body,
                (px + sx * (hw + 0.032), y_s1 + 0.095, wall + 0.092),
                (0.032, 0.032, 0.026),
                "gilt",
                u_segs=10,
                v_segs=5,
                smooth=True,
            )
            add_ellipsoid(
                body,
                (px + sx * (hw + 0.032), y_s1 + 0.095, wall + 0.112),
                (0.016, 0.016, 0.012),
                "lamp-amber",
                u_segs=8,
                v_segs=4,
                smooth=True,
            )

        # Broad gilt abacus crown meeting the frieze
        add_bevel_box(
            body,
            (px - hw - 0.062, y_s1 + 0.128, wall - 0.005),
            (px + hw + 0.062, CORNICE_Y - 0.11, wall + 0.132),
            "gilt",
            bevel=0.010,
        )

    def _door_pediment(self) -> None:
        """Stately Victorian entablature & triangular broken-style cornice header over the door."""
        wall, body = self.wall, self.body
        x0, x1, h = self.door_x0, self.door_x1, self.door_h
        # Frieze panel above door head
        add_bevel_box(
            body,
            (x0 - 0.03, h, wall - 0.005),
            (x1 + 0.03, h + 0.11, wall + 0.088),
            "door-frame",
            bevel=0.008,
        )
        # Projecting overdoor cornice shelf
        shelf_prof = [
            (h + 0.11, wall - 0.005),
            (h + 0.11, wall + 0.105),
            (h + 0.145, wall + 0.145),
            (h + 0.195, wall + 0.155),
            (h + 0.215, wall + 0.145),
            (h + 0.215, wall - 0.005),
        ]
        add_profile_extrude_x(body, x0 - 0.09, x1 + 0.09, shelf_prof, "door-frame")
        # Decorative gilt fillet + brass console brackets supporting the overdoor cornice
        add_bevel_box(
            body,
            (x0 - 0.05, h + 0.095, wall + 0.082),
            (x1 + 0.05, h + 0.116, wall + 0.106),
            "gilt",
            bevel=0.004,
        )
        for bx in (x0 + 0.04, x1 - 0.04):
            add_bevel_box(
                body,
                (bx - 0.032, h - 0.02, wall + 0.065),
                (bx + 0.032, h + 0.11, wall + 0.118),
                "door-frame",
                bevel=0.008,
            )

    # --- Tall arched Victorian dusk window & twilight Punland skyline. --------------------------

    def window(self) -> None:
        """Deeply recessed tall arched Victorian window with moulded wooden casing, stone-toned
        arch surround, radiating fanlight muntins, sash panes, sculpted sill, and tied-back
        crimson velvet side drapes with gold cords."""
        wall = self.wall
        body = self._begin()
        x0, x1 = WIN_X0, WIN_X1
        y0, ys, r = WIN_Y0, WIN_SPRING, WIN_RAD
        cx = 0.5 * (x0 + x1)
        z_frame = wall - 0.12

        # Outer architectural casing along sides and sill
        cw = 0.075
        for sx0, sx1 in ((x0 - cw, x0 + 0.015), (x1 - 0.015, x1 + cw)):
            add_bevel_box(
                body, (sx0, y0 - 0.03, wall - 0.02), (sx1, ys + 0.02, wall + 0.055), "door-frame", bevel=0.008
            )

        # Arched moulded outer hood casing curving smoothly around the semicircle
        segs = 20
        arch_rings: list[list[Point]] = []
        for i in range(segs + 1):
            a = math.pi * (1.0 - i / segs)
            ca, sa = math.cos(a), math.sin(a)
            # Cross-section of curved arch moulding in (radial, z)
            ring_pts: list[Point] = []
            for dr, dz in (
                (-0.015, -0.02),
                (-0.015, 0.045),
                (0.025, 0.062),
                (cw + 0.008, 0.055),
                (cw + 0.008, -0.01),
            ):
                rr = r + dr
                ring_pts.append((cx + rr * ca, ys + rr * sa, wall + dz))
            arch_rings.append(ring_pts)
        add_loft(body, arch_rings, "door-frame", smooth=False, flat_caps=True)

        # Carved gilt keystone at the crown of the arch
        keystone = [
            (cx - 0.055, ys + r - 0.03, wall - 0.01),
            (cx + 0.055, ys + r - 0.03, wall - 0.01),
            (cx + 0.075, ys + r + 0.11, wall - 0.01),
            (cx - 0.075, ys + r + 0.11, wall - 0.01),
        ]
        keystone_f = [(px, py, wall + 0.088) for px, py, _ in keystone]
        add_loft(body, [keystone, keystone_f], "gilt", smooth=False, flat_caps=True)

        # Moulded projecting window sill + apron corbels
        sill_prof = [
            (y0 - 0.065, wall - 0.24),
            (y0 - 0.065, wall + 0.095),
            (y0 - 0.025, wall + 0.125),
            (y0 + 0.018, wall + 0.125),
            (y0 + 0.022, wall - 0.24),
        ]
        add_profile_extrude_x(body, x0 - 0.12, x1 + 0.12, sill_prof, "rail")
        for bx in (x0 - 0.03, x1 + 0.03):
            add_bevel_box(
                body, (bx - 0.042, y0 - 0.15, wall), (bx + 0.042, y0 - 0.06, wall + 0.082), "rail", bevel=0.008
            )

        # Recessed inner sash frame, transom bar, centre mullion, and radiating arched fanlight bars
        add_bevel_box(
            body, (x0 - 0.01, ys - 0.022, z_frame - 0.04), (x1 + 0.01, ys + 0.022, z_frame + 0.03), "door-frame", bevel=0.004
        )
        add_bevel_box(
            body, (cx - 0.018, y0, z_frame - 0.03), (cx + 0.018, ys, z_frame + 0.025), "door-frame", bevel=0.004
        )
        # Horizontal sash meeting rails
        for ry in (y0 + 0.48, y0 + 0.98):
            add_bevel_box(
                body, (x0, ry - 0.014, z_frame - 0.02), (x1, ry + 0.014, z_frame + 0.02), "door-frame", bevel=0.003
            )
        # Inner fanlight half-hub & radiating spokes
        hub_r = 0.14
        hub_rings: list[list[Point]] = []
        for i in range(11):
            a = math.pi * (1.0 - i / 10)
            ca, sa = math.cos(a), math.sin(a)
            hub_rings.append([
                (cx + (hub_r + dr) * ca, ys + (hub_r + dr) * sa, z_frame + dz)
                for dr, dz in ((-0.012, -0.02), (-0.012, 0.02), (0.012, 0.02), (0.012, -0.02))
            ])
        add_loft(body, hub_rings, "door-frame", smooth=False, flat_caps=True)
        for deg in (36, 72, 108, 144):
            a = math.radians(deg)
            p0 = (cx + hub_r * math.cos(a), ys + hub_r * math.sin(a), z_frame)
            p1 = (cx + r * math.cos(a), ys + r * math.sin(a), z_frame)
            add_curved_tube(body, [p0, p1], [0.012, 0.012], "door-frame", sides=6, smooth=False)

        # Draped crimson velvet curtains flanking the window, finished in their own tight mesh
        body.finish("window")
        self._begin()
        self._curtains()
        self.body.finish("curtains")

    def _curtains(self) -> None:
        """Sculpted floor-length pleated velvet drapes hanging from a brass curtain rod with turned
        finials, tied back gracefully on either side of the arched window."""
        wall, body = self.wall, self.body
        x0, x1 = WIN_X0, WIN_X1
        rod_y = WIN_SPRING + WIN_RAD + 0.14
        rod_z = wall + 0.125

        # Brass curtain rod + brackets + turned spherical finials (snug clearance from Pilaster 3 & Mayor)
        rod_x0, rod_x1 = x0 - 0.12, x1 + 0.12
        add_curved_tube(
            body, [(rod_x0, rod_y, rod_z), (rod_x1, rod_y, rod_z)], [0.015, 0.015], "brass", sides=10
        )
        for sx, rx in ((-1, rod_x0), (1, rod_x1)):
            add_ellipsoid(body, (rx + sx * 0.032, rod_y, rod_z), (0.032, 0.029, 0.029), "gilt", u_segs=10, v_segs=6)
            add_ellipsoid(body, (rx + sx * 0.066, rod_y, rod_z), (0.014, 0.012, 0.012), "gilt", u_segs=8, v_segs=4)
            add_curved_tube(
                body,
                [(rx - sx * 0.03, rod_y, wall), (rx - sx * 0.03, rod_y, rod_z)],
                [0.011, 0.011],
                "brass",
                sides=8,
            )

        # Draped floor-length velvet panels (left & right), cinched smoothly at tie-back height
        rows, cols = 18, 11
        y_top, y_bot = rod_y - 0.015, 0.025
        y_tie = 1.56
        for side in (-1, 1):
            anchor_x = (x0 - 0.09) if side < 0 else (x1 + 0.09)
            inner_top = (x0 + 0.12) if side < 0 else (x1 - 0.12)
            base_w = abs(inner_top - anchor_x)
            outer_grid: list[list[Point]] = []
            inner_grid: list[list[Point]] = []
            trim_pts: list[Point] = []
            for r_i in range(rows):
                v = r_i / (rows - 1)
                yy = y_top + (y_bot - y_top) * v
                dist_tie = (yy - y_tie) / 0.62
                cinch = math.exp(-dist_tie * dist_tie * 1.6)
                flare = 0.24 * max(0.0, (y_tie - yy) / (y_tie - y_bot)) ** 1.15
                width = base_w * (1.0 - 0.44 * cinch + flare)
                o_row: list[Point] = []
                i_row: list[Point] = []
                for c_i in range(cols):
                    u = c_i / (cols - 1)
                    xx = anchor_x - side * (u * width)
                    fold_amp = 0.026 * (0.65 + 0.35 * (1.0 - cinch))
                    wave = fold_amp * math.sin(u * math.pi * 4.5 + (0.4 if side > 0 else 0.0))
                    bulge = 0.028 * math.sin(u * math.pi) * (1.0 - 0.35 * cinch)
                    zz = wall + 0.095 + bulge + wave
                    o_row.append((xx, yy, zz + 0.009))
                    i_row.append((xx, yy, zz - 0.009))
                outer_grid.append(o_row)
                inner_grid.append(i_row)
                trim_pts.append((o_row[-1][0], yy, o_row[-1][2] + 0.004))
            add_solid_sheet(body, outer_grid, inner_grid, "velvet", smooth=True)
            # Subtle woven gold trim piping running down the inner edge of each drape
            add_curved_tube(body, trim_pts, [0.008] * len(trim_pts), "gilt", sides=6)

            # Curtain rings along the rod
            for k in range(5):
                u = k / 4
                rx = anchor_x - side * (u * base_w)
                add_ellipsoid(body, (rx, rod_y, rod_z), (0.009, 0.022, 0.022), "gilt", u_segs=8, v_segs=4)

            # Gold silk tie-back cord & hanging tassel wrapping the cinched waist
            tie_w = base_w * 0.58
            tie_pts: list[Point] = []
            for k in range(9):
                t = k / 8
                tx = anchor_x - side * (t * tie_w)
                tz = wall + 0.080 + 0.062 * math.sin(t * math.pi)
                ty = y_tie - 0.032 * math.sin(t * math.pi)
                tie_pts.append((tx, ty, tz))
            add_curved_tube(body, tie_pts, [0.012] * len(tie_pts), "gilt", sides=8)
            tassel_x = anchor_x - side * (tie_w * 0.92)
            add_lathe(
                body,
                tassel_x,
                wall + 0.115,
                [
                    (y_tie - 0.14, 0.022),
                    (y_tie - 0.075, 0.015),
                    (y_tie - 0.052, 0.020),
                    (y_tie - 0.025, 0.012),
                ],
                "gilt",
                sides=10,
            )

    def outside(self) -> None:
        """Punland's cool twilight skyline seen through the arched dusk window: three-band STYLE.md
        dusk sky (dusk blue -> haze violet -> horizon clay), layered depth-ramp city towers,
        silhouetted civic clocktower, and warm glowing evening windows — tucked neatly below the
        back wall height so overview.png stays crisp and tidy."""
        room = self.room
        city = room.body()
        # Compact twilight backdrop tucked cleanly below WALL_TOP (4.65m) behind the arched window!
        # From cam_main (0, 2.5, 7.90) through window x in [1.33..2.19], y in [1.14..3.13] at z=-3.54:
        # At sky_z=-8.8 (scale 1.46x): x in [1.94..3.20], y in [0.51..3.42].
        sky_z = -8.8
        add_bevel_box(city, (1.45, 2.92, sky_z - 0.20), (3.65, 3.58, sky_z), "dusk", bevel=0.0)
        add_bevel_box(city, (1.45, 2.24, sky_z - 0.20), (3.65, 2.92, sky_z), "haze", bevel=0.0)
        add_bevel_box(city, (1.45, 0.30, sky_z - 0.20), (3.65, 2.24, sky_z), "horizon", bevel=0.0)

        # Far silhouetted skyline layer (depth-2 violet-grey) with spire rising into the dusk fanlight
        far_z = -7.0
        far_towers = [
            (1.30, 2.58, 0.56),
            (1.94, 2.40, 0.34),
            (2.42, 2.98, 0.44),
            (2.94, 2.48, 0.62),
        ]
        for tx, th, tw in far_towers:
            add_bevel_box(city, (tx, 0.3, far_z - 0.4), (tx + tw, th, far_z), "skyline-far", bevel=0.0)
        # Civic clocktower spire silhouetted cleanly against the violet haze & dusk blue arch!
        add_lathe(
            city,
            2.64,
            far_z - 0.20,
            [(2.98, 0.14), (3.18, 0.08), (3.44, 0.018)],
            "skyline-far",
            sides=6,
            smooth=False,
        )

        # Midground Victorian rooftops flanking a glowing warm-clay twilight alley gap at x ~ 2.10..2.38
        mid_z = -5.6
        mid_buildings = [
            # Left Victorian townhouse with chimney & warm lit evening windows
            (1.32, 2.42, 0.72),
            # Right Victorian block framing the right side of the window
            (2.38, 2.28, 0.78),
        ]
        for idx, (bx, bh, bw) in enumerate(mid_buildings):
            add_bevel_box(city, (bx, 0.3, mid_z - 0.38), (bx + bw, bh, mid_z), "skyline", bevel=0.0)
            # Rooftop parapet & Victorian chimney stack
            ch_x = bx + bw * (0.28 if idx == 0 else 0.55)
            add_bevel_box(city, (ch_x, bh, mid_z - 0.28), (ch_x + 0.14, bh + 0.20, mid_z - 0.06), "skyline", bevel=0.0)
            add_bevel_box(city, (ch_x - 0.02, bh + 0.20, mid_z - 0.30), (ch_x + 0.16, bh + 0.24, mid_z - 0.04), "skyline", bevel=0.0)
            # Warm evening glowing window panes balanced across left & right city blocks
            win_coords = (
                ((0.52, 1.48), (0.52, 1.92), (0.76, 1.72))
                if idx == 0
                else ((0.12, 1.42), (0.34, 1.84), (0.14, 1.98))
            )
            for col, wy in win_coords:
                if wy + 0.19 < bh:
                    wx0 = bx + bw * col
                    add_bevel_box(
                        city,
                        (wx0, wy, mid_z),
                        (wx0 + 0.11, wy + 0.17, mid_z + 0.02),
                        "window-glow",
                        bevel=0.0,
                    )

        city.finish("outside")

    # --- `hit_door`: sculpted civic door in true 3D metres (zero perspective gap). --------------

    def door(self) -> None:
        """The green civic door out to the High Street, built in true 3D world metres matching the
        reference art's exact screen footprint: moulded stepped architrave & plinth blocks, four
        bevelled raised panels, sculpted brass lever handle on escutcheon, brass letter/push plate,
        kick plate, and barrel hinges."""
        wall = self.wall
        x0, x1, h = self.door_x0, self.door_x1, self.door_h
        door = self.room.body()
        frame_w = 0.105

        # Moulded doorframe casing: stepped plinth blocks, fluted jambs, header bar
        for px0, px1 in ((x0, x0 + frame_w), (x1 - frame_w, x1)):
            # Plinth block resting on floor
            add_bevel_box(
                door, (px0 - 0.008, 0.0, wall - 0.01), (px1 + 0.008, 0.20, wall + 0.088), "door-frame", bevel=0.008
            )
            # Outer architrave jamb
            add_bevel_box(
                door, (px0, 0.20, wall - 0.01), (px1, h, wall + 0.078), "door-frame", bevel=0.009
            )
            # Inner stepped rebate
            rx0 = px1 - 0.025 if px0 == x0 else px0 - 0.008
            rx1 = px1 + 0.008 if px0 == x0 else px0 + 0.025
            add_bevel_box(
                door, (rx0, 0.0, wall), (rx1, h - frame_w + 0.01, wall + 0.058), "door-frame", bevel=0.005
            )
        # Head casing
        add_bevel_box(
            door, (x0 - 0.01, h - frame_w, wall - 0.01), (x1 + 0.01, h, wall + 0.084), "door-frame", bevel=0.009
        )

        # Solid recessed forest-green door leaf cleanly tucked inside the frame (zero gap!)
        lx0, lx1 = x0 + frame_w - 0.012, x1 - frame_w + 0.012
        ly1 = h - frame_w + 0.012
        z_leaf = wall + 0.036
        add_bevel_box(
            door, (lx0, 0.0, wall - 0.005), (lx1, ly1, z_leaf), "green-door", bevel=0.006
        )

        # Four sculpted raised-bevel fielded door panels (2 upper tall, 2 lower sturdy)
        mid_x = 0.5 * (lx0 + lx1)
        stile = 0.095
        centre_stile = 0.048
        panel_cols = ((lx0 + stile, mid_x - centre_stile), (mid_x + centre_stile, lx1 - stile))
        panel_rows = ((1.42, ly1 - 0.14), (0.24, 1.12))
        for px0, px1 in panel_cols:
            for py0, py1 in panel_rows:
                add_raised_panel(
                    door,
                    px0,
                    px1,
                    py0,
                    py1,
                    z_leaf,
                    mould_w=0.022,
                    bevel_w=0.032,
                    depth_frame=0.016,
                    depth_recess=0.003,
                    depth_field=0.019,
                    part_frame="door-panel",
                    part_bevel="door-panel",
                    part_field="door-raised",
                )

        # Sculpted brass letterbox/name plate on the lock rail (y ~ 1.27)
        add_bevel_box(
            door,
            (mid_x - 0.21, 1.215, z_leaf),
            (mid_x + 0.21, 1.325, z_leaf + 0.016),
            "brass",
            bevel=0.006,
        )
        add_bevel_box(
            door,
            (mid_x - 0.155, 1.248, z_leaf + 0.012),
            (mid_x + 0.155, 1.292, z_leaf + 0.022),
            "door-frame",
            bevel=0.003,
        )

        # Brass kick plate along the foot of the door
        add_bevel_box(
            door,
            (lx0 + 0.03, 0.012, z_leaf),
            (lx1 - 0.03, 0.155, z_leaf + 0.008),
            "brass",
            bevel=0.003,
        )

        # Turned brass lever handle + sculpted backplate escutcheon + keyhole on the right stile
        hx = lx1 - 0.072
        hy = 1.18
        add_bevel_box(
            door,
            (hx - 0.028, hy - 0.115, z_leaf),
            (hx + 0.028, hy + 0.085, z_leaf + 0.012),
            "brass",
            bevel=0.005,
        )
        # Keyhole recess below lever
        add_ellipsoid(
            door, (hx, hy - 0.068, z_leaf + 0.012), (0.008, 0.012, 0.004), "door-frame", u_segs=8, v_segs=4
        )
        # Turned brass rose & spindle + curved lever grip
        add_curved_tube(
            door,
            [(hx, hy, z_leaf + 0.008), (hx, hy, z_leaf + 0.068)],
            [0.016, 0.013],
            "brass",
            sides=10,
        )
        add_ellipsoid(
            door, (hx, hy, z_leaf + 0.070), (0.018, 0.018, 0.015), "gilt", u_segs=10, v_segs=5
        )
        add_curved_tube(
            door,
            [
                (hx, hy, z_leaf + 0.070),
                (hx - 0.048, hy - 0.004, z_leaf + 0.072),
                (hx - 0.105, hy - 0.012, z_leaf + 0.066),
                (hx - 0.128, hy - 0.018, z_leaf + 0.056),
            ],
            [0.011, 0.013, 0.011, 0.008],
            "gilt",
            sides=10,
        )

        # Three brass barrel hinges on the left hinge stile
        for hy_hinge in (0.36, 1.28, 2.22):
            add_lathe(
                door,
                lx0 + 0.008,
                z_leaf + 0.014,
                [
                    (hy_hinge - 0.065, 0.007),
                    (hy_hinge - 0.052, 0.013),
                    (hy_hinge + 0.052, 0.013),
                    (hy_hinge + 0.065, 0.007),
                ],
                "brass",
                sides=10,
            )

        leaf = door.finish("door")
        self.room.hotspot("door", leaf)
        self.room.leaf(leaf, ["green-door"])

    # --- Twin brass wall sconces, Grand Mayor's Portrait, and Framed Charter. ------------------

    def sconces(self) -> None:
        """Twin Victorian brass wall sconces mounted symmetrically on the pilasters flanking the
        Mayor's portrait, with scrolled arms and warm glowing tulip/globe shades."""
        wall = self.wall
        y_mount = 2.34
        z_pil = wall + 0.072
        for sx, px in ((-1, PILASTER_XS[2]), (1, PILASTER_XS[3])):
            body = self._begin()
            # Turned brass backplate medallion + decorative top/bottom finials
            add_ellipsoid(body, (px, y_mount, z_pil + 0.008), (0.056, 0.095, 0.016), "brass", u_segs=12, v_segs=6)
            add_ellipsoid(body, (px, y_mount, z_pil + 0.020), (0.036, 0.058, 0.012), "gilt", u_segs=10, v_segs=5)
            for dy in (-0.112, 0.112):
                add_ellipsoid(body, (px, y_mount + dy, z_pil + 0.012), (0.014, 0.024, 0.014), "gilt", u_segs=8, v_segs=4)

            # Curved brass swan-neck sconce arm extending forward & up
            arm_pts = [
                (px, y_mount - 0.015, z_pil + 0.018),
                (px, y_mount - 0.048, z_pil + 0.078),
                (px, y_mount - 0.038, z_pil + 0.155),
                (px, y_mount + 0.022, z_pil + 0.185),
                (px, y_mount + 0.075, z_pil + 0.188),
            ]
            add_curved_tube(body, arm_pts, [0.012, 0.010, 0.009, 0.010, 0.011], "brass", sides=8)

            # Turned brass bobeche drip cup & socket collar
            gz = z_pil + 0.188
            gy = y_mount + 0.075
            add_lathe(
                body,
                px,
                gz,
                [
                    (gy - 0.016, 0.014),
                    (gy - 0.002, 0.048),
                    (gy + 0.012, 0.054),
                    (gy + 0.022, 0.034),
                    (gy + 0.048, 0.030),
                ],
                "gilt",
                sides=14,
            )
            # Luminous warm frosted tulip glass shade (STYLE.md bulb & window-glow)
            add_lathe(
                body,
                px,
                gz,
                [
                    (gy + 0.046, 0.032),
                    (gy + 0.078, 0.062),
                    (gy + 0.132, 0.076),
                    (gy + 0.180, 0.068),
                    (gy + 0.212, 0.082),
                    (gy + 0.222, 0.084),
                ],
                "bulb",
                sides=16,
                smooth=True,
                cap_top=True,
            )
            # Warm amber rim collar at base of globe
            add_lathe(
                body,
                px,
                gz,
                [(gy + 0.044, 0.036), (gy + 0.066, 0.054), (gy + 0.074, 0.058)],
                "window-glow",
                sides=14,
            )
            body.finish("sconce-l" if sx < 0 else "sconce-r")

    def portrait(self) -> None:
        """The Mayor's official portrait in a deeply moulded Baroque gilt frame with civic crest,
        brass picture light, gallery nameplate, and a sculpted 3D relief portrait of the chestnut
        mare Mayor with her flowing golden mane and crimson sash of office."""
        wall = self.wall
        body = self._begin()
        x, y, w, h = PORTRAIT
        x0, x1 = self.wx(x), self.wx(x + w)
        y0, y1 = self.wy(y + h), self.wy(y)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        # Multi-stepped mitered Victorian/Baroque gilt frame profile
        outer_prof = [
            (0.000, 0.000),
            (0.000, 0.052),
            (0.022, 0.078),
            (0.058, 0.084),
            (0.088, 0.064),
            (0.105, 0.064),
            (0.105, 0.000),
        ]
        add_moulded_frame(body, x0, x1, y0, y1, wall, outer_prof, "gilt", smooth=False)

        # Recessed lamp-amber shadow cove + bright inner gilt sight-edge lip
        cove_prof = [
            (0.000, 0.000),
            (0.000, 0.062),
            (0.024, 0.042),
            (0.044, 0.048),
            (0.056, 0.032),
            (0.056, 0.000),
        ]
        add_moulded_frame(
            body, x0 + 0.098, x1 - 0.098, y0 + 0.098, y1 - 0.098, wall, cove_prof, "lamp-amber", smooth=False
        )

        # Carved corner rosette medallions on the four miters
        for rx in (x0 + 0.052, x1 - 0.052):
            for ry in (y0 + 0.052, y1 - 0.052):
                add_ellipsoid(body, (rx, ry, wall + 0.084), (0.042, 0.042, 0.018), "gilt", u_segs=10, v_segs=5)
                add_ellipsoid(body, (rx, ry, wall + 0.096), (0.020, 0.020, 0.012), "lamp-amber", u_segs=8, v_segs=4)

        # Ornate gilded civic crest crowning the top of the portrait frame (clean, balanced silhouette)
        add_ellipsoid(body, (cx, y1 + 0.036, wall + 0.068), (0.19, 0.072, 0.032), "gilt", u_segs=14, v_segs=6)
        add_ellipsoid(body, (cx, y1 + 0.088, wall + 0.070), (0.075, 0.062, 0.028), "gilt", u_segs=12, v_segs=6)
        add_ellipsoid(body, (cx, y1 + 0.045, wall + 0.092), (0.056, 0.046, 0.016), "lamp-amber", u_segs=10, v_segs=5)
        for sx in (-1, 1):
            scroll = [
                (cx + sx * 0.09, y1 + 0.048, wall + 0.068),
                (cx + sx * 0.18, y1 + 0.060, wall + 0.072),
                (cx + sx * 0.27, y1 + 0.022, wall + 0.068),
                (cx + sx * 0.34, y1 - 0.004, wall + 0.060),
            ]
            add_curved_tube(body, scroll, [(0.024, 0.028), (0.022, 0.024), (0.018, 0.020), (0.012, 0.014)], "gilt", sides=8)

        # Brass gallery nameplate centered on the bottom rail of the frame
        add_bevel_box(
            body,
            (cx - 0.24, y0 + 0.018, wall + 0.078),
            (cx + 0.24, y0 + 0.080, wall + 0.098),
            "brass",
            bevel=0.006,
        )
        add_bevel_box(
            body,
            (cx - 0.20, y0 + 0.032, wall + 0.094),
            (cx + 0.20, y0 + 0.066, wall + 0.102),
            "plaque",
            bevel=0.002,
        )

        # Deep dusk-blue canvas backing inside the sight opening
        ix0, ix1 = x0 + 0.145, x1 - 0.145
        iy0, iy1 = y0 + 0.145, y1 - 0.145
        z_c = wall + 0.026
        add_bevel_box(body, (ix0, iy0, wall), (ix1, iy1, z_c), "canvas", bevel=0.0)

        # --- Sculpted 3D bas-relief portrait of the Mayor (chestnut mare, lush gold mane, red sash) ---
        # Note: add_curved_tube with default up_hint=(0,0,1) maps (rn, rb) -> (z_depth, xy_width)!
        # Voluminous cascading golden mane sweeping smoothly in an S-curve over crown & shoulder
        mane_back = [
            (cx - 0.18, iy0 + 0.02, z_c + 0.010),
            (cx - 0.23, iy0 + 0.30, z_c + 0.013),
            (cx - 0.21, iy0 + 0.60, z_c + 0.015),
            (cx - 0.16, iy0 + 0.84, z_c + 0.015),
            (cx - 0.08, iy0 + 0.97, z_c + 0.015),
            (cx + 0.04, iy0 + 1.03, z_c + 0.015),
            (cx + 0.17, iy0 + 0.94, z_c + 0.012),
        ]
        add_curved_tube(
            body,
            mane_back,
            [
                (0.012, 0.130),
                (0.015, 0.148),
                (0.016, 0.150),
                (0.016, 0.140),
                (0.016, 0.125),
                (0.015, 0.105),
                (0.012, 0.068),
            ],
            "mane",
            sides=10,
        )
        # Flowing golden side locks on both left and right of her neck
        for dx_off, w_xy, part_m in (
            (-0.27, 0.072, "mane-lock"),
            (-0.15, 0.082, "mane"),
            (0.14, 0.068, "mane-lock"),
        ):
            lock_pts = [
                (cx + dx_off - 0.02, iy0 + 0.02, z_c + 0.016),
                (cx + dx_off + 0.01, iy0 + 0.28, z_c + 0.018),
                (cx + dx_off - 0.02, iy0 + 0.54, z_c + 0.018),
                (cx + dx_off + 0.02, iy0 + 0.78, z_c + 0.016),
            ]
            add_curved_tube(
                body,
                lock_pts,
                [(0.011, w_xy * 0.95), (0.012, w_xy), (0.012, w_xy * 0.85), (0.010, w_xy * 0.55)],
                part_m,
                sides=8,
            )

        # Broad dignified shoulders & chest bust seated cleanly inside the recessed sight opening
        add_ellipsoid(
            body,
            (cx + 0.01, iy0 + 0.145, z_c + 0.022),
            (0.38, 0.195, 0.024),
            "coat",
            u_segs=16,
            v_segs=8,
        )
        add_bevel_box(
            body, (cx - 0.355, iy0 + 0.016, z_c), (cx + 0.365, iy0 + 0.16, z_c + 0.032), "coat", bevel=0.008
        )

        # Proud, full arched equine neck rising cleanly into the cranium
        neck_pts = [
            (cx + 0.01, iy0 + 0.16, z_c + 0.026),
            (cx + 0.01, iy0 + 0.44, z_c + 0.028),
            (cx + 0.03, iy0 + 0.68, z_c + 0.030),
            (cx + 0.06, iy0 + 0.84, z_c + 0.030),
        ]
        add_curved_tube(
            body,
            neck_pts,
            [(0.020, 0.155), (0.022, 0.132), (0.022, 0.118), (0.022, 0.112)],
            "coat",
            sides=12,
        )

        # Sculpted equine head (cranium, cheek jowl, long noble equine nasal bridge & dark muzzle)
        add_ellipsoid(body, (cx + 0.07, iy0 + 0.83, z_c + 0.034), (0.140, 0.140, 0.026), "coat", u_segs=14, v_segs=7)
        add_ellipsoid(body, (cx + 0.06, iy0 + 0.72, z_c + 0.034), (0.115, 0.098, 0.024), "coat", u_segs=12, v_segs=6)
        snout_pts = [
            (cx + 0.09, iy0 + 0.83, z_c + 0.036),
            (cx + 0.18, iy0 + 0.70, z_c + 0.038),
            (cx + 0.25, iy0 + 0.58, z_c + 0.038),
        ]
        add_curved_tube(
            body,
            snout_pts,
            [(0.022, 0.096), (0.022, 0.076), (0.022, 0.068)],
            "coat",
            sides=12,
        )
        # Soft rounded chestnut-dark muzzle & nostril
        add_ellipsoid(
            body,
            (cx + 0.265, iy0 + 0.555, z_c + 0.042),
            (0.074, 0.072, 0.025),
            "muzzle",
            u_segs=12,
            v_segs=6,
            rot_xyz=(0, 0, -24),
        )
        add_ellipsoid(
            body, (cx + 0.295, iy0 + 0.568, z_c + 0.062), (0.016, 0.012, 0.007), "eyes", u_segs=8, v_segs=4
        )

        # Twin upright alert horse ears (chestnut outer + soft inner recess)
        for ex, ey, ez, tilt in (
            (cx + 0.12, iy0 + 0.99, z_c + 0.028, -0.025),
            (cx + 0.01, iy0 + 1.01, z_c + 0.036, 0.022),
        ):
            ear_pts = [
                (ex, ey - 0.06, ez),
                (ex + tilt * 0.5, ey + 0.03, ez),
                (ex + tilt, ey + 0.13, ez),
            ]
            add_curved_tube(
                body,
                ear_pts,
                [(0.014, 0.046), (0.012, 0.034), (0.005, 0.007)],
                "coat",
                sides=8,
            )

        # Sweeping foreground golden forelock & cascading mane curl over her neck & shoulder
        forelock = [
            (cx + 0.10, iy0 + 0.96, z_c + 0.044),
            (cx + 0.00, iy0 + 0.94, z_c + 0.048),
            (cx - 0.09, iy0 + 0.84, z_c + 0.048),
            (cx - 0.15, iy0 + 0.64, z_c + 0.046),
            (cx - 0.19, iy0 + 0.38, z_c + 0.045),
            (cx - 0.21, iy0 + 0.16, z_c + 0.044),
            (cx - 0.18, iy0 + 0.02, z_c + 0.042),
        ]
        add_curved_tube(
            body,
            forelock,
            [
                (0.014, 0.052),
                (0.016, 0.072),
                (0.016, 0.080),
                (0.016, 0.084),
                (0.015, 0.082),
                (0.015, 0.076),
                (0.014, 0.066),
            ],
            "mane",
            sides=10,
        )
        strand = [
            (cx + 0.06, iy0 + 0.92, z_c + 0.052),
            (cx - 0.03, iy0 + 0.78, z_c + 0.052),
            (cx - 0.10, iy0 + 0.50, z_c + 0.050),
            (cx - 0.12, iy0 + 0.22, z_c + 0.048),
        ]
        add_curved_tube(
            body,
            strand,
            [(0.010, 0.028), (0.011, 0.038), (0.011, 0.036), (0.010, 0.024)],
            "mane-lock",
            sides=8,
        )

        # Expressive portrait eye (crisp white sclera, calm dark pupil, warm catchlight, brow lid)
        ex, ey, ez = cx + 0.135, iy0 + 0.785, z_c + 0.056
        add_ellipsoid(body, (ex, ey, ez), (0.028, 0.024, 0.010), "paper-warm", u_segs=10, v_segs=5)
        add_ellipsoid(body, (ex + 0.007, ey - 0.002, ez + 0.007), (0.015, 0.016, 0.006), "eyes", u_segs=10, v_segs=5)
        add_ellipsoid(body, (ex + 0.001, ey + 0.006, ez + 0.012), (0.006, 0.006, 0.004), "bulb", u_segs=6, v_segs=4)
        add_curved_tube(
            body,
            [(ex - 0.028, ey + 0.014, ez + 0.008), (ex, ey + 0.022, ez + 0.010), (ex + 0.028, ey + 0.012, ez + 0.008)],
            [(0.006, 0.008), (0.007, 0.010), (0.005, 0.007)],
            "muzzle",
            sides=6,
        )

        # Bold ceremonial crimson sash of office across her shoulders + golden mayoral medal
        sash_pts = [
            (cx - 0.27, iy0 + 0.05, z_c + 0.042),
            (cx - 0.09, iy0 + 0.13, z_c + 0.046),
            (cx + 0.11, iy0 + 0.21, z_c + 0.046),
            (cx + 0.30, iy0 + 0.25, z_c + 0.040),
        ]
        add_curved_tube(
            body,
            sash_pts,
            [(0.014, 0.056), (0.015, 0.064), (0.015, 0.062), (0.013, 0.052)],
            "sash",
            sides=8,
        )
        add_ellipsoid(body, (cx + 0.06, iy0 + 0.18, z_c + 0.058), (0.056, 0.056, 0.014), "gilt", u_segs=10, v_segs=5)
        add_ellipsoid(body, (cx + 0.06, iy0 + 0.18, z_c + 0.068), (0.028, 0.028, 0.009), "lamp-amber", u_segs=8, v_segs=4)
        self.room.hotspot("portrait", body.finish("portrait"), strict=False)

    def charter(self) -> None:
        """Punland's founding charter, framed in carved gilt & mahogany on the wall between the
        door and the portrait: recessed mat, calligraphic ink heading & clauses, gilded town
        emblem, and an embossed crimson wax seal with flowing double silk ribbons."""
        wall = self.wall
        body = self._begin()
        x, y, w, h = CHARTER
        x0, x1 = self.wx(x - 8), self.wx(x + w + 8)
        y0, y1 = self.wy(y + h + 8), self.wy(y - 8)
        cx = 0.5 * (x0 + x1)

        # Stepped mitered gilt outer frame + mahogany inner fillet
        frame_prof = [
            (0.000, 0.000),
            (0.000, 0.038),
            (0.022, 0.054),
            (0.054, 0.054),
            (0.070, 0.038),
            (0.070, 0.000),
        ]
        add_moulded_frame(body, x0, x1, y0, y1, wall, frame_prof, "gilt", smooth=False)
        inner_prof = [
            (0.000, 0.000),
            (0.000, 0.038),
            (0.018, 0.034),
            (0.018, 0.000),
        ]
        add_moulded_frame(
            body, x0 + 0.068, x1 - 0.068, y0 + 0.068, y1 - 0.068, wall, inner_prof, "desk-top", smooth=False
        )
        # Corner brass pins
        for rx in (x0 + 0.036, x1 - 0.036):
            for ry in (y0 + 0.036, y1 - 0.036):
                add_ellipsoid(body, (rx, ry, wall + 0.054), (0.022, 0.022, 0.010), "lamp-amber", u_segs=8, v_segs=4)

        # Warm parchment sheet inside the frame + subtle cream inner mat border
        px0, px1 = x0 + 0.084, x1 - 0.084
        py0, py1 = y0 + 0.084, y1 - 0.084
        z_p = wall + 0.024
        add_bevel_box(body, (px0, py0, wall), (px1, py1, z_p), "paper-warm", bevel=0.0)
        add_bevel_box(
            body, (px0 + 0.045, py0 + 0.045, z_p), (px1 - 0.045, py1 - 0.045, z_p + 0.006), "paper", bevel=0.002
        )

        # Ornate charter crest, title bar, ruled border & varied calligraphic paragraphs
        z_ink = z_p + 0.006
        add_ellipsoid(body, (cx, py1 - 0.115, z_ink + 0.004), (0.042, 0.042, 0.008), "gilt", u_segs=10, v_segs=4)
        add_bevel_box(
            body, (cx - 0.21, py1 - 0.195, z_ink), (cx + 0.21, py1 - 0.165, z_ink + 0.006), "ink", bevel=0.0
        )
        # Paragraph text lines of natural varied lengths
        line_specs = [
            (0.04, 0.92),
            (0.00, 1.00),
            (0.00, 0.96),
            (0.00, 0.88),
            (0.00, 0.62),
        ]
        lx0, lx1 = px0 + 0.10, px1 - 0.10
        span = lx1 - lx0
        for row_i, (a, b) in enumerate(line_specs):
            ly = py1 - 0.265 - 0.068 * row_i
            add_bevel_box(
                body,
                (lx0 + span * a, ly - 0.009, z_ink),
                (lx0 + span * b, ly + 0.009, z_ink + 0.005),
                "ink",
                bevel=0.0,
            )
        # Signature line at bottom-left
        add_curved_tube(
            body,
            [
                (lx0 + 0.02, py0 + 0.14, z_ink + 0.004),
                (lx0 + 0.11, py0 + 0.165, z_ink + 0.004),
                (lx0 + 0.20, py0 + 0.135, z_ink + 0.004),
                (lx0 + 0.30, py0 + 0.155, z_ink + 0.004),
            ],
            [0.007, 0.008, 0.007, 0.005],
            "ink",
            sides=6,
        )

        # Embossed crimson wax seal + two flowing curved silk ribbons at bottom-right
        sx, sy = px1 - 0.185, py0 + 0.185
        for side in (-1, 1):
            rib_pts = [
                (sx + side * 0.012, sy - 0.02, z_ink + 0.007),
                (sx + side * 0.045, sy - 0.085, z_ink + 0.009),
                (sx + side * 0.072, sy - 0.155, z_ink + 0.007),
            ]
            add_curved_tube(
                body,
                rib_pts,
                [(0.020, 0.004), (0.024, 0.005), (0.022, 0.004)],
                "sash",
                sides=6,
            )
        # Raised scalloped wax seal rim + smooth stamped inner face + gold centre emboss
        add_ellipsoid(body, (sx, sy, z_ink + 0.010), (0.078, 0.078, 0.015), "seal", u_segs=14, v_segs=6)
        add_ellipsoid(body, (sx, sy, z_ink + 0.020), (0.056, 0.056, 0.010), "velvet-deep", u_segs=12, v_segs=5)
        add_ellipsoid(body, (sx, sy, z_ink + 0.025), (0.032, 0.032, 0.008), "seal", u_segs=10, v_segs=4)
        self.room.hotspot("charter", body.finish("charter"), strict=False)

    # --- The Grand Pedestal Desk & Tabletop Props. ---------------------------------------------

    def desk_front(self) -> float:
        return self.lens.depth_at(DESK_ROW)

    def desk_centre(self) -> float:
        front = self.desk_front()
        return (self.lens.at(DESK[0], 0, front).x + self.lens.at(DESK[1], 0, front).x) / 2

    def desk(self) -> None:
        """The Mayor's grand Victorian pedestal desk: multi-stepped ogee walnut desktop with a
        gold-tooled green leather writing blotter, twin drawer pedestals on stepped plinths with
        fluted corner stiles and swan-neck brass bail pulls, carved modesty panel with the framed
        MAYOR nameplate, and tabletop props (green-shaded brass banker's lamp, curled papers with
        wax seal, faceted inkwell & curved feather quill, turned town seal stamp & wax stick)."""
        lens = self.lens
        body = self._begin()
        front = self.desk_front()
        left, right = lens.at(DESK[0], 0, front).x, lens.at(DESK[1], 0, front).x
        back, top = front - DESK_DEPTH, DESK_HEIGHT
        middle = 0.5 * (left + right)

        # Stepped ogee overhanging desktop (lower cove trim + beveled main tabletop slab)
        add_bevel_box(
            body, (left - 0.03, top - 0.068, back - 0.02), (right + 0.03, top - 0.032, front + 0.032), "desk-dark", bevel=0.008
        )
        add_bevel_box(
            body, (left - 0.065, top - 0.038, back - 0.045), (right + 0.065, top, front + 0.062), "desk-top", bevel=0.012
        )

        # Recessed forest-green leather writing blotter with subtle gold-tooled border strips
        bx0, bx1 = left + 0.24, right - 0.24
        bz0, bz1 = back + 0.09, front - 0.075
        add_bevel_box(body, (bx0 - 0.018, top - 0.002, bz0 - 0.018), (bx1 + 0.018, top + 0.005, bz1 + 0.018), "gilt", bevel=0.002)
        add_bevel_box(body, (bx0, top, bz0), (bx1, top + 0.008, bz1), "leather", bevel=0.003)

        # Twin pedestals with stepped plinths, fluted corner stiles, side panels & moulded drawers
        ped_w = 0.74
        for x0, x1 in ((left, left + ped_w), (right - ped_w, right)):
            # Stepped dark plinth base (double step for heavy furniture weight)
            add_bevel_box(
                body, (x0 - 0.042, 0.0, back - 0.035), (x1 + 0.042, 0.052, front + 0.042), "plinth", bevel=0.008
            )
            add_bevel_box(
                body, (x0 - 0.022, 0.052, back - 0.018), (x1 + 0.022, 0.095, front + 0.022), "desk-dark", bevel=0.007
            )
            # Main pedestal carcass
            add_bevel_box(body, (x0, 0.095, back), (x1, top - 0.062, front), "desk", bevel=0.008)
            # Fluted decorative corner pilasters on the front of each pedestal
            for sx in (x0 + 0.028, x1 - 0.028):
                add_bevel_box(
                    body, (sx - 0.026, 0.095, front - 0.01), (sx + 0.026, top - 0.062, front + 0.020), "desk-top", bevel=0.006
                )
                add_bevel_box(
                    body, (sx - 0.008, 0.14, front + 0.016), (sx + 0.008, top - 0.10, front + 0.024), "desk-dark", bevel=0.002
                )
            # Recessed side decorative panel (visible in perspective and overview!)
            outer_x = x0 if x0 == left else x1
            sgn = -1 if x0 == left else 1
            add_bevel_box(
                body,
                (outer_x + (0 if sgn > 0 else -0.014), 0.17, back + 0.09),
                (outer_x + (0.014 if sgn > 0 else 0), top - 0.13, front - 0.09),
                "desk-top",
                bevel=0.005,
            )
            self.drawers(x0 + 0.056, x1 - 0.056, front)

        # Kneehole centre modesty panel, carved apron drawer & framed MAYOR nameplate
        kx0, kx1 = left + ped_w, right - ped_w
        z_mod = front - 0.12
        add_bevel_box(body, (kx0 - 0.01, 0.24, back + 0.08), (kx1 + 0.01, top - 0.062, z_mod), "desk", bevel=0.006)
        # Carved kneehole top frieze / shallow centre drawer under desktop
        add_bevel_box(
            body, (kx0, top - 0.175, z_mod - 0.01), (kx1, top - 0.062, front + 0.006), "desk-top", bevel=0.007
        )
        add_bevel_box(
            body, (kx0 + 0.04, top - 0.155, front), (kx1 - 0.04, top - 0.082, front + 0.018), "desk", bevel=0.005
        )
        # Brass pull on centre apron drawer
        self._bail_pull(middle, top - 0.118, front + 0.018, span=0.055)
        # Moulded decorative surround on the lower modesty panel framing the nameplate
        add_raised_panel(
            body,
            kx0 + 0.08,
            kx1 - 0.08,
            0.29,
            top - 0.20,
            z_mod,
            mould_w=0.022,
            bevel_w=0.025,
            depth_frame=0.014,
            depth_recess=0.003,
            depth_field=0.014,
            part_frame="desk-dark",
            part_bevel="desk-top",
            part_field="desk",
        )
        self.name_plate(middle, 0.5 * (0.29 + (top - 0.20)), z_mod + 0.015)
        desk_obj = body.finish("desk")
        print(
            f"mayors-office desk: desk_centre_x={middle:.4f}, desk_back_z={back:.4f}, "
            f"desk_front_z={front:.4f}, left={left:.4f}, right={right:.4f}, top={top:.4f}, wall_z={self.wall:.4f}"
        )

        # Rich tabletop storytelling props, each in its own tight bounding box
        y_top = top + 0.008
        self._begin()
        self.bankers_lamp(left + 0.36, y_top, back + 0.24)
        lamp_obj = self.body.finish("bankers-lamp")
        self._begin()
        self.papers(left + 0.88, y_top, front - 0.28)
        papers_obj = self.body.finish("papers")
        self._begin()
        self.stamp(middle + 0.48, y_top, front - 0.30)
        stamp_obj = self.body.finish("stamp")
        self._begin()
        self.inkwell(right - 0.48, y_top, front - 0.26)
        inkwell_obj = self.body.finish("inkwell")
        self.room.hotspot("desk", desk_obj, lamp_obj, papers_obj, stamp_obj, inkwell_obj, strict=False)

    def _bail_pull(self, cx: float, cy: float, z_face: float, span: float = 0.062) -> None:
        """Classic Victorian brass swan-neck drawer bail pull with backplate & twin rosettes."""
        body = self.body
        # Shaped brass escutcheon backplate
        add_bevel_box(
            body, (cx - span - 0.026, cy - 0.018, z_face), (cx + span + 0.026, cy + 0.018, z_face + 0.007), "brass", bevel=0.003
        )
        # Twin boss mounts
        for sx in (-1, 1):
            add_ellipsoid(body, (cx + sx * span, cy, z_face + 0.011), (0.013, 0.013, 0.009), "gilt", u_segs=8, v_segs=4)
        # Curved brass hanging bail loop
        bail = [
            (cx - span, cy, z_face + 0.012),
            (cx - span * 0.92, cy - 0.018, z_face + 0.028),
            (cx - span * 0.45, cy - 0.024, z_face + 0.032),
            (cx + span * 0.45, cy - 0.024, z_face + 0.032),
            (cx + span * 0.92, cy - 0.018, z_face + 0.028),
            (cx + span, cy, z_face + 0.012),
        ]
        add_curved_tube(body, bail, [0.0055, 0.006, 0.007, 0.007, 0.006, 0.0055], "gilt", sides=8)

    def drawers(self, left: float, right: float, front: float) -> None:
        """Four deeply moulded raised-panel drawer fronts per standing-desk pedestal, each with a
        sculpted brass swan-neck bail pull."""
        body, middle = self.body, 0.5 * (left + right)
        for low, high in ((0.125, 0.365), (0.395, 0.605), (0.635, 0.830), (0.860, 1.045)):
            add_bevel_box(body, (left, low, front - 0.004), (right, high, front + 0.018), "desk-top", bevel=0.006)
            add_bevel_box(
                body, (left + 0.028, low + 0.022, front + 0.014), (right - 0.028, high - 0.022, front + 0.026), "desk", bevel=0.005
            )
            self._bail_pull(middle, 0.5 * (low + high) + 0.006, front + 0.026, span=0.058)

    def name_plate(self, x: float, y: float, z: float) -> None:
        """Stepped brass-framed ebony plaque on the desk front with MAYOR in Bebas Neue gilt."""
        body = self.body
        add_bevel_box(body, (x - 0.39, y - 0.105, z), (x + 0.39, y + 0.105, z + 0.014), "brass", bevel=0.006)
        add_bevel_box(body, (x - 0.355, y - 0.078, z + 0.010), (x + 0.355, y + 0.078, z + 0.022), "plaque", bevel=0.004)
        for rx in (x - 0.37, x + 0.37):
            for ry in (y - 0.086, y + 0.086):
                add_ellipsoid(body, (rx, ry, z + 0.016), (0.010, 0.010, 0.006), "gilt", u_segs=6, v_segs=4)
        self.room.sign("name-plate", "MAYOR", "gilt", 0.095, (x, y, z + 0.025), spacing=1.35)

    def bankers_lamp(self, x: float, y: float, z: float) -> None:
        """Classic Victorian brass & emerald-glass banker's lamp on the desk's left corner:
        stepped turned brass foot, curved swan-neck arm, emerald curved hood & warm glowing bulb."""
        body = self.body
        # Turned stepped brass base
        add_lathe(
            body,
            x,
            z,
            [
                (y, 0.095),
                (y + 0.014, 0.092),
                (y + 0.022, 0.076),
                (y + 0.036, 0.068),
                (y + 0.046, 0.038),
                (y + 0.062, 0.022),
            ],
            "brass",
            sides=16,
        )
        # Curved brass stem rising & arching forward over the blotter
        stem = [
            (x, y + 0.056, z),
            (x - 0.01, y + 0.18, z - 0.025),
            (x + 0.01, y + 0.30, z - 0.015),
            (x + 0.05, y + 0.355, z + 0.045),
            (x + 0.09, y + 0.340, z + 0.085),
        ]
        add_curved_tube(body, stem, [0.014, 0.011, 0.010, 0.010, 0.012], "brass", sides=10)

        # Curved emerald-green cased glass banker's shade (angled gently towards the room/desk)
        sx, sy, sz = x + 0.09, y + 0.325, z + 0.095
        shade_hw = 0.125
        shade_r = 0.066
        ang_turn = math.radians(-18)  # turned slightly inward toward desk center
        ca, sa = math.cos(ang_turn), math.sin(ang_turn)
        rows, cols = 6, 11
        outer_g: list[list[Point]] = []
        inner_g: list[list[Point]] = []
        for r_i in range(rows):
            u = -shade_hw + 2 * shade_hw * r_i / (rows - 1)
            o_row: list[Point] = []
            i_row: list[Point] = []
            for c_i in range(cols):
                # Arc from back-bottom over top to front-lip
                theta = math.radians(-20 + 210 * c_i / (cols - 1))
                ly = shade_r * math.sin(theta)
                lz = shade_r * math.cos(theta)
                # Tilt shade slightly more open toward the room so warm light reads warmly
                tilt = math.radians(22)
                ty = ly * math.cos(tilt) - lz * math.sin(tilt)
                tz = ly * math.sin(tilt) + lz * math.cos(tilt)
                # Rotate around Y by ang_turn
                for r_off, target in ((0.008, o_row), (-0.004, i_row)):
                    nx = (shade_r + r_off) * math.cos(theta)
                    ny = (shade_r + r_off) * math.sin(theta)
                    ty2 = ny * math.cos(tilt) - nx * math.sin(tilt)
                    tz2 = ny * math.sin(tilt) + nx * math.cos(tilt)
                    wx = sx + u * ca + tz2 * sa
                    wz = sz - u * sa + tz2 * ca
                    target.append((wx, sy + ty2, wz))
            outer_g.append(o_row)
            inner_g.append(i_row)
        add_solid_sheet(body, outer_g, inner_g, "lamp-shade", smooth=True)

        # Brass end-cap pivots on the shade + warm luminous bulb peeking cleanly beneath front lip
        for end_u in (-shade_hw - 0.006, shade_hw + 0.006):
            add_ellipsoid(
                body, (sx + end_u * ca, sy + 0.01, sz - end_u * sa), (0.015, 0.022, 0.022), "gilt", u_segs=8, v_segs=4
            )
        add_ellipsoid(body, (sx, sy - 0.036, sz + 0.022), (0.086, 0.036, 0.036), "bulb", u_segs=12, v_segs=6, rot_xyz=(0, -18, 0))
        add_ellipsoid(body, (sx, sy - 0.022, sz + 0.012), (0.104, 0.030, 0.030), "window-glow", u_segs=10, v_segs=5, rot_xyz=(0, -18, 0))
        add_curved_tube(
            body,
            [(sx + 0.04, sy - 0.01, sz - 0.01), (sx + 0.045, sy - 0.11, sz - 0.01)],
            [0.003, 0.003],
            "gilt",
            sides=6,
        )
        add_ellipsoid(body, (sx + 0.045, sy - 0.12, sz - 0.01), (0.009, 0.014, 0.009), "gilt", u_segs=6, v_segs=4)

    def papers(self, x: float, y: float, z: float) -> None:
        """A tidy-yet-busy stack of official decrees, slightly askew, top sheet gently curled
        with an embossed red wax seal."""
        body = self.body
        for i, (turn, part) in enumerate(((2, "paper"), (8, "paper"), (-4, "paper"), (11, "paper-warm"))):
            t = math.radians(turn)
            ct, st = math.cos(t), math.sin(t)
            base_y = y + 0.009 * i
            # Gentle curl upward at the front-right corner on the top sheet
            curl = 0.018 if i == 3 else 0.004
            outer_g: list[list[Point]] = []
            inner_g: list[list[Point]] = []
            for r_i in range(4):
                u = -0.155 + 0.310 * r_i / 3
                o_row: list[Point] = []
                i_row: list[Point] = []
                for c_i in range(4):
                    s = -0.115 + 0.230 * c_i / 3
                    lift = curl * max(0.0, (u + 0.05) / 0.21) ** 2 * max(0.0, (s + 0.04) / 0.16) ** 2
                    px = x + u * ct + s * st
                    pz = z - u * st + s * ct
                    o_row.append((px, base_y + 0.007 + lift, pz))
                    i_row.append((px, base_y + lift, pz))
                outer_g.append(o_row)
                inner_g.append(i_row)
            add_solid_sheet(body, outer_g, inner_g, part, smooth=(i == 3))
        # Tiny crimson wax seal on top decree
        add_ellipsoid(body, (x + 0.075, y + 0.036, z + 0.045), (0.022, 0.008, 0.022), "seal", u_segs=10, v_segs=4)

    def inkwell(self, x: float, y: float, z: float) -> None:
        """A faceted glass-and-brass inkwell on a small brass tray with a gracefully arched
        parchment feather quill standing in it."""
        body = self.body
        # Small oval brass tray underneath
        add_lathe(body, x, z, [(y, 0.078), (y + 0.008, 0.082), (y + 0.012, 0.068)], "brass", sides=14)
        # Octagonal inkpot body + stepped brass collar
        add_lathe(
            body,
            x,
            z,
            [
                (y + 0.010, 0.052),
                (y + 0.048, 0.050),
                (y + 0.068, 0.036),
                (y + 0.076, 0.024),
            ],
            "ink",
            sides=8,
            smooth=False,
        )
        add_lathe(
            body,
            x,
            z,
            [(y + 0.072, 0.026), (y + 0.082, 0.032), (y + 0.092, 0.024)],
            "gilt",
            sides=12,
        )
        # Gracefully arched feather quill shaft
        shaft = [
            (x, y + 0.06, z),
            (x - 0.018, y + 0.14, z - 0.012),
            (x - 0.048, y + 0.24, z - 0.026),
            (x - 0.095, y + 0.34, z - 0.038),
            (x - 0.145, y + 0.40, z - 0.048),
        ]
        add_curved_tube(body, shaft, [0.004, 0.0045, 0.004, 0.0032, 0.002], "paper-warm", sides=6)
        # Sculpted lenticular curved feather vane along the upper shaft
        vane_spine = shaft[1:]
        add_curved_tube(
            body,
            vane_spine,
            [(0.006, 0.016), (0.008, 0.034), (0.007, 0.030), (0.004, 0.008)],
            "paper-warm",
            sides=8,
            up_hint=(0.0, 0.0, 1.0),
        )

    def stamp(self, x: float, y: float, z: float) -> None:
        """Punland's town seal stamp: turned brass die foot on a little brass saucer, turned
        ergonomic mahogany handle with a rounded finial knob, and a crimson sealing-wax stick."""
        body = self.body
        add_lathe(
            body,
            x,
            z,
            [
                (y, 0.056),
                (y + 0.014, 0.054),
                (y + 0.026, 0.048),
                (y + 0.036, 0.036),
                (y + 0.046, 0.024),
            ],
            "brass",
            sides=16,
        )
        add_lathe(
            body,
            x,
            z,
            [
                (y + 0.044, 0.022),
                (y + 0.068, 0.018),
                (y + 0.105, 0.024),
                (y + 0.132, 0.018),
                (y + 0.152, 0.036),
                (y + 0.174, 0.042),
                (y + 0.194, 0.032),
                (y + 0.205, 0.012),
            ],
            "chair",
            sides=16,
        )
        # Crimson sealing-wax stick & sealed official cream envelope beside the stamp
        add_curved_tube(
            body,
            [(x - 0.13, y + 0.010, z + 0.06), (x - 0.06, y + 0.010, z + 0.095)],
            [0.009, 0.009],
            "seal",
            sides=6,
            smooth=False,
        )
        add_bevel_box(body, (x + 0.08, y, z + 0.03), (x + 0.25, y + 0.011, z + 0.14), "paper-warm", bevel=0.003)
        add_ellipsoid(body, (x + 0.165, y + 0.013, z + 0.085), (0.018, 0.006, 0.018), "seal", u_segs=8, v_segs=4)

    # --- The High-Backed Winged Executive Chair. -----------------------------------------------

    def chair(self) -> None:
        """The Mayor's grand high-backed winged executive chair rising proudly behind the desk:
        curved mahogany backrest frame with carved Victorian scroll crest & gilt medallion,
        winged mahogany side cheeks, domed button-tufted crimson velvet backrest, curved padded
        armrests on turned spindles, plump velvet seat cushion, and turned legs."""
        body = self._begin()
        cx = self.desk_centre()
        back = self.wall + 0.14
        seat = 0.50
        # The cushion's front edge, toward the desk and the room.
        self.room.seat("chair", (cx, seat + 0.08, back + 0.55), kind="chair")

        # Curved mahogany backrest uprights & sculpted arched Victorian crest rail (clean gap below portrait)
        for sx in (-1, 1):
            stile = [
                (cx + sx * 0.34, 0.0, back - 0.02),
                (cx + sx * 0.34, seat, back + 0.01),
                (cx + sx * 0.36, 0.88, back + 0.02),
                (cx + sx * 0.37, 1.15, back + 0.01),
                (cx + sx * 0.34, 1.27, back),
            ]
            add_curved_tube(body, stile, [0.028, 0.032, 0.036, 0.038, 0.034], "chair", sides=10)
            wing_o = [
                [(cx + sx * 0.35, 0.70, back + 0.02), (cx + sx * 0.38, 0.70, back + 0.15)],
                [(cx + sx * 0.37, 0.96, back + 0.02), (cx + sx * 0.42, 0.96, back + 0.19)],
                [(cx + sx * 0.35, 1.21, back + 0.01), (cx + sx * 0.38, 1.18, back + 0.14)],
            ]
            wing_i = [
                [(cx + sx * 0.31, 0.70, back + 0.02), (cx + sx * 0.34, 0.70, back + 0.14)],
                [(cx + sx * 0.33, 0.96, back + 0.02), (cx + sx * 0.38, 0.96, back + 0.18)],
                [(cx + sx * 0.31, 1.21, back + 0.01), (cx + sx * 0.34, 1.18, back + 0.13)],
            ]
            add_solid_sheet(body, wing_o, wing_i, "chair", smooth=True)
            add_lathe(
                body,
                cx + sx * 0.36,
                back + 0.02,
                [(1.25, 0.024), (1.28, 0.034), (1.32, 0.028), (1.35, 0.012)],
                "gilt",
                sides=10,
            )

        # Arched Victorian mahogany top crest rail sweeping across the crown
        arch_pts: list[Point] = []
        arch_rads: list[tuple[float, float]] = []
        for k in range(11):
            t = -1.0 + 2.0 * k / 10
            ax = cx + 0.35 * t
            ay = 1.25 + 0.125 * (1.0 - t * t) ** 0.85
            az = back + 0.015
            arch_pts.append((ax, ay, az))
            arch_rads.append((0.042, 0.032 + 0.016 * (1.0 - t * t)))
        add_curved_tube(body, arch_pts, arch_rads, "chair", sides=10)

        # Carved gilded civic shell crest ornament crowning the chair's centre peak
        add_ellipsoid(body, (cx, 1.385, back + 0.038), (0.135, 0.064, 0.032), "gilt", u_segs=14, v_segs=6)
        add_ellipsoid(body, (cx, 1.425, back + 0.042), (0.058, 0.042, 0.026), "gilt", u_segs=10, v_segs=5)
        add_ellipsoid(body, (cx, 1.380, back + 0.060), (0.044, 0.032, 0.015), "lamp-amber", u_segs=10, v_segs=5)

        # Solid wooden back panel behind the velvet cushion
        add_bevel_box(body, (cx - 0.34, seat - 0.05, back - 0.02), (cx + 0.34, 1.25, back + 0.055), "chair", bevel=0.010)

        # Domed plush crimson velvet backrest cushion (smooth puffed profile + subtle recessed tufts)
        rows, cols = 10, 10
        outer_c: list[list[Point]] = []
        inner_c: list[list[Point]] = []
        for r_i in range(rows):
            v = r_i / (rows - 1)
            yy = (seat + 0.06) + (1.25 - (seat + 0.06)) * v
            half_w = 0.315 * (1.0 - 0.08 * max(0.0, (v - 0.72) / 0.28) ** 2)
            o_row: list[Point] = []
            i_row: list[Point] = []
            for c_i in range(cols):
                u = -1.0 + 2.0 * c_i / (cols - 1)
                xx = cx + half_w * u
                arch_lift = 0.088 * (1.0 - u * u) * max(0.0, (v - 0.65) / 0.35)
                puff = 0.065 * math.sin(v * math.pi) * math.cos(u * math.pi * 0.48)
                o_row.append((xx, yy + arch_lift, back + 0.052 + puff))
                i_row.append((xx, yy + arch_lift, back + 0.042))
            outer_c.append(o_row)
            inner_c.append(i_row)
        add_solid_sheet(body, outer_c, inner_c, "velvet", smooth=True)

        # Understated deep-velvet diamond tuft dimples with subtle brass button centres
        for ty, xs in ((1.15, (-0.13, 0.0, 0.13)), (1.02, (-0.07, 0.07)), (0.90, (-0.13, 0.0, 0.13))):
            for bx in xs:
                add_ellipsoid(body, (cx + bx, ty, back + 0.109), (0.018, 0.018, 0.008), "velvet-deep", u_segs=8, v_segs=4)
                add_ellipsoid(body, (cx + bx, ty, back + 0.115), (0.008, 0.008, 0.006), "brass", u_segs=8, v_segs=4)

        # Rounded crimson seat frame & plump upholstered seat cushion
        add_bevel_box(body, (cx - 0.36, seat - 0.08, back + 0.03), (cx + 0.36, seat - 0.01, back + 0.56), "chair", bevel=0.012)
        add_bevel_box(
            body, (cx - 0.34, seat - 0.01, back + 0.05), (cx + 0.34, seat + 0.08, back + 0.55), "velvet", bevel=0.028, segs=2, smooth=True
        )

        # Curved mahogany armrests with velvet elbow pads & turned front legs
        for sx in (-1, 1):
            arm_pts = [
                (cx + sx * 0.34, seat + 0.24, back + 0.04),
                (cx + sx * 0.38, seat + 0.25, back + 0.26),
                (cx + sx * 0.37, seat + 0.23, back + 0.48),
                (cx + sx * 0.35, seat + 0.19, back + 0.54),
            ]
            add_curved_tube(body, arm_pts, [0.024, 0.028, 0.026, 0.022], "chair", sides=10)
            # Turned front armrest post
            add_lathe(
                body,
                cx + sx * 0.35,
                back + 0.49,
                [(seat - 0.02, 0.024), (seat + 0.08, 0.018), (seat + 0.14, 0.026), (seat + 0.22, 0.018)],
                "chair",
                sides=10,
            )
            # Turned mahogany front leg + brass foot
            add_lathe(
                body,
                cx + sx * 0.32,
                back + 0.51,
                [(0.0, 0.020), (0.04, 0.024)],
                "brass",
                sides=10,
            )
            add_lathe(
                body,
                cx + sx * 0.32,
                back + 0.51,
                [(0.04, 0.022), (0.18, 0.028), (0.32, 0.024), (0.38, 0.034), (seat - 0.07, 0.030)],
                "chair",
                sides=12,
            )
        body.finish("chair")

    def visitor_chair(self) -> None:
        """A visitor's chair on the rug in front of the desk (`seat_visitor-chair`), facing the
        Mayor across it: a smaller cousin of hers, turned mahogany legs, a crimson velvet seat and
        a velvet back on a mahogany frame with a gilt finial each side, its back to the room."""
        body = self._begin()
        cx, cz = VISITOR
        seat, half, depth = 0.46, 0.25, 0.44
        front, back = cz - depth / 2, cz + depth / 2
        # The seat's front edge, toward the desk (-Z).
        self.room.seat("visitor-chair", (cx, seat + 0.06, front), facing=180, kind="chair")
        # Turned legs, the back two rising into the back's uprights.
        for sx in (-1, 1):
            add_lathe(
                body,
                cx + sx * (half - 0.04),
                front + 0.04,
                [(0.0, 0.016), (0.02, 0.022), (0.16, 0.017), (0.26, 0.024), (seat - 0.05, 0.02)],
                "chair",
                sides=10,
            )
            add_lathe(body, cx + sx * (half - 0.04), front + 0.04, [(0.0, 0.019), (0.012, 0.019)], "brass", sides=10)
            add_lathe(
                body,
                cx + sx * (half - 0.03),
                back - 0.03,
                [(0.0, 0.016), (0.02, 0.022), (0.2, 0.018), (seat, 0.022), (0.95, 0.02), (0.96, 0.0)],
                "chair",
                sides=10,
            )
            add_ellipsoid(body, (cx + sx * (half - 0.03), 0.985, back - 0.03), (0.03, 0.035, 0.03), "gilt", u_segs=8, v_segs=4)
        # The seat rail and its plump velvet cushion.
        add_bevel_box(body, (cx - half, seat - 0.08, front), (cx + half, seat - 0.01, back), "chair", bevel=0.01)
        add_bevel_box(
            body, (cx - half + 0.02, seat - 0.01, front + 0.01), (cx + half - 0.02, seat + 0.06, back - 0.02), "velvet", bevel=0.022, smooth=True
        )
        # The back: a mahogany frame toward the room, its velvet pad toward the desk, a shaped top rail.
        add_bevel_box(body, (cx - half + 0.03, seat + 0.1, back - 0.045), (cx + half - 0.03, 0.9, back - 0.015), "chair", bevel=0.01)
        add_bevel_box(body, (cx - half + 0.05, seat + 0.13, back - 0.065), (cx + half - 0.05, 0.86, back - 0.04), "velvet", bevel=0.015, smooth=True)
        add_bevel_box(body, (cx - half + 0.01, 0.88, back - 0.05), (cx + half - 0.01, 0.94, back - 0.01), "chair", bevel=0.015)
        body.finish("visitor-chair")

    # --- Ceremonial Punland Flag on Turned Brass-and-Ebony Pole. -------------------------------

    def flag(self) -> None:
        """Punland's ceremonial flag beside the desk & Mayor: stepped turned brass floor stand,
        tapered dark pole, ornate gilded spearhead finial with braided gold cords & hanging
        tassels, fluidly draped sinusoidal crimson cloth folds, sculpted gold bullion fringe,
        and Punland's raised golden civic sun emblem."""
        lens = self.lens
        body = self._begin()
        z = self.wall + POLE_OUT
        pole = lens.at(POLE, 0, z)
        px = pole.x
        top = lens.at(POLE, 100, z).y

        # Stepped turned brass pedestal floor stand
        add_lathe(
            body,
            px,
            z,
            [
                (0.000, 0.185),
                (0.022, 0.182),
                (0.036, 0.155),
                (0.058, 0.145),
                (0.078, 0.105),
                (0.110, 0.072),
                (0.145, 0.042),
                (0.175, 0.038),
            ],
            "brass",
            sides=18,
        )
        # Tapered dark polished ceremonial staff + decorative mid-staff brass ferrule ring
        add_lathe(body, px, z, [(0.17, 0.029), (top, 0.023)], "flagpole", sides=14)
        add_lathe(
            body,
            px,
            z,
            [(1.50, 0.029), (1.52, 0.036), (1.56, 0.036), (1.58, 0.029)],
            "brass",
            sides=14,
        )

        # Ornate turned brass collar & sculpted diamond-blade gilded spearhead finial
        add_lathe(
            body,
            px,
            z,
            [
                (top - 0.02, 0.025),
                (top + 0.01, 0.044),
                (top + 0.04, 0.048),
                (top + 0.068, 0.026),
                (top + 0.088, 0.020),
            ],
            "gilt",
            sides=14,
        )
        # Sculpted four-faceted Victorian lance head
        lance_rings = [
            [(px - 0.016, top + 0.085, z), (px, top + 0.085, z + 0.012), (px + 0.016, top + 0.085, z), (px, top + 0.085, z - 0.012)],
            [(px - 0.052, top + 0.145, z), (px, top + 0.145, z + 0.022), (px + 0.052, top + 0.145, z), (px, top + 0.145, z - 0.022)],
            [(px - 0.036, top + 0.215, z), (px, top + 0.215, z + 0.015), (px + 0.036, top + 0.215, z), (px, top + 0.215, z - 0.015)],
            [(px - 0.012, top + 0.275, z), (px, top + 0.275, z + 0.006), (px + 0.012, top + 0.275, z), (px, top + 0.275, z - 0.006)],
        ]
        add_loft(body, lance_rings, "gilt", smooth=False, pole_end=(px, top + 0.315, z))

        # Flag dimensions & fluid sinusoidal draped cloth surface
        fx, fy, fw, fh = FLAG
        y_high, y_low = lens.at(fx, fy, z).y, lens.at(fx, fy + fh, z).y
        x_near = px - 0.025
        x_far = lens.at(fx, fy, z).x

        # Subtle brass horizontal banner crossbar & end finial holding the flag neatly unfurled
        add_curved_tube(
            body, [(x_far - 0.04, y_high + 0.022, z), (px + 0.01, y_high + 0.022, z)], [0.011, 0.011], "brass", sides=10
        )
        add_ellipsoid(body, (x_far - 0.055, y_high + 0.022, z), (0.024, 0.020, 0.020), "gilt", u_segs=10, v_segs=5)

        def cloth_z(u: float, v: float) -> float:
            """Smooth multi-harmonic ceremonial cloth drape displacement in Z."""
            # u: 0 at pole -> 1 at outer edge; v: 0 at top -> 1 at hem
            amp = (0.015 + 0.048 * (v ** 0.7)) * (0.35 + 0.65 * math.sin(u * math.pi * 0.88))
            return z + amp * math.sin(u * math.pi * 3.6 + 0.45 * v) + 0.016 * math.sin(u * math.pi * 1.4)

        def cloth_x(u: float, v: float) -> float:
            """Gentle gravity gather pulling the outer cloth edge slightly inward near the hem."""
            taper = 1.0 - 0.065 * (v ** 1.3)
            return x_near + (x_far - x_near) * u * taper

        rows, cols = 12, 16
        outer_g: list[list[Point]] = []
        inner_g: list[list[Point]] = []
        for r_i in range(rows):
            v = r_i / (rows - 1)
            yy = y_high + (y_low - y_high) * v
            o_row: list[Point] = []
            i_row: list[Point] = []
            for c_i in range(cols):
                u = c_i / (cols - 1)
                xx = cloth_x(u, v)
                zz = cloth_z(u, v)
                o_row.append((xx, yy, zz + 0.007))
                i_row.append((xx, yy, zz - 0.007))
            outer_g.append(o_row)
            inner_g.append(i_row)
        add_solid_sheet(body, outer_g, inner_g, "flag", smooth=True)

        # Gold bullion fringe ribbon curving seamlessly along the bottom hem of the flag
        fr_o: list[list[Point]] = []
        fr_i: list[list[Point]] = []
        for r_i, dy_f in enumerate((0.005, -0.028, -0.068)):
            o_row = []
            i_row = []
            for c_i in range(cols):
                u = c_i / (cols - 1)
                xx = cloth_x(u, 1.0 + abs(dy_f) * 0.25)
                zz = cloth_z(u, 1.0) + 0.004 * math.sin(u * math.pi * 14) * (r_i > 0)
                o_row.append((xx, y_low + dy_f, zz + 0.009))
                i_row.append((xx, y_low + dy_f, zz - 0.009))
            fr_o.append(o_row)
            fr_i.append(i_row)
        add_solid_sheet(body, fr_o, fr_i, "gilt", smooth=True)

        # Conformal subdivided Punland golden civic sun emblem hugging the waving cloth surface
        # with exact tapered u inversion & clean clearance above the +0.007 cloth surface (ZERO poke!)
        u_c, v_c = 0.50, 0.48
        cx_em = cloth_x(u_c, v_c)
        cy_em = y_high + (y_low - y_high) * v_c
        span_x = abs(x_far - x_near)
        span_y = abs(y_high - y_low)

        def add_conformal_disc(rad: float, dz_lift: float, part_e: str, segs_e: int = 20) -> None:
            def pt_on_cloth(rx: float, ry: float, dz: float) -> Point:
                ex, ey = cx_em + rx, cy_em + ry
                ev = max(0.0, min(1.0, (y_high - ey) / max(1e-4, span_y)))
                taper = 1.0 - 0.065 * (ev ** 1.3)
                eu = max(0.0, min(1.0, (x_near - ex) / max(1e-4, span_x * taper)))
                return (ex, ey, cloth_z(eu, ev) + dz)

            r_mid = rad * 0.55
            ring_outer_b = [
                pt_on_cloth(rad * math.cos(2 * math.pi * i / segs_e), rad * math.sin(2 * math.pi * i / segs_e), 0.010)
                for i in range(segs_e)
            ]
            ring_outer_f = [
                pt_on_cloth(rad * math.cos(2 * math.pi * i / segs_e), rad * math.sin(2 * math.pi * i / segs_e), dz_lift)
                for i in range(segs_e)
            ]
            ring_mid_f = [
                pt_on_cloth(r_mid * math.cos(2 * math.pi * i / segs_e), r_mid * math.sin(2 * math.pi * i / segs_e), dz_lift + 0.003)
                for i in range(segs_e)
            ]
            pole_c = pt_on_cloth(0.0, 0.0, dz_lift + 0.005)
            add_loft(
                body,
                [ring_outer_b, ring_outer_f, ring_mid_f],
                part_e,
                cap_start=False,
                cap_end=True,
                pole_end=pole_c,
                smooth=True,
            )

        add_conformal_disc(0.185, 0.022, "gilt", segs_e=20)
        add_conformal_disc(0.132, 0.028, "lamp-amber", segs_e=18)
        add_conformal_disc(0.098, 0.034, "gilt", segs_e=16)

        # Braided ceremonial gold cords & twin hanging tassels draping down from beneath the spearhead
        for sx, drop, sway in ((-1, 0.42, -0.10), (1, 0.56, 0.08)):
            cord = [
                (px, top + 0.01, z + 0.02),
                (px + sway * 0.45, top - drop * 0.35, z + 0.055),
                (px + sway * 0.85, top - drop * 0.72, z + 0.062),
                (px + sway, top - drop, z + 0.048),
            ]
            add_curved_tube(body, cord, [0.008, 0.008, 0.008, 0.008], "gilt", sides=8)
            tx, ty, tz = cord[-1]
            add_lathe(
                body,
                tx,
                tz,
                [
                    (ty - 0.145, 0.028),
                    (ty - 0.065, 0.018),
                    (ty - 0.032, 0.024),
                    (ty, 0.012),
                ],
                "gilt",
                sides=10,
            )
        self.room.hotspot("flag", body.finish("flag"), strict=False)

    # --- Left-Bay Mahogany Hall Console, Potted Parlor Fern & Civic Ledgers. -------------------

    def console(self) -> None:
        """Stately carved mahogany hall console table tucked neatly against the wainscot beneath
        Punland's charter (well behind the walkable line), topped with a lush potted Victorian
        parlor fern, bound civic ledgers, and a brass mantel clock."""
        wall = self.wall
        body = self._begin()
        x0, x1 = -2.62, -1.38
        z0, z1 = wall + 0.04, wall + 0.44
        top_y = 0.76

        # Moulded mahogany tabletop with stepped cornice lip
        add_bevel_box(body, (x0 - 0.03, top_y - 0.042, z0 - 0.01), (x1 + 0.03, top_y, z1 + 0.035), "desk-top", bevel=0.010)
        # Apron cabinet with twin drawers & brass pulls
        add_bevel_box(body, (x0 + 0.02, top_y - 0.175, z0 + 0.02), (x1 - 0.02, top_y - 0.040, z1 - 0.01), "desk", bevel=0.006)
        mid_x = 0.5 * (x0 + x1)
        for dx0, dx1 in ((x0 + 0.06, mid_x - 0.025), (mid_x + 0.025, x1 - 0.06)):
            add_bevel_box(
                body, (dx0, top_y - 0.155, z1 - 0.015), (dx1, top_y - 0.060, z1 + 0.006), "desk-top", bevel=0.005
            )
            add_ellipsoid(
                body, (0.5 * (dx0 + dx1), top_y - 0.108, z1 + 0.014), (0.018, 0.018, 0.014), "gilt", u_segs=8, v_segs=4
            )
        # Lower stretcher display shelf
        add_bevel_box(body, (x0 + 0.04, 0.17, z0 + 0.04), (x1 - 0.04, 0.205, z1 - 0.03), "desk-top", bevel=0.007)

        # Four turned tapered Victorian mahogany legs with brass sabots
        for lx in (x0 + 0.065, x1 - 0.065):
            for lz in (z0 + 0.065, z1 - 0.055):
                add_lathe(body, lx, lz, [(0.0, 0.018), (0.045, 0.022)], "brass", sides=10)
                add_lathe(
                    body,
                    lx,
                    lz,
                    [
                        (0.045, 0.020),
                        (0.18, 0.028),
                        (0.22, 0.034),
                        (0.32, 0.024),
                        (0.52, 0.032),
                        (0.58, 0.038),
                        (top_y - 0.16, 0.032),
                    ],
                    "desk-dark",
                    sides=12,
                )

        # Potted Victorian parlor fern (shifted cleanly right of Paws's ears for crisp silhouette!)
        px, pz = x0 + 0.40, 0.5 * (z0 + z1) + 0.02
        add_lathe(
            body,
            px,
            pz,
            [
                (top_y, 0.095),
                (top_y + 0.024, 0.102),
                (top_y + 0.055, 0.088),
                (top_y + 0.145, 0.142),
                (top_y + 0.225, 0.152),
                (top_y + 0.265, 0.132),
                (top_y + 0.288, 0.158),
                (top_y + 0.305, 0.150),
            ],
            "pot",
            sides=16,
        )
        # Brass decorative rim rings on the ceramic urn
        for ry, rr in ((top_y + 0.278, 0.162), (top_y + 0.145, 0.146)):
            add_lathe(body, px, pz, [(ry - 0.008, rr), (ry + 0.008, rr)], "brass", sides=16, cap_bottom=False, cap_top=False)
        # Dark soil mound
        add_ellipsoid(body, (px, top_y + 0.295, pz), (0.125, 0.028, 0.125), "cornice", u_segs=12, v_segs=4)

        # 12 gracefully arching sculpted parlor-fern fronds radiating organically in two tiers
        frond_specs = [
            # (azimuth_deg, reach, height, droop, width, material)
            (15, 0.34, 0.24, 0.12, 0.052, "leaf"),
            (55, 0.30, 0.32, 0.08, 0.048, "leaf-dark"),
            (95, 0.26, 0.36, 0.06, 0.046, "leaf"),
            (135, 0.32, 0.30, 0.10, 0.050, "leaf"),
            (172, 0.35, 0.22, 0.13, 0.054, "leaf-dark"),
            (215, 0.28, 0.20, 0.11, 0.046, "leaf"),
            (320, 0.31, 0.21, 0.12, 0.048, "leaf-dark"),
            # Upper upright crown fronds
            (32, 0.22, 0.44, 0.04, 0.042, "leaf"),
            (82, 0.18, 0.48, 0.02, 0.040, "leaf"),
            (148, 0.21, 0.45, 0.04, 0.042, "leaf-dark"),
            (260, 0.16, 0.40, 0.03, 0.038, "leaf-dark"),
            (350, 0.24, 0.38, 0.05, 0.044, "leaf"),
        ]
        y_soil = top_y + 0.295
        for az_deg, reach, fh, droop, fw, fpart in frond_specs:
            a = math.radians(az_deg)
            ca, sa = math.cos(a), math.sin(a)
            spine: list[Point] = []
            rads: list[tuple[float, float]] = []
            for k in range(6):
                t = k / 5
                r_dist = reach * (t ** 0.92)
                fy = y_soil + fh * math.sin(t * math.pi * 0.68) - droop * (t ** 2.2)
                spine.append((px + r_dist * ca, fy, pz + r_dist * sa))
                blade_w = fw * math.sin(max(0.08, t) * math.pi * 0.92)
                rads.append((0.006, max(0.005, blade_w)))
            add_curved_tube(body, spine, rads, fpart, sides=6, up_hint=(0.0, 1.0, 0.0))

        # Stacked bound municipal volumes + vintage arched brass mantel clock on right half
        bx, bz = x1 - 0.36, 0.5 * (z0 + z1) + 0.02
        book_stack = [
            (0.00, 0.048, 0.15, 0.105, 4, "book-blue"),
            (0.048, 0.092, 0.14, 0.098, -7, "book-red"),
            (0.092, 0.132, 0.13, 0.092, 6, "book-green"),
        ]
        for y0_b, y1_b, hw_b, hd_b, turn_b, part_b in book_stack:
            add_bevel_box(
                body,
                (bx - hw_b, top_y + y0_b, bz - hd_b),
                (bx + hw_b, top_y + y1_b, bz + hd_b),
                part_b,
                bevel=0.005,
            )
            # Cream pages peeking on the right & front fore-edge
            add_bevel_box(
                body,
                (bx - hw_b + 0.012, top_y + y0_b + 0.006, bz - hd_b + 0.010),
                (bx + hw_b + 0.004, top_y + y1_b - 0.006, bz + hd_b - 0.010),
                "paper",
                bevel=0.002,
            )

        # Arched Victorian brass & mahogany mantel clock beside the stack
        ck_x, ck_z = x1 - 0.13, bz - 0.01
        add_bevel_box(body, (ck_x - 0.10, top_y, ck_z - 0.055), (ck_x + 0.10, top_y + 0.035, ck_z + 0.055), "plinth", bevel=0.005)
        add_bevel_box(body, (ck_x - 0.082, top_y + 0.035, ck_z - 0.045), (ck_x + 0.082, top_y + 0.185, ck_z + 0.045), "desk-top", bevel=0.008)
        add_ellipsoid(body, (ck_x, top_y + 0.185, ck_z), (0.082, 0.068, 0.045), "desk-top", u_segs=12, v_segs=6)
        # Cream clock dial with brass bezel & tiny dark hands
        add_ellipsoid(body, (ck_x, top_y + 0.145, ck_z + 0.045), (0.056, 0.056, 0.010), "gilt", u_segs=12, v_segs=4)
        add_ellipsoid(body, (ck_x, top_y + 0.145, ck_z + 0.052), (0.046, 0.046, 0.007), "paper-warm", u_segs=12, v_segs=4)
        add_curved_tube(
            body,
            [(ck_x, top_y + 0.145, ck_z + 0.058), (ck_x, top_y + 0.178, ck_z + 0.058)],
            [0.004, 0.003],
            "ink",
            sides=4,
        )
        add_curved_tube(
            body,
            [(ck_x, top_y + 0.145, ck_z + 0.058), (ck_x + 0.025, top_y + 0.155, ck_z + 0.058)],
            [0.004, 0.003],
            "ink",
            sides=4,
        )

        # Extra neat stack of bound volumes on the console's lower stretcher shelf
        for i, (sx_b, h_b, col_b) in enumerate(((x0 + 0.28, 0.24, "book-ochre"), (x0 + 0.34, 0.22, "book-violet"), (x0 + 0.40, 0.25, "book-blue"), (x0 + 0.46, 0.21, "book-teal"))):
            add_bevel_box(body, (sx_b, 0.205, z0 + 0.09), (sx_b + 0.052, 0.205 + h_b, z1 - 0.07), col_b, bevel=0.004)
        body.finish("console")

    # --- Far-Right Tall Carved Mahogany Civic Bookcase. ----------------------------------------

    def bookcase(self) -> None:
        """Tall Victorian mahogany civic bookcase anchoring the far-right bay (matching the green
        door's height on the far left), with lower panelled cabinet doors, upper moulded shelves,
        colourful bound volumes, rolled parchment charters, and Punland's golden musical-lyre
        Civic Arts Award statuette."""
        wall = self.wall
        body = self._begin()
        x0, x1 = 4.02, 5.04
        z0, z1 = wall + 0.03, wall + 0.44
        h_top = self.door_h  # 2.643m — harmonizes cleanly with the door head!
        cx = 0.5 * (x0 + x1)

        # Stepped dark plinth base
        add_bevel_box(body, (x0 - 0.035, 0.0, z0 - 0.01), (x1 + 0.035, 0.085, z1 + 0.035), "plinth", bevel=0.008)
        # Main lower cabinet & upper bookcase backing carcass
        add_bevel_box(body, (x0, 0.085, z0), (x1, 0.96, z1), "desk-dark", bevel=0.006)
        add_bevel_box(body, (x0 + 0.02, 0.96, z0), (x1 - 0.02, h_top, z0 + 0.05), "cornice-mid", bevel=0.0)
        # Fluted vertical side cheeks rising from waist to crown
        for sx0, sx1 in ((x0, x0 + 0.075), (x1 - 0.075, x1)):
            add_bevel_box(body, (sx0, 0.96, z0), (sx1, h_top, z1 - 0.02), "desk-top", bevel=0.007)

        # Twin raised-panel lower cabinet doors + brass knobs
        add_bevel_box(body, (x0 - 0.025, 0.94, z0 - 0.01), (x1 + 0.025, 0.995, z1 + 0.032), "desk-top", bevel=0.009)
        for dx0, dx1, kx in ((x0 + 0.055, cx - 0.022, cx - 0.075), (cx + 0.022, x1 - 0.055, cx + 0.075)):
            add_raised_panel(
                body,
                dx0,
                dx1,
                0.15,
                0.88,
                z1,
                mould_w=0.022,
                bevel_w=0.028,
                depth_frame=0.016,
                depth_recess=0.003,
                depth_field=0.018,
                part_frame="desk-dark",
                part_bevel="desk-top",
                part_field="desk",
            )
            add_ellipsoid(body, (kx, 0.54, z1 + 0.028), (0.018, 0.018, 0.016), "gilt", u_segs=8, v_segs=4)

        # Four stepped upper display shelves + scalloped top frieze + Victorian crown cornice
        shelf_ys = (1.40, 1.82, 2.24, 2.58)
        for sy in shelf_ys:
            add_bevel_box(body, (x0 + 0.06, sy - 0.032, z0 + 0.04), (x1 - 0.06, sy, z1 - 0.015), "desk-top", bevel=0.005)

        # Stepped crown cornice pediment atop bookcase
        crown_prof = [
            (h_top - 0.04, z0 - 0.01),
            (h_top - 0.04, z1 + 0.015),
            (h_top + 0.02, z1 + 0.055),
            (h_top + 0.085, z1 + 0.082),
            (h_top + 0.125, z1 + 0.072),
            (h_top + 0.125, z0 - 0.01),
        ]
        add_profile_extrude_x(body, x0 - 0.065, x1 + 0.065, crown_prof, "desk-dark")
        # Gilt fillet band + central carved civic finial ornament crowning the bookcase cornice
        add_bevel_box(body, (x0 - 0.03, h_top - 0.015, z1 + 0.015), (x1 + 0.03, h_top + 0.010, z1 + 0.052), "gilt", bevel=0.003)
        add_ellipsoid(body, (cx, h_top + 0.145, z1 + 0.040), (0.145, 0.052, 0.026), "desk-dark", u_segs=12, v_segs=5)
        add_ellipsoid(body, (cx, h_top + 0.175, z1 + 0.044), (0.048, 0.044, 0.024), "gilt", u_segs=10, v_segs=5)

        # --- Shelf contents: colourful leather-bound municipal volumes, rolled scrolls & trophy ---
        inner_x0, inner_x1 = x0 + 0.088, x1 - 0.088
        book_palette = ("book-red", "book-blue", "book-green", "book-ochre", "book-teal", "book-violet", "desk", "coat")

        def fill_books(y_shelf: float, bx_start: float, bx_end: float, seed: int) -> None:
            bx = bx_start
            i = 0
            while bx + 0.058 < bx_end:
                w = 0.048 + 0.018 * ((seed + i * 3) % 3)
                h = 0.24 + 0.025 * ((seed + i * 5) % 4)
                col = book_palette[(seed + i) % len(book_palette)]
                add_bevel_box(body, (bx, y_shelf, z0 + 0.08), (bx + w - 0.005, y_shelf + h, z1 - 0.06), col, bevel=0.004)
                # Gilt spine stripe for rich library character
                if (seed + i) % 2 == 0:
                    add_bevel_box(
                        body,
                        (bx + 0.004, y_shelf + h * 0.72, z1 - 0.064),
                        (bx + w - 0.009, y_shelf + h * 0.78, z1 - 0.055),
                        "gilt",
                        bevel=0.0,
                    )
                bx += w
                i += 1

        # Bottom open shelf (y = 0.995): dense row of municipal law volumes + rolled parchment scrolls
        fill_books(0.995, inner_x0, inner_x0 + 0.54, seed=1)
        for rx, ry_off in ((inner_x1 - 0.22, 0.035), (inner_x1 - 0.14, 0.035), (inner_x1 - 0.18, 0.095)):
            add_curved_tube(
                body,
                [(rx, 0.995 + ry_off, z0 + 0.09), (rx, 0.995 + ry_off, z1 - 0.04)],
                [0.032, 0.032],
                "paper",
                sides=10,
            )
            add_curved_tube(
                body,
                [(rx, 0.995 + ry_off, z1 - 0.08), (rx, 0.995 + ry_off, z1 - 0.055)],
                [0.035, 0.035],
                "seal",
                sides=10,
            )

        # Eye-level shelf (y = 1.40): flanking books + Golden Lyre Civic Arts Award statuette!
        fill_books(1.40, inner_x0, cx - 0.16, seed=4)
        fill_books(1.40, cx + 0.17, inner_x1, seed=7)
        # Sculpted Golden Lyre Trophy on dark pedestal (nod to Mayor championing Punland's music!)
        ty, tz = 1.40, 0.5 * (z0 + z1) + 0.03
        add_bevel_box(body, (cx - 0.075, ty, tz - 0.055), (cx + 0.075, ty + 0.052, tz + 0.055), "plinth", bevel=0.006)
        add_bevel_box(body, (cx - 0.045, ty + 0.015, tz + 0.050), (cx + 0.045, ty + 0.038, tz + 0.060), "gilt", bevel=0.002)
        # Lyre curved golden arms + crossbar + delicate strings
        for sx in (-1, 1):
            arm = [
                (cx + sx * 0.015, ty + 0.055, tz),
                (cx + sx * 0.075, ty + 0.115, tz),
                (cx + sx * 0.095, ty + 0.215, tz),
                (cx + sx * 0.065, ty + 0.285, tz),
            ]
            add_curved_tube(body, arm, [0.012, 0.013, 0.012, 0.010], "gilt", sides=8)
        add_curved_tube(
            body, [(cx - 0.082, ty + 0.275, tz), (cx + 0.082, ty + 0.275, tz)], [0.009, 0.009], "gilt", sides=8
        )
        for sx_str in (-0.032, 0.0, 0.032):
            add_curved_tube(
                body, [(cx + sx_str, ty + 0.06, tz), (cx + sx_str, ty + 0.275, tz)], [0.003, 0.003], "paper-warm", sides=4
            )

        # Third shelf (y = 1.82): lively row of colourful volumes plus a casually leaning tome
        fill_books(1.82, inner_x0, inner_x1 - 0.16, seed=2)
        # Leaning book propped lazily against the row
        lean_base_x, lean_top_x = inner_x1 - 0.075, inner_x1 - 0.155
        lean_r0 = [
            (lean_base_x - 0.026, 1.82, z0 + 0.09),
            (lean_base_x + 0.026, 1.82, z0 + 0.09),
            (lean_base_x + 0.026, 1.82, z1 - 0.06),
            (lean_base_x - 0.026, 1.82, z1 - 0.06),
        ]
        lean_r1 = [
            (lean_top_x - 0.026, 2.09, z0 + 0.09),
            (lean_top_x + 0.026, 2.09, z0 + 0.09),
            (lean_top_x + 0.026, 2.09, z1 - 0.06),
            (lean_top_x - 0.026, 2.09, z1 - 0.06),
        ]
        add_loft(body, [lean_r0, lean_r1], "book-red", smooth=False, flat_caps=True)
        # Top shelf (y = 2.24): books + brass ornamental globe/urn
        fill_books(2.24, inner_x0, cx + 0.08, seed=5)
        gx, gz = inner_x1 - 0.15, 0.5 * (z0 + z1) + 0.03
        add_lathe(body, gx, gz, [(2.24, 0.065), (2.26, 0.055), (2.29, 0.022), (2.32, 0.018)], "brass", sides=12)
        add_ellipsoid(body, (gx, 2.41, gz), (0.092, 0.092, 0.092), "book-teal", u_segs=14, v_segs=7)
        add_curved_tube(
            body,
            [
                (gx + 0.105 * math.cos(a), 2.41 + 0.105 * math.sin(a), gz)
                for a in (math.radians(-65 + 220 * i / 10) for i in range(11))
            ],
            [0.009] * 11,
            "gilt",
            sides=6,
        )
        self.room.hotspot("bookcase", body.finish("bookcase"), strict=False)


main()
