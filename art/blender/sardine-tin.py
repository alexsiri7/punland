"""Classic 1 kg oval steel tin of sardines, object/sardine-tin: bevelled oval-rounded steel
sardine tin with vintage red-and-cream seaside side band, partially rolled-back key-curled tin
lid with slotted brass-tinted opener key, glossy amber oil pool, and three tidy angular
silver-blue sardines nestled head-to-tail inside.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/sardine-tin.py -- \\
        --out frontend/public/models/objects/sardine-tin.glb \\
        [--previews docs/screenshots/blender/sardine-tin]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import pipe, rounded_rect
from lib.palette import material
from lib.props import Place, placed

COLOURS = {
    "tin": "#9BA2AE",          # brushed steel sardine tin body & lid
    "tin-bright": "#C8CED8",   # bright rolled rim lip & lid highlight edge
    "tin-dark": "#5F6572",     # recessed tin interior wall & shadow seam
    "label-red": "#C8483B",    # STYLE.md Poster red: vintage seaside tin band
    "label-cream": "#EAE0CC",  # cream maritime stripe on tin flank
    "label-blue": "#3B5E74",   # deep coastal navy pinstripe
    "key-brass": "#D6B062",    # slotted sardine tin opener key (distinct warm metal accent!)
    "oil": "#C98D2E",          # rich amber oil bath inside the tin
    "oil-glint": "#F2C96B",    # glossy oil surface highlights
    "fish-back": "#5D7B94",    # angular silver-blue sardine dorsal back
    "fish-silver": "#BCC8D4",  # gleaming silver sardine flank
    "fish-dark": "#3A5066",    # deep steel-blue spine & tail fin accent
    "eye": "#1C1D22",          # crisp sardine eye dot
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def build_tin_body(body: Body) -> None:
    """Bevelled rounded-rectangle oval steel sardine tin (~18.6 cm x 12.0 cm x 5.2 cm) with
    crimped bottom bead, vintage seaside label wrap, bright rolled top rim, and deep open basin."""
    bm = body.bm

    # Classic oval-cornered stadium footprint: hx = 0.092, hz = 0.058, corner r = 0.036.
    # Profile rings: (y, scale_x, scale_z, material_to_next)
    # Closed outer shell descending into the open recessed interior basin!
    hx, hz, cr = 0.092, 0.058, 0.036
    base_loop = rounded_rect(hx, hz, cr, segs=3)
    n = len(base_loop)

    # Outer & inner loft stations: (y, inset, part_for_band_to_next)
    stations = (
        (0.000, 0.005, "tin-dark"),     # bevelled bottom heel
        (0.005, 0.000, "tin"),          # lower steel crimp
        (0.011, 0.001, "label-blue"),   # bottom coastal navy stripe
        (0.016, 0.000, "label-red"),    # bold vintage poster-red label band
        (0.032, -0.001, "label-cream"), # crisp cream seaside stripe
        (0.040, -0.001, "label-red"),   # upper red accent
        (0.044, 0.000, "tin"),          # upper steel body
        (0.049, -0.003, "tin-bright"),  # rolled outward metal lip!
        (0.053, -0.002, "tin-bright"),  # rolled rim top edge
        (0.053, 0.004, "tin-dark"),     # inner rolled lip return
        (0.047, 0.005, "tin-dark"),     # inner vertical metal wall down to oil surface
        (0.030, 0.007, "tin-dark"),     # interior basin wall beneath oil
    )

    rings = []
    for y, inset, _ in stations:
        # Shrink/expand loop cleanly using rounded_rect with adjusted half-extents.
        r_loop = rounded_rect(max(0.01, hx - inset), max(0.01, hz - inset), max(0.006, cr - inset), segs=3)
        rings.append([bm.verts.new(blender((x, y, z))) for x, z in r_loop])

    faces = []
    # Bottom cap
    f_bot = bm.faces.new(list(reversed(rings[0])))
    f_bot.material_index = _slot(body, "tin-dark")
    f_bot.smooth = False
    faces.append(f_bot)

    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        slot = _slot(body, stations[idx][2])
        for k in range(n):
            j = (k + 1) % n
            f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot
            f.smooth = False
            faces.append(f)

    # Interior basin floor under the oil
    f_floor = bm.faces.new(rings[-1])
    f_floor.material_index = _slot(body, "tin-dark")
    f_floor.smooth = False
    faces.append(f_floor)

    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Amber oil surface filling the open basin cleanly at y = 0.036!
    oil_loop = rounded_rect(hx - 0.0065, hz - 0.0065, cr - 0.0065, segs=3)
    oil_verts = [bm.verts.new(blender((x, 0.036, z))) for x, z in oil_loop]
    f_oil = bm.faces.new(oil_verts)
    f_oil.normal_update()
    if f_oil.normal.z < 0:  # Blender +Z is glTF +Y
        f_oil.normal_flip()
    f_oil.material_index = _slot(body, "oil")
    f_oil.smooth = False

    # Glossy amber oil shimmer strips peeking between the sardines!
    for ox, oz, len_x, wid_z in (
        (-0.044, -0.028, 0.022, 0.006),
        (-0.006, 0.032, 0.026, 0.006),
        (-0.056, 0.008, 0.018, 0.005),
    ):
        g_verts = [
            bm.verts.new(blender((ox - len_x, 0.0372, oz - wid_z))),
            bm.verts.new(blender((ox + len_x, 0.0372, oz - wid_z * 0.7))),
            bm.verts.new(blender((ox + len_x * 0.8, 0.0372, oz + wid_z))),
            bm.verts.new(blender((ox - len_x * 0.9, 0.0372, oz + wid_z * 0.8))),
        ]
        fg = bm.faces.new(g_verts)
        fg.normal_update()
        if fg.normal.z < 0:
            fg.normal_flip()
        fg.material_index = _slot(body, "oil-glint")
        fg.smooth = False


def build_sardine(body: Body, place: Place, length: float = 0.118) -> None:
    """Crisp angular silver-blue sardine nestled half-submerged in the oil: tapered torpedo body,
    blue-steel dorsal ridge, silver flanks, tiny eye dot, and flared V-notched angular tail fin."""
    bm = body.bm
    slot_back = _slot(body, "fish-back")
    slot_silver = _slot(body, "fish-silver")
    slot_dark = _slot(body, "fish-dark")

    # Stations along X from head (-hl) to tail base (+hl): (u_frac, half_width_z, top_y, bot_y)
    hl = length * 0.5
    stations = (
        (-1.00, 0.003, 0.004, -0.002),   # pointed snout tip
        (-0.74, 0.011, 0.012, -0.006),   # gill/head swell
        (-0.32, 0.0135, 0.014, -0.007),  # plump mid-body
        (0.18, 0.012, 0.0125, -0.006),   # tapering body
        (0.62, 0.007, 0.008, -0.004),    # narrow tail peduncle
        (0.84, 0.0035, 0.005, -0.002),   # tail wrist
    )

    # 6-point hexagonal cross-section per station (top dorsal ridge, upper flanks, lower flanks, belly).
    rings = []
    for uf, hw, ty, by in stations:
        x = uf * hl
        my = (ty + by) * 0.5
        pts = (
            (x, ty, 0.0),               # 0: top dorsal spine
            (x, my + (ty - my) * 0.45, hw),   # 1: upper +Z flank
            (x, my - (my - by) * 0.45, hw * 0.85),  # 2: lower +Z belly
            (x, by, 0.0),               # 3: bottom belly keel
            (x, my - (my - by) * 0.45, -hw * 0.85),  # 4: lower -Z belly
            (x, my + (ty - my) * 0.45, -hw),  # 5: upper -Z flank
        )
        rings.append([bm.verts.new(blender(place(p))) for p in pts])

    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(6):
            j = (k + 1) % 6
            f = bm.faces.new((a[k], b[k], b[j], a[j]))
            if k in (0, 5):
                f.material_index = slot_back
            else:
                f.material_index = slot_silver
            f.smooth = False
            faces.append(f)

    # Cap snout & tail wrist
    f_head = bm.faces.new(list(reversed(rings[0])))
    f_head.material_index = slot_back
    f_head.smooth = False
    faces.append(f_head)
    f_tail = bm.faces.new(rings[-1])
    f_tail.material_index = slot_dark
    f_tail.smooth = False
    faces.append(f_tail)
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Crisp thin dark dorsal stripe fin crest along the back!
    body.hull(
        [
            place((-hl * 0.35, 0.013, -0.0018)),
            place((-hl * 0.35, 0.013, 0.0018)),
            place((hl * 0.25, 0.0115, -0.0014)),
            place((hl * 0.25, 0.0115, 0.0014)),
            place((-hl * 0.05, 0.0165, 0.0)),
        ],
        "fish-dark",
    )

    # Flared angular forked tail fin (two V-lobes extending cleanly to +1.08 * hl)!
    for sz in (-1.0, 1.0):
        body.hull(
            [
                place((hl * 0.80, 0.003, 0.0)),
                place((hl * 0.80, 0.000, 0.0)),
                place((hl * 1.06, 0.006, sz * 0.012)),
                place((hl * 1.06, 0.002, sz * 0.011)),
                place((hl * 0.94, 0.0035, sz * 0.002)),
            ],
            "fish-dark",
        )

    # Crisp dark sardine eye dots nestled flush on both upper cheeks near the snout!
    for sz in (-1.0, 1.0):
        body.hull(
            [
                place((-hl * 0.72 - 0.0020, 0.0088, sz * 0.0076)),
                place((-hl * 0.72 + 0.0020, 0.0088, sz * 0.0076)),
                place((-hl * 0.72, 0.0108, sz * 0.0076)),
                place((-hl * 0.72, 0.0068, sz * 0.0076)),
                place((-hl * 0.72, 0.0088, sz * 0.0094)),
            ],
            "eye",
        )


def build_rolled_lid_and_key(body: Body) -> None:
    """Partially peeled-back tin lid curled cleanly onto a classic slotted brass opener key
    on the right end of the tin (leaving ~70% of the tin wide open so the sardines shine!)."""
    bm = body.bm
    slot_lid = _slot(body, "tin-bright")
    slot_under = _slot(body, "tin")
    slot_dark = _slot(body, "tin-dark")

    # 1. Remaining unpeeled lip of the lid still attached at the far-right end (+X: 0.054 .. 0.088).
    #    Built as a thin metallic plate bridging from the right rim up into the curled coil!
    z_half = 0.048
    lid_w = 0.044  # half-width of the curled metal strip along Z
    curl_x = 0.048
    curl_y = 0.065

    # Spiral curl profile (cross-section in XY plane, extruded across Z = [-lid_w, +lid_w]):
    # Starts flat at the right rim (0.084, 0.051), rises up and coils 1.6 turns around (curl_x, curl_y)!
    spiral_pts = []
    # Attached right-rim tail
    spiral_pts.append((0.084, 0.0515))
    spiral_pts.append((0.068, 0.0525))
    spiral_pts.append((0.055, 0.0535))
    # Spiraling coil (15 angular steps = ~540 deg tight curl!)
    steps = 15
    for i in range(steps + 1):
        t = i / steps
        ang = -math.pi * 0.5 + t * math.pi * 2.85  # starts at bottom of roll, wraps up & inward
        rad = 0.0145 - 0.0068 * t
        px = curl_x + rad * math.cos(ang)
        py = curl_y + rad * math.sin(ang)
        spiral_pts.append((px, py))

    # Give the curled sheet real 2.2 mm thickness so both sides render cleanly with backface culling!
    thick = 0.0022
    outer_l, outer_r = [], []
    inner_l, inner_r = [], []
    m = len(spiral_pts)
    for i, (px, py) in enumerate(spiral_pts):
        # Local normal perpendicular to path tangent in XY
        if i == 0:
            dx, dy = spiral_pts[1][0] - px, spiral_pts[1][1] - py
        elif i == m - 1:
            dx, dy = px - spiral_pts[i - 1][0], py - spiral_pts[i - 1][1]
        else:
            dx, dy = spiral_pts[i + 1][0] - spiral_pts[i - 1][0], spiral_pts[i + 1][1] - spiral_pts[i - 1][1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        # Slight rounding taper at the very attached right corners so it stays inside the oval rim
        zw = lid_w * (0.68 if i == 0 else (0.90 if i == 1 else 1.0))
        outer_l.append(bm.verts.new(blender((px + nx * thick * 0.5, py + ny * thick * 0.5, -zw))))
        outer_r.append(bm.verts.new(blender((px + nx * thick * 0.5, py + ny * thick * 0.5, zw))))
        inner_l.append(bm.verts.new(blender((px - nx * thick * 0.5, py - ny * thick * 0.5, -zw))))
        inner_r.append(bm.verts.new(blender((px - nx * thick * 0.5, py - ny * thick * 0.5, zw))))

    faces = []
    for i in range(m - 1):
        # Outer skin
        f1 = bm.faces.new((outer_l[i], outer_l[i + 1], outer_r[i + 1], outer_r[i]))
        f1.material_index = slot_lid
        f1.smooth = False
        faces.append(f1)
        # Inner skin
        f2 = bm.faces.new((inner_r[i], inner_r[i + 1], inner_l[i + 1], inner_l[i]))
        f2.material_index = slot_under
        f2.smooth = False
        faces.append(f2)
        # Left & right coil edges
        f3 = bm.faces.new((inner_l[i], inner_l[i + 1], outer_l[i + 1], outer_l[i]))
        f3.material_index = slot_dark
        f3.smooth = False
        faces.append(f3)
        f4 = bm.faces.new((outer_r[i], outer_r[i + 1], inner_r[i + 1], inner_r[i]))
        f4.material_index = slot_dark
        f4.smooth = False
        faces.append(f4)

    # Cap both ends of the curled strip
    f_s = bm.faces.new((outer_l[0], outer_r[0], inner_r[0], inner_l[0]))
    f_s.material_index = slot_dark
    f_s.smooth = False
    faces.append(f_s)
    f_e = bm.faces.new((inner_l[-1], inner_r[-1], outer_r[-1], outer_l[-1]))
    f_e.material_index = slot_dark
    f_e.smooth = False
    faces.append(f_e)
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # 2. Classic slotted brass-tinted sardine opener key threaded through the roll axis,
    #    with its iconic bow handle sticking out prominently on the +Z front side!
    # Key shaft running right through the coil along Z (-0.056 .. +0.072).
    pipe(
        body,
        [(curl_x, curl_y, -0.054), (curl_x, curl_y, 0.074)],
        [0.0038, 0.0038],
        "key-brass",
        sides=6,
    )
    # Key bow ring loop angled jauntily at +22 deg at the +Z end of the shaft!
    kp: Place = placed(turn=(0.0, 0.0, 24.0), move=(curl_x, curl_y, 0.072))
    bow_pts: list[Point] = []
    for k in range(10):
        a = 2.0 * math.pi * k / 10
        # Classic oval/teardrop opener key bow sticking out along +Z & +Y
        bx = 0.014 * math.cos(a)
        by = 0.003 * math.sin(a)
        bz = 0.017 + 0.017 * math.sin(a)
        bow_pts.append((bx, by, bz))
    pipe(body, bow_pts, 0.0036, "key-brass", place=kp, sides=6, closed=True)
    _ = z_half


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    build_tin_body(body)

    # Three tidy angular silver-blue sardines nestled snugly side by side in the amber oil!
    # Packed alternating head-to-tail (outer two facing -X, middle one facing +X, slightly staggered).
    build_sardine(body, placed(turn=(0.0, 3.0, 0.0), move=(-0.018, 0.036, -0.025)), length=0.118)
    build_sardine(body, placed(turn=(0.0, 178.0, 0.0), move=(-0.014, 0.037, 0.000)), length=0.116)
    build_sardine(body, placed(turn=(0.0, -4.0, 0.0), move=(-0.016, 0.036, 0.025)), length=0.116)

    build_rolled_lid_and_key(body)
    return body


def main() -> None:
    args = arguments("Build the classic 1 kg tin of sardines prop (object/sardine-tin).")
    empty_scene()
    obj = build().finish("sardine-tin")
    anchor("anchor_grip", (0.0, -0.008, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"sardine-tin: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.24)
        centre = blender((0.005, 0.038, 0.005))
        cam = camera("above", centre + blender((-0.18, 0.52, 0.56)), centre, ortho=0.26)
        render(os.path.join(folder, "above.png"), cam)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)


if __name__ == "__main__":
    main()
