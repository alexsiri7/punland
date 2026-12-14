"""Ornate gold-backed oval Victorian hairbrush resting on a matching crimson velvet-lined tray,
with gleaming long golden mane hairs caught across its dark bristles, object/hairbrush.

Modelled at the vanity tabletop height (`TABLE_Y = 0.76 m`, matching `makeup-station.py`, with
origin on the floor `y = 0` directly beneath the tray, following `butter-dish.py` and
`cheese-bell.py`), plus `anchor_grip` at the hairbrush handle.

Built from scratch every run, <= 2,000 tris, origin at floor base centre (y = 0), glTF axes
(+Y up, +Z front).

    blender -b --factory-startup --python art/blender/hairbrush.py -- \\
        --out frontend/public/models/objects/hairbrush.glb \\
        [--previews docs/screenshots/blender/hairbrush]
"""

import argparse
import math
import os
import sys
from collections.abc import Callable, Iterable, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("PUNLAND_BLENDER_DIR"):
    sys.path.insert(0, os.environ["PUNLAND_BLENDER_DIR"])

import bmesh
import bpy
from mathutils import Matrix, Vector

try:
    from lib.build import Body, Point, anchor, blender
    from lib.export import arguments, empty_scene, export_glb
    from lib.palette import material
    from lib.props import Place, placed, same
except ImportError:
    # Standalone fallback when run outside Punland's `art/blender/` directory.
    Point = Sequence[float]
    Place = Callable[[Point], Point]

    def blender(p: Point) -> Vector:
        return Vector((p[0], -p[2], p[1]))

    def same(p: Point) -> Point:
        return tuple(p)

    def placed(
        turn: Sequence[float] = (0, 0, 0),
        move: Point = (0, 0, 0),
        scale: float = 1.0,
    ) -> Place:
        rot = Matrix.Identity(3)
        for axis, deg in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), turn, strict=True):
            rot = Matrix.Rotation(math.radians(deg), 3, Vector(axis)) @ rot

        def _place(p: Point) -> Point:
            return tuple(rot @ (scale * Vector(p)) + Vector(move))

        return _place

    def anchor(name: str, position: Point) -> bpy.types.Object:
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "PLAIN_AXES"
        empty.empty_display_size = 0.05
        empty.location = blender(position)
        bpy.context.scene.collection.objects.link(empty)
        return empty

    def _linear(hex_colour: str) -> tuple[float, float, float, float]:
        def ch(c: float) -> float:
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        rgb = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        return (*(ch(c) for c in rgb), 1.0)

    def material(name: str, hex_colour: str, alpha: float = 1.0) -> bpy.types.Material:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        r, g, b, _ = _linear(hex_colour)
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 1.0
        mat.diffuse_color = (r, g, b, alpha)
        return mat

    class Body:
        def __init__(self, materials: dict[str, bpy.types.Material]):
            self.materials = materials
            self.slots: list[str] = []
            self.bm = bmesh.new()

        def hull(self, points: Iterable[Point], part: str) -> list[bmesh.types.BMFace]:
            verts = [self.bm.verts.new(blender(p)) for p in points]
            out = bmesh.ops.convex_hull(self.bm, input=verts, use_existing_faces=False)
            unused = {
                v
                for v in out["geom_interior"] + out["geom_unused"]
                if isinstance(v, bmesh.types.BMVert)
            }
            if unused:
                bmesh.ops.delete(self.bm, geom=list(unused), context="VERTS")
            if part not in self.slots:
                self.slots.append(part)
            slot = self.slots.index(part)
            faces = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace)]
            for f in faces:
                f.material_index = slot
                f.smooth = False
            return faces

        def finish(self, name: str) -> bpy.types.Object:
            mesh = bpy.data.meshes.new(name)
            self.bm.to_mesh(mesh)
            self.bm.free()
            for part in self.slots:
                mesh.materials.append(self.materials[part])
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(obj)
            return obj

    def arguments(description: str) -> argparse.Namespace:
        parser = argparse.ArgumentParser(description=description)
        parser.add_argument("--out", required=True, help="the glb to write")
        parser.add_argument("--previews", help="optional preview folder")
        argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
        return parser.parse_args(argv)

    def empty_scene() -> None:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj)
        for col in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
            for blk in list(col):
                col.remove(blk)
        bpy.context.scene.render.fps = 24

    def export_glb(path: str, cameras: bool = False) -> None:
        props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
        options = {
            "filepath": path,
            "export_format": "GLB",
            "export_yup": True,
            "export_apply": True,
            "export_texcoords": False,
            "export_normals": True,
            "export_tangents": False,
            "export_materials": "EXPORT",
            "export_image_format": "NONE",
            "export_vertex_color": "NONE",
            "export_colors": False,
            "export_attributes": False,
            "export_cameras": cameras,
            "export_lights": False,
            "export_extras": True,
            "export_animations": False,
            "export_morph": False,
            "export_draco_mesh_compression_enable": False,
        }
        bpy.ops.export_scene.gltf(**{k: v for k, v in options.items() if k in props})


