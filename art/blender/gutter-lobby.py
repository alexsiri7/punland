"""Lionel Rent-chie's Gutter Lane building lobby (`scene/gutter-lobby`), Act 3:
the cheap scuffed apartment lobby linking the street (`GUTTER LANE`) via a splayed
left wall, a real staircase climbing up to `FLATS 1-6`, the absurdly over-fortified
front door of Rent-chie's Security Room, and — tucked past a brick utility pillar down
a dim short side hallway — the completely plain, unlocked, unmarked wooden back door
to the exact same Security Room.

Layout (in metres, through `cam_main`, closed interior set with downward-facing ceiling
so close-ups show ZERO sky):
- Far left splayed wall (`(-5.05, -1.70)` to `(-3.95, wall)`): `hit_street-door`
  (`leaf_street-door`, `spawn_street-door`) — scuffed street exit door angled into the
  room with glowing `EXIT` transom box and `GUTTER LANE` lettering.
- Left (`x = -3.68..-2.56`): `hit_paws-door` (`spawn_paws-door` on the 3rd tread,
  hidden `leaf_paws-door` up in the dark top turn, plus raised `floor_stairs`) — open
  stairwell climbing away from the camera with 10 steps, lighter nosings, worn maroon
  stair runner with brass rods, wooden banister with newel post and balusters, dark
  right-turn top landing, and a brass `FLATS 1-6` plate centred above the opening.
- Center (`x = 0.00`): `hit_security-front` — THE COMEDIC FORTRESS DOOR: heavy riveted
  dark steel vault door draped with crisscrossed iron chains, 4 chunky padlocks, glowing
  red numeric keypad, biometric palm-scanner box, glowing red security laser bars, and
  loud yellow-and-black `SECURITY ROOM — KEEP OUT` sign.
- Mid-right (`x = 1.28..1.96`): weathered brick utility pillar with copper conduit pipes.
- Right (`x = 2.18..3.82`, depth to `z = -5.85`): open cased archway into a dimmer short
  side hallway with floorboards, skirting, copper pipe, mop bucket, and on the far end
  wall (`x = 2.76..3.62`, `z = -5.85`): `hit_security-back` (`leaf_security-back`,
  `spawn_security-back`) — totally plain, ordinary wooden door with a simple shiny brass
  lever handle and NO sign of any kind.

    blender -b --factory-startup --python art/blender/gutter-lobby.py -- \\
        --out frontend/public/models/scenes/gutter-lobby.glb \\
        [--previews docs/screenshots/blender/gutter-lobby]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.scene import DOORWAY, FRONT, GLTF_TO_BLENDER, UP, Room

COLOURS = {
    # Scuffed hallway floorboards & faded corridor runner
    "boards": "#453832",
    "boards-alt": "#4F4038",
    "board-seams": "#2C221E",
    "runner-base": "#5A3D44",
    "runner-border": "#8C6D4E",
    "runner-stripe": "#3F4E56",
    "mat": "#464148",
    # Peeling cheap hallway wallpaper, damp patches & woodwork (matches paws-room.py)
    "wall": "#6D6A78",
    "wall-stripe": "#63606E",
    "wall-side": "#5D5A68",
    "wall-peel": "#8B8594",
    "plaster": "#595458",
    "plaster-dark": "#433E44",
    "damp-ring": "#4E4A52",
    "ceiling": "#4E4B58",
    "skirting": "#352A28",
    "cornice": "#2A1C1A",
    "cornice-mid": "#443634",
    # Brick utility pillar & copper pipes
    "brick": "#6E4038",
    "brick-shade": "#5A332D",
    "mortar": "#4A4448",
    "pipe": "#7D5B4A",
    # Doors & hardware
    "door-frame": "#2A1C1A",
    "door-paint": "#4A5E58",       # Reverse-wall METERS / BOILER utility doors (matches paws-room.py)
    "door-panel": "#3B4C47",
    "door-trim": "#5D726B",
    "street-paint": "#3C4654",     # Street exit door slate-blue
    "street-panel": "#2E3642",
    "wood-plain": "#8A6244",       # Totally ordinary wooden back door & banister
    "wood-panel": "#755238",
    "wood-trim": "#9C7352",
    "brass": "#C9A86A",
    "brass-bright": "#E3C58A",
    "iron": "#2F2D35",
    "iron-mid": "#43424E",
    "steel": "#353844",            # Heavy fortress steel door
    "steel-dark": "#23252E",
    "steel-rivet": "#555968",
    "chrome": "#9896A4",
    # Hazard sign & notices
    "hazard-yellow": "#E0B43C",
    "ink": "#1C1A20",
    "paper": "#D9CDB4",
    "paper-cream": "#E8E4DC",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "cork": "#8F6A4A",
    # Self-lit glow materials (matching look.ts GLOW_MATERIALS)
    "bulb": "#FFE3A0",             # Warm bare hallway bulb
    "exit-glow": "#64B882",        # Glowing green EXIT sign above street door
    "neon": "#E8423B",             # Glowing red security laser beams & keypad LED!
    "screen-glow": "#5FA39A",      # Glowing cyan biometric palm-scanner screen!
    "window-glow": "#E8B566",      # Frosted transom glow
    "cord": "#222128",
}

DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/gutter-lobby",
    "label": "PUNLAND · RENT-CHIE BUILDING",
    "place": {"verb": "In", "name": "Rent-chie's building"},
    "start": {"x": -1.85, "z": -1.05},
    "walkable": [
        {"x": -3.85, "z": -2.3},
        {"x": -3.65, "z": -2.65},
        {"x": -3.45, "z": -3.0},
        {"x": -2.7, "z": -3.0},
        {"x": -2.55, "z": -2.35},
        {"x": 2.55, "z": -2.35},
        {"x": 2.65, "z": -5.2},
        {"x": 3.36, "z": -5.2},
        {"x": 3.45, "z": -2.35},
        {"x": 4.1, "z": -2.35},
        {"x": 3.4, "z": 0.0},
        {"x": -3.4, "z": 0.0},
    ],
    "hotspots": [
        {"id": "paws-door", "target": {"node": "paws-door"}, "walkTo": {"x": -3.08, "z": -2.95}},
        {"id": "street-door", "target": {"node": "street-door"}, "walkTo": {"x": -3.6, "z": -2.55}},
        {"id": "security-front", "target": {"node": "security-front"}, "walkTo": {"x": 0.0, "z": -1.6}},
        {"id": "security-back", "target": {"node": "security-back"}, "walkTo": {"x": 3.15, "z": -5.05}},
    ],
}

LEFT_WALL = -5.05
RIGHT_WALL = 5.05
WALL_TOP = 4.20
SKIRTING_Y = 0.15
CORNICE_Y = 3.55

# Splayed left wall endpoints (x, z): P1 on straight left wall -> P0 on back wall
SPLAY_P0_X = -3.95
SPLAY_P1_Z = -1.70

# Stairs opening in back wall
STAIRS_X0 = -3.68
STAIRS_X1 = -2.56
STAIRS_TOP = 2.72
STAIRS_STEPS = 10
STAIRS_RISER = 0.18
STAIRS_GOING = 0.24

# Back hallway archway & depth
HALL_X0 = 2.18
HALL_X1 = 3.82
HALL_TOP = 2.64
HALL_CEIL = 2.70
HALL_BACK = -5.85

# Back door on hallway far wall
BACK_DOOR_X0 = 2.76
BACK_DOOR_X1 = 3.62
BACK_DOOR_TOP = 2.22


# ---------------------------------------------------------------------------
# BMesh geometry helpers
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


def add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    px, py, pz = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    rx, ry, rz = math.radians(rot_x_deg), math.radians(rot_y_deg), math.radians(rot_z_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    def xf(x: float, y: float, z: float) -> Point:
        dx, dy, dz = x - px, y - py, z - pz
        if abs(rot_x_deg) > 1e-4:
            dy, dz = dy * cx - dz * sx, dy * sx + dz * cx
        if abs(rot_z_deg) > 1e-4:
            dx, dy = dx * cz - dy * sz, dx * sz + dy * cz
        if abs(rot_y_deg) > 1e-4:
            dx, dz = dx * cy + dz * sy, -dx * sy + dz * cy
        return (px + dx, py + dy, pz + dz)

    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(xf(*p))) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    _paint(body, faces, part, smooth=False)


def add_prism_xz(
    body: Body,
    pts_xz: Sequence[tuple[float, float]],
    y0: float,
    y1: float,
    part: str,
) -> None:
    """Vertical prism extruded from y0 to y1 over a 2D (x, z) polygon."""
    bm = body.bm
    bot = [bm.verts.new(blender((x, y0, z))) for x, z in pts_xz]
    top = [bm.verts.new(blender((x, y1, z))) for x, z in pts_xz]
    n = len(pts_xz)
    faces = [bm.faces.new(top), bm.faces.new(list(reversed(bot)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
    _paint(body, faces, part, smooth=False)


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    prof: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 10,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = False,
) -> None:
    bm = body.bm
    rings = []
    for y, r in prof:
        ring = [
            bm.verts.new(
                blender(
                    (
                        cx + r * math.cos(2 * math.pi * k / sides),
                        y,
                        cz + r * math.sin(2 * math.pi * k / sides),
                    )
                )
            )
            for k in range(sides)
        ]
        rings.append(ring)
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_bottom and prof[0][1] > 1e-5:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_top and prof[-1][1] > 1e-5:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_tube(
    body: Body,
    pts: Sequence[Point],
    radii: Sequence[float] | float,
    part: str,
    *,
    sides: int = 6,
    smooth: bool = False,
) -> None:
    bm = body.bm
    vecs = [Vector(p) for p in pts]
    rlist = [radii] * len(vecs) if isinstance(radii, (int, float)) else list(radii)
    rings = []
    prev_u: Vector | None = None
    for i, (p, r) in enumerate(zip(vecs, rlist)):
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
        rings.append(
            [
                bm.verts.new(
                    blender(
                        tuple(
                            p
                            + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides))
                            * r
                        )
                    )
                )
                for k in range(sides)
            ]
        )
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_poly_slab(
    body: Body,
    pts_xy: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    part: str,
) -> None:
    bm = body.bm
    back = [bm.verts.new(blender((x, y, z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in pts_xy]
    n = len(pts_xy)
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    _paint(body, faces, part, smooth=False)


def add_damp_patch(body: Body, x0: float, y_top: float, w: float, h: float, z_wall: float) -> None:
    """Cheap bedsit-building damp stain & peeling plaster patch."""
    halo = [
        (x0 - w * 0.12, y_top + h * 0.05),
        (x0 + w * 0.65, y_top + h * 0.08),
        (x0 + w * 1.08, y_top - h * 0.12),
        (x0 + w * 0.96, y_top - h * 0.85),
        (x0 + w * 0.35, y_top - h * 1.06),
        (x0 - w * 0.08, y_top - h * 0.58),
    ]
    add_poly_slab(body, halo, z_wall + 0.001, z_wall + 0.006, "damp-ring")
    tear = [
        (x0, y_top),
        (x0 + w * 0.86, y_top - h * 0.06),
        (x0 + w * 0.92, y_top - h * 0.44),
        (x0 + w * 0.68, y_top - h * 0.86),
        (x0 + w * 0.14, y_top - h * 0.72),
    ]
    add_poly_slab(body, tear, z_wall + 0.005, z_wall + 0.011, "plaster")


def add_chain(body: Body, p0: Point, p1: Point, sag: float, links: int, part: str = "iron") -> None:
    """Chunky stylized iron chain made of alternating flat/upright oval links with natural sag."""
    v0, v1 = Vector(p0), Vector(p1)
    span = v1 - v0
    length = span.length
    step_len = (length / links) * 0.66
    for i in range(links):
        t = (i + 0.5) / links
        p = v0.lerp(v1, t)
        p.y -= sag * 4.0 * t * (1.0 - t)
        t_next = min(1.0, t + 0.04)
        t_prev = max(0.0, t - 0.04)
        pa = v0.lerp(v1, t_prev)
        pa.y -= sag * 4.0 * t_prev * (1.0 - t_prev)
        pb = v0.lerp(v1, t_next)
        pb.y -= sag * 4.0 * t_next * (1.0 - t_next)
        ang_z = math.degrees(math.atan2(pb.y - pa.y, pb.x - pa.x))
        thick = 0.022 if i % 2 == 0 else 0.014
        depth = 0.018 if i % 2 == 0 else 0.026
        add_box(
            body,
            (p.x - step_len, p.y - thick, p.z - depth),
            (p.x + step_len, p.y + thick, p.z + depth),
            part if i % 2 == 0 else "iron-mid",
            rot_z_deg=ang_z,
            pivot=(p.x, p.y, p.z),
        )


def add_padlock(body: Body, cx: float, cy: float, cz: float, *, tilt_deg: float = 0.0, scale: float = 1.0) -> None:
    """Chunky cartoon brass-and-iron padlock hanging off the fortress chains."""
    w = 0.095 * scale
    h = 0.105 * scale
    d = 0.048 * scale
    piv = (cx, cy + h * 0.4, cz)
    shackle_pts = [
        (cx - w * 0.30, cy + h * 0.42, cz),
        (cx - w * 0.30, cy + h * 0.92, cz),
        (cx, cy + h * 1.06, cz),
        (cx + w * 0.30, cy + h * 0.92, cz),
        (cx + w * 0.30, cy + h * 0.42, cz),
    ]
    add_tube(body, shackle_pts, 0.014 * scale, "chrome", sides=6)
    add_box(body, (cx - w * 0.5, cy - h * 0.5, cz - d * 0.5), (cx + w * 0.5, cy + h * 0.48, cz + d * 0.5), "brass", rot_z_deg=tilt_deg, pivot=piv)
    add_box(body, (cx - w * 0.54, cy + h * 0.16, cz - d * 0.54), (cx + w * 0.54, cy + h * 0.36, cz + d * 0.54), "iron", rot_z_deg=tilt_deg, pivot=piv)
    add_box(body, (cx - w * 0.11, cy - h * 0.24, cz + d * 0.45), (cx + w * 0.11, cy + h * 0.06, cz + d * 0.58), "ink", rot_z_deg=tilt_deg, pivot=piv)


#: The middle of the landlord's cork board on the back wall, over the radiator.
COMPLAINTS_X = -1.72

#: The notes on it: who from, the paper, the pin, the middle (x from the board's, y) and the tilt.
COMPLAINTS = (
    ("FLAT 5", "paper", "poster-red", -0.335, 2.055, 3.0),
    ("FLAT 1", "paper-cream", "poster-teal", 0.005, 2.040, -2.5),
    ("FLAT 2", "paper", "poster-teal", 0.335, 2.060, 2.0),
    ("BOILER", "paper-cream", "poster-red", -0.330, 1.450, -3.5),
    ("FLAT 3", "paper", "poster-red", 0.010, 1.465, 2.5),
    ("FLAT 6", "paper-cream", "poster-teal", 0.340, 1.445, -2.0),
)

#: The same notes with the verse pinned up in order down the left, the rest moved over.
COMPLAINTS_VERSE = (
    ("FLAT 2", "paper", "poster-teal", -0.250, 2.075, 0.0),
    ("FLAT 3", "paper", "poster-red", -0.250, 1.750, 0.0),
    ("FLAT 5", "paper", "poster-red", -0.250, 1.425, 0.0),
    ("FLAT 1", "paper-cream", "poster-teal", 0.290, 2.060, -4.0),
    ("BOILER", "paper-cream", "poster-red", 0.300, 1.745, 3.5),
    ("FLAT 6", "paper-cream", "poster-teal", 0.285, 1.430, -2.5),
)


class GutterLobby:
    """Closed-set lobby of Lionel Rent-chie's Gutter Lane building."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m
        self.body = room.body()
        self.ceiling_obj = None

        # Splayed left wall basis: origin at P1=(-5.05, 0, -1.70), +u towards P0=(-3.95, 0, wall),
        # +d inward into the room (+X, +Z), -d outward away from the room.
        self.splay_p1 = Vector((LEFT_WALL, 0.0, SPLAY_P1_Z))
        self.splay_p0 = Vector((SPLAY_P0_X, 0.0, self.wall))
        diff = self.splay_p0 - self.splay_p1
        self.splay_len = diff.length
        self.splay_along = diff.normalized()
        self.splay_inward = Vector((-self.splay_along.z, 0.0, self.splay_along.x))
        self.splay_away = -self.splay_inward
        self.splay_yaw_rad = math.atan2(-self.splay_along.z, self.splay_along.x)
        self.splay_yaw_deg = math.degrees(self.splay_yaw_rad)

        # Street door opening along the splayed wall (u measured from P1 towards P0)
        self.sdoor_u0 = self.splay_len - 1.00
        self.sdoor_u1 = self.splay_len - 0.14
        self.sdoor_top = 2.24

    def splay_pt(self, u: float, y: float, d: float) -> Point:
        """World glTF point in splayed-wall coordinates (u along P1->P0, y up, d into room)."""
        p = self.splay_p1 + self.splay_along * u + Vector((0.0, y, 0.0)) + self.splay_inward * d
        return (p.x, p.y, p.z)

    def add_splay_box(
        self,
        body: Body,
        u0: float,
        u1: float,
        y0: float,
        y1: float,
        d0: float,
        d1: float,
        part: str,
    ) -> None:
        """Box aligned with the splayed left wall."""
        u0, u1 = min(u0, u1), max(u0, u1)
        y0, y1 = min(y0, y1), max(y0, y1)
        d0, d1 = min(d0, d1), max(d0, d1)
        pts = [
            self.splay_pt(u0, y0, d0),
            self.splay_pt(u1, y0, d0),
            self.splay_pt(u1, y1, d0),
            self.splay_pt(u0, y1, d0),
            self.splay_pt(u0, y0, d1),
            self.splay_pt(u1, y0, d1),
            self.splay_pt(u1, y1, d1),
            self.splay_pt(u0, y1, d1),
        ]
        bm = body.bm
        vs = [bm.verts.new(blender(p)) for p in pts]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
        faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
        _paint(body, faces, part, smooth=False)

    def splay_left_x(self, z: float) -> float:
        """Left interior wall X at depth z (splayed for z < SPLAY_P1_Z, else LEFT_WALL)."""
        if z >= SPLAY_P1_Z:
            return LEFT_WALL
        t = (z - self.wall) / (SPLAY_P1_Z - self.wall)
        t = max(0.0, min(1.0, t))
        return SPLAY_P0_X + t * (LEFT_WALL - SPLAY_P0_X)

    def build_all(self) -> None:
        self.ground()
        self.shell_and_walls()
        self.back_hallway_shell()
        self.brick_pillar_and_hall_decor()
        self.body.finish("lobby-shell")

        self.street_door()
        self.paws_stairs()
        self.complaints()
        self.security_fortress_door()
        self.security_back_door()

    # --- 1. Floorboards, hall runner, hallway floor & street doormat ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body

        # Single continuous `floor` mesh: chamfered back-left following splayed wall,
        # and extending seamlessly into the right-side back hallway up to HALL_BACK.
        floor_outline = [
            (LEFT_WALL, FRONT),
            (LEFT_WALL, SPLAY_P1_Z),
            (SPLAY_P0_X, wall),
            (HALL_X0, wall),
            (HALL_X0, HALL_BACK),
            (HALL_X1, HALL_BACK),
            (HALL_X1, wall),
            (RIGHT_WALL, wall),
            (RIGHT_WALL, FRONT),
        ]
        room.floor(floor_outline, "boards")

        # Floor continuation in front of walk line toward front wall (behind cam_main)
        body.plate(
            [
                (LEFT_WALL, 0.0, FRONT),
                (RIGHT_WALL, 0.0, FRONT),
                (RIGHT_WALL, 0.0, room.front + 0.1),
                (LEFT_WALL, 0.0, room.front + 0.1),
            ],
            "boards",
            UP,
        )

        # Worn floorboards running along the main lobby (clipped cleanly to splayed left wall)
        z, row = wall, 0
        plank_d = 0.42
        while z < room.front - 0.05:
            z_next = min(z + plank_d, room.front - 0.05)
            xl0 = self.splay_left_x(z) + 0.02
            xl1 = self.splay_left_x(z_next) + 0.02
            x_min = max(xl0, xl1)
            x = x_min + ((row * 1.43) % 1.9)
            if x > x_min + 0.25:
                x = x_min
            idx = row
            while x < RIGHT_WALL - 0.05:
                x_end = min(x + 2.0 + 0.5 * ((idx + row) % 3), RIGHT_WALL - 0.05)
                if (idx + row) % 2 == 1 and x_end - x > 0.05:
                    body.plate(
                        [
                            (x + 0.01, 0.0012, z + 0.01),
                            (x_end - 0.01, 0.0012, z + 0.01),
                            (x_end - 0.01, 0.0012, z_next - 0.01),
                            (x + 0.01, 0.0012, z_next - 0.01),
                        ],
                        "boards-alt",
                        UP,
                    )
                x = x_end
                idx += 1
            # Board seam clipped cleanly to the splayed wall
            seam_x0 = self.splay_left_x(z_next) + 0.02
            body.plate(
                [
                    (seam_x0, 0.0020, z_next - 0.008),
                    (RIGHT_WALL - 0.02, 0.0020, z_next - 0.008),
                    (RIGHT_WALL - 0.02, 0.0020, z_next + 0.008),
                    (seam_x0, 0.0020, z_next + 0.008),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Hallway floorboards running lengthwise from z = wall back to HALL_BACK (staggered planks)
        n_planks = 5
        pw = (HALL_X1 - HALL_X0 - 0.04) / n_planks
        for col in range(n_planks):
            hx0 = HALL_X0 + 0.02 + col * pw
            hx1 = hx0 + pw
            # Lengthwise seam between planks
            if col > 0:
                body.plate(
                    [
                        (hx0 - 0.006, 0.0020, HALL_BACK + 0.01),
                        (hx0 + 0.006, 0.0020, HALL_BACK + 0.01),
                        (hx0 + 0.006, 0.0020, wall - 0.01),
                        (hx0 - 0.006, 0.0020, wall - 0.01),
                    ],
                    "board-seams",
                    UP,
                )
            # Staggered butt joint along each plank
            z_split = HALL_BACK + 0.55 + ((col * 0.67) % 1.25)
            segs = ((HALL_BACK + 0.02, z_split - 0.007), (z_split + 0.007, wall - 0.02))
            for si, (za, zb) in enumerate(segs):
                if (col + si) % 2 == 1 and zb - za > 0.05:
                    body.plate(
                        [
                            (hx0 + 0.008, 0.0012, za),
                            (hx1 - 0.008, 0.0012, za),
                            (hx1 - 0.008, 0.0012, zb),
                            (hx0 + 0.008, 0.0012, zb),
                        ],
                        "boards-alt",
                        UP,
                    )
            body.plate(
                [
                    (hx0 + 0.006, 0.0020, z_split - 0.007),
                    (hx1 - 0.006, 0.0020, z_split - 0.007),
                    (hx1 - 0.006, 0.0020, z_split + 0.007),
                    (hx0 + 0.006, 0.0020, z_split + 0.007),
                ],
                "board-seams",
                UP,
            )

        # Faded maroon hallway runner rug stretching down the centre of the lobby
        add_box(body, (-4.20, 0.003, -1.78), (4.15, 0.010, -0.82), "runner-base")
        add_box(body, (-4.10, 0.010, -1.68), (4.05, 0.013, -0.92), "runner-border")
        add_box(body, (-3.98, 0.013, -1.58), (3.93, 0.016, -1.02), "runner-base")
        add_box(body, (-3.88, 0.016, -1.36), (3.83, 0.018, -1.24), "runner-stripe")

        # Scuffed doormat angled parallel to the splayed street exit door
        self.add_splay_box(body, self.sdoor_u0 + 0.02, self.sdoor_u1 - 0.02, 0.002, 0.018, 0.08, 0.56, "mat")

        # Subtle worn brass threshold strips at the stair opening and the hallway archway
        add_box(body, (STAIRS_X0, 0.0, wall - 0.02), (STAIRS_X1, 0.010, wall + 0.06), "brass")
        add_box(body, (HALL_X0, 0.0, wall - 0.02), (HALL_X1, 0.010, wall + 0.06), "brass")

    # --- 2. Closed lobby shell with real openings & splayed left wall ---

    def shell_and_walls(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        fz = room.front
        thick = 0.24

        # BACK WALL with REAL openings cut out for the stairs (STAIRS_X0..STAIRS_X1, y < STAIRS_TOP)
        # and for the back hallway (HALL_X0..HALL_X1, y < HALL_TOP).
        # One continuous upper wall header above STAIRS_TOP and clean non-overlapping lower piers
        # so the front plane at z = wall has ZERO seams or coplanar faces (zero shadow acne!).
        add_box(body, (SPLAY_P0_X, STAIRS_TOP, wall - thick), (RIGHT_WALL + thick, WALL_TOP + 0.2, wall), "wall")
        add_box(body, (HALL_X0, HALL_TOP, wall - thick), (HALL_X1, STAIRS_TOP, wall), "wall")
        add_box(body, (SPLAY_P0_X, 0.0, wall - thick), (STAIRS_X0, STAIRS_TOP, wall), "wall")
        add_box(body, (STAIRS_X1, 0.0, wall - thick), (HALL_X0, STAIRS_TOP, wall), "wall")
        add_box(body, (HALL_X1, 0.0, wall - thick), (RIGHT_WALL + thick, STAIRS_TOP, wall), "wall")

        # SPLAYED LEFT WALL from P1=(-5.05, -1.70) to P0=(-3.95, wall), with REAL opening for street door:
        # One continuous header above sdoor_top + clean left/right piers below (no vertical header seams).
        self.add_splay_box(body, 0.0, self.splay_len, self.sdoor_top, WALL_TOP + 0.2, -thick, 0.0, "wall-side")
        self.add_splay_box(body, 0.0, self.sdoor_u0, 0.0, self.sdoor_top, -thick, 0.0, "wall-side")
        self.add_splay_box(body, self.sdoor_u1, self.splay_len, 0.0, self.sdoor_top, -thick, 0.0, "wall-side")

        # Watertight corner miter prisms at P0 (splayed-to-back) and P1 (splayed-to-left)
        p0_out_splay = self.splay_pt(self.splay_len, 0.0, -thick)
        add_prism_xz(
            body,
            [
                (SPLAY_P0_X, wall),
                (SPLAY_P0_X, wall - thick),
                (p0_out_splay[0], p0_out_splay[2]),
            ],
            0.0,
            WALL_TOP + 0.2,
            "wall-side",
        )
        p1_out_splay = self.splay_pt(0.0, 0.0, -thick)
        add_prism_xz(
            body,
            [
                (LEFT_WALL, SPLAY_P1_Z),
                (p1_out_splay[0], p1_out_splay[2]),
                (LEFT_WALL - thick, SPLAY_P1_Z),
            ],
            0.0,
            WALL_TOP + 0.2,
            "wall-side",
        )

        # Straight LEFT side wall (from P1 forward to front wall behind cam_main)
        add_box(body, (LEFT_WALL - thick, 0.0, SPLAY_P1_Z), (LEFT_WALL, WALL_TOP + 0.2, fz + thick), "wall-side")
        # Straight RIGHT side wall (from back wall forward to front wall)
        add_box(body, (RIGHT_WALL, 0.0, wall - thick), (RIGHT_WALL + thick, WALL_TOP + 0.2, fz + thick), "wall-side")
        # FRONT wall behind cam_main
        add_box(body, (LEFT_WALL - thick, 0.0, fz), (RIGHT_WALL + thick, WALL_TOP + 0.2, fz + thick), "wall-side")

        # Sub-floor backing slab strictly under y = 0 (covering lobby + hallway so no floor seam leaks sky)
        add_prism_xz(
            body,
            [
                (LEFT_WALL - thick, fz + thick),
                (LEFT_WALL - thick, SPLAY_P1_Z),
                (SPLAY_P0_X, wall - thick),
                (RIGHT_WALL + thick, wall - thick),
                (RIGHT_WALL + thick, fz + thick),
            ],
            -0.20,
            -0.002,
            "boards",
        )
        add_box(body, (HALL_X0 - thick, -0.20, HALL_BACK - thick), (HALL_X1 + thick, -0.002, wall + 0.05), "boards")

        # Single-sided downward-facing ceiling plates (`ceiling` is in look.ts NO_SHADOW_CAST):
        # 1. Main lobby ceiling at y = WALL_TOP
        # 2. Back hallway ceiling at y = HALL_CEIL (stops behind back wall at wall - thick + 0.02
        #    so it seals the hallway cleanly without casting a black-out shadow onto the back door!)
        cbody = room.body()
        cbody.plate(
            [
                (LEFT_WALL - 0.1, WALL_TOP, fz + 0.1),
                (LEFT_WALL - 0.1, WALL_TOP, SPLAY_P1_Z - 0.05),
                (SPLAY_P0_X - 0.05, WALL_TOP, wall - 0.1),
                (RIGHT_WALL + 0.1, WALL_TOP, wall - 0.1),
                (RIGHT_WALL + 0.1, WALL_TOP, fz + 0.1),
            ],
            "ceiling",
            (0, -1, 0),
        )
        cbody.plate(
            [
                (HALL_X0 - thick, HALL_CEIL, HALL_BACK - thick),
                (HALL_X1 + thick, HALL_CEIL, HALL_BACK - thick),
                (HALL_X1 + thick, HALL_CEIL, wall - thick + 0.02),
                (HALL_X0 - thick, HALL_CEIL, wall - thick + 0.02),
            ],
            "ceiling",
            (0, -1, 0),
        )
        self.ceiling_obj = cbody.finish("ceiling")

        # Faded vertical wallpaper stripes across back wall as clean single-sided forward plates
        # (no back face coplanar with wall -> zero thin-box shadow acne!)
        open_gaps = [
            (STAIRS_X0 - 0.09, STAIRS_X1 + 0.09, STAIRS_TOP + 0.46),
            (-0.78, 0.78, 2.52),
            (HALL_X0 - 0.10, HALL_X1 + 0.10, HALL_TOP + 0.14),
        ]
        sx = SPLAY_P0_X + 0.04
        while sx < RIGHT_WALL - 0.12:
            sw = 0.20
            x_hi = min(sx + sw, RIGHT_WALL - 0.04)
            blocked_top = None
            for gx0, gx1, gy_top in open_gaps:
                if x_hi > gx0 and sx < gx1:
                    blocked_top = gy_top if blocked_top is None else max(blocked_top, gy_top)
            y_lo = blocked_top if blocked_top is not None else SKIRTING_Y + 0.02
            if y_lo < CORNICE_Y - 0.06:
                body.plate(
                    [
                        (sx, y_lo, wall + 0.004),
                        (x_hi, y_lo, wall + 0.004),
                        (x_hi, CORNICE_Y - 0.02, wall + 0.004),
                        (sx, CORNICE_Y - 0.02, wall + 0.004),
                    ],
                    "wall-stripe",
                    (0, 0, 1),
                )
            sx += 0.52

        # Wallpaper stripes on splayed left wall as clean single-sided inward plates
        su = 0.18
        while su < self.splay_len - 0.14:
            su_hi = min(su + 0.20, self.splay_len - 0.04)
            in_sdoor = su_hi > (self.sdoor_u0 - 0.10) and su < (self.sdoor_u1 + 0.10)
            y_lo = 2.78 if in_sdoor else SKIRTING_Y + 0.02
            body.plate(
                [
                    self.splay_pt(su, y_lo, 0.004),
                    self.splay_pt(su_hi, y_lo, 0.004),
                    self.splay_pt(su_hi, CORNICE_Y - 0.02, 0.004),
                    self.splay_pt(su, CORNICE_Y - 0.02, 0.004),
                ],
                "wall-stripe",
                tuple(self.splay_inward),
            )
            su += 0.50

        # Skirting board along back wall (split around openings & fortress door)
        for seg_x0, seg_x1 in (
            (SPLAY_P0_X, STAIRS_X0 - 0.08),
            (STAIRS_X1 + 0.08, -0.78),
            (0.78, HALL_X0 - 0.10),
            (HALL_X1 + 0.10, RIGHT_WALL),
        ):
            if seg_x1 > seg_x0 + 0.01:
                add_box(body, (seg_x0, 0.0, wall), (seg_x1, SKIRTING_Y, wall + 0.055), "skirting")

        # Skirting board along splayed left wall (split around street door)
        self.add_splay_box(body, 0.0, self.sdoor_u0 - 0.09, 0.0, SKIRTING_Y, 0.0, 0.055, "skirting")
        if self.splay_len - (self.sdoor_u1 + 0.09) > 0.01:
            self.add_splay_box(body, self.sdoor_u1 + 0.09, self.splay_len, 0.0, SKIRTING_Y, 0.0, 0.055, "skirting")

        # Ceiling cornice along back wall & splayed left wall
        add_box(body, (SPLAY_P0_X, CORNICE_Y, wall), (RIGHT_WALL, CORNICE_Y + 0.14, wall + 0.14), "cornice")
        add_box(body, (SPLAY_P0_X, CORNICE_Y - 0.05, wall), (RIGHT_WALL, CORNICE_Y + 0.02, wall + 0.07), "cornice-mid")
        self.add_splay_box(body, 0.0, self.splay_len, CORNICE_Y, CORNICE_Y + 0.14, 0.0, 0.14, "cornice")
        self.add_splay_box(body, 0.0, self.splay_len, CORNICE_Y - 0.05, CORNICE_Y + 0.02, 0.0, 0.07, "cornice-mid")

        # Straight left wall (from P1 forward) & right wall (full length): skirting, cornice, stripes
        for wx, inward, z_start in ((LEFT_WALL, 1.0, SPLAY_P1_Z), (RIGHT_WALL, -1.0, wall)):
            x0, x1 = (wx, wx + 0.055) if inward > 0 else (wx - 0.055, wx)
            add_box(body, (x0, 0.0, z_start), (x1, SKIRTING_Y, fz), "skirting")
            cx0, cx1 = (wx, wx + 0.13) if inward > 0 else (wx - 0.13, wx)
            add_box(body, (cx0, CORNICE_Y, z_start), (cx1, CORNICE_Y + 0.14, fz), "cornice")
            sz = z_start + 0.35
            while sz < fz - 0.35:
                px0, px1 = (wx, wx + 0.008) if inward > 0 else (wx - 0.008, wx)
                add_box(body, (px0, SKIRTING_Y + 0.02, sz), (px1, CORNICE_Y - 0.04, sz + 0.22), "wall-stripe")
                sz += 0.56

        # Dress opposite ground-floor wall behind cam_main so reverse.png shows a lived-in lobby
        # (all flats are up the stairs; ground-floor utility doors are METERS and BOILER)
        add_box(body, (LEFT_WALL, 0.0, fz - 0.055), (RIGHT_WALL, SKIRTING_Y, fz), "skirting")
        add_box(body, (LEFT_WALL, CORNICE_Y, fz - 0.12), (RIGHT_WALL, CORNICE_Y + 0.14, fz), "cornice")
        for rx, door_lbl in ((-2.40, "METERS"), (2.10, "BOILER")):
            add_box(body, (rx - 0.52, 0.0, fz - 0.09), (rx + 0.52, 2.30, fz), "door-frame")
            add_box(body, (rx - 0.44, 0.02, fz - 0.11), (rx + 0.44, 2.22, fz - 0.03), "door-paint")
            add_box(body, (rx - 0.34, 1.18, fz - 0.12), (rx + 0.34, 2.02, fz - 0.10), "door-panel")
            add_box(body, (rx - 0.34, 0.22, fz - 0.12), (rx + 0.34, 0.98, fz - 0.10), "door-panel")
            self.room.sign(f"rev-{door_lbl}", door_lbl, "brass", 0.11, (rx, 1.82, fz - 0.13), turn=(0, 180, 0))

    # --- 3. Right-side Back Hallway shell, cased archway, dimmer walls & clutter ---

    def back_hallway_shell(self) -> None:
        wall, body = self.wall, self.body
        wall_thick = 0.24
        thick = 0.22

        # Cased open archway on the lobby back wall (NO door in it!)
        add_box(body, (HALL_X0 - 0.11, 0.0, wall - 0.02), (HALL_X0 + 0.02, HALL_TOP + 0.12, wall + 0.095), "door-frame")
        add_box(body, (HALL_X1 - 0.02, 0.0, wall - 0.02), (HALL_X1 + 0.11, HALL_TOP + 0.12, wall + 0.095), "door-frame")
        add_box(body, (HALL_X0 - 0.14, HALL_TOP - 0.02, wall - 0.02), (HALL_X1 + 0.14, HALL_TOP + 0.14, wall + 0.115), "door-frame")
        # Inner wooden cased jamb liners spanning the thickness of the back wall (sealing archway to hallway)
        add_box(body, (HALL_X0, 0.0, wall - wall_thick - 0.02), (HALL_X0 + 0.025, HALL_TOP, wall), "cornice-mid")
        add_box(body, (HALL_X1 - 0.025, 0.0, wall - wall_thick - 0.02), (HALL_X1, HALL_TOP, wall), "cornice-mid")
        add_box(body, (HALL_X0, HALL_TOP - 0.025, wall - wall_thick - 0.02), (HALL_X1, HALL_TOP, wall), "cornice-mid")

        # Enclosed dimmer side hallway walls in `plaster-dark` (stops strictly behind back wall at
        # z = wall - wall_thick and stops cleanly at z = HALL_BACK -> ZERO coplanar faces / shadow acne!)
        add_box(body, (HALL_X0 - thick, 0.0, HALL_BACK), (HALL_X0, HALL_CEIL, wall - wall_thick), "plaster-dark")
        add_box(body, (HALL_X1, 0.0, HALL_BACK), (HALL_X1 + thick, HALL_CEIL, wall - wall_thick), "plaster-dark")

        # Far end wall at z = HALL_BACK with REAL cut-out opening for the plain back door:
        # One continuous upper header above BACK_DOOR_TOP + clean non-overlapping left/right piers
        # (ZERO vertical seams above the door!)
        add_box(body, (HALL_X0 - thick, BACK_DOOR_TOP, HALL_BACK - thick), (HALL_X1 + thick, HALL_CEIL, HALL_BACK), "plaster-dark")
        add_box(body, (HALL_X0 - thick, 0.0, HALL_BACK - thick), (BACK_DOOR_X0, BACK_DOOR_TOP, HALL_BACK), "plaster-dark")
        add_box(body, (BACK_DOOR_X1, 0.0, HALL_BACK - thick), (HALL_X1 + thick, BACK_DOOR_TOP, HALL_BACK), "plaster-dark")

        # Subtle vertical darker wallpaper stripes inside hallway as single-sided inward plates
        hz = HALL_BACK + 0.30
        while hz < wall - wall_thick - 0.15:
            body.plate(
                [
                    (HALL_X0 + 0.004, SKIRTING_Y + 0.02, hz),
                    (HALL_X0 + 0.004, SKIRTING_Y + 0.02, hz + 0.20),
                    (HALL_X0 + 0.004, HALL_CEIL - 0.12, hz + 0.20),
                    (HALL_X0 + 0.004, HALL_CEIL - 0.12, hz),
                ],
                "iron",
                (1, 0, 0),
            )
            body.plate(
                [
                    (HALL_X1 - 0.004, SKIRTING_Y + 0.02, hz),
                    (HALL_X1 - 0.004, SKIRTING_Y + 0.02, hz + 0.20),
                    (HALL_X1 - 0.004, HALL_CEIL - 0.12, hz + 0.20),
                    (HALL_X1 - 0.004, HALL_CEIL - 0.12, hz),
                ],
                "iron",
                (-1, 0, 0),
            )
            hz += 0.52

        # Hallway skirting & cornice along both side walls and far end wall
        add_box(body, (HALL_X0, 0.0, HALL_BACK), (HALL_X0 + 0.048, SKIRTING_Y, wall - wall_thick), "skirting")
        add_box(body, (HALL_X1 - 0.048, 0.0, HALL_BACK), (HALL_X1, SKIRTING_Y, wall - wall_thick), "skirting")
        add_box(body, (HALL_X0, 0.0, HALL_BACK), (BACK_DOOR_X0 - 0.08, SKIRTING_Y, HALL_BACK + 0.048), "skirting")
        add_box(body, (BACK_DOOR_X1 + 0.08, 0.0, HALL_BACK), (HALL_X1, SKIRTING_Y, HALL_BACK + 0.048), "skirting")

        add_box(body, (HALL_X0, HALL_CEIL - 0.10, HALL_BACK), (HALL_X0 + 0.09, HALL_CEIL, wall - wall_thick), "cornice")
        add_box(body, (HALL_X1 - 0.09, HALL_CEIL - 0.10, HALL_BACK), (HALL_X1, HALL_CEIL, wall - wall_thick), "cornice")
        add_box(body, (HALL_X0, HALL_CEIL - 0.10, HALL_BACK), (HALL_X1, HALL_CEIL, HALL_BACK + 0.09), "cornice")

        # Subtle hallway clutter that never blocks the door or the walk:
        # 1. Exposed copper utility pipe running along the right inner hallway wall + brackets
        pipe_x = HALL_X1 - 0.055
        add_tube(body, [(pipe_x, 2.28, wall - 0.30), (pipe_x, 2.28, HALL_BACK + 0.08)], 0.022, "pipe", sides=7)
        add_tube(body, [(pipe_x, 2.16, wall - 0.30), (pipe_x, 2.16, HALL_BACK + 0.08)], 0.015, "pipe", sides=7)
        add_tube(body, [(pipe_x, 0.14, wall - 0.42), (pipe_x, 2.28, wall - 0.42)], 0.020, "pipe", sides=7)
        for bz in (wall - 0.65, -4.65, -5.40):
            add_box(body, (pipe_x - 0.03, 2.13, bz - 0.02), (HALL_X1, 2.31, bz + 0.02), "iron")
        # Small dark utility junction box high on the right wall
        add_box(body, (HALL_X1 - 0.11, 1.55, -4.55), (HALL_X1, 1.88, -4.30), "iron-mid")
        add_box(body, (HALL_X1 - 0.12, 1.62, -4.49), (HALL_X1 - 0.10, 1.80, -4.36), "iron")

        # 2. Old galvanized janitor mop bucket & leaning mop tucked against the right hallway wall
        # (completely clear of the walkable corridor x <= 3.36 AND clear of the far door sightline!)
        bx, bz = 3.62, -4.35
        add_lathe(body, bx, bz, [(0.0, 0.115), (0.28, 0.155)], "chrome", sides=10, cap_top=False)
        add_lathe(body, bx, bz, [(0.265, 0.158), (0.285, 0.162)], "iron-mid", sides=10, cap_bottom=False, cap_top=False)
        add_tube(body, [(bx, 0.14, bz), (HALL_X1 - 0.06, 1.46, bz - 0.16)], 0.015, "wood-plain", sides=6)

        # Solid airtight dark recess behind the far back door (overlaps far-wall opening edges by
        # 1 cm behind the door frame jambs & reaches HALL_BACK - 0.005 so ZERO pale-blue sky slivers leak!)
        if "doorway" not in self.room.materials:
            self.room.materials["doorway"] = material("doorway", DOORWAY)
        rz_back = HALL_BACK - 1.15
        add_box(body, (BACK_DOOR_X0 - 0.20, -0.14, rz_back - 0.14), (BACK_DOOR_X0 + 0.010, BACK_DOOR_TOP + 0.18, HALL_BACK - 0.004), "doorway")
        add_box(body, (BACK_DOOR_X1 - 0.010, -0.14, rz_back - 0.14), (BACK_DOOR_X1 + 0.20, BACK_DOOR_TOP + 0.18, HALL_BACK - 0.004), "doorway")
        add_box(body, (BACK_DOOR_X0 - 0.20, BACK_DOOR_TOP - 0.010, rz_back - 0.14), (BACK_DOOR_X1 + 0.20, BACK_DOOR_TOP + 0.18, HALL_BACK - 0.004), "doorway")
        add_box(body, (BACK_DOOR_X0 - 0.20, -0.16, rz_back - 0.14), (BACK_DOOR_X1 + 0.20, 0.0, HALL_BACK + 0.015), "doorway")
        add_box(body, (BACK_DOOR_X0 - 0.20, -0.16, rz_back - 0.16), (BACK_DOOR_X1 + 0.20, BACK_DOOR_TOP + 0.18, rz_back), "doorway")

    # --- 4. Brick utility pillar, damp patches, landlord noticeboard & hanging lobby bulbs ---

    def brick_pillar_and_hall_decor(self) -> None:
        wall, body = self.wall, self.body

        # Damp plaster stains placed cleanly on solid back-wall areas
        add_damp_patch(body, -2.18, 3.30, 0.56, 0.70, wall)
        add_damp_patch(body, 4.06, 3.22, 0.62, 0.78, wall)

        nb_x = COMPLAINTS_X
        # Old hallway cast-iron radiator below noticeboard
        for rx in range(7):
            fx = nb_x - 0.36 + rx * 0.12
            add_box(body, (fx - 0.025, 0.16, wall + 0.08), (fx + 0.025, 0.84, wall + 0.22), "iron-mid")
        add_box(body, (nb_x - 0.40, 0.24, wall + 0.12), (nb_x + 0.40, 0.29, wall + 0.18), "iron")
        add_box(body, (nb_x - 0.40, 0.72, wall + 0.12), (nb_x + 0.40, 0.77, wall + 0.18), "iron")

        # BRICK UTILITY PILLAR (unchanged: x = 1.28 .. 1.96, z = wall .. wall + 0.62)
        px0, px1 = 1.28, 1.96
        pz0, pz1 = wall, wall + 0.62
        add_box(body, (px0, 0.0, pz0), (px1, WALL_TOP, pz1), "mortar")
        brick_h = 0.14
        row = 0
        y = 0.02
        while y + brick_h <= CORNICE_Y + 0.12:
            col_tone = "brick" if row % 2 == 0 else "brick-shade"
            alt_tone = "brick-shade" if row % 2 == 0 else "brick"
            if row % 2 == 0:
                add_box(body, (px0 + 0.015, y, pz1 - 0.005), (px0 + 0.33, y + brick_h - 0.016, pz1 + 0.014), col_tone)
                add_box(body, (px0 + 0.35, y, pz1 - 0.005), (px1 - 0.015, y + brick_h - 0.016, pz1 + 0.014), alt_tone)
            else:
                add_box(body, (px0 + 0.015, y, pz1 - 0.005), (px0 + 0.18, y + brick_h - 0.016, pz1 + 0.014), alt_tone)
                add_box(body, (px0 + 0.20, y, pz1 - 0.005), (px0 + 0.50, y + brick_h - 0.016, pz1 + 0.014), col_tone)
                add_box(body, (px0 + 0.52, y, pz1 - 0.005), (px1 - 0.015, y + brick_h - 0.016, pz1 + 0.014), alt_tone)
            add_box(body, (px0 - 0.012, y, pz0 + 0.04), (px0 + 0.004, y + brick_h - 0.016, pz1 - 0.02), col_tone)
            add_box(body, (px1 - 0.004, y, pz0 + 0.04), (px1 + 0.012, y + brick_h - 0.016, pz1 - 0.02), alt_tone)
            y += brick_h
            row += 1
        add_box(body, (px0 - 0.03, 0.0, pz0), (px1 + 0.03, 0.16, pz1 + 0.04), "plaster-dark")
        add_box(body, (px0 - 0.03, CORNICE_Y - 0.04, pz0), (px1 + 0.03, CORNICE_Y + 0.14, pz1 + 0.05), "cornice")
        for pipe_x in (px0 + 0.11, px0 + 0.19):
            add_tube(body, [(pipe_x, 0.14, pz1 + 0.045), (pipe_x, CORNICE_Y, pz1 + 0.045)], 0.020, "pipe", sides=7)
        add_box(body, (px0 + 0.28, 1.38, pz1 + 0.01), (px1 - 0.08, 1.76, pz1 + 0.12), "iron-mid")
        add_box(body, (px0 + 0.34, 1.46, pz1 + 0.115), (px1 - 0.14, 1.66, pz1 + 0.135), "paper")
        add_box(body, (px0 + 0.38, 1.52, pz1 + 0.132), (px1 - 0.18, 1.58, pz1 + 0.142), "ink")

        # WARM HANGING LOBBY BULBS
        for bx, bz in ((-1.75, -1.85), (2.45, -1.85)):
            add_tube(body, [(bx, WALL_TOP, bz), (bx, 3.10, bz)], 0.010, "cord", sides=6)
            add_lathe(body, bx, bz, [(3.06, 0.038), (3.12, 0.024)], "brass", sides=8)
            add_lathe(body, bx, bz, [(3.00, 0.16), (3.08, 0.042)], "iron-mid", sides=10, cap_bottom=False)
            add_lathe(body, bx, bz, [(2.88, 0.022), (2.94, 0.062), (3.02, 0.048), (3.06, 0.026)], "bulb", sides=10)

    # --- The wall of complaints (`hit_complaints`, `hit_complaints-verse`) ---

    def complaints(self) -> None:
        """The tenants' notes on the landlord's cork board, between the stairs and the security
        door: `hit_complaints` as they were left, `hit_complaints-verse` once Paws has pinned the
        three that make a verse under each other. The game draws the one whose hotspot is there."""
        wall = self.wall
        x0, x1, y0, y1 = COMPLAINTS_X - 0.55, COMPLAINTS_X + 0.55, 1.20, 2.30
        for name, notes in (("complaints", COMPLAINTS), ("complaints-verse", COMPLAINTS_VERSE)):
            board = self.room.body()
            add_box(board, (x0, y0, wall + 0.01), (x1, y1, wall + 0.048), "door-frame")
            add_box(board, (x0 + 0.05, y0 + 0.05, wall + 0.042), (x1 - 0.05, y1 - 0.05, wall + 0.056), "cork")
            signs = []
            for i, (label, paper, pin, dx, dy, tilt) in enumerate(notes):
                cx, cy = COMPLAINTS_X + dx, dy
                z = wall + 0.058 + i * 0.003
                w, h = 0.135, 0.150
                pivot = (cx, cy, z)
                add_box(board, (cx - w, cy - h, z), (cx + w, cy + h, z + 0.004), paper, rot_z_deg=tilt, pivot=pivot)
                # Two or three lines of somebody's handwriting, pressed hard.
                for k, run in enumerate((0.86, 0.94, 0.52)):
                    ly = cy - 0.012 - k * 0.042
                    add_box(
                        board,
                        (cx - w + 0.026, ly - 0.006, z + 0.004),
                        (cx - w + 0.026 + (2 * w - 0.052) * run, ly + 0.006, z + 0.006),
                        "ink",
                        rot_z_deg=tilt,
                        pivot=pivot,
                    )
                add_box(board, (cx - 0.014, cy + h - 0.034, z + 0.004), (cx + 0.014, cy + h - 0.008, z + 0.018), pin)
                signs.append(
                    self.room.sign(
                        f"{name}-{i}",
                        label,
                        "ink",
                        0.062,
                        (cx - 0.012 * math.sin(math.radians(tilt)), cy + 0.062, z + 0.007),
                        turn=(0, 0, tilt),
                    )
                )
            self.room.hotspot(name, board.finish(name), *signs, strict=False)

    # --- 5. Splayed-wall Street Exit Door (`hit_street-door`, `leaf_street-door`, `spawn_street-door`) ---

    def street_door(self) -> None:
        if "doorway" not in self.room.materials:
            self.room.materials["doorway"] = material("doorway", DOORWAY)

        u0, u1 = self.sdoor_u0, self.sdoor_u1
        um = 0.5 * (u0 + u1)
        ly1 = self.sdoor_top

        # Fixed frame, EXIT transom box, and closed dark exterior recess behind the opening
        frame = self.room.body()
        self.add_splay_box(frame, u0 - 0.10, u0 + 0.02, 0.0, 2.34, -0.02, 0.10, "door-frame")
        self.add_splay_box(frame, u1 - 0.02, u1 + 0.10, 0.0, 2.34, -0.02, 0.10, "door-frame")
        self.add_splay_box(frame, u0 - 0.12, u1 + 0.12, 2.24, 2.40, -0.02, 0.12, "door-frame")

        # Glowing green EXIT light box mounted above the street door lintel
        self.add_splay_box(frame, um - 0.28, um + 0.28, 2.46, 2.74, 0.0, 0.11, "iron")
        self.add_splay_box(frame, um - 0.24, um + 0.24, 2.50, 2.70, 0.10, 0.125, "exit-glow")
        sign_exit = self.room.sign(
            "street-exit-txt",
            "EXIT",
            "ink",
            0.13,
            self.splay_pt(um, 2.60, 0.134),
            turn=(0.0, self.splay_yaw_deg, 0.0),
            spacing=1.18,
        )

        # Styled dusk-street vestibule behind the splayed street exit door
        out = Vector(self.splay_away)
        out.y = 0.0
        out.normalize()
        across = Vector((-out.z, 0.0, out.x))
        p_a = Vector(self.splay_pt(u0 + 0.02, 0.0, 0.0))
        p_b = Vector(self.splay_pt(u1 - 0.02, 0.0, 0.0))
        va, vb = sorted((p_a.dot(across), p_b.dot(across)))
        self.room._build_vestibule("street-door", va, vb, 0.0, ly1, p_a.dot(out), across, out, "street")

        frame_obj = frame.finish("street-door")

        # Hinged door leaf built in its own local frame:
        # Origin on left hinge edge (u = u0 + 0.02, y = 0, d = 0.0), +X along door towards u1,
        # +Y up, +Z into room -> +90 deg about +Y swings leaf cleanly into `away` (-Z local)!
        # Uses lighter existing slate-blue (`steel-rivet` leaf + `street-paint` panels) so the
        # shaded splayed-wall door reads cleanly instead of turning nearly black in-game.
        leaf_w = (u1 - 0.02) - (u0 + 0.02)
        leaf_mx = 0.5 * leaf_w
        leaf_body = self.room.body()
        z_leaf = 0.050
        add_box(leaf_body, (-0.005, 0.0, 0.0), (leaf_w + 0.005, ly1 + 0.005, z_leaf), "steel-rivet")
        # Frosted upper glass window panes + lower recessed panel
        add_box(leaf_body, (0.10, 1.32, z_leaf - 0.002), (leaf_w - 0.10, 2.04, z_leaf + 0.015), "street-paint")
        add_box(leaf_body, (0.14, 1.36, z_leaf + 0.012), (leaf_w - 0.14, 2.00, z_leaf + 0.022), "window-glow")
        add_box(leaf_body, (0.10, 0.20, z_leaf - 0.002), (leaf_w - 0.10, 0.90, z_leaf + 0.016), "street-paint")
        # Chrome push-bar across waist of exit door
        add_box(leaf_body, (0.08, 1.00, z_leaf + 0.010), (leaf_w - 0.08, 1.08, z_leaf + 0.060), "chrome")
        # Door stencil plate reading `GUTTER LANE` (swings with leaf)
        add_box(leaf_body, (leaf_mx - 0.32, 1.12, z_leaf + 0.005), (leaf_mx + 0.32, 1.27, z_leaf + 0.018), "paper")
        leaf_obj = leaf_body.finish("leaf_street-door")

        hinge_world = self.splay_pt(u0 + 0.02, 0.0, 0.0)
        leaf_rot = (GLTF_TO_BLENDER @ Matrix.Rotation(self.splay_yaw_rad, 3, "Y") @ GLTF_TO_BLENDER.inverted()).to_4x4()
        leaf_frame = Matrix.Translation(blender(hinge_world)) @ leaf_rot

        sign_lane = self.room.sign(
            "street-lane-txt",
            "GUTTER LANE",
            "ink",
            0.085,
            self.splay_pt(um, 1.195, z_leaf + 0.024),
            turn=(0.0, self.splay_yaw_deg, 0.0),
            spacing=1.06,
        )

        self.room.hotspot("street-door", frame_obj, sign_exit, strict=False)
        leaf_obj.parent = frame_obj
        leaf_obj.matrix_world = frame_obj.matrix_world @ leaf_frame

        sign_world = sign_lane.matrix_world.copy()
        sign_lane.parent = leaf_obj
        sign_lane.matrix_world = sign_world

        self.room.leaves.append(leaf_obj)
        door_centre = self.splay_pt(um, 0.0, 0.0)
        self.room.spawn("street-door", door_centre, tuple(self.splay_away))

    # --- 6. Staircase up to FLATS 1-6 (`hit_paws-door`, hidden `leaf_paws-door`, `spawn_paws-door`, `floor_stairs`) ---

    def paws_stairs(self) -> None:
        if "doorway" not in self.room.materials:
            self.room.materials["doorway"] = material("doorway", DOORWAY)

        wall = self.wall
        x0, x1 = STAIRS_X0, STAIRS_X1
        cx = 0.5 * (x0 + x1)  # -3.12
        top = STAIRS_TOP
        n_steps = STAIRS_STEPS
        riser = STAIRS_RISER
        going = STAIRS_GOING
        z_first = wall - 0.02
        z_land_front = z_first - n_steps * going  # ~ -5.957
        z_land_back = z_land_front - 0.90         # ~ -6.857
        land_y = n_steps * riser                  # 1.80
        turn_x_end = -1.35                        # dark right-turn alcove behind back wall
        shaft_ceil = 3.62
        thick = 0.22

        stairs = self.room.body()

        # 1. Cased wooden opening on the lobby back wall (NO door leaf!)
        wall_thick = 0.24
        add_box(stairs, (x0 - 0.10, 0.0, wall - 0.02), (x0 + 0.02, top + 0.11, wall + 0.09), "door-frame")
        add_box(stairs, (x1 - 0.02, 0.0, wall - 0.02), (x1 + 0.10, top + 0.11, wall + 0.09), "door-frame")
        add_box(stairs, (x0 - 0.13, top - 0.02, wall - 0.02), (x1 + 0.13, top + 0.13, wall + 0.11), "door-frame")
        # Inner wooden cased reveal spanning back wall thickness (strictly inside opening -> zero coplanar wall faces!)
        add_box(stairs, (x0, 0.0, wall - wall_thick - 0.02), (x0 + 0.02, top, wall), "cornice-mid")
        add_box(stairs, (x1 - 0.02, 0.0, wall - wall_thick - 0.02), (x1, top, wall), "cornice-mid")
        add_box(stairs, (x0, top - 0.02, wall - wall_thick - 0.02), (x1, top, wall), "cornice-mid")

        # 2. Enclosed stairwell shaft walls & ceiling cap (stops strictly behind back wall at
        #    z = wall - wall_thick so ZERO coplanar faces overlap the lobby back wall -> zero shadow acne!)
        # Left stairwell wall (full length from behind lobby wall to landing back)
        add_box(stairs, (x0 - thick, 0.0, z_land_back - thick), (x0, shaft_ceil + thick, wall - wall_thick), "damp-ring")
        # Right stairwell wall (runs along flight up to landing front, then opens into dark right turn!)
        add_box(stairs, (x1, 0.0, z_land_front), (x1 + thick, shaft_ceil + thick, wall - wall_thick), "damp-ring")
        # Back wall of stairwell & upper landing
        add_box(stairs, (x0 - thick, 0.0, z_land_back - thick), (turn_x_end + thick, shaft_ceil + thick, z_land_back), "plaster-dark")
        # Stairwell ceiling cap (solid slab covering flight + right-turn alcove, stopping behind back wall)
        add_box(stairs, (x0 - thick, shaft_ceil, z_land_back - thick), (x1 + thick, shaft_ceil + thick, wall - wall_thick), "plaster-dark")
        add_box(stairs, (x1 - 0.05, shaft_ceil, z_land_back - thick), (turn_x_end + thick, shaft_ceil + thick, z_land_front + thick), "plaster-dark")
        # Dark right-turn upper alcove enclosure (front wall, far right wall, underside under landing)
        add_box(stairs, (x1, land_y - 0.15, z_land_front - 0.04), (turn_x_end + thick, shaft_ceil + thick, z_land_front + thick), "doorway")
        add_box(stairs, (turn_x_end, land_y - 0.15, z_land_back - thick), (turn_x_end + thick, shaft_ceil + thick, z_land_front + thick), "doorway")
        add_box(stairs, (x0 - thick, land_y - 0.22, z_land_back - thick), (turn_x_end + thick, land_y, z_land_front + 0.05), "doorway")
        # Solid underside backing under the flight so no ray ever passes under the steps
        add_box(stairs, (x0 - thick, -0.20, z_land_back - thick), (x1 + thick, 0.0, wall + 0.04), "plaster-dark")
        # Dark upper-turn opening backdrop so the top landing fades into dim shadow
        add_box(stairs, (x1 - 0.02, land_y, z_land_back + 0.02), (x1 + 0.06, shaft_ceil, z_land_front), "doorway")

        # Sloped lower dado wainscoting & moulded dado rail along the visible left inner stairwell wall
        bm_s = stairs.bm
        dado_pts_0 = [(x0, 0.0, z_land_front), (x0, 0.0, wall - 0.02), (x0, 0.96, wall - 0.02), (x0, land_y + 0.94, z_land_front)]
        dado_pts_1 = [(x0 + 0.016, y, z) for _, y, z in dado_pts_0]
        v0 = [bm_s.verts.new(blender(p)) for p in dado_pts_0]
        v1 = [bm_s.verts.new(blender(p)) for p in dado_pts_1]
        dado_faces = [bm_s.faces.new(v1), bm_s.faces.new(list(reversed(v0)))]
        for k in range(4):
            j = (k + 1) % 4
            dado_faces.append(bm_s.faces.new((v0[k], v0[j], v1[j], v1[k])))
        _paint(stairs, dado_faces, "plaster-dark", smooth=False)
        add_tube(
            stairs,
            [(x0 + 0.022, 0.96, wall - 0.04), (x0 + 0.022, land_y + 0.94, z_land_front + 0.02)],
            0.024,
            "cornice-mid",
            sides=6,
        )
        # Subtle vertical wallpaper stripes on upper left stairwell wall above the dado
        sz_st = z_land_front + 0.25
        while sz_st < wall - 0.35:
            frac_s = (wall - 0.02 - sz_st) / (wall - 0.02 - z_land_front)
            y_dado_s = 0.98 + frac_s * (land_y + 0.94 - 0.96)
            add_box(stairs, (x0, y_dado_s + 0.04, sz_st), (x0 + 0.008, shaft_ceil - 0.04, sz_st + 0.20), "wall-stripe")
            sz_st += 0.50
        add_box(stairs, (x0, land_y, z_land_back), (x0 + 0.035, land_y + 0.14, z_land_front), "skirting")
        add_box(stairs, (x0, land_y, z_land_back), (x1, land_y + 0.14, z_land_back + 0.035), "skirting")

        # 3. Ten distinct human-scale steps: dark risers, wooden treads, lighter overhanging nosings,
        #    worn maroon stair runner with tan borders & brass stair rods!
        runner_half = 0.30
        floor_plates: list[tuple[float, float, float]] = []
        for i in range(n_steps):
            sy_bot = i * riser
            sy_top = (i + 1) * riser
            sz_front = z_first - i * going
            sz_back = sz_front - going
            # Riser
            add_box(stairs, (x0, sy_bot, sz_back - 0.02), (x1, sy_top - 0.036, sz_front), "skirting")
            # Tread plank
            add_box(stairs, (x0, sy_top - 0.036, sz_back - 0.02), (x1, sy_top, sz_front + 0.022), "wood-panel")
            # Lighter overhanging front nosing so every step reads crisply at a glance
            add_box(stairs, (x0, sy_top - 0.032, sz_front + 0.002), (x1, sy_top + 0.004, sz_front + 0.032), "wood-trim")
            # Worn maroon stair runner over riser & tread + tan border strips
            rx0, rx1 = cx - runner_half, cx + runner_half
            # Runner vertical drop on riser
            add_box(stairs, (rx0, sy_bot + 0.004, sz_front - 0.002), (rx1, sy_top - 0.010, sz_front + 0.010), "runner-base")
            add_box(stairs, (rx0 + 0.02, sy_bot + 0.004, sz_front + 0.004), (rx0 + 0.06, sy_top - 0.010, sz_front + 0.013), "runner-border")
            add_box(stairs, (rx1 - 0.06, sy_bot + 0.004, sz_front + 0.004), (rx1 - 0.02, sy_top - 0.010, sz_front + 0.013), "runner-border")
            # Runner flat strip on tread (leaving the lighter wooden nosing gleaming in front!)
            add_box(stairs, (rx0, sy_top, sz_back - 0.005), (rx1, sy_top + 0.009, sz_front + 0.010), "runner-base")
            add_box(stairs, (rx0 + 0.02, sy_top + 0.004, sz_back - 0.005), (rx0 + 0.06, sy_top + 0.011, sz_front + 0.010), "runner-border")
            add_box(stairs, (rx1 - 0.06, sy_top + 0.004, sz_back - 0.005), (rx1 - 0.02, sy_top + 0.011, sz_front + 0.010), "runner-border")
            # Brass stair rod tucked in the riser-tread crease
            add_tube(
                stairs,
                [(rx0 - 0.03, sy_top + 0.012, sz_back + 0.012), (rx1 + 0.03, sy_top + 0.012, sz_back + 0.012)],
                0.007,
                "brass",
                sides=6,
            )
            floor_plates.append((sy_top, sz_back, sz_front + 0.020))

        # Top landing floor & runner turning right into darkness
        add_box(stairs, (x0, land_y - 0.04, z_land_back), (x1 + 0.35, land_y, z_land_front + 0.01), "wood-panel")
        add_box(stairs, (cx - runner_half, land_y, z_land_back + 0.14), (cx + runner_half, land_y + 0.009, z_land_front + 0.01), "runner-base")
        add_box(stairs, (cx, land_y, z_land_back + 0.16), (x1 + 0.30, land_y + 0.009, z_land_front - 0.14), "runner-base")
        floor_plates.append((land_y, z_land_back, z_land_front))

        # 4. Wooden Banister along the VISIBLE left side of the flight (x = x0 + 0.10):
        #    Newel post at the foot, stepped cap + brass finial, balusters on every tread,
        #    sloping handrail up to upper newel post on the landing!
        bx_l = x0 + 0.11
        z_newel = wall + 0.09
        # Foot newel post
        add_box(stairs, (bx_l - 0.055, 0.0, z_newel - 0.055), (bx_l + 0.055, 0.14, z_newel + 0.055), "door-frame")
        add_box(stairs, (bx_l - 0.044, 0.14, z_newel - 0.044), (bx_l + 0.044, 0.94, z_newel + 0.044), "wood-plain")
        add_box(stairs, (bx_l - 0.058, 0.93, z_newel - 0.058), (bx_l + 0.058, 0.99, z_newel + 0.058), "wood-trim")
        add_lathe(stairs, bx_l, z_newel, [(0.99, 0.024), (1.03, 0.040), (1.07, 0.020), (1.09, 0.006)], "brass", sides=8)

        # Sloping closed stringer kerb under the left balusters
        add_tube(
            stairs,
            [(bx_l, 0.08, z_newel), (bx_l, land_y + 0.04, z_land_front)],
            0.036,
            "door-frame",
            sides=4,
        )

        # Vertical balusters rising from each step up to the sloping handrail
        hr_y0, hr_z0 = 0.91, z_newel - 0.02
        hr_y1, hr_z1 = land_y + 0.86, z_land_front + 0.04
        for i in range(n_steps):
            tz = z_first - (i + 0.5) * going
            frac = (tz - hr_z0) / (hr_z1 - hr_z0)
            hy = hr_y0 + frac * (hr_y1 - hr_y0)
            ty = (i + 1) * riser
            add_box(stairs, (bx_l - 0.016, ty, tz - 0.016), (bx_l + 0.016, hy, tz + 0.016), "wood-trim")

        # Upper newel post at the top of the flight + horizontal upper-landing guard rail turning right
        add_box(stairs, (bx_l - 0.042, land_y, z_land_front - 0.042), (bx_l + 0.042, hr_y1 + 0.05, z_land_front + 0.042), "wood-plain")
        add_box(stairs, (bx_l - 0.052, hr_y1 + 0.04, z_land_front - 0.052), (bx_l + 0.052, hr_y1 + 0.09, z_land_front + 0.052), "wood-trim")
        # Horizontal landing rail running back along left wall & turning across the rear landing wall
        add_tube(
            stairs,
            [(bx_l, hr_y1, z_land_front), (bx_l, hr_y1, z_land_back + 0.10), (x1 + 0.15, hr_y1, z_land_back + 0.10)],
            0.028,
            "wood-trim",
            sides=6,
        )
        for lx_b in (bx_l + 0.25, bx_l + 0.55, bx_l + 0.85):
            add_box(stairs, (lx_b - 0.015, land_y, z_land_back + 0.085), (lx_b + 0.015, hr_y1, z_land_back + 0.115), "wood-trim")

        # Continuous moulded wooden handrail climbing smoothly from foot newel to top newel
        add_tube(
            stairs,
            [(bx_l, hr_y0, hr_z0), (bx_l, hr_y1, hr_z1)],
            0.030,
            "wood-trim",
            sides=6,
        )

        # Matching right-side foot newel & wall handrail up the right inner wall
        bx_r = x1 - 0.09
        add_box(stairs, (bx_r - 0.048, 0.0, z_newel - 0.048), (bx_r + 0.048, 0.14, z_newel + 0.048), "door-frame")
        add_box(stairs, (bx_r - 0.038, 0.14, z_newel - 0.038), (bx_r + 0.038, 0.90, z_newel + 0.038), "wood-plain")
        add_box(stairs, (bx_r - 0.050, 0.89, z_newel - 0.050), (bx_r + 0.050, 0.95, z_newel + 0.050), "wood-trim")
        add_lathe(stairs, bx_r, z_newel, [(0.95, 0.020), (0.99, 0.034), (1.03, 0.014)], "brass", sides=8)
        add_tube(
            stairs,
            [(bx_r, 0.88, z_newel - 0.02), (bx_r, hr_y1 - 0.02, hr_z1)],
            0.026,
            "wood-trim",
            sides=6,
        )

        # 5. Large brass `FLATS 1-6` plate centred directly above the stairs lintel, clearly readable at 1280x640
        pl_x = cx
        pl_y = top + 0.28  # 3.00 m, right above the lintel (top + 0.13 = 2.85) and clear of cornice (3.55)
        add_box(stairs, (pl_x - 0.50, pl_y - 0.14, wall + 0.010), (pl_x + 0.50, pl_y + 0.14, wall + 0.044), "door-frame")
        add_box(stairs, (pl_x - 0.45, pl_y - 0.105, wall + 0.040), (pl_x + 0.45, pl_y + 0.105, wall + 0.058), "brass-bright")
        for rdx in (-0.40, 0.40):
            for rdy in (-0.072, 0.072):
                add_box(stairs, (pl_x + rdx - 0.011, pl_y + rdy - 0.011, wall + 0.056), (pl_x + rdx + 0.011, pl_y + rdy + 0.011, wall + 0.066), "iron")
        sign_flats = self.room.sign("stairs-flats-1", "FLATS 1-6", "ink", 0.125, (pl_x, pl_y, wall + 0.064), spacing=1.12)

        stairs_obj = stairs.finish("paws-door")

        # Pick-only proxy quad across the stairwell opening so clicking between balusters always picks hit_paws-door
        proxy_body = self.room.body()
        proxy_body.plate(
            [
                (x0, 0.0, wall + 0.02),
                (x1, 0.0, wall + 0.02),
                (x1, top, wall + 0.02),
                (x0, top, wall + 0.02),
            ],
            "ink",
            (0, 0, 1),
        )
        proxy_obj = proxy_body.finish("proxy_paws-door")

        # Hidden `leaf_paws-door` child under `hit_paws-door`: small plain dark panel tucked inside
        # the dark right-turn upper alcove (100% occluded from cam_main & reverse.png even when swung +90 deg)
        hidden_leaf = self.room.body()
        add_box(hidden_leaf, (0.0, 0.0, 0.0), (0.26, 0.42, 0.025), "doorway")
        leaf_obj = hidden_leaf.finish("leaf_paws-door")
        leaf_obj.location = blender((-1.95, land_y + 0.08, z_land_front - 0.45))

        self.room.hotspot("paws-door", stairs_obj, sign_flats, proxy_obj, leaf_obj, strict=False)
        self.room.leaves.append(leaf_obj)

        # `spawn_paws-door` placed ON the 3rd tread (index 2), centred on the flight, at that tread's top height
        # so Paws visibly climbs the first steps on exit and descends them on arrival!
        tread3_y = 3 * riser  # 0.54 m
        tread3_z = z_first - 2 * going - 0.5 * going  # ~ -4.157 m
        spawn = bpy.data.objects.new("spawn_paws-door", None)
        bpy.context.scene.collection.objects.link(spawn)
        spawn.location = blender((cx, tread3_y, tread3_z))

        # Raised floor `floor_stairs` just under each tread's top surface (ARCHITECTURE.md §8)
        under = 0.003
        level = self.room.body()
        for height, z_b, z_f in floor_plates:
            y_p = height - under
            level.plate([(x0, y_p, z_b), (x1, y_p, z_b), (x1, y_p, z_f), (x0, y_p, z_f)], "wood-panel", UP)
        level.finish("floor_stairs")

    # --- 7. Center THE COMEDIC FORTRESS DOOR (`hit_security-front`, unchanged) ---

    def security_fortress_door(self) -> None:
        """Heavy dark steel vault door at x = 0.0 draped with crisscrossed iron chains,
        4 chunky padlocks, glowing red numeric keypad, biometric palm-scanner box, red
        security laser bars, and loud yellow-and-black `SECURITY ROOM — KEEP OUT` sign."""
        wall = self.wall
        fd = self.room.body()
        x0, x1 = -0.62, 0.62
        z = wall + 0.01

        add_box(fd, (x0 - 0.16, 0.0, z - 0.02), (x0 + 0.02, 2.46, z + 0.18), "steel-dark")
        add_box(fd, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.16, 2.46, z + 0.18), "steel-dark")
        add_box(fd, (x0 - 0.20, 2.34, z - 0.02), (x1 + 0.20, 2.52, z + 0.20), "steel-dark")
        for side_x in (x0 - 0.13, x1 + 0.02):
            for k in range(8):
                sy = 0.14 + k * 0.28
                add_box(fd, (side_x, sy, z + 0.175), (side_x + 0.11, sy + 0.13, z + 0.192), "hazard-yellow")

        z_face = z + 0.12
        add_box(fd, (x0 + 0.01, 0.01, z), (x1 - 0.01, 2.35, z_face), "steel")
        for ry in (0.30, 1.15, 2.02):
            add_box(fd, (x0 + 0.03, ry - 0.055, z_face), (x1 - 0.03, ry + 0.055, z_face + 0.035), "steel-dark")
            for rx in (-0.50, -0.25, 0.0, 0.25, 0.50):
                add_box(fd, (rx - 0.018, ry - 0.018, z_face + 0.032), (rx + 0.018, ry + 0.018, z_face + 0.052), "steel-rivet")
        wx, wy = 0.30, 1.15
        add_lathe(fd, wx, z_face + 0.06, [(wy - 0.03, 0.045), (wy + 0.03, 0.045)], "iron", sides=8)
        for ang_deg in (0, 60, 120):
            add_box(
                fd,
                (wx - 0.14, wy - 0.016, z_face + 0.065),
                (wx + 0.14, wy + 0.016, z_face + 0.092),
                "iron-mid",
                rot_z_deg=ang_deg,
                pivot=(wx, wy, z_face + 0.078),
            )

        z_ch = z_face + 0.068
        add_chain(fd, (x0 - 0.10, 2.15, z_ch), (x1 + 0.10, 0.35, z_ch), sag=0.14, links=14)
        add_chain(fd, (x0 - 0.10, 0.40, z_ch + 0.025), (x1 + 0.10, 2.12, z_ch + 0.025), sag=0.14, links=14)
        add_chain(fd, (x0 - 0.10, 1.32, z_ch + 0.045), (x1 + 0.10, 1.28, z_ch + 0.045), sag=0.10, links=11)

        add_padlock(fd, -0.02, 1.16, z_ch + 0.070, tilt_deg=-5.0, scale=1.18)
        add_padlock(fd, -0.44, 1.24, z_ch + 0.065, tilt_deg=8.0, scale=1.00)
        add_padlock(fd, 0.44, 1.22, z_ch + 0.065, tilt_deg=-7.0, scale=1.00)
        add_padlock(fd, 0.04, 0.62, z_ch + 0.060, tilt_deg=4.0, scale=1.05)

        kx, ky = 0.92, 1.32
        add_box(fd, (kx - 0.11, ky - 0.16, wall + 0.01), (kx + 0.11, ky + 0.16, wall + 0.095), "steel-dark")
        add_box(fd, (kx - 0.08, ky + 0.08, wall + 0.090), (kx + 0.08, ky + 0.13, wall + 0.106), "neon")
        for r in range(4):
            for c in range(3):
                bx = kx - 0.062 + c * 0.048
                by = ky - 0.120 + r * 0.048
                add_box(fd, (bx, by, wall + 0.092), (bx + 0.028, by + 0.028, wall + 0.108), "neon" if (r == 3 and c == 2) else "chrome")
        add_tube(fd, [(kx, ky + 0.16, wall + 0.045), (kx, 2.38, wall + 0.045), (x1, 2.38, wall + 0.045)], 0.014, "iron", sides=6)

        px, py = -0.92, 1.32
        add_box(fd, (px - 0.12, py - 0.18, wall + 0.01), (px + 0.12, py + 0.18, wall + 0.10), "steel-dark")
        add_box(fd, (px - 0.09, py - 0.12, wall + 0.096), (px + 0.09, py + 0.12, wall + 0.112), "screen-glow")
        add_box(fd, (px - 0.042, py - 0.075, wall + 0.110), (px + 0.042, py + 0.005, wall + 0.118), "steel-dark")
        for fi, fx in enumerate((-0.036, -0.012, 0.012, 0.036)):
            fh = 0.065 if fi in (1, 2) else 0.052
            add_box(fd, (px + fx - 0.008, py + 0.005, wall + 0.110), (px + fx + 0.008, py + 0.005 + fh, wall + 0.118), "steel-dark")
        add_box(fd, (px - 0.07, py + 0.135, wall + 0.098), (px - 0.03, py + 0.160, wall + 0.112), "neon")
        add_tube(fd, [(px, py + 0.18, wall + 0.045), (px, 2.38, wall + 0.045), (x0, 2.38, wall + 0.045)], 0.014, "iron", sides=6)

        for ly0, ly1 in ((0.95, 0.95), (1.72, 1.48)):
            add_box(fd, (x0 - 0.14, ly0 - 0.035, z + 0.16), (x0 - 0.02, ly0 + 0.035, z + 0.25), "iron")
            add_box(fd, (x1 + 0.02, ly1 - 0.035, z + 0.16), (x1 + 0.14, ly1 + 0.035, z + 0.25), "iron")
            add_tube(fd, [(x0 - 0.03, ly0, z + 0.22), (x1 + 0.03, ly1, z + 0.22)], 0.011, "neon", sides=6)

        add_box(fd, (-0.98, 2.58, wall + 0.02), (0.98, 3.16, wall + 0.08), "ink")
        add_box(fd, (-0.93, 2.63, wall + 0.072), (0.93, 3.11, wall + 0.098), "hazard-yellow")
        add_box(fd, (-0.91, 3.04, wall + 0.096), (0.91, 3.08, wall + 0.104), "ink")
        add_box(fd, (-0.91, 2.66, wall + 0.096), (0.91, 2.70, wall + 0.104), "ink")
        sign_sec1 = self.room.sign("sec-front-1", "SECURITY ROOM", "ink", 0.165, (0.0, 2.93, wall + 0.108), spacing=1.12)
        sign_sec2 = self.room.sign("sec-front-2", "KEEP OUT", "poster-red", 0.135, (0.0, 2.76, wall + 0.108), spacing=1.16)

        self.room.hotspot("security-front", fd.finish("security-front"), sign_sec1, sign_sec2, strict=False)

    # --- 8. Plain Unmarked Wooden Back Door at end of hallway (`hit_security-back`) ---

    def security_back_door(self) -> None:
        """At the far end of the dim right-side hallway (z = HALL_BACK): the same totally
        plain, ordinary wooden door with a simple shiny brass lever handle (NO sign of any kind)."""
        door = self.room.body()
        x0, x1 = BACK_DOOR_X0, BACK_DOOR_X1
        ly1 = BACK_DOOR_TOP
        z = HALL_BACK + 0.01

        # Plain modest wooden frame overlapping far-wall opening cleanly (zero hairline leaks!)
        add_box(door, (x0 - 0.08, 0.0, z - 0.03), (x0 + 0.025, ly1 + 0.10, z + 0.085), "door-frame")
        add_box(door, (x1 - 0.025, 0.0, z - 0.03), (x1 + 0.08, ly1 + 0.10, z + 0.085), "door-frame")
        add_box(door, (x0 - 0.10, ly1 - 0.005, z - 0.03), (x1 + 0.10, ly1 + 0.13, z + 0.095), "door-frame")

        # Totally plain ordinary wooden door leaf (`wood-trim` warm lighter wood base so it reads
        # unmistakably as a plain wooden door in the dimmer hallway, with `wood-plain` & `wood-panel` insets)
        lx0, lx1 = x0 + 0.015, x1 - 0.015
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.0, z - 0.005), (lx1, ly1 + 0.005, z_leaf), "wood-trim")
        # Two simple recessed timber panels
        add_box(door, (lx0 + 0.10, 1.24, z_leaf - 0.002), (lx1 - 0.10, 2.04, z_leaf + 0.012), "wood-plain")
        add_box(door, (lx0 + 0.13, 1.27, z_leaf + 0.008), (lx1 - 0.13, 2.01, z_leaf + 0.018), "wood-panel")
        add_box(door, (lx0 + 0.10, 0.22, z_leaf - 0.002), (lx1 - 0.10, 0.96, z_leaf + 0.012), "wood-plain")
        add_box(door, (lx0 + 0.13, 0.25, z_leaf + 0.008), (lx1 - 0.13, 0.93, z_leaf + 0.018), "wood-panel")

        # SIMPLE SHINY BRASS LEVER HANDLE (no padlock, no keypad, NO sign!)
        hx, hy = lx1 - 0.10, 1.04
        add_box(door, (hx - 0.026, hy - 0.070, z_leaf), (hx + 0.026, hy + 0.070, z_leaf + 0.012), "brass-bright")
        add_tube(door, [(hx, hy, z_leaf + 0.010), (hx, hy, z_leaf + 0.056)], 0.012, "brass-bright", sides=8)
        add_box(door, (hx - 0.135, hy - 0.014, z_leaf + 0.048), (hx + 0.012, hy + 0.014, z_leaf + 0.068), "brass-bright")

        door_obj = door.finish("security-back")
        self.room.hotspot("security-back", door_obj, strict=False)
        self.room.leaf(door_obj, ["wood-trim"], top=ly1 + 0.005)


