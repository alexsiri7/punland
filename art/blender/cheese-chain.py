"""Heavy forged iron chain and comically oversized brass padlock for Gordon's cheese under glass,
object/cheese-chain (#844): matches object/cheese-bell's exact shelf height and floor origin
(origin on floor y = 0, pantry top shelf at y = 1.60 m) so placing both at the same floor point
lines them up cleanly.

Built as its own entity drawn over `cheese-bell` while the cheese is chained, and hidden when the
chef unchains it:
- Two criss-crossed wraps of chunky interlocking angular iron chain links hugging the glass cloche
  (`CLOCHE_PROFILE` from `cheese-bell.py`) with clean radial clearance and zero glass clipping.
- A taut anchor tether of iron links chaining the lock down to a bolted iron staple plate on the
  left of the wooden platter ("Chained to the shelf").
- A big, comically oversized chamfered brass padlock resting at the front-left of the bell beside
  (and clear of) the RESERVED tag, angled toward the kitchen's `cam_main` with a heavy steel
  U-shackle, stepped brass collars, corner rivets, and a crisp recessed dark keyhole.

Built from scratch every run, <= 2,000 tris, origin at floor base centre (y = 0), glTF axes
(+Y up, +Z front), with `anchor_grip` at shelf height.

    blender -b --factory-startup --python art/blender/cheese-chain.py -- \\
        --out frontend/public/models/objects/cheese-chain.glb \\
        [--previews docs/screenshots/blender/cheese-chain]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO
from lib.props import Place, box, placed, same

# STYLE.md indie dusk palette + cheese-bell.py & kitchen.py metal tones.
COLOURS = {
    "iron": "#646878",          # forged iron chain links (cool slate-iron that pops clearly against the dark pantry)
    "iron-dark": "#454856",     # shelf anchor base plate & staple shadow base
    "steel": "#9E9BA8",         # hardened steel U-shackle & anchor bolt heads (pantry.py lid / STYLE.md cool grey)
    "brass": "#D8B36C",         # gleaming padlock body (matches cheese-bell.py brass finial)
    "brass-bright": "#E3C58A",  # STYLE.md Sign gold: raised front escutcheon panel & rivets
    "brass-dark": "#98733B",    # stepped top/bottom collars, trim & keyhole surround (matches cheese-bell.py)
    "keyhole": "#26272E",       # STYLE.md Slot dark: unmistakable keyhole recess
}

#: Pantry top shelf surface height (metres above floor origin y = 0), matching cheese-bell.py.
SHELF_Y = 1.60

#: Exact glass cloche profile from cheese-bell.py (y relative to SHELF_Y, radius).
CLOCHE_PROFILE: list[tuple[float, float]] = [
    (0.028, 0.097),
    (0.036, 0.093),
    (0.052, 0.091),
    (0.185, 0.088),
    (0.222, 0.083),
    (0.256, 0.070),
    (0.282, 0.048),
    (0.298, 0.024),
    (0.304, 0.008),
]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _cloche_r(y: float) -> float:
    if y <= CLOCHE_PROFILE[0][0]:
        return CLOCHE_PROFILE[0][1]
    for (ya, ra), (yb, rb) in zip(CLOCHE_PROFILE, CLOCHE_PROFILE[1:]):
        if ya <= y <= yb:
            t = (y - ya) / (yb - ya)
            return ra + (rb - ra) * t
    return CLOCHE_PROFILE[-1][1]


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    closed_loop: bool = False,
    place: Place = same,
) -> None:
    """Lofts flat-shaded quads through equal-length point rings."""
    bm = body.bm
    slot = _slot(body, part)
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(place(p))) for p in ring] for ring in rings]
    faces = []
    pairs = list(zip(v_rings, v_rings[1:]))
    if closed_loop:
        pairs.append((v_rings[-1], v_rings[0]))
    for r0, r1 in pairs:
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    if not closed_loop:
        if cap_start:
            faces.append(bm.faces.new(list(reversed(v_rings[0]))))
        if cap_end:
            faces.append(bm.faces.new(v_rings[-1]))
    for f in faces:
        f.material_index = slot
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_bevel_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    chamfer: float = 0.006,
    place: Place = same,
) -> None:
    """Chamfered rectangular prism with crisp flat bevel facets catching the toon ramp."""
    x0, y0, z0 = low
    x1, y1, z1 = high
    c = min(chamfer, (x1 - x0) * 0.28, (y1 - y0) * 0.28, (z1 - z0) * 0.28)
    if c <= 1e-5:
        box(body, low, high, part, place=place)
        return
    r0 = [(x0 + c, y0, z0 + c), (x1 - c, y0, z0 + c), (x1 - c, y0, z1 - c), (x0 + c, y0, z1 - c)]
    r1 = [(x0, y0 + c, z0), (x1, y0 + c, z0), (x1, y0 + c, z1), (x0, y0 + c, z1)]
    r2 = [(x0, y1 - c, z0), (x1, y1 - c, z0), (x1, y1 - c, z1), (x0, y1 - c, z1)]
    r3 = [(x0 + c, y1, z0 + c), (x1 - c, y1, z0 + c), (x1 - c, y1, z1 - c), (x0 + c, y1, z1 - c)]
    add_loft(body, [r0, r1, r2, r3], part, place=place)


def add_curved_bar(
    body: Body,
    spine: Sequence[Point],
    radius: float,
    part: str,
    sides: int = 6,
    place: Place = same,
) -> None:
    """Continuous flat-shaded bent bar along `spine` (parallel-transport frame) for shackles & staples."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized())

    # Initial frame perpendicular to first tangent.
    t0 = tangents[0]
    ref = Vector((0.0, 0.0, 1.0)) if abs(t0.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    n_vec = (ref - t0 * ref.dot(t0)).normalized()
    b_vec = t0.cross(n_vec).normalized()

    rings: list[list[Point]] = []
    for i, (p, t) in enumerate(zip(pts, tangents)):
        if i > 0:
            # Parallel-transport normal across bend.
            n_vec = (n_vec - t * n_vec.dot(t)).normalized()
            b_vec = t.cross(n_vec).normalized()
        ring = [
            tuple(
                p
                + radius
                * (
                    math.cos(2 * math.pi * k / sides + math.pi / sides) * n_vec
                    + math.sin(2 * math.pi * k / sides + math.pi / sides) * b_vec
                )
            )
            for k in range(sides)
        ]
        rings.append(ring)
    add_loft(body, rings, part, cap_start=True, cap_end=True, place=place)


def add_chain_link(
    body: Body,
    centre: Vector,
    tangent: Vector,
    normal: Vector,
    half_len: float,
    half_wid: float,
    wire_r: float,
    part: str,
    place: Place = same,
) -> None:
    """One chunky angular forged-iron chain link (6-segment stretched hex loop, 4-sided bar -> 48 tris).
    `tangent` runs along the link length; `normal` is perpendicular to the link's loop plane."""
    u = tangent.normalized()
    w = (normal - u * normal.dot(u)).normalized()
    v = w.cross(u).normalized()

    # 6 angular loop stations in the (u, v) plane: elongated stadium hexagon.
    s = 0.56
    loop_2d = [
        (half_len, 0.0),
        (half_len * s, half_wid),
        (-half_len * s, half_wid),
        (-half_len, 0.0),
        (-half_len * s, -half_wid),
        (half_len * s, -half_wid),
    ]
    n_st = len(loop_2d)
    rings: list[list[Point]] = []
    for i in range(n_st):
        cu, cv = loop_2d[i]
        pu, pv = loop_2d[(i - 1) % n_st]
        nu, nv = loop_2d[(i + 1) % n_st]
        # Outward in-plane normal bisecting the two adjacent edges (for clean uniform bevel miter).
        e_prev = Vector((cu - pu, cv - pv)).normalized()
        e_next = Vector((nu - cu, nv - cv)).normalized()
        out_prev = Vector((e_prev.y, -e_prev.x))
        out_next = Vector((e_next.y, -e_next.x))
        out2 = (out_prev + out_next).normalized()
        # Ensure outward points away from origin (0, 0).
        if out2.x * cu + out2.y * cv < 0:
            out2 = -out2
        miter = 1.0 / max(0.75, out2.dot(out_prev))
        out3 = out2.x * u + out2.y * v
        station = centre + cu * u + cv * v
        # 4-sided square-forged bar cross-section tilted 45 deg for flat outer/inner/top/bottom facets.
        ring = []
        for ang in (0.25 * math.pi, 0.75 * math.pi, 1.25 * math.pi, 1.75 * math.pi):
            offset = wire_r * (math.cos(ang) * miter * out3 + math.sin(ang) * w)
            ring.append(tuple(station + offset))
        rings.append(ring)

    add_loft(body, rings, part, closed_loop=True, place=place)


def resample_polyline(points: Sequence[Vector], count: int, closed: bool = False) -> list[tuple[Vector, Vector]]:
    """Resamples a polyline into `count` evenly spaced `(centre, unit_tangent)` samples."""
    pts = list(points)
    if closed:
        pts.append(pts[0])
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + (b - a).length)
    total = cum[-1]

    def sample_at(s: float) -> tuple[Vector, Vector]:
        s = s % total if closed else max(0.0, min(total, s))
        for i in range(len(pts) - 1):
            if cum[i] <= s <= cum[i + 1] or i == len(pts) - 2:
                seg = cum[i + 1] - cum[i]
                t = (s - cum[i]) / seg if seg > 1e-9 else 0.0
                pos = pts[i].lerp(pts[i + 1], t)
                tan = (pts[i + 1] - pts[i]).normalized()
                return pos, tan
        return pts[-1], (pts[-1] - pts[-2]).normalized()

    out = []
    for k in range(count):
        if closed:
            s = total * (k + 0.5) / count
        else:
            s = total * (k + 0.5) / count
        out.append(sample_at(s))
    return out


