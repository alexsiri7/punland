"""The guitar, object/guitar: the cat's own acoustic guitar fixed, the one he plays on stage.
Built to match the luthier craftsmanship of object/broken-guitar (bevelled figure-8 spruce body
with mahogany ribs, cream edge binding, gold rosette, tortoiseshell pickguard, sculpted bridge
with pins, indie stickers, tapered walnut neck with rosewood fretboard & nickel frets), now
mended with a whole straight headstock, layered gaffer tape still round the old snap, and Mayor
Mane's gleaming gold horsehair string alongside the steel strings (#631).

docs/design/STYLE.md and board 2 are the references.

    blender -b --factory-startup --python art/blender/guitar.py -- \\
        --out frontend/public/models/objects/guitar.glb \\
        [--previews docs/screenshots/blender/guitar]

Built from scratch every run, <= 2,000 tris. Points are in glTF axes, metres: +Y up, the
soundboard facing +Z, resting on the bottom of its body with the base centred at the origin. Its
`anchor_grip` is where the back of the body meets the cat's belly as he plays it, turned so the
neck rises up to his left (docs/ARCHITECTURE.md section 8, "Object nodes").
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
    "guitar": "#8A5A34",        # STYLE.md Guitar base: warm spruce soundboard & back
    "guitar-sides": "#6E4628",  # STYLE.md Guitar shade: rich mahogany ribs
    "pickguard": "#5A332D",     # STYLE.md Brick shade: tortoiseshell acoustic pickguard
    "binding": "#D9CDB4",       # STYLE.md Flyer paper: cream edge binding, nut, saddle & pins
    "rosette": "#E3C58A",       # STYLE.md Sign gold: soundhole rosette ring & sticker star
    "soundhole": "#2A1C1A",     # STYLE.md Architecture ink: deep dark interior cavity
    "bridge": "#3A2E26",        # dark rosewood bridge, fretboard & headstock
    "guitar-neck": "#4A3A30",   # walnut neck shaft & heel
    "tape": "#9A968C",          # matte silver-grey gaffer tape round the old mended snap
    "tape-band": "#7E7A72",     # darker overlapping gaffer tape wrap
    "patch": "#5FA39A",         # STYLE.md Spray teal: tilted sticker on lower bout
    "sticker-red": "#C8483B",   # STYLE.md Poster red: round gig sticker
    "hardware": "#CFC9BE",      # STYLE.md icon stroke: nickel frets & tuning pegs
    "strings": "#E2DDD2",       # STYLE.md High-tops: steel strings
    "mane": "#FFE3A0",          # STYLE.md String-light bulb gold: Mayor Mane's golden string
}

#: Dimensions matched to the original object/guitar contract (height ~0.846 m, base at y = 0).
BODY_H = 0.362
FRONT_Z = 0.035
BACK_Z_BOT = -0.033
BACK_Z_TOP = -0.026
SOUNDHOLE_Y = 0.236
SOUNDHOLE_R = 0.037
BRIDGE_Y = 0.106
NECK_Y = 0.354
NUT_Y = 0.728
HEAD_Y = 0.846
BOARD_Z = FRONT_Z + 0.008
#: How far the neck leans off upright as he plays it, towards his left.
ROLL = 60.0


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


def _acoustic_outline(half_count: int = 20) -> list[tuple[float, float]]:
    """Buttery-smooth symmetric slope-shoulder acoustic hourglass outline matching broken-guitar."""
    s = BODY_H / 0.346
    right_interior = [
        (0.058, 0.003 * s),
        (0.109, 0.032 * s),
        (0.132, 0.092 * s),
        (0.122, 0.152 * s),
        (0.087, 0.206 * s),
        (0.099, 0.256 * s),
        (0.102, 0.290 * s),
        (0.090, 0.318 * s),
        (0.065, 0.337 * s),
        (0.030, 0.345 * s),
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
    outline = _acoustic_outline(19)
    inner = _inset(outline, 0.0032)
    rings = [
        [(x, y, _back_z(y)) for x, y in inner],
        [(x, y, _back_z(y) + 0.003) for x, y in outline],
        [(x, y, FRONT_Z - 0.003) for x, y in outline],
        [(x, y, FRONT_Z) for x, y in inner],
    ]
    add_loft(
        body,
        rings,
        "guitar-sides",
        pole_start=(0.0, BODY_H * 0.45, BACK_Z_BOT - 0.001),
        pole_end=(0.0, BODY_H * 0.45, FRONT_Z + 0.0005),
        row_parts={-1: "guitar", 0: "binding", 1: "guitar-sides", 2: "binding", 3: "guitar"},
    )

    # Gold soundhole rosette & dark interior cavity
    sides = 16
    rosette = [(0.044 * math.cos(2 * math.pi * k / sides), SOUNDHOLE_Y + 0.044 * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    hole = [(SOUNDHOLE_R * math.cos(2 * math.pi * k / sides), SOUNDHOLE_Y + SOUNDHOLE_R * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    add_plate(body, rosette, FRONT_Z, 0.0012, "rosette")
    add_plate(body, hole, FRONT_Z + 0.0012, 0.0012, "soundhole")

    # Classic teardrop tortoiseshell pickguard beside the soundhole (+X treble side)
    pg = [
        (0.036, SOUNDHOLE_Y + 0.024),
        (0.047, SOUNDHOLE_Y + 0.004),
        (0.044, SOUNDHOLE_Y - 0.022),
        (0.030, SOUNDHOLE_Y - 0.042),
        (0.045, SOUNDHOLE_Y - 0.068),
        (0.072, SOUNDHOLE_Y - 0.062),
        (0.082, SOUNDHOLE_Y - 0.034),
        (0.074, SOUNDHOLE_Y + 0.002),
        (0.056, SOUNDHOLE_Y + 0.026),
    ]
    add_plate(body, pg, FRONT_Z, 0.0014, "pickguard")

    # Sculpted rosewood acoustic bridge with wings, cream saddle & 6 bridge pins
    bridge = [
        (-0.054, BRIDGE_Y - 0.009),
        (0.054, BRIDGE_Y - 0.009),
        (0.050, BRIDGE_Y + 0.005),
        (0.032, BRIDGE_Y + 0.013),
        (-0.032, BRIDGE_Y + 0.013),
        (-0.050, BRIDGE_Y + 0.005),
    ]
    add_plate(body, bridge, FRONT_Z, 0.0065, "bridge")
    # Cream angled bone saddle
    add_plate(
        body,
        [(-0.028, BRIDGE_Y + 0.003), (0.028, BRIDGE_Y + 0.005), (0.028, BRIDGE_Y + 0.009), (-0.028, BRIDGE_Y + 0.007)],
        FRONT_Z + 0.0065,
        0.0038,
        "binding",
    )
    for i in range(6):
        px = -0.022 + i * 0.0088
        add_cyl(body, (px, BRIDGE_Y - 0.002, FRONT_Z + 0.0065), (px, BRIDGE_Y - 0.002, FRONT_Z + 0.0105), 0.0024, 0.0018, "binding", sides=5)

    # The cat's signature stickers matching object/broken-guitar: tilted teal patch & red star sticker
    cx, cy, ang = -0.074, 0.072, math.radians(-18)
    ca, sa = math.cos(ang), math.sin(ang)
    rect = [(-0.022, -0.012), (0.022, -0.012), (0.022, 0.012), (-0.022, 0.012)]
    add_plate(body, [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in rect], FRONT_Z, 0.0012, "patch")
    stripe = [(-0.014, -0.003), (0.014, -0.003), (0.014, 0.003), (-0.014, 0.003)]
    add_plate(body, [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in stripe], FRONT_Z + 0.0012, 0.0008, "binding")

    # Round poster-red gig sticker with gold 5-point star on lower right bout
    sx, sy = 0.072, 0.088
    add_plate(body, [(sx + 0.021 * math.cos(2 * math.pi * k / 10), sy + 0.021 * math.sin(2 * math.pi * k / 10)) for k in range(10)], FRONT_Z, 0.0012, "sticker-red")
    star = []
    for k in range(10):
        r = 0.014 if k % 2 == 0 else 0.006
        t = math.pi / 2 + 2 * math.pi * k / 10
        star.append((sx + r * math.cos(t), sy + r * math.sin(t)))
    add_plate(body, star, FRONT_Z + 0.0012, 0.0008, "rosette")

    # Brass strap pin on the bottom edge of the lower bout
    add_cyl(body, (0.0, 0.002, 0.0), (0.0, -0.005, 0.0), 0.004, 0.006, "rosette", sides=6)


def add_neck(body: Body) -> list[Point]:
    # Sculpted C-profile walnut neck with heel joining the upper bout
    rings = [
        [
            (-0.025, NECK_Y - 0.016, BOARD_Z - 0.006),
            (0.025, NECK_Y - 0.016, BOARD_Z - 0.006),
            (0.022, NECK_Y - 0.016, -0.020),
            (0.0, NECK_Y - 0.016, -0.024),
            (-0.022, NECK_Y - 0.016, -0.020),
        ],
        [
            (-0.023, NECK_Y + 0.028, BOARD_Z - 0.006),
            (0.023, NECK_Y + 0.028, BOARD_Z - 0.006),
            (0.020, NECK_Y + 0.028, 0.006),
            (0.0, NECK_Y + 0.028, 0.000),
            (-0.020, NECK_Y + 0.028, 0.006),
        ],
        [
            (-0.019, NUT_Y, BOARD_Z - 0.006),
            (0.019, NUT_Y, BOARD_Z - 0.006),
            (0.016, NUT_Y, 0.011),
            (0.0, NUT_Y, 0.006),
            (-0.016, NUT_Y, 0.011),
        ],
    ]
    add_loft(body, rings, "guitar-neck", pole_start=(0.0, NECK_Y - 0.016, 0.0), pole_end=(0.0, NUT_Y, 0.018))

    # Rosewood fretboard extending cleanly to the soundhole edge
    fb_y0 = SOUNDHOLE_Y + SOUNDHOLE_R + 0.008
    add_plate(
        body,
        [(-0.025, fb_y0), (0.025, fb_y0), (0.019, NUT_Y), (-0.019, NUT_Y)],
        BOARD_Z - 0.006,
        0.006,
        "bridge",
    )

    # Cream nut at NUT_Y
    add_plate(
        body,
        [(-0.0195, NUT_Y - 0.003), (0.0195, NUT_Y - 0.003), (0.0195, NUT_Y + 0.003), (-0.0195, NUT_Y + 0.003)],
        BOARD_Z,
        0.0038,
        "binding",
    )

    # Layered silver-grey gaffer tape still wrapped snugly round the old mended snap on the neck
    for y0, y1, extra, part in (
        (0.634, 0.686, 0.0024, "tape"),
        (0.648, 0.674, 0.0036, "tape-band"),
    ):
        hw = 0.020 + extra
        t_rings = [
            [
                (-hw, y0, BOARD_Z - 0.003),
                (hw, y0, BOARD_Z - 0.003),
                (hw * 0.92, y0, 0.010 - extra),
                (0.0, y0, 0.006 - extra),
                (-hw * 0.92, y0, 0.010 - extra),
            ],
            [
                (-hw, y1, BOARD_Z - 0.003),
                (hw, y1, BOARD_Z - 0.003),
                (hw * 0.92, y1, 0.010 - extra),
                (0.0, y1, 0.006 - extra),
                (-hw * 0.92, y1, 0.010 - extra),
            ],
        ]
        add_loft(body, t_rings, part, pole_start=(0.0, y0, 0.018), pole_end=(0.0, y1, 0.018))

    # 14 nickel fret wires + cream position dots
    scale_len = NUT_Y - BRIDGE_Y
    fret_ys = [NUT_Y]
    for k in range(1, 15):
        fy = NUT_Y - scale_len * (1.0 - 2.0 ** (-k / 12.0))
        if fy < fb_y0 + 0.008:
            break
        fret_ys.append(fy)
        hw = 0.019 + 0.006 * (NUT_Y - fy) / (NUT_Y - fb_y0)
        add_cyl(body, (-hw, fy, BOARD_Z + 0.0007), (hw, fy, BOARD_Z + 0.0007), 0.0011, 0.0011, "hardware", sides=3, cap=False)

    for dot_fret in (5, 7, 9, 12):
        if dot_fret < len(fret_ys):
            dy = 0.5 * (fret_ys[dot_fret - 1] + fret_ys[dot_fret])
            add_cyl(body, (0.0, dy, BOARD_Z), (0.0, dy, BOARD_Z + 0.001), 0.0026, 0.0026, "binding", sides=6)

    # Whole straight rosewood headstock with classic acoustic flared paddle & bevelled crest
    head = [
        (-0.019, NUT_Y),
        (0.019, NUT_Y),
        (0.032, NUT_Y + 0.022),
        (0.036, HEAD_Y - 0.016),
        (0.026, HEAD_Y - 0.003),
        (0.000, HEAD_Y),
        (-0.026, HEAD_Y - 0.003),
        (-0.036, HEAD_Y - 0.016),
        (-0.032, NUT_Y + 0.022),
    ]
    hz = BOARD_Z - 0.018
    add_plate(body, head, hz, 0.012, "bridge")

    # 6 tuning pegs (3 per side) with front chrome posts and vintage cream buttons
    ends: list[Point] = []
    peg_ys = (NUT_Y + 0.028, NUT_Y + 0.060, NUT_Y + 0.092)
    peg_order = [(-1, peg_ys[0]), (-1, peg_ys[1]), (-1, peg_ys[2]), (1, peg_ys[2]), (1, peg_ys[1]), (1, peg_ys[0])]
    for side, py in peg_order:
        px = side * 0.017
        add_cyl(body, (px, py, hz + 0.012), (px, py, hz + 0.024), 0.0032, 0.0028, "hardware", sides=6)
        add_cyl(body, (side * 0.032, py, hz + 0.006), (side * 0.048, py, hz + 0.006), 0.0024, 0.0024, "hardware", sides=5)
        add_cyl(body, (side * 0.046, py, hz + 0.006), (side * 0.059, py, hz + 0.006), 0.0052, 0.0068, "binding", sides=6)
        ends.append((px, py, hz + 0.021))

    return ends


def add_strings(body: Body, ends: list[Point]) -> None:
    """Five steel strings plus Mayor Mane's gleaming gold horsehair string (string #6, treble edge)."""
    for i, end in enumerate(ends):
        sx_bridge = -0.022 + i * 0.0088
        sx_nut = -0.0145 + i * 0.0058
        p_bridge = (sx_bridge, BRIDGE_Y + 0.006, FRONT_Z + 0.0108)
        p_nut = (sx_nut, NUT_Y, BOARD_Z + 0.0040)
        # String index 5 (the formerly snapped outer string) is Mayor Mane's gleaming gold hair!
        is_mane = (i == 5)
        part = "mane" if is_mane else "strings"
        r = 0.0017 if is_mane else 0.00105
        add_cyl(body, p_bridge, p_nut, r, r, part, sides=3, cap=False)
        add_cyl(body, p_nut, end, r, r, part, sides=3, cap=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    body = Body(materials)
    add_body_shell(body)
    add_strings(body, add_neck(body))
    guitar = body.finish("guitar")
    # Ensure bottom strap pin never dips below y = 0.
    low = min(v.co.z for v in guitar.data.vertices)
    if low < 0.0:
        for v in guitar.data.vertices:
            v.co.z -= low
    # Exact anchor_grip contract from original object/guitar: waist back of body, roll=60°.
    anchor("anchor_grip", (0.0, 0.22, -0.033), roll=ROLL)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(guitar, os.path.abspath(args.previews), 0.9, "holding-pen")


if __name__ == "__main__":
    main()
