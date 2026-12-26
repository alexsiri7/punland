"""The kitchen of The Three Crows, through the swing door at the end of the bar: where the cat
and the dog will work. Quarry-tiled floor, cream wall tiles under plaster, the swing door back to
the bar on the left (`hit_door`), a shelf of pots and flour sacks, a black iron range with a
stockpot simmering under a copper hood (`hit_stove`), a butcher-block prep counter with a rack of
pans over it, a deep farmhouse sink under a little window on the dusk (`hit_sink`), a dish rack
of plates drying beside it (`hit_dish-rack`) where the counter ends, and bare wall past it for
Gordon's pantry, a placed object. story/CANON.md (Places): the pub's kitchen.

    blender -b --factory-startup --python art/blender/kitchen.py -- \\
        --out frontend/public/models/scenes/kitchen.glb \\
        [--previews docs/screenshots/blender/kitchen]

Built from scratch every run, in glTF axes, metres, the content's floor points in metres
(lib/scene.py), with the pub's palette (pub.py) and STYLE.md's.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Euler, Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

# STYLE.md's indie dusk palette, with the pub's wood, brass and door tones (pub.py).
COLOURS = {
    # Quarry-tiled floor
    "quarry": "#6E4038",
    "quarry-alt": "#5A332D",
    "grout": "#33251D",
    # Walls
    "plaster": "#625650",
    "tile": "#D9CDB4",
    "tile-alt": "#CFC3AA",
    "tile-grout": "#A99C86",
    "tile-cap": "#2F4A36",
    "skirting": "#24222A",
    "ceiling": "#2F2D35",
    "beam": "#2A1C1A",
    # Doors and wood (the pub's)
    "door-frame": "#2A1C1A",
    "kitchen-door": "#D9CDB4",
    "kitchen-door-panel": "#BFB29A",
    "door": "#1A2822",
    "door-panel": "#23382F",
    "wood-dark": "#33251D",
    "wood-mid": "#6E4628",
    "wood-warm": "#8A5A34",
    "butcher-block": "#A8743F",
    "butcher-seam": "#8A5A34",
    "shelf": "#4A3A30",
    # Metals
    "iron": "#26272E",
    "iron-mid": "#3E414D",
    "iron-light": "#505463",
    "steel": "#8E8B98",
    "steel-light": "#B6B2BE",
    "copper": "#B8744E",
    "copper-dark": "#8C5438",
    "brass": "#C9A86A",
    "brass-warm": "#C99A54",
    "brass-dark": "#8F703E",
    # Fire, light and the window
    "flame": "#E8B566",
    "flame-hot": "#FFE3A0",
    "window-glow": "#E8B566",
    "lamp-inner": "#E8D8B8",
    "bulb": "#FFE3A0",
    "night": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "rooftop": "#232533",
    "chalkboard": "#1E2424",
    # Porcelain, plates and food
    "porcelain": "#E4DDD0",
    "porcelain-shade": "#CFC6B6",
    "water": "#4E787A",
    "plate-rim": "#5FA39A",
    "sack": "#B8A07E",
    "sack-mark": "#8C5438",
    "carrot": "#C98A6C",
    "leaf": "#4E7A4A",
    "onion": "#E3C58A",
    "steam": "#A9A6B2",
    "cream": "#F4EFE6",
    "towel-red": "#C8483B",
    "sign-gold": "#E3C58A",
    "fascia": "#1A2822",
    "photo": "#8E879C",
    "frame": "#2A1C1A",
    "poster": "#C8483B",
    "poster-mark": "#F4EFE6",
    "rail": "#6E4628",
    "wainscot": "#2F4A36",
}

#: The back wall's face (metres, glTF z): the counters stand against it, their fronts just
#: behind the walkable area's back edge (z = -2.1).
WALL_Z = -2.85
#: The ceiling's height.
CEILING = 3.3
#: The counters' working height.
TOP = 0.92
#: The sink counter's right end: past it, free wall for Gordon's pantry (object/pantry, placed by
#: the room's content at PANTRY_X, clear of his rounds between the stove and the hatch).
COUNTER_END = 3.24
PANTRY_X = 3.90
#: The staff's two tall stools, in front of the prep counter (x -0.05..1.45) with their backs to
#: it, between the stove's and the sink's walk-to points (x -1 and 2.2): their middles' x, their
#: z, and the seat's height.
STOOLS, STOOL_Z, STOOL_SEAT = (0.3, 1.1), -1.98, 0.62


# ---------------------------------------------------------------------------
# Sculpting primitives writing directly into lib.build.Body's bmesh (as bathroom.py's)
# ---------------------------------------------------------------------------


def _ensure_slot(body: Body, part: str) -> int:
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
    slot = _ensure_slot(body, part)
    for f in faces:
        f.material_index = slot
        f.smooth = smooth
    if recalc and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def _transform_verts(
    verts: Sequence[bmesh.types.BMVert],
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> None:
    if rot_xyz == (0.0, 0.0, 0.0):
        return
    rx, ry, rz = (math.radians(a) for a in rot_xyz)
    rot_gltf = Euler((rx, ry, rz), "XYZ").to_matrix()
    piv = Vector(pivot) if pivot is not None else Vector((0.0, 0.0, 0.0))
    for v in verts:
        g = Vector((v.co.x, v.co.z, -v.co.y))
        g = piv + rot_gltf @ (g - piv)
        v.co = blender(tuple(g))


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
    flat_caps: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed mesh through `rings` (each ring having equal length n >= 3)."""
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
        if pole_start is None and flat_caps and n <= 20:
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
        if pole_end is None and flat_caps and n <= 20:
            try:
                cap_faces.append(bm.faces.new(v_rings[-1]))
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
    _paint(body, all_faces, part, smooth=smooth, recalc=True)
    if flat_caps:
        for f in cap_faces:
            f.smooth = False
    return all_faces


def add_extrude_x(
    body: Body,
    x0: float,
    x1: float,
    profile_yz: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
    cap: bool = True,
) -> list[bmesh.types.BMFace]:
    r0 = [(x0, y, z) for y, z in profile_yz]
    r1 = [(x1, y, z) for y, z in profile_yz]
    return add_loft(body, [r0, r1], part, cap_start=cap, cap_end=cap, smooth=smooth, flat_caps=True)


def add_extrude_z(
    body: Body,
    z0: float,
    z1: float,
    profile_xy: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
    cap: bool = True,
) -> list[bmesh.types.BMFace]:
    r0 = [(x, y, z0) for x, y in profile_xy]
    r1 = [(x, y, z1) for x, y in profile_xy]
    return add_loft(body, [r0, r1], part, cap_start=cap, cap_end=cap, smooth=smooth, flat_caps=True)


def add_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    segs: int = 1,
    smooth: bool = False,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned or rotated box (glTF coords) with clean optional edge bevels."""
    bm = body.bm
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    if sx <= 1e-6 or sy <= 1e-6 or sz <= 1e-6:
        return []
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    mat = Matrix.Translation(blender((cx, cy, cz))) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    orig_faces = {f for v in verts for f in v.link_faces}
    slot = _ensure_slot(body, part)
    for f in orig_faces:
        f.material_index = slot

    max_b = 0.45 * min(sx, sy, sz)
    b = min(bevel, max_b)
    if b > 1e-5 and segs > 0:
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=b,
            offset_type="OFFSET",
            segments=segs,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        bev_faces = {f for f in bev["faces"] if f.is_valid}
        bev_verts = [v for v in bev["verts"] if v.is_valid]
        touched_faces = {f for v in bev_verts for f in v.link_faces if f.is_valid}
        all_faces = list((orig_faces | bev_faces | touched_faces) & set(bm.faces))
        all_verts = list({v for f in all_faces for v in f.verts if v.is_valid})
    else:
        all_faces = list(orig_faces)
        all_verts = list(verts)

    if rot_xyz != (0.0, 0.0, 0.0):
        _transform_verts(all_verts, rot_xyz, pivot or (cx, cy, cz))

    return _paint(body, all_faces, part, smooth=smooth, recalc=True)


def add_bevel_rect_z(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_back: float,
    z_front: float,
    bevel: float,
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Front-facing architectural slab with a crisp bevelled front edge."""
    b = min(bevel, (x1 - x0) * 0.35, (y1 - y0) * 0.35, (z_front - z_back) * 0.8)
    r_back = [(x0, y0, z_back), (x1, y0, z_back), (x1, y1, z_back), (x0, y1, z_back)]
    r_mid = [(x0, y0, z_front - b), (x1, y0, z_front - b), (x1, y1, z_front - b), (x0, y1, z_front - b)]
    r_front = [
        (x0 + b, y0 + b, z_front),
        (x1 - b, y0 + b, z_front),
        (x1 - b, y1 - b, z_front),
        (x0 + b, y1 - b, z_front),
    ]
    return add_loft(body, [r_back, r_mid, r_front], part, smooth=smooth, flat_caps=True)


