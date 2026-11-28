"""The coach station, where the coach drops the cat off in Punland: Act 1 starts here, with the
Arrival. docs/design/rooms/coach-station.svg is the layout: the coach bays under the dark canopy
held up by its pillars, the departures board, the lit exit with the stand of free maps by it, and
the signpost up the road to The Three Crows. story/CANON.md (Places, and the Arrival) describes it.

    blender -b --factory-startup --python art/blender/coach-station.py -- \\
        --out frontend/public/models/scenes/coach-station.glb \\
        [--previews docs/screenshots/blender/coach-station]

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

from lib.build import Body, Point, blender, limb
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room, border, box, ellipse, rect, rounded

# STYLE.md's dusk palette, tuned for warm-against-cool Victoria-Coach-Station Art-Deco architecture.
COLOURS = {
    "pavement": "#5E5A62",
    "pavement-alt": "#56525C",
    "pavement-light": "#6E6A74",
    "paving-joints": "#4A4650",
    "bay-line": "#C99A54",
    "kerb": "#4A464E",
    "kerb-top": "#6B6770",
    "road": "#2F2D35",
    "road-marking": "#8A8478",
    "hall": "#4A4A5E",
    "hall-recess": "#3E3E52",
    "wall-deep": "#343547",
    "pilaster": "#5C5A6E",
    "stone-trim": "#726E84",
    "brick": "#6E4038",
    "brick-shade": "#5A332D",
    "tiles": "#3A3C46",
    "tile-grout": "#2B2D36",
    "dado-rail": "#64606B",
    "pillar": "#4A464E",
    "pillar-dark": "#34363F",
    "canopy": "#2F2D35",
    "canopy-roof": "#3A3C46",
    "strut": "#26272E",
    "sign-gold": "#E3C58A",
    "brass": "#C99A54",
    "fascia": "#1A2822",
    "fascia-panel": "#23382F",
    "enamel-teal": "#2C423D",
    "frame": "#2A1C1A",
    "board": "#1E1E24",
    "board-slot": "#141218",
    "bulb": "#FFE3A0",
    "glass-warm": "#F2C97D",
    "exit-glow": "#E8B566",
    "door-glass": "#D9A457",
    "vestibule-wall": "#C99A54",
    "vestibule-floor": "#8A5A34",
    "stand": "#3A3C46",
    "stand-cheek": "#4E4C58",
    "map": "#D9CDB4",
    "map-back": "#C9BFA6",
    "map-road": "#5FA39A",
    "map-park": "#3E5E44",
    "map-pin": "#C8483B",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "paper": "#E8E4DC",
    "dusk-blue": "#2E3A52",
    "haze-violet": "#6E6478",
    "horizon-clay": "#C98A6C",
    "bench": "#6E4628",
    "bench-hi": "#8A5A34",
    "leather": "#7A4530",
    "leather-dark": "#563022",
    "iron": "#1C1D22",
    "iron-dark": "#141218",
    "clock-face": "#E8E4DC",
}

#: The kerb's drop from the pavement to the road in front of the walk line.
KERB = 0.12
#: How far the canopy reaches out over the bays from the hall's wall, and station hall depth.
CANOPY_REACH, HALL_DEPTH = 1.6, 4.4
#: The pillars under the canopy, their pixel columns along the wall, and the bays' signs.
PILLARS = (60, 250, 440)
BAY_SIGNS = ((130, "BAY 1"), (320, "BAY 2"))
#: The exit, a pixel rect in the wall, and how far back its lit vestibule runs.
EXIT, EXIT_BACK = (1060, 180, 200, 320), 1.90
#: The bay the coach pulls in at, painted on the floor round where it stands.
BAY = (40, 560, 596, 508)
#: The departures board's three rows: where to, and when.
DEPARTURES = (
    "LITERAL VILLAGE · TOMORROW",
    "THE BIG TIME · DELAYED",
    "OVERNIGHT FAME · CANCELLED",
)


# ---------------------------------------------------------------------------
# Sculpting helpers writing cleanly into lib.build.Body's bmesh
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
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    idx = _ensure_slot(body, part)
    for f in faces:
        f.material_index = idx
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
    """Lofts a closed tube through equal-length `rings` (in glTF axes)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    cap_faces: list[bmesh.types.BMFace] = []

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
                    cap_faces.append(bm.faces.new((pv, r0[j], r0[i])))
                except ValueError:
                    pass
        else:
            try:
                cap_faces.append(bm.faces.new(list(reversed(v_rings[0]))))
            except ValueError:
                pass

    if cap_end:
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            rn = v_rings[-1]
            for i in range(n):
                j = (i + 1) % n
                try:
                    cap_faces.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass
        else:
            try:
                cap_faces.append(bm.faces.new(list(v_rings[-1])))
            except ValueError:
                pass

    all_faces = faces + cap_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc=True)
    if pole_start is None and pole_end is None:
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
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    twist: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """Spins a (y, radius) profile around vertical axis (cx, *, cz)."""
    rings: list[list[Point]] = []
    pole_s: Point | None = None
    pole_e: Point | None = None
    pts = list(profile_yr)
    if len(pts) >= 2 and pts[0][1] <= 1e-5:
        pole_s = (cx, pts[0][0], cz)
        pts = pts[1:]
    if len(pts) >= 2 and pts[-1][1] <= 1e-5:
        pole_e = (cx, pts[-1][0], cz)
        pts = pts[:-1]
    for y, r in pts:
        rings.append(
            [
                (cx + r * math.cos(twist + 2 * math.pi * i / sides), y, cz + r * math.sin(twist + 2 * math.pi * i / sides))
                for i in range(sides)
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        cap_start=cap_start or pole_s is not None,
        cap_end=cap_end or pole_e is not None,
        smooth=smooth,
        pole_start=pole_s,
        pole_end=pole_e,
    )


def add_beveled_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.015,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned box with clean chamfered/beveled edges and guaranteed outward normals."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    b = min(bevel, dx * 0.42, dy * 0.42, dz * 0.42)
    bm = body.bm
    before_faces = set(bm.faces)
    corners = [
        bm.verts.new(blender((x, y, z)))
        for x in (x0, x1)
        for y in (y0, y1)
        for z in (z0, z1)
    ]
    # Outward-wound quads in Blender axes (x, -z, y):
    # 0:(x0,y0,z0) 1:(x0,y0,z1) 2:(x0,y1,z0) 3:(x0,y1,z1)
    # 4:(x1,y0,z0) 5:(x1,y0,z1) 6:(x1,y1,z0) 7:(x1,y1,z1)
    quads = (
        (0, 1, 3, 2),  # -X
        (4, 6, 7, 5),  # +X
        (0, 4, 5, 1),  # -Y (bottom)
        (2, 3, 7, 6),  # +Y (top)
        (0, 2, 6, 4),  # -Z (back)
        (1, 5, 7, 3),  # +Z (front)
    )
    faces = [bm.faces.new([corners[i] for i in q]) for q in quads]
    center = blender(((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5))
    edges = list({e for f in faces for e in f.edges})
    if b > 1e-5:
        bmesh.ops.bevel(
            bm,
            geom=edges + corners,
            offset=b,
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    all_faces = [f for f in bm.faces if f not in before_faces]
    for f in all_faces:
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - center) < 0:
            f.normal_flip()
    return _paint_faces(body, all_faces, part, smooth=smooth, recalc=False)


def add_extrude_xy(
    body: Body,
    poly_xy: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    *,
    bevel: float = 0.0,
    smooth_side: bool = False,
) -> list[bmesh.types.BMFace]:
    """Extrudes a 2D (x, y) polygon from z0 to z1 with optional chamfered front/back lip."""
    za, zb = (z0, z1) if z0 < z1 else (z1, z0)
    n = len(poly_xy)
    cx = sum(p[0] for p in poly_xy) / n
    cy = sum(p[1] for p in poly_xy) / n

    def inset_ring(z: float, amt: float) -> list[Point]:
        if amt <= 1e-6:
            return [(x, y, z) for x, y in poly_xy]
        out: list[Point] = []
        for x, y in poly_xy:
            vx, vy = x - cx, y - cy
            d = math.hypot(vx, vy)
            k = max(0.15, (d - amt) / d) if d > 1e-6 else 1.0
            out.append((cx + vx * k, cy + vy * k, z))
        return out

    b = min(bevel, (zb - za) * 0.38)
    if b > 1e-5:
        rings = [
            inset_ring(za, b),
            inset_ring(za + b, 0.0),
            inset_ring(zb - b, 0.0),
            inset_ring(zb, b),
        ]
    else:
        rings = [inset_ring(za, 0.0), inset_ring(zb, 0.0)]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth_side)


def add_curved_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    *,
    sides: int = 10,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> list[bmesh.types.BMFace]:
    """Sweeps a smooth circular or elliptical tube along a 3D glTF polyline."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n = None

    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-8:
            t = Vector((0.0, 1.0, 0.0))
        else:
            t.normalize()

        if prev_n is None:
            ref = hint if abs(t.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            if abs(t.dot(ref)) > 0.92:
                ref = Vector((0.0, 1.0, 0.0))
            n_vec = (ref - t * ref.dot(t)).normalized()
        else:
            n_vec = prev_n - t * prev_n.dot(t)
            n_vec = n_vec.normalized() if n_vec.length > 1e-6 else prev_n
        b_vec = t.cross(n_vec).normalized()
        prev_n = n_vec

        rad = radii[i]
        rx, ry = (rad, rad) if isinstance(rad, (int, float)) else rad
        rings.append(
            [
                tuple(p + rx * math.cos(a) * n_vec + ry * math.sin(a) * b_vec)
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )

    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    u_segs: int = 14,
    v_segs: int = 7,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    rings: list[list[Point]] = []
    for iv in range(1, v_segs):
        phi = -math.pi / 2 + math.pi * iv / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append(
            [
                (cx + rx * cp * math.cos(a), cy + ry * sp, cz + rz * cp * math.sin(a))
                for a in (2 * math.pi * iu / u_segs for iu in range(u_segs))
            ]
        )
    return add_loft(
        body,
        rings,
        part,
        cap_start=True,
        cap_end=True,
        smooth=smooth,
        pole_start=(cx, cy - ry, cz),
        pole_end=(cx, cy + ry, cz),
    )


def add_frame_border(
    body: Body,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    z0: float,
    z1: float,
    bar: float,
    part: str,
    *,
    bevel: float = 0.008,
    segments: int = 1,
) -> None:
    """Builds a real hollow 4-sided beveled rectangular frame around [x0..x1] x [y0..y1]."""
    # Top and bottom horizontal rails (full outer width)
    add_beveled_box(body, (x0 - bar, y1, z0), (x1 + bar, y1 + bar, z1), part, bevel=bevel, segments=segments)
    add_beveled_box(body, (x0 - bar, y0 - bar, z0), (x1 + bar, y0, z1), part, bevel=bevel, segments=segments)
    # Left and right vertical stiles (between rails)
    add_beveled_box(body, (x0 - bar, y0 - bar * 0.2, z0), (x0, y1 + bar * 0.2, z1), part, bevel=bevel, segments=segments)
    add_beveled_box(body, (x1, y0 - bar * 0.2, z0), (x1 + bar, y1 + bar * 0.2, z1), part, bevel=bevel, segments=segments)


def rounded_rect_m(
    x0: float, y0: float, x1: float, y1: float, r: float, steps: int = 4
) -> list[tuple[float, float]]:
    """Counter-clockwise rounded rectangle in metres (XY plane)."""
    r = min(r, abs(x1 - x0) * 0.45, abs(y1 - y0) * 0.45)
    corners = (
        (x1 - r, y0 + r, -90),
        (x1 - r, y1 - r, 0),
        (x0 + r, y1 - r, 90),
        (x0 + r, y0 + r, 180),
    )
    pts: list[tuple[float, float]] = []
    for cx, cy, start in corners:
        for i in range(steps + 1):
            a = math.radians(start + 90 * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def arched_rect_m(
    x0: float, y0: float, x1: float, y1: float, rise: float, steps: int = 10
) -> list[tuple[float, float]]:
    """Counter-clockwise arched-top rectangle in metres (XY plane): flat bottom at y0, smooth
    elliptical arch rising from (y1 - rise) up to y1."""
    xm = (x0 + x1) * 0.5
    rx = (x1 - x0) * 0.5
    rise = min(rise, (y1 - y0) * 0.48)
    shoulder_y = y1 - rise
    pts: list[tuple[float, float]] = [(x0, y0), (x1, y0)]
    for i in range(steps + 1):
        a = math.pi * i / steps
        pts.append((xm + rx * math.cos(a), shoulder_y + rise * math.sin(a)))
    return pts


def add_arched_frame(
    body: Body,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    rise: float,
    z0: float,
    z1: float,
    bar: float,
    part: str,
    *,
    steps: int = 10,
) -> None:
    """Builds a real hollow arched perimeter frame around an arched opening [x0..x1] x [y0..y1]."""
    xm = (x0 + x1) * 0.5
    rx = (x1 - x0) * 0.5
    rise = min(rise, (y1 - y0) * 0.48)
    shoulder_y = y1 - rise
    # Bottom sill bar & left/right vertical jambs up to arch springline
    add_beveled_box(body, (x0 - bar, y0 - bar, z0), (x1 + bar, y0, z1), part, bevel=0.005)
    add_beveled_box(body, (x0 - bar, y0 - bar * 0.2, z0), (x0, shoulder_y + 0.004, z1), part, bevel=0.005)
    add_beveled_box(body, (x1, y0 - bar * 0.2, z0), (x1 + bar, shoulder_y + 0.004, z1), part, bevel=0.005)
    # Curved arched head band lofted along the arch angle
    z_mid_a, z_mid_b = z0 + 0.004, z1 - 0.004
    rings: list[list[Point]] = []
    for i in range(steps + 1):
        a = math.pi * i / steps
        ca, sa = math.cos(a), math.sin(a)
        ix, iy = xm + rx * ca, shoulder_y + rise * sa
        # Approximate outward normal of ellipse
        nx, ny = ca / max(rx, 1e-4), sa / max(rise, 1e-4)
        nlen = math.hypot(nx, ny)
        nx, ny = nx / nlen, ny / nlen
        ox, oy = ix + nx * bar, iy + ny * bar
        rings.append(
            [
                (ix, iy, z0),
                (ox, oy, z0),
                (ox, oy, z1),
                (ix, iy, z1),
            ]
        )
    add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("coach-station", COLOURS)
    station = CoachStation(room)
    station.ground()
    station.hall()
    station.canopy()
    station.exit()
    station.board()
    station.map_stand()
    station.road_signpost()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class CoachStation:
    """The room's set pieces: spatially localized architectural & prop meshes (giving fast
    bounding-box culling in Three.js raycasting), the forecourt, the Art-Deco station hall,
    cantilevered canopy, glowing exit vestibule, and the three hotspots each on their own."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: The hall's front wall, where the forecourt meets it in the art.
        self.wall = self.lens.depth_at(500)
        self.building = room.body()

    def _begin(self) -> Body:
        """Creates a fresh localized Body and binds self.building to it."""
        self.building = self.room.body()
        return self.building

    def _finish(self, name: str) -> None:
        self.building.finish(name)

    def y_px(self, row: float) -> float:
        return self.lens.at(640, row, self.wall).y

    def x_px(self, col: float, z: float | None = None) -> float:
        return self.lens.at(col, 500, self.wall if z is None else z).x

    # --- The forecourt, kerb, drains, bay markings & road. -------------------------------------

    def ground(self) -> None:
        """`floor`, the flat walkable forecourt, plus spatially split paving slabs, bay markings,
        segmented bevelled granite kerbstones, storm drains, and foreground road."""
        room, lens, wall = self.room, self.lens, self.wall
        room.floor([(-14, wall), (14, wall), (14, FRONT), (-14, FRONT)], "pavement")
        road = -KERB

        # Foreground road surface + dashed lane markings (outside walkable area)
        road_body = room.body()
        road_body.plate(
            [(-30, road, FRONT), (30, road, FRONT), (30, road, 6), (-30, road, 6)], "road", UP
        )
        for rx in (-4.4, -2.6, -0.8, 1.0, 2.8, 4.6):
            road_body.plate(
                [
                    (rx, road + 0.002, FRONT + 0.34),
                    (rx + 0.95, road + 0.002, FRONT + 0.34),
                    (rx + 0.95, road + 0.002, FRONT + 0.42),
                    (rx, road + 0.002, FRONT + 0.42),
                ],
                "road-marking",
                UP,
            )
        road_body.finish("forecourt-road")

        # Segmented bevelled granite kerbstones & gully grates along the narrow front kerb strip
        kerb_body = room.body()
        block_w = 0.88
        gap = 0.018
        x_cur = -6.6
        while x_cur < 6.6:
            x_next = min(6.6, x_cur + block_w)
            add_beveled_box(
                kerb_body,
                (x_cur + gap * 0.5, road, FRONT - 0.115),
                (x_next - gap * 0.5, 0.005, FRONT + 0.004),
                "kerb",
                bevel=0.014,
                segments=1,
            )
            add_beveled_box(
                kerb_body,
                (x_cur + gap * 0.5 + 0.012, 0.003, FRONT - 0.104),
                (x_next - gap * 0.5 - 0.012, 0.006, FRONT - 0.014),
                "kerb-top",
                bevel=0.0,
            )
            x_cur = x_next
        add_beveled_box(kerb_body, (-30, road, FRONT - 0.11), (-6.6, 0.004, FRONT), "kerb", bevel=0.0)
        add_beveled_box(kerb_body, (6.6, road, FRONT - 0.11), (30, 0.004, FRONT), "kerb", bevel=0.0)

        for gx in (-2.55, 2.25):
            add_beveled_box(
                kerb_body,
                (gx - 0.19, road - 0.002, FRONT + 0.005),
                (gx + 0.19, road + 0.007, FRONT + 0.068),
                "iron-dark",
                bevel=0.0,
            )
            for si in range(6):
                sx = gx - 0.145 + si * 0.058
                add_beveled_box(
                    kerb_body,
                    (sx - 0.011, road + 0.004, FRONT + 0.012),
                    (sx + 0.011, road + 0.010, FRONT + 0.060),
                    "pillar",
                    bevel=0.0,
                )
        kerb_body.finish("forecourt-kerb")

        # Concourse Yorkstone paving slabs & BAY 2 markings (lightweight flat plates)
        body = room.body()
        paint = 0.002
        rows_z = [lens.depth_at(r) for r in (500, 524, 548, 574, 600)]
        for ri, (za, zb) in enumerate(zip(rows_z, rows_z[1:] + [FRONT - 0.115], strict=False)):
            stagger = 0.46 if ri % 2 else 0.0
            for ix in range(-8, 9):
                xa = ix * 0.92 + stagger
                xb = xa + 0.92
                if (ix + ri) % 2 == 0:
                    body.plate(
                        [
                            (xa + 0.010, 0.001, za + 0.010),
                            (xb - 0.010, 0.001, za + 0.010),
                            (xb - 0.010, 0.001, zb - 0.010),
                            (xa + 0.010, 0.001, zb - 0.010),
                        ],
                        "pavement-alt",
                        UP,
                    )
        for z in rows_z[1:]:
            body.plate(
                [(-14, paint, z - 0.008), (14, paint, z - 0.008), (14, paint, z + 0.008), (-14, paint, z + 0.008)],
                "paving-joints",
                UP,
            )
        for ri, (za, zb) in enumerate(zip(rows_z, rows_z[1:] + [FRONT - 0.115], strict=False)):
            stagger = 0.46 if ri % 2 else 0.0
            for ix in range(-12, 13):
                jx = ix * 0.92 + stagger
                body.plate(
                    [
                        (jx - 0.007, paint, za),
                        (jx + 0.007, paint, za),
                        (jx + 0.007, paint, zb),
                        (jx - 0.007, paint, zb),
                    ],
                    "paving-joints",
                    UP,
                )

        # Subtle painted safety platform margin strip along the back apron (behind walkable zone)
        apron_z = lens.depth_at(507)
        body.plate(
            [(-7.0, paint, wall), (7.0, paint, wall), (7.0, paint, apron_z), (-7.0, paint, apron_z)],
            "kerb",
            UP,
        )

        # The coach bay painted on the floor: crisp golden-amber frame with clean inner accent line
        left, right, near, far = BAY
        x0, x1 = lens.floor(left, near).x, lens.floor(right, near).x
        z0, z1 = lens.depth_at(far), lens.depth_at(near)
        line = 0.072
        for pts in (
            [(x0, z0), (x1, z0), (x1, z0 + line), (x0, z0 + line)],
            [(x0, z1 - line), (x1, z1 - line), (x1, z1), (x0, z1)],
            [(x0, z0), (x0 + line, z0), (x0 + line, z1), (x0, z1)],
            [(x1 - line, z0), (x1, z0), (x1, z1), (x1 - line, z1)],
        ):
            body.plate([(x, 1.5 * paint, z) for x, z in pts], "bay-line", UP)
        in_off = line + 0.055
        in_w = 0.026
        in_len = 0.28
        for cx_c, dx_c in ((x0 + in_off, 1), (x1 - in_off, -1)):
            for cz_c, dz_c in ((z0 + in_off, 1), (z1 - in_off, -1)):
                xa, xb = sorted((cx_c, cx_c + dx_c * in_len))
                za, zb = sorted((cz_c, cz_c + dz_c * in_w))
                body.plate([(xa, 1.5 * paint, za), (xb, 1.5 * paint, za), (xb, 1.5 * paint, zb), (xa, 1.5 * paint, zb)], "bay-line", UP)
                xa2, xb2 = sorted((cx_c, cx_c + dx_c * in_w))
                za2, zb2 = sorted((cz_c, cz_c + dz_c * in_len))
                body.plate([(xa2, 1.5 * paint, za2), (xb2, 1.5 * paint, za2), (xb2, 1.5 * paint, zb2), (xa2, 1.5 * paint, zb2)], "bay-line", UP)
        room.sign(
            "bay-number",
            "BAY 2",
            "bay-line",
            0.3,
            (x1 - 0.72, 2.5 * paint, (z0 + z1) / 2),
            turn=(-90, 0, 0),
            spacing=1.3,
        )
        body.finish("forecourt-paving")

    # --- The Art-Deco station hall: facade, pilasters, tiled dado, clerestory, roof & props. ---

    def hall(self) -> None:
        """The station hall building split into spatially localized meshes for fast Three.js
        raycast culling: shell walls, attic frieze, barrel-vault roof & exterior, flanking yard
        walls, stepped piers, dado, arched clerestories, clock, posters, bench, and litter bin."""
        lens, wall = self.lens, self.wall
        ex, ey, ew, eh = EXIT
        ex0 = self.x_px(ex)
        ex1 = self.x_px(ex + ew)
        ey_top = self.y_px(ey)
        wall_top = self.y_px(-45)  # rises slightly above top of screen
        hall_left = -6.8
        hall_right = 6.8
        back_z = wall - HALL_DEPTH

        # 1. Main station hall masonry shell (very few tris across the full screen!)
        body = self._begin()
        add_beveled_box(body, (hall_left, 0, back_z), (ex0, wall_top, wall), "hall", bevel=0.0)
        add_beveled_box(body, (ex1, 0, back_z), (hall_right, wall_top, wall), "hall", bevel=0.0)
        add_beveled_box(body, (ex0, ey_top, back_z), (ex1, wall_top, wall), "hall", bevel=0.0)
        add_beveled_box(
            body,
            (ex0 - 0.1, 0, back_z),
            (ex1 + 0.1, ey_top + 0.1, wall - EXIT_BACK - 0.12),
            "hall",
            bevel=0.0,
        )
        # Recessed decorative Art-Deco bay & concourse wall alcoves (crisp flat boxes -> low tris!)
        dado_y = self.y_px(430)
        canopy_lo = self.y_px(90)
        string_y = self.y_px(214)
        for sa, sb in ((-80, 52), (82, 244), (272, 434), (464, 940)):
            x0, x1 = self.x_px(sa), self.x_px(sb)
            add_beveled_box(body, (x0, string_y - 0.020, wall), (x1, string_y + 0.022, wall + 0.036), "pilaster", bevel=0.0)
        for pa, pb, y_top_px in ((-60, 48, 224), (86, 240, 224), (276, 430, 224), (470, 936, 108)):
            x0, x1 = self.x_px(pa), self.x_px(pb)
            y_hi = self.y_px(y_top_px)
            add_beveled_box(body, (x0, dado_y + 0.10, wall - 0.01), (x1, y_hi, wall + 0.016), "hall-recess", bevel=0.0)
            if (x1 - x0) > 0.7:
                add_beveled_box(
                    body,
                    (x0 + 0.08, dado_y + 0.17, wall + 0.012),
                    (x1 - 0.08, min(y_hi - 0.08, string_y - 0.08 if y_top_px > 150 else y_hi - 0.08), wall + 0.022),
                    "wall-deep",
                    bevel=0.0,
                )
        self._finish("hall-shell")

        # 2. Upper attic frieze & cornice (narrow top strip above canopy: only ~6% of rays!)
        body = self._begin()
        canopy_hi = self.y_px(40)
        frieze_bot = canopy_hi - 0.04
        frieze_top = wall_top - 0.12
        add_beveled_box(
            body,
            (hall_left - 0.04, frieze_bot, back_z - 0.04),
            (hall_right + 0.04, frieze_top, wall + 0.04),
            "hall-recess",
            bevel=0.0,
        )
        add_beveled_box(
            body,
            (hall_left - 0.06, frieze_bot + 0.06, wall + 0.02),
            (hall_right + 0.06, frieze_bot + 0.12, wall + 0.075),
            "pilaster",
            bevel=0.0,
        )
        for ix in range(-9, 10):
            rx = ix * 0.72
            add_beveled_box(
                body,
                (rx - 0.075, frieze_bot + 0.10, wall + 0.02),
                (rx + 0.075, frieze_top - 0.02, wall + 0.088),
                "pilaster",
                bevel=0.008,
            )
            add_beveled_box(
                body,
                (rx - 0.022, frieze_bot + 0.12, wall + 0.075),
                (rx + 0.022, frieze_top - 0.03, wall + 0.105),
                "stone-trim",
                bevel=0.0,
            )
        add_beveled_box(
            body,
            (hall_left - 0.14, frieze_top, back_z - 0.12),
            (hall_right + 0.14, frieze_top + 0.18, wall + 0.14),
            "stone-trim",
            bevel=0.020,
        )
        self._finish("hall-attic")

        # 3. Barrel-vault roof, central Art-Deco crown & side gable exterior (outside cam_main -> 0 ray hits!)
        body = self._begin()
        # Stepped Art-Deco central crown pediment + sweeping curved glazed barrel-vault concourse roof!
        roof_y = frieze_top + 0.16
        # Central stepped Art-Deco front entrance crown rising proudly above the cornice (magnificent in overview!)
        add_beveled_box(
            body, (-2.65, roof_y, wall - 0.65), (2.65, roof_y + 0.68, wall + 0.08), "hall", bevel=0.022
        )
        add_beveled_box(
            body, (-1.65, roof_y + 0.58, wall - 0.55), (1.65, roof_y + 1.08, wall + 0.10), "pilaster", bevel=0.020
        )
        add_beveled_box(
            body, (-2.75, roof_y + 0.64, wall - 0.72), (2.75, roof_y + 0.78, wall + 0.16), "stone-trim", bevel=0.018
        )
        add_beveled_box(
            body, (-1.75, roof_y + 1.04, wall - 0.62), (1.75, roof_y + 1.18, wall + 0.16), "stone-trim", bevel=0.018
        )
        # Vertical Art-Deco stone flutes & glowing central accent slit on crown pediment
        for fx in (-1.15, -0.58, 0.58, 1.15):
            add_beveled_box(
                body, (fx - 0.055, roof_y + 0.12, wall + 0.07), (fx + 0.055, roof_y + 1.02, wall + 0.135), "stone-trim", bevel=0.008
            )
        add_beveled_box(
            body, (-0.12, roof_y + 0.24, wall + 0.08), (0.12, roof_y + 0.96, wall + 0.125), "glass-warm", bevel=0.004
        )

        # Sweeping curved glazed barrel-vault concourse skylight running across the roof deck!
        vault_z0 = back_z + 0.85
        vault_z1 = wall - 0.82
        vault_zm = (vault_z0 + vault_z1) * 0.5
        vault_rz = (vault_z1 - vault_z0) * 0.5
        vault_base_y = roof_y + 0.26
        vault_rise = 0.88
        # Raised stone skylight curb base
        add_beveled_box(
            body, (-5.65, roof_y - 0.02, vault_z0 - 0.08), (5.65, vault_base_y + 0.02, vault_z1 + 0.08), "canopy-roof", bevel=0.018
        )
        # Smooth curved warm-amber glazed barrel-vault arch lofted along X!
        arch_steps = 12
        vault_prof = [
            (
                vault_base_y + vault_rise * math.sin(math.pi * i / arch_steps),
                vault_zm - vault_rz * math.cos(math.pi * i / arch_steps),
            )
            for i in range(arch_steps + 1)
        ] + [(vault_base_y, vault_z1), (vault_base_y, vault_z0)]
        add_loft(
            body,
            [[(-5.48, py, pz) for py, pz in vault_prof], [(5.48, py, pz) for py, pz in vault_prof]],
            "exit-glow",
            cap_start=True,
            cap_end=True,
            smooth=True,
        )
        # Sculpted arched dark-steel structural ribs & longitudinal ridge beam spanning the barrel vault!
        for rx_rib in (-5.50, -3.66, -1.83, 0.0, 1.83, 3.66, 5.50):
            rib_spine = [
                (
                    rx_rib,
                    vault_base_y + (vault_rise + 0.025) * math.sin(math.pi * i / 10),
                    vault_zm - (vault_rz + 0.025) * math.cos(math.pi * i / 10),
                )
                for i in range(11)
            ]
            add_curved_tube(body, rib_spine, [0.048] * len(rib_spine), "strut", sides=6, smooth=False, up_hint=(1, 0, 0))
        # Longitudinal skylight ridge purlin + twin flank glazing bars
        for ang_deg in (42, 90, 138):
            a = math.radians(ang_deg)
            py = vault_base_y + (vault_rise + 0.022) * math.sin(a)
            pz = vault_zm - (vault_rz + 0.022) * math.cos(a)
            add_beveled_box(
                body, (-5.52, py - 0.024, pz - 0.024), (5.52, py + 0.024, pz + 0.024), "strut", bevel=0.0
            )
        # Twin cylindrical cast-iron rooftop ventilator cowls flanking the barrel vault
        for vx in (-6.12, 6.12):
            vz = vault_zm
            add_lathe(
                body,
                vx,
                vz,
                [(roof_y, 0.22), (roof_y + 0.56, 0.18), (roof_y + 0.62, 0.28), (roof_y + 0.78, 0.28), (roof_y + 0.90, 0.0)],
                "pillar-dark",
                sides=10,
                smooth=False,
            )

        # Arched backlit Art-Deco industrial windows + copper/iron rain downspouts on left & right side gables!
        for sx_wall, side_dir in ((hall_left, -1), (hall_right, 1)):
            # Stepped stone dado band wrapping around side walls
            add_beveled_box(
                body,
                (sx_wall + (0.0 if side_dir > 0 else -0.05), 0.0, back_z),
                (sx_wall + (0.05 if side_dir > 0 else 0.0), 0.58, wall),
                "tiles",
                bevel=0.0,
            )
            # Vertical rain downspout pipe near front side corner
            dp_x = sx_wall + side_dir * 0.07
            dp_z = wall - 0.35
            add_curved_tube(
                body, [(dp_x, 0.0, dp_z), (dp_x, frieze_top, dp_z)], [0.042, 0.042], "iron", sides=8, up_hint=(0, 0, 1)
            )
            for wz in (wall - 1.38, wall - 2.98):
                # Glowing recessed side window + crisp mullion crossbars
                add_beveled_box(
                    body,
                    (sx_wall - 0.04, 1.32, wz - 0.54),
                    (sx_wall + 0.04, 2.62, wz + 0.54),
                    "frame",
                    bevel=0.010,
                )
                add_beveled_box(
                    body,
                    (sx_wall + side_dir * 0.01, 1.40, wz - 0.46),
                    (sx_wall + side_dir * 0.055, 2.54, wz + 0.46),
                    "exit-glow",
                    bevel=0.0,
                )
                # Horizontal & vertical mullions on side gable windows
                add_beveled_box(
                    body,
                    (sx_wall + side_dir * 0.03, 1.94, wz - 0.48),
                    (sx_wall + side_dir * 0.068, 2.00, wz + 0.48),
                    "frame",
                    bevel=0.0,
                )
                add_beveled_box(
                    body,
                    (sx_wall + side_dir * 0.03, 1.38, wz - 0.03),
                    (sx_wall + side_dir * 0.068, 2.56, wz + 0.03),
                    "frame",
                    bevel=0.0,
                )
        self._finish("hall-roof-exterior")

        # 4. Flanking station coach-yard boundary walls, piers & streetlamps (outside cam_main -> 0 ray hits!)
        for side_s, side_name in ((-1, "yard-left"), (1, "yard-right")):
            body = self._begin()
            wx_in = side_s * (hall_right + 0.02)
            wx_out = side_s * 12.6
            xa, xb = min(wx_in, wx_out), max(wx_in, wx_out)
            wz = wall - 0.15
            add_beveled_box(body, (xa, 0.0, wz - 0.24), (xb, 0.92, wz + 0.24), "brick-shade", bevel=0.012)
            add_beveled_box(body, (xa - 0.04, 0.90, wz - 0.29), (xb + 0.04, 1.04, wz + 0.29), "stone-trim", bevel=0.010)
            add_beveled_box(body, (xa, 1.62, wz - 0.03), (xb, 1.68, wz + 0.03), "iron", bevel=0.0)
            add_beveled_box(body, (xa, 1.12, wz - 0.025), (xb, 1.17, wz + 0.025), "iron", bevel=0.0)
            for pk in range(11):
                px_r = xa + 0.35 + pk * (xb - xa - 0.70) / 10
                add_beveled_box(body, (px_r - 0.016, 1.02, wz - 0.016), (px_r + 0.016, 1.72, wz + 0.016), "iron", bevel=0.0)
            pier_x = side_s * 12.65
            add_beveled_box(body, (pier_x - 0.32, 0.0, wz - 0.34), (pier_x + 0.32, 1.88, wz + 0.34), "pilaster", bevel=0.016)
            add_beveled_box(body, (pier_x - 0.38, 1.84, wz - 0.40), (pier_x + 0.38, 2.02, wz + 0.40), "stone-trim", bevel=0.012)
            add_ellipsoid(body, (pier_x, 2.24, wz), (0.19, 0.21, 0.19), "bulb", u_segs=10, v_segs=5)
            for bx_bol in (side_s * 7.65, side_s * 10.6):
                add_lathe(
                    body,
                    bx_bol,
                    FRONT - 0.34,
                    [(0.0, 0.085), (0.14, 0.075), (0.72, 0.062), (0.78, 0.074), (0.86, 0.0)],
                    "iron",
                    sides=8,
                    smooth=False,
                )
            lamp_x = side_s * 8.8
            lamp_z = FRONT - 0.32
            add_lathe(
                body,
                lamp_x,
                lamp_z,
                [(0.0, 0.13), (0.08, 0.13), (0.14, 0.09), (0.55, 0.08), (0.62, 0.05), (2.75, 0.036), (2.82, 0.065)],
                "iron",
                sides=10,
                smooth=True,
            )
            add_lathe(
                body,
                lamp_x,
                lamp_z,
                [(2.80, 0.07), (2.86, 0.115), (3.12, 0.145), (3.15, 0.11)],
                "bulb",
                sides=8,
                smooth=False,
            )
            add_lathe(
                body,
                lamp_x,
                lamp_z,
                [(3.12, 0.175), (3.18, 0.16), (3.30, 0.05), (3.38, 0.0)],
                "iron-dark",
                sides=8,
                smooth=False,
            )
            self._finish(side_name)

        # Stylized indie travel-poster Punland skyline in STYLE.md's depth ramp (depth-1..3, framed in overview!)
        # Heights tuned so stepped Art-Deco crowns & spires read clearly inside overview.png!
        city = self.room.body()
        # Subtle dark dusk urban ground apron behind the station yard so overview sits seamlessly on a city block!
        city.plate(
            [(-65.0, -KERB, -110.0), (65.0, -KERB, -110.0), (65.0, -KERB, wall - 0.1), (-65.0, -KERB, wall - 0.1)],
            "road",
            UP,
        )

        def far_tower(x0: float, x1: float, h: float, z0: float, z1: float, *, crown: bool = False, spire: float = 0.0) -> None:
            self.room.far(city, box((x0, -KERB, z0), (x1, h, z1)))
            if crown:
                cx_t, cz_t = (x0 + x1) * 0.5, (z0 + z1) * 0.5
                hw_t, hd_t = (x1 - x0) * 0.34, (z1 - z0) * 0.34
                self.room.far(city, box((cx_t - hw_t, h - 0.2, cz_t - hd_t), (cx_t + hw_t, h + 1.4, cz_t + hd_t)))
                if spire > 0:
                    self.room.far(city, box((cx_t - 0.22, h + 1.1, cz_t - 0.22), (cx_t + 0.22, h + 1.4 + spire, cz_t + 0.22)))

        # Mid-ground terraces & Art-Deco warehouses (depth-1, well clear behind the station!)
        far_tower(-24.0, -16.5, 4.4, -22.0, -17.5)
        far_tower(-15.5, -9.0, 5.8, -24.5, -19.5, crown=True)
        far_tower(-7.2, -1.5, 4.9, -27.5, -22.5)
        far_tower(8.5, 14.8, 5.5, -24.0, -19.0, crown=True)
        far_tower(16.0, 23.0, 4.2, -21.5, -17.0)
        # Far stepped Art-Deco Punland skyline towers with visible crowns & spires (depth-2, z=-34..-44)
        far_tower(-21.0, -14.5, 7.6, -40.0, -35.0, crown=True, spire=1.8)
        far_tower(-12.5, -6.5, 9.2, -43.0, -37.5, crown=True, spire=2.4)
        far_tower(-4.5, 1.5, 8.4, -41.5, -36.5, crown=True, spire=1.6)
        far_tower(3.5, 9.5, 8.8, -42.5, -37.0, crown=True, spire=2.2)
        far_tower(11.5, 17.5, 7.2, -39.5, -34.5, crown=True)
        # Distant pale-violet skyline silhouettes (depth-3, z=-58..-66)
        far_tower(-18.0, -10.5, 11.2, -64.0, -58.0, crown=True, spire=2.6)
        far_tower(-7.5, 0.5, 12.6, -66.0, -60.0, crown=True, spire=3.2)
        far_tower(3.5, 11.0, 10.8, -64.5, -58.5, crown=True, spire=2.2)
        city.finish("city")

        # 5. Architectural stepped Art-Deco wall pilasters (one tiny localized mesh per pier!)
        pilaster_cols = (68, 258, 448, 956)
        for pi, col in enumerate(pilaster_cols):
            body = self._begin()
            px = self.x_px(col)
            add_beveled_box(body, (px - 0.145, dado_y, wall - 0.02), (px + 0.145, canopy_lo + 0.04, wall + 0.052), "hall-recess", bevel=0.010)
            add_beveled_box(body, (px - 0.105, dado_y, wall - 0.02), (px + 0.105, canopy_lo + 0.04, wall + 0.082), "pilaster", bevel=0.012)
            add_beveled_box(body, (px - 0.036, dado_y + 0.08, wall + 0.072), (px + 0.036, canopy_lo - 0.16, wall + 0.102), "stone-trim", bevel=0.0)
            add_beveled_box(body, (px - 0.13, canopy_lo - 0.21, wall + 0.05), (px + 0.13, canopy_lo - 0.175, wall + 0.105), "brass", bevel=0.004)
            add_beveled_box(body, (px - 0.17, canopy_lo - 0.175, wall - 0.02), (px + 0.17, canopy_lo + 0.02, wall + 0.115), "stone-trim", bevel=0.012)
            add_beveled_box(body, (px - 0.145, 0.0, wall - 0.02), (px + 0.145, dado_y + 0.035, wall + 0.092), "pillar", bevel=0.012)
            self._finish(f"hall-pier-{pi}")

        # 6. Upper PA speaker roundel medallion above the Cop zone (own tiny mesh!)
        body = self._begin()
        ux0, ux1 = self.x_px(978), self.x_px(1038)
        uy_top, uy_bot = self.y_px(118), self.y_px(190)
        add_beveled_box(body, (ux0, uy_bot, wall - 0.01), (ux1, uy_top, wall + 0.018), "hall-recess", bevel=0.0)
        mcx, mcy = (ux0 + ux1) * 0.5, (uy_bot + uy_top) * 0.5
        mr = 0.115
        m_ring = [(mcx + mr * math.cos(2 * math.pi * i / 14), mcy + mr * math.sin(2 * math.pi * i / 14)) for i in range(14)]
        add_extrude_xy(body, m_ring, wall + 0.014, wall + 0.036, "iron", bevel=0.004, smooth_side=True)
        m_in = [(mcx + mr * 0.78 * math.cos(2 * math.pi * i / 14), mcy + mr * 0.78 * math.sin(2 * math.pi * i / 14)) for i in range(14)]
        add_extrude_xy(body, m_in, wall + 0.030, wall + 0.044, "brass", bevel=0.002, smooth_side=True)
        for dy_louv in (-0.042, 0.0, 0.042):
            lw = 0.068 if dy_louv == 0.0 else 0.050
            add_beveled_box(
                body, (mcx - lw, mcy + dy_louv - 0.007, wall + 0.042), (mcx + lw, mcy + dy_louv + 0.007, wall + 0.050), "iron-dark", bevel=0.0
            )
        self._finish("hall-pa-medallion")

        # 7. Glazed station subway-tile dado & brass handrails along lower wall (narrow lower band!)
        body = self._begin()
        for xa, xb in ((hall_left, ex0 - 0.02), (ex1 + 0.02, hall_right)):
            add_beveled_box(body, (xa, 0.0, wall - 0.02), (xb, 0.115, wall + 0.055), "pillar-dark", bevel=0.0)
            add_beveled_box(body, (xa, 0.10, wall - 0.01), (xb, dado_y, wall + 0.036), "tiles", bevel=0.0)
            for ty in (0.21, 0.32, 0.43):
                if ty < dado_y - 0.04:
                    add_beveled_box(body, (xa, ty - 0.008, wall + 0.030), (xb, ty + 0.008, wall + 0.042), "tile-grout", bevel=0.0)
            add_beveled_box(body, (xa, dado_y - 0.012, wall - 0.01), (xb, dado_y + 0.048, wall + 0.068), "dado-rail", bevel=0.014)
            add_beveled_box(body, (xa, dado_y - 0.022, wall + 0.032), (xb, dado_y - 0.008, wall + 0.048), "brass", bevel=0.0)
        self._finish("hall-dado")

        for ri, (ra, rb) in enumerate(((94, 232), (284, 422))):
            body = self._begin()
            rx0, rx1 = self.x_px(ra), self.x_px(rb)
            ry = dado_y - 0.135
            rz = wall + 0.088
            add_curved_tube(
                body,
                [(rx0, ry, wall + 0.03), (rx0, ry, rz), (rx1, ry, rz), (rx1, ry, wall + 0.03)],
                [0.012, 0.013, 0.013, 0.012],
                "brass",
                sides=8,
                up_hint=(0, 1, 0),
            )
            for bx in (rx0, (rx0 + rx1) * 0.5, rx1):
                add_beveled_box(body, (bx - 0.020, ry - 0.020, wall + 0.030), (bx + 0.020, ry + 0.020, wall + 0.056), "iron", bevel=0.0)
            self._finish(f"bay-rail-{ri}")

        # 8. Far-left peeking timetable, arched clerestories, clock, posters, bench, litter bin (each its own mesh!)
        self._begin()
        self._left_timetable_peek()
        self._finish("left-timetable")

        for ci, (xa_p, xb_p, ya_p, yb_p, ar) in enumerate((
            (98, 228, 152, 200, 0.09),
            (288, 418, 152, 200, 0.09),
            (490, 594, 110, 150, 0.08),
            (706, 810, 110, 150, 0.08),
            (832, 926, 110, 150, 0.08),
        )):
            self._begin()
            self._clerestory_window(xa_p, xb_p, ya_p, yb_p, arch_rise=ar)
            self._finish(f"clerestory-{ci}")

        self._begin()
        self._station_clock(650, 128)
        self._finish("station-clock")

        for pi, p_args in enumerate((
            (108, 250, 100, 130, "poster-red", "LIVE MUSIC", "THE THREE CROWS", "crows"),
            (300, 270, 84, 110, "poster-violet", "PUNLAND", "DREAM BIG", "skyline"),
            (800, 230, 64, 88, "poster-red", "GIGS", "EVERY NIGHT", "mic"),
        )):
            self._begin()
            self.poster(*p_args[:7], motif=p_args[7])
            self._finish(f"poster-case-{pi}")

        self._begin()
        self._bench()
        self._finish("waiting-bench")

        self._begin()
        self._litter_bin(812)
        self._finish("litter-bin")

    def _left_timetable_peek(self) -> None:
        """A small brass-framed station route timetable peeking in on the far-left wall edge
        (left of Bay 1 pillar) so the station reads as extending naturally beyond the frame."""
        body, wall = self.building, self.wall
        xa, xb = self.x_px(-18), self.x_px(40)
        yt, yb = self.y_px(262), self.y_px(356)
        add_frame_border(body, xa, yb, xb, yt, wall, wall + 0.048, 0.024, "frame", bevel=0.007)
        add_beveled_box(body, (xa - 0.004, yb - 0.004, wall + 0.006), (xb + 0.004, yt + 0.004, wall + 0.032), "map", bevel=0.002)
        # Stylized schedule header & route lines on the timetable sheet
        add_beveled_box(body, (xa + 0.03, yt - 0.11, wall + 0.030), (xb - 0.03, yt - 0.03, wall + 0.038), "fascia", bevel=0.001)
        for k in range(5):
            ly = yt - 0.17 - k * 0.09
            if ly > yb + 0.05:
                add_beveled_box(
                    body,
                    (xa + 0.04, ly - 0.012, wall + 0.030),
                    (xb - 0.04, ly + 0.012, wall + 0.037),
                    "map-road" if k % 2 == 0 else "dusk-blue",
                    bevel=0.001,
                )

    def _clerestory_window(
        self, x0_px: float, x1_px: float, y0_px: float, y1_px: float, arch_rise: float = 0.085
    ) -> None:
        """A recessed warm-glowing arched Art-Deco concourse transom window with hollow curved
        frame, crisp mullions, stepped stone sill, and subtle silhouetted interior rafters."""
        body, wall = self.building, self.wall
        xa, xb = self.x_px(x0_px), self.x_px(x1_px)
        yt, yb = self.y_px(y0_px), self.y_px(y1_px)
        w = xb - xa
        h = yt - yb
        rise = min(arch_rise, h * 0.42)
        xm = (xa + xb) * 0.5
        shoulder_y = yt - rise

        # Warm glowing arched amber glass backing recessed inside the frame
        arch_poly = arched_rect_m(xa - 0.004, yb - 0.004, xb + 0.004, yt + 0.004, rise, steps=8)
        add_extrude_xy(body, arch_poly, wall + 0.004, wall + 0.032, "door-glass", smooth_side=False)

        # Brighter warm cream-gold upper glow band inside the arched top
        upper_poly = arched_rect_m(xa + 0.016, yb + h * 0.42, xb - 0.016, yt - 0.012, rise * 0.92, steps=8)
        add_extrude_xy(body, upper_poly, wall + 0.028, wall + 0.038, "glass-warm", smooth_side=False)

        # Subtle silhouetted waiting-hall interior arch/rafter hints inside the warm glass
        for rx_frac in (0.28, 0.72):
            rx = xa + w * rx_frac
            add_beveled_box(
                body,
                (rx - 0.035, yb + 0.01, wall + 0.034),
                (rx + 0.035, yb + h * 0.52, wall + 0.041),
                "vestibule-wall",
                bevel=0.0,
            )

        # Real hollow arched beveled dark-iron perimeter frame standing proud of glass
        add_arched_frame(body, xa, yb, xb, yt, rise, wall, wall + 0.062, 0.030, "frame", steps=8)

        # Crisp Art-Deco iron mullions (vertical panes + springline horizontal transom bar)
        panes = 4 if w > 0.88 else 3
        for k in range(1, panes):
            mx = xa + w * k / panes
            # Clamp vertical mullion top cleanly under the elliptical arch curve
            dx_norm = abs(mx - xm) / max(w * 0.5, 1e-4)
            arch_y = shoulder_y + rise * math.sqrt(max(0.0, 1.0 - dx_norm * dx_norm))
            add_beveled_box(
                body, (mx - 0.011, yb, wall + 0.038), (mx + 0.011, arch_y, wall + 0.056), "frame", bevel=0.0
            )
        # Horizontal springline transom bar
        add_beveled_box(
            body, (xa, shoulder_y - 0.010, wall + 0.038), (xb, shoulder_y + 0.010, wall + 0.056), "frame", bevel=0.0
        )
        # Tiny brass Art-Deco keystone stud at apex of arch
        add_beveled_box(
            body, (xm - 0.022, yt + 0.002, wall + 0.040), (xm + 0.022, yt + 0.044, wall + 0.072), "stone-trim", bevel=0.006
        )
        # Stepped beveled stone sill ledge beneath transom
        add_beveled_box(
            body, (xa - 0.048, yb - 0.062, wall), (xb + 0.048, yb - 0.026, wall + 0.084), "stone-trim", bevel=0.008
        )

    def _station_clock(self, cx_px: float, cy_px: float) -> None:
        """A sculpted Art-Deco sunburst brass-and-iron vintage station clock centered above Departures."""
        body, wall = self.building, self.wall
        cx = self.x_px(cx_px)
        cy = self.y_px(cy_px)
        r_outer = 0.212
        r_face = 0.164
        sides = 24

        # Stepped Art-Deco stone keystone plaque backing the clock into the concourse wall
        add_beveled_box(
            body, (cx - 0.26, cy - 0.10, wall), (cx + 0.26, cy + 0.10, wall + 0.042), "pilaster", bevel=0.012
        )
        add_beveled_box(
            body, (cx - 0.11, cy - 0.24, wall), (cx + 0.11, cy + 0.255, wall + 0.048), "stone-trim", bevel=0.012
        )

        # Turned dark-iron outer drum casing (facing +Z: revolve in XY plane along Z!)
        rings_case = []
        for z_off, rad in (
            (0.032, r_outer * 0.88),
            (0.055, r_outer),
            (0.105, r_outer),
            (0.122, r_outer * 0.92),
        ):
            rings_case.append(
                [
                    (cx + rad * math.cos(2 * math.pi * i / sides), cy + rad * math.sin(2 * math.pi * i / sides), wall + z_off)
                    for i in range(sides)
                ]
            )
        add_loft(body, rings_case, "iron", cap_start=True, cap_end=True, smooth=True)

        # Gleaming stepped brass outer bezel ring
        rings_bezel = []
        for z_off, rad in (
            (0.106, r_outer * 0.94),
            (0.128, r_outer * 0.90),
            (0.136, r_face + 0.008),
        ):
            rings_bezel.append(
                [
                    (cx + rad * math.cos(2 * math.pi * i / sides), cy + rad * math.sin(2 * math.pi * i / sides), wall + z_off)
                    for i in range(sides)
                ]
            )
        add_loft(body, rings_bezel, "brass", cap_start=False, cap_end=True, smooth=True)

        # Cream clock face disc
        face_ring = [
            (cx + r_face * math.cos(2 * math.pi * i / sides), cy + r_face * math.sin(2 * math.pi * i / sides), wall + 0.138)
            for i in range(sides)
        ]
        face_back = [(p[0], p[1], wall + 0.132) for p in face_ring]
        add_loft(body, [face_back, face_ring], "clock-face", cap_start=False, cap_end=True, smooth=True)

        # 12 raised Art-Deco baton hour markers around the dial
        for h in range(12):
            ang = math.radians(90 - h * 30)
            ca, sa = math.cos(ang), math.sin(ang)
            major = h % 3 == 0
            r0 = r_face * (0.65 if major else 0.78)
            r1 = r_face * 0.91
            w = 0.012 if major else 0.006
            px_v, py_v = -sa * w, ca * w
            poly = [
                (cx + r0 * ca - px_v, cy + r0 * sa - py_v),
                (cx + r1 * ca - px_v, cy + r1 * sa - py_v),
                (cx + r1 * ca + px_v, cy + r1 * sa + py_v),
                (cx + r0 * ca + px_v, cy + r0 * sa + py_v),
            ]
            add_extrude_xy(body, poly, wall + 0.137, wall + 0.145, "iron-dark")

        # Tapered vintage station clock hands set to dusk (~8:10, clean open V-angle!)
        for ang_deg, length, width, z_hi in ((155, r_face * 0.56, 0.013, 0.150), (32, r_face * 0.78, 0.009, 0.153)):
            ang = math.radians(ang_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            px_v, py_v = -sa * width, ca * width
            poly = [
                (cx - 0.028 * ca - px_v, cy - 0.028 * sa - py_v),
                (cx + length * ca - px_v * 0.35, cy + length * sa - py_v * 0.35),
                (cx + length * ca + px_v * 0.35, cy + length * sa + py_v * 0.35),
                (cx - 0.028 * ca + px_v, cy - 0.028 * sa + py_v),
            ]
            add_extrude_xy(body, poly, wall + 0.144, wall + z_hi, "iron-dark")

        # Brass centre hub boss, stepped Art-Deco top finial & graceful flanking brass speedline wings!
        add_ellipsoid(body, (cx, cy, wall + 0.152), (0.019, 0.019, 0.010), "brass", u_segs=10, v_segs=4)
        add_beveled_box(
            body, (cx - 0.042, cy + r_outer - 0.01, wall + 0.048), (cx + 0.042, cy + r_outer + 0.042, wall + 0.112), "brass", bevel=0.007
        )
        add_beveled_box(
            body, (cx - 0.022, cy + r_outer + 0.036, wall + 0.056), (cx + 0.022, cy + r_outer + 0.072, wall + 0.104), "sign-gold", bevel=0.005
        )
        for side_s in (-1, 1):
            for dy, span, mat in ((0.042, 0.088, "iron"), (0.0, 0.128, "sign-gold"), (-0.042, 0.088, "iron")):
                xa = cx + side_s * (r_outer - 0.015)
                xb = cx + side_s * (r_outer + span)
                add_beveled_box(
                    body,
                    (min(xa, xb), cy + dy - 0.011, wall + 0.040),
                    (max(xa, xb), cy + dy + 0.011, wall + 0.082),
                    mat,
                    bevel=0.004,
                )

    def poster(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        part: str,
        title: str,
        under: str,
        motif: str = "",
    ) -> None:
        """A glazed poster display case mounted on the wall with beveled frame, brass corner
        brackets, paper mat, stylized 3D relief graphic, and crisp Bebas Neue typography."""
        room, lens, wall, body = self.room, self.lens, self.wall, self.building
        x0, y_top = lens.at(x, y, wall)[:2]
        x1, y_bot = lens.at(x + w, y + h, wall)[:2]
        pw, ph = x1 - x0, y_top - y_bot
        frame_t = 0.032

        # Real hollow 4-sided beveled display-case frame standing proud of the recessed poster
        add_frame_border(body, x0, y_bot, x1, y_top, wall, wall + 0.058, frame_t, "frame", bevel=0.010, segments=1)
        # Subtle brass corner rivets / trim brackets on the case corners
        for bx in (x0 - frame_t * 0.5, x1 + frame_t * 0.5):
            for by in (y_bot - frame_t * 0.5, y_top + frame_t * 0.5):
                add_beveled_box(
                    body,
                    (bx - 0.014, by - 0.014, wall + 0.052),
                    (bx + 0.014, by + 0.014, wall + 0.064),
                    "brass",
                    bevel=0.002,
                )
        # Recessed poster paper mat (visible in front of back wall, framed inside hollow border!)
        add_beveled_box(
            body, (x0 - 0.004, y_bot - 0.004, wall + 0.008), (x1 + 0.004, y_top + 0.004, wall + 0.036), "paper", bevel=0.0
        )
        # Coloured artwork panel (upper 65%)
        pad = 0.024
        art_bot = y_top - ph * 0.65
        add_beveled_box(
            body,
            (x0 + pad, art_bot, wall + 0.034),
            (x1 - pad, y_top - pad, wall + 0.044),
            part,
            bevel=0.0,
        )
        # Subtle thin decorative brass/ink divider rule between artwork and lower subtitle caption
        add_beveled_box(
            body,
            (x0 + pad + 0.02, art_bot - 0.024, wall + 0.036),
            (x1 - pad - 0.02, art_bot - 0.016, wall + 0.041),
            "brass",
            bevel=0.0,
        )

        # Stylized 3D relief poster art tucked cleanly in the art band
        z_art = wall + 0.044
        cx_art = (x0 + x1) / 2
        if motif == "crows":
            # Three crisp perched crow silhouettes on a golden branch!
            add_beveled_box(
                body,
                (x0 + pad + 0.04, art_bot + 0.052, z_art),
                (x1 - pad - 0.04, art_bot + 0.066, z_art + 0.006),
                "sign-gold",
                bevel=0.0,
            )
            for idx_c, (dx, facing) in enumerate(((-0.145, 1), (0.0, 1), (0.145, -1))):
                bx = cx_art + dx
                by = art_bot + 0.064  # feet perched directly on the golden branch!
                h_sc = 1.15 if idx_c == 1 else 1.0
                crow_poly = [
                    (bx - facing * 0.052, by - 0.008),  # tail tip
                    (bx - facing * 0.022, by + 0.028 * h_sc),  # back
                    (bx - facing * 0.008, by + 0.074 * h_sc),  # shoulder
                    (bx + facing * 0.002, by + 0.108 * h_sc),  # crown
                    (bx + facing * 0.024, by + 0.104 * h_sc),  # forehead
                    (bx + facing * 0.056, by + 0.090 * h_sc),  # beak tip
                    (bx + facing * 0.028, by + 0.080 * h_sc),  # throat
                    (bx + facing * 0.032, by + 0.036 * h_sc),  # breast
                    (bx + facing * 0.010, by - 0.002),  # perched feet on branch
                ]
                add_extrude_xy(body, crow_poly, z_art, z_art + 0.008, "sign-gold", bevel=0.001)
        elif motif == "skyline":
            # Indie travel-poster dusk city skyline silhouette + Art-Deco spire + glowing windows + crescent moon!
            bars = (
                (-0.17, 0.056, 0.11, False),
                (-0.095, 0.066, 0.18, True),
                (-0.01, 0.072, 0.14, False),
                (0.075, 0.064, 0.21, True),
                (0.155, 0.056, 0.12, False),
            )
            for bx_off, bw, bh, has_spire in bars:
                bx_c = cx_art + bx_off
                add_beveled_box(
                    body,
                    (bx_c - bw / 2, art_bot + 0.008, z_art),
                    (bx_c + bw / 2, art_bot + 0.008 + bh, z_art + 0.006),
                    "dusk-blue",
                    bevel=0.0,
                )
                if has_spire:
                    # Stepped Art-Deco crown & antenna spire
                    add_beveled_box(
                        body,
                        (bx_c - bw * 0.30, art_bot + 0.008 + bh, z_art),
                        (bx_c + bw * 0.30, art_bot + 0.008 + bh + 0.026, z_art + 0.006),
                        "dusk-blue",
                        bevel=0.0,
                    )
                    add_beveled_box(
                        body,
                        (bx_c - 0.004, art_bot + 0.008 + bh + 0.024, z_art),
                        (bx_c + 0.004, art_bot + 0.008 + bh + 0.060, z_art + 0.006),
                        "dusk-blue",
                        bevel=0.0,
                    )
                # Tiny warm glowing city window specks on the travel-poster towers!
                for wy_off in (0.045, 0.090, 0.135):
                    if wy_off < bh - 0.025:
                        add_beveled_box(
                            body,
                            (bx_c - 0.010, art_bot + 0.008 + wy_off, z_art + 0.005),
                            (bx_c + 0.010, art_bot + 0.008 + wy_off + 0.014, z_art + 0.0085),
                            "bulb",
                            bevel=0.0,
                        )
            # Crisp crescent moon tucked high in top-right corner, well above `PUNLAND`
            mx, my = x1 - pad - 0.075, y_top - pad - 0.062
            moon_pts = []
            for i in range(9):
                a = math.radians(-55 + 230 * i / 8)
                moon_pts.append((mx + 0.036 * math.cos(a), my + 0.036 * math.sin(a)))
            for i in range(8, -1, -1):
                a = math.radians(-55 + 230 * i / 8)
                moon_pts.append((mx + 0.012 + 0.025 * math.cos(a), my + 0.008 + 0.025 * math.sin(a)))
            add_extrude_xy(body, moon_pts, z_art, z_art + 0.007, "bulb")
            # Tiny golden star tucked top-left
            sx_st, sy_st = x0 + pad + 0.068, y_top - pad - 0.058
            star_poly = []
            for k in range(8):
                r_s = 0.019 if k % 2 == 0 else 0.007
                a = math.pi / 4 * k
                star_poly.append((sx_st + r_s * math.cos(a), sy_st + r_s * math.sin(a)))
            add_extrude_xy(body, star_poly, z_art, z_art + 0.007, "bulb")
        elif motif == "mic":
            # Classic 1930s broadcast ribbon microphone with cradle yoke, grille ribs & radio soundwave arcs!
            add_ellipsoid(
                body,
                (cx_art, art_bot + 0.128, z_art + 0.004),
                (0.035, 0.052, 0.007),
                "sign-gold",
                u_segs=10,
                v_segs=4,
                smooth=False,
            )
            for gy in (-0.018, 0.0, 0.018):
                add_beveled_box(
                    body,
                    (cx_art - 0.031, art_bot + 0.128 + gy - 0.003, z_art + 0.008),
                    (cx_art + 0.031, art_bot + 0.128 + gy + 0.003, z_art + 0.012),
                    "frame",
                    bevel=0.0,
                )
            # Radiating Art-Deco soundwave arcs flanking the vintage microphone
            for side_s in (-1, 1):
                for r_arc in (0.068, 0.098):
                    arc_pts = [
                        (cx_art + side_s * r_arc * math.cos(a), art_bot + 0.128 + r_arc * math.sin(a), z_art + 0.004)
                        for a in (math.radians(-42 + 84 * k / 5) for k in range(6))
                    ]
                    add_curved_tube(body, arc_pts, [0.0045] * len(arc_pts), "bulb", sides=4, smooth=False, up_hint=(0, 0, 1))
            # Cradle U-yoke + stem + circular base
            add_beveled_box(
                body, (cx_art - 0.048, art_bot + 0.072, z_art), (cx_art - 0.038, art_bot + 0.130, z_art + 0.006), "paper", bevel=0.0
            )
            add_beveled_box(
                body, (cx_art + 0.038, art_bot + 0.072, z_art), (cx_art + 0.048, art_bot + 0.130, z_art + 0.006), "paper", bevel=0.0
            )
            add_beveled_box(
                body, (cx_art - 0.048, art_bot + 0.068, z_art), (cx_art + 0.048, art_bot + 0.078, z_art + 0.006), "paper", bevel=0.0
            )
            add_beveled_box(
                body, (cx_art - 0.008, art_bot + 0.022, z_art), (cx_art + 0.008, art_bot + 0.072, z_art + 0.006), "sign-gold", bevel=0.0
            )
            add_beveled_box(
                body, (cx_art - 0.046, art_bot + 0.012, z_art), (cx_art + 0.046, art_bot + 0.026, z_art + 0.006), "sign-gold", bevel=0.0
            )

        metres = lens.metres(wall)
        title_y_frac = 0.28 if motif == "skyline" else (0.24 if motif else 0.31)
        room.sign(
            f"poster-{title.lower().replace(' ', '-')}",
            title,
            "paper",
            0.125 * h * metres,
            tuple(lens.at(x + w / 2, y + 4 + h * title_y_frac, wall + 0.052)),
            spacing=1.1,
        )
        room.sign(
            f"poster-{under.lower().replace(' ', '-')}",
            under,
            "frame",
            0.078 * h * metres,
            tuple(lens.at(x + w / 2, y + h * 0.82, wall + 0.042)),
            spacing=1.1,
        )

    def _bench(self) -> None:
        """A chunky, expressive sculpted British Victorian/Art-Deco station waiting bench under
        the departures board: arched cast-iron scroll-ended frames with readable curved loop
        armrests, ergonomically contoured beveled warm-oak seat & backrest slats, brass carriage
        bolts, and a charming belted vintage leather suitcase resting on the right end of the seat!
        Stays strictly behind z = -2.43 to clear the coach."""
        lens, body = self.lens, self.building
        z_front = lens.depth_at(510)  # -2.454 (coach back is -2.396, 5.8cm clear!)
        z_back = self.wall + 0.045    # -2.731
        x_left = self.x_px(554)
        x_right = self.x_px(744)
        seat_y = 0.35
        back_top_y = 0.72

        # Three sturdy sculpted cast-iron leg standards (chunky readable profile + ornate scrolled ends!)
        leg_xs = (x_left + 0.08, (x_left + x_right) * 0.5, x_right - 0.08)
        for li, lx in enumerate(leg_xs):
            is_end = li in (0, 2)
            # Chunky graceful S-curved front cabriole cast-iron leg (`pillar-dark` catches toon rim!)
            add_curved_tube(
                body,
                [
                    (lx, 0.015, z_front - 0.018),
                    (lx, 0.13, z_front - 0.042),
                    (lx, 0.25, z_front - 0.024),
                    (lx, seat_y, z_front - 0.042),
                ],
                [(0.024, 0.028), (0.020, 0.025), (0.020, 0.025), (0.022, 0.026)],
                "pillar-dark",
                sides=8,
                up_hint=(1, 0, 0),
            )
            # Curved back leg sweeping smoothly up into reclining ergonomic backrest spine
            add_curved_tube(
                body,
                [
                    (lx, 0.015, z_back + 0.042),
                    (lx, 0.17, z_back + 0.062),
                    (lx, seat_y, z_back + 0.056),
                    (lx, 0.52, z_back + 0.032),
                    (lx, back_top_y - 0.01, z_back + 0.010),
                ],
                [(0.022, 0.026), (0.020, 0.024), (0.022, 0.026), (0.020, 0.024), (0.018, 0.022)],
                "pillar-dark",
                sides=8,
                up_hint=(1, 0, 0),
            )
            # Flared cast-iron lion-paw style bolted foot pads at y = 0
            for fz in (z_front - 0.018, z_back + 0.042):
                add_beveled_box(
                    body, (lx - 0.044, 0.0, fz - 0.044), (lx + 0.044, 0.028, fz + 0.044), "iron", bevel=0.008
                )
            # Curved ergonomic under-seat cradle bar
            add_curved_tube(
                body,
                [
                    (lx, seat_y - 0.004, z_front - 0.022),
                    (lx, seat_y - 0.024, (z_front + z_back) * 0.5),
                    (lx, seat_y - 0.006, z_back + 0.056),
                ],
                [0.018, 0.018, 0.018],
                "pillar-dark",
                sides=8,
                up_hint=(1, 0, 0),
            )
            # Chunky sculpted scrolled armrests & ornamental side braces on left and right ends!
            if is_end:
                # Curved sweeping cast-iron loop armrest with proud front scroll volute!
                add_curved_tube(
                    body,
                    [
                        (lx, seat_y + 0.008, z_front - 0.038),
                        (lx, seat_y + 0.145, z_front - 0.026),
                        (lx, seat_y + 0.195, z_front - 0.068),
                        (lx, seat_y + 0.205, (z_front + z_back) * 0.5),
                        (lx, seat_y + 0.220, z_back + 0.036),
                    ],
                    [(0.020, 0.024), (0.019, 0.023), (0.022, 0.026), (0.020, 0.024), (0.018, 0.022)],
                    "pillar-dark",
                    sides=8,
                    up_hint=(1, 0, 0),
                )
                # Decorative brass boss knob on the front curve of each armrest scroll!
                add_ellipsoid(body, (lx, seat_y + 0.188, z_front - 0.036), (0.024, 0.024, 0.020), "brass", u_segs=8, v_segs=4)

        # Horizontal cast-iron under-seat cross-stretcher + subtle curved center arch brace!
        z_mid = (z_front + z_back) * 0.5 + 0.02
        add_curved_tube(
            body,
            [(leg_xs[0], 0.15, z_mid), (leg_xs[2], 0.15, z_mid)],
            [0.014, 0.014],
            "iron",
            sides=8,
            up_hint=(0, 1, 0),
        )
        # Decorative arched cast-iron apron struts between the three legs (readable straight-on!)
        for la, lb in ((leg_xs[0], leg_xs[1]), (leg_xs[1], leg_xs[2])):
            lm = (la + lb) * 0.5
            add_curved_tube(
                body,
                [
                    (la + 0.02, 0.17, z_mid + 0.02),
                    (la + (lb - la) * 0.25, 0.27, z_mid + 0.02),
                    (lm, 0.30, z_mid + 0.02),
                    (la + (lb - la) * 0.75, 0.27, z_mid + 0.02),
                    (lb - 0.02, 0.17, z_mid + 0.02),
                ],
                [0.011] * 5,
                "pillar-dark",
                sides=6,
                up_hint=(0, 0, 1),
            )

        # 4 ergonomically contoured warm-oak seat slats (bullnose front lip slightly rolled!)
        seat_slats = (
            (z_front - 0.014, seat_y + 0.014, 0.058, 0.028, "bench-hi"),
            (z_front - 0.084, seat_y + 0.008, 0.056, 0.025, "bench"),
            (z_front - 0.152, seat_y + 0.002, 0.056, 0.025, "bench-hi"),
            (z_front - 0.218, seat_y + 0.008, 0.054, 0.025, "bench"),
        )
        for sz, sy, sd, st, mat in seat_slats:
            add_beveled_box(
                body,
                (x_left, sy - st * 0.5, sz - sd * 0.5),
                (x_right, sy + st * 0.5, sz + sd * 0.5),
                mat,
                bevel=0.009,
                segments=1,
            )

        # 3 sculpted reclining beveled oak backrest slats with decorative top crest rail & brass bolts!
        back_slats = (
            (0.475, z_back + 0.048, 0.072, "bench"),
            (0.575, z_back + 0.036, 0.074, "bench-hi"),
            (0.680, z_back + 0.024, 0.082, "bench"),
        )
        for by, bz, bh, mat in back_slats:
            add_beveled_box(
                body,
                (x_left, by - bh * 0.5, bz - 0.013),
                (x_right, by + bh * 0.5, bz + 0.017),
                mat,
                bevel=0.009,
                segments=1,
            )
            for lx in leg_xs:
                add_ellipsoid(body, (lx, by, bz + 0.018), (0.009, 0.009, 0.005), "brass", u_segs=8, v_segs=3)

        # Charming storytelling detail: a belted vintage leather travel valise resting on the right
        # end of the bench seat (strictly x > 0.45 and z <= -2.47, 100% clear of coach & walkable!)
        self._bench_suitcase(x_right - 0.25, seat_y + 0.024, (z_front + z_back) * 0.5 + 0.01)

    def _bench_suitcase(self, cx: float, base_y: float, cz: float) -> None:
        """A chunky sculpted vintage leather travel suitcase with rounded corners, stitched
        leather straps, brass corner protectors & clasps, arched grip handle, and retro stickers."""
        body = self.building
        hw, hh, hd = 0.165, 0.118, 0.078
        # Main rounded leather case body extruded cleanly along Z
        case_poly = rounded_rect_m(cx - hw, base_y, cx + hw, base_y + 2 * hh, 0.028, steps=3)
        add_extrude_xy(body, case_poly, cz - hd, cz + hd, "leather", bevel=0.012, smooth_side=True)
        # Mid lid parting seam around suitcase
        add_beveled_box(
            body, (cx - hw - 0.003, base_y + hh * 0.95, cz - hd - 0.003), (cx + hw + 0.003, base_y + hh * 1.08, cz + hd + 0.003), "leather-dark", bevel=0.0
        )
        # Twin buckled dark-leather luggage straps wrapping around the case
        for sx in (cx - hw * 0.52, cx + hw * 0.52):
            add_beveled_box(
                body, (sx - 0.014, base_y - 0.003, cz - hd - 0.007), (sx + 0.014, base_y + 2 * hh + 0.005, cz + hd + 0.007), "leather-dark", bevel=0.002
            )
            # Gleaming brass buckle & latch clasp on front face
            add_beveled_box(
                body, (sx - 0.018, base_y + hh * 0.88, cz + hd + 0.002), (sx + 0.018, base_y + hh * 1.24, cz + hd + 0.015), "brass", bevel=0.002
            )
        # Brass corner reinforcement caps on front corners
        for sx in (cx - hw + 0.014, cx + hw - 0.014):
            for sy in (base_y + 0.014, base_y + 2 * hh - 0.014):
                add_beveled_box(
                    body, (sx - 0.020, sy - 0.020, cz + hd - 0.018), (sx + 0.020, sy + 0.020, cz + hd + 0.005), "brass", bevel=0.004
                )
        # Curved leather carry handle on top of the suitcase!
        top_y = base_y + 2 * hh
        add_curved_tube(
            body,
            [
                (cx - 0.055, top_y - 0.005, cz),
                (cx - 0.048, top_y + 0.042, cz),
                (cx, top_y + 0.054, cz),
                (cx + 0.048, top_y + 0.042, cz),
                (cx + 0.055, top_y - 0.005, cz),
            ],
            [0.010, 0.011, 0.012, 0.011, 0.010],
            "leather-dark",
            sides=6,
            up_hint=(0, 0, 1),
        )
        # Two tiny colorful vintage travel stickers on the front face (`poster-red` & `map-road`)!
        add_beveled_box(
            body, (cx - 0.038, base_y + hh * 1.18, cz + hd - 0.002), (cx + 0.026, base_y + hh * 1.62, cz + hd + 0.006), "poster-red", bevel=0.0
        )
        add_beveled_box(
            body, (cx - 0.015, base_y + hh * 0.36, cz + hd - 0.002), (cx + 0.048, base_y + hh * 0.72, cz + hd + 0.006), "map-road", bevel=0.0
        )

    def _litter_bin(self, col_px: float) -> None:
        """A classic British fluted slate-teal cast-iron hooded station litter bin with raised
        vertical ribs, gleaming brass bands, clearly readable open hooded posting mouth, and
        domed rain cap with brass ball finial."""
        body = self.building
        cx = self.x_px(col_px)
        cz = self.wall + 0.22  # -2.556, strictly behind walkable zone & clear of map stand!
        # Turned stepped cast-iron plinth + slate-teal cylindrical barrel (reads crisply against wall!)
        add_lathe(
            body,
            cx,
            cz,
            [(0.0, 0.176), (0.045, 0.176), (0.08, 0.148), (0.11, 0.154)],
            "pillar-dark",
            sides=14,
            smooth=False,
        )
        add_lathe(
            body,
            cx,
            cz,
            [(0.105, 0.152), (0.58, 0.166), (0.615, 0.180), (0.635, 0.172)],
            "enamel-teal",
            sides=16,
            smooth=True,
        )
        # Raised vertical cast-iron flutes around the front/sides of the barrel (catching toon light!)
        for k in range(10):
            ang = 2 * math.pi * k / 10
            fx = cx + 0.158 * math.cos(ang)
            fz = cz + 0.158 * math.sin(ang)
            add_curved_tube(
                body, [(fx, 0.15, fz), (fx, 0.55, fz)], [0.010, 0.011], "fascia", sides=5, smooth=False, up_hint=(0, 1, 0)
            )
        # Decorative gleaming brass waist & rim collar bands
        for by, br in ((0.145, 0.164), (0.565, 0.176)):
            add_lathe(
                body,
                cx,
                cz,
                [(by - 0.013, br), (by, br + 0.007), (by + 0.013, br)],
                "brass",
                sides=16,
                smooth=True,
            )
        # Clearly recessed dark arched posting mouth flanked by curved side cheeks!
        add_lathe(
            body,
            cx,
            cz,
            [(0.62, 0.132), (0.77, 0.132)],
            "iron-dark",
            sides=12,
            smooth=False,
        )
        # Twin side uprights supporting dome cap (wide enough to frame the dark posting slot!)
        for dx in (-0.145, 0.145):
            add_beveled_box(
                body, (cx + dx - 0.022, 0.60, cz - 0.036), (cx + dx + 0.022, 0.78, cz + 0.036), "enamel-teal", bevel=0.005
            )
        # Sculpted domed rain hood cap + gleaming brass finial orb!
        add_lathe(
            body,
            cx,
            cz,
            [
                (0.76, 0.186),
                (0.795, 0.182),
                (0.845, 0.142),
                (0.885, 0.072),
                (0.905, 0.030),
                (0.918, 0.0),
            ],
            "enamel-teal",
            sides=16,
            smooth=True,
        )
        add_lathe(body, cx, cz, [(0.768, 0.189), (0.784, 0.189)], "brass", sides=16, smooth=True)
        add_ellipsoid(body, (cx, 0.928, cz), (0.026, 0.028, 0.026), "brass", u_segs=10, v_segs=5)

    # --- The sculpted cantilevered Art-Deco canopy, fluted columns, lamps & bay signs. --------

    def canopy(self) -> None:
        """The dark cantilevered Art-Deco canopy over the bays, split into spatially localized
        meshes: deck & fascia, each fluted bay column, each station lantern, and each bay sign."""
        room, lens, wall = self.room, self.lens, self.wall
        body = self._begin()
        low, high = self.y_px(90), self.y_px(40)
        left, right = -6.7, 6.7
        front = wall + CANOPY_REACH

        # Recessed soffit ceiling slab
        add_beveled_box(body, (left, low + 0.04, wall), (right, high - 0.04, front - 0.04), "canopy", bevel=0.015)
        # Gently pitched standing-seam metal roof deck above canopy (great in overview!)
        roof_pts = [
            (low + 0.24, wall),
            (high + 0.14, wall),
            (high + 0.02, front),
            (high - 0.04, front),
        ]
        # Build pitched roof deck via loft along X
        r_left = [(left, y, z) for y, z in roof_pts]
        r_right = [(right, y, z) for y, z in roof_pts]
        add_loft(body, [r_left, r_right], "canopy-roof", cap_start=True, cap_end=True, smooth=False)
        # Standing-seam roof ribs running back-to-front on canopy top
        for ix in range(-12, 13):
            rx = ix * 0.54
            add_curved_tube(
                body,
                [(rx, high + 0.145, wall + 0.04), (rx, high + 0.028, front - 0.04)],
                [(0.016, 0.018), (0.016, 0.018)],
                "pillar-dark",
                sides=6,
                smooth=False,
                up_hint=(0, 1, 0),
            )

        # Exposed steel soffit cross-beams underneath canopy
        for bx in (-5.6, -4.35, -2.90, -1.48, -0.05, 1.38, 2.80, 4.25, 5.6):
            add_beveled_box(
                body,
                (bx - 0.045, low - 0.01, wall + 0.02),
                (bx + 0.045, low + 0.06, front - 0.05),
                "strut",
                bevel=0.008,
            )

        # Sculpted stepped Art-Deco front fascia & drip moulding
        add_beveled_box(
            body,
            (left - 0.04, low - 0.055, front - 0.08),
            (right + 0.04, high + 0.025, front + 0.035),
            "frame",
            bevel=0.018,
            segments=1,
        )
        # Upper cornice lip & lower drip-edge moulding on fascia
        add_beveled_box(
            body,
            (left - 0.06, high + 0.010, front - 0.06),
            (right + 0.06, high + 0.055, front + 0.065),
            "pillar-dark",
            bevel=0.014,
            segments=1,
        )
        add_beveled_box(
            body,
            (left - 0.05, low - 0.080, front - 0.06),
            (right + 0.05, low - 0.042, front + 0.058),
            "pillar-dark",
            bevel=0.012,
            segments=1,
        )
        # Double brushed-gold Art-Deco speedline rails above & below station title
        for sy in (high - 0.025, low - 0.005):
            add_beveled_box(
                body,
                (left + 0.2, sy - 0.011, front + 0.025),
                (right - 0.2, sy + 0.011, front + 0.048),
                "brass",
                bevel=0.004,
            )
        # Sculpted Art-Deco winged chevron medallions & speedlines flanking the station title
        fascia_mid = (low + high) * 0.5
        for side_s in (-1, 1):
            for k, (dy, dx0, dx1) in enumerate(((0.062, 2.74, 4.30), (0.0, 2.58, 4.42), (-0.062, 2.74, 4.30))):
                xa = side_s * dx0
                xb = side_s * dx1
                add_beveled_box(
                    body,
                    (min(xa, xb), fascia_mid + dy - 0.010, front + 0.028),
                    (max(xa, xb), fascia_mid + dy + 0.010, front + 0.048),
                    "sign-gold" if k == 1 else "brass",
                    bevel=0.003,
                )
            # Crisp Art-Deco diamond centerpiece on each speedline wing
            dx_dia = side_s * 3.52
            dia_poly = [
                (dx_dia, fascia_mid + 0.095),
                (dx_dia + 0.125, fascia_mid),
                (dx_dia, fascia_mid - 0.095),
                (dx_dia - 0.125, fascia_mid),
            ]
            add_extrude_xy(body, dia_poly, front + 0.028, front + 0.052, "frame", bevel=0.004)
            dia_in = [
                (dx_dia, fascia_mid + 0.058),
                (dx_dia + 0.078, fascia_mid),
                (dx_dia, fascia_mid - 0.058),
                (dx_dia - 0.078, fascia_mid),
            ]
            add_extrude_xy(body, dia_in, front + 0.036, front + 0.058, "sign-gold", bevel=0.002)

        # Station title lettering centered on the fascia
        room.sign(
            "canopy-name",
            "PUNLAND COACH STATION",
            "sign-gold",
            0.24,
            (lens.at(640, 0, front).x, fascia_mid - 0.004, front + 0.042),
            spacing=1.5,
        )
        # Continuous cast-iron beam tie linking the three bay columns cleanly beneath the soffit!
        cz = wall + 0.14  # -2.636 (radius <= 0.12 -> front at -2.516, 12cm clear of coach!)
        col_xs = [lens.at(column + 8, 0, cz).x for column in PILLARS]
        add_beveled_box(
            body,
            (col_xs[0] - 0.85, low - 0.045, cz - 0.036),
            (col_xs[-1] + 0.26, low + 0.030, cz + 0.036),
            "strut",
            bevel=0.008,
        )
        self._finish("canopy-deck")

        # Three sculpted fluted cast-iron columns under the canopy (one tight mesh per column!)
        for ci, cx in enumerate(col_xs):
            body = self._begin()
            # Octagonal stepped stone/iron plinth base
            add_lathe(
                body,
                cx,
                cz,
                [
                    (0.0, 0.122),
                    (0.06, 0.122),
                    (0.10, 0.104),
                    (0.36, 0.100),
                    (0.41, 0.114),
                    (0.46, 0.088),
                ],
                "pillar-dark",
                sides=8,
                smooth=False,
                twist=math.pi / 8,
            )
            # Smooth rounded cast-iron column shaft with decorative mid-collar & capital
            add_lathe(
                body,
                cx,
                cz,
                [
                    (0.45, 0.072),
                    (0.50, 0.068),
                    (1.50, 0.064),
                    (1.54, 0.080),
                    (1.58, 0.064),
                    (2.86, 0.060),
                    (2.92, 0.085),
                    (2.98, 0.098),
                    (low + 0.05, 0.112),
                ],
                "pillar",
                sides=14,
                smooth=True,
            )
            # Subtle brass collar rings at base collar, waist, and capital tying ironwork to station brass!
            for by_ring, br_in, br_out in ((0.46, 0.076, 0.088), (1.54, 0.072, 0.084), (2.89, 0.066, 0.078)):
                add_lathe(
                    body,
                    cx,
                    cz,
                    [(by_ring - 0.022, br_in), (by_ring, br_out), (by_ring + 0.022, br_in)],
                    "brass",
                    sides=14,
                    smooth=True,
                )
            # Graceful curved Art-Deco cantilevered knee-brace bracket (stays ABOVE y=3.02 past z=-2.38!)
            brace_spine = [
                (cx, low - 0.52, cz + 0.04),
                (cx, low - 0.28, cz + 0.10),
                (cx, low - 0.10, cz + 0.26),
                (cx, low - 0.02, cz + 0.58),
                (cx, low + 0.01, front - 0.14),
            ]
            add_curved_tube(
                body,
                brace_spine,
                [(0.026, 0.032), (0.024, 0.030), (0.022, 0.028), (0.020, 0.026), (0.018, 0.022)],
                "strut",
                sides=8,
                up_hint=(1, 0, 0),
            )
            # Decorative lateral Victorian/Art-Deco arched spandrel brackets (face-on to camera!)
            # Note: on Pillar 3 (ci==2), keep the right bracket compact so it never collides with concourse!
            for side_dir in (-1, 1):
                compact = ci == 2 and side_dir == 1
                span = 0.24 if compact else 0.44
                drop = 0.28 if compact else 0.42
                lat_spine = [
                    (cx + side_dir * 0.05, low - drop, cz),
                    (cx + side_dir * (span * 0.30), low - drop * 0.54, cz),
                    (cx + side_dir * (span * 0.62), low - drop * 0.20, cz),
                    (cx + side_dir * span, low - 0.01, cz),
                ]
                add_curved_tube(
                    body, lat_spine, [0.020, 0.018, 0.017, 0.016], "strut", sides=8, up_hint=(0, 0, 1)
                )
                if not compact:
                    # Filigree circular spandrel ring with brass center boss visible straight-on!
                    rc_x, rc_y = cx + side_dir * 0.155, low - 0.105
                    ring_xy = [
                        (rc_x + 0.054 * math.cos(a), rc_y + 0.054 * math.sin(a), cz)
                        for a in (2 * math.pi * k / 12 for k in range(13))
                    ]
                    add_curved_tube(body, ring_xy, [0.010] * len(ring_xy), "pillar", sides=6, up_hint=(0, 0, 1))
                    add_ellipsoid(body, (rc_x, rc_y, cz + 0.008), (0.018, 0.018, 0.012), "brass", u_segs=8, v_segs=4)
            self._finish(f"bay-pillar-{ci}")

        # Warm glowing Art-Deco under-canopy station lanterns (each its own tiny localized mesh!)
        for li, (lx_px, is_pendant, z_off) in enumerate((
            (160, False, 1.24),
            (350, False, 1.24),
            (480, True, 0.88),
            (821, True, 0.88),
            (1010, True, 0.88),
            (1160, True, 0.90),
        )):
            body = self._begin()
            lx = lens.at(lx_px, 0, wall + z_off).x
            lz = wall + z_off
            if is_pendant:
                add_lathe(body, lx, lz, [(low + 0.04, 0.070), (low - 0.004, 0.054), (low - 0.022, 0.015)], "iron", sides=10)
                add_curved_tube(
                    body, [(lx, low - 0.010, lz), (lx, low - 0.046, lz)], [0.011, 0.011], "brass", sides=6, up_hint=(1, 0, 0)
                )
                add_lathe(
                    body,
                    lx,
                    lz,
                    [
                        (low - 0.040, 0.030),
                        (low - 0.054, 0.068),
                        (low - 0.076, 0.136),
                        (low - 0.090, 0.144),
                        (low - 0.094, 0.122),
                    ],
                    "enamel-teal",
                    sides=12,
                    smooth=True,
                )
                add_lathe(body, lx, lz, [(low - 0.086, 0.146), (low - 0.095, 0.146)], "brass", sides=12, smooth=True)
                add_lathe(
                    body,
                    lx,
                    lz,
                    [
                        (low - 0.090, 0.116),
                        (low - 0.114, 0.110),
                        (low - 0.122, 0.084),
                        (low - 0.144, 0.078),
                        (low - 0.154, 0.042),
                        (low - 0.160, 0.0),
                    ],
                    "bulb",
                    sides=12,
                    smooth=True,
                )
                add_lathe(body, lx, lz, [(low - 0.116, 0.113), (low - 0.124, 0.090)], "brass", sides=12, smooth=True)
            else:
                add_lathe(
                    body,
                    lx,
                    lz,
                    [(low + 0.04, 0.130), (low + 0.008, 0.130), (low - 0.010, 0.106)],
                    "enamel-teal",
                    sides=12,
                    smooth=True,
                )
                add_ellipsoid(body, (lx, low - 0.015, lz), (0.092, 0.042, 0.092), "bulb", u_segs=10, v_segs=4)
            self._finish(f"canopy-lamp-{li}")

        # Sculpted rounded-corner double-sided hanging Bay Signs (`BAY 1`, `BAY 2`)
        hang = wall + 0.90
        for bi, (x, text) in enumerate(BAY_SIGNS):
            body = self._begin()
            x0, y_top = lens.at(x, 110, hang)[:2]
            x1, y_bot = lens.at(x + 60, 140, hang)[:2]
            outer_poly = rounded_rect_m(x0 - 0.018, y_bot - 0.016, x1 + 0.018, y_top + 0.016, 0.028, steps=3)
            add_extrude_xy(body, outer_poly, hang - 0.042, hang + 0.010, "fascia", bevel=0.008, smooth_side=True)
            inner_poly = rounded_rect_m(x0, y_bot, x1, y_top, 0.018, steps=3)
            add_extrude_xy(body, inner_poly, hang - 0.046, hang + 0.016, "sign-gold", bevel=0.003, smooth_side=True)
            ymid_b = (y_bot + y_top) * 0.5
            for bx_end in (x0 - 0.022, x1 + 0.022):
                add_beveled_box(
                    body, (bx_end - 0.008, ymid_b - 0.028, hang - 0.026), (bx_end + 0.008, ymid_b + 0.028, hang - 0.004), "brass", bevel=0.002
                )
            for rx in (x0 + 0.075, x1 - 0.075):
                add_curved_tube(
                    body, [(rx, y_top + 0.012, hang - 0.016), (rx, low + 0.04, hang - 0.016)], [0.008, 0.008], "iron", sides=6, up_hint=(1, 0, 0)
                )
                add_lathe(
                    body, rx, hang - 0.016, [(y_top + 0.012, 0.016), (y_top + 0.030, 0.014)], "brass", sides=8
                )
            self._finish(f"bay-sign-box-{bi}")
            room.sign(
                f"bay-sign-{text[-1]}",
                text,
                "canopy",
                18 * lens.metres(hang),
                tuple(lens.at(x + 30, 125, hang + 0.020)),
                spacing=1.2,
            )

    # --- The glowing exit portal & recessed vestibule. -----------------------------------------

    def exit(self) -> None:
        """The lit exit: sculpted stepped Art-Deco portal architrave, sunburst/chevron glowing
        transom fanlight, illuminated WAY OUT marquee, symmetrical jamb sidelight sconces (both
        cleanly in-frame!), deep warm-tiled vestibule with arched inner booking-hall depth and
        tiered Art-Deco opal chandelier, and multi-pane brass-handled sliding glass door."""
        room, lens, wall = self.room, self.lens, self.wall
        body = self._begin()
        x, y, w, h = EXIT
        x0 = self.x_px(x)
        x1 = self.x_px(x + w)
        y_top = self.y_px(y)
        y_transom = self.y_px(y + 56)  # transom bar separating Art-Deco fanlight from doorway
        back = wall - EXIT_BACK

        # Deep stepped bronze/dark-wood Art-Deco portal pilasters & lintel surround
        jamb_w = 0.095
        for side_s, (jx0, jx1) in ((-1, (x0 - jamb_w, x0 + 0.015)), (1, (x1 - 0.015, x1 + jamb_w))):
            # Outer stepped backing trim
            add_beveled_box(body, (jx0 - 0.025, 0.0, wall - 0.18), (jx1 + 0.025, y_top + 0.095, wall + 0.055), "pillar-dark", bevel=0.010)
            # Main bronze/espresso fluted jamb pier
            add_beveled_box(body, (jx0, 0.0, wall - 0.25), (jx1, y_top + 0.09, wall + 0.100), "frame", bevel=0.014)
            # Crisp vertical brass pinstripe inlaid down jamb front face
            jcx = (jx0 + jx1) * 0.5
            add_beveled_box(body, (jcx - 0.008, 0.28, wall + 0.092), (jcx + 0.008, y_top + 0.04, wall + 0.108), "brass", bevel=0.0)
            # Sturdy stone/iron plinth block at base of door jamb
            add_beveled_box(body, (jx0 - 0.022, 0.0, wall - 0.04), (jx1 + 0.022, 0.26, wall + 0.118), "pillar-dark", bevel=0.010)

        # Stepped Art-Deco portal head lintel & double brass cornice mouldings
        add_beveled_box(
            body, (x0 - jamb_w - 0.04, y_top - 0.01, wall - 0.25), (x1 + jamb_w + 0.04, y_top + 0.110, wall + 0.118), "frame", bevel=0.016
        )
        add_beveled_box(
            body, (x0 - jamb_w - 0.02, y_top + 0.088, wall + 0.08), (x1 + jamb_w + 0.02, y_top + 0.116, wall + 0.128), "brass", bevel=0.004
        )
        add_beveled_box(
            body, (x0 - jamb_w - 0.01, y_top + 0.010, wall + 0.105), (x1 + jamb_w + 0.01, y_top + 0.026, wall + 0.124), "brass", bevel=0.0
        )

        # Beveled stone & brushed-brass threshold sill plate on floor
        add_beveled_box(body, (x0 - 0.04, 0.0, wall - 0.24), (x1 + 0.04, 0.018, wall + 0.072), "stone-trim", bevel=0.005)
        add_beveled_box(body, (x0 + 0.01, 0.012, wall - 0.05), (x1 - 0.01, 0.022, wall + 0.052), "brass", bevel=0.003)

        # Deep warm recessed vestibule floor: warm oak-terracotta borders + chequered golden terrazzo runner!
        body.plate([(x0, 0.003, wall), (x1, 0.003, wall), (x1, 0.003, back), (x0, 0.003, back)], "vestibule-floor", UP)
        margin = 0.18
        body.plate(
            [
                (x0 + margin, 0.006, wall - 0.04),
                (x1 - margin, 0.006, wall - 0.04),
                (x1 - margin, 0.006, back + 0.04),
                (x0 + margin, 0.006, back + 0.04),
            ],
            "vestibule-wall",
            UP,
        )
        # Alternating warm terrazzo tile squares receding cleanly into the glowing hall
        for ti, tz in enumerate((wall - 0.56, wall - 0.94, wall - 1.32, wall - 1.70)):
            if tz > back + 0.08:
                for tx_i in range(3):
                    tx0 = x0 + margin + (x1 - x0 - 2 * margin) * tx_i / 3
                    tx1 = x0 + margin + (x1 - x0 - 2 * margin) * (tx_i + 1) / 3
                    tile_mat = "glass-warm" if (ti + tx_i) % 2 == 0 else "door-glass"
                    body.plate(
                        [(tx0 + 0.015, 0.008, tz - 0.17), (tx1 - 0.015, 0.008, tz - 0.17), (tx1 - 0.015, 0.008, tz + 0.17), (tx0 + 0.015, 0.008, tz + 0.17)],
                        tile_mat,
                        UP,
                    )
        # Recessed dark ribbed coir entrance mat inside the threshold
        body.plate(
            [
                (x0 + 0.08, 0.010, wall - 0.08),
                (x1 - 0.54, 0.010, wall - 0.08),
                (x1 - 0.54, 0.010, wall - 0.42),
                (x0 + 0.08, 0.010, wall - 0.42),
            ],
            "bench",
            UP,
        )

        # Warm glowing recessed vestibule walls, moulded wainscot panelling & coffered ceiling
        add_beveled_box(body, (x0 - 0.15, 0.0, back - 0.14), (x1 + 0.15, y_top + 0.15, back), "door-glass", bevel=0.008)
        # Side vestibule walls: upper warm amber + panelled oak wainscot dado + brass rail
        for sx0, sx1, s_in in ((x0 - 0.12, x0 + 0.02, x0 + 0.02), (x1 - 0.02, x1 + 0.12, x1 - 0.02)):
            add_beveled_box(body, (sx0, 0.58, back), (sx1, y_top + 0.1, wall - 0.18), "vestibule-wall", bevel=0.006)
            add_beveled_box(body, (sx0, 0.0, back), (sx1, 0.60, wall - 0.18), "bench-hi", bevel=0.006)
            # Horizontal wainscot cap rail receding into vestibule
            ra, rb = (s_in - 0.01, s_in + 0.028) if s_in < (x0 + x1) * 0.5 else (s_in - 0.028, s_in + 0.01)
            add_beveled_box(body, (ra, 0.58, back + 0.02), (rb, 0.635, wall - 0.22), "bench", bevel=0.005)
        # Coffered warm vestibule ceiling with cross-beam ribs
        add_beveled_box(body, (x0 - 0.1, y_top - 0.02, back), (x1 + 0.1, y_top + 0.16, wall - 0.18), "door-glass", bevel=0.008)
        for cz_beam in (wall - 0.68, wall - 1.30):
            add_beveled_box(body, (x0, y_top - 0.075, cz_beam - 0.035), (x1, y_top, cz_beam + 0.035), "bench", bevel=0.006)

        # Rear vestibule wall: wainscot dado + grand arched glowing inner concourse passage!
        add_beveled_box(body, (x0 - 0.10, 0.0, back - 0.02), (x1 + 0.10, 0.60, back + 0.028), "bench-hi", bevel=0.005)
        add_beveled_box(body, (x0 - 0.08, 0.58, back), (x1 + 0.08, 0.635, back + 0.044), "bench", bevel=0.004)
        # Arched inner passage glowing bright warm amber -> creamy booking-hall core (`exit-glow` + `glass-warm`)
        ix0, ix1, iy_top = x0 + 0.18, x1 - 0.44, y_transom - 0.14
        inner_arch = arched_rect_m(ix0, 0.0, ix1, iy_top, 0.24, steps=10)
        add_extrude_xy(body, inner_arch, back - 0.01, back + 0.036, "exit-glow", smooth_side=False)
        # Brighter sunlit/lamp-lit upper booking-hall glow + distant warm station arch silhouette inside!
        core_arch = arched_rect_m(ix0 + 0.08, 0.10, ix1 - 0.08, iy_top - 0.08, 0.20, steps=8)
        add_extrude_xy(body, core_arch, back + 0.032, back + 0.044, "glass-warm", smooth_side=False)
        # Subtle warm distant station booking-desk & silhouetted traveller inside the warm exit hall!
        add_beveled_box(
            body, (ix0 + 0.06, 0.0, back + 0.040), (ix0 + 0.34, 0.64, back + 0.052), "vestibule-wall", bevel=0.0
        )
        # Warm framed travel poster tucked inside left vestibule interior wall
        add_beveled_box(
            body, (x0 + 0.015, 0.92, wall - 1.25), (x0 + 0.042, 1.52, wall - 0.72), "bench", bevel=0.004
        )
        add_beveled_box(
            body, (x0 + 0.038, 0.97, wall - 1.20), (x0 + 0.050, 1.47, wall - 0.77), "paper", bevel=0.0
        )
        # Real hollow arched timber architrave framing the inner glowing station-hall portal!
        add_arched_frame(body, ix0, 0.0, ix1, iy_top, 0.24, back, back + 0.062, 0.048, "bench", steps=10)

        # Graceful high-hung tiered Art-Deco opal-glass chandelier deep inside the vestibule
        # (Centered cleanly inside the warm inner arch at z = wall - 1.02 so its rod clears mullions!)
        gx, gz = (ix0 + ix1) * 0.5 + 0.04, wall - 1.02
        add_curved_tube(body, [(gx, y_top, gz), (gx, y_transom - 0.17, gz)], [0.011, 0.011], "brass", sides=8, up_hint=(1, 0, 0))
        add_lathe(
            body,
            gx,
            gz,
            [
                (y_transom - 0.14, 0.034),
                (y_transom - 0.175, 0.095),
                (y_transom - 0.195, 0.125),
            ],
            "brass",
            sides=14,
            smooth=True,
        )
        add_lathe(
            body,
            gx,
            gz,
            [
                (y_transom - 0.192, 0.118),
                (y_transom - 0.235, 0.114),
                (y_transom - 0.250, 0.088),
                (y_transom - 0.288, 0.082),
                (y_transom - 0.306, 0.046),
                (y_transom - 0.325, 0.0),
            ],
            "bulb",
            sides=14,
            smooth=True,
        )
        # Sleek brass step rings accenting the glowing tiered opal chandelier
        for ry_ring, rr in ((y_transom - 0.195, 0.127), (y_transom - 0.248, 0.098)):
            add_lathe(body, gx, gz, [(ry_ring - 0.008, rr), (ry_ring + 0.008, rr)], "brass", sides=14)

        # Art-Deco Sunburst & Chevron Glowing Transom Fanlight across the upper exit opening!
        add_beveled_box(body, (x0, y_transom - 0.028, wall - 0.14), (x1, y_transom + 0.028, wall + 0.055), "frame", bevel=0.008)
        add_beveled_box(body, (x0 + 0.02, y_transom + 0.018, wall + 0.030), (x1 - 0.02, y_transom + 0.034, wall + 0.062), "brass", bevel=0.0)
        # Glowing milk-amber transom glass backing
        add_beveled_box(body, (x0 + 0.02, y_transom + 0.02, wall - 0.11), (x1 - 0.02, y_top - 0.01, wall - 0.072), "bulb", bevel=0.0)
        # Stepped Art-Deco horizontal speedbars + radiating sunburst rays from bottom center!
        mid_x = (x0 + x1) * 0.5
        mid_y = (y_transom + y_top) * 0.5
        transom_h = y_top - y_transom
        transom_w = x1 - x0
        # Two vertical flanking bay mullions dividing the transom into 3 Art-Deco zones
        for mx in (x0 + transom_w * 0.27, x1 - transom_w * 0.27):
            add_beveled_box(body, (mx - 0.014, y_transom, wall - 0.11), (mx + 0.014, y_top, wall - 0.044), "frame", bevel=0.003)
        # Flanking double horizontal Art-Deco speedbars in left & right side bays
        for side_x0, side_x1 in ((x0 + 0.01, x0 + transom_w * 0.27), (x1 - transom_w * 0.27, x1 - 0.01)):
            for frac in (0.38, 0.68):
                sy = y_transom + transom_h * frac
                add_beveled_box(body, (side_x0, sy - 0.009, wall - 0.10), (side_x1, sy + 0.009, wall - 0.048), "frame", bevel=0.0)
        # Central Art-Deco sunburst rays radiating cleanly from a brass half-sun medallion at (mid_x, y_transom + 0.03)!
        sun_y = y_transom + 0.030
        sun_poly = [(mid_x + 0.135 * math.cos(math.pi * i / 10), sun_y + 0.125 * math.sin(math.pi * i / 10)) for i in range(11)]
        add_extrude_xy(body, sun_poly, wall - 0.075, wall - 0.040, "frame", bevel=0.003)
        sun_in = [(mid_x + 0.092 * math.cos(math.pi * i / 10), sun_y + 0.084 * math.sin(math.pi * i / 10)) for i in range(11)]
        add_extrude_xy(body, sun_in, wall - 0.058, wall - 0.032, "brass", bevel=0.002)
        for ang_deg in (28, 56, 90, 124, 152):
            ang = math.radians(ang_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            ray_len = min(
                (y_top - sun_y - 0.01) / max(sa, 0.15),
                (transom_w * 0.22) / max(abs(ca), 0.15),
            )
            r0 = 0.11
            px_v, py_v = -sa * 0.009, ca * 0.009
            ray_poly = [
                (mid_x + r0 * ca - px_v, sun_y + r0 * sa - py_v),
                (mid_x + ray_len * ca - px_v, sun_y + ray_len * sa - py_v),
                (mid_x + ray_len * ca + px_v, sun_y + ray_len * sa + py_v),
                (mid_x + r0 * ca + px_v, sun_y + r0 * sa + py_v),
            ]
            add_extrude_xy(body, ray_poly, wall - 0.085, wall - 0.048, "frame")

        # Exposed overhead sliding-door steel track rail & brass roller hangers beneath transom!
        add_beveled_box(body, (x0 + 0.02, y_transom - 0.052, wall - 0.145), (x1 - 0.02, y_transom - 0.024, wall - 0.095), "iron-dark", bevel=0.004)
        door_x0 = self.x_px(x + w - 64)
        door_x1 = x1 - 0.01
        dz = wall - 0.12
        for hx in (door_x0 + 0.09, door_x1 - 0.09):
            add_beveled_box(body, (hx - 0.020, y_transom - 0.068, dz - 0.025), (hx + 0.020, y_transom - 0.022, dz + 0.032), "brass", bevel=0.003)

        # Multi-pane framed Art-Deco sliding glass door slid aside on the right, with brass kickplate & handle
        add_beveled_box(body, (door_x0 + 0.035, 0.25, dz - 0.014), (door_x1 - 0.02, y_transom - 0.06, dz + 0.014), "door-glass", bevel=0.0)
        # Brighter upper glazed pane shimmer
        add_beveled_box(body, (door_x0 + 0.045, 1.05, dz + 0.010), (door_x1 - 0.03, y_transom - 0.08, dz + 0.018), "exit-glow", bevel=0.0)
        # Door perimeter stiles & rails
        add_beveled_box(body, (door_x0, 0.02, dz - 0.028), (door_x0 + 0.048, y_transom - 0.05, dz + 0.028), "frame", bevel=0.007)
        add_beveled_box(body, (door_x1 - 0.04, 0.02, dz - 0.028), (door_x1, y_transom - 0.05, dz + 0.028), "frame", bevel=0.007)
        add_beveled_box(body, (door_x0, 0.02, dz - 0.028), (door_x1, 0.26, dz + 0.028), "frame", bevel=0.007)
        add_beveled_box(body, (door_x0, y_transom - 0.095, dz - 0.028), (door_x1, y_transom - 0.05, dz + 0.028), "frame", bevel=0.007)
        # Mid lock-rail & sleek brass push-bar + kickplate
        add_beveled_box(body, (door_x0 + 0.03, 0.96, dz - 0.026), (door_x1 - 0.02, 1.02, dz + 0.032), "frame", bevel=0.005)
        add_beveled_box(body, (door_x0 + 0.04, 0.978, dz + 0.026), (door_x1 - 0.03, 1.002, dz + 0.042), "brass", bevel=0.002)
        add_beveled_box(body, (door_x0 + 0.04, 0.04, dz + 0.022), (door_x1 - 0.03, 0.22, dz + 0.034), "brass", bevel=0.004)
        # Sculpted curved brass vertical D-pull door handle
        add_curved_tube(
            body,
            [
                (door_x0 + 0.068, 0.88, dz + 0.025),
                (door_x0 + 0.068, 0.88, dz + 0.068),
                (door_x0 + 0.068, 1.20, dz + 0.068),
                (door_x0 + 0.068, 1.20, dz + 0.025),
            ],
            [0.011, 0.011, 0.011, 0.011],
            "brass",
            sides=8,
            up_hint=(1, 0, 0),
        )

        # Symmetrical Art-Deco opal-and-brass jamb sconces mounted cleanly ON both portal pilasters
        # (Aligned on the inner jamb edge so BOTH glowing sconces sit 100% inside the 1280px frame!)
        for sx in (x0 - 0.014, x1 + 0.014):
            sy = y_transom - 0.08
            sz_base = wall + 0.096
            add_beveled_box(body, (sx - 0.034, sy - 0.140, sz_base - 0.01), (sx + 0.034, sy + 0.140, sz_base + 0.024), "iron", bevel=0.006)
            add_lathe(
                body,
                sx,
                sz_base + 0.036,
                [(sy - 0.126, 0.012), (sy - 0.098, 0.032), (sy - 0.080, 0.034)],
                "brass",
                sides=10,
            )
            add_lathe(
                body,
                sx,
                sz_base + 0.036,
                [(sy - 0.080, 0.030), (sy + 0.080, 0.030)],
                "bulb",
                sides=12,
            )
            add_lathe(
                body,
                sx,
                sz_base + 0.036,
                [(sy + 0.080, 0.034), (sy + 0.098, 0.032), (sy + 0.126, 0.012)],
                "brass",
                sides=10,
            )

        # Sculpted illuminated `WAY OUT` Art-Deco marquee lightbox above exit portal
        wx0 = self.x_px(x + 24)
        wx1 = self.x_px(x + w - 24)
        wy0 = self.y_px(y - 12)
        wy1 = self.y_px(y - 44)
        # Stepped outer dark-bronze housing & subtle Art-Deco brass top crest
        add_beveled_box(body, (wx0 - 0.032, wy0 - 0.022, wall), (wx1 + 0.032, wy1 + 0.022, wall + 0.098), "frame", bevel=0.014)
        add_beveled_box(body, ((wx0 + wx1) * 0.5 - 0.24, wy1 + 0.015, wall + 0.02), ((wx0 + wx1) * 0.5 + 0.24, wy1 + 0.048, wall + 0.090), "brass", bevel=0.008)
        # Deep racing-green enamel inner sign face with gleaming brass horizontal pinstripes
        add_beveled_box(body, (wx0, wy0, wall + 0.078), (wx1, wy1, wall + 0.108), "fascia", bevel=0.008)
        for by_bar in (wy0 + 0.014, wy1 - 0.014):
            add_beveled_box(body, (wx0 + 0.02, by_bar - 0.006, wall + 0.100), (wx1 - 0.02, by_bar + 0.006, wall + 0.114), "brass", bevel=0.0)
        room.sign(
            "way-out",
            "WAY OUT",
            "sign-gold",
            16 * lens.metres(wall),
            tuple(lens.at(x + w / 2, y - 28, wall + 0.116)),
            spacing=1.4,
        )
        self._finish("exit-portal")

    # --- Hero Hotspots: `hit_board`, `hit_map-stand`, `hit_road`. ------------------------------

    def board(self) -> None:
        """`hit_board`: sculpted Art-Deco split-flap departures cabinet, stepped racing-green
        DEPARTURES header marquee, recessed warm hooded light bar, three mechanical split-flap
        rows with brass-bezeled colour-coded status jewels, and stepped brass side fins.
        Preserves exact baseline screen bounds."""
        room, lens, wall = self.room, self.lens, self.wall
        board = room.body()
        x, y, w, h = 540, 190, 220, 120
        x0, y_top = lens.at(x, y, wall)[:2]
        x1, y_bot = lens.at(x + w, y + h, wall)[:2]
        hx0, hy_top = lens.at(x, y - 26, wall)[:2]
        hx1, hy_bot = lens.at(x + w, y - 6, wall)[:2]

        # Recessed dark display backing + real hollow 4-sided beveled outer cabinet frame!
        add_beveled_box(
            board,
            (x0 - 0.005, y_bot - 0.005, wall),
            (x1 + 0.005, y_top + 0.005, wall + 0.072),
            "board",
            bevel=0.0,
        )
        add_frame_border(
            board, x0, y_bot, x1, y_top, wall, wall + 0.106, 0.036, "frame", bevel=0.012, segments=1
        )
        # Stepped Art-Deco brass side-trim fins hugging left & right cabinet edges (clean silhouette!)
        mid_by = (y_bot + y_top) * 0.5
        for side_s, ex_edge in ((-1, x0 - 0.036), (1, x1 + 0.036)):
            xa = ex_edge + (side_s * 0.002 if side_s < 0 else -0.008)
            xb = ex_edge + (side_s * 0.022 if side_s > 0 else -0.022)
            add_beveled_box(
                board,
                (min(xa, xb), y_bot + 0.08, wall + 0.030),
                (max(xa, xb), y_top - 0.08, wall + 0.086),
                "brass",
                bevel=0.005,
            )
            add_beveled_box(
                board,
                (min(xa, xb) - (0.008 if side_s < 0 else 0.0), mid_by - 0.16, wall + 0.042),
                (max(xa, xb) + (0.008 if side_s > 0 else 0.0), mid_by + 0.16, wall + 0.096),
                "sign-gold",
                bevel=0.004,
            )

        # Bottom stepped brass sill ledge & neat corner brass bosses
        add_beveled_box(
            board,
            (x0 - 0.048, y_bot - 0.044, wall + 0.046),
            (x1 + 0.048, y_bot - 0.016, wall + 0.118),
            "brass",
            bevel=0.006,
        )
        for bx in (x0 - 0.018, x1 + 0.018):
            for by in (y_bot - 0.018, y_top + 0.018):
                add_ellipsoid(board, (bx, by, wall + 0.107), (0.012, 0.012, 0.006), "brass", u_segs=8, v_segs=3)

        # Sculpted stepped header marquee (`DEPARTURES`) with clean hooded cornice & warm glow tube!
        add_beveled_box(
            board,
            (hx0 - 0.022, hy_bot - 0.010, wall),
            (hx1 + 0.022, hy_top + 0.012, wall + 0.096),
            "fascia",
            bevel=0.012,
            segments=1,
        )
        # Sleek continuous Art-Deco brass top hood & bottom divider strip framing DEPARTURES cleanly
        add_beveled_box(
            board,
            (hx0 - 0.030, hy_top + 0.002, wall + 0.024),
            (hx1 + 0.030, hy_top + 0.022, wall + 0.114),
            "brass",
            bevel=0.005,
        )
        add_beveled_box(
            board,
            (hx0 - 0.010, hy_bot - 0.012, wall + 0.072),
            (hx1 + 0.010, hy_bot + 0.004, wall + 0.122),
            "brass",
            bevel=0.004,
        )
        # Subtle warm recessed backlit light strip tucked right beneath the header cornice (lights the board!)
        add_beveled_box(
            board,
            (x0 + 0.04, y_top - 0.014, wall + 0.074),
            (x1 - 0.04, y_top + 0.004, wall + 0.096),
            "bulb",
            bevel=0.0,
        )

        heading = room.sign(
            "departures",
            "DEPARTURES",
            "sign-gold",
            13 * lens.metres(wall),
            tuple(lens.at(x + w / 2, y - 16, wall + 0.102)),
            spacing=1.6,
        )
        rows = [heading]
        # Colour-coded traffic-light status jewels: Scheduled (teal), Delayed (amber), Cancelled (red)!
        jewels = ("map-road", "exit-glow", "poster-red")
        for i, text in enumerate(DEPARTURES):
            top = 210 + 32 * i
            sx0, sy_top = lens.at(550, top - 4, wall)[:2]
            sx1, sy_bot = lens.at(750, top + 16, wall)[:2]
            # Recessed dark split-flap slot channel behind the bright flap strip
            add_beveled_box(
                board, (sx0, sy_bot, wall + 0.070), (sx1, sy_top, wall + 0.082), "board-slot", bevel=0.002
            )
            # Beveled sign-gold split-flap placard standing proud inside its channel!
            fx0, fy_top = lens.at(563, top, wall)[:2]
            fx1, fy_bot = lens.at(745, top + 12, wall)[:2]
            fmid_y = (fy_top + fy_bot) * 0.5
            # Split into subtle upper & lower mechanical flip-flap halves (real split-flap crease!)
            add_beveled_box(
                board, (fx0, fmid_y + 0.0015, wall + 0.080), (fx1, fy_top, wall + 0.092), "sign-gold", bevel=0.002
            )
            add_beveled_box(
                board, (fx0, fy_bot, wall + 0.080), (fx1, fmid_y - 0.0015, wall + 0.091), "sign-gold", bevel=0.002
            )
            # Subtle left/right mechanical split-flap hinge pins
            for px_pin in (fx0 + 0.012, fx1 - 0.012):
                add_beveled_box(
                    board,
                    (px_pin - 0.005, fmid_y - 0.004, wall + 0.088),
                    (px_pin + 0.005, fmid_y + 0.004, wall + 0.095),
                    "board-slot",
                    bevel=0.0,
                )
            # Recessed circular brass-bezeled status indicator lamp on left of each departure row
            jx = (sx0 + fx0) * 0.5 + 0.002
            add_ellipsoid(board, (jx, fmid_y, wall + 0.082), (0.027, 0.027, 0.008), "brass", u_segs=10, v_segs=4)
            add_ellipsoid(board, (jx, fmid_y, wall + 0.089), (0.019, 0.019, 0.009), jewels[i], u_segs=10, v_segs=4)

            rows.append(
                room.sign(
                    f"departure-{i}",
                    text,
                    "board",
                    8 * lens.metres(wall),
                    tuple(lens.at(654, top + 6, wall + 0.096)),
                    spacing=1.15,
                )
            )
        room.hotspot("board", board.finish("board"), *rows)

    def map_stand(self) -> None:
        """`hit_map-stand`: iconic sculpted 1930s Art-Deco tourist brochure kiosk by the exit —
        stepped weighted iron plinth with brass toe-caps, curved-shoulder slate-teal enamel body
        with brushed-brass side trim ribs, crested arched FREE MAPS marquee, two open angled brass
        wire racks holding fanned accordion Z-fold Punland maps, and lower brass compass emblem.
        Preserves exact baseline screen bounds."""
        room, lens = self.room, self.lens
        stand = room.body()
        foot = lens.depth_at(550)  # -1.336
        cx = lens.at(912, 550, foot).x
        x0 = lens.at(880, 550, foot).x
        x1 = lens.at(944, 550, foot).x
        w = x1 - x0
        top_body_y = lens.at(912, 430, foot).y
        top_head_y = lens.at(912, 408, foot).y

        # Weighted stepped & chamfered cast-iron pedestal plinth resting cleanly on y = 0
        plinth_b = rounded_rect_m(x0 - 0.036, foot - 0.28, x1 + 0.036, foot + 0.022, 0.028, steps=3)
        plinth_t = rounded_rect_m(x0 - 0.026, foot - 0.26, x1 + 0.026, foot + 0.012, 0.024, steps=3)
        add_loft(
            stand,
            [[(px, 0.0, pz) for px, pz in plinth_b], [(px, 0.042, pz) for px, pz in plinth_t]],
            "iron-dark",
            cap_start=True,
            cap_end=True,
            smooth=False,
        )
        # Brushed-brass stepped base collar framing the kiosk body
        collar_poly = rounded_rect_m(x0 - 0.016, foot - 0.235, x1 + 0.016, foot - 0.002, 0.024, steps=3)
        add_loft(
            stand,
            [[(px, 0.040, pz) for px, pz in collar_poly], [(px, 0.068, pz) for px, pz in collar_poly]],
            "brass",
            cap_start=True,
            cap_end=True,
            smooth=False,
        )

        # Gracefully sculpted tapered curved-shoulder slate-teal enamel kiosk body (`enamel-teal`)
        body_rings = []
        for y_v, half_w, z_front, z_back in (
            (0.064, w * 0.50, foot - 0.012, foot - 0.210),
            (0.280, w * 0.49, foot - 0.018, foot - 0.198),
            (top_body_y - 0.08, w * 0.47, foot - 0.034, foot - 0.178),
            (top_body_y - 0.02, w * 0.43, foot - 0.042, foot - 0.165),
            (top_body_y + 0.005, w * 0.38, foot - 0.048, foot - 0.155),
        ):
            r_poly = rounded_rect_m(cx - half_w, z_back, cx + half_w, z_front, 0.030, steps=4)
            body_rings.append([(px, y_v, pz) for px, pz in r_poly])
        add_loft(stand, body_rings, "enamel-teal", cap_start=True, cap_end=True, smooth=True)

        # Gleaming curved brushed-brass side bumper/trim rails sweeping cleanly up the tapered flanks!
        for side_s in (-1, 1):
            rail_spine = [
                (cx + side_s * (w * 0.505), 0.068, foot - 0.055),
                (cx + side_s * (w * 0.495), 0.290, foot - 0.058),
                (cx + side_s * (w * 0.475), top_body_y - 0.085, foot - 0.068),
                (cx + side_s * (w * 0.435), top_body_y - 0.015, foot - 0.072),
            ]
            add_curved_tube(stand, rail_spine, [0.013, 0.013, 0.012, 0.011], "brass", sides=8, up_hint=(0, 0, 1))

        # Sculpted Art-Deco arched/crested `FREE MAPS` header marquee (pops unmistakably as a hotspot!)
        hw = w * 0.56
        head_outer = arched_rect_m(cx - hw, top_body_y - 0.004, cx + hw, top_head_y + 0.012, 0.028, steps=8)
        add_extrude_xy(stand, head_outer, foot - 0.098, foot - 0.026, "fascia", bevel=0.008, smooth_side=True)
        # Stepped brass crown finial & rim accent over the marquee arch
        crown_outer = arched_rect_m(cx - hw * 0.68, top_head_y - 0.008, cx + hw * 0.68, top_head_y + 0.024, 0.018, steps=6)
        add_extrude_xy(stand, crown_outer, foot - 0.082, foot - 0.036, "brass", bevel=0.004, smooth_side=True)
        head_inner = rounded_rect_m(cx - hw + 0.018, top_body_y + 0.012, cx + hw - 0.018, top_head_y - 0.016, 0.014, steps=3)
        add_extrude_xy(stand, head_inner, foot - 0.034, foot - 0.016, "sign-gold", bevel=0.003, smooth_side=True)
        heading = room.sign(
            "free-maps",
            "FREE MAPS",
            "fascia",
            10 * lens.metres(foot),
            (cx, (top_body_y + top_head_y) * 0.5 - 0.002, foot - 0.012),
            spacing=1.2,
        )

        # Two open angled brass-rail leaflet trays holding chunky fanned Z-fold Punland tourist maps!
        for top_px in (442, 484):
            py_top = lens.at(912, top_px, foot).y
            py_bot = lens.at(912, top_px + 30, foot).y
            pw_half = w * 0.365
            pz = foot - 0.020
            # Dark recessed pocket floor tray
            add_beveled_box(
                stand, (cx - pw_half - 0.015, py_bot - 0.012, pz - 0.022), (cx + pw_half + 0.015, py_bot + 0.022, pz + 0.036), "iron", bevel=0.005
            )
            # Stack of 3 subtly fanned folded brochures (rear two + crisp accordion-creased front Punland map)
            for z_off, y_off, x_tilt, mat in (
                (-0.006, 0.018, -0.008, "map-back"),
                (0.005, 0.010, 0.006, "paper"),
                (0.016, 0.0, 0.0, "map"),
            ):
                add_beveled_box(
                    stand,
                    (cx - pw_half + x_tilt, py_bot + 0.010 + y_off, pz + z_off - 0.004),
                    (cx + pw_half + x_tilt, py_top + y_off, pz + z_off + 0.005),
                    mat,
                    bevel=0.0015,
                )
            # Crisp tri-fold vertical crease grooves + bold stylized Punland map art on front leaflet!
            mz = pz + 0.021
            for fx in (cx - pw_half * 0.33, cx + pw_half * 0.33):
                add_beveled_box(
                    stand, (fx - 0.0025, py_bot + 0.048, mz - 0.002), (fx + 0.0025, py_top - 0.003, mz + 0.0025), "map-back", bevel=0.0
                )
            map_mid_y = py_bot + (py_top - py_bot) * 0.62
            # Stylized winding teal High-Street / river road + green park + golden town square + red pin!
            add_beveled_box(
                stand, (cx - pw_half + 0.016, map_mid_y - 0.008, mz), (cx + pw_half - 0.016, map_mid_y + 0.008, mz + 0.004), "map-road", bevel=0.0
            )
            add_beveled_box(
                stand, (cx - pw_half * 0.05, map_mid_y - 0.032, mz), (cx + pw_half * 0.09, map_mid_y + 0.038, mz + 0.004), "map-road", bevel=0.0
            )
            add_beveled_box(
                stand, (cx - pw_half + 0.020, map_mid_y + 0.014, mz), (cx - pw_half * 0.14, map_mid_y + 0.042, mz + 0.0035), "map-park", bevel=0.0
            )
            # Raised red Punland map-pin dot!
            add_ellipsoid(
                stand, (cx + pw_half * 0.56, map_mid_y - 0.010, mz + 0.004), (0.016, 0.016, 0.006), "map-pin", u_segs=10, v_segs=4
            )
            # Sleek low dark front retaining lip + curved open brass wire retainer rail (shows off the maps!)
            add_beveled_box(
                stand,
                (cx - pw_half - 0.012, py_bot - 0.008, pz + 0.022),
                (cx + pw_half + 0.012, py_bot + 0.042, pz + 0.038),
                "fascia",
                bevel=0.005,
            )
            add_curved_tube(
                stand,
                [
                    (cx - pw_half - 0.015, py_bot + 0.072, pz - 0.004),
                    (cx - pw_half - 0.010, py_bot + 0.072, pz + 0.034),
                    (cx + pw_half + 0.010, py_bot + 0.072, pz + 0.034),
                    (cx + pw_half + 0.015, py_bot + 0.072, pz - 0.004),
                ],
                [0.0065, 0.0065, 0.0065, 0.0065],
                "brass",
                sides=8,
                up_hint=(0, 1, 0),
            )

        # Lower Art-Deco recessed dark kick-panel with gleaming brass diamond compass emblem!
        add_beveled_box(
            stand, (cx - w * 0.34, 0.098, foot - 0.022), (cx + w * 0.34, 0.240, foot - 0.006), "fascia", bevel=0.005
        )
        add_beveled_box(
            stand, (cx - w * 0.28, 0.163, foot - 0.010), (cx + w * 0.28, 0.175, foot), "brass", bevel=0.0
        )
        comp_dia = [
            (cx, 0.205),
            (cx + 0.032, 0.169),
            (cx, 0.133),
            (cx - 0.032, 0.169),
        ]
        add_extrude_xy(stand, comp_dia, foot - 0.010, foot + 0.003, "sign-gold", bevel=0.001)

        room.hotspot("map-stand", stand.finish("map-stand"), heading)

    def road_signpost(self) -> None:
        """`hit_road`: bespoke sculpted Victorian/Art-Deco cast-iron wayfinding bollard totem
        pointing up the road to The Three Crows (`PUB ->`) — chamfered stepped pedestal base,
        fluted racing-green column with brass Art-Deco inlay, sculpted hooded sign crown with
        peaked cap & brass-ringed acorn spire. Preserves exact `hit_road` baseline bounds."""
        room, lens = self.room, self.lens
        post = room.body()
        front = lens.depth_at(544)
        x0 = lens.at(1150, 544, front).x
        x1 = lens.at(1206, 544, front).x
        cx = (x0 + x1) * 0.5
        hw = (x1 - x0) * 0.5
        cz = front - 0.072
        top_y = lens.at(1178, 391, front).y  # finial crown lands cleanly right at baseline y=381!

        # Stepped chamfered cast-iron plinth base resting cleanly on y = 0
        base_b = rounded_rect_m(cx - hw - 0.016, cz - 0.092, cx + hw + 0.016, cz + 0.092, 0.026, steps=3)
        base_t = rounded_rect_m(cx - hw - 0.006, cz - 0.082, cx + hw + 0.006, cz + 0.082, 0.024, steps=3)
        add_loft(
            post,
            [[(px, 0.0, pz) for px, pz in base_b], [(px, 0.064, pz) for px, pz in base_t]],
            "iron-dark",
            cap_start=True,
            cap_end=True,
            smooth=False,
        )
        # Stepped brass base ring + lower racing-green pedestal collar
        col_plinth = rounded_rect_m(cx - hw, cz - 0.078, cx + hw, cz + 0.078, 0.024, steps=3)
        add_loft(
            post,
            [[(px, 0.060, pz) for px, pz in col_plinth], [(px, 0.112, pz) for px, pz in col_plinth]],
            "fascia",
            cap_start=True,
            cap_end=True,
            smooth=False,
        )
        add_beveled_box(
            post, (cx - hw - 0.004, 0.106, cz - 0.078), (cx + hw + 0.004, 0.124, cz + 0.078), "brass", bevel=0.004
        )

        # Gracefully tapered fluted racing-green wayfinding totem column
        col_rings = []
        for y_v, rx, rz in (
            (0.118, hw * 0.96, 0.074),
            (0.680, hw * 0.90, 0.068),
            (0.720, hw * 0.98, 0.076),
            (top_y - 0.055, hw * 0.98, 0.076),
        ):
            r_poly = rounded_rect_m(cx - rx, cz - rz, cx + rx, cz + rz, 0.026, steps=3)
            col_rings.append([(px, y_v, pz) for px, pz in r_poly])
        add_loft(post, col_rings, "fascia", cap_start=True, cap_end=True, smooth=True)

        # Recessed decorative vertical panel + Art-Deco fluted brass spear & chevron on lower shaft
        add_beveled_box(
            post, (cx - hw * 0.62, 0.16, cz + 0.062), (cx + hw * 0.62, 0.66, cz + 0.076), "fascia-panel", bevel=0.006
        )
        add_beveled_box(
            post, (cx - 0.009, 0.21, cz + 0.072), (cx + 0.009, 0.61, cz + 0.081), "brass", bevel=0.0
        )
        for dx_flute in (-hw * 0.34, hw * 0.34):
            add_beveled_box(
                post, (cx + dx_flute - 0.005, 0.25, cz + 0.072), (cx + dx_flute + 0.005, 0.57, cz + 0.079), "enamel-teal", bevel=0.0
            )
        # Gleaming stepped brass waist collar directly beneath the directional sign housing
        add_beveled_box(
            post,
            (cx - hw - 0.008, 0.682, cz - 0.082),
            (cx + hw + 0.008, 0.712, cz + 0.082),
            "brass",
            bevel=0.006,
        )

        # Sculpted overhanging chamfered pyramid cap hood + proud brass-ringed acorn spire!
        hood_b = rounded_rect_m(cx - hw - 0.012, cz - 0.088, cx + hw + 0.012, cz + 0.088, 0.024, steps=3)
        hood_m = rounded_rect_m(cx - hw - 0.002, cz - 0.078, cx + hw + 0.002, cz + 0.078, 0.022, steps=3)
        hood_t = rounded_rect_m(cx - hw * 0.56, cz - 0.048, cx + hw * 0.56, cz + 0.048, 0.018, steps=3)
        add_loft(
            post,
            [
                [(px, top_y - 0.056, pz) for px, pz in hood_b],
                [(px, top_y - 0.022, pz) for px, pz in hood_m],
                [(px, top_y + 0.022, pz) for px, pz in hood_t],
            ],
            "iron-dark",
            cap_start=True,
            cap_end=True,
            smooth=False,
        )
        # Thin brass drip-edge rim around sign hood
        add_beveled_box(
            post, (cx - hw - 0.010, top_y - 0.062, cz - 0.084), (cx + hw + 0.010, top_y - 0.048, cz + 0.084), "brass", bevel=0.003
        )
        add_lathe(
            post,
            cx,
            cz,
            [
                (top_y + 0.020, 0.038),
                (top_y + 0.034, 0.022),
                (top_y + 0.056, 0.038),
                (top_y + 0.076, 0.022),
                (top_y + 0.086, 0.0),
            ],
            "iron-dark",
            sides=14,
            smooth=True,
        )
        add_lathe(
            post,
            cx,
            cz,
            [(top_y + 0.048, 0.041), (top_y + 0.060, 0.041)],
            "brass",
            sides=14,
            smooth=True,
        )

        # Framed beveled sign-gold directional plaque (`PUB ->`) tucked cleanly below the sculpted hood!
        py0 = lens.at(1178, 434, front).y
        py1 = lens.at(1178, 397, front).y
        px0 = x0 + 0.022
        px1 = x1 - 0.022
        pz = cz + 0.076
        add_beveled_box(post, (px0 - 0.012, py0 - 0.010, pz - 0.008), (px1 + 0.012, py1 + 0.010, pz + 0.010), "iron-dark", bevel=0.005)
        add_beveled_box(post, (px0, py0, pz + 0.004), (px1, py1, pz + 0.016), "sign-gold", bevel=0.004)
        # Corner brass studs on plaque bezel
        for sx in (px0 + 0.012, px1 - 0.012):
            for sy in (py0 + 0.012, py1 - 0.012):
                add_ellipsoid(post, (sx, sy, pz + 0.017), (0.006, 0.006, 0.004), "brass", u_segs=6, v_segs=3)

        lettering = room.sign(
            "road-sign",
            "PUB",
            "fascia",
            13 * lens.metres(front),
            (cx, py0 + (py1 - py0) * 0.65, pz + 0.020),
            spacing=1.25,
        )
        # Crisp sculpted 3D directional arrow pointing right (`->`)
        ay = py0 + (py1 - py0) * 0.28
        tail_x = px0 + 0.042
        tip_x = px1 - 0.036
        shaft_end_x = tip_x - 0.044
        arrow_poly = [
            (tail_x, ay - 0.011),
            (shaft_end_x, ay - 0.011),
            (shaft_end_x, ay - 0.027),
            (tip_x, ay),
            (shaft_end_x, ay + 0.027),
            (shaft_end_x, ay + 0.011),
            (tail_x, ay + 0.011),
        ]
        add_extrude_xy(post, arrow_poly, pz + 0.014, pz + 0.024, "fascia", bevel=0.002)

        room.hotspot("road", post.finish("road-signpost"), lettering)


main()
