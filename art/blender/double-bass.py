"""The double bass, object/double-bass (#486, #631): one of Act 2's band instruments, played upright.
A clay-varnished violin-family body with arched bevelled top and back plates overhanging darker
ribs, crisp C-bout corners, S-curved f-holes, carved two-foot bridge, bevelled ebony tailpiece
and fingerboard, tapered maple neck with heel, hollow pegbox with coiled spiral scroll and brass
tuning keys, four strings, and rubber-tipped chrome endpin. Two-handed like the guitars
(`anchor_grip` on the holder's front): it stands on the floor at the holder's front left, leaning
back to them; the `bass` clip plays it.

    blender -b --factory-startup --python art/blender/double-bass.py -- \\
        --out frontend/public/models/objects/double-bass.glb \\
        [--previews docs/screenshots/blender/double-bass]

Built from scratch every run, <= 2,000 tris, glTF axes, standing on its endpin, its front to +z,
with the origin at the middle of what it rests on.
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, plate, tube

COLOURS = {
    "top": "#C98A6C",      # STYLE.md Horizon clay: arched varnished spruce top & back
    "ribs": "#8A5A44",     # warm chestnut ribs, neck & coiled scroll
    "purfling": "#5A332D", # STYLE.md Brick shade: edge bevel accent & pegbox recess
    "ebony": "#26272E",    # STYLE.md Slot ink: fingerboard, tailpiece, f-holes, endpin foot
    "bridge": "#D9CDB4",   # STYLE.md Flyer paper: carved maple bridge & nut
    "chrome": "#CFC9BE",   # STYLE.md icon stroke: endpin rod & tuning machines
    "strings": "#E3C58A",  # STYLE.md Sign gold: wound bass strings
}

#: Smooth violin-family double bass right-half contour (x, y) from bottom to top shoulders.
HALF = [
    (0.000, 0.120),
    (0.110, 0.125),
    (0.195, 0.155),
    (0.252, 0.215),
    (0.272, 0.300),
    (0.264, 0.395),
    (0.232, 0.478),
    (0.244, 0.502),  # lower C-bout corner
    (0.184, 0.545),
    (0.162, 0.615),  # pinched waist
    (0.182, 0.685),
    (0.218, 0.722),  # upper C-bout corner
    (0.214, 0.785),
    (0.198, 0.865),
    (0.160, 0.940),
    (0.105, 0.995),
    (0.052, 1.032),
    (0.000, 1.045),
]

DEPTH = 0.156
LEAN, TURN = -10, -15
#: Exact contract anchor_grip for two-handed front hold (protagonist belly).
GRIP = (-0.18, 0.67, -0.21)


def _full_outline(half: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    right = list(half)
    left = [(-x, y) for x, y in reversed(right[1:-1])]
    return right + left


def _scaled(pts: Sequence[tuple[float, float]], s: float, cy: float = 0.58) -> list[tuple[float, float]]:
    return [(x * s, cy + (y - cy) * s) for x, y in pts]


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    row_parts: dict[int, str] | None = None,
) -> None:
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    all_faces = []

    def paint(faces, p_name: str) -> None:
        idx = _slot(body, p_name)
        for f in faces:
            f.material_index = idx
            f.smooth = False
        all_faces.extend(faces)

    for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:])):
        row_faces = []
        for i in range(n):
            j = (i + 1) % n
            try:
                row_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
        paint(row_faces, (row_parts or {}).get(r_idx, part))

    if pole_start is not None:
        pv = bm.verts.new(blender(pole_start))
        cap = []
        for i in range(n):
            j = (i + 1) % n
            try:
                cap.append(bm.faces.new((pv, v_rings[0][j], v_rings[0][i])))
            except ValueError:
                pass
        paint(cap, (row_parts or {}).get(-1, part))

    if pole_end is not None:
        pv = bm.verts.new(blender(pole_end))
        cap = []
        for i in range(n):
            j = (i + 1) % n
            try:
                cap.append(bm.faces.new((v_rings[-1][i], v_rings[-1][j], pv)))
            except ValueError:
                pass
        paint(cap, (row_parts or {}).get(len(v_rings) - 1, part))

    if all_faces:
        bmesh.ops.recalc_face_normals(bm, faces=all_faces)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})
    lean = placed((LEAN, TURN, 0))

    def at(turn=(0, 0, 0), move=(0, 0, 0)):
        inner = placed(turn, move)
        return lambda p: lean(inner(p))

    # 1. Arched violin-family body: overhanging bevelled top & back plates over inset ribs
    outline = _full_outline(HALF)
    ribs_out = _scaled(outline, 0.962)
    arch_in = _scaled(outline, 0.68)
    hd = DEPTH / 2.0
    body_rings = [
        [lean((x, y, -hd - 0.014)) for x, y in arch_in],
        [lean((x, y, -hd - 0.004)) for x, y in outline],
        [lean((x, y, -hd + 0.005)) for x, y in ribs_out],
        [lean((x, y, hd - 0.005)) for x, y in ribs_out],
        [lean((x, y, hd + 0.004)) for x, y in outline],
        [lean((x, y, hd + 0.018)) for x, y in arch_in],
    ]
    add_loft(
        body,
        body_rings,
        "ribs",
        pole_start=lean((0.0, 0.56, -hd - 0.020)),
        pole_end=lean((0.0, 0.56, hd + 0.028)),
        row_parts={-1: "ribs", 0: "ribs", 1: "purfling", 2: "ribs", 3: "purfling", 4: "top", 5: "top"},
    )

    front = hd + 0.022

    # 2. Classic S-curved f-holes with round upper & lower eyes flanking the bridge
    upright = at((90, 0, 0))
    for side in (-1, 1):
        f_pts = [
            (0.088, -0.425),
            (0.112, -0.435),
            (0.118, -0.460),
            (0.105, -0.515),
            (0.108, -0.585),
            (0.095, -0.625),
            (0.072, -0.620),
            (0.082, -0.595),
            (0.091, -0.525),
            (0.095, -0.455),
        ]
        plate(body, [(side * x, z) for x, z in f_pts], "ebony", upright, thick=0.003, lift=front)
        # Upper & lower circular f-hole eyes
        for ex, ey, er in ((0.084, 0.612, 0.011), (0.104, 0.436, 0.013)):
            lathe(body, [(0.0, 0.0), (0.0, er), (0.004, er), (0.004, 0.0)], "ebony", at((90, 0, 0), (side * ex, ey, front)), sides=8)

    # 3. Bevelled ebony tailpiece + tailgut wire to the bottom saddle
    tp_rings = [
        [lean(p) for p in ((-0.026, 0.175, front - 0.002), (0.026, 0.175, front - 0.002), (0.022, 0.175, front + 0.016), (-0.022, 0.175, front + 0.016))],
        [lean(p) for p in ((-0.044, 0.395, front + 0.022), (0.044, 0.395, front + 0.022), (0.038, 0.395, front + 0.042), (-0.038, 0.395, front + 0.042))],
    ]
    add_loft(body, tp_rings, "ebony", pole_start=lean((0.0, 0.175, front + 0.007)), pole_end=lean((0.0, 0.395, front + 0.032)))
    for side in (-1, 1):
        tube(body, [lean((side * 0.016, 0.178, front + 0.006)), lean((side * 0.010, 0.125, front - 0.010)), lean((0.0, 0.118, 0.015))], 0.0035, "ebony", sides=4)

    # 4. Carved maple two-foot bridge with arched top crown & central cutout
    by = 0.478
    # Two bridge feet standing on the arched soundboard
    for side in (-1, 1):
        foot_rings = [
            [lean(p) for p in ((side * 0.024, by - 0.010, front - 0.002), (side * 0.068, by - 0.010, front - 0.005), (side * 0.068, by + 0.010, front - 0.005), (side * 0.024, by + 0.010, front - 0.002))],
            [lean(p) for p in ((side * 0.020, by - 0.008, front + 0.028), (side * 0.056, by - 0.008, front + 0.028), (side * 0.056, by + 0.008, front + 0.028), (side * 0.020, by + 0.008, front + 0.028))],
        ]
        add_loft(body, foot_rings, "bridge", pole_start=lean((side * 0.046, by, front)), pole_end=lean((side * 0.038, by, front + 0.028)))
    # Upper arched bridge crown spanning both feet
    crown_rings = [
        [lean(p) for p in ((-0.058, by - 0.008, front + 0.026), (0.058, by - 0.008, front + 0.026), (0.058, by + 0.008, front + 0.026), (-0.058, by + 0.008, front + 0.026))],
        [lean(p) for p in ((-0.052, by - 0.005, front + 0.062), (0.052, by - 0.005, front + 0.062), (0.052, by + 0.005, front + 0.062), (-0.052, by + 0.005, front + 0.062))],
        [lean(p) for p in ((-0.024, by - 0.004, front + 0.072), (0.024, by - 0.004, front + 0.072), (0.024, by + 0.004, front + 0.072), (-0.024, by + 0.004, front + 0.072))],
    ]
    add_loft(body, crown_rings, "bridge", pole_start=lean((0.0, by, front + 0.026)), pole_end=lean((0.0, by, front + 0.072)))

    # 5. Tapered C-profile maple neck with graceful heel + arched ebony fingerboard & nut
    neck_rings = [
        [lean(p) for p in ((-0.034, 0.990, 0.062), (0.034, 0.990, 0.062), (0.032, 0.990, -0.048), (0.0, 0.990, -0.058), (-0.032, 0.990, -0.048))],
        [lean(p) for p in ((-0.030, 1.070, 0.056), (0.030, 1.070, 0.056), (0.027, 1.070, -0.018), (0.0, 1.070, -0.030), (-0.027, 1.070, -0.018))],
        [lean(p) for p in ((-0.024, 1.415, 0.030), (0.024, 1.415, 0.030), (0.022, 1.415, -0.014), (0.0, 1.415, -0.022), (-0.022, 1.415, -0.014))],
    ]
    add_loft(body, neck_rings, "ribs", pole_start=lean((0.0, 0.990, 0.0)), pole_end=lean((0.0, 1.415, 0.01)))

    # Arched ebony fingerboard cantilevering smoothly over the arched top plate
    fb_rings = [
        [lean(p) for p in ((-0.046, 0.595, front + 0.026), (0.046, 0.595, front + 0.026), (0.044, 0.595, front + 0.042), (0.0, 0.595, front + 0.052), (-0.044, 0.595, front + 0.042))],
        [lean(p) for p in ((-0.035, 1.020, 0.062), (0.035, 1.020, 0.062), (0.033, 1.020, 0.075), (0.0, 1.020, 0.083), (-0.033, 1.020, 0.075))],
        [lean(p) for p in ((-0.025, 1.415, 0.028), (0.025, 1.415, 0.028), (0.024, 1.415, 0.042), (0.0, 1.415, 0.048), (-0.024, 1.415, 0.042))],
    ]
    add_loft(body, fb_rings, "ebony", pole_start=lean((0.0, 0.595, front + 0.038)), pole_end=lean((0.0, 1.415, 0.038)))
    # Maple/bone string nut at top of fingerboard
    nut_rings = [
        [lean(p) for p in ((-0.025, 1.413, 0.030), (0.025, 1.413, 0.030), (0.024, 1.413, 0.052), (-0.024, 1.413, 0.052))],
        [lean(p) for p in ((-0.025, 1.425, 0.029), (0.025, 1.425, 0.029), (0.024, 1.425, 0.051), (-0.024, 1.425, 0.051))],
    ]
    add_loft(body, nut_rings, "bridge", pole_start=lean((0.0, 1.413, 0.040)), pole_end=lean((0.0, 1.425, 0.040)))

    # 6. Sculpted hollow-look pegbox & coiled spiral scroll volute
    pb_rings = [
        [lean(p) for p in ((-0.026, 1.422, -0.024), (0.026, 1.422, -0.024), (0.028, 1.422, 0.032), (-0.028, 1.422, 0.032))],
        [lean(p) for p in ((-0.028, 1.475, -0.032), (0.028, 1.475, -0.032), (0.028, 1.475, 0.028), (-0.028, 1.475, 0.028))],
        [lean(p) for p in ((-0.024, 1.532, -0.036), (0.024, 1.532, -0.036), (0.022, 1.532, 0.018), (-0.022, 1.532, 0.018))],
    ]
    add_loft(body, pb_rings, "ribs", pole_start=lean((0.0, 1.422, 0.0)), pole_end=lean((0.0, 1.532, -0.01)))
    # Dark recessed channel on the front of the pegbox
    ch_rings = [
        [lean(p) for p in ((-0.015, 1.430, 0.028), (0.015, 1.430, 0.028), (0.015, 1.430, 0.036), (-0.015, 1.430, 0.036))],
        [lean(p) for p in ((-0.013, 1.525, 0.016), (0.013, 1.525, 0.016), (0.013, 1.525, 0.024), (-0.013, 1.525, 0.024))],
    ]
    add_loft(body, ch_rings, "purfling", pole_start=lean((0.0, 1.430, 0.032)), pole_end=lean((0.0, 1.525, 0.020)))

    # Coiled spiral scroll curving gracefully up and over the top of the pegbox
    scroll_spine = []
    scroll_r = []
    cy_s, cz_s = 1.556, -0.008
    for i in range(11):
        t = i / 10.0
        ang = math.radians(-115 + 315 * t)
        rad = 0.036 * (1.0 - 0.62 * t)
        scroll_spine.append(lean((0.0, cy_s + rad * math.sin(ang), cz_s + rad * math.cos(ang))))
        scroll_r.append(0.022 * (1.0 - 0.55 * t))
    tube(body, scroll_spine, scroll_r, "ribs", sides=6)
    # Turned scroll cheek bosses on either side
    lathe(body, [(-0.028, 0.0), (-0.028, 0.026), (-0.022, 0.030), (0.022, 0.030), (0.028, 0.026), (0.028, 0.0)], "ribs", at((0, 0, 90), (0.0, cy_s, cz_s)), sides=10)
    lathe(body, [(-0.032, 0.0), (-0.032, 0.012), (0.032, 0.012), (0.032, 0.0)], "purfling", at((0, 0, 90), (0.0, cy_s, cz_s)), sides=8)

    # 7. Brass/chrome tuning machines: side gear plates + shafts + bevelled oval keys
    for side in (-1, 1):
        plate_rings = [
            [lean(p) for p in ((side * 0.026, 1.435, -0.022), (side * 0.026, 1.515, -0.028), (side * 0.026, 1.515, 0.006), (side * 0.026, 1.435, 0.012))],
            [lean(p) for p in ((side * 0.033, 1.435, -0.022), (side * 0.033, 1.515, -0.028), (side * 0.033, 1.515, 0.006), (side * 0.033, 1.435, 0.012))],
        ]
        add_loft(body, plate_rings, "chrome", pole_start=lean((side * 0.026, 1.475, -0.008)), pole_end=lean((side * 0.033, 1.475, -0.008)))
        for py in (1.452, 1.500):
            pz = -0.006 if py < 1.48 else -0.012
            tube(body, [lean((side * 0.028, py, pz)), lean((side * 0.068, py, pz))], 0.0055, "chrome", sides=6)
            # Rounded clover/oval tuner paddle
            lathe(body, [(-0.004, 0.0), (-0.004, 0.014), (0.004, 0.014), (0.004, 0.0)], "chrome", at((90, 0, 0), (side * 0.076, py, pz)), sides=8)

    # 8. Four heavy strings from tailpiece over arched bridge to nut & pegbox
    for i, x in enumerate((-0.024, -0.008, 0.008, 0.024)):
        r = 0.0028 - i * 0.0003
        tube(
            body,
            [
                lean((x * 0.85, 0.395, front + 0.040)),
                lean((x * 1.45, by, front + 0.072 - abs(x) * 0.12)),
                lean((x * 0.68, 1.418, 0.052)),
                lean((x * 0.45, 1.465 + (i % 2) * 0.035, 0.012)),
            ],
            r,
            "strings",
            sides=3,
        )

    # 9. Chrome endpin rod, ebony collar at body base, and dark rubber floor tip
    lathe(body, [(0.0, 0.0), (0.0, 0.008), (0.018, 0.010), (0.020, 0.0)], "ebony", lean, sides=8)
    lathe(body, [(0.018, 0.0), (0.018, 0.0065), (0.105, 0.0075), (0.105, 0.0)], "chrome", lean, sides=8)
    lathe(body, [(0.102, 0.0), (0.102, 0.016), (0.120, 0.026), (0.138, 0.026), (0.138, 0.0)], "ebony", lean, sides=10)
    return body


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    obj = build().finish("double-bass")
    # The endpin's tip rests cleanly at y = 0.
    low = min(v.co.z for v in obj.data.vertices)
    for v in obj.data.vertices:
        v.co.z -= low
    anchor("anchor_grip", GRIP)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 1.75, "holding-pen")


if __name__ == "__main__":
    main()