# Palette matched to mayors-office.py, makeup-station.py, and Mayor's golden mane (#E5B94E/#F3CF6A).
# `brass`, `brass-warm`, `brass-bright` match three3d/look.ts GLOSS_MATERIALS.
COLOURS = {
    "mahogany": "#6E4628",      # Victorian mahogany velvet tray body
    "wood-dark": "#4A3A30",     # tray foot base & deep wood reveal
    "velvet": "#C8483B",        # crimson velvet tray lining & brush bolster
    "velvet-deep": "#8E342D",   # crimson velvet cove & bolster shade
    "brass": "#D8B15E",         # antique gold hairbrush back, rim, handle & tray gallery
    "brass-warm": "#C99A54",    # deeper antique gold filigree trim, collar & pommel
    "brass-bright": "#EDD07A",  # embossed Victorian cameo medallion highlight
    "bristle-pad": "#261B19",   # dark ebony bristle cushion pad
    "bristles": "#3D2E2A",      # dark sculpted boar-bristle tufts (catches toon rim)
    "mane-gold": "#E5B94E",     # gleaming long golden mane hair primary wave
    "mane-bright": "#F3CF6A",   # gleaming bright golden mane highlight curl & stray wisp
}

#: Vanity tabletop surface height in metres (exact match to `makeup-station.py`).
TABLE_Y = 0.76


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def oval_ring(rx: float, rz: float, y: float, segs: int = 12) -> list[Point]:
    """Horizontal ellipse ring in XZ at height `y`."""
    return [
        (rx * math.cos(2.0 * math.pi * k / segs), y, rz * math.sin(2.0 * math.pi * k / segs))
        for k in range(segs)
    ]


