"""The flyer, object/flyer: the Song Master's lesson flyer, a street songwriting-lessons handbill
resting on the pavement outside the Song Master's house. docs/design/rooms/high-street.svg
(`lesson-flyer`) is the reference: warm cream flyer paper, a poster-red headline banner, and dark
ink details below — sculpted as a softly S-curved sheet with tear-off bottom tabs (one already
torn away), a crisp folded top-right dog-ear corner, wrap-around peeling masking tape at the top,
condensed "SONGS" header lettering, a double-beamed music note emblem on a Song-Master violet
medallion, structured ink copy lines, a perforated tear line, and faint parchment bleed-through
on the reverse side.

    blender -b --factory-startup --python art/blender/flyer.py -- \\
        --out frontend/public/models/objects/flyer.glb \\
        [--previews docs/screenshots/blender/flyer]

Built from scratch every run. Points are in glTF axes, metres: +Y up, the printed side facing +Z.
"""

import math
import os
import sys
from collections.abc import Callable, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

# Palette from docs/design/STYLE.md and frontend/src/presentation/theme.ts.
COLOURS = {
    "paper": "#D9CDB4",       # STYLE.md Accents: Flyer paper
    "paper-fold": "#C9C0AE",  # Warm parchment underside for dog-ear fold & reverse bleed-through
    "headline": "#C8483B",    # STYLE.md Accents: Poster red
    "ink": "#2A1C1A",         # STYLE.md Ink: Architecture frame stroke / print ink
    "tape": "#E3C58A",        # STYLE.md Light: Sign gold (warm buff masking tape)
    "accent": "#8A7FA8",      # STYLE.md Accents: Poster violet (Song Master's hue)
    "gold": "#FFE3A0",        # STYLE.md Light: String-light bulb (warm vintage poster print)
}

#: Overall envelope matching the original flyer (about 0.20 m x 0.25 m, standing on y = 0).
WIDTH = 0.200
HEIGHT = 0.250
THICKNESS = 0.0024

#: Bottom tear-off tabs zone: from y = 0 up to TAB_HEIGHT.
TAB_HEIGHT = 0.044

#: Top-right dog-ear diagonal fold intercepts (crisp fold clearing the centered headline banner).
FOLD_U0 = 0.072              # where crease meets top edge (v = HEIGHT)
FOLD_V0 = HEIGHT - 0.028     # where crease meets right edge (u = WIDTH / 2)


# ---------------------------------------------------------------------------
# Parametric organic paper surface
# ---------------------------------------------------------------------------


def _surface_pos(u: float, v: float) -> Vector:
    """Mid-plane position in glTF coordinates for sheet coordinates (u, v).
    u in [-WIDTH/2, WIDTH/2], v in [0, HEIGHT].

    Art-directed for the game's upper-left key light (-6, 9, 2):
    - Left & center ~80% stays gently arched and warmly lit so the entire "SONGS" headline and
      music medallion pop cleanly at full base saturation.
    - Right ~20% margin rolls smoothly backward so a crisp, graphic STYLE.md two-tone shade
      band sweeps cleanly down the right edge, dog-ear crease, and curling right tear-tab.
    - Along height, a graceful S-curve (recessed lower waist, gently lifted upper arch) gives
      a lively, lightweight paper silhouette from three-quarter and side views.
    """
    half = WIDTH / 2
    s = u / half          # -1 .. +1 (left to right)
    t = v / HEIGHT        #  0 ..  1 (bottom to top)

    # Gentle convex arch + subtle right-edge roll-off so the entire front face ("SONGS" and
    # copy) stays cleanly lit by the upper-left key light while preserving an organic 3D paper bow.
    right_roll = max(0.0, s - 0.55)
    z_bow = -0.0042 * (s * s) * (0.82 + 0.18 * (1.0 - t)) - 0.0065 * (right_roll ** 2.0)

    # Graceful vertical S-wave: subtle forward pitch keeps the whole poster readable and lively
    # from side & three-quarter angles without self-shadowing the front text.
    z_wave = (
        -0.0062 * math.sin(math.pi * t)
        + 0.0048 * (t * t * (0.4 + 0.6 * t))
        - 0.0020 * math.sin(2.0 * math.pi * t)
    )

    x = u * (1.0 - 0.011 * (s * s))
    y = v
    z = z_bow + z_wave + 0.0055
    return Vector((x, y, z))


def surface_frame(u: float, v: float) -> tuple[Vector, Vector, Vector, Vector]:
    """Returns (point, normal, tangent_u, tangent_v) on the mid-plane at (u, v)."""
    eps = 0.001
    p = _surface_pos(u, v)
    pu = (_surface_pos(u + eps, v) - _surface_pos(u - eps, v)) / (2.0 * eps)
    pv = (_surface_pos(u, v + eps) - _surface_pos(u, v - eps)) / (2.0 * eps)
    n = pu.cross(pv).normalized()
    if n.z < 0:
        n = -n
    return p, n, pu.normalized(), pv.normalized()


def surface(u: float, v: float, out: float = 0.0) -> Point:
    """Point on the curved paper surface offset `out` along the outward (+Z) surface normal."""
    p, n, _, _ = surface_frame(u, v)
    return tuple(p + n * out)


# ---------------------------------------------------------------------------
# Smooth bmesh builders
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
    smooth: bool = True,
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


