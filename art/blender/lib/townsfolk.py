"""Shared Punland townsfolk sculpting helpers (#584, quality pass #624).

Builds cast-bar character geometry (docs/design/MODEL_QUALITY.md, docs/design/STYLE.md):
sculpted lofts and curved tubes with tailored waisted torsos, collars/lapels/scarves/belts/pockets,
smoothly blended sleeves and cuffed trousers, mitten/paw hands with thumbs, contoured shoes/boots
with toes and heels, expressive `face.ts`-compatible faces (`eyes`, `pupils`, `eye-shine`,
`eyelids`, `brows`, `mouth`), folded botanical leaf blades, and curved animal tails.

Points are in glTF axes, metres: +Y up, facing +Z, character's left +X.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import bmesh
from mathutils import Vector

from .build import Body, Point, Skin, blend, blender, gltf
from .rig import SIDES, Biped, mirror

#: Profile station: (y, half_width_x, front_z, back_z).
Profile = Sequence[tuple[float, float, float, float]]


# ---------------------------------------------------------------------------
# Core bmesh sculpting primitives writing cleanly into lib.build.Body
# ---------------------------------------------------------------------------


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _assign_part_and_skin(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = True,
    recalc_normals: bool = True,
) -> list[bmesh.types.BMFace]:
    faces_list = list(faces)
    slot_idx = _ensure_slot(body, part)
    for f in faces_list:
        f.material_index = slot_idx
        f.smooth = smooth
    if recalc_normals and faces_list:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces_list)
    if skin is not None:
        verts = {v for f in faces_list for v in f.verts}
        for vert in verts:
            weights = {skin: 1.0} if isinstance(skin, str) else skin(gltf(vert.co))
            if len(weights) > 4:
                weights = dict(sorted(weights.items(), key=lambda kv: -kv[1])[:4])
            total = sum(weights.values())
            if total <= 0:
                continue
            for bone, weight in weights.items():
                if bone not in body.bones:
                    body.bones.append(bone)
                vert[body.deform][body.bones.index(bone)] = weight / total
    return faces_list


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    row_parts: dict[int, str] | None = None,
    flat_rows: set[int] | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed tube through equal-length `rings` (`n >= 3`)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    face_overrides: list[tuple[bmesh.types.BMFace, str]] = []
    flat_faces: list[bmesh.types.BMFace] = []

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
        r_part = row_parts.get(r_idx, part) if row_parts else part
        is_flat = bool(flat_rows and r_idx in flat_rows)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                continue
            faces.append(f)
            if r_part != part:
                face_overrides.append((f, r_part))
            if is_flat:
                flat_faces.append(f)

    if cap_start:
        center = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        r0 = v_rings[0]
        c_part = row_parts.get(-1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((pv, r0[j], r0[i]))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                face_overrides.append((f, c_part))

    if cap_end:
        center = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
        pv = bm.verts.new(blender(center))
        rn = v_rings[-1]
        c_part = row_parts.get(len(rings) - 1, part) if row_parts else part
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((rn[i], rn[j], pv))
            except ValueError:
                continue
            faces.append(f)
            if c_part != part:
                face_overrides.append((f, c_part))

    _assign_part_and_skin(body, faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, p_name in face_overrides:
        f.material_index = _ensure_slot(body, p_name)
    for f in flat_faces:
        f.smooth = False
    return faces


def add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    *,
    smooth: bool = True,
    close_u: bool = False,
    inner_part: str | None = None,
    row_parts: dict[int, str] | None = None,
) -> list[bmesh.types.BMFace]:
    """Builds a watertight solid shell between `outer_grid` and `inner_grid` (rows x cols)."""
    bm = body.bm
    rows = len(outer_grid)
    cols = len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []
    face_band: list[tuple[bmesh.types.BMFace, str]] = []

    u_range = cols if close_u else cols - 1
    for r in range(rows - 1):
        band_part = row_parts.get(r, part) if row_parts else part
        in_part = inner_part if inner_part is not None else band_part
        for c in range(u_range):
            cn = (c + 1) % cols
            fo = bm.faces.new((vo[r][c], vo[r][cn], vo[r + 1][cn], vo[r + 1][c]))
            fi = bm.faces.new((vi[r][cn], vi[r][c], vi[r + 1][c], vi[r + 1][cn]))
            faces.extend((fo, fi))
            if band_part != part:
                face_band.append((fo, band_part))
            if in_part != part:
                face_band.append((fi, in_part))

    top_part = row_parts.get(0, part) if row_parts else part
    bot_part = row_parts.get(rows - 2, part) if row_parts else part
    for c in range(u_range):
        cn = (c + 1) % cols
        ft = bm.faces.new((vo[0][cn], vo[0][c], vi[0][c], vi[0][cn]))
        fb = bm.faces.new((vo[-1][c], vo[-1][cn], vi[-1][cn], vi[-1][c]))
        rim_faces.extend((ft, fb))
        if top_part != part:
            face_band.append((ft, top_part))
        if bot_part != part:
            face_band.append((fb, bot_part))

    if not close_u:
        for r in range(rows - 1):
            band_part = row_parts.get(r, part) if row_parts else part
            fl = bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0]))
            fr = bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1]))
            rim_faces.extend((fl, fr))
            if band_part != part:
                face_band.append((fl, band_part))
                face_band.append((fr, band_part))

    all_faces = faces + rim_faces
    _assign_part_and_skin(body, all_faces, part, skin, smooth=smooth, recalc_normals=True)
    for f, bpart in face_band:
        f.material_index = _ensure_slot(body, bpart)
    for f in rim_faces:
        f.smooth = False
    return all_faces


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    skin: Skin | None,
    *,
    u_segs: int = 8,
    v_segs: int = 4,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Oriented sculpted ellipsoid."""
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
        rings.append(
            [
                xform(rx * cp * math.cos(t), ry * sp, rz * cp * math.sin(t))
                for t in (2 * math.pi * iu / u_segs for iu in range(u_segs))
            ]
        )

    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_start=xform(0.0, -ry, 0.0),
        pole_end=xform(0.0, ry, 0.0),
        smooth=smooth,
    )


