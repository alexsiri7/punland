"""The Mayor's signed approval letter prop, object/mayors-approval.
A crisp cream official letter with a gold-trimmed crest header, dark ink signature flourish,
a stamped teal/red official approval mark, and a bold crimson wax seal with twin ribbon tabs.
Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up, +Z front),
with `anchor_grip`.

    blender -b --factory-startup --python art/blender/mayors-approval.py -- \\
        --out frontend/public/models/objects/mayors-approval.glb \\
        [--previews docs/screenshots/blender/mayors-approval]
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
    "cream": "#F0E6D2",       # rich cream vellum letterhead
    "cream-edge": "#D8C9AB",  # paper thickness / subtle backing edge
    "gold": "#E3C58A",        # official mayoral crest & gold rule
    "gold-deep": "#C99A54",   # embossed seal rim
    "wax-red": "#C8483B",     # bold red wax seal
    "ribbon": "#9E2F2A",      # twin crimson ribbon tabs under wax seal
    "stamp": "#3E6B66",       # inked teal-green official rubber stamp box
    "ink": "#26272E",         # body text lines & signature flourish
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_box(
    body: Body,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
    part: str,
    *,
    rot_z_deg: float = 0.0,
    pivot: tuple[float, float] | None = None,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    px, py = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1))
    rad = math.radians(rot_z_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def xf(x: float, y: float, z: float) -> tuple[float, float, float]:
        if abs(rot_z_deg) < 1e-4:
            return (x, y, z)
        dx, dy = x - px, y - py
        return (px + dx * ca - dy * sa, py + dx * sa + dy * ca, z)

    verts = [
        bm.verts.new(blender(xf(x, y, z)))
        for x, y, z in (
            (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
            (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1),
        )
    ]
    faces = [
        bm.faces.new((verts[0], verts[3], verts[2], verts[1])),
        bm.faces.new((verts[4], verts[5], verts[6], verts[7])),
        bm.faces.new((verts[0], verts[1], verts[5], verts[4])),
        bm.faces.new((verts[2], verts[3], verts[7], verts[6])),
        bm.faces.new((verts[0], verts[4], verts[7], verts[3])),
        bm.faces.new((verts[1], verts[2], verts[6], verts[5])),
    ]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_disc_z(
    body: Body,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    r0: float,
    r1: float,
    part: str,
    sides: int = 16,
    *,
    wavy: float = 0.0,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    back = []
    front = []
    for k in range(sides):
        a = 2 * math.pi * k / sides
        w = 1.0 + wavy * math.sin(a * 5.0)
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
        f.smooth = (len(f.verts) == 4)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Standing upright official cream letter sheet (0.20 m x 0.255 m), resting cleanly on y = 0
    hw = 0.100
    h = 0.255
    add_box(body, (-hw, 0.0, -0.0045), (hw, h, 0.0045), "cream")
    # Crisp gold letterhead border frame around front face (+Z)
    zf = 0.0045
    add_box(body, (-hw + 0.010, h - 0.015, zf), (hw - 0.010, h - 0.010, zf + 0.0020), "gold-deep")
    add_box(body, (-hw + 0.010, 0.010, zf), (hw - 0.010, 0.015, zf + 0.0020), "gold-deep")
    add_box(body, (-hw + 0.010, 0.010, zf), (-hw + 0.015, h - 0.010, zf + 0.0020), "gold-deep")
    add_box(body, (hw - 0.015, 0.010, zf), (hw - 0.010, h - 0.010, zf + 0.0020), "gold-deep")

    # 2. Mayoral letterhead crest & title bar at top
    add_disc_z(body, 0.0, h - 0.036, zf, zf + 0.0032, 0.016, 0.014, "gold", sides=12)
    add_box(body, (-0.056, h - 0.064, zf), (0.056, h - 0.056, zf + 0.0024), "wax-red")
    add_box(body, (-0.072, h - 0.072, zf), (0.072, h - 0.069, zf + 0.0020), "gold-deep")

    # 3. Formal letter text lines + sweeping ink signature flourish
    for i, w in enumerate((0.145, 0.135, 0.148, 0.112)):
        ly = h - 0.095 - i * 0.018
        add_box(body, (-0.074, ly - 0.0035, zf), (-0.074 + w, ly + 0.0035, zf + 0.0022), "ink")

    # Bold signed flourish above the stamp/seal zone
    add_box(body, (-0.068, 0.092, zf), (-0.002, 0.097, zf + 0.0024), "ink", rot_z_deg=6.0)
    add_box(body, (-0.052, 0.084, zf), (0.014, 0.088, zf + 0.0024), "ink", rot_z_deg=-4.0)

    # 4. Angled official rubber STAMP mark on lower-left (crisp bordered box + double stamp bars)
    sx, sy = -0.044, 0.054
    st_rot = 14.0
    add_box(body, (sx - 0.036, sy - 0.018, zf), (sx + 0.036, sy - 0.013, zf + 0.0028), "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_box(body, (sx - 0.036, sy + 0.013, zf), (sx + 0.036, sy + 0.018, zf + 0.0028), "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_box(body, (sx - 0.036, sy - 0.018, zf), (sx - 0.031, sy + 0.018, zf + 0.0028), "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_box(body, (sx + 0.031, sy - 0.018, zf), (sx + 0.036, sy + 0.018, zf + 0.0028), "stamp", rot_z_deg=st_rot, pivot=(sx, sy))
    add_box(body, (sx - 0.025, sy - 0.004, zf), (sx + 0.025, sy + 0.005, zf + 0.0030), "stamp", rot_z_deg=st_rot, pivot=(sx, sy))

    # 5. Bold oversized crimson WAX SEAL on lower-right with twin hanging ribbon tabs (pops at 64 px!)
    wx, wy = 0.044, 0.062
    # Twin crimson ribbon tails fanning neatly down behind the seal
    add_box(body, (wx - 0.019, wy - 0.052, zf), (wx - 0.003, wy - 0.002, zf + 0.0030), "ribbon", rot_z_deg=-15.0, pivot=(wx, wy))
    add_box(body, (wx + 0.003, wy - 0.050, zf), (wx + 0.019, wy - 0.002, zf + 0.0030), "ribbon", rot_z_deg=15.0, pivot=(wx, wy))
    # Organic scalloped red wax outer blob + inner stamped ring + raised gold monogram dot
    add_disc_z(body, wx, wy, zf + 0.001, zf + 0.011, 0.031, 0.027, "wax-red", sides=16, wavy=0.07)
    add_disc_z(body, wx, wy, zf + 0.010, zf + 0.014, 0.020, 0.018, "ribbon", sides=14)
    add_disc_z(body, wx, wy, zf + 0.013, zf + 0.016, 0.010, 0.008, "gold", sides=10)

    # 6. Clean folded-envelope seam detail on reverse (-Z face)
    zb = -0.0045
    add_box(body, (-hw + 0.012, h - 0.055, zb - 0.0016), (hw - 0.012, h - 0.050, zb), "cream-edge")
    add_disc_z(body, 0.0, h - 0.052, zb - 0.005, zb, 0.016, 0.018, "wax-red", sides=12)

    return body


def main() -> None:
    args = arguments("Build the Mayor's signed approval letter prop (object/mayors-approval).")
    empty_scene()
    obj = build().finish("mayors-approval")
    anchor("anchor_grip", (0.0, 0.125, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(obj, args.previews, 0.30)


if __name__ == "__main__":
    main()
