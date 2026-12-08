"""Sheet music scattered across the floor, object/scattered-sheet-music (#485): one of the wreck
props of the Song Master's flat as a crime scene (Act 3). His manuscripts flung off the piano: a
spray of pages over about 2 m of floor — some lying flat, some gracefully curled up in smooth
multi-segment bends, two cleanly torn in half with jagged edges, and two screwed up into faceted
paper balls — all ruled with staves and bold beamed musical notes in ink.

    blender -b --factory-startup --python art/blender/scattered-sheet-music.py -- \\
        --out frontend/public/models/objects/scattered-sheet-music.glb \\
        [--previews docs/screenshots/blender/scattered-sheet-music]

Built from scratch every run, <= 2,000 tris, glTF axes, origin at the middle of the spread.
"""

import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, plate, rest

# STYLE.md palette harmonized with flat.py
COLOURS = {
    "paper": "#DFD3BA",
    "paper-bright": "#EEE8DC",
    "paper-back": "#C8BAA0",
    "staff": "#8E8B98",
    "ink": "#2A1C1A",
    "accent": "#C8483B",
}

#: A page: A4 drawn half as big again so it reads clearly across the flat from cam_main.
PW, PH = 0.21 * 1.5, 0.297 * 1.5
AT, TURN = (0.9, -1.05), 0.0


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_curved_page(body: Body, place: Place, part: str, curl_deg: float, torn: bool, seed: int) -> None:
    """One manuscript page built cleanly from convex quads (no concave n-gon artifacts!),
    either gently curled upward in 3 smooth segments or cleanly torn with a jagged edge."""
    rng = random.Random(seed)
    bm = body.bm
    slot_f = _slot(body, part)
    slot_b = _slot(body, "paper-back")

    # Map local (x, v) where v runs 0 (bottom, +PH/2 in +z) to 1 (top, -PH/2 in -z)
    # If torn, page stops around v = 0.52 with a jagged deterministic sawtooth top edge.
    def page_pt(x: float, v: float, lift: float = 0.0):
        z_flat = PH * (0.5 - v)  # v=0 -> +PH/2 (bottom), v=1 -> -PH/2 (top)
        if curl_deg > 0.1 and v > 0.55:
            # Smooth progressive upward bend over the upper 45% of the page
            t = (v - 0.55) / 0.45
            ang = math.radians(curl_deg) * (t * t)
            arc = (v - 0.55) * PH
            y = arc * math.sin(ang) * 0.65
            z = PH * (0.5 - 0.55) - arc * math.cos(ang * 0.75)
            # Local upward normal for cleanly lifted ink marks
            ny, nz = math.cos(ang), math.sin(ang)
            return place((x, y + lift * ny, z + lift * nz))
        return place((x, lift, z_flat))

    # Build sheet surface as clean non-overlapping convex quads
    if torn:
        cols = 6
        tear_vs = [0.50 + rng.uniform(-0.075, 0.075) for _ in range(cols + 1)]
        v_bot = [bm.verts.new(blender(page_pt(-PW / 2 + PW * c / cols, 0.0, 0.002))) for c in range(cols + 1)]
        v_top = [bm.verts.new(blender(page_pt(-PW / 2 + PW * c / cols, tear_vs[c], 0.002))) for c in range(cols + 1)]
        faces = []
        for c in range(cols):
            f = bm.faces.new((v_bot[c], v_bot[c + 1], v_top[c + 1], v_top[c]))
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
            f.material_index = slot_f
            f.smooth = False
            faces.append(f)
        max_v_print = min(tear_vs) - 0.05
    else:
        vs = [0.0, 0.55, 0.72, 0.87, 1.0] if curl_deg > 0.1 else [0.0, 1.0]
        rows_v = []
        for v in vs:
            rows_v.append([
                bm.verts.new(blender(page_pt(-PW / 2, v, 0.002))),
                bm.verts.new(blender(page_pt(PW / 2, v, 0.002))),
            ])
        for r in range(len(vs) - 1):
            f = bm.faces.new((rows_v[r][0], rows_v[r][1], rows_v[r + 1][1], rows_v[r + 1][0]))
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
            f.material_index = slot_f
            f.smooth = False
            # Add visible underside face on curled pages so side/back views never vanish!
            if curl_deg > 0.1 and r >= 1:
                u00 = bm.verts.new(blender(page_pt(-PW / 2, vs[r], 0.0005)))
                u01 = bm.verts.new(blender(page_pt(PW / 2, vs[r], 0.0005)))
                u10 = bm.verts.new(blender(page_pt(-PW / 2, vs[r + 1], 0.0005)))
                u11 = bm.verts.new(blender(page_pt(PW / 2, vs[r + 1], 0.0005)))
                fb = bm.faces.new((u01, u00, u10, u11))
                fb.normal_update()
                if fb.normal.dot(f.normal) > 0:
                    fb.normal_flip()
                fb.material_index = slot_b
                fb.smooth = False
        max_v_print = 0.94

    def add_quad_uv(x0: float, x1: float, v0: float, v1: float, mat_part: str, lift: float) -> None:
        slot = _slot(body, mat_part)
        pts = [page_pt(x0, v0, lift), page_pt(x1, v0, lift), page_pt(x1, v1, lift), page_pt(x0, v1, lift)]
        f = bm.faces.new([bm.verts.new(blender(p)) for p in pts])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False

    # Title bar at top of intact sheets (with occasional crimson Song Master accent mark)
    if not torn:
        add_quad_uv(-0.088, 0.088, 0.89, 0.925, "ink", 0.0050)
        if seed % 2 == 0:
            add_quad_uv(-0.060, 0.060, 0.865, 0.878, "accent", 0.0048)

    # Crisp musical staves & bold beamed notes cleanly lifted above the paper (zero z-fighting!)
    for row in range(5):
        vc = 0.14 + row * 0.155
        if vc + 0.04 > max_v_print:
            continue
        # Two crisp grey staff ribbons per system (reads clearly from cam_main without excess tris)
        add_quad_uv(-PW / 2 + 0.022, PW / 2 - 0.022, vc - 0.022, vc - 0.006, "staff", 0.0040)
        add_quad_uv(-PW / 2 + 0.022, PW / 2 - 0.022, vc + 0.008, vc + 0.024, "staff", 0.0040)

        # 3 or 4 bold musical notes + stems + beamed pair
        n_notes = rng.randint(3, 4)
        xs = [-PW / 2 + 0.048 + k * 0.064 + rng.uniform(-0.006, 0.006) for k in range(n_notes)]
        vs_n = [vc + rng.uniform(-0.018, 0.018) for _ in range(n_notes)]
        for nx, nv in zip(xs, vs_n):
            add_quad_uv(nx - 0.010, nx + 0.010, nv - 0.013, nv + 0.013, "ink", 0.0055)
            add_quad_uv(nx + 0.006, nx + 0.011, nv, nv + 0.065, "ink", 0.0055)
        # Connect first two notes with a crisp beam bar
        beam_v = max(vs_n[0], vs_n[1]) + 0.058
        add_quad_uv(xs[0] + 0.006, xs[1] + 0.011, beam_v - 0.008, beam_v + 0.008, "ink", 0.0058)


