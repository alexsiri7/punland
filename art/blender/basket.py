"""The Co-op shopping basket with fill states, object/basket (#584): a classic Co-op green & teal
slatted shopping basket with chamfered rim collar, handle pivot lugs, twin wire carry handles with
an ergonomic chamfered grip (`anchor_grip`), framed Co-op gold front badge, `state_empty` (clean
folded Co-op liner slip), `state_some` (milk carton with spout, beaded red tin, sculpted crusty
bread loaf), and `state_full` (brimming with cereal box, milk carton, crusty bread loaf, red/teal/
gold tins, and dimpled crisp apples with leaves).

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/basket.py -- \\
        --out frontend/public/models/objects/basket.glb \\
        [--previews docs/screenshots/blender/basket]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, placed, same, tube

COLOURS = {
    "coop-green": "#24473A",
    "coop-teal": "#5FA39A",
    "sign-gold": "#E3C58A",
    "handle": "#B0ADB8",
    "handle-grip": "#26272E",
    "milk": "#EFECE4",
    "milk-cap": "#4D89A8",
    "bread": "#D49B54",
    "bread-crust": "#8A5428",
    "tin-red": "#C8483B",
    "tin-teal": "#5FA39A",
    "tin-gold": "#D9A452",
    "cereal": "#CE8A42",
    "cream": "#EAE4D8",
    "apple-red": "#C8483B",
    "apple-green": "#4E8244",
    "stem": "#3A2C22",
    "leaf": "#3E6B42",
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _cyl(body: Body, cx: float, y0: float, y1: float, cz: float, r: float, part: str, sides: int = 8) -> None:
    bm = body.bm
    slot = _slot(body, part)
    bot = [
        bm.verts.new(blender((cx + r * math.sin(2 * math.pi * k / sides), y0, cz + r * math.cos(2 * math.pi * k / sides))))
        for k in range(sides)
    ]
    top = [
        bm.verts.new(blender((cx + r * math.sin(2 * math.pi * k / sides), y1, cz + r * math.cos(2 * math.pi * k / sides))))
        for k in range(sides)
    ]
    faces = [bm.faces.new((bot[k], bot[(k + 1) % sides], top[(k + 1) % sides], top[k])) for k in range(sides)]
    faces.append(bm.faces.new(list(reversed(bot))))
    faces.append(bm.faces.new(top))
    for f in faces:
        f.material_index = slot
        f.smooth = False


def _chamfer_box(body: Body, lo: Point, hi: Point, part: str, c: float = 0.004, place: Place = same) -> None:
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    c = min(c, abs(x1 - x0) * 0.25, abs(y1 - y0) * 0.25, abs(z1 - z0) * 0.25)
    pts = [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0, y1)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0, x1)
        for y in (y0 + c, y1 - c)
        for z in (z0 + c, z1 - c)
    ] + [
        place((x, y, z))
        for x in (x0 + c, x1 - c)
        for y in (y0 + c, y1 - c)
        for z in (z0, z1)
    ]
    body.hull(pts, part)


def _milk_carton(body: Body, x: float, y: float, z: float, yaw: float) -> None:
    """Chamfered gable-top milk carton with dairy-blue band and angled spout cap."""
    p = placed(turn=(0, yaw, 0), move=(x, y, z))
    _chamfer_box(body, (-0.036, 0.0, -0.036), (0.036, 0.145, 0.036), "milk", c=0.004, place=p)
    box(body, (-0.0375, 0.056, -0.0375), (0.0375, 0.104, 0.0375), "milk-cap", place=p)
    body.hull(
        [
            p((-0.036, 0.143, -0.036)),
            p((0.036, 0.143, -0.036)),
            p((0.036, 0.143, 0.036)),
            p((-0.036, 0.143, 0.036)),
            p((-0.035, 0.180, 0.0)),
            p((0.035, 0.180, 0.0)),
        ],
        "milk",
    )
    box(body, (-0.035, 0.178, -0.0045), (0.035, 0.192, 0.0045), "milk-cap", place=p)
    # Round dairy screw spout cap perched on the front roof slope!
    ps = placed(turn=(42, yaw, 0), move=(x, y + 0.162, z))
    box(body, (-0.009, 0.012, -0.009), (0.009, 0.025, 0.009), "milk-cap", place=ps)


def _bread_loaf(body: Body, x: float, y: float, z: float, rot: tuple[float, float, float]) -> None:
    """Sculpted rounded-end artisan bloomer loaf with domed golden crust & baker's slashes."""
    p = placed(turn=rot, move=(x, y, z))
    # Rounded tapered pale loaf base
    body.hull(
        [
            p((-0.038, 0.000, -0.088)),
            p((0.038, 0.000, -0.088)),
            p((0.038, 0.000, 0.088)),
            p((-0.038, 0.000, 0.088)),
            p((-0.045, 0.046, -0.095)),
            p((0.045, 0.046, -0.095)),
            p((0.045, 0.046, 0.095)),
            p((-0.045, 0.046, 0.095)),
            p((0.0, 0.032, -0.104)),
            p((0.0, 0.032, 0.104)),
        ],
        "bread",
    )
    # Plump rounded crusty dome crown
    body.hull(
        [
            p((-0.046, 0.044, -0.092)),
            p((0.046, 0.044, -0.092)),
            p((0.046, 0.044, 0.092)),
            p((-0.046, 0.044, 0.092)),
            p((-0.030, 0.082, -0.078)),
            p((0.030, 0.082, -0.078)),
            p((0.030, 0.082, 0.078)),
            p((-0.030, 0.082, 0.078)),
            p((0.0, 0.088, -0.068)),
            p((0.0, 0.088, 0.068)),
        ],
        "bread-crust",
    )
    # Two diagonal pale baker's score slashes across the dome!
    for sz in (-0.032, 0.032):
        body.hull(
            [
                p((-0.022, 0.084, sz - 0.010)),
                p((0.022, 0.084, sz + 0.006)),
                p((0.018, 0.090, sz + 0.014)),
                p((-0.026, 0.090, sz - 0.002)),
            ],
            "bread",
        )