def add_curved_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    skin: Skin | None,
    *,
    sides: int = 6,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    row_parts: dict[int, str] | None = None,
    pole_end_extend: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """Lofts an optionally elliptical tube along a 3D polyline `spine`."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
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

        r = radii[i]
        rn, rb = (r, r) if isinstance(r, (int, float)) else r
        rings.append(
            [
                tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )

    end_pole = (
        tuple(pts[-1] + (pts[-1] - pts[-2]).normalized() * pole_end_extend)
        if pole_end_extend > 0
        else None
    )
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        pole_end=end_pole,
        smooth=smooth,
        row_parts=row_parts,
    )


# ---------------------------------------------------------------------------
# Parametric silhouette profiles (for tailored torsos & sculpted heads)
# ---------------------------------------------------------------------------


def sample_profile(profile: Profile, y: float) -> tuple[float, float, float]:
    """Interpolates `(half_width, front_z, back_z)` along a sorted `(y, hw, fz, bz)` profile."""
    if y <= profile[0][0]:
        return profile[0][1], profile[0][2], profile[0][3]
    if y >= profile[-1][0]:
        return profile[-1][1], profile[-1][2], profile[-1][3]
    for a, b in zip(profile, profile[1:], strict=False):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / max(1e-6, b[0] - a[0])
            return (
                a[1] + (b[1] - a[1]) * t,
                a[2] + (b[2] - a[2]) * t,
                a[3] + (b[3] - a[3]) * t,
            )
    return profile[-1][1], profile[-1][2], profile[-1][3]


def profile_point(
    profile: Profile,
    y: float,
    angle_rad: float,
    lift: float = 0.0,
    squircle: float = 0.14,
) -> Point:
    """Point on a profile surface at height `y` and azimuth `angle_rad` (0 = +Z front, pi/2 = +X).
    `squircle` gently squares the chest/back silhouette for tailored garments (0 = pure ellipse)."""
    hw, fz, bz = sample_profile(profile, y)
    cz = 0.5 * (fz + bz)
    rz = max(0.004, 0.5 * (fz - bz))
    s = math.sin(angle_rad)
    c = math.cos(angle_rad)
    if squircle > 0.0:
        sq = 1.0 + squircle * (s * s * c * c)
        rx = hw * sq + lift
        dz = rz * sq + lift
    else:
        rx = hw + lift
        dz = rz + lift
    return (rx * s, y, cz + dz * c)


def loft_profile(
    body: Body,
    profile: Profile,
    part: str,
    skin: Skin | None,
    *,
    segs: int = 12,
    squircle: float = 0.14,
    smooth: bool = True,
    row_parts: dict[int, str] | None = None,
    flat_rows: set[int] | None = None,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed sculpted body from a `(y, hw, fz, bz)` profile."""
    rings = [
        [profile_point(profile, y, 2.0 * math.pi * i / segs, 0.0, squircle) for i in range(segs)]
        for y, _, _, _ in profile
    ]
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        row_parts=row_parts,
        flat_rows=flat_rows,
    )


# ---------------------------------------------------------------------------
# Tailored torso, collars, lapels, scarves, belts & pockets
# ---------------------------------------------------------------------------


def make_torso_profile(
    biped: Biped,
    *,
    w_hip: float,
    d_hip: float,
    w_waist: float,
    d_waist: float,
    w_chest: float,
    d_chest: float,
    hem_drop: float = 0.04,
    hem_flare: float = 1.02,
    belly_forward: float = 0.0,
    ribbed_hem: bool = False,
) -> list[tuple[float, float, float, float]]:
    """Generates a tailored 9-station torso profile with sloping shoulders, waist taper,
    chest volume, and either a crisp tailored hem or a snug ribbed waistband."""
    y_hip, z_hip = biped.spine[0][1], biped.spine[0][2]
    y_sp, z_sp = biped.spine[1][1], biped.spine[1][2]
    y_ch, z_ch = biped.spine[2][1], biped.spine[2][2]
    y_nk, z_nk = biped.spine[3][1], biped.spine[3][2]

    y_hem = y_hip - hem_drop
    y_low = y_hem + 0.032
    y_up_ch = y_ch + (y_nk - y_ch) * 0.45
    y_sh = y_nk - 0.042
    y_top = y_nk + 0.006

    z_low = z_hip + (z_sp - z_hip) * 0.25
    z_up = z_ch + (z_nk - z_ch) * 0.45
    z_sh = z_ch + (z_nk - z_ch) * 0.78

    if ribbed_hem:
        hem_w = w_hip * 0.96
        hem_d = d_hip * 0.95
        blouse_w = w_hip * 1.05
        blouse_d = d_hip * 1.04
    else:
        hem_w = w_hip * hem_flare
        hem_d = d_hip * hem_flare
        blouse_w = w_hip * (0.98 + 0.04 * hem_flare)
        blouse_d = d_hip * (0.98 + 0.04 * hem_flare)

    return [
        (y_hem, hem_w * 0.94, z_hip + hem_d * 0.94, z_hip - hem_d * 0.94),
        (y_hem + 0.014, hem_w, z_hip + hem_d, z_hip - hem_d),
        (y_low, blouse_w, z_low + blouse_d + belly_forward * 0.5, z_low - blouse_d),
        (y_sp, w_waist, z_sp + d_waist + belly_forward, z_sp - d_waist * 0.96),
        (0.5 * (y_sp + y_ch), 0.5 * (w_waist + w_chest), 0.5 * (z_sp + z_ch) + 0.5 * (d_waist + d_chest) + belly_forward * 0.4, 0.5 * (z_sp + z_ch) - 0.5 * (d_waist + d_chest) * 0.96),
        (y_ch, w_chest, z_ch + d_chest, z_ch - d_chest * 0.94),
        (y_up_ch, w_chest * 0.92, z_up + d_chest * 0.88, z_up - d_chest * 0.84),
        (y_sh, w_chest * 0.70, z_sh + d_chest * 0.68, z_sh - d_chest * 0.66),
        (y_top, w_chest * 0.44, z_nk + d_chest * 0.48, z_nk - d_chest * 0.46),
    ]


