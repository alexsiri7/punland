"""Small prop-building shapes the object scripts share: turned parts, boxes, tubes and flat plates,
each in a named material on a `Body`, and a rigid placement (a turn about each axis and a move) so
a prop can be built upright in its own frame and then laid where it fell. Points are glTF axes.
"""

import math
from collections.abc import Callable, Sequence

import bmesh
from mathutils import Matrix, Vector

from .build import Body, Point, blender

Place = Callable[[Point], Point]


def placed(turn: Sequence[float] = (0, 0, 0), move: Point = (0, 0, 0), scale: float = 1.0) -> Place:
    """A placement: scale by `scale`, turn by `turn` degrees about x, then y, then z (glTF axes),
    then move."""
    rotation = Matrix.Identity(3)
    for axis, degrees in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), turn, strict=True):
        rotation = Matrix.Rotation(math.radians(degrees), 3, Vector(axis)) @ rotation

    def place(p: Point) -> Point:
        return tuple(rotation @ (scale * Vector(p)) + Vector(move))

    return place


def same(p: Point) -> Point:
    return tuple(p)


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _faces(body: Body, rings: list[list], part: str, closed: bool = True) -> None:
    slot = _slot(body, part)
    bm = body.bm
    for a, b in zip(rings, rings[1:]):
        n = len(a) if len(a) > 1 else len(b)
        for k in range(n if closed else n - 1):
            if len(a) == 1 and len(b) == 1:
                break
            j = (k + 1) % n
            if len(a) == 1:
                verts = (a[0], b[j], b[k])
            elif len(b) == 1:
                verts = (a[k], a[j], b[0])
            else:
                verts = (a[k], a[j], b[j], b[k])
            face = bm.faces.new(verts)
            face.material_index = slot
            face.smooth = False


def lathe(
    body: Body,
    profile: Sequence[tuple[float, float]],
    part: str,
    place: Place = same,
    sides: int = 10,
    centre: Point = (0, 0, 0),
    sweep: tuple[float, float] = (0.0, 1.0),
) -> None:
    """A turned part round the vertical line through `centre`, through the (height, radius)
    `profile` in order; a radius of 0 at either end closes it. Faces point out where the profile
    runs up. `sweep` turns it only from and to those shares of a whole turn (a broken piece)."""
    cx, cy, cz = centre
    whole = sweep == (0.0, 1.0)
    a0, a1 = (2 * math.pi * s for s in sweep)
    angles = [a0 + (a1 - a0) * k / sides for k in range(sides if whole else sides + 1)]
    rings = []
    for y, r in profile:
        if r == 0:
            rings.append([body.bm.verts.new(blender(place((cx, cy + y, cz))))])
            continue
        rings.append(
            [
                body.bm.verts.new(
                    blender(place((cx + r * math.sin(t), cy + y, cz + r * math.cos(t))))
                )
                for t in angles
            ]
        )
    _faces(body, rings, part, closed=whole)


def box(body: Body, low: Point, high: Point, part: str, place: Place = same) -> None:
    """A box between `low` and `high` in the prop's own frame."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    body.hull(
        [place((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], part
    )


def tube(
    body: Body,
    spine: Sequence[Point],
    radius: float | Sequence[float],
    part: str,
    place: Place = same,
    sides: int = 6,
) -> None:
    """A tube along `spine`, one convex segment per pair of points, so it bends at each point."""
    radii = [radius] * len(spine) if isinstance(radius, (int, float)) else list(radius)
    for (a, ra), (b, rb) in zip(zip(spine, radii), zip(spine[1:], radii[1:])):
        axis = (Vector(b) - Vector(a)).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = axis.cross(side)
        points = [
            place(tuple(Vector(p) + r * (math.cos(t) * side + math.sin(t) * up)))
            for p, r in ((a, ra), (b, rb))
            for t in (2 * math.pi * k / sides for k in range(sides))
        ]
        body.hull(points, part)


def plate(
    body: Body,
    outline: Sequence[tuple[float, float]],
    part: str,
    place: Place = same,
    thick: float = 0.0,
    lift: float = 0.0,
) -> None:
    """A flat part over the (x, z) `outline`, which may be concave, lying level at height `lift`
    in the prop's own frame, facing up; `thick` gives it sides and an underside."""
    bm = body.bm
    slot = _slot(body, part)
    top = [bm.verts.new(blender(place((x, lift + thick, z)))) for x, z in outline]
    faces = [bm.faces.new(top)]
    faces[0].normal_update()
    if faces[0].normal.dot(blender(place((0, 1, 0))) - blender(place((0, 0, 0)))) < 0:
        faces[0].normal_flip()
    if thick > 0:
        under = [bm.verts.new(blender(place((x, lift, z)))) for x, z in outline]
        under_face = bm.faces.new(list(reversed(under)))
        under_face.normal_update()
        if under_face.normal.dot(faces[0].normal) > 0:
            under_face.normal_flip()
        faces.append(under_face)
        n = len(outline)
        for k in range(n):
            j = (k + 1) % n
            faces.append(bm.faces.new((under[k], under[j], top[j], top[k])))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
    for face in faces:
        face.material_index = slot
        face.smooth = False


def rest(obj) -> Vector:
    """Moves `obj`'s mesh so it rests on y = 0 with its footprint centred on the origin (the
    contract's origin for an object: the middle of its resting base); gives the move, in
    Blender's axes, for anchors placed before it."""
    mesh = obj.data
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    shift = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs)))
    for v in mesh.vertices:
        v.co += shift
    return shift
