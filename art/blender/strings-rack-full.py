"""Full restocked set of guitar-string packs for the music shop's wall rack,
object/strings-rack-full (#658): shown from Act 2 on once Mr P. Ano has restocked
("Restocked. Every hook full: steel, nylon, bass, every gauge going.").

Hangs packs on every one of the 18 pegs from `MusicShop.strings()` (3 rows x 6 columns:
steel sets on the top row, nylon sets on the middle row, and heavier bass sets on the bottom
row), leaving the rack board itself out because `scene/music-shop` already draws it.

Modelled in the music shop's own metres with its origin on the floor straight below the rack's
centre at `(1.58, -3.48)` (cleanly on `music-shop`'s floor mesh and inside the packs' X/Z bounds)
and the packs at the rack's wall height (~1.71..2.13 m).

Built from scratch every run, <= 2,000 tris, <= 300 KB, untextured STYLE.md base colours.

    blender -b --factory-startup --python art/blender/strings-rack-full.py -- \\
        --out frontend/public/models/objects/strings-rack-full.glb \\
        [--previews docs/screenshots/blender/strings-rack-full]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, same
from lib.scene import LENS_FRONT, Lens

#: Floor point (x, z) in `scene/music-shop` metres where content places this object,
#: straight below the rack's centre and on the shop's `floor` mesh.
FLOOR_X = 1.58
FLOOR_Z = -3.48

# STYLE.md indie dusk palette (no primaries, no candy pastels, base tones only).
COLOURS = {
    # Pack sleeves (steel, nylon, bass sets across gauges)
    "pack-red": "#C8483B",       # STYLE.md poster red — electric steel (light / regular)
    "pack-amber": "#C99A54",     # STYLE.md lamp amber — phosphor bronze steel
    "pack-teal": "#5FA39A",      # STYLE.md spray teal — coated acoustic steel
    "pack-violet": "#8A7FA8",    # STYLE.md poster violet — classical nylon
    "pack-leaf": "#3E5E44",      # STYLE.md leaf green — folk / ball-end nylon
    "pack-steel": "#4F6A8A",     # STYLE.md hoodie blue — high-tension nylon
    "pack-navy": "#2E3A52",      # STYLE.md dusk blue — roundwound bass
    "pack-brick": "#6E4038",     # STYLE.md brick — flatwound bass
    # Printed label, typography bands, string-coil emblem & hang grommet
    "label": "#E8E4DC",          # STYLE.md UI text cream — crisp printed label stock
    "ink": "#2A1C1A",            # STYLE.md architecture ink — printed text & coil motif
    "gold": "#E3C58A",           # STYLE.md sign gold — foil stripe & brass hang grommet
    "silver": "#A9A6B2",         # STYLE.md muted text — wound silver coil & chrome grommet
}

# Exact peg grid from `MusicShop.strings()` in `art/blender/music-shop.py`.
PEG_ROWS = (218, 236, 254)
PEG_COLS = tuple(range(784, 900, 22))  # 784, 806, 828, 850, 872, 894 (6 columns)

# Per-row merchandising layout: (sleeve_part, accent_part, grommet_part, coil_inner_part)
# Top row (0): Steel sets; Middle row (1): Nylon sets; Bottom row (2): Bass sets.
PACK_LAYOUT = (
    # Row 0: Steel strings (electric, phosphor bronze, coated steel)
    (
        ("pack-red", "ink", "gold", "label"),
        ("pack-red", "gold", "gold", "label"),
        ("pack-amber", "ink", "gold", "label"),
        ("pack-amber", "pack-brick", "gold", "label"),
        ("pack-teal", "ink", "silver", "label"),
        ("pack-teal", "gold", "silver", "label"),
    ),
    # Row 1: Nylon strings (classical, folk, high-tension)
    (
        ("pack-violet", "gold", "silver", "label"),
        ("pack-violet", "ink", "silver", "label"),
        ("pack-leaf", "gold", "silver", "label"),
        ("pack-leaf", "ink", "silver", "label"),
        ("pack-steel", "gold", "silver", "label"),
        ("pack-steel", "ink", "silver", "label"),
    ),
    # Row 2: Bass strings (roundwound & flatwound heavy-gauge sets)
    (
        ("pack-navy", "gold", "gold", "silver"),
        ("pack-navy", "pack-red", "gold", "silver"),
        ("pack-navy", "gold", "gold", "silver"),
        ("pack-brick", "gold", "gold", "silver"),
        ("pack-brick", "pack-teal", "gold", "silver"),
        ("pack-brick", "gold", "gold", "silver"),
    ),
)

# Subtle natural hang angles (degrees around Z) so each peg feels hand-stocked rather than cloned.
FRONT_TILTS = (
    (-3.5, 2.0, -1.5, 3.0, -2.5, 1.5),
    (2.5, -4.0, 1.5, -2.0, 3.5, -1.5),
    (-2.0, 1.5, -3.0, 2.5, -1.5, 2.0),
)
BACK_TILTS = (
    (2.0, -3.0, 3.5, -2.0, 2.5, -3.0),
    (-2.5, 2.0, -3.5, 3.0, -2.0, 3.5),
    (3.0, -2.5, 2.0, -3.0, 3.0, -2.5),
)


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _add_face(body: Body, verts: Sequence[bmesh.types.BMVert], part: str) -> bmesh.types.BMFace:
    f = body.bm.faces.new(verts)
    f.material_index = _slot(body, part)
    f.smooth = False
    return f


def add_bevelled_card(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    bevel: float,
    part: str,
    place: Place = same,
) -> None:
    """Closed watertight card sleeve with a crisp 45-degree bevel around all four front edges
    (20 triangles) so the upper-left key light and toon ramp catch every pack silhouette."""
    bm = body.bm
    b = min(bevel, (x1 - x0) * 0.25, (y1 - y0) * 0.25, (z1 - z0) * 0.45)
    z_mid = z1 - b

    def ring_xy(lx0: float, lx1: float, ly0: float, ly1: float, z: float) -> list[bmesh.types.BMVert]:
        # CCW order when viewed from +Z (front)
        pts = ((lx0, ly0, z), (lx1, ly0, z), (lx1, ly1, z), (lx0, ly1, z))
        return [bm.verts.new(blender(place(p))) for p in pts]

    r_back = ring_xy(x0, x1, y0, y1, z0)
    r_mid = ring_xy(x0, x1, y0, y1, z_mid)
    r_front = ring_xy(x0 + b, x1 - b, y0 + b, y1 - b, z1)

    faces = [
        _add_face(body, list(reversed(r_back)), part),
        _add_face(body, r_front, part),
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(_add_face(body, (r_back[i], r_back[j], r_mid[j], r_mid[i]), part))
        faces.append(_add_face(body, (r_mid[i], r_mid[j], r_front[j], r_front[i]), part))
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_box_solid(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    part: str,
    place: Place = same,
) -> None:
    """Closed watertight box (12 triangles) for rear stacked packs."""
    bm = body.bm
    r0 = [bm.verts.new(blender(place(p))) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))]
    r1 = [bm.verts.new(blender(place(p))) for p in ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    faces = [
        _add_face(body, list(reversed(r0)), part),
        _add_face(body, r1, part),
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(_add_face(body, (r0[i], r0[j], r1[j], r1[i]), part))
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_raised_rect(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    part: str,
    place: Place = same,
) -> None:
    """Flush-mounted raised rectangular print/label plate (front + 4 sides, 10 triangles).
    Outward normals are oriented directly from CCW front winding in glTF space."""
    bm = body.bm
    # r0 sits flush on parent surface at z0, r1 projects forward to z1 (> z0).
    r0 = [bm.verts.new(blender(place(p))) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))]
    r1 = [bm.verts.new(blender(place(p))) for p in ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    # Front face (+Z) and 4 outward side faces (CCW viewed from outside)
    _add_face(body, r1, part)
    for i in range(4):
        j = (i + 1) % 4
        _add_face(body, (r0[i], r0[j], r1[j], r1[i]), part)


def add_raised_hex(
    body: Body,
    cx: float,
    cy: float,
    radius: float,
    z0: float,
    z1: float,
    part: str,
    place: Place = same,
    sides: int = 6,
) -> None:
    """Flush-mounted raised regular polygon emblem/grommet (front + sides, 16 tris for 6 sides).
    Outward normals follow CCW winding around +Z."""
    bm = body.bm
    r0: list[bmesh.types.BMVert] = []
    r1: list[bmesh.types.BMVert] = []
    for k in range(sides):
        a = 2.0 * math.pi * k / sides + math.pi / sides
        px = cx + radius * math.cos(a)
        py = cy + radius * math.sin(a)
        r0.append(bm.verts.new(blender(place((px, py, z0)))))
        r1.append(bm.verts.new(blender(place((px, py, z1)))))
    _add_face(body, r1, part)
    for i in range(sides):
        j = (i + 1) % sides
        _add_face(body, (r0[i], r0[j], r1[j], r1[i]), part)


def add_flat_poly(
    body: Body,
    cx: float,
    cy: float,
    radius: float,
    z: float,
    part: str,
    place: Place = same,
    sides: int = 10,
) -> None:
    """Flat regular polygon graphic layer sitting flush on a printed coil emblem (sides - 2 tris)."""
    bm = body.bm
    verts = [
        bm.verts.new(
            blender(
                place(
                    (
                        cx + radius * math.cos(2.0 * math.pi * k / sides + math.pi / sides),
                        cy + radius * math.sin(2.0 * math.pi * k / sides + math.pi / sides),
                        z,
                    )
                )
            )
        )
        for k in range(sides)
    ]
    _add_face(body, verts, part)


def build_peg_packs(
    body: Body,
    peg_local: tuple[float, float, float],
    row_idx: int,
    col_idx: int,
) -> None:
    """Builds a stocked peg: a rear backup pack + bevelled front string pack with printed cream
    label, colour/ink header band, round wound string-coil emblem, and metallic hang grommet."""
    sleeve_part, accent_part, grommet_part, coil_inner_part = PACK_LAYOUT[row_idx][col_idx]
    is_bass = row_idx == 2
    is_nylon = row_idx == 1

    # Pack dimensions in metres (peg spacing is dx = 0.174 m, dy = 0.142 m, bottom clearance 0.127 m).
    # Bass sets are noticeably broader and deeper than steel/nylon sets.
    half_w = 0.062 if is_bass else 0.058
    top_y = 0.0125 if is_bass else 0.0120
    bot_y = -0.108 if is_bass else -0.104

    # Peg stem runs from z_board + 0.013 (mounting boss front) to z_board + 0.034 (J-hook bend),
    # with the upturned J-hook tip curling up to z_board + 0.045, y + 0.017.
    # Here `peg_local` is at `(px - FLOOR_X, ry, z_board - FLOOR_Z)`.
    back_z0 = 0.0145
    back_z1 = 0.0220 if is_bass else 0.0210
    front_z0 = 0.0230 if is_bass else 0.0225
    front_z1 = 0.0330 if is_bass else 0.0315

    px, py, pz = peg_local
    # Slight vertical jitter (+/- 1.4 mm) so the row feels hand-hung, not machine-aligned.
    y_jitter = ((col_idx * 3 + row_idx) % 3 - 1) * 0.0014

    # 1. Rear stacked pack hanging right behind the front pack on the same peg (12 tris).
    back_place = placed(
        turn=(0.0, 0.0, BACK_TILTS[row_idx][col_idx]),
        move=(px, py + y_jitter, pz),
    )
    add_box_solid(
        body,
        -half_w * 0.99,
        half_w * 0.99,
        bot_y + 0.001,
        top_y - 0.001,
        back_z0,
        back_z1,
        sleeve_part,
        place=back_place,
    )

    # 2. Front bevelled pack sleeve (20 tris) — catches the upper-left key light cleanly.
    front_place = placed(
        turn=(0.0, 0.0, FRONT_TILTS[row_idx][col_idx]),
        move=(px, py + y_jitter, pz),
    )
    add_bevelled_card(
        body,
        -half_w,
        half_w,
        bot_y,
        top_y,
        front_z0,
        front_z1,
        bevel=0.0032,
        part=sleeve_part,
        place=front_place,
    )

    # 3. Printed cream label across the face of the pack (10 tris).
    lab_hw = half_w - 0.010
    lab_y0 = bot_y + (0.014 if is_bass else 0.016)
    lab_y1 = -0.022 if is_nylon else (-0.024 if is_bass else -0.026)
    lab_z = front_z1 + 0.0022
    add_raised_rect(
        body,
        -lab_hw,
        lab_hw,
        lab_y0,
        lab_y1,
        front_z1 - 0.0004,
        lab_z,
        "label",
        place=front_place,
    )

    # 4. Printed brand / gauge header stripe across the top of the label (10 tris).
    bar_hw = lab_hw - 0.005
    bar_y1 = lab_y1 - 0.005
    bar_y0 = bar_y1 - (0.015 if is_bass else 0.012)
    bar_z = lab_z + 0.0016
    add_raised_rect(
        body,
        -bar_hw,
        bar_hw,
        bar_y0,
        bar_y1,
        lab_z - 0.0004,
        bar_z,
        accent_part,
        place=front_place,
    )

    # 5. Printed round string-coil emblem (10-sided outer ring + flush inner centre = 36 tris).
    coil_cy = 0.5 * (lab_y0 + bar_y0) - 0.001
    coil_cx = -0.013 if is_nylon else 0.0
    coil_r_out = 0.0225 if is_bass else 0.0190
    coil_r_in = 0.0110 if is_bass else 0.0105
    coil_z_out = lab_z + 0.0016
    add_raised_hex(
        body,
        coil_cx,
        coil_cy,
        coil_r_out,
        lab_z - 0.0004,
        coil_z_out,
        "ink",
        place=front_place,
        sides=10,
    )
    add_flat_poly(
        body,
        coil_cx,
        coil_cy,
        coil_r_in,
        coil_z_out + 0.0007,
        coil_inner_part,
        place=front_place,
        sides=10,
    )

    # On nylon sets (middle row), balance the offset coil with a crisp printed gauge tab on the right (10 tris).
    if is_nylon:
        add_raised_rect(
            body,
            0.012,
            bar_hw,
            coil_cy - 0.013,
            coil_cy + 0.013,
            lab_z - 0.0004,
            bar_z,
            sleeve_part,
            place=front_place,
        )

    # 6. Brass / chrome hang grommet right around the peg at (0, 0) in peg-local XY (16 tris).
    add_raised_hex(
        body,
        0.0,
        -0.001,
        0.0095,
        front_z1 - 0.0004,
        front_z1 + 0.0026,
        grommet_part,
        place=front_place,
        sides=6,
    )


def build() -> bpy.types.Object:
    lens = Lens(LENS_FRONT["music-shop"])
    wall = lens.depth_at(480)
    z_board = wall + 0.030

    mats = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    body = Body(mats)

    for r_idx, row in enumerate(PEG_ROWS):
        ry = lens.at(840, row, z_board).y
        for c_idx, column in enumerate(PEG_COLS):
            px = lens.at(column, row, z_board).x
            peg_local = (px - FLOOR_X, ry, z_board - FLOOR_Z)
            build_peg_packs(body, peg_local, r_idx, c_idx)

    return body.finish("strings-rack-full")


def render_previews(obj: bpy.types.Object, folder: str) -> None:
    from lib.preview import REPO, SIZE, camera, render, stage, toon

    os.makedirs(folder, exist_ok=True)
    stage()

    # 1. Turnaround previews centred on the cluster of hanging packs (~1.0 m wide x 0.42 m tall).
    #    Use a subtle temporary wall-height frame so all four views read clearly.
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.z for v in obj.data.vertices]  # Blender Z = glTF Y
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    centre = blender((cx, cy, 0.0))

    cam = camera("turnaround", centre + blender((0.0, 0.04, 3.0)), centre, ortho=1.18)
    for view, deg in (("front", 0), ("three-quarter", -38), ("side", -80), ("back", 180)):
        obj.rotation_euler = (0.0, 0.0, math.radians(deg))
        render(os.path.join(folder, f"turnaround-{view}.png"), cam, SIZE, SIZE)
    obj.rotation_euler = (0.0, 0.0, 0.0)

    # 2. In-scene preview: placed in `music-shop.glb` at (FLOOR_X, FLOOR_Z), seen from `cam_main`,
    #    plus a tight close-up of the restocked rack in the music shop so peg alignment is obvious.
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(
        filepath=os.path.join(REPO, "frontend/public/models/scenes/music-shop.glb")
    )
    imported = set(bpy.data.objects) - before
    for mat in bpy.data.materials:
        if mat.node_tree and any(node.type == "BSDF_PRINCIPLED" for node in mat.node_tree.nodes):
            toon(mat)

    # In Act 2+, `hit_last-string` is hidden by content (Bark Anthony bought it in Act 1).
    for imp in imported:
        if "last-string" in imp.name:
            imp.hide_render = True
            for child in imp.children_recursive:
                child.hide_render = True

    obj.location = Vector((FLOOR_X, -FLOOR_Z, 0.0))
    cam_main = next(o for o in imported if o.type == "CAMERA")
    render(os.path.join(folder, "scene-music-shop.png"), cam_main, 2 * SIZE, SIZE)

    # Close-up directly on the rack inside the music shop (front + angled 3/4) to verify peg fit!
    rack_centre = blender((FLOOR_X, 2.04, FLOOR_Z))
    rack_front = camera(
        "rack-closeup",
        rack_centre + blender((0.0, 0.02, 2.2)),
        rack_centre,
        ortho=1.45,
    )
    render(os.path.join(folder, "rack-closeup.png"), rack_front, 2 * SIZE, int(SIZE * 1.25))

    rack_angle = camera(
        "rack-closeup-angle",
        rack_centre + blender((-0.75, 0.14, 1.55)),
        rack_centre,
        ortho=1.25,
    )
    render(os.path.join(folder, "rack-closeup-angle.png"), rack_angle, 2 * SIZE, int(SIZE * 1.25))

    obj.location = (0.0, 0.0, 0.0)
    for imp in imported:
        imp.hide_render = True


def main() -> None:
    args = arguments("Build the restocked music-shop string packs (object/strings-rack-full).")
    empty_scene()
    obj = build()
    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.z for v in obj.data.vertices]   # glTF Y
    zs = [-v.co.y for v in obj.data.vertices]  # glTF Z
    print(
        f"strings-rack-full: {tri_count} triangles | "
        f"X=[{min(xs):.4f}, {max(xs):.4f}] "
        f"Y=[{min(ys):.4f}, {max(ys):.4f}] "
        f"Z=[{min(zs):.4f}, {max(zs):.4f}] | "
        f"floor=({FLOOR_X}, {FLOOR_Z})"
    )
    export_glb(os.path.abspath(args.out))
    if args.previews:
        render_previews(obj, os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
