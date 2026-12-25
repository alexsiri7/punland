"""Builds scene/alley: the back alley behind The Three Crows, where Act 3 starts.

Indie-dusk Punland back alley (docs/design/STYLE.md, docs/design/MODEL_QUALITY.md):
- Left (`hit_door`): a recessed brick archway with radiating voussoirs, stone keystone and
  quoins opening through a covered passage onto a dusk-lit Punland street with a glowing
  streetlamp, overhead string lights, a neon-lit opposite shopfront, and layered depth-ramp
  city silhouettes (`#2F2D35` -> `#4A4A5E` -> `#6E6A82` -> `#8E879C`) against the dusk sky.
- Left-of-centre: cast-iron drainpipe with rainwater hopper and base weeds, stepped Victorian
  brickwork with stone string-course, a recessed four-panel pub back door (`STAFF ONLY`) with
  stone step, brass kickplate, handle and louvred transom, topped by a caged warm-amber
  bulkhead lamp (`hit_lamp`).
- Centre: stacked, peeling, dog-eared gig posters (`hit_poster`, Bebas Neue lettering) with
  chalk/spray-teal alley tags, over a coopered wooden beer barrel, steel pub keg and slatted
  bottle crate.
- Right: sculpted commercial wheelie bins (`hit_bins`) with tapered ribbed bodies, hinged lids,
  handles and castor wheels, lumpy faceted tied bin bags, flattened delivery boxes and stray
  glass bottles beneath a detailed wrought-iron fire escape (ornate wall brackets, slatted
  grating deck, balustrade, diagonal stair stringers, drop ladder) and a backlit upstairs pub
  window with interior silhouettes.
- Ground: uneven damp cobblestones, granite kerbstone edges, storm drain grate, and organic
  puddles catching cool sky, amber lamp and street-neon reflections.
- Closed set (#232): opposite warehouse/brick alley wall behind `cam_main`, side courtyard
  wings, pitched pub roof with chimneys and overhead utility wires so `scene.png`,
  `overview.png`, and `reverse.png` all hold cleanly with zero void.

    blender -b --factory-startup --python art/blender/alley.py -- \\
        --out frontend/public/models/scenes/alley.glb \\
        [--previews docs/screenshots/blender/alley]
"""

import math
import os
import sys
from collections.abc import Callable, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.preview import SCENE_HEIGHT, SCENE_WIDTH, render
from lib.scene import FRONT, UP, Room, box

# Indie-dusk back-alley palette anchored in docs/design/STYLE.md and harmonized with opening.py
# and high-street.py. Self-lit materials (`bulb`, `window-glow`, `lamp-amber`, `neon`) match
# look.ts GLOW_MATERIALS and lib/preview.py GLOW_MATERIALS.
COLOURS = {
    # Ground: damp cobblestones, granite kerb, narrow flagstone apron & puddles
    "cobble": "#3B3845",
    "cobble-alt": "#4A4655",
    "cobble-light": "#575362",
    "pavement": "#5E5A62",
    "kerb": "#4A464E",
    "paving-joints": "#2A2832",
    "puddle": "#5E7090",
    "puddle-glint": "#D9B06C",
    "puddle-neon": "#C86B92",
    "grate": "#222128",
    # Victorian pub brickwork, weathered masonry, stone trim & roof
    "brick": "#6E4038",
    "brick-warm": "#7E4B40",
    "brick-shade": "#5A332D",
    "brick-dark": "#442624",
    "mortar": "#452A27",
    "stone": "#A89F8E",
    "stone-shade": "#8A8478",
    "plaster": "#8E7F6B",
    "roof-slate": "#3A3C46",
    "roof-ridge": "#4A4A5E",
    "terracotta": "#9C5542",
    "damp-stain": "#3C2E32",
    # Pub side door, upstairs windows & interior silhouettes
    "door": "#2F4A36",
    "door-panel": "#23382A",
    "door-trim": "#3D5E46",
    "door-frame": "#2A1C1A",
    "window-frame": "#C9C0AE",
    "window-glow": "#E8B566",  # self-lit glow
    "window-inner": "#D69E52",
    "curtain": "#7A483E",
    "silhouette": "#5A3824",
    "dark-pane": "#2E3A52",
    # Metals, fire escape & bulkhead lamp
    "iron": "#222129",
    "iron-mid": "#3B3A46",
    "brass": "#C9A86A",
    "brass-bright": "#E3C58A",
    "chrome": "#9896A4",
    "bulb": "#FFE3A0",  # self-lit glow
    "lamp-amber": "#E8B566",  # self-lit glow
    # Bins, bags, kegs, crates & bottles
    "bin": "#36544A",
    "bin-shade": "#294139",
    "bin-lid": "#233630",
    "bin-wheel": "#1C1D22",
    "bin-bag": "#26252F",
    "bin-bag-alt": "#32313E",
    "crate": "#7E5C44",
    "crate-dark": "#5B4130",
    "keg-wood": "#6E4A34",
    "cardboard": "#907659",
    "bottle-green": "#3E6E4E",
    "bottle-amber": "#A66A32",
    "bottle-red": "#9E3E38",
    # Posters, graffiti & alley weeds
    "paper": "#D9CDB4",
    "paper-aged": "#C2B49A",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "poster-violet": "#8A7FA8",
    "poster-gold": "#E3C58A",
    "ink": "#2A1C1A",
    "chalk": "#DDD6C8",
    "leaf": "#3E5E44",
    "stem": "#2F4A36",
    # Distant street & indie-dusk sky gradient stops
    "neon": "#F26B9E",  # self-lit glow
    "dusk": "#2E3A52",
    "dusk-mid": "#4E4F65",
    "haze": "#6E6478",
    "haze-warm": "#9B7772",
    "horizon": "#C98A6C",
    "road": "#2F2D35",
    "road-marking": "#8A8478",
}

#: Fallback room content if alley.json were absent (frontend/src/content/rooms/alley.json wins).
CONTENT = {
    "world": "street",
    "model": "scene/alley",
    "label": "PUNLAND · BACK ALLEY",
    "place": {"verb": "In", "name": "A back alley"},
    "start": {"x": 0.0, "z": -1.2},
    "walkable": [
        {"x": -4.2, "z": -2.6},
        {"x": 4.2, "z": -2.6},
        {"x": 3.2, "z": 0.0},
        {"x": -3.2, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.4, "z": -2.3}},
    ],
}

BACK = -3.4  # Pub back wall face
LEFT, RIGHT = -9.5, 9.5
OPP_Z = 10.4  # Opposite alley wall behind cam_main (cam_main.eye.z ~= 7.905)
GAP0, GAP1 = -4.35, -2.65  # Alleyway arch mouth out to the street
ARCH_SPRING_Y = 2.26
ARCH_RISE = 0.72  # Crown at y = 2.98
PUB_TOP = 6.2


