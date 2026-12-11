"""The dream, where the cat dreams his songs. docs/design/rooms/dream.svg is the layout: a slab of
pavement hanging in a dusk sky, the rooftops of Punland upside down overhead, music staves drifting
across, and an empty little stage on its own slab floating beyond, its two lamps already lit.
story/CANON.md (Places) describes it: a trippy world where things from the street turn into parts
of a song.

    blender -b --factory-startup --python art/blender/dream.py -- \\
        --out frontend/public/models/scenes/dream.glb \\
        [--previews docs/screenshots/blender/dream]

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


def _lerp_hex(a: str, b: str, t: float) -> str:
    """Linearly interpolates two sRGB `#RRGGBB` hex colours."""
    t = max(0.0, min(1.0, t))
    ra, ga, ba = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    rb, gb, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    r = round(ra + (rb - ra) * t)
    g = round(ga + (gb - ga) * t)
    bl = round(ba + (bb - ba) * t)
    return f"#{r:02X}{g:02X}{bl:02X}"


def _sky_gradient_hex(t: float) -> str:
    """STYLE.md sky gradient: dusk blue (#2E3A52) -> haze violet (#6E6478) at 60% -> horizon clay (#C98A6C) at 100%."""
    if t <= 0.6:
        return _lerp_hex("#2E3A52", "#6E6478", t / 0.6)
    return _lerp_hex("#6E6478", "#C98A6C", (t - 0.6) / 0.4)


SKY_BANDS = 24

# STYLE.md's palette, frontend/src/presentation/theme.ts, and dream.svg tones.
COLOURS: dict[str, str] = {
    # Pavement & floating rock slab
    "pavement": "#5E5A62",
    "pavement-alt": "#58545C",
    "paving-joints": "#4A464E",
    "kerb": "#534F58",
    "kerb-alt": "#4C4851",
    "kerb-top": "#64606A",
    "slab-edge": "#2F2D35",
    "rock": "#4A4A5E",
    "rock-ledge": "#5A586C",
    "rock-deep": "#3A3C46",
    "brick-sub": "#5A332D",
    # Floating stage
    "stage-slab": "#5E5A62",
    "stage-slab-alt": "#57535B",
    "stage-kerb": "#545059",
    "stage-kerb-alt": "#4E4A53",
    "stage-rock": "#4A4A5E",
    "stage-rock-deep": "#3A3C46",
    "stage": "#5A332D",
    "stage-panel": "#6E4038",
    "stage-panel-alt": "#633932",
    "stage-boards": "#8A5A34",
    "stage-boards-alt": "#7B4F2E",
    "stage-boards-lit": "#A37042",
    "stage-seam": "#462A20",
    "frame": "#2A1C1A",
    "monitor": "#26272E",
    "monitor-grille": "#3A3C46",
    # Lamps & mic
    "lamp-post": "#1E1E24",
    "lamp-shade": "#2F4A36",
    "lamp-shade-trim": "#3E5E44",
    "lamp-brass": "#C99A54",
    "lamp-amber": "#E8B566",
    "sign-gold": "#E3C58A",
    "bulb": "#FFE3A0",
    "window-glow": "#E8B566",
    "mic": "#26272E",
    "mic-chrome": "#B4B0BC",
    "mic-grille": "#3A3C46",
    # Café, piano, turntable & listening lounge
    "wood-dark": "#4A3128",
    "wood-warm": "#8A5A34",
    "velvet": "#6E587A",
    "velvet-light": "#856E92",
    "velvet-deep": "#4E3E59",
    "coffee": "#3B261E",
    "rug-teal": "#4A7A76",
    "rug-border": "#C99A54",
    "vinyl": "#1C1D22",
    "vinyl-groove": "#2A2B34",
    "piano-keys-dark": "#222026",
    # Props, staves & rooftops
    "verse": "#C8483B",
    "verse-dark": "#9E372D",
    "paper": "#D9CDB4",
    "paper-shade": "#C2B59C",
    "chalk": "#E8E4DC",
    "stave": "#A9A6B2",
    "stave-note": "#E8E4DC",
    "stave-gold": "#E3C58A",
    "can": "#C8483B",
    "can-rim": "#B8B4BE",
    "can-inside": "#1C1D22",
    "teal": "#5FA39A",
    "violet": "#8A7FA8",
    # Upside-down Punland rooftops (depth-2 & depth-3 harmonised)
    "dark-window": "#393D54",
    "roof-trim": "#5B5770",
    "roof-slate": "#4E4D64",
    "roof-far-trim": "#7D768E",
    "chimney-pot": "#8A625B",
    "wire": "#2E2F3A",
    # Sky & delicate low-contrast travel-poster dusk clouds
    "dusk": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "cloud-high": "#42465D",
    "cloud-mid": "#6B6278",
    "cloud-low": "#997577",
    "cloud-warm": "#BC8470",
}

for _band in range(SKY_BANDS):
    _t = (_band + 0.5) / SKY_BANDS
    COLOURS[f"sky-{_band}"] = _sky_gradient_hex(_t)

#: Reference pixel rows for the original slab/stage composition (kept for lens-based backdrop alignment).
SLAB_BACK, SLAB_BACK_COLUMNS = 526, (140, 1180)
SLAB_EDGE, SLAB_EDGE_COLUMNS = 628, (80, 1240)
#: Expanded floating promenade bounds in metres (flat `floor` at y = 0, front edge <= FRONT = 0.015).
PROMENADE_LEFT, PROMENADE_RIGHT = -7.4, 7.6
PROMENADE_BACK_Z, PROMENADE_EDGE_Z = -3.85, 0.18
#: How far the slab hangs down under its pavement.
SLAB_DROP = 2.25
#: How far the stage floats behind the reference back line (keeps stage back < SHADOW_REACH = 20 m).
STAGE_BEHIND = 6.0
#: Stage deck and stone island depths.
STAGE_DEPTH, STAGE_SLAB_DEPTH = 3.0, 4.0
#: The stage's two lamps and mic stand pixel columns.
LAMPS, MIC = (690, 950), 811
STAVES, STAVE_GAP, STAVE_BEHIND = 5, 14, 20.0
# World-space glowing golden motes distributed across the full 15 m dream promenade and chasm.
MOTES_WORLD = (
    (-7.2, 1.85, -4.6, 0.036, "bulb"),
    (-5.8, 2.35, -3.9, 0.032, "window-glow"),
    (-4.3, 1.55, -5.2, 0.034, "bulb"),
    (-2.8, 2.55, -6.0, 0.038, "bulb"),
    (-1.4, 1.95, -5.0, 0.030, "window-glow"),
    (-0.2, 2.85, -7.2, 0.034, "bulb"),
    (1.1, 2.45, -7.5, 0.030, "bulb"),
    (2.3, 1.70, -4.8, 0.028, "window-glow"),
    (3.6, 2.50, -5.6, 0.036, "bulb"),
    (4.9, 1.90, -4.4, 0.030, "bulb"),
    (6.2, 2.30, -4.8, 0.034, "window-glow"),
    (7.4, 1.75, -3.6, 0.032, "bulb"),
    (-6.1, 1.35, -1.8, 0.024, "bulb"),
    (5.8, 1.55, -1.6, 0.026, "bulb"),
)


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
    valid = [f for f in faces if f.is_valid]
    idx = _slot(body, part)
    for f in valid:
        f.material_index = idx
        f.smooth = smooth
    if recalc and valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)
    return valid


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
        body,
        mat,
        part,
        bevel=bevel,
        max_dim=min(sx, sy, sz),
        segments=segments,
        smooth=smooth,
    )


