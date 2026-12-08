"""Paws's own song notebook prop, object/own-song (items.json: own-song).
A well-thumbed spiral songwriting pad with indigo cardboard backing, cream pages with a curled
dog-ear corner, spiral wire coils and punched holes, red margin, musical staves with beamed notes,
handwritten lyrics, and a yellow hexagonal carpenter's pencil with brass ferrule resting diagonally
across the page. Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF
axes (+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/own-song.py -- \\
        --out frontend/public/models/objects/own-song.glb \\
        [--previews docs/screenshots/blender/own-song]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import camera, ground, render, stage, turnaround
from lib.props import placed, plate

# STYLE.md indie-dusk palette
COLOURS = {
    "cover": "#3B4A6B",       # Indigo hoodie-matched notebook backing
    "paper": "#F4EBD6",       # Warm cream songwriting sheet
    "paper-edge": "#D8CBB0",  # Stacked pages & dog-ear underside
    "staff": "#8E8B98",       # STYLE.md Label text: music staves
    "ink": "#2A1C1A",         # STYLE.md Ink: notes, stems, lyrics & pencil lead
    "accent": "#C8483B",      # STYLE.md Poster red: title bar, margin & heart
    "wire": "#A9A6B2",        # Spiral binding rings
    "pencil": "#E8B566",      # STYLE.md Window glow: yellow hexagonal pencil
    "brass": "#C99A54",       # Pencil brass ferrule collar
    "wood": "#D9A875",        # Sharpened cedar cone
    "eraser": "#C86D76",      # Pink rubber eraser
}

W, D = 0.088, 0.118
TOP_Y = 0.020


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_box(
    body: Body,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
    part: str,
    yaw_deg: float = 0.0,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def xf(x: float, y: float, z: float) -> tuple[float, float, float]:
        if abs(yaw_deg) < 1e-4:
            return (x, y, z)
        dx, dz = x - cx, z - cz
        return (cx + dx * ca + dz * sa, y, cz - dx * sa + dz * ca)

    verts = [
        bm.verts.new(blender(xf(x, y, z)))
        for x, y, z in (
            (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
            (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1),
        )
    ]
    faces = [
        bm.faces.new((verts[0], verts[3], verts[2], verts[1])),
        bm.faces.new((verts[4], verts[5], verts[6], verts[7])),
        bm.faces.new((verts[0], verts[1], verts[5], verts[4])),
        bm.faces.new((verts[2], verts[3], verts[7], verts[6])),
        bm.faces.new((verts[0], verts[4], verts[7], verts[3])),
        bm.faces.new((verts[1], verts[2], verts[6], verts[5])),
    ]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_prism(body: Body, top_pts: list[tuple[float, float, float]], thick: float, part: str) -> None:
    bm = body.bm
    slot = _slot(body, part)
    top = [bm.verts.new(blender(p)) for p in top_pts]
    bot = [bm.verts.new(blender((x, y - thick, z))) for x, y, z in top_pts]
    n = len(top_pts)
    faces = [bm.faces.new(top), bm.faces.new(list(reversed(bot)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_tube(
    body: Body,
    pts: list[tuple[float, float, float]],
    r0: float,
    r1: float,
    part: str,
    sides: int = 6,
    closed: bool = False,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bpts = [blender(p) for p in pts]
    rings = []
    prev_u: Vector | None = None
    for i, p in enumerate(bpts):
        u_frac = i / max(1, len(bpts) - 1)
        r = r0 + (r1 - r0) * u_frac
        if closed:
            t = (bpts[(i + 1) % len(bpts)] - bpts[(i - 1) % len(bpts)]).normalized()
        else:
            t = (bpts[min(i + 1, len(bpts) - 1)] - bpts[max(i - 1, 0)]).normalized()
        if prev_u is None:
            up = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 0, 1))
            uu = t.cross(up).normalized()
        else:
            uu = prev_u - t * prev_u.dot(t)
            uu = uu.normalized() if uu.length > 1e-5 else t.cross(Vector((0, 0, 1))).normalized()
        vv = t.cross(uu).normalized()
        prev_u = uu
        rings.append([
            bm.verts.new(p + (uu * math.cos(2 * math.pi * k / sides) + vv * math.sin(2 * math.pi * k / sides)) * r)
            for k in range(sides)
        ])
    faces = []
    pairs = list(zip(rings, rings[1:] + ([rings[0]] if closed else [])))
    for a, b in pairs:
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((a[k], a[j], b[j], b[k])))
    if not closed:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Indigo cardboard cover + stacked cream pages + dog-eared top page resting flat at y = 0
    add_box(body, (-0.095, 0.0, -0.125), (0.095, 0.005, 0.125), "cover")
    add_box(body, (-W, 0.005, -D), (W, TOP_Y - 0.003, D), "paper-edge")

    ear = 0.025
    top_outline = [(-W, -D), (W, -D), (W, D - ear), (W - ear, D), (-W, D)]
    plate(body, top_outline, "paper", thick=0.003, lift=TOP_Y - 0.003)
    # Turned-up dog-ear corner on bottom-right
    add_prism(
        body,
        [(W, TOP_Y + 0.0005, D - ear), (W - ear, TOP_Y + 0.0005, D), (W - ear * 0.72, TOP_Y + 0.0072, D - ear * 0.72)],
        0.0022,
        "paper-edge",
    )

    # 2. Spiral wire binding rings + punched holes along top edge (z = -D)
    for i in range(8):
        x = -0.070 + i * 0.020
        hole = [(x + 0.0038 * math.cos(t), -D + 0.011 + 0.0038 * math.sin(t)) for t in (2 * math.pi * k / 6 for k in range(6))]
        plate(body, hole, "ink", lift=TOP_Y + 0.0004)
        ring_pts = [
            (x, 0.0135 + 0.0105 * math.sin(a), -D - 0.002 + 0.0125 * math.cos(a))
            for a in (2 * math.pi * k / 9 for k in range(9))
        ]
        add_tube(body, ring_pts, 0.0022, 0.0022, "wire", sides=4, closed=True)

    # 3. Song title header, vertical margin, two musical staves with beamed eighth-notes & lyrics
    add_box(body, (-0.064, TOP_Y, -0.094), (0.044, TOP_Y + 0.0016, -0.086), "ink", yaw_deg=-1.2)
    add_box(body, (-0.066, TOP_Y, -0.083), (0.048, TOP_Y + 0.0014, -0.079), "accent")
    # Small crimson star doodle top-right
    sx, sz = 0.066, -0.086
    star = [(sx + (0.009 if k % 2 == 0 else 0.004) * math.cos(k * math.pi / 4), sz + (0.009 if k % 2 == 0 else 0.004) * math.sin(k * math.pi / 4)) for k in range(8)]
    plate(body, star, "accent", lift=TOP_Y + 0.0012)

    # Two 4-line staves + diamond-oval note heads, stems & angled beams
    for staff_z, notes in (
        (-0.056, ((-0.054, 0.016), (-0.030, 0.008), (0.004, 0.020), (0.028, 0.012), (0.056, 0.004))),
        (0.002, ((-0.052, 0.018), (-0.026, 0.010), (0.010, 0.014))),
    ):
        for line in range(4):
            z = staff_z + line * 0.0085
            add_box(body, (-0.072, TOP_Y, z), (0.072, TOP_Y + 0.0008, z + 0.0016), "staff")
        for nx, nz_off in notes:
            nz = staff_z + nz_off
            plate(body, [(nx - 0.0055, nz), (nx, nz - 0.0042), (nx + 0.0055, nz), (nx, nz + 0.0042)], "ink", lift=TOP_Y + 0.0016)
            add_box(body, (nx + 0.0032, TOP_Y, nz - 0.022), (nx + 0.0056, TOP_Y + 0.0018, nz), "ink")
        # Beamed pair connecting first two notes on each staff
        n0x, n0z = notes[0][0] + 0.0044, staff_z + notes[0][1] - 0.022
        n1x, n1z = notes[1][0] + 0.0044, staff_z + notes[1][1] - 0.022
        plate(body, [(n0x - 0.001, n0z), (n1x + 0.001, n1z), (n1x + 0.001, n1z + 0.0045), (n0x - 0.001, n0z + 0.0045)], "ink", lift=TOP_Y + 0.0018)

    # Crimson chord accent marks above staff 1
    for cx in (-0.054, 0.004):
        add_box(body, (cx - 0.007, TOP_Y, -0.070), (cx + 0.007, TOP_Y + 0.0014, -0.066), "accent")

    # Handwritten lyric lines along lower section
    for z, segs in (
        (0.052, ((-0.068, -0.020), (-0.012, 0.032))),
        (0.070, ((-0.068, -0.008), (0.002, 0.040))),
        (0.088, ((-0.068, -0.018),)),
    ):
        for x0, x1 in segs:
            add_box(body, (x0, TOP_Y, z), (x1, TOP_Y + 0.0015, z + 0.0040), "ink", yaw_deg=1.5 if x0 < -0.05 else -1.5)

    # 4. Yellow hexagonal songwriting pencil with brass ferrule & pink eraser resting diagonally
    p_er0 = (-0.034, TOP_Y + 0.0062, 0.112)
    p_er1 = (-0.023, TOP_Y + 0.0062, 0.099)
    p_fer = (-0.012, TOP_Y + 0.0062, 0.086)
    p_body = (0.086, TOP_Y + 0.0062, -0.026)
    p_wood = (0.103, TOP_Y + 0.0062, -0.045)
    p_tip = (0.111, TOP_Y + 0.0062, -0.054)
    add_tube(body, [p_er0, p_er1], 0.0056, 0.0058, "eraser", sides=6)
    add_tube(body, [p_er1, p_fer], 0.0062, 0.0062, "brass", sides=6)
    add_tube(body, [p_fer, p_body], 0.0058, 0.0058, "pencil", sides=6)
    add_tube(body, [p_body, p_wood], 0.0058, 0.0020, "wood", sides=6)
    add_tube(body, [p_wood, p_tip], 0.0020, 0.0005, "ink", sides=6)

    return body


def main() -> None:
    args = arguments("Build Paws's own song notebook prop (object/own-song).")
    empty_scene()
    obj = build().finish("own-song")
    anchor("anchor_grip", (0.0, 0.018, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.30)
        cam = camera("above", Vector((0.0, -0.40, 0.60)), Vector((0.0, 0.0, 0.01)), ortho=0.34)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