def main() -> None:
    args = arguments("Build Lionel Rent-chie's Gutter Lane lobby (scene/gutter-lobby).")
    empty_scene()
    room = Room("gutter-lobby", COLOURS, content=DEFAULT_CONTENT)
    lobby = GutterLobby(room)
    lobby.build_all()
    room.camera()

    tris = sum(
        sum(len(p.vertices) - 2 for p in obj.data.polygons)
        for obj in bpy.data.objects
        if obj.type == "MESH"
    )
    print(f"gutter-lobby: {tris} triangles")
    assert tris <= 60000, f"gutter-lobby exceeds 60,000 tri budget: {tris}"

    export_glb(os.path.abspath(args.out), cameras=True)

    if args.previews:
        if lobby.ceiling_obj is not None:
            lobby.ceiling_obj.visible_shadow = False
        from lib.preview import SCENE_HEIGHT, SCENE_WIDTH, render

        folder = os.path.abspath(args.previews)
        boards = {n: bpy.data.objects[f"hit_{n}"] for n in ("complaints", "complaints-verse")}

        def show_only(shown: str) -> None:
            for n, hit in boards.items():
                for part in hit.children_recursive:
                    part.hide_render = n != shown

        show_only("complaints-verse")
        room.previews(folder)
        os.replace(os.path.join(folder, "scene.png"), os.path.join(folder, "scene-verse.png"))
        show_only("complaints")
        render(os.path.join(folder, "scene.png"), bpy.data.objects["cam_main"], SCENE_WIDTH, SCENE_HEIGHT)


if __name__ == "__main__":
    main()
