"""White china butter dish with lifted domed lid and pale yellow butter block, object/butter-dish
(#647): modelled at its pantry middle-shelf height (origin on the floor y = 0, dish resting at
y = 0.90 m) because it stands at (-2.85, -1.95) in the kitchen, on the left of Gordon's pantry.

Built from scratch every run, <= 2,000 tris, origin at floor base centre (y = 0), glTF axes
(+Y up, +Z front), with `anchor_grip` at dish height.

    blender -b --factory-startup --python art/blender/butter-dish.py -- \\
        --out frontend/public/models/objects/butter-dish.glb \\
        [--previews docs/screenshots/blender/butter-dish]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, same

# STYLE.md indie dusk palette + kitchen.py's porcelain & spray-teal crockery trim.
COLOURS = {
    "china": "#EFECE4",       # crisp white glazed china
    "china-shade": "#D9D2C4", # foot ring & recessed well tone
    "china-rim": "#5FA39A",   # STYLE.md spray-teal crockery pinstripe (matches kitchen plates)
    "butter": "#F2DC86",      # pale yellow creamy butter block
    "butter-cut": "#F7E7A4",  # freshly sliced butter face & pat
    "butter-rim": "#E2C462",  # warm bevel edge on butter
}

#: Pantry middle shelf surface height (metres above floor origin y = 0).
SHELF_Y = 0.90


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def rounded_rect_ring(
    hx: float,
    hz: float,
    y: float,
    chamfer: float,
    corner_segs: int = 2,
) -> list[Point]:
    """Horizontal chamfered/rounded rectangle ring in XZ at height `y`."""
    r = min(chamfer, hx * 0.85, hz * 0.85)
    corners = (
        (hx - r, hz - r, 0.0),
        (-hx + r, hz - r, 90.0),
        (-hx + r, -hz + r, 180.0),
        (hx - r, -hz + r, 270.0),
    )
    pts: list[Point] = []
    for ox, oz, start in corners:
        for i in range(corner_segs + 1):
            a = math.radians(start + 90.0 * i / corner_segs)
            pts.append((ox + r * math.cos(a), y, oz + r * math.sin(a)))
    return pts


def add_loft_bands(
    body: Body,
    rings: Sequence[tuple[Sequence[Point], str]],
    *,
    cap_start: str | None = None,
    cap_end: str | None = None,
    place: Place = same,
) -> None:
    """Lofts flat-shaded quads through `(ring_points, part)` pairs; each band takes its lower
    ring's material."""
    bm = body.bm
    n = len(rings[0][0])
    v_rings = [[bm.verts.new(blender(place(p))) for p in ring] for ring, _ in rings]
    faces = []
    for idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:])):
        slot = _slot(body, rings[idx][1])
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    if cap_start is not None:
        f = bm.faces.new(list(reversed(v_rings[0])))
        f.material_index = _slot(body, cap_start)
        f.smooth = False
        faces.append(f)
    if cap_end is not None:
        f = bm.faces.new(v_rings[-1])
        f.material_index = _slot(body, cap_end)
        f.smooth = False
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_chamfer_block(
    body: Body,
    hx: float,
    hy: float,
    hz: float,
    chamfer: float,
    part: str,
    top_part: str | None = None,
    place: Place = same,
) -> None:
    """Bevelled block from y = 0..hy, x = -hx..hx, z = -hz..hz catching the toon ramp."""
    c = min(chamfer, hx * 0.35, hy * 0.35, hz * 0.35)
    r0 = rounded_rect_ring(hx - c, hz - c, 0.0, c, corner_segs=1)
    r1 = rounded_rect_ring(hx, hz, c, c * 1.4, corner_segs=1)
    r2 = rounded_rect_ring(hx, hz, hy - c, c * 1.4, corner_segs=1)
    r3 = rounded_rect_ring(hx - c, hz - c, hy, c, corner_segs=1)
    add_loft_bands(
        body,
        [(r0, part), (r1, part), (r2, top_part or part), (r3, top_part or part)],
        cap_start=part,
        cap_end=top_part or part,
        place=place,
    )


def build_tray(body: Body, place: Place) -> None:
    """White china butter dish tray (~0.17 m long x 0.12 m deep) with foot ring, flared gallery rim,
    teal pub-crockery pinstripe, and recessed butter well."""
    # Profile runs from underside foot -> outer flared rim -> teal lip -> inner slope -> flat well.
    rings = [
        (rounded_rect_ring(0.068, 0.044, 0.000, 0.014, 2), "china-shade"),
        (rounded_rect_ring(0.072, 0.048, 0.006, 0.015, 2), "china"),
        (rounded_rect_ring(0.088, 0.060, 0.017, 0.020, 2), "china-rim"),
        (rounded_rect_ring(0.090, 0.062, 0.021, 0.021, 2), "china-rim"),
        (rounded_rect_ring(0.084, 0.056, 0.022, 0.019, 2), "china"),
        (rounded_rect_ring(0.070, 0.045, 0.013, 0.015, 2), "china-shade"),
    ]
    add_loft_bands(body, rings, cap_start="china-shade", cap_end="china", place=place)


