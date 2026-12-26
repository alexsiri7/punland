"""Sound crew backstage pass prop, object/backstage-pass (items.json: backstage-pass): a
laminated VIP / SOUND CREW backstage pass inside a bevelled clear-trimmed sleeve with a
crimson-and-gold header bar, Bebas Neue bold CREW lettering and 5-pointed gold star motif,
a little corner ID photo box, a faceted brass alligator clip, and a looped charcoal-and-gold
woven lanyard, plus `anchor_grip`.

    blender -b --factory-startup --python art/blender/backstage-pass.py -- \\
        --out frontend/public/models/objects/backstage-pass.glb \\
        [--previews docs/screenshots/blender/backstage-pass]

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.kit import block, flat, lettering, pipe, prism, rounded_rect, slot
from lib.palette import material
from lib.props import placed, rest

# STYLE.md indie-dusk palette — charcoal & crimson pass with sign-gold accents & brass clip.
COLOURS = {
    "card": "#26272E",       # STYLE.md Slot: rich dark charcoal pass body
    "card-panel": "#343642", # Subtle elevated lower info panel
    "crimson": "#C8483B",    # STYLE.md Poster red: VIP / SOUND CREW header banner
    "gold": "#E3C58A",       # STYLE.md Sign gold: CREW text, header trim & lanyard stripe
    "star": "#FFE3A0",       # STYLE.md String-light bulb: bright gold VIP star motif
    "cream": "#E8E4DC",      # STYLE.md UI text: ID photo box frame & barcode stripes
    "id-bg": "#5E5A62",      # STYLE.md Pavement: muted ID portrait backdrop
    "id-sil": "#2E3A52",     # STYLE.md Dusk blue: little portrait silhouette in ID box
    "ink": "#1C1D22",        # STYLE.md UI ground: barcode bars & slot cutout
    "brass": "#C99A54",      # STYLE.md Lamp amber: alligator clip body
    "brass-hi": "#E3C58A",   # Bright brass swivel loop & jaw lip
    "brass-deep": "#8F6630", # Recessed clip grip grooves
    "lanyard": "#3B3E4C",    # Dusk charcoal woven lanyard strap (reads clearly over #26272E bag slot)
}

#: Inner opaque pass card dimensions (metres), standing upright on y = 0 (sleeve bottom at y = 0).
CARD_HW = 0.044
CARD_Y0 = 0.008
CARD_Y1 = 0.130
CARD_HT = 0.0018

#: Outer bevelled clear-trimmed laminated sleeve dimensions.
SLV_HW = 0.051
SLV_Y0 = 0.000
SLV_Y1 = 0.146  # extra laminated header tab at top for the slot punch
SLOT_Y = 0.138


def add_star(body: Body, cx: float, cy: float, r_out: float, r_in: float, z0: float, z1: float, part: str) -> None:
    """Crisp 5-pointed star polygon extruded from z0 to z1."""
    pts = []
    for k in range(10):
        a = math.pi / 2.0 + k * math.pi / 5.0
        r = r_out if k % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    flat(body, pts, z0, z1, part)


def add_woven_lanyard(body: Body, spine: list[Point], half_w: float, half_t: float) -> None:
    """Swept flat-ribbon charcoal lanyard loop with a woven gold center stripe on both faces."""
    bm = body.bm
    s_charcoal = slot(body, "lanyard")
    s_gold = slot(body, "gold")

    bpts = [blender(p) for p in spine]
    n = len(bpts)
    rings_main = []
    rings_gold = []

    for i in range(n):
        if i == 0:
            t = (bpts[1] - bpts[0]).normalized()
        elif i == n - 1:
            t = (bpts[-1] - bpts[-2]).normalized()
        else:
            t = (bpts[i + 1] - bpts[i - 1]).normalized()
        # Keep ribbon lying flat facing roughly radially outward in the loop plane
        # Normal along Blender Y (glTF -Z) for the ribbon thickness, ribbon width in the XY plane
        z_ref = Vector((0, 1, 0))
        w_dir = t.cross(z_ref)
        if w_dir.length < 1e-4:
            w_dir = Vector((1, 0, 0))
        w_dir.normalize()
        n_dir = w_dir.cross(t).normalized()

        # 4-corner flat ribbon cross-section
        prof = [
            (-half_w, -half_t),
            (half_w, -half_t),
            (half_w, half_t),
            (-half_w, half_t),
        ]
        rings_main.append([bm.verts.new(bpts[i] + w_dir * u + n_dir * v) for u, v in prof])

        # Gold center weave stripe slightly proud of both faces of the ribbon
        gw = half_w * 0.28
        gt = half_t + 0.00055
        prof_g = [(-gw, -gt), (gw, -gt), (gw, gt), (-gw, gt)]
        rings_gold.append([bm.verts.new(bpts[i] + w_dir * u + n_dir * v) for u, v in prof_g])

    for rings, mat_idx in ((rings_main, s_charcoal), (rings_gold, s_gold)):
        faces = []
        for a, b in zip(rings, rings[1:]):
            for k in range(4):
                j = (k + 1) % 4
                faces.append(bm.faces.new((a[k], a[j], b[j], b[k])))
        faces.append(bm.faces.new(list(reversed(rings[0]))))
        faces.append(bm.faces.new(rings[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.material_index = mat_idx
            f.smooth = False


def build(lanyard: bool = True) -> Body:
    """The pass; without its `lanyard` for Mr P. Ano's back pocket (shop-owner.py), where it hangs down."""
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    # Semi-transparent frosted clear-trimmed laminated sleeve border
    mats["sleeve"] = material("sleeve", "#DCE8F0", alpha=0.44)
    body = Body(mats)

    # 1. Bevelled clear-trimmed laminated sleeve border (built as 4 clean framing strips + top
    #    tab so the clear plastic frames the pass without washing out front colours!)
    slv_ht = CARD_HT + 0.0008
    # Bottom clear trim
    block(body, (-SLV_HW, SLV_Y0, -slv_ht), (SLV_HW, CARD_Y0 + 0.001, slv_ht), "sleeve", chamfer=0.0012)
    # Left & right clear vertical trims
    block(body, (-SLV_HW, CARD_Y0, -slv_ht), (-CARD_HW + 0.001, CARD_Y1 + 0.001, slv_ht), "sleeve", chamfer=0.0012)
    block(body, (CARD_HW - 0.001, CARD_Y0, -slv_ht), (SLV_HW, CARD_Y1 + 0.001, slv_ht), "sleeve", chamfer=0.0012)
    # Top laminated header tab with chamfered shoulders
    tab_pts = [
        (-SLV_HW, CARD_Y1 - 0.001),
        (SLV_HW, CARD_Y1 - 0.001),
        (SLV_HW, SLV_Y1 - 0.004),
        (SLV_HW - 0.005, SLV_Y1),
        (-SLV_HW + 0.005, SLV_Y1),
        (-SLV_HW, SLV_Y1 - 0.004),
    ]
    prism(body, tab_pts, -slv_ht, slv_ht, "sleeve", bevel=0.0010)

    # Dark oval slot cutout in the top laminated header tab
    slot_pts = [(x, y + SLOT_Y) for x, y in rounded_rect(0.011, 0.0030, 0.0025, segs=2)]
    flat(body, slot_pts, -slv_ht - 0.0003, slv_ht + 0.0003, "ink")

    # 2. Inner opaque charcoal pass card
    card_pts = [(x, y + (CARD_Y0 + CARD_Y1) * 0.5) for x, y in rounded_rect(CARD_HW, (CARD_Y1 - CARD_Y0) * 0.5, 0.0035, segs=2)]
    prism(body, card_pts, -CARD_HT, CARD_HT, "card", bevel=0.0006)

    # Front (+Z) graphic layout
    zf = CARD_HT + 0.0002
    # Bold crimson header banner with bright gold double rules
    flat(body, [(-CARD_HW + 0.003, 0.098), (CARD_HW - 0.003, 0.098), (CARD_HW - 0.003, 0.125), (-CARD_HW + 0.003, 0.125)], CARD_HT, zf + 0.0006, "crimson")
    flat(body, [(-CARD_HW + 0.003, 0.095), (CARD_HW - 0.003, 0.095), (CARD_HW - 0.003, 0.0985), (-CARD_HW + 0.003, 0.0985)], CARD_HT, zf + 0.0008, "gold")
    flat(body, [(-CARD_HW + 0.003, 0.124), (CARD_HW - 0.003, 0.124), (CARD_HW - 0.003, 0.1265), (-CARD_HW + 0.003, 0.1265)], CARD_HT, zf + 0.0008, "gold")

    # Flanking gold star dots + crisp "VIP" / "SOUND" header accent bars inside crimson banner
    add_star(body, -0.030, 0.1115, 0.0068, 0.0030, zf + 0.0005, zf + 0.0012, "star")
    add_star(body, 0.030, 0.1115, 0.0068, 0.0030, zf + 0.0005, zf + 0.0012, "star")
    lettering(body, "VIP", "star", 0.015, place=placed(move=(0.0, 0.1115, zf + 0.0010)), spacing=1.12, depth=0.0)

    # Bold Bebas Neue "CREW" across the middle + bright gold accent star with crisp spacing!
    lettering(body, "CREW", "gold", 0.0245, place=placed(move=(-0.010, 0.074, zf + 0.0009)), spacing=1.06, depth=0.0)
    add_star(body, 0.0305, 0.075, 0.0080, 0.0036, zf + 0.0003, zf + 0.0011, "star")

    # Thin gold divider rule above lower ID & access block
    flat(body, [(-CARD_HW + 0.005, 0.055), (CARD_HW - 0.005, 0.055), (CARD_HW - 0.005, 0.0575), (-CARD_HW + 0.005, 0.0575)], CARD_HT, zf + 0.0006, "gold")

    # Little ID photo box in the bottom-left corner (matching "And a little photo in the corner.")
    flat(body, [(-0.037, 0.015), (-0.005, 0.015), (-0.005, 0.050), (-0.037, 0.050)], CARD_HT, zf + 0.0006, "cream")
    flat(body, [(-0.0345, 0.0175), (-0.0075, 0.0175), (-0.0075, 0.0475), (-0.0345, 0.0475)], zf + 0.0005, zf + 0.0009, "id-bg")
    # Tiny head-and-shoulders silhouette inside the ID box
    sil_head = [(-0.021 + 0.0055 * math.cos(a), 0.036 + 0.0065 * math.sin(a)) for a in (2 * math.pi * k / 8 for k in range(8))]
    flat(body, sil_head, zf + 0.0008, zf + 0.0012, "id-sil")
    flat(body, [(-0.032, 0.0175), (-0.010, 0.0175), (-0.013, 0.028), (-0.029, 0.028)], zf + 0.0008, zf + 0.0012, "id-sil")

    # Right-side ACCESS ALL AREAS lines + crisp mini barcode strip
    flat(body, [(0.001, 0.043), (0.037, 0.043), (0.037, 0.047), (0.001, 0.047)], CARD_HT, zf + 0.0007, "crimson")
    flat(body, [(0.001, 0.036), (0.031, 0.036), (0.031, 0.039), (0.001, 0.039)], CARD_HT, zf + 0.0007, "gold")
    # White barcode strip with dark vertical bars
    flat(body, [(0.001, 0.015), (0.037, 0.015), (0.037, 0.031), (0.001, 0.031)], CARD_HT, zf + 0.0007, "cream")
    for bx, bw in ((0.004, 0.0022), (0.0085, 0.0038), (0.0145, 0.0018), (0.019, 0.0034), (0.025, 0.0020), (0.0295, 0.0040)):
        flat(body, [(bx, 0.017), (bx + bw, 0.017), (bx + bw, 0.029), (bx, 0.029)], zf + 0.0006, zf + 0.0011, "ink")

    # Clean reverse side (-Z): crimson band, gold star & rules
    zb = -CARD_HT - 0.0002
    flat(body, [(-CARD_HW + 0.003, 0.100), (CARD_HW - 0.003, 0.100), (CARD_HW - 0.003, 0.122), (-CARD_HW + 0.003, 0.122)], zb - 0.0005, -CARD_HT, "crimson")
    add_star(body, 0.0, 0.072, 0.016, 0.007, zb - 0.0006, -CARD_HT, "gold")
    for ly, lw in ((0.042, 0.064), (0.032, 0.052), (0.022, 0.058)):
        flat(body, [(-lw * 0.5, ly), (lw * 0.5, ly), (lw * 0.5, ly + 0.003), (-lw * 0.5, ly + 0.003)], zb - 0.0005, -CARD_HT, "cream")

    # 3. Faceted brass alligator clip clamping the top slot + swivel bail
    # Front & back clip jaws gripping down into the slot
    block(body, (-0.0068, SLOT_Y - 0.002, 0.0016), (0.0068, 0.156, 0.0060), "brass", chamfer=0.0011)
    block(body, (-0.0068, SLOT_Y - 0.002, -0.0060), (0.0068, 0.156, -0.0016), "brass", chamfer=0.0011)
    # Bright brass pinch lip & center hinge barrel
    block(body, (-0.0076, 0.148, -0.0066), (0.0076, 0.155, 0.0066), "brass-hi", chamfer=0.0012)
    # Dark crimp grip ribs on the alligator clip
    for cy in (0.141, 0.1445):
        block(body, (-0.0055, cy, 0.0055), (0.0055, cy + 0.0015, 0.0066), "brass-deep", chamfer=0.0003)
    # Brass swivel neck & D-ring bail connecting the clip to the lanyard
    block(body, (-0.0045, 0.155, -0.0035), (0.0045, 0.163, 0.0035), "brass", chamfer=0.0010)
    bail = [
        (-0.009, 0.162, 0.0),
        (-0.011, 0.171, 0.0),
        (0.011, 0.171, 0.0),
        (0.009, 0.162, 0.0),
    ]
    pipe(body, bail, 0.0022, "brass-hi", sides=5, closed=True)

    if not lanyard:
        return body

    # 4. Looped charcoal-and-gold woven lanyard arching up from the brass swivel bail!
    lanyard_loop: list[Point] = [
        (-0.006, 0.171, 0.002),
        (-0.022, 0.192, 0.006),
        (-0.034, 0.222, 0.005),
        (-0.026, 0.252, 0.001),
        (0.000, 0.264, -0.003),
        (0.027, 0.250, -0.006),
        (0.035, 0.220, -0.007),
        (0.022, 0.190, -0.005),
        (0.006, 0.171, -0.002),
    ]
    add_woven_lanyard(body, lanyard_loop, half_w=0.0075, half_t=0.0015)

    return body


def main() -> None:
    args = arguments("Build the laminated backstage pass prop (object/backstage-pass).")
    empty_scene()
    obj = build().finish("backstage-pass")
    shift = rest(obj)
    # Hold right by the brass clip / swivel bail so the entire VIP CREW pass hangs cleanly below!
    grip = gltf(blender((0.0, 0.162, 0.0)) + shift)
    anchor("anchor_grip", (grip.x, grip.y, grip.z))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"backstage-pass: {tris} triangles")
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import item_previews

        item_previews(obj, os.path.abspath(args.previews), 0.28, held=True)


if __name__ == "__main__":
    main()
