"""Gordon's larder pantry cupboard, object/pantry (#647) and object/pantry-closed (#687): a tall
Victorian wooden larder cupboard (~1.98 m tall, ~1.24 m wide) standing at (3.9, -2.59) in the
kitchen, against the bare wall past the dish rack (kitchen.py PANTRY_X), clear of Gordon's
rounds between the stove and the hatch.

By default builds the open variant (`object/pantry`) with both fielded doors swung wide open,
stocked with plump flour sacks and onions on the bottom shelf, colourful tins and onions on the
middle shelf, and tins/jars on the top shelf, leaving clear spots for object/butter-dish
(y = 0.90 m, x = -0.45 m) and object/cheese-bell (y = 1.60 m, x = +0.45 m).

With `--closed`, builds the closed default variant (`object/pantry-closed`): the same carcass,
plinth and stepped crown cornice with both fielded doors shut flush on the front face, turned
brass knobs meeting in the middle, and no interior shelf stock. Same origin, footprint and
placement so the two models swap cleanly in place.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/pantry.py -- \\
        --out frontend/public/models/objects/pantry.glb \\
        [--previews docs/screenshots/blender/pantry]

    blender -b --factory-startup --python art/blender/pantry.py -- \\
        --closed \\
        --out frontend/public/models/objects/pantry-closed.glb \\
        [--previews docs/screenshots/blender/pantry-closed]
"""

import argparse
import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, blender
from lib.export import empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, same

# STYLE.md indie dusk palette + kitchen.py's pub wood, brass, sack, onion and tin tones.
COLOURS = {
    "wood-dark": "#33251D",
    "wood-back": "#543A28",
    "wood-mid": "#6E4628",
    "wood-warm": "#8A5A34",
    "shelf": "#AC7A48",
    "brass": "#C9A86A",
    "brass-dark": "#8F703E",
    "sack": "#C4AE8A",
    "sack-mark": "#8C5438",
    "twine": "#7A5230",
    "onion": "#E3C58A",
    "onion-skin": "#C99A54",
    "onion-sprout": "#4E7A4A",
    "tin-red": "#C8483B",
    "tin-teal": "#5FA39A",
    "tin-gold": "#D9A452",
    "tin-violet": "#8A7FA8",
    "cream": "#E8E0CE",
    "lid": "#9E9BA8",
    "crate": "#7D5430",
}

# Carcass geometry in metres (glTF axes: +Y up, +Z front).
HALF_W = 0.62       # outer width = 1.24 m (inner x = -0.585 .. +0.585)
WALL_T = 0.035      # side panel thickness
Z_BACK = -0.24      # back face
Z_FRONT = 0.20      # front face of carcass & shelf edges (depth = 0.44 m)
BOT_Y = 0.12        # bottom shelf top surface
MID_Y = 0.90        # middle shelf top surface (butter-dish sits at x = -0.45, z = +0.05)
TOP_Y = 1.60        # top shelf top surface (cheese-bell sits at x = +0.45, z = +0.05)
ROOF_Y = 1.97       # underside of roof (gives 0.37 m headroom for 0.35 m cheese bell)
CORNICE_TOP = 2.02  # stepped crown cornice top


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    place: Place = same,
) -> None:
    """Lofts flat-shaded quads through equal-length point rings, with clean end caps."""
    bm = body.bm
    slot = _slot(body, part)
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(place(p))) for p in ring] for ring in rings]
    faces = []
    for r0, r1 in zip(v_rings, v_rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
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
    chamfer: float = 0.008,
    place: Place = same,
) -> None:
    """Chamfered 8-corner prism (clean flat facets catching the toon ramp, low tri count)."""
    x0, y0, z0 = low
    x1, y1, z1 = high
    c = min(chamfer, (x1 - x0) * 0.25, (y1 - y0) * 0.25, (z1 - z0) * 0.25)
    if c <= 1e-5:
        box(body, low, high, part, place=place)
        return
    r0 = [(x0 + c, y0, z0 + c), (x1 - c, y0, z0 + c), (x1 - c, y0, z1 - c), (x0 + c, y0, z1 - c)]
    r1 = [(x0, y0 + c, z0), (x1, y0 + c, z0), (x1, y0 + c, z1), (x0, y0 + c, z1)]
    r2 = [(x0, y1 - c, z0), (x1, y1 - c, z0), (x1, y1 - c, z1), (x0, y1 - c, z1)]
    r3 = [(x0 + c, y1, z0 + c), (x1 - c, y1, z0 + c), (x1 - c, y1, z1 - c), (x0 + c, y1, z1 - c)]
    add_loft(body, [r0, r1, r2, r3], part, place=place)