def add_loft(
    body: Body,
    rings: Sequence[tuple[Sequence[Point], str]],
    *,
    cap_start: str | None = None,
    cap_end: str | None = None,
    place: Place = same,
) -> None:
    """Lofts flat-shaded quad bands through `(ring_points, part)` pairs."""
    bm = body.bm
    n = len(rings[0][0])
    v_rings = [[bm.verts.new(blender(place(p))) for p in ring] for ring, _ in rings]
    faces = []
    for idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:])):
        slot = _slot(body, rings[idx][1])
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = slot
            f.smooth = False
            faces.append(f)
    if cap_start is not None:
        f = bm.faces.new(list(reversed(v_rings[0])))
        f.material_index = _slot(body, cap_start)
        f.smooth = False
        faces.append(f)
    if cap_end is not None:
        f = bm.faces.new(v_rings[-1])
        f.material_index = _slot(body, cap_end)
        f.smooth = False
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: float | Sequence[float],
    part: str,
    sides: int = 5,
    place: Place = same,
    cap_ends: bool = True,
) -> None:
    """Continuous low-poly flat-shaded tube swept along `spine` using parallel transport."""
    bm = body.bm
    slot = _slot(body, part)
    pts = [Vector(place(p)) for p in spine]
    r_list = [radii] * len(pts) if isinstance(radii, (int, float)) else list(radii)

    tangents = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized())

    # Parallel-transport frame along the curve so hair strands never pinch or twist.
    up_ref = Vector((0, 1, 0)) if abs(tangents[0].y) < 0.9 else Vector((1, 0, 0))
    n_vec = tangents[0].cross(up_ref).normalized()
    b_vec = tangents[0].cross(n_vec).normalized()

    rings = []
    for i, (pt, tang, rad) in enumerate(zip(pts, tangents, r_list)):
        if i > 0:
            prev_t = tangents[i - 1]
            axis = prev_t.cross(tang)
            if axis.length > 1e-6:
                angle = math.acos(max(-1.0, min(1.0, prev_t.dot(tang))))
                rot = Matrix.Rotation(angle, 3, axis.normalized())
                n_vec = (rot @ n_vec).normalized()
                b_vec = tang.cross(n_vec).normalized()
        ring = []
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            offset = rad * (math.cos(a) * n_vec + math.sin(a) * b_vec)
            ring.append(bm.verts.new(blender(tuple(pt + offset))))
        rings.append(ring)

    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_ends:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def catmull_rom(points: Sequence[Point], segs_per_span: int = 4) -> list[Point]:
    """Smooth Catmull-Rom spline interpolation through `points` for silky flowing hair strands."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return [tuple(p) for p in pts]
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out: list[Point] = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        steps = segs_per_span if i < len(ext) - 3 else segs_per_span + 1
        for s in range(steps):
            t = s / segs_per_span
            t2, t3 = t * t, t * t * t
            v = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append((v.x, v.y, v.z))
    return out


def build_velvet_tray(body: Body, place: Place) -> None:
    """Ornate oval Victorian mahogany & antique-gold vanity tray with crimson velvet lining,
    sculpted velvet cradle bolster, and twin dainty brass side handles."""
    segs = 16
    rings = [
        (oval_ring(0.124, 0.076, 0.000, segs), "wood-dark"),
        (oval_ring(0.132, 0.082, 0.006, segs), "mahogany"),
        (oval_ring(0.142, 0.090, 0.019, segs), "brass"),
        (oval_ring(0.140, 0.089, 0.025, segs), "brass-warm"),
        (oval_ring(0.126, 0.078, 0.022, segs), "velvet-deep"),
        (oval_ring(0.116, 0.070, 0.013, segs), "velvet"),
    ]
    add_loft(body, rings, cap_start="wood-dark", cap_end="velvet", place=place)

    # Raised crimson velvet bolster cushion along the rear-left of the tray to cradle the brush
    # tilted forward toward the camera (+Z) so bristles & golden mane hair read clearly.
    bolster_pts = [
        (-0.082, 0.023, -0.026),
        (-0.046, 0.032, -0.030),
        (-0.006, 0.030, -0.028),
        (0.026, 0.021, -0.022),
    ]
    add_tube(body, bolster_pts, [0.009, 0.015, 0.014, 0.009], "velvet", sides=6, place=place)

    # Twin dainty curved antique gold side loop handles at x = ±0.140
    for sx in (-1, 1):
        handle_pts = [
            (sx * 0.136, 0.019, -0.023),
            (sx * 0.155, 0.024, -0.013),
            (sx * 0.159, 0.026, 0.000),
            (sx * 0.155, 0.024, 0.013),
            (sx * 0.136, 0.019, 0.023),
        ]
        add_tube(body, handle_pts, 0.0040, "brass", sides=5, place=place, cap_ends=False)


def build_hairbrush(body: Body, place: Place) -> None:
    """Ornate gold-backed oval Victorian hairbrush with embossed cameo back, sculpted tapered
    handle & eyelet finial, dark rubber cushion pad, and 34 fine dark boar-bristle tufts."""
    segs = 14
    # 1. Oval ornate antique-gold back shell (y = -0.018 .. +0.009 in brush local frame)
    shell_rings = [
        (oval_ring(0.030, 0.020, -0.018, segs), "brass-bright"),  # raised cameo centre back
        (oval_ring(0.044, 0.030, -0.016, segs), "brass-warm"),    # recessed filigree border ring
        (oval_ring(0.059, 0.042, -0.011, segs), "brass"),         # domed antique gold shell
        (oval_ring(0.068, 0.050, -0.002, segs), "brass"),         # wide bevelled oval rim
        (oval_ring(0.068, 0.050, 0.006, segs), "brass-warm"),     # stepped upper bezel bead
        (oval_ring(0.061, 0.044, 0.009, segs), "brass"),          # inner bezel lip
        (oval_ring(0.055, 0.039, 0.006, segs), "bristle-pad"),    # cushion recess seam
    ]
    add_loft(body, shell_rings, cap_start="brass-bright", cap_end=None, place=place)

    # 2. Convex dark rubber bristle cushion pillow (y = +0.006 .. +0.016)
    pad_rings = [
        (oval_ring(0.056, 0.040, 0.006, segs), "bristle-pad"),
        (oval_ring(0.044, 0.031, 0.013, segs), "bristle-pad"),
        (oval_ring(0.022, 0.015, 0.016, segs), "bristle-pad"),
    ]
    add_loft(body, pad_rings, cap_start=None, cap_end="bristle-pad", place=place)

    # 3. Sculpted dark boar-bristle tufts (34 slender 4-sided tufts in concentric oval rings)
    bm = body.bm
    bristle_slot = _slot(body, "bristles")

    def add_tuft(tx: float, tz: float, base_y: float, height: float, rad: float) -> None:
        splay_x = tx * 0.12
        splay_z = tz * 0.12
        bpts = [
            (tx + rad, base_y, tz),
            (tx, base_y, tz + rad),
            (tx - rad, base_y, tz),
            (tx, base_y, tz - rad),
        ]
        tip = (tx + splay_x, base_y + height, tz + splay_z)
        vb = [bm.verts.new(blender(place(p))) for p in bpts]
        vt = bm.verts.new(blender(place(tip)))
        faces = [
            bm.faces.new((vb[0], vb[1], vt)),
            bm.faces.new((vb[1], vb[2], vt)),
            bm.faces.new((vb[2], vb[3], vt)),
            bm.faces.new((vb[3], vb[0], vt)),
        ]
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.material_index = bristle_slot
            f.smooth = False

    # Outer ring: 16 slender tufts
    for k in range(16):
        a = 2.0 * math.pi * k / 16
        add_tuft(0.047 * math.cos(a), 0.033 * math.sin(a), 0.010, 0.0155, 0.0029)
    # Middle ring: 12 slender tufts
    for k in range(12):
        a = 2.0 * math.pi * k / 12 + 0.16
        add_tuft(0.031 * math.cos(a), 0.021 * math.sin(a), 0.0135, 0.0165, 0.0030)
    # Central cluster: 6 slender tufts
    for tx, tz in (
        (-0.018, 0.0), (-0.007, 0.006), (-0.007, -0.006),
        (0.007, 0.006), (0.007, -0.006), (0.018, 0.0),
    ):
        add_tuft(tx, tz, 0.0155, 0.0170, 0.0030)

    # 4. Ornate sculpted Victorian antique-gold handle along +X (x = +0.058 .. +0.162)
    h_segs = 8
    handle_profile = [
        (0.058, 0.0095, 0.0145, "brass-warm"),   # fluted neck collar joining oval head
        (0.072, 0.0078, 0.0108, "brass"),        # slim Victorian waist
        (0.095, 0.0092, 0.0138, "brass"),        # swell toward palm grip
        (0.120, 0.0104, 0.0160, "brass"),        # widest palm medallion swell
        (0.142, 0.0085, 0.0124, "brass-warm"),   # taper into finial pommel
        (0.154, 0.0094, 0.0110, "brass-bright"), # turned teardrop finial bulb
        (0.163, 0.0038, 0.0042, "brass-warm"),   # finial tip
    ]
    h_rings = []
    for hx, ry, rz, part in handle_profile:
        ring = [
            (
                hx,
                -0.002 + ry * math.sin(2.0 * math.pi * k / h_segs),
                rz * math.cos(2.0 * math.pi * k / h_segs),
            )
            for k in range(h_segs)
        ]
        h_rings.append((ring, part))
    add_loft(body, h_rings, cap_start=None, cap_end="brass-warm", place=place)

    # Raised antique-gold filigree oval crest boss along top of the handle grip
    body.hull(
        [
            (0.096, 0.006, -0.006), (0.096, 0.006, 0.006),
            (0.132, 0.006, -0.006), (0.132, 0.006, 0.006),
            (0.104, 0.011, -0.003), (0.104, 0.011, 0.003),
            (0.124, 0.011, -0.003), (0.124, 0.011, 0.003),
        ],
        "brass-bright",
    ) if place is same else add_loft(
        body,
        [
            (
                [
                    (0.114 + 0.020 * math.cos(2.0 * math.pi * k / 8), 0.006, 0.008 * math.sin(2.0 * math.pi * k / 8))
                    for k in range(8)
                ],
                "brass-warm",
            ),
            (
                [
                    (0.114 + 0.012 * math.cos(2.0 * math.pi * k / 8), 0.0105, 0.0045 * math.sin(2.0 * math.pi * k / 8))
                    for k in range(8)
                ],
                "brass-bright",
            ),
        ],
        cap_start=None,
        cap_end="brass-bright",
        place=place,
    )

    # Dainty gold hanging ring eyelet at the handle pommel tip
    eye_pts = []
    for k in range(9):
        a = 2.0 * math.pi * k / 8
        eye_pts.append((0.168 + 0.0065 * math.cos(a), -0.002, 0.0065 * math.sin(a)))
    add_tube(body, eye_pts, 0.0020, "brass", sides=4, place=place, cap_ends=False)


def build_golden_mane_hairs(body: Body, brush_place: Place, tray_place: Place) -> None:
    """Silky, smoothly curved long golden mane hairs (`#E5B94E` and `#F3CF6A`) woven organically
    across the dark bristle bed and cascading onto the crimson velvet tray!"""
    # Strand 1: Primary lush flowing golden mane strand (#E5B94E) sweeping in a silky S-curve
    # across the dark bristles and draping softly over the front rim onto the crimson velvet tray.
    ctrl_1 = [
        brush_place((-0.048, 0.022, -0.014)),
        brush_place((-0.026, 0.029, -0.022)),
        brush_place((0.004, 0.031, -0.008)),
        brush_place((0.032, 0.027, 0.006)),
        brush_place((0.024, 0.027, 0.026)),
        brush_place((-0.006, 0.025, 0.036)),
        brush_place((-0.028, 0.018, 0.048)),
        tray_place((-0.056, 0.019, 0.046)),
        tray_place((-0.084, 0.016, 0.040)),
        tray_place((-0.098, 0.0155, 0.020)),
    ]
    pts_1 = catmull_rom(ctrl_1, segs_per_span=3)
    radii_1 = [
        0.0014 + 0.0018 * math.sin(math.pi * i / (len(pts_1) - 1)) ** 0.55
        for i in range(len(pts_1))
    ]
    add_tube(body, pts_1, radii_1, "mane-gold", sides=4)

    # Strand 2: Bright gleaming golden highlight strand (#F3CF6A) gracefully weaving across the
    # centre bristles and trailing out into a gentle curl on the front velvet bed.
    ctrl_2 = [
        brush_place((-0.042, 0.021, 0.012)),
        brush_place((-0.018, 0.031, 0.014)),
        brush_place((0.010, 0.032, -0.006)),
        brush_place((0.040, 0.026, -0.010)),
        brush_place((0.048, 0.022, 0.014)),
        tray_place((0.030, 0.018, 0.044)),
        tray_place((0.002, 0.016, 0.054)),
        tray_place((-0.028, 0.0155, 0.050)),
    ]
    pts_2 = catmull_rom(ctrl_2, segs_per_span=3)
    radii_2 = [
        0.0012 + 0.0016 * math.sin(math.pi * i / (len(pts_2) - 1)) ** 0.55
        for i in range(len(pts_2))
    ]
    add_tube(body, pts_2, radii_2, "mane-bright", sides=4)

    # Strand 3: Delicate sweeping golden curl (#F3CF6A) arching softly over the upper bristles
    # so the shimmering mane hair catches light cleanly from every camera elevation.
    ctrl_3 = [
        brush_place((-0.030, 0.022, -0.004)),
        brush_place((-0.010, 0.036, 0.002)),
        brush_place((0.014, 0.037, 0.012)),
        brush_place((0.034, 0.028, 0.018)),
        brush_place((0.044, 0.019, 0.026)),
    ]
    pts_3 = catmull_rom(ctrl_3, segs_per_span=3)
    radii_3 = [
        0.0010 + 0.0014 * math.sin(math.pi * i / (len(pts_3) - 1)) ** 0.6
        for i in range(len(pts_3))
    ]
    add_tube(body, pts_3, radii_3, "mane-bright", sides=4)


def build() -> tuple[bpy.types.Object, Point]:
    mats = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    body = Body(mats)

    # Tray sits flush on the vanity tabletop at y = TABLE_Y (0.76 m), gently angled toward camera.
    tray_place = placed(turn=(0.0, 8.0, 0.0), move=(0.0, TABLE_Y, 0.0))
    build_velvet_tray(body, tray_place)

    # Hairbrush rests diagonally inside the velvet tray, cradled by the rear bolster and tilted
    # 24° toward +Z so the ornate gold rim/handle, dark bristles & silky golden hair read clearly.
    def brush_place(p: Point) -> Point:
        bp = placed(turn=(24.0, -9.0, -3.5), move=(-0.044, 0.041, -0.004))
        return tray_place(bp(p))

    build_hairbrush(body, brush_place)
    build_golden_mane_hairs(body, brush_place, tray_place)

    grip_pos = brush_place((0.115, 0.0, 0.0))
    return body.finish("hairbrush"), grip_pos


def main() -> None:
    args = arguments("Build the Mayor's ornate gold Victorian hairbrush on velvet tray (object/hairbrush).")
    empty_scene()
    obj, grip_pos = build()
    anchor("anchor_grip", grip_pos)

    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"hairbrush: {len(obj.data.vertices)} verts, {len(obj.data.polygons)} faces, {tri_count} tris")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, render, stage, toon

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()

        # Temporary mahogany tabletop surface at y = TABLE_Y for crisp contact-shadow previews.
        mesh = bpy.data.meshes.new("table-preview")
        h = 0.55
        mesh.from_pydata(
            [(-h, -h, TABLE_Y), (h, -h, TABLE_Y), (h, h, TABLE_Y), (-h, h, TABLE_Y)],
            [],
            [(0, 1, 2, 3)],
        )
        tmat = material("table-preview", "#8A5A34")
        toon(tmat)
        mesh.materials.append(tmat)
        tbl_obj = bpy.data.objects.new("table-preview", mesh)
        bpy.context.scene.collection.objects.link(tbl_obj)

        centre = blender((0.01, TABLE_Y + 0.045, 0.0))
        cam = camera("turnaround", centre + blender((0.0, 0.16, 1.0)), centre, ortho=0.34)
        for view, deg in (("front", 0), ("three-quarter", -38), ("side", -90), ("back", 180)):
            obj.rotation_euler = (0.0, 0.0, math.radians(deg))
            render(os.path.join(folder, f"turnaround-{view}.png"), cam)

        # Elevated 3/4 hero close-up showing the dark bristles, golden mane strands & velvet tray.
        obj.rotation_euler = (0.0, 0.0, math.radians(-18))
        above_cam = camera("above", centre + blender((-0.14, 0.72, 0.72)), centre, ortho=0.32)
        render(os.path.join(folder, "above.png"), above_cam)

        # Underside peek (remove table temporarily) to verify ornate gold cameo back!
        bpy.data.objects.remove(tbl_obj)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        under_cam = camera("under", centre + blender((0.15, -0.65, 0.55)), centre, ortho=0.32)
        render(os.path.join(folder, "under.png"), under_cam)


if __name__ == "__main__":
    main()