def outfit_torso(
    body: Body,
    biped: Biped,
    skin: Skin,
    *,
    w_hip: float,
    d_hip: float,
    w_waist: float,
    d_waist: float,
    w_chest: float,
    d_chest: float,
    top_part: str = "top",
    hem_part: str | None = None,
    trouser_part: str = "trousers",
    hem_drop: float = 0.04,
    hem_flare: float = 1.02,
    belly_forward: float = 0.0,
    ribbed_hem: bool = False,
    collar_part: str | None = None,
    collar_style: str = "shirt",
    lapel_part: str | None = None,
    open_front: bool = False,
    buttons_part: str | None = None,
    button_count: int = 3,
    scarf_part: str | None = None,
    belt_part: str | None = None,
    buckle_part: str | None = None,
    pockets: bool = False,
    pocket_part: str | None = None,
    squircle: float = 0.14,
) -> list[tuple[float, float, float, float]]:
    """Sculpted tailored torso with surface-conforming collar, lapels, buttons, pockets,
    belt or wrapped scarf. Returns the torso profile so callers can place custom props on it."""
    y_hip, z_hip = biped.spine[0][1], biped.spine[0][2]
    y_sp = biped.spine[1][1]
    y_ch = biped.spine[2][1]
    y_nk, z_nk = biped.spine[3][1], biped.spine[3][2]

    # Pelvis bridge inside/under jacket hem so sitting and walking never expose a hip gap
    add_ellipsoid(
        body,
        (0.0, y_hip - 0.015, z_hip),
        (w_hip * 0.90, 0.078, d_hip * 0.86),
        trouser_part,
        "hips",
        u_segs=10,
        v_segs=4,
    )

    profile = make_torso_profile(
        biped,
        w_hip=w_hip,
        d_hip=d_hip,
        w_waist=w_waist,
        d_waist=d_waist,
        w_chest=w_chest,
        d_chest=d_chest,
        hem_drop=hem_drop,
        hem_flare=hem_flare,
        belly_forward=belly_forward,
        ribbed_hem=ribbed_hem,
    )
    row_parts: dict[int, str] | None = None
    if hem_part:
        row_parts = {-1: hem_part, 0: hem_part, 1: hem_part}
    loft_profile(
        body,
        profile,
        top_part,
        skin,
        segs=12,
        squircle=squircle,
        smooth=True,
        row_parts=row_parts,
        flat_rows={0},
    )

    # Open-front shirt panel or V-neck chest inset sitting cleanly proud of the torso
    if collar_part:
        y_top_v = y_nk + 0.004
        y_bot_v = (y_hip - hem_drop + 0.012) if open_front else (y_ch + 0.024)
        n_rows = 6 if open_front else 4
        n_cols = 5
        o_grid: list[list[Point]] = []
        i_grid: list[list[Point]] = []
        for ir in range(n_rows):
            t = ir / (n_rows - 1)
            yy = y_top_v + (y_bot_v - y_top_v) * t
            if open_front:
                half_deg = 22.0 * (1.0 - 0.35 * t)
            else:
                half_deg = 22.0 * (1.0 - 0.86 * t)
            ro, ri = [], []
            for ic in range(n_cols):
                u = -1.0 + 2.0 * ic / (n_cols - 1)
                ang = math.radians(u * half_deg)
                lift_v = 0.0105 if ir <= 1 else 0.0085
                ro.append(profile_point(profile, yy, ang, lift_v, squircle))
                ri.append(profile_point(profile, yy, ang, -0.005, squircle))
            o_grid.append(ro)
            i_grid.append(ri)
        add_solid_sheet(body, o_grid, i_grid, collar_part, skin, smooth=True)

        # Neat tailored shirt collar hugging the neck (no wide ruff!)
        collar_skin = blend((0.0, "chest"), (y_nk - 0.005, "neck"), soft=0.03)
        if collar_style == "shirt":
            # Crisp folded collar band snug around neck with sharp front collar points
            for sx in (-1, 1):
                c_o, c_i = [], []
                for y_off, lift_row in ((0.018, 0.007), (-0.006, 0.011)):
                    ro, ri = [], []
                    for deg in (16.0, 40.0, 82.0, 130.0, 174.0):
                        ang = math.radians(sx * deg)
                        pt_y = y_nk + y_off - (0.016 if (deg < 44 and y_off < 0) else 0.0)
                        ro.append(profile_point(profile, pt_y, ang, lift_row, squircle))
                        ri.append(profile_point(profile, pt_y, ang, -0.002, squircle))
                    c_o.append(ro)
                    c_i.append(ri)
                add_solid_sheet(body, c_o, c_i, collar_part, collar_skin, smooth=False)
        elif collar_style == "crew":
            # Snug ribbed neckline ring
            c_pts = []
            for i in range(13):
                ang = 2.0 * math.pi * (i % 12) / 12
                c_pts.append(profile_point(profile, y_nk + 0.002, ang, 0.006, squircle))
            add_curved_tube(
                body,
                c_pts,
                [0.011] * len(c_pts),
                hem_part or top_part,
                collar_skin,
                sides=5,
                cap_start=False,
                cap_end=False,
                up_hint=(0.0, 1.0, 0.0),
            )

    # Tailored 3D jacket lapels sitting cleanly outside the torso chest
    if lapel_part:
        y_ltop = y_nk + 0.004
        y_lmid = y_ch + 0.028
        y_lbot = y_sp + 0.035 if not open_front else y_ch - 0.035
        for sx in (-1, 1):
            lo, li = [], []
            rows_spec = [
                (y_ltop, 22.0, 38.0, 0.015),
                (y_lmid, 18.0, 46.0, 0.017),
                (y_lbot, 11.0, 26.0, 0.013),
            ]
            for yy, d_in, d_out, lift in rows_spec:
                ro, ri = [], []
                for deg in (d_in, 0.5 * (d_in + d_out), d_out):
                    ang = math.radians(sx * deg)
                    ro.append(profile_point(profile, yy, ang, lift, squircle))
                    ri.append(profile_point(profile, yy, ang, 0.002, squircle))
                lo.append(ro)
                li.append(ri)
            add_solid_sheet(body, lo, li, lapel_part, skin, smooth=False)

    # Center button placket & round buttons
    if buttons_part:
        if not open_front:
            # Subtle placket ridge along center front
            pl_pts = [
                profile_point(profile, y_hip - hem_drop + 0.024, 0.0, 0.005, squircle),
                profile_point(profile, y_sp, 0.0, 0.005, squircle),
                profile_point(profile, y_ch + 0.02, 0.0, 0.005, squircle),
            ]
            add_curved_tube(
                body,
                pl_pts,
                [(0.004, 0.012)] * len(pl_pts),
                lapel_part or hem_part or top_part,
                skin,
                sides=4,
                smooth=False,
                up_hint=(0.0, 0.0, 1.0),
            )
        y_b0 = y_sp - 0.018
        y_b1 = (y_ch + 0.020) if open_front else (y_ch - 0.002)
        for i in range(button_count):
            t = i / max(1, button_count - 1)
            by = y_b0 + (y_b1 - y_b0) * t
            ang = math.radians(15.0 if open_front else 0.0)
            bp = profile_point(profile, by, ang, 0.0115, squircle)
            add_ellipsoid(
                body,
                bp,
                (0.011, 0.011, 0.005),
                buttons_part,
                skin,
                u_segs=8,
                v_segs=3,
                rot_xyz=(0.0, math.degrees(ang), 0.0),
            )

    # Sculpted waist belt + buckle (great for breaking up a long coat silhouette!)
    if belt_part:
        y_belt = y_sp + 0.005
        b_segs = 14
        belt_o, belt_i = [], []
        for dy in (-0.018, 0.018):
            ro, ri = [], []
            for k in range(b_segs):
                ang = 2.0 * math.pi * k / b_segs
                ro.append(profile_point(profile, y_belt + dy, ang, 0.012, squircle))
                ri.append(profile_point(profile, y_belt + dy, ang, -0.003, squircle))
            belt_o.append(ro)
            belt_i.append(ri)
        add_solid_sheet(body, belt_o, belt_i, belt_part, skin, smooth=False, close_u=True)
        if buckle_part:
            bk_p = profile_point(profile, y_belt, 0.0, 0.016, squircle)
            add_ellipsoid(
                body,
                bk_p,
                (0.022, 0.022, 0.007),
                buckle_part,
                skin,
                u_segs=8,
                v_segs=3,
                smooth=False,
            )

    # Tailored side patch pockets / pocket flaps on hips
    if pockets:
        pp = pocket_part or lapel_part or hem_part or top_part
        y_ptop = y_sp - 0.022
        y_pbot = y_hip - hem_drop + 0.045
        if y_ptop > y_pbot + 0.03:
            for sx in (-1, 1):
                po, pi = [], []
                for yy in (y_ptop, 0.5 * (y_ptop + y_pbot), y_pbot):
                    ro, ri = [], []
                    for deg in (28.0, 44.0, 60.0):
                        ang = math.radians(sx * deg)
                        ro.append(profile_point(profile, yy, ang, 0.011, squircle))
                        ri.append(profile_point(profile, yy, ang, -0.002, squircle))
                    po.append(ro)
                    pi.append(ri)
                add_solid_sheet(body, po, pi, pp, skin, smooth=False)

    # Cozy wrapped scarf with surface-conforming hanging front tail & fringe
    if scarf_part:
        scarf_skin = blend((0.0, "chest"), (y_nk + 0.01, "neck"), soft=0.035)
        s_segs = 12
        s_pts = []
        s_rads = []
        for i in range(s_segs + 1):
            ang = 2.0 * math.pi * (i % s_segs) / s_segs
            c = math.cos(ang)
            y_ring = y_nk + 0.010 - 0.016 * c
            p_surf = profile_point(profile, y_nk + 0.004, ang, 0.018, squircle)
            s_pts.append((p_surf[0], y_ring, p_surf[2]))
            rv = 0.024 + 0.006 * max(0.0, c)
            s_rads.append((rv * 0.90, rv * 1.15))
        add_curved_tube(
            body,
            s_pts,
            s_rads,
            scarf_part,
            scarf_skin,
            sides=7,
            cap_start=False,
            cap_end=False,
            up_hint=(0.0, 1.0, 0.0),
        )
        # Draped scarf tail lying cleanly OUTSIDE the chest surface (zero clipping!)
        t_rows = 5
        t_o, t_i = [], []
        y_t0 = y_nk - 0.006
        y_t1 = y_sp - 0.018
        for ir in range(t_rows):
            t = ir / (t_rows - 1)
            yy = y_t0 + (y_t1 - y_t0) * t
            sway_deg = 22.0 + 4.0 * math.sin(t * math.pi)
            hw_deg = 12.0 + 3.5 * t
            lift_o = 0.024 - 0.004 * t
            ro, ri = [], []
            for u in (-1.0, 0.0, 1.0):
                ang = math.radians(sway_deg + u * hw_deg)
                ro.append(profile_point(profile, yy, ang, lift_o, squircle))
                ri.append(profile_point(profile, yy, ang, lift_o - 0.014, squircle))
            t_o.append(ro)
            t_i.append(ri)
        add_solid_sheet(body, t_o, t_i, scarf_part, skin, smooth=True)
        # Subtle fringe tassels at the scarf hem
        for u in (-0.8, -0.25, 0.25, 0.8):
            ang = math.radians(22.0 + u * 14.5)
            p0 = profile_point(profile, y_t1 + 0.004, ang, 0.014, squircle)
            p1 = profile_point(profile, y_t1 - 0.024, ang, 0.016, squircle)
            add_curved_tube(body, [p0, p1], [0.0045, 0.0028], scarf_part, skin, sides=4)

    return profile


