"""The rehearsal room (`scene/rehearsal-room`): a small, cramped back room behind Mr P. Ano's
music shop where Paws's band rehearses the latest song.

Layout (in metres, one fixed 1280 x 640 view through `cam_main`, floor at y = 0):
- Left back wall: soundproofed green door back to the music shop (`hit_door`, `leaf_door`,
  `spawn_door`) with timber architrave, brass hardware, framed "SHOP" plaque and scuffed mat.
- Walls: dark dusk blue-grey plaster patched with sculpted 3D egg-box acoustic foam panels,
  timber ceiling beam, conduit pipe, wall cable hooks and taped gig flyers.
- Left-center back wall: two sculpted practice amps (`hit_amps`) beneath a crooked cream
  setlist taped to the wall (`hit_setlist`, Bebas Neue "SETLIST" header), plus a boom mic stand.
- Center back wall: low timber & charcoal-carpet drum riser (`floor_riser` just under its top)
  tucked strictly behind z = -2.68 with safety gaffer stripe, kick-stopper block and drumsticks.
- Right-center back wall: stage keyboard on a tubular X-brace stand (`hit_keyboard`) with white
  and black keys, glowing teal display, chord sheet and floor sustain pedal.
- Right corner: battered two-seater burgundy sofa (`hit_sofa`, `seat_sofa` with `kind: "bench"`)
  with sagging cushions, silver gaffer-tape patch on the armrest and splayed timber legs.
- Middle floor (x -2.5..2.5, z -2.6..-1.0): wide open flat floorboards with a faded vintage rug
  and back-edge gaffer-taped cables so up to 4 band members plus Paws stand/play unobstructed.
- Overhead: bare glowing filament bulb on a frayed cord plus two swags of warm string lights.
- Closed-set interior shell (`Room.shell` + `Room.dress` + dressed right return & front walls,
  #232) so close-ups and reverse views show zero void.

    blender -b --factory-startup --python art/blender/rehearsal-room.py -- \\
        --out frontend/public/models/scenes/rehearsal-room.glb \\
        [--previews docs/screenshots/blender/rehearsal-room]

Built from scratch every run, in glTF axes, metres, through `cam_main` (lib/scene.py).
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

# Indie-dusk rehearsal room palette (docs/design/STYLE.md).
# Glow materials (`bulb`, `screen-glow`, `flame`) match frontend/src/presentation/three3d/look.ts.
COLOURS = {
    # Worn floorboards, doormat & faded vintage rehearsal rug
    "boards": "#4A3A30",
    "boards-alt": "#413229",
    "board-seams": "#2E231D",
    "doormat": "#5E5A62",
    "doormat-trim": "#3A3C46",
    "rug-base": "#5A4552",
    "rug-worn": "#6A5662",
    "rug-border": "#C99A54",
    "rug-accent": "#5FA39A",
    "rug-dark": "#3A2C36",
    "rug-fringe": "#CFC3AE",
    # Cramped back-room walls, beams, skirting & egg-box acoustic foam
    "wall": "#2E3A52",
    "wall-side": "#263146",
    "wall-patch": "#3A445E",
    "skirting": "#2A1C1A",
    "beam": "#2A1C1A",
    "beam-trim": "#4A3A30",
    "conduit": "#4A464E",
    "foam-base": "#2F2D35",
    "foam-cone": "#464556",
    "foam-alt": "#3B3A4A",
    "foam-light": "#555368",
    # Door back to Mr P. Ano's music shop (matches music-shop.py back door)
    "door-frame": "#2A1C1A",
    "door-green": "#2F4A36",
    "door-panel": "#23382F",
    "door-trim": "#1E3027",
    "brass": "#C9A86A",
    "sign-gold": "#E3C58A",
    # Hardware, cables, power strip & gaffer tape
    "iron": "#1C1D22",
    "iron-mid": "#34363F",
    "chrome": "#A9A6B2",
    "cord": "#1A1A20",
    "gaffer": "#9A98A4",
    "power-strip": "#D9CDB4",
    # Practice amps
    "amp": "#1C1D22",
    "amp-tweed": "#6E5A44",
    "amp-grille": "#4A464E",
    "amp-grille-warm": "#5E5448",
    "amp-trim": "#C9C0AE",
    "knob": "#E3C58A",
    "flame": "#C8483B",  # self-lit glow: amp & power-strip pilot indicators
    "strap-red": "#C8483B",
    # Drum riser
    "riser-wood": "#4A3A30",
    "riser-trim": "#2A1C1A",
    "riser-carpet": "#2F2D35",
    "riser-carpet-mid": "#3C3A46",
    "riser-stripe": "#C99A54",
    "drumstick": "#D9CDB4",
    # Keyboard on X-stand
    "kb-body": "#26272E",
    "kb-cheek": "#6E4038",
    "kb-white": "#E8E4DC",
    "kb-black": "#1C1D22",
    "screen-glow": "#5FA39A",  # self-lit glow: synth LED display
    # Setlist, flyers & masking tape
    "paper": "#D9CDB4",
    "paper-cream": "#E8E4DC",
    "tape": "#C9B996",
    "ink": "#2A1C1A",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "poster-teal": "#5FA39A",
    # Battered sofa
    "sofa": "#6E4038",
    "sofa-shade": "#5A332D",
    "sofa-cushion": "#7E4B42",
    "sofa-cushion-worn": "#8B584C",
    "sofa-wood": "#3A2E26",
    "pillow-ochre": "#C99A54",
    "pillow-teal": "#4E827C",
    # Bare bulb & string of lights
    "bulb": "#FFE3A0",  # self-lit glow: warm hanging filament bulb & festoon string lights
    "lamp-amber": "#E8B566",
}

#: Fallback layout metadata used until Annie exports frontend/src/content/rooms/rehearsal-room.json.
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/rehearsal-room",
    "label": "PUNLAND · REHEARSAL ROOM",
    "place": {"verb": "In", "name": "The rehearsal room"},
    "start": {"x": -0.25, "z": -1.45},
    "walkable": [
        {"x": -3.95, "z": -2.60},
        {"x": 2.65, "z": -2.60},
        {"x": 2.95, "z": -1.80},
        {"x": 3.45, "z": 0.0},
        {"x": -3.45, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.75, "z": -2.40}},
        {"id": "amps", "target": {"node": "amps"}, "walkTo": {"x": -2.35, "z": -2.50}},
        {"id": "setlist", "target": {"node": "setlist"}, "walkTo": {"x": -2.35, "z": -2.50}},
        {"id": "keyboard", "target": {"node": "keyboard"}, "walkTo": {"x": 1.80, "z": -2.50}},
        {"id": "sofa", "target": {"node": "sofa"}, "walkTo": {"x": 2.55, "z": -1.95}},
    ],
}

# Left outer closed-set wall sits > MARGIN outside cam_main so its shadow falls off-screen.
WALL_LEFT = -8.6
# Visible right return wall creating the cramped back-room corner behind the music shop.
RIGHT_CORNER = 4.65
WALL_TOP = 4.65
SKIRTING_Y = 0.16
CORNICE_Y = 3.54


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


def _rot_pt(
    p: Point,
    pivot: Point,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
) -> Point:
    if abs(rot_x_deg) <= 1e-4 and abs(rot_y_deg) <= 1e-4 and abs(rot_z_deg) <= 1e-4:
        return p
    dx, dy, dz = p[0] - pivot[0], p[1] - pivot[1], p[2] - pivot[2]
    if abs(rot_x_deg) > 1e-4:
        rx = math.radians(rot_x_deg)
        c, s = math.cos(rx), math.sin(rx)
        dy, dz = dy * c - dz * s, dy * s + dz * c
    if abs(rot_z_deg) > 1e-4:
        rz = math.radians(rot_z_deg)
        c, s = math.cos(rz), math.sin(rz)
        dx, dy = dx * c - dy * s, dx * s + dy * c
    if abs(rot_y_deg) > 1e-4:
        ry = math.radians(rot_y_deg)
        c, s = math.cos(ry), math.sin(ry)
        dx, dz = dx * c + dz * s, -dx * s + dz * c
    return (pivot[0] + dx, pivot[1] + dy, pivot[2] + dz)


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
    pv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(_rot_pt(p, pv, rot_x_deg, rot_y_deg, rot_z_deg))) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    _paint(body, faces, part, smooth=False)


def add_bevel_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    bevel: float = 0.012,
    segs: int = 1,
    smooth: bool = False,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    pv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    bm = body.bm
    existing = set(bm.faces)
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(_rot_pt(p, pv, rot_x_deg, rot_y_deg, rot_z_deg))) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    orig = [bm.faces.new([vs[i] for i in q]) for q in quads]
    slot = _slot(body, part)
    for f in orig:
        f.material_index = slot
    bmesh.ops.recalc_face_normals(bm, faces=orig)
    if bevel > 1e-6:
        max_b = 0.45 * min(x1 - x0, y1 - y0, z1 - z0)
        off = min(bevel, max_b)
        edges = list({e for f in orig for e in f.edges})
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
    all_faces = [f for f in bm.faces if f not in existing and f.is_valid]
    _paint(body, all_faces, part, smooth=smooth, recalc=True)


def add_lathe(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    axis: str = "y",
    sides: int = 12,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
) -> None:
    """Revolves `(offset_along_axis, radius)` pairs around `axis` ('x', 'y', or 'z')."""
    bm = body.bm
    rings: list[list[bmesh.types.BMVert]] = []
    for pos, rad in profile:
        r = max(1e-4, rad)
        ring: list[bmesh.types.BMVert] = []
        for k in range(sides):
            t = 2.0 * math.pi * k / sides
            c, s = r * math.cos(t), r * math.sin(t)
            if axis == "y":
                p = (cx + c, cy + pos, cz + s)
            elif axis == "z":
                p = (cx + c, cy + s, cz + pos)
            else:
                p = (cx + pos, cy + c, cz + s)
            ring.append(bm.verts.new(blender(p)))
        rings.append(ring)

    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth, recalc=True)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: float | Sequence[float],
    part: str,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: Point = (0.0, 1.0, 0.0),
) -> None:
    """Sweeps a round tube along 3D polyline `spine` (in glTF axes)."""
    pts = [Vector(p) for p in spine]
    n = len(pts)
    if n < 2:
        return
    r_list = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    hint = Vector(up_hint).normalized()
    bm = body.bm
    rings: list[list[bmesh.types.BMVert]] = []
    prev_u: Vector | None = None

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_u is None:
            ref = hint if abs(t_vec.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            u = (ref - t_vec * ref.dot(t_vec)).normalized()
        else:
            u = prev_u - t_vec * prev_u.dot(t_vec)
            if u.length < 1e-5:
                u = Vector((0.0, 0.0, 1.0)) if abs(t_vec.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                u = (u - t_vec * u.dot(t_vec)).normalized()
            else:
                u.normalize()
        prev_u = u
        v = t_vec.cross(u).normalized()
        r = r_list[i]
        ring = [
            bm.verts.new(
                blender(tuple(p + (u * math.cos(2.0 * math.pi * k / sides) + v * math.sin(2.0 * math.pi * k / sides)) * r))
            )
            for k in range(sides)
        ]
        rings.append(ring)

    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth, recalc=True)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    segs: int = 10,
    rings: int = 5,
    smooth: bool = True,
) -> None:
    cx, cy, cz = center
    rx, ry, rz = radii
    bm = body.bm
    v_rings: list[list[bmesh.types.BMVert]] = []
    for ir in range(1, rings):
        phi = -math.pi * 0.5 + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        v_rings.append(
            [
                bm.verts.new(
                    blender((cx + rx * cp * math.cos(a), cy + ry * sp, cz + rz * cp * math.sin(a)))
                )
                for a in (2.0 * math.pi * k / segs for k in range(segs))
            ]
        )
    p_bot = bm.verts.new(blender((cx, cy - ry, cz)))
    p_top = bm.verts.new(blender((cx, cy + ry, cz)))
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for k in range(segs):
            j = (k + 1) % segs
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    for k in range(segs):
        j = (k + 1) % segs
        faces.append(bm.faces.new((p_bot, v_rings[0][j], v_rings[0][k])))
        faces.append(bm.faces.new((v_rings[-1][k], v_rings[-1][j], p_top)))
    _paint(body, faces, part, smooth=smooth, recalc=True)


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
    depth: float = 0.044,
    tilt_deg: float = 0.0,
) -> None:
    """Sculpted acoustic egg-box foam tile: backing slab + a `grid x grid` array of crisp
    truncated pyramids protruding along `normal_axis` ('+z', '-x', '+x', or '-z')."""
    bm = body.bm
    half = size * 0.5
    base_t = 0.014
    cell = (size - 0.024) / grid
    inset = cell * 0.08
    top_half = cell * 0.16
    tilt = math.radians(tilt_deg)
    ct, st = math.cos(tilt), math.sin(tilt)

    def to_world(u: float, v: float, w: float) -> Point:
        if abs(tilt_deg) > 1e-4:
            u, v = u * ct - v * st, u * st + v * ct
        if normal_axis == "+z":
            return (cx + u, cy + v, cz + w)
        if normal_axis == "-z":
            return (cx - u, cy + v, cz - w)
        if normal_axis == "-x":
            return (cx - w, cy + v, cz + u)
        return (cx + w, cy + v, cz - u)

    # Backing foam pad
    def add_local_frustum(u0: float, v0: float, u1: float, v1: float, w0: float, w1: float, tu0: float, tv0: float, tu1: float, tv1: float, part: str) -> None:
        pts = [
            to_world(u0, v0, w0),
            to_world(u1, v0, w0),
            to_world(u1, v1, w0),
            to_world(u0, v1, w0),
            to_world(tu0, tv0, w1),
            to_world(tu1, tv0, w1),
            to_world(tu1, tv1, w1),
            to_world(tu0, tv1, w1),
        ]
        vs = [bm.verts.new(blender(p)) for p in pts]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
        _paint(body, faces, part, smooth=False, recalc=True)

    add_local_frustum(-half, -half, half, half, 0.0, base_t, -half, -half, half, half, part_base)
    start = -half + 0.012
    for r in range(grid):
        for c in range(grid):
            u0 = start + c * cell + inset
            u1 = start + (c + 1) * cell - inset
            v0 = start + r * cell + inset
            v1 = start + (r + 1) * cell - inset
            um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
            add_local_frustum(
                u0, v0, u1, v1, base_t, base_t + depth,
                um - top_half, vm - top_half, um + top_half, vm + top_half,
                part_cone,
            )


class RehearsalRoom:
    """Small, cramped rehearsal back room behind Mr P. Ano's music shop."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m (standard interior back-wall depth)
        self.body = room.body()

    def build_all(self) -> None:
        self.ground()
        self.shell()
        self.back_wall_and_foam()
        self.drum_riser()
        self.mic_stand()
        self.cables_and_power()
        self.lighting()
        self.body.finish("rehearsal-shell")

        self.shop_door()
        self.practice_amps()
        self.wall_setlist()
        self.keyboard_on_stand()
        self.battered_sofa()

    # --- 1. Floorboards, doormat & worn vintage rehearsal rug ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Flat contract `floor` at y = 0, front edge at FRONT (0.015 <= 0.02)
        room.floor([(WALL_LEFT, wall), (RIGHT_CORNER, wall), (RIGHT_CORNER, FRONT), (WALL_LEFT, FRONT)], "boards")
        # Floor continuation forward toward cam_main / front wall (for reverse.png)
        body.plate(
            [
                (WALL_LEFT, 0.0, FRONT),
                (RIGHT_CORNER, 0.0, FRONT),
                (RIGHT_CORNER, 0.0, room.front + 0.1),
                (WALL_LEFT, 0.0, room.front + 0.1),
            ],
            "boards",
            UP,
        )

        # Worn staggered floorboards matching Mr P. Ano's music shop timber tone
        z, row = wall, 0
        plank_d = 0.44
        z_max = room.front - 0.05
        x_max = RIGHT_CORNER - 0.01
        while z < z_max:
            z_next = min(z + plank_d, z_max)
            offset = (row * 1.43) % 2.2
            x = WALL_LEFT + 0.05 + offset
            idx = row
            while x < x_max - 0.05:
                plank_w = 2.0 + 0.6 * ((idx * 5 + row) % 3)
                x_end = min(x + plank_w, x_max)
                if (idx + row) % 2 == 1:
                    body.plate(
                        [
                            (x + 0.010, 0.0012, z + 0.010),
                            (x_end - 0.010, 0.0012, z + 0.010),
                            (x_end - 0.010, 0.0012, z_next - 0.010),
                            (x + 0.010, 0.0012, z_next - 0.010),
                        ],
                        "boards-alt",
                        UP,
                    )
                if x_end < x_max - 0.02:
                    body.plate(
                        [
                            (x_end - 0.008, 0.0020, z),
                            (x_end + 0.008, 0.0020, z),
                            (x_end + 0.008, 0.0020, z_next),
                            (x_end - 0.008, 0.0020, z_next),
                        ],
                        "board-seams",
                        UP,
                    )
                x = x_end
                idx += 1
            body.plate(
                [
                    (WALL_LEFT + 0.05, 0.0020, z_next - 0.008),
                    (x_max, 0.0020, z_next - 0.008),
                    (x_max, 0.0020, z_next + 0.008),
                    (WALL_LEFT + 0.05, 0.0020, z_next + 0.008),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Scuffed rubber-edged mat inside the shop door
        add_bevel_box(body, (-4.46, 0.0, wall + 0.08), (-3.50, 0.014, wall + 0.54), "doormat-trim", bevel=0.004)
        add_box(body, (-4.40, 0.006, wall + 0.13), (-3.56, 0.018, wall + 0.49), "doormat")

        # Worn vintage rehearsal rug in the clear middle band floor (ultra-flat y=0.002..0.007
        # so up to 4 band members + Paws stand cleanly on it without clipping!)
        rcx, rcz = -0.05, -1.74
        ryaw = 1.4
        piv = (rcx, 0.0, rcz)
        rw, rd = 2.38, 0.72
        add_box(body, (rcx - rw, 0.0024, rcz - rd), (rcx + rw, 0.0050, rcz + rd), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - rw + 0.16, 0.0046, rcz - rd + 0.12), (rcx + rw - 0.16, 0.0062, rcz + rd - 0.12), "rug-border", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - rw + 0.28, 0.0058, rcz - rd + 0.21), (rcx + rw - 0.28, 0.0070, rcz + rd - 0.21), "rug-base", rot_y_deg=ryaw, pivot=piv)
        # Subtle worn patch in the center where Paws & band stand
        add_box(body, (rcx - 1.05, 0.0066, rcz - 0.34), (rcx + 1.05, 0.0076, rcz + 0.34), "rug-worn", rot_y_deg=ryaw, pivot=piv)
        # Three woven diamond medallions across the rug center
        for dx_m, rx_m, rz_m in ((-1.18, 0.28, 0.16), (0.0, 0.46, 0.24), (1.18, 0.28, 0.16)):
            mx = rcx + dx_m
            pts_o = [_rot_pt((px, 0.0080, pz), piv, rot_y_deg=ryaw) for px, pz in ((mx, rcz - rz_m), (mx + rx_m, rcz), (mx, rcz + rz_m), (mx - rx_m, rcz))]
            pts_i = [_rot_pt((px, 0.0085, pz), piv, rot_y_deg=ryaw) for px, pz in ((mx, rcz - rz_m * 0.55), (mx + rx_m * 0.55, rcz), (mx, rcz + rz_m * 0.55), (mx - rx_m * 0.55, rcz))]
            body.plate(pts_o, "rug-dark", UP)
            body.plate(pts_i, "rug-accent" if dx_m == 0.0 else "rug-border", UP)
        # Frayed woven tassels along left and right short ends of the rug
        for side_s in (-1.0, 1.0):
            for k in range(10):
                fz = rcz - rd + 0.08 + k * ((2.0 * rd - 0.16) / 9.0)
                tlen = 0.095 if k % 3 != 1 else 0.068
                x_a = rcx + side_s * rw
                x_b = rcx + side_s * (rw + tlen)
                add_box(body, (min(x_a, x_b), 0.0022, fz - 0.022), (max(x_a, x_b), 0.0052, fz + 0.022), "rug-fringe", rot_y_deg=ryaw, pivot=piv)

    # --- 2. Closed-set shell with cozy right return corner (#232) ---

    def shell(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        left_min, _ = room.sides(wall)
        if WALL_LEFT > left_min:
            raise ValueError(f"left wall {WALL_LEFT} is inside {left_min}")

        rc = RIGHT_CORNER
        fz = room.front
        room.shell(body, WALL_LEFT, rc, wall, WALL_TOP, "wall-side", floor="boards")
        # Raise front wall and far-front side walls (z >= 2.5) so reverse.png shows zero sky
        # while the overhead key light (-6, 9, 2) illuminates the room cleanly.
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (rc + 0.2, 6.6, fz + 0.2), "wall")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.5), (WALL_LEFT, 6.6, fz + 0.2), "wall-side")
        add_box(body, (rc, WALL_TOP, 2.5), (rc + 0.2, 6.6, fz + 0.2), "wall-side")

        # Visible right return wall trim, cornice beam & egg-box foam panels
        add_box(body, (rc - 0.036, 0.0, wall), (rc, WALL_TOP, wall + 0.036), "beam-trim")
        add_box(body, (rc - 0.052, 0.0, wall), (rc, SKIRTING_Y, fz), "skirting")
        add_box(body, (rc - 0.14, CORNICE_Y, wall), (rc, CORNICE_Y + 0.14, fz), "beam")
        add_box(body, (rc - 0.07, CORNICE_Y - 0.05, wall), (rc, CORNICE_Y + 0.01, fz), "beam-trim")
        # Sculpted acoustic foam tiles along the right return wall (seen in close-ups & cam_main corner)
        for row_y in (1.56, 2.10, 2.64):
            for col_z in (wall + 0.72, wall + 1.28, wall + 1.84, wall + 2.80):
                tone = "foam-cone" if int((row_y + col_z) * 2) % 2 == 0 else "foam-alt"
                add_eggbox_tile(body, rc - 0.002, row_y, col_z, 0.46, "foam-base", tone, normal_axis="-x", grid=3, depth=0.038)
        # Taped gig flyer on right return wall
        add_box(body, (rc - 0.024, 1.72, wall + 3.45), (rc - 0.006, 2.38, wall + 3.96), "paper", rot_x_deg=-2.0)
        add_box(body, (rc - 0.030, 2.04, wall + 3.51), (rc - 0.022, 2.30, wall + 3.90), "poster-red", rot_x_deg=-2.0)
        add_box(body, (rc - 0.030, 1.82, wall + 3.55), (rc - 0.022, 1.94, wall + 3.86), "poster-teal", rot_x_deg=-2.0)

        # Dress outer left wall so left-facing close-ups see a soundproofed studio wall
        parts = {
            "skirting": "skirting",
            "frame": "door-frame",
            "picture": "paper",
            "poster": "paper",
            "poster-mark": "poster-violet",
        }
        room.dress(body, WALL_LEFT, wall, 1.0, parts, 0.90, SKIRTING_Y, pictures=(2.0, 4.8), poster=6.4)
        for col_z in (wall + 1.2, wall + 3.4, wall + 5.6):
            add_eggbox_tile(body, WALL_LEFT + 0.002, 1.92, col_z, 0.52, "foam-base", "foam-cone", normal_axis="+x", grid=3, depth=0.038)

        # Dress front wall behind cam_main so reverse.png looks like a proper band rehearsal room
        add_box(body, (WALL_LEFT, 0.0, fz - 0.015), (rc, WALL_TOP, fz), "wall")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.055), (rc, SKIRTING_Y, fz), "skirting")
        add_box(body, (WALL_LEFT, CORNICE_Y, fz - 0.14), (rc, CORNICE_Y + 0.14, fz), "beam")
        for fx in (-3.6, -3.0, -2.4, 2.4, 3.0, 3.6):
            for fy in (1.58, 2.18):
                add_eggbox_tile(body, fx, fy, fz - 0.016, 0.50, "foam-base", "foam-cone", normal_axis="-z", grid=3, depth=0.038)
        # Framed house-rules notice from Mr P. Ano on the front wall (visible in reverse.png)
        add_bevel_box(body, (-1.28, 1.66, fz - 0.055), (1.28, 2.52, fz - 0.018), "door-frame", bevel=0.008)
        add_box(body, (-1.20, 1.74, fz - 0.070), (1.20, 2.44, fz - 0.050), "paper")
        room.sign("front-notice-1", "MR P. ANO'S REHEARSAL ROOM", "ink", 0.12, (0.0, 2.22, fz - 0.078), turn=(0, 180, 0))
        room.sign("front-notice-2", "KEEP IT DOWN AFTER 10PM", "poster-red", 0.11, (0.0, 1.94, fz - 0.078), turn=(0, 180, 0))

    # --- 3. Back wall, timber beam, conduit, egg-box acoustic foam & wall hooks ---

    def back_wall_and_foam(self) -> None:
        wall, body = self.wall, self.body
        # Solid back wall slab
        add_box(body, (WALL_LEFT, 0.0, wall - 0.25), (RIGHT_CORNER + 0.22, WALL_TOP, wall), "wall")
        # Subtle worn plaster tone patches on the back wall so it never feels flat
        add_box(body, (-3.35, 0.20, wall), (-1.15, 3.35, wall + 0.006), "wall-patch")
        add_box(body, (1.10, 0.20, wall), (2.75, 3.35, wall + 0.006), "wall-patch")

        # Heavy dark timber ceiling beam & crown trim along top of back wall
        add_bevel_box(body, (WALL_LEFT, CORNICE_Y, wall), (RIGHT_CORNER, CORNICE_Y + 0.18, wall + 0.16), "beam", bevel=0.010)
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.055, wall), (RIGHT_CORNER, CORNICE_Y, wall + 0.068), "beam-trim")
        # Short timber ceiling rafters projecting forward slightly (no ceiling slab over floor)
        for rx in (-3.20, -0.10, 2.80):
            add_bevel_box(body, (rx - 0.09, CORNICE_Y + 0.02, wall + 0.12), (rx + 0.09, CORNICE_Y + 0.20, wall + 2.20), "beam", bevel=0.008)

        # Exposed steel electrical conduit pipe running horizontally near the top of the back wall
        add_tube(body, [(-4.80, 3.24, wall + 0.036), (RIGHT_CORNER - 0.04, 3.24, wall + 0.036)], 0.016, "conduit", sides=8)
        for cx in (-4.40, -2.50, -0.60, 1.30, 3.20):
            add_box(body, (cx - 0.025, 3.21, wall), (cx + 0.025, 3.27, wall + 0.056), "iron")
        # Vertical conduit drop down beside the shop door to a light switch
        add_tube(body, [(-3.30, 3.24, wall + 0.036), (-3.30, 1.24, wall + 0.036)], 0.013, "conduit", sides=8)
        add_bevel_box(body, (-3.36, 1.16, wall), (-3.24, 1.30, wall + 0.046), "paper", bevel=0.004)
        add_box(body, (-3.32, 1.21, wall + 0.044), (-3.28, 1.26, wall + 0.060), "iron")

        # Scuffed dark skirting along the back wall (broken cleanly at the shop door x = -4.48..-3.48)
        for sx0, sx1 in ((WALL_LEFT, -4.56), (-3.40, RIGHT_CORNER)):
            add_bevel_box(body, (sx0, 0.0, wall), (sx1, SKIRTING_Y, wall + 0.048), "skirting", bevel=0.006)

        # --- SCULPTED EGG-BOX ACOUSTIC FOAM PANELS ACROSS THE BACK WALL ---
        # 1) Upper-left cluster above the amps & setlist
        for idx, (tx, ty, tilt) in enumerate((
            (-3.04, 2.74, 0.0),
            (-2.50, 2.74, 0.0),
            (-1.96, 2.72, -3.5),  # slightly crooked tile for gritty indie-band charm!
            (-1.42, 2.74, 0.0),
            (-1.42, 2.18, 0.0),
        )):
            cone = "foam-cone" if idx % 2 == 0 else "foam-light"
            add_eggbox_tile(body, tx, ty, wall + 0.004, 0.48, "foam-base", cone, normal_axis="+z", grid=3, depth=0.044, tilt_deg=tilt)

        # 2) Hero center acoustic foam wall behind the drum riser (4 cols x 3 rows)
        for r in range(3):
            for c in range(4):
                tx = -0.82 + c * 0.55
                ty = 1.18 + r * 0.55
                cone = "foam-cone" if (r + c) % 2 == 0 else "foam-alt"
                tilt = 2.8 if (r == 2 and c == 3) else 0.0
                add_eggbox_tile(body, tx, ty, wall + 0.004, 0.50, "foam-base", cone, normal_axis="+z", grid=3, depth=0.046, tilt_deg=tilt)

        # 3) Right-center foam cluster above the keyboard
        for r in range(2):
            for c in range(2):
                tx = 1.54 + c * 0.55
                ty = 1.98 + r * 0.55
                cone = "foam-light" if (r + c) % 2 == 0 else "foam-cone"
                add_eggbox_tile(body, tx, ty, wall + 0.004, 0.49, "foam-base", cone, normal_axis="+z", grid=3, depth=0.044)

        # 4) Far-right foam cluster above the battered sofa
        for r in range(2):
            for c in range(3):
                tx = 3.04 + c * 0.54
                ty = 1.92 + r * 0.54
                cone = "foam-cone" if (r + c) % 2 == 0 else "foam-alt"
                tilt = -2.2 if (r == 0 and c == 1) else 0.0
                add_eggbox_tile(body, tx, ty, wall + 0.004, 0.48, "foam-base", cone, normal_axis="+z", grid=3, depth=0.044, tilt_deg=tilt)

        # Wall peg rack far left of the shop door holding spare coiled cables
        px, py = -4.86, 1.72
        add_bevel_box(body, (px - 0.16, py - 0.045, wall), (px + 0.16, py + 0.045, wall + 0.026), "beam-trim", bevel=0.005)
        for ox, col_c in ((-0.07, "cord"), (0.07, "strap-red")):
            add_lathe(body, px + ox, py, wall + 0.024, [(0.0, 0.014), (0.042, 0.010)], "brass", axis="z", sides=8)
            loop = [
                (px + ox + 0.075 * math.sin(2.0 * math.pi * i / 14), py - 0.15 + 0.15 * math.cos(2.0 * math.pi * i / 14), wall + 0.044)
                for i in range(15)
            ]
            add_tube(body, loop, 0.009, col_c, sides=6, cap_start=False, cap_end=False)

        # Two pinned gig flyers / chord scraps taped beside the setlist & keyboard
        for fx, fy, rot_z, accent in ((-3.00, 1.88, 3.8, "poster-violet"), (-1.42, 1.56, -4.2, "poster-teal"), (2.60, 2.38, 2.5, "poster-red")):
            add_box(body, (fx - 0.15, fy - 0.20, wall + 0.012), (fx + 0.15, fy + 0.20, wall + 0.020), "paper", rot_z_deg=rot_z)
            add_box(body, (fx - 0.11, fy + 0.02, wall + 0.018), (fx + 0.11, fy + 0.15, wall + 0.024), accent, rot_z_deg=rot_z)
            add_box(body, (fx - 0.10, fy - 0.08, wall + 0.018), (fx + 0.08, fy - 0.04, wall + 0.024), "ink", rot_z_deg=rot_z)
            add_box(body, (fx - 0.10, fy - 0.14, wall + 0.018), (fx + 0.04, fy - 0.11, wall + 0.024), "ink", rot_z_deg=rot_z)
            add_box(body, (fx - 0.045, fy + 0.175, wall + 0.020), (fx + 0.045, fy + 0.220, wall + 0.026), "tape", rot_z_deg=rot_z - 12.0)

    # --- 4. Small drum riser against center back wall (strictly z <= -2.70) ---

    def drum_riser(self) -> None:
        wall, body = self.wall, self.body
        x0, x1 = -0.96, 0.96
        z0, z1 = wall + 0.06, wall + 0.82  # -3.48 .. -2.72, completely behind z = -2.60!
        h = 0.18

        # Raised floor proxy just under the riser carpet top (contract: optional `floor_<name>`)
        riser_floor = self.room.body()
        riser_floor.plate([(x0 + 0.02, h - 0.005, z0 + 0.02), (x1 - 0.02, h - 0.005, z0 + 0.02), (x1 - 0.02, h - 0.005, z1 - 0.02), (x0 + 0.02, h - 0.005, z1 - 0.02)], "riser-carpet", UP)
        riser_floor.finish("floor_riser")

        # Main wooden riser platform carcass with dark steel corner edge guards
        add_bevel_box(body, (x0, 0.0, z0), (x1, h - 0.014, z1), "riser-wood", bevel=0.008)
        # Dark carpeted top deck
        add_bevel_box(body, (x0 + 0.018, h - 0.018, z0 + 0.018), (x1 - 0.018, h, z1 - 0.018), "riser-carpet", bevel=0.005)
        add_box(body, (x0 + 0.16, h - 0.002, z0 + 0.12), (x1 - 0.16, h + 0.004, z1 - 0.12), "riser-carpet-mid")
        # Front edge trim & warm gaffer-tape stage safety stripe
        add_box(body, (x0, h - 0.044, z1 - 0.004), (x1, h - 0.016, z1 + 0.012), "riser-trim")
        add_box(body, (x0 + 0.06, h - 0.036, z1 + 0.008), (x1 - 0.06, h - 0.022, z1 + 0.015), "riser-stripe")
        # Corner metal scuff brackets
        for cx in (x0, x1):
            bx0, bx1 = (cx - 0.008, cx + 0.068) if cx == x0 else (cx - 0.068, cx + 0.008)
            add_box(body, (bx0, 0.0, z1 - 0.068), (bx1, h + 0.004, z1 + 0.012), "iron")
        # Wooden bass-drum stopper cleat screwed onto the riser front carpet
        add_bevel_box(body, (-0.28, h, z1 - 0.18), (0.28, h + 0.036, z1 - 0.11), "riser-wood", bevel=0.005)
        # Pair of wooden drumsticks resting casually on the right side of the riser!
        add_tube(body, [(0.44, h + 0.010, z0 + 0.34), (0.76, h + 0.010, z0 + 0.44)], [0.009, 0.006], "drumstick", sides=7)
        add_ellipsoid(body, (0.77, h + 0.010, z0 + 0.443), (0.011, 0.009, 0.009), "drumstick", segs=8, rings=4)
        add_tube(body, [(0.48, h + 0.010, z0 + 0.48), (0.80, h + 0.010, z0 + 0.36)], [0.009, 0.006], "drumstick", sides=7)
        add_ellipsoid(body, (0.81, h + 0.010, z0 + 0.356), (0.011, 0.009, 0.009), "drumstick", segs=8, rings=4)

    # --- 5. Boom mic stand (between amps and drum riser, strictly behind z = -2.60) ---

    def mic_stand(self) -> None:
        body = self.body
        mx, mz = -1.30, -2.86
        # Heavy round cast-iron weighted base & brass collar
        add_lathe(body, mx, 0.0, mz, [(0.0, 0.175), (0.026, 0.168), (0.052, 0.052)], "iron", sides=14)
        add_lathe(body, mx, 0.0, mz, [(0.050, 0.034), (0.095, 0.022)], "brass", sides=10)
        # Vertical chrome telescoping pole + black clutch
        add_tube(body, [(mx, 0.06, mz), (mx, 1.38, mz)], 0.013, "chrome", sides=8)
        add_lathe(body, mx, 0.0, mz, [(0.86, 0.024), (0.94, 0.024)], "iron", sides=10)
        add_ellipsoid(body, (mx, 1.38, mz), (0.028, 0.028, 0.028), "iron", segs=8, rings=4)
        # Angled boom arm reaching slightly toward the center vocal spot
        b_back = (mx - 0.22, 1.24, mz - 0.10)
        b_tip = (mx + 0.30, 1.54, mz + 0.12)
        add_tube(body, [b_back, b_tip], 0.010, "chrome", sides=8)
        add_ellipsoid(body, b_back, (0.026, 0.026, 0.026), "brass", segs=8, rings=4)
        # Mic clip + classic silver vocal microphone with gold grille ring
        add_box(body, (b_tip[0] - 0.024, b_tip[1] - 0.018, b_tip[2] - 0.024), (b_tip[0] + 0.024, b_tip[1] + 0.036, b_tip[2] + 0.024), "iron")
        m_tail = (b_tip[0] - 0.055, b_tip[1] + 0.020, b_tip[2] - 0.022)
        m_head = (b_tip[0] + 0.080, b_tip[1] + 0.065, b_tip[2] + 0.042)
        add_tube(body, [m_tail, m_head], [0.015, 0.022], "iron", sides=9)
        add_ellipsoid(body, m_head, (0.040, 0.040, 0.040), "chrome", segs=12, rings=5)
        add_tube(body, [(m_head[0] - 0.008, m_head[1] - 0.005, m_head[2] - 0.005), (m_head[0] + 0.008, m_head[1] + 0.005, m_head[2] + 0.005)], 0.042, "brass", sides=10)

    # --- 6. Floor cables, gaffer-tape strips & multi-plug power strip ---

    def cables_and_power(self) -> None:
        wall, body = self.wall, self.body
        # 4-way cream power strip sitting on the floor beside the practice amps
        px, pz = -1.60, wall + 0.24
        add_bevel_box(body, (px - 0.16, 0.0, pz - 0.05), (px + 0.16, 0.036, pz + 0.05), "power-strip", bevel=0.005, rot_y_deg=14.0)
        for sx in (-0.09, -0.02, 0.05):
            add_box(body, (px + sx - 0.022, 0.032, pz - 0.022), (px + sx + 0.022, 0.042, pz + 0.022), "iron", rot_y_deg=14.0, pivot=(px, 0.0, pz))
        # Glowing red rocker switch on power strip
        add_box(body, (px + 0.105, 0.034, pz - 0.014), (px + 0.135, 0.044, pz + 0.014), "flame", rot_y_deg=14.0, pivot=(px, 0.0, pz))

        # Cable 1: XLR cord from mic stand snaking to the practice amps & power strip
        add_tube(
            body,
            [
                (-1.30, 0.016, -2.84),
                (-1.46, 0.012, -2.72),
                (-1.72, 0.012, -2.80),
                (-1.98, 0.012, -2.92),
                (-2.14, 0.014, -3.02),
            ],
            0.010,
            "cord",
            sides=6,
        )
        # Cable 2: Long snake cable running cleanly along the front edge of the drum riser (z <= -2.66)
        add_tube(
            body,
            [
                (-1.62, 0.012, -3.26),
                (-1.12, 0.012, -2.70),
                (-0.42, 0.011, -2.65),
                (0.36, 0.011, -2.67),
                (1.08, 0.012, -2.76),
                (1.48, 0.014, -3.04),
            ],
            0.011,
            "cord",
            sides=6,
        )
        # Silver gaffer-tape strips taping down the cables across the floorboards
        for gx, gz, rot_y in ((-1.10, -2.70, 22.0), (-0.10, -2.66, -6.0), (0.88, -2.72, -18.0)):
            add_box(body, (gx - 0.09, 0.003, gz - 0.026), (gx + 0.09, 0.008, gz + 0.026), "gaffer", rot_y_deg=rot_y)

        # Cable 3: Coiled spare instrument cable lying casually beside the sofa / keyboard corner
        cx, cz = 2.66, -2.78
        coil = [(cx + 0.14 * math.cos(a), 0.013, cz + 0.12 * math.sin(a)) for a in (2.0 * math.pi * i / 14 for i in range(15))]
        add_tube(body, coil, 0.009, "cord", sides=6, cap_start=False, cap_end=False)

    # --- 7. Bare hanging bulb + warm dusk string of lights overhead ---

    def lighting(self) -> None:
        wall, body = self.wall, self.body
        # Bare filament bulb hanging on a braided cord from the central ceiling rafter
        bx, bz = -0.08, -1.86
        bulb_y = 2.84
        add_tube(body, [(bx, CORNICE_Y + 0.04, bz), (bx, bulb_y + 0.11, bz)], 0.008, "cord", sides=6)
        add_lathe(body, bx, bulb_y + 0.055, bz, [(0.0, 0.022), (0.038, 0.026), (0.062, 0.018)], "brass", sides=10)
        add_ellipsoid(body, (bx, bulb_y, bz), (0.048, 0.062, 0.048), "bulb", segs=12, rings=6)

        # Two catenary swags of warm string lights draped across the upper back wall
        z_wire = wall + 0.12
        for x_start, x_end, y_anchor, sag, count in (
            (-4.65, -0.08, 3.44, 0.36, 6),
            (-0.08, 4.55, 3.44, 0.36, 6),
        ):
            steps = 16
            pts: list[Point] = []
            for i in range(steps + 1):
                u = i / steps
                x = x_start + (x_end - x_start) * u
                y = y_anchor - sag * 4.0 * u * (1.0 - u)
                pts.append((x, y, z_wire))
            add_tube(body, pts, 0.007, "cord", sides=5)
            # Warm glowing bulbs spaced evenly along each swag
            for k in range(1, count + 1):
                u = k / (count + 1)
                lx = x_start + (x_end - x_start) * u
                ly = y_anchor - sag * 4.0 * u * (1.0 - u)
                add_lathe(body, lx, ly - 0.022, z_wire, [(0.0, 0.012), (0.024, 0.011)], "iron", sides=7)
                add_ellipsoid(body, (lx, ly - 0.054, z_wire), (0.028, 0.036, 0.028), "bulb", segs=10, rings=5)

    # --- 8. Door back to the music shop (`hit_door`, `leaf_door`, `spawn_door`) ---

    def shop_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.48, -3.48
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01
        y_head_in = 2.22
        y_head_top = 2.34

        # Stepped dark timber architrave & plinth blocks (fixed when leaf_door swings)
        for xl, xr in ((x0 - 0.10, x0 + 0.02), (x1 - 0.02, x1 + 0.10)):
            add_bevel_box(door, (xl, 0.0, z - 0.02), (xr, 0.24, z + 0.088), "door-frame", bevel=0.006)
            add_bevel_box(door, (xl, 0.24, z - 0.02), (xr, y_head_in, z + 0.080), "door-frame", bevel=0.006)
        add_bevel_box(door, (x0 - 0.12, y_head_in, z - 0.02), (x1 + 0.12, y_head_top, z + 0.095), "door-frame", bevel=0.008)
        # Bevelled threshold sill
        add_bevel_box(door, (x0 + 0.02, 0.0, z - 0.01), (x1 - 0.02, 0.024, z + 0.068), "skirting", bevel=0.004)

        # Solid heritage green door leaf (matches the music shop's back door!)
        lx0, lx1 = x0 + 0.024, x1 - 0.024
        z_leaf = z + 0.048
        add_bevel_box(door, (lx0, 0.026, z), (lx1, y_head_in - 0.006, z_leaf), "door-green", bevel=0.004)

        # Recessed lower fielded panel + upper acoustic foam soundproofing pad taped onto the door leaf!
        add_bevel_box(door, (lx0 + 0.11, 0.22, z_leaf - 0.002), (lx1 - 0.11, 0.94, z_leaf + 0.014), "door-trim", bevel=0.004)
        add_bevel_box(door, (lx0 + 0.15, 0.26, z_leaf + 0.008), (lx1 - 0.15, 0.90, z_leaf + 0.022), "door-panel", bevel=0.008)
        # Acoustic foam soundproofing squares stuck to upper half of door leaf (swings with leaf!)
        add_eggbox_tile(door, mx - 0.19, 1.44, z_leaf, 0.34, "foam-base", "foam-cone", normal_axis="+z", grid=2, depth=0.028)
        add_eggbox_tile(door, mx + 0.19, 1.44, z_leaf, 0.34, "foam-base", "foam-alt", normal_axis="+z", grid=2, depth=0.028)
        add_eggbox_tile(door, mx - 0.19, 1.82, z_leaf, 0.34, "foam-base", "foam-alt", normal_axis="+z", grid=2, depth=0.028)
        add_eggbox_tile(door, mx + 0.19, 1.82, z_leaf, 0.34, "foam-base", "foam-cone", normal_axis="+z", grid=2, depth=0.028)

        # Brass kickplate & lever handle on right stile (hinge on left)
        add_box(door, (lx0 + 0.04, 0.036, z_leaf - 0.001), (lx1 - 0.04, 0.145, z_leaf + 0.008), "brass")
        hx, hy = lx1 - 0.095, 1.04
        add_bevel_box(door, (hx - 0.022, hy - 0.085, z_leaf - 0.001), (hx + 0.022, hy + 0.085, z_leaf + 0.012), "brass", bevel=0.003)
        add_tube(door, [(hx, hy + 0.02, z_leaf + 0.010), (hx, hy + 0.02, z_leaf + 0.056), (hx - 0.095, hy + 0.02, z_leaf + 0.056)], [0.011, 0.011, 0.009], "brass", sides=8)

        # Framed "SHOP" plaque above the lintel (fixed on wall, picked with hit_door)
        py0, py1 = y_head_top + 0.06, y_head_top + 0.28
        add_bevel_box(door, (mx - 0.30, py0, z - 0.01), (mx + 0.30, py1, z + 0.036), "door-frame", bevel=0.005)
        add_box(door, (mx - 0.26, py0 + 0.03, z + 0.028), (mx + 0.26, py1 - 0.03, z + 0.044), "iron")
        plaque = self.room.sign("door-sign", "SHOP", "sign-gold", 0.125, (mx, 0.5 * (py0 + py1), z + 0.049), spacing=1.22)

        door_obj = door.finish("door")
        self.room.hotspot("door", door_obj, plaque, strict=False)
        self.room.leaf(door_obj, ["door-green"], top=y_head_in, beyond="warm")

    # --- 9. Two practice amps (`hit_amps`) ---

    def practice_amps(self) -> None:
        wall = self.wall
        amps = self.room.body()

        # Left practice amp: battered mid-sized dark tolex combo amp (x = -3.08..-2.40, z = wall+0.08..wall+0.48)
        self._combo_amp(
            amps,
            cx=-2.74,
            cz=wall + 0.28,
            w=0.66,
            h=0.62,
            d=0.38,
            cab_part="amp",
            grille_part="amp-grille",
            speakers=1,
            knobs=5,
            rot_y_deg=4.0,
            with_strap=True,
        )

        # Right practice amp: smaller vintage tweed combo angled slightly toward the room
        self._combo_amp(
            amps,
            cx=-2.02,
            cz=wall + 0.30,
            w=0.52,
            h=0.46,
            d=0.32,
            cab_part="amp-tweed",
            grille_part="amp-grille-warm",
            speakers=1,
            knobs=4,
            rot_y_deg=-10.0,
            with_strap=False,
        )

        self.room.hotspot("amps", amps.finish("amps"), strict=False)

    def _combo_amp(
        self,
        body: Body,
        *,
        cx: float,
        cz: float,
        w: float,
        h: float,
        d: float,
        cab_part: str,
        grille_part: str,
        speakers: int,
        knobs: int,
        rot_y_deg: float,
        with_strap: bool,
    ) -> None:
        hw, hd = w * 0.5, d * 0.5
        piv = (cx, 0.0, cz)
        foot_h = 0.024
        y0, y1 = foot_h, h
        x0, x1 = cx - hw, cx + hw
        z0, z1 = cz - hd, cz + hd

        # Four rubber feet
        for fx in (x0 + 0.06, x1 - 0.06):
            for fz in (z0 + 0.05, z1 - 0.05):
                px, _, pz = _rot_pt((fx, 0.0, fz), piv, rot_y_deg=rot_y_deg)
                add_lathe(body, px, 0.0, pz, [(0.0, 0.026), (foot_h + 0.004, 0.022)], "iron", sides=8)

        # Rounded-edge tolex/tweed cabinet shell
        add_bevel_box(body, (x0, y0, z0), (x1, y1, z1), cab_part, bevel=0.020, segs=2, smooth=True, rot_y_deg=rot_y_deg, pivot=piv)

        # Chrome corner protector caps on front four corners
        for sx in (x0 + 0.016, x1 - 0.016):
            for sy in (y0 + 0.016, y1 - 0.016):
                add_bevel_box(body, (sx - 0.018, sy - 0.018, z1 - 0.024), (sx + 0.018, sy + 0.018, z1 + 0.008), "chrome", bevel=0.005, rot_y_deg=rot_y_deg, pivot=piv)

        # Cream piping border & recessed woven speaker grille
        rim = 0.042
        panel_h = 0.095
        g_top = y1 - rim - panel_h
        g_bot = y0 + rim
        add_box(body, (x0 + rim - 0.012, g_bot - 0.012, z1 - 0.004), (x1 - rim + 0.012, g_top + 0.012, z1 + 0.008), "amp-trim", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (x0 + rim, g_bot, z1), (x1 - rim, g_top, z1 + 0.012), grille_part, rot_y_deg=rot_y_deg, pivot=piv)

        # Sculpted speaker cone visible behind grille + gold badge
        sp_y = 0.5 * (g_bot + g_top)
        sp_r = 0.38 * min((x1 - x0 - 2.0 * rim), (g_top - g_bot))
        s_pos = _rot_pt((cx, sp_y, z1 + 0.013), piv, rot_y_deg=rot_y_deg)
        add_lathe(body, s_pos[0], s_pos[1], s_pos[2], [(0.0, sp_r), (0.004, sp_r * 0.90), (0.008, sp_r * 0.30), (0.012, 0.0)], "amp", axis="z", sides=14)
        add_box(body, (cx - 0.075, g_top - 0.044, z1 + 0.010), (cx + 0.075, g_top - 0.018, z1 + 0.018), "sign-gold", rot_y_deg=rot_y_deg, pivot=piv)

        # Brushed top control strip with glowing red pilot jewel & turned knobs
        p_bot, p_top = g_top + 0.022, y1 - rim + 0.006
        p_mid = 0.5 * (p_bot + p_top)
        add_box(body, (x0 + rim, p_bot, z1 - 0.002), (x1 - rim, p_top, z1 + 0.010), "amp-trim", rot_y_deg=rot_y_deg, pivot=piv)
        j_pos = _rot_pt((x0 + rim + 0.032, p_mid, z1 + 0.013), piv, rot_y_deg=rot_y_deg)
        add_ellipsoid(body, j_pos, (0.012, 0.012, 0.012), "flame", segs=8, rings=4)
        k_start, k_end = x0 + rim + 0.095, x1 - rim - 0.042
        for i in range(knobs):
            kx = k_start + (k_end - k_start) * i / max(1, knobs - 1)
            k_pos = _rot_pt((kx, p_mid, z1 + 0.010), piv, rot_y_deg=rot_y_deg)
            add_lathe(body, k_pos[0], k_pos[1], k_pos[2], [(0.0, 0.016), (0.018, 0.012)], "iron", axis="z", sides=8)
            add_lathe(body, k_pos[0], k_pos[1], k_pos[2] + 0.017, [(0.0, 0.011), (0.005, 0.0)], "knob", axis="z", sides=8)

        # Curved top leather carry strap
        h_pts = [_rot_pt((cx + dx, y1 + dy, cz), piv, rot_y_deg=rot_y_deg) for dx, dy in ((-0.11, 0.005), (-0.08, 0.038), (0.0, 0.046), (0.08, 0.038), (0.11, 0.005))]
        add_tube(body, h_pts, 0.012, "iron", sides=6)
        if with_strap:
            # Red woven guitar strap draped casually over the left edge of the main practice amp
            add_bevel_box(body, (x0 + 0.06, y1, cz - 0.07), (x0 + 0.24, y1 + 0.034, cz + 0.08), "strap-red", bevel=0.008, rot_y_deg=rot_y_deg + 16.0, pivot=piv)

    # --- 10. Setlist taped to the wall (`hit_setlist`) ---

    def wall_setlist(self) -> None:
        wall = self.wall
        sl = self.room.body()
        cx, cy = -2.38, 1.84
        w, h = 0.54, 0.68
        hw, hh = w * 0.5, h * 0.5
        z = wall + 0.016
        tilt = -2.6
        piv = (cx, cy, z)

        # Cream paper sheet slightly curled/proud off the back wall
        add_bevel_box(sl, (cx - hw, cy - hh, z), (cx + hw, cy + hh, z + 0.016), "paper-cream", bevel=0.004, rot_z_deg=tilt, pivot=piv)
        # Four diagonal masking-tape strips holding the corners to the wall
        for tx, ty, rot_t in (
            (cx - hw + 0.03, cy + hh - 0.01, -32.0),
            (cx + hw - 0.03, cy + hh - 0.01, 28.0),
            (cx - hw + 0.03, cy - hh + 0.01, 34.0),
            (cx + hw - 0.03, cy - hh + 0.01, -26.0),
        ):
            add_box(sl, (tx - 0.075, ty - 0.024, z + 0.013), (tx + 0.075, ty + 0.024, z + 0.022), "tape", rot_z_deg=rot_t + tilt)

        # Red Sharpie underline rule beneath "SETLIST"
        add_box(sl, (cx - hw + 0.055, cy + hh - 0.165, z + 0.016), (cx + hw - 0.055, cy + hh - 0.145, z + 0.024), "poster-red", rot_z_deg=tilt, pivot=piv)

        # Hand-scrawled numbered song lines (dark ink bars, plus red star highlight on the latest song!)
        line_specs = (
            (0.11, 0.34, "ink", False),
            (0.01, 0.38, "ink", False),
            (-0.09, 0.28, "ink", False),
            (-0.19, 0.36, "poster-red", True),
            (-0.27, 0.24, "ink", False),
        )
        for dy, lw, col, starred in line_specs:
            # Bullet dot
            add_box(sl, (cx - hw + 0.062, cy + dy - 0.013, z + 0.016), (cx - hw + 0.088, cy + dy + 0.013, z + 0.024), col, rot_z_deg=tilt, pivot=piv)
            # Song title scribble bar
            add_box(sl, (cx - hw + 0.112, cy + dy - 0.012, z + 0.016), (cx - hw + 0.112 + lw, cy + dy + 0.014, z + 0.024), col, rot_z_deg=tilt, pivot=piv)
            if starred:
                # Bold gold/red highlight tab beside the newest song
                add_box(sl, (cx + hw - 0.095, cy + dy - 0.022, z + 0.018), (cx + hw - 0.048, cy + dy + 0.024, z + 0.026), "poster-red", rot_z_deg=tilt + 18.0, pivot=piv)

        # Bebas Neue header lettering: "SETLIST"
        title = self.room.sign(
            "setlist-title",
            "SETLIST",
            "ink",
            0.095,
            (cx, cy + hh - 0.088, z + 0.026),
            turn=(0.0, 0.0, tilt),
            spacing=1.14,
        )
        self.room.hotspot("setlist", sl.finish("setlist"), title, strict=False)

    # --- 11. Keyboard on a stand (`hit_keyboard`) ---

    def keyboard_on_stand(self) -> None:
        wall = self.wall
        kb = self.room.body()
        cx, cz = 1.84, wall + 0.38  # z ≈ -3.16, cleanly behind z = -2.60!
        yaw = -7.0
        piv = (cx, 0.0, cz)
        stand_h = 0.78
        w = 1.12
        d = 0.36
        hw, hd = w * 0.5, d * 0.5

        def rp(x: float, y: float, z: float) -> Point:
            return _rot_pt((x, y, z), piv, rot_y_deg=yaw)

        # Sturdy tubular black steel X-brace keyboard stand
        for z_off in (-0.11, 0.11):
            add_tube(kb, [rp(cx - 0.38, 0.02, cz + z_off), rp(cx + 0.34, stand_h, cz + z_off)], 0.018, "iron", sides=8)
            add_tube(kb, [rp(cx + 0.38, 0.02, cz + z_off), rp(cx - 0.34, stand_h, cz + z_off)], 0.018, "iron", sides=8)
        # Central locking hub & rubber floor feet / top support bars
        add_tube(kb, [rp(cx, 0.40, cz - 0.14), rp(cx, 0.40, cz + 0.14)], 0.028, "chrome", sides=8)
        for sx in (-0.38, 0.38):
            add_tube(kb, [rp(cx + sx, 0.02, cz - 0.22), rp(cx + sx, 0.02, cz + 0.22)], 0.020, "iron", sides=8)
        for sx in (-0.34, 0.34):
            add_tube(kb, [rp(cx + sx, stand_h, cz - 0.17), rp(cx + sx, stand_h, cz + 0.17)], 0.018, "iron", sides=8)

        # Sculpted stepped stage keyboard resting on stand_h, tilted gently forward (+8 deg)
        # so cam_main sees the crisp white/black keys, glowing teal LCD and control deck clearly!
        y0 = stand_h + 0.01
        y_back = stand_h + 0.155
        y_tray = stand_h + 0.072
        kb_piv = (cx, y0, cz)
        tilt_kb = 8.0

        def kpt(x: float, y: float, z: float) -> Point:
            p = _rot_pt((x, y, z), kb_piv, rot_x_deg=tilt_kb)
            return _rot_pt(p, piv, rot_y_deg=yaw)

        # Lower keybed base tray + taller rear control-deck housing (stepped synth silhouette!)
        add_bevel_box(kb, (cx - hw, y0, cz - hd), (cx + hw, y_tray, cz + hd), "kb-body", bevel=0.010, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        add_bevel_box(kb, (cx - hw, y_tray - 0.015, cz - hd), (cx + hw, y_back, cz - 0.01), "kb-body", bevel=0.012, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        # Warm mahogany wood side end-cheeks (classic indie synth look!)
        add_bevel_box(kb, (cx - hw - 0.036, y0 - 0.006, cz - hd - 0.008), (cx - hw + 0.010, y_back + 0.014, cz + hd + 0.008), "kb-cheek", bevel=0.008, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        add_bevel_box(kb, (cx + hw - 0.010, y0 - 0.006, cz - hd - 0.008), (cx + hw + 0.036, y_back + 0.014, cz + hd + 0.008), "kb-cheek", bevel=0.008, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)

        # Exposed white keybed (21 white keys spanning 3 octaves across the open front half!)
        kx0, kx1 = cx - hw + 0.11, cx + hw - 0.05
        key_y0, key_y1 = y_tray - 0.004, y_tray + 0.038
        kz0, kz1 = cz - 0.012, cz + hd - 0.010
        add_box(kb, (kx0, key_y0, kz0), (kx1, key_y1, kz1), "kb-white", rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        # Black sharp/flat keys in authentic 2-3-2-3-2 piano octave groupings
        n_white = 21
        kw = (kx1 - kx0) / n_white
        black_pattern = {0, 1, 3, 4, 5}
        for i in range(n_white - 1):
            if (i % 7) in black_pattern:
                bx = kx0 + (i + 1) * kw
                add_box(
                    kb,
                    (bx - kw * 0.28, key_y1 - 0.002, kz0 + 0.004),
                    (bx + kw * 0.28, key_y1 + 0.024, kz0 + (kz1 - kz0) * 0.62),
                    "kb-black",
                    rot_x_deg=tilt_kb,
                    rot_y_deg=yaw,
                    pivot=kb_piv,
                )

        # Pitch/mod wheels on left cheek + glowing teal LCD screen + faders on upper control deck
        for wx in (cx - hw + 0.040, cx - hw + 0.074):
            add_bevel_box(kb, (wx - 0.010, y_tray + 0.006, cz + 0.02), (wx + 0.010, y_tray + 0.044, cz + 0.11), "iron", bevel=0.004, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        add_box(kb, (cx - 0.14, y_back - 0.004, cz - hd + 0.05), (cx + 0.12, y_back + 0.012, cz - 0.03), "screen-glow", rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        for sx in (-0.36, -0.30, -0.24, 0.22, 0.28, 0.34, 0.40):
            add_box(kb, (cx + sx - 0.012, y_back, cz - hd + 0.06), (cx + sx + 0.012, y_back + 0.022, cz - hd + 0.12), "knob", rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)

        # Wire music rest rising from the back of the keyboard holding a tilted chord sheet
        add_tube(kb, [kpt(cx - 0.18, y_back, cz - hd + 0.03), kpt(cx - 0.18, y_back + 0.24, cz - hd - 0.03), kpt(cx + 0.18, y_back + 0.24, cz - hd - 0.03), kpt(cx + 0.18, y_back, cz - hd + 0.03)], 0.006, "chrome", sides=6)
        sheet_piv = kpt(cx, y_back + 0.01, cz - hd + 0.02)
        add_box(kb, (cx - 0.21, y_back + 0.01, cz - hd + 0.01), (cx + 0.21, y_back + 0.27, cz - hd + 0.024), "paper-cream", rot_x_deg=-10.0, rot_y_deg=yaw, pivot=sheet_piv)
        add_box(kb, (cx - 0.16, y_back + 0.17, cz - hd + 0.022), (cx + 0.12, y_back + 0.19, cz - hd + 0.030), "ink", rot_x_deg=-10.0, rot_y_deg=yaw, pivot=sheet_piv)
        add_box(kb, (cx - 0.16, y_back + 0.11, cz - hd + 0.022), (cx + 0.15, y_back + 0.13, cz - hd + 0.030), "ink", rot_x_deg=-10.0, rot_y_deg=yaw, pivot=sheet_piv)

        # Sustain pedal on the floor under the stand
        add_bevel_box(kb, (cx + 0.04, 0.0, cz + 0.04), (cx + 0.16, 0.036, cz + 0.20), "iron", bevel=0.005, rot_y_deg=yaw + 8.0, pivot=piv)
        add_box(kb, (cx + 0.07, 0.026, cz + 0.14), (cx + 0.13, 0.042, cz + 0.26), "chrome", rot_x_deg=-12.0, rot_y_deg=yaw + 8.0, pivot=piv)

        self.room.hotspot("keyboard", kb.finish("keyboard"), strict=False)

    # --- 12. Battered sofa (`hit_sofa`, `seat_sofa`) tucked in the back-right corner ---

    def battered_sofa(self) -> None:
        wall = self.wall
        sf = self.room.body()
        # Tucked neatly in the right corner (x ≈ 2.80..4.46, z ≈ -3.26..-2.28),
        # completely clear of the open band floor (x -2.5..2.5, z -2.6..-1.0)!
        cx, cz = 3.64, wall + 0.68  # z ≈ -2.86
        yaw = -16.0
        piv = (cx, 0.0, cz)
        w = 1.66
        d = 0.82
        hw, hd = w * 0.5, d * 0.5
        leg_h = 0.14
        base_top = 0.30
        seat_y = 0.45

        def rp(x: float, y: float, z: float) -> Point:
            return _rot_pt((x, y, z), piv, rot_y_deg=yaw)

        # Four short splayed tapered wooden sofa legs
        for sx in (-hw + 0.10, hw - 0.10):
            for sz in (-hd + 0.10, hd - 0.10):
                p_top = rp(cx + sx, leg_h + 0.02, cz + sz)
                p_bot = rp(cx + sx * 1.04, 0.0, cz + sz * 1.06)
                add_tube(sf, [p_bot, p_top], [0.024, 0.034], "sofa-wood", sides=8)

        # Lower wooden plinth & upholstered sofa deck frame
        add_bevel_box(sf, (cx - hw + 0.02, leg_h, cz - hd + 0.02), (cx + hw - 0.02, base_top, cz + hd - 0.02), "sofa-shade", bevel=0.016, rot_y_deg=yaw, pivot=piv)
        add_box(sf, (cx - hw + 0.04, leg_h - 0.01, cz - hd + 0.04), (cx + hw - 0.04, leg_h + 0.036, cz + hd - 0.04), "sofa-wood", rot_y_deg=yaw, pivot=piv)

        # Solid back shell
        add_bevel_box(sf, (cx - hw + 0.02, base_top - 0.02, cz - hd), (cx + hw - 0.02, 0.88, cz - hd + 0.22), "sofa", bevel=0.028, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)

        # Two sagging, slightly asymmetric seat cushions (lived-in battered silhouette!)
        add_bevel_box(sf, (cx - hw + 0.17, base_top - 0.01, cz - hd + 0.18), (cx - 0.01, seat_y + 0.01, cz + hd + 0.02), "sofa-cushion", bevel=0.036, segs=2, smooth=True, rot_z_deg=-1.8, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(sf, (cx + 0.01, base_top - 0.01, cz - hd + 0.18), (cx + hw - 0.17, seat_y - 0.015, cz + hd + 0.01), "sofa-cushion-worn", bevel=0.036, segs=2, smooth=True, rot_z_deg=2.2, rot_y_deg=yaw, pivot=piv)

        # Two lumpy backrest cushions with tuft buttons
        for bx0, bx1, col_b, tilt_b in (
            (cx - hw + 0.18, cx - 0.02, "sofa-cushion-worn", 1.5),
            (cx + 0.02, cx + hw - 0.18, "sofa-cushion", -2.2),
        ):
            add_bevel_box(sf, (bx0, seat_y - 0.03, cz - hd + 0.16), (bx1, 0.90, cz - hd + 0.36), col_b, bevel=0.040, segs=2, smooth=True, rot_x_deg=-10.0, rot_z_deg=tilt_b, rot_y_deg=yaw, pivot=piv)
            bm_x = 0.5 * (bx0 + bx1)
            for tx in (bm_x - 0.14, bm_x + 0.14):
                tp = rp(tx, 0.68, cz - hd + 0.35)
                add_ellipsoid(sf, tp, (0.018, 0.018, 0.012), "sofa-shade", segs=8, rings=4)

        # Chunky rounded left & right armrests
        add_bevel_box(sf, (cx - hw, base_top - 0.04, cz - hd + 0.02), (cx - hw + 0.19, 0.66, cz + hd - 0.01), "sofa", bevel=0.034, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(sf, (cx + hw - 0.19, base_top - 0.04, cz - hd + 0.02), (cx + hw, 0.66, cz + hd - 0.01), "sofa-shade", bevel=0.034, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)

        # Signature SILVER GAFFER-TAPE PATCHES wrapped snugly over a tear on the left armrest!
        add_box(sf, (cx - hw + 0.02, 0.654, cz + 0.04), (cx - hw + 0.17, 0.668, cz + 0.16), "gaffer", rot_y_deg=yaw, pivot=piv)
        add_box(sf, (cx - hw - 0.006, 0.56, cz + 0.04), (cx - hw + 0.016, 0.654, cz + 0.16), "gaffer", rot_y_deg=yaw, pivot=piv)
        add_box(sf, (cx - hw + 0.03, 0.656, cz + 0.12), (cx - hw + 0.16, 0.672, cz + 0.22), "gaffer", rot_y_deg=yaw, pivot=piv)

        # Slumped ochre & teal throw cushion resting clearly in the right corner of the sofa!
        add_bevel_box(
            sf,
            (cx + hw - 0.54, seat_y + 0.01, cz - hd + 0.34),
            (cx + hw - 0.21, seat_y + 0.30, cz - hd + 0.52),
            "pillow-ochre",
            bevel=0.042,
            segs=2,
            smooth=True,
            rot_x_deg=-12.0,
            rot_z_deg=-14.0,
            rot_y_deg=yaw,
            pivot=piv,
        )
        add_box(
            sf,
            (cx + hw - 0.50, seat_y + 0.12, cz - hd + 0.49),
            (cx + hw - 0.25, seat_y + 0.20, cz - hd + 0.535),
            "pillow-teal",
            rot_x_deg=-12.0,
            rot_z_deg=-14.0,
            rot_y_deg=yaw,
            pivot=piv,
        )

        # `seat_sofa` empty at front-centre edge of seat cushion, facing forward-left into the room
        seat_pt = rp(cx, seat_y + 0.01, cz + hd + 0.01)
        self.room.seat("sofa", seat_pt, facing=yaw, kind="bench")
        self.room.hotspot("sofa", sf.finish("sofa"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("rehearsal-room", COLOURS, content=DEFAULT_CONTENT)
    rehearsal = RehearsalRoom(room)
    rehearsal.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
