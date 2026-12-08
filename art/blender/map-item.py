"""The folded street map prop, object/map: the tourist map of Punland Paws picks up at the coach
station (items.json: map). Concertina tri-fold parchment panels with a teal cover flap, Bebas Neue
"MAP" header, winding river, golden High Street artery, city blocks, compass rose, and a turned
crimson destination pushpin. Built from scratch every run, <= 2,000 tris, origin at base centre
(y = 0), glTF axes (+Y up, +Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/map-item.py -- \\
        --out frontend/public/models/objects/map.glb \\
        [--previews docs/screenshots/blender/map-item]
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

# STYLE.md indie-dusk palette
COLOURS = {
    "paper": "#EBE1CB",        # Warm parchment map interior
    "paper-back": "#D2C2A2",   # Folded backing / reverse parchment
    "cover": "#2E5B56",        # Deep teal tourist map cover
    "road": "#5E5A62",         # STYLE.md Pavement: street grid
    "high-street": "#E8B566",  # STYLE.md Window glow: High Street main road
    "park": "#3E5E44",         # STYLE.md Leaf: city park green
    "water": "#4A6F8A",        # Dusk river blue
    "ink": "#2A1C1A",          # STYLE.md Ink: landmark silhouettes & compass
    "pin-red": "#C8483B",      # STYLE.md Poster red: destination pushpin
    "pin-gold": "#E3C58A",     # STYLE.md Sign gold: title lettering & pin collar
    "pin-metal": "#A9A6B2",    # Steel pin shaft
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_quad_slab(
    body: Body,
    pts: list[tuple[float, float, float]],
    thickness: float,
    part: str,
    back_part: str | None = None,
) -> None:
    """Extrudes a 4-point panel along its approximate normal by `thickness`."""
    bm = body.bm
    slot = _slot(body, part)
    slot_back = _slot(body, back_part) if back_part else slot
    p0, p1, p2, p3 = [blender(p) for p in pts]
    normal = (p1 - p0).cross(p3 - p0).normalized() * (thickness * 0.5)
    front = [bm.verts.new(p + normal) for p in (p0, p1, p2, p3)]
    back = [bm.verts.new(p - normal) for p in (p0, p1, p2, p3)]
    f_front = bm.faces.new(front)
    f_back = bm.faces.new(list(reversed(back)))
    rim = []
    for i in range(4):
        j = (i + 1) % 4
        rim.append(bm.faces.new((front[i], front[j], back[j], back[i])))
    faces = [f_front, f_back, *rim]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False
    f_back.material_index = slot_back


def add_panel_poly(
    body: Body,
    panel_pt_fn,
    uv_pts: list[tuple[float, float]],
    part: str,
    off: float,
    thick: float = 0.0018,
) -> None:
    """Flat extruded polygon on a map panel."""
    bm = body.bm
    slot = _slot(body, part)
    front = [bm.verts.new(blender(panel_pt_fn(u, v, off + thick))) for u, v in uv_pts]
    back = [bm.verts.new(blender(panel_pt_fn(u, v, off))) for u, v in uv_pts]
    n = len(uv_pts)
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_panel_ribbon(
    body: Body,
    panel_pt_fn,
    uv_path: list[tuple[float, float]],
    width_u: float,
    part: str,
    off: float,
    thick: float = 0.0018,
    aspect: float = 0.45,
) -> None:
    """Multi-segment winding strip (river, road) along a 2D (u, v) polyline on a panel."""
    hw = width_u * 0.5
    for (u0, v0), (u1, v1) in zip(uv_path, uv_path[1:]):
        du = (u1 - u0) * aspect
        dv = v1 - v0
        ln = math.hypot(du, dv) or 1.0
        nu = -dv / ln / aspect
        nv = du / ln
        # Slight overlap along segment to prevent gaps at bends
        eu = (u1 - u0) * 0.08
        ev = (v1 - v0) * 0.08
        pts = [
            (u0 - eu - nu * hw, v0 - ev - nv * hw),
            (u1 + eu - nu * hw, v1 + ev - nv * hw),
            (u1 + eu + nu * hw, v1 + ev + nv * hw),
            (u0 - eu + nu * hw, v0 - ev + nv * hw),
        ]
        add_panel_poly(body, panel_pt_fn, pts, part, off, thick)


def add_pushpin(body: Body, base_pt: tuple[float, float, float], normal: tuple[float, float, float]) -> None:
    """Miniature turned hourglass pushpin (echoing object/map-pin) stuck cleanly into the map."""
    bm = body.bm
    axis = Vector(normal).normalized()
    up_ref = Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))
    u_vec = axis.cross(up_ref).normalized()
    v_vec = axis.cross(u_vec).normalized()
    origin = Vector(base_pt)

    def add_lathe_axis(prof: list[tuple[float, float]], part: str, sides: int = 10) -> None:
        slot = _slot(body, part)
        rings = []
        for dist, r in prof:
            c = origin + axis * dist
            if r <= 1e-6:
                rings.append([bm.verts.new(blender(tuple(c)))])
            else:
                rings.append([
                    bm.verts.new(blender(tuple(c + (u_vec * math.cos(2 * math.pi * k / sides) + v_vec * math.sin(2 * math.pi * k / sides)) * r)))
                    for k in range(sides)
                ])
        faces = []
        for r0, r1 in zip(rings, rings[1:]):
            n = max(len(r0), len(r1))
            for k in range(n):
                j = (k + 1) % n
                if len(r0) == 1:
                    faces.append(bm.faces.new((r0[0], r1[j], r1[k])))
                elif len(r1) == 1:
                    faces.append(bm.faces.new((r0[k], r0[j], r1[0])))
                else:
                    faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.material_index = slot
            f.smooth = False

    # Steel shaft + gold ferrule + hourglass crimson pushpin head + gold crown dot
    add_lathe_axis([(0.0, 0.0012), (0.011, 0.0018)], "pin-metal", sides=6)
    add_lathe_axis([(0.010, 0.0020), (0.013, 0.0048), (0.014, 0.0052)], "pin-gold", sides=10)
    add_lathe_axis([
        (0.0135, 0.0052),
        (0.0155, 0.0092),
        (0.0180, 0.0086),
        (0.0220, 0.0052),
        (0.0265, 0.0062),
        (0.0295, 0.0105),
        (0.0320, 0.0108),
        (0.0335, 0.0080),
        (0.0340, 0.0),
    ], "pin-red", sides=12)
    add_lathe_axis([(0.0332, 0.0058), (0.0352, 0.0042), (0.0358, 0.0)], "pin-gold", sides=8)


def add_cover_lettering(panel_a, panel_b, h: float, mat_gold: bpy.types.Material) -> bpy.types.Object:
    """Bebas Neue 'MAP' title on the left cover panel header."""
    path = os.path.join(REPO, SIGN_FONT)
    curve = bpy.data.curves.new("map-title", "FONT")
    curve.font = bpy.data.fonts.load(path, check_existing=True)
    curve.body = "MAP"
    curve.size = 0.024 / 0.7
    curve.space_character = 1.18
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0005
    letters = bpy.data.objects.new("map-title", curve)
    bpy.context.scene.collection.objects.link(letters)
    mesh = bpy.data.meshes.new_from_object(letters.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(letters)
    bpy.data.curves.remove(curve)
    mesh.materials.append(mat_gold)
    obj = bpy.data.objects.new("map-title", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Align text flat onto panel 0's front face at u=0.50, v=0.80
    dx = panel_b[0] - panel_a[0]
    dz = panel_b[2] - panel_a[2]
    ln = math.hypot(dx, dz)
    nx, nz = -dz / ln, dx / ln
    if nz < 0:
        nx, nz = -nx, -nz
    cx = 0.5 * (panel_a[0] + panel_b[0]) + nx * 0.0074
    cy = h * 0.805
    cz = 0.5 * (panel_a[2] + panel_b[2]) + nz * 0.0074
    yaw = math.atan2(nx, nz)  # glTF +Y rotation facing (nx, 0, nz)
    # In Blender: text lies in XY facing +Z; rotate +90 X to face Blender -Y (glTF +Z), then yaw about Blender +Z
    obj.matrix_world = (
        Matrix.Translation(blender((cx, cy, cz)))
        @ Matrix.Rotation(yaw, 4, "Z")
        @ Matrix.Rotation(math.radians(90), 4, "X")
    )
    return obj


def build() -> tuple[Body, tuple, tuple, float]:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Three standing accordion-folded map panels resting cleanly on y = 0.
    h = 0.21
    y0, y1 = 0.0, h
    panels = [
        ((-0.132, y0, 0.022), (-0.044, y0, -0.020), (-0.044, y1, -0.020), (-0.132, y1, 0.022), "cover", "cover"),
        ((-0.044, y0, -0.020), (0.044, y0, 0.022), (0.044, y1, 0.022), (-0.044, y1, -0.020), "paper", "paper-back"),
        ((0.044, y0, 0.022), (0.132, y0, -0.020), (0.132, y1, -0.020), (0.044, y1, 0.022), "paper", "paper-back"),
    ]
    for a, b, c, d, part, back_part in panels:
        add_quad_slab(body, [a, b, c, d], 0.0048, part, back_part=back_part)

    # Crisp bevelled crease spines joining the folds cleanly
    for cx, cz, part in ((-0.044, -0.020, "cover"), (0.044, 0.022, "paper-back")):
        add_quad_slab(
            body,
            [(cx - 0.003, y0, cz), (cx + 0.003, y0, cz), (cx + 0.003, y1, cz), (cx - 0.003, y1, cz)],
            0.0054,
            part,
        )

    def make_panel_pt(p_idx: int):
        a, b = panels[p_idx][0], panels[p_idx][1]
        dx, dz = b[0] - a[0], b[2] - a[2]
        ln = math.hypot(dx, dz)
        nx, nz = -dz / ln, dx / ln
        if nz < 0:
            nx, nz = -nx, -nz

        def pt(u: float, v: float, off: float = 0.0036) -> tuple[float, float, float]:
            return (a[0] + dx * u + nx * off, y0 + h * v, a[2] + dz * u + nz * off)

        return pt, (nx, 0.0, nz)

    p0, _ = make_panel_pt(0)
    p1, n1 = make_panel_pt(1)
    p2, _ = make_panel_pt(2)

    def rect_uv(u0, v0, u1, v1):
        return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    # --- Panel 0: Styled teal tourist cover with inset parchment map preview & gold header border ---
    add_panel_poly(body, p0, rect_uv(0.06, 0.06, 0.94, 0.94), "pin-gold", off=0.0026, thick=0.0014)
    add_panel_poly(body, p0, rect_uv(0.10, 0.09, 0.90, 0.91), "cover", off=0.0036, thick=0.0014)
    # Inset parchment lower map window on cover
    add_panel_poly(body, p0, rect_uv(0.12, 0.11, 0.88, 0.67), "paper", off=0.0044, thick=0.0014)
    add_panel_poly(body, p0, rect_uv(0.14, 0.70, 0.86, 0.725), "pin-gold", off=0.0046, thick=0.0012)
    # Cover mini-map details: green park + winding gold High Street + crossroads
    add_panel_poly(body, p0, [(0.16, 0.15), (0.50, 0.15), (0.56, 0.34), (0.44, 0.44), (0.16, 0.40)], "park", off=0.0054, thick=0.0012)
    add_panel_ribbon(body, p0, [(0.14, 0.46), (0.48, 0.50), (0.88, 0.54)], 0.065, "high-street", off=0.0056, thick=0.0014)
    add_panel_ribbon(body, p0, [(0.62, 0.12), (0.64, 0.66)], 0.050, "road", off=0.0054, thick=0.0012)

    # --- Panel 1 (Centre): Winding river, High Street gold artery, park, dotted trail & destination pin ---
    # Winding dusk-blue river across lower left -> centre
    add_panel_ribbon(body, p1, [(0.04, 0.16), (0.34, 0.24), (0.62, 0.20), (0.96, 0.28)], 0.11, "water", off=0.0026, thick=0.0014)
    # Park polygon upper right
    add_panel_poly(body, p1, [(0.58, 0.62), (0.92, 0.64), (0.90, 0.88), (0.64, 0.86)], "park", off=0.0026, thick=0.0014)
    # Secondary streets
    add_panel_ribbon(body, p1, [(0.42, 0.06), (0.46, 0.54), (0.42, 0.92)], 0.065, "road", off=0.0032, thick=0.0014)
    add_panel_ribbon(body, p1, [(0.12, 0.34), (0.18, 0.84)], 0.045, "road", off=0.0032, thick=0.0012)
    # Golden High Street artery
    add_panel_ribbon(body, p1, [(0.02, 0.52), (0.46, 0.54), (0.98, 0.50)], 0.085, "high-street", off=0.0036, thick=0.0016)
    # Tiny dark ink landmark blocks (Three Crows pub & buildings)
    for bx, by, bw, bh in ((0.24, 0.60, 0.12, 0.08), (0.58, 0.36, 0.14, 0.08), (0.22, 0.36, 0.10, 0.07)):
        add_panel_poly(body, p1, rect_uv(bx, by, bx + bw, by + bh), "ink", off=0.0038, thick=0.0014)

    # --- Panel 2 (Right): River bend, High Street continuation, compass rose in top-right ---
    add_panel_ribbon(body, p2, [(0.02, 0.28), (0.42, 0.22), (0.76, 0.32), (0.94, 0.18)], 0.11, "water", off=0.0026, thick=0.0014)
    add_panel_poly(body, p2, [(0.08, 0.66), (0.42, 0.64), (0.38, 0.88), (0.10, 0.86)], "park", off=0.0026, thick=0.0014)
    add_panel_ribbon(body, p2, [(0.46, 0.08), (0.44, 0.88)], 0.060, "road", off=0.0032, thick=0.0014)
    add_panel_ribbon(body, p2, [(0.02, 0.50), (0.46, 0.50), (0.90, 0.44)], 0.080, "high-street", off=0.0036, thick=0.0016)
    # Crisp 4-point compass rose in upper-right corner of Panel 2
    cu, cv = 0.72, 0.78
    compass = []
    for k in range(8):
        ang = math.pi / 2 + k * math.pi / 4
        r = 0.14 if k % 2 == 0 else 0.045
        compass.append((cu + r * math.cos(ang), cv + r * 0.46 * math.sin(ang)))
    add_panel_poly(body, p2, compass, "ink", off=0.0038, thick=0.0014)
    # Dotted red tourist route markers
    for du, dv in ((0.16, 0.49), (0.30, 0.49), (0.58, 0.48), (0.72, 0.46)):
        add_panel_poly(body, p2, rect_uv(du - 0.03, dv - 0.015, du + 0.03, dv + 0.015), "pin-red", off=0.0046, thick=0.0012)

    # Reverse-side subtle tourist brochure stripe on back cover (Panel 2 back -> visible from rear)
    # Turned crimson destination pushpin stuck into Panel 1's High Street crossroads!
    pin_origin = p1(0.47, 0.54, off=0.0048)
    # Tilt pin slightly upward for jaunty hand-pushed silhouette
    pin_dir = (n1[0], 0.22, n1[2])
    add_pushpin(body, pin_origin, pin_dir)

    return body, panels[0][0], panels[0][1], h


def main() -> None:
    args = arguments("Build the folded street map prop (object/map).")
    empty_scene()
    body, p0a, p0b, h = build()
    obj = body.finish("map")
    title = add_cover_lettering(p0a, p0b, h, body.materials["pin-gold"])
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    title.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    anchor("anchor_grip", (0.0, 0.10, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.30)


if __name__ == "__main__":
    main()