def add_chain_run(
    body: Body,
    path: Sequence[Vector],
    count: int,
    *,
    closed: bool = False,
    half_len: float | None = None,
    half_wid: float = 0.0098,
    wire_r: float = 0.0044,
    phase: int = 0,
    place: Place = same,
) -> None:
    """Places `count` interlocking forged iron links along `path`, alternating +45 / -45 deg
    around the radial normal so every link hugs the bell uniformly and interlocks at 90 deg."""
    pts = list(path)
    if closed:
        pts.append(pts[0])
    total_len = sum((b - a).length for a, b in zip(pts, pts[1:]))
    pitch = total_len / count
    # Guarantee consistent physical overlap between consecutive links without over-long chords on curves.
    hl = half_len if half_len is not None else pitch * 0.5 + wire_r * 1.10
    samples = resample_polyline(path, count, closed=closed)
    for idx, (centre, tangent) in enumerate(samples):
        # Radial outward from bell axis (0, y, 0) keeps links cleanly parallel to the glass surface.
        rad = Vector((centre.x, 0.0, centre.z))
        if rad.length < 1e-5:
            rad = Vector((0.0, 0.0, 1.0))
        else:
            rad.normalize()
        # Project radial normal orthogonal to tangent.
        n0 = rad - tangent * rad.dot(tangent)
        if n0.length < 1e-5:
            n0 = Vector((0.0, 1.0, 0.0))
        else:
            n0.normalize()
        b0 = tangent.cross(n0).normalized()
        # Alternate +45 deg and -45 deg (90 deg apart!) so consecutive links interlock cleanly.
        angle = math.radians(45.0 if (idx + phase) % 2 == 0 else -45.0)
        normal = math.cos(angle) * n0 + math.sin(angle) * b0
        add_chain_link(body, centre, tangent, normal, hl, half_wid, wire_r, "iron", place=place)


