"""Bark Anthony's flat (`scene/bark-flat`): Act 3 ("Framed"), the flashy-but-messy pop-star flat
where Paws and the detectives find a notepad covered in yellow stains of half-written songs (the motive for
Bark secretly keeping the Song Master) and question Bark's stolen band.

Layout (metres, one view through `cam_main`, closed set per #232):
- Left back wall: lacquered penthouse entry door (`hit_door` with `leaf_door` & `spawn_door`).
- Left-centre: retro-glam Smeg-style fridge, shut (`hit_fridge-closed`) until the player opens it;
  then swung wide open (`hit_fridge`), glowing inside and spilling cheese across the floor.
- Centre back wall: Bark Anthony's ego shrine of framed gold discs and a sculpted pop-art concert
  poster (`hit_posters`), above a big tufted velvet pop-star sofa.
- Centre foreground: walnut-and-brass coffee table holding the yellow-stained songwriting notepad
  (`hit_notepad`), surrounded by scattered cheese rinds and crumpled wrappers.
- Centre-right against back wall: luxury velvet-and-gold VIP dog bed (`hit_dog-bed`).
- Under the window: a column radiator with a pair of handcuffs, one cuff locked round its pipe,
  the other hanging open and cheesy (`hit_handcuffs`, Act 3).
- Right half: spacious rehearsal corner with penthouse dusk window (pleated curtains & multi-layer
  depth-ramp skyline), sculpted egg-box studio acoustic foam panels, contoured electric guitar,
  vintage guitar amp stack, trapezoidal stage monitor, vintage chrome mic stand, and clear floor
  space for up to four band members plus the player.

    blender -b --factory-startup --python art/blender/bark-flat.py -- \\
        --out frontend/public/models/scenes/bark-flat.glb \\
        [--previews docs/screenshots/blender/bark-flat]

Built from scratch every run, in glTF axes, metres, through `cam_main` (lib/scene.py).
"""

import math
import re
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Euler, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.scene import FRONT, UP, Room

# STYLE.md indie-dusk palette: muted violet-greys, warm amber/gold light, crimson & teal accents,
# and Bark Anthony's own coat/leather tones (rival.py). Glow material names (`lamp-inner`,
# `window-glow`, `bulb`, `neon`, `lamp-amber`) match frontend/src/presentation/three3d/look.ts.
COLOURS = {
    # Floorboards, velvet rug & rehearsal mat
    "boards": "#3C3130",
    "boards-alt": "#352B2B",
    "boards-warm": "#443734",
    "board-seams": "#241D1E",
    "rug-main": "#783338",
    "rug-border": "#562429",
    "rug-gold": "#C99A54",
    "rug-teal": "#5FA39A",
    "rehearsal-mat": "#26272E",
    "mat-edge": "#C99A54",
    # Walls, wainscoting & cornice
    "wall": "#4E475C",
    "wall-stripe": "#474054",
    "wall-side": "#423C4F",
    "wall-side-stripe": "#3C3648",
    "wainscot": "#2A2630",
    "wainscot-inset": "#211E27",
    "rail": "#C99A54",
    "skirting": "#1C1D22",
    "cornice": "#1C1D22",
    "cornice-mid": "#2A2630",
    "cornice-gold": "#E3C58A",
    # Entrance door (`hit_door` / `leaf_door`)
    "door-frame": "#2A1C1A",
    "door-leaf": "#26272E",
    "door-panel": "#34363F",
    "mat": "#3A3446",
    # Gold discs, brass hardware & posters (`hit_posters`)
    "gold": "#E3C58A",
    "brass": "#C99A54",
    "brass-dark": "#8F703E",
    "poster-bg": "#24222D",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "poster-teal": "#5FA39A",
    # Bark Anthony portrait tones (matching rival.py)
    "bark-fur": "#C98A6C",
    "bark-muzzle": "#A86E54",
    "bark-ears": "#6E4038",
    "bark-quiff": "#5A332D",
    "bark-jacket": "#3A3C46",
    "bark-shirt": "#D9CDB4",
    # Open fridge (`hit_fridge`) & cheese everywhere
    "fridge": "#D6CEC2",
    "fridge-shade": "#B6AEA2",
    "fridge-teal": "#5FA39A",
    "fridge-inner": "#E8E4DC",
    "lamp-inner": "#FFE3A0",
    "lamp-amber": "#C99A54",
    "cheese": "#E8B566",
    "cheese-pale": "#E3C58A",
    "cheese-hole": "#B8823B",
    "cheese-rind": "#C97A3E",
    "cheese-red-wax": "#C8483B",
    "paper": "#E6DEC8",
    "paper-shade": "#CFC5AE",
    "foil": "#A9A6B2",
    "ink": "#2A1C1A",
    "pencil": "#C99A54",
    "eraser": "#C86B64",
    # Sofa, coffee table & dog bed (`hit_dog-bed`)
    "sofa": "#6E343D",
    "sofa-cushion": "#7E3C46",
    "sofa-dark": "#4C232B",
    "throw-teal": "#5FA39A",
    "throw-teal-dark": "#47817A",
    "wood-dark": "#33251D",
    "wood-mid": "#6E4628",
    "wood-warm": "#8A5A34",
    "dog-bed": "#7A343B",
    "dog-cushion": "#D9CDB4",
    "bone": "#E8E4DC",
    # Window onto dusk city, rehearsal corner & lights
    "window-frame": "#2A1C1A",
    "dusk": "#2E3A52",
    "dusk-mid": "#494B63",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "skyline": "#4A4A5E",
    "window-glow": "#E8B566",
    "curtain": "#3A3446",
    "foam": "#2B2A34",
    "foam-light": "#3A3946",
    "amp-cab": "#26272E",
    "amp-grille": "#5E5A62",
    "iron": "#26272E",
    "steel": "#8E8B98",
    "steel-light": "#C2BEC9",
    "bulb": "#FFE3A0",
    "neon": "#E3C58A",
    "leaf": "#3E5E44",
    "stem": "#2F4A36",
    "guitar-red": "#C8483B",
    "guitar-teal": "#5FA39A",
    "radiator": "#D9D2C4",
    "radiator-shade": "#A89F92",
    # Star flat (Act 4, Paws's own place): his portrait, milk, the cat bed
    "paws-fur": "#D88A4A",
    "paws-stripe": "#B86A34",
    "paws-muzzle": "#EBC9A4",
    "paws-nose": "#9E5A5A",
    "paws-ear": "#B97A6E",
    "paws-scarf": "#B96F7C",
    "milk": "#F4EFE6",
    "milk-cap": "#5FA39A",
    "yarn": "#B96F7C",
    "glass": "#CFE3EA",
}

#: Fallback layout metadata used until Annie exports frontend/src/content/rooms/bark-flat.json.
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/bark-flat",
    "label": "PUNLAND · BARK ANTHONY'S FLAT",
    "place": {"verb": "In", "name": "Bark Anthony's Flat"},
    "start": {"x": -3.15, "z": -0.68},
    "walkable": [
        {"x": -3.90, "z": -2.20},
        {"x": 4.10, "z": -2.20},
        {"x": 3.50, "z": 0.0},
        {"x": -3.50, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -4.00, "z": -2.05}},
        {"id": "fridge-closed", "target": {"node": "fridge-closed"}, "walkTo": {"x": -2.55, "z": -1.80}},
        {"id": "fridge", "target": {"node": "fridge"}, "walkTo": {"x": -2.55, "z": -1.80}},
        {"id": "posters", "target": {"node": "posters"}, "walkTo": {"x": -0.60, "z": -0.70}},
        {"id": "notepad", "target": {"node": "notepad"}, "walkTo": {"x": -0.60, "z": -0.70}},
        {"id": "dog-bed", "target": {"node": "dog-bed"}, "walkTo": {"x": 0.98, "z": -1.95}},
        {"id": "handcuffs", "target": {"node": "handcuffs"}, "walkTo": {"x": 2.25, "z": -2.05}},
        # Preview close-up placements in the rehearsal corner (proves closed set #232).
        {
            "id": "rival",
            "target": {"entity": "rival", "at": {"x": 2.45, "z": -1.85}},
            "walkTo": {"x": 1.30, "z": -1.15},
        },
        {
            "id": "tina-turnip",
            "target": {"entity": "tina-turnip", "at": {"x": 3.35, "z": -1.30}},
            "walkTo": {"x": 2.05, "z": -0.85},
        },
    ],
}

#: The star flat (Act 4): the same penthouse once Paws lives in it. Built from this script into
#: scenes/star-flat.glb (an --out named star-flat*): his portrait and name on the walls, a closed
#: fridge full of milk, a cat bed, no cheese anywhere, no handcuffs on the radiator.
STAR = False

#: Fallback layout for the star flat.
STAR_CONTENT = {
    **DEFAULT_CONTENT,
    "model": "scene/star-flat",
    "label": "PUNLAND · THE STAR FLAT",
    "place": {"verb": "In", "name": "the Star Flat"},
    "hotspots": [
        h
        if h["id"] != "dog-bed"
        else {"id": "cat-bed", "target": {"node": "cat-bed"}, "walkTo": {"x": 0.98, "z": -1.95}}
        for h in DEFAULT_CONTENT["hotspots"]
        if h["id"] != "handcuffs"
    ]
    + [{"id": "guitar-case", "target": {"node": "guitar-case"}, "walkTo": {"x": 2.10, "z": -1.95}}],
}


def protagonist_name() -> str:
    """The protagonist's name, read from frontend/src/content/protagonist.ts (its one home)."""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "..", "..", "frontend", "src", "content", "protagonist.ts")
    with open(path, encoding="utf-8") as fh:
        found = re.search(r"name:\s*'([^']+)'", fh.read())
    return found.group(1) if found else "THE STAR"


#: Back wall face in glTF metres; visible width at this depth is about +-5.03 m.
WALL_Z = -3.45
#: Closed-set side walls: past Room.sides(WALL_Z) (~+-8.03 m). Left wall stays far enough left
#: that its shadow under the upper-left key light falls outside cam_main's view; right wall sits
#: right past MARGIN so band close-ups feel like a real penthouse room, not a cavernous hall.
WALL_LEFT, WALL_RIGHT = -9.8, 8.20
#: Wall top height: tall enough that close-ups see zero sky, with no ceiling slab over the room
#: so the upper-left key light throws crisp flat shadows across the room (STYLE.md).
WALL_TOP = 6.30
#: Architectural rail & cornice heights.
RAIL_Y = 1.02
SKIRT_Y = 0.14
CORNICE_Y = 3.55
PIC_RAIL_Y = 3.28


# ---------------------------------------------------------------------------
# BMesh sculpting helpers (glTF axes: +X right, +Y up, +Z toward camera)
# ---------------------------------------------------------------------------


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    *,
    smooth: bool = False,
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    valid = [f for f in faces if f.is_valid]
    slot = _slot(body, part)
    for f in valid:
        f.material_index = slot
        f.smooth = smooth
    if recalc and valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)
    return valid


def _rot_verts(
    verts: Sequence[bmesh.types.BMVert],
    rot_xyz: tuple[float, float, float],
    pivot: Point,
) -> None:
    if rot_xyz == (0.0, 0.0, 0.0):
        return
    rx, ry, rz = (math.radians(a) for a in rot_xyz)
    mat = Euler((rx, ry, rz), "XYZ").to_matrix()
    piv = Vector(pivot)
    for v in verts:
        g = Vector((v.co.x, v.co.z, -v.co.y))
        g = piv + mat @ (g - piv)
        v.co = blender(tuple(g))


def add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    bevel: float = 0.0,
    segs: int = 1,
    smooth: bool = False,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    bm = body.bm
    before = set(bm.faces)
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(p)) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    if bevel > 0.0:
        max_b = 0.45 * min(x1 - x0, y1 - y0, z1 - z0)
        off = min(bevel, max_b)
        if off > 1e-6:
            edges = list({e for f in faces for e in f.edges})
            bmesh.ops.bevel(
                bm,
                geom=edges,
                offset=off,
                offset_type="OFFSET",
                segments=segs,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
    new_faces = [f for f in bm.faces if f not in before and f.is_valid]
    if rot_xyz != (0.0, 0.0, 0.0):
        piv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
        new_verts = list({v for f in new_faces for v in f.verts})
        _rot_verts(new_verts, rot_xyz, piv)
    _paint(body, new_faces, part, smooth=smooth)


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    prof: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 14,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = True,
    scale_z: float = 1.0,
) -> None:
    bm = body.bm
    rings = [
        [
            bm.verts.new(
                blender((cx + r * math.cos(2 * math.pi * k / sides), y, cz + r * scale_z * math.sin(2 * math.pi * k / sides)))
            )
            for k in range(sides)
        ]
        for y, r in prof
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_bottom:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_top:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_lathe_axis(
    body: Body,
    origin: Point,
    prof: Sequence[tuple[float, float]],
    part: str,
    *,
    axis: str = "x",
    sides: int = 12,
    smooth: bool = True,
) -> None:
    """Revolves `(offset_along_axis, radius)` around `'x'` or `'z'`."""
    ox, oy, oz = origin
    bm = body.bm
    rings = []
    for pos, rad in prof:
        r = max(1e-4, rad)
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            c, s = r * math.cos(a), r * math.sin(a)
            if axis == "x":
                p = (ox + pos, oy + c, oz + s)
            else:
                p = (ox + c, oy + s, oz + pos)
            ring.append(bm.verts.new(blender(p)))
        rings.append(ring)
    faces = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_disc_z(
    body: Body,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    radius: float,
    part: str,
    *,
    sides: int = 20,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> None:
    bm = body.bm
    back = [
        bm.verts.new(blender((cx + radius * math.cos(2 * math.pi * k / sides), cy + radius * math.sin(2 * math.pi * k / sides), z0)))
        for k in range(sides)
    ]
    front = [
        bm.verts.new(blender((cx + radius * math.cos(2 * math.pi * k / sides), cy + radius * math.sin(2 * math.pi * k / sides), z1)))
        for k in range(sides)
    ]
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((back[k], back[j], front[j], front[k])))
    faces.append(bm.faces.new(list(reversed(back))))
    faces.append(bm.faces.new(front))
    if rot_xyz != (0.0, 0.0, 0.0):
        piv = pivot if pivot is not None else (cx, cy, 0.5 * (z0 + z1))
        _rot_verts(back + front, rot_xyz, piv)
    _paint(body, faces, part, smooth=False)


def add_prism_y(
    body: Body,
    pts_xz: Sequence[tuple[float, float]],
    y0: float,
    y1: float,
    part: str,
    *,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> None:
    bm = body.bm
    bot = [bm.verts.new(blender((x, y0, z))) for x, z in pts_xz]
    top = [bm.verts.new(blender((x, y1, z))) for x, z in pts_xz]
    n = len(pts_xz)
    faces = []
    for k in range(n):
        j = (k + 1) % n
        faces.append(bm.faces.new((bot[k], bot[j], top[j], top[k])))
    faces.append(bm.faces.new(list(reversed(bot))))
    faces.append(bm.faces.new(top))
    if rot_xyz != (0.0, 0.0, 0.0):
        piv = pivot if pivot is not None else (
            sum(x for x, _ in pts_xz) / n,
            0.5 * (y0 + y1),
            sum(z for _, z in pts_xz) / n,
        )
        _rot_verts(bot + top, rot_xyz, piv)
    _paint(body, faces, part, smooth=False)


def add_prism_z(
    body: Body,
    pts_xy: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
    *,
    bevel: float = 0.0,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> None:
    """Extrudes a 2D XY polygon along Z from `z0` to `z1` (for angular reliefs, guitars, plaques)."""
    bm = body.bm
    before = set(bm.faces)
    back = [bm.verts.new(blender((x, y, z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in pts_xy]
    n = len(pts_xy)
    faces = []
    for k in range(n):
        j = (k + 1) % n
        faces.append(bm.faces.new((back[k], back[j], front[j], front[k])))
    faces.append(bm.faces.new(list(reversed(back))))
    faces.append(bm.faces.new(front))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if bevel > 0.0:
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel,
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    new_faces = [f for f in bm.faces if f not in before and f.is_valid]
    if rot_xyz != (0.0, 0.0, 0.0):
        piv = pivot if pivot is not None else (
            sum(x for x, _ in pts_xy) / n,
            sum(y for _, y in pts_xy) / n,
            0.5 * (z0 + z1),
        )
        new_verts = list({v for f in new_faces for v in f.verts})
        _rot_verts(new_verts, rot_xyz, piv)
    _paint(body, new_faces, part, smooth=False)


def add_tube(
    body: Body,
    pts: Sequence[Point],
    radii: Sequence[float] | float,
    part: str,
    *,
    sides: int = 8,
    smooth: bool = True,
) -> None:
    bm = body.bm
    vecs = [Vector(p) for p in pts]
    rlist = [radii] * len(vecs) if isinstance(radii, (int, float)) else list(radii)
    rings = []
    prev_u: Vector | None = None
    for i, (p, r) in enumerate(zip(vecs, rlist, strict=True)):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        if prev_u is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.88 else Vector((1, 0, 0))
            u = t.cross(ref).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            u = u.normalized() if u.length > 1e-6 else t.cross(Vector((0, 1, 0))).normalized()
        prev_u = u
        v = t.cross(u).normalized()
        rings.append([
            bm.verts.new(
                blender(tuple(p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r))
            )
            for k in range(sides)
        ])
    faces = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_ellipsoid(
    body: Body,
    c: Point,
    r: tuple[float, float, float],
    part: str,
    *,
    segs: int = 10,
    rings: int = 5,
    smooth: bool = True,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    cx, cy, cz = c
    rx, ry, rz = r
    bm = body.bm
    bot = bm.verts.new(blender((cx, cy - ry, cz)))
    top = bm.verts.new(blender((cx, cy + ry, cz)))
    lat = []
    for ir in range(1, rings):
        phi = -0.5 * math.pi + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        lat.append([
            bm.verts.new(
                blender((cx + rx * cp * math.cos(2 * math.pi * i / segs), cy + ry * sp, cz + rz * cp * math.sin(2 * math.pi * i / segs)))
            )
            for i in range(segs)
        ])
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bot, lat[0][j], lat[0][i])))
    for r0, r1 in zip(lat[:-1], lat[1:], strict=False):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat[-1][i], lat[-1][j], top)))
    if rot_xyz != (0.0, 0.0, 0.0):
        all_verts = [bot, top] + [v for row in lat for v in row]
        _rot_verts(all_verts, rot_xyz, c)
    _paint(body, faces, part, smooth=smooth)


def add_solid_sheet(
    body: Body,
    grid_o: Sequence[Sequence[Point]],
    grid_i: Sequence[Sequence[Point]],
    part: str,
    *,
    smooth: bool = True,
) -> None:
    """Watertight solid sculpted cloth/leaf/drape sheet from outer & inner (rows x cols) grids."""
    bm = body.bm
    rows = len(grid_o)
    cols = len(grid_o[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in grid_o]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in grid_i]
    faces = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            faces.append(bm.faces.new((vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c])))
            faces.append(bm.faces.new((vi[r][c], vi[r + 1][c], vi[r + 1][c + 1], vi[r][c + 1])))
    # Perimeter edge stitch
    for c in range(cols - 1):
        faces.append(bm.faces.new((vo[0][c], vi[0][c], vi[0][c + 1], vo[0][c + 1])))
        faces.append(bm.faces.new((vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c])))
    for r in range(rows - 1):
        faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
        faces.append(bm.faces.new((vo[r][-1], vi[r][-1], vi[r + 1][-1], vo[r + 1][-1])))
    _paint(body, faces, part, smooth=smooth)