def add_lathe_bands(
    body: Body,
    cx: float,
    cz: float,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 8,
    scale_z: float = 1.0,
    place: Place = same,
) -> None:
    """Flat-shaded surface of revolution where each segment `(y, r, part)` takes the material
    `part` of its starting ring — builds multi-material tins, jars and sacks in one clean shell."""
    bm = body.bm
    rings = []
    for y, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender(place((cx, y, cz))))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender(
                            place(
                                (
                                    cx + r * math.sin(2 * math.pi * k / sides),
                                    y,
                                    cz + r * scale_z * math.cos(2 * math.pi * k / sides),
                                )
                            )
                        )
                    )
                    for k in range(sides)
                ]
            )
    faces = []
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        slot = _slot(body, profile[idx][2])
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def build_carcass(body: Body, *, include_interior: bool = True) -> None:
    """Tall wooden larder carcass: plinth with stub feet, back panel, side walls with front trim
    stiles, and stepped crown cornice. Interior beadboard ribs and shelves are included for the
    open pantry; the closed variant replaces them with a dark seam-backing slab behind the shut
    doors."""
    # 1. Recessed dark skirting plinth & front stub feet resting squarely on y = 0.
    box(body, (-HALF_W + 0.02, 0.0, Z_BACK + 0.02), (HALF_W - 0.02, 0.09, Z_FRONT - 0.025), "wood-dark")
    for sx in (-1, 1):
        fx0 = sx * (HALF_W - 0.05) - 0.04
        box(body, (fx0, 0.0, Z_FRONT - 0.055), (fx0 + 0.08, 0.10, Z_FRONT + 0.005), "wood-dark")
    box(body, (-HALF_W - 0.015, 0.085, Z_BACK), (HALF_W + 0.015, BOT_Y, Z_FRONT + 0.018), "wood-mid")

    # 2. Back panel (+ vertical beadboard plank battens inside when open).
    box(body, (-HALF_W, 0.09, Z_BACK), (HALF_W, ROOF_Y, Z_BACK + 0.025), "wood-back")
    if include_interior:
        for k in (-2, -1, 0, 1, 2):
            bx = k * 0.21
            box(body, (bx - 0.006, BOT_Y, Z_BACK + 0.024), (bx + 0.006, ROOF_Y, Z_BACK + 0.031), "wood-dark")

    # 3. Left and right side walls (with decorative front trim stiles).
    for sx in (-1, 1):
        x0 = -HALF_W if sx < 0 else HALF_W - WALL_T
        box(body, (x0, 0.09, Z_BACK), (x0 + WALL_T, ROOF_Y, Z_FRONT), "wood-warm")
        fx0 = -HALF_W if sx < 0 else HALF_W - 0.048
        box(body, (fx0, 0.09, Z_FRONT - 0.012), (fx0 + 0.048, ROOF_Y, Z_FRONT + 0.012), "wood-mid")

    # 4. Three shelves when open, or a dark shadow-seam backing slab behind the closed doors.
    inner_x = HALF_W - WALL_T
    if include_interior:
        for sy in (BOT_Y, MID_Y, TOP_Y):
            box(body, (-inner_x, sy - 0.032, Z_BACK + 0.025), (inner_x, sy, Z_FRONT - 0.005), "shelf")
            box(body, (-inner_x, sy - 0.040, Z_FRONT - 0.018), (inner_x, sy + 0.001, Z_FRONT + 0.008), "wood-mid")
    else:
        box(body, (-inner_x, BOT_Y, Z_FRONT - 0.024), (inner_x, ROOF_Y, Z_FRONT - 0.010), "wood-dark")

    # 5. Roof slab and stepped Victorian crown cornice (y = 1.97 .. 2.02 m).
    box(body, (-HALF_W - 0.01, ROOF_Y, Z_BACK - 0.005), (HALF_W + 0.01, ROOF_Y + 0.026, Z_FRONT + 0.018), "wood-mid")
    add_bevel_box(
        body,
        (-HALF_W - 0.045, ROOF_Y + 0.022, Z_BACK - 0.015),
        (HALF_W + 0.045, CORNICE_TOP, Z_FRONT + 0.045),
        "wood-dark",
        chamfer=0.010,
    )


