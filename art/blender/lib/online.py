"""Shared helpers for the Online World rooms (#352–#357): indie-dusk + screen-glow palette,
closed dark-screen-void shell, multi-layer scrolling distant posts/hearts/dots in the depth ramp,
scroll-bar floor with Spray-teal thumb, phone status bar, and literal 3D floor-edge tab-icon exits
(house, feeding trough, pigeon postbox, camera, flame)."""

import math
from collections.abc import Sequence
from typing import Any

from .build import Body, Point, blender, limb
from .scene import FRONT, UP, Room, box, ellipse, rect, rounded

#: Shared Online World palette (#352: indie dusk + screen glow).
ONLINE_COLOURS: dict[str, str] = {
    "hall-floor": "#A9A6B2",
    "floor-edge": "#8E8B98",
    "scroll-track": "#8E879C",
    "scroll-thumb": "#5FA39A",
    "screen-glow": "#64B5AB",
    "chrome-dark": "#1C1D22",
    "chrome-mid": "#26272E",
    "chrome-light": "#3A3C46",
    "void": "#E8E4DC",
    "void-wall": "#D9CDB4",
    "teal": "#5FA39A",
    "teal-dark": "#3E6F69",
    "violet": "#8A7FA8",
    "violet-dark": "#5B5373",
    "gold": "#E3C58A",
    "brass": "#C9A86A",
    "red": "#C8483B",
    "red-dark": "#8E3028",
    "cream": "#E8E4DC",
    "paper": "#D9CDB4",
    "slate": "#8E8B98",
    "muted": "#A9A6B2",
    "wood": "#6E4628",
    "wood-warm": "#8A5A34",
    "wood-dark": "#3B281B",
    "grass": "#3F5E48",
    "grass-light": "#527858",
    "clay": "#B86B4B",
    "sepia": "#A8885C",
    "blue-tick": "#4F8AC4",
    "bulbs": "#FFE3A0",
    "pigeon-grey": "#7C828E",
    "pigeon-dark": "#4A4E59",
    "pigeon-neck": "#5C7C74",
    "spam-blue": "#36547A",
    "spam-pink": "#C9827C",
    "velvet": "#7E2E2B",
    # A bright screen (Alex 2026-12-08: the online world was too dark): the scrolling posts
    # far behind are pale cards on the light screen, darker as they come nearer.
    "depth-0": "#6E6A82",
    "depth-1": "#E8E4DC",
    "depth-2": "#D9CDB4",
    "depth-3": "#A9A6B2",
}


#: Standard fallback content for Online World rooms not yet exported from Annie.
def online_content(
    entities: list[tuple[str, float, float]] | None = None,
    walkable_z: tuple[float, float] = (-1.65, 0.0),
) -> dict[str, Any]:
    z_back, z_front = walkable_z
    hotspots = []
    for ent, x, z in entities or []:
        wx = x - 1.15 if x >= 0 else x + 1.15
        wz = max(z_back + 0.15, min(z_front - 0.15, z + 0.35))
        hotspots.append({
            "id": ent,
            "target": {"entity": ent, "at": {"x": x, "z": z}},
            "walkTo": {"x": wx, "z": wz},
        })
    return {
        "world": "online",
        "start": {"x": -2.0, "z": -0.45},
        "walkable": [
            {"x": -3.15, "z": z_back},
            {"x": 3.15, "z": z_back},
            {"x": 3.00, "z": z_front},
            {"x": -3.00, "z": z_front},
        ],
        "hotspots": hotspots,
    }


def strut(body: Body, a: Point, b: Point, ra: float, rb: float, part: str, sides: int = 6) -> None:
    body.hull(limb(a, b, ra, rb, sides), part)


def _paint(body: Body, faces, part: str, smooth: bool) -> None:
    import bmesh

    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    valid = [f for f in faces if f.is_valid]
    for f in valid:
        f.material_index = slot
        f.smooth = smooth
    if valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)