def build_padlock(body: Body, to_shelf: Place) -> tuple[Vector, Vector, Vector]:
    """Comically oversized heavy brass padlock sitting at the front-left of the bell, angled toward
    `cam_main`, clearly separated from the RESERVED tag on the right and grounded on the shelf.
    Returns `(shackle_eye_left, shackle_eye_right, shackle_outer_left)` in shelf-relative
    coordinates so the bell wraps and shelf tether thread cleanly through the shackle."""
    pad_local = placed(turn=(-6.0, -20.0, 1.5), move=(-0.068, 0.049, 0.124))

    def pp(pt: Point) -> Point:
        return to_shelf(pad_local(pt))

    # Main heavy chamfered brass lock body: 8.6 cm wide x 8.8 cm tall x 3.8 cm thick.
    bw, bh, bd = 0.043, 0.044, 0.019
    add_bevel_box(body, (-bw, -bh, -bd), (bw, bh, bd), "brass", chamfer=0.007, place=pp)

    # Stepped darker-brass top and bottom armour collars (gives bold classic antique-padlock silhouette).
    add_bevel_box(
        body,
        (-bw - 0.003, bh - 0.011, -bd - 0.0025),
        (bw + 0.003, bh + 0.002, bd + 0.0025),
        "brass-dark",
        chamfer=0.003,
        place=pp,
    )
    add_bevel_box(
        body,
        (-bw - 0.003, -bh - 0.002, -bd - 0.0025),
        (bw + 0.003, -bh + 0.011, bd + 0.0025),
        "brass-dark",
        chamfer=0.003,
        place=pp,
    )

    # Raised bright-brass front nameplate face panel.
    pw, ph = bw - 0.009, bh - 0.014
    add_bevel_box(body, (-pw, -ph, bd - 0.002), (pw, ph, bd + 0.0035), "brass-bright", chamfer=0.0025, place=pp)

    # Four chunky faceted corner rivets on the front plate.
    for sx in (-1, 1):
        for sy in (-1, 1):
            rx, ry = sx * (pw - 0.0065), sy * (ph - 0.0065)
            box(body, (rx - 0.0035, ry - 0.0035, bd + 0.0025), (rx + 0.0035, ry + 0.0035, bd + 0.0065), "brass-dark", place=pp)

    # Raised keyhole escutcheon backing + unmistakable dark keyhole (circle + tapered slot).
    # Escutcheon shield plate (brass-dark) centered on front face.
    zf = bd + 0.0035
    add_bevel_box(body, (-0.015, -0.022, zf - 0.001), (0.015, 0.021, zf + 0.0035), "brass-dark", chamfer=0.003, place=pp)

    # Dark circular upper keyhole bore (octagonal extruded prism proud of escutcheon).
    zk0, zk1 = zf + 0.0028, zf + 0.0055
    kr = 0.0085
    ky = 0.0065
    bore_back = [(kr * math.cos(2 * math.pi * k / 8), ky + kr * math.sin(2 * math.pi * k / 8), zk0) for k in range(8)]
    bore_front = [(kr * math.cos(2 * math.pi * k / 8), ky + kr * math.sin(2 * math.pi * k / 8), zk1) for k in range(8)]
    add_loft(body, [bore_back, bore_front], "keyhole", cap_start=False, cap_end=True, place=pp)

    # Tapered lower keyhole bit slot (trapezoid wider at bottom, classic cartoon padlock keyhole!).
    slot_back = [(-0.0040, ky - 0.002, zk0), (0.0040, ky - 0.002, zk0), (0.0068, -0.0175, zk0), (-0.0068, -0.0175, zk0)]
    slot_front = [(-0.0040, ky - 0.002, zk1), (0.0040, ky - 0.002, zk1), (0.0068, -0.0175, zk1), (-0.0068, -0.0175, zk1)]
    add_loft(body, [slot_back, slot_front], "keyhole", cap_start=False, cap_end=True, place=pp)

    # Twin shackle shoulder bushings seated on the top collar.
    sh_x = 0.025
    for sx in (-1, 1):
        box(
            body,
            (sx * sh_x - 0.011, bh + 0.001, -0.011),
            (sx * sh_x + 0.011, bh + 0.009, 0.011),
            "brass-dark",
            place=pp,
        )

    # Heavy curved hardened-steel U-shackle arch rising cleanly above the body.
    sh_y0 = bh + 0.004
    sh_y_straight = bh + 0.030
    sh_r = sh_x
    shackle_pts: list[Point] = [(-sh_x, sh_y0, 0.0), (-sh_x, sh_y_straight, 0.0)]
    arch_steps = 7
    for k in range(1, arch_steps):
        ang = math.pi * (1.0 - k / arch_steps)  # pi -> 0
        shackle_pts.append((sh_r * math.cos(ang), sh_y_straight + sh_r * math.sin(ang), 0.0))
    shackle_pts.extend([(sh_x, sh_y_straight, 0.0), (sh_x, sh_y0, 0.0)])
    add_curved_bar(body, shackle_pts, radius=0.0085, part="steel", sides=6, place=pp)

    # Return anchor points inside the shackle eye in shelf-relative coordinates.
    eye_left = Vector(pad_local((-0.012, bh + 0.032, -0.004)))
    eye_right = Vector(pad_local((0.012, bh + 0.032, -0.004)))
    eye_tether = Vector(pad_local((-0.021, bh + 0.031, 0.001)))
    return eye_left, eye_right, eye_tether