def add_fielded_panel(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_base: float,
    *,
    frame_w: float,
    recess_d: float,
    field_out: float,
    field_bevel: float,
    part_recess: str,
    part_field: str,
    part_trim: str | None = None,
) -> None:
    """Victorian recessed & raised (fielded) wood panel mounted onto a face at `z_base`."""
    t = frame_w
    strips = (
        (x0, x1, y1 - t, y1),
        (x0, x1, y0, y0 + t),
        (x0, x0 + t, y0 + t, y1 - t),
        (x1 - t, x1, y0 + t, y1 - t),
    )
    trim_part = part_trim or part_recess
    for sx0, sx1, sy0, sy1 in strips:
        add_bevel_rect_z(
            body, sx0, sx1, sy0, sy1, z_base - 0.002, z_base + recess_d, min(t * 0.35, recess_d * 0.6), trim_part
        )
    ix0, ix1, iy0, iy1 = x0 + t, x1 - t, y0 + t, y1 - t
    add_box(body, (ix0, iy0, z_base - 0.002), (ix1, iy1, z_base + recess_d * 0.25), part_recess)
    gap = t * 0.55
    fx0, fx1, fy0, fy1 = ix0 + gap, ix1 - gap, iy0 + gap, iy1 - gap
    if fx1 > fx0 + 2 * field_bevel and fy1 > fy0 + 2 * field_bevel:
        add_bevel_rect_z(
            body,
            fx0,
            fx1,
            fy0,
            fy1,
            z_base + recess_d * 0.2,
            z_base + recess_d + field_out,
            field_bevel,
            part_field,
        )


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
    scale_z: float = 1.0,
) -> list[bmesh.types.BMFace]:
    rings = [
        [
            (cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * scale_z * math.sin(2 * math.pi * i / sides))
            for i in range(sides)
        ]
        for y, r in profile_yr
    ]
    return add_loft(body, rings, part, cap_start=cap_bottom, cap_end=cap_top, smooth=smooth, flat_caps=True)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float] | float,
    part: str,
    *,
    sides: int = 10,
    smooth: bool = True,
    cap_start: bool = True,
    cap_end: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> list[bmesh.types.BMFace]:
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    rad_list = [radii] * n_pts if isinstance(radii, (int, float)) else list(radii)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            ref = hint if abs(tangent.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            if abs(tangent.dot(ref)) >= 0.92:
                ref = Vector((0.0, 1.0, 0.0))
            normal = ref.cross(tangent).normalized()
        else:
            normal = (prev_n - tangent * prev_n.dot(tangent)).normalized()
        binormal = tangent.cross(normal).normalized()
        prev_n = normal
        r = rad_list[i]
        rings.append([
            tuple(p + r * (math.cos(t) * normal + math.sin(t) * binormal))
            for t in (2 * math.pi * k / sides for k in range(sides))
        ])
    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth, flat_caps=True)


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

    rings = []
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
        flat_caps=False,
    )


def add_rounded_rect_ring_xz(
    cx: float, cz: float, hx: float, hz: float, r: float, y: float, corner_segs: int = 4
) -> list[Point]:
    """Horizontal rounded rectangle ring in glTF XZ plane at height `y`."""
    r = min(r, hx * 0.9, hz * 0.9)
    corners = (
        (cx + hx - r, cz + hz - r, 0.0),
        (cx - hx + r, cz + hz - r, 90.0),
        (cx - hx + r, cz - hz + r, 180.0),
        (cx + hx - r, cz - hz + r, 270.0),
    )
    pts: list[Point] = []
    for ox, oz, start_deg in corners:
        for i in range(corner_segs + 1):
            a = math.radians(start_deg + 90.0 * i / corner_segs)
            pts.append((ox + r * math.cos(a), y, oz + r * math.sin(a)))
    return pts


def add_quad_z(
    body: Body,
    pts_xy: Sequence[tuple[float, float]],
    z: float,
    part: str,
    facing: Point = (0.0, 0.0, 1.0),
) -> None:
    body.plate([(x, y, z) for x, y in pts_xy], part, facing)


# ---------------------------------------------------------------------------
# Main scene assembly


def circle(cx: float, cy: float, r: float, n: int = 20) -> list[tuple[float, float]]:
    """A circle's outline in the XY plane, for a disc facing +Z (add_extrude_z)."""
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