# ---------------------------------------------------------------------------
# Sculpted sleeves, mitten/paw hands, trousers, and shoes/boots
# ---------------------------------------------------------------------------


def outfit_limbs(
    body: Body,
    biped: Biped,
    *,
    arm_r: tuple[float, float, float] = (0.046, 0.040, 0.033),
    leg_r: tuple[float, float, float] = (0.060, 0.048, 0.040),
    sleeve_part: str = "top",
    cuff_part: str | None = None,
    forearm_part: str | None = None,
    elbow_patch_part: str | None = None,
    hand_part: str = "skin",
    trouser_part: str = "trousers",
    trouser_cuff_part: str | None = None,
    shoe_part: str = "shoes",
    sole_part: str = "sole",
    lace_part: str | None = None,
    shoe_style: str = "boot",
    rolled_sleeves: bool = False,
) -> None:
    """Sculpted sleeves with natural sloped shoulder caps & cuffs, mitten/paw hands with thumbs,
    tapered trousers with ankle cuffs, and contoured shoes/boots grounded flat on y = 0."""
    sh, el, wr, tip = biped.arm
    hip, kn, ank, toe = biped.leg
    r_sh, r_el, r_wr = arm_r
    r_hp, r_kn, r_ak = leg_r
    l_mat = lace_part or sole_part

    for s, sx in SIDES.items():
        s_v = Vector(mirror(sh, sx))
        e_v = Vector(mirror(el, sx))
        w_v = Vector(mirror(wr, sx))
        t_v = Vector(mirror(tip, sx))
        u_bone = f"upper_arm_{s}"
        f_bone = f"forearm_{s}"
        h_bone = f"hand_{s}"

        arm_skin = blend(
            (0.0, h_bone),
            (w_v.y - 0.015, f_bone),
            (e_v.y, u_bone),
            (s_v.y + 0.018, "chest"),
            soft=0.055,
        )

        # Continuous sloped sleeve flowing smoothly out of the torso shoulder
        s_root = s_v + Vector((-0.046 * sx, -0.006, -0.004))
        s_cap = s_v + Vector((-0.004 * sx, -0.006, 0.0))
        u_mid = s_v.lerp(e_v, 0.50) + Vector((0.003 * sx, 0.0, -0.002))
        e_pt = e_v + Vector((0.002 * sx, 0.0, -0.002))
        f_mid = e_v.lerp(w_v, 0.45)
        f_low = e_v.lerp(w_v, 0.80)
        c_top = e_v.lerp(w_v, 0.88)
        c_bot = w_v + (t_v - w_v).normalized() * 0.012

        if rolled_sleeves:
            # Rolled-up shirt sleeve ending just below elbow + sturdy forearm
            roll_top = e_v.lerp(w_v, 0.18)
            roll_bot = e_v.lerp(w_v, 0.36)
            add_curved_tube(
                body,
                [tuple(s_root), tuple(s_cap), tuple(u_mid), tuple(e_pt), tuple(roll_top), tuple(roll_bot)],
                [
                    (r_sh * 0.90, r_sh * 0.96),
                    (r_sh * 0.98, r_sh * 1.02),
                    (r_sh * 0.94, r_sh * 0.98),
                    (r_el * 1.00, r_el * 1.04),
                    (r_el * 1.22, r_el * 1.24),
                    (r_el * 1.18, r_el * 1.20),
                ],
                sleeve_part,
                arm_skin,
                sides=8,
                up_hint=(0.0, 0.0, 1.0),
                row_parts={3: cuff_part or sleeve_part, 4: cuff_part or sleeve_part},
            )
            add_curved_tube(
                body,
                [tuple(e_v.lerp(w_v, 0.28)), tuple(f_mid), tuple(f_low), tuple(c_bot)],
                [r_el * 0.88, r_el * 0.84, r_wr * 0.92, r_wr * 0.84],
                forearm_part or hand_part,
                arm_skin,
                sides=8,
                up_hint=(0.0, 0.0, 1.0),
            )
        else:
            sleeve_rows = None
            if cuff_part:
                sleeve_rows = {5: cuff_part, 6: cuff_part}
            add_curved_tube(
                body,
                [tuple(s_root), tuple(s_cap), tuple(u_mid), tuple(e_pt), tuple(f_mid), tuple(f_low), tuple(c_top), tuple(c_bot)],
                [
                    (r_sh * 0.90, r_sh * 0.96),
                    (r_sh * 0.98, r_sh * 1.02),
                    (r_sh * 0.94, r_sh * 0.98),
                    (r_el * 0.96, r_el * 1.00),
                    (r_el * 0.92, r_el * 0.96),
                    (r_wr * 1.08, r_wr * 1.10),
                    (r_wr * 0.98, r_wr * 1.00),
                    (r_wr * 0.90, r_wr * 0.92),
                ],
                sleeve_part,
                arm_skin,
                sides=8,
                up_hint=(0.0, 0.0, 1.0),
                row_parts=sleeve_rows,
            )
            if elbow_patch_part:
                ep = e_pt + Vector((r_el * 0.52 * sx, -0.004, -r_el * 0.72))
                add_ellipsoid(
                    body,
                    tuple(ep),
                    (r_el * 0.62, r_el * 0.84, r_el * 0.34),
                    elbow_patch_part,
                    arm_skin,
                    u_segs=8,
                    v_segs=4,
                    rot_xyz=(8.0, sx * -32.0, 0.0),
                )

        # Sculpted paw / mitten hand with contoured palm, tapered fingers, and opposable thumb!
        hand_skin = blend((0.0, h_bone), (w_v.y - 0.006, f_bone), soft=0.018)
        h_dir = (t_v - w_v).normalized()
        palm_len = (t_v - w_v).length
        h_wrist = w_v + h_dir * 0.004
        h_palm = w_v + h_dir * (palm_len * 0.48) + Vector((-0.002 * sx, 0.0, 0.002))
        h_knuck = w_v + h_dir * (palm_len * 0.78) + Vector((-0.003 * sx, 0.0, 0.004))
        h_tip = t_v + Vector((-0.004 * sx, 0.004, 0.005))

        add_curved_tube(
            body,
            [tuple(h_wrist), tuple(h_palm), tuple(h_knuck), tuple(h_tip)],
            [
                (r_wr * 0.72, r_wr * 0.68),
                (r_wr * 0.80, r_wr * 0.96),
                (r_wr * 0.66, r_wr * 0.86),
                (r_wr * 0.42, r_wr * 0.56),
            ],
            hand_part,
            hand_skin,
            sides=8,
            up_hint=(1.0 * sx, 0.0, 0.0),
            pole_end_extend=0.009,
        )
        # Opposable thumb angled forward and gently inward
        th_r = h_palm + Vector((-0.008 * sx, 0.010, 0.011))
        th_m = h_palm + Vector((-0.017 * sx, -0.004, 0.020))
        th_t = h_palm + Vector((-0.015 * sx, -0.018, 0.022))
        add_curved_tube(
            body,
            [tuple(th_r), tuple(th_m), tuple(th_t)],
            [r_wr * 0.34, r_wr * 0.30, r_wr * 0.22],
            hand_part,
            hand_skin,
            sides=6,
            up_hint=(0.0, 0.0, 1.0),
            pole_end_extend=0.004,
        )

        # Sculpted tapered trouser leg
        h_v = Vector(mirror(hip, sx))
        k_v = Vector(mirror(kn, sx))
        a_v = Vector(mirror(ank, sx))
        to_v = Vector(mirror(toe, sx))
        th_b = f"thigh_{s}"
        sh_b = f"shin_{s}"
        ft_b = f"foot_{s}"

        leg_skin = blend(
            (0.0, sh_b),
            (k_v.y, th_b),
            (h_v.y - 0.01, "hips"),
            soft=0.055,
        )
        lx = h_v.x
        cuff_y = a_v.y + 0.044
        leg_stations = [
            (h_v.y + 0.025, h_v.z, r_hp * 1.04, r_hp * 1.06),
            (0.5 * (h_v.y + k_v.y), 0.5 * (h_v.z + k_v.z), r_hp * 0.92, r_hp * 0.94),
            (k_v.y, k_v.z + 0.002, r_kn * 1.00, r_kn * 1.04),
            (0.5 * (k_v.y + a_v.y), 0.5 * (k_v.z + a_v.z), r_kn * 0.92, r_kn * 0.96),
            (cuff_y + 0.018, a_v.z, r_ak * 1.08, r_ak * 1.12),
            (cuff_y, a_v.z, r_ak * 1.18, r_ak * 1.22),
            (cuff_y - 0.016, a_v.z, r_ak * 0.96, r_ak * 1.00),
        ]
        l_segs = 10
        leg_rings = [
            [
                (
                    lx + rx * math.sin(2.0 * math.pi * i / l_segs),
                    y,
                    zc + rz * math.cos(2.0 * math.pi * i / l_segs),
                )
                for i in range(l_segs)
            ]
            for y, zc, rx, rz in leg_stations
        ]
        cuff_rows = {4: trouser_cuff_part, 5: trouser_cuff_part} if trouser_cuff_part else None
        add_loft(
            body,
            leg_rings,
            trouser_part,
            leg_skin,
            cap_start=True,
            cap_end=True,
            smooth=True,
            row_parts=cuff_rows,
        )

        # Sculpted shoe / boot grounded flat on y = 0 with toe cap, heel, vamp & laces
        ankle_skin = blend((0.0, ft_b), (a_v.y + 0.02, sh_b), soft=0.022)
        ax, ay, az = a_v.x, a_v.y, a_v.z
        tz = to_v.z
        w = r_ak * (1.28 if shoe_style == "workboot" else 1.18)
        heel_z = az - 0.052
        toe_z = tz + (0.028 if shoe_style == "brogue" else 0.022)
        # Boot ankle shaft / shoe collar tucked cleanly inside trouser cuff (no overlapping cap rim!)
        shaft_top = cuff_y + (0.006 if shoe_style != "brogue" else -0.014)
        shaft_stations = [
            (shaft_top, az, r_ak * 0.92, r_ak * 0.98),
            (0.5 * (shaft_top + ay), az + 0.002, r_ak * 1.06, r_ak * 1.18),
            (ay - 0.006, az + 0.006, r_ak * 1.12, r_ak * 1.30),
        ]
        sh_s_rings = [
            [
                (
                    ax + rx * math.sin(2.0 * math.pi * i / 8),
                    y,
                    zc + rz * math.cos(2.0 * math.pi * i / 8),
                )
                for i in range(8)
            ]
            for y, zc, rx, rz in shaft_stations
        ]
        add_loft(body, sh_s_rings, shoe_part, ankle_skin, cap_start=True, cap_end=True, smooth=True)

        # Contoured shoe upper (rounded toe box, curved instep, snug heel counter)
        sole_h = 0.022 if shoe_style == "workboot" else 0.018
        shoe_stations = [
            (sole_h - 0.002, w * 0.96, toe_z - 0.004, heel_z + 0.004),
            (sole_h + 0.018, w * 0.98, toe_z - 0.006, heel_z + 0.002),
            (sole_h + 0.036, w * 0.90, toe_z - 0.026, heel_z + 0.006),
            (ay + 0.002, w * 0.80, az + 0.056, heel_z + 0.012),
            (ay + 0.018, w * 0.72, az + 0.038, heel_z + 0.018),
        ]
        sh_segs = 10
        shoe_rings = []
        for y, sw, fz, bz in shoe_stations:
            cz = 0.5 * (fz + bz)
            rz = max(0.01, 0.5 * (fz - bz))
            ring_pts = []
            for i in range(sh_segs):
                ang = 2.0 * math.pi * i / sh_segs
                sn, cs = math.sin(ang), math.cos(ang)
                # Slightly narrower heel, fuller forefoot, clean rounded/pointed toe
                w_mod = sw * (0.92 + 0.10 * cs - 0.06 * max(0.0, cs) ** 3)
                ring_pts.append((ax + w_mod * sn, y, cz + rz * cs))
            shoe_rings.append(ring_pts)
        add_loft(body, shoe_rings, shoe_part, ft_b, cap_start=True, cap_end=True, smooth=True)

        # Grounded sole + distinct heel tread (flat at y = 0.0!)
        sole_stations = [
            (0.000, w * 1.03, toe_z, heel_z),
            (sole_h * 0.52, w * 1.05, toe_z + 0.001, heel_z - 0.001),
            (sole_h, w * 1.01, toe_z - 0.002, heel_z + 0.002),
        ]
        sole_rings = []
        for y, sw, fz, bz in sole_stations:
            cz = 0.5 * (fz + bz)
            rz = max(0.01, 0.5 * (fz - bz))
            ring_pts = []
            for i in range(sh_segs):
                ang = 2.0 * math.pi * i / sh_segs
                sn, cs = math.sin(ang), math.cos(ang)
                w_mod = sw * (0.92 + 0.10 * cs - 0.05 * max(0.0, cs) ** 3)
                ring_pts.append((ax + w_mod * sn, y, cz + rz * cs))
            sole_rings.append(ring_pts)
        add_loft(
            body,
            sole_rings,
            sole_part,
            ft_b,
            cap_start=True,
            cap_end=True,
            pole_start=(ax, 0.0, 0.5 * (toe_z + heel_z)),
            pole_end=(ax, sole_h, 0.5 * (toe_z + heel_z)),
            smooth=True,
            flat_rows={0, 1},
        )

        # Lace bars across the instep (reads crisply at 256 px and gives boots/brogues real finish)
        for ly, lz, hw in (
            (sole_h + 0.042, az + 0.054, w * 0.44),
            (sole_h + 0.056, az + 0.044, w * 0.46),
            (sole_h + 0.070, az + 0.036, w * 0.48),
        ):
            add_curved_tube(
                body,
                [(ax - hw, ly, lz - 0.004), (ax, ly + 0.003, lz + 0.004), (ax + hw, ly, lz - 0.004)],
                [0.0032, 0.0036, 0.0032],
                l_mat,
                ft_b,
                sides=4,
            )


