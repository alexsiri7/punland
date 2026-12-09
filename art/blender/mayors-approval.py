"""The Mayor's signed approval letter prop, object/mayors-approval.
A gently bowed cream vellum official certificate with double gold-and-crimson ornamental borders,
Bebas Neue "APPROVED" header, mayoral crest, dark ink text and calligraphic signature flourish,
an angled teal official stamp, and a sculpted scalloped crimson wax seal with twin swallowtail
ribbons. Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes
(+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/mayors-approval.py -- \\
        --out frontend/public/models/objects/mayors-approval.glb \\
        [--previews docs/screenshots/blender/mayors-approval]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, ground, stage, turnaround
from lib.scene import SIGN_FONT

COLOURS = {
    "cream": "#F0E6D2",       # rich cream vellum letterhead
    "cream-edge": "#D8C9AB",  # paper thickness / backing fold
    "gold": "#E3C58A",        # STYLE.md Sign gold: crest & inner border
    "gold-deep": "#C99A54",   # STYLE.md Lamp amber: embossed outer rule & corners
    "wax-red": "#C8483B",     # STYLE.md Poster red: bold wax seal & header band
    "ribbon": "#9E2F2A",      # deep crimson silk ribbon tails & seal well
    "stamp": "#477870",       # muted spray-teal official rubber stamp
    "ink": "#2A1C1A",         # STYLE.md Ink: text lines & calligraphic signature
}

HW = 0.100
H = 0.255
T = 0.0052


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def sheet_z(x: float, y: float) -> float:
    """Subtle organic parchment bow so the certificate catches the two-tone toon light cleanly."""
    u = x / HW
    v = y / H
    return -0.0028 * (u * u) + 0.0024 * math.sin(math.pi * v)


def add_curved_sheet(body: Body) -> None:
    """Gently bowed heavy vellum sheet resting cleanly on y = 0 with bevelled outer edges."""
    bm = body.bm
    slot_f = _slot(body, "cream")
    slot_e = _slot(body, "cream-edge")
    nx, ny = 6, 5
    ht = T * 0.5
    vf, vb = [], []
    for iy in range(ny + 1):
        y = H * iy / ny
        rf, rb = [], []
        for ix in range(nx + 1):
            x = -HW + 2 * HW * ix / nx
            z = sheet_z(x, y)
            rf.append(bm.verts.new(blender((x, y, z + ht))))
            rb.append(bm.verts.new(blender((x, y, z - ht))))
        vf.append(rf)
        vb.append(rb)
    faces_f, faces_b, faces_r = [], [], []
    for iy in range(ny):
        for ix in range(nx):
            faces_f.append(bm.faces.new((vf[iy][ix], vf[iy][ix + 1], vf[iy + 1][ix + 1], vf[iy + 1][ix])))
            faces_b.append(bm.faces.new((vb[iy][ix + 1], vb[iy][ix], vb[iy + 1][ix], vb[iy + 1][ix + 1])))
    for ix in range(nx):
        faces_r.append(bm.faces.new((vf[0][ix + 1], vf[0][ix], vb[0][ix], vb[0][ix + 1])))
        faces_r.append(bm.faces.new((vf[ny][ix], vf[ny][ix + 1], vb[ny][ix + 1], vb[ny][ix])))
    for iy in range(ny):
        faces_r.append(bm.faces.new((vf[iy][0], vf[iy + 1][0], vb[iy + 1][0], vb[iy][0])))
        faces_r.append(bm.faces.new((vf[iy + 1][nx], vf[iy][nx], vb[iy][nx], vb[iy + 1][nx])))
    all_faces = faces_f + faces_b + faces_r
    bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    for f in faces_f:
        f.material_index = slot_f
        f.smooth = False
    for f in faces_b + faces_r:
        f.material_index = slot_e
        f.smooth = False


def add_poly_on(
    body: Body,
    pts_xy: list[tuple[float, float]],
    z_off: float,
    thick: float,
    part: str,
    *,
    rot_z_deg: float = 0.0,
    pivot: tuple[float, float] | None = None,
    back_side: bool = False,
) -> None:
    """Flat polygon conformed to `sheet_z`, optionally rotated around `pivot`."""
    bm = body.bm
    slot = _slot(body, part)
    if abs(rot_z_deg) > 1e-4:
        px, py = pivot if pivot else (
            sum(p[0] for p in pts_xy) / len(pts_xy),
            sum(p[1] for p in pts_xy) / len(pts_xy),
        )
        rad = math.radians(rot_z_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        pts_xy = [(px + (x - px) * ca - (y - py) * sa, py + (x - px) * sa + (y - py) * ca) for x, y in pts_xy]
    sgn = -1.0 if back_side else 1.0
    z_base = T * 0.5 + z_off
    front = [bm.verts.new(blender((x, y, sheet_z(x, y) + sgn * (z_base + thick)))) for x, y in pts_xy]
    back = [bm.verts.new(blender((x, y, sheet_z(x, y) + sgn * z_base))) for x, y in pts_xy]
    n = len(pts_xy)
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_rect_on(
    body: Body,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    z_off: float,
    thick: float,
    part: str,
    *,
    rot_z_deg: float = 0.0,
    pivot: tuple[float, float] | None = None,
    back_side: bool = False,
) -> None:
    add_poly_on(
        body,
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
        z_off,
        thick,
        part,
        rot_z_deg=rot_z_deg,
        pivot=pivot,
        back_side=back_side,
    )


def add_disc_on(
    body: Body,
    cx: float,
    cy: float,
    z_off: float,
    thick: float,
    r0: float,
    r1: float,
    part: str,
    sides: int = 16,
    *,
    wavy: float = 0.0,
    back_side: bool = False,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    sgn = -1.0 if back_side else 1.0
    zc = sheet_z(cx, cy)
    z0 = zc + sgn * (T * 0.5 + z_off)
    z1 = zc + sgn * (T * 0.5 + z_off + thick)
    back, front = [], []
    for k in range(sides):
        a = 2 * math.pi * k / sides
        w = 1.0 + wavy * math.sin(a * 6.0)
        back.append(bm.verts.new(blender((cx + r0 * w * math.cos(a), cy + r0 * w * math.sin(a), z0))))
        front.append(bm.verts.new(blender((cx + r1 * w * math.cos(a), cy + r1 * w * math.sin(a), z1))))
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((back[k], back[j], front[j], front[k])))
    faces.append(bm.faces.new(list(reversed(back))))
    faces.append(bm.faces.new(front))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_header_text(mat_cream: bpy.types.Material) -> bpy.types.Object:
    """Bebas Neue 'APPROVED' lettering across the crimson header banner."""
    path = os.path.join(REPO, SIGN_FONT)
    curve = bpy.data.curves.new("approval-title", "FONT")
    curve.font = bpy.data.fonts.load(path, check_existing=True)
    curve.body = "APPROVED"
    curve.size = 0.0175 / 0.7
    curve.space_character = 1.15
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0004
    letters = bpy.data.objects.new("approval-title", curve)
    bpy.context.scene.collection.objects.link(letters)
    mesh = bpy.data.meshes.new_from_object(letters.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(letters)
    bpy.data.curves.remove(curve)
    mesh.materials.append(mat_cream)
    obj = bpy.data.objects.new("approval-title", mesh)
    bpy.context.scene.collection.objects.link(obj)
    ty = H - 0.062
    tz = sheet_z(0.0, ty) + T * 0.5 + 0.0036
    obj.matrix_world = Matrix.Translation(blender((0.0, ty, tz))) @ Matrix.Rotation(math.radians(90), 4, "X")
    return obj


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Gently bowed cream vellum certificate sheet
    add_curved_sheet(body)

    # 2. Double ornamental gold-and-amber border + four bevelled corner diamond flourishes
    m = 0.009
    add_rect_on(body, -HW + m, H - m - 0.004, HW - m, H - m, 0.0004, 0.0016, "gold-deep")
    add_rect_on(body, -HW + m, m, HW - m, m + 0.004, 0.0004, 0.0016, "gold-deep")
    add_rect_on(body, -HW + m, m, -HW + m + 0.004, H - m, 0.0004, 0.0016, "gold-deep")
    add_rect_on(body, HW - m - 0.004, m, HW - m, H - m, 0.0004, 0.0016, "gold-deep")
    for sx in (-1, 1):
        for sy in (0, 1):
            cx = sx * (HW - 0.015)
            cy = (H - 0.015) if sy else 0.015
            add_poly_on(body, [(cx, cy + 0.007), (cx + 0.007, cy), (cx, cy - 0.007), (cx - 0.007, cy)], 0.0008, 0.0018, "gold")

    # 3. Mayoral crest medallion (with 5-point star) + crimson APPROVED header banner
    add_disc_on(body, 0.0, H - 0.031, 0.0006, 0.0028, 0.0145, 0.0130, "gold-deep", sides=12)
    add_disc_on(body, 0.0, H - 0.031, 0.0026, 0.0016, 0.0105, 0.0095, "gold", sides=12)
    star_top = [
        (r * math.cos(math.pi / 2 + k * math.pi / 5), H - 0.031 + r * math.sin(math.pi / 2 + k * math.pi / 5))
        for k in range(10)
        for r in (0.0075 if k % 2 == 0 else 0.0034,)
    ]
    add_poly_on(body, star_top, 0.0038, 0.0014, "wax-red")
    # Crimson banner for Bebas Neue APPROVED lettering + gold rule below
    add_rect_on(body, -0.068, H - 0.075, 0.068, H - 0.049, 0.0006, 0.0022, "wax-red")
    add_rect_on(body, -0.074, H - 0.083, 0.074, H - 0.079, 0.0006, 0.0016, "gold-deep")

    # 4. Formal varied-length decree lines + sweeping calligraphic signature
    lines = [
        (-0.072, 0.068, H - 0.098),
        (-0.072, 0.056, H - 0.113),
        (-0.072, 0.070, H - 0.128),
        (-0.072, 0.034, H - 0.143),
    ]
    for x0, x1, ly in lines:
        add_rect_on(body, x0, ly - 0.0028, x1, ly + 0.0028, 0.0006, 0.0016, "ink")

    # Signature rule + expressive slanted ink signature strokes
    add_rect_on(body, -0.072, 0.088, 0.008, 0.090, 0.0005, 0.0012, "gold-deep")
    add_rect_on(body, -0.068, 0.094, -0.016, 0.098, 0.0008, 0.0018, "ink", rot_z_deg=9.0)
    add_rect_on(body, -0.046, 0.092, 0.006, 0.096, 0.0008, 0.0018, "ink", rot_z_deg=-6.0)
    add_rect_on(body, -0.022, 0.096, 0.012, 0.099, 0.0008, 0.0018, "ink", rot_z_deg=11.0)

    # 5. Angled teal official rubber STAMP on lower-left (bordered double frame + ink bars)
    sx, sy = -0.044, 0.050
    st_rot = 13.0
    add_rect_on(body, sx - 0.036, sy - 0.017, sx + 0.036, sy - 0.013, 0.0008, 0.0020, "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_rect_on(body, sx - 0.036, sy + 0.013, sx + 0.036, sy + 0.017, 0.0008, 0.0020, "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_rect_on(body, sx - 0.036, sy - 0.017, sx - 0.032, sy + 0.017, 0.0008, 0.0020, "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_rect_on(body, sx + 0.032, sy - 0.017, sx + 0.036, sy + 0.017, 0.0008, 0.0020, "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_rect_on(body, sx - 0.025, sy - 0.004, sx + 0.025, sy + 0.005, 0.0010, 0.0022, "stamp", rot_z_deg=st_rot, pivot=(sx, sy))

    # 6. Bold scalloped crimson WAX SEAL on lower-right with twin swallowtail silk ribbons
    wx, wy = 0.045, 0.062
    for sgn, ang in ((-1.0, -16.0), (1.0, 16.0)):
        tail = [
            (wx + sgn * 0.002, wy - 0.002),
            (wx + sgn * 0.019, wy - 0.002),
            (wx + sgn * 0.019, wy - 0.054),
            (wx + sgn * 0.0105, wy - 0.044),
            (wx + sgn * 0.002, wy - 0.054),
        ]
        add_poly_on(body, tail, 0.0012, 0.0028, "ribbon", rot_z_deg=ang, pivot=(wx, wy))
    add_disc_on(body, wx, wy, 0.0020, 0.0085, 0.030, 0.026, "wax-red", sides=18, wavy=0.075)
    add_disc_on(body, wx, wy, 0.0095, 0.0032, 0.020, 0.018, "ribbon", sides=14)
    seal_star = [
        (wx + r * math.cos(math.pi / 2 + k * math.pi / 5), wy + r * math.sin(math.pi / 2 + k * math.pi / 5))
        for k in range(10)
        for r in (0.0125 if k % 2 == 0 else 0.0055,)
    ]
    add_poly_on(body, seal_star, 0.0118, 0.0026, "gold")

    # 7. Clean folded-envelope flap seam & mini wax seal on reverse (-Z face)
    add_poly_on(
        body,
        [(-HW + 0.006, H - 0.006), (HW - 0.006, H - 0.006), (0.0, H - 0.068)],
        0.0004,
        0.0014,
        "cream",
        back_side=True,
    )
    add_disc_on(body, 0.0, H - 0.065, 0.0014, 0.0042, 0.014, 0.012, "wax-red", sides=12, wavy=0.06, back_side=True)

    return body


def main() -> None:
    args = arguments("Build the Mayor's signed approval letter prop (object/mayors-approval).")
    empty_scene()
    body = build()
    obj = body.finish("mayors-approval")
    title = add_header_text(body.materials["cream"])
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    title.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    anchor("anchor_grip", (0.0, 0.125, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.30)


if __name__ == "__main__":
    main()