def build_shelf_anchor(body: Body, to_shelf: Place) -> Vector:
    """Heavy forged iron mounting plate & arched U-staple bolted into the pantry shelf just left
    of the cheese platter ('Chained to the shelf'). Returns the staple eye centre in shelf coords."""
    anchor_local = placed(turn=(0.0, 14.0, 0.0), move=(-0.158, 0.0, 0.078))

    def ap(pt: Point) -> Point:
        return to_shelf(anchor_local(pt))

    # Chamfered iron mounting plate sitting flat on y = 0.
    add_bevel_box(body, (-0.026, 0.0, -0.020), (0.026, 0.009, 0.020), "iron-dark", chamfer=0.0025, place=ap)

    # Two chunky steel hex bolts pinning the plate into the wooden shelf.
    for sx in (-0.017, 0.017):
        box(body, (sx - 0.0045, 0.008, -0.0045), (sx + 0.0045, 0.0145, 0.0045), "steel", place=ap)

    # Forged iron U-staple arch rising out of the plate.
    st_r = 0.010
    st_pts: list[Point] = [(0.0, 0.006, -st_r), (0.0, 0.020, -st_r)]
    for k in range(1, 5):
        ang = math.pi * (1.0 - k / 5)
        st_pts.append((0.0, 0.020 + st_r * math.sin(ang), -st_r * math.cos(ang)))
    st_pts.extend([(0.0, 0.020, st_r), (0.0, 0.006, st_r)])
    add_curved_bar(body, st_pts, radius=0.0042, part="iron", sides=5, place=ap)

    return Vector(anchor_local((0.0, 0.022, 0.0)))


