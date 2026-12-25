"""The High Street, further down from The Three Crows. docs/design/rooms/high-street.svg is the
layout: the green-fronted music shop with its lit window full of guitars, the brick house next
door with the Song Master's green door and his brass intercom marked S.M., The Co-op supermarket
doorway beside them (replacing the Mayor's blue door, #364/#346 — the Mayor is reached by the
map), and the city through the side streets either side, lighter and bluer with distance. No
signposts: the map is the way between places (the owner, 2026-12-03). story/CANON.md (Places)
describes it.

    blender -b --factory-startup --python art/blender/high-street.py -- \\
        --out frontend/public/models/scenes/high-street.glb \\
        [--previews docs/screenshots/blender/high-street]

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
from lib.preview import render
from lib.scene import FRONT, SCENE_HEIGHT, SCENE_WIDTH, UP, Room, border, box, rect

# STYLE.md's indie-dusk palette, plus warm/cool architectural tones harmonious with opening.py
# and docs/design/rooms/high-street.svg.
COLOURS = {
    # Street & ground
    "pavement": "#5E5A62",
    "pavement-alt": "#58545D",
    "paving-joints": "#4C4852",
    "kerb": "#4A464E",
    "kerb-cap": "#545059",
    "road": "#2F2D35",
    "road-marking": "#8A8478",
    "iron": "#1E1E24",
    "iron-dark": "#16161A",
    # Music shop architecture
    "stucco": "#96805F",
    "stucco-trim": "#ABA08E",
    "cornice": "#A89F8E",
    "cornice-deep": "#8A8275",
    "roof-slate": "#3A3C46",
    "roof-ridge": "#4A4A5E",
    "shopfront": "#2F4A36",
    "shopfront-deep": "#23382F",
    "frame": "#2A1C1A",
    "fascia": "#1A2822",
    "sign-gold": "#E3C58A",
    "window-glow": "#E8B566",
    "window-inner": "#D9A052",
    "dark-pane": "#2E3A52",
    "bulb": "#FFE3A0",
    "lamp-amber": "#C99A54",
    # Guitars & shop interior props
    "guitar": "#8A5A34",
    "guitar-spruce": "#C99A54",
    "guitar-red": "#C8483B",
    "guitar-teal": "#5FA39A",
    "fretboard": "#4A3A30",
    "headstock": "#2A1C1A",
    "soundhole": "#16161A",
    "strings": "#CFC9BE",
    "sill": "#A89F8E",
    "door": "#1A2822",
    "door-glass": "#E8B566",
    "brass": "#C9A86A",
    "brass-bright": "#E3C58A",
    "card": "#D9CDB4",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "spray-teal": "#5FA39A",
    "step": "#4A464E",
    # Brick house (Song Master's building)
    "brick": "#6E4038",
    "brick-warm": "#7E4B40",
    "mortar": "#5A332D",
    "stone": "#A89F8E",
    "stone-shade": "#8A8478",
    "window-frame": "#C9C0AE",
    "curtain": "#C99A54",
    "curtain-fold": "#B38444",
    "silhouette": "#7A4C2C",
    "green-door": "#2F4A36",
    # The Co-op supermarket doorway (#346, taking the removed Mayor's blue door spot #364)
    "coop-fascia": "#1E352B",
    "coop-cream": "#E8E4DC",
    "door-panel": "#23382F",
    "lintel": "#A89F8E",
    "intercom": "#E3C58A",
    "intercom-shade": "#C99A54",
    "button": "#2A1C1A",
    "drainpipe": "#2F2D35",
    # Organic accents (STYLE.md Leaf / Stem / Terracotta)
    "leaf": "#3E5E44",
    "stem": "#2F4A36",
    "terracotta": "#9C5542",
    "soil": "#3A2A24",
    # Side streets & sky
    "side-wall": "#3E3A44",
    "side-brick": "#5A3835",
    "side-dark-pane": "#2A2830",
    "dusk": "#2E3A52",
    "dusk-mid": "#4E4F65",
    "haze": "#6E6478",
    "haze-warm": "#9B7772",
    "horizon": "#C98A6C",
}

#: The kerb's drop from the pavement to the road, in front of the walk line and in the side
#: streets.
KERB = 0.12
#: Real architectural building depth so overview & side streets look solid and grounded.
BUILDING_DEPTH = 7.6
#: The side streets, either side of the row: the pixel columns the buildings stand between.
ROW_LEFT, ROW_RIGHT = 150, 1040
#: Across a side street from the row's end: its pavement, then its road.
SIDE_PAVEMENT, SIDE_ROAD = 1.0, 3.0
#: How far into a side street its road takes to come down from the pavement at its mouth.
RAMP = 1.4
#: Where the side streets end, at the blocks across their far ends.
SIDE_END = -60
#: The terrace across each side street from the hero row: its width along the High Street, in
#: metres, from its corner on the side street. The street is longer than one view and the camera
#: follows the player along it (content `camera.follow`); each block holds two shopfronts.
BLOCK_WIDTH = 8.4
#: How far the pavement runs each way from the middle of the street, in metres: past the ends of
#: the blocks, so the following camera never sees its edge.
STREET_END = 18.0


# -------------------------------------------------------------------------------------------------
# Sculpting primitives writing directly into lib.build.Body's bmesh (clean normals, bevels, lofts).
# -------------------------------------------------------------------------------------------------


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
) -> list[bmesh.types.BMFace]:
    """Lofts a closed tube through equal-length rings of 3D points (glTF axes)."""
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
        if pole_start is not None:
            pv = bm.verts.new(blender(pole_start))
            r0 = v_rings[0]
            for i in range(n):
                j = (i + 1) % n
                try:
                    faces.append(bm.faces.new((pv, r0[j], r0[i])))
                except ValueError:
                    pass
        else:
            try:
                faces.append(bm.faces.new(list(reversed(v_rings[0]))))
            except ValueError:
                pass
    if cap_end:
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            rn = v_rings[-1]
            for i in range(n):
                j = (i + 1) % n
                try:
                    faces.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass
        else:
            try:
                faces.append(bm.faces.new(v_rings[-1]))
            except ValueError:
                pass
    return _paint_faces(body, faces, part, smooth=smooth, recalc=True)


def add_bevel_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    bevel: float = 0.012,
    *,
    smooth: bool = False,
    bevel_z: float | None = None,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned box with true 45° chamfered edges that catch crisp upper-left toon highlights."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    bx = min(bevel, dx * 0.35)
    by = min(bevel, dy * 0.35)
    bz = min(bevel if bevel_z is None else bevel_z, dz * 0.35)
    if bx <= 1e-5 or by <= 1e-5 or bz <= 1e-5:
        return body.hull(box((x0, y0, z0), (x1, y1, z1)), part)

    def oct_ring(z: float, inset_x: float, inset_y: float) -> list[Point]:
        ix0, ix1 = x0 + inset_x, x1 - inset_x
        iy0, iy1 = y0 + inset_y, y1 - inset_y
        # 8-point chamfered rectangle in XY plane at depth z
        return [
            (ix0 + bx * 0.65, iy0, z),
            (ix1 - bx * 0.65, iy0, z),
            (ix1, iy0 + by * 0.65, z),
            (ix1, iy1 - by * 0.65, z),
            (ix1 - bx * 0.65, iy1, z),
            (ix0 + bx * 0.65, iy1, z),
            (ix0, iy1 - by * 0.65, z),
            (ix0, iy0 + by * 0.65, z),
        ]

    rings = [
        oct_ring(z0, bx, by),
        oct_ring(z0 + bz, 0.0, 0.0),
        oct_ring(z1 - bz, 0.0, 0.0),
        oct_ring(z1, bx, by),
    ]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth)


def add_chamfer_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    bevel: float = 0.010,
) -> list[bmesh.types.BMFace]:
    """Lean 4-corner bevelled masonry block (~28 tris vs 60 for add_bevel_box): crisp bevels on
    all front/side/top edges for repeated stonework (kerbs, quoins, relief bricks)."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    bx = min(bevel, (x1 - x0) * 0.32)
    by = min(bevel, (y1 - y0) * 0.32)
    bz = min(bevel, (z1 - z0) * 0.32)
    if bx <= 1e-5 or by <= 1e-5 or bz <= 1e-5:
        return body.hull(box((x0, y0, z0), (x1, y1, z1)), part)
    rings = [
        [(x0 + bx, y0 + by, z0), (x1 - bx, y0 + by, z0), (x1 - bx, y1 - by, z0), (x0 + bx, y1 - by, z0)],
        [(x0, y0, z0 + bz), (x1, y0, z0 + bz), (x1, y1, z0 + bz), (x0, y1, z0 + bz)],
        [(x0, y0, z1 - bz), (x1, y0, z1 - bz), (x1, y1, z1 - bz), (x0, y1, z1 - bz)],
        [(x0 + bx, y0 + by, z1), (x1 - bx, y0 + by, z1), (x1 - bx, y1 - by, z1), (x0 + bx, y1 - by, z1)],
    ]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=False)