def _cube_mat(
    body: Body,
    mat,
    part: str,
    *,
    bevel: float = 0.0,
    max_dim: float = 1.0,
    segments: int = 1,
    smooth: bool = False,
) -> None:
    import bmesh

    ret = bmesh.ops.create_cube(body.bm, size=1.0, matrix=mat)
    vset = set(ret["verts"])
    faces = [f for f in body.bm.faces if all(v in vset for v in f.verts)]
    if bevel > 0.0:
        edges = [e for e in body.bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        b_ret = bmesh.ops.bevel(
            body.bm,
            geom=edges,
            offset=min(bevel, max_dim * 0.42),
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = list({f for v in b_ret["verts"] for f in v.link_faces if f.is_valid})
    _paint(body, faces, part, smooth=smooth)


def bevel_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.012,
    segments: int = 1,
    smooth: bool = False,
) -> None:
    """Chamfered/bevelled axis-aligned box in glTF coordinates."""
    from mathutils import Matrix

    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    sx, sy, sz = max(1e-5, x1 - x0), max(1e-5, y1 - y0), max(1e-5, z1 - z0)
    mat = Matrix.Translation(blender((cx, cy, cz))) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    _cube_mat(body, mat, part, bevel=bevel, max_dim=min(sx, sy, sz), segments=segments, smooth=smooth)


def rot_box(
    body: Body,
    centre: Point,
    size: Point,
    rot_xyz_deg: tuple[float, float, float],
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> None:
    """Rotated chamfered box centred at `centre` with glTF extents `size`."""
    from mathutils import Matrix

    sx, sy, sz = max(1e-5, size[0]), max(1e-5, size[1]), max(1e-5, size[2])
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    rot_b = (
        Matrix.Rotation(-rz, 4, "Y")
        @ Matrix.Rotation(ry, 4, "Z")
        @ Matrix.Rotation(rx, 4, "X")
    )
    mat = Matrix.Translation(blender(centre)) @ rot_b @ Matrix.Diagonal((sx, sz, sy, 1.0))
    _cube_mat(body, mat, part, bevel=bevel, max_dim=min(sx, sy, sz), segments=segments, smooth=smooth)


def lathe(
    body: Body,
    cx: float,
    cz: float,
    prof: Sequence[tuple[float, float]],
    part: str,
    sides: int = 12,
    smooth: bool = True,
) -> None:
    """Revolved solid around vertical axis (cx, *, cz)."""
    bm = body.bm
    rings = [
        [
            bm.verts.new(
                blender((cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * math.sin(2 * math.pi * i / sides)))
            )
            for i in range(sides)
        ]
        for y, r in prof
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def ellipsoid(
    body: Body,
    c: Point,
    r: tuple[float, float, float],
    part: str,
    segs: int = 10,
    rings: int = 5,
    smooth: bool = True,
) -> None:
    """Rounded ellipsoid centered at c with radii (rx, ry, rz)."""
    cx, cy, cz = c
    rx, ry, rz = r
    bm = body.bm
    bot = bm.verts.new(blender((cx, cy - ry, cz)))
    top = bm.verts.new(blender((cx, cy + ry, cz)))
    lat = []
    for ir in range(1, rings):
        phi = -0.5 * math.pi + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        lat.append([
            bm.verts.new(
                blender(
                    (
                        cx + rx * cp * math.cos(2 * math.pi * i / segs),
                        cy + ry * sp,
                        cz + rz * cp * math.sin(2 * math.pi * i / segs),
                    )
                )
            )
            for i in range(segs)
        ])
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bot, lat[0][j], lat[0][i])))
    for r0, r1 in zip(lat[:-1], lat[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat[-1][i], lat[-1][j], top)))
    _paint(body, faces, part, smooth=smooth)


def extrude_xy(
    body: Body,
    outline: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    smooth: bool = False,
) -> None:
    """Extrudes a 2D CCW (x, y) polygon cleanly from z0 to z1 (great for hearts, arrows, flames)."""
    bm = body.bm
    back = [bm.verts.new(blender((x, y, z0))) for x, y in outline]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in outline]
    faces = [bm.faces.new(list(reversed(back))), bm.faces.new(front)]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    _paint(body, faces, part, smooth=smooth)


def heart_outline(cx: float, cy: float, scale: float, n: int = 28) -> list[tuple[float, float]]:
    """CCW 2D parametric twin-lobed heart outline centred near (cx, cy)."""
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        hx = 16.0 * (math.sin(t) ** 3)
        hy = 13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + hx * scale, cy + hy * scale))
    return list(reversed(pts))


