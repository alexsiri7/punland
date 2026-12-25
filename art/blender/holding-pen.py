"""The Holding Pen: the subterranean live-music venue under The Three Crows. A vaulted brick
cellar with timber wainscoting, heavy overhead girders and copper pipes, a recessed brick
stairwell climbing up to the pub on the left, a draped crimson-curtain live stage with marquee
sign, lighting truss, drum kit, vintage mic and twin-stack amp in the centre, and a weathered
green pub bathroom door on the right.

    blender -b --factory-startup --python art/blender/holding-pen.py -- \\
        --out frontend/public/models/scenes/holding-pen.glb \\
        [--previews docs/screenshots/blender/holding-pen]

Built from scratch every run, in glTF axes, metres, placed in scene pixels through `cam_main`
(lib/scene.py) matching frontend/src/content/rooms/holding-pen.json.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

import bpy

from lib.build import Body, Point, blender, limb, ring
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

# STYLE.md's indie-dusk palette and The Three Crows' heritage cellar tones.
COLOURS = {
    # Floor & cellar timber
    "boards": "#3E3129",
    "boards-alt": "#372B24",
    "board-seams": "#271E19",
    "skirting": "#32261F",
    "wainscot": "#44352B",
    "wainscot-field": "#523E32",
    "rail": "#6E4628",
    "moulding": "#2E221B",
    "wood-dark": "#2B1F18",
    "wood-mid": "#6E4628",
    "wood-warm": "#8A5A34",
    # Brick masonry & stone
    "brick": "#6E4038",
    "mortar": "#5A332D",
    "brick-warm": "#7A483D",
    "brick-dark": "#4B2A25",
    "stone": "#5E5A62",
    "stone-dark": "#4A464E",
    # Ceiling, iron & cellar metalwork
    "ceiling": "#26242C",
    "ceiling-seam": "#1D1B22",
    "joists": "#2A1C1A",
    "iron": "#1E1E24",
    "iron-mid": "#34363F",
    "chrome": "#8E8B98",
    "copper": "#9E6248",
    "copper-dark": "#7A4A36",
    "brass": "#C9A86A",
    "brass-warm": "#C99A54",
    "cord": "#16161A",
    "wire": "#1A1820",
    # Pub green, signs & warm light
    "fascia": "#1A2822",
    "door": "#1A2822",
    "door-panel": "#23382F",
    "glazing": "#142019",
    "door-frame": "#2A1C1A",
    "lamp-shade": "#2F4A36",
    "sign-gold": "#E3C58A",
    "window-glow": "#E8B566",
    "bulbs": "#FFE3A0",
    "stair-glow": "#D9A45B",
    "stair-wall": "#8A6648",
    # Stage velvet, gear & props
    "curtain": "#7E2E2B",
    "curtain-deep": "#5A2020",
    "curtain-trim": "#C99A54",
    "stage": "#5E3D26",
    "stage-nosing": "#8A5A34",
    "stage-field": "#6E4628",
    "amp": "#1E1E24",
    "amp-grille": "#4A464E",
    "amp-piping": "#D9CDB4",
    "drum-shell": "#2E3A52",
    "drum-head": "#D9CDB4",
    "cymbal": "#E3C58A",
    "mat": "#4A464E",
    "mat-coir": "#7A624A",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "poster-violet": "#8A7FA8",
    "paper": "#D9CDB4",
    "cream": "#E8E4DC",
    "chalkboard": "#26272E",
    "case-blue": "#3E526A",
    "rug-red": "#6E3230",
    "rug-border": "#4A3A30",
    "rug-gold": "#C99A54",
    "rug-teal": "#4A7A74",
    "tape": "#5E5A62",
    "red-accent": "#C8483B",
    # The crowd (HoldingPen.crowd): Punland's music fans, in dusk-muted coats and fur tones.
    "crowd-coat-blue": "#3E526A",
    "crowd-coat-teal": "#4A7A74",
    "crowd-coat-brick": "#7A483D",
    "crowd-coat-mustard": "#A8823F",
    "crowd-coat-violet": "#5E5578",
    "crowd-coat-green": "#2F4A36",
    "crowd-legs": "#26272E",
    "crowd-fur-ginger": "#B8743E",
    "crowd-fur-grey": "#8E8B98",
    "crowd-fur-brown": "#6E4628",
    "crowd-fur-cream": "#D9CDB4",
    "crowd-fur-black": "#34363F",
    "crowd-beak": "#C99A54",
}

#: The room's sides, in pixels at the back wall: where its side walls stand, MARGIN (3 m) and a
#: little past the edges of the view (lib/scene.py, Room.sides()).
LEFT, RIGHT = -390, 1670


# ---------------------------------------------------------------------------
# Sculpting primitives writing directly into lib.build.Body's bmesh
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
        if pole_start is None and flat_caps and n <= 16:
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
        if pole_end is None and flat_caps and n <= 16:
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
    """Extrudes a closed 2D `(y, z)` profile along X from `x0` to `x1`."""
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
    """Extrudes a closed 2D `(x, y)` profile along Z from `z0` to `z1`."""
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
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned box, optionally chamfered by `bevel` metres on all 12 edges."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    if bevel <= 0.0:
        profile = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return add_extrude_z(body, z0, z1, profile, part, smooth=False, cap=True)
    b = min(bevel, (x1 - x0) * 0.45, (y1 - y0) * 0.45, (z1 - z0) * 0.45)
    eps = min(b * 0.15, 0.0005)

    def ring_at(z: float, bi: float) -> list[Point]:
        ci = max(eps, b - bi)
        return [
            (x0 + bi + ci, y0 + bi, z),
            (x1 - bi - ci, y0 + bi, z),
            (x1 - bi, y0 + bi + ci, z),
            (x1 - bi, y1 - bi - ci, z),
            (x1 - bi - ci, y1 - bi, z),
            (x0 + bi + ci, y1 - bi, z),
            (x0 + bi, y1 - bi - ci, z),
            (x0 + bi, y0 + bi + ci, z),
        ]

    rings = [
        ring_at(z0, b * 0.85),
        ring_at(z0 + b, 0.0),
        ring_at(z1 - b, 0.0),
        ring_at(z1, b * 0.85),
    ]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth, flat_caps=True)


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
    """A front-facing architectural slab with a crisp bevelled front edge."""
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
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
) -> None:
    """Victorian recessed & raised (fielded) wood panel mounted onto a face at `z_base`."""
    t = frame_w
    strips = (
        (x0, x1, y1 - t, y1),
        (x0, x1, y0, y0 + t),
        (x0, x0 + t, y0 + t, y1 - t),
        (x1 - t, x1, y0 + t, y1 - t),
    )
    for sx0, sx1, sy0, sy1 in strips:
        add_bevel_rect_z(
            body, sx0, sx1, sy0, sy1, z_base - 0.002, z_base + recess_d, min(t * 0.35, recess_d * 0.6), part_recess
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
    """Revolves `(y, radius)` around the vertical axis `(cx, cz)`."""
    rings = [
        [
            (cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * scale_z * math.sin(2 * math.pi * i / sides))
            for i in range(sides)
        ]
        for y, r in profile_yr
    ]
    return add_loft(
        body,
        rings,
        part,
        cap_start=cap_bottom,
        cap_end=cap_top,
        smooth=smooth,
        flat_caps=True,
    )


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
    """Lofts a smooth tube along a 3D polyline `spine`."""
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


def add_cylinder_axis(
    body: Body,
    p0: Point,
    p1: Point,
    r0: float,
    r1: float,
    part: str,
    *,
    sides: int = 16,
    smooth: bool = True,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a tapered cylinder between `p0` (radius `r0`) and `p1` (radius `r1`)."""
    return add_tube(
        body,
        [p0, p1],
        [r0, r1],
        part,
        sides=sides,
        smooth=smooth,
        cap_start=cap_start,
        cap_end=cap_end,
    )


