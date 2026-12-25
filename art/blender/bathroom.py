"""The Holding Pen's bathroom: a cramped Victorian pub-basement restroom beneath The Three Crows,
with a sink under a dramatic cracked mirror, the green door back to the stage on the left, vintage
dusk-blue subway tiles, checkered slate floor, exposed basement plumbing, gig flyers, hand-towel
dispenser and pedal bin, and raised-foot pub toilet cubicles with high-level cast-iron cisterns on
the right.

    blender -b --factory-startup --python art/blender/bathroom.py -- \\
        --out frontend/public/models/scenes/bathroom.glb \\
        [--previews docs/screenshots/blender/bathroom]

Built from scratch every run, in glTF axes, metres, placed in the room's scene pixels through
`cam_main` (lib/scene.py).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.preview import SCENE_HEIGHT, SCENE_WIDTH, render
from lib.scene import FRONT, UP, Room

# STYLE.md indie-dusk palette harmonized with The Three Crows (pub.py / opening.py).
COLOURS = {
    # Checkered Victorian bathroom floor tiles & mat
    "tile-floor-dark": "#363742",
    "tile-floor-light": "#474654",
    "tile-floor-grout": "#282932",
    "tile-floor-border": "#2F4A36",
    "tile-floor-cream": "#8E879C",
    "mat-base": "#26272E",
    "mat-inset": "#4A5A60",
    "mat-coir": "#6E5844",
    "mat-stripe": "#C99A54",
    # Lower wall subway tiles & ceramic trim
    "tile-blue": "#2E3A52",
    "tile-blue-alt": "#354460",
    "tile-blue-dark": "#253046",
    "tile-grout": "#1E2636",
    "tile-teal": "#5FA39A",
    "tile-cream": "#D9CDB4",
    "dado-cap": "#1E2534",
    "skirting": "#24222A",
    # Upper basement plaster, exposed brick patches & ceiling
    "plaster": "#625650",
    "plaster-alt": "#5B504A",
    "plaster-damp": "#4E4648",
    "brick": "#6E4038",
    "brick-dark": "#5A332D",
    "mortar": "#473732",
    "ceiling": "#24222A",
    "beam": "#2A1C1A",
    "beam-mid": "#3C2B24",
    # Exit door back to The Holding Pen stage (hit_door)
    "door-frame": "#2A1C1A",
    "green-door": "#2F4A36",
    "door-panel": "#22362C",
    "door-trim": "#3E5E44",
    "stage-glow": "#E8B566",
    "stage-glow-bright": "#FFE3A0",
    # Cracked mirror (hit_mirror)
    "wood-dark": "#33251D",
    "wood-mid": "#4A3A30",
    "wood-warm": "#6E4628",
    "mirror-base": "#56687E",
    "mirror-light": "#768CA2",
    "mirror-bright": "#9EB3C7",
    "mirror-bevel": "#889EB3",
    "mirror-dark": "#3E4D61",
    "mirror-crack": "#16181E",
    "mirror-backing": "#2A1C1A",
    # Porcelain sink, plumbing & metals
    "porcelain": "#E4DDD0",
    "porcelain-shade": "#CFC6B6",
    "porcelain-deep": "#AAA092",
    "water-pool": "#4E787A",
    "water-tint": "#5FA39A",
    "tap-hot": "#C8483B",
    "brass": "#C9A86A",
    "brass-warm": "#C99A54",
    "copper": "#B8744E",
    "copper-dark": "#8C5438",
    "iron": "#26272E",
    "iron-mid": "#3E414D",
    "iron-light": "#505463",
    "chrome": "#8E8B98",
    "chrome-light": "#B6B2BE",
    "soap-coral": "#C98A6C",
    "soap-teal": "#5FA39A",
    # Lighting & high basement cellar window
    "bulb": "#FFE3A0",
    "lamp-glow": "#E8B566",
    "dusk-sky": "#2E3A52",
    "haze": "#6E6478",
    "skyline-far": "#4A4A5E",
    # Toilet cubicles (warm dark Victorian pub oak, distinct from green exit door), posters, signage & towels
    "stall-wood": "#4E3A2E",
    "stall-panel": "#382820",
    "stall-trim": "#634A3B",
    "stall-rail": "#2B1E17",
    "paper": "#D9CDB4",
    "cream": "#EDE7DC",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "poster-teal": "#5FA39A",
    "sign-gold": "#E3C58A",
    "fascia": "#1A2822",
    "bin-green": "#394B40",
    "bin-lid": "#4B6053",
    "tape": "#D9BE84",
    "plunger-rubber": "#A83B32",
    "plunger-wood": "#9B7349",
}

#: Left extent cleanly past left frame edge, and right corner return wall X (metres, outside walkable X=4.23).
LEFT_PX = -95
RIGHT_CORNER_X = 4.78
#: Back wall height to ceiling beam (clean headroom above window, vanity light and cisterns).
CEIL_ROW = 12


# ---------------------------------------------------------------------------
# Sculpted BMesh builders writing directly into lib.build.Body (glTF axes)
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
# ---------------------------------------------------------------------------


def _set_tree_hidden(node_name: str, hidden: bool) -> None:
    root = bpy.data.objects.get(node_name)
    if root is None:
        return
    for obj in (root, *root.children_recursive):
        obj.hide_render = hidden


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("bathroom", COLOURS)
    bath = Bathroom(room)
    bath.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        out_dir = os.path.abspath(args.previews)
        # Render default scene & close-up with the shut OUT OF ORDER stall shown
        _set_tree_hidden("hit_last-stall", False)
        _set_tree_hidden("hit_last-stall-open", True)
        room.previews(out_dir)
        stall_cam = room.shot(
            "stall-closeup",
            Vector((2.85, 1.38, -0.15)),
            Vector((4.05, 1.12, -2.50)),
            42.0,
        )
        render(os.path.join(out_dir, "stall-shut-closeup.png"), stall_cam, SCENE_WIDTH, SCENE_HEIGHT)
        # Swap to the swung-open empty stall and render both main view & close-up
        _set_tree_hidden("hit_last-stall", True)
        _set_tree_hidden("hit_last-stall-open", False)
        cam_main = bpy.data.objects["cam_main"]
        render(os.path.join(out_dir, "scene-open.png"), cam_main, SCENE_WIDTH, SCENE_HEIGHT)
        render(os.path.join(out_dir, "stall-open-closeup.png"), stall_cam, SCENE_WIDTH, SCENE_HEIGHT)


class Bathroom:
    """The Holding Pen's basement bathroom: tiled architectural shell with right return corner,
    checkered slate floor, green exit door (`hit_door`), hero cracked mirror (`hit_mirror`) with
    overhead brass twin-globe vanity lamp, sculpted Victorian porcelain console washbasin with
    exposed brass/copper plumbing, high frosted cellar window, posters, towel dispenser & pedal
    wastebin, enamel 'WASH YOUR PAWS' sign, and twin raised-foot Victorian toilet cubicles with
    high-level cast-iron flush cisterns."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: Back wall face where the floor meets it (matching placeholder row 480).
        self.wall = self.lens.depth_at(480)
        self.wall_left = self.wx(LEFT_PX)
        #: Closed-set left wall, far enough left that the upper-left key light clears cam_main.
        self.shell_left = min(self.wall_left, room.sides(self.wall)[0] - 0.6)
        self.wall_right = RIGHT_CORNER_X
        self.ceil_y = self.y(CEIL_ROW)
        self.dado_y = self.y(360)
        #: Exact placeholder door X/Y bounds: rect(60, 150, 160, 330) -> (60..220, 150..480).
        self.door_x0 = self.wx(60)
        self.door_x1 = self.wx(220)
        self.door_y1 = self.y(150)
        #: Exact placeholder mirror X/Y bounds: rect(620, 140, 180, 220) -> (620..800, 140..360).
        self.mir_x0 = self.wx(620)
        self.mir_x1 = self.wx(800)
        self.mir_y0 = self.y(360)
        self.mir_y1 = self.y(140)
        self.body = room.body()

    def y(self, row: float) -> float:
        return self.lens.at(640, row, self.wall).y

    def wx(self, px: float) -> float:
        return self.lens.at(px, 320, self.wall).x

    def _part_mesh(self, name: str, builder, *, hotspot: str | None = None) -> None:
        prev = self.body
        self.body = self.room.body()
        builder()
        obj = self.body.finish(name)
        if hotspot:
            self.room.hotspot(hotspot, obj, strict=False)
        self.body = prev

    def build_all(self) -> None:
        self.ground()
        self.walls()
        self.ceiling()
        self.body.finish("bathroom-shell")

        self.door()
        self.mirror()

        self._part_mesh("vanity-light", self.vanity_light)
        self._part_mesh("sink-console", self.sink_console, hotspot="sink")
        self._part_mesh("cellar-window", self.cellar_window)
        self._part_mesh("plumbing-runs", self.plumbing_runs)
        self._part_mesh("posters", self.posters, hotspot="posters")
        self._part_mesh("radiator", self.radiator)
        self._part_mesh("towel-dispenser", self.towel_dispenser)
        self._part_mesh("bin", self.wastebin, hotspot="bin")
        self._part_mesh("towel-and-sign", self.towel_and_sign)
        self._part_mesh("cubicles", self.cubicles, hotspot="cubicles")
        self.last_stall()

    # --- Floor: contract floor plate + checkered Victorian tile grid + bathmat & floor drain. ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Trim contract floor cleanly to the room diorama bounds (holds walkable [-4.09..+4.23] with >0.8 m margin!)
        fx_min, fx_max = self.wall_left - 0.10, self.wall_right + 0.26
        fz = room.front
        room.floor([(fx_min, wall), (fx_max, wall), (fx_max, FRONT), (fx_min, FRONT)], "tile-floor-grout")
        body.plate([(self.shell_left, 0, FRONT), (fx_max, 0, FRONT), (fx_max, 0, fz), (self.shell_left, 0, fz)], "tile-floor-grout", UP)
        body.plate([(self.shell_left, 0, wall), (fx_min, 0, wall), (fx_min, 0, FRONT), (self.shell_left, 0, FRONT)], "tile-floor-grout", UP)

        # Checkered Victorian slate & stone tiles across the visible room floor (clipped to wall bounds)
        tile = 0.44
        grout = 0.012
        x_start = self.wall_left
        x_max = self.wall_right + 0.02
        z = wall + 0.01
        row = 0
        while z < 2.6:
            z1 = min(2.6, z + tile)
            x = x_start
            col = 0
            while x < x_max - 0.02:
                x1 = min(x_max, x + tile)
                if x1 - x > 2 * grout and z1 - z > 2 * grout:
                    tone = "tile-floor-light" if (row + col) % 2 == 0 else "tile-floor-dark"
                    is_right_edge = x1 >= x_max - 0.06
                    if row == 0 or is_right_edge:
                        tone = "tile-floor-border" if (row + col) % 2 == 0 else "tile-floor-dark"
                    body.plate(
                        [
                            (x + grout, 0.0018, z + grout),
                            (x1 - grout, 0.0018, z + grout),
                            (x1 - grout, 0.0018, z1 - grout),
                            (x + grout, 0.0018, z1 - grout),
                        ],
                        tone,
                        UP,
                    )
                x = x1
                col += 1
            z = z1
            row += 1
        # Carry checkered floor behind cam_main & out to shell_left for reverse view & mirror reflection
        big = 0.88
        for z_a, z_b, x_a, x_b in (
            (wall + 0.01, 2.6, self.shell_left, self.wall_left),
            (2.6, fz, self.shell_left, x_max),
        ):
            z_ext = z_a
            r_ext = 0
            while z_ext < z_b - 0.02:
                z1 = min(z_b, z_ext + big)
                x_ext = x_a
                c_ext = 0
                while x_ext < x_b - 0.02:
                    x1 = min(x_b, x_ext + big)
                    tone = "tile-floor-light" if (r_ext + c_ext) % 2 == 0 else "tile-floor-dark"
                    body.plate(
                        [
                            (x_ext + grout, 0.0018, z_ext + grout),
                            (x1 - grout, 0.0018, z_ext + grout),
                            (x1 - grout, 0.0018, z1 - grout),
                            (x_ext + grout, 0.0018, z1 - grout),
                        ],
                        tone,
                        UP,
                    )
                    x_ext = x1
                    c_ext += 1
                z_ext = z1
                r_ext += 1

        # Brass doorway threshold plate + woven coir mat inside the exit door
        add_extrude_x(
            body,
            self.door_x0 + 0.04,
            self.door_x1 - 0.04,
            [(0.0, wall + 0.005), (0.010, wall + 0.025), (0.012, wall + 0.075), (0.0, wall + 0.095)],
            "brass",
            smooth=True,
        )
        add_box(body, (self.door_x0 + 0.05, 0.0, wall + 0.10), (self.door_x1 - 0.05, 0.012, wall + 0.58), "mat-base", bevel=0.005)
        add_box(body, (self.door_x0 + 0.11, 0.006, wall + 0.15), (self.door_x1 - 0.11, 0.016, wall + 0.53), "mat-coir", bevel=0.004)
        for k in range(4):
            rz = wall + 0.21 + k * 0.088
            body.plate(
                [
                    (self.door_x0 + 0.15, 0.017, rz - 0.006),
                    (self.door_x1 - 0.15, 0.017, rz - 0.006),
                    (self.door_x1 - 0.15, 0.017, rz + 0.006),
                    (self.door_x0 + 0.15, 0.017, rz + 0.006),
                ],
                "wood-mid",
                UP,
            )

        # Low-profile woven rubber-edged bathmat in front of the washbasin (behind walk line Z=-2.06)
        sink_cx = 0.5 * (self.mir_x0 + self.mir_x1)
        mx0, mx1 = sink_cx - 0.72, sink_cx + 0.72
        mz0, mz1 = wall + 0.66, wall + 1.24
        add_box(body, (mx0, 0.0, mz0), (mx1, 0.011, mz1), "mat-base", bevel=0.005)
        add_box(body, (mx0 + 0.055, 0.005, mz0 + 0.055), (mx1 - 0.055, 0.015, mz1 - 0.055), "mat-inset", bevel=0.003)
        for dy_s in (0.13, -0.13):
            cz_s = 0.5 * (mz0 + mz1) + dy_s
            body.plate(
                [
                    (mx0 + 0.09, 0.016, cz_s - 0.015),
                    (mx1 - 0.09, 0.016, cz_s - 0.015),
                    (mx1 - 0.09, 0.016, cz_s + 0.015),
                    (mx0 + 0.09, 0.016, cz_s + 0.015),
                ],
                "mat-stripe",
                UP,
            )
        # Smooth solid cream woven end-hem bands along left & right edges (no jagged pixel-fringe aliasing!)
        for hx0, hx1 in ((mx0 + 0.055, mx0 + 0.105), (mx1 - 0.105, mx1 - 0.055)):
            body.plate(
                [(hx0, 0.016, mz0 + 0.06), (hx1, 0.016, mz0 + 0.06),
                 (hx1, 0.016, mz1 - 0.06), (hx0, 0.016, mz1 - 0.06)],
                "paper",
                UP,
            )
        for k in range(3):
            cz_r = 0.5 * (mz0 + mz1) + (k - 1) * 0.055
            body.plate(
                [
                    (mx0 + 0.14, 0.016, cz_r - 0.006),
                    (mx1 - 0.14, 0.016, cz_r - 0.006),
                    (mx1 - 0.14, 0.016, cz_r + 0.006),
                    (mx0 + 0.14, 0.016, cz_r + 0.006),
                ],
                "tile-blue",
                UP,
            )

        # Recessed brass circular floor drain grate between sink & cubicles
        dx_gr, dz_gr = 1.88, wall + 0.88
        add_lathe(body, dx_gr, dz_gr, [(0.001, 0.115), (0.008, 0.110)], "brass-warm", sides=14, smooth=False)
        add_lathe(body, dx_gr, dz_gr, [(0.0085, 0.088), (0.009, 0.088)], "iron", sides=14, smooth=False)
        for k in range(-2, 3):
            ox = k * 0.032
            span = math.sqrt(max(0.0001, 0.082**2 - ox**2))
            body.plate(
                [
                    (dx_gr + ox - 0.007, 0.010, dz_gr - span),
                    (dx_gr + ox + 0.007, 0.010, dz_gr - span),
                    (dx_gr + ox + 0.007, 0.010, dz_gr + span),
                    (dx_gr + ox - 0.007, 0.010, dz_gr + span),
                ],
                "brass",
                UP,
            )

    # --- Walls: weathered basement plaster upper + bevelled dusk-blue subway tiles lower + right corner. ---

    def walls(self) -> None:
        body, wall = self.body, self.wall
        wl, wr = self.wall_left, self.wall_right
        top = self.ceil_y + 0.15
        dado = self.dado_y

        # Solid back wall backing slab (leaving open hole for the high cellar window at x=332..512, y=64..144)
        win_x0, win_x1 = self.wx(332), self.wx(512)
        win_y1, win_y0 = self.y(64), self.y(144)
        for x0, x1, y0, y1 in (
            (self.shell_left, win_x0, 0.0, top),
            (win_x1, wr + 0.25, 0.0, top),
            (win_x0, win_x1, win_y1, top),
            (win_x0, win_x1, 0.0, win_y0),
        ):
            add_box(body, (x0, y0, wall - 0.28), (x1, y1, wall), "plaster")

        # Subtle architectural plaster bay pilasters aligning directly under ceiling corbels (pub.py / music-shop.py style!)
        # Divides the bathroom cleanly into 4 cohesive architectural bays: Exit | Posters & Bin | Hero Mirror & Sink | Cubicles
        bay_xs = (self.wx(14), self.wx(254), self.wx(592), self.wx(928), self.wall_right - 0.04)
        for idx_p, px in enumerate(bay_xs):
            pw = 0.058 if idx_p not in (0, 4) else 0.082
            # Plinth base resting cleanly on dado cap (full-height on far left/right corners)
            p_y0 = 0.0 if idx_p == 0 else dado + 0.030
            add_bevel_rect_z(body, px - pw, px + pw, p_y0, top - 0.20, wall - 0.01, wall + 0.048, 0.009, "wood-dark")
            # Subtle twin carved vertical flutes down interior pilasters
            if idx_p in (1, 2, 3):
                add_box(body, (px - 0.016, p_y0 + 0.10, wall + 0.044), (px + 0.016, top - 0.44, wall + 0.055), "beam", bevel=0.003)
                # Moulded collar block just above dado rail
                add_bevel_rect_z(body, px - pw * 1.24, px + pw * 1.24, dado + 0.026, dado + 0.125, wall - 0.01, wall + 0.068, 0.009, "wood-mid")

        # Subtle aged vertical plaster tone striping inside each bay (gives crisp flat-poster richness without blocky patches!)
        for bx0, bx1 in zip(bay_xs, bay_xs[1:], strict=False):
            bw = bx1 - bx0
            stripe_w = bw / 5.0
            for k in (1, 3):
                sx0 = bx0 + k * stripe_w
                sx1 = sx0 + stripe_w
                # Skip right across the cellar window aperture
                if sx0 < win_x1 and sx1 > win_x0:
                    add_box(body, (sx0, dado + 0.02, wall - 0.002), (sx1, win_y0 - 0.02, wall + 0.003), "plaster-alt")
                else:
                    add_box(body, (sx0, dado + 0.02, wall - 0.002), (sx1, top - 0.22, wall + 0.003), "plaster-alt")

        # Lower subway-tile wainscoting (broken cleanly by exit door x=60..220)
        tile_w, tile_h = 0.24, 0.12
        grout = 0.008
        skirting_h = 0.125
        border_h = 0.085
        tile_top = dado - border_h - 0.035

        for span_x0, span_x1 in ((wl, self.door_x0 - 0.01), (self.door_x1 + 0.01, wr)):
            # Dark grout backing panel
            add_box(body, (span_x0, 0.0, wall - 0.004), (span_x1, dado, wall + 0.022), "tile-grout")

            # Stepped ceramic cove skirting board along floor
            skirt_prof = [
                (0.0, wall),
                (0.0, wall + 0.056),
                (skirting_h * 0.65, wall + 0.056),
                (skirting_h * 0.88, wall + 0.044),
                (skirting_h, wall + 0.024),
                (skirting_h, wall),
            ]
            add_extrude_x(body, span_x0, span_x1, skirt_prof, "skirting", smooth=False)

            # Running-bond bevelled dusk-blue subway tiles
            ty = skirting_h + grout
            t_row = 0
            while ty < tile_top - 0.02:
                ty1 = min(tile_top, ty + tile_h - grout)
                offset = 0.5 * tile_w if t_row % 2 == 1 else 0.0
                tx = span_x0 - offset
                t_col = 0
                while tx < span_x1 - 0.01:
                    tx0 = max(span_x0 + grout * 0.5, tx + grout * 0.5)
                    tx1 = min(span_x1 - grout * 0.5, tx + tile_w - grout * 0.5)
                    if tx1 - tx0 > 0.025 and ty1 - ty > 0.025:
                        hsh = (t_row * 7 + t_col * 13) % 7
                        tone = "tile-blue-alt" if hsh in (1, 5) else ("tile-blue-dark" if hsh == 3 else "tile-blue")
                        add_bevel_rect_z(body, tx0, tx1, ty, ty1, wall + 0.018, wall + 0.036, 0.007, tone)
                    tx += tile_w
                    t_col += 1
                ty += tile_h
                t_row += 1

            # Victorian spray-teal & cream accent border tile band right under dado rail
            by0 = tile_top + 0.006
            by1 = by0 + border_h
            # Cream lower pinstripe
            add_box(body, (span_x0, by0, wall + 0.022), (span_x1, by0 + 0.018, wall + 0.038), "tile-cream")
            # Alternating spray-teal & dark slate diamond-accent tiles
            tx = span_x0
            idx = 0
            step = 0.14
            while tx < span_x1 - 0.01:
                tx1 = min(span_x1 - 0.004, tx + step - 0.008)
                if tx1 - tx > 0.02:
                    tone = "tile-teal" if idx % 2 == 0 else "tile-blue-alt"
                    add_bevel_rect_z(body, tx + 0.004, tx1, by0 + 0.022, by1 - 0.018, wall + 0.020, wall + 0.039, 0.006, tone)
                tx += step
                idx += 1
            # Cream upper pinstripe
            add_box(body, (span_x0, by1 - 0.016, wall + 0.022), (span_x1, by1, wall + 0.038), "tile-cream")

            # Contoured dark glazed bullnose ceramic dado rail capping the tiles
            dado_prof = [
                (dado - 0.038, wall),
                (dado - 0.038, wall + 0.044),
                (dado - 0.018, wall + 0.064),
                (dado + 0.008, wall + 0.068),
                (dado + 0.030, wall + 0.056),
                (dado + 0.042, wall + 0.030),
                (dado + 0.042, wall),
            ]
            add_extrude_x(body, span_x0, span_x1, dado_prof, "dado-cap", smooth=True)

        # Right return wall at X = RIGHT_CORNER_X coming all the way forward to room.front (closed set!)
        fz = self.room.front
        z_ret_front = 1.8
        add_box(body, (wr, 0.0, wall - 0.28), (wr + 0.26, top, fz + 0.26), "plaster-alt")
        # Return wall tiled lower section + dado cap + skirting (detailed near cubicles, clean continuous beyond)
        add_box(body, (wr - 0.026, 0.0, wall), (wr + 0.002, dado, fz), "tile-grout")
        add_box(body, (wr - 0.052, 0.0, wall), (wr + 0.002, skirting_h, fz), "skirting", bevel=0.008)
        # Bevelled tiles along return wall near cubicles
        tz = wall + 0.04
        r_col = 0
        while tz < z_ret_front - 0.04:
            tz1 = min(z_ret_front - 0.02, tz + 0.28 - 0.01)
            ty = skirting_h + 0.01
            r_row = 0
            while ty < tile_top - 0.02:
                ty1 = min(tile_top, ty + tile_h - 0.01)
                tone = "tile-blue-alt" if (r_row + r_col) % 3 == 0 else "tile-blue"
                add_box(body, (wr - 0.036, ty, tz), (wr - 0.014, ty1, tz1), tone, bevel=0.005)
                ty += tile_h
                r_row += 1
            tz += 0.28
            r_col += 1
        # Continuous blue tile band on the off-camera stretch of the right wall
        add_box(body, (wr - 0.032, skirting_h, z_ret_front), (wr - 0.014, tile_top, fz), "tile-blue")
        # Return wall teal border + cream pinstripes + dado bullnose all the way to front wall
        add_box(body, (wr - 0.038, tile_top + 0.006, wall), (wr - 0.014, tile_top + 0.024, fz), "tile-cream")
        add_box(body, (wr - 0.040, tile_top + 0.026, wall), (wr - 0.014, tile_top + 0.072, fz), "tile-teal")
        add_box(body, (wr - 0.038, tile_top + 0.074, wall), (wr - 0.014, tile_top + 0.090, fz), "tile-cream")
        add_box(body, (wr - 0.064, dado - 0.032, wall), (wr + 0.002, dado + 0.036, fz), "dado-cap", bevel=0.012, smooth=True)

        # Left return wall at shell_left (closes the set for reverse.png and mirror reflections)
        sl = self.shell_left
        add_box(body, (sl - 0.26, 0.0, wall - 0.28), (sl, top, fz + 0.26), "plaster-alt")
        add_box(body, (sl, 0.0, wall), (sl + 0.026, dado, fz), "tile-blue")
        add_box(body, (sl, 0.0, wall), (sl + 0.052, skirting_h, fz), "skirting")
        add_box(body, (sl, tile_top + 0.006, wall), (sl + 0.034, tile_top + 0.024, fz), "tile-cream")
        add_box(body, (sl, tile_top + 0.026, wall), (sl + 0.036, tile_top + 0.072, fz), "tile-teal")
        add_box(body, (sl, tile_top + 0.074, wall), (sl + 0.034, tile_top + 0.090, fz), "tile-cream")
        add_box(body, (sl, dado - 0.032, wall), (sl + 0.060, dado + 0.036, fz), "dado-cap")
        # Back-wall tile continuation from shell_left to wall_left
        if wl > sl + 0.05:
            add_box(body, (sl, 0.0, wall), (wl, dado, wall + 0.024), "tile-blue")
            add_box(body, (sl, 0.0, wall), (wl, skirting_h, wall + 0.048), "skirting")
            add_box(body, (sl, tile_top + 0.026, wall), (wl, tile_top + 0.072, wall + 0.034), "tile-teal")
            add_box(body, (sl, dado - 0.032, wall), (wl, dado + 0.036, wall + 0.056), "dado-cap")

        # Front wall behind cam_main (facing -Z): seen in reverse.png AND reflected in mirror_glass!
        add_box(body, (sl - 0.26, 0.0, fz), (wr + 0.26, top, fz + 0.26), "plaster")
        # Aged vertical plaster striping & dark timber pilasters matching back wall
        for fx_p in (-4.4, -1.6, 1.4, 4.2):
            add_box(body, (fx_p - 0.06, dado + 0.03, fz - 0.048), (fx_p + 0.06, top - 0.20, fz), "wood-dark", bevel=0.008)
            add_box(body, (fx_p - 0.48, dado + 0.02, fz - 0.005), (fx_p - 0.08, top - 0.22, fz), "plaster-alt")
        # Matching tiled lower wall, skirting, teal/cream border & bullnose dado rail across front wall
        add_box(body, (sl, 0.0, fz - 0.022), (wr, dado, fz), "tile-grout")
        add_box(body, (sl, 0.0, fz - 0.052), (wr, skirting_h, fz), "skirting", bevel=0.008)
        # Running-bond tile bands along the front wall (visible in mirror reflection & reverse.png)
        ft_w = 0.42
        fy = skirting_h + 0.01
        f_row = 0
        while fy < tile_top - 0.02:
            fy1 = min(tile_top, fy + tile_h - 0.008)
            fx = sl + (0.21 if f_row % 2 else 0.0)
            f_col = 0
            while fx < wr - 0.02:
                fx1 = min(wr - 0.01, fx + ft_w - 0.01)
                if fx1 - fx > 0.04:
                    tone = "tile-blue-alt" if (f_row * 5 + f_col * 3) % 4 == 0 else "tile-blue"
                    add_box(body, (fx, fy, fz - 0.034), (fx1, fy1, fz - 0.016), tone)
                fx += ft_w
                f_col += 1
            fy += tile_h
            f_row += 1
        add_box(body, (sl, tile_top + 0.006, fz - 0.036), (wr, tile_top + 0.024, fz - 0.014), "tile-cream")
        add_box(body, (sl, tile_top + 0.026, fz - 0.038), (wr, tile_top + 0.072, fz - 0.014), "tile-teal")
        add_box(body, (sl, tile_top + 0.074, fz - 0.036), (wr, tile_top + 0.090, fz - 0.014), "tile-cream")
        add_box(body, (sl, dado - 0.032, fz - 0.062), (wr, dado + 0.036, fz), "dado-cap", bevel=0.010)
        # Overhead copper pipe & ceiling cornice beam along the front wall
        add_box(body, (sl, top - 0.22, fz - 0.18), (wr, top, fz), "beam", bevel=0.010)
        add_tube(body, [(sl + 0.1, top - 0.34, fz - 0.06), (wr - 0.1, top - 0.34, fz - 0.06)], 0.024, "copper", sides=8)
        for bx in (-3.6, -1.2, 1.2, 3.6):
            add_box(body, (bx - 0.03, top - 0.37, fz - 0.09), (bx + 0.03, top - 0.31, fz), "brass-warm")
        # Front-wall dressing (visible in reverse.png AND reflected behind Paws in mirror_glass!):
        # 1. Framed vintage gig poster left of centre
        add_box(body, (-3.15, 1.48, fz - 0.048), (-2.25, 2.52, fz), "wood-dark", bevel=0.008)
        add_box(body, (-3.07, 1.56, fz - 0.056), (-2.33, 2.44, fz - 0.036), "paper")
        add_box(body, (-3.03, 2.18, fz - 0.062), (-2.37, 2.40, fz - 0.048), "poster-red")
        add_box(body, (-3.03, 1.72, fz - 0.062), (-2.37, 2.12, fz - 0.048), "poster-violet")
        add_box(body, (-2.88, 1.80, fz - 0.068), (-2.52, 2.04, fz - 0.056), "fascia")
        add_box(body, (-2.98, 1.61, fz - 0.062), (-2.42, 1.67, fz - 0.048), "fascia")
        # 2. Central wall-mounted vintage hand-dryer & enamel notice plaque directly opposite the mirror
        add_box(body, (-0.38, 1.46, fz - 0.19), (0.38, 2.02, fz), "porcelain", bevel=0.018)
        add_box(body, (-0.28, 1.54, fz - 0.205), (0.28, 1.66, fz - 0.175), "chrome", bevel=0.006)
        add_box(body, (-0.18, 1.78, fz - 0.208), (0.18, 1.90, fz - 0.175), "iron-mid", bevel=0.005)
        add_box(body, (0.68, 1.62, fz - 0.042), (1.36, 2.18, fz), "fascia", bevel=0.006)
        add_box(body, (0.72, 1.66, fz - 0.048), (1.32, 2.14, fz - 0.032), "sign-gold")
        add_box(body, (0.76, 1.70, fz - 0.054), (1.28, 2.10, fz - 0.042), "fascia")
        add_box(body, (0.84, 1.94, fz - 0.060), (1.20, 2.01, fz - 0.048), "sign-gold")
        add_box(body, (0.88, 1.80, fz - 0.060), (1.16, 1.86, fz - 0.048), "paper")
        # 3. Brass coat-hook rail & second gig flyer right of centre
        add_box(body, (1.88, 1.62, fz - 0.048), (3.42, 1.80, fz), "wood-dark", bevel=0.008)
        for hx in (2.10, 2.50, 2.90, 3.30):
            add_box(body, (hx - 0.025, 1.66, fz - 0.064), (hx + 0.025, 1.76, fz - 0.042), "brass-warm")
            add_tube(body, [(hx, 1.71, fz - 0.062), (hx, 1.68, fz - 0.115), (hx, 1.75, fz - 0.135)], 0.009, "brass", sides=6)
        add_box(body, (2.25, 1.96, fz - 0.032), (2.95, 2.66, fz), "paper", bevel=0.004)
        add_box(body, (2.31, 2.42, fz - 0.038), (2.89, 2.60, fz - 0.024), "poster-teal")
        add_box(body, (2.38, 2.26, fz - 0.038), (2.82, 2.32, fz - 0.024), "poster-red")
        add_box(body, (2.38, 2.12, fz - 0.038), (2.82, 2.18, fz - 0.024), "fascia")
        # 4. Warm vanity-style bulkhead wall light centered high on the front wall (gives warm reflection!)
        add_box(body, (-0.36, 2.46, fz - 0.05), (0.36, 2.62, fz), "brass-warm", bevel=0.008)
        add_box(body, (-0.28, 2.49, fz - 0.12), (0.28, 2.59, fz - 0.04), "bulb", bevel=0.012)

        # Dark timber corner framing pilaster already placed via bay_xs[0] above.

    # --- Ceiling: single-sided downward basement ceiling + wall plate beam + corbelled joists. ---

    def ceiling(self) -> None:
        body, wall, top = self.body, self.wall, self.ceil_y
        wl, wr, sl, fz = self.wall_left, self.wall_right, self.shell_left, self.room.front
        # Single-sided downward-facing ceiling plane across the whole closed shell
        body.plate([(sl, top, wall), (wr + 0.25, top, wall), (wr + 0.25, top, fz + 0.25), (sl, top, fz + 0.25)], "ceiling", (0, -1, 0))

        # Heavy chamfered dark timber wall-plate beam across the back wall top
        beam_prof = [
            (top - 0.20, wall),
            (top - 0.20, wall + 0.16),
            (top - 0.16, wall + 0.20),
            (top, wall + 0.20),
            (top, wall),
        ]
        add_extrude_x(body, wl, wr + 0.04, beam_prof, "beam", smooth=False)
        add_box(body, (wl, top - 0.235, wall - 0.005), (wr + 0.02, top - 0.195, wall + 0.11), "beam-mid", bevel=0.007)

        # Sculpted timber wall corbels & stub joists aligned directly atop the 5 bay pilasters
        # Compact stout pub corbels tucked cleanly ABOVE the horizontal copper pipes (zero pipe intersections!)
        for jx in (self.wx(14), self.wx(254), self.wx(592), self.wx(928), self.wall_right - 0.08):
            add_box(body, (jx - 0.084, top - 0.20, wall), (jx + 0.084, top + 0.01, wall + 1.15), "beam", bevel=0.012)
            corb = [
                (top - 0.27, wall),
                (top - 0.27, wall + 0.055),
                (top - 0.23, wall + 0.145),
                (top - 0.19, wall + 0.22),
                (top - 0.19, wall),
            ]
            add_extrude_x(body, jx - 0.066, jx + 0.066, corb, "beam-mid", smooth=False)
            add_box(body, (jx - 0.092, top - 0.22, wall + 0.14), (jx + 0.092, top - 0.08, wall + 0.20), "iron", bevel=0.004)
            for sx in (-0.048, 0.048):
                add_ellipsoid(body, (jx + sx, top - 0.15, wall + 0.206), (0.012, 0.012, 0.008), "brass", u_segs=8, v_segs=4)

        # Right & left return wall top cornice beams + cross-room ceiling joists over the front half
        add_box(body, (wr - 0.18, top - 0.20, wall), (wr + 0.02, top + 0.01, fz), "beam", bevel=0.012)
        add_box(body, (sl - 0.02, top - 0.20, wall), (sl + 0.18, top + 0.01, fz), "beam", bevel=0.012)
        for jz in (3.2, 6.8):
            add_box(body, (sl, top - 0.18, jz - 0.09), (wr, top + 0.01, jz + 0.09), "beam", bevel=0.010)

    # --- Hotspot 1: Exit door back to The Holding Pen stage (`hit_door`, x=60..220, y=150..480). ---

    def door(self) -> None:
        """Sculpted Victorian bottle-green pub bathroom door (`hit_door`), exact placeholder screen
        rect (60..220, 150..480): moulded architrave frame, warm amber frosted transom window hinting
        at the stage beyond, fielded timber panels, brass kickplate, lever handle, slide bolt lock,
        and backstage coat hooks."""
        wall = self.wall
        d = self.room.body()
        x0, x1 = self.door_x0, self.door_x1
        y0, y1 = 0.0, self.door_y1
        cx = 0.5 * (x0 + x1)

        # Heavy dark-ink moulded Victorian architrave frame (outer edges match placeholder rect closely)
        fw = 0.100
        for sx0, sx1 in ((x0, x0 + fw * 1.06), (x1 - fw * 1.06, x1)):
            add_bevel_rect_z(d, sx0, sx1, y0, 0.24, wall - 0.01, wall + 0.082, 0.011, "door-frame")
        add_bevel_rect_z(d, x0, x0 + fw, 0.23, y1 - fw * 0.9, wall - 0.01, wall + 0.076, 0.011, "door-frame")
        add_bevel_rect_z(d, x1 - fw, x1, 0.23, y1 - fw * 0.9, wall - 0.01, wall + 0.076, 0.011, "door-frame")
        add_bevel_rect_z(d, x0 - 0.012, x1 + 0.012, y1 - fw * 1.02, y1 - 0.032, wall - 0.01, wall + 0.084, 0.011, "door-frame")
        add_bevel_rect_z(d, x0 - 0.024, x1 + 0.024, y1 - 0.038, y1, wall - 0.01, wall + 0.094, 0.009, "beam-mid")

        # Main bottle-green door slab recessed neatly inside the frame (back proud of wall so leaf() doorway stays clear)
        ix0, ix1 = x0 + fw - 0.008, x1 - fw + 0.008
        iy0, iy1 = 0.012, y1 - fw + 0.006
        z_slab = wall + 0.044
        add_box(d, (ix0, iy0, wall + 0.008), (ix1, iy1, z_slab), "green-door", bevel=0.008)

        # Warm glowing frosted upper transom pane (4 perimeter moulding strips so glass shines through!)
        gx0, gx1 = ix0 + 0.105, ix1 - 0.105
        gy0, gy1 = iy1 - 0.56, iy1 - 0.12
        bt = 0.034
        for sx0, sx1, sy0, sy1 in (
            (gx0 - bt, gx1 + bt, gy1, gy1 + bt),
            (gx0 - bt, gx1 + bt, gy0 - bt, gy0),
            (gx0 - bt, gx0, gy0, gy1),
            (gx1, gx1 + bt, gy0, gy1),
        ):
            add_bevel_rect_z(d, sx0, sx1, sy0, sy1, z_slab - 0.004, z_slab + 0.022, 0.007, "door-frame")
        # Glowing warm amber frosted stage glass + bright diagonal reflection streak + cross muntins
        add_box(d, (gx0, gy0, z_slab - 0.002), (gx1, gy1, z_slab + 0.012), "stage-glow")
        add_quad_z(
            d,
            [(gx0 + 0.04, gy0 + 0.04), (gx0 + 0.19, gy0 + 0.04), (gx0 + 0.38, gy1 - 0.04), (gx0 + 0.23, gy1 - 0.04)],
            z_slab + 0.014,
            "stage-glow-bright",
        )
        add_quad_z(
            d,
            [(gx0 + 0.44, gy0 + 0.04), (gx0 + 0.50, gy0 + 0.04), (gx0 + 0.69, gy1 - 0.04), (gx0 + 0.63, gy1 - 0.04)],
            z_slab + 0.014,
            "stage-glow-bright",
        )
        add_box(d, (cx - 0.015, gy0 - 0.004, z_slab + 0.008), (cx + 0.015, gy1 + 0.004, z_slab + 0.024), "door-frame", bevel=0.003)
        gy_mid = 0.5 * (gy0 + gy1)
        add_box(d, (gx0 - 0.004, gy_mid - 0.013, z_slab + 0.008), (gx1 + 0.004, gy_mid + 0.013, z_slab + 0.024), "door-frame", bevel=0.003)

        # Middle twin vertical fielded Victorian timber panels (leaving a generous upper cross-rail for coat hook!)
        py_mid_bot = 1.04
        py_mid_top = gy0 - 0.165
        gap = 0.065
        add_fielded_panel(
            d, ix0 + 0.10, cx - gap * 0.5, py_mid_bot, py_mid_top, z_slab,
            frame_w=0.024, recess_d=0.014, field_out=0.014, field_bevel=0.010,
            part_recess="door-panel", part_field="green-door", part_trim="door-trim",
        )
        add_fielded_panel(
            d, cx + gap * 0.5, ix1 - 0.10, py_mid_bot, py_mid_top, z_slab,
            frame_w=0.024, recess_d=0.014, field_out=0.014, field_bevel=0.010,
            part_recess="door-panel", part_field="green-door", part_trim="door-trim",
        )

        # Lower wide fielded panel with brass kickplate below
        add_fielded_panel(
            d, ix0 + 0.10, ix1 - 0.10, 0.24, 0.90, z_slab,
            frame_w=0.028, recess_d=0.015, field_out=0.015, field_bevel=0.012,
            part_recess="door-panel", part_field="green-door", part_trim="door-trim",
        )

        # Brushed brass kickplate along bottom of door with 4 corner brass rivets
        add_bevel_rect_z(d, ix0 + 0.04, ix1 - 0.04, 0.025, 0.175, z_slab - 0.002, z_slab + 0.014, 0.005, "brass")
        for rx_k in (ix0 + 0.075, ix1 - 0.075):
            for ry_k in (0.052, 0.148):
                add_ellipsoid(d, (rx_k, ry_k, z_slab + 0.016), (0.007, 0.007, 0.004), "brass-warm", u_segs=6, v_segs=3)

        # Brass hinges on left stile (3 knuckles)
        for hy in (0.38, 1.32, 2.22):
            add_lathe(d, ix0 + 0.012, z_slab + 0.018, [(hy - 0.048, 0.012), (hy + 0.048, 0.012)], "brass-warm", sides=10)
            for dy_fin in (-0.056, 0.056):
                add_ellipsoid(d, (ix0 + 0.012, hy + dy_fin, z_slab + 0.018), (0.014, 0.014, 0.014), "brass", u_segs=8, v_segs=4)

        # Brass lever handle & long escutcheon backplate on right stile
        hx = ix1 - 0.095
        hy = 1.00
        add_bevel_rect_z(d, hx - 0.026, hx + 0.026, hy - 0.11, hy + 0.09, z_slab - 0.002, z_slab + 0.018, 0.005, "brass-warm")
        add_tube(d, [(hx, hy, z_slab + 0.016), (hx, hy, z_slab + 0.072), (hx - 0.115, hy, z_slab + 0.072)], 0.013, "brass", sides=10)
        add_ellipsoid(d, (hx - 0.122, hy, z_slab + 0.072), (0.018, 0.016, 0.016), "brass", u_segs=8, v_segs=4)
        # Subtle dark keyhole slot below handle
        add_box(d, (hx - 0.006, hy - 0.072, z_slab + 0.015), (hx + 0.006, hy - 0.042, z_slab + 0.021), "door-frame")

        # Classic pub brass slide-bolt lock just above handle!
        by = 1.24
        add_bevel_rect_z(d, hx - 0.065, hx + 0.055, by - 0.028, by + 0.028, z_slab - 0.002, z_slab + 0.018, 0.004, "brass-warm")
        add_tube(d, [(hx - 0.055, by, z_slab + 0.028), (hx + 0.062, by, z_slab + 0.028)], 0.009, "brass", sides=8)
        add_ellipsoid(d, (hx - 0.020, by, z_slab + 0.046), (0.015, 0.015, 0.016), "brass", u_segs=8, v_segs=4)

        # Vintage brass double-pronged coat hook centered cleanly on the wide upper cross-rail!
        hook_y = 0.5 * (py_mid_top + gy0 - 0.02)
        add_bevel_rect_z(d, cx - 0.032, cx + 0.032, hook_y - 0.036, hook_y + 0.036, z_slab - 0.002, z_slab + 0.016, 0.005, "brass-warm")
        # Upper tall coat prong
        add_tube(
            d,
            [(cx, hook_y + 0.004, z_slab + 0.016), (cx, hook_y - 0.006, z_slab + 0.062), (cx, hook_y + 0.042, z_slab + 0.092)],
            0.0085, "brass", sides=8,
        )
        add_ellipsoid(d, (cx, hook_y + 0.048, z_slab + 0.096), (0.013, 0.013, 0.013), "brass", u_segs=8, v_segs=4)
        # Lower small hat/bag prong
        add_tube(
            d,
            [(cx, hook_y - 0.016, z_slab + 0.016), (cx, hook_y - 0.038, z_slab + 0.046), (cx, hook_y - 0.020, z_slab + 0.062)],
            0.007, "brass-warm", sides=7,
        )
        add_ellipsoid(d, (cx, hook_y - 0.016, z_slab + 0.065), (0.010, 0.010, 0.010), "brass", u_segs=6, v_segs=3)

        # Pair of tiny overlapping indie gig stickers slapped on the door middle cross-rail
        add_box(
            d, (ix0 + 0.14, 0.945, z_slab + 0.001), (ix0 + 0.30, 1.012, z_slab + 0.009),
            "poster-red", bevel=0.002, rot_xyz=(0.0, 0.0, 6.0),
        )
        add_box(
            d, (ix0 + 0.16, 0.964, z_slab + 0.008), (ix0 + 0.28, 0.992, z_slab + 0.012),
            "paper", rot_xyz=(0.0, 0.0, 6.0), pivot=(ix0 + 0.22, 0.978, z_slab + 0.005),
        )
        add_box(
            d, (ix0 + 0.26, 0.935, z_slab + 0.006), (ix0 + 0.36, 0.990, z_slab + 0.014),
            "poster-teal", bevel=0.002, rot_xyz=(0.0, 0.0, -10.0),
        )

        leaf = d.finish("door")
        self.room.hotspot("door", leaf)
        self.room.leaf(leaf, ["green-door"])

    # --- Hotspot 2: Hero Cracked Mirror (`hit_mirror`, x=620..800, y=140..360). ---

    def mirror(self) -> None:
        """The room's emotional centerpiece (`hit_mirror`), matching placeholder rect (620..800,
        140..360): sculpted Victorian dark-oak stepped frame with tarnished brass corner brackets,
        deep silver-blue glass with crisp diagonal specular sheen, dramatic 3D radial spiderweb
        fracture lines, angled fractured shard facets catching varied tones, and a small chipped
        corner revealing dark backing."""
        wall = self.wall
        m = self.room.body()
        x0, x1 = self.mir_x0, self.mir_x1
        y0, y1 = self.mir_y0, self.mir_y1
        w, h = x1 - x0, y1 - y0
        fw = 0.095  # frame rail thickness

        # Solid recessed dark wood backing board
        add_box(m, (x0 + 0.01, y0 + 0.01, wall - 0.004), (x1 - 0.01, y1 - 0.01, wall + 0.024), "mirror-backing")

        # Stepped bevelled Victorian timber frame (4 rails around outer bounds x0..x1, y0..y1)
        frame_strips = (
            (x0, x1, y1 - fw, y1),          # top rail
            (x0, x1, y0, y0 + fw),          # bottom rail
            (x0, x0 + fw, y0 + fw, y1 - fw),  # left stile
            (x1 - fw, x1, y0 + fw, y1 - fw),  # right stile
        )
        for sx0, sx1, sy0, sy1 in frame_strips:
            add_bevel_rect_z(m, sx0, sx1, sy0, sy1, wall - 0.004, wall + 0.088, 0.016, "wood-dark")

        # Inner stepped gilt/warm-wood sight moulding lip + delicate inlaid brass fillet catching light!
        im = 0.030
        inner_strips = (
            (x0 + fw - 0.005, x1 - fw + 0.005, y1 - fw - im, y1 - fw + 0.005),
            (x0 + fw - 0.005, x1 - fw + 0.005, y0 + fw - 0.005, y0 + fw + im),
            (x0 + fw - 0.005, x0 + fw + im, y0 + fw + im - 0.005, y1 - fw - im + 0.005),
            (x1 - fw - im, x1 - fw + 0.005, y0 + fw + im - 0.005, y1 - fw - im + 0.005),
        )
        for sx0, sx1, sy0, sy1 in inner_strips:
            add_bevel_rect_z(m, sx0, sx1, sy0, sy1, wall + 0.024, wall + 0.064, 0.009, "wood-warm")
        # Thin gleaming inlaid brass sight fillet tracing the mirror glass edge
        bf = 0.011
        for sx0, sx1, sy0, sy1 in (
            (x0 + fw + im - bf, x1 - fw - im + bf, y1 - fw - im - bf, y1 - fw - im + 0.003),
            (x0 + fw + im - bf, x1 - fw - im + bf, y0 + fw + im - 0.003, y0 + fw + im + bf),
            (x0 + fw + im - 0.003, x0 + fw + im + bf, y0 + fw + im, y1 - fw - im),
            (x1 - fw - im - bf, x1 - fw - im + 0.003, y0 + fw + im, y1 - fw - im),
        ):
            add_box(m, (sx0, sy0, wall + 0.044), (sx1, sy1, wall + 0.060), "brass", bevel=0.002)

        # Subtle sculpted Victorian crown bead moulding on top rail & narrow bottom frame ledge lip (strictly inside y0..y1)
        add_bevel_rect_z(m, x0 - 0.008, x1 + 0.008, y1 - 0.032, y1, wall + 0.04, wall + 0.105, 0.008, "wood-mid")
        add_bevel_rect_z(m, x0 - 0.010, x1 + 0.010, y0, y0 + 0.050, wall + 0.04, wall + 0.110, 0.010, "wood-mid")

        # Tarnished brass Victorian corner L-brackets with tiny rivet domes on all 4 corners
        arm = 0.145
        bw = 0.036
        for cx_c, cy_c, sx, sy in (
            (x0, y1, 1, -1),
            (x1, y1, -1, -1),
            (x0, y0, 1, 1),
            (x1, y0, -1, 1),
        ):
            hx0, hx1 = min(cx_c, cx_c + sx * arm), max(cx_c, cx_c + sx * arm)
            hy0, hy1 = min(cy_c, cy_c + sy * bw), max(cy_c, cy_c + sy * bw)
            add_bevel_rect_z(m, hx0, hx1, hy0, hy1, wall + 0.068, wall + 0.098, 0.006, "brass")
            vx0, vx1 = min(cx_c, cx_c + sx * bw), max(cx_c, cx_c + sx * bw)
            vy0, vy1 = min(cy_c, cy_c + sy * arm), max(cy_c, cy_c + sy * arm)
            add_bevel_rect_z(m, vx0, vx1, vy0, vy1, wall + 0.068, wall + 0.098, 0.006, "brass")
            # Corner rivets
            for rx, ry in (
                (cx_c + sx * 0.022, cy_c + sy * 0.022),
                (cx_c + sx * (arm - 0.024), cy_c + sy * 0.018),
                (cx_c + sx * 0.018, cy_c + sy * (arm - 0.024)),
            ):
                add_ellipsoid(m, (rx, ry, wall + 0.100), (0.008, 0.008, 0.006), "brass-warm", u_segs=6, v_segs=3)

        # Mirror glass interior bounds
        gx0, gx1 = x0 + fw + im - 0.004, x1 - fw - im + 0.004
        gy0, gy1 = y0 + fw + im - 0.004, y1 - fw - im + 0.004
        gw, gh = gx1 - gx0, gy1 - gy0
        gz = wall + 0.036

        def gp(u: float, v: float) -> tuple[float, float]:
            """Normalized (u in [0..1], v in [0..1]) point on the mirror glass."""
            return (gx0 + u * gw, gy0 + v * gh)

        # Base recessed mirror glass plane + antique bevel-cut glass perimeter border!
        add_box(m, (gx0, gy0, wall + 0.022), (gx1, gy1, gz), "mirror-base")
        # The glass the game draws a reflection on (`mirror_glass`, asset contract): a plane just
        # over the base glass, under the streaks, shards and cracks, so they stay on top of it.
        glass = self.room.body()
        add_quad_z(glass, [gp(0.0, 0.0), gp(1.0, 0.0), gp(1.0, 1.0), gp(0.0, 1.0)], gz + 0.001, "mirror-base")
        self.mirror_glass = glass
        # Antique bevelled glass edges: luminous upper-left bevel catch, deeper lower-right bevel shade
        bv = 0.036
        add_quad_z(m, [gp(0.0, 1.0), gp(1.0, 1.0), gp(1.0 - bv, 1.0 - bv), gp(bv, 1.0 - bv)], gz + 0.0015, "mirror-bevel")
        add_quad_z(m, [gp(0.0, 0.0), gp(bv, bv), gp(bv, 1.0 - bv), gp(0.0, 1.0)], gz + 0.0015, "mirror-light")
        add_quad_z(m, [gp(0.0, 0.0), gp(1.0, 0.0), gp(1.0 - bv, bv), gp(bv, bv)], gz + 0.0015, "mirror-dark")
        add_quad_z(m, [gp(1.0, 0.0), gp(1.0, 1.0), gp(1.0 - bv, 1.0 - bv), gp(1.0 - bv, bv)], gz + 0.0015, "mirror-dark")

        # A glossy streak in the top corner only: the game draws a real reflection on the glass
        # (`mirror_glass`), and wider streaks would hide the cat's face in it.
        streaks = (
            ([(0.04, 0.72), (0.12, 0.72), (0.34, 0.96), (0.26, 0.96)], "mirror-bright", 0.0026),
        )
        for uv_poly, tone, dz in streaks:
            add_quad_z(m, [gp(u, v) for u, v in uv_poly], gz + dz, tone)

        # Impact star & spiderweb cracked glass facets!
        # Impact epicenter at upper-right (u=0.72, v=0.68)
        imp = (0.72, 0.68)

        # Angled / slightly offset fractured glass shard polygons with shifted reflection tones
        # (under 2-step toon ramp, both tone shift AND tiny tilt/step make the glass look genuinely shattered!)
        shards = (
            # Dark shard wedge upper-right of impact
            ([imp, (0.88, 0.92), (1.0, 0.96), (1.0, 0.62), (0.84, 0.64)], "mirror-dark", 0.006),
            # Bright shifted shard upper-center catching overhead vanity lamp
            ([imp, (0.56, 0.88), (0.64, 1.0), (0.88, 0.92)], "mirror-bright", 0.008),
            # Mid-dark shard right-lower
            ([imp, (0.84, 0.64), (1.0, 0.62), (1.0, 0.34), (0.74, 0.38)], "mirror-dark", 0.005),
            # Lighter tilted splinter sweeping diagonally down-left
            ([imp, (0.46, 0.56), (0.30, 0.34), (0.56, 0.42)], "mirror-light", 0.007),
            # Small dark splinter tucked under bottom-right crack
            ([(0.74, 0.38), (1.0, 0.34), (1.0, 0.16), (0.80, 0.20)], "mirror-dark", 0.004),
            # Chipped missing glass corner at top-right edge exposing dusty wooden backing!
            ([(0.87, 0.91), (0.95, 1.0), (1.0, 1.0), (1.0, 0.85), (0.92, 0.87)], "wood-mid", 0.009),
        )
        for uv_poly, tone, dz in shards:
            pts = [gp(u, v) for u, v in uv_poly]
            add_extrude_z(m, gz - 0.002, gz + dz, pts, tone, smooth=False)

        # Crisp dark ink fracture lines radiating from impact star + tapering jagged branching cracks
        def add_crack_polyline(uv_pts: Sequence[tuple[float, float]], w0: float, w1: float | None = None, lift: float = 0.012) -> None:
            world_pts = [gp(u, v) for u, v in uv_pts]
            n_seg = max(1, len(world_pts) - 1)
            end_w = w0 if w1 is None else w1
            for seg_i, ((ax, ay), (bx, by)) in enumerate(zip(world_pts, world_pts[1:], strict=False)):
                dx, dy = bx - ax, by - ay
                length = math.hypot(dx, dy)
                if length < 1e-5:
                    continue
                t0 = seg_i / n_seg
                t1 = (seg_i + 1) / n_seg
                wa = (w0 * (1.0 - t0) + end_w * t0) * 0.5
                wb = (w0 * (1.0 - t1) + end_w * t1) * 0.5
                nx, ny = -dy / length, dx / length
                quad = [
                    (ax + nx * wa, ay + ny * wa),
                    (bx + nx * wb, by + ny * wb),
                    (bx - nx * wb, by - ny * wb),
                    (ax - nx * wa, ay - ny * wa),
                ]
                add_extrude_z(m, gz + 0.002, gz + lift, quad, "mirror-crack", smooth=False)

        # Subtle vintage silvering tarnish / foxing along the bottom edge of the old pub mirror
        for u0, u1, v1 in ((0.0, 0.24, 0.035), (0.42, 0.68, 0.028), (0.82, 1.0, 0.042)):
            add_quad_z(m, [gp(u0, 0.0), gp(u1, 0.0), gp(u1 - 0.03, v1), gp(u0 + 0.02, v1 * 0.7)], gz + 0.004, "mirror-dark")

        # Primary jagged fracture rays (thick near impact star, tapering crisp toward frame edges)
        main_cracks = (
            [imp, (0.58, 0.78), (0.48, 0.86), (0.38, 1.0)],
            [imp, (0.80, 0.80), (0.88, 0.92), (0.97, 1.0)],
            [imp, (0.84, 0.64), (1.0, 0.62)],
            [imp, (0.76, 0.50), (0.74, 0.38), (0.80, 0.20), (0.72, 0.0)],
            [imp, (0.56, 0.58), (0.46, 0.56), (0.30, 0.34), (0.14, 0.24), (0.0, 0.14)],
            [imp, (0.64, 0.52), (0.56, 0.42), (0.44, 0.18), (0.36, 0.0)],
            [imp, (0.52, 0.70), (0.28, 0.74), (0.08, 0.82), (0.0, 0.88)],
        )
        for line in main_cracks:
            add_crack_polyline(line, 0.017, 0.007, lift=0.013)

        # Secondary spiderweb cross-fractures & fine splinters (extending cleanly into upper-left too!)
        sub_cracks = (
            [(0.58, 0.78), (0.64, 0.88), (0.64, 1.0)],
            [(0.80, 0.80), (0.72, 0.85), (0.58, 0.78)],
            [(0.84, 0.64), (0.80, 0.74), (0.80, 0.80)],
            [(0.76, 0.50), (0.86, 0.54), (0.84, 0.64)],
            [(0.74, 0.38), (0.88, 0.36), (1.0, 0.34)],
            [(0.56, 0.58), (0.64, 0.52), (0.76, 0.50)],
            [(0.46, 0.56), (0.36, 0.64), (0.28, 0.74)],
            [(0.30, 0.34), (0.44, 0.30), (0.56, 0.42)],
            [(0.80, 0.20), (0.92, 0.18), (1.0, 0.16)],
            [(0.48, 0.86), (0.32, 0.88), (0.22, 1.0)],
            [(0.28, 0.74), (0.18, 0.66), (0.0, 0.58)],
        )
        for line in sub_cracks:
            add_crack_polyline(line, 0.008, 0.0045, lift=0.012)

        # Shattered impact starburst core right at `imp` with crisp bright glass glint facets
        ix_w, iy_w = gp(*imp)
        add_ellipsoid(m, (ix_w, iy_w, gz + 0.011), (0.032, 0.032, 0.008), "mirror-crack", u_segs=8, v_segs=4)
        add_ellipsoid(m, (ix_w - 0.010, iy_w + 0.010, gz + 0.015), (0.014, 0.014, 0.006), "mirror-bright", u_segs=6, v_segs=3)
        add_ellipsoid(m, (ix_w + 0.016, iy_w - 0.008, gz + 0.014), (0.010, 0.010, 0.005), "mirror-bright", u_segs=6, v_segs=3)

        # Small faded venue sticker tucked cleanly in the mirror's bottom-left glass corner
        sx_st, sy_st = gp(0.08, 0.07)
        add_box(
            m, (sx_st - 0.055, sy_st - 0.036, gz + 0.002), (sx_st + 0.055, sy_st + 0.036, gz + 0.008),
            "poster-teal", bevel=0.002, rot_xyz=(0.0, 0.0, -8.0),
        )
        add_box(
            m, (sx_st - 0.042, sy_st - 0.016, gz + 0.007), (sx_st + 0.042, sy_st + 0.016, gz + 0.011),
            "cream", rot_xyz=(0.0, 0.0, -8.0), pivot=(sx_st, sy_st, gz + 0.005),
        )

        self.room.hotspot("mirror", m.finish("mirror"), self.mirror_glass.finish("mirror_glass"))

    # --- Overhead twin-globe Victorian brass vanity light above the mirror (NOT in hit_mirror). ---

    def vanity_light(self) -> None:
        body, wall = self.body, self.wall
        cx = 0.5 * (self.mir_x0 + self.mir_x1)
        ly = self.mir_y1 + 0.31  # elevated cleanly above mirror top so twin globes breathe!

        # Sculpted oval-ended dark-wood & brass Victorian wall mounting bar
        add_box(body, (cx - 0.56, ly - 0.072, wall - 0.004), (cx + 0.56, ly + 0.072, wall + 0.026), "wood-dark", bevel=0.028, segs=2, smooth=True)
        add_box(body, (cx - 0.50, ly - 0.048, wall + 0.018), (cx + 0.50, ly + 0.048, wall + 0.044), "brass-warm", bevel=0.018, segs=2, smooth=True)

        # Horizontal turned brass tie-bar with decorative central boss
        add_tube(body, [(cx - 0.46, ly, wall + 0.056), (cx + 0.46, ly, wall + 0.056)], 0.014, "brass", sides=10)
        add_ellipsoid(body, (cx, ly, wall + 0.058), (0.044, 0.036, 0.024), "brass", u_segs=12, v_segs=5)

        # Twin arched brass arms + fluted gallery cups + glowing frosted tulip glass globes
        for sx in (-0.36, 0.36):
            gx = cx + sx
            add_ellipsoid(body, (gx, ly, wall + 0.056), (0.044, 0.044, 0.022), "brass", u_segs=12, v_segs=5)
            arm_pts = [
                (gx, ly, wall + 0.058),
                (gx, ly + 0.032, wall + 0.140),
                (gx, ly + 0.012, wall + 0.225),
                (gx, ly - 0.042, wall + 0.258),
            ]
            add_tube(body, arm_pts, 0.013, "brass", sides=10)
            gc_z = wall + 0.258
            add_lathe(
                body, gx, gc_z,
                [(ly - 0.028, 0.024), (ly - 0.052, 0.050), (ly - 0.074, 0.058), (ly - 0.088, 0.046)],
                "brass", sides=14,
            )
            add_lathe(body, gx, gc_z, [(ly - 0.082, 0.050), (ly - 0.094, 0.050)], "iron", sides=14)
            shade_prof = [
                (ly - 0.092, 0.046),
                (ly - 0.120, 0.082),
                (ly - 0.170, 0.098),
                (ly - 0.212, 0.090),
                (ly - 0.230, 0.104),
            ]
            add_lathe(body, gx, gc_z, shade_prof, "bulb", sides=16, smooth=True)
            add_lathe(body, gx, gc_z, [(ly - 0.226, 0.102), (ly - 0.238, 0.106)], "lamp-glow", sides=16)
            # Soft warm Edison bulb tip peeking slightly below shade mouth
            add_ellipsoid(body, (gx, ly - 0.232, gc_z), (0.036, 0.028, 0.036), "bulb", u_segs=10, v_segs=5)

        # Delicate brass pull-chain with cream porcelain acorn bob hanging cleanly above the mirror frame (zero tangent!)
        px_ch = cx + 0.49
        add_tube(body, [(px_ch, ly - 0.03, wall + 0.055), (px_ch, ly - 0.195, wall + 0.072)], 0.004, "brass", sides=6)
        add_lathe(
            body, px_ch, wall + 0.072,
            [(ly - 0.242, 0.007), (ly - 0.222, 0.018), (ly - 0.204, 0.014), (ly - 0.192, 0.007)],
            "porcelain", sides=10,
        )
        add_lathe(body, px_ch, wall + 0.072, [(ly - 0.200, 0.015), (ly - 0.190, 0.011)], "brass-warm", sides=10)

    # --- Sculpted Victorian Porcelain Console Washbasin & Exposed Plumbing (below mirror). ---

    def sink_console(self) -> None:
        """Sculpted vintage ceramic pub washbasin mounted flush against the back wall directly
        below the cracked mirror (Z = wall .. wall + 0.82, well behind walkable Z = -2.06):
        thick rolled porcelain rim, deep recessed basin bowl, backsplash lip, twin brass crosshead
        taps with hot/cold ceramic indices, arched brass swan-neck spout + water drop, soap dish &
        bar of soap, glass soap dispenser, scrolled cast-iron console legs, lower towel shelf with
        folded cream towel, and exposed curved brass P-trap & copper supply pipes."""
        body, wall = self.body, self.wall
        cx = 0.5 * (self.mir_x0 + self.mir_x1)
        sink_w = 1.44
        sink_d = 0.78  # projects from wall (-3.537) to -2.757 (0.70 m clear of walkable!)
        rim_y = 0.80   # waist-height for 1.5 m cat; leaves crisp tiled breathing room under mirror!
        cz = wall + sink_d * 0.5

        # Curved porcelain backsplash upstand hugging the tiled wall (cleanly below mirror bottom at 0.98 m)
        bs_h = 0.105
        add_box(body, (cx - sink_w * 0.49, rim_y - 0.01, wall - 0.004), (cx + sink_w * 0.49, rim_y + bs_h, wall + 0.055), "porcelain", bevel=0.016, segs=2, smooth=True)
        add_box(body, (cx - sink_w * 0.50, rim_y + bs_h - 0.006, wall - 0.004), (cx + sink_w * 0.50, rim_y + bs_h + 0.008, wall + 0.042), "porcelain-shade", bevel=0.003)

        # Sleek sculpted HOLLOW ceramic basin deck + moulded apron lip + genuine recessed open bowl cavity!
        # Built as a true continuous closed torus-like loft (under-belly -> outer apron -> rolled top rim ->
        # down into deep recessed bowl wall -> bowl floor) so there is NO flat cap hiding the bowl!
        hx, hz = sink_w * 0.5, sink_d * 0.5
        bw, bd = sink_w * 0.37, sink_d * 0.33
        bowl_cz = cz + 0.055
        sink_rings = [
            # Under-bowl belly curving cleanly up to the outer apron skirt
            add_rounded_rect_ring_xz(cx, bowl_cz, bw * 0.56, bd * 0.54, 0.10, rim_y - 0.220, corner_segs=4),
            add_rounded_rect_ring_xz(cx, bowl_cz, bw * 0.88, bd * 0.84, 0.12, rim_y - 0.180, corner_segs=4),
            # Outer sculpted ceramic apron & rolled bullnose rim
            add_rounded_rect_ring_xz(cx, cz, hx * 0.91, hz * 0.85, 0.11, rim_y - 0.140, corner_segs=4),
            add_rounded_rect_ring_xz(cx, cz, hx * 0.95, hz * 0.92, 0.11, rim_y - 0.105, corner_segs=4),
            add_rounded_rect_ring_xz(cx, cz, hx * 0.99, hz * 0.98, 0.10, rim_y - 0.055, corner_segs=4),
            add_rounded_rect_ring_xz(cx, cz, hx * 1.02, hz * 1.02, 0.10, rim_y - 0.020, corner_segs=4),
            add_rounded_rect_ring_xz(cx, cz, hx * 0.98, hz * 0.97, 0.10, rim_y + 0.004, corner_segs=4),
            # Horizontal porcelain deck sweeping inward to the open bowl rim edge
            add_rounded_rect_ring_xz(cx, bowl_cz, bw * 1.05, bd * 1.05, 0.14, rim_y + 0.006, corner_segs=4),
            # Steep inner ceramic bowl walls plunging down into the hollow basin!
            add_rounded_rect_ring_xz(cx, bowl_cz, bw * 0.95, bd * 0.92, 0.13, rim_y - 0.032, corner_segs=4),
            add_rounded_rect_ring_xz(cx, bowl_cz, bw * 0.78, bd * 0.74, 0.11, rim_y - 0.105, corner_segs=4),
            add_rounded_rect_ring_xz(cx, bowl_cz, bw * 0.52, bd * 0.48, 0.08, rim_y - 0.148, corner_segs=4),
        ]
        sink_faces = add_loft(body, sink_rings, "porcelain", smooth=True, cap_start=True, cap_end=True, flat_caps=True)
        # Shade the inner recessed bowl wall bands & bowl floor darker porcelain for unmistakable hollow depth!
        n_ring = len(sink_rings[0])
        shade_slot = _ensure_slot(body, "porcelain-shade")
        deep_slot = _ensure_slot(body, "porcelain-deep")
        # Band indices: 0..1 = belly, 2..6 = outer apron & top deck, 7..9 = inner hollow bowl walls!
        for b_idx in (0, 1):
            for f in sink_faces[b_idx * n_ring : (b_idx + 1) * n_ring]:
                f.material_index = shade_slot
        for b_idx in (7, 8, 9):
            for f in sink_faces[b_idx * n_ring : (b_idx + 1) * n_ring]:
                f.material_index = shade_slot if b_idx == 7 else deep_slot
        # Cap end face (the hollow bowl floor)
        sink_faces[-1].material_index = deep_slot

        # Subtle recessed ceramic relief band wrapping the front apron for crisp sculptural read
        add_box(
            body, (cx - hx * 0.78, rim_y - 0.098, wall + sink_d - 0.028), (cx + hx * 0.78, rim_y - 0.052, wall + sink_d + 0.006),
            "porcelain-shade", bevel=0.009, segs=2, smooth=True,
        )

        # Half-filled cool standing-water pool inside the hollow basin (Paws splashing water on his face!)
        # with crisp concentric splash ripples visible cleanly from cam_main + rubber plug on brass chain!
        wy = rim_y - 0.044
        add_lathe(body, cx, bowl_cz, [(wy - 0.024, 0.415), (wy, 0.425)], "water-pool", sides=20, scale_z=0.55)
        rip_z = wall + 0.39
        add_lathe(body, cx, rip_z, [(wy + 0.001, 0.145), (wy + 0.004, 0.148)], "water-tint", sides=16, scale_z=0.68)
        add_lathe(body, cx, rip_z, [(wy + 0.004, 0.105), (wy + 0.006, 0.108)], "water-pool", sides=16, scale_z=0.68)
        add_lathe(body, cx, rip_z, [(wy + 0.006, 0.055), (wy + 0.009, 0.058)], "mirror-bright", sides=12, scale_z=0.68)
        add_lathe(body, cx + 0.155, bowl_cz - 0.03, [(wy + 0.002, 0.034), (wy + 0.022, 0.032)], "iron", sides=10)
        add_tube(
            body,
            [
                (cx + 0.042, rim_y + 0.012, wall + 0.16),
                (cx + 0.082, rim_y + 0.004, wall + 0.25),
                (cx + 0.125, rim_y - 0.018, bowl_cz - 0.06),
                (cx + 0.155, wy + 0.022, bowl_cz - 0.03),
            ],
            0.0055, "brass", sides=6,
        )

        # Bold arched Victorian brass swan-neck faucet spout silhouetting crisply against the tiles!
        f_z = wall + 0.13
        add_lathe(
            body, cx, f_z,
            [(rim_y, 0.048), (rim_y + 0.028, 0.036), (rim_y + 0.058, 0.026)],
            "brass-warm", sides=14,
        )
        spout_spine = [
            (cx, rim_y + 0.048, f_z),
            (cx, rim_y + 0.190, f_z + 0.008),
            (cx, rim_y + 0.265, f_z + 0.072),
            (cx, rim_y + 0.272, f_z + 0.165),
            (cx, rim_y + 0.220, f_z + 0.245),
            (cx, rim_y + 0.160, f_z + 0.260),
        ]
        add_tube(body, spout_spine, [0.022, 0.020, 0.019, 0.018, 0.018, 0.022], "brass", sides=12)
        # Gleaming teal water droplet hanging from the faucet tip!
        add_lathe(
            body, cx, f_z + 0.260,
            [(rim_y + 0.112, 0.004), (rim_y + 0.124, 0.015), (rim_y + 0.142, 0.010), (rim_y + 0.156, 0.004)],
            "water-tint", sides=10,
        )

        # Chunkier Victorian brass crosshead taps (left = hot red index, right = cold teal index)
        for sx, cap_tone in ((-0.205, "tap-hot"), (0.205, "water-tint")):
            tx = cx + sx
            add_lathe(
                body, tx, f_z + 0.01,
                [(rim_y, 0.042), (rim_y + 0.030, 0.032), (rim_y + 0.095, 0.024), (rim_y + 0.122, 0.028)],
                "brass", sides=12,
            )
            hy_t = rim_y + 0.115
            add_tube(body, [(tx - 0.068, hy_t, f_z + 0.01), (tx + 0.068, hy_t, f_z + 0.01)], 0.011, "brass-warm", sides=8)
            add_tube(body, [(tx, hy_t, f_z + 0.01 - 0.068), (tx, hy_t, f_z + 0.01 + 0.068)], 0.011, "brass-warm", sides=8)
            for ox, oz in ((-0.070, 0), (0.070, 0), (0, -0.070), (0, 0.070)):
                add_ellipsoid(body, (tx + ox, hy_t, f_z + 0.01 + oz), (0.015, 0.015, 0.015), "brass", u_segs=8, v_segs=4)
            add_ellipsoid(body, (tx, rim_y + 0.135, f_z + 0.01), (0.020, 0.010, 0.020), cap_tone, u_segs=10, v_segs=4)

        # Left vanity ledge: fluted porcelain soap dish with rounded coral-clay bar of soap
        sd_x, sd_z = cx - 0.50, cz - 0.02
        add_ellipsoid(body, (sd_x, rim_y + 0.016, sd_z), (0.095, 0.018, 0.066), "porcelain-shade", u_segs=14, v_segs=5)
        add_ellipsoid(body, (sd_x + 0.005, rim_y + 0.040, sd_z), (0.070, 0.024, 0.045), "soap-coral", u_segs=14, v_segs=6, rot_xyz=(0.0, 14.0, 0.0))

        # Right vanity ledge: vintage teal glass soap pump bottle + small ceramic rinse tumbler
        sp_x, sp_z = cx + 0.50, wall + 0.22
        add_lathe(
            body, sp_x, sp_z,
            [
                (rim_y + 0.002, 0.044),
                (rim_y + 0.014, 0.054),
                (rim_y + 0.125, 0.054),
                (rim_y + 0.158, 0.030),
                (rim_y + 0.180, 0.024),
            ],
            "soap-teal", sides=14,
        )
        add_lathe(body, sp_x, sp_z, [(rim_y + 0.178, 0.026), (rim_y + 0.212, 0.018)], "brass", sides=10)
        add_tube(body, [(sp_x, rim_y + 0.208, sp_z), (sp_x - 0.018, rim_y + 0.222, sp_z + 0.054)], 0.009, "brass-warm", sides=8)
        # Small ceramic cup beside the pump
        add_lathe(
            body, cx + 0.58, wall + 0.44,
            [(rim_y + 0.002, 0.032), (rim_y + 0.095, 0.040), (rim_y + 0.100, 0.036), (rim_y + 0.025, 0.026)],
            "cream", sides=12,
        )
        add_lathe(body, cx + 0.58, wall + 0.44, [(rim_y + 0.068, 0.040), (rim_y + 0.082, 0.041)], "poster-red", sides=12)

        # Exposed curved brass P-trap drain pipe plunging from basin belly cleanly into back tiled wall!
        ptrap_spine = [
            (cx, rim_y - 0.23, bowl_cz - 0.02),
            (cx, 0.38, bowl_cz - 0.02),
            (cx, 0.31, bowl_cz - 0.06),
            (cx, 0.30, bowl_cz - 0.15),
            (cx, 0.36, bowl_cz - 0.21),
            (cx, 0.40, wall + 0.16),
            (cx, 0.40, wall - 0.01),
        ]
        add_tube(body, ptrap_spine, 0.030, "brass", sides=12)
        add_lathe(body, cx, bowl_cz - 0.02, [(0.44, 0.040), (0.48, 0.040)], "brass-warm", sides=12)
        add_lathe(body, cx, bowl_cz - 0.11, [(0.275, 0.024), (0.305, 0.028)], "brass-warm", sides=10)
        add_extrude_z(
            body, wall + 0.015, wall + 0.055,
            [(cx + 0.060 * math.cos(t), 0.40 + 0.060 * math.sin(t)) for t in (2 * math.pi * i / 14 for i in range(14))],
            "brass-warm", smooth=True,
        )

        # Twin exposed copper hot & cold supply risers curving from tiled wall up into taps
        for sx in (-0.205, 0.205):
            px = cx + sx
            sup_spine = [
                (px, 0.34, wall - 0.01),
                (px, 0.34, wall + 0.12),
                (px, 0.38, wall + 0.15),
                (px, rim_y - 0.12, wall + 0.15),
            ]
            add_tube(body, sup_spine, 0.015, "copper", sides=10)
            add_extrude_z(
                body, wall + 0.02, wall + 0.048,
                [(px + 0.035 * math.cos(t), 0.34 + 0.035 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(10))],
                "brass", smooth=True,
            )
            add_ellipsoid(body, (px, 0.34, wall + 0.165), (0.026, 0.016, 0.016), "brass", u_segs=8, v_segs=4)

        # Victorian console iron legs (front left & right turned posts) + curved side tie-rails + slatted lower towel shelf!
        leg_x_off = sink_w * 0.44
        leg_z = wall + sink_d - 0.09
        for sx in (-1, 1):
            lx = cx + sx * leg_x_off
            add_lathe(body, lx, leg_z, [(0.0, 0.042), (0.035, 0.034), (0.060, 0.028)], "brass-warm", sides=12)
            add_lathe(
                body, lx, leg_z,
                [
                    (0.058, 0.023),
                    (0.22, 0.021),
                    (0.25, 0.032),
                    (0.28, 0.021),
                    (0.57, 0.023),
                    (0.62, 0.034),
                ],
                "iron", sides=12,
            )
            add_lathe(body, lx, leg_z, [(0.60, 0.038), (0.635, 0.034)], "brass", sides=12)
            add_tube(body, [(lx, 0.25, leg_z), (lx, 0.25, wall + 0.02)], 0.015, "iron", sides=8)
            scroll_pts = [
                (lx, 0.59, leg_z - 0.04),
                (lx, 0.56, leg_z - 0.24),
                (lx, 0.49, wall + 0.22),
                (lx, 0.39, wall + 0.08),
                (lx, 0.32, wall + 0.02),
            ]
            add_tube(body, scroll_pts, 0.014, "iron-mid", sides=8)

        # Front brass towel bar spanning between the two console legs
        add_tube(body, [(cx - leg_x_off, 0.56, leg_z + 0.055), (cx + leg_x_off, 0.56, leg_z + 0.055)], 0.014, "brass", sides=10)
        for sx in (-1, 1):
            lx = cx + sx * leg_x_off
            add_tube(body, [(lx, 0.56, leg_z), (lx, 0.56, leg_z + 0.055)], 0.012, "brass-warm", sides=8)

        # Lower slatted oak/brass console shelf at y = 0.25 holding neatly folded spare pub towels!
        add_tube(body, [(cx - leg_x_off, 0.25, leg_z), (cx + leg_x_off, 0.25, leg_z)], 0.016, "iron", sides=8)
        for k in range(5):
            sz_bar = wall + 0.14 + k * (sink_d - 0.26) / 4
            add_tube(body, [(cx - leg_x_off + 0.02, 0.25, sz_bar), (cx + leg_x_off - 0.02, 0.25, sz_bar)], 0.010, "brass-warm", sides=8)

        tw_x = cx - 0.30
        for idx, ty in enumerate((0.265, 0.320)):
            add_box(
                body,
                (tw_x - 0.19, ty, wall + 0.22),
                (tw_x + 0.19, ty + 0.052, wall + 0.54),
                "cream" if idx == 0 else "paper",
                bevel=0.016, segs=2, smooth=True,
                rot_xyz=(0.0, 4.0 if idx == 1 else -2.0, 0.0),
            )
            add_box(
                body,
                (tw_x - 0.17, ty + 0.016, wall + 0.532),
                (tw_x + 0.17, ty + 0.032, wall + 0.546),
                "poster-red",
                bevel=0.003,
                rot_xyz=(0.0, 4.0 if idx == 1 else -2.0, 0.0),
                pivot=(tw_x, ty + 0.026, wall + 0.38),
            )

        # Right side of lower shelf: stacked spare toilet rolls & vintage amber cleaning bottle for pub authenticity!
        for rx_tr, rz_tr, ry_tr in ((cx + 0.28, wall + 0.38, 0.264), (cx + 0.42, wall + 0.42, 0.264), (cx + 0.35, wall + 0.40, 0.378)):
            add_lathe(body, rx_tr, rz_tr, [(ry_tr, 0.058), (ry_tr + 0.112, 0.058)], "cream", sides=14)
            add_lathe(body, rx_tr, rz_tr, [(ry_tr + 0.108, 0.020), (ry_tr + 0.115, 0.020)], "wood-mid", sides=10)
        # Vintage amber apothecary/soap refill bottle tucked neatly beside the spare rolls
        bx_ab, bz_ab = cx + 0.16, wall + 0.34
        add_lathe(
            body, bx_ab, bz_ab,
            [(0.264, 0.036), (0.275, 0.042), (0.41, 0.042), (0.445, 0.018), (0.485, 0.016), (0.495, 0.020)],
            "brass-warm", sides=12,
        )
        add_lathe(body, bx_ab, bz_ab, [(0.31, 0.043), (0.38, 0.043)], "paper", sides=12)

    # --- High Frosted Basement Cellar Window (x=340..516, y=54..136): cool dusk sky contrast! ---

    def cellar_window(self) -> None:
        body, wall = self.body, self.wall
        x0, x1 = self.wx(332), self.wx(512)
        y1, y0 = self.y(64), self.y(144)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        # Deep recessed dark plaster window reveal (0.28 m into basement masonry wall!)
        add_box(body, (x0, y0, wall - 0.28), (x1, y0 + 0.04, wall + 0.02), "plaster-damp")
        add_box(body, (x0, y1 - 0.04, wall - 0.28), (x1, y1, wall + 0.02), "plaster-damp")
        add_box(body, (x0, y0, wall - 0.28), (x0 + 0.04, y1, wall + 0.02), "plaster-damp")
        add_box(body, (x1 - 0.04, y0, wall - 0.28), (x1, y1, wall + 0.02), "plaster-damp")

        # Thick dark painted wood outer frame & sloped sill lip
        fw = 0.055
        for sx0, sx1, sy0, sy1 in (
            (x0 - 0.02, x1 + 0.02, y1 - fw, y1 + 0.02),
            (x0 - 0.02, x0 + fw, y0, y1 - fw),
            (x1 - fw, x1 + 0.02, y0, y1 - fw),
        ):
            add_bevel_rect_z(body, sx0, sx1, sy0, sy1, wall - 0.06, wall + 0.048, 0.010, "door-frame")
        add_bevel_rect_z(body, x0 - 0.06, x1 + 0.06, y0 - 0.052, y0 + 0.015, wall - 0.06, wall + 0.075, 0.010, "wood-mid")

        # Frosted dusk glass pane recessed deep in the wall (upper dusk blue + lower haze violet + distant roofs)
        gz = wall - 0.24
        add_box(body, (x0 + 0.04, cy, gz - 0.02), (x1 - 0.04, y1 - 0.04, gz), "dusk-sky")
        add_box(body, (x0 + 0.04, y0 + 0.04, gz - 0.02), (x1 - 0.04, cy, gz), "haze")
        # Faint silhouette of Punland street terrace roofs & tiny warm streetlamp glints seen dimly outside
        for rx0_f, rx1_f, rh_f in ((0.08, 0.30, 0.55), (0.32, 0.62, 0.72), (0.64, 0.90, 0.48)):
            bx0 = x0 + 0.04 + (x1 - x0 - 0.08) * rx0_f
            bx1 = x0 + 0.04 + (x1 - x0 - 0.08) * rx1_f
            by1 = y0 + 0.04 + (y1 - y0 - 0.08) * rh_f
            add_box(body, (bx0, y0 + 0.04, gz - 0.002), (bx1, by1, gz + 0.004), "skyline-far")
        for wx_f, wy_f in ((0.18, 0.32), (0.44, 0.48), (0.52, 0.48), (0.76, 0.28)):
            gx_l = x0 + 0.04 + (x1 - x0 - 0.08) * wx_f
            gy_l = y0 + 0.04 + (y1 - y0 - 0.08) * wy_f
            add_box(body, (gx_l - 0.022, gy_l - 0.026, gz + 0.002), (gx_l + 0.022, gy_l + 0.026, gz + 0.008), "lamp-glow")
        # Diagonal frosted pane glint
        add_quad_z(
            body,
            [(x0 + 0.14, y0 + 0.08), (x0 + 0.30, y0 + 0.08), (x0 + 0.56, y1 - 0.08), (x0 + 0.40, y1 - 0.08)],
            gz + 0.011,
            "mirror-light",
        )

        # Tilted hopper-window inner sash bar + brass side stays + vertical cast-iron basement security bars
        add_box(body, (x0 + 0.05, cy - 0.018, wall - 0.15), (x1 - 0.05, cy + 0.018, wall - 0.11), "iron", bevel=0.004)
        for sx_st in (x0 + 0.08, x1 - 0.08):
            add_tube(body, [(sx_st, y0 + 0.10, wall - 0.14), (sx_st, y1 - 0.10, wall - 0.06)], 0.008, "brass-warm", sides=6)
        for k in range(5):
            bx = x0 + 0.15 + k * (x1 - x0 - 0.30) / 4
            add_tube(body, [(bx, y0 + 0.03, wall - 0.18), (bx, y1 - 0.03, wall - 0.18)], 0.013, "iron", sides=8)

    # --- Exposed Basement Cast-Iron Soil Stack, Overhead Copper Runs & Shutoff Valve. ---

    def plumbing_runs(self) -> None:
        body, wall = self.body, self.wall
        # Vertical cast-iron basement soil stack hugging left of exit door (x~34) with floor flange collar
        sx = self.wx(34)
        add_tube(body, [(sx, 0.0, wall + 0.085), (sx, self.ceil_y, wall + 0.085)], 0.062, "iron", sides=14)
        add_lathe(body, sx, wall + 0.085, [(0.0, 0.095), (0.025, 0.088), (0.042, 0.066)], "iron-mid", sides=14)
        for hy in (0.42, 1.48, 2.55, 3.22):
            add_lathe(
                body, sx, wall + 0.085,
                [(hy - 0.045, 0.064), (hy - 0.025, 0.082), (hy + 0.025, 0.082), (hy + 0.045, 0.064)],
                "iron-mid", sides=14,
            )
            add_box(body, (sx - 0.095, hy - 0.022, wall - 0.004), (sx + 0.095, hy + 0.022, wall + 0.065), "iron", bevel=0.004)

        # Twin slim copper hot/cold supply risers passing cleanly BELOW corbels & IN FRONT of timber pilasters!
        pipe_z = wall + 0.072
        for idx, (cx_p, cy_run) in enumerate(((self.wx(46), self.ceil_y - 0.305), (self.wx(52), self.ceil_y - 0.370))):
            add_lathe(body, cx_p, pipe_z, [(0.0, 0.032), (0.022, 0.026)], "brass-warm", sides=10)
            pipe_path = [
                (cx_p, 0.0, pipe_z),
                (cx_p, cy_run - 0.06, pipe_z),
                (cx_p + 0.06, cy_run, pipe_z),
                (self.wall_right - 0.04, cy_run, pipe_z),
            ]
            add_tube(body, pipe_path, 0.015, "copper" if idx == 0 else "copper-dark", sides=10)
            for clip_px in (140, 254, 420, 592, 740, 928, 1110):
                clx = self.wx(clip_px)
                add_box(body, (clx - 0.017, cy_run - 0.025, wall + 0.035), (clx + 0.017, cy_run + 0.025, pipe_z + 0.020), "brass-warm", bevel=0.004)

        # Red cast-iron circular shutoff gate valve wheel + vintage brass pressure gauge dial on copper riser!
        vx, vy, vz = self.wx(46), 1.72, pipe_z + 0.055
        add_tube(body, [(vx, vy, pipe_z), (vx, vy, vz)], 0.014, "brass", sides=8)
        wheel_segs = 14
        wheel_pts = [(vx + 0.052 * math.cos(t), vy + 0.052 * math.sin(t), vz) for t in (2 * math.pi * k / wheel_segs for k in range(wheel_segs + 1))]
        add_tube(body, wheel_pts, 0.011, "tap-hot", sides=8)
        for ang in (0, 90):
            a = math.radians(ang)
            add_tube(
                body,
                [(vx - 0.050 * math.cos(a), vy - 0.050 * math.sin(a), vz), (vx + 0.050 * math.cos(a), vy + 0.050 * math.sin(a), vz)],
                0.007, "tap-hot", sides=6,
            )
        add_ellipsoid(body, (vx, vy, vz + 0.008), (0.016, 0.016, 0.010), "brass", u_segs=8, v_segs=4)

        # Tiny vintage brass water-pressure gauge dial just above the valve wheel
        gx_p, gy_p = vx + 0.015, 2.02
        add_tube(body, [(vx, gy_p, pipe_z), (gx_p, gy_p, pipe_z + 0.042)], 0.009, "brass-warm", sides=8)
        add_extrude_z(
            body, pipe_z + 0.022, pipe_z + 0.054,
            [(gx_p + 0.048 * math.cos(t), gy_p + 0.048 * math.sin(t)) for t in (2 * math.pi * i / 14 for i in range(14))],
            "brass", smooth=True,
        )
        add_extrude_z(
            body, pipe_z + 0.048, pipe_z + 0.058,
            [(gx_p + 0.036 * math.cos(t), gy_p + 0.036 * math.sin(t)) for t in (2 * math.pi * i / 12 for i in range(12))],
            "cream", smooth=False,
        )
        add_tube(body, [(gx_p, gy_p, pipe_z + 0.062), (gx_p + 0.024, gy_p + 0.018, pipe_z + 0.062)], 0.004, "tap-hot", sides=5)

        # Vintage brass toggle light switch on oak patress beside door + exposed iron electrical conduit & saddle clips!
        sw_x, sw_y = self.wx(238), self.y(300)
        add_tube(body, [(sw_x, sw_y + 0.05, wall + 0.016), (sw_x, self.ceil_y - 0.20, wall + 0.016)], 0.010, "iron-mid", sides=8)
        for cy_cl in (self.y(250), self.y(190), self.y(105)):
            add_box(body, (sw_x - 0.022, cy_cl - 0.010, wall - 0.002), (sw_x + 0.022, cy_cl + 0.010, wall + 0.028), "iron", bevel=0.002)
        add_ellipsoid(body, (sw_x, self.y(155), wall + 0.020), (0.028, 0.028, 0.016), "iron", u_segs=10, v_segs=4)
        add_bevel_rect_z(body, sw_x - 0.044, sw_x + 0.044, sw_y - 0.058, sw_y + 0.058, wall - 0.004, wall + 0.025, 0.008, "wood-dark")
        add_ellipsoid(body, (sw_x, sw_y, wall + 0.029), (0.028, 0.028, 0.012), "brass", u_segs=10, v_segs=4)
        add_ellipsoid(body, (sw_x, sw_y + 0.008, wall + 0.042), (0.009, 0.016, 0.012), "brass-warm", u_segs=6, v_segs=3)

    # --- Backstage Indie Venue Posters & Band Stickers (between door and dispenser, x=260..455). ---

    def posters(self) -> None:
        body, wall = self.body, self.wall
        # 1) Framed Holding Pen "LIVE" gig poster (x=270..358, y=158..272) — crisp Three Crows crow & guitar!
        px0, px1 = self.wx(270), self.wx(358)
        py1, py0 = self.y(158), self.y(272)
        pw, ph = px1 - px0, py1 - py0
        pmx, pmy = 0.5 * (px0 + px1), 0.5 * (py0 + py1)
        add_bevel_rect_z(body, px0 - 0.026, px1 + 0.026, py0 - 0.026, py1 + 0.026, wall - 0.004, wall + 0.028, 0.008, "wood-dark")
        add_box(body, (px0, py0, wall + 0.016), (px1, py1, wall + 0.032), "paper")
        add_box(body, (px0 + 0.022, py1 - ph * 0.25, wall + 0.029), (px1 - 0.022, py1 - 0.022, wall + 0.036), "poster-red")
        add_box(body, (px0 + 0.022, py0 + ph * 0.22, wall + 0.029), (px1 - 0.022, py1 - ph * 0.28, wall + 0.036), "poster-violet")
        add_box(body, (px0 + 0.022, py0 + 0.022, wall + 0.029), (px1 - 0.022, py0 + ph * 0.19, wall + 0.036), "fascia")
        # Pale warm cream full-moon halo behind crow silhouette so its golden beak pops crisply!
        add_ellipsoid(body, (pmx, pmy + 0.03, wall + 0.036), (0.195, 0.195, 0.005), "cream", u_segs=16, v_segs=4)
        # Sharp perched crow silhouette: angled torso, swept tail, pointed head & crest, golden beak!
        add_ellipsoid(body, (pmx - 0.02, pmy - 0.02, wall + 0.041), (0.088, 0.118, 0.008), "iron", u_segs=12, v_segs=4, rot_xyz=(0.0, 0.0, -16.0))
        add_box(body, (pmx - 0.145, pmy - 0.165, wall + 0.039), (pmx - 0.035, pmy - 0.065, wall + 0.047), "iron", rot_xyz=(0.0, 0.0, -34.0))
        add_ellipsoid(body, (pmx + 0.035, pmy + 0.105, wall + 0.042), (0.056, 0.050, 0.008), "iron", u_segs=10, v_segs=4)
        # Pointed crest feather + sharp gold beak + bright eye dot
        add_box(body, (pmx - 0.02, pmy + 0.135, wall + 0.041), (pmx + 0.035, pmy + 0.175, wall + 0.046), "iron", rot_xyz=(0.0, 0.0, 32.0))
        add_quad_z(
            body,
            [(pmx + 0.075, pmy + 0.125), (pmx + 0.172, pmy + 0.108), (pmx + 0.075, pmy + 0.088)],
            wall + 0.048,
            "brass-warm",
        )
        add_ellipsoid(body, (pmx + 0.052, pmy + 0.118, wall + 0.049), (0.012, 0.012, 0.005), "bulb", u_segs=8, v_segs=3)
        # Perched dark branch under crow feet
        add_box(body, (px0 + 0.05, pmy - 0.145, wall + 0.039), (px1 - 0.05, pmy - 0.130, wall + 0.045), "wood-dark")
        # Bebas Neue "LIVE" poster headline!
        self.room.sign("poster-live", "LIVE", "cream", 0.135, (pmx, py1 - ph * 0.135, wall + 0.042), spacing=1.15)
        add_box(body, (px0 + 0.08, py0 + ph * 0.075, wall + 0.035), (px1 - 0.08, py0 + ph * 0.135, wall + 0.041), "sign-gold")

        # 2) Slightly tilted taped indie gig flyer right next to it (x=380..446, y=188..272)
        fx0, fx1 = self.wx(380), self.wx(446)
        fy1, fy0 = self.y(188), self.y(272)
        fcx, fcy = 0.5 * (fx0 + fx1), 0.5 * (fy0 + fy1)
        add_box(body, (fx0, fy0, wall + 0.002), (fx1, fy1, wall + 0.014), "cream", bevel=0.002, rot_xyz=(0.0, 0.0, -4.5))
        add_box(
            body, (fx0 + 0.03, fy1 - 0.18, wall + 0.012), (fx1 - 0.03, fy1 - 0.04, wall + 0.018),
            "poster-teal", rot_xyz=(0.0, 0.0, -4.5), pivot=(fcx, fcy, wall + 0.008),
        )
        # Rotate sign center properly around (fcx, fcy) by -4.5 deg so "OPEN MIC" centers dead-on inside the teal header!
        ang_f = math.radians(-4.5)
        dy_hdr = (fy1 - 0.110) - fcy
        sx_om = fcx - dy_hdr * math.sin(ang_f)
        sy_om = fcy + dy_hdr * math.cos(ang_f)
        self.room.sign(
            "flyer-open-mic", "OPEN MIC", "cream", 0.088,
            (sx_om, sy_om, wall + 0.022), turn=(0.0, 0.0, -4.5), spacing=1.08,
        )
        for k, (wf, tone) in enumerate(((0.70, "iron"), (0.55, "poster-red"), (0.76, "iron"), (0.48, "iron"))):
            ly = fy1 - 0.27 - k * 0.085
            hw = (fx1 - fx0) * 0.42 * wf
            add_box(
                body, (fcx - hw, ly - 0.014, wall + 0.012), (fcx + hw, ly + 0.014, wall + 0.018),
                tone, rot_xyz=(0.0, 0.0, -4.5), pivot=(fcx, fcy, wall + 0.008),
            )
        for tx_off, ang in ((-0.17, 28.0), (0.17, -24.0)):
            add_box(
                body, (fcx + tx_off - 0.048, fy1 - 0.035, wall + 0.015), (fcx + tx_off + 0.048, fy1 + 0.018, wall + 0.022),
                "brass-warm", rot_xyz=(0.0, 0.0, ang),
            )

        # 3) Tightly clustered overlapping backstage band stickers tucked naturally beneath the flyer!
        svx, svy = self.wx(400), self.y(312)
        add_extrude_z(
            body, wall + 0.001, wall + 0.008,
            [(svx + 0.095 * math.cos(t), svy + 0.095 * math.sin(t)) for t in (2 * math.pi * i / 16 for i in range(16))],
            "poster-violet", smooth=False,
        )
        add_extrude_z(
            body, wall + 0.007, wall + 0.012,
            [(svx + 0.040 * math.cos(t), svy + 0.040 * math.sin(t)) for t in (2 * math.pi * i / 12 for i in range(12))],
            "sign-gold", smooth=False,
        )
        # Overlapping crimson gig sticker crossing right edge of vinyl sticker
        stx, sty = self.wx(420), self.y(320)
        add_box(body, (stx - 0.115, sty - 0.046, wall + 0.009), (stx + 0.115, sty + 0.046, wall + 0.016), "poster-red", bevel=0.002, rot_xyz=(0.0, 0.0, 11.0))
        add_box(body, (stx - 0.088, sty - 0.016, wall + 0.015), (stx + 0.088, sty + 0.016, wall + 0.019), "cream", rot_xyz=(0.0, 0.0, 11.0), pivot=(stx, sty, wall + 0.012))
        # Overlapping teal cassette sticker tucked neatly on lower-left of vinyl sticker
        scx, scy = self.wx(384), self.y(328)
        add_box(body, (scx - 0.082, scy - 0.048, wall + 0.005), (scx + 0.082, scy + 0.048, wall + 0.013), "poster-teal", bevel=0.002, rot_xyz=(0.0, 0.0, -13.0))
        add_box(body, (scx - 0.052, scy - 0.012, wall + 0.012), (scx + 0.052, scy + 0.020, wall + 0.017), "iron", rot_xyz=(0.0, 0.0, -13.0), pivot=(scx, scy, wall + 0.009))

    # --- Cast-iron basement radiator tucked cleanly between Paws and the wastebin (x=370..474). ---

    def radiator(self) -> None:
        body, wall = self.body, self.wall
        rx0, rx1 = self.wx(372), self.wx(474)
        z_rad = wall + 0.13
        y_bot, y_top = 0.14, 0.78
        fins = 8
        for k in range(fins):
            fx = rx0 + (rx1 - rx0) * (k + 0.5) / fins
            add_box(
                body, (fx - 0.030, y_bot, z_rad - 0.072), (fx + 0.030, y_top, z_rad + 0.072),
                "iron-mid" if k % 2 == 0 else "iron-light", bevel=0.016, segs=2, smooth=True,
            )
            add_ellipsoid(body, (fx, y_top + 0.010, z_rad), (0.026, 0.022, 0.062), "iron-light" if k % 2 == 0 else "iron-mid", u_segs=8, v_segs=4)
            if k in (0, fins - 1):
                add_lathe(body, fx, z_rad, [(0.0, 0.030), (0.04, 0.020), (y_bot + 0.02, 0.020)], "iron", sides=10)
        for my in (y_bot + 0.07, y_top - 0.07):
            add_tube(body, [(rx0 - 0.04, my, z_rad), (rx1 + 0.04, my, z_rad)], 0.024, "iron", sides=10)
        vx = rx0 - 0.08
        add_lathe(body, vx, z_rad, [(0.0, 0.032), (0.022, 0.024)], "brass-warm", sides=10)
        add_tube(body, [(vx, 0.0, z_rad), (vx, y_bot + 0.07, z_rad), (rx0, y_bot + 0.07, z_rad)], 0.015, "copper", sides=8)
        add_lathe(body, vx, z_rad, [(y_bot + 0.07, 0.026), (y_bot + 0.13, 0.020), (y_bot + 0.155, 0.032)], "brass", sides=10)
        # Small brass air-bleed nut on top-right end of radiator
        add_ellipsoid(body, (rx1 + 0.048, y_top - 0.07, z_rad), (0.018, 0.018, 0.018), "brass-warm", u_segs=8, v_segs=4)

    # --- Vintage Chrome Paper Towel Dispenser & Enamel Pedal Wastebin (`hit_bin`) (x=485..580). ---

    def towel_dispenser(self) -> None:
        body, wall = self.body, self.wall
        dx = self.wx(536)

        # Sculpted vintage rounded enamel & chrome paper towel cabinet on wall beside mirror (y=204..306)
        dy1, dy0 = self.y(206), self.y(306)
        hw = 0.25
        # Softly arched brushed-chrome cabinet body with top dome cap
        add_box(body, (dx - hw, dy0, wall - 0.004), (dx + hw, dy1 - 0.04, wall + 0.19), "chrome", bevel=0.036, segs=3, smooth=True)
        add_box(body, (dx - hw + 0.02, dy1 - 0.07, wall + 0.01), (dx + hw - 0.02, dy1 + 0.01, wall + 0.17), "chrome-light", bevel=0.028, segs=2, smooth=True)
        # Vintage bottle-green enamel front face inset with crisp horizontal art-deco chrome ribs!
        add_box(body, (dx - hw + 0.045, dy0 + 0.055, wall + 0.172), (dx + hw - 0.045, dy1 - 0.065, wall + 0.208), "bin-green", bevel=0.014, segs=2, smooth=True)
        for ry_f in (0.28, 0.72):
            ry_bar = dy0 + 0.055 + (dy1 - dy0 - 0.12) * ry_f
            add_box(body, (dx - hw + 0.07, ry_bar - 0.010, wall + 0.204), (dx + hw - 0.07, ry_bar + 0.010, wall + 0.218), "chrome-light", bevel=0.004)
        # Central sight window showing cream paper inside + brass lock keyhole
        add_box(body, (dx - 0.026, dy0 + 0.14, wall + 0.202), (dx + 0.026, dy1 - 0.16, wall + 0.218), "iron", bevel=0.004)
        add_box(body, (dx - 0.015, dy0 + 0.16, wall + 0.212), (dx + 0.015, dy1 - 0.24, wall + 0.222), "cream")
        add_ellipsoid(body, (dx, dy1 - 0.095, wall + 0.214), (0.018, 0.018, 0.008), "brass", u_segs=8, v_segs=4)
        # Tiny tilted venue sticker slapped casually onto lower-right corner of dispenser face
        add_box(
            body, (dx + 0.075, dy0 + 0.075, wall + 0.206), (dx + 0.185, dy0 + 0.145, wall + 0.215),
            "poster-red", bevel=0.002, rot_xyz=(0.0, 0.0, -14.0),
        )
        add_box(
            body, (dx + 0.095, dy0 + 0.098, wall + 0.214), (dx + 0.165, dy0 + 0.122, wall + 0.218),
            "sign-gold", rot_xyz=(0.0, 0.0, -14.0), pivot=(dx + 0.130, dy0 + 0.110, wall + 0.210),
        )
        # Dark dispensing mouth slot underneath + softly waving hanging cream paper towel
        add_box(body, (dx - 0.18, dy0 - 0.010, wall + 0.07), (dx + 0.18, dy0 + 0.015, wall + 0.14), "iron")
        towel_rings = [
            [(dx - 0.15, dy0 + 0.01, wall + 0.102), (dx, dy0 + 0.01, wall + 0.102), (dx + 0.15, dy0 + 0.01, wall + 0.102),
             (dx + 0.15, dy0 + 0.01, wall + 0.114), (dx, dy0 + 0.01, wall + 0.114), (dx - 0.15, dy0 + 0.01, wall + 0.114)],
            [(dx - 0.16, dy0 - 0.08, wall + 0.130), (dx, dy0 - 0.085, wall + 0.112), (dx + 0.15, dy0 - 0.075, wall + 0.126),
             (dx + 0.15, dy0 - 0.075, wall + 0.137), (dx, dy0 - 0.085, wall + 0.123), (dx - 0.16, dy0 - 0.08, wall + 0.141)],
            [(dx - 0.14, dy0 - 0.17, wall + 0.105), (dx, dy0 - 0.185, wall + 0.132), (dx + 0.16, dy0 - 0.165, wall + 0.118),
             (dx + 0.16, dy0 - 0.165, wall + 0.129), (dx, dy0 - 0.185, wall + 0.143), (dx - 0.14, dy0 - 0.17, wall + 0.116)],
            [(dx - 0.15, dy0 - 0.24, wall + 0.122), (dx - 0.01, dy0 - 0.255, wall + 0.108), (dx + 0.14, dy0 - 0.228, wall + 0.136),
             (dx + 0.14, dy0 - 0.228, wall + 0.146), (dx - 0.01, dy0 - 0.255, wall + 0.118), (dx - 0.15, dy0 - 0.24, wall + 0.132)],
        ]
        add_loft(body, towel_rings, "cream", smooth=True, cap_start=True, cap_end=True)

    def wastebin(self) -> None:
        """The pedal wastebin under the dispenser (`hit_bin`), crammed so full its lid won't shut."""
        body, wall = self.body, self.wall
        dx = self.wx(536)
        # Vintage enamel pedal wastebin directly underneath on the tiled floor (z = wall + 0.34, clear of walk line)
        bz = wall + 0.34
        add_lathe(body, dx, bz, [(0.0, 0.215), (0.025, 0.215), (0.032, 0.200)], "iron", sides=18)
        bin_prof = [
            (0.030, 0.198),
            (0.180, 0.205),
            (0.195, 0.214),
            (0.210, 0.206),
            (0.460, 0.220),
            (0.475, 0.229),
            (0.490, 0.221),
            (0.610, 0.228),
            (0.625, 0.236),
            (0.635, 0.222),
            (0.620, 0.206),
        ]
        add_lathe(body, dx, bz, bin_prof, "bin-green", sides=18, smooth=True)
        # Subtle polished chrome accent collar rings around bin rim & lower bead
        add_lathe(body, dx, bz, [(0.466, 0.228), (0.484, 0.232)], "chrome", sides=18)
        add_lathe(body, dx, bz, [(0.618, 0.236), (0.632, 0.238)], "chrome", sides=18)
        add_lathe(body, dx, bz, [(0.54, 0.195), (0.62, 0.204)], "iron", sides=16)
        lid_bm_before = set(body.bm.verts)
        lid_prof = [
            (0.632, 0.236),
            (0.650, 0.238),
            (0.688, 0.205),
            (0.718, 0.125),
            (0.730, 0.035),
        ]
        add_lathe(body, dx, bz, lid_prof, "bin-lid", sides=18, smooth=True)
        add_ellipsoid(body, (dx, 0.742, bz), (0.028, 0.018, 0.028), "chrome", u_segs=10, v_segs=5)
        lid_verts = list(set(body.bm.verts) - lid_bm_before)
        # Crammed full: the lid is forced up on a heap of crumpled paper towels, well over the rim.
        _transform_verts(lid_verts, (-48.0, 0.0, 0.0), pivot=(dx, 0.635, bz - 0.22))

        for ox, oy, oz, r_xyz, rot, tone in (
            (-0.07, 0.64, 0.05, (0.075, 0.062, 0.068), (18, 25, -14), "cream"),
            (0.06, 0.65, 0.07, (0.068, 0.056, 0.060), (-15, -30, 22), "paper"),
            (0.00, 0.62, 0.11, (0.055, 0.048, 0.052), (10, 42, 8), "cream"),
            (-0.13, 0.66, -0.04, (0.072, 0.060, 0.066), (30, -12, 18), "paper"),
            (0.14, 0.67, -0.02, (0.070, 0.058, 0.064), (-22, 40, -8), "cream"),
            (0.10, 0.68, 0.14, (0.066, 0.054, 0.060), (12, -35, 26), "cream"),
            (-0.12, 0.69, 0.13, (0.068, 0.056, 0.062), (-8, 18, -30), "paper"),
            (-0.03, 0.73, -0.06, (0.074, 0.062, 0.068), (26, 50, 10), "cream"),
            (0.05, 0.75, 0.04, (0.070, 0.060, 0.066), (-30, -18, 14), "paper"),
            (-0.07, 0.76, 0.06, (0.064, 0.054, 0.060), (16, 64, -20), "cream"),
            (0.02, 0.81, 0.02, (0.060, 0.050, 0.056), (-12, 22, 34), "paper"),
            (0.17, 0.70, 0.08, (0.058, 0.050, 0.054), (40, -20, 12), "cream"),
        ):
            add_ellipsoid(body, (dx + ox, oy, bz + oz), r_xyz, tone, u_segs=7, v_segs=4, rot_xyz=rot, smooth=False)

        # Paper towel balls that bounced off the heap onto the floor round the bin.
        for ox, oz, rot, tone in (
            (-0.30, 0.16, (24, 38, -12), "cream"),
            (0.31, 0.12, (-18, 60, 20), "paper"),
            (0.20, 0.30, (32, -24, 8), "cream"),
        ):
            add_ellipsoid(body, (dx + ox, 0.048, bz + oz), (0.058, 0.046, 0.052), tone, u_segs=7, v_segs=4, rot_xyz=rot, smooth=False)

        # Chrome foot pedal sticking out bottom front of bin
        add_box(body, (dx - 0.062, 0.025, bz + 0.18), (dx + 0.062, 0.052, bz + 0.295), "chrome", bevel=0.008)
        add_box(body, (dx - 0.048, 0.048, bz + 0.21), (dx + 0.048, 0.058, bz + 0.282), "iron", bevel=0.003)

    # --- Enamel "WASH YOUR PAWS" plaque & brass towel ring with draped striped pub towel (x=820..905). ---

    def towel_and_sign(self) -> None:
        body, wall = self.body, self.wall
        tx = self.wx(862)

        # Crisp enamel wall plaque "WASH YOUR PAWS" (Punland pun!)
        sy_top, sy_bot = self.y(176), self.y(234)
        sh = sy_top - sy_bot
        sw = 0.62
        add_bevel_rect_z(body, tx - sw * 0.5, tx + sw * 0.5, sy_bot, sy_top, wall - 0.004, wall + 0.024, 0.008, "brass-warm")
        add_bevel_rect_z(body, tx - sw * 0.45, tx + sw * 0.45, sy_bot + 0.024, sy_top - 0.024, wall + 0.016, wall + 0.032, 0.005, "fascia")
        # Four tiny brass corner screws
        for sx in (-1, 1):
            for sy in (-1, 1):
                add_ellipsoid(
                    body, (tx + sx * (sw * 0.41), 0.5 * (sy_bot + sy_top) + sy * (sh * 0.37), wall + 0.035),
                    (0.008, 0.008, 0.005), "brass", u_segs=6, v_segs=3,
                )
        # Bebas Neue enamel lettering via Room.sign()
        t1 = self.room.sign("sign-wash", "WASH YOUR", "sign-gold", 0.115, (tx, sy_top - sh * 0.34, wall + 0.038), spacing=1.12)
        t2 = self.room.sign("sign-paws", "PAWS", "cream", 0.145, (tx, sy_bot + sh * 0.30, wall + 0.038), spacing=1.18)
        _ = (t1, t2)

        # Brass wall towel ring & softly sculpted hanging pub hand towel with red stripes (y=265..365)
        ry = self.y(272)
        add_ellipsoid(body, (tx, ry, wall + 0.018), (0.042, 0.042, 0.020), "brass-warm", u_segs=12, v_segs=5)
        add_tube(body, [(tx, ry, wall + 0.020), (tx, ry, wall + 0.072)], 0.012, "brass", sides=8)
        # Circular brass ring hanging below mount
        ring_cy = ry - 0.095
        ring_r = 0.095
        ring_pts = [
            (tx + ring_r * math.cos(t), ring_cy + ring_r * math.sin(t), wall + 0.072)
            for t in (2 * math.pi * k / 18 for k in range(19))
        ]
        add_tube(body, ring_pts, 0.010, "brass", sides=8)

        # Softly pleated hanging cream pub towel looped over the bottom of the brass ring
        t_top = ring_cy - ring_r + 0.018
        t_bot = t_top - 0.46
        towel_rings = []
        for idx, (ty, tw, tz_c, wave) in enumerate((
            (t_top, 0.055, wall + 0.072, 0.008),
            (t_top - 0.09, 0.095, wall + 0.088, 0.022),
            (t_top - 0.22, 0.125, wall + 0.094, 0.030),
            (t_top - 0.35, 0.138, wall + 0.088, 0.034),
            (t_bot, 0.146, wall + 0.082, 0.036),
        )):
            towel_rings.append([
                (tx - tw, ty, tz_c + 0.016),
                (tx - tw * 0.50, ty, tz_c + 0.016 + wave),
                (tx, ty, tz_c + 0.008),
                (tx + tw * 0.50, ty, tz_c + 0.016 + wave * 0.85),
                (tx + tw, ty, tz_c + 0.016),
                (tx + tw, ty, tz_c - 0.014),
                (tx, ty, tz_c - 0.018),
                (tx - tw, ty, tz_c - 0.014),
            ])
        tw_faces = add_loft(body, towel_rings, "cream", smooth=True, cap_start=True, cap_end=True)
        # Shade the central vertical drape fold recess subtly in `paper` for soft textile depth!
        paper_slot = _ensure_slot(body, "paper")
        n_tw = len(towel_rings[0])
        for b_i in range(len(towel_rings) - 1):
            for col_i in (1, 2):
                tw_faces[b_i * n_tw + col_i].material_index = paper_slot
        # Twin woven crimson pub stripes near the bottom hem of the hanging towel
        for sy_off in (0.06, 0.11):
            add_box(body, (tx - 0.135, t_bot + sy_off, wall + 0.095), (tx + 0.135, t_bot + sy_off + 0.018, wall + 0.126), "poster-red", bevel=0.004)

    # --- Twin Victorian Pub Toilet Cubicles + High-Level Overhead Cast-Iron Cisterns (x=925..1230). ---

    def _cubicle_metrics(self) -> tuple[float, float, float, float, float, float, float]:
        """Shared dimensions for both cubicles: (x_start, x_mid, x_end, z_front, y_bot, y_top, post_w)."""
        x_start = self.wx(948)  # breathing space right of the hanging towel & plaque
        x_end = self.wall_right - 0.02
        x_mid = 0.5 * (x_start + x_end)
        z_front = self.wall + 1.14  # ~-2.40 m (0.34 m clear of walkable)
        return x_start, x_mid, x_end, z_front, 0.24, 2.08, 0.110

    def _build_cubicle_door(
        self,
        body: Body,
        dx0: float,
        dx1: float,
        z_front: float,
        y_bot: float,
        y_top: float,
        open_deg: float,
        indicator_tone: str,
        *,
        inner_detail: bool = False,
    ) -> None:
        v_before = set(body.bm.verts)
        add_box(body, (dx0, y_bot + 0.03, z_front - 0.052), (dx1, y_top - 0.03, z_front - 0.002), "stall-wood", bevel=0.008)
        add_fielded_panel(
            body, dx0 + 0.080, dx1 - 0.080, 1.10, y_top - 0.12, z_front - 0.002,
            frame_w=0.024, recess_d=0.012, field_out=0.012, field_bevel=0.009,
            part_recess="stall-panel", part_field="stall-wood", part_trim="stall-trim",
        )
        for k in range(4):
            ly = y_top - 0.24 - k * 0.040
            add_box(body, (dx0 + 0.14, ly, z_front + 0.014), (dx1 - 0.14, ly + 0.017, z_front + 0.028), "stall-panel", bevel=0.002)
        add_fielded_panel(
            body, dx0 + 0.080, dx1 - 0.080, y_bot + 0.11, 0.98, z_front - 0.002,
            frame_w=0.024, recess_d=0.012, field_out=0.012, field_bevel=0.009,
            part_recess="stall-panel", part_field="stall-wood", part_trim="stall-trim",
        )
        for hy in (0.50, 1.74):
            add_box(body, (dx0 - 0.012, hy - 0.024, z_front - 0.006), (dx0 + 0.082, hy + 0.024, z_front + 0.014), "brass-warm", bevel=0.004)
        lx = dx1 - 0.078
        ly = 1.06
        add_ellipsoid(body, (lx, ly, z_front + 0.008), (0.044, 0.044, 0.014), "brass", u_segs=12, v_segs=5)
        add_box(body, (lx - 0.026, ly - 0.012, z_front + 0.018), (lx + 0.026, ly + 0.012, z_front + 0.025), indicator_tone)
        add_tube(body, [(lx, ly - 0.082, z_front), (lx, ly - 0.082, z_front + 0.048)], 0.010, "brass-warm", sides=8)
        add_ellipsoid(body, (lx, ly - 0.082, z_front + 0.056), (0.024, 0.024, 0.018), "brass", u_segs=10, v_segs=5)

        if inner_detail:
            # Finished back-face panels + brass slide bolt & coat hook visible when swung open
            z_back = z_front - 0.052
            add_box(body, (dx0 + 0.09, 1.12, z_back - 0.010), (dx1 - 0.09, y_top - 0.14, z_back + 0.002), "stall-panel", bevel=0.003)
            add_box(body, (dx0 + 0.09, y_bot + 0.12, z_back - 0.010), (dx1 - 0.09, 0.96, z_back + 0.002), "stall-panel", bevel=0.003)
            # Inner brass slide-bolt plate & knob
            add_box(body, (lx - 0.048, ly - 0.022, z_back - 0.014), (lx + 0.048, ly + 0.022, z_back), "brass-warm", bevel=0.003)
            add_tube(body, [(lx - 0.042, ly, z_back - 0.022), (lx + 0.042, ly, z_back - 0.022)], 0.009, "brass", sides=8)
            add_ellipsoid(body, (lx - 0.018, ly, z_back - 0.036), (0.014, 0.014, 0.014), "brass", u_segs=8, v_segs=4)
            # Small brass coat hook near top centre of inner door face
            hx = 0.5 * (dx0 + dx1)
            add_box(body, (hx - 0.024, 1.66, z_back - 0.012), (hx + 0.024, 1.72, z_back), "brass-warm", bevel=0.003)
            add_tube(body, [(hx, 1.68, z_back - 0.010), (hx, 1.67, z_back - 0.046), (hx, 1.70, z_back - 0.052)], 0.008, "brass", sides=6)

        if abs(open_deg) > 0.1:
            door_verts = list(set(body.bm.verts) - v_before)
            _transform_verts(door_verts, (0.0, open_deg, 0.0), pivot=(dx0, 1.0, z_front - 0.026))

    def cubicles(self) -> None:
        """Two classic British Victorian pub toilet cubicles in warm dark oak/mahogany along the
        right side of the bathroom (distinct from the bottle-green exit door!), raised 0.24 m on
        turned brass feet: left cubicle closed (crimson ENGAGED indicator) with toilet inside,
        right cubicle with its own WC behind its separate shut/open door nodes (`hit_last-stall` /
        `hit_last-stall-open`), high-mounted cast-iron overhead flush cisterns connected to the
        copper main line, and a clear circular exhaust vent fan centered cleanly between them."""
        body, wall = self.body, self.wall
        x_start, x_mid, x_end, z_front, y_bot, y_top, post_w = self._cubicle_metrics()

        # Left side & center oak partition panels back to tiled wall
        add_box(body, (x_start, y_bot, wall - 0.005), (x_start + 0.065, y_top, z_front), "stall-wood", bevel=0.008)
        add_box(body, (x_mid - 0.032, y_bot, wall - 0.005), (x_mid + 0.032, y_top, z_front), "stall-wood", bevel=0.008)

        # Three moulded oak front pilaster posts on turned brass pedestal feet
        for px in (x_start + post_w * 0.5, x_mid, x_end - post_w * 0.5):
            add_lathe(
                body, px, z_front - 0.035,
                [(0.0, 0.046), (0.025, 0.042), (0.045, 0.025), (0.20, 0.023), (0.245, 0.036)],
                "brass", sides=14,
            )
            add_bevel_rect_z(
                body, px - post_w * 0.5, px + post_w * 0.5, y_bot, y_top + 0.05,
                z_front - 0.082, z_front + 0.015, 0.012, "stall-wood",
            )
            add_lathe(
                body, px, z_front - 0.035,
                [(y_top + 0.05, 0.040), (y_top + 0.085, 0.023), (y_top + 0.125, 0.042), (y_top + 0.162, 0.032), (y_top + 0.180, 0.008)],
                "brass-warm", sides=14,
            )

        # Continuous dark-oak moulded top headrail spanning cleanly over both cubicles
        add_box(body, (x_start - 0.02, y_top, z_front - 0.095), (x_end + 0.02, y_top + 0.072, z_front + 0.028), "stall-rail", bevel=0.012)
        add_box(body, (x_start - 0.01, y_top, wall), (x_start + 0.072, y_top + 0.062, z_front), "stall-rail", bevel=0.010)

        # Cubicle 1 (left): closed with crimson ENGAGED indicator
        self._build_cubicle_door(
            body, x_start + post_w + 0.012, x_mid - post_w * 0.5 - 0.012,
            z_front, y_bot, y_top, 0.0, "tap-hot",
        )

        # A porcelain WC in each cubicle: the last stall's is the one Paws flushes the bathroom's mess down in Act 1.
        # Both cubicles keep their high-level overhead cast-iron cisterns & copper plumbing.
        pipe_top_y = self.ceil_y - 0.370
        for idx_s, stall_cx in enumerate((0.5 * (x_start + x_mid), 0.5 * (x_mid + x_end))):
            tz = wall + 0.34
            add_lathe(
                body, stall_cx, tz,
                [(0.0, 0.148), (0.04, 0.140), (0.14, 0.104), (0.28, 0.125), (0.38, 0.184), (0.43, 0.194)],
                "porcelain", sides=14, scale_z=1.18,
            )
            add_lathe(body, stall_cx, tz + 0.01, [(0.43, 0.198), (0.46, 0.202), (0.465, 0.172)], "wood-warm", sides=14, scale_z=1.18)
            add_ellipsoid(
                body, (stall_cx, 0.64, wall + 0.14), (0.178, 0.205, 0.020),
                "wood-mid", u_segs=14, v_segs=5, rot_xyz=(-10.0, 0.0, 0.0),
            )

            # Vertical copper flush downpipe with curved brass elbow & wall mounting clips up to cistern!
            add_tube(body, [(stall_cx, 0.36, wall + 0.072), (stall_cx, 2.38, wall + 0.072)], 0.021, "copper", sides=10)
            add_box(body, (stall_cx - 0.034, 2.18, wall + 0.01), (stall_cx + 0.034, 2.22, wall + 0.095), "brass-warm", bevel=0.004)
            # Vertical slim copper feed pipe connecting overhead copper main (at wall + 0.072) straight into cistern!
            add_tube(body, [(stall_cx - 0.18, 2.72, wall + 0.072), (stall_cx - 0.18, pipe_top_y, wall + 0.072)], 0.014, "copper-dark", sides=8)

            # Sculpted Victorian bellied/ogee cast-iron overhead flush cistern tank (lofted profile, NOT a plain box!)
            cis_cz = wall + 0.145
            cis_rings = [
                add_rounded_rect_ring_xz(stall_cx, cis_cz, 0.25, 0.115, 0.035, 2.38, corner_segs=3),
                add_rounded_rect_ring_xz(stall_cx, cis_cz, 0.29, 0.135, 0.040, 2.46, corner_segs=3),
                add_rounded_rect_ring_xz(stall_cx, cis_cz, 0.30, 0.140, 0.038, 2.66, corner_segs=3),
                add_rounded_rect_ring_xz(stall_cx, cis_cz, 0.325, 0.155, 0.035, 2.71, corner_segs=3),
                add_rounded_rect_ring_xz(stall_cx, cis_cz, 0.305, 0.142, 0.035, 2.76, corner_segs=3),
            ]
            add_loft(body, cis_rings, "iron", smooth=True, cap_start=True, cap_end=True, flat_caps=True)
            # Raised cast-iron front relief frame + embossed Victorian brass maker's medallion plaque
            add_bevel_rect_z(body, stall_cx - 0.21, stall_cx + 0.21, 2.47, 2.64, wall + 0.275, wall + 0.296, 0.007, "iron-mid")
            add_bevel_rect_z(body, stall_cx - 0.11, stall_cx + 0.11, 2.51, 2.60, wall + 0.290, wall + 0.306, 0.005, "brass")
            for rvx in (-0.17, 0.17):
                add_ellipsoid(body, (stall_cx + rvx, 2.555, wall + 0.300), (0.010, 0.010, 0.006), "brass-warm", u_segs=6, v_segs=3)
            # Twin graceful S-scrolled cast-iron wall brackets supporting the cistern underneath
            for bx_off in (-0.19, 0.19):
                bx = stall_cx + bx_off
                add_tube(
                    body,
                    [(bx, 2.39, wall + 0.23), (bx, 2.34, wall + 0.17), (bx, 2.25, wall + 0.09), (bx, 2.15, wall + 0.02)],
                    0.015, "iron-light", sides=8,
                )
            # Curved brass flush-lever arm with counterweight ball + hanging chain & ceramic pull handle!
            ch_dir = 1.0 if idx_s == 0 else -1.0
            lx_c = stall_cx + ch_dir * 0.30
            add_tube(
                body,
                [(stall_cx + ch_dir * 0.25, 2.65, wall + 0.15), (stall_cx + ch_dir * 0.28, 2.67, wall + 0.17), (lx_c, 2.58, wall + 0.19)],
                0.011, "brass", sides=8,
            )
            add_ellipsoid(body, (stall_cx + ch_dir * 0.25, 2.65, wall + 0.15), (0.020, 0.020, 0.020), "brass-warm", u_segs=8, v_segs=4)
            add_tube(body, [(lx_c, 2.58, wall + 0.19), (lx_c, 2.26, wall + 0.20)], 0.005, "brass", sides=6)
            add_lathe(
                body, lx_c, wall + 0.20,
                [(2.14, 0.015), (2.17, 0.023), (2.24, 0.016), (2.27, 0.010)],
                "porcelain", sides=10,
            )

        # Circular vintage brass & iron basement exhaust vent fan cleanly below pipes & centered between cisterns!
        fx, fy = x_mid, self.y(104)
        fan_z_r = [
            (wall - 0.004, 0.235),
            (wall + 0.052, 0.235),
            (wall + 0.068, 0.215),
            (wall + 0.068, 0.180),
            (wall + 0.022, 0.180),
        ]
        add_loft(
            body,
            [[(fx + r * math.cos(t), fy + r * math.sin(t), z_v) for t in (2 * math.pi * k / 20 for k in range(20))] for z_v, r in fan_z_r],
            "iron", smooth=True, cap_start=True, cap_end=False,
        )
        add_extrude_z(
            body, wall + 0.010, wall + 0.024,
            [(fx + 0.182 * math.cos(t), fy + 0.182 * math.sin(t)) for t in (2 * math.pi * k / 18 for k in range(18))],
            "ceiling", smooth=False,
        )
        add_ellipsoid(body, (fx, fy, wall + 0.046), (0.042, 0.042, 0.020), "brass-warm", u_segs=12, v_segs=5)
        for k in range(5):
            ang = k * 72.0 + 18.0
            add_box(
                body, (fx + 0.02, fy - 0.030, wall + 0.032), (fx + 0.165, fy + 0.030, wall + 0.044),
                "iron-mid", bevel=0.005, rot_xyz=(20.0, 0.0, ang), pivot=(fx, fy, wall + 0.038),
            )
        for k in range(-2, 3):
            ly = fy + k * 0.064
            span = math.sqrt(max(0.001, 0.185**2 - (k * 0.064) ** 2))
            add_box(body, (fx - span, ly - 0.007, wall + 0.055), (fx + span, ly + 0.007, wall + 0.070), "brass", bevel=0.002)

    # --- Right-hand (last) stall: shut (`hit_last-stall`) & swung-open (`hit_last-stall-open`). ---

    def last_stall(self) -> None:
        """Builds the right-hand cubicle door twice as swappable hotspot nodes:
        - `hit_last-stall`: door shut tight, a toilet plunger leaning against it (all clear of the
          walkable floor).
        - `hit_out-of-order`: on that door, a crooked hand-written 'OUT OF ORDER' taped paper sign
          (Bebas Neue lettering + corner masking tape) and a sagging caution cord: a node of its own,
          drawn only while a hotspot on it is present (from the night the stall gets blocked).
        - `hit_last-stall-open`: the exact same door swung wide open inward (+82 deg) revealing the
          empty stall interior (also completely clear of the walkable floor)."""
        _x_start, x_mid, x_end, z_front, y_bot, y_top, post_w = self._cubicle_metrics()
        dx0 = x_mid + post_w * 0.5 + 0.012
        dx1 = x_end - post_w - 0.012
        dcx = 0.5 * (dx0 + dx1)

        # --- 1) Shut last stall (`hit_last-stall`) ---
        shut = self.room.body()
        self._build_cubicle_door(shut, dx0, dx1, z_front, y_bot, y_top, 0.0, "tap-hot")

        # The OUT OF ORDER sign and cord are a hotspot node of their own (`hit_out-of-order`), so the
        # stall can stand in working order until the night Paws flushes the basement's mess down it.
        sign = self.room.body()
        # Crooked scrappy paper sheet taped across the upper-middle front of the shut door
        tilt = -6.0
        ang = math.radians(tilt)
        # Position slightly left of mathematical door center so the entire sign stays inside cam_main's right edge
        pcx = dcx - 0.06
        pcy = 1.44
        pw, ph = 0.58, 0.40
        pz0, pz1 = z_front + 0.026, z_front + 0.035
        piv = (pcx, pcy, 0.5 * (pz0 + pz1))
        add_box(sign, (pcx - pw * 0.5, pcy - ph * 0.5, pz0), (pcx + pw * 0.5, pcy + ph * 0.5, pz1), "cream", bevel=0.002, rot_xyz=(0.0, 0.0, tilt), pivot=piv)
        # Scrappy hand-drawn red marker top/bottom bars framing the lettering
        add_box(sign, (pcx - pw * 0.42, pcy + ph * 0.36, pz1 - 0.001), (pcx + pw * 0.42, pcy + ph * 0.41, pz1 + 0.004), "poster-red", rot_xyz=(0.0, 0.0, tilt), pivot=piv)
        add_box(sign, (pcx - pw * 0.40, pcy - ph * 0.41, pz1 - 0.001), (pcx + pw * 0.40, pcy - ph * 0.36, pz1 + 0.004), "poster-red", rot_xyz=(0.0, 0.0, tilt), pivot=piv)

        # Four diagonal buff masking-tape strips holding the corners of the crooked sheet
        for sx, sy, tape_ang in (
            (-1.0, 1.0, 38.0),
            (1.0, 1.0, -34.0),
            (-1.0, -1.0, -40.0),
            (1.0, -1.0, 36.0),
        ):
            lx = sx * (pw * 0.47)
            ly = sy * (ph * 0.47)
            tx = pcx + lx * math.cos(ang) - ly * math.sin(ang)
            ty = pcy + lx * math.sin(ang) + ly * math.cos(ang)
            add_box(
                sign,
                (tx - 0.052, ty - 0.017, pz1 - 0.001),
                (tx + 0.052, ty + 0.017, pz1 + 0.007),
                "tape",
                bevel=0.001,
                rot_xyz=(0.0, 0.0, tilt + tape_ang),
                pivot=(tx, ty, pz1 + 0.003),
            )

        # Bebas Neue marker lettering: "OUT OF" / "ORDER" rotated cleanly with the sheet
        def rot_pt(dy: float, z: float) -> Point:
            return (pcx - dy * math.sin(ang), pcy + dy * math.cos(ang), z)

        sign_out = self.room.sign(
            "last-stall-out-of", "OUT OF", "poster-red", 0.115,
            rot_pt(0.068, pz1 + 0.006), turn=(0.0, 0.0, tilt), spacing=1.08,
        )
        sign_order = self.room.sign(
            "last-stall-order", "ORDER", "iron", 0.125,
            rot_pt(-0.068, pz1 + 0.006), turn=(0.0, 0.0, tilt), spacing=1.10,
        )

        # Sagging crimson caution cord with brass anchor hooks across the shut door
        cord_x0, cord_x1 = dx0 - 0.030, dx1 + 0.030
        cord_y = 1.03
        for hx in (cord_x0, cord_x1):
            add_ellipsoid(sign, (hx, cord_y, z_front + 0.024), (0.018, 0.018, 0.014), "brass-warm", u_segs=8, v_segs=4)
        cord_pts = []
        steps = 12
        for i in range(steps + 1):
            u = i / steps
            cx = cord_x0 + (cord_x1 - cord_x0) * u
            sag = 4.0 * u * (1.0 - u)
            cy = cord_y - 0.17 * sag
            cz = z_front + 0.034 + 0.026 * sag
            cord_pts.append((cx, cy, cz))
        add_tube(sign, cord_pts, 0.011, "poster-red", sides=8)
        # Small brass clip collars along the sagging cord
        for u in (0.18, 0.50, 0.82):
            cx = cord_x0 + (cord_x1 - cord_x0) * u
            sag = 4.0 * u * (1.0 - u)
            add_ellipsoid(
                sign, (cx, cord_y - 0.17 * sag, z_front + 0.034 + 0.026 * sag),
                (0.016, 0.016, 0.016), "brass", u_segs=8, v_segs=4,
            )

        # Toilet plunger leaning casually against the lower front of the shut door (well behind walkable z=-2.06)
        pl_x = dx0 + 0.28
        pl_z = z_front + 0.18
        add_lathe(
            shut, pl_x, pl_z,
            [(0.0, 0.080), (0.016, 0.078), (0.055, 0.068), (0.095, 0.044), (0.118, 0.024), (0.132, 0.024)],
            "plunger-rubber", sides=14,
        )
        # Brass ferrule ring & angled turned wood handle leaning cleanly against the shut door face
        handle_top = (pl_x + 0.16, 0.78, z_front + 0.026)
        add_tube(shut, [(pl_x, 0.118, pl_z), handle_top], 0.016, "plunger-wood", sides=10)
        add_ellipsoid(shut, handle_top, (0.018, 0.018, 0.018), "plunger-wood", u_segs=8, v_segs=4)
        add_lathe(shut, pl_x, pl_z, [(0.122, 0.022), (0.145, 0.021)], "brass", sides=10)

        shut_obj = shut.finish("last-stall-shut")
        self.room.hotspot("last-stall", shut_obj, strict=False)
        # Prop place on the last stall's door at handle height (`place_stall-lock`, #950, for object/stall-padlock).
        self.room.place_node("stall-lock", (dx1 - 0.095, 0.72, z_front + 0.010), facing=0)
        sign_obj = sign.finish("last-stall-sign")
        self.room.hotspot("out-of-order", sign_obj, sign_out, sign_order, strict=False)

        # --- 2) Swung-open last stall (`hit_last-stall-open`) ---
        opened = self.room.body()
        # Swing +55 deg inward toward the back wall: visibly open past the center post from
        # cam_main, clearing the back wall tiles and 100% clear of the walkable floor!
        self._build_cubicle_door(
            opened, dx0, dx1, z_front, y_bot, y_top, 55.0, "water-tint", inner_detail=True,
        )
        open_obj = opened.finish("last-stall-open")
        # The WC itself is drawn with the cubicles, so a pick-only proxy over it (`proxy_last-stall-open`)
        # makes the whole toilet the hotspot, not just the open door beside it.
        wc_x, wc_z = 0.5 * (x_mid + x_end), self.wall + 0.34
        wc = self.room.body()
        add_box(wc, (wc_x - 0.21, 0.0, self.wall + 0.02), (wc_x + 0.21, 0.86, wc_z + 0.24), "porcelain")
        self.room.hotspot("last-stall-open", open_obj, wc.finish("proxy_last-stall-open"), strict=False)


main()