# ---------------------------------------------------------------------------
# Expressive Punland faces (`three3d/face.ts` compatible)
# ---------------------------------------------------------------------------


def add_face(
    body: Body,
    *,
    eye_x: float,
    eye_y: float,
    eye_z: float,
    eye_rx: float = 0.023,
    eye_ry: float = 0.025,
    eye_rz: float = 0.013,
    eye_yaw_deg: float = 16.0,
    mouth_y: float,
    mouth_z: float,
    mouth_w: float = 0.028,
    mouth_smile: float = 0.007,
    mouth_curve_z: float = 0.006,
    brow_lift: float = 0.033,
    brow_tilt: float = 0.004,
    brow_arch: float = 0.004,
    brow_z_off: float = 0.005,
    lid_hood: float = 0.72,
    skin: Skin = "head",
    whiskers: Sequence[tuple[float, float, float, float, float]] | None = None,
) -> None:
    """Adds sculpted Punland face features (`eyes`, `pupils`, `eye-shine`, `eyelids`, `brows`,
    `mouth`) so `three3d/face.ts` expressions and blink morphs work cleanly.

    `whiskers`: optional list of `(start_x, start_y, start_z, dx, dy)` on the +X cheek (mirrored).
    """
    for sx in (-1, 1):
        ex = sx * eye_x
        yaw = sx * eye_yaw_deg
        ry_rad = math.radians(yaw)
        tx = Vector((math.cos(ry_rad), 0.0, -math.sin(ry_rad)))
        up = Vector((0.0, 1.0, 0.0))
        fwd = Vector((math.sin(ry_rad), 0.0, math.cos(ry_rad)))
        ec = Vector((ex, eye_y, eye_z))

        # Sclera ellipsoid seated neatly in the face contour
        add_ellipsoid(
            body,
            (ex, eye_y, eye_z),
            (eye_rx, eye_ry, eye_rz),
            "eyes",
            skin,
            u_segs=10,
            v_segs=5,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Warm dark pupil
        pc = ec + tx * (-sx * 0.0012) + up * (-0.0005) + fwd * (eye_rz * 0.86)
        add_ellipsoid(
            body,
            tuple(pc),
            (eye_rx * 0.56, eye_ry * 0.58, 0.0045),
            "pupils",
            skin,
            u_segs=8,
            v_segs=4,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Upper-left catchlight
        cc = pc + tx * (-0.0045) + up * 0.0052 + fwd * 0.0034
        add_ellipsoid(
            body,
            tuple(cc),
            (eye_rx * 0.19, eye_ry * 0.19, 0.0022),
            "eye-shine",
            skin,
            u_segs=6,
            v_segs=3,
            rot_xyz=(-3.0, yaw, 0.0),
        )
        # Sculpted curved upper eyelid hood
        lid_o: list[list[Point]] = []
        lid_i: list[list[Point]] = []
        for row_t in (0.0, 0.5, 1.0):
            ro, ri = [], []
            for u in (-1.0, -0.5, 0.0, 0.5, 1.0):
                edge_y = eye_ry * (lid_hood - 0.34 * u * u)
                top_y = eye_ry * (lid_hood + 0.32 - 0.24 * u * u)
                ly = edge_y + (top_y - edge_y) * row_t
                lx = u * eye_rx * 1.08 * (1.0 - 0.10 * row_t)
                r2 = (lx / (eye_rx * 1.15)) ** 2 + (ly / (eye_ry * 1.15)) ** 2
                lz = eye_rz * 1.06 * math.sqrt(max(0.08, 1.0 - min(0.92, r2)))
                ro.append(tuple(ec + tx * lx + up * ly + fwd * (lz + 0.0032)))
                ri.append(tuple(ec + tx * lx + up * ly + fwd * (lz - 0.0024)))
            lid_o.append(ro)
            lid_i.append(ri)
        add_solid_sheet(body, lid_o, lid_i, "eyelids", skin, smooth=True)

        # Curved expressive 3D eyebrow
        b_pts = []
        b_rads = []
        for u in (-1.0, -0.35, 0.35, 1.0):
            lx = u * eye_rx * 1.12
            # u * sx: -1 inner, +1 outer
            out_t = u * sx
            ly = brow_lift + brow_tilt * out_t + brow_arch * (1.0 - u * u)
            lz = eye_rz * (0.72 - 0.24 * u * u) + brow_z_off
            b_pts.append(tuple(ec + tx * lx + up * ly + fwd * lz))
            thick = 0.0042 * (1.0 - 0.25 * u * u)
            b_rads.append((thick * 0.75, thick * 1.15))
        add_curved_tube(body, b_pts, b_rads, "brows", skin, sides=5, up_hint=(0.0, 0.0, 1.0))

    # Expressive curved smile (kept within |x| < 0.75 * eye_x so face.ts smileOf centers cleanly)
    m_pts = [
        (-mouth_w, mouth_y + mouth_smile, mouth_z - mouth_curve_z),
        (-mouth_w * 0.5, mouth_y + mouth_smile * 0.18, mouth_z - mouth_curve_z * 0.22),
        (0.0, mouth_y, mouth_z),
        (mouth_w * 0.5, mouth_y + mouth_smile * 0.18, mouth_z - mouth_curve_z * 0.22),
        (mouth_w, mouth_y + mouth_smile, mouth_z - mouth_curve_z),
    ]
    add_curved_tube(
        body,
        m_pts,
        [0.0022, 0.0032, 0.0036, 0.0032, 0.0022],
        "mouth",
        skin,
        sides=4,
        up_hint=(0.0, 1.0, 0.0),
    )

    if whiskers:
        for sx in (-1, 1):
            for wx0, wy0, wz0, dx, dy in whiskers:
                p0 = (sx * wx0, wy0, wz0)
                p1 = (sx * (wx0 + dx * 0.52), wy0 + dy * 0.45 + 0.002, wz0 - 0.006)
                p2 = (sx * (wx0 + dx), wy0 + dy, wz0 - 0.014)
                add_curved_tube(
                    body,
                    [p0, p1, p2],
                    [0.0020, 0.0014, 0.0007],
                    "mouth",
                    skin,
                    sides=3,
                    up_hint=(0.0, 1.0, 0.0),
                )


# ---------------------------------------------------------------------------
# Botanical leaf blades & sculpted animal tails
# ---------------------------------------------------------------------------


def add_leaf_blade(
    body: Body,
    spine: Sequence[Point],
    widths: Sequence[float],
    thicks: Sequence[float],
    part: str,
    skin: Skin = "head",
    *,
    roll_deg: float = 0.0,
    fold_v: float = 0.28,
) -> list[bmesh.types.BMFace]:
    """An organic arching V-folded vegetable leaf blade along 3D `spine` points."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    roll = math.radians(roll_deg)
    cr, sr = math.cos(roll), math.sin(roll)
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
            ref = Vector((0.0, 0.0, 1.0)) if abs(t_vec.z) < 0.85 else Vector((1.0, 0.0, 0.0))
            n_vec = (ref - t_vec * ref.dot(t_vec)).normalized()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-5:
                n_vec = Vector((1.0, 0.0, 0.0))
            n_vec.normalize()
        prev_n = n_vec
        b_vec = t_vec.cross(n_vec).normalized()

        # Apply leaf roll around tangent
        u_dir = b_vec * cr + n_vec * sr
        v_dir = -b_vec * sr + n_vec * cr
        w = widths[i]
        th = thicks[i]
        fv = w * fold_v

        # 6-point diamond-V leaf cross-section: folded wing margins + central keel midrib
        rings.append(
            [
                tuple(p + u_dir * w + v_dir * fv),
                tuple(p + u_dir * (w * 0.42) + v_dir * (fv * 0.35 + th * 0.7)),
                tuple(p + v_dir * (th * 0.55)),
                tuple(p - u_dir * (w * 0.42) + v_dir * (fv * 0.35 + th * 0.7)),
                tuple(p - u_dir * w + v_dir * fv),
                tuple(p - v_dir * (th * 0.85)),
            ]
        )

    tip_ext = tuple(pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.012)
    return add_loft(
        body,
        rings,
        part,
        skin,
        cap_start=True,
        cap_end=True,
        pole_end=tip_ext,
        smooth=True,
    )


def add_tail_chain(
    body: Body,
    points: Sequence[Point],
    radii: Sequence[float],
    part: str,
    tip_part: str | None = None,
    sides: int = 8,
) -> None:
    """Smoothly skinned multi-station animal tail along `Biped.tail` points."""
    pts = [Vector(p) for p in points]
    n_seg = len(pts) - 1
    # Subdivide along spline for an organic S-curve bushy tail
    sub_pts: list[Point] = []
    sub_rads: list[float] = []
    sub_rows: dict[int, str] = {}
    for i in range(n_seg):
        for k in (0, 1):
            t = 0.0 if k == 0 else 0.5
            p = pts[i].lerp(pts[i + 1], t)
            r = radii[i] + (radii[i + 1] - radii[i]) * t
            # Slight fullness swell mid-tail
            if i == 1 and k == 1:
                r *= 1.08
            sub_pts.append(tuple(p))
            sub_rads.append(r)
    sub_pts.append(tuple(pts[-1]))
    sub_rads.append(radii[-1])

    if tip_part:
        n_rows = len(sub_pts) - 1
        sub_rows[n_rows - 1] = tip_part
        sub_rows[n_rows - 2] = tip_part
        sub_rows[n_rows] = tip_part

    # Smooth bone blending along tail Z (points progress toward -Z)
    stops = [(pts[0].z, "hips")]
    for i in range(n_seg):
        mid_z = 0.5 * (pts[i].z + pts[i + 1].z)
        stops.append((mid_z, f"tail_{i + 1}"))
    # blend() expects ascending stops along axis; negate Z via custom skin wrapper
    stops_neg = sorted([(-z, b) for z, b in stops], key=lambda item: item[0])
    inner_blend = blend(*stops_neg, axis=0, soft=0.055)

    def tail_skin(p: Vector) -> dict[str, float]:
        return inner_blend(Vector((-p.z, p.y, p.x)))

    add_curved_tube(
        body,
        sub_pts,
        sub_rads,
        part,
        tail_skin,
        sides=sides,
        cap_start=True,
        cap_end=True,
        smooth=True,
        up_hint=(0.0, 1.0, 0.0),
        row_parts=sub_rows if tip_part else None,
        pole_end_extend=0.025,
    )