def add_solid_sheet(
    body: Body,
    front_grid: Sequence[Sequence[Point]],
    back_grid: Sequence[Sequence[Point]],
    part: str,
    *,
    smooth: bool = True,
    back_part: str | None = None,
    cap_top: bool = True,
    cap_bottom: bool = True,
) -> list[bmesh.types.BMFace]:
    """Builds a watertight solid paper sheet between `front_grid` and `back_grid` (rows x cols)."""
    bm = body.bm
    rows = len(front_grid)
    cols = len(front_grid[0])
    vf = [[bm.verts.new(blender(p)) for p in row] for row in front_grid]
    vb = [[bm.verts.new(blender(p)) for p in row] for row in back_grid]
    front_faces: list[bmesh.types.BMFace] = []
    back_faces: list[bmesh.types.BMFace] = []
    rim: list[bmesh.types.BMFace] = []

    for r in range(rows - 1):
        for c in range(cols - 1):
            front_faces.append(bm.faces.new((vf[r][c], vf[r][c + 1], vf[r + 1][c + 1], vf[r + 1][c])))
            back_faces.append(bm.faces.new((vb[r][c + 1], vb[r][c], vb[r + 1][c], vb[r + 1][c + 1])))

    if cap_bottom:
        for c in range(cols - 1):
            rim.append(bm.faces.new((vf[0][c + 1], vf[0][c], vb[0][c], vb[0][c + 1])))
    if cap_top:
        for c in range(cols - 1):
            rim.append(bm.faces.new((vf[-1][c], vf[-1][c + 1], vb[-1][c + 1], vb[-1][c])))

    for r in range(rows - 1):
        rim.append(bm.faces.new((vf[r][0], vf[r + 1][0], vb[r + 1][0], vb[r][0])))
        rim.append(bm.faces.new((vf[r + 1][-1], vf[r][-1], vb[r][-1], vb[r + 1][-1])))

    all_faces = front_faces + back_faces + rim
    _paint_faces(body, all_faces, part, smooth=smooth, recalc=True)
    if back_part is not None:
        slot_b = _ensure_slot(body, back_part)
        for f in back_faces:
            f.material_index = slot_b
    for f in rim:
        f.smooth = False
    return all_faces


def add_print_grid(
    body: Body,
    front_grid: Sequence[Sequence[Point]],
    skirt_grid: Sequence[Sequence[Point]],
    part: str,
    *,
    smooth: bool = True,
    back_side: bool = False,
) -> list[bmesh.types.BMFace]:
    """Builds a raised printed graphic layer on top of the paper surface: curved face grid plus
    crisp side skirts tucked cleanly into the paper (omitting the unseen buried back face)."""
    bm = body.bm
    rows = len(front_grid)
    cols = len(front_grid[0])
    vf = [[bm.verts.new(blender(p)) for p in row] for row in front_grid]
    sb = [bm.verts.new(blender(skirt_grid[0][c])) for c in range(cols)]
    st = [bm.verts.new(blender(skirt_grid[-1][c])) for c in range(cols)]
    sl = [sb[0]] + [bm.verts.new(blender(skirt_grid[r][0])) for r in range(1, rows - 1)] + [st[0]]
    sr = [sb[-1]] + [bm.verts.new(blender(skirt_grid[r][-1])) for r in range(1, rows - 1)] + [st[-1]]

    front_faces: list[bmesh.types.BMFace] = []
    rim: list[bmesh.types.BMFace] = []

    for r in range(rows - 1):
        for c in range(cols - 1):
            front_faces.append(bm.faces.new((vf[r][c], vf[r][c + 1], vf[r + 1][c + 1], vf[r + 1][c])))

    for c in range(cols - 1):
        rim.append(bm.faces.new((vf[0][c + 1], vf[0][c], sb[c], sb[c + 1])))
        rim.append(bm.faces.new((vf[-1][c], vf[-1][c + 1], st[c + 1], st[c])))

    for r in range(rows - 1):
        rim.append(bm.faces.new((vf[r][0], vf[r + 1][0], sl[r + 1], sl[r])))
        rim.append(bm.faces.new((vf[r + 1][-1], vf[r][-1], sr[r], sr[r + 1])))

    slot = _ensure_slot(body, part)
    for f in front_faces:
        f.material_index = slot
        f.smooth = smooth
        f.normal_update()
        if (not back_side and f.normal.y > 0) or (back_side and f.normal.y < 0):
            f.normal_flip()
    for f in rim:
        f.material_index = slot
        f.smooth = False
        f.normal_update()

    cx = sum(v.co.x for row in vf for v in row) / (rows * cols)
    cz = sum(v.co.z for row in vf for v in row) / (rows * cols)
    center = Vector((cx, 0.0, cz))
    for f in rim:
        fc = f.calc_center_median()
        out_dir = Vector((fc.x - center.x, 0.0, fc.z - center.z))
        if out_dir.length > 1e-6 and f.normal.dot(out_dir) < 0:
            f.normal_flip()
    return front_faces + rim


def add_print_rect(
    body: Body,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    out_front: float,
    part: str,
    *,
    cols: int = 3,
    rows: int = 1,
    out_skirt: float | None = None,
    surface_fn: Callable[[float, float, float], Point] = surface,
    back_side: bool = False,
) -> None:
    """Curved printed rectangle on the paper surface."""
    if out_skirt is None:
        out_skirt = -(THICKNESS / 2 - 0.0002) if back_side else (THICKNESS / 2 - 0.0002)
    front_grid: list[list[Point]] = []
    skirt_grid: list[list[Point]] = []

    for ir in range(rows + 1):
        v = v0 + (ir / rows) * (v1 - v0)
        row_f: list[Point] = []
        row_s: list[Point] = []
        for ic in range(cols + 1):
            u = u0 + (ic / cols) * (u1 - u0)
            row_f.append(surface_fn(u, v, out_front))
            row_s.append(surface_fn(u, v, out_skirt))
        front_grid.append(row_f)
        skirt_grid.append(row_s)

    add_print_grid(body, front_grid, skirt_grid, part, smooth=True, back_side=back_side)