def _tin(body: Body, cx: float, y: float, cz: float, col: str, h: float = 0.105, r: float = 0.037) -> None:
    _cyl(body, cx, y, y + h, cz, r, col, sides=8)
    _cyl(body, cx, y + h * 0.24, y + h * 0.76, cz, r + 0.0014, "cream", sides=8)
    _cyl(body, cx, y + h - 0.004, y + h + 0.003, cz, r + 0.0012, "handle", sides=8)


def _apple(body: Body, cx: float, y: float, cz: float, col: str, r: float = 0.033, leaf: bool = True) -> None:
    p = placed(turn=(8, cx * 400.0, -6), move=(cx, y + r * 0.92, cz))
    body.hull(
        [
            p((0, -r * 0.88, 0)),
            p((0, r * 0.78, 0)),
            *[
                p((r * (0.94 if dy < 0 else 1.0) * math.sin(2 * math.pi * k / 6), r * dy, r * (0.94 if dy < 0 else 1.0) * math.cos(2 * math.pi * k / 6)))
                for dy in (-0.38, 0.34)
                for k in range(6)
            ],
        ],
        col,
    )
    box(body, (-0.0028, r * 0.72, -0.0028), (0.0028, r * 1.22, 0.0028), "stem", place=p)
    if leaf:
        body.hull(
            [
                p((0.002, r * 1.00, 0.0)),
                p((0.018, r * 1.20, 0.009)),
                p((0.028, r * 1.10, 0.0)),
                p((0.015, r * 0.98, -0.007)),
            ],
            "leaf",
        )


