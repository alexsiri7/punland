"""The cheese notepad, object/cheese-notepad (#612): a pocket spiral notepad with scribbled lyrics
and musical doodles, a crooked slice of holey golden cheese stuck onto the page with a curling
corner, and scattered cheese crumbs on the paper and around the edges, with `anchor_grip`.

    blender -b --factory-startup --python art/blender/cheese-notepad.py -- \\
        --out frontend/public/models/objects/cheese-notepad.glb \\
        [--previews docs/screenshots/blender/cheese-notepad]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, plate, rest, same

# STYLE.md indie-dusk palette.
COLOURS = {
    "cover": "#4A4A5E",        # STYLE.md Skyline: slate-violet notepad backing cover
    "paper-edge": "#CFC2A8",   # Stacked page edges
    "paper": "#EBE2CE",        # Warm cream notepad top sheet
    "grease": "#D9C398",       # Subtle warm cheese-oil halo on the paper
    "rule": "#8E8B98",         # STYLE.md Label text: faint ruled notebook lines
    "margin": "#C8483B",       # STYLE.md Poster red: vertical margin rule & chord accents
    "ink": "#2A1C1A",          # STYLE.md Ink: scribbled lyrics & punched holes
    "wire": "#A9A6B2",         # STYLE.md Muted text: spiral binding coils
    "cheese": "#E8B566",       # STYLE.md Window glow: golden cheese slice & crumbs
    "cheese-rind": "#C99A54",  # STYLE.md Lamp amber: cheese holes, crust edge & toasted crumbs
    "cheese-hole": "#9E6E30",  # Deep recessed Swiss-cheese dimples
}

#: Notepad footprint half-width and half-depth.
W, D = 0.092, 0.118
#: Top surface height of the notepad sheet.
TOP_Y = 0.020


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_tube(
    body: Body,
    pts: list[tuple[float, float, float]],
    radius: float,
    part: str,
    sides: int = 5,
    closed: bool = False,
) -> None:
    """Continuous flat-shaded wire coil tube along `pts`."""
    bm = body.bm
    slot = _slot(body, part)
    wpts = [blender(p) for p in pts]
    n = len(wpts)
    rings = []
    ref = Vector((1, 0, 0))
    prev_u: Vector | None = None
    for i in range(n):
        if closed:
            t = (wpts[(i + 1) % n] - wpts[(i - 1) % n]).normalized()
        elif i == 0:
            t = (wpts[1] - wpts[0]).normalized()
        elif i == n - 1:
            t = (wpts[-1] - wpts[-2]).normalized()
        else:
            t = (wpts[i + 1] - wpts[i - 1]).normalized()
        if prev_u is None:
            up = ref if abs(t.dot(ref)) < 0.9 else Vector((0, 0, 1))
            u = t.cross(up).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            if u.length < 1e-5:
                up = ref if abs(t.dot(ref)) < 0.9 else Vector((0, 0, 1))
                u = t.cross(up).normalized()
            else:
                u.normalize()
        v = t.cross(u).normalized()
        prev_u = u
        rings.append([
            bm.verts.new(wpts[i] + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * radius)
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


def add_prism(body: Body, top_pts: list[tuple[float, float, float]], thickness: float, part: str, place: Place = same) -> None:
    """Arbitrary 3D slab extruded downward by `thickness` along -Y from `top_pts`."""
    bm = body.bm
    slot = _slot(body, part)
    n = len(top_pts)
    top = [bm.verts.new(blender(place(p))) for p in top_pts]
    bot = [bm.verts.new(blender(place((x, y - thickness, z)))) for x, y, z in top_pts]
    faces = [bm.faces.new(top), bm.faces.new(list(reversed(bot)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_pad_base(body: Body) -> None:
    """Slate cardboard backing, stacked page block, top page with dog-ear corner, and spiral wire."""
    # Rigid backing board resting flush on y = 0.
    box(body, (-W - 0.005, 0.0, -D - 0.005), (W + 0.005, 0.005, D + 0.005), "cover")
    # Stacked lower sheets.
    box(body, (-W, 0.005, -D), (W, TOP_Y - 0.003, D), "paper-edge")
    # Top sheet with bottom-left corner clipped for a clean turned-up dog-ear fold.
    ear = 0.026
    top_outline = [
        (-W, -D),
        (W, -D),
        (W, D),
        (-W + ear, D),
        (-W, D - ear),
    ]
    plate(body, top_outline, "paper", thick=0.003, lift=TOP_Y - 0.003)

    # Crisp triangular dog-ear flap folded back over the diagonal crease.
    flap_top = [
        (-W, TOP_Y + 0.0005, D - ear),
        (-W + ear, TOP_Y + 0.0005, D),
        (-W + ear * 0.72, TOP_Y + 0.0065, D - ear * 0.72),
    ]
    add_prism(body, flap_top, 0.0022, "paper-edge")

    # Spiral wire binding rings + punched holes along the top edge (z = -D), staying above y = 0.
    for i in range(8):
        x = -0.070 + i * 0.020
        hole = [
            (x + 0.0042 * math.cos(t), -D + 0.011 + 0.0042 * math.sin(t))
            for t in (2 * math.pi * k / 6 for k in range(6))
        ]
        plate(body, hole, "ink", lift=TOP_Y + 0.0004)
        # Wire loop centred at y=0.0135 with radius 0.0105 -> bottom sits cleanly at y=0.003 > 0!
        coil = [
            (x, 0.0135 + 0.0105 * math.sin(a), -D - 0.002 + 0.0125 * math.cos(a))
            for a in (2 * math.pi * k / 9 for k in range(9))
        ]
        add_tube(body, coil, 0.0023, "wire", sides=4, closed=True)


def add_scribbled_lyrics(body: Body) -> None:
    """Ruled lines, red margin, handwritten scribbled lyrics, crossed-out bar, and music doodles."""
    for row in range(9):
        z = -0.082 + row * 0.021
        box(body, (-W + 0.008, TOP_Y, z), (W - 0.008, TOP_Y + 0.0005, z + 0.0014), "rule")

    # Vertical red margin line on the left.
    box(body, (-W + 0.023, TOP_Y, -D + 0.020), (-W + 0.0255, TOP_Y + 0.0007, D - 0.012), "margin")

    # Title underline in red + jaunty handwritten title scribbles at top.
    box(body, (-0.060, TOP_Y, -0.095), (0.032, TOP_Y + 0.0014, -0.089), "ink", place=placed((0, -2, 0)))
    box(body, (-0.062, TOP_Y, -0.086), (0.036, TOP_Y + 0.0012, -0.0835), "margin")

    # Scribbled lyric lines: uneven jagged-looking word clusters with slight handwriting tilts.
    lyric_words = [
        ((-0.058, -0.068), 0.034, 2.5),
        ((-0.018, -0.069), 0.044, -1.8),
        ((0.032, -0.067), 0.032, 3.0),
        ((-0.056, -0.048), 0.052, -1.5),
        ((0.002, -0.047), 0.038, 2.0),
        ((-0.058, -0.027), 0.040, 1.0),
        ((-0.012, -0.026), 0.032, -2.5),
        ((-0.056, -0.006), 0.048, -1.0),
        ((-0.058, 0.016), 0.042, 2.2),
        ((-0.056, 0.037), 0.050, -1.8),
        ((-0.055, 0.060), 0.036, 1.5),
        ((-0.012, 0.061), 0.048, -2.0),
        ((-0.054, 0.082), 0.058, 2.0),
        ((0.012, 0.083), 0.036, -1.5),
    ]
    for (x0, z0), length, yaw in lyric_words:
        p = placed((0, yaw, 0), (x0 + length * 0.5, TOP_Y + 0.0005, z0))
        box(body, (-length * 0.5, 0.0, -0.0022), (length * 0.5, 0.0013, 0.0022), "ink", place=p)

    # Diagonal scratch-out stroke across Row 3.
    box(
        body,
        (-0.042, 0.0, -0.0014),
        (0.042, 0.0018, 0.0014),
        "margin",
        place=placed((0, -8, 0), (-0.018, TOP_Y + 0.0008, -0.026)),
    )

    # Quick beamed eighth-note doodle in the top-right margin.
    for nx, nz in ((0.056, -0.086), (0.074, -0.090)):
        box(body, (nx - 0.0045, TOP_Y, nz - 0.0035), (nx + 0.0045, TOP_Y + 0.0018, nz + 0.0035), "ink")
        box(body, (nx + 0.0025, TOP_Y, nz - 0.020), (nx + 0.0052, TOP_Y + 0.0018, nz), "ink")
    box(
        body,
        (-0.011, 0.0, -0.0022),
        (0.011, 0.0018, 0.0022),
        "ink",
        place=placed((0, 12, 0), (0.068, TOP_Y + 0.0004, -0.107)),
    )


def add_cheese_slice(body: Body) -> None:
    """Crooked slice of holey Swiss/cheddar cheese stuck onto the page, with one seamlessly curled corner."""
    cp = placed((0, -15, 0), (0.028, 0.0, 0.014))

    # Subtle warm grease stain halo peeking out around the cheese on the paper.
    grease_outline = [
        (-0.050, -0.044),
        (0.050, -0.048),
        (0.054, 0.046),
        (-0.046, 0.048),
    ]
    plate(body, grease_outline, "grease", place=cp, lift=TOP_Y + 0.0006)

    # Flat stuck-down portion of the cheese slice (square slice with bottom-right corner folded along a diagonal
    # and a small bite notch on the top edge).
    y_top = TOP_Y + 0.0085
    thick = 0.0072
    flat_pts = [
        (-0.044, y_top, -0.042),
        (0.014, y_top, -0.044),
        (0.024, y_top, -0.034),  # nibble notch inward
        (0.034, y_top, -0.042),
        (0.046, y_top, -0.038),
        (0.046, y_top, 0.004),   # crease endpoint A
        (0.008, y_top, 0.042),   # crease endpoint B
        (-0.044, y_top, 0.040),
    ]
    add_prism(body, flat_pts, thick, "cheese", place=cp)

    # Seamlessly curled-up bottom-right corner sharing the exact diagonal crease A -> B!
    curled_pts = [
        (0.046, y_top, 0.004),           # crease endpoint A
        (0.045, y_top + 0.013, 0.039),   # lifted curling tip
        (0.008, y_top, 0.042),           # crease endpoint B
    ]
    add_prism(body, curled_pts, thick, "cheese", place=cp)

    # Slightly darker wax/aged cheese crust rim along the left edge.
    box(
        body,
        (-0.046, TOP_Y + 0.0012, -0.042),
        (-0.040, y_top + 0.0004, 0.040),
        "cheese-rind",
        place=cp,
    )

    # Swiss-cheese holes: recessed warm-amber rim + deep hole disc on top of the slice.
    holes = [
        (-0.022, -0.018, 0.0105),
        (0.014, -0.012, 0.0125),
        (-0.008, 0.014, 0.0115),
        (0.026, 0.010, 0.0080),
        (-0.028, 0.022, 0.0072),
    ]
    for hx, hz, hr in holes:
        rim = [
            (hx + hr * math.cos(t), hz + hr * 0.92 * math.sin(t))
            for t in (2 * math.pi * k / 7 for k in range(7))
        ]
        inner = [
            (hx + hr * 0.68 * math.cos(t), hz + hr * 0.62 * math.sin(t))
            for t in (2 * math.pi * k / 7 for k in range(7))
        ]
        plate(body, rim, "cheese-rind", place=cp, lift=y_top + 0.0005)
        plate(body, inner, "cheese-hole", place=cp, lift=y_top + 0.0010)


def add_cheese_crumbs(body: Body) -> None:
    """Chunky faceted cheese crumbs scattered across the page and resting flush beside the notepad."""
    # (x, y, z, sx, sy, sz, yaw, pitch, part)
    crumbs = [
        # On the notepad page around the cheese slice
        (-0.028, TOP_Y + 0.0004, 0.058, 0.007, 0.005, 0.0055, 24, 8, "cheese"),
        (-0.044, TOP_Y + 0.0004, 0.042, 0.005, 0.004, 0.0045, -38, 5, "cheese-rind"),
        (0.014, TOP_Y + 0.0004, 0.072, 0.008, 0.0055, 0.006, 52, -6, "cheese"),
        (0.044, TOP_Y + 0.0004, 0.068, 0.0055, 0.004, 0.005, 110, 4, "cheese-rind"),
        (0.062, TOP_Y + 0.0004, -0.042, 0.0075, 0.005, 0.0055, -22, 10, "cheese"),
        (0.030, TOP_Y + 0.0004, -0.056, 0.005, 0.0038, 0.0045, 74, -4, "cheese"),
        (-0.016, TOP_Y + 0.0004, -0.036, 0.006, 0.0042, 0.0048, -62, 6, "cheese-rind"),
        (0.056, TOP_Y + 0.0004, 0.092, 0.0065, 0.0045, 0.005, 15, -8, "cheese"),
        (-0.004, TOP_Y + 0.0004, 0.098, 0.0048, 0.0038, 0.0042, 85, 5, "cheese-rind"),
        # Resting flush on the table/floor beside the notepad (y = 0)
        (W + 0.018, 0.0, 0.052, 0.0085, 0.006, 0.0065, 32, 0, "cheese"),
        (W + 0.028, 0.0, 0.028, 0.0055, 0.0045, 0.005, -45, 0, "cheese-rind"),
        (W + 0.016, 0.0, 0.088, 0.0065, 0.005, 0.0055, 68, 0, "cheese"),
        (0.036, 0.0, D + 0.020, 0.0075, 0.0055, 0.006, -18, 0, "cheese"),
        (-0.022, 0.0, D + 0.016, 0.0055, 0.0042, 0.0048, 40, 0, "cheese-rind"),
    ]
    for x, y, z, sx, sy, sz, yaw, pitch, part in crumbs:
        p = placed((pitch, yaw, 0), (x, y, z))
        pts = [
            (-sx, 0.0, -sz * 0.8),
            (sx * 0.9, 0.0, -sz),
            (sx, 0.0, sz * 0.7),
            (-sx * 0.7, 0.0, sz),
            (-sx * 0.5, sy, -sz * 0.3),
            (sx * 0.6, sy * 0.85, -sz * 0.4),
            (sx * 0.4, sy * 1.05, sz * 0.5),
            (-sx * 0.4, sy * 0.75, sz * 0.4),
        ]
        body.hull([p(pt) for pt in pts], part)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    add_pad_base(body)
    add_scribbled_lyrics(body)
    add_cheese_slice(body)
    add_cheese_crumbs(body)
    return body


def main() -> None:
    args = arguments("Build the cheese notepad prop (object/cheese-notepad).")
    empty_scene()
    obj = build().finish("cheese-notepad")
    shift = rest(obj)
    grip = gltf(blender((0.0, 0.016, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.30)
        cam = camera("above", Vector((0.0, -0.42, 0.62)), Vector((0.0, 0.0, 0.01)), ortho=0.34)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