def add_print_rounded_rect(
    body: Body,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    radius: float,
    out_front: float,
    part: str,
    *,
    cols: int = 6,
    out_skirt: float | None = None,
    surface_fn: Callable[[float, float, float], Point] = surface,
    back_side: bool = False,
) -> None:
    """Curved printed rectangle with crisp corner bevels (straight vertical sides, beveled corners)."""
    if out_skirt is None:
        out_skirt = -(THICKNESS / 2 - 0.0002) if back_side else (THICKNESS / 2 - 0.0002)
    r = min(radius, (u1 - u0) * 0.25, (v1 - v0) * 0.35)
    v_rows = [
        (v0, r),
        (v0 + r, 0.0),
        (v1 - r, 0.0),
        (v1, r),
    ]
    front_grid: list[list[Point]] = []
    skirt_grid: list[list[Point]] = []
    for v, inset in v_rows:
        row_f: list[Point] = []
        row_s: list[Point] = []
        for ic in range(cols + 1):
            u = (u0 + inset) + (ic / cols) * ((u1 - u0) - 2.0 * inset)
            row_f.append(surface_fn(u, v, out_front))
            row_s.append(surface_fn(u, v, out_skirt))
        front_grid.append(row_f)
        skirt_grid.append(row_s)

    add_print_grid(body, front_grid, skirt_grid, part, smooth=True, back_side=back_side)