def _mini_pigeon(body: Body, x: float, y: float, z: float, *, facing: float = 1.0, scale: float = 1.0) -> None:
    """Compact sculpted carrier pigeon silhouette (used on inbox tab icon and inbox scene)."""
    s = scale
    # Little coral feet gripping the perch
    for dz in (-0.022 * s, 0.022 * s):
        strut(body, (x - facing * 0.01 * s, y, z + dz), (x, y + 0.042 * s, z + dz), 0.008 * s, 0.007 * s, "clay", sides=5)
        strut(body, (x - facing * 0.01 * s, y + 0.004 * s, z + dz), (x + facing * 0.032 * s, y + 0.004 * s, z + dz), 0.007 * s, 0.005 * s, "clay", sides=4)
    # Plump breast/body, iridescent neck ruff, crisp head, folded wings & fanned tail
    ellipsoid(body, (x, y + 0.095 * s, z), (0.115 * s, 0.078 * s, 0.078 * s), "pigeon-grey", segs=10, rings=5, smooth=False)
    ellipsoid(body, (x + facing * 0.072 * s, y + 0.168 * s, z), (0.062 * s, 0.056 * s, 0.055 * s), "pigeon-neck", segs=10, rings=4, smooth=False)
    ellipsoid(body, (x + facing * 0.090 * s, y + 0.218 * s, z), (0.052 * s, 0.048 * s, 0.048 * s), "pigeon-grey", segs=10, rings=4, smooth=False)
    # Folded wing chevrons on both sides + fanned angular tail
    for sz in (-0.062 * s, 0.062 * s):
        ellipsoid(body, (x - facing * 0.015 * s, y + 0.105 * s, z + sz), (0.102 * s, 0.050 * s, 0.022 * s), "pigeon-dark", segs=8, rings=4, smooth=False)
    strut(body, (x - facing * 0.075 * s, y + 0.090 * s, z), (x - facing * 0.210 * s, y + 0.062 * s, z), 0.042 * s, 0.018 * s, "pigeon-dark", sides=6)
    # Tapered gold beak + bright eye dots
    strut(body, (x + facing * 0.132 * s, y + 0.218 * s, z), (x + facing * 0.205 * s, y + 0.206 * s, z), 0.020 * s, 0.006 * s, "gold", sides=6)
    for sz in (-0.042 * s, 0.042 * s):
        ellipsoid(body, (x + facing * 0.118 * s, y + 0.228 * s, z + sz), (0.012 * s, 0.012 * s, 0.009 * s), "chrome-dark", segs=6, rings=3)


