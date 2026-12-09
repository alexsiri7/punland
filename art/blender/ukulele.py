"""The ukulele prop, object/ukulele: a warm honey-mahogany soprano ukulele (Bob Marrow's High
Street busking instrument, #405, #409, #631) with a sculpted figure-8 acoustic body, cream edge
binding, gold soundhole rosette, rosewood tie-bar bridge & fretboard with nickel frets, slotted
crown headstock, and four cream friction pegs.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip` at roll=55.

    blender -b --factory-startup --python art/blender/ukulele.py -- \\
        --out frontend/public/models/objects/ukulele.glb \\
        [--previews docs/screenshots/blender/ukulele]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

COLOURS = {
    "wood": "#B87A42",       # warm honey-mahogany soundboard & back
    "wood-dark": "#6E4628",  # STYLE.md Guitar shade: darker mahogany ribs & neck shaft
    "binding": "#D9CDB4",    # STYLE.md Flyer paper: cream edge purfling, nut & bridge saddle
    "fretboard": "#3B281B",  # dark rosewood fretboard & tie-bar bridge
    "soundhole": "#1C1D22",  # STYLE.md UI ground ink: deep recessed acoustic cavity
    "rosette": "#E3C58A",    # STYLE.md Sign gold: soundhole rosette ring
    "cream": "#E8E4DC",      # STYLE.md UI text cream: 4 vintage tuning pegs
    "chrome": "#CFC9BE",     # STYLE.md icon stroke: nickel frets & peg bushings
    "strings": "#E2DDD2",    # STYLE.md High-tops: nylon strings
}

#: Smooth figure-8 soprano ukulele half-width profile (y -> half-width), resting on y = 0.
BODY_H = 0.272
FRONT_Z = 0.029
BACK_Z_BOT = -0.030
BACK_Z_TOP = -0.024
SOUNDHOLE_Y = 0.178
SOUNDHOLE_R = 0.031
BRIDGE_Y = 0.074
NECK_Y = 0.268
NUT_Y = 0.486
HEAD_Y = 0.576
BOARD_Z = FRONT_Z + 0.008


def _catmull_rom_closed(pts: Sequence[tuple[float, float]], subs: int = 12) -> list[tuple[float, float]]:
    n = len(pts)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p0 = Vector(pts[(i - 1) % n])
        p1 = Vector(pts[i])
        p2 = Vector(pts[(i + 1) % n])
        p3 = Vector(pts[(i + 2) % n])
        for s in range(subs):
            t = s / subs
            t2, t3 = t * t, t * t * t
            q = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append((q.x, q.y))
    return out


def _resample_open_arc(pts: Sequence[tuple[float, float]], count: int) -> list[tuple[float, float]]:
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = cum[-1]
    out: list[tuple[float, float]] = []
    idx = 0
    for k in range(count):
        target = total * k / (count - 1)
        while idx < len(cum) - 2 and cum[idx + 1] < target:
            idx += 1
        seg = cum[idx + 1] - cum[idx]
        t = (target - cum[idx]) / seg if seg > 1e-9 else 0.0
        out.append((pts[idx][0] + (pts[idx + 1][0] - pts[idx][0]) * t, pts[idx][1] + (pts[idx + 1][1] - pts[idx][1]) * t))
    return out


def _ukulele_outline(half_count: int = 18) -> list[tuple[float, float]]:
    """Smooth symmetric figure-8 soprano ukulele outline (CCW) resting cleanly at y = 0."""
    right_interior = [
        (0.048, 0.002),
        (0.088, 0.026),
        (0.105, 0.074),
        (0.095, 0.122),
        (0.068, 0.162),
        (0.079, 0.204),
        (0.082, 0.232),
        (0.072, 0.254),
        (0.050, 0.268),
        (0.022, 0.272),
    ]
    ctrl = [(0.0, 0.0)] + right_interior + [(0.0, BODY_H)] + [(-x, y) for x, y in reversed(right_interior)]
    dense = _catmull_rom_closed(ctrl, subs=12)
    half = len(dense) // 2
    sampled_right = _resample_open_arc(dense[: half + 1], half_count + 2)[1:-1]
    pts = sampled_right + [(-x, y) for x, y in reversed(sampled_right)]
    min_y = min(y for _, y in pts)
    return [(x, max(0.0, y - min_y)) for x, y in pts]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    row_parts: dict[int, str] | None = None,
    smooth: bool = False,
) -> None:
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    all_faces = []

    def paint(faces, p_name: str) -> None:
        idx = _slot(body, p_name)
        for f in faces:
            f.material_index = idx
            f.smooth = smooth
        all_faces.extend(faces)

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:])):
        row_faces = []
        for i in range(n):
            j = (i + 1) % n
            try:
                row_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
        paint(row_faces, (row_parts or {}).get(r_idx, part))

    if pole_start is not None:
        pv = bm.verts.new(blender(pole_start))
        cap = []
        for i in range(n):
            j = (i + 1) % n
            try:
                cap.append(bm.faces.new((pv, v_rings[0][j], v_rings[0][i])))
            except ValueError:
                pass
        paint(cap, (row_parts or {}).get(-1, part))

    if pole_end is not None:
        pv = bm.verts.new(blender(pole_end))
        cap = []
        for i in range(n):
            j = (i + 1) % n
            try:
                cap.append(bm.faces.new((v_rings[-1][i], v_rings[-1][j], pv)))
            except ValueError:
                pass
        paint(cap, (row_parts or {}).get(len(v_rings) - 1, part))

    if all_faces:
        bmesh.ops.recalc_face_normals(bm, faces=all_faces)


def add_plate(body: Body, outline: Sequence[tuple[float, float]], z0: float, thick: float, part: str) -> None:
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    rings = [
        [(x, y, z0) for x, y in outline],
        [(x, y, z0 + thick) for x, y in outline],
    ]
    add_loft(body, rings, part, pole_start=(cx, cy, z0), pole_end=(cx, cy, z0 + thick))


def add_cyl(body: Body, p0: Point, p1: Point, r0: float, r1: float, part: str, sides: int = 8, cap: bool = True) -> None:
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    if axis.length < 1e-6:
        return
    z_ax = axis.normalized()
    ref = Vector((0, 1, 0)) if abs(z_ax.y) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    ring0 = [tuple(v0 + r0 * (math.cos(2 * math.pi * k / sides) * x_ax + math.sin(2 * math.pi * k / sides) * y_ax)) for k in range(sides)]
    ring1 = [tuple(v1 + r1 * (math.cos(2 * math.pi * k / sides) * x_ax + math.sin(2 * math.pi * k / sides) * y_ax)) for k in range(sides)]
    add_loft(body, [ring0, ring1], part, pole_start=p0 if cap else None, pole_end=p1 if cap else None)


def _inset(outline: Sequence[tuple[float, float]], amount: float) -> list[tuple[float, float]]:
    n = len(outline)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p0 = Vector(outline[(i - 1) % n])
        p1 = Vector(outline[i])
        p2 = Vector(outline[(i + 1) % n])
        e1 = (p1 - p0).normalized()
        e2 = (p2 - p1).normalized()
        avg = Vector((-e1.y, e1.x)) + Vector((-e2.y, e2.x))
        avg = avg.normalized() if avg.length > 1e-6 else Vector((-e1.y, e1.x))
        out.append((p1.x + avg.x * amount, p1.y + avg.y * amount))
    return out


def _back_z(y: float) -> float:
    t = max(0.0, min(1.0, y / BODY_H))
    return BACK_Z_BOT + (BACK_Z_TOP - BACK_Z_BOT) * t


def add_body_shell(body: Body) -> None:
    outline = _ukulele_outline(18)
    inner = _inset(outline, 0.0032)
    # 4-ring acoustic box with slim cream edge binding bevels front & back and darker mahogany ribs
    rings = [
        [(x, y, _back_z(y)) for x, y in inner],
        [(x, y, _back_z(y) + 0.003) for x, y in outline],
        [(x, y, FRONT_Z - 0.003) for x, y in outline],
        [(x, y, FRONT_Z) for x, y in inner],
    ]
    add_loft(
        body,
        rings,
        "wood-dark",
        pole_start=(0.0, BODY_H * 0.46, BACK_Z_BOT - 0.001),
        pole_end=(0.0, BODY_H * 0.46, FRONT_Z + 0.0005),
        row_parts={-1: "wood", 0: "binding", 1: "wood-dark", 2: "binding", 3: "wood"},
    )

    # Gold rosette ring + deep recessed soundhole
    sides = 16
    rosette = [(0.0375 * math.cos(2 * math.pi * k / sides), SOUNDHOLE_Y + 0.0375 * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    hole = [(SOUNDHOLE_R * math.cos(2 * math.pi * k / sides), SOUNDHOLE_Y + SOUNDHOLE_R * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    add_plate(body, rosette, FRONT_Z, 0.0012, "rosette")
    add_plate(body, hole, FRONT_Z + 0.0012, 0.0012, "soundhole")

    # Sculpted rosewood tie-bar bridge with cream bone saddle
    bw = 0.044
    bridge = [
        (-bw, BRIDGE_Y - 0.009),
        (bw, BRIDGE_Y - 0.009),
        (bw * 0.88, BRIDGE_Y + 0.009),
        (-bw * 0.88, BRIDGE_Y + 0.009),
    ]
    add_plate(body, bridge, FRONT_Z, 0.0055, "fretboard")
    # Tie-block ridge + cream saddle
    add_plate(
        body,
        [(-0.025, BRIDGE_Y - 0.006), (0.025, BRIDGE_Y - 0.006), (0.025, BRIDGE_Y + 0.006), (-0.025, BRIDGE_Y + 0.006)],
        FRONT_Z + 0.0055,
        0.0035,
        "fretboard",
    )
    add_plate(
        body,
        [(-0.023, BRIDGE_Y + 0.0015), (0.023, BRIDGE_Y + 0.0015), (0.023, BRIDGE_Y + 0.0050), (-0.023, BRIDGE_Y + 0.0050)],
        FRONT_Z + 0.0085,
        0.0030,
        "binding",
    )


def add_neck(body: Body) -> list[Point]:
    # Sculpted C-profile mahogany neck with heel curve joining the body
    rings = [
        [
            (-0.022, NECK_Y - 0.014, BOARD_Z - 0.005),
            (0.022, NECK_Y - 0.014, BOARD_Z - 0.005),
            (0.020, NECK_Y - 0.014, -0.018),
            (0.0, NECK_Y - 0.014, -0.022),
            (-0.020, NECK_Y - 0.014, -0.018),
        ],
        [
            (-0.021, NECK_Y + 0.020, BOARD_Z - 0.005),
            (0.021, NECK_Y + 0.020, BOARD_Z - 0.005),
            (0.018, NECK_Y + 0.020, 0.004),
            (0.0, NECK_Y + 0.020, -0.002),
            (-0.018, NECK_Y + 0.020, 0.004),
        ],
        [
            (-0.017, NUT_Y, BOARD_Z - 0.005),
            (0.017, NUT_Y, BOARD_Z - 0.005),
            (0.015, NUT_Y, 0.008),
            (0.0, NUT_Y, 0.004),
            (-0.015, NUT_Y, 0.008),
        ],
    ]
    add_loft(body, rings, "wood-dark", pole_start=(0.0, NECK_Y - 0.014, 0.0), pole_end=(0.0, NUT_Y, 0.014))

    # Rosewood fretboard running down to the soundhole rim
    fb_y0 = SOUNDHOLE_Y + SOUNDHOLE_R + 0.006
    add_plate(
        body,
        [(-0.022, fb_y0), (0.022, fb_y0), (0.017, NUT_Y), (-0.017, NUT_Y)],
        BOARD_Z - 0.005,
        0.005,
        "fretboard",
    )

    # Cream nut
    add_plate(
        body,
        [(-0.0175, NUT_Y - 0.0025), (0.0175, NUT_Y - 0.0025), (0.0175, NUT_Y + 0.0025), (-0.0175, NUT_Y + 0.0025)],
        BOARD_Z,
        0.0032,
        "binding",
    )

    # 12 nickel fret wires + position dots at frets 5, 7, 10
    scale_len = NUT_Y - BRIDGE_Y
    fret_ys = [NUT_Y]
    for k in range(1, 13):
        fy = NUT_Y - scale_len * (1.0 - 2.0 ** (-k / 12.0))
        if fy < fb_y0 + 0.008:
            break
        fret_ys.append(fy)
        hw = 0.017 + 0.005 * (NUT_Y - fy) / (NUT_Y - fb_y0)
        add_cyl(body, (-hw, fy, BOARD_Z + 0.0006), (hw, fy, BOARD_Z + 0.0006), 0.0011, 0.0011, "chrome", sides=3, cap=False)

    for dot_fret in (5, 7, 10):
        if dot_fret < len(fret_ys):
            dy = 0.5 * (fret_ys[dot_fret - 1] + fret_ys[dot_fret])
            add_cyl(body, (0.0, dy, BOARD_Z), (0.0, dy, BOARD_Z + 0.001), 0.0024, 0.0024, "cream", sides=6)

    # Classic contoured ukulele crown headstock (angled back slightly)
    head = [
        (-0.017, NUT_Y),
        (0.017, NUT_Y),
        (0.029, NUT_Y + 0.018),
        (0.032, HEAD_Y - 0.016),
        (0.022, HEAD_Y - 0.003),
        (0.000, HEAD_Y),
        (-0.022, HEAD_Y - 0.003),
        (-0.032, HEAD_Y - 0.016),
        (-0.029, NUT_Y + 0.018),
    ]
    hz = BOARD_Z - 0.016
    add_plate(body, head, hz, 0.010, "wood")
    # Dark headstock face veneer
    add_plate(body, [(x * 0.88, NUT_Y + (y - NUT_Y) * 0.90) for x, y in head], hz + 0.010, 0.0012, "fretboard")

    # 4 vintage cream tuning pegs (2 each side) with front chrome posts & oval buttons
    ends: list[Point] = []
    peg_specs = [
        (-1, NUT_Y + 0.030),
        (-1, NUT_Y + 0.062),
        (1, NUT_Y + 0.062),
        (1, NUT_Y + 0.030),
    ]
    for side, py in peg_specs:
        px = side * 0.016
        # Front chrome post
        add_cyl(body, (px, py, hz + 0.011), (px, py, hz + 0.022), 0.0030, 0.0026, "chrome", sides=6)
        # Side shaft + tapered cream oval peg button
        add_cyl(body, (side * 0.029, py, hz + 0.005), (side * 0.044, py, hz + 0.005), 0.0025, 0.0025, "chrome", sides=5)
        add_cyl(body, (side * 0.042, py, hz + 0.005), (side * 0.056, py, hz + 0.005), 0.0055, 0.0075, "cream", sides=8)
        ends.append((px, py, hz + 0.019))

    return ends


def add_strings(body: Body, ends: list[Point]) -> None:
    for i, end in enumerate(ends):
        sx_bridge = -0.016 + i * 0.0107
        sx_nut = -0.0115 + i * 0.0077
        p_bridge = (sx_bridge, BRIDGE_Y + 0.003, FRONT_Z + 0.0115)
        p_nut = (sx_nut, NUT_Y, BOARD_Z + 0.0035)
        add_cyl(body, p_bridge, p_nut, 0.0013, 0.0013, "strings", sides=3, cap=False)
        add_cyl(body, p_nut, end, 0.0013, 0.0013, "strings", sides=3, cap=False)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    add_body_shell(body)
    add_strings(body, add_neck(body))
    return body


def main() -> None:
    args = arguments("Build the ukulele prop (object/ukulele).")
    empty_scene()
    obj = build().finish("ukulele")
    anchor("anchor_grip", (0.0, 0.16, 0.0), roll=55.0)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 0.65, "high-street")


if __name__ == "__main__":
    main()
