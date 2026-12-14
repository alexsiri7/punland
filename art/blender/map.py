"""The Map room: Punland seen from above as a charming illustrated 3D city map and pop-up dusk
diorama. docs/design/rooms/map.svg and frontend/src/content/rooms/map.json fix the layout: the
unfolded cream parchment map with its dark streets, winding River Pun, inlaid brass compass rose,
destination target plazas and miniature Punland landmarks beside the four pin spots (Coach Station,
The Three Crows, High Street, Mayor's Office), the hazy uncharted northern street quarter
(`hit_streets`), the sculpted vintage close tab (`hit_close`) on the right, and a pop-up 3D
miniature diorama skyline of Punland stepping back through STYLE.md's poster depth ramp against an
indie dusk travel-poster sky crowned by a vintage PUNLAND map cartouche. Every pinned place has its
miniature as `hit_<hotspot>` (the renderer draws it only while its pin is on the map), and `cam_main`
looks down on the town from high up at 48 degrees, with `character_scale` making Paws small on it.

    blender -b --factory-startup --python art/blender/map.py -- \\
        --out frontend/public/models/scenes/map.glb \\
        [--previews docs/screenshots/blender/map]

Built from scratch every run, in glTF axes, metres, placed through `cam_main` (lib/scene.py).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room


def _lerp_hex(a: str, b: str, t: float) -> str:
    """Linearly interpolates two sRGB `#RRGGBB` hex colours."""
    t = max(0.0, min(1.0, t))
    ra, ga, ba = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    rb, gb, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    r = round(ra + (rb - ra) * t)
    g = round(ga + (gb - ga) * t)
    bl = round(ba + (bb - ba) * t)
    return f"#{r:02X}{g:02X}{bl:02X}"


def _sky_gradient_hex(t: float) -> str:
    """STYLE.md sky gradient: dusk blue (#2E3A52) -> haze violet (#6E6478) at 60% -> horizon clay (#C98A6C)."""
    if t <= 0.6:
        return _lerp_hex("#2E3A52", "#6E6478", t / 0.6)
    return _lerp_hex("#6E6478", "#C98A6C", (t - 0.6) / 0.4)


SKY_BANDS = 20

# Palette strictly derived from docs/design/STYLE.md, frontend/src/presentation/theme.ts,
# docs/design/rooms/map.svg, and the sibling Punland rooms (opening, coach-station, high-street).
COLOURS: dict[str, str] = {
    # Parchment map folio & cartographic table
    "paper": "#D9CDB4",            # STYLE.md Flyer paper: warm map parchment
    "paper-light": "#E8E4DC",      # STYLE.md UI text: crisp cream highlights & border ticks
    "paper-fold": "#CFC3A8",       # Subtle warm folded panel tone
    "paper-crease": "#B8AA8E",     # Pressed fold crease valley
    "paper-block": "#C8B99D",      # Low-relief cartographic building lot tint
    "paper-lot": "#BCAE94",        # Inner engraved lot detail
    "table-wood": "#4A3A30",       # Warm walnut map plinth
    "table-trim": "#2A1C1A",       # STYLE.md Ink: dark timber bevel & map neatline
    # Streets, plazas & stone embankments
    "road": "#2F2D35",             # STYLE.md Road: slate mapped avenues
    "pavement": "#5E5A62",         # STYLE.md Pavement: street verges & plazas
    "kerb": "#4A464E",             # STYLE.md Kerb: stone trim & shadow kerbs
    "stone": "#A89F8E",            # Warm limestone coping, viaducts & bridges
    "stone-warm": "#C2B69F",       # Sunlit classical stone walls (Town Hall)
    "stone-shade": "#877F73",      # Recessed arch undersides & masonry embankments
    "stone-deep": "#6C6660",       # Deep shaded embankment blind arches
    "slate": "#3A3C46",            # STYLE.md Slot edge: pitched roofs & ironwork
    "slate-dark": "#26272E",       # STYLE.md Slot: dark roof trim & chimneys
    # River Pun & parks
    "river": "#5FA39A",            # STYLE.md Spray teal: winding River Pun
    "river-deep": "#3D6E6B",       # Shaded deep canal channel & under-arch water
    "river-foam": "#CFE2DC",       # Subtle cartographic water ripples
    "river-glint": "#DEC58C",      # Soft golden dusk light reflection on canal water
    "leaf": "#3E5E44",             # STYLE.md Leaf: parks & miniature tree crowns
    "leaf-light": "#527858",       # Sunlit park lawn & upper tree clusters
    "stem": "#2F4A36",             # STYLE.md Stem: deep foliage & hedges
    "trunk": "#5A332D",            # STYLE.md Brick shade: miniature tree trunks
    # Uncharted blank streets (hit_streets)
    "haze": "#6E6478",             # STYLE.md Haze violet: uncharted northern district
    "haze-street": "#564E63",      # Blank uncharted street channels
    "haze-block": "#7C748C",       # Uncharted monochrome miniature houses
    "haze-roof": "#5D576E",        # Uncharted misty roofs
    "haze-mist": "#9B93AA",        # Stylized cartographic mist ribbons & dotted border
    # Miniature Punland landmarks & diorama buildings
    "facade": "#96805F",           # Victorian ochre-sandstone pub & shop facades
    "facade-warm": "#B49B74",      # Sunlit sandstone trim & Music Hall drum
    "brick": "#6E4038",            # STYLE.md Brick: townhouses & warehouses
    "brick-shade": "#5A332D",      # STYLE.md Brick shade: deep brick gables
    "shopfront": "#23382F",        # Racing green pub & music shop fronts
    "fascia": "#1A2822",           # Deep racing green close tab & cartouche ribbon
    "fascia-deep": "#142019",      # Recessed tab panels & ribbon shadow folds
    "hall": "#4A4A5E",             # STYLE.md Skyline: Coach Station Art-Deco hall
    "coach-blue": "#46607E",       # Punland coach body blue
    "dome-teal": "#5FA39A",        # Verdigris copper dome on Music Hall & Town Hall
    # Warm lights, brass & accents
    "window-glow": "#E8B566",      # STYLE.md Window glow: warm amber interiors
    "bulb": "#FFE3A0",             # STYLE.md String-light bulb: bright highlights & moon
    "sign-gold": "#E3C58A",        # STYLE.md Sign gold: lettering, compass star & trim
    "brass": "#C99A54",            # STYLE.md Lamp amber: brass bezels, dome finials & clasp
    "poster-red": "#C8483B",       # STYLE.md Poster red: close tab banner, awnings & tram
    "poster-violet": "#8A7FA8",    # STYLE.md Poster violet: subtle accent roofs & mist
    "ink": "#2A1C1A",              # STYLE.md Ink: dark architectural lines
    # Dusk sky & clouds
    "dusk": "#2E3A52",             # STYLE.md Dusk blue
    "horizon": "#C98A6C",          # STYLE.md Horizon clay
    "cloud-warm": "#C8957E",       # Warm dusk-lit lower cloud wisp
    "cloud-mid": "#8D798E",        # Haze-violet mid cloud wisp
    "cloud-cool": "#4F5670",       # Upper dusk cloud layer
}

for _band in range(SKY_BANDS):
    COLOURS[f"sky-{_band}"] = _sky_gradient_hex((_band + 0.5) / SKY_BANDS)


# ---------------------------------------------------------------------------
# Sculpted BMesh builders writing directly into lib.build.Body
# ---------------------------------------------------------------------------


def _slot(body: Body, part: str) -> int:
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
    idx = _slot(body, part)
    for f in faces:
        f.material_index = idx
        f.smooth = smooth
    if recalc and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def _create_cube_mat(
    body: Body,
    mat: Matrix,
    part: str,
    *,
    bevel: float = 0.0,
    max_dim: float = 1.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    ret = bmesh.ops.create_cube(body.bm, size=1.0, matrix=mat)
    vset = set(ret["verts"])
    faces = [f for f in body.bm.faces if all(v in vset for v in f.verts)]
    _paint(body, faces, part, smooth=smooth, recalc=False)
    if bevel > 0.0:
        edges = [e for e in body.bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        b_ret = bmesh.ops.bevel(
            body.bm,
            geom=edges,
            offset=min(bevel, max_dim * 0.44),
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = list({f for v in b_ret["verts"] for f in v.link_faces if f.is_valid})
    return _paint(body, faces, part, smooth=smooth, recalc=True)


def add_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    sx, sy, sz = max(1e-5, x1 - x0), max(1e-5, y1 - y0), max(1e-5, z1 - z0)
    mat = Matrix.Translation(blender((cx, cy, cz))) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    return _create_cube_mat(
        body, mat, part, bevel=bevel, max_dim=min(sx, sy, sz), segments=segments, smooth=smooth
    )


def add_rot_box(
    body: Body,
    centre: Point,
    size: Point,
    rot_xyz_deg: tuple[float, float, float],
    part: str,
    *,
    bevel: float = 0.0,
    segments: int = 1,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    sx, sy, sz = max(1e-5, size[0]), max(1e-5, size[1]), max(1e-5, size[2])
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    rot_b = (
        Matrix.Rotation(-rz, 4, "Y")
        @ Matrix.Rotation(ry, 4, "Z")
        @ Matrix.Rotation(rx, 4, "X")
    )
    mat = Matrix.Translation(blender(centre)) @ rot_b @ Matrix.Diagonal((sx, sz, sy, 1.0))
    return _create_cube_mat(
        body, mat, part, bevel=bevel, max_dim=min(sx, sy, sz), segments=segments, smooth=smooth
    )


def add_flat_disc(
    body: Body, cx: float, y: float, cz: float, radius: float, part: str, *, sides: int = 20
) -> None:
    pts = [
        (cx + radius * math.cos(2 * math.pi * i / sides), y, cz + radius * math.sin(2 * math.pi * i / sides))
        for i in range(sides)
    ]
    body.plate(pts, part, UP)


def add_flat_rect(
    body: Body, x0: float, x1: float, y: float, z0: float, z1: float, part: str
) -> None:
    body.plate([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], part, UP)


def add_flat_ribbon_xz(
    body: Body,
    pts_xz: Sequence[tuple[float, float]],
    half_width: float,
    y: float,
    part: str,
) -> None:
    n = len(pts_xz)
    if n < 2:
        return
    left_pts: list[tuple[float, float]] = []
    right_pts: list[tuple[float, float]] = []
    for i in range(n):
        p = Vector((pts_xz[i][0], pts_xz[i][1]))
        if i == 0:
            t = (Vector(pts_xz[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts_xz[-2])).normalized()
        else:
            t = (p - Vector(pts_xz[i - 1])).normalized() + (Vector(pts_xz[i + 1]) - p).normalized()
            t = t.normalized() if t.length > 1e-4 else (Vector(pts_xz[i + 1]) - p).normalized()
        perp = Vector((-t.y, t.x))
        left_pts.append((p.x + perp.x * half_width, p.y + perp.y * half_width))
        right_pts.append((p.x - perp.x * half_width, p.y - perp.y * half_width))

    bm = body.bm
    faces: list[bmesh.types.BMFace] = []
    v_l = [bm.verts.new(blender((x, y, z))) for x, z in left_pts]
    v_r = [bm.verts.new(blender((x, y, z))) for x, z in right_pts]
    for i in range(n - 1):
        try:
            f = bm.faces.new((v_l[i], v_r[i], v_r[i + 1], v_l[i + 1]))
            f.normal_update()
            if f.normal.dot(blender(UP)) < 0:
                f.normal_flip()
            faces.append(f)
        except ValueError:
            pass
    _paint(body, faces, part, smooth=False, recalc=False)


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
    _paint(body, all_faces, part, smooth=smooth, recalc=True)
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
                (
                    cx + r * math.cos(twist + 2 * math.pi * i / sides),
                    y,
                    cz + r * math.sin(twist + 2 * math.pi * i / sides),
                )
                for i in range(sides)
            ]
        )
    return add_loft(
        body, rings, part,
        cap_start=cap_start or pole_s is not None,
        cap_end=cap_end or pole_e is not None,
        smooth=smooth, pole_start=pole_s, pole_end=pole_e,
    )


def add_ellipsoid(
    body: Body,
    centre: Point,
    radii: Point,
    part: str,
    *,
    u_segs: int = 10,
    v_segs: int = 5,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = centre
    rx, ry, rz = radii
    rings: list[list[Point]] = []
    for vi in range(1, v_segs):
        phi = -math.pi / 2 + math.pi * vi / v_segs
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append(
            [
                (
                    cx + rx * cp * math.cos(2 * math.pi * ui / u_segs),
                    cy + ry * sp,
                    cz + rz * cp * math.sin(2 * math.pi * ui / u_segs),
                )
                for ui in range(u_segs)
            ]
        )
    return add_loft(
        body, rings, part, cap_start=True, cap_end=True, smooth=smooth,
        pole_start=(cx, cy - ry, cz), pole_end=(cx, cy + ry, cz),
    )


def add_extrude_xy(
    body: Body,
    outline_xy: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    back = [bm.verts.new(blender((x, y, z0))) for x, y in outline_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in outline_xy]
    n = len(outline_xy)
    faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        try:
            faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
        except ValueError:
            pass
    try:
        faces.append(bm.faces.new(list(reversed(back))))
    except ValueError:
        pass
    try:
        faces.append(bm.faces.new(front))
    except ValueError:
        pass
    return _paint(body, faces, part, smooth=smooth, recalc=True)


def add_arch_window_xy(
    body: Body,
    cx: float,
    y_bot: float,
    y_spring: float,
    rx: float,
    ry: float,
    z0: float,
    z1: float,
    part: str,
    *,
    segs: int = 8,
) -> None:
    pts: list[tuple[float, float]] = [(cx - rx, y_bot), (cx + rx, y_bot)]
    for i in range(segs + 1):
        a = math.pi * i / segs
        pts.append((cx + rx * math.cos(a), y_spring + ry * math.sin(a)))
    add_extrude_xy(body, pts, z0, z1, part, smooth=False)


def add_arch_spandrel_xy(
    body: Body,
    x0: float,
    x1: float,
    y_spring: float,
    y_top: float,
    arch_rx: float,
    arch_ry: float,
    z0: float,
    z1: float,
    part: str,
    *,
    segs: int = 10,
) -> None:
    cx = (x0 + x1) / 2
    pts: list[tuple[float, float]] = [(x0, y_top), (x1, y_top), (x1, y_spring)]
    for i in range(segs + 1):
        ang = math.pi * i / segs
        pts.append((cx + arch_rx * math.cos(ang), y_spring + arch_ry * math.sin(ang)))
    pts.append((x0, y_spring))
    add_extrude_xy(body, pts, z0, z1, part, smooth=False)


def add_arch_ring_xy(
    body: Body,
    cx: float,
    y_spring: float,
    rx_in: float,
    ry_in: float,
    thick: float,
    z0: float,
    z1: float,
    part: str,
    *,
    segs: int = 12,
) -> None:
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        poly = [
            (cx + rx_in * math.cos(a0), y_spring + ry_in * math.sin(a0)),
            (cx + (rx_in + thick) * math.cos(a0), y_spring + (ry_in + thick) * math.sin(a0)),
            (cx + (rx_in + thick) * math.cos(a1), y_spring + (ry_in + thick) * math.sin(a1)),
            (cx + rx_in * math.cos(a1), y_spring + ry_in * math.sin(a1)),
        ]
        add_extrude_xy(body, poly, z0, z1, part, smooth=False)


def add_tube_3d(
    body: Body,
    pts: Sequence[Point],
    radius: float,
    part: str,
    *,
    sides: int = 5,
    smooth: bool = True,
) -> None:
    n = len(pts)
    if n < 2:
        return
    rings: list[list[Point]] = []
    up_ref = Vector((0, 1, 0))
    for i in range(n):
        p = Vector(pts[i])
        if i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts[-2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        ref = up_ref if abs(t.dot(up_ref)) < 0.92 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = u.cross(t).normalized()
        rings.append(
            [
                tuple(p + radius * (math.cos(2 * math.pi * k / sides) * u + math.sin(2 * math.pi * k / sides) * v))
                for k in range(sides)
            ]
        )
    add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=smooth)


def add_pitched_roof(
    body: Body,
    cx: float,
    cz: float,
    y_eave: float,
    w: float,
    d: float,
    h_ridge: float,
    part: str,
    *,
    ridge_axis: str = "x",
    overhang: float = 0.03,
    hip_taper: float = 0.0,
) -> list[bmesh.types.BMFace]:
    hw, hd = w / 2 + overhang, d / 2 + overhang
    eave_h = min(0.032, h_ridge * 0.2)
    bm = body.bm
    add_box(body, (cx - hw, y_eave - 0.004, cz - hd), (cx + hw, y_eave + eave_h, cz + hd), part)
    yb = y_eave + eave_h
    yt = y_eave + h_ridge
    c00 = bm.verts.new(blender((cx - hw, yb, cz - hd)))
    c10 = bm.verts.new(blender((cx + hw, yb, cz - hd)))
    c11 = bm.verts.new(blender((cx + hw, yb, cz + hd)))
    c01 = bm.verts.new(blender((cx - hw, yb, cz + hd)))
    faces: list[bmesh.types.BMFace] = []
    if ridge_axis == "x":
        rt = max(0.01, hw * (1.0 - hip_taper))
        r0 = bm.verts.new(blender((cx - rt, yt, cz)))
        r1 = bm.verts.new(blender((cx + rt, yt, cz)))
        polys = [(c00, c10, r1, r0), (c11, c01, r0, r1), (c01, c00, r0), (c10, c11, r1)]
    else:
        rt = max(0.01, hd * (1.0 - hip_taper))
        r0 = bm.verts.new(blender((cx, yt, cz - rt)))
        r1 = bm.verts.new(blender((cx, yt, cz + rt)))
        polys = [(c01, c00, r0, r1), (c10, c11, r1, r0), (c00, c10, r0), (c11, c01, r1)]
    for poly in polys:
        try:
            faces.append(bm.faces.new(poly))
        except ValueError:
            pass
    return _paint(body, faces, part, smooth=False, recalc=True)


def add_mini_tree(
    body: Body,
    cx: float,
    y_base: float,
    cz: float,
    scale: float = 1.0,
    *,
    kind: str = "oak",
    tone: str = "leaf",
) -> None:
    if kind == "cypress":
        add_lathe(
            body, cx, cz,
            [(y_base, 0.024 * scale), (y_base + 0.11 * scale, 0.015 * scale)],
            "trunk", sides=6, smooth=False,
        )
        add_lathe(
            body, cx, cz,
            [
                (y_base + 0.08 * scale, 0.001),
                (y_base + 0.14 * scale, 0.072 * scale),
                (y_base + 0.27 * scale, 0.078 * scale),
                (y_base + 0.42 * scale, 0.048 * scale),
                (y_base + 0.54 * scale, 0.001),
            ],
            tone, sides=8, smooth=True,
        )
        return

    add_lathe(
        body, cx, cz,
        [(y_base, 0.032 * scale), (y_base + 0.05 * scale, 0.022 * scale), (y_base + 0.15 * scale, 0.018 * scale)],
        "trunk", sides=6, smooth=False,
    )
    add_ellipsoid(
        body, (cx, y_base + 0.22 * scale, cz),
        (0.125 * scale, 0.105 * scale, 0.115 * scale),
        tone, u_segs=8, v_segs=4,
    )
    add_ellipsoid(
        body, (cx - 0.062 * scale, y_base + 0.19 * scale, cz + 0.038 * scale),
        (0.082 * scale, 0.074 * scale, 0.078 * scale),
        "leaf-light" if tone == "leaf" else tone, u_segs=7, v_segs=4,
    )
    add_ellipsoid(
        body, (cx + 0.060 * scale, y_base + 0.18 * scale, cz - 0.028 * scale),
        (0.078 * scale, 0.066 * scale, 0.074 * scale),
        "stem" if tone == "leaf" else tone, u_segs=7, v_segs=4,
    )


def add_bush(body: Body, cx: float, y_base: float, cz: float, scale: float = 1.0) -> None:
    add_ellipsoid(body, (cx, y_base + 0.04 * scale, cz), (0.14 * scale, 0.095 * scale, 0.11 * scale), "stem", u_segs=8, v_segs=4)
    add_ellipsoid(body, (cx - 0.08 * scale, y_base + 0.06 * scale, cz + 0.03 * scale), (0.095 * scale, 0.075 * scale, 0.085 * scale), "leaf", u_segs=7, v_segs=4)
    add_ellipsoid(body, (cx + 0.09 * scale, y_base + 0.02 * scale, cz + 0.04 * scale), (0.085 * scale, 0.065 * scale, 0.080 * scale), "leaf-light", u_segs=7, v_segs=4)


def add_arch_bridge(
    body: Body,
    cx: float,
    cz: float,
    width: float,
    length: float,
    y_base: float,
    arch_h: float,
) -> None:
    hw = width / 2
    hl = length / 2
    steps = 6
    for i in range(steps):
        t0, t1 = i / steps, (i + 1) / steps
        z0 = cz - hl + length * t0
        z1 = cz - hl + length * t1
        ym = y_base + arch_h * math.sin(math.pi * (t0 + t1) / 2)
        add_box(body, (cx - hw + 0.038, ym - 0.012, z0), (cx + hw - 0.038, ym + 0.010, z1), "road")
        for sx in (-1, 1):
            px0 = cx + sx * (hw - 0.042)
            px1 = cx + sx * (hw + 0.014)
            add_box(body, (min(px0, px1), y_base, z0), (max(px0, px1), ym + 0.052, z1), "stone")
    for sx in (-1, 1):
        for sz in (-1, 1):
            px = cx + sx * (hw - 0.014)
            pz = cz + sz * (hl - 0.035)
            add_box(body, (px - 0.042, y_base, pz - 0.042), (px + 0.042, y_base + 0.082, pz + 0.042), "stone")
            add_ellipsoid(body, (px, y_base + 0.102, pz), (0.022, 0.022, 0.022), "bulb", u_segs=6, v_segs=4)


def add_diorama_building(
    body: Body,
    cx: float,
    y_base: float,
    cz: float,
    w: float,
    h: float,
    d: float,
    wall_part: str,
    roof_part: str,
    *,
    roof_h: float = 0.25,
    ridge_axis: str = "x",
    hip_taper: float = 0.0,
    shop_part: str | None = None,
    arched_shop: bool = False,
    awning_part: str | None = None,
    trim_part: str = "stone",
    win_cols: int = 3,
    win_rows: int = 2,
    lit_mask: Sequence[int] | None = None,
    chimneys: int = 1,
    dormers: int = 0,
    lean_deg: float = 0.0,
) -> None:
    hw, hd = w / 2, d / 2
    plinth_h = min(0.075, h * 0.12)
    add_box(
        body,
        (cx - hw - 0.018, y_base, cz - hd - 0.018),
        (cx + hw + 0.018, y_base + plinth_h, cz + hd + 0.018),
        "kerb",
    )
    if abs(lean_deg) > 0.1:
        add_rot_box(body, (cx, y_base + h / 2, cz), (w, h, d), (0.0, 0.0, lean_deg), wall_part, bevel=0.012)
    else:
        add_box(body, (cx - hw, y_base, cz - hd), (cx + hw, y_base + h, cz + hd), wall_part, bevel=0.012)

    win_start_y = y_base + plinth_h + h * 0.10
    if shop_part is not None:
        shop_h = h * 0.38
        add_box(
            body,
            (cx - hw - 0.016, y_base + plinth_h, cz + hd - 0.03),
            (cx + hw + 0.016, y_base + plinth_h + shop_h, cz + hd + 0.028),
            shop_part,
        )
        add_box(
            body,
            (cx - hw - 0.020, y_base + plinth_h + shop_h - 0.034, cz + hd + 0.014),
            (cx + hw + 0.020, y_base + plinth_h + shop_h - 0.004, cz + hd + 0.036),
            "sign-gold",
        )
        sy0 = y_base + plinth_h + 0.032
        sy1 = y_base + plinth_h + shop_h - 0.048
        if arched_shop:
            add_box(body, (cx - 0.055, y_base + plinth_h, cz + hd + 0.014), (cx + 0.055, sy1 + 0.006, cz + hd + 0.036), "fascia-deep")
            add_box(body, (cx - 0.035, sy0 + 0.02, cz + hd + 0.030), (cx + 0.035, sy1 - 0.008, cz + hd + 0.040), "window-glow")
            for sx in (-1, 1):
                wx = cx + sx * (w * 0.27)
                wrx = w * 0.14
                add_arch_window_xy(body, wx, sy0, sy1 - wrx * 0.55, wrx, wrx * 0.65, cz + hd + 0.016, cz + hd + 0.038, "window-glow", segs=7)
        else:
            sw = w * 0.62
            add_box(body, (cx - sw / 2, sy0, cz + hd + 0.016), (cx + sw / 2, sy1, cz + hd + 0.034), "window-glow")
            add_box(body, (cx - 0.012, sy0, cz + hd + 0.030), (cx + 0.012, sy1, cz + hd + 0.040), shop_part)
            if awning_part is not None:
                add_rot_box(
                    body,
                    (cx, sy1 + 0.01, cz + hd + 0.075),
                    (sw + 0.06, 0.024, 0.13),
                    (26.0, 0.0, 0.0),
                    awning_part,
                )
        win_start_y = y_base + plinth_h + shop_h + h * 0.07

    add_box(
        body,
        (cx - hw - 0.032, y_base + h - 0.042, cz - hd - 0.032),
        (cx + hw + 0.032, y_base + h + 0.016, cz + hd + 0.032),
        trim_part,
    )

    if win_cols > 0 and win_rows > 0:
        avail_h = max(0.08, (y_base + h - 0.075) - win_start_y)
        row_step = avail_h / win_rows
        col_step = (w * 0.80) / win_cols
        ww = min(col_step * 0.56, 0.15)
        wh = min(row_step * 0.60, 0.24)
        idx = 0
        for r in range(win_rows):
            wy = win_start_y + (r + 0.5) * row_step
            for c in range(win_cols):
                wx = cx - w * 0.40 + (c + 0.5) * col_step
                is_lit = True if lit_mask is None else bool(lit_mask[idx % len(lit_mask)])
                pane_part = "window-glow" if is_lit else "dusk"
                if is_lit and (idx % 5 == 0):
                    pane_part = "bulb"
                add_box(body, (wx - ww / 2 - 0.016, wy - wh / 2 - 0.020, cz + hd - 0.004), (wx + ww / 2 + 0.016, wy - wh / 2 + 0.006, cz + hd + 0.030), trim_part)
                add_box(body, (wx - ww / 2 - 0.012, wy + wh / 2 - 0.002, cz + hd - 0.004), (wx + ww / 2 + 0.012, wy + wh / 2 + 0.016, cz + hd + 0.022), trim_part)
                add_box(body, (wx - ww / 2, wy - wh / 2, cz + hd - 0.002), (wx + ww / 2, wy + wh / 2, cz + hd + 0.015), pane_part)
                if ww >= 0.095:
                    add_box(body, (wx - ww / 2, wy - 0.008, cz + hd + 0.012), (wx + ww / 2, wy + 0.008, cz + hd + 0.021), "paper-light")
                    add_box(body, (wx - 0.008, wy - wh / 2, cz + hd + 0.012), (wx + 0.008, wy + wh / 2, cz + hd + 0.021), "paper-light")
                idx += 1

    add_pitched_roof(
        body, cx, cz, y_base + h, w, d, roof_h, roof_part,
        ridge_axis=ridge_axis, overhang=max(0.02, min(w, d) * 0.06), hip_taper=hip_taper,
    )

    if dormers > 0 and ridge_axis == "x":
        for di in range(dormers):
            dx = cx + (0.0 if dormers == 1 else (-0.26 + 0.52 * di) * w)
            dy = y_base + h + roof_h * 0.34
            dz = cz + d * 0.25
            dw, dh = 0.14, 0.16
            add_box(body, (dx - dw / 2, dy - 0.06, dz - 0.12), (dx + dw / 2, dy + dh / 2, dz + 0.06), "paper-light")
            add_box(body, (dx - dw * 0.34, dy - 0.02, dz + 0.055), (dx + dw * 0.34, dy + dh * 0.34, dz + 0.072), "window-glow")
            add_pitched_roof(body, dx, dz - 0.02, dy + dh / 2, dw + 0.02, 0.20, 0.08, roof_part, ridge_axis="z", overhang=0.012)

    for ci in range(chimneys):
        chx = cx + ((-0.26 if ci == 0 else 0.26) * w)
        chz = cz - d * 0.14
        ch_base = y_base + h + roof_h * 0.38
        ch_top = y_base + h + roof_h + 0.14
        add_box(body, (chx - 0.055, ch_base, chz - 0.055), (chx + 0.055, ch_top, chz + 0.055), "brick-shade")
        add_box(body, (chx - 0.068, ch_top - 0.024, chz - 0.068), (chx + 0.068, ch_top + 0.008, chz + 0.068), "stone")
        add_lathe(body, chx, chz, [(ch_top + 0.005, 0.024), (ch_top + 0.058, 0.018)], "horizon", sides=6, smooth=False)


def catmull_rom_2d(
    pts: Sequence[tuple[float, float]], steps_per_seg: int = 6
) -> list[tuple[float, float]]:
    if len(pts) < 2:
        return list(pts)
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out: list[tuple[float, float]] = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(steps_per_seg):
            t = s / steps_per_seg
            t2, t3 = t * t, t * t * t
            x = 0.5 * (
                (2 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
            )
            z = 0.5 * (
                (2 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
            )
            out.append((x, z))
    out.append(pts[-1])
    return out


# ---------------------------------------------------------------------------
# The Map Room Diorama
# ---------------------------------------------------------------------------


class MapDiorama:
    """Punland seen from above: unfolded parchment city map + pop-up dusk diorama."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.back = self.lens.depth_at(400)           # -7.578 m
        self.streets_front = self.lens.depth_at(470)  # -3.925 m
        self.pins = {
            h["id"]: room.ground(h["target"]["at"])
            for h in room.content["hotspots"]
            if "entity" in h["target"]
        }

    # --- 1. Flat contract floor + parchment folio base + folds + neatline border ---

    def ground_and_folio(self) -> None:
        self.room.floor(
            [(-7.8, self.back - 0.1), (7.8, self.back - 0.1), (7.8, FRONT), (-7.8, FRONT)],
            "paper",
        )

        folio = self.room.body()
        add_flat_rect(folio, -7.8, 7.8, -0.001, FRONT, 1.15, "paper")

        add_box(folio, (-11.2, -0.46, -13.6), (11.2, -0.018, 1.48), "table-wood", bevel=0.06, segments=2)
        add_box(folio, (-11.34, -0.15, -13.72), (11.34, -0.012, 1.56), "table-trim", bevel=0.025)
        add_box(folio, (-7.82, -0.016, self.back - 0.14), (7.82, -0.002, 1.17), "paper-fold", bevel=0.005)

        for px0, px1 in ((-7.7, -2.55), (0.0, 2.55)):
            add_flat_rect(folio, px0, px1, 0.0012, self.streets_front, 0.45, "paper-fold")
        for fx in (-2.55, 0.0, 2.55):
            add_flat_rect(folio, fx - 0.012, fx + 0.012, 0.0020, self.streets_front, 0.50, "paper-crease")
        add_flat_rect(folio, -7.7, 7.7, 0.0022, self.streets_front - 0.016, self.streets_front + 0.016, "paper-crease")

        border_z = 0.24
        add_flat_rect(folio, -7.2, 7.2, 0.0032, border_z - 0.056, border_z - 0.038, "table-trim")
        add_flat_rect(folio, -7.2, 7.2, 0.0032, border_z + 0.038, border_z + 0.056, "table-trim")
        add_flat_rect(folio, -7.2, 7.2, 0.0028, border_z - 0.075, border_z - 0.068, "brass")
        tick_w = 0.42
        for i in range(-17, 17):
            tx0 = i * tick_w
            tone = "table-trim" if (i % 2 == 0) else "paper-light"
            add_flat_rect(folio, tx0, tx0 + tick_w, 0.0036, border_z - 0.038, border_z + 0.038, tone)

        for sx in (-1, 1):
            bx = sx * 7.2
            add_flat_rect(folio, bx - 0.045, bx + 0.045, 0.0032, self.back, border_z + 0.056, "table-trim")
            add_flat_rect(folio, bx - sx * 0.08, bx - sx * 0.06, 0.0028, self.back, border_z, "brass")

        for sx in (-1, 1):
            for sz_pos in (-13.45, 1.35):
                add_box(folio, (sx * 10.95 - 0.32, -0.06, sz_pos - 0.22), (sx * 10.95 + 0.32, 0.014, sz_pos + 0.22), "brass", bevel=0.015)

        # Crisp vintage cartographic scale bar near front-right
        sb_x, sb_z = 1.68, 0.085
        add_flat_rect(folio, sb_x - 0.60, sb_x + 0.60, 0.0030, sb_z - 0.052, sb_z + 0.052, "table-trim")
        add_flat_rect(folio, sb_x - 0.58, sb_x + 0.58, 0.0036, sb_z - 0.042, sb_z + 0.042, "paper-light")
        for seg in range(4):
            sx0 = sb_x - 0.54 + seg * 0.27
            add_flat_rect(
                folio, sx0, sx0 + 0.27, 0.0044, sb_z - 0.022, sb_z + 0.022,
                "table-trim" if seg % 2 == 0 else "brass",
            )

        folio.finish("map-folio")

        for txt, ox in (("0", -0.54), ("1", 0.0), ("2 KM", 0.54)):
            self.room.sign(
                f"scale-{txt.split()[0]}",
                txt,
                "table-trim",
                0.072,
                (sb_x + ox, 0.006, sb_z - 0.088),
                turn=(-90, 0, 0),
                spacing=1.12,
            )

    # --- 2. Cartographic street grid, River Pun, parks, compass rose & pin plazas ---

    def cartography(self) -> None:
        carto = self.room.body()

        lot_blocks = [
            (-3.45, -2.55, -0.52, -0.10),
            (-2.35, -1.48, -0.48, -0.08),
            (-0.98, 0.42, -1.84, -0.92),
            (-0.98, 0.42, -0.46, -0.06),
            (0.95, 2.28, -0.48, -0.08),
            (2.82, 3.45, -1.82, -1.12),
            (-2.35, -1.52, -3.12, -2.32),
            (0.96, 1.72, -3.05, -2.32),
        ]
        for x0, x1, z0, z1 in lot_blocks:
            add_flat_rect(carto, x0, x1, 0.0028, z0, z1, "paper-block")
            pad = 0.08
            if (x1 - x0) > 0.75 and (z1 - z0) > 0.35:
                mx = (x0 + x1) / 2
                add_flat_rect(carto, x0 + pad, mx - 0.04, 0.0036, z0 + pad, z1 - pad, "paper-lot")
                add_flat_rect(carto, mx + 0.04, x1 - pad, 0.0036, z0 + pad, z1 - pad, "paper-lot")

        for gx, gz in ((-1.92, -0.28), (-0.28, -1.38), (1.62, -0.28), (3.12, -1.48)):
            add_flat_rect(carto, gx - 0.07, gx + 0.07, 0.0042, gz - 0.006, gz + 0.006, "paper-crease")
            add_flat_rect(carto, gx - 0.006, gx + 0.006, 0.0042, gz - 0.07, gz + 0.07, "paper-crease")

        parks = [
            ((-4.65, -3.28), (-3.42, -3.24), (-3.30, -2.28), (-4.55, -2.25)),
            ((-7.10, -7.45), (-4.82, -7.45), (-4.82, -4.05), (-7.10, -4.05)),
            ((4.82, -7.45), (7.10, -7.45), (7.10, -4.05), (4.82, -4.05)),
            ((-0.22, -3.24), (0.46, -3.24), (0.46, -2.84), (-0.22, -2.84)),
            ((3.72, -2.28), (5.65, -2.28), (5.45, -1.12), (3.88, -1.12)),
            ((-4.45, -0.52), (-3.55, -0.52), (-3.65, 0.08), (-4.45, 0.08)),
        ]
        for poly in parks:
            carto.plate([(x, 0.0038, z) for x, z in poly], "leaf", UP)
            cx = sum(p[0] for p in poly) / len(poly)
            cz = sum(p[1] for p in poly) / len(poly)
            inner = [(cx + (p[0] - cx) * 0.78, cz + (p[1] - cz) * 0.78) for p in poly]
            carto.plate([(x, 0.0052, z) for x, z in inner], "leaf-light", UP)

        add_flat_disc(carto, -5.85, 0.0068, -5.45, 0.56, "stone", sides=18)
        add_flat_disc(carto, -5.85, 0.0080, -5.45, 0.48, "river", sides=18)
        add_flat_disc(carto, 5.75, 0.0068, -5.40, 0.54, "stone", sides=18)
        add_flat_disc(carto, 5.75, 0.0080, -5.40, 0.46, "river", sides=18)
        add_flat_ribbon_xz(carto, [(-7.0, -4.65), (-5.85, -5.45), (-4.72, -5.58)], 0.085, 0.0064, "paper")
        add_flat_ribbon_xz(carto, [(4.72, -5.58), (5.75, -5.40), (7.0, -4.75)], 0.085, 0.0064, "paper")

        roundabouts = (
            (-1.24, -0.68, 0.21), (0.68, -0.68, 0.21),
            (-1.24, -2.06, 0.25), (0.68, -2.06, 0.25), (2.55, -2.06, 0.20),
        )

        def near_junction(pt: Vector) -> bool:
            return any(math.hypot(pt.x - rx, pt.y - rz) < rad + 0.24 for rx, rz, rad in roundabouts)

        def add_street(
            pts: Sequence[tuple[float, float]], half_w: float, *, dashes: bool = True
        ) -> None:
            add_flat_ribbon_xz(carto, pts, half_w + 0.055, 0.0046, "pavement")
            add_flat_ribbon_xz(carto, pts, half_w, 0.0064, "road")
            if dashes:
                for i in range(len(pts) - 1):
                    p0, p1 = Vector(pts[i]), Vector(pts[i + 1])
                    seg_len = (p1 - p0).length
                    count = max(1, int(seg_len / 0.44))
                    for k in range(count):
                        a = p0.lerp(p1, (k + 0.26) / count)
                        b = p0.lerp(p1, (k + 0.70) / count)
                        mid = a.lerp(b, 0.5)
                        if not near_junction(mid):
                            add_flat_ribbon_xz(carto, [(a.x, a.y), (b.x, b.y)], 0.011, 0.0078, "sign-gold")

        station_rd = catmull_rom_2d(
            [(-4.8, -0.74), (-2.6, -0.70), (-1.24, -0.68), (0.68, -0.68), (2.55, -0.70), (4.6, -0.78)],
            steps_per_seg=4,
        )
        add_street(station_rd, 0.115)

        high_st = catmull_rom_2d(
            [(-5.4, -2.12), (-2.8, -2.06), (-1.24, -2.06), (0.68, -2.06), (2.55, -2.06), (5.4, -2.14)],
            steps_per_seg=4,
        )
        add_street(high_st, 0.135)

        add_street([(-1.24, 0.16), (-1.24, -0.68), (-1.24, -2.06), (-1.24, -3.93)], 0.095)
        add_street([(0.68, 0.16), (0.68, -0.68), (0.68, -2.06), (0.68, -3.93)], 0.095)
        add_street([(2.55, -0.68), (2.55, -2.06), (2.55, -3.93)], 0.078, dashes=False)

        west_loop = catmull_rom_2d(
            [(-2.55, -0.70), (-2.68, -1.25), (-2.62, -1.78), (-2.55, -2.06)],
            steps_per_seg=4,
        )
        add_street(west_loop, 0.072, dashes=False)

        for cx_x in (-1.24, 0.68):
            for cz_off in (-0.36, -1.00, -1.70, -2.42):
                for bar in (-0.060, -0.020, 0.020, 0.060):
                    add_flat_rect(carto, cx_x + bar - 0.010, cx_x + bar + 0.010, 0.0076, cz_off - 0.042, cz_off + 0.042, "paper-light")

        for rx, rz, rad in roundabouts:
            add_flat_disc(carto, rx, 0.0072, rz, rad + 0.05, "road", sides=16)
            add_lathe(carto, rx, rz, [(0.007, rad * 0.56), (0.015, rad * 0.52)], "stone", sides=14, smooth=False)
            add_flat_disc(carto, rx, 0.016, rz, rad * 0.42, "leaf", sides=14)

        river_ctrl = [
            (-7.6, -3.50), (-5.4, -3.72), (-3.4, -3.52), (-1.24, -3.62),
            (0.68, -3.70), (2.55, -3.54), (4.8, -3.68), (7.6, -3.48),
        ]
        river_pts = catmull_rom_2d(river_ctrl, steps_per_seg=5)
        add_flat_ribbon_xz(carto, river_pts, 0.30, 0.0085, "stone")
        add_flat_ribbon_xz(carto, river_pts, 0.25, 0.0102, "river-deep")
        add_flat_ribbon_xz(carto, river_pts, 0.20, 0.0118, "river")
        for idx in range(2, len(river_pts) - 3, 4):
            a, b = river_pts[idx], river_pts[idx + 2]
            off = 0.048 if (idx % 2 == 0) else -0.048
            add_flat_ribbon_xz(carto, [(a[0], a[1] + off), (b[0], b[1] + off)], 0.012, 0.0132, "river-foam")

        for bx, bz, bw in ((-1.24, -3.62, 0.32), (0.68, -3.70, 0.32), (2.55, -3.54, 0.28)):
            add_arch_bridge(carto, bx, bz, bw, 0.68, 0.012, 0.085)

        for bx, bz, yaw in ((-2.45, -3.58, 6.0), (1.62, -3.62, -5.0)):
            add_rot_box(carto, (bx, 0.028, bz), (0.28, 0.028, 0.095), (0, yaw, 0), "brick", bevel=0.008)
            add_rot_box(carto, (bx - 0.03, 0.052, bz), (0.11, 0.032, 0.070), (0, yaw, 0), "paper-light")
            add_rot_box(carto, (bx + 0.06, 0.044, bz), (0.04, 0.022, 0.045), (0, yaw, 0), "window-glow")

        cr_x, cr_z, cr_r = -2.90, -0.25, 0.30
        self._compass_rose(carto, cr_x, cr_z, cr_r)

        carto.finish("map-cartography")

        for lbl, ox, oz in (("N", 0.0, -0.35), ("S", 0.0, 0.35), ("E", 0.36, 0.0), ("W", -0.36, 0.0)):
            self.room.sign(
                f"compass-{lbl.lower()}",
                lbl,
                "poster-red" if lbl == "N" else "table-trim",
                0.082,
                (cr_x + ox, 0.007, cr_z + oz),
                turn=(-90, 0, 0),
            )

    def _compass_rose(self, body: Body, cx: float, cz: float, radius: float) -> None:
        add_flat_disc(body, cx, 0.0032, cz, radius * 1.04, "table-trim", sides=28)
        add_flat_disc(body, cx, 0.0044, cz, radius * 0.98, "brass", sides=28)
        add_flat_disc(body, cx, 0.0054, cz, radius * 0.85, "paper-light", sides=28)
        add_flat_disc(body, cx, 0.0062, cz, radius * 0.72, "dusk", sides=28)
        add_flat_disc(body, cx, 0.0068, cz, radius * 0.67, "paper", sides=28)

        bm = body.bm
        y_base = 0.0072
        y_peak = 0.0140
        for i in range(4):
            a0 = math.radians(45 + i * 90)
            tip = (cx + radius * 0.68 * math.cos(a0), y_base, cz + radius * 0.68 * math.sin(a0))
            left = (cx + radius * 0.16 * math.cos(a0 - math.pi / 4), y_base, cz + radius * 0.16 * math.sin(a0 - math.pi / 4))
            right = (cx + radius * 0.16 * math.cos(a0 + math.pi / 4), y_base, cz + radius * 0.16 * math.sin(a0 + math.pi / 4))
            v_ctr, v_tip, v_l, v_r = (bm.verts.new(blender(p)) for p in ((cx, y_peak * 0.85, cz), tip, left, right))
            _paint(body, [bm.faces.new((v_ctr, v_l, v_tip))], "brass", smooth=False)
            _paint(body, [bm.faces.new((v_ctr, v_tip, v_r))], "dusk", smooth=False)

        for i in range(4):
            a0 = math.radians(-90 + i * 90)
            r_tip = radius * (1.02 if i == 0 else 0.90)
            tip = (cx + r_tip * math.cos(a0), y_base + 0.001, cz + r_tip * math.sin(a0))
            left = (cx + radius * 0.21 * math.cos(a0 - math.pi / 4), y_base + 0.001, cz + radius * 0.21 * math.sin(a0 - math.pi / 4))
            right = (cx + radius * 0.21 * math.cos(a0 + math.pi / 4), y_base + 0.001, cz + radius * 0.21 * math.sin(a0 + math.pi / 4))
            v_ctr, v_tip, v_l, v_r = (bm.verts.new(blender(p)) for p in ((cx, y_peak + 0.003, cz), tip, left, right))
            _paint(body, [bm.faces.new((v_ctr, v_l, v_tip))], "poster-red" if i == 0 else "sign-gold", smooth=False)
            _paint(body, [bm.faces.new((v_ctr, v_tip, v_r))], "dusk", smooth=False)

        add_lathe(
            body, cx, cz,
            [(0.008, radius * 0.14), (0.018, radius * 0.11), (0.022, 0.001)],
            "sign-gold", sides=12, smooth=True,
        )

    # --- 3. Sculpted miniature Punland landmarks nestled cleanly in non-overlapping pockets ---

    def miniature_landmarks(self) -> None:
        mini = self.room.body()
        # Each place's building picks its pin's hotspot too (`hit_<hotspot>`, Room.area).
        station, pub, terrace, hall = (self.room.body() for _ in range(4))

        # 1) MINIATURE COACH STATION — Art-Deco vaulted hall, arched clerestories, clock hands & blue coach!
        cs_x, cs_z = -3.32, -1.42
        add_box(station, (cs_x - 0.64, 0.004, cs_z - 0.44), (cs_x + 0.58, 0.034, cs_z + 0.44), "pavement", bevel=0.008)
        add_flat_rect(station, cs_x - 0.40, cs_x + 0.28, 0.036, cs_z + 0.08, cs_z + 0.37, "brass")
        add_flat_rect(station, cs_x - 0.36, cs_x + 0.24, 0.0375, cs_z + 0.11, cs_z + 0.34, "pavement")
        add_box(station, (cs_x - 0.56, 0.032, cs_z - 0.37), (cs_x + 0.49, 0.41, cs_z - 0.02), "hall", bevel=0.014)
        # Art-Deco barrel-vault roof shell with dark slate ribs & warm skylight ridge
        cs_vault: list[list[Point]] = []
        for vz in (cs_z - 0.37, cs_z - 0.02):
            ring = [
                (cs_x - 0.035 + 0.54 * math.cos(math.pi * i / 10), 0.405 + 0.14 * math.sin(math.pi * i / 10), vz)
                for i in range(11)
            ]
            ring.append((cs_x - 0.575, 0.395, vz))
            ring.append((cs_x + 0.505, 0.395, vz))
            cs_vault.append(ring)
        add_loft(station, cs_vault, "slate", cap_start=True, cap_end=True, smooth=True)
        for rz in (cs_z - 0.30, cs_z - 0.195, cs_z - 0.09):
            rib = [
                (cs_x - 0.035 + 0.55 * math.cos(math.pi * i / 8), 0.405 + 0.15 * math.sin(math.pi * i / 8), rz)
                for i in range(9)
            ]
            add_tube_3d(station, rib, 0.011, "slate-dark", sides=5, smooth=False)
        add_box(station, (cs_x - 0.22, 0.525, cs_z - 0.33), (cs_x + 0.15, 0.568, cs_z - 0.06), "slate-dark", bevel=0.006)
        add_box(station, (cs_x - 0.20, 0.538, cs_z - 0.31), (cs_x + 0.13, 0.558, cs_z - 0.055), "window-glow")
        # Stepped front Art-Deco clock parapet & stone cornice
        add_box(station, (cs_x - 0.26, 0.40, cs_z - 0.12), (cs_x + 0.20, 0.53, cs_z - 0.015), "hall", bevel=0.010)
        add_box(station, (cs_x - 0.60, 0.392, cs_z - 0.39), (cs_x + 0.53, 0.426, cs_z + 0.015), "stone", bevel=0.005)
        for wx in (cs_x - 0.38, cs_x - 0.03, cs_x + 0.30):
            add_arch_window_xy(station, wx, 0.295, 0.335, 0.092, 0.038, cs_z - 0.025, cs_z - 0.004, "window-glow", segs=6)
        add_ellipsoid(station, (cs_x - 0.03, 0.472, cs_z - 0.014), (0.062, 0.062, 0.016), "sign-gold", u_segs=10, v_segs=4)
        add_ellipsoid(station, (cs_x - 0.03, 0.472, cs_z - 0.001), (0.044, 0.044, 0.010), "paper-light", u_segs=10, v_segs=4)
        # Tiny clock hands on miniature Coach Station dial!
        add_box(station, (cs_x - 0.034, 0.470, cs_z + 0.005), (cs_x - 0.026, 0.502, cs_z + 0.011), "ink")
        add_box(station, (cs_x - 0.032, 0.468, cs_z + 0.005), (cs_x - 0.004, 0.476, cs_z + 0.011), "ink")
        # Canopy with brass trim & cast-iron pillars
        add_box(station, (cs_x - 0.60, 0.22, cs_z - 0.02), (cs_x + 0.53, 0.275, cs_z + 0.25), "fascia", bevel=0.007)
        add_box(station, (cs_x - 0.58, 0.240, cs_z + 0.228), (cs_x + 0.51, 0.260, cs_z + 0.260), "sign-gold")
        for px in (cs_x - 0.45, cs_x - 0.04, cs_x + 0.39):
            add_lathe(station, px, cs_z + 0.205, [(0.032, 0.022), (0.055, 0.016), (0.225, 0.013)], "slate", sides=7, smooth=False)
        for wx in (cs_x - 0.36, cs_x - 0.08, cs_x + 0.22):
            add_box(station, (wx - 0.09, 0.06, cs_z - 0.025), (wx + 0.09, 0.19, cs_z - 0.005), "window-glow")
        # Detailed miniature blue coach with roof cap, headlights & hubcapped wheels
        add_box(station, (cs_x - 0.33, 0.048, cs_z + 0.14), (cs_x + 0.21, 0.188, cs_z + 0.34), "coach-blue", bevel=0.018)
        add_box(station, (cs_x - 0.30, 0.182, cs_z + 0.16), (cs_x + 0.18, 0.205, cs_z + 0.32), "paper-light", bevel=0.008)
        add_box(station, (cs_x - 0.28, 0.112, cs_z + 0.135), (cs_x + 0.16, 0.166, cs_z + 0.346), "window-glow")
        add_box(station, (cs_x - 0.335, 0.086, cs_z + 0.135), (cs_x + 0.215, 0.102, cs_z + 0.346), "sign-gold")
        add_box(station, (cs_x + 0.19, 0.052, cs_z + 0.155), (cs_x + 0.228, 0.072, cs_z + 0.325), "stone", bevel=0.004)
        add_ellipsoid(station, (cs_x + 0.215, 0.082, cs_z + 0.20), (0.014, 0.015, 0.015), "bulb", u_segs=6, v_segs=3)
        add_ellipsoid(station, (cs_x + 0.215, 0.082, cs_z + 0.28), (0.014, 0.015, 0.015), "bulb", u_segs=6, v_segs=3)
        for wx in (cs_x - 0.20, cs_x + 0.08):
            add_box(station, (wx - 0.038, 0.032, cs_z + 0.125), (wx + 0.038, 0.074, cs_z + 0.356), "road", bevel=0.006)
            add_ellipsoid(station, (wx, 0.052, cs_z + 0.358), (0.016, 0.016, 0.008), "sign-gold", u_segs=6, v_segs=3)

        # 2) MINIATURE THE THREE CROWS PUB — stone ridge cap, pub sign, A-board & three perched crows!
        pub_x, pub_z = -1.78, -2.76
        add_diorama_building(
            pub, pub_x, 0.004, pub_z, w=0.68, h=0.44, d=0.52,
            wall_part="facade", roof_part="slate", roof_h=0.22, ridge_axis="x",
            shop_part="shopfront", arched_shop=True, trim_part="stone",
            win_cols=3, win_rows=1, lit_mask=[1, 1, 1], chimneys=2, lean_deg=2.2,
        )
        # Bright stone ridge capping beam so the dark slate roof silhouette pops off the purple haze behind it!
        add_box(pub, (pub_x - 0.36, 0.652, pub_z - 0.022), (pub_x + 0.36, 0.678, pub_z + 0.022), "stone", bevel=0.006)
        for bi in range(5):
            bx = pub_x - 0.24 + bi * 0.12
            add_ellipsoid(pub, (bx, 0.185, pub_z + 0.298), (0.013, 0.013, 0.013), "bulb", u_segs=6, v_segs=3)
        # Overhanging Victorian swinging pub sign on left corner + tiny street A-board on front-right
        add_box(pub, (pub_x - 0.49, 0.34, pub_z + 0.20), (pub_x - 0.32, 0.362, pub_z + 0.222), "slate-dark")
        add_box(pub, (pub_x - 0.48, 0.235, pub_z + 0.19), (pub_x - 0.36, 0.342, pub_z + 0.232), "fascia", bevel=0.004)
        add_box(pub, (pub_x - 0.465, 0.255, pub_z + 0.226), (pub_x - 0.375, 0.322, pub_z + 0.238), "sign-gold")
        add_rot_box(pub, (pub_x + 0.42, 0.055, pub_z + 0.26), (0.075, 0.095, 0.024), (-14, -18, 0), "slate-dark", bevel=0.004)
        add_rot_box(pub, (pub_x + 0.42, 0.058, pub_z + 0.272), (0.056, 0.072, 0.010), (-14, -18, 0), "paper-light")
        for cx_off in (-0.14, 0.0, 0.14):
            add_ellipsoid(pub, (pub_x + cx_off, 0.700, pub_z), (0.024, 0.032, 0.019), "road", u_segs=6, v_segs=4)
            add_ellipsoid(pub, (pub_x + cx_off, 0.734, pub_z + 0.008), (0.016, 0.016, 0.016), "road", u_segs=6, v_segs=3)
            add_ellipsoid(pub, (pub_x + cx_off + 0.015, 0.734, pub_z + 0.017), (0.009, 0.006, 0.007), "sign-gold", u_segs=5, v_segs=3)

        # 3) MINIATURE HIGH STREET TERRACE (Music Shop + Co-op Storefront & Brick Flats, matching #674!)
        ms_x, ms_z = 2.02, -2.68
        add_box(terrace, (ms_x - 0.30, 0.004, ms_z - 0.28), (ms_x + 0.70, 0.026, ms_z + 0.30), "pavement", bevel=0.006)
        add_diorama_building(
            terrace, ms_x, 0.024, ms_z, w=0.46, h=0.38, d=0.44,
            wall_part="facade", roof_part="slate", roof_h=0.18, ridge_axis="x",
            shop_part="shopfront", awning_part="poster-red",
            win_cols=2, win_rows=1, lit_mask=[1, 1], chimneys=1,
        )
        add_box(terrace, (ms_x - 0.24, 0.580, ms_z - 0.018), (ms_x + 0.24, 0.602, ms_z + 0.018), "stone", bevel=0.004)
        # Hanging Music Shop guitar roundel sign on left corner
        add_box(terrace, (ms_x - 0.35, 0.295, ms_z + 0.16), (ms_x - 0.22, 0.312, ms_z + 0.182), "slate-dark")
        add_ellipsoid(terrace, (ms_x - 0.305, 0.252, ms_z + 0.172), (0.046, 0.046, 0.013), "fascia", u_segs=10, v_segs=4)
        add_ellipsoid(terrace, (ms_x - 0.305, 0.252, ms_z + 0.184), (0.028, 0.028, 0.009), "sign-gold", u_segs=8, v_segs=3)
        # Adjacent brick building with Co-op teal-awning storefront on the ground floor
        add_diorama_building(
            terrace, ms_x + 0.44, 0.024, ms_z, w=0.42, h=0.42, d=0.42,
            wall_part="brick", roof_part="slate-dark", roof_h=0.19, ridge_axis="x",
            shop_part="shopfront", awning_part="poster-violet",
            win_cols=2, win_rows=1, lit_mask=[1, 1], chimneys=1,
        )
        add_box(terrace, (ms_x + 0.22, 0.628, ms_z - 0.018), (ms_x + 0.66, 0.650, ms_z + 0.018), "stone", bevel=0.004)

        # 4) MINIATURE TOWN HALL / MAYOR'S OFFICE — stepped civic stairs, ribbed verdigris dome & cypresses!
        mh_x, mh_z = 3.74, -3.08
        add_box(hall, (mh_x - 0.38, 0.004, mh_z - 0.30), (mh_x + 0.38, 0.036, mh_z + 0.36), "stone", bevel=0.006)
        add_box(hall, (mh_x - 0.26, 0.032, mh_z + 0.24), (mh_x + 0.26, 0.056, mh_z + 0.33), "paper-light", bevel=0.004)
        add_box(hall, (mh_x - 0.22, 0.052, mh_z + 0.22), (mh_x + 0.22, 0.074, mh_z + 0.29), "stone", bevel=0.004)
        add_box(hall, (mh_x - 0.30, 0.036, mh_z - 0.23), (mh_x + 0.30, 0.36, mh_z + 0.22), "stone-warm", bevel=0.012)
        add_box(hall, (mh_x - 0.335, 0.34, mh_z - 0.265), (mh_x + 0.335, 0.388, mh_z + 0.265), "stone", bevel=0.006)
        for col_x in (-0.19, -0.065, 0.065, 0.19):
            add_lathe(
                hall, mh_x + col_x, mh_z + 0.24,
                [(0.068, 0.024), (0.095, 0.017), (0.32, 0.016), (0.35, 0.024)],
                "paper-light", sides=8, smooth=False,
            )
        for wx in (-0.13, 0.0, 0.13):
            add_arch_window_xy(hall, mh_x + wx, 0.11, 0.24, 0.042, 0.035, mh_z + 0.212, mh_z + 0.228, "window-glow", segs=6)
        add_extrude_xy(hall, [(mh_x - 0.30, 0.36), (mh_x + 0.30, 0.36), (mh_x, 0.50)], mh_z + 0.18, mh_z + 0.275, "paper-light")
        add_ellipsoid(hall, (mh_x, 0.415, mh_z + 0.280), (0.032, 0.032, 0.010), "sign-gold", u_segs=8, v_segs=3)
        add_pitched_roof(hall, mh_x, mh_z, 0.38, 0.62, 0.46, 0.11, "slate", ridge_axis="x", hip_taper=0.22)
        add_lathe(
            hall, mh_x, mh_z,
            [(0.45, 0.165), (0.52, 0.155), (0.60, 0.130), (0.67, 0.085), (0.72, 0.001)],
            "dome-teal", sides=14, smooth=True,
        )
        # Brass ribs over the miniature Town Hall dome mirroring the grand civic dome on the hill
        for i in range(4):
            ang = math.radians(45 + i * 90)
            rib_pts = [
                (mh_x + r * math.cos(ang), y, mh_z + r * math.sin(ang))
                for y, r in ((0.46, 0.170), (0.53, 0.158), (0.61, 0.132), (0.68, 0.084))
            ]
            add_tube_3d(hall, rib_pts, 0.008, "brass", sides=4, smooth=False)
        add_lathe(hall, mh_x, mh_z, [(0.70, 0.036), (0.76, 0.025), (0.84, 0.001)], "sign-gold", sides=8, smooth=True)
        add_lathe(hall, mh_x + 0.22, mh_z + 0.12, [(0.38, 0.009), (0.64, 0.006)], "brass", sides=6, smooth=False)
        add_rot_box(hall, (mh_x + 0.28, 0.56, mh_z + 0.120), (0.11, 0.082, 0.012), (0, -6, 0), "poster-red")
        add_rot_box(hall, (mh_x + 0.36, 0.555, mh_z + 0.116), (0.075, 0.076, 0.012), (0, 8, 0), "poster-red")
        # Twin miniature bollards flanking the civic steps
        for bx in (-0.31, 0.31):
            add_lathe(hall, mh_x + bx, mh_z + 0.31, [(0.034, 0.022), (0.095, 0.014), (0.115, 0.004)], "brass", sides=6, smooth=False)

        # 5) Outer-west cottages + East Park fountain & lush greenery
        add_diorama_building(
            mini, -5.22, 0.005, -4.55, w=0.56, h=0.34, d=0.44,
            wall_part="facade", roof_part="brick", roof_h=0.18,
            win_cols=2, win_rows=1, lit_mask=[1, 1], chimneys=1,
        )
        add_diorama_building(
            mini, -5.28, 0.005, -6.40, w=0.64, h=0.38, d=0.46,
            wall_part="brick", roof_part="slate", roof_h=0.20,
            win_cols=2, win_rows=1, lit_mask=[1, 0], chimneys=1,
        )
        add_lathe(
            mini, 5.75, -5.40,
            [(0.008, 0.16), (0.08, 0.09), (0.14, 0.18), (0.17, 0.14), (0.24, 0.05), (0.28, 0.001)],
            "stone", sides=10, smooth=True,
        )

        # Miniature gazebo bandstand in West Park
        gz_x, gz_z = -4.02, -2.62
        add_lathe(mini, gz_x, gz_z, [(0.006, 0.17), (0.045, 0.155)], "stone", sides=8, smooth=False)
        for i in range(6):
            a = 2 * math.pi * i / 6
            add_lathe(
                mini, gz_x + 0.125 * math.cos(a), gz_z + 0.125 * math.sin(a),
                [(0.042, 0.009), (0.18, 0.008)], "paper-light", sides=6, smooth=False,
            )
        add_lathe(mini, gz_x, gz_z, [(0.175, 0.175), (0.25, 0.06), (0.29, 0.001)], "shopfront", sides=8, smooth=False)
        add_ellipsoid(mini, (gz_x, 0.305, gz_z), (0.018, 0.018, 0.018), "sign-gold", u_segs=6, v_segs=4)

        perimeter_trees = [
            (-4.28, -2.82, 1.05, "oak"), (-3.82, -2.98, 0.85, "cypress"),
            (-3.60, -2.52, 0.90, "oak"), (-4.42, -2.35, 0.82, "oak"),
            (-4.05, -0.25, 0.78, "oak"), (-2.38, -2.95, 0.72, "oak"),
            (-5.05, -5.25, 1.00, "oak"), (-6.12, -4.45, 1.12, "oak"),
            (-5.10, -5.85, 0.92, "cypress"), (-6.35, -5.95, 1.12, "oak"),
            (-5.98, -6.95, 1.18, "cypress"), (-4.95, -7.05, 0.92, "oak"),
            (4.52, -1.78, 0.95, "oak"), (4.92, -1.45, 1.05, "cypress"),
            (5.15, -2.10, 0.88, "oak"), (4.55, -2.92, 0.85, "cypress"),
            (5.18, -4.52, 1.05, "oak"), (5.82, -4.42, 1.15, "cypress"),
            (5.05, -5.35, 0.95, "oak"), (6.38, -5.85, 1.14, "oak"),
            (5.35, -6.55, 1.18, "oak"), (6.05, -6.95, 1.22, "cypress"),
            (4.96, -7.02, 0.92, "oak"),
            (-3.12, -3.30, 0.68, "cypress"), (-0.08, -3.12, 0.62, "oak"),
            (3.26, -3.32, 0.68, "cypress"),
        ]
        for tx, tz, sc, kind in perimeter_trees:
            add_mini_tree(mini, tx, 0.005, tz, sc, kind=kind)

        # Miniature Victorian dusk streetlamps lining the main avenues (clear of pins & walk paths)
        lamp_spots = (
            (-1.46, -0.35), (-1.46, -1.35), (-1.46, -2.95),
            (0.90, -0.35), (0.90, -1.35), (0.90, -2.95),
            (-2.95, -0.52), (2.22, -0.52), (3.42, -1.90),
        )
        for lx, lz in lamp_spots:
            add_lathe(mini, lx, lz, [(0.006, 0.020), (0.032, 0.011), (0.20, 0.007)], "slate-dark", sides=6, smooth=False)
            add_ellipsoid(mini, (lx, 0.218, lz), (0.022, 0.025, 0.022), "bulb", u_segs=7, v_segs=4)
            add_lathe(mini, lx, lz, [(0.236, 0.025), (0.262, 0.001)], "slate-dark", sides=6, smooth=False)

        # Tiny vintage miniature vehicles cruising along the peripheral avenues (clear of pins!)
        for vx, vz, vcol, yaw in ((4.62, -0.76, "poster-red", 2.0), (-3.85, -2.10, "coach-blue", -3.0)):
            add_rot_box(mini, (vx, 0.036, vz), (0.20, 0.044, 0.088), (0, yaw, 0), vcol, bevel=0.010)
            add_rot_box(mini, (vx - 0.01, 0.068, vz), (0.11, 0.034, 0.074), (0, yaw, 0), "paper-light", bevel=0.006)
            add_rot_box(mini, (vx - 0.01, 0.066, vz), (0.095, 0.022, 0.080), (0, yaw, 0), "window-glow")
            for wx_off in (-0.055, 0.055):
                add_rot_box(mini, (vx + wx_off, 0.020, vz), (0.030, 0.028, 0.098), (0, yaw, 0), "road")

        # Low miniature pocket bushes & park benches tucked into street-lot verges
        for bx, bz, bsc in ((-2.30, -0.30, 0.55), (1.96, -0.32, 0.58), (-0.75, -1.68, 0.52)):
            add_bush(mini, bx, 0.005, bz, bsc)

        office, flat, home, coop = self.places_found_later()

        mini.finish("map-landmarks")
        for hotspot, body in (
            ("coach-station", station), ("pub", pub), ("high-street", terrace), ("mayors-office", hall),
            ("detectives-office", office), ("bark-flat", flat), ("paws-room", home), ("co-op", coop),
        ):
            self.room.area(hotspot, body.finish(f"map-{hotspot}"))

    def places_found_later(self) -> tuple[Body, Body, Body]:
        """The miniatures of the places Paws finds out about later, each drawn only once its pin
        is on the map: Starchy & Husk's office, Bark Anthony's flat, Paws's own room and the Co-op."""
        office, flat, home, coop = (self.room.body() for _ in range(4))

        # STARCHY & HUSK — a narrow brick office over a dark shopfront, a magnifying glass sign.
        of_x, of_z = 0.04, -1.46
        add_box(office, (of_x - 0.36, 0.004, of_z - 0.28), (of_x + 0.36, 0.024, of_z + 0.30), "pavement", bevel=0.006)
        add_diorama_building(
            office, of_x, 0.022, of_z, w=0.56, h=0.52, d=0.42,
            wall_part="brick", roof_part="slate-dark", roof_h=0.16, ridge_axis="x",
            shop_part="fascia", trim_part="stone",
            win_cols=3, win_rows=2, lit_mask=[1, 0, 1, 1, 1, 0], chimneys=1,
        )
        # The hanging sign: a brass magnifying glass on a bracket at the right corner.
        add_box(office, (of_x + 0.28, 0.40, of_z + 0.19), (of_x + 0.42, 0.416, of_z + 0.21), "slate-dark")
        add_lathe(office, of_x + 0.37, of_z + 0.20, [(0.300, 0.050), (0.312, 0.050), (0.312, 0.034), (0.300, 0.034)], "brass", sides=14, smooth=False)
        add_rot_box(office, (of_x + 0.39, 0.33, of_z + 0.20), (0.016, 0.10, 0.016), (0, 0, 35), "slate-dark")
        add_box(office, (of_x - 0.20, 0.23, of_z + 0.215), (of_x + 0.20, 0.25, of_z + 0.235), "paper-light")

        # BARK ANTHONY'S FLAT — a tall smart townhouse, cream stucco, a red door and a kennel.
        fl_x, fl_z = 1.60, -1.30
        add_box(flat, (fl_x - 0.34, 0.004, fl_z - 0.24), (fl_x + 0.34, 0.024, fl_z + 0.28), "pavement", bevel=0.006)
        add_diorama_building(
            flat, fl_x, 0.022, fl_z, w=0.50, h=0.62, d=0.38,
            wall_part="stone-warm", roof_part="slate", roof_h=0.18, ridge_axis="x",
            trim_part="paper-light", win_cols=2, win_rows=3, lit_mask=[1, 1, 0, 1, 1, 1], chimneys=2, dormers=1,
        )
        add_box(flat, (fl_x - 0.05, 0.024, fl_z + 0.19), (fl_x + 0.05, 0.17, fl_z + 0.205), "poster-red", bevel=0.004)
        add_ellipsoid(flat, (fl_x + 0.03, 0.10, fl_z + 0.21), (0.008, 0.008, 0.006), "brass", u_segs=6, v_segs=3)
        kx, kz = fl_x + 0.24, fl_z + 0.22
        add_box(flat, (kx - 0.055, 0.024, kz - 0.05), (kx + 0.055, 0.09, kz + 0.05), "brick", bevel=0.005)
        add_pitched_roof(flat, kx, kz, 0.09, 0.11, 0.10, 0.05, "poster-red", ridge_axis="z", overhang=0.01)
        add_box(flat, (kx - 0.025, 0.024, kz + 0.048), (kx + 0.025, 0.07, kz + 0.054), "ink")

        # PAWS'S ROOM — a little lean-to on Gutter Lane: one lit window, a drainpipe, a bin.
        hm_x, hm_z = 0.22, -0.30
        add_box(home, (hm_x - 0.27, 0.004, hm_z - 0.20), (hm_x + 0.27, 0.022, hm_z + 0.21), "pavement", bevel=0.006)
        add_diorama_building(
            home, hm_x, 0.020, hm_z, w=0.40, h=0.32, d=0.30,
            wall_part="brick", roof_part="slate-dark", roof_h=0.15, ridge_axis="x",
            win_cols=1, win_rows=1, lit_mask=[1], chimneys=1, lean_deg=-2.0,
        )
        add_box(home, (hm_x - 0.18, 0.02, hm_z + 0.15), (hm_x - 0.07, 0.20, hm_z + 0.165), "fascia", bevel=0.003)
        add_box(home, (hm_x + 0.19, 0.02, hm_z + 0.12), (hm_x + 0.205, 0.33, hm_z + 0.135), "slate")
        add_lathe(home, hm_x - 0.26, hm_z + 0.14, [(0.02, 0.035), (0.10, 0.032), (0.11, 0.036)], "slate", sides=8, smooth=False)
        # THE CO-OP — a low wide grocer's, its long green fascia and teal awning, crates outside.
        co_x, co_z = 3.02, -1.46
        add_box(coop, (co_x - 0.40, 0.004, co_z - 0.26), (co_x + 0.40, 0.024, co_z + 0.32), "pavement", bevel=0.006)
        add_diorama_building(
            coop, co_x, 0.022, co_z, w=0.66, h=0.36, d=0.40,
            wall_part="facade-warm", roof_part="slate", roof_h=0.10, ridge_axis="x", hip_taper=0.3,
            shop_part="shopfront", awning_part="dome-teal", trim_part="stone",
            win_cols=3, win_rows=1, lit_mask=[1, 1, 1], chimneys=0,
        )
        for i, part in enumerate(("leaf-light", "poster-red", "sign-gold")):
            cx = co_x - 0.22 + i * 0.11
            add_box(coop, (cx - 0.045, 0.024, co_z + 0.24), (cx + 0.045, 0.07, co_z + 0.30), "trunk", bevel=0.004)
            add_ellipsoid(coop, (cx, 0.078, co_z + 0.27), (0.040, 0.016, 0.026), part, u_segs=6, v_segs=3)
        return office, flat, home, coop

    # --- 4. Hotspot `hit_streets`: the uncharted hazy northern street quarter ---

    def uncharted_streets(self) -> None:
        body = self.room.body()
        z_far = self.back
        z_near = self.streets_front
        x_half = 4.666

        add_box(body, (-x_half, 0.0, z_far), (x_half, 0.026, z_near), "haze", bevel=0.010)

        for i in range(-18, 19):
            bx = i * 0.25
            add_flat_rect(body, bx - 0.08, bx + 0.08, 0.0285, z_near - 0.06, z_near - 0.016, "haze-mist")
        # Side cartographic fog-of-war dashed boundary ticks
        for i in range(13):
            bz = z_near - 0.16 - i * 0.27
            for sx_edge in (-x_half + 0.05, x_half - 0.05):
                add_flat_rect(body, sx_edge - 0.025, sx_edge + 0.025, 0.0285, bz - 0.075, bz + 0.075, "haze-mist")

        for sz in (-4.65, -5.58, -6.58):
            add_flat_rect(body, -x_half + 0.12, x_half - 0.12, 0.028, sz - 0.095, sz + 0.095, "haze-street")
        for sx in (-3.65, -2.45, -1.24, 0.68, 2.55, 3.68):
            add_flat_rect(body, sx - 0.085, sx + 0.085, 0.028, z_far + 0.10, z_near - 0.04, "haze-street")
        add_flat_disc(body, -0.28, 0.029, -5.58, 0.36, "haze-street", sides=16)
        add_lathe(body, -0.28, -5.58, [(0.028, 0.21), (0.052, 0.18)], "haze-mist", sides=12, smooth=False)
        add_lathe(body, -0.28, -5.58, [(0.050, 0.075), (0.10, 0.055), (0.24, 0.032), (0.29, 0.001)], "haze-mist", sides=4, twist=math.pi / 4, smooth=False)

        blocks = [
            (-4.12, -4.28, 0.56, 0.09, 0.34, 0.06, 0), (-3.04, -4.28, 0.60, 0.10, 0.36, 0.07, 2),
            (-1.84, -4.28, 0.52, 0.08, 0.32, 0.05, 1), (-0.46, -4.28, 0.62, 0.09, 0.34, 0.06, 3),
            (1.62, -4.28, 0.66, 0.09, 0.36, 0.06, 0), (3.12, -4.28, 0.54, 0.10, 0.34, 0.06, 2),
            (4.18, -4.28, 0.48, 0.09, 0.32, 0.06, 1),
            (-4.15, -5.12, 0.58, 0.13, 0.40, 0.08, 3), (-3.04, -5.12, 0.66, 0.15, 0.42, 0.10, 0),
            (-1.84, -5.12, 0.60, 0.14, 0.40, 0.09, 2), (0.08, -5.12, 0.52, 0.12, 0.38, 0.08, 1),
            (1.62, -5.12, 0.70, 0.15, 0.42, 0.10, 3), (3.12, -5.12, 0.58, 0.14, 0.40, 0.09, 0),
            (4.18, -5.12, 0.50, 0.13, 0.38, 0.08, 2),
            (-4.12, -6.08, 0.62, 0.18, 0.44, 0.11, 2), (-3.04, -6.08, 0.68, 0.21, 0.46, 0.12, 3),
            (-1.84, -6.08, 0.60, 0.19, 0.42, 0.11, 0), (-0.62, -6.08, 0.56, 0.17, 0.42, 0.10, 1),
            (0.20, -6.08, 0.52, 0.18, 0.42, 0.10, 2), (1.58, -6.08, 0.74, 0.21, 0.46, 0.12, 0),
            (3.12, -6.08, 0.62, 0.19, 0.44, 0.11, 3), (4.18, -6.08, 0.56, 0.17, 0.42, 0.10, 1),
            (-4.12, -7.06, 0.66, 0.22, 0.46, 0.12, 0), (-3.04, -7.06, 0.70, 0.26, 0.48, 0.14, 2),
            (-1.84, -7.06, 0.64, 0.24, 0.46, 0.12, 3), (-0.30, -7.06, 0.72, 0.21, 0.46, 0.11, 0),
            (1.58, -7.06, 0.76, 0.25, 0.48, 0.13, 2), (3.12, -7.06, 0.64, 0.22, 0.46, 0.12, 1),
            (4.18, -7.06, 0.60, 0.20, 0.44, 0.11, 3),
        ]
        for bx, bz, bw, bh, bd, rh, style in blocks:
            if style == 3:
                for sx, h_mul in ((-0.25, 1.05), (0.25, 0.82)):
                    sub_w = bw * 0.46
                    sub_h = bh * h_mul
                    sub_x = bx + sx * bw
                    add_box(body, (sub_x - sub_w / 2, 0.025, bz - bd / 2), (sub_x + sub_w / 2, 0.025 + sub_h, bz + bd / 2), "haze-block")
                    add_pitched_roof(body, sub_x, bz, 0.025 + sub_h, sub_w, bd, rh * h_mul, "haze-roof", ridge_axis="x", overhang=0.008)
            else:
                add_box(body, (bx - bw / 2, 0.025, bz - bd / 2), (bx + bw / 2, 0.025 + bh, bz + bd / 2), "haze-block")
                add_pitched_roof(
                    body, bx, bz, 0.025 + bh, bw, bd, rh, "haze-roof",
                    ridge_axis="z" if style == 1 else "x", overhang=0.010,
                    hip_taper=0.28 if style == 2 else 0.0,
                )

        for sx, sz in ((-2.98, -6.12), (1.72, -6.98)):
            add_lathe(body, sx, sz, [(0.22, 0.11), (0.44, 0.04), (0.56, 0.001)], "haze-roof", sides=6, smooth=False)
        # Subtle muted chimney stacks & courtyard silhouettes inside the uncharted quarter
        for chx, chz, chh in ((-4.02, -5.06, 0.24), (-1.74, -5.08, 0.26), (1.72, -5.08, 0.28), (3.02, -6.04, 0.34), (-3.00, -7.02, 0.42)):
            add_box(body, (chx - 0.032, 0.06, chz - 0.032), (chx + 0.032, chh, chz + 0.032), "haze-roof")
        for mtx, mtz in ((-0.92, -5.58), (0.36, -5.58), (-2.18, -4.65), (2.22, -4.65)):
            add_ellipsoid(body, (mtx, 0.065, mtz), (0.065, 0.055, 0.065), "haze-roof", u_segs=6, v_segs=3)

        # Cartographic mist curls softening the corners & edges of the uncharted fog-of-war
        mist_puffs = [
            (-4.42, -4.18, 0.28, 0.048, 0.18), (-4.35, -4.55, 0.36, 0.055, 0.22),
            (-3.92, -4.72, 0.26, 0.045, 0.18), (4.42, -4.18, 0.28, 0.048, 0.18),
            (4.32, -4.60, 0.36, 0.055, 0.22), (3.92, -4.75, 0.24, 0.045, 0.17),
            (-2.15, -6.65, 0.44, 0.075, 0.24), (2.22, -6.58, 0.42, 0.075, 0.24),
        ]
        for mx, mz, rx, ry, rz in mist_puffs:
            add_ellipsoid(body, (mx, 0.036 + ry * 0.45, mz), (rx, ry, rz), "haze-mist", u_segs=8, v_segs=4)

        self.room.hotspot("streets", body.finish("blank-streets"))

    # --- 5. Hotspot `hit_close`: sculpted vintage cartographer's Close Tab ---

    def close_tab(self) -> None:
        lens = self.lens
        x_px, y_px, w_px, h_px = 1190.0, 410.0, 56.0, 160.0
        front = lens.depth_at(y_px + h_px)
        p_tl = lens.at(x_px, y_px, front)
        p_br = lens.at(x_px + w_px, y_px + h_px, front)
        x0, x1 = p_tl.x, p_br.x
        y_top = p_tl.y
        cx = (x0 + x1) / 2
        depth = 0.13
        z0 = front - depth
        z1 = front

        post = self.room.body()

        add_box(post, (x0 - 0.032, 0.0, z0 - 0.025), (x1 + 0.032, 0.065, z1 + 0.025), "fascia-deep", bevel=0.010)
        add_box(post, (x0 - 0.020, 0.062, z0 - 0.015), (x1 + 0.020, 0.105, z1 + 0.015), "brass", bevel=0.008)
        add_box(post, (x0, 0.10, z0), (x1, y_top - 0.05, z1), "fascia", bevel=0.016, segments=2)

        add_box(post, (x0 + 0.038, 0.16, z1 - 0.01), (x1 - 0.038, 0.62, z1 + 0.010), "shopfront", bevel=0.005)
        add_box(post, (x0 + 0.028, 0.15, z1 - 0.006), (x1 - 0.028, 0.168, z1 + 0.014), "brass")
        add_box(post, (x0 + 0.028, 0.61, z1 - 0.006), (x1 - 0.028, 0.628, z1 + 0.014), "brass")

        add_ellipsoid(post, (cx, 0.39, z1 + 0.008), (0.105, 0.105, 0.010), "brass", u_segs=16, v_segs=4)
        add_ellipsoid(post, (cx, 0.39, z1 + 0.013), (0.086, 0.086, 0.008), "fascia-deep", u_segs=16, v_segs=4)
        add_rot_box(post, (cx, 0.39, z1 + 0.018), (0.105, 0.020, 0.012), (0, 0, 45), "sign-gold")
        add_rot_box(post, (cx, 0.39, z1 + 0.018), (0.105, 0.020, 0.012), (0, 0, -45), "sign-gold")
        for rx in (x0 + 0.055, x1 - 0.055):
            for ry in (0.20, 0.58):
                add_ellipsoid(post, (rx, ry, z1 + 0.012), (0.011, 0.011, 0.007), "brass", u_segs=6, v_segs=4)

        add_box(post, (x0 - 0.026, y_top - 0.055, z0 - 0.020), (x1 + 0.026, y_top - 0.005, z1 + 0.022), "fascia-deep", bevel=0.009)
        add_box(post, (x0 - 0.016, y_top - 0.012, z0 - 0.012), (x1 + 0.016, y_top + 0.010, z1 + 0.014), "brass", bevel=0.005)
        add_lathe(
            post, cx, (z0 + z1) / 2,
            [
                (y_top + 0.008, 0.048), (y_top + 0.024, 0.024),
                (y_top + 0.052, 0.038), (y_top + 0.078, 0.016), (y_top + 0.090, 0.001),
            ],
            "sign-gold", sides=12, smooth=True,
        )

        band_y0 = y_top - 0.28
        band_y1 = y_top - 0.085
        add_box(post, (x0 + 0.016, band_y0 - 0.012, z1 - 0.004), (x1 - 0.016, band_y1 + 0.012, z1 + 0.018), "sign-gold", bevel=0.004)
        add_box(post, (x0 + 0.026, band_y0, z1), (x1 - 0.026, band_y1, z1 + 0.025), "poster-red", bevel=0.005)

        lettering = self.room.sign(
            "close-sign",
            "CLOSE",
            "paper-light",
            0.105,
            (cx, (band_y0 + band_y1) / 2, z1 + 0.028),
            spacing=1.18,
        )

        self.room.hotspot("close", post.finish("close-tab"), lettering)

    # --- 6. Pop-up 3D Illustrated Punland City Diorama Skyline (z = -8.0..-13.5) ---

    def diorama_city(self) -> None:
        city = self.room.body()

        add_box(city, (-11.1, -0.02, -13.5), (11.1, 0.18, self.back - 0.06), "leaf", bevel=0.04)

        def add_hill_terrace(
            x_in: float, x_out: float, y_lo: float, y_hi: float, z_front: float, z_back: float, *, blind_arches: bool = False
        ) -> None:
            s = 1.0 if x_out > x_in else -1.0
            slope_w = 0.72
            poly = [(x_in, y_lo), (x_in + s * slope_w, y_hi), (x_out, y_hi), (x_out, y_lo)]
            if s < 0:
                poly = list(reversed(poly))
            add_extrude_xy(city, poly, z_back, z_front, "leaf")
            cap_x0 = min(x_in + s * slope_w, x_out)
            cap_x1 = max(x_in + s * slope_w, x_out)
            add_box(city, (cap_x0, y_hi - 0.02, z_back), (cap_x1, y_hi + 0.035, z_front + 0.02), "leaf-light")
            add_box(city, (cap_x0, y_lo, z_front - 0.04), (cap_x1, y_hi - 0.05, z_front + 0.07), "stone-shade")
            add_box(city, (cap_x0 - 0.02, y_hi - 0.07, z_front - 0.02), (cap_x1 + 0.02, y_hi - 0.01, z_front + 0.10), "stone")
            if blind_arches:
                step = 1.15
                cur = cap_x0 + 0.65
                while cur < cap_x1 - 0.55:
                    add_arch_window_xy(
                        city, cur, y_lo + 0.04, y_hi - 0.22, 0.32, 0.11, z_front + 0.05, z_front + 0.090, "stone-deep", segs=8
                    )
                    add_box(city, (cur - 0.04, y_hi - 0.13, z_front + 0.075), (cur + 0.04, y_hi - 0.06, z_front + 0.112), "stone")
                    add_box(city, (cur - 0.44, y_lo, z_front + 0.05), (cur - 0.34, y_hi - 0.06, z_front + 0.118), "stone")
                    cur += step
                # Crisp dark-iron promenade railing along the retaining wall parapet
                add_box(city, (cap_x0, y_hi + 0.065, z_front + 0.04), (cap_x1, y_hi + 0.088, z_front + 0.068), "slate-dark")
                post_x = cap_x0 + 0.25
                while post_x < cap_x1 - 0.15:
                    add_box(city, (post_x - 0.015, y_hi - 0.01, z_front + 0.04), (post_x + 0.015, y_hi + 0.075, z_front + 0.068), "slate-dark")
                    post_x += 0.90

        add_hill_terrace(-1.72, -10.8, 0.12, 0.56, -8.38, -13.3, blind_arches=True)
        add_hill_terrace(1.72, 10.8, 0.12, 0.56, -8.38, -13.3, blind_arches=True)
        add_hill_terrace(-4.25, -10.6, 0.54, 0.94, -9.15, -13.2)
        add_hill_terrace(4.25, 10.6, 0.54, 1.02, -9.15, -13.2)

        for sx in (-1, 1):
            for st in range(4):
                sx0 = sx * (2.36 - st * 0.14)
                sx1 = sx * (2.20 - st * 0.14)
                add_box(city, (min(sx0, sx1), 0.16, -8.52), (max(sx0, sx1), 0.46 - st * 0.075, -8.10), "stone")

        for bx, by, bz, bsc in (
            (-7.35, 0.54, -8.32, 1.25), (-5.10, 0.54, -8.32, 1.10), (-3.75, 0.54, -8.30, 1.30),
            (-2.65, 0.54, -8.30, 0.95), (2.55, 0.54, -8.30, 1.05), (3.90, 0.54, -8.30, 1.25),
            (5.55, 0.54, -8.32, 1.15), (7.60, 0.54, -8.32, 1.30),
            (-6.60, 0.92, -9.08, 1.15), (5.05, 1.00, -9.08, 1.20), (7.65, 1.00, -9.08, 1.25),
        ):
            add_bush(city, bx, by, bz, bsc)

        # --- CENTRAL SCENIC CANAL & TRUE CURVED 5-ARCH VICTORIAN STONE VIADUCT ---
        add_box(city, (-2.25, 0.14, -13.4), (2.25, 0.19, self.back - 0.06), "river")
        add_flat_rect(city, -2.20, 2.20, 0.194, -9.55, -8.82, "river-deep")
        for rx, rz, rw, tone in (
            (-0.78, -8.14, 0.24, "river-foam"),
            (0.42, -8.34, 0.22, "river-foam"),
            (-1.28, -8.52, 0.28, "river-glint"),
            (-0.62, -8.66, 0.20, "river-glint"),
            (0.64, -8.62, 0.22, "river-glint"),
            (1.30, -8.55, 0.24, "river-glint"),
            (0.05, -8.18, 0.18, "river-foam"),
        ):
            add_flat_rect(city, rx - rw, rx + rw, 0.197, rz - 0.017, rz + 0.017, tone)

        for bx, bz, yaw, hull in ((1.18, -8.25, -14, "brick"), (-1.42, -8.18, 12, "coach-blue")):
            add_rot_box(city, (bx, 0.225, bz), (0.48, 0.062, 0.16), (0, yaw, 0), hull, bevel=0.011)
            add_rot_box(city, (bx - 0.06, 0.280, bz + 0.01), (0.18, 0.070, 0.12), (0, yaw, 0), "paper-light")
            add_rot_box(city, (bx - 0.04, 0.288, bz + 0.075), (0.08, 0.038, 0.022), (0, yaw, 0), "bulb")

        v_z0, v_z1 = -9.46, -8.84
        v_spring = 0.36
        v_deck = 0.86
        arch_xs = (-2.60, -1.30, 0.0, 1.30, 2.60)
        pier_xs = (-3.25, -1.95, -0.65, 0.65, 1.95, 3.25)

        for ax in arch_xs:
            add_box(city, (ax - 0.54, 0.27, v_z0 - 0.04), (ax + 0.54, v_deck - 0.08, v_z0 + 0.10), "dusk")
            add_arch_spandrel_xy(city, ax - 0.65, ax + 0.65, v_spring, v_deck, 0.48, 0.36, v_z0, v_z1, "stone", segs=12)
            add_arch_ring_xy(city, ax, v_spring, 0.47, 0.35, 0.055, v_z1 - 0.02, v_z1 + 0.032, "paper-light", segs=12)
            add_box(city, (ax - 0.055, v_spring + 0.33, v_z1 - 0.01), (ax + 0.055, v_spring + 0.45, v_z1 + 0.052), "stone-warm")

        lamp_tops: list[Point] = []
        for px in pier_xs:
            add_box(city, (px - 0.18, 0.14, v_z0), (px + 0.18, v_spring + 0.05, v_z1), "stone")
            add_lathe(city, px, v_z1 + 0.02, [(0.14, 0.16), (0.34, 0.14), (0.42, 0.001)], "stone-shade", sides=4, smooth=False)
            add_box(city, (px - 0.13, v_spring, v_z1 - 0.02), (px + 0.13, v_deck + 0.12, v_z1 + 0.05), "stone-warm")
            add_lathe(city, px, v_z1 + 0.01, [(v_deck + 0.10, 0.036), (v_deck + 0.16, 0.022), (v_deck + 0.44, 0.014)], "slate-dark", sides=6, smooth=False)
            add_ellipsoid(city, (px, v_deck + 0.48, v_z1 + 0.01), (0.050, 0.058, 0.050), "bulb", u_segs=7, v_segs=4)
            add_lathe(city, px, v_z1 + 0.01, [(v_deck + 0.52, 0.056), (v_deck + 0.57, 0.001)], "slate-dark", sides=6, smooth=False)
            lamp_tops.append((px, v_deck + 0.42, v_z1 + 0.01))

        add_box(city, (-3.45, v_deck - 0.02, v_z0 - 0.04), (3.45, v_deck + 0.04, v_z1 + 0.06), "paper-light")
        add_box(city, (-3.45, v_deck + 0.02, v_z0), (3.45, v_deck + 0.07, v_z1), "road")
        add_box(city, (-3.45, v_deck + 0.05, v_z1 - 0.06), (3.45, v_deck + 0.15, v_z1 + 0.04), "stone")

        tr_x, tr_z, tr_y = -1.32, -9.15, v_deck + 0.07
        add_box(city, (tr_x - 0.42, tr_y + 0.03, tr_z - 0.13), (tr_x + 0.42, tr_y + 0.30, tr_z + 0.13), "poster-red", bevel=0.015)
        add_box(city, (tr_x - 0.44, tr_y + 0.28, tr_z - 0.14), (tr_x + 0.44, tr_y + 0.33, tr_z + 0.14), "paper-light", bevel=0.008)
        add_box(city, (tr_x - 0.38, tr_y + 0.14, tr_z - 0.135), (tr_x + 0.38, tr_y + 0.25, tr_z + 0.138), "bulb")
        for tm in (-0.22, -0.07, 0.07, 0.22):
            add_box(city, (tr_x + tm - 0.014, tr_y + 0.13, tr_z + 0.12), (tr_x + tm + 0.014, tr_y + 0.26, tr_z + 0.144), "poster-red")
        add_box(city, (tr_x - 0.425, tr_y + 0.11, tr_z - 0.135), (tr_x + 0.425, tr_y + 0.132, tr_z + 0.138), "sign-gold")
        add_tube_3d(city, [(tr_x - 0.08, tr_y + 0.33, tr_z), (tr_x, tr_y + 0.45, tr_z), (tr_x + 0.08, tr_y + 0.33, tr_z)], 0.008, "brass", sides=4, smooth=False)

        for i in range(len(lamp_tops) - 1):
            a, b = Vector(lamp_tops[i]), Vector(lamp_tops[i + 1])
            sag_pts = []
            for s in range(7):
                t = s / 6
                p = a.lerp(b, t)
                p.y -= 0.15 * math.sin(math.pi * t)
                sag_pts.append((p.x, p.y, p.z))
            add_tube_3d(city, sag_pts, 0.008, "slate-dark", sides=5, smooth=False)
            for k in (1, 3, 5):
                bp = sag_pts[k]
                add_ellipsoid(city, (bp[0], bp[1] - 0.018, bp[2]), (0.022, 0.024, 0.022), "bulb", u_segs=6, v_segs=3)

        # --- DISTRICT 1: WEST END & COACH DEPOT QUARTER ---
        shed_x, shed_z, shed_y = -6.18, -9.90, 0.94
        add_box(city, (shed_x - 1.12, shed_y, shed_z - 0.85), (shed_x + 1.12, shed_y + 0.44, shed_z + 0.85), "hall", bevel=0.016)
        vault_rings: list[list[Point]] = []
        for vz in (shed_z - 0.88, shed_z + 0.88):
            ring = []
            for i in range(13):
                ang = math.pi * i / 12
                ring.append((shed_x + 1.16 * math.cos(ang), shed_y + 0.43 + 0.62 * math.sin(ang), vz))
            ring.append((shed_x - 1.16, shed_y + 0.40, vz))
            ring.append((shed_x + 1.16, shed_y + 0.40, vz))
            vault_rings.append(ring)
        add_loft(city, vault_rings, "slate", cap_start=True, cap_end=True, smooth=True)
        for rz in (shed_z - 0.56, shed_z, shed_z + 0.56):
            rib_pts = [
                (shed_x + 1.18 * math.cos(math.pi * i / 10), shed_y + 0.43 + 0.64 * math.sin(math.pi * i / 10), rz)
                for i in range(11)
            ]
            add_tube_3d(city, rib_pts, 0.026, "slate-dark", sides=5, smooth=False)
        add_box(city, (shed_x - 0.24, shed_y + 1.00, shed_z - 0.72), (shed_x + 0.24, shed_y + 1.14, shed_z + 0.72), "slate-dark")
        add_box(city, (shed_x - 0.26, shed_y + 1.04, shed_z - 0.68), (shed_x + 0.26, shed_y + 1.10, shed_z + 0.68), "window-glow")

        arch_rx, arch_ry = 0.92, 0.49
        arch_cy = shed_y + 0.42
        arch_poly = [(shed_x + (arch_rx + 0.02) * math.cos(math.pi * i / 14), arch_cy + (arch_ry + 0.01) * math.sin(math.pi * i / 14)) for i in range(15)]
        arch_poly += [(shed_x - arch_rx - 0.02, shed_y + 0.14), (shed_x + arch_rx + 0.02, shed_y + 0.14)]
        add_extrude_xy(city, arch_poly, shed_z + 0.82, shed_z + 0.87, "window-glow")
        add_arch_ring_xy(city, shed_x, arch_cy, arch_rx, arch_ry, 0.08, shed_z + 0.84, shed_z + 0.92, "slate-dark", segs=14)
        add_arch_ring_xy(city, shed_x, arch_cy, arch_rx * 0.56, arch_ry * 0.56, 0.032, shed_z + 0.86, shed_z + 0.90, "slate-dark", segs=12)
        add_box(city, (shed_x - 0.96, arch_cy - 0.02, shed_z + 0.86), (shed_x + 0.96, arch_cy + 0.02, shed_z + 0.91), "slate-dark")
        for mx in (-0.60, -0.20, 0.20, 0.60):
            add_box(city, (shed_x + mx - 0.022, shed_y + 0.14, shed_z + 0.86), (shed_x + mx + 0.022, arch_cy, shed_z + 0.90), "slate-dark")
        for ang_deg in (28, 58, 90, 122, 152):
            a = math.radians(ang_deg)
            add_tube_3d(
                city,
                [(shed_x, arch_cy, shed_z + 0.885), (shed_x + arch_rx * math.cos(a), arch_cy + arch_ry * math.sin(a), shed_z + 0.885)],
                0.015, "slate-dark", sides=5, smooth=False,
            )

        # Tall Victorian Station Clock Tower with cardinal brass dial ticks
        ct_x, ct_z, ct_y = -4.65, -9.85, 0.92
        add_box(city, (ct_x - 0.39, ct_y, ct_z - 0.39), (ct_x + 0.39, ct_y + 1.56, ct_z + 0.39), "brick", bevel=0.016)
        for qy in (ct_y + 0.52, ct_y + 1.04, ct_y + 1.54):
            add_box(city, (ct_x - 0.45, qy - 0.04, ct_z - 0.45), (ct_x + 0.45, qy + 0.05, ct_z + 0.45), "stone")
        add_arch_window_xy(city, ct_x, ct_y + 0.62, ct_y + 0.84, 0.11, 0.10, ct_z + 0.37, ct_z + 0.41, "window-glow", segs=6)
        add_box(city, (ct_x - 0.015, ct_y + 0.62, ct_z + 0.40), (ct_x + 0.015, ct_y + 0.93, ct_z + 0.42), "stone")
        add_ellipsoid(city, (ct_x, ct_y + 1.30, ct_z + 0.38), (0.24, 0.24, 0.045), "brass", u_segs=14, v_segs=5)
        add_ellipsoid(city, (ct_x, ct_y + 1.30, ct_z + 0.408), (0.19, 0.19, 0.032), "bulb", u_segs=14, v_segs=5)
        for deg in (0, 90, 180, 270):
            r = math.radians(deg)
            add_ellipsoid(city, (ct_x + 0.155 * math.cos(r), ct_y + 1.30 + 0.155 * math.sin(r), ct_z + 0.432), (0.016, 0.016, 0.010), "ink", u_segs=6, v_segs=3)
        add_box(city, (ct_x - 0.014, ct_y + 1.29, ct_z + 0.43), (ct_x + 0.014, ct_y + 1.43, ct_z + 0.45), "ink")
        add_box(city, (ct_x - 0.010, ct_y + 1.28, ct_z + 0.43), (ct_x + 0.11, ct_y + 1.31, ct_z + 0.45), "ink")
        add_lathe(
            city, ct_x, ct_z,
            [(ct_y + 1.58, 0.49), (ct_y + 1.88, 0.28), (ct_y + 2.18, 0.11), (ct_y + 2.42, 0.001)],
            "dome-teal", sides=4, twist=math.pi / 4, smooth=False,
        )
        add_lathe(city, ct_x, ct_z, [(ct_y + 2.38, 0.032), (ct_y + 2.66, 0.008)], "sign-gold", sides=7, smooth=False)

        # Warm festive string-light festoon linking Clock Tower across the alley to Old Town!
        f_a, f_b = Vector((ct_x + 0.36, ct_y + 0.94, ct_z + 0.36)), Vector((-3.98, 1.56, -9.36))
        fest_pts = []
        for s in range(7):
            t = s / 6
            p = f_a.lerp(f_b, t)
            p.y -= 0.14 * math.sin(math.pi * t)
            fest_pts.append((p.x, p.y, p.z))
        add_tube_3d(city, fest_pts, 0.007, "slate-dark", sides=4, smooth=False)
        for k in (1, 3, 5):
            bp = fest_pts[k]
            add_ellipsoid(city, (bp[0], bp[1] - 0.016, bp[2]), (0.020, 0.022, 0.020), "bulb", u_segs=6, v_segs=3)

        add_diorama_building(
            city, -7.85, 0.92, -9.95, 1.05, 0.92, 0.85, "brick", "slate",
            roof_h=0.38, win_cols=3, win_rows=2, lit_mask=[1, 0, 1, 1, 1, 0], chimneys=2, dormers=1,
        )
        add_diorama_building(
            city, -8.98, 0.88, -10.50, 1.10, 1.14, 0.90, "facade", "slate-dark",
            roof_h=0.42, win_cols=3, win_rows=3, lit_mask=[0, 1, 1, 1, 0, 1], chimneys=1,
        )
        add_diorama_building(
            city, -6.90, 0.94, -11.30, 1.25, 1.24, 0.95, "hall", "slate",
            roof_h=0.42, win_cols=4, win_rows=2, lit_mask=[1, 1, 0, 1], chimneys=2,
        )

        # --- DISTRICT 2: OLD TOWN & PUB QUARTER ---
        add_diorama_building(
            city, -3.55, 0.56, -9.78, 0.94, 1.06, 0.82, "facade", "slate",
            roof_h=0.40, shop_part="shopfront", awning_part="poster-red",
            win_cols=3, win_rows=2, lit_mask=[1, 1, 0, 1, 1, 1], chimneys=2, dormers=2, lean_deg=2.2,
        )
        add_diorama_building(
            city, -2.50, 0.56, -10.12, 0.84, 1.20, 0.78, "brick", "slate-dark",
            roof_h=0.44, win_cols=2, win_rows=3, lit_mask=[1, 0, 1, 1, 0, 1], chimneys=1, dormers=1, lean_deg=-1.8,
        )
        add_diorama_building(
            city, -3.15, 0.56, -11.40, 1.12, 1.44, 0.92, "facade-warm", "slate",
            roof_h=0.48, win_cols=3, win_rows=3, lit_mask=[1, 1, 1, 0, 1, 0], chimneys=2,
        )
        sp_x, sp_z = -1.78, -11.20
        add_box(city, (sp_x - 0.34, 0.52, sp_z - 0.34), (sp_x + 0.34, 1.72, sp_z + 0.34), "stone-shade", bevel=0.015)
        for sx in (-1, 1):
            add_box(city, (sp_x + sx * 0.32 - 0.06, 0.52, sp_z + 0.24), (sp_x + sx * 0.32 + 0.06, 1.48, sp_z + 0.38), "stone")
        add_box(city, (sp_x - 0.38, 1.66, sp_z - 0.38), (sp_x + 0.38, 1.76, sp_z + 0.38), "stone")
        add_arch_window_xy(city, sp_x, 1.18, 1.46, 0.12, 0.12, sp_z + 0.32, sp_z + 0.365, "window-glow", segs=6)
        add_ellipsoid(city, (sp_x, 0.98, sp_z + 0.345), (0.095, 0.095, 0.025), "brass", u_segs=10, v_segs=4)
        add_lathe(city, sp_x, sp_z, [(1.74, 0.42), (2.32, 0.15), (2.86, 0.001)], "slate", sides=8, smooth=False)
        add_lathe(city, sp_x, sp_z, [(2.82, 0.018), (3.14, 0.008)], "sign-gold", sides=6, smooth=False)
        add_box(city, (sp_x - 0.09, 3.01, sp_z - 0.012), (sp_x + 0.09, 3.04, sp_z + 0.012), "sign-gold")

        # --- DISTRICT 3: HIGH STREET & PUNLAND MUSIC HALL ROTUNDA ---
        add_diorama_building(
            city, 2.10, 0.56, -9.85, 0.88, 0.96, 0.78, "facade", "slate",
            roof_h=0.34, shop_part="shopfront", awning_part="shopfront",
            win_cols=3, win_rows=2, lit_mask=[1, 1, 1, 0, 1, 1], chimneys=1, dormers=1,
        )
        add_diorama_building(
            city, 3.88, 0.56, -9.85, 0.80, 0.94, 0.76, "brick", "slate-dark",
            roof_h=0.35, win_cols=2, win_rows=2, lit_mask=[1, 1, 0, 1], chimneys=1, lean_deg=-1.5,
        )
        mh_x, mh_z, mh_y = 3.02, -10.85, 0.56
        add_lathe(
            city, mh_x, mh_z,
            [(mh_y, 0.96), (mh_y + 0.14, 0.90), (mh_y + 1.06, 0.88), (mh_y + 1.18, 0.96)],
            "facade-warm", sides=16, smooth=True,
        )
        add_lathe(city, mh_x, mh_z, [(mh_y + 1.12, 0.97), (mh_y + 1.20, 0.97)], "stone", sides=16, smooth=False)
        for i in range(7):
            ang = math.radians(-72 + i * 24)
            wx = mh_x + 0.88 * math.sin(ang)
            wz = mh_z + 0.88 * math.cos(ang)
            add_rot_box(city, (wx, mh_y + 0.62, wz), (0.16, 0.40, 0.05), (0, math.degrees(ang), 0), "window-glow")
            add_rot_box(city, (wx, mh_y + 0.84, wz), (0.20, 0.04, 0.07), (0, math.degrees(ang), 0), "paper-light")
            add_ellipsoid(city, (mh_x + 0.92 * math.sin(ang), mh_y + 1.02, mh_z + 0.92 * math.cos(ang)), (0.042, 0.042, 0.032), "brass", u_segs=7, v_segs=3)
            pang = math.radians(-60 + i * 24)
            if abs(math.degrees(pang)) <= 76:
                add_rot_box(
                    city,
                    (mh_x + 0.90 * math.sin(pang), mh_y + 0.62, mh_z + 0.90 * math.cos(pang)),
                    (0.055, 0.94, 0.05), (0, math.degrees(pang), 0), "paper-light",
                )
        add_lathe(
            city, mh_x, mh_z,
            [(mh_y + 1.18, 0.90), (mh_y + 1.46, 0.80), (mh_y + 1.75, 0.55), (mh_y + 1.95, 0.24), (mh_y + 2.04, 0.001)],
            "dome-teal", sides=16, smooth=True,
        )
        for i in range(8):
            ang = math.radians(i * 45)
            rib_pts = [
                (mh_x + r * math.cos(ang), mh_y + y, mh_z + r * math.sin(ang))
                for y, r in ((1.19, 0.91), (1.46, 0.81), (1.75, 0.56), (1.95, 0.25))
            ]
            add_tube_3d(city, rib_pts, 0.017, "brass", sides=5, smooth=False)
        # Warm glowing cupola lantern core right below the golden lyre!
        add_lathe(city, mh_x, mh_z, [(mh_y + 2.00, 0.16), (mh_y + 2.06, 0.15)], "sign-gold", sides=10, smooth=True)
        add_lathe(city, mh_x, mh_z, [(mh_y + 2.06, 0.13), (mh_y + 2.16, 0.13)], "bulb", sides=10, smooth=False)
        add_lathe(city, mh_x, mh_z, [(mh_y + 2.16, 0.15), (mh_y + 2.24, 0.06)], "sign-gold", sides=10, smooth=True)
        for sx in (-1, 1):
            arm_pts = [
                (mh_x + sx * 0.03, mh_y + 2.24, mh_z),
                (mh_x + sx * 0.13, mh_y + 2.30, mh_z),
                (mh_x + sx * 0.15, mh_y + 2.42, mh_z),
                (mh_x + sx * 0.10, mh_y + 2.52, mh_z),
                (mh_x + sx * 0.13, mh_y + 2.56, mh_z),
            ]
            add_tube_3d(city, arm_pts, 0.017, "sign-gold", sides=5, smooth=True)
        add_tube_3d(city, [(mh_x - 0.11, mh_y + 2.50, mh_z), (mh_x + 0.11, mh_y + 2.50, mh_z)], 0.014, "sign-gold", sides=5, smooth=False)
        for sx in (-0.04, 0.0, 0.04):
            add_tube_3d(city, [(mh_x + sx, mh_y + 2.25, mh_z), (mh_x + sx, mh_y + 2.50, mh_z)], 0.007, "bulb", sides=4, smooth=False)

        # --- DISTRICT 4: EAST CIVIC HILL & GRAND CLASSICAL TOWN HALL ---
        th_x, th_z, th_y = 6.35, -10.38, 1.02
        add_box(city, (th_x - 1.56, th_y, th_z - 0.78), (th_x + 1.56, th_y + 0.96, th_z + 0.72), "stone-warm", bevel=0.018)
        add_box(city, (th_x - 1.64, th_y + 0.92, th_z - 0.84), (th_x + 1.64, th_y + 1.04, th_z + 0.78), "stone")
        for wx in (-1.22, -0.88, 0.88, 1.22):
            add_arch_window_xy(city, th_x + wx, th_y + 0.24, th_y + 0.64, 0.10, 0.10, th_z + 0.70, th_z + 0.745, "window-glow", segs=6)
            add_box(city, (th_x + wx - 0.12, th_y + 0.22, th_z + 0.71), (th_x + wx + 0.12, th_y + 0.26, th_z + 0.77), "paper-light")
        add_box(city, (th_x - 0.70, th_y, th_z + 0.65), (th_x + 0.70, th_y + 0.12, th_z + 1.04), "stone")
        add_box(city, (th_x - 0.58, th_y + 0.12, th_z + 0.70), (th_x + 0.58, th_y + 0.88, th_z + 0.76), "stone-shade")
        for wx in (-0.34, 0.0, 0.34):
            add_arch_window_xy(city, th_x + wx, th_y + 0.18, th_y + 0.62, 0.09, 0.09, th_z + 0.74, th_z + 0.78, "window-glow", segs=6)
        for cx_off in (-0.54, -0.18, 0.18, 0.54):
            add_lathe(
                city, th_x + cx_off, th_z + 0.95,
                [(th_y + 0.11, 0.068), (th_y + 0.18, 0.048), (th_y + 0.86, 0.044), (th_y + 0.93, 0.065)],
                "paper-light", sides=9, smooth=True,
            )
        ped_outer = [(th_x - 0.78, th_y + 0.92), (th_x + 0.78, th_y + 0.92), (th_x, th_y + 1.36)]
        add_extrude_xy(city, ped_outer, th_z + 0.68, th_z + 1.04, "stone")
        ped_inner = [(th_x - 0.60, th_y + 0.97), (th_x + 0.60, th_y + 0.97), (th_x, th_y + 1.27)]
        add_extrude_xy(city, ped_inner, th_z + 1.01, th_z + 1.055, "stone-warm")
        add_box(city, (th_x - 0.76, th_y + 0.89, th_z + 0.98), (th_x + 0.76, th_y + 0.95, th_z + 1.06), "paper-light")
        add_ellipsoid(city, (th_x, th_y + 1.08, th_z + 1.06), (0.085, 0.085, 0.025), "sign-gold", u_segs=9, v_segs=4)

        add_pitched_roof(city, th_x, th_z, th_y + 1.02, 3.12, 1.50, 0.30, "slate", ridge_axis="x", hip_taper=0.22)
        add_lathe(city, th_x, th_z, [(th_y + 1.24, 0.62), (th_y + 1.58, 0.58), (th_y + 1.66, 0.64)], "paper-light", sides=16, smooth=True)
        for i in range(6):
            ang = math.radians(-70 + i * 28)
            add_rot_box(
                city,
                (th_x + 0.59 * math.sin(ang), th_y + 1.44, th_z + 0.59 * math.cos(ang)),
                (0.11, 0.22, 0.04), (0, math.degrees(ang), 0), "bulb",
            )
        add_lathe(
            city, th_x, th_z,
            [(th_y + 1.64, 0.62), (th_y + 1.94, 0.52), (th_y + 2.18, 0.27), (th_y + 2.32, 0.001)],
            "dome-teal", sides=16, smooth=True,
        )
        for i in range(8):
            ang = math.radians(i * 45)
            rib_pts = [
                (th_x + r * math.cos(ang), th_y + y, th_z + r * math.sin(ang))
                for y, r in ((1.66, 0.63), (1.94, 0.53), (2.18, 0.28))
            ]
            add_tube_3d(city, rib_pts, 0.015, "brass", sides=5, smooth=False)
        add_lathe(city, th_x, th_z, [(th_y + 2.28, 0.16), (th_y + 2.46, 0.14), (th_y + 2.52, 0.17)], "paper-light", sides=10, smooth=True)
        add_lathe(city, th_x, th_z, [(th_y + 2.32, 0.15), (th_y + 2.44, 0.15)], "bulb", sides=10, smooth=False)
        add_lathe(city, th_x, th_z, [(th_y + 2.50, 0.15), (th_y + 2.66, 0.04), (th_y + 2.86, 0.001)], "sign-gold", sides=10, smooth=True)
        # Twin fluttering crimson civic flags positioned cleanly INSIDE the 1280x640 viewport!
        for fx in (th_x - 1.12, th_x + 1.06):
            add_lathe(city, fx, th_z + 0.68, [(th_y + 1.02, 0.018), (th_y + 1.62, 0.012)], "brass", sides=6, smooth=False)
            add_ellipsoid(city, (fx, th_y + 1.64, th_z + 0.68), (0.024, 0.024, 0.024), "sign-gold", u_segs=6, v_segs=3)
            add_rot_box(city, (fx + 0.10, th_y + 1.46, th_z + 0.68), (0.20, 0.21, 0.024), (0, -8, 0), "poster-red")
            add_rot_box(city, (fx + 0.26, th_y + 1.45, th_z + 0.66), (0.16, 0.19, 0.024), (0, 10, 0), "poster-red")

        add_diorama_building(
            city, 4.65, 0.90, -10.10, 0.86, 0.90, 0.76, "facade", "slate",
            roof_h=0.34, win_cols=2, win_rows=2, lit_mask=[1, 0, 1, 1], chimneys=1,
        )
        add_diorama_building(
            city, 8.55, 0.98, -10.25, 1.05, 1.04, 0.85, "brick", "slate-dark",
            roof_h=0.38, win_cols=3, win_rows=2, lit_mask=[1, 1, 0, 1, 1, 1], chimneys=2, dormers=1,
        )

        hill_trees = [
            (-8.60, 0.96, -9.25, 1.25, "oak"), (-7.35, 0.96, -9.05, 1.10, "cypress"),
            (-5.28, 0.94, -9.08, 1.05, "oak"), (-4.08, 0.56, -8.82, 1.15, "oak"),
            (-2.08, 0.56, -8.78, 0.95, "cypress"), (-1.92, 0.56, -8.52, 0.78, "oak"),
            (1.75, 0.56, -8.78, 1.00, "oak"), (3.55, 0.56, -8.85, 1.10, "cypress"),
            (4.78, 1.02, -9.35, 1.15, "oak"), (7.80, 1.02, -9.35, 1.25, "oak"),
            (8.22, 1.02, -9.55, 1.10, "cypress"), (5.18, 1.02, -9.45, 0.92, "cypress"),
        ]
        for tx, ty, tz, sc, kind in hill_trees:
            add_mini_tree(city, tx, ty, tz, sc, kind=kind)

        city.finish("diorama-city")

    # --- 7. Poster-Depth Far Skyline & Rolling Hills (STYLE.md depth-1, depth-2, depth-3) ---

    def poster_skyline(self) -> None:
        far = self.room.body()

        z1 = -18.5
        blocks_1 = [
            (-14.5, -11.2, 2.15), (-11.4, -8.6, 2.55), (-8.8, -6.2, 2.25),
            (-6.4, -4.4, 2.65), (-4.6, -2.0, 2.00), (-2.2, 2.0, 1.35),
            (1.8, 4.2, 2.25), (4.0, 6.6, 2.55), (6.4, 9.6, 2.65), (9.4, 14.5, 2.20),
        ]
        for x0, x1, h in blocks_1:
            add_box(far, (x0, -0.4, z1 - 0.8), (x1, h, z1), "depth-1")
            if (x1 - x0) < 3.0 and h > 2.20:
                add_pitched_roof(far, (x0 + x1) / 2, z1 - 0.4, h, x1 - x0, 0.8, 0.42, "depth-1", overhang=0.0)

        for sx in (-10.6, -9.9):
            add_lathe(far, sx, z1 - 0.35, [(2.50, 0.16), (3.65, 0.095)], "depth-1", sides=7, smooth=False)
        add_lathe(far, 5.25, z1 - 0.35, [(2.50, 0.30), (3.45, 0.08), (3.85, 0.001)], "depth-1", sides=6, smooth=False)

        tw_x, tw_z = -4.25, z1 - 0.3
        add_lathe(far, tw_x, tw_z, [(1.9, 0.28), (4.05, 0.14)], "depth-1", sides=10, smooth=False)
        for ty, tr in ((2.85, 0.58), (3.26, 0.74), (3.66, 0.50)):
            add_lathe(far, tw_x, tw_z, [(ty, tr * 0.72), (ty + 0.12, tr), (ty + 0.20, tr * 0.68)], "depth-1", sides=12, smooth=False)
        add_lathe(far, tw_x, tw_z, [(4.02, 0.07), (4.82, 0.015)], "depth-1", sides=6, smooth=False)
        add_ellipsoid(far, (tw_x, 4.84, tw_z), (0.060, 0.060, 0.060), "poster-red", u_segs=7, v_segs=4)

        for lx, ly in (
            (-10.2, 1.98), (-9.6, 2.22), (-5.5, 2.30), (-5.0, 2.02),
            (2.4, 1.90), (4.6, 2.15), (5.2, 2.32), (7.5, 2.25), (8.3, 2.05),
        ):
            add_box(far, (lx - 0.075, ly - 0.095, z1 - 0.01), (lx + 0.075, ly + 0.095, z1 + 0.03), "window-glow")

        z2 = -28.0
        hill2_outline = [
            (-24.0, -0.5), (-24.0, 2.2), (-17.5, 2.7), (-11.5, 3.1),
            (-7.0, 2.5), (-3.2, 2.7), (0.0, 1.85), (4.0, 2.6),
            (9.0, 3.2), (14.5, 2.8), (24.0, 2.3), (24.0, -0.5),
        ]
        add_extrude_xy(far, hill2_outline, z2 - 0.4, z2, "depth-2")

        z3 = -38.0
        hill3_outline = [
            (-34.0, -0.5), (-34.0, 2.5), (-22.0, 3.3), (-13.0, 2.7),
            (-5.0, 3.0), (1.0, 2.25), (9.5, 3.4), (19.0, 3.8),
            (34.0, 2.9), (34.0, -0.5),
        ]
        add_extrude_xy(far, hill3_outline, z3 - 0.4, z3, "depth-3")

        far.finish("poster-skyline")

    # --- 8. Indie Dusk Travel-Poster Sky, Clouds, Moon, Stars & Vintage PUNLAND Cartouche ---

    def sky_and_cartouche(self) -> None:
        lens = self.lens
        sky = self.room.body()

        sky_z = -78.0
        sky_l, sky_r = -140.0, 140.0

        def sky_strip(y_top_px: float, y_bot_px: float, part: str) -> None:
            yt = lens.at(640, y_top_px, sky_z).y
            yb = max(-1.2, lens.at(640, y_bot_px, sky_z).y)
            if yt <= yb:
                return
            sky.plate(
                [(sky_l, yb, sky_z), (sky_r, yb, sky_z), (sky_r, yt, sky_z), (sky_l, yt, sky_z)],
                part,
                (0, 0, 1),
            )

        sky_strip(-300, 0, "dusk")
        for band in range(SKY_BANDS):
            y0 = 230.0 * band / SKY_BANDS
            y1 = 230.0 * (band + 1) / SKY_BANDS
            sky_strip(y0, y1, f"sky-{band}")
        sky_strip(230, 440, "horizon")

        cloud_z = -54.0
        m_px = lens.metres(cloud_z)

        def add_cloud_wisp(cx_px: float, cy_px: float, w_px: float, h_px: float, part: str, z_off: float = 0.0) -> None:
            pt = lens.at(cx_px, cy_px, cloud_z + z_off)
            rx, ry = w_px * m_px, h_px * m_px
            outline = [
                (pt.x - rx, pt.y - ry * 0.25),
                (pt.x + rx, pt.y - ry * 0.25),
                (pt.x + rx * 0.72, pt.y + ry * 0.35),
                (pt.x + rx * 0.28, pt.y + ry * 0.92),
                (pt.x - rx * 0.14, pt.y + ry * 0.78),
                (pt.x - rx * 0.54, pt.y + ry * 0.55),
                (pt.x - rx * 0.86, pt.y + ry * 0.12),
            ]
            sky.plate([(x, y, cloud_z + z_off) for x, y in outline], part, (0, 0, 1))

        # Three clean open-sky cloud banks with zero spire/lyre/cross tangents
        add_cloud_wisp(105, 88, 92, 9, "cloud-cool", 0.0)
        add_cloud_wisp(145, 82, 54, 7, "cloud-mid", 0.15)
        add_cloud_wisp(650, 138, 96, 8, "cloud-warm", 0.0)
        add_cloud_wisp(705, 131, 62, 6, "cloud-mid", 0.15)
        add_cloud_wisp(985, 108, 68, 7, "cloud-mid", 0.0)
        add_cloud_wisp(1018, 114, 52, 5, "cloud-warm", 0.15)

        moon_z = -52.0
        moon_m = lens.metres(moon_z)
        m_pt = lens.at(985, 56, moon_z)
        r_out = 25 * moon_m
        r_in = 21 * moon_m
        ox, oy = 10 * moon_m, 5 * moon_m
        crescent: list[Point] = []
        steps = 16
        for i in range(steps + 1):
            a = math.radians(60 + 240 * i / steps)
            crescent.append((m_pt.x + r_out * math.cos(a), m_pt.y + r_out * math.sin(a), moon_z))
        for i in range(steps, -1, -1):
            a = math.radians(78 + 204 * i / steps)
            crescent.append((m_pt.x + ox + r_in * math.cos(a), m_pt.y + oy + r_in * math.sin(a), moon_z))
        sky.plate(crescent, "bulb", (0, 0, 1))

        stars = [
            (892, 42, 6.5), (1068, 56, 5.2), (1205, 44, 6.2), (1148, 34, 4.5),
            (310, 46, 6.8), (388, 76, 4.6), (835, 74, 4.8), (155, 48, 5.8),
            (78, 68, 4.5), (448, 36, 4.5), (235, 38, 4.2),
        ]
        for sx_px, sy_px, sr_px in stars:
            sp = lens.at(sx_px, sy_px, moon_z)
            sr = sr_px * moon_m
            si = sr * 0.28
            star_pts: list[Point] = []
            for k in range(8):
                ang = k * math.pi / 4
                rad = sr if (k % 2 == 0) else si
                star_pts.append((sp.x + rad * math.cos(ang), sp.y + rad * math.sin(ang), moon_z))
            sky.plate(star_pts, "sign-gold" if sr_px < 6 else "bulb", (0, 0, 1))

        sky.finish("dusk-sky")

        ban_z = -12.5
        bm_px = lens.metres(ban_z)
        b_ctr = lens.at(640, 48, ban_z)
        bw = 266 * bm_px
        bh = 43 * bm_px

        banner = self.room.body()

        for sx in (-1, 1):
            tail_x0 = b_ctr.x + sx * (bw * 0.44)
            tail_x1 = b_ctr.x + sx * (bw * 0.68)
            notch_x = b_ctr.x + sx * (bw * 0.61)
            ty0 = b_ctr.y - bh * 0.56
            ty1 = b_ctr.y + bh * 0.36
            ym = (ty0 + ty1) / 2
            tail_poly = [(tail_x0, ty0), (tail_x1, ty0), (notch_x, ym), (tail_x1, ty1), (tail_x0, ty1)]
            if sx < 0:
                tail_poly = list(reversed(tail_poly))
            add_extrude_xy(banner, tail_poly, ban_z - 0.14, ban_z - 0.05, "shopfront")
            add_box(
                banner,
                (min(tail_x0, b_ctr.x + sx * bw * 0.50), ty0, ban_z - 0.10),
                (max(tail_x0, b_ctr.x + sx * bw * 0.50), ty1, ban_z - 0.01),
                "fascia-deep",
            )
            add_box(
                banner,
                (min(tail_x0, tail_x1 - sx * 0.05), ty1 - 0.035, ban_z - 0.055),
                (max(tail_x0, tail_x1 - sx * 0.05), ty1 - 0.012, ban_z - 0.038),
                "brass",
            )
            add_box(
                banner,
                (min(tail_x0, tail_x1 - sx * 0.05), ty0 + 0.012, ban_z - 0.055),
                (max(tail_x0, tail_x1 - sx * 0.05), ty0 + 0.035, ban_z - 0.038),
                "brass",
            )

        add_box(
            banner,
            (b_ctr.x - bw / 2 - 0.06, b_ctr.y - bh / 2 - 0.05, ban_z - 0.08),
            (b_ctr.x + bw / 2 + 0.06, b_ctr.y + bh / 2 + 0.05, ban_z + 0.02),
            "brass", bevel=0.026,
        )
        add_box(
            banner,
            (b_ctr.x - bw / 2, b_ctr.y - bh / 2, ban_z - 0.04),
            (b_ctr.x + bw / 2, b_ctr.y + bh / 2, ban_z + 0.05),
            "fascia", bevel=0.018,
        )
        add_box(banner, (b_ctr.x - bw * 0.45, b_ctr.y + bh * 0.36, ban_z + 0.04), (b_ctr.x + bw * 0.45, b_ctr.y + bh * 0.40, ban_z + 0.065), "sign-gold")
        add_box(banner, (b_ctr.x - bw * 0.45, b_ctr.y - bh * 0.40, ban_z + 0.04), (b_ctr.x + bw * 0.45, b_ctr.y - bh * 0.36, ban_z + 0.065), "sign-gold")
        for sx in (-1, 1):
            add_rot_box(banner, (b_ctr.x + sx * bw * 0.40, b_ctr.y, ban_z + 0.06), (0.11, 0.11, 0.03), (0, 0, 45), "sign-gold")

        sub_y = b_ctr.y - bh * 0.72
        sub_w = bw * 0.56
        sub_h = bh * 0.42
        add_box(banner, (b_ctr.x - sub_w / 2 - 0.03, sub_y - sub_h / 2 - 0.02, ban_z - 0.06), (b_ctr.x + sub_w / 2 + 0.03, sub_y + sub_h / 2 + 0.02, ban_z + 0.02), "brass", bevel=0.014)
        add_box(banner, (b_ctr.x - sub_w / 2, sub_y - sub_h / 2, ban_z - 0.03), (b_ctr.x + sub_w / 2, sub_y + sub_h / 2, ban_z + 0.04), "paper", bevel=0.009)

        banner.finish("map-cartouche")

        self.room.sign("map-title", "PUNLAND", "sign-gold", bh * 0.62, (b_ctr.x, b_ctr.y, ban_z + 0.065), spacing=1.28)
        self.room.sign("map-subtitle", "CITY MAP", "fascia", sub_h * 0.60, (b_ctr.x, sub_y, ban_z + 0.052), spacing=1.35)


#: The map's `cam_main`: high over the middle of the known town looking down on it, near enough
#: isometric (a long lens from far off), so all of the town Paws walks is in view at once.
CAM_LOOK = (0.12, 0.0, -2.05)
CAM_DOWN = math.radians(48)
CAM_DISTANCE = 9.2
CAM_YFOV = math.radians(28)
#: How much smaller characters are drawn on the map than in a room (`character_scale` on cam_main).
CHARACTER_SCALE = 0.38


def map_camera(cam) -> None:
    """Sets `cam_main` to look down on the map, and the size characters are drawn at on it."""
    look = Vector(CAM_LOOK)
    eye = look + Vector((0.0, math.sin(CAM_DOWN), math.cos(CAM_DOWN))) * CAM_DISTANCE
    cam.location = blender(tuple(eye))
    cam.rotation_euler = (math.pi / 2 - CAM_DOWN, 0, 0)
    cam.data.angle_y = CAM_YFOV
    cam["character_scale"] = CHARACTER_SCALE


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("map", COLOURS)
    diorama = MapDiorama(room)
    diorama.ground_and_folio()
    diorama.cartography()
    diorama.miniature_landmarks()
    diorama.uncharted_streets()
    diorama.close_tab()
    diorama.diorama_city()
    diorama.poster_skyline()
    diorama.sky_and_cartouche()
    map_camera(room.camera())
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


main()