def add_print_ribbon(
    body: Body,
    path: Sequence[tuple[float, float]],
    width: float,
    out_front: float,
    part: str,
    *,
    closed: bool = False,
    out_skirt: float | None = None,
    surface_fn: Callable[[float, float, float], Point] = surface,
) -> None:
    """Continuous mitered stroke ribbon along a 2D UV polyline (open or closed), conformed to
    the curved paper surface. Produces razor-clean typography with zero overlapping joints."""
    if out_skirt is None:
        out_skirt = THICKNESS / 2 - 0.0002
    n = len(path)
    if n < 2:
        return
    hw = width / 2

    def unit_perp(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
        du, dv = b[0] - a[0], b[1] - a[1]
        length = math.hypot(du, dv) or 1.0
        return (-dv / length, du / length)

    left_uv: list[tuple[float, float]] = []
    right_uv: list[tuple[float, float]] = []
    for i in range(n):
        if not closed and i == 0:
            nu, nv = unit_perp(path[0], path[1])
            scale = 1.0
        elif not closed and i == n - 1:
            nu, nv = unit_perp(path[-2], path[-1])
            scale = 1.0
        else:
            p_prev = path[(i - 1) % n]
            p_curr = path[i]
            p_next = path[(i + 1) % n]
            n1u, n1v = unit_perp(p_prev, p_curr)
            n2u, n2v = unit_perp(p_curr, p_next)
            mu, mv = n1u + n2u, n1v + n2v
            ml = math.hypot(mu, mv)
            if ml < 1e-4:
                nu, nv, scale = n1u, n1v, 1.0
            else:
                nu, nv = mu / ml, mv / ml
                dot = nu * n1u + nv * n1v
                scale = min(1.45, 1.0 / max(0.50, dot))
        u, v = path[i]
        left_uv.append((u + hw * scale * nu, v + hw * scale * nv))
        right_uv.append((u - hw * scale * nu, v - hw * scale * nv))

    bm = body.bm
    vl_f = [bm.verts.new(blender(surface_fn(u, v, out_front))) for u, v in left_uv]
    vr_f = [bm.verts.new(blender(surface_fn(u, v, out_front))) for u, v in right_uv]
    vl_s = [bm.verts.new(blender(surface_fn(u, v, out_skirt))) for u, v in left_uv]
    vr_s = [bm.verts.new(blender(surface_fn(u, v, out_skirt))) for u, v in right_uv]

    slot = _ensure_slot(body, part)
    seg_count = n if closed else n - 1
    for i in range(seg_count):
        j = (i + 1) % n
        ff = bm.faces.new((vr_f[i], vr_f[j], vl_f[j], vl_f[i]))
        ff.material_index = slot
        ff.smooth = True
        ff.normal_update()
        if ff.normal.y > 0:
            ff.normal_flip()

        fl = bm.faces.new((vl_f[i], vl_f[j], vl_s[j], vl_s[i]))
        fr = bm.faces.new((vr_f[j], vr_f[i], vr_s[i], vr_s[j]))
        for f, sign_v, other_v in ((fl, vl_f[i], vr_f[i]), (fr, vr_f[i], vl_f[i])):
            f.material_index = slot
            f.smooth = False
            f.normal_update()
            if f.normal.dot(sign_v.co - other_v.co) < 0:
                f.normal_flip()

    if not closed:
        f0 = bm.faces.new((vl_f[0], vr_f[0], vr_s[0], vl_s[0]))
        f1 = bm.faces.new((vr_f[-1], vl_f[-1], vl_s[-1], vr_s[-1]))
        for f, tip_a, tip_b in ((f0, vl_f[0], vl_f[1]), (f1, vl_f[-1], vl_f[-2])):
            f.material_index = slot
            f.smooth = False
            f.normal_update()
            if f.normal.dot(tip_a.co - tip_b.co) < 0:
                f.normal_flip()


def add_print_ellipse(
    body: Body,
    cu: float,
    cv: float,
    ru: float,
    rv: float,
    out_front: float,
    part: str,
    *,
    sides: int = 16,
    tilt_deg: float = 0.0,
    out_skirt: float | None = None,
    surface_fn: Callable[[float, float, float], Point] = surface,
    back_side: bool = False,
) -> None:
    """Smooth curved oval/disc conformed to the paper surface."""
    if out_skirt is None:
        out_skirt = -(THICKNESS / 2 - 0.0002) if back_side else (THICKNESS / 2 - 0.0002)
    bm = body.bm
    rad = math.radians(tilt_deg)
    ct, st = math.cos(rad), math.sin(rad)

    vc = bm.verts.new(blender(surface_fn(cu, cv, out_front)))
    vf: list[bmesh.types.BMVert] = []
    vs: list[bmesh.types.BMVert] = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        lu = ru * math.cos(a)
        lv = rv * math.sin(a)
        u = cu + lu * ct - lv * st
        v = cv + lu * st + lv * ct
        vf.append(bm.verts.new(blender(surface_fn(u, v, out_front))))
        vs.append(bm.verts.new(blender(surface_fn(u, v, out_skirt))))

    slot = _ensure_slot(body, part)
    for i in range(sides):
        j = (i + 1) % sides
        fc = bm.faces.new((vc, vf[i], vf[j]))
        fc.material_index = slot
        fc.smooth = True
        fc.normal_update()
        if (not back_side and fc.normal.y > 0) or (back_side and fc.normal.y < 0):
            fc.normal_flip()

        fr = bm.faces.new((vf[i], vs[i], vs[j], vf[j]))
        fr.material_index = slot
        fr.smooth = False
        fr.normal_update()
        out_dir = fr.calc_center_median() - vc.co
        if fr.normal.dot(out_dir) < 0:
            fr.normal_flip()


def add_print_star(
    body: Body,
    cu: float,
    cv: float,
    r_outer: float,
    r_inner: float,
    points: int,
    out_front: float,
    part: str,
    *,
    out_skirt: float | None = None,
    surface_fn: Callable[[float, float, float], Point] = surface,
) -> None:
    """Crisp sculpted graphic star / diamond flourish on the curved paper surface."""
    if out_skirt is None:
        out_skirt = THICKNESS / 2 - 0.0002
    bm = body.bm
    vc = bm.verts.new(blender(surface_fn(cu, cv, out_front)))
    vf: list[bmesh.types.BMVert] = []
    vs: list[bmesh.types.BMVert] = []
    n = points * 2
    for i in range(n):
        a = math.pi / 2 + 2.0 * math.pi * i / n
        r = r_outer if i % 2 == 0 else r_inner
        u = cu + r * math.cos(a)
        v = cv + r * math.sin(a)
        vf.append(bm.verts.new(blender(surface_fn(u, v, out_front))))
        vs.append(bm.verts.new(blender(surface_fn(u, v, out_skirt))))

    slot = _ensure_slot(body, part)
    for i in range(n):
        j = (i + 1) % n
        fc = bm.faces.new((vc, vf[i], vf[j]))
        fc.material_index = slot
        fc.smooth = True
        fc.normal_update()
        if fc.normal.y > 0:
            fc.normal_flip()

        fr = bm.faces.new((vf[i], vs[i], vs[j], vf[j]))
        fr.material_index = slot
        fr.smooth = False
        fr.normal_update()
        out_dir = fr.calc_center_median() - vc.co
        if fr.normal.dot(out_dir) < 0:
            fr.normal_flip()


# ---------------------------------------------------------------------------
# Main paper sheet with diagonal dog-ear notch + softly rounded top-left corner
# ---------------------------------------------------------------------------


def _crease_u_max(v: float) -> float:
    half = WIDTH / 2
    if v <= FOLD_V0:
        return half
    frac = (v - FOLD_V0) / (HEIGHT - FOLD_V0)
    return half + frac * (FOLD_U0 - half)


def build_main_sheet(body: Body) -> None:
    """Upper main body of the flyer (from TAB_HEIGHT to HEIGHT), smoothly curved with a
    gently rounded top-left corner and crisp top-right diagonal crease for the dog-ear."""
    half = WIDTH / 2
    n_u = 9
    r_tl = 0.0052
    v_levels = [
        TAB_HEIGHT,
        0.074,
        0.108,
        0.144,
        0.180,
        FOLD_V0,
        FOLD_V0 + 0.48 * (HEIGHT - FOLD_V0),
        HEIGHT - r_tl,
        HEIGHT - r_tl * 0.28,
        HEIGHT,
    ]

    front_grid: list[list[Point]] = []
    back_grid: list[list[Point]] = []
    half_t = THICKNESS / 2

    for v in v_levels:
        u_max = _crease_u_max(v)
        if v > HEIGHT - r_tl:
            dy = v - (HEIGHT - r_tl)
            dx = r_tl - math.sqrt(max(0.0, r_tl * r_tl - dy * dy))
            u_min = -half + dx
        else:
            u_min = -half

        row_f: list[Point] = []
        row_b: list[Point] = []
        for c in range(n_u + 1):
            u = u_min + (c / n_u) * (u_max - u_min)
            row_f.append(surface(u, v, half_t))
            row_b.append(surface(u, v, -half_t))
        front_grid.append(row_f)
        back_grid.append(row_b)

    add_solid_sheet(body, front_grid, back_grid, "paper", smooth=True)


# ---------------------------------------------------------------------------
# Folded top-right dog-ear corner flap
# ---------------------------------------------------------------------------


def build_dog_ear(body: Body) -> None:
    """Crisp, compact folded-over top-right dog-ear flap hinged along the diagonal crease,
    with a gently softened apex matching the sheet's rounded corners."""
    half = WIDTH / 2
    p0 = Vector((FOLD_U0, HEIGHT, 0.0))
    p1 = Vector((half, FOLD_V0, 0.0))
    corner = Vector((half, HEIGHT, 0.0))

    d = (p1 - p0).normalized()
    proj = p0 + d * (corner - p0).dot(d)
    folded_tip = proj - (corner - proj)

    n_along = 3
    n_out = 3
    front_grid: list[list[Point]] = []
    back_grid: list[list[Point]] = []
    half_t = THICKNESS / 2

    for ir in range(n_out + 1):
        k = ir / n_out
        lift = 0.0015 + 0.0032 * math.sin(math.pi * 0.80 * k) + 0.0008 * k
        row_f: list[Point] = []
        row_b: list[Point] = []
        for ic in range(n_along + 1):
            a = ic / n_along
            crease_uv = p0.lerp(p1, a)
            uv = crease_uv.lerp(folded_tip, k * 0.90)
            crown = 0.0005 * math.sin(math.pi * a) * k
            row_f.append(surface(uv.x, uv.y, lift + crown + half_t))
            row_b.append(surface(uv.x, uv.y, lift + crown - half_t))
        front_grid.append(row_f)
        back_grid.append(row_b)

    add_solid_sheet(body, front_grid, back_grid, "paper-fold", smooth=True, back_part="paper")


# ---------------------------------------------------------------------------
# Tear-off bottom tabs (5 slots; slot 3 torn away leaving a natural paper tear!)
# ---------------------------------------------------------------------------


def _tab_point(
    u: float,
    v: float,
    out: float,
    z_curl: float,
    y_lift: float,
    splay: float,
) -> Point:
    """Position on an individual curling tear-off tab with smooth C2 zero-slope tangent at
    TAB_HEIGHT so tabs flow seamlessly out of the main sheet."""
    frac_down = max(0.0, min(1.0, (TAB_HEIGHT - v) / TAB_HEIGHT))
    p, n, _, _ = surface_frame(u, v)
    bend = frac_down ** 2.40
    p_curled = p + Vector((splay * bend, y_lift * bend, z_curl * bend))
    if y_lift == 0.0 and v <= 0.0005:
        p_curled.y = max(0.0, p_curled.y)
    return tuple(p_curled + n * out)


def build_tear_tabs(body: Body) -> None:
    """Builds 5 street-flyer tear-off tab slots along the bottom edge (v = 0..TAB_HEIGHT),
    with mini printed contact markings on each intact tab and a realistic torn stub in slot #3."""
    half = WIDTH / 2
    gap = 0.0018
    n_slots = 5
    slot_w = (WIDTH - (n_slots - 1) * gap) / n_slots
    half_t = THICKNESS / 2

    tab_specs = [
        (+0.0115, 0.000, -0.0022),  # tab 0 (far left): gentle forward curl, grounded
        (-0.0075, 0.000, -0.0005),  # tab 1 (mid-left): soft backward curl, grounded
        (+0.0065, 0.000, +0.0004),  # tab 2 (center): gentle forward curl, grounded
        None,                       # tab 3 (mid-right): TORN OFF!
        (+0.0145, 0.0038, +0.0030), # tab 4 (far right): lively breeze curl up & forward
    ]

    for i, spec in enumerate(tab_specs):
        u0 = -half + i * (slot_w + gap)
        u1 = u0 + slot_w
        um = (u0 + u1) / 2

        if spec is None:
            stub_v = [
                TAB_HEIGHT - 0.0018,
                TAB_HEIGHT - 0.0052,
                TAB_HEIGHT - 0.0030,
                TAB_HEIGHT - 0.0068,
                TAB_HEIGHT - 0.0042,
                TAB_HEIGHT - 0.0020,
            ]
            cols = len(stub_v)
            front_grid: list[list[Point]] = [[], []]
            back_grid: list[list[Point]] = [[], []]
            for c, vb in enumerate(stub_v):
                u = u0 + (u1 - u0) * c / (cols - 1)
                curl_tip = 0.0006 * math.sin(math.pi * c / (cols - 1))
                front_grid[0].append(surface(u, vb, half_t + curl_tip))
                back_grid[0].append(surface(u, vb, -half_t + curl_tip))
                front_grid[1].append(surface(u, TAB_HEIGHT, half_t))
                back_grid[1].append(surface(u, TAB_HEIGHT, -half_t))
            add_solid_sheet(body, front_grid, back_grid, "paper", smooth=False, cap_top=False)
            continue

        z_curl, y_lift, splay = spec
        n_v = 4
        n_u = 1  # Lean 1-column width per 38 mm strip saves 80 tris with zero loss of curve smoothness!
        front_grid = []
        back_grid = []

        for ir in range(n_v + 1):
            v_base = TAB_HEIGHT * (ir / n_v)
            inset = 0.0011 if ir == 0 else 0.0
            row_f: list[Point] = []
            row_b: list[Point] = []
            for ic in range(n_u + 1):
                u = (u0 + inset) + (ic / n_u) * ((u1 - u0) - 2.0 * inset)
                if ir == n_v:
                    # Flush tangential join right along v = TAB_HEIGHT
                    row_f.append(surface(u, TAB_HEIGHT, half_t))
                    row_b.append(surface(u, TAB_HEIGHT, -half_t))
                else:
                    row_f.append(_tab_point(u, v_base, half_t, z_curl, y_lift, splay))
                    row_b.append(_tab_point(u, v_base, -half_t, z_curl, y_lift, splay))
            front_grid.append(row_f)
            back_grid.append(row_b)

        add_solid_sheet(body, front_grid, back_grid, "paper", smooth=True, cap_top=False)

        def tab_surf(
            uu: float,
            vv: float,
            oo: float,
            zc: float = z_curl,
            yl: float = y_lift,
            sp: float = splay,
        ) -> Point:
            return _tab_point(uu, vv, oo, zc, yl, sp)

        add_print_rect(
            body,
            um - 0.0095,
            um + 0.0095,
            0.0325,
            0.0365,
            half_t + 0.0007,
            "headline",
            cols=1,
            rows=1,
            surface_fn=tab_surf,
        )
        add_print_rect(
            body,
            um - 0.0062,
            um - 0.0024,
            0.0080,
            0.0285,
            half_t + 0.0007,
            "ink",
            cols=1,
            rows=2,
            surface_fn=tab_surf,
        )
        add_print_rect(
            body,
            um + 0.0018,
            um + 0.0052,
            0.0115,
            0.0285,
            half_t + 0.0007,
            "ink",
            cols=1,
            rows=1,
            surface_fn=tab_surf,
        )


# ---------------------------------------------------------------------------
# Sleek wrap-around peeling masking tape strip at the top edge
# ---------------------------------------------------------------------------


def build_masking_tape(body: Body) -> None:
    """A sleek, thin strip of warm buff masking tape folded neatly OVER the top edge of the
    flyer with hand-torn angled ends and a gently peeling corner — zero pinching on the rim
    and charismatic handmade detail from front, three-quarter, side, and back."""
    tape_len = 0.054
    tape_t = 0.0009
    cx = -0.020
    half_paper = THICKNESS / 2

    # Clean U-wrap profile relative to the top paper edge (v = HEIGHT), clearly proud of the sheet:
    wrap_profile = [
        (-0.0145, half_paper + 0.0016),   # front adhered bottom edge
        (-0.0045, half_paper + 0.0017),   # front mid adhered
        (+0.0014, half_paper + 0.0020),   # front corner clearing top paper rim
        (+0.0040, +0.0000),               # snug rounded crest arching cleanly over top edge
        (+0.0012, -half_paper - 0.0020),  # back corner clearing top paper rim
        (-0.0115, -half_paper - 0.0038),  # back flap draping loosely down behind flyer
    ]

    n_a = 5
    front_grid: list[list[Point]] = []
    back_grid: list[list[Point]] = []

    for iw, (v_off, out_base) in enumerate(wrap_profile):
        iw_prev = max(0, iw - 1)
        iw_next = min(len(wrap_profile) - 1, iw + 1)
        dv_seg = wrap_profile[iw_next][0] - wrap_profile[iw_prev][0]
        do_seg = wrap_profile[iw_next][1] - wrap_profile[iw_prev][1]
        seg_len = math.hypot(dv_seg, do_seg) or 1.0
        n_v = -do_seg / seg_len
        n_o = dv_seg / seg_len

        row_f: list[Point] = []
        row_b: list[Point] = []
        for ia in range(n_a + 1):
            fa = ia / n_a
            # Subtle hand-torn angled ends: bottom front edge slightly longer on left, top crest
            # slightly shifted so ends read as hand-ripped masking tape rather than a ruled bar!
            end_bias = -0.0020 * (1.0 - iw / (len(wrap_profile) - 1)) if ia == 0 else (
                +0.0018 * (iw / (len(wrap_profile) - 1)) if ia == n_a else 0.0
            )
            aa = (fa - 0.5) * tape_len + end_bias
            # Gentle diagonal hand-stuck tilt on the front and back hanging legs
            skew = (
                -0.0044 * (fa - 0.5) if iw == 0
                else (-0.0018 * (fa - 0.5) if iw == 1
                      else (+0.0034 * (fa - 0.5) if iw == 5 else 0.0))
            )
            u = cx + aa
            v_target = HEIGHT + v_off + skew
            v_sheet = min(HEIGHT, v_target)
            dv_over = max(0.0, v_target - HEIGHT)

            p, n, _, tv = surface_frame(u, v_sheet)
            # Delicate peeling lift on the front right end & back left corner
            peel_front = 0.0020 * (max(0.0, (fa - 0.52) / 0.48) ** 1.6) if iw <= 1 else 0.0
            peel_back = -0.0032 * (max(0.0, (0.48 - fa) / 0.48) ** 1.6) if iw == 5 else 0.0
            pos = p + tv * dv_over + n * (out_base + peel_front + peel_back)
            tape_norm = (tv * n_v + n * n_o).normalized()

            row_f.append(tuple(pos + tape_norm * (tape_t * 0.55)))
            row_b.append(tuple(pos - tape_norm * (tape_t * 0.45)))
        front_grid.append(row_f)
        back_grid.append(row_b)

    add_solid_sheet(body, front_grid, back_grid, "tape", smooth=True)


# ---------------------------------------------------------------------------
# Printed poster graphics: centered banner, clean "SONGS", music emblem, copy & back ghost
# ---------------------------------------------------------------------------


def _draw_ribbon_letter(
    body: Body,
    char: str,
    uc: float,
    vc: float,
    w: float,
    h: float,
    stroke: float,
    out_front: float,
    out_skirt: float,
    part: str,
) -> None:
    """Sculpts a crisp condensed poster letter (S, O, N, G) with uniform cap height & baseline."""
    hw = w / 2 - stroke / 2
    hh = h / 2 - stroke / 2
    hs = stroke / 2
    c = min(hw * 0.42, hh * 0.24)

    def pt(x: float, y: float) -> tuple[float, float]:
        return (uc + x, vc + y)

    if char == "O":
        path = [
            pt(-hw + c, +hh),
            pt(+hw - c, +hh),
            pt(+hw, +hh - c),
            pt(+hw, -hh + c),
            pt(+hw - c, -hh),
            pt(-hw + c, -hh),
            pt(-hw, -hh + c),
            pt(-hw, +hh - c),
        ]
        add_print_ribbon(body, path, stroke, out_front, part, closed=True, out_skirt=out_skirt)
    elif char == "S":
        # Sleek 8-point condensed S (saves 24 tris per S while looking cleaner!)
        path = [
            pt(+hw, +hh - c * 0.4),
            pt(+hw - c, +hh),
            pt(-hw + c, +hh),
            pt(-hw, +hh - c),
            pt(-hw, +0.08 * hh),
            pt(+hw, -0.08 * hh),
            pt(+hw, -hh + c),
            pt(+hw - c, -hh),
            pt(-hw + c, -hh),
            pt(-hw, -hh + c * 0.4),
        ]
        add_print_ribbon(body, path, stroke, out_front, part, closed=False, out_skirt=out_skirt)
    elif char == "N":
        # Exact cap-height vertical stems + clean inner diagonal (zero acute miter spikes!)
        add_print_rect(
            body, uc - hw - hs, uc - hw + hs, vc - hh - hs, vc + hh + hs,
            out_front, part, cols=1, rows=1, out_skirt=out_skirt,
        )
        add_print_rect(
            body, uc + hw - hs, uc + hw + hs, vc - hh - hs, vc + hh + hs,
            out_front, part, cols=1, rows=1, out_skirt=out_skirt,
        )
        add_print_ribbon(
            body,
            [pt(-hw + hs * 0.15, +hh), pt(+hw - hs * 0.15, -hh)],
            stroke * 0.92,
            out_front,
            part,
            closed=False,
            out_skirt=out_skirt,
        )
    elif char == "G":
        path = [
            pt(+hw, +hh - c * 0.5),
            pt(+hw - c, +hh),
            pt(-hw + c, +hh),
            pt(-hw, +hh - c),
            pt(-hw, -hh + c),
            pt(-hw + c, -hh),
            pt(+hw - c, -hh),
            pt(+hw, -hh + c),
            pt(+hw, +0.04 * hh),
            pt(+0.05 * hw, +0.04 * hh),
        ]
        add_print_ribbon(body, path, stroke, out_front, part, closed=False, out_skirt=out_skirt)


def build_headline_banner(body: Body) -> None:
    """Centered iconic poster-red headline banner (`#C8483B`) with cleanly beveled corners,
    warm gold-cream condensed "SONGS" lettering flanked by star flourishes, and a crisp dark
    ink accent rule underneath."""
    half = WIDTH / 2
    half_t = THICKNESS / 2
    banner_out = half_t + 0.0008
    u0, u1 = -0.80 * half, 0.80 * half
    v0, v1 = 0.715 * HEIGHT, 0.865 * HEIGHT

    add_print_rounded_rect(
        body,
        u0,
        u1,
        v0,
        v1,
        radius=0.0032,
        out_front=banner_out,
        part="headline",
        cols=8,
    )

    # Crisp thin dark ink rule bar just below the banner (subdivided across the convex roll-off
    # so it hugs the curved paper cleanly with zero surface clipping).
    add_print_rect(
        body,
        u0 + 0.002,
        u1 - 0.002,
        v0 - 0.0062,
        v0 - 0.0036,
        half_t + 0.0010,
        "ink",
        cols=8,
        rows=1,
    )

    # Warm gold-cream condensed "SONGS" lettering — uniform cap height & generous poster-red margins
    word = "SONGS"
    letter_w = 0.0140
    letter_h = 0.0210
    gap = 0.0058
    total_w = len(word) * letter_w + (len(word) - 1) * gap
    start_u = (u0 + u1) / 2 - total_w / 2 + letter_w / 2
    vc = (v0 + v1) / 2
    for idx, ch in enumerate(word):
        uc = start_u + idx * (letter_w + gap)
        _draw_ribbon_letter(
            body,
            ch,
            uc,
            vc,
            letter_w,
            letter_h,
            stroke=0.0028,
            out_front=banner_out + 0.0006,
            out_skirt=banner_out - 0.0002,
            part="gold",
        )

    for side_sign in (-1.0, 1.0):
        add_print_star(
            body,
            side_sign * 0.65 * half,
            vc,
            0.0046,
            0.0020,
            4,
            banner_out + 0.0006,
            "gold",
            out_skirt=banner_out - 0.0002,
        )


def build_music_emblem_and_copy(body: Body) -> None:
    """Hero middle layout: a smooth Song-Master poster-violet medallion with a bold double-beamed
    musical note (♬) on the left-center, structured dark-ink copy lines on the right, a lower
    callout line with a crisp poster-red star seal, and a perforated dashed tear-off line."""
    half = WIDTH / 2
    half_t = THICKNESS / 2
    medallion_out = half_t + 0.0007
    ink_out = half_t + 0.0010
    note_out = medallion_out + 0.0008

    # Smooth 20-sided poster-violet medallion (Song Master's cardigan violet!)
    mu, mv = -0.044, 0.128
    add_print_ellipse(
        body,
        mu,
        mv,
        0.0298,
        0.0298,
        medallion_out,
        "accent",
        sides=20,
    )

    # Sculpted double-beamed musical note (♬) with smooth oval noteheads & crisp parallel beams
    n1 = (mu - 0.0116, mv - 0.0115)
    n2 = (mu + 0.0094, mv - 0.0072)
    rx, ry = 0.0077, 0.0055
    for nu, nv in (n1, n2):
        add_print_ellipse(
            body,
            nu,
            nv,
            rx,
            ry,
            note_out,
            "ink",
            sides=10,
            tilt_deg=24.0,
            out_skirt=medallion_out - 0.0002,
        )

    stem_w = 0.0028
    dx_stem = rx * 0.88 - stem_w * 0.42
    s1_bot = (n1[0] + dx_stem, n1[1] + 0.0018)
    s1_top = (n1[0] + dx_stem, mv + 0.0160)
    s2_bot = (n2[0] + dx_stem, n2[1] + 0.0018)
    s2_top = (n2[0] + dx_stem, mv + 0.0204)
    add_print_ribbon(body, [s1_bot, s1_top], stem_w, note_out, "ink", out_skirt=medallion_out - 0.0002)
    add_print_ribbon(body, [s2_bot, s2_top], stem_w, note_out, "ink", out_skirt=medallion_out - 0.0002)
    # Primary top beam + sleek secondary sixteenth-note beam parallel underneath!
    beam1_l = (s1_top[0] - stem_w * 0.50, s1_top[1] - 0.0018)
    beam1_r = (s2_top[0] + stem_w * 0.50, s2_top[1] - 0.0018)
    add_print_ribbon(body, [beam1_l, beam1_r], 0.0040, note_out, "ink", out_skirt=medallion_out - 0.0002)
    beam2_l = (s1_top[0] - stem_w * 0.25, s1_top[1] - 0.0080)
    beam2_r = (s2_top[0] + stem_w * 0.25, s2_top[1] - 0.0080)
    add_print_ribbon(body, [beam2_l, beam2_r], 0.0030, note_out, "ink", out_skirt=medallion_out - 0.0002)

    # Structured ink copy lines beside the emblem (right column, finely subdivided across curve)
    col_u0 = -0.004
    ink_bar_out = half_t + 0.00115
    add_print_rect(body, col_u0, 0.077, 0.1475, 0.1560, ink_bar_out, "ink", cols=5, rows=1)
    add_print_rect(body, col_u0, 0.071, 0.1305, 0.1370, ink_bar_out, "ink", cols=5, rows=1)
    add_print_rect(body, col_u0, 0.056, 0.1145, 0.1210, ink_bar_out, "ink", cols=4, rows=1)
    # Crisp poster-red diamond bullet + "RING BELL" callout bar
    add_print_star(body, col_u0 + 0.0040, 0.1015, 0.0045, 0.0025, 4, ink_bar_out, "headline")
    add_print_rect(body, col_u0 + 0.0125, 0.065, 0.0985, 0.1045, ink_bar_out, "ink", cols=4, rows=1)

    # Full-width lower callout bar above the tear line (echoes high-street.svg's lower ink line!)
    add_print_rect(body, -0.76 * half, 0.54 * half, 0.067, 0.0750, ink_bar_out, "ink", cols=6, rows=1)
    # High-contrast poster-red 4-point star seal on lower right
    add_print_star(body, 0.68 * half, 0.071, 0.0085, 0.0038, 4, ink_out, "headline")

    # Crisp perforated tear-off dashed ink line across TAB_HEIGHT
    n_dashes = 7
    dash_span = WIDTH - 0.020
    step = dash_span / n_dashes
    for i in range(n_dashes):
        du0 = -dash_span / 2 + i * step + 0.0028
        du1 = du0 + step - 0.0082
        add_print_rect(
            body,
            du0,
            du1,
            TAB_HEIGHT + 0.0048,
            TAB_HEIGHT + 0.0080,
            half_t + 0.0007,
            "ink",
            cols=1,
            rows=1,
        )


def build_back_ghost_details(body: Body) -> None:
    """Subtle parchment ghost bleed-through on the reverse side of the thin flyer paper
    (beveled banner, circular medallion, and key ink lines in `paper-fold`), so the reverse
    view reads authentically like thin printed handbill paper from 360 degrees."""
    half = WIDTH / 2
    back_out = -(THICKNESS / 2 + 0.00035)
    add_print_rounded_rect(
        body,
        -0.78 * half,
        0.78 * half,
        0.718 * HEIGHT,
        0.862 * HEIGHT,
        radius=0.0032,
        out_front=back_out,
        part="paper-fold",
        cols=5,
        back_side=True,
    )
    add_print_ellipse(
        body,
        -0.044,
        0.128,
        0.0285,
        0.0285,
        back_out,
        "paper-fold",
        sides=16,
        back_side=True,
    )
    add_print_rect(body, -0.004, 0.074, 0.148, 0.155, back_out, "paper-fold", cols=1, rows=1, back_side=True)
    add_print_rect(body, -0.74 * half, 0.52 * half, 0.068, 0.074, back_out, "paper-fold", cols=2, rows=1, back_side=True)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    body = Body({part: material(part, hex_colour) for part, hex_colour in COLOURS.items()})

    build_main_sheet(body)
    build_dog_ear(body)
    build_tear_tabs(body)
    build_masking_tape(body)
    build_headline_banner(body)
    build_music_emblem_and_copy(body)
    build_back_ghost_details(body)

    flyer = body.finish("flyer")
    # Ensure exact resting ground contact at y = 0 (glTF Y -> Blender Z)
    min_z_blender = min(v.co.z for v in flyer.data.vertices)
    if abs(min_z_blender) > 1e-6:
        for v in flyer.data.vertices:
            v.co.z -= min_z_blender
        flyer.data.update()

    anchor("anchor_grip", surface(0.0, HEIGHT / 2, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(flyer, os.path.abspath(args.previews), 0.3, "high-street", "lesson-flyer")


main()