def build_open_door(body: Body, side: int, open_deg: float) -> None:
    """One tall Victorian fielded cupboard door hinged at the front corner (`side` = -1 left, +1 right),
    swung wide open by `open_deg` degrees outward from the closed position."""
    door_w = 0.56
    door_t = 0.030
    y0, y1 = 0.115, ROOF_Y - 0.015
    hinge_x = side * (HALF_W - 0.005)
    hinge_z = Z_FRONT + 0.010

    yaw = -open_deg if side < 0 else open_deg
    rot = placed(turn=(0.0, yaw, 0.0), move=(hinge_x, 0.0, hinge_z))

    def dplace(p: Point) -> Point:
        u, y, w = p
        return rot((-side * u, y, w))

    # Door outer frame: stiles, top/mid/bottom rails.
    frame_w = 0.072
    mid_y0, mid_y1 = 0.88, 0.96
    box(body, (0.0, y0, -door_t / 2), (frame_w, y1, door_t / 2), "wood-warm", place=dplace)
    box(body, (door_w - frame_w, y0, -door_t / 2), (door_w, y1, door_t / 2), "wood-warm", place=dplace)
    box(body, (frame_w, y0, -door_t / 2), (door_w - frame_w, y0 + frame_w, door_t / 2), "wood-warm", place=dplace)
    box(body, (frame_w, mid_y0, -door_t / 2), (door_w - frame_w, mid_y1, door_t / 2), "wood-warm", place=dplace)
    box(body, (frame_w, y1 - frame_w, -door_t / 2), (door_w - frame_w, y1, door_t / 2), "wood-warm", place=dplace)

    # Recessed fielded panels (lower & upper) with raised bevelled centres visible on both sides.
    for py0, py1 in ((y0 + frame_w, mid_y0), (mid_y1, y1 - frame_w)):
        box(body, (frame_w, py0, -0.007), (door_w - frame_w, py1, 0.007), "wood-dark", place=dplace)
        pad = 0.028
        box(body, (frame_w + pad, py0 + pad, -0.013), (door_w - frame_w - pad, py1 - pad, 0.013), "wood-mid", place=dplace)

    # Three brass butt hinges along the hinge edge.
    for hy in (0.30, 1.04, 1.76):
        box(body, (-0.012, hy - 0.036, -0.012), (0.016, hy + 0.036, 0.020), "brass-dark", place=dplace)

    # Turned brass door knob on the latch stile (both sides).
    kx = door_w - 0.038
    ky = 0.92
    box(body, (kx - 0.018, ky - 0.022, -0.020), (kx + 0.018, ky + 0.022, 0.020), "brass-dark", place=dplace)
    for sz in (-1, 1):
        box(body, (kx - 0.015, ky - 0.015, sz * 0.020), (kx + 0.015, ky + 0.015, sz * 0.050), "brass", place=dplace)

    # Inner spice-rack ledge with solid end brackets connecting cleanly to the door stiles.
    rx0, rx1 = frame_w + 0.005, door_w - frame_w - 0.005
    box(body, (rx0, 0.62, -0.068), (rx1, 0.642, -0.012), "shelf", place=dplace)
    box(body, (rx0, 0.695, -0.068), (rx1, 0.715, -0.052), "brass-dark", place=dplace)
    for ex in (rx0, rx1 - 0.018):
        box(body, (ex, 0.62, -0.068), (ex + 0.018, 0.720, -0.012), "wood-mid", place=dplace)


