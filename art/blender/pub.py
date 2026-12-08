"""Inside The Three Crows: the brick-walled pub, warm and loud. docs/design/rooms/pub.svg is the
layout: the street door on the left with the blue evening in its glass, the window, the Wall of
Fame and its four photos, the long bar with its taps, the back bar's shelves of bottles under the
pub's name, and the two lamps hanging from the joists. No stage (the owner, 2026-12-03): it's a
pub floor, with leather banquettes, round tables and stools; the first show is on the Holding
Pen's stage downstairs. story/CANON.md (Places) describes it.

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
import bpy
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.preview import render
from lib.scene import FRONT, SCENE_HEIGHT, SCENE_WIDTH, UP, Room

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
    # Floor props & seating
    "mat": "#4A464E",
    "mat-coir": "#7A624A",
    "leather": "#2F4A36",
    "leather-light": "#3E5E44",
    "leather-dark": "#23382F",
    # Wall of Fame (its band pictures' tones are added from the pictures, fame_mosaics())
    "fame-board": "#4A3A30",
    "frame": "#2A1C1A",
    "photo": "#D9CDB4",
    "parchment": "#C9C0AE",
    "cream": "#F4EFE6",
    # The kitchen door's painted leaf and its raised panels
    "kitchen-door": "#D9CDB4",
    "kitchen-door-panel": "#BFB29A",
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
    # Fireside hearth & warm shimmer flames (three3d/room.ts SHIMMER_MATERIALS)
    "flame": "#E8B566",
    "flame-hot": "#FFE3A0",
}

#: The room's sides in metres: a wider pub (~27 m across) that the following camera pans along
#: (`camera: { follow: true, bounds: { minX: -9.0, maxX: 9.0 } }`), with varied seating zones
#: flanking the classic Three Crows centre bay.
LEFT_X, RIGHT_X = -13.5, 13.5
#: Where the bar counter ends cleanly on the right, just past the kitchen door and hatch.
BAR_RIGHT_X = 5.32
#: The two new Victorian windows along the left wing's back wall (x0, x1 in metres).
LEFT_WINDOWS = ((-9.20, -7.70), (-7.00, -5.50))
#: The interior basement stairwell down to The Holding Pen, just past the bar's right end.
STAIRS_X0, STAIRS_X1 = 5.65, 6.90
#: The brick fireplace hearth centred in the far-right fireside snug.
FIRESIDE_X = 12.0
#: How deep the bar is, from its front on the boards (the art's row 512) to its back.
BAR_DEPTH = 0.55
#: Where the two centre lamps hang: their depth, between the banquettes and the walk line.
LAMP_DEPTH = -1.2
#: The front table's centre on the boards (x, z): in the dent the content's walkable floor makes
#: for it at the front left (x -1.85..-0.15, z -0.85..0).
FRONT_TABLE = (-1.0, -0.4)
#: The stools at the banquettes' tables: how far each stands from its table's middle, and how far
#: it is turned either side of straight in front of it (degrees).
TABLE_STOOL_REACH, TABLE_STOOL_TURN = 0.6, 34.0
#: The bar stools: their seat height (the counter top is about 0.95 m), how far in front of the
#: bar's front they stand (the foot rail is at 0.115, the walk line at about 0.53), and where.
BAR_SEAT = 0.7
BAR_STOOL_OUT = 0.32
BAR_STOOLS = (1.08, 1.62, 2.16, 3.3, 3.84)

#: The back bar's bottles, as the art draws them: (x, top, width, colour), standing on
#: the upper shelf (row 180) and the lower one (row 270).
BOTTLES = {
    180: (
        (816, 138, 14, "green"),
        (842, 146, 16, "amber"),
        (870, 132, 12, "purple"),
    ),
    270: (
        (818, 230, 16, "amber"),
        (846, 224, 12, "red"),
        (872, 236, 14, "green"),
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


#: The Wall of Fame's band pictures (frontend/src/assets/pictures.json, node `fame`), in order.
FAME_PICTURES = ("rolling-stones", "beetles", "romaines", "katty-purry")
#: Each picture's mosaic: cells across and down (4:3), and how many flat colours it is cut to.
MOSAIC_COLS, MOSAIC_ROWS, MOSAIC_TONES = 28, 21, 7


def fame_mosaics(colours: dict[str, str]) -> list[list[list[tuple[str, int]]]]:
    """Each band picture as a coarse flat-colour mosaic: the picture shrunk to MOSAIC_COLS x
    MOSAIC_ROWS, its colours cut to MOSAIC_TONES by k-means, each tone a part `fame-<band>-<k>`
    added to `colours`. A mosaic is its rows top to bottom, each row runs of (part, cells)."""
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    mosaics = []
    for band in FAME_PICTURES:
        path = os.path.join(repo, "frontend", "public", "pictures", "pub", f"fame-{band}.webp")
        image = bpy.data.images.load(path)
        image.scale(MOSAIC_COLS, MOSAIC_ROWS)
        px = list(image.pixels)
        bpy.data.images.remove(image)
        # Blender's rows run bottom to top; its 8-bit pixels are the file's sRGB values.
        cells = [
            [tuple(px[4 * (y * MOSAIC_COLS + x) + i] for i in range(3)) for x in range(MOSAIC_COLS)]
            for y in reversed(range(MOSAIC_ROWS))
        ]
        tones = _kmeans([c for row in cells for c in row], MOSAIC_TONES)
        for k, tone in enumerate(tones):
            colours[f"fame-{band}-{k}"] = "#" + "".join(f"{round(max(0.0, min(1.0, v)) * 255):02X}" for v in tone)
        mosaic = []
        for row in cells:
            runs: list[tuple[str, int]] = []
            for c in row:
                part = f"fame-{band}-{min(range(len(tones)), key=lambda k: _distance(c, tones[k]))}"
                if runs and runs[-1][0] == part:
                    runs[-1] = (part, runs[-1][1] + 1)
                else:
                    runs.append((part, 1))
            mosaic.append(runs)
        mosaics.append(mosaic)
    return mosaics


def _distance(a: Sequence[float], b: Sequence[float]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b))


def _kmeans(points: list[tuple[float, ...]], k: int, rounds: int = 12) -> list[tuple[float, ...]]:
    """k colours for `points`, seeded spread through them (by brightness) so a build is repeatable."""
    ranked = sorted(points, key=sum)
    centres = [ranked[(2 * i + 1) * len(ranked) // (2 * k)] for i in range(k)]
    for _ in range(rounds):
        groups: list[list[tuple[float, ...]]] = [[] for _ in centres]
        for p in points:
            groups[min(range(k), key=lambda i: _distance(p, centres[i]))].append(p)
        centres = [tuple(sum(v) / len(g) for v in zip(*g)) if g else centres[i] for i, g in enumerate(groups)]
    return centres


def _circle_yz(cy: float, cz: float, r: float, n: int) -> list[tuple[float, float]]:
    """A closed circle of `n` points in the (y, z) plane, for add_extrude_x."""
    return [(cy + r * math.sin(2 * math.pi * i / n), cz + r * math.cos(2 * math.pi * i / n)) for i in range(n)]


def _circle_xy(cx: float, cy: float, r: float, n: int) -> list[tuple[float, float]]:
    """A closed circle of `n` points in the (x, y) plane, for add_extrude_z."""
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _rot_y(cx: float, cz: float, yaw_deg: float, lx: float, ly: float, lz: float) -> Point:
    """Rotates local `(lx, ly, lz)` around `(cx, 0, cz)` by `yaw_deg` about +Y (glTF axes:
    `yaw_deg=0` aligns local +Z to world +Z; `yaw_deg=+90` aligns local +Z to world +X)."""
    a = math.radians(yaw_deg)
    ca, sa = math.cos(a), math.sin(a)
    return (cx + lx * ca + lz * sa, ly, cz - lx * sa + lz * ca)


def add_oriented_box(
    body: Body,
    cx: float,
    cz: float,
    yaw_deg: float,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """A box defined in local `(low..high)` rotated by `yaw_deg` around `(cx, 0, cz)`."""
    x0, y0, z0 = low
    x1, y1, z1 = high

    def xf(p: Point) -> Point:
        return _rot_y(cx, cz, yaw_deg, p[0], p[1], p[2])

    if bevel <= 0.0:
        r0 = [xf((x0, y0, z0)), xf((x1, y0, z0)), xf((x1, y1, z0)), xf((x0, y1, z0))]
        r1 = [xf((x0, y0, z1)), xf((x1, y0, z1)), xf((x1, y1, z1)), xf((x0, y1, z1))]
        return add_loft(body, [r0, r1], part, cap_start=True, cap_end=True, smooth=smooth, flat_caps=True)

    b = min(bevel, (x1 - x0) * 0.45, (y1 - y0) * 0.45, (z1 - z0) * 0.45)
    eps = min(b * 0.15, 0.0005)

    def ring_at(z: float, bi: float) -> list[Point]:
        ci = max(eps, b - bi)
        return [
            xf((x0 + bi + ci, y0 + bi, z)),
            xf((x1 - bi - ci, y0 + bi, z)),
            xf((x1 - bi, y0 + bi + ci, z)),
            xf((x1 - bi, y1 - bi - ci, z)),
            xf((x1 - bi - ci, y1 - bi, z)),
            xf((x0 + bi + ci, y1 - bi, z)),
            xf((x0 + bi, y1 - bi - ci, z)),
            xf((x0 + bi, y0 + bi + ci, z)),
        ]

    rings = [
        ring_at(z0, b * 0.85),
        ring_at(z0 + b, 0.0),
        ring_at(z1 - b, 0.0),
        ring_at(z1, b * 0.85),
    ]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth, flat_caps=True)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    pictures = fame_mosaics(COLOURS)
    room = Room("pub", COLOURS)
    pub = Pub(room, pictures)
    pub.ground()
    pub.walls()
    pub.shell()
    pub.ceiling()
    pub.window()
    pub.door()
    pub.kitchen_door()
    pub.stairs_to_holding_pen()
    pub.furniture()
    pub.extra_furniture()
    pub.fame()
    pub.back_bar()
    pub.bar()
    pub.bar_stools()
    pub.lamps()
    pub.wall_props()
    pub.outside()
    pub.body.finish("pub")
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        folder = os.path.abspath(args.previews)
        room.previews(folder)
        pub.wing_previews(folder)


class Pub:
    """The room's set pieces: the shell, the bar and what hangs on the walls in one mesh, the
    hotspots each on their own, and the evening outside the window."""

    def __init__(self, room: Room, pictures: list[list[list[tuple[str, int]]]]):
        #: The Wall of Fame's band pictures as mosaics (fame_mosaics()).
        self.pictures = pictures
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
        fz = room.front
        room.floor([(LEFT_X, wall), (RIGHT_X, wall), (RIGHT_X, FRONT), (LEFT_X, FRONT)], "boards")
        body = self.body
        body.plate([(LEFT_X, 0, FRONT), (RIGHT_X, 0, FRONT), (RIGHT_X, 0, fz), (LEFT_X, 0, fz)], "boards", UP)

        # Planked floorboards running across the full 27 m room with staggered end joints & alt tone
        plank_w = 0.56
        seam_w = 0.012
        z, row = wall, 0
        while z < fz - 0.05:
            z_next = min(fz, z + plank_w)
            offset = LEFT_X + (row * 1.65) % 3.2
            x = LEFT_X
            col = 0
            while x < RIGHT_X:
                p_len = (offset - LEFT_X) if col == 0 and offset > LEFT_X + 0.4 else (3.4 + ((row * 3 + col * 7) % 3) * 0.85)
                x_next = min(RIGHT_X, x + p_len)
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
                if x_next < RIGHT_X - 0.02:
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
                    (LEFT_X, 0.0022, z_next - seam_w * 0.5),
                    (RIGHT_X, 0.0022, z_next - seam_w * 0.5),
                    (RIGHT_X, 0.0022, z_next + seam_w * 0.5),
                    (LEFT_X, 0.0022, z_next + seam_w * 0.5),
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
        """The 27 m back wall in textured brick with 3D relief masonry courses, brick lintels over
        all three street windows, an arched opening for the Holding Pen basement stairs, Victorian
        fluted pilasters, panelled wainscot with fielded panels, a contoured dado rail, and a
        stepped skirting board."""
        body, wall = self.body, self.wall
        w_left, w_right = LEFT_X, RIGHT_X
        win_y_top, win_y_bot = self.y(116), self.y(272)
        stairs_y_top = 2.48
        ceil_y = self.top

        # All three Victorian street windows (sorted left to right)
        windows = (*LEFT_WINDOWS, (self.wx(330), self.wx(454)))

        # Solid masonry back wall sections (0.28 m thick) leaving the 3 windows and stairs open.
        openings = [
            *((x0, x1, win_y_bot, win_y_top) for x0, x1 in windows),
            (STAIRS_X0, STAIRS_X1, 0.0, stairs_y_top),
        ]
        openings.sort(key=lambda o: o[0])
        cur = w_left
        for ox0, ox1, oy0, oy1 in openings:
            if ox0 > cur + 0.005:
                add_box(body, (cur, 0.0, wall - 0.28), (ox0, ceil_y, wall), "brick")
            if oy0 > 0.005:
                add_box(body, (ox0, 0.0, wall - 0.28), (ox1, oy0, wall), "brick")
            if oy1 < ceil_y - 0.005:
                add_box(body, (ox0, oy1, wall - 0.28), (ox1, ceil_y, wall), "brick")
            cur = ox1
        if w_right > cur + 0.005:
            add_box(body, (cur, 0.0, wall - 0.28), (w_right, ceil_y, wall), "brick")

        # Recessed horizontal mortar joint strips across visible brick area (y from dado to ceiling)
        dado_y = self.y(378)
        course_h = 0.145
        y = dado_y + 0.04
        while y < ceil_y - 0.05:
            spans: list[tuple[float, float]] = [(w_left, w_right)]
            for ox0, ox1, oy0, oy1 in openings:
                if oy0 - 0.02 < y < oy1 + 0.02:
                    nxt: list[tuple[float, float]] = []
                    for sx0, sx1 in spans:
                        if sx1 <= ox0 or sx0 >= ox1:
                            nxt.append((sx0, sx1))
                        else:
                            if sx0 < ox0:
                                nxt.append((sx0, ox0))
                            if sx1 > ox1:
                                nxt.append((ox1, sx1))
                    spans = nxt
            for sx0, sx1 in spans:
                if sx1 - sx0 > 0.04:
                    add_box(body, (sx0, y - 0.005, wall - 0.002), (sx1, y + 0.005, wall + 0.005), "mortar")
            y += course_h

        # 3D relief accent bricks (authentic English pub stretcher bond) catching upper-left light
        door_x0, door_x1 = self.wx(52), self.wx(230)
        fame_x0, fame_x1 = self.wx(490), self.wx(702)
        fame_y0, fame_y1 = self.y(344), self.y(140)
        sign_x0, sign_x1 = self.wx(852), self.wx(1198)
        sign_y0, sign_y1 = self.y(128), self.y(56)
        kit_x0, kit_x1 = self.wx(1120) - 0.14, self.wx(1120) + 1.14
        fire_x0, fire_x1 = FIRESIDE_X - 0.96, FIRESIDE_X + 0.96

        brick_len = 0.30
        brick_h = course_h - 0.016
        y = dado_y + 0.04 + 0.008
        row_i = 0
        while y + brick_h < ceil_y - 0.08:
            stagger = (row_i % 2) * (brick_len * 0.5)
            x = w_left + 0.30 + stagger
            col_i = 0
            while x + brick_len < w_right - 0.30:
                hval = (row_i * 41 + col_i * 23 + (row_i ^ col_i) * 13) % 37
                if hval in (2, 13, 24, 33):
                    bx0, bx1 = x, x + brick_len - 0.014
                    by0, by1 = y, y + brick_h
                    overlaps_win = any(
                        bx1 > wx0 - 0.10 and bx0 < wx1 + 0.10 and by1 > win_y_bot - 0.10 and by0 < win_y_top + 0.18
                        for wx0, wx1 in windows
                    )
                    overlaps_door = bx1 > door_x0 and bx0 < door_x1 and by0 < self.y(126)
                    overlaps_fame = bx1 > fame_x0 and bx0 < fame_x1 and by1 > fame_y0 and by0 < fame_y1
                    overlaps_sign = bx1 > sign_x0 and bx0 < sign_x1 and by1 > sign_y0 and by0 < sign_y1
                    overlaps_kit = bx1 > kit_x0 and bx0 < kit_x1 and by0 < 2.68
                    overlaps_stairs = bx1 > STAIRS_X0 - 0.14 and bx0 < STAIRS_X1 + 0.14 and by0 < 2.95
                    overlaps_fire = bx1 > fire_x0 and bx0 < fire_x1
                    if not (
                        overlaps_win
                        or overlaps_door
                        or overlaps_fame
                        or overlaps_sign
                        or overlaps_kit
                        or overlaps_stairs
                        or overlaps_fire
                    ):
                        tone = "brick-warm" if hval in (2, 24) else "mortar"
                        depth_out = 0.014 if tone == "brick-warm" else 0.010
                        add_box(body, (bx0, by0, wall - 0.004), (bx1, by1, wall + depth_out), tone)
                x += brick_len
                col_i += 1
            y += course_h
            row_i += 1

        # Soldier-course brick lintel arch headers over all three street windows
        for wx0, wx1 in windows:
            lintel_n = 9
            lx0, lx1 = wx0 - 0.08, wx1 + 0.08
            lw = (lx1 - lx0) / lintel_n
            for k in range(lintel_n):
                bx0 = lx0 + k * lw + 0.005
                bx1 = lx0 + (k + 1) * lw - 0.005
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

        # Victorian timber wall pilasters framing the bays along the full 27 m back wall
        pilaster_xs = (
            -13.28,
            -10.05,
            -7.35,
            self.wx(20),
            self.wx(734),
            self.wx(1265),
            7.22,
            10.48,
            13.28,
        )
        for px in pilaster_xs:
            pw = 0.085
            add_bevel_rect_z(body, px - pw * 1.18, px + pw * 1.18, 0.0, dado_y + 0.02, wall - 0.01, wall + 0.075, 0.012, "wood-dark")
            add_bevel_rect_z(body, px - pw, px + pw, dado_y, ceil_y - 0.08, wall - 0.01, wall + 0.055, 0.010, "wainscot")
            for fx in (-pw * 0.34, pw * 0.34):
                add_box(body, (px + fx - 0.011, dado_y + 0.12, wall + 0.052), (px + fx + 0.011, ceil_y - 0.24, wall + 0.062), "moulding")
            add_bevel_rect_z(body, px - pw * 1.25, px + pw * 1.25, ceil_y - 0.20, ceil_y - 0.12, wall - 0.01, wall + 0.085, 0.012, "rail")
            add_bevel_rect_z(body, px - pw * 1.4, px + pw * 1.4, ceil_y - 0.12, ceil_y - 0.04, wall - 0.01, wall + 0.11, 0.012, "wood-dark")

        # Wainscoting (lower timber wall panelling) broken cleanly by street door, stairs & hearth
        wain_top = self.y(384)
        skirt_top = self.y(460)
        wain_spans = (
            (w_left, self.wx(60)),
            (self.wx(222), STAIRS_X0 - 0.10),
            (STAIRS_X1 + 0.10, FIRESIDE_X - 0.88),
            (FIRESIDE_X + 0.88, w_right),
        )
        for sx0, sx1 in wain_spans:
            if sx1 - sx0 < 0.05:
                continue
            add_box(body, (sx0, 0.0, wall - 0.005), (sx1, wain_top, wall + 0.032), "wainscot")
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
            add_extrude_x(body, sx0 - 0.01, sx1 + 0.01, rail_prof, "rail", smooth=True)
            add_box(body, (sx0, wain_top - 0.068, wall + 0.030), (sx1, wain_top - 0.048, wall + 0.046), "moulding")
            skirt_prof = [
                (0.0, wall),
                (0.0, wall + 0.068),
                (skirt_top * 0.72, wall + 0.068),
                (skirt_top * 0.92, wall + 0.056),
                (skirt_top + 0.025, wall + 0.034),
                (skirt_top + 0.025, wall),
            ]
            add_extrude_x(body, sx0, sx1, skirt_prof, "skirting", smooth=False)

        # Fielded Victorian wainscot panels across exposed left, centre, and right wing bays
        panel_y0 = skirt_top + 0.055
        panel_y1 = wain_top - 0.095
        panel_spans = (
            (-9.88, -8.72),
            (-8.58, -7.52),
            (-7.18, -6.22),
            (-6.08, -5.28),
            (self.wx(232), self.wx(348)),
            (self.wx(360), self.wx(476)),
            (self.wx(488), self.wx(604)),
            (self.wx(616), self.wx(720)),
            (7.42, 8.32),
            (8.46, 9.36),
            (9.50, 10.30),
        )
        for px0, px1 in panel_spans:
            add_fielded_panel(
                body,
                px0,
                px1,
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
        """The rest of the closed set (#232): the side walls at LEFT_X and RIGHT_X and the front
        wall behind the camera, in brick, with the floor and ceiling carried to them. Both side
        walls and the front wall are dressed with wainscot, dado rail, skirting, pilasters,
        framed pub art, dartboard cabinet, and warm brass wall sconces so close-ups and reverse
        views anywhere along the 27 m pub read as a lived-in interior."""
        room, body, wall, top = self.room, self.body, self.wall, self.top
        left, right = LEFT_X, RIGHT_X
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
        left_parts = {key: parts[key] for key in ("wainscot", "rail", "skirting", "frame", "picture", "poster", "poster-mark")}
        room.dress(body, left, wall, 1.0, left_parts, rail, skirting, pictures=(1.1, 3.6), poster=5.4)
        room.dress(body, right, wall, -1.0, parts, rail, skirting, door=2.6, pictures=(0.7, 4.2), poster=5.6)
        # Side-wall pilasters & warm brass wall sconces (left corner booth + right fireside snug)
        for sx_w, inward, sz_sc in ((left, 1.0, wall + 2.35), (right, -1.0, wall + 1.85)):
            px0, px1 = (sx_w, sx_w + 0.08) if inward > 0 else (sx_w - 0.08, sx_w)
            add_box(body, (px0, rail, sz_sc - 0.09), (px1, top - 0.14, sz_sc + 0.09), "wood-dark", bevel=0.008)
            bx0, bx1 = (sx_w + 0.07, sx_w + 0.10) if inward > 0 else (sx_w - 0.10, sx_w - 0.07)
            add_box(body, (bx0, 1.94, sz_sc - 0.05), (bx1, 2.10, sz_sc + 0.05), "brass-warm", bevel=0.006)
            add_ellipsoid(body, (sx_w + inward * 0.16, 2.07, sz_sc), (0.065, 0.085, 0.065), "bulbs", u_segs=10, v_segs=6)
        # Dress the front wall behind cam_main (reverse.png): matching wainscot, dado rail, skirting,
        # pilasters across all 27 m, pub dartboard cabinet, framed gig posters, and warm sconces.
        fz = room.front
        add_box(body, (left, 0.0, fz - 0.036), (right, rail, fz), "wainscot")
        add_box(body, (left, 0.0, fz - 0.062), (right, skirting, fz), "skirting", bevel=0.006)
        add_box(body, (left, rail - 0.04, fz - 0.084), (right, rail + 0.05, fz), "rail", bevel=0.010)
        add_box(body, (left, top - 0.16, fz - 0.16), (right, top, fz), "wood-dark", bevel=0.010)
        for px in (-10.4, -7.4, -4.4, -1.5, 1.5, 4.4, 7.4, 10.4):
            add_box(body, (px - 0.075, rail, fz - 0.065), (px + 0.075, top - 0.14, fz), "wood-dark", bevel=0.008)
        # Central pub dartboard in an open oak cabinet with chalkboard scoring doors
        dcx, dcy = 0.0, 1.76
        add_box(body, (dcx - 0.44, dcy - 0.44, fz - 0.11), (dcx + 0.44, dcy + 0.44, fz), "wood-dark", bevel=0.010)
        add_box(body, (dcx - 0.38, dcy - 0.38, fz - 0.116), (dcx + 0.38, dcy + 0.38, fz - 0.08), "fascia")
        for sx in (-1, 1):
            dx0 = dcx + (0.44 if sx > 0 else -0.86)
            dx1 = dcx + (0.86 if sx > 0 else -0.44)
            add_box(body, (dx0, dcy - 0.44, fz - 0.065), (dx1, dcy + 0.44, fz), "wood-dark", bevel=0.008)
            add_box(body, (dx0 + 0.05, dcy - 0.37, fz - 0.074), (dx1 - 0.05, dcy + 0.37, fz - 0.055), "fascia")
            for k in range(4):
                ly = dcy + 0.22 - k * 0.14
                add_box(body, (dx0 + 0.09, ly, fz - 0.080), (dx1 - 0.12, ly + 0.025, fz - 0.070), "cream")
        for r_db, col_db, z_off in (
            (0.32, "fascia", 0.125),
            (0.28, "poster-red", 0.132),
            (0.25, "cream", 0.138),
            (0.17, "door", 0.144),
            (0.14, "cream", 0.150),
            (0.055, "door", 0.156),
            (0.026, "poster-red", 0.162),
        ):
            add_extrude_z(
                body,
                fz - z_off,
                fz - z_off + 0.008,
                [(dcx + r_db * math.cos(2 * math.pi * k / 16), dcy + r_db * math.sin(2 * math.pi * k / 16)) for k in range(16)],
                col_db,
            )
        add_box(body, (dcx - 0.24, dcy + 0.54, fz - 0.14), (dcx + 0.24, dcy + 0.60, fz), "brass-warm", bevel=0.006)
        add_box(body, (dcx - 0.18, dcy + 0.50, fz - 0.15), (dcx + 0.18, dcy + 0.55, fz - 0.08), "bulbs")
        for fx_p, col_top, col_mid in (
            (-8.9, "poster-teal", "sign-gold"),
            (-2.95, "poster-red", "sign-gold"),
            (2.95, "door", "brass-warm"),
            (8.9, "poster-violet", "sign-gold"),
        ):
            add_box(body, (fx_p - 0.52, 1.38, fz - 0.05), (fx_p + 0.52, 2.34, fz), "frame", bevel=0.010)
            add_box(body, (fx_p - 0.44, 1.46, fz - 0.058), (fx_p + 0.44, 2.26, fz - 0.038), "cream")
            add_box(body, (fx_p - 0.38, 1.98, fz - 0.064), (fx_p + 0.38, 2.20, fz - 0.052), col_top)
            add_box(body, (fx_p - 0.38, 1.54, fz - 0.064), (fx_p + 0.38, 1.90, fz - 0.052), col_mid)
            add_box(body, (fx_p - 0.22, 1.62, fz - 0.070), (fx_p + 0.22, 1.82, fz - 0.058), "fascia")
        for sx_p in (-7.4, -1.5, 1.5, 7.4):
            add_box(body, (sx_p - 0.06, 1.92, fz - 0.09), (sx_p + 0.06, 2.08, fz - 0.06), "brass-warm", bevel=0.006)
            add_ellipsoid(body, (sx_p, 2.08, fz - 0.15), (0.065, 0.085, 0.065), "bulbs", u_segs=10, v_segs=6)

    def ceiling(self) -> None:
        """The planked dark timber ceiling, moulded wall plate beam, chamfered heavy joists
        running out across the room, carved timber wall corbels, and iron strap brackets."""
        body, wall, top = self.body, self.wall, self.top
        fz = self.room.front
        w_left, w_right = LEFT_X, RIGHT_X
        # Single-sided downward-facing ceiling plane so overhead sun still illuminates the room
        body.plate(
            [(w_left, top, wall), (w_right, top, wall), (w_right, top, fz), (w_left, top, fz)], "ceiling", (0, -1, 0)
        )
        # Ceiling plank seams running parallel to back wall
        z = wall + 0.60
        while z < fz - 0.2:
            body.plate(
                [(w_left, top - 0.004, z), (w_right, top - 0.004, z), (w_right, top - 0.004, z + 0.025), (w_left, top - 0.004, z + 0.025)],
                "ceiling-seam",
                (0, -1, 0),
            )
            z += 0.65

        # Chamfered timber wall-plate cornice beam running along the top of the back wall
        beam_prof = [
            (top, wall - 0.02),
            (top - 0.145, wall - 0.02),
            (top - 0.145, wall + 0.13),
            (top - 0.105, wall + 0.18),
            (top, wall + 0.18),
        ]
        add_extrude_x(body, w_left, w_right, beam_prof, "joists", smooth=False)
        add_extrude_x(
            body,
            w_left,
            w_right,
            [(top - 0.145, wall), (top - 0.185, wall), (top - 0.185, wall + 0.07), (top - 0.145, wall + 0.11)],
            "wood-dark",
        )

        # Heavy chamfered timber ceiling joists + carved wooden wall corbels + iron straps
        joist_w = 0.175
        joist_h = 0.275
        cham = 0.036
        joist_xs = (
            -12.60,
            -10.05,
            -7.35,
            *(self.lens.at(x_px + 8, 40, wall).x for x_px in (145, 470, 792, 1218)),
            7.22,
            10.48,
            12.90,
        )
        for cx in joist_xs:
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
                        u_segs=6,
                        v_segs=4,
                    )

    def _window(
        self,
        x0: float,
        x1: float,
        y_bot: float,
        y_top: float,
        *,
        ivy_left: bool = False,
        candle_right: bool = False,
    ) -> None:
        """One deep-set Victorian pub sash window with brick reveal, moulded timber frame,
        sash mullions & brass latch, bullnose corbelled sill, and optional pub sill props."""
        body, wall = self.body, self.wall
        xm = 0.5 * (x0 + x1)
        ym = 0.5 * (y_top + y_bot)

        casing_t = 0.035
        z_in, z_out = wall - 0.26, wall + 0.015
        add_box(body, (x0, y_top - casing_t, z_in), (x1, y_top, z_out), "window-frame")
        add_box(body, (x0, y_bot, z_in), (x1, y_bot + casing_t, z_out), "window-frame")
        add_box(body, (x0, y_bot, z_in), (x0 + casing_t, y_top, z_out), "window-frame")
        add_box(body, (x1 - casing_t, y_bot, z_in), (x1, y_top, z_out), "window-frame")

        trim_w = 0.042
        for tx0, tx1, ty0, ty1 in (
            (x0 - trim_w, x1 + trim_w, y_top - 0.01, y_top + trim_w * 0.85),
            (x0 - trim_w, x0 + 0.015, y_bot, y_top),
            (x1 - 0.015, x1 + trim_w, y_bot, y_top),
        ):
            add_bevel_rect_z(body, tx0, tx1, ty0, ty1, wall - 0.01, wall + 0.036, 0.008, "window-frame")

        z_sash = wall - 0.14
        bar_w = 0.034
        add_box(body, (x0 + 0.02, y_top - 0.055, z_sash - 0.03), (x1 - 0.02, y_top - 0.015, z_sash + 0.035), "window-frame", bevel=0.006)
        add_box(body, (x0 + 0.02, y_bot + 0.015, z_sash - 0.03), (x1 - 0.02, y_bot + 0.055, z_sash + 0.035), "window-frame", bevel=0.006)
        add_box(body, (xm - bar_w * 0.5, y_bot + 0.02, z_sash - 0.025), (xm + bar_w * 0.5, y_top - 0.02, z_sash + 0.035), "window-frame", bevel=0.006)
        add_box(body, (x0 + 0.02, ym - bar_w * 0.65, z_sash - 0.02), (x1 - 0.02, ym + bar_w * 0.65, z_sash + 0.045), "window-frame", bevel=0.007)
        add_box(body, (xm - 0.024, ym + bar_w * 0.55, z_sash + 0.01), (xm + 0.024, ym + bar_w * 0.55 + 0.028, z_sash + 0.055), "brass", bevel=0.005)
        add_ellipsoid(body, (xm, ym + bar_w * 0.55 + 0.034, z_sash + 0.042), (0.014, 0.014, 0.014), "brass-warm", u_segs=6, v_segs=4)

        sx0, sx1 = x0 - 0.145, x1 + 0.145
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

        if ivy_left:
            px, pz = x0 + 0.11, wall + 0.02
            pot_prof = [
                (sill_top, 0.038),
                (sill_top + 0.075, 0.054),
                (sill_top + 0.078, 0.062),
                (sill_top + 0.098, 0.062),
                (sill_top + 0.098, 0.046),
            ]
            add_lathe(body, px, pz, pot_prof, "brick-warm", sides=10, smooth=True)
            add_ellipsoid(body, (px, sill_top + 0.092, pz), (0.048, 0.018, 0.048), "wood-dark", u_segs=8, v_segs=4)
            for dx, dy, dz, rx, ry, rz, rot in (
                (-0.025, 0.125, 0.015, 0.044, 0.028, 0.036, (10, 15, 25)),
                (0.028, 0.138, -0.010, 0.046, 0.030, 0.036, (-12, -18, -20)),
                (0.000, 0.160, 0.008, 0.040, 0.032, 0.036, (8, 5, 10)),
                (0.040, 0.102, 0.050, 0.036, 0.022, 0.032, (28, 12, -25)),
                (-0.038, 0.100, 0.045, 0.034, 0.020, 0.030, (25, -15, 30)),
                (0.055, 0.058, 0.105, 0.030, 0.022, 0.022, (40, 20, -35)),
                (0.068, 0.012, 0.145, 0.026, 0.024, 0.018, (55, 15, -20)),
            ):
                add_ellipsoid(
                    body,
                    (px + dx, sill_top + dy, pz + dz),
                    (rx, ry, rz),
                    "bottle-green" if dy > 0.07 else "lamp-shade",
                    u_segs=7,
                    v_segs=4,
                    rot_xyz=rot,
                )

        if candle_right:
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
            add_lathe(body, bx, bz, bot_prof, "bottle-green", sides=10, smooth=True)
            wax_prof = [
                (sill_top + 0.190, 0.024),
                (sill_top + 0.205, 0.022),
                (sill_top + 0.215, 0.014),
                (sill_top + 0.275, 0.013),
                (sill_top + 0.282, 0.010),
            ]
            add_lathe(body, bx, bz, wax_prof, "cream", sides=8, smooth=True)
            add_ellipsoid(body, (bx, sill_top + 0.305, bz), (0.011, 0.024, 0.011), "bulbs", u_segs=6, v_segs=4)

    def window(self) -> None:
        """All three Victorian pub windows: the original over the banquette, plus two wider
        street windows in the left wing behind the tall bar tables."""
        y_top, y_bot = self.y(116), self.y(272)
        self._window(self.wx(330), self.wx(454), y_bot, y_top, ivy_left=True, candle_right=True)
        self._window(LEFT_WINDOWS[1][0], LEFT_WINDOWS[1][1], y_bot, y_top, ivy_left=False, candle_right=True)
        self._window(LEFT_WINDOWS[0][0], LEFT_WINDOWS[0][1], y_bot, y_top, ivy_left=True, candle_right=False)

    def outside(self) -> None:
        """The Punland evening through all three windows: multi-layered Victorian rooftops with
        chimneys and warm glowing windows, far dusk towers in the STYLE.md depth ramp, and the
        three-band dusk sky extended across the full left wing so no camera angle sees void."""
        room, lens = self.room, self.lens
        city = room.body()

        # Near-mid street buildings across the road (z = -16, depth-1) visible through centre window
        near_z = -16.0
        for x, y, w, gable_h, wins in (
            (328, 198, 28, 14, ((336, 214), (346, 232))),
            (358, 176, 32, 17, ((366, 192), (378, 192), (368, 218), (380, 236))),
            (395, 222, 20, 10, ((402, 234),)),
            (419, 190, 35, 15, ((427, 206), (439, 206), (431, 230))),
        ):
            room.far(city, lens.box(x, y, w, 300 - y, near_z, 4))
            roof_pts = [(x - 2, y + 1), (x + w * 0.5, y - gable_h), (x + w + 2, y + 1)]
            room.far(city, lens.outline(roof_pts, near_z, 4))
            cx_ch = x + w * 0.74
            room.far(city, lens.box(cx_ch, y - gable_h - 4, 5, gable_h + 6, near_z - 0.5, 1.5))
            for wx_p, wy_p in wins:
                city.hull(lens.box(wx_p, wy_p, 5, 7, near_z + 0.08, 0.1), "window-glow")

        # Extended Victorian street terraces at z = -16 behind the two left-wing windows,
        # matching the exact scale, roof pitch, chimneys and warm window size of the centre window.
        for bx0, bw, bh, gable_h, wins in (
            (-15.5, 0.78, 2.05, 0.24, ((-15.28, 1.68), (-15.02, 1.44))),
            (-14.62, 0.84, 2.28, 0.28, ((-14.40, 1.92), (-14.12, 1.92), (-14.34, 1.56))),
            (-13.68, 0.64, 1.72, 0.18, ((-13.44, 1.40),)),
            (-12.94, 0.88, 2.18, 0.26, ((-12.70, 1.82), (-12.40, 1.82), (-12.56, 1.48))),
            (-11.96, 0.72, 1.96, 0.22, ((-11.72, 1.62), (-11.48, 1.38))),
            (-11.14, 0.86, 2.34, 0.30, ((-10.90, 1.98), (-10.62, 1.98), (-10.86, 1.62), (-10.58, 1.40))),
            (-10.18, 0.62, 1.68, 0.18, ((-9.94, 1.36),)),
            (-9.46, 0.82, 2.14, 0.25, ((-9.22, 1.78), (-8.94, 1.78), (-9.10, 1.42))),
            (-8.54, 0.76, 1.92, 0.22, ((-8.30, 1.58), (-8.06, 1.38))),
            (-7.68, 0.86, 2.26, 0.28, ((-7.44, 1.90), (-7.16, 1.90), (-7.38, 1.54))),
            (-6.72, 0.64, 1.74, 0.20, ((-6.48, 1.42),)),
            (-5.98, 0.76, 2.08, 0.24, ((-5.74, 1.72), (-5.48, 1.46))),
        ):
            room.far(city, [(x, y, z) for x in (bx0, bx0 + bw) for y in (0.4, bh) for z in (near_z - 3.5, near_z)])
            g_pts = [
                (bx0 - 0.04, bh - 0.02, near_z),
                (bx0 + bw * 0.5, bh + gable_h, near_z),
                (bx0 + bw + 0.04, bh - 0.02, near_z),
                (bx0 - 0.04, bh - 0.02, near_z - 3.5),
                (bx0 + bw * 0.5, bh + gable_h, near_z - 3.5),
                (bx0 + bw + 0.04, bh - 0.02, near_z - 3.5),
            ]
            room.far(city, g_pts)
            cx_ch = bx0 + bw * 0.72
            room.far(
                city,
                [(x, y, z) for x in (cx_ch, cx_ch + 0.11) for y in (bh - 0.04, bh + gable_h + 0.10) for z in (near_z - 1.8, near_z - 0.4)],
            )
            for wx_m, wy_m in wins:
                add_box(city, (wx_m, wy_m, near_z + 0.02), (wx_m + 0.095, wy_m + 0.135, near_z + 0.10), "window-glow")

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
        for fx0, fw, fh, spire in (
            (-26.0, 1.15, 3.25, False),
            (-24.2, 1.35, 3.72, True),
            (-22.1, 0.95, 2.55, False),
            (-20.4, 1.40, 3.50, True),
            (-18.2, 1.10, 3.05, False),
            (-16.4, 1.30, 3.65, True),
            (-14.4, 0.95, 2.48, False),
            (-12.8, 1.35, 3.42, True),
        ):
            room.far(city, [(x, y, z) for x in (fx0, fx0 + fw) for y in (-1.0, fh) for z in (far_z - 5.0, far_z)])
            if spire:
                s_pts = [
                    (fx0 + 0.18, fh, far_z),
                    (fx0 + fw * 0.5, fh + 0.62, far_z),
                    (fx0 + fw - 0.18, fh, far_z),
                    (fx0 + 0.18, fh, far_z - 3.5),
                    (fx0 + fw * 0.5, fh + 0.62, far_z - 3.5),
                    (fx0 + fw - 0.18, fh, far_z - 3.5),
                ]
                room.far(city, s_pts)
        city.finish("city")

        # Wide three-band STYLE.md dusk sky gradient behind the city (dusk blue -> haze violet -> clay),
        # keeping the exact horizon bands of the original window across the entire left wing.
        sky = room.body()
        sky_z = -150.0
        for part, top_px, bot_px in (("night", 70, 150), ("haze", 150, 194), ("horizon", 194, 300)):
            y1 = lens.at(640, top_px, sky_z).y
            y0 = lens.at(640, bot_px, sky_z).y
            add_box(sky, (-75.0, y0, sky_z - 1.0), (25.0, y1, sky_z), part)
        sky.finish("sky")

    # --- The hotspots: `hit_door` and `hit_fame`. ------------------------------------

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
        dz_back, dz_front = wall + 0.004, wall + 0.040
        # Left & right stiles, top rail, lock rail & bottom half
        for rx0, rx1, ry0, ry1 in (
            (ix0, gx0, fy_bot, iy_top),
            (gx1, ix1, fy_bot, iy_top),
            (gx0, gx1, gy_top, iy_top),
            (gx0, gx1, fy_bot, gy_bot),
        ):
            add_bevel_rect_z(door, rx0, rx1, ry0, ry1, dz_back, dz_front, 0.006, "door")

        # Bevelled window-pane glazing surround & layered twilight street scene inside the glass
        z_sky = wall + 0.012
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

        leaf = door.finish("door")
        self.room.hotspot("door", leaf)
        self.room.leaf(leaf, ["door"], margin=0.03)

    def kitchen_door(self) -> None:
        """The kitchen door (`hit_kitchen`) at the end of the bar, right of the back bar's mirror:
        a cream swing door with a round porthole showing the kitchen's warm light, a brass push
        plate and kick plate, in a dark oak frame, and a brass KITCHEN plaque over it. The bar
        counter hides its lower part, as in any pub: the cat goes through behind the bar."""
        room, lens, wall = self.room, self.lens, self.wall
        door = room.body()
        x0, x1 = self.wx(1120), self.wx(1120) + 1.0
        high = 2.15
        # Dark oak frame: jambs and head, proud of the brick.
        add_bevel_rect_z(door, x0 - 0.10, x0, 0.0, high + 0.10, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        add_bevel_rect_z(door, x1, x1 + 0.10, 0.0, high + 0.10, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        add_bevel_rect_z(door, x0 - 0.10, x1 + 0.10, high, high + 0.10, wall - 0.01, wall + 0.09, 0.012, "door-frame")
        # The kitchen's light round the door's edges, then the leaf.
        add_box(door, (x0, 0.0, wall - 0.005), (x1, high, wall + 0.01), "window-glow")
        add_bevel_rect_z(door, x0 + 0.02, x1 - 0.02, 0.02, high - 0.02, wall + 0.02, wall + 0.06, 0.008, "kitchen-door")
        # Two raised panels on the leaf, under and over the porthole.
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 0.22, 1.05, wall + 0.06, wall + 0.075, 0.008, "kitchen-door-panel")
        add_bevel_rect_z(door, x0 + 0.14, x1 - 0.14, 1.88, high - 0.12, wall + 0.06, wall + 0.075, 0.008, "kitchen-door-panel")
        # The porthole: a brass ring round a pane of warm kitchen light, with a glint.
        cx, cy = 0.5 * (x0 + x1), 1.48
        ring = [
            (cx + r * math.cos(2 * math.pi * k / 20), cy + r * math.sin(2 * math.pi * k / 20))
            for r in (0.2,)
            for k in range(20)
        ]
        add_extrude_z(door, wall + 0.06, wall + 0.085, ring, "brass-warm")
        pane = [(cx + 0.165 * math.cos(2 * math.pi * k / 20), cy + 0.165 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
        add_extrude_z(door, wall + 0.06, wall + 0.09, pane, "window-glow")
        add_extrude_z(
            door,
            wall + 0.09,
            wall + 0.093,
            [(cx - 0.11, cy + 0.02), (cx - 0.07, cy + 0.02), (cx + 0.02, cy + 0.12), (cx - 0.02, cy + 0.12)],
            "cream",
        )
        # Brass push plate and kick plate.
        add_bevel_rect_z(door, x0 + 0.12, x0 + 0.24, 1.0, 1.32, wall + 0.06, wall + 0.072, 0.004, "brass")
        add_bevel_rect_z(door, x0 + 0.06, x1 - 0.06, 0.03, 0.2, wall + 0.06, wall + 0.07, 0.004, "brass-warm")
        # A brass plaque over the door, KITCHEN in the sign face.
        py0, py1 = high + 0.16, high + 0.44
        add_bevel_rect_z(door, cx - 0.36, cx + 0.36, py0, py1, wall - 0.005, wall + 0.04, 0.01, "wood-dark")
        add_bevel_rect_z(door, cx - 0.32, cx + 0.32, py0 + 0.04, py1 - 0.04, wall + 0.03, wall + 0.05, 0.006, "fascia")
        plaque = room.sign("kitchen-sign", "KITCHEN", "sign-gold", 0.15, (cx, 0.5 * (py0 + py1), wall + 0.052), spacing=1.2)
        leaf = door.finish("kitchen-door")
        room.hotspot("kitchen", leaf, plaque)
        room.leaf(leaf, ["kitchen-door"], beyond="window-glow")

    def stairs_to_holding_pen(self) -> None:
        """The interior basement stairwell (`hit_stairs`, `spawn_stairs`) down to The Holding Pen,
        set into the back wall just past the right end of the bar: moulded oak archway, descending
        chamfered oak/stone steps with brass nosing into warm basement light, wrought-iron safety
        balustrade, brass wall handrail, and a bottle-green & gold 'THE HOLDING PEN' signboard."""
        room, wall = self.room, self.wall
        stairs = room.body()
        x0, x1 = STAIRS_X0, STAIRS_X1
        cx = 0.5 * (x0 + x1)
        arch_top = 2.48
        recess = 1.65

        # Enclosed brick stairwell shaft behind the back wall so no sky leaks in from any angle
        z_back = wall - recess
        add_box(stairs, (x0 - 0.16, -1.25, z_back - 0.14), (x0, arch_top + 0.14, wall), "brick-dark")
        add_box(stairs, (x1, -1.25, z_back - 0.14), (x1 + 0.16, arch_top + 0.14, wall), "brick-dark")
        add_box(stairs, (x0 - 0.16, arch_top, z_back - 0.14), (x1 + 0.16, arch_top + 0.16, wall), "wood-dark")
        # Solid dark-brick far stairwell wall with a recessed, oak-framed basement portal leading
        # into The Holding Pen's warm amber venue light below.
        add_box(stairs, (x0, -1.25, z_back - 0.24), (x1, arch_top + 0.04, z_back), "brick-dark")
        # Subtle mortar/timber dado rails sloping down both inner side walls to visually cue the descent
        for sx_d, dx_in in ((x0 + 0.015, 0.025), (x1 - 0.015, -0.025)):
            add_tube(
                stairs,
                [(sx_d + dx_in * 0.5, 1.08, wall - 0.04), (sx_d + dx_in * 0.5, 0.10, z_back + 0.06)],
                0.022,
                "rail",
                sides=6,
            )
        # Framed basement doorway at the bottom of the stairs (warm recessed amber glow inside oak jambs)
        bx0, bx1, by_top = x0 + 0.18, x1 - 0.18, 0.88
        add_bevel_rect_z(stairs, bx0 - 0.07, bx0 + 0.01, -1.20, by_top + 0.08, z_back - 0.02, z_back + 0.06, 0.008, "door-frame")
        add_bevel_rect_z(stairs, bx1 - 0.01, bx1 + 0.07, -1.20, by_top + 0.08, z_back - 0.02, z_back + 0.06, 0.008, "door-frame")
        add_bevel_rect_z(stairs, bx0 - 0.09, bx1 + 0.09, by_top - 0.01, by_top + 0.10, z_back - 0.02, z_back + 0.07, 0.010, "door-frame")
        # Warm glowing Holding Pen basement interior behind the lower doorway frame
        add_box(stairs, (bx0, -1.20, z_back - 0.02), (bx1, by_top, z_back + 0.025), "window-glow")
        # Dark basement venue ceiling shadow & framed gig poster on the stairwell wall above
        add_box(stairs, (bx0 + 0.01, by_top - 0.18, z_back + 0.022), (bx1 - 0.01, by_top, z_back + 0.032), "brass-warm")
        # Vintage crimson-and-gold basement gig poster pinned above the lower doorway
        add_bevel_rect_z(stairs, cx - 0.24, cx + 0.24, 1.08, 1.66, z_back - 0.005, z_back + 0.028, 0.006, "frame")
        add_box(stairs, (cx - 0.20, 1.12, z_back + 0.020), (cx + 0.20, 1.62, z_back + 0.034), "photo")
        add_box(stairs, (cx - 0.17, 1.42, z_back + 0.030), (cx + 0.17, 1.58, z_back + 0.038), "poster-red")
        add_box(stairs, (cx - 0.17, 1.16, z_back + 0.030), (cx + 0.17, 1.34, z_back + 0.038), "poster-teal")
        # Glowing brass bulkhead light strip high on the stairwell's far brick wall
        add_box(stairs, (cx - 0.24, 1.88, z_back - 0.02), (cx + 0.24, 2.04, z_back + 0.06), "brass-warm", bevel=0.008)
        add_box(stairs, (cx - 0.18, 1.91, z_back + 0.03), (cx + 0.18, 2.01, z_back + 0.09), "bulbs")

        # Brass threshold plate at floor level + six descending basement steps with brass nosings
        add_box(stairs, (x0 + 0.01, 0.0, wall - 0.02), (x1 - 0.01, 0.010, wall + 0.05), "brass-warm")
        step_n = 6
        step_d = recess / step_n
        step_h = 0.185
        for k in range(step_n):
            sz_front = wall - k * step_d
            sz_back = sz_front - step_d - 0.02
            sy_top = -k * step_h
            add_box(stairs, (x0, sy_top - step_h - 0.04, sz_back), (x1, sy_top, sz_front), "boards-alt")
            add_box(stairs, (x0 + 0.02, sy_top - 0.014, sz_front - 0.035), (x1 - 0.02, sy_top + 0.004, sz_front + 0.004), "brass-warm")

        # Moulded dark-oak Victorian archway jambs and stepped pediment lintel on the back wall
        add_bevel_rect_z(stairs, x0 - 0.12, x0 + 0.02, 0.0, arch_top + 0.12, wall - 0.02, wall + 0.085, 0.012, "door-frame")
        add_bevel_rect_z(stairs, x1 - 0.02, x1 + 0.12, 0.0, arch_top + 0.12, wall - 0.02, wall + 0.085, 0.012, "door-frame")
        add_bevel_rect_z(stairs, x0 - 0.12, x1 + 0.12, arch_top - 0.02, arch_top + 0.14, wall - 0.02, wall + 0.092, 0.012, "door-frame")
        cornice = [
            (arch_top + 0.10, wall),
            (arch_top + 0.10, wall + 0.095),
            (arch_top + 0.15, wall + 0.135),
            (arch_top + 0.19, wall + 0.140),
            (arch_top + 0.19, wall),
        ]
        add_extrude_x(stairs, x0 - 0.16, x1 + 0.16, cornice, "wood-dark")

        # Descending brass wall handrail along the inner left brick wall of the stairwell
        add_tube(
            stairs,
            [(x0 + 0.07, 0.96, wall + 0.04), (x0 + 0.07, 0.92, wall - 0.10), (x0 + 0.07, -0.04, z_back + 0.16)],
            0.016,
            "brass",
            sides=8,
        )

        # Wrought-iron safety balustrade & turned oak newel post guarding the right side of the stairs
        rx = x1 + 0.06
        rz_end = wall + 0.44
        add_box(stairs, (rx - 0.045, 0.0, rz_end - 0.045), (rx + 0.045, 0.96, rz_end + 0.045), "wood-dark", bevel=0.010)
        add_ellipsoid(stairs, (rx, 1.02, rz_end), (0.048, 0.052, 0.048), "brass", u_segs=8, v_segs=5)
        add_tube(stairs, [(rx, 0.90, wall + 0.04), (rx, 0.90, rz_end)], 0.020, "brass", sides=8)
        add_tube(stairs, [(rx, 0.12, wall + 0.04), (rx, 0.12, rz_end)], 0.012, "iron", sides=6)
        for k in range(3):
            bz = wall + 0.11 + k * 0.11
            add_tube(stairs, [(rx, 0.12, bz), (rx, 0.89, bz)], 0.010, "iron", sides=6)

        # Bottle-green & gold 'THE HOLDING PEN' signboard crowning the stairwell archway
        sy0, sy1 = arch_top + 0.22, arch_top + 0.56
        add_bevel_rect_z(stairs, cx - 0.68, cx + 0.68, sy0, sy1, wall - 0.01, wall + 0.052, 0.010, "wood-dark")
        add_bevel_rect_z(stairs, cx - 0.63, cx + 0.63, sy0 + 0.04, sy1 - 0.04, wall + 0.036, wall + 0.062, 0.006, "fascia")
        sign_main = room.sign("stairs-sign", "THE HOLDING PEN", "sign-gold", 0.125, (cx, 0.5 * (sy0 + sy1) + 0.042, wall + 0.065), spacing=1.15)
        sign_sub = room.sign("stairs-sub", "LIVE MUSIC BELOW", "cream", 0.062, (cx, 0.5 * (sy0 + sy1) - 0.065, wall + 0.065), spacing=1.2)

        room.hotspot("stairs", stairs.finish("stairs"), sign_main, sign_sub, strict=False)
        room.spawn("stairs", (cx, 0.0, wall), (0.0, 0.0, -1.0))

    # --- The pub floor: banquettes, tables and stools (no stage: the first show is downstairs). --

    def furniture(self) -> None:
        """The pub's seating, where the stage stood: two green leather Chesterfield banquettes
        against the back wall, under the window and under the Wall of Fame, each with a round
        cast-iron pub table in front (live drinks are placed on its `place_*` nodes), and a
        third table with two stools out on the boards at the front left, which the content's
        walkable floor dents round. Everything but that front table stands behind the walk line
        (the floor's back edge, z = -1.92)."""
        wall = self.wall
        seats = self.room.body()
        # The banquettes: under the window and clock, and under the Wall of Fame.
        places = 0
        for x0, x1 in ((self.wx(262), self.wx(476)), (self.wx(500), self.wx(694))):
            self._banquette(seats, x0, x1, wall + 0.04)
            tx, tz = (x0 + x1) / 2, wall + 1.0
            self._table(seats, tx, tz, 0.34, 0.56)
            # A place on each cushion, at the front edge of its top, and a table place in front of it.
            for u, dx in ((0.27, -0.16), (0.73, 0.16)):
                places += 1
                self.room.seat(f"banquette-{places}", (x0 + u * (x1 - x0), 0.46, wall + 0.04 + 0.695), kind="banquette")
                self.room.place_node(f"banquette-{places}", (tx + dx, 0.56, tz - 0.15), facing=0)
        # Out on the boards, in front of the walk line's left: a table and two stools.
        cx, cz = FRONT_TABLE
        self._table(seats, cx, cz, 0.34, 0.74)
        for n, dx, pdx, pdz in ((1, -0.52, -0.17, 0.04), (2, 0.52, 0.17, -0.11)):
            self._stool(seats, cx + dx, cz + 0.04)
            # Facing the table: the stool's edge toward it, at the top of its cushion.
            side = -1 if dx > 0 else 1
            self.room.seat(f"stool-{n}", (cx + dx + side * 0.12, 0.5, cz + 0.04), facing=90 * side, kind="stool")
            self.room.place_node(f"stool-{n}", (cx + pdx, 0.74, cz + pdz), facing=90 * side)
        # Two more stools at each banquette's table, on the room's side of it, turned to it
        # (stool-3 to stool-6), all behind the walk line.
        n = 2
        for x0, x1 in ((self.wx(262), self.wx(476)), (self.wx(500), self.wx(694))):
            tx, tz = (x0 + x1) / 2, wall + 1.0
            for turn in (-TABLE_STOOL_TURN, TABLE_STOOL_TURN):
                n += 1
                a = math.radians(turn)
                sx, sz = tx + TABLE_STOOL_REACH * math.sin(a), tz + TABLE_STOOL_REACH * math.cos(a)
                self._stool(seats, sx, sz)
                # Facing the table's middle: the cushion's edge toward it.
                self.room.seat(
                    f"stool-{n}", (sx - 0.12 * math.sin(a), 0.5, sz - 0.12 * math.cos(a)), facing=turn + 180, kind="stool"
                )
                self.room.place_node(
                    f"stool-{n}", (tx + 0.21 * math.sin(a), 0.56, tz + 0.21 * math.cos(a)), facing=turn + 180
                )
        self.room.hotspot("banquette", seats.finish("furniture"), strict=False)

    # --- Expanded pub seating zones: curved booth, window high tables, round bistro tables, ------
    # --- long communal bench table, and fireside lounge with wingback armchairs (#672). ----------

    def extra_furniture(self) -> None:
        """All five varied seating zones across the expanded left and right wings of the pub,
        each registering its `seat_<table>_<n>` and `place_<table>_<n>` nodes."""
        body = self.body
        self._corner_booth(body)
        self._high_window_tables(body)
        self._round_bistro_tables(body)
        self._long_communal_table(body)
        self._fireside_lounge(body)

    def _corner_booth(self, body: Body) -> None:
        """Far-left curved wrap-around corner booth (`booth`, 4 seats + 4 table places): dark-oak
        panelled outer shell, cognac-tan plush curved seat & fluted high backrest hugging the left
        and back walls, with an oval dark-oak twin-pedestal booth table nestled inside."""
        # Spine along the front edge of the curved bench (glTF x, z) + inward normal toward table.
        arc_cx, arc_cz, arc_r = -12.22, -2.55, 0.60
        spine: list[tuple[float, float, float, float]] = [
            (-12.82, -1.78, 1.0, 0.0),
            (-12.82, -2.18, 1.0, 0.0),
        ]
        arc_steps = 6
        for k in range(arc_steps + 1):
            ang = math.pi - (math.pi / 2) * (k / arc_steps)  # 180 deg -> 90 deg
            px = arc_cx + arc_r * math.cos(ang)
            pz = arc_cz - arc_r * math.sin(ang)
            nx = -math.cos(ang)
            nz = math.sin(ang)
            spine.append((px, pz, nx, nz))
        spine.extend([
            (-11.55, -3.15, 0.0, 1.0),
            (-10.88, -3.15, 0.0, 1.0),
            (-10.28, -3.15, 0.0, 1.0),
        ])

        def booth_strip(y0: float, y1: float, d_inner: float, d_outer: float, part: str, *, smooth: bool = False) -> None:
            rings = []
            for px, pz, nx, nz in spine:
                ix, iz = px - nx * d_inner, pz - nz * d_inner
                ox, oz = px - nx * d_outer, pz - nz * d_outer
                rings.append([(ix, y0, iz), (ox, y0, oz), (ox, y1, oz), (ix, y1, iz)])
            add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth, flat_caps=True)

        # Dark-oak recessed plinth base, seat carcass, plush cognac seat cushion, tall fluted back & oak cap rail
        booth_strip(0.0, 0.11, 0.06, 0.60, "wood-dark")
        booth_strip(0.11, 0.38, 0.02, 0.62, "wood-mid")
        booth_strip(0.38, 0.46, -0.01, 0.45, "wood-warm", smooth=True)
        booth_strip(0.42, 1.04, 0.42, 0.56, "wood-warm", smooth=True)
        booth_strip(0.38, 1.08, 0.55, 0.64, "wood-dark")
        booth_strip(1.04, 1.11, 0.40, 0.65, "rail", smooth=True)

        # Decorative dark corner spandrel shelf filling the triangular void behind the curved bend
        add_box(body, (LEFT_X, 0.0, self.wall), (-12.70, 1.06, -3.12), "wood-dark")
        add_box(body, (LEFT_X, 1.06, self.wall), (-12.66, 1.11, -3.08), "rail", bevel=0.010)

        # Vertical channel-tuft ribs + brass stud accents along the curved booth backrest
        for idx in range(1, len(spine) - 1):
            px, pz, nx, nz = spine[idx]
            rx, rz = px - nx * 0.415, pz - nz * 0.415
            add_tube(body, [(rx, 0.48, rz), (rx, 1.00, rz)], 0.011, "wood-mid", sides=6)
            add_ellipsoid(body, (rx + nx * 0.012, 0.94, rz + nz * 0.012), (0.012, 0.012, 0.012), "brass", u_segs=6, v_segs=4)

        # Carved wooden end cheek panels capping both ends of the curved booth
        add_box(body, (-13.45, 0.0, -1.78), (-12.80, 0.72, -1.70), "wood-dark", bevel=0.012)
        add_box(body, (-10.28, 0.0, -3.82), (-10.20, 0.72, -3.13), "wood-dark", bevel=0.012)

        # Oval dark-oak twin-pedestal booth table nestled inside the curve
        tcx, tcz = -11.52, -2.44
        rx, rz, th = 0.88, 0.44, 0.74
        for dx_leg in (-0.42, 0.42):
            add_lathe(
                body,
                tcx + dx_leg,
                tcz,
                [(0.0, 0.22), (0.03, 0.20), (0.07, 0.075), (th - 0.08, 0.048), (th - 0.04, 0.11)],
                "iron",
                sides=12,
            )
        add_tube(body, [(tcx - 0.42, 0.20, tcz), (tcx + 0.42, 0.20, tcz)], 0.016, "brass-warm", sides=8)
        # Moulded oval tabletop (dark bevelled rim + warm oak top)
        add_lathe(body, tcx, tcz, [(th - 0.042, rx - 0.02), (th - 0.018, rx)], "wood-dark", sides=22, scale_z=rz / rx)
        add_lathe(body, tcx, tcz, [(th - 0.018, rx), (th, rx - 0.012)], "bar-top", sides=22, scale_z=rz / rx)

        # Four booth seats (`seat_booth_1..4`) and matching tabletop places (`place_booth_1..4`)
        booth_spots = (
            (1, (-12.80, 0.46, -2.26), 84.0, (-12.14, th, -2.32)),
            (2, (-12.60, 0.46, -2.96), 44.0, (-11.96, th, -2.66)),
            (3, (-11.68, 0.46, -3.14), 6.0, (-11.58, th, -2.72)),
            (4, (-10.84, 0.46, -3.14), -10.0, (-10.98, th, -2.68)),
        )
        for n, seat_pt, yaw, place_pt in booth_spots:
            self.room.seat(f"booth_{n}", seat_pt, facing=yaw, kind="banquette")
            self.room.place_node(f"booth_{n}", place_pt, facing=yaw)

    def _high_stool(self, body: Body, cx: float, cz: float, yaw_deg: float) -> None:
        """A tall pub bar stool with a curved wooden backrest hoop & bottle-green leather cushion,
        distinct from the backless red counter stools along the bar."""
        seat = 0.70
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            top_p = _rot_y(cx, cz, yaw_deg, 0.11 * math.cos(a), seat - 0.04, 0.11 * math.sin(a))
            foot_p = _rot_y(cx, cz, yaw_deg, 0.16 * math.cos(a), 0.0, 0.16 * math.sin(a))
            add_tube(body, [foot_p, top_p], 0.016, "wood-dark", sides=6, smooth=False)
        add_lathe(body, cx, cz, [(0.26, 0.142), (0.285, 0.142)], "brass", sides=14, cap_bottom=False, cap_top=False)
        add_lathe(body, cx, cz, [(seat - 0.045, 0.14), (seat - 0.02, 0.168)], "wood-dark", sides=14)
        add_lathe(body, cx, cz, [(seat - 0.02, 0.168), (seat + 0.032, 0.16), (seat + 0.046, 0.11), (seat + 0.05, 0.0)], "leather-light", sides=14)
        # Low curved bentwood backrest hoop behind the stool (-Z local)
        hoop = [
            _rot_y(cx, cz, yaw_deg, -0.14, seat - 0.01, -0.12),
            _rot_y(cx, cz, yaw_deg, -0.16, seat + 0.16, -0.16),
            _rot_y(cx, cz, yaw_deg, -0.11, seat + 0.25, -0.19),
            _rot_y(cx, cz, yaw_deg, 0.0, seat + 0.27, -0.20),
            _rot_y(cx, cz, yaw_deg, 0.11, seat + 0.25, -0.19),
            _rot_y(cx, cz, yaw_deg, 0.16, seat + 0.16, -0.16),
            _rot_y(cx, cz, yaw_deg, 0.14, seat - 0.01, -0.12),
        ]
        add_tube(body, hoop, 0.015, "wood-mid", sides=6, smooth=True)
        for lx in (-0.06, 0.06):
            add_tube(
                body,
                [_rot_y(cx, cz, yaw_deg, lx, seat, -0.16), _rot_y(cx, cz, yaw_deg, lx, seat + 0.25, -0.195)],
                0.009,
                "wood-mid",
                sides=5,
            )

    def _high_window_tables(self, body: Body) -> None:
        """Two tall Victorian poseur pub tables (`high1`, `high2`) standing in front of the two
        left-wing street windows, each with a brass footring and two tall backrest bar stools."""
        height, radius = 1.02, 0.36
        for name, cx, cz in (("high1", -6.25, -2.95), ("high2", -8.45, -2.95)):
            # Cast-iron & turned dark-oak tall pedestal with brass footring
            add_lathe(
                body,
                cx,
                cz,
                [
                    (0.0, 0.27),
                    (0.035, 0.25),
                    (0.08, 0.10),
                    (0.14, 0.058),
                    (0.45, 0.068),
                    (0.68, 0.052),
                    (height - 0.08, 0.048),
                    (height - 0.04, 0.12),
                ],
                "iron",
                sides=14,
            )
            add_lathe(body, cx, cz, [(0.24, 0.22), (0.265, 0.22)], "brass", sides=16, cap_bottom=False, cap_top=False)
            for k in range(3):
                a = 2 * math.pi * k / 3
                add_tube(body, [(cx, 0.252, cz), (cx + 0.22 * math.cos(a), 0.252, cz + 0.22 * math.sin(a))], 0.010, "brass-warm", sides=5)
            # Chamfered oak top with gleaming brass edge trim
            add_lathe(body, cx, cz, [(height - 0.045, radius - 0.015), (height - 0.022, radius + 0.004)], "wood-dark", sides=20)
            add_lathe(body, cx, cz, [(height - 0.024, radius + 0.006), (height - 0.012, radius + 0.006)], "brass-warm", sides=20, cap_bottom=False, cap_top=False)
            add_lathe(body, cx, cz, [(height - 0.016, radius), (height, radius - 0.010)], "bar-top", sides=20)

            for n, dx, yaw in ((1, -0.58, 78.0), (2, 0.58, -78.0)):
                sx, sz = cx + dx, cz + 0.03
                self._high_stool(body, sx, sz, yaw)
                rad = math.radians(yaw)
                self.room.seat(f"{name}_{n}", (sx + 0.13 * math.sin(rad), 0.74, sz + 0.13 * math.cos(rad)), facing=yaw, kind="stool")
                self.room.place_node(f"{name}_{n}", (cx + (0.19 if dx > 0 else -0.19), height, cz + 0.01), facing=yaw)

    def _pub_chair(self, body: Body, cx: float, cz: float, yaw_deg: float) -> None:
        """A carved Victorian bentwood / spindle-back pub café chair: splayed tapered oak legs,
        H-stretcher, contoured wooden seat with green leather pad, and arched spindle backrest."""
        seat = 0.45
        for lx, lz in ((-0.17, -0.16), (0.17, -0.16), (-0.17, 0.16), (0.17, 0.16)):
            foot = _rot_y(cx, cz, yaw_deg, lx * 1.15, 0.0, lz * 1.15)
            top_l = _rot_y(cx, cz, yaw_deg, lx, seat - 0.03, lz)
            add_tube(body, [foot, top_l], 0.016, "wood-mid", sides=6, smooth=False)
        # Side & cross stretcher rails
        for sx in (-0.18, 0.18):
            add_tube(
                body,
                [_rot_y(cx, cz, yaw_deg, sx, 0.17, -0.16), _rot_y(cx, cz, yaw_deg, sx, 0.17, 0.16)],
                0.010,
                "wood-dark",
                sides=5,
            )
        add_tube(
            body,
            [_rot_y(cx, cz, yaw_deg, -0.18, 0.17, 0.0), _rot_y(cx, cz, yaw_deg, 0.18, 0.17, 0.0)],
            0.010,
            "wood-dark",
            sides=5,
        )
        # Rounded oak seat frame + slim bottle-green seat cushion
        add_oriented_box(body, cx, cz, yaw_deg, (-0.20, seat - 0.04, -0.19), (0.20, seat - 0.005, 0.19), "wood-mid", bevel=0.012)
        add_oriented_box(body, cx, cz, yaw_deg, (-0.17, seat - 0.008, -0.16), (0.17, seat + 0.018, 0.16), "leather", bevel=0.010)
        # Gracefully arched bentwood backrest hoop (-Z local) + 3 vertical spindles
        back_hoop = [
            _rot_y(cx, cz, yaw_deg, -0.17, seat - 0.01, -0.16),
            _rot_y(cx, cz, yaw_deg, -0.18, seat + 0.24, -0.20),
            _rot_y(cx, cz, yaw_deg, -0.13, seat + 0.40, -0.22),
            _rot_y(cx, cz, yaw_deg, 0.0, seat + 0.44, -0.23),
            _rot_y(cx, cz, yaw_deg, 0.13, seat + 0.40, -0.22),
            _rot_y(cx, cz, yaw_deg, 0.18, seat + 0.24, -0.20),
            _rot_y(cx, cz, yaw_deg, 0.17, seat - 0.01, -0.16),
        ]
        add_tube(body, back_hoop, 0.016, "wood-mid", sides=6, smooth=True)
        for lx in (-0.085, 0.0, 0.085):
            top_y = seat + (0.43 if lx == 0.0 else 0.39)
            add_tube(
                body,
                [_rot_y(cx, cz, yaw_deg, lx, seat, -0.17), _rot_y(cx, cz, yaw_deg, lx, top_y, -0.22)],
                0.009,
                "wood-warm",
                sides=5,
            )

    def _round_bistro_tables(self, body: Body) -> None:
        """Two intimate small round two-seat café/bistro tables (`round1` in left foreground,
        `round2` in right foreground), each with a scrolled cast-iron tripod base, oak top,
        and two carved Victorian bentwood pub chairs."""
        height, radius = 0.74, 0.37
        for name, cx, cz in (("round1", -6.80, -0.52), ("round2", 7.95, -0.52)):
            # Three arched scrolled cast-iron feet + central fluted column with brass collar
            for k in range(3):
                a = math.pi / 6 + 2 * math.pi * k / 3
                leg = [
                    (cx + 0.27 * math.cos(a), 0.015, cz + 0.27 * math.sin(a)),
                    (cx + 0.20 * math.cos(a), 0.08, cz + 0.20 * math.sin(a)),
                    (cx + 0.09 * math.cos(a), 0.14, cz + 0.09 * math.sin(a)),
                    (cx + 0.04 * math.cos(a), 0.20, cz + 0.04 * math.sin(a)),
                ]
                add_tube(body, leg, 0.018, "iron", sides=6)
            add_lathe(
                body,
                cx,
                cz,
                [(0.12, 0.055), (0.24, 0.045), (height - 0.12, 0.038), (height - 0.04, 0.10)],
                "iron",
                sides=12,
            )
            add_lathe(body, cx, cz, [(0.36, 0.052), (0.40, 0.052)], "brass-warm", sides=12)
            # Round oak tabletop with dark bevelled skirt
            add_lathe(body, cx, cz, [(height - 0.04, radius - 0.018), (height - 0.018, radius)], "wood-dark", sides=20)
            add_lathe(body, cx, cz, [(height - 0.018, radius), (height, radius - 0.010)], "bar-top", sides=20)

            for n, dx, yaw in ((1, -0.58, 84.0), (2, 0.58, -84.0)):
                sx, sz = cx + dx, cz
                self._pub_chair(body, sx, sz, yaw)
                rad = math.radians(yaw)
                self.room.seat(f"{name}_{n}", (sx + 0.16 * math.sin(rad), 0.46, sz + 0.16 * math.cos(rad)), facing=yaw, kind="chair")
                self.room.place_node(f"{name}_{n}", (cx + (0.18 if dx > 0 else -0.18), height, cz + 0.01), facing=yaw)

    def _long_communal_table(self, body: Body) -> None:
        """A chunky Victorian oak communal refectory/trestle table (`long`, 6 seats + 6 places)
        in the mid-right dining hall, flanked by two long oak trestle benches."""
        cx, cz = 8.85, -2.65
        length, depth, height = 2.40, 0.88, 0.75
        x0, x1 = cx - length * 0.5, cx + length * 0.5
        z0, z1 = cz - depth * 0.5, cz + depth * 0.5

        # Three thick bevelled oak planks forming the communal tabletop + recessed apron frame
        plank_d = (depth - 0.024) / 3.0
        for k in range(3):
            pz0 = z0 + k * (plank_d + 0.012)
            pz1 = pz0 + plank_d
            add_box(body, (x0, height - 0.048, pz0), (x1, height, pz1), "bar-top" if k != 1 else "wood-warm", bevel=0.010)
        add_box(body, (x0 + 0.06, height - 0.11, z0 + 0.06), (x1 - 0.06, height - 0.044, z1 - 0.06), "wood-dark")

        # Heavy sculpted oak A-frame trestle legs at each end + pegged central stretcher beam
        for lx in (x0 + 0.30, x1 - 0.30):
            # Bottom foot runner beam
            add_box(body, (lx - 0.055, 0.0, z0 + 0.05), (lx + 0.055, 0.085, z1 - 0.05), "wood-dark", bevel=0.012)
            # Twin angled trestle uprights
            for dz_l in (-0.28, 0.28):
                add_tube(body, [(lx, 0.07, cz + dz_l * 1.15), (lx, height - 0.08, cz + dz_l * 0.85)], 0.044, "wood-mid", sides=6)
            # Upper cross trestle bar
            add_box(body, (lx - 0.05, height - 0.14, z0 + 0.07), (lx + 0.05, height - 0.05, z1 - 0.07), "wood-dark", bevel=0.008)
        # Pegged central oak stretcher running through both trestles
        add_box(body, (x0 + 0.14, 0.20, cz - 0.045), (x1 - 0.14, 0.29, cz + 0.045), "wood-dark", bevel=0.010)
        for px in (x0 + 0.18, x1 - 0.18):
            add_box(body, (px - 0.016, 0.16, cz - 0.025), (px + 0.016, 0.33, cz + 0.025), "brass-warm")

        # Two long matching oak pub benches along the back (z=-3.36) and front (z=-1.94)
        b_len, b_d, b_h = 2.20, 0.34, 0.46
        bx0, bx1 = cx - b_len * 0.5, cx + b_len * 0.5
        for bz in (cz - 0.71, cz + 0.71):
            add_box(body, (bx0, b_h - 0.042, bz - b_d * 0.5), (bx1, b_h, bz + b_d * 0.5), "wood-warm", bevel=0.010)
            add_box(body, (bx0 + 0.08, b_h - 0.09, bz - b_d * 0.32), (bx1 - 0.08, b_h - 0.04, bz + b_d * 0.32), "wood-dark")
            for lx in (bx0 + 0.26, bx1 - 0.26):
                add_box(body, (lx - 0.036, 0.0, bz - b_d * 0.46), (lx + 0.036, 0.055, bz + b_d * 0.46), "wood-dark", bevel=0.008)
                for dz_b in (-0.11, 0.11):
                    add_tube(body, [(lx, 0.04, bz + dz_b * 1.1), (lx, b_h - 0.06, bz + dz_b * 0.85)], 0.024, "wood-mid", sides=6)
            add_box(body, (bx0 + 0.20, 0.14, bz - 0.024), (bx1 - 0.20, 0.19, bz + 0.024), "wood-dark")

        # Six seats (`seat_long_1..3` on back bench facing +Z, `seat_long_4..6` on front bench facing -Z)
        xs = (cx - 0.70, cx, cx + 0.70)
        for idx, sx in enumerate(xs, start=1):
            self.room.seat(f"long_{idx}", (sx, b_h, cz - 0.71 + b_d * 0.5), facing=0.0, kind="bench")
            self.room.place_node(f"long_{idx}", (sx, height, cz - 0.22), facing=0.0)
        for idx, sx in enumerate(xs, start=4):
            self.room.seat(f"long_{idx}", (sx, b_h, cz + 0.71 - b_d * 0.5), facing=180.0, kind="bench")
            self.room.place_node(f"long_{idx}", (sx, height, cz + 0.22), facing=180.0)

    def _wingback_armchair(self, body: Body, cx: float, cz: float, yaw_deg: float) -> None:
        """A plush oxblood/crimson Chesterfield wingback armchair (`kind='chair'`): turned dark-oak
        feet, deep seat cushion, scrolled arms with brass stud trim, and high winged headrest."""
        seat = 0.45
        # Four turned oak cabriole/bun feet
        for lx, lz in ((-0.28, -0.26), (0.28, -0.26), (-0.28, 0.24), (0.28, 0.24)):
            fx, _, fz = _rot_y(cx, cz, yaw_deg, lx, 0.0, lz)
            add_lathe(body, fx, fz, [(0.0, 0.026), (0.04, 0.036), (0.11, 0.030)], "wood-dark", sides=8)
        # Upholstered seat base & plush front seat cushion
        add_oriented_box(body, cx, cz, yaw_deg, (-0.36, 0.10, -0.34), (0.36, seat - 0.06, 0.30), "brick-dark", bevel=0.024)
        add_oriented_box(body, cx, cz, yaw_deg, (-0.26, seat - 0.07, -0.20), (0.26, seat + 0.025, 0.31), "tap-red", bevel=0.028)
        # Tall tufted backrest (-Z local) + rounded headrest crest
        add_oriented_box(body, cx, cz, yaw_deg, (-0.34, seat - 0.06, -0.36), (0.34, 1.06, -0.18), "brick-dark", bevel=0.032)
        add_oriented_box(body, cx, cz, yaw_deg, (-0.28, seat + 0.04, -0.22), (0.28, 1.00, -0.14), "tap-red", bevel=0.024)
        # Sculpted side wings flanking the headrest
        for side in (-1, 1):
            wx0, wx1 = (0.26, 0.36) if side > 0 else (-0.36, -0.26)
            add_oriented_box(body, cx, cz, yaw_deg, (wx0, 0.62, -0.34), (wx1, 1.02, -0.02), "brick-dark", bevel=0.022)
        # Rolled side arms + brass stud trim along the front face of each arm
        for side in (-1, 1):
            ax0, ax1 = (0.24, 0.40) if side > 0 else (-0.40, -0.24)
            add_oriented_box(body, cx, cz, yaw_deg, (ax0, 0.12, -0.34), (ax1, 0.62, 0.28), "brick-dark", bevel=0.026)
            add_oriented_box(body, cx, cz, yaw_deg, (ax0 - 0.02, 0.56, -0.32), (ax1 + 0.02, 0.67, 0.31), "tap-red", bevel=0.030)
            for k in range(4):
                sx, sy, sz = _rot_y(cx, cz, yaw_deg, side * 0.32, 0.20 + k * 0.10, 0.305)
                add_ellipsoid(body, (sx, sy, sz), (0.009, 0.009, 0.009), "brass", u_segs=6, v_segs=3)
        # Tufted diamond buttons on the backrest
        for bx, by in ((-0.12, 0.66), (0.12, 0.66), (0.0, 0.80), (-0.12, 0.90), (0.12, 0.90)):
            px, py, pz = _rot_y(cx, cz, yaw_deg, bx, by, -0.135)
            add_ellipsoid(body, (px, py, pz), (0.015, 0.015, 0.010), "brick-dark", u_segs=6, v_segs=3)

    def _fireside_lounge(self, body: Body) -> None:
        """Far-right fireside snug (`fireside`, 2 armchair seats + 2 table places): grand Victorian
        brick & oak fireplace with glowing coals/shimmering flames, mantel clock & candlesticks,
        brass fender & companion set, woven pub rug, low carved-oak coffee table, and two plush
        Chesterfield wingback armchairs."""
        wall, top = self.wall, self.top
        fx = FIRESIDE_X

        # --- Grand Victorian brick chimney breast & carved oak fireplace surround ---
        add_box(body, (fx - 0.86, 0.0, wall - 0.04), (fx + 0.86, top, wall + 0.42), "brick")
        # Staggered warm relief bricks up the chimney breast above the mantelpiece
        for r, by in enumerate((1.62, 1.88, 2.16, 2.46, 2.74, 3.04)):
            for dx in ((-0.64, 0.36) if r % 2 == 0 else (-0.42, 0.56)):
                add_box(body, (fx + dx - 0.14, by, wall + 0.415), (fx + dx + 0.14, by + 0.11, wall + 0.432), "brick-warm" if r % 2 == 0 else "mortar")

        # Raised dark-slate hearth slab + gleaming brass hearth fender rail
        add_box(body, (fx - 0.98, 0.0, wall + 0.36), (fx + 0.98, 0.055, wall + 0.88), "iron", bevel=0.010)
        fend_pts = [
            (fx - 0.88, 0.13, wall + 0.44),
            (fx - 0.88, 0.13, wall + 0.82),
            (fx + 0.88, 0.13, wall + 0.82),
            (fx + 0.88, 0.13, wall + 0.44),
        ]
        add_tube(body, fend_pts, 0.015, "brass", sides=8)
        for px, pz in ((fx - 0.88, wall + 0.82), (fx + 0.88, wall + 0.82), (fx - 0.30, wall + 0.82), (fx + 0.30, wall + 0.82)):
            add_tube(body, [(px, 0.05, pz), (px, 0.15, pz)], 0.012, "brass-warm", sides=6)
            add_ellipsoid(body, (px, 0.165, pz), (0.022, 0.022, 0.022), "brass", u_segs=8, v_segs=4)

        # Carved dark-oak mantelpiece jambs, frieze, corbels & overhanging oak mantel shelf
        mantel_y = 1.34
        for side in (-1, 1):
            jx0, jx1 = (fx + 0.48, fx + 0.78) if side > 0 else (fx - 0.78, fx - 0.48)
            add_bevel_rect_z(body, jx0, jx1, 0.05, mantel_y, wall + 0.40, wall + 0.56, 0.014, "wood-dark")
            add_box(body, (jx0 + 0.08, 0.20, wall + 0.55), (jx1 - 0.08, mantel_y - 0.20, wall + 0.58), "wainscot-field")
        add_bevel_rect_z(body, fx - 0.80, fx + 0.80, 1.02, mantel_y, wall + 0.40, wall + 0.56, 0.014, "wood-dark")
        add_bevel_rect_z(body, fx - 0.42, fx + 0.42, 1.08, mantel_y - 0.06, wall + 0.55, wall + 0.59, 0.008, "wainscot-field")
        add_box(body, (fx - 0.94, mantel_y, wall + 0.38), (fx + 0.94, mantel_y + 0.085, wall + 0.68), "rail", bevel=0.014)

        # Recessed cast-iron firebox & basket grate with charred logs + glowing coals & flames
        add_box(body, (fx - 0.48, 0.05, wall + 0.34), (fx + 0.48, 1.02, wall + 0.46), "iron")
        add_box(body, (fx - 0.40, 0.08, wall + 0.44), (fx + 0.40, 0.94, wall + 0.48), "cord")
        # Iron grate basket bars
        for k in range(5):
            gx = fx - 0.28 + k * 0.14
            add_tube(body, [(gx, 0.14, wall + 0.62), (gx, 0.34, wall + 0.66)], 0.011, "iron", sides=5)
        add_tube(body, [(fx - 0.34, 0.28, wall + 0.65), (fx + 0.34, 0.28, wall + 0.65)], 0.012, "iron", sides=6)
        # Charred hearth logs + glowing ember bed + sculpted shimmering flames (`flame`, `flame-hot`)
        add_tube(body, [(fx - 0.26, 0.20, wall + 0.54), (fx + 0.24, 0.24, wall + 0.58)], 0.048, "wood-dark", sides=7)
        add_tube(body, [(fx - 0.20, 0.25, wall + 0.60), (fx + 0.26, 0.20, wall + 0.52)], 0.042, "wood-dark", sides=7)
        add_ellipsoid(body, (fx, 0.20, wall + 0.56), (0.28, 0.08, 0.10), "poster-red", u_segs=8, v_segs=4)
        for dx_f, dy_f, rx_f, ry_f, part_f in (
            (-0.14, 0.36, 0.085, 0.16, "flame"),
            (0.0, 0.44, 0.105, 0.22, "flame"),
            (0.14, 0.34, 0.080, 0.15, "flame"),
            (-0.06, 0.38, 0.060, 0.14, "flame-hot"),
            (0.06, 0.36, 0.055, 0.13, "flame-hot"),
        ):
            add_ellipsoid(body, (fx + dx_f, dy_f, wall + 0.56), (rx_f, ry_f, 0.055), part_f, u_segs=7, v_segs=4)

        # Mantelpiece props: arched oak clock, twin brass candlesticks, framed pub landscape above
        my = mantel_y + 0.085
        add_box(body, (fx - 0.16, my, wall + 0.46), (fx + 0.16, my + 0.22, wall + 0.60), "wood-dark", bevel=0.014)
        add_extrude_z(body, wall + 0.59, wall + 0.61, _circle_xy(fx, my + 0.12, 0.075, 14), "cream")
        for sx_c in (-0.68, 0.68):
            add_lathe(body, fx + sx_c, wall + 0.54, [(my, 0.048), (my + 0.03, 0.022), (my + 0.14, 0.018), (my + 0.16, 0.032)], "brass", sides=10)
            add_lathe(body, fx + sx_c, wall + 0.54, [(my + 0.16, 0.016), (my + 0.26, 0.015)], "cream", sides=8)
            add_ellipsoid(body, (fx + sx_c, my + 0.285, wall + 0.54), (0.011, 0.022, 0.011), "bulbs", u_segs=6, v_segs=4)
        # Framed pub print hanging over the fireplace mantel
        add_bevel_rect_z(body, fx - 0.54, fx + 0.54, 1.88, 2.74, wall + 0.41, wall + 0.46, 0.012, "frame")
        add_box(body, (fx - 0.46, 1.96, wall + 0.44), (fx + 0.46, 2.66, wall + 0.465), "night")
        add_box(body, (fx - 0.46, 1.96, wall + 0.45), (fx + 0.46, 2.28, wall + 0.472), "haze")
        add_box(body, (fx - 0.34, 1.96, wall + 0.46), (fx + 0.34, 2.16, wall + 0.478), "horizon")
        add_box(body, (fx - 0.20, 2.02, wall + 0.468), (fx + 0.20, 2.44, wall + 0.482), "door")

        # Brass fireside companion set (poker stand) beside the left hearth edge
        px_st, pz_st = fx - 0.90, wall + 0.62
        add_lathe(body, px_st, pz_st, [(0.055, 0.085), (0.08, 0.075), (0.10, 0.025)], "iron", sides=10)
        add_tube(body, [(px_st, 0.08, pz_st), (px_st, 0.64, pz_st)], 0.012, "brass", sides=6)
        add_ellipsoid(body, (px_st, 0.66, pz_st), (0.024, 0.024, 0.024), "brass-warm", u_segs=6, v_segs=4)

        # --- Warm bordered woven pub hearth rug on the boards ---
        add_box(body, (fx - 1.32, 0.0, -3.02), (fx + 1.28, 0.008, -1.16), "brick-dark", bevel=0.004)
        add_box(body, (fx - 1.20, 0.006, -2.90), (fx + 1.16, 0.011, -1.28), "poster-red")
        add_box(body, (fx - 1.06, 0.009, -2.76), (fx + 1.02, 0.013, -1.42), "sign-gold")
        add_box(body, (fx - 0.98, 0.011, -2.68), (fx + 0.94, 0.015, -1.50), "brick-dark")

        # --- Low carved-oak fireside coffee table (`fireside`) ---
        tcx, tcz = fx, -2.08
        tw, td, th = 0.94, 0.54, 0.52
        add_box(body, (tcx - tw * 0.5, th - 0.042, tcz - td * 0.5), (tcx + tw * 0.5, th, tcz + td * 0.5), "bar-top", bevel=0.012)
        add_box(body, (tcx - tw * 0.45, th - 0.095, tcz - td * 0.43), (tcx + tw * 0.45, th - 0.04, tcz + td * 0.43), "wood-dark")
        # Lower magazine shelf
        add_box(body, (tcx - tw * 0.42, 0.14, tcz - td * 0.38), (tcx + tw * 0.42, 0.17, tcz + td * 0.38), "wood-mid", bevel=0.006)
        # Four turned oak baluster legs
        for lx in (-tw * 0.42, tw * 0.42):
            for lz in (-td * 0.38, td * 0.38):
                add_lathe(
                    body,
                    tcx + lx,
                    tcz + lz,
                    [(0.0, 0.022), (0.06, 0.028), (0.16, 0.034), (0.28, 0.024), (0.38, 0.036), (th - 0.05, 0.028)],
                    "wood-dark",
                    sides=10,
                )

        # --- Two plush oxblood Chesterfield wingback armchairs flanking the fireside table ---
        for n, acx, acz, yaw, pdx in (
            (1, fx - 0.92, -2.02, 64.0, -0.26),
            (2, fx + 0.92, -2.02, -64.0, 0.26),
        ):
            self._wingback_armchair(body, acx, acz, yaw)
            sx, sy, sz = _rot_y(acx, acz, yaw, 0.0, 0.45, 0.26)
            self.room.seat(f"fireside_{n}", (sx, sy, sz), facing=yaw, kind="chair")
            self.room.place_node(f"fireside_{n}", (tcx + pdx, th, tcz), facing=yaw)

    def bar_stools(self) -> None:
        """Tall stools along the bar (`seat_bar-stool-<n>`), facing it, between its foot rail and
        the walk line: three toward its left end and two right of the gap where the bartender
        serves (the content's walk-to for him, x 2.7)."""
        stools = self.room.body()
        front = self.lens.depth_at(512)
        cz = front + BAR_STOOL_OUT
        for n, cx in enumerate(BAR_STOOLS, start=1):
            self._bar_stool(stools, cx, cz)
            # Facing the bar (-Z): the cushion's edge toward it.
            self.room.seat(f"bar-stool-{n}", (cx, BAR_SEAT + 0.04, cz - 0.13), facing=180, kind="stool")
        stools.finish("bar-stools")

    def _bar_stool(self, body: Body, cx: float, cz: float) -> None:
        """A tall bar stool: four splayed oak legs, a brass footring and a red leather seat, the
        low stools' (_stool) taller cousin."""
        seat = BAR_SEAT
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            top = (cx + 0.1 * math.cos(a), seat - 0.04, cz + 0.1 * math.sin(a))
            foot = (cx + 0.15 * math.cos(a), 0.0, cz + 0.15 * math.sin(a))
            add_tube(body, [foot, top], 0.017, "wood-mid", sides=6, smooth=False)
        add_lathe(body, cx, cz, [(0.27, 0.132), (0.295, 0.132)], "brass", sides=16, cap_bottom=False, cap_top=False)
        add_lathe(body, cx, cz, [(seat - 0.05, 0.13), (seat - 0.03, 0.155)], "wood-dark", sides=16)
        add_lathe(body, cx, cz, [(seat - 0.03, 0.155), (seat + 0.03, 0.15), (seat + 0.045, 0.11), (seat + 0.05, 0.0)], "tap-red", sides=16)

    def _banquette(self, body: Body, x0: float, x1: float, back: float) -> None:
        """A buttoned Chesterfield banquette from `x0` to `x1`, its back against the wall at
        depth `back`: turned feet, a deep seat with two cushions, a tufted back and rolled arms."""
        depth, seat, top, arm = 0.68, 0.44, 0.94, 0.66
        front = back + depth
        for fx in (x0 + 0.1, x1 - 0.1):
            for fz in (back + 0.08, front - 0.08):
                add_lathe(body, fx, fz, [(0.0, 0.03), (0.04, 0.038), (0.09, 0.03)], "wood-dark", sides=10)
        add_box(body, (x0, 0.09, back), (x1, seat - 0.06, front), "leather", bevel=0.03)
        # Two seat cushions, a seam between them.
        mid = (x0 + x1) / 2
        for a, b in ((x0 + 0.14, mid - 0.01), (mid + 0.01, x1 - 0.14)):
            add_box(body, (a, seat - 0.07, back + 0.2), (b, seat + 0.02, front + 0.015), "leather-light", bevel=0.035)
        # The back, buttoned in a diamond grid, with a rounded top roll.
        add_box(body, (x0 + 0.02, seat - 0.07, back), (x1 - 0.02, top - 0.05, back + 0.2), "leather", bevel=0.04)
        add_extrude_x(body, x0 + 0.02, x1 - 0.02, _circle_yz(top - 0.07, back + 0.1, 0.1, 12), "leather", smooth=True)
        rows = (seat + 0.14, seat + 0.29, seat + 0.42)
        count = max(3, round((x1 - x0) / 0.2))
        for r, y in enumerate(rows):
            for i in range(count + (r % 2)):
                bx = x0 + 0.18 + (i + (0.0 if r % 2 else 0.5)) * (x1 - x0 - 0.36) / count
                if x0 + 0.15 < bx < x1 - 0.15:
                    add_ellipsoid(body, (bx, y, back + 0.2), (0.016, 0.016, 0.01), "leather-dark", u_segs=6, v_segs=3)
        # Rolled arms, front to back, on panels down to the seat base.
        for ax, side in ((x0 + 0.07, 1), (x1 - 0.07, -1)):
            add_box(body, (ax - 0.07, 0.09, back), (ax + 0.07, arm - 0.06, front), "leather", bevel=0.03)
            add_extrude_z(body, back, front + 0.02, _circle_xy(ax, arm - 0.06, 0.085, 12), "leather", smooth=True)
            # A brass stud row along each arm's front.
            for k in range(5):
                add_ellipsoid(body, (ax + side * 0.0, 0.16 + k * 0.09, front + 0.022), (0.009, 0.009, 0.006), "brass", u_segs=6, v_segs=3)

    def _table(
        self, body: Body, cx: float, cz: float, radius: float, height: float, pints: Sequence[tuple[float, float]] = ()
    ) -> None:
        """A round pub table at (`cx`, `cz`): a cast-iron foot and pillar, a dark-edged oak top,
        a beer mat and pints on it at `pints` (offsets from the centre)."""
        add_lathe(
            body,
            cx,
            cz,
            [(0.0, 0.26), (0.03, 0.25), (0.06, 0.09), (0.1, 0.05), (height - 0.07, 0.04), (height - 0.04, 0.1), (height - 0.035, 0.1)],
            "iron",
            sides=16,
        )
        add_lathe(body, cx, cz, [(height - 0.04, radius - 0.02), (height - 0.02, radius)], "wood-dark", sides=24)
        add_lathe(body, cx, cz, [(height - 0.02, radius), (height, radius - 0.01)], "bar-top", sides=24)
        for i, (dx, dz) in enumerate(pints):
            px, pz = cx + dx, cz + dz
            add_lathe(body, px, pz, [(height, 0.05), (height + 0.004, 0.05)], "cream", sides=12)
            add_lathe(body, px, pz, [(height + 0.004, 0.03), (height + 0.11, 0.036), (height + 0.13, 0.037)], "beer", sides=12)
            add_lathe(body, px, pz, [(height + 0.13, 0.037), (height + 0.155, 0.036)], "froth", sides=12)

    def _stool(self, body: Body, cx: float, cz: float) -> None:
        """A low pub stool: four splayed oak legs with a footring, and a buttoned red leather seat."""
        seat = 0.46
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            top = (cx + 0.11 * math.cos(a), seat - 0.04, cz + 0.11 * math.sin(a))
            foot = (cx + 0.16 * math.cos(a), 0.0, cz + 0.16 * math.sin(a))
            add_tube(body, [foot, top], 0.017, "wood-mid", sides=6, smooth=False)
        add_lathe(body, cx, cz, [(0.16, 0.145), (0.18, 0.145)], "brass", sides=16, cap_bottom=False, cap_top=False)
        add_lathe(body, cx, cz, [(seat - 0.05, 0.15), (seat - 0.03, 0.17)], "wood-dark", sides=16)
        add_lathe(body, cx, cz, [(seat - 0.03, 0.17), (seat + 0.03, 0.165), (seat + 0.045, 0.12), (seat + 0.05, 0.0)], "tap-red", sides=16)

    def fame(self) -> None:
        """The Wall of Fame (`hit_fame`): ornate Victorian showcase board with bevelled frame,
        brass corner studs, stepped green-and-gold header crest, twin brass gallery picture lamps
        (on wall body so hit bounds stay tight), and four framed band pictures, the ones the game
        shows up close (frontend/public/pictures/pub/fame-*.webp) as flat colour mosaics: the
        Rolling Stones, the Beetles, the Romaines and Katty Purry."""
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

        # The four band pictures, in reading order (frontend/src/assets/pictures.json), as flat
        # colour mosaics on the mounts: the set stays untextured, as every model is.
        for (fx_p, fy_p), mosaic in zip(((508, 172), (602, 172), (508, 256), (602, 256)), self.pictures):
            inset = 0.028 + 0.009
            x0, x1 = self.wx(fx_p - 3) + inset, self.wx(fx_p + 85) - inset
            y0, y1 = self.y(fy_p + 73) + inset, self.y(fy_p - 3) - inset
            rows = len(mosaic)
            for r, row in enumerate(mosaic):
                cy1 = y1 - (y1 - y0) * r / rows
                cy0 = y1 - (y1 - y0) * (r + 1) / rows
                cols = sum(n for _, n in row)
                c = 0
                for part, n in row:
                    cx0 = x0 + (x1 - x0) * c / cols
                    cx1 = x0 + (x1 - x0) * (c + n) / cols
                    z = wall + 0.0455
                    fame.plate([(cx0, cy0, z), (cx1, cy0, z), (cx1, cy1, z), (cx0, cy1, z)], part, (0, 0, 1))
                    c += n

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
        # The gantry ends at the mirror's right pilaster: the kitchen door (kitchen_door()) is
        # right of it, at the end of the bar.
        m_left, m_right = self.wx(904), self.wx(1098)
        g_left, g_right = self.wx(796), m_right + 0.04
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
        for px in (g_left + 0.04, m_left, m_right):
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
            for cx in (g_left + 0.06, m_left, m_right):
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
            for st_x in (g_left + 0.05, m_left, m_right):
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
        # Lowered from rows 356/382 (1.16 m) to rows 385/411 (~0.95 m waist height, #396),
        # preserving bullnose thickness and horizontal extent.
        under = lens.at(748, 411, front).y
        top = lens.at(748, 385, front + 0.06).y
        bar_x0 = lens.at(748, 382, front).x
        top_x0 = lens.at(732, 356, front + 0.06).x
        right = BAR_RIGHT_X
        z_back = front - BAR_DEPTH

        # Recessed dark plinth kick-board along bottom of bar (0..0.095m)
        add_box(body, (bar_x0 + 0.03, 0.0, z_back + 0.02), (right - 0.03, 0.095, front - 0.022), "wood-dark")
        # Main oak bar carcass
        add_box(body, (bar_x0, 0.09, z_back), (right, under, front), "bar")

        # Thick bullnose-moulded overhanging oak bar counter top (exported as its own
        # `counter-top` node so unit tests can assert its waist height directly).
        top_body = self.room.body()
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
        add_extrude_x(top_body, top_x0, right + 0.08, bar_top_prof, "bar-top", smooth=True)
        # Bevelled left & right end-caps of bar top overhang
        add_box(top_body, (top_x0 - 0.004, under + 0.006, z_back - 0.04), (bar_x0 + 0.04, top, front + 0.058), "bar-top", bevel=0.016)
        add_box(top_body, (right - 0.04, under + 0.006, z_back - 0.04), (right + 0.084, top, front + 0.058), "bar-top", bevel=0.016)
        self.room.hotspot("bar", top_body.finish("counter-top"), strict=False)
        # Stepped dark under-counter moulding apron running right beneath the bar lip
        apron_prof = [
            (under, front - 0.02),
            (under, front + 0.036),
            (under - 0.028, front + 0.036),
            (under - 0.048, front + 0.018),
            (under - 0.062, front + 0.004),
            (under - 0.062, front - 0.02),
        ]
        add_extrude_x(body, bar_x0 - 0.015, right + 0.015, apron_prof, "wood-dark", smooth=False)

        # Fielded Victorian bar-front panels, fluted bay pilasters & carved under-bar corbels
        panel_y0 = 0.145
        panel_y1 = under - 0.095
        bay_xs = [lens.at(px, 382, front).x for px in (772, 932, 1092, 1252)] + [right - 0.08]
        for i, px_pil in enumerate(bay_xs):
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
                px_next = bay_xs[i + 1]
                if px_next - px_pil > 0.35:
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

        # Left & right exposed side panels of the bar counter
        add_box(body, (bar_x0 - 0.018, panel_y0, z_back + 0.06), (bar_x0 + 0.002, panel_y1, front - 0.06), "bar-panel", bevel=0.010)
        add_box(body, (right - 0.002, panel_y0, z_back + 0.06), (right + 0.018, panel_y1, front - 0.06), "bar-panel", bevel=0.010)

        # Smooth round brass foot rail (12-sided tube) + ball end-caps + curved cast-brass stanchions
        rail_y = lens.at(760, 492, front + 0.12).y
        rail_z = front + 0.115
        rail_x0 = lens.at(758, 492, rail_z).x
        rail_x1 = right - 0.04
        add_tube(body, [(rail_x0, rail_y, rail_z), (rail_x1, rail_y, rail_z)], 0.024, "brass", sides=12, smooth=True)
        add_ellipsoid(body, (rail_x0 - 0.008, rail_y, rail_z), (0.032, 0.032, 0.032), "brass-warm", u_segs=8, v_segs=5)
        add_ellipsoid(body, (rail_x1 + 0.008, rail_y, rail_z), (0.032, 0.032, 0.032), "brass-warm", u_segs=8, v_segs=5)
        for sx in (1.02, 2.38, 3.74, rail_x1 - 0.10):
            # Collar ring hugging the brass foot rail
            add_ellipsoid(body, (sx, rail_y, rail_z), (0.024, 0.034, 0.034), "brass-warm", u_segs=8, v_segs=5)
            # Horizontal brace into bar kick-board + vertical post down to circular floor flange
            add_tube(body, [(sx, rail_y, front - 0.01), (sx, rail_y, rail_z)], 0.014, "brass-warm", sides=8)
            add_tube(body, [(sx, 0.0, rail_z), (sx, rail_y, rail_z)], 0.015, "brass-warm", sides=8)
            add_lathe(body, sx, rail_z, [(0.0, 0.038), (0.012, 0.036), (0.024, 0.020)], "brass-warm", sides=8)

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

        # Neat folded cream-and-crimson striped pub bar cloth near right bar edge (x=1280)
        rx_cl = lens.at(1280, 356, front).x
        rz_cl = front - 0.24
        add_box(body, (rx_cl - 0.095, top, rz_cl - 0.075), (rx_cl + 0.095, top + 0.022, rz_cl + 0.075), "cream", bevel=0.008)
        for dy_s in (-0.032, 0.032):
            add_box(body, (rx_cl - 0.096, top + 0.016, rz_cl + dy_s - 0.010), (rx_cl + 0.096, top + 0.024, rz_cl + dy_s + 0.010), "poster-red")
        # Low round pub coasters along the bar front for the regular crows (flat & clear of characters)
        for cx_p in (878, 956):
            cx_c = lens.at(cx_p, 356, front).x
            add_lathe(body, cx_c, front - 0.10, [(top, 0.056), (top + 0.006, 0.056)], "photo", sides=12)
            add_lathe(body, cx_c, front - 0.10, [(top + 0.005, 0.040), (top + 0.008, 0.040)], "bottle-green", sides=10)

        # Bar prop places (`place_bar-stool-1..5`), one on the counter in front of each bar stool
        # (clear of the drip tray and decorative bar props), plus `place_kitchen-hatch` on the
        # kitchen pass end of the bar in front of the kitchen door and beside the service bell (#584).
        bar_places = (
            ("bar-stool-1", 0.90, front - 0.07, 180),
            ("bar-stool-2", 1.62, front - 0.10, 180),
            ("bar-stool-3", 2.16, front - 0.10, 180),
            ("bar-stool-4", 3.30, front - 0.10, 180),
            ("bar-stool-5", 3.92, front - 0.06, 180),
            ("kitchen-hatch", 4.46, front - 0.16, 0),
        )
        for pid, px, pz, facing in bar_places:
            self.room.place_node(pid, (px, top, pz), facing=facing)

    # --- The lamps & wall dressing. --------------------------------------------------------------

    def _pendant_lamp(self, cx: float, z: float, y_top: float, y_bot: float, r_rim: float) -> None:
        """One classic Victorian green-enamel pendant pub lamp hanging from the ceiling."""
        body = self.body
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
            sides=12,
            smooth=True,
        )
        add_lathe(body, cx, z, [(self.top - 0.054, 0.028), (self.top - 0.068, 0.020)], "brass", sides=8)
        add_lathe(body, cx, z, [(y_top + 0.085, 0.011), (self.top - 0.062, 0.011)], "cord", sides=6, smooth=True)
        gal_prof = [
            (y_top + 0.095, 0.016),
            (y_top + 0.085, 0.032),
            (y_top + 0.065, 0.028),
            (y_top + 0.052, 0.044),
            (y_top + 0.038, 0.042),
            (y_top + 0.018, 0.064),
            (y_top - 0.002, 0.082),
        ]
        add_lathe(body, cx, z, gal_prof, "brass", sides=12, smooth=True)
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
        add_lathe(body, cx, z, shade_prof, "lamp-shade", sides=16, smooth=True, cap_bottom=False, cap_top=True)
        inner_prof = [
            (y_bot - 0.008, r_rim * 0.95),
            (y_bot + 0.018, r_rim * 0.86),
            (y_top - h_sh * 0.38, r_rim * 0.56),
            (y_top - h_sh * 0.12, 0.065),
        ]
        add_lathe(body, cx, z, inner_prof, "lamp-inner", sides=14, smooth=True, cap_bottom=False, cap_top=True)
        bulb_y = y_bot - 0.018
        add_lathe(body, cx, z, [(y_bot + 0.055, 0.028), (y_bot + 0.015, 0.036)], "brass-warm", sides=8)
        add_ellipsoid(body, (cx, bulb_y, z), (0.068, 0.056, 0.068), "bulbs", u_segs=10, v_segs=5)

    def lamps(self) -> None:
        """Classic Victorian green-enamel pendant pub lamps hanging from the ceiling over the
        original centre banquettes and across the expanded left and right seating zones."""
        lens, z = self.lens, LAMP_DEPTH
        metres = lens.metres(z)
        ref_top = lens.at(300, 78, z).y
        ref_bot = lens.at(300, 104, z).y
        r_rim = 42.0 * metres
        # Original two centre pendant lamps
        for x in (300, 640):
            top_p = lens.at(x, 78, z)
            bot_p = lens.at(x, 104, z)
            self._pendant_lamp(top_p.x, z, top_p.y, bot_p.y, r_rim)
        # New wing pendant lamps over corner booth, window bay, communal table & fireside lounge
        for cx, lz in ((-11.52, -2.44), (-7.35, -1.65), (8.85, -2.65), (12.0, -1.95)):
            self._pendant_lamp(cx, lz, ref_top, ref_bot, r_rim * 0.96)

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

        # --- Expanded wing wall dressing: sconces, framed pub mirrors & vintage gig prints ---
        def wall_sconce(sc_x: float, sc_y: float) -> None:
            add_ellipsoid(body, (sc_x, sc_y, wall + 0.060), (0.052, 0.084, 0.016), "brass-warm", u_segs=8, v_segs=4)
            add_tube(
                body,
                [(sc_x, sc_y - 0.01, wall + 0.068), (sc_x, sc_y - 0.03, wall + 0.14), (sc_x, sc_y + 0.04, wall + 0.18)],
                0.010,
                "brass",
                sides=6,
            )
            add_lathe(body, sc_x, wall + 0.18, [(sc_y + 0.04, 0.030), (sc_y + 0.11, 0.062), (sc_y + 0.16, 0.054)], "bulbs", sides=10, smooth=True)

        # Brass wall sconces on the pilasters between the left windows & framing the communal dining bay
        for px_sc in (-10.05, -7.35, 7.22, 10.48):
            wall_sconce(px_sc, 2.08)

        # Framed vintage brass-trimmed pub mirror & poster above the far-left curved corner booth
        add_bevel_rect_z(body, -12.35, -10.65, 1.56, 2.52, wall - 0.004, wall + 0.046, 0.012, "wood-dark")
        add_box(body, (-12.24, 1.66, wall + 0.032), (-10.76, 2.42, wall + 0.050), "mirror")
        add_box(body, (-12.18, 1.72, wall + 0.048), (-12.00, 2.36, wall + 0.054), "mirror-sheen")
        add_box(body, (-11.62, 1.72, wall + 0.048), (-11.52, 2.36, wall + 0.054), "mirror-sheen")
        add_box(body, (-12.26, 2.40, wall + 0.044), (-10.74, 2.44, wall + 0.056), "brass-warm")

        # Framed vintage Punland gig prints & wooden tankard shelf behind the long communal table
        for px_c, col_top, col_bot in ((8.05, "poster-teal", "sign-gold"), (9.65, "poster-red", "poster-violet")):
            add_bevel_rect_z(body, px_c - 0.42, px_c + 0.42, 1.68, 2.58, wall - 0.004, wall + 0.034, 0.009, "frame")
            add_box(body, (px_c - 0.35, 1.75, wall + 0.024), (px_c + 0.35, 2.51, wall + 0.040), "photo")
            add_box(body, (px_c - 0.30, 2.24, wall + 0.036), (px_c + 0.30, 2.46, wall + 0.045), col_top)
            add_box(body, (px_c - 0.30, 1.82, wall + 0.036), (px_c + 0.30, 2.16, wall + 0.045), col_bot)
            add_box(body, (px_c - 0.16, 1.92, wall + 0.042), (px_c + 0.16, 2.08, wall + 0.050), "fascia")
        # Oak trophy shelf between the two prints holding three brass pub tankards
        add_box(body, (8.55, 1.88, wall - 0.005), (9.15, 1.94, wall + 0.20), "shelf", bevel=0.008)
        for dx_t, col_t in ((-0.18, "brass-warm"), (0.0, "chrome"), (0.18, "brass")):
            add_lathe(body, 8.85 + dx_t, wall + 0.11, [(1.94, 0.042), (2.08, 0.038), (2.10, 0.042)], col_t, sides=10)

    def wing_previews(self, folder: str) -> None:
        """Additional camera previews showing the expanded left and right wings from `cam_main`
        panned to the recommended following-camera bounds (`minX=-9.0`, `maxX=9.0`)."""
        cam = bpy.data.objects["cam_main"]
        orig_x = cam.location.x
        for name, shift_x in (("left-wing.png", -9.0), ("right-wing.png", 9.0)):
            cam.location.x = orig_x + shift_x
            render(os.path.join(folder, name), cam, SCENE_WIDTH, SCENE_HEIGHT)
        cam.location.x = orig_x


main()