def add_rot_box(
    body: Body,
    size: tuple[float, float, float],
    origin: Point,
    rot_xyz: tuple[float, float, float],
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Box of `(sx, sy, sz)` in glTF axes rotated by `rot_xyz` degrees and placed at `origin`."""
    sx, sy, sz = (max(1e-5, s) for s in size)
    rx, ry, rz = (math.radians(a) for a in rot_xyz)
    rot = (
        Matrix.Rotation(-rz, 4, "Y")
        @ Matrix.Rotation(ry, 4, "Z")
        @ Matrix.Rotation(rx, 4, "X")
    )
    mat = Matrix.Translation(blender(origin)) @ rot @ Matrix.Diagonal((sx, sz, sy, 1.0))
    return _create_cube_mat(
        body,
        mat,
        part,
        bevel=bevel,
        max_dim=min(sx, sy, sz),
        segments=segments,
        smooth=smooth,
    )


def add_extruded_xy(
    body: Body,
    poly_xy: Sequence[tuple[float, float]],
    z_front: float,
    depth: float,
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Extrudes a 2D `(x, y)` polygon in glTF coords from `z_front` back to `z_front - depth`."""
    bm = body.bm
    z_back = z_front - depth
    fv = [bm.verts.new(blender((x, y, z_front))) for x, y in poly_xy]
    bv = [bm.verts.new(blender((x, y, z_back))) for x, y in poly_xy]
    faces: list[bmesh.types.BMFace] = []
    try:
        faces.append(bm.faces.new(fv))
    except ValueError:
        pass
    try:
        faces.append(bm.faces.new(list(reversed(bv))))
    except ValueError:
        pass
    n = len(poly_xy)
    for i in range(n):
        j = (i + 1) % n
        try:
            faces.append(bm.faces.new((fv[i], bv[i], bv[j], fv[j])))
        except ValueError:
            pass
    return _paint(body, faces, part, smooth=smooth, recalc=True)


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
    r_list = (
        [float(radii)] * len(pts)
        if isinstance(radii, (int, float))
        else [float(r) for r in radii]
    )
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
        rings.append(
            [
                tuple(pt + r * (math.cos(a) * n_vec + math.sin(a) * b_vec))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )
    return add_loft(
        body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth
    )


def add_lathe(
    body: Body,
    origin: Point,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 12,
    smooth: bool = True,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves a `(radius, y_offset)` profile around the glTF `+Y` axis at `origin`."""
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
        cap_start=cap_start,
        cap_end=cap_end,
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
    sides: int = 12,
    rings_n: int = 6,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Smooth sculpted 3D ellipsoid rotated by `rot_xyz` degrees in glTF axes."""
    cx, cy, cz = centre
    rx, ry, rz = radii
    ax, ay, az = (math.radians(a) for a in rot_xyz)
    rot = (
        Matrix.Rotation(az, 3, "Z")
        @ Matrix.Rotation(ay, 3, "Y")
        @ Matrix.Rotation(ax, 3, "X")
    )

    def xform(lx: float, ly: float, lz: float) -> Point:
        v = rot @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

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


def add_curved_sheet(
    body: Body,
    grid_front: Sequence[Sequence[Point]],
    thickness: float,
    part: str,
    *,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Extrudes a curved 2D grid of points into a thin watertight 3D paper sheet."""
    bm = body.bm
    rows, cols = len(grid_front), len(grid_front[0])
    pts = [[Vector(p) for p in row] for row in grid_front]
    front_v: list[list[bmesh.types.BMVert]] = []
    back_v: list[list[bmesh.types.BMVert]] = []
    for r in range(rows):
        fv_row, bv_row = [], []
        for c in range(cols):
            p = pts[r][c]
            du = pts[r][min(cols - 1, c + 1)] - pts[r][max(0, c - 1)]
            dv = pts[min(rows - 1, r + 1)][c] - pts[max(0, r - 1)][c]
            n = du.cross(dv)
            n = n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))
            fv_row.append(bm.verts.new(blender(tuple(p + n * (thickness / 2)))))
            bv_row.append(bm.verts.new(blender(tuple(p - n * (thickness / 2)))))
        front_v.append(fv_row)
        back_v.append(bv_row)
    faces: list[bmesh.types.BMFace] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            faces.append(
                bm.faces.new(
                    (
                        front_v[r][c],
                        front_v[r][c + 1],
                        front_v[r + 1][c + 1],
                        front_v[r + 1][c],
                    )
                )
            )
            faces.append(
                bm.faces.new(
                    (
                        back_v[r][c],
                        back_v[r + 1][c],
                        back_v[r + 1][c + 1],
                        back_v[r][c + 1],
                    )
                )
            )
    for c in range(cols - 1):
        faces.append(
            bm.faces.new(
                (front_v[0][c], back_v[0][c], back_v[0][c + 1], front_v[0][c + 1])
            )
        )
        faces.append(
            bm.faces.new(
                (front_v[-1][c], front_v[-1][c + 1], back_v[-1][c + 1], back_v[-1][c])
            )
        )
    for r in range(rows - 1):
        faces.append(
            bm.faces.new(
                (front_v[r][0], front_v[r + 1][0], back_v[r + 1][0], back_v[r][0])
            )
        )
        faces.append(
            bm.faces.new(
                (front_v[r][-1], back_v[r][-1], back_v[r + 1][-1], front_v[r + 1][-1])
            )
        )
    return _paint(body, faces, part, smooth=smooth, recalc=True)


def add_faceted_rock(
    body: Body,
    centre: Point,
    rx: float,
    ry: float,
    rz: float,
    part: str,
    *,
    seed: int = 1,
    sides: int = 7,
) -> list[bmesh.types.BMFace]:
    """A sculpted, angular floating rock shard with deterministic geological facets."""
    cx, cy, cz = centre
    rings: list[list[Point]] = []
    tiers = ((0.55, 0.42), (1.00, 0.10), (0.86, -0.35), (0.42, -0.78))
    for ti, (r_scale, y_frac) in enumerate(tiers):
        ring: list[Point] = []
        for i in range(sides):
            ang = 2 * math.pi * i / sides + 0.28 * ti + 0.5 * seed
            jitter = 0.78 + 0.36 * (
                (math.sin(ang * 2.3 + seed * 1.7 + ti * 1.1) + 1) / 2
            )
            yj = 0.10 * math.cos(ang * 3.1 + seed * 2.1)
            ring.append(
                (
                    cx + rx * r_scale * jitter * math.cos(ang),
                    cy + ry * (y_frac + yj),
                    cz + rz * r_scale * jitter * math.sin(ang),
                )
            )
        rings.append(ring)
    return add_loft(
        body,
        rings,
        part,
        cap_start=True,
        cap_end=True,
        smooth=False,
        pole_start=(cx, cy + ry * 0.65, cz),
        pole_end=(cx + rx * 0.08 * math.sin(seed), cy - ry * 1.05, cz),
    )


def add_rock_keel(
    body: Body,
    perimeter_xz: Sequence[tuple[float, float]],
    y_top: float,
    drop: float,
    part_upper: str,
    part_lower: str,
    *,
    seed: int = 0,
    subdiv_edge: int = 5,
    crag_peaks: bool = True,
) -> None:
    """Builds a sculpted two-tone stratified floating island bedrock underside below `perimeter_xz`."""
    ring_xz: list[tuple[float, float]] = []
    n_corners = len(perimeter_xz)
    for idx in range(n_corners):
        ax, az = perimeter_xz[idx]
        bx, bz = perimeter_xz[(idx + 1) % n_corners]
        for k in range(subdiv_edge):
            t = k / subdiv_edge
            ring_xz.append((ax + (bx - ax) * t, az + (bz - az) * t))
    cx = sum(x for x, _ in ring_xz) / len(ring_xz)
    cz = sum(z for _, z in ring_xz) / len(ring_xz)
    xs = [x for x, _ in ring_xz]
    span_x = max(xs) - min(xs)

    def tier(
        y: float, sx: float, sz: float, crag: float, phase: float, y_bulge: float = 0.0
    ) -> list[Point]:
        pts: list[Point] = []
        for i, (px, pz) in enumerate(ring_xz):
            dx, dz = px - cx, pz - cz
            wobble = 1.0 + crag * math.sin(i * 1.85 + phase + seed * 1.7)
            nx = dx / max(0.1, span_x / 2)
            ridge = (
                y_bulge
                * drop
                * (0.28 * math.cos(nx * math.pi * 1.9 + seed * 0.4) - 0.12 * nx)
            )
            yw = crag * drop * 0.14 * math.cos(i * 2.4 + phase * 1.2 + seed) + ridge
            pts.append((cx + dx * sx * wobble, y + yw, cz + dz * sz * wobble))
        return pts

    r0 = [(px, y_top, pz) for px, pz in ring_xz]
    r1 = tier(y_top - drop * 0.22, 0.96, 0.91, 0.05, 0.4, 0.14 if crag_peaks else 0.0)
    r2 = tier(y_top - drop * 0.50, 0.80, 0.70, 0.095, 1.3, 0.34 if crag_peaks else 0.0)
    add_loft(
        body, [r0, r1, r2], part_upper, cap_start=True, cap_end=False, smooth=False
    )

    r3 = tier(y_top - drop * 0.78, 0.54, 0.42, 0.12, 2.4, 0.38 if crag_peaks else 0.0)
    r4 = tier(y_top - drop * 0.95, 0.22, 0.16, 0.13, 3.5, 0.22 if crag_peaks else 0.0)
    add_loft(
        body,
        [r2, r3, r4],
        part_lower,
        cap_start=False,
        cap_end=True,
        smooth=False,
        pole_end=(cx - 0.14 * span_x * 0.16, y_top - drop * 1.04, cz),
    )


def catmull_rom(
    points: Sequence[tuple[float, float, float]], subdiv: int = 3
) -> list[tuple[float, float, float]]:
    """Smoothly subdivides a list of `(x, y, w)` tuples with Catmull-Rom interpolation."""
    pts = [points[0], *points, points[-1]]
    out: list[tuple[float, float, float]] = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(subdiv):
            t = s / subdiv
            t2, t3 = t * t, t * t * t
            vals = []
            for k in range(3):
                v = 0.5 * (
                    2 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3
                )
                vals.append(v)
            out.append((vals[0], vals[1], vals[2]))
    out.append(points[-1])
    return out


def curve(p0, p1, p2, p3, steps: int) -> list[tuple[float, float]]:
    """`steps` + 1 points along the cubic Bézier from `p0` to `p3`, with controls `p1` and `p2`."""
    out = []
    for i in range(steps + 1):
        t = i / steps
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, t**3
        out.append(tuple(a * p0[k] + b * p1[k] + c * p2[k] + d * p3[k] for k in (0, 1)))
    return out


class Dream:
    """The room's set pieces: the floating pavement slab, props, drifting staves, upside-down
    Punland rooftops, the floating stage (`hit_stage`), clouds, and seamless dusk sky."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.back = self.lens.depth_at(SLAB_BACK)
        self.body = room.body()
        #: The café chairs so far, which name their seats.
        self.chairs = 0

    @staticmethod
    def column(side: int, row: float) -> float:
        """The pixel column of the slab's left (0) or right (1) side at pixel row `row`."""
        back, edge = SLAB_BACK_COLUMNS[side], SLAB_EDGE_COLUMNS[side]
        return back + (edge - back) * (row - SLAB_BACK) / (SLAB_EDGE - SLAB_BACK)

    def slab_side(self, row: float) -> tuple[float, float]:
        """The x of the slab's left and right sides on the ground at pixel row `row`."""
        return tuple(self.lens.floor(self.column(side, row), row).x for side in (0, 1))

    # --- The floating pavement slab --------------------------------------------------------------

    def ground(self) -> None:
        """`floor` (flat at y = 0 covering the expanded 15 m x 3.85 m walkable promenade),
        cohesive bevelled kerbstones, recessed flagstone paving joints, chiseled stratified
        bedrock underside, and detached floating stone shards across the full panoramic span."""
        room, body = self.room, self.body
        x_l, x_r = PROMENADE_LEFT, PROMENADE_RIGHT
        z_back, z_edge = PROMENADE_BACK_Z, PROMENADE_EDGE_Z
        # Walkable `floor` flat at y = 0 with front edge at FRONT (0.015 <= 0.02 contract tolerance).
        room.floor(
            [
                (x_l, z_back),
                (x_r, z_back),
                (x_r, FRONT),
                (x_l, FRONT),
            ],
            "pavement",
        )

        # Front pavement apron lip extending gently forward to the bevelled kerb edge.
        edge_l, edge_r = x_l - 0.08, x_r + 0.08
        body.plate(
            [
                (x_l, 0, FRONT),
                (x_r, 0, FRONT),
                (edge_r, 0, z_edge),
                (edge_l, 0, z_edge),
            ],
            "pavement",
            UP,
        )

        # Alternating flagstone paving tiles & recessed paving joints across the promenade.
        n_cols, n_rows = 12, 3
        dx = (x_r - x_l) / n_cols
        dz = (z_edge - z_back) / n_rows
        inset = 0.028
        for ix in range(n_cols):
            for iz in range(n_rows):
                if (ix + iz) % 2 == 1:
                    tx0 = x_l + ix * dx + inset
                    tx1 = x_l + (ix + 1) * dx - inset
                    tz0 = z_back + iz * dz + inset
                    tz1 = z_back + (iz + 1) * dz - inset
                    body.plate(
                        [
                            (tx0, 0.0012, tz0),
                            (tx1, 0.0012, tz0),
                            (tx1, 0.0012, tz1),
                            (tx0, 0.0012, tz1),
                        ],
                        "pavement-alt",
                        UP,
                    )
        for ix in range(1, n_cols):
            jx = x_l + ix * dx
            body.plate(
                [
                    (jx - 0.011, 0.0020, z_back + 0.04),
                    (jx + 0.011, 0.0020, z_back + 0.04),
                    (jx + 0.011, 0.0020, z_edge - 0.02),
                    (jx - 0.011, 0.0020, z_edge - 0.02),
                ],
                "paving-joints",
                UP,
            )
        for iz in range(1, n_rows):
            jz = z_back + iz * dz
            body.plate(
                [
                    (x_l + 0.04, 0.0020, jz - 0.010),
                    (x_r - 0.04, 0.0020, jz - 0.010),
                    (x_r - 0.04, 0.0020, jz + 0.010),
                    (x_l + 0.04, 0.0020, jz + 0.010),
                ],
                "paving-joints",
                UP,
            )

        # Flush cast-iron street drain grate tucked near back-left kerb.
        gx_c, gz_c = -6.85, z_back + 0.24
        add_box(
            body,
            (gx_c - 0.16, -0.004, gz_c - 0.08),
            (gx_c + 0.16, 0.003, gz_c + 0.08),
            "slab-edge",
            bevel=0.004,
        )
        for g in range(5):
            gx = gx_c - 0.11 + g * 0.055
            add_box(
                body,
                (gx - 0.012, 0.001, gz_c - 0.062),
                (gx + 0.012, 0.006, gz_c + 0.062),
                "kerb",
            )

        # Cohesive bevelled front & back kerbstones spanning the full 15 m slab.
        kerb_count = 16
        for k in range(kerb_count):
            t0, t1 = k / kerb_count, (k + 1) / kerb_count
            kx0 = edge_l + (edge_r - edge_l) * t0 + (0.012 if k > 0 else 0.0)
            kx1 = (
                edge_l
                + (edge_r - edge_l) * t1
                - (0.012 if k < kerb_count - 1 else 0.0)
            )
            add_box(
                body,
                (kx0, -0.15, FRONT + 0.005),
                (kx1, 0.003, z_edge + 0.03),
                "slab-edge" if k % 4 != 2 else "kerb-alt",
                bevel=0.014,
            )
            bx0 = x_l + (x_r - x_l) * t0 + (0.012 if k > 0 else 0.0)
            bx1 = x_l + (x_r - x_l) * t1 - (0.012 if k < kerb_count - 1 else 0.0)
            add_box(
                body,
                (bx0, -0.145, z_back - 0.09),
                (bx1, 0.014, z_back + 0.03),
                "kerb" if k % 3 != 1 else "kerb-top",
                bevel=0.012,
            )

        # Weathered side kerb coping stones along the left & right fractured flanks.
        for side_x, out_dx in ((x_l, -0.05), (x_r, 0.05)):
            for seg in range(5):
                sz0 = z_back + (z_edge - z_back) * (seg / 5) + 0.014
                sz1 = z_back + (z_edge - z_back) * ((seg + 1) / 5) - 0.014
                add_box(
                    body,
                    (side_x + out_dx - 0.048, -0.14, sz0),
                    (side_x + out_dx + 0.048, 0.012, sz1),
                    "kerb" if seg % 2 == 0 else "kerb-alt",
                    bevel=0.012,
                )

        # Stratified slab underside rim & sculpted multi-peak bedrock keel.
        rim = [
            (x_l, z_back),
            (x_r, z_back),
            (edge_r, z_edge),
            (edge_l, z_edge),
        ]
        r_top = [(x, -0.004, z) for x, z in rim]
        r_mid = [(x * 1.003, -0.14, z) for x, z in rim]
        r_bot = [(x * 0.985, -0.24, z * 0.96) for x, z in rim]
        add_loft(
            body,
            [r_top, r_mid],
            "slab-edge",
            cap_start=False,
            cap_end=False,
            smooth=False,
        )
        add_loft(
            body,
            [r_mid, r_bot],
            "brick-sub",
            cap_start=False,
            cap_end=False,
            smooth=False,
        )

        sub_rim = [(x * 0.985, z * 0.96) for x, z in rim]
        add_rock_keel(
            body,
            sub_rim,
            y_top=-0.24,
            drop=SLAB_DROP,
            part_upper="rock-ledge",
            part_lower="rock-deep",
            seed=7,
            subdiv_edge=6,
        )

        # Detached broken stone shards & floating kerb chunks around far flanks and below the slab.
        flank_shards = (
            ((-7.85, -0.16, -2.55), 0.28, 0.14, 0.19, "kerb", 11),
            ((-8.28, -0.44, -1.25), 0.22, 0.20, 0.18, "rock-ledge", 13),
            ((-7.72, -0.26, -3.70), 0.18, 0.14, 0.16, "rock", 17),
            ((8.05, -0.18, -2.25), 0.27, 0.14, 0.18, "kerb", 19),
            ((8.48, -0.42, -1.05), 0.21, 0.19, 0.18, "rock-ledge", 23),
            ((7.92, -0.25, -3.65), 0.17, 0.13, 0.15, "rock", 29),
            ((-5.80, -0.78, -0.15), 0.34, 0.42, 0.26, "rock", 31),
            ((-2.85, -0.92, -0.05), 0.38, 0.48, 0.30, "rock-deep", 37),
            ((0.35, -0.84, 0.05), 0.36, 0.44, 0.28, "rock", 41),
            ((3.55, -0.90, -0.10), 0.35, 0.45, 0.28, "rock-deep", 43),
            ((6.10, -0.72, -0.25), 0.30, 0.38, 0.24, "rock", 47),
        )
        for pos, rx, ry, rz, part, seed in flank_shards:
            add_faceted_rock(body, pos, rx, ry, rz, part, seed=seed, sides=7)

    # --- `hit_stage`: the floating dream stage ---------------------------------------------------

    def stage(self) -> None:
        """The empty stage floating on its own stone island beyond: cohesive bevelled kerbstones,
        flagstone-topped platform, chiseled rock keel, planked wooden deck with brass nosing,
        Victorian panelled stage apron, warm brass theatre footlights, vintage monitor & cable,
        turned standing pub lamps with pull-chains, and classic 1950s microphone stand."""
        room, lens = self.room, self.lens
        z = self.back - STAGE_BEHIND
        stage = room.body()

        # 1. Floating stone island platform (`560..1080`, `360..404`)
        slab_z_front = z + 0.40
        slab_z_back = slab_z_front - STAGE_SLAB_DEPTH
        sl_l, sl_top = lens.at(560, 360, slab_z_front)[:2]
        sl_r, sl_bot = lens.at(1080, 404, slab_z_front)[:2]
        add_box(
            stage,
            (sl_l, sl_bot, slab_z_back),
            (sl_r, sl_top, slab_z_front),
            "stage-slab",
            bevel=0.04,
        )
        # Flagstone paving tiles across the top surface of the floating stage island (great in overview & flanks!)
        nx_tiles, nz_tiles = 6, 4
        for ix in range(nx_tiles):
            for iz in range(nz_tiles):
                if (ix + iz) % 2 == 1:
                    tx0 = sl_l + (sl_r - sl_l) * (ix / nx_tiles) + 0.03
                    tx1 = sl_l + (sl_r - sl_l) * ((ix + 1) / nx_tiles) - 0.03
                    tz0 = slab_z_back + STAGE_SLAB_DEPTH * (iz / nz_tiles) + 0.03
                    tz1 = slab_z_back + STAGE_SLAB_DEPTH * ((iz + 1) / nz_tiles) - 0.03
                    stage.plate(
                        [
                            (tx0, sl_top + 0.003, tz0),
                            (tx1, sl_top + 0.003, tz0),
                            (tx1, sl_top + 0.003, tz1),
                            (tx0, sl_top + 0.003, tz1),
                        ],
                        "stage-slab-alt",
                        UP,
                    )
        n_kerbs = 8
        for k in range(n_kerbs):
            kx0 = sl_l + (sl_r - sl_l) * (k / n_kerbs) + 0.014
            kx1 = sl_l + (sl_r - sl_l) * ((k + 1) / n_kerbs) - 0.014
            add_box(
                stage,
                (kx0, sl_bot + 0.018, slab_z_front - 0.04),
                (kx1, sl_top + 0.020, slab_z_front + 0.026),
                "stage-kerb" if k % 3 != 1 else "stage-kerb-alt",
                bevel=0.016,
            )

        # 2. Chiseled multi-peak floating rock keel beneath the stage slab (staying inside original y<=465)
        rock_bot_y = lens.at(820, 446, z - 0.4).y
        rock_drop = max(0.36, sl_bot - rock_bot_y)
        stage_rim = [
            (sl_l + 0.14, slab_z_back + 0.14),
            (sl_r - 0.14, slab_z_back + 0.14),
            (sl_r - 0.14, slab_z_front - 0.12),
            (sl_l + 0.14, slab_z_front - 0.12),
        ]
        add_rock_keel(
            stage,
            stage_rim,
            y_top=sl_bot + 0.01,
            drop=rock_drop,
            part_upper="stage-rock",
            part_lower="stage-rock-deep",
            seed=23,
            subdiv_edge=5,
            crag_peaks=True,
        )
        for fx, drop_m, rx, ry, rz, mat, sd in (
            (0.24, 0.24, 0.58, 0.26, 0.52, "stage-rock-deep", 81),
            (0.56, 0.30, 0.68, 0.29, 0.58, "stage-rock", 83),
            (0.80, 0.20, 0.50, 0.24, 0.45, "stage-rock-deep", 89),
        ):
            sx = sl_l + (sl_r - sl_l) * fx
            add_faceted_rock(
                stage, (sx, sl_bot - drop_m, z - 0.7), rx, ry, rz, mat, seed=sd, sides=6
            )

        # Detached hovering pebbles below & flanking the stage island (in self.body, not hit_stage)
        for px, py, rz_off, rad, sd in (
            (595, 456, 0.1, 0.15, 51),
            (664, 469, -0.3, 0.12, 53),
            (986, 463, -0.2, 0.14, 59),
            (1058, 444, 0.15, 0.11, 61),
            (536, 398, 0.25, 0.13, 67),
            (1104, 392, 0.1, 0.12, 71),
        ):
            pt = lens.at(px, py, z + rz_off)
            add_faceted_rock(
                self.body,
                (pt.x, pt.y, pt.z),
                rad * 1.15,
                rad * 0.9,
                rad,
                "stage-rock" if sd % 2 else "stage-rock-deep",
                seed=sd,
                sides=6,
            )

        # 3. Stage body & Victorian pub-stage panelled apron (`620..1020`, `300..360`)
        st_l, st_top = lens.at(620, 300, z)[:2]
        st_r, st_bot = lens.at(1020, 360, z)[:2]
        st_back = z - STAGE_DEPTH
        span = st_r - st_l
        add_box(stage, (st_l, st_bot, st_back), (st_r, st_top, z), "stage", bevel=0.02)
        add_box(
            stage,
            (st_l - 0.045, st_bot, st_back - 0.03),
            (st_r + 0.045, st_bot + 0.095, z + 0.048),
            "frame",
            bevel=0.014,
        )
        add_box(
            stage,
            (st_l - 0.035, st_top - 0.085, st_back - 0.025),
            (st_r + 0.035, st_top + 0.01, z + 0.044),
            "frame",
            bevel=0.014,
        )
        n_bays = 4
        for i in range(n_bays + 1):
            px = st_l + span * (i / n_bays)
            pw = 0.068 if 0 < i < n_bays else 0.105
            add_box(
                stage,
                (px - pw / 2, st_bot + 0.06, z - 0.02),
                (px + pw / 2, st_top - 0.06, z + 0.044),
                "frame",
                bevel=0.008,
            )
        for i in range(n_bays):
            bx0 = st_l + span * (i / n_bays) + 0.072
            bx1 = st_l + span * ((i + 1) / n_bays) - 0.072
            add_box(
                stage,
                (bx0, st_bot + 0.125, z - 0.01),
                (bx1, st_top - 0.115, z + 0.020),
                "frame",
                bevel=0.008,
            )
            n_slats = 4
            slat_w = (bx1 - bx0 - 0.06) / n_slats
            for s in range(n_slats):
                sx0 = bx0 + 0.03 + s * slat_w + 0.008
                sx1 = bx0 + 0.03 + (s + 1) * slat_w - 0.008
                add_box(
                    stage,
                    (sx0, st_bot + 0.15, z + 0.005),
                    (sx1, st_top - 0.14, z + 0.030),
                    "stage-panel" if (i + s) % 2 == 0 else "stage-panel-alt",
                    bevel=0.009,
                )
        for sx in (st_l + 0.02, st_r - 0.02):
            for by in (st_bot + 0.14, st_top - 0.13):
                add_box(
                    stage,
                    (sx - 0.045, by - 0.024, z + 0.038),
                    (sx + 0.045, by + 0.024, z + 0.054),
                    "lamp-brass",
                    bevel=0.004,
                )
        for sx in (st_l - 0.02, st_r + 0.02):
            for k in range(1, 3):
                sz = z - STAGE_DEPTH * (k / 3)
                add_box(
                    stage,
                    (sx - 0.025, st_bot + 0.06, sz - 0.03),
                    (sx + 0.025, st_top - 0.06, sz + 0.03),
                    "frame",
                    bevel=0.008,
                )

        # 4. Planked wooden stage deck with subtle warm brass front nosing (`y_px ~ 292`)
        deck_top = lens.at(0, 292, z).y
        deck_bot = st_top - 0.01
        deck_l, deck_r = st_l - 0.075, st_r + 0.075
        deck_front = z + 0.068
        deck_back = st_back - 0.04
        add_box(
            stage,
            (deck_l + 0.01, deck_bot, deck_back + 0.01),
            (deck_r - 0.01, deck_top - 0.015, deck_front - 0.01),
            "stage-seam",
            bevel=0.01,
        )
        lamp_xs = [lens.at(x, 0, z - 0.3).x for x in LAMPS]
        n_planks = 9
        dz_plank = (deck_front - deck_back) / n_planks
        for p in range(n_planks):
            pz0 = deck_back + p * dz_plank + 0.008
            pz1 = deck_back + (p + 1) * dz_plank - 0.008
            splits = [
                deck_l,
                deck_l + (deck_r - deck_l) * (0.28 + 0.14 * ((p * 2) % 3) / 2),
                deck_l + (deck_r - deck_l) * (0.64 + 0.12 * ((p + 1) % 3) / 2),
                deck_r,
            ]
            for s_idx in range(len(splits) - 1):
                sx0 = splits[s_idx] + (0.008 if s_idx > 0 else 0.0)
                sx1 = splits[s_idx + 1] - (0.008 if s_idx < len(splits) - 2 else 0.0)
                mid_x, mid_z = (sx0 + sx1) / 2, (pz0 + pz1) / 2
                near_lamp = any(
                    math.hypot(mid_x - lx, mid_z - (z - 0.3)) < 0.90 for lx in lamp_xs
                )
                if near_lamp and p >= 4:
                    p_mat = "stage-boards-lit"
                else:
                    p_mat = (
                        "stage-boards" if (p + s_idx) % 2 == 0 else "stage-boards-alt"
                    )
                add_box(
                    stage,
                    (sx0, deck_top - 0.058, pz0),
                    (sx1, deck_top, pz1),
                    p_mat,
                    bevel=0.012,
                )
        # Thin brass stage-edge nosing strip catching the warm upper-left light along the front lip
        add_box(
            stage,
            (deck_l + 0.02, deck_top - 0.022, deck_front - 0.006),
            (deck_r - 0.02, deck_top - 0.004, deck_front + 0.012),
            "lamp-brass",
            bevel=0.004,
        )

        # 5. Classic warm brass theatre footlights with visible golden glow along the deck edge
        for frac in (0.12, 0.34, 0.66, 0.88):
            fx = st_l + span * frac
            fz = deck_front - 0.075
            add_box(
                stage,
                (fx - 0.098, deck_top - 0.004, fz - 0.045),
                (fx + 0.098, deck_top + 0.015, fz + 0.048),
                "lamp-post",
                bevel=0.004,
            )
            hood_rings: list[list[Point]] = []
            for hx in (fx - 0.084, fx - 0.052, fx + 0.052, fx + 0.084):
                r_h = 0.040 if abs(hx - fx) > 0.06 else 0.054
                ring = [
                    (
                        hx,
                        deck_top + 0.012 + r_h * math.sin(a),
                        fz + 0.036 - r_h * 0.72 * math.cos(a),
                    )
                    for a in (math.pi * k / 6 for k in range(7))
                ]
                hood_rings.append(ring)
            add_loft(
                stage,
                hood_rings,
                "lamp-brass",
                cap_start=True,
                cap_end=True,
                smooth=True,
            )
            add_ellipsoid(
                stage,
                (fx, deck_top + 0.048, fz - 0.018),
                (0.046, 0.030, 0.030),
                "bulb",
                sides=8,
                rings_n=4,
            )

        # 6. Vintage angled floor-monitor speaker tucked discreetly at back-left corner
        mon_x, mon_z = st_l + 0.56, st_back + 0.70
        add_rot_box(
            stage,
            (0.46, 0.25, 0.32),
            (mon_x, deck_top + 0.115, mon_z),
            (22, 18, 0),
            "monitor",
            bevel=0.020,
        )
        add_rot_box(
            stage,
            (0.38, 0.17, 0.024),
            (mon_x + 0.042, deck_top + 0.15, mon_z + 0.135),
            (22, 18, 0),
            "monitor-grille",
            bevel=0.006,
        )
        add_rot_box(
            stage,
            (0.075, 0.025, 0.016),
            (mon_x + 0.046, deck_top + 0.20, mon_z + 0.145),
            (22, 18, 0),
            "lamp-brass",
        )

        # 7. Classic 1950s microphone stand (`x_px = 811`) + coiled mic cable
        self.microphone(stage, lens.at(MIC, 0, z - 0.8).x, deck_top, z - 0.8, st_back)

        # 8. Two sculpted vintage standing pub-stage lamps (`LAMPS = 690, 950`)
        for x in LAMPS:
            self.lamp(stage, lens.at(x, 0, z - 0.3).x, deck_top, z - 0.3)

        room.hotspot("stage", stage.finish("stage"))

    def microphone(
        self, body: Body, x: float, deck: float, z: float, st_back: float
    ) -> None:
        """Classic weighted-base vintage stage microphone with telescoping chrome shaft,
        clutch collar, U-yoke swivel mount, ribbed pill capsule head, and coiled cable."""
        base_profile = [
            (0.0, 0.0),
            (0.175, 0.0),
            (0.175, 0.018),
            (0.155, 0.036),
            (0.112, 0.058),
            (0.060, 0.070),
            (0.040, 0.090),
            (0.026, 0.098),
        ]
        add_lathe(body, (x, deck, z), base_profile, "mic", sides=14, smooth=True)

        pole_mid, pole_top = deck + 0.44, deck + 0.77
        add_tube(
            body,
            [(x, deck + 0.08, z), (x, pole_mid, z)],
            [0.022, 0.020],
            "mic",
            sides=10,
        )
        clutch_prof = [
            (0.022, -0.025),
            (0.034, -0.016),
            (0.036, 0.0),
            (0.034, 0.018),
            (0.020, 0.028),
        ]
        add_lathe(
            body, (x, pole_mid, z), clutch_prof, "lamp-brass", sides=12, smooth=True
        )
        add_tube(
            body,
            [(x, pole_mid + 0.02, z), (x, pole_top, z)],
            [0.014, 0.013],
            "mic-chrome",
            sides=10,
        )

        head_y, head_z = pole_top + 0.095, z - 0.01
        yoke_path = [
            (x - 0.058, head_y, head_z),
            (x - 0.056, pole_top + 0.02, z),
            (x, pole_top, z),
            (x + 0.056, pole_top + 0.02, z),
            (x + 0.058, head_y, head_z),
        ]
        add_tube(body, yoke_path, 0.010, "mic-chrome", sides=6)

        add_ellipsoid(
            body,
            (x, head_y + 0.01, head_z),
            (0.054, 0.078, 0.048),
            "mic-chrome",
            sides=14,
            rings_n=8,
            rot_xyz=(-12, 0, 0),
        )
        for dy in (-0.028, 0.0, 0.028):
            r_band = 0.054 * math.sqrt(max(0.15, 1.0 - (dy / 0.082) ** 2))
            add_ellipsoid(
                body,
                (x, head_y + 0.01 + dy, head_z + 0.004),
                (r_band * 1.04, 0.010, 0.050),
                "mic-grille",
                sides=12,
                rings_n=4,
                rot_xyz=(-12, 0, 0),
            )
        add_rot_box(
            body,
            (0.016, 0.135, 0.024),
            (x, head_y + 0.01, head_z + 0.040),
            (-12, 0, 0),
            "mic-chrome",
            bevel=0.005,
        )

        cable = [
            (x - 0.018, pole_top - 0.03, z - 0.015),
            (x - 0.035, pole_mid + 0.08, z - 0.03),
            (x - 0.04, deck + 0.18, z - 0.05),
            (x - 0.14, deck + 0.016, z - 0.16),
            (x - 0.42, deck + 0.014, z - 0.28),
            (x - 0.65, deck + 0.014, z - 0.58),
            (x - 0.52, deck + 0.014, z - 0.96),
            (x - 0.85, deck + 0.014, st_back + 0.25),
        ]
        add_tube(body, cable, 0.013, "mic", sides=6)

    def lamp(self, body: Body, x: float, deck: float, z: float) -> None:
        """A sculpted vintage pub-stage lamp on its turned pedestal stand, with brass collars,
        bell-flared green enamel shade, rolled trim lip, brass pull-chain toggle, and warm bulb."""
        top = self.lens.at(0, 150, z).y
        base_prof = [
            (0.0, 0.0),
            (0.20, 0.0),
            (0.20, 0.028),
            (0.175, 0.048),
            (0.145, 0.068),
            (0.105, 0.115),
            (0.072, 0.148),
            (0.046, 0.175),
        ]
        add_lathe(body, (x, deck, z), base_prof, "lamp-post", sides=14, smooth=True)
        collar_prof = [(0.044, 0.0), (0.062, 0.018), (0.058, 0.045), (0.036, 0.062)]
        add_lathe(
            body, (x, deck + 0.165, z), collar_prof, "lamp-brass", sides=12, smooth=True
        )

        pole_h = top - deck - 0.06
        mid_y = deck + pole_h * 0.56
        add_tube(
            body,
            [(x, deck + 0.21, z), (x, mid_y, z), (x, top - 0.04, z)],
            [0.034, 0.028, 0.024],
            "lamp-post",
            sides=10,
        )
        knot_prof = [
            (0.028, -0.045),
            (0.048, -0.015),
            (0.052, 0.0),
            (0.048, 0.015),
            (0.026, 0.045),
        ]
        add_lathe(body, (x, mid_y, z), knot_prof, "lamp-brass", sides=12, smooth=True)

        cap_prof = [
            (0.088, -0.055),
            (0.106, -0.035),
            (0.095, -0.008),
            (0.054, 0.018),
            (0.022, 0.034),
            (0.030, 0.044),
            (0.0, 0.056),
        ]
        add_lathe(
            body, (x, top - 0.015, z), cap_prof, "lamp-brass", sides=14, smooth=True
        )

        shade_y = top - 0.042
        shade_prof = [
            (0.095, 0.0),
            (0.155, -0.048),
            (0.228, -0.140),
            (0.295, -0.242),
            (0.348, -0.326),
            (0.364, -0.354),
            (0.350, -0.372),
            (0.320, -0.368),
        ]
        tilt = math.radians(-8.0)
        ct, st = math.cos(tilt), math.sin(tilt)
        sides = 16
        outer_rings: list[list[Point]] = []
        for r, dy in shade_prof:
            ring: list[Point] = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                lx, ly, lz = r * math.cos(a), dy, r * math.sin(a)
                ring.append(
                    (x + lx, shade_y + ly * ct - lz * st, z + ly * st + lz * ct)
                )
            outer_rings.append(ring)
        add_loft(
            body, outer_rings, "lamp-shade", cap_start=True, cap_end=False, smooth=True
        )

        # Delicate brass pinstripe band wrapping mid-way down the green enamel shade
        band_rings: list[list[Point]] = []
        for r, dy in ((0.295, -0.236), (0.304, -0.246), (0.300, -0.256)):
            ring = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                lx, ly, lz = r * math.cos(a), dy, r * math.sin(a)
                ring.append(
                    (x + lx, shade_y + ly * ct - lz * st, z + ly * st + lz * ct)
                )
            band_rings.append(ring)
        add_loft(
            body, band_rings, "lamp-brass", cap_start=False, cap_end=False, smooth=True
        )

        rim_rings: list[list[Point]] = []
        for r, dy in (
            (0.358, -0.340),
            (0.370, -0.356),
            (0.355, -0.375),
            (0.330, -0.369),
        ):
            ring = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                lx, ly, lz = r * math.cos(a), dy, r * math.sin(a)
                ring.append(
                    (x + lx, shade_y + ly * ct - lz * st, z + ly * st + lz * ct)
                )
            rim_rings.append(ring)
        add_loft(
            body,
            rim_rings,
            "lamp-shade-trim",
            cap_start=False,
            cap_end=False,
            smooth=True,
        )

        inner_rings: list[list[Point]] = []
        for r, dy in ((0.316, -0.358), (0.228, -0.248), (0.120, -0.142)):
            ring = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                lx, ly, lz = r * math.cos(a), dy, r * math.sin(a)
                ring.append(
                    (x + lx, shade_y + ly * ct - lz * st, z + ly * st + lz * ct)
                )
            inner_rings.append(ring)
        add_loft(
            body,
            inner_rings,
            "sign-gold",
            cap_start=False,
            cap_end=True,
            smooth=True,
            pole_end=(x, shade_y - 0.11 * ct, z - 0.11 * st),
        )

        # Subtle brass pull-chain and acorn toggle dangling cleanly under the lamp socket
        chain_x = x + 0.118
        chain_top = shade_y - 0.30
        chain_bot = shade_y - 0.50
        add_tube(
            body,
            [(chain_x, chain_top, z + 0.02), (chain_x, chain_bot, z + 0.02)],
            0.007,
            "lamp-brass",
            sides=4,
        )
        add_ellipsoid(
            body,
            (chain_x, chain_bot - 0.026, z + 0.02),
            (0.022, 0.032, 0.022),
            "sign-gold",
            sides=8,
            rings_n=4,
        )

        bulb_dy = -0.315
        add_ellipsoid(
            body,
            (x, shade_y + bulb_dy * ct, z + bulb_dy * st),
            (0.118, 0.106, 0.118),
            "bulb",
            sides=12,
            rings_n=6,
        )

    # --- Zone 1 (Left): Dream Café Terrace (`hit_cafe-table`, `hit_turntable`) -------------------

    def _cafe_chair(
        self, body: Body, cx: float, cz_front: float, *, yaw_deg: float = 0.0
    ) -> None:
        """A Parisian/Punland bistro chair with seat top at y = 0.45 m and front edge at
        `cz_front` when facing `+Z`, so a seated character (`pose: "sit"`) sits cleanly on it."""
        yaw = math.radians(yaw_deg)
        cy, sy = math.cos(yaw), math.sin(yaw)
        seat_y = 0.45
        seat_d = 0.36
        self.chairs += 1
        self.room.seat(f"cafe-{self.chairs}", (cx, seat_y, cz_front), facing=yaw_deg, kind="chair")
        # Pivot around seat centre so rotated chairs spin naturally around their middle.
        scx = cx - seat_d * 0.5 * sy
        scz = cz_front - seat_d * 0.5 * cy

        def pt(lx: float, ly: float, lz: float) -> Point:
            return (scx + lx * cy + lz * sy, ly, scz - lx * sy + lz * cy)

        # Four gently splayed tapered dark-wood legs
        for sx in (-0.16, 0.16):
            for sz in (-0.15, 0.15):
                p_bot = pt(sx * 1.12, 0.0, sz * 1.12)
                p_top = pt(sx, seat_y - 0.03, sz)
                add_tube(body, [p_bot, p_top], [0.014, 0.019], "wood-dark", sides=6)
        # Side stretcher rails for crisp silhouette
        add_tube(
            body,
            [pt(-0.16, 0.18, -0.15), pt(0.16, 0.18, -0.15)],
            0.010,
            "wood-dark",
            sides=5,
        )
        add_tube(
            body,
            [pt(-0.16, 0.18, 0.14), pt(0.16, 0.18, 0.14)],
            0.010,
            "wood-dark",
            sides=5,
        )
        # Seat frame & plush indie-dusk cushion
        add_rot_box(
            body,
            (0.40, 0.045, seat_d),
            (scx, seat_y - 0.025, scz),
            (0, yaw_deg, 0),
            "wood-dark",
            bevel=0.010,
        )
        add_rot_box(
            body,
            (0.37, 0.042, seat_d - 0.03),
            (scx, seat_y + 0.004, scz),
            (0, yaw_deg, 0),
            "velvet",
            bevel=0.014,
        )
        # Curved bistro backrest posts + arched crest rail & centre splat
        for sx in (-0.16, 0.16):
            back_path = [
                pt(sx, seat_y, -0.15),
                pt(sx * 1.02, seat_y + 0.22, -0.175),
                pt(sx * 1.04, seat_y + 0.44, -0.205),
            ]
            add_tube(body, back_path, [0.017, 0.015, 0.014], "wood-dark", sides=6)
        crest = [
            pt(-0.17, seat_y + 0.42, -0.20),
            pt(-0.08, seat_y + 0.46, -0.215),
            pt(0.08, seat_y + 0.46, -0.215),
            pt(0.17, seat_y + 0.42, -0.20),
        ]
        add_tube(body, crest, 0.018, "wood-dark", sides=6)
        add_tube(
            body,
            [pt(-0.15, seat_y + 0.25, -0.18), pt(0.15, seat_y + 0.25, -0.18)],
            0.012,
            "lamp-brass",
            sides=5,
        )

    def _coffee_cup(
        self,
        body: Body,
        x: float,
        y: float,
        z: float,
        *,
        cup_part: str = "chalk",
        saucer_part: str = "paper",
    ) -> None:
        """Tiny sculpted ceramic café cup & saucer with dark coffee surface."""
        add_lathe(
            body,
            (x, y, z),
            [(0.0, 0.0), (0.068, 0.004), (0.078, 0.014), (0.056, 0.012), (0.0, 0.006)],
            saucer_part,
            sides=10,
            smooth=True,
        )
        add_lathe(
            body,
            (x, y + 0.008, z),
            [
                (0.0, 0.0),
                (0.032, 0.0),
                (0.042, 0.035),
                (0.046, 0.072),
                (0.040, 0.074),
                (0.036, 0.064),
            ],
            cup_part,
            sides=10,
            smooth=True,
        )
        add_ellipsoid(
            body, (x, y + 0.068, z), (0.037, 0.006, 0.037), "coffee", sides=8, rings_n=3
        )
        add_tube(
            body,
            [
                (x + 0.040, y + 0.060, z),
                (x + 0.062, y + 0.052, z),
                (x + 0.058, y + 0.028, z),
                (x + 0.036, y + 0.024, z),
            ],
            0.006,
            cup_part,
            sides=5,
        )

    def _table_lyric_page(
        self, body: Body, x: float, y: float, z: float, yaw_deg: float = 14.0
    ) -> None:
        """A slightly curled handwritten lyric page resting on a café table."""
        yaw = math.radians(yaw_deg)
        cy, sy = math.cos(yaw), math.sin(yaw)
        w, d = 0.17, 0.22
        grid: list[list[Point]] = []
        for r in range(3):
            v = -0.5 + r / 2
            row: list[Point] = []
            for c in range(4):
                u = -0.5 + c / 3
                lx, lz = u * w, v * d
                ly = y + 0.006 + 0.012 * max(0.0, u + 0.2) ** 2 + 0.006 * (v + 0.5) ** 2
                row.append((x + lx * cy + lz * sy, ly, z - lx * sy + lz * cy))
            grid.append(row)
        add_curved_sheet(body, grid, 0.004, "paper", smooth=True)

    def cafe_terrace(self) -> None:
        """Left zone: Dream Café Terrace with overhead string-light arch, glowing café lamp post,
        two bistro tables with chairs aligned to seated `compose.spots`, coffee cups & lyric pages."""
        room, body = self.room, self.body

        # 1. Vintage wrought-iron café lamp post (back-left) & matching arch post (center-left)
        lp_x, lp_z = -6.85, -3.35
        add_lathe(
            body,
            (lp_x, 0.0, lp_z),
            [(0.0, 0.0), (0.17, 0.0), (0.16, 0.04), (0.11, 0.12), (0.06, 0.24), (0.042, 0.34)],
            "lamp-post",
            sides=10,
            smooth=True,
        )
        add_tube(
            body,
            [(lp_x, 0.30, lp_z), (lp_x, 2.38, lp_z)],
            [0.040, 0.026],
            "lamp-post",
            sides=8,
        )
        add_lathe(
            body,
            (lp_x, 2.32, lp_z),
            [(0.032, 0.0), (0.068, 0.05), (0.095, 0.08), (0.06, 0.10)],
            "lamp-brass",
            sides=10,
            smooth=True,
        )
        # Glowing café lantern globe & brass cap
        add_ellipsoid(
            body, (lp_x, 2.52, lp_z), (0.155, 0.185, 0.155), "bulb", sides=12, rings_n=6
        )
        add_lathe(
            body,
            (lp_x, 2.66, lp_z),
            [(0.17, 0.0), (0.15, 0.035), (0.08, 0.075), (0.03, 0.11), (0.0, 0.16)],
            "lamp-post",
            sides=10,
            smooth=True,
        )
        # Decorative lantern cage ribs
        for k in range(4):
            ang = k * math.pi / 2
            rx, rz = 0.162 * math.cos(ang), 0.162 * math.sin(ang)
            add_tube(
                body,
                [(lp_x + rx * 0.65, 2.38, lp_z + rz * 0.65), (lp_x + rx, 2.52, lp_z + rz), (lp_x + rx * 0.72, 2.68, lp_z + rz * 0.72)],
                0.008,
                "lamp-brass",
                sides=4,
            )

        # Inner terrace arch post (x = -2.35, z = -3.45)
        ap_x, ap_z = -2.35, -3.45
        add_lathe(
            body,
            (ap_x, 0.0, ap_z),
            [(0.0, 0.0), (0.13, 0.0), (0.12, 0.04), (0.07, 0.14), (0.036, 0.24)],
            "lamp-post",
            sides=10,
            smooth=True,
        )
        add_tube(
            body,
            [(ap_x, 0.20, ap_z), (ap_x, 2.26, ap_z)],
            [0.034, 0.022],
            "lamp-post",
            sides=8,
        )
        add_ellipsoid(
            body, (ap_x, 2.30, ap_z), (0.048, 0.056, 0.048), "lamp-brass", sides=8, rings_n=4
        )

        # Front-left terrace bollard post for secondary string-light sweep
        fp_x, fp_z = -6.92, -0.45
        add_tube(
            body, [(fp_x, 0.0, fp_z), (fp_x, 1.88, fp_z)], [0.036, 0.022], "lamp-post", sides=8
        )
        add_ellipsoid(
            body, (fp_x, 1.92, fp_z), (0.045, 0.05, 0.045), "lamp-brass", sides=8, rings_n=4
        )

        # Overhead catenary café string-light arch with warm glowing bulbs
        def string_lights(p0: Point, p1: Point, sag: float, n_bulbs: int) -> None:
            pts: list[Point] = []
            steps = n_bulbs * 2 + 2
            for i in range(steps + 1):
                t = i / steps
                sx = p0[0] + (p1[0] - p0[0]) * t
                sz = p0[2] + (p1[2] - p0[2]) * t
                sy = p0[1] + (p1[1] - p0[1]) * t - sag * 4.0 * t * (1.0 - t)
                pts.append((sx, sy, sz))
            add_tube(body, pts, 0.009, "wire", sides=4)
            for b in range(n_bulbs):
                t = (b + 1) / (n_bulbs + 1)
                bx = p0[0] + (p1[0] - p0[0]) * t
                bz = p0[2] + (p1[2] - p0[2]) * t
                by = p0[1] + (p1[1] - p0[1]) * t - sag * 4.0 * t * (1.0 - t)
                add_tube(body, [(bx, by, bz), (bx, by - 0.05, bz)], 0.011, "lamp-brass", sides=5)
                add_ellipsoid(
                    body,
                    (bx, by - 0.095, bz),
                    (0.046, 0.056, 0.046),
                    "bulb" if b % 2 == 0 else "lamp-amber",
                    sides=8,
                    rings_n=4,
                )

        string_lights((lp_x, 2.34, lp_z), (ap_x, 2.24, ap_z), 0.34, 7)
        string_lights((lp_x, 2.28, lp_z), (fp_x, 1.86, fp_z), 0.22, 4)

        # 2. Clickable `hit_cafe-table`: two bistro tables, four chairs, cups, candle & lyric sheets
        cafe = room.body()

        # Bistro Table 1 (round cast-iron table at x = -5.15, z = -2.25)
        t1x, t1z, t1h = -5.15, -2.25, 0.72
        add_lathe(
            cafe,
            (t1x, 0.0, t1z),
            [
                (0.0, 0.0),
                (0.24, 0.0),
                (0.22, 0.032),
                (0.11, 0.075),
                (0.048, 0.14),
                (0.034, 0.38),
                (0.044, 0.44),
                (0.032, 0.64),
                (0.14, 0.685),
            ],
            "lamp-post",
            sides=12,
            smooth=True,
        )
        add_lathe(
            cafe,
            (t1x, t1h - 0.04, t1z),
            [(0.0, 0.0), (0.405, 0.0), (0.415, 0.018), (0.415, 0.032), (0.395, 0.040), (0.0, 0.040)],
            "paper",
            sides=16,
            smooth=True,
        )
        add_lathe(
            cafe,
            (t1x, t1h - 0.036, t1z),
            [(0.416, 0.0), (0.422, 0.016), (0.416, 0.034)],
            "lamp-brass",
            sides=16,
            cap_start=False,
            cap_end=False,
            smooth=True,
        )
        self._coffee_cup(cafe, t1x - 0.14, t1h, t1z - 0.08, cup_part="teal", saucer_part="chalk")
        self._coffee_cup(cafe, t1x + 0.16, t1h, t1z + 0.06, cup_part="chalk", saucer_part="paper-shade")
        self._table_lyric_page(cafe, t1x - 0.04, t1h, t1z + 0.14, yaw_deg=-18.0)

        # Chairs around Table 1 (aligned to compose spots 5 & 8)
        self._cafe_chair(cafe, -5.15, -2.85, yaw_deg=0.0)
        self._cafe_chair(cafe, -5.90, -2.15, yaw_deg=0.0)

        # Bistro Table 2 (warm wood square café table at x = -3.35, z = -2.02, visible in start view!)
        t2x, t2z, t2h = -3.35, -2.02, 0.72
        add_lathe(
            cafe,
            (t2x, 0.0, t2z),
            [
                (0.0, 0.0),
                (0.22, 0.0),
                (0.20, 0.03),
                (0.09, 0.07),
                (0.042, 0.14),
                (0.034, 0.65),
                (0.14, 0.68),
            ],
            "lamp-post",
            sides=12,
            smooth=True,
        )
        add_box(
            cafe,
            (t2x - 0.35, t2h - 0.042, t2z - 0.29),
            (t2x + 0.35, t2h, t2z + 0.29),
            "wood-warm",
            bevel=0.014,
        )
        add_box(
            cafe,
            (t2x - 0.36, t2h - 0.032, t2z - 0.30),
            (t2x + 0.36, t2h - 0.012, t2z + 0.30),
            "lamp-brass",
            bevel=0.005,
        )
        self._coffee_cup(cafe, t2x - 0.16, t2h, t2z - 0.06, cup_part="chalk", saucer_part="paper")
        self._table_lyric_page(cafe, t2x + 0.10, t2h, t2z + 0.05, yaw_deg=22.0)
        # Warm glowing tabletop brass café candle lamp
        add_lathe(
            cafe,
            (t2x + 0.16, t2h, t2z - 0.13),
            [(0.0, 0.0), (0.048, 0.0), (0.042, 0.018), (0.022, 0.035), (0.042, 0.05)],
            "lamp-brass",
            sides=10,
            smooth=True,
        )
        add_ellipsoid(
            cafe, (t2x + 0.16, t2h + 0.105, t2z - 0.13), (0.044, 0.068, 0.044), "bulb", sides=10, rings_n=5
        )
        add_lathe(
            cafe,
            (t2x + 0.16, t2h + 0.162, t2z - 0.13),
            [(0.052, 0.0), (0.040, 0.022), (0.0, 0.036)],
            "lamp-brass",
            sides=10,
            smooth=True,
        )

        # Chairs around Table 2: Chair 2A matches Spot 0 (-3.35, -2.65); Chair 2B angled beside table
        self._cafe_chair(cafe, -3.35, -2.65, yaw_deg=0.0)
        self._cafe_chair(cafe, -2.58, -2.02, yaw_deg=-72.0)

        room.hotspot("cafe-table", cafe.finish("cafe-table"))

    def turntable(self) -> None:
        """Left zone: Surreal floating mid-century vinyl turntable console (`hit_turntable`)
        hovering just above a stone shard at x = -6.35, z = -1.15: open-front walnut credenza on
        splayed tapered legs with brass ferrules, real recessed vinyl cubby, slatted brass speaker
        grille, rotary knobs, spinning LP, chrome tonearm and drifting golden note."""
        room = self.room
        tt = room.body()
        cx, cz = -6.35, -1.15
        yaw_deg = 18.0
        yaw_t = math.radians(yaw_deg)
        cyt, syt = math.cos(yaw_t), math.sin(yaw_t)

        def pt(lx: float, ly: float, lz: float) -> Point:
            return (cx + lx * cyt + lz * syt, ly, cz - lx * syt + lz * cyt)

        # Small hovering bedrock plinth grounding the surreal console visually
        add_faceted_rock(tt, (cx, 0.08, cz), 0.36, 0.09, 0.28, "rock-ledge", seed=61, sides=7)

        # Four mid-century splayed tapered legs with brass ferrules (y = 0.14..0.34)
        cab_bot, y1 = 0.34, 0.82
        for sx in (-0.28, 0.28):
            for sz in (-0.17, 0.17):
                p_bot = pt(sx * 1.12, 0.14, sz * 1.12)
                p_mid = pt(sx * 1.08, 0.20, sz * 1.08)
                p_top = pt(sx, cab_bot + 0.02, sz)
                add_tube(tt, [p_bot, p_mid], [0.015, 0.017], "lamp-brass", sides=6)
                add_tube(tt, [p_mid, p_top], [0.017, 0.024], "wood-dark", sides=6)

        # Open-front walnut credenza carcass (real hollow vinyl cubby on left, speaker bay on right)
        w, d = 0.72, 0.48
        # Overhanging chamfered top deck & bottom deck
        add_rot_box(tt, (w + 0.04, 0.044, d + 0.03), pt(0.0, y1 - 0.022, 0.0), (0, yaw_deg, 0), "wood-warm", bevel=0.010)
        add_rot_box(tt, (w, 0.040, d), pt(0.0, cab_bot + 0.020, 0.0), (0, yaw_deg, 0), "wood-dark", bevel=0.008)
        # Left outer side, right outer side, back panel, and vertical partition between cubby & speaker
        ch = y1 - cab_bot - 0.06
        cy_mid = 0.5 * (cab_bot + y1)
        add_rot_box(tt, (0.040, ch, d - 0.02), pt(-w * 0.5 + 0.02, cy_mid, 0.0), (0, yaw_deg, 0), "wood-warm", bevel=0.007)
        add_rot_box(tt, (0.040, ch, d - 0.02), pt(w * 0.5 - 0.02, cy_mid, 0.0), (0, yaw_deg, 0), "wood-warm", bevel=0.007)
        add_rot_box(tt, (w - 0.04, ch, 0.036), pt(0.0, cy_mid, -d * 0.5 + 0.018), (0, yaw_deg, 0), "wood-dark", bevel=0.004)
        add_rot_box(tt, (0.032, ch, d - 0.05), pt(0.11, cy_mid, -0.01), (0, yaw_deg, 0), "wood-dark", bevel=0.005)
        # Dark interior backdrop inside the open vinyl bay (left of partition)
        add_rot_box(tt, (0.41, ch - 0.02, 0.02), pt(-0.115, cy_mid, -d * 0.5 + 0.045), (0, yaw_deg, 0), "frame", bevel=0.003)

        # Six leaning colourful LP sleeves standing clearly inside the real open record cubby
        lp_specs = (
            (-0.26, "verse", 6),
            (-0.205, "paper", 4),
            (-0.145, "teal", 2),
            (-0.085, "velvet-light", -2),
            (-0.025, "sign-gold", -7),
            (0.035, "verse", -14),
        )
        for off, mat, tilt in lp_specs:
            add_rot_box(
                tt,
                (0.028, 0.31, 0.31),
                pt(off, cab_bot + 0.20, 0.03),
                (0, yaw_deg, tilt),
                mat,
                bevel=0.003,
            )

        # Right bay: recessed dark speaker cloth with vertical brass louver slats & two rotary knobs
        add_rot_box(tt, (0.20, 0.28, 0.028), pt(0.225, cy_mid + 0.04, d * 0.5 - 0.04), (0, yaw_deg, 0), "frame", bevel=0.004)
        for sl_i in range(5):
            sl_x = 0.145 + sl_i * 0.040
            add_rot_box(tt, (0.010, 0.26, 0.014), pt(sl_x, cy_mid + 0.04, d * 0.5 - 0.024), (0, yaw_deg, 0), "lamp-brass", bevel=0.002)
        for kx in (0.175, 0.275):
            add_lathe(
                tt,
                pt(kx, cab_bot + 0.085, d * 0.5 - 0.02),
                [(0.0, 0.0), (0.024, 0.0), (0.024, 0.018), (0.018, 0.024), (0.0, 0.024)],
                "sign-gold",
                sides=10,
                smooth=True,
            )
            add_ellipsoid(tt, pt(kx, cab_bot + 0.085, d * 0.5 + 0.006), (0.020, 0.020, 0.018), "lamp-brass", sides=8, rings_n=4)

        # Brass bezel & spinning black vinyl platter
        add_lathe(
            tt,
            (cx - 0.05, y1, cz),
            [(0.0, 0.0), (0.205, 0.0), (0.205, 0.024), (0.195, 0.028), (0.0, 0.028)],
            "lamp-brass",
            sides=18,
            smooth=True,
        )
        add_lathe(
            tt,
            (cx - 0.05, y1 + 0.026, cz),
            [(0.0, 0.0), (0.186, 0.0), (0.186, 0.012), (0.0, 0.012)],
            "vinyl",
            sides=18,
            smooth=True,
        )
        add_lathe(
            tt,
            (cx - 0.05, y1 + 0.037, cz),
            [(0.0, 0.0), (0.064, 0.0), (0.064, 0.005), (0.0, 0.005)],
            "verse",
            sides=14,
            smooth=True,
        )
        add_lathe(
            tt,
            (cx - 0.05, y1 + 0.041, cz),
            [(0.0, 0.0), (0.012, 0.0), (0.008, 0.034), (0.0, 0.038)],
            "sign-gold",
            sides=8,
            smooth=True,
        )
        # Sculpted chrome S-tonearm & counterweight
        arm_base = (cx + 0.19, y1 + 0.015, cz - 0.11)
        add_lathe(
            tt,
            arm_base,
            [(0.0, 0.0), (0.038, 0.0), (0.034, 0.042), (0.022, 0.055)],
            "mic-chrome",
            sides=10,
            smooth=True,
        )
        add_tube(
            tt,
            [
                (cx + 0.21, y1 + 0.064, cz - 0.14),
                (cx + 0.19, y1 + 0.066, cz - 0.11),
                (cx + 0.15, y1 + 0.062, cz - 0.01),
                (cx + 0.09, y1 + 0.052, cz + 0.08),
            ],
            0.008,
            "mic-chrome",
            sides=6,
        )
        # Glowing warm amber power indicator light
        add_ellipsoid(
            tt, (cx + 0.22, y1 + 0.016, cz + 0.12), (0.022, 0.016, 0.022), "bulb", sides=8, rings_n=4
        )
        # Floating golden musical note hovering playfully above the spinning LP
        add_ellipsoid(
            tt, (cx - 0.06, y1 + 0.28, cz), (0.045, 0.032, 0.022), "stave-gold", sides=8, rings_n=4, rot_xyz=(0, 0, 20)
        )
        add_tube(
            tt,
            [(cx - 0.022, y1 + 0.28, cz), (cx - 0.022, y1 + 0.48, cz), (cx + 0.045, y1 + 0.42, cz)],
            [0.009, 0.008, 0.006],
            "stave-gold",
            sides=5,
        )

        room.hotspot("turntable", tt.finish("turntable"))

    # --- Zone 2 (Center): Giant Songbook (`hit_songbook`, built in songbook()) & Verse Sign -----------

    def dream_piano(self) -> None:
        """Right zone: Surreal Victorian dream upright piano with brass sconces, sheet music,
        floating notes and a velvet bench, at x = +6.45 by the metronome. It swapped places with
        the songbook (Alex, 2026-12-11), so the songbook is the first thing behind the player."""
        room = self.room
        piano = room.body()
        px, pz = 6.45, -2.62  # piano back at -2.90, keyboard front around -2.32
        pw = 1.38
        # Lower base plinth & 3 brass pedals
        add_box(
            piano,
            (px - pw / 2 - 0.03, 0.0, pz - 0.28),
            (px + pw / 2 + 0.03, 0.09, pz + 0.29),
            "frame",
            bevel=0.014,
        )
        for pdx in (-0.11, 0.0, 0.11):
            add_box(
                piano,
                (px + pdx - 0.024, 0.06, pz + 0.24),
                (px + pdx + 0.024, 0.095, pz + 0.34),
                "lamp-brass",
                bevel=0.006,
            )
        # Main upright cabinet body
        add_box(
            piano,
            (px - pw / 2, 0.08, pz - 0.27),
            (px + pw / 2, 1.24, pz + 0.14),
            "stage",
            bevel=0.020,
        )
        # Crown cornice lid & brass trim
        add_box(
            piano,
            (px - pw / 2 - 0.045, 1.22, pz - 0.30),
            (px + pw / 2 + 0.045, 1.30, pz + 0.18),
            "wood-dark",
            bevel=0.016,
        )
        # Recessed fielded front panels on upper facade
        for side_i in (-1, 0, 1):
            cx_p = px + side_i * 0.40
            add_box(
                piano,
                (cx_p - 0.16, 0.84, pz + 0.12),
                (cx_p + 0.16, 1.16, pz + 0.165),
                "stage-panel",
                bevel=0.010,
            )
        # Protruding keyboard shelf + curved front console legs
        add_box(
            piano,
            (px - pw / 2 - 0.02, 0.67, pz + 0.10),
            (px + pw / 2 + 0.02, 0.74, pz + 0.34),
            "wood-dark",
            bevel=0.014,
        )
        for sx in (-pw / 2 + 0.06, pw / 2 - 0.06):
            add_box(
                piano,
                (px + sx - 0.055, 0.08, pz + 0.22),
                (px + sx + 0.055, 0.69, pz + 0.31),
                "stage",
                bevel=0.012,
            )
            add_box(
                piano,
                (px + sx - 0.06, 0.72, pz + 0.12),
                (px + sx + 0.06, 0.82, pz + 0.34),
                "wood-dark",
                bevel=0.010,
            )
        # Ivory white keybed & ebony black keys (clean stylized low-poly clusters)
        add_box(
            piano,
            (px - pw / 2 + 0.11, 0.735, pz + 0.15),
            (px + pw / 2 - 0.11, 0.768, pz + 0.325),
            "chalk",
            bevel=0.005,
        )
        # 5 stylized octave groups of ebony sharps/flats
        n_oct = 4
        kb_l = px - pw / 2 + 0.14
        kb_span = pw - 0.28
        for oct_i in range(n_oct):
            ox = kb_l + oct_i * (kb_span / n_oct)
            step = (kb_span / n_oct) / 7.0
            for k_idx in (0.7, 1.7, 3.7, 4.7, 5.7):
                kx = ox + k_idx * step
                add_box(
                    piano,
                    (kx - step * 0.28, 0.764, pz + 0.155),
                    (kx + step * 0.28, 0.790, pz + 0.255),
                    "piano-keys-dark",
                )
        # Tilted wooden music ledge + open double-page folio with staves & musical notes
        add_box(piano, (px - 0.30, 0.79, pz + 0.14), (px + 0.30, 0.82, pz + 0.23), "wood-dark", bevel=0.005)
        for side_s, yaw_p in ((-1, 7), (1, -7)):
            add_rot_box(
                piano,
                (0.225, 0.28, 0.012),
                (px + side_s * 0.114, 0.945, pz + 0.195),
                (-16, yaw_p, 0),
                "paper",
                bevel=0.003,
            )
            # Crisp dark ink staff bars & noteheads printed on each open page
            for st_y in (1.03, 1.005, 0.98, 0.92, 0.895, 0.87):
                dz_s = (0.945 - st_y) * math.tan(math.radians(16))
                add_rot_box(
                    piano,
                    (0.165, 0.005, 0.004),
                    (px + side_s * 0.114, st_y, pz + 0.204 + dz_s),
                    (-16, yaw_p, 0),
                    "piano-keys-dark",
                )
            for nx_off, ny_off in ((-0.045, 0.055), (0.01, 0.035), (0.05, 0.06), (-0.03, -0.045), (0.035, -0.025)):
                ny_n = 0.945 + ny_off
                dz_n = (0.945 - ny_n) * math.tan(math.radians(16))
                add_rot_box(
                    piano,
                    (0.018, 0.014, 0.006),
                    (px + side_s * 0.114 + nx_off, ny_n, pz + 0.207 + dz_n),
                    (-16, yaw_p, 15),
                    "piano-keys-dark",
                )
        # Subtle spine shadow seam down the open book centre
        add_rot_box(piano, (0.010, 0.275, 0.014), (px, 0.945, pz + 0.190), (-16, 0, 0), "paper-shade")
        # Twin brass Victorian candle sconces with warm glowing bulbs flanking the sheet music
        for sx in (-0.42, 0.42):
            add_tube(
                piano,
                [(px + sx, 1.00, pz + 0.14), (px + sx, 0.97, pz + 0.26), (px + sx, 1.02, pz + 0.26)],
                0.012,
                "lamp-brass",
                sides=6,
            )
            add_lathe(
                piano,
                (px + sx, 1.02, pz + 0.26),
                [(0.0, 0.0), (0.042, 0.005), (0.022, 0.02), (0.018, 0.09)],
                "chalk",
                sides=8,
                smooth=True,
            )
            add_ellipsoid(
                piano, (px + sx, 1.14, pz + 0.26), (0.022, 0.042, 0.022), "bulb", sides=8, rings_n=4
            )
        # Floating golden musical note drifting up from the piano top
        add_ellipsoid(
            piano, (px + 0.22, 1.54, pz - 0.02), (0.052, 0.036, 0.024), "stave-gold", sides=8, rings_n=4, rot_xyz=(0, 0, 22)
        )
        add_tube(
            piano,
            [(px + 0.262, 1.54, pz - 0.02), (px + 0.262, 1.76, pz - 0.02), (px + 0.34, 1.69, pz - 0.02)],
            [0.010, 0.009, 0.006],
            "stave-gold",
            sides=5,
        )

        # Piano Bench directly in front (seat top y = 0.45 m)
        bz_front = pz + 0.72
        bz_back = pz + 0.40
        add_box(
            piano,
            (px - 0.36, 0.37, bz_back),
            (px + 0.36, 0.42, bz_front),
            "wood-dark",
            bevel=0.012,
        )
        add_box(
            piano,
            (px - 0.35, 0.415, bz_back + 0.01),
            (px + 0.35, 0.460, bz_front - 0.01),
            "velvet",
            bevel=0.018,
        )
        for lx in (px - 0.31, px + 0.31):
            for lz in (bz_back + 0.04, bz_front - 0.04):
                add_tube(piano, [(lx, 0.0, lz), (lx, 0.38, lz)], [0.018, 0.024], "wood-dark", sides=6)

        room.hotspot("dream-piano", piano.finish("dream-piano"))

    # --- Zone 3 (Right): Listening Lounge (`hit_lounge`), Dream Piano (`hit_dream-piano`) & Landmark -

    def lounge(self) -> None:
        """Right zone: Curved indie-dusk velvet banquette / dream couch, low mid-century coffee
        table with warm glowing lamp, and a woven teal rug on the slab (seats align to spots 4 & 7)."""
        room, body = self.room, self.body
        lx = 4.45

        # 1. Woven indie-dusk lounge rug on the slab (in `body`, so floor clicks walk cleanly on it!)
        body.plate(
            [
                (lx - 1.38, 0.0035, -3.52),
                (lx + 1.38, 0.0035, -3.52),
                (lx + 1.38, 0.0035, -1.46),
                (lx - 1.38, 0.0035, -1.46),
            ],
            "rug-border",
            UP,
        )
        body.plate(
            [
                (lx - 1.28, 0.0045, -3.42),
                (lx + 1.28, 0.0045, -3.42),
                (lx + 1.28, 0.0045, -1.56),
                (lx - 1.28, 0.0045, -1.56),
            ],
            "rug-teal",
            UP,
        )

        # Woven geometric inner gold diamond & border trim on the lounge rug
        body.plate(
            [
                (lx - 1.12, 0.0052, -3.26),
                (lx + 1.12, 0.0052, -3.26),
                (lx + 1.12, 0.0052, -1.72),
                (lx - 1.12, 0.0052, -1.72),
            ],
            "rug-border",
            UP,
        )
        body.plate(
            [
                (lx - 1.07, 0.0058, -3.21),
                (lx + 1.07, 0.0058, -3.21),
                (lx + 1.07, 0.0058, -1.77),
                (lx - 1.07, 0.0058, -1.77),
            ],
            "rug-teal",
            UP,
        )

        # 2. Clickable `hit_lounge`: curved 3-bay velvet dream couch + low coffee table + warm lamp
        lng = room.body()
        seat_y = 0.45
        places: list[tuple[Point, float]] = []

        def couch_bay(
            cx: float, cz: float, width: float, yaw_deg: float, *, arm_side: int = 0
        ) -> None:
            yaw = math.radians(yaw_deg)
            cy, sy = math.cos(yaw), math.sin(yaw)

            def bay_pt(lx: float, ly: float, lz: float) -> Point:
                # Matches add_rot_box(rot_xyz=(0, yaw_deg, 0)) where local +X/+Z rotate by yaw around +Y.
                return (cx + lx * cy + lz * sy, ly, cz - lx * sy + lz * cy)

            # Its place: the cushion's front edge, the way the bay faces.
            places.append((bay_pt(0.0, seat_y + 0.015, 0.34), yaw_deg))
            # Base plinth & plush velvet cushion (front edge sits cleanly around z ~ -2.75)
            add_rot_box(
                lng, (width, 0.24, 0.66), (cx, 0.22, cz), (0, yaw_deg, 0), "velvet-deep", bevel=0.022
            )
            add_rot_box(
                lng,
                (width - 0.04, 0.14, 0.60),
                bay_pt(0.0, seat_y - 0.055, 0.04),
                (0, yaw_deg, 0),
                "velvet-light",
                bevel=0.030,
            )
            # High curved backrest with proud button tufts cleanly on the front face
            add_rot_box(
                lng,
                (width - 0.01, 0.62, 0.20),
                bay_pt(0.0, 0.68, -0.24),
                (0, yaw_deg, 0),
                "velvet",
                bevel=0.032,
            )
            for tx in (-width * 0.24, width * 0.24):
                for ty in (0.63, 0.81):
                    add_ellipsoid(
                        lng,
                        bay_pt(tx, ty, -0.132),
                        (0.020, 0.020, 0.014),
                        "velvet-deep",
                        sides=6,
                        rings_n=3,
                    )
            # Tapered wooden feet
            for fx in (-width * 0.40, width * 0.40):
                for fz in (-0.25, 0.25):
                    p0 = bay_pt(fx, 0.0, fz)
                    p1 = bay_pt(fx, 0.11, fz)
                    add_tube(lng, [p0, p1], [0.018, 0.026], "wood-dark", sides=6)
            # Rolled velvet bolster arm on outer ends with brass studs
            if arm_side != 0:
                ax_l = arm_side * (width * 0.5 + 0.07)
                add_rot_box(
                    lng,
                    (0.16, 0.50, 0.70),
                    bay_pt(ax_l, 0.36, 0.0),
                    (0, yaw_deg, 0),
                    "velvet",
                    bevel=0.042,
                )
                for k in range(3):
                    add_ellipsoid(
                        lng,
                        bay_pt(ax_l, 0.24 + k * 0.12, 0.355),
                        (0.014, 0.014, 0.012),
                        "lamp-brass",
                        sides=6,
                        rings_n=3,
                    )

        # Curved 3-bay banquette with clean cushion seams and zero overlapping geometry
        couch_bay(lx - 0.86, -3.05, 0.82, 10.0, arm_side=-1)
        couch_bay(lx, -3.14, 0.86, 0.0, arm_side=0)
        couch_bay(lx + 0.86, -3.05, 0.82, -10.0, arm_side=1)
        # Soft angled accent throw pillows tucked into both outer banquette corners
        add_rot_box(lng, (0.28, 0.28, 0.11), (lx - 1.06, 0.62, -3.02), (-14, 24, 16), "sign-gold", bevel=0.036)
        add_rot_box(lng, (0.28, 0.28, 0.11), (lx + 1.06, 0.62, -3.02), (-14, -24, -16), "teal", bevel=0.036)
        for n, (front, facing) in enumerate(places, start=1):
            room.seat(f"lounge-{n}", front, facing=facing, kind="banquette")

        # Low mid-century coffee table in front of the couch (x = 4.45, z = -1.92)
        tx, tz, th = lx, -1.92, 0.42
        add_box(
            lng,
            (tx - 0.62, th - 0.052, tz - 0.27),
            (tx + 0.62, th, tz + 0.27),
            "wood-warm",
            bevel=0.018,
        )
        add_box(
            lng,
            (tx - 0.52, th - 0.12, tz - 0.20),
            (tx + 0.52, th - 0.048, tz + 0.20),
            "wood-dark",
            bevel=0.010,
        )
        for sx in (-0.50, 0.50):
            for sz in (-0.19, 0.19):
                add_tube(
                    lng,
                    [(tx + sx * 1.12, 0.0, tz + sz * 1.12), (tx + sx, th - 0.06, tz + sz)],
                    [0.015, 0.022],
                    "wood-dark",
                    sides=6,
                )
        # Vinyl sleeve & teacup on left side of coffee table
        add_rot_box(lng, (0.28, 0.014, 0.28), (tx - 0.30, th + 0.008, tz + 0.02), (0, 14, 0), "teal", bevel=0.003)
        add_lathe(
            lng, (tx - 0.22, th + 0.014, tz - 0.03), [(0.0, 0.0), (0.12, 0.0), (0.12, 0.006), (0.0, 0.006)], "vinyl", sides=14
        )
        self._coffee_cup(lng, tx + 0.05, th, tz + 0.08, cup_part="chalk", saucer_part="paper")

        # Warm glowing lounge table lamp on the right end of the coffee table
        lpx, lpz = tx + 0.40, tz - 0.02
        add_lathe(
            lng,
            (lpx, th, lpz),
            [
                (0.0, 0.0),
                (0.095, 0.0),
                (0.090, 0.024),
                (0.058, 0.055),
                (0.072, 0.115),
                (0.032, 0.19),
                (0.020, 0.24),
            ],
            "lamp-brass",
            sides=12,
            smooth=True,
        )
        # Glowing pleated amber shade & bright warm bulb
        add_lathe(
            lng,
            (lpx, th + 0.20, lpz),
            [(0.175, 0.0), (0.150, 0.11), (0.105, 0.22), (0.095, 0.23)],
            "lamp-amber",
            sides=14,
            cap_start=False,
            cap_end=True,
            smooth=True,
        )
        add_ellipsoid(
            lng, (lpx, th + 0.24, lpz), (0.068, 0.068, 0.068), "bulb", sides=10, rings_n=5
        )
        add_lathe(
            lng,
            (lpx, th + 0.425, lpz),
            [(0.028, 0.0), (0.020, 0.028), (0.0, 0.052)],
            "lamp-brass",
            sides=8,
            smooth=True,
        )

        room.hotspot("lounge", lng.finish("lounge"))

    def songbook(self) -> None:
        """Center zone: Open glowing giant songbook on a tilted pedestal (`hit_songbook`) at
        x = -0.65, z = -2.95, right behind where the player comes in, so it's plain what the dream
        is for."""
        room = self.room
        sb = room.body()
        cx, cz = -0.65, -2.95
        yaw_deg = -12.0
        yaw = math.radians(yaw_deg)
        cy, sy = math.cos(yaw), math.sin(yaw)

        # Turned dark-timber & brass pedestal (height 0.94 m)
        add_lathe(
            sb,
            (cx, 0.0, cz),
            [
                (0.0, 0.0),
                (0.27, 0.0),
                (0.25, 0.045),
                (0.18, 0.095),
                (0.10, 0.17),
                (0.072, 0.52),
                (0.092, 0.60),
                (0.068, 0.84),
                (0.15, 0.92),
            ],
            "wood-dark",
            sides=12,
            smooth=True,
        )
        add_lathe(
            sb,
            (cx, 0.56, cz),
            [(0.075, 0.0), (0.102, 0.028), (0.102, 0.052), (0.072, 0.078)],
            "lamp-brass",
            sides=12,
            smooth=True,
        )

        # Tilted leather lectern & open giant songbook
        top_y = 0.97
        tilt = math.radians(24.0)
        ct, st = math.cos(tilt), math.sin(tilt)

        def book_pt(lx: float, ly: float, lz: float) -> Point:
            # First tilt around X (front dips toward reader), then yaw around Y
            ty = ly * ct - lz * st
            tz = ly * st + lz * ct
            return (cx + lx * cy + tz * sy, top_y + ty, cz - lx * sy + tz * cy)

        # Hardcover crimson leather boards
        add_rot_box(
            sb, (0.76, 0.032, 0.50), (cx, top_y - 0.022, cz), (24, yaw_deg, 0), "verse", bevel=0.008
        )
        # Sculpted open curved cream pages (lifted cleanly above boards with zero poke-through)
        rows, cols = 4, 7
        grid: list[list[Point]] = []
        for r in range(rows):
            v = -0.5 + r / (rows - 1)
            row_pts: list[Point] = []
            for c in range(cols):
                u = -1.0 + 2.0 * c / (cols - 1)  # -1..+1 across open spread
                arch = 0.062 * math.sin(abs(u) * math.pi * 0.92)
                row_pts.append(book_pt(u * 0.35, 0.032 + arch, v * 0.43))
            grid.append(row_pts)
        add_curved_sheet(sb, grid, 0.022, "paper", smooth=True)

        # Glowing golden stave lines across both open pages
        for side_s in (-1.0, 1.0):
            for lv in (-0.28, -0.10, 0.08, 0.26):
                pts = [
                    book_pt(
                        side_s * (0.06 + 0.25 * k / 3),
                        0.050 + 0.062 * math.sin((0.17 + 0.72 * k / 3) * math.pi * 0.92),
                        lv * 0.43,
                    )
                    for k in range(4)
                ]
                add_tube(sb, pts, 0.0055, "sign-gold", sides=4)

        # Warm glowing dream orb & golden ribbon floating softly above the open spine
        glow_p = book_pt(0.0, 0.26, -0.02)
        add_ellipsoid(sb, glow_p, (0.062, 0.062, 0.062), "bulb", sides=10, rings_n=5)
        add_ellipsoid(
            sb, glow_p, (0.12, 0.022, 0.022), "lamp-amber", sides=6, rings_n=3
        )
        add_ellipsoid(
            sb, glow_p, (0.022, 0.12, 0.022), "lamp-amber", sides=6, rings_n=3
        )

        room.hotspot("songbook", sb.finish("songbook"))

    def metronome_landmark(self) -> None:
        """Far-right surreal skyline landmark: tall oversized indie-dusk metronome framed by a
        hovering vinyl-and-brass halo arch at x = +6.98, z = -3.38."""
        body = self.body
        mx, mz = 6.98, -3.38

        # Stepped dark-stone plinth
        add_box(body, (mx - 0.42, 0.0, mz - 0.34), (mx + 0.42, 0.14, mz + 0.34), "kerb", bevel=0.02)
        # Tapered mahogany pyramid metronome housing (lofted 4-sided frustum)
        b_y, t_y = 0.14, 1.66
        r_bot, r_top = 0.34, 0.11
        ring_b = [
            (mx - r_bot, b_y, mz - r_bot * 0.8),
            (mx + r_bot, b_y, mz - r_bot * 0.8),
            (mx + r_bot, b_y, mz + r_bot * 0.8),
            (mx - r_bot, b_y, mz + r_bot * 0.8),
        ]
        ring_t = [
            (mx - r_top, t_y, mz - r_top * 0.8),
            (mx + r_top, t_y, mz - r_top * 0.8),
            (mx + r_top, t_y, mz + r_top * 0.8),
            (mx - r_top, t_y, mz + r_top * 0.8),
        ]
        add_loft(body, [ring_b, ring_t], "stage", cap_start=True, cap_end=True, smooth=False)
        # Recessed brass/cream tempo scale plate & crisp dark tick marks proud on the front face
        add_rot_box(body, (0.19, 1.18, 0.024), (mx, 0.94, mz + 0.19), (-7.5, 0, 0), "paper", bevel=0.005)
        for ty in (0.50, 0.68, 0.86, 1.04, 1.22, 1.40):
            tz_t = mz + 0.205 - (ty - 0.94) * math.tan(math.radians(7.5))
            add_rot_box(body, (0.125, 0.014, 0.012), (mx, ty, tz_t), (-7.5, 0, 0), "frame")
        # Swinging brass pendulum arm + sliding diamond tempo weight
        pivot = (mx, 0.34, mz + 0.24)
        ang = math.radians(17.0)
        tip = (mx + 1.24 * math.sin(ang), 0.34 + 1.24 * math.cos(ang), mz + 0.18)
        add_tube(body, [pivot, tip], 0.014, "lamp-brass", sides=6)
        w_pos = (mx + 0.76 * math.sin(ang), 0.34 + 0.76 * math.cos(ang), mz + 0.21)
        add_rot_box(body, (0.11, 0.13, 0.045), w_pos, (0, 0, -17), "sign-gold", bevel=0.012)
        # Crown brass finial
        add_lathe(
            body, (mx, t_y, mz), [(0.11, 0.0), (0.075, 0.04), (0.035, 0.09), (0.0, 0.14)], "lamp-brass", sides=10
        )

        # Hovering vinyl-and-brass sculptural arch framing the metronome top
        arch_pts: list[Point] = []
        arch_brass: list[Point] = []
        n_seg = 16
        for i in range(n_seg + 1):
            a = math.radians(-18.0 + 216.0 * i / n_seg)
            r_v = 0.74
            arch_pts.append((mx + r_v * math.cos(a), 1.68 + r_v * math.sin(a), mz - 0.06))
            arch_brass.append((mx + (r_v - 0.075) * math.cos(a), 1.68 + (r_v - 0.075) * math.sin(a), mz - 0.04))
        add_tube(body, arch_pts, 0.042, "vinyl", sides=8)
        add_tube(body, arch_brass, 0.018, "lamp-brass", sides=6)
        # Three warm glowing tempo pips hovering along the vinyl arch
        for deg in (40.0, 90.0, 140.0):
            a = math.radians(deg)
            add_ellipsoid(
                body,
                (mx + 0.74 * math.cos(a), 1.68 + 0.74 * math.sin(a), mz + 0.01),
                (0.052, 0.052, 0.052),
                "bulb",
                sides=8,
                rings_n=4,
            )

    # --- Hero Storytelling Props on & around the slab --------------------------------------------

    def verse(self) -> None:
        """A cast-iron Punland street bollard morphing into a song page (`hit_verse-sign`),
        standing cleanly on the center-right promenade at x = +2.35, z = -2.55."""
        bollard = self.room.body()
        cx, cz = 2.35, -2.55
        w, d, h = 0.24, 0.24, 0.92
        x0, x1 = cx - w / 2, cx + w / 2
        y0, y1 = 0.0, h
        z0, z1 = cz - d / 2, cz + d / 2

        add_box(
            bollard,
            (x0 - 0.042, y0, z0 - 0.038),
            (x1 + 0.042, y0 + 0.042, z1 + 0.038),
            "slab-edge",
            bevel=0.011,
        )
        add_box(
            bollard,
            (x0 - 0.022, y0 + 0.038, z0 - 0.020),
            (x1 + 0.022, y0 + 0.076, z1 + 0.020),
            "verse-dark",
            bevel=0.009,
        )
        add_box(
            bollard,
            (x0, y0 + 0.072, z0),
            (x1, y1 - 0.088, z1),
            "verse",
            bevel=0.022,
            segments=2,
            smooth=True,
        )
        add_box(
            bollard,
            (x0 - 0.013, y0 + 0.078, z0 - 0.013),
            (x1 + 0.013, y0 + 0.104, z1 + 0.013),
            "lamp-brass",
            bevel=0.005,
        )
        add_box(
            bollard,
            (x0 - 0.018, y1 - 0.118, z0 - 0.018),
            (x1 + 0.018, y1 - 0.084, z1 + 0.018),
            "verse-dark",
            bevel=0.008,
        )
        add_box(
            bollard,
            (x0 - 0.012, y1 - 0.088, z0 - 0.012),
            (x1 + 0.012, y1 - 0.070, z1 + 0.012),
            "lamp-brass",
            bevel=0.004,
        )

        cap_r = min(w, d) * 0.47
        cap_prof = [
            (cap_r, 0.0),
            (cap_r * 0.92, 0.028),
            (cap_r * 0.64, 0.058),
            (cap_r * 0.28, 0.078),
            (cap_r * 0.34, 0.095),
            (0.0, 0.114),
        ]
        add_lathe(bollard, (cx, y1 - 0.074, cz), cap_prof, "verse", sides=14, smooth=True)

        # Curling cream songbook page peeling playfully off the upper-right flank of the bollard
        page_rows, page_cols = 5, 6
        page_grid: list[list[Point]] = []
        for r in range(page_rows):
            v = r / (page_rows - 1)
            row_pts: list[Point] = []
            for c in range(page_cols):
                u = c / (page_cols - 1)
                px = x1 - 0.015 + u * 0.155
                py = (
                    (y0 + h * 0.36)
                    + v * (h * 0.43)
                    + 0.032 * (u**1.6) * math.sin(v * math.pi * 0.9 + 0.3)
                )
                pz = (
                    z1
                    - 0.025
                    + 0.055 * math.sin(u * math.pi * 0.85)
                    - 0.028 * (u**2) * (1.0 - v)
                )
                row_pts.append((px, py, pz))
            page_grid.append(row_pts)
        add_curved_sheet(bollard, page_grid, 0.010, "paper", smooth=True)
        for line_v in (0.28, 0.48, 0.68):
            line_pts: list[Point] = []
            for c in range(1, page_cols):
                u = c / (page_cols - 1)
                px = x1 - 0.005 + u * 0.145
                py = (
                    (y0 + h * 0.36)
                    + line_v * (h * 0.43)
                    + 0.032 * (u**1.6) * math.sin(line_v * math.pi * 0.9 + 0.3)
                )
                pz = (
                    z1
                    - 0.025
                    + 0.055 * math.sin(u * math.pi * 0.85)
                    - 0.028 * (u**2) * (1.0 - line_v)
                    + 0.008
                )
                line_pts.append((px, py, pz))
            add_tube(bollard, line_pts, 0.0038, "frame", sides=4)

        verse_sign = self.room.sign(
            "verse-sign",
            "VERSE",
            "chalk",
            0.125,
            (cx, y0 + h * 0.47, z1 + 0.006),
            turn=(0, 0, 90),
            spacing=1.22,
        )
        self.room.hotspot("verse-sign", bollard.finish("verse-bollard"), verse_sign)

    def can(self) -> None:
        """A sculpted kicked tin can from the street, floating on its side in the dream air
        over the left-center chasm."""
        body = self.body
        centre = Vector((-3.65, 1.48, -5.05))
        axis = Vector((0.91, 0.41, 0.06)).normalized()
        length = 0.38
        up_ref = Vector((0, 1, 0))
        side_u = axis.cross(Vector((0, 0, 1))).normalized()
        side_v = axis.cross(side_u).normalized()
        if side_v.dot(up_ref) < 0:
            side_v = -side_v
        sides = 16

        def can_ring(s: float, rad: float, dent: float = 0.0) -> list[Point]:
            pts: list[Point] = []
            for k in range(sides):
                ang = 2 * math.pi * k / sides
                d_local = dent * max(0.0, math.cos(ang - 0.85)) ** 3
                r_eff = max(0.02, rad - d_local)
                p = (
                    centre
                    + axis * s
                    + (math.cos(ang) * side_u + math.sin(ang) * side_v) * r_eff
                )
                pts.append(tuple(p))
            return pts

        half = length * 0.50
        r_body = 0.108
        add_loft(
            body,
            [
                can_ring(-half - 0.012, 0.088),
                can_ring(-half - 0.004, 0.098),
                can_ring(-half + 0.016, 0.104),
                can_ring(-half + 0.032, r_body),
            ],
            "can-rim",
            cap_start=True,
            cap_end=False,
            smooth=True,
            pole_start=tuple(centre - axis * (half + 0.004)),
        )
        add_loft(
            body,
            [
                can_ring(-half + 0.030, r_body),
                can_ring(-half * 0.36, r_body, dent=0.010),
                can_ring(-half * 0.28, r_body, dent=0.018),
            ],
            "can",
            cap_start=False,
            cap_end=False,
            smooth=True,
        )
        add_loft(
            body,
            [
                can_ring(-half * 0.28, r_body + 0.0025, dent=0.020),
                can_ring(-half * 0.08, r_body + 0.0025, dent=0.031),
                can_ring(half * 0.16, r_body + 0.0025, dent=0.018),
            ],
            "paper",
            cap_start=False,
            cap_end=False,
            smooth=True,
        )
        add_loft(
            body,
            [
                can_ring(-half * 0.06, r_body + 0.004, dent=0.029),
                can_ring(half * 0.06, r_body + 0.004, dent=0.024),
            ],
            "teal",
            cap_start=False,
            cap_end=False,
            smooth=True,
        )
        add_loft(
            body,
            [
                can_ring(half * 0.16, r_body, dent=0.016),
                can_ring(half * 0.45, r_body, dent=0.006),
                can_ring(half - 0.034, r_body),
            ],
            "can",
            cap_start=False,
            cap_end=False,
            smooth=True,
        )
        add_loft(
            body,
            [
                can_ring(half - 0.034, r_body),
                can_ring(half - 0.012, 0.096),
                can_ring(half + 0.004, 0.101),
                can_ring(half + 0.014, 0.098),
                can_ring(half + 0.012, 0.088),
                can_ring(half + 0.002, 0.084),
            ],
            "can-rim",
            cap_start=False,
            cap_end=True,
            smooth=True,
            pole_end=tuple(centre + axis * (half + 0.001)),
        )
        open_c = centre + axis * (half + 0.004) + side_v * 0.030
        add_ellipsoid(
            body,
            tuple(open_c),
            (0.026, 0.032, 0.028),
            "can-inside",
            sides=10,
            rings_n=4,
            rot_xyz=(0, 0, -24),
        )
        tab_base = centre + axis * (half + 0.008) - side_v * 0.010
        tab_tip = tab_base + axis * 0.055 + side_v * 0.028
        add_tube(
            body,
            [
                tuple(tab_base + side_u * 0.014),
                tuple(tab_tip + side_u * 0.018),
                tuple(tab_tip + axis * 0.012),
                tuple(tab_tip - side_u * 0.018),
                tuple(tab_base - side_u * 0.014),
            ],
            0.006,
            "can-rim",
            sides=5,
        )

        # Tiny floating notes drifting up from the open kicked tin can
        for dx, dy, rad_n, mat_n in ((0.24, 0.24, 0.044, "stave-note"), (0.42, 0.52, 0.036, "stave-gold")):
            np = (centre.x + dx, centre.y + dy, centre.z + 0.05)
            add_ellipsoid(body, np, (rad_n, rad_n * 0.72, rad_n * 0.5), mat_n, sides=8, rings_n=4, rot_xyz=(0, 0, 22))
            add_tube(
                body,
                [
                    (np[0] + rad_n * 0.8, np[1], np[2]),
                    (np[0] + rad_n * 0.8, np[1] + rad_n * 4.0, np[2]),
                    (np[0] + rad_n * 2.1, np[1] + rad_n * 2.8, np[2]),
                ],
                [rad_n * 0.19, rad_n * 0.16, rad_n * 0.11],
                mat_n,
                sides=5,
            )

    def sheet(self) -> None:
        """A gently curving torn songbook page drifting in the dusk breeze over the right-center chasm."""
        body = self.body
        centre = Vector((3.65, 1.72, -5.25))
        pw, ph = 0.44, 0.54
        rows, cols = 6, 6
        grid: list[list[Point]] = []
        tilt_z = math.radians(-14.0)
        tilt_y = math.radians(-16.0)
        rot = Matrix.Rotation(tilt_y, 3, "Y") @ Matrix.Rotation(tilt_z, 3, "Z")

        def sheet_pt(u: float, v: float, normal_off: float = 0.0) -> Point:
            lx, ly = u * pw, v * ph
            lz = (
                0.044 * math.sin(u * math.pi * 1.4 + v * 1.1)
                + 0.020 * math.cos(v * math.pi)
                + normal_off
            )
            w = rot @ Vector((lx, ly, lz))
            return (centre.x + w.x, centre.y + w.y, centre.z + w.z)

        for r in range(rows):
            v = -0.5 + r / (rows - 1)
            grid.append([sheet_pt(-0.5 + c / (cols - 1), v) for c in range(cols)])
        add_curved_sheet(body, grid, 0.012, "paper", smooth=True)

        for v in (-0.28, -0.14, 0.0, 0.14, 0.28):
            line = [sheet_pt(-0.36 + 0.72 * k / 5, v, 0.010) for k in range(6)]
            add_tube(body, line, 0.0040, "frame", sides=4)
        for nu, nv in ((-0.18, 0.07), (0.04, -0.07), (0.20, 0.14)):
            p_head = sheet_pt(nu, nv, 0.013)
            p_top = sheet_pt(nu + 0.045, nv + 0.18, 0.013)
            add_ellipsoid(
                body, p_head, (0.018, 0.013, 0.008), "frame", sides=6, rings_n=3
            )
            add_tube(
                body, [sheet_pt(nu + 0.045, nv, 0.013), p_top], 0.0038, "frame", sides=4
            )

        np = (centre.x + 0.12, centre.y + 0.36, centre.z + 0.05)
        add_ellipsoid(body, np, (0.042, 0.030, 0.022), "stave-gold", sides=8, rings_n=4, rot_xyz=(0, 0, 22))
        add_tube(
            body,
            [(np[0] + 0.034, np[1], np[2]), (np[0] + 0.034, np[1] + 0.17, np[2]), (np[0] + 0.09, np[1] + 0.12, np[2])],
            [0.008, 0.007, 0.005],
            "stave-gold",
            sides=5,
        )

    def _build_note(
        self,
        body: Body,
        x_px: float,
        y_px: float,
        z: float,
        size_px: float,
        part: str,
        *,
        flagged: bool = False,
        flag_dir: int = 1,
        hollow: bool = False,
        stem_up: bool = True,
    ) -> tuple[float, float, float]:
        """Sculpts a 3D musical note and returns the stem tip `(tx, ty, z)`."""
        lens = self.lens
        m = lens.metres(z)
        c = lens.at(x_px, y_px, z)
        rx, ry = size_px * m, size_px * 0.72 * m
        depth_r = max(0.036, size_px * 0.45 * m)

        if hollow:
            ring_pts: list[Point] = []
            ang_tilt = math.radians(22)
            ct, st = math.cos(ang_tilt), math.sin(ang_tilt)
            n_pts = 15
            for k in range(n_pts):
                a = 2 * math.pi * k / (n_pts - 1)
                lx, ly = rx * math.cos(a), ry * math.sin(a)
                ring_pts.append((c.x + lx * ct - ly * st, c.y + lx * st + ly * ct, z))
            add_tube(body, ring_pts, max(0.022, size_px * 0.24 * m), part, sides=6)
        else:
            add_ellipsoid(
                body,
                tuple(c),
                (rx, ry, depth_r),
                part,
                sides=10,
                rings_n=5,
                rot_xyz=(0, 0, 22),
            )

        stem_h = size_px * 4.35 * m
        stem_r = max(0.015, size_px * 0.16 * m)
        sx = c.x + (rx * 0.80 if stem_up else -rx * 0.80)
        sy0 = c.y
        sy1 = c.y + (stem_h if stem_up else -stem_h)
        add_tube(
            body,
            [(sx, sy0, z), (sx, sy1, z)],
            [stem_r * 1.05, stem_r * 0.88],
            part,
            sides=6,
        )

        if flagged:
            s_sign = 1.0 if stem_up else -1.0
            f_path = [
                (sx, sy1, z),
                (sx + flag_dir * rx * 0.95, sy1 - s_sign * stem_h * 0.18, z + 0.01),
                (sx + flag_dir * rx * 1.55, sy1 - s_sign * stem_h * 0.44, z + 0.015),
                (sx + flag_dir * rx * 1.25, sy1 - s_sign * stem_h * 0.68, z + 0.01),
            ]
            add_tube(
                body,
                f_path,
                [stem_r * 1.25, stem_r * 1.35, stem_r * 1.05, stem_r * 0.45],
                part,
                sides=6,
            )
        return (sx, sy1, z)

    def _build_beamed_pair(
        self,
        body: Body,
        p1: tuple[float, float],
        p2: tuple[float, float],
        z1: float,
        z2: float,
        size_px: float,
        part: str,
    ) -> None:
        tip1 = self._build_note(
            body, p1[0], p1[1], z1, size_px, part, flagged=False, stem_up=True
        )
        tip2 = self._build_note(
            body, p2[0], p2[1], z2, size_px, part, flagged=False, stem_up=True
        )
        m = self.lens.metres((z1 + z2) / 2)
        beam_r = max(0.036, size_px * 0.34 * m)
        add_tube(body, [tip1, tip2], beam_r, part, sides=6)

    def _build_treble_clef(
        self, body: Body, x_px: float, y_mid_px: float, z: float
    ) -> None:
        """Sculpts a smoothly interpolated calligraphic 3D Treble Clef (G-clef) on the left of the
        sky staves."""
        lens = self.lens
        m = lens.metres(z)
        ctrl = [
            (-14, 44, 0.95),
            (-16, 48, 0.98),
            (-11, 51, 0.85),
            (-2, 46, 0.78),
            (4, 34, 0.82),
            (2, 12, 0.84),
            (-3, -12, 0.86),
            (-5, -36, 0.90),
            (-1, -55, 0.96),
            (7, -56, 1.05),
            (12, -43, 1.08),
            (7, -25, 1.04),
            (-6, -10, 1.08),
            (-18, 6, 1.15),
            (-18, 21, 1.16),
            (-5, 29, 1.10),
            (11, 26, 1.04),
            (19, 14, 1.00),
            (16, 1, 0.96),
            (5, -4, 0.92),
            (-6, 1, 0.88),
            (-9, 11, 0.82),
            (-3, 17, 0.72),
            (3, 14, 0.62),
        ]
        smooth_pts = catmull_rom(ctrl, subdiv=3)
        pts_3d = [
            tuple(lens.at(x_px + u, y_mid_px + v, z + 0.05 * math.sin(i * 0.14)))
            for i, (u, v, _) in enumerate(smooth_pts)
        ]
        radii = [2.45 * m * rw for _, _, rw in smooth_pts]
        add_tube(body, pts_3d, radii, "stave-note", sides=6)
        foot = lens.at(x_px - 14.0, y_mid_px + 44.0, z)
        add_ellipsoid(
            body,
            tuple(foot),
            (4.6 * m, 4.6 * m, 4.2 * m),
            "stave-gold",
            sides=8,
            rings_n=4,
        )

    def _build_sharp(
        self, body: Body, x_px: float, y_px: float, z: float, scale: float = 1.0
    ) -> None:
        lens = self.lens
        m = lens.metres(z) * scale
        r = 1.55 * m
        for dx in (-4.0, 4.0):
            a = lens.at(x_px + dx - 0.8, y_px + 13 * scale, z)
            b = lens.at(x_px + dx + 0.8, y_px - 13 * scale, z)
            add_tube(body, [tuple(a), tuple(b)], r, "stave-note", sides=5)
        for dy in (-4.2, 4.2):
            a = lens.at(x_px - 8.5 * scale, y_px + dy + 2.2 * scale, z)
            b = lens.at(x_px + 8.5 * scale, y_px + dy - 2.2 * scale, z)
            add_tube(body, [tuple(a), tuple(b)], r * 1.25, "stave-note", sides=5)

    def motes(self) -> None:
        """Glowing golden motes & tiny 4-pointed star-sparks drifting across the full 15 m dreamscape."""
        for i, (mx, my, mz, rad, part) in enumerate(MOTES_WORLD):
            c = (mx, my, mz)
            add_ellipsoid(self.body, c, (rad, rad, rad), part, sides=8, rings_n=4)
            if i % 3 == 0:
                add_ellipsoid(
                    self.body,
                    c,
                    (rad * 2.2, rad * 0.36, rad * 0.36),
                    part,
                    sides=6,
                    rings_n=3,
                )
                add_ellipsoid(
                    self.body,
                    c,
                    (rad * 0.36, rad * 2.2, rad * 0.36),
                    part,
                    sides=6,
                    rings_n=3,
                )

    # --- Upside-down Punland Victorian rooftops --------------------------------------------------

    def _upside_down_house(
        self,
        body: Body,
        x: float,
        w: float,
        eaves: float,
        point: float,
        behind: float,
        *,
        detailed: bool,
        windows: Sequence[tuple[float, float, bool]],
        chimneys: Sequence[tuple[float, float, int]] = (),
        spire: bool = False,
        festoon: bool = False,
        bracket_sign: int = 0,
        gable_oculus: bool = False,
    ) -> None:
        """Sculpts a Punland Victorian townhouse hanging upside-down from the top of the dusk sky."""
        lens = self.lens
        z = self.back - behind
        m = lens.metres(z)
        depth = 4.2 if detailed else 3.2
        wall_mat = self.room.depth(z)
        trim_mat = "roof-trim" if detailed else "roof-far-trim"
        roof_mat = "roof-slate" if detailed else wall_mat

        # 1. Main wall facade hanging down from above frame (`y_px = -160 .. eaves`)
        tl = lens.at(x, -160, z)
        br = lens.at(x + w, eaves, z)
        add_box(
            body,
            (tl.x, br.y, z - depth),
            (br.x, tl.y, z),
            wall_mat,
            bevel=0.06 if detailed else 0.0,
        )

        # 2. Stepped Victorian eaves cornice moulding
        corn_h = 6.0 if detailed else 4.0
        c0 = lens.at(x - 4, eaves - corn_h, z + 0.28)
        c1 = lens.at(x + w + 4, eaves + 1.5, z + 0.28)
        add_box(
            body,
            (c0.x, c1.y, z - depth - 0.15),
            (c1.x, c0.y, z + 0.28),
            trim_mat,
            bevel=0.04,
        )

        # 3. Upside-down pitched gable roof or stepped Victorian parapet
        if point > eaves + 2:
            roof_poly = [
                lens.at(x - 6, eaves - 1, z + 0.34)[:2],
                lens.at(x + w + 6, eaves - 1, z + 0.34)[:2],
                lens.at(x + w / 2, point + 3, z + 0.34)[:2],
            ]
            add_extruded_xy(body, roof_poly, z + 0.34, depth + 0.45, roof_mat)
            if detailed:
                infill = [
                    lens.at(x + 3, eaves, z + 0.42)[:2],
                    lens.at(x + w - 3, eaves, z + 0.42)[:2],
                    lens.at(x + w / 2, point - 5, z + 0.42)[:2],
                ]
                add_extruded_xy(body, infill, z + 0.42, 0.16, wall_mat)
                if gable_oculus:
                    # Warm glowing circular attic oculus window tucked in the inverted gable
                    oc = lens.at(x + w / 2, eaves + (point - eaves) * 0.42, z + 0.48)
                    add_ellipsoid(
                        body,
                        tuple(oc),
                        (4.6 * m, 4.6 * m, 0.14),
                        trim_mat,
                        sides=10,
                        rings_n=4,
                    )
                    add_ellipsoid(
                        body,
                        (oc.x, oc.y, oc.z + 0.08),
                        (3.1 * m, 3.1 * m, 0.10),
                        "window-glow",
                        sides=10,
                        rings_n=4,
                    )
            if spire:
                tip0 = lens.at(x + w / 2, point + 1, z + 0.1)
                tip1 = lens.at(x + w / 2, point + 18, z + 0.1)
                add_tube(
                    body, [tuple(tip0), tuple(tip1)], [0.065, 0.025], trim_mat, sides=6
                )
                orb = lens.at(x + w / 2, point + 10, z + 0.1)
                add_ellipsoid(
                    body, tuple(orb), (0.14, 0.14, 0.14), trim_mat, sides=8, rings_n=4
                )
        else:
            par_h = 10.0 if detailed else 6.0
            p0 = lens.at(x - 2, eaves, z + 0.18)
            p1 = lens.at(x + w + 2, eaves + par_h, z + 0.18)
            add_box(
                body,
                (p0.x, p1.y, z - depth),
                (p1.x, p0.y, z + 0.18),
                roof_mat,
                bevel=0.05,
            )
            if detailed:
                ped0 = lens.at(x + w * 0.22, eaves + par_h - 1, z + 0.24)
                ped1 = lens.at(x + w * 0.78, eaves + par_h + 7, z + 0.24)
                add_box(
                    body,
                    (ped0.x, ped1.y, z - 0.5),
                    (ped1.x, ped0.y, z + 0.24),
                    trim_mat,
                    bevel=0.03,
                )

        # Delicate self-contained upside-down festoon bulbs swagged along the townhouse fascia
        if festoon and detailed:
            fz = z + 0.40
            f_pts = []
            for k in range(9):
                t = k / 8
                fx = x + 3 + (w - 6) * t
                fy = eaves - 8 - 7 * 4 * t * (1 - t)
                f_pts.append(tuple(lens.at(fx, fy, fz)))
            add_tube(body, f_pts, 0.045, "wire", sides=5)
            for p in f_pts[1:-1:2]:
                add_ellipsoid(
                    body,
                    (p[0], p[1] + 0.10, p[2]),
                    (0.105, 0.12, 0.105),
                    "bulb",
                    sides=8,
                    rings_n=4,
                )

        # Delicate upside-down wrought-iron Victorian pub corner sign bracket
        if bracket_sign and detailed:
            bx = x + w if bracket_sign > 0 else x
            by = eaves - 22
            bz = z + 0.10
            root = lens.at(bx, by, bz)
            tip = lens.at(bx + bracket_sign * 20, by, bz)
            stay = lens.at(bx, by - 12, bz)
            mid = lens.at(bx + bracket_sign * 12, by, bz)
            add_tube(body, [tuple(root), tuple(tip)], 0.052, "wire", sides=5)
            add_tube(body, [tuple(stay), tuple(mid)], 0.036, "wire", sides=5)
            s0 = lens.at(bx + bracket_sign * 6, by - 17, bz + 0.06)
            s1 = lens.at(bx + bracket_sign * 18, by - 2, bz - 0.06)
            add_box(
                body,
                (min(s0.x, s1.x), min(s0.y, s1.y), bz - 0.08),
                (max(s0.x, s1.x), max(s0.y, s1.y), bz + 0.08),
                "roof-slate",
                bevel=0.02,
            )
            g0 = lens.at(bx + bracket_sign * 8, by - 14, bz + 0.10)
            g1 = lens.at(bx + bracket_sign * 16, by - 5, bz + 0.10)
            add_box(
                body,
                (min(g0.x, g1.x), min(g0.y, g1.y), bz + 0.07),
                (max(g0.x, g1.x), max(g0.y, g1.y), bz + 0.11),
                "sign-gold",
            )

        # 4. Upside-down Victorian chimney stacks & terracotta/slate chimney pots pointing DOWN
        for cx_frac, ch_len, n_pots in chimneys:
            cx_px = x + w * cx_frac
            cw_px = 10.0 if detailed else 8.0
            if point > eaves + 2:
                dist_mid = abs(cx_frac - 0.5) * 2.0
                base_y = eaves + (point - eaves) * (1.0 - dist_mid)
            else:
                base_y = eaves + (9.0 if detailed else 5.0)
            ch0 = lens.at(cx_px - cw_px / 2, base_y - 6, z - 0.4)
            ch1 = lens.at(cx_px + cw_px / 2, base_y + ch_len, z - 0.4)
            add_box(
                body,
                (ch0.x, ch1.y, z - 1.5),
                (ch1.x, ch0.y, z - 0.4),
                trim_mat,
                bevel=0.03,
            )
            cap0 = lens.at(cx_px - cw_px * 0.62, base_y + ch_len - 2.5, z - 0.35)
            cap1 = lens.at(cx_px + cw_px * 0.62, base_y + ch_len + 1.0, z - 0.35)
            add_box(
                body, (cap0.x, cap1.y, z - 1.55), (cap1.x, cap0.y, z - 0.35), roof_mat
            )
            for pi in range(n_pots):
                off = (pi - (n_pots - 1) / 2) * (cw_px * 0.46)
                p_base = lens.at(cx_px + off, base_y + ch_len + 0.5, z - 0.95)
                p_tip = lens.at(
                    cx_px + off, base_y + ch_len + (6.8 if detailed else 5.5), z - 0.95
                )
                pot_r = 2.0 * m
                add_tube(
                    body,
                    [tuple(p_base), tuple(p_tip)],
                    [pot_r, pot_r * 0.72],
                    "chimney-pot" if detailed else trim_mat,
                    sides=6,
                )

        # 5. Recessed Victorian sash windows with sills, frames & cozy warm dusk glow
        for wx, wy, lit in windows:
            ww, wh = (9.5, 13.5) if detailed else (8.0, 10.5)
            if detailed:
                f0 = lens.at(wx - 1.6, wy - 1.6, z + 0.14)
                f1 = lens.at(wx + ww + 1.6, wy + wh + 1.6, z + 0.14)
                add_box(body, (f0.x, f1.y, z - 0.05), (f1.x, f0.y, z + 0.14), trim_mat)
                s0 = lens.at(wx - 2.8, wy - 3.2, z + 0.24)
                s1 = lens.at(wx + ww + 2.8, wy - 0.8, z + 0.24)
                add_box(body, (s0.x, s1.y, z), (s1.x, s0.y, z + 0.24), trim_mat)
            p0 = lens.at(wx, wy, z + 0.20)
            p1 = lens.at(wx + ww, wy + wh, z + 0.20)
            add_box(
                body,
                (p0.x, p1.y, z + 0.05),
                (p1.x, p0.y, z + 0.20),
                "window-glow" if lit else "dark-window",
            )
            if detailed and lit:
                b0 = lens.at(wx, wy + wh * 0.47, z + 0.24)
                b1 = lens.at(wx + ww, wy + wh * 0.55, z + 0.24)
                add_box(body, (b0.x, b1.y, z + 0.18), (b1.x, b0.y, z + 0.24), trim_mat)

    def _upside_down_radio_tower(
        self, body: Body, x_px: float, bottom_px: float, behind: float
    ) -> None:
        """Subtle distant upside-down silhouette of Punland's iconic radio tower (from opening.py!)."""
        lens = self.lens
        z = self.back - behind
        m = lens.metres(z)
        mat = self.room.depth(z)
        top_pt = lens.at(x_px, -60, z)
        tip_pt = lens.at(x_px, bottom_px, z)
        add_tube(body, [tuple(top_pt), tuple(tip_pt)], [2.8 * m, 1.0 * m], mat, sides=6)
        for row_px, rad_px in ((14, 9.5), (28, 7.0), (42, 8.5), (54, 5.2)):
            if row_px < bottom_px - 4:
                c = lens.at(x_px, row_px, z)
                add_lathe(
                    body,
                    tuple(c),
                    [
                        (rad_px * 0.7 * m, 1.5 * m),
                        (rad_px * m, 0.0),
                        (rad_px * 0.7 * m, -1.5 * m),
                    ],
                    mat,
                    sides=10,
                    smooth=False,
                )

    def _dusk_clouds(self, body: Body) -> None:
        """Delicate, low-contrast flat-bottomed travel-poster dusk cloud ribbons spanning the
        full panoramic sky backdrop (`z = -120`) with zero empty edges when panning left/right."""
        lens = self.lens
        # Keep clouds flush against sky_z (-120.0) so they never cast harsh dark shadow streaks
        # onto the horizon gradient beneath them!
        cloud_specs = (
            (134, -460, 500, -119.86, 12, [(-280, 14), (-90, 11), (90, 12), (260, 18), (410, 10)], "cloud-high"),
            (126, 780, 1780, -119.87, 11, [(910, 13), (1100, 18), (1340, 14), (1560, 16)], "cloud-high"),
            (318, -480, 530, -119.89, 12, [(-300, 15), (-110, 12), (80, 11), (260, 17), (430, 10)], "cloud-mid"),
            (334, 970, 1800, -119.90, 11, [(1080, 13), (1260, 16), (1490, 14), (1660, 12)], "cloud-mid"),
            (464, -520, 620, -119.92, 12, [(-320, 13), (-90, 12), (120, 10), (330, 15), (510, 9)], "cloud-low"),
            (474, 860, 1820, -119.93, 12, [(990, 11), (1180, 16), (1420, 13), (1650, 15)], "cloud-low"),
            (544, -560, 1860, -119.95, 13, [(-240, 11), (220, 10), (640, 11), (1040, 10), (1520, 12)], "cloud-warm"),
        )
        for y_base, x0, x1, cz, base_h, puffs, part in cloud_specs:
            steps = 32
            top_pts: list[tuple[float, float]] = []
            bot_pts: list[tuple[float, float]] = []
            for i in range(steps + 1):
                t = i / steps
                px = x0 + (x1 - x0) * t
                env = math.sin(t * math.pi) ** 0.55
                bump = 0.0
                for pcx, ph in puffs:
                    d = (px - pcx) / 115.0
                    bump += ph * math.exp(-d * d)
                top_y = y_base - (base_h * env + bump)
                bot_y = y_base + base_h * 0.14 * env
                top_pts.append(lens.at(px, top_y, cz)[:2])
                bot_pts.append(lens.at(px, bot_y, cz)[:2])
            poly = [(p[0], p[1], cz) for p in top_pts] + [
                (p[0], p[1], cz) for p in reversed(bot_pts)
            ]
            body.plate(poly, part, (0, 0, 1))

    # --- The sky, staves, and upside-down rooftops -----------------------------------------------

    def _stave_y(self, x_px: float, line: int) -> float:
        """Approximate pixel Y along the wide drifting panoramic stave wave at `x_px`."""
        dy = STAVE_GAP * line
        if x_px < -20:
            t = max(0.0, min(1.0, (x_px + 420) / 400.0))
            ys = (206 + dy, 174 + dy, 224 + dy, 196 + dy)
        elif x_px <= 760:
            t = max(0.0, min(1.0, (x_px + 20) / 780.0))
            ys = (196 + dy, 160 + dy, 236 + dy, 200 + dy)
        elif x_px <= 1300:
            t = max(0.0, min(1.0, (x_px - 760) / 540.0))
            ys = (200 + dy, 164 + dy, 170 + dy, 210 + dy)
        else:
            t = max(0.0, min(1.0, (x_px - 1300) / 420.0))
            ys = (210 + dy, 232 + dy, 178 + dy, 198 + dy)
        return (
            (1 - t) ** 3 * ys[0]
            + 3 * (1 - t) ** 2 * t * ys[1]
            + 3 * (1 - t) * t**2 * ys[2]
            + t**3 * ys[3]
        )

    def sky(self) -> None:
        """Panoramic upside-down Punland rooftops, wide drifting curved music staves with treble
        clef and rich melody, travel-poster dusk clouds, and a wide 24-band STYLE.md dusk sky
        backdrop at z = -120 so panning from minX to maxX never reveals an empty sky edge."""
        room, lens = self.room, self.lens
        far = room.body()

        # 1. Panoramic upside-down Punland Victorian rooftops (far-left -> center flanks -> far-right)
        # Far-left panorama extensions (visible when panning left into the Dream Café Terrace)
        self._upside_down_house(
            far,
            -270,
            78,
            88,
            114,
            40,
            detailed=True,
            windows=((-256, 26, False), (-228, 26, True), (-256, 56, True)),
            chimneys=((0.24, 16, 2),),
            festoon=True,
        )
        self._upside_down_house(
            far,
            -145,
            66,
            64,
            88,
            80,
            detailed=False,
            windows=((-128, 30, True), (-106, 30, False)),
            chimneys=((0.70, 14, 2),),
        )
        self._upside_down_house(
            far,
            -46,
            72,
            96,
            96,
            40,
            detailed=True,
            windows=((-34, 28, True), (-8, 28, False), (-34, 60, False)),
            chimneys=((0.74, 16, 2),),
            bracket_sign=-1,
        )

        # Original center-left Punland rooftops
        self._upside_down_house(
            far,
            80,
            80,
            70,
            94,
            40,
            detailed=True,
            windows=((96, 32, False), (124, 32, True), (96, 52, False)),
            chimneys=((0.22, 16, 2),),
        )
        self._upside_down_house(
            far,
            200,
            38,
            48,
            48,
            80,
            detailed=False,
            windows=(),
            chimneys=((0.68, 12, 2),),
        )
        self._upside_down_house(
            far,
            300,
            64,
            102,
            126,
            40,
            detailed=True,
            windows=(
                (310, 24, False),
                (336, 24, False),
                (310, 58, False),
                (336, 58, True),
            ),
            chimneys=((0.78, 18, 2),),
            spire=True,
            gable_oculus=True,
        )
        self._upside_down_radio_tower(far, 424, 68, 92)

        # Original center-right Punland rooftops
        self._upside_down_house(
            far,
            880,
            80,
            60,
            86,
            80,
            detailed=False,
            windows=((898, 28, False), (920, 28, True)),
            chimneys=((0.24, 15, 2),),
        )
        self._upside_down_house(
            far,
            1006,
            62,
            108,
            108,
            40,
            detailed=True,
            windows=(
                (1016, 24, False),
                (1040, 24, True),
                (1016, 58, False),
                (1040, 58, True),
            ),
            chimneys=((0.24, 18, 2), (0.76, 14, 1)),
            festoon=True,
            bracket_sign=1,
        )
        self._upside_down_house(
            far,
            1120,
            62,
            74,
            98,
            80,
            detailed=False,
            windows=((1130, 38, False), (1150, 38, True)),
            chimneys=((0.72, 16, 2),),
        )

        # Far-right panorama extensions (visible when panning right into the Listening Lounge)
        self._upside_down_house(
            far,
            1238,
            74,
            96,
            122,
            40,
            detailed=True,
            windows=((1250, 26, True), (1276, 26, False), (1250, 58, False), (1276, 58, True)),
            chimneys=((0.26, 18, 2),),
            spire=True,
            gable_oculus=True,
        )
        self._upside_down_house(
            far,
            1362,
            68,
            66,
            92,
            80,
            detailed=False,
            windows=((1378, 32, False), (1402, 32, True)),
            chimneys=((0.68, 15, 2),),
        )
        self._upside_down_house(
            far,
            1476,
            82,
            86,
            86,
            40,
            detailed=True,
            windows=((1492, 26, False), (1522, 26, True), (1492, 54, True)),
            chimneys=((0.25, 16, 2),),
            festoon=True,
        )

        # 2. Smooth 3D undulating 5-line music staves spanning the full expanded dusk panorama
        z = self.back - STAVE_BEHIND

        def stave_z(x_px: float, line_f: float = 2.0) -> float:
            return z + 0.65 * math.sin(x_px / 220.0 + line_f * 0.08)

        for line in range(STAVES):
            dy = STAVE_GAP * line
            pts_2d = curve(
                (-420, 206 + dy), (-290, 174 + dy), (-150, 224 + dy), (-20, 196 + dy), 16
            )
            pts_2d += curve(
                (-20, 196 + dy), (240, 160 + dy), (480, 236 + dy), (760, 200 + dy), 24
            )[1:]
            pts_2d += curve(
                (760, 200 + dy),
                (1040, 164 + dy),
                (1140, 170 + dy),
                (1300, 210 + dy),
                16,
            )[1:]
            pts_2d += curve(
                (1300, 210 + dy),
                (1440, 232 + dy),
                (1580, 178 + dy),
                (1720, 198 + dy),
                14,
            )[1:]
            pts_3d = [tuple(lens.at(px, py, stave_z(px, line))) for px, py in pts_2d]
            add_tube(far, pts_3d, 0.028, "stave", sides=5)

        for bx in (-180, 310, 660, 995, 1340):
            bz = stave_z(bx, 2.0)
            p_top = lens.at(bx, self._stave_y(bx, 0), bz)
            p_bot = lens.at(bx, self._stave_y(bx, 4), bz)
            add_tube(far, [tuple(p_top), tuple(p_bot)], 0.024, "stave", sides=5)

        # Far-left melody notes (over Café Terrace)
        self._build_beamed_pair(
            far,
            (-310, self._stave_y(-310, 2) + 2),
            (-270, self._stave_y(-270, 1) + 4),
            stave_z(-310) + 0.12,
            stave_z(-270) + 0.12,
            8.0,
            "stave-gold",
        )
        self._build_note(
            far,
            -110,
            self._stave_y(-110, 3) - 2,
            stave_z(-110) + 0.12,
            8.0,
            "stave-note",
            flagged=True,
        )

        # Center treble clef & iconic melody
        clef_x = 84.0
        self._build_treble_clef(
            far, clef_x, self._stave_y(clef_x, 2), stave_z(clef_x) + 0.14
        )

        self._build_note(
            far,
            210,
            self._stave_y(210, 2) + 2,
            stave_z(210) + 0.12,
            8.2,
            "stave-note",
            flagged=True,
        )
        self._build_sharp(
            far, 382, self._stave_y(382, 3) - 2, stave_z(382) + 0.14, scale=0.95
        )
        self._build_beamed_pair(
            far,
            (408, self._stave_y(408, 3) - 2),
            (448, self._stave_y(448, 2) - 4),
            stave_z(408) + 0.12,
            stave_z(448) + 0.12,
            8.0,
            "stave-gold",
        )
        self._build_note(
            far,
            592,
            self._stave_y(592, 2) - 5,
            stave_z(592) + 0.12,
            8.4,
            "stave-note",
            hollow=True,
        )
        self._build_note(
            far,
            872,
            self._stave_y(872, 1) + 4,
            stave_z(872) + 0.12,
            7.8,
            "stave-gold",
            flagged=True,
        )
        self._build_beamed_pair(
            far,
            (1054, self._stave_y(1054, 2) + 2),
            (1094, self._stave_y(1094, 1) + 4),
            stave_z(1054) + 0.12,
            stave_z(1094) + 0.12,
            8.0,
            "stave-note",
        )
        self._build_note(
            far,
            1188,
            self._stave_y(1188, 2) + 6,
            stave_z(1188) + 0.12,
            8.2,
            "stave-gold",
            hollow=True,
        )

        # Far-right melody notes (over Listening Lounge)
        self._build_beamed_pair(
            far,
            (1420, self._stave_y(1420, 3) - 2),
            (1460, self._stave_y(1460, 2) - 2),
            stave_z(1420) + 0.12,
            stave_z(1460) + 0.12,
            8.0,
            "stave-gold",
        )
        self._build_note(
            far,
            1595,
            self._stave_y(1595, 2) + 2,
            stave_z(1595) + 0.12,
            8.2,
            "stave-note",
            flagged=True,
        )

        far.finish("far")

        # 3. Wide flat +Z 24-band STYLE.md dusk sky backdrop at z = -120 + panoramic clouds
        sky = room.body()
        self._dusk_clouds(sky)

        sky_z = -120.0
        sky_l, sky_r = -360.0, 360.0

        def sky_strip(y_top_px: float, y_bot_px: float, part: str) -> None:
            yt = lens.at(640, y_top_px, sky_z).y
            yb = lens.at(640, y_bot_px, sky_z).y
            sky.plate(
                [
                    (sky_l, yb, sky_z),
                    (sky_r, yb, sky_z),
                    (sky_r, yt, sky_z),
                    (sky_l, yt, sky_z),
                ],
                part,
                (0, 0, 1),
            )

        sky_strip(-700, 0, "dusk")
        for band in range(SKY_BANDS):
            sky_strip(
                640.0 * band / SKY_BANDS, 640.0 * (band + 1) / SKY_BANDS, f"sky-{band}"
            )
        sky_strip(640, 2800, "horizon")

        # 4. Reverse panoramic dusk sky & distant floating dream silhouettes behind cam_main
        # (at z = +110, facing -Z, completely invisible from cam_main so reverse.png shows the
        # surreal dusk dream sky instead of a black void!)
        rev_z = 110.0
        rev_l, rev_r = -260.0, 260.0
        # Map the same vertical gradient heights onto the reverse horizon plane
        for band in range(SKY_BANDS):
            t0 = band / SKY_BANDS
            t1 = (band + 1) / SKY_BANDS
            yt = 56.0 - 80.0 * t0
            yb = 56.0 - 80.0 * t1
            sky.plate(
                [(rev_l, yb, rev_z), (rev_l, yt, rev_z), (rev_r, yt, rev_z), (rev_r, yb, rev_z)],
                f"sky-{band}",
                (0, 0, -1),
            )
        sky.plate([(rev_l, 56.0, rev_z), (rev_l, 140.0, rev_z), (rev_r, 140.0, rev_z), (rev_r, 56.0, rev_z)], "dusk", (0, 0, -1))
        sky.plate([(rev_l, -120.0, rev_z), (rev_l, -24.0, rev_z), (rev_r, -24.0, rev_z), (rev_r, -120.0, rev_z)], "horizon", (0, 0, -1))
        # Distant floating depth-ramp upside-down rooftops & glowing stars behind cam_main
        for rx, rw, rh, ry, rz, depth_mat in (
            (-16.0, 4.2, 7.5, 16.0, 46.0, "depth-2"),
            (-6.5, 3.4, 5.8, 17.5, 52.0, "depth-3"),
            (5.5, 4.6, 8.2, 15.8, 48.0, "depth-2"),
            (15.0, 3.8, 6.4, 17.0, 54.0, "depth-3"),
        ):
            add_box(sky, (rx - rw * 0.5, ry - rh, rz - 1.2), (rx + rw * 0.5, ry + 32.0, rz + 1.2), depth_mat, bevel=0.05)
            # Inverted pitched roof cap hanging underneath
            add_rot_box(sky, (rw * 0.72, rw * 0.72, 2.2), (rx, ry - rh, rz), (0, 0, 45), depth_mat)
            # Glowing tiny lit windows facing -Z
            for wy in (ry - rh + 2.2, ry - rh + 4.4):
                add_box(sky, (rx - 0.45, wy, rz - 1.28), (rx + 0.45, wy + 0.9, rz - 1.18), "window-glow")
        # Gentle floating musical staff & golden stars across the reverse dusk sky
        rev_stave_z = 38.0
        for s_line in range(5):
            sy_base = 3.2 + s_line * 0.48
            s_pts = [
                (sx, sy_base + 0.9 * math.sin(sx * 0.14), rev_stave_z)
                for sx in (-26.0 + 2.0 * i for i in range(27))
            ]
            add_tube(sky, s_pts, 0.045, "stave", sides=4)
        for mx, my, mz in ((-12.0, 6.2, 34.0), (-4.0, 8.5, 36.0), (2.5, 4.8, 32.0), (9.5, 7.4, 35.0), (16.0, 5.2, 36.0)):
            add_ellipsoid(sky, (mx, my, mz), (0.34, 0.34, 0.34), "bulb", sides=6, rings_n=3)

        sky.finish("sky")


def _render_pan_previews(room: Room, folder: str) -> None:
    """Renders left-panned (`left.png`) and right-panned (`right.png`) views matching the
    following camera's bounds (`minX = -4.6`, `maxX = +4.8`) for visual QA of all three zones."""
    import bpy
    from lib.preview import render
    from lib.scene import SCENE_HEIGHT, SCENE_WIDTH

    cam = bpy.data.objects["cam_main"]
    home_x = cam.location.x
    for name, pan_x in (("left.png", -4.6), ("right.png", 4.8)):
        cam.location.x = pan_x
        render(os.path.join(folder, name), cam, SCENE_WIDTH, SCENE_HEIGHT)
    cam.location.x = home_x


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("dream", COLOURS)
    dream = Dream(room)
    dream.ground()
    dream.stage()
    dream.cafe_terrace()
    dream.turntable()
    dream.dream_piano()
    dream.lounge()
    dream.songbook()
    dream.metronome_landmark()
    dream.verse()
    dream.can()
    dream.sheet()
    dream.motes()
    dream.body.finish("dream")
    dream.sky()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        out_dir = os.path.abspath(args.previews)
        room.previews(out_dir)
        _render_pan_previews(room, out_dir)


main()