def add_z_lathe(
    body: Body,
    cx: float,
    cy: float,
    profile: Sequence[tuple[float, float, str]],
    sides: int = 8,
    place: Place = same,
) -> None:
    """Flat-shaded surface of revolution along the +Z axis — builds turned brass knobs & stems."""
    bm = body.bm
    rings = []
    for z, r, _ in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new(blender(place((cx, cy, z))))])
        else:
            rings.append(
                [
                    bm.verts.new(
                        blender(
                            place(
                                (
                                    cx + r * math.cos(2 * math.pi * k / sides),
                                    cy + r * math.sin(2 * math.pi * k / sides),
                                    z,
                                )
                            )
                        )
                    )
                    for k in range(sides)
                ]
            )
    faces = []
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        slot = _slot(body, profile[idx][2])
        for k in range(sides):
            j = (k + 1) % sides
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def build_closed_door(body: Body, side: int) -> None:
    """One tall Victorian fielded cupboard door shut flush (`open_deg = 0`) inside the carcass's
    front trim stiles (`side` = -1 left, +1 right), meeting the opposite door across a crisp
    10 mm central shadow seam with turned brass knobs meeting in the middle."""
    door_w = 0.564
    door_t = 0.026
    y0, y1 = BOT_Y + 0.004, ROOF_Y - 0.006
    hinge_x = side * 0.569
    hinge_z = Z_FRONT + 0.003  # door front at Z_FRONT + 0.016 = 0.216, flush behind plinth/roof 0.218

    rot = placed(turn=(0.0, 0.0, 0.0), move=(hinge_x, 0.0, hinge_z))

    def dplace(p: Point) -> Point:
        u, y, w = p
        return rot((-side * u, y, w))

    # Door outer frame: stiles, bottom / middle / top rails.
    frame_w = 0.072
    mid_y0, mid_y1 = 0.88, 0.96
    z_front = door_t / 2
    box(body, (0.0, y0, -z_front), (frame_w, y1, z_front), "wood-warm", place=dplace)
    box(body, (door_w - frame_w, y0, -z_front), (door_w, y1, z_front), "wood-warm", place=dplace)
    box(body, (frame_w, y0, -z_front), (door_w - frame_w, y0 + frame_w, z_front), "wood-warm", place=dplace)
    box(body, (frame_w, mid_y0, -z_front), (door_w - frame_w, mid_y1, z_front), "wood-warm", place=dplace)
    box(body, (frame_w, y1 - frame_w, -z_front), (door_w - frame_w, y1, z_front), "wood-warm", place=dplace)

    # Recessed dark shadow grooves and bevelled raised fielded panels (lower & upper).
    z_recess = z_front - 0.009
    for py0, py1 in ((y0 + frame_w, mid_y0), (mid_y1, y1 - frame_w)):
        box(body, (frame_w, py0, -z_front + 0.004), (door_w - frame_w, py1, z_recess), "wood-dark", place=dplace)
        pad0 = 0.022
        pad1 = 0.044
        r_base = [
            (frame_w + pad0, py0 + pad0, z_recess),
            (door_w - frame_w - pad0, py0 + pad0, z_recess),
            (door_w - frame_w - pad0, py1 - pad0, z_recess),
            (frame_w + pad0, py1 - pad0, z_recess),
        ]
        r_face = [
            (frame_w + pad1, py0 + pad1, z_front + 0.001),
            (door_w - frame_w - pad1, py0 + pad1, z_front + 0.001),
            (door_w - frame_w - pad1, py1 - pad1, z_front + 0.001),
            (frame_w + pad1, py1 - pad1, z_front + 0.001),
        ]
        add_loft(body, [r_base, r_face], "wood-mid", cap_start=True, cap_end=True, place=dplace)

    # Three brass butt hinges along the outer hinge edge.
    for hy in (0.30, 1.04, 1.76):
        box(body, (-0.008, hy - 0.036, z_front - 0.010), (0.012, hy + 0.036, z_front + 0.005), "brass-dark", place=dplace)
        box(body, (-0.006, hy - 0.036, z_front + 0.002), (0.004, hy + 0.036, z_front + 0.010), "brass", place=dplace)

    # Turned brass door knob with bevelled escutcheon plate on the inner latch stile (meeting in the middle).
    kx = door_w - 0.038
    ky = 0.92
    add_bevel_box(
        body,
        (kx - 0.017, ky - 0.034, z_front - 0.002),
        (kx + 0.017, ky + 0.034, z_front + 0.009),
        "brass-dark",
        chamfer=0.003,
        place=dplace,
    )
    add_z_lathe(
        body,
        kx,
        ky,
        [
            (z_front + 0.008, 0.0, "brass-dark"),
            (z_front + 0.008, 0.011, "brass-dark"),
            (z_front + 0.012, 0.008, "brass-dark"),
            (z_front + 0.022, 0.008, "brass"),
            (z_front + 0.028, 0.023, "brass"),
            (z_front + 0.038, 0.022, "brass"),
            (z_front + 0.044, 0.012, "brass"),
            (z_front + 0.046, 0.0, "brass"),
        ],
        sides=8,
        place=dplace,
    )