# -------------------------------------------------------------------------------------------------
# Sculpting primitives writing directly into lib.build.Body's bmesh (clean normals, bevels, lofts)
# -------------------------------------------------------------------------------------------------


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint_faces(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    *,
    smooth: bool = False,
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    slot = _ensure_slot(body, part)
    for f in faces:
        f.material_index = slot
        f.smooth = smooth
    if recalc and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def _rot_point(p: Point, angles_deg: tuple[float, float, float], pivot: Point) -> Point:
    rx, ry, rz = (math.radians(a) for a in angles_deg)
    m = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
    v = Vector(p) - Vector(pivot)
    return tuple(m @ v + Vector(pivot))


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = False,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed tube through equal-length rings of 3D points (glTF axes)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass
    if cap_start:
        if pole_start is not None:
            pv = bm.verts.new(blender(pole_start))
            r0 = v_rings[0]
            for i in range(n):
                j = (i + 1) % n
                try:
                    faces.append(bm.faces.new((pv, r0[j], r0[i])))
                except ValueError:
                    pass
        else:
            try:
                faces.append(bm.faces.new(list(reversed(v_rings[0]))))
            except ValueError:
                pass
    if cap_end:
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            rn = v_rings[-1]
            for i in range(n):
                j = (i + 1) % n
                try:
                    faces.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass
        else:
            try:
                faces.append(bm.faces.new(v_rings[-1]))
            except ValueError:
                pass
    return _paint_faces(body, faces, part, smooth=smooth, recalc=True)


def add_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> list[bmesh.types.BMFace]:
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    pts = [
        (x, y, z)
        for x in (x0, x1)
        for y in (y0, y1)
        for z in (z0, z1)
    ]
    if any(abs(a) > 1e-6 for a in rot_deg):
        piv = pivot if pivot is not None else ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        pts = [_rot_point(p, rot_deg, piv) for p in pts]
    return body.hull(pts, part)


def add_chamfer_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    bevel: float = 0.012,
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Lean 4-corner bevelled block (~28 tris): catches crisp upper-left toon highlights."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    bx = min(bevel, (x1 - x0) * 0.32)
    by = min(bevel, (y1 - y0) * 0.32)
    bz = min(bevel, (z1 - z0) * 0.32)
    if bx <= 1e-5 or by <= 1e-5 or bz <= 1e-5:
        return add_box(body, low, high, part, rot_deg=rot_deg, pivot=pivot)
    rings = [
        [(x0 + bx, y0 + by, z0), (x1 - bx, y0 + by, z0), (x1 - bx, y1 - by, z0), (x0 + bx, y1 - by, z0)],
        [(x0, y0, z0 + bz), (x1, y0, z0 + bz), (x1, y1, z0 + bz), (x0, y1, z0 + bz)],
        [(x0, y0, z1 - bz), (x1, y0, z1 - bz), (x1, y1, z1 - bz), (x0, y1, z1 - bz)],
        [(x0 + bx, y0 + by, z1), (x1 - bx, y0 + by, z1), (x1 - bx, y1 - by, z1), (x0 + bx, y1 - by, z1)],
    ]
    if any(abs(a) > 1e-6 for a in rot_deg):
        piv = pivot if pivot is not None else ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        rings = [[_rot_point(p, rot_deg, piv) for p in r] for r in rings]
    return add_loft(body, rings, part, cap_start=True, cap_end=True, smooth=False)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radius: float | Sequence[float],
    part: str,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a continuous faceted pipe/rod along a 3D spine."""
    radii = [radius] * len(spine) if isinstance(radius, (int, float)) else list(radius)
    rings: list[list[Point]] = []
    n_pts = len(spine)
    prev_side = None
    for idx, (pt, rad) in enumerate(zip(spine, radii, strict=True)):
        p = Vector(pt)
        if idx == 0:
            tangent = (Vector(spine[1]) - p).normalized()
        elif idx == n_pts - 1:
            tangent = (p - Vector(spine[idx - 1])).normalized()
        else:
            t1 = (p - Vector(spine[idx - 1])).normalized()
            t2 = (Vector(spine[idx + 1]) - p).normalized()
            tangent = (t1 + t2).normalized() if (t1 + t2).length > 1e-5 else t1
        if prev_side is None:
            ref = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((1, 0, 0))
            side = tangent.cross(ref).normalized()
        else:
            side = (prev_side - tangent * prev_side.dot(tangent))
            if side.length < 1e-5:
                ref = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((1, 0, 0))
                side = tangent.cross(ref).normalized()
            else:
                side.normalize()
        up = tangent.cross(side).normalized()
        prev_side = side
        ring = []
        for k in range(sides):
            ang = 2.0 * math.pi * k / sides
            offset = rad * (math.cos(ang) * side + math.sin(ang) * up)
            ring.append(tuple(p + offset))
        rings.append(ring)
    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=False)


def add_lathe(
    body: Body,
    centre: Point,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 10,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> list[bmesh.types.BMFace]:
    """Turned solid around vertical Y axis at `centre`; profile is sequence of (dy, radius)."""
    cx, cy, cz = centre
    rings: list[list[Point]] = []
    pole_start: Point | None = None
    pole_end: Point | None = None
    pts = list(profile)
    if pts[0][1] <= 1e-5:
        pole_start = (cx, cy + pts[0][0], cz)
        pts = pts[1:]
    if pts[-1][1] <= 1e-5:
        pole_end = (cx, cy + pts[-1][0], cz)
        pts = pts[:-1]
    for dy, rad in pts:
        r = []
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            r.append((cx + rad * math.cos(a), cy + dy, cz + rad * math.sin(a)))
        rings.append(r)
    if any(abs(a) > 1e-6 for a in rot_deg):
        rings = [[_rot_point(p, rot_deg, centre) for p in r] for r in rings]
        if pole_start is not None:
            pole_start = _rot_point(pole_start, rot_deg, centre)
        if pole_end is not None:
            pole_end = _rot_point(pole_end, rot_deg, centre)
    return add_loft(
        body,
        rings,
        part,
        cap_start=True,
        cap_end=True,
        smooth=False,
        pole_start=pole_start,
        pole_end=pole_end,
    )


def add_polygon_slab(
    body: Body,
    outline_xz: Sequence[tuple[float, float]],
    y0: float,
    y1: float,
    part: str,
) -> list[bmesh.types.BMFace]:
    """Extrudes a 2D (x, z) polygon from y0 to y1 (useful for puddles, grates, angled steps)."""
    bm = body.bm
    bot = [bm.verts.new(blender((x, y0, z))) for x, z in outline_xz]
    top = [bm.verts.new(blender((x, y1, z))) for x, z in outline_xz]
    faces: list[bmesh.types.BMFace] = []
    n = len(outline_xz)
    try:
        f_top = bm.faces.new(top)
        f_top.normal_update()
        if f_top.normal.dot(blender(UP)) < 0:
            f_top.normal_flip()
        faces.append(f_top)
    except ValueError:
        pass
    if y1 - y0 > 0.005:
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
            except ValueError:
                pass
    return _paint_faces(body, faces, part, smooth=False, recalc=y1 - y0 > 0.005)


def add_quad_extrude_z(
    body: Body,
    poly_xy: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
) -> list[bmesh.types.BMFace]:
    """Extrudes a convex or concave 2D (x, y) polygon along Z from z0 to z1."""
    bm = body.bm
    back = [bm.verts.new(blender((x, y, z0))) for x, y in poly_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in poly_xy]
    faces: list[bmesh.types.BMFace] = []
    n = len(poly_xy)
    try:
        faces.append(bm.faces.new(front))
        faces.append(bm.faces.new(list(reversed(back))))
    except ValueError:
        pass
    for i in range(n):
        j = (i + 1) % n
        try:
            faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
        except ValueError:
            pass
    return _paint_faces(body, faces, part, smooth=False, recalc=True)


# -------------------------------------------------------------------------------------------------
# Scene Builders
# -------------------------------------------------------------------------------------------------


def build_ground(room: Room, body: Body) -> None:
    """Walkable floor, extended alley cobbles, raised kerbstone apron, storm drain & puddles."""
    # Asset contract `floor`: flat at y = 0, front edge at FRONT (0.015), holding walkable area.
    room.floor([(LEFT, BACK), (RIGHT, BACK), (RIGHT, FRONT), (LEFT, FRONT)], "cobble")

    # Extend alley ground seamlessly forward to the opposite alley wall (for reverse.png / overview)
    # and backward through the covered passage out to the street.
    body.plate(
        [(LEFT, 0.0, FRONT), (RIGHT, 0.0, FRONT), (RIGHT, 0.0, OPP_Z + 0.5), (LEFT, 0.0, OPP_Z + 0.5)],
        "cobble",
        UP,
    )
    body.plate(
        [(GAP0 - 0.5, 0.0, BACK - 5.2), (GAP1 + 0.5, 0.0, BACK - 5.2), (GAP1 + 0.5, 0.0, BACK + 0.05), (GAP0 - 0.5, 0.0, BACK + 0.05)],
        "cobble",
        UP,
    )

    # Shallow drainage gutter channel running parallel to the pub wall kerb
    body.plate(
        [(LEFT, 0.002, BACK + 0.34), (GAP0 - 0.05, 0.002, BACK + 0.34), (GAP0 - 0.05, 0.002, BACK + 0.54), (LEFT, 0.002, BACK + 0.54)],
        "paving-joints",
        UP,
    )
    body.plate(
        [(GAP1 + 0.05, 0.002, BACK + 0.34), (RIGHT, 0.002, BACK + 0.34), (RIGHT, 0.002, BACK + 0.54), (GAP1 + 0.05, 0.002, BACK + 0.54)],
        "paving-joints",
        UP,
    )

    # Raised narrow flagstone walkway apron & chamfered granite kerbstones along the pub wall
    # Kept tucked at z = BACK .. BACK + 0.36 (-3.40 .. -3.04), well clear of the walkable back edge (-2.6)
    for x0, x1 in ((LEFT, GAP0 - 0.04), (GAP1 + 0.04, RIGHT)):
        add_box(body, (x0, 0.0, BACK - 0.02), (x1, 0.075, BACK + 0.28), "pavement")
        # Individual chamfered granite kerbstone blocks along the apron edge
        kx = x0
        while kx < x1 - 0.02:
            kw = min(0.68, x1 - kx)
            add_chamfer_box(
                body,
                (kx + 0.012, 0.0, BACK + 0.25),
                (kx + kw - 0.012, 0.088, BACK + 0.38),
                "kerb",
                bevel=0.014,
            )
            kx += 0.68
        # Flagstone joints on the apron top
        jx = x0 + 0.72
        while jx < x1 - 0.2:
            body.plate(
                [(jx, 0.077, BACK), (jx + 0.016, 0.077, BACK), (jx + 0.016, 0.077, BACK + 0.25), (jx, 0.077, BACK + 0.25)],
                "paving-joints",
                UP,
            )
            jx += 0.85

    # Kerbstone returns running INTO the alley mouth on both sides of the short archway passage
    for sx in (GAP0, GAP1 - 0.14):
        for kz in range(2):
            z_a = BACK - kz * 0.75
            z_b = z_a - 0.72
            add_chamfer_box(body, (sx, 0.0, z_b), (sx + 0.14, 0.085, z_a), "kerb", bevel=0.012)

    # Opposite wall kerbstone edge (visible in reverse.png & overview.png)
    add_box(body, (LEFT, 0.0, OPP_Z - 0.55), (RIGHT, 0.085, OPP_Z + 0.1), "pavement")
    kx = LEFT
    while kx < RIGHT - 0.02:
        kw = min(0.85, RIGHT - kx)
        add_chamfer_box(body, (kx + 0.015, 0.0, OPP_Z - 0.68), (kx + kw - 0.015, 0.095, OPP_Z - 0.54), "kerb", bevel=0.014)
        kx += 0.85

    # Cast-iron storm drain grate in the gutter right under the drainpipe (x = -2.28, z = -2.92)
    gx, gz = -2.28, BACK + 0.46
    add_box(body, (gx - 0.24, 0.0, gz - 0.16), (gx + 0.24, 0.014, gz + 0.16), "grate")
    for s in range(-3, 4):
        add_box(body, (gx + s * 0.058 - 0.014, 0.014, gz - 0.13), (gx + s * 0.058 + 0.014, 0.022, gz + 0.13), "iron-mid")

    # Uneven damp cobblestones: staggered rows of slightly proud worn setts in hero zone + passage
    # Kept very low (0.004 - 0.013 m) so character feet always look cleanly planted.
    row = 0
    z = BACK + 0.58
    while z < 2.2:
        row_step = 0.24
        x_start = -5.6 if z < 0.8 else -5.0
        x_end = 5.6 if z < 0.8 else 5.0
        x = x_start + (row % 2) * 0.19
        col = 0
        while x < x_end:
            hsh = (col * 37 + row * 17) % 13
            if hsh in (0, 2, 5, 7, 10):
                cw = 0.26 + (hsh % 3) * 0.045
                cd = 0.17 + ((hsh + row) % 2) * 0.025
                ch = 0.006 + (hsh % 3) * 0.0025
                mat = "cobble-light" if hsh in (0, 7) else "cobble-alt"
                # Subtle organic tilt/height by placing a lean 5-face raised sett
                add_box(body, (x, 0.0, z), (x + cw, ch, z + cd), mat)
            x += 0.38 + (hsh % 2) * 0.04
            col += 1
        z += row_step
        row += 1

    # Sparse distant cobble patches toward the opposite wall (for reverse.png)
    z = 2.6
    row = 0
    while z < OPP_Z - 0.85:
        x = -6.0 + (row % 2) * 0.35
        col = 0
        while x < 6.0:
            if (col * 11 + row * 7) % 4 == 0:
                add_box(body, (x, 0.0, z), (x + 0.42, 0.008, z + 0.22), "cobble-alt")
            x += 0.72
            col += 1
        z += 0.48
        row += 1

    # Passage cobble accents leading out to the street
    z = BACK - 4.4
    row = 0
    while z < BACK + 0.45:
        x = GAP0 + 0.18 + (row % 2) * 0.16
        while x < GAP1 - 0.28:
            if (int(x * 7) + row * 5) % 2 == 0:
                add_box(body, (x, 0.0, z), (x + 0.24, 0.008, z + 0.16), "cobble-alt")
            x += 0.34
        z += 0.26
        row += 1

    # Irregular organic puddles with sleek painterly horizontal reflection streaks!
    def add_puddle(cx: float, cz: float, rx: float, rz: float, seed: int, glint: str | None = None) -> None:
        pts: list[tuple[float, float]] = []
        rim_pts: list[tuple[float, float]] = []
        n = 14
        for i in range(n):
            a = 2.0 * math.pi * i / n
            wobble = 1.0 + 0.17 * math.sin(a * 3.0 + seed) + 0.09 * math.cos(a * 2.0 - seed)
            px = cx + rx * wobble * math.cos(a)
            pz = cz + rz * wobble * math.sin(a)
            pts.append((px, pz))
            rim_pts.append((cx + rx * 1.07 * wobble * math.cos(a), cz + rz * 1.08 * wobble * math.sin(a)))
        # Clean organic puddle polygon with sleek broken horizontal light-reflection streaks
        body.plate([(x, 0.015, z) for x, z in pts], "puddle", UP)
        if glint is not None:
            for gy, gw, gd, gox in (
                (-0.24, 0.62, 0.11, -0.04),
                (0.03, 0.48, 0.10, 0.07),
                (0.28, 0.30, 0.08, -0.03),
            ):
                sx0 = cx + gox * rx - gw * rx * 0.5
                sx1 = cx + gox * rx + gw * rx * 0.5
                sz0 = cz + gy * rz - gd * rz * 0.5
                sz1 = cz + gy * rz + gd * rz * 0.5
                body.plate(
                    [(sx0, 0.017, sz0), (sx1, 0.017, sz0), (sx1 - 0.04, 0.017, sz1), (sx0 + 0.04, 0.017, sz1)],
                    glint,
                    UP,
                )

    # Hero puddle beneath the bulkhead lamp (catches warm amber reflection streaks)
    add_puddle(-1.18, -1.55, 0.86, 0.32, 1, glint="puddle-glint")
    # Alley-mouth puddle catching distant pink neon ripples
    add_puddle(-3.38, -1.85, 0.62, 0.26, 3, glint="puddle-neon")
    # Mid-right foreground puddle catching cool sky
    add_puddle(1.58, -0.78, 0.70, 0.25, 5, glint=None)
    # Near-bins damp puddle
    add_puddle(3.32, -1.95, 0.54, 0.20, 7, glint=None)


def build_pub_wall_and_windows(room: Room, body: Body) -> None:
    """Stepped Victorian pub brickwork, stone quoins, string-course, drainpipe, windows & roof."""
    # Main pub wall behind the alley, split around the alleyway passage [GAP0, GAP1]
    # Left neighboring brick wing: LEFT .. GAP0
    # Main Three Crows rear facade: GAP1 .. RIGHT
    wall_depth = 4.6  # solid building depth for overview.png

    # Left building wing (behind the left side of the alley arch — shallow 1.45m archway buttress
    # opening cleanly onto the dusk Punland street beyond!)
    arch_depth = 1.45
    add_box(body, (LEFT, 0.0, BACK - arch_depth), (GAP0, PUB_TOP + 0.6, BACK), "brick-shade")
    # Stone parapet coping on left wing
    add_chamfer_box(body, (LEFT - 0.05, PUB_TOP + 0.58, BACK - arch_depth - 0.05), (GAP0 + 0.06, PUB_TOP + 0.78, BACK + 0.10), "stone", bevel=0.02)

    # Spandrel wall above the alleyway arch [GAP0, GAP1], y = ARCH_SPRING_Y + ARCH_RISE .. PUB_TOP + 0.3
    # Built as arch spandrel strips curving snugly over the semicircular/segmental arch opening!
    arch_cx = (GAP0 + GAP1) / 2.0
    arch_rx = (GAP1 - GAP0) / 2.0
    n_seg = 12
    for i in range(n_seg):
        t0 = math.pi * i / n_seg
        t1 = math.pi * (i + 1) / n_seg
        x0 = arch_cx - arch_rx * math.cos(t0)
        y0 = ARCH_SPRING_Y + ARCH_RISE * math.sin(t0)
        x1 = arch_cx - arch_rx * math.cos(t1)
        y1 = ARCH_SPRING_Y + ARCH_RISE * math.sin(t1)
        poly = [(x0, y0), (x1, y1), (x1, PUB_TOP + 0.3), (x0, PUB_TOP + 0.3)]
        add_quad_extrude_z(body, poly, BACK - arch_depth, BACK, "brick")

    # Main pub rear wall: GAP1 .. RIGHT
    # Damp lower plinth brick band (y = 0..0.48), main Victorian brick (y = 0.48..3.52),
    # upper pub wall (y = 3.52..PUB_TOP)
    add_box(body, (GAP1, 0.0, BACK - wall_depth), (RIGHT, 0.48, BACK), "brick-dark")
    add_box(body, (GAP1, 0.48, BACK - wall_depth), (RIGHT, PUB_TOP, BACK), "brick")
    # Recessed door & upstairs window openings are framed with proud reveals & dark backing.

    # Subtle weathered damp patch near drainpipe & bins
    add_box(body, (-2.52, 0.07, BACK), (-2.02, 0.92, BACK + 0.008), "damp-stain")
    add_box(body, (2.00, 0.07, BACK), (4.25, 0.62, BACK + 0.008), "damp-stain")

    # Recessed horizontal mortar shadow lines across the visible brick face
    y = 0.24
    while y < 3.44:
        for x0, x1 in ((LEFT + 1.0, GAP0 - 0.22), (GAP1 + 0.22, RIGHT - 1.0)):
            add_box(body, (x0, y, BACK), (x1, y + 0.015, BACK + 0.006), "mortar")
        y += 0.22

    # Selective relief brickwork courses (chamfered/stepped bricks catching crisp dusk shadows!)
    row = 0
    y = 0.52
    while y < 3.36:
        for x0, x1 in ((-5.4, GAP0 - 0.25), (GAP1 + 0.26, 5.8)):
            x = x0 + (row % 2) * 0.24
            col = 0
            while x < x1 - 0.36:
                # Skip directly behind the door, posters, Banksy mural, and window opening
                in_door = -1.78 < x < -0.35 and y < 2.68
                in_poster = -0.34 < x < 0.94 and 1.02 < y < 2.68
                in_mural = 0.84 < x < 2.44 and 0.82 < y < 2.48
                in_win = 2.95 < x < 4.30 and 2.52 < y < 3.72
                hsh = (col * 29 + row * 13) % 11
                if not (in_door or in_poster or in_mural or in_win) and hsh in (0, 3, 7):
                    mat = "brick-warm" if hsh == 0 else ("brick-shade" if hsh == 3 else "brick-dark")
                    out = 0.014 if hsh == 0 else 0.011
                    add_box(body, (x, y, BACK), (x + 0.32, y + 0.145, BACK + out), mat)
                x += 0.42
                col += 1
        y += 0.22
        row += 1

    # Stepped Victorian stone string-course & corbel cornice band at y = 3.48..3.64
    # Runs across the whole pub facade (breaks cleanly above the arch)
    for x0, x1 in ((LEFT, GAP0), (GAP1, RIGHT)):
        add_chamfer_box(body, (x0, 3.46, BACK - 0.02), (x1, 3.55, BACK + 0.09), "stone-shade", bevel=0.014)
        add_chamfer_box(body, (x0, 3.54, BACK - 0.02), (x1, 3.65, BACK + 0.14), "stone", bevel=0.016)
    # Matching stone lintel band over the alley arch spandrel at y = 3.46..3.65
    add_chamfer_box(body, (GAP0, 3.46, BACK - 0.02), (GAP1, 3.65, BACK + 0.12), "stone", bevel=0.016)

    # Upper cornice & pitched Victorian slate roof with brick chimneys (seen in overview.png)
    add_chamfer_box(body, (GAP1 - 0.05, PUB_TOP - 0.14, BACK - wall_depth - 0.05), (RIGHT + 0.05, PUB_TOP + 0.06, BACK + 0.18), "stone", bevel=0.02)
    add_chamfer_box(body, (GAP1 - 0.05, PUB_TOP + 0.05, BACK - wall_depth - 0.05), (RIGHT + 0.05, PUB_TOP + 0.22, BACK + 0.24), "stone-shade", bevel=0.02)
    # Pitched slate roof prism over the pub
    ridge_z = BACK - wall_depth / 2.0
    ridge_y = PUB_TOP + 1.55
    roof_pts = [
        (GAP1 + 0.05, PUB_TOP + 0.20, BACK + 0.08),
        (RIGHT - 0.05, PUB_TOP + 0.20, BACK + 0.08),
        (GAP1 + 0.05, PUB_TOP + 0.20, BACK - wall_depth - 0.08),
        (RIGHT - 0.05, PUB_TOP + 0.20, BACK - wall_depth - 0.08),
        (GAP1 + 0.05, ridge_y, ridge_z),
        (RIGHT - 0.05, ridge_y, ridge_z),
    ]
    body.hull(roof_pts, "roof-slate")
    add_box(body, (GAP1 + 0.05, ridge_y - 0.04, ridge_z - 0.08), (RIGHT - 0.05, ridge_y + 0.09, ridge_z + 0.08), "roof-ridge")
    # Brick chimney stacks with terracotta pots
    for ch_x in (-1.2, 4.4):
        add_box(body, (ch_x - 0.48, PUB_TOP + 0.2, ridge_z - 0.36), (ch_x + 0.48, ridge_y + 0.95, ridge_z + 0.36), "brick-shade")
        add_chamfer_box(body, (ch_x - 0.54, ridge_y + 0.92, ridge_z - 0.42), (ch_x + 0.54, ridge_y + 1.08, ridge_z + 0.42), "stone", bevel=0.02)
        for pot_dx in (-0.24, 0.0, 0.24):
            add_lathe(
                body,
                (ch_x + pot_dx, ridge_y + 1.08, ridge_z),
                [(0.0, 0.085), (0.28, 0.068), (0.34, 0.082), (0.38, 0.062), (0.38, 0.0)],
                "terracotta",
                sides=8,
            )

    # Dressed stone quoins at the alley corners (x = GAP0 left side, x = GAP1 right side, and right edge x = 5.45)
    for q_idx in range(14):
        qy0 = 0.08 + q_idx * 0.24
        qy1 = qy0 + 0.21
        if qy1 > 3.44:
            break
        long_w = 0.34 if q_idx % 2 == 0 else 0.21
        mat = "stone" if q_idx % 2 == 0 else "stone-shade"
        # Left edge of alley mouth
        if qy1 < ARCH_SPRING_Y + 0.15:
            add_chamfer_box(body, (GAP0 - long_w, qy0, BACK - 0.06), (GAP0 + 0.02, qy1, BACK + 0.045), mat, bevel=0.012)
            # Right edge of alley mouth
            add_chamfer_box(body, (GAP1 - 0.02, qy0, BACK - 0.06), (GAP1 + long_w, qy1, BACK + 0.045), mat, bevel=0.012)
        # Pub corner pilaster quoins at x = 5.35 (right edge of camera view)
        add_chamfer_box(body, (5.25 - (0.14 if q_idx % 2 == 0 else 0.0), qy0, BACK), (5.60, qy1, BACK + 0.048), mat, bevel=0.012)

    # Vertical cast-iron drainpipe + decorative rainwater hopper + wall brackets at x = -2.28
    dp_x = -2.28
    dp_z = BACK + 0.085
    # Swan-neck shoe at bottom directing water into the gutter storm grate
    add_tube(
        body,
        [(dp_x, 0.10, dp_z + 0.12), (dp_x, 0.20, dp_z + 0.03), (dp_x, 0.34, dp_z), (dp_x, 3.24, dp_z)],
        0.048,
        "iron",
        sides=8,
    )
    # Upper pipe continuing above the hopper to the pub eaves
    add_tube(body, [(dp_x, 3.55, dp_z), (dp_x, PUB_TOP + 0.05, dp_z)], 0.045, "iron", sides=8)
    # Flared Victorian cast-iron rainwater hopper head at y = 3.20..3.54
    add_loft(
        body,
        [
            [(dp_x - 0.06, 3.20, dp_z - 0.06), (dp_x + 0.06, 3.20, dp_z - 0.06), (dp_x + 0.06, 3.20, dp_z + 0.06), (dp_x - 0.06, 3.20, dp_z + 0.06)],
            [(dp_x - 0.13, 3.38, dp_z - 0.08), (dp_x + 0.13, 3.38, dp_z - 0.08), (dp_x + 0.13, 3.38, dp_z + 0.11), (dp_x - 0.13, 3.38, dp_z + 0.11)],
            [(dp_x - 0.16, 3.50, dp_z - 0.08), (dp_x + 0.16, 3.50, dp_z - 0.08), (dp_x + 0.16, 3.50, dp_z + 0.14), (dp_x - 0.16, 3.50, dp_z + 0.14)],
            [(dp_x - 0.14, 3.54, dp_z - 0.08), (dp_x + 0.14, 3.54, dp_z - 0.08), (dp_x + 0.14, 3.54, dp_z + 0.12), (dp_x - 0.14, 3.54, dp_z + 0.12)],
        ],
        "iron-mid",
    )
    # Pipe collar brackets anchored into brickwork
    for by in (0.65, 1.45, 2.25, 3.00, 4.30, 5.40):
        add_chamfer_box(body, (dp_x - 0.075, by - 0.024, BACK), (dp_x + 0.075, by + 0.024, dp_z + 0.062), "iron-mid", bevel=0.006)
        # Wall ear lugs
        add_box(body, (dp_x - 0.11, by - 0.018, BACK), (dp_x + 0.11, by + 0.018, BACK + 0.022), "iron")

    # Small tuft of alley weeds / ivy creeping out at the damp drainpipe base & kerb crack
    weed_spots = [
        (-2.12, 0.075, BACK + 0.14),
        (-2.42, 0.075, BACK + 0.18),
        (1.88, 0.075, BACK + 0.22),
    ]
    for wx, wy, wz in weed_spots:
        for k in range(5):
            ang = (k - 2) * 26.0
            h = 0.14 + (k % 3) * 0.06
            add_box(
                body,
                (wx - 0.018, wy, wz - 0.01),
                (wx + 0.018, wy + h, wz + 0.015),
                "leaf" if k % 2 == 0 else "stem",
                rot_deg=(12.0 + (k % 2) * 8.0, 0.0, ang),
                pivot=(wx, wy, wz),
            )

    # ---------------------------------------------------------------------------------------------
    # Recessed Victorian `STAFF ONLY` pub back door (x = -1.68 .. -0.42, y = 0.0 .. 2.52)
    # ---------------------------------------------------------------------------------------------
    dx0, dx1 = -1.66, -0.44
    dcx = (dx0 + dx1) / 2.0
    # Worn chamfered stone doorstep protruding onto the apron
    add_chamfer_box(body, (dx0 - 0.14, 0.0, BACK - 0.02), (dx1 + 0.14, 0.115, BACK + 0.26), "stone", bevel=0.016)
    add_chamfer_box(body, (dx0 - 0.08, 0.0, BACK + 0.24), (dx1 + 0.08, 0.065, BACK + 0.34), "stone-shade", bevel=0.012)
    # Heavy stone lintel with chamfered drip moulding over the door
    add_chamfer_box(body, (dx0 - 0.18, 2.50, BACK - 0.02), (dx1 + 0.18, 2.69, BACK + 0.13), "stone", bevel=0.018)
    add_chamfer_box(body, (dx0 - 0.12, 2.45, BACK - 0.02), (dx1 + 0.12, 2.52, BACK + 0.095), "stone-shade", bevel=0.012)
    # Outer dark timber frame surround (jambs + head + transom rail)
    frame_z = BACK + 0.095
    add_chamfer_box(body, (dx0 - 0.09, 0.11, BACK), (dx0 + 0.02, 2.48, frame_z), "door-frame", bevel=0.012)
    add_chamfer_box(body, (dx1 - 0.02, 0.11, BACK), (dx1 + 0.09, 2.48, frame_z), "door-frame", bevel=0.012)
    add_chamfer_box(body, (dx0 - 0.09, 2.40, BACK), (dx1 + 0.09, 2.48, frame_z), "door-frame", bevel=0.012)
    add_chamfer_box(body, (dx0 + 0.01, 2.13, BACK + 0.02), (dx1 - 0.01, 2.20, frame_z - 0.01), "door-frame", bevel=0.008)

    # Transom / louvred fanlight vent above door leaf (y = 2.20..2.40) with warm interior pub light
    add_box(body, (dx0 + 0.02, 2.20, BACK + 0.015), (dx1 - 0.02, 2.40, BACK + 0.032), "window-glow")
    for ly in (2.24, 2.29, 2.34):
        add_box(
            body,
            (dx0 + 0.03, ly, BACK + 0.032),
            (dx1 - 0.03, ly + 0.022, BACK + 0.072),
            "door-frame",
            rot_deg=(28.0, 0.0, 0.0),
        )

    # Main four-panel Victorian green pub door leaf (recessed slightly inside the frame)
    leaf_z = BACK + 0.058
    add_box(body, (dx0 + 0.02, 0.115, BACK + 0.01), (dx1 - 0.02, 2.13, leaf_z), "door")
    # Recessed four-panel mouldings (2 upper panels, 2 lower panels) with bevelled trim frames
    panel_cols = ((dx0 + 0.13, dcx - 0.04), (dcx + 0.04, dx1 - 0.13))
    panel_rows = ((0.39, 1.00), (1.16, 1.78))
    for px0, px1 in panel_cols:
        for py0, py1 in panel_rows:
            # Outer raised trim bead
            add_chamfer_box(body, (px0 - 0.024, py0 - 0.024, leaf_z - 0.005), (px1 + 0.024, py1 + 0.024, leaf_z + 0.018), "door-trim", bevel=0.008)
            # Inner darker recessed panel face
            add_chamfer_box(body, (px0 + 0.012, py0 + 0.012, leaf_z + 0.008), (px1 - 0.012, py1 - 0.012, leaf_z + 0.022), "door-panel", bevel=0.006)

    # Scuffed brass kickplate along bottom of door + corner rivets
    add_chamfer_box(body, (dx0 + 0.045, 0.125, leaf_z), (dx1 - 0.045, 0.33, leaf_z + 0.014), "brass", bevel=0.004)
    for rx in (dx0 + 0.08, dcx, dx1 - 0.08):
        for ry in (0.155, 0.30):
            add_box(body, (rx - 0.008, ry - 0.008, leaf_z + 0.012), (rx + 0.008, ry + 0.008, leaf_z + 0.020), "brass-bright")

    # Heavy black wrought-iron strap hinges on left side
    for hy in (0.48, 1.88):
        add_chamfer_box(body, (dx0 + 0.015, hy - 0.028, leaf_z), (dx0 + 0.24, hy + 0.028, leaf_z + 0.018), "iron", bevel=0.005)
        add_tube(body, [(dx0 + 0.025, hy - 0.055, leaf_z + 0.016), (dx0 + 0.025, hy + 0.055, leaf_z + 0.016)], 0.016, "iron-mid", sides=6)

    # Brass door backplate, keyhole & curved lever handle on the right
    hx = dx1 - 0.12
    hy = 1.06
    add_chamfer_box(body, (hx - 0.032, hy - 0.11, leaf_z), (hx + 0.032, hy + 0.11, leaf_z + 0.016), "brass", bevel=0.005)
    add_box(body, (hx - 0.008, hy - 0.075, leaf_z + 0.015), (hx + 0.008, hy - 0.045, leaf_z + 0.021), "ink")
    add_tube(
        body,
        [(hx, hy + 0.02, leaf_z + 0.014), (hx, hy + 0.02, leaf_z + 0.075), (hx - 0.11, hy + 0.015, leaf_z + 0.078)],
        [0.014, 0.015, 0.011],
        "brass-bright",
        sides=8,
    )

    # Framed enamel/brass `STAFF ONLY` door plaque at y = 1.86..2.06
    add_chamfer_box(body, (dcx - 0.36, 1.85, leaf_z), (dcx + 0.36, 2.05, leaf_z + 0.018), "brass-bright", bevel=0.006)
    add_box(body, (dcx - 0.335, 1.872, leaf_z + 0.014), (dcx + 0.335, 2.028, leaf_z + 0.024), "ink")
    room.sign("staff-door", "STAFF ONLY", "paper", 0.105, (dcx, 1.95, leaf_z + 0.028), spacing=1.18)

    # ---------------------------------------------------------------------------------------------
    # Backlit warm pub window above the fire escape (x = 3.05 .. 4.20, y = 2.60 .. 3.68)
    # Positioned so it sits cleanly inside cam_main's frame behind the fire-escape balustrade!
    # ---------------------------------------------------------------------------------------------
    def build_pub_window(wx0: float, wx1: float, wy0: float, wy1: float, lit: bool = True, silhouettes: bool = False) -> None:
        wcx = (wx0 + wx1) / 2.0
        wcy = (wy0 + wy1) / 2.0
        # Projecting chamfered stone sill + paired stone corbels underneath
        add_chamfer_box(body, (wx0 - 0.11, wy0 - 0.09, BACK - 0.02), (wx1 + 0.11, wy0 + 0.01, BACK + 0.15), "stone", bevel=0.015)
        for cx in (wx0 + 0.05, wx1 - 0.05):
            add_chamfer_box(body, (cx - 0.055, wy0 - 0.21, BACK), (cx + 0.055, wy0 - 0.08, BACK + 0.11), "stone-shade", bevel=0.012)
        # Stepped stone lintel above
        add_chamfer_box(body, (wx0 - 0.12, wy1 - 0.01, BACK - 0.02), (wx1 + 0.12, wy1 + 0.16, BACK + 0.12), "stone", bevel=0.016)
        # Outer dark timber reveal surround (4 perimeter bars so glass glows unobstructed!)
        for bx0, bx1, by0, by1 in (
            (wx0 - 0.04, wx0 + 0.02, wy0, wy1),
            (wx1 - 0.02, wx1 + 0.04, wy0, wy1),
            (wx0 - 0.04, wx1 + 0.04, wy0, wy0 + 0.03),
            (wx0 - 0.04, wx1 + 0.04, wy1 - 0.03, wy1),
        ):
            add_box(body, (bx0, by0, BACK), (bx1, by1, BACK + 0.068), "door-frame")
        # Glass pane proud of brick face (glowing warm pub amber or cool dusk dark pane!)
        add_box(body, (wx0 + 0.02, wy0 + 0.02, BACK + 0.005), (wx1 - 0.02, wy1 - 0.02, BACK + 0.028), "window-glow" if lit else "dark-pane")
        if lit and silhouettes:
            # Warm backlit interior curtains along left/right edges + hanging pub pendant lamp!
            add_box(body, (wx0 + 0.065, wy0 + 0.06, BACK + 0.028), (wx0 + 0.20, wy1 - 0.06, BACK + 0.035), "curtain")
            add_box(body, (wx1 - 0.20, wy0 + 0.06, BACK + 0.028), (wx1 - 0.065, wy1 - 0.06, BACK + 0.035), "curtain")
            # Pendant lamp cord & shade inside
            add_box(body, (wcx - 0.20, wy1 - 0.34, BACK + 0.028), (wcx - 0.175, wy1 - 0.06, BACK + 0.036), "silhouette")
            add_loft(
                body,
                [
                    [(wcx - 0.31, wy1 - 0.42, BACK + 0.028), (wcx - 0.07, wy1 - 0.42, BACK + 0.028), (wcx - 0.07, wy1 - 0.42, BACK + 0.038), (wcx - 0.31, wy1 - 0.42, BACK + 0.038)],
                    [(wcx - 0.23, wy1 - 0.33, BACK + 0.028), (wcx - 0.15, wy1 - 0.33, BACK + 0.028), (wcx - 0.15, wy1 - 0.33, BACK + 0.038), (wcx - 0.23, wy1 - 0.33, BACK + 0.038)],
                ],
                "silhouette",
            )
            # Subtle bottle/glass silhouettes resting on the interior sill
            for bdx, bh in ((0.20, 0.24), (0.29, 0.17)):
                add_box(body, (wcx + bdx - 0.028, wy0 + 0.06, BACK + 0.028), (wcx + bdx + 0.028, wy0 + 0.06 + bh, BACK + 0.036), "silhouette")
        # Cream Victorian sash window perimeter + central meeting rail + mullions (proud of glass & silhouettes)
        for bx0, bx1, by0, by1 in (
            (wx0 + 0.01, wx0 + 0.072, wy0 + 0.01, wy1 - 0.01),
            (wx1 - 0.072, wx1 - 0.01, wy0 + 0.01, wy1 - 0.01),
            (wx0 + 0.01, wx1 - 0.01, wy0 + 0.01, wy0 + 0.072),
            (wx0 + 0.01, wx1 - 0.01, wy1 - 0.072, wy1 - 0.01),
            (wx0 + 0.04, wx1 - 0.04, wcy - 0.026, wcy + 0.026),
            (wcx - 0.018, wcx + 0.018, wy0 + 0.05, wy1 - 0.05),
        ):
            add_chamfer_box(body, (bx0, by0, BACK + 0.036), (bx1, by1, BACK + 0.074), "window-frame", bevel=0.008)

    # Hero backlit window right behind the fire escape landing (visible in cam_main!)
    build_pub_window(3.05, 4.18, 2.58, 3.66, lit=True, silhouettes=True)
    # Upper-floor Victorian pub windows (visible in overview.png!)
    build_pub_window(-1.60, -0.50, 4.10, 5.30, lit=True, silhouettes=True)
    build_pub_window(0.75, 1.85, 4.10, 5.30, lit=False, silhouettes=False)
    build_pub_window(3.05, 4.18, 4.10, 5.30, lit=True, silhouettes=False)
    # Neighbouring left building upstairs window (visible in overview.png)
    build_pub_window(-6.40, -5.30, 4.10, 5.25, lit=False, silhouettes=False)

    # Subtle spray-teal alley tag tucked below the posters beside the pub door
    add_tube(
        body,
        [
            (-0.30, 1.02, BACK + 0.012),
            (-0.22, 1.18, BACK + 0.012),
            (-0.14, 1.06, BACK + 0.012),
            (-0.06, 1.20, BACK + 0.012),
            (0.02, 1.04, BACK + 0.012),
        ],
        0.014,
        "poster-teal",
        sides=4,
    )
    add_tube(
        body,
        [(-0.32, 0.96, BACK + 0.012), (-0.14, 0.98, BACK + 0.012), (0.04, 0.95, BACK + 0.012)],
        0.011,
        "poster-teal",
        sides=4,
    )


def build_fire_escape(body: Body) -> None:
    """Detailed wrought-iron fire escape: ornate wall brackets, slatted deck, balustrade,
    diagonal stair stringers + treads, upper landing, and counterweighted drop ladder."""
    fx0, fx1 = 1.92, 5.20
    deck_d = 0.94
    z_front = BACK + deck_d

    def add_landing(y: float, add_brackets: bool = True) -> None:
        # Outer steel channel fascia rim
        add_chamfer_box(body, (fx0, y - 0.04, z_front - 0.06), (fx1, y + 0.04, z_front), "iron", bevel=0.008)
        add_chamfer_box(body, (fx0, y - 0.04, BACK), (fx0 + 0.06, y + 0.04, z_front), "iron", bevel=0.008)
        add_chamfer_box(body, (fx1 - 0.06, y - 0.04, BACK), (fx1, y + 0.04, z_front), "iron", bevel=0.008)
        add_box(body, (fx0, y - 0.04, BACK), (fx1, y + 0.04, BACK + 0.05), "iron")
        # Slatted iron grating bars running along X so light & shadow slice through!
        for k in range(7):
            gz = BACK + 0.11 + k * 0.115
            add_box(body, (fx0 + 0.05, y - 0.015, gz), (fx1 - 0.05, y + 0.022, gz + 0.032), "iron-mid")
        # Cross support joists underneath the grating
        for jx in (fx0 + 0.55, fx0 + 1.35, fx0 + 2.15, fx1 - 0.55):
            add_box(body, (jx - 0.022, y - 0.05, BACK), (jx + 0.022, y - 0.01, z_front - 0.04), "iron")

        # Ornate diagonal wall corbel brackets anchoring the landing into the brick
        # (First bracket offset to fx0 + 0.50 so the Banksy mural wall bay stays unobstructed!)
        if add_brackets:
            for bx in (fx0 + 0.50, fx0 + 1.32, fx0 + 2.26, fx1 - 0.18):
                # Vertical wall plate
                add_chamfer_box(body, (bx - 0.038, y - 0.68, BACK), (bx + 0.038, y + 0.02, BACK + 0.032), "iron", bevel=0.006)
                # Diagonal load strut
                add_tube(body, [(bx, y - 0.62, BACK + 0.03), (bx, y - 0.04, z_front - 0.08)], 0.026, "iron", sides=6)
                # Decorative mid-brace / scroll strut
                add_tube(body, [(bx, y - 0.34, BACK + 0.03), (bx, y - 0.04, BACK + 0.42)], 0.016, "iron-mid", sides=6)

        # Wrought-iron balustrade railing (y .. y + 0.86)
        rail_top = y + 0.86
        rail_mid = y + 0.72
        rail_bot = y + 0.10
        # Top moulded handrail + lower rail (front and both sides)
        add_chamfer_box(body, (fx0 - 0.02, rail_top - 0.025, z_front - 0.05), (fx1 + 0.02, rail_top + 0.025, z_front + 0.01), "iron-mid", bevel=0.007)
        add_box(body, (fx0, rail_mid - 0.012, z_front - 0.04), (fx1, rail_mid + 0.012, z_front - 0.01), "iron")
        add_box(body, (fx0, rail_bot - 0.014, z_front - 0.04), (fx1, rail_bot + 0.014, z_front - 0.01), "iron")
        # Side handrails (left and right ends returning into the pub wall)
        for sx in (fx0, fx1 - 0.04):
            add_chamfer_box(body, (sx, rail_top - 0.024, BACK), (sx + 0.04, rail_top + 0.024, z_front), "iron-mid", bevel=0.006)
            add_box(body, (sx + 0.006, rail_bot - 0.012, BACK), (sx + 0.034, rail_bot + 0.012, z_front), "iron")
            for sz in (BACK + 0.24, BACK + 0.48, BACK + 0.72):
                add_box(body, (sx + 0.008, y, sz - 0.012), (sx + 0.032, rail_top, sz + 0.012), "iron")

        # Corner newel posts with stepped finials
        for nx in (fx0 + 0.02, fx1 - 0.02):
            add_chamfer_box(body, (nx - 0.028, y, z_front - 0.052), (nx + 0.028, rail_top + 0.06, z_front + 0.005), "iron", bevel=0.006)
            add_lathe(body, (nx, rail_top + 0.06, z_front - 0.024), [(0.0, 0.026), (0.04, 0.034), (0.085, 0.0)], "iron-mid", sides=6)

        # Vertical balusters across the front (cleanly spaced so backlit pub window shines through!)
        bx = fx0 + 0.22
        while bx < fx1 - 0.14:
            add_box(body, (bx - 0.011, y, z_front - 0.036), (bx + 0.011, rail_top, z_front - 0.012), "iron")
            bx += 0.22
        # Subtle decorative X-cross accents in the upper frieze band (rail_mid .. rail_top)
        xx = fx0 + 0.22
        while xx < fx1 - 0.45:
            add_tube(body, [(xx, rail_mid, z_front - 0.024), (xx + 0.22, rail_top - 0.01, z_front - 0.024)], 0.009, "iron-mid", sides=4)
            add_tube(body, [(xx + 0.22, rail_mid, z_front - 0.024), (xx, rail_top - 0.01, z_front - 0.024)], 0.009, "iron-mid", sides=4)
            xx += 0.44

    # Lower hero landing at y = 2.48 (brackets, deck, railing & window all read crisply in cam_main!)
    y_lo = 2.48
    y_hi = 4.68
    add_landing(y_lo, add_brackets=True)
    add_landing(y_hi, add_brackets=True)

    # Diagonal wrought-iron stair flight rising up-left from lower landing (x = 2.85..2.05) to upper landing
    s_x0, s_y0 = 3.05, y_lo + 0.02
    s_x1, s_y1 = 1.98, y_hi - 0.02
    # Twin diagonal stringer beams (front & back of stair)
    for sz in (BACK + 0.14, BACK + 0.68):
        add_tube(body, [(s_x0, s_y0, sz), (s_x1, s_y1, sz)], 0.036, "iron", sides=4)
    # Sloped outer handrail + balusters along the stair flight
    add_tube(body, [(s_x0, s_y0 + 0.84, BACK + 0.68), (s_x1, s_y1 + 0.84, BACK + 0.68)], 0.022, "iron-mid", sides=6)
    n_steps = 10
    for i in range(n_steps):
        t = (i + 0.5) / n_steps
        tx = s_x0 + (s_x1 - s_x0) * t
        ty = s_y0 + (s_y1 - s_y0) * t
        add_chamfer_box(body, (tx - 0.11, ty - 0.018, BACK + 0.14), (tx + 0.11, ty + 0.018, BACK + 0.68), "iron-mid", bevel=0.005)
        if i % 2 == 0:
            add_box(body, (tx - 0.010, ty, BACK + 0.668), (tx + 0.010, ty + 0.84, BACK + 0.692), "iron")

    # Counterweighted drop ladder hanging off the right side of the lower landing down to y = 1.55
    lad_x0, lad_x1 = fx1 - 0.62, fx1 - 0.20
    lad_z = z_front + 0.055
    for lx in (lad_x0, lad_x1):
        # Vertical side rail with curved top hook over the balustrade
        add_tube(
            body,
            [
                (lx, 1.55, lad_z),
                (lx, y_lo + 0.90, lad_z),
                (lx, y_lo + 0.96, z_front - 0.02),
                (lx, y_lo + 0.84, z_front - 0.10),
            ],
            0.018,
            "iron-mid",
            sides=6,
        )
    for k in range(7):
        ry = 1.68 + k * 0.25
        add_tube(body, [(lad_x0, ry, lad_z), (lad_x1, ry, lad_z)], 0.012, "iron", sides=6)


def build_kegs_and_crate(body: Body) -> None:
    """Vintage coopered wooden beer barrel, steel pub keg, and slatted bottle crate below the posters."""
    # 1. Coopered wooden beer barrel at (0.58, 0.0, BACK + 0.42) — cleanly behind walkable z = -2.6!
    bx, bz = 0.58, BACK + 0.42
    barrel_profile = [
        (0.0, 0.0),
        (0.0, 0.21),
        (0.14, 0.255),
        (0.36, 0.275),
        (0.58, 0.255),
        (0.72, 0.21),
        (0.72, 0.185),
        (0.68, 0.185),
        (0.68, 0.0),
    ]
    add_lathe(body, (bx, 0.0, bz), barrel_profile, "keg-wood", sides=12)
    # 4 iron barrel hoops hugging the bilge curve
    for hy, hr in ((0.06, 0.232), (0.21, 0.268), (0.51, 0.268), (0.66, 0.232)):
        add_lathe(
            body,
            (bx, hy, bz),
            [(0.0, hr), (0.036, hr), (0.036, hr - 0.012), (0.0, hr - 0.012)],
            "iron-mid",
            sides=12,
        )
    # Brass bung/tap on front of wooden barrel
    add_tube(body, [(bx, 0.19, bz + 0.24), (bx, 0.19, bz + 0.31), (bx, 0.15, bz + 0.31)], 0.016, "brass", sides=6)

    # 2. Stainless steel/aluminium pub keg beside it at (1.14, 0.0, BACK + 0.44)
    kx, kz = 1.14, BACK + 0.44
    keg_profile = [
        (0.0, 0.0),
        (0.0, 0.195),
        (0.06, 0.195),
        (0.08, 0.184),
        (0.20, 0.198),
        (0.23, 0.186),
        (0.39, 0.186),
        (0.42, 0.198),
        (0.54, 0.184),
        (0.57, 0.195),
        (0.62, 0.195),
        (0.62, 0.0),
    ]
    add_lathe(body, (kx, 0.0, kz), keg_profile, "chrome", sides=12)
    # Rolled rim ring & central valve spear neck on top of the steel keg
    add_lathe(body, (kx, 0.62, kz), [(0.0, 0.048), (0.035, 0.048), (0.035, 0.0)], "iron-mid", sides=8)
    for ry in (0.195, 0.415):
        add_lathe(body, (kx, ry, kz), [(0.0, 0.202), (0.024, 0.202)], "iron-mid", sides=12)

    # 3. Slatted wooden pub bottle crate at (1.58, 0.0, BACK + 0.56), turned slightly
    cx, cz = 1.56, BACK + 0.54
    c_piv = (cx, 0.16, cz)
    c_rot = (0.0, -14.0, 0.0)
    cw, ch, cd = 0.44, 0.31, 0.32
    # Base slab & 4 corner posts
    add_box(body, (cx - cw / 2, 0.0, cz - cd / 2), (cx + cw / 2, 0.025, cz + cd / 2), "crate-dark", rot_deg=c_rot, pivot=c_piv)
    for sx in (-1, 1):
        for sz in (-1, 1):
            px = cx + sx * (cw / 2 - 0.025)
            pz = cz + sz * (cd / 2 - 0.025)
            add_box(body, (px - 0.022, 0.0, pz - 0.022), (px + 0.022, ch, pz + 0.022), "crate-dark", rot_deg=c_rot, pivot=c_piv)
    # 3 horizontal wooden slats on all 4 sides
    for sy in (0.04, 0.135, 0.23):
        add_box(body, (cx - cw / 2, sy, cz + cd / 2 - 0.018), (cx + cw / 2, sy + 0.068, cz + cd / 2), "crate", rot_deg=c_rot, pivot=c_piv)
        add_box(body, (cx - cw / 2, sy, cz - cd / 2), (cx + cw / 2, sy + 0.068, cz - cd / 2 + 0.018), "crate", rot_deg=c_rot, pivot=c_piv)
        add_box(body, (cx - cw / 2, sy, cz - cd / 2), (cx - cw / 2 + 0.018, sy + 0.068, cz + cd / 2), "crate", rot_deg=c_rot, pivot=c_piv)
        add_box(body, (cx + cw / 2 - 0.018, sy, cz - cd / 2), (cx + cw / 2, sy + 0.068, cz + cd / 2), "crate", rot_deg=c_rot, pivot=c_piv)

    # Empty glass beer bottles standing inside the crate
    bottle_prof = [(0.0, 0.0), (0.0, 0.034), (0.145, 0.034), (0.19, 0.015), (0.255, 0.013), (0.265, 0.016), (0.265, 0.0)]
    crate_bottles = [
        (-0.13, -0.06, "bottle-green"),
        (-0.04, -0.07, "bottle-amber"),
        (0.06, -0.05, "bottle-green"),
        (0.14, -0.06, "bottle-red"),
        (-0.11, 0.05, "bottle-amber"),
        (0.01, 0.06, "bottle-green"),
        (0.12, 0.05, "bottle-amber"),
    ]
    for dx, dz, mat in crate_bottles:
        bp = _rot_point((cx + dx, 0.026, cz + dz), c_rot, c_piv)
        add_lathe(body, bp, bottle_prof, mat, sides=7)


def build_alley_mouth_and_street(body: Body) -> None:
    """Short brick archway passage opening onto a dusk-lit Punland street aligned to cam_main's
    exact diagonal sightline: glowing streetlamp, warm string lights, opposite neon shopfront,
    and 4-step depth-ramp city silhouettes (`#2F2D35` -> `#4A4A5E` -> `#6E6A82` -> `#8E879C`)."""
    arch_depth = 1.45
    tun_z0 = BACK - arch_depth  # z = -4.85
    tun_h = 3.12

    # Short archway reveal piers & overhead dark timber lintel inside the brick arch
    add_box(body, (GAP0 - 0.30, 0.0, tun_z0), (GAP0, tun_h + 0.4, BACK), "brick-shade")
    add_box(body, (GAP1, 0.0, tun_z0), (GAP1 + 0.30, tun_h + 0.4, BACK), "brick-shade")
    add_box(body, (GAP0, tun_h - 0.08, tun_z0), (GAP1, tun_h + 0.12, BACK), "door-frame")
    # Small warm passage sconce lamp tucked inside the right pier
    add_box(body, (GAP1 - 0.11, 2.05, BACK - 0.92), (GAP1, 2.24, BACK - 0.74), "iron-mid")
    add_box(body, (GAP1 - 0.10, 2.00, BACK - 0.89), (GAP1 - 0.03, 2.13, BACK - 0.77), "lamp-amber")

    # Dusk Punland street ground extending smoothly from the alley mouth across the whole vista
    st_z0, st_z1 = BACK - 45.0, tun_z0 + 0.15
    body.plate([(-24.0, 0.0, st_z0), (14.0, 0.0, st_z0), (14.0, 0.0, st_z1), (-24.0, 0.0, st_z1)], "road", UP)
    # Near sidewalk along the far side of the arch wall & street road markings
    add_box(body, (-18.0, 0.0, BACK - 2.65), (GAP0 + 0.1, 0.10, tun_z0 + 0.05), "pavement")
    add_chamfer_box(body, (-18.0, 0.0, BACK - 2.78), (GAP0 + 0.1, 0.11, BACK - 2.62), "kerb", bevel=0.014)
    for rx in (-9.5, -7.2, -4.9, -2.6):
        body.plate([(rx, 0.008, BACK - 5.6), (rx + 1.2, 0.008, BACK - 5.6), (rx + 1.2, 0.008, BACK - 5.44), (rx, 0.008, BACK - 5.44)], "road-marking", UP)
    # Opposite street pavement & kerb
    add_box(body, (-20.0, 0.0, BACK - 11.2), (6.0, 0.12, BACK - 8.2), "pavement")
    add_chamfer_box(body, (-20.0, 0.0, BACK - 8.32), (6.0, 0.13, BACK - 8.15), "kerb", bevel=0.015)

    # Victorian cast-iron streetlamp right along the arch sightline at (-4.38, 0, BACK - 4.8)
    lx, lz = -4.38, BACK - 4.85
    add_lathe(
        body,
        (lx, 0.0, lz),
        [(0.0, 0.14), (0.38, 0.105), (0.48, 0.064), (2.28, 0.044), (2.34, 0.072), (2.40, 0.045)],
        "iron",
        sides=8,
    )
    # Bright glowing lantern glass (framed crisply inside the arch!)
    add_loft(
        body,
        [
            [(lx - 0.095, 2.40, lz - 0.095), (lx + 0.095, 2.40, lz - 0.095), (lx + 0.095, 2.40, lz + 0.095), (lx - 0.095, 2.40, lz + 0.095)],
            [(lx - 0.14, 2.74, lz - 0.14), (lx + 0.14, 2.74, lz - 0.14), (lx + 0.14, 2.74, lz + 0.14), (lx - 0.14, 2.74, lz + 0.14)],
        ],
        "bulb",
    )
    add_loft(
        body,
        [
            [(lx - 0.18, 2.73, lz - 0.18), (lx + 0.18, 2.73, lz - 0.18), (lx + 0.18, 2.73, lz + 0.18), (lx - 0.18, 2.73, lz + 0.18)],
            [(lx - 0.04, 2.92, lz - 0.04), (lx + 0.04, 2.92, lz - 0.04), (lx + 0.04, 2.92, lz + 0.04), (lx - 0.04, 2.92, lz + 0.04)],
        ],
        "iron",
        pole_end=(lx, 3.00, lz),
    )

    # Warm festoon string lights draped cleanly across the street mouth (visible right under the arch crown!)
    wire_pts = []
    for i in range(9):
        t = i / 8.0
        wx = -6.8 + 3.8 * t
        wy = 2.86 - 0.34 * math.sin(math.pi * t)
        wz = BACK - 3.6 - 0.8 * t
        wire_pts.append((wx, wy, wz))
        if 1 <= i <= 7:
            add_lathe(body, (wx, wy - 0.07, wz), [(0.0, 0.0), (0.032, 0.044), (0.062, 0.028), (0.07, 0.0)], "bulb", sides=6)
    add_tube(body, wire_pts, 0.008, "iron", sides=4)

    # Layer 0 (`depth-0` #2F2D35): Opposite Punland corner bar/shopfront on the LEFT half of the
    # arch vista (z = -12.6, x = -13.5 .. -5.65), leaving the RIGHT side open to the city depth ramp!
    opp_z = BACK - 9.2  # z = -12.6 -> visible through arch: x in [-7.9, -4.8]
    add_box(body, (-13.5, 0.0, opp_z - 3.2), (-5.65, 5.2, opp_z), "depth-0")
    add_chamfer_box(body, (-13.6, 5.15, opp_z - 3.3), (-5.58, 5.38, opp_z + 0.14), "depth-1", bevel=0.02)
    # Warm glowing corner shopfront window (x = -7.45 .. -5.85, clearly visible in left of arch!)
    add_box(body, (-7.55, 0.45, opp_z), (-5.78, 1.92, opp_z + 0.08), "iron")
    add_box(body, (-7.45, 0.55, opp_z + 0.06), (-5.88, 1.82, opp_z + 0.11), "window-glow")
    for mx in (-6.92, -6.38):
        add_box(body, (mx - 0.03, 0.55, opp_z + 0.10), (mx + 0.03, 1.82, opp_z + 0.14), "iron")
    # Glowing pink neon bar sign + teal accent stripe right above the shopfront!
    add_box(body, (-7.35, 2.02, opp_z + 0.02), (-5.88, 2.48, opp_z + 0.12), "iron")
    add_box(body, (-7.24, 2.16, opp_z + 0.10), (-5.98, 2.38, opp_z + 0.18), "neon")
    add_box(body, (-7.18, 2.06, opp_z + 0.11), (-6.04, 2.12, opp_z + 0.17), "poster-teal")
    # Upstairs windows on opposite shopfront
    for ux, lit in ((-7.20, True), (-6.35, False)):
        add_box(body, (ux, 2.85, opp_z + 0.02), (ux + 0.58, 3.85, opp_z + 0.07), "window-glow" if lit else "dark-pane")

    # Depth-ramp Punland city skyline layers (STYLE.md: #4A4A5E -> #6E6A82 -> #8E879C)
    # Stepped right through the open side-street gap on the right of the archway AND over the roofs!
    # Layer 1 (`depth-1` #4A4A5E) at z = -19.0 (arch sightline x in [-10.35, -6.31])
    for bx0, bx1, bh, bz in (
        (-16.0, -9.8, 7.8, BACK - 15.6),
        (-7.75, -5.85, 3.45, BACK - 15.6),
        (-2.2, 3.2, 7.6, BACK - 16.5),
        (3.8, 10.5, 6.8, BACK - 17.5),
    ):
        add_box(body, (bx0, 0.0, bz - 2.5), (bx1, bh, bz), "depth-1")
        for wy in (1.35, 2.35, 4.4):
            if wy + 0.55 < bh:
                for wx in (bx0 + 0.35, bx0 + 1.10):
                    if wx + 0.38 < bx1 - 0.25:
                        add_box(body, (wx, wy, bz), (wx + 0.36, wy + 0.52, bz + 0.05), "window-glow")

    # Layer 2 (`depth-2` #6E6A82) at z = -27.0 (arch sightline x in [-13.43, -8.18])
    for bx0, bx1, bh, bz in (
        (-18.0, -10.8, 9.8, BACK - 23.6),
        (-10.2, -7.2, 4.35, BACK - 23.6),
        (-5.5, 2.0, 9.4, BACK - 25.0),
        (2.5, 13.0, 10.8, BACK - 26.0),
    ):
        add_box(body, (bx0, 0.0, bz - 3.0), (bx1, bh, bz), "depth-2")

    # Layer 3 (`depth-3` #8E879C) at z = -37.0 (arch sightline x in [-17.28, -10.53]) — flat distant skyline
    for bx0, bx1, bh, bz in (
        (-24.0, -14.2, 11.5, BACK - 33.6),
        (-13.6, -9.2, 5.6, BACK - 34.0),
        (-8.2, 4.5, 13.8, BACK - 36.0),
        (5.5, 24.0, 12.2, BACK - 35.0),
    ):
        add_box(body, (bx0, 0.0, bz - 3.0), (bx1, bh, bz), "depth-3")

    # Indie-dusk sky gradient bands behind the far city (horizon clay -> haze violet -> dusk blue)
    sky_z = BACK - 46.0
    sky_bands = [
        (-2.0, 2.4, "horizon"),
        (2.4, 3.8, "haze-warm"),
        (3.8, 6.2, "haze"),
        (6.2, 10.5, "dusk-mid"),
        (10.5, 26.0, "dusk"),
    ]
    for y0, y1, mat in sky_bands:
        body.plate([(-44.0, y0, sky_z), (44.0, y0, sky_z), (44.0, y1, sky_z), (-44.0, y1, sky_z)], mat, (0, 0, 1))


def build_closed_set_enclosure(body: Body) -> None:
    """Opposite alley warehouse wall behind `cam_main` (for reverse.png), side courtyard wings,
    and dusk sky over the opposite roofline so no void shows from any angle (#232)."""
    # Opposite Victorian brick warehouse / back-of-shops wall at z = OPP_Z (10.4), facing -Z!
    # Moderate height (4.35 m) so reverse.png shows rich dusk sky + distant silhouettes over the parapet
    # AND overview.png isn't blocked by an overly tall foreground wall!
    opp_h = 4.35
    add_box(body, (LEFT - 1.5, 0.0, OPP_Z), (RIGHT + 1.5, 0.52, OPP_Z + 1.2), "brick-dark")
    add_box(body, (LEFT - 1.5, 0.52, OPP_Z), (RIGHT + 1.5, opp_h, OPP_Z + 1.2), "brick-shade")
    # Selective weathered relief bricks on opposite wall so reverse.png feels textured
    for row in range(6):
        ry = 0.72 + row * 0.56
        if ry > opp_h - 0.4:
            break
        for col in range(-8, 9):
            if (col * 17 + row * 7) % 3 == 0:
                rx = col * 0.95 + (row % 2) * 0.4
                if not (-1.6 < rx < 1.9 and ry < 2.9):
                    add_box(body, (rx, ry, OPP_Z - 0.014), (rx + 0.36, ry + 0.16, OPP_Z), "brick-dark")
    # Stone string-course & roof parapet coping on opposite wall
    add_chamfer_box(body, (LEFT - 1.5, 2.86, OPP_Z - 0.10), (RIGHT + 1.5, 3.00, OPP_Z + 0.04), "stone-shade", bevel=0.015)
    add_chamfer_box(body, (LEFT - 1.6, opp_h - 0.04, OPP_Z - 0.14), (RIGHT + 1.6, opp_h + 0.16, OPP_Z + 1.3), "stone", bevel=0.02)
    # Brick chimney stacks on the opposite roofline (crisp silhouette in reverse.png!)
    for chx in (-5.6, -1.4, 4.2):
        add_box(body, (chx - 0.45, opp_h + 0.14, OPP_Z + 0.25), (chx + 0.45, opp_h + 0.95, OPP_Z + 0.95), "brick-dark")
        add_chamfer_box(body, (chx - 0.50, opp_h + 0.92, OPP_Z + 0.20), (chx + 0.50, opp_h + 1.06, OPP_Z + 1.00), "stone-shade", bevel=0.015)

    # Detailed recessed timber loading double-doors on opposite wall (centred around x = 0.2)
    # Perimeter timber frame jambs & head so the green panelled doors & hinges show cleanly!
    for fx0, fx1, fy0, fy1 in (
        (-1.28, -1.14, 0.08, 2.58),
        (1.54, 1.68, 0.08, 2.58),
        (-1.28, 1.68, 2.46, 2.58),
        (0.16, 0.24, 0.08, 2.48),
    ):
        add_box(body, (fx0, fy0, OPP_Z - 0.09), (fx1, fy1, OPP_Z + 0.02), "door-frame")
    add_chamfer_box(body, (-1.42, 2.56, OPP_Z - 0.14), (1.82, 2.76, OPP_Z + 0.02), "stone", bevel=0.016)
    # Green-painted timber double doors with recessed panelled framing & iron strap hinges
    for lx0, lx1 in ((-1.15, 0.16), (0.24, 1.55)):
        add_box(body, (lx0, 0.09, OPP_Z - 0.06), (lx1, 2.48, OPP_Z + 0.01), "door")
        add_chamfer_box(body, (lx0 + 0.14, 0.24, OPP_Z - 0.075), (lx1 - 0.14, 1.18, OPP_Z - 0.04), "door-panel", bevel=0.008)
        add_chamfer_box(body, (lx0 + 0.14, 1.36, OPP_Z - 0.075), (lx1 - 0.14, 2.30, OPP_Z - 0.04), "door-panel", bevel=0.008)
    for hy in (0.48, 2.08):
        add_box(body, (-1.14, hy - 0.032, OPP_Z - 0.085), (-0.80, hy + 0.032, OPP_Z - 0.055), "iron")
        add_box(body, (1.20, hy - 0.032, OPP_Z - 0.085), (1.54, hy + 0.032, OPP_Z - 0.055), "iron")
    # Brass padlock & hasp in the centre
    add_chamfer_box(body, (0.14, 1.18, OPP_Z - 0.115), (0.26, 1.32, OPP_Z - 0.06), "brass", bevel=0.008)
    # Warm caged wall lantern above opposite loading doors
    add_chamfer_box(body, (-0.02, 2.86, OPP_Z - 0.30), (0.42, 2.98, OPP_Z), "iron", bevel=0.01)
    add_chamfer_box(body, (0.06, 2.76, OPP_Z - 0.24), (0.34, 2.86, OPP_Z - 0.08), "lamp-amber", bevel=0.012)

    # Opposite wall windows (mix of warm backlit pub/warehouse glow & dark panes)
    for wx, wy, lit in (
        (-5.2, 1.25, False),
        (-3.2, 1.25, True),
        (3.4, 1.25, True),
        (5.6, 1.25, False),
        (-5.2, 3.18, True),
        (-3.2, 3.18, False),
        (-0.5, 3.18, True),
        (1.1, 3.18, False),
        (3.4, 3.18, False),
        (5.6, 3.18, True),
    ):
        add_chamfer_box(body, (wx - 0.62, wy - 0.07, OPP_Z - 0.12), (wx + 0.62, wy + 0.01, OPP_Z + 0.02), "stone", bevel=0.012)
        add_chamfer_box(body, (wx - 0.62, wy + 0.94, OPP_Z - 0.10), (wx + 0.62, wy + 1.06, OPP_Z + 0.02), "stone-shade", bevel=0.012)
        add_box(body, (wx - 0.50, wy + 0.02, OPP_Z - 0.04), (wx + 0.50, wy + 0.92, OPP_Z - 0.01), "window-glow" if lit else "dark-pane")
        # Crisp window perimeter & sash crossbars proud of glass
        for fx0, fx1, fy0, fy1 in (
            (wx - 0.54, wx - 0.46, wy, wy + 0.94),
            (wx + 0.46, wx + 0.54, wy, wy + 0.94),
            (wx - 0.54, wx + 0.54, wy, wy + 0.06),
            (wx - 0.54, wx + 0.54, wy + 0.88, wy + 0.94),
            (wx - 0.50, wx + 0.50, wy + 0.44, wy + 0.49),
            (wx - 0.024, wx + 0.024, wy + 0.04, wy + 0.90),
        ):
            add_box(body, (fx0, fy0, OPP_Z - 0.075), (fx1, fy1, OPP_Z - 0.035), "window-frame")

    # Downspout, wooden barrels & crates along the opposite wall (grounded detail in reverse.png)
    add_tube(body, [(-1.85, 0.10, OPP_Z - 0.08), (-1.85, opp_h, OPP_Z - 0.08)], 0.045, "iron", sides=8)
    add_chamfer_box(body, (-4.4, 0.08, OPP_Z - 0.92), (-3.65, 0.66, OPP_Z - 0.22), "crate", bevel=0.015)
    add_chamfer_box(body, (-4.25, 0.66, OPP_Z - 0.82), (-3.72, 1.08, OPP_Z - 0.30), "crate-dark", bevel=0.015, rot_deg=(0.0, 12.0, 0.0))
    add_chamfer_box(body, (2.25, 0.08, OPP_Z - 0.84), (2.92, 0.60, OPP_Z - 0.24), "crate-dark", bevel=0.015)
    add_lathe(
        body,
        (3.38, 0.08, OPP_Z - 0.56),
        [(0.0, 0.0), (0.0, 0.22), (0.34, 0.27), (0.68, 0.22), (0.68, 0.0)],
        "keg-wood",
        sides=10,
    )

    # Left & Right courtyard return walls enclosing the alley cleanly from x = LEFT and x = RIGHT
    side_h = 5.4
    add_box(body, (LEFT - 0.6, 0.0, BACK - 0.2), (LEFT, side_h, OPP_Z + 0.2), "brick-shade")
    add_chamfer_box(body, (LEFT - 0.65, side_h - 0.04, BACK - 0.2), (LEFT + 0.08, side_h + 0.16, OPP_Z + 0.2), "stone", bevel=0.02)
    add_box(body, (RIGHT, 0.0, BACK - 0.2), (RIGHT + 0.6, side_h, OPP_Z + 0.2), "brick-shade")
    add_chamfer_box(body, (RIGHT - 0.08, side_h - 0.04, BACK - 0.2), (RIGHT + 0.65, side_h + 0.16, OPP_Z + 0.2), "stone", bevel=0.02)

    # Dusk sky backdrop + depth-ramp rooflines behind opposite wall (so reverse.png glows at dusk!)
    rev_sky_z = OPP_Z + 18.0
    for y0, y1, mat in (
        (2.5, 5.2, "horizon"),
        (5.2, 7.6, "haze"),
        (7.6, 11.2, "dusk-mid"),
        (11.2, 22.0, "dusk"),
    ):
        body.plate([(-32.0, y0, rev_sky_z), (32.0, y0, rev_sky_z), (32.0, y1, rev_sky_z), (-32.0, y1, rev_sky_z)], mat, (0, 0, -1))
    for rx0, rx1, rh, bz, mat in (
        (-13.0, -5.2, 5.8, OPP_Z + 7.0, "depth-1"),
        (-4.2, 2.8, 6.4, OPP_Z + 8.5, "depth-1"),
        (3.8, 12.5, 5.5, OPP_Z + 7.5, "depth-1"),
        (-10.0, 9.0, 7.2, OPP_Z + 13.5, "depth-2"),
    ):
        add_box(body, (rx0, 0.0, bz), (rx1, rh, bz + 2.5), mat)


# -------------------------------------------------------------------------------------------------
# Hotspot Builders (`hit_door`, `hit_lamp`, `hit_bins`, `hit_poster`)
# -------------------------------------------------------------------------------------------------


def build_hit_door(room: Room) -> None:
    """`hit_door`: radiating Victorian brick arch voussoirs, stone keystone, threshold & pick proxy."""
    door = room.body()
    arch_cx = (GAP0 + GAP1) / 2.0
    arch_rx = (GAP1 - GAP0) / 2.0
    n_vous = 11
    for i in range(n_vous):
        t0 = math.pi * i / n_vous
        t1 = math.pi * (i + 1) / n_vous
        is_key = i == n_vous // 2
        r_out = arch_rx + (0.36 if is_key else 0.25)
        r_in = arch_rx - (0.04 if is_key else 0.0)
        z_front = BACK + (0.095 if is_key else 0.055)
        z_back = BACK - 0.26
        mat = "stone" if is_key else ("brick-warm" if i % 2 == 0 else "brick-shade")
        # 4 corners of the radiating voussoir wedge in XY
        p0 = (arch_cx - r_in * math.cos(t0), ARCH_SPRING_Y + (ARCH_RISE * (r_in / arch_rx)) * math.sin(t0))
        p1 = (arch_cx - r_in * math.cos(t1), ARCH_SPRING_Y + (ARCH_RISE * (r_in / arch_rx)) * math.sin(t1))
        p2 = (arch_cx - r_out * math.cos(t1), ARCH_SPRING_Y + (ARCH_RISE * (r_out / arch_rx)) * math.sin(t1))
        p3 = (arch_cx - r_out * math.cos(t0), ARCH_SPRING_Y + (ARCH_RISE * (r_out / arch_rx)) * math.sin(t0))
        add_quad_extrude_z(door, [p0, p1, p2, p3], z_back, z_front, mat)

    # Stone arch impost/springer blocks on left and right piers
    add_chamfer_box(door, (GAP0 - 0.34, ARCH_SPRING_Y - 0.14, BACK - 0.12), (GAP0 + 0.04, ARCH_SPRING_Y + 0.04, BACK + 0.09), "stone", bevel=0.015)
    add_chamfer_box(door, (GAP1 - 0.04, ARCH_SPRING_Y - 0.14, BACK - 0.12), (GAP1 + 0.34, ARCH_SPRING_Y + 0.04, BACK + 0.09), "stone", bevel=0.015)

    # Worn stone threshold band across the mouth of the alley passage
    add_chamfer_box(door, (GAP0 + 0.02, 0.0, BACK - 0.12), (GAP1 - 0.02, 0.018, BACK + 0.28), "stone-shade", bevel=0.008)

    # Pick-only proxy filling the archway opening (`proxy_door`, hidden in renders & previews,
    # picked in-game so clicking anywhere in the alley exit triggers "Way out"!)
    proxy = room.body()
    add_box(proxy, (GAP0, 0.02, BACK - 0.12), (GAP1, ARCH_SPRING_Y + ARCH_RISE, BACK + 0.06), "cobble")

    room.hotspot("door", door.finish("door"), proxy.finish("proxy_door"))


def build_hit_lamp(room: Room) -> None:
    """`hit_lamp`: caged warm-amber bulkhead lamp above the `STAFF ONLY` door with conduit."""
    lamp = room.body()
    cx, cy = -1.05, 2.86
    # Electrical conduit pipe rising neatly to the stone string-course + junction box
    add_tube(lamp, [(cx, cy + 0.12, BACK + 0.025), (cx, 3.46, BACK + 0.025)], 0.014, "iron", sides=6)
    add_chamfer_box(lamp, (cx - 0.045, 3.16, BACK), (cx + 0.045, 3.25, BACK + 0.055), "iron-mid", bevel=0.006)

    # Heavy bevelled cast-iron oval/octagonal backplate anchored to the brick
    add_chamfer_box(lamp, (cx - 0.24, cy - 0.12, BACK), (cx + 0.24, cy + 0.14, BACK + 0.055), "iron", bevel=0.016)
    # Angled protective rain hood over the top of the bulkhead lamp
    add_chamfer_box(lamp, (cx - 0.26, cy + 0.09, BACK + 0.02), (cx + 0.26, cy + 0.16, BACK + 0.29), "iron-mid", bevel=0.014, rot_deg=(12.0, 0.0, 0.0))
    # Bulkhead collar housing
    add_chamfer_box(lamp, (cx - 0.20, cy - 0.09, BACK + 0.04), (cx + 0.20, cy + 0.09, BACK + 0.13), "iron-mid", bevel=0.014)
    # Glowing frosted amber glass dome + bright warm core bulb
    add_chamfer_box(lamp, (cx - 0.165, cy - 0.065, BACK + 0.11), (cx + 0.165, cy + 0.065, BACK + 0.23), "lamp-amber", bevel=0.026)
    add_chamfer_box(lamp, (cx - 0.095, cy - 0.036, BACK + 0.18), (cx + 0.095, cy + 0.036, BACK + 0.245), "bulb", bevel=0.016)

    # Protective wrought-iron wire cage bars wrapping around the amber dome!
    # Horizontal outer guard rail
    add_tube(
        lamp,
        [
            (cx - 0.20, cy, BACK + 0.11),
            (cx - 0.20, cy, BACK + 0.255),
            (cx + 0.20, cy, BACK + 0.255),
            (cx + 0.20, cy, BACK + 0.11),
        ],
        0.009,
        "iron",
        sides=4,
    )
    # Vertical protective ribs across the glass face
    for rx in (cx - 0.11, cx, cx + 0.11):
        add_tube(
            lamp,
            [
                (rx, cy - 0.095, BACK + 0.11),
                (rx, cy - 0.095, BACK + 0.255),
                (rx, cy + 0.095, BACK + 0.255),
                (rx, cy + 0.095, BACK + 0.11),
            ],
            0.008,
            "iron",
            sides=4,
        )

    room.hotspot("lamp", lamp.finish("lamp"), strict=False)


def build_hit_bins(room: Room) -> None:
    """`hit_bins`: sculpted tapered wheelie bins with ribs, lids, handles & castor wheels,
    lumpy faceted tied bin bags, flattened cardboard boxes, and stray glass bottles."""
    bins = room.body()

    def add_wheelie_bin(cx: float, cz: float, yaw_deg: float, lid_ajar_deg: float = 0.0) -> None:
        piv = (cx, 0.0, cz)
        rot = (0.0, yaw_deg, 0.0)
        wheel_h = 0.115

        # 4 swivel castor wheels + forks resting cleanly on y = 0
        for sx in (-0.31, 0.31):
            for sz in (-0.23, 0.23):
                # Wheel tyre (cylinder rotated onto X axis)
                w_pt = _rot_point((cx + sx, wheel_h * 0.5, cz + sz), rot, piv)
                add_lathe(
                    bins,
                    w_pt,
                    [(-0.022, 0.0), (-0.022, 0.056), (0.022, 0.056), (0.022, 0.0)],
                    "bin-wheel",
                    sides=8,
                    rot_deg=(0.0, yaw_deg, 90.0),
                )
                # Metal castor bracket fork
                add_box(
                    bins,
                    (cx + sx - 0.032, wheel_h * 0.5, cz + sz - 0.032),
                    (cx + sx + 0.032, wheel_h + 0.02, cz + sz + 0.032),
                    "iron-mid",
                    rot_deg=rot,
                    pivot=piv,
                )

        # Sculpted tapered commercial bin body (narrower at bottom, wider at top, chamfered corners!)
        def bin_ring(y: float, hw: float, hd: float, ch: float = 0.045) -> list[Point]:
            pts = [
                (cx - hw + ch, y, cz - hd),
                (cx + hw - ch, y, cz - hd),
                (cx + hw, y, cz - hd + ch),
                (cx + hw, y, cz + hd - ch),
                (cx + hw - ch, y, cz + hd),
                (cx - hw + ch, y, cz + hd),
                (cx - hw, y, cz + hd - ch),
                (cx - hw, y, cz - hd + ch),
            ]
            return [_rot_point(p, rot, piv) for p in pts]

        add_loft(
            bins,
            [
                bin_ring(wheel_h, 0.37, 0.28, 0.04),
                bin_ring(wheel_h + 0.06, 0.39, 0.30, 0.045),
                bin_ring(0.96, 0.44, 0.34, 0.05),
                bin_ring(1.01, 0.465, 0.365, 0.05),
                bin_ring(1.055, 0.465, 0.365, 0.05),
            ],
            "bin",
        )

        # Vertical stiffening ribs on the front and back faces
        for rx in (-0.24, -0.08, 0.08, 0.24):
            add_chamfer_box(
                bins,
                (cx + rx - 0.028, wheel_h + 0.14, cz + 0.295),
                (cx + rx + 0.028, 0.94, cz + 0.352),
                "bin-shade",
                bevel=0.008,
                rot_deg=(-3.5, yaw_deg, 0.0),
                pivot=piv,
            )

        # Side trunnion lift lugs & front grab handle bar
        for sx in (-1, 1):
            add_tube(
                bins,
                [
                    _rot_point((cx + sx * 0.43, 0.88, cz), rot, piv),
                    _rot_point((cx + sx * 0.51, 0.88, cz), rot, piv),
                ],
                0.026,
                "iron-mid",
                sides=6,
            )
        add_tube(
            bins,
            [
                _rot_point((cx - 0.22, 0.99, cz + 0.35), rot, piv),
                _rot_point((cx - 0.22, 0.99, cz + 0.415), rot, piv),
                _rot_point((cx + 0.22, 0.99, cz + 0.415), rot, piv),
                _rot_point((cx + 0.22, 0.99, cz + 0.35), rot, piv),
            ],
            0.015,
            "iron",
            sides=6,
        )

        # Hinged bevelled/domed lid (can tilt slightly ajar to reveal an overflowing trash sack!)
        lid_hinge = _rot_point((cx, 1.055, cz - 0.34), rot, piv)
        if lid_ajar_deg > 1.0:
            # Overflowing lump of black bin bag peeking out under the ajar lid
            bag_c = _rot_point((cx + 0.04, 1.04, cz + 0.06), rot, piv)
            add_lumpy_bag(bins, bag_c, radius=0.25, height=0.22, part="bin-bag", seed=19)

        def lid_pt(p: Point) -> Point:
            p_world = _rot_point(p, rot, piv)
            if abs(lid_ajar_deg) > 1e-4:
                # Tilt backward around the hinge line along the bin's local X axis
                p_local = _rot_point(p, (-lid_ajar_deg, 0.0, 0.0), (cx, 1.055, cz - 0.34))
                p_world = _rot_point(p_local, rot, piv)
            return p_world

        def lid_ring(y: float, hw: float, hd: float, ch: float = 0.05) -> list[Point]:
            pts = [
                (cx - hw + ch, y, cz - hd),
                (cx + hw - ch, y, cz - hd),
                (cx + hw, y, cz - hd + ch),
                (cx + hw, y, cz + hd - ch),
                (cx + hw - ch, y, cz + hd),
                (cx - hw + ch, y, cz + hd),
                (cx - hw, y, cz + hd - ch),
                (cx - hw, y, cz - hd + ch),
            ]
            return [lid_pt(p) for p in pts]

        add_loft(
            bins,
            [
                lid_ring(1.045, 0.48, 0.38, 0.05),
                lid_ring(1.105, 0.48, 0.38, 0.05),
                lid_ring(1.165, 0.40, 0.31, 0.05),
                lid_ring(1.18, 0.30, 0.22, 0.04),
            ],
            "bin-lid",
        )
        # Lid front lip handle
        add_tube(
            bins,
            [
                lid_pt((cx - 0.14, 1.08, cz + 0.37)),
                lid_pt((cx - 0.14, 1.08, cz + 0.425)),
                lid_pt((cx + 0.14, 1.08, cz + 0.425)),
                lid_pt((cx + 0.14, 1.08, cz + 0.37)),
            ],
            0.013,
            "iron-mid",
            sides=6,
        )

    def add_lumpy_bag(
        target: Body,
        base: Point,
        radius: float,
        height: float,
        part: str,
        seed: int,
    ) -> None:
        """Angular, faceted bulging trash bag with pinched neck and knotted tie ears."""
        bx, by, bz = base
        sides = 9
        rings: list[list[Point]] = []
        levels = [
            (0.0, 0.84),
            (0.16, 1.08),
            (0.42, 1.02),
            (0.68, 0.78),
            (0.84, 0.30),
            (0.92, 0.22),
            (1.00, 0.36),
        ]
        for li, (fy, fr) in enumerate(levels):
            ring = []
            for k in range(sides):
                ang = 2.0 * math.pi * k / sides
                # Deterministic angular lumpiness (creases & bulges)
                lump = 1.0 + 0.16 * math.sin(ang * 3.0 + seed + li * 1.1) + 0.10 * math.cos(ang * 2.0 - seed)
                if li >= 5:
                    # Two-eared top knot flare
                    lump = 0.75 + 0.55 * abs(math.cos(ang + seed * 0.5))
                rx = radius * fr * lump
                rz = radius * 0.88 * fr * lump
                lean_x = 0.04 * fy * math.sin(seed)
                lean_z = 0.03 * fy * math.cos(seed)
                ring.append((bx + lean_x + rx * math.cos(ang), by + fy * height, bz + lean_z + rz * math.sin(ang)))
            rings.append(ring)
        add_loft(target, rings, part, pole_start=(bx, by, bz), pole_end=(bx, by + height * 0.96, bz))

    # Two commercial wheelie bins tucked against the right pub wall (natural slight yaw)
    add_wheelie_bin(2.48, BACK + 0.56, yaw_deg=4.0, lid_ajar_deg=0.0)
    add_wheelie_bin(3.52, BACK + 0.58, yaw_deg=-6.0, lid_ajar_deg=11.0)

    # Lumpy faceted tied bin bags clustered beside the bins
    add_lumpy_bag(bins, (1.92, 0.0, BACK + 0.78), radius=0.23, height=0.44, part="bin-bag", seed=2)
    add_lumpy_bag(bins, (4.22, 0.0, BACK + 0.68), radius=0.26, height=0.52, part="bin-bag", seed=5)
    add_lumpy_bag(bins, (4.58, 0.0, BACK + 0.52), radius=0.22, height=0.40, part="bin-bag-alt", seed=9)
    add_lumpy_bag(bins, (3.98, 0.0, BACK + 0.96), radius=0.19, height=0.32, part="bin-bag-alt", seed=13)

    # Flattened cardboard delivery boxes leaning against the wall & right bin
    add_chamfer_box(bins, (4.65, 0.0, BACK + 0.08), (5.25, 0.58, BACK + 0.14), "cardboard", bevel=0.008, rot_deg=(-14.0, -6.0, 4.0))
    add_chamfer_box(bins, (4.72, 0.0, BACK + 0.16), (5.22, 0.44, BACK + 0.21), "cardboard", bevel=0.008, rot_deg=(-19.0, 5.0, -3.0))

    # Stray tipped glass beer bottles lying on the cobbles near the bins
    bottle_prof = [(0.0, 0.0), (0.0, 0.036), (0.15, 0.036), (0.20, 0.016), (0.27, 0.014), (0.28, 0.017), (0.28, 0.0)]
    add_lathe(bins, (2.06, 0.036, BACK + 1.05), bottle_prof, "bottle-green", sides=8, rot_deg=(88.0, 28.0, 0.0))
    add_lathe(bins, (2.28, 0.036, BACK + 1.12), bottle_prof, "bottle-amber", sides=8, rot_deg=(88.0, -52.0, 0.0))
    add_lathe(bins, (4.35, 0.0, BACK + 1.04), bottle_prof, "bottle-green", sides=8)

    room.hotspot("bins", bins.finish("bins"), strict=False)


def build_hit_poster(room: Room) -> None:
    """`hit_poster`: layered, weathered, peeling gig posters with curled corners, graphic
    bands, tape strips, pins, and Bebas Neue lettering."""
    poster = room.body()
    signs = []

    def add_peeling_poster(
        cx: float,
        cy: float,
        w: float,
        h: float,
        z_base: float,
        tilt_deg: float,
        paper_part: str,
        accent_part: str,
        curl_corner: str = "br",
        stripe_part: str | None = None,
    ) -> None:
        """Builds a wheatpaste gig poster with a genuinely curled/dog-eared peeling corner."""
        piv = (cx, cy, z_base)
        rot = (0.0, 0.0, tilt_deg)
        hw, hh = w / 2.0, h / 2.0
        # 3x3 vertex grid across the poster face so one corner peels cleanly outward toward +Z!
        us = (-hw, 0.0, hw)
        vs = (-hh, 0.0, hh)
        grid_f: list[list[Point]] = []
        grid_b: list[list[Point]] = []
        for j, v in enumerate(vs):
            rf, rb = [], []
            for i, u in enumerate(us):
                peel = 0.0
                dx, dy = 0.0, 0.0
                if curl_corner == "br" and i == 2 and j == 0:
                    peel, dx, dy = 0.055, -0.045, 0.045
                elif curl_corner == "bl" and i == 0 and j == 0:
                    peel, dx, dy = 0.052, 0.042, 0.042
                elif curl_corner == "tl" and i == 0 and j == 2:
                    peel, dx, dy = 0.048, 0.040, -0.040
                elif curl_corner == "tr" and i == 2 and j == 2:
                    peel, dx, dy = 0.050, -0.040, -0.040
                rf.append(_rot_point((cx + u + dx, cy + v + dy, z_base + 0.008 + peel), rot, piv))
                rb.append(_rot_point((cx + u + dx, cy + v + dy, z_base + peel), rot, piv))
            grid_f.append(rf)
            grid_b.append(rb)

        bm = poster.bm
        slot_front = _ensure_slot(poster, paper_part)
        slot_back = _ensure_slot(poster, "paper-aged")
        vf = [[bm.verts.new(blender(p)) for p in row] for row in grid_f]
        vb = [[bm.verts.new(blender(p)) for p in row] for row in grid_b]
        for j in range(2):
            for i in range(2):
                f1 = bm.faces.new((vf[j][i], vf[j][i + 1], vf[j + 1][i + 1], vf[j + 1][i]))
                f1.material_index = slot_front
                f1.smooth = False
                f2 = bm.faces.new((vb[j][i], vb[j + 1][i], vb[j + 1][i + 1], vb[j][i + 1]))
                f2.material_index = slot_back
                f2.smooth = False
                # Recalc outward normals for front/back faces
                if f1.normal.dot(blender((0, 0, 1))) < 0:
                    f1.normal_flip()
                if f2.normal.dot(blender((0, 0, -1))) < 0:
                    f2.normal_flip()

        # Bold graphic colour block in upper half of poster
        add_box(
            poster,
            (cx - hw + 0.04, cy - 0.02, z_base + 0.008),
            (cx + hw - 0.04, cy + hh - 0.06, z_base + 0.014),
            accent_part,
            rot_deg=rot,
            pivot=piv,
        )
        # Graphic inner motif / contrasting bar on the poster art (kept clear of curled corners)
        if stripe_part is not None:
            add_box(
                poster,
                (cx - hw + 0.08, cy + 0.04, z_base + 0.013),
                (cx + hw - 0.09, cy + 0.11, z_base + 0.018),
                stripe_part,
                rot_deg=rot,
                pivot=piv,
            )
            add_box(
                poster,
                (cx - hw + 0.04, cy - hh + 0.05, z_base + 0.009),
                (cx + hw - 0.10, cy - hh + 0.085, z_base + 0.014),
                "ink",
                rot_deg=rot,
                pivot=piv,
            )

        # Diagonal tape strips holding the uncurled corners
        tape_corners = [(-hw + 0.04, hh - 0.04, 40.0), (hw - 0.04, hh - 0.04, -40.0)]
        if curl_corner == "tl":
            tape_corners = [(hw - 0.04, hh - 0.04, -38.0), (-hw + 0.04, -hh + 0.04, -42.0)]
        elif curl_corner == "tr":
            tape_corners = [(-hw + 0.04, hh - 0.04, 38.0), (hw - 0.04, -hh + 0.04, 42.0)]
        for tx, ty, tang in tape_corners:
            tp = _rot_point((cx + tx, cy + ty, z_base + 0.015), rot, piv)
            add_box(
                poster,
                (tp[0] - 0.065, tp[1] - 0.016, tp[2] - 0.004),
                (tp[0] + 0.065, tp[1] + 0.016, tp[2] + 0.005),
                "paper-aged",
                rot_deg=(0.0, 0.0, tang + tilt_deg),
                pivot=tp,
            )

    # Torn older flyer peeking underneath on the lower-left (clustered compactly beside the pub door)
    add_peeling_poster(-0.10, 1.46, 0.34, 0.48, BACK + 0.003, -6.0, "paper-aged", "poster-gold", curl_corner="bl")

    # Hero Poster 1: Red gig poster ("THE THREE CROWS / LIVE TONIGHT") with curled bottom-right corner
    add_peeling_poster(0.14, 1.76, 0.56, 0.78, BACK + 0.014, 2.5, "paper", "poster-red", curl_corner="br", stripe_part="poster-gold")
    signs.append(
        room.sign("poster-gig", "LIVE TONIGHT", "ink", 0.064, (0.13, 1.56, BACK + 0.032), turn=(0, 0, 2.5), spacing=1.08)
    )
    signs.append(
        room.sign("poster-band", "THE THREE CROWS", "paper", 0.048, (0.13, 1.98, BACK + 0.034), turn=(0, 0, 2.5), spacing=1.06)
    )

    # Hero Poster 2: Teal open-mic poster overlapping on the right, curled bottom-right (clear of text!)
    add_peeling_poster(0.58, 1.54, 0.46, 0.64, BACK + 0.024, -3.5, "paper", "poster-teal", curl_corner="br", stripe_part="ink")
    signs.append(
        room.sign("poster-mic", "OPEN MIC 9PM", "ink", 0.052, (0.56, 1.38, BACK + 0.042), turn=(0, 0, -3.5), spacing=1.05)
    )

    # Upper Poster 3: Violet flyer higher up with peeling bottom-right corner & crisp centred text
    add_peeling_poster(0.48, 2.34, 0.44, 0.50, BACK + 0.010, 5.5, "paper-aged", "poster-violet", curl_corner="br", stripe_part="paper")
    signs.append(
        room.sign("poster-punland", "PUNLAND", "ink", 0.048, (0.47, 2.22, BACK + 0.028), turn=(0, 0, 5.5), spacing=1.10)
    )

    room.hotspot("poster", poster.finish("poster"), *signs, strict=False)


class Stencil:
    """Flat paint on a wall, in the wall's own x and y: Baa-nksy's stencils, each shape a plate
    `z_off` off the wall at `back` so the layers never share a plane. `place` moves a whole
    stencil elsewhere (a poster of it, object/wanted-poster)."""

    def __init__(self, body: Body, back: float, place: Callable[[float, float], tuple[float, float]] | None = None):
        self.body = body
        self.back = back
        self.place = place or (lambda x, y: (x, y))

    def poly(self, pts_xy: Sequence[tuple[float, float]], part: str, z_off: float) -> None:
        self.body.plate([(*self.place(x, y), self.back + z_off) for x, y in pts_xy], part, (0, 0, 1))

    def disc(self, cx: float, cy: float, rx: float, ry: float, part: str, z_off: float, sides: int = 8, rot_deg: float = 0.0) -> None:
        rad = math.radians(rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        pts = []
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            lx, ly = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
        self.poly(pts, part, z_off)

    def stroke(self, pts_xy: Sequence[tuple[float, float]], width: float, part: str, z_off: float) -> None:
        hw = width * 0.5
        for (x0, y0), (x1, y1) in zip(pts_xy, pts_xy[1:]):
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln * hw, dx / ln * hw
            self.poly([(x0 + nx, y0 + ny), (x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny)], part, z_off)


def stencil_lunge(paint: Stencil) -> None:
    """The thrower both murals share: a hooded figure in a deep lunge to the left, one arm out to
    aim and the other cocked back behind it."""
    # 1. Subtle stencil ground shadow dashes anchoring the lunging feet to the brick
    paint.poly([(0.98, 0.89), (1.28, 0.89), (1.26, 0.92), (1.00, 0.92)], "iron", 0.012)
    paint.poly([(1.76, 0.89), (2.02, 0.89), (2.00, 0.92), (1.78, 0.92)], "iron", 0.012)

    # 2. Front left leg (wide baggy streetwear trousers, deep forward-left lunge)
    paint.poly(
        [
            (1.42, 1.50),
            (1.66, 1.46),
            (1.42, 1.24),
            (1.26, 0.97),
            (1.10, 0.97),
            (1.19, 1.34),
        ],
        "iron",
        0.014,
    )
    # Crisp thin Banksy stencil highlight sliver along front knee & trouser cuff
    paint.poly([(1.23, 1.33), (1.30, 1.35), (1.24, 1.23), (1.20, 1.25)], "chalk", 0.017)
    paint.poly([(1.12, 1.00), (1.25, 1.00), (1.25, 0.975), (1.12, 0.975)], "chalk", 0.017)
    # Left sneaker planted firmly forward-left
    paint.poly([(1.01, 0.91), (1.26, 0.91), (1.25, 0.98), (1.13, 0.99), (1.03, 0.95)], "iron", 0.015)
    paint.poly([(1.01, 0.90), (1.26, 0.90), (1.26, 0.926), (1.01, 0.926)], "chalk", 0.018)
    paint.poly([(1.02, 0.926), (1.08, 0.926), (1.07, 0.952), (1.02, 0.942)], "chalk", 0.018)

    # 3. Back right leg (baggy trouser braced straight back-right, pushing off the toe)
    paint.poly(
        [
            (1.52, 1.48),
            (1.70, 1.45),
            (1.84, 1.18),
            (1.94, 0.98),
            (1.80, 0.95),
            (1.65, 1.19),
        ],
        "iron",
        0.014,
    )
    # Subtle thin chalk stencil crease on back thigh
    paint.poly([(1.64, 1.41), (1.68, 1.40), (1.76, 1.24), (1.73, 1.25)], "chalk", 0.017)
    # Right sneaker pushing off the toe
    paint.poly([(1.79, 0.93), (1.96, 0.90), (2.01, 0.95), (1.92, 1.00), (1.81, 0.98)], "iron", 0.015)
    paint.poly([(1.79, 0.915), (1.97, 0.895), (1.98, 0.92), (1.80, 0.938)], "chalk", 0.018)

    # 4. Dynamic forward-leaning baggy hoodie torso
    paint.poly(
        [
            (1.28, 1.88),
            (1.56, 1.94),
            (1.76, 1.54),
            (1.72, 1.42),
            (1.42, 1.42),
            (1.30, 1.66),
        ],
        "iron",
        0.015,
    )
    # Subtle Banksy-style white stencil rim-highlights (shoulder arc + pocket fold, not thick bars!)
    paint.poly([(1.32, 1.86), (1.44, 1.90), (1.46, 1.85), (1.35, 1.81)], "chalk", 0.018)
    paint.poly([(1.37, 1.56), (1.49, 1.55), (1.48, 1.52), (1.38, 1.53)], "chalk", 0.018)
    paint.poly([(1.62, 1.68), (1.66, 1.67), (1.71, 1.50), (1.68, 1.51)], "chalk", 0.018)

    # 5. Front left arm (extended forward-left to aim/balance, cleanly clear of the teal poster!)
    paint.poly(
        [
            (1.32, 1.89),
            (1.38, 1.74),
            (1.18, 1.75),
            (1.04, 1.77),
            (1.04, 1.85),
            (1.20, 1.87),
        ],
        "iron",
        0.016,
    )
    paint.poly([(1.28, 1.86), (1.17, 1.84), (1.07, 1.82), (1.08, 1.80), (1.18, 1.82), (1.29, 1.84)], "chalk", 0.019)
    # 6. Back right arm (cocked WAY back behind the body, holding the bouquet ready to hurl!)
    paint.poly(
        [
            (1.48, 1.92),
            (1.58, 1.78),
            (1.79, 1.82),
            (1.94, 2.04),
            (1.83, 2.10),
            (1.70, 1.92),
        ],
        "iron",
        0.016,
    )
    paint.poly([(1.57, 1.88), (1.72, 1.89), (1.84, 2.04), (1.81, 2.06), (1.70, 1.92), (1.56, 1.90)], "chalk", 0.019)


def stencil_sheep(paint: Stencil) -> None:
    """The first mural's thrower: a woolly street-artist sheep, hurling a bouquet of flowers."""
    # Fluffy chalk-white wool bobtail peeking out behind the hoodie hem!
    paint.disc(1.79, 1.50, 0.058, 0.050, "chalk", 0.018, sides=7, rot_deg=18.0)
    paint.disc(1.83, 1.52, 0.036, 0.032, "paper", 0.019, sides=6)
    # Aiming cloven sheep hoof-hand pointing left
    paint.poly([(0.95, 1.80), (1.05, 1.85), (1.05, 1.76), (0.97, 1.75)], "iron", 0.016)
    paint.stroke([(0.96, 1.78), (1.02, 1.80)], 0.009, "chalk", 0.019)

    # 7. WOOLLY SHEEP HEAD (leaning forward-left over front knee, BIG scalloped white wool crown,
    # dark ovine muzzle, floppy sheep ear, and street-artist bandana!)
    # Pushed-back dark hood collar behind the neck
    paint.poly([(1.44, 1.91), (1.62, 1.97), (1.59, 2.11), (1.44, 2.07)], "iron", 0.016)
    # Dark charcoal ovine muzzle & head profile facing left
    paint.poly(
        [
            (1.11, 2.05),
            (1.18, 2.14),
            (1.33, 2.18),
            (1.46, 2.11),
            (1.44, 1.97),
            (1.25, 1.97),
            (1.14, 1.99),
        ],
        "iron",
        0.017,
    )
    # Fierce determined white eye glint & subtle snout highlight
    paint.poly([(1.24, 2.09), (1.30, 2.10), (1.29, 2.07), (1.23, 2.07)], "chalk", 0.020)
    paint.stroke([(1.14, 2.04), (1.19, 2.07)], 0.010, "chalk", 0.020)

    # BIG unmistakable scalloped chalk-white sheep wool crown (fluffy curls popping off the brick!)
    wool_puffs = [
        (1.29, 2.22, 0.080, 0.070, "chalk"),
        (1.39, 2.25, 0.085, 0.074, "chalk"),
        (1.49, 2.19, 0.078, 0.070, "chalk"),
        (1.22, 2.18, 0.058, 0.054, "chalk"),
        (1.52, 2.10, 0.066, 0.064, "chalk"),
        (1.42, 2.15, 0.074, 0.066, "chalk"),
    ]
    for wx, wy, rx, ry, mat in wool_puffs:
        paint.disc(wx, wy, rx, ry, mat, 0.019, sides=8)
    # Crisp dark stencil curl-cutout accents inside the wool crown (true Banksy stencil look!)
    paint.stroke([(1.29, 2.23), (1.35, 2.25), (1.38, 2.20)], 0.012, "iron", 0.021)
    paint.stroke([(1.43, 2.21), (1.48, 2.18), (1.46, 2.13)], 0.012, "iron", 0.021)

    # Long drooping floppy sheep ear sticking cleanly off the back-side of the head
    paint.poly([(1.42, 2.13), (1.56, 2.09), (1.65, 1.98), (1.57, 1.95), (1.44, 2.04)], "iron", 0.021)
    paint.poly([(1.46, 2.09), (1.54, 2.06), (1.59, 1.99), (1.54, 1.98)], "chalk", 0.022)

    # Street-artist bandana tied across the neck/jaw with trailing knot ends kicking back!
    paint.poly([(1.22, 1.98), (1.46, 1.95), (1.49, 1.88), (1.29, 1.89)], "chalk", 0.020)
    paint.poly([(1.46, 1.94), (1.63, 1.97), (1.61, 1.92), (1.47, 1.90)], "chalk", 0.019)
    paint.stroke([(1.27, 1.94), (1.43, 1.92)], 0.010, "iron", 0.021)

    # 8. THE COLOURFUL BOUQUET OF FLOWERS (bold vivid colour burst held in the cocked-back right hand!)
    # Conical cream paper wrapper gripped at (1.90, 2.05), fanning up-right
    paint.poly([(1.83, 1.97), (1.96, 1.98), (2.12, 2.14), (1.95, 2.25)], "paper", 0.019)
    paint.poly([(1.90, 2.00), (1.97, 2.00), (2.10, 2.14), (2.02, 2.18)], "paper-aged", 0.020)
    # Gripping dark sheep hoof-hand wrapped around the bouquet waist
    paint.poly([(1.83, 2.02), (1.95, 2.02), (1.96, 2.10), (1.84, 2.10)], "iron", 0.022)
    paint.stroke([(1.85, 2.06), (1.94, 2.06)], 0.011, "chalk", 0.023)
    # Red tie ribbon + dangling tails
    paint.stroke([(1.91, 2.07), (2.01, 2.14)], 0.018, "poster-red", 0.023)
    paint.stroke([(1.97, 2.09), (2.06, 2.02)], 0.014, "poster-red", 0.022)

    # Lush green leafy stems fanning dramatically up-right
    stems = [
        [(1.97, 2.14), (2.07, 2.38)],
        [(2.00, 2.14), (2.18, 2.30)],
        [(2.02, 2.13), (2.29, 2.38)],
        [(2.03, 2.12), (2.34, 2.22)],
        [(2.04, 2.10), (2.24, 2.11)],
    ]
    for st in stems:
        paint.stroke(st, 0.017, "stem", 0.021)
    leaves = [
        (2.01, 2.28, 0.068, 0.028, 58.0, "leaf"),
        (2.15, 2.38, 0.072, 0.028, 34.0, "leaf"),
        (2.29, 2.30, 0.070, 0.028, 15.0, "leaf"),
        (2.21, 2.14, 0.068, 0.028, -12.0, "leaf"),
        (2.10, 2.20, 0.060, 0.025, 42.0, "stem"),
        (2.31, 2.14, 0.060, 0.025, -20.0, "leaf"),
    ]
    for lx, ly, rx, ry, ang, mat in leaves:
        paint.disc(lx, ly, rx, ry, mat, 0.022, sides=6, rot_deg=ang)

    # Vibrant multi-colour stylized flowers bursting from the bouquet!
    flowers = [
        # (cx, cy, outer_r, petal_col, center_col, center_r)
        (2.18, 2.29, 0.084, "poster-red", "poster-gold", 0.028),
        (2.06, 2.38, 0.074, "poster-gold", "ink", 0.025),
        (2.32, 2.23, 0.074, "poster-violet", "chalk", 0.025),
        (2.28, 2.38, 0.066, "poster-red", "poster-gold", 0.022),
        (2.14, 2.15, 0.060, "poster-teal", "chalk", 0.020),
    ]
    for fx, fy, fr, pcol, ccol, cr in flowers:
        # 5-petal stylized flower rosette
        for k in range(5):
            a = math.radians(k * 72.0 + 18.0)
            px = fx + fr * 0.48 * math.cos(a)
            py = fy + fr * 0.48 * math.sin(a)
            paint.disc(px, py, fr * 0.48, fr * 0.42, pcol, 0.024, sides=6, rot_deg=math.degrees(a))
        paint.disc(fx, fy, cr, cr, ccol, 0.026, sides=6)

    # A couple trailing loose petals floating in mid-air to sell the throwing motion
    paint.disc(2.40, 2.33, 0.025, 0.015, "poster-red", 0.024, sides=5, rot_deg=25.0)
    paint.disc(2.19, 2.45, 0.023, 0.014, "poster-gold", 0.024, sides=5, rot_deg=-18.0)
    paint.disc(2.38, 2.14, 0.022, 0.013, "poster-violet", 0.024, sides=5, rot_deg=40.0)


def stencil_paws(paint: Stencil) -> None:
    """The second mural's thrower: Paws, his ears up and every whisker in place, hurling a ball of
    yarn whose loose end trails behind it."""
    # Long tail curling up behind the hoodie hem, its tip in chalk.
    paint.stroke([(1.72, 1.47), (1.90, 1.44), (2.05, 1.52), (2.12, 1.68), (2.06, 1.82)], 0.062, "iron", 0.013)
    paint.stroke([(2.10, 1.74), (2.05, 1.84)], 0.050, "chalk", 0.017)
    # Aiming paw, pointing left, with its toes.
    paint.disc(1.015, 1.805, 0.066, 0.050, "iron", 0.0165, sides=8)
    for dy in (-0.018, 0.004, 0.026):
        paint.stroke([(0.955, 1.802 + dy), (0.988, 1.804 + dy)], 0.009, "chalk", 0.019)

    # Pushed-back hood, then the head: a broad cat's face seen three-quarters, chin over the knee.
    paint.poly([(1.44, 1.90), (1.64, 1.96), (1.61, 2.10), (1.44, 2.07)], "iron", 0.016)
    paint.poly(
        [(1.10, 2.03), (1.13, 2.14), (1.20, 2.23), (1.33, 2.27), (1.46, 2.23), (1.53, 2.12), (1.50, 1.99), (1.38, 1.92), (1.21, 1.93)],
        "iron",
        0.017,
    )
    # Two tall ears, their insides cut out in chalk.
    paint.poly([(1.14, 2.16), (1.15, 2.43), (1.31, 2.26)], "iron", 0.0172)
    paint.poly([(1.175, 2.22), (1.175, 2.36), (1.255, 2.27)], "chalk", 0.0195)
    paint.poly([(1.36, 2.26), (1.54, 2.42), (1.53, 2.13)], "iron", 0.0172)
    paint.poly([(1.415, 2.265), (1.505, 2.345), (1.500, 2.19)], "chalk", 0.0195)
    # Tabby stripes on the brow.
    for x0, x1 in ((1.255, 1.245), (1.315, 1.315), (1.375, 1.385)):
        paint.stroke([(x0, 2.245), (x1, 2.185)], 0.014, "chalk", 0.0195)
    # Eyes: bright, slit, and set on the throw.
    paint.poly([(1.165, 2.115), (1.215, 2.150), (1.255, 2.110), (1.205, 2.090)], "chalk", 0.0195)
    paint.poly([(1.325, 2.110), (1.375, 2.150), (1.425, 2.115), (1.375, 2.090)], "chalk", 0.0195)
    paint.poly([(1.198, 2.140), (1.210, 2.140), (1.212, 2.096), (1.200, 2.096)], "iron", 0.021)
    paint.poly([(1.364, 2.140), (1.378, 2.140), (1.378, 2.096), (1.364, 2.096)], "iron", 0.021)
    # Muzzle in chalk, a small nose and a determined mouth.
    paint.poly([(1.175, 2.045), (1.265, 2.075), (1.355, 2.045), (1.345, 1.970), (1.265, 1.945), (1.185, 1.970)], "chalk", 0.0195)
    paint.poly([(1.235, 2.060), (1.295, 2.060), (1.265, 2.025)], "poster-red", 0.021)
    paint.stroke([(1.265, 2.028), (1.265, 2.000)], 0.009, "iron", 0.021)
    paint.stroke([(1.215, 1.988), (1.265, 2.000), (1.315, 1.988)], 0.009, "iron", 0.021)
    # The whiskers: three a side, long and exactly where they should be.
    for y0, y1 in ((2.035, 2.085), (2.015, 2.022), (1.995, 1.958)):
        paint.stroke([(1.185, y0), (0.945, y1)], 0.011, "chalk", 0.022)
        paint.stroke([(1.345, y0), (1.615, y1)], 0.011, "chalk", 0.022)

    # The ball of yarn in the cocked-back paw, wound this way and that.
    cx, cy, r = 2.02, 2.20, 0.165
    paint.disc(cx, cy, r, r, "poster-red", 0.020, sides=14)
    for rot, off in ((28.0, -0.055), (28.0, 0.000), (28.0, 0.055), (-52.0, -0.075), (-52.0, 0.075)):
        a = math.radians(rot)
        half = math.sqrt(max(0.0, r * r - off * off)) * 0.90
        mx, my = cx - math.sin(a) * off, cy + math.cos(a) * off
        paint.stroke(
            [(mx - math.cos(a) * half, my - math.sin(a) * half), (mx + math.cos(a) * half, my + math.sin(a) * half)],
            0.013,
            "chalk" if rot > 0 else "ink",
            0.0215 if rot > 0 else 0.0225,
        )
    paint.disc(1.905, 2.075, 0.066, 0.056, "iron", 0.0235, sides=8, rot_deg=35.0)
    for dx, dy in ((-0.012, 0.030), (0.016, 0.022), (0.036, 0.002)):
        paint.disc(1.905 + dx, 2.075 + dy, 0.012, 0.010, "chalk", 0.0245, sides=6)
    # Its loose end, trailing back over his shoulder and down the wall.
    paint.stroke(
        [(2.17, 2.14), (2.28, 2.07), (2.33, 1.93), (2.25, 1.80), (2.30, 1.64), (2.24, 1.46), (2.31, 1.30), (2.27, 1.16)],
        0.017,
        "poster-red",
        0.020,
    )


def build_hit_mural(room: Room) -> None:
    """`hit_mural`: Banksy-style stencil graffiti mural on the alley's main brick wall
    (x = 0.90 .. 2.38, y = 0.88 .. 2.42) — a woolly street-artist sheep in the iconic
    Flower Thrower lunge silhouette, leaning forward-left with its right arm cocked back to
    hurl a vibrant colourful bouquet of flowers. `hit_mural-paws` is what is painted over it in
    Act 2, in the same place: Paws in the same lunge, throwing a ball of yarn. The game draws the
    one whose hotspot is in the room."""
    for name, thrower in (("mural", stencil_sheep), ("mural-paws", stencil_paws)):
        mural = room.body()
        paint = Stencil(mural, BACK)
        stencil_lunge(paint)
        thrower(paint)
        obj = mural.finish(name)
        room.hotspot(name, obj, strict=False)


# -------------------------------------------------------------------------------------------------
# Main Entrypoint
# -------------------------------------------------------------------------------------------------


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("alley", COLOURS, content=CONTENT)
    body = room.body()

    build_ground(room, body)
    build_pub_wall_and_windows(room, body)
    build_fire_escape(body)
    build_kegs_and_crate(body)
    build_alley_mouth_and_street(body)
    build_closed_set_enclosure(body)
    body.finish("alley-set")

    build_hit_door(room)
    build_hit_lamp(room)
    build_hit_bins(room)
    build_hit_poster(room)
    build_hit_mural(room)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        folder = os.path.abspath(args.previews)
        murals = {name: bpy.data.objects[name] for name in ("mural", "mural-paws")}
        # The wall as Act 2's portrait leaves it, then as it starts.
        murals["mural"].hide_render = True
        room.previews(folder)
        os.replace(os.path.join(folder, "scene.png"), os.path.join(folder, "scene-portrait.png"))
        murals["mural"].hide_render, murals["mural-paws"].hide_render = False, True
        render(os.path.join(folder, "scene.png"), bpy.data.objects["cam_main"], SCENE_WIDTH, SCENE_HEIGHT)


if __name__ == "__main__":
    main()