def add_extruded_profile_x(
    body: Body,
    x0: float,
    x1: float,
    profile_yz: Sequence[tuple[float, float]],
    part: str,
    *,
    bevel_x: float = 0.01,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Sweeps a closed 2D `(y, z)` architectural moulding profile along X from `x0` to `x1`."""
    lo, hi = min(x0, x1), max(x0, x1)
    bx = min(bevel_x, (hi - lo) * 0.25)
    cy = sum(y for y, _ in profile_yz) / len(profile_yz)
    cz = sum(z for _, z in profile_yz) / len(profile_yz)

    def ring_at(x: float, shrink: float = 0.0) -> list[Point]:
        out = []
        for y, z in profile_yz:
            if shrink > 0:
                dy, dz = y - cy, z - cz
                length = math.hypot(dy, dz)
                k = max(0.2, (length - shrink) / length) if length > 1e-5 else 1.0
                out.append((x, cy + dy * k, cz + dz * k))
            else:
                out.append((x, y, z))
        return out

    if bx > 1e-4:
        rings = [ring_at(lo, bx * 0.6), ring_at(lo + bx), ring_at(hi - bx), ring_at(hi, bx * 0.6)]
    else:
        rings = [ring_at(lo), ring_at(hi)]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth)


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    profile_yr: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 12,
    smooth: bool = True,
    cap_bottom: bool = True,
    cap_top: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves `(y, radius)` around vertical axis `(cx, *, cz)`."""
    rings = [
        [
            (cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * math.sin(2 * math.pi * i / sides))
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
        pole_start=(cx, profile_yr[0][0], cz) if cap_bottom else None,
        pole_end=(cx, profile_yr[-1][0], cz) if cap_top else None,
    )


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float] | float,
    part: str,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: Point = (0.0, 0.0, 1.0),
) -> list[bmesh.types.BMFace]:
    """Lofts a cylindrical or tapered tube along a 3D polyline `spine`."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    rad_list = [radii] * n_pts if isinstance(radii, (int, float)) else list(radii)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n: Vector | None = None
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
        r = rad_list[i]
        rings.append([
            tuple(p + r * (math.cos(a) * n_vec + math.sin(a) * b_vec))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])
    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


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


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("high-street", COLOURS)
    street = HighStreet(room)
    street.ground()
    street.music_shop()
    street.shop_door()
    street.house()
    street.flat_door()
    street.intercom()
    street.co_op_door()
    street.street_details()
    street.side_streets()
    street.shopfronts()
    street.finish_parts()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        folder = os.path.abspath(args.previews)
        room.previews(folder)
        street.co_op_previews(folder)


class HighStreet:
    """The room's set pieces: spatially partitioned meshes for fast raycasting and clean
    frustum culling, the hotspots each on their own, the atmospheric side streets, city and sky."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: The buildings' fronts, where the pavement meets them in the art.
        self.wall = self.lens.depth_at(518)
        # Spatially localized meshes (tight AABBs keep Three.js raycasting & look3d lightning fast)
        self.parts: dict[str, Body] = {}
        self.buildings = self.part("music-shop-shell")

    def part(self, name: str) -> Body:
        if name not in self.parts:
            self.parts[name] = self.room.body()
        return self.parts[name]

    def finish_parts(self) -> None:
        for name, body in self.parts.items():
            if len(body.bm.verts) > 0:
                body.finish(name)

    def front(self, points, out: float, depth: float, part: str, body: Body | None = None) -> None:
        """The pixel outline `points`, standing `out` off the buildings' fronts, `depth` deep."""
        target = self.buildings if body is None else body
        target.hull(self.lens.outline(points, self.wall + out, depth), part)

    def px_box(
        self,
        body: Body,
        x: float,
        y: float,
        w: float,
        h: float,
        out: float,
        depth: float,
        part: str,
        bevel: float = 0.01,
    ) -> None:
        """Bevelled box over pixel rect `(x, y, w, h)` with front face at `wall + out`."""
        z_front = self.wall + out
        left, top = self.lens.at(x, y, z_front)[:2]
        right, bottom = self.lens.at(x + w, y + h, z_front)[:2]
        add_bevel_box(body, (left, bottom, z_front - depth), (right, top, z_front), part, bevel)

    def px_chamfer(
        self,
        body: Body,
        x: float,
        y: float,
        w: float,
        h: float,
        out: float,
        depth: float,
        part: str,
        bevel: float = 0.008,
    ) -> None:
        """Lean chamfered masonry block over pixel rect `(x, y, w, h)`."""
        z_front = self.wall + out
        left, top = self.lens.at(x, y, z_front)[:2]
        right, bottom = self.lens.at(x + w, y + h, z_front)[:2]
        add_chamfer_box(body, (left, bottom, z_front - depth), (right, top, z_front), part, bevel)

    # --- The street. ---------------------------------------------------------------------------

    def ground(self) -> None:
        """`floor`, the pavement from the buildings to the front of the walk line, its bevelled
        granite kerb stones, paving flagstone joints, gully grate, and the road with lane dashes."""
        room, lens, wall = self.room, self.lens, self.wall
        room.floor(
            [(-STREET_END, wall), (STREET_END, wall), (STREET_END, FRONT), (-STREET_END, FRONT)], "pavement"
        )
        body = room.body()
        road = -KERB

        # Road surface in front of the High Street pavement (carried across to opposite kerb for reverse.png)
        body.plate(
            [(-30, road, FRONT), (30, road, FRONT), (30, road, 15.8), (-30, road, 15.8)], "road", UP
        )
        # Road lane centre dashes (matching opening.py street language)
        for x in range(-1570, 2800, 240):
            a = lens.on(x, 626, (0, road, 0), UP)
            b = lens.on(x + 86, 631, (0, road, 0), UP)
            body.plate(
                [
                    (a.x, road + 0.002, b.z),
                    (b.x, road + 0.002, b.z),
                    (b.x, road + 0.002, a.z),
                    (a.x, road + 0.002, a.z),
                ],
                "road-marking",
                UP,
            )

        # Individual chamfered granite kerb blocks in their own tight-AABB mesh
        kerb_body = room.body()
        kerb_back = FRONT - 0.12
        # Continuous backing kerb far left & right outside the hero stretch
        kerb_body.hull(box((-30, road, kerb_back), (-STREET_END, 0.006, FRONT)), "kerb")
        kerb_body.hull(box((STREET_END, road, kerb_back), (30, 0.006, FRONT)), "kerb")
        block_w = 0.62
        gap = 0.012
        kx = -STREET_END
        idx = 0
        while kx < STREET_END:
            x_end = min(STREET_END, kx + block_w - gap)
            part = "kerb" if idx % 3 != 1 else "kerb-cap"
            add_chamfer_box(
                kerb_body,
                (kx, road, kerb_back),
                (x_end, 0.009, FRONT + 0.004),
                part,
                bevel=0.014,
            )
            kx += block_w
            idx += 1

        # Cast-iron gutter drain grate nestled into the road just off the kerb (left-center)
        gx0, gx1 = -2.85, -2.42
        gz0, gz1 = FRONT + 0.02, FRONT + 0.24
        add_bevel_box(kerb_body, (gx0, road, gz0), (gx1, road + 0.012, gz1), "iron", bevel=0.004)
        for k in range(6):
            sx = gx0 + 0.045 + k * ((gx1 - gx0 - 0.09) / 5)
            kerb_body.hull(
                box((sx - 0.012, road + 0.01, gz0 + 0.025), (sx + 0.012, road + 0.016, gz1 - 0.025)),
                "iron-dark",
            )
        kerb_body.finish("street-kerb")

        # Paving stone flagstone grid (subtle low-relief seams, keeping floor completely clear)
        joint = 0.002
        for row_px in (548, 578):
            z = lens.depth_at(row_px)
            body.plate(
                [
                    (-STREET_END, joint, z - 0.009),
                    (STREET_END, joint, z - 0.009),
                    (STREET_END, joint, z + 0.009),
                    (-STREET_END, joint, z + 0.009),
                ],
                "paving-joints",
                UP,
            )

        # Subtle alternating flagstone tonal inlays between joints for handcrafted paving rhythm
        z_back = wall + 0.02
        z_mid1 = lens.depth_at(548)
        z_mid2 = lens.depth_at(578)
        z_front = kerb_back - 0.01
        cols = tuple(range(-1820, 3140, 160))
        for c_idx, (x0, x1) in enumerate(zip(cols, cols[1:], strict=False)):
            for r_idx, (za, zb) in enumerate(((z_back, z_mid1), (z_mid1, z_mid2), (z_mid2, z_front))):
                if (c_idx + r_idx) % 2 == 0:
                    xa = lens.at(x0, 560, (za + zb) * 0.5).x + 0.018
                    xb = lens.at(x1, 560, (za + zb) * 0.5).x - 0.018
                    body.plate(
                        [(xa, 0.001, za + 0.014), (xb, 0.001, za + 0.014),
                         (xb, 0.001, zb - 0.014), (xa, 0.001, zb - 0.014)],
                        "pavement-alt",
                        UP,
                    )

        # Running-bond cross joints along pavement
        for i, (x0, x1) in enumerate((x, x + (x - 580) * 0.008) for x in range(-1820, 3140, 160)):
            a, b = lens.floor(x0, 518), lens.floor(x1, 604)
            body.plate(
                [
                    (a.x - 0.009, joint, a.z),
                    (a.x + 0.009, joint, a.z),
                    (b.x + 0.009, joint, b.z),
                    (b.x - 0.009, joint, b.z),
                ],
                "paving-joints",
                UP,
            )
        body.finish("street")

    # --- Roofs & side walls for realistic 3D townhouse massing. --------------------------------

    def _pitched_roof(
        self,
        x0: float,
        x1: float,
        y_eave: float,
        ridge_rise: float,
        z_front: float,
        z_back: float,
        gable_part: str,
        chimney_x: float,
    ) -> None:
        """Pitched slate roof with bevelled ridge beam, end gable walls, chimney stack & pots."""
        body = self.part("roofs")
        z_mid = (z_front + z_back) * 0.5
        y_ridge = y_eave + ridge_rise
        # Pitched slate prism swept along X
        roof_prof = [
            (y_eave - 0.04, z_front + 0.14),
            (y_eave + 0.06, z_front + 0.14),
            (y_ridge + 0.08, z_mid),
            (y_eave + 0.06, z_back - 0.14),
            (y_eave - 0.04, z_back - 0.14),
            (y_eave - 0.04, z_front + 0.14),
        ]
        add_extruded_profile_x(body, x0 - 0.06, x1 + 0.06, roof_prof[:-1], "roof-slate", bevel_x=0.02)
        # Bevelled ridge cap beam along top
        add_bevel_box(
            body,
            (x0 - 0.07, y_ridge + 0.04, z_mid - 0.11),
            (x1 + 0.07, y_ridge + 0.20, z_mid + 0.11),
            "roof-ridge",
            bevel=0.025,
        )
        # Triangular gable fills at left & right edges
        for gx0, gx1 in ((x0, x0 + 0.22), (x1 - 0.22, x1)):
            add_extruded_profile_x(
                body,
                gx0,
                gx1,
                [(y_eave, z_front), (y_ridge, z_mid), (y_eave, z_back)],
                gable_part,
                bevel_x=0.0,
            )
        # Brick chimney stack + stepped crown + twin turned terracotta chimney pots
        ch_w, ch_d = 0.62, 0.44
        ch_y0 = y_eave + 0.45
        ch_y1 = y_ridge + 0.95
        add_bevel_box(
            body,
            (chimney_x - ch_w / 2, ch_y0, z_mid - ch_d / 2),
            (chimney_x + ch_w / 2, ch_y1, z_mid + ch_d / 2),
            "brick",
            bevel=0.018,
        )
        add_bevel_box(
            body,
            (chimney_x - ch_w / 2 - 0.05, ch_y1 - 0.08, z_mid - ch_d / 2 - 0.05),
            (chimney_x + ch_w / 2 + 0.05, ch_y1 + 0.05, z_mid + ch_d / 2 + 0.05),
            "stone",
            bevel=0.015,
        )
        for dx in (-0.15, 0.15):
            add_lathe(
                body,
                chimney_x + dx,
                z_mid,
                [
                    (ch_y1 + 0.04, 0.082),
                    (ch_y1 + 0.10, 0.070),
                    (ch_y1 + 0.30, 0.062),
                    (ch_y1 + 0.36, 0.078),
                    (ch_y1 + 0.40, 0.072),
                ],
                "terracotta",
                sides=10,
                smooth=True,
            )

    def _upstairs_sash_window(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        lit: bool,
        curtains: bool = True,
        header_stone: bool = True,
        window_box: bool = False,
        target: Body | None = None,
    ) -> None:
        """Sculpted Victorian upstairs sash window in pixel coordinates `(x, y, w, h)`,
        with keyed stone header, bevelled sash frame, smoothly draped tie-back curtains,
        corbelled stone sill, and optional planted timber window box."""
        body, lens, wall = (self.buildings if target is None else target), self.lens, self.wall
        # Stone header lintel with projecting keystone
        if header_stone:
            self.px_box(body, x - 11, y - 16, w + 22, 13, 0.055, 0.065, "stone", bevel=0.011)
            self.px_box(body, x + w * 0.5 - 9, y - 20, 18, 19, 0.072, 0.075, "cornice", bevel=0.010)

        # Outer moulded timber frame (bevelled surround)
        frame_bar = 7
        self.px_box(body, x - frame_bar, y - frame_bar, w + 2 * frame_bar, frame_bar + 2, 0.042, 0.05, "window-frame", 0.008)
        self.px_box(body, x - frame_bar, y - frame_bar, frame_bar + 1, h + 2 * frame_bar, 0.042, 0.05, "window-frame", 0.008)
        self.px_box(body, x + w - 1, y - frame_bar, frame_bar + 1, h + 2 * frame_bar, 0.042, 0.05, "window-frame", 0.008)
        self.px_box(body, x - frame_bar, y + h - 1, w + 2 * frame_bar, frame_bar, 0.042, 0.05, "window-frame", 0.008)

        # Warm glowing or dusk-blue glass backdrop (recessed cleanly behind frame)
        pane_part = "window-glow" if lit else "dark-pane"
        self.front(rect(x, y, w, h), 0.018, 0.015, pane_part, body=body)

        # Smoothly sculpted draped curtains gathered gracefully toward each side
        if lit and curtains:
            z_curt = wall + 0.025
            top_y = lens.at(x, y + 1, z_curt).y
            bot_y = lens.at(x, y + h - 1, z_curt).y
            px_m = lens.metres(z_curt)
            for side in (-1, 1):
                outer_x = lens.at(x + 1 if side < 0 else x + w - 1, y, z_curt).x
                inward = -side  # +1 from left jamb, -1 from right jamb
                # 3 smoothly undulating vertical pleats curving inward at top, pinched at tie-back (65% down)
                for fold in range(3):
                    spine: list[Point] = []
                    rads: list[float] = []
                    for step in range(7):
                        t = step / 6.0  # 0=top, 1=bottom
                        cy = top_y + (bot_y - top_y) * t
                        # Graceful drape profile: fuller at top & hem, cinched at tie-back t=0.65
                        pinch = 1.0 - 0.34 * math.exp(-((t - 0.65) / 0.24) ** 2)
                        flare = 1.0 + 0.14 * (t ** 2)
                        width_px = (5.0 + fold * 5.2) * pinch * flare
                        fx = outer_x + inward * width_px * px_m
                        fz = z_curt + 0.004 + (0.004 if fold % 2 == 0 else 0.0)
                        spine.append((fx, cy, fz))
                        rads.append((0.020 if fold == 2 else 0.017) * (0.88 + 0.16 * pinch))
                    f_part = "curtain" if fold % 2 == 0 else "curtain-fold"
                    add_tube(body, spine, rads, f_part, sides=6, smooth=True)
                # Subtle brass curtain tie-back band at 65% height
                ty = top_y + (bot_y - top_y) * 0.65
                add_tube(
                    body,
                    [
                        (outer_x, ty, z_curt + 0.004),
                        (outer_x + inward * 12.5 * px_m, ty - 0.01, z_curt + 0.020),
                    ],
                    0.005,
                    "brass",
                    sides=6,
                )

        # Sash meeting rail (classic Victorian 40/60 proportion so lower pane frames interior cleanly)
        self.px_box(body, x, y + h * 0.38, w, 5.2, 0.036, 0.016, "window-frame", 0.005)
        self.px_box(body, x + w * 0.5 - 2, y, 4, h, 0.033, 0.014, "window-frame", 0.004)

        # Deep bevelled stone sill supported by twin sculpted corbel brackets
        self.px_box(body, x - 14, y + h + 2, w + 28, 10, 0.095, 0.11, "sill", bevel=0.012)
        for cx in (x - 4, x + w - 6):
            self.px_box(body, cx, y + h + 11, 10, 12, 0.072, 0.08, "stone-shade", bevel=0.008)
            self.px_box(body, cx + 1.5, y + h + 21, 7, 7, 0.045, 0.05, "stone-shade", bevel=0.006)

        # Optional charming wooden window box with sculpted curved leaves & small blooms
        if window_box:
            bx0 = lens.at(x - 2, y + h + 2, wall + 0.095).x
            bx1 = lens.at(x + w + 2, y + h + 2, wall + 0.095).x
            by_bot = lens.at(x, y + h + 2, wall + 0.095).y
            by_top = by_bot + 0.115
            add_bevel_box(body, (bx0, by_bot, wall + 0.02), (bx1, by_top, wall + 0.135), "fretboard", bevel=0.008)
            add_bevel_box(body, (bx0 - 0.012, by_top - 0.022, wall + 0.02), (bx1 + 0.012, by_top + 0.006, wall + 0.148), "guitar", bevel=0.006)
            # Sculpted mound of leafy foliage + trailing ivy leaves
            n_clumps = 7
            for i in range(n_clumps):
                u = (i + 0.5) / n_clumps
                lx = bx0 + 0.05 + (bx1 - bx0 - 0.10) * u
                ly = by_top + 0.035 + 0.024 * math.sin(i * 1.9)
                lz = wall + 0.088 + 0.018 * math.cos(i * 2.3)
                add_ellipsoid(
                    body,
                    (lx, ly, lz),
                    (0.052, 0.042 + 0.012 * (i % 2), 0.045),
                    "leaf" if i % 2 == 0 else "stem",
                    u_segs=8,
                    v_segs=5,
                    rot_xyz=(10, (i - 3) * 14, (i % 3 - 1) * 12),
                )
            # Three warm blossoms peeking from the greenery
            for u, part in ((0.22, "poster-red"), (0.52, "sign-gold"), (0.80, "poster-red")):
                fx = bx0 + 0.06 + (bx1 - bx0 - 0.12) * u
                add_ellipsoid(body, (fx, by_top + 0.068, wall + 0.122), (0.018, 0.016, 0.016), part, u_segs=7, v_segs=4)

    # --- The music shop. -----------------------------------------------------------------------

    def music_shop(self) -> None:
        """The music shop's stucco front with upper sash windows, stepped Victorian cornice and
        corbels, green shopfront with fascia and lit guitar window, plus pitched roof and side wall."""
        room, lens, wall, body = self.room, self.lens, self.wall, self.buildings
        x_left = lens.at(ROW_LEFT, 518, wall).x
        x_right = lens.at(620, 518, wall).x
        y_eave = lens.at(640, -140, wall).y

        # Main 3D stucco townhouse volume (full architectural depth)
        body.hull(box((x_left, 0.0, wall - BUILDING_DEPTH), (x_right, y_eave, wall)), "stucco")

        # Pitched slate roof & chimney stack (visible in overview & adds real 3D silhouette)
        self._pitched_roof(
            x_left,
            x_right,
            y_eave,
            ridge_rise=1.35,
            z_front=wall,
            z_back=wall - BUILDING_DEPTH,
            gable_part="stucco",
            chimney_x=x_left + 0.72,
        )

        # Left side wall details (visible down the left side street!)
        side_x = x_left
        # Stone plinth along left side wall
        add_bevel_box(
            body, (side_x - 0.04, 0.0, wall - BUILDING_DEPTH), (side_x + 0.01, 0.42, wall), "stone", 0.012
        )
        # Side cornice return continuing down the side street
        add_bevel_box(
            body,
            (side_x - 0.08, lens.at(ROW_LEFT, 172, wall).y, wall - BUILDING_DEPTH),
            (side_x + 0.02, lens.at(ROW_LEFT, 158, wall).y, wall + 0.08),
            "cornice",
            0.014,
        )
        # Side wall windows down the left alley (alternating lit & dark)
        for i, sz in enumerate((wall - 1.8, wall - 4.1, wall - 6.2)):
            lit = i == 0
            add_bevel_box(body, (side_x - 0.03, 2.65, sz - 0.38), (side_x + 0.01, 3.55, sz + 0.38), "window-frame", 0.008)
            body.hull(
                box((side_x - 0.036, 2.72, sz - 0.31), (side_x - 0.02, 3.48, sz + 0.31)),
                "window-glow" if lit else "dark-pane",
            )
            add_bevel_box(body, (side_x - 0.09, 2.57, sz - 0.44), (side_x + 0.01, 2.65, sz + 0.44), "sill", 0.01)

        # Upper-storey architectural detailing on the Music Shop front (x=150..620, y=0..160)
        # Subtle corner quoins on left edge of stucco upper facade
        for q_idx, qy in enumerate(range(14, 154, 24)):
            qw = 22 if q_idx % 2 == 0 else 15
            self.px_chamfer(body, ROW_LEFT - 1, qy, qw, 18, 0.022, 0.03, "stucco-trim", bevel=0.007)
        # Subtle recessed stucco band near top of view (framing the upper story)
        self.px_box(body, ROW_LEFT - 4, -8, 620 - ROW_LEFT + 4, 14, 0.045, 0.06, "cornice", bevel=0.01)

        # Two handsome upstairs sash windows above the Music Shop (in their own tight-AABB mesh):
        upper = self.part("music-shop-upper")
        self._upstairs_sash_window(252, 30, 86, 102, lit=False, curtains=False, target=upper)
        # Subtle pulled-up dark Venetian blind valance inside the dark left window (calm behind UI)
        for slat_y in (33, 39, 45):
            upper.hull(lens.box(254, slat_y, 82, 3.2, wall + 0.024, 0.008), "iron")
        self._upstairs_sash_window(464, 30, 86, 102, lit=True, curtains=True, target=upper)
        # Cozy interior silhouette inside Music Shop upstairs right window: hanging lamp + fern/guitar corner
        z_u = wall + 0.023
        ul_x = lens.at(507, 50, z_u).x
        ul_top = lens.at(507, 30, z_u).y
        ul_sh = lens.at(507, 52, z_u).y
        add_tube(upper, [(ul_x, ul_top, z_u), (ul_x, ul_sh + 0.03, z_u)], 0.0035, "silhouette", sides=5)
        add_lathe(
            upper,
            ul_x,
            z_u,
            [(ul_sh, 0.072), (ul_sh + 0.044, 0.042), (ul_sh + 0.056, 0.014)],
            "silhouette",
            sides=10,
            smooth=True,
        )
        # Silhouette of a standing acoustic guitar leaning gently in the lower-left of the upstairs room
        px_u = lens.metres(z_u)
        gp = lens.at(494, 122, z_u)
        add_ellipsoid(upper, (gp.x, gp.y, z_u), (11 * px_u, 13 * px_u, 0.005), "silhouette", u_segs=10, v_segs=4, rot_xyz=(0, 0, -12))
        add_tube(
            upper,
            [tuple(lens.at(494, 118, z_u)), tuple(lens.at(486, 84, z_u))],
            [3.2 * px_u, 2.4 * px_u],
            "silhouette",
            sides=6,
        )
        add_ellipsoid(
            upper, tuple(lens.at(485, 81, z_u)), (4.5 * px_u, 5.5 * px_u, 0.005), "silhouette", u_segs=8, v_segs=4, rot_xyz=(0, 0, -12)
        )

        # Sculpted stepped Victorian cornice separating upper floor from shopfront (y=154..174)
        y_c_bot = lens.at(640, 174, wall).y
        y_c_mid = lens.at(640, 165, wall).y
        y_c_top = lens.at(640, 155, wall).y
        cornice_prof = [
            (y_c_bot, wall - 0.02),
            (y_c_bot, wall + 0.065),
            (y_c_mid - 0.015, wall + 0.09),
            (y_c_mid + 0.015, wall + 0.13),
            (y_c_top, wall + 0.145),
            (y_c_top + 0.02, wall + 0.12),
            (y_c_top + 0.02, wall - 0.02),
        ]
        add_extruded_profile_x(body, x_left - 0.05, x_right + 0.01, cornice_prof, "cornice", bevel_x=0.014)
        # Subtle cornice soffit dentil blocks (clean crisp hulls to keep triangle count lean)
        for dx_px in range(166, 608, 22):
            body.hull(lens.box(dx_px, 172, 9, 6, wall + 0.072, 0.035), "cornice-deep")
        # Carved console brackets supporting each end of the shopfront cornice
        for bx_px in (160, 598):
            self.px_box(body, bx_px, 174, 16, 26, 0.095, 0.10, "cornice", bevel=0.01)
            self.px_box(body, bx_px + 2, 198, 12, 16, 0.068, 0.07, "cornice-deep", bevel=0.008)

        # --- Green Victorian Shopfront (x=170..600, y=180..518) ---
        # Base shopfront timber carcass (recessed slightly around display window so window has depth)
        # Top spandrel behind fascia
        self.px_box(body, 170, 180, 430, 82, 0.058, 0.062, "shopfront", bevel=0.006)
        # Left pilaster zone, middle pier between window & door, right pier beside door
        self.px_box(body, 170, 260, 26, 258, 0.062, 0.066, "shopfront", bevel=0.006)
        self.px_box(body, 396, 260, 42, 258, 0.062, 0.066, "shopfront", bevel=0.006)
        self.px_box(body, 562, 260, 38, 258, 0.062, 0.066, "shopfront", bevel=0.006)
        # Stallriser below the shop window
        self.px_box(body, 194, 462, 204, 56, 0.062, 0.066, "shopfront", bevel=0.006)

        # Granite base plinth under the shopfront (left, under window, right)
        for px0, pw in ((168, 268), (562, 40)):
            self.px_box(body, px0, 505, pw, 13, 0.078, 0.082, "step", bevel=0.008)

        # Three sculpted timber pilasters framing left, center-divider, and right of shopfront
        for px, pw in ((170, 18), (408, 22), (576, 24)):
            # Pilaster plinth block
            self.px_box(body, px - 2, 488, pw + 4, 20, 0.086, 0.032, "shopfront-deep", bevel=0.007)
            # Pilaster shaft
            self.px_box(body, px, 242, pw, 248, 0.078, 0.024, "shopfront", bevel=0.006)
            # Recessed vertical flute channel inside shaft
            self.px_box(body, px + 5, 256, pw - 10, 220, 0.082, 0.008, "shopfront-deep", bevel=0.004)
            # Moulded pilaster capital under fascia
            self.px_box(body, px - 3, 234, pw + 6, 12, 0.094, 0.04, "shopfront-deep", bevel=0.007)

        # Outer dark ink architectural frame moulding (faithful to STYLE.md frame accent)
        for points in border(170, 180, 430, 338, 4):
            self.front(points, 0.068, 0.014, "frame")

        # --- Fascia signboard & twin vintage brass gooseneck lamps ---
        # Moulded surround frame around the fascia
        self.px_box(body, 176, 184, 418, 54, 0.088, 0.045, "shopfront-deep", bevel=0.009)
        # Main deep slate-green fascia board
        self.px_box(body, 181, 189, 408, 44, 0.104, 0.03, "fascia", bevel=0.007)
        # Crisp gold pinstriped border lines top & bottom of fascia
        for row_y in (193, 228):
            body.hull(lens.box(189, row_y, 392, 2.2, wall + 0.108, 0.006), "sign-gold")
        # Decorative brass corner medallions flanking the fascia lettering
        for mx in (204, 566):
            p = lens.at(mx, 211, wall + 0.108)
            add_ellipsoid(body, (p.x, p.y, p.z), (0.022, 0.022, 0.010), "brass", u_segs=8, v_segs=4)

        room.sign(
            "shop-name",
            "MUSIC SHOP",
            "sign-gold",
            20 * lens.metres(wall),
            tuple(lens.at(385, 213, wall + 0.108)),
            spacing=1.5,
        )

        # Twin vintage brass gooseneck shop lamps above fascia (in their own tight-AABB mesh)
        lamps = self.part("music-shop-lamps")
        for lx_px in (246, 524):
            self._gooseneck_lamp(lx_px, 186, target=lamps)

        # --- Recessed Lit Display Window (x=196..396, y=262..462) in its own tight-AABB mesh ---
        win = self.part("music-shop-window")
        z_back = wall + 0.020
        w_left, w_top = lens.at(196, 262, z_back)[:2]
        w_right, w_bot = lens.at(396, 462, z_back)[:2]
        # Warm glowing interior back panel
        win.plate(
            [(w_left, w_bot, z_back), (w_right, w_bot, z_back),
             (w_right, w_top, z_back), (w_left, w_top, z_back)],
            "window-glow",
            (0, 0, 1),
        )
        # Interior top & side reveals in warmer amber tone
        reveal_front = wall + 0.075
        win.plate(
            [(w_left, w_bot, z_back), (w_left, w_top, z_back),
             (w_left, w_top, reveal_front), (w_left, w_bot, reveal_front)],
            "window-inner",
            (1, 0, 0),
        )
        win.plate(
            [(w_right, w_bot, reveal_front), (w_right, w_top, reveal_front),
             (w_right, w_top, z_back), (w_right, w_bot, z_back)],
            "window-inner",
            (-1, 0, 0),
        )
        win.plate(
            [(w_left, w_top, z_back), (w_right, w_top, z_back),
             (w_right, w_top, reveal_front), (w_left, w_top, reveal_front)],
            "window-inner",
            (0, -1, 0),
        )
        # Interior warm wood display floor / riser shelf at bottom of window
        shelf_top = lens.at(296, 448, z_back).y
        add_bevel_box(
            win,
            (w_left + 0.01, w_bot, z_back),
            (w_right - 0.01, shelf_top, wall + 0.068),
            "fretboard",
            bevel=0.006,
        )
        # Wooden hanging batten bar across upper interior where guitars hang
        batten_y = lens.at(296, 294, z_back).y
        add_bevel_box(
            win,
            (w_left + 0.04, batten_y - 0.025, z_back),
            (w_right - 0.04, batten_y + 0.025, z_back + 0.022),
            "guitar",
            bevel=0.005,
        )

        # Bevelled outer timber window surround frame & upper transom mullion bar
        self.px_box(win, 190, 255, 212, 9, 0.084, 0.066, "frame", bevel=0.008)
        self.px_box(win, 190, 458, 212, 7, 0.084, 0.066, "frame", bevel=0.007)
        self.px_box(win, 190, 255, 8, 210, 0.084, 0.066, "frame", bevel=0.007)
        self.px_box(win, 394, 255, 8, 210, 0.084, 0.066, "frame", bevel=0.007)
        # Delicate Victorian upper transom bar & corner spandrel brackets inside top of window
        self.px_box(win, 196, 281, 200, 3.5, 0.078, 0.016, "frame", bevel=0.003)
        for bx in (260, 332):
            self.px_box(win, bx, 262, 3.5, 21, 0.078, 0.016, "frame", bevel=0.003)

        # Deep chamfered stone/timber window sill with subtle brackets underneath
        self.px_box(win, 184, 463, 224, 10, 0.118, 0.095, "sill", bevel=0.011)
        for sx in (196, 386):
            self.px_box(win, sx, 472, 10, 10, 0.088, 0.04, "cornice-deep", bevel=0.006)

        # Two bevelled recessed stallriser timber panels under the shop window
        for sx0 in (198, 298):
            self.px_box(body, sx0, 476, 94, 28, 0.070, 0.014, "shopfront-deep", bevel=0.005)
            self.px_box(body, sx0 + 7, 481, 80, 18, 0.075, 0.010, "shopfront", bevel=0.005)

        # --- THREE sculpted 3D hero guitars hanging inside the display window ---
        self._sculpted_guitar(228, 298, 424, style="acoustic", body_part="guitar-spruce", rim_part="guitar", yaw_deg=14, target=win)
        self._sculpted_guitar(284, 287, 424, style="acoustic", body_part="guitar", rim_part="fretboard", yaw_deg=-10, target=win)
        self._sculpted_guitar(340, 303, 424, style="electric", body_part="guitar-red", rim_part="headstock", yaw_deg=-15, target=win)

        # Miniature vintage practice amp tucked in the left window corner (on the display shelf)
        amp_x = lens.at(214, 448, z_back + 0.03).x
        add_bevel_box(
            win,
            (amp_x - 0.10, shelf_top, z_back + 0.006),
            (amp_x + 0.10, shelf_top + 0.15, z_back + 0.048),
            "iron",
            bevel=0.008,
        )
        add_bevel_box(
            win,
            (amp_x - 0.082, shelf_top + 0.018, z_back + 0.044),
            (amp_x + 0.082, shelf_top + 0.108, z_back + 0.052),
            "pavement",
            bevel=0.004,
        )
        add_bevel_box(
            win,
            (amp_x - 0.082, shelf_top + 0.115, z_back + 0.045),
            (amp_x + 0.082, shelf_top + 0.138, z_back + 0.052),
            "brass",
            bevel=0.003,
        )
        # Tiny leather carry handle on top of amp & 3 control knobs
        add_tube(
            win,
            [
                (amp_x - 0.048, shelf_top + 0.148, z_back + 0.028),
                (amp_x - 0.042, shelf_top + 0.168, z_back + 0.028),
                (amp_x + 0.042, shelf_top + 0.168, z_back + 0.028),
                (amp_x + 0.048, shelf_top + 0.148, z_back + 0.028),
            ],
            0.0055,
            "iron-dark",
            sides=5,
        )
        for kdx in (-0.045, 0.0, 0.045):
            add_ellipsoid(
                win, (amp_x + kdx, shelf_top + 0.126, z_back + 0.053), (0.007, 0.007, 0.005), "iron-dark", u_segs=6, v_segs=3
            )

        # Framed easel "STRINGS" display card in the window's lower-right corner
        self.px_box(win, 344, 430, 48, 25, 0.068, 0.014, "frame", bevel=0.005)
        self.px_box(win, 347, 433, 42, 19, 0.071, 0.008, "card", bevel=0.003)
        room.sign(
            "shop-strings",
            "STRINGS",
            "poster-red",
            8.8 * lens.metres(wall),
            tuple(lens.at(368, 443, wall + 0.074)),
            spacing=1.1,
        )

    def _gooseneck_lamp(self, x_px: float, y_px: float, target: Body | None = None) -> None:
        """Vintage curved brass gooseneck lamp mounted above the music shop fascia."""
        body, lens, wall = (self.buildings if target is None else target), self.lens, self.wall
        mount = lens.at(x_px, y_px, wall + 0.088)
        # Circular brass wall rose mount
        add_ellipsoid(body, (mount.x, mount.y, mount.z), (0.026, 0.026, 0.014), "brass", u_segs=10, v_segs=5)
        # Graceful arched gooseneck tube curving up, out, and down toward the fascia
        spine = [
            (mount.x, mount.y, mount.z),
            (mount.x, mount.y + 0.03, mount.z + 0.045),
            (mount.x, mount.y + 0.055, mount.z + 0.105),
            (mount.x, mount.y + 0.042, mount.z + 0.160),
            (mount.x, mount.y + 0.005, mount.z + 0.180),
        ]
        add_tube(body, spine, 0.008, "brass", sides=8, smooth=True)
        # Turned flared enamel green shade (with brass collar) & warm glowing bulb
        sx, sy, sz = spine[-1]
        add_lathe(
            body,
            sx,
            sz,
            [
                (sy - 0.056, 0.092),
                (sy - 0.038, 0.076),
                (sy - 0.012, 0.042),
                (sy + 0.016, 0.018),
            ],
            "shopfront-deep",
            sides=12,
            smooth=True,
        )
        add_lathe(
            body,
            sx,
            sz,
            [(sy - 0.060, 0.094), (sy - 0.052, 0.092)],
            "brass",
            sides=12,
            smooth=True,
        )
        add_ellipsoid(body, (sx, sy - 0.058, sz), (0.030, 0.028, 0.030), "bulb", u_segs=10, v_segs=5)

    def _sculpted_guitar(
        self,
        cx_px: float,
        top_px: float,
        bottom_px: float,
        *,
        style: str,
        body_part: str,
        rim_part: str,
        yaw_deg: float = 0.0,
        target: Body | None = None,
    ) -> None:
        """A genuinely 3D sculpted guitar hanging inside the display window, with smooth curved
        figure-8 acoustic or single-cutaway electric silhouette, bevelled rim, neck, headstock,
        six brass tuning pegs, bridge, rosette/pickups, and hanging wall hook."""
        body, lens, wall = (self.buildings if target is None else target), self.lens, self.wall
        z_mid = wall + 0.048
        top_pt = lens.at(cx_px, top_px, z_mid)
        bot_pt = lens.at(cx_px, bottom_px, z_mid)
        total_h = top_pt.y - bot_pt.y
        cx, y_bot = top_pt.x, bot_pt.y

        # Local guitar transform (rotated gently around Y axis by `yaw_deg` for 3D depth)
        ang = math.radians(yaw_deg)
        ca, sa = math.cos(ang), math.sin(ang)

        def gx(lx: float, ly: float, lz: float) -> Point:
            return (cx + lx * ca + lz * sa, y_bot + ly, z_mid - lx * sa + lz * ca)

        # Wall hanger hook behind the headstock
        hook_y = total_h * 0.96
        add_tube(
            body,
            [(cx, y_bot + hook_y, wall + 0.02), (cx, y_bot + hook_y, z_mid + 0.012)],
            0.005,
            "iron",
            sides=6,
        )

        # Dimensions proportional to total height (~0.85–0.95 m)
        body_h = total_h * 0.50
        neck_y0 = body_h * 0.94
        neck_y1 = total_h * 0.87
        head_y1 = total_h * 1.00
        thick = 0.038 if style == "acoustic" else 0.026

        # Silky-smooth guitar contour built via Catmull-Rom spline over classic luthier control points!
        # Coordinates are (x_metres, y_fraction_of_body_h) going CCW starting at bottom center.
        if style == "acoustic":
            # Classic dreadnought / concert figure-8: full circular bottom, smooth waist, rounded shoulders
            ctrl = [
                (0.000, 0.00),
                (0.082, 0.03),
                (0.146, 0.14),
                (0.166, 0.29),
                (0.145, 0.43),
                (0.100, 0.56),  # graceful pinched waist
                (0.126, 0.72),  # rounded upper bout
                (0.116, 0.86),
                (0.068, 0.96),
                (0.000, 1.00),
                (-0.068, 0.96),
                (-0.116, 0.86),
                (-0.126, 0.72),
                (-0.100, 0.56),
                (-0.145, 0.43),
                (-0.166, 0.29),
                (-0.146, 0.14),
                (-0.082, 0.03),
            ]
        else:
            # Classic single-cutaway electric (Les Paul silhouette): lush rounded lower bout,
            # classic bass upper bout on left, crisp curved Florentine cutaway horn on right!
            ctrl = [
                (0.000, 0.00),
                (0.082, 0.03),
                (0.142, 0.15),
                (0.158, 0.30),
                (0.136, 0.45),
                (0.096, 0.57),  # waist
                (0.120, 0.73),  # outer treble horn edge
                (0.106, 0.85),  # horn tip
                (0.072, 0.78),  # cutaway inner dip
                (0.032, 0.93),  # neck joint treble side
                (0.000, 0.99),  # neck heel center
                (-0.064, 0.97),  # full rounded bass upper bout
                (-0.114, 0.87),
                (-0.124, 0.73),
                (-0.096, 0.57),
                (-0.136, 0.45),
                (-0.158, 0.30),
                (-0.142, 0.15),
                (-0.082, 0.03),
            ]

        def catmull_loop(pts: Sequence[tuple[float, float]], subdiv: int = 2) -> list[tuple[float, float]]:
            n = len(pts)
            out: list[tuple[float, float]] = []
            for i in range(n):
                p0 = pts[(i - 1) % n]
                p1 = pts[i]
                p2 = pts[(i + 1) % n]
                p3 = pts[(i + 2) % n]
                for s in range(subdiv):
                    t = s / subdiv
                    t2, t3 = t * t, t * t * t
                    cx_i = 0.5 * (
                        (2 * p1[0])
                        + (-p0[0] + p2[0]) * t
                        + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                        + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
                    )
                    cy_i = 0.5 * (
                        (2 * p1[1])
                        + (-p0[1] + p2[1]) * t
                        + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                        + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
                    )
                    out.append((cx_i, cy_i * body_h))
            return out

        contour = catmull_loop(ctrl, subdiv=2)

        # Loft ONE closed watertight 3D guitar body (guaranteed outward normals!) with arched front pole
        body_cy = body_h * 0.48
        rings: list[list[Point]] = []
        for z_off, shrink in (
            (-thick * 0.50, 0.88),
            (-thick * 0.34, 1.0),
            (thick * 0.34, 1.0),
            (thick * 0.50, 0.91),
        ):
            rings.append([
                gx(px * shrink, body_cy + (py - body_cy) * shrink, z_off)
                for px, py in contour
            ])
        body_faces = add_loft(
            body,
            rings,
            rim_part,
            cap_start=True,
            cap_end=True,
            pole_start=gx(0.0, body_cy, -thick * 0.54),
            pole_end=gx(0.0, body_cy, thick * 0.54),
            smooth=True,
        )
        # Paint front bevel + arched front soundboard with `body_part` while keeping side rim `rim_part`
        front_slot = _ensure_slot(body, body_part)
        front_dir = blender((sa, 0.0, ca)).normalized()
        for f in body_faces:
            if f.normal.dot(front_dir) > 0.35:
                f.material_index = front_slot

        # Front face details (z = thick * 0.54)
        zf = thick * 0.54

        def disc_on_face(
            lx: float, ly: float, rx: float, ry: float, z0: float, z1: float, part: str, sides: int = 20
        ) -> None:
            r0 = [gx(lx + rx * math.cos(2 * math.pi * i / sides), ly + ry * math.sin(2 * math.pi * i / sides), z0) for i in range(sides)]
            r1 = [gx(lx + rx * 0.94 * math.cos(2 * math.pi * i / sides), ly + ry * 0.94 * math.sin(2 * math.pi * i / sides), z1) for i in range(sides)]
            add_loft(
                body,
                [r0, r1],
                part,
                cap_start=True,
                cap_end=True,
                pole_start=gx(lx, ly, z0),
                pole_end=gx(lx, ly, z1),
                smooth=False,
            )

        if style == "acoustic":
            # Silky-smooth 20-sided circular cream rosette ring + dark soundhole!
            sh_y = body_h * 0.62
            disc_on_face(0.0, sh_y, 0.044, 0.044, zf - 0.002, zf + 0.004, "card", sides=20)
            disc_on_face(0.0, sh_y, 0.035, 0.035, zf + 0.002, zf + 0.007, "soundhole", sides=20)
            # Bridge & bone saddle
            br_y = body_h * 0.28
            body.hull(
                [gx(dx, br_y + dy, zf + dz) for dx in (-0.056, 0.056) for dy in (-0.012, 0.012) for dz in (-0.002, 0.010)],
                "headstock",
            )
            body.hull(
                [gx(dx, br_y + dy, zf + dz) for dx in (-0.040, 0.040) for dy in (-0.003, 0.003) for dz in (0.008, 0.013)],
                "strings",
            )
        else:
            # Sleek tucked cream pickguard sitting cleanly INSIDE the electric body contour!
            disc_on_face(0.046, body_h * 0.49, 0.028, 0.055, zf - 0.002, zf + 0.004, "card", sides=16)
            for py_frac in (0.44, 0.66):
                py = body_h * py_frac
                body.hull(
                    [gx(dx, py + dy, zf + dz) for dx in (-0.035, 0.035) for dy in (-0.013, 0.013) for dz in (-0.002, 0.010)],
                    "soundhole",
                )
            # Tune-o-matic brass bridge & tailpiece
            br_y = body_h * 0.28
            body.hull(
                [gx(dx, br_y + dy, zf + dz) for dx in (-0.042, 0.042) for dy in (-0.007, 0.007) for dz in (-0.002, 0.009)],
                "brass",
            )
            # 3 brass tone/volume knobs neatly tucked inside the lower-right bout
            for kx, ky in ((0.062, 0.20), (0.084, 0.27), (0.046, 0.29)):
                disc_on_face(kx, body_h * ky, 0.0095, 0.0095, zf, zf + 0.008, "brass", sides=10)

        # Tapered sculpted guitar neck + dark fretboard + nut + fine strings
        body.hull(
            [
                gx(sx * (0.023 if y == neck_y0 else 0.016), y, dz)
                for y in (neck_y0, neck_y1)
                for sx in (-1, 1)
                for dz in (-0.008, zf + 0.006)
            ],
            "fretboard",
        )
        # Ivory nut at top of fretboard
        body.hull(
            [gx(dx, neck_y1 + dy, zf + dz) for dx in (-0.017, 0.017) for dy in (-0.003, 0.003) for dz in (0.003, 0.010)],
            "strings",
        )
        # Two delicate outer string threads so the dark fretboard still reads crisply
        for s_off in (-0.007, 0.007):
            add_tube(
                body,
                [gx(s_off * 1.4, body_h * 0.28, zf + 0.010), gx(s_off, neck_y1, zf + 0.010)],
                0.0018,
                "strings",
                sides=4,
            )

        # Tapered headstock + 6 brass tuning pegs (3 per side)
        body.hull(
            [
                gx(sx * (0.018 if y == neck_y1 else 0.029), y, dz)
                for y in (neck_y1, head_y1)
                for sx in (-1, 1)
                for dz in (-0.006, 0.012)
            ],
            "headstock",
        )
        for p_idx in range(3):
            py = neck_y1 + (head_y1 - neck_y1) * (0.24 + 0.27 * p_idx)
            hw = 0.018 + 0.011 * (0.24 + 0.27 * p_idx)
            for s in (-1, 1):
                add_ellipsoid(
                    body,
                    gx(s * (hw + 0.013), py, 0.003),
                    (0.010, 0.007, 0.007),
                    "brass-bright",
                    u_segs=6,
                    v_segs=4,
                )

    def shop_door(self) -> None:
        """`hit_shop`: the music shop's sculpted Victorian door, bevelled architrave frame,
        recessed paned glass with hanging OPEN sign, curved brass pull handle, kickplate & step."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        # Bevelled outer architrave frame (strictly inside x=436..564, y=258..518)
        self.px_box(door, 436, 256, 128, 10, 0.092, 0.048, "frame", bevel=0.008)
        self.px_box(door, 436, 258, 9, 260, 0.088, 0.045, "frame", bevel=0.007)
        self.px_box(door, 555, 258, 9, 260, 0.088, 0.045, "frame", bevel=0.007)

        # Main bevelled dark-green door leaf
        self.px_box(door, 444, 265, 112, 251, 0.098, 0.032, "door", bevel=0.006)

        # Recessed warm-glowing upper glazing (x=456..544, y=279..390)
        self.px_box(door, 453, 276, 94, 117, 0.103, 0.014, "shopfront-deep", bevel=0.005)
        door.hull(lens.box(457, 280, 86, 109, wall + 0.105, 0.006), "door-glass")

        # Slender bevelled Victorian glazing bars (2x2 pane cross)
        self.px_box(door, 456, 332, 88, 3.8, 0.111, 0.010, "door", bevel=0.003)
        self.px_box(door, 498, 280, 4.0, 109, 0.111, 0.010, "door", bevel=0.003)

        # Charming hanging "OPEN" plaque with dark frame, hanging cord & brass button hook
        self.px_box(door, 472, 328, 56, 26, 0.112, 0.008, "frame", bevel=0.004)
        self.px_box(door, 475, 331, 50, 20, 0.115, 0.005, "card", bevel=0.003)
        sign = self.room.sign(
            "shop-open",
            "OPEN",
            "poster-red",
            11.5 * lens.metres(wall),
            tuple(lens.at(500, 341, wall + 0.117)),
            spacing=1.3,
        )
        # Hanging string V + brass peg on upper window rail
        hook_pt = lens.at(500, 297, wall + 0.112)
        add_ellipsoid(door, (hook_pt.x, hook_pt.y, hook_pt.z), (0.010, 0.010, 0.007), "brass", u_segs=8, v_segs=4)
        for ax in (479, 521):
            add_tube(
                door,
                [tuple(lens.at(ax, 329, wall + 0.111)), (hook_pt.x, hook_pt.y, hook_pt.z)],
                0.0025,
                "frame",
                sides=5,
            )

        # Lower deeply bevelled fielded timber panel
        self.px_box(door, 456, 404, 88, 90, 0.103, 0.010, "shopfront-deep", bevel=0.006)
        self.px_box(door, 464, 412, 72, 74, 0.110, 0.010, "door", bevel=0.008)

        # Polished brass kickplate along bottom of shop door
        self.px_box(door, 450, 501, 100, 12, 0.105, 0.008, "brass", bevel=0.004)

        # Sculptural curved brass pull handle on bevelled backplate (right stile)
        self.px_box(door, 531, 396, 11, 44, 0.106, 0.008, "brass", bevel=0.004)
        hx = lens.at(536.5, 418, wall + 0.106).x
        hy_top = lens.at(536.5, 402, wall + 0.106).y
        hy_bot = lens.at(536.5, 434, wall + 0.106).y
        hz = wall + 0.106
        handle_spine = [
            (hx, hy_top, hz),
            (hx, hy_top, hz + 0.030),
            (hx, hy_top - 0.025, hz + 0.044),
            (hx, (hy_top + hy_bot) * 0.5, hz + 0.046),
            (hx, hy_bot + 0.025, hz + 0.044),
            (hx, hy_bot, hz + 0.030),
            (hx, hy_bot, hz),
        ]
        add_tube(door, handle_spine, 0.0085, "brass-bright", sides=8, smooth=True)

        # Twin cylindrical brass door hinges along left jamb
        for hy_px in (306, 466):
            hp = lens.at(445, hy_px, wall + 0.100)
            add_tube(
                door,
                [(hp.x, hp.y - 0.036, hp.z), (hp.x, hp.y + 0.036, hp.z)],
                0.007,
                "brass",
                sides=8,
            )

        # Chamfered bullnose stone doorstep
        step = lens.at(430, 518, wall)
        end = lens.at(570, 518, wall)
        add_bevel_box(door, (step.x, 0.0, wall), (end.x, 0.056, wall + 0.17), "step", bevel=0.012)
        leaf = door.finish("shop-door")
        self.room.hotspot("shop", leaf, sign)
        self.room.leaf(leaf, ["door"], carry=(sign,), beyond="warm")

    # --- The house next door: the Song Master's flat. -----------------------------------------

    def house(self) -> None:
        """The brick house: full 3D townhouse massing, roof, party-wall parapet, stone plinth,
        corner quoins, stone string course, relief brickwork, cylindrical cast-iron downpipe with
        hopper & brackets, sculpted upstairs sash windows with draped curtains, window box, and
        the Song Master conducting at his window."""
        lens, wall = self.lens, self.wall
        body = self.part("house-shell")
        x_left = lens.at(620, 518, wall).x
        x_right = lens.at(ROW_RIGHT, 518, wall).x
        y_eave = lens.at(640, -140, wall).y

        # Full-depth brick house volume + pitched slate roof & chimney
        body.hull(box((x_left, 0.0, wall - BUILDING_DEPTH), (x_right, y_eave, wall)), "brick")
        self._pitched_roof(
            x_left,
            x_right,
            y_eave,
            ridge_rise=1.46,
            z_front=wall,
            z_back=wall - BUILDING_DEPTH,
            gable_part="brick",
            chimney_x=x_right - 0.68,
        )
        # Victorian terraced party-wall firewall parapet matching roof pitch cleanly (+0.18m proud)
        z_mid = wall - BUILDING_DEPTH * 0.5
        add_extruded_profile_x(
            self.part("roofs"),
            x_left - 0.10,
            x_left + 0.10,
            [
                (y_eave - 0.04, wall + 0.16),
                (y_eave + 0.20, wall + 0.16),
                (y_eave + 1.66, z_mid),
                (y_eave + 0.20, wall - BUILDING_DEPTH - 0.16),
                (y_eave - 0.04, wall - BUILDING_DEPTH - 0.16),
            ],
            "stone",
            bevel_x=0.015,
        )

        # Right side wall architectural details (visible down the right side street!)
        side_x = x_right
        add_bevel_box(
            body, (side_x - 0.01, 0.0, wall - BUILDING_DEPTH), (side_x + 0.04, 0.42, wall), "stone", 0.012
        )
        add_bevel_box(
            body,
            (side_x - 0.01, lens.at(ROW_RIGHT, 224, wall).y, wall - BUILDING_DEPTH),
            (side_x + 0.05, lens.at(ROW_RIGHT, 214, wall).y, wall + 0.04),
            "stone",
            0.01,
        )
        for i, sz in enumerate((wall - 1.9, wall - 4.3, wall - 6.3)):
            lit = i == 1
            add_bevel_box(body, (side_x - 0.01, 2.58, sz - 0.36), (side_x + 0.03, 3.48, sz + 0.36), "window-frame", 0.008)
            body.hull(
                box((side_x + 0.02, 2.65, sz - 0.29), (side_x + 0.036, 3.41, sz + 0.29)),
                "window-glow" if lit else "dark-pane",
            )
            add_bevel_box(body, (side_x - 0.01, 2.50, sz - 0.42), (side_x + 0.09, 2.58, sz + 0.42), "sill", 0.01)

        # Stone masonry base plinth along bottom of brick house (flanking flat-door)
        self.px_box(body, 620, 498, 72, 20, 0.042, 0.05, "stone-shade", bevel=0.008)
        self.px_box(body, 822, 498, ROW_RIGHT - 822, 20, 0.042, 0.05, "stone-shade", bevel=0.008)
        # Subtle bevelled stone capping lip on top of plinth
        self.px_box(body, 620, 494, 72, 5, 0.050, 0.055, "stone", bevel=0.005)
        self.px_box(body, 822, 494, ROW_RIGHT - 822, 5, 0.050, 0.055, "stone", bevel=0.005)

        # Alternating bevelled stone quoins along right corner & dividing party line (lean chamfer)
        for q_idx, qy in enumerate(range(12, 488, 28)):
            qw = 20 if q_idx % 2 == 0 else 13
            self.px_chamfer(body, ROW_RIGHT - qw + 1, qy, qw, 20, 0.020, 0.028, "stone-shade", bevel=0.006)
            if qy < 150 or qy > 224:
                self.px_chamfer(body, 620, qy, qw - 2, 20, 0.018, 0.024, "stone-shade", bevel=0.006)

        # Sculpted horizontal stone belt/string course wrapping seamlessly into right side wall!
        self.px_box(body, 619, 214, ROW_RIGHT - 619 + 7, 11, 0.056, 0.065, "stone", bevel=0.009)
        self.px_box(body, 620, 224, ROW_RIGHT - 620 + 5, 5, 0.036, 0.045, "stone-shade", bevel=0.005)

        # Stepped stone roof cornice at top of brick house (y=-20..-4)
        self.px_box(body, 616, -22, ROW_RIGHT - 610, 15, 0.115, 0.125, "cornice", bevel=0.012)
        for dx_px in range(632, ROW_RIGHT - 10, 24):
            body.hull(lens.box(dx_px, -7, 9, 6, wall + 0.070, 0.035), "cornice-deep")

        # Subtle mortar courses + curated relief accent bricks for handcrafted warmth
        for row in range(64, 480, 64):
            if row == 256:
                continue
            self.front(rect(620, row - 1, ROW_RIGHT - 620, 2), 0.003, 0.008, "mortar", body=body)
        for bx, by, part in (
            (638, 92, "brick-warm"),
            (780, 74, "mortar"),
            (802, 146, "brick-warm"),
            (968, 86, "brick-warm"),
            (656, 250, "brick-warm"),
            (726, 246, "mortar"),
            (840, 258, "brick-warm"),
            (912, 242, "mortar"),
            (956, 294, "brick-warm"),
            (646, 336, "mortar"),
            (886, 344, "brick-warm"),
            (948, 366, "mortar"),
            (642, 412, "brick-warm"),
            (896, 434, "brick-warm"),
            (960, 444, "mortar"),
            (650, 462, "mortar"),
            (844, 468, "brick-warm"),
            (924, 470, "mortar"),
        ):
            self.px_chamfer(body, bx, by, 28, 12, 0.011, 0.014, part, bevel=0.004)

        # True cylindrical cast-iron downpipe at x=1008 in its own tight-AABB mesh
        self._drainpipe(1008)

        # Two sculpted upstairs sash windows (each in its own tight-AABB mesh!)
        w_left = self.part("house-window-left")
        w_right = self.part("house-window-right")
        self._upstairs_sash_window(660, 40, 90, 120, lit=True, curtains=True, window_box=True, target=w_left)
        self._upstairs_sash_window(860, 40, 90, 120, lit=True, curtains=True, window_box=False, target=w_right)

        # Left upstairs window cozy flat interior silhouette: vintage dome lampshade + upright piano
        # with open music book silhouette and a slender metronome!
        z_sil = wall + 0.023
        lp_x = lens.at(705, 58, z_sil).x
        lp_top = lens.at(705, 40, z_sil).y
        lp_shade = lens.at(705, 65, z_sil).y
        add_tube(w_left, [(lp_x, lp_top, z_sil), (lp_x, lp_shade + 0.05, z_sil)], 0.004, "silhouette", sides=5)
        add_lathe(
            w_left,
            lp_x,
            z_sil,
            [(lp_shade, 0.095), (lp_shade + 0.052, 0.052), (lp_shade + 0.068, 0.018)],
            "silhouette",
            sides=10,
            smooth=True,
        )
        # Upright piano top & open tilted sheet-music folio + slender pyramid metronome
        self.front(rect(676, 130, 56, 29), 0.023, 0.004, "silhouette", body=w_left)
        self.front([(684, 116), (703, 120), (703, 132), (684, 130)], 0.023, 0.004, "silhouette", body=w_left)
        self.front([(706, 120), (724, 115), (724, 130), (706, 132)], 0.023, 0.004, "silhouette", body=w_left)
        # Metronome silhouette perched on piano corner
        self.front([(678, 130), (684, 130), (681, 112)], 0.023, 0.004, "silhouette", body=w_left)

        # Right upstairs window: sculpted unmistakable Song Master rat silhouette conducting!
        self._song_master_silhouette(w_right)

    def _drainpipe(self, x_px: float) -> None:
        """Cylindrical cast-iron rainwater downpipe with decorative hopper head, swan-neck bend,
        wall collar brackets, and curved discharge shoe at pavement level."""
        body, lens, wall = self.part("house-drainpipe"), self.lens, self.wall
        px = lens.at(x_px, 260, wall + 0.065).x
        z_pipe = wall + 0.062
        y_top = lens.at(x_px, -16, z_pipe).y
        y_hop_bot = lens.at(x_px, 16, z_pipe).y
        y_bend_end = lens.at(x_px, 46, z_pipe).y

        # Moulded cast-iron hopper head near cornice
        add_bevel_box(
            body,
            (px - 0.095, y_hop_bot + 0.08, wall + 0.01),
            (px + 0.095, y_top, wall + 0.14),
            "drainpipe",
            bevel=0.012,
        )
        add_bevel_box(
            body,
            (px - 0.112, y_top - 0.045, wall + 0.01),
            (px + 0.112, y_top + 0.012, wall + 0.158),
            "iron",
            bevel=0.010,
        )
        add_bevel_box(
            body,
            (px - 0.065, y_hop_bot, wall + 0.02),
            (px + 0.065, y_hop_bot + 0.09, wall + 0.12),
            "drainpipe",
            bevel=0.010,
        )

        # Swan-neck bend from hopper down to main vertical pipe + curved discharge shoe at pavement
        pipe_spine = [
            (px, y_hop_bot + 0.01, wall + 0.085),
            (px, (y_hop_bot + y_bend_end) * 0.5, wall + 0.072),
            (px, y_bend_end, z_pipe),
            (px, 0.24, z_pipe),
            (px, 0.14, z_pipe + 0.018),
            (px, 0.07, z_pipe + 0.062),
            (px, 0.045, z_pipe + 0.095),
        ]
        add_tube(body, pipe_spine, 0.036, "drainpipe", sides=10, smooth=True)

        # Five cast-iron pipe mounting collars & wall lugs down the brick face
        for cy_px in (90, 195, 305, 410, 488):
            cy = lens.at(x_px, cy_px, z_pipe).y
            add_lathe(
                body,
                px,
                z_pipe,
                [(cy - 0.028, 0.044), (cy - 0.018, 0.049), (cy + 0.018, 0.049), (cy + 0.028, 0.044)],
                "iron",
                sides=10,
                smooth=True,
            )
            add_bevel_box(
                body,
                (px - 0.072, cy - 0.018, wall),
                (px + 0.072, cy + 0.018, z_pipe + 0.01),
                "iron",
                bevel=0.005,
            )

    def _song_master_silhouette(self, target: Body | None = None) -> None:
        """The Song Master conducting at his upstairs window (`x=860..950, y=40..160`): smoothly
        sculpted stooped wise old rat with big round ears, pointed snout, whiskers, raised arm,
        tapered baton, and a slender music stand corner."""
        body, lens, wall = (self.buildings if target is None else target), self.lens, self.wall
        z = wall + 0.024
        px_m = lens.metres(z)

        def pt(x: float, y: float, dz: float = 0.0) -> Point:
            p = lens.at(x, y, z)
            return (p.x, p.y, z + dz)

        # Stooped hunched rat torso & cardigan shoulders (shifted 4px left so BOTH ears & snout
        # clear the center vertical muntin bar cleanly!)
        add_ellipsoid(body, pt(902, 150), (19 * px_m, 20 * px_m, 0.008), "silhouette", u_segs=12, v_segs=6, rot_xyz=(0, 0, 14))
        add_ellipsoid(body, pt(897, 132), (14 * px_m, 13 * px_m, 0.008), "silhouette", u_segs=10, v_segs=5)
        # Forward-stooped rat head & iconic pointed snout (cleanly inside lower-left pane!)
        add_ellipsoid(body, pt(890, 118), (12.5 * px_m, 10.5 * px_m, 0.008), "silhouette", u_segs=12, v_segs=5, rot_xyz=(0, 0, 18))
        # Tapered pointed rat snout & nose tip
        add_tube(
            body,
            [pt(886, 118), pt(877, 122), pt(869, 125)],
            [7.8 * px_m, 4.8 * px_m, 2.2 * px_m],
            "silhouette",
            sides=8,
            smooth=True,
        )
        # Big iconic round rat ears clearly framed in the golden pane (zero muntin overlap!)
        add_ellipsoid(body, pt(886, 104), (6.5 * px_m, 7.5 * px_m, 0.007), "silhouette", u_segs=10, v_segs=4, rot_xyz=(0, 0, 14))
        add_ellipsoid(body, pt(898, 107), (6.5 * px_m, 7.5 * px_m, 0.008), "silhouette", u_segs=10, v_segs=4, rot_xyz=(0, 0, -10))
        # Delicate rat whiskers catching the golden window glow
        for dy in (-3.2, 0.5, 3.8):
            add_tube(
                body,
                [pt(872, 124), pt(865, 124 + dy)],
                0.0018,
                "silhouette",
                sides=4,
            )
        # Expressive raised conducting arm (shoulder -> bent elbow -> raised paw)
        add_tube(
            body,
            [pt(912, 141), pt(925, 130), pt(931, 112)],
            [5.6 * px_m, 4.5 * px_m, 3.5 * px_m],
            "silhouette",
            sides=8,
            smooth=True,
        )
        # Sleek tapered conductor's baton sweeping cleanly upward inside the golden pane!
        add_tube(
            body,
            [pt(928, 114), pt(932, 68)],
            [2.6 * px_m, 1.3 * px_m],
            "silhouette",
            sides=6,
            smooth=True,
        )
        # Hint of his vintage music stand on the left edge of the window
        add_tube(body, [pt(872, 159), pt(872, 139)], 2.0 * px_m, "silhouette", sides=5)
        self.front([(863, 134), (880, 142), (878, 147), (862, 139)], 0.024, 0.005, "silhouette", body=body)

    def flat_door(self) -> None:
        """`hit_flat-door`: the Song Master's sculpted green townhouse door with stone hood lintel
        and corbels, four deeply bevelled fielded panels, brass ring door knocker, letterbox,
        lathed spherical doorknob, hinges, and bullnose stone step."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        # Sculpted stepped stone hood lintel + twin side corbels (strictly within hotspot footprint)
        self.px_box(door, 690, 275, 132, 15, 0.072, 0.078, "lintel", bevel=0.011)
        self.px_box(door, 686, 272, 140, 6, 0.090, 0.095, "cornice", bevel=0.008)
        for cx in (694, 808):
            self.px_box(door, cx, 289, 10, 12, 0.062, 0.065, "stone-shade", bevel=0.006)

        # Bevelled dark timber surround jambs & head
        self.px_box(door, 696, 290, 120, 9, 0.056, 0.060, "frame", bevel=0.007)
        self.px_box(door, 696, 290, 9, 228, 0.056, 0.060, "frame", bevel=0.007)
        self.px_box(door, 807, 290, 9, 228, 0.056, 0.060, "frame", bevel=0.007)

        # Main rich green bevelled townhouse door leaf
        self.px_box(door, 703, 296, 106, 220, 0.068, 0.036, "green-door", bevel=0.006)

        # Four deeply bevelled 3D fielded Victorian door panels
        for y, h in ((309, 82), (412, 90)):
            for x in (713, 761):
                self.px_box(door, x, y, 38, h, 0.073, 0.010, "door-panel", bevel=0.005)
                self.px_box(door, x + 6, y + 7, 26, h - 14, 0.080, 0.010, "green-door", bevel=0.007)

        # Sculpted brass ring door knocker centered on upper middle stile
        kn = lens.at(756, 344, wall + 0.074)
        add_ellipsoid(door, (kn.x, kn.y + 0.022, kn.z), (0.018, 0.024, 0.010), "brass", u_segs=8, v_segs=5)
        ring_pts = [
            (
                kn.x + 0.030 * math.cos(2 * math.pi * i / 12),
                kn.y - 0.014 + 0.030 * math.sin(2 * math.pi * i / 12),
                kn.z + 0.010,
            )
            for i in range(13)
        ]
        add_tube(door, ring_pts, 0.0065, "brass-bright", sides=6, cap_start=False, cap_end=False)

        # Sculpted bevelled brass letterbox with projecting rain lip
        self.px_box(door, 734, 396, 44, 11, 0.076, 0.012, "brass", bevel=0.004)
        self.px_box(door, 739, 399, 34, 5, 0.081, 0.008, "brass-bright", bevel=0.003)

        # Turned spherical brass doorknob on circular brass rose + keyhole escutcheon
        kp = lens.at(797, 412, wall + 0.070)
        # Circular backplate rose
        add_ellipsoid(door, (kp.x, kp.y, kp.z), (0.024, 0.024, 0.008), "brass", u_segs=10, v_segs=4)
        # Neck stem + rounded brass knob sphere
        add_tube(door, [(kp.x, kp.y, kp.z), (kp.x, kp.y, kp.z + 0.034)], [0.012, 0.009], "brass", sides=8)
        add_ellipsoid(door, (kp.x, kp.y, kp.z + 0.044), (0.022, 0.022, 0.018), "brass-bright", u_segs=10, v_segs=6)
        # Tiny brass keyhole plate beneath knob
        self.px_box(door, 795, 424, 5, 9, 0.073, 0.006, "brass", bevel=0.002)

        # Twin brass door hinges along left jamb
        for hy_px in (322, 474):
            hp = lens.at(704, hy_px, wall + 0.070)
            add_tube(
                door,
                [(hp.x, hp.y - 0.032, hp.z), (hp.x, hp.y + 0.032, hp.z)],
                0.0065,
                "brass",
                sides=8,
            )

        # Chamfered bullnose stone doorstep
        step = lens.at(688, 518, wall)
        end = lens.at(824, 518, wall)
        add_bevel_box(door, (step.x, 0.0, wall), (end.x, 0.056, wall + 0.155), "step", bevel=0.012)
        leaf = door.finish("flat-door")
        self.room.hotspot("flat-door", leaf)
        self.room.leaf(leaf, ["green-door"], beyond="warm")

    def intercom(self) -> None:
        """`hit_intercom`: the sculpted brass buzzer by the Song Master's door (strictly within
        x=838..868, y=380..426), with dark backing frame, bevelled brass plate, corner rivets,
        recessed louvre speaker grille, turned button bezel & dome button, and embossed S.M."""
        lens, wall = self.lens, self.wall
        buzzer = self.room.body()

        # Dark chamfered mounting plate behind brass faceplate
        self.px_box(buzzer, 837, 379, 32, 48, 0.036, 0.040, "iron", bevel=0.005)
        # Thick bevelled solid brass faceplate (catches crisp highlight & warm right/bottom bevel!)
        self.px_box(buzzer, 839, 381, 28, 44, 0.050, 0.020, "intercom", bevel=0.006)
        # Subtle recessed right trim shadow edge for extra metallic pop
        self.px_box(buzzer, 864, 382, 3, 42, 0.049, 0.016, "intercom-shade", bevel=0.003)

        # Four tiny brass corner rivets
        for rx, ry in ((842, 384), (864, 384), (842, 422), (864, 422)):
            rp = lens.at(rx, ry, wall + 0.051)
            add_ellipsoid(buzzer, (rp.x, rp.y, rp.z), (0.0045, 0.0045, 0.0035), "intercom-shade", u_segs=6, v_segs=3)

        # Sculpted speaker grille louvre slots (3 crisp recessed bars + tiny overhanging brass lip)
        self.px_box(buzzer, 843, 383, 20, 2.5, 0.055, 0.008, "intercom-shade", bevel=0.002)
        for row in (386, 389.5, 393):
            buzzer.hull(lens.box(845, row, 16, 1.8, wall + 0.052, 0.004), "button")

        # Turned bevelled brass button collar + protruding dark glossy push-button dome
        bp = lens.at(853, 402, wall + 0.051)
        add_ellipsoid(buzzer, (bp.x, bp.y, bp.z), (0.034, 0.034, 0.009), "intercom-shade", u_segs=10, v_segs=4)
        add_ellipsoid(buzzer, (bp.x, bp.y, bp.z + 0.008), (0.024, 0.024, 0.014), "button", u_segs=10, v_segs=5)

        # Embossed S.M. nameplate initials
        initials = self.room.sign(
            "intercom-initials",
            "S.M.",
            "button",
            7.2 * lens.metres(wall),
            tuple(lens.at(853, 417, wall + 0.052)),
            spacing=1.15,
        )
        self.room.hotspot("intercom", buzzer.finish("intercom"), initials)

    def co_op_door(self) -> None:
        """The upstairs flats' street door, right of the Song Master's intercom (within
        x=884..996, y=236..532): a teal-and-cream doorway with a `No. 7` fascia, lit glass, a
        brass push bar and a stone step. It was the Co-op's doorway (#346) until the Co-op got
        its own storefront along the street; it has no hotspot now."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        # Co-op timber fascia signboard over the doorway (framed in dark timber & Sign gold)
        self.px_box(door, 882, 260, 116, 30, 0.082, 0.088, "coop-fascia", bevel=0.008)
        self.px_box(door, 880, 256, 120, 5, 0.094, 0.098, "cornice", bevel=0.005)
        self.px_box(door, 880, 289, 120, 4, 0.088, 0.092, "sign-gold", bevel=0.004)
        self.room.sign(
            "side-door-sign",
            "No. 7",
            "sign-gold",
            14.0 * lens.metres(wall),
            tuple(lens.at(940, 275, wall + 0.090)),
            spacing=1.15,
        )

        # Shopfront surround: teal-painted jambs, head and transom bar
        self.px_box(door, 890, 293, 100, 9, 0.056, 0.060, "coop-fascia", bevel=0.006)
        self.px_box(door, 890, 293, 9, 225, 0.056, 0.060, "coop-fascia", bevel=0.006)
        self.px_box(door, 981, 293, 9, 225, 0.056, 0.060, "coop-fascia", bevel=0.006)
        self.px_box(door, 899, 326, 82, 6, 0.060, 0.050, "coop-fascia", bevel=0.005)

        # Warm lit transom fanlight above the supermarket door
        self.px_box(door, 900, 301, 80, 25, 0.042, 0.020, "window-glow", bevel=0.003)
        for gx in (926, 954):
            self.px_box(door, gx, 301, 3, 25, 0.048, 0.010, "coop-cream", bevel=0.002)

        # Supermarket door leaf: dark teal-green lower kick panel + warm lit upper display glass
        self.px_box(door, 899, 332, 82, 184, 0.066, 0.034, "coop-fascia", bevel=0.006)
        # Upper warm-glowing glass pane with cream muntins and tiny OPEN card
        self.px_box(door, 908, 342, 64, 90, 0.072, 0.012, "window-glow", bevel=0.004)
        self.px_box(door, 938, 342, 4, 90, 0.077, 0.008, "coop-cream", bevel=0.002)
        self.px_box(door, 908, 385, 64, 4, 0.077, 0.008, "coop-cream", bevel=0.002)
        # Lower cream fielded panel & brass kick-plate
        self.px_box(door, 908, 444, 64, 54, 0.072, 0.010, "coop-cream", bevel=0.005)
        self.px_box(door, 914, 450, 52, 42, 0.078, 0.008, "spray-teal", bevel=0.004)
        self.px_box(door, 902, 504, 76, 11, 0.072, 0.006, "brass", bevel=0.002)

        # Horizontal brass supermarket push-bar handle across the middle rail
        pl = lens.at(909, 438, wall + 0.088)
        pr = lens.at(971, 438, wall + 0.088)
        add_tube(door, [(pl.x, pl.y, pl.z), (pr.x, pr.y, pr.z)], [0.011, 0.011], "brass-bright", sides=8)
        for px_e in (pl.x, pr.x):
            add_tube(door, [(px_e, pl.y, wall + 0.066), (px_e, pl.y, pl.z)], [0.009, 0.009], "brass", sides=6)

        # Chamfered bullnose stone doorstep
        step = lens.at(886, 518, wall)
        end = lens.at(994, 518, wall)
        add_bevel_box(door, (step.x, 0.0, wall), (end.x, 0.056, wall + 0.155), "step", bevel=0.012)
        # The Co-op moved to its own storefront along the street (`_shopfront`): this is now the
        # upstairs flats' street door, with no hotspot.
        door.finish("side-door")

    # --- Storytelling street details. ----------------------------------------------------------

    def street_details(self) -> None:
        """Grounded street-life details clear of all walkable, entity, and hotspot zones, each in
        its own tight-AABB mesh: Victorian party-wall lantern, hanging iron music sign with
        continuous 360° gold trim, terracotta planter, drainpipe ivy, cellar vent & gig poster."""
        lens, wall = self.lens, self.wall

        # 1. Victorian cast-iron wall-mounted street lantern at the party wall (x=620, y=236..286)
        lantern = self.part("street-lantern")
        lp = lens.at(620, 260, wall + 0.02)
        lx, ly, lz = lp.x, lp.y, wall + 0.02
        add_bevel_box(lantern, (lx - 0.032, ly - 0.11, wall), (lx + 0.032, ly + 0.11, wall + 0.028), "iron", bevel=0.005)
        arm_end = (lx, ly + 0.08, lz + 0.24)
        add_tube(
            lantern,
            [(lx, ly - 0.07, lz), (lx, ly + 0.02, lz + 0.11), (lx, ly + 0.09, lz + 0.18), arm_end],
            0.009,
            "iron",
            sides=6,
        )
        add_tube(
            lantern,
            [(lx, ly - 0.09, lz + 0.01), (lx, ly - 0.04, lz + 0.09), (lx, ly + 0.03, lz + 0.16)],
            0.006,
            "iron",
            sides=6,
        )
        cx, cy, cz = arm_end[0], arm_end[1] - 0.15, arm_end[2]
        add_lathe(
            lantern,
            cx,
            cz,
            [(cy - 0.055, 0.010), (cy - 0.025, 0.032), (cy, 0.058)],
            "iron",
            sides=6,
            smooth=False,
        )
        add_lathe(
            lantern,
            cx,
            cz,
            [(cy, 0.052), (cy + 0.145, 0.084)],
            "bulb",
            sides=6,
            smooth=False,
        )
        for i in range(6):
            a = 2 * math.pi * i / 6
            add_tube(
                lantern,
                [
                    (cx + 0.057 * math.cos(a), cy, cz + 0.057 * math.sin(a)),
                    (cx + 0.090 * math.cos(a), cy + 0.148, cz + 0.090 * math.sin(a)),
                ],
                0.005,
                "iron",
                sides=4,
                smooth=False,
            )
        add_lathe(
            lantern,
            cx,
            cz,
            [
                (cy + 0.142, 0.112),
                (cy + 0.162, 0.095),
                (cy + 0.215, 0.040),
                (cy + 0.238, 0.024),
                (cy + 0.268, 0.005),
            ],
            "iron",
            sides=6,
            smooth=False,
        )

        # 2. Hanging wrought-iron Music Shop sign on the left corner (clean 360° gold oval border!)
        hsign = self.part("shop-hanging-sign")
        sx = lens.at(ROW_LEFT, 200, wall).x
        sy = lens.at(ROW_LEFT, 200, wall).y
        sz = wall - 0.06
        add_tube(hsign, [(sx + 0.02, sy, sz), (sx - 0.44, sy, sz)], 0.011, "iron", sides=6)
        add_tube(
            hsign,
            [(sx + 0.02, sy - 0.22, sz), (sx - 0.14, sy - 0.10, sz), (sx - 0.28, sy, sz)],
            0.007,
            "iron",
            sides=6,
        )
        add_ellipsoid(hsign, (sx - 0.45, sy, sz), (0.020, 0.020, 0.012), "brass", u_segs=8, v_segs=4)
        for dx in (-0.14, -0.32):
            add_tube(hsign, [(sx + dx, sy, sz), (sx + dx, sy - 0.07, sz)], 0.004, "iron", sides=4)
        sign_cx, sign_cy = sx - 0.23, sy - 0.21
        # Flat-faced bevelled oval sign medallion (watertight loft along Z so faces stay cleanly layered!)
        oval_n = 16
        def oval_ring(rx: float, ry: float, z: float) -> list[Point]:
            return [
                (sign_cx + rx * math.cos(2 * math.pi * i / oval_n),
                 sign_cy + ry * math.sin(2 * math.pi * i / oval_n),
                 z)
                for i in range(oval_n)
            ]
        # Outer dark green bevelled disc
        add_loft(
            hsign,
            [
                oval_ring(0.155, 0.135, sz - 0.016),
                oval_ring(0.168, 0.148, sz - 0.008),
                oval_ring(0.168, 0.148, sz + 0.008),
                oval_ring(0.155, 0.135, sz + 0.016),
            ],
            "fascia",
            smooth=True,
        )
        # Continuous 360° tubular gold border ring on both front & back faces!
        for z_side in (-0.017, 0.017):
            ring_pts = oval_ring(0.138, 0.118, sz + z_side)
            ring_pts.append(ring_pts[0])
            add_tube(hsign, ring_pts, 0.0065, "sign-gold", sides=5, cap_start=False, cap_end=False)
            # Stylized golden eighth-note emblem centered cleanly inside the oval
            add_ellipsoid(
                hsign, (sign_cx - 0.025, sign_cy - 0.040, sz + z_side + (0.003 if z_side > 0 else -0.003)),
                (0.030, 0.022, 0.005), "sign-gold", u_segs=8, v_segs=4, rot_xyz=(0, 0, 22)
            )
            add_tube(
                hsign,
                [
                    (sign_cx - 0.002, sign_cy - 0.036, sz + z_side),
                    (sign_cx - 0.002, sign_cy + 0.060, sz + z_side),
                    (sign_cx + 0.044, sign_cy + 0.038, sz + z_side),
                    (sign_cx + 0.035, sign_cy + 0.008, sz + z_side),
                ],
                0.008,
                "sign-gold",
                sides=5,
            )

        # 3. Sculpted terracotta planter with lush curved stylised greenery right of party wall (x=656)
        planter = self.part("street-planter")
        pot_x = lens.at(656, 518, wall + 0.14).x
        pot_z = wall + 0.15
        add_lathe(
            planter,
            pot_x,
            pot_z,
            [
                (0.0, 0.102),
                (0.03, 0.108),
                (0.20, 0.138),
                (0.24, 0.150),
                (0.285, 0.154),
                (0.290, 0.132),
            ],
            "terracotta",
            sides=12,
            smooth=True,
        )
        add_ellipsoid(planter, (pot_x, 0.278, pot_z), (0.125, 0.022, 0.125), "soil", u_segs=10, v_segs=4)
        for i in range(9):
            ang = 2 * math.pi * i / 9 + 0.2
            tilt = 22 + 12 * (i % 2)
            r_off = 0.065 if i % 2 == 0 else 0.095
            lx_p = pot_x + r_off * math.cos(ang)
            lz_p = pot_z + r_off * math.sin(ang) * 0.72
            ly_p = 0.36 + 0.06 * (i % 3)
            add_ellipsoid(
                planter,
                (lx_p, ly_p, lz_p),
                (0.068, 0.050, 0.056),
                "leaf" if i % 2 == 0 else "stem",
                u_segs=8,
                v_segs=5,
                rot_xyz=(tilt * math.sin(ang), math.degrees(ang), -tilt * math.cos(ang)),
            )
        add_ellipsoid(planter, (pot_x, 0.44, pot_z), (0.082, 0.072, 0.068), "leaf", u_segs=9, v_segs=5)

        # 4. Delicate climbing ivy vine hugging the lower drainpipe (in house-drainpipe mesh)
        pipe_body = self.part("house-drainpipe")
        px = lens.at(1008, 450, wall + 0.062).x
        z_p = wall + 0.062
        ivy_spine: list[Point] = []
        for k in range(11):
            t = k / 10.0
            iy = 0.14 + 0.95 * t
            a = t * 2.8 * math.pi
            ivy_spine.append((px + 0.044 * math.cos(a), iy, z_p + 0.044 * math.sin(a)))
        add_tube(pipe_body, ivy_spine, 0.007, "stem", sides=5, smooth=True)
        for k in range(1, 10):
            vx, vy, vz = ivy_spine[k]
            side_x = 1 if k % 2 == 0 else -1
            add_ellipsoid(
                pipe_body,
                (vx + side_x * 0.028, vy + 0.012, max(wall + 0.03, vz + 0.020)),
                (0.032, 0.022, 0.014),
                "leaf" if k % 3 != 0 else "stem",
                u_segs=7,
                v_segs=4,
                rot_xyz=(18, side_x * 24, side_x * 28),
            )

        # 5. (The cellar grate that was here, x=908..952, gave way to the Mayor's office door.)

        # 6. Small tasteful framed concert poster on the narrow green pier between window & shop door
        shop_body = self.part("music-shop-shell")
        self.px_chamfer(shop_body, 408, 290, 22, 34, 0.084, 0.008, "frame", bevel=0.003)
        self.px_chamfer(shop_body, 410, 292, 18, 30, 0.086, 0.005, "poster-violet", bevel=0.002)
        shop_body.hull(lens.box(412, 296, 14, 5, wall + 0.088, 0.003), "sign-gold")
        shop_body.hull(lens.box(413, 305, 12, 12, wall + 0.088, 0.003), "card")

    # --- The side streets and the city beyond, in the depth ramp. ------------------------------

    # --- The longer street: shopfronts on the blocks across the side streets. ----------------

    def shopfronts(self) -> None:
        """The street runs on past the side streets, so the camera follows the player along it:
        on the terrace across each side street, two shopfronts in the music shop's language (stone
        pilasters, a cornice, a lettered fascia, a lit display window with its goods, a half-glazed
        door, a stall riser) under first-floor sash windows. Each is the hit area `hit_<id>` for a
        hotspot: the charity shop the second-hand rail stands outside, a laundrette, the Co-op's
        storefront (`hit_co-op`, its door into the shop) and a bakery."""
        left_face = self.lens.at(ROW_LEFT, 518, self.wall).x - SIDE_PAVEMENT - SIDE_ROAD - 0.65
        right_face = self.lens.at(ROW_RIGHT, 518, self.wall).x + SIDE_PAVEMENT + SIDE_ROAD + 0.65
        half = BLOCK_WIDTH / 2
        # Inner shop first (nearest the hero row), then the outer one, on each side.
        self._shopfront(
            "charity-shop", left_face - half, left_face, "SECOND FIDDLE", "poster-violet", "coop-cream",
            "charity", door_left=False, lit_upstairs=(True, False),
        )
        self._shopfront(
            "laundrette", left_face - BLOCK_WIDTH, left_face - half, "SPIN CYCLE", "spray-teal", "coop-cream",
            "laundrette", door_left=True, lit_upstairs=(False, True),
        )
        # The Co-op's own storefront (`hit_co-op`), the supermarket the player walks into.
        self._shopfront(
            "co-op", right_face, right_face + half, "THE CO-OP", "coop-fascia", "sign-gold",
            "grocer", door_left=True, lit_upstairs=(False, True), door_leaf=True,
        )
        self._shopfront(
            "bakery", right_face + half, right_face + BLOCK_WIDTH, "BUN INTENDED", "shopfront", "sign-gold",
            "bakery", door_left=False, lit_upstairs=(True, False),
        )
        # Ground behind the rows, which the following camera sees through the side streets.
        yards = self.room.body()
        yards.plate(
            [(-60, -KERB - 0.01, self.wall - 0.05), (60, -KERB - 0.01, self.wall - 0.05),
             (60, -KERB - 0.01, SIDE_END), (-60, -KERB - 0.01, SIDE_END)],
            "road",
            UP,
        )
        yards.finish("yards")
        # A cast-iron lamp post at each block's outer end, against the kerb's back edge, and a
        # bin by the laundrette: the street keeps its furniture as it goes on.
        furniture = self.part("street-furniture")
        for x in (left_face - BLOCK_WIDTH - 0.5, right_face + BLOCK_WIDTH + 0.5):
            self._alley_lamp(furniture, x, FRONT - 0.3)
        bx = left_face - half
        add_lathe(
            furniture, bx, self.wall + 0.35,
            [(0.0, 0.13), (0.04, 0.15), (0.66, 0.17), (0.71, 0.185), (0.78, 0.15), (0.80, 0.0)],
            "iron", sides=10, smooth=True,
        )

    def _shopfront(
        self,
        id: str,
        x0: float,
        x1: float,
        name: str,
        fascia_part: str,
        letter_part: str,
        goods: str,
        *,
        door_left: bool,
        lit_upstairs: tuple[bool, bool],
        door_leaf: bool = False,
    ) -> None:
        """One shopfront between `x0` and `x1` (metres along the buildings' fronts), laid out in
        wall-plane metres scaled by `px_m` so far-off-centre shopfronts keep crisp, undistorted
        proportions: `hit_<id>`."""
        lens, wall = self.lens, self.wall
        px_m = lens.metres(wall)
        left = 640 + x0 / px_m
        right = 640 + x1 / px_m
        width = right - left
        body = self.room.body()

        def wx(px: float) -> float:
            return (px - 640.0) * px_m

        def wy(py: float) -> float:
            return lens.at(640.0, py, wall).y

        def wall_box(
            target: Body,
            x: float,
            y: float,
            w: float,
            h: float,
            out: float,
            depth: float,
            part: str,
            bevel: float = 0.01,
        ) -> None:
            z_front = wall + out
            add_bevel_box(target, (wx(x), wy(y + h), z_front - depth), (wx(x + w), wy(y), z_front), part, bevel)

        def wall_chamfer(
            target: Body,
            x: float,
            y: float,
            w: float,
            h: float,
            out: float,
            depth: float,
            part: str,
            bevel: float = 0.008,
        ) -> None:
            z_front = wall + out
            add_chamfer_box(target, (wx(x), wy(y + h), z_front - depth), (wx(x + w), wy(y), z_front), part, bevel)

        # Stone pilasters each side, with capitals under the cornice.
        for px in (left + 2, right - 26):
            wall_chamfer(body, px, 166, 24, 352, 0.060, 0.07, "stucco-trim", bevel=0.008)
            wall_box(body, px - 3, 158, 30, 12, 0.080, 0.09, "cornice", bevel=0.008)
        wall_box(body, left - 4, 146, width + 8, 14, 0.100, 0.115, "cornice", bevel=0.010)
        wall_box(body, left - 2, 140, width + 4, 7, 0.085, 0.09, "cornice-deep", bevel=0.006)

        # Fascia board, gold-lined, with the shop's name.
        wall_box(body, left + 26, 170, width - 52, 56, 0.072, 0.075, fascia_part, bevel=0.008)
        wall_box(body, left + 30, 172, width - 60, 3, 0.088, 0.016, "sign-gold", bevel=0.002)
        wall_box(body, left + 30, 221, width - 60, 3, 0.088, 0.016, "sign-gold", bevel=0.002)
        letters = self.room.sign(
            f"{id}-sign",
            name,
            letter_part,
            26.0 * px_m,
            (wx((left + right) / 2), wy(198), wall + 0.090),
            spacing=1.25,
        )

        # The door, half glazed, at one end; the display window over a stall riser fills the rest.
        # Wide enough (~0.75 m clear leaf) for townsfolk to walk smoothly in and out.
        door_w = 120
        door_x = left + 30 if door_left else right - 30 - door_w
        win_x0 = left + 30 + (door_w + 12 if door_left else 0)
        win_x1 = right - 30 - (0 if door_left else door_w + 12)
        door_body = self.room.body() if door_leaf else body
        wall_box(door_body, door_x - 4, 236, door_w + 8, 10, 0.070, 0.07, fascia_part, bevel=0.006)
        wall_box(door_body, door_x - 4, 236, 10, 270, 0.070, 0.07, fascia_part, bevel=0.006)
        wall_box(door_body, door_x + door_w - 6, 236, 10, 270, 0.070, 0.07, fascia_part, bevel=0.006)
        wall_box(door_body, door_x + 6, 246, door_w - 12, 260, 0.030, 0.030, "shopfront-deep", bevel=0.006)
        wall_box(door_body, door_x + 14, 256, door_w - 28, 112, 0.036, 0.010, "window-glow", bevel=0.003)
        wall_box(door_body, door_x + door_w / 2 - 2, 256, 4, 112, 0.040, 0.008, "frame", bevel=0.002)
        wall_box(door_body, door_x + 14, 310, door_w - 28, 4, 0.040, 0.008, "frame", bevel=0.002)
        wall_box(door_body, door_x + 14, 384, door_w - 28, 104, 0.036, 0.010, fascia_part, bevel=0.005)
        wall_box(door_body, door_x + 22, 392, door_w - 44, 88, 0.040, 0.008, "shopfront-deep", bevel=0.004)
        wall_box(door_body, door_x + 10, 372, door_w - 20, 6, 0.040, 0.008, "brass", bevel=0.002)
        wall_box(door_body, door_x + 10, 494, door_w - 20, 9, 0.036, 0.006, "brass", bevel=0.002)
        knob_x = wx(door_x + (door_w - 20 if door_left else 18))
        add_ellipsoid(door_body, (knob_x, wy(382), wall + 0.05), (0.03, 0.03, 0.025), "brass", u_segs=8, v_segs=5)
        wall_box(door_body, door_x - 8, 505, door_w + 16, 13, 0.090, 0.095, "step", bevel=0.008)

        # Display window: lit back, frame, transom bar, sill and the riser under it.
        z_back = wall + 0.018
        ax, ay = wx(win_x0), wy(244)
        bx, by = wx(win_x1), wy(452)
        body.plate([(ax, by, z_back), (bx, by, z_back), (bx, ay, z_back), (ax, ay, z_back)],
                   "window-glow", (0, 0, 1))
        wall_box(body, win_x0 - 6, 238, win_x1 - win_x0 + 12, 8, 0.076, 0.06, "frame", bevel=0.006)
        wall_box(body, win_x0 - 6, 238, 8, 220, 0.076, 0.06, "frame", bevel=0.006)
        wall_box(body, win_x1 - 2, 238, 8, 220, 0.076, 0.06, "frame", bevel=0.006)
        wall_box(body, win_x0, 268, win_x1 - win_x0, 4, 0.070, 0.014, "frame", bevel=0.003)
        wall_box(body, win_x0 - 10, 452, win_x1 - win_x0 + 20, 10, 0.110, 0.09, "sill", bevel=0.010)
        wall_box(body, win_x0 - 6, 462, win_x1 - win_x0 + 12, 43, 0.060, 0.04, fascia_part, bevel=0.006)
        wall_box(body, win_x0 + 4, 468, win_x1 - win_x0 - 8, 31, 0.066, 0.010, "shopfront-deep", bevel=0.005)
        wall_box(body, left, 505, width, 13, 0.070, 0.075, "step", bevel=0.008)
        self._goods(body, goods, win_x0, win_x1)
        lamps = self.part(f"{id}-lamps")
        for lx in (left + width * 0.25, left + width * 0.75):
            self._gooseneck_lamp(lx, 166, target=lamps)
        if door_leaf:
            door_obj = door_body.finish(f"{id}-door")
            self.room.hotspot(id, body.finish(id), door_obj, letters, strict=False)
            self.room.leaf(door_obj, ["shopfront-deep"], beyond="shop")
        else:
            self.room.hotspot(id, body.finish(id), letters, strict=False)

        # First floor: two sash windows, one lit.
        upper = self.part(f"{id}-upstairs")
        for k, lit in enumerate(lit_upstairs):
            cx = left + width * (0.3 if k == 0 else 0.7)
            self._upstairs_sash_window(cx - 43, 30, 86, 100, lit=lit, curtains=lit, target=upper)

    def co_op_previews(self, folder: str) -> None:
        """Panned `cam_main` previews of the Co-op storefront (`co-op.png` and `co-op-open.png`),
        as the following camera sees it along the High Street."""
        import bpy

        right_face = self.lens.at(ROW_RIGHT, 518, self.wall).x + SIDE_PAVEMENT + SIDE_ROAD + 0.65
        centre_x = right_face + BLOCK_WIDTH / 4
        cam = bpy.data.objects["cam_main"]
        orig_x = cam.location.x
        cam.location.x = centre_x
        player = self.room.place("characters/protagonist.glb", {"x": centre_x - 0.5, "z": -0.5})
        render(os.path.join(folder, "co-op.png"), cam, SCENE_WIDTH, SCENE_HEIGHT)
        leaf = bpy.data.objects.get("leaf_co-op")
        if leaf is not None:
            leaf.rotation_euler.z += math.pi / 2
            render(os.path.join(folder, "co-op-open.png"), cam, SCENE_WIDTH, SCENE_HEIGHT)
            leaf.rotation_euler.z -= math.pi / 2
        for obj in [player, *player.children_recursive]:
            bpy.data.objects.remove(obj)
        cam.location.x = orig_x

    def _goods(self, body: Body, goods: str, win_x0: float, win_x1: float) -> None:
        """What a shop's window shows, in shallow relief in front of its lit back (the block is
        solid behind it), between the pixel columns `win_x0` and `win_x1`."""
        lens, wall = self.lens, self.wall
        px_m = lens.metres(wall)
        back, front = wall + 0.022, wall + 0.072
        ax, bx = (win_x0 - 640.0) * px_m, (win_x1 - 640.0) * px_m
        floor_y, top_y = lens.at(640.0, 452.0, wall).y, lens.at(640.0, 272.0, wall).y
        span = bx - ax
        if goods == "charity":
            # A rail of second-hand clothes on hangers.
            rail_y = top_y - 0.08
            add_tube(body, [(ax + 0.08, rail_y, front - 0.02), (bx - 0.08, rail_y, front - 0.02)], 0.012, "brass", sides=6, up_hint=(0, 1, 0))
            parts = ("poster-red", "spray-teal", "curtain", "poster-violet", "coop-cream")
            n = 5
            for k in range(n):
                cx = ax + span * (k + 0.5) / n
                add_tube(body, [(cx, rail_y, front - 0.02), (cx, rail_y - 0.07, front - 0.02)], 0.006, "iron", sides=4, up_hint=(0, 0, 1))
                long = 0.95 if k % 2 == 0 else 0.62
                # A garment: a tapered hull, shoulders to hem.
                body.hull(
                    [
                        (cx - 0.15, rail_y - 0.09, back), (cx + 0.15, rail_y - 0.09, back),
                        (cx - 0.15, rail_y - 0.09, front - 0.03), (cx + 0.15, rail_y - 0.09, front - 0.03),
                        (cx - 0.20, rail_y - 0.09 - long, back), (cx + 0.20, rail_y - 0.09 - long, back),
                        (cx - 0.20, rail_y - 0.09 - long, front - 0.02), (cx + 0.20, rail_y - 0.09 - long, front - 0.02),
                    ],
                    parts[k % len(parts)],
                )
        elif goods == "laundrette":
            # A row of front-loading machines, their round doors facing the street.
            n = max(2, int(span / 0.62))
            w = span / n
            for k in range(n):
                cx = ax + w * (k + 0.5)
                add_chamfer_box(body, (cx - w * 0.44, floor_y, back), (cx + w * 0.44, floor_y + 0.82, front - 0.02), "coop-cream", bevel=0.012)
                add_tube(body, [(cx, floor_y + 0.40, front - 0.025), (cx, floor_y + 0.40, front - 0.005)], w * 0.34, "iron", sides=14, up_hint=(0, 1, 0))
                add_tube(body, [(cx, floor_y + 0.40, front - 0.01), (cx, floor_y + 0.40, front)], w * 0.26, "dark-pane", sides=14, up_hint=(0, 1, 0))
                add_chamfer_box(body, (cx - w * 0.36, floor_y + 0.70, front - 0.02), (cx + w * 0.36, floor_y + 0.76, front - 0.012), "spray-teal", bevel=0.003)
            # A shelf of soap boxes along the top.
            add_chamfer_box(body, (ax + 0.05, top_y - 0.26, back), (bx - 0.05, top_y - 0.22, front - 0.02), "iron", bevel=0.004)
            for k in range(int(span / 0.3)):
                cx = ax + 0.2 + k * 0.3
                add_chamfer_box(body, (cx - 0.08, top_y - 0.22, back), (cx + 0.08, top_y - 0.04 - 0.05 * (k % 2), front - 0.03), ("poster-red", "spray-teal", "sign-gold")[k % 3], bevel=0.006)
        elif goods == "grocer":
            # Shelves of tins, cereal boxes and bread, cleanly beneath a hanging OFFERS card.
            for k, shelf_y in enumerate((floor_y + 0.28, floor_y + 0.62, floor_y + 0.94)):
                add_chamfer_box(body, (ax + 0.05, shelf_y - 0.035, back), (bx - 0.05, shelf_y, front - 0.01), "frame", bevel=0.006)
                n = int(span / 0.16)
                for j in range(n):
                    cx = ax + 0.12 + (span - 0.24) * (j + 0.5) / n
                    if k == 2:
                        if j % 2 == 0:
                            add_ellipsoid(body, (cx, shelf_y + 0.055, back + 0.03), (0.07, 0.052, 0.028), "curtain", u_segs=8, v_segs=5)
                    elif k == 1:
                        part = ("poster-red", "sign-gold", "spray-teal", "coop-cream")[j % 4]
                        add_chamfer_box(body, (cx - 0.055, shelf_y, back), (cx + 0.055, shelf_y + 0.22 + 0.03 * (j % 2), front - 0.025), part, bevel=0.005)
                    else:
                        part = ("spray-teal", "poster-red", "coop-cream")[j % 3]
                        add_chamfer_box(body, (cx - 0.045, shelf_y, back), (cx + 0.045, shelf_y + 0.12, front - 0.02), part, bevel=0.006)
            add_chamfer_box(body, (ax + 0.02, floor_y, back), (bx - 0.02, floor_y + 0.24, front - 0.005), "coop-fascia", bevel=0.01)
            mid = (ax + bx) * 0.5
            add_chamfer_box(body, (mid - 0.32, top_y - 0.18, front - 0.02), (mid + 0.32, top_y - 0.02, front - 0.01), "coop-cream", bevel=0.004)
            add_chamfer_box(body, (mid - 0.26, top_y - 0.13, front - 0.01), (mid + 0.26, top_y - 0.07, front - 0.005), "poster-red", bevel=0.003)
        elif goods == "chippy":
            # A glass-fronted hot counter with the fryers behind, and a menu board above.
            add_chamfer_box(body, (ax + 0.04, floor_y, back), (bx - 0.04, floor_y + 0.40, front - 0.005), "strings", bevel=0.012)
            add_chamfer_box(body, (ax + 0.10, floor_y + 0.08, front - 0.006), (bx - 0.10, floor_y + 0.32, front), "window-inner", bevel=0.005)
            add_chamfer_box(body, (ax + 0.02, floor_y + 0.40, back), (bx - 0.02, floor_y + 0.45, front), "brass", bevel=0.006)
            for k in range(3):
                cx = ax + span * (k + 0.5) / 3
                add_chamfer_box(body, (cx - span / 8, floor_y + 0.45, back), (cx + span / 8, floor_y + 0.62, front - 0.03), "strings", bevel=0.008)
                add_chamfer_box(body, (cx - span / 10, floor_y + 0.62, back), (cx + span / 10, floor_y + 0.66, front - 0.035), "iron", bevel=0.004)
            add_chamfer_box(body, (ax + span * 0.12, top_y - 0.58, back), (bx - span * 0.12, top_y - 0.08, back + 0.02), "iron-dark", bevel=0.008)
            for k in range(4):
                ly = top_y - 0.18 - k * 0.1
                add_chamfer_box(body, (ax + span * 0.18, ly - 0.018, back + 0.02), (ax + span * (0.58 - 0.08 * (k % 2)), ly + 0.018, back + 0.026), "coop-cream", bevel=0.003)
                add_chamfer_box(body, (bx - span * 0.3, ly - 0.018, back + 0.02), (bx - span * 0.18, ly + 0.018, back + 0.026), "sign-gold", bevel=0.003)
        elif goods == "bakery":
            # Tiered shelves of loaves and buns.
            for k, shelf_y in enumerate((floor_y + 0.28, floor_y + 0.70, floor_y + 1.10)):
                add_chamfer_box(body, (ax + 0.05, shelf_y - 0.035, back), (bx - 0.05, shelf_y, front - 0.01), "guitar", bevel=0.006)
                n = int(span / 0.24)
                for j in range(n):
                    cx = ax + 0.12 + (span - 0.24) * (j + 0.5) / n
                    if (j + k) % 3 == 2:
                        add_ellipsoid(body, (cx, shelf_y + 0.055, back + 0.03), (0.07, 0.055, 0.03), "curtain-fold", u_segs=8, v_segs=5)
                    else:
                        add_ellipsoid(body, (cx, shelf_y + 0.065, back + 0.03), (0.10, 0.065, 0.03), "curtain", u_segs=8, v_segs=5)
            add_chamfer_box(body, (ax + 0.02, floor_y, back), (bx - 0.02, floor_y + 0.24, front - 0.005), "guitar", bevel=0.01)

    def _alley_lamp(self, body: Body, x: float, z: float) -> None:
        """Classic Victorian cast-iron street lamp standing down a side street."""
        # Stepped iron base + tapered fluted post
        add_lathe(
            body,
            x,
            z,
            [(0.0, 0.11), (0.35, 0.095), (0.44, 0.068), (2.72, 0.042), (2.82, 0.072)],
            "iron",
            sides=8,
            smooth=True,
        )
        # Glowing hexagonal amber lantern & pagoda roof cap
        add_lathe(body, x, z, [(2.82, 0.070), (3.16, 0.118)], "bulb", sides=6, smooth=False)
        add_lathe(
            body,
            x,
            z,
            [(3.15, 0.155), (3.24, 0.110), (3.38, 0.025), (3.44, 0.006)],
            "iron",
            sides=6,
            smooth=False,
        )

    def _festoon_strand(
        self, body: Body, a: Point, b: Point, sag: float, bulbs: int = 5
    ) -> None:
        """Graceful catenary festoon cable with warm glowing bulbs strung across a side street."""
        steps = bulbs * 2
        pts: list[Point] = []
        for k in range(steps + 1):
            t = k / steps
            px = a[0] + t * (b[0] - a[0])
            py = a[1] + t * (b[1] - a[1]) - sag * 4 * t * (1 - t)
            pz = a[2] + t * (b[2] - a[2])
            pts.append((px, py, pz))
        add_tube(body, pts, 0.008, "iron-dark", sides=4, smooth=False)
        for k in range(1, steps, 2):
            bx, by, bz = pts[k]
            add_ellipsoid(body, (bx, by - 0.048, bz), (0.042, 0.052, 0.042), "bulb", u_segs=6, v_segs=4)

    def side_streets(self) -> None:
        """Atmospheric side streets framing the High Street on both sides: shadowed alley
        facades with cornices, warm selective upper windows, posters, iron railings, draped
        festoon lights, receding Victorian lamps, pitched-roof terraces in the STYLE.md depth
        ramp, an iconic Punland skyline (water tower left, civic dome right), and banded dusk sky."""
        room, lens, wall = self.room, self.lens, self.wall
        city = room.body()
        road = -KERB

        for column, side, label in ((ROW_LEFT, -1, "left"), (ROW_RIGHT, 1, "right")):
            ground = room.body()
            alley = room.body()
            corner = lens.at(column, 518, wall).x
            kerb = corner + side * SIDE_PAVEMENT
            across = kerb + side * SIDE_ROAD

            # Side-street pavement, kerb, road, and far sidewalk
            ground.plate(
                [(corner, 0, wall), (kerb, 0, wall), (kerb, 0, SIDE_END), (corner, 0, SIDE_END)],
                "pavement",
                UP,
            )
            ground.hull(box((kerb - side * 0.09, road, SIDE_END), (kerb, 0.004, wall)), "kerb")
            ground.plate(
                [
                    (kerb, road, wall),
                    (across, road, wall),
                    (across, road, SIDE_END),
                    (kerb, road, SIDE_END),
                ],
                "road",
                UP,
            )
            ground.hull(box((across, road, SIDE_END), (across + side * 0.65, 0, wall)), "kerb")
            # The dropped kerb at the mouth: the road comes up to meet the High Street's pavement.
            ground.plate(
                [(kerb, 0, wall), (across, 0, wall), (across, road + 0.004, wall - RAMP), (kerb, road + 0.004, wall - RAMP)],
                "road",
                UP,
            )
            # The row's end throws its whole shadow across here, black enough to look like a pit
            # between the pavement and the street beyond: the ground takes none.
            ground.finish(f"{label}-side-ground")["unshadowed"] = True

            # Near across-the-alley corner building (z = wall..-9.5) with real architectural detail!
            face = across + side * 0.65
            inward = -side  # points back into the alley toward the High Street buildings
            b_back = -9.5
            b_h = 6.2 if side < 0 else 6.4
            alley_part = "side-wall" if side < 0 else "side-brick"
            alley.hull(box((face, road, b_back), (face + side * BLOCK_WIDTH, b_h, wall)), alley_part)
            # Cornice & pitched roof on near corner building (visible in overview & skyline edge!)
            alley.hull(
                box((face + inward * 0.10, b_h - 0.14, b_back - 0.1), (face + side * (BLOCK_WIDTH + 0.1), b_h + 0.08, wall + 0.08)),
                "roof-ridge",
            )
            z_roof_mid = (wall + b_back) * 0.5
            add_extruded_profile_x(
                alley,
                face,
                face + side * BLOCK_WIDTH,
                [(b_h, wall), (b_h + 1.1, z_roof_mid), (b_h, b_back)],
                "roof-slate",
                bevel_x=0.0,
            )

            # Upper-storey windows on the near alley wall (selective warm amber glow!)
            for floor_y in (2.55, 4.35):
                for idx_w, wz in enumerate((-3.8, -6.1, -8.3)):
                    lit = (side < 0 and ((floor_y > 3 and idx_w == 1) or (floor_y < 3 and idx_w == 2))) or (
                        side > 0 and floor_y < 3 and idx_w == 1
                    )
                    alley.hull(
                        box(
                            (face, floor_y, wz - 0.42),
                            (face + inward * 0.03, floor_y + 1.15, wz + 0.42),
                        ),
                        "window-glow" if lit else "side-dark-pane",
                    )
                    # Stone sill under alley window
                    alley.hull(
                        box(
                            (face, floor_y - 0.08, wz - 0.48),
                            (face + inward * 0.09, floor_y, wz + 0.48),
                        ),
                        "stone-shade",
                    )

            # Ground-floor alley accents: shutter & posters on left (nod to opening.py), stone band on right
            if side < 0:
                # Slatted dark shutter + narrow awning + gig posters
                alley.hull(box((face, 0.0, -7.8), (face + inward * 0.05, 2.05, -5.0)), "pavement")
                alley.hull(box((face, 2.05, -7.9), (face + inward * 0.28, 2.25, -4.9)), "iron")
                alley.hull(box((face, 1.15, -4.4), (face + inward * 0.02, 1.75, -3.95)), "poster-red")
                alley.hull(box((face, 1.25, -3.75), (face + inward * 0.02, 1.70, -3.35)), "card")
            else:
                # Stone belt course + recessed cellar arch door on right alley wall
                alley.hull(box((face, 2.15, b_back), (face + inward * 0.06, 2.28, wall)), "stone-shade")
                alley.hull(box((face, 0.0, -6.5), (face + inward * 0.04, 1.95, -5.2)), "fascia")

            # Yard wall + low iron railings along the terrace stretch (z = -9.5..-18)
            alley.hull(box((face, road, -18.0), (face + side * 0.4, 1.15, b_back)), "depth-0")
            alley.hull(box((face + inward * 0.04, 1.15, -18.0), (face + side * 0.44, 1.24, b_back)), "stone-shade")
            # Top iron rail + spaced vertical posts
            alley.hull(box((face + side * 0.14, 1.75, -18.0), (face + side * 0.20, 1.80, b_back)), "iron")
            for rz in range(-10, -18, -1):
                alley.hull(
                    box((face + side * 0.15, 1.24, rz - 0.02), (face + side * 0.19, 1.84, rz + 0.02)),
                    "iron",
                )

            # Draped festoon lights + Victorian alley street lamps positioned on the FAR alley
            # sidewalk edge so BOTH warm glowing lanterns are cleanly silhouetted in `cam_main`!
            if side < 0:
                self._festoon_strand(alley, (corner, 3.45, -5.0), (face, 3.60, -6.2), sag=0.45, bulbs=6)
                self._festoon_strand(alley, (corner, 3.55, -9.8), (face, 3.65, -11.0), sag=0.40, bulbs=6)
                self._alley_lamp(alley, across + side * 0.28, -10.8)
            else:
                self._festoon_strand(alley, (corner, 3.48, -5.8), (face, 3.62, -7.2), sag=0.46, bulbs=6)
                self._festoon_strand(alley, (corner, 3.55, -10.5), (face, 3.65, -11.8), sag=0.38, bulbs=5)
                self._alley_lamp(alley, across + side * 0.28, -11.4)

            alley.finish(f"{label}-side-street")
            if side > 0:
                # Clickable alley entrance between the Song Master's building and The Co-op (`hit_alley`).
                entry = room.body()
                ax0, ax1 = corner + 0.15, face - 0.15
                # What a click on the alley hits: a skin over the side street's own ground, in its own
                # colours, so the street runs on unbroken from the pavement to its far end.
                skin, deep = 0.004, wall - 7.0
                for x0, x1, y, part in (
                    (corner, kerb - 0.09, 0.0, "pavement"),
                    (kerb, across, road, "road"),
                    (across, face, 0.0, "kerb"),
                ):
                    near = wall - RAMP if part == "road" else wall
                    entry.plate(
                        [(x0, y + skin, near), (x1, y + skin, near), (x1, y + skin, deep), (x0, y + skin, deep)],
                        part,
                        UP,
                    )
                # Iron alley bollards framing the mouth & a small enamel ALLEY sign on the Co-op corner
                for bx in (ax0 + 0.25, ax1 - 0.25):
                    add_lathe(
                        entry,
                        bx,
                        wall - 0.25,
                        [(0.0, 0.085), (0.04, 0.09), (0.68, 0.06), (0.74, 0.075), (0.80, 0.0)],
                        "iron",
                        sides=8,
                        smooth=False,
                    )
                entry.hull(
                    box((ax1 - 0.04, 2.05, wall - 0.55), (ax1 + 0.08, 2.38, wall - 0.05)),
                    "shopfront-deep",
                )
                entry_obj = entry.finish("alley-entry")
                entry_obj["unshadowed"] = True
                self.room.hotspot("alley", entry_obj, strict=False)

            # Receding Victorian terrace blocks with pitched rooflines in the STYLE.md depth ramp!
            front_z = -18.0
            for back_z, height in (
                (-24.0, 2.7),
                (-31.0, 2.3),
                (-39.0, 3.0),
                (-48.0, 2.6),
                (SIDE_END, 3.1),
            ):
                room.far(city, box((face, road, back_z), (face + side * 8, height, front_z)))
                zm = (front_z + back_z) * 0.5
                ridge = height + 0.65
                room.far(
                    city,
                    [
                        (face, height, front_z),
                        (face + side * 8, height, front_z),
                        (face, height, back_z),
                        (face + side * 8, height, back_z),
                        (face, ridge, zm),
                        (face + side * 8, ridge, zm),
                    ],
                )
                front_z = back_z
            # Lower end block closing the far alley mouth so warm violet haze peeks above!
            room.far(
                city, box((corner - side * 0.5, road, SIDE_END - 8), (face + side * 8, 2.9, SIDE_END))
            )

        # --- Iconic Punland Skyline in STYLE.md depth ramp (z = -44 and z = -92) ---
        # Carefully framed INSIDE the upper-left and upper-right sky windows with breathing room
        # so warm dusk-to-violet-to-horizon sky shines between the stepped rooftops!
        left_skyline = (
            (-10, 54, -44, 4.4, "gable"),
            (52, 40, -44, 3.7, "flat"),
            (96, 44, -44, 4.8, "pitch"),
            (-50, 96, -92, 8.6, "gable"),
            (52, 54, -92, 7.2, "flat"),
            (108, 42, -92, 8.8, "spire"),
        )
        right_skyline = (
            (1055, 58, -44, 4.3, "gable"),
            (1120, 44, -44, 3.7, "flat"),
            (1172, 56, -44, 4.9, "pitch"),
            (1234, 52, -44, 4.2, "flat"),
            (1046, 86, -92, 8.8, "dome"),
            (1142, 48, -92, 10.2, "clock"),
            (1198, 92, -92, 7.8, "gable"),
        )
        # The following camera looks through the side streets from far along the street, so the
        # skyline runs on across the whole width it can see, between the hand-placed landmarks.
        kinds = ("gable", "flat", "pitch", "flat", "gable", "pitch")
        fill = []
        for z, start, end, step, base in ((-44, -360, 1660, 64, 3.6), (-92, -200, 1480, 88, 7.0)):
            taken = [(x, x + w) for x, w, zz, _, _ in (*left_skyline, *right_skyline) if zz == z]
            k = 0
            x = start
            while x < end:
                w = step - 8 + (k * 13) % 22
                if not any(x < t1 and x + w > t0 for t0, t1 in taken):
                    fill.append((x, w, z, base + ((k * 7) % 5) * 0.35, kinds[k % len(kinds)]))
                x += w + 4
                k += 1
        for x, w, z, height, roof_kind in (*left_skyline, *right_skyline, *fill):
            left_x, right_x = lens.at(x, 0, z).x, lens.at(x + w, 0, z).x
            mid_x = (left_x + right_x) * 0.5
            span = right_x - left_x
            room.far(city, box((left_x, road, z - 8), (right_x, height, z)))
            if roof_kind == "gable":
                room.far(
                    city,
                    [
                        (left_x, height, z),
                        (right_x, height, z),
                        (mid_x, height + span * 0.30, z),
                        (left_x, height, z - 8),
                        (right_x, height, z - 8),
                        (mid_x, height + span * 0.30, z - 8),
                    ],
                )
            elif roof_kind == "pitch":
                room.far(city, box((left_x + span * 0.18, height, z - 4), (left_x + span * 0.42, height + 1.1, z - 1)))
            elif roof_kind == "spire":
                room.far(city, box((mid_x - span * 0.26, height, z - 5), (mid_x + span * 0.26, height + 1.8, z - 1)))
                room.far(
                    city,
                    [
                        (mid_x - span * 0.32, height + 1.8, z - 1),
                        (mid_x + span * 0.32, height + 1.8, z - 1),
                        (mid_x - span * 0.32, height + 1.8, z - 5),
                        (mid_x + span * 0.32, height + 1.8, z - 5),
                        (mid_x, height + 3.8, z - 3),
                    ],
                )
            elif roof_kind == "dome":
                # Distant civic dome silhouette cleanly framed below the top edge!
                dome_r = span * 0.36
                drum_h = height + 1.1
                add_lathe(
                    city,
                    mid_x,
                    z - 4.0,
                    [
                        (height, dome_r),
                        (drum_h, dome_r * 0.96),
                        (drum_h + dome_r * 0.55, dome_r * 0.72),
                        (drum_h + dome_r * 0.90, dome_r * 0.30),
                        (drum_h + dome_r * 1.08, dome_r * 0.08),
                        (drum_h + dome_r * 1.48, 0.06),
                    ],
                    room.depth(z),
                    sides=10,
                    smooth=False,
                )
            elif roof_kind == "clock":
                # Slender civic clock tower steeple cleanly framed inside the dusk sky!
                tw = span * 0.50
                room.far(city, box((mid_x - tw * 0.5, height, z - 5), (mid_x + tw * 0.5, height + 2.0, z - 1)))
                room.far(
                    city,
                    [
                        (mid_x - tw * 0.54, height + 2.0, z - 1),
                        (mid_x + tw * 0.54, height + 2.0, z - 1),
                        (mid_x - tw * 0.54, height + 2.0, z - 5),
                        (mid_x + tw * 0.54, height + 2.0, z - 5),
                        (mid_x, height + 4.8, z - 3),
                    ],
                )

        city.finish("city")

        # Opposite side of Punland High Street (z >= 15.5, behind both cam_main and overview) for reverse.png
        opp = room.body()
        opp.plate([(-30, 0.0, 15.6), (30, 0.0, 15.6), (30, 0.0, 17.8), (-30, 0.0, 17.8)], "pavement", UP)
        opp.hull(box((-30, road, 15.5), (30, 0.01, 15.72)), "kerb")
        for bx0, bx1, bh, wall_mat, shop_mat, lit_set in (
            (-18.5, -11.5, 7.8, "side-brick", "shopfront-deep", (0, 2)),
            (-11.5, -4.8, 8.6, "stucco", "fascia", (1, 2)),
            (-4.8, 1.8, 8.0, "brick", "shopfront", (0, 1, 3)),
            (1.8, 8.4, 8.4, "side-wall", "coop-fascia", (0, 2)),
            (8.4, 15.6, 7.6, "stucco", "shopfront-deep", (1, 3)),
            (15.6, 22.0, 8.2, "brick", "fascia", (0, 2)),
        ):
            zf = 17.6
            opp.hull(box((bx0, 0.0, zf), (bx1, bh, zf + 4.8)), wall_mat)
            opp.hull(box((bx0 - 0.06, 3.1, zf - 0.14), (bx1 + 0.06, 3.32, zf + 0.05)), "cornice")
            opp.hull(box((bx0 - 0.08, bh - 0.24, zf - 0.18), (bx1 + 0.08, bh + 0.08, zf + 0.08)), "cornice")
            opp.hull(box((bx0 + 0.1, bh, zf + 0.4), (bx1 - 0.1, bh + 1.1, zf + 3.6)), "roof-slate")
            opp.hull(box((bx0 + 0.9, bh + 0.6, zf + 1.2), (bx0 + 1.7, bh + 2.1, zf + 2.0)), "brick")
            # Ground-floor shopfront & glowing display windows
            opp.hull(box((bx0 + 0.18, 0.0, zf - 0.10), (bx1 - 0.18, 3.05, zf + 0.02)), shop_mat)
            opp.hull(box((bx0 + 0.48, 0.65, zf - 0.13), (bx1 - 0.48, 2.42, zf - 0.06)), "window-glow")
            opp.hull(box((bx0 + 0.48, 2.58, zf - 0.13), (bx1 - 0.48, 2.86, zf - 0.06)), "sign-gold")
            cols = 3
            cw = (bx1 - bx0 - 0.8) / cols
            for row_i, wy0 in enumerate((3.85, 5.85)):
                if wy0 + 1.35 > bh - 0.35:
                    continue
                for col_i in range(cols):
                    wx0 = bx0 + 0.55 + col_i * cw
                    wx1 = wx0 + cw - 0.45
                    w_mat = "window-glow" if (row_i * 2 + col_i) in lit_set else "dark-pane"
                    opp.hull(box((wx0 - 0.08, wy0 - 0.08, zf - 0.10), (wx1 + 0.08, wy0 + 1.38, zf + 0.02)), "window-frame")
                    opp.hull(box((wx0, wy0, zf - 0.12), (wx1, wy0 + 1.30, zf - 0.04)), w_mat)
                    opp.hull(box((wx0 - 0.12, wy0 - 0.14, zf - 0.16), (wx1 + 0.12, wy0 - 0.04, zf + 0.02)), "sill")
        for lx in (-8.5, 0.0, 8.5):
            add_tube(opp, [(lx, 0.0, 16.0), (lx, 3.9, 16.0)], [0.085, 0.052], "iron", sides=6)
            opp.hull(box((lx - 0.15, 3.9, 15.85), (lx + 0.15, 4.35, 16.15)), "bulb")
            opp.hull(box((lx - 0.21, 4.35, 15.79), (lx + 0.21, 4.50, 16.21)), "iron")
        for part, y0, y1 in (("horizon", -2.0, 4.5), ("haze", 4.5, 9.5), ("dusk", 9.5, 38.0)):
            opp.plate([(-60, y0, 48.0), (-60, y1, 48.0), (60, y1, 48.0), (60, y0, 48.0)], part, (0, 0, -1))
        opp.finish("opposite-street")

        # Five-band indie dusk sky positioned so rich dusk->haze->warm horizon glows through skyline gaps!
        sky = room.body()
        for part, top, bottom in (
            ("dusk", -200, 38),
            ("dusk-mid", 38, 76),
            ("haze", 76, 122),
            ("haze-warm", 122, 175),
            ("horizon", 175, 500),
        ):
            sky.hull(lens.box(-400, top, 2100, bottom - top, -300, 1), part)
        sky.finish("sky")


main()