def add_flour_sack(body: Body, cx: float, y0: float, cz: float, rx: float, h: float, rz: float, yaw: float = 0.0) -> None:
    """Plump tied burlap flour sack with printed band, twine collar and flared top ruffle."""
    pl = placed(turn=(0.0, yaw, 0.0), move=(cx, y0, cz))
    profile = [
        (0.00, rx * 0.80, "sack"),
        (h * 0.16, rx * 0.98, "sack"),
        (h * 0.34, rx * 1.02, "sack-mark"),
        (h * 0.52, rx * 0.98, "sack"),
        (h * 0.74, rx * 0.78, "sack"),
        (h * 0.83, rx * 0.30, "twine"),
        (h * 0.90, rx * 0.25, "sack"),
        (h * 1.00, rx * 0.44, "sack"),
        (h * 0.96, 0.0, "sack"),
    ]
    add_lathe_bands(body, 0.0, 0.0, profile, sides=8, scale_z=rz / rx, place=pl)


def add_onion(body: Body, cx: float, y0: float, cz: float, r: float, skin: str = "onion") -> None:
    """Plump faceted kitchen onion bulb with papery tip and small green sprout."""
    profile = [
        (y0, r * 0.52, skin),
        (y0 + r * 0.58, r * 1.02, skin),
        (y0 + r * 1.20, r * 0.80, skin),
        (y0 + r * 1.58, r * 0.22, "onion-sprout"),
        (y0 + r * 2.10, 0.0, "onion-sprout"),
    ]
    add_lathe_bands(body, cx, cz, profile, sides=6)


def add_tin(body: Body, cx: float, y0: float, cz: float, col: str, r: float = 0.048, h: float = 0.135) -> None:
    """Cylindrical pantry tin with label band and steel lid in one lean shell."""
    profile = [
        (y0, r, col),
        (y0 + h * 0.22, r, "cream"),
        (y0 + h * 0.76, r, col),
        (y0 + h - 0.006, r + 0.002, "lid"),
        (y0 + h + 0.004, r + 0.002, "lid"),
        (y0 + h + 0.004, 0.0, "lid"),
    ]
    add_lathe_bands(body, cx, cz, profile, sides=6)


def add_jar(body: Body, cx: float, y0: float, cz: float, col: str, r: float = 0.052, h: float = 0.185) -> None:
    """Preserving jar with cream label band, tapered shoulder, and brass screw lid."""
    profile = [
        (y0, r * 0.92, col),
        (y0 + h * 0.25, r, "cream"),
        (y0 + h * 0.58, r, col),
        (y0 + h * 0.80, r, col),
        (y0 + h * 0.90, r * 0.76, "brass"),
        (y0 + h, r * 0.78, "brass"),
        (y0 + h, 0.0, "brass"),
    ]
    add_lathe_bands(body, cx, cz, profile, sides=6)


