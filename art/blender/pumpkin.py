"""Chunky 4 kg autumn Co-op pumpkin, object/pumpkin: angular, deeply ribbed low-poly autumn
pumpkin in warm burnt-orange/ochre with a deep recessed crown dimple, a twisted dark woody stem,
a small curled vine leaf draping over one shoulder rib, and a jaunty low-poly tendril.

Built from scratch every run, <= 2,000 tris, origin at base centre (y = 0), glTF axes (+Y up,
+Z front), with `anchor_grip`.

    blender -b --factory-startup --python art/blender/pumpkin.py -- \\
        --out frontend/public/models/objects/pumpkin.glb \\
        [--previews docs/screenshots/blender/pumpkin]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import pipe
from lib.palette import material
from lib.props import Place, placed

COLOURS = {
    "pumpkin": "#CF662A",        # warm burnt-orange autumn pumpkin skin
    "pumpkin-rib": "#BA5522",    # deeper burnt-ochre recessed creases & crown dimple
    "pumpkin-warm": "#DD7D38",   # warm ochre-orange sunlit shoulder accent
    "stem": "#3E2D20",           # twisted dark woody stem
    "stem-cut": "#7A5B3E",       # lighter snapped woody stem tip bevel
    "leaf": "#3E5E44",           # STYLE.md Leaf: curled autumn pumpkin leaf
    "leaf-dark": "#2F4A36",      # STYLE.md Stem: leaf vein / vine tendril
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def build_ribbed_pumpkin(body: Body) -> None:
    """Chunky 10-ribbed low-poly pumpkin (~27 cm diameter, ~20.5 cm body height) with crisp angular
    vertical ribs and deep inset creases so the two-tone toon ramp slices cleanly across every lobe."""
    bm = body.bm
    slot_body = _slot(body, "pumpkin")
    slot_rib = _slot(body, "pumpkin-rib")
    slot_warm = _slot(body, "pumpkin-warm")

    lobes = 10
    # 3 vertices per lobe: crease -> left shoulder -> ridge -> (next crease).
    # Actually 2 vertices per lobe (crease, ridge) gives super sharp angular facets, while 3 per lobe
    # (crease, left-cheek, right-cheek) gives plump blocky rounded-bevelled lobes!
    # 3 verts/lobe * 10 lobes = 30 radial verts * 7 vertical bands = 210 quads = 420 tris! Plenty of budget!
    per_lobe = 3
    sides = lobes * per_lobe

    # Vertical profile: (y, base_r, rib_depth, y_rib_lift)
    # Recessed base at y = 0, heavy broad lower belly, full chunky shoulders, recessed crown dimple!
    profile = (
        (0.008, 0.000, 0.000, 0.000),   # recessed underside pole
        (0.000, 0.068, 0.006, 0.000),   # flat resting foot ring
        (0.032, 0.116, 0.015, 0.003),   # lower rounded belly
        (0.088, 0.138, 0.020, 0.004),   # broadest chunky waist
        (0.146, 0.132, 0.019, 0.005),   # upper shoulder
        (0.186, 0.104, 0.015, 0.007),   # high bumpy crown ridge
        (0.194, 0.056, 0.008, 0.004),   # inner lip descending into stem hollow
        (0.174, 0.026, 0.003, 0.000),   # recessed stem socket
        (0.172, 0.000, 0.000, 0.000),   # crown pole
    )

    rings = []
    for r_idx, (y, base_r, depth, y_lift) in enumerate(profile):
        if base_r <= 1e-6:
            rings.append([bm.verts.new(blender((0.0, y, 0.0)))])
            continue
        ring = []
        for lobe in range(lobes):
            # Subtle organic variation per lobe so it feels hand-grown, never machine-cloned!
            lobe_scale = 1.0 + 0.045 * math.sin(2.0 * lobe + 0.6) + 0.025 * math.cos(3.0 * lobe - 0.4)
            for sub in range(per_lobe):
                k = lobe * per_lobe + sub
                # sub == 0: sharp crease valley; sub == 1 & 2: angular bevelled rib cheeks!
                a = 2.0 * math.pi * (lobe + (0.0 if sub == 0 else (0.34 if sub == 1 else 0.66))) / lobes
                if sub == 0:
                    rad = (base_r - depth * 0.85) * lobe_scale
                    yy = y - y_lift * 0.45
                else:
                    rad = (base_r + depth * 0.42) * lobe_scale
                    yy = y + y_lift
                # Slight natural lopsidedness (heavier on one side)
                x = rad * math.sin(a) * 1.03
                z = rad * math.cos(a) * 0.98
                # Keep foot ring flat on y = 0
                if r_idx == 1:
                    yy = 0.0
                ring.append(bm.verts.new(blender((x, yy, z))))
        rings.append(ring)

    faces = []
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        for k in range(sides):
            j = (k + 1) % sides
            sub = k % per_lobe
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))

            # Paint deep vertical crease walls & crown socket in deeper burnt-ochre, main rib
            # faces in burnt-orange, and upper sunlit shoulder facets with warm ochre-orange!
            if idx >= 6 or idx == 0:
                f.material_index = slot_rib
            elif sub in (0, 2) and idx in (2, 3, 4):
                f.material_index = slot_rib if sub == 2 else slot_body
            elif sub == 1 and idx == 4:
                f.material_index = slot_warm
            else:
                f.material_index = slot_body
            f.smooth = False
            faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)


def build_woody_stem_and_leaf(body: Body) -> None:
    """Fluted 5-ridged twisted dark woody stem rising from the crown dimple, plus a curled angular
    pumpkin leaf and spiral vine tendril."""
    bm = body.bm
    slot_stem = _slot(body, "stem")
    slot_cut = _slot(body, "stem-cut")

    # 1. Twisted fluted 5-sided woody stalk with wide gripping calyx base!
    # Stations: (x, y, z, radius, twist_deg, tilt_z_deg)
    stations = (
        (0.000, 0.168, 0.000, 0.036, 0.0),    # flared calyx base gripping the crown dimple
        (0.002, 0.184, 0.001, 0.025, 10.0),
        (0.006, 0.204, 0.002, 0.019, 24.0),
        (0.013, 0.226, 0.000, 0.015, 42.0),
        (0.024, 0.246, -0.004, 0.013, 62.0),
        (0.036, 0.258, -0.008, 0.011, 78.0),  # twisted angular snapped top
    )
    sides = 10  # 5 alternating ridges & flutes!
    rings = []
    for s_idx, (cx, cy, cz, r, twist) in enumerate(stations):
        ring = []
        tw = math.radians(twist)
        for k in range(sides):
            a = 2.0 * math.pi * k / sides + tw
            # Fluted star-pentagon cross-section (stronger at base calyx!)
            flute = 1.22 if k % 2 == 0 else 0.78
            if s_idx == 0:
                flute = 1.38 if k % 2 == 0 else 0.72
            rr = r * flute
            # Tilt the upper cross-section slightly along the bend direction (+X)
            dx = rr * math.cos(a)
            dz = rr * math.sin(a)
            dy = -dx * 0.22 if s_idx >= 3 else 0.0
            ring.append(bm.verts.new(blender((cx + dx, cy + dy, cz + dz))))
        rings.append(ring)

    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = slot_stem
            f.smooth = False
            faces.append(f)
    # Snapped woody top bevel cap in lighter woody cut tone.
    top_cap = bm.faces.new(rings[-1])
    top_cap.material_index = slot_cut
    top_cap.smooth = False
    faces.append(top_cap)
    bmesh.ops.recalc_face_normals(bm, faces=faces)

    # 2. Curled angular 3-lobed autumn pumpkin vine leaf draping over the front-left shoulder!
    # Built as a folded curved 3D faceted blade (never a flat rectangle) attached by a short petiole.
    pipe(
        body,
        [
            (0.004, 0.198, 0.006),
            (-0.018, 0.214, 0.026),
            (-0.042, 0.212, 0.048),
        ],
        [0.0048, 0.0040, 0.0034],
        "leaf-dark",
        sides=5,
    )

    lp: Place = placed(turn=(24.0, -34.0, 14.0), move=(-0.042, 0.212, 0.048))
    # Central main leaf lobe (folded along midrib so left & right halves catch different toon tones!)
    body.hull(
        [
            lp((0.000, 0.000, 0.000)),
            lp((-0.028, 0.010, 0.026)),
            lp((-0.034, -0.002, 0.062)),
            lp((0.000, -0.016, 0.094)),
            lp((0.032, -0.002, 0.062)),
            lp((0.028, 0.010, 0.026)),
            lp((0.000, 0.004, 0.044)),
        ],
        "leaf",
    )
    # Side left & right flared maple-like pumpkin leaf lobes!
    for sx in (-1.0, 1.0):
        body.hull(
            [
                lp((0.000, 0.002, 0.010)),
                lp((sx * 0.024, 0.010, 0.012)),
                lp((sx * 0.052, 0.000, 0.034)),
                lp((sx * 0.042, -0.004, 0.052)),
                lp((sx * 0.016, 0.002, 0.040)),
                lp((sx * 0.026, 0.008, 0.028)),
            ],
            "leaf",
        )
    # Crisp dark midrib vein proud along the leaf centre.
    body.hull(
        [
            lp((-0.0030, 0.002, 0.002)),
            lp((0.0030, 0.002, 0.002)),
            lp((0.0022, 0.009, 0.046)),
            lp((-0.0022, 0.009, 0.046)),
            lp((0.000, -0.010, 0.082)),
        ],
        "leaf-dark",
    )

    # 3. Curly spiral autumn vine tendril springing off the right side of the stem!
    tendril: list[Point] = []
    for i in range(13):
        t = i / 12.0
        ang = t * math.pi * 2.8
        rad = 0.012 * (1.0 - 0.35 * t)
        tx = 0.016 + 0.052 * t + rad * math.cos(ang) * 0.4
        ty = 0.212 + 0.012 * math.sin(t * math.pi) + rad * math.sin(ang)
        tz = 0.014 + 0.036 * t + rad * math.cos(ang)
        tendril.append((tx, ty, tz))
    pipe(body, tendril, [0.0032 - 0.0014 * (i / 12.0) for i in range(13)], "leaf-dark", sides=5)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)
    build_ribbed_pumpkin(body)
    build_woody_stem_and_leaf(body)
    return body


def main() -> None:
    args = arguments("Build the chunky 4 kg autumn pumpkin prop (object/pumpkin).")
    empty_scene()
    obj = build().finish("pumpkin")
    anchor("anchor_grip", (0.0, 0.075, 0.0))
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"pumpkin: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_hand, inventory, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()
        turnaround(obj, folder, 0.32)
        centre = blender((0.0, 0.125, 0.0))
        cam = camera("above", centre + blender((-0.24, 0.65, 0.95)), centre, ortho=0.36)
        render(os.path.join(folder, "above.png"), cam)
        fl.hide_render = True
        inventory(obj, folder)
        fl.hide_render = False
        in_hand(obj, folder)


if __name__ == "__main__":
    main()
