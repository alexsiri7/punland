"""A big hessian cheese sack on the Co-op floor, object/cheese-sack (#950): rough woven burlap
stencilled CHEESE in Bebas Neue ink on the front, with two variants:
- `state_open` (default, first): slumped open cuffed mouth half full of chunky holey cheese wedges.
- `state_tied`: bulging and cinched at the neck with hemp string and a bow, lumpy as if a cat is
  curled up inside.

Built from scratch every run, <= 2,000 tris total, origin at base centre (y = 0), glTF axes (+Y up,
+Z front).

    blender -b --factory-startup --python art/blender/cheese-sack.py -- \\
        --out frontend/public/models/objects/cheese-sack.glb \\
        [--previews docs/screenshots/blender/cheese-sack]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.kit import lettering, pipe
from lib.palette import material
from lib.props import Place, placed

# STYLE.md indie-dusk palette + cheese.py tones.
COLOURS = {
    "hessian": "#C4A472",       # Warm woven burlap body
    "hessian-cuff": "#B08F5E",  # Folded cuff / seam welt & deeper burlap
    "hessian-in": "#5A4532",    # Shaded hollow sack interior
    "band": "#24473A",          # Co-op green printed stripe
    "ink": "#2A1C1A",           # STYLE.md Architecture ink: CHEESE stencil
    "twine": "#E3D6BC",         # Pale hemp binding string
    "cheese": "#E8B566",        # STYLE.md Window glow: yellow cheese wedges
    "rind": "#D99238",          # Waxy amber cheese rind
    "eyes": "#C99A54",          # STYLE.md Lamp amber: cheese holes
}


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _loft_rings(
    body: Body,
    rings: list[list[Point]],
    part: str,
    *,
    cap_bottom: bool = True,
    cap_top: bool = False,
    top_part: str | None = None,
    invert_normals: bool = False,
) -> None:
    """Lofts a sequence of equal-length closed rings in glTF coordinates into flat-shaded quads."""
    bm = body.bm
    slot = _slot(body, part)
    vrings = [[bm.verts.new(blender(p)) for p in ring] for ring in rings]
    n = len(vrings[0])
    faces: list[bmesh.types.BMFace] = []
    for a, b in zip(vrings, vrings[1:]):
        for k in range(n):
            j = (k + 1) % n
            verts = (a[k], b[k], b[j], a[j]) if invert_normals else (a[k], a[j], b[j], b[k])
            f = bm.faces.new(verts)
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    if cap_bottom:
        f = bm.faces.new(list(reversed(vrings[0])))
        f.material_index = slot
        f.smooth = False
        faces.append(f)
    if cap_top:
        # For an inward-facing cavity floor (going down from rim to floor), top_ring faces UP (+Y = Blender +Z)
        f = bm.faces.new(list(reversed(vrings[-1])) if invert_normals else vrings[-1])
        f.material_index = _slot(body, top_part or part)
        f.smooth = False
        faces.append(f)
    if not invert_normals:
        bmesh.ops.recalc_face_normals(bm, faces=faces)
    else:
        # Cavity walls: ensure each wall face normal points INWARD toward the vertical axis (0, 0, z),
        # and the cavity floor cap normal points UP (+Z in Blender).
        wall_faces = faces[:-1] if cap_top else faces
        for f in wall_faces:
            f.normal_update()
            mid = f.calc_center_median()
            if f.normal.x * mid.x + f.normal.y * mid.y > 0:
                f.normal_flip()
        if cap_top:
            faces[-1].normal_update()
            if faces[-1].normal.z < 0:
                faces[-1].normal_flip()


def _sack_ring(
    y: float,
    rx: float,
    rz: float,
    sides: int = 10,
    *,
    squareness: float = 0.08,
    ear_lumps: float = 0.0,
    belly_lump: float = 0.0,
    pleat: float = 0.0,
    shift_x: float = 0.0,
    shift_z: float = 0.0,
) -> list[Point]:
    """One horizontal cross-section of a woven sack in glTF axes (+Z front)."""
    pts: list[Point] = []
    for k in range(sides):
        t = 2.0 * math.pi * k / sides
        s = math.sin(t)
        c = math.cos(t)
        sq = 1.0 + squareness * (math.cos(4.0 * t - math.pi) * 0.5)
        pl = 1.0 + pleat * math.sin(5.0 * t + 0.3)
        bump = 1.0
        if ear_lumps > 0.0:
            # Pointed cat-ear bulges pushing against upper side-shoulders (clear of front stencil!)
            for a_deg, amp in ((52.0, 0.24), (92.0, 0.22), (-72.0, 0.16)):
                da = math.atan2(math.sin(t - math.radians(a_deg)), math.cos(t - math.radians(a_deg)))
                bump += ear_lumps * amp * math.exp(-(da * da) / 0.14)
        if belly_lump > 0.0:
            # Rounded curled-up body pushing out sides & back, keeping front stencil face smooth
            da1 = math.atan2(math.sin(t + 1.15), math.cos(t + 1.15))
            da2 = math.atan2(math.sin(t - 1.35), math.cos(t - 1.35))
            bump += belly_lump * (0.16 * math.exp(-(da1 * da1) / 0.38) + 0.14 * math.exp(-(da2 * da2) / 0.42))
        x = shift_x + rx * sq * pl * bump * s
        z = shift_z + rz * sq * pl * bump * c
        pts.append((x, y, z))
    return pts


def _cheese_wedge(body: Body, place: Place, radius: float = 0.135, height: float = 0.068, span: float = 48.0) -> None:
    """One chunky yellow cheese wedge with amber back rind and crisp eye spots."""
    half = math.radians(span / 2.0)
    steps = 3
    rind = 0.008
    inner = radius - rind

    def sec(r: float, y: float, inset: float) -> list[Point]:
        out = [(0.0, y, -inset * 1.4)]
        for k in range(steps + 1):
            a = -half + 2.0 * half * k / steps
            rr = r - inset
            out.append((rr * math.sin(a), y, -rr * math.cos(a)))
        return out

    pts = sec(inner, 0.0, 0.002) + sec(inner, 0.002, 0.0) + sec(inner, height - 0.002, 0.0) + sec(inner, height, 0.002)
    body.hull([place(p) for p in pts], "cheese")
    rind_pts = []
    for k in range(steps + 1):
        a = -half + 2.0 * half * k / steps
        for r, y in ((inner - 0.002, 0.002), (radius, 0.003), (radius, height - 0.003), (inner - 0.002, height - 0.002)):
            rind_pts.append((r * math.sin(a), y, -r * math.cos(a)))
    body.hull([place(p) for p in rind_pts], "rind")
    # Two bold eye spots on top face
    for ex, ez, er in ((0.014, -inner * 0.48, 0.011), (-0.015, -inner * 0.72, 0.012)):
        ring = [(ex + er * math.cos(2 * math.pi * k / 5), ez + er * math.sin(2 * math.pi * k / 5)) for k in range(5)]
        body.hull(
            [place((x, height - 0.001, z)) for x, z in ring] + [place((x, height + 0.003, z)) for x, z in ring],
            "eyes",
        )


def _stencil_and_band(
    body: Body,
    y_text: float,
    z_front: float,
    rx_at_text: float,
    rz_at_text: float,
    tilt_x: float = 0.0,
    scale: float = 1.0,
) -> None:
    """Co-op green stencil stripes + crisp flat Bebas Neue CHEESE lettering wrapped smoothly over
    the front of the sack so every letter sits cleanly proud with zero clipping."""
    rad = math.radians(tilt_x)

    def wrap(x: float, y: float, z_off: float) -> Point:
        # Elliptical front surface z(x) on the sack cross-section + proud offset
        u = min(0.88, abs(x) / max(rx_at_text, 0.1))
        ell_z = rz_at_text * math.sqrt(max(0.05, 1.0 - u * u))
        # Tilt slightly with the vertical slope of the sack belly
        dy = y
        z_local = (ell_z - rz_at_text) + z_off
        ry = dy * math.cos(rad) - z_local * math.sin(rad)
        rz = dy * math.sin(rad) + z_local * math.cos(rad)
        return (x, y_text + ry, z_front + rz)

    # Curved 3-segment Co-op green stencil bars above & below CHEESE
    for bar_y in (-0.064 * scale, 0.064 * scale):
        xs = [-0.145 * scale, -0.052 * scale, 0.052 * scale, 0.145 * scale]
        for x0, x1 in zip(xs, xs[1:]):
            pts = [
                wrap(x0, bar_y - 0.010, -0.004),
                wrap(x1, bar_y - 0.010, -0.004),
                wrap(x1, bar_y + 0.010, -0.004),
                wrap(x0, bar_y + 0.010, -0.004),
                wrap(x0, bar_y - 0.010, 0.007),
                wrap(x1, bar_y - 0.010, 0.007),
                wrap(x1, bar_y + 0.010, 0.007),
                wrap(x0, bar_y + 0.010, 0.007),
            ]
            body.hull(pts, "band")

    # Flat Bebas Neue stencil letters sitting 9 mm proud of the burlap surface
    lettering(
        body,
        "CHEESE",
        "ink",
        0.090 * scale,
        place=lambda p: wrap(p[0], p[1], 0.009 + p[2]),
        spacing=1.06,
        depth=0.0,
    )


def build_state_open(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    """Slumped open hessian sack with rolled-down cuff and chunky cheese wedges piled inside."""
    body = Body(mats)
    sides = 10
    outer_specs = [
        (0.000, 0.245, 0.195, 0.14, 0.00),
        (0.065, 0.285, 0.228, 0.12, 0.00),
        (0.210, 0.305, 0.242, 0.06, 0.00),
        (0.390, 0.282, 0.225, 0.03, 0.02),
        (0.525, 0.248, 0.200, 0.02, 0.04),
        (0.568, 0.260, 0.212, 0.02, 0.04),
    ]
    outer_rings = [
        _sack_ring(y, rx, rz, sides, squareness=sq, pleat=pl)
        for y, rx, rz, sq, pl in outer_specs
    ]
    _loft_rings(body, outer_rings, "hessian", cap_bottom=True, cap_top=False)

    # Thick rolled burlap cuff lip
    cuff_rings = [
        outer_rings[-1],
        _sack_ring(0.598, 0.264, 0.216, sides, squareness=0.02, pleat=0.04),
        _sack_ring(0.608, 0.242, 0.196, sides, squareness=0.02, pleat=0.03),
        _sack_ring(0.580, 0.218, 0.176, sides, squareness=0.02, pleat=0.02),
    ]
    _loft_rings(body, cuff_rings, "hessian-cuff", cap_bottom=False, cap_top=False)

    # Dark shaded hollow interior wall & floor facing UP (+Y) at y = 0.44
    inner_rings = [
        cuff_rings[-1],
        _sack_ring(0.440, 0.210, 0.168, sides, squareness=0.02, pleat=0.01),
    ]
    _loft_rings(body, inner_rings, "hessian-in", cap_bottom=False, cap_top=True, top_part="hessian-in", invert_normals=True)

    # Stitched burlap bottom corner ears
    for sx in (-1.0, 1.0):
        body.hull(
            [
                (sx * 0.235, 0.015, -0.020),
                (sx * 0.235, 0.015, 0.020),
                (sx * 0.292, 0.046, -0.014),
                (sx * 0.292, 0.046, 0.014),
                (sx * 0.262, 0.112, -0.016),
                (sx * 0.262, 0.112, 0.016),
            ],
            "hessian-cuff",
        )

    # Pile of 4 chunky cheese wedges sitting solidly INSIDE the open mouth and peeking above the rim!
    # Every wedge stays well within rx=0.20, rz=0.16 so nothing ever clips the burlap walls.
    wedges = [
        # (move, turn_deg, radius, height)
        ((-0.070, 0.515, 0.055), (22, -26, 18), 0.135, 0.072),
        ((0.068, 0.518, 0.048), (18, 32, -16), 0.132, 0.070),
        ((-0.008, 0.555, 0.015), (-20, 10, -12), 0.140, 0.076),
        ((0.015, 0.505, -0.020), (-14, 145, 14), 0.128, 0.068),
    ]
    for mv, rot, rad, h in wedges:
        _cheese_wedge(body, placed(turn=rot, move=mv), radius=rad, height=h)

    # Crisp front CHEESE stencil wrapped across the front belly
    _stencil_and_band(body, y_text=0.285, z_front=0.244, rx_at_text=0.295, rz_at_text=0.236, tilt_x=-5.0, scale=1.0)

    obj = body.finish("state_open")
    obj.parent = parent
    return obj


def build_state_tied(mats: dict[str, bpy.types.Material], parent: bpy.types.Object) -> bpy.types.Object:
    """Bulging hessian sack tied tightly at the neck with hemp twine — lumpy as if a cat is inside."""
    body = Body(mats)
    sides = 10
    body_specs = [
        (0.000, 0.245, 0.198, 0.12, 0.00, 0.00, 0.00),
        (0.085, 0.305, 0.245, 0.08, 0.00, 0.35, 0.00),
        (0.235, 0.335, 0.268, 0.04, 0.00, 0.85, 0.00),
        (0.395, 0.310, 0.248, 0.02, 0.70, 0.65, 0.00),
        (0.505, 0.228, 0.188, 0.01, 1.05, 0.20, 0.03),
        (0.578, 0.098, 0.088, 0.00, 0.00, 0.00, 0.10),
    ]
    body_rings = [
        _sack_ring(y, rx, rz, sides, squareness=sq, ear_lumps=el, belly_lump=bl, pleat=pl)
        for y, rx, rz, sq, el, bl, pl in body_specs
    ]
    _loft_rings(body, body_rings, "hessian", cap_bottom=True, cap_top=False)

    # Flared pleated burlap frill above the tied neck
    frill_rings = [
        body_rings[-1],
        _sack_ring(0.650, 0.135, 0.118, sides, squareness=0.0, pleat=0.18),
        _sack_ring(0.742, 0.178, 0.148, sides, squareness=0.0, pleat=0.22),
        _sack_ring(0.768, 0.155, 0.128, sides, squareness=0.0, pleat=0.18),
    ]
    _loft_rings(body, frill_rings, "hessian-cuff", cap_bottom=False, cap_top=True, top_part="hessian-in")

    # Bottom corner ears
    for sx in (-1.0, 1.0):
        body.hull(
            [
                (sx * 0.240, 0.015, -0.020),
                (sx * 0.240, 0.015, 0.020),
                (sx * 0.302, 0.048, -0.014),
                (sx * 0.302, 0.048, 0.014),
                (sx * 0.272, 0.118, -0.016),
                (sx * 0.272, 0.118, 0.016),
            ],
            "hessian-cuff",
        )

    # Twin chunky wraps of pale hemp twine cinching the neck
    for wrap_y, rad_scale in ((0.566, 1.06), (0.588, 1.06)):
        loop = [
            (0.104 * rad_scale * math.sin(2 * math.pi * k / 10), wrap_y, 0.094 * rad_scale * math.cos(2 * math.pi * k / 10))
            for k in range(10)
        ]
        pipe(body, loop, 0.012, "twine", sides=4, closed=True)

    # Tied knot, twin bow loops & dangling twine tails on the front (+Z)
    knot_z = 0.105
    knot_y = 0.578
    body.hull(
        [
            (dx, knot_y + dy, knot_z + dz)
            for dx in (-0.022, 0.022)
            for dy in (-0.018, 0.018)
            for dz in (-0.014, 0.018)
        ],
        "twine",
    )
    for sx in (-1.0, 1.0):
        bow = [
            (0.0, knot_y, knot_z + 0.008),
            (sx * 0.056, knot_y + 0.036, knot_z + 0.026),
            (sx * 0.088, knot_y + 0.010, knot_z + 0.022),
            (sx * 0.050, knot_y - 0.016, knot_z + 0.014),
            (0.0, knot_y, knot_z + 0.008),
        ]
        pipe(body, bow, 0.0085, "twine", sides=4, closed=False)
        tail = [
            (sx * 0.012, knot_y - 0.006, knot_z + 0.014),
            (sx * 0.046, knot_y - 0.055, knot_z + 0.095),
            (sx * 0.068, knot_y - 0.118, knot_z + 0.145),
        ]
        pipe(body, tail, 0.0075, "twine", sides=4, closed=False)

    # Crisp front CHEESE stencil wrapped smoothly over the stretched belly
    _stencil_and_band(body, y_text=0.270, z_front=0.275, rx_at_text=0.335, rz_at_text=0.268, tilt_x=-7.0, scale=1.0)

    obj = body.finish("state_tied")
    obj.parent = parent
    return obj


def main() -> None:
    args = arguments("Build the Co-op hessian cheese sack with open and tied states (object/cheese-sack).")
    empty_scene()
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    root = bpy.data.objects.new("cheese-sack", None)
    bpy.context.scene.collection.objects.link(root)
    s_open = build_state_open(mats, root)
    s_tied = build_state_tied(mats, root)
    tris_open = sum(len(p.vertices) - 2 for p in s_open.data.polygons)
    tris_tied = sum(len(p.vertices) - 2 for p in s_tied.data.polygons)
    print(f"cheese-sack: state_open={tris_open}, state_tied={tris_tied}, total={tris_open + tris_tied} triangles")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, in_room, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        fl = ground()

        s_tied.hide_render = True
        turnaround(root, folder, 0.78)

        centre = blender((0.0, 0.36, 0.0))
        cam_hi = camera("above", centre + blender((-0.35, 1.35, 2.2)), centre, ortho=0.88)
        render(os.path.join(folder, "state-open-above.png"), cam_hi)

        s_open.hide_render = True
        s_tied.hide_render = False
        cam_front = camera("tied-front", centre + blender((0.0, 0.25, 3.0)), centre, ortho=0.88)
        render(os.path.join(folder, "state-tied-front.png"), cam_front)
        root.rotation_euler = (0.0, 0.0, math.radians(-38))
        render(os.path.join(folder, "state-tied-three-quarter.png"), cam_front)
        root.rotation_euler = (0.0, 0.0, 0.0)

        fl.hide_render = True
        s_open.hide_render = False
        s_tied.hide_render = True
        in_room([(root, (-0.35, -1.10), 12.0)], os.path.join(folder, "scene-co-op.png"), "co-op")


if __name__ == "__main__":
    main()
