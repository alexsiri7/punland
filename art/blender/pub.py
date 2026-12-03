"""Inside The Three Crows: the brick-walled pub, warm and loud. docs/design/rooms/pub.svg is the
layout: the street door on the left with the blue evening in its glass, the window over the low
stage, the Wall of Fame and its four photos, the long bar with its taps, the back bar's shelves of
bottles under the pub's name, and the two lamps hanging from the joists. story/CANON.md (Places)
describes it.

    blender -b --factory-startup --python art/blender/pub.py -- \\
        --out frontend/public/models/scenes/pub.glb \\
        [--previews docs/screenshots/blender/pub]

Built from scratch every run, in glTF axes, metres, placed in the reference art's scene pixels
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

# STYLE.md's palette, and the reference art's own tones for the pub's wood, brick, brass and glass.
COLOURS = {
    # Floor & timber
    "boards": "#4A3A30",
    "boards-alt": "#43342B",
    "board-seams": "#332820",
    "skirting": "#3A2E26",
    "wainscot": "#4A3A30",
    "wainscot-field": "#574336",
    "rail": "#6E4628",
    "moulding": "#3A2E26",
    "wood-dark": "#33251D",
    "wood-mid": "#6E4628",
    "wood-warm": "#8A5A34",
    # Brick masonry
    "brick": "#6E4038",
    "mortar": "#5A332D",
    "brick-warm": "#7A483D",
    "brick-dark": "#4F2C27",
    # Ceiling & beams
    "ceiling": "#2F2D35",
    "ceiling-seam": "#24222A",
    "joists": "#2A1C1A",
    # Exterior sky & light
    "night": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "window-glow": "#E8B566",
    "window-frame": "#2A1C1A",
    "sill": "#6E4628",
    # Door & pub greens
    "door-frame": "#2A1C1A",
    "door": "#1A2822",
    "glazing": "#142019",
    "door-panel": "#23382F",
    "fascia": "#1A2822",
    "lamp-shade": "#2F4A36",
    "lamp-inner": "#E8D8B8",
    # Metals & lighting
    "brass": "#C9A86A",
    "brass-warm": "#C99A54",
    "sign-gold": "#E3C58A",
    "bulbs": "#FFE3A0",
    "wire": "#1A1820",
    "iron": "#1E1E24",
    "chrome": "#8E8B98",
    "cord": "#16161A",
    # Floor props & stage
    "mat": "#4A464E",
    "mat-coir": "#7A624A",
    "stage": "#6E4628",
    "stage-nosing": "#8A5A34",
    "amp": "#1E1E24",
    "amp-grille": "#4A464E",
    "amp-piping": "#D9CDB4",
    # Wall of Fame & portraits
    "fame-board": "#4A3A30",
    "frame": "#2A1C1A",
    "photo": "#D9CDB4",
    "parchment": "#C9C0AE",
    "cream": "#F4EFE6",
    "rock": "#6E6A82",
    "rock-light": "#8E879C",
    "rock-dark": "#4A4A5E",
    "beetle": "#26272E",
    "beetle-sheen": "#3A3C46",
    "mop-top": "#6E4628",
    "tuna": "#5FA39A",
    "tuna-belly": "#D9CDB4",
    "pike": "#3E5E44",
    "katty": "#D88A4A",
    "katty-muzzle": "#EBC9A4",
    "katty-ear": "#B97A6E",
    "katty-hair": "#2F2D35",
    "lips": "#C8483B",
    # Bar & back bar
    "bar": "#6E4628",
    "bar-top": "#8A5A34",
    "bar-panel": "#4A3A30",
    "bar-field": "#784E2E",
    "shelf": "#8A5A34",
    "shelf-edge": "#4A3A30",
    "mirror": "#4F5D73",
    "mirror-sheen": "#67768E",
    "tap-bar": "#8A5A34",
    "tap-black": "#26272E",
    "tap-red": "#C8483B",
    "beer": "#E8B566",
    "froth": "#F4EFE6",
    "cork": "#A68258",
    "bottle-green": "#3E5E44",
    "bottle-amber": "#C99A54",
    "bottle-purple": "#8A7FA8",
    "bottle-red": "#C8483B",
    "bottle-teal": "#5FA39A",
    "poster-teal": "#5FA39A",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
}

#: The room's sides, in pixels at the back wall: where its side walls stand, MARGIN (3 m) and a
#: little past the edges of the view (lib/scene.py, Room.sides()).
LEFT, RIGHT = -370, 1650
#: How deep the bar is, from its front on the boards (the art's row 512) to its back.
BAR_DEPTH = 0.55
#: Where the two lamps hang: their depth, between the stage and the walk line.
LAMP_DEPTH = -1.2

#: The back bar's bottles, as the art draws them: (x, top, width, colour), standing on
#: the upper shelf (row 180) and the lower one (row 270).
BOTTLES = {
    180: (
        (816, 138, 14, "green"),
        (842, 146, 16, "amber"),
        (870, 132, 12, "purple"),
        (1110, 140, 14, "red"),
        (1136, 134, 14, "green"),
        (1164, 148, 18, "amber"),
        (1196, 138, 12, "teal"),
        (1224, 144, 14, "purple"),
    ),
    270: (
        (818, 230, 16, "amber"),
        (846, 224, 12, "red"),
        (872, 236, 14, "green"),
        (1120, 226, 14, "teal"),
        (1150, 234, 16, "amber"),
        (1182, 228, 12, "purple"),
        (1210, 232, 14, "red"),
    ),
}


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
    faces = list(faces)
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
    x0, y0, z0 = low
    x1, y1, z1 = high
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
    """A front-facing architectural slab with a crisp bevelled front edge (45 deg chamfer)."""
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
    # Recessed dark shadow moulding border standing slightly proud around the panel opening
    t = frame_w
    # Outer moulding surround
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
    # Recessed shadow well plate
    ix0, ix1, iy0, iy1 = x0 + t, x1 - t, y0 + t, y1 - t
    add_box(body, (ix0, iy0, z_base - 0.002), (ix1, iy1, z_base + recess_d * 0.25), part_recess)
    # Raised bevelled central field panel catching upper-left light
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


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("pub", COLOURS)
    pub = Pub(room)
    pub.ground()
    pub.walls()
    pub.shell()
    pub.ceiling()
    pub.window()
    pub.door()
    pub.stage()
    pub.fame()
    pub.back_bar()
    pub.bar()
    pub.lamps()
    pub.wall_props()
    pub.outside()
    pub.body.finish("pub")
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class Pub:
    """The room's set pieces: the shell, the bar and what hangs on the walls in one mesh, the
    hotspots each on their own, and the evening outside the window."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: The back wall's face, where the floor meets it in the art.
        self.wall = self.lens.depth_at(470)
        #: The ceiling, at the art's row 40 on the back wall.
        self.top = self.y(40)
        self.body = room.body()

    def y(self, row: float) -> float:
        """The height on the back wall of a pixel row."""
        return self.lens.at(640, row, self.wall).y

    def wx(self, px: float) -> float:
        """The X position on the back wall of a pixel column."""
        return self.lens.at(px, 320, self.wall).x

    # --- The shell. ------------------------------------------------------------------------------

    def ground(self) -> None:
        """`floor`, the boards from the back wall to the front of the walk line, and the boards
        on in front of it, planked with warm tone variation, crisp seams, brass threshold, and a
        bordered coir doormat inside the street door."""
        room, lens, wall = self.room, self.lens, self.wall
        room.floor([(-14, wall), (14, wall), (14, FRONT), (-14, FRONT)], "boards")
        body = self.body
        body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, 4), (-14, 0, 4)], "boards", UP)

        # Planked floorboards running across the room with staggered end joints and subtle alt tone
        plank_w = 0.50
        seam_w = 0.012
        z, row = wall, 0
        while z < 3.4:
            z_next = min(3.95, z + plank_w)
            offset = -14.0 + (row * 1.45) % 2.8
            x = -14.0
            col = 0
            while x < 14.0:
                p_len = (offset + 14.0) if col == 0 and offset > -13.6 else (2.7 + ((row * 3 + col * 7) % 3) * 0.72)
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
                # Staggered plank butt-joint seam
                if x_next < 13.98:
                    body.plate(
                        [
                            (x_next - seam_w * 0.55, 0.0022, z),
                            (x_next + seam_w * 0.55, 0.0022, z),
                            (x_next + seam_w * 0.55, 0.0022, z_next),
                            (x_next - seam_w * 0.55, 0.0022, z_next),
                        ],
                        "board-seams",
                        UP,
                    )
                x = x_next
                col += 1
            # Horizontal plank seam across room
            body.plate(
                [
                    (-14, 0.0022, z_next - seam_w * 0.5),
                    (14, 0.0022, z_next - seam_w * 0.5),
                    (14, 0.0022, z_next + seam_w * 0.5),
                    (-14, 0.0022, z_next + seam_w * 0.5),
                ],
                "board-seams",
                UP,
            )
            z, row = z_next, row + 1

        # Brass doorway threshold strip flush at the foot of the street door
        dx0 = self.wx(66)
        dx1 = self.wx(216)
        add_extrude_x(
            body,
            dx0,
            dx1,
            [(0.0, wall + 0.01), (0.010, wall + 0.03), (0.012, wall + 0.075), (0.0, wall + 0.095)],
            "brass",
            smooth=True,
        )

        # Woven coir doormat inside the door with bevelled rubber border
        m0 = lens.floor(66, 473)
        m1 = lens.floor(218, 473)
        m2 = lens.floor(224, 494)
        m3 = lens.floor(60, 494)
        mx0, mx1 = min(m0.x, m3.x), max(m1.x, m2.x)
        mz0, mz1 = m0.z, m2.z
        # Outer dark rubber rim (bevelled low mat)
        add_box(body, (mx0, 0.0, mz0), (mx1, 0.012, mz1), "mat", bevel=0.006)
        # Inner warm woven coir inset
        pad = 0.07
        add_box(body, (mx0 + pad, 0.006, mz0 + pad * 0.65), (mx1 - pad, 0.016, mz1 - pad * 0.65), "mat-coir", bevel=0.004)
        # Subtle ribbed coir weave stripes
        for k in range(5):
            rz = mz0 + pad * 0.85 + (mz1 - mz0 - 1.7 * pad) * (k + 0.5) / 5
            body.plate(
                [
                    (mx0 + pad + 0.03, 0.017, rz - 0.006),
                    (mx1 - pad - 0.03, 0.017, rz - 0.006),
                    (mx1 - pad - 0.03, 0.017, rz + 0.006),
                    (mx0 + pad + 0.03, 0.017, rz + 0.006),
                ],
                "wood-mid",
                UP,
            )

    def walls(self) -> None:
        """The back wall in textured brick with 3D relief masonry courses, brick lintel over the
        window, Victorian fluted pilasters, panelled wainscot with fielded panels, a contoured
        dado rail, and a stepped skirting board."""
        body, wall = self.body, self.wall
        w_left, w_right = self.wx(LEFT), self.wx(RIGHT)
        win_x0, win_x1 = self.wx(330), self.wx(454)
        win_y_top, win_y_bot = self.y(116), self.y(272)
        ceil_y = self.top

        # Solid masonry back wall sections (0.28 m thick) leaving the window aperture open
        for x0, x1, y0, y1 in (
            (w_left, win_x0, 0.0, ceil_y),
            (win_x1, w_right, 0.0, ceil_y),
            (win_x0, win_x1, win_y_top, ceil_y),
            (win_x0, win_x1, 0.0, win_y_bot),
        ):
            add_box(body, (x0, y0, wall - 0.28), (x1, y1, wall), "brick")

        # Recessed horizontal mortar joint strips across visible brick area (y from dado to ceiling)
        dado_y = self.y(378)
        course_h = 0.125
        y = dado_y + 0.04
        while y < ceil_y - 0.05:
            spans = (
                [(w_left, win_x0), (win_x1, w_right)]
                if win_y_bot - 0.02 < y < win_y_top + 0.02
                else [(w_left, w_right)]
            )
            for sx0, sx1 in spans:
                add_box(body, (sx0, y - 0.005, wall - 0.002), (sx1, y + 0.005, wall + 0.005), "mortar")
            y += course_h

        # 3D relief accent bricks (authentic English pub stretcher bond) catching upper-left light
        door_x0, door_x1 = self.wx(52), self.wx(230)
        fame_x0, fame_x1 = self.wx(490), self.wx(702)
        fame_y0, fame_y1 = self.y(344), self.y(140)
        sign_x0, sign_x1 = self.wx(852), self.wx(1198)
        sign_y0, sign_y1 = self.y(128), self.y(56)

        brick_len = 0.275
        brick_h = course_h - 0.014
        y = dado_y + 0.04 + 0.007
        row_i = 0
        while y + brick_h < ceil_y - 0.08:
            stagger = (row_i % 2) * (brick_len * 0.5)
            x = self.wx(-20) + stagger
            col_i = 0
            while x + brick_len < self.wx(1300):
                hval = (row_i * 41 + col_i * 23 + (row_i ^ col_i) * 13) % 31
                if hval in (2, 9, 15, 22, 28):
                    bx0, bx1 = x, x + brick_len - 0.014
                    by0, by1 = y, y + brick_h
                    overlaps_win = bx1 > win_x0 - 0.08 and bx0 < win_x1 + 0.08 and by1 > win_y_bot - 0.08 and by0 < win_y_top + 0.16
                    overlaps_door = bx1 > door_x0 and bx0 < door_x1 and by0 < self.y(126)
                    overlaps_fame = bx1 > fame_x0 and bx0 < fame_x1 and by1 > fame_y0 and by0 < fame_y1
                    overlaps_sign = bx1 > sign_x0 and bx0 < sign_x1 and by1 > sign_y0 and by0 < sign_y1
                    if not (overlaps_win or overlaps_door or overlaps_fame or overlaps_sign):
                        tone = "brick-warm" if hval in (2, 15, 28) else "mortar"
                        depth_out = 0.015 if tone == "brick-warm" else 0.011
                        add_bevel_rect_z(
                            body, bx0, bx1, by0, by1, wall - 0.004, wall + depth_out, 0.005, tone
                        )
                x += brick_len
                col_i += 1
            y += course_h
            row_i += 1

        # Soldier-course brick lintel arch header over the stage window
        lintel_n = 9
        lx0, lx1 = win_x0 - 0.08, win_x1 + 0.08
        lw = (lx1 - lx0) / lintel_n
        for k in range(lintel_n):
            bx0 = lx0 + k * lw + 0.005
            bx1 = lx0 + (k + 1) * lw - 0.005
            # Subtle keystone height lift in the middle
            mid_lift = 0.025 if k == lintel_n // 2 else (0.010 if abs(k - lintel_n // 2) == 1 else 0.0)
            tone = "brick-warm" if k % 2 == 0 else "mortar"
            add_bevel_rect_z(
                body,
                bx0,
                bx1,
                win_y_top + 0.01,
                win_y_top + 0.165 + mid_lift,
                wall - 0.01,
                wall + 0.028 + (0.01 if k == lintel_n // 2 else 0.0),
                0.007,
                tone,
            )

        # Victorian timber wall pilasters framing the bays (left of door, between fame & bar, far right)
        pilaster_xs = (self.wx(20), self.wx(734), self.wx(1265))
        for px in pilaster_xs:
            pw = 0.085
            # Plinth base
            add_bevel_rect_z(body, px - pw * 1.18, px + pw * 1.18, 0.0, dado_y + 0.02, wall - 0.01, wall + 0.075, 0.012, "wood-dark")
            # Main pilaster shaft from dado to wall beam
            add_bevel_rect_z(body, px - pw, px + pw, dado_y, ceil_y - 0.08, wall - 0.01, wall + 0.055, 0.010, "wainscot")
            # Twin vertical flutes/recesses carved down the shaft
            for fx in (-pw * 0.34, pw * 0.34):
                add_box(body, (px + fx - 0.011, dado_y + 0.12, wall + 0.052), (px + fx + 0.011, ceil_y - 0.24, wall + 0.062), "moulding")
            # Moulded capital at top
            add_bevel_rect_z(body, px - pw * 1.25, px + pw * 1.25, ceil_y - 0.20, ceil_y - 0.12, wall - 0.01, wall + 0.085, 0.012, "rail")
            add_bevel_rect_z(body, px - pw * 1.4, px + pw * 1.4, ceil_y - 0.12, ceil_y - 0.04, wall - 0.01, wall + 0.11, 0.012, "wood-dark")

        # Wainscoting (lower timber wall panelling) broken cleanly by the street door
        wain_top = self.y(384)
        skirt_top = self.y(460)
        for sx0_px, sx1_px in ((LEFT, 60), (222, RIGHT)):
            sx0, sx1 = self.wx(sx0_px), self.wx(sx1_px)
            # Base wainscot backing board
            add_box(body, (sx0, 0.0, wall - 0.005), (sx1, wain_top, wall + 0.032), "wainscot")

            # Contoured Victorian dado rail along top of wainscoting (extruded multi-step profile)
            rail_prof = [
                (wain_top - 0.055, wall),
                (wain_top - 0.055, wall + 0.048),
                (wain_top - 0.032, wall + 0.058),
                (wain_top - 0.010, wall + 0.082),
                (wain_top + 0.022, wall + 0.090),
                (wain_top + 0.055, wall + 0.084),
                (wain_top + 0.072, wall + 0.060),
                (wain_top + 0.076, wall),
            ]
            add_extrude_x(body, sx0 - 0.02, sx1 + 0.02, rail_prof, "rail", smooth=True)
            # Dark under-cove accent strip below the dado rail
            add_box(body, (sx0, wain_top - 0.068, wall + 0.030), (sx1, wain_top - 0.048, wall + 0.046), "moulding")

            # Stepped Victorian skirting board along the floor
            skirt_prof = [
                (0.0, wall),
                (0.0, wall + 0.068),
                (skirt_top * 0.72, wall + 0.068),
                (skirt_top * 0.92, wall + 0.056),
                (skirt_top + 0.025, wall + 0.034),
                (skirt_top + 0.025, wall),
            ]
            add_extrude_x(body, sx0, sx1, skirt_prof, "skirting", smooth=False)

        # Fielded Victorian wainscot panels across the exposed left & stage wall
        panel_y0 = skirt_top + 0.055
        panel_y1 = wain_top - 0.095
        for px0, px1 in ((232, 348), (360, 476), (488, 604), (616, 720)):
            add_fielded_panel(
                body,
                self.wx(px0),
                self.wx(px1),
                panel_y0,
                panel_y1,
                wall + 0.032,
                frame_w=0.032,
                recess_d=0.016,
                field_out=0.016,
                field_bevel=0.012,
                part_recess="moulding",
                part_field="wainscot-field",
            )
        # Small panel to the left of the street door
        add_fielded_panel(
            body,
            self.wx(-50),
            self.wx(48),
            panel_y0,
            panel_y1,
            wall + 0.032,
            frame_w=0.032,
            recess_d=0.016,
            field_out=0.016,
            field_bevel=0.012,
            part_recess="moulding",
            part_field="wainscot-field",
        )

    def shell(self) -> None:
        """The rest of the closed set (#232): the side walls at LEFT and RIGHT and the plain front
        wall behind the camera, in brick, with the floor and ceiling carried to them. The right
        wall, which the close-ups at the bar look at, is dressed like the back wall's lower half:
        wainscot, dado rail and skirting, the kitchen door, and two framed photos of past acts;
        the left one gets the wainscot only."""
        room, body, wall, top = self.room, self.body, self.wall, self.top
        left, right = self.wx(LEFT), self.wx(RIGHT)
        sides = room.sides(wall)
        if left > sides[0] or right < sides[1]:
            raise ValueError(f"the side walls {left:.2f}, {right:.2f} are inside {sides}")
        room.shell(body, left, right, wall, top, "brick-dark", floor="boards", ceiling="ceiling")
        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "door",
            "door-panel": "door-panel",
            "handle": "brass",
            "frame": "frame",
            "picture": "photo",
            "poster": "poster-red",
            "poster-mark": "cream",
        }
        rail, skirting = self.y(384), self.y(460)
        trim = {key: parts[key] for key in ("wainscot", "rail", "skirting")}
        room.dress(body, left, wall, 1.0, trim, rail, skirting)
        # The kitchen door, two photos of past acts either side of it and a gig poster.
        room.dress(body, right, wall, -1.0, parts, rail, skirting, door=2.2, pictures=(0.6, 3.8), poster=5.2)

    def ceiling(self) -> None:
        """The planked dark timber ceiling, moulded wall plate beam, chamfered heavy joists
        running out across the room, carved timber wall corbels, and iron strap brackets."""
        body, wall, top = self.body, self.wall, self.top
        # Single-sided downward-facing ceiling plane so overhead sun still illuminates the room
        body.plate(
            [(-14, top, wall), (14, top, wall), (14, top, 4), (-14, top, 4)], "ceiling", (0, -1, 0)
        )
        # Ceiling plank seams running parallel to back wall
        z = wall + 0.55
        while z < 3.5:
            body.plate(
                [(-14, top - 0.004, z), (14, top - 0.004, z), (14, top - 0.004, z + 0.025), (-14, top - 0.004, z + 0.025)],
                "ceiling-seam",
                (0, -1, 0),
            )
            z += 0.58

        # Chamfered timber wall-plate cornice beam running along the top of the back wall
        w_left, w_right = self.wx(LEFT), self.wx(RIGHT)
        beam_prof = [
            (top, wall - 0.02),
            (top - 0.145, wall - 0.02),
            (top - 0.145, wall + 0.13),
            (top - 0.105, wall + 0.18),
            (top, wall + 0.18),
        ]
        add_extrude_x(body, w_left, w_right, beam_prof, "joists", smooth=False)
        # Subtle warm wood cornice trim below the wall beam
        add_extrude_x(
            body,
            w_left,
            w_right,
            [(top - 0.145, wall), (top - 0.185, wall), (top - 0.185, wall + 0.07), (top - 0.145, wall + 0.11)],
            "wood-dark",
        )

        # Four heavy chamfered timber ceiling joists + carved wooden wall corbels + iron straps.
        # Placed cleanly across structural bays so "THE THREE CROWS" is framed without occlusion.
        joist_w = 0.175
        joist_h = 0.275
        cham = 0.036
        for x_px in (145, 470, 792, 1218):
            cx = self.lens.at(x_px + 8, 40, wall).x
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

            # Carved curved timber corbel bracket supporting the joist against the brick wall
            cw = hw * 0.80
            corbel_yz = [
                (top - joist_h + 0.02, wall),
                (top - joist_h - 0.28, wall),
                (top - joist_h - 0.26, wall + 0.05),
                (top - joist_h - 0.18, wall + 0.075),
                (top - joist_h - 0.09, wall + 0.135),
                (top - joist_h - 0.03, wall + 0.23),
                (top - joist_h + 0.02, wall + 0.28),
            ]
            add_extrude_x(body, cx - cw, cx + cw, corbel_yz, "wood-dark", smooth=False)

            # Wrought-iron U-strap collar & brass bolt heads wrapping the joist near the wall
            sw = hw + 0.012
            s_prof = [
                (cx - sw, top - 0.02),
                (cx - sw, top - joist_h + cham - 0.008),
                (cx - sw + cham, top - joist_h - 0.012),
                (cx + sw - cham, top - joist_h - 0.012),
                (cx + sw, top - joist_h + cham - 0.008),
                (cx + sw, top - 0.02),
            ]
            add_extrude_z(body, wall + 0.22, wall + 0.32, s_prof, "iron", smooth=False)
            for side in (-1, 1):
                for by in (top - 0.09, top - 0.19):
                    add_ellipsoid(
                        body,
                        (cx + side * (sw + 0.005), by, wall + 0.27),
                        (0.012, 0.016, 0.016),
                        "brass-warm",
                        u_segs=8,
                        v_segs=4,
                    )

    def window(self) -> None:
        """The deep-set Victorian pub window over the stage: brick reveal, moulded timber frame
        with bevelled sash mullions and brass latch, thick bullnose corbelled sill, and cozy
        windowsill pub accents (a terracotta ivy pot on the left and a bottle-candle on the right)."""
        body, wall = self.body, self.wall
        x0, x1 = self.wx(330), self.wx(454)
        y_top, y_bot = self.y(116), self.y(272)
        xm = 0.5 * (x0 + x1)
        ym = 0.5 * (y_top + y_bot)

        # Deep inner reveal casing lining the brick aperture
        casing_t = 0.035
        z_in, z_out = wall - 0.26, wall + 0.015
        add_box(body, (x0, y_top - casing_t, z_in), (x1, y_top, z_out), "window-frame")
        add_box(body, (x0, y_bot, z_in), (x1, y_bot + casing_t, z_out), "window-frame")
        add_box(body, (x0, y_bot, z_in), (x0 + casing_t, y_top, z_out), "window-frame")
        add_box(body, (x1 - casing_t, y_bot, z_in), (x1, y_top, z_out), "window-frame")

        # Recessed outer perimeter frame lip standing slightly proud on the brick face
        trim_w = 0.042
        for tx0, tx1, ty0, ty1 in (
            (x0 - trim_w, x1 + trim_w, y_top - 0.01, y_top + trim_w * 0.85),
            (x0 - trim_w, x0 + 0.015, y_bot, y_top),
            (x1 - 0.015, x1 + trim_w, y_bot, y_top),
        ):
            add_bevel_rect_z(body, tx0, tx1, ty0, ty1, wall - 0.01, wall + 0.036, 0.008, "window-frame")

        # Sash frame & bevelled glazing bars (central transom + mullion + subtle upper transom bar)
        z_sash = wall - 0.14
        bar_w = 0.034
        # Outer sash rails inside the reveal
        add_box(body, (x0 + 0.02, y_top - 0.055, z_sash - 0.03), (x1 - 0.02, y_top - 0.015, z_sash + 0.035), "window-frame", bevel=0.006)
        add_box(body, (x0 + 0.02, y_bot + 0.015, z_sash - 0.03), (x1 - 0.02, y_bot + 0.055, z_sash + 0.035), "window-frame", bevel=0.006)
        # Central vertical mullion & horizontal meeting rail (sash bar)
        add_box(body, (xm - bar_w * 0.5, y_bot + 0.02, z_sash - 0.025), (xm + bar_w * 0.5, y_top - 0.02, z_sash + 0.035), "window-frame", bevel=0.006)
        add_box(body, (x0 + 0.02, ym - bar_w * 0.65, z_sash - 0.02), (x1 - 0.02, ym + bar_w * 0.65, z_sash + 0.045), "window-frame", bevel=0.007)
        # Slender brass sash-lock latch centred on the meeting rail
        add_box(body, (xm - 0.024, ym + bar_w * 0.55, z_sash + 0.01), (xm + 0.024, ym + bar_w * 0.55 + 0.028, z_sash + 0.055), "brass", bevel=0.005)
        add_ellipsoid(body, (xm, ym + bar_w * 0.55 + 0.034, z_sash + 0.042), (0.014, 0.014, 0.014), "brass-warm", u_segs=8, v_segs=5)

        # Thick bullnose-moulded timber window sill overhanging the brick wall
        sx0, sx1 = self.wx(312), self.wx(472)
        sill_top = y_bot + 0.015
        sill_bot = self.y(284)
        sill_prof = [
            (sill_top, wall - 0.27),
            (sill_bot, wall - 0.27),
            (sill_bot, wall + 0.105),
            (sill_bot + 0.018, wall + 0.145),
            (sill_top - 0.028, wall + 0.165),
            (sill_top - 0.008, wall + 0.160),
            (sill_top, wall + 0.138),
        ]
        add_extrude_x(body, sx0, sx1, sill_prof, "sill", smooth=True)
        # Stepped dark apron moulding + two carved wooden sill corbels underneath
        add_bevel_rect_z(body, sx0 + 0.03, sx1 - 0.03, sill_bot - 0.045, sill_bot + 0.004, wall - 0.01, wall + 0.065, 0.008, "wood-dark")
        for cx in (sx0 + 0.11, sx1 - 0.11):
            corbel = [
                (sill_bot + 0.005, wall),
                (sill_bot - 0.135, wall),
                (sill_bot - 0.125, wall + 0.032),
                (sill_bot - 0.065, wall + 0.055),
                (sill_bot - 0.015, wall + 0.105),
                (sill_bot + 0.005, wall + 0.120),
            ]
            add_extrude_x(body, cx - 0.035, cx + 0.035, corbel, "wood-dark")

        # Cozy pub windowsill props (tucked at left & right corners, well clear of central mic stand)
        # Left corner: small terracotta pot with lush stylised pub ivy leaves
        px, pz = x0 + 0.11, wall + 0.02
        pot_prof = [
            (sill_top, 0.038),
            (sill_top + 0.075, 0.054),
            (sill_top + 0.078, 0.062),
            (sill_top + 0.098, 0.062),
            (sill_top + 0.098, 0.046),
        ]
        add_lathe(body, px, pz, pot_prof, "brick-warm", sides=12, smooth=True)
        add_ellipsoid(body, (px, sill_top + 0.092, pz), (0.048, 0.018, 0.048), "wood-dark", u_segs=10, v_segs=4)
        # Clustered ivy leaves & trailing vine tendrils draping over the wooden sill edge
        for dx, dy, dz, rx, ry, rz, rot in (
            (-0.025, 0.125, 0.015, 0.044, 0.028, 0.036, (10, 15, 25)),
            (0.028, 0.138, -0.010, 0.046, 0.030, 0.036, (-12, -18, -20)),
            (0.000, 0.160, 0.008, 0.040, 0.032, 0.036, (8, 5, 10)),
            (0.040, 0.102, 0.050, 0.036, 0.022, 0.032, (28, 12, -25)),
            (-0.038, 0.100, 0.045, 0.034, 0.020, 0.030, (25, -15, 30)),
            (0.055, 0.058, 0.105, 0.030, 0.022, 0.022, (40, 20, -35)),
            (0.068, 0.012, 0.145, 0.026, 0.024, 0.018, (55, 15, -20)),
            (0.058, -0.036, 0.162, 0.022, 0.022, 0.016, (65, 10, -15)),
        ):
            add_ellipsoid(
                body,
                (px + dx, sill_top + dy, pz + dz),
                (rx, ry, rz),
                "bottle-green" if dy > 0.07 else "lamp-shade",
                u_segs=8,
                v_segs=5,
                rot_xyz=rot,
            )

        # Right corner: stubby green pub bottle holding a melted cream candle & glowing flame
        bx, bz = x1 - 0.10, wall + 0.025
        bot_prof = [
            (sill_top, 0.038),
            (sill_top + 0.008, 0.040),
            (sill_top + 0.105, 0.040),
            (sill_top + 0.135, 0.032),
            (sill_top + 0.155, 0.016),
            (sill_top + 0.195, 0.015),
            (sill_top + 0.200, 0.019),
            (sill_top + 0.208, 0.017),
        ]
        add_lathe(body, bx, bz, bot_prof, "bottle-green", sides=14, smooth=True)
        # Dripping cream wax collar + candle stub
        wax_prof = [
            (sill_top + 0.190, 0.024),
            (sill_top + 0.205, 0.022),
            (sill_top + 0.215, 0.014),
            (sill_top + 0.275, 0.013),
            (sill_top + 0.282, 0.010),
        ]
        add_lathe(body, bx, bz, wax_prof, "cream", sides=10, smooth=True)
        # Warm glowing candle flame teardrop
        add_ellipsoid(body, (bx, sill_top + 0.305, bz), (0.011, 0.024, 0.011), "bulbs", u_segs=8, v_segs=5)

    def outside(self) -> None:
        """The Punland evening through the window: multi-layered Victorian rooftops with
        chimneys and warm glowing windows, far dusk towers in the STYLE.md depth ramp, and
        the three-band dusk sky (dusk blue -> haze violet -> horizon clay)."""
        room, lens = self.room, self.lens
        city = room.body()

        # Near-mid street buildings across the road (z = -16, depth-1) with pitched roofs & chimneys
        near_z = -16.0
        for x, y, w, gable_h, wins in (
            (328, 198, 28, 14, ((336, 214), (346, 232))),
            (358, 176, 32, 17, ((366, 192), (378, 192), (368, 218), (380, 236))),
            (395, 222, 20, 10, ((402, 234),)),
            (419, 190, 35, 15, ((427, 206), (439, 206), (431, 230))),
        ):
            # Main building block
            room.far(city, lens.box(x, y, w, 300 - y, near_z, 4))
            # Pitched gable roof
            roof_pts = [(x - 2, y + 1), (x + w * 0.5, y - gable_h), (x + w + 2, y + 1)]
            room.far(city, lens.outline(roof_pts, near_z, 4))
            # Chimney stack on side of roof
            cx_ch = x + w * 0.74
            room.far(city, lens.box(cx_ch, y - gable_h - 4, 5, gable_h + 6, near_z - 0.5, 1.5))
            # Warm lit apartment windows glowing softly in the dusk
            for wx_p, wy_p in wins:
                city.hull(lens.box(wx_p, wy_p, 5, 7, near_z + 0.08, 0.1), "window-glow")

        # Far skyline silhouettes (z = -44, depth-2 / depth-3) with spires & stepped roofs
        far_z = -44.0
        for x, y, w, spire in (
            (338, 152, 18, False),
            (366, 138, 20, True),
            (402, 174, 14, False),
            (432, 144, 24, True),
        ):
            room.far(city, lens.box(x, y, w, 300 - y, far_z, 6))
            if spire:
                room.far(city, lens.outline([(x + 3, y), (x + w * 0.5, y - 16), (x + w - 3, y)], far_z, 4))
        city.finish("city")

        # Three-band STYLE.md dusk sky gradient behind the city (dusk blue -> haze violet -> clay)
        sky = room.body()
        for part, top_px, bot_px in (("night", 95, 150), ("haze", 150, 194), ("horizon", 194, 285)):
            sky.hull(lens.box(310, top_px, 165, bot_px - top_px, -150, 1), part)
        sky.finish("sky")

    # --- The hotspots: `hit_door`, `hit_stage` and `hit_fame`. ------------------------------------

    def door(self) -> None:
        """The street door (`hit_door`): moulded Victorian architrave & cornice pediment, deep
        green panelled door, bevelled multi-pane upper glazing showing the dusk street & curved
        festoon lights, deeply fielded lower wood panels, brass kickplate, and curved brass pull."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        # Outer doorway coordinates matching baseline hit_door screen bounds (x=60..222, y=138..470)
        fx0, fx1 = self.wx(60), self.wx(222)
        fy_top, fy_bot = self.y(138), 0.0
        ix0, ix1 = self.wx(74), self.wx(208)
        iy_top = self.y(152)

        # Moulded Victorian architrave door jambs with plinth blocks at the floor
        plinth_h = self.y(450)
        for jx0, jx1 in ((fx0, ix0), (ix1, fx1)):
            # Base plinth block
            add_bevel_rect_z(door, jx0 - 0.01, jx1 + 0.005, fy_bot, plinth_h, wall - 0.01, wall + 0.082, 0.009, "door-frame")
            # Main fluted/stepped jamb post
            add_bevel_rect_z(door, jx0, jx1, plinth_h, iy_top + 0.02, wall - 0.01, wall + 0.068, 0.010, "door-frame")
            # Inner stepped stop moulding
            stop_x0 = jx1 - 0.028 if jx0 == fx0 else jx0
            stop_x1 = jx1 if jx0 == fx0 else jx0 + 0.028
            add_box(door, (stop_x0, fy_bot, wall + 0.01), (stop_x1, iy_top, wall + 0.052), "wood-dark")

        # Stepped cornice header & lintel crowning the top of the doorway
        add_bevel_rect_z(door, fx0 - 0.01, fx1 + 0.01, iy_top, fy_top, wall - 0.01, wall + 0.072, 0.010, "door-frame")
        cornice_prof = [
            (fy_top - 0.015, wall),
            (fy_top - 0.015, wall + 0.078),
            (fy_top + 0.018, wall + 0.115),
            (fy_top + 0.048, wall + 0.125),
            (fy_top + 0.055, wall),
        ]
        add_extrude_x(door, fx0 - 0.045, fx1 + 0.045, cornice_prof, "door-frame", smooth=False)

        # Solid recessed bottle-green pub door leaf (framed stiles + rails around upper glass opening)
        gx0, gx1 = self.wx(88), self.wx(194)
        gy_top, gy_bot = self.y(166), self.y(290)
        dz_back, dz_front = wall - 0.01, wall + 0.036
        # Left & right stiles, top rail, lock rail & bottom half
        for rx0, rx1, ry0, ry1 in (
            (ix0, gx0, fy_bot, iy_top),
            (gx1, ix1, fy_bot, iy_top),
            (gx0, gx1, gy_top, iy_top),
            (gx0, gx1, fy_bot, gy_bot),
        ):
            add_bevel_rect_z(door, rx0, rx1, ry0, ry1, dz_back, dz_front, 0.006, "door")

        # Bevelled window-pane glazing surround & layered twilight street scene inside the glass
        z_sky = wall + 0.008
        # Two-tone dusk sky visible behind glass
        add_box(door, (gx0, gy_bot, z_sky - 0.006), (gx1, gy_top, z_sky), "night")
        add_box(door, (gx0, gy_bot, z_sky - 0.002), (gx1, gy_bot + (gy_top - gy_bot) * 0.34, z_sky + 0.003), "haze")
        # Street building silhouettes with warm little windows across the High Street
        for bx_p, by_p, bw_p, bh_p, lit_win in (
            (88, 240, 22, 50, (96, 254)),
            (112, 220, 28, 70, (120, 236)),
            (142, 236, 18, 54, None),
            (162, 248, 32, 42, (174, 260)),
        ):
            bx0, bx1 = self.wx(bx_p), self.wx(bx_p + bw_p)
            by0, by1 = self.y(by_p + bh_p), self.y(by_p)
            add_box(door, (bx0, by0, z_sky + 0.002), (bx1, by1, z_sky + 0.008), "depth-1")
            if lit_win:
                wx0, wx1 = self.wx(lit_win[0]), self.wx(lit_win[0] + 6)
                wy0, wy1 = self.y(lit_win[1] + 8), self.y(lit_win[1])
                add_box(door, (wx0, wy0, z_sky + 0.008), (wx1, wy1, z_sky + 0.011), "window-glow")

        # Smooth catenary street festoon wire & rounded glowing bulbs outside the door glass
        z_fest = wall + 0.020
        fest_pts = [
            tuple(lens.at(88 + (194 - 88) * k / 10, 198 + 16 * math.sin(math.pi * k / 10), z_fest))
            for k in range(11)
        ]
        add_tube(door, fest_pts, 0.004, "wire", sides=6, smooth=True)
        for k in (2, 4, 6, 8):
            bp = fest_pts[k]
            add_lathe(door, bp[0], bp[2] + 0.002, [(bp[1] - 0.002, 0.006), (bp[1] - 0.012, 0.006)], "wire", sides=6)
            add_ellipsoid(door, (bp[0], bp[1] - 0.026, bp[2] + 0.003), (0.015, 0.019, 0.013), "bulbs", u_segs=8, v_segs=5)

        # Crisp bevelled glazing frame & Victorian mullions (lower transom keeps festoon swag clear)
        gxm = 0.5 * (gx0 + gx1)
        gym = gy_bot + (gy_top - gy_bot) * 0.36
        gt = 0.026
        for mx0, mx1, my0, my1 in (
            (gx0, gx1, gy_top - gt, gy_top + 0.006),
            (gx0, gx1, gy_bot - 0.006, gy_bot + gt),
            (gx0 - 0.006, gx0 + gt, gy_bot, gy_top),
            (gx1 - gt, gx1 + 0.006, gy_bot, gy_top),
            (gxm - gt * 0.55, gxm + gt * 0.55, gy_bot, gy_top),
            (gx0, gx1, gym - gt * 0.42, gym + gt * 0.42),
        ):
            add_bevel_rect_z(door, mx0, mx1, my0, my1, z_fest + 0.006, wall + 0.044, 0.005, "glazing")

        # Deeply fielded Victorian lower wood panels (two side-by-side tall panels)
        py_top = self.y(316)
        py_bot = self.y(442)
        p_mid = 0.5 * (gx0 + gx1)
        for px0, px1 in ((gx0 + 0.01, p_mid - 0.028), (p_mid + 0.028, gx1 - 0.01)):
            add_fielded_panel(
                door,
                px0,
                px1,
                py_bot,
                py_top,
                dz_front,
                frame_w=0.024,
                recess_d=0.014,
                field_out=0.016,
                field_bevel=0.014,
                part_recess="glazing",
                part_field="door-panel",
            )

        # Gleaming brass kickplate across the bottom of the pub door
        add_bevel_rect_z(door, ix0 + 0.04, ix1 - 0.04, fy_bot + 0.015, self.y(452), dz_front - 0.002, dz_front + 0.010, 0.004, "brass-warm")

        # Sculpted Victorian brass pull handle on a bevelled backplate + keyhole plate
        hx = self.wx(186)
        hy0, hy1 = self.y(366), self.y(324)
        add_bevel_rect_z(door, hx - 0.032, hx + 0.032, hy0 - 0.035, hy1 + 0.035, dz_front, dz_front + 0.012, 0.006, "brass-warm")
        # Curved brass D-pull bar standing proud of the backplate
        handle_spine = [
            (hx, hy1 + 0.005, dz_front + 0.008),
            (hx, hy1 - 0.005, dz_front + 0.056),
            (hx, 0.5 * (hy0 + hy1), dz_front + 0.068),
            (hx, hy0 + 0.005, dz_front + 0.056),
            (hx, hy0 - 0.005, dz_front + 0.008),
        ]
        add_tube(door, handle_spine, [0.014, 0.015, 0.017, 0.015, 0.014], "brass", sides=10, smooth=True)
        # Decorative brass keyhole escutcheon just below the handle
        add_ellipsoid(door, (hx, hy0 - 0.075, dz_front + 0.008), (0.018, 0.024, 0.008), "brass", u_segs=8, v_segs=4)
        # Two brass door hinges on the left jamb
        for hy_p in (210, 415):
            add_lathe(door, ix0 + 0.008, wall + 0.044, [(self.y(hy_p) - 0.045, 0.011), (self.y(hy_p) + 0.045, 0.011)], "brass-warm", sides=8)

        self.room.hotspot("door", door.finish("door"))

    def stage(self) -> None:
        """The low timber live-music stage (`hit_stage`) under the window: planked oak deck with
        bullnose nosing, brass edge strip and corner guards, fielded front skirt panels, low brass
        stage footlights, a vintage tube guitar amp with coiled cable, an angled floor monitor
        wedge, and a classic ribbed-chrome vocal mic on a cast-iron stand."""
        lens, wall = self.lens, self.wall
        front = lens.depth_at(522)
        stage = self.room.body()

        x0 = lens.at(230, 474, front).x
        x1 = lens.at(710, 474, front).x
        deck = lens.at(640, 474, front).y
        nosing_h = 0.055
        skirt_top = deck - nosing_h
        z_back = wall + 0.02

        # Recessed dark plinth kick-base along bottom of the stage
        add_box(stage, (x0 + 0.02, 0.0, z_back), (x1 - 0.02, 0.055, front - 0.015), "wood-dark")

        # Main timber stage carcass
        add_box(stage, (x0, 0.05, z_back), (x1, skirt_top, front), "stage")

        # Four fielded Victorian panels + pilaster stiles across the front skirt of the stage
        n_bays = 4
        bay_w = (x1 - x0) / n_bays
        for i in range(n_bays):
            bx0 = x0 + i * bay_w + 0.055
            bx1 = x0 + (i + 1) * bay_w - 0.055
            add_fielded_panel(
                stage,
                bx0,
                bx1,
                0.085,
                skirt_top - 0.032,
                front,
                frame_w=0.022,
                recess_d=0.012,
                field_out=0.012,
                field_bevel=0.010,
                part_recess="wood-dark",
                part_field="bar-field",
            )
        # Corner & bay divider pilasters on stage skirt
        for i in range(n_bays + 1):
            px = x0 + i * bay_w
            pw = 0.028 if 0 < i < n_bays else 0.034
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

        # Bullnose-moulded warm oak stage nosing overhanging front & sides (keeping z <= front + 0.032)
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
        # Side end-cap bullnose mouldings so stage looks crafted from overview angle too
        for sx0, sx1 in ((x0 - 0.022, x0 + 0.015), (x1 - 0.015, x1 + 0.022)):
            add_box(stage, (sx0, skirt_top, z_back), (sx1, deck, front + 0.018), "stage-nosing", bevel=0.008)

        # Gleaming brass edge nosing strip & corner guard brackets along front of stage
        brass_prof = [
            (deck + 0.002, front + 0.002),
            (deck + 0.002, front + 0.022),
            (deck - 0.007, front + 0.031),
            (deck - 0.022, front + 0.034),
            (deck - 0.022, front + 0.025),
            (deck - 0.005, front + 0.002),
        ]
        add_extrude_x(stage, x0 - 0.020, x1 + 0.020, brass_prof, "brass", smooth=True)

        # Planked timber stage floorboards on top of deck
        plank_d = 0.24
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

        # Two low vintage dark-iron & brass theater footlight hoods along the front deck edge
        for fl_px in (316, 558):
            fx = lens.at(fl_px, 474, front).x
            fz = front - 0.075
            # Curved arched dark-iron shell with brass top rib shielding the front
            hood_prof = [
                (deck, fz + 0.052),
                (deck + 0.048, fz + 0.046),
                (deck + 0.078, fz + 0.018),
                (deck + 0.082, fz - 0.026),
                (deck + 0.064, fz - 0.026),
                (deck + 0.060, fz + 0.010),
                (deck + 0.010, fz + 0.030),
                (deck, fz + 0.030),
            ]
            add_extrude_x(stage, fx - 0.085, fx + 0.085, hood_prof, "iron", smooth=True)
            # Gleaming brass hood lip & end caps
            add_tube(
                stage,
                [(fx - 0.086, deck + 0.075, fz - 0.024), (fx + 0.086, deck + 0.075, fz - 0.024)],
                0.008,
                "brass",
                sides=8,
            )
            add_box(stage, (fx - 0.090, deck, fz - 0.022), (fx - 0.080, deck + 0.072, fz + 0.048), "brass-warm", bevel=0.004)
            add_box(stage, (fx + 0.080, deck, fz - 0.022), (fx + 0.090, deck + 0.072, fz + 0.048), "brass-warm", bevel=0.004)
            # Warm glowing footlight bulb tucked inside
            add_ellipsoid(stage, (fx, deck + 0.044, fz - 0.014), (0.056, 0.026, 0.024), "bulbs", u_segs=10, v_segs=5)

        # Angled floor wedge monitor at the back-left corner of the stage (balancing the right amp)
        mx = lens.at(286, 474, front).x
        mz = z_back + 0.44
        mw = 0.23
        wedge_yz = [
            (deck, mz - 0.16),
            (deck, mz + 0.16),
            (deck + 0.07, mz + 0.18),
            (deck + 0.25, mz - 0.04),
            (deck + 0.25, mz - 0.16),
        ]
        add_extrude_x(stage, mx - mw, mx + mw, wedge_yz, "amp", smooth=False)
        # Recessed grille face sloping up toward performer
        grille_yz = [
            (deck + 0.085, mz + 0.165),
            (deck + 0.232, mz - 0.022),
            (deck + 0.238, mz - 0.012),
            (deck + 0.092, mz + 0.175),
        ]
        add_extrude_x(stage, mx - mw + 0.028, mx + mw - 0.028, grille_yz, "amp-grille", smooth=False)
        # Cream piping edge on monitor
        add_box(stage, (mx - mw - 0.004, deck, mz + 0.14), (mx + mw + 0.004, deck + 0.018, mz + 0.168), "amp-piping")

        # Vintage tube guitar amplifier on the stage's right, slightly angled inward (-9 deg)
        ax0, az0 = lens.at(650, 474, front).x, front - 0.48
        ang = math.radians(-9.0)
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
                add_loft(stage, [ring_l(z0l, b * 0.8), ring_l(z0l + b, 0.0), ring_l(z1l - b, 0.0), ring_l(z1l, b * 0.8)], part, smooth=False)
            else:
                r0 = [amp_pt(x0l, y0l, z0l), amp_pt(x1l, y0l, z0l), amp_pt(x1l, y1l, z0l), amp_pt(x0l, y1l, z0l)]
                r1 = [amp_pt(x0l, y0l, z1l), amp_pt(x1l, y0l, z1l), amp_pt(x1l, y1l, z1l), amp_pt(x0l, y1l, z1l)]
                add_loft(stage, [r0, r1], part, smooth=False)

        aw, ah, ad = 0.255, 0.51, 0.155
        # Four little rubber amp feet
        for fx_l in (-aw + 0.045, aw - 0.045):
            for fz_l in (-ad + 0.04, ad - 0.04):
                p = amp_pt(fx_l, 0.0, fz_l)
                add_lathe(stage, p[0], p[2], [(deck, 0.022), (deck + 0.024, 0.026)], "cord", sides=8)
        # Main bevelled leatherette cabinet
        amp_box(-aw, aw, 0.022, ah, -ad, ad, "amp", bevel=0.022)
        # Metal corner protectors on front 4 corners
        for cx_l in (-aw, aw - 0.048):
            for cy_l in (0.022, ah - 0.048):
                amp_box(cx_l - 0.004, cx_l + 0.052, cy_l - 0.004, cy_l + 0.052, ad - 0.045, ad + 0.006, "chrome", bevel=0.008)
        # Cream piping frame around the speaker grille opening
        gw, gy0, gy1 = aw - 0.036, 0.062, ah - 0.115
        amp_box(-gw - 0.010, gw + 0.010, gy0 - 0.010, gy1 + 0.010, ad - 0.01, ad + 0.008, "amp-piping", bevel=0.005)
        # Woven speaker grille cloth slightly recessed inside the piping
        amp_box(-gw, gw, gy0, gy1, ad - 0.01, ad + 0.013, "amp-grille")
        # Subtle vintage horizontal grille ribs & gold diagonal logo badge
        for k in range(5):
            ry = gy0 + (gy1 - gy0) * (k + 0.5) / 5
            amp_box(-gw + 0.01, gw - 0.01, ry - 0.003, ry + 0.003, ad + 0.012, ad + 0.017, "iron")
        amp_box(-gw + 0.028, -gw + 0.155, gy1 - 0.062, gy1 - 0.026, ad + 0.012, ad + 0.024, "sign-gold", bevel=0.005)
        # Top control faceplate (brass/gold panel strip with 5 rotary knobs & glowing pilot jewel)
        amp_box(-gw - 0.005, gw + 0.005, gy1 + 0.018, ah - 0.032, ad - 0.01, ad + 0.010, "brass-warm", bevel=0.004)
        for k in range(5):
            kx = -gw + 0.045 + k * ((2 * gw - 0.14) / 4)
            kp = amp_pt(kx, gy1 + 0.052, ad + 0.020)
            add_ellipsoid(stage, kp, (0.015, 0.015, 0.014), "amp-piping", u_segs=8, v_segs=5)
            kp2 = amp_pt(kx, gy1 + 0.052, ad + 0.028)
            add_ellipsoid(stage, kp2, (0.009, 0.009, 0.008), "iron", u_segs=8, v_segs=4)
        # Glowing red/amber power pilot jewel lamp on right of control panel
        jp = amp_pt(gw - 0.032, gy1 + 0.052, ad + 0.018)
        add_ellipsoid(stage, jp, (0.013, 0.013, 0.012), "lips", u_segs=8, v_segs=5)
        # Curved leather carry handle on top of the amp with chrome brackets
        handle_pts = [
            amp_pt(-0.105, ah - 0.004, 0.0),
            amp_pt(-0.085, ah + 0.032, 0.0),
            amp_pt(0.0, ah + 0.042, 0.0),
            amp_pt(0.085, ah + 0.032, 0.0),
            amp_pt(0.105, ah - 0.004, 0.0),
        ]
        add_tube(stage, handle_pts, 0.013, "wood-dark", sides=8, smooth=True)
        for hx_l in (-0.112, 0.112):
            amp_box(hx_l - 0.016, hx_l + 0.016, ah - 0.005, ah + 0.018, -0.020, 0.020, "chrome", bevel=0.004)

        # Coiled instrument cable plugged into amp and looping neatly across the stage boards
        plug_p = amp_pt(-gw + 0.022, gy1 + 0.052, ad + 0.024)
        cable_pts = [
            plug_p,
            amp_pt(-gw + 0.022, gy1 + 0.040, ad + 0.070),
            amp_pt(-gw - 0.055, 0.22, ad + 0.095),
            amp_pt(-gw - 0.14, 0.012, ad + 0.06),
            (ax0 - 0.48, deck + 0.010, front - 0.32),
            (ax0 - 0.62, deck + 0.010, front - 0.44),
            (ax0 - 0.56, deck + 0.010, front - 0.58),
            (ax0 - 0.40, deck + 0.010, front - 0.54),
        ]
        add_tube(stage, cable_pts, 0.0085, "cord", sides=6, smooth=True)

        # Classic vintage vocal microphone & cast-iron stand at front-left of stage (x_px=390)
        x, z = lens.at(390, 474, front).x, front - 0.35
        # Sculpted heavy round cast-iron weighted base (clean vintage profile)
        base_prof = [
            (deck, 0.165),
            (deck + 0.014, 0.165),
            (deck + 0.034, 0.145),
            (deck + 0.050, 0.095),
            (deck + 0.056, 0.042),
            (deck + 0.088, 0.032),
            (deck + 0.095, 0.018),
        ]
        add_lathe(stage, x, z, base_prof, "iron", sides=16, smooth=True)
        # Brass accent ring around base collar
        add_lathe(stage, x, z, [(deck + 0.082, 0.036), (deck + 0.096, 0.036)], "brass", sides=12, smooth=True)
        # Lower iron stand shaft
        add_lathe(stage, x, z, [(deck + 0.09, 0.015), (deck + 0.78, 0.015)], "iron", sides=10, smooth=True)
        # Knurled chrome/brass telescoping height clutch
        clutch_prof = [
            (deck + 0.76, 0.016),
            (deck + 0.77, 0.025),
            (deck + 0.84, 0.025),
            (deck + 0.85, 0.014),
        ]
        add_lathe(stage, x, z, clutch_prof, "chrome", sides=12, smooth=True)
        # Upper sleek chrome telescoping tube
        add_lathe(stage, x, z, [(deck + 0.84, 0.0105), (deck + 1.24, 0.0105)], "chrome", sides=10, smooth=True)
        # Swivel clamp & angled gooseneck/boom head
        add_ellipsoid(stage, (x, deck + 1.24, z), (0.022, 0.022, 0.022), "iron", u_segs=8, v_segs=5)
        add_tube(
            stage,
            [(x, deck + 1.24, z), (x + 0.01, deck + 1.26, z + 0.055), (x + 0.015, deck + 1.275, z + 0.11)],
            [0.010, 0.010, 0.012],
            "chrome",
            sides=8,
            smooth=True,
        )
        # Iconic vintage ribbed chrome vocal microphone (Shure 55 style) at top (~deck + 1.32)
        mic_c = (x + 0.018, deck + 1.325, z + 0.135)
        # Dark acoustic core inside ribbed cage
        add_ellipsoid(stage, mic_c, (0.031, 0.044, 0.034), "iron", u_segs=10, v_segs=6, rot_xyz=(-18, 0, 0))
        # Gleaming chrome outer dome & ribs
        add_ellipsoid(stage, (mic_c[0], mic_c[1] + 0.008, mic_c[2] + 0.004), (0.035, 0.048, 0.036), "chrome", u_segs=12, v_segs=7, rot_xyz=(-18, 0, 0))
        # Horizontal chrome vintage grill bands wrapping the mic head
        for dy_r in (-0.018, 0.0, 0.018):
            add_ellipsoid(
                stage,
                (mic_c[0], mic_c[1] + dy_r, mic_c[2] + 0.005),
                (0.039, 0.007, 0.040),
                "amp-piping",
                u_segs=12,
                v_segs=4,
                rot_xyz=(-18, 0, 0),
            )
        # Draped microphone cable looping smoothly from mic down the stand onto the stage deck
        mic_cable = [
            (mic_c[0], mic_c[1] - 0.045, mic_c[2] - 0.01),
            (x + 0.045, deck + 1.05, z + 0.06),
            (x - 0.035, deck + 0.68, z + 0.03),
            (x + 0.040, deck + 0.30, z - 0.02),
            (x - 0.08, deck + 0.012, z - 0.14),
            (x - 0.24, deck + 0.010, z - 0.28),
            (x - 0.18, deck + 0.010, z - 0.44),
        ]
        add_tube(stage, mic_cable, 0.007, "cord", sides=6, smooth=True)

        self.room.hotspot("stage", stage.finish("stage"))

    def fame(self) -> None:
        """The Wall of Fame (`hit_fame`): ornate Victorian showcase board with bevelled frame,
        brass corner studs, stepped green-and-gold header crest, twin brass gallery picture lamps
        (on wall body so hit bounds stay tight), and four richly sculpted 3D comedy portraits:
        the Rolling Stones, the Beetles, Tuna and Pike Turner, and Katty Purry."""
        room, lens, wall = self.room, self.lens, self.wall
        fame = room.body()
        m = lens.metres(wall)

        def wp(px: float, py: float, dz: float) -> Point:
            p = lens.at(px, py, wall + dz)
            return (p.x, p.y, wall + dz)

        # Outer board geometry matching baseline hit_fame bounds (x=496..696, y=146..340)
        bx0, bx1 = self.wx(496), self.wx(696)
        by_bot, by_top = self.y(340), self.y(160)
        hy_top = self.y(146)

        # Solid showcase backing board
        add_box(fame, (bx0, by_bot, wall - 0.005), (bx1, by_top, wall + 0.032), "fame-board")
        # Bevelled dark-mahogany outer showcase moulding frame
        fw = 0.038
        for fx0, fx1, fy0, fy1 in (
            (bx0 - 0.008, bx1 + 0.008, by_top - fw, by_top + 0.006),
            (bx0 - 0.008, bx1 + 0.008, by_bot - 0.006, by_bot + fw),
            (bx0 - 0.008, bx0 + fw, by_bot, by_top),
            (bx1 - fw, bx1 + 0.008, by_bot, by_top),
        ):
            add_bevel_rect_z(fame, fx0, fx1, fy0, fy1, wall - 0.005, wall + 0.056, 0.010, "frame")
        # Four brass corner rosette studs on the outer showcase frame
        for cx in (bx0 + fw * 0.45, bx1 - fw * 0.45):
            for cy in (by_bot + fw * 0.45, by_top - fw * 0.45):
                add_ellipsoid(fame, (cx, cy, wall + 0.058), (0.015, 0.015, 0.010), "brass", u_segs=8, v_segs=4)

        # Stepped Victorian green & gold header plaque crowning the Wall of Fame
        hx0, hx1 = self.wx(500), self.wx(692)
        add_bevel_rect_z(fame, hx0 - 0.016, hx1 + 0.016, by_top - 0.004, hy_top + 0.010, wall - 0.005, wall + 0.054, 0.010, "frame")
        add_bevel_rect_z(fame, hx0, hx1, by_top + 0.002, hy_top, wall + 0.030, wall + 0.062, 0.006, "fascia")
        # Inner gold pinstripe trim on header plaque
        for px0, px1, py0, py1 in (
            (hx0 + 0.012, hx1 - 0.012, hy_top - 0.012, hy_top - 0.004),
            (hx0 + 0.012, hx1 - 0.012, by_top + 0.006, by_top + 0.014),
            (hx0 + 0.012, hx0 + 0.020, by_top + 0.006, hy_top - 0.004),
            (hx1 - 0.020, hx1 - 0.012, by_top + 0.006, hy_top - 0.004),
        ):
            add_box(fame, (px0, py0, wall + 0.060), (px1, py1, wall + 0.066), "sign-gold")

        name = room.sign(
            "fame-name",
            "WALL OF FAME",
            "sign-gold",
            8.2 * m,
            tuple(lens.at(596, 153, wall + 0.067)),
            spacing=1.5,
        )

        # Twin brass gallery picture lamps mounted on the brick wall just above the showcase
        # (added to self.body so hit_fame screen bounds remain unchanged)
        for l_px in (548, 644):
            lx = self.wx(l_px)
            ly = hy_top + 0.018
            # Wall rosette plate
            add_lathe(self.body, lx, wall + 0.006, [(ly - 0.022, 0.024), (ly + 0.022, 0.024)], "brass-warm", sides=10)
            # Gooseneck curved brass arm arching out over the portraits
            arm_pts = [
                (lx, ly + 0.006, wall + 0.012),
                (lx, ly + 0.048, wall + 0.070),
                (lx, ly + 0.056, wall + 0.145),
                (lx, ly + 0.032, wall + 0.195),
            ]
            add_tube(self.body, arm_pts, 0.009, "brass", sides=8, smooth=True)
            # Curved cylindrical brass gallery shade tube
            shade_pts = [
                (lx - 0.145, ly + 0.022, wall + 0.195),
                (lx + 0.145, ly + 0.022, wall + 0.195),
            ]
            add_tube(self.body, shade_pts, 0.020, "brass", sides=10, smooth=True)
            # Warm glowing gallery lamp filament strip underneath the shade
            add_tube(
                self.body,
                [(lx - 0.120, ly + 0.008, wall + 0.190), (lx + 0.120, ly + 0.008, wall + 0.190)],
                0.011,
                "bulbs",
                sides=8,
                smooth=True,
            )

        # Four individually bevelled wooden picture frames with gold slip, cream mat & brass nameplate
        for fx_p, fy_p in ((508, 172), (602, 172), (508, 256), (602, 256)):
            x0, x1 = self.wx(fx_p - 3), self.wx(fx_p + 85)
            y1, y0 = self.y(fy_p - 3), self.y(fy_p + 73)
            # Bevelled dark oak frame bars
            ft = 0.028
            for sx0, sx1, sy0, sy1 in (
                (x0, x1, y1 - ft, y1),
                (x0, x1, y0, y0 + ft),
                (x0, x0 + ft, y0, y1),
                (x1 - ft, x1, y0, y1),
            ):
                add_bevel_rect_z(fame, sx0, sx1, sy0, sy1, wall + 0.028, wall + 0.058, 0.008, "frame")
            # Thin gleaming inner gold slip border
            gt = 0.009
            ix0, ix1, iy0, iy1 = x0 + ft - 0.002, x1 - ft + 0.002, y0 + ft - 0.002, y1 - ft + 0.002
            for sx0, sx1, sy0, sy1 in (
                (ix0, ix1, iy1 - gt, iy1),
                (ix0, ix1, iy0, iy0 + gt),
                (ix0, ix0 + gt, iy0, iy1),
                (ix1 - gt, ix1, iy0, iy1),
            ):
                add_box(fame, (sx0, sy0, wall + 0.036), (sx1, sy1, wall + 0.050), "brass-warm")
            # Warm cream/parchment photo mount background
            add_box(fame, (ix0 + gt - 0.002, iy0 + gt - 0.002, wall + 0.032), (ix1 - gt + 0.002, iy1 - gt + 0.002, wall + 0.044), "photo")
            # Tiny engraved brass nameplate centred on the lower frame bar
            xm = 0.5 * (x0 + x1)
            add_bevel_rect_z(fame, xm - 0.085, xm + 0.085, y0 + 0.004, y0 + ft - 0.004, wall + 0.054, wall + 0.064, 0.003, "sign-gold")

        z_pic = 0.046

        # --- Portrait 1 (top-left): THE ROLLING STONES (a craggy sculpted pile of rocks) ---
        # Ground shadow strip under the rock pile
        add_box(fame, (self.wx(517), self.y(234), wall + z_pic - 0.001), (self.wx(581), self.y(229), wall + z_pic + 0.004), "parchment")
        # Layered faceted boulders of varied shapes, tilts, and stone tones
        rocks = (
            # (cx, cy, rx, ry, rz_mult, rot_z, tone, dz_extra)
            (527, 224, 12.0, 9.0, 1.0, 12, "rock-dark", 0.004),
            (549, 226, 13.0, 8.5, 1.1, -6, "rock", 0.008),
            (570, 224, 11.5, 9.0, 1.0, -16, "rock-dark", 0.004),
            (536, 209, 11.5, 9.0, 1.1, 18, "rock", 0.011),
            (560, 209, 12.0, 9.2, 1.1, -14, "rock-light", 0.012),
            (548, 194, 10.5, 8.4, 1.2, 8, "rock-light", 0.015),
            # Small tumbled pebbles flanking the base
            (518, 229, 4.6, 3.3, 0.8, 10, "rock-light", 0.006),
            (579, 229, 4.3, 3.1, 0.8, -12, "rock", 0.006),
            (548, 230, 5.4, 3.5, 0.9, 4, "rock-dark", 0.013),
        )
        for cx, cy, rx, ry, rzm, rz_deg, tone, dze in rocks:
            add_ellipsoid(
                fame,
                wp(cx, cy, z_pic + dze),
                (rx * m, ry * m, min(rx, ry) * m * 0.65 * rzm),
                tone,
                u_segs=7,
                v_segs=4,
                rot_xyz=(6, 0, rz_deg),
                smooth=False,
            )

        # --- Portrait 2 (top-right): THE BEETLES (two glossy beetles with 60s mop-top haircuts) ---
        for cx in (625, 661):
            # Six curved jointed insect legs fanning naturally from the thorax
            for side in (-1, 1):
                for row_y, dy_knee, dy_foot in ((216, -4, -2), (223, -1, 2), (230, 2, 6)):
                    p0 = wp(cx + side * 5, row_y, z_pic + 0.004)
                    p1 = wp(cx + side * 12, row_y + dy_knee, z_pic + 0.010)
                    p2 = wp(cx + side * 15, row_y + dy_foot, z_pic + 0.003)
                    add_tube(fame, [p0, p1, p2], [0.009, 0.008, 0.006], "beetle", sides=6, smooth=True)
            # Glossy domed beetle abdomen & wing-case carapace
            add_ellipsoid(
                fame,
                wp(cx, 224, z_pic + 0.008),
                (9.2 * m, 11.8 * m, 7.5 * m),
                "beetle",
                u_segs=12,
                v_segs=6,
            )
            # Wing-case sheen shoulder pads & subtle centre elytra seam
            add_ellipsoid(
                fame,
                wp(cx - 2.5, 222, z_pic + 0.013),
                (3.6 * m, 6.8 * m, 3.8 * m),
                "beetle-sheen",
                u_segs=8,
                v_segs=5,
                rot_xyz=(0, 0, 8),
            )
            add_tube(
                fame,
                [wp(cx, 214, z_pic + 0.056), wp(cx, 234, z_pic + 0.044)],
                0.004,
                "cord",
                sides=5,
            )
            # Beetle head & two bright little googly eyes
            add_ellipsoid(fame, wp(cx, 210, z_pic + 0.012), (6.5 * m, 5.5 * m, 5.5 * m), "beetle", u_segs=10, v_segs=5)
            for ex in (-2.6, 2.6):
                add_ellipsoid(fame, wp(cx + ex, 210.5, z_pic + 0.052), (1.7 * m, 1.9 * m, 1.2 * m), "cream", u_segs=6, v_segs=4)
                add_ellipsoid(fame, wp(cx + ex, 210.7, z_pic + 0.060), (0.9 * m, 1.0 * m, 0.7 * m), "cord", u_segs=6, v_segs=3)
            # Iconic thick sculpted 1960s Beatles bowl-cut mop-top wig with curved bangs!
            add_ellipsoid(
                fame,
                wp(cx, 203.5, z_pic + 0.018),
                (11.2 * m, 7.4 * m, 7.5 * m),
                "mop-top",
                u_segs=12,
                v_segs=6,
            )
            # Rounded side mop locks & thick straight 60s fringe across the brow
            for side in (-1, 1):
                add_ellipsoid(
                    fame,
                    wp(cx + side * 8.2, 207.5, z_pic + 0.017),
                    (3.6 * m, 5.2 * m, 5.2 * m),
                    "mop-top",
                    u_segs=8,
                    v_segs=5,
                    rot_xyz=(0, 0, side * 14),
                )
            add_box(
                fame,
                (self.wx(cx - 8.5), self.y(208.5), wall + z_pic + 0.022),
                (self.wx(cx + 8.5), self.y(204.0), wall + z_pic + 0.066),
                "mop-top",
                bevel=0.008,
            )

        # --- Portrait 3 (bottom-left): TUNA AND PIKE TURNER (stout teal tuna over sleek green pike) ---
        # Top fish: Stout heroic Tuna facing left
        tuna_spine = [
            (515, 286, 1.8, 1.6),
            (524, 285, 5.8, 8.6),
            (536, 285, 7.8, 11.4),
            (549, 286, 6.2, 8.6),
            (561, 286, 2.6, 3.2),
        ]
        tuna_rings = []
        for fx_p, fy_p, rz_p, ry_p in tuna_spine:
            c = lens.at(fx_p, fy_p, wall + z_pic + 0.012)
            tuna_rings.append([
                (c.x, c.y + ry_p * m * math.sin(t), wall + z_pic + 0.012 + rz_p * m * math.cos(t))
                for t in (2 * math.pi * k / 12 for k in range(12))
            ])
        add_loft(fame, tuna_rings, "tuna", smooth=True)
        # Pale tuna underbelly highlight (forward of curved belly surface)
        add_ellipsoid(fame, wp(536, 290.5, z_pic + 0.056), (12.5 * m, 4.0 * m, 3.6 * m), "tuna-belly", u_segs=10, v_segs=5)
        # Sculpted dorsal fin, pectoral fin & crescent-forked tuna tail
        add_extrude_z(
            fame,
            wall + z_pic + 0.008,
            wall + z_pic + 0.026,
            [(self.wx(530), self.y(276)), (self.wx(541), self.y(266)), (self.wx(548), self.y(277))],
            "tuna",
        )
        add_extrude_z(
            fame,
            wall + z_pic + 0.068,
            wall + z_pic + 0.082,
            [(self.wx(533), self.y(288)), (self.wx(545), self.y(286)), (self.wx(542), self.y(296))],
            "lamp-shade",
        )
        # Forked crescent tuna tail (upper & lower lobes)
        for dy_t in (-11, 11):
            add_extrude_z(
                fame,
                wall + z_pic + 0.008,
                wall + z_pic + 0.024,
                [(self.wx(559), self.y(286)), (self.wx(576), self.y(286 + dy_t)), (self.wx(570), self.y(286))],
                "tuna",
            )
        # Tuna expressive eye & proud gill curve
        add_ellipsoid(fame, wp(524, 283, z_pic + 0.066), (2.5 * m, 2.5 * m, 1.4 * m), "cream", u_segs=8, v_segs=4)
        add_ellipsoid(fame, wp(523.5, 283, z_pic + 0.075), (1.25 * m, 1.25 * m, 0.8 * m), "cord", u_segs=6, v_segs=3)
        add_tube(fame, [wp(529.5, 279.5, z_pic + 0.070), wp(531.5, 285.5, z_pic + 0.076), wp(529.5, 291.5, z_pic + 0.070)], 0.005, "glazing", sides=5)

        # Bottom fish: Long streamlined Pike facing left
        pike_spine = [
            (514, 313, 1.4, 1.4),
            (523, 313, 3.2, 4.2),
            (538, 313, 4.5, 5.4),
            (554, 313, 4.2, 4.8),
            (566, 313, 2.0, 2.4),
        ]
        pike_rings = []
        for fx_p, fy_p, rz_p, ry_p in pike_spine:
            c = lens.at(fx_p, fy_p, wall + z_pic + 0.010)
            pike_rings.append([
                (c.x, c.y + ry_p * m * math.sin(t), wall + z_pic + 0.010 + rz_p * m * math.cos(t))
                for t in (2 * math.pi * k / 10 for k in range(10))
            ])
        add_loft(fame, pike_rings, "pike", smooth=True)
        # Back-set pike dorsal fin & forked tail
        add_extrude_z(
            fame,
            wall + z_pic + 0.005,
            wall + z_pic + 0.018,
            [(self.wx(550), self.y(309)), (self.wx(560), self.y(303)), (self.wx(562), self.y(310))],
            "pike",
        )
        for dy_t in (-7.5, 7.5):
            add_extrude_z(
                fame,
                wall + z_pic + 0.006,
                wall + z_pic + 0.018,
                [(self.wx(564), self.y(313)), (self.wx(578), self.y(313 + dy_t)), (self.wx(572), self.y(313))],
                "pike",
            )
        add_ellipsoid(fame, wp(523, 311.5, z_pic + 0.036), (1.9 * m, 1.9 * m, 1.2 * m), "cream", u_segs=6, v_segs=4)
        add_ellipsoid(fame, wp(522.5, 311.5, z_pic + 0.043), (1.0 * m, 1.0 * m, 0.7 * m), "cord", u_segs=6, v_segs=3)

        # --- Portrait 4 (bottom-right): KATTY PURRY (glamorous pop-star ginger cat portrait!) ---
        kcx, kcy = 643, 294
        # Stylish shoulders & neck at bottom of portrait + gold pop-star collar
        add_ellipsoid(fame, wp(kcx, 318, z_pic + 0.008), (18.5 * m, 8.5 * m, 6.0 * m), "poster-violet", u_segs=10, v_segs=5)
        add_ellipsoid(fame, wp(kcx, 310, z_pic + 0.010), (5.5 * m, 6.0 * m, 5.0 * m), "katty", u_segs=8, v_segs=4)
        # Gold necklace beads
        for dx_n in (-6.0, -3.0, 0.0, 3.0, 6.0):
            add_ellipsoid(fame, wp(kcx + dx_n, 313.5 + abs(dx_n) * -0.15, z_pic + 0.046), (1.5 * m, 1.5 * m, 1.2 * m), "sign-gold", u_segs=6, v_segs=4)
        # Sculpted dark pop-star bob hair behind & framing the cat's cheeks
        add_ellipsoid(fame, wp(kcx, 292, z_pic + 0.006), (20.5 * m, 17.5 * m, 7.0 * m), "katty-hair", u_segs=14, v_segs=6)
        for side in (-1, 1):
            add_ellipsoid(
                fame,
                wp(kcx + side * 15.0, 300, z_pic + 0.010),
                (5.6 * m, 11.5 * m, 6.0 * m),
                "katty-hair",
                u_segs=8,
                v_segs=5,
                rot_xyz=(0, 0, side * 10),
            )
        # Sculpted rounded ginger cat head with cheek tufts
        add_ellipsoid(fame, wp(kcx, 294, z_pic + 0.014), (15.5 * m, 14.0 * m, 10.0 * m), "katty", u_segs=14, v_segs=7)
        for side in (-1, 1):
            add_ellipsoid(
                fame,
                wp(kcx + side * 12.2, 298, z_pic + 0.016),
                (5.2 * m, 4.4 * m, 5.5 * m),
                "katty",
                u_segs=8,
                v_segs=5,
                rot_xyz=(0, 0, side * -15),
            )
        # Pointed triangular ginger cat ears poking proudly above her bob + pink inner ears
        for side in (-1, 1):
            ear_outer = [
                (self.wx(kcx + side * 3.5), self.y(282)),
                (self.wx(kcx + side * 15.0), self.y(284)),
                (self.wx(kcx + side * 12.2), self.y(265)),
            ]
            add_extrude_z(fame, wall + z_pic + 0.008, wall + z_pic + 0.042, ear_outer, "katty")
            ear_inner = [
                (self.wx(kcx + side * 5.8), self.y(281)),
                (self.wx(kcx + side * 13.0), self.y(282.5)),
                (self.wx(kcx + side * 11.4), self.y(270)),
            ]
            add_extrude_z(fame, wall + z_pic + 0.038, wall + z_pic + 0.050, ear_inner, "katty-ear")
        # Sleek pop-star bangs curved across forehead + cute crimson hair bow
        add_ellipsoid(fame, wp(kcx, 281.5, z_pic + 0.044), (14.5 * m, 4.6 * m, 4.8 * m), "katty-hair", u_segs=10, v_segs=5)
        for side in (-1, 1):
            add_ellipsoid(fame, wp(kcx + 9.0 + side * 3.2, 276.5, z_pic + 0.060), (3.4 * m, 2.2 * m, 2.2 * m), "lips", u_segs=8, v_segs=4, rot_xyz=(0, 0, side * -18))
        add_ellipsoid(fame, wp(kcx + 9.0, 276.5, z_pic + 0.068), (1.7 * m, 1.7 * m, 1.6 * m), "sign-gold", u_segs=6, v_segs=4)
        # Prominent cream cat muzzle & cute pink triangle cat nose (clear of ginger face dome!)
        add_ellipsoid(fame, wp(kcx, 299.5, z_pic + 0.070), (9.2 * m, 5.8 * m, 4.2 * m), "katty-muzzle", u_segs=10, v_segs=5)
        add_extrude_z(
            fame,
            wall + z_pic + 0.092,
            wall + z_pic + 0.108,
            [(self.wx(kcx - 3.0), self.y(296.0)), (self.wx(kcx + 3.0), self.y(296.0)), (self.wx(kcx), self.y(299.5))],
            "katty-ear",
        )
        # Glamorous expressive cat eyes with lashes
        for side in (-1, 1):
            ex = kcx + side * 6.0
            add_ellipsoid(fame, wp(ex, 291.0, z_pic + 0.076), (3.6 * m, 3.9 * m, 2.2 * m), "cream", u_segs=10, v_segs=5)
            add_ellipsoid(fame, wp(ex + side * 0.4, 291.2, z_pic + 0.090), (2.0 * m, 2.4 * m, 1.3 * m), "cord", u_segs=8, v_segs=4)
            add_ellipsoid(fame, wp(ex - 0.8, 289.8, z_pic + 0.098), (0.8 * m, 0.8 * m, 0.6 * m), "bulbs", u_segs=6, v_segs=3)
            # Winged eyeliner lash flick
            add_tube(
                fame,
                [wp(ex - side * 3.0, 288.2, z_pic + 0.086), wp(ex + side * 2.5, 287.8, z_pic + 0.088), wp(ex + side * 5.2, 286.6, z_pic + 0.082)],
                0.006,
                "cord",
                sides=5,
            )
            # Delicate cat whiskers proud of cheek fur
            for wy, wdy in ((298.5, -1.6), (301.2, 1.4)):
                add_tube(
                    fame,
                    [wp(kcx + side * 6.5, wy, z_pic + 0.088), wp(kcx + side * 17.5, wy + wdy, z_pic + 0.068)],
                    0.004,
                    "cord",
                    sides=4,
                )
        # Iconic bright crimson pop-star bow lips!
        for side in (-1, 1):
            add_ellipsoid(fame, wp(kcx + side * 2.0, 302.6, z_pic + 0.096), (2.8 * m, 1.7 * m, 1.6 * m), "lips", u_segs=8, v_segs=4, rot_xyz=(0, 0, side * -12))
        add_ellipsoid(fame, wp(kcx, 304.2, z_pic + 0.096), (4.0 * m, 1.8 * m, 1.6 * m), "lips", u_segs=8, v_segs=4)

        room.hotspot("fame", fame.finish("fame"), name)

    # --- The bar. ------------------------------------------------------------------------------

    def _crow_emblem(self, body: Body, cx: float, cy: float, z: float, scale: float, facing: int = 1) -> None:
        """A crisp sculpted miniature golden crow silhouette perched on the pub sign."""
        s = scale
        d = facing
        # Body oval tilted slightly up
        add_ellipsoid(body, (cx, cy + 0.0 * s, z), (0.58 * s, 0.36 * s, 0.16 * s), "sign-gold", u_segs=8, v_segs=4, rot_xyz=(0, 0, d * 18))
        # Swept tail feathers
        add_extrude_z(
            body,
            z - 0.08 * s,
            z + 0.08 * s,
            [(cx - d * 0.35 * s, cy - 0.12 * s), (cx - d * 1.15 * s, cy - 0.36 * s), (cx - d * 1.05 * s, cy - 0.08 * s), (cx - d * 0.30 * s, cy + 0.10 * s)],
            "sign-gold",
        )
        # Head & sharp crow beak
        add_ellipsoid(body, (cx + d * 0.45 * s, cy + 0.42 * s, z), (0.28 * s, 0.28 * s, 0.16 * s), "sign-gold", u_segs=8, v_segs=4)
        add_extrude_z(
            body,
            z - 0.07 * s,
            z + 0.07 * s,
            [(cx + d * 0.62 * s, cy + 0.50 * s), (cx + d * 1.12 * s, cy + 0.38 * s), (cx + d * 0.60 * s, cy + 0.30 * s)],
            "sign-gold",
        )
        # Tiny crest tuft & legs
        add_extrude_z(
            body,
            z - 0.05 * s,
            z + 0.05 * s,
            [(cx + d * 0.34 * s, cy + 0.62 * s), (cx + d * 0.22 * s, cy + 0.88 * s), (cx + d * 0.50 * s, cy + 0.66 * s)],
            "sign-gold",
        )
        for lx in (-0.12 * s, 0.14 * s):
            add_box(body, (cx + lx - 0.04 * s, cy - 0.58 * s, z - 0.05 * s), (cx + lx + 0.04 * s, cy - 0.22 * s, z + 0.05 * s), "sign-gold")

    def back_bar(self) -> None:
        """The Victorian pub back-bar gantry: ornate framed 'THE THREE CROWS' sign with sculpted
        golden crow emblems, fluted mahogany pilasters framing a central arched dusk mirror behind
        the bartender, moulded shelves on scrolled wooden corbels with brass guard rails, varied
        smoothly lathed liquor bottles with labels and corks, stacked glasses, and an oak cask."""
        room, lens, wall, body = self.room, self.lens, self.wall, self.body
        m = lens.metres(wall)

        # --- Ornate 'THE THREE CROWS' Victorian fascia sign (x=860..1190, y=62..124) ---
        sx0, sx1 = self.wx(860), self.wx(1190)
        sy_top, sy_bot = self.y(62), self.y(124)
        # Stepped dark-oak outer surround & cornice crown
        add_bevel_rect_z(body, sx0 - 0.04, sx1 + 0.04, sy_bot - 0.035, sy_top + 0.035, wall - 0.005, wall + 0.058, 0.014, "wood-dark")
        crown_prof = [
            (sy_top + 0.015, wall),
            (sy_top + 0.015, wall + 0.068),
            (sy_top + 0.048, wall + 0.105),
            (sy_top + 0.072, wall + 0.108),
            (sy_top + 0.076, wall),
        ]
        add_extrude_x(body, sx0 - 0.07, sx1 + 0.07, crown_prof, "wood-dark", smooth=False)
        # Bottle-green sign ground panel
        add_bevel_rect_z(body, sx0, sx1, sy_bot, sy_top, wall + 0.040, wall + 0.066, 0.006, "fascia")
        # Double crisp sign-gold pinstripe border with corner medallions
        g_in = 0.044
        gt = 0.012
        for px0, px1, py0, py1 in (
            (sx0 + g_in, sx1 - g_in, sy_top - g_in - gt, sy_top - g_in),
            (sx0 + g_in, sx1 - g_in, sy_bot + g_in, sy_bot + g_in + gt),
            (sx0 + g_in, sx0 + g_in + gt, sy_bot + g_in, sy_top - g_in),
            (sx1 - g_in - gt, sx1 - g_in, sy_bot + g_in, sy_top - g_in),
        ):
            add_box(body, (px0, py0, wall + 0.064), (px1, py1, wall + 0.072), "sign-gold")
        for cx in (sx0 + g_in + 0.006, sx1 - g_in - 0.006):
            for cy in (sy_bot + g_in + 0.006, sy_top - g_in - 0.006):
                add_ellipsoid(body, (cx, cy, wall + 0.074), (0.022, 0.022, 0.010), "sign-gold", u_segs=8, v_segs=4)

        room.sign(
            "pub-name",
            "THE THREE CROWS",
            "sign-gold",
            20.5 * m,
            tuple(lens.at(1025, 95, wall + 0.074)),
            spacing=1.35,
        )

        # --- Back-bar Victorian timber gantry, fluted pilasters & central dusk mirror ---
        g_left, g_right = self.wx(796), self.wx(1260)
        m_left, m_right = self.wx(904), self.wx(1098)
        g_top = sy_bot - 0.032
        credenza_top = self.y(352)

        # Central recessed Victorian dusk-tinted mirror bay behind the bartender (x=904..1098)
        add_box(body, (m_left, credenza_top, wall - 0.005), (m_right, g_top, wall + 0.020), "mirror")
        # Subtle diagonal light-sheen bands across the mirror glass (matching STYLE.md flat planes)
        for s_off, sw_m in ((-0.42, 0.16), (0.12, 0.09)):
            mcx = 0.5 * (m_left + m_right) + s_off
            sheen_pts = [
                (max(m_left + 0.02, mcx - 0.24), credenza_top + 0.04),
                (min(m_right - 0.02, mcx - 0.24 + sw_m), credenza_top + 0.04),
                (min(m_right - 0.02, mcx + 0.42 + sw_m), g_top - 0.06),
                (max(m_left + 0.02, mcx + 0.42), g_top - 0.06),
            ]
            add_extrude_z(body, wall + 0.018, wall + 0.024, sheen_pts, "mirror-sheen")
        # Carved dark wood mirror header & sculpted Three-Crows golden crest frieze over the mirror
        add_bevel_rect_z(body, m_left, m_right, g_top - 0.055, g_top, wall + 0.01, wall + 0.055, 0.008, "wood-dark")
        # Slender golden perch bar & three miniature golden crows silhouetted on the upper dusk mirror!
        mid_m = 0.5 * (m_left + m_right)
        perch_y = self.y(158)
        add_tube(body, [(mid_m - 0.36, perch_y, wall + 0.032), (mid_m + 0.36, perch_y, wall + 0.032)], 0.009, "brass-warm", sides=8)
        for dx_e in (-0.37, 0.37):
            add_ellipsoid(body, (mid_m + dx_e, perch_y, wall + 0.032), (0.018, 0.018, 0.018), "sign-gold", u_segs=8, v_segs=4)
        self._crow_emblem(body, mid_m - 0.22, perch_y + 0.052, wall + 0.038, 0.072, facing=1)
        self._crow_emblem(body, mid_m, perch_y + 0.060, wall + 0.038, 0.084, facing=1)
        self._crow_emblem(body, mid_m + 0.22, perch_y + 0.052, wall + 0.038, 0.072, facing=-1)
        # Bevelled inner gold mirror slip moulding
        for px0, px1, py0, py1 in (
            (m_left + 0.045, m_right - 0.045, g_top - 0.066, g_top - 0.052),
            (m_left + 0.045, m_left + 0.058, credenza_top, g_top - 0.052),
            (m_right - 0.058, m_right - 0.045, credenza_top, g_top - 0.052),
        ):
            add_box(body, (px0, py0, wall + 0.022), (px1, py1, wall + 0.036), "brass-warm")

        # Four fluted mahogany gantry pilasters anchoring the back bar (framing mirror & shelf ends)
        for px in (g_left + 0.04, m_left, m_right, g_right - 0.04):
            pw = 0.052
            add_bevel_rect_z(body, px - pw, px + pw, credenza_top, g_top, wall - 0.005, wall + 0.068, 0.010, "wood-dark")
            # Warm inlaid wood vertical flute strip
            add_box(body, (px - 0.016, credenza_top + 0.08, wall + 0.064), (px + 0.016, g_top - 0.12, wall + 0.075), "wood-mid")
            # Brass collar rings at capital & base
            add_box(body, (px - pw * 1.15, g_top - 0.10, wall + 0.01), (px + pw * 1.15, g_top - 0.05, wall + 0.084), "brass-warm", bevel=0.006)
            add_box(body, (px - pw * 1.15, credenza_top, wall + 0.01), (px + pw * 1.15, credenza_top + 0.06, wall + 0.084), "wood-dark", bevel=0.006)

        # Lower back-bar credenza / bottle cabinet tucked against the back wall under the shelves
        cred_d = 0.34
        add_box(body, (g_left, 0.0, wall - 0.01), (g_right, credenza_top - 0.04, wall + cred_d - 0.02), "wood-dark")
        # Bullnose warm oak credenza top
        cred_prof = [
            (credenza_top - 0.045, wall),
            (credenza_top, wall),
            (credenza_top, wall + cred_d),
            (credenza_top - 0.012, wall + cred_d + 0.018),
            (credenza_top - 0.034, wall + cred_d + 0.018),
            (credenza_top - 0.045, wall + cred_d),
        ]
        add_extrude_x(body, g_left - 0.02, g_right + 0.02, cred_prof, "wood-warm", smooth=True)

        # --- Two moulded oak bottle shelves with carved corbels, brass rails & sculpted bottles ---
        # Bottle style shapes: (shoulder_frac, belly_r_mult, neck_r_mult, neck_h_mult, style)
        bottle_styles = (
            ("bordeaux", 0.68, 1.00, 0.34, 0.32),
            ("whiskey", 0.58, 1.08, 0.36, 0.30),
            ("flagon", 0.52, 1.12, 0.32, 0.34),
            ("ale", 0.56, 0.96, 0.35, 0.36),
            ("decanter", 0.62, 1.05, 0.34, 0.28),
        )

        shelf_d = 0.27
        for shelf_i, (row, bottles) in enumerate(BOTTLES.items()):
            sy_top_s = self.y(row)
            sy_bot_s = self.y(row + 12)
            # Moulded bullnose oak shelf plank
            sh_prof = [
                (sy_top_s, wall),
                (sy_bot_s, wall),
                (sy_bot_s, wall + shelf_d - 0.018),
                (sy_bot_s + 0.014, wall + shelf_d + 0.008),
                (sy_top_s - 0.018, wall + shelf_d + 0.016),
                (sy_top_s - 0.005, wall + shelf_d + 0.012),
                (sy_top_s, wall + shelf_d - 0.008),
            ]
            add_extrude_x(body, g_left - 0.02, g_right + 0.02, sh_prof, "shelf", smooth=True)
            # Stepped dark wooden under-apron strip
            add_bevel_rect_z(body, g_left, g_right, sy_bot_s - 0.036, sy_bot_s + 0.004, wall + shelf_d - 0.06, wall + shelf_d - 0.012, 0.006, "shelf-edge")

            # Four scrolled wooden corbel brackets supporting the shelf under the gantry pilasters
            for cx in (g_left + 0.06, m_left, m_right, g_right - 0.06):
                corb = [
                    (sy_bot_s + 0.004, wall + 0.04),
                    (sy_bot_s - 0.165, wall + 0.04),
                    (sy_bot_s - 0.155, wall + 0.095),
                    (sy_bot_s - 0.090, wall + 0.130),
                    (sy_bot_s - 0.035, wall + 0.195),
                    (sy_bot_s + 0.004, wall + 0.235),
                ]
                add_extrude_x(body, cx - 0.034, cx + 0.034, corb, "wood-dark")

            # Gleaming brass gallery guard rail + turned brass stanchions along shelf front
            rail_y = sy_top_s + 0.052
            rail_z = wall + shelf_d - 0.016
            add_tube(body, [(g_left + 0.04, rail_y, rail_z), (g_right - 0.04, rail_y, rail_z)], 0.0075, "brass", sides=8, smooth=True)
            for st_x in (g_left + 0.05, m_left, m_right, g_right - 0.05):
                add_lathe(
                    body,
                    st_x,
                    rail_z,
                    [
                        (sy_top_s, 0.015),
                        (sy_top_s + 0.014, 0.011),
                        (rail_y - 0.012, 0.008),
                        (rail_y, 0.014),
                        (rail_y + 0.014, 0.011),
                        (rail_y + 0.022, 0.005),
                    ],
                    "brass-warm",
                    sides=8,
                )

            # Smoothly lathed, varied liquor bottles with wrapped paper labels & cork/foil tops!
            bz = wall + 0.145
            bm = lens.metres(bz)
            for bi, (x_px, top_px, w_px, colour) in enumerate(bottles):
                style_name, sh_f, r_mult, nr_mult, nh_mult = bottle_styles[(bi + shelf_i * 2) % len(bottle_styles)]
                cx = lens.at(x_px + w_px * 0.5, row, bz).x
                body_h = (row - top_px) * bm * (0.90 if (row == 180 and top_px <= 134) else 1.0)
                r = (w_px * 0.5) * bm * r_mult
                nr = max(0.012, r * nr_mult)
                neck_h = max(0.075, body_h * nh_mult)
                y0 = sy_top_s
                y_sh = y0 + body_h * sh_f
                y_neck0 = y0 + body_h
                y_lip = y_neck0 + neck_h

                if style_name == "flagon":
                    prof = [
                        (y0, r * 0.80),
                        (y0 + body_h * 0.14, r * 1.02),
                        (y0 + body_h * 0.48, r * 1.08),
                        (y0 + body_h * 0.78, r * 0.92),
                        (y_neck0, nr * 1.15),
                        (y_lip - 0.016, nr * 0.96),
                        (y_lip - 0.010, nr * 1.24),
                        (y_lip, nr * 1.18),
                    ]
                elif style_name == "whiskey":
                    prof = [
                        (y0, r * 0.95),
                        (y0 + 0.015, r * 1.02),
                        (y_sh, r * 1.04),
                        (y_sh + (y_neck0 - y_sh) * 0.55, r * 0.88),
                        (y_neck0, nr * 1.18),
                        (y_lip - 0.014, nr),
                        (y_lip - 0.008, nr * 1.26),
                        (y_lip, nr * 1.18),
                    ]
                elif style_name == "decanter":
                    prof = [
                        (y0, r * 1.04),
                        (y0 + 0.020, r * 0.94),
                        (y_sh, r * 1.04),
                        (y_sh + 0.032, r * 0.92),
                        (y_neck0, nr * 1.15),
                        (y_lip - 0.012, nr),
                        (y_lip, nr * 1.30),
                    ]
                else:
                    # Classic Bordeaux / ale smooth curved shoulder
                    prof = [
                        (y0, r * 0.92),
                        (y0 + 0.012, r),
                        (y_sh, r),
                        (y_sh + (y_neck0 - y_sh) * 0.5, r * 0.84),
                        (y_neck0, nr * 1.12),
                        (y_lip - 0.014, nr * 0.96),
                        (y_lip - 0.008, nr * 1.24),
                        (y_lip, nr * 1.16),
                    ]

                add_lathe(body, cx, bz, prof, f"bottle-{colour}", sides=12, smooth=True)

                # Wrapped vintage cream/parchment paper bottle label on the bottle belly
                lbl_y0 = y0 + body_h * 0.22
                lbl_y1 = y0 + body_h * (0.60 if style_name != "flagon" else 0.56)
                lbl_r = r * (1.08 if style_name == "flagon" else 1.04) + 0.0025
                lbl_tone = "photo" if (bi + shelf_i) % 2 == 0 else "cream"
                add_lathe(
                    body,
                    cx,
                    bz,
                    [(lbl_y0, lbl_r), (lbl_y1, lbl_r)],
                    lbl_tone,
                    sides=12,
                    smooth=True,
                    cap_bottom=False,
                    cap_top=False,
                )
                # Subtle gold or crimson label trim band
                band_y = lbl_y0 + (lbl_y1 - lbl_y0) * 0.72
                add_lathe(
                    body,
                    cx,
                    bz,
                    [(band_y, lbl_r + 0.0012), (band_y + 0.016, lbl_r + 0.0012)],
                    "sign-gold" if colour != "amber" else "poster-red",
                    sides=12,
                    smooth=True,
                    cap_bottom=False,
                    cap_top=False,
                )

                # Cork stopper, gold foil capsule, or decanter ball stopper
                if style_name == "decanter":
                    add_ellipsoid(body, (cx, y_lip + nr * 1.25, bz), (nr * 1.35, nr * 1.35, nr * 1.35), "brass", u_segs=8, v_segs=5)
                elif bi % 2 == 0:
                    add_lathe(
                        body,
                        cx,
                        bz,
                        [(y_lip - 0.004, nr * 0.88), (y_lip + 0.024, nr * 0.94)],
                        "cork",
                        sides=8,
                        smooth=True,
                    )
                else:
                    add_lathe(
                        body,
                        cx,
                        bz,
                        [(y_lip - 0.036, nr * 1.26), (y_lip + 0.006, nr * 1.24)],
                        "sign-gold" if colour in ("green", "red", "purple") else "wood-dark",
                        sides=10,
                        smooth=True,
                    )

        # --- Central bay shelf props (keeps space calm around bartender while adding pub richness) ---
        # Lower shelf (row 270) centre-left: miniature oak whiskey cask resting on a wooden cradle!
        low_y = self.y(270)
        cask_x = self.wx(958)
        cask_z = wall + 0.14
        # Wooden cradle chocks
        for dx_c in (-0.11, 0.11):
            add_box(body, (cask_x + dx_c - 0.022, low_y, cask_z - 0.09), (cask_x + dx_c + 0.022, low_y + 0.065, cask_z + 0.09), "wood-dark", bevel=0.005)
        # Horizontal barrel lofted along X
        cask_r_prof = [(-0.165, 0.095), (-0.11, 0.118), (0.0, 0.128), (0.11, 0.118), (0.165, 0.095)]
        cask_cy = low_y + 0.145
        cask_rings = [
            [(cask_x + dx, cask_cy + r * math.sin(t), cask_z + r * math.cos(t)) for t in (2 * math.pi * k / 12 for k in range(12))]
            for dx, r in cask_r_prof
        ]
        add_loft(body, cask_rings, "wood-mid", smooth=True)
        # Iron/brass barrel hoops
        for hx, hr in ((-0.13, 0.112), (-0.06, 0.126), (0.06, 0.126), (0.13, 0.112)):
            hoop_r = [
                [(cask_x + hx - 0.010, cask_cy + (hr + 0.005) * math.sin(t), cask_z + (hr + 0.005) * math.cos(t)) for t in (2 * math.pi * k / 12 for k in range(12))],
                [(cask_x + hx + 0.010, cask_cy + (hr + 0.005) * math.sin(t), cask_z + (hr + 0.005) * math.cos(t)) for t in (2 * math.pi * k / 12 for k in range(12))],
            ]
            add_loft(body, hoop_r, "brass-warm", cap_start=False, cap_end=False, smooth=True)
        # Little brass bung tap on front of cask
        add_tube(
            body,
            [(cask_x, cask_cy - 0.03, cask_z + 0.115), (cask_x, cask_cy - 0.03, cask_z + 0.175), (cask_x, cask_cy - 0.065, cask_z + 0.180)],
            0.012,
            "brass",
            sides=8,
        )

        # Lower shelf centre-right: neat row of gleaming inverted pint & stemmed pub glasses
        for gx_p in (1030, 1054, 1078):
            gx = self.wx(gx_p)
            gz = wall + 0.145
            g_prof = [
                (low_y, 0.040),
                (low_y + 0.085, 0.036),
                (low_y + 0.135, 0.028),
                (low_y + 0.145, 0.030),
            ]
            add_lathe(body, gx, gz, g_prof, "parchment", sides=10, smooth=True)
        # Small vintage oak pub trophy/mug on upper shelf centre-left (x=942)
        up_y = self.y(180)
        for mx_p in (932, 1068):
            mx = self.wx(mx_p)
            mz = wall + 0.145
            mug_prof = [
                (up_y, 0.044),
                (up_y + 0.016, 0.048),
                (up_y + 0.135, 0.042),
                (up_y + 0.150, 0.046),
            ]
            add_lathe(body, mx, mz, mug_prof, "brass-warm" if mx_p == 932 else "chrome", sides=12, smooth=True)
            # Tankard handle loop
            side_d = 1 if mx_p == 932 else -1
            add_tube(
                body,
                [
                    (mx + side_d * 0.042, up_y + 0.125, mz),
                    (mx + side_d * 0.078, up_y + 0.115, mz),
                    (mx + side_d * 0.082, up_y + 0.068, mz),
                    (mx + side_d * 0.042, up_y + 0.042, mz),
                ],
                0.009,
                "brass" if mx_p == 932 else "chrome",
                sides=6,
            )

    def bar(self) -> None:
        """The long Victorian pub bar counter (from x 748 off to the right, front at row 512):
        thick bullnose oak counter top with stepped apron & carved brackets, deeply fielded front
        panels separated by fluted pilasters, recessed plinth base, smooth round brass foot rail
        on curved stanchions, Victorian brass beer-tap font with slotted drip tray and turned
        pump handles with medallions, plus a sculpted tulip pint on a coaster and brass bar bell."""
        lens, body = self.lens, self.body
        front = lens.depth_at(512)
        under = lens.at(748, 382, front).y
        top = lens.at(748, 356, front + 0.06).y
        bar_x0 = lens.at(748, 382, front).x
        top_x0 = lens.at(732, 356, front + 0.06).x
        right = lens.at(RIGHT, 356, front).x
        z_back = front - BAR_DEPTH

        # Recessed dark plinth kick-board along bottom of bar (0..0.095m)
        add_box(body, (bar_x0 + 0.03, 0.0, z_back + 0.02), (right, 0.095, front - 0.022), "wood-dark")
        # Main oak bar carcass
        add_box(body, (bar_x0, 0.09, z_back), (right, under, front), "bar")

        # Thick bullnose-moulded overhanging oak bar counter top
        bar_top_prof = [
            (under, z_back - 0.04),
            (top, z_back - 0.04),
            (top, front + 0.046),
            (top - 0.012, front + 0.066),
            (top - 0.034, front + 0.072),
            (top - 0.056, front + 0.066),
            (under + 0.022, front + 0.048),
            (under, front + 0.024),
        ]
        add_extrude_x(body, top_x0, right, bar_top_prof, "bar-top", smooth=True)
        # Bevelled left end-cap of bar top overhang
        add_box(body, (top_x0 - 0.004, under + 0.006, z_back - 0.04), (bar_x0 + 0.04, top, front + 0.058), "bar-top", bevel=0.016)
        # Stepped dark under-counter moulding apron running right beneath the bar lip
        apron_prof = [
            (under, front - 0.02),
            (under, front + 0.036),
            (under - 0.028, front + 0.036),
            (under - 0.048, front + 0.018),
            (under - 0.062, front + 0.004),
            (under - 0.062, front - 0.02),
        ]
        add_extrude_x(body, bar_x0 - 0.015, right, apron_prof, "wood-dark", smooth=False)

        # Fielded Victorian bar-front panels, fluted bay pilasters & carved under-bar corbels
        panel_y0 = 0.145
        panel_y1 = under - 0.095
        bay_xs = list(range(772, RIGHT - 80, 160))
        for i, bx_px in enumerate(bay_xs):
            px_pil = lens.at(bx_px, 382, front).x
            # Fluted bar-front pilaster
            pw = 0.048
            add_bevel_rect_z(body, px_pil - pw, px_pil + pw, 0.09, under - 0.055, front - 0.005, front + 0.028, 0.008, "wood-dark")
            add_box(body, (px_pil - 0.015, panel_y0 + 0.04, front + 0.024), (px_pil + 0.015, panel_y1 - 0.04, front + 0.034), "bar")
            # Carved wooden support corbel tucked under the bar top overhang above each pilaster
            corb = [
                (under - 0.01, front - 0.01),
                (under - 0.18, front - 0.01),
                (under - 0.17, front + 0.032),
                (under - 0.09, front + 0.046),
                (under - 0.02, front + 0.060),
                (under - 0.01, front + 0.062),
            ]
            add_extrude_x(body, px_pil - 0.032, px_pil + 0.032, corb, "wood-dark")

            # Deeply fielded Victorian wood panel in the bay to the right of this pilaster
            if i + 1 < len(bay_xs):
                px_next = lens.at(bay_xs[i + 1], 382, front).x
                add_fielded_panel(
                    body,
                    px_pil + pw + 0.045,
                    px_next - pw - 0.045,
                    panel_y0,
                    panel_y1,
                    front,
                    frame_w=0.032,
                    recess_d=0.018,
                    field_out=0.018,
                    field_bevel=0.016,
                    part_recess="bar-panel",
                    part_field="bar-field",
                )

        # Left side panel on the exposed end of the bar (visible from overview & left edge)
        add_box(body, (bar_x0 - 0.018, panel_y0, z_back + 0.06), (bar_x0 + 0.002, panel_y1, front - 0.06), "bar-panel", bevel=0.010)

        # Smooth round brass foot rail (12-sided tube) + ball end-cap + curved cast-brass stanchions
        rail_y = lens.at(760, 492, front + 0.12).y
        rail_z = front + 0.115
        rail_x0 = lens.at(758, 492, rail_z).x
        add_tube(body, [(rail_x0, rail_y, rail_z), (right, rail_y, rail_z)], 0.024, "brass", sides=12, smooth=True)
        add_ellipsoid(body, (rail_x0 - 0.008, rail_y, rail_z), (0.032, 0.032, 0.032), "brass-warm", u_segs=10, v_segs=6)
        for sx_px in range(790, RIGHT, 210):
            sx = lens.at(sx_px, 492, rail_z).x
            # Collar ring hugging the brass foot rail
            add_ellipsoid(body, (sx, rail_y, rail_z), (0.024, 0.034, 0.034), "brass-warm", u_segs=10, v_segs=6)
            # Horizontal brace into bar kick-board + vertical post down to circular floor flange
            add_tube(body, [(sx, rail_y, front - 0.01), (sx, rail_y, rail_z)], 0.014, "brass-warm", sides=8)
            add_tube(body, [(sx, 0.0, rail_z), (sx, rail_y, rail_z)], 0.015, "brass-warm", sides=8)
            add_lathe(body, sx, rail_z, [(0.0, 0.038), (0.012, 0.036), (0.024, 0.020)], "brass-warm", sides=10)

        # --- Victorian Brass Beer-Tap Font (Draft Tower) & Slotted Drip Tray (left end of bar) ---
        tz = front - 0.19
        tx_l = lens.at(786, 356, front).x
        tx_m = lens.at(808, 356, front).x
        tx_r = lens.at(830, 356, front).x

        # Brass-rimmed slotted drip tray sitting flush on the oak bar top in front of the taps
        add_box(body, (tx_l - 0.09, top, tz + 0.055), (tx_r + 0.09, top + 0.020, tz + 0.195), "brass-warm", bevel=0.005)
        add_box(body, (tx_l - 0.075, top + 0.016, tz + 0.070), (tx_r + 0.075, top + 0.023, tz + 0.180), "iron")
        for k in range(5):
            gz = tz + 0.082 + k * 0.022
            add_box(body, (tx_l - 0.070, top + 0.021, gz - 0.004), (tx_r + 0.070, top + 0.026, gz + 0.004), "chrome")

        # Heavy sculpted twin brass pedestal columns + decorative rings supporting the font bridge
        for tx_p in (tx_l, tx_r):
            col_prof = [
                (top, 0.044),
                (top + 0.018, 0.042),
                (top + 0.038, 0.028),
                (top + 0.052, 0.032),
                (top + 0.068, 0.023),
                (top + 0.240, 0.022),
                (top + 0.258, 0.030),
                (top + 0.275, 0.026),
            ]
            add_lathe(body, tx_p, tz, col_prof, "brass", sides=12, smooth=True)
        # Carved wood & brass horizontal T-bar bridge connecting the columns with ball finials
        add_box(body, (tx_l - 0.065, top + 0.250, tz - 0.036), (tx_r + 0.065, top + 0.312, tz + 0.038), "tap-bar", bevel=0.010)
        add_box(body, (tx_l - 0.070, top + 0.264, tz - 0.039), (tx_r + 0.070, top + 0.298, tz + 0.041), "brass-warm", bevel=0.006)
        for fx_e in (tx_l - 0.082, tx_r + 0.082):
            add_ellipsoid(body, (fx_e, top + 0.281, tz), (0.024, 0.024, 0.024), "brass", u_segs=10, v_segs=5)

        # Three curved brass draft spouts, turned pub pump handles & oval pump-clip badges!
        for tx_p, handle_tone, badge_tone in (
            (tx_l, "tap-black", "cream"),
            (tx_m, "tap-red", "sign-gold"),
            (tx_r, "bottle-green", "cream"),
        ):
            # Curved swan-neck brass tap faucet spout extending over drip tray
            spout_pts = [
                (tx_p, top + 0.278, tz + 0.035),
                (tx_p, top + 0.278, tz + 0.095),
                (tx_p, top + 0.262, tz + 0.118),
                (tx_p, top + 0.222, tz + 0.122),
            ]
            add_tube(body, spout_pts, [0.013, 0.011, 0.010, 0.0085], "brass", sides=8, smooth=True)
            # Brass tap valve collar & turned wooden/ceramic beer pull handle
            add_lathe(
                body,
                tx_p,
                tz + 0.010,
                [(top + 0.310, 0.018), (top + 0.335, 0.013)],
                "brass",
                sides=10,
            )
            # Gently forward-leaning sculpted turned handle (lofted along slight +Z tilt)
            h_spec = [
                (0.00, 0.012),
                (0.025, 0.016),
                (0.065, 0.026),
                (0.115, 0.030),
                (0.155, 0.024),
                (0.175, 0.013),
            ]
            h_rings = [
                [
                    (tx_p + r * math.cos(t), top + 0.330 + dy, tz + 0.010 + dy * 0.18 + r * math.sin(t))
                    for t in (2 * math.pi * k / 12 for k in range(12))
                ]
                for dy, r in h_spec
            ]
            add_loft(body, h_rings, handle_tone, smooth=True)
            # Gleaming brass finial knob atop each tap handle
            add_ellipsoid(body, (tx_p, top + 0.512, tz + 0.042), (0.015, 0.016, 0.015), "brass", u_segs=8, v_segs=5)
            # Oval pub beer-pump clip medallion on the front of the tap bridge
            add_ellipsoid(body, (tx_p, top + 0.285, tz + 0.048), (0.032, 0.038, 0.010), "brass", u_segs=10, v_segs=4)
            add_ellipsoid(body, (tx_p, top + 0.285, tz + 0.055), (0.025, 0.030, 0.007), badge_tone, u_segs=10, v_segs=4)

        # --- Right Bar Counter Props (clear of bartender at x=1010!) ---
        # Sculpted tulip pint glass of golden ale with domed creamy head on a round pub beer mat
        px_pint = lens.at(1159, 356, front).x
        pz_pint = front - 0.13
        # Round beer mat coaster (cream with crimson inner ring)
        add_lathe(body, px_pint, pz_pint, [(top, 0.062), (top + 0.006, 0.062)], "photo", sides=14)
        add_lathe(body, px_pint, pz_pint, [(top + 0.005, 0.048), (top + 0.008, 0.048)], "poster-red", sides=12)
        # Clear glass base foot
        add_lathe(body, px_pint, pz_pint, [(top + 0.007, 0.034), (top + 0.024, 0.035)], "parchment", sides=14, smooth=True)
        # Tulip pint golden ale body
        pint_prof = [
            (top + 0.024, 0.035),
            (top + 0.070, 0.040),
            (top + 0.118, 0.048),
            (top + 0.146, 0.050),
            (top + 0.158, 0.047),
        ]
        add_lathe(body, px_pint, pz_pint, pint_prof, "beer", sides=14, smooth=True)
        # Creamy frothy beer head with soft rounded dome crown
        froth_prof = [
            (top + 0.156, 0.0475),
            (top + 0.178, 0.0485),
            (top + 0.194, 0.045),
            (top + 0.204, 0.032),
        ]
        add_lathe(body, px_pint, pz_pint, froth_prof, "froth", sides=14, smooth=True)
        add_ellipsoid(body, (px_pint, top + 0.202, pz_pint), (0.040, 0.016, 0.040), "froth", u_segs=12, v_segs=4)

        # Classic gleaming brass pub service bell sitting to the right of the pint
        bx_bell = lens.at(1214, 356, front).x
        bz_bell = front - 0.16
        add_lathe(body, bx_bell, bz_bell, [(top, 0.056), (top + 0.014, 0.052)], "iron", sides=14, smooth=True)
        bell_prof = [
            (top + 0.012, 0.048),
            (top + 0.038, 0.046),
            (top + 0.062, 0.034),
            (top + 0.072, 0.016),
        ]
        add_lathe(body, bx_bell, bz_bell, bell_prof, "brass", sides=14, smooth=True)
        add_lathe(body, bx_bell, bz_bell, [(top + 0.070, 0.008), (top + 0.086, 0.008), (top + 0.088, 0.014), (top + 0.094, 0.014)], "brass-warm", sides=10)

        # Small half-pint amber tumbler resting on a coaster near x=1112
        hx_gl = lens.at(1112, 356, front).x
        hz_gl = front - 0.22
        add_lathe(body, hx_gl, hz_gl, [(top, 0.048), (top + 0.005, 0.048)], "parchment", sides=12)
        add_lathe(body, hx_gl, hz_gl, [(top + 0.005, 0.032), (top + 0.020, 0.034)], "parchment", sides=12, smooth=True)
        add_lathe(body, hx_gl, hz_gl, [(top + 0.020, 0.034), (top + 0.085, 0.038)], "brass-warm", sides=12, smooth=True)
        add_lathe(body, hx_gl, hz_gl, [(top + 0.085, 0.0385), (top + 0.112, 0.040)], "parchment", sides=12, smooth=True)

        # Neat folded cream-and-crimson striped pub bar cloth near right bar edge (x=1254)
        rx_cl = lens.at(1254, 356, front).x
        rz_cl = front - 0.22
        add_box(body, (rx_cl - 0.095, top, rz_cl - 0.075), (rx_cl + 0.095, top + 0.022, rz_cl + 0.075), "cream", bevel=0.008)
        for dy_s in (-0.032, 0.032):
            add_box(body, (rx_cl - 0.096, top + 0.016, rz_cl + dy_s - 0.010), (rx_cl + 0.096, top + 0.024, rz_cl + dy_s + 0.010), "poster-red")
        # Low round pub coasters along the bar front for the regular crows (flat & clear of characters)
        for cx_p in (878, 956):
            cx_c = lens.at(cx_p, 356, front).x
            add_lathe(body, cx_c, front - 0.10, [(top, 0.056), (top + 0.006, 0.056)], "photo", sides=12)
            add_lathe(body, cx_c, front - 0.10, [(top + 0.005, 0.040), (top + 0.008, 0.040)], "bottle-green", sides=10)

    # --- The lamps & wall dressing. --------------------------------------------------------------

    def lamps(self) -> None:
        """The two classic Victorian green-enamel pendant pub lamps hanging from the ceiling
        over the stage and room: ceiling rose canopies, braided cords, sculpted tiered brass
        galleries, smoothly flared domed green shades with rolled rims & warm cream inner
        reflectors, and rounded glowing filament bulbs."""
        lens, body, z = self.lens, self.body, LAMP_DEPTH
        metres = lens.metres(z)
        for x in (300, 640):
            top_p = lens.at(x, 78, z)
            bot_p = lens.at(x, 104, z)
            cx = top_p.x
            y_top = top_p.y
            y_bot = bot_p.y
            r_rim = 42.0 * metres

            # Sculpted ceiling rose canopy flush against ceiling
            add_lathe(
                body,
                cx,
                z,
                [
                    (self.top, 0.085),
                    (self.top - 0.018, 0.082),
                    (self.top - 0.042, 0.045),
                    (self.top - 0.058, 0.022),
                ],
                "iron",
                sides=14,
                smooth=True,
            )
            add_lathe(body, cx, z, [(self.top - 0.054, 0.028), (self.top - 0.068, 0.020)], "brass", sides=10)

            # Smooth braided cord descending to the brass lamp gallery
            add_lathe(body, cx, z, [(y_top + 0.085, 0.011), (self.top - 0.062, 0.011)], "cord", sides=8, smooth=True)

            # Sculpted tiered brass lamp-holder gallery with decorative collar rings
            gal_prof = [
                (y_top + 0.095, 0.016),
                (y_top + 0.085, 0.032),
                (y_top + 0.065, 0.028),
                (y_top + 0.052, 0.044),
                (y_top + 0.038, 0.042),
                (y_top + 0.018, 0.064),
                (y_top - 0.002, 0.082),
            ]
            add_lathe(body, cx, z, gal_prof, "brass", sides=14, smooth=True)

            # Smoothly flared domed Victorian green-enamel shade with rolled bottom rim
            h_sh = y_top - y_bot
            shade_prof = [
                (y_top + 0.005, 0.072),
                (y_top - h_sh * 0.14, r_rim * 0.44),
                (y_top - h_sh * 0.36, r_rim * 0.66),
                (y_top - h_sh * 0.65, r_rim * 0.86),
                (y_top - h_sh * 0.88, r_rim * 0.99),
                (y_bot + 0.008, r_rim * 1.03),
                (y_bot - 0.006, r_rim * 1.01),
                (y_bot - 0.010, r_rim * 0.95),
            ]
            add_lathe(body, cx, z, shade_prof, "lamp-shade", sides=20, smooth=True, cap_bottom=False, cap_top=True)

            # Warm cream enamel inner reflector lining visible under the flared rim
            inner_prof = [
                (y_bot - 0.008, r_rim * 0.95),
                (y_bot + 0.018, r_rim * 0.86),
                (y_top - h_sh * 0.38, r_rim * 0.56),
                (y_top - h_sh * 0.12, 0.065),
            ]
            add_lathe(body, cx, z, inner_prof, "lamp-inner", sides=18, smooth=True, cap_bottom=False, cap_top=True)

            # Smooth rounded glowing filament bulb nestled warmly beneath the shade
            bulb_y = y_bot - 0.018
            add_lathe(body, cx, z, [(y_bot + 0.055, 0.028), (y_bot + 0.015, 0.036)], "brass-warm", sides=10)
            add_ellipsoid(body, (cx, bulb_y, z), (0.068, 0.056, 0.068), "bulbs", u_segs=14, v_segs=7)

    def wall_props(self) -> None:
        """Cozy storytelling pub wall dressing in the open brick bays: a classic round Victorian
        mahogany-and-brass pub wall clock (set to 8:15, just before 9PM Open Mic), a framed
        vintage Punland gig poster beneath it, a matching brass Victorian wall sconce above the
        beer taps, and a vintage gig flyer beside the street door."""
        body, wall = self.body, self.wall
        m = self.lens.metres(wall)

        # --- Classic round Victorian pub wall clock (between door and window: x=276, y=178) ---
        clk_x, clk_y = self.wx(276), self.y(178)
        r_out = 26.5 * m
        r_dial = 20.5 * m
        # Turned stepped dark-mahogany clock case bezel (rings along Z!)
        bezel_z_r = [
            (wall - 0.004, r_out * 1.02),
            (wall + 0.034, r_out * 1.02),
            (wall + 0.052, r_out * 0.96),
            (wall + 0.062, r_dial * 1.06),
            (wall + 0.054, r_dial * 0.98),
        ]
        bezel_rings = [
            [(clk_x + r * math.cos(t), clk_y + r * math.sin(t), z_v) for t in (2 * math.pi * k / 20 for k in range(20))]
            for z_v, r in bezel_z_r
        ]
        add_loft(body, bezel_rings, "wood-dark", smooth=True, cap_start=True, cap_end=False)
        # Inner gleaming brass dial bezel ring
        brass_z_r = [
            (wall + 0.044, r_dial * 1.06),
            (wall + 0.065, r_dial * 1.04),
            (wall + 0.065, r_dial * 0.96),
            (wall + 0.044, r_dial * 0.96),
        ]
        add_loft(
            body,
            [[(clk_x + r * math.cos(t), clk_y + r * math.sin(t), z_v) for t in (2 * math.pi * k / 20 for k in range(20))] for z_v, r in brass_z_r],
            "brass",
            smooth=True,
            cap_start=False,
            cap_end=False,
        )
        # Warm aged cream clock dial face
        dial_ring = [(clk_x + r_dial * 0.97 * math.cos(t), clk_y + r_dial * 0.97 * math.sin(t)) for t in (2 * math.pi * k / 20 for k in range(20))]
        add_extrude_z(body, wall + 0.030, wall + 0.050, dial_ring, "cream", smooth=False)
        # 12 crisp clock hour markers around the dial
        for h in range(12):
            ang = math.radians(90 - h * 30)
            is_q = h % 3 == 0
            r0 = r_dial * (0.72 if is_q else 0.78)
            r1 = r_dial * 0.90
            add_tube(
                body,
                [
                    (clk_x + r0 * math.cos(ang), clk_y + r0 * math.sin(ang), wall + 0.054),
                    (clk_x + r1 * math.cos(ang), clk_y + r1 * math.sin(ang), wall + 0.054),
                ],
                0.0065 if is_q else 0.0042,
                "cord",
                sides=5,
            )
        # Clock hands set to 8:15 (just before the 9PM Open Mic!) + brass centre cap
        for ang_deg, length, thick in ((90 - 8.25 * 30, r_dial * 0.52, 0.008), (90 - 3 * 30, r_dial * 0.74, 0.006)):
            a = math.radians(ang_deg)
            add_tube(
                body,
                [(clk_x, clk_y, wall + 0.059), (clk_x + length * math.cos(a), clk_y + length * math.sin(a), wall + 0.059)],
                thick,
                "cord",
                sides=6,
            )
        add_ellipsoid(body, (clk_x, clk_y, wall + 0.062), (0.015, 0.015, 0.010), "brass", u_segs=8, v_segs=4)

        # --- Framed vintage Punland gig poster under the clock (x=244..308, y=236..328) ---
        px0, px1 = self.wx(244), self.wx(308)
        py_top, py_bot = self.y(236), self.y(328)
        add_bevel_rect_z(body, px0 - 0.022, px1 + 0.022, py_bot - 0.022, py_top + 0.022, wall - 0.004, wall + 0.026, 0.007, "frame")
        add_box(body, (px0, py_bot, wall + 0.018), (px1, py_top, wall + 0.032), "photo")
        # Bold indie travel-poster graphic stripes (poster-red header, teal stage motif, gold star)
        ph = py_top - py_bot
        add_box(body, (px0 + 0.02, py_top - ph * 0.28, wall + 0.030), (px1 - 0.02, py_top - 0.02, wall + 0.036), "poster-red")
        add_box(body, (px0 + 0.02, py_bot + 0.02, wall + 0.030), (px1 - 0.02, py_bot + ph * 0.24, wall + 0.036), "poster-teal")
        # Stylised figure-eight acoustic guitar motif in centre of poster
        pmx, pmy = 0.5 * (px0 + px1), py_bot + ph * 0.45
        # Lower bout + upper bout of acoustic guitar body
        add_ellipsoid(body, (pmx, pmy - 0.055, wall + 0.036), (0.088, 0.074, 0.010), "wood-warm", u_segs=12, v_segs=4)
        add_ellipsoid(body, (pmx, pmy + 0.022, wall + 0.036), (0.064, 0.052, 0.010), "wood-warm", u_segs=12, v_segs=4)
        # Neck & headstock
        add_box(body, (pmx - 0.013, pmy + 0.055, wall + 0.032), (pmx + 0.013, pmy + 0.175, wall + 0.042), "wood-dark")
        add_box(body, (pmx - 0.024, pmy + 0.165, wall + 0.032), (pmx + 0.024, pmy + 0.212, wall + 0.042), "wood-dark", bevel=0.004)
        # Soundhole & cream bridge bar
        add_ellipsoid(body, (pmx, pmy + 0.004, wall + 0.046), (0.024, 0.024, 0.006), "wood-dark", u_segs=8, v_segs=4)
        add_box(body, (pmx - 0.038, pmy - 0.068, wall + 0.044), (pmx + 0.038, pmy - 0.054, wall + 0.049), "cream")
        # Tiny cream title bars on the poster header & footer
        add_box(body, (px0 + 0.06, py_top - ph * 0.18, wall + 0.034), (px1 - 0.06, py_top - ph * 0.11, wall + 0.040), "cream")
        add_box(body, (px0 + 0.08, py_bot + ph * 0.10, wall + 0.034), (px1 - 0.08, py_bot + ph * 0.15, wall + 0.040), "sign-gold")

        # Vintage brass toggle light-switch on oak patress block beside the street door (x=42, y=312)
        sw_x, sw_y = self.wx(42), self.y(312)
        add_bevel_rect_z(body, sw_x - 0.042, sw_x + 0.042, sw_y - 0.056, sw_y + 0.056, wall - 0.004, wall + 0.024, 0.008, "wood-dark")
        add_ellipsoid(body, (sw_x, sw_y, wall + 0.028), (0.028, 0.028, 0.012), "brass", u_segs=10, v_segs=4)
        add_ellipsoid(body, (sw_x, sw_y + 0.008, wall + 0.042), (0.009, 0.016, 0.012), "brass-warm", u_segs=6, v_segs=3)

        # --- Matching Victorian brass wall sconce with glowing glass globe (x=766, y=188) ---
        sx, sy = self.wx(766), self.y(188)
        # Dark wooden patress backplate + bevelled brass oval rosette for crisp brick contrast
        add_ellipsoid(body, (sx, sy, wall + 0.008), (0.064, 0.102, 0.018), "wood-dark", u_segs=12, v_segs=5)
        add_ellipsoid(body, (sx, sy, wall + 0.018), (0.050, 0.084, 0.018), "brass-warm", u_segs=12, v_segs=5)
        add_ellipsoid(body, (sx, sy, wall + 0.030), (0.030, 0.052, 0.014), "brass", u_segs=10, v_segs=4)
        # Graceful curved S-arm brass bracket arching out & upward
        sconce_arm = [
            (sx, sy - 0.010, wall + 0.030),
            (sx, sy - 0.038, wall + 0.088),
            (sx, sy - 0.012, wall + 0.145),
            (sx, sy + 0.042, wall + 0.160),
        ]
        add_tube(body, sconce_arm, 0.011, "brass", sides=8, smooth=True)
        # Fluted brass cup collar + dark iron rim + warm glowing frosted-amber tulip glass shade
        s_cx, s_cz = sx, wall + 0.160
        add_lathe(body, s_cx, s_cz, [(sy + 0.032, 0.022), (sy + 0.054, 0.042), (sy + 0.066, 0.034)], "brass", sides=12)
        add_lathe(body, s_cx, s_cz, [(sy + 0.062, 0.036), (sy + 0.072, 0.036)], "iron", sides=12)
        shade_s = [
            (sy + 0.070, 0.034),
            (sy + 0.098, 0.066),
            (sy + 0.140, 0.072),
            (sy + 0.174, 0.060),
            (sy + 0.190, 0.072),
        ]
        add_lathe(body, s_cx, s_cz, shade_s, "bulbs", sides=14, smooth=True)
        # Subtle brass finial tip under sconce arm
        add_ellipsoid(body, (sx, sy - 0.054, wall + 0.088), (0.014, 0.022, 0.014), "brass", u_segs=8, v_segs=4)

        # Small framed chalkboard specials / gig flyer pinned cleanly above the beer taps (x=742..780, y=236..288)
        fx0, fx1 = self.wx(742), self.wx(780)
        fy_top, fy_bot = self.y(236), self.y(288)
        add_bevel_rect_z(body, fx0 - 0.015, fx1 + 0.015, fy_bot - 0.015, fy_top + 0.015, wall - 0.004, wall + 0.022, 0.006, "wood-dark")
        add_box(body, (fx0, fy_bot, wall + 0.016), (fx1, fy_top, wall + 0.026), "iron")
        # Crisp chalk menu lines on the tiny specials board
        for k, (lw_f, tone) in enumerate(((0.74, "sign-gold"), (0.58, "cream"), (0.66, "cream"), (0.48, "cream"))):
            ly = fy_top - 0.068 - k * 0.076
            half = (fx1 - fx0) * 0.5 * lw_f
            mx_f = 0.5 * (fx0 + fx1)
            add_box(body, (mx_f - half, ly - 0.011, wall + 0.024), (mx_f + half, ly + 0.011, wall + 0.030), tone)


main()
