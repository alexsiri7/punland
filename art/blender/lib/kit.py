"""More prop-building shapes for the small carried items and set props (#729), on top of
`lib/props.py`: chamfered blocks, faceted ellipsoids, mitred pipes that bend smoothly (leads,
string, a key's bow), extruded outlines and Bebas Neue lettering laid into the mesh. Points are glTF
axes (+Y up, +Z front) in the prop's own frame, laid by a `Place` from `lib/props.py`.
"""

import math
import os
from collections.abc import Sequence

import bmesh
import bpy
from mathutils import Vector

from .build import Body, Point, blender
from .props import Place, same

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
#: The self-hosted sign face (STYLE.md), as `lib/scene.py` loads it.
SIGN_FONT = "frontend/node_modules/@fontsource/bebas-neue/files/bebas-neue-latin-400-normal.woff2"


def slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def block(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    chamfer: float = 0.004,
    place: Place = same,
) -> None:
    """A box from `low` to `high` with every edge chamfered by `chamfer`, so the toon ramp catches
    a bevel on each edge: the hull of three points round each corner."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    c = min(chamfer, (x1 - x0) * 0.45, (y1 - y0) * 0.45, (z1 - z0) * 0.45)
    points = []
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)):
            for z, sz in ((z0, 1), (z1, -1)):
                points += [(x + sx * c, y, z), (x, y + sy * c, z), (x, y, z + sz * c)]
    body.hull([place(p) for p in points], part)


def ellipsoid(
    body: Body,
    centre: Point,
    radii: Sequence[float],
    part: str,
    place: Place = same,
    segs: int = 8,
    rings: int = 4,
) -> None:
    """A faceted ellipsoid (a convex hull), `segs` round and `rings` from pole to pole."""
    cx, cy, cz = centre
    rx, ry, rz = radii
    points = [(cx, cy - ry, cz), (cx, cy + ry, cz)]
    for i in range(1, rings):
        phi = -math.pi / 2 + math.pi * i / rings
        for k in range(segs):
            t = 2 * math.pi * (k + 0.5 * (i % 2)) / segs
            points.append(
                (cx + rx * math.cos(phi) * math.cos(t), cy + ry * math.sin(phi), cz + rz * math.cos(phi) * math.sin(t))
            )
    body.hull([place(p) for p in points], part)


def pipe(
    body: Body,
    spine: Sequence[Point],
    radius: float | Sequence[float],
    part: str,
    place: Place = same,
    sides: int = 6,
    closed: bool = False,
) -> None:
    """One continuous flat-shaded tube along `spine` with mitred rings (a lead, a string, a ring),
    capped at both ends unless `closed` loops it back on itself."""
    bm = body.bm
    index = slot(body, part)
    radii = [radius] * len(spine) if isinstance(radius, (int, float)) else list(radius)
    points = [blender(place(p)) for p in spine]
    n = len(points)
    rings = []
    previous: Vector | None = None
    for i in range(n):
        if closed:
            t = (points[(i + 1) % n] - points[(i - 1) % n]).normalized()
        elif i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        if previous is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up).normalized()
        else:
            u = previous - t * previous.dot(t)
            if u.length < 1e-6:
                up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                u = t.cross(up)
            u.normalize()
        v = t.cross(u).normalized()
        previous = u
        rings.append(
            [
                bm.verts.new(points[i] + radii[i] * (u * math.cos(a) + v * math.sin(a)))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )
    faces = []
    pairs = list(zip(rings, rings[1:] + ([rings[0]] if closed else [])))
    for a, b in pairs:
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((a[k], a[j], b[j], b[k])))
    if not closed:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for face in faces:
        face.material_index = index
        face.smooth = False


def rounded_rect(hx: float, hy: float, r: float, segs: int = 2) -> list[tuple[float, float]]:
    """A rectangle `2 hx` by `2 hy` with corners rounded by `r`, anticlockwise, as (a, b) pairs."""
    r = min(r, hx * 0.95, hy * 0.95)
    out = []
    for ox, oy, start in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
        for i in range(segs + 1):
            a = math.radians(start + 90 * i / segs)
            out.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return out


def prism(
    body: Body,
    outline: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    place: Place = same,
    bevel: float = 0.0,
) -> None:
    """A convex (x, y) `outline` extruded from depth `z0` to `z1` (facing +Z), its front and back
    faces inset by `bevel` so their edges are chamfered."""
    points = []
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    for x, y in outline:
        points += [(x, y, z0 + bevel), (x, y, z1 - bevel)]
        if bevel:
            d = math.hypot(x - cx, y - cy) or 1.0
            ix, iy = x - (x - cx) / d * bevel, y - (y - cy) / d * bevel
            points += [(ix, iy, z0), (ix, iy, z1)]
    body.hull([place(p) for p in points], part)


def flat(
    body: Body,
    outline: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    place: Place = same,
) -> None:
    """An (x, y) `outline`, which may be concave, extruded from depth `z0` to `z1` (a slab with
    a front facing +Z), as one closed solid."""
    bm = body.bm
    index = slot(body, part)
    back = [bm.verts.new(blender(place((x, y, z0)))) for x, y in outline]
    front = [bm.verts.new(blender(place((x, y, z1)))) for x, y in outline]
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    n = len(outline)
    for k in range(n):
        j = (k + 1) % n
        faces.append(bm.faces.new((back[k], back[j], front[j], front[k])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for face in faces:
        face.material_index = index
        face.smooth = False


def lettering(
    body: Body,
    text: str,
    part: str,
    height: float,
    place: Place = same,
    spacing: float = 1.0,
    depth: float = 0.0,
) -> None:
    """`text` in Bebas Neue, its capitals `height` tall, centred on the origin of `place`'s frame
    and facing +Z there, laid into the mesh as `part` (raised `depth` if given, else a flat face)."""
    path = os.path.join(REPO, SIGN_FONT)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{SIGN_FONT} is missing: run `npm ci` in frontend/ first")
    font = bpy.data.fonts.load(path, check_existing=True)
    curve = bpy.data.curves.new("lettering", "FONT")
    curve.font = font
    curve.body = text
    # Bebas Neue's capitals are 0.7 of its size.
    curve.size = height / 0.7
    curve.space_character = spacing
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = 1
    curve.extrude = depth / 2
    letters = bpy.data.objects.new("lettering", curve)
    bpy.context.scene.collection.objects.link(letters)
    mesh = bpy.data.meshes.new_from_object(letters.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(letters)
    bpy.data.curves.remove(curve)
    bm = body.bm
    index = slot(body, part)
    # The curve's own frame: across +X, up +Y, facing +Z, which are glTF's axes here; an extruded
    # one is centred on z = 0, so lift it to stand on it.
    verts = [bm.verts.new(blender(place((v.co.x, v.co.y, v.co.z + depth / 2)))) for v in mesh.vertices]
    for polygon in mesh.polygons:
        face = bm.faces.new([verts[i] for i in polygon.vertices])
        face.material_index = index
        face.smooth = False
    bpy.data.meshes.remove(mesh)
