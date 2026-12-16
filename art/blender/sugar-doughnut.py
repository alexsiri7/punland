"""A sugar-dusted ring doughnut on a paper napkin, object/sugar-doughnut (#950): small bakery
counter treat for the Co-op's bakery counter (`place_bakery-counter`), with a folded parchment
paper napkin, a plump golden fried ring doughnut with its pale midline proof band, a thick snowy
icing-sugar dusting crowning the top, and scattered icing-sugar crumbs on the napkin, plus
`anchor_grip`.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/sugar-doughnut.py -- \\
        --out frontend/public/models/objects/sugar-doughnut.glb \\
        [--previews docs/screenshots/blender/sugar-doughnut]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import ellipsoid
from lib.palette import material
from lib.props import Place, placed, same

# STYLE.md indie-dusk + Co-op bakery tones.
COLOURS = {
    "napkin": "#D9CDB4",       # STYLE.md Flyer paper: warm folded paper napkin
    "napkin-fold": "#C8BBA0",  # Subtle warmer underside/folded flap
    "stripe": "#24473A",       # Co-op green bakery napkin stripe
    "dough": "#C9823C",        # Rich golden-brown fried ring doughnut
    "dough-band": "#E8C07A",   # Pale golden fried midline proof ring
    "sugar": "#F4EFE6",        # Thick snowy icing sugar dusting
    "sugar-dust": "#E6E0D4",   # Slightly softer outer sugar-dust fringe & napkin crumbs
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _torus(
    body: Body,
    *,
    major_r: float,
    minor_rx: float,
    minor_ry: float,
    y_centre: float,
    u_segs: int,
    v_segs: int,
    part_fn,
    wobble: float = 0.0,
    place: Place = same,
) -> None:
    """Flat-shaded sculpted torus in glTF axes (+Y up), letting `part_fn(u_i, v_i)` paint bands."""
    bm = body.bm
    grid = []
    for i in range(u_segs):
        u = 2.0 * math.pi * i / u_segs
        cu, su = math.cos(u), math.sin(u)
        # Gentle organic hand-fried variation around the ring
        r_var = 1.0 + wobble * (0.6 * math.sin(3.0 * u + 0.4) + 0.4 * math.cos(5.0 * u - 0.8))
        ring = []
        for j in range(v_segs):
            v = 2.0 * math.pi * j / v_segs
            cv, sv = math.cos(v), math.sin(v)
            rr = major_r + minor_rx * r_var * cv
            x = rr * su
            z = rr * cu
            y = y_centre + minor_ry * r_var * sv
            ring.append(bm.verts.new(blender(place((x, y, z)))))
        grid.append(ring)

    faces = []
    for i in range(u_segs):
        ni = (i + 1) % u_segs
        for j in range(v_segs):
            nj = (j + 1) % v_segs
            f = bm.faces.new((grid[i][j], grid[ni][j], grid[ni][nj], grid[i][nj]))
            f.material_index = _slot(body, part_fn(i, j, v_segs))
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def _add_napkin(body: Body, place: Place) -> None:
    """Folded parchment paper napkin resting at y = 0 with slightly upturned corners & bakery stripe."""
    # Two-layer folded square napkin (lower layer flat on y=0..0.004, upper folded sheet slightly askew)
    hw, hd = 0.098, 0.092
    # Main bottom folded sheet with gentle corner curls so it isn't a raw slab
    grid_u = (-hw, -hw * 0.45, hw * 0.45, hw)
    grid_v = (-hd, -hd * 0.45, hd * 0.45, hd)

    def curl_y(x: float, z: float) -> float:
        d = (abs(x) / hw) * (abs(z) / hd)
        return 0.0045 * (d ** 2) * (1.2 if (x * z > 0) else 0.7)

    # Lower napkin layer
    pts_lo = []
    for x in (-hw * 0.96, hw * 0.96):
        for z in (-hd * 0.96, hd * 0.96):
            pts_lo.append(place((x, 0.000, z)))
            pts_lo.append(place((x, 0.003 + curl_y(x, z) * 0.4, z)))
    body.hull(pts_lo, "napkin-fold")

    # Upper slightly rotated folded sheet (3x3 subdivided wavy cloth sheet, 2-sided solid)
    p_top = placed(turn=(0, 8, 0), move=(0.002, 0.0035, 0.002))
    bm = body.bm
    slot = _slot(body, "napkin")
    top_v = []
    bot_v = []
    for x in grid_u:
        row_t = []
        row_b = []
        for z in grid_v:
            cy = curl_y(x, z)
            row_t.append(bm.verts.new(blender(place(p_top((x, 0.0030 + cy, z))))))
            row_b.append(bm.verts.new(blender(place(p_top((x, 0.0000 + cy, z))))))
        top_v.append(row_t)
        bot_v.append(row_b)

    faces = []
    nu, nv = len(grid_u), len(grid_v)
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append(bm.faces.new((top_v[i][j], top_v[i + 1][j], top_v[i + 1][j + 1], top_v[i][j + 1])))
            faces.append(bm.faces.new((bot_v[i][j], bot_v[i][j + 1], bot_v[i + 1][j + 1], bot_v[i + 1][j])))
    # Perimeter edges
    for i in range(nu - 1):
        faces.append(bm.faces.new((bot_v[i][0], bot_v[i + 1][0], top_v[i + 1][0], top_v[i][0])))
        faces.append(bm.faces.new((bot_v[i + 1][nv - 1], bot_v[i][nv - 1], top_v[i][nv - 1], top_v[i + 1][nv - 1])))
    for j in range(nv - 1):
        faces.append(bm.faces.new((bot_v[0][j + 1], bot_v[0][j], top_v[0][j], top_v[0][j + 1])))
        faces.append(bm.faces.new((bot_v[nu - 1][j], bot_v[nu - 1][j + 1], top_v[nu - 1][j + 1], top_v[nu - 1][j])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False

    # Crisp Co-op green bakery stripe printed near the front-right edge of the napkin
    stripe_pts = [
        place(p_top((x, y, z)))
        for x in (-hw * 0.84, hw * 0.84)
        for y in (0.0032, 0.0046)
        for z in (hd * 0.68, hd * 0.78)
    ]
    body.hull(stripe_pts, "stripe")


def _add_sugar_snow(body: Body, place: Place) -> None:
    """Thick scalloped icing-sugar dusting cap across the top of the ring + sugar crumbs on the napkin."""
    u_segs = 18
    # Contoured wavy icing-sugar blanket draped thickly across the upper crown of the ring
    bm = body.bm
    slot_snow = _slot(body, "sugar")
    slot_fringe = _slot(body, "sugar-dust")

    major_r = 0.046
    minor_rx = 0.0258
    minor_ry = 0.0242
    y_c = 0.030

    # V angles spanning from outer-upper shoulder to inner-hole lip (leaving golden dough side clearly visible!)
    v_angles = [0.30, 0.62, 1.05, 1.56, 2.12, 2.58, 2.90]
    rings = []
    for i in range(u_segs):
        u = 2.0 * math.pi * i / u_segs
        cu, su = math.cos(u), math.sin(u)
        scallop = 0.22 * math.sin(5.0 * u + 0.5) + 0.14 * math.cos(7.0 * u - 0.3)
        ring = []
        for idx, va in enumerate(v_angles):
            # Scallop only the outer & inner fringes so the sugar edge looks generously dusted!
            v = va
            if idx == 0:
                v = max(-0.18, va - scallop * 0.55)
            elif idx == len(v_angles) - 1:
                v = min(math.pi + 0.16, va + scallop * 0.45)
            cv, sv = math.cos(v), math.sin(v)
            lift = 0.0042 if 1 <= idx <= len(v_angles) - 2 else 0.0020
            rr = major_r + (minor_rx + lift) * cv
            x = rr * su
            z = rr * cu
            y = y_c + (minor_ry + lift) * sv + (0.0014 * math.sin(4.0 * u) if 2 <= idx <= 4 else 0.0)
            ring.append(bm.verts.new(blender(place((x, y, z)))))
        rings.append(ring)

    faces = []
    for i in range(u_segs):
        ni = (i + 1) % u_segs
        for j in range(len(v_angles) - 1):
            f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][j + 1], rings[i][j + 1]))
            f.material_index = slot_fringe if j in (0, len(v_angles) - 2) else slot_snow
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Extra chunky powdered-sugar snowdrifts & scattered sugar crumbs on the napkin around the doughnut!
    for sx, sz, rx, ry, rz, part in (
        (0.056, 0.052, 0.014, 0.0045, 0.011, "sugar"),
        (-0.062, 0.044, 0.012, 0.0040, 0.010, "sugar-dust"),
        (0.068, -0.028, 0.011, 0.0038, 0.009, "sugar"),
        (-0.050, -0.054, 0.013, 0.0042, 0.010, "sugar-dust"),
        (0.012, 0.068, 0.009, 0.0035, 0.008, "sugar"),
        (-0.016, 0.004, 0.010, 0.0040, 0.009, "sugar"),  # sugar fallen inside the ring hole!
    ):
        ellipsoid(body, (sx, 0.0075, sz), (rx, ry, rz), part, place=place, segs=6, rings=3)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    p = placed(turn=(0, -14, 0))

    _add_napkin(body, p)

    # Plump ring doughnut resting cleanly on the napkin (y_centre = 0.030, bottom at y = 0.006)
    def dough_band(_i: int, j: int, v_segs: int) -> str:
        # Equatorial outer faces (j around 0 and v_segs-1) get the pale fried midline band!
        return "dough-band" if j in (0, v_segs - 1) else "dough"

    _torus(
        body,
        major_r=0.046,
        minor_rx=0.0250,
        minor_ry=0.0235,
        y_centre=0.030,
        u_segs=18,
        v_segs=10,
        part_fn=dough_band,
        wobble=0.045,
        place=p,
    )

    _add_sugar_snow(body, p)
    return body


def main() -> None:
    args = arguments("Build the icing-sugar ring doughnut on a paper napkin (object/sugar-doughnut).")
    empty_scene()
    obj = build().finish("sugar-doughnut")
    # Holdable from underneath the napkin/doughnut
    anchor("anchor_grip", (0.0, 0.012, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"sugar-doughnut: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        import bpy

        from lib.preview import REPO, SCENE_HEIGHT, SCENE_WIDTH, camera, ground, in_hand, inventory, render, stage, toon, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.22)
        centre = blender((0.0, 0.028, 0.0))
        cam_hi = camera("above", centre + blender((-0.14, 0.42, 0.42)), centre, ortho=0.25)
        render(os.path.join(folder, "above.png"), cam_hi)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)
        # In-scene shot standing on `place_bakery-counter` in `scene/co-op`
        fl.hide_render = True
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "frontend/public/models/scenes/co-op.glb"))
        imported = set(bpy.data.objects) - before
        for mat in bpy.data.materials:
            if mat.node_tree and any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                toon(mat)
        place_anchor = next(o for o in imported if o.name == "place_bakery-counter")
        cam_main = next(o for o in imported if o.type == "CAMERA")
        obj.matrix_world = place_anchor.matrix_world.copy()
        render(os.path.join(folder, "scene-co-op.png"), cam_main, SCENE_WIDTH, SCENE_HEIGHT)
        # Close-up on the bakery counter top
        loc = place_anchor.matrix_world.translation
        cam_close = camera("bakery-closeup", loc + blender((-0.45, 0.42, 1.35)), loc + blender((0.0, 0.04, 0.0)), ortho=0.95)
        render(os.path.join(folder, "scene-co-op-closeup.png"), cam_close)


if __name__ == "__main__":
    main()
