"""Lionel Rent-chie's Gutter Lane building hallway (`scene/gutter-lobby`), Act 3:
the cheap scuffed apartment corridor linking Paws's bedsit (`FLAT 4`), the street
(`GUTTER LANE`), the absurdly over-fortified front door of Rent-chie's Security Room,
and — tucked casually behind a brick utility pillar — the completely plain, unlocked
wooden back door to the exact same Security Room.

Layout (in metres, through `cam_main`, closed 4-wall interior set with downward-facing
ceiling so close-ups show ZERO sky):
- Far left (`x = -4.25`): `hit_street-door` (`leaf_street-door`, `spawn_street-door`) —
  scuffed street exit door with glowing `EXIT` transom box and `GUTTER LANE` lettering.
- Left (`x = -3.08`): `hit_paws-door` (`leaf_paws-door`, `spawn_paws-door`) — Paws's
  green-painted bedsit door matching `paws-room.py` with a crooked brass `FLAT 4` plaque.
- Center (`x = 0.00`): `hit_security-front` — THE COMEDIC FORTRESS DOOR: heavy riveted
  dark steel vault door draped with crisscrossed iron chains, 4 chunky padlocks, glowing
  red numeric keypad, biometric palm-scanner box, glowing red security laser bars, and
  loud yellow-and-black `SECURITY ROOM — KEEP OUT` sign.
- Mid-right (`x = 1.62`): weathered brick utility pillar with copper conduit pipes.
- Right (`x = 2.90`): `hit_security-back` (`leaf_security-back`, `spawn_security-back`) —
  totally plain, ordinary wooden door with a simple shiny brass lever handle (no chains,
  no locks!) and a modest `SECURITY — BACK DOOR` sign.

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
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room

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
    "door-paint": "#4A5E58",       # Paws's FLAT 4 door (matches paws-room.py)
    "door-panel": "#3B4C47",
    "door-trim": "#5D726B",
    "street-paint": "#3C4654",     # Street exit door slate-blue
    "street-panel": "#2E3642",
    "wood-plain": "#8A6244",       # Totally ordinary wooden back door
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
    "label": "PUNLAND · GUTTER LANE HALLWAY",
    "place": {"verb": "In", "name": "Gutter Lane hallway"},
    "start": {"x": -2.80, "z": -1.30},
    "walkable": [
        {"x": -4.20, "z": -2.40},
        {"x": 4.20, "z": -2.40},
        {"x": 3.40, "z": 0.0},
        {"x": -3.40, "z": 0.0},
    ],
    "hotspots": [
        {"id": "street-door", "target": {"node": "street-door"}, "walkTo": {"x": -4.10, "z": -2.10}},
        {"id": "paws-door", "target": {"node": "paws-door"}, "walkTo": {"x": -3.05, "z": -2.10}},
        {"id": "security-front", "target": {"node": "security-front"}, "walkTo": {"x": 0.00, "z": -2.05}},
        {"id": "security-back", "target": {"node": "security-back"}, "walkTo": {"x": 2.90, "z": -2.10}},
    ],
}

LEFT_WALL = -5.05
RIGHT_WALL = 5.05
WALL_TOP = 4.20
SKIRTING_Y = 0.15
CORNICE_Y = 3.55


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
        # Tangent along chain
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
    # Iron U-shackle arch above the brass body
    shackle_pts = [
        (cx - w * 0.30, cy + h * 0.42, cz),
        (cx - w * 0.30, cy + h * 0.92, cz),
        (cx, cy + h * 1.06, cz),
        (cx + w * 0.30, cy + h * 0.92, cz),
        (cx + w * 0.30, cy + h * 0.42, cz),
    ]
    add_tube(body, shackle_pts, 0.014 * scale, "chrome", sides=6)
    # Chunky brass padlock body with iron collar band & dark keyhole
    add_box(body, (cx - w * 0.5, cy - h * 0.5, cz - d * 0.5), (cx + w * 0.5, cy + h * 0.48, cz + d * 0.5), "brass", rot_z_deg=tilt_deg, pivot=piv)
    add_box(body, (cx - w * 0.54, cy + h * 0.16, cz - d * 0.54), (cx + w * 0.54, cy + h * 0.36, cz + d * 0.54), "iron", rot_z_deg=tilt_deg, pivot=piv)
    add_box(body, (cx - w * 0.11, cy - h * 0.24, cz + d * 0.45), (cx + w * 0.11, cy + h * 0.06, cz + d * 0.58), "ink", rot_z_deg=tilt_deg, pivot=piv)


class GutterLobby:
    """Closed-set hallway of Lionel Rent-chie's Gutter Lane building."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m
        self.body = room.body()
        self.ceiling_obj = None

    def build_all(self) -> None:
        self.ground()
        self.shell_and_walls()
        self.brick_pillar_and_hall_decor()
        self.body.finish("lobby-shell")

        self.street_door()
        self.paws_door()
        self.security_fortress_door()
        self.security_back_door()

    # --- 1. Floorboards, hall runner & doormats ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        room.floor(
            [(LEFT_WALL, wall), (RIGHT_WALL, wall), (RIGHT_WALL, FRONT), (LEFT_WALL, FRONT)],
            "boards",
        )
        # Floor continuation behind walk line toward front wall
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

        # Worn floorboards running along the corridor
        z, row = wall, 0
        plank_d = 0.42
        while z < room.front - 0.05:
            z_next = min(z + plank_d, room.front - 0.05)
            x = LEFT_WALL + 0.05 + ((row * 1.43) % 1.9)
            idx = row
            while x < RIGHT_WALL - 0.05:
                x_end = min(x + 2.0 + 0.5 * ((idx + row) % 3), RIGHT_WALL - 0.05)
                if (idx + row) % 2 == 1:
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
            body.plate(
                [
                    (LEFT_WALL + 0.02, 0.0020, z_next - 0.008),
                    (RIGHT_WALL - 0.02, 0.0020, z_next - 0.008),
                    (RIGHT_WALL - 0.02, 0.0020, z_next + 0.008),
                    (LEFT_WALL + 0.02, 0.0020, z_next + 0.008),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Faded maroon hallway runner rug stretching down the centre of the corridor
        add_box(body, (-4.35, 0.003, -1.78), (4.10, 0.010, -0.82), "runner-base")
        add_box(body, (-4.25, 0.010, -1.68), (4.00, 0.013, -0.92), "runner-border")
        add_box(body, (-4.12, 0.013, -1.58), (3.88, 0.016, -1.02), "runner-base")
        add_box(body, (-4.02, 0.016, -1.36), (3.78, 0.018, -1.24), "runner-stripe")

        # Scuffed doormats outside Paws's door & the street exit
        add_box(body, (-4.64, 0.002, wall + 0.08), (-3.86, 0.018, wall + 0.56), "mat")
        add_box(body, (-3.48, 0.002, wall + 0.08), (-2.68, 0.018, wall + 0.56), "mat")

    # --- 2. Closed 4-wall shell + downward-facing ceiling ---

    def shell_and_walls(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        fz = room.front

        # Solid back wall behind all doors
        add_box(body, (LEFT_WALL - 0.25, 0.0, wall - 0.28), (RIGHT_WALL + 0.25, WALL_TOP + 0.2, wall), "wall")
        # Side & front closed-set walls (no top slab on main body so overview.png looks in)
        room.shell(body, LEFT_WALL, RIGHT_WALL, wall, WALL_TOP, "wall-side", floor="boards")

        # Separate single-sided downward-facing ceiling plate at y = WALL_TOP:
        # - Blocks 100% of upward rays in close-ups / sets3d.test.ts (ZERO sky!)
        # - Backface-culled from above so overview.png still sees inside the hallway!
        # - Material `ceiling` is in look.ts NO_SHADOW_CAST so sun key light never blacks out the room!
        cbody = room.body()
        cbody.plate(
            [
                (LEFT_WALL - 0.1, WALL_TOP, wall - 0.1),
                (RIGHT_WALL + 0.1, WALL_TOP, wall - 0.1),
                (RIGHT_WALL + 0.1, WALL_TOP, fz + 0.1),
                (LEFT_WALL - 0.1, WALL_TOP, fz + 0.1),
            ],
            "ceiling",
            (0, -1, 0),
        )
        self.ceiling_obj = cbody.finish("ceiling")

        # Faded vertical wallpaper stripes across back wall (clear of door openings so doors-open looks clean!)
        door_gaps = [(-4.72, -3.78), (-3.58, -2.58), (-0.78, 0.78), (2.40, 3.40)]
        sx = LEFT_WALL + 0.12
        while sx < RIGHT_WALL - 0.12:
            sw = 0.20
            in_door = any(sx + sw > gx0 and sx < gx1 for gx0, gx1 in door_gaps)
            if in_door:
                add_box(body, (sx, 2.42, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.007), "wall-stripe")
            else:
                add_box(body, (sx, SKIRTING_Y + 0.02, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.007), "wall-stripe")
            sx += 0.52

        # Skirting board along back wall (split around door openings)
        for seg_x0, seg_x1 in (
            (LEFT_WALL, -4.70),
            (-3.80, -3.56),
            (-2.60, -0.78),
            (0.78, 2.42),
            (3.38, RIGHT_WALL),
        ):
            add_box(body, (seg_x0, 0.0, wall), (seg_x1, SKIRTING_Y, wall + 0.055), "skirting")

        # Ceiling cornice along back & side walls
        add_box(body, (LEFT_WALL, CORNICE_Y, wall), (RIGHT_WALL, CORNICE_Y + 0.14, wall + 0.14), "cornice")
        add_box(body, (LEFT_WALL, CORNICE_Y - 0.05, wall), (RIGHT_WALL, CORNICE_Y + 0.02, wall + 0.07), "cornice-mid")
        for wx, inward in ((LEFT_WALL, 1.0), (RIGHT_WALL, -1.0)):
            x0, x1 = (wx, wx + 0.055) if inward > 0 else (wx - 0.055, wx)
            add_box(body, (x0, 0.0, wall), (x1, SKIRTING_Y, fz), "skirting")
            cx0, cx1 = (wx, wx + 0.13) if inward > 0 else (wx - 0.13, wx)
            add_box(body, (cx0, CORNICE_Y, wall), (cx1, CORNICE_Y + 0.14, fz), "cornice")
            # Stripes on visible side walls
            sz = wall + 0.55
            while sz < fz - 0.35:
                px0, px1 = (wx, wx + 0.008) if inward > 0 else (wx - 0.008, wx)
                add_box(body, (px0, SKIRTING_Y + 0.02, sz), (px1, CORNICE_Y - 0.04, sz + 0.22), "wall-stripe")
                sz += 0.56

        # Dress opposite corridor wall behind cam_main so reverse.png shows a lived-in hallway (FLAT 2 & FLAT 3)
        add_box(body, (LEFT_WALL, 0.0, fz - 0.055), (RIGHT_WALL, SKIRTING_Y, fz), "skirting")
        add_box(body, (LEFT_WALL, CORNICE_Y, fz - 0.12), (RIGHT_WALL, CORNICE_Y + 0.14, fz), "cornice")
        for rx, flat_lbl in ((-2.40, "FLAT 2"), (2.10, "FLAT 3")):
            add_box(body, (rx - 0.52, 0.0, fz - 0.09), (rx + 0.52, 2.30, fz), "door-frame")
            add_box(body, (rx - 0.44, 0.02, fz - 0.11), (rx + 0.44, 2.22, fz - 0.03), "door-paint")
            add_box(body, (rx - 0.34, 1.18, fz - 0.12), (rx + 0.34, 2.02, fz - 0.10), "door-panel")
            add_box(body, (rx - 0.34, 0.22, fz - 0.12), (rx + 0.34, 0.98, fz - 0.10), "door-panel")
            room.sign(f"rev-{flat_lbl}", flat_lbl, "brass", 0.11, (rx, 1.82, fz - 0.13), turn=(0, 180, 0))

    # --- 3. Brick utility pillar, damp patches, landlord noticeboard & hanging hallway bulb ---

    def brick_pillar_and_hall_decor(self) -> None:
        wall, body = self.wall, self.body

        # Damp plaster stains matching paws-room's shabby Gutter Lane atmosphere
        add_damp_patch(body, -2.35, 3.30, 0.58, 0.72, wall)
        add_damp_patch(body, 3.65, 3.22, 0.64, 0.80, wall)

        # Landlord cork noticeboard between Paws's door (-2.62) and Fortress door (-0.82)
        nb_x = -1.78
        add_box(body, (nb_x - 0.44, 1.48, wall + 0.01), (nb_x + 0.44, 2.24, wall + 0.048), "door-frame")
        add_box(body, (nb_x - 0.39, 1.53, wall + 0.042), (nb_x + 0.39, 2.19, wall + 0.056), "cork")
        # Pinned eviction/rules memos
        add_box(body, (nb_x - 0.32, 1.80, wall + 0.056), (nb_x - 0.04, 2.12, wall + 0.064), "paper", rot_z_deg=2.5)
        add_box(body, (nb_x - 0.29, 2.02, wall + 0.064), (nb_x - 0.07, 2.08, wall + 0.068), "poster-red", rot_z_deg=2.5)
        add_box(body, (nb_x + 0.04, 1.66, wall + 0.056), (nb_x + 0.32, 2.04, wall + 0.064), "paper-cream", rot_z_deg=-3.0)
        add_box(body, (nb_x + 0.08, 1.92, wall + 0.064), (nb_x + 0.28, 1.98, wall + 0.068), "poster-teal", rot_z_deg=-3.0)
        # Old hallway cast-iron radiator below noticeboard
        for rx in range(7):
            fx = nb_x - 0.36 + rx * 0.12
            add_box(body, (fx - 0.025, 0.16, wall + 0.08), (fx + 0.025, 0.84, wall + 0.22), "iron-mid")
        add_box(body, (nb_x - 0.40, 0.24, wall + 0.12), (nb_x + 0.40, 0.29, wall + 0.18), "iron")
        add_box(body, (nb_x - 0.40, 0.72, wall + 0.12), (nb_x + 0.40, 0.77, wall + 0.18), "iron")

        # BRICK UTILITY PILLAR (x = 1.28 .. 1.96, projecting forward to z = wall + 0.62)
        # Separates the absurd Fortress Door (x = 0.0) from the plain wooden Back Door (x = 2.90)!
        px0, px1 = 1.28, 1.96
        pz0, pz1 = wall, wall + 0.62
        add_box(body, (px0, 0.0, pz0), (px1, WALL_TOP, pz1), "mortar")
        # Staggered brick courses on the front (+Z) & left/right faces of the pillar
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
            # Side brick caps
            add_box(body, (px0 - 0.012, y, pz0 + 0.04), (px0 + 0.004, y + brick_h - 0.016, pz1 - 0.02), col_tone)
            add_box(body, (px1 - 0.004, y, pz0 + 0.04), (px1 + 0.012, y + brick_h - 0.016, pz1 - 0.02), alt_tone)
            y += brick_h
            row += 1
        # Concrete plinth base & top cap around pillar
        add_box(body, (px0 - 0.03, 0.0, pz0), (px1 + 0.03, 0.16, pz1 + 0.04), "plaster-dark")
        add_box(body, (px0 - 0.03, CORNICE_Y - 0.04, pz0), (px1 + 0.03, CORNICE_Y + 0.14, pz1 + 0.05), "cornice")
        # Exposed vertical copper utility pipes & grey electrical meter box bolted to the pillar
        for pipe_x in (px0 + 0.11, px0 + 0.19):
            add_tube(body, [(pipe_x, 0.14, pz1 + 0.045), (pipe_x, CORNICE_Y, pz1 + 0.045)], 0.020, "pipe", sides=7)
        add_box(body, (px0 + 0.28, 1.38, pz1 + 0.01), (px1 - 0.08, 1.76, pz1 + 0.12), "iron-mid")
        add_box(body, (px0 + 0.34, 1.46, pz1 + 0.115), (px1 - 0.14, 1.66, pz1 + 0.135), "paper")
        add_box(body, (px0 + 0.38, 1.52, pz1 + 0.132), (px1 - 0.18, 1.58, pz1 + 0.142), "ink")

        # WARM HANGING HALLWAY BULBS (two vintage bare bulbs on frayed cords casting warm hallway tone)
        for bx, bz in ((-1.75, -1.85), (2.45, -1.85)):
            add_tube(body, [(bx, WALL_TOP, bz), (bx, 3.10, bz)], 0.010, "cord", sides=6)
            add_lathe(body, bx, bz, [(3.06, 0.038), (3.12, 0.024)], "brass", sides=8)
            add_lathe(body, bx, bz, [(3.00, 0.16), (3.08, 0.042)], "iron-mid", sides=10, cap_bottom=False)
            add_lathe(body, bx, bz, [(2.88, 0.022), (2.94, 0.062), (3.02, 0.048), (3.06, 0.026)], "bulb", sides=10)

        # Right-hand hallway corner prop: old galvanized janitor bucket & leaning mop
        add_lathe(body, 4.30, wall + 0.34, [(0.0, 0.13), (0.30, 0.17)], "chrome", sides=10, cap_top=False)
        add_tube(body, [(4.32, 0.16, wall + 0.34), (4.62, 1.52, wall + 0.18)], 0.016, "wood-plain", sides=6)

    # --- 4. Far-left Street Exit door (`hit_street-door`, `leaf_street-door`, `spawn_street-door`) ---

    def street_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.68, -3.82
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01

        # Architrave frame (stays fixed)
        add_box(door, (x0 - 0.10, 0.0, z - 0.02), (x0 + 0.02, 2.34, z + 0.10), "door-frame")
        add_box(door, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.10, 2.34, z + 0.10), "door-frame")
        add_box(door, (x0 - 0.12, 2.24, z - 0.02), (x1 + 0.12, 2.40, z + 0.12), "door-frame")

        # Glowing green EXIT light box mounted above the street door lintel (fixed on frame)
        add_box(door, (mx - 0.28, 2.46, z), (mx + 0.28, 2.74, z + 0.11), "iron")
        add_box(door, (mx - 0.24, 2.50, z + 0.10), (mx + 0.24, 2.70, z + 0.125), "exit-glow")
        sign_exit = self.room.sign("street-exit-txt", "EXIT", "ink", 0.13, (mx, 2.60, z + 0.134), spacing=1.18)

        # Street exit door leaf (`street-paint` defines leaf box)
        lx0, lx1, ly1 = x0 + 0.02, x1 - 0.02, 2.24
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.015, z - 0.005), (lx1, ly1, z_leaf), "street-paint")
        # Frosted upper glass window panes + lower recessed panel + panic push-bar
        add_box(door, (lx0 + 0.10, 1.32, z_leaf - 0.002), (lx1 - 0.10, 2.04, z_leaf + 0.015), "street-panel")
        add_box(door, (lx0 + 0.14, 1.36, z_leaf + 0.012), (lx1 - 0.14, 2.00, z_leaf + 0.022), "window-glow")
        add_box(door, (lx0 + 0.10, 0.20, z_leaf - 0.002), (lx1 - 0.10, 0.90, z_leaf + 0.016), "street-panel")
        # Chrome push-bar across waist of exit door
        add_box(door, (lx0 + 0.08, 1.00, z_leaf + 0.010), (lx1 - 0.08, 1.08, z_leaf + 0.060), "chrome")
        # Door stencil plate reading `GUTTER LANE` (swings with leaf)
        add_box(door, (mx - 0.32, 1.12, z_leaf + 0.005), (mx + 0.32, 1.27, z_leaf + 0.018), "paper")
        sign_lane = self.room.sign("street-lane-txt", "GUTTER LANE", "ink", 0.085, (mx, 1.195, z_leaf + 0.024), spacing=1.06)

        door_obj = door.finish("street-door")
        self.room.hotspot("street-door", door_obj, sign_exit, sign_lane, strict=False)
        self.room.leaf(door_obj, ["street-paint"], top=ly1, carry=(sign_lane,))

    # --- 5. Left Paws's Apartment Door (`hit_paws-door`, `leaf_paws-door`, `spawn_paws-door`) ---

    def paws_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -3.54, -2.62
        mx = 0.5 * (x0 + x1)  # -3.08 (matches x ≈ -3.1)
        z = wall + 0.01

        # Dark timber door frame
        add_box(door, (x0 - 0.10, 0.0, z - 0.02), (x0 + 0.02, 2.34, z + 0.10), "door-frame")
        add_box(door, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.10, 2.34, z + 0.10), "door-frame")
        add_box(door, (x0 - 0.12, 2.24, z - 0.02), (x1 + 0.12, 2.40, z + 0.12), "door-frame")

        # Painted green bedsit door leaf matching `paws-room.py`
        lx0, lx1, ly1 = x0 + 0.02, x1 - 0.02, 2.24
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.015, z - 0.005), (lx1, ly1, z_leaf), "door-paint")
        for py0, py1 in ((1.22, 2.06), (0.20, 1.00)):
            for px0, px1 in ((lx0 + 0.09, mx - 0.04), (mx + 0.04, lx1 - 0.09)):
                add_box(door, (px0 - 0.018, py0 - 0.018, z_leaf - 0.004), (px1 + 0.018, py1 + 0.018, z_leaf + 0.013), "door-trim")
                add_box(door, (px0, py0, z_leaf + 0.009), (px1, py1, z_leaf + 0.020), "door-panel")

        # Scuffed brass kickplate, mail slot, doorknob & peephole
        add_box(door, (lx0 + 0.04, 0.02, z_leaf), (lx1 - 0.04, 0.12, z_leaf + 0.010), "brass")
        add_box(door, (mx - 0.13, 0.90, z_leaf + 0.004), (mx + 0.13, 0.97, z_leaf + 0.022), "brass")
        hx, hy = lx1 - 0.10, 1.04
        add_box(door, (hx - 0.024, hy - 0.065, z_leaf), (hx + 0.024, hy + 0.065, z_leaf + 0.012), "brass")
        add_lathe(door, hx, z_leaf + 0.055, [(hy - 0.026, 0.016), (hy, 0.028), (hy + 0.026, 0.016)], "brass", sides=8)

        # CROOKED BRASS `FLAT 4` PLAQUE hanging slightly tilted (-6 deg) on upper center stile!
        plaque_y = 1.78
        add_box(
            door,
            (mx - 0.24, plaque_y - 0.085, z_leaf + 0.006),
            (mx + 0.24, plaque_y + 0.085, z_leaf + 0.022),
            "brass-bright",
            rot_z_deg=-6.0,
            pivot=(mx, plaque_y, z_leaf + 0.014),
        )
        sign_flat4 = self.room.sign(
            "paws-flat4-txt",
            "FLAT 4",
            "ink",
            0.105,
            (mx, plaque_y, z_leaf + 0.027),
            turn=(0.0, 0.0, -6.0),
            spacing=1.10,
        )

        door_obj = door.finish("paws-door")
        self.room.hotspot("paws-door", door_obj, sign_flat4, strict=False)
        self.room.leaf(door_obj, ["door-paint"], top=ly1, carry=(sign_flat4,))

    # --- 6. Center THE COMEDIC FORTRESS DOOR (`hit_security-front`) ---

    def security_fortress_door(self) -> None:
        """Heavy dark steel vault door at x = 0.0 draped with crisscrossed iron chains,
        4 chunky padlocks, glowing red numeric keypad, biometric palm-scanner box, red
        security laser bars, and loud yellow-and-black `SECURITY ROOM — KEEP OUT` sign."""
        wall = self.wall
        fd = self.room.body()
        x0, x1 = -0.62, 0.62
        z = wall + 0.01

        # 1. Massive bolted steel fortress jambs & hazard yellow-and-black stripes
        add_box(fd, (x0 - 0.16, 0.0, z - 0.02), (x0 + 0.02, 2.46, z + 0.18), "steel-dark")
        add_box(fd, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.16, 2.46, z + 0.18), "steel-dark")
        add_box(fd, (x0 - 0.20, 2.34, z - 0.02), (x1 + 0.20, 2.52, z + 0.20), "steel-dark")
        # Hazard yellow stripe blocks up both jambs
        for side_x in (x0 - 0.13, x1 + 0.02):
            for k in range(8):
                sy = 0.14 + k * 0.28
                add_box(fd, (side_x, sy, z + 0.175), (side_x + 0.11, sy + 0.13, z + 0.192), "hazard-yellow")

        # 2. Heavy dark steel blast door slab with horizontal steel cross-braces & chunky rivets
        z_face = z + 0.12
        add_box(fd, (x0 + 0.01, 0.01, z), (x1 - 0.01, 2.35, z_face), "steel")
        for ry in (0.30, 1.15, 2.02):
            add_box(fd, (x0 + 0.03, ry - 0.055, z_face), (x1 - 0.03, ry + 0.055, z_face + 0.035), "steel-dark")
            for rx in (-0.50, -0.25, 0.0, 0.25, 0.50):
                add_box(fd, (rx - 0.018, ry - 0.018, z_face + 0.032), (rx + 0.018, ry + 0.018, z_face + 0.052), "steel-rivet")
        # Vault wheel handle in the centre-right of the blast door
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

        # 3. CRISSCROSSED HEAVY IRON CHAINS anchored to wall rings on both sides!
        z_ch = z_face + 0.068
        # Diagonal X-chains across the door + thick horizontal locking chain across the waist
        add_chain(fd, (x0 - 0.10, 2.15, z_ch), (x1 + 0.10, 0.35, z_ch), sag=0.14, links=14)
        add_chain(fd, (x0 - 0.10, 0.40, z_ch + 0.025), (x1 + 0.10, 2.12, z_ch + 0.025), sag=0.14, links=14)
        add_chain(fd, (x0 - 0.10, 1.32, z_ch + 0.045), (x1 + 0.10, 1.28, z_ch + 0.045), sag=0.10, links=11)

        # 4 CHUNKY BRASS & IRON PADLOCKS hanging visibly at chain intersections & hasps!
        add_padlock(fd, -0.02, 1.16, z_ch + 0.070, tilt_deg=-5.0, scale=1.18)  # hero central X-lock
        add_padlock(fd, -0.44, 1.24, z_ch + 0.065, tilt_deg=8.0, scale=1.00)   # left chain lock
        add_padlock(fd, 0.44, 1.22, z_ch + 0.065, tilt_deg=-7.0, scale=1.00)   # right chain lock
        add_padlock(fd, 0.04, 0.62, z_ch + 0.060, tilt_deg=4.0, scale=1.05)    # lower hasp lock

        # 4. GLOWING RED NUMERIC KEYPAD on the right wall beside the jamb (x ≈ 0.90, y ≈ 1.32)
        kx, ky = 0.92, 1.32
        add_box(fd, (kx - 0.11, ky - 0.16, wall + 0.01), (kx + 0.11, ky + 0.16, wall + 0.095), "steel-dark")
        # Glowing red status LED & display strip (`neon` — self-lit crimson!)
        add_box(fd, (kx - 0.08, ky + 0.08, wall + 0.090), (kx + 0.08, ky + 0.13, wall + 0.106), "neon")
        # 3x4 glowing keypad buttons
        for r in range(4):
            for c in range(3):
                bx = kx - 0.062 + c * 0.048
                by = ky - 0.120 + r * 0.048
                add_box(fd, (bx, by, wall + 0.092), (bx + 0.028, by + 0.028, wall + 0.108), "neon" if (r == 3 and c == 2) else "chrome")
        add_tube(fd, [(kx, ky + 0.16, wall + 0.045), (kx, 2.38, wall + 0.045), (x1, 2.38, wall + 0.045)], 0.014, "iron", sides=6)

        # 5. BIOMETRIC PALM-SCANNER BOX on the left wall beside the jamb (x ≈ -0.92, y ≈ 1.32)
        px, py = -0.92, 1.32
        add_box(fd, (px - 0.12, py - 0.18, wall + 0.01), (px + 0.12, py + 0.18, wall + 0.10), "steel-dark")
        # Glowing cyan-teal glass scanner screen (`screen-glow` — self-lit!)
        add_box(fd, (px - 0.09, py - 0.12, wall + 0.096), (px + 0.09, py + 0.12, wall + 0.112), "screen-glow")
        # Stylized dark handprint palm + 4 fingers on the glowing scanner pad!
        add_box(fd, (px - 0.042, py - 0.075, wall + 0.110), (px + 0.042, py + 0.005, wall + 0.118), "steel-dark")
        for fi, fx in enumerate((-0.036, -0.012, 0.012, 0.036)):
            fh = 0.065 if fi in (1, 2) else 0.052
            add_box(fd, (px + fx - 0.008, py + 0.005, wall + 0.110), (px + fx + 0.008, py + 0.005 + fh, wall + 0.118), "steel-dark")
        add_box(fd, (px - 0.07, py + 0.135, wall + 0.098), (px - 0.03, py + 0.160, wall + 0.112), "neon")
        add_tube(fd, [(px, py + 0.18, wall + 0.045), (px, 2.38, wall + 0.045), (x0, 2.38, wall + 0.045)], 0.014, "iron", sides=6)

        # 6. RED SECURITY LASER BARS spanning across the fortress doorframe!
        for ly0, ly1 in ((0.95, 0.95), (1.72, 1.48)):
            # Emitter pods on left & right jambs
            add_box(fd, (x0 - 0.14, ly0 - 0.035, z + 0.16), (x0 - 0.02, ly0 + 0.035, z + 0.25), "iron")
            add_box(fd, (x1 + 0.02, ly1 - 0.035, z + 0.16), (x1 + 0.14, ly1 + 0.035, z + 0.25), "iron")
            # Bright self-lit red laser beam (`neon`)
            add_tube(fd, [(x0 - 0.03, ly0, z + 0.22), (x1 + 0.03, ly1, z + 0.22)], 0.011, "neon", sides=6)

        # 7. LOUD YELLOW-AND-BLACK SIGN: `SECURITY ROOM — KEEP OUT` above the fortress door!
        add_box(fd, (-0.98, 2.58, wall + 0.02), (0.98, 3.16, wall + 0.08), "ink")
        add_box(fd, (-0.93, 2.63, wall + 0.072), (0.93, 3.11, wall + 0.098), "hazard-yellow")
        # Hazard top & bottom black stripe trims inside sign
        add_box(fd, (-0.91, 3.04, wall + 0.096), (0.91, 3.08, wall + 0.104), "ink")
        add_box(fd, (-0.91, 2.66, wall + 0.096), (0.91, 2.70, wall + 0.104), "ink")
        sign_sec1 = self.room.sign("sec-front-1", "SECURITY ROOM", "ink", 0.165, (0.0, 2.93, wall + 0.108), spacing=1.12)
        sign_sec2 = self.room.sign("sec-front-2", "KEEP OUT", "poster-red", 0.135, (0.0, 2.76, wall + 0.108), spacing=1.16)

        self.room.hotspot("security-front", fd.finish("security-front"), sign_sec1, sign_sec2, strict=False)

    # --- 7. Right Totally Plain Wooden Back Door (`hit_security-back`, `leaf_security-back`, `spawn_security-back`) ---

    def security_back_door(self) -> None:
        """Tucked casually right past the brick utility pillar (x = 2.90): a totally plain,
        ordinary wooden door with a simple shiny brass lever handle (ZERO chains, ZERO locks!)
        and a modest sign `SECURITY — BACK DOOR`."""
        wall = self.wall
        door = self.room.body()
        x0, x1 = 2.44, 3.36
        mx = 0.5 * (x0 + x1)  # +2.90 (exact match to brief x ≈ 2.9!)
        z = wall + 0.01

        # Plain modest wooden frame
        add_box(door, (x0 - 0.09, 0.0, z - 0.02), (x0 + 0.02, 2.32, z + 0.09), "door-frame")
        add_box(door, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.09, 2.32, z + 0.09), "door-frame")
        add_box(door, (x0 - 0.11, 2.22, z - 0.02), (x1 + 0.11, 2.36, z + 0.10), "door-frame")

        # Totally plain ordinary wooden door leaf (`wood-plain` defines leaf box)
        lx0, lx1, ly1 = x0 + 0.02, x1 - 0.02, 2.22
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.015, z - 0.005), (lx1, ly1, z_leaf), "wood-plain")
        # Two simple recessed timber panels
        add_box(door, (lx0 + 0.11, 1.24, z_leaf - 0.002), (lx1 - 0.11, 2.04, z_leaf + 0.012), "wood-trim")
        add_box(door, (lx0 + 0.14, 1.27, z_leaf + 0.008), (lx1 - 0.14, 2.01, z_leaf + 0.018), "wood-panel")
        add_box(door, (lx0 + 0.11, 0.22, z_leaf - 0.002), (lx1 - 0.11, 0.96, z_leaf + 0.012), "wood-trim")
        add_box(door, (lx0 + 0.14, 0.25, z_leaf + 0.008), (lx1 - 0.14, 0.93, z_leaf + 0.018), "wood-panel")

        # SIMPLE SHINY BRASS LEVER HANDLE (no padlock, no keypad, totally unlocked!)
        hx, hy = lx1 - 0.11, 1.04
        add_box(door, (hx - 0.026, hy - 0.070, z_leaf), (hx + 0.026, hy + 0.070, z_leaf + 0.012), "brass-bright")
        add_tube(door, [(hx, hy, z_leaf + 0.010), (hx, hy, z_leaf + 0.056)], 0.012, "brass-bright", sides=8)
        # Horizontal lever arm pointing left (invitingly easy to push down!)
        add_box(door, (hx - 0.135, hy - 0.014, z_leaf + 0.048), (hx + 0.012, hy + 0.014, z_leaf + 0.068), "brass-bright")

        # Modest little cream sign right on the upper door: `SECURITY — BACK DOOR`
        add_box(door, (mx - 0.36, 1.56, z_leaf + 0.012), (mx + 0.36, 1.82, z_leaf + 0.024), "door-frame")
        add_box(door, (mx - 0.34, 1.58, z_leaf + 0.022), (mx + 0.34, 1.80, z_leaf + 0.030), "paper-cream")
        sign_b1 = self.room.sign("sec-back-1", "SECURITY", "ink", 0.085, (mx, 1.73, z_leaf + 0.036), spacing=1.08)
        sign_b2 = self.room.sign("sec-back-2", "BACK DOOR", "ink", 0.072, (mx, 1.63, z_leaf + 0.036), spacing=1.08)

        door_obj = door.finish("security-back")
        self.room.hotspot("security-back", door_obj, sign_b1, sign_b2, strict=False)
        self.room.leaf(door_obj, ["wood-plain"], top=ly1, carry=(sign_b1, sign_b2))


def main() -> None:
    args = arguments("Build Lionel Rent-chie's Gutter Lane hallway (scene/gutter-lobby).")
    empty_scene()
    room = Room("gutter-lobby", COLOURS, content=DEFAULT_CONTENT)
    lobby = GutterLobby(room)
    lobby.build_all()
    room.camera()

    import bpy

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
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
