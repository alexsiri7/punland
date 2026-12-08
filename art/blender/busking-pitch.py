"""Busking pitch, object/busking-pitch (#613): an open battered hardshell guitar case lying on
the High Street pavement (~1.0 m long), lid propped open with plush burgundy velvet lining,
scuffed corners, gaffer tape & gig stickers, scattered coins and a crumpled banknote inside,
and a small wooden-framed chalk sign leaning on it reading "TIPS 4 TUNES" in Bebas Neue.

<= 2,000 tris (meets both the asset contract and #613), origin at the centre of its resting
base (y = 0), glTF axes (+Y up, +Z front).

    blender -b --factory-startup --python art/blender/busking-pitch.py -- \\
        --out frontend/public/models/objects/busking-pitch.glb \\
        [--previews docs/screenshots/blender/busking-pitch]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import REPO, camera, ground, render, stage, turnaround
from lib.props import placed, rest
from lib.scene import SIGN_FONT
from protagonist import _add_box_prism, _assign_part_and_skin, add_loft, add_solid_sheet

COLOURS = {
    "case-shell": "#2F2D35",   # STYLE.md Road: dark battered leatherette case exterior
    "case-trim": "#4A464E",    # STYLE.md Kerb: worn stitched binding & corner scuffs
    "tape": "#8E8B98",         # STYLE.md Label: gaffer tape patch on battered lid/side
    "velvet": "#6B303C",       # Warm muted burgundy-plum plush interior lining
    "velvet-dark": "#4B212A",  # Deeper shadow velvet in neck pocket & lid recess
    "handle": "#3A2418",       # Worn leather carrying handle
    "brass": "#C99A54",        # STYLE.md Lamp amber: latches, hinges, lid stay & copper coins
    "coin-gold": "#E3C58A",    # STYLE.md Sign gold: gold coins & chalk sign underline
    "silver": "#B8BCC8",       # Brushed silver coins
    "note": "#5FA39A",         # STYLE.md Spray teal: crumpled banknote
    "sticker-red": "#C8483B",  # STYLE.md Poster red: gig sticker on battered case
    "wood": "#6E4628",         # STYLE.md Guitar shade: chalk sign timber frame
    "slate": "#1C1D22",        # STYLE.md UI ground: chalkboard slate face
    "chalk": "#E8E4DC",        # STYLE.md UI text: chalk lettering & stub of chalk
}

# Symmetric 7-station guitar case contour along X (~1.00 m long), giving 14 perimeter points
# so caps can be built as clean concave-safe quad strips with zero crease artifacts.
# Each entry: (x, back_z, front_z)
CASE_STATIONS: list[tuple[float, float, float]] = [
    (-0.49, -0.07, 0.07),   # left end of lower bout
    (-0.43, -0.16, 0.16),   # lower bout left curve
    (-0.28, -0.19, 0.19),   # lower bout widest
    (-0.10, -0.135, 0.135), # pinched acoustic waist
    (0.05, -0.155, 0.155),  # upper bout
    (0.16, -0.095, 0.095),  # neck shoulder
    (0.49, -0.088, 0.088),  # headstock end
]


def _contour_ring(inset: float = 0.0) -> list[tuple[float, float]]:
    """14-point closed perimeter of the guitar case, optionally inset for the interior lining."""
    back = []
    front = []
    for idx, (x, bz, fz) in enumerate(CASE_STATIONS):
        ix = x + inset if idx == 0 else (x - inset if idx == len(CASE_STATIONS) - 1 else x)
        back.append((ix, bz + inset))
        front.append((ix, fz - inset))
    return back + list(reversed(front))


def _add_contour_cap(
    body: Body,
    ring_3d: list[Point],
    part: str,
    facing: Point,
) -> None:
    """Fills a 14-point symmetric guitar-case contour with 6 clean concave-safe quads whose
    normals point strictly toward `facing` (glTF axes)."""
    bm = body.bm
    verts = [bm.verts.new(blender(p)) for p in ring_3d]
    target_n = blender(facing)
    n_half = len(CASE_STATIONS)
    faces = []
    for i in range(n_half - 1):
        b0, b1 = verts[i], verts[i + 1]
        f1, f0 = verts[2 * n_half - 2 - i], verts[2 * n_half - 1 - i]
        face = bm.faces.new((b0, b1, f1, f0))
        face.normal_update()
        if face.normal.dot(target_n) < 0:
            face.normal_flip()
        faces.append(face)
    _assign_part_and_skin(body, faces, part, None, smooth=False, recalc_normals=False)


def build_guitar_case(body: Body) -> None:
    """Open battered hardshell guitar case lying flat on y = 0, lid propped open along -Z."""
    base_h = 0.096
    floor_y = 0.048  # plush padded velvet bed so coins & crumpled note read clearly!
    outer = _contour_ring(0.0)
    inner = _contour_ring(0.022)

    # 1. Lower case body walls (exterior -> bound top rim -> inner velvet walls)
    r_bot = [(x, 0.0, z) for x, z in outer]
    r_top_o = [(x, base_h, z) for x, z in outer]
    r_top_i = [(x, base_h, z) for x, z in inner]
    r_in_bot = [(x, floor_y, z) for x, z in inner]
    add_loft(
        body,
        [r_bot, r_top_o, r_top_i, r_in_bot],
        "case-shell",
        None,
        cap_start=False,
        cap_end=False,
        smooth=False,
        row_parts={1: "case-trim", 2: "velvet"},
    )
    _add_contour_cap(body, r_bot, "case-shell", facing=(0.0, -1.0, 0.0))
    _add_contour_cap(body, r_in_bot, "velvet", facing=(0.0, 1.0, 0.0))

    # Padded velvet neck-support cradle & covered accessory pocket in the neck box
    _add_box_prism(body, (0.14, 0.068, -0.066), (0.14, 0.068, 0.066), 0.028, 0.020, "velvet-dark", None, (0.0, 1.0, 0.0))
    _add_box_prism(body, (0.20, 0.072, 0.0), (0.33, 0.072, 0.0), 0.062, 0.020, "velvet-dark", None, (0.0, 1.0, 0.0))
    _add_box_prism(body, (0.255, 0.094, 0.0), (0.275, 0.094, 0.0), 0.008, 0.004, "brass", None, (0.0, 1.0, 0.0))

    # Front leather carrying handle + 3 brass latches on the +Z front edge
    h_pts = ((-0.16, 0.052, 0.140), (-0.15, 0.052, 0.186), (-0.04, 0.052, 0.186), (-0.03, 0.052, 0.140))
    for a, b in zip(h_pts, h_pts[1:]):
        _add_box_prism(body, a, b, 0.009, 0.009, "handle", None, (0.0, 1.0, 0.0))
    for lx, lz in ((-0.35, 0.178), (0.04, 0.156), (0.39, 0.091)):
        _add_box_prism(body, (lx, 0.058, lz), (lx, 0.098, lz), 0.015, 0.008, "brass", None, (0.0, 0.0, 1.0))

    # Flush gaffer-tape repair strip & brass corner bumper on lower bout front
    _add_box_prism(body, (-0.30, 0.022, 0.191), (-0.23, 0.088, 0.191), 0.016, 0.003, "tape", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, (-0.455, 0.014, 0.132), (-0.435, 0.086, 0.158), 0.010, 0.008, "case-trim", None, (0.0, 0.0, 1.0))

    # 2. Propped-open hardshell lid hinged along z = -0.17, y = base_h (tilted ~98 deg open)
    hinge_z = -0.172
    lid_p = placed((-98.0, 0.0, 0.0), (0.0, base_h, hinge_z))

    def to_lid(x: float, y: float, z: float) -> Point:
        return lid_p((x, y, z - hinge_z))

    lid_thick = 0.036
    lid_o_back = [to_lid(x, lid_thick, z) for x, z in outer]
    lid_o_rim = [to_lid(x, 0.0, z) for x, z in outer]
    lid_i_rim = [to_lid(x, 0.0, z) for x, z in inner]
    lid_i_deep = [to_lid(x, lid_thick * 0.65, z) for x, z in inner]
    add_loft(
        body,
        [lid_o_back, lid_o_rim, lid_i_rim, lid_i_deep],
        "case-shell",
        None,
        cap_start=False,
        cap_end=False,
        smooth=False,
        row_parts={1: "case-trim", 2: "velvet-dark"},
    )
    _add_contour_cap(body, lid_o_back, "case-shell", facing=(0.0, 0.0, -1.0))
    _add_contour_cap(body, lid_i_deep, "velvet-dark", facing=(0.0, 0.0, 1.0))

    # Brass hinges along the back edge & brass lid stay strut on the left side
    for hx in (-0.30, 0.02):
        _add_box_prism(body, (hx, base_h - 0.014, -0.194), (hx, base_h + 0.022, -0.194), 0.018, 0.006, "brass", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, (-0.40, base_h - 0.012, -0.05), to_lid(-0.40, 0.005, -0.02), 0.0045, 0.0045, "brass", None, (1.0, 0.0, 0.0))

    # Worn gig stickers & gaffer tape on the open lid back exterior
    _add_box_prism(body, to_lid(-0.34, lid_thick + 0.004, -0.02), to_lid(-0.21, lid_thick + 0.004, 0.04), 0.032, 0.003, "sticker-red", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, to_lid(-0.07, lid_thick + 0.004, 0.02), to_lid(0.05, lid_thick + 0.004, -0.04), 0.026, 0.003, "note", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, to_lid(0.24, lid_thick + 0.004, -0.02), to_lid(0.38, lid_thick + 0.004, 0.02), 0.020, 0.003, "tape", None, (0.0, 0.0, 1.0))


def build_tips(body: Body) -> None:
    """Scattered busking coins (gold, brass & silver) and a crumpled banknote inside the case."""
    floor_y = 0.050
    coins = (
        (-0.37, 0.04, 0.024, 0.0, "coin-gold"),
        (-0.32, -0.06, 0.020, 0.0, "silver"),
        (-0.29, 0.08, 0.025, 0.0, "coin-gold"),
        (-0.26, 0.06, 0.021, 0.006, "brass"),
        (-0.20, -0.08, 0.021, 0.0, "silver"),
        (-0.12, 0.05, 0.022, 0.0, "coin-gold"),
        (-0.03, -0.04, 0.020, 0.0, "brass"),
        (0.03, 0.07, 0.024, 0.0, "coin-gold"),
    )
    sides = 6
    for cx, cz, r, lift, part in coins:
        y0 = floor_y + lift
        y1 = y0 + 0.007
        rings = [
            [(cx + r * math.cos(2 * math.pi * k / sides), y0, cz + r * math.sin(2 * math.pi * k / sides)) for k in range(sides)],
            [(cx + r * math.cos(2 * math.pi * k / sides), y1, cz + r * math.sin(2 * math.pi * k / sides)) for k in range(sides)],
        ]
        add_loft(body, rings, part, None, cap_start=True, cap_end=True, smooth=False)

    # Crumpled folded banknote lying casually in the velvet hollow, cresting slightly above the rim
    note_p = placed((0.0, 18.0, 0.0), (-0.19, floor_y + 0.002, 0.012))
    grid_h = (
        (0.006, 0.042, 0.012),
        (0.028, 0.010, 0.048),
        (0.008, 0.034, 0.008),
    )
    xs = (-0.072, 0.0, 0.072)
    zs = (-0.040, 0.0, 0.040)
    n_out, n_in = [], []
    for rz, z in enumerate(zs):
        ro, ri = [], []
        for rx, x in enumerate(xs):
            y = grid_h[rz][rx]
            ro.append(note_p((x, y + 0.005, z)))
            ri.append(note_p((x, y, z)))
        n_out.append(ro)
        n_in.append(ri)
    add_solid_sheet(body, n_out, n_in, "note", None, smooth=False)
    _add_box_prism(body, note_p((-0.014, 0.020, -0.032)), note_p((0.016, 0.024, 0.032)), 0.013, 0.004, "chalk", None, (0.0, 1.0, 0.0))


def build_chalk_sign(body: Body) -> tuple[float, float, float, float, float]:
    """Small wooden-framed chalkboard leaning directly against the front-right neck box of the
    guitar case. Returns (cx, cy, cz, pitch_deg, yaw_deg) of the sign's centre."""
    cx, cy, cz = 0.275, 0.136, 0.128
    pitch_deg = -20.0  # leans squarely back onto the guitar case rim (z ≈ +0.09 at y = 0.096)
    yaw_deg = -14.0
    p = placed((pitch_deg, yaw_deg, 0.0), (cx, cy, cz))

    hw, hh = 0.185, 0.138
    frame_w = 0.018
    depth = 0.014

    s_rings = [
        [p((sx * hw, sy * hh, -depth * 0.5)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
        [p((sx * hw, sy * hh, depth * 0.5)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
    ]
    add_loft(body, s_rings, "slate", None, cap_start=True, cap_end=True, smooth=False)

    # 4 weathered timber frame rails around the chalkboard
    _add_box_prism(body, p((-hw - 0.008, hh, 0.002)), p((hw + 0.008, hh, 0.002)), frame_w * 0.55, depth * 0.72, "wood", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, p((-hw - 0.008, -hh, 0.004)), p((hw + 0.008, -hh, 0.004)), frame_w * 0.65, depth * 0.95, "wood", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, p((-hw, -hh, 0.002)), p((-hw, hh, 0.002)), frame_w * 0.55, depth * 0.72, "wood", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, p((hw, -hh, 0.002)), p((hw, hh, 0.002)), frame_w * 0.55, depth * 0.72, "wood", None, (0.0, 0.0, 1.0))

    # Sign-gold chalk underline & stub of white chalk on the bottom wooden ledge
    _add_box_prism(body, p((-0.115, -0.095, depth * 0.5 + 0.002)), p((0.115, -0.095, depth * 0.5 + 0.002)), 0.004, 0.002, "coin-gold", None, (0.0, 0.0, 1.0))
    _add_box_prism(body, p((0.065, -hh + 0.015, depth * 0.5 + 0.009)), p((0.115, -hh + 0.015, depth * 0.5 + 0.009)), 0.005, 0.005, "chalk", None, (0.0, 1.0, 0.0))

    return (cx, cy, cz, pitch_deg, yaw_deg)


def add_chalk_text(
    mat_chalk: bpy.types.Material,
    sign_pose: tuple[float, float, float, float, float],
) -> bpy.types.Object:
    """Crisp flat chalk lettering ('TIPS 4\\nTUNES') in Bebas Neue placed flush on the chalkboard."""
    cx, cy, cz, pitch_deg, yaw_deg = sign_pose
    curve = bpy.data.curves.new("tips4tunes", "FONT")
    curve.body = "TIPS 4\nTUNES"
    curve.font = bpy.data.fonts.load(os.path.join(REPO, SIGN_FONT))
    curve.size = 0.096
    curve.space_character = 1.12
    curve.space_line = 1.02
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = 0.0
    curve.materials.append(mat_chalk)

    obj = bpy.data.objects.new("tips4tunes", curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(8.0), verts=bm.verts, edges=bm.edges)
    p = placed((pitch_deg, yaw_deg, 0.0), (cx, cy, cz))
    for v in bm.verts:
        pt = p((v.co.x, v.co.y + 0.010, 0.010))
        v.co = blender(pt)
    for f in bm.faces:
        f.smooth = False
        f.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def main() -> None:
    args = arguments("Build the High Street busking pitch prop, object/busking-pitch.")
    empty_scene()
    body = Body({part: material(part, colour) for part, colour in COLOURS.items()})
    build_guitar_case(body)
    build_tips(body)
    sign_pose = build_chalk_sign(body)

    pitch = body.finish("busking-pitch")
    text_obj = add_chalk_text(body.materials["chalk"], sign_pose)
    bpy.ops.object.select_all(action="DESELECT")
    pitch.select_set(True)
    text_obj.select_set(True)
    bpy.context.view_layer.objects.active = pitch
    bpy.ops.object.join()

    rest(pitch)
    export_glb(os.path.abspath(args.out))
    if args.previews:
        os.makedirs(args.previews, exist_ok=True)
        stage()
        ground()
        turnaround(pitch, args.previews, 0.92)
        # Elevated 3/4 view looking down into the open guitar case so coins & crumpled note are visible
        cam_hi = camera(
            "elevated",
            blender((-2.2, 2.6, 3.8)),
            blender((0.0, 0.14, 0.0)),
            ortho=1.18,
        )
        render(os.path.join(args.previews, "elevated-three-quarter.png"), cam_hi)


if __name__ == "__main__":
    main()
