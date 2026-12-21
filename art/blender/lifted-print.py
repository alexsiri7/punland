"""Bark's paw print lifted in icing sugar on a strip of police tape, object/lifted-print:
a curved, gently wavy torn strip of yellow-and-black POLICE tape (matching `police-tape.py` style
with Bebas Neue lettering and black hazard bars) with an unmistakable white sugar-dusted 4-toed
canine paw print and sharp claw impressions lifted cleanly onto its front face.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/lifted-print.py -- \\
        --out frontend/public/models/objects/lifted-print.glb \\
        [--previews docs/screenshots/blender/lifted-print]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, placed, rest
from lib.scene import REPO, SIGN_FONT

COLOURS = {
    "tape": "#EBC23A",        # signal yellow matching police-tape.py
    "tape-back": "#CFA42B",   # subtly warmer adhesive underside of the tape strip
    "ink": "#1C1D22",         # STYLE.md UI ground: POLICE lettering, bars & dark lift backdrop
    "sugar": "#FAF7F0",       # bright snowy icing-sugar paw print core
    "sugar-dust": "#E4DDD0",  # soft outer icing-sugar dusting specks
}

#: Tape strip dimensions (metres): wide enough for an instantly readable dog paw print in a 128px bag tile.
LENGTH = 0.296
HEIGHT = 0.124
THICK = 0.0036
CENTRE_Y = 0.072


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _tape_surface(u: float, v: float) -> tuple[Vector, Vector, Vector, Vector]:
    """Point and local tangent frame `(p, tangent_u, up_v, front_n)` on the gently wavy curved
    police-tape strip: `u in [-LENGTH/2, LENGTH/2]`, `v in [-HEIGHT/2, HEIGHT/2]`.
    Tilted slightly backward so it sits naturally upright and catches the upper-left key light."""
    t = u / (LENGTH * 0.5)  # -1 .. +1
    # Gentle natural S-wave along X plus a soft bow forward in the middle for the paw print.
    z_wave = 0.011 * math.cos(t * math.pi * 0.72) + 0.008 * math.sin(t * math.pi * 1.15)
    # Slight vertical undulation along the strip so it feels like flexible plastic tape.
    y_wave = 0.005 * math.sin(t * math.pi * 0.95 + 0.3)
    # Slight backward lean (10 deg) so the front face opens toward the inventory/elevated camera.
    tilt = math.radians(10.0)
    y_base = CENTRE_Y + y_wave + v * math.cos(tilt)
    z_base = z_wave - v * math.sin(tilt)
    p = Vector((u, y_base, z_base))

    # Numerical derivatives for clean tangent/normal frame.
    eps = 1e-4
    t2 = (u + eps) / (LENGTH * 0.5)
    dz = (0.011 * math.cos(t2 * math.pi * 0.72) + 0.008 * math.sin(t2 * math.pi * 1.15)) - z_wave
    dy = (0.005 * math.sin(t2 * math.pi * 0.95 + 0.3)) - y_wave
    tu = Vector((eps, dy, dz)).normalized()
    tv = Vector((0.0, math.cos(tilt), -math.sin(tilt))).normalized()
    front = tu.cross(tv).normalized()
    if front.z < 0:
        front = -front
    tv = front.cross(tu).normalized()
    return p, tu, tv, front


def build_tape_ribbon(body: Body) -> None:
    """Wavy yellow police-tape ribbon with crisp jagged torn ends and distinct adhesive back."""
    bm = body.bm
    slot_front = _slot(body, "tape")
    slot_back = _slot(body, "tape-back")

    u_segs = 18
    # Torn jagged profile across height (v_frac in [-1, 1]) at the left and right ends.
    v_fracs = (-1.0, -0.60, -0.20, 0.20, 0.60, 1.0)
    jag_left = (0.000, -0.008, 0.005, -0.006, 0.007, -0.003)
    jag_right = (0.004, -0.006, 0.007, -0.005, 0.006, -0.002)

    front_grid = []
    back_grid = []
    ht = THICK * 0.5

    for i in range(u_segs + 1):
        s = i / u_segs
        u0 = -LENGTH * 0.5 + LENGTH * s
        col_f = []
        col_b = []
        for j, vf in enumerate(v_fracs):
            v = vf * (HEIGHT * 0.5)
            u = u0
            if i == 0:
                u += jag_left[j]
            elif i == u_segs:
                u += jag_right[j]
            p, _, _, front = _tape_surface(u, v)
            col_f.append(bm.verts.new(blender(tuple(p + front * ht))))
            col_b.append(bm.verts.new(blender(tuple(p - front * ht))))
        front_grid.append(col_f)
        back_grid.append(col_b)

    faces_f = []
    faces_b = []
    nv = len(v_fracs)
    for i in range(u_segs):
        for j in range(nv - 1):
            ff = bm.faces.new((front_grid[i][j], front_grid[i + 1][j], front_grid[i + 1][j + 1], front_grid[i][j + 1]))
            ff.material_index = slot_front
            ff.smooth = False
            faces_f.append(ff)

            fb = bm.faces.new((back_grid[i][j], back_grid[i][j + 1], back_grid[i + 1][j + 1], back_grid[i + 1][j]))
            fb.material_index = slot_back
            fb.smooth = False
            faces_b.append(fb)

        # Top and bottom edges
        ft = bm.faces.new((front_grid[i][-1], front_grid[i + 1][-1], back_grid[i + 1][-1], back_grid[i][-1]))
        ft.material_index = slot_front
        ft.smooth = False
        faces_f.append(ft)
        fbot = bm.faces.new((back_grid[i][0], back_grid[i + 1][0], front_grid[i + 1][0], front_grid[i][0]))
        fbot.material_index = slot_front
        fbot.smooth = False
        faces_f.append(fbot)

    # Torn left & right end caps
    for j in range(nv - 1):
        fl = bm.faces.new((back_grid[0][j], front_grid[0][j], front_grid[0][j + 1], back_grid[0][j + 1]))
        fl.material_index = slot_front
        fl.smooth = False
        faces_f.append(fl)
        fr = bm.faces.new((front_grid[-1][j], back_grid[-1][j], back_grid[-1][j + 1], front_grid[-1][j + 1]))
        fr.material_index = slot_front
        fr.smooth = False
        faces_f.append(fr)

    bmesh.ops.recalc_face_normals(bm, faces=faces_f + faces_b)


def _add_surface_strip(
    body: Body,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    part: str,
    lift: float = 0.0010,
    steps: int = 8,
) -> None:
    """Flat graphic band hugging the curved front face of the tape."""
    bm = body.bm
    slot = _slot(body, part)
    ht = THICK * 0.5 + lift
    lo_v = []
    hi_v = []
    for i in range(steps + 1):
        u = u0 + (u1 - u0) * i / steps
        p0, _, _, f0 = _tape_surface(u, v0)
        p1, _, _, f1 = _tape_surface(u, v1)
        lo_v.append(bm.verts.new(blender(tuple(p0 + f0 * ht))))
        hi_v.append(bm.verts.new(blender(tuple(p1 + f1 * ht))))
    for i in range(steps):
        f = bm.faces.new((lo_v[i], lo_v[i + 1], hi_v[i + 1], hi_v[i]))
        f.normal_update()
        # glTF +Z is Blender -Y
        if f.normal.y > 0:
            f.normal_flip()
        f.material_index = slot
        f.smooth = False


def build_police_graphics(body: Body) -> None:
    """Black top/bottom tape borders, central dark evidence band (so the white sugar paw print
    pops dramatically!), and Bebas Neue 'POLICE' lettering on the flanks."""
    # Bold black top & bottom hazard border stripes running full length of the tape.
    _add_surface_strip(body, -LENGTH * 0.46, LENGTH * 0.46, HEIGHT * 0.36, HEIGHT * 0.46, "ink", lift=0.0009, steps=12)
    _add_surface_strip(body, -LENGTH * 0.46, LENGTH * 0.46, -HEIGHT * 0.46, -HEIGHT * 0.36, "ink", lift=0.0009, steps=12)

    # Dark black central ink block right behind the paw print so the snowy-white sugar print has
    # unmistakable figure-ground contrast even in the 128px inventory tile!
    _add_surface_strip(body, -0.052, 0.052, -0.044, 0.044, "ink", lift=0.0010, steps=8)

    # Crisp Bebas Neue 'POLICE' printed vertically-centred on the left and right yellow flanks.
    path = os.path.join(REPO, SIGN_FONT)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{SIGN_FONT} is missing: run `npm ci` in frontend/ first")
    font = bpy.data.fonts.load(path, check_existing=True)

    for text, u_centre in (("POLICE", -0.098), ("LINE", 0.095)):
        curve = bpy.data.curves.new(text, "FONT")
        curve.font = font
        curve.body = text
        curve.size = 0.025 / 0.7
        curve.space_character = 1.04
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.resolution_u = 1
        obj = bpy.data.objects.new(text, curve)
        bpy.context.scene.collection.objects.link(obj)
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(obj)
        bpy.data.curves.remove(curve)

        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(mesh)
        bmesh.ops.dissolve_limit(bm_tmp, angle_limit=math.radians(12.0), verts=bm_tmp.verts, edges=bm_tmp.edges)
        bm_tmp.to_mesh(mesh)
        bm_tmp.free()

        bm = body.bm
        slot = _slot(body, "ink")
        ht = THICK * 0.5 + 0.0012
        made = []
        for v in mesh.vertices:
            p, _, _, front = _tape_surface(u_centre + v.co.x, v.co.y)
            made.append(bm.verts.new(blender(tuple(p + front * ht))))
        for poly in mesh.polygons:
            f = bm.faces.new([made[i] for i in poly.vertices])
            f.normal_update()
            if f.normal.y > 0:
                f.normal_flip()
            f.material_index = slot
            f.smooth = False
        bpy.data.meshes.remove(mesh)


def _add_paw_pad_on_tape(
    body: Body,
    outline_uv: list[tuple[float, float]],
    part: str,
    base_lift: float = 0.0016,
    dome_rise: float = 0.0042,
) -> None:
    """Raised faceted sugar-dust pad conforming to the curved tape surface."""
    bm = body.bm
    slot = _slot(body, part)
    ht = THICK * 0.5 + base_lift
    cu = sum(u for u, _ in outline_uv) / len(outline_uv)
    cv = sum(v for _, v in outline_uv) / len(outline_uv)

    rim = []
    crown = []
    for u, v in outline_uv:
        p, _, _, front = _tape_surface(u, v)
        rim.append(bm.verts.new(blender(tuple(p + front * ht))))
        iu = cu + (u - cu) * 0.58
        iv = cv + (v - cv) * 0.58
        pi, _, _, fi = _tape_surface(iu, iv)
        crown.append(bm.verts.new(blender(tuple(pi + fi * (ht + dome_rise)))))

    faces = []
    n = len(outline_uv)
    for k in range(n):
        j = (k + 1) % n
        faces.append(bm.faces.new((rim[k], rim[j], crown[j], crown[k])))
    faces.append(bm.faces.new(crown))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def _oval_uv(cu: float, cv: float, ru: float, rv: float, tilt_deg: float, sides: int = 8) -> list[tuple[float, float]]:
    a = math.radians(tilt_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for k in range(sides):
        t = 2.0 * math.pi * k / sides
        x = ru * math.cos(t)
        y = rv * math.sin(t)
        pts.append((cu + x * ca - y * sa, cv + x * sa + y * ca))
    return pts


def build_sugar_paw_print(body: Body) -> None:
    """Super-readable snowy-white icing-sugar 4-toed dog paw print + 4 distinct sharp claw
    impressions + scattered sugar-dust flecks lifted right onto the centre of the tape!"""
    # 1. Main canine metacarpal heel pad (classic rounded-triangle / twin-lobed dog pad).
    main_pad = [
        (0.000, 0.006),
        (0.015, 0.001),
        (0.025, -0.012),
        (0.022, -0.028),
        (0.009, -0.033),
        (0.000, -0.028),
        (-0.009, -0.033),
        (-0.022, -0.028),
        (-0.025, -0.012),
        (-0.015, 0.001),
    ]
    _add_paw_pad_on_tape(body, main_pad, "sugar", base_lift=0.0016, dome_rise=0.0040)

    # 2. Four distinct canine toe pads arranged in an arched fan above the main pad
    #    (middle two slightly higher/closer, outer two angled slightly outward).
    toes = (
        (-0.033, 0.006, 0.0085, 0.0125, 22.0),   # far-left toe
        (-0.012, 0.020, 0.0090, 0.0135, 8.0),    # inner-left toe
        (0.012, 0.020, 0.0090, 0.0135, -8.0),    # inner-right toe
        (0.033, 0.006, 0.0085, 0.0125, -22.0),   # far-right toe
    )
    for cu, cv, ru, rv, tilt in toes:
        _add_paw_pad_on_tape(body, _oval_uv(cu, cv, ru, rv, tilt, sides=8), "sugar", base_lift=0.0016, dome_rise=0.0038)

        # Sharp triangular dog claw mark perched right above each toe! (Cats retract claws; dogs leave marks!)
        rad = math.radians(tilt)
        dx, dy = -math.sin(rad), math.cos(rad)
        px, py = math.cos(rad), math.sin(rad)
        base_u = cu + dx * (rv + 0.0022)
        base_v = cv + dy * (rv + 0.0022)
        claw_w = 0.0036
        claw_h = 0.0095
        claw_pts = [
            (base_u - px * claw_w, base_v - py * claw_w),
            (base_u + px * claw_w, base_v + py * claw_w),
            (base_u + dx * claw_h, base_v + dy * claw_h),
        ]
        _add_paw_pad_on_tape(body, claw_pts, "sugar", base_lift=0.0016, dome_rise=0.0028)

    # 3. Scattered powdered icing-sugar flecks dusted lightly around the lifted print.
    for su, sv, sr in (
        (-0.044, -0.016, 0.0034),
        (0.045, -0.018, 0.0032),
        (-0.024, 0.034, 0.0026),
        (0.026, 0.033, 0.0028),
        (0.000, 0.038, 0.0025),
        (-0.048, 0.022, 0.0028),
        (0.046, 0.020, 0.0030),
        (0.032, -0.034, 0.0026),
        (-0.034, -0.032, 0.0028),
    ):
        _add_paw_pad_on_tape(body, _oval_uv(su, sv, sr, sr * 0.85, 18.0, sides=5), "sugar-dust", base_lift=0.0014, dome_rise=0.0016)


def build() -> bpy.types.Object:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    build_tape_ribbon(body)
    build_police_graphics(body)
    build_sugar_paw_print(body)
    obj = body.finish("lifted-print")
    rest(obj)
    return obj


def main() -> None:
    args = arguments("Build Bark's sugar paw print lifted on police tape (object/lifted-print).")
    empty_scene()
    obj = build()
    # Held cleanly by the far-right end of the strip so the paw print & lettering stay unobstructed.
    anchor("anchor_grip", (0.118, 0.062, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"lifted-print: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.28)
        centre = blender((0.0, 0.065, 0.0))
        cam_front = camera("closeup", centre + blender((-0.04, 0.05, 0.85)), centre, ortho=0.29)
        render(os.path.join(folder, "closeup.png"), cam_front)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)


if __name__ == "__main__":
    main()
