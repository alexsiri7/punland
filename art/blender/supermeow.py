"""SuperMeow comic book prop, object/supermeow (Co-op comic & Act 3 disguise setup).
Cover forward (+Z), standing on y = 0, origin at base centre, <= 2,000 tris, with `anchor_grip`.
Features 'SUPERMEOW' in Bebas Neue across a crimson masthead, a caped ginger cat superhero with
an 'S' chest shield against a dusk-blue sunburst sky, and alter ego Claws Kent wearing bold
thick-rimmed black glasses in a corner inset box.

    blender -b --factory-startup --python art/blender/supermeow.py -- \\
        --out frontend/public/models/objects/supermeow.glb \\
        [--previews docs/screenshots/blender/supermeow]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, ground, stage, turnaround
from lib.scene import SIGN_FONT

# STYLE.md indie-dusk palette with punchy vintage-comic contrast
COLOURS = {
    "sky": "#2B4670",          # dusk comic sky
    "sunburst": "#E8B566",     # golden action rays & chest shield
    "masthead": "#C8483B",     # poster-red masthead & hero cape / S
    "title-gold": "#FFE3A0",   # bright Bebas Neue SUPERMEOW lettering
    "suit-blue": "#3B649C",    # superhero blue suit
    "fur": "#D88A4A",          # ginger cat hero & Claws Kent
    "muzzle": "#EBC9A4",       # cat muzzle
    "paper": "#EDE4D0",        # comic page edges, corner box & back cover
    "paper-edge": "#CFC4AC",   # stacked paper pages
    "ink": "#1C1D24",          # bold black frames, outlines, Claws Kent glasses
    "lens": "#C4DCE8",         # bright reflective eyeglass lenses
    "suit-kent": "#4A4A5E",    # Claws Kent reporter suit
    "teal": "#5FA39A",         # corner box sky / back ad accent
}

W = 0.190
H = 0.268
T = 0.010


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


def add_poly_slab(
    body: Body,
    pts_xy: list[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
) -> None:
    """Flat extruded 2D polygon on the comic cover between z0 and z1."""
    bm = body.bm
    slot = _slot(body, part)
    n = len(pts_xy)
    back = [bm.verts.new(blender((x, y, z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in pts_xy]
    faces = [
        bm.faces.new(front),
        bm.faces.new(list(reversed(back))),
    ]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_masthead_text(mat_gold: bpy.types.Material) -> bpy.types.Object:
    """Flat, ultra-clean Bebas Neue 'SUPERMEOW' masthead lettering facing +Z."""
    curve = bpy.data.curves.new("supermeow-title", "FONT")
    curve.body = "SUPERMEOW"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.044
    curve.space_character = 1.06
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0
    curve.materials.append(mat_gold)
    obj = bpy.data.objects.new("supermeow-title", curve)
    bpy.context.scene.collection.objects.link(obj)
    # glTF (0.002, 0.236, T/2 + 0.0036) -> Blender (x, -z, y), rotated +90 X to face +Z
    obj.location = blender((0.002, 0.236, T * 0.5 + 0.0036))
    obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    hw = W * 0.5
    zf = T * 0.5
    zb = -T * 0.5

    # 1. Comic book slab: cream paper block + cover wrap + spine fold & staples
    add_box(body, (-hw + 0.003, 0.002, zb + 0.0015), (hw, H - 0.002, zf - 0.0015), "paper-edge")
    # Front & back cover sheets
    add_box(body, (-hw, 0.0, zf - 0.0015), (hw, H, zf), "sky")
    add_box(body, (-hw, 0.0, zb), (hw, H, zb + 0.0015), "paper")
    # Spine wrap along left edge (x = -hw) + 2 silver/ink staples
    add_box(body, (-hw - 0.001, 0.0, zb), (-hw + 0.005, H, zf + 0.0008), "masthead")
    for sy in (0.068, 0.200):
        add_box(body, (-hw - 0.0018, sy - 0.006, -0.002), (-hw + 0.001, sy + 0.006, 0.002), "ink")

    # 2. Front cover frame: crisp cream margin & crimson masthead banner at top
    add_box(body, (-hw + 0.007, 0.208, zf), (hw - 0.005, H - 0.006, zf + 0.0022), "masthead")
    add_box(body, (-hw + 0.007, 0.203, zf), (hw - 0.005, 0.208, zf + 0.0020), "sunburst")

    # Golden sunburst rays behind the hero for comic pop
    add_poly_slab(
        body,
        [(-0.022, 0.115), (-0.088, 0.195), (-0.062, 0.200)],
        zf, zf + 0.0010, "sunburst",
    )
    add_poly_slab(
        body,
        [(-0.022, 0.115), (0.040, 0.200), (0.086, 0.192)],
        zf, zf + 0.0010, "sunburst",
    )
    add_poly_slab(
        body,
        [(-0.022, 0.115), (-0.088, 0.042), (-0.088, 0.085)],
        zf, zf + 0.0010, "sunburst",
    )

    # 3. Hero: Caped ginger cat superhero SUPERMEOW (center-left, dynamic heroic stance)
    hx = -0.024
    # Sweeping crimson cape billowing dramatically left & behind hero
    add_poly_slab(
        body,
        [
            (hx - 0.024, 0.152),
            (hx + 0.032, 0.150),
            (hx + 0.056, 0.088),
            (hx - 0.010, 0.022),
            (hx - 0.064, 0.042),
            (hx - 0.056, 0.115),
        ],
        zf, zf + 0.0018, "masthead",
    )
    # Muscular angular blue superhero torso & legs
    add_poly_slab(
        body,
        [
            (hx - 0.028, 0.148),
            (hx + 0.028, 0.148),
            (hx + 0.020, 0.088),
            (hx - 0.020, 0.088),
        ],
        zf + 0.0012, zf + 0.0032, "suit-blue",
    )
    # Raised heroic left arm/fist punching skyward + right arm on hip
    add_poly_slab(
        body,
        [(hx + 0.022, 0.146), (hx + 0.036, 0.140), (hx + 0.062, 0.184), (hx + 0.046, 0.192)],
        zf + 0.0012, zf + 0.0032, "suit-blue",
    )
    add_box(body, (hx + 0.045, 0.180, zf + 0.0015), (hx + 0.065, 0.197, zf + 0.0036), "fur")
    add_poly_slab(
        body,
        [(hx - 0.024, 0.146), (hx - 0.044, 0.114), (hx - 0.024, 0.094), (hx - 0.015, 0.106), (hx - 0.028, 0.116), (hx - 0.014, 0.136)],
        zf + 0.0012, zf + 0.0030, "suit-blue",
    )
    # Golden belt & red superhero briefs + blue legs + red boots
    add_box(body, (hx - 0.020, 0.084, zf + 0.0018), (hx + 0.020, 0.092, zf + 0.0036), "sunburst")
    add_poly_slab(
        body,
        [(hx - 0.020, 0.084), (hx + 0.020, 0.084), (hx + 0.010, 0.066), (hx - 0.010, 0.066)],
        zf + 0.0015, zf + 0.0034, "masthead",
    )
    add_box(body, (hx - 0.020, 0.036, zf + 0.0014), (hx - 0.004, 0.072, zf + 0.0030), "suit-blue")
    add_box(body, (hx + 0.004, 0.036, zf + 0.0014), (hx + 0.020, 0.072, zf + 0.0030), "suit-blue")
    add_box(body, (hx - 0.022, 0.014, zf + 0.0016), (hx - 0.003, 0.040, zf + 0.0034), "masthead")
    add_box(body, (hx + 0.003, 0.014, zf + 0.0016), (hx + 0.022, 0.040, zf + 0.0034), "masthead")

    # Iconic golden pentagon chest shield with crisp red 'S'
    sy = 0.125
    add_poly_slab(
        body,
        [
            (hx - 0.016, sy + 0.014),
            (hx + 0.016, sy + 0.014),
            (hx + 0.020, sy + 0.003),
            (hx, sy - 0.017),
            (hx - 0.020, sy + 0.003),
        ],
        zf + 0.0028, zf + 0.0044, "sunburst",
    )
    # Crisp 5-bar geometric 'S' inside the chest shield
    s_z0, s_z1 = zf + 0.0042, zf + 0.0054
    add_box(body, (hx - 0.009, sy + 0.007, s_z0), (hx + 0.009, sy + 0.011, s_z1), "masthead")   # top bar
    add_box(body, (hx - 0.009, sy + 0.000, s_z0), (hx - 0.004, sy + 0.009, s_z1), "masthead")   # upper-left stem
    add_box(body, (hx - 0.009, sy - 0.002, s_z0), (hx + 0.009, sy + 0.002, s_z1), "masthead")   # mid bar
    add_box(body, (hx + 0.004, sy - 0.010, s_z0), (hx + 0.009, sy + 0.000, s_z1), "masthead")   # lower-right stem
    add_box(body, (hx - 0.009, sy - 0.011, s_z0), (hx + 0.009, sy - 0.007, s_z1), "masthead")   # bottom bar

    # Hero ginger cat head with tall pointed ears, cream muzzle & confident eyes (NO glasses!)
    hy = 0.172
    add_poly_slab(
        body,
        [
            (hx - 0.018, hy + 0.012),
            (hx + 0.018, hy + 0.012),
            (hx + 0.021, hy - 0.004),
            (hx + 0.012, hy - 0.017),
            (hx - 0.012, hy - 0.017),
            (hx - 0.021, hy - 0.004),
        ],
        zf + 0.0020, zf + 0.0042, "fur",
    )
    # Tall pointed cat ears
    add_poly_slab(body, [(hx - 0.017, hy + 0.010), (hx - 0.005, hy + 0.012), (hx - 0.018, hy + 0.030)], zf + 0.0020, zf + 0.0042, "fur")
    add_poly_slab(body, [(hx + 0.005, hy + 0.012), (hx + 0.017, hy + 0.010), (hx + 0.018, hy + 0.030)], zf + 0.0020, zf + 0.0042, "fur")
    # Cream muzzle & dark nose + confident eyes
    add_box(body, (hx - 0.010, hy - 0.014, zf + 0.0040), (hx + 0.010, hy - 0.003, zf + 0.0050), "muzzle")
    add_box(body, (hx - 0.003, hy - 0.007, zf + 0.0048), (hx + 0.003, hy - 0.003, zf + 0.0056), "ink")
    for ex in (-0.008, 0.008):
        add_box(body, (hx + ex - 0.0035, hy + 0.000, zf + 0.0042), (hx + ex + 0.0035, hy + 0.006, zf + 0.0054), "ink")

    # 4. Corner inset box (bottom-right): CLAWS KENT wearing BIG, unmistakable thick black-rimmed glasses!
    kx0, kx1 = 0.018, hw - 0.006
    ky0, ky1 = 0.012, 0.104
    kcx = 0.5 * (kx0 + kx1)
    # Crisp dark ink border + pale teal portrait backdrop
    add_box(body, (kx0, ky0, zf + 0.0014), (kx1, ky1, zf + 0.0030), "ink")
    add_box(body, (kx0 + 0.004, ky0 + 0.004, zf + 0.0028), (kx1 - 0.004, ky1 - 0.004, zf + 0.0038), "teal")
    # Claws Kent reporter jacket, white shirt collar & crimson tie
    add_box(body, (kx0 + 0.008, ky0 + 0.004, zf + 0.0036), (kx1 - 0.008, ky0 + 0.026, zf + 0.0048), "suit-kent")
    add_poly_slab(body, [(kcx - 0.009, ky0 + 0.026), (kcx + 0.009, ky0 + 0.026), (kcx, ky0 + 0.008)], zf + 0.0044, zf + 0.0054, "paper")
    add_box(body, (kcx - 0.003, ky0 + 0.006, zf + 0.0050), (kcx + 0.003, ky0 + 0.023, zf + 0.0060), "masthead")
    # Claws Kent ginger cat head & pointed ears
    khy = ky0 + 0.052
    add_poly_slab(
        body,
        [
            (kcx - 0.021, khy + 0.015),
            (kcx + 0.021, khy + 0.015),
            (kcx + 0.023, khy - 0.005),
            (kcx + 0.014, khy - 0.020),
            (kcx - 0.014, khy - 0.020),
            (kcx - 0.023, khy - 0.005),
        ],
        zf + 0.0038, zf + 0.0054, "fur",
    )
    add_poly_slab(body, [(kcx - 0.020, khy + 0.013), (kcx - 0.006, khy + 0.015), (kcx - 0.021, khy + 0.032)], zf + 0.0038, zf + 0.0054, "fur")
    add_poly_slab(body, [(kcx + 0.006, khy + 0.015), (kcx + 0.020, khy + 0.013), (kcx + 0.021, khy + 0.032)], zf + 0.0038, zf + 0.0054, "fur")
    add_box(body, (kcx - 0.011, khy - 0.017, zf + 0.0052), (kcx + 0.011, khy - 0.006, zf + 0.0060), "muzzle")

    # BIG THICK BLACK-RIMMED GLASSES on Claws Kent (hero visual gag — oversized & high-contrast!)
    gy = khy + 0.002
    gz0, gz1 = zf + 0.0054, zf + 0.0076
    # Left & right thick black frames
    add_box(body, (kcx - 0.025, gy - 0.010, gz0), (kcx - 0.003, gy + 0.010, gz1), "ink")
    add_box(body, (kcx + 0.003, gy - 0.010, gz0), (kcx + 0.025, gy + 0.010, gz1), "ink")
    # Heavy nose bridge connecting lenses
    add_box(body, (kcx - 0.004, gy + 0.001, gz0), (kcx + 0.004, gy + 0.007, gz1), "ink")
    # Bright pale-cyan lenses inside the thick black rims so the glasses POP even at 64 px!
    add_box(body, (kcx - 0.021, gy - 0.006, gz1 - 0.0005), (kcx - 0.007, gy + 0.006, gz1 + 0.0010), "lens")
    add_box(body, (kcx + 0.007, gy - 0.006, gz1 - 0.0005), (kcx + 0.021, gy + 0.006, gz1 + 0.0010), "lens")
    # Tiny pupils behind the lenses
    add_box(body, (kcx - 0.016, gy - 0.002, gz1 + 0.0008), (kcx - 0.012, gy + 0.002, gz1 + 0.0016), "ink")
    add_box(body, (kcx + 0.012, gy - 0.002, gz1 + 0.0008), (kcx + 0.016, gy + 0.002, gz1 + 0.0016), "ink")

    # 5. Vintage comic back-cover ad layout (-Z face) + stacked paper page grooves on right edge
    # Subtle inner page ridges along the open right edge (+X)
    for pz in (-0.0022, 0.0, 0.0022):
        add_box(body, (hw - 0.001, 0.004, pz - 0.0004), (hw + 0.0008, H - 0.004, pz + 0.0004), "paper")
    # Back cover framed vintage novelty ad: teal border, red top banner, sunburst starburst & barcode
    add_box(body, (-hw + 0.012, 0.014, zb - 0.0010), (hw - 0.012, H - 0.014, zb), "teal")
    add_box(body, (-hw + 0.018, 0.020, zb - 0.0016), (hw - 0.018, H - 0.020, zb - 0.0008), "paper")
    add_box(body, (-hw + 0.024, 0.205, zb - 0.0024), (hw - 0.024, H - 0.028, zb - 0.0014), "masthead")
    add_box(body, (-hw + 0.036, 0.218, zb - 0.0030), (hw - 0.036, 0.230, zb - 0.0022), "title-gold")
    # Starburst ad medallion in centre of back cover
    star_b = [
        (0.0 + (0.042 if k % 2 == 0 else 0.024) * math.cos(k * math.pi / 6), 0.138 + (0.042 if k % 2 == 0 else 0.024) * math.sin(k * math.pi / 6))
        for k in range(12)
    ]
    add_poly_slab(body, star_b, zb - 0.0026, zb - 0.0014, "sunburst")
    add_box(body, (-0.024, 0.132, zb - 0.0032), (0.024, 0.144, zb - 0.0024), "masthead")
    # Vintage coupon lines & bottom-left barcode box
    for cy in (0.078, 0.066):
        add_box(body, (-0.056, cy, zb - 0.0024), (0.056, cy + 0.005, zb - 0.0014), "ink")
    add_box(body, (-hw + 0.024, 0.026, zb - 0.0024), (-hw + 0.072, 0.056, zb - 0.0014), "paper-edge")
    for bx in range(6):
        x = -hw + 0.028 + bx * 0.007
        add_box(body, (x, 0.030, zb - 0.0030), (x + 0.0035, 0.052, zb - 0.0022), "ink")

    return body


def main() -> None:
    args = arguments("Build the SuperMeow comic book prop (object/supermeow).")
    empty_scene()
    body = build()
    comic = body.finish("supermeow")
    # Join compact flat Bebas Neue 'SUPERMEOW' masthead lettering into the comic mesh
    title_obj = add_masthead_text(body.materials["title-gold"])
    bpy.ops.object.select_all(action="DESELECT")
    comic.select_set(True)
    title_obj.select_set(True)
    bpy.context.view_layer.objects.active = comic
    bpy.ops.object.join()
    anchor("anchor_grip", (0.0, H * 0.50, 0.0))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(comic, args.previews, 0.34)


if __name__ == "__main__":
    main()
