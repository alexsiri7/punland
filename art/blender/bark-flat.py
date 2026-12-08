"""Bark Anthony's flat (`scene/bark-flat`): Act 3 ("Framed"), the flashy-but-messy pop-star flat
where Paws and the detectives find a cheese-covered notepad of half-written songs (the motive for
Bark secretly keeping the Song Master) and question Bark's stolen band.

Layout (metres, one view through `cam_main`, closed set per #232):
- Left back wall: lacquered penthouse entry door (`hit_door` with `leaf_door` & `spawn_door`).
- Left-centre: retro-glam fridge swung wide open (`hit_fridge`), glowing inside and spilling
  wheels, wedges, rinds and wrappers of cheese across the floor.
- Centre back wall: Bark Anthony's ego shrine of framed gold discs and concert posters
  (`hit_posters`), above a big tufted velvet pop-star sofa.
- Centre foreground: walnut-and-brass coffee table holding the cheese-smeared songwriting notepad
  (`hit_notepad`), surrounded by scattered cheese rinds and crumpled wrappers.
- Centre-right against back wall: luxury velvet-and-gold VIP dog bed (`hit_dog-bed`).
- Right half: spacious rehearsal corner with penthouse dusk window, acoustic studio foam panels,
  guitar amp stack, floor monitor, mic stand, and clear floor space for up to four band members
  plus the player.

    blender -b --factory-startup --python art/blender/bark-flat.py -- \\
        --out frontend/public/models/scenes/bark-flat.glb \\
        [--previews docs/screenshots/blender/bark-flat]

Built from scratch every run, in glTF axes, metres, through `cam_main` (lib/scene.py).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Euler, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

# STYLE.md indie-dusk palette: muted violet-greys, warm amber/gold light, crimson & teal accents,
# and Bark Anthony's own coat/leather tones (rival.py). Glow material names (`lamp-inner`,
# `window-glow`, `bulb`, `neon`) match frontend/src/presentation/three3d/look.ts GLOW_MATERIALS.
COLOURS = {
    # Floorboards, velvet rug & rehearsal mat
    "boards": "#3C3130",
    "boards-alt": "#352B2B",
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
    "wainscot": "#2A2630",
    "wainscot-inset": "#211E27",
    "rail": "#C99A54",
    "skirting": "#1C1D22",
    "cornice": "#1C1D22",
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
    # Sofa, coffee table & dog bed (`hit_dog-bed`)
    "sofa": "#6E343D",
    "sofa-cushion": "#7E3C46",
    "sofa-dark": "#4C232B",
    "throw-teal": "#5FA39A",
    "wood-dark": "#33251D",
    "wood-mid": "#6E4628",
    "wood-warm": "#8A5A34",
    "dog-bed": "#7A343B",
    "dog-cushion": "#D9CDB4",
    "bone": "#E8E4DC",
    # Window onto dusk city, rehearsal corner & lights
    "window-frame": "#2A1C1A",
    "dusk": "#2E3A52",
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
        {"id": "fridge", "target": {"node": "fridge"}, "walkTo": {"x": -2.55, "z": -1.80}},
        {"id": "posters", "target": {"node": "posters"}, "walkTo": {"x": -0.60, "z": -1.10}},
        {"id": "notepad", "target": {"node": "notepad"}, "walkTo": {"x": -0.60, "z": -1.10}},
        {"id": "dog-bed", "target": {"node": "dog-bed"}, "walkTo": {"x": 0.98, "z": -1.95}},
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

#: Back wall face in glTF metres; visible width at this depth is about +-5.03 m.
WALL_Z = -3.45
#: Closed-set side walls: well beyond Room.sides(WALL_Z) (~+-8.03 m), and far enough left that
#: the left wall's shadow under the upper-left key light falls outside cam_main's view.
WALL_LEFT, WALL_RIGHT = -9.8, 9.8
#: Wall top height: tall enough that reverse.png and close-ups see zero sky, with no ceiling slab
#: so the upper-left key light throws crisp flat shadows across the room (STYLE.md).
WALL_TOP = 6.30
#: Architectural rail & cornice heights.
RAIL_Y = 1.02
SKIRT_Y = 0.14
CORNICE_Y = 3.55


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
        piv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
        new_verts = list({v for f in new_faces for v in f.verts})
        _rot_verts(new_verts, rot_xyz, piv)
    _paint(body, new_faces, part, smooth=False)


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
    _paint(body, faces, part, smooth=smooth)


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
    """Triangular Swiss/cheddar wedge with orange wax back rind and recessed dimple holes."""
    cx, cy, cz = at
    pts = [
        (cx - length * 0.52, cz),
        (cx + length * 0.48, cz - width * 0.50),
        (cx + length * 0.48, cz + width * 0.50),
    ]
    rot = (0.0, yaw_deg, tilt_deg)
    piv = (cx, cy + height * 0.5, cz)
    add_prism_y(body, pts, cy, cy + height, part, rot_xyz=rot, pivot=piv)
    # Wax rind strip along the thick back crust
    rind_pts = [
        (cx + length * 0.42, cz - width * 0.50),
        (cx + length * 0.50, cz - width * 0.51),
        (cx + length * 0.50, cz + width * 0.51),
        (cx + length * 0.42, cz + width * 0.50),
    ]
    add_prism_y(body, rind_pts, cy - 0.001, cy + height + 0.002, rind, rot_xyz=rot, pivot=piv)
    # Two stylized dark-ochre cheese holes on top & side
    add_prism_y(
        body,
        [
            (cx + length * 0.05, cz - width * 0.12),
            (cx + length * 0.20, cz - width * 0.15),
            (cx + length * 0.22, cz + width * 0.02),
            (cx + length * 0.07, cz + width * 0.04),
        ],
        cy + height - 0.003,
        cy + height + 0.004,
        "cheese-hole",
        rot_xyz=rot,
        pivot=piv,
    )
    add_prism_y(
        body,
        [
            (cx - length * 0.15, cz + width * 0.02),
            (cx - length * 0.03, cz + width * 0.00),
            (cx - length * 0.02, cz + width * 0.12),
            (cx - length * 0.14, cz + width * 0.11),
        ],
        cy + height - 0.003,
        cy + height + 0.004,
        "cheese-hole",
        rot_xyz=rot,
        pivot=piv,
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
    """Round cheese wheel (optionally Pac-Man notched with a wedge sliced out)."""
    if not cut:
        add_lathe(body, cx, cz, [(cy, radius), (cy + height, radius)], wax, sides=14, smooth=False)
        add_lathe(
            body,
            cx,
            cz,
            [(cy + height, radius * 0.88), (cy + height + 0.005, radius * 0.88)],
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
    # Outer wax band around the curved rim
    for k in range(segs):
        t0 = a0 + (a1 - a0) * k / segs
        t1 = a0 + (a1 - a0) * (k + 1) / segs
        r_in = radius * 0.93
        r_out = radius * 1.02
        seg_pts = [
            (cx + r_in * math.cos(t0), cz + r_in * math.sin(t0)),
            (cx + r_out * math.cos(t0), cz + r_out * math.sin(t0)),
            (cx + r_out * math.cos(t1), cz + r_out * math.sin(t1)),
            (cx + r_in * math.cos(t1), cz + r_in * math.sin(t1)),
        ]
        add_prism_y(body, seg_pts, cy - 0.001, cy + height + 0.002, wax)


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
    # Thin nibbled strip of cheese still clinging to inside of rind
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
    s = size
    pts = [
        (cx - 0.55 * s, cz - 0.35 * s),
        (cx + 0.15 * s, cz - 0.52 * s),
        (cx + 0.60 * s, cz - 0.12 * s),
        (cx + 0.38 * s, cz + 0.48 * s),
        (cx - 0.28 * s, cz + 0.42 * s),
        (cx - 0.62 * s, cz + 0.08 * s),
    ]
    add_prism_y(body, pts, cy, cy + 0.012, part, rot_xyz=(0.0, yaw_deg, 0.0), pivot=(cx, cy, cz))
    # Crumpled folded peak on top for 3D silhouette
    add_box(
        body,
        (cx - 0.24 * s, cy + 0.008, cz - 0.18 * s),
        (cx + 0.24 * s, cy + 0.042, cz + 0.18 * s),
        part if part != "paper" else "paper-shade",
        rot_xyz=(12.0, yaw_deg + 24.0, -10.0),
        pivot=(cx, cy + 0.02, cz),
    )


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
        self.scattered_cheese_mess()
        self.body.finish("bark-flat")
        # Hotspots (exact required nodes)
        self.door()
        self.fridge()
        self.posters()
        self.notepad()
        self.dog_bed()

    # --- 1. Floor, planks, plush velvet rug & rehearsal studio mat ---

    def floor_and_rugs(self) -> None:
        room, body = self.room, self.body
        # Walkable `floor` mesh at y = 0, front edge <= FRONT (0.015), spanning the whole room.
        room.floor(
            [(WALL_LEFT, WALL_Z), (WALL_RIGHT, WALL_Z), (WALL_RIGHT, FRONT), (WALL_LEFT, FRONT)],
            "boards",
        )
        # Floor continuation in front of FRONT out to the front wall behind cam_main
        body.plate(
            [(WALL_LEFT, 0.0, FRONT), (WALL_RIGHT, 0.0, FRONT), (WALL_RIGHT, 0.0, room.front), (WALL_LEFT, 0.0, room.front)],
            "boards",
            UP,
        )
        # Dark walnut floorboards with alternating tones & seams
        z, row = WALL_Z + 0.52, 0
        while z < room.front - 0.1:
            if row % 2 == 1:
                body.plate(
                    [(WALL_LEFT, 0.001, z - 0.52), (WALL_RIGHT, 0.001, z - 0.52), (WALL_RIGHT, 0.001, z), (WALL_LEFT, 0.001, z)],
                    "boards-alt",
                    UP,
                )
            body.plate(
                [(WALL_LEFT, 0.002, z), (WALL_RIGHT, 0.002, z), (WALL_RIGHT, 0.002, z + 0.018), (WALL_LEFT, 0.002, z + 0.018)],
                "board-seams",
                UP,
            )
            for x in range(-9 + (row % 2), 10, 3):
                jx = x + (0.7 * row) % 1.3
                body.plate(
                    [(jx, 0.002, z - 0.52), (jx + 0.018, 0.002, z - 0.52), (jx + 0.018, 0.002, z), (jx, 0.002, z)],
                    "board-seams",
                    UP,
                )
            z, row = z + 0.54, row + 1

        # Flashy crimson-and-gold velvet area rug under sofa & coffee table
        rx0, rx1, rz0, rz1 = -2.05, 0.50, -2.85, -1.05
        add_box(body, (rx0, 0.002, rz0), (rx1, 0.008, rz1), "rug-border")
        add_box(body, (rx0 + 0.09, 0.004, rz0 + 0.09), (rx1 - 0.09, 0.010, rz1 - 0.09), "rug-gold")
        add_box(body, (rx0 + 0.16, 0.006, rz0 + 0.16), (rx1 - 0.16, 0.012, rz1 - 0.16), "rug-main")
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

        # Dark charcoal & gold-trimmed studio rehearsal rug/mat in the right half (band area!)
        mx0, mx1, mz0, mz1 = 1.48, 4.45, -2.95, -0.58
        add_box(body, (mx0, 0.002, mz0), (mx1, 0.007, mz1), "mat-edge")
        add_box(body, (mx0 + 0.07, 0.004, mz0 + 0.07), (mx1 - 0.07, 0.009, mz1 - 0.07), "rehearsal-mat")
        # Subtle inner gold border line on rehearsal mat
        add_box(body, (mx0 + 0.16, 0.005, mz0 + 0.16), (mx1 - 0.16, 0.0095, mz0 + 0.19), "rug-gold")
        add_box(body, (mx0 + 0.16, 0.005, mz1 - 0.19), (mx1 - 0.16, 0.0095, mz1 - 0.16), "rug-gold")
        add_box(body, (mx0 + 0.16, 0.005, mz0 + 0.16), (mx0 + 0.19, 0.0095, mz1 - 0.16), "rug-gold")
        add_box(body, (mx1 - 0.19, 0.005, mz0 + 0.16), (mx1 - 0.16, 0.0095, mz1 - 0.16), "rug-gold")

    # --- 2. Closed-set shell, back wall, wainscoting, cornice & dressed side/front walls ---

    def walls_and_shell(self) -> None:
        room, body = self.room, self.body
        # Back wall sections framing the penthouse dusk window (x = 1.66..2.74, y = 1.24..3.04)
        wx0, wx1, wy0, wy1 = 1.66, 2.74, 1.24, 3.04
        for x0, x1, y0, y1 in (
            (WALL_LEFT, wx0, 0.0, WALL_TOP),
            (wx1, WALL_RIGHT, 0.0, WALL_TOP),
            (wx0, wx1, 0.0, wy0),
            (wx0, wx1, wy1, WALL_TOP),
        ):
            add_box(body, (x0, y0, WALL_Z - 0.24), (x1, y1, WALL_Z), "wall")

        # Subtle vertical pop-star tonal wallpaper stripes across the visible back wall
        sx = -5.4
        while sx < 5.4:
            if not (wx0 - 0.05 < sx < wx1 + 0.05):
                add_box(body, (sx, RAIL_Y + 0.04, WALL_Z), (sx + 0.22, CORNICE_Y - 0.02, WALL_Z + 0.006), "wall-stripe")
            sx += 0.44

        # Dark charcoal wainscoting + antique gold dado rail + dark skirting along back wall
        add_box(body, (WALL_LEFT, 0.0, WALL_Z), (WALL_RIGHT, RAIL_Y, WALL_Z + 0.032), "wainscot")
        add_box(body, (WALL_LEFT, RAIL_Y - 0.02, WALL_Z), (WALL_RIGHT, RAIL_Y + 0.055, WALL_Z + 0.075), "rail", bevel=0.008)
        add_box(body, (WALL_LEFT, 0.0, WALL_Z), (WALL_RIGHT, SKIRT_Y, WALL_Z + 0.055), "skirting", bevel=0.006)
        # Fielded wainscot recessed panels across back wall (clear of the left door)
        for px0, px1 in ((-3.30, -2.18), (-2.00, -0.78), (-0.62, 0.56), (0.72, 1.66), (1.82, 2.90), (3.08, 4.18), (4.34, 5.20)):
            add_box(body, (px0, 0.24, WALL_Z + 0.028), (px1, RAIL_Y - 0.14, WALL_Z + 0.044), "wainscot-inset")
            add_box(body, (px0 + 0.03, 0.27, WALL_Z + 0.042), (px1 - 0.03, RAIL_Y - 0.17, WALL_Z + 0.052), "wainscot")

        # Heavy dark penthouse cornice with gold trim strip at top of camera view
        add_box(body, (WALL_LEFT, CORNICE_Y, WALL_Z), (WALL_RIGHT, CORNICE_Y + 0.26, WALL_Z + 0.12), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.045, WALL_Z), (WALL_RIGHT, CORNICE_Y + 0.005, WALL_Z + 0.09), "cornice-gold")
        add_box(body, (WALL_LEFT, CORNICE_Y + 0.24, WALL_Z - 0.02), (WALL_RIGHT, WALL_TOP, WALL_Z + 0.03), "cornice")

        # Closed-set shell (#232): side walls + front wall behind cam_main + subfloor slab.
        # No ceiling slab so the upper-left key light throws crisp shadows (STYLE.md).
        room.shell(body, WALL_LEFT, WALL_RIGHT, WALL_Z, WALL_TOP, "wall-side", floor="boards")

        # Dress side walls for close-ups (especially right wall, which band close-ups look toward!)
        side_parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "frame": "gold",
            "picture": "poster-bg",
            "poster": "poster-red",
            "poster-mark": "gold",
        }
        left_parts = {k: side_parts[k] for k in ("wainscot", "rail", "skirting", "frame", "picture")}
        room.dress(body, WALL_LEFT, WALL_Z, 1.0, left_parts, rail=RAIL_Y, skirting=SKIRT_Y, pictures=(2.2, 5.2))
        room.dress(
            body,
            WALL_RIGHT,
            WALL_Z,
            -1.0,
            side_parts,
            rail=RAIL_Y,
            skirting=SKIRT_Y,
            pictures=(1.2, 3.8, 6.2),
            poster=2.3,
        )

        # Dress the front wall behind cam_main (seen in reverse.png)
        fz = room.front
        add_box(body, (WALL_LEFT, 0.0, fz - 0.035), (WALL_RIGHT, RAIL_Y, fz), "wainscot")
        add_box(body, (WALL_LEFT, RAIL_Y - 0.02, fz - 0.075), (WALL_RIGHT, RAIL_Y + 0.055, fz), "rail")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.055), (WALL_RIGHT, SKIRT_Y, fz), "skirting")
        add_box(body, (WALL_LEFT, CORNICE_Y, fz - 0.10), (WALL_RIGHT, CORNICE_Y + 0.24, fz), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.04, fz - 0.08), (WALL_RIGHT, CORNICE_Y, fz), "cornice-gold")
        # Framed gold discs & Bark tour poster on the front wall
        for fx in (-2.4, 2.4):
            add_box(body, (fx - 0.52, 1.65, fz - 0.05), (fx + 0.52, 2.75, fz), "gold")
            add_box(body, (fx - 0.44, 1.73, fz - 0.065), (fx + 0.44, 2.67, fz - 0.04), "poster-bg")
            add_disc_z(body, fx, 2.28, fz - 0.085, fz - 0.06, 0.28, "gold", sides=18)
            add_disc_z(body, fx, 2.28, fz - 0.092, fz - 0.082, 0.10, "poster-red", sides=12)
        add_box(body, (-0.95, 1.55, fz - 0.05), (0.95, 2.95, fz), "gold")
        add_box(body, (-0.86, 1.64, fz - 0.068), (0.86, 2.86, fz - 0.04), "poster-red")
        room.sign("front-bark-1", "BARK ANTHONY", "gold", 0.24, (0.0, 2.45, fz - 0.08), turn=(0.0, 180.0, 0.0))
        room.sign("front-bark-2", "SOLD OUT TOUR", "paper", 0.15, (0.0, 2.02, fz - 0.08), turn=(0.0, 180.0, 0.0))

    # --- 3. Tall penthouse dusk window onto Punland's evening skyline ---

    def penthouse_window(self) -> None:
        body = self.body
        x0, x1, y0, y1 = 1.66, 2.74, 1.24, 3.04
        # Hollow outer dark window frame (four perimeter rails so the dusk sky shines through!)
        fw = 0.085
        add_box(body, (x0 - fw, y0 - fw, WALL_Z - 0.24), (x0, y1 + fw, WALL_Z + 0.06), "window-frame", bevel=0.006)
        add_box(body, (x1, y0 - fw, WALL_Z - 0.24), (x1 + fw, y1 + fw, WALL_Z + 0.06), "window-frame", bevel=0.006)
        add_box(body, (x0 - fw, y0 - fw, WALL_Z - 0.24), (x1 + fw, y0, WALL_Z + 0.06), "window-frame", bevel=0.006)
        add_box(body, (x0 - fw, y1, WALL_Z - 0.24), (x1 + fw, y1 + fw, WALL_Z + 0.06), "window-frame", bevel=0.006)
        # Projecting dark walnut sill
        add_box(body, (x0 - 0.14, y0 - 0.10, WALL_Z), (x1 + 0.14, y0 - 0.01, WALL_Z + 0.16), "wood-dark", bevel=0.008)
        # Dusk sky backdrop behind the window opening (STYLE.md dusk -> haze -> horizon bands)
        zb = WALL_Z - 0.36
        add_box(body, (x0 - 0.12, y0 - 0.08, zb - 0.04), (x1 + 0.12, y0 + 0.44, zb), "horizon")
        add_box(body, (x0 - 0.12, y0 + 0.44, zb - 0.04), (x1 + 0.12, y0 + 1.08, zb), "haze")
        add_box(body, (x0 - 0.12, y0 + 1.08, zb - 0.04), (x1 + 0.12, y1 + 0.10, zb), "dusk")
        # Crescent dusk moon glowing in the upper left pane
        add_disc_z(body, x0 + 0.24, y1 - 0.30, zb + 0.01, zb + 0.025, 0.085, "bulb", sides=14)
        add_disc_z(body, x0 + 0.28, y1 - 0.28, zb + 0.02, zb + 0.035, 0.072, "dusk", sides=14)
        # Silhouetted Punland rooftops & warm lit city windows
        buildings = (
            (x0 + 0.00, x0 + 0.30, y0 + 0.72),
            (x0 + 0.28, x0 + 0.60, y0 + 1.02),
            (x0 + 0.56, x0 + 0.86, y0 + 0.84),
            (x0 + 0.82, x1 + 0.02, y0 + 1.12),
        )
        for bx0, bx1, by1 in buildings:
            add_box(body, (bx0, y0, zb + 0.01), (bx1, by1, zb + 0.07), "skyline")
        # Warm glowing skyline windows (`window-glow` is self-lit!)
        for wx, wy in (
            (x0 + 0.13, y0 + 0.48),
            (x0 + 0.22, y0 + 0.28),
            (x0 + 0.40, y0 + 0.78),
            (x0 + 0.50, y0 + 0.50),
            (x0 + 0.68, y0 + 0.62),
            (x0 + 0.76, y0 + 0.34),
            (x0 + 0.94, y0 + 0.86),
            (x0 + 0.96, y0 + 0.56),
        ):
            add_box(body, (wx - 0.036, wy - 0.046, zb + 0.068), (wx + 0.036, wy + 0.046, zb + 0.082), "window-glow")
        # Crisp window mullions
        mx = 0.5 * (x0 + x1)
        add_box(body, (mx - 0.022, y0, WALL_Z - 0.14), (mx + 0.022, y1, WALL_Z + 0.02), "window-frame")
        for my in (y0 + 0.60, y0 + 1.22):
            add_box(body, (x0, my - 0.020, WALL_Z - 0.14), (x1, my + 0.020, WALL_Z + 0.02), "window-frame")
        # Sleek dark plum penthouse curtains flanking the window with gold rod & finials
        add_tube(body, [(x0 - 0.24, y1 + 0.16, WALL_Z + 0.10), (x1 + 0.24, y1 + 0.16, WALL_Z + 0.10)], 0.016, "brass", sides=8)
        for fx in (x0 - 0.25, x1 + 0.25):
            add_ellipsoid(body, (fx, y1 + 0.16, WALL_Z + 0.10), (0.032, 0.032, 0.032), "gold", segs=8, rings=4)
        for cx0, cx1 in ((x0 - 0.22, x0 + 0.06), (x1 - 0.06, x1 + 0.22)):
            add_box(body, (cx0, y0 - 0.06, WALL_Z + 0.04), (cx1, y1 + 0.15, WALL_Z + 0.13), "curtain", bevel=0.014)
            # Gold curtain tieback sash
            add_box(body, (cx0 - 0.01, y0 + 0.52, WALL_Z + 0.05), (cx1 + 0.01, y0 + 0.59, WALL_Z + 0.145), "brass", bevel=0.006)
        # Small forgotten cheese wedge sitting on the windowsill!
        add_cheese_wedge(body, (x0 + 0.28, y0 - 0.01, WALL_Z + 0.08), length=0.15, width=0.10, height=0.055, yaw_deg=18.0)

    # --- 4. Overhead pop-star track spotlights ---

    def lighting_track(self) -> None:
        body = self.body
        # Sleek matte-black ceiling light track bar across the back wall with brass spotlight cans
        ty, tz = 3.38, WALL_Z + 0.36
        add_tube(body, [(-3.6, ty, tz), (4.3, ty, tz)], 0.018, "iron", sides=8)
        for sx in (-3.2, -1.6, 0.0, 1.6, 3.2, 4.1):
            add_tube(body, [(sx, ty, tz), (sx, CORNICE_Y + 0.15, tz)], 0.012, "iron", sides=6)
        # Brass-ringed studio spotlight cans angled toward the posters, fridge & rehearsal corner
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

    # --- 5. Big flashy tufted velvet pop-star sofa ---

    def sofa(self) -> None:
        body = self.body
        x0, x1 = -1.92, 0.32
        z_back, z_front = WALL_Z + 0.08, WALL_Z + 1.02
        # Four tapered gold-capped mid-century legs
        for lx in (x0 + 0.12, x1 - 0.12):
            for lz in (z_back + 0.12, z_front - 0.12):
                add_lathe(body, lx, lz, [(0.0, 0.022), (0.14, 0.036)], "brass", sides=8)
        # Main upholstered base frame
        add_box(body, (x0, 0.14, z_back), (x1, 0.34, z_front), "sofa-dark", bevel=0.02)
        # Gold trim strip along bottom front edge of sofa
        add_box(body, (x0 + 0.02, 0.15, z_front - 0.01), (x1 - 0.02, 0.19, z_front + 0.015), "brass", bevel=0.004)
        # High tufted velvet backrest
        add_box(body, (x0 + 0.04, 0.32, z_back), (x1 - 0.04, 1.06, z_back + 0.28), "sofa", bevel=0.04)
        # Sculpted gold button tufting & quilted vertical pleats across the sofa back
        for k in range(5):
            bx = x0 + 0.30 + k * (x1 - x0 - 0.60) / 4
            add_box(body, (bx - 0.012, 0.44, z_back + 0.26), (bx + 0.012, 0.96, z_back + 0.29), "sofa-dark")
            for by in (0.60, 0.84):
                add_ellipsoid(body, (bx, by, z_back + 0.285), (0.020, 0.020, 0.014), "gold", segs=8, rings=4)
        # Chunky plush armrests at both ends
        for ax0, ax1 in ((x0 - 0.04, x0 + 0.22), (x1 - 0.22, x1 + 0.04)):
            add_box(body, (ax0, 0.26, z_back + 0.02), (ax1, 0.72, z_front + 0.02), "sofa", bevel=0.045)
            add_box(body, (ax0 + 0.02, 0.68, z_back + 0.05), (ax1 - 0.02, 0.75, z_front + 0.01), "sofa-cushion", bevel=0.025)
        # Three deep seat cushions
        inner_w = (x1 - 0.22) - (x0 + 0.22)
        cw = inner_w / 3.0
        for i in range(3):
            cx0 = x0 + 0.22 + i * cw + 0.012
            cx1 = x0 + 0.22 + (i + 1) * cw - 0.012
            add_box(body, (cx0, 0.32, z_back + 0.24), (cx1, 0.48, z_front + 0.03), "sofa-cushion", bevel=0.03)
        # Throw pillows (one gold-trimmed teal pillow on the left, one crimson/gold tilted on right)
        add_box(
            body,
            (x0 + 0.24, 0.48, z_back + 0.28),
            (x0 + 0.56, 0.82, z_back + 0.44),
            "throw-teal",
            bevel=0.035,
            rot_xyz=(-14.0, 18.0, 12.0),
        )
        add_box(
            body,
            (x1 - 0.56, 0.48, z_back + 0.29),
            (x1 - 0.25, 0.78, z_back + 0.44),
            "rug-gold",
            bevel=0.032,
            rot_xyz=(-12.0, -22.0, -14.0),
        )
        # Messily draped teal throw blanket folded over the backrest onto the seat
        add_box(
            body,
            (x1 - 0.88, 1.01, z_back - 0.01),
            (x1 - 0.48, 1.085, z_back + 0.31),
            "throw-teal",
            bevel=0.016,
        )
        add_box(
            body,
            (x1 - 0.86, 0.52, z_back + 0.25),
            (x1 - 0.50, 1.04, z_back + 0.32),
            "throw-teal",
            bevel=0.016,
            rot_xyz=(-6.0, 0.0, 3.0),
        )
        add_box(
            body,
            (x1 - 0.84, 0.47, z_back + 0.28),
            (x1 - 0.52, 0.54, z_back + 0.56),
            "throw-teal",
            bevel=0.014,
            rot_xyz=(0.0, 6.0, 0.0),
        )
        # Messy cheese rind & crumpled wrapper perched on the left armrest
        add_cheese_rind(body, x0 + 0.09, 0.75, z_front - 0.18, radius=0.085, yaw_deg=42.0)
        add_wrapper(body, x0 + 0.42, 0.48, z_front - 0.14, size=0.13, yaw_deg=-25.0, part="foil")

    # --- 6. Mid-century walnut & brass coffee table (holding `hit_notepad`) ---

    def coffee_table(self) -> None:
        body = self.body
        x0, x1 = -1.46, 0.04
        z0, z1 = -2.18, -1.48
        top_y = 0.46
        # Four splayed dark-walnut legs with brass ferrule feet
        for sx, lx in ((-1, x0 + 0.14), (1, x1 - 0.14)):
            for sz, lz in ((-1, z0 + 0.12), (1, z1 - 0.12)):
                add_tube(
                    body,
                    [(lx + sx * 0.05, 0.0, lz + sz * 0.04), (lx, top_y - 0.04, lz)],
                    [0.022, 0.032],
                    "wood-dark",
                    sides=8,
                )
                add_tube(
                    body,
                    [(lx + sx * 0.05, 0.0, lz + sz * 0.04), (lx + sx * 0.035, 0.09, lz + sz * 0.028)],
                    [0.024, 0.026],
                    "brass",
                    sides=8,
                )
        # Lower shelf holding messy vinyl sleeves & magazines
        add_box(body, (x0 + 0.12, 0.17, z0 + 0.10), (x1 - 0.12, 0.20, z1 - 0.10), "wood-dark", bevel=0.006)
        add_box(body, (x0 + 0.22, 0.20, z0 + 0.16), (x0 + 0.58, 0.225, z0 + 0.50), "poster-red", rot_xyz=(0.0, 14.0, 0.0))
        add_box(body, (x0 + 0.28, 0.225, z0 + 0.18), (x0 + 0.62, 0.25, z0 + 0.52), "poster-violet", rot_xyz=(0.0, -8.0, 0.0))
        add_box(body, (x1 - 0.52, 0.20, z0 + 0.18), (x1 - 0.20, 0.23, z0 + 0.46), "paper", rot_xyz=(0.0, 22.0, 0.0))
        # Sleek bevelled walnut tabletop with flashy brass perimeter rim
        add_box(body, (x0, top_y - 0.048, z0), (x1, top_y, z1), "wood-mid", bevel=0.012)
        add_box(body, (x0 - 0.008, top_y - 0.042, z0 - 0.008), (x1 + 0.008, top_y - 0.012, z1 + 0.008), "brass", bevel=0.006)
        # Props on the coffee table beside `hit_notepad` (which sits at x = -0.88..-0.34):
        # Left end: gold-rimmed mug + half-eaten cheese wedge + crumpled wrapper
        add_lathe(body, x0 + 0.20, z0 + 0.26, [(top_y, 0.046), (top_y + 0.105, 0.044)], "poster-teal", sides=12)
        add_lathe(body, x0 + 0.20, z0 + 0.26, [(top_y + 0.098, 0.046), (top_y + 0.108, 0.046)], "gold", sides=12)
        add_cheese_wedge(body, (x0 + 0.34, top_y, z1 - 0.22), length=0.16, width=0.11, height=0.06, yaw_deg=-28.0)
        # Right end: tilted brass ashtray/coaster, red wax mini cheese & crumpled foil
        add_lathe(body, x1 - 0.20, z0 + 0.28, [(top_y, 0.075), (top_y + 0.022, 0.082)], "brass", sides=14)
        add_cheese_wheel(body, x1 - 0.22, top_y, z1 - 0.20, radius=0.075, height=0.048, cut=False, wax="cheese-red-wax")
        add_wrapper(body, x1 - 0.38, top_y, z0 + 0.18, size=0.12, yaw_deg=35.0, part="paper")

    # --- 7. Rehearsal corner (right half: acoustic panels, amp stack, guitar, monitor, mic stand) ---

    def rehearsal_corner(self) -> None:
        body = self.body
        # Acoustic studio foam diamond tiles mounted on the back-right wall (x = 3.50..4.78)
        fx0, fy0 = 3.50, 1.56
        cols, rows = 3, 3
        tile = 0.37
        gap = 0.045
        for r in range(rows):
            for c in range(cols):
                tx0 = fx0 + c * (tile + gap)
                ty0 = fy0 + r * (tile + gap)
                tone = "foam" if (r + c) % 2 == 0 else "foam-light"
                add_box(body, (tx0, ty0, WALL_Z), (tx0 + tile, ty0 + tile, WALL_Z + 0.045), tone, bevel=0.008)
                # Horizontal or vertical acoustic wedge ribs
                for k in range(3):
                    if (r + c) % 2 == 0:
                        ry = ty0 + 0.06 + k * 0.115
                        add_box(body, (tx0 + 0.03, ry, WALL_Z + 0.042), (tx0 + tile - 0.03, ry + 0.045, WALL_Z + 0.072), "foam-light")
                    else:
                        rx = tx0 + 0.06 + k * 0.115
                        add_box(body, (rx, ty0 + 0.03, WALL_Z + 0.042), (rx + 0.045, ty0 + tile - 0.03, WALL_Z + 0.072), "foam")

        # Glowing gold neon-bar sign above the acoustic wall
        add_box(body, (3.44, 2.86, WALL_Z), (4.82, 3.24, WALL_Z + 0.05), "iron", bevel=0.008)
        add_box(body, (3.48, 2.90, WALL_Z + 0.045), (4.78, 2.93, WALL_Z + 0.068), "neon")
        add_box(body, (3.48, 3.17, WALL_Z + 0.045), (4.78, 3.20, WALL_Z + 0.068), "neon")
        self.room.sign("rehearsal-sign", "LIVE · REHEARSAL", "neon", 0.135, (4.13, 3.05, WALL_Z + 0.068), spacing=1.10)

        # Vintage guitar amp stack tucked cleanly against the back-right wall (x = 3.88..4.72)
        ax0, ax1 = 3.88, 4.72
        az0, az1 = WALL_Z + 0.06, WALL_Z + 0.56
        # Bottom speaker cabinet
        add_box(body, (ax0, 0.0, az0), (ax1, 0.78, az1), "amp-cab", bevel=0.016)
        add_box(body, (ax0 + 0.05, 0.06, az1 - 0.01), (ax1 - 0.05, 0.72, az1 + 0.018), "amp-grille")
        add_box(body, (ax0 + 0.04, 0.05, az1 + 0.012), (ax1 - 0.04, 0.075, az1 + 0.025), "brass")
        add_box(body, (ax0 + 0.04, 0.705, az1 + 0.012), (ax1 - 0.04, 0.73, az1 + 0.025), "brass")
        # Speaker cones glimpsed behind grille + gold badge
        for sx in (ax0 + 0.25, ax1 - 0.25):
            add_disc_z(body, sx, 0.39, az1 + 0.016, az1 + 0.022, 0.15, "iron", sides=14)
        add_box(body, (0.5 * (ax0 + ax1) - 0.12, 0.58, az1 + 0.018), (0.5 * (ax0 + ax1) + 0.12, 0.65, az1 + 0.032), "gold")
        # Amp head resting on top of the cabinet
        add_box(body, (ax0 + 0.05, 0.78, az0 + 0.04), (ax1 - 0.05, 1.08, az1 - 0.02), "amp-cab", bevel=0.014)
        add_box(body, (ax0 + 0.09, 0.84, az1 - 0.025), (ax1 - 0.09, 0.99, az1 - 0.002), "brass")
        for k in range(6):
            kx = ax0 + 0.16 + k * 0.10
            add_disc_z(body, kx, 0.915, az1 - 0.005, az1 + 0.020, 0.022, "iron", sides=8)
        # Glowing power pilot light on amp head
        add_ellipsoid(body, (ax1 - 0.14, 0.96, az1 + 0.005), (0.014, 0.014, 0.014), "bulb", segs=6, rings=3)
        # Stray cheese rind perched on top of the amp head!
        add_cheese_rind(body, ax0 + 0.28, 1.08, 0.5 * (az0 + az1), radius=0.08, yaw_deg=-30.0)

        # Low angled floor monitor wedge beside the amp (tucked back so floor stays wide open)
        add_prism_y(
            body,
            [(3.22, WALL_Z + 0.34), (3.76, WALL_Z + 0.34), (3.76, WALL_Z + 0.72), (3.22, WALL_Z + 0.72)],
            0.0,
            0.22,
            "amp-cab",
            rot_xyz=(0.0, -14.0, 0.0),
        )
        add_box(
            body,
            (3.27, 0.10, WALL_Z + 0.44),
            (3.71, 0.25, WALL_Z + 0.71),
            "amp-grille",
            rot_xyz=(-22.0, -14.0, 0.0),
        )

        # Flashy red-and-gold electric guitar mounted cleanly on the wall between window & acoustic foam!
        gx, gy, gz = 3.20, 1.98, WALL_Z + 0.06
        # Double-cut angular pop-star electric guitar: wide lower bout, waisted upper bout & horns
        add_box(body, (gx - 0.16, gy - 0.31, gz), (gx + 0.16, gy - 0.08, gz + 0.055), "guitar-red", bevel=0.024)
        add_box(body, (gx - 0.11, gy - 0.12, gz), (gx + 0.11, gy + 0.04, gz + 0.055), "guitar-red", bevel=0.018)
        # Upper cutaway horns
        add_box(body, (gx - 0.14, gy - 0.04, gz + 0.004), (gx - 0.06, gy + 0.11, gz + 0.050), "guitar-red", bevel=0.012, rot_xyz=(0.0, 0.0, 12.0))
        add_box(body, (gx + 0.06, gy - 0.04, gz + 0.004), (gx + 0.14, gy + 0.08, gz + 0.050), "guitar-red", bevel=0.012, rot_xyz=(0.0, 0.0, -12.0))
        # Gold pickguard, twin pickups & bridge
        add_box(body, (gx - 0.10, gy - 0.23, gz + 0.050), (gx + 0.08, gy - 0.04, gz + 0.062), "gold")
        add_box(body, (gx - 0.055, gy - 0.19, gz + 0.058), (gx + 0.055, gy - 0.15, gz + 0.072), "iron")
        add_box(body, (gx - 0.055, gy - 0.09, gz + 0.058), (gx + 0.055, gy - 0.05, gz + 0.072), "iron")
        add_box(body, (gx - 0.06, gy - 0.26, gz + 0.055), (gx + 0.06, gy - 0.23, gz + 0.072), "steel-light")
        # Neck, fretboard, silver strings & angled headstock
        add_box(body, (gx - 0.026, gy + 0.02, gz + 0.015), (gx + 0.026, gy + 0.56, gz + 0.048), "wood-warm")
        add_box(body, (gx - 0.018, gy + 0.02, gz + 0.046), (gx + 0.018, gy + 0.56, gz + 0.055), "wood-dark")
        add_box(body, (gx - 0.046, gy + 0.54, gz + 0.012), (gx + 0.046, gy + 0.71, gz + 0.048), "guitar-red", bevel=0.008, rot_xyz=(0.0, 0.0, -8.0))
        add_box(body, (gx - 0.06, gy + 0.50, WALL_Z), (gx + 0.06, gy + 0.56, gz + 0.06), "iron")

        # Tall potted studio palm tucked at far-right corner (x = 4.92, z = -2.45) to frame the room
        px, pz = 4.92, -2.48
        add_lathe(body, px, pz, [(0.0, 0.18), (0.36, 0.23), (0.40, 0.24)], "brass", sides=12)
        add_lathe(body, px, pz, [(0.38, 0.20), (0.40, 0.20)], "wood-dark", sides=10)
        for ang, h, spread in ((-140, 1.18, 0.34), (-95, 1.38, 0.28), (-55, 1.24, 0.32), (25, 1.12, 0.26), (160, 1.28, 0.30)):
            rad = math.radians(ang)
            tx, tz = px + spread * math.cos(rad), pz + spread * math.sin(rad)
            add_tube(body, [(px, 0.38, pz), (px + 0.45 * (tx - px), 0.38 + 0.58 * (h - 0.38), pz + 0.45 * (tz - pz)), (tx, h, tz)], [0.018, 0.014, 0.008], "stem", sides=6)
            add_box(
                body,
                (tx - 0.14, h - 0.02, tz - 0.08),
                (tx + 0.14, h + 0.03, tz + 0.08),
                "leaf",
                bevel=0.01,
                rot_xyz=(18.0, ang, -16.0),
                pivot=(tx, h, tz),
            )

        # Signature MIC STAND in the rehearsal corner!
        # Placed at (x = 2.62, z = -2.62): prominent and unmistakably readable, yet behind the
        # four band-member standing spots so the right-half floor stays wide open!
        mx, mz = 2.62, -2.62
        # Heavy round cast-iron weighted base with brass collar
        add_lathe(body, mx, mz, [(0.0, 0.19), (0.028, 0.185), (0.055, 0.055)], "iron", sides=16)
        add_lathe(body, mx, mz, [(0.055, 0.036), (0.11, 0.026)], "brass", sides=10)
        # Main vertical steel mic pole + telescoping clutch
        add_tube(body, [(mx, 0.06, mz), (mx, 1.36, mz)], 0.014, "steel", sides=10)
        add_lathe(body, mx, mz, [(0.86, 0.024), (0.93, 0.024)], "iron", sides=10)
        add_ellipsoid(body, (mx, 1.36, mz), (0.030, 0.030, 0.030), "iron", segs=8, rings=4)
        # Angled boom arm reaching slightly forward-left toward the vocalist spot
        boom_back = (mx + 0.24, 1.24, mz - 0.14)
        boom_tip = (mx - 0.30, 1.54, mz + 0.18)
        add_tube(body, [boom_back, boom_tip], 0.011, "steel-light", sides=8)
        add_ellipsoid(body, boom_back, (0.028, 0.028, 0.028), "brass", segs=8, rings=4)
        # Mic clip & classic shiny silver vocal microphone (angled toward the performer)
        add_box(body, (boom_tip[0] - 0.025, boom_tip[1] - 0.02, boom_tip[2] - 0.025), (boom_tip[0] + 0.025, boom_tip[1] + 0.04, boom_tip[2] + 0.025), "iron")
        mic_tail = (boom_tip[0] + 0.06, boom_tip[1] + 0.02, boom_tip[2] - 0.03)
        mic_head = (boom_tip[0] - 0.08, boom_tip[1] + 0.07, boom_tip[2] + 0.05)
        add_tube(body, [mic_tail, mic_head], [0.016, 0.024], "iron", sides=10)
        add_ellipsoid(body, mic_head, (0.042, 0.042, 0.042), "steel-light", segs=12, rings=6)
        # Gold grill ring around the classic studio mic head
        add_tube(body, [(mic_head[0] + 0.01, mic_head[1] - 0.005, mic_head[2] - 0.01), (mic_head[0] - 0.01, mic_head[1] + 0.005, mic_head[2] + 0.01)], 0.044, "brass", sides=10)
        # Coiled black XLR cable snaking from the mic stand over to the guitar amp
        add_tube(
            body,
            [
                (mx + 0.02, 0.02, mz + 0.06),
                (mx + 0.35, 0.016, mz + 0.22),
                (mx + 0.78, 0.016, mz + 0.08),
                (3.62, 0.016, mz - 0.12),
                (ax0 + 0.08, 0.02, az1 + 0.04),
            ],
            0.012,
            "iron",
            sides=6,
        )

    # --- 8. Cheese rinds and wrappers scattered across the flat ---

    def scattered_cheese_mess(self) -> None:
        body = self.body
        # Rinds & crumpled wrappers across the rug, near the sofa, dog bed & rehearsal edge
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

        # A couple of stray nibbled wedges on the floor near the coffee table & fridge trail
        add_cheese_wedge(body, (-1.88, 0.012, -1.85), length=0.17, width=0.11, height=0.062, yaw_deg=34.0)
        add_cheese_wedge(body, (0.36, 0.012, -2.26), length=0.14, width=0.09, height=0.052, yaw_deg=-115.0)

    # --- 9. Hotspot: Entrance door (`hit_door` with `leaf_door` & `spawn_door`) ---

    def door(self) -> None:
        d = self.room.body()
        x0, x1 = -4.52, -3.52
        z = WALL_Z + 0.01
        # Moulded dark outer door frame + projecting pediment lintel
        add_box(d, (x0 - 0.11, 0.0, z), (x1 + 0.11, 2.38, z + 0.095), "door-frame", bevel=0.008)
        add_box(d, (x0 - 0.16, 2.36, z), (x1 + 0.16, 2.46, z + 0.14), "door-frame", bevel=0.010)
        add_box(d, (x0 - 0.13, 2.34, z + 0.08), (x1 + 0.13, 2.38, z + 0.13), "brass")
        # Moving door leaf (`door-leaf` is the material split into `leaf_door`!)
        add_box(d, (x0, 0.01, z + 0.02), (x1, 2.28, z + 0.105), "door-leaf")
        # Raised lacquered door panels with gold trim fillets (inside the leaf's bounds -> swing with leaf!)
        for py0, py1 in ((0.24, 0.96), (1.16, 2.08)):
            add_box(d, (x0 + 0.13, py0, z + 0.095), (x1 - 0.13, py1, z + 0.128), "door-panel", bevel=0.008)
            add_box(d, (x0 + 0.16, py0 + 0.03, z + 0.122), (x1 - 0.16, py1 - 0.03, z + 0.134), "brass")
            add_box(d, (x0 + 0.19, py0 + 0.06, z + 0.128), (x1 - 0.19, py1 - 0.06, z + 0.140), "door-panel")
        # Brass kickplate, peephole & flashy lever handle (on the right stile)
        add_box(d, (x0 + 0.04, 0.02, z + 0.102), (x1 - 0.04, 0.14, z + 0.122), "brass")
        add_disc_z(d, 0.5 * (x0 + x1), 1.66, z + 0.135, z + 0.152, 0.032, "gold", sides=10)
        add_box(d, (x1 - 0.14, 0.99, z + 0.10), (x1 - 0.06, 1.15, z + 0.126), "brass", bevel=0.004)
        add_box(d, (x1 - 0.22, 1.05, z + 0.125), (x1 - 0.08, 1.09, z + 0.175), "gold", bevel=0.006)
        # Flashy gold star/number plaque above the door (outside `top=2.28`, stays on wall)
        add_box(d, (x0 + 0.18, 2.52, z + 0.01), (x1 - 0.18, 2.78, z + 0.08), "iron", bevel=0.006)
        add_box(d, (x0 + 0.20, 2.54, z + 0.075), (x1 - 0.20, 2.57, z + 0.095), "gold")
        add_box(d, (x0 + 0.20, 2.73, z + 0.075), (x1 - 0.20, 2.76, z + 0.095), "gold")
        sign_d = self.room.sign("door-sign", "PENTHOUSE B", "gold", 0.105, (0.5 * (x0 + x1), 2.65, z + 0.092), spacing=1.08)
        # Doormat on the floor in front of the door (outside leaf's proud box)
        add_box(d, (x0 - 0.04, 0.002, z + 0.18), (x1 + 0.04, 0.022, z + 0.72), "mat", bevel=0.006)
        add_box(d, (x0 + 0.03, 0.018, z + 0.24), (x1 - 0.03, 0.025, z + 0.66), "brass")
        add_box(d, (x0 + 0.07, 0.020, z + 0.28), (x1 - 0.07, 0.027, z + 0.62), "mat")
        door_obj = d.finish("door")
        self.room.hotspot("door", door_obj, sign_d, strict=False)
        self.room.leaf(door_obj, ["door-leaf"], proud=0.10, top=2.28)

    # --- 10. Hotspot: Open fridge spilling cheese (`hit_fridge`) ---

    def fridge(self) -> None:
        f = self.room.body()
        x0, x1 = -3.14, -2.24
        z0, z1 = WALL_Z + 0.06, WALL_Z + 0.74
        h = 1.94
        # Retro-glam cream fridge outer shell (hollowed front cavity so the open interior shines!)
        wall_t = 0.07
        # Back wall, left/right side walls, top & bottom plinth
        add_box(f, (x0, 0.0, z0), (x1, h, z0 + wall_t), "fridge", bevel=0.012)
        add_box(f, (x0, 0.0, z0), (x0 + wall_t, h, z1), "fridge", bevel=0.012)
        add_box(f, (x1 - wall_t, 0.0, z0), (x1, h, z1), "fridge", bevel=0.012)
        add_box(f, (x0, 0.0, z0), (x1, 0.14, z1), "fridge-shade", bevel=0.010)
        add_box(f, (x0 - 0.01, h - 0.10, z0 - 0.01), (x1 + 0.01, h + 0.04, z1 + 0.02), "fridge", bevel=0.025)
        # Retro teal & gold trim accent band on the fridge crown + brass feet
        add_box(f, (x0 - 0.015, h - 0.06, z1 + 0.01), (x1 + 0.015, h - 0.01, z1 + 0.032), "fridge-teal")
        add_box(f, (0.5 * (x0 + x1) - 0.16, h - 0.05, z1 + 0.025), (0.5 * (x0 + x1) + 0.16, h - 0.01, z1 + 0.042), "gold")
        # Bright glowing interior backliner (`lamp-inner` is self-lit in look.ts!)
        add_box(f, (x0 + wall_t, 0.14, z0 + wall_t), (x1 - wall_t, h - 0.10, z0 + wall_t + 0.03), "fridge-inner")
        add_box(f, (x0 + 0.14, h - 0.24, z0 + wall_t + 0.02), (x1 - 0.14, h - 0.12, z0 + wall_t + 0.08), "lamp-inner")
        add_box(f, (x0 + 0.12, 0.30, z0 + wall_t + 0.02), (x1 - 0.12, h - 0.26, z0 + wall_t + 0.04), "lamp-inner")

        # Four interior shelves packed to bursting with cheese!
        shelf_ys = (0.48, 0.88, 1.28, 1.62)
        for sy in shelf_ys:
            add_box(f, (x0 + wall_t, sy - 0.02, z0 + wall_t + 0.02), (x1 - wall_t, sy, z1 - 0.05), "steel-light")
            add_box(f, (x0 + wall_t, sy - 0.022, z1 - 0.06), (x1 - wall_t, sy + 0.006, z1 - 0.035), "fridge-teal")

        # Top shelf (1.62): stacked red-wax Edam balls & pale Brie rounds
        add_cheese_wheel(f, x0 + 0.26, 1.62, z0 + 0.36, radius=0.11, height=0.11, cut=False, wax="cheese-red-wax")
        add_cheese_wheel(f, x0 + 0.50, 1.62, z0 + 0.34, radius=0.12, height=0.08, cut=False, wax="cheese-pale")
        add_cheese_wheel(f, x0 + 0.50, 1.70, z0 + 0.34, radius=0.11, height=0.075, cut=False, wax="cheese-pale")
        add_cheese_wedge(f, (x1 - 0.20, 1.62, z0 + 0.42), length=0.19, width=0.13, height=0.09, yaw_deg=140.0)

        # Upper-mid shelf (1.28): huge notched golden cheddar wheel + chunky wedges
        add_cheese_wheel(f, x0 + 0.32, 1.28, z0 + 0.38, radius=0.17, height=0.13, cut=True, yaw_deg=-25.0)
        add_cheese_wedge(f, (x1 - 0.24, 1.28, z0 + 0.42), length=0.22, width=0.15, height=0.11, yaw_deg=-150.0)
        add_cheese_wedge(f, (x1 - 0.26, 1.39, z0 + 0.40), length=0.18, width=0.12, height=0.085, yaw_deg=20.0)

        # Lower-mid shelf (0.88): overflowing stack of cheddar blocks & tipping wedge!
        add_box(f, (x0 + 0.14, 0.88, z0 + 0.22), (x0 + 0.44, 1.05, z0 + 0.54), "cheese", bevel=0.012)
        add_box(f, (x0 + 0.16, 1.05, z0 + 0.25), (x0 + 0.42, 1.18, z0 + 0.52), "cheese-pale", bevel=0.010)
        add_cheese_wheel(f, x1 - 0.26, 0.88, z0 + 0.40, radius=0.15, height=0.11, cut=True, wax="cheese-red-wax", yaw_deg=55.0)
        # Wedge hanging precariously off the shelf lip!
        add_cheese_wedge(f, (x0 + 0.50, 0.86, z1 - 0.02), length=0.22, width=0.14, height=0.09, yaw_deg=78.0, tilt_deg=-18.0)

        # Bottom shelf (0.48) & crisper floor (0.14): packed wheels & wedges tumbling forward
        add_cheese_wheel(f, x0 + 0.30, 0.48, z0 + 0.40, radius=0.17, height=0.12, cut=False, wax="cheese-rind")
        add_cheese_wedge(f, (x1 - 0.26, 0.48, z0 + 0.42), length=0.24, width=0.16, height=0.11, yaw_deg=110.0)
        add_cheese_wheel(f, x0 + 0.44, 0.14, z0 + 0.44, radius=0.19, height=0.12, cut=True, yaw_deg=10.0)
        add_cheese_wedge(f, (x0 + 0.24, 0.14, z1 - 0.04), length=0.22, width=0.14, height=0.09, yaw_deg=55.0)

        # Open fridge door swung wide open OUT into the room (-96 degrees on left hinge, so it
        # extends toward +Z and slightly left — showing the door cheese racks without touching `hit_door`!)
        hinge = (x0, 0.0, z1)
        door_w = x1 - x0
        open_deg = -96.0
        # Door slab rotated around left hinge (built flat along +X then rotated -96 deg around +Y)
        add_box(
            f,
            (x0, 0.06, z1),
            (x0 + door_w, h - 0.06, z1 + 0.09),
            "fridge",
            bevel=0.016,
            rot_xyz=(0.0, open_deg, 0.0),
            pivot=hinge,
        )
        # Inner door recess (faces +X / toward the room & camera when swung -96 deg!)
        add_box(
            f,
            (x0 + 0.08, 0.16, z1 - 0.02),
            (x0 + door_w - 0.08, h - 0.16, z1 + 0.01),
            "fridge-inner",
            rot_xyz=(0.0, open_deg, 0.0),
            pivot=hinge,
        )
        for dy in (0.46, 0.96, 1.44):
            add_box(
                f,
                (x0 + 0.10, dy, z1 - 0.13),
                (x0 + door_w - 0.10, dy + 0.075, z1 - 0.005),
                "fridge-teal",
                rot_xyz=(0.0, open_deg, 0.0),
                pivot=hinge,
            )
            add_box(
                f,
                (x0 + 0.16, dy + 0.04, z1 - 0.11),
                (x0 + 0.44, dy + 0.21, z1 - 0.015),
                "cheese",
                bevel=0.008,
                rot_xyz=(0.0, open_deg, 0.0),
                pivot=hinge,
            )
            add_box(
                f,
                (x0 + 0.50, dy + 0.04, z1 - 0.11),
                (x0 + 0.74, dy + 0.18, z1 - 0.015),
                "cheese-pale",
                bevel=0.008,
                rot_xyz=(0.0, open_deg, 0.0),
                pivot=hinge,
            )
        # Chunky chrome retro door handle on the outer edge of the swung door
        add_box(
            f,
            (x0 + door_w - 0.10, 0.95, z1 + 0.085),
            (x0 + door_w - 0.04, 1.38, z1 + 0.165),
            "steel-light",
            bevel=0.010,
            rot_xyz=(0.0, open_deg, 0.0),
            pivot=hinge,
        )

        # Tumbled heap of spilled cheese right in front of the open fridge!
        add_cheese_wheel(f, -2.56, 0.002, z1 + 0.28, radius=0.18, height=0.11, cut=True, yaw_deg=28.0)
        add_cheese_wedge(f, (-2.24, 0.002, z1 + 0.20), length=0.24, width=0.15, height=0.095, yaw_deg=-35.0)
        add_cheese_wedge(f, (-2.80, 0.002, z1 + 0.48), length=0.21, width=0.13, height=0.085, yaw_deg=118.0)
        add_cheese_wedge(f, (-2.38, 0.002, z1 + 0.52), length=0.19, width=0.12, height=0.075, yaw_deg=42.0)
        add_cheese_wheel(f, -2.68, 0.112, z1 + 0.24, radius=0.10, height=0.075, cut=False, wax="cheese-red-wax")
        add_cheese_rind(f, -2.10, 0.002, z1 + 0.38, radius=0.10, yaw_deg=65.0)
        add_wrapper(f, -2.56, 0.002, z1 + 0.64, size=0.17, yaw_deg=-22.0, part="paper")
        add_wrapper(f, -2.90, 0.002, z1 + 0.18, size=0.15, yaw_deg=48.0, part="foil")

        # Flashy gold-and-black retro boombox + spare cheese wedge perched on top of the fridge
        add_box(f, (x0 + 0.10, h + 0.04, z0 + 0.22), (x0 + 0.56, h + 0.26, z0 + 0.46), "iron", bevel=0.010)
        for sx in (x0 + 0.20, x0 + 0.46):
            add_disc_z(f, sx, h + 0.15, z0 + 0.455, z0 + 0.472, 0.072, "brass", sides=12)
            add_disc_z(f, sx, h + 0.15, z0 + 0.468, z0 + 0.480, 0.048, "amp-grille", sides=10)
        add_box(f, (x0 + 0.28, h + 0.12, z0 + 0.455), (x0 + 0.38, h + 0.21, z0 + 0.474), "steel-light")
        add_tube(f, [(x0 + 0.16, h + 0.26, z0 + 0.34), (x0 + 0.16, h + 0.32, z0 + 0.34), (x0 + 0.50, h + 0.32, z0 + 0.34), (x0 + 0.50, h + 0.26, z0 + 0.34)], 0.012, "steel-light", sides=6)
        add_cheese_wedge(f, (x1 - 0.18, h + 0.04, z0 + 0.40), length=0.20, width=0.13, height=0.085, yaw_deg=-20.0)

        self.room.hotspot("fridge", f.finish("fridge"), strict=False)

    # --- 11. Hotspot: Bark's posters & gold discs on the back wall (`hit_posters`) ---

    def posters(self) -> None:
        p = self.room.body()
        z = WALL_Z + 0.01

        # A. Centerpiece Large Framed Concert Poster of Bark Anthony (x = -1.26..+0.02, y = 1.48..3.10)
        px0, px1, py0, py1 = -1.26, 0.02, 1.48, 3.10
        pmx = 0.5 * (px0 + px1)
        # Thick gold frame + dark pop-star concert backdrop
        add_box(p, (px0, py0, z), (px1, py1, z + 0.055), "gold", bevel=0.010)
        add_box(p, (px0 + 0.06, py0 + 0.06, z + 0.048), (px1 - 0.06, py1 - 0.06, z + 0.070), "poster-bg")
        # Bold crimson & violet diagonal concert spotlight bands across the poster
        add_box(p, (px0 + 0.06, py0 + 0.28, z + 0.068), (px1 - 0.06, py0 + 0.42, z + 0.076), "poster-red")
        add_box(p, (px0 + 0.06, py1 - 0.40, z + 0.068), (px1 - 0.06, py1 - 0.28, z + 0.076), "poster-red")
        add_disc_z(p, pmx, 2.24, z + 0.066, z + 0.078, 0.42, "poster-violet", sides=16)
        add_disc_z(p, pmx, 2.24, z + 0.074, z + 0.084, 0.32, "poster-red", sides=16)

        # Stylized angular pop-art portrait of Bark Anthony (his quiff, drop ears, snout & leather jacket!)
        # Shoulders & popped black leather jacket with gold lapels and cream V-neck shirt
        add_box(p, (pmx - 0.32, py0 + 0.42, z + 0.078), (pmx + 0.32, py0 + 0.72, z + 0.092), "bark-jacket", bevel=0.012)
        add_box(p, (pmx - 0.11, py0 + 0.44, z + 0.088), (pmx + 0.11, py0 + 0.74, z + 0.098), "bark-shirt")
        # Crisp leather lapels with antique gold zipper line
        add_box(p, (pmx - 0.22, py0 + 0.50, z + 0.094), (pmx - 0.09, py0 + 0.75, z + 0.104), "iron", rot_xyz=(0.0, 0.0, 12.0))
        add_box(p, (pmx + 0.09, py0 + 0.50, z + 0.094), (pmx + 0.22, py0 + 0.75, z + 0.104), "iron", rot_xyz=(0.0, 0.0, -12.0))
        add_box(p, (pmx - 0.012, py0 + 0.43, z + 0.096), (pmx + 0.012, py0 + 0.56, z + 0.104), "brass")
        # Neck & angular hound head
        add_box(p, (pmx - 0.075, py0 + 0.71, z + 0.084), (pmx + 0.075, py0 + 0.84, z + 0.096), "bark-fur")
        add_box(p, (pmx - 0.16, py0 + 0.80, z + 0.086), (pmx + 0.16, py0 + 1.13, z + 0.104), "bark-fur", bevel=0.018)
        # Beveled square hound muzzle, sleek dark nose & smug smirk
        add_box(p, (pmx - 0.10, py0 + 0.81, z + 0.098), (pmx + 0.14, py0 + 0.95, z + 0.114), "bark-muzzle", bevel=0.012)
        add_box(p, (pmx - 0.01, py0 + 0.91, z + 0.108), (pmx + 0.11, py0 + 0.97, z + 0.122), "iron", bevel=0.008)
        add_box(p, (pmx - 0.04, py0 + 0.84, z + 0.112), (pmx + 0.08, py0 + 0.858, z + 0.120), "ink", rot_xyz=(0.0, 0.0, 8.0))
        # Plush mahogany drop ears flanking his cheeks
        add_box(p, (pmx - 0.25, py0 + 0.73, z + 0.088), (pmx - 0.14, py0 + 1.07, z + 0.106), "bark-ears", bevel=0.014, rot_xyz=(0.0, 0.0, 10.0))
        add_box(p, (pmx + 0.14, py0 + 0.73, z + 0.088), (pmx + 0.25, py0 + 1.07, z + 0.106), "bark-ears", bevel=0.014, rot_xyz=(0.0, 0.0, -10.0))
        # Iconic rockabilly pompadour quiff
        add_box(p, (pmx - 0.17, py0 + 1.08, z + 0.092), (pmx + 0.20, py0 + 1.24, z + 0.114), "bark-quiff", bevel=0.022, rot_xyz=(0.0, 0.0, -10.0))
        # Cool dark rockstar sunglasses across his eyes!
        add_box(p, (pmx - 0.14, py0 + 0.97, z + 0.108), (pmx - 0.02, py0 + 1.04, z + 0.120), "iron")
        add_box(p, (pmx + 0.02, py0 + 0.97, z + 0.108), (pmx + 0.14, py0 + 1.04, z + 0.120), "iron")
        add_box(p, (pmx - 0.02, py0 + 1.00, z + 0.110), (pmx + 0.02, py0 + 1.025, z + 0.118), "gold")
        # Poster typography in Bebas Neue
        s_top = self.room.sign("poster-bark-top", "BARK ANTHONY", "gold", 0.165, (pmx, py1 - 0.17, z + 0.085), spacing=1.08)
        s_bot = self.room.sign("poster-bark-bot", "#1 HIT · LIVE", "paper", 0.13, (pmx, py0 + 0.17, z + 0.085), spacing=1.12)

        # B. Flanking Framed Gold Disc Plaques (left & right of the poster)
        def gold_disc_plaque(cx: float, cy: float, w: float, h: float, label_col: str, tilt: float = 0.0) -> None:
            piv = (cx, cy, z + 0.04)
            rot = (0.0, 0.0, tilt)
            add_box(p, (cx - w * 0.5, cy - h * 0.5, z), (cx + w * 0.5, cy + h * 0.5, z + 0.048), "gold", bevel=0.008, rot_xyz=rot, pivot=piv)
            add_box(p, (cx - w * 0.44, cy - h * 0.44, z + 0.042), (cx + w * 0.44, cy + h * 0.44, z + 0.062), "poster-bg", rot_xyz=rot, pivot=piv)
            # Gleaming grooved gold LP disc
            r_disc = min(w, h) * 0.34
            dy = cy + h * 0.08
            add_disc_z(p, cx, dy, z + 0.060, z + 0.078, r_disc, "gold", sides=20, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.075, z + 0.081, r_disc * 0.78, "brass", sides=18, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.079, z + 0.084, r_disc * 0.64, "gold", sides=18, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.082, z + 0.090, r_disc * 0.34, label_col, sides=14, rot_xyz=rot, pivot=piv)
            add_disc_z(p, cx, dy, z + 0.088, z + 0.095, r_disc * 0.08, "iron", sides=8, rot_xyz=rot, pivot=piv)
            # Small brass dedication nameplate below the disc
            add_box(
                p,
                (cx - w * 0.28, cy - h * 0.37, z + 0.060),
                (cx + w * 0.28, cy - h * 0.25, z + 0.076),
                "brass",
                rot_xyz=rot,
                pivot=piv,
            )

        # Upper-left gold disc plaque (straight)
        gold_disc_plaque(-1.74, 2.58, 0.72, 0.90, "poster-red", tilt=0.0)
        # Upper-right platinum/gold disc plaque (straight)
        gold_disc_plaque(0.56, 2.58, 0.72, 0.90, "poster-teal", tilt=0.0)
        # Lower-left mini gold single plaque (slightly crooked for messy pop-star vibe!)
        gold_disc_plaque(-1.74, 1.66, 0.58, 0.66, "poster-violet", tilt=4.5)
        # Lower-right glossy fan-club / album poster (tilted -5 degrees!)
        rx, ry = 0.60, 1.66
        add_box(p, (rx - 0.30, ry - 0.34, z), (rx + 0.30, ry + 0.34, z + 0.036), "poster-teal", rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        add_box(p, (rx - 0.24, ry - 0.28, z + 0.032), (rx + 0.24, ry + 0.28, z + 0.044), "poster-bg", rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        add_disc_z(p, rx, ry + 0.02, z + 0.042, z + 0.056, 0.16, "gold", sides=14, rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))
        add_disc_z(p, rx, ry + 0.02, z + 0.054, z + 0.062, 0.06, "poster-red", sides=10, rot_xyz=(0.0, 0.0, -5.0), pivot=(rx, ry, z + 0.02))

        # Extra unframed gold disc propped on the right side near the window (x = 1.24, y = 2.26)
        gold_disc_plaque(1.24, 2.28, 0.56, 0.74, "poster-red", tilt=-3.5)

        self.room.hotspot("posters", p.finish("posters"), s_top, s_bot, strict=False)

    # --- 12. Hotspot: Small notepad with cheese on the coffee table (`hit_notepad`) ---

    def notepad(self) -> None:
        n = self.room.body()
        # Placed prominently on the coffee table (top_y = 0.46), angled toward cam_main
        cx, cy, cz = -0.64, 0.46, -1.78
        yaw = -14.0
        piv = (cx, cy, cz)
        # Cardboard backing + thick stack of cream songwriting paper pages
        add_box(n, (cx - 0.20, cy, cz - 0.16), (cx + 0.20, cy + 0.012, cz + 0.16), "wood-dark", rot_xyz=(0.0, yaw, 0.0), pivot=piv)
        add_box(n, (cx - 0.19, cy + 0.010, cz - 0.15), (cx + 0.19, cy + 0.036, cz + 0.15), "paper", bevel=0.004, rot_xyz=(0.0, yaw, 0.0), pivot=piv)
        # Top half-turned/curled page corner for lively silhouette
        add_box(n, (cx - 0.18, cy + 0.035, cz - 0.14), (cx + 0.18, cy + 0.042, cz + 0.14), "paper", rot_xyz=(0.0, yaw + 2.0, 0.0), pivot=piv)
        # Dark spiral wire binding loops along the back/top edge
        for k in range(7):
            bx = cx - 0.15 + k * 0.05
            add_box(
                n,
                (bx - 0.007, cy + 0.026, cz - 0.172),
                (bx + 0.007, cy + 0.054, cz - 0.135),
                "iron",
                rot_xyz=(0.0, yaw, 0.0),
                pivot=piv,
            )
        # Half-written song lyric & staff ink lines across the open page
        for k in range(5):
            lz = cz - 0.095 + k * 0.044
            w_line = 0.28 if k < 3 else (0.18 if k == 3 else 0.10)
            add_box(
                n,
                (cx - 0.15, cy + 0.041, lz - 0.005),
                (cx - 0.15 + w_line, cy + 0.046, lz + 0.005),
                "ink",
                rot_xyz=(0.0, yaw, 0.0),
                pivot=piv,
            )
        # Chunky yellow songwriting pencil resting diagonally across the bottom of the pad
        add_box(
            n,
            (cx - 0.17, cy + 0.044, cz + 0.07),
            (cx + 0.13, cy + 0.064, cz + 0.092),
            "pencil",
            rot_xyz=(0.0, yaw + 18.0, 0.0),
            pivot=piv,
        )
        add_box(
            n,
            (cx + 0.13, cy + 0.045, cz + 0.072),
            (cx + 0.17, cy + 0.063, cz + 0.090),
            "poster-red",
            rot_xyz=(0.0, yaw + 18.0, 0.0),
            pivot=piv,
        )
        # BIG TELLTALE CHEESE CLUE ON THE NOTEPAD:
        # Melted golden cheese smear splodged across the lyrics + chunky Swiss wedge perched on top!
        add_prism_y(
            n,
            [
                (cx - 0.05, cz - 0.08),
                (cx + 0.12, cz - 0.10),
                (cx + 0.17, cz + 0.02),
                (cx + 0.09, cz + 0.10),
                (cx - 0.06, cz + 0.06),
            ],
            cy + 0.041,
            cy + 0.050,
            "cheese-pale",
            rot_xyz=(0.0, yaw, 0.0),
            pivot=piv,
        )
        add_cheese_wedge(
            n,
            (cx + 0.06, cy + 0.044, cz - 0.02),
            length=0.20,
            width=0.13,
            height=0.078,
            yaw_deg=yaw + 26.0,
        )
        # Scattered cheese crumbs on the page corner
        for ox, oz, r in ((-0.12, 0.04, 0.018), (-0.08, -0.06, 0.014), (0.14, 0.08, 0.016)):
            add_box(
                n,
                (cx + ox - r, cy + 0.042, cz + oz - r),
                (cx + ox + r, cy + 0.056, cz + oz + r),
                "cheese",
                rot_xyz=(0.0, yaw + 20.0, 0.0),
                pivot=piv,
            )

        self.room.hotspot("notepad", n.finish("notepad"), strict=False)

    # --- 13. Hotspot: Luxury VIP pop-star dog bed (`hit_dog-bed`) ---

    def dog_bed(self) -> None:
        db = self.room.body()
        # Tucked neatly beside the right end of the sofa (x = 0.56..1.44, z = -3.22..-2.44)
        cx, cz = 1.00, -2.84
        rx, rz = 0.44, 0.36
        # Raised gold-trimmed base plinth
        add_lathe(db, cx, cz, [(0.0, rx * 0.98), (0.06, rx)], "brass", sides=18, scale_z=rz / rx, smooth=False)
        # Plush inner quilted cream cushion
        add_lathe(
            db,
            cx,
            cz,
            [(0.06, rx * 0.86), (0.17, rx * 0.88), (0.20, rx * 0.72)],
            "dog-cushion",
            sides=18,
            scale_z=rz / rx,
            smooth=True,
        )
        # Raised curved crimson-velvet bolster rim around back, left & right (step-in notch at front!)
        segs = 14
        a0 = math.radians(-30.0)
        a1 = math.radians(210.0)
        for k in range(segs):
            t0 = a0 + (a1 - a0) * k / segs
            t1 = a0 + (a1 - a0) * (k + 1) / segs
            r_in, r_out = 0.72, 1.02
            pts = [
                (cx + rx * r_in * math.cos(t0), cz - rz * r_in * math.sin(t0)),
                (cx + rx * r_out * math.cos(t0), cz - rz * r_out * math.sin(t0)),
                (cx + rx * r_out * math.cos(t1), cz - rz * r_out * math.sin(t1)),
                (cx + rx * r_in * math.cos(t1), cz - rz * r_in * math.sin(t1)),
            ]
            add_prism_y(db, pts, 0.055, 0.34, "dog-bed")
            # Rounded top bolster cap in slightly brighter velvet
            add_prism_y(db, pts, 0.33, 0.38, "sofa-cushion")
        # Gold studs around the bolster & VIP gold bone nameplate on the front lip!
        for k in range(5):
            ang = math.radians(15.0 + k * 37.5)
            add_ellipsoid(
                db,
                (cx + rx * 1.01 * math.cos(ang), 0.22, cz - rz * 1.01 * math.sin(ang)),
                (0.016, 0.016, 0.016),
                "gold",
                segs=6,
                rings=3,
            )
        # Front gold bone nameplate
        add_box(db, (cx - 0.14, 0.07, cz + rz - 0.02), (cx + 0.14, 0.16, cz + rz + 0.03), "gold", bevel=0.008)
        for bx in (cx - 0.14, cx + 0.14):
            for by in (0.08, 0.15):
                add_ellipsoid(db, (bx, by, cz + rz + 0.015), (0.032, 0.028, 0.022), "gold", segs=8, rings=4)
        # Chewed squeaky bone toy & stray cheese rind nestled in the dog bed cushion
        add_box(db, (cx - 0.16, 0.19, cz - 0.04), (cx + 0.08, 0.24, cz + 0.03), "bone", bevel=0.010, rot_xyz=(0.0, 22.0, 0.0))
        for bx in (cx - 0.16, cx + 0.08):
            add_ellipsoid(db, (bx, 0.215, cz + 0.01), (0.038, 0.032, 0.048), "bone", segs=8, rings=4)
        add_cheese_rind(db, cx + 0.14, 0.19, cz + 0.08, radius=0.085, yaw_deg=-40.0)

        self.room.hotspot("dog-bed", db.finish("dog-bed"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("bark-flat", COLOURS, content=DEFAULT_CONTENT)
    BarkFlat(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