def build_online_base(
    room: Room,
    body: Body,
    *,
    wall_row: float = 490,
    thumb_rect: tuple[float, float, float, float] = (420, 574, 260, 24),
    far_posts: tuple[tuple[float, float, float, float], ...] = (
        (46, 68, 138, 172),
        (46, 282, 138, 172),
        (1096, 68, 138, 172),
        (1096, 282, 138, 172),
    ),
) -> tuple[float, float]:
    """Builds the closed Online-world room shell, scroll-bar floor + glowing teal thumb, top
    phone status bar, screen-glow pools, and multi-layer distant scrolling posts/hearts/dots in
    the depth ramp. Returns (wall_z, ceiling_y)."""
    lens = room.lens
    wall = lens.depth_at(wall_row)
    back_floor = wall - 1.4
    top_y = lens.at(640, -10, wall).y

    # 1. Floor (contract: flat at y = 0, ending at FRONT) + front apron behind cam_main
    room.floor([(-14, back_floor), (14, back_floor), (14, FRONT), (-14, FRONT)], "hall-floor")
    body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, 5.5), (-14, 0, 5.5)], "hall-floor", UP)

    # Subtle graphic screen-glow floor pools beneath the left/right scrolling columns (STYLE.md)
    body.plate(
        [(-5.8, 0.001, back_floor + 0.14), (-2.8, 0.001, back_floor + 0.14), (-3.1, 0.001, back_floor + 0.92), (-5.5, 0.001, back_floor + 0.92)],
        "teal-dark",
        UP,
    )
    body.plate(
        [(2.8, 0.001, back_floor + 0.14), (5.8, 0.001, back_floor + 0.14), (5.5, 0.001, back_floor + 0.92), (3.1, 0.001, back_floor + 0.92)],
        "violet-dark",
        UP,
    )

    # Closed dark-screen-void shell dimensions (computed early so floor strips fit cleanly inside)
    left, right = room.sides(wall)
    left -= 1.5
    right += 1.5

    # Crisp glowing back floor edge strip + stepped UI sill kerb
    body.plate(
        [(left, 0.002, back_floor), (right, 0.002, back_floor), (right, 0.002, back_floor + 0.12), (left, 0.002, back_floor + 0.12)],
        "floor-edge",
        UP,
    )
    body.plate(
        [(left, 0.004, back_floor + 0.025), (right, 0.004, back_floor + 0.025), (right, 0.004, back_floor + 0.055), (left, 0.004, back_floor + 0.055)],
        "screen-glow",
        UP,
    )

    # Scroll track under walkable area + crisp outer edge borders + end-cap track arrows
    track = [(p.x, 0.002, p.z) for p in room.walkable]
    body.plate(track, "scroll-track", UP)
    xs = [p.x for p in room.walkable]
    zs = [p.z for p in room.walkable]
    tx0, tx1 = min(xs), max(xs)
    tz0, tz1 = min(zs), max(zs)
    for rail_z in (tz0, tz1 - 0.035):
        body.plate(
            [(tx0, 0.0035, rail_z), (tx1, 0.0035, rail_z), (tx1, 0.0035, rail_z + 0.035), (tx0, 0.0035, rail_z + 0.035)],
            "floor-edge",
            UP,
        )
    # Graphic scroll-track end chevrons on left & right of track
    tm_z = 0.5 * (tz0 + tz1)
    body.plate(
        [(tx0 + 0.10, 0.0045, tm_z), (tx0 + 0.24, 0.0045, tm_z - 0.10), (tx0 + 0.24, 0.0045, tm_z + 0.10)],
        "teal-dark",
        UP,
    )
    body.plate(
        [(tx1 - 0.10, 0.0045, tm_z), (tx1 - 0.24, 0.0045, tm_z + 0.10), (tx1 - 0.24, 0.0045, tm_z - 0.10)],
        "teal-dark",
        UP,
    )

    # Self-lit Spray-teal scroll thumb with bevelled outline & tactile centre grip bars
    rx, ry, rw, rh = thumb_rect
    thumb_outer = [lens.floor(x, y) for x, y in rounded(rx - 3, ry - 2, rw + 6, rh + 4, 11)]
    body.plate([(p.x, 0.004, p.z) for p in thumb_outer], "teal-dark", UP)
    thumb = [lens.floor(x, y) for x, y in rounded(rx, ry, rw, rh, 10)]
    body.plate([(p.x, 0.0055, p.z) for p in thumb], "screen-glow", UP)
    tcx = rx + rw * 0.5
    tcy = ry + rh * 0.5
    for gx in (-12, 0, 12):
        grip = [lens.floor(x, y) for x, y in rect(tcx + gx - 2, tcy - rh * 0.28, 4, rh * 0.56)]
        body.plate([(p.x, 0.007, p.z) for p in grip], "teal-dark", UP)

    # 2. Closed dark-screen-void shell (#232: zero void in reverse.png or close-ups!)
    back_shell = wall - 7.0
    ceil_y = top_y + 1.2
    # Pass ceiling=None and add a single-sided downward-facing ceiling plate so interior close-ups
    # and FrontSide raycasts are 100% closed while overview.png sees cleanly into the room!
    room.shell(body, left, right, back_shell, ceil_y, "void-wall", floor="hall-floor", ceiling=None)
    body.plate(
        [(left - 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, back_shell - 0.2), (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)],
        "void",
        (0, -1, 0),
    )
    # Solid dark back screen void wall closing the set behind the distant posts
    body.hull(box((left, 0.0, back_shell - 0.3), (right, ceil_y, back_shell)), "void")

    # Side-wall floating UI feed panels with glowing accent strips for rich close-ups
    def wall_span(side_x: float, sign_in: float, depth: float) -> tuple[float, float]:
        return (side_x, side_x + depth) if sign_in > 0 else (side_x - depth, side_x)

    for side_x, sign_in in ((left + 0.02, 1.0), (right - 0.02, -1.0)):
        # Crisp glowing horizon line along side walls
        hx0, hx1 = wall_span(side_x, sign_in, 0.04)
        body.hull(box((hx0, 0.52, back_shell + 0.3), (hx1, 0.56, room.front - 0.3)), "teal-dark")
        for idx, z_card in enumerate((-4.8, -2.1, 0.6, 3.2)):
            x0, x1 = wall_span(side_x, sign_in, 0.09)
            body.hull(box((x0, 0.88, z_card - 0.68), (x1, 2.28, z_card + 0.68)), "depth-1")
            cx0, cx1 = wall_span(side_x, sign_in, 0.14)
            body.hull(box((cx0, 2.14, z_card - 0.70), (cx1, 2.30, z_card + 0.70)), "chrome-dark")
            ix0, ix1 = wall_span(side_x, sign_in, 0.12)
            body.hull(box((ix0, 1.38, z_card - 0.54), (ix1, 2.02, z_card + 0.54)), "depth-2")
            # Mini avatar dot + two text lines + accent pill
            body.hull(box((ix0, 1.12, z_card - 0.54), (ix1, 1.24, z_card - 0.40)), "teal" if idx % 2 == 0 else "violet")
            body.hull(box((ix0, 1.18, z_card - 0.32), (ix1, 1.24, z_card + 0.36)), "depth-3")
            body.hull(box((ix0, 1.04, z_card - 0.32), (ix1, 1.10, z_card + 0.14)), "depth-3")
            # Tiny notification dot at top corner
            body.hull(box((cx0, 2.22, z_card + 0.56), (cx1, 2.34, z_card + 0.68)), "red")

    # Reverse wall behind cam_main dressed with app-chrome feed grid so reverse.png feels alive
    rev_z = room.front - 0.05
    body.hull(box((left + 0.4, 0.52, rev_z - 0.04), (right - 0.4, 0.56, rev_z)), "teal-dark")
    body.hull(box((left + 0.4, ceil_y - 0.42, rev_z - 0.08), (right - 0.4, ceil_y - 0.24, rev_z)), "chrome-dark")
    body.hull(box((-1.4, ceil_y - 0.37, rev_z - 0.10), (1.4, ceil_y - 0.30, rev_z - 0.06)), "screen-glow")
    for idx, rx_card in enumerate((-4.2, -1.5, 1.5, 4.2)):
        body.hull(box((rx_card - 0.95, 0.92, rev_z - 0.09), (rx_card + 0.95, 2.45, rev_z)), "depth-1")
        body.hull(box((rx_card - 0.98, 2.30, rev_z - 0.13), (rx_card + 0.98, 2.47, rev_z)), "chrome-dark")
        body.hull(box((rx_card - 0.78, 1.48, rev_z - 0.12), (rx_card + 0.78, 2.18, rev_z)), "depth-2")
        body.hull(box((rx_card - 0.78, 1.14, rev_z - 0.12), (rx_card - 0.58, 1.32, rev_z)), "violet" if idx % 2 == 0 else "teal")
        body.hull(box((rx_card - 0.46, 1.24, rev_z - 0.12), (rx_card + 0.58, 1.32, rev_z)), "depth-3")
        body.hull(box((rx_card - 0.46, 1.08, rev_z - 0.12), (rx_card + 0.24, 1.16, rev_z)), "depth-3")
        body.hull(box((rx_card + 0.78, 2.36, rev_z - 0.15), (rx_card + 0.94, 2.52, rev_z)), "red")

    # 3. Multi-layer scrolling distant blank posts, floating hearts & notification dots (depth ramp)
    # Layer A (deeper far layer, softer & offset, reading as a distant scrolling feed column)
    z_deep = back_shell + 0.20
    deep_cards = (
        (178, 108, 108, 138),
        (178, 286, 108, 138),
        (994, 108, 108, 138),
        (994, 286, 108, 138),
    )
    for x, y, w, h in deep_cards:
        body.hull(lens.outline(rect(x, y, w, h), z_deep, 0.08), "depth-2")
        body.hull(lens.outline(rect(x + 12, y + 14, w - 24, h * 0.48), z_deep + 0.02, 0.02), "depth-3")
        body.hull(lens.outline(rect(x + 12, y + h * 0.72, w * 0.55, 5), z_deep + 0.02, 0.02), "depth-3")

    # Layer B (mid-far flanking scrolling posts with chrome header, avatar dot, image, caption & red badge)
    z_far = back_shell + 0.75
    for idx, (x, y, w, h) in enumerate(far_posts):
        room.far(body, lens.outline(rect(x, y, w, h), z_far, 0.14))
        body.hull(lens.outline(rect(x - 3, y - 3, w + 6, 12), z_far + 0.04, 0.06), "chrome-dark")
        # Glowing thin status accent under card header
        body.hull(lens.outline(rect(x + 8, y + 9, w * 0.35, 3), z_far + 0.05, 0.02), "teal-dark" if idx % 2 == 0 else "violet-dark")
        body.hull(lens.outline(rect(x + 14, y + 18, w - 28, h * 0.48), z_far + 0.03, 0.03), "depth-2")
        # Avatar circle + two caption lines
        body.hull(lens.outline(ellipse(x + 22, y + h * 0.78, 7, 7, sides=10), z_far + 0.03, 0.02), "depth-3")
        for ln, row in ((w * 0.52, h * 0.74), (w * 0.36, h * 0.84)):
            body.hull(lens.outline(rect(x + 36, y + row, ln, 5), z_far + 0.03, 0.02), "depth-3")
        # Crisp red notification dot in top-right corner
        body.hull(lens.outline(ellipse(x + w - 8, y + 8, 9, 9, sides=10), z_far + 0.06, 0.04), "red")

    # Floating graphic hearts & notification pill dots drifting in open upper/mid void (no tangents)
    z_float = back_shell + 1.15
    float_hearts = (
        (248, 58, 0.011, "violet-dark"),
        (1030, 62, 0.011, "teal-dark"),
        (316, 186, 0.0085, "red-dark"),
        (964, 184, 0.0085, "violet-dark"),
    )
    for hx_px, hy_px, hscale, hcol in float_hearts:
        hp = lens.at(hx_px, hy_px, z_float)
        extrude_xy(body, heart_outline(hp.x, hp.y, hscale, n=18), z_float - 0.02, z_float + 0.02, hcol)
    for dx_px, dy_px, dcol in ((296, 86, "teal-dark"), (984, 88, "violet-dark"), (308, 232, "teal-dark"), (972, 230, "violet-dark")):
        body.hull(lens.outline(ellipse(dx_px, dy_px, 6, 6, sides=10), z_float, 0.03), dcol)

    # 4. Crisp graphic phone status bar across the very top of cam_main's view
    z_bar = lens.eye.z - 3.0
    body.hull(lens.outline(rect(-40, -40, 1360, 56), z_bar, 0.05), "chrome-dark")
    body.hull(lens.outline(rect(-40, 15, 1360, 2.5), z_bar + 0.008, 0.01), "teal-dark")
    # Left signal strength bars + glowing connection dot
    for k, bh in enumerate((4, 6.5, 9)):
        bx = 22 + k * 7
        body.hull(lens.outline(rect(bx, 11 - bh, 4.5, bh), z_bar + 0.01, 0.01), "screen-glow")
    body.hull(lens.outline(ellipse(50, 7, 3.2, 3.2, sides=8), z_bar + 0.01, 0.01), "bulbs")
    # Center phone speaker/camera notch pill
    body.hull(lens.outline(rounded(604, 3.5, 72, 7, 3), z_bar + 0.01, 0.01), "chrome-light")
    # Right battery bezel + glowing gold charge bar + terminal nub
    body.hull(lens.outline(rounded(1222, 3, 28, 9, 2), z_bar + 0.01, 0.01), "chrome-light")
    body.hull(lens.outline(rect(1224.5, 5, 20, 5), z_bar + 0.014, 0.01), "bulbs")
    body.hull(lens.outline(rect(1251, 5.2, 3.5, 4.6), z_bar + 0.01, 0.01), "chrome-light")

    return wall, top_y


