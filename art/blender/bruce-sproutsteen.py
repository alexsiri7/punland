"""Bruce Sproutsteen (#336), Coach Station porter: a small round green Brussels sprout with
layered cabbage leaves, a red bandana knotted round his brow, a white T-shirt under a faded
blue denim jacket with rolled-up sleeves, worn indigo jeans, heavy leather work boots, and a
vintage coach-station luggage trolley stacked with strapped suitcases beside his right hand.
About 1.18 m tall.

    blender -b --factory-startup --python art/blender/bruce-sproutsteen.py -- \\
        --out frontend/public/models/characters/bruce-sproutsteen.glb \\
        [--previews docs/screenshots/blender/bruce-sproutsteen]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, his left +X.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, Skin, blend, blender, gltf
from lib.clips import Style, clips, sit_clip
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.rig import SIDES, Biped, anchors, armature, mirror
from lib.rig import torso as torso_skin

COLOURS = {
    "sprout-main": "#4C6E44",    # rich muted Brussels sprout leaf green
    "sprout-light": "#7D9866",   # pale inner sprout heart & leaf-vein ribs
    "sprout-dark": "#2F4A36",    # STYLE.md Stem: deep outer leaf crevices
    "sprout-skin": "#5D7D4E",    # sturdy sprout forearms & hands
    "bandana": "#A63B38",        # muted crimson bandana
    "bandana-trim": "#E5D8C1",   # cream paisley-dot trim & knot accent
    "tee": "#E4DFD3",            # weathered warm off-white T-shirt
    "denim": "#485E7A",          # faded dusk working-class blue denim jacket
    "denim-cuff": "#6E829B",     # lighter turned-up denim sleeve lining
    "jeans": "#313F54",          # darker indigo denim work jeans
    "belt": "#4A2E25",           # dark saddle-leather belt
    "brass": "#C99A54",          # STYLE.md Lamp amber: belt buckle, rivets, clasps
    "boot": "#472C24",           # scuffed brown leather work boots
    "boot-sole": "#26272E",      # dark lugged rubber sole & trolley wheels
    "trolley-metal": "#7B828E",  # brushed steel trolley tubular frame
    "trolley-grip": "#2F2D35",   # dark rubber handle grip
    "trolley-wood": "#8A5A34",   # slatted timber trolley deck
    "case-oxblood": "#6E3534",   # vintage oxblood leather suitcase
    "case-slate": "#4E686F",     # muted coach-teal secondary suitcase
    "case-strap": "#4A2E25",     # leather luggage straps
    "tag-cream": "#D9CDB4",      # coach baggage tag & travel stickers
    "sticker-amber": "#C98C4B",  # warm amber luggage sticker
    "eyes": "#EAE6DE",           # warm ivory sclera
    "pupils": "#16161A",         # dark ink pupils
    "eye-shine": "#FFE3A0",      # warm catchlight
    "brows": "#253827",          # deep leafy determined brows
    "mouth": "#2A1C1A",          # warm wry smile
}

HEIGHT = 1.18

BIPED = Biped(
    spine=(
        (0.0, 0.390, -0.005),  # hips
        (0.0, 0.530, 0.000),   # spine
        (0.0, 0.670, 0.004),   # chest
        (0.0, 0.785, 0.008),   # neck (sprout base)
        (0.0, 0.850, 0.010),   # head (sprout centre-low)
        (0.0, HEIGHT, -0.005), # crown (top of sprout leaves)
    ),
    arm=(
        (0.160, 0.708, 0.002),  # shoulder
        (0.238, 0.590, 0.045),  # elbow (rolled denim cuff)
        (0.232, 0.555, 0.145),  # wrist (right side rests on trolley bar)
        (0.224, 0.548, 0.198),  # fingertip
    ),
    leg=(
        (0.082, 0.385, 0.000),  # hip
        (0.088, 0.215, 0.015),  # knee
        (0.090, 0.068, -0.008), # ankle
        (0.090, 0.022, 0.115),  # boot toe
    ),
    back=(0.0, 0.650, -0.150),
    hand=(0.228, 0.550, 0.175),
)

TORSO_SKIN = torso_skin(BIPED, soft=0.055)


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _assign_part_and_skin(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    skin: Skin | None,
    smooth: bool = True,
    recalc_normals: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    slot_idx = _ensure_slot(body, part)
    for f in faces:
        f.material_index = slot_idx
        f.smooth = smooth
    if recalc_normals and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    if skin is not None:
        verts = {v for f in faces for v in f.verts}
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
    return faces


def _add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    skin: Skin | None,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    bm = body.bm
    vert_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    n = len(vert_rings[0])
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(vert_rings[:-1], vert_rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
    if cap_bottom and len(vert_rings[0]) >= 3:
        try:
            faces.append(bm.faces.new(list(reversed(vert_rings[0]))))
        except ValueError:
            pass
    if cap_top and len(vert_rings[-1]) >= 3:
        try:
            faces.append(bm.faces.new(list(vert_rings[-1])))
        except ValueError:
            pass
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_ellipsoid(
    body: Body,
    centre: Point,
    rx: float,
    ry: float,
    rz: float,
    part: str,
    skin: Skin | None,
    segs: int = 16,
    rings: int = 10,
    tilt_x: float = 0.0,
    tilt_y: float = 0.0,
    tilt_z: float = 0.0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    segs = min(segs, 10)
    rings = min(rings, 6)
    cx, cy, cz = centre
    cxs, sxs = math.cos(tilt_x), math.sin(tilt_x)
    cys, sys_ = math.cos(tilt_y), math.sin(tilt_y)
    czs, szs = math.cos(tilt_z), math.sin(tilt_z)

    def _xform(lx: float, ly: float, lz: float) -> Point:
        # Rotate X, then Z, then Y
        y1 = ly * cxs - lz * sxs
        z1 = ly * sxs + lz * cxs
        x2 = lx * czs - y1 * szs
        y2 = lx * szs + y1 * czs
        x3 = x2 * cys + z1 * sys_
        z3 = -x2 * sys_ + z1 * cys
        return (cx + x3, cy + y2, cz + z3)

    bm = body.bm
    bottom = bm.verts.new(blender(_xform(0.0, -ry, 0.0)))
    top = bm.verts.new(blender(_xform(0.0, ry, 0.0)))
    lat_rings = []
    for ir in range(1, rings):
        phi = -0.5 * math.pi + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        ring_v = []
        for iseg in range(segs):
            th = 2.0 * math.pi * iseg / segs
            p = _xform(rx * cp * math.cos(th), ry * sp, rz * cp * math.sin(th))
            ring_v.append(bm.verts.new(blender(p)))
        lat_rings.append(ring_v)

    faces: list[bmesh.types.BMFace] = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bottom, lat_rings[0][j], lat_rings[0][i])))
    for r0, r1 in zip(lat_rings[:-1], lat_rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat_rings[-1][i], lat_rings[-1][j], top)))
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _add_tube(
    body: Body,
    points: Sequence[Point],
    radii: Sequence[float],
    part: str,
    skin: Skin | None,
    sides: int = 10,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    sides = min(sides, 8)
    vecs = [Vector(p) for p in points]
    rings: list[list[Point]] = []
    prev_n: Vector | None = None
    for idx, (pt, rad) in enumerate(zip(vecs, radii)):
        if idx == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            t1 = (vecs[idx] - vecs[idx - 1]).normalized()
            t2 = (vecs[idx + 1] - vecs[idx]).normalized()
            tang = t1 + t2
            tang = tang.normalized() if tang.length > 1e-6 else t2

        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(tang.z) < 0.85 else Vector((1, 0, 0))
            nrm = tang.cross(ref).normalized()
        else:
            nrm = prev_n - tang * prev_n.dot(tang)
            if nrm.length < 1e-6:
                ref = Vector((0, 1, 0)) if abs(tang.y) < 0.85 else Vector((1, 0, 0))
                nrm = tang.cross(ref).normalized()
            else:
                nrm.normalize()
        prev_n = nrm
        binrm = tang.cross(nrm).normalized()
        ring_pts = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            p = pt + rad * (math.cos(ang) * nrm + math.sin(ang) * binrm)
            ring_pts.append((p.x, p.y, p.z))
        rings.append(ring_pts)
    return _add_loft(
        body,
        rings,
        part,
        skin,
        cap_bottom=cap_start,
        cap_top=cap_end,
        smooth=smooth,
    )


def _add_box(
    body: Body,
    centre: Point,
    hx: float,
    hy: float,
    hz: float,
    part: str,
    skin: Skin | None,
    yaw: float = 0.0,
    pitch: float = 0.0,
    roll: float = 0.0,
    bevel: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = centre
    cyw, syw = math.cos(yaw), math.sin(yaw)
    cpt, spt = math.cos(pitch), math.sin(pitch)
    crl, srl = math.cos(roll), math.sin(roll)

    def _xf(lx: float, ly: float, lz: float) -> Point:
        x1 = lx * crl - ly * srl
        y1 = lx * srl + ly * crl
        y2 = y1 * cpt - lz * spt
        z2 = y1 * spt + lz * cpt
        x3 = x1 * cyw + z2 * syw
        z3 = -x1 * syw + z2 * cyw
        return (cx + x3, cy + y2, cz + z3)

    if bevel > 0.0:
        b = min(bevel, hx * 0.45, hy * 0.45, hz * 0.45)
        pts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    pts.append(_xf(sx * (hx - b), sy * hy, sz * (hz - b)))
                    pts.append(_xf(sx * hx, sy * (hy - b), sz * (hz - b)))
                    pts.append(_xf(sx * (hx - b), sy * (hy - b), sz * hz))
        faces = body.hull(pts, part, skin)
        for f in faces:
            f.smooth = smooth
        return faces

    bm = body.bm
    corners = [
        bm.verts.new(blender(_xf(sx * hx, sy * hy, sz * hz)))
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]
    # corners idx: (sx<0?0:4) + (sy<0?0:2) + (sz<0?0:1)
    quad_idx = [
        (0, 2, 6, 4),  # -Z
        (1, 5, 7, 3),  # +Z
        (0, 1, 3, 2),  # -X
        (4, 6, 7, 5),  # +X
        (0, 4, 5, 1),  # -Y
        (2, 3, 7, 6),  # +Y
    ]
    faces = [bm.faces.new([corners[i] for i in q]) for q in quad_idx]
    return _assign_part_and_skin(body, faces, part, skin, smooth=smooth)


def _oval_ring(
    y: float,
    rx: float,
    rz: float,
    z_off: float = 0.0,
    x_off: float = 0.0,
    n: int = 14,
) -> list[Point]:
    n = min(n, 14)
    return [
        (
            x_off + rx * math.cos(2.0 * math.pi * i / n),
            y,
            z_off + rz * math.sin(2.0 * math.pi * i / n),
        )
        for i in range(n)
    ]


def _add_sprout_leaf(
    body: Body,
    centre: Point,
    theta_deg: float,
    rx: float,
    ry: float,
    rz: float,
    height_span: float,
    arc_deg: float,
    flare: float,
    thickness: float,
    part: str,
    skin: Skin,
    y_tilt: float = 0.0,
) -> None:
    """Sculpt a curved overlapping cabbage/sprout leaf hugging the round sprout head."""
    cx, cy, cz = centre
    th0 = math.radians(theta_deg)
    half_arc = math.radians(arc_deg * 0.5)
    nu = 4
    nv = 4

    bm = body.bm
    outer_grid: list[list[bmesh.types.BMVert]] = []
    inner_grid: list[list[bmesh.types.BMVert]] = []

    for iv in range(nv + 1):
        v = iv / nv  # 0 = bottom stem attach, 1 = upper curled leaf edge
        # Latitude along the spherical sprout head
        phi = -0.62 + v * height_span + y_tilt
        # Leaf narrows at bottom and rounds gracefully at top
        width_env = math.sin(math.pi * (0.14 + 0.78 * v)) ** 0.72
        # Subtle outward lip curl at the top edge of the cabbage leaf
        lip = flare * (v**2.4)
        # Organic crinkle along top edge
        outer_row = []
        inner_row = []
        for iu in range(nu + 1):
            u = (iu / nu) * 2.0 - 1.0  # -1..1 across leaf width
            ang = th0 + u * half_arc * width_env
            edge_tuck = (1.0 - u * u)
            crinkle = 0.004 * math.sin(u * math.pi * 2.0) * (v**1.8)
            r_scale = 1.0 + lip * (0.65 + 0.35 * edge_tuck) + crinkle
            lx = rx * r_scale * math.cos(phi) * math.sin(ang)
            ly = ry * (math.sin(phi) + 0.04 * (v**2) * edge_tuck)
            lz = rz * r_scale * math.cos(phi) * math.cos(ang)

            # Normal roughly radial outward
            nv_dir = Vector((lx / max(rx, 1e-4), ly / max(ry, 1e-4), lz / max(rz, 1e-4))).normalized()
            thk = thickness * (0.45 + 0.55 * edge_tuck) * (0.6 + 0.4 * (1.0 - 0.4 * v))
            p_out = (cx + lx + nv_dir.x * thk, cy + ly + nv_dir.y * thk, cz + lz + nv_dir.z * thk)
            p_in = (cx + lx - nv_dir.x * 0.002, cy + ly - nv_dir.y * 0.002, cz + lz - nv_dir.z * 0.002)
            outer_row.append(bm.verts.new(blender(p_out)))
            inner_row.append(bm.verts.new(blender(p_in)))
        outer_grid.append(outer_row)
        inner_grid.append(inner_row)

    faces: list[bmesh.types.BMFace] = []
    for iv in range(nv):
        for iu in range(nu):
            faces.append(
                bm.faces.new(
                    (
                        outer_grid[iv][iu],
                        outer_grid[iv][iu + 1],
                        outer_grid[iv + 1][iu + 1],
                        outer_grid[iv + 1][iu],
                    )
                )
            )
            faces.append(
                bm.faces.new(
                    (
                        inner_grid[iv][iu + 1],
                        inner_grid[iv][iu],
                        inner_grid[iv + 1][iu],
                        inner_grid[iv + 1][iu + 1],
                    )
                )
            )
    # Stitch rim all around
    for iu in range(nu):
        faces.append(bm.faces.new((outer_grid[0][iu + 1], outer_grid[0][iu], inner_grid[0][iu], inner_grid[0][iu + 1])))
        faces.append(bm.faces.new((outer_grid[nv][iu], outer_grid[nv][iu + 1], inner_grid[nv][iu + 1], inner_grid[nv][iu])))
    for iv in range(nv):
        faces.append(bm.faces.new((outer_grid[iv][0], outer_grid[iv + 1][0], inner_grid[iv + 1][0], inner_grid[iv][0])))
        faces.append(bm.faces.new((outer_grid[iv + 1][nu], outer_grid[iv][nu], inner_grid[iv][nu], inner_grid[iv + 1][nu])))

    _assign_part_and_skin(body, faces, part, skin, smooth=True)


def add_sprout_head(body: Body) -> None:
    """Round, layered Brussels sprout head with overlapping cabbage leaves, red bandana, and rocker face."""
    head_c = (0.0, 0.968, 0.008)
    rx, ry, rz = 0.172, 0.178, 0.168

    # Core rounded Brussels sprout bulb (slightly egg-shaped, slightly narrower at crown)
    sprout_rings = []
    n = 16
    levels = [
        (-0.172, 0.055, 0.052, 0.000),
        (-0.148, 0.118, 0.114, 0.002),
        (-0.105, 0.156, 0.152, 0.006),
        (-0.045, 0.174, 0.170, 0.010),
        (0.018, 0.174, 0.168, 0.010),
        (0.082, 0.158, 0.154, 0.006),
        (0.132, 0.124, 0.120, 0.000),
        (0.165, 0.072, 0.070, -0.004),
        (0.182, 0.022, 0.022, -0.005),
    ]
    for dy, lx, lz, dz in levels:
        ring_pts = []
        for i in range(n):
            ang = 2.0 * math.pi * i / n
            # Very subtle organic cabbage-leaf lobing around circumference
            lobe = 1.0 + 0.022 * math.cos(5.0 * ang + 0.3)
            ring_pts.append(
                (
                    head_c[0] + lx * lobe * math.cos(ang),
                    head_c[1] + dy,
                    head_c[2] + dz + lz * lobe * math.sin(ang),
                )
            )
        sprout_rings.append(ring_pts)
    _add_loft(body, sprout_rings, "sprout-main", "head", smooth=True)

    # Pale fibrous stalk collar connecting sprout into T-shirt neckline
    stalk_rings = [
        _oval_ring(0.768, 0.068, 0.064, 0.006, n=14),
        _oval_ring(0.795, 0.062, 0.058, 0.007, n=14),
        _oval_ring(0.822, 0.072, 0.068, 0.008, n=14),
    ]
    _add_loft(body, stalk_rings, "sprout-light", blend((0.77, "neck"), (0.81, "head"), soft=0.025), smooth=True)

    # Sculpted overlapping outer Brussels-sprout leaves cupping sides, cheeks & back!
    # Keep front face clear (-48..+48 deg in front) so eyes and smile read super cleanly.
    leaves_spec = [
        # Left & right cheek/temple cupping leaves
        (82, 1.48, 86, 0.095, 0.011, "sprout-dark", -0.05),
        (-82, 1.48, 86, 0.095, 0.011, "sprout-dark", -0.05),
        # Back-side overlapping outer leaves
        (132, 1.56, 88, 0.115, 0.012, "sprout-main", -0.02),
        (-132, 1.56, 88, 0.115, 0.012, "sprout-main", -0.02),
        # Rear centre broad outer leaf
        (180, 1.58, 92, 0.120, 0.012, "sprout-dark", -0.04),
        # Upper crown inner heart leaves peeking out ABOVE the bandana
        (25, 0.72, 74, 0.085, 0.010, "sprout-light", 0.78),
        (-30, 0.72, 74, 0.085, 0.010, "sprout-light", 0.78),
        (105, 0.74, 82, 0.095, 0.010, "sprout-light", 0.76),
        (-105, 0.74, 82, 0.095, 0.010, "sprout-light", 0.76),
        (180, 0.70, 84, 0.095, 0.010, "sprout-main", 0.78),
    ]
    for theta, span, arc, flare, thk, mat, ytilt in leaves_spec:
        _add_sprout_leaf(
            body,
            head_c,
            theta_deg=theta,
            rx=rx * 1.032,
            ry=ry * 1.032,
            rz=rz * 1.032,
            height_span=span,
            arc_deg=arc,
            flare=flare,
            thickness=thk,
            part=mat,
            skin="head",
            y_tilt=ytilt,
        )

    # Subtle layered inner sprout bud fold at crown (organic layered leaves, not a flat knob)
    for theta_c, mat_c in ((0, "sprout-light"), (125, "sprout-main"), (-125, "sprout-light")):
        _add_sprout_leaf(
            body,
            head_c,
            theta_deg=theta_c,
            rx=rx * 0.94,
            ry=ry * 1.045,
            rz=rz * 0.94,
            height_span=0.52,
            arc_deg=110,
            flare=0.05,
            thickness=0.011,
            part=mat_c,
            skin="head",
            y_tilt=0.98,
        )

    # === RED BANDANA tied tightly around Bruce's brow ===
    band_y = 1.045
    band_rings = []
    band_n = 16
    band_profile = [
        (-0.028, 1.07, 0.016),
        (-0.016, 1.12, 0.014),
        (0.000, 1.14, 0.012),
        (0.016, 1.11, 0.010),
        (0.028, 1.05, 0.008),
    ]
    for dy, rad_k, z_dip in band_profile:
        r_pts = []
        for i in range(band_n):
            ang = 2.0 * math.pi * i / band_n
            # Bandana tilts slightly lower at the back of the head (classic rocker tie)
            back_drop = -0.028 * max(0.0, -math.sin(ang))
            # Radius of sprout at this height
            y_local = (band_y + dy + back_drop) - head_c[1]
            lat_k = math.sqrt(max(0.18, 1.0 - (y_local / (ry * 1.04)) ** 2))
            bx = head_c[0] + rx * lat_k * rad_k * math.cos(ang)
            bz = head_c[2] + z_dip * 0.4 + rz * lat_k * rad_k * math.sin(ang)
            r_pts.append((bx, band_y + dy + back_drop, bz))
        band_rings.append(r_pts)
    _add_loft(body, band_rings, "bandana", "head", cap_bottom=True, cap_top=True, smooth=True)

    # Cream bandana paisley-dot accents along front & sides
    for deg in (-62, -32, 0, 32, 62, 110, -110):
        ang = math.radians(deg)
        bx = math.sin(ang) * 0.172
        bz = head_c[2] + 0.005 + math.cos(ang) * 0.169
        by = band_y - 0.008 * max(0.0, -math.cos(ang))
        _add_ellipsoid(
            body,
            (bx, by, bz),
            0.010,
            0.010,
            0.008,
            "bandana-trim",
            "head",
            segs=8,
            rings=5,
            tilt_y=ang,
        )

    # Bandana knot at the back-left of the sprout + two fluttering triangular tails!
    knot_pos = (0.042, 1.015, -0.175)
    _add_ellipsoid(body, knot_pos, 0.028, 0.024, 0.024, "bandana", "head", segs=10, rings=7)
    for sign, yaw_t, drop_len in ((1, 0.32, 0.135), (-1, -0.22, 0.115)):
        tail_pts = [
            (knot_pos[0] + sign * 0.010, knot_pos[1] - 0.004, knot_pos[2] - 0.005),
            (knot_pos[0] + sign * 0.036, knot_pos[1] - drop_len * 0.42, knot_pos[2] - 0.042),
            (knot_pos[0] + sign * 0.056, knot_pos[1] - drop_len * 0.80, knot_pos[2] - 0.068),
            (knot_pos[0] + sign * 0.064, knot_pos[1] - drop_len, knot_pos[2] - 0.082),
        ]
        _add_tube(body, tail_pts, [0.014, 0.022, 0.016, 0.004], "bandana", "head", sides=8)
        # Small cream dot near tail end
        _add_ellipsoid(
            body,
            (knot_pos[0] + sign * 0.046, knot_pos[1] - drop_len * 0.62, knot_pos[2] - 0.064),
            0.007,
            0.007,
            0.007,
            "bandana-trim",
            "head",
            segs=6,
            rings=4,
            tilt_y=yaw_t,
        )

    # === FACE (expressive working-class rocker eyes, brows, cheeky smirk) ===
    for sx in (1, -1):
        # Eye sclera recessed nicely onto the front sprout curve
        eye_x = sx * 0.056
        eye_y = 0.968
        eye_z = 0.164
        _add_ellipsoid(
            body,
            (eye_x, eye_y, eye_z),
            0.026,
            0.028,
            0.016,
            "eyes",
            "head",
            segs=12,
            rings=8,
            tilt_y=-sx * 0.24,
        )
        # Pupil
        _add_ellipsoid(
            body,
            (eye_x + sx * 0.002, eye_y - 0.001, eye_z + 0.012),
            0.014,
            0.015,
            0.009,
            "pupils",
            "head",
            segs=10,
            rings=6,
            tilt_y=-sx * 0.24,
        )
        # Catchlight
        _add_ellipsoid(
            body,
            (eye_x + sx * 0.008, eye_y + 0.007, eye_z + 0.018),
            0.005,
            0.005,
            0.004,
            "eye-shine",
            "head",
            segs=6,
            rings=4,
        )
        # Thick leafy expressive eyebrows angled slightly determined/confident
        brow_pts = [
            (sx * 0.028, 1.002, 0.175),
            (sx * 0.056, 1.008, 0.174),
            (sx * 0.088, 1.001, 0.158),
        ]
        _add_tube(body, brow_pts, [0.009, 0.011, 0.008], "brows", "head", sides=7)

    # Small rounded sprout-bud nose
    _add_ellipsoid(body, (0.0, 0.935, 0.178), 0.018, 0.014, 0.016, "sprout-light", "head", segs=10, rings=6)

    # Warm confident crooked rocker grin
    mouth_pts = [
        (-0.044, 0.892, 0.163),
        (-0.018, 0.885, 0.174),
        (0.012, 0.886, 0.175),
        (0.046, 0.897, 0.161),
    ]
    _add_tube(body, mouth_pts, [0.005, 0.008, 0.008, 0.005], "mouth", "head", sides=7)


def add_torso_and_denim(body: Body) -> None:
    """Compact sturdy torso: white T-shirt tucked into indigo jeans, leather belt & brass buckle,
    and an open faded-blue denim jacket with chest pockets, folded collar, and brass studs."""
    # === WHITE T-SHIRT (core torso) ===
    tee_rings = [
        _oval_ring(0.455, 0.128, 0.106, 0.000, n=18),
        _oval_ring(0.520, 0.136, 0.112, 0.003, n=18),
        _oval_ring(0.595, 0.148, 0.118, 0.005, n=18),
        _oval_ring(0.675, 0.156, 0.116, 0.004, n=18),
        _oval_ring(0.735, 0.144, 0.102, 0.003, n=18),
        _oval_ring(0.772, 0.082, 0.072, 0.005, n=18),
    ]
    _add_loft(body, tee_rings, "tee", TORSO_SKIN, smooth=True)

    # T-shirt crew-neck ribbing collar
    crew_rings = [
        _oval_ring(0.758, 0.086, 0.076, 0.006, n=16),
        _oval_ring(0.772, 0.082, 0.074, 0.007, n=16),
        _oval_ring(0.782, 0.075, 0.068, 0.007, n=16),
    ]
    _add_loft(body, crew_rings, "tee", blend((0.74, "chest"), (0.78, "neck"), soft=0.025), smooth=True)

    # === PELVIS / INDIGO WORK JEANS WAIST ===
    jeans_rings = [
        _oval_ring(0.355, 0.124, 0.102, -0.004, n=18),
        _oval_ring(0.405, 0.136, 0.112, -0.002, n=18),
        _oval_ring(0.455, 0.136, 0.112, 0.000, n=18),
        _oval_ring(0.482, 0.134, 0.110, 0.000, n=18),
    ]
    _add_loft(body, jeans_rings, "jeans", TORSO_SKIN, smooth=True)

    # Born-in-the-USA red bandana/hanky tucked out of back-right jeans pocket!
    hanky_pts = [
        (-0.075, 0.450, -0.106),
        (-0.084, 0.405, -0.118),
        (-0.092, 0.358, -0.122),
        (-0.088, 0.325, -0.118),
    ]
    _add_tube(body, hanky_pts, [0.020, 0.024, 0.018, 0.005], "bandana", "hips", sides=7)

    # === LEATHER BELT & BRASS BUCKLE ===
    belt_rings = [
        _oval_ring(0.464, 0.141, 0.117, 0.001, n=20),
        _oval_ring(0.490, 0.141, 0.117, 0.001, n=20),
    ]
    _add_loft(body, belt_rings, "belt", TORSO_SKIN, smooth=True)
    # Brass rectangular buckle at front centre
    _add_box(body, (0.0, 0.477, 0.120), 0.026, 0.017, 0.008, "brass", TORSO_SKIN, bevel=0.003, smooth=True)
    _add_box(body, (0.0, 0.477, 0.124), 0.013, 0.009, 0.005, "belt", TORSO_SKIN, smooth=False)

    # === OPEN FADED BLUE DENIM JACKET SHELL ===
    # Open V-gap down the front so the crisp white T-shirt and belt buckle show clearly!
    bm = body.bm
    jacket_levels = [
        (0.490, 0.146, 0.122, 0.000, 32),   # jacket hem above belt
        (0.545, 0.153, 0.126, 0.002, 30),
        (0.615, 0.163, 0.130, 0.004, 28),
        (0.685, 0.172, 0.128, 0.003, 27),
        (0.742, 0.160, 0.114, 0.001, 28),   # shoulder line
        (0.774, 0.100, 0.084, -0.002, 32),  # collar base
    ]
    n_arc = 18
    outer_rows = []
    inner_rows = []
    thk = 0.010
    for y, jrx, jrz, z_off, gap_deg in jacket_levels:
        # Angle measured from +Z front (0 deg): sweep from +gap_deg around back (180) to 360-gap_deg
        a_start = math.radians(gap_deg)
        a_end = math.radians(360.0 - gap_deg)
        o_row = []
        i_row = []
        for i in range(n_arc + 1):
            t = i / n_arc
            ang = a_start + t * (a_end - a_start)
            sa, ca = math.sin(ang), math.cos(ang)
            o_row.append(bm.verts.new(blender((jrx * sa, y, z_off + jrz * ca))))
            i_row.append(bm.verts.new(blender(((jrx - thk) * sa, y, z_off + (jrz - thk) * ca))))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    jfaces: list[bmesh.types.BMFace] = []
    for r in range(len(jacket_levels) - 1):
        for i in range(n_arc):
            jfaces.append(bm.faces.new((outer_rows[r][i], outer_rows[r][i + 1], outer_rows[r + 1][i + 1], outer_rows[r + 1][i])))
            jfaces.append(bm.faces.new((inner_rows[r][i + 1], inner_rows[r][i], inner_rows[r + 1][i], inner_rows[r + 1][i + 1])))
    # Bottom hem, top neckline, and front vertical plackets
    for i in range(n_arc):
        jfaces.append(bm.faces.new((outer_rows[0][i + 1], outer_rows[0][i], inner_rows[0][i], inner_rows[0][i + 1])))
        jfaces.append(bm.faces.new((outer_rows[-1][i], outer_rows[-1][i + 1], inner_rows[-1][i + 1], inner_rows[-1][i])))
    for r in range(len(jacket_levels) - 1):
        jfaces.append(bm.faces.new((outer_rows[r][0], outer_rows[r + 1][0], inner_rows[r + 1][0], inner_rows[r][0])))
        jfaces.append(bm.faces.new((outer_rows[r + 1][-1], outer_rows[r][-1], inner_rows[r][-1], inner_rows[r + 1][-1])))
    _assign_part_and_skin(body, jfaces, "denim", TORSO_SKIN, smooth=True)

    # Folded turned-down denim jacket collar
    collar_pts = []
    for i in range(13):
        ang = math.radians(38.0 + (284.0 * i / 12.0))
        collar_pts.append((0.106 * math.sin(ang), 0.774 - 0.010 * max(0.0, math.cos(ang)), -0.002 + 0.094 * math.cos(ang)))
    _add_tube(body, collar_pts, [0.016] * len(collar_pts), "denim", blend((0.74, "chest"), (0.78, "neck"), soft=0.025), sides=8)

    # Denim jacket chest flap pockets + brass buttons along front plackets
    for sx in (1, -1):
        # Chest pocket box
        _add_box(
            body,
            (sx * 0.092, 0.652, 0.112),
            0.026,
            0.028,
            0.008,
            "denim",
            TORSO_SKIN,
            yaw=sx * 0.34,
            bevel=0.003,
            smooth=True,
        )
        # Pocket flap with brass stud
        _add_box(
            body,
            (sx * 0.093, 0.674, 0.116),
            0.028,
            0.009,
            0.009,
            "denim-cuff",
            TORSO_SKIN,
            yaw=sx * 0.34,
            bevel=0.002,
            smooth=True,
        )
        _add_ellipsoid(body, (sx * 0.095, 0.672, 0.123), 0.005, 0.005, 0.004, "brass", TORSO_SKIN, segs=6, rings=4)
        # Front placket brass buttons (3 per side)
        for by, bz in ((0.695, 0.118), (0.618, 0.123), (0.540, 0.118)):
            _add_ellipsoid(body, (sx * 0.072, by, bz), 0.006, 0.006, 0.005, "brass", TORSO_SKIN, segs=6, rings=4)


def add_arms(body: Body) -> None:
    """Rolled-up denim sleeves to the elbows + thick pale-denim cuffs + sturdy green sprout forearms & hands."""
    for side, sx in SIDES.items():
        sh = Vector(mirror(BIPED.arm[0], sx))
        el = Vector(mirror(BIPED.arm[1], sx))
        wr = Vector(mirror(BIPED.arm[2], sx))
        ft = Vector(mirror(BIPED.arm[3], sx))

        u_arm = f"upper_arm_{side}"
        f_arm = f"forearm_{side}"
        hand_b = f"hand_{side}"

        # Shoulder cap in denim
        _add_ellipsoid(body, tuple(sh), 0.048, 0.046, 0.046, "denim", blend((0.0, "chest"), (0.04, u_arm)), segs=12, rings=8)

        # Upper denim sleeve (shoulder to just above elbow)
        sleeve_end = sh.lerp(el, 0.88)
        _add_tube(
            body,
            [tuple(sh), tuple(sh.lerp(el, 0.45)), tuple(sleeve_end)],
            [0.046, 0.045, 0.044],
            "denim",
            u_arm,
            sides=10,
        )

        # Thick rolled-up pale-denim cuff right around elbow!
        cuff_a = sh.lerp(el, 0.78)
        cuff_b = el.lerp(wr, 0.14)
        _add_tube(
            body,
            [tuple(cuff_a), tuple(el), tuple(cuff_b)],
            [0.052, 0.055, 0.051],
            "denim-cuff",
            u_arm,
            sides=10,
        )

        # Sturdy green sprout forearm extending seamlessly from rolled cuff into palm
        palm = wr.lerp(ft, 0.48)
        _add_tube(
            body,
            [tuple(el), tuple(el.lerp(wr, 0.50)), tuple(wr), tuple(palm)],
            [0.036, 0.033, 0.027, 0.025],
            "sprout-skin",
            f_arm,
            sides=10,
        )

        # Expressive mitten/hand gripping or relaxed
        _add_ellipsoid(body, tuple(palm), 0.033, 0.025, 0.036, "sprout-skin", hand_b, segs=10, rings=7)
        # Thumb
        thumb_base = palm + Vector((-sx * 0.022, 0.008, 0.012))
        thumb_tip = palm + Vector((-sx * 0.034, -0.006, 0.028))
        _add_tube(body, [tuple(thumb_base), tuple(thumb_tip)], [0.012, 0.009], "sprout-skin", hand_b, sides=7)
        # Curled fingers pad
        finger_pos = wr.lerp(ft, 0.84) + Vector((0.0, -0.010, 0.004))
        _add_ellipsoid(body, tuple(finger_pos), 0.026, 0.016, 0.022, "sprout-skin", hand_b, segs=8, rings=6)


def add_legs_and_boots(body: Body) -> None:
    """Faded indigo jeans with turn-up cuffs + heavy brown leather porter work boots grounded at y=0."""
    for side, sx in SIDES.items():
        hip = Vector(mirror(BIPED.leg[0], sx))
        knee = Vector(mirror(BIPED.leg[1], sx))
        ank = Vector(mirror(BIPED.leg[2], sx))

        thigh_b = f"thigh_{side}"
        shin_b = f"shin_{side}"
        foot_b = f"foot_{side}"

        # Jeans thigh
        _add_tube(
            body,
            [tuple(hip + Vector((0, 0.02, 0))), tuple(hip.lerp(knee, 0.5)), tuple(knee)],
            [0.068, 0.060, 0.055],
            "jeans",
            thigh_b,
            sides=12,
        )
        # Jeans shin down to boot top
        cuff_y = ank + Vector((0, 0.048, 0))
        _add_tube(
            body,
            [tuple(knee), tuple(knee.lerp(cuff_y, 0.55)), tuple(cuff_y)],
            [0.055, 0.051, 0.050],
            "jeans",
            shin_b,
            sides=12,
        )
        # Rolled lighter-denim jeans cuff above work boot
        _add_tube(
            body,
            [tuple(cuff_y + Vector((0, 0.016, 0))), tuple(cuff_y - Vector((0, 0.014, 0)))],
            [0.055, 0.055],
            "denim-cuff",
            shin_b,
            sides=12,
        )

        # === HEAVY LEATHER WORK BOOT (grounded cleanly at y = 0.0) ===
        bx = ank.x
        # Boot ankle shaft
        shaft_rings = [
            _oval_ring(0.052, 0.046, 0.050, ank.z + 0.008, bx, n=12),
            _oval_ring(0.095, 0.044, 0.046, ank.z + 0.004, bx, n=12),
        ]
        _add_loft(body, shaft_rings, "boot", foot_b, smooth=True)

        # Boot foot vamp & rounded toe box
        boot_pts = [
            (bx - 0.046, 0.020, -0.048), (bx + 0.046, 0.020, -0.048),
            (bx - 0.050, 0.020, 0.050),  (bx + 0.050, 0.020, 0.050),
            (bx - 0.042, 0.020, 0.122),  (bx + 0.042, 0.020, 0.122),
            (bx, 0.024, 0.135),
            (bx - 0.042, 0.068, -0.042), (bx + 0.042, 0.068, -0.042),
            (bx - 0.045, 0.068, 0.045),  (bx + 0.045, 0.068, 0.045),
            (bx - 0.036, 0.058, 0.112),  (bx + 0.036, 0.058, 0.112),
            (bx, 0.052, 0.128),
        ]
        faces = body.hull(boot_pts, "boot", foot_b)
        for f in faces:
            f.smooth = True

        # Thick dark rubber lug sole with bottom sitting flush at y = 0.000
        sole_pts = [
            (bx - 0.050, 0.000, -0.052), (bx + 0.050, 0.000, -0.052),
            (bx - 0.054, 0.000, 0.052),  (bx + 0.054, 0.000, 0.052),
            (bx - 0.045, 0.000, 0.126),  (bx + 0.045, 0.000, 0.126),
            (bx, 0.000, 0.139),
            (bx - 0.049, 0.022, -0.050), (bx + 0.049, 0.022, -0.050),
            (bx - 0.053, 0.022, 0.052),  (bx + 0.053, 0.022, 0.052),
            (bx - 0.044, 0.022, 0.124),  (bx + 0.044, 0.022, 0.124),
            (bx, 0.022, 0.137),
        ]
        body.hull(sole_pts, "boot-sole", foot_b)

        # Boot laces + brass eyelets on front instep
        for ly, lz in ((0.064, 0.048), (0.076, 0.042), (0.088, 0.038)):
            _add_box(body, (bx, ly, lz), 0.022, 0.004, 0.004, "tag-cream", foot_b)
            for esx in (-1, 1):
                _add_ellipsoid(body, (bx + esx * 0.022, ly, lz), 0.004, 0.004, 0.004, "brass", foot_b, segs=6, rings=4)


def add_luggage_trolley(body: Body) -> None:
    """Classic Coach Station porter luggage trolley beside Bruce's right hand (`skin='root'`),
    grounded on four rubber castors at y=0, push-bar tucked right under his right hand, loaded
    with two vintage strapped suitcases."""
    # Trolley sits on Bruce's right (-X) angled slightly forward so it frames the silhouette cleanly
    tx = -0.375
    tz = 0.245
    deck_y = 0.108
    deck_hx = 0.165
    deck_hz = 0.235

    # === 4 RUBBER CASTOR WHEELS (bottom flush at y = 0.000) + STEEL FORKS ===
    wheel_r = 0.046
    for wx_off in (-0.125, 0.125):
        for wz_off in (-0.175, 0.175):
            wx = tx + wx_off
            wz = tz + wz_off
            # Wheel cylinder oriented with axle along X
            w_pts = [
                (wx - 0.015, wheel_r, wz),
                (wx + 0.015, wheel_r, wz),
            ]
            _add_tube(body, w_pts, [wheel_r, wheel_r], "boot-sole", "root", sides=14)
            # Hubcap
            _add_tube(body, [(wx - 0.017, wheel_r, wz), (wx + 0.017, wheel_r, wz)], [0.018, 0.018], "trolley-metal", "root", sides=10)
            # Fork bracket up to deck
            _add_box(body, (wx, 0.076, wz), 0.018, 0.026, 0.018, "trolley-metal", "root")

    # === FLAT TIMBER-SLATTED DECK + STEEL BUMPER FRAME ===
    _add_box(body, (tx, deck_y, tz), deck_hx + 0.010, 0.014, deck_hz + 0.010, "trolley-metal", "root", bevel=0.005, smooth=True)
    # 5 timber deck slats
    for i in range(5):
        sx_slat = tx - 0.128 + i * 0.064
        _add_box(body, (sx_slat, deck_y + 0.016, tz), 0.025, 0.007, deck_hz - 0.008, "trolley-wood", "root")

    # === TUBULAR STEEL PUSH-HANDLE FRAME ===
    # Rear upright posts rise on the -Z side (closest to Bruce's right hand at (-0.232, 0.555, 0.145)!)
    bar_y = 0.540
    bar_z = tz - deck_hz + 0.020  # z = 0.030, then curves forward to z = 0.145 right under right hand!
    # Wait: Bruce's right hand is at (-0.232, 0.555, 0.145), so place the angled push-handle right across
    # x = -0.525 .. -0.215 at y = 0.535, z = 0.145 so his right palm rests directly on the inner edge of the grip!
    handle_z = 0.145
    post_z = tz - deck_hz + 0.015  # 0.025
    left_post_x = tx + deck_hx - 0.015   # -0.225 (right beside Bruce's right hand x=-0.232!)
    right_post_x = tx - deck_hx + 0.015  # -0.525

    frame_pts = [
        (left_post_x, deck_y + 0.010, post_z),
        (left_post_x, 0.440, post_z),
        (left_post_x, bar_y, handle_z),
        (right_post_x, bar_y, handle_z),
        (right_post_x, 0.440, post_z),
        (right_post_x, deck_y + 0.010, post_z),
    ]
    _add_tube(body, frame_pts, [0.013] * len(frame_pts), "trolley-metal", "root", sides=8)

    # Diagonal support struts + mid crossbar
    for px in (left_post_x, right_post_x):
        _add_tube(
            body,
            [(px, 0.290, post_z), (px, deck_y + 0.012, post_z + 0.115)],
            [0.010, 0.010],
            "trolley-metal",
            "root",
            sides=7,
        )
    _add_tube(
        body,
        [(left_post_x, 0.300, post_z), (right_post_x, 0.300, post_z)],
        [0.010, 0.010],
        "trolley-metal",
        "root",
        sides=7,
    )
    # Dark rubber grip sleeve along push bar
    _add_tube(
        body,
        [(left_post_x - 0.022, bar_y, handle_z), (right_post_x + 0.022, bar_y, handle_z)],
        [0.018, 0.018],
        "trolley-grip",
        "root",
        sides=10,
    )

    # === SUITCASE 1: LARGE VINTAGE OXBLOOD LEATHER CASE ON DECK ===
    c1_c = (tx - 0.005, deck_y + 0.023 + 0.092, tz + 0.042)
    c1_hx, c1_hy, c1_hz = 0.140, 0.092, 0.165
    _add_box(body, c1_c, c1_hx, c1_hy, c1_hz, "case-oxblood", "root", yaw=0.05, bevel=0.014, smooth=True)
    # Two dark leather straps wrapping suitcase 1 + brass buckles
    for sz_off in (-0.078, 0.078):
        _add_box(
            body,
            (c1_c[0], c1_c[1], c1_c[2] + sz_off),
            c1_hx + 0.006,
            c1_hy + 0.006,
            0.014,
            "case-strap",
            "root",
            yaw=0.05,
        )
        _add_box(
            body,
            (c1_c[0], c1_c[1] + c1_hy + 0.008, c1_c[2] + sz_off),
            0.018,
            0.005,
            0.018,
            "brass",
            "root",
            yaw=0.05,
        )
    # Brass corner protectors on front-top corners
    for cx_s in (-1, 1):
        for cz_s in (-1, 1):
            _add_box(
                body,
                (c1_c[0] + cx_s * (c1_hx - 0.012), c1_c[1] + c1_hy - 0.012, c1_c[2] + cz_s * (c1_hz - 0.012)),
                0.018,
                0.018,
                0.018,
                "brass",
                "root",
                yaw=0.05,
            )
    # Suitcase 1 carry handle on front (+Z) face + dangling cream coach luggage tag
    h1_z = c1_c[2] + c1_hz + 0.010
    _add_tube(
        body,
        [
            (c1_c[0] - 0.042, c1_c[1] + 0.005, h1_z - 0.008),
            (c1_c[0] - 0.036, c1_c[1] + 0.005, h1_z + 0.020),
            (c1_c[0] + 0.036, c1_c[1] + 0.005, h1_z + 0.020),
            (c1_c[0] + 0.042, c1_c[1] + 0.005, h1_z - 0.008),
        ],
        [0.009, 0.010, 0.010, 0.009],
        "case-strap",
        "root",
        sides=7,
    )
    _add_box(body, (c1_c[0] + 0.028, c1_c[1] - 0.028, h1_z + 0.018), 0.016, 0.026, 0.003, "tag-cream", "root", roll=-0.18)

    # === SUITCASE 2: SMALLER SLATE-TEAL HARD CASE STACKED SLIGHTLY ASKEW ON TOP ===
    c2_c = (tx - 0.012, c1_c[1] + c1_hy + 0.068, tz + 0.055)
    c2_hx, c2_hy, c2_hz = 0.112, 0.068, 0.128
    _add_box(body, c2_c, c2_hx, c2_hy, c2_hz, "case-slate", "root", yaw=-0.16, bevel=0.012, smooth=True)
    # Travel stickers in dusk amber & cream
    _add_box(body, (c2_c[0] + 0.032, c2_c[1] + c2_hy + 0.002, c2_c[2] + 0.025), 0.032, 0.003, 0.022, "sticker-amber", "root", yaw=0.22)
    _add_box(body, (c2_c[0] - 0.036, c2_c[1] + c2_hy + 0.002, c2_c[2] - 0.028), 0.026, 0.003, 0.018, "tag-cream", "root", yaw=-0.35)
    # Brass latches on front (+Z) of case 2
    for lx in (-0.048, 0.048):
        _add_box(
            body,
            (c2_c[0] + lx, c2_c[1] + 0.005, c2_c[2] + c2_hz + 0.003),
            0.012,
            0.014,
            0.006,
            "brass",
            "root",
            yaw=-0.16,
        )


def build(out_path: str, preview_dir: str | None) -> None:
    empty_scene()
    materials = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    rig = armature("bruce-sproutsteen", BIPED)
    anchors(rig, BIPED)

    body = Body(materials)
    add_sprout_head(body)
    add_torso_and_denim(body)
    add_arms(body)
    add_legs_and_boots(body)
    add_luggage_trolley(body)

    mesh_obj = body.finish("bruce-sproutsteen", rig.object)

    style = Style(stride=0.85, knee=0.90, waddle=4.0, head=(2.0, -2.0, 3.0))
    clips(rig, BIPED, style)
    sit_clip(rig, BIPED, style)

    export_glb(out_path)
    if preview_dir:
        from lib.preview import previews

        previews(rig, preview_dir, HEIGHT, room="coach-station", clips=("idle", "walk", "talk", "sit"))


if __name__ == "__main__":
    args = arguments("Build Bruce Sproutsteen (#336), Coach Station Brussels-sprout porter.")
    build(args.out, args.previews)
