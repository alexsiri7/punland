"""The kitchen of The Three Crows, through the swing door at the end of the bar: where the cat
and the dog will work. Quarry-tiled floor, cream wall tiles under plaster, the swing door back to
the bar on the left (`hit_door`), a shelf of pots and flour sacks, a black iron range with a
stockpot simmering under a copper hood (`hit_stove`), a butcher-block prep counter with a rack of
pans over it, a deep farmhouse sink under a little window on the dusk (`hit_sink`) and a dish
rack of plates drying beside it (`hit_dish-rack`). story/CANON.md (Places): the pub's kitchen.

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
    # Fire, light and the window
    "flame": "#E8B566",
    "flame-hot": "#FFE3A0",
    "window-glow": "#E8B566",
    "bulb": "#FFE3A0",
    "night": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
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

    # --- The shell. ------------------------------------------------------------------------------

    def ground(self) -> None:
        """`floor` round the walkable area, and red quarry tiles over it out past the camera."""
        room, body, wall = self.room, self.body, self.wall
        room.floor([(self.left, wall), (self.right, wall), (self.right, FRONT), (self.left, FRONT)], "grout")
        body.plate([(self.left, 0, FRONT), (self.right, 0, FRONT), (self.right, 0, 2.6), (self.left, 0, 2.6)], "grout", UP)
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
        add_box(body, (self.left, tiled, wall), (self.right, tiled + 0.06, wall + 0.04), "tile-cap", bevel=0.01)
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

    def ceiling(self) -> None:
        """Three dark beams across the room under the ceiling."""
        for z in (self.wall + 0.6, self.wall + 2.4, self.wall + 4.2):
            add_box(self.body, (self.left, CEILING - 0.22, z), (self.right, CEILING, z + 0.24), "beam", bevel=0.01)

    # --- The dressing. ---------------------------------------------------------------------------

    def shelves(self) -> None:
        """An open shelf unit between the door and the range: stacked pots, jars and two sacks
        of flour on the bottom shelf."""
        body, wall = self.body, self.wall
        x0, x1, d = -3.0, -2.05, 0.42
        for px in (x0, x1 - 0.05):
            add_box(body, (px, 0.0, wall + 0.02), (px + 0.05, 2.05, wall + d), "wood-dark", bevel=0.006)
        for sy in (0.12, 0.85, 1.45, 2.0):
            add_box(body, (x0, sy, wall + 0.02), (x1, sy + 0.04, wall + d), "shelf", bevel=0.006)
        # Two flour sacks on the bottom shelf.
        for cx in (-2.78, -2.3):
            add_ellipsoid(body, (cx, 0.4, wall + 0.24), (0.2, 0.26, 0.15), "sack", u_segs=10, v_segs=6)
            add_lathe(body, cx, wall + 0.24, [(0.62, 0.05), (0.7, 0.03), (0.74, 0.06)], "sack", sides=8)
            add_box(body, (cx - 0.08, 0.36, wall + 0.37), (cx + 0.08, 0.46, wall + 0.395), "sack-mark")
        # Stacked steel and copper pots on the middle shelf.
        for cx, r, h, part in ((-2.75, 0.17, 0.22, "steel"), (-2.32, 0.14, 0.2, "copper")):
            add_lathe(body, cx, wall + 0.22, [(0.89, r * 0.95), (0.89 + h, r), (0.89 + h + 0.015, r * 1.04)], part, sides=14)
            add_lathe(body, cx, wall + 0.22, [(0.89 + h + 0.015, r * 0.9), (0.89 + h + 0.05, r * 0.5), (0.89 + h + 0.08, 0.025)], part, sides=14)
        # Jars on the top shelf.
        for k, cx in enumerate((-2.85, -2.65, -2.45, -2.25)):
            hh = 0.24 if k % 2 else 0.18
            add_lathe(body, cx, wall + 0.2, [(1.49, 0.07), (1.49 + hh, 0.075)], "porcelain-shade" if k % 2 else "onion", sides=10)
            add_lathe(body, cx, wall + 0.2, [(1.49 + hh, 0.06), (1.49 + hh + 0.04, 0.06)], "wood-mid", sides=10)

    def prep_counter(self) -> None:
        """The butcher-block prep counter: cupboards under it, a board of carrots and onions, a
        knife and a mixing bowl on it, a shelf of jars over it and a rack of hanging pans."""
        body, wall = self.body, self.wall
        x0, x1, d = -0.05, 1.45, 0.66
        add_box(body, (x0, 0.0, wall + 0.02), (x1, TOP - 0.06, wall + d - 0.03), "wood-dark", bevel=0.01)
        for k in range(2):
            cx0 = x0 + 0.06 + k * (x1 - x0) / 2
            cx1 = cx0 + (x1 - x0) / 2 - 0.1
            add_bevel_rect_z(body, cx0, cx1, 0.14, TOP - 0.14, wall + d - 0.03, wall + d - 0.005, 0.01, "wood-mid")
            add_box(body, (cx1 - 0.1, 0.6, wall + d - 0.01), (cx1 - 0.06, 0.7, wall + d + 0.02), "brass")
        add_box(body, (x0 - 0.03, TOP - 0.06, wall + 0.01), (x1 + 0.03, TOP, wall + d + 0.02), "butcher-block", bevel=0.01)
        for k in range(1, 8):
            sx = x0 + k * (x1 - x0) / 8
            add_box(body, (sx - 0.004, TOP - 0.059, wall + d + 0.018), (sx + 0.004, TOP - 0.001, wall + d + 0.022), "butcher-seam")
        # A chopping board with carrots, an onion and a knife.
        add_box(body, (0.12, TOP, wall + 0.25), (0.72, TOP + 0.03, wall + 0.55), "wood-warm", bevel=0.008)
        for k, (cx, cz) in enumerate(((0.22, 0.36), (0.3, 0.44), (0.42, 0.34))):
            tip = (cx + 0.24, TOP + 0.05, wall + cz + 0.02 * k)
            add_tube(body, [(cx, TOP + 0.055, wall + cz), tip], [0.03, 0.006], "carrot", sides=8)
            add_tube(body, [(cx, TOP + 0.055, wall + cz), (cx - 0.09, TOP + 0.09, wall + cz + 0.02)], [0.012, 0.004], "leaf", sides=5)
        add_ellipsoid(body, (0.6, TOP + 0.08, wall + 0.42), (0.055, 0.05, 0.055), "onion", u_segs=10, v_segs=6)
        add_box(body, (0.32, TOP + 0.03, wall + 0.5), (0.56, TOP + 0.036, wall + 0.53), "steel-light")
        add_box(body, (0.56, TOP + 0.025, wall + 0.5), (0.68, TOP + 0.045, wall + 0.53), "wood-dark", bevel=0.005)
        # A cream mixing bowl.
        add_lathe(body, 1.12, wall + 0.38, [(TOP, 0.07), (TOP + 0.06, 0.15), (TOP + 0.13, 0.19), (TOP + 0.135, 0.2)], "cream", sides=16)
        # The shelf over it: brackets, a plank and jars.
        sy = 1.78
        for bx in (x0 + 0.1, x1 - 0.14):
            add_extrude_x(body, bx, bx + 0.04, [(sy, wall), (sy, wall + 0.28), (sy - 0.2, wall)], "wood-dark")
        add_box(body, (x0, sy, wall), (x1, sy + 0.04, wall + 0.3), "shelf", bevel=0.006)
        for k, cx in enumerate((0.1, 0.3, 0.5, 0.85, 1.05, 1.25)):
            hh = (0.2, 0.15, 0.24, 0.17, 0.21, 0.14)[k]
            tone = ("onion", "porcelain-shade", "carrot", "porcelain", "leaf", "onion")[k]
            add_lathe(body, cx, wall + 0.15, [(sy + 0.04, 0.065), (sy + 0.04 + hh, 0.068)], tone, sides=10)
            add_lathe(body, cx, wall + 0.15, [(sy + 0.04 + hh, 0.055), (sy + 0.08 + hh, 0.055)], "wood-mid" if k % 2 else "brass", sides=10)
        # The pan rack: an iron bar on two chains from the ceiling, three pans hung on hooks.
        ry, rz = 2.48, wall + 0.75
        add_tube(body, [(x0 + 0.05, ry, rz), (x1 - 0.05, ry, rz)], 0.018, "iron", sides=8)
        for cx in (x0 + 0.1, x1 - 0.1):
            add_tube(body, [(cx, ry, rz), (cx, CEILING - 0.2, rz)], 0.008, "iron-mid", sides=5)
        for k, (cx, r, part) in enumerate(((0.2, 0.15, "copper"), (0.7, 0.19, "copper-dark"), (1.18, 0.14, "steel"))):
            top = ry - 0.05 - 0.22
            add_tube(body, [(cx, ry + 0.01, rz), (cx, ry - 0.04, rz + 0.02), (cx, top, rz)], 0.008, "iron-mid", sides=5)
            add_box(body, (cx - 0.018, top - 0.02, rz - 0.01), (cx + 0.018, ry - 0.06, rz + 0.01), "wood-dark")
            cy = top - 0.02 - r
            add_extrude_z(body, rz - 0.03, rz, circle(cx, cy, r), part)
            add_extrude_z(body, rz, rz + 0.008, circle(cx, cy, r * 0.8), "copper" if part != "copper" else "copper-dark")

    def sink_counter(self) -> None:
        """The counter the sink stands in, from the prep counter to past the frame: cupboards,
        a steel top, and a red tea towel on a rail."""
        body, wall = self.body, self.wall
        x0, x1, d = 1.45, self.frame_right + 1.0, 0.66
        add_box(body, (x0, 0.0, wall + 0.02), (x1, TOP - 0.05, wall + d - 0.03), "wood-dark", bevel=0.01)
        doors = [(1.52, 1.62), (2.82, 3.62), (3.66, 4.46), (4.5, 5.3)]
        for cx0, cx1 in doors:
            add_bevel_rect_z(body, cx0, cx1, 0.14, TOP - 0.14, wall + d - 0.03, wall + d - 0.005, 0.01, "wood-mid")
        add_box(body, (x0, TOP - 0.05, wall + 0.01), (x1, TOP, wall + d + 0.02), "steel", bevel=0.008)
        # Tea towel rail with a red towel, on the cupboards right of the sink.
        add_tube(body, [(2.9, 0.78, wall + d + 0.03), (3.5, 0.78, wall + d + 0.03)], 0.012, "brass", sides=6)
        add_box(body, (3.0, 0.42, wall + d + 0.02), (3.32, 0.8, wall + d + 0.05), "towel-red", bevel=0.01)
        add_box(body, (3.0, 0.5, wall + d + 0.05), (3.32, 0.53, wall + d + 0.055), "cream")

    def window(self) -> None:
        """A small four-pane window over the sink, onto the dusk."""
        body, wall = self.body, self.wall
        x0, x1, y0, y1 = 1.75, 2.65, 1.62, 2.55
        add_bevel_rect_z(body, x0 - 0.09, x1 + 0.09, y0 - 0.09, y1 + 0.09, wall - 0.005, wall + 0.06, 0.01, "wood-dark")
        bands = ((y0, y0 + 0.2, "horizon"), (y0 + 0.2, y0 + 0.45, "haze"), (y0 + 0.45, y1, "night"))
        for b0, b1, part in bands:
            add_box(body, (x0, b0, wall + 0.06), (x1, b1, wall + 0.07), part)
        add_box(body, (0.5 * (x0 + x1) - 0.025, y0, wall + 0.07), (0.5 * (x0 + x1) + 0.025, y1, wall + 0.09), "wood-dark")
        add_box(body, (x0, 0.5 * (y0 + y1) - 0.025, wall + 0.07), (x1, 0.5 * (y0 + y1) + 0.025, wall + 0.09), "wood-dark")
        add_box(body, (x0 - 0.14, y0 - 0.12, wall), (x1 + 0.14, y0 - 0.07, wall + 0.16), "wood-mid", bevel=0.008)
        # A pot of herbs on the sill.
        add_lathe(body, 2.42, wall + 0.09, [(y0 - 0.07, 0.05), (y0 + 0.05, 0.065)], "carrot", sides=10)
        for k in range(5):
            a = math.pi * (0.2 + 0.15 * k)
            add_tube(body, [(2.42, y0 + 0.04, wall + 0.09), (2.42 + 0.1 * math.cos(a), y0 + 0.14, wall + 0.1)], [0.012, 0.004], "leaf", sides=5)

    def lamps(self) -> None:
        """Two enamel pendant lamps, over the range and the sink."""
        body, wall = self.body, self.wall
        for cx in (-1.0, 2.2):
            cz = wall + 0.95
            add_tube(body, [(cx, CEILING - 0.22, cz), (cx, 2.72, cz)], 0.008, "iron", sides=5)
            add_lathe(body, cx, cz, [(2.55, 0.24), (2.62, 0.2), (2.7, 0.08), (2.74, 0.03)], "tile-cap", sides=16)
            add_ellipsoid(body, (cx, 2.55, cz), (0.07, 0.06, 0.07), "bulb", u_segs=10, v_segs=5)

    def wall_props(self) -> None:
        """A wall clock over the shelves, and a rail of ladles and spoons over the dish rack."""
        body, wall = self.body, self.wall
        cx, cy = -2.52, 2.55
        add_extrude_z(body, wall, wall + 0.05, circle(cx, cy, 0.24), "wood-dark")
        add_extrude_z(body, wall + 0.05, wall + 0.06, circle(cx, cy, 0.2), "cream")
        for a, length in ((math.radians(60), 0.11), (math.radians(-20), 0.16)):
            add_box(body, (cx, cy - 0.008, wall + 0.06), (cx + length, cy + 0.008, wall + 0.066), "iron", rot_xyz=(0, 0, math.degrees(a)), pivot=(cx, cy, wall + 0.063))
        for k in range(12):
            t = 2 * math.pi * k / 12
            add_box(body, (cx + 0.17 * math.cos(t) - 0.008, cy + 0.17 * math.sin(t) - 0.008, wall + 0.06), (cx + 0.17 * math.cos(t) + 0.008, cy + 0.17 * math.sin(t) + 0.008, wall + 0.065), "iron")
        ry = 2.05
        add_tube(body, [(3.05, ry, wall + 0.06), (4.3, ry, wall + 0.06)], 0.014, "brass", sides=6)
        for k in range(6):
            ux = 3.15 + k * 0.21
            length = 0.34 + 0.06 * (k % 3)
            add_tube(body, [(ux, ry, wall + 0.07), (ux, ry - length, wall + 0.07)], 0.01, "steel" if k % 2 else "wood-mid", sides=5)
            if k % 2:
                add_ellipsoid(body, (ux, ry - length - 0.04, wall + 0.08), (0.05, 0.045, 0.03), "steel", u_segs=8, v_segs=4)
            else:
                add_box(body, (ux - 0.035, ry - length - 0.09, wall + 0.065), (ux + 0.035, ry - length, wall + 0.08), "wood-mid", bevel=0.006)

    def hood(self) -> None:
        """The copper hood over the range, and its flue up to the ceiling."""
        s, wall = self.body, self.wall
        x0, x1 = -1.8, -0.2
        lo, hi = 1.85, 2.5
        cx = 0.5 * (x0 + x1)
        rings = [
            [(x0 - 0.06, lo, wall), (x1 + 0.06, lo, wall), (x1 + 0.06, lo, wall + 0.8), (x0 - 0.06, lo, wall + 0.8)],
            [(x0 - 0.06, lo + 0.08, wall), (x1 + 0.06, lo + 0.08, wall), (x1 + 0.06, lo + 0.08, wall + 0.8), (x0 - 0.06, lo + 0.08, wall + 0.8)],
            [(cx - 0.32, hi, wall), (cx + 0.32, hi, wall), (cx + 0.32, hi, wall + 0.36), (cx - 0.32, hi, wall + 0.36)],
        ]
        add_loft(s, rings, "copper", smooth=False)
        add_box(s, (x0 - 0.08, lo - 0.02, wall + 0.78), (x1 + 0.08, lo + 0.03, wall + 0.83), "brass", bevel=0.008)
        add_box(s, (cx - 0.28, hi, wall), (cx + 0.28, CEILING, wall + 0.32), "copper-dark")
        for k in range(3):
            add_box(s, (cx - 0.3, hi + 0.15 + k * 0.2, wall), (cx + 0.3, hi + 0.18 + k * 0.2, wall + 0.34), "copper")

    # --- The hotspots. ---------------------------------------------------------------------------

    def door(self) -> None:
        """The swing door back to the bar (`hit_door`), the twin of the pub's kitchen door: cream,
        a porthole with the bar's warm light in it, brass push and kick plates."""
        room, wall = self.room, self.wall
        door = room.body()
        x0 = -4.3
        x1, high = x0 + 1.0, 2.15
        for a, b, y0, y1 in ((x0 - 0.1, x0, 0.0, high + 0.1), (x1, x1 + 0.1, 0.0, high + 0.1), (x0 - 0.1, x1 + 0.1, high, high + 0.1)):
            add_bevel_rect_z(door, a, b, y0, y1, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        add_box(door, (x0, 0.0, wall - 0.005), (x1, high, wall + 0.03), "window-glow")
        add_bevel_rect_z(door, x0 + 0.02, x1 - 0.02, 0.02, high - 0.02, wall + 0.03, wall + 0.07, 0.008, "kitchen-door")
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 0.22, 1.05, wall + 0.07, wall + 0.085, 0.008, "kitchen-door-panel")
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 1.88, high - 0.12, wall + 0.07, wall + 0.085, 0.008, "kitchen-door-panel")
        cx, cy = 0.5 * (x0 + x1), 1.48
        add_extrude_z(door, wall + 0.07, wall + 0.095, circle(cx, cy, 0.2), "brass-warm")
        add_extrude_z(door, wall + 0.07, wall + 0.1, circle(cx, cy, 0.165), "window-glow")
        add_extrude_z(
            door,
            wall + 0.1,
            wall + 0.103,
            [(cx - 0.11, cy + 0.02), (cx - 0.07, cy + 0.02), (cx + 0.02, cy + 0.12), (cx - 0.02, cy + 0.12)],
            "cream",
        )
        add_bevel_rect_z(door, x1 - 0.24, x1 - 0.12, 1.0, 1.32, wall + 0.07, wall + 0.082, 0.004, "brass")
        add_bevel_rect_z(door, x0 + 0.06, x1 - 0.06, 0.03, 0.2, wall + 0.07, wall + 0.08, 0.004, "brass-warm")
        # A plaque over it: the way back to the bar.
        py0, py1 = high + 0.16, high + 0.44
        add_bevel_rect_z(door, cx - 0.3, cx + 0.3, py0, py1, wall - 0.005, wall + 0.04, 0.01, "wood-dark")
        add_bevel_rect_z(door, cx - 0.26, cx + 0.26, py0 + 0.04, py1 - 0.04, wall + 0.03, wall + 0.05, 0.006, "fascia")
        plaque = room.sign("bar-sign", "BAR", "sign-gold", 0.15, (cx, 0.5 * (py0 + py1), wall + 0.052), spacing=1.2)
        room.hotspot("door", door.finish("door"), plaque)

    def stove(self) -> None:
        """The black iron range (`hit_stove`): two oven doors with brass rails and knobs, six
        burners, a stockpot simmering at the back with its steam, a saucepan, a frying pan and a
        kettle. The copper hood over it is set dressing (hood()), so the hotspot's middle is on the
        range."""
        room, wall = self.room, self.wall
        s = room.body()
        x0, x1, d = -1.8, -0.2, 0.7
        add_box(s, (x0, 0.06, wall + 0.02), (x1, TOP - 0.06, wall + d), "iron", bevel=0.012)
        add_box(s, (x0 + 0.04, 0.0, wall + 0.06), (x1 - 0.04, 0.08, wall + d - 0.06), "iron-mid")
        add_box(s, (x0 - 0.02, TOP - 0.06, wall + 0.02), (x1 + 0.02, TOP, wall + d + 0.02), "iron-mid", bevel=0.01)
        add_box(s, (x0, TOP, wall + 0.02), (x1, TOP + 0.26, wall + 0.08), "iron-mid", bevel=0.01)
        # Oven doors, each with a little window on the fire, a brass rail and its knobs.
        for k in range(2):
            dx0 = x0 + 0.08 + k * 0.76
            dx1 = dx0 + 0.68
            add_bevel_rect_z(s, dx0, dx1, 0.14, 0.66, wall + d, wall + d + 0.03, 0.012, "iron-light")
            add_bevel_rect_z(s, dx0 + 0.16, dx1 - 0.16, 0.34, 0.54, wall + d + 0.02, wall + d + 0.035, 0.008, "flame")
            add_tube(s, [(dx0 + 0.08, 0.6, wall + d + 0.08), (dx1 - 0.08, 0.6, wall + d + 0.08)], 0.014, "brass", sides=8)
            for hx in (dx0 + 0.08, dx1 - 0.08):
                add_tube(s, [(hx, 0.6, wall + d + 0.02), (hx, 0.6, wall + d + 0.08)], 0.01, "brass", sides=6)
        for k in range(6):
            kx = x0 + 0.17 + k * (x1 - x0 - 0.34) / 5
            add_lathe(s, kx, wall + d + 0.02, [(0.73, 0.035), (0.81, 0.035)], "brass-warm", sides=8, scale_z=0.6)
            add_ellipsoid(s, (kx, 0.77, wall + d + 0.045), (0.032, 0.032, 0.02), "brass", u_segs=8, v_segs=4)
        # Six burners: iron grates with a ring of flame under the pans.
        burners = [(x0 + 0.3 + c * 0.5, wall + 0.24 + r * 0.3) for r in range(2) for c in range(3)]
        for bx, bz in burners:
            add_lathe(s, bx, bz, [(TOP, 0.12), (TOP + 0.02, 0.12)], "iron", sides=12)
            add_lathe(s, bx, bz, [(TOP + 0.02, 0.07), (TOP + 0.035, 0.05)], "flame", sides=12)
        # The stockpot at the back left, its lid ajar, and steam.
        bx, bz = burners[0]
        add_lathe(s, bx, bz, [(TOP + 0.035, 0.17), (TOP + 0.36, 0.18), (TOP + 0.38, 0.19)], "steel", sides=18)
        add_lathe(s, bx, bz, [(TOP + 0.38, 0.17), (TOP + 0.41, 0.12), (TOP + 0.43, 0.03), (TOP + 0.46, 0.03)], "steel-light", sides=18)
        for hx in (bx - 0.2, bx + 0.2):
            add_box(s, (hx - 0.03, TOP + 0.28, bz - 0.02), (hx + 0.03, TOP + 0.31, bz + 0.02), "iron-mid")
        for k, (ox, oy, r) in enumerate(((0.05, 0.56, 0.07), (-0.04, 0.7, 0.06), (0.06, 0.83, 0.05))):
            add_ellipsoid(s, (bx + ox, TOP + oy, bz), (r * 1.3, r, r), "steam", u_segs=8, v_segs=5)
        # A saucepan at the back right, a frying pan at the front, a kettle at the front left.
        bx, bz = burners[2]
        add_lathe(s, bx, bz, [(TOP + 0.035, 0.13), (TOP + 0.18, 0.13)], "copper", sides=16)
        add_tube(s, [(bx + 0.13, TOP + 0.16, bz), (bx + 0.36, TOP + 0.18, bz + 0.05)], 0.016, "wood-dark", sides=6)
        bx, bz = burners[4]
        add_lathe(s, bx, bz, [(TOP + 0.035, 0.14), (TOP + 0.075, 0.16), (TOP + 0.08, 0.16)], "iron-light", sides=16)
        add_lathe(s, bx, bz, [(TOP + 0.06, 0.13), (TOP + 0.062, 0.13)], "onion", sides=16)
        add_tube(s, [(bx + 0.15, TOP + 0.07, bz + 0.05), (bx + 0.42, TOP + 0.12, bz + 0.2)], 0.015, "iron-mid", sides=6)
        bx, bz = burners[3]
        add_lathe(s, bx, bz, [(TOP + 0.035, 0.09), (TOP + 0.12, 0.12), (TOP + 0.2, 0.1), (TOP + 0.24, 0.04), (TOP + 0.27, 0.02)], "tile-cap", sides=14)
        add_tube(s, [(bx + 0.09, TOP + 0.12, bz), (bx + 0.17, TOP + 0.2, bz)], [0.02, 0.012], "tile-cap", sides=6)
        add_tube(s, [(bx - 0.08, TOP + 0.2, bz), (bx, TOP + 0.31, bz), (bx + 0.08, TOP + 0.2, bz)], 0.01, "iron", sides=6)
        room.hotspot("stove", s.finish("stove"))

    def sink(self) -> None:
        """The deep farmhouse sink (`hit_sink`), its apron front proud of the cupboards, water in
        it, and a brass gooseneck tap with two handles."""
        room, wall = self.room, self.wall
        s = room.body()
        x0, x1 = 1.72, 2.68
        add_box(s, (x0, 0.58, wall + 0.06), (x1, TOP + 0.01, wall + 0.71), "porcelain", bevel=0.02)
        add_box(s, (x0 + 0.05, TOP - 0.02, wall + 0.11), (x1 - 0.05, TOP + 0.012, wall + 0.66), "porcelain-shade")
        add_box(s, (x0 + 0.07, TOP - 0.05, wall + 0.13), (x1 - 0.07, TOP + 0.015, wall + 0.64), "water")
        add_box(s, (x0 + 0.06, 0.62, wall + 0.705), (x1 - 0.06, 0.64, wall + 0.715), "porcelain-shade")
        cx = 0.5 * (x0 + x1)
        tz = wall + 0.08
        add_lathe(s, cx, tz, [(TOP, 0.04), (TOP + 0.06, 0.03)], "brass-warm", sides=10)
        add_tube(s, [(cx, TOP + 0.04, tz), (cx, TOP + 0.36, tz), (cx, TOP + 0.42, tz + 0.08), (cx, TOP + 0.36, tz + 0.2), (cx, TOP + 0.28, tz + 0.22)], 0.018, "brass", sides=8)
        for hx in (cx - 0.16, cx + 0.16):
            add_lathe(s, hx, tz, [(TOP, 0.025), (TOP + 0.08, 0.02)], "brass-warm", sides=8)
            add_box(s, (hx - 0.05, TOP + 0.08, tz - 0.012), (hx + 0.05, TOP + 0.1, tz + 0.012), "brass")
        # Two plates soaking, and a sponge on the rim.
        for ox, r in ((-0.15, 0.13), (0.12, 0.11)):
            add_extrude_z(s, wall + 0.35, wall + 0.37, circle(cx + ox, TOP - 0.01, r), "cream")
        add_box(s, (x1 - 0.2, TOP + 0.012, wall + 0.62), (x1 - 0.08, TOP + 0.05, wall + 0.69), "onion", bevel=0.008)
        room.hotspot("sink", s.finish("sink"))

    def dish_rack(self) -> None:
        """The dish rack (`hit_dish-rack`) on the counter right of the sink: a steel wire rack,
        saucers and plates standing in it, two cups upside down."""
        room, wall = self.room, self.wall
        r = room.body()
        x0, x1 = 2.98, 3.95
        z0, z1 = wall + 0.2, wall + 0.58
        add_box(r, (x0, TOP, z0), (x1, TOP + 0.03, z1), "steel-light", bevel=0.006)
        for k in range(9):
            wx = x0 + 0.04 + k * (x1 - x0 - 0.08) / 8
            for wz in (z0 + 0.04, z1 - 0.04):
                add_tube(r, [(wx, TOP + 0.03, wz), (wx, TOP + 0.2, wz)], 0.006, "steel", sides=4)
        for wz in (z0 + 0.04, z1 - 0.04):
            add_tube(r, [(x0 + 0.04, TOP + 0.2, wz), (x1 - 0.04, TOP + 0.2, wz)], 0.006, "steel", sides=4)
        # Saucers and plates, front to back, each a disc with a coloured rim.
        plates = ((3.12, 0.11), (3.3, 0.13), (3.5, 0.15), (3.7, 0.12))
        for k, (px, pr) in enumerate(plates):
            pz = z0 + 0.12 + 0.07 * (k % 2)
            add_extrude_z(r, pz, pz + 0.018, circle(px, TOP + 0.03 + pr, pr), "porcelain-shade")
            add_extrude_z(r, pz + 0.018, pz + 0.024, circle(px, TOP + 0.03 + pr, pr * 0.86), "plate-rim")
            add_extrude_z(r, pz + 0.024, pz + 0.028, circle(px, TOP + 0.03 + pr, pr * 0.78), "cream")
        # Two cups upside down at the right end.
        for cx in (3.84, 4.1):
            add_lathe(r, cx, wall + 0.38, [(TOP + 0.03 if cx < 3.95 else TOP, 0.06), (TOP + 0.13, 0.045)], "cream", sides=12)
        room.hotspot("dish-rack", r.finish("dish-rack"))


main()