def populate_shelves(body: Body) -> None:
    """Stocks the pantry with flour sacks, onions, tins and jars while keeping two clear spots:
    - middle shelf LEFT (x = -0.58 .. -0.22, y = 0.90) for object/butter-dish (-0.45, 0.90, +0.05)
    - top shelf RIGHT   (x = +0.20 .. +0.58, y = 1.60) for object/cheese-bell (+0.45, 1.60, +0.05)
    """
    # --- Bottom shelf (y = BOT_Y = 0.12 m): two plump flour sacks + slatted onion crate ---
    add_flour_sack(body, -0.37, BOT_Y, -0.02, rx=0.175, h=0.52, rz=0.145, yaw=8.0)
    add_flour_sack(body, -0.03, BOT_Y, -0.04, rx=0.155, h=0.44, rz=0.135, yaw=-12.0)

    # Low slatted wooden onion crate on bottom right (x = +0.17 .. +0.55).
    cx0, cx1 = 0.17, 0.55
    cz0, cz1 = -0.17, 0.14
    box(body, (cx0, BOT_Y, cz0), (cx1, BOT_Y + 0.025, cz1), "crate")
    for sy in (BOT_Y + 0.03, BOT_Y + 0.10):
        box(body, (cx0, sy, cz1 - 0.022), (cx1, sy + 0.05, cz1), "crate")
        box(body, (cx0, sy, cz0), (cx1, sy + 0.05, cz0 + 0.022), "crate")
    for sx in (cx0, cx1 - 0.024):
        box(body, (sx, BOT_Y + 0.02, cz0), (sx + 0.024, BOT_Y + 0.16, cz1), "wood-mid")
    # Mound of four plump golden & amber onions brimming out over the crate rim.
    for ox, oy, oz, r, skin in (
        (0.25, BOT_Y + 0.055, -0.04, 0.072, "onion"),
        (0.39, BOT_Y + 0.060, -0.03, 0.075, "onion-skin"),
        (0.49, BOT_Y + 0.055, 0.02, 0.066, "onion"),
        (0.33, BOT_Y + 0.115, 0.04, 0.068, "onion"),
    ):
        add_onion(body, ox, oy, oz, r, skin)

    # --- Middle shelf (y = MID_Y = 0.90 m): LEFT clear for butter-dish; tins & onions on center/right ---
    add_tin(body, -0.05, MID_Y, -0.07, "tin-red", r=0.050, h=0.145)
    add_tin(body, 0.07, MID_Y, -0.05, "tin-teal", r=0.048, h=0.135)
    add_tin(body, 0.01, MID_Y + 0.145, -0.06, "tin-gold", r=0.046, h=0.125)
    add_tin(body, 0.19, MID_Y, -0.08, "tin-violet", r=0.052, h=0.155)
    add_jar(body, 0.46, MID_Y, -0.07, "onion", r=0.055, h=0.20)
    add_onion(body, 0.27, MID_Y, 0.06, 0.054, "onion")
    add_onion(body, 0.38, MID_Y, 0.07, 0.048, "onion-skin")

    # --- Top shelf (y = TOP_Y = 1.60 m): tins & jars on LEFT; RIGHT clear for cheese-bell ---
    add_jar(body, -0.47, TOP_Y, -0.05, "tin-teal", r=0.054, h=0.21)
    add_tin(body, -0.32, TOP_Y, -0.06, "tin-red", r=0.050, h=0.14)
    add_tin(body, -0.20, TOP_Y, -0.04, "tin-gold", r=0.048, h=0.135)
    add_tin(body, -0.26, TOP_Y + 0.14, -0.05, "tin-teal", r=0.045, h=0.12)
    add_jar(body, -0.05, TOP_Y, -0.07, "onion-skin", r=0.052, h=0.19)
    add_tin(body, 0.08, TOP_Y, -0.02, "tin-violet", r=0.046, h=0.125)


def build(*, closed: bool = False) -> bpy.types.Object:
    mats = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    body = Body(mats)
    build_carcass(body, include_interior=not closed)
    if closed:
        build_closed_door(body, side=-1)
        build_closed_door(body, side=1)
        return body.finish("pantry-closed")
    # Doors swung wide open (142 deg left, 146 deg right): frames the pantry invitingly from cam_main
    # without occluding either the bar door on the left or the stove/cheese-bell on the right.
    build_open_door(body, side=-1, open_deg=142.0)
    build_open_door(body, side=1, open_deg=146.0)
    populate_shelves(body)
    return body.finish("pantry")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=f"blender -b --factory-startup --python {sys.argv[sys.argv.index('--python') + 1]} --",
        description="Build Gordon's wooden larder pantry cupboard (object/pantry or --closed object/pantry-closed).",
    )
    parser.add_argument("--out", required=True, help="the glb to write")
    parser.add_argument("--previews", help="a folder to render the preview images into")
    parser.add_argument(
        "--closed",
        action="store_true",
        help="build the closed default variant (doors shut flush, no interior stock)",
    )
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    empty_scene()
    obj = build(closed=args.closed)
    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    label = "pantry-closed" if args.closed else "pantry"
    print(f"{label}: {tri_count} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, in_room, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground(size=6.0)
        turnaround(obj, folder, 2.2)
        floor.hide_render = True
        in_room([(obj, (-2.4, -2.0), 0.0)], os.path.join(folder, "scene-kitchen.png"), "kitchen")


if __name__ == "__main__":
    main()