# ---------------------------------------------------------------------------
# Main scene assembly
# ---------------------------------------------------------------------------


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("kitchen", COLOURS)
    Kitchen(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class Kitchen:
    """The kitchen's set pieces: the shell and the dressing in one mesh, each hotspot on its own."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = WALL_Z
        sides = room.sides(WALL_Z)
        #: The side walls, just past where every surface cam_main sees must carry on to.
        self.left, self.right = sides[0] - 0.1, sides[1] + 0.1
        #: The frame's own edges on the back wall.
        self.frame_left = self.lens.at(0, 320, WALL_Z).x
        self.frame_right = self.lens.at(1280, 320, WALL_Z).x
        self.body = room.body()

    def build_all(self) -> None:
        self.ground()
        self.walls()
        self.ceiling()
        self.shelves()
        self.prep_counter()
        self.sink_counter()
        self.window()
        self.lamps()
        self.wall_props()
        self.hood()
        self.body.finish("kitchen")
        self.door()
        self.stove()
        self.sink()
        self.dish_rack()
        self.stools()

    # --- The shell. ------------------------------------------------------------------------------

    def ground(self) -> None:
        """`floor` round the walkable area, and red quarry tiles over it out past the camera."""
        room, body, wall = self.room, self.body, self.wall
        room.floor([(self.left, wall), (self.right, wall), (self.right, FRONT), (self.left, FRONT)], "grout")
        fz = room.front
        body.plate([(self.left, 0, FRONT), (self.right, 0, FRONT), (self.right, 0, fz), (self.left, 0, fz)], "grout", UP)
        tile, gap = 0.5, 0.014
        z, row = wall, 0
        while z < 2.6:
            x, col = -7.0, 0
            while x < 7.0:
                tone = "quarry" if (row + col) % 2 == 0 else "quarry-alt"
                body.plate(
                    [(x + gap, 0.002, z + gap), (x + tile - gap, 0.002, z + gap), (x + tile - gap, 0.002, z + tile - gap), (x + gap, 0.002, z + tile - gap)],
                    tone,
                    UP,
                )
                x, col = x + tile, col + 1
            z, row = z + tile, row + 1
        # Carry quarry tiles behind cam_main for reverse.png
        big = 0.85
        z_ext, r_ext = 2.6, 0
        while z_ext < fz - 0.02:
            z1 = min(fz, z_ext + big)
            x_ext, c_ext = self.left, 0
            while x_ext < self.right - 0.02:
                x1 = min(self.right, x_ext + big)
                tone = "quarry" if (r_ext + c_ext) % 2 == 0 else "quarry-alt"
                body.plate(
                    [(x_ext + gap, 0.002, z_ext + gap), (x1 - gap, 0.002, z_ext + gap), (x1 - gap, 0.002, z1 - gap), (x_ext + gap, 0.002, z1 - gap)],
                    tone,
                    UP,
                )
                x_ext, c_ext = x1, c_ext + 1
            z_ext, r_ext = z1, r_ext + 1
        # A rubber mat in front of the sink.
        add_box(body, (1.6, 0.0, wall + 0.78), (2.8, 0.012, wall + 1.3), "iron-mid", bevel=0.005)
        for k in range(6):
            mx = 1.7 + k * 0.2
            add_box(body, (mx, 0.006, wall + 0.84), (mx + 0.1, 0.016, wall + 1.24), "iron", bevel=0.002)

    def walls(self) -> None:
        """The back wall: plaster over cream tiles to 1.5 m, a green tile cap and dark skirting;
        then the closed set (side walls, front wall, ceiling slab) with the right wall dressed."""
        room, body, wall = self.room, self.body, self.wall
        add_box(body, (self.left, 0.0, wall - 0.25), (self.right, CEILING + 0.1, wall), "plaster")
        tiled = 1.5
        add_box(body, (self.left, 0.0, wall), (self.right, tiled, wall + 0.012), "tile-grout")
        w, h = 0.3, 0.15
        y, row = 0.12, 0
        while y + h <= tiled + 0.001:
            x = -7.0 + (w / 2 if row % 2 else 0.0)
            while x < 7.0:
                tone = "tile" if (row * 3 + int((x + 7) / w)) % 5 else "tile-alt"
                add_box(body, (x + 0.008, y + 0.008, wall + 0.012), (x + w - 0.008, y + h - 0.008, wall + 0.02), tone)
                x += w
            y, row = y + h, row + 1
        # Break tile cap cleanly at the BAR swing door opening (-4.30..-3.26) so it doesn't cross open doorway
        add_box(body, (self.left, tiled, wall), (-4.32, tiled + 0.06, wall + 0.04), "tile-cap", bevel=0.01)
        add_box(body, (-3.24, tiled, wall), (self.right, tiled + 0.06, wall + 0.04), "tile-cap", bevel=0.01)
        add_box(body, (self.left, 0.0, wall), (self.right, 0.12, wall + 0.03), "skirting")
        room.shell(body, self.left, self.right, wall, CEILING, "plaster", floor="grout", ceiling="ceiling")
        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "frame": "frame",
            "picture": "photo",
            "poster": "poster",
            "poster-mark": "poster-mark",
        }
        trim = {key: parts[key] for key in ("wainscot", "rail", "skirting")}
        room.dress(body, self.left, wall, 1.0, trim, 1.0, 0.12)
        room.dress(body, self.right, wall, -1.0, parts, 1.0, 0.12, pictures=(1.2,), poster=2.6)
        # Matching green wainscot, wooden dado rail, skirting, copper pipes & kitchen dressing on the front wall behind cam_main
        fz = room.front
        add_box(body, (self.left, 0.0, fz - 0.03), (self.right, 0.12, fz), "skirting")
        add_box(body, (self.left, 0.12, fz - 0.02), (self.right, 1.0, fz), "wainscot")
        add_box(body, (self.left, 0.98, fz - 0.06), (self.right, 1.06, fz), "rail", bevel=0.008)
        # Front-wall cornice beam & copper plumbing runs matching the back wall
        add_box(body, (self.left, CEILING - 0.14, fz - 0.08), (self.right, CEILING, fz), "wood-dark", bevel=0.008)
        for py, pcol in ((2.94, "copper"), (3.03, "copper-dark")):
            add_tube(body, [(self.left + 0.2, py, fz - 0.045), (self.right - 0.2, py, fz - 0.045)], 0.016, pcol, sides=8)
        # 1. Left: framed kitchen chalkboard menu with chalk lines & ledge
        add_box(body, (-3.15, 1.48, fz - 0.05), (-1.75, 2.38, fz), "wood-dark", bevel=0.010)
        add_box(body, (-3.06, 1.57, fz - 0.056), (-1.84, 2.29, fz - 0.036), "iron")
        for ly, lw, lcol in ((2.16, 0.92, "sign-gold"), (1.98, 0.80, "cream"), (1.84, 0.72, "cream"), (1.70, 0.84, "poster-mark")):
            add_box(body, (-2.96, ly, fz - 0.062), (-2.96 + lw, ly + 0.032, fz - 0.052), lcol)
        add_box(body, (-3.12, 1.44, fz - 0.11), (-1.78, 1.50, fz), "wood-mid", bevel=0.006)
        # 2. Centre: wall-mounted oak shelf with canisters and hanging brass rail with copper pans
        add_box(body, (-0.95, 1.98, fz - 0.24), (0.95, 2.04, fz), "shelf", bevel=0.008)
        for bx in (-0.75, 0.75):
            add_box(body, (bx - 0.03, 1.82, fz - 0.20), (bx + 0.03, 1.98, fz), "wood-dark", bevel=0.005)
        for kx, h_j, col_j in ((-0.62, 0.24, "cream"), (-0.25, 0.20, "copper"), (0.18, 0.26, "porcelain-shade"), (0.58, 0.19, "poster")):
            add_lathe(body, kx, fz - 0.12, [(2.04, 0.07), (2.04 + h_j, 0.072), (2.04 + h_j + 0.03, 0.058)], col_j, sides=10)
        add_tube(body, [(-0.82, 1.78, fz - 0.08), (0.82, 1.78, fz - 0.08)], 0.014, "brass", sides=8)
        for cx in (-0.52, 0.0, 0.52):
            add_tube(body, [(cx, 1.78, fz - 0.08), (cx, 1.52, fz - 0.08)], 0.010, "iron", sides=6)
            add_ellipsoid(body, (cx, 1.38, fz - 0.08), (0.16, 0.16, 0.035), "copper", u_segs=12, v_segs=6)
        # 3. Right: framed kitchen notice board with pinned order memos & poster
        add_box(body, (1.75, 1.48, fz - 0.05), (3.15, 2.38, fz), "frame", bevel=0.010)
        add_box(body, (1.84, 1.57, fz - 0.056), (3.06, 2.29, fz - 0.036), "wood-mid")
        for mx, my, mw, mh, mcol in (
            (1.94, 1.92, 0.44, 0.28, "cream"),
            (2.48, 1.86, 0.48, 0.34, "poster"),
            (2.02, 1.62, 0.52, 0.24, "poster-mark"),
            (2.64, 1.64, 0.32, 0.18, "cream"),
        ):
            add_box(body, (mx, my, fz - 0.064), (mx + mw, my + mh, fz - 0.052), mcol)

    def ceiling(self) -> None:
        """Dark ceiling joists with moulded wall cornice and stepped timber corbels."""
        body, wall = self.body, self.wall
        # Stepped cornice along the top of the back wall
        add_box(body, (self.left, CEILING - 0.14, wall), (self.right, CEILING, wall + 0.08), "wood-dark", bevel=0.008)
        add_box(body, (self.left, CEILING - 0.18, wall), (self.right, CEILING - 0.12, wall + 0.05), "wood-mid", bevel=0.006)
        for z in (self.wall + 0.6, self.wall + 2.4, self.wall + 4.2, self.wall + 6.4, self.wall + 8.6):
            if z < self.room.front - 0.3:
                add_box(body, (self.left, CEILING - 0.22, z), (self.right, CEILING, z + 0.24), "beam", bevel=0.01)
        # Timber corbel brackets supporting the front-to-back joists along the back wall
        for bx in (-4.4, -2.0, 0.2, 2.8, 4.7):
            add_extrude_x(
                body,
                bx - 0.09,
                bx + 0.09,
                [(CEILING - 0.08, wall), (CEILING - 0.08, wall + 0.26), (CEILING - 0.28, wall + 0.18), (CEILING - 0.40, wall)],
                "beam",
            )
        # Exposed hot & cold copper plumbing pipes with brass wall brackets high across the plaster
        for py, pcol in ((2.94, "copper"), (3.03, "copper-dark")):
            add_tube(body, [(self.left + 0.2, py, wall + 0.045), (self.right - 0.2, py, wall + 0.045)], 0.016, pcol, sides=8)
        for cx in (-4.6, -3.1, -1.9, 0.15, 1.55, 2.85, 4.45):
            add_box(body, (cx - 0.02, 2.90, wall), (cx + 0.02, 3.07, wall + 0.068), "brass-dark", bevel=0.003)

    # --- The dressing. ---------------------------------------------------------------------------

    def shelves(self) -> None:
        """An open shelf unit between the door and the range: stacked pots, jars and two sacks
        of flour on the bottom shelf."""
        body, wall = self.body, self.wall
        x0, x1, d = -3.0, -2.05, 0.42
        for px in (x0, x1 - 0.05):
            add_box(body, (px, 0.0, wall + 0.02), (px + 0.05, 2.05, wall + d), "wood-dark", bevel=0.006)
        # Moulded crown rail atop the shelf unit
        add_box(body, (x0 - 0.03, 2.04, wall + 0.01), (x1 + 0.03, 2.09, wall + d + 0.03), "wood-dark", bevel=0.008)
        for sy in (0.12, 0.85, 1.45, 2.0):
            add_box(body, (x0, sy, wall + 0.02), (x1, sy + 0.04, wall + d), "shelf", bevel=0.006)
            add_box(body, (x0 + 0.05, sy - 0.025, wall + d - 0.03), (x1 - 0.05, sy, wall + d), "wood-dark")
        # Two flour sacks on the bottom shelf, tied with warm twine.
        for cx in (-2.78, -2.3):
            add_ellipsoid(body, (cx, 0.4, wall + 0.24), (0.2, 0.26, 0.15), "sack", u_segs=12, v_segs=6)
            add_lathe(body, cx, wall + 0.24, [(0.62, 0.05), (0.68, 0.032), (0.74, 0.065)], "sack", sides=10)
            add_lathe(body, cx, wall + 0.24, [(0.66, 0.042), (0.685, 0.042)], "wood-mid", sides=10)
            add_box(body, (cx - 0.08, 0.36, wall + 0.37), (cx + 0.08, 0.46, wall + 0.395), "sack-mark", bevel=0.003)
        # Stacked steel and copper pots on the middle shelf, with curved brass handles.
        for cx, r, h, part in ((-2.75, 0.17, 0.22, "steel"), (-2.32, 0.14, 0.2, "copper")):
            add_lathe(body, cx, wall + 0.22, [(0.89, r * 0.95), (0.89 + h, r), (0.89 + h + 0.015, r * 1.05)], part, sides=16)
            add_lathe(
                body,
                cx,
                wall + 0.22,
                [(0.89 + h + 0.015, r * 0.92), (0.89 + h + 0.055, r * 0.48), (0.89 + h + 0.08, 0.025)],
                part,
                sides=16,
            )
            add_ellipsoid(body, (cx, 0.89 + h + 0.095, wall + 0.22), (0.028, 0.02, 0.028), "brass", u_segs=8, v_segs=4)
        # Jars with brass/wood lids and cream labels on the top shelf.
        for k, cx in enumerate((-2.85, -2.65, -2.45, -2.25)):
            hh = 0.24 if k % 2 else 0.18
            add_lathe(
                body,
                cx,
                wall + 0.2,
                [(1.49, 0.065), (1.51, 0.074), (1.49 + hh - 0.02, 0.075), (1.49 + hh, 0.062)],
                "porcelain-shade" if k % 2 else "onion",
                sides=12,
            )
            add_lathe(
                body,
                cx,
                wall + 0.2,
                [(1.49 + hh, 0.062), (1.49 + hh + 0.038, 0.064)],
                "brass" if k % 2 else "wood-mid",
                sides=12,
            )
            add_box(body, (cx - 0.04, 1.55, wall + 0.268), (cx + 0.04, 1.61, wall + 0.278), "cream")

    def prep_counter(self) -> None:
        """The butcher-block prep counter: fielded Victorian cupboards with brass cup-pulls,
        a grooved board of carrots and onions, a chef's knife, salt/pepper mills, mixing bowl,
        shelf of jars and a hanging rack of riveted copper & steel pans."""
        body, wall = self.body, self.wall
        x0, x1, d = -0.05, 1.45, 0.66
        # Recessed dark toe-kick plinth and brass kickstrip
        add_box(body, (x0 + 0.02, 0.0, wall + 0.02), (x1 - 0.02, 0.10, wall + d - 0.06), "skirting")
        add_box(body, (x0, 0.10, wall + 0.02), (x1, TOP - 0.06, wall + d - 0.03), "wood-dark", bevel=0.01)
        # Top drawer apron strip with twin brass cup-pulls
        for k in range(2):
            cx0 = x0 + 0.05 + k * (x1 - x0 - 0.04) / 2
            cx1 = cx0 + (x1 - x0 - 0.04) / 2 - 0.06
            mid_x = 0.5 * (cx0 + cx1)
            add_bevel_rect_z(body, cx0, cx1, TOP - 0.22, TOP - 0.08, wall + d - 0.03, wall + d - 0.004, 0.008, "wood-mid")
            add_box(body, (mid_x - 0.055, TOP - 0.165, wall + d - 0.006), (mid_x + 0.055, TOP - 0.135, wall + d + 0.016), "brass", bevel=0.004)
            # Fielded cupboard door beneath drawer
            add_fielded_panel(
                body,
                cx0,
                cx1,
                0.13,
                TOP - 0.25,
                wall + d - 0.03,
                frame_w=0.048,
                recess_d=0.018,
                field_out=0.010,
                field_bevel=0.012,
                part_recess="wood-dark",
                part_field="wood-mid",
                part_trim="wood-warm",
            )
            # Turned brass knob on inner stile
            kx = cx1 - 0.08 if k == 0 else cx0 + 0.08
            add_ellipsoid(body, (kx, 0.56, wall + d + 0.018), (0.022, 0.022, 0.018), "brass", u_segs=8, v_segs=4)
        # Thick laminated butcher-block top
        add_box(body, (x0 - 0.03, TOP - 0.06, wall + 0.01), (x1 + 0.03, TOP, wall + d + 0.025), "butcher-block", bevel=0.01)
        for k in range(1, 10):
            sx = x0 + k * (x1 - x0) / 10
            add_box(body, (sx - 0.004, TOP - 0.059, wall + d + 0.022), (sx + 0.004, TOP - 0.001, wall + d + 0.027), "butcher-seam")
        # A grooved chopping board with carrots, an onion, garlic and a chef's knife.
        add_box(body, (0.10, TOP, wall + 0.24), (0.74, TOP + 0.034, wall + 0.56), "wood-warm", bevel=0.008)
        for k, (cx, cz) in enumerate(((0.20, 0.35), (0.28, 0.44), (0.40, 0.33))):
            tip = (cx + 0.24, TOP + 0.052, wall + cz + 0.02 * k)
            add_tube(body, [(cx, TOP + 0.058, wall + cz), tip], [0.03, 0.006], "carrot", sides=8)
            add_tube(body, [(cx, TOP + 0.058, wall + cz), (cx - 0.09, TOP + 0.095, wall + cz + 0.02)], [0.012, 0.004], "leaf", sides=5)
        add_ellipsoid(body, (0.60, TOP + 0.082, wall + 0.41), (0.055, 0.05, 0.055), "onion", u_segs=10, v_segs=6)
        add_ellipsoid(body, (0.66, TOP + 0.058, wall + 0.32), (0.032, 0.028, 0.032), "cream", u_segs=8, v_segs=4)
        add_box(body, (0.30, TOP + 0.034, wall + 0.49), (0.56, TOP + 0.040, wall + 0.535), "steel-light")
        add_box(body, (0.56, TOP + 0.028, wall + 0.495), (0.69, TOP + 0.048, wall + 0.53), "wood-dark", bevel=0.005)
        # Turned salt & pepper mills beside the chopping board
        for mx, mcol in ((0.82, "wood-dark"), (0.90, "wood-warm")):
            add_lathe(
                body,
                mx,
                wall + 0.22,
                [(TOP, 0.028), (TOP + 0.05, 0.022), (TOP + 0.13, 0.020), (TOP + 0.155, 0.028), (TOP + 0.185, 0.024)],
                mcol,
                sides=10,
            )
            add_ellipsoid(body, (mx, TOP + 0.194, wall + 0.22), (0.010, 0.010, 0.010), "brass", u_segs=6, v_segs=4)
        # A ribbed cream mixing bowl with a wooden spoon resting inside: the one Paws takes for Gordon's
        # omelette, so a hotspot of its own (`hit_mixing-bowl`), gone from the counter once he has it.
        bowl = self.room.body()
        add_lathe(
            bowl,
            1.14,
            wall + 0.38,
            [(TOP, 0.075), (TOP + 0.055, 0.155), (TOP + 0.13, 0.195), (TOP + 0.145, 0.205), (TOP + 0.145, 0.185), (TOP + 0.05, 0.135)],
            "cream",
            sides=18,
        )
        add_tube(bowl, [(1.10, TOP + 0.08, wall + 0.38), (1.30, TOP + 0.28, wall + 0.42)], 0.012, "wood-warm", sides=6)
        self.room.hotspot("mixing-bowl", bowl.finish("mixing-bowl"))
        # Serving pass spot on the prep counter (`place_kitchen-hatch`, #584).
        self.room.place_node("kitchen-hatch", (0.86, TOP, wall + 0.48), facing=0)
        # On the tiles between the hood and the pans, where Gordon pins his flyer.
        self.room.place_node("kitchen-wall", (0.42, 1.06, wall + 0.024), facing=0)
        # The shelf over it: curved timber corbel brackets, plank, brass guard rail and jars.
        sy = 1.78
        for bx in (x0 + 0.1, x1 - 0.14):
            add_extrude_x(body, bx, bx + 0.045, [(sy, wall), (sy, wall + 0.28), (sy - 0.08, wall + 0.24), (sy - 0.22, wall)], "wood-dark")
        add_box(body, (x0, sy, wall), (x1, sy + 0.042, wall + 0.31), "shelf", bevel=0.006)
        add_tube(body, [(x0 + 0.03, sy + 0.09, wall + 0.29), (x1 - 0.03, sy + 0.09, wall + 0.29)], 0.008, "brass", sides=6)
        for sx in (x0 + 0.04, 0.70, x1 - 0.04):
            add_tube(body, [(sx, sy + 0.04, wall + 0.29), (sx, sy + 0.09, wall + 0.29)], 0.007, "brass-dark", sides=6)
        for k, cx in enumerate((0.1, 0.3, 0.5, 0.85, 1.05, 1.25)):
            hh = (0.2, 0.15, 0.24, 0.17, 0.21, 0.14)[k]
            tone = ("onion", "porcelain-shade", "carrot", "porcelain", "leaf", "onion")[k]
            add_lathe(body, cx, wall + 0.15, [(sy + 0.042, 0.065), (sy + 0.042 + hh, 0.068)], tone, sides=12)
            add_lathe(
                body,
                cx,
                wall + 0.15,
                [(sy + 0.042 + hh, 0.056), (sy + 0.082 + hh, 0.056)],
                "wood-mid" if k % 2 else "brass",
                sides=12,
            )
        # The pan rack: iron frame with brass finials on twin chains, three copper/steel pans hung on S-hooks.
        ry, rz = 2.48, wall + 0.75
        add_tube(body, [(x0 + 0.02, ry, rz), (x1 - 0.02, ry, rz)], 0.018, "iron", sides=8)
        for fx in (x0 + 0.02, x1 - 0.02):
            add_ellipsoid(body, (fx, ry, rz), (0.028, 0.028, 0.028), "brass", u_segs=8, v_segs=4)
        for cx in (x0 + 0.12, x1 - 0.12):
            add_tube(body, [(cx, ry, rz), (cx, CEILING - 0.2, rz)], 0.009, "iron-mid", sides=6)
        for cx, r, part in ((0.2, 0.15, "copper"), (0.7, 0.19, "copper-dark"), (1.18, 0.14, "steel")):
            top = ry - 0.05 - 0.22
            add_tube(body, [(cx, ry + 0.018, rz), (cx, ry - 0.04, rz + 0.022), (cx, top, rz)], 0.008, "brass", sides=6)
            add_box(body, (cx - 0.018, top - 0.02, rz - 0.01), (cx + 0.018, ry - 0.06, rz + 0.01), "wood-dark", bevel=0.004)
            cy = top - 0.02 - r
            add_extrude_z(body, rz - 0.036, rz, circle(cx, cy, r), part)
            add_extrude_z(body, rz, rz + 0.010, circle(cx, cy, r * 0.84), "copper" if part != "copper" else "copper-dark")
            add_extrude_z(body, rz + 0.008, rz + 0.015, circle(cx, cy, r * 0.32), "brass-dark")

    def sink_counter(self) -> None:
        """The counter the sink stands in: fielded Victorian cupboards (including twin under-sink
        doors), stainless top with upstand splash lip, and a red striped tea towel on a brass rail."""
        body, wall = self.body, self.wall
        x0, x1, d = 1.45, COUNTER_END, 0.66
        add_box(body, (x0, 0.0, wall + 0.02), (x1, 0.10, wall + d - 0.06), "skirting")
        add_box(body, (x0, 0.10, wall + 0.02), (x1, TOP - 0.05, wall + d - 0.03), "wood-dark", bevel=0.01)
        # Twin under-sink cupboard doors (y = 0.13 .. 0.54) so the sink never floats over an empty void
        for k, (ux0, ux1) in enumerate(((1.74, 2.18), (2.22, 2.66))):
            add_fielded_panel(
                body,
                ux0,
                ux1,
                0.13,
                0.54,
                wall + d - 0.03,
                frame_w=0.04,
                recess_d=0.016,
                field_out=0.009,
                field_bevel=0.010,
                part_recess="wood-dark",
                part_field="wood-mid",
                part_trim="wood-warm",
            )
            kx = ux1 - 0.06 if k == 0 else ux0 + 0.06
            add_ellipsoid(body, (kx, 0.45, wall + d + 0.015), (0.018, 0.018, 0.016), "brass", u_segs=8, v_segs=4)
        # Main fielded cupboard doors to the right of the sink
        doors = [(2.74, 3.20)]
        for k, (cx0, cx1) in enumerate(doors):
            add_fielded_panel(
                body,
                cx0,
                cx1,
                0.13,
                TOP - 0.14,
                wall + d - 0.03,
                frame_w=0.048,
                recess_d=0.018,
                field_out=0.010,
                field_bevel=0.012,
                part_recess="wood-dark",
                part_field="wood-mid",
                part_trim="wood-warm",
            )
            kx = cx1 - 0.08 if k % 2 == 0 else cx0 + 0.08
            add_ellipsoid(body, (kx, 0.62, wall + d + 0.018), (0.020, 0.020, 0.016), "brass", u_segs=8, v_segs=4)
        # Brushed steel counter top + back upstand lip
        add_box(body, (x0, TOP - 0.05, wall + 0.01), (x1, TOP, wall + d + 0.025), "steel", bevel=0.008)
        add_box(body, (x0, TOP, wall + 0.01), (x1, TOP + 0.08, wall + 0.045), "steel-light", bevel=0.005)
        # Brass tea towel rail with brackets and folded red-and-cream pub towel
        add_tube(body, [(2.78, 0.78, wall + d + 0.04), (3.18, 0.78, wall + d + 0.04)], 0.012, "brass", sides=8)
        for bx in (2.80, 3.16):
            add_tube(body, [(bx, 0.78, wall + d - 0.01), (bx, 0.78, wall + d + 0.04)], 0.010, "brass-dark", sides=6)
        add_box(body, (2.88, 0.42, wall + d + 0.022), (3.12, 0.80, wall + d + 0.055), "towel-red", bevel=0.012)
        for sy in (0.48, 0.54):
            add_box(body, (2.88, sy, wall + d + 0.052), (3.12, sy + 0.024, wall + d + 0.058), "cream")

    def window(self) -> None:
        """A deep-framed four-pane window over the sink onto the pub alley dusk, with glowing
        neighbour windows, brass sash latch, corbelled sill and a full terracotta herb pot."""
        body, wall = self.body, self.wall
        x0, x1, y0, y1 = 1.75, 2.65, 1.62, 2.55
        # Stepped Victorian outer frame + moulded lintel cap
        add_bevel_rect_z(body, x0 - 0.10, x1 + 0.10, y0 - 0.09, y1 + 0.10, wall - 0.005, wall + 0.065, 0.012, "wood-dark")
        add_bevel_rect_z(body, x0 - 0.14, x1 + 0.14, y1 + 0.08, y1 + 0.15, wall - 0.005, wall + 0.095, 0.010, "wood-mid")
        # Dusk sky gradient bands
        bands = ((y0, y0 + 0.22, "horizon"), (y0 + 0.22, y0 + 0.48, "haze"), (y0 + 0.48, y1, "night"))
        for b0, b1, part in bands:
            add_box(body, (x0, b0, wall + 0.06), (x1, b1, wall + 0.068), part)
        # Alley rooftop silhouettes & warm glowing neighbour windows outside
        for rx0, rx1, rh in ((x0, x0 + 0.28, y0 + 0.52), (x0 + 0.26, x0 + 0.62, y0 + 0.40), (x0 + 0.60, x1, y0 + 0.58)):
            add_box(body, (rx0, y0, wall + 0.068), (rx1, rh, wall + 0.072), "rooftop")
        for wx, wy in ((x0 + 0.10, y0 + 0.28), (x0 + 0.10, y0 + 0.12), (x0 + 0.40, y0 + 0.22), (x0 + 0.72, y0 + 0.34), (x0 + 0.72, y0 + 0.18)):
            add_box(body, (wx, wy, wall + 0.072), (wx + 0.07, wy + 0.09, wall + 0.076), "window-glow")
        # Mullions + brass sash lock in center
        mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        add_box(body, (mx - 0.026, y0, wall + 0.074), (mx + 0.026, y1, wall + 0.096), "wood-dark", bevel=0.005)
        add_box(body, (x0, my - 0.026, wall + 0.074), (x1, my + 0.026, wall + 0.096), "wood-dark", bevel=0.005)
        add_box(body, (mx - 0.022, my + 0.015, wall + 0.094), (mx + 0.022, my + 0.048, wall + 0.112), "brass", bevel=0.004)
        # Corbelled wooden sill
        add_box(body, (x0 - 0.15, y0 - 0.12, wall), (x1 + 0.15, y0 - 0.065, wall + 0.17), "wood-mid", bevel=0.008)
        for bx in (x0 - 0.08, x1 + 0.02):
            add_extrude_x(body, bx, bx + 0.06, [(y0 - 0.12, wall), (y0 - 0.12, wall + 0.13), (y0 - 0.22, wall)], "wood-dark")
        # Sculpted terracotta herb pot with flared rim and lush herb sprigs
        add_lathe(
            body,
            2.42,
            wall + 0.09,
            [(y0 - 0.065, 0.048), (y0 + 0.038, 0.062), (y0 + 0.042, 0.070), (y0 + 0.065, 0.070)],
            "carrot",
            sides=12,
        )
        for k in range(7):
            a = math.pi * (0.12 + 0.125 * k)
            dz = 0.02 * ((k % 3) - 1)
            add_tube(
                body,
                [(2.42, y0 + 0.05, wall + 0.09), (2.42 + 0.12 * math.cos(a), y0 + 0.15 + 0.03 * (k % 2), wall + 0.10 + dz)],
                [0.013, 0.004],
                "leaf",
                sides=5,
            )

    def lamps(self) -> None:
        """Two sculpted vintage enamel pendant lamps (matching pub.py) with turned brass caps,
        warm self-lit inner liners and rounded glowing bulbs."""
        body, wall = self.body, self.wall
        for cx in (-1.0, 2.2):
            cz = wall + 0.95
            add_tube(body, [(cx, CEILING - 0.22, cz), (cx, 2.79, cz)], 0.009, "iron", sides=6)
            # Turned brass canopy collar & socket cap
            add_lathe(body, cx, cz, [(2.71, 0.055), (2.75, 0.042), (2.79, 0.032), (2.81, 0.016)], "brass", sides=14)
            # Flared dark-green enamel bell shade with rolled rim
            add_lathe(
                body,
                cx,
                cz,
                [(2.54, 0.265), (2.555, 0.255), (2.63, 0.195), (2.695, 0.095), (2.72, 0.052)],
                "tile-cap",
                sides=20,
                cap_bottom=False,
            )
            # Warm self-lit underside reflector liner + glowing bulb
            add_lathe(
                body,
                cx,
                cz,
                [(2.545, 0.245), (2.62, 0.175), (2.68, 0.075)],
                "lamp-inner",
                sides=18,
                cap_bottom=False,
            )
            add_ellipsoid(body, (cx, 2.545, cz), (0.068, 0.056, 0.068), "bulb", u_segs=12, v_segs=6)

    def wall_props(self) -> None:
        """A brass-rimmed wall clock over the shelves, a framed pub-kitchen chalkboard menu with
        a brass order-ticket rail & paper slips on the upper-right wall, and a utensil rail."""
        body, wall = self.body, self.wall
        # Wall clock with stepped dark wood casing + inner brass bezel + hands
        cx, cy = -2.52, 2.55
        add_extrude_z(body, wall, wall + 0.055, circle(cx, cy, 0.255), "wood-dark")
        add_extrude_z(body, wall + 0.052, wall + 0.066, circle(cx, cy, 0.225), "brass")
        add_extrude_z(body, wall + 0.062, wall + 0.072, circle(cx, cy, 0.20), "cream")
        for a, length in ((math.radians(60), 0.11), (math.radians(-20), 0.16)):
            add_box(
                body,
                (cx, cy - 0.009, wall + 0.072),
                (cx + length, cy + 0.009, wall + 0.080),
                "iron",
                rot_xyz=(0, 0, math.degrees(a)),
                pivot=(cx, cy, wall + 0.076),
            )
        add_ellipsoid(body, (cx, cy, wall + 0.082), (0.018, 0.018, 0.012), "brass", u_segs=8, v_segs=4)
        for k in range(12):
            t = 2 * math.pi * k / 12
            sz = 0.012 if k % 3 == 0 else 0.007
            add_box(
                body,
                (cx + 0.168 * math.cos(t) - sz, cy + 0.168 * math.sin(t) - sz, wall + 0.072),
                (cx + 0.168 * math.cos(t) + sz, cy + 0.168 * math.sin(t) + sz, wall + 0.078),
                "iron",
            )
        # Framed pub-kitchen chalkboard & brass order-ticket rail on the upper-right wall
        # Over the pantry (PANTRY_X, its crown at 2.02 m), clear above it.
        bx0, bx1 = PANTRY_X - 0.58, PANTRY_X + 0.58
        by0, by1 = 2.41, 3.01
        add_bevel_rect_z(body, bx0, bx1, by0, by1, wall, wall + 0.042, 0.010, "wood-dark")
        add_bevel_rect_z(body, bx0 + 0.05, bx1 - 0.05, by0 + 0.05, by1 - 0.05, wall + 0.036, wall + 0.048, 0.004, "chalkboard")
        # Chalk menu header bar and handwritten-style chalk lines
        add_box(body, (bx0 + 0.22, by1 - 0.13, wall + 0.048), (bx1 - 0.22, by1 - 0.10, wall + 0.053), "sign-gold")
        for idx, (lw, col) in enumerate(((0.72, "cream"), (0.58, "cream"), (0.68, "plate-rim"), (0.50, "cream"))):
            ly = by1 - 0.22 - idx * 0.085
            add_box(body, (bx0 + 0.14, ly, wall + 0.048), (bx0 + 0.14 + lw, ly + 0.022, wall + 0.052), col)
        # Small wooden chalk tray at the base of the board
        add_box(body, (bx0 + 0.04, by0 - 0.015, wall + 0.03), (bx1 - 0.04, by0 + 0.025, wall + 0.085), "wood-mid", bevel=0.004)
        add_box(body, (bx0 + 0.20, by0 + 0.025, wall + 0.05), (bx0 + 0.29, by0 + 0.042, wall + 0.068), "cream")
        # Brass order-ticket clip rail just below the chalkboard with 4 cream kitchen order slips
        ty = 2.30
        add_box(body, (bx0, ty, wall + 0.02), (bx1, ty + 0.045, wall + 0.055), "brass", bevel=0.004)
        for k, sx in enumerate((bx0 + 0.10, bx0 + 0.36, bx0 + 0.66, bx0 + 0.94)):
            sh = 0.12 + 0.03 * (k % 2)
            add_box(body, (sx - 0.065, ty - sh, wall + 0.036), (sx + 0.065, ty + 0.005, wall + 0.044), "cream")
            add_box(body, (sx - 0.042, ty - 0.055, wall + 0.044), (sx + 0.035, ty - 0.042, wall + 0.047), "towel-red" if k == 1 else "iron-mid")
            add_box(body, (sx - 0.042, ty - 0.095, wall + 0.044), (sx + 0.042, ty - 0.084, wall + 0.047), "iron-mid")
        # Brass utensil rail with end bosses and hanging ladles/spoons, over the dish rack
        ry = 1.90
        add_tube(body, [(2.84, ry, wall + 0.065), (COUNTER_END - 0.04, ry, wall + 0.065)], 0.014, "brass", sides=8)
        for ex in (2.84, COUNTER_END - 0.04):
            add_tube(body, [(ex, ry, wall), (ex, ry, wall + 0.065)], 0.012, "brass-dark", sides=6)
            add_ellipsoid(body, (ex, ry, wall + 0.068), (0.022, 0.022, 0.018), "brass", u_segs=8, v_segs=4)
        for k in range(2):
            ux = 2.94 + k * 0.16
            length = 0.30 + 0.055 * (k % 3)
            add_tube(body, [(ux, ry, wall + 0.072), (ux, ry - length, wall + 0.072)], 0.010, "steel" if k % 2 else "wood-mid", sides=6)
            if k % 2:
                add_ellipsoid(body, (ux, ry - length - 0.04, wall + 0.082), (0.052, 0.046, 0.032), "steel-light", u_segs=10, v_segs=5)
            else:
                add_box(body, (ux - 0.036, ry - length - 0.09, wall + 0.065), (ux + 0.036, ry - length, wall + 0.082), "wood-warm", bevel=0.006)

    def hood(self) -> None:
        """The riveted copper canopy hood over the range, with vertical seam straps, brass rivets,
        stepped cornice collar, front brass pot-rail, recessed baffle vent and warm hood work-light."""
        s, wall = self.body, self.wall
        x0, x1 = -1.8, -0.2
        lo, hi = 1.85, 2.52
        cx = 0.5 * (x0 + x1)
        rings = [
            [(x0 - 0.06, lo, wall), (x1 + 0.06, lo, wall), (x1 + 0.06, lo, wall + 0.8), (x0 - 0.06, lo, wall + 0.8)],
            [(x0 - 0.06, lo + 0.09, wall), (x1 + 0.06, lo + 0.09, wall), (x1 + 0.06, lo + 0.09, wall + 0.8), (x0 - 0.06, lo + 0.09, wall + 0.8)],
            [(cx - 0.34, hi, wall), (cx + 0.34, hi, wall), (cx + 0.34, hi, wall + 0.38), (cx - 0.34, hi, wall + 0.38)],
        ]
        add_loft(s, rings, "copper", smooth=False)
        # Four vertical riveted seam straps running up the sloped front face of the canopy
        for frac in (-0.88, -0.30, 0.30, 0.88):
            bx_lo = cx + frac * 0.84
            bx_hi = cx + frac * 0.32
            add_tube(s, [(bx_lo, lo + 0.09, wall + 0.805), (bx_hi, hi, wall + 0.385)], 0.016, "copper-dark", sides=6)
            for step in (0.18, 0.50, 0.82):
                rx = bx_lo + (bx_hi - bx_lo) * step
                ry = (lo + 0.09) + (hi - (lo + 0.09)) * step
                rz = (wall + 0.818) + (wall + 0.398 - (wall + 0.818)) * step
                add_ellipsoid(s, (rx, ry, rz), (0.014, 0.014, 0.010), "brass", u_segs=6, v_segs=4)
        # Stepped brass fascia skirt & proud pot-rail across the bottom lip
        add_box(s, (x0 - 0.08, lo - 0.02, wall + 0.77), (x1 + 0.08, lo + 0.04, wall + 0.835), "brass", bevel=0.008)
        for k in range(9):
            rvx = (x0 - 0.02) + k * (x1 - x0 + 0.04) / 8
            add_ellipsoid(s, (rvx, lo + 0.01, wall + 0.838), (0.013, 0.013, 0.009), "brass-dark", u_segs=6, v_segs=4)
        add_tube(s, [(x0 - 0.03, lo + 0.01, wall + 0.88), (x1 + 0.03, lo + 0.01, wall + 0.88)], 0.011, "brass-warm", sides=8)
        for bx in (x0, cx, x1):
            add_tube(s, [(bx, lo + 0.01, wall + 0.82), (bx, lo + 0.01, wall + 0.88)], 0.009, "brass-dark", sides=6)
        # Recessed underside extractor baffle & warm recessed work-light illuminating the stove
        add_box(s, (x0 + 0.06, lo - 0.005, wall + 0.08), (x1 - 0.06, lo + 0.02, wall + 0.70), "iron-mid")
        add_box(s, (cx - 0.48, lo - 0.012, wall + 0.50), (cx + 0.48, lo + 0.002, wall + 0.62), "bulb", bevel=0.004)
        # Stepped cornice collar & banded copper flue to ceiling
        add_box(s, (cx - 0.37, hi - 0.02, wall), (cx + 0.37, hi + 0.05, wall + 0.41), "brass-dark", bevel=0.008)
        add_box(s, (cx - 0.30, hi + 0.04, wall), (cx + 0.30, CEILING, wall + 0.34), "copper-dark")
        for k in range(3):
            by = hi + 0.18 + k * 0.22
            add_box(s, (cx - 0.325, by, wall), (cx + 0.325, by + 0.036, wall + 0.365), "copper", bevel=0.006)

    # --- The hotspots. ---------------------------------------------------------------------------

    def door(self) -> None:
        """The swing door back to the bar (`hit_door`), the twin of the pub's kitchen door: fielded
        cream panels, riveted brass porthole with warm bar glow, hinges, push/kick plates and lit BAR sign."""
        room, wall = self.room, self.wall
        door = room.body()
        x0 = -4.3
        x1, high = x0 + 1.0, 2.15
        for a, b, y0, y1 in ((x0 - 0.11, x0, 0.0, high + 0.11), (x1, x1 + 0.11, 0.0, high + 0.11), (x0 - 0.11, x1 + 0.11, high, high + 0.11)):
            add_bevel_rect_z(door, a, b, y0, y1, wall - 0.01, wall + 0.095, 0.012, "door-frame")
        add_box(door, (x0, 0.0, wall - 0.005), (x1, high, wall + 0.03), "window-glow")
        add_bevel_rect_z(door, x0 + 0.02, x1 - 0.02, 0.02, high - 0.02, wall + 0.03, wall + 0.07, 0.008, "kitchen-door")
        # Fielded lower & upper door panels
        add_fielded_panel(
            door,
            x0 + 0.13,
            x1 - 0.13,
            0.24,
            1.02,
            wall + 0.07,
            frame_w=0.042,
            recess_d=0.014,
            field_out=0.008,
            field_bevel=0.010,
            part_recess="kitchen-door-panel",
            part_field="kitchen-door",
            part_trim="kitchen-door-panel",
        )
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 1.88, high - 0.12, wall + 0.07, wall + 0.088, 0.008, "kitchen-door-panel")
        # Brass butt hinges along the left jamb
        for hy in (0.38, 1.15, 1.88):
            add_tube(door, [(x0 + 0.015, hy - 0.05, wall + 0.078), (x0 + 0.015, hy + 0.05, wall + 0.078)], 0.014, "brass-dark", sides=8)
        # Riveted brass porthole with warm bar glow
        cx, cy = 0.5 * (x0 + x1), 1.48
        add_extrude_z(door, wall + 0.07, wall + 0.098, circle(cx, cy, 0.21), "brass-warm")
        add_extrude_z(door, wall + 0.07, wall + 0.103, circle(cx, cy, 0.168), "window-glow")
        for k in range(8):
            a = 2 * math.pi * k / 8
            add_ellipsoid(door, (cx + 0.19 * math.cos(a), cy + 0.19 * math.sin(a), wall + 0.100), (0.011, 0.011, 0.007), "brass", u_segs=6, v_segs=4)
        add_extrude_z(
            door,
            wall + 0.103,
            wall + 0.106,
            [(cx - 0.11, cy + 0.02), (cx - 0.07, cy + 0.02), (cx + 0.02, cy + 0.12), (cx - 0.02, cy + 0.12)],
            "cream",
        )
        # Double-bevelled brass push plate & kick plate
        add_bevel_rect_z(door, x1 - 0.25, x1 - 0.11, 0.98, 1.34, wall + 0.07, wall + 0.086, 0.005, "brass")
        add_bevel_rect_z(door, x0 + 0.05, x1 - 0.05, 0.03, 0.21, wall + 0.07, wall + 0.084, 0.004, "brass-warm")
        # BAR plaque with warm brass gallery picture lamp above it
        py0, py1 = high + 0.16, high + 0.44
        add_bevel_rect_z(door, cx - 0.32, cx + 0.32, py0, py1, wall - 0.005, wall + 0.044, 0.010, "wood-dark")
        add_bevel_rect_z(door, cx - 0.27, cx + 0.27, py0 + 0.04, py1 - 0.04, wall + 0.032, wall + 0.052, 0.006, "fascia")
        add_tube(door, [(cx, py1 + 0.04, wall), (cx, py1 + 0.07, wall + 0.10)], 0.008, "brass-dark", sides=6)
        add_tube(door, [(cx - 0.14, py1 + 0.065, wall + 0.10), (cx + 0.14, py1 + 0.065, wall + 0.10)], 0.016, "brass", sides=8)
        add_box(door, (cx - 0.11, py1 + 0.046, wall + 0.092), (cx + 0.11, py1 + 0.058, wall + 0.108), "bulb")
        plaque = room.sign("bar-sign", "BAR", "sign-gold", 0.15, (cx, 0.5 * (py0 + py1), wall + 0.055), spacing=1.2)
        leaf = door.finish("door")
        room.hotspot("door", leaf, plaque)
        room.leaf(leaf, ["kitchen-door"], beyond="warm")

    def stools(self) -> None:
        """Two tall wooden staff stools (`seat_stool-1`, `seat_stool-2`) in front of the prep
        counter, where the cooks take the weight off: four splayed legs, a rung ring and a round
        seat, sitters facing the room."""
        body = self.room.body()
        seat = STOOL_SEAT
        for n, cx in enumerate(STOOLS, start=1):
            cz = STOOL_Z
            for k in range(4):
                a = math.pi / 4 + k * math.pi / 2
                top = (cx + 0.1 * math.cos(a), seat - 0.04, cz + 0.1 * math.sin(a))
                foot = (cx + 0.15 * math.cos(a), 0.0, cz + 0.15 * math.sin(a))
                add_tube(body, [foot, top], 0.016, "wood-mid", sides=6, smooth=False)
            add_lathe(body, cx, cz, [(0.24, 0.13), (0.26, 0.13)], "wood-dark", sides=14, cap_bottom=False, cap_top=False)
            add_lathe(body, cx, cz, [(seat - 0.04, 0.12), (seat - 0.02, 0.16), (seat + 0.02, 0.16), (seat + 0.03, 0.15)], "butcher-block", sides=16)
            # The seat's front edge, toward the room (+Z).
            self.room.seat(f"stool-{n}", (cx, seat + 0.03, cz + 0.15), kind="stool")
        body.finish("stools")

    def stove(self) -> None:
        """The black iron range (`hit_stove`): heavy stepped plinth, twin recessed oven doors with
        glowing fire windows, brass rails & hinges, bevelled control knobs, iron splashback with
        warming rail, six spider burner grates over glowing flames, simmering stockpot, copper
        saucepan, skillet and curved kettle."""
        room, wall = self.room, self.wall
        s = room.body()
        x0, x1, d = -1.8, -0.2, 0.7
        # Heavy cast-iron range carcass, corner feet & rolled hob lip
        add_box(s, (x0, 0.07, wall + 0.02), (x1, TOP - 0.06, wall + d), "iron", bevel=0.014)
        for fx in (x0 + 0.04, x1 - 0.14):
            for fz in (wall + 0.06, wall + d - 0.14):
                add_box(s, (fx, 0.0, fz), (fx + 0.10, 0.08, fz + 0.10), "iron-mid", bevel=0.008)
        add_box(s, (x0 - 0.025, TOP - 0.06, wall + 0.02), (x1 + 0.025, TOP, wall + d + 0.028), "iron-mid", bevel=0.012)
        # Cast-iron splashback with brass warming rail
        add_box(s, (x0, TOP, wall + 0.02), (x1, TOP + 0.30, wall + 0.085), "iron-mid", bevel=0.010)
        add_box(s, (x0 - 0.01, TOP + 0.27, wall + 0.02), (x1 + 0.01, TOP + 0.315, wall + 0.11), "iron", bevel=0.008)
        add_tube(s, [(x0 + 0.08, TOP + 0.22, wall + 0.13), (x1 - 0.08, TOP + 0.22, wall + 0.13)], 0.010, "brass", sides=8)
        for sx in (x0 + 0.10, x1 - 0.10):
            add_tube(s, [(sx, TOP + 0.22, wall + 0.08), (sx, TOP + 0.22, wall + 0.13)], 0.009, "brass-dark", sides=6)
        # Twin recessed oven doors with brass window frames, glowing inner fire, hinge straps and rails
        for k in range(2):
            dx0 = x0 + 0.08 + k * 0.76
            dx1 = dx0 + 0.68
            add_bevel_rect_z(s, dx0, dx1, 0.13, 0.66, wall + d, wall + d + 0.032, 0.012, "iron-light")
            # Brass window bezel around glowing oven fire
            add_bevel_rect_z(s, dx0 + 0.13, dx1 - 0.13, 0.31, 0.55, wall + d + 0.024, wall + d + 0.040, 0.006, "brass-dark")
            add_bevel_rect_z(s, dx0 + 0.16, dx1 - 0.16, 0.34, 0.52, wall + d + 0.030, wall + d + 0.044, 0.005, "flame")
            add_box(s, (dx0 + 0.22, 0.36, wall + d + 0.042), (dx1 - 0.22, 0.44, wall + d + 0.048), "flame-hot")
            # Brass towel rail with collared mounts
            add_tube(s, [(dx0 + 0.07, 0.60, wall + d + 0.085), (dx1 - 0.07, 0.60, wall + d + 0.085)], 0.015, "brass", sides=10)
            for hx in (dx0 + 0.07, dx1 - 0.07):
                add_tube(s, [(hx, 0.60, wall + d + 0.02), (hx, 0.60, wall + d + 0.085)], 0.011, "brass-warm", sides=6)
                add_ellipsoid(s, (hx, 0.60, wall + d + 0.088), (0.022, 0.022, 0.016), "brass", u_segs=8, v_segs=4)
            # Corner hinge straps
            for hy in (0.19, 0.56):
                hx = dx0 + 0.02 if k == 0 else dx1 - 0.08
                add_box(s, (hx, hy, wall + d + 0.028), (hx + 0.06, hy + 0.028, wall + d + 0.042), "brass-dark", bevel=0.003)
        # Sculpted brass control fascia strip & six conical control dials
        add_box(s, (x0 + 0.06, 0.70, wall + d), (x1 - 0.06, 0.84, wall + d + 0.018), "iron-mid", bevel=0.006)
        for k in range(6):
            kx = x0 + 0.17 + k * (x1 - x0 - 0.34) / 5
            add_extrude_z(s, wall + d + 0.015, wall + d + 0.032, circle(kx, 0.77, 0.042, 12), "brass-dark")
            add_extrude_z(s, wall + d + 0.028, wall + d + 0.056, circle(kx, 0.77, 0.028, 12), "brass")
            add_box(s, (kx - 0.008, 0.745, wall + d + 0.052), (kx + 0.008, 0.798, wall + d + 0.068), "brass-warm", bevel=0.003)
        # Six burners: iron spider grates with glowing flame rings & hot cores
        burners = [(x0 + 0.3 + c * 0.5, wall + 0.24 + r * 0.3) for r in range(2) for c in range(3)]
        for bx, bz in burners:
            add_lathe(s, bx, bz, [(TOP, 0.135), (TOP + 0.024, 0.132)], "iron", sides=14)
            # Crossed spider grate bars
            add_box(s, (bx - 0.145, TOP + 0.012, bz - 0.010), (bx + 0.145, TOP + 0.034, bz + 0.010), "iron-light", bevel=0.003)
            add_box(s, (bx - 0.010, TOP + 0.012, bz - 0.145), (bx + 0.010, TOP + 0.034, bz + 0.145), "iron-light", bevel=0.003)
            add_lathe(s, bx, bz, [(TOP + 0.020, 0.075), (TOP + 0.038, 0.052)], "flame", sides=12)
            add_lathe(s, bx, bz, [(TOP + 0.024, 0.045), (TOP + 0.042, 0.028)], "flame-hot", sides=10)
        # Tall simmering stockpot at back left with brass loop handles, domed lid & lush rising steam
        bx, bz = burners[0]
        add_lathe(s, bx, bz, [(TOP + 0.036, 0.165), (TOP + 0.055, 0.175), (TOP + 0.36, 0.182), (TOP + 0.382, 0.196)], "steel", sides=20)
        add_lathe(
            s,
            bx,
            bz,
            [(TOP + 0.382, 0.180), (TOP + 0.415, 0.125), (TOP + 0.435, 0.035), (TOP + 0.465, 0.026)],
            "steel-light",
            sides=20,
        )
        add_tube(s, [(bx - 0.05, TOP + 0.445, bz), (bx, TOP + 0.485, bz), (bx + 0.05, TOP + 0.445, bz)], 0.010, "brass", sides=6)
        for side in (-1.0, 1.0):
            add_tube(
                s,
                [
                    (bx + side * 0.175, TOP + 0.31, bz - 0.03),
                    (bx + side * 0.235, TOP + 0.32, bz),
                    (bx + side * 0.175, TOP + 0.31, bz + 0.03),
                ],
                0.011,
                "brass",
                sides=6,
            )
        for ox, oy, oz, rx, ry_s in (
            (0.04, 0.55, 0.0, 0.082, 0.064),
            (-0.04, 0.68, 0.02, 0.072, 0.056),
            (0.05, 0.80, -0.01, 0.062, 0.048),
            (-0.02, 0.91, 0.01, 0.048, 0.040),
        ):
            add_ellipsoid(s, (bx + ox, TOP + oy, bz + oz), (rx, ry_s, rx * 0.82), "steam", u_segs=10, v_segs=6)
        # Riveted copper saucepan at back right with brass collar & turned wood handle
        bx, bz = burners[2]
        add_lathe(s, bx, bz, [(TOP + 0.036, 0.125), (TOP + 0.18, 0.135), (TOP + 0.195, 0.144)], "copper", sides=18)
        add_lathe(s, bx, bz, [(TOP + 0.195, 0.132), (TOP + 0.225, 0.085), (TOP + 0.24, 0.02)], "copper-dark", sides=18)
        add_ellipsoid(s, (bx, TOP + 0.252, bz), (0.022, 0.018, 0.022), "brass", u_segs=8, v_segs=4)
        add_tube(s, [(bx + 0.13, TOP + 0.165, bz), (bx + 0.38, TOP + 0.195, bz + 0.05)], [0.014, 0.019], "wood-dark", sides=8)
        # Cast-iron frying pan at front center with sizzling onion rings & herbs
        bx, bz = burners[4]
        add_lathe(s, bx, bz, [(TOP + 0.036, 0.135), (TOP + 0.080, 0.165), (TOP + 0.088, 0.168)], "iron-light", sides=18)
        add_lathe(s, bx, bz, [(TOP + 0.062, 0.135), (TOP + 0.066, 0.135)], "onion", sides=16)
        for ox, oz in ((-0.05, -0.03), (0.04, 0.04), (-0.01, 0.05)):
            add_ellipsoid(s, (bx + ox, TOP + 0.072, bz + oz), (0.022, 0.012, 0.022), "leaf", u_segs=6, v_segs=4)
        add_tube(s, [(bx + 0.155, TOP + 0.075, bz + 0.05), (bx + 0.43, TOP + 0.125, bz + 0.20)], 0.015, "iron-mid", sides=8)
        # Enamel kettle at front left with graceful curved spout, brass lid knob & wooden grip
        bx, bz = burners[3]
        add_lathe(
            s,
            bx,
            bz,
            [(TOP + 0.036, 0.095), (TOP + 0.11, 0.128), (TOP + 0.20, 0.102), (TOP + 0.24, 0.045), (TOP + 0.265, 0.032)],
            "tile-cap",
            sides=16,
        )
        add_ellipsoid(s, (bx, TOP + 0.278, bz), (0.020, 0.016, 0.020), "brass", u_segs=8, v_segs=4)
        add_tube(s, [(bx + 0.095, TOP + 0.10, bz), (bx + 0.145, TOP + 0.15, bz), (bx + 0.18, TOP + 0.215, bz)], [0.022, 0.016, 0.011], "tile-cap", sides=8)
        add_tube(s, [(bx - 0.085, TOP + 0.20, bz), (bx - 0.06, TOP + 0.30, bz), (bx + 0.06, TOP + 0.30, bz), (bx + 0.085, TOP + 0.20, bz)], 0.009, "iron", sides=6)
        add_tube(s, [(bx - 0.048, TOP + 0.30, bz), (bx + 0.048, TOP + 0.30, bz)], 0.016, "wood-dark", sides=8)
        room.hotspot("stove", s.finish("stove"))
        # On the grate of the free burner, front right: where the cat's omelette pan cooks (`place_kitchen-stove`).
        bx, bz = burners[5]
        room.place_node("kitchen-stove", (bx, TOP + 0.034, bz), facing=0)

    def sink(self) -> None:
        """The deep fluted farmhouse butler sink (`hit_sink`), proud moulded porcelain apron,
        graceful brass swan-neck tap with ceramic-capped crosshead handles, bubbly suds,
        soaking rimmed plates and sponge."""
        room, wall = self.room, self.wall
        s = room.body()
        x0, x1 = 1.72, 2.68
        # Deep porcelain apron body + rolled top rim lip
        add_box(s, (x0, 0.56, wall + 0.06), (x1, TOP - 0.01, wall + 0.71), "porcelain", bevel=0.022)
        add_box(s, (x0 - 0.015, TOP - 0.025, wall + 0.05), (x1 + 0.015, TOP + 0.018, wall + 0.73), "porcelain", bevel=0.012)
        # Subtle fluted vertical relief ribs along the farmhouse apron front
        for k in range(11):
            fx = x0 + 0.09 + k * (x1 - x0 - 0.18) / 10
            add_box(s, (fx - 0.014, 0.61, wall + 0.706), (fx + 0.014, TOP - 0.05, wall + 0.722), "porcelain-shade", bevel=0.005)
        add_box(s, (x0 + 0.05, TOP - 0.02, wall + 0.11), (x1 - 0.05, TOP + 0.014, wall + 0.66), "porcelain-shade")
        add_box(s, (x0 + 0.07, TOP - 0.05, wall + 0.13), (x1 - 0.07, TOP + 0.017, wall + 0.64), "water")
        # Graceful multi-segment brass swan-neck tap with escutcheon collar & aerator nozzle
        cx = 0.5 * (x0 + x1)
        tz = wall + 0.08
        add_lathe(s, cx, tz, [(TOP + 0.01, 0.044), (TOP + 0.035, 0.038), (TOP + 0.08, 0.028)], "brass-warm", sides=12)
        add_tube(
            s,
            [
                (cx, TOP + 0.06, tz),
                (cx, TOP + 0.34, tz),
                (cx, TOP + 0.42, tz + 0.04),
                (cx, TOP + 0.44, tz + 0.11),
                (cx, TOP + 0.40, tz + 0.18),
                (cx, TOP + 0.30, tz + 0.21),
            ],
            0.018,
            "brass",
            sides=10,
        )
        add_lathe(s, cx, tz + 0.21, [(TOP + 0.275, 0.024), (TOP + 0.305, 0.020)], "brass-warm", sides=10)
        # Crosshead H/C brass taps with cream porcelain center caps
        for hx in (cx - 0.16, cx + 0.16):
            add_lathe(s, hx, tz, [(TOP + 0.01, 0.030), (TOP + 0.09, 0.020)], "brass-warm", sides=10)
            add_box(s, (hx - 0.055, TOP + 0.085, tz - 0.011), (hx + 0.055, TOP + 0.105, tz + 0.011), "brass", bevel=0.004)
            add_box(s, (hx - 0.011, TOP + 0.085, tz - 0.045), (hx + 0.011, TOP + 0.105, tz + 0.045), "brass", bevel=0.004)
            add_ellipsoid(s, (hx, TOP + 0.112, tz), (0.015, 0.010, 0.015), "cream", u_segs=8, v_segs=4)
        # Soaking rimmed plates & clusters of soapy cream bubbles
        for ox, r in ((-0.16, 0.135), (0.12, 0.115)):
            add_extrude_z(s, wall + 0.34, wall + 0.362, circle(cx + ox, TOP - 0.005, r), "cream")
            add_extrude_z(s, wall + 0.362, wall + 0.368, circle(cx + ox, TOP - 0.005, r * 0.85), "plate-rim")
        for bx, bz, br in (
            (cx - 0.28, wall + 0.26, 0.042),
            (cx - 0.22, wall + 0.30, 0.032),
            (cx + 0.02, wall + 0.48, 0.038),
            (cx + 0.08, wall + 0.52, 0.028),
            (cx + 0.26, wall + 0.28, 0.035),
        ):
            add_ellipsoid(s, (bx, TOP + 0.022, bz), (br, br * 0.65, br), "cream", u_segs=8, v_segs=5)
        # Sponge & washing-up bottle on the right rim
        add_box(s, (x1 - 0.20, TOP + 0.016, wall + 0.61), (x1 - 0.07, TOP + 0.055, wall + 0.69), "onion", bevel=0.008)
        add_lathe(s, x0 + 0.12, wall + 0.12, [(TOP + 0.016, 0.035), (TOP + 0.14, 0.038), (TOP + 0.17, 0.016), (TOP + 0.19, 0.014)], "plate-rim", sides=10)
        room.hotspot("sink", s.finish("sink"))

    def dish_rack(self) -> None:
        """The dish rack (`hit_dish-rack`) on the counter right of the sink: ribbed stainless drain
        tray, arched steel wire hoops, rimmed plates & saucers standing neatly, and two ceramic
        mugs with curved handles."""
        room, wall = self.room, self.wall
        r = room.body()
        x0, x1 = 2.72, COUNTER_END - 0.06
        z0, z1 = wall + 0.20, wall + 0.58
        # Bevelled drainboard tray with raised drainage ribs
        add_box(r, (x0, TOP, z0), (x1, TOP + 0.032, z1), "steel-light", bevel=0.008)
        for k in range(6):
            rz = z0 + 0.05 + k * (z1 - z0 - 0.10) / 5
            add_box(r, (x0 + 0.04, TOP + 0.030, rz - 0.006), (x1 - 0.04, TOP + 0.040, rz + 0.006), "steel")
        # Arched wire dividers & side rails
        for k in range(6):
            wx = x0 + 0.05 + k * (x1 - x0 - 0.10) / 5
            add_tube(
                r,
                [(wx, TOP + 0.032, z0 + 0.04), (wx, TOP + 0.21, z0 + 0.04), (wx, TOP + 0.23, 0.5 * (z0 + z1)), (wx, TOP + 0.21, z1 - 0.04), (wx, TOP + 0.032, z1 - 0.04)],
                0.006,
                "steel",
                sides=5,
            )
        for wz in (z0 + 0.04, z1 - 0.04):
            add_tube(r, [(x0 + 0.04, TOP + 0.21, wz), (x1 - 0.04, TOP + 0.21, wz)], 0.007, "steel-light", sides=6)
        # Saucers and plates with bevelled turquoise rims & cream centers
        plates = ((2.83, 0.10), (2.94, 0.12))
        for k, (px, pr) in enumerate(plates):
            pz = z0 + 0.11 + 0.065 * (k % 2)
            add_extrude_z(r, pz, pz + 0.018, circle(px, TOP + 0.034 + pr, pr), "porcelain-shade")
            add_extrude_z(r, pz + 0.018, pz + 0.025, circle(px, TOP + 0.034 + pr, pr * 0.88), "plate-rim")
            add_extrude_z(r, pz + 0.025, pz + 0.030, circle(px, TOP + 0.034 + pr, pr * 0.76), "cream")
        # A ceramic mug with a curved C-handle at the end of the rack
        for cx, col in ((x1 - 0.05, "cream"),):
            base_y = TOP + 0.032
            add_lathe(r, cx, wall + 0.39, [(base_y, 0.056), (base_y + 0.115, 0.048)], col, sides=14)
            add_tube(
                r,
                [(cx + 0.048, base_y + 0.025, wall + 0.39), (cx + 0.088, base_y + 0.06, wall + 0.39), (cx + 0.046, base_y + 0.095, wall + 0.39)],
                0.009,
                col,
                sides=6,
            )
        room.hotspot("dish-rack", r.finish("dish-rack"))


main()