def add_hollow_ring(
    body: Body,
    center_fn,
    r_inner: float,
    r_outer: float,
    z0: float,
    z1: float,
    part: str,
    *,
    sides: int = 20,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed hollow cylindrical hoop (4-point rectangular cross-section swept around a circle)
    using `center_fn(lx, ly, lz) -> Point` in the drum's local frame."""
    ring_out0 = [center_fn(r_outer * math.cos(2 * math.pi * k / sides), r_outer * math.sin(2 * math.pi * k / sides), z0) for k in range(sides)]
    ring_out1 = [center_fn(r_outer * math.cos(2 * math.pi * k / sides), r_outer * math.sin(2 * math.pi * k / sides), z1) for k in range(sides)]
    ring_in1 = [center_fn(r_inner * math.cos(2 * math.pi * k / sides), r_inner * math.sin(2 * math.pi * k / sides), z1) for k in range(sides)]
    ring_in0 = [center_fn(r_inner * math.cos(2 * math.pi * k / sides), r_inner * math.sin(2 * math.pi * k / sides), z0) for k in range(sides)]
    # Loop closed tube around the 4 rings by connecting consecutive rings (outer, front lip, inner, back lip)
    faces: list[bmesh.types.BMFace] = []
    for a, b in ((ring_out0, ring_out1), (ring_out1, ring_in1), (ring_in1, ring_in0), (ring_in0, ring_out0)):
        faces.extend(add_loft(body, [a, b], part, cap_start=False, cap_end=False, smooth=smooth))
    return faces


def add_rotated_quad_z(
    body: Body,
    cx: float,
    cy: float,
    w: float,
    h: float,
    z0: float,
    z1: float,
    deg: float,
    part: str,
) -> list[bmesh.types.BMFace]:
    """A small front-facing rectangular slab (like a tilted sticker) rotated `deg` in XY."""
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    hw, hh = w * 0.5, h * 0.5
    corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    prof = [(cx + x * c - y * s, cy + x * s + y * c) for x, y in corners]
    return add_extrude_z(body, z0, z1, prof, part, smooth=False, cap=True)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("holding-pen", COLOURS)
    pen = HoldingPen(room)
    pen.ground()
    pen.walls()
    pen.shell()
    pen.ceiling()
    pen.stairs()
    pen.stage()
    pen.stage_steps()
    pen.stage_rig_and_marquee()
    pen.bathroom_door()
    pen.venue_props()
    pen.crates()
    pen.body.finish("holding-pen")
    pen.crowd()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class HoldingPen:
    """The basement live-music cellar under The Three Crows: vaulted brick shell, girders and
    cellar pipes, recessed stairs up (`hit_stairs`), crimson-curtain live stage with band gear
    (`hit_stage`), green bathroom door (`hit_bathroom-door`), lighting truss, festoons, and club
    wall dressing."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: Back wall plane, matching the placeholder's row 480.
        self.wall = self.lens.depth_at(480)
        #: Stage front edge, matching the placeholder's row 522 (walkable begins at 525).
        self.stage_front = self.lens.depth_at(522)
        #: Ceiling plane at row 40 on the back wall.
        self.top = self.y(40)
        self.body = room.body()

    def y(self, row: float) -> float:
        """Height on the back wall of a scene pixel row."""
        return self.lens.at(640, row, self.wall).y

    def wx(self, px: float) -> float:
        """X position on the back wall of a scene pixel column."""
        return self.lens.at(px, 320, self.wall).x

    # --- Floor & Ground Dressing -----------------------------------------------------------------

    def ground(self) -> None:
        """`floor` mesh (flat at y = 0, ending at FRONT) plus front apron, staggered gig-worn
        dark floorboards, brass thresholds, woven coir mats at both doorways, a flat woven venue
        runner rug in front of the stage, and gaffer-taped stage cable runs."""
        room, lens, wall = self.room, self.lens, self.wall
        room.floor([(-14, wall), (14, wall), (14, FRONT), (-14, FRONT)], "boards")
        body = self.body
        fz = room.front
        body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, fz), (-14, 0, fz)], "boards", UP)

        # Staggered dark basement floorboards with subtle tone alternation & dark seams
        plank_w = 0.48
        seam_w = 0.012
        z, row = wall, 0
        while z < fz:
            z_next = min(fz, z + plank_w)
            offset = -14.0 + (row * 1.55) % 2.9
            x = -14.0
            col = 0
            while x < 14.0:
                p_len = (
                    (offset + 14.0)
                    if col == 0 and offset > -13.6
                    else (2.6 + ((row * 3 + col * 7) % 3) * 0.75)
                )
                x_next = min(14.0, x + p_len)
                if (row + col) % 3 == 0 and x_next - x > 2 * seam_w:
                    body.plate(
                        [
                            (x + seam_w, 0.0012, z + seam_w),
                            (x_next - seam_w, 0.0012, z + seam_w),
                            (x_next - seam_w, 0.0012, z_next - seam_w),
                            (x + seam_w, 0.0012, z_next - seam_w),
                        ],
                        "boards-alt",
                        UP,
                    )
                if x_next < 13.98:
                    body.plate(
                        [
                            (x_next - seam_w * 0.55, 0.0020, z),
                            (x_next + seam_w * 0.55, 0.0020, z),
                            (x_next + seam_w * 0.55, 0.0020, z_next),
                            (x_next - seam_w * 0.55, 0.0020, z_next),
                        ],
                        "board-seams",
                        UP,
                    )
                x = x_next
                col += 1
            body.plate(
                [
                    (-14, 0.0020, z_next - seam_w * 0.5),
                    (14, 0.0020, z_next - seam_w * 0.5),
                    (14, 0.0020, z_next + seam_w * 0.5),
                    (-14, 0.0020, z_next + seam_w * 0.5),
                ],
                "board-seams",
                UP,
            )
            z, row = z_next, row + 1

        # Worn flat woven club runner rug in front of the stage (y=552..602, <= 0.004m thick)
        r_fl = lens.floor(425, 554)
        r_fr = lens.floor(855, 554)
        r_nl = lens.floor(425, 602)
        rx0, rx1 = r_fl.x, r_fr.x
        rz0, rz1 = r_fl.z, r_nl.z
        # Subtle dark woven outline shadow around the runner rug
        body.plate(
            [(rx0 - 0.03, 0.0020, rz0 - 0.03), (rx1 + 0.03, 0.0020, rz0 - 0.03),
             (rx1 + 0.03, 0.0020, rz1 + 0.03), (rx0 - 0.03, 0.0020, rz1 + 0.03)],
            "board-seams",
            UP,
        )
        # Outer dark woven border
        body.plate([(rx0, 0.0026, rz0), (rx1, 0.0026, rz0), (rx1, 0.0026, rz1), (rx0, 0.0026, rz1)], "rug-border", UP)
        # Main muted crimson rug field
        b_x, b_z = 0.09, 0.08
        body.plate(
            [(rx0 + b_x, 0.0031, rz0 + b_z), (rx1 - b_x, 0.0031, rz0 + b_z), (rx1 - b_x, 0.0031, rz1 - b_z), (rx0 + b_x, 0.0031, rz1 - b_z)],
            "rug-red",
            UP,
        )
        # Gold pinstripe inner border
        g_x, g_z = 0.16, 0.14
        for px0, px1, pz0, pz1 in (
            (rx0 + g_x, rx1 - g_x, rz0 + g_z, rz0 + g_z + 0.028),
            (rx0 + g_x, rx1 - g_x, rz1 - g_z - 0.028, rz1 - g_z),
            (rx0 + g_x, rx0 + g_x + 0.028, rz0 + g_z, rz1 - g_z),
            (rx1 - g_x - 0.028, rx1 - g_x, rz0 + g_z, rz1 - g_z),
        ):
            body.plate([(px0, 0.0036, pz0), (px1, 0.0036, pz0), (px1, 0.0036, pz1), (px0, 0.0036, pz1)], "rug-gold", UP)
        # Subtle inner weave motif inside the three woven rug diamond medallions
        rzm = 0.5 * (rz0 + rz1)
        for dx, sx, sz, col_in in (
            (0.0, 0.34, 0.24, "rug-teal"),
            (-0.92, 0.24, 0.17, "rug-gold"),
            (0.92, 0.24, 0.17, "rug-gold"),
        ):
            body.plate(
                [(dx, 0.0036, rzm - sz), (dx + sx, 0.0036, rzm), (dx, 0.0036, rzm + sz), (dx - sx, 0.0036, rzm)],
                "rug-gold",
                UP,
            )
            body.plate(
                [
                    (dx, 0.0040, rzm - sz * 0.62),
                    (dx + sx * 0.62, 0.0040, rzm),
                    (dx, 0.0040, rzm + sz * 0.62),
                    (dx - sx * 0.62, 0.0040, rzm),
                ],
                col_in,
                UP,
            )
            body.plate(
                [
                    (dx, 0.0044, rzm - sz * 0.26),
                    (dx + sx * 0.26, 0.0044, rzm),
                    (dx, 0.0044, rzm + sz * 0.26),
                    (dx - sx * 0.26, 0.0044, rzm),
                ],
                "rug-red" if col_in == "rug-gold" else "paper",
                UP,
            )
        # Cream woven tassels at left & right rug ends
        n_fringe = 12
        for k in range(n_fringe):
            fz = rz0 + 0.04 + (rz1 - rz0 - 0.08) * (k + 0.5) / n_fringe
            for fx0, fx1 in ((rx0 - 0.08, rx0), (rx1, rx1 + 0.08)):
                body.plate(
                    [(fx0, 0.0028, fz - 0.011), (fx1, 0.0028, fz - 0.011), (fx1, 0.0028, fz + 0.011), (fx0, 0.0028, fz + 0.011)],
                    "paper",
                    UP,
                )

        # Neat gaffer-taped stage power cable hugging the stage left side back to the roadie flight case
        st_l = lens.at(368, 522, self.stage_front).x
        fc_x = self.wx(292)
        add_tube(
            body,
            [
                (st_l + 0.02, 0.010, self.stage_front - 0.50),
                (st_l - 0.14, 0.010, self.stage_front - 0.65),
                (0.5 * (st_l + fc_x), 0.010, wall + 0.62),
                (fc_x + 0.16, 0.010, wall + 0.44),
            ],
            0.010,
            "cord",
            sides=6,
            smooth=True,
        )
        for tx, tz in ((st_l - 0.12, self.stage_front - 0.64), (0.5 * (st_l + fc_x), wall + 0.62)):
            body.plate(
                [(tx - 0.045, 0.0033, tz - 0.028), (tx + 0.045, 0.0033, tz - 0.028),
                 (tx + 0.045, 0.0033, tz + 0.028), (tx - 0.045, 0.0033, tz + 0.028)],
                "tape",
                UP,
            )

        # Brass threshold strips & bevelled coir doormats at stairs and bathroom door (behind walkable!)
        for px0, px1 in ((64, 236), (1046, 1194)):
            dx0, dx1 = self.wx(px0), self.wx(px1)
            add_extrude_x(
                body,
                dx0,
                dx1,
                [(0.0, wall + 0.005), (0.010, wall + 0.025), (0.012, wall + 0.072), (0.0, wall + 0.092)],
                "brass",
                smooth=True,
            )
            m0 = lens.floor(px0, 482)
            m1 = lens.floor(px1, 482)
            m2 = lens.floor(px1 + 4, 502)
            m3 = lens.floor(px0 - 4, 502)
            mx0, mx1 = min(m0.x, m3.x), max(m1.x, m2.x)
            mz0, mz1 = m0.z, m2.z
            add_box(body, (mx0, 0.0, mz0), (mx1, 0.012, mz1), "mat", bevel=0.005)
            pad = 0.065
            add_box(body, (mx0 + pad, 0.006, mz0 + pad * 0.65), (mx1 - pad, 0.016, mz1 - pad * 0.65), "mat-coir", bevel=0.004)
            for k in range(4):
                rz = mz0 + pad * 0.85 + (mz1 - mz0 - 1.7 * pad) * (k + 0.5) / 4
                body.plate(
                    [(mx0 + pad + 0.03, 0.017, rz - 0.006), (mx1 - pad - 0.03, 0.017, rz - 0.006),
                     (mx1 - pad - 0.03, 0.017, rz + 0.006), (mx0 + pad + 0.03, 0.017, rz + 0.006)],
                    "wood-mid",
                    UP,
                )

    # --- Brick Walls, Archways & Wainscoting -----------------------------------------------------

    def shell(self) -> None:
        """The rest of the closed set (#232): the side walls at LEFT and RIGHT and the plain front
        wall behind the camera, in brick, with the floor and ceiling carried to them. The right
        wall, which the close-up on the stage looks at, gets the back wall's wainscot, a cellar
        door, two framed gig photos and a poster; the left one the wainscot only."""
        room, body, wall = self.room, self.body, self.wall
        left, right = self.wx(LEFT), self.wx(RIGHT)
        sides = room.sides(wall)
        if left > sides[0] or right < sides[1]:
            raise ValueError(f"the side walls {left:.2f}, {right:.2f} are inside {sides}")
        room.shell(body, left, right, wall, self.top, "brick-dark", floor="boards", ceiling="ceiling")
        rail, skirting = self.y(384), self.y(460)
        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "door",
            "door-panel": "door-panel",
            "handle": "brass",
            "frame": "wood-dark",
            "picture": "paper",
            "poster": "poster-teal",
            "poster-mark": "cream",
        }
        trim = {key: parts[key] for key in ("wainscot", "rail", "skirting")}
        room.dress(body, left, wall, 1.0, trim, rail, skirting)
        room.dress(body, right, wall, -1.0, parts, rail, skirting, door=2.2, pictures=(0.6, 3.8), poster=5.2)

        # Rich gig-photo & poster artwork inside the right-wall frames (so closeup-bartender.png
        # has real framed live-music photography instead of blank gray squares!)
        for f_idx, z_off in enumerate((0.6, 3.8)):
            pz0, pz1 = wall + z_off + 0.08, wall + z_off + 0.62
            add_box(body, (right - 0.056, 1.64, pz0), (right - 0.048, 2.26, pz1), "chalkboard", bevel=0.0)
            # Warm diagonal stage spotlight cone & velvet backdrop
            add_box(body, (right - 0.060, 1.72, pz0 + 0.06), (right - 0.053, 2.20, pz1 - 0.06), "curtain-deep" if f_idx == 0 else "case-blue", bevel=0.0)
            add_box(body, (right - 0.064, 1.72, pz0 + 0.16), (right - 0.058, 2.18, pz1 - 0.16), "window-glow", bevel=0.0)
            # Stylized dark guitarist / microphone silhouette in front of the stage light
            add_box(body, (right - 0.068, 1.72, 0.5 * (pz0 + pz1) - 0.05), (right - 0.062, 2.08, 0.5 * (pz0 + pz1) + 0.05), "iron", bevel=0.0)
            add_box(body, (right - 0.068, 2.08, 0.5 * (pz0 + pz1) - 0.04), (right - 0.062, 2.16, 0.5 * (pz0 + pz1) + 0.04), "iron", bevel=0.0)
            # Gold caption plate at bottom of mat
            add_box(body, (right - 0.064, 1.66, pz0 + 0.14), (right - 0.056, 1.69, pz1 - 0.14), "sign-gold", bevel=0.0)

        # Upgrade the right-wall teal gig poster with bold red header, gold star & date bars
        ppz0, ppz1 = wall + 5.2, wall + 5.8
        add_box(body, (right - 0.028, 2.04, ppz0 + 0.05), (right - 0.018, 2.20, ppz1 - 0.05), "poster-red", bevel=0.0)
        add_box(body, (right - 0.028, 1.54, ppz0 + 0.09), (right - 0.018, 1.62, ppz1 - 0.09), "sign-gold", bevel=0.0)
        add_box(body, (right - 0.028, 1.44, ppz0 + 0.12), (right - 0.018, 1.50, ppz1 - 0.12), "iron", bevel=0.0)

        # Warm glowing cellar wall sconces on the right wall
        for sc_z in (wall + 1.65, wall + 4.85):
            add_box(body, (right - 0.04, 1.92, sc_z - 0.05), (right, 2.10, sc_z + 0.05), "iron", bevel=0.006)
            add_lathe(body, right - 0.14, sc_z, [(1.98, 0.045), (2.06, 0.095), (2.11, 0.035)], "lamp-shade", sides=10)
            add_ellipsoid(body, (right - 0.14, 1.97, sc_z), (0.042, 0.052, 0.042), "bulbs", u_segs=8, v_segs=5)

        # Front wall (facing -Z toward reverse.png): full wainscot, dado rail, skirting, timber
        # cellar posts, marquee sign, flanking gig posters, sconces & FOH sound-mixing desk!
        fz = room.front
        add_box(body, (left, 0.0, fz - 0.034), (right, rail, fz), "wainscot", bevel=0.0)
        add_box(body, (left, rail - 0.04, fz - 0.085), (right, rail + 0.055, fz), "rail", bevel=0.008)
        add_box(body, (left, 0.0, fz - 0.062), (right, skirting, fz), "skirting", bevel=0.006)
        # Fielded dark timber wainscot bays across the front wall
        fx = left + 0.30
        while fx + 0.72 < right - 0.20:
            fx1 = fx + 0.66
            add_box(body, (fx, skirting + 0.05, fz - 0.046), (fx1, rail - 0.08, fz - 0.030), "moulding", bevel=0.004)
            add_box(body, (fx + 0.05, skirting + 0.10, fz - 0.054), (fx1 - 0.05, rail - 0.13, fz - 0.040), "wainscot-field", bevel=0.006)
            fx = fx1 + 0.14
        # Exposed heavy vertical cellar timber posts along the front wall
        for post_x in (-4.4, -2.0, 2.0, 4.4):
            add_box(body, (post_x - 0.11, 0.0, fz - 0.18), (post_x + 0.11, self.top, fz), "joists", bevel=0.010)
        # Overhead ceiling cross-joist beam along the front wall
        add_box(body, (left, self.top - 0.22, fz - 0.22), (right, self.top, fz), "joists", bevel=0.010)

        # Marquee board over the FOH sound desk: "LIVE MUSIC NIGHTLY" / "THE HOLDING PEN"
        add_box(body, (-1.62, 1.82, fz - 0.08), (1.62, 2.54, fz), "sign-gold", bevel=0.010)
        add_box(body, (-1.54, 1.90, fz - 0.09), (1.54, 2.46, fz - 0.05), "fascia", bevel=0.0)
        for bx in (-1.42, -1.06, -0.70, -0.34, 0.0, 0.34, 0.70, 1.06, 1.42):
            for by in (1.86, 2.50):
                add_ellipsoid(body, (bx, by, fz - 0.095), (0.022, 0.022, 0.018), "bulbs", u_segs=6, v_segs=4)
        room.sign("hp-front-title", "LIVE MUSIC NIGHTLY", "sign-gold", 0.21, (0.0, 2.24, fz - 0.098), turn=(0.0, 180.0, 0.0), spacing=1.08)
        room.sign("hp-front-sub", "SOUND DESK · KEEP CLEAR", "cream", 0.105, (0.0, 1.99, fz - 0.098), turn=(0.0, 180.0, 0.0), spacing=1.10)

        # Flanking gig posters & warm green-shaded pub sconces on the front wall
        for side_x, bg_mat, bar_mat in ((-3.20, "poster-red", "cream"), (3.20, "poster-teal", "sign-gold")):
            add_box(body, (side_x - 0.44, 1.56, fz - 0.045), (side_x + 0.44, 2.54, fz), "wood-dark", bevel=0.007)
            add_box(body, (side_x - 0.38, 1.62, fz - 0.052), (side_x + 0.38, 2.48, fz - 0.032), "paper", bevel=0.0)
            add_box(body, (side_x - 0.32, 2.18, fz - 0.058), (side_x + 0.32, 2.42, fz - 0.048), bg_mat, bevel=0.0)
            add_box(body, (side_x - 0.26, 1.78, fz - 0.058), (side_x + 0.26, 2.10, fz - 0.048), "chalkboard", bevel=0.0)
            add_box(body, (side_x - 0.18, 1.68, fz - 0.058), (side_x + 0.18, 1.74, fz - 0.048), bar_mat, bevel=0.0)
        for sc_x in (-2.0, 2.0):
            add_lathe(body, sc_x, fz - 0.26, [(2.06, 0.05), (2.15, 0.11), (2.21, 0.04)], "lamp-shade", sides=10)
            add_ellipsoid(body, (sc_x, 2.04, fz - 0.26), (0.045, 0.055, 0.045), "bulbs", u_segs=8, v_segs=5)

        # Front-of-House sound-engineer mixing desk & twin stacked PA cabinets against the front wall
        add_box(body, (-1.15, 0.0, fz - 0.78), (1.15, 0.92, fz - 0.08), "wood-dark", bevel=0.012)
        add_box(body, (-1.20, 0.90, fz - 0.84), (1.20, 0.98, fz - 0.06), "stage-nosing", bevel=0.010)
        # Sloped 16-channel mixing console chassis sitting on top of the desk
        add_box(body, (-0.84, 0.98, fz - 0.72), (0.84, 1.12, fz - 0.18), "amp", bevel=0.012)
        add_box(body, (-0.76, 1.11, fz - 0.64), (0.76, 1.15, fz - 0.24), "iron-mid", bevel=0.006)
        # Rows of glowing amber VU meters & channel fader strips
        for ch_i in range(8):
            cx_f = -0.63 + ch_i * 0.18
            add_box(body, (cx_f - 0.02, 1.14, fz - 0.56), (cx_f + 0.02, 1.17, fz - 0.36), "chrome", bevel=0.003)
            add_box(body, (cx_f - 0.03, 1.14, fz - 0.30), (cx_f + 0.03, 1.18, fz - 0.24), "bulbs" if ch_i % 3 == 0 else "poster-red", bevel=0.002)
        # Twin flanking PA monitor stacks beside the sound desk
        for sp_x in (-1.58, 1.58):
            add_box(body, (sp_x - 0.30, 0.0, fz - 0.62), (sp_x + 0.30, 1.12, fz - 0.10), "amp", bevel=0.014)
            add_box(body, (sp_x - 0.24, 0.10, fz - 0.64), (sp_x + 0.24, 1.02, fz - 0.59), "amp-grille", bevel=0.006)
            add_box(body, (sp_x - 0.26, 0.08, fz - 0.65), (sp_x + 0.26, 0.12, fz - 0.60), "amp-piping", bevel=0.003)
            add_box(body, (sp_x - 0.26, 1.00, fz - 0.65), (sp_x + 0.26, 1.04, fz - 0.60), "amp-piping", bevel=0.003)

    def walls(self) -> None:
        """Exposed Victorian cellar brick wall with a genuine recessed opening for the stairwell,
        3D relief stretcher-bond accent bricks, brick pilasters and soldier-course arches framing
        the live stage bay, and fielded dark timber wainscoting with contoured dado rail."""
        body, wall = self.body, self.wall
        w_left, w_right = self.wx(LEFT), self.wx(RIGHT)
        ceil_y = self.top

        # Stairwell aperture bounds (matches hit_stairs x=60..240, y=150..480)
        st_x0, st_x1 = self.wx(64), self.wx(236)
        st_top = self.y(152)

        # Solid masonry wall sections (0.30 m thick) with real stairwell portal cut out
        for x0, x1, y0, y1 in (
            (w_left, st_x0, 0.0, ceil_y),
            (st_x0, st_x1, st_top, ceil_y),
            (st_x1, w_right, 0.0, ceil_y),
        ):
            add_box(body, (x0, y0, wall - 0.30), (x1, y1, wall), "brick")

        # Recessed horizontal mortar joint lines across exposed brick above wainscoting
        dado_y = self.y(382)
        course_h = 0.125
        y = dado_y + 0.04
        while y < ceil_y - 0.05:
            spans = (
                [(w_left, st_x0), (st_x1, w_right)]
                if y < st_top + 0.02
                else [(w_left, w_right)]
            )
            for sx0, sx1 in spans:
                add_box(body, (sx0, y - 0.005, wall - 0.002), (sx1, y + 0.005, wall + 0.005), "mortar")
            y += course_h

        # 3D bevelled relief stretcher-bond accent bricks catching upper-left toon light
        bath_x0, bath_x1 = self.wx(1030), self.wx(1210)
        stage_x0, stage_x1 = self.wx(366), self.wx(914)
        board_x0, board_x1 = self.wx(930), self.wx(1022)
        board_y0, board_y1 = self.y(276), self.y(158)
        poster_x0, poster_x1 = self.wx(246), self.wx(346)
        poster_y0, poster_y1 = self.y(352), self.y(182)

        brick_len = 0.275
        brick_h = course_h - 0.014
        y = dado_y + 0.04 + 0.007
        row_i = 0
        while y + brick_h < ceil_y - 0.08:
            stagger = (row_i % 2) * (brick_len * 0.5)
            x = self.wx(-20) + stagger
            col_i = 0
            while x + brick_len < self.wx(1300):
                hval = (row_i * 41 + col_i * 23 + (row_i ^ col_i) * 13) % 29
                if hval in (2, 7, 13, 19, 25):
                    bx0, bx1 = x, x + brick_len - 0.014
                    by0, by1 = y, y + brick_h
                    in_stairs = bx1 > st_x0 - 0.12 and bx0 < st_x1 + 0.12 and by0 < st_top + 0.22
                    in_stage = bx1 > stage_x0 - 0.10 and bx0 < stage_x1 + 0.10 and by0 < self.y(130)
                    in_bath = bx1 > bath_x0 and bx0 < bath_x1 and by0 < self.y(108)
                    in_board = bx1 > board_x0 and bx0 < board_x1 and by1 > board_y0 and by0 < board_y1
                    in_posters = bx1 > poster_x0 and bx0 < poster_x1 and by1 > poster_y0 and by0 < poster_y1
                    if not (in_stairs or in_stage or in_bath or in_board or in_posters):
                        tone = "brick-warm" if hval in (2, 13, 25) else "brick-dark"
                        depth_out = 0.015 if tone == "brick-warm" else 0.011
                        add_bevel_rect_z(body, bx0, bx1, by0, by1, wall - 0.004, wall + depth_out, 0.005, tone)
                x += brick_len
                col_i += 1
            y += course_h
            row_i += 1

        # Substantial cellar brick piers framing the widened full-band stage bay and outer wall bays
        pier_specs = (
            (self.wx(22), 0.115),
            (self.wx(362), 0.125),
            (self.wx(918), 0.125),
            (self.wx(1248), 0.115),
        )
        for px, pw in pier_specs:
            # Stone plinth base
            add_bevel_rect_z(body, px - pw * 1.18, px + pw * 1.18, 0.0, dado_y + 0.04, wall - 0.01, wall + 0.105, 0.014, "stone-dark")
            # Brick pier shaft
            add_bevel_rect_z(body, px - pw, px + pw, dado_y, ceil_y - 0.12, wall - 0.01, wall + 0.082, 0.012, "brick-dark")
            # Alternating raised quoin brick blocks up the pier shaft
            qy = dado_y + 0.10
            qi = 0
            while qy + 0.16 < ceil_y - 0.24:
                qw = pw * (1.08 if qi % 2 == 0 else 0.92)
                tone = "brick-warm" if qi % 2 == 0 else "brick"
                add_bevel_rect_z(body, px - qw, px + qw, qy, qy + 0.145, wall + 0.068, wall + 0.100, 0.008, tone)
                qy += 0.205
                qi += 1
            # Heavy stone & dark-timber pier capital under the ceiling girders
            add_bevel_rect_z(body, px - pw * 1.28, px + pw * 1.28, ceil_y - 0.24, ceil_y - 0.15, wall - 0.01, wall + 0.115, 0.014, "stone")
            add_bevel_rect_z(body, px - pw * 1.42, px + pw * 1.42, ceil_y - 0.15, ceil_y - 0.05, wall - 0.01, wall + 0.145, 0.014, "wood-dark")

        # Segmented cellar brick arch header springing cleanly above 'THE HOLDING PEN' marquee!
        arch_x0, arch_x1 = self.wx(374), self.wx(906)
        arch_base_y = self.y(132)
        arch_rise = 0.25
        n_voussoirs = 23
        for k in range(n_voussoirs):
            t0 = k / n_voussoirs
            t1 = (k + 1) / n_voussoirs
            tm = 0.5 * (t0 + t1)
            vx0 = arch_x0 + (arch_x1 - arch_x0) * t0 + 0.004
            vx1 = arch_x0 + (arch_x1 - arch_x0) * t1 - 0.004
            lift = arch_rise * math.sin(math.pi * tm)
            is_key = k == n_voussoirs // 2
            vh = 0.20 if is_key else 0.150
            tone = "stone" if is_key else ("brick-warm" if k % 2 == 0 else "mortar")
            dz = 0.058 if is_key else 0.038
            add_bevel_rect_z(
                body,
                vx0,
                vx1,
                arch_base_y + lift - (0.02 if is_key else 0.0),
                arch_base_y + lift + vh,
                wall - 0.01,
                wall + dz,
                0.007,
                tone,
            )

        # Soldier-course brick lintel arches above the stairwell and bathroom door
        for lx0_px, lx1_px, ly_top_px in ((56, 244, 146), (1034, 1206, 146)):
            lx0, lx1 = self.wx(lx0_px), self.wx(lx1_px)
            ly = self.y(ly_top_px)
            n_sol = 11
            sw = (lx1 - lx0) / n_sol
            for k in range(n_sol):
                is_key = k == n_sol // 2
                mid_lift = 0.028 if is_key else (0.010 if abs(k - n_sol // 2) == 1 else 0.0)
                tone = "stone" if is_key else ("brick-warm" if k % 2 == 0 else "mortar")
                add_bevel_rect_z(
                    body,
                    lx0 + k * sw + 0.004,
                    lx0 + (k + 1) * sw - 0.004,
                    ly + 0.008,
                    ly + 0.155 + mid_lift,
                    wall - 0.01,
                    wall + (0.044 if is_key else 0.028),
                    0.007,
                    tone,
                )

        # Lower cellar timber wainscoting cleanly broken at stairs, widened stage, and bathroom door
        wain_top = self.y(384)
        skirt_top = self.y(460)
        for sx0_px, sx1_px in ((LEFT, 56), (244, 358), (922, 1034), (1206, RIGHT)):
            sx0, sx1 = self.wx(sx0_px), self.wx(sx1_px)
            add_box(body, (sx0, 0.0, wall - 0.005), (sx1, wain_top, wall + 0.032), "wainscot")
            # Contoured Victorian dado rail
            rail_prof = [
                (wain_top - 0.055, wall),
                (wain_top - 0.055, wall + 0.048),
                (wain_top - 0.030, wall + 0.058),
                (wain_top - 0.008, wall + 0.080),
                (wain_top + 0.020, wall + 0.088),
                (wain_top + 0.052, wall + 0.082),
                (wain_top + 0.068, wall + 0.058),
                (wain_top + 0.072, wall),
            ]
            add_extrude_x(body, sx0 - 0.015, sx1 + 0.015, rail_prof, "rail", smooth=True)
            add_box(body, (sx0, wain_top - 0.068, wall + 0.030), (sx1, wain_top - 0.048, wall + 0.046), "moulding")
            # Stepped skirting board
            skirt_prof = [
                (0.0, wall),
                (0.0, wall + 0.066),
                (skirt_top * 0.72, wall + 0.066),
                (skirt_top * 0.92, wall + 0.054),
                (skirt_top + 0.024, wall + 0.034),
                (skirt_top + 0.024, wall),
            ]
            add_extrude_x(body, sx0, sx1, skirt_prof, "skirting", smooth=False)

        # Fielded Victorian wainscot panels in the exposed bays
        panel_y0 = skirt_top + 0.055
        panel_y1 = wain_top - 0.095
        for px0, px1 in ((256, 344), (936, 1022), (1216, 1296)):
            add_fielded_panel(
                body,
                self.wx(px0),
                self.wx(px1),
                panel_y0,
                panel_y1,
                wall + 0.032,
                frame_w=0.028,
                recess_d=0.015,
                field_out=0.015,
                field_bevel=0.011,
                part_recess="moulding",
                part_field="wainscot-field",
            )

    # --- Cellar Ceiling, Girders & Exposed Heating Pipes -----------------------------------------

    def ceiling(self) -> None:
        """Downward-facing planked dark cellar ceiling (single-sided so key light illuminates the
        room), heavy chamfered girders aligned with the brick piers, carved corbels, riveted iron
        straps, and horizontal copper basement pipes with flanges, clamps and a red gate valve."""
        body, wall, top = self.body, self.wall, self.top
        # Single-sided downward ceiling plate
        body.plate([(-14, top, wall), (14, top, wall), (14, top, 4.0), (-14, top, 4.0)], "ceiling", (0, -1, 0))
        z = wall + 0.55
        while z < 3.5:
            body.plate(
                [(-14, top - 0.004, z), (14, top - 0.004, z), (14, top - 0.004, z + 0.024), (-14, top - 0.004, z + 0.024)],
                "ceiling-seam",
                (0, -1, 0),
            )
            z += 0.56

        # Chamfered timber wall-plate beam along the top of the back wall
        w_left, w_right = self.wx(LEFT), self.wx(RIGHT)
        beam_prof = [
            (top, wall - 0.02),
            (top - 0.140, wall - 0.02),
            (top - 0.140, wall + 0.125),
            (top - 0.100, wall + 0.175),
            (top, wall + 0.175),
        ]
        add_extrude_x(body, w_left, w_right, beam_prof, "joists", smooth=False)
        add_extrude_x(
            body,
            w_left,
            w_right,
            [(top - 0.140, wall), (top - 0.178, wall), (top - 0.178, wall + 0.070), (top - 0.140, wall + 0.108)],
            "wood-dark",
        )

        # Four heavy chamfered cellar girders aligned cleanly over the brick piers
        joist_w = 0.185
        joist_h = 0.285
        cham = 0.036
        for x_px in (22, 362, 918, 1248):
            cx = self.lens.at(x_px, 40, wall).x
            hw = joist_w * 0.5
            j_prof = [
                (cx - hw, top),
                (cx - hw, top - joist_h + cham),
                (cx - hw + cham, top - joist_h),
                (cx + hw - cham, top - joist_h),
                (cx + hw, top - joist_h + cham),
                (cx + hw, top),
            ]
            add_extrude_z(body, wall, 4.0, j_prof, "joists", smooth=False)

            # Curved timber corbel bracket into the pier capital
            cw = hw * 0.80
            corbel_yz = [
                (top - joist_h + 0.02, wall),
                (top - joist_h - 0.26, wall),
                (top - joist_h - 0.24, wall + 0.05),
                (top - joist_h - 0.16, wall + 0.08),
                (top - joist_h - 0.08, wall + 0.14),
                (top - joist_h - 0.02, wall + 0.22),
                (top - joist_h + 0.02, wall + 0.27),
            ]
            add_extrude_x(body, cx - cw, cx + cw, corbel_yz, "wood-dark", smooth=False)

            # Riveted wrought-iron strap collar & brass bolt heads
            sw = hw + 0.013
            s_prof = [
                (cx - sw, top - 0.02),
                (cx - sw, top - joist_h + cham - 0.008),
                (cx - sw + cham, top - joist_h - 0.012),
                (cx + sw - cham, top - joist_h - 0.012),
                (cx + sw, top - joist_h + cham - 0.008),
                (cx + sw, top - 0.02),
            ]
            add_extrude_z(body, wall + 0.22, wall + 0.33, s_prof, "iron", smooth=False)
            for side in (-1, 1):
                for by in (top - 0.09, top - 0.19):
                    add_ellipsoid(
                        body,
                        (cx + side * (sw + 0.005), by, wall + 0.275),
                        (0.012, 0.016, 0.016),
                        "brass-warm",
                        u_segs=8,
                        v_segs=4,
                    )

        # Exposed twin basement cellar pipes running across the upper wall below the cornice beam
        p_x0, p_x1 = self.wx(-40), self.wx(1320)
        py_hi = top - 0.255
        py_lo = top - 0.365
        pz = wall + 0.118
        add_tube(body, [(p_x0, py_hi, pz), (p_x1, py_hi, pz)], 0.032, "copper", sides=10, smooth=True)
        add_tube(body, [(p_x0, py_lo, pz - 0.015), (p_x1, py_lo, pz - 0.015)], 0.024, "iron-mid", sides=10, smooth=True)
        # Pipe saddle clamps, joints & brass collars along the horizontal run
        for cpx in (90, 200, 320, 520, 640, 760, 940, 1080, 1185):
            cx = self.wx(cpx)
            add_tube(body, [(cx - 0.028, py_hi, pz), (cx + 0.028, py_hi, pz)], 0.044, "copper-dark", sides=10, smooth=True)
            add_box(body, (cx - 0.016, py_hi - 0.05, wall), (cx + 0.016, py_hi + 0.05, pz + 0.02), "iron")
            add_tube(body, [(cx - 0.024, py_lo, pz - 0.015), (cx + 0.024, py_lo, pz - 0.015)], 0.034, "brass-warm", sides=8, smooth=True)
            add_box(body, (cx - 0.014, py_lo - 0.04, wall), (cx + 0.014, py_lo + 0.04, pz), "iron")

        # Vintage crimson cast-iron gate valve handwheel on the upper copper pipe (left bay, x=282)
        vx = self.wx(282)
        add_tube(body, [(vx, py_hi, pz), (vx, py_hi, pz + 0.095)], 0.016, "brass", sides=8, smooth=True)
        # Circular handwheel rim made of tube ring
        wheel_pts = [
            (vx + 0.072 * math.cos(2 * math.pi * k / 14), py_hi + 0.072 * math.sin(2 * math.pi * k / 14), pz + 0.095)
            for k in range(15)
        ]
        add_tube(body, wheel_pts, 0.011, "red-accent", sides=6, smooth=True)
        for ang_d in (0, 90):
            a = math.radians(ang_d)
            add_tube(
                body,
                [
                    (vx - 0.068 * math.cos(a), py_hi - 0.068 * math.sin(a), pz + 0.095),
                    (vx + 0.068 * math.cos(a), py_hi + 0.068 * math.sin(a), pz + 0.095),
                ],
                0.008,
                "red-accent",
                sides=6,
            )
        add_ellipsoid(body, (vx, py_hi, pz + 0.102), (0.018, 0.018, 0.014), "brass", u_segs=8, v_segs=4)

        # Vertical copper riser pipe dropping down the far-right wall (x=1226)
        rx = self.wx(1226)
        add_tube(body, [(rx, 0.0, pz), (rx, py_hi, pz)], 0.028, "copper", sides=10, smooth=True)
        add_ellipsoid(body, (rx, py_hi, pz), (0.045, 0.045, 0.045), "copper-dark", u_segs=10, v_segs=6)
        for ry in (0.65, 1.45, 2.25):
            add_tube(body, [(rx, ry - 0.02, pz), (rx, ry + 0.02, pz)], 0.038, "brass-warm", sides=10, smooth=True)
            add_box(body, (rx - 0.035, ry - 0.016, wall), (rx + 0.035, ry + 0.016, pz + 0.01), "iron")

    # --- Recessed Cellar Stairwell (`hit_stairs`) ------------------------------------------------

    def stairs(self) -> None:
        """The recessed brick-and-timber cellar stairwell climbing up to The Three Crows
        (`hit_stairs`, matching placeholder bounds x=60..240, y=150..480): heavy bevelled timber
        portal frame, enclosed brick stairwell shaft receding into -Z, 8 ascending oak-and-brass
        steps leading to a warm sunlit/pub-lit upper landing, wrought-iron handrail, and caged
        industrial bulkhead lamp."""
        body_shell = self.body
        stairs = self.room.body()
        wall = self.wall
        m = self.lens.metres(wall)

        # Outer frame spans x=60..240, y=150..480 (matching placeholder hit_stairs)
        ox0, ox1 = self.wx(60), self.wx(240)
        oy_bot, oy_top = 0.0, self.y(150)
        frame_w = 0.105
        ix0, ix1 = ox0 + frame_w, ox1 - frame_w
        iy_top = oy_top - frame_w

        # Outer bevelled dark-timber portal jambs & stepped Victorian lintel cornice
        for fx0, fx1, fy0, fy1 in (
            (ox0, ix0, oy_bot, oy_top),
            (ix1, ox1, oy_bot, oy_top),
            (ox0 - 0.025, ox1 + 0.025, iy_top, oy_top + 0.035),
        ):
            add_bevel_rect_z(stairs, fx0, fx1, fy0, fy1, wall - 0.08, wall + 0.072, 0.012, "door-frame")
        # Moulded inner stop bead framing the opening
        for sx0, sx1, sy0, sy1 in (
            (ix0 - 0.01, ix0 + 0.026, oy_bot, iy_top),
            (ix1 - 0.026, ix1 + 0.01, oy_bot, iy_top),
            (ix0, ix1, iy_top - 0.026, iy_top + 0.01),
        ):
            add_bevel_rect_z(stairs, sx0, sx1, sy0, sy1, wall - 0.14, wall + 0.042, 0.006, "wood-dark")

        # Enclosed recessed steep Victorian cellar stairwell shaft (1.18 m deep: realistic steep steps + tight bounds!)
        z_back = wall - 1.18
        shaft_top = oy_top
        # Outer brick stairwell housing & dark stone roof cap on body_shell (clean in overview.png!)
        add_box(body_shell, (ox0 - 0.12, 0.0, z_back - 0.18), (ox0 + 0.04, shaft_top + 0.12, wall - 0.04), "brick-dark")
        add_box(body_shell, (ox1 - 0.04, 0.0, z_back - 0.18), (ox1 + 0.12, shaft_top + 0.12, wall - 0.04), "brick-dark")
        add_box(body_shell, (ox0 - 0.14, shaft_top + 0.02, z_back - 0.20), (ox1 + 0.14, shaft_top + 0.16, wall - 0.02), "stone-dark")
        add_box(body_shell, (ox0 - 0.12, 0.0, z_back - 0.20), (ox1 + 0.12, shaft_top + 0.12, z_back - 0.04), "brick-dark")

        # Interior stairwell walls: sloped Victorian dado wainscoting following the rake of the stairs!
        # Left wall (x = ix0): sloped timber lower dado + diagonal oak dado rail + warm lit upper plaster!
        y_dado_lo, y_dado_hi = 0.78, min(iy_top - 0.16, 1.98)
        z_in_front, z_in_back = wall - 0.02, z_back
        # Lower sloped dark dado panel on left & right inner stairwell walls
        for sx0, sx1 in ((ix0 - 0.04, ix0), (ix1, ix1 + 0.04)):
            dado_yz = [(0.0, z_in_back), (0.0, z_in_front), (y_dado_lo, z_in_front), (y_dado_hi, z_in_back)]
            add_extrude_x(stairs, sx0, sx1, dado_yz, "wainscot", smooth=False)
            upper_yz = [(y_dado_lo, z_in_front), (iy_top, z_in_front), (iy_top, z_in_back), (y_dado_hi, z_in_back)]
            add_extrude_x(stairs, sx0, sx1, upper_yz, "stair-wall", smooth=False)
        # Sloped oak dado cap rail running diagonally up the left stairwell wall!
        add_tube(
            stairs,
            [(ix0 + 0.012, y_dado_lo + 0.01, z_in_front - 0.02), (ix0 + 0.012, y_dado_hi + 0.01, z_in_back + 0.02)],
            0.024,
            "rail",
            sides=8,
            smooth=False,
        )
        add_box(stairs, (ix0, iy_top - 0.04, z_back), (ix1, iy_top + 0.02, wall - 0.02), "brick-dark")
        # Solid back landing wall inside hit_stairs so clicking centre (150, 315) always hits!
        add_box(stairs, (ix0, 0.0, z_back - 0.04), (ix1, iy_top, z_back), "stair-wall")
        # Glowing open upper pub doorway silhouette at the top of the steep stairs (with transom bars!)
        land_y = 1.56
        add_box(stairs, (ix0 + 0.10, land_y, z_back - 0.01), (ix1 - 0.10, iy_top - 0.06, z_back + 0.03), "window-glow")
        add_box(stairs, (ix0 + 0.17, land_y + 0.04, z_back + 0.01), (ix1 - 0.17, iy_top - 0.11, z_back + 0.044), "bulbs")
        add_box(stairs, (ix0 + 0.04, land_y, z_back + 0.01), (ix0 + 0.13, iy_top - 0.04, z_back + 0.06), "fascia")
        add_box(stairs, (ix1 - 0.13, land_y, z_back + 0.01), (ix1 - 0.04, iy_top - 0.04, z_back + 0.06), "fascia")
        add_box(stairs, (ix0 + 0.04, iy_top - 0.13, z_back + 0.01), (ix1 - 0.04, iy_top - 0.04, z_back + 0.06), "fascia")
        add_box(stairs, (ix0 + 0.10, iy_top - 0.34, z_back + 0.02), (ix1 - 0.10, iy_top - 0.29, z_back + 0.056), "fascia")
        mid_st_x = 0.5 * (ix0 + ix1)
        add_box(stairs, (mid_st_x - 0.016, iy_top - 0.30, z_back + 0.02), (mid_st_x + 0.016, iy_top - 0.08, z_back + 0.056), "fascia")
        # Tiny vintage pub gig flyer pinned cleanly ABOVE the sloped oak dado rail on left inner stairwell wall!
        add_box(stairs, (ix0, 1.62, wall - 0.56), (ix0 + 0.014, 1.92, wall - 0.30), "paper")
        add_box(stairs, (ix0 + 0.008, 1.82, wall - 0.53), (ix0 + 0.018, 1.89, wall - 0.33), "poster-red")
        add_box(stairs, (ix0 + 0.008, 1.67, wall - 0.52), (ix0 + 0.018, 1.73, wall - 0.34), "poster-teal")

        # 8 sculpted ascending Victorian cellar steps climbing steeply from y=0 to y=1.56
        n_steps = 8
        step_h = land_y / n_steps
        step_d = (wall - 0.08 - z_back) / n_steps
        for i in range(n_steps):
            sy_bot = i * step_h
            sy_top = (i + 1) * step_h
            sz_front = wall - 0.08 - i * step_d
            sz_back = sz_front - step_d - 0.03
            riser_tone = "stair-wall" if i >= 5 else ("wood-dark" if i < 3 else "wainscot")
            add_box(stairs, (ix0, sy_bot, sz_back), (ix1, sy_top - 0.034, sz_front), riser_tone)
            add_box(stairs, (ix0, sy_top - 0.052, sz_front - 0.008), (ix1, sy_top - 0.032, sz_front + 0.005), "wood-dark")
            tread_tone = "stair-glow" if i >= 5 else ("wood-warm" if i >= 3 else "wood-mid")
            add_box(stairs, (ix0, sy_top - 0.035, sz_back), (ix1, sy_top, sz_front + 0.024), tread_tone, bevel=0.007)
            add_box(stairs, (ix0 + 0.03, sy_top - 0.013, sz_front + 0.011), (ix1 - 0.03, sy_top + 0.004, sz_front + 0.030), "brass", bevel=0.004)

        # Gleaming Victorian polished-brass cellar handrail with curved scroll return along right inner wall!
        rx_rail = ix1 - 0.095
        rail_top_y = min(iy_top - 0.16, 0.90 + land_y * 0.80)
        rail_pts = [
            (ix1 - 0.01, 0.82, wall - 0.05),
            (rx_rail, 0.84, wall - 0.04),
            (rx_rail, 0.92, wall - 0.10),
            (rx_rail, rail_top_y, z_back + 0.12),
            (rx_rail, min(iy_top - 0.10, rail_top_y + 0.05), z_back + 0.04),
        ]
        add_tube(stairs, rail_pts, 0.021, "brass", sides=10, smooth=True)
        add_ellipsoid(stairs, (rx_rail, 0.84, wall - 0.04), (0.027, 0.027, 0.027), "brass-warm", u_segs=10, v_segs=5)
        for frac in (0.18, 0.50, 0.82):
            by = 0.92 + (rail_top_y - 0.92) * frac
            bz = (wall - 0.10) + (z_back + 0.12 - (wall - 0.10)) * frac
            add_tube(stairs, [(rx_rail, by - 0.015, bz), (ix1, by - 0.055, bz)], 0.011, "iron", sides=6)
            add_ellipsoid(stairs, (ix1 - 0.005, by - 0.055, bz), (0.012, 0.032, 0.032), "iron", u_segs=8, v_segs=4)

        # Vintage industrial caged bulkhead light mounted inside the upper-left stairwell wall
        lx, ly, lz = ix0 + 0.052, iy_top - 0.34, wall - 0.42
        add_ellipsoid(stairs, (ix0 + 0.01, ly, lz), (0.024, 0.080, 0.062), "iron", u_segs=10, v_segs=5)
        add_ellipsoid(stairs, (lx, ly, lz), (0.050, 0.064, 0.050), "bulbs", u_segs=10, v_segs=6)
        for dy_c in (-0.035, 0.0, 0.035):
            add_tube(stairs, [(ix0 + 0.02, ly + dy_c, lz - 0.050), (lx + 0.050, ly + dy_c, lz), (ix0 + 0.02, ly + dy_c, lz + 0.050)], 0.005, "iron", sides=6)

        # Classic heritage green-and-gold pub plaque mounted above the stairwell (on body_shell so hit_stairs stays exact)
        sx0, sx1 = self.wx(74), self.wx(226)
        sy_bot, sy_top = self.y(144), self.y(112)
        add_bevel_rect_z(body_shell, sx0 - 0.018, sx1 + 0.018, sy_bot - 0.012, sy_top + 0.012, wall - 0.005, wall + 0.052, 0.009, "door-frame")
        add_bevel_rect_z(body_shell, sx0, sx1, sy_bot, sy_top, wall + 0.028, wall + 0.062, 0.006, "fascia")
        # Inner gold trim border
        for px0, px1, py0, py1 in (
            (sx0 + 0.016, sx1 - 0.016, sy_top - 0.014, sy_top - 0.005),
            (sx0 + 0.016, sx1 - 0.016, sy_bot + 0.005, sy_bot + 0.014),
            (sx0 + 0.016, sx0 + 0.025, sy_bot + 0.005, sy_top - 0.005),
            (sx1 - 0.025, sx1 - 0.016, sy_bot + 0.005, sy_top - 0.005),
        ):
            add_box(body_shell, (px0, py0, wall + 0.060), (px1, py1, wall + 0.066), "sign-gold")

        # Mathematically centred inside the plaque in world metres!
        self.room.sign(
            "stairs-sign",
            "STAIRS UP",
            "sign-gold",
            14.5 * m,
            (0.5 * (sx0 + sx1), 0.5 * (sy_bot + sy_top), wall + 0.069),
            spacing=1.35,
        )

        self.room.hotspot("stairs", stairs.finish("stairs"))
        # No door to open: whoever comes down the stairs starts up them, out of sight.
        self.room.spawn("stairs", (0.5 * (sx0 + sx1), 0.0, wall), (0.0, 0.0, -1.0))

    # --- The way up onto the stage: steps and the raised floors ----------------------------------

    #: The steps up onto the stage, off the middle, clear of the footlights and the right wedge
    #: monitor (x in metres); and each step's depth.
    STEPS_X = (0.36, 0.76)
    STEP_DEPTH = 0.18

    def stage_steps(self) -> None:
        """Two timber steps up to the stage's front edge, between the middle and right footlights,
        and the raised floors a character stands on there: `floor_stage` just under the deck and
        `floor_steps` just under each step's tread (docs/ARCHITECTURE.md section 8, "Raised
        floors"). The content's walkable area reaches the deck up these steps."""
        lens, front = self.lens, self.stage_front
        deck = lens.at(640, 472, front).y
        x0, x1 = lens.at(368, 474, front).x, lens.at(912, 474, front).x
        z_back = self.wall + 0.02
        sx0, sx1 = self.STEPS_X
        treads = []
        steps = self.room.body()
        for i, height in enumerate((deck * 2 / 3, deck / 3)):
            z1 = front + self.STEP_DEPTH * (i + 1) + 0.035
            z0 = front if i == 0 else front + self.STEP_DEPTH * i + 0.035
            add_box(steps, (sx0, 0.0, z0), (sx1, height - 0.022, z1), "stage", bevel=0.006)
            add_box(steps, (sx0 - 0.012, height - 0.022, z0), (sx1 + 0.012, height, z1 + 0.014), "stage-nosing", bevel=0.006)
            treads.append((height, z0, z1 + 0.014))
        steps.finish("stage-steps")
        under = 0.003
        level = self.room.body()
        level.plate([(x0, deck - under, z_back), (x1, deck - under, z_back), (x1, deck - under, front), (x0, deck - under, front)], "stage", UP)
        level.finish("floor_stage")
        level = self.room.body()
        for height, z0, z1 in treads:
            y = height - under
            level.plate([(sx0, y, z0), (sx1, y, z0), (sx1, y, z1), (sx0, y, z1)], "stage-nosing", UP)
        level.finish("floor_steps")

    # --- Live-Music Stage & Velvet Backdrop (`hit_stage`) ----------------------------------------

    def stage(self) -> None:
        """The Holding Pen full-band live-music stage (`hit_stage`, centred at x=640, spanning
        x=368..912): low dark-oak timber riser with fielded skirt, bullnose nosing, gleaming brass
        edge, four curved theater footlights, undulating pleated crimson velvet backdrop curtain
        with gold valance and tie-backs, vintage Shure-55 vocal mic on cast-iron stand, dual wedge
        monitors, and twin-stack tube guitar amp on stage right, leaving open deck space for
        separately placed band instruments (drum-kit, keyboard-stand, guitar-stand)."""
        lens, wall, front = self.lens, self.wall, self.stage_front
        stage = self.room.body()

        x0 = lens.at(368, 474, front).x
        x1 = lens.at(912, 474, front).x
        deck = lens.at(640, 472, front).y
        nosing_h = 0.056
        skirt_top = deck - nosing_h
        z_back = wall + 0.02

        # --- 1. Sculpted Timber Stage Riser ---
        add_box(stage, (x0 + 0.02, 0.0, z_back), (x1 - 0.02, 0.055, front - 0.015), "wood-dark")
        add_box(stage, (x0, 0.05, z_back), (x1, skirt_top, front), "stage")

        # 6 fielded Victorian wood panels across the widened front skirt
        n_bays = 6
        bay_w = (x1 - x0) / n_bays
        for i in range(n_bays):
            bx0 = x0 + i * bay_w + 0.048
            bx1 = x0 + (i + 1) * bay_w - 0.048
            add_fielded_panel(
                stage,
                bx0,
                bx1,
                0.082,
                skirt_top - 0.030,
                front,
                frame_w=0.022,
                recess_d=0.012,
                field_out=0.012,
                field_bevel=0.010,
                part_recess="wood-dark",
                part_field="stage-field",
            )
        for i in range(n_bays + 1):
            px = x0 + i * bay_w
            pw = 0.026 if 0 < i < n_bays else 0.034
            add_bevel_rect_z(
                stage,
                max(x0 - 0.005, px - pw),
                min(x1 + 0.005, px + pw),
                0.05,
                skirt_top + 0.004,
                front - 0.005,
                front + 0.018,
                0.006,
                "wood-dark",
            )

        # Bullnose warm-oak stage nosing overhanging cleanly (z <= front + 0.032)
        nose_prof = [
            (skirt_top, z_back),
            (deck, z_back),
            (deck, front + 0.016),
            (deck - 0.008, front + 0.028),
            (deck - 0.024, front + 0.032),
            (skirt_top + 0.010, front + 0.028),
            (skirt_top, front + 0.014),
        ]
        add_extrude_x(stage, x0 - 0.022, x1 + 0.022, nose_prof, "stage-nosing", smooth=True)
        for sx0, sx1 in ((x0 - 0.022, x0 + 0.015), (x1 - 0.015, x1 + 0.022)):
            add_box(stage, (sx0, skirt_top, z_back), (sx1, deck, front + 0.018), "stage-nosing", bevel=0.008)

        # Gleaming brass stage edge strip & corner protector brackets
        brass_prof = [
            (deck + 0.002, front + 0.002),
            (deck + 0.002, front + 0.022),
            (deck - 0.007, front + 0.031),
            (deck - 0.022, front + 0.034),
            (deck - 0.022, front + 0.025),
            (deck - 0.005, front + 0.002),
        ]
        add_extrude_x(stage, x0 - 0.020, x1 + 0.020, brass_prof, "brass", smooth=True)
        for cx_c in (x0 - 0.016, x1 - 0.036):
            add_box(stage, (cx_c, 0.04, front - 0.02), (cx_c + 0.052, skirt_top + 0.006, front + 0.026), "brass-warm", bevel=0.005)

        # Planked timber stage deck floorboards
        plank_d = 0.23
        zp = z_back + 0.04
        prow = 0
        while zp < front - 0.04:
            zp_next = min(front - 0.01, zp + plank_d)
            if prow % 2 == 1:
                stage.plate(
                    [
                        (x0 + 0.02, deck + 0.0015, zp + 0.008),
                        (x1 - 0.02, deck + 0.0015, zp + 0.008),
                        (x1 - 0.02, deck + 0.0015, zp_next - 0.008),
                        (x0 + 0.02, deck + 0.0015, zp_next - 0.008),
                    ],
                    "stage",
                    UP,
                )
            stage.plate(
                [
                    (x0, deck + 0.0025, zp_next - 0.005),
                    (x1, deck + 0.0025, zp_next - 0.005),
                    (x1, deck + 0.0025, zp_next + 0.005),
                    (x0, deck + 0.0025, zp_next + 0.005),
                ],
                "wood-dark",
                UP,
            )
            zp, prow = zp_next, prow + 1

        # Four vintage curved brass-rimmed theater footlight hoods along front edge (clear of stage steps!)
        for fl_px in (422, 566, 756, 868):
            fx = lens.at(fl_px, 474, front).x
            fz = front - 0.072
            hood_prof = [
                (deck, fz + 0.050),
                (deck + 0.046, fz + 0.044),
                (deck + 0.076, fz + 0.016),
                (deck + 0.082, fz - 0.026),
                (deck + 0.064, fz - 0.026),
                (deck + 0.060, fz + 0.010),
                (deck + 0.010, fz + 0.028),
                (deck, fz + 0.028),
            ]
            add_extrude_x(stage, fx - 0.084, fx + 0.084, hood_prof, "iron", smooth=True)
            # Gleaming brass hood crown rib & cheek plates so footlights read immediately as vintage theatre fixtures
            add_tube(stage, [(fx - 0.086, deck + 0.076, fz + 0.012), (fx + 0.086, deck + 0.076, fz + 0.012)], 0.009, "brass", sides=8)
            add_tube(stage, [(fx - 0.086, deck + 0.074, fz - 0.024), (fx + 0.086, deck + 0.074, fz - 0.024)], 0.008, "brass", sides=8)
            add_box(stage, (fx - 0.092, deck, fz - 0.022), (fx - 0.078, deck + 0.072, fz + 0.048), "brass-warm", bevel=0.004)
            add_box(stage, (fx + 0.078, deck, fz - 0.022), (fx + 0.092, deck + 0.072, fz + 0.048), "brass-warm", bevel=0.004)
            add_box(stage, (fx - 0.050, deck + 0.022, fz + 0.042), (fx + 0.050, deck + 0.042, fz + 0.054), "brass", bevel=0.003)
            # Warm glowing bulb peeking warmly inside the curved hood mouth + subtle amber reflector spill
            add_ellipsoid(stage, (fx, deck + 0.060, fz - 0.020), (0.064, 0.032, 0.030), "bulbs", u_segs=10, v_segs=5)
            stage.plate(
                [(fx - 0.08, deck + 0.004, fz - 0.024), (fx + 0.08, deck + 0.004, fz - 0.024),
                 (fx + 0.12, deck + 0.004, fz - 0.165), (fx - 0.12, deck + 0.004, fz - 0.165)],
                "window-glow",
                UP,
            )

        # --- 2. Deeply Pleated Crimson Velvet Stage Backdrop Curtain ---
        # Match curtain world X cleanly to stage riser (x0..x1) and reach up under the marquee!
        cx0, cx1 = x0 + 0.02, x1 - 0.02
        cy_bot = deck - 0.01
        cy_top = self.y(206)
        z_curt = wall + 0.09

        # Deep crimson velvet recessed shadow troughs behind the pleats
        add_box(stage, (cx0, cy_bot, wall + 0.01), (cx1, cy_top, z_curt - 0.015), "curtain-deep")

        # 18 bold, deeply sculpted theatre pleats across the widened stage backdrop!
        n_pleats = 18
        pw = (cx1 - cx0) / n_pleats
        for i in range(n_pleats):
            px_mid = cx0 + (i + 0.5) * pw
            pleat_rings = []
            for j in range(6):
                frac = j / 5.0
                py = cy_bot + (cy_top - cy_bot) * frac
                amp = 0.095 + 0.024 * (1.0 - frac) + 0.010 * math.sin(i * 1.9 + frac * 2.2)
                rx = pw * 0.47
                ring = [
                    (px_mid + rx * math.cos(t), py, z_curt - 0.012 + amp * math.sin(t))
                    for t in (math.pi * k / 8 for k in range(9))
                ] + [(px_mid - rx, py, z_curt - 0.028), (px_mid + rx, py, z_curt - 0.028)]
                pleat_rings.append(ring)
            add_loft(stage, pleat_rings, "curtain", smooth=True, cap_start=True, cap_end=True)

        # Draped side proscenium wing curtains gathered with gleaming gold tie-backs cleanly ABOVE cymbal & amp (frac=0.73)!
        for side in (-1, 1):
            sx_out = cx0 if side < 0 else cx1
            for fold_k in range(3):
                fx_base = sx_out - side * (0.045 + fold_k * 0.066)
                wing_rings = []
                for j in range(7):
                    frac = j / 6.0
                    py = cy_bot + (cy_top - cy_bot) * frac
                    pinch = math.exp(-((frac - 0.73) / 0.19) ** 2)
                    x_shift = -side * (0.082 * (1.0 - pinch) + 0.018 * fold_k)
                    z_off = z_curt + 0.095 + 0.024 * (1.0 - pinch) + 0.014 * (fold_k % 2)
                    r = 0.050 - 0.016 * pinch
                    wing_rings.append([
                        (fx_base + x_shift + r * math.cos(t), py, z_off + r * math.sin(t))
                        for t in (2 * math.pi * k / 10 for k in range(10))
                    ])
                add_loft(stage, wing_rings, "curtain", smooth=True)
            # Braided gold cord tie-back wrapping OUTSIDE the gathered velvet folds + brass wall rosette + bell tassel!
            ty = cy_bot + (cy_top - cy_bot) * 0.73
            tx_in = sx_out - side * 0.22
            tx_out = sx_out + side * 0.005
            add_tube(
                stage,
                [
                    (tx_out, ty + 0.055, z_curt + 0.10),
                    (0.5 * (tx_out + tx_in), ty + 0.015, z_curt + 0.195),
                    (tx_in, ty - 0.015, z_curt + 0.190),
                    (0.5 * (tx_out + tx_in), ty - 0.042, z_curt + 0.195),
                    (tx_out, ty - 0.055, z_curt + 0.10),
                ],
                0.016,
                "curtain-trim",
                sides=8,
                smooth=True,
            )
            add_ellipsoid(stage, (tx_out, ty, z_curt + 0.115), (0.026, 0.026, 0.018), "brass", u_segs=8, v_segs=4)
            add_ellipsoid(stage, (tx_in, ty - 0.035, z_curt + 0.195), (0.024, 0.024, 0.024), "brass", u_segs=8, v_segs=5)
            add_lathe(
                stage,
                tx_in,
                z_curt + 0.195,
                [(ty - 0.175, 0.034), (ty - 0.10, 0.023), (ty - 0.052, 0.016)],
                "curtain-trim",
                sides=10,
                smooth=True,
            )

        # Heavy brass curtain rod & finials tucked cleanly inside the piers (never hitting PA speakers!)
        rod_y = cy_top + 0.008
        rod_z = z_curt + 0.13
        add_tube(self.body, [(cx0 - 0.04, rod_y, rod_z), (cx1 + 0.04, rod_y, rod_z)], 0.021, "brass", sides=10, smooth=True)
        for fx_end in (cx0 - 0.06, cx1 + 0.06):
            add_ellipsoid(self.body, (fx_end, rod_y, rod_z), (0.038, 0.038, 0.038), "brass-warm", u_segs=10, v_segs=6)
        # Bevelled dark-timber proscenium trim stiles flanking the curtain cleanly
        for px_t in (cx0 - 0.055, cx1 + 0.005):
            add_bevel_rect_z(self.body, px_t, px_t + 0.050, deck - 0.02, cy_top + 0.02, wall - 0.01, z_curt + 0.04, 0.009, "wood-dark")
        n_swags = 7
        swag_w = (cx1 - cx0) / n_swags
        for s in range(n_swags):
            sx_a = cx0 + s * swag_w
            n_seg = 9
            top_pts = []
            bot_pts = []
            for k in range(n_seg + 1):
                u = k / n_seg
                px = sx_a + swag_w * u
                dip = 0.14 + 0.14 * math.sin(math.pi * u)
                top_pts.append((px, rod_y + 0.02, rod_z + 0.035))
                bot_pts.append((px, rod_y - dip, rod_z + 0.050 + 0.022 * math.sin(math.pi * u)))
            val_rings = [
                [(p[0], p[1], p[2] - 0.03) for p in top_pts] + [(p[0], p[1], p[2] - 0.03) for p in reversed(bot_pts)],
                [(p[0], p[1], p[2] + 0.018) for p in top_pts] + [(p[0], p[1], p[2] + 0.018) for p in reversed(bot_pts)],
            ]
            add_loft(stage, val_rings, "curtain", smooth=True, cap_start=True, cap_end=True)
            add_tube(stage, [(p[0], p[1] - 0.008, p[2] + 0.022) for p in bot_pts], 0.012, "curtain-trim", sides=6, smooth=True)

        # --- 3. Dual Angled Wedge Floor Monitors (staggered cleanly behind & between footlights!) ---
        for m_px, turn_deg in ((506, 12.0), (774, -12.0)):
            mx = lens.at(m_px, 474, front).x
            mz = front - 0.34
            mw = 0.190
            mrad = math.radians(turn_deg)
            mc, ms = math.cos(mrad), math.sin(mrad)

            def m_pt(lx: float, ly: float, lz: float) -> Point:
                return (mx + lx * mc - lz * ms, deck + ly, mz + lx * ms + lz * mc)

            w_yz = [(0.0, -0.13), (0.0, 0.13), (0.062, 0.15), (0.205, -0.025), (0.205, -0.13)]
            add_loft(stage, [[m_pt(-mw, y, z) for y, z in w_yz], [m_pt(mw, y, z) for y, z in w_yz]], "amp", smooth=False)
            g_yz = [(0.075, 0.138), (0.192, -0.012), (0.198, -0.002), (0.082, 0.148)]
            add_loft(stage, [[m_pt(-mw + 0.024, y, z) for y, z in g_yz], [m_pt(mw - 0.024, y, z) for y, z in g_yz]], "amp-grille", smooth=False)
            # Subtle horizontal metal grille bar & tiny gold badge on each wedge monitor
            b_yz = [(0.130, 0.064), (0.142, 0.050), (0.146, 0.058), (0.134, 0.072)]
            add_loft(stage, [[m_pt(-mw + 0.026, y, z) for y, z in b_yz], [m_pt(mw - 0.026, y, z) for y, z in b_yz]], "iron", smooth=False)
            t_yz = [(0.188, -0.022), (0.205, -0.022), (0.205, -0.004), (0.188, -0.004)]
            add_loft(stage, [[m_pt(-0.035, y, z) for y, z in t_yz], [m_pt(0.035, y, z) for y, z in t_yz]], "brass", smooth=False)
            p_yz = [(0.0, 0.115), (0.016, 0.115), (0.016, 0.142), (0.0, 0.142)]
            add_loft(stage, [[m_pt(-mw - 0.003, y, z) for y, z in p_yz], [m_pt(mw + 0.003, y, z) for y, z in p_yz]], "amp-piping", smooth=False)

        # --- 4. Iconic Vintage Ribbed-Chrome Vocal Microphone (Shure 55 style) at x=594 ---
        mx_mic = lens.at(594, 474, front).x
        mz_mic = front - 0.36
        base_prof = [
            (deck, 0.160),
            (deck + 0.014, 0.160),
            (deck + 0.034, 0.140),
            (deck + 0.048, 0.092),
            (deck + 0.054, 0.040),
            (deck + 0.086, 0.030),
            (deck + 0.092, 0.017),
        ]
        add_lathe(stage, mx_mic, mz_mic, base_prof, "iron", sides=16, smooth=True)
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.080, 0.035), (deck + 0.094, 0.035)], "brass", sides=12, smooth=True)
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.09, 0.0145), (deck + 0.78, 0.0145)], "iron", sides=10, smooth=True)
        add_lathe(
            stage,
            mx_mic,
            mz_mic,
            [(deck + 0.76, 0.015), (deck + 0.77, 0.024), (deck + 0.84, 0.024), (deck + 0.85, 0.013)],
            "chrome",
            sides=12,
            smooth=True,
        )
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.84, 0.010), (deck + 1.24, 0.010)], "chrome", sides=10, smooth=True)
        add_ellipsoid(stage, (mx_mic, deck + 1.24, mz_mic), (0.022, 0.022, 0.022), "iron", u_segs=8, v_segs=5)
        add_tube(
            stage,
            [(mx_mic, deck + 1.24, mz_mic), (mx_mic + 0.01, deck + 1.26, mz_mic + 0.055), (mx_mic + 0.015, deck + 1.275, mz_mic + 0.11)],
            [0.010, 0.010, 0.012],
            "chrome",
            sides=8,
            smooth=True,
        )
        mic_c = (mx_mic + 0.018, deck + 1.325, mz_mic + 0.135)
        add_ellipsoid(stage, mic_c, (0.032, 0.045, 0.034), "iron", u_segs=10, v_segs=6, rot_xyz=(-18, 0, 0))
        add_ellipsoid(stage, (mic_c[0], mic_c[1] + 0.008, mic_c[2] + 0.004), (0.036, 0.049, 0.037), "chrome", u_segs=12, v_segs=7, rot_xyz=(-18, 0, 0))
        for dy_r in (-0.018, 0.0, 0.018):
            add_ellipsoid(
                stage,
                (mic_c[0], mic_c[1] + dy_r, mic_c[2] + 0.005),
                (0.040, 0.007, 0.041),
                "amp-piping",
                u_segs=12,
                v_segs=4,
                rot_xyz=(-18, 0, 0),
            )
        mic_cable = [
            (mic_c[0], mic_c[1] - 0.045, mic_c[2] - 0.01),
            (mx_mic + 0.042, deck + 1.04, mz_mic + 0.05),
            (mx_mic - 0.034, deck + 0.68, mz_mic + 0.025),
            (mx_mic + 0.036, deck + 0.30, mz_mic - 0.02),
            (mx_mic - 0.09, deck + 0.012, mz_mic - 0.14),
            (mx_mic - 0.22, deck + 0.010, mz_mic - 0.28),
        ]
        add_tube(stage, mic_cable, 0.007, "cord", sides=6, smooth=True)
        # Paper setlist sheet taped neatly to the stage deck beside the mic base!
        sl_x, sl_z = mx_mic + 0.25, mz_mic + 0.06
        stage.plate(
            [(sl_x - 0.08, deck + 0.004, sl_z - 0.10), (sl_x + 0.08, deck + 0.004, sl_z - 0.11),
             (sl_x + 0.09, deck + 0.004, sl_z + 0.10), (sl_x - 0.07, deck + 0.004, sl_z + 0.11)],
            "paper",
            UP,
        )
        for tz_s in (sl_z - 0.105, sl_z + 0.105):
            stage.plate(
                [(sl_x - 0.045, deck + 0.0055, tz_s - 0.016), (sl_x + 0.045, deck + 0.0055, tz_s - 0.016),
                 (sl_x + 0.045, deck + 0.0055, tz_s + 0.016), (sl_x - 0.045, deck + 0.0055, tz_s + 0.016)],
                "tape",
                UP,
            )

        # --- 5. Vintage Twin-Stack Tube Guitar Amp on Stage Right (`hit_amps`, x=858, angled -12 deg) ---
        amps = self.room.body()
        ax0, az0 = lens.at(858, 474, front).x, z_back + 0.56
        ang = math.radians(-12.0)
        ca, sa = math.cos(ang), math.sin(ang)

        def amp_pt(lx: float, ly: float, lz: float) -> Point:
            return (ax0 + lx * ca - lz * sa, deck + ly, az0 + lx * sa + lz * ca)

        def amp_box(x0l: float, x1l: float, y0l: float, y1l: float, z0l: float, z1l: float, part: str, bevel: float = 0.0) -> None:
            if bevel > 0:
                b = min(bevel, (x1l - x0l) * 0.3, (y1l - y0l) * 0.3, (z1l - z0l) * 0.3)
                eps = min(b * 0.15, 0.0005)
                def ring_l(zl: float, bi: float) -> list[Point]:
                    ci = max(eps, b - bi)
                    return [
                        amp_pt(x0l + bi + ci, y0l + bi, zl),
                        amp_pt(x1l - bi - ci, y0l + bi, zl),
                        amp_pt(x1l - bi, y0l + bi + ci, zl),
                        amp_pt(x1l - bi, y1l - bi - ci, zl),
                        amp_pt(x1l - bi - ci, y1l - bi, zl),
                        amp_pt(x0l + bi + ci, y1l - bi, zl),
                        amp_pt(x0l + bi, y1l - bi - ci, zl),
                        amp_pt(x0l + bi, y0l + bi + ci, zl),
                    ]
                add_loft(amps, [ring_l(z0l, b * 0.8), ring_l(z0l + b, 0.0), ring_l(z1l - b, 0.0), ring_l(z1l, b * 0.8)], part, smooth=False)
            else:
                r0 = [amp_pt(x0l, y0l, z0l), amp_pt(x1l, y0l, z0l), amp_pt(x1l, y1l, z0l), amp_pt(x0l, y1l, z0l)]
                r1 = [amp_pt(x0l, y0l, z1l), amp_pt(x1l, y0l, z1l), amp_pt(x1l, y1l, z1l), amp_pt(x0l, y1l, z1l)]
                add_loft(amps, [r0, r1], part, smooth=False)

        # Lower 4x12 speaker cabinet
        cw, ch, cd = 0.29, 0.56, 0.17
        for fx_l in (-cw + 0.045, cw - 0.045):
            for fz_l in (-cd + 0.04, cd - 0.04):
                p = amp_pt(fx_l, 0.0, fz_l)
                add_lathe(amps, p[0], p[2], [(deck, 0.022), (deck + 0.024, 0.026)], "cord", sides=8)
        amp_box(-cw, cw, 0.022, ch, -cd, cd, "amp", bevel=0.020)
        for cx_l in (-cw, cw - 0.048):
            for cy_l in (0.022, ch - 0.048):
                amp_box(cx_l - 0.004, cx_l + 0.052, cy_l - 0.004, cy_l + 0.052, cd - 0.045, cd + 0.006, "chrome", bevel=0.008)
        gw, gy0, gy1 = cw - 0.036, 0.058, ch - 0.036
        amp_box(-gw - 0.010, gw + 0.010, gy0 - 0.010, gy1 + 0.010, cd - 0.01, cd + 0.008, "amp-piping", bevel=0.005)
        amp_box(-gw, gw, gy0, gy1, cd - 0.01, cd + 0.012, "amp-grille")
        # Subtle vintage 4x12 woven grille ribs & soft dark speaker circles behind the cloth (matching +12 deg rot_xyz!)
        for sx_l in (-gw * 0.46, gw * 0.46):
            for sy_l in (gy0 + (gy1 - gy0) * 0.27, gy0 + (gy1 - gy0) * 0.73):
                sp = amp_pt(sx_l, sy_l, cd + 0.013)
                add_ellipsoid(amps, sp, (0.086, 0.086, 0.004), "iron-mid", u_segs=14, v_segs=4, rot_xyz=(0, 12, 0))
                sp2 = amp_pt(sx_l, sy_l, cd + 0.0155)
                add_ellipsoid(amps, sp2, (0.028, 0.028, 0.005), "iron", u_segs=10, v_segs=4, rot_xyz=(0, 12, 0))
        for k in range(6):
            ry = gy0 + (gy1 - gy0) * (k + 0.5) / 6
            amp_box(-gw + 0.008, gw - 0.008, ry - 0.003, ry + 0.003, cd + 0.014, cd + 0.018, "amp-grille")
        amp_box(-0.088, 0.088, gy0 + (gy1 - gy0) * 0.45, gy0 + (gy1 - gy0) * 0.54, cd + 0.016, cd + 0.026, "sign-gold", bevel=0.004)

        # Upper tube amp head sitting squarely atop the 4x12 cab
        hw, hy0, hy1, hd = 0.265, ch + 0.004, ch + 0.225, 0.145
        amp_box(-hw, hw, hy0, hy1, -hd, hd, "amp", bevel=0.018)
        amp_box(-hw + 0.026, hw - 0.026, hy0 + 0.026, hy0 + 0.115, hd - 0.01, hd + 0.010, "brass-warm", bevel=0.004)
        amp_box(-hw + 0.026, hw - 0.026, hy0 + 0.125, hy1 - 0.026, hd - 0.01, hd + 0.008, "amp-grille")
        # Classic British valve-head miniature gold badge centred on the upper grille + standby toggle switches
        amp_box(-0.062, 0.062, hy0 + 0.152, hy1 - 0.044, hd + 0.006, hd + 0.016, "sign-gold", bevel=0.003)
        for k in range(6):
            kx = -hw + 0.056 + k * ((2 * hw - 0.195) / 5)
            kp = amp_pt(kx, hy0 + 0.070, hd + 0.019)
            add_ellipsoid(amps, kp, (0.014, 0.014, 0.013), "amp-piping", u_segs=8, v_segs=5)
            kp2 = amp_pt(kx, hy0 + 0.070, hd + 0.026)
            add_ellipsoid(amps, kp2, (0.008, 0.008, 0.007), "iron", u_segs=8, v_segs=4)
        for sw_x_l in (hw - 0.095, hw - 0.072):
            add_ellipsoid(amps, amp_pt(sw_x_l, hy0 + 0.070, hd + 0.016), (0.008, 0.012, 0.014), "chrome", u_segs=6, v_segs=4)
        add_ellipsoid(amps, amp_pt(hw - 0.044, hy0 + 0.070, hd + 0.018), (0.013, 0.013, 0.012), "red-accent", u_segs=8, v_segs=5)
        # Leather top carry handle
        add_tube(
            amps,
            [amp_pt(-0.10, hy1 - 0.004, 0.0), amp_pt(-0.08, hy1 + 0.032, 0.0), amp_pt(0.0, hy1 + 0.042, 0.0), amp_pt(0.08, hy1 + 0.032, 0.0), amp_pt(0.10, hy1 - 0.004, 0.0)],
            0.013,
            "wood-dark",
            sides=8,
            smooth=True,
        )
        # Coiled instrument cable looping neatly on deck
        add_tube(
            amps,
            [
                amp_pt(-hw + 0.035, hy0 + 0.070, hd + 0.022),
                amp_pt(-hw - 0.03, hy0 - 0.10, hd + 0.08),
                amp_pt(-cw - 0.08, 0.02, cd + 0.05),
                (ax0 - 0.42, deck + 0.010, front - 0.42),
                (ax0 - 0.56, deck + 0.010, front - 0.56),
                (ax0 - 0.46, deck + 0.010, front - 0.72),
            ],
            0.0085,
            "cord",
            sides=6,
            smooth=True,
        )

        # Open stage-left & upstage-centre deck left clear for separately placed band gear
        # (object/drum-kit, object/keyboard-stand, object/guitar-stand) as musicians join the band.
        self.room.hotspot("stage", stage.finish("stage"))
        self.room.hotspot("amps", amps.finish("amps"), strict=False)

    # --- Overhead Marquee Sign, Stage Lighting Truss & Hanging PA Speakers -----------------------

    def stage_rig_and_marquee(self) -> None:
        """Mounted on the main room body above the stage (keeping hit_stage bounds clean):
        illuminated 'THE HOLDING PEN' green-and-gold marquee with 22 warm marquee bulbs and a
        three-crows crest, suspended black-steel stage lighting truss with 4 theatrical par-can
        spotlights, and twin wall-mounted PA speaker cabinets high on the stage piers."""
        body, lens, wall = self.body, self.lens, self.wall
        m = lens.metres(wall)

        # --- 1. Illuminated 'THE HOLDING PEN' Stage Marquee Sign (x=490..790, y=148..208) ---
        mx0, mx1 = self.wx(490), self.wx(790)
        my_bot, my_top = self.y(208), self.y(148)
        mz = wall + 0.10

        # Heavy bevelled dark-iron outer marquee chassis
        add_bevel_rect_z(body, mx0 - 0.045, mx1 + 0.045, my_bot - 0.042, my_top + 0.042, wall - 0.01, mz + 0.055, 0.014, "iron")
        # Inner dark heritage-green fascia panel matching The Three Crows
        add_bevel_rect_z(body, mx0, mx1, my_bot, my_top, mz + 0.030, mz + 0.072, 0.008, "fascia")
        # Gleaming brass pinstripe inlay around the lettering field
        for px0, px1, py0, py1 in (
            (mx0 + 0.048, mx1 - 0.048, my_top - 0.052, my_top - 0.042),
            (mx0 + 0.048, mx1 - 0.048, my_bot + 0.042, my_bot + 0.052),
            (mx0 + 0.048, mx0 + 0.058, my_bot + 0.042, my_top - 0.042),
            (mx1 - 0.058, mx1 - 0.048, my_bot + 0.042, my_top - 0.042),
        ):
            add_box(body, (px0, py0, mz + 0.068), (px1, py1, mz + 0.076), "brass")

        # 22 warm glowing vintage marquee bulbs ringing the sign border
        for k in range(9):
            bx = mx0 + 0.06 + (mx1 - mx0 - 0.12) * k / 8
            for by in (my_top + 0.008, my_bot - 0.008):
                add_ellipsoid(body, (bx, by, mz + 0.078), (0.022, 0.022, 0.018), "bulbs", u_segs=8, v_segs=5)
        for by in (my_bot + (my_top - my_bot) * 0.34, my_bot + (my_top - my_bot) * 0.66):
            for bx in (mx0 - 0.012, mx1 + 0.012):
                add_ellipsoid(body, (bx, by, mz + 0.078), (0.022, 0.022, 0.018), "bulbs", u_segs=8, v_segs=5)

        # Half-round Victorian theatre sunburst medallion crowning the marquee, cleanly clear of inner spotlights!
        crest_y = my_top + 0.042
        n_arc = 16
        arc_rx, arc_ry = 0.51, 0.235
        arc_out = [(arc_rx * math.cos(math.pi * k / n_arc), crest_y + arc_ry * math.sin(math.pi * k / n_arc)) for k in range(n_arc + 1)]
        arc_in = [(0.90 * arc_rx * math.cos(math.pi * k / n_arc), crest_y + 0.88 * arc_ry * math.sin(math.pi * k / n_arc)) for k in range(n_arc + 1)]
        add_extrude_z(body, mz - 0.008, mz + 0.022, arc_out, "brass-warm", smooth=False)
        add_extrude_z(body, mz + 0.018, mz + 0.028, arc_in, "window-glow", smooth=False)
        # Subtle brass sunburst rays radiating behind the perched crows
        for deg_r in (25, 55, 90, 125, 155):
            ar = math.radians(deg_r)
            add_tube(
                body,
                [(0.0, crest_y + 0.015, mz + 0.030), (0.86 * arc_rx * math.cos(ar), crest_y + 0.84 * arc_ry * math.sin(ar), mz + 0.030)],
                0.0055,
                "brass",
                sides=5,
            )
        # Gleaming brass perch bar & Three Crows in razor-sharp silhouette against the warm crest arch!
        add_tube(body, [(-0.46, crest_y + 0.030, mz + 0.048), (0.46, crest_y + 0.030, mz + 0.048)], 0.013, "brass", sides=8, smooth=True)
        for bx_p in (-0.36, 0.36):
            add_tube(body, [(bx_p, crest_y - 0.01, mz + 0.048), (bx_p, crest_y + 0.030, mz + 0.048)], 0.011, "brass-warm", sides=6)
        for cx_b in (-0.23, 0.0, 0.23):
            add_ellipsoid(body, (cx_b, crest_y + 0.088, mz + 0.048), (0.056, 0.038, 0.022), "iron", u_segs=10, v_segs=5, rot_xyz=(0, 0, -22))
            add_tube(body, [(cx_b - 0.036, crest_y + 0.072, mz + 0.048), (cx_b - 0.095, crest_y + 0.034, mz + 0.048)], [0.016, 0.006], "iron", sides=6)
            add_ellipsoid(body, (cx_b + 0.042, crest_y + 0.135, mz + 0.048), (0.030, 0.030, 0.020), "iron", u_segs=10, v_segs=5)
            add_tube(body, [(cx_b + 0.065, crest_y + 0.137, mz + 0.048), (cx_b + 0.112, crest_y + 0.125, mz + 0.048)], [0.012, 0.002], "brass-warm", sides=6)
            add_ellipsoid(body, (cx_b + 0.050, crest_y + 0.143, mz + 0.066), (0.007, 0.007, 0.004), "bulbs", u_segs=6, v_segs=4)

        # Crisp 3D Bebas Neue gold lettering: THE HOLDING PEN (centred in world metres!)
        self.room.sign(
            "holding-pen-marquee",
            "THE HOLDING PEN",
            "sign-gold",
            28.5 * m,
            (0.5 * (mx0 + mx1), 0.5 * (my_bot + my_top), mz + 0.080),
            spacing=1.22,
        )

        # --- 2. Overhead Black-Steel Stage Lighting Truss & 4 Sculpted Par-Can Spotlights ---
        tz = self.stage_front + 0.22
        tx0, tx1 = lens.at(374, 86, tz).x, lens.at(906, 86, tz).x
        ty_hi = lens.at(640, 68, tz).y
        ty_lo = lens.at(640, 88, tz).y
        for ty in (ty_hi, ty_lo):
            add_tube(body, [(tx0, ty, tz), (tx1, ty, tz)], 0.016, "iron", sides=8, smooth=True)
        add_tube(body, [(tx0, 0.5 * (ty_hi + ty_lo), tz - 0.14), (tx1, 0.5 * (ty_hi + ty_lo), tz - 0.14)], 0.014, "iron", sides=8, smooth=True)
        n_diag = 16
        for k in range(n_diag):
            x_a = tx0 + (tx1 - tx0) * k / n_diag
            x_b = tx0 + (tx1 - tx0) * (k + 1) / n_diag
            y_a, y_b = (ty_lo, ty_hi) if k % 2 == 0 else (ty_hi, ty_lo)
            add_tube(body, [(x_a, y_a, tz), (x_b, y_b, tz)], 0.0085, "iron-mid", sides=6)
        for sx in (tx0 + 0.18, tx1 - 0.18):
            add_tube(body, [(sx, ty_hi, tz), (sx, self.top, tz)], 0.012, "iron", sides=6)
            add_ellipsoid(body, (sx, self.top - 0.01, tz), (0.040, 0.020, 0.040), "iron-mid", u_segs=8, v_segs=4)

        # Sculpted wrought-iron Victorian scrollwork corner brackets tying the truss to the stage brick piers!
        for side, px_p in ((-1, tx0), (1, tx1)):
            add_tube(
                body,
                [
                    (px_p, ty_lo - 0.24, tz - 0.12),
                    (px_p - side * 0.04, ty_lo - 0.14, tz - 0.05),
                    (px_p - side * 0.14, ty_lo - 0.05, tz),
                    (px_p - side * 0.26, ty_lo, tz),
                ],
                0.011,
                "iron-mid",
                sides=6,
                smooth=True,
            )

        # 4 theatrical par-can spotlights spaced wide across the full-band stage
        for s_px, aim_x, lens_col in (
            (408, 0.20, "bulbs"),
            (516, 0.10, "window-glow"),
            (764, -0.10, "window-glow"),
            (872, -0.20, "bulbs"),
        ):
            sx = lens.at(s_px, 88, tz).x
            add_tube(body, [(sx, ty_lo, tz), (sx, ty_lo - 0.068, tz)], 0.009, "chrome", sides=6)
            add_box(body, (sx - 0.072, ty_lo - 0.118, tz - 0.012), (sx + 0.072, ty_lo - 0.064, tz + 0.012), "iron-mid", bevel=0.004)
            # Angled barrel tilted down & slightly toward stage, showing glowing warm front aperture & barn-doors!
            p_back = (sx - aim_x * 0.16, ty_lo - 0.068, tz - 0.055)
            p_front = (sx + aim_x * 0.24, ty_lo - 0.225, tz + 0.068)
            add_cylinder_axis(body, p_back, p_front, 0.048, 0.076, "iron", sides=14, smooth=True)
            p_mid = tuple(a + 0.55 * (b - a) for a, b in zip(p_back, p_front, strict=True))
            p_mid2 = tuple(a + 0.72 * (b - a) for a, b in zip(p_back, p_front, strict=True))
            add_cylinder_axis(body, p_mid, p_mid2, 0.070, 0.075, "brass-warm", sides=14, smooth=True)
            p_lens0 = tuple(a + 0.90 * (b - a) for a, b in zip(p_back, p_front, strict=True))
            p_lens1 = tuple(a + 1.03 * (b - a) for a, b in zip(p_back, p_front, strict=True))
            add_cylinder_axis(body, p_lens0, p_lens1, 0.062, 0.062, lens_col, sides=14, smooth=False)
            # Sleek angled theatrical barn-door flaps flared cleanly in the spotlight's local aimed frame!
            pf = Vector(p_front)
            fwd = (pf - Vector(p_back)).normalized()
            right_v = fwd.cross(Vector((0.0, 1.0, 0.0))).normalized()
            up_v = right_v.cross(fwd).normalized()
            for dir_u, dir_v in ((right_v, up_v), (-right_v, up_v), (up_v, right_v), (-up_v, right_v)):
                r_in = 0.068
                w_fl = 0.054
                l_fl = 0.058
                out_dir = (fwd * 0.85 + dir_u * 0.52).normalized()
                base_c = pf + dir_u * r_in
                tip_c = base_c + out_dir * l_fl
                t_n = dir_u * 0.006
                q0 = [
                    tuple(base_c - dir_v * w_fl - t_n),
                    tuple(base_c + dir_v * w_fl - t_n),
                    tuple(tip_c + dir_v * (w_fl * 1.15) - t_n),
                    tuple(tip_c - dir_v * (w_fl * 1.15) - t_n),
                ]
                q1 = [
                    tuple(base_c - dir_v * w_fl + t_n),
                    tuple(base_c + dir_v * w_fl + t_n),
                    tuple(tip_c + dir_v * (w_fl * 1.15) + t_n),
                    tuple(tip_c - dir_v * (w_fl * 1.15) + t_n),
                ]
                add_loft(body, [q0, q1], "iron", smooth=False)
            # Brass tension wingnut knobs on both sides of the yoke
            for side_k in (-1, 1):
                add_ellipsoid(body, (sx + side_k * 0.080, ty_lo - 0.112, tz), (0.015, 0.015, 0.015), "brass", u_segs=8, v_segs=4)
            add_tube(body, [p_back, (sx - aim_x * 0.10, ty_lo - 0.02, tz - 0.08), (sx, ty_lo, tz)], 0.006, "cord", sides=5, smooth=True)

        # --- 3. Twin Wall-Mounted Vintage PA Speaker Cabinets Mounted Cleanly ON the Stage Piers! ---
        for side, px_sp in ((-1, 362), (1, 918)):
            sx = self.wx(px_sp)
            sy = self.y(246)
            sz = wall + 0.28
            ang_sp = math.radians(16.0 * side)
            cs, ss = math.cos(ang_sp), math.sin(ang_sp)

            def sp_pt(lx: float, ly: float, lz: float) -> Point:
                return (sx + lx * cs - lz * ss, sy + ly, sz + lx * ss + lz * cs)

            # Heavy wrought-iron wall mounting bracket bolted to brick pier
            add_box(body, (sx - 0.04, sy - 0.12, wall + 0.06), (sx + 0.04, sy + 0.12, wall + 0.10), "iron")
            add_tube(body, [(sx, sy, wall + 0.08), (sx, sy, sz - 0.10)], 0.018, "iron-mid", sides=8)
            # Sleek bevelled trapezoidal PA cabinet (clear of posters on left & chalkboard on right!)
            pw_s, ph_s, pd_s = 0.145, 0.255, 0.135
            r0 = [sp_pt(-pw_s * 0.86, -ph_s, -pd_s), sp_pt(pw_s * 0.86, -ph_s, -pd_s), sp_pt(pw_s * 0.86, ph_s, -pd_s), sp_pt(-pw_s * 0.86, ph_s, -pd_s)]
            r1 = [sp_pt(-pw_s, -ph_s, pd_s), sp_pt(pw_s, -ph_s, pd_s), sp_pt(pw_s, ph_s, pd_s), sp_pt(-pw_s, ph_s, pd_s)]
            add_loft(body, [r0, r1], "amp", smooth=False)
            g0 = [sp_pt(-pw_s + 0.022, -ph_s + 0.022, pd_s - 0.005), sp_pt(pw_s - 0.022, -ph_s + 0.022, pd_s - 0.005),
                  sp_pt(pw_s - 0.022, ph_s - 0.022, pd_s - 0.005), sp_pt(-pw_s + 0.022, ph_s - 0.022, pd_s - 0.005)]
            g1 = [sp_pt(-pw_s + 0.022, -ph_s + 0.022, pd_s + 0.012), sp_pt(pw_s - 0.022, -ph_s + 0.022, pd_s + 0.012),
                  sp_pt(pw_s - 0.022, ph_s - 0.022, pd_s + 0.012), sp_pt(-pw_s + 0.022, ph_s - 0.022, pd_s + 0.012)]
            add_loft(body, [g0, g1], "amp-grille", smooth=False)
            add_ellipsoid(body, sp_pt(0, -0.070, pd_s + 0.014), (0.098, 0.098, 0.008), "iron", u_segs=14, v_segs=4, rot_xyz=(0, -16.0 * side, 0))
            add_ellipsoid(body, sp_pt(0, -0.070, pd_s + 0.018), (0.034, 0.034, 0.008), "iron-mid", u_segs=10, v_segs=4, rot_xyz=(0, -16.0 * side, 0))
            add_ellipsoid(body, sp_pt(0, 0.132, pd_s + 0.014), (0.078, 0.042, 0.008), "iron", u_segs=12, v_segs=4, rot_xyz=(0, -16.0 * side, 0))
            b0 = [sp_pt(-pw_s + 0.02, -ph_s + 0.008, pd_s + 0.008), sp_pt(pw_s - 0.02, -ph_s + 0.008, pd_s + 0.008),
                  sp_pt(pw_s - 0.02, -ph_s + 0.026, pd_s + 0.008), sp_pt(-pw_s + 0.02, -ph_s + 0.026, pd_s + 0.008)]
            b1 = [sp_pt(-pw_s + 0.02, -ph_s + 0.008, pd_s + 0.016), sp_pt(pw_s - 0.02, -ph_s + 0.008, pd_s + 0.016),
                  sp_pt(pw_s - 0.02, -ph_s + 0.026, pd_s + 0.016), sp_pt(-pw_s + 0.02, -ph_s + 0.026, pd_s + 0.016)]
            add_loft(body, [b0, b1], "brass", smooth=False)

    # --- Bathroom Door (`hit_bathroom-door`) -----------------------------------------------------

    def bathroom_door(self) -> None:
        """The Holding Pen's pub-green bathroom door (`hit_bathroom-door`, matching placeholder
        bounds x=1040..1200, y=150..480): bevelled Victorian timber frame, fielded heritage green
        panels, enamel-and-brass 'TOILETS' plaque, playful basement gig stickers, brass lever
        handle & lock indicator, kickplate, hinges, plus a glowing retro 'WC' lightbox overhead."""
        body_shell = self.body
        door = self.room.body()
        wall = self.wall
        m = self.lens.metres(wall)

        ox0, ox1 = self.wx(1040), self.wx(1200)
        oy_bot, oy_top = 0.0, self.y(150)
        fw = 0.095
        ix0, ix1 = ox0 + fw, ox1 - fw
        iy_top = oy_top - fw

        # Heavy bevelled dark-mahogany doorframe casing + stepped architrave header
        for fx0, fx1, fy0, fy1 in (
            (ox0, ix0, oy_bot, oy_top),
            (ix1, ox1, oy_bot, oy_top),
            (ox0 - 0.022, ox1 + 0.022, iy_top, oy_top + 0.028),
        ):
            add_bevel_rect_z(door, fx0, fx1, fy0, fy1, wall - 0.01, wall + 0.068, 0.011, "door-frame")

        # Main solid pub-green timber door leaf
        dz_back, dz_front = wall + 0.008, wall + 0.044
        add_bevel_rect_z(door, ix0, ix1, oy_bot + 0.006, iy_top, dz_back, dz_front, 0.006, "door")

        # Four deeply fielded Victorian door panels (leaving a proper solid Victorian top rail for the 'TOILETS' plaque!)
        mid_x = 0.5 * (ix0 + ix1)
        pad_x = 0.085
        # Upper pair (cleanly below the solid upper frieze rail y=176..234!)
        uy_bot, uy_top = self.y(324), self.y(240)
        for px0, px1 in ((ix0 + pad_x, mid_x - 0.032), (mid_x + 0.032, ix1 - pad_x)):
            add_fielded_panel(
                door,
                px0,
                px1,
                uy_bot,
                uy_top,
                dz_front,
                frame_w=0.022,
                recess_d=0.014,
                field_out=0.015,
                field_bevel=0.012,
                part_recess="glazing",
                part_field="door-panel",
            )
        # Lower pair
        ly_bot, ly_top = self.y(442), self.y(346)
        for px0, px1 in ((ix0 + pad_x, mid_x - 0.032), (mid_x + 0.032, ix1 - pad_x)):
            add_fielded_panel(
                door,
                px0,
                px1,
                ly_bot,
                ly_top,
                dz_front,
                frame_w=0.022,
                recess_d=0.014,
                field_out=0.015,
                field_bevel=0.012,
                part_recess="glazing",
                part_field="door-panel",
            )

        # Classic brass-rimmed 'TOILETS' plaque mounted cleanly flush on the solid upper frieze rail!
        px0, px1 = mid_x - 0.25, mid_x + 0.25
        py0, py1 = self.y(226), self.y(194)
        add_bevel_rect_z(door, px0 - 0.012, px1 + 0.012, py0 - 0.010, py1 + 0.010, dz_front - 0.002, dz_front + 0.022, 0.006, "brass")
        add_box(door, (px0, py0, dz_front + 0.018), (px1, py1, dz_front + 0.028), "fascia")
        # 4 tiny brass corner rivets on the TOILETS plaque
        for rx_p in (px0 + 0.022, px1 - 0.022):
            for ry_p in (py0 + 0.022, py1 - 0.022):
                add_ellipsoid(door, (rx_p, ry_p, dz_front + 0.030), (0.009, 0.009, 0.005), "brass", u_segs=6, v_segs=4)
        toilets_text = self.room.sign(
            "toilets-plaque",
            "TOILETS",
            "sign-gold",
            11.0 * m,
            (mid_x, 0.5 * (py0 + py1), dz_front + 0.032),
            spacing=1.35,
        )

        # Playful indie basement gig stickers stuck at jaunty hand-slapped angles on the fielded door panels
        for sx_c, sy_c, sw, sh, deg, tone in (
            (ix0 + 0.25, self.y(286), 0.115, 0.072, -8.5, "poster-teal"),
            (ix1 - 0.24, self.y(370), 0.095, 0.095, 7.0, "poster-red"),
            (ix0 + 0.28, self.y(404), 0.128, 0.064, -5.5, "poster-violet"),
            (ix1 - 0.26, self.y(280), 0.092, 0.056, 11.0, "sign-gold"),
        ):
            add_rotated_quad_z(door, sx_c, sy_c, sw, sh, dz_front + 0.025, dz_front + 0.032, deg, tone)
            add_rotated_quad_z(door, sx_c, sy_c, sw * 0.68, sh * 0.28, dz_front + 0.031, dz_front + 0.036, deg, "cream" if tone != "sign-gold" else "iron")

        # Gleaming brass kickplate across the bottom of the door
        add_bevel_rect_z(door, ix0 + 0.035, ix1 - 0.035, oy_bot + 0.018, self.y(454), dz_front - 0.002, dz_front + 0.010, 0.004, "brass-warm")

        # Sculpted Victorian brass lever handle & occupied-lock escutcheon on the left stile
        hx = ix0 + 0.105
        hy = self.y(324)
        add_bevel_rect_z(door, hx - 0.032, hx + 0.032, hy - 0.095, hy + 0.068, dz_front, dz_front + 0.013, 0.006, "brass-warm")
        # Round spindle rose + curved horizontal brass lever handle
        add_ellipsoid(door, (hx, hy + 0.018, dz_front + 0.022), (0.022, 0.022, 0.016), "brass", u_segs=10, v_segs=5)
        add_tube(
            door,
            [(hx, hy + 0.018, dz_front + 0.020), (hx, hy + 0.018, dz_front + 0.062), (hx + 0.115, hy + 0.014, dz_front + 0.066)],
            [0.013, 0.013, 0.011],
            "brass",
            sides=10,
            smooth=True,
        )
        # Round brass thumb-turn lock indicator below handle
        add_ellipsoid(door, (hx, hy - 0.052, dz_front + 0.018), (0.019, 0.019, 0.010), "brass", u_segs=10, v_segs=4)
        add_box(door, (hx - 0.007, hy - 0.058, dz_front + 0.024), (hx + 0.007, hy - 0.046, dz_front + 0.032), "poster-teal")

        # Two brass barrel hinges on the right jamb
        for hy_p in (206, 416):
            add_lathe(door, ix1 - 0.008, wall + 0.046, [(self.y(hy_p) - 0.044, 0.011), (self.y(hy_p) + 0.044, 0.011)], "brass-warm", sides=8)

        # Glowing retro illuminated 'WC' glass lightbox above the door (brass-trimmed, on body_shell!)
        lx0, lx1 = self.wx(1080), self.wx(1160)
        ly_bot, ly_top = self.y(140), self.y(106)
        add_bevel_rect_z(body_shell, lx0 - 0.024, lx1 + 0.024, ly_bot - 0.018, ly_top + 0.018, wall - 0.006, wall + 0.092, 0.010, "iron")
        add_bevel_rect_z(body_shell, lx0 - 0.010, lx1 + 0.010, ly_bot - 0.008, ly_top + 0.008, wall + 0.076, wall + 0.100, 0.005, "brass-warm")
        add_bevel_rect_z(body_shell, lx0, lx1, ly_bot, ly_top, wall + 0.088, wall + 0.108, 0.005, "bulbs")
        # Mathematically centred WC lettering inside the lightbox!
        self.room.sign(
            "wc-sign",
            "WC",
            "iron",
            17.5 * m,
            (0.5 * (lx0 + lx1), 0.5 * (ly_bot + ly_top), wall + 0.112),
            spacing=1.25,
        )

        leaf = door.finish("bathroom-door")
        self.room.hotspot("bathroom-door", leaf, toilets_text)
        self.room.leaf(leaf, ["door"], carry=(toilets_text,), beyond="tiled")

    # --- Festoon Lights, Gig Posters, Chalkboard, Sconces & Cellar Clutter -----------------------

    def venue_props(self) -> None:
        """Warm festoon string lights draped across the cellar, layered vintage indie gig posters
        and dimmer switchbox in the left bay, a roadie flight case & vinyl crate tucked tightly
        against the wainscot, a framed 'TONIGHT' setlist chalkboard above rival's spot, matching
        Victorian brass cellar sconces, a wall-mounted fire extinguisher, and brass toggle switches."""
        body, lens, wall = self.body, self.lens, self.wall
        m = lens.metres(wall)

        # --- 1. Graceful Catenary Festoon String Lights Draped Cleanly ABOVE Both Signs! ---
        z_fest = self.stage_front + 0.35
        for x_start, x_end, y_a, y_b, sag, n_bulbs in (
            (28, 364, 58, 66, 22, 5),
            (916, 1252, 66, 58, 22, 5),
        ):
            fest_pts = [
                tuple(
                    lens.at(
                        x_start + (x_end - x_start) * k / 16,
                        y_a + (y_b - y_a) * (k / 16) + sag * math.sin(math.pi * k / 16),
                        z_fest,
                    )
                )
                for k in range(17)
            ]
            add_tube(body, fest_pts, 0.0065, "wire", sides=6, smooth=True)
            for b in range(n_bulbs):
                u = (b + 0.5) / n_bulbs
                idx = int(round(u * 16))
                bp = fest_pts[idx]
                add_lathe(body, bp[0], bp[2], [(bp[1] - 0.020, 0.010), (bp[1] - 0.002, 0.010)], "iron", sides=8)
                add_ellipsoid(body, (bp[0], bp[1] - 0.050, bp[2]), (0.029, 0.036, 0.029), "bulbs", u_segs=10, v_segs=6)

        # --- 2. Classic Victorian Pub Gooseneck Green-Enamel Wall Sconces (tying to The Three Crows!) ---
        for s_px, s_py in ((306, 162), (1014, 194)):
            sx, sy = self.wx(s_px), self.y(s_py)
            # Stepped dark-iron & brass rosette wall plate
            add_ellipsoid(body, (sx, sy, wall + 0.010), (0.060, 0.088, 0.018), "iron", u_segs=12, v_segs=5)
            add_ellipsoid(body, (sx, sy, wall + 0.022), (0.042, 0.064, 0.015), "brass-warm", u_segs=10, v_segs=4)
            # Graceful arching brass gooseneck arm curving out & down to the enamel dome shade
            sconce_arm = [
                (sx, sy + 0.010, wall + 0.026),
                (sx, sy + 0.068, wall + 0.078),
                (sx, sy + 0.076, wall + 0.155),
                (sx, sy + 0.032, wall + 0.195),
            ]
            add_tube(body, sconce_arm, 0.011, "brass", sides=8, smooth=True)
            s_cz = wall + 0.195
            # Brass gallery collar + flared pub-green enamel dome shade + warm glowing filament bulb underneath!
            add_lathe(body, sx, s_cz, [(sy + 0.038, 0.022), (sy + 0.008, 0.036)], "brass", sides=12)
            dome_s = [
                (sy + 0.010, 0.036),
                (sy - 0.015, 0.078),
                (sy - 0.048, 0.118),
                (sy - 0.066, 0.128),
                (sy - 0.074, 0.120),
            ]
            add_lathe(body, sx, s_cz, dome_s, "lamp-shade", sides=16, smooth=True, cap_bottom=False)
            add_ellipsoid(body, (sx, sy - 0.082, s_cz), (0.042, 0.040, 0.042), "bulbs", u_segs=10, v_segs=6)

        # --- 3. Mid-Left Bay: Framed Indie Gig Poster & Dimmer Switchboard (clear of x=362 pier!) ---
        # Primary framed poster (x=276..340, y=214..322): Red & cream OPEN MIC vintage gig poster with Bebas Neue title!
        px0, px1 = self.wx(276), self.wx(340)
        py_bot, py_top = self.y(322), self.y(214)
        add_bevel_rect_z(body, px0 - 0.022, px1 + 0.022, py_bot - 0.022, py_top + 0.022, wall - 0.004, wall + 0.028, 0.007, "door-frame")
        add_box(body, (px0, py_bot, wall + 0.018), (px1, py_top, wall + 0.034), "paper")
        ph = py_top - py_bot
        add_box(body, (px0 + 0.02, py_top - ph * 0.28, wall + 0.032), (px1 - 0.02, py_top - 0.02, wall + 0.039), "poster-red")
        add_box(body, (px0 + 0.02, py_bot + 0.02, wall + 0.032), (px1 - 0.02, py_bot + ph * 0.20, wall + 0.039), "fascia")
        pmx, pmy = 0.5 * (px0 + px1), py_bot + ph * 0.48
        add_ellipsoid(body, (pmx, pmy + 0.05, wall + 0.040), (0.054, 0.078, 0.010), "iron", u_segs=12, v_segs=5)
        add_box(body, (pmx - 0.011, pmy - 0.14, wall + 0.034), (pmx + 0.011, pmy - 0.01, wall + 0.042), "iron")
        add_box(body, (pmx - 0.060, pmy - 0.15, wall + 0.034), (pmx + 0.060, pmy - 0.125, wall + 0.042), "iron")
        for dy_s in (-0.024, 0.010, 0.044):
            add_box(body, (pmx - 0.042, pmy + 0.05 + dy_s, wall + 0.045), (pmx + 0.042, pmy + 0.064 + dy_s, wall + 0.050), "sign-gold")
        self.room.sign(
            "poster-title",
            "OPEN MIC",
            "cream",
            11.5 * m,
            (pmx, py_top - ph * 0.15, wall + 0.044),
            spacing=1.18,
        )
        self.room.sign(
            "poster-footer",
            "9PM LIVE",
            "sign-gold",
            8.0 * m,
            (pmx, py_bot + ph * 0.105, wall + 0.044),
            spacing=1.22,
        )

        # Coiled spare XLR mic cable WITH dangling chrome 3-pin connectors on a brass peg below the poster!
        hk_x, hk_y = self.wx(312), self.y(350)
        add_bevel_rect_z(body, hk_x - 0.034, hk_x + 0.034, hk_y - 0.034, hk_y + 0.034, wall - 0.004, wall + 0.020, 0.006, "wood-dark")
        add_tube(body, [(hk_x, hk_y, wall + 0.018), (hk_x, hk_y - 0.004, wall + 0.072), (hk_x, hk_y + 0.024, wall + 0.076)], 0.009, "brass", sides=6, smooth=True)
        for rx_c, ry_c, z_l in ((0.064, 0.105, wall + 0.044), (0.056, 0.096, wall + 0.058)):
            loop_pts = [
                (hk_x + rx_c * math.cos(2 * math.pi * k / 14), hk_y - ry_c + 0.01 + ry_c * math.sin(2 * math.pi * k / 14), z_l)
                for k in range(15)
            ]
            add_tube(body, loop_pts, 0.009, "cord", sides=6, smooth=True)
        # Two dangling chrome XLR plug barrels hanging cleanly beside the coil
        for dx_p, dy_p in ((-0.042, -0.225), (0.038, -0.205)):
            add_tube(body, [(hk_x + dx_p * 0.7, hk_y - 0.14, wall + 0.052), (hk_x + dx_p, hk_y + dy_p + 0.05, wall + 0.058)], 0.008, "cord", sides=6)
            add_lathe(body, hk_x + dx_p, wall + 0.058, [(hk_y + dy_p, 0.012), (hk_y + dy_p + 0.052, 0.012)], "chrome", sides=8)
            add_lathe(body, hk_x + dx_p, wall + 0.058, [(hk_y + dy_p - 0.010, 0.009), (hk_y + dy_p, 0.009)], "brass", sides=8)

        # Vintage dark-iron cellar dimmer switchbox & conduit beside the stairs (x=248..270, y=250..322)
        dx0, dx1 = self.wx(248), self.wx(270)
        dy_bot, dy_top = self.y(322), self.y(250)
        add_bevel_rect_z(body, dx0, dx1, dy_bot, dy_top, wall - 0.005, wall + 0.075, 0.010, "iron")
        add_box(body, (dx0 + 0.024, dy_bot + 0.028, wall + 0.070), (dx1 - 0.024, dy_top - 0.028, wall + 0.084), "iron-mid")
        add_box(body, (dx0 + 0.042, dy_top - 0.046, wall + 0.082), (dx1 - 0.042, dy_top - 0.030, wall + 0.090), "brass")
        # 3 small stage dimmer sliders + tiny indicator bulbs
        for k in range(3):
            sx_d = dx0 + 0.044 + k * ((dx1 - dx0 - 0.088) / 2)
            add_box(body, (sx_d - 0.006, dy_bot + 0.09, wall + 0.082), (sx_d + 0.006, dy_top - 0.14, wall + 0.088), "cord")
            knob_y = dy_bot + 0.14 + (k % 2) * 0.12
            add_box(body, (sx_d - 0.018, knob_y - 0.016, wall + 0.086), (sx_d + 0.018, knob_y + 0.016, wall + 0.108), "brass", bevel=0.004)
            add_ellipsoid(body, (sx_d, dy_top - 0.068, wall + 0.088), (0.012, 0.012, 0.010), "bulbs" if k < 2 else "red-accent", u_segs=8, v_segs=4)
        # Iron conduit pipe running up from dimmer box into ceiling pipes
        dm_x = 0.5 * (dx0 + dx1)
        add_tube(body, [(dm_x, dy_top, wall + 0.036), (dm_x, self.top - 0.36, wall + 0.036)], 0.014, "iron-mid", sides=8)

        # --- 4. Roadie Flight Case Against Left Wainscot (clear of widened stage pier & walkable!) ---
        fx0, fx1 = self.wx(262), self.wx(332)
        fz0, fz1 = wall + 0.06, wall + 0.42
        fh = 0.44
        add_box(body, (fx0, 0.0, fz0), (fx1, fh, fz1), "case-blue", bevel=0.014)
        # Chrome aluminum extrusion trim & ball corners on flight case
        for ex0, ex1, ey0, ey1, ez0, ez1 in (
            (fx0 - 0.004, fx1 + 0.004, fh - 0.022, fh + 0.005, fz1 - 0.022, fz1 + 0.005),
            (fx0 - 0.004, fx1 + 0.004, 0.0, 0.026, fz1 - 0.022, fz1 + 0.005),
            (fx0 - 0.004, fx0 + 0.024, 0.0, fh + 0.005, fz1 - 0.022, fz1 + 0.005),
            (fx1 - 0.024, fx1 + 0.004, 0.0, fh + 0.005, fz1 - 0.022, fz1 + 0.005),
            (fx0 - 0.004, fx1 + 0.004, fh * 0.72 - 0.010, fh * 0.72 + 0.010, fz1 - 0.004, fz1 + 0.008),
        ):
            add_box(body, (ex0, ey0, ez0), (ex1, ey1, ez1), "chrome")
        # Twin butterfly latches on front of flight case
        for lx_f in (fx0 + 0.14, fx1 - 0.14):
            add_box(body, (lx_f - 0.028, fh * 0.72 - 0.035, fz1 - 0.002), (lx_f + 0.028, fh * 0.72 + 0.035, fz1 + 0.016), "chrome", bevel=0.004)
            add_box(body, (lx_f - 0.014, fh * 0.72 - 0.012, fz1 + 0.012), (lx_f + 0.014, fh * 0.72 + 0.012, fz1 + 0.022), "iron")
        # Recessed roadie spring handle & tilted tour sticker on front of the blue flight case
        fmx = 0.5 * (fx0 + fx1)
        add_box(body, (fmx - 0.065, fh * 0.34, fz1 - 0.002), (fmx + 0.065, fh * 0.52, fz1 + 0.010), "iron-mid", bevel=0.004)
        add_tube(body, [(fmx - 0.045, fh * 0.43, fz1 + 0.012), (fmx + 0.045, fh * 0.43, fz1 + 0.012)], 0.010, "iron", sides=6)
        add_rotated_quad_z(body, fx0 + 0.14, fh * 0.36, 0.11, 0.065, fz1 + 0.004, fz1 + 0.010, -7.0, "sign-gold")
        add_rotated_quad_z(body, fx0 + 0.14, fh * 0.36, 0.075, 0.022, fz1 + 0.009, fz1 + 0.013, -7.0, "poster-red")
        # Coiled spare audio cable resting on top of the flight case
        ccx, ccz = 0.5 * (fx0 + fx1) - 0.06, 0.5 * (fz0 + fz1) + 0.02
        coil_pts = [
            (ccx + 0.105 * math.cos(2 * math.pi * k / 14), fh + 0.014, ccz + 0.095 * math.sin(2 * math.pi * k / 14))
            for k in range(15)
        ]
        add_tube(body, coil_pts, 0.011, "cord", sides=6, smooth=True)

        # --- 5. Mid-Right Bay (Clear of right pier x=918): 'TONIGHT' Chalkboard ---
        bx0, bx1 = self.wx(938), self.wx(1010)
        by_bot, by_top = self.y(274), self.y(166)
        add_bevel_rect_z(body, bx0 - 0.026, bx1 + 0.026, by_bot - 0.026, by_top + 0.026, wall - 0.005, wall + 0.036, 0.008, "wood-dark")
        add_box(body, (bx0, by_bot, wall + 0.022), (bx1, by_top, wall + 0.042), "chalkboard")
        add_bevel_rect_z(body, bx0 - 0.02, bx1 + 0.02, by_bot - 0.048, by_bot - 0.018, wall + 0.01, wall + 0.095, 0.006, "wood-mid")
        add_tube(body, [(bx0 + 0.08, by_bot - 0.010, wall + 0.070), (bx0 + 0.17, by_bot - 0.010, wall + 0.072)], 0.009, "cream", sides=6)
        add_box(body, (bx1 - 0.18, by_bot - 0.018, wall + 0.052), (bx1 - 0.07, by_bot + 0.008, wall + 0.088), "wood-warm", bevel=0.004)
        # Mathematically centred TONIGHT heading inside chalkboard!
        self.room.sign(
            "lineup-title",
            "TONIGHT",
            "sign-gold",
            12.5 * m,
            (0.5 * (bx0 + bx1), self.y(186), wall + 0.046),
            spacing=1.35,
        )
        add_box(body, (bx0 + 0.09, self.y(202) - 0.008, wall + 0.042), (bx1 - 0.09, self.y(202) + 0.008, wall + 0.047), "sign-gold")
        # Time bullet dots & crisp chalk setlist entries
        for k, (w_frac, tone) in enumerate(((0.62, "cream"), (0.48, "paper"), (0.58, "cream"), (0.44, "poster-teal"))):
            ly = self.y(220 + k * 14)
            add_ellipsoid(body, (bx0 + 0.10, ly, wall + 0.045), (0.015, 0.015, 0.006), "sign-gold", u_segs=8, v_segs=4)
            bar_w = (bx1 - bx0 - 0.24) * w_frac
            add_box(body, (bx0 + 0.15, ly - 0.012, wall + 0.042), (bx0 + 0.15 + bar_w, ly + 0.012, wall + 0.048), tone)

        # Framed vintage gold 12-inch vinyl record award mounted cleanly below chalkboard (x=946..988, y=296..356)
        gx0, gx1 = self.wx(946), self.wx(988)
        gy_bot, gy_top = self.y(356), self.y(296)
        add_bevel_rect_z(body, gx0 - 0.016, gx1 + 0.016, gy_bot - 0.016, gy_top + 0.016, wall - 0.004, wall + 0.026, 0.006, "wood-dark")
        add_box(body, (gx0, gy_bot, wall + 0.016), (gx1, gy_top, wall + 0.030), "fascia")
        gmx, gmy = 0.5 * (gx0 + gx1), gy_bot + (gy_top - gy_bot) * 0.58
        add_ellipsoid(body, (gmx, gmy, wall + 0.034), (0.112, 0.112, 0.008), "sign-gold", u_segs=16, v_segs=4)
        add_ellipsoid(body, (gmx, gmy, wall + 0.040), (0.042, 0.042, 0.006), "poster-red", u_segs=12, v_segs=4)
        add_ellipsoid(body, (gmx, gmy, wall + 0.044), (0.010, 0.010, 0.005), "iron", u_segs=8, v_segs=4)
        add_box(body, (gmx - 0.068, gy_bot + 0.042, wall + 0.030), (gmx + 0.068, gy_bot + 0.082, wall + 0.038), "brass")

        # Compact slatted wooden cellar beer crate with amber & green pub bottles tucked neatly beside bathroom door!
        # Placed tightly against right wainscot (z = wall + 0.06..0.36, x=972..1022 — completely clear of rival & walkable!)
        cx0_b, cx1_b = self.wx(972), self.wx(1024)
        cz0_b, cz1_b = wall + 0.07, wall + 0.37
        ch_b = 0.27
        for px_c in (cx0_b, cx1_b - 0.026):
            for pz_c in (cz0_b, cz1_b - 0.026):
                add_box(body, (px_c, 0.0, pz_c), (px_c + 0.026, ch_b, pz_c + 0.026), "wood-dark")
        for sy_c in (0.02, 0.105, 0.19):
            add_box(body, (cx0_b, sy_c, cz1_b - 0.018), (cx1_b, sy_c + 0.056, cz1_b), "wood-mid", bevel=0.004)
            add_box(body, (cx0_b, sy_c, cz0_b), (cx0_b + 0.018, sy_c + 0.056, cz1_b), "wood-dark")
            add_box(body, (cx1_b - 0.018, sy_c, cz0_b), (cx1_b, sy_c + 0.056, cz1_b), "wood-dark")
        # 4 sculpted vintage pub bottles with cream neck labels & gleaming brass crown caps peeking out of the crate
        for bx_f, bz_f, b_col, lbl_col in (
            (0.24, 0.34, "lamp-shade", "paper"),
            (0.50, 0.62, "brass-warm", "cream"),
            (0.76, 0.36, "lamp-shade", "poster-red"),
            (0.38, 0.68, "wood-warm", "paper"),
        ):
            bx_p = cx0_b + (cx1_b - cx0_b) * bx_f
            bz_p = cz0_b + (cz1_b - cz0_b) * bz_f
            b_prof = [
                (0.04, 0.036),
                (ch_b - 0.02, 0.036),
                (ch_b + 0.04, 0.028),
                (ch_b + 0.08, 0.014),
                (ch_b + 0.135, 0.013),
                (ch_b + 0.145, 0.017),
            ]
            add_lathe(body, bx_p, bz_p, b_prof, b_col, sides=10, smooth=True)
            add_lathe(body, bx_p, bz_p, [(ch_b + 0.008, 0.035), (ch_b + 0.044, 0.030)], lbl_col, sides=10, smooth=True)
            add_lathe(body, bx_p, bz_p, [(ch_b + 0.143, 0.018), (ch_b + 0.155, 0.018)], "brass", sides=10)

        # Vintage brass cellar pressure gauge dial mounted on the far-right vertical copper pipe (x=1226, y=224)
        pg_x, pg_y, pg_z = self.wx(1226), self.y(224), wall + 0.155
        add_tube(body, [(pg_x, pg_y, wall + 0.118), (pg_x, pg_y, pg_z)], 0.014, "brass-warm", sides=8)
        add_ellipsoid(body, (pg_x, pg_y, pg_z + 0.010), (0.052, 0.052, 0.022), "brass", u_segs=14, v_segs=5)
        add_ellipsoid(body, (pg_x, pg_y, pg_z + 0.025), (0.040, 0.040, 0.010), "cream", u_segs=12, v_segs=4)
        add_tube(body, [(pg_x, pg_y, pg_z + 0.032), (pg_x + 0.026, pg_y + 0.018, pg_z + 0.032)], 0.005, "red-accent", sides=5)

        # Vintage brass wall-mounted cellar fire extinguisher tucked neatly beside bathroom door (x=1004, y=300..374)
        ex, ey_bot = self.wx(1006), self.y(370)
        ez = wall + 0.082
        add_box(body, (ex - 0.048, ey_bot + 0.08, wall), (ex + 0.048, ey_bot + 0.44, wall + 0.022), "wood-dark")
        # Smooth sculpted crimson tank body + domed shoulder + brass valve & horn nozzle
        ext_prof = [
            (ey_bot, 0.064),
            (ey_bot + 0.018, 0.068),
            (ey_bot + 0.34, 0.068),
            (ey_bot + 0.39, 0.056),
            (ey_bot + 0.425, 0.032),
            (ey_bot + 0.44, 0.018),
        ]
        add_lathe(body, ex, ez, ext_prof, "red-accent", sides=14, smooth=True)
        # Cream instruction label band wrapped around cylinder
        add_lathe(body, ex, ez, [(ey_bot + 0.14, 0.070), (ey_bot + 0.28, 0.070)], "paper", sides=14, smooth=True)
        add_lathe(body, ex, ez, [(ey_bot + 0.435, 0.022), (ey_bot + 0.485, 0.018)], "brass", sides=10, smooth=True)
        # Black curved rubber hose & flared horn tucked on the side
        add_tube(body, [(ex + 0.015, ey_bot + 0.46, ez), (ex + 0.088, ey_bot + 0.43, ez), (ex + 0.095, ey_bot + 0.24, ez)], 0.010, "iron", sides=6, smooth=True)
        add_lathe(body, ex + 0.095, ez, [(ey_bot + 0.14, 0.028), (ey_bot + 0.24, 0.012)], "iron", sides=10, smooth=True)

        # Vintage brass toggle light switches beside stairs (x=36) and bathroom door (x=1214)
        for sw_px in (36, 1214):
            sw_x, sw_y = self.wx(sw_px), self.y(316)
            add_bevel_rect_z(body, sw_x - 0.040, sw_x + 0.040, sw_y - 0.052, sw_y + 0.052, wall - 0.004, wall + 0.024, 0.008, "wood-dark")
            add_ellipsoid(body, (sw_x, sw_y, wall + 0.028), (0.026, 0.026, 0.012), "brass", u_segs=10, v_segs=4)
            add_ellipsoid(body, (sw_x, sw_y + 0.008, wall + 0.041), (0.009, 0.015, 0.012), "brass-warm", u_segs=6, v_segs=3)

    #: Two upturned beer crates by the right wall where the evening's acts wait their turn, each
    #: (x, z) of its middle on the floor: at the walkable floor's right edge, in front of the
    #: bathroom door's way into the room and right of its walk-to (2.95, -1.15) and the
    #: bartender's spot (3.05, -0.45). Sitters face the stage's mic (-0.1, -2.8).
    CRATES = ((3.55, -0.85), (3.7, -1.42))
    CRATE_HALF, CRATE_HEIGHT = 0.2, 0.4
    MIC = (-0.1, -2.8)

    def crates(self) -> None:
        """Two upturned slatted beer crates (`seat_crate-1`, `seat_crate-2`), the waiting acts'
        seats: corner posts, open side slats and a boarded top, in the cellar crate's woods."""
        body = self.room.body()
        h, t = self.CRATE_HALF, self.CRATE_HEIGHT
        for n, (cx, cz) in enumerate(self.CRATES, start=1):
            x0, x1, z0, z1 = cx - h, cx + h, cz - h, cz + h
            for px in (x0, x1 - 0.03):
                for pz in (z0, z1 - 0.03):
                    add_box(body, (px, 0.0, pz), (px + 0.03, t - 0.02, pz + 0.03), "wood-dark")
            for sy in (0.03, 0.15, 0.27):
                add_box(body, (x0, sy, z1 - 0.02), (x1, sy + 0.07, z1), "wood-mid", bevel=0.004)
                add_box(body, (x0, sy, z0), (x1, sy + 0.07, z0 + 0.02), "wood-mid", bevel=0.004)
                add_box(body, (x0, sy, z0), (x0 + 0.02, sy + 0.07, z1), "wood-warm", bevel=0.004)
                add_box(body, (x1 - 0.02, sy, z0), (x1, sy + 0.07, z1), "wood-warm", bevel=0.004)
            for k in range(4):
                bz = z0 + k * (2 * h) / 4
                add_box(body, (x0, t - 0.025, bz + 0.005), (x1, t, bz + 2 * h / 4 - 0.005), "wood-warm", bevel=0.004)
            # Facing the mic: the top's edge on that side.
            dx, dz = self.MIC[0] - cx, self.MIC[1] - cz
            length = math.hypot(dx, dz)
            facing = math.degrees(math.atan2(dx, dz))
            edge = h / max(abs(dx), abs(dz)) * length
            self.room.seat(
                f"crate-{n}", (cx + dx / length * edge, t, cz + dz / length * edge), facing=facing, kind="stool"
            )
        body.finish("crates")

    # --- The Crowd (`hit_crowd`) -------------------------------------------------------------

    #: Each kind of fan: its coat, its fur, its ears or beak, and whether an arm is up, cheering.
    FANS = (
        ("crowd-coat-blue", "crowd-fur-ginger", "cat", False),
        ("crowd-coat-brick", "crowd-fur-brown", "dog", True),
        ("crowd-coat-teal", "crowd-fur-cream", "rabbit", False),
        ("crowd-coat-mustard", "crowd-fur-black", "bird", False),
        ("crowd-coat-violet", "crowd-fur-grey", "cat", True),
        ("crowd-coat-green", "crowd-fur-brown", "bear", False),
    )
    #: Where the fans stand, in metres on the floor ({x, z} as the content writes them), and which
    #: kind each is. Clear of the player's ways (the front of the floor, the stairs, the aisle up
    #: to the stage steps and the bathroom door) and of the dog's way to the stage from his spot.
    SPOTS = (
        # Left of the aisle, three rows deep in front of the stage.
        (-2.42, -1.98, 0), (-2.0, -1.96, 1), (-1.58, -1.99, 2), (-1.17, -1.97, 3), (-0.78, -1.95, 4),
        (-2.25, -1.66, 5), (-1.82, -1.68, 3), (-1.4, -1.64, 0), (-0.98, -1.67, 1),
        (-2.45, -1.36, 2), (-2.05, -1.38, 4), (-1.62, -1.35, 5),
        # Right of the dog's spot, by the bathroom wall.
        (2.18, -1.97, 2), (2.58, -1.95, 0), (2.38, -1.66, 3), (2.75, -1.62, 1), (2.22, -1.42, 4),
        # Behind the dog's way to the stage.
        (1.05, -2.02, 5), (1.42, -2.0, 2),
    )
    #: The fans nearest the camera, between it and the front of the floor, sunk so that only their
    #: heads and ears rise over the foot of the frame: the room looks packed right up to the
    #: viewer, while the floor behind them stays open to walk on. Where each stands (metres), which
    #: kind it is (none with an arm up, which would rise into the room), and the height its
    #: head's middle is lowered to.
    FRONT_ROW = (
        (-2.25, 3.45, 3, 1.04), (-1.72, 3.3, 0, 1.02), (-1.2, 3.5, 2, 0.98), (-0.68, 3.35, 5, 1.04),
        (-0.15, 3.45, 0, 1.01), (0.38, 3.3, 3, 1.03), (0.9, 3.5, 5, 0.99), (1.42, 3.35, 2, 1.05),
        (1.95, 3.45, 0, 0.97), (2.45, 3.3, 3, 1.03),
    )

    #: The middle of a fan's head over its feet, before its kind's size.
    HEAD = 1.3
    #: Each kind's size: about 1.2 to 1.35 m tall, shorter than the crows at the front.
    SIZES = (0.9, 0.86, 0.92, 0.84, 0.88, 0.95)

    def crowd(self) -> None:
        """The packed basement on show night (`hit_crowd`): low-poly fans of Punland, cats, dogs,
        rabbits, birds and bears, facing the stage with their backs to the camera, some turned to
        a neighbour, a few with an arm up. Each kind is one mesh, shared by every fan of that kind
        (linked duplicates), so the renderer draws all of a kind in one instanced draw."""
        kinds = [self._fan(i, *fan) for i, fan in enumerate(self.FANS)]
        fans = []
        for n, (x, z, kind) in enumerate(self.SPOTS):
            mesh = kinds[kind]
            obj = bpy.data.objects.new(f"fan-{n:02d}", mesh)
            bpy.context.scene.collection.objects.link(obj)
            # Facing the stage (-Z), each turned a little its own way (no scale: the asset contract).
            turn = math.radians(((n * 37) % 70) - 35)
            obj.location = blender((x, 0.0, z))
            obj.rotation_euler = (0.0, 0.0, math.pi + turn)
            fans.append(obj)
        for n, (x, z, kind, head) in enumerate(self.FRONT_ROW):
            obj = bpy.data.objects.new(f"fan-front-{n:02d}", kinds[kind])
            bpy.context.scene.collection.objects.link(obj)
            turn = math.radians(((n * 53) % 50) - 25)
            obj.location = blender((x, head - self.HEAD * self.SIZES[kind], z))
            obj.rotation_euler = (0.0, 0.0, math.pi + turn)
            fans.append(obj)
        self.room.hotspot("crowd", *fans)

    def _fan(self, index: int, coat: str, fur: str, ears: str, cheering: bool) -> bpy.types.Mesh:
        """One kind of fan as a sculpted, angular indie-dusk mesh standing at the origin facing +Z
        (no raw boxes: shoes with toes, tapered legs, shaped waist & shoulders with upturned jacket
        collar or scarf, bent elbows & paws, angular faceted head with species ears/snout/beak,
        and a cheering hand holding a glowing concert lighter or fist)."""
        body = self.room.body()
        legs = "crowd-legs"
        accents = ("curtain-trim", "paper", "poster-red", "case-blue", "wood-warm", "poster-teal")
        trim = accents[index % len(accents)]
        shoe = "wood-dark" if index % 2 == 0 else "iron"

        # 1. Shoes with distinct heel & tapered toe + tapered trousers with subtle knee shape
        for side in (-1, 1):
            sx = 0.088 * side
            # Shoe sole & angled toe box facing +Z
            body.hull(
                [
                    (sx - 0.044, 0.0, -0.065), (sx + 0.044, 0.0, -0.065),
                    (sx - 0.048, 0.0, 0.085), (sx + 0.048, 0.0, 0.085),
                    (sx - 0.032, 0.0, 0.135), (sx + 0.032, 0.0, 0.135),
                    (sx - 0.038, 0.065, -0.050), (sx + 0.038, 0.065, -0.050),
                    (sx - 0.036, 0.058, 0.070), (sx + 0.036, 0.058, 0.070),
                    (sx - 0.020, 0.032, 0.125), (sx + 0.020, 0.032, 0.125),
                ],
                shoe,
            )
            # Lower leg (ankle -> knee) & upper leg (knee -> hip)
            body.hull(limb((sx, 0.055, -0.005), (sx * 1.04, 0.34, 0.015), 0.048, 0.064, sides=6), legs)
            body.hull(limb((sx * 1.04, 0.32, 0.015), (sx * 1.02, 0.62, 0.0), 0.064, 0.082, sides=6), legs)

        # 2. Shaped torso: tapered jacket hem -> cinched waist -> broad angular chest -> sloped shoulders
        pelvis = ring((0.0, 0.56, 0.0), 0.185, 0.115, 0.34)
        waist = ring((0.0, 0.72, 0.005), 0.165, 0.105, 0.36)
        chest = ring((0.0, 0.96, 0.01), 0.215, 0.128, 0.32)
        shoulder = ring((0.0, 1.07, 0.0), 0.195, 0.108, 0.36)
        neck_base = ring((0.0, 1.13, 0.0), 0.095, 0.085, 0.38)
        body.hull(pelvis + waist, coat)
        body.hull(waist + chest + shoulder, coat)
        body.hull(shoulder + neck_base, coat)

        # Jacket hem belt/trim + upturned collar or cozy wrap scarf around the neck
        body.hull(ring((0.0, 0.57, 0.0), 0.192, 0.122, 0.34) + ring((0.0, 0.62, 0.0), 0.184, 0.116, 0.34), trim)
        if index % 2 == 0:
            # Upturned angular jacket collar framing the back of the neck (reads nicely from behind!)
            body.hull(
                ring((0.0, 1.09, -0.02), 0.118, 0.105, 0.35) + ring((0.0, 1.19, -0.04), 0.126, 0.092, 0.35),
                trim,
            )
        else:
            # Cozy gig scarf wrapped around neck with trailing tail hanging down the back
            body.hull(ring((0.0, 1.08, 0.0), 0.124, 0.115, 0.35) + ring((0.0, 1.17, 0.0), 0.116, 0.108, 0.35), trim)
            body.hull(
                [
                    (-0.045, 1.10, -0.10), (0.045, 1.10, -0.10),
                    (-0.055, 0.80, -0.145), (0.035, 0.80, -0.145),
                    (-0.045, 1.10, -0.13), (0.045, 1.10, -0.13),
                    (-0.055, 0.80, -0.165), (0.035, 0.80, -0.165),
                ],
                trim,
            )

        # Subtle species tail peeking out below the jacket hem
        if ears in ("cat", "dog"):
            body.hull(
                limb((0.0, 0.60, -0.10), (0.07 * (1 if index % 2 == 0 else -1), 0.44, -0.22), 0.034, 0.022, sides=5),
                fur,
            )
        elif ears == "rabbit":
            add_ellipsoid(body, (0.0, 0.58, -0.14), (0.055, 0.052, 0.055), fur, u_segs=6, v_segs=4)

        # 3. Articulated upper arm -> bent elbow -> tapered forearm -> cuff -> sculpted paw/hand
        for side in (-1, 1):
            up = cheering and side == 1
            sh = (0.205 * side, 1.03, 0.0)
            if up:
                elbow = (0.295 * side, 1.24, 0.04)
                wrist = (0.255 * side, 1.54, 0.06)
                hand_tip = (0.245 * side, 1.63, 0.07)
            else:
                # Natural relaxed concert posture with slightly bent elbow
                elbow = (0.255 * side, 0.82, -0.025)
                wrist = (0.225 * side, 0.62, 0.075)
                hand_tip = (0.215 * side, 0.55, 0.115)
            body.hull(limb(sh, elbow, 0.064, 0.050, sides=6), coat)
            body.hull(limb(elbow, wrist, 0.049, 0.038, sides=6), coat)
            # Contrasting sleeve cuff
            body.hull(limb(wrist, (wrist[0] * 0.99, wrist[1] + (0.025 if up else -0.025), wrist[2]), 0.044, 0.042, sides=6), trim)
            # Tapered mitten/paw + thumb facet
            body.hull(limb(wrist, hand_tip, 0.040, 0.026, sides=6), fur)
            thumb_dir = -0.032 * side
            body.hull(
                limb(
                    (wrist[0] + thumb_dir * 0.4, wrist[1] + (0.03 if up else -0.02), wrist[2] + 0.02),
                    (wrist[0] + thumb_dir, wrist[1] + (0.06 if up else -0.05), wrist[2] + 0.04),
                    0.016,
                    0.012,
                    sides=5,
                ),
                fur,
            )
            # Cheering fan holds up a warm glowing concert lighter flame!
            if up:
                add_box(body, (hand_tip[0] - 0.016, hand_tip[1] - 0.01, hand_tip[2] - 0.012), (hand_tip[0] + 0.016, hand_tip[1] + 0.045, hand_tip[2] + 0.012), "chrome", bevel=0.003)
                add_ellipsoid(body, (hand_tip[0], hand_tip[1] + 0.072, hand_tip[2]), (0.018, 0.034, 0.018), "bulbs", u_segs=6, v_segs=4)

        # 4. Tapered neck & angular multi-faceted head with jawline, cheekbones, brow & species features
        head = self.HEAD
        body.hull(limb((0.0, 1.11, 0.0), (0.0, head - 0.10, 0.005), 0.058, 0.052, sides=6), fur)
        jaw = ring((0.0, head - 0.11, 0.015), 0.092, 0.095, 0.36)
        cheeks = ring((0.0, head - 0.01, 0.015), 0.142, 0.132, 0.34)
        brow = ring((0.0, head + 0.075, 0.010), 0.130, 0.124, 0.36)
        crown = ring((0.0, head + 0.145, -0.005), 0.088, 0.088, 0.38)
        body.hull(jaw + cheeks, fur)
        body.hull(cheeks + brow + crown, fur)

        if ears == "cat":
            # Pointed triangular cat ears + angular cheek tufts + subtle muzzle
            for side in (-1, 1):
                body.hull(
                    [
                        (0.038 * side, head + 0.115, 0.035), (0.128 * side, head + 0.095, 0.015),
                        (0.118 * side, head + 0.275, -0.010), (0.082 * side, head + 0.115, -0.055),
                    ],
                    fur,
                )
                # Cheek fur tuft for angular silhouette
                body.hull(
                    [
                        (0.120 * side, head - 0.02, 0.03), (0.175 * side, head - 0.04, 0.0),
                        (0.115 * side, head - 0.06, -0.03), (0.125 * side, head + 0.02, 0.0),
                    ],
                    fur,
                )
            body.hull(ring((0.0, head - 0.03, 0.125), 0.048, 0.032, 0.35) + ring((0.0, head - 0.035, 0.175), 0.028, 0.020, 0.35), fur)
        elif ears == "rabbit":
            # Tall gracefully tapered rabbit ears (right ear playfully canted) + cheek fluff
            for side, bend in ((-1, 0.02), (1, 0.08)):
                mid = (0.065 * side, head + 0.27, -0.015)
                tip = ((0.085 + bend) * side, head + 0.44, -0.045)
                body.hull(limb((0.050 * side, head + 0.115, 0.0), mid, 0.036, 0.044, sides=6), fur)
                body.hull(limb(mid, tip, 0.042, 0.020, sides=6), fur)
            body.hull(ring((0.0, head - 0.03, 0.125), 0.052, 0.034, 0.35) + ring((0.0, head - 0.03, 0.178), 0.030, 0.022, 0.35), fur)
        elif ears == "bear":
            # Sculpted faceted bear ears + prominent snout + knit beanie
            for side in (-1, 1):
                body.hull(
                    ring((0.112 * side, head + 0.125, -0.005), 0.048, 0.028, 0.42)
                    + ring((0.118 * side, head + 0.195, -0.010), 0.036, 0.022, 0.42),
                    fur,
                )
            body.hull(ring((0.0, head - 0.03, 0.13), 0.062, 0.042, 0.35) + ring((0.0, head - 0.02, 0.21), 0.044, 0.030, 0.35), fur)
        elif ears == "dog":
            # Swept floppy hound ears + tapered dog snout
            for side in (-1, 1):
                body.hull(
                    limb((0.122 * side, head + 0.075, -0.015), (0.168 * side, head - 0.065, -0.025), 0.038, 0.046, sides=6),
                    fur,
                )
                body.hull(
                    limb((0.168 * side, head - 0.065, -0.025), (0.148 * side, head - 0.145, 0.005), 0.044, 0.024, sides=6),
                    fur,
                )
            body.hull(ring((0.0, head - 0.035, 0.135), 0.058, 0.045, 0.35) + ring((0.0, head - 0.020, 0.235), 0.038, 0.030, 0.35), fur)
        elif ears == "bird":
            # Sharp angular two-part beak + swept punk feather crest
            body.hull(
                [
                    (-0.048, head + 0.005, 0.125), (0.048, head + 0.005, 0.125),
                    (0.0, head + 0.045, 0.130), (0.0, head - 0.028, 0.130),
                    (0.0, head - 0.008, 0.275),
                ],
                "crowd-beak",
            )
            for ci, (cz_off, ch_top) in enumerate(((0.03, 0.24), (-0.02, 0.27), (-0.07, 0.22))):
                body.hull(
                    [
                        (-0.022, head + 0.11, cz_off + 0.02), (0.022, head + 0.11, cz_off + 0.02),
                        (0.0, head + ch_top, cz_off - 0.05), (0.0, head + 0.11, cz_off - 0.04),
                    ],
                    fur,
                )

        size = self.SIZES[index % 6]
        bmesh.ops.scale(body.bm, vec=(size, size, size), verts=list(body.bm.verts))
        obj = body.finish(f"fan-kind-{index}")
        mesh = obj.data
        bpy.data.objects.remove(obj)
        return mesh


if __name__ == "__main__":
    main()
