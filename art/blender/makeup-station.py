"""Compact Victorian gilded vanity makeup station for the Mayor's office, object/makeup-station.

Harmonized with `art/blender/mayors-office.py`: rich mahogany carcass & bevelled tabletop
(y = 0.76 m), antique gold trim & arched mirror frame rising to y = 1.52 m with nine warm
self-lit Hollywood vanity bulbs around the arch, dark wood shadow accents, a tucked crimson
velvet vanity stool under the knee-hole, and tabletop accessories (faceted perfume bottle with
crimson atomizer, open gilded powder compact with puff, and amber hoof-polish jar) grouped on the
left so the right tabletop (x = +0.06..+0.44, z = -0.10..+0.22, y = 0.76 m) stays open for the
Mayor's hairbrush tray (`object/hairbrush`).

Built from scratch every run, <= 2,000 tris, origin at floor base centre (y = 0), glTF axes
(+Y up, +Z front).

    blender -b --factory-startup --python art/blender/makeup-station.py -- \\
        --out frontend/public/models/objects/makeup-station.glb \\
        [--previews docs/screenshots/blender/makeup-station]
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
    from lib.build import Body, Point, blender
    from lib.export import arguments, empty_scene, export_glb
    from lib.palette import material
    from lib.props import Place, lathe, placed, same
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
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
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

    def lathe(
        body: Body,
        profile: Sequence[tuple[float, float]],
        part: str,
        place: Place = same,
        sides: int = 10,
        centre: Point = (0, 0, 0),
    ) -> None:
        if part not in body.slots:
            body.slots.append(part)
        slot = body.slots.index(part)
        cx, cy, cz = centre
        angles = [2.0 * math.pi * k / sides for k in range(sides)]
        rings = []
        for y, r in profile:
            if r == 0:
                rings.append([body.bm.verts.new(blender(place((cx, cy + y, cz))))])
            else:
                rings.append(
                    [
                        body.bm.verts.new(
                            blender(place((cx + r * math.sin(t), cy + y, cz + r * math.cos(t))))
                        )
                        for t in angles
                    ]
                )
        for a, b in zip(rings, rings[1:]):
            n = len(a) if len(a) > 1 else len(b)
            for k in range(n):
                if len(a) == 1 and len(b) == 1:
                    break
                j = (k + 1) % n
                if len(a) == 1:
                    verts = (a[0], b[j], b[k])
                elif len(b) == 1:
                    verts = (a[k], a[j], b[0])
                else:
                    verts = (a[k], a[j], b[j], b[k])
                face = body.bm.faces.new(verts)
                face.material_index = slot
                face.smooth = False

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


# Palette matched to art/blender/mayors-office.py and three3d/look.ts material hooks:
# - `bulb` is in GLOW_MATERIALS (unlit warm self-glow in game & previews)
# - `brass`, `brass-warm`, `mirror-sheen`, `glass-sheen`, `bottle-purple`, `bottle-amber`
#   are in GLOSS_MATERIALS (hard-stepped specular toon glint).
COLOURS = {
    "mahogany": "#6E4628",      # rich mahogany vanity carcass, posts & stool legs
    "mahogany-warm": "#8A5A34", # warm polished mahogany tabletop & raised drawer panels
    "wood-dark": "#4A3A30",     # dark wood recessed shadow trim, mirror back & foot pads
    "brass": "#D8B15E",         # antique gold arched mirror frame, inlay, pulls & caps
    "brass-warm": "#C99A54",    # deeper antique gold scroll crest, inner bead & rings
    "velvet": "#C8483B",        # crimson velvet stool cushion & perfume atomizer bulb
    "velvet-deep": "#8E342D",   # deep crimson stool piping & skirt trim
    "mirror-sheen": "#B4C8D4",  # vintage silvered mirror glass
    "glass-sheen": "#E4EFF4",   # crisp diagonal specular highlight bands on mirror glass
    "bulb": "#FFF3D6",          # warm cream Hollywood vanity bulbs (emissive + GLOW_MATERIALS)
    "bottle-purple": "#8A7FA8", # faceted violet-amethyst perfume flacon
    "bottle-amber": "#C99A54",  # amber hoof-polish glass jar
    "powder-pink": "#E5B4AA",   # pressed blush powder inside open compact
    "cream": "#F0E6D2",         # powder puff & hoof-polish paper label
    "ink": "#2A1C1A",           # dark bronze bulb sockets & hoof-polish applicator cap
}

#: Exact tabletop surface height in metres (shared with `hairbrush.py`).
TABLE_Y = 0.76
#: Vanity overall width (X) and depth (Z) in metres.
TOP_HALF_X = 0.475
TOP_HALF_Z = 0.240


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    place: Place = same,
) -> None:
    """Clean 12-triangle rectangular box in glTF coordinates (no redundant triangulation)."""
    bm = body.bm
    slot = _slot(body, part)
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    coords = (
        (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
        (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1),
    )
    vs = [bm.verts.new(blender(place(p))) for p in coords]
    quads = (
        (vs[0], vs[3], vs[2], vs[1]),  # -Y bottom
        (vs[4], vs[5], vs[6], vs[7]),  # +Y top
        (vs[0], vs[1], vs[5], vs[4]),  # -Z back
        (vs[2], vs[3], vs[7], vs[6]),  # +Z front
        (vs[3], vs[0], vs[4], vs[7]),  # -X left
        (vs[1], vs[2], vs[6], vs[5]),  # +X right
    )
    faces = []
    for q in quads:
        f = bm.faces.new(q)
        f.material_index = slot
        f.smooth = False
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_chamfer_slab(
    body: Body,
    hx: float,
    hz: float,
    y0: float,
    y1: float,
    chamfer: float,
    side_part: str,
    top_part: str | None = None,
    place: Place = same,
) -> None:
    """Octagonal-cornered bevelled mahogany tabletop or plinth slab."""
    bm = body.bm
    c = min(chamfer, hx * 0.25, hz * 0.25)
    ring_xy = (
        (hx - c, hz), (-hx + c, hz), (-hx, hz - c), (-hx, -hz + c),
        (-hx + c, -hz), (hx - c, -hz), (hx, -hz + c), (hx, hz - c),
    )
    v_bot = [bm.verts.new(blender(place((x, y0, z)))) for x, z in ring_xy]
    v_top = [bm.verts.new(blender(place((x, y1, z)))) for x, z in ring_xy]
    slot_s = _slot(body, side_part)
    slot_t = _slot(body, top_part or side_part)
    faces = []
    n = len(ring_xy)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
        f.material_index = slot_s
        f.smooth = False
        faces.append(f)
    f_bot = bm.faces.new(list(reversed(v_bot)))
    f_bot.material_index = slot_s
    f_bot.smooth = False
    f_top = bm.faces.new(v_top)
    f_top.material_index = slot_t
    f_top.smooth = False
    faces.extend((f_bot, f_top))
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_cylinder_y(
    body: Body,
    cx: float,
    cz: float,
    y0: float,
    y1: float,
    r0: float,
    r1: float,
    part: str,
    sides: int = 8,
    place: Place = same,
    cap_bot: bool = True,
    cap_top: bool = True,
) -> None:
    """Vertical tapered prism along Y with exact flat caps."""
    bm = body.bm
    slot = _slot(body, part)
    ang = [2.0 * math.pi * k / sides for k in range(sides)]
    v0 = [bm.verts.new(blender(place((cx + r0 * math.cos(a), y0, cz + r0 * math.sin(a))))) for a in ang]
    v1 = [bm.verts.new(blender(place((cx + r1 * math.cos(a), y1, cz + r1 * math.sin(a))))) for a in ang]
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        f = bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
        f.material_index = slot
        f.smooth = False
        faces.append(f)
    if cap_bot:
        fb = bm.faces.new(list(reversed(v0)))
        fb.material_index = slot
        fb.smooth = False
        faces.append(fb)
    if cap_top:
        ft = bm.faces.new(v1)
        ft.material_index = slot
        ft.smooth = False
        faces.append(ft)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def add_arch_frame(
    body: Body,
    half_w: float,
    y_base: float,
    y_spring: float,
    arch_r: float,
    frame_w: float,
    z_back: float,
    z_front: float,
    part: str,
    arch_segs: int = 10,
) -> list[tuple[float, float]]:
    """Extruded U-shaped Victorian arched moulding in XY; returns front-face centreline points
    for placing Hollywood vanity bulbs evenly around the arch."""
    bm = body.bm
    slot = _slot(body, part)

    # Outer & inner contour points in XY from bottom-left -> top-left -> arch -> top-right -> bottom-right.
    outer: list[tuple[float, float]] = [(-half_w, y_base)]
    inner: list[tuple[float, float]] = [(-half_w + frame_w, y_base)]
    for i in range(arch_segs + 1):
        # Angle pi (left) down to 0 (right) over the top arch
        a = math.pi * (1.0 - i / arch_segs)
        ca, sa = math.cos(a), math.sin(a)
        outer.append((half_w * ca, y_spring + arch_r * sa))
        inner.append(((half_w - frame_w) * ca, y_spring + (arch_r - frame_w) * sa))
    outer.append((half_w, y_base))
    inner.append((half_w - frame_w, y_base))

    n = len(outer)
    vo_b = [bm.verts.new(blender((x, y, z_back))) for x, y in outer]
    vo_f = [bm.verts.new(blender((x, y, z_front))) for x, y in outer]
    vi_b = [bm.verts.new(blender((x, y, z_back))) for x, y in inner]
    vi_f = [bm.verts.new(blender((x, y, z_front))) for x, y in inner]

    faces = []
    for i in range(n - 1):
        # Front face, back face, outer rim, inner bevel
        faces.append(bm.faces.new((vo_f[i], vi_f[i], vi_f[i + 1], vo_f[i + 1])))
        faces.append(bm.faces.new((vo_b[i + 1], vi_b[i + 1], vi_b[i], vo_b[i])))
        faces.append(bm.faces.new((vo_b[i], vo_f[i], vo_f[i + 1], vo_b[i + 1])))
        faces.append(bm.faces.new((vi_f[i], vi_b[i], vi_b[i + 1], vi_f[i + 1])))
    # Cap both bottom ends on the plinth
    faces.append(bm.faces.new((vo_b[0], vi_b[0], vi_f[0], vo_f[0])))
    faces.append(bm.faces.new((vo_f[-1], vi_f[-1], vi_b[-1], vo_b[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False

    # Return midpoints along the front face of the moulding for bulb placement.
    return [((ox + ix) * 0.5, (oy + iy) * 0.5) for (ox, oy), (ix, iy) in zip(outer, inner)]


def add_arch_plate(
    body: Body,
    half_w: float,
    y_base: float,
    y_spring: float,
    arch_r: float,
    z_plane: float,
    part: str,
    arch_segs: int = 10,
    facing_front: bool = True,
) -> None:
    """Single arched n-gon face for mirror glass or rear backing."""
    bm = body.bm
    slot = _slot(body, part)
    pts: list[tuple[float, float]] = [(-half_w, y_base)]
    for i in range(arch_segs + 1):
        a = math.pi * (1.0 - i / arch_segs)
        pts.append((half_w * math.cos(a), y_spring + arch_r * math.sin(a)))
    pts.append((half_w, y_base))
    verts = [bm.verts.new(blender((x, y, z_plane))) for x, y in pts]
    if facing_front:
        verts = list(reversed(verts))
    f = bm.faces.new(verts)
    f.material_index = slot
    f.smooth = False


def build_table_and_drawers(body: Body) -> None:
    """Victorian mahogany vanity table: chamfered tabletop at y = 0.76 m, antique gold inlay edge,
    three panelled drawers with brass pulls, and four turned tapered legs with brass sabots."""
    # 1. Bevelled mahogany tabletop (exact top at TABLE_Y = 0.76 m)
    add_chamfer_slab(
        body, TOP_HALF_X, TOP_HALF_Z, TABLE_Y - 0.032, TABLE_Y, 0.022, "mahogany", "mahogany-warm"
    )
    # Recessed dark shadow reveal under the tabletop
    add_chamfer_slab(
        body, TOP_HALF_X - 0.016, TOP_HALF_Z - 0.014, TABLE_Y - 0.044, TABLE_Y - 0.032, 0.014, "wood-dark"
    )
    # Slim antique gold inlay moulding strip along front and sides of the tabletop edge
    add_box(body, (-TOP_HALF_X + 0.020, TABLE_Y - 0.020, TOP_HALF_Z - 0.002), (TOP_HALF_X - 0.020, TABLE_Y - 0.010, TOP_HALF_Z + 0.004), "brass")
    for sx in (-1, 1):
        x0 = sx * (TOP_HALF_X - 0.002)
        x1 = sx * (TOP_HALF_X + 0.004)
        add_box(body, (min(x0, x1), TABLE_Y - 0.020, -TOP_HALF_Z + 0.022), (max(x0, x1), TABLE_Y - 0.010, TOP_HALF_Z - 0.022), "brass")

    # 2. Main apron / drawer carcass: deeper side pedestals flanking a gentle central knee-hole
    # Left & right side drawer boxes (y = 0.560 .. 0.716)
    for sx in (-1, 1):
        x_lo, x_hi = sorted((sx * 0.148, sx * 0.435))
        add_box(body, (x_lo, 0.560, -0.205), (x_hi, 0.716, 0.200), "mahogany")
        # Raised mahogany drawer front panel + gilt border trim
        px0, px1 = sorted((sx * 0.165, sx * 0.415))
        add_box(body, (px0, 0.580, 0.198), (px1, 0.696, 0.210), "brass-warm")
        add_box(body, (px0 + 0.012, 0.592, 0.208), (px1 - 0.012, 0.684, 0.218), "mahogany-warm")
        # Antique gold escutcheon plate & sculpted faceted Victorian pull knob
        cx = sx * 0.290
        add_box(body, (cx - 0.024, 0.625, 0.216), (cx + 0.024, 0.651, 0.223), "brass")
        add_box(body, (cx - 0.012, 0.630, 0.223), (cx + 0.012, 0.646, 0.236), "brass")

    # Centre kneehole drawer box (shallower so stool fits comfortably underneath: y = 0.618 .. 0.716)
    add_box(body, (-0.148, 0.618, -0.205), (0.148, 0.716, 0.200), "mahogany")
    add_box(body, (-0.128, 0.632, 0.198), (0.128, 0.702, 0.212), "mahogany-warm")
    # Antique gold scalloped drop trim under the centre drawer + centre pull
    add_box(body, (-0.115, 0.612, 0.195), (0.115, 0.624, 0.208), "brass-warm")
    add_box(body, (-0.028, 0.654, 0.210), (0.028, 0.680, 0.218), "brass")
    add_box(body, (-0.013, 0.660, 0.218), (0.013, 0.674, 0.232), "brass")

    # 3. Four turned Victorian mahogany legs with antique brass foot sabots & gilt collar rings
    leg_profile_wood = [
        (0.052, 0.016),
        (0.370, 0.024),
        (0.460, 0.032),
        (0.562, 0.030),
    ]
    foot_profile_brass = [
        (0.000, 0.000),
        (0.000, 0.018),
        (0.052, 0.0165),
    ]
    for sx in (-1, 1):
        for sz in (-1, 1):
            lx = sx * 0.405
            lz = sz * 0.172
            # Brass sabot foot resting cleanly on y = 0.000
            lathe(body, foot_profile_brass, "brass", placed((0, 0, 0), (lx, 0.0, lz)), sides=6)
            # Turned mahogany leg shaft
            lathe(body, leg_profile_wood, "mahogany", placed((0, 0, 0), (lx, 0.0, lz)), sides=6)
            # Gilt knee collar ring
            add_cylinder_y(body, lx, lz, 0.448, 0.466, 0.035, 0.035, "brass-warm", sides=6, cap_bot=False, cap_top=False)
            # Square mahogany top leg block meeting the apron
            add_box(body, (lx - 0.029, 0.555, lz - 0.029), (lx + 0.029, 0.720, lz + 0.029), "mahogany")

    # Slim side stretchers & rear lower rail (gives sturdy Victorian joinery without blocking the stool)
    for sx in (-1, 1):
        lx = sx * 0.405
        add_box(body, (lx - 0.013, 0.145, -0.165), (lx + 0.013, 0.172, 0.165), "wood-dark")
    add_box(body, (-0.395, 0.145, -0.182), (0.395, 0.172, -0.160), "wood-dark")


def build_velvet_stool(body: Body) -> None:
    """Compact Victorian crimson-velvet vanity stool tucked neatly beneath the knee-hole
    (stays inside the vanity's 0.48 m depth footprint, grounded at y = 0)."""
    sz_c = 0.035
    # Four slim mahogany stool legs grounded at y = 0.000
    for sx in (-1, 1):
        for sz in (-1, 1):
            lx = sx * 0.135
            lz = sz_c + sz * 0.100
            add_cylinder_y(body, lx, lz, 0.000, 0.032, 0.012, 0.011, "brass-warm", sides=4, cap_top=False)
            add_cylinder_y(body, lx, lz, 0.032, 0.365, 0.011, 0.018, "mahogany", sides=4, cap_bot=False, cap_top=False)
    # Dark wood stool apron frame + gilt braid trim + plump domed crimson velvet cushion
    add_box(body, (-0.152, 0.340, sz_c - 0.115), (0.152, 0.382, sz_c + 0.115), "mahogany")
    add_box(body, (-0.164, 0.380, sz_c - 0.126), (0.164, 0.394, sz_c + 0.126), "brass")
    add_chamfer_slab(body, 0.168, 0.130, 0.394, 0.438, 0.028, "velvet-deep", "velvet", placed((0, 0, 0), (0.0, 0.0, sz_c)))
    add_chamfer_slab(body, 0.142, 0.104, 0.438, 0.456, 0.026, "velvet", "velvet", placed((0, 0, 0), (0.0, 0.0, sz_c)))


def build_arched_mirror(body: Body) -> None:
    """Ornate Victorian arched gilt mirror rising from y = 0.76 m to y = 1.52 m, with flanking
    turned supports, silvered glass, crisp specular sheen, golden crest finial, and 9 glowing
    Hollywood vanity bulbs."""
    mz = -0.178

    # 1. Raised mahogany jewellery plinth at mirror base (keeps z > -0.132 completely free!)
    add_chamfer_slab(body, 0.375, 0.048, TABLE_Y, TABLE_Y + 0.036, 0.014, "mahogany", "mahogany-warm", placed((0, 0, 0), (0.0, 0.0, mz)))
    add_box(body, (-0.360, TABLE_Y + 0.028, mz + 0.044), (0.360, TABLE_Y + 0.036, mz + 0.050), "brass")

    # 2. Two flanking turned mahogany-and-gilt mirror side standards with finial caps
    for sx in (-1, 1):
        px = sx * 0.335
        add_cylinder_y(body, px, mz, TABLE_Y + 0.036, 1.18, 0.020, 0.017, "mahogany", sides=6, cap_bot=False, cap_top=False)
        add_cylinder_y(body, px, mz, TABLE_Y + 0.036, TABLE_Y + 0.068, 0.026, 0.022, "brass-warm", sides=6, cap_bot=False)
        # Brass mounting bracket gripping the mirror side
        bx0, bx1 = sorted((px, sx * 0.292))
        add_box(body, (bx0, 1.07, mz - 0.010), (bx1, 1.105, mz + 0.010), "brass")
        # Turned brass acorn finial atop each side post
        lathe(
            body,
            [(0.0, 0.017), (0.018, 0.024), (0.044, 0.014), (0.064, 0.0)],
            "brass",
            placed((0, 0, 0), (px, 1.18, mz)),
            sides=5,
        )

    # 3. Arched Victorian gilt mirror frame (x = -0.295..+0.295, y = 0.796..1.465)
    y_base = TABLE_Y + 0.036
    y_spring = 1.170
    half_w = 0.295
    arch_r = 0.295  # exact semicircle peaking at y = 1.465 m
    frame_w = 0.056

    # Main antique gold frame (cleanly separated from inner bead to prevent any coplanar z-fighting)
    add_arch_frame(body, half_w, y_base, y_spring, arch_r, frame_w, mz - 0.024, mz + 0.018, "brass", arch_segs=8)
    # Recessed deeper antique gold inner stepped bezel
    add_arch_frame(
        body, half_w - frame_w, y_base + 0.008, y_spring, arch_r - frame_w,
        0.014, mz + 0.002, mz + 0.012, "brass-warm", arch_segs=8,
    )
    # Bottom gilt sill bar completing the closed frame base
    add_box(body, (-half_w, y_base, mz - 0.024), (half_w, y_base + 0.032, mz + 0.018), "brass")

    # Dark wood rear backing panel + front silvered mirror glass
    inner_w = half_w - frame_w - 0.012
    inner_r = arch_r - frame_w - 0.012
    add_arch_plate(body, half_w - 0.004, y_base + 0.004, y_spring, arch_r - 0.004, mz - 0.026, "wood-dark", arch_segs=8, facing_front=False)
    add_arch_plate(body, inner_w + 0.004, y_base + 0.026, y_spring, inner_r + 0.004, mz + 0.003, "mirror-sheen", arch_segs=8, facing_front=True)

    # Two crisp diagonal glass reflection stripes proud of the mirror plane by 2 mm
    for (x0, y0, x1, y1, w) in (
        (-0.155, 1.06, 0.075, 1.32, 0.026),
        (-0.085, 0.94, 0.145, 1.20, 0.014),
    ):
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln * w * 0.5, dx / ln * w * 0.5
        bm = body.bm
        slot = _slot(body, "glass-sheen")
        z_s = mz + 0.0055
        vs = [
            bm.verts.new(blender((x0 - nx, y0 - ny, z_s))),
            bm.verts.new(blender((x1 - nx, y1 - ny, z_s))),
            bm.verts.new(blender((x1 + nx, y1 + ny, z_s))),
            bm.verts.new(blender((x0 + nx, y0 + ny, z_s))),
        ]
        f = bm.faces.new(vs)
        f.material_index = slot
        f.smooth = False

    # 4. Ornate Victorian gilded shell crest finial crowning the arch up to y = 1.522 m
    add_box(body, (-0.092, 1.445, mz - 0.018), (0.092, 1.472, mz + 0.018), "brass-warm")
    body.hull(
        [
            (-0.075, 1.460, mz - 0.014), (0.075, 1.460, mz - 0.014),
            (-0.075, 1.460, mz + 0.020), (0.075, 1.460, mz + 0.020),
            (-0.042, 1.505, mz - 0.008), (0.042, 1.505, mz - 0.008),
            (-0.042, 1.505, mz + 0.016), (0.042, 1.505, mz + 0.016),
            (0.0, 1.522, mz + 0.004),
        ],
        "brass",
    )
    # Flanking tiny gilt scroll bosses on either side of the crest
    for sx in (-1, 1):
        add_box(body, (sx * 0.088 - 0.018, 1.448, mz - 0.010), (sx * 0.088 + 0.018, 1.476, mz + 0.016), "brass-warm")

    # 5. Nine warm glowing Hollywood vanity bulbs around the arched frame
    # 2 on each vertical side + 5 evenly spaced across the arch!
    mid_w = half_w - frame_w * 0.5
    mid_r = arch_r - frame_w * 0.5
    bulb_xy: list[tuple[float, float]] = [
        (-mid_w, 0.90),
        (-mid_w, 1.04),
        (mid_w, 0.90),
        (mid_w, 1.04),
    ]
    for i in range(5):
        a = math.radians(170.0 - 40.0 * i)  # 170, 130, 90, 50, 10 deg -> perfectly symmetric
        bulb_xy.append((mid_w * math.cos(a), y_spring + mid_r * math.sin(a)))

    socket_profile = [
        (0.000, 0.013),
        (0.010, 0.011),
    ]
    bulb_profile = [
        (0.010, 0.012),
        (0.023, 0.022),
        (0.036, 0.016),
        (0.043, 0.000),
    ]
    z_frame_front = mz + 0.018
    for bx, by in bulb_xy:
        p = placed((90, 0, 0), (bx, by, z_frame_front))
        lathe(body, socket_profile, "ink", p, sides=5)
        lathe(body, bulb_profile, "bulb", p, sides=6)


def build_tabletop_props(body: Body) -> None:
    """Victorian vanity tabletop props grouped on the LEFT side (x = -0.40..-0.06) at y = 0.76 m,
    leaving the right side (x = +0.06..+0.44) open and flat for the Mayor's hairbrush tray."""
    y = TABLE_Y

    # 1. Faceted amethyst perfume bottle with brass collar & crimson squeeze atomizer bulb
    px, pz = -0.345, 0.025
    bottle_profile = [
        (0.000, 0.028),
        (0.016, 0.037),
        (0.058, 0.037),
        (0.080, 0.014),
    ]
    lathe(body, bottle_profile, "bottle-purple", placed((0, 0, 0), (px, y, pz)), sides=6)
    # Antique gold collar & spray turret
    lathe(
        body,
        [(0.078, 0.015), (0.102, 0.015), (0.114, 0.009), (0.114, 0.0)],
        "brass",
        placed((0, 0, 0), (px, y, pz)),
        sides=6,
    )
    # Short gold atomizer tube angling right to crimson squeeze bulb
    add_box(body, (px + 0.008, y + 0.096, pz - 0.004), (px + 0.034, y + 0.104, pz + 0.004), "brass-warm")
    lathe(
        body,
        [(0.0, 0.0), (0.012, 0.019), (0.030, 0.018), (0.042, 0.0)],
        "velvet",
        placed((0, 0, -58), (px + 0.032, y + 0.098, pz)),
        sides=5,
    )

    # 2. Open gilded powder compact with rosy blush cake, cream powder puff & hinged open lid
    cx, cz = -0.155, 0.105
    cp = placed((0, 18, 0), (cx, y, cz))
    # Gold base rim
    add_cylinder_y(body, 0.0, 0.0, 0.000, 0.016, 0.044, 0.046, "brass", sides=8, place=cp, cap_bot=False)
    # Pressed rosy blush powder pan recessed slightly inside
    add_cylinder_y(body, 0.0, 0.0, 0.015, 0.0185, 0.037, 0.037, "powder-pink", sides=6, place=cp, cap_bot=False)
    # Soft cream powder puff resting slightly off-centre on the compact
    lathe(
        body,
        [(0.0, 0.022), (0.011, 0.022), (0.017, 0.0)],
        "cream",
        placed((0, 18, 0), (cx + 0.013, y + 0.017, cz + 0.008)),
        sides=6,
    )
    # Hinged gilded lid anchored directly to the compact's rear hinge (0, 0.015, -0.044) in cp space
    add_box(body, (-0.016, 0.011, -0.049), (0.016, 0.020, -0.041), "brass-warm", place=cp)

    def lid_place(p: Point) -> Point:
        rad = math.radians(-95.0)
        c, s = math.cos(rad), math.sin(rad)
        x, ly, z = p
        ry = ly * c - z * s
        rz = ly * s + z * c
        return cp((x, 0.016 + ry, -0.044 + rz))

    add_cylinder_y(body, 0.0, 0.044, 0.000, 0.008, 0.045, 0.043, "brass", sides=8, place=lid_place)
    add_cylinder_y(body, 0.0, 0.044, -0.001, 0.001, 0.036, 0.036, "mirror-sheen", sides=8, place=lid_place, cap_top=False)

    # 3. Amber hoof-polish jar with cream label band & tall dark applicator brush cap
    hx, hz = -0.225, -0.025
    hp = placed((0, -14, 0), (hx, 0.0, hz))
    add_box(body, (-0.024, y, -0.024), (0.024, y + 0.052, 0.024), "bottle-amber", place=hp)
    add_box(body, (-0.0255, y + 0.014, -0.0255), (0.0255, y + 0.036, 0.0255), "cream", place=hp)
    add_cylinder_y(body, hx, hz, y + 0.052, y + 0.062, 0.015, 0.014, "brass", sides=6, cap_bot=False)
    add_cylinder_y(body, hx, hz, y + 0.062, y + 0.104, 0.012, 0.008, "ink", sides=6, cap_bot=False)


def build() -> bpy.types.Object:
    mats = {name: material(name, hex_col) for name, hex_col in COLOURS.items()}
    # Give the `bulb` material exact strength-1.0 core glTF emission (no extensionsRequired)
    # alongside its GLOW_MATERIALS name hook in Punland's renderer.
    bulb_mat = mats["bulb"]
    bsdf = next(n for n in bulb_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Emission Color"].default_value = bsdf.inputs["Base Color"].default_value
    bsdf.inputs["Emission Strength"].default_value = 1.0

    body = Body(mats)
    build_table_and_drawers(body)
    build_velvet_stool(body)
    build_arched_mirror(body)
    build_tabletop_props(body)
    return body.finish("makeup-station")


def main() -> None:
    args = arguments("Build the Victorian gilded vanity makeup station (object/makeup-station).")
    empty_scene()
    obj = build()
    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"makeup-station: {len(obj.data.vertices)} verts, {len(obj.data.polygons)} faces, {tri_count} tris")
    export_glb(os.path.abspath(args.out))

    if args.previews:
        from lib.preview import camera, ground, render, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 1.65)
        # Elevated 3/4 view showing tabletop props, open right zone, velvet stool & mirror bulbs
        cam = camera("above", Vector((-1.1, -2.0, 1.75)), Vector((0.0, 0.0, 0.78)), ortho=1.65)
        render(os.path.join(folder, "above.png"), cam)


if __name__ == "__main__":
    main()
