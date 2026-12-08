"""Mr. P. Ano's music shop claim stub prop, object/repair-ticket (items.json: repair-ticket).
A vintage perforated manila repair tag with chamfered top shoulders, notched tear-off claim stub,
crimson header banner with Bebas Neue "REPAIR" and "NO 12" lettering, mini guitar silhouette icon,
reinforced brass eyelet grommet, and a looped crimson twine tie with hanging tail.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z
front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/repair-ticket.py -- \\
        --out frontend/public/models/objects/repair-ticket.glb \\
        [--previews docs/screenshots/blender/repair-ticket]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, ground, stage, turnaround
from lib.scene import SIGN_FONT

# STYLE.md palette — warm manila & crimson so it reads clearly distinct from violet pawn-ticket.
COLOURS = {
    "tag": "#E8D4A8",
    "tag-stub": "#D8BF8A",
    "crimson": "#C8483B",
    "ink": "#2A1C1A",
    "brass": "#C99A54",
    "gold": "#FFE3A0",
    "twine": "#9E3B33",
}

W = 0.052
H = 0.176
T = 0.0040
STUB_Y = 0.044
HOLE_Y = 0.156


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_poly_slab(body: Body, pts_xy: list[tuple[float, float]], z0: float, z1: float, part: str) -> None:
    bm = body.bm
    slot = _slot(body, part)
    back = [bm.verts.new(blender((x, y, z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in pts_xy]
    n = len(pts_xy)
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_rect(body: Body, x0: float, y0: float, x1: float, y1: float, z0: float, z1: float, part: str) -> None:
    add_poly_slab(body, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, part)


def add_tube(body: Body, pts: list[tuple[float, float, float]], r: float, part: str, sides: int = 6) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bpts = [blender(p) for p in pts]
    rings = []
    prev_u: Vector | None = None
    for i, p in enumerate(bpts):
        t = (bpts[min(i + 1, len(bpts) - 1)] - bpts[max(i - 1, 0)]).normalized()
        if prev_u is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            u = u.normalized() if u.length > 1e-5 else t.cross(Vector((0, 0, 1))).normalized()
        v = t.cross(u).normalized()
        prev_u = u
        rings.append([
            bm.verts.new(p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r)
            for k in range(sides)
        ])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((a[k], a[j], b[j], b[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_lettering(text: str, height: float, at: tuple[float, float, float], mat: bpy.types.Material, name: str) -> bpy.types.Object:
    path = os.path.join(REPO, SIGN_FONT)
    curve = bpy.data.curves.new(name, "FONT")
    curve.font = bpy.data.fonts.load(path, check_existing=True)
    curve.body = text
    curve.size = height / 0.7
    curve.space_character = 1.08
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0003
    letters = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(letters)
    mesh = bpy.data.meshes.new_from_object(letters.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(letters)
    bpy.data.curves.remove(curve)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = Matrix.Translation(blender(at)) @ Matrix.Rotation(math.radians(90), 4, "X")
    return obj


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    ht = T * 0.5

    # 1. Lower tear-off claim stub (chamfered bottom corners + notched perforation corners)
    stub_pts = [
        (-W + 0.004, 0.0),
        (W - 0.004, 0.0),
        (W, 0.004),
        (W, STUB_Y - 0.005),
        (W - 0.005, STUB_Y - 0.001),
        (-W + 0.005, STUB_Y - 0.001),
        (-W, STUB_Y - 0.005),
        (-W, 0.004),
    ]
    add_poly_slab(body, stub_pts, -ht, ht, "tag-stub")

    # 2. Upper clipped-shoulder main repair tag body
    main_pts = [
        (-W + 0.005, STUB_Y + 0.001),
        (W - 0.005, STUB_Y + 0.001),
        (W, STUB_Y + 0.005),
        (W, 0.144),
        (0.028, H),
        (-0.028, H),
        (-W, 0.144),
        (-W, STUB_Y + 0.005),
    ]
    add_poly_slab(body, main_pts, -ht, ht, "tag")

    # Perforation dashes along the tear line (y = STUB_Y)
    for i in range(7):
        x = -0.039 + i * 0.013
        add_rect(body, x - 0.0032, STUB_Y - 0.0012, x + 0.0032, STUB_Y + 0.0012, -ht - 0.0005, ht + 0.0005, "ink")

    # 3. Front & back printed graphics: crimson REPAIR header, ruled ticket lines, claim stub band
    zf0, zf1 = ht, ht + 0.0014
    zb0, zb1 = -ht - 0.0014, -ht
    # Front crimson header banner (for Bebas Neue REPAIR) + rule + mini guitar silhouette + stub box
    add_rect(body, -0.044, 0.114, 0.044, 0.138, zf0, zf1, "crimson")
    add_rect(body, -0.044, 0.108, 0.044, 0.111, zf0, zf1, "ink")
    # Ruled claim lines on lower main body (under NO 12)
    add_rect(body, -0.040, 0.062, 0.040, 0.065, zf0, zf1, "ink")
    add_rect(body, -0.040, 0.052, 0.020, 0.055, zf0, zf1, "ink")
    # Small guitar icon on right of repair lines
    gx, gy = 0.032, 0.058
    add_poly_slab(
        body,
        [(gx + 0.006 * math.cos(a), gy + 0.006 * math.sin(a)) for a in (2 * math.pi * k / 8 for k in range(8))],
        zf0,
        zf1 + 0.0003,
        "crimson",
    )
    add_rect(body, gx - 0.0018, gy + 0.004, gx + 0.0018, gy + 0.016, zf0, zf1 + 0.0003, "crimson")
    # Claim stub crimson badge
    add_rect(body, -0.036, 0.012, 0.036, 0.031, zf0, zf1, "crimson")
    add_rect(body, -0.026, 0.019, 0.026, 0.024, zf1 - 0.0002, zf1 + 0.0008, "gold")

    # Clean reverse side: crimson header & claim-check lines
    add_rect(body, -0.042, 0.116, 0.042, 0.134, zb0, zb1, "crimson")
    for ly, lw in ((0.098, 0.076), (0.082, 0.062), (0.066, 0.070)):
        add_rect(body, -0.038, ly - 0.002, -0.038 + lw, ly + 0.002, zb0, zb1, "ink")
    add_rect(body, -0.034, 0.014, 0.034, 0.028, zb0, zb1, "crimson")

    # 4. Reinforced brass grommet eyelet & dark hole on both faces at y = HOLE_Y
    for z0, z1 in ((ht, ht + 0.0020), (-ht - 0.0020, -ht)):
        ring = [(0.0115 * math.cos(t), HOLE_Y + 0.0115 * math.sin(t)) for t in (2 * math.pi * k / 12 for k in range(12))]
        add_poly_slab(body, ring, z0, z1, "brass")
        hole = [(0.0055 * math.cos(t), HOLE_Y + 0.0055 * math.sin(t)) for t in (2 * math.pi * k / 8 for k in range(8))]
        off = 0.0006 if z0 > 0 else -0.0006
        add_poly_slab(body, hole, z0 + off, z1 + off, "ink")

    # 5. Looped crimson twine tie arching out the grommet with a loose hanging tail on the back
    twine_loop = [
        (0.0, HOLE_Y, 0.004),
        (0.014, HOLE_Y + 0.024, 0.006),
        (0.019, HOLE_Y + 0.052, 0.002),
        (0.002, HOLE_Y + 0.070, -0.002),
        (-0.018, HOLE_Y + 0.056, -0.005),
        (-0.014, HOLE_Y + 0.026, -0.006),
        (0.0, HOLE_Y, -0.004),
    ]
    add_tube(body, twine_loop, 0.0024, "twine", sides=6)
    twine_tail = [
        (0.0, HOLE_Y, -0.004),
        (0.014, HOLE_Y - 0.016, -0.007),
        (0.022, HOLE_Y - 0.042, -0.008),
        (0.026, HOLE_Y - 0.068, -0.007),
    ]
    add_tube(body, twine_tail, 0.0021, "twine", sides=5)

    return body


def main() -> None:
    args = arguments("Build Mr. P. Ano's music shop repair ticket prop (object/repair-ticket).")
    empty_scene()
    body = build()
    obj = body.finish("repair-ticket")
    ht = T * 0.5
    parts = [
        add_lettering("REPAIR", 0.0145, (0.0, 0.126, ht + 0.0017), body.materials["gold"], "repair-hdr"),
        add_lettering("NO 12", 0.024, (0.0, 0.088, ht + 0.0009), body.materials["ink"], "repair-num"),
    ]
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    anchor("anchor_grip", (0.0, 0.085, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.26)


if __name__ == "__main__":
    main()