def build_butter(body: Body, place: Place) -> None:
    """Pale yellow chamfered butter block sitting in the tray well, with one freshly sliced pat
    leaning beside it so it reads instantaneously as butter."""
    # Main block shifted slightly left (-0.014) so the lifted lid balances cleanly on the right.
    block_p = placed(turn=(0.0, 5.0, 0.0), move=(-0.012, 0.013, 0.004))

    def bp(pt: Point) -> Point:
        return place(block_p(pt))

    add_chamfer_block(body, 0.044, 0.038, 0.027, 0.0045, "butter", top_part="butter-cut", place=bp)

    # Freshly cut slice of butter tipped slightly forward-left beside the main block!
    pat_p = placed(turn=(8.0, -10.0, 12.0), move=(-0.056, 0.015, 0.014))

    def pp(pt: Point) -> Point:
        return place(pat_p(pt))

    add_chamfer_block(body, 0.009, 0.030, 0.022, 0.0025, "butter-cut", top_part="butter-rim", place=pp)


def build_lifted_lid(body: Body, place: Place) -> None:
    """Domed white china butter-dish cover with flared base lip, teal trim line, arched handle,
    and hollow interior, lifted and resting tilted off to the right-rear side of the dish."""
    # Compute the lowest vertex of the tilted lid first so its rim rests flush on the shelf
    # (y >= 0.001 in dish-local coordinates) leaning cleanly against the tray's right lip.
    tilt = (-8.0, -16.0, -28.0)
    probe = placed(turn=tilt, move=(0.0, 0.0, 0.0))
    lowest_y = min(probe(pt)[1] for pt in rounded_rect_ring(0.061, 0.043, 0.000, 0.014, 2))
    lid_p = placed(turn=tilt, move=(0.078, -lowest_y + 0.001, -0.016))

    def lp(pt: Point) -> Point:
        return place(lid_p(pt))

    # Single watertight closed manifold shell for the hollow domed lid:
    # inner ceiling -> inner walls -> inner lip -> outer lip -> outer walls -> outer crown.
    # Because it is one closed manifold, recalc_face_normals guarantees outer faces point out
    # and inner hollow faces point into the cavity (never back-face culled from underneath!).
    shell_rings = [
        (rounded_rect_ring(0.036, 0.023, 0.048, 0.008, 2), "china-shade"),
        (rounded_rect_ring(0.050, 0.033, 0.030, 0.011, 2), "china-shade"),
        (rounded_rect_ring(0.053, 0.036, 0.000, 0.012, 2), "china-shade"),
        (rounded_rect_ring(0.060, 0.042, 0.000, 0.014, 2), "china-rim"),
        (rounded_rect_ring(0.061, 0.043, 0.005, 0.014, 2), "china"),
        (rounded_rect_ring(0.056, 0.039, 0.010, 0.013, 2), "china"),
        (rounded_rect_ring(0.054, 0.037, 0.034, 0.013, 2), "china"),
        (rounded_rect_ring(0.046, 0.031, 0.050, 0.011, 2), "china"),
        (rounded_rect_ring(0.034, 0.022, 0.058, 0.008, 2), "china"),
    ]
    add_loft_bands(body, shell_rings, cap_start="china-shade", cap_end="china", place=lp)

    # Sculpted china pinch handle / arched knob seated flush into the domed lid crown.
    knob_rings = [
        (rounded_rect_ring(0.020, 0.010, 0.055, 0.004, 1), "china"),
        (rounded_rect_ring(0.015, 0.008, 0.064, 0.003, 1), "china"),
        (rounded_rect_ring(0.023, 0.011, 0.072, 0.004, 1), "china-rim"),
        (rounded_rect_ring(0.021, 0.010, 0.077, 0.004, 1), "china"),
    ]
    add_loft_bands(body, knob_rings, cap_start=None, cap_end="china", place=lp)


def build() -> bpy.types.Object:
    mats = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    body = Body(mats)
    # Place the whole dish cleanly at shelf height (y = SHELF_Y = 0.90 m), slightly turned toward camera.
    to_shelf = placed(turn=(0.0, 12.0, 0.0), move=(0.0, SHELF_Y, 0.0))
    build_tray(body, to_shelf)
    build_butter(body, to_shelf)
    build_lifted_lid(body, to_shelf)
    return body.finish("butter-dish")


def main() -> None:
    args = arguments("Build the white china butter dish prop at shelf height (object/butter-dish).")
    empty_scene()
    obj = build()
    # Grip sits right at the dish tray so when Paws picks it up it aligns cleanly to anchor_hand_r.
    anchor("anchor_grip", (0.0, SHELF_Y + 0.018, 0.0))
    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"butter-dish: {tri_count} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, render, stage, toon

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()

        # Temporary shelf surface at y = SHELF_Y so turnaround previews show crisp ground shadows.
        mesh = bpy.data.meshes.new("shelf-preview")
        h = 0.6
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

        centre = blender((0.02, SHELF_Y + 0.045, 0.0))
        cam = camera("turnaround", centre + blender((0.0, 0.12, 1.2)), centre, ortho=0.28)
        for view, deg in (("front", 0), ("three-quarter", -38), ("side", -90), ("back", 180)):
            obj.rotation_euler = (0.0, 0.0, math.radians(deg))
            render(os.path.join(folder, f"turnaround-{view}.png"), cam)

        # Elevated 3/4 hero close-up showing the butter block, cut pat, teal pinstripe & lifted lid.
        obj.rotation_euler = (0.0, 0.0, math.radians(-22))
        above_cam = camera("above", centre + blender((-0.18, 0.72, 0.85)), centre, ortho=0.26)
        render(os.path.join(folder, "above.png"), above_cam)
        obj.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
