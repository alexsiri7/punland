"""The coach, object/coach: the vintage dusk touring coach of the Arrival, that pulls in at the
coach station's bay, drops the cat off and drives on. docs/design/rooms/coach-station.svg (`coach`)
is the reference: a dusk-blue coach seen side-on, a warm band of lit windows with Punland animal
passengers, the dark-green folding door at the front kerb side, and sculpted wheels in flared
arches.

    blender -b --factory-startup --python art/blender/coach.py -- \\
        --out frontend/public/models/objects/coach.glb \\
        [--previews docs/screenshots/blender/coach]

Built from scratch every run. Points are in glTF axes, metres: +Y up, the front of the coach
towards +X (it drives in from the left), the door's side facing +Z, towards the camera. The glb
is turned a quarter to the engine's convention, front towards +Z (docs/ARCHITECTURE.md: a model
faces +Z, and a `move` turns it to face the way it goes), so driving right it shows its door side.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix
from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

# Palette strictly from docs/design/STYLE.md, frontend/src/presentation/theme.ts,
# and existing Punland Blender scripts (coach.py, opening.py, protagonist.py).
COLOURS = {
    "body": "#46607E",         # Coach blue (reference art / hoodie-band)
    "roof": "#4F6A8A",         # Lighter dusk-blue upper roof cap (protagonist hoodie)
    "skirt": "#3E5572",        # Darker lower skirt & luggage bay panels
    "underbody": "#1C1D22",    # UI ground: deep chassis & wheel-well recesses
    "stripe": "#E3C58A",       # Sign gold: main coach livery stripe & destination blind
    "accent": "#C8483B",       # Poster red: fine coach pinstripe & tail-light lenses
    "trim": "#C9C0AE",         # Window frame / chrome alloy: bumpers, bezels, hubcaps, latches
    "rim": "#3A3C46",          # Slot edge: recessed steel wheel rim dish & roof AC housing
    "hub": "#A89F8E",          # Cornice: mirror stalks, exhaust, alloy trim
    "window-glow": "#E8B566",  # Window glow: warm lit cabin windows
    "interior": "#C99A54",     # Lamp amber: cabin seat backs, upper valance, indicator lamps
    "pillar": "#2F2D35",       # Road: dark window surrounds, pillars, wipers, grille housing
    "bumper-rubber": "#26272E",# Slot: bumper rub-strips & flared wheel arches
    "windscreen": "#2E3A52",   # Dusk blue: front windscreen & door glass
    "glass-sheen": "#4A4A5E",  # Skyline: subtle diagonal windscreen highlight reflection
    "door": "#1A2822",         # Fascia green: kerb-side folding coach door
    "brass": "#C99A54",        # Lamp amber: door grab rails, hub medallions & front emblem
    "tyre": "#1E1E24",         # Deep charcoal tyres
    "headlight": "#FFE3A0",    # String-light bulb: glowing headlamps & clearance lamps
    "tail-light": "#C8483B",   # Poster red: rear brake lamps
    "passenger": "#6E4628",    # Guitar shade: backlit cabin passenger silhouettes
    "passenger-mid": "#8A5A34",# Guitar base: softer mid-tone passenger silhouettes
    "plate": "#D9CDB4",        # Flyer paper: front & rear number plates
}

#: Core dimensions (metres), preserving original ~5.0 x 1.6 x 3.0 m footprint & origin at (0,0,0).
HALF_LENGTH, HALF_WIDTH, CLEARANCE, HEIGHT = 2.50, 0.80, 0.36, 2.93
#: Side window band: x0, x1 (kerb side passenger bays), y_sill, y_top.
WINDOWS = (-2.26, 1.66, 1.56, 2.52)
#: Kerb-side (+Z) folding passenger door in front overhang, cleanly ahead of the front wheel arch.
DOOR = (1.80, 2.34, 0.44, 2.52)
#: Axles along X and tyre radius (rests dead-flat at y = 0.000).
AXLES, WHEEL_R = (-1.60, 1.24), 0.45


# ---------------------------------------------------------------------------
# Low-poly sculpted bmesh builders (writing cleanly into lib.build.Body)
# ---------------------------------------------------------------------------


def _slot(body: Body, part: str) -> int:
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
    idx = _slot(body, part)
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
    strip_parts: dict[int, str] | None = None,
    strip_smooth: dict[int, bool] | None = None,
    ring_parts: dict[int, str] | None = None,
    cap_start_part: str | None = None,
    cap_end_part: str | None = None,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed tube through `rings` (each ring has equal length `n >= 3`)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    strip_tags: list[tuple[bmesh.types.BMFace, int, int]] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                faces.append(f)
                strip_tags.append((f, r_idx, i))
            except ValueError:
                pass

    start_caps: list[bmesh.types.BMFace] = []
    if cap_start:
        if pole_start is not None:
            pv = bm.verts.new(blender(pole_start))
            r0 = v_rings[0]
            for i in range(n):
                j = (i + 1) % n
                try:
                    start_caps.append(bm.faces.new((pv, r0[j], r0[i])))
                except ValueError:
                    pass
        else:
            try:
                start_caps.append(bm.faces.new(list(reversed(v_rings[0]))))
            except ValueError:
                pass

    end_caps: list[bmesh.types.BMFace] = []
    if cap_end:
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            rn = v_rings[-1]
            for i in range(n):
                j = (i + 1) % n
                try:
                    end_caps.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass
        else:
            try:
                end_caps.append(bm.faces.new(list(v_rings[-1])))
            except ValueError:
                pass

    cap_faces = start_caps + end_caps
    all_faces = faces + cap_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc=True)
    if ring_parts:
        for f, r_idx, _i in strip_tags:
            if r_idx in ring_parts:
                f.material_index = _slot(body, ring_parts[r_idx])
    if strip_parts:
        for f, _r_idx, idx in strip_tags:
            if idx in strip_parts:
                f.material_index = _slot(body, strip_parts[idx])
    if strip_smooth:
        for f, _r_idx, idx in strip_tags:
            if idx in strip_smooth:
                f.smooth = strip_smooth[idx]
    if cap_start_part:
        for f in start_caps:
            f.material_index = _slot(body, cap_start_part)
    if cap_end_part:
        for f in end_caps:
            f.material_index = _slot(body, cap_end_part)
    for f in cap_faces:
        f.smooth = False
    return all_faces


def add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    skip: Sequence[str] = (),
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned box between `lo` and `hi`, skipping hidden buried faces."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    v = [bm.verts.new(blender(p)) for p in pts]
    quads = {
        "z-": (0, 3, 2, 1),
        "z+": (4, 5, 6, 7),
        "y-": (0, 1, 5, 4),
        "y+": (3, 7, 6, 2),
        "x-": (0, 4, 7, 3),
        "x+": (1, 2, 6, 5),
    }
    faces = []
    for tag, (a, b, c, d) in quads.items():
        if tag in skip:
            continue
        faces.append(bm.faces.new((v[a], v[b], v[c], v[d])))
    return _paint_faces(body, faces, part, smooth=smooth, recalc=False)


def add_quad_face(body: Body, pts: Sequence[Point], part: str) -> bmesh.types.BMFace:
    """Adds a single polygon face through `pts` (already in outward CCW order)."""
    f = body.bm.faces.new([body.bm.verts.new(blender(p)) for p in pts])
    _paint_faces(body, [f], part, smooth=False, recalc=False)
    return f


def add_side_polygon(
    body: Body,
    poly_xy: Sequence[tuple[float, float]],
    z_at_y,
    sz: int,
    part: str,
) -> bmesh.types.BMFace:
    """Single-sided flat silhouette polygon conforming to `z_at_y(y)` on side `sz`."""
    area2 = sum(
        (x1 - x0) * (y1 + y0)
        for (x0, y0), (x1, y1) in zip(poly_xy, (*poly_xy[1:], poly_xy[0]), strict=True)
    )
    pts = list(reversed(poly_xy)) if area2 > 0 else list(poly_xy)
    if sz < 0:
        pts.reverse()
    verts = [body.bm.verts.new(blender((x, y, z_at_y(y)))) for x, y in pts]
    f = body.bm.faces.new(verts)
    _paint_faces(body, [f], part, smooth=False, recalc=False)
    return f


def add_rear_polygon(
    body: Body,
    poly_zy: Sequence[tuple[float, float]],
    x_pos: float,
    part: str,
) -> bmesh.types.BMFace:
    """Single-sided flat silhouette polygon facing -X (for rear observation window detail)."""
    area2 = sum(
        (z1 - z0) * (y1 + y0)
        for (z0, y0), (z1, y1) in zip(poly_zy, (*poly_zy[1:], poly_zy[0]), strict=True)
    )
    # CCW in (z, y) faces -X since (0,0,1) x (0,1,0) = (-1,0,0)
    pts = list(reversed(poly_zy)) if area2 > 0 else list(poly_zy)
    verts = [body.bm.verts.new(blender((x_pos, y, z))) for z, y in pts]
    f = body.bm.faces.new(verts)
    _paint_faces(body, [f], part, smooth=False, recalc=False)
    return f


def add_side_strip(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    out0: float,
    out1: float,
    sz: int,
    part: str,
    *,
    skip_top: bool = False,
    skip_bot: bool = False,
    skip_ends: bool = False,
    top_shift_x0: float = 0.0,
    top_shift_x1: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """A 3D slab conforming to `side_z_at(y)` on side `sz`, skipping the buried back face."""
    bm = body.bm
    zb0, zb1 = sz * (side_z_at(y0) + out0), sz * (side_z_at(y0) + out1)
    zt0, zt1 = sz * (side_z_at(y1) + out0), sz * (side_z_at(y1) + out1)
    pts = [
        (x0, y0, zb0), (x1, y0, zb0), (x1 + top_shift_x1, y1, zt0), (x0 + top_shift_x0, y1, zt0),
        (x0, y0, zb1), (x1, y0, zb1), (x1 + top_shift_x1, y1, zt1), (x0 + top_shift_x0, y1, zt1),
    ]
    v = [bm.verts.new(blender(p)) for p in pts]

    def mk(a, b, c, d):
        return bm.faces.new((v[a], v[b], v[c], v[d]) if sz > 0 else (v[d], v[c], v[b], v[a]))

    faces = [mk(4, 5, 6, 7)]
    if not skip_bot:
        faces.append(mk(0, 1, 5, 4))
    if not skip_top:
        faces.append(mk(3, 7, 6, 2))
    if not skip_ends:
        faces.append(mk(0, 4, 7, 3))
        faces.append(mk(1, 2, 6, 5))
    return _paint_faces(body, faces, part, smooth=False, recalc=False)


def add_contoured_strip(
    body: Body,
    x0: float,
    x1: float,
    ys: Sequence[float],
    out0: float,
    out1: float,
    sz: int,
    part: str,
    *,
    skip_top: bool = False,
    skip_bot: bool = False,
    skip_ends: bool = False,
) -> list[bmesh.types.BMFace]:
    """Multi-segment vertical slab hugging the belly knees of `side_z_at(y)` at `ys`."""
    faces: list[bmesh.types.BMFace] = []
    last = len(ys) - 2
    for idx, (ya, yb) in enumerate(zip(ys, ys[1:], strict=False)):
        faces.extend(
            add_side_strip(
                body,
                x0,
                x1,
                ya,
                yb,
                out0,
                out1,
                sz,
                part,
                skip_bot=(skip_bot or idx > 0),
                skip_top=(skip_top or idx < last),
                skip_ends=skip_ends,
            )
        )
    return faces


def add_contoured_quad(
    body: Body,
    x0: float,
    x1: float,
    ys: Sequence[float],
    out: float,
    sz: int,
    part: str,
) -> list[bmesh.types.BMFace]:
    """Multi-segment flush quad strip hugging the belly knees of `side_z_at(y)` at `ys`."""
    faces: list[bmesh.types.BMFace] = []
    for ya, yb in zip(ys, ys[1:], strict=False):
        za = sz * (side_z_at(ya) + out)
        zb = sz * (side_z_at(yb) + out)
        pts = [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)]
        if sz < 0:
            pts.reverse()
        faces.append(add_quad_face(body, pts, part))
    return faces


def add_disc_x(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    r_front: float,
    r_back: float,
    depth: float,
    sides: int,
    part: str,
    *,
    facing: int = 1,
    cap: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """A beveled circular pod/bezel extruded along +X (`facing=1`) or -X (`facing=-1`)."""
    x_back = cx
    x_front = cx + facing * depth
    ring0 = [
        (x_back, cy + r_back * math.sin(t), cz + r_back * math.cos(t))
        for t in (2 * math.pi * i / sides for i in range(sides))
    ]
    ring1 = [
        (x_front, cy + r_front * math.sin(t), cz + r_front * math.cos(t))
        for t in (2 * math.pi * i / sides for i in range(sides))
    ]
    return add_loft(
        body,
        [ring0, ring1] if facing > 0 else [ring1, ring0],
        part,
        cap_start=cap and facing < 0,
        cap_end=cap and facing > 0,
        smooth=smooth,
    )


def add_circle_x(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    r: float,
    sides: int,
    part: str,
    *,
    facing: int = 1,
) -> bmesh.types.BMFace:
    """Flat circular face facing +X or -X with zero wasted side tris."""
    angles = [2 * math.pi * i / sides for i in range(sides)]
    if facing < 0:
        angles.reverse()
    pts = [(cx, cy + r * math.cos(t), cz + r * math.sin(t)) for t in angles]
    return add_quad_face(body, pts, part)


def add_tube_4(
    body: Body,
    pts_path: Sequence[Point],
    radius: float,
    part: str,
    *,
    cap_end: bool = False,
) -> list[bmesh.types.BMFace]:
    """Lean 4-sided extruded strut along a 3D polyline (sleek swan-neck mirror arms)."""
    from mathutils import Vector

    rings: list[list[Point]] = []
    n = len(pts_path)
    for i, p in enumerate(pts_path):
        pv = Vector(p)
        if i == 0:
            t = (Vector(pts_path[1]) - pv).normalized()
        elif i == n - 1:
            t = (pv - Vector(pts_path[-2])).normalized()
        else:
            t = ((Vector(pts_path[i + 1]) - pv).normalized() + (pv - Vector(pts_path[i - 1])).normalized()).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized() * radius
        v = t.cross(u).normalized() * radius
        rings.append([tuple(pv + u), tuple(pv + v), tuple(pv - u), tuple(pv - v)])
    return add_loft(body, rings, part, cap_start=False, cap_end=cap_end, smooth=False)


# ---------------------------------------------------------------------------
# Coach shell contour (clean 9-point half-section for sleek 3-tier vintage livery)
# ---------------------------------------------------------------------------

SECTION_HALF: list[tuple[float, float]] = [
    (0.36, 0.68),  # 0: underbody inner floor edge
    (0.42, 0.788), # 1: lower skirt bevel corner
    (1.18, 0.806), # 2: top of deep-blue skirt / bottom of gold stripe
    (1.32, 0.802), # 3: top of gold livery stripe
    (1.56, 0.790), # 4: window sill level
    (2.54, 0.752), # 5: window header / eave level (gentle tumblehome)
    (2.74, 0.700), # 6: lower roof shoulder curve
    (2.87, 0.575), # 7: upper roof shoulder curve
    (2.93, 0.350), # 8: roof crown edge
]


def side_z_at(y: float) -> float:
    """Half-width (+Z surface coordinate) of the main coach shell at height `y`."""
    if y <= SECTION_HALF[0][0]:
        return SECTION_HALF[0][1]
    for (y0, w0), (y1, w1) in zip(SECTION_HALF, SECTION_HALF[1:], strict=False):
        if y <= y1:
            t = (y - y0) / (y1 - y0)
            return w0 + t * (w1 - w0)
    return SECTION_HALF[-1][1]


def _shell_ring(
    x_map,
    y_scale: float = 1.0,
    y_mid: float = 1.65,
    w_scale: float = 1.0,
) -> list[Point]:
    pts: list[Point] = []
    for y, hw in SECTION_HALF:
        yy = y_mid + (y - y_mid) * y_scale
        pts.append((x_map(y), yy, hw * w_scale))
    for y, hw in reversed(SECTION_HALF):
        yy = y_mid + (y - y_mid) * y_scale
        pts.append((x_map(y), yy, -hw * w_scale))
    return pts


def _front_x(y: float, offset: float = 0.0) -> float:
    """Raked coach front profile in XY: confident vertical lower nose, gracefully raked
    panoramic windscreen, and softly rounded aerodynamic brow."""
    if y <= 1.32:
        tuck = -0.035 * max(0.0, (0.54 - y) / 0.18)
        return HALF_LENGTH + offset + tuck
    if y <= 2.38:
        t = (y - 1.32) / (2.38 - 1.32)
        return HALF_LENGTH + offset - 0.16 * t
    t = (y - 2.38) / (HEIGHT - 2.38)
    return HALF_LENGTH + offset - 0.16 - 0.18 * (t * t)


def _rear_x(y: float, offset: float = 0.0) -> float:
    """Subtle rounded vintage rear contour."""
    if y <= 0.52:
        t = (0.52 - y) / (0.52 - CLEARANCE)
        return -HALF_LENGTH + offset + 0.035 * t
    if y <= 2.50:
        return -HALF_LENGTH + offset
    t = (y - 2.50) / (HEIGHT - 2.50)
    return -HALF_LENGTH + offset + 0.14 * (t * t)


# ---------------------------------------------------------------------------
# Coach parts
# ---------------------------------------------------------------------------


def build_shell(body: Body) -> None:
    """Unified sculpted coach body loft with rounded roof crown, tumblehome sides,
    raked panoramic front nose, tucked skirt, and clean 3-tier dusk touring coach livery."""
    strip_parts: dict[int, str] = {
        0: "skirt",
        1: "skirt",
        2: "stripe",
        3: "body",
        4: "body",
        5: "body",
        6: "roof",
        7: "roof",
        8: "roof",
        9: "roof",
        10: "roof",
        11: "body",
        12: "body",
        13: "body",
        14: "stripe",
        15: "skirt",
        16: "skirt",
        17: "underbody",
    }
    strip_smooth: dict[int, bool] = {
        i: (i in (0, 5, 6, 7, 9, 10, 11, 16)) for i in range(18)
    }

    rings = [
        _shell_ring(lambda y: _rear_x(y, 0.00), y_scale=0.960, w_scale=0.88),
        _shell_ring(lambda y: _rear_x(y, 0.08), y_scale=0.992, w_scale=0.97),
        _shell_ring(lambda y: _rear_x(y, 0.22), y_scale=1.000, w_scale=1.00),
        _shell_ring(lambda y: _front_x(y, -0.22), y_scale=1.000, w_scale=1.00),
        _shell_ring(lambda y: _front_x(y, -0.08), y_scale=0.992, w_scale=0.965),
        _shell_ring(lambda y: _front_x(y, 0.00), y_scale=0.960, w_scale=0.88),
    ]
    add_loft(
        body,
        rings,
        "body",
        cap_start=True,
        cap_end=True,
        smooth=False,
        strip_parts=strip_parts,
        strip_smooth=strip_smooth,
    )

    # Fine crimson accent pinstripe beneath gold band, chrome waist rail above, lower skirt
    # chrome rub-rail, and crisp unobstructed amber/red side marker lights!
    for sz in (1, -1):
        x_end = DOOR[0] - 0.05 if sz > 0 else HALF_LENGTH - 0.12
        add_side_strip(
            body, -HALF_LENGTH + 0.09, x_end, 1.145, 1.184, -0.002, 0.008, sz, "accent",
            skip_top=True, skip_ends=True,
        )
        add_side_strip(
            body, -HALF_LENGTH + 0.09, x_end, 1.318, 1.345, -0.002, 0.011, sz, "trim",
            skip_bot=True, skip_ends=True,
        )
        add_side_strip(
            body, -1.02, 0.68, 0.395, 0.422, -0.002, 0.014, sz, "trim",
            skip_bot=True, skip_ends=True,
        )
        # Rear red lower marker & upper roof-corner markers (amber front, red rear)
        add_contoured_quad(body, -2.33, -2.23, (0.54, 0.595), 0.012, sz, "tail-light")
        add_contoured_quad(body, -2.31, -2.21, (2.63, 2.685), 0.014, sz, "tail-light")
        add_contoured_quad(body, 2.18, 2.28, (2.63, 2.685), 0.014, sz, "interior")
        # Offside (-Z) amber front turn repeater cleanly ahead of front wheel arch
        if sz < 0:
            add_contoured_quad(body, 2.04, 2.16, (0.62, 0.68), 0.012, sz, "interior")


def build_windows_and_passengers(body: Body) -> None:
    """Recessed warm glowing cabin windows following body tumblehome, upper valance & cozy seat
    headrests, beveled sill & drip-rail eaves, raked interior pillars (with crisp vertical end
    jambs!), transom vent bar, and five expressive Punland animal silhouettes."""
    x0_k, x1_k, y0, y1 = WINDOWS
    sides_cfg = [
        (1, x0_k, x1_k, 5, True),
        (-1, x0_k, 2.26, 6, False),
    ]

    for sz, x0, x1, panes, is_kerb in sides_cfg:
        def wz(y: float, out: float, _sz: int = sz) -> float:
            return _sz * (side_z_at(y) + out)

        # 1) Warm glowing window glass band
        pts_glow = [
            (x0, y0 + 0.01, wz(y0 + 0.01, 0.004)),
            (x1, y0 + 0.01, wz(y0 + 0.01, 0.004)),
            (x1, y1 - 0.01, wz(y1 - 0.01, 0.004)),
            (x0, y1 - 0.01, wz(y1 - 0.01, 0.004)),
        ]
        if sz < 0:
            pts_glow.reverse()
        add_quad_face(body, pts_glow, "window-glow")

        # Warm amber upper cabin valance & lower seat-back band
        for by0, by1 in ((y1 - 0.13, y1 - 0.01), (y0 + 0.01, y0 + 0.13)):
            pts_b = [
                (x0 + 0.01, by0, wz(by0, 0.007)),
                (x1 - 0.01, by0, wz(by0, 0.007)),
                (x1 - 0.01, by1, wz(by1, 0.007)),
                (x0 + 0.01, by1, wz(by1, 0.007)),
            ]
            if sz < 0:
                pts_b.reverse()
            add_quad_face(body, pts_b, "interior")

        # 2) Upper drip-rail eave, lower sill moulding, chrome sill rail & sliding-vent transom bar
        add_side_strip(
            body, x0 - 0.05, x1 + 0.04, y0 - 0.032, y0 + 0.022, -0.004, 0.036, sz, "pillar",
            skip_bot=True,
        )
        add_side_strip(
            body, x0 - 0.06, x1 + 0.05, y0 - 0.052, y0 - 0.032, -0.004, 0.026, sz, "trim",
            skip_top=True, skip_ends=True,
        )
        add_side_strip(
            body, x0 - 0.05, x1 + 0.04, y1 - 0.020, y1 + 0.040, -0.004, 0.040, sz, "pillar"
        )
        yt = y1 - 0.23
        add_side_strip(
            body, x0, x1, yt - 0.013, yt + 0.013, 0.005, 0.022, sz, "pillar", skip_ends=True
        )

        # 3) Raked interior pillars + crisp vertical end jambs
        rake = 0.082
        for i in range(panes + 1):
            px = x0 + (x1 - x0) * i / panes
            is_end = i in (0, panes)
            hw = 0.050 if is_end else 0.036
            shift = 0.0 if is_end else -rake
            taper = 0.0 if is_end else hw * 0.14
            add_side_strip(
                body,
                px - hw,
                px + hw,
                y0 + 0.01,
                y1 - 0.01,
                0.002,
                0.035,
                sz,
                "pillar",
                skip_top=True,
                skip_bot=True,
                top_shift_x0=shift + taper,
                top_shift_x1=shift - taper,
            )

        # 4) Expressive backlit Punland animal passenger silhouettes
        z_sil = lambda y, _sz=sz: _sz * (side_z_at(y) + 0.012)
        if is_kerb:
            _passenger_cat(body, -1.86, y0 + 0.02, z_sil, sz, "passenger")
            _seat_headrest(body, -1.10, y0 + 0.02, z_sil, sz)
            _passenger_crow(body, -0.32, y0 + 0.02, z_sil, sz, "passenger-mid")
            _passenger_hound(body, 0.46, y0 + 0.02, z_sil, sz, "passenger")
            _passenger_bunny(body, 1.24, y0 + 0.02, z_sil, sz, "passenger-mid")
        else:
            _passenger_crow(body, -1.10, y0 + 0.02, z_sil, sz, "passenger")
            _passenger_bunny(body, 0.36, y0 + 0.02, z_sil, sz, "passenger-mid")
            _passenger_driver(body, 1.88, y0 + 0.02, z_sil, sz, "pillar")


def _seat_headrest(body: Body, cx: float, y_base: float, z_fn, sz: int) -> None:
    """Cozy contoured vintage coach seat-back headrest in an unoccupied window bay."""
    poly = [
        (cx - 0.20, y_base), (cx + 0.16, y_base), (cx + 0.14, y_base + 0.26),
        (cx + 0.08, y_base + 0.33), (cx - 0.11, y_base + 0.33), (cx - 0.18, y_base + 0.26),
    ]
    add_side_polygon(body, poly, z_fn, sz, "interior")


def _passenger_cat(body: Body, cx: float, y_base: float, z_fn, sz: int, part: str) -> None:
    """Stylized Punland angular cat silhouette with cheek tufts & slightly tilted curious ears."""
    raw = [
        (-0.24, 0.00), (0.24, 0.00), (0.17, 0.16), (0.09, 0.21),
        (0.16, 0.29), (0.12, 0.33), (0.14, 0.42), (0.16, 0.59),
        (0.05, 0.48), (-0.03, 0.49), (-0.14, 0.59), (-0.11, 0.42),
        (-0.15, 0.32), (-0.12, 0.28), (-0.09, 0.21), (-0.18, 0.16),
    ]
    add_side_polygon(body, [(cx + dx, y_base + dy) for dx, dy in raw], z_fn, sz, part)


def _passenger_crow(body: Body, cx: float, y_base: float, z_fn, sz: int, part: str) -> None:
    """Stylized Punland crow silhouette in profile: sharp beak & twin swept crest plumes."""
    raw = [
        (-0.22, 0.00), (0.22, 0.00), (0.16, 0.18), (0.09, 0.27),
        (0.26, 0.34), (0.11, 0.39), (0.06, 0.48), (-0.02, 0.51),
        (-0.10, 0.60), (-0.07, 0.50), (-0.17, 0.54), (-0.10, 0.44),
        (-0.13, 0.34), (-0.10, 0.24), (-0.18, 0.16),
    ]
    add_side_polygon(body, [(cx + dx, y_base + dy) for dx, dy in raw], z_fn, sz, part)


def _passenger_hound(body: Body, cx: float, y_base: float, z_fn, sz: int, part: str) -> None:
    """Expressive floppy-eared hound traveler with rounded brow, perky nose & ear notch."""
    raw = [
        (-0.24, 0.00), (0.23, 0.00), (0.17, 0.16), (0.10, 0.23),
        (0.24, 0.28), (0.25, 0.35), (0.20, 0.39), (0.11, 0.41),
        (0.06, 0.50), (-0.03, 0.53), (-0.11, 0.49), (-0.19, 0.39),
        (-0.21, 0.21), (-0.13, 0.20), (-0.11, 0.27), (-0.11, 0.20),
        (-0.19, 0.15),
    ]
    add_side_polygon(body, [(cx + dx, y_base + dy) for dx, dy in raw], z_fn, sz, part)


def _passenger_bunny(body: Body, cx: float, y_base: float, z_fn, sz: int, part: str) -> None:
    """Charming Punland hare/rabbit passenger with tapered upright ear & softly folded front ear."""
    raw = [
        (-0.22, 0.00), (0.22, 0.00), (0.17, 0.16), (0.09, 0.21),
        (0.16, 0.29), (0.14, 0.36), (0.09, 0.42),
        (0.14, 0.51), (0.20, 0.47), (0.23, 0.51), (0.16, 0.57), (0.04, 0.46),
        (-0.01, 0.65), (-0.06, 0.67), (-0.09, 0.61), (-0.08, 0.44),
        (-0.13, 0.33), (-0.09, 0.21), (-0.17, 0.16),
    ]
    add_side_polygon(body, [(cx + dx, y_base + dy) for dx, dy in raw], z_fn, sz, part)


def _passenger_driver(body: Body, cx: float, y_base: float, z_fn, sz: int, part: str) -> None:
    """Coach driver silhouette wearing a classic peaked transport cap."""
    raw = [
        (-0.20, 0.00), (0.18, 0.00), (0.14, 0.18), (0.10, 0.26),
        (0.12, 0.38), (0.23, 0.42), (0.12, 0.46), (0.08, 0.53),
        (-0.11, 0.51), (-0.12, 0.36), (-0.10, 0.22), (-0.18, 0.15),
    ]
    add_side_polygon(body, [(cx + dx, y_base + dy) for dx, dy in raw], z_fn, sz, part)


def build_door_and_hatches(body: Body) -> None:
    """Kerb-side (+Z) folding coach door contoured across the belly knee (`y = 1.18`), with deep
    coach-green leaves, recessed dark frame, twin glass panes + warm amber top transom, chrome
    kick & waist bars, brass door push-rails, flush boarding step, and vertical brass grab rail.
    Plus 3 symmetrically spaced under-floor luggage locker bay hatches on both sides."""
    dx0, dx1, dy0, dy1 = DOOR
    mid_x = (dx0 + dx1) / 2
    door_ys = (dy0, 1.18, dy1)
    glass_ys = (1.06, 1.18, dy1 - 0.25)

    # 1) Recessed coach-green door backing panel
    add_contoured_quad(body, dx0, dx1, door_ys, 0.017, 1, "door")

    # 2) Outer dark door surround frame (left post, right post, top header, centre seal)
    fw = 0.032
    add_contoured_strip(body, dx0 - fw, dx0, door_ys, -0.002, 0.036, 1, "pillar", skip_top=True, skip_bot=True)
    add_contoured_strip(body, dx1, dx1 + fw, door_ys, -0.002, 0.036, 1, "pillar", skip_top=True, skip_bot=True)
    add_side_strip(body, dx0 - fw, dx1 + fw, dy1, dy1 + 0.042, -0.002, 0.040, 1, "pillar")
    add_contoured_strip(body, mid_x - 0.015, mid_x + 0.015, door_ys, 0.014, 0.030, 1, "pillar", skip_top=True, skip_bot=True)
    # Chrome door waist bar, lower kick-plate accent, and brass interior push-bars across glass
    add_side_strip(body, dx0 + 0.02, dx1 - 0.02, 0.99, 1.03, 0.016, 0.025, 1, "trim", skip_bot=True, skip_ends=True)
    add_contoured_quad(body, dx0 + 0.03, dx1 - 0.03, (0.49, 0.525), 0.021, 1, "trim")
    add_contoured_quad(body, dx0 + 0.055, mid_x - 0.035, (1.42, 1.455), 0.026, 1, "brass")
    add_contoured_quad(body, mid_x + 0.035, dx1 - 0.055, (1.42, 1.455), 0.026, 1, "brass")

    # 3) Twin tall dusk-blue door leaf windows + warm glowing upper transom panes
    for gx0, gx1 in ((dx0 + 0.042, mid_x - 0.022), (mid_x + 0.022, dx1 - 0.042)):
        add_contoured_quad(body, gx0, gx1, glass_ys, 0.022, 1, "windscreen")
        add_contoured_quad(body, gx0, gx1, (dy1 - 0.23, dy1 - 0.045), 0.022, 1, "window-glow")

    # 4) Boarding step cleanly aligned with bumper line (y=0.37..0.44) & brass boarding grab rail
    add_side_strip(body, dx0 - 0.03, dx1 + 0.03, 0.37, dy0 + 0.006, -0.01, 0.038, 1, "trim", skip_bot=True)
    add_side_strip(body, dx0 - 0.082, dx0 - 0.056, 0.96, 1.44, 0.004, 0.038, 1, "brass")

    # 5) Three evenly spaced 0.50 m under-floor luggage bay locker hatches cleanly clear of both arches
    hatch_spans = ((-0.98, -0.48), (-0.42, 0.08), (0.14, 0.64))
    for sz in (1, -1):
        for hx0, hx1 in hatch_spans:
            pts_seam = [
                (hx0, 0.45, sz * (side_z_at(0.45) + 0.004)),
                (hx1, 0.45, sz * (side_z_at(0.45) + 0.004)),
                (hx1, 1.06, sz * (side_z_at(1.06) + 0.004)),
                (hx0, 1.06, sz * (side_z_at(1.06) + 0.004)),
            ]
            if sz < 0:
                pts_seam.reverse()
            add_quad_face(body, pts_seam, "pillar")
            add_side_strip(body, hx0 + 0.016, hx1 - 0.016, 0.468, 1.042, 0.004, 0.016, sz, "skirt", skip_bot=True)
            hmx = (hx0 + hx1) / 2
            add_side_strip(
                body, hmx - 0.052, hmx + 0.052, 0.555, 0.592, 0.014, 0.026, sz, "trim",
                skip_bot=True, skip_ends=True,
            )


def build_front_and_rear(body: Body) -> None:
    """Expressive front fascia (+X) and detailed rear fascia (-X) with seamless wrap-around
    bumpers, swan-neck mirrors, chrome-rimmed sun visor, and rear-window passenger silhouette."""

    def _raked_panel(
        y0: float,
        y1: float,
        hw: float,
        out0: float,
        out1: float,
        part: str,
        *,
        skip_tb: bool = False,
    ):
        x_b0, x_b1 = _front_x(y0, out0), _front_x(y0, out1)
        x_t0, x_t1 = _front_x(y1, out0), _front_x(y1, out1)
        bm = body.bm
        pts = [
            (x_b0, y0, -hw), (x_b0, y0, hw), (x_t0, y1, hw), (x_t0, y1, -hw),
            (x_b1, y0, -hw), (x_b1, y0, hw), (x_t1, y1, hw), (x_t1, y1, -hw),
        ]
        v = [bm.verts.new(blender(p)) for p in pts]
        faces = [
            bm.faces.new((v[4], v[7], v[6], v[5])),
            bm.faces.new((v[1], v[5], v[6], v[2])),
            bm.faces.new((v[0], v[3], v[7], v[4])),
        ]
        if not skip_tb:
            faces.append(bm.faces.new((v[0], v[4], v[5], v[1])))
            faces.append(bm.faces.new((v[3], v[2], v[6], v[7])))
        return _paint_faces(body, faces, part, smooth=False, recalc=False)

    # --- FRONT FASCIA (+X) ---------------------------------------------------
    ws_y0, ws_y1, ws_hw = 1.40, 2.30, 0.66
    _raked_panel(ws_y0 - 0.04, ws_y1 + 0.04, ws_hw + 0.04, -0.04, 0.015, "pillar")
    add_quad_face(
        body,
        [
            (_front_x(ws_y0, 0.018), ws_y0, -ws_hw),
            (_front_x(ws_y1, 0.018), ws_y1, -ws_hw),
            (_front_x(ws_y1, 0.018), ws_y1, ws_hw),
            (_front_x(ws_y0, 0.018), ws_y0, ws_hw),
        ],
        "windscreen",
    )
    _raked_panel(ws_y0 - 0.01, ws_y1 + 0.01, 0.020, 0.00, 0.028, "pillar", skip_tb=True)
    # Dual travel-poster diagonal reflection streaks on the panoramic windscreen
    for z_b0, z_b1, z_t0, z_t1 in ((-0.48, -0.35, -0.22, -0.09), (-0.28, -0.23, -0.02, 0.03)):
        add_quad_face(
            body,
            [
                (_front_x(1.48, 0.022), 1.48, z_b0),
                (_front_x(2.20, 0.022), 2.20, z_t0),
                (_front_x(2.20, 0.022), 2.20, z_t1),
                (_front_x(1.48, 0.022), 1.48, z_b1),
            ],
            "glass-sheen",
        )
    # Angled twin windscreen wiper blades resting diagonally across lower glass
    for z0_w, z1_w, y_tip in ((0.06, 0.48, 1.57), (-0.54, -0.12, 1.57)):
        add_quad_face(
            body,
            [
                (_front_x(1.42, 0.025), 1.42, z0_w),
                (_front_x(1.454, 0.025), 1.454, z0_w),
                (_front_x(y_tip + 0.034, 0.025), y_tip + 0.034, z1_w),
                (_front_x(y_tip, 0.025), y_tip, z1_w),
            ],
            "pillar",
        )

    # Sporty downward-angled vintage sun visor with coach-blue top, chrome edge & dark underside
    bm = body.bm
    xv_b = _front_x(2.34, -0.01)
    xv_f = _front_x(2.34, 0.11)
    v_pts = [
        (xv_b, 2.33, -0.70), (xv_b, 2.33, 0.70), (xv_b, 2.375, 0.70), (xv_b, 2.375, -0.70),
        (xv_f, 2.30, -0.66), (xv_f, 2.30, 0.66), (xv_f, 2.330, 0.66), (xv_f, 2.330, -0.66),
    ]
    vv = [bm.verts.new(blender(p)) for p in v_pts]
    f_lip = bm.faces.new((vv[4], vv[7], vv[6], vv[5]))
    f_top = bm.faces.new((vv[3], vv[2], vv[6], vv[7]))
    f_bot = bm.faces.new((vv[0], vv[4], vv[5], vv[1]))
    f_s1 = bm.faces.new((vv[1], vv[5], vv[6], vv[2]))
    f_s2 = bm.faces.new((vv[0], vv[3], vv[7], vv[4]))
    _paint_faces(body, [f_lip], "trim", smooth=False, recalc=False)
    _paint_faces(body, [f_top, f_s1, f_s2], "body", smooth=False, recalc=False)
    _paint_faces(body, [f_bot], "door", smooth=False, recalc=False)

    # Raised sculpted Destination Blind box over the sun visor
    _raked_panel(2.41, 2.68, 0.56, -0.04, 0.040, "pillar")
    add_quad_face(
        body,
        [
            (_front_x(2.445, 0.044), 2.445, -0.51),
            (_front_x(2.645, 0.044), 2.645, -0.51),
            (_front_x(2.645, 0.044), 2.645, 0.51),
            (_front_x(2.445, 0.044), 2.445, 0.51),
        ],
        "stripe",
    )
    for z0_b, z1_b in ((-0.42, -0.20), (-0.14, 0.16), (0.22, 0.42)):
        add_quad_face(
            body,
            [
                (_front_x(2.52, 0.048), 2.52, z0_b),
                (_front_x(2.57, 0.048), 2.57, z0_b),
                (_front_x(2.57, 0.048), 2.57, z1_b),
                (_front_x(2.52, 0.048), 2.52, z1_b),
            ],
            "pillar",
        )

    # Wrapped front gold, crimson & chrome livery belt seamlessly across nose below windscreen
    gx = HALF_LENGTH
    add_box(body, (gx - 0.04, 1.20, -0.73), (gx + 0.012, 1.31, 0.73), "stripe", skip=("x-", "y+", "y-"))
    add_box(body, (gx - 0.04, 1.165, -0.73), (gx + 0.010, 1.20, 0.73), "accent", skip=("x-", "y+"))
    add_box(body, (gx - 0.04, 1.31, -0.73), (gx + 0.014, 1.335, 0.73), "trim", skip=("x-", "y-"))

    # Classic horizontal chrome radiator grille + central winged Punland coach emblem
    add_box(body, (gx - 0.04, 0.60, -0.34), (gx + 0.018, 1.04, 0.34), "pillar", skip=("x-", "y-"))
    for gy in (0.69, 0.81, 0.93):
        add_box(body, (gx + 0.005, gy, -0.30), (gx + 0.030, gy + 0.032, 0.30), "trim", skip=("x-", "z-", "z+"))
    add_box(body, (gx - 0.01, 1.09, -0.17), (gx + 0.025, 1.145, 0.17), "brass", skip=("x-",))
    add_box(body, (gx + 0.005, 1.07, -0.06), (gx + 0.032, 1.165, 0.06), "accent", skip=("x-",))

    # Smooth 10-sided sculpted twin round headlamps + framed amber turn indicators
    for sz in (-1, 1):
        hz = sz * 0.54
        add_disc_x(body, gx - 0.03, 0.82, hz, 0.102, 0.122, 0.062, 10, "trim", facing=1, cap=False)
        add_circle_x(body, gx + 0.034, 0.82, hz, 0.092, 10, "headlight", facing=1)
        add_box(body, (gx - 0.02, 0.945, hz - 0.064), (gx + 0.026, 1.022, hz + 0.064), "pillar", skip=("x-", "y-"))
        add_quad_face(
            body,
            [
                (gx + 0.030, 0.958, hz - 0.050),
                (gx + 0.030, 1.010, hz - 0.050),
                (gx + 0.030, 1.010, hz + 0.050),
                (gx + 0.030, 0.958, hz + 0.050),
            ],
            "interior",
        )

    # Seamless flush wrap-around front bumper (full width ±0.825 + flush side cheeks!)
    add_box(body, (gx - 0.04, 0.37, -0.825), (gx + 0.066, 0.52, 0.825), "trim", skip=("x-", "y-"))
    add_box(body, (gx + 0.03, 0.415, -0.78), (gx + 0.078, 0.475, 0.78), "bumper-rubber", skip=("x-", "z-", "z+"))
    for sz in (-1, 1):
        za, zb = sz * 0.74, sz * 0.825
        add_box(
            body,
            (gx - 0.19, 0.37, min(za, zb)),
            (gx - 0.04, 0.52, max(za, zb)),
            "trim",
            skip=("x+", "y-", "z-" if sz > 0 else "z+"),
        )
    add_box(body, (gx + 0.060, 0.39, -0.22), (gx + 0.086, 0.50, 0.22), "pillar", skip=("x-", "y-"))
    add_quad_face(
        body,
        [(gx + 0.090, 0.405, -0.195), (gx + 0.090, 0.485, -0.195), (gx + 0.090, 0.485, 0.195), (gx + 0.090, 0.405, 0.195)],
        "plate",
    )
    add_quad_face(
        body,
        [(gx + 0.093, 0.432, -0.14), (gx + 0.093, 0.458, -0.14), (gx + 0.093, 0.458, 0.14), (gx + 0.093, 0.432, 0.14)],
        "pillar",
    )

    # Sleek 2-segment swan-neck coach wing mirrors anchored cleanly on front A-pillars
    for sz in (-1, 1):
        add_tube_4(
            body,
            [
                (gx - 0.14, 2.05, sz * 0.73),
                (gx + 0.062, 2.10, sz * 0.855),
                (gx + 0.062, 1.98, sz * 0.855),
            ],
            0.013,
            "hub",
        )
        add_box(
            body,
            (gx + 0.03, 1.74, min(sz * 0.818, sz * 0.892)),
            (gx + 0.094, 2.02, max(sz * 0.818, sz * 0.892)),
            "pillar",
        )
        add_quad_face(
            body,
            [
                (gx + 0.026, 1.77, sz * 0.828),
                (gx + 0.026, 1.99, sz * 0.828),
                (gx + 0.026, 1.99, sz * 0.882),
                (gx + 0.026, 1.77, sz * 0.882),
            ][:: (-1 if sz > 0 else 1)],
            "trim",
        )

    # 3 subtle roof brow clearance marker lights above destination blind
    for mz in (-0.44, 0.0, 0.44):
        mx = _front_x(2.76, 0.01)
        add_box(body, (mx - 0.02, 2.735, mz - 0.040), (mx + 0.026, 2.780, mz + 0.040), "headlight", skip=("x-", "y-"))

    # --- REAR FASCIA (-X) ----------------------------------------------------
    rx = -HALF_LENGTH
    add_box(body, (rx - 0.018, 1.56, -0.60), (rx + 0.05, 2.38, 0.60), "pillar", skip=("x+", "y-"))
    add_quad_face(
        body,
        [(rx - 0.022, 1.62, -0.54), (rx - 0.022, 1.62, 0.54), (rx - 0.022, 2.32, 0.54), (rx - 0.022, 2.32, -0.54)],
        "window-glow",
    )
    # Warm cabin upper valance & lower rear bench seat inside rear window
    for ry0, ry1 in ((2.18, 2.31), (1.62, 1.77)):
        add_quad_face(
            body,
            [(rx - 0.025, ry0, -0.53), (rx - 0.025, ry0, 0.53), (rx - 0.025, ry1, 0.53), (rx - 0.025, ry1, -0.53)],
            "interior",
        )
    # Charming Easter egg: back-row Punland cat silhouette peeking through the glowing rear glass!
    rear_cat = [
        (0.06, 1.62), (0.38, 1.62), (0.33, 1.76), (0.28, 1.84),
        (0.32, 1.98), (0.34, 2.10), (0.25, 2.01), (0.19, 2.01),
        (0.10, 2.10), (0.12, 1.98), (0.16, 1.84), (0.11, 1.76),
    ]
    add_rear_polygon(body, rear_cat, rx - 0.028, "passenger")

    # Twin high-level rear roof corner brake/marker lamps balancing the front brow
    for mz in (-0.48, 0.48):
        add_quad_face(
            body,
            [(rx - 0.008, 2.63, mz - 0.055), (rx - 0.008, 2.63, mz + 0.055), (rx - 0.008, 2.69, mz + 0.055), (rx - 0.008, 2.69, mz - 0.055)],
            "tail-light",
        )
    # Seamless rear livery stripe + fine crimson accent + chrome belt rail wrap
    add_box(body, (rx - 0.012, 1.20, -0.74), (rx + 0.05, 1.31, 0.74), "stripe", skip=("x+", "y+", "y-"))
    add_box(body, (rx - 0.010, 1.165, -0.74), (rx + 0.05, 1.20, 0.74), "accent", skip=("x+", "y+"))
    add_box(body, (rx - 0.014, 1.31, -0.74), (rx + 0.05, 1.335, 0.74), "trim", skip=("x+", "y-"))
    # Rear engine compartment louver bay
    add_box(body, (rx - 0.018, 0.60, -0.42), (rx + 0.05, 1.06, 0.42), "pillar", skip=("x+", "y-"))
    for ey in (0.68, 0.80, 0.92):
        add_quad_face(
            body,
            [(rx - 0.024, ey, -0.37), (rx - 0.024, ey, 0.37), (rx - 0.024, ey + 0.036, 0.37), (rx - 0.024, ey + 0.036, -0.37)],
            "skirt",
        )
    # Twin vertical tail-light clusters (red brake + amber indicator)
    for sz in (-1, 1):
        tz = sz * 0.57
        add_box(body, (rx - 0.028, 0.64, tz - 0.072), (rx + 0.04, 1.04, tz + 0.072), "pillar", skip=("x+", "y-"))
        add_quad_face(
            body,
            [(rx - 0.032, 0.67, tz - 0.052), (rx - 0.032, 0.67, tz + 0.052), (rx - 0.032, 0.89, tz + 0.052), (rx - 0.032, 0.89, tz - 0.052)],
            "tail-light",
        )
        add_quad_face(
            body,
            [(rx - 0.032, 0.91, tz - 0.052), (rx - 0.032, 0.91, tz + 0.052), (rx - 0.032, 1.01, tz + 0.052), (rx - 0.032, 1.01, tz - 0.052)],
            "interior",
        )
    # Seamless flush wrap-around rear bumper + framed rear number plate + exhaust pipe
    add_box(body, (rx - 0.066, 0.37, -0.825), (rx + 0.04, 0.52, 0.825), "trim", skip=("x+", "y-"))
    add_box(body, (rx - 0.078, 0.415, -0.78), (rx - 0.03, 0.475, 0.78), "bumper-rubber", skip=("x+", "z-", "z+"))
    for sz in (-1, 1):
        za, zb = sz * 0.74, sz * 0.825
        add_box(
            body,
            (rx + 0.04, 0.37, min(za, zb)),
            (rx + 0.19, 0.52, max(za, zb)),
            "trim",
            skip=("x-", "y-", "z-" if sz > 0 else "z+"),
        )
    add_quad_face(
        body,
        [(rx - 0.022, 1.075, -0.21), (rx - 0.022, 1.075, 0.21), (rx - 0.022, 1.185, 0.21), (rx - 0.022, 1.185, -0.21)],
        "pillar",
    )
    add_quad_face(
        body,
        [(rx - 0.026, 1.09, -0.19), (rx - 0.026, 1.09, 0.19), (rx - 0.026, 1.17, 0.19), (rx - 0.026, 1.17, -0.19)],
        "plate",
    )
    add_quad_face(
        body,
        [(rx - 0.029, 1.118, -0.135), (rx - 0.029, 1.118, 0.135), (rx - 0.029, 1.142, 0.135), (rx - 0.029, 1.142, -0.135)],
        "pillar",
    )
    add_disc_x(body, rx + 0.08, 0.29, -0.50, 0.038, 0.038, 0.20, 6, "hub", facing=-1)


def build_roof_details(body: Body) -> None:
    """Sleek low-profile vintage roof AC unit with chrome side louvers & two roof skylight hatches
    (max height strictly 3.00 m)."""
    y_base = 2.90
    y_top = 3.00
    pod_rings = [
        [(-1.62, y_base, 0.38), (-1.62, y_base, -0.38), (0.04, y_base, -0.38), (0.04, y_base, 0.38)],
        [(-1.45, y_top, 0.30), (-1.45, y_top, -0.30), (-0.14, y_top, -0.30), (-0.14, y_top, 0.30)],
    ]
    add_loft(body, pod_rings, "rim", cap_start=False, cap_end=True, smooth=False)
    for sz in (1, -1):
        za, zb = sz * 0.33, sz * 0.37
        pts = [
            (-1.38, y_base + 0.03, zb), (-0.20, y_base + 0.03, zb),
            (-0.20, y_base + 0.068, za), (-1.38, y_base + 0.068, za),
        ]
        if sz < 0:
            pts.reverse()
        add_quad_face(body, pts, "trim")

    for vx in (-1.96, 0.86):
        v_rings = [
            [(vx - 0.23, y_base, 0.27), (vx - 0.23, y_base, -0.27), (vx + 0.23, y_base, -0.27), (vx + 0.23, y_base, 0.27)],
            [(vx - 0.18, y_base + 0.055, 0.22), (vx - 0.18, y_base + 0.055, -0.22), (vx + 0.18, y_base + 0.055, -0.22), (vx + 0.18, y_base + 0.055, 0.22)],
        ]
        add_loft(body, v_rings, "roof", cap_start=False, cap_end=True, smooth=False)


def build_wheels_and_arches(body: Body) -> None:
    """Four separate, 3D-sculpted wheels resting at exact y = 0.000, housed inside smooth 9-segment
    semicircular flared fender arches with dark recessed wheel-well backing, continuous watertight
    dished steel rim + domed chrome hubcap + flush brass center medallion."""
    tyre_w = 0.23
    z_out = HALF_WIDTH + 0.025
    z_in = z_out - tyre_w
    sides = 14
    hub_sides = 10
    phase = math.pi / sides  # Vertex i=10 at exact -90° -> min_y = 0.0000!

    for ax in AXLES:
        add_box(
            body,
            (ax - 0.07, WHEEL_R - 0.07, -z_in),
            (ax + 0.07, WHEEL_R + 0.07, z_in),
            "underbody",
            skip=("z-", "z+"),
        )

        for sz in (1, -1):
            # --- 1) Smooth 9-segment semicircular flared fender arch + dark wheel-well backing ---
            arch_r_in = WHEEL_R + 0.048
            arch_r_out = WHEEL_R + 0.116
            arch_segs = 9
            well_segs = 6
            well_poly = [
                (ax + arch_r_in * math.cos(t), max(CLEARANCE, WHEEL_R + arch_r_in * math.sin(t)))
                for t in (math.pi * i / well_segs for i in range(well_segs + 1))
            ]
            add_side_polygon(
                body,
                well_poly,
                lambda y, _sz=sz: _sz * (side_z_at(y) + 0.004),
                sz,
                "underbody",
            )

            z_fl_in = sz * (HALF_WIDTH - 0.005)
            z_fl_out = sz * (HALF_WIDTH + 0.048)
            bm = body.bm
            arch_faces: list[bmesh.types.BMFace] = []
            prev_ring = None
            for i in range(arch_segs + 1):
                ang = math.radians(-8 + 196 * i / arch_segs)
                ca, sa = math.cos(ang), math.sin(ang)
                yi = max(CLEARANCE, WHEEL_R + arch_r_in * sa)
                yo = max(CLEARANCE, WHEEL_R + arch_r_out * sa)
                xi = ax + arch_r_in * ca
                xo = ax + arch_r_out * ca
                cur = [
                    bm.verts.new(blender((xi, yi, z_fl_out))),
                    bm.verts.new(blender((xo, yo, z_fl_out - sz * 0.010))),
                    bm.verts.new(blender((xo, yo, z_fl_in))),
                ]
                if prev_ring is not None:
                    for k in range(2):
                        if sz > 0:
                            arch_faces.append(bm.faces.new((prev_ring[k], prev_ring[k + 1], cur[k + 1], cur[k])))
                        else:
                            arch_faces.append(bm.faces.new((prev_ring[k + 1], prev_ring[k], cur[k], cur[k + 1])))
                prev_ring = cur
            _paint_faces(body, arch_faces, "bumper-rubber", smooth=True, recalc=True)

            # --- 2) Sculpted 3D Tyre (14-sided smooth beveled profile) ---
            def _wheel_ring(r: float, z: float, n: int = sides, ph: float = phase) -> list[Point]:
                return [
                    (ax + r * math.cos(ph + t), WHEEL_R + r * math.sin(ph + t), sz * z)
                    for t in (2 * math.pi * i / n for i in range(n))
                ]

            tyre_rings = [
                _wheel_ring(0.245, z_out - 0.022),
                _wheel_ring(0.415, z_out),
                _wheel_ring(WHEEL_R, z_out - 0.032),
                _wheel_ring(WHEEL_R, z_in),
            ]
            if sz < 0:
                tyre_rings.reverse()
            add_loft(body, tyre_rings, "tyre", cap_start=sz < 0, cap_end=sz > 0, smooth=True)

            # --- 3) Continuous watertight steel dish + domed chrome hubcap + brass medallion ---
            hub_rings = [
                _wheel_ring(0.252, z_out - 0.020, hub_sides, 0.0),
                _wheel_ring(0.154, z_out - 0.042, hub_sides, 0.0),
                _wheel_ring(0.054, z_out + 0.014, hub_sides, 0.0),
            ]
            if sz < 0:
                hub_rings.reverse()
                add_loft(
                    body,
                    hub_rings,
                    "trim",
                    cap_start=True,
                    cap_end=False,
                    smooth=True,
                    ring_parts={0: "trim", 1: "rim"},
                    cap_start_part="brass",
                )
            else:
                add_loft(
                    body,
                    hub_rings,
                    "trim",
                    cap_start=False,
                    cap_end=True,
                    smooth=True,
                    ring_parts={0: "rim", 1: "trim"},
                    cap_end_part="brass",
                )


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    body = Body({part: material(part, hex_colour) for part, hex_colour in COLOURS.items()})
    build_shell(body)
    build_windows_and_passengers(body)
    build_door_and_hatches(body)
    build_front_and_rear(body)
    build_roof_details(body)
    build_wheels_and_arches(body)
    coach = body.finish("coach")
    # Front from +X to +Z (glTF): a quarter turn about Blender's Z, glTF +Z being Blender -Y.
    quarter = Matrix.Rotation(math.radians(-90), 4, "Z")
    coach.data.transform(quarter)
    export_glb(os.path.abspath(args.out))
    # The previews show it side-on, as it drives in.
    coach.data.transform(quarter.inverted())
    if args.previews:
        from lib.preview import object_previews

        object_previews(coach, os.path.abspath(args.previews), 5.5, "coach-station", "coach")


main()
