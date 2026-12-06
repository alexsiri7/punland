"""Supermarket spinner comic & magazine rack, object/comic-rack (Co-op prop).
About 1.6 m tall, 4-sided 3-tier wire carousel on a crossed steel base with a 'COMICS' topper sign
and SuperMeow's cover prominently visible on the front (+Z) tier. <= 2,000 tris, origin at base
centre (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/comic-rack.py -- \\
        --out frontend/public/models/objects/comic-rack.glb \\
        [--previews docs/screenshots/blender/comic-rack]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, ground, stage, turnaround
from lib.scene import SIGN_FONT

# STYLE.md indie-dusk palette harmonized with Co-op & SuperMeow
COLOURS = {
    "iron": "#26272E",         # dark base & rubber feet
    "chrome": "#8E8B98",       # steel pole & wire pockets
    "chrome-light": "#B4B0BC", # wire retainer rails
    "red": "#C8483B",          # topper sign, SuperMeow masthead & cape
    "gold": "#E8B566",         # topper trim, SuperMeow shield & accents
    "title-gold": "#FFE3A0",   # bright COMICS lettering
    "sky": "#2B4670",          # SuperMeow cover sky
    "suit-blue": "#3B649C",    # SuperMeow suit
    "fur": "#D88A4A",          # SuperMeow / Claws Kent ginger fur
    "teal": "#5FA39A",         # magazine cover & corner box
    "violet": "#8A7FA8",       # magazine cover
    "green": "#3E5E44",        # magazine cover
    "cream": "#EDE4D0",        # magazine paper & page edges
    "lens": "#C4DCE8",         # Claws Kent glasses lenses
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
    rot_y_deg: float = 0.0,
    rot_x_deg: float = 0.0,
    pivot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    """Box in local coords, optionally tilted in X then rotated around Y about `pivot`."""
    bm = body.bm
    slot = _slot(body, part)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    px, py, pz = pivot
    rx = math.radians(rot_x_deg)
    ry = math.radians(rot_y_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)

    def xf(x: float, y: float, z: float) -> tuple[float, float, float]:
        dx, dy, dz = x - px, y - py, z - pz
        if abs(rot_x_deg) > 1e-4:
            dy, dz = dy * cx - dz * sx, dy * sx + dz * cx
        if abs(rot_y_deg) > 1e-4:
            dx, dz = dx * cy + dz * sy, -dx * sy + dz * cy
        return (px + dx, py + dy, pz + dz)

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


def add_cyl_y(
    body: Body,
    y0: float,
    y1: float,
    r0: float,
    r1: float,
    part: str,
    sides: int = 8,
) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bot = [bm.verts.new(blender((r0 * math.cos(2 * math.pi * k / sides), y0, r0 * math.sin(2 * math.pi * k / sides)))) for k in range(sides)]
    top = [bm.verts.new(blender((r1 * math.cos(2 * math.pi * k / sides), y1, r1 * math.sin(2 * math.pi * k / sides)))) for k in range(sides)]
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((bot[k], bot[j], top[j], top[k])))
    faces.append(bm.faces.new(list(reversed(bot))))
    faces.append(bm.faces.new(top))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = (len(f.verts) == 4)


def add_supermeow_cover(body: Body, y0: float, z_face: float) -> None:
    """Featured SuperMeow comic cover slotted into the prime front (+Z) eye-level pocket."""
    cw = 0.210
    ch = 0.285
    hw = cw * 0.5
    # Main comic body (cream paper block + dusk-blue sky cover)
    add_box(body, (-hw, y0, z_face - 0.014), (hw, y0 + ch, z_face), "cream")
    add_box(body, (-hw + 0.002, y0 + 0.002, z_face - 0.001), (hw - 0.002, y0 + ch - 0.002, z_face + 0.003), "sky")
    # Crimson masthead banner + gold lettering bar
    add_box(body, (-hw + 0.006, y0 + ch - 0.056, z_face + 0.002), (hw - 0.006, y0 + ch - 0.007, z_face + 0.006), "red")
    add_box(body, (-hw + 0.016, y0 + ch - 0.044, z_face + 0.005), (hw - 0.016, y0 + ch - 0.018, z_face + 0.009), "title-gold")
    # Hero cape (crimson), blue torso, gold chest shield with red S, ginger cat head & ears
    hx = -0.024
    add_box(body, (hx - 0.056, y0 + 0.036, z_face + 0.002), (hx + 0.036, y0 + 0.165, z_face + 0.005), "red")
    add_box(body, (hx - 0.028, y0 + 0.068, z_face + 0.004), (hx + 0.028, y0 + 0.165, z_face + 0.008), "suit-blue")
    add_box(body, (hx - 0.017, y0 + 0.118, z_face + 0.007), (hx + 0.017, y0 + 0.150, z_face + 0.010), "gold")
    add_box(body, (hx - 0.009, y0 + 0.125, z_face + 0.009), (hx + 0.009, y0 + 0.143, z_face + 0.012), "red")
    add_box(body, (hx - 0.021, y0 + 0.166, z_face + 0.005), (hx + 0.021, y0 + 0.204, z_face + 0.009), "fur")
    add_box(body, (hx - 0.020, y0 + 0.202, z_face + 0.005), (hx - 0.006, y0 + 0.222, z_face + 0.009), "fur")
    add_box(body, (hx + 0.006, y0 + 0.202, z_face + 0.005), (hx + 0.020, y0 + 0.222, z_face + 0.009), "fur")
    # Claws Kent corner box (bottom-right) with bold black-rimmed glasses & pale lenses
    kx0, kx1 = 0.020, hw - 0.008
    ky0, ky1 = y0 + 0.016, y0 + 0.106
    kcx = 0.5 * (kx0 + kx1)
    add_box(body, (kx0, ky0, z_face + 0.003), (kx1, ky1, z_face + 0.006), "iron")
    add_box(body, (kx0 + 0.005, ky0 + 0.005, z_face + 0.005), (kx1 - 0.005, ky1 - 0.005, z_face + 0.008), "teal")
    add_box(body, (kcx - 0.022, ky0 + 0.028, z_face + 0.007), (kcx + 0.022, ky0 + 0.068, z_face + 0.010), "fur")
    # Thick black glasses + bright lenses
    add_box(body, (kcx - 0.025, ky0 + 0.042, z_face + 0.009), (kcx - 0.003, ky0 + 0.060, z_face + 0.012), "iron")
    add_box(body, (kcx + 0.003, ky0 + 0.042, z_face + 0.009), (kcx + 0.025, ky0 + 0.060, z_face + 0.012), "iron")
    add_box(body, (kcx - 0.021, ky0 + 0.046, z_face + 0.011), (kcx - 0.007, ky0 + 0.056, z_face + 0.014), "lens")
    add_box(body, (kcx + 0.007, ky0 + 0.046, z_face + 0.011), (kcx + 0.021, ky0 + 0.056, z_face + 0.014), "lens")


def add_generic_comic(
    body: Body,
    y0: float,
    z_face: float,
    rot_y: float,
    bg: str,
    banner: str,
    accent: str,
) -> None:
    cw = 0.205
    ch = 0.278
    hw = cw * 0.5
    add_box(body, (-hw, y0, z_face - 0.014), (hw, y0 + ch, z_face), "cream", rot_y_deg=rot_y)
    add_box(body, (-hw + 0.003, y0 + 0.003, z_face - 0.001), (hw - 0.003, y0 + ch - 0.003, z_face + 0.003), bg, rot_y_deg=rot_y)
    add_box(body, (-hw + 0.010, y0 + ch - 0.054, z_face + 0.002), (hw - 0.010, y0 + ch - 0.010, z_face + 0.006), banner, rot_y_deg=rot_y)
    add_box(body, (-hw + 0.028, y0 + 0.048, z_face + 0.002), (hw - 0.028, y0 + 0.180, z_face + 0.006), accent, rot_y_deg=rot_y)


def add_topper_text(mat_gold: bpy.types.Material, z_pos: float, rot_y: float) -> bpy.types.Object:
    curve = bpy.data.curves.new("comics-topper", "FONT")
    curve.body = "COMICS"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.072
    curve.space_character = 1.15
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0
    curve.materials.append(mat_gold)
    obj = bpy.data.objects.new("comics-topper", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = blender((0.0, 1.545, z_pos))
    obj.rotation_euler = (math.pi / 2, 0.0, math.radians(rot_y))
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Crossed 4-leg tubular steel floor base resting cleanly on y = 0
    add_cyl_y(body, 0.030, 0.145, 0.042, 0.032, "iron", sides=10)
    for ang in (0.0, 90.0, 180.0, 270.0):
        # Angled leg strut + rubber floor foot
        add_box(body, (-0.015, 0.024, 0.020), (0.015, 0.056, 0.270), "iron", rot_y_deg=ang)
        add_box(body, (-0.020, 0.000, 0.242), (0.020, 0.036, 0.282), "iron", rot_y_deg=ang)

    # 2. Central chrome steel spindle pole (y = 0.14 .. 1.48)
    add_cyl_y(body, 0.140, 1.480, 0.018, 0.018, "chrome", sides=8)
    # Rotating hub collar at bottom & top of carousel
    add_cyl_y(body, 0.340, 0.380, 0.034, 0.034, "iron", sides=8)
    add_cyl_y(body, 1.400, 1.440, 0.034, 0.034, "iron", sides=8)

    # 3. 4-sided wire spinner carousel cage (3 tiers: y = 0.38, 0.72, 1.06)
    cage_r = 0.150
    # Four vertical corner wire posts
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_box(body, (sx * cage_r - 0.007, 0.355, sz * cage_r - 0.007), (sx * cage_r + 0.007, 1.415, sz * cage_r + 0.007), "chrome")

    # Inner dark backing box so comics don't float in empty space
    add_box(body, (-0.122, 0.370, -0.122), (0.122, 1.400, 0.122), "iron")

    # Three pocket shelves with wire bottom trays and front retainer rails on all 4 sides
    tier_ys = (0.390, 0.735, 1.080)
    palettes = [
        ("teal", "gold", "violet"),
        ("violet", "red", "gold"),
        ("green", "gold", "cream"),
        ("suit-blue", "gold", "teal"),
        ("red", "title-gold", "sky"),
        ("gold", "iron", "red"),
        ("teal", "red", "cream"),
        ("violet", "title-gold", "teal"),
        ("sky", "gold", "red"),
        ("green", "red", "gold"),
        ("suit-blue", "red", "cream"),
    ]
    p_idx = 0
    for ti, y0 in enumerate(tier_ys):
        for side_i, ang in enumerate((0.0, 90.0, 180.0, 270.0)):
            # Bottom shelf bar & front pocket retainer wire
            add_box(body, (-cage_r, y0 - 0.012, cage_r - 0.018), (cage_r, y0 + 0.002, cage_r + 0.022), "chrome", rot_y_deg=ang)
            add_box(body, (-cage_r, y0 + 0.115, cage_r + 0.014), (cage_r, y0 + 0.125, cage_r + 0.024), "chrome-light", rot_y_deg=ang)
            # Small front retainer vertical side tabs
            for ex in (-cage_r + 0.006, cage_r - 0.006):
                add_box(body, (ex - 0.004, y0, cage_r + 0.014), (ex + 0.004, y0 + 0.125, cage_r + 0.022), "chrome", rot_y_deg=ang)

            # Populate pocket: Front (+Z, ang=0) top tier (ti=2) gets SUPERMEOW!
            if side_i == 0 and ti == 2:
                add_supermeow_cover(body, y0 + 0.003, cage_r - 0.001)
            else:
                bg, banner, accent = palettes[p_idx % len(palettes)]
                p_idx += 1
                add_generic_comic(body, y0 + 0.003, cage_r - 0.001, ang, bg, banner, accent)

    # Top wire crown frame
    for ang in (0.0, 90.0, 180.0, 270.0):
        add_box(body, (-cage_r, 1.405, cage_r - 0.008), (cage_r, 1.420, cage_r + 0.008), "chrome", rot_y_deg=ang)

    # 4. Double-sided crimson & gold header topper plaque (y = 1.47 .. 1.62)
    add_box(body, (-0.175, 1.475, -0.014), (0.175, 1.615, 0.014), "gold")
    add_box(body, (-0.162, 1.488, -0.017), (0.162, 1.602, 0.017), "red")

    return body


def main() -> None:
    args = arguments("Build the Co-op comic spinner rack prop (object/comic-rack).")
    empty_scene()
    body = build()
    rack = body.finish("comic-rack")
    # Join flat Bebas Neue 'COMICS' topper lettering on front (+Z) and back (-Z)
    t_front = add_topper_text(body.materials["title-gold"], 0.020, 0.0)
    t_back = add_topper_text(body.materials["title-gold"], -0.020, 180.0)
    bpy.ops.object.select_all(action="DESELECT")
    rack.select_set(True)
    t_front.select_set(True)
    t_back.select_set(True)
    bpy.context.view_layer.objects.active = rack
    bpy.ops.object.join()
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(rack, args.previews, 1.68)


if __name__ == "__main__":
    main()