def build_chains(
    body: Body,
    to_shelf: Place,
    eye_left: Vector,
    eye_right: Vector,
    eye_tether: Vector,
    staple_eye: Vector,
) -> None:
    """Two heavy criss-crossed iron chain wraps hugging the glass cloche snugly and meeting in the
    padlock's shackle, plus a taut tether linking the shackle down to the bolted shelf staple."""
    az_pad = math.atan2((eye_left.x + eye_right.x) * 0.5, (eye_left.z + eye_right.z) * 0.5)
    clearance = 0.0086

    def ring_point(az: float, y: float, extra_r: float = 0.0) -> Vector:
        r = _cloche_r(y) + clearance + extra_r
        return Vector((r * math.sin(az), y, r * math.cos(az)))

    # 1. Upper diagonal wrap: leaves right side of shackle, climbs snugly across the upper-right
    #    bell shoulder (y up to 0.228), loops around the back, descends left flank into shackle.
    wrap1: list[Vector] = [eye_right]
    n1 = 24
    for i in range(1, n1):
        t = i / n1
        az = az_pad + 2.0 * math.pi * t
        y = 0.130 + 0.098 * math.sin(math.pi * t) ** 0.85
        # Smoothly blend from the shackle's slightly prouder Z back onto the tight bell circumference.
        blend_end = max(0.0, 1.0 - min(t, 1.0 - t) / 0.10)
        extra = 0.012 * (blend_end ** 2)
        wrap1.append(ring_point(az, y, extra_r=extra))
    wrap1.append(eye_left)
    add_chain_run(body, wrap1, count=14, closed=False, half_wid=0.0094, wire_r=0.0043, phase=0, place=to_shelf)

    # 2. Lower counter-diagonal wrap: sweeps lower across the front-right belly (y ~ 0.094, safely
    #    above the RESERVED tag top at y = 0.049), climbs gently around the back-left (y ~ 0.168),
    #    forming a bold X-cross around the glass bell before returning into the padlock shackle.
    wrap2: list[Vector] = [eye_right + Vector((0.004, -0.006, 0.002))]
    n2 = 24
    for i in range(1, n2):
        t = i / n2
        az = az_pad + 2.0 * math.pi * t
        y = 0.124 - 0.032 * math.sin(2.0 * math.pi * t) + 0.010 * (1.0 - math.cos(2.0 * math.pi * t)) * 0.5
        blend_end = max(0.0, 1.0 - min(t, 1.0 - t) / 0.10)
        extra = 0.012 * (blend_end ** 2)
        wrap2.append(ring_point(az, y, extra_r=extra))
    wrap2.append(eye_left + Vector((-0.004, -0.006, 0.002)))
    add_chain_run(body, wrap2, count=13, closed=False, half_wid=0.0094, wire_r=0.0043, phase=1, place=to_shelf)

    # 3. Shelf anchor tether: 4 chunky iron links chaining the padlock shackle taut down-left
    #    into the bolted iron shelf staple!
    tether_mid1 = eye_tether.lerp(staple_eye, 0.35) + Vector((-0.006, -0.006, 0.004))
    tether_mid2 = eye_tether.lerp(staple_eye, 0.70) + Vector((-0.003, -0.005, 0.002))
    tether_path = [eye_tether, tether_mid1, tether_mid2, staple_eye]
    add_chain_run(body, tether_path, count=4, closed=False, half_wid=0.0094, wire_r=0.0042, phase=0, place=to_shelf)


