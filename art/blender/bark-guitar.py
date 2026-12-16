"""Bark Anthony's glossy black electric guitar on a floor stand, object/bark-guitar (#950):
a sleek jet-black double-cutaway electric guitar with chrome pickups, brass rockabilly hardware
and warm maple neck resting in a tubular tripod floor stand, with two variants:
- `state_clean` (default, first): glossy black lacquer sheen highlights across the clean body.
- `state_dusted`: snowy icing sugar dusted generously across the black body with one clear,
  unmistakable dark greasy dog paw print stamped right in the middle of the lower bout.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/bark-guitar.py -- \\
        --out frontend/public/models/objects/bark-guitar.glb \\
        [--previews docs/screenshots/blender/bark-guitar]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, blender, limb
from lib.export import arguments, empty_scene, export_glb
from lib.kit import prism
from lib.palette import material
from lib.props import Place, box, lathe, placed, same, tube

# STYLE.md indie-dusk + Bark Anthony's black-leather & brass rockabilly palette.
COLOURS = {
    "iron": "#1C1D22",       # Stand legs & column
    "iron-mid": "#34363F",   # Stand hub & brackets
    "rubber": "#4A464E",     # Stand feet & foam cradle pads
    "chrome": "#CFC9BE",     # Stand upper shaft, pickups, bridge, tuning pegs
    "brass": "#C99A54",      # Stand clutch, guitar knobs & strap buttons
    "guitar-black": "#1E1F26",  # Glossy jet-black guitar body top & back
    "guitar-edge": "#2F313D",   # Chamfered glossy black bevel & sides
    "sheen": "#4E5266",         # Cartoon glossy lacquer highlight strip (state_clean)
    "pickguard": "#D9CDB4",     # STYLE.md Flyer paper: cream upper pickguard & binding
    "neck": "#C99A54",          # STYLE.md Lamp amber: maple neck
    "fretboard": "#3A2E26",     # Dark rosewood fretboard
    "strings": "#E2DDD2",       # Steel strings
    "sugar": "#F4EFE6",         # Thick snowy icing sugar dusting (state_dusted)
    "sugar-edge": "#E4DED2",    # Soft feathered outer sugar fringe
    "pawprint": "#161418",      # Dark greasy dog paw print stamped into the icing sugar
    "paw-grease": "#3B312B",    # Subtle dark greasy rim halo on the paw print
}

# Sleek double-cutaway electric body outline in guitar-local (x, y), bottom middle at (0, 0).
# Lower bout is broad & open so the icing sugar + dog paw print read unmistakably!
OUTLINE = [
    (0.000, 0.000),
    (0.095, 0.010),
    (0.158, 0.058),
    (0.175, 0.128),
    (0.150, 0.195),
    (0.126, 0.238),
    (0.144, 0.298),
    (0.148, 0.358),
    (0.125, 0.410),
    (0.092, 0.418),
    (0.068, 0.365),
    (0.038, 0.335),
    (0.000, 0.332),
    (-0.038, 0.335),
    (-0.064, 0.362),
    (-0.096, 0.392),
    (-0.126, 0.368),
    (-0.134, 0.305),
    (-0.116, 0.240),
    (-0.140, 0.190),
    (-0.172, 0.122),
    (-0.156, 0.055),
    (-0.092, 0.010),
]
DEPTH = 0.044
BRIDGE_Y = 0.105
HEEL_Y = 0.340
NUT_Y = 0.785
HEAD_Y = 0.905
BOARD_Z = DEPTH + 0.012

#: Rigid placement of the guitar resting in the floor stand (leaning back 11 deg into the cradle).
GUITAR_PLACE = placed(turn=(-11.0, 0.0, 0.0), move=(0.0, 0.185, 0.118))


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _extrude_outline(
    body: Body,
    outline: list[tuple[float, float]],
    z0: float,
    z1: float,
    side_part: str,
    face_part: str,
    *,
    bevel: float = 0.0,
    place: Place = same,
) -> None:
    """Extrudes a possibly concave (x, y) outline along Z with optional bevelled face rims."""
    bm = body.bm
    s_side = _slot(body, side_part)
    s_face = _slot(body, face_part)
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    n = len(outline)

    def scaled_ring(s: float, z: float) -> list:
        return [bm.verts.new(blender(place((cx + (x - cx) * s, cy + (y - cy) * s, z)))) for x, y in outline]

    faces = []
    if bevel > 0.0:
        r0 = scaled_ring(0.94, z0)
        r1 = scaled_ring(1.00, z0 + bevel)
        r2 = scaled_ring(1.00, z1 - bevel)
        r3 = scaled_ring(0.94, z1)
        for a, b, sl in ((r0, r1, s_side), (r1, r2, s_side), (r2, r3, s_side)):
            for k in range(n):
                j = (k + 1) % n
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
                f.material_index = sl
                f.smooth = False
                faces.append(f)
        # Front & back fan caps from centroid (safe for our star-shaped guitar body!)
        cb = bm.verts.new(blender(place((cx, cy, z0))))
        cf = bm.verts.new(blender(place((cx, cy, z1))))
        for k in range(n):
            j = (k + 1) % n
            fb = bm.faces.new((cb, r0[j], r0[k]))
            fb.material_index = s_face
            fb.smooth = False
            ff = bm.faces.new((cf, r3[k], r3[j]))
            ff.material_index = s_face
            ff.smooth = False
            faces.extend((fb, ff))
    else:
        r0 = scaled_ring(1.0, z0)
        r1 = scaled_ring(1.0, z1)
        for k in range(n):
            j = (k + 1) % n
            f = bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
            f.material_index = s_side
            f.smooth = False
            faces.append(f)
        fb = bm.faces.new(list(reversed(r0)))
        ff = bm.faces.new(r1)
        fb.material_index = s_face
        ff.material_index = s_face
        fb.smooth = False
        ff.smooth = False
        faces.extend((fb, ff))
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def _add_stand(body: Body) -> None:
    """Compact tubular tripod guitar floor stand resting cleanly at y = 0."""
    # Three tripod legs with bevelled rubber feet on y = 0
    for deg in (90, 210, 330):
        a = math.radians(deg)
        fx, fz = 0.215 * math.cos(a), 0.215 * math.sin(a)
        body.hull(limb((0.0, 0.160, 0.0), (fx, 0.016, fz), 0.010, 0.009, 6), "iron")
        lathe(body, [(0.0, 0.0), (0.0, 0.017), (0.018, 0.013), (0.022, 0.0)], "rubber", placed(move=(fx, 0.0, fz)), sides=6)

    # Centre hub, lower black column, brass clutch collar, chrome telescoping shaft
    lathe(body, [(0.115, 0.0), (0.115, 0.024), (0.190, 0.024), (0.195, 0.0)], "iron-mid", sides=6)
    lathe(body, [(0.110, 0.015), (0.450, 0.015)], "iron", sides=6)
    lathe(body, [(0.440, 0.021), (0.485, 0.021)], "brass", sides=6)
    body.hull(limb((0.0, 0.480, 0.0), (0.0, 0.755, -0.028), 0.011, 0.010, 6), "chrome")

    # Lower U-cradle arms cradling the bottom of the guitar body at y ~ 0.175
    body.hull(limb((0.0, 0.168, 0.008), (0.0, 0.165, 0.095), 0.011, 0.011, 5), "iron-mid")
    for s in (-1.0, 1.0):
        arm = [
            (0.0, 0.165, 0.095),
            (s * 0.105, 0.168, 0.118),
            (s * 0.115, 0.184, 0.185),
            (s * 0.115, 0.232, 0.218),
        ]
        tube(body, arm, 0.013, "rubber", sides=5)

    # Upper neck yoke holding the guitar neck cleanly around y = 0.755
    body.hull(limb((0.0, 0.750, -0.028), (0.0, 0.756, 0.008), 0.010, 0.010, 5), "iron-mid")
    for s in (-1.0, 1.0):
        yoke = [
            (0.0, 0.756, 0.006),
            (s * 0.036, 0.756, 0.025),
            (s * 0.038, 0.758, 0.066),
        ]
        tube(body, yoke, 0.009, "rubber", sides=4)


def _add_guitar(body: Body, place: Place) -> None:
    """Glossy jet-black electric guitar resting in the stand."""
    # Solid bevelled black body
    _extrude_outline(body, OUTLINE, 0.0, DEPTH, "guitar-edge", "guitar-black", bevel=0.007, place=place)

    # Small vintage cream pickguard on upper-left (-X) side ONLY, keeping the big lower bout pure black!
    pg = [(-0.042, 0.315), (-0.072, 0.352), (-0.110, 0.320), (-0.106, 0.250), (-0.054, 0.220), (-0.042, 0.265)]
    prism(body, pg, DEPTH - 0.001, DEPTH + 0.003, "pickguard", place=place)

    # Dual chrome humbucker pickups with dark centre coil bars
    for py in (0.188, 0.285):
        box(body, (-0.040, py - 0.016, DEPTH), (0.040, py + 0.016, DEPTH + 0.010), "chrome", place=place)
        box(body, (-0.032, py - 0.005, DEPTH + 0.009), (0.032, py + 0.005, DEPTH + 0.012), "iron", place=place)

    # Chrome bridge & stopbar tailpiece
    box(body, (-0.042, BRIDGE_Y - 0.010, DEPTH), (0.042, BRIDGE_Y + 0.010, DEPTH + 0.010), "chrome", place=place)
    box(body, (-0.044, BRIDGE_Y - 0.034, DEPTH), (0.044, BRIDGE_Y - 0.022, DEPTH + 0.009), "chrome", place=place)

    # Three brass speed knobs on the upper-right waist (well clear of the paw print on lower bout!)
    for kx, ky in ((0.105, 0.265), (0.114, 0.220), (0.122, 0.178)):
        kp = placed(turn=(90, 0, 0), move=(kx, ky, DEPTH))
        lathe(
            body,
            [(0.0, 0.0), (0.0, 0.0105), (0.013, 0.0095), (0.014, 0.0)],
            "brass",
            lambda p, kp=kp: place(kp(p)),
            sides=6,
        )

    # Maple neck + dark rosewood fretboard + cream nut + fret markers
    body.hull(
        [
            place((-0.024, HEEL_Y, DEPTH - 0.010)),
            place((0.024, HEEL_Y, DEPTH - 0.010)),
            place((0.024, HEEL_Y, BOARD_Z - 0.005)),
            place((-0.024, HEEL_Y, BOARD_Z - 0.005)),
            place((-0.019, NUT_Y, DEPTH - 0.008)),
            place((0.019, NUT_Y, DEPTH - 0.008)),
            place((0.019, NUT_Y, BOARD_Z - 0.005)),
            place((-0.019, NUT_Y, BOARD_Z - 0.005)),
        ],
        "neck",
    )
    box(body, (-0.022, HEEL_Y + 0.01, BOARD_Z - 0.005), (0.022, NUT_Y, BOARD_Z), "fretboard", place=place)
    box(body, (-0.020, NUT_Y - 0.003, BOARD_Z), (0.020, NUT_Y + 0.003, BOARD_Z + 0.004), "pickguard", place=place)

    # Five visual brass fret markers along the fretboard
    for fy in (0.42, 0.50, 0.58, 0.66, 0.73):
        box(body, (-0.005, fy - 0.003, BOARD_Z), (0.005, fy + 0.003, BOARD_Z + 0.0016), "brass", place=place)

    # Sleek black matching headstock with 6 chrome tuning pegs
    head = [(-0.020, NUT_Y), (0.020, NUT_Y), (0.044, NUT_Y + 0.036), (0.044, HEAD_Y - 0.012), (0.020, HEAD_Y), (-0.014, HEAD_Y - 0.008), (-0.024, NUT_Y + 0.040)]
    prism(body, head, BOARD_Z - 0.016, BOARD_Z - 0.002, "guitar-black", place=place, bevel=0.002)
    for i in range(6):
        py = NUT_Y + 0.018 + 0.016 * i
        box(body, (0.036, py - 0.004, BOARD_Z - 0.011), (0.058, py + 0.004, BOARD_Z - 0.005), "chrome", place=place)

    # Six crisp steel strings as 3 paired fine ribs (keeps triangles low while reading cleanly!)
    for sx in (-0.012, -0.004, 0.004, 0.012):
        body.hull(
            limb(
                place((sx, BRIDGE_Y, DEPTH + 0.011)),
                place((sx * 0.85, NUT_Y, BOARD_Z + 0.0025)),
                0.0014,
                0.0014,
                3,
            ),
            "strings",
        )


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    _add_stand(body)
    _add_guitar(body, GUITAR_PLACE)
    return body.finish("bark-guitar")


def build_state_clean(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    """Glossy lacquer reflection strips across the clean black body (hidden when dusted)."""
    body = Body(mats)
    # Two diagonal cartoon-gloss sheen bars across the clean lower & upper bout
    s1 = [(-0.115, 0.055), (-0.088, 0.042), (0.042, 0.145), (0.015, 0.158)]
    s2 = [(-0.085, 0.030), (-0.072, 0.024), (0.058, 0.126), (0.045, 0.132)]
    s3 = [(0.055, 0.325), (0.078, 0.318), (0.118, 0.375), (0.095, 0.382)]
    for strip in (s1, s2, s3):
        prism(body, strip, DEPTH - 0.0005, DEPTH + 0.0018, "sheen", place=GUITAR_PLACE)
    obj = body.finish("state_clean")
    obj.parent = parent
    return obj


def _oval(cx: float, cy: float, rx: float, ry: float, tilt_deg: float = 0.0, sides: int = 8) -> list[tuple[float, float]]:
    ang = math.radians(tilt_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for k in range(sides):
        t = 2.0 * math.pi * k / sides
        x0 = rx * math.cos(t)
        y0 = ry * math.sin(t)
        pts.append((cx + x0 * ca - y0 * sa, cy + x0 * sa + y0 * ca))
    return pts


def build_state_dusted(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    """Icing sugar generously dusted over the glossy black body, with one clear greasy dog paw print
    right in the middle of the big lower bout."""
    body = Body(mats)
    # 1. Irregular organic icing-sugar cloud covering the lower bout & drifting up the waist/upper bout
    # Main big dusting cloud across the lower bout (centered around (-0.015, 0.105))
    sugar_main = [
        (-0.010, 0.020),
        (0.068, 0.026),
        (0.118, 0.058),
        (0.124, 0.118),
        (0.096, 0.168),
        (0.068, 0.215),
        (0.088, 0.280),
        (0.062, 0.340),
        (0.018, 0.325),
        (-0.028, 0.255),
        (-0.078, 0.228),
        (-0.125, 0.175),
        (-0.145, 0.112),
        (-0.122, 0.052),
        (-0.072, 0.024),
    ]
    # Feathered outer sugar-dust halo (slightly larger, thinner)
    sugar_outer = [
        (-0.010, 0.012),
        (0.078, 0.018),
        (0.132, 0.055),
        (0.136, 0.125),
        (0.106, 0.178),
        (0.082, 0.225),
        (0.102, 0.292),
        (0.074, 0.355),
        (0.015, 0.335),
        (-0.036, 0.265),
        (-0.088, 0.238),
        (-0.136, 0.180),
        (-0.155, 0.112),
        (-0.134, 0.048),
        (-0.080, 0.016),
    ]
    _extrude_outline(body, sugar_outer, DEPTH - 0.0005, DEPTH + 0.0018, "sugar-edge", "sugar-edge", place=GUITAR_PLACE)
    _extrude_outline(body, sugar_main, DEPTH + 0.0005, DEPTH + 0.0032, "sugar", "sugar", place=GUITAR_PLACE)

    # Extra little dusted snow-flurry patches on upper treble horn & right bout
    for cx, cy, rx, ry, deg in ((0.102, 0.358, 0.026, 0.036, -16), (-0.095, 0.335, 0.020, 0.026, 18), (0.098, 0.070, 0.022, 0.018, 12)):
        prism(body, _oval(cx, cy, rx, ry, deg, sides=7), DEPTH, DEPTH + 0.0025, "sugar-edge", place=GUITAR_PLACE)

    # 2. ONE CLEAR GREASY DOG PAW PRINT stamped right into the icing sugar on the open lower-left bout!
    # Positioned around (-0.092, 0.112), completely clear of the chrome bridge and strings!
    px, py = -0.094, 0.106
    paw_tilt = 14.0
    paw_p = placed(turn=(0.0, 0.0, paw_tilt), move=(px, py, 0.0))

    def on_paw(pt: Point) -> Point:
        return GUITAR_PLACE(paw_p(pt))

    # Central canine metacarpal pad (classic rounded triangle / heart-lobe heel pad)
    heel_pad = [
        (0.000, 0.018),
        (0.020, 0.010),
        (0.029, -0.006),
        (0.024, -0.022),
        (0.008, -0.025),
        (0.000, -0.020),
        (-0.008, -0.025),
        (-0.024, -0.022),
        (-0.029, -0.006),
        (-0.020, 0.010),
    ]
    # Subtle dark greasy rim under the heel pad + crisp glossy black pad center
    heel_grease = [(x * 1.12, y * 1.12) for x, y in heel_pad]
    _extrude_outline(body, heel_grease, DEPTH + 0.0028, DEPTH + 0.0040, "paw-grease", "paw-grease", place=on_paw)
    _extrude_outline(body, heel_pad, DEPTH + 0.0036, DEPTH + 0.0050, "pawprint", "pawprint", place=on_paw)

    # Four distinct oval canine toe pads fanned in an arc above the metacarpal pad + subtle claw dabs!
    toes = [
        # (x, y, rx, ry, tilt_deg)
        (-0.034, 0.022, 0.0105, 0.0155, 28.0),
        (-0.012, 0.040, 0.0110, 0.0170, 9.0),
        (0.013, 0.040, 0.0110, 0.0170, -9.0),
        (0.035, 0.021, 0.0105, 0.0155, -28.0),
    ]
    for tx, ty, rx, ry, deg in toes:
        prism(body, _oval(tx, ty, rx * 1.14, ry * 1.14, deg, sides=7), DEPTH + 0.0028, DEPTH + 0.0040, "paw-grease", place=on_paw)
        prism(body, _oval(tx, ty, rx, ry, deg, sides=7), DEPTH + 0.0036, DEPTH + 0.0050, "pawprint", place=on_paw)
        # Tiny pointed dog claw imprint just past each toe tip!
        rad = math.radians(deg)
        cx_c = tx - math.sin(rad) * (ry + 0.0065)
        cy_c = ty + math.cos(rad) * (ry + 0.0065)
        prism(body, _oval(cx_c, cy_c, 0.0030, 0.0052, deg, sides=5), DEPTH + 0.0034, DEPTH + 0.0048, "pawprint", place=on_paw)

    obj = body.finish("state_dusted")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build Bark Anthony's glossy black electric guitar on a floor stand (object/bark-guitar).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    s_clean = build_state_clean(mats, root)
    s_dusted = build_state_dusted(mats, root)
    tris_base = sum(len(p.vertices) - 2 for p in root.data.polygons)
    tris_clean = sum(len(p.vertices) - 2 for p in s_clean.data.polygons)
    tris_dusted = sum(len(p.vertices) - 2 for p in s_dusted.data.polygons)
    print(f"bark-guitar: base={tris_base}, clean={tris_clean}, dusted={tris_dusted}, total={tris_base + tris_clean + tris_dusted} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()

        # Default state_clean turnaround
        s_dusted.hide_render = True
        turnaround(root, folder, 1.15)

        # state_dusted full front, three-quarter, and close-up on the dusted body & dog paw print!
        s_clean.hide_render = True
        s_dusted.hide_render = False
        centre = blender((0.0, 0.56, 0.0))
        cam_full = camera("dusted-front", centre + blender((0.0, 0.14, 3.0)), centre, ortho=1.22)
        render(os.path.join(folder, "state-dusted-front.png"), cam_full)
        root.rotation_euler = (0.0, 0.0, math.radians(-30))
        render(os.path.join(folder, "state-dusted-three-quarter.png"), cam_full)
        root.rotation_euler = (0.0, 0.0, 0.0)

        body_focus = blender((-0.01, 0.34, 0.14))
        cam_close = camera("dusted-closeup", body_focus + blender((0.0, 0.12, 2.0)), body_focus, ortho=0.46)
        render(os.path.join(folder, "state-dusted-closeup.png"), cam_close)

        # In-scene shot backstage / on stage
        fl.hide_render = True
        in_room([(root, (0.85, -1.35), -18.0)], os.path.join(folder, "scene-holding-pen.png"), "holding-pen")


if __name__ == "__main__":
    main()
