"""The electric bass guitar prop, object/bass-guitar: a vintage Spray-teal 4-string P-bass with
contoured double-cutaway body, curved cream pickguard, staggered split-coil pickups with chrome
pole pieces, maple neck with rosewood fretboard & frets, chrome barrel-saddle bridge, and oversized
clover-leaf bass tuners for recruited band bassists (#405, #392, #631).

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip` at roll=60 matching object/guitar.

    blender -b --factory-startup --python art/blender/bass-guitar.py -- \\
        --out frontend/public/models/objects/bass-guitar.glb \\
        [--previews docs/screenshots/blender/bass-guitar]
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
    "body": "#5FA39A",       # STYLE.md Spray teal: contoured front & back
    "body-edge": "#437A73",  # Spray teal, a step deeper: bevelled sides
    "pickguard": "#E8E4DC",  # STYLE.md UI text cream: curved P-bass pickguard, nut & inlays
    "neck": "#C99A54",       # STYLE.md Lamp amber: maple neck & paddle headstock
    "fretboard": "#3B281B",  # dark rosewood fretboard
    "chrome": "#CFC9BE",     # STYLE.md icon stroke: bridge, pole pieces, knobs, frets, tuners
    "iron": "#1C1D22",       # STYLE.md UI ground ink: split-coil pickup covers & knob skirts
    "strings": "#D9CDB4",    # STYLE.md Flyer paper: heavy wound bass strings
}

#: Classic offset Precision Bass outline (x, y) anticlockwise from bottom middle.
#: Upper bass horn on -X (top when held at roll=60°), shorter treble horn on +X.
OUTLINE = [
    (0.000, 0.000),
    (0.072, 0.006),
    (0.128, 0.036),
    (0.158, 0.088),
    (0.164, 0.148),
    (0.144, 0.204),
    (0.118, 0.244),
    (0.126, 0.295),
    (0.142, 0.346),
    (0.134, 0.386),
    (0.110, 0.398),
    (0.086, 0.374),
    (0.066, 0.338),
    (0.036, 0.322),
    (0.000, 0.320),
    (-0.036, 0.324),
    (-0.062, 0.352),
    (-0.086, 0.402),
    (-0.112, 0.438),
    (-0.138, 0.430),
    (-0.148, 0.388),
    (-0.142, 0.324),
    (-0.128, 0.264),
    (-0.148, 0.212),
    (-0.164, 0.152),
    (-0.156, 0.088),
    (-0.124, 0.036),
    (-0.070, 0.006),
]

MIDDLE = (0.0, 0.190)
DEPTH = 0.044
HALF_D = DEPTH / 2.0
HEEL_Y = 0.312
NUT_Y = 0.930
HEAD_Y = 1.090
BOARD_Z = HALF_D + 0.012
BRIDGE_Y = 0.078


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _scaled(outline: Sequence[tuple[float, float]], s: float, centre=MIDDLE) -> list[tuple[float, float]]:
    cx, cy = centre
    return [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in outline]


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


def add_body_shell(body: Body) -> None:
    rings = [
        [(x, y, -HALF_D) for x, y in _scaled(OUTLINE, 0.945)],
        [(x, y, -HALF_D + 0.006) for x, y in OUTLINE],
        [(x, y, HALF_D - 0.006) for x, y in OUTLINE],
        [(x, y, HALF_D) for x, y in _scaled(OUTLINE, 0.945)],
    ]
    add_loft(
        body,
        rings,
        "body-edge",
        pole_start=(*MIDDLE, -HALF_D - 0.001),
        pole_end=(*MIDDLE, HALF_D + 0.001),
        row_parts={-1: "body", 0: "body", 2: "body", 3: "body"},
    )


def add_hardware(body: Body) -> None:
    top = HALF_D
    # Classic sweeping Precision Bass pickguard around neck pocket, upper horn edge & treble bout
    pg = [
        (-0.036, 0.318),
        (0.036, 0.318),
        (0.068, 0.332),
        (0.088, 0.356),
        (0.104, 0.340),
        (0.096, 0.275),
        (0.096, 0.220),
        (0.128, 0.168),
        (0.132, 0.105),
        (0.108, 0.058),
        (0.064, 0.048),
        (0.056, 0.096),
        (0.032, 0.125),
        (-0.058, 0.135),
        (-0.096, 0.175),
        (-0.104, 0.238),
        (-0.114, 0.310),
        (-0.096, 0.352),
        (-0.070, 0.338),
    ]
    add_plate(body, pg, top, 0.003, "pickguard")

    # Staggered split-coil P-bass pickup halves with chrome pole pieces
    for (x0, x1, y0, y1) in (
        (-0.052, -0.002, 0.194, 0.226),
        (0.002, 0.052, 0.166, 0.198),
    ):
        add_plate(body, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], top + 0.003, 0.011, "iron")
        for px in (x0 + 0.013, x1 - 0.013):
            for py in (y0 + 0.010, y1 - 0.010):
                add_cyl(body, (px, py, top + 0.013), (px, py, top + 0.016), 0.0032, 0.0032, "chrome", sides=6)

    # High-mass chrome bridge plate + rear flange + 4 barrel saddles
    add_plate(body, [(-0.046, BRIDGE_Y - 0.022), (0.046, BRIDGE_Y - 0.022), (0.046, BRIDGE_Y + 0.022), (-0.046, BRIDGE_Y + 0.022)], top, 0.005, "chrome")
    add_plate(body, [(-0.046, BRIDGE_Y - 0.022), (0.046, BRIDGE_Y - 0.022), (0.046, BRIDGE_Y - 0.013), (-0.046, BRIDGE_Y - 0.013)], top + 0.005, 0.008, "chrome")
    for i in range(4):
        sx = -0.024 + i * 0.016
        add_cyl(body, (sx - 0.006, BRIDGE_Y + 0.004, top + 0.009), (sx + 0.006, BRIDGE_Y + 0.004, top + 0.009), 0.0045, 0.0045, "chrome", sides=6)

    # Two knurled cylindrical chrome P-bass knobs (volume & tone) + output jack
    for kx, ky in ((0.100, 0.136), (0.108, 0.098)):
        add_cyl(body, (kx, ky, top + 0.003), (kx, ky, top + 0.007), 0.0115, 0.011, "iron", sides=10)
        add_cyl(body, (kx, ky, top + 0.007), (kx, ky, top + 0.021), 0.010, 0.0092, "chrome", sides=10)
    # Recessed chrome jack nut on lower pickguard
    add_cyl(body, (0.082, 0.068, top + 0.003), (0.082, 0.068, top + 0.009), 0.0075, 0.0065, "chrome", sides=8)
    add_cyl(body, (0.082, 0.068, top + 0.008), (0.082, 0.068, top + 0.010), 0.004, 0.004, "iron", sides=6)

    # Chrome strap buttons on upper bass horn tip and bottom bout
    add_cyl(body, (-0.125, 0.434, 0.0), (-0.134, 0.448, 0.0), 0.005, 0.008, "chrome", sides=8)
    add_cyl(body, (0.0, 0.002, 0.0), (0.0, -0.008, 0.0), 0.005, 0.008, "chrome", sides=8)


def add_neck(body: Body) -> list[Point]:
    # Sculpted C-profile maple neck tapering from heel to nut
    rings = []
    for y, hw, back_z in ((HEEL_Y, 0.028, -0.015), (0.58, 0.024, -0.014), (NUT_Y, 0.020, -0.012)):
        rings.append([
            (-hw, y, BOARD_Z - 0.006),
            (hw, y, BOARD_Z - 0.006),
            (hw * 0.90, y, back_z + 0.007),
            (hw * 0.48, y, back_z + 0.001),
            (0.0, y, back_z),
            (-hw * 0.48, y, back_z + 0.001),
            (-hw * 0.90, y, back_z + 0.007),
        ])
    add_loft(body, rings, "neck", pole_start=(0.0, HEEL_Y, 0.0), pole_end=(0.0, NUT_Y, 0.0))

    # Dark rosewood fretboard extending slightly over the body
    fb_y0 = HEEL_Y - 0.008
    add_plate(
        body,
        [(-0.028, fb_y0), (0.028, fb_y0), (0.020, NUT_Y), (-0.020, NUT_Y)],
        BOARD_Z - 0.006,
        0.006,
        "fretboard",
    )

    # Cream bone nut at NUT_Y
    add_plate(
        body,
        [(-0.0205, NUT_Y - 0.003), (0.0205, NUT_Y - 0.003), (0.0205, NUT_Y + 0.003), (-0.0205, NUT_Y + 0.003)],
        BOARD_Z,
        0.004,
        "pickguard",
    )

    # 15 crisp nickel fret wires + cream position dots
    scale_len = NUT_Y - BRIDGE_Y
    fret_ys = [NUT_Y]
    for k in range(1, 16):
        fy = NUT_Y - scale_len * (1.0 - 2.0 ** (-k / 12.0))
        if fy < fb_y0 + 0.012:
            break
        fret_ys.append(fy)
        hw = 0.020 + 0.008 * (NUT_Y - fy) / (NUT_Y - fb_y0)
        add_cyl(body, (-hw, fy, BOARD_Z + 0.0008), (hw, fy, BOARD_Z + 0.0008), 0.0013, 0.0013, "chrome", sides=3, cap=False)

    for dot_fret in (3, 5, 7, 9, 12):
        if dot_fret < len(fret_ys):
            dy = 0.5 * (fret_ys[dot_fret - 1] + fret_ys[dot_fret])
            if dot_fret == 12:
                for dx in (-0.009, 0.009):
                    add_cyl(body, (dx, dy, BOARD_Z), (dx, dy, BOARD_Z + 0.0012), 0.0030, 0.0030, "pickguard", sides=6)
            else:
                add_cyl(body, (0.0, dy, BOARD_Z), (0.0, dy, BOARD_Z + 0.0012), 0.0032, 0.0032, "pickguard", sides=6)

    # Classic P-bass headstock sweeping slightly to -X (top side) with bulbous tip
    head = [
        (-0.020, NUT_Y),
        (0.020, NUT_Y),
        (0.028, NUT_Y + 0.026),
        (0.024, NUT_Y + 0.072),
        (0.036, NUT_Y + 0.114),
        (0.032, HEAD_Y - 0.012),
        (0.008, HEAD_Y),
        (-0.024, HEAD_Y - 0.008),
        (-0.044, HEAD_Y - 0.034),
        (-0.042, NUT_Y + 0.072),
        (-0.036, NUT_Y + 0.024),
    ]
    hz = BOARD_Z - 0.018
    add_plate(body, head, hz, 0.013, "neck")

    # 4 oversized chrome clover-leaf bass tuners along -X edge + front string posts
    ends: list[Point] = []
    for i in range(4):
        py = NUT_Y + 0.028 + i * 0.034
        px = -0.018 - 0.004 * i
        # Front chrome string post + bushing
        add_cyl(body, (px, py, hz + 0.013), (px, py, hz + 0.027), 0.0042, 0.0036, "chrome", sides=6)
        # Side shaft + clover paddle extending out -X
        edge_x = -0.039 - 0.002 * (i // 2)
        add_cyl(body, (edge_x + 0.004, py, hz + 0.006), (edge_x - 0.022, py, hz + 0.006), 0.0032, 0.0032, "chrome", sides=5)
        paddle = [
            (edge_x - 0.020, py - 0.008),
            (edge_x - 0.036, py - 0.012),
            (edge_x - 0.044, py),
            (edge_x - 0.036, py + 0.012),
            (edge_x - 0.020, py + 0.008),
        ]
        add_plate(body, paddle, hz + 0.003, 0.006, "chrome")
        ends.append((px, py, hz + 0.023))

    return ends


def add_strings(body: Body, ends: list[Point]) -> None:
    radii = (0.0023, 0.0020, 0.0017, 0.0014)
    for i, (end, r) in enumerate(zip(ends, radii)):
        sx_bridge = -0.024 + i * 0.016
        sx_nut = -0.014 + i * 0.0093
        p_bridge = (sx_bridge, BRIDGE_Y + 0.004, HALF_D + 0.0135)
        p_nut = (sx_nut, NUT_Y, BOARD_Z + 0.0042)
        add_cyl(body, p_bridge, p_nut, r, r, "strings", sides=3, cap=False)
        add_cyl(body, p_nut, end, r, r, "strings", sides=3, cap=False)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    add_body_shell(body)
    add_hardware(body)
    add_strings(body, add_neck(body))
    return body


def main() -> None:
    args = arguments("Build the electric bass guitar prop (object/bass-guitar).")
    empty_scene()
    obj = build().finish("bass-guitar")
    # Lift slightly so strap button never dips below y = 0 while bottom bout rests cleanly at y = 0.
    low = min(v.co.z for v in obj.data.vertices)
    if low < 0.0:
        for v in obj.data.vertices:
            v.co.z -= low
    anchor("anchor_grip", (0.0, 0.24, 0.0), roll=60.0)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 1.15, "holding-pen")


if __name__ == "__main__":
    main()