def build_base(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    body = Body(mats)
    # Tapered Co-op green basket shell (38 cm x 26 cm at rim, 19 cm tall).
    box(body, (-0.158, 0.000, -0.104), (0.158, 0.016, 0.104), "coop-green")
    bx0, bx1 = 0.155, 0.185
    bz0, bz1 = 0.100, 0.128
    h = 0.190
    t = 0.014

    for sz in (-1, 1):
        z_bot = sz * bz0
        z_top = sz * bz1
        # Lower solid apron band
        body.hull(
            [
                (-bx0, 0.014, z_bot),
                (bx0, 0.014, z_bot),
                (bx0, 0.014, z_bot - sz * t),
                (-bx0, 0.014, z_bot - sz * t),
                (-bx0 - 0.008, 0.066, z_bot + sz * 0.008),
                (bx0 + 0.008, 0.066, z_bot + sz * 0.008),
                (bx0 + 0.008, 0.066, z_bot + sz * 0.008 - sz * t),
                (-bx0 - 0.008, 0.066, z_bot + sz * 0.008 - sz * t),
            ],
            "coop-green",
        )
        # Bevelled upper Co-op teal rim collar
        body.hull(
            [
                (-bx1, h - 0.026, z_top),
                (bx1, h - 0.026, z_top),
                (bx1, h - 0.026, z_top - sz * (t + 0.006)),
                (-bx1, h - 0.026, z_top - sz * (t + 0.006)),
                (-bx1 - 0.005, h - 0.004, z_top + sz * 0.005),
                (bx1 + 0.005, h - 0.004, z_top + sz * 0.005),
                (bx1 + 0.003, h, z_top + sz * 0.002),
                (-bx1 - 0.003, h, z_top + sz * 0.002),
                (bx1 + 0.003, h, z_top - sz * (t + 0.006)),
                (-bx1 - 0.003, h, z_top - sz * (t + 0.006)),
            ],
            "coop-teal",
        )
        # Slatted vertical ribs along the long sides
        for rx in (-0.150, -0.090, -0.030, 0.030, 0.090, 0.150):
            body.hull(
                [
                    (rx - 0.010, 0.062, z_bot + sz * 0.006),
                    (rx + 0.010, 0.062, z_bot + sz * 0.006),
                    (rx + 0.010, 0.062, z_bot + sz * 0.006 - sz * t),
                    (rx - 0.010, 0.062, z_bot + sz * 0.006 - sz * t),
                    (rx * 1.15 - 0.010, h - 0.024, z_top),
                    (rx * 1.15 + 0.010, h - 0.024, z_top),
                    (rx * 1.15 + 0.010, h - 0.024, z_top - sz * t),
                    (rx * 1.15 - 0.010, h - 0.024, z_top - sz * t),
                ],
                "coop-green",
            )
    # Left and right end walls
    for sx in (-1, 1):
        x_bot = sx * bx0
        x_top = sx * bx1
        body.hull(
            [
                (x_bot, 0.014, -bz0),
                (x_bot, 0.014, bz0),
                (x_bot - sx * t, 0.014, bz0),
                (x_bot - sx * t, 0.014, -bz0),
                (x_bot + sx * 0.008, 0.066, -bz0 - 0.008),
                (x_bot + sx * 0.008, 0.066, bz0 + 0.008),
                (x_bot + sx * 0.008 - sx * t, 0.066, bz0 + 0.008),
                (x_bot + sx * 0.008 - sx * t, 0.066, -bz0 - 0.008),
            ],
            "coop-green",
        )
        body.hull(
            [
                (x_top, h - 0.026, -(bz1 - 0.016)),
                (x_top, h - 0.026, bz1 - 0.016),
                (x_top - sx * (t + 0.006), h - 0.026, bz1 - 0.016),
                (x_top - sx * (t + 0.006), h - 0.026, -(bz1 - 0.016)),
                (x_top + sx * 0.004, h - 0.001, -(bz1 - 0.016)),
                (x_top + sx * 0.004, h - 0.001, bz1 - 0.016),
                (x_top - sx * (t + 0.006), h - 0.001, bz1 - 0.016),
                (x_top - sx * (t + 0.006), h - 0.001, -(bz1 - 0.016)),
            ],
            "coop-teal",
        )
        for rz in (-0.095, -0.032, 0.032, 0.095):
            body.hull(
                [
                    (x_bot + sx * 0.006, 0.062, rz - 0.010),
                    (x_bot + sx * 0.006, 0.062, rz + 0.010),
                    (x_bot + sx * 0.006 - sx * t, 0.062, rz + 0.010),
                    (x_bot + sx * 0.006 - sx * t, 0.062, rz - 0.010),
                    (x_top, h - 0.024, rz * 1.18 - 0.010),
                    (x_top, h - 0.024, rz * 1.18 + 0.010),
                    (x_top - sx * t, h - 0.024, rz * 1.18 + 0.010),
                    (x_top - sx * t, h - 0.024, rz * 1.18 - 0.010),
                ],
                "coop-green",
            )

    # Framed Co-op gold & cream front emblem badge nestled neatly onto the +Z ribs.
    p_badge = placed(turn=(-8, 0, 0), move=(0.0, 0.114, 0.118))
    _chamfer_box(body, (-0.058, -0.028, -0.005), (0.058, 0.028, 0.006), "sign-gold", c=0.003, place=p_badge)
    box(body, (-0.048, -0.019, 0.005), (0.048, 0.019, 0.0085), "coop-green", place=p_badge)
    box(body, (-0.038, -0.006, 0.008), (0.038, 0.006, 0.0105), "sign-gold", place=p_badge)

    # Four wire handle pivot lugs on the teal rim collar + twin upright wire carry handles.
    for sz in (-1, 1):
        z_piv = sz * 0.116
        for sx in (-1, 1):
            box(body, (sx * 0.120 - 0.010, h - 0.002, z_piv - 0.010), (sx * 0.120 + 0.010, h + 0.012, z_piv + 0.010), "handle-grip")
        z_top = sz * 0.013
        spine = [
            (-0.120, h + 0.004, z_piv),
            (-0.116, h + 0.068, z_piv * 0.62),
            (-0.072, 0.305, z_top),
            (0.072, 0.305, z_top),
            (0.116, h + 0.068, z_piv * 0.62),
            (0.120, h + 0.004, z_piv),
        ]
        tube(body, spine, 0.0052, "handle", sides=5)

    # Sculpted chamfered comfort handle grip sleeve at top centre (y = 0.305 m).
    _chamfer_box(body, (-0.062, 0.294, -0.021), (0.062, 0.316, 0.021), "handle-grip", c=0.006)
    return body.finish("basket")


def build_state_empty(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Clean Co-op paper base liner slip + small curled receipt strip inside the empty basket.
    box(body, (-0.095, 0.016, -0.052), (0.095, 0.019, 0.052), "coop-teal")
    p_rec = placed(turn=(0, 18, 0), move=(0.032, 0.019, 0.010))
    box(body, (-0.036, 0.0, -0.016), (0.036, 0.0025, 0.016), "cream", place=p_rec)
    obj = body.finish("state_empty")
    obj.parent = parent
    return obj


def build_state_some(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    _milk_carton(body, -0.086, 0.017, -0.022, 12)
    _tin(body, 0.094, 0.017, 0.030, "tin-red")
    _bread_loaf(body, 0.016, 0.018, -0.006, (8, -18, 4))
    obj = body.finish("state_some")
    obj.parent = parent
    return obj


def build_state_full(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    body = Body(mats)
    # Chamfered cereal box with bold crimson banner & cream emblem stripe.
    p_box = placed(turn=(0, 8, -4), move=(-0.096, 0.017, -0.036))
    _chamfer_box(body, (-0.044, 0.0, -0.028), (0.044, 0.215, 0.028), "cereal", c=0.004, place=p_box)
    box(body, (-0.046, 0.115, -0.030), (0.046, 0.162, 0.030), "tin-red", place=p_box)
    box(body, (-0.034, 0.130, 0.029), (0.034, 0.148, 0.032), "cream", place=p_box)

    _milk_carton(body, -0.080, 0.017, 0.046, -14)
    _bread_loaf(body, 0.060, 0.105, -0.014, (24, -24, 14))
    _tin(body, 0.002, 0.017, -0.038, "tin-teal", h=0.115)
    _tin(body, 0.098, 0.017, 0.048, "tin-red", h=0.105)
    _tin(body, 0.006, 0.017, 0.045, "tin-gold", h=0.100)
    # Bright crisp apples with stems and leaves perched atop the shopping haul.
    _apple(body, -0.004, 0.126, -0.034, "apple-red", r=0.033, leaf=True)
    _apple(body, 0.050, 0.114, 0.046, "apple-green", r=0.032, leaf=True)
    _apple(body, -0.034, 0.132, 0.012, "apple-red", r=0.030, leaf=False)
    obj = body.finish("state_full")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the Co-op shopping basket prop with full/some/empty states (object/basket).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = build_base(mats)
    s_full = build_state_full(mats, root)
    s_some = build_state_some(mats, root)
    s_empty = build_state_empty(mats, root)
    anchor("anchor_grip", (0.0, 0.305, 0.0))
    tris = sum(len(p.vertices) - 2 for o in (root, s_full, s_some, s_empty) for p in o.data.polygons)
    print(f"basket: {tris} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        for o in (s_some, s_empty):
            o.hide_render = True
        turnaround(root, folder, 0.42)
        centre = blender((0.0, 0.15, 0.0))
        cam = camera("above", centre + blender((0.0, 1.4, 1.6)), centre, ortho=0.46)
        root.rotation_euler = (0.0, 0.0, math.radians(-26))
        render(os.path.join(folder, "above.png"), cam)
        for name, shown in (("state-some", s_some), ("state-empty", s_empty)):
            for o in (s_full, s_some, s_empty):
                o.hide_render = o is not shown
            render(os.path.join(folder, f"{name}.png"), cam)
        root.rotation_euler = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    main()