def tab_exit(room: Room, node_id: str, icon: str, x: float, z: float, *, label: str = "") -> None:
    """Places a literal 3D tab-icon exit plinth at floor edge (x, z) and registers `hit_<node_id>`
    (with strict=False so upcoming Annie exits build cleanly before content export)."""
    tab = room.body()
    # Sleek bevelled dark-chrome UI dock plinth resting on y = 0 with a crisp glowing perimeter frame
    bevel_box(tab, (x - 0.39, 0.0, z - 0.255), (x + 0.39, 0.045, z + 0.255), "chrome-light", bevel=0.012)
    bevel_box(tab, (x - 0.36, 0.040, z - 0.228), (x + 0.36, 0.130, z + 0.228), "chrome-dark", bevel=0.014)
    # Recessed dark pad framed by 4 crisp glowing screen-glow rim rails (so icons read in strong silhouette!)
    bevel_box(tab, (x - 0.31, 0.126, z - 0.185), (x + 0.31, 0.146, z + 0.185), "chrome-mid", bevel=0.005)
    rim_y0, rim_y1 = 0.128, 0.150
    for rz0, rz1 in ((z - 0.212, z - 0.182), (z + 0.182, z + 0.212)):
        tab.hull(box((x - 0.335, rim_y0, rz0), (x + 0.335, rim_y1, rz1)), "screen-glow")
    for rx0, rx1 in ((x - 0.335, x - 0.305), (x + 0.305, x + 0.335)):
        tab.hull(box((rx0, rim_y0, z - 0.184), (rx1, rim_y1, z + 0.184)), "screen-glow")
    # Crisp front nameplate recess border
    bevel_box(tab, (x - 0.28, 0.048, z + 0.218), (x + 0.28, 0.122, z + 0.236), "chrome-mid", bevel=0.006)

    by = 0.146
    if icon == "house":
        # Sculpted literal cottage icon (to band's page `feed`) with chimney, eaves, door & lit window
        bevel_box(tab, (x - 0.18, by, z - 0.13), (x + 0.18, by + 0.025, z + 0.13), "chrome-light", bevel=0.005)
        bevel_box(tab, (x - 0.165, by + 0.022, z - 0.12), (x + 0.165, by + 0.245, z + 0.12), "cream", bevel=0.008)
        # Recessed timber door + brass handle on left-center, glowing window on right
        bevel_box(tab, (x - 0.115, by + 0.022, z + 0.105), (x - 0.015, by + 0.175, z + 0.138), "wood", bevel=0.005)
        ellipsoid(tab, (x - 0.032, by + 0.095, z + 0.142), (0.010, 0.010, 0.008), "gold", segs=6, rings=3)
        bevel_box(tab, (x + 0.022, by + 0.088, z + 0.108), (x + 0.125, by + 0.182, z + 0.136), "wood-dark", bevel=0.005)
        tab.hull(box((x + 0.034, by + 0.100, z + 0.128), (x + 0.113, by + 0.170, z + 0.142)), "bulbs")
        # Overhanging pitched roof + ridge beam + little clay chimney
        tab.hull(
            [
                (x - 0.225, by + 0.235, z - 0.165), (x + 0.225, by + 0.235, z - 0.165),
                (x + 0.225, by + 0.235, z + 0.165), (x - 0.225, by + 0.235, z + 0.165),
                (x, by + 0.435, z - 0.165), (x, by + 0.435, z + 0.165),
            ],
            "red",
        )
        bevel_box(tab, (x - 0.022, by + 0.420, z - 0.170), (x + 0.022, by + 0.448, z + 0.170), "red-dark", bevel=0.006)
        bevel_box(tab, (x + 0.085, by + 0.30, z - 0.07), (x + 0.155, by + 0.445, z + 0.01), "clay", bevel=0.006)
        bevel_box(tab, (x + 0.076, by + 0.438, z - 0.078), (x + 0.164, by + 0.462, z + 0.018), "chrome-light", bevel=0.005)
    elif icon == "trough":
        # Literal splayed-leg wooden feeding trough heaped with colourful mini post cards (to `timeline`)
        for lx in (x - 0.165, x + 0.165):
            strut(tab, (lx, by, z - 0.13), (lx, by + 0.19, z + 0.08), 0.022, 0.020, "wood-dark", sides=6)
            strut(tab, (lx, by, z + 0.13), (lx, by + 0.19, z - 0.08), 0.022, 0.020, "wood-dark", sides=6)
        strut(tab, (x - 0.165, by + 0.08, z), (x + 0.165, by + 0.08, z), 0.016, 0.016, "wood-dark", sides=6)
        # Flared trapezoidal trough hull + iron reinforcing bands + bevelled oak lip
        tab.hull(
            [
                (x - 0.22, by + 0.13, z - 0.085), (x + 0.22, by + 0.13, z - 0.085),
                (x + 0.22, by + 0.13, z + 0.085), (x - 0.22, by + 0.13, z + 0.085),
                (x - 0.255, by + 0.29, z - 0.135), (x + 0.255, by + 0.29, z - 0.135),
                (x + 0.255, by + 0.29, z + 0.135), (x - 0.255, by + 0.29, z + 0.135),
            ],
            "wood-warm",
        )
        for bx in (x - 0.19, x, x + 0.19):
            bevel_box(tab, (bx - 0.016, by + 0.128, z - 0.138), (bx + 0.016, by + 0.294, z + 0.138), "chrome-dark", bevel=0.004)
        # Glowing teal trough bed + 3 tilted colourful mini post cards overflowing the rim!
        bevel_box(tab, (x - 0.22, by + 0.265, z - 0.10), (x + 0.22, by + 0.305, z + 0.10), "teal", bevel=0.006)
        for cx_off, yaw, tilt, col in ((-0.12, -12, 18, "red"), (0.0, 5, -14, "gold"), (0.12, 14, 16, "violet")):
            rot_box(tab, (x + cx_off, by + 0.34, z), (0.10, 0.11, 0.022), (tilt, yaw, 0), "cream", bevel=0.004)
            rot_box(tab, (x + cx_off, by + 0.35, z + 0.008), (0.072, 0.068, 0.014), (tilt, yaw, 0), col, bevel=0.002)
    elif icon == "inbox":
        # Rounded red mailbox with protruding wax-sealed envelope + sculpted carrier pigeon on top (to `inbox`)
        lathe(tab, x, z, [(by, 0.075), (by + 0.025, 0.068), (by + 0.045, 0.038)], "chrome-light", sides=10, smooth=False)
        strut(tab, (x, by + 0.04, z), (x, by + 0.17, z), 0.032, 0.030, "chrome-light", sides=8)
        # Rounded-top postbox body
        bevel_box(tab, (x - 0.155, by + 0.16, z - 0.115), (x + 0.155, by + 0.32, z + 0.115), "red", bevel=0.018)
        strut(tab, (x - 0.15, by + 0.30, z), (x + 0.15, by + 0.30, z), 0.105, 0.105, "red", sides=12)
        bevel_box(tab, (x - 0.12, by + 0.24, z + 0.105), (x + 0.12, by + 0.295, z + 0.128), "brass", bevel=0.006)
        # Protruding cream envelope with red wax seal sticking out of the brass slot!
        rot_box(tab, (x, by + 0.268, z + 0.152), (0.155, 0.026, 0.095), (10, 0, 0), "cream", bevel=0.004)
        ellipsoid(tab, (x, by + 0.282, z + 0.162), (0.022, 0.012, 0.022), "red", segs=8, rings=3)
        # Properly sculpted mini carrier pigeon perched on top of the postbox (no raw cubes!)
        _mini_pigeon(tab, x - 0.01, by + 0.395, z, facing=1.0, scale=0.64)
    elif icon == "camera":
        # Sleek vintage rangefinder box camera with chrome top deck, brass lens & flash dish (to `photo-booth`)
        bevel_box(tab, (x - 0.195, by + 0.01, z - 0.115), (x + 0.195, by + 0.225, z + 0.115), "chrome-dark", bevel=0.016)
        bevel_box(tab, (x - 0.200, by + 0.055, z - 0.118), (x + 0.200, by + 0.175, z + 0.118), "wood-warm", bevel=0.010)
        # Contrasting chrome-light top deck plate + viewfinder + red shutter button
        bevel_box(tab, (x - 0.195, by + 0.215, z - 0.112), (x + 0.195, by + 0.295, z + 0.112), "chrome-light", bevel=0.014)
        bevel_box(tab, (x - 0.145, by + 0.232, z + 0.095), (x - 0.055, by + 0.278, z + 0.124), "teal-dark", bevel=0.004)
        lathe(tab, x + 0.115, z, [(by + 0.29, 0.036), (by + 0.335, 0.032)], "red", sides=10, smooth=False)
        # Parabolic miniature brass flash reflector + glowing bulb on left top
        strut(tab, (x - 0.11, by + 0.29, z), (x - 0.11, by + 0.36, z), 0.014, 0.014, "brass", sides=8)
        strut(tab, (x - 0.11, by + 0.39, z - 0.02), (x - 0.11, by + 0.39, z + 0.055), 0.025, 0.068, "brass", sides=12)
        ellipsoid(tab, (x - 0.11, by + 0.39, z + 0.048), (0.028, 0.028, 0.028), "bulbs", segs=8, rings=4)
        # Multi-ring brass lens barrel pointing forward with glowing cyan glass
        strut(tab, (x + 0.02, by + 0.135, z + 0.09), (x + 0.02, by + 0.135, z + 0.175), 0.100, 0.092, "brass", sides=14)
        strut(tab, (x + 0.02, by + 0.135, z + 0.165), (x + 0.02, by + 0.135, z + 0.215), 0.082, 0.088, "chrome-dark", sides=14)
        strut(tab, (x + 0.02, by + 0.135, z + 0.205), (x + 0.02, by + 0.135, z + 0.228), 0.066, 0.066, "screen-glow", sides=14)
    elif icon == "flame":
        # Sculpted sweeping 3-tongue layered flame icon (to `trending`) — no traffic cone!
        lathe(tab, x, z, [(by, 0.14), (by + 0.035, 0.125)], "chrome-dark", sides=12, smooth=False)
        outer_flame = [
            (x - 0.09, by + 0.03),
            (x + 0.09, by + 0.03),
            (x + 0.165, by + 0.11),
            (x + 0.175, by + 0.22),
            (x + 0.115, by + 0.32),
            (x + 0.145, by + 0.24),
            (x + 0.065, by + 0.35),
            (x + 0.025, by + 0.475),
            (x - 0.045, by + 0.36),
            (x - 0.105, by + 0.40),
            (x - 0.165, by + 0.25),
            (x - 0.155, by + 0.12),
        ]
        extrude_xy(tab, outer_flame, z - 0.055, z + 0.055, "red", smooth=False)
        mid_flame = [
            (x - 0.065, by + 0.05),
            (x + 0.065, by + 0.05),
            (x + 0.115, by + 0.14),
            (x + 0.085, by + 0.27),
            (x + 0.015, by + 0.375),
            (x - 0.055, by + 0.275),
            (x - 0.105, by + 0.16),
        ]
        extrude_xy(tab, mid_flame, z - 0.068, z + 0.068, "gold", smooth=False)
        inner_flame = [
            (x - 0.038, by + 0.075),
            (x + 0.038, by + 0.075),
            (x + 0.062, by + 0.155),
            (x + 0.008, by + 0.265),
            (x - 0.055, by + 0.165),
        ]
        extrude_xy(tab, inner_flame, z - 0.076, z + 0.076, "bulbs", smooth=False)

    parts = [tab.finish(f"tab-{node_id}")]
    if label:
        parts.append(
            room.sign(
                f"tab-label-{node_id}",
                label,
                "gold",
                0.080,
                (x, 0.085, z + 0.240),
                spacing=1.18,
            )
        )
    room.hotspot(node_id, *parts, strict=False)
