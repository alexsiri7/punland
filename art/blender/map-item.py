"""The folded street map prop, object/map: the tourist map of Punland Paws picks up at the coach
station (items.json: map). Concertina tri-fold parchment panels with roads, river, park, and a
crimson destination pin. Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0).

    blender -b --factory-startup --python art/blender/map-item.py -- \\
        --out frontend/public/models/objects/map.glb \\
        [--previews docs/screenshots/blender/map-item]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import ground, stage, turnaround

COLOURS = {
    "paper": "#F0E4CC",
    "paper-back": "#D8C6A6",
    "road": "#5A5563",
    "high-street": "#E8B55A",
    "park": "#557D5E",
    "water": "#527B96",
    "pin-red": "#C83F38",
    "pin-metal": "#C9B99B",
    "cover": "#2E5B56",
}


def add_quad_slab(body: Body, pts: list[tuple[float, float, float]], thickness: float, part: str) -> None:
    """Extrudes a 4-point panel along its approximate normal by `thickness`."""
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    p0, p1, p2, p3 = [blender(p) for p in pts]
    normal = (p1 - p0).cross(p3 - p0).normalized() * (thickness * 0.5)
    front = [bm.verts.new(p + normal) for p in (p0, p1, p2, p3)]
    back = [bm.verts.new(p - normal) for p in (p0, p1, p2, p3)]
    faces = [
        bm.faces.new(front),
        bm.faces.new(list(reversed(back))),
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(bm.faces.new((front[i], front[j], back[j], back[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_sphere(body: Body, centre: tuple[float, float, float], r: float, part: str, u: int = 10, v: int = 6) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    ret = bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    c = blender(centre)
    for vert in ret["verts"]:
        vert.co += c
    for f in bm.faces:
        if all(vert in ret["verts"] for vert in f.verts):
            f.material_index = slot
            f.smooth = True


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # Three standing accordion-folded map panels resting cleanly on y = 0.
    h = 0.21
    y0, y1 = 0.0, h
    # Left panel: (-0.135, z=0.022) -> (-0.045, z=-0.020)
    # Centre panel: (-0.045, z=-0.020) -> (0.045, z=0.022)
    # Right panel: (0.045, z=0.022) -> (0.135, z=-0.020)
    panels = [
        ((-0.132, y0, 0.022), (-0.044, y0, -0.020), (-0.044, y1, -0.020), (-0.132, y1, 0.022), "cover"),
        ((-0.044, y0, -0.020), (0.044, y0, 0.022), (0.044, y1, 0.022), (-0.044, y1, -0.020), "paper"),
        ((0.044, y0, 0.022), (0.132, y0, -0.020), (0.132, y1, -0.020), (0.044, y1, 0.022), "paper"),
    ]
    for a, b, c, d, part in panels:
        add_quad_slab(body, [a, b, c, d], 0.0045, part)

    # Inset parchment face on left panel so all three panels read as a map inside a teal cover.
    def panel_pt(a, b, u, v, off=0.0038):
        x = a[0] + (b[0] - a[0]) * u
        z = a[2] + (b[2] - a[2]) * u
        dx, dz = b[0] - a[0], b[2] - a[2]
        ln = math.hypot(dx, dz)
        nx, nz = -dz / ln, dx / ln
        if nz < 0:
            nx, nz = -nx, -nz
        return (x + nx * off, y0 + h * v, z + nz * off)

    def add_strip(p_idx, u0, v0, u1, v1, part, off=0.0042, thick=0.0022):
        a, b = panels[p_idx][0], panels[p_idx][1]
        pts = [
            panel_pt(a, b, u0, v0, off),
            panel_pt(a, b, u1, v0, off),
            panel_pt(a, b, u1, v1, off),
            panel_pt(a, b, u0, v1, off),
        ]
        add_quad_slab(body, pts, thick, part)

    # Front parchment margin on left cover panel + title header stripe
    add_strip(0, 0.08, 0.08, 0.92, 0.92, "paper", off=0.0036, thick=0.0020)
    add_strip(0, 0.14, 0.74, 0.86, 0.86, "cover", off=0.0052, thick=0.0018)
    add_strip(0, 0.22, 0.78, 0.78, 0.82, "high-street", off=0.0064, thick=0.0015)

    # Map features across the three panels: park block, river bend, High Street gold artery, crossroads
    add_strip(0, 0.14, 0.16, 0.52, 0.44, "park", off=0.0050, thick=0.0018)
    add_strip(0, 0.56, 0.14, 0.92, 0.26, "road", off=0.0050, thick=0.0018)
    add_strip(0, 0.42, 0.46, 0.92, 0.56, "high-street", off=0.0052, thick=0.0020)

    add_strip(1, 0.04, 0.48, 0.96, 0.58, "high-street", off=0.0042, thick=0.0022)
    add_strip(1, 0.42, 0.10, 0.54, 0.90, "road", off=0.0040, thick=0.0020)
    add_strip(1, 0.10, 0.12, 0.36, 0.40, "water", off=0.0038, thick=0.0018)
    add_strip(1, 0.62, 0.64, 0.90, 0.86, "park", off=0.0038, thick=0.0018)

    add_strip(2, 0.04, 0.48, 0.88, 0.58, "high-street", off=0.0042, thick=0.0022)
    add_strip(2, 0.36, 0.12, 0.48, 0.88, "road", off=0.0040, thick=0.0020)
    add_strip(2, 0.56, 0.14, 0.88, 0.38, "water", off=0.0038, thick=0.0018)

    # Tiny sculpted red destination pin stuck into the centre panel intersection
    pin_base = panel_pt(panels[1][0], panels[1][1], 0.50, 0.56, off=0.006)
    pin_head = panel_pt(panels[1][0], panels[1][1], 0.50, 0.60, off=0.022)
    add_sphere(body, pin_base, 0.004, "pin-metal", u=8, v=5)
    add_sphere(body, pin_head, 0.011, "pin-red", u=10, v=6)

    return body


def main() -> None:
    args = arguments("Build the folded street map prop (object/map).")
    empty_scene()
    obj = build().finish("map")
    anchor("anchor_grip", (0.0, 0.10, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.32)


if __name__ == "__main__":
    main()
