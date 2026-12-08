"""The soulful song sheet, object/soulful-song (#612): a folded, handwritten song sheet, a little
crumpled from being carried in a pocket, with hand-drawn musical staves, treble clefs, beamed notes,
scribbled lyrics, and a small crimson heart flourish, with `anchor_grip` (like `own-song`).

    blender -b --factory-startup --python art/blender/soulful-song.py -- \\
        --out frontend/public/models/objects/soulful-song.glb \\
        [--previews docs/screenshots/blender/soulful-song]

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
from lib.props import placed, rest

# STYLE.md palette: warm cream manuscript paper, muted dusk staff lines, dark ink & soulful accents.
COLOURS = {
    "paper": "#EFE5CF",        # Warm cream handwritten song sheet (upper folded half)
    "paper-inner": "#D6C8AB",  # Shaded cream (lower folded half & crease underside)
    "staff": "#8E8B98",        # STYLE.md Label text: hand-ruled musical staves
    "ink": "#2A1C1A",          # STYLE.md Ink: handwritten notes, stems, title & lyrics
    "accent": "#8A7FA8",       # STYLE.md Poster violet: soulful title underline & treble clefs
    "mark": "#C8483B",         # STYLE.md Poster red: small handwritten heart flourish
}

#: Half-width and half-depth of the folded song sheet (~21 cm x 15.5 cm folded from A4).
W, D = 0.106, 0.078
#: Grid resolution for the crumpled upper sheet (4 x 4 quads -> crisp angular crumple facets).
NX, NZ = 4, 4


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


# Deterministic crumple heights (in metres) at each (ix, iz) grid vertex of the upper sheet.
# iz = 0 is the back open edge (z = -D), gently sprung up so the written face tilts forward (+Z)
# toward the viewer; iz = NZ is the folded front spine (z = +D) meeting the lower sheet.
# ix = 2 is the vertical pocket-fold crease down the centre.
UPPER_Y_GRID = [
    # iz = 0 (back open edge: relaxed sprung lift + subtle crumpled wave & lifted top-right corner)
    [0.036, 0.044, 0.033, 0.046, 0.052],
    # iz = 1
    [0.030, 0.035, 0.026, 0.038, 0.033],
    # iz = 2 (mid-sheet pocket crumple: clear V-valley at ix=2 + angular crumple facets)
    [0.022, 0.029, 0.019, 0.027, 0.024],
    # iz = 3
    [0.014, 0.019, 0.013, 0.018, 0.015],
    # iz = 4 (front folded spine along z = +D: hugs the lower half cleanly)
    [0.008, 0.009, 0.006, 0.009, 0.008],
]

# Subtle in-plane pinch from crumpling so the outer silhouette feels organically handled.
UPPER_DX_GRID = [
    [0.002, 0.001, 0.000, -0.002, -0.005],
    [0.003, 0.001, 0.000, -0.001, -0.003],
    [0.004, 0.002, 0.000, -0.002, -0.003],
    [0.002, 0.001, 0.000, -0.001, -0.001],
    [0.000, 0.000, 0.000, 0.000, 0.000],
]


def _grid_pt(ix: int, iz: int) -> tuple[float, float, float]:
    u = -1.0 + 2.0 * ix / NX
    v = -1.0 + 2.0 * iz / NZ
    x = u * W + UPPER_DX_GRID[iz][ix]
    z = v * D
    y = UPPER_Y_GRID[iz][ix]
    return (x, y, z)


def surface_pos(u: float, v: float, lift: float = 0.0) -> tuple[float, float, float]:
    """Evaluates exact piecewise-triangulated height on the crumpled upper sheet for u, v in [-1, 1].
    Matches the exact triangle split `(00, 10, 11)` and `(00, 11, 01)` used when building the mesh
    so every ink mark hugs the crumpled facets with zero floating or z-fighting.
    """
    fx = (u + 1.0) * 0.5 * NX
    fz = (v + 1.0) * 0.5 * NZ
    ix = min(NX - 1, max(0, int(math.floor(fx))))
    iz = min(NZ - 1, max(0, int(math.floor(fz))))
    tx = max(0.0, min(1.0, fx - ix))
    tz = max(0.0, min(1.0, fz - iz))

    p00 = _grid_pt(ix, iz)
    p10 = _grid_pt(ix + 1, iz)
    p01 = _grid_pt(ix, iz + 1)
    p11 = _grid_pt(ix + 1, iz + 1)

    if tx >= tz:
        w0 = 1.0 - tx
        w1 = tx - tz
        w2 = tz
        x = w0 * p00[0] + w1 * p10[0] + w2 * p11[0]
        y = w0 * p00[1] + w1 * p10[1] + w2 * p11[1]
        z = w0 * p00[2] + w1 * p10[2] + w2 * p11[2]
    else:
        w0 = 1.0 - tz
        w1 = tx
        w2 = tz - tx
        x = w0 * p00[0] + w1 * p11[0] + w2 * p01[0]
        y = w0 * p00[1] + w1 * p11[1] + w2 * p01[1]
        z = w0 * p00[2] + w1 * p11[2] + w2 * p01[2]
    return (x, y + lift, z)


def add_crumpled_upper_sheet(body: Body) -> None:
    """Triangulated crumpled upper half of the folded song sheet with crisp flat facets."""
    bm = body.bm
    slot_top = _slot(body, "paper")
    slot_under = _slot(body, "paper-inner")
    thick = 0.0022

    top_v = [
        [bm.verts.new(blender(_grid_pt(ix, iz))) for ix in range(NX + 1)]
        for iz in range(NZ + 1)
    ]
    bot_v = [
        [
            bm.verts.new(blender((p[0], p[1] - thick, p[2])))
            for p in (_grid_pt(ix, iz) for ix in range(NX + 1))
        ]
        for iz in range(NZ + 1)
    ]

    faces = []
    for iz in range(NZ):
        for ix in range(NX):
            t1 = bm.faces.new((top_v[iz][ix], top_v[iz + 1][ix + 1], top_v[iz][ix + 1]))
            t2 = bm.faces.new((top_v[iz][ix], top_v[iz + 1][ix], top_v[iz + 1][ix + 1]))
            for f in (t1, t2):
                f.material_index = slot_top
                f.smooth = False
                faces.append(f)
            b1 = bm.faces.new((bot_v[iz][ix], bot_v[iz][ix + 1], bot_v[iz + 1][ix + 1]))
            b2 = bm.faces.new((bot_v[iz][ix], bot_v[iz + 1][ix + 1], bot_v[iz + 1][ix]))
            for f in (b1, b2):
                f.material_index = slot_under
                f.smooth = False
                faces.append(f)

    edge_loops = [
        [(top_v[0][ix], top_v[0][ix + 1], bot_v[0][ix + 1], bot_v[0][ix]) for ix in range(NX)],
        [(top_v[NZ][ix + 1], top_v[NZ][ix], bot_v[NZ][ix], bot_v[NZ][ix + 1]) for ix in range(NX)],
        [(top_v[iz + 1][0], top_v[iz][0], bot_v[iz][0], bot_v[iz + 1][0]) for iz in range(NZ)],
        [(top_v[iz][NX], top_v[iz + 1][NX], bot_v[iz + 1][NX], bot_v[iz][NX]) for iz in range(NZ)],
    ]
    for loop in edge_loops:
        for quad in loop:
            f = bm.faces.new(quad)
            f.material_index = slot_under
            f.smooth = False
            faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_lower_folded_half(body: Body) -> None:
    """Lower half of the folded song sheet resting on y = 0, skewed slightly so its back/side edges peek out."""
    bm = body.bm
    slot = _slot(body, "paper-inner")
    p_skew = placed((0, -5.0, 0), (-0.005, 0.0, -0.006))
    lower_y = [
        [0.004, 0.000, 0.005],  # back edge resting flush on y = 0 with tiny corner curl
        [0.002, 0.000, 0.002],  # middle flush on y = 0
        [0.005, 0.004, 0.005],  # front spine meeting the upper sheet's fold
    ]
    thick = 0.0022
    nx, nz = 2, 2
    top_v = []
    bot_v = []
    for iz in range(nz + 1):
        tr, br = [], []
        for ix in range(nx + 1):
            u = -1.0 + 2.0 * ix / nx
            v = -1.0 + 2.0 * iz / nz
            pt = p_skew((u * W, lower_y[iz][ix] + thick, v * D))
            pb = p_skew((u * W, lower_y[iz][ix], v * D))
            tr.append(bm.verts.new(blender(pt)))
            br.append(bm.verts.new(blender(pb)))
        top_v.append(tr)
        bot_v.append(br)

    faces = []
    for iz in range(nz):
        for ix in range(nx):
            for verts in (
                (top_v[iz][ix], top_v[iz + 1][ix + 1], top_v[iz][ix + 1]),
                (top_v[iz][ix], top_v[iz + 1][ix], top_v[iz + 1][ix + 1]),
                (bot_v[iz][ix], bot_v[iz][ix + 1], bot_v[iz + 1][ix + 1]),
                (bot_v[iz][ix], bot_v[iz + 1][ix + 1], bot_v[iz + 1][ix]),
            ):
                f = bm.faces.new(verts)
                f.material_index = slot
                f.smooth = False
                faces.append(f)
    for loop in (
        [(top_v[0][ix], top_v[0][ix + 1], bot_v[0][ix + 1], bot_v[0][ix]) for ix in range(nx)],
        [(top_v[nz][ix + 1], top_v[nz][ix], bot_v[nz][ix], bot_v[nz][ix + 1]) for ix in range(nx)],
        [(top_v[iz + 1][0], top_v[iz][0], bot_v[iz][0], bot_v[iz + 1][0]) for iz in range(nz)],
        [(top_v[iz][nx], top_v[iz + 1][nx], bot_v[iz + 1][nx], bot_v[iz][nx]) for iz in range(nz)],
    ):
        for quad in loop:
            f = bm.faces.new(quad)
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Soft folded crease spine connecting front of lower and upper halves at z = +D.
    slot_spine = _slot(body, "paper")
    spine_faces = []
    for ix in range(NX):
        p0 = _grid_pt(ix, NZ)
        p1 = _grid_pt(ix + 1, NZ)
        v_top0 = bm.verts.new(blender((p0[0], p0[1], p0[2] + 0.002)))
        v_top1 = bm.verts.new(blender((p1[0], p1[1], p1[2] + 0.002)))
        v_bot0 = bm.verts.new(blender((p0[0], 0.001, p0[2] + 0.003)))
        v_bot1 = bm.verts.new(blender((p1[0], 0.001, p1[2] + 0.003)))
        f = bm.faces.new((v_top0, v_top1, v_bot1, v_bot0))
        f.material_index = slot_spine
        f.smooth = False
        spine_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=spine_faces)


def add_surface_strip(
    body: Body,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    part: str,
    lift: float = 0.0016,
    segs: int = 4,
) -> None:
    """A ribbon laid directly onto the crumpled upper sheet from u0..u1, v0..v1, breaking at
    exact mesh grid lines so it hugs every crumple crease with zero clipping."""
    bm = body.bm
    slot = _slot(body, part)
    grid_us = [-1.0 + 2.0 * i / NX for i in range(1, NX)]
    us = sorted({u0, u1, *(u0 + (u1 - u0) * i / segs for i in range(1, segs)), *(g for g in grid_us if u0 < g < u1)})
    r0 = [bm.verts.new(blender(surface_pos(u, v0, lift))) for u in us]
    r1 = [bm.verts.new(blender(surface_pos(u, v1, lift))) for u in us]
    for i in range(len(us) - 1):
        f = bm.faces.new((r0[i], r1[i], r1[i + 1], r0[i + 1]))
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def add_surface_poly(body: Body, uv_pts: list[tuple[float, float]], part: str, lift: float = 0.0016) -> None:
    """A small flat polygon laid onto the crumpled upper sheet."""
    bm = body.bm
    slot = _slot(body, part)
    verts = [bm.verts.new(blender(surface_pos(u, v, lift))) for u, v in uv_pts]
    f = bm.faces.new(verts)
    f.normal_update()
    if f.normal.z < 0:
        f.normal_flip()
    f.material_index = slot
    f.smooth = False


def add_clef(body: Body, u: float, v_top: float) -> None:
    """Crisp angular treble-clef silhouette in violet ink on the left of a staff."""
    # Vertical stem running slightly above and below the staff with a curled tail hook.
    add_surface_poly(
        body,
        [(u - 0.011, v_top - 0.08), (u + 0.011, v_top - 0.08), (u + 0.010, v_top + 0.34), (u - 0.012, v_top + 0.34)],
        "accent",
        lift=0.0017,
    )
    # Upper teardrop loop curving right.
    add_surface_poly(
        body,
        [(u, v_top - 0.09), (u + 0.044, v_top - 0.03), (u + 0.048, v_top + 0.05), (u + 0.004, v_top + 0.09)],
        "accent",
        lift=0.0017,
    )
    # Sweeping S-belly wrapping left and right across the lower staff lines.
    add_surface_poly(
        body,
        [(u + 0.004, v_top + 0.09), (u - 0.048, v_top + 0.15), (u - 0.042, v_top + 0.25), (u + 0.016, v_top + 0.27), (u + 0.048, v_top + 0.20), (u + 0.034, v_top + 0.13)],
        "accent",
        lift=0.0017,
    )
    # Bottom anchor dot
    add_surface_poly(
        body,
        [(u - 0.024, v_top + 0.33), (u - 0.004, v_top + 0.33), (u - 0.004, v_top + 0.37), (u - 0.024, v_top + 0.37)],
        "accent",
        lift=0.0017,
    )


def add_handwritten_music(body: Body) -> None:
    """Hand-drawn song title, violet underline, two musical staves with beamed notes, and lyrics."""
    # Handwritten title strokes near the top (v around -0.78) + soulful violet underline.
    add_surface_strip(body, -0.58, -0.08, -0.84, -0.77, "ink", lift=0.0020, segs=3)
    add_surface_strip(body, 0.02, 0.50, -0.85, -0.78, "ink", lift=0.0020, segs=3)
    add_surface_strip(body, -0.62, 0.54, -0.73, -0.69, "accent", lift=0.0018, segs=6)

    # Small handwritten crimson heart in the top-right corner ("soulful" touch!).
    hx, hz = 0.72, -0.76
    heart = [
        (hx, hz + 0.10),         # bottom point
        (hx - 0.075, hz - 0.01), # left cheek
        (hx - 0.050, hz - 0.09), # left lobe top
        (hx, hz - 0.04),         # top cleft
        (hx + 0.050, hz - 0.09), # right lobe top
        (hx + 0.075, hz - 0.01), # right cheek
    ]
    add_surface_poly(body, heart, "mark", lift=0.0016)

    # Two hand-drawn musical staves across the middle of the sheet.
    for staff_v in (-0.42, 0.10):
        for line in range(4):
            lv = staff_v + line * 0.082
            add_surface_strip(body, -0.82, 0.82, lv, lv + 0.018, "staff", lift=0.0014, segs=6)
        add_clef(body, -0.74, staff_v)

    # Musical notes & stems on Staff 1 (beamed pairs + single quarter note).
    staff1_notes = [
        (-0.48, -0.26),
        (-0.22, -0.34),
        (0.08, -0.18),
        (0.36, -0.28),
        (0.62, -0.36),
    ]
    for nu, nv in staff1_notes:
        add_surface_poly(
            body,
            [(nu - 0.050, nv), (nu, nv - 0.048), (nu + 0.050, nv), (nu, nv + 0.048)],
            "ink",
            lift=0.0018,
        )
        add_surface_poly(
            body,
            [(nu + 0.032, nv - 0.22), (nu + 0.056, nv - 0.22), (nu + 0.056, nv), (nu + 0.032, nv)],
            "ink",
            lift=0.0018,
        )
    add_surface_strip(body, -0.45, -0.16, -0.53, -0.47, "ink", lift=0.0020, segs=2)
    add_surface_strip(body, 0.39, 0.68, -0.58, -0.51, "ink", lift=0.0020, segs=2)
    # Secondary sixteenth-note beam accent on the first pair + subtle corner flourish brackets
    add_surface_strip(body, -0.45, -0.16, -0.44, -0.40, "ink", lift=0.0020, segs=2)
    add_surface_strip(body, -0.84, -0.68, -0.86, -0.82, "accent", lift=0.0017, segs=2)

    # Musical notes on Staff 2.
    staff2_notes = [
        (-0.46, 0.26),
        (-0.16, 0.18),
        (0.16, 0.30),
        (0.48, 0.20),
    ]
    for nu, nv in staff2_notes:
        add_surface_poly(
            body,
            [(nu - 0.050, nv), (nu, nv - 0.048), (nu + 0.050, nv), (nu, nv + 0.048)],
            "ink",
            lift=0.0018,
        )
        add_surface_poly(
            body,
            [(nu + 0.032, nv - 0.22), (nu + 0.056, nv - 0.22), (nu + 0.056, nv), (nu + 0.032, nv)],
            "ink",
            lift=0.0018,
        )
    add_surface_strip(body, -0.43, -0.10, -0.02, 0.04, "ink", lift=0.0020, segs=2)

    # Handwritten soulful lyric lines along the bottom third (v = 0.54 .. 0.88).
    lyric_bars = [
        (-0.76, -0.20, 0.55, 0.60),
        (-0.10, 0.44, 0.56, 0.61),
        (0.52, 0.78, 0.55, 0.60),
        (-0.74, -0.04, 0.70, 0.75),
        (0.06, 0.66, 0.69, 0.74),
        (-0.62, 0.28, 0.83, 0.88),
    ]
    for u0, u1, v0, v1 in lyric_bars:
        add_surface_strip(body, u0, u1, v0, v1, "ink", lift=0.0016, segs=3)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    add_lower_folded_half(body)
    add_crumpled_upper_sheet(body)
    add_handwritten_music(body)
    return body


def main() -> None:
    args = arguments("Build the folded, crumpled handwritten song sheet (object/soulful-song).")
    empty_scene()
    obj = build().finish("soulful-song")
    shift = rest(obj)
    # anchor_grip at the centre of the folded song sheet (like own-song).
    grip = gltf(blender((0.0, 0.018, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.28)
        cam = camera("above", Vector((0.0, -0.38, 0.54)), Vector((0.0, 0.0, 0.02)), ortho=0.30)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