def build() -> bpy.types.Object:
    mats = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    body = Body(mats)
    to_shelf = placed(turn=(0.0, 0.0, 0.0), move=(0.0, SHELF_Y, 0.0))

    eye_left, eye_right, eye_tether = build_padlock(body, to_shelf)
    staple_eye = build_shelf_anchor(body, to_shelf)
    build_chains(body, to_shelf, eye_left, eye_right, eye_tether, staple_eye)

    return body.finish("cheese-chain")


def main() -> None:
    args = arguments("Build the iron chain and oversized brass padlock prop (object/cheese-chain).")
    empty_scene()
    obj = build()
    anchor("anchor_grip", (0.0, SHELF_Y + 0.015, 0.0))

    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"cheese-chain: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, render, stage, toon

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()

        # Wooden pantry shelf stand at y = SHELF_Y for clean turnaround shadows.
        mesh = bpy.data.meshes.new("shelf-preview")
        h = 0.7
        mesh.from_pydata(
            [(-h, -h, SHELF_Y), (h, -h, SHELF_Y), (h, h, SHELF_Y), (-h, h, SHELF_Y)],
            [],
            [(0, 1, 2, 3)],
        )
        smat = material("shelf-preview", "#AC7A48")
        toon(smat)
        mesh.materials.append(smat)
        shelf_obj = bpy.data.objects.new("shelf-preview", mesh)
        bpy.context.scene.collection.objects.link(shelf_obj)

        centre = blender((-0.02, SHELF_Y + 0.145, 0.02))
        cam = camera("turnaround", centre + blender((0.0, 0.08, 1.5)), centre, ortho=0.46)
        for view, deg in (("front", 0), ("three-quarter", -34), ("side", -90), ("back", 180)):
            obj.rotation_euler = (0.0, 0.0, math.radians(deg))
            render(os.path.join(folder, f"turnaround-{view}.png"), cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)

        # Helper to import a glb and place its root nodes at (x, z) in metres (glTF axes).
        def import_at(glb_path: str, pos: tuple[float, float] | None = None) -> list[bpy.types.Object]:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=glb_path)
            added = list(set(bpy.data.objects) - before)
            for mat in bpy.data.materials:
                if mat.node_tree and any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                    toon(mat)
            for imported in added:
                if imported.type == "MESH" and imported.data.materials:
                    if all(
                        getattr(m, "surface_render_method", None) == "BLENDED"
                        for m in imported.data.materials
                        if m
                    ):
                        imported.visible_shadow = False
            if pos is not None:
                x, z = pos
                for imported in added:
                    if imported.parent is None:
                        imported.location = Vector((x, -z, 0.0))
            return added

        # Combined turntable close-up with cheese-bell at the exact same origin (0, 0)!
        bell_glb = os.path.join(REPO, "frontend/public/models/objects/cheese-bell.glb")
        bell_objs: list[bpy.types.Object] = []
        if os.path.exists(bell_glb):
            bell_objs = import_at(bell_glb, (0.0, 0.0))
            bell_centre = blender((-0.02, SHELF_Y + 0.175, 0.01))
            combo_cam = camera("combo-front", bell_centre + blender((-0.26, 0.34, 1.35)), bell_centre, ortho=0.46)
            render(os.path.join(folder, "closeup-combined.png"), combo_cam, 640, 640)

        shelf_obj.hide_render = True

        # Full kitchen scene + exact in-game focus("cheese-bell") zoom from kitchen cam_main!
        pantry_glb = os.path.join(REPO, "frontend/public/models/objects/pantry.glb")
        butter_glb = os.path.join(REPO, "frontend/public/models/objects/butter-dish.glb")
        kitchen_glb = os.path.join(REPO, "frontend/public/models/scenes/kitchen.glb")
        if all(os.path.exists(p) for p in (pantry_glb, butter_glb, kitchen_glb, bell_glb)):
            # Real kitchen.json coordinates!
            # pantry: (3.90, -2.59), butter-dish: (3.45, -2.54), cheese-bell & cheese-chain: (4.35, -2.54)
            import_at(pantry_glb, (3.90, -2.59))
            import_at(butter_glb, (3.45, -2.54))
            kitchen_objs = import_at(kitchen_glb)

            bell_pos = Vector((4.35, 2.54, 0.0))
            obj.location = bell_pos
            for imported in bell_objs:
                if imported.parent is None:
                    imported.location = bell_pos
            bpy.context.view_layer.update()

            cam_main = next(o for o in kitchen_objs if o.type == "CAMERA")
            render(os.path.join(folder, "scene-kitchen.png"), cam_main, 1024, 512)

            # Exact in-game zoom: replicates frontend/src/presentation/three3d/room.ts focus("cheese-bell")!
            bell_corners = [
                o.matrix_world @ v.co
                for o in bell_objs
                if o.type == "MESH"
                for v in o.data.vertices
            ]
            bmin = Vector(tuple(min(c[i] for c in bell_corners) for i in range(3)))
            bmax = Vector(tuple(max(c[i] for c in bell_corners) for i in range(3)))
            bcentre = (bmin + bmax) * 0.5
            bsize = bmax - bmin  # Blender axes: x=glTF x, y=-glTF z, z=glTF y
            eye = cam_main.matrix_world.translation.copy()
            towards = bcentre - eye
            far = towards.length
            towards.normalize()
            cam_main.data.sensor_fit = "VERTICAL"
            yfov = cam_main.data.angle_y
            half = yfov / 2.0
            reach = max(bsize.z, bsize.x / 2.0, bsize.y / 2.0) / 0.8 / 2.0
            dist = min(far, reach / math.tan(half))
            zoom_pos = bcentre - towards * dist

            zoom_cam = camera("zoom-bell", zoom_pos, bcentre)
            zoom_cam.data.sensor_fit = "VERTICAL"
            zoom_cam.data.angle_y = yfov
            zoom_cam.data.clip_start = 0.05
            render(os.path.join(folder, "closeup-kitchen-zoom.png"), zoom_cam, 1024, 512)


if __name__ == "__main__":
    main()