def add_crumpled_ball(body: Body, place: Place, scale: float, seed: int) -> None:
    """A page screwed up into a crisp faceted paper ball resting flush on y = 0."""
    rng = random.Random(seed)
    points = [place((0.0, 0.0, 0.0))]
    for _ in range(15):
        u, v = rng.uniform(0, 2 * math.pi), rng.uniform(-0.85, 1.0)
        r = rng.uniform(0.042, 0.062) * scale
        s = math.sqrt(max(0.0, 1 - v * v))
        points.append(place((r * s * math.cos(u), max(0.0, 0.052 * scale + r * v), r * s * math.sin(u))))
    body.hull(points, "paper-bright")


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    # Spread from the piano's side (+x, back) across the flat rug toward the front
    pages = [
        (-0.70, 0.12, 30, 0, "paper", False),
        (-0.40, -0.26, -12, 32, "paper-bright", False),
        (-0.10, 0.22, 70, 0, "paper", False),
        (0.16, -0.12, -40, 18, "paper-bright", False),
        (0.42, 0.28, 15, 36, "paper", False),
        (0.68, -0.26, 100, 0, "paper", False),
        (0.86, 0.16, -65, 0, "paper-bright", True),
        (-0.86, -0.30, 110, 0, "paper-bright", True),
    ]
    for i, (x, z, turn, curl, part, torn) in enumerate(pages):
        # Clear 2.5 mm vertical stacking offset + 3 mm floor clearance so page 0 never z-fights with y=0 ground
        add_curved_page(body, placed((0, turn, 0), (x, 0.003 + 0.0025 * i, z)), part, curl, torn, seed=i + 1)

    add_crumpled_ball(body, placed((0, 0, 0), (0.08, 0.0, 0.44)), 1.0, seed=7)
    add_crumpled_ball(body, placed((0, 0, 0), (-0.54, 0.0, -0.44)), 0.72, seed=13)
    # Give page 0 a tiny floor contact pad at y = 0 so rest() keeps every printed sheet 3 mm above y = 0
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("scattered-sheet-music")
    rest(obj)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        floor = ground()
        turnaround(obj, folder, 1.0)
        cam = camera("above", Vector((0, -3.0, 4.0)), Vector((0, 0, 0)), ortho=2.2)
        render(os.path.join(folder, "above.png"), cam)
        floor.hide_render = True
        in_room([(obj, AT, TURN)], os.path.join(folder, "scene-flat.png"), "flat")


if __name__ == "__main__":
    main()