def add_loft(
    body: Body,
    rings_pts: Sequence[Sequence[Point]],
    part: str,
    *,
    closed_u: bool = True,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> None:
    """Lofts a sequence of point rings into a closed watertight mesh."""
    bm = body.bm
    rings = [[bm.verts.new(blender(p)) for p in ring] for ring in rings_pts]
    n = len(rings[0])
    faces = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        lim = n if closed_u else n - 1
        for k in range(lim):
            j = (k + 1) % n
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if closed_u and cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if closed_u and cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_eggbox_tile(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    size: float,
    part_base: str,
    part_cone: str,
    *,
    normal_axis: str = "+z",
    grid: int = 3,
    depth: float = 0.042,
) -> None:
    """Sculpted studio acoustic egg-box foam tile: backing slab + `grid x grid` truncated pyramids."""
    bm = body.bm
    half = size * 0.5
    base_t = 0.014
    cell = (size - 0.022) / grid
    inset = cell * 0.08
    top_half = cell * 0.16

    def to_world(u: float, v: float, w: float) -> Point:
        if normal_axis == "+z":
            return (cx + u, cy + v, cz + w)
        if normal_axis == "-z":
            return (cx - u, cy + v, cz - w)
        if normal_axis == "-x":
            return (cx - w, cy + v, cz + u)
        return (cx + w, cy + v, cz - u)

    def add_frustum(u0: float, v0: float, u1: float, v1: float, w0: float, w1: float, tu0: float, tv0: float, tu1: float, tv1: float, part: str) -> None:
        pts = [
            to_world(u0, v0, w0), to_world(u1, v0, w0), to_world(u1, v1, w0), to_world(u0, v1, w0),
            to_world(tu0, tv0, w1), to_world(tu1, tv0, w1), to_world(tu1, tv1, w1), to_world(tu0, tv1, w1),
        ]
        vs = [bm.verts.new(blender(p)) for p in pts]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
        _paint(body, faces, part, smooth=False, recalc=True)

    add_frustum(-half, -half, half, half, 0.0, base_t, -half, -half, half, half, part_base)
    start = -half + 0.011
    for r in range(grid):
        for c in range(grid):
            u0 = start + c * cell + inset
            u1 = start + (c + 1) * cell - inset
            v0 = start + r * cell + inset
            v1 = start + (r + 1) * cell - inset
            um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
            add_frustum(
                u0, v0, u1, v1, base_t, base_t + depth,
                um - top_half, vm - top_half, um + top_half, vm + top_half,
                part_cone,
            )


def add_potted_palm(
    body: Body,
    px: float,
    pz: float,
    *,
    scale: float = 1.0,
    pot_part: str = "brass",
    rim_part: str = "gold",
) -> None:
    """Turned fluted penthouse planter pot on a 3-legged stand with arching cupped botanical fronds."""
    s = scale
    stand_y = 0.14 * s
    # Three slender dark-walnut stand legs + crossbars
    for k in range(3):
        a = math.radians(25 + 120 * k)
        dx, dz = math.cos(a), math.sin(a)
        add_tube(
            body,
            [(px + dx * 0.19 * s, 0.0, pz + dz * 0.19 * s), (px + dx * 0.165 * s, stand_y + 0.14 * s, pz + dz * 0.165 * s)],
            [0.015 * s, 0.017 * s],
            "wood-dark",
            sides=6,
        )
        add_tube(
            body,
            [(px, stand_y, pz), (px + dx * 0.165 * s, stand_y, pz + dz * 0.165 * s)],
            0.012 * s,
            "wood-dark",
            sides=5,
        )
    # Turned ribbed brass planter pot + top collar + dark soil disc
    pot_y = stand_y + 0.01 * s
    add_lathe(
        body,
        px,
        pz,
        [
            (pot_y, 0.13 * s),
            (pot_y + 0.04 * s, 0.16 * s),
            (pot_y + 0.22 * s, 0.20 * s),
            (pot_y + 0.34 * s, 0.22 * s),
            (pot_y + 0.38 * s, 0.235 * s),
            (pot_y + 0.40 * s, 0.21 * s),
        ],
        pot_part,
        sides=14,
        smooth=True,
    )
    add_lathe(body, px, pz, [(pot_y + 0.33 * s, 0.226 * s), (pot_y + 0.365 * s, 0.238 * s)], rim_part, sides=14, smooth=True)
    add_lathe(body, px, pz, [(pot_y + 0.37 * s, 0.195 * s), (pot_y + 0.385 * s, 0.195 * s)], "wood-dark", sides=10, smooth=False)

    soil_y = pot_y + 0.375 * s
    fronds = (
        (-145.0, 0.78, 0.38, 0.088, "leaf"),
        (-102.0, 0.94, 0.32, 0.092, "stem"),
        (-62.0, 0.84, 0.36, 0.086, "leaf"),
        (-20.0, 0.68, 0.40, 0.084, "leaf"),
        (32.0, 0.74, 0.34, 0.082, "stem"),
        (88.0, 0.86, 0.30, 0.086, "leaf"),
        (148.0, 0.82, 0.36, 0.088, "leaf"),
        (195.0, 0.62, 0.42, 0.082, "stem"),
        (-125.0, 0.56, 0.42, 0.082, "leaf"),
        (55.0, 0.98, 0.22, 0.078, "leaf"),
    )
    for deg, h_leaf, reach, bw, part in fronds:
        a = math.radians(deg)
        dx, dz = math.cos(a), math.sin(a)
        h_l, r_l, b_w = h_leaf * s, reach * s, bw * s
        s0 = Vector((px + dx * 0.03 * s, soil_y, pz + dz * 0.03 * s))
        s1 = Vector((px + dx * (r_l * 0.34), soil_y + h_l * 0.62, pz + dz * (r_l * 0.34)))
        s2 = Vector((px + dx * (r_l * 0.70), soil_y + h_l * 0.96, pz + dz * (r_l * 0.70)))
        s3 = Vector((px + dx * r_l, soil_y + h_l * 0.70, pz + dz * r_l))
        add_tube(body, [tuple(s0), tuple(s1), tuple(s2)], [0.011 * s, 0.008 * s, 0.006 * s], "stem", sides=5, smooth=True)
        side_v = Vector((-dz, 0.0, dx))
        up_n = Vector((0.0, 1.0, 0.0))
        blade_pts = [
            s1,
            s1.lerp(s2, 0.55) + Vector((0, 0.028 * s, 0)),
            s2,
            s2.lerp(s3, 0.55) + Vector((0, 0.014 * s, 0)),
            s3,
        ]
        blade_ws = [0.16, 0.80, 1.00, 0.62, 0.08]
        bo, bi = [], []
        for p, ws in zip(blade_pts, blade_ws, strict=True):
            ro, ri = [], []
            for u in (-1.0, -0.5, 0.0, 0.5, 1.0):
                cup = 0.018 * s * (u * u)
                pt = p + side_v * (u * b_w * ws) + up_n * cup
                ro.append(tuple(pt + up_n * 0.004 * s))
                ri.append(tuple(pt - up_n * 0.004 * s))
            bo.append(ro)
            bi.append(ri)
        add_solid_sheet(body, bo, bi, part, smooth=True)


def add_wall_sconce(
    body: Body,
    at: Point,
    inward: tuple[float, float],
    *,
    scale: float = 1.0,
) -> None:
    """Warm art-deco brass penthouse wall sconce with glowing glass shade (`bulb`)."""
    ox, oy, oz = at
    nx, nz = inward
    # Backplate + extending arm + vertical candle socket + warm tulip globe
    p_wall = (ox, oy, oz)
    p_mid = (ox + nx * 0.09 * scale, oy - 0.02 * scale, oz + nz * 0.09 * scale)
    p_tip = (ox + nx * 0.14 * scale, oy + 0.04 * scale, oz + nz * 0.14 * scale)
    if abs(nx) > 0.5:
        add_lathe_axis(body, (ox, oy, oz), [(0.0, 0.055 * scale), (nx * 0.022 * scale, 0.045 * scale)], "brass", axis="x", sides=10)
    else:
        add_lathe_axis(body, (ox, oy, oz), [(0.0, 0.055 * scale), (nz * 0.022 * scale, 0.045 * scale)], "brass", axis="z", sides=10)
    add_tube(body, [p_wall, p_mid, p_tip], [0.011 * scale, 0.009 * scale, 0.008 * scale], "brass", sides=6)
    add_lathe(
        body,
        p_tip[0],
        p_tip[2],
        [(p_tip[1] - 0.01 * scale, 0.024 * scale), (p_tip[1] + 0.02 * scale, 0.032 * scale)],
        "gold",
        sides=10,
    )
    add_lathe(
        body,
        p_tip[0],
        p_tip[2],
        [
            (p_tip[1] + 0.018 * scale, 0.028 * scale),
            (p_tip[1] + 0.095 * scale, 0.056 * scale),
            (p_tip[1] + 0.155 * scale, 0.046 * scale),
        ],
        "bulb",
        sides=10,
    )


# ---------------------------------------------------------------------------
# Reusable cheese & wrapper helpers (Bark's flat is covered in cheese clues!)
# ---------------------------------------------------------------------------


def add_cheese_wedge(
    body: Body,
    at: Point,
    length: float = 0.22,
    width: float = 0.14,
    height: float = 0.085,
    yaw_deg: float = 0.0,
    tilt_deg: float = 0.0,
    *,
    part: str = "cheese",
    rind: str = "cheese-rind",
) -> None:
    """Triangular Swiss/cheddar wedge with curved-back wax rind and circular dimple holes."""
    if STAR:
        return
    cx, cy, cz = at
    # Slightly curved outer rind arc (5-vertex wedge profile)
    pts = [
        (cx - length * 0.52, cz),
        (cx + length * 0.44, cz - width * 0.50),
        (cx + length * 0.50, cz - width * 0.22),
        (cx + length * 0.50, cz + width * 0.22),
        (cx + length * 0.44, cz + width * 0.50),
    ]
    rot = (0.0, yaw_deg, tilt_deg)
    piv = (cx, cy + height * 0.5, cz)
    add_prism_y(body, pts, cy, cy + height, part, rot_xyz=rot, pivot=piv)
    # Curved wax rind crust along the thick back edge
    rind_pts = [
        (cx + length * 0.40, cz - width * 0.50),
        (cx + length * 0.46, cz - width * 0.51),
        (cx + length * 0.52, cz - width * 0.22),
        (cx + length * 0.52, cz + width * 0.22),
        (cx + length * 0.46, cz + width * 0.51),
        (cx + length * 0.40, cz + width * 0.50),
        (cx + length * 0.45, cz + width * 0.20),
        (cx + length * 0.45, cz - width * 0.20),
    ]
    add_prism_y(body, rind_pts, cy - 0.001, cy + height + 0.002, rind, rot_xyz=rot, pivot=piv)
    # Round/octagonal Swiss cheese eyes on top and cut flank (no clunky square boxes!)
    for hx, hz, hr in (
        (cx + length * 0.14, cz - width * 0.06, width * 0.14),
        (cx - length * 0.08, cz + width * 0.06, width * 0.10),
        (cx + length * 0.24, cz + width * 0.16, width * 0.09),
    ):
        hole_pts = [
            (hx + hr * math.cos(2 * math.pi * k / 7), hz + hr * math.sin(2 * math.pi * k / 7))
            for k in range(7)
        ]
        add_prism_y(body, hole_pts, cy + height - 0.002, cy + height + 0.004, "cheese-hole", rot_xyz=rot, pivot=piv)
    # Side Swiss dimple facing +Z flank
    add_ellipsoid(
        body,
        (cx + length * 0.08, cy + height * 0.52, cz + width * 0.28),
        (length * 0.09, height * 0.22, width * 0.05),
        "cheese-hole",
        segs=7,
        rings=3,
        rot_xyz=rot,
    )


def add_cheese_wheel(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    radius: float = 0.17,
    height: float = 0.10,
    *,
    cut: bool = True,
    wax: str = "cheese-rind",
    yaw_deg: float = 0.0,
) -> None:
    """Beveled round cheese wheel (whole waxed round or Pac-Man notched with sliced-out wedge)."""
    if STAR:
        return
    if not cut:
        add_lathe(
            body,
            cx,
            cz,
            [
                (cy, radius * 0.94),
                (cy + height * 0.14, radius),
                (cy + height * 0.86, radius),
                (cy + height, radius * 0.92),
            ],
            wax,
            sides=14,
            smooth=False,
        )
        add_lathe(
            body,
            cx,
            cz,
            [(cy + height - 0.001, radius * 0.82), (cy + height + 0.006, radius * 0.80)],
            "cheese",
            sides=14,
            smooth=False,
        )
        return
    # Notched wheel: 295-degree arc polygon
    segs = 12
    a0 = math.radians(yaw_deg + 32.0)
    a1 = math.radians(yaw_deg + 328.0)
    pts = [(cx, cz)] + [
        (cx + radius * math.cos(a0 + (a1 - a0) * k / segs), cz + radius * math.sin(a0 + (a1 - a0) * k / segs))
        for k in range(segs + 1)
    ]
    add_prism_y(body, pts, cy, cy + height, "cheese")
    # Continuous curved outer wax rind band
    outer = [
        (cx + radius * 1.03 * math.cos(a0 + (a1 - a0) * k / segs), cz + radius * 1.03 * math.sin(a0 + (a1 - a0) * k / segs))
        for k in range(segs + 1)
    ]
    inner = [
        (cx + radius * 0.92 * math.cos(a1 - (a1 - a0) * k / segs), cz + radius * 0.92 * math.sin(a1 - (a1 - a0) * k / segs))
        for k in range(segs + 1)
    ]
    add_prism_y(body, outer + inner, cy - 0.001, cy + height + 0.002, wax)


def add_cheese_rind(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    radius: float = 0.11,
    yaw_deg: float = 0.0,
    wax: str = "cheese-rind",
) -> None:
    """Crescent-shaped discarded cheese rind lying on the floor or furniture."""
    if STAR:
        return
    a0 = math.radians(yaw_deg - 48.0)
    a1 = math.radians(yaw_deg + 48.0)
    steps = 5
    outer = [
        (cx + radius * math.cos(a0 + (a1 - a0) * k / steps), cz + radius * math.sin(a0 + (a1 - a0) * k / steps))
        for k in range(steps + 1)
    ]
    inner = [
        (cx + radius * 0.72 * math.cos(a1 - (a1 - a0) * k / steps), cz + radius * 0.72 * math.sin(a1 - (a1 - a0) * k / steps))
        for k in range(steps + 1)
    ]
    add_prism_y(body, outer + inner, cy, cy + 0.022, wax)
    inner2 = [
        (cx + radius * 0.62 * math.cos(a1 - (a1 - a0) * k / steps), cz + radius * 0.62 * math.sin(a1 - (a1 - a0) * k / steps))
        for k in range(steps + 1)
    ]
    add_prism_y(body, list(reversed(inner)) + inner2, cy, cy + 0.016, "cheese-pale")


def add_wrapper(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    size: float = 0.14,
    yaw_deg: float = 0.0,
    part: str = "paper",
) -> None:
    """Angular crumpled wax-paper or silver-foil cheese wrapper."""
    if STAR:
        return
    s = size
    pts = [
        (cx - 0.55 * s, cz - 0.35 * s),
        (cx + 0.15 * s, cz - 0.52 * s),
        (cx + 0.60 * s, cz - 0.12 * s),
        (cx + 0.38 * s, cz + 0.48 * s),
        (cx - 0.28 * s, cz + 0.42 * s),
        (cx - 0.62 * s, cz + 0.08 * s),
    ]
    add_prism_y(body, pts, cy, cy + 0.010, part, rot_xyz=(0.0, yaw_deg, 0.0), pivot=(cx, cy, cz))
    # Crumpled faceted peak
    peak_pts = [
        (cx - 0.28 * s, cz - 0.16 * s),
        (cx + 0.24 * s, cz - 0.22 * s),
        (cx + 0.30 * s, cz + 0.18 * s),
        (cx - 0.18 * s, cz + 0.24 * s),
    ]
    add_prism_y(
        body,
        peak_pts,
        cy + 0.008,
        cy + 0.036,
        part if part != "paper" else "paper-shade",
        rot_xyz=(14.0, yaw_deg + 24.0, -11.0),
        pivot=(cx, cy + 0.02, cz),
    )


def milk_bottle(body: Body, x: float, y: float, z: float, scale: float = 1.0) -> None:
    """A glass milk bottle standing at (x, y, z): white body, narrow neck, teal foil cap."""
    k = scale
    add_lathe(body, x, z, [(y, 0.042 * k), (y + 0.15 * k, 0.042 * k), (y + 0.20 * k, 0.022 * k), (y + 0.225 * k, 0.022 * k)], "milk", sides=10)
    add_lathe(body, x, z, [(y + 0.222 * k, 0.025 * k), (y + 0.248 * k, 0.025 * k)], "milk-cap", sides=10)


def add_electric_guitar(
    body: Body,
    gx: float,
    gy: float,
    gz: float,
    *,
    body_part: str = "guitar-red",
    guard_part: str = "gold",
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    wall_hanger: bool = True,
) -> None:
    """Contoured double-cutaway pop-star electric guitar (sculpted polygon silhouette, pickguard,
    twin humbuckers, chrome bridge, knobs, fretboard with inlays, angled headstock & tuning pegs)."""
    piv = (gx, gy, gz + 0.03)
    # Contoured 18-point double-cutaway Strat/SG-inspired silhouette (local XY around gy)
    body_poly = [
        (gx - 0.04, gy - 0.31),
        (gx + 0.06, gy - 0.31),
        (gx + 0.15, gy - 0.26),
        (gx + 0.175, gy - 0.17),
        (gx + 0.145, gy - 0.09),
        (gx + 0.105, gy - 0.03),
        (gx + 0.145, gy + 0.04),
        (gx + 0.125, gy + 0.095),
        (gx + 0.085, gy + 0.085),
        (gx + 0.045, gy + 0.025),
        (gx - 0.045, gy + 0.025),
        (gx - 0.095, gy + 0.115),
        (gx - 0.145, gy + 0.105),
        (gx - 0.155, gy + 0.035),
        (gx - 0.115, gy - 0.045),
        (gx - 0.165, gy - 0.13),
        (gx - 0.17, gy - 0.22),
        (gx - 0.125, gy - 0.285),
    ]
    add_prism_z(body, body_poly, gz, gz + 0.048, body_part, bevel=0.008, rot_xyz=rot_xyz, pivot=piv)
    # Contoured pickguard matching waist & horn
    guard_poly = [
        (gx - 0.09, gy - 0.24),
        (gx + 0.09, gy - 0.23),
        (gx + 0.11, gy - 0.13),
        (gx + 0.06, gy - 0.03),
        (gx + 0.095, gy + 0.045),
        (gx + 0.04, gy + 0.025),
        (gx - 0.04, gy + 0.025),
        (gx - 0.105, gy + 0.06),
        (gx - 0.085, gy - 0.05),
        (gx - 0.115, gy - 0.16),
    ]
    add_prism_z(body, guard_poly, gz + 0.046, gz + 0.054, guard_part, rot_xyz=rot_xyz, pivot=piv)
    # Twin humbucker pickups & chrome bridge + tailpiece
    for py in (gy - 0.075, gy - 0.165):
        add_box(body, (gx - 0.052, py - 0.020, gz + 0.052), (gx + 0.052, py + 0.020, gz + 0.068), "iron", rot_xyz=rot_xyz, pivot=piv)
        add_box(body, (gx - 0.044, py - 0.006, gz + 0.066), (gx + 0.044, py + 0.006, gz + 0.071), "steel-light", rot_xyz=rot_xyz, pivot=piv)
    add_box(body, (gx - 0.058, gy - 0.235, gz + 0.050), (gx + 0.058, gy - 0.205, gz + 0.068), "steel-light", rot_xyz=rot_xyz, pivot=piv)
    # Three brass volume/tone knobs
    for kx, ky in ((gx + 0.095, gy - 0.19), (gx + 0.075, gy - 0.24), (gx + 0.035, gy - 0.27)):
        add_disc_z(body, kx, ky, gz + 0.048, gz + 0.066, 0.013, "brass", sides=8, rot_xyz=rot_xyz, pivot=piv)
    # Tapered maple neck + dark rosewood fretboard + dot inlays + nut
    neck_poly = [(gx - 0.027, gy + 0.01), (gx + 0.027, gy + 0.01), (gx + 0.021, gy + 0.56), (gx - 0.021, gy + 0.56)]
    add_prism_z(body, neck_poly, gz + 0.014, gz + 0.044, "wood-warm", rot_xyz=rot_xyz, pivot=piv)
    fret_poly = [(gx - 0.022, gy + 0.01), (gx + 0.022, gy + 0.01), (gx + 0.017, gy + 0.56), (gx - 0.017, gy + 0.56)]
    add_prism_z(body, fret_poly, gz + 0.043, gz + 0.052, "wood-dark", rot_xyz=rot_xyz, pivot=piv)
    for fy in (0.10, 0.20, 0.30, 0.40, 0.49):
        add_box(body, (gx - 0.006, gy + fy - 0.005, gz + 0.051), (gx + 0.006, gy + fy + 0.005, gz + 0.055), "paper", rot_xyz=rot_xyz, pivot=piv)
    # Sleek angular headstock + 6 chrome tuning pegs
    head_poly = [
        (gx - 0.022, gy + 0.555),
        (gx + 0.022, gy + 0.555),
        (gx + 0.038, gy + 0.62),
        (gx + 0.025, gy + 0.72),
        (gx - 0.035, gy + 0.74),
        (gx - 0.045, gy + 0.62),
    ]
    add_prism_z(body, head_poly, gz + 0.012, gz + 0.044, body_part, bevel=0.004, rot_xyz=rot_xyz, pivot=piv)
    for ti in range(6):
        ty = gy + 0.59 + ti * 0.024
        add_box(body, (gx - 0.062, ty - 0.005, gz + 0.024), (gx - 0.036, ty + 0.005, gz + 0.036), "steel-light", rot_xyz=rot_xyz, pivot=piv)
    if wall_hanger:
        add_box(body, (gx - 0.045, gy + 0.505, gz - 0.06), (gx + 0.045, gy + 0.575, gz - 0.01), "wood-dark", bevel=0.004)
        for sx in (-0.032, 0.032):
            add_box(body, (gx + sx - 0.008, gy + 0.535, gz - 0.02), (gx + sx + 0.008, gy + 0.555, gz + 0.052), "iron")


# ---------------------------------------------------------------------------
# Main scene assembly
# ---------------------------------------------------------------------------


class BarkFlat:
    """Bark Anthony's flashy-but-messy pop-star penthouse flat."""

    def __init__(self, room: Room):
        self.room = room
        self.body = room.body()
        sides = room.sides(WALL_Z)
        if WALL_LEFT > sides[0] or WALL_RIGHT < sides[1]:
            raise ValueError(f"closed-set walls ({WALL_LEFT}, {WALL_RIGHT}) are inside {sides}")

    def build_all(self) -> None:
        self.floor_and_rugs()
        self.walls_and_shell()
        self.penthouse_window()
        self.lighting_track()
        self.sofa()
        self.coffee_table()
        self.rehearsal_corner()
        self.side_and_front_furniture()
        self.scattered_cheese_mess()
        self.body.finish("bark-flat")
        # Hotspots (exact required nodes)
        self.door()
        self.fridge()
        self.posters()
        self.notepad()
        self.dog_bed()
        self.handcuffs()
        if STAR:
            self.guitar_case()

    # --- 1. Floor, staggered walnut planks, fringed velvet rug & studio mat ---

    def floor_and_rugs(self) -> None:
        room, body = self.room, self.body
        # Walkable `floor` mesh at y = 0, front edge <= FRONT (0.015), spanning the whole room.
        room.floor(
            [(WALL_LEFT, WALL_Z), (WALL_RIGHT, WALL_Z), (WALL_RIGHT, FRONT), (WALL_LEFT, FRONT)],
            "boards",
        )
        # Floor continuation in front of FRONT out to the front wall behind cam_main
        fz = room.front
        body.plate(
            [(WALL_LEFT, 0.0, FRONT), (WALL_RIGHT, 0.0, FRONT), (WALL_RIGHT, 0.0, fz), (WALL_LEFT, 0.0, fz)],
            "boards",
            UP,
        )
        # Staggered multi-length walnut floorboards across 3 subtle tones all the way to fz
        plank_d = 0.46
        z, row = WALL_Z, 0
        while z < fz - 0.02:
            z_next = min(z + plank_d, fz)
            offset = (row * 1.37) % 2.4
            x = WALL_LEFT - 1.2 + offset
            idx = row
            while x < WALL_RIGHT - 0.04:
                plank_w = 2.1 + 0.55 * ((idx * 3 + row) % 3)
                x0 = max(WALL_LEFT, x)
                x1 = min(WALL_RIGHT, x + plank_w)
                if x1 - x0 > 0.08:
                    tone = ("boards", "boards-alt", "boards-warm")[(idx + row * 2) % 3]
                    if tone != "boards":
                        body.plate(
                            [(x0 + 0.008, 0.001, z + 0.008), (x1 - 0.008, 0.001, z + 0.008), (x1 - 0.008, 0.001, z_next - 0.008), (x0 + 0.008, 0.001, z_next - 0.008)],
                            tone,
                            UP,
                        )
                    if x1 < WALL_RIGHT - 0.05:
                        body.plate(
                            [(x1 - 0.008, 0.002, z), (x1 + 0.008, 0.002, z), (x1 + 0.008, 0.002, z_next), (x1 - 0.008, 0.002, z_next)],
                            "board-seams",
                            UP,
                        )
                x += plank_w
                idx += 1
            body.plate(
                [(WALL_LEFT, 0.0022, z_next - 0.009), (WALL_RIGHT, 0.0022, z_next - 0.009), (WALL_RIGHT, 0.0022, z_next + 0.009), (WALL_LEFT, 0.0022, z_next + 0.009)],
                "board-seams",
                UP,
            )
            z, row = z_next, row + 1

        # Flashy crimson-and-gold velvet area rug under sofa & coffee table with woven end tassels
        rx0, rx1, rz0, rz1 = -2.05, 0.50, -2.85, -1.05
        add_box(body, (rx0, 0.002, rz0), (rx1, 0.008, rz1), "rug-border")
        add_box(body, (rx0 + 0.09, 0.004, rz0 + 0.09), (rx1 - 0.09, 0.010, rz1 - 0.09), "rug-gold")
        add_box(body, (rx0 + 0.16, 0.006, rz0 + 0.16), (rx1 - 0.16, 0.012, rz1 - 0.16), "rug-main")
        # Gold corner motif squares
        for cx_b in (rx0 + 0.24, rx1 - 0.24):
            for cz_b in (rz0 + 0.24, rz1 - 0.24):
                body.plate(
                    [(cx_b - 0.05, 0.013, cz_b - 0.05), (cx_b + 0.05, 0.013, cz_b - 0.05), (cx_b + 0.05, 0.013, cz_b + 0.05), (cx_b - 0.05, 0.013, cz_b + 0.05)],
                    "rug-gold",
                    UP,
                )
        # Stylized teal-and-gold diamond motif down the centre of the rug
        rcx, rcz = 0.5 * (rx0 + rx1), 0.5 * (rz0 + rz1)
        for dx, sx, sz in ((-0.75, 0.24, 0.16), (0.0, 0.42, 0.28), (0.75, 0.24, 0.16)):
            body.plate(
                [(rcx + dx, 0.013, rcz - sz), (rcx + dx + sx, 0.013, rcz), (rcx + dx, 0.013, rcz + sz), (rcx + dx - sx, 0.013, rcz)],
                "rug-gold",
                UP,
            )
            body.plate(
                [
                    (rcx + dx, 0.014, rcz - sz * 0.62),
                    (rcx + dx + sx * 0.62, 0.014, rcz),
                    (rcx + dx, 0.014, rcz + sz * 0.62),
                    (rcx + dx - sx * 0.62, 0.014, rcz),
                ],
                "rug-teal",
                UP,
            )
        # Sculpted woven fringe tassels along both short ends of the rug
        for side, edge_x in ((-1, rx0), (1, rx1)):
            outer_x = edge_x + side * 0.075
            tx0, tx1 = min(edge_x, outer_x), max(edge_x, outer_x)
            for i in range(15):
                t = (i + 0.5) / 15.0
                tz = rz0 + 0.04 + (rz1 - rz0 - 0.08) * t
                body.plate([(tx0, 0.004, tz - 0.012), (tx1, 0.004, tz - 0.012), (tx1, 0.004, tz + 0.012), (tx0, 0.004, tz + 0.012)], "paper-shade", UP)

        # Dark charcoal & gold-trimmed studio rehearsal rug/mat in the right half (band area!)
        mx0, mx1, mz0, mz1 = 1.48, 4.45, -2.95, -0.58
        add_box(body, (mx0, 0.002, mz0), (mx1, 0.007, mz1), "mat-edge")
        add_box(body, (mx0 + 0.07, 0.004, mz0 + 0.07), (mx1 - 0.07, 0.009, mz1 - 0.07), "rehearsal-mat")
        # Inner gold border line & corner squares on rehearsal mat
        add_box(body, (mx0 + 0.16, 0.005, mz0 + 0.16), (mx1 - 0.16, 0.0095, mz0 + 0.19), "rug-gold")
        add_box(body, (mx0 + 0.16, 0.005, mz1 - 0.19), (mx1 - 0.16, 0.0095, mz1 - 0.16), "rug-gold")
        add_box(body, (mx0 + 0.16, 0.005, mz0 + 0.16), (mx0 + 0.19, 0.0095, mz1 - 0.16), "rug-gold")
        add_box(body, (mx1 - 0.19, 0.005, mz0 + 0.16), (mx1 - 0.16, 0.0095, mz1 - 0.16), "rug-gold")
        for cx_m in (mx0 + 0.175, mx1 - 0.175):
            for cz_m in (mz0 + 0.175, mz1 - 0.175):
                add_box(body, (cx_m - 0.04, 0.006, cz_m - 0.04), (cx_m + 0.04, 0.0102, cz_m + 0.04), "gold")

    # --- 2. Closed-set shell, back wall, wainscoting, cornice & dressed side/front walls ---

    def walls_and_shell(self) -> None:
        room, body = self.room, self.body
        fz = room.front
        # Back wall sections framing the penthouse dusk window (x = 1.66..2.74, y = 1.24..3.04)
        wx0, wx1, wy0, wy1 = 1.66, 2.74, 1.24, 3.04
        for x0, x1, y0, y1 in (
            (WALL_LEFT, wx0, 0.0, WALL_TOP),
            (wx1, WALL_RIGHT, 0.0, WALL_TOP),
            (wx0, wx1, 0.0, wy0),
            (wx0, wx1, wy1, WALL_TOP),
        ):
            add_box(body, (x0, y0, WALL_Z - 0.24), (x1, y1, WALL_Z), "wall")

        # Subtle vertical pop-star tonal wallpaper stripes across the back wall
        # (skipping the window opening and entrance door opening x = -4.55..-3.49!)
        sx = WALL_LEFT + 0.22
        while sx < WALL_RIGHT - 0.12:
            if not (wx0 - 0.05 < sx < wx1 + 0.05) and not (-4.55 < sx < -3.49):
                add_box(body, (sx, RAIL_Y + 0.04, WALL_Z), (sx + 0.22, CORNICE_Y - 0.02, WALL_Z + 0.005), "wall-stripe")
            sx += 0.44

        # Dark charcoal wainscoting + antique gold dado rail + dark skirting + picture rail along back wall
        add_box(body, (WALL_LEFT, 0.0, WALL_Z), (WALL_RIGHT, RAIL_Y, WALL_Z + 0.032), "wainscot")
        add_box(body, (WALL_LEFT, RAIL_Y - 0.02, WALL_Z), (WALL_RIGHT, RAIL_Y + 0.055, WALL_Z + 0.075), "rail", bevel=0.008)
        add_box(body, (WALL_LEFT, 0.0, WALL_Z), (WALL_RIGHT, SKIRT_Y, WALL_Z + 0.055), "skirting", bevel=0.006)
        add_box(body, (WALL_LEFT, PIC_RAIL_Y - 0.018, WALL_Z), (WALL_RIGHT, PIC_RAIL_Y + 0.018, WALL_Z + 0.032), "rail", bevel=0.004)
        # Fielded wainscot recessed panels across back wall (clear of the left door)
        for px0, px1 in (
            (-3.30, -2.18), (-2.00, -0.78), (-0.62, 0.56), (0.72, 1.66),
            (1.82, 2.90), (3.08, 4.18), (4.34, 5.42), (5.60, 6.72), (6.90, 7.95),
        ):
            add_box(body, (px0, 0.24, WALL_Z + 0.028), (px1, RAIL_Y - 0.14, WALL_Z + 0.044), "wainscot-inset")
            add_box(body, (px0 + 0.035, 0.275, WALL_Z + 0.042), (px1 - 0.035, RAIL_Y - 0.175, WALL_Z + 0.054), "wainscot", bevel=0.005)

        # Stepped dark penthouse cornice with gold trim strip at top of camera view
        add_box(body, (WALL_LEFT, CORNICE_Y, WALL_Z), (WALL_RIGHT, CORNICE_Y + 0.26, WALL_Z + 0.13), "cornice", bevel=0.008)
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.045, WALL_Z), (WALL_RIGHT, CORNICE_Y + 0.005, WALL_Z + 0.09), "cornice-gold")
        add_box(body, (WALL_LEFT, CORNICE_Y + 0.24, WALL_Z - 0.02), (WALL_RIGHT, WALL_TOP, WALL_Z + 0.03), "cornice")

        # Subtle wall sconce lighting flanking the back wall (left of entrance door & beside window)
        add_wall_sconce(body, (-4.82, 1.92, WALL_Z + 0.01), (0.0, 1.0), scale=0.88)
        add_wall_sconce(body, (1.26, 1.48, WALL_Z + 0.01), (0.0, 1.0), scale=0.88)

        # Wall intercom / dimmer switch plate beside the entrance door (`x = -3.30, y = 1.24`)
        add_box(body, (-3.36, 1.18, WALL_Z + 0.01), (-3.22, 1.38, WALL_Z + 0.035), "brass", bevel=0.004)
        add_box(body, (-3.34, 1.20, WALL_Z + 0.032), (-3.24, 1.36, WALL_Z + 0.042), "iron")
        add_disc_z(body, -3.29, 1.31, WALL_Z + 0.040, WALL_Z + 0.052, 0.016, "gold", sides=8)
        add_box(body, (-3.31, 1.22, WALL_Z + 0.040), (-3.27, 1.27, WALL_Z + 0.050), "steel-light")

        # Closed-set shell (#232): side walls + front wall behind cam_main + subfloor slab.
        # No ceiling slab so the upper-left key light throws crisp shadows (STYLE.md).
        room.shell(body, WALL_LEFT, WALL_RIGHT, WALL_Z, WALL_TOP, "wall-side", floor="boards")
        # Raise front wall and far-front side walls to y = 6.6 so reverse.png shows zero void
        add_box(body, (WALL_LEFT - 0.22, WALL_TOP, fz), (WALL_RIGHT + 0.22, 6.65, fz + 0.22), "cornice")
        add_box(body, (WALL_LEFT - 0.22, WALL_TOP, 2.5), (WALL_LEFT, 6.65, fz + 0.22), "cornice")
        add_box(body, (WALL_RIGHT, WALL_TOP, 2.5), (WALL_RIGHT + 0.22, 6.65, fz + 0.22), "cornice")

        # Side walls architectural trim: wainscot, fielded panels, dado rail, skirting, cornice,
        # gold bead, picture rail & tonal stripes on BOTH left and right walls!
        for wall_x, inward in ((WALL_LEFT, 1.0), (WALL_RIGHT, -1.0)):
            def _sbox(y0: float, y1: float, z0: float, z1: float, d0: float, d1: float, part: str, bev: float = 0.0) -> None:
                a, b = wall_x + inward * d0, wall_x + inward * d1
                add_box(body, (min(a, b), y0, z0), (max(a, b), y1, z1), part, bevel=bev)

            _sbox(0.0, RAIL_Y, WALL_Z, fz, 0.0, 0.032, "wainscot")
            _sbox(RAIL_Y - 0.02, RAIL_Y + 0.055, WALL_Z, fz, 0.0, 0.075, "rail", bev=0.007)
            _sbox(0.0, SKIRT_Y, WALL_Z, fz, 0.0, 0.055, "skirting", bev=0.005)
            _sbox(PIC_RAIL_Y - 0.018, PIC_RAIL_Y + 0.018, WALL_Z, fz, 0.0, 0.032, "rail")
            _sbox(CORNICE_Y, CORNICE_Y + 0.26, WALL_Z, fz, 0.0, 0.13, "cornice")
            _sbox(CORNICE_Y - 0.045, CORNICE_Y + 0.005, WALL_Z, fz, 0.0, 0.09, "cornice-gold")
            _sbox(CORNICE_Y + 0.24, WALL_TOP, WALL_Z, fz, 0.0, 0.03, "cornice")

            # Fielded wainscot panels & wallpaper stripes along side wall
            pz = WALL_Z + 0.30
            while pz + 1.05 < fz - 0.20:
                _sbox(0.24, RAIL_Y - 0.14, pz, pz + 1.05, 0.028, 0.044, "wainscot-inset")
                _sbox(0.275, RAIL_Y - 0.175, pz + 0.035, pz + 1.015, 0.042, 0.054, "wainscot", bev=0.004)
                pz += 1.24
            sz = WALL_Z + 0.24
            while sz < fz - 0.20:
                _sbox(RAIL_Y + 0.04, CORNICE_Y - 0.02, sz, min(sz + 0.22, fz - 0.04), 0.0, 0.005, "wall-side-stripe")
                sz += 0.44

        # Rich bespoke dressing on the RIGHT wall (seen directly in closeup-rival & closeup-tina-turnip!)
        self._dress_right_wall(fz)

        # Left wall framed gold disc plaques (for overview / any leftward angle)
        for lz in (-1.2, 1.8):
            add_box(body, (WALL_LEFT, 1.62, lz - 0.38), (WALL_LEFT + 0.048, 2.48, lz + 0.38), "gold", bevel=0.006)
            add_box(body, (WALL_LEFT + 0.042, 1.68, lz - 0.32), (WALL_LEFT + 0.058, 2.42, lz + 0.32), "poster-bg")
            add_lathe_axis(body, (WALL_LEFT + 0.055, 2.12, lz), [(0.0, 0.22), (0.015, 0.22)], "gold", axis="x", sides=14)
            add_lathe_axis(body, (WALL_LEFT + 0.068, 2.12, lz), [(0.0, 0.075), (0.010, 0.075)], "poster-red", axis="x", sides=10)

        # Front wall behind cam_main (seen in reverse.png!): full penthouse wall matching back wall
        self._dress_front_wall(fz)

    def _dress_right_wall(self, fz: float) -> None:
        """Dresses the right wall (`x = WALL_RIGHT`, facing -X) with framed gold disc plaques,
        a Bark Anthony tour poster, acoustic studio foam panels, and glowing brass sconces so
        rehearsal-corner close-ups (`closeup-rival.png`, `closeup-tina-turnip.png`) feel rich."""
        body = self.body
        rx = WALL_RIGHT

        # Studio acoustic egg-box foam column near back-right corner (z = -2.85 .. -1.95)
        for r in range(2):
            for c in range(2):
                add_eggbox_tile(
                    body,
                    rx,
                    1.68 + r * 0.44,
                    -2.72 + c * 0.44,
                    0.38,
                    "foam",
                    "foam-light" if (r + c) % 2 == 0 else "foam",
                    normal_axis="-x",
                    grid=3,
                    depth=0.038,
                )

        # Framed gold-disc plaques along right wall with hanging wires & nameplates
        for lz, label_col in ((-1.35, "poster-red"), (1.15, "poster-teal"), (3.55, "poster-violet")):
            add_box(body, (rx - 0.052, 1.56, lz - 0.40), (rx, 2.52, lz + 0.40), "gold", bevel=0.008)
            add_box(body, (rx - 0.064, 1.63, lz - 0.33), (rx - 0.044, 2.45, lz + 0.33), "poster-bg")
            add_lathe_axis(body, (rx - 0.062, 2.12, lz), [(0.0, 0.25), (-0.016, 0.25)], "gold", axis="x", sides=16)
            add_lathe_axis(body, (rx - 0.074, 2.12, lz), [(0.0, 0.19), (-0.008, 0.19)], "brass", axis="x", sides=14)
            add_lathe_axis(body, (rx - 0.078, 2.12, lz), [(0.0, 0.15), (-0.007, 0.15)], "gold", axis="x", sides=14)
            add_lathe_axis(body, (rx - 0.082, 2.12, lz), [(0.0, 0.085), (-0.008, 0.085)], label_col, axis="x", sides=12)
            add_lathe_axis(body, (rx - 0.088, 2.12, lz), [(0.0, 0.022), (-0.006, 0.022)], "iron", axis="x", sides=8)
            add_box(body, (rx - 0.074, 1.70, lz - 0.19), (rx - 0.058, 1.80, lz + 0.19), "brass")
            for wz in (lz - 0.24, lz + 0.24):
                add_tube(body, [(rx - 0.018, 2.52, wz), (rx - 0.018, PIC_RAIL_Y, wz)], 0.004, "iron", sides=4, smooth=False)

        # Framed crimson tour poster at z = -0.10 (centerpiece on the right wall for close-ups!)
        pz = -0.10
        add_box(body, (rx - 0.056, 1.44, pz - 0.48), (rx, 2.66, pz + 0.48), "gold", bevel=0.008)
        add_box(body, (rx - 0.066, 1.51, pz - 0.41), (rx - 0.048, 2.59, pz + 0.41), "poster-red")
        add_box(body, (rx - 0.072, 1.66, pz - 0.34), (rx - 0.060, 2.42, pz + 0.34), "poster-bg")
        # Gold spotlight diamond & stylized vinyl icon inside poster
        add_lathe_axis(body, (rx - 0.070, 2.08, pz), [(0.0, 0.24), (-0.012, 0.24)], "poster-violet", axis="x", sides=14)
        add_lathe_axis(body, (rx - 0.078, 2.08, pz), [(0.0, 0.16), (-0.010, 0.16)], "gold", axis="x", sides=14)
        add_lathe_axis(body, (rx - 0.084, 2.08, pz), [(0.0, 0.065), (-0.008, 0.065)], "poster-red", axis="x", sides=10)
        add_box(body, (rx - 0.076, 1.56, pz - 0.30), (rx - 0.064, 1.63, pz + 0.30), "gold")
        add_box(body, (rx - 0.076, 2.46, pz - 0.30), (rx - 0.064, 2.54, pz + 0.30), "gold")
        for wz in (pz - 0.30, pz + 0.30):
            add_tube(body, [(rx - 0.018, 2.66, wz), (rx - 0.018, PIC_RAIL_Y, wz)], 0.004, "iron", sides=4, smooth=False)

        # Warm glowing brass sconces flanking the right-wall poster
        for sz in (-0.75, 0.55, 2.35):
            if sz < fz - 0.5:
                add_wall_sconce(body, (rx - 0.01, 2.04, sz), (-1.0, 0.0), scale=0.95)

    def _dress_front_wall(self, fz: float) -> None:
        """Dresses the front wall behind `cam_main` (`z = fz`, facing -Z) so `reverse.png` shows
        the matching opposite wall of Bark's penthouse with pilasters, wallpaper stripes, fielded
        wainscoting, framed gold discs, glowing sconces, and a tufted penthouse bench/credenza."""
        body = self.body
        # Wainscot, dado rail, skirting, picture rail, stepped cornice + dark upper soffit band
        add_box(body, (WALL_LEFT, 0.0, fz - 0.035), (WALL_RIGHT, RAIL_Y, fz), "wainscot")
        add_box(body, (WALL_LEFT, RAIL_Y - 0.02, fz - 0.075), (WALL_RIGHT, RAIL_Y + 0.055, fz), "rail", bevel=0.008)
        add_box(body, (WALL_LEFT, 0.0, fz - 0.055), (WALL_RIGHT, SKIRT_Y, fz), "skirting", bevel=0.006)
        add_box(body, (WALL_LEFT, PIC_RAIL_Y - 0.018, fz - 0.032), (WALL_RIGHT, PIC_RAIL_Y + 0.018, fz), "rail")
        add_box(body, (WALL_LEFT, CORNICE_Y, fz - 0.14), (WALL_RIGHT, CORNICE_Y + 0.26, fz), "cornice", bevel=0.008)
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.045, fz - 0.09), (WALL_RIGHT, CORNICE_Y + 0.005, fz), "cornice-gold")
        add_box(body, (WALL_LEFT, CORNICE_Y + 0.24, fz - 0.04), (WALL_RIGHT, 6.65, fz), "cornice")

        # Tonal wallpaper stripes & fielded wainscot panels across the entire front wall
        sx = WALL_LEFT + 0.24
        while sx < WALL_RIGHT - 0.16:
            add_box(body, (sx, RAIL_Y + 0.04, fz - 0.006), (min(sx + 0.22, WALL_RIGHT - 0.04), CORNICE_Y - 0.02, fz), "wall-stripe")
            sx += 0.44
        px = WALL_LEFT + 0.35
        while px + 1.05 < WALL_RIGHT - 0.25:
            add_box(body, (px, 0.24, fz - 0.046), (px + 1.02, RAIL_Y - 0.14, fz - 0.028), "wainscot-inset")
            add_box(body, (px + 0.035, 0.275, fz - 0.056), (px + 0.985, RAIL_Y - 0.175, fz - 0.040), "wainscot", bevel=0.004)
            px += 1.22

        # Sleek architectural penthouse pilasters framing the front wall bays
        for pil_x in (-4.4, -1.65, 1.65, 4.4):
            add_box(body, (pil_x - 0.13, 0.0, fz - 0.10), (pil_x + 0.13, RAIL_Y + 0.05, fz), "wainscot-inset", bevel=0.006)
            add_box(body, (pil_x - 0.10, RAIL_Y + 0.05, fz - 0.075), (pil_x + 0.10, CORNICE_Y - 0.16, fz), "cornice-mid", bevel=0.005)
            add_box(body, (pil_x - 0.14, CORNICE_Y - 0.16, fz - 0.11), (pil_x + 0.14, CORNICE_Y - 0.04, fz), "brass", bevel=0.006)

        # Centerpiece gold-framed Bark Anthony tour banner + hanging wires
        add_box(body, (-1.22, 1.56, fz - 0.06), (1.22, 2.86, fz), "gold", bevel=0.010)
        add_box(body, (-1.13, 1.65, fz - 0.072), (1.13, 2.77, fz - 0.042), "poster-red")
        add_box(body, (-1.02, 2.22, fz - 0.078), (1.02, 2.255, fz - 0.068), "gold")
        for wx in (-0.88, 0.88):
            add_tube(body, [(wx, 2.86, fz - 0.020), (wx, PIC_RAIL_Y, fz - 0.020)], 0.004, "iron", sides=4, smooth=False)
        self.room.sign("front-bark-1", protagonist_name().upper() if STAR else "BARK ANTHONY", "gold", 0.24, (0.0, 2.50, fz - 0.082), turn=(0.0, 180.0, 0.0))
        self.room.sign("front-bark-2", "SOLD OUT TOUR", "paper", 0.15, (0.0, 1.98, fz - 0.082), turn=(0.0, 180.0, 0.0))

        # Flanking grooved gold disc plaques with brass nameplates + glowing brass sconces
        for fx, label_col in ((-3.02, "poster-red"), (3.02, "poster-teal")):
            add_box(body, (fx - 0.54, 1.58, fz - 0.056), (fx + 0.54, 2.80, fz), "gold", bevel=0.008)
            add_box(body, (fx - 0.46, 1.66, fz - 0.068), (fx + 0.46, 2.72, fz - 0.042), "poster-bg")
            add_disc_z(body, fx, 2.30, fz - 0.088, fz - 0.064, 0.30, "gold", sides=18)
            add_disc_z(body, fx, 2.30, fz - 0.092, fz - 0.084, 0.23, "brass", sides=16)
            add_disc_z(body, fx, 2.30, fz - 0.096, fz - 0.088, 0.18, "gold", sides=16)
            add_disc_z(body, fx, 2.30, fz - 0.102, fz - 0.092, 0.10, label_col, sides=12)
            add_disc_z(body, fx, 2.30, fz - 0.106, fz - 0.098, 0.025, "iron", sides=8)
            add_box(body, (fx - 0.24, 1.76, fz - 0.080), (fx + 0.24, 1.88, fz - 0.062), "brass")
            for wx in (fx - 0.32, fx + 0.32):
                add_tube(body, [(wx, 2.80, fz - 0.020), (wx, PIC_RAIL_Y, fz - 0.020)], 0.004, "iron", sides=4, smooth=False)
        for sc_x in (-1.65, 1.65):
            add_wall_sconce(body, (sc_x, 2.08, fz - 0.08), (0.0, -1.0), scale=1.0)

        # Tufted crimson velvet bench & walnut vinyl console against front wall (grounded at y = 0)
        bx0, bx1, bz0, bz1 = -1.48, 1.48, fz - 0.66, fz - 0.10
        add_box(body, (bx0, 0.36, bz0), (bx1, 0.44, bz1), "wood-dark", bevel=0.008)
        add_box(body, (bx0 + 0.04, 0.43, bz0 + 0.02), (bx1 - 0.04, 0.56, bz1 - 0.02), "sofa-cushion", bevel=0.024, segs=2)
        for lx in (bx0 + 0.14, 0.0, bx1 - 0.14):
            for lz in (bz0 + 0.08, bz1 - 0.08):
                add_lathe(body, lx, lz, [(0.0, 0.022), (0.38, 0.034)], "brass", sides=8)
        # Brass-trimmed throw pillows & stray cheese wrapper resting on front bench
        add_box(body, (-1.22, 0.55, bz0 + 0.10), (-0.86, 0.80, bz1 - 0.10), "throw-teal", bevel=0.032, rot_xyz=(12.0, -16.0, 10.0))
        add_box(body, (0.86, 0.55, bz0 + 0.10), (1.22, 0.78, bz1 - 0.10), "rug-gold", bevel=0.030, rot_xyz=(10.0, 18.0, -8.0))
        add_wrapper(body, 0.25, 0.56, bz0 + 0.24, size=0.14, yaw_deg=25.0, part="foil")

        # Flanking potted penthouse palms & vinyl crate against front wall
        add_potted_palm(body, -2.55, fz - 0.48, scale=0.92)
        add_potted_palm(body, 2.55, fz - 0.48, scale=0.92)

    # --- 3. Tall penthouse dusk window, pleated curtains & multi-layer depth-ramp skyline ---

    def penthouse_window(self) -> None:
        body = self.body
        x0, x1, y0, y1 = 1.66, 2.74, 1.24, 3.04
        # Stepped hollow outer dark window frame (four perimeter rails so the dusk sky shines through!)
        fw = 0.092
        add_box(body, (x0 - fw, y0 - fw, WALL_Z - 0.24), (x0, y1 + fw, WALL_Z + 0.065), "window-frame", bevel=0.008)
        add_box(body, (x1, y0 - fw, WALL_Z - 0.24), (x1 + fw, y1 + fw, WALL_Z + 0.065), "window-frame", bevel=0.008)
        add_box(body, (x0 - fw, y0 - fw, WALL_Z - 0.24), (x1 + fw, y0, WALL_Z + 0.065), "window-frame", bevel=0.008)
        add_box(body, (x0 - fw, y1, WALL_Z - 0.24), (x1 + fw, y1 + fw, WALL_Z + 0.065), "window-frame", bevel=0.008)
        # Inner gold trim fillet around the window casing
        for ax0, ay0, ax1, ay1 in (
            (x0 - 0.015, y0, x0 + 0.005, y1),
            (x1 - 0.005, y0, x1 + 0.015, y1),
            (x0, y1 - 0.005, x1, y1 + 0.015),
        ):
            add_box(body, (ax0, ay0, WALL_Z + 0.048), (ax1, ay1, WALL_Z + 0.072), "brass")
        # Projecting dark walnut sill with carved supporting brackets
        add_box(body, (x0 - 0.16, y0 - 0.10, WALL_Z), (x1 + 0.16, y0 - 0.01, WALL_Z + 0.165), "wood-dark", bevel=0.009)
        for bx in (x0 - 0.06, x1 + 0.06):
            add_box(body, (bx - 0.035, y0 - 0.19, WALL_Z), (bx + 0.035, y0 - 0.095, WALL_Z + 0.11), "wood-dark", bevel=0.006)

        # Multi-layer Punland dusk skyline behind the window using STYLE.md depth ramp!
        # Depths tuned so perspective parallax from cam_main (x = 0 -> window x = 2.2) keeps
        # the crescent moon, stars, and layered rooftops cleanly framed in every pane.
        z_sky = WALL_Z - 0.96
        pad = 0.72
        add_box(body, (x0 - pad, y0 - 0.12, z_sky - 0.05), (x1 + pad, y0 + 0.38, z_sky), "horizon")
        add_box(body, (x0 - pad, y0 + 0.38, z_sky - 0.05), (x1 + pad, y0 + 0.78, z_sky), "haze")
        add_box(body, (x0 - pad, y0 + 0.78, z_sky - 0.05), (x1 + pad, y0 + 1.18, z_sky), "dusk-mid")
        add_box(body, (x0 - pad, y0 + 1.18, z_sky - 0.05), (x1 + pad, y1 + 0.25, z_sky), "dusk")

        # Clean arc crescent moon & tiny diamond stars in upper-left dusk sky (parallax-compensated!)
        mz = z_sky + 0.025
        mcx, mcy = x0 + 0.50, y1 - 0.24
        n_m = 10
        outer_arc, inner_arc = [], []
        for i in range(n_m + 1):
            t = i / n_m
            a = math.radians(62.0 + 236.0 * t)
            ox = mcx + 0.088 * math.cos(a)
            oy = mcy + 0.088 * math.sin(a)
            thick = 0.052 * (math.sin(math.pi * t) ** 0.85)
            outer_arc.append((ox, oy, mz))
            inner_arc.append((ox + thick * 0.94, oy + thick * 0.16, mz))
        for i in range(n_m):
            p0, p1 = outer_arc[i], outer_arc[i + 1]
            q1, q0 = inner_arc[i + 1], inner_arc[i]
            if i == 0:
                body.plate([p0, p1, q1], "bulb", (0, 0, 1))
            elif i == n_m - 1:
                body.plate([p0, p1, q0], "bulb", (0, 0, 1))
            else:
                body.plate([p0, p1, q1, q0], "bulb", (0, 0, 1))
        for st_x, st_y, sr in (
            (x0 + 0.76, y1 - 0.18, 0.014),
            (x0 + 0.98, y1 - 0.28, 0.016),
            (x0 + 1.16, y1 - 0.16, 0.013),
            (x0 + 0.66, y1 - 0.44, 0.012),
        ):
            body.plate(
                [(st_x, st_y - sr, mz), (st_x + sr, st_y, mz), (st_x, st_y + sr, mz), (st_x - sr, st_y, mz)],
                "bulb",
                (0, 0, 1),
            )

        # Far layer (depth-3, pale silhouette towers, zero detail per STYLE.md)
        z_far = WALL_Z - 0.78
        for bx0, bx1, bh in (
            (x0 - 0.06, x0 + 0.28, 1.22),
            (x0 + 0.34, x0 + 0.64, 1.36),
            (x0 + 0.72, x0 + 1.04, 1.26),
            (x0 + 1.08, x1 + 0.28, 1.32),
        ):
            add_box(body, (bx0, y0 - 0.04, z_far - 0.07), (bx1, y0 + bh, z_far), "depth-3")

        # Mid layer (depth-2, stepped city blocks + pointed Victorian clock spire!)
        z_mid = WALL_Z - 0.56
        for bx0, bx1, bh in (
            (x0 - 0.12, x0 + 0.30, 0.96),
            (x0 + 0.32, x0 + 0.70, 1.12),
            (x0 + 0.94, x1 + 0.26, 1.04),
        ):
            add_box(body, (bx0, y0 - 0.04, z_mid - 0.07), (bx1, y0 + bh, z_mid), "depth-2")
        # Pointed clock tower spire in the right-center pane
        sp_x = x0 + 0.84
        add_box(body, (sp_x - 0.10, y0 - 0.04, z_mid - 0.06), (sp_x + 0.10, y0 + 1.14, z_mid + 0.02), "depth-2")
        add_prism_z(
            body,
            [(sp_x - 0.10, y0 + 1.13), (sp_x + 0.10, y0 + 1.13), (sp_x, y0 + 1.48)],
            z_mid - 0.06,
            z_mid + 0.02,
            "depth-2",
        )
        add_disc_z(body, sp_x, y0 + 1.04, z_mid + 0.015, z_mid + 0.032, 0.036, "window-glow", sides=10)

        # Near layer (depth-1, pitched gables, chimneys & warm glowing evening flat windows)
        z_near = WALL_Z - 0.36
        near_blocks = (
            (x0 - 0.12, x0 + 0.30, 0.68, 0.16, True),
            (x0 + 0.28, x0 + 0.68, 0.84, 0.14, True),
            (x0 + 0.66, x1 + 0.20, 0.74, 0.18, False),
        )
        for bx0, bx1, bh, gh, chim in near_blocks:
            add_box(body, (bx0, y0 - 0.06, z_near - 0.08), (bx1, y0 + bh, z_near), "depth-1")
            add_prism_z(
                body,
                [(bx0 - 0.01, y0 + bh - 0.01), (bx1 + 0.01, y0 + bh - 0.01), (0.5 * (bx0 + bx1), y0 + bh + gh)],
                z_near - 0.08,
                z_near,
                "depth-1",
            )
            if chim:
                cx_c = bx0 + (bx1 - bx0) * 0.72
                add_box(body, (cx_c, y0 + bh, z_near - 0.06), (cx_c + 0.065, y0 + bh + gh + 0.10, z_near - 0.01), "depth-1")
        # Warm glowing evening apartment windows (`window-glow` & `lamp-amber`)
        for wx, wy, tone in (
            (x0 + 0.12, y0 + 0.46, "window-glow"),
            (x0 + 0.22, y0 + 0.24, "lamp-amber"),
            (x0 + 0.42, y0 + 0.66, "window-glow"),
            (x0 + 0.54, y0 + 0.66, "window-glow"),
            (x0 + 0.48, y0 + 0.42, "lamp-amber"),
            (x0 + 0.48, y0 + 0.20, "window-glow"),
            (x0 + 0.80, y0 + 0.54, "window-glow"),
            (x0 + 0.94, y0 + 0.54, "lamp-amber"),
            (x0 + 0.88, y0 + 0.30, "window-glow"),
        ):
            add_box(body, (wx - 0.028, wy - 0.042, z_near - 0.005), (wx + 0.028, wy + 0.042, z_near + 0.012), tone)

        # Crisp window mullions (slightly recessed inside outer casing)
        mx = 0.5 * (x0 + x1)
        add_box(body, (mx - 0.020, y0, WALL_Z - 0.12), (mx + 0.020, y1, WALL_Z + 0.025), "window-frame", bevel=0.003)
        for my in (y0 + 0.60, y0 + 1.22):
            add_box(body, (x0, my - 0.018, WALL_Z - 0.12), (x1, my + 0.018, WALL_Z + 0.025), "window-frame", bevel=0.003)

        # Brass curtain pole, wall brackets, turned finials, rings & sculpted pleated curtains!
        pole_y, pole_z = y1 + 0.15, WALL_Z + 0.105
        add_tube(body, [(x0 - 0.28, pole_y, pole_z), (x1 + 0.28, pole_y, pole_z)], 0.016, "brass", sides=8)
        for bx in (x0 - 0.18, x1 + 0.18):
            add_tube(body, [(bx, pole_y, WALL_Z), (bx, pole_y, pole_z)], 0.010, "brass", sides=6)
        for fx, sgn in ((x0 - 0.28, -1.0), (x1 + 0.28, 1.0)):
            add_lathe_axis(
                body,
                (fx, pole_y, pole_z),
                [(0.0, 0.020), (sgn * 0.025, 0.036), (sgn * 0.052, 0.024), (sgn * 0.072, 0.006)],
                "gold",
                axis="x",
                sides=10,
            )

        # Sculpted softly pleated velvet curtains cinched cleanly at tie-back waist
        curt_top = pole_y - 0.022
        curt_bot = y0 - 0.12
        cinch_v = 0.34
        n_rows, n_cols = 10, 11
        for side in (-1, 1):
            x_out_top = (x0 - 0.24) if side < 0 else (x1 + 0.24)
            x_in_top = (x0 + 0.07) if side < 0 else (x1 - 0.07)
            # Brass curtain rings strung on the pole
            for k in range(4):
                rx = x_out_top + (x_in_top - x_out_top) * k / 3.0
                add_lathe_axis(body, (rx - 0.005, pole_y, pole_z), [(0.0, 0.023), (0.011, 0.023)], "gold", axis="x", sides=8)
            grid_o, grid_i = [], []
            for ir in range(n_rows):
                v = ir / (n_rows - 1)
                cy = curt_bot + (curt_top - curt_bot) * v
                pinch = math.exp(-(((v - cinch_v) / 0.22) ** 2))
                pull_out = 0.17 * pinch + (0.055 * (1.0 - v) if v < cinch_v else 0.0)
                x_out = x_out_top - side * (0.025 * pinch - 0.020 * (1.0 - v))
                x_in = x_in_top + side * pull_out
                belly_z = 0.022 * math.sin(v * math.pi) - 0.016 * pinch
                pleat_amp = 0.024 * (1.0 - 0.50 * pinch)
                ro, ri = [], []
                for ic in range(n_cols):
                    u = ic / (n_cols - 1)
                    cx = x_out + (x_in - x_out) * u
                    wave = math.cos(u * math.pi * 4.0)
                    cz = pole_z - 0.014 + belly_z + pleat_amp * wave
                    hem = -0.010 * math.sin(u * math.pi * 2.0) if ir == 0 else 0.0
                    ro.append((cx, cy + hem, cz + 0.007))
                    ri.append((cx, cy + hem, cz - 0.007))
                if side < 0:
                    ro.reverse()
                    ri.reverse()
                grid_o.append(ro)
                grid_i.append(ri)
            add_solid_sheet(body, grid_o, grid_i, "curtain", smooth=True)
            # Braided gold tie-back sash hugging the gathered waist cleanly from all angles
            ty = curt_bot + (curt_top - curt_bot) * cinch_v
            xa = x_out_top - side * 0.022
            xb = x_in_top + side * 0.175
            xl, xr = min(xa, xb), max(xa, xb)
            add_tube(
                body,
                [
                    (xl, ty + 0.010, WALL_Z + 0.032),
                    (xl, ty, pole_z + 0.004),
                    (0.5 * (xl + xr), ty - 0.006, pole_z + 0.014),
                    (xr, ty, pole_z + 0.004),
                    (xr, ty + 0.010, WALL_Z + 0.032),
                ],
                [0.009, 0.011, 0.013, 0.011, 0.009],
                "gold",
                sides=7,
            )

        # Forgotten sculpted cheese wedge sitting on the windowsill!
        add_cheese_wedge(body, (x0 + 0.28, y0 - 0.01, WALL_Z + 0.085), length=0.16, width=0.10, height=0.056, yaw_deg=18.0)

    # --- 4. Overhead pop-star track spotlights ---

    def lighting_track(self) -> None:
        body = self.body
        ty, tz = 3.38, WALL_Z + 0.36
        add_tube(body, [(-3.6, ty, tz), (4.3, ty, tz)], 0.018, "iron", sides=8)
        for sx in (-3.2, -1.6, 0.0, 1.6, 3.2, 4.1):
            add_tube(body, [(sx, ty, tz), (sx, CORNICE_Y + 0.15, tz)], 0.012, "iron", sides=6)
        for lx, aim_x in ((-2.65, 0.0), (-1.45, 0.12), (-0.45, 0.0), (0.55, -0.10), (2.45, 0.08), (3.85, -0.10)):
            add_tube(body, [(lx, ty, tz), (lx, ty - 0.08, tz)], 0.014, "brass", sides=6)
            add_tube(
                body,
                [(lx, ty - 0.07, tz), (lx + aim_x, ty - 0.21, tz - 0.12)],
                [0.048, 0.068],
                "iron",
                sides=10,
                smooth=True,
            )
            add_ellipsoid(body, (lx + aim_x * 1.05, ty - 0.21, tz - 0.125), (0.048, 0.042, 0.048), "bulb", segs=8, rings=4)

    # --- 5. Big flashy tufted velvet pop-star sofa with sculpted throw & pillows ---

    def sofa(self) -> None:
        body = self.body
        x0, x1 = -1.92, 0.32
        z_back, z_front = WALL_Z + 0.08, WALL_Z + 1.02
        # Four tapered gold-capped mid-century legs
        for lx in (x0 + 0.12, x1 - 0.12):
            for lz in (z_back + 0.12, z_front - 0.12):
                add_lathe(body, lx, lz, [(0.0, 0.020), (0.14, 0.036)], "brass", sides=8)
        # Main upholstered base frame + antique brass front trim rail
        add_box(body, (x0, 0.14, z_back), (x1, 0.34, z_front), "sofa-dark", bevel=0.020, segs=2)
        add_box(body, (x0 + 0.02, 0.15, z_front - 0.01), (x1 - 0.02, 0.19, z_front + 0.016), "brass", bevel=0.005)
        # High tufted velvet backrest (slightly reclined profile with crowned crest)
        add_box(body, (x0 + 0.04, 0.32, z_back), (x1 - 0.04, 1.06, z_back + 0.27), "sofa", bevel=0.045, segs=2)
        # Sculpted vertical quilted channel pleats & gold button tufting
        for k in range(5):
            bx = x0 + 0.30 + k * (x1 - x0 - 0.60) / 4.0
            add_box(body, (bx - 0.012, 0.44, z_back + 0.25), (bx + 0.012, 0.98, z_back + 0.285), "sofa-dark")
            for by in (0.60, 0.84):
                add_ellipsoid(body, (bx, by, z_back + 0.282), (0.020, 0.020, 0.014), "gold", segs=8, rings=4)
        # Plush rolled armrests with rounded bolsters & brass nailhead studs on front face
        for side, ax0, ax1 in ((-1, x0 - 0.04, x0 + 0.22), (1, x1 - 0.22, x1 + 0.04)):
            add_box(body, (ax0, 0.26, z_back + 0.02), (ax1, 0.66, z_front + 0.02), "sofa", bevel=0.040, segs=2)
            amx = 0.5 * (ax0 + ax1)
            add_lathe_axis(
                body,
                (amx, 0.67, z_back + 0.04),
                [(0.0, 0.115), (0.03, 0.130), (z_front - z_back - 0.04, 0.130), (z_front - z_back, 0.112)],
                "sofa-cushion",
                axis="z",
                sides=12,
                smooth=True,
            )
            # Decorative brass nailhead studs curving around front arm bolster
            for k in range(5):
                ang = math.radians(-10.0 + k * 50.0)
                sx = amx + 0.088 * math.cos(ang)
                sy = 0.67 + 0.088 * math.sin(ang)
                add_ellipsoid(body, (sx, sy, z_front + 0.036), (0.011, 0.011, 0.009), "gold", segs=6, rings=3)
        # Three deep plush seat cushions with rounded fronts
        inner_w = (x1 - 0.22) - (x0 + 0.22)
        cw = inner_w / 3.0
        for i in range(3):
            cx0 = x0 + 0.22 + i * cw + 0.010
            cx1 = x0 + 0.22 + (i + 1) * cw - 0.010
            add_box(body, (cx0, 0.32, z_back + 0.23), (cx1, 0.49, z_front + 0.04), "sofa-cushion", bevel=0.038, segs=2, smooth=True)
            # `seat_sofa-<n>`: the front-centre edge of each cushion, facing the room.
            self.room.seat(f"sofa-{i + 1}", ((cx0 + cx1) / 2, 0.49, z_front + 0.04), facing=0.0, kind="bench")

        # Sculpted pinched/plumped throw pillows (tapered pillow loft, NOT flat cubes!)
        def add_pillow(center: Point, half_w: float, half_h: float, half_d: float, part: str, trim: str, rot: tuple[float, float, float]) -> None:
            cx, cy, cz = center
            rings_p = []
            for ir in range(5):
                v = -1.0 + 2.0 * ir / 4.0  # -1 bottom to +1 top
                y = cy + half_h * v
                # Plump middle, pinched seams at top/bottom edges
                bulge_z = math.sqrt(max(0.08, 1.0 - 0.85 * v * v))
                flare_x = 1.0 + 0.08 * (v * v)  # subtle corner ear pinch
                ring = []
                for k in range(10):
                    a = 2.0 * math.pi * k / 10.0
                    ca, sa = math.cos(a), math.sin(a)
                    px = cx + half_w * flare_x * math.copysign(abs(ca) ** 0.72, ca)
                    pz = cz + half_d * bulge_z * math.copysign(abs(sa) ** 0.85, sa)
                    ring.append((px, y, pz))
                rings_p.append(ring)
            before = set(body.bm.faces)
            add_loft(body, rings_p, part, closed_u=True, cap_start=True, cap_end=True, smooth=True)
            # Center tuft button on front & back of pillow
            add_ellipsoid(body, (cx, cy, cz + half_d * 0.92), (0.018, 0.018, 0.012), trim, segs=8, rings=3)
            new_faces = [f for f in body.bm.faces if f not in before and f.is_valid]
            new_verts = list({v for f in new_faces for v in f.verts})
            _rot_verts(new_verts, rot, center)

        add_pillow((x0 + 0.44, 0.65, z_back + 0.385), 0.17, 0.17, 0.072, "throw-teal", "gold", (-14.0, 14.0, 10.0))
        add_pillow((x1 - 0.43, 0.64, z_back + 0.385), 0.16, 0.155, 0.070, "rug-gold", "sofa-dark", (-14.0, -16.0, -10.0))

        # Sculpted softly draped teal throw blanket cascading cleanly over backrest onto seat
        # (every spine & normal offset stays well proud of backrest z_back+0.27 and seat y=0.49!)
        bx_c = x1 - 0.72
        spine_n = [
            # ((x, y, z), (ny, nz) outward unit normal)
            ((bx_c, 0.94, z_back - 0.025), (0.0, -1.0)),
            ((bx_c, 1.075, z_back + 0.06), (0.95, -0.30)),
            ((bx_c - 0.01, 1.088, z_back + 0.18), (0.96, 0.28)),
            ((bx_c - 0.015, 1.03, z_back + 0.295), (0.45, 0.89)),
            ((bx_c - 0.025, 0.86, z_back + 0.318), (0.10, 0.995)),
            ((bx_c - 0.025, 0.67, z_back + 0.326), (0.10, 0.995)),
            ((bx_c - 0.005, 0.535, z_back + 0.365), (0.72, 0.69)),
            ((bx_c + 0.02, 0.514, z_back + 0.52), (0.99, 0.14)),
            ((bx_c + 0.04, 0.512, z_back + 0.74), (0.99, 0.14)),
            ((bx_c + 0.045, 0.490, z_front + 0.055), (0.60, 0.80)),
            ((bx_c + 0.04, 0.35, z_front + 0.072), (0.0, 1.0)),
        ]
        n_cols = 9
        go, gi = [], []
        for ir, ((sx, sy, sz), (ny, nz)) in enumerate(spine_n):
            t = ir / (len(spine_n) - 1)
            hw = 0.165 + 0.042 * math.sin(t * math.pi) + 0.018 * math.sin(t * 6.5)
            norm = Vector((0.0, ny, nz)).normalized()
            ro, ri = [], []
            for ic in range(n_cols):
                u = -1.0 + 2.0 * ic / (n_cols - 1)
                # Positive-biased ripples so creases never dip back into the backrest/cushion
                fold = 0.012 * (0.5 + 0.5 * math.cos(u * math.pi * 2.5 + t * 1.2))
                pt = Vector((sx + u * hw, sy, sz)) + norm * fold
                ro.append(tuple(pt + norm * 0.010))
                ri.append(tuple(pt - norm * 0.008))
            go.append(ro)
            gi.append(ri)
        add_solid_sheet(body, go, gi, "throw-teal", smooth=True)
        # Woven gold fringe hem along the drooping front edge of the blanket
        for k in range(7):
            u = -0.82 + 1.64 * k / 6.0
            fx = spine_n[-1][0][0] + u * 0.175
            add_tube(body, [(fx, 0.355, z_front + 0.075), (fx + 0.004 * (k % 2 - 0.5), 0.295, z_front + 0.078)], 0.007, "gold", sides=5)

        # Messy cheese rind & crumpled foil wrapper perched on the left armrest & seat
        add_cheese_rind(body, x0 + 0.09, 0.79, z_front - 0.18, radius=0.082, yaw_deg=42.0)
        add_wrapper(body, x0 + 0.42, 0.49, z_front - 0.12, size=0.13, yaw_deg=-25.0, part="foil")

    # --- 6. Mid-century walnut & brass coffee table (holding `hit_notepad`) ---

    def coffee_table(self) -> None:
        body = self.body
        # Clear of the sofa by a stride, so a guest can walk along to a seat (#4-star interview).
        x0, x1 = -1.46, 0.04
        z0, z1 = -1.78, -1.08
        top_y = 0.46
        # Four splayed dark-walnut legs with tapered brass ferrule feet
        for sx, lx in ((-1, x0 + 0.14), (1, x1 - 0.14)):
            for sz, lz in ((-1, z0 + 0.12), (1, z1 - 0.12)):
                add_tube(
                    body,
                    [(lx + sx * 0.05, 0.0, lz + sz * 0.04), (lx, top_y - 0.04, lz)],
                    [0.020, 0.032],
                    "wood-dark",
                    sides=8,
                )
                add_tube(
                    body,
                    [(lx + sx * 0.05, 0.0, lz + sz * 0.04), (lx + sx * 0.035, 0.09, lz + sz * 0.028)],
                    [0.023, 0.026],
                    "brass",
                    sides=8,
                )
        # Lower shelf holding vinyl LP sleeves (with peeking black vinyl disc!) & glossy magazines
        add_box(body, (x0 + 0.12, 0.17, z0 + 0.10), (x1 - 0.12, 0.20, z1 - 0.10), "wood-dark", bevel=0.006)
        add_box(body, (x0 + 0.22, 0.20, z0 + 0.16), (x0 + 0.56, 0.222, z0 + 0.50), "poster-red", rot_xyz=(0.0, 14.0, 0.0))
        add_lathe(body, x0 + 0.48, z0 + 0.34, [(0.208, 0.15), (0.215, 0.15)], "iron", sides=14, smooth=False)
        add_lathe(body, x0 + 0.48, z0 + 0.34, [(0.214, 0.052), (0.218, 0.052)], "gold", sides=10, smooth=False)
        add_box(body, (x0 + 0.26, 0.222, z0 + 0.18), (x0 + 0.60, 0.244, z0 + 0.52), "poster-violet", rot_xyz=(0.0, -8.0, 0.0))
        add_box(body, (x1 - 0.52, 0.20, z0 + 0.18), (x1 - 0.20, 0.228, z0 + 0.46), "paper", rot_xyz=(0.0, 22.0, 0.0))
        # Sleek bevelled walnut tabletop with flashy brass perimeter rim
        add_box(body, (x0, top_y - 0.048, z0), (x1, top_y, z1), "wood-mid", bevel=0.012, segs=2)
        add_box(body, (x0 - 0.008, top_y - 0.042, z0 - 0.008), (x1 + 0.008, top_y - 0.012, z1 + 0.008), "brass", bevel=0.006)
        # Props on the coffee table beside `hit_notepad` (which sits at x = -0.88..-0.34):
        # Left end: coaster + gold-rimmed coffee mug with curved handle + sculpted cheese wedge
        mx, mz = x0 + 0.19, z0 + 0.25
        add_lathe(body, mx, mz, [(top_y, 0.062), (top_y + 0.008, 0.060)], "brass", sides=12, smooth=False)
        add_lathe(body, mx, mz, [(top_y + 0.008, 0.044), (top_y + 0.106, 0.046)], "poster-teal", sides=12)
        add_lathe(body, mx, mz, [(top_y + 0.098, 0.048), (top_y + 0.110, 0.048)], "gold", sides=12)
        add_lathe(body, mx, mz, [(top_y + 0.092, 0.038), (top_y + 0.098, 0.038)], "wood-dark", sides=10)
        add_tube(
            body,
            [(mx - 0.042, top_y + 0.088, mz), (mx - 0.075, top_y + 0.076, mz), (mx - 0.075, top_y + 0.036, mz), (mx - 0.042, top_y + 0.026, mz)],
            0.008,
            "gold",
            sides=6,
        )
        add_cheese_wedge(body, (x0 + 0.34, top_y, z1 - 0.21), length=0.17, width=0.11, height=0.062, yaw_deg=-28.0)
        # Right end: brass dish, waxed red Edam mini cheese & crumpled paper wrapper
        add_lathe(body, x1 - 0.20, z0 + 0.26, [(top_y, 0.068), (top_y + 0.018, 0.084), (top_y + 0.026, 0.080)], "brass", sides=14)
        add_cheese_wheel(body, x1 - 0.21, top_y, z1 - 0.20, radius=0.075, height=0.050, cut=False, wax="cheese-red-wax")
        add_wrapper(body, x1 - 0.38, top_y, z0 + 0.18, size=0.12, yaw_deg=35.0, part="paper")

    # --- 7. Rehearsal corner (right half: egg-box foam, guitar, amp stack, wedge, mic stand, palm) ---

    def rehearsal_corner(self) -> None:
        body = self.body
        # Sculpted studio egg-box acoustic foam tiles on the back-right wall (3x3 clean grid)
        fx0, fy0 = 3.58, 1.56
        step = 0.42
        for r in range(3):
            for c in range(3):
                tone_c = "foam-light" if (r + c) % 2 == 0 else "foam"
                add_eggbox_tile(
                    body,
                    fx0 + c * step,
                    fy0 + r * step,
                    WALL_Z,
                    0.37,
                    "foam",
                    tone_c,
                    normal_axis="+z",
                    grid=3,
                    depth=0.040,
                )

        # Glowing gold neon-bar sign above the acoustic wall
        add_box(body, (3.44, 2.86, WALL_Z), (4.82, 3.24, WALL_Z + 0.05), "iron", bevel=0.008)
        add_box(body, (3.48, 2.90, WALL_Z + 0.045), (4.78, 2.93, WALL_Z + 0.068), "neon")
        add_box(body, (3.48, 3.17, WALL_Z + 0.045), (4.78, 3.20, WALL_Z + 0.068), "neon")
        self.room.sign("rehearsal-sign", "LIVE · REHEARSAL", "neon", 0.135, (4.13, 3.05, WALL_Z + 0.068), spacing=1.10)

        # Vintage guitar amp stack tucked cleanly against the back-right wall (x = 3.88..4.72)
        ax0, ax1 = 3.88, 4.72
        az0, az1 = WALL_Z + 0.06, WALL_Z + 0.56
        # Bottom speaker cabinet with corner metal protectors & recessed grille
        add_box(body, (ax0, 0.02, az0), (ax1, 0.78, az1), "amp-cab", bevel=0.018)
        for rx in (ax0 + 0.08, ax1 - 0.08):
            for rz in (az0 + 0.08, az1 - 0.08):
                add_lathe(body, rx, rz, [(0.0, 0.028), (0.025, 0.032)], "iron", sides=8, smooth=False)
        for cx_p in (ax0, ax1):
            for cy_p in (0.04, 0.76):
                add_box(body, (cx_p - 0.025, cy_p - 0.025, az1 - 0.03), (cx_p + 0.025, cy_p + 0.025, az1 + 0.015), "steel", bevel=0.004)
        add_box(body, (ax0 + 0.05, 0.07, az1 - 0.01), (ax1 - 0.05, 0.73, az1 + 0.016), "amp-grille")
        # Brass piping border around speaker grille
        add_box(body, (ax0 + 0.045, 0.06, az1 + 0.012), (ax1 - 0.045, 0.082, az1 + 0.024), "brass")
        add_box(body, (ax0 + 0.045, 0.718, az1 + 0.012), (ax1 - 0.045, 0.740, az1 + 0.024), "brass")
        add_box(body, (ax0 + 0.045, 0.06, az1 + 0.012), (ax0 + 0.065, 0.740, az1 + 0.024), "brass")
        add_box(body, (ax1 - 0.065, 0.06, az1 + 0.012), (ax1 - 0.045, 0.740, az1 + 0.024), "brass")
        # Twin recessed speaker cones + dust caps + gold nameplate
        for sx in (ax0 + 0.25, ax1 - 0.25):
            add_disc_z(body, sx, 0.39, az1 + 0.015, az1 + 0.021, 0.155, "iron", sides=14)
            add_disc_z(body, sx, 0.39, az1 + 0.019, az1 + 0.026, 0.052, "amp-grille", sides=10)
        add_box(body, (0.5 * (ax0 + ax1) - 0.13, 0.59, az1 + 0.018), (0.5 * (ax0 + ax1) + 0.13, 0.655, az1 + 0.032), "gold", bevel=0.004)
        # Amp head resting on top of the cabinet with top carrying strap, control plate & knobs
        add_box(body, (ax0 + 0.05, 0.78, az0 + 0.04), (ax1 - 0.05, 1.08, az1 - 0.02), "amp-cab", bevel=0.016)
        add_box(body, (ax0 + 0.085, 0.835, az1 - 0.025), (ax1 - 0.085, 1.00, az1 - 0.002), "brass", bevel=0.004)
        for k in range(6):
            kx = ax0 + 0.16 + k * 0.10
            add_disc_z(body, kx, 0.915, az1 - 0.004, az1 + 0.022, 0.022, "iron", sides=8)
            add_disc_z(body, kx, 0.915, az1 + 0.018, az1 + 0.026, 0.010, "gold", sides=6)
        add_ellipsoid(body, (ax1 - 0.13, 0.96, az1 + 0.006), (0.015, 0.015, 0.015), "bulb", segs=6, rings=3)
        # Leather top strap handle on amp head
        add_tube(
            body,
            [(0.5 * (ax0 + ax1) - 0.12, 1.08, 0.5 * (az0 + az1)), (0.5 * (ax0 + ax1) - 0.06, 1.12, 0.5 * (az0 + az1)), (0.5 * (ax0 + ax1) + 0.06, 1.12, 0.5 * (az0 + az1)), (0.5 * (ax0 + ax1) + 0.12, 1.08, 0.5 * (az0 + az1))],
            0.013,
            "wood-dark",
            sides=6,
        )
        # Stray cheese rind perched on top of the amp head!
        add_cheese_rind(body, ax0 + 0.24, 1.08, 0.5 * (az0 + az1) + 0.04, radius=0.075, yaw_deg=-30.0)

        # Clean sculpted trapezoidal floor stage monitor wedge beside the amp
        wm_x0, wm_x1 = 3.20, 3.74
        wm_z0, wm_z1 = WALL_Z + 0.34, WALL_Z + 0.74
        # Trapezoidal side profile extruded along X (actually rotated slightly toward performers)
        w_piv = (0.5 * (wm_x0 + wm_x1), 0.14, 0.5 * (wm_z0 + wm_z1))
        w_rot = (0.0, -14.0, 0.0)
        # Wedge cabinet body (higher back, low slanted front lip)
        w_pts_yz = [
            (wm_z0, 0.01),
            (wm_z1, 0.01),
            (wm_z1, 0.09),
            (wm_z0 + 0.12, 0.30),
            (wm_z0, 0.26),
        ]
        bm = body.bm
        before = set(bm.faces)
        left_v = [bm.verts.new(blender((wm_x0, y, z))) for z, y in w_pts_yz]
        right_v = [bm.verts.new(blender((wm_x1, y, z))) for z, y in w_pts_yz]
        n_w = len(w_pts_yz)
        w_faces = [bm.faces.new((left_v[k], left_v[(k + 1) % n_w], right_v[(k + 1) % n_w], right_v[k])) for k in range(n_w)]
        w_faces.append(bm.faces.new(list(reversed(left_v))))
        w_faces.append(bm.faces.new(right_v))
        bmesh.ops.recalc_face_normals(bm, faces=w_faces)
        new_wf = [f for f in bm.faces if f not in before and f.is_valid]
        _rot_verts(list({v for f in new_wf for v in f.verts}), w_rot, w_piv)
        _paint(body, new_wf, "amp-cab", smooth=False)
        # Flush speaker grille slab built directly along the sloped front face of the wedge monitor
        g_pts_yz = [
            (wm_z0 + 0.135, 0.285),
            (wm_z1 - 0.025, 0.115),
            (wm_z1 - 0.012, 0.128),
            (wm_z0 + 0.148, 0.298),
        ]
        before_g = set(bm.faces)
        gl_v = [bm.verts.new(blender((wm_x0 + 0.045, y, z))) for z, y in g_pts_yz]
        gr_v = [bm.verts.new(blender((wm_x1 - 0.045, y, z))) for z, y in g_pts_yz]
        g_faces = [bm.faces.new((gl_v[k], gl_v[(k + 1) % 4], gr_v[(k + 1) % 4], gr_v[k])) for k in range(4)]
        g_faces.append(bm.faces.new(list(reversed(gl_v))))
        g_faces.append(bm.faces.new(gr_v))
        bmesh.ops.recalc_face_normals(bm, faces=g_faces)
        new_gf = [f for f in bm.faces if f not in before_g and f.is_valid]
        _rot_verts(list({v for f in new_gf for v in f.verts}), w_rot, w_piv)
        _paint(body, new_gf, "amp-grille", smooth=False)
        add_box(body, (wm_x0 + 0.04, 0.065, wm_z1 - 0.022), (wm_x1 - 0.04, 0.090, wm_z1 + 0.008), "brass", rot_xyz=w_rot, pivot=w_piv)

        # Contoured red-and-gold electric guitar mounted cleanly on the wall between window & foam!
        add_electric_guitar(body, 3.16, 1.96, WALL_Z + 0.055, body_part="guitar-red", guard_part="gold", wall_hanger=True)

        # Sculpted potted studio palm in the far-right corner (x = 4.96, z = -2.48)
        add_potted_palm(body, 4.96, -2.48, scale=1.02)

        # Signature MIC STAND in the rehearsal corner (x = 2.62, z = -2.62)
        mx, mz = 2.62, -2.62
        add_lathe(body, mx, mz, [(0.0, 0.195), (0.028, 0.185), (0.058, 0.055)], "iron", sides=16)
        add_lathe(body, mx, mz, [(0.056, 0.038), (0.115, 0.025)], "brass", sides=10)
        add_tube(body, [(mx, 0.06, mz), (mx, 1.36, mz)], 0.014, "steel", sides=10)
        add_lathe(body, mx, mz, [(0.86, 0.025), (0.93, 0.025)], "iron", sides=10)
        add_lathe(body, mx, mz, [(0.88, 0.028), (0.91, 0.028)], "brass", sides=10)
        add_ellipsoid(body, (mx, 1.36, mz), (0.030, 0.030, 0.030), "iron", segs=8, rings=4)
        # Angled boom arm with brass counterweight
        boom_back = (mx + 0.24, 1.24, mz - 0.14)
        boom_tip = (mx - 0.30, 1.54, mz + 0.18)
        add_tube(body, [boom_back, boom_tip], 0.011, "steel-light", sides=8)
        add_ellipsoid(body, boom_back, (0.030, 0.030, 0.030), "brass", segs=8, rings=4)
        # Classic vintage chrome ribbed rockstar microphone (Shure-55 Elvis silhouette!)
        add_box(body, (boom_tip[0] - 0.022, boom_tip[1] - 0.018, boom_tip[2] - 0.022), (boom_tip[0] + 0.022, boom_tip[1] + 0.038, boom_tip[2] + 0.022), "iron")
        mic_c = (boom_tip[0] - 0.03, boom_tip[1] + 0.075, boom_tip[2] + 0.02)
        add_ellipsoid(body, mic_c, (0.044, 0.062, 0.046), "steel-light", segs=12, rings=6, rot_xyz=(18.0, 26.0, 14.0))
        add_ellipsoid(body, mic_c, (0.048, 0.012, 0.048), "brass", segs=10, rings=4, rot_xyz=(18.0, 26.0, 14.0))
        add_ellipsoid(body, (mic_c[0], mic_c[1] + 0.022, mic_c[2]), (0.046, 0.008, 0.046), "iron", segs=10, rings=3, rot_xyz=(18.0, 26.0, 14.0))
        add_ellipsoid(body, (mic_c[0], mic_c[1] - 0.022, mic_c[2]), (0.046, 0.008, 0.046), "iron", segs=10, rings=3, rot_xyz=(18.0, 26.0, 14.0))
        # Coiled black XLR cable snaking from mic stand to guitar amp
        add_tube(
            body,
            [
                (mx + 0.02, 0.018, mz + 0.06),
                (mx + 0.36, 0.015, mz + 0.22),
                (mx + 0.78, 0.015, mz + 0.08),
                (3.62, 0.015, mz - 0.10),
                (ax0 + 0.08, 0.018, az1 + 0.04),
            ],
            0.012,
            "iron",
            sides=6,
        )

    # --- 8. Side & right-wing studio furnishings (rich backdrops for close-ups!) ---

    def side_and_front_furniture(self) -> None:
        """Furnishes the right wing (`x = 5.4..8.1`, well outside walkable `x <= 4.10` and outside
        `cam_main`'s frame) so `closeup-rival.png` and `closeup-tina-turnip.png` show Bark's
        lived-in studio penthouse: walnut vinyl credenza, brass trophy, guitar rack, flight case,
        and a velvet studio stool."""
        body = self.body
        rx = WALL_RIGHT

        # 1. Mid-century walnut & brass studio credenza against right wall (`z = -1.65..+0.55`)
        cx0, cx1 = rx - 0.62, rx - 0.08
        cz0, cz1 = -1.65, 0.55
        ctop = 0.84
        for lx in (cx0 + 0.08, cx1 - 0.08):
            for lz in (cz0 + 0.12, 0.5 * (cz0 + cz1), cz1 - 0.12):
                add_lathe(body, lx, lz, [(0.0, 0.020), (0.20, 0.032)], "brass", sides=8)
        add_box(body, (cx0, 0.20, cz0), (cx1, ctop, cz1), "wood-dark", bevel=0.012)
        add_box(body, (cx0 - 0.015, ctop - 0.04, cz0 - 0.015), (cx1 + 0.015, ctop + 0.012, cz1 + 0.015), "wood-mid", bevel=0.008)
        # Three cabinet doors with brass recessed pulls
        for i in range(3):
            dz0 = cz0 + 0.06 + i * 0.70
            dz1 = dz0 + 0.64
            add_box(body, (cx0 - 0.014, 0.26, dz0), (cx0 + 0.012, ctop - 0.07, dz1), "wood-warm", bevel=0.006)
            add_box(body, (cx0 - 0.028, 0.50, 0.5 * (dz0 + dz1) - 0.06), (cx0 - 0.012, 0.54, 0.5 * (dz0 + dz1) + 0.06), "gold", bevel=0.003)
        # Props on the credenza: gold music award trophy, vinyl crate, and stray cheese wedge!
        # Gold Pop-Star Trophy at z = -0.10
        tx, tz = 0.5 * (cx0 + cx1), -0.10
        add_box(body, (tx - 0.09, ctop + 0.01, tz - 0.09), (tx + 0.09, ctop + 0.11, tz + 0.09), "iron", bevel=0.006)
        add_box(body, (tx - 0.094, ctop + 0.04, tz - 0.055), (tx - 0.085, ctop + 0.085, tz + 0.055), "gold")
        add_lathe(
            body,
            tx,
            tz,
            [
                (ctop + 0.11, 0.045), (ctop + 0.18, 0.022), (ctop + 0.24, 0.026),
                (ctop + 0.34, 0.095), (ctop + 0.42, 0.110), (ctop + 0.44, 0.092),
            ],
            "gold",
            sides=12,
        )
        # Upright stacked vinyl records on the credenza (`z = -1.28..-0.78`)
        for k, col in enumerate(("poster-red", "poster-teal", "poster-violet", "gold", "paper", "poster-red", "poster-teal")):
            vz = -1.26 + k * 0.065
            add_box(body, (tx - 0.16, ctop + 0.012, vz), (tx + 0.16, ctop + 0.33, vz + 0.036), col, bevel=0.003)
        add_cheese_wedge(body, (tx, ctop + 0.012, 0.28), length=0.18, width=0.12, height=0.065, yaw_deg=110.0)

        # 2. Black road-worn flight case & velvet studio stool tucked near back-right corner
        add_box(body, (5.85, 0.0, WALL_Z + 0.16), (6.85, 0.54, WALL_Z + 0.68), "iron", bevel=0.014)
        for ex in (5.85, 6.85):
            add_box(body, (ex - 0.022, 0.0, WALL_Z + 0.15), (ex + 0.022, 0.55, WALL_Z + 0.69), "steel")
        add_box(body, (6.22, 0.24, WALL_Z + 0.67), (6.48, 0.34, WALL_Z + 0.71), "brass", bevel=0.004)
        # Velvet studio barstool beside the credenza (`x = 6.55, z = -1.15`)
        sx, sz = 6.55, -1.15
        for k in range(4):
            a = math.radians(45 + 90 * k)
            add_tube(body, [(sx + 0.20 * math.cos(a), 0.0, sz + 0.20 * math.sin(a)), (sx + 0.13 * math.cos(a), 0.64, sz + 0.13 * math.sin(a))], [0.014, 0.018], "iron", sides=6)
        add_lathe(body, sx, sz, [(0.24, 0.175), (0.265, 0.175)], "brass", sides=14, cap_bottom=False, cap_top=False)
        add_lathe(body, sx, sz, [(0.62, 0.18), (0.65, 0.20), (0.72, 0.20), (0.74, 0.17)], "sofa-cushion", sides=14)

        # 3. Studio double guitar floor rack along right wall (`x = 7.45, z = 1.10..2.10`)
        gx_r = rx - 0.55
        add_box(body, (gx_r - 0.24, 0.0, 1.10), (gx_r + 0.24, 0.04, 2.10), "iron", bevel=0.006)
        for gz_bar in (1.14, 2.06):
            add_tube(body, [(gx_r + 0.18, 0.02, gz_bar), (gx_r + 0.18, 0.68, gz_bar)], 0.014, "iron", sides=6)
        add_tube(body, [(gx_r + 0.18, 0.68, 1.14), (gx_r + 0.18, 0.68, 2.06)], 0.014, "brass", sides=6)
        # Two spare electric guitars resting cleanly against the rack crossbar (facing -X)
        add_electric_guitar(body, gx_r + 0.08, 0.36, 1.40, body_part="guitar-teal", guard_part="paper", rot_xyz=(0.0, -90.0, 10.0), wall_hanger=False)
        add_electric_guitar(body, gx_r + 0.08, 0.36, 1.82, body_part="wood-warm", guard_part="gold", rot_xyz=(0.0, -90.0, 10.0), wall_hanger=False)

    # --- 9. Cheese rinds and wrappers scattered across the flat ---

    def scattered_cheese_mess(self) -> None:
        body = self.body
        rinds = (
            (-1.82, 0.012, -1.26, 0.11, 22.0, "cheese-rind"),
            (-0.18, 0.012, -1.18, 0.10, 145.0, "cheese-red-wax"),
            (-2.05, 0.003, -0.78, 0.095, -50.0, "cheese-rind"),
            (0.45, 0.003, -1.62, 0.105, 85.0, "cheese-rind"),
            (1.62, 0.010, -2.52, 0.095, -18.0, "cheese-red-wax"),
            (-3.28, 0.003, -1.62, 0.09, 110.0, "cheese-rind"),
        )
        for cx, cy, cz, r, yaw, wax in rinds:
            add_cheese_rind(body, cx, cy, cz, radius=r, yaw_deg=yaw, wax=wax)

        wrappers = (
            (-1.45, 0.012, -1.16, 0.15, 18.0, "paper"),
            (-0.42, 0.012, -1.12, 0.14, -36.0, "foil"),
            (-2.12, 0.003, -1.55, 0.16, 62.0, "paper"),
            (0.18, 0.012, -1.28, 0.13, -12.0, "foil"),
            (1.22, 0.003, -2.08, 0.14, 44.0, "paper"),
            (2.05, 0.010, -2.68, 0.13, -68.0, "foil"),
            (-3.12, 0.003, -1.96, 0.14, 12.0, "foil"),
        )
        for cx, cy, cz, sz, yaw, part in wrappers:
            add_wrapper(body, cx, cy, cz, size=sz, yaw_deg=yaw, part=part)

        add_cheese_wedge(body, (-1.88, 0.012, -1.85), length=0.17, width=0.11, height=0.062, yaw_deg=34.0)
        add_cheese_wedge(body, (0.36, 0.012, -2.26), length=0.14, width=0.09, height=0.052, yaw_deg=-115.0)

    # --- 10. Hotspot: Entrance door (`hit_door` with `leaf_door` & `spawn_door`) ---

    def door(self) -> None:
        d = self.room.body()
        x0, x1 = -4.52, -3.52
        z = WALL_Z + 0.01
        # Hollow stepped moulded dark outer door architrave (left jamb, right jamb, top lintel)
        # so when `leaf_door` swings open, the dark `#141218` doorway shows cleanly with no brown slab!
        add_box(d, (x0 - 0.12, 0.0, z), (x0, 2.38, z + 0.095), "door-frame", bevel=0.008)
        add_box(d, (x1, 0.0, z), (x1 + 0.12, 2.38, z + 0.095), "door-frame", bevel=0.008)
        add_box(d, (x0 - 0.12, 2.28, z), (x1 + 0.12, 2.38, z + 0.095), "door-frame", bevel=0.008)
        add_box(d, (x0 - 0.17, 2.36, z), (x1 + 0.17, 2.46, z + 0.145), "door-frame", bevel=0.011)
        add_box(d, (x0 - 0.14, 2.335, z + 0.08), (x1 + 0.14, 2.375, z + 0.132), "brass", bevel=0.004)
        # Brass barrel hinges seated cleanly on the left jamb (stay on frame when door swings!)
        for hy in (0.38, 1.18, 1.94):
            add_lathe(d, x0 - 0.018, z + 0.095, [(hy - 0.042, 0.014), (hy + 0.042, 0.014)], "brass", sides=8)
        # Moving door leaf (`door-leaf` is the material split into `leaf_door`!)
        add_box(d, (x0, 0.01, z + 0.02), (x1, 2.28, z + 0.105), "door-leaf")
        # Raised lacquered door panels with gold trim fillets (inside the leaf's bounds -> swing with leaf!)
        for py0, py1 in ((0.24, 0.96), (1.16, 2.08)):
            add_box(d, (x0 + 0.13, py0, z + 0.095), (x1 - 0.13, py1, z + 0.128), "door-panel", bevel=0.008)
            add_box(d, (x0 + 0.16, py0 + 0.03, z + 0.122), (x1 - 0.16, py1 - 0.03, z + 0.134), "brass")
            add_box(d, (x0 + 0.19, py0 + 0.06, z + 0.128), (x1 - 0.19, py1 - 0.06, z + 0.142), "door-panel", bevel=0.005)
        # Brass kickplate, peephole & flashy lever handle on right stile (inside leaf bounds!)
        add_box(d, (x0 + 0.04, 0.02, z + 0.102), (x1 - 0.04, 0.14, z + 0.122), "brass")
        add_disc_z(d, 0.5 * (x0 + x1), 1.66, z + 0.135, z + 0.152, 0.034, "gold", sides=10)
        add_disc_z(d, 0.5 * (x0 + x1), 1.66, z + 0.150, z + 0.158, 0.016, "iron", sides=8)
        add_box(d, (x1 - 0.14, 0.98, z + 0.10), (x1 - 0.06, 1.16, z + 0.126), "brass", bevel=0.005)
        add_disc_z(d, x1 - 0.10, 1.07, z + 0.124, z + 0.145, 0.024, "gold", sides=10)
        add_box(d, (x1 - 0.22, 1.055, z + 0.135), (x1 - 0.08, 1.088, z + 0.178), "gold", bevel=0.007)
        # Flashy gold plaque above the door (outside `top=2.28`, stays on wall)
        add_box(d, (x0 + 0.16, 2.52, z + 0.01), (x1 - 0.16, 2.79, z + 0.082), "iron", bevel=0.007)
        add_box(d, (x0 + 0.19, 2.54, z + 0.075), (x1 - 0.19, 2.57, z + 0.095), "gold")
        add_box(d, (x0 + 0.19, 2.74, z + 0.075), (x1 - 0.19, 2.77, z + 0.095), "gold")
        sign_d = self.room.sign("door-sign", "PENTHOUSE B", "gold", 0.105, (0.5 * (x0 + x1), 2.655, z + 0.092), spacing=1.08)
        # Doormat on the floor in front of the door (outside leaf's proud box)
        add_box(d, (x0 - 0.04, 0.002, z + 0.18), (x1 + 0.04, 0.022, z + 0.72), "mat", bevel=0.006)
        add_box(d, (x0 + 0.03, 0.018, z + 0.24), (x1 - 0.03, 0.025, z + 0.66), "brass")
        add_box(d, (x0 + 0.07, 0.020, z + 0.28), (x1 - 0.07, 0.027, z + 0.62), "mat")
        door_obj = d.finish("door")
        self.room.hotspot("door", door_obj, sign_d, strict=False)
        self.room.leaf(door_obj, ["door-leaf"], proud=0.10, top=2.28)

    # --- 11. Hotspot: Retro-glam open fridge spilling cheese (`hit_fridge`) ---

    def fridge(self) -> None:
        f = self.room.body()  # open: glowing inside, cheese, the door swung wide, the spill
        s = self.room.body()  # the shell, drawn in both states
        c = self.room.body()  # the closed door (`hit_fridge-closed`, until the player opens it)
        x0, x1 = -3.14, -2.24
        z0, z1 = WALL_Z + 0.06, WALL_Z + 0.74
        h = 1.94
        wall_t = 0.072

        # Retro-glam Smeg-style cream fridge shell with rounded corners, feet & domed crown
        for fx in (x0 + 0.10, x1 - 0.10):
            for fz_f in (z0 + 0.10, z1 - 0.10):
                add_lathe(s, fx, fz_f, [(0.0, 0.036), (0.045, 0.044)], "steel", sides=10)
        add_box(s, (x0, 0.04, z0), (x1, h - 0.04, z0 + wall_t), "fridge", bevel=0.016, segs=2)
        add_box(s, (x0, 0.04, z0), (x0 + wall_t, h - 0.04, z1), "fridge", bevel=0.016, segs=2)
        add_box(s, (x1 - wall_t, 0.04, z0), (x1, h - 0.04, z1), "fridge", bevel=0.016, segs=2)
        add_box(s, (x0, 0.04, z0), (x1, 0.16, z1), "fridge-shade", bevel=0.014)
        # Softly crowned retro roof & teal/chrome brow trim
        add_box(s, (x0 - 0.012, h - 0.10, z0 - 0.01), (x1 + 0.012, h + 0.035, z1 + 0.018), "fridge", bevel=0.036, segs=2, smooth=True)
        add_box(s, (x0 - 0.015, h - 0.062, z1 + 0.008), (x1 + 0.015, h - 0.016, z1 + 0.030), "fridge-teal", bevel=0.006)
        add_box(s, (0.5 * (x0 + x1) - 0.17, h - 0.052, z1 + 0.024), (0.5 * (x0 + x1) + 0.17, h - 0.016, z1 + 0.042), "gold", bevel=0.005)
        # Subtle dark rubber gasket rim around the open front mouth
        for gx0, gy0, gx1, gy1 in (
            (x0 + 0.04, 0.14, x0 + wall_t + 0.006, h - 0.09),
            (x1 - wall_t - 0.006, 0.14, x1 - 0.04, h - 0.09),
            (x0 + 0.04, h - 0.11, x1 - 0.04, h - 0.08),
        ):
            add_box(s, (gx0, gy0, z1 - 0.012), (gx1, gy1, z1 + 0.010), "fridge-shade")
        # Stepped chrome door hinges on the left edge
        for hy in (0.28, h - 0.22):
            add_box(s, (x0 - 0.025, hy - 0.035, z1 - 0.03), (x0 + 0.020, hy + 0.035, z1 + 0.035), "steel-light", bevel=0.006)

        # Warm glowing interior: cream side/back liner + distinct glowing top lamp housing + warm back diffuser
        add_box(f, (x0 + wall_t, 0.16, z0 + wall_t), (x1 - wall_t, h - 0.10, z0 + wall_t + 0.028), "fridge-inner")
        # Top interior fridge light fixture & warm upper/mid glow panel (`lamp-inner` is self-lit!)
        add_box(f, (x0 + 0.18, h - 0.20, z0 + wall_t + 0.02), (x1 - 0.18, h - 0.11, z0 + wall_t + 0.11), "lamp-inner", bevel=0.012)
        add_box(f, (x0 + 0.11, 0.34, z0 + wall_t + 0.02), (x1 - 0.11, h - 0.22, z0 + wall_t + 0.038), "lamp-inner")
        # Side shelf support brackets inside fridge
        for sy in (0.50, 0.89, 1.28, 1.62):
            add_box(f, (x0 + wall_t, sy - 0.022, z0 + wall_t + 0.02), (x1 - wall_t, sy, z1 - 0.045), "steel-light")
            add_box(f, (x0 + wall_t, sy - 0.026, z1 - 0.058), (x1 - wall_t, sy + 0.008, z1 - 0.032), "fridge-teal", bevel=0.004)

        if STAR:
            # Paws's fridge: milk, only milk, on every shelf
            for sy, scale in ((1.62, 0.8), (1.28, 1.0), (0.89, 1.0), (0.50, 1.0), (0.22, 1.0)):
                for k in range(4):
                    bx_m = x0 + 0.20 + k * (x1 - x0 - 0.40) / 3.0
                    bz_m = z0 + (0.34 if k % 2 == 0 else 0.44)
                    milk_bottle(f, bx_m, sy, bz_m, scale)

        # Top shelf (1.62): stacked red-wax Edam rounds, pale Brie stack & Swiss wedge
        add_cheese_wheel(f, x0 + 0.25, 1.62, z0 + 0.36, radius=0.11, height=0.115, cut=False, wax="cheese-red-wax")
        add_cheese_wheel(f, x0 + 0.50, 1.62, z0 + 0.34, radius=0.12, height=0.075, cut=False, wax="cheese-pale")
        add_cheese_wheel(f, x0 + 0.50, 1.695, z0 + 0.34, radius=0.105, height=0.070, cut=False, wax="cheese-pale")
        add_cheese_wedge(f, (x1 - 0.20, 1.62, z0 + 0.42), length=0.19, width=0.13, height=0.09, yaw_deg=140.0)

        # Upper-mid shelf (1.28): huge notched golden cheddar wheel + pair of sculpted wedges
        add_cheese_wheel(f, x0 + 0.32, 1.28, z0 + 0.38, radius=0.17, height=0.13, cut=True, yaw_deg=-25.0)
        add_cheese_wedge(f, (x1 - 0.24, 1.28, z0 + 0.42), length=0.22, width=0.15, height=0.11, yaw_deg=-150.0)
        add_cheese_wedge(f, (x1 - 0.26, 1.39, z0 + 0.40), length=0.18, width=0.12, height=0.085, yaw_deg=20.0)

        # Lower-mid shelf (0.89): stacked beveled cheddar & Brie wheels + precarious tipping wedge!
        add_cheese_wheel(f, x0 + 0.29, 0.89, z0 + 0.38, radius=0.155, height=0.12, cut=False, wax="cheese-rind")
        add_cheese_wheel(f, x0 + 0.29, 1.01, z0 + 0.38, radius=0.13, height=0.095, cut=True, wax="cheese-pale", yaw_deg=35.0)
        add_cheese_wheel(f, x1 - 0.26, 0.89, z0 + 0.40, radius=0.15, height=0.11, cut=True, wax="cheese-red-wax", yaw_deg=55.0)
        add_cheese_wedge(f, (x0 + 0.50, 0.87, z1 - 0.02), length=0.22, width=0.14, height=0.09, yaw_deg=78.0, tilt_deg=-18.0)

        # Bottom shelf (0.50) & crisper drawer (0.16): overflowing wheels & wedges tumbling forward
        add_cheese_wheel(f, x0 + 0.30, 0.50, z0 + 0.40, radius=0.17, height=0.12, cut=False, wax="cheese-rind")
        add_cheese_wedge(f, (x1 - 0.26, 0.50, z0 + 0.42), length=0.24, width=0.16, height=0.11, yaw_deg=110.0)
        # Open crisper drawer tray pulled slightly out
        add_box(f, (x0 + 0.11, 0.16, z0 + 0.14), (x1 - 0.11, 0.24, z1 + 0.04), "fridge-teal", bevel=0.008)
        add_box(f, (0.5 * (x0 + x1) - 0.12, 0.19, z1 + 0.03), (0.5 * (x0 + x1) + 0.12, 0.22, z1 + 0.065), "steel-light", bevel=0.004)
        add_cheese_wheel(f, x0 + 0.44, 0.22, z0 + 0.44, radius=0.19, height=0.12, cut=True, yaw_deg=10.0)
        add_cheese_wedge(f, (x0 + 0.24, 0.22, z1 - 0.02), length=0.22, width=0.14, height=0.09, yaw_deg=55.0)

        # Open retro fridge door swung wide open OUT into the room (-96 deg on left hinge)
        hinge = (x0, 0.0, z1)
        door_w = x1 - x0
        open_deg = -96.0
        add_box(
            f,
            (x0, 0.06, z1),
            (x0 + door_w, h - 0.05, z1 + 0.095),
            "fridge",
            bevel=0.024,
            segs=2,
            rot_xyz=(0.0, open_deg, 0.0),
            pivot=hinge,
        )
        add_box(
            f,
            (x0 + 0.075, 0.15, z1 - 0.022),
            (x0 + door_w - 0.075, h - 0.15, z1 + 0.012),
            "fridge-inner",
            bevel=0.008,
            rot_xyz=(0.0, open_deg, 0.0),
            pivot=hinge,
        )
        # Three interior door racks holding sculpted bottles, cheese jars, and mini cheese wheels (no plain boxes!)
        for idx_d, dy in enumerate((0.46, 0.96, 1.44)):
            add_box(
                f,
                (x0 + 0.09, dy, z1 - 0.14),
                (x0 + door_w - 0.09, dy + 0.072, z1 - 0.005),
                "fridge-teal",
                bevel=0.006,
                rot_xyz=(0.0, open_deg, 0.0),
                pivot=hinge,
            )
            add_box(
                f,
                (x0 + 0.09, dy + 0.065, z1 - 0.145),
                (x0 + door_w - 0.09, dy + 0.082, z1 - 0.125),
                "steel-light",
                rot_xyz=(0.0, open_deg, 0.0),
                pivot=hinge,
            )
            # Populate each rack with recognizable bottles / jars / waxed cheeses (rotated with door!)
            before_rack = set(f.bm.faces)
            if idx_d == 0:
                # Bottom door rack: two tall milk/cream bottles + mini Edam
                for bx_b, b_col, cap_col in ((x0 + 0.24, "paper", "poster-red"), (x0 + 0.44, "milk" if STAR else "cheese-pale", "milk-cap" if STAR else "gold")):
                    add_lathe(f, bx_b, z1 - 0.072, [(dy + 0.02, 0.052), (dy + 0.18, 0.052), (dy + 0.24, 0.024), (dy + 0.28, 0.024)], b_col, sides=10)
                    add_lathe(f, bx_b, z1 - 0.072, [(dy + 0.275, 0.028), (dy + 0.305, 0.028)], cap_col, sides=10)
                add_cheese_wheel(f, x0 + 0.68, dy + 0.02, z1 - 0.072, radius=0.075, height=0.075, cut=False, wax="cheese-red-wax")
            elif STAR:
                for bx_b in (x0 + 0.24, x0 + 0.44, x0 + 0.64):
                    milk_bottle(f, bx_b, dy + 0.02, z1 - 0.072, 0.9)
            elif idx_d == 1:
                # Mid door rack: cheese spread jars + wedge
                for bx_j, j_col in ((x0 + 0.24, "cheese"), (x0 + 0.44, "cheese-rind")):
                    add_lathe(f, bx_j, z1 - 0.072, [(dy + 0.02, 0.055), (dy + 0.14, 0.055), (dy + 0.155, 0.046)], j_col, sides=10)
                    add_lathe(f, bx_j, z1 - 0.072, [(dy + 0.15, 0.054), (dy + 0.18, 0.054)], "poster-red", sides=10)
                add_cheese_wedge(f, (x0 + 0.66, dy + 0.02, z1 - 0.072), length=0.16, width=0.10, height=0.07, yaw_deg=15.0)
            else:
                # Top door rack: stacked Brie round + butter/cheese wedge + mini bottle
                add_cheese_wheel(f, x0 + 0.28, dy + 0.02, z1 - 0.072, radius=0.088, height=0.07, cut=False, wax="cheese-pale")
                add_cheese_wedge(f, (x0 + 0.56, dy + 0.02, z1 - 0.072), length=0.17, width=0.10, height=0.07, yaw_deg=-25.0)
            rack_faces = [fc for fc in f.bm.faces if fc not in before_rack and fc.is_valid]
            _rot_verts(list({v for fc in rack_faces for v in fc.verts}), (0.0, open_deg, 0.0), hinge)

        # Curved chrome D-handle on the outer edge of the swung door
        before_h = set(f.bm.faces)
        hx = x0 + door_w - 0.075
        add_tube(
            f,
            [(hx, 0.96, z1 + 0.09), (hx, 0.98, z1 + 0.17), (hx, 1.38, z1 + 0.17), (hx, 1.40, z1 + 0.09)],
            0.020,
            "steel-light",
            sides=8,
        )
        h_faces = [fc for fc in f.bm.faces if fc not in before_h and fc.is_valid]
        _rot_verts(list({v for fc in h_faces for v in fc.verts}), (0.0, open_deg, 0.0), hinge)

        # Tumbled heap of spilled cheese right in front of the open fridge!
        add_cheese_wheel(f, -2.56, 0.002, z1 + 0.28, radius=0.18, height=0.11, cut=True, yaw_deg=28.0)
        add_cheese_wedge(f, (-2.24, 0.002, z1 + 0.20), length=0.24, width=0.15, height=0.095, yaw_deg=-35.0)
        add_cheese_wedge(f, (-2.80, 0.002, z1 + 0.48), length=0.21, width=0.13, height=0.085, yaw_deg=118.0)
        add_cheese_wedge(f, (-2.38, 0.002, z1 + 0.52), length=0.19, width=0.12, height=0.075, yaw_deg=42.0)
        add_cheese_wheel(f, -2.68, 0.112, z1 + 0.24, radius=0.10, height=0.075, cut=False, wax="cheese-red-wax")
        add_cheese_rind(f, -2.10, 0.002, z1 + 0.38, radius=0.10, yaw_deg=65.0)
        add_wrapper(f, -2.56, 0.002, z1 + 0.64, size=0.17, yaw_deg=-22.0, part="paper")
        add_wrapper(f, -2.90, 0.002, z1 + 0.18, size=0.15, yaw_deg=48.0, part="foil")

        # Flashy gold-and-black retro boombox (with antenna & cassette deck) + cheese wedge on top!
        bx0, bx1 = x0 + 0.08, x0 + 0.56
        by0 = h + 0.032
        add_box(s, (bx0, by0, z0 + 0.22), (bx1, by0 + 0.22, z0 + 0.46), "iron", bevel=0.012)
        for sx in (bx0 + 0.105, bx1 - 0.105):
            add_disc_z(s, sx, by0 + 0.11, z0 + 0.455, z0 + 0.474, 0.074, "brass", sides=14)
            add_disc_z(s, sx, by0 + 0.11, z0 + 0.470, z0 + 0.482, 0.052, "amp-grille", sides=12)
            add_disc_z(s, sx, by0 + 0.11, z0 + 0.478, z0 + 0.488, 0.020, "steel-light", sides=8)
        # Cassette deck window & tuner dial
        add_box(s, (bx0 + 0.19, by0 + 0.055, z0 + 0.455), (bx1 - 0.19, by0 + 0.145, z0 + 0.474), "steel-light")
        add_box(s, (bx0 + 0.19, by0 + 0.165, z0 + 0.455), (bx1 - 0.19, by0 + 0.195, z0 + 0.474), "bulb")
        add_tube(s, [(bx0 + 0.07, by0 + 0.22, z0 + 0.34), (bx0 + 0.07, by0 + 0.29, z0 + 0.34), (bx1 - 0.07, by0 + 0.29, z0 + 0.34), (bx1 - 0.07, by0 + 0.22, z0 + 0.34)], 0.012, "steel-light", sides=6)
        # Angled telescopic chrome antenna
        add_tube(s, [(bx1 - 0.05, by0 + 0.22, z0 + 0.27), (bx1 + 0.12, by0 + 0.50, z0 + 0.27)], [0.007, 0.004], "steel-light", sides=6)
        add_cheese_wedge(s, (x1 - 0.17, h + 0.032, z0 + 0.40), length=0.20, width=0.13, height=0.085, yaw_deg=-20.0)

        s.finish("fridge-shell")
        self.room.hotspot("fridge", f.finish("fridge"), strict=False)

        # The closed door, shut flush on the front until the player opens it (`hit_fridge-closed`).
        add_box(c, (x0, 0.06, z1), (x1, h - 0.05, z1 + 0.095), "fridge", bevel=0.024, segs=2)
        # Teal belt trim and gold badge across the door
        add_box(c, (x0 + 0.02, 1.10, z1 + 0.090), (x1 - 0.02, 1.15, z1 + 0.108), "fridge-teal", bevel=0.006)
        add_box(c, (0.5 * (x0 + x1) - 0.12, 1.50, z1 + 0.090), (0.5 * (x0 + x1) + 0.12, 1.55, z1 + 0.110), "gold", bevel=0.005)
        # Chrome D-handle on the free (right) edge
        hx_c = x1 - 0.075
        add_tube(
            c,
            [(hx_c, 0.96, z1 + 0.09), (hx_c, 0.98, z1 + 0.17), (hx_c, 1.38, z1 + 0.17), (hx_c, 1.40, z1 + 0.09)],
            0.020,
            "steel-light",
            sides=8,
        )
        # A cheese-yellow magnet and a curled note: a hint at what's inside
        add_disc_z(c, x0 + 0.24, 1.32, z1 + 0.095, z1 + 0.115, 0.045, "milk-cap" if STAR else "cheese", sides=10)
        add_box(c, (x0 + 0.20, 1.18, z1 + 0.096), (x0 + 0.36, 1.30, z1 + 0.102), "paper", rot_xyz=(0.0, 0.0, 6.0), pivot=(x0 + 0.28, 1.24, z1 + 0.1))
        self.room.hotspot("fridge-closed", c.finish("fridge-closed"), strict=False)

    # --- 12. Hotspot: Bark's sculpted pop-art poster & gold discs (`hit_posters`) ---

    def posters(self) -> None:
        p = self.room.body()
        z = WALL_Z + 0.01

        # A. Centerpiece Large Framed Concert Poster of Bark Anthony (x = -1.26..+0.02, y = 1.48..3.10)
        px0, px1, py0, py1 = -1.26, 0.02, 1.48, 3.10
        pmx = 0.5 * (px0 + px1)
        # Stepped mitered gold frame + dark concert backdrop + hanging wires
        add_box(p, (px0, py0, z), (px1, py1, z + 0.056), "gold", bevel=0.012)
        add_box(p, (px0 + 0.055, py0 + 0.055, z + 0.048), (px1 - 0.055, py1 - 0.055, z + 0.068), "brass")
        add_box(p, (px0 + 0.075, py0 + 0.075, z + 0.054), (px1 - 0.075, py1 - 0.075, z + 0.072), "poster-bg")
        for wx in (px0 + 0.24, px1 - 0.24):
            add_tube(p, [(wx, py1 - 0.01, z + 0.022), (wx, PIC_RAIL_Y, z + 0.022)], 0.004, "iron", sides=4, smooth=False)

        # Bold graphic pop-art spotlight burst & crimson concert banners
        add_box(p, (px0 + 0.075, py0 + 0.27, z + 0.070), (px1 - 0.075, py0 + 0.39, z + 0.078), "poster-red")
        add_box(p, (px0 + 0.075, py1 - 0.39, z + 0.070), (px1 - 0.075, py1 - 0.28, z + 0.078), "poster-red")
        add_disc_z(p, pmx, 2.24, z + 0.068, z + 0.078, 0.45, "poster-violet", sides=18)
        # Stylized diagonal spotlight rays behind Bark
        for ang_deg in (-52.0, -18.0, 18.0, 52.0):
            a0, a1 = math.radians(ang_deg - 7.5), math.radians(ang_deg + 7.5)
            ray_poly = [
                (pmx, 2.18),
                (pmx + 0.44 * math.sin(a0), 2.18 + 0.44 * math.cos(a0)),
                (pmx + 0.44 * math.sin(a1), 2.18 + 0.44 * math.cos(a1)),
            ]
            add_prism_z(p, ray_poly, z + 0.074, z + 0.080, "poster-red")
        add_disc_z(p, pmx, 2.24, z + 0.077, z + 0.084, 0.33, "gold", sides=16)
        add_disc_z(p, pmx, 2.24, z + 0.080, z + 0.086, 0.30, "poster-red", sides=16)

        if STAR:
            self._paws_portrait(p, pmx, py0, z)
        else:
            self._bark_portrait(p, pmx, py0, z)

        # Poster typography in Bebas Neue
        star_name = protagonist_name().upper()
        s_top = self.room.sign("poster-bark-top", star_name if STAR else "BARK ANTHONY", "gold", 0.165, (pmx, py1 - 0.17, z + 0.085), spacing=1.08)
        s_bot = self.room.sign("poster-bark-bot", "#1 HIT · LIVE", "paper", 0.13, (pmx, py0 + 0.17, z + 0.085), spacing=1.12)

        # B. Flanking Framed Gold Disc Plaques (left & right of the poster) with hanging wires
        def gold_disc_plaque(cx: float, cy: float, w: float, h: float, label_col: str, tilt: float = 0.0, wire: bool = True) -> None:
            piv = (cx, cy, z + 0.04)
            rot = (0.0, 0.0, tilt)
            add_box(p, (cx - w * 0.5, cy - h * 0.5, z), (cx + w * 0.5, cy + h * 0.5, z + 0.048), "gold", bevel=0.009, rot_xyz=rot, pivot=piv)
            add_box(p, (cx - w * 0.44, cy - h * 0.44, z + 0.042), (cx + w * 0.44, cy + h * 0.44, z + 0.062), "poster-bg", rot_xyz=rot, pivot=piv)
            r_disc = min(w, h) * 0.34
            dy = cy + h * 0.08
            add_disc_z(p, cx, dy, z + 0.060, z + 0.078, r_disc, "gold", sides=20, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.075, z + 0.081, r_disc * 0.78, "brass", sides=18, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.079, z + 0.084, r_disc * 0.64, "gold", sides=18, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.082, z + 0.090, r_disc * 0.34, label_col, sides=14, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.088, z + 0.095, r_disc * 0.08, "iron", sides=8, rot_xyz=rot, pivot=piv)
            add_box(p, (cx - w * 0.28, cy - h * 0.37, z + 0.060), (cx + w * 0.28, cy - h * 0.25, z + 0.076), "brass", bevel=0.003, rot_xyz=rot, pivot=piv)
            add_box(p, (cx - w * 0.20, cy - h * 0.32, z + 0.074), (cx + w * 0.20, cy - h * 0.30, z + 0.080), "ink", rot_xyz=rot, pivot=piv)
            if wire and abs(tilt) < 1.0:
                add_tube(p, [(cx, cy + h * 0.5, z + 0.020), (cx, PIC_RAIL_Y, z + 0.020)], 0.0035, "iron", sides=4, smooth=False)

        gold_disc_plaque(-1.74, 2.58, 0.72, 0.90, "poster-red", tilt=0.0, wire=True)
        gold_disc_plaque(0.56, 2.58, 0.72, 0.90, "poster-teal", tilt=0.0, wire=True)
        gold_disc_plaque(-1.74, 1.66, 0.58, 0.66, "poster-violet", tilt=4.5, wire=False)
        # Lower-right glossy fan-club / album plaque (tilted -5 deg)
        rx, ry = 0.60, 1.66
        add_box(p, (rx - 0.30, ry - 0.34, z), (rx + 0.30, ry + 0.34, z + 0.036), "poster-teal", bevel=0.006, rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        add_box(p, (rx - 0.24, ry - 0.28, z + 0.032), (rx + 0.24, ry + 0.28, z + 0.044), "poster-bg", rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        add_disc_z(p, rx, ry + 0.02, z + 0.042, z + 0.056, 0.16, "gold", sides=14, rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        add_disc_z(p, rx, ry + 0.02, z + 0.054, z + 0.062, 0.06, "poster-red", sides=10, rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        gold_disc_plaque(1.24, 2.34, 0.56, 0.74, "poster-red", tilt=-3.5, wire=False)

        self.room.hotspot("posters", p.finish("posters"), s_top, s_bot, strict=False)

    def _paws_portrait(self, p: Body, pmx: float, py0: float, z: float) -> None:
        """Paws's pop-art relief on the poster: ginger tabby head, pointed ears, star shades,
        black leather jacket and the sequin scarf (his star look)."""
        shoulder_poly = [
            (pmx - 0.36, py0 + 0.39),
            (pmx + 0.36, py0 + 0.39),
            (pmx + 0.33, py0 + 0.62),
            (pmx + 0.16, py0 + 0.72),
            (pmx - 0.16, py0 + 0.72),
            (pmx - 0.33, py0 + 0.62),
        ]
        add_prism_z(p, shoulder_poly, z + 0.078, z + 0.098, "bark-jacket", bevel=0.008)
        for sgn in (-1.0, 1.0):
            lapel_poly = [
                (pmx + sgn * 0.05, py0 + 0.46),
                (pmx + sgn * 0.14, py0 + 0.56),
                (pmx + sgn * 0.24, py0 + 0.66),
                (pmx + sgn * 0.13, py0 + 0.76),
                (pmx + sgn * 0.08, py0 + 0.68),
            ]
            add_prism_z(p, lapel_poly, z + 0.096, z + 0.108, "iron")
        # Sequin scarf round the neck, one tail hanging down the chest
        add_tube(
            p,
            [(pmx - 0.13, py0 + 0.71, z + 0.106), (pmx, py0 + 0.67, z + 0.110), (pmx + 0.13, py0 + 0.71, z + 0.106)],
            0.034,
            "paws-scarf",
            sides=8,
        )
        add_prism_z(p, [(pmx + 0.03, py0 + 0.68), (pmx + 0.11, py0 + 0.68), (pmx + 0.09, py0 + 0.44), (pmx + 0.02, py0 + 0.46)], z + 0.104, z + 0.114, "paws-scarf")
        for k in range(4):
            add_disc_z(p, pmx + 0.055 + (k % 2) * 0.02, py0 + 0.64 - k * 0.055, z + 0.113, z + 0.118, 0.010, "gold", sides=6)

        # Round cat head with full cheeks
        head_poly = [
            (pmx - 0.10, py0 + 0.76),
            (pmx + 0.10, py0 + 0.76),
            (pmx + 0.175, py0 + 0.84),
            (pmx + 0.185, py0 + 0.96),
            (pmx + 0.140, py0 + 1.08),
            (pmx + 0.060, py0 + 1.13),
            (pmx - 0.060, py0 + 1.13),
            (pmx - 0.140, py0 + 1.08),
            (pmx - 0.185, py0 + 0.96),
            (pmx - 0.175, py0 + 0.84),
        ]
        add_prism_z(p, head_poly, z + 0.086, z + 0.110, "paws-fur", bevel=0.010)
        # Pointed ears with rose insides
        for sgn in (-1.0, 1.0):
            ear = [(pmx + sgn * 0.055, py0 + 1.10), (pmx + sgn * 0.175, py0 + 1.25), (pmx + sgn * 0.165, py0 + 1.03)]
            add_prism_z(p, ear, z + 0.088, z + 0.108, "paws-fur", bevel=0.006)
            inner = [(pmx + sgn * 0.085, py0 + 1.09), (pmx + sgn * 0.160, py0 + 1.19), (pmx + sgn * 0.150, py0 + 1.06)]
            add_prism_z(p, inner, z + 0.106, z + 0.114, "paws-ear")
        # Tabby stripes on the brow
        for dx, top in ((-0.045, 1.115), (0.0, 1.125), (0.045, 1.115)):
            add_prism_z(p, [(pmx + dx - 0.014, py0 + top), (pmx + dx + 0.014, py0 + top), (pmx + dx, py0 + 1.055)], z + 0.108, z + 0.114, "paws-stripe")
        # Cream muzzle, rose nose, a cat smile and whiskers
        muzzle_poly = [
            (pmx - 0.090, py0 + 0.80),
            (pmx + 0.090, py0 + 0.80),
            (pmx + 0.115, py0 + 0.86),
            (pmx + 0.070, py0 + 0.925),
            (pmx - 0.070, py0 + 0.925),
            (pmx - 0.115, py0 + 0.86),
        ]
        add_prism_z(p, muzzle_poly, z + 0.106, z + 0.122, "paws-muzzle", bevel=0.007)
        add_prism_z(p, [(pmx - 0.030, py0 + 0.915), (pmx + 0.030, py0 + 0.915), (pmx, py0 + 0.885)], z + 0.120, z + 0.132, "paws-nose", bevel=0.003)
        for sgn in (-1.0, 1.0):
            add_tube(p, [(pmx, py0 + 0.885, z + 0.127), (pmx + sgn * 0.025, py0 + 0.855, z + 0.127), (pmx + sgn * 0.055, py0 + 0.865, z + 0.127)], 0.006, "ink", sides=5)
            for dy, ang in ((0.0, 0.03), (-0.025, -0.02)):
                add_tube(p, [(pmx + sgn * 0.10, py0 + 0.88 + dy, z + 0.124), (pmx + sgn * 0.24, py0 + 0.88 + dy + ang, z + 0.124)], 0.0035, "paper", sides=4, smooth=False)

        # Star shades: two gold-rimmed five-point stars and a bridge
        for sgn in (-1.0, 1.0):
            sx, sy = pmx + sgn * 0.085, py0 + 0.995

            def star(r_out: float) -> list[tuple[float, float]]:
                pts = []
                for k in range(10):
                    a = math.radians(90.0 + k * 36.0)
                    r = r_out if k % 2 == 0 else r_out * 0.48
                    pts.append((sx + r * math.cos(a), sy + r * math.sin(a)))
                return pts

            add_prism_z(p, star(0.085), z + 0.112, z + 0.124, "gold", bevel=0.002)
            add_prism_z(p, star(0.066), z + 0.123, z + 0.130, "iron")
        add_box(p, (pmx - 0.025, py0 + 0.995, z + 0.116), (pmx + 0.025, py0 + 1.010, z + 0.128), "gold")

    def _bark_portrait(self, p: Body, pmx: float, py0: float, z: float) -> None:
        # SCULPTED ANGULAR POP-ART RELIEF PORTRAIT OF BARK ANTHONY (matching rival.py — ZERO box heads!)
        # 1. Broad sloped leather-jacket shoulders & popped collar
        shoulder_poly = [
            (pmx - 0.36, py0 + 0.39),
            (pmx + 0.36, py0 + 0.39),
            (pmx + 0.33, py0 + 0.62),
            (pmx + 0.16, py0 + 0.72),
            (pmx - 0.16, py0 + 0.72),
            (pmx - 0.33, py0 + 0.62),
        ]
        add_prism_z(p, shoulder_poly, z + 0.078, z + 0.098, "bark-jacket", bevel=0.008)
        # Cream V-neck shirt & gold pop-star chain
        shirt_poly = [
            (pmx - 0.09, py0 + 0.39),
            (pmx + 0.09, py0 + 0.39),
            (pmx + 0.12, py0 + 0.72),
            (pmx - 0.12, py0 + 0.72),
        ]
        add_prism_z(p, shirt_poly, z + 0.088, z + 0.102, "bark-shirt")
        # Flared angular biker lapels + gold collar studs + chest zipper
        for sgn in (-1.0, 1.0):
            lapel_poly = [
                (pmx + sgn * 0.05, py0 + 0.46),
                (pmx + sgn * 0.14, py0 + 0.56),
                (pmx + sgn * 0.24, py0 + 0.66),
                (pmx + sgn * 0.13, py0 + 0.76),
                (pmx + sgn * 0.08, py0 + 0.68),
            ]
            add_prism_z(p, lapel_poly, z + 0.096, z + 0.108, "iron")
            add_disc_z(p, pmx + sgn * 0.18, py0 + 0.64, z + 0.106, z + 0.114, 0.013, "gold", sides=8)
        add_tube(
            p,
            [(pmx - 0.07, py0 + 0.69, z + 0.105), (pmx - 0.03, py0 + 0.61, z + 0.107), (pmx + 0.03, py0 + 0.61, z + 0.107), (pmx + 0.07, py0 + 0.69, z + 0.105)],
            0.008,
            "gold",
            sides=6,
        )

        # 2. Tapered hound neck & sculpted angular faceted canine head (brow, cheeks, tapered jaw!)
        neck_poly = [
            (pmx - 0.08, py0 + 0.69),
            (pmx + 0.08, py0 + 0.69),
            (pmx + 0.068, py0 + 0.85),
            (pmx - 0.068, py0 + 0.85),
        ]
        add_prism_z(p, neck_poly, z + 0.084, z + 0.102, "bark-fur")
        # Sculpted faceted cranium & cheekbones (chiseled diamond-hexagon dog head silhouette)
        head_poly = [
            (pmx - 0.085, py0 + 0.78),
            (pmx + 0.085, py0 + 0.78),
            (pmx + 0.155, py0 + 0.90),
            (pmx + 0.148, py0 + 1.06),
            (pmx + 0.080, py0 + 1.14),
            (pmx - 0.080, py0 + 1.14),
            (pmx - 0.148, py0 + 1.06),
            (pmx - 0.155, py0 + 0.90),
        ]
        add_prism_z(p, head_poly, z + 0.086, z + 0.110, "bark-fur", bevel=0.010)

        # 3. Sculpted floppy mahogany hound ears curving gracefully down past his cheeks
        for sgn in (-1.0, 1.0):
            ear_poly = [
                (pmx + sgn * 0.125, py0 + 1.09),
                (pmx + sgn * 0.215, py0 + 1.04),
                (pmx + sgn * 0.255, py0 + 0.88),
                (pmx + sgn * 0.230, py0 + 0.71),
                (pmx + sgn * 0.165, py0 + 0.69),
                (pmx + sgn * 0.135, py0 + 0.84),
            ]
            add_prism_z(p, ear_poly, z + 0.086, z + 0.112, "bark-ears", bevel=0.009)

        # 4. Sculpted protruding hound muzzle, angular black dog nose & smug crooked rockstar smirk!
        muzzle_poly = [
            (pmx - 0.085, py0 + 0.79),
            (pmx + 0.105, py0 + 0.79),
            (pmx + 0.135, py0 + 0.88),
            (pmx + 0.095, py0 + 0.955),
            (pmx - 0.070, py0 + 0.955),
            (pmx - 0.110, py0 + 0.875),
        ]
        add_prism_z(p, muzzle_poly, z + 0.102, z + 0.124, "bark-muzzle", bevel=0.008)
        # Angular canine nose (broad top, tapered point)
        nose_poly = [
            (pmx + 0.015, py0 + 0.895),
            (pmx + 0.075, py0 + 0.945),
            (pmx + 0.055, py0 + 0.968),
            (pmx - 0.025, py0 + 0.968),
            (pmx - 0.040, py0 + 0.940),
        ]
        add_prism_z(p, nose_poly, z + 0.118, z + 0.134, "iron", bevel=0.004)
        # Confident crooked smirk + tiny gleaming white canine grin glint
        add_tube(
            p,
            [(pmx - 0.055, py0 + 0.842, z + 0.127), (pmx + 0.015, py0 + 0.838, z + 0.128), (pmx + 0.082, py0 + 0.865, z + 0.127)],
            0.007,
            "ink",
            sides=5,
        )
        add_prism_z(p, [(pmx + 0.040, py0 + 0.848), (pmx + 0.068, py0 + 0.858), (pmx + 0.054, py0 + 0.834)], z + 0.124, z + 0.130, "paper")

        # 5. Swept sculptural rockabilly pompadour quiff (layered angular wave!)
        quiff_poly = [
            (pmx - 0.165, py0 + 1.07),
            (pmx - 0.125, py0 + 1.19),
            (pmx - 0.010, py0 + 1.255),
            (pmx + 0.165, py0 + 1.245),
            (pmx + 0.235, py0 + 1.175),
            (pmx + 0.175, py0 + 1.095),
            (pmx + 0.060, py0 + 1.115),
            (pmx - 0.085, py0 + 1.105),
        ]
        add_prism_z(p, quiff_poly, z + 0.094, z + 0.126, "bark-quiff", bevel=0.010)
        # Highlight sweep lock across top of pompadour
        add_tube(
            p,
            [(pmx - 0.11, py0 + 1.15, z + 0.126), (pmx + 0.02, py0 + 1.21, z + 0.130), (pmx + 0.16, py0 + 1.18, z + 0.126)],
            [0.014, 0.022, 0.012],
            "bark-ears",
            sides=6,
        )

        # 6. Sleek angular rockstar aviator shades with gold brow-bar & diagonal lens glints!
        for sgn, x_in, x_out in ((-1.0, -0.018, -0.155), (1.0, 0.018, 0.155)):
            lens_poly = [
                (pmx + x_in, py0 + 1.045),
                (pmx + x_out, py0 + 1.050),
                (pmx + x_out * 0.90, py0 + 0.960),
                (pmx + x_in * 1.4, py0 + 0.955),
            ]
            add_prism_z(p, lens_poly, z + 0.112, z + 0.128, "iron", bevel=0.003)
            # Crisp diagonal gold glint stripe across each lens
            gx_l = pmx + 0.5 * (x_in + x_out)
            add_prism_z(
                p,
                [(gx_l - 0.032, py0 + 0.978), (gx_l - 0.012, py0 + 0.978), (gx_l + 0.028, py0 + 1.032), (gx_l + 0.008, py0 + 1.032)],
                z + 0.126,
                z + 0.131,
                "gold",
            )
        # Gold aviator double brow-bar & bridge
        add_box(p, (pmx - 0.152, py0 + 1.046, z + 0.116), (pmx + 0.152, py0 + 1.060, z + 0.130), "gold")
        add_box(p, (pmx - 0.022, py0 + 1.010, z + 0.116), (pmx + 0.022, py0 + 1.026, z + 0.130), "gold")


    # --- 13. Hotspot: Small yellow-stained notepad on the coffee table (`hit_notepad`) ---

    def notepad(self) -> None:
        n = self.room.body()
        cx, cy, cz = -0.64, 0.46, -1.38
        yaw = -14.0
        piv = (cx, cy, cz)
        # Cardboard backing + layered cream songwriting pages with slightly fanned top leaf
        add_box(n, (cx - 0.20, cy, cz - 0.16), (cx + 0.20, cy + 0.012, cz + 0.16), "wood-dark", rot_xyz=(0.0, yaw, 0.0), pivot=piv)
        add_box(n, (cx - 0.19, cy + 0.010, cz - 0.15), (cx + 0.19, cy + 0.036, cz + 0.15), "paper", bevel=0.004, rot_xyz=(0.0, yaw, 0.0), pivot=piv)
        add_box(n, (cx - 0.18, cy + 0.035, cz - 0.14), (cx + 0.18, cy + 0.043, cz + 0.14), "paper", rot_xyz=(0.0, yaw + 2.5, 0.0), pivot=piv)
        # Crisp circular spiral wire binding loops along the top edge
        before_sp = set(n.bm.faces)
        for k in range(7):
            bx = cx - 0.15 + k * 0.05
            add_tube(
                n,
                [
                    (bx, cy + 0.016, cz - 0.155),
                    (bx, cy + 0.046, cz - 0.174),
                    (bx, cy + 0.058, cz - 0.154),
                    (bx, cy + 0.043, cz - 0.134),
                ],
                0.0055,
                "iron",
                sides=5,
            )
        sp_faces = [fc for fc in n.bm.faces if fc not in before_sp and fc.is_valid]
        _rot_verts(list({v for fc in sp_faces for v in fc.verts}), (0.0, yaw, 0.0), piv)

        # Half-written song lyric & staff ink lines across the open page
        for k in range(5):
            lz = cz - 0.095 + k * 0.044
            w_line = 0.28 if k < 3 else (0.18 if k == 3 else 0.10)
            add_box(
                n,
                (cx - 0.15, cy + 0.042, lz - 0.0055),
                (cx - 0.15 + w_line, cy + 0.047, lz + 0.0055),
                "ink",
                rot_xyz=(0.0, yaw, 0.0),
                pivot=piv,
            )
        # Sculpted hexagonal yellow songwriting pencil with tapered tip, ferrule & pink eraser
        before_pen = set(n.bm.faces)
        py_p, pz_p = cy + 0.053, cz + 0.082
        add_lathe_axis(
            n,
            (cx - 0.19, py_p, pz_p),
            [(0.0, 0.002), (0.014, 0.0045)],
            "ink",
            axis="x",
            sides=6,
            smooth=False,
        )
        add_lathe_axis(
            n,
            (cx - 0.176, py_p, pz_p),
            [(0.0, 0.0045), (0.036, 0.011)],
            "paper",
            axis="x",
            sides=6,
            smooth=False,
        )
        add_lathe_axis(
            n,
            (cx - 0.140, py_p, pz_p),
            [(0.0, 0.011), (0.265, 0.011)],
            "pencil",
            axis="x",
            sides=6,
            smooth=False,
        )
        add_lathe_axis(
            n,
            (cx + 0.125, py_p, pz_p),
            [(0.0, 0.0115), (0.022, 0.0115)],
            "steel-light",
            axis="x",
            sides=8,
            smooth=False,
        )
        add_lathe_axis(
            n,
            (cx + 0.147, py_p, pz_p),
            [(0.0, 0.011), (0.025, 0.010)],
            "eraser",
            axis="x",
            sides=8,
            smooth=False,
        )
        pen_faces = [fc for fc in n.bm.faces if fc not in before_pen and fc.is_valid]
        _rot_verts(list({v for fc in pen_faces for v in fc.verts}), (0.0, yaw + 18.0, 0.0), piv)

        # THE TELLTALE CLUE: greasy yellow stains soaked into the pages (no cheese on the pad itself).
        # Flat, irregular blotches in two tones, over the lyrics, the margin and the fanned top leaf.
        def stain(ox: float, oz: float, r: float, y: float, part: str, spin: float) -> None:
            pts = []
            for k in range(9):
                ang = math.radians(spin + k * 40.0)
                rr = r * (0.72 + 0.28 * ((k * 37) % 5) / 4.0)
                pts.append((cx + ox + rr * math.cos(ang), cz + oz + rr * math.sin(ang)))
            add_prism_y(n, pts, y, y + 0.0035, part, rot_xyz=(0.0, yaw, 0.0), pivot=piv)

        top = cy + 0.043
        for ox, oz, r, part, spin in () if STAR else (
            (0.06, -0.03, 0.075, "cheese-pale", 10.0),
            (0.05, -0.02, 0.040, "cheese", 30.0),
            (-0.11, 0.07, 0.045, "cheese-pale", 70.0),
            (-0.10, 0.075, 0.022, "cheese", 5.0),
            (0.13, 0.09, 0.035, "cheese-pale", 120.0),
            (-0.05, -0.10, 0.028, "cheese-pale", 200.0),
            (0.15, -0.10, 0.020, "cheese", 45.0),
        ):
            stain(ox, oz, r, top + (0.0012 if part == "cheese" else 0.0), part, spin)
        # Stains showing on the lower pages' edge too
        for ox, r in () if STAR else ((-0.16, 0.018), (0.10, 0.022)):
            add_box(n, (cx + ox - r, cy + 0.012, cz + 0.150), (cx + ox + r, cy + 0.034, cz + 0.153), "cheese-pale", rot_xyz=(0.0, yaw, 0.0), pivot=piv)

        self.room.hotspot("notepad", n.finish("notepad"), strict=False)

    # --- 14. Hotspot: Luxury VIP pop-star dog bed (`hit_dog-bed`) ---

    def dog_bed(self) -> None:
        if STAR:
            self.cat_bed()
            return
        db = self.room.body()
        # Tucked neatly beside the right end of the sofa (x = 0.56..1.44, z = -3.22..-2.44)
        cx, cz = 1.00, -2.84
        rx, rz = 0.44, 0.36
        # Raised gold-trimmed base plinth with bevelled lip
        add_lathe(
            db,
            cx,
            cz,
            [(0.0, rx * 0.96), (0.02, rx), (0.065, rx * 0.98)],
            "brass",
            sides=20,
            scale_z=rz / rx,
            smooth=True,
        )
        # Plush inner quilted cream fleece cushion with subtle dimpled crown
        add_lathe(
            db,
            cx,
            cz,
            [
                (0.06, rx * 0.86),
                (0.14, rx * 0.88),
                (0.19, rx * 0.80),
                (0.22, rx * 0.55),
                (0.21, rx * 0.12),
            ],
            "dog-cushion",
            sides=20,
            scale_z=rz / rx,
            smooth=True,
        )
        # Continuous smooth-lofted plush crimson-velvet U-shaped bolster (with dipped front entry!)
        # Sweeps cleanly around the perimeter with a rounded plump cross-section — no jagged prisms!
        n_arc = 22
        a0, a1 = math.radians(-38.0), math.radians(218.0)
        bolster_rings = []
        welt_pts = []
        for i in range(n_arc + 1):
            t = i / n_arc
            ang = a0 + (a1 - a0) * t
            ca, sa = math.cos(ang), math.sin(ang)
            # Taper height smoothly down at the front step-in ends
            end_fade = math.sin(math.pi * t) ** 0.35
            h_bol = 0.13 + 0.25 * end_fade
            rad_thick = 0.055 + 0.045 * end_fade
            # Centerline of the bolster rim
            rm_x = cx + rx * 0.87 * ca
            rm_z = cz - rz * 0.87 * sa
            out_dir = Vector((ca, 0.0, -sa)).normalized()
            # 10-point rounded cross-section ring around the bolster rim
            ring = []
            for k in range(10):
                phi = 2.0 * math.pi * k / 10.0
                # Flat-ish bottom seated on plinth, plump rounded sides & top roll
                r_out = rad_thick * math.cos(phi)
                y_off = 0.06 + 0.5 * h_bol + 0.5 * h_bol * math.sin(phi)
                pt = Vector((rm_x, max(0.058, y_off), rm_z)) + out_dir * r_out
                ring.append(tuple(pt))
            bolster_rings.append(ring)
            welt_pts.append(tuple(Vector((rm_x, 0.06 + h_bol + 0.004, rm_z))))
        add_loft(db, bolster_rings, "dog-bed", closed_u=True, cap_start=True, cap_end=True, smooth=True)
        # Continuous gold velvet piping cord running along the top crest of the bolster!
        add_tube(db, welt_pts, 0.012, "gold", sides=6, smooth=True)

        # Gold studs around the outer bolster curve
        for k in range(5):
            ang = math.radians(15.0 + k * 37.5)
            add_ellipsoid(
                db,
                (cx + rx * 1.02 * math.cos(ang), 0.21, cz - rz * 1.02 * math.sin(ang)),
                (0.016, 0.016, 0.016),
                "gold",
                segs=6,
                rings=3,
            )
        # Sculpted VIP gold bone nameplate on the front lip (compact clean faceted bone polygon!)
        by_c = 0.105
        bone_plate = [
            (cx - 0.095, by_c + 0.024), (cx + 0.095, by_c + 0.024),
            (cx + 0.118, by_c + 0.044), (cx + 0.142, by_c + 0.028),
            (cx + 0.132, by_c), (cx + 0.142, by_c - 0.028),
            (cx + 0.118, by_c - 0.044), (cx + 0.095, by_c - 0.024),
            (cx - 0.095, by_c - 0.024), (cx - 0.118, by_c - 0.044),
            (cx - 0.142, by_c - 0.028), (cx - 0.132, by_c),
            (cx - 0.142, by_c + 0.028), (cx - 0.118, by_c + 0.044),
        ]
        add_prism_z(db, bone_plate, cz + rz - 0.020, cz + rz + 0.018, "gold", bevel=0.004)
        # Sculpted squeaky bone toy & stray cheese rind nestled in the cushion
        before_b = set(db.bm.faces)
        add_lathe_axis(db, (cx - 0.16, 0.22, cz - 0.01), [(0.0, 0.022), (0.11, 0.018), (0.22, 0.022)], "bone", axis="x", sides=8)
        for bx_k in (cx - 0.16, cx + 0.06):
            for kz in (-0.024, 0.024):
                add_ellipsoid(db, (bx_k, 0.222, cz - 0.01 + kz), (0.026, 0.024, 0.026), "bone", segs=8, rings=4)
        b_faces = [fc for fc in db.bm.faces if fc not in before_b and fc.is_valid]
        _rot_verts(list({v for fc in b_faces for v in fc.verts}), (0.0, 22.0, 0.0), (cx - 0.05, 0.22, cz - 0.01))
        add_cheese_rind(db, cx + 0.15, 0.20, cz + 0.08, radius=0.085, yaw_deg=-40.0)

        self.room.hotspot("dog-bed", db.finish("dog-bed"), strict=False)

    def cat_bed(self) -> None:
        """Paws's round cat bed where Bark's dog bed stood: a plump teal ring, a cream cushion with a
        cat-shaped dent, two felt ears on the rim and a ball of pink yarn (`hit_cat-bed`)."""
        cb = self.room.body()
        cx, cz = 1.00, -2.84
        r = 0.34
        add_lathe(cb, cx, cz, [(0.0, r * 0.92), (0.02, r), (0.05, r * 0.98)], "brass", sides=20, smooth=True)
        # Plump round rim
        ring = []
        n = 24
        for i in range(n):
            a = 2.0 * math.pi * i / n
            ca, sa = math.cos(a), math.sin(a)
            sec = []
            for k in range(8):
                phi = 2.0 * math.pi * k / 8.0
                rr = r * 0.84 + 0.075 * math.cos(phi)
                sec.append((cx + rr * ca, 0.13 + 0.075 * math.sin(phi), cz + rr * sa))
            ring.append(sec)
        ring.append(ring[0])
        add_loft(cb, ring, "throw-teal", closed_u=True, cap_start=False, cap_end=False, smooth=True)
        # Cream cushion with a dip in the middle
        add_lathe(cb, cx, cz, [(0.05, r * 0.80), (0.10, r * 0.78), (0.12, r * 0.55), (0.10, r * 0.15)], "dog-cushion", sides=20, smooth=True)
        # Two felt cat ears on the back of the rim
        for sgn in (-1.0, 1.0):
            ex = cx + sgn * 0.13
            ez = cz - r * 0.80
            add_prism_z(cb, [(ex - 0.07, 0.17), (ex + 0.07, 0.17), (ex + sgn * 0.02, 0.33)], ez - 0.02, ez + 0.02, "throw-teal-dark", bevel=0.006)
            add_prism_z(cb, [(ex - 0.04, 0.19), (ex + 0.04, 0.19), (ex + sgn * 0.015, 0.29)], ez + 0.02, ez + 0.03, "paws-ear")
        # A ball of yarn with a loose strand
        add_ellipsoid(cb, (cx + 0.12, 0.17, cz + 0.06), (0.06, 0.06, 0.06), "yarn", segs=10, rings=6)
        add_tube(cb, [(cx + 0.12, 0.13, cz + 0.12), (cx + 0.20, 0.14, cz + 0.22), (cx + 0.32, 0.005, cz + 0.36), (cx + 0.46, 0.005, cz + 0.30)], 0.006, "yarn", sides=5)
        self.room.hotspot("cat-bed", cb.finish("cat-bed"), strict=False)

    def guitar_case(self) -> None:
        """Paws's first acoustic guitar, taped neck and all, standing in a glass case on a walnut
        pedestal in front of the radiator (`hit_guitar-case`, star flat only)."""
        g = self.room.body()
        cx, cz = 2.30, -2.55
        # Walnut pedestal: plinth, column, gold-trimmed top
        add_box(g, (cx - 0.27, 0.0, cz - 0.23), (cx + 0.27, 0.10, cz + 0.23), "wood-dark", bevel=0.012)
        add_box(g, (cx - 0.22, 0.10, cz - 0.18), (cx + 0.22, 0.80, cz + 0.18), "wood-mid", bevel=0.010)
        add_box(g, (cx - 0.27, 0.80, cz - 0.23), (cx + 0.27, 0.88, cz + 0.23), "wood-dark", bevel=0.010)
        add_box(g, (cx - 0.275, 0.86, cz - 0.235), (cx + 0.275, 0.885, cz + 0.235), "gold")
        add_box(g, (cx - 0.12, 0.40, cz + 0.18), (cx + 0.12, 0.48, cz + 0.186), "gold")
        # Glass case with gold edges
        x0, x1, y0, y1, z0, z1 = cx - 0.24, cx + 0.24, 0.885, 2.02, cz - 0.20, cz + 0.20
        t = 0.006
        add_box(g, (x0, y0, z1 - t), (x1, y1, z1), "glass")
        add_box(g, (x0, y0, z0), (x1, y1, z0 + t), "glass")
        add_box(g, (x0, y0, z0), (x0 + t, y1, z1), "glass")
        add_box(g, (x1 - t, y0, z0), (x1, y1, z1), "glass")
        add_box(g, (x0, y1 - t, z0), (x1, y1, z1), "glass")
        e = 0.014
        for ex in (x0, x1):
            for ez in (z0, z1):
                add_box(g, (ex - e, y0, ez - e), (ex + e, y1 + e, ez + e), "gold")
        for ey in (y0, y1):
            add_box(g, (x0 - e, ey - e, z0 - e), (x1 + e, ey + e, z0 + e), "gold")
            add_box(g, (x0 - e, ey - e, z1 - e), (x1 + e, ey + e, z1 + e), "gold")
            add_box(g, (x0 - e, ey - e, z0 - e), (x0 + e, ey + e, z1 + e), "gold")
            add_box(g, (x1 - e, ey - e, z0 - e), (x1 + e, ey + e, z1 + e), "gold")
        # A small stand, and the guitar upright on it, facing the room
        add_box(g, (cx - 0.10, y0, cz - 0.08), (cx + 0.10, y0 + 0.04, cz + 0.06), "iron", bevel=0.006)
        gz = cz + 0.0
        add_ellipsoid(g, (cx, 1.13, gz), (0.165, 0.185, 0.045), "wood-warm", segs=16, rings=8)
        add_ellipsoid(g, (cx, 1.34, gz), (0.125, 0.13, 0.044), "wood-warm", segs=16, rings=8)
        add_ellipsoid(g, (cx, 1.13, gz - 0.008), (0.168, 0.188, 0.042), "wood-mid", segs=16, rings=8)
        add_disc_z(g, cx, 1.27, gz + 0.040, gz + 0.050, 0.048, "ink", sides=14)
        add_disc_z(g, cx, 1.27, gz + 0.039, gz + 0.046, 0.060, "gold", sides=14)
        add_box(g, (cx - 0.06, 1.05, gz + 0.035), (cx + 0.06, 1.08, gz + 0.050), "wood-dark", bevel=0.004)
        add_box(g, (cx - 0.024, 1.40, gz - 0.012), (cx + 0.024, 1.80, gz + 0.022), "wood-dark")
        # Gaffer tape round the neck where it once snapped
        add_box(g, (cx - 0.030, 1.58, gz - 0.018), (cx + 0.030, 1.63, gz + 0.028), "steel")
        add_prism_z(g, [(cx - 0.032, 1.80), (cx + 0.032, 1.80), (cx + 0.040, 1.92), (cx - 0.040, 1.92)], gz - 0.012, gz + 0.020, "wood-dark", bevel=0.004)
        for k in range(3):
            for sgn in (-1.0, 1.0):
                add_box(g, (cx + sgn * 0.040, 1.83 + k * 0.03, gz - 0.002), (cx + sgn * 0.058, 1.84 + k * 0.03, gz + 0.010), "steel-light")
        for k in range(6):
            sx = cx - 0.015 + k * 0.006
            add_box(g, (sx - 0.0012, 1.065, gz + 0.050), (sx + 0.0012, 1.80, gz + 0.054), "paper")
        self.room.hotspot("guitar-case", g.finish("guitar-case"), strict=False)

    # --- 15. Hotspot: handcuffs on the radiator under the window (`hit_handcuffs`, Act 3) ---

    def handcuffs(self) -> None:
        """A cast-iron column radiator under the window, and a pair of handcuffs: one cuff locked
        round its inlet pipe, the other hanging open on its chain, smeared with cheese. Somebody was
        kept here (Act 3: the Song Master)."""
        rad = self.room.body()
        x0, x1 = 1.78, 2.62
        z0, z1 = WALL_Z + 0.03, WALL_Z + 0.17
        zc = 0.5 * (z0 + z1)
        # Top and bottom manifolds, ten rounded columns between them, two little feet.
        add_box(rad, (x0, 0.70, z0), (x1, 0.76, z1), "radiator", bevel=0.012)
        add_box(rad, (x0, 0.18, z0), (x1, 0.24, z1), "radiator-shade", bevel=0.012)
        n = 10
        for i in range(n):
            cx = x0 + 0.04 + i * (x1 - x0 - 0.08) / (n - 1)
            add_tube(rad, [(cx, 0.22, zc), (cx, 0.72, zc)], 0.032, "radiator", sides=8)
        for fx in (x0 + 0.06, x1 - 0.06):
            add_box(rad, (fx - 0.03, 0.0, zc - 0.05), (fx + 0.03, 0.19, zc + 0.05), "radiator-shade")
        # Inlet pipe up from the floor on the right, with a brass valve.
        px = x1 + 0.09
        add_tube(rad, [(px, 0.0, zc), (px, 0.66, zc), (x1 - 0.02, 0.66, zc)], 0.022, "steel", sides=8)
        add_lathe(rad, px, zc, [(0.50, 0.034), (0.56, 0.034)], "brass", sides=10)
        if STAR:
            rad.finish("radiator")
            return

        cuffs = self.room.body()
        # Locked cuff: a ring round the pipe, under the valve.
        ry, rr = 0.42, 0.052

        def ring(centre: Point, radius: float, start: float, end: float, plane: str, steps: int = 20) -> list[Point]:
            pts = []
            for k in range(steps + 1):
                a = math.radians(start + (end - start) * k / steps)
                c, s_ = math.cos(a) * radius, math.sin(a) * radius
                if plane == "xz":
                    pts.append((centre[0] + c, centre[1], centre[2] + s_))
                else:  # "xy": a ring standing up, facing the camera
                    pts.append((centre[0] + c, centre[1] + s_, centre[2]))
            return pts

        add_tube(cuffs, ring((px, ry, zc), rr, 0, 350, "xz"), 0.009, "steel-light", sides=6)
        add_box(cuffs, (px - 0.018, ry - 0.022, zc + rr - 0.006), (px + 0.018, ry + 0.022, zc + rr + 0.03), "steel", bevel=0.004)
        # The chain: three links dangling forward and down from the lock.
        link_top = (px, ry - 0.02, zc + rr + 0.03)
        for i in range(3):
            cy = link_top[1] - 0.03 - i * 0.045
            plane = "xy" if i % 2 == 0 else "xz"
            if plane == "xy":
                add_tube(cuffs, ring((px, cy, link_top[2]), 0.02, 0, 360, "xy", 12), 0.005, "steel-light", sides=5)
            else:
                add_tube(cuffs, [(px, cy + 0.02, link_top[2]), (px, cy - 0.02, link_top[2])], 0.006, "steel-light", sides=5)
        # The open cuff hanging below, its jaw swung wide, cheese smeared over it.
        oc = (px - 0.01, link_top[1] - 0.20, link_top[2] + 0.01)
        add_box(cuffs, (oc[0] - 0.018, oc[1] + rr - 0.01, oc[2] - 0.016), (oc[0] + 0.018, oc[1] + rr + 0.03, oc[2] + 0.016), "steel", bevel=0.004)
        add_tube(cuffs, ring(oc, rr, 90, 300, "xy"), 0.009, "steel-light", sides=6)
        add_tube(cuffs, ring((oc[0] + rr * 0.9, oc[1] - rr * 0.2, oc[2]), rr * 0.8, 200, 320, "xy", 10), 0.007, "steel", sides=6)
        add_ellipsoid(cuffs, (oc[0] - rr * 0.85, oc[1] - 0.005, oc[2] + 0.006), (0.024, 0.034, 0.016), "cheese", segs=8, rings=4)
        add_ellipsoid(cuffs, (oc[0] - rr * 0.35, oc[1] - rr * 0.9, oc[2] + 0.008), (0.022, 0.014, 0.014), "cheese-pale", segs=8, rings=4)
        add_ellipsoid(cuffs, (px + 0.01, 0.02, zc + 0.16), (0.03, 0.012, 0.02), "cheese", segs=8, rings=3)
        self.room.hotspot("handcuffs", rad.finish("radiator"), cuffs.finish("handcuffs"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    global STAR
    STAR = os.path.basename(args.out).startswith("star-flat")
    empty_scene()
    room = Room("star-flat" if STAR else "bark-flat", COLOURS, content=STAR_CONTENT if STAR else DEFAULT_CONTENT)
    if STAR:
        room.materials["glass"] = material("glass-case", COLOURS["glass"], alpha=0.18)
    BarkFlat(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
