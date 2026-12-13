"""Starchy & Husk's office (`scene/detectives-office`), Act 3 ("Framed"): a shabby, cramped
detectives' office over a closed shop in a bad part of town, where Paws (in disguise) hires the
broke detectives and later sleeps on the battered sofa before Bark Anthony's show.

Layout (in metres, roughly the size of the Mayor's office, one view, no follow camera):
- Left back wall: entrance door (`hit_door`, `leaf_door`, `spawn_door`) with frosted corridor glass
  lettered in Bebas Neue: "STARCHY & HUSK · INVESTIGATIONS", beside a vintage wooden hat stand with
  a spare fedora, draped coat and umbrella.
- Center-left back wall: cork case board (`hit_case-board`), empty until the clues go up: each
  clue's photo is its own part (`hit_board-<clue>`), and the red string (`hit_board-string`),
  which the content shows as Paws finds them, mounted above a battered leather sofa
  (`hit_sofa`, `seat_sofa` with `kind: "bench"`) patched with gaffer tape and a rumpled blanket.
- Center-right back wall: tall office window (`hit_window`) with crooked venetian blinds, warm
  amber streetlight shining through the slats, and a dusk tenement skyline beyond, over an old
  cast-iron radiator.
- Right-center: Starchy's cluttered wooden desk (`hit_desk`) with an articulated glowing desk lamp,
  rotary phone, overflowing case folders, mug and takeaway boxes with chopsticks, plus a wooden
  swivel chair tucked behind it.
- Far right: dented steel filing cabinets (`hit_filing-cabinet`) with a jammed open drawer
  overflowing with manila folders, stacked takeaway boxes and a crooked "LICENSED P.I." frame.
- Shabby room shell: peeling striped wallpaper with exposed damp plaster patches, worn dark
  floorboards, a threadbare rug, and closed-set side and front walls (`Room.shell` + `Room.dress`,
  #232) so close-ups and reverse views show zero void.

    blender -b --factory-startup --python art/blender/detectives-office.py -- \\
        --out frontend/public/models/scenes/detectives-office.glb \\
        [--previews docs/screenshots/blender/detectives-office]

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

# Indie-dusk shabby noir palette (docs/design/STYLE.md).
# Glow materials (`door-glass`, `window-glow`, `bulb`, `lamp-amber`) match look.ts GLOW_MATERIALS.
COLOURS = {
    # Worn floorboards & threadbare rug
    "boards": "#433630",
    "boards-alt": "#4D3E37",
    "board-seams": "#2E2420",
    "mat": "#3C383F",
    "rug-base": "#5E3734",
    "rug-border": "#845C42",
    "rug-accent": "#3B4E5C",
    "rug-fringe": "#BFB39B",
    # Peeling wallpaper, damp plaster & dark woodwork
    "wall": "#706B5A",
    "wall-stripe": "#646051",
    "wall-peel": "#8C846E",
    "plaster": "#5C5653",
    "plaster-dark": "#4D4848",
    "wainscot": "#3E302A",
    "wainscot-panel": "#312521",
    "rail": "#543E32",
    "skirting": "#2E221E",
    "cornice": "#2A1C1A",
    "cornice-mid": "#46362E",
    # Entrance door & frosted corridor glass
    "door-frame": "#2A1C1A",
    "door-wood": "#4F382B",
    "door-panel": "#3B2920",
    "door-trim": "#654939",
    "door-glass": "#DFC186",  # self-lit glow: backlit frosted hallway glass
    "ink": "#241B1A",
    "brass": "#C9A86A",
    "iron": "#2F2D35",
    "chrome": "#8E8B98",
    # Cork case board, photos, notes & red string
    "cork": "#9E7750",
    "cork-dark": "#876342",
    "paper": "#D9CDB4",
    "paper-cream": "#E8E4DC",
    "paper-manila": "#C9AE7C",
    "poster-red": "#C8483B",
    "pin-gold": "#E3C58A",
    "pin-teal": "#5FA39A",
    "photo-dark": "#3A3C46",
    "photo-mid": "#5E5A62",
    "photo-sky": "#4A5670",
    # Battered sofa, gaffer tape & sleep blanket
    "sofa-leather": "#6E3B35",
    "sofa-dark": "#4F2A26",
    "sofa-worn": "#82493F",
    "sofa-tape": "#7B7880",
    "blanket": "#4A627A",
    "blanket-stripe": "#C99A54",
    "pillow": "#CFC3AB",
    # Window, venetian blinds & dusk tenement skyline
    "dusk-sky": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "skyline": "#38384A",
    "skyline-far": "#514F66",
    "window-glow": "#E8B566",  # self-lit glow: amber streetlight through blinds
    "blind-slat": "#C6BBA4",
    "blind-box": "#7B7265",
    "cord": "#26272E",
    # Starchy's desk, flickering lamp & office clutter
    "desk-wood": "#6E4628",
    "desk-top": "#5A3821",
    "desk-dark": "#442B1B",
    "desk-blotter": "#2F4A36",
    "lamp-shade": "#3A5F52",
    "bulb": "#FFE3A0",  # self-lit glow: flickering desk lamp bulb
    "lamp-amber": "#E6B86A",  # self-lit glow: warm light pool / lamp glow
    "chair-wood": "#5C3C26",
    "chair-pad": "#4E3A34",
    # Filing cabinets
    "cabinet-metal": "#56615E",
    "cabinet-dark": "#3E4745",
    "cabinet-drawer": "#64716D",
    # Hat stand, takeaway boxes & accents
    "hat-felt": "#444450",
    "hat-band": "#2A2A32",
    "coat-tan": "#B8A488",
    "coat-shade": "#9B886E",
    "umbrella": "#2E3A52",
    "takeaway-box": "#E6E0D2",
    "takeaway-red": "#C8483B",
    "chopstick": "#B88B54",
    "mug": "#C8483B",
    "coffee": "#2E1E18",
    "book-teal": "#5FA39A",
    "book-violet": "#8A7FA8",
    "book-red": "#C8483B",
    "book-ochre": "#C99A54",
    "leaf": "#3E5E44",
}

#: Fallback layout metadata used until Annie exports frontend/src/content/rooms/detectives-office.json.
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/detectives-office",
    "label": "PUNLAND · STARCHY & HUSK'S OFFICE",
    "place": {"verb": "In", "name": "Starchy & Husk's office"},
    "start": {"x": -0.25, "z": -0.55},
    "walkable": [
        {"x": -3.85, "z": -2.35},
        {"x": -0.35, "z": -2.35},
        {"x": 0.45, "z": -1.65},
        {"x": 2.95, "z": -1.65},
        {"x": 3.85, "z": -2.35},
        {"x": 3.45, "z": 0.0},
        {"x": -3.45, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.55, "z": -2.15}},
        {"id": "case-board", "target": {"node": "case-board"}, "walkTo": {"x": -1.45, "z": -2.15}},
        {"id": "sofa", "target": {"node": "sofa"}, "walkTo": {"x": -1.45, "z": -2.05}},
        {"id": "window", "target": {"node": "window"}, "walkTo": {"x": 0.30, "z": -1.95}},
        {"id": "desk", "target": {"node": "desk"}, "walkTo": {"x": 1.65, "z": -1.45}},
        {"id": "filing-cabinet", "target": {"node": "filing-cabinet"}, "walkTo": {"x": 3.35, "z": -2.15}},
        # Preview placements for Starchy and Husk so close-up previews are rendered and verified.
        {"id": "starchy", "target": {"entity": "starchy", "at": {"x": 1.65, "z": -1.40}}, "walkTo": {"x": 0.40, "z": -0.75}},
        {"id": "husk", "target": {"entity": "husk", "at": {"x": -1.75, "z": -1.60}}, "walkTo": {"x": -0.45, "z": -0.80}},
    ],
}

# Room bounds matching Mayor's office scale so key light from (-6, 9, 2) illuminates cleanly
# while side walls sit > MARGIN (3 m) outside cam_main's view at the back wall.
WALL_LEFT, WALL_RIGHT = -8.6, 8.6
WALL_TOP = 4.65
RAIL_Y = 0.98
SKIRTING_Y = 0.16
CORNICE_Y = 3.60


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


def add_bevel_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    bevel: float = 0.012,
    segs: int = 1,
    smooth: bool = False,
) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(p)) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    if bevel > 0.0:
        edges = list({e for f in faces for e in f.edges})
        res = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel,
            offset_type="OFFSET",
            segments=segs,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = [f for f in faces if f.is_valid] + list(res.get("faces", []))
    _paint(body, faces, part, smooth=smooth)


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    prof: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 12,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = True,
    scale_z: float = 1.0,
) -> None:
    bm = body.bm
    rings = []
    for y, r in prof:
        ring = [
            bm.verts.new(blender((cx + r * math.cos(2 * math.pi * k / sides), y, cz + r * scale_z * math.sin(2 * math.pi * k / sides))))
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
    sides: int = 8,
    smooth: bool = True,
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
        rings.append([
            bm.verts.new(blender(tuple(p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r)))
            for k in range(sides)
        ])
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
    """Extruded irregular 2D polygon slab parallel to XY plane from z0 to z1 (glTF axes)."""
    bm = body.bm
    back = [bm.verts.new(blender((x, y, z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((x, y, z1))) for x, y in pts_xy]
    n = len(pts_xy)
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    _paint(body, faces, part, smooth=False)


def add_peeling_strip(
    body: Body,
    x_hinge: float,
    y_top: float,
    width: float,
    height: float,
    z_wall: float,
    *,
    direction: float = 1.0,
) -> None:
    """Organic jagged torn plaster patch + thin curled-back peeling wallpaper ribbon attached along
    the tear line. `direction = +1` peels rightward/downward; `-1` peels leftward/downward."""
    d = 1.0 if direction >= 0 else -1.0
    # 1) Sleek, understated torn plaster patch (`plaster`) with narrow vertical wallpaper tear
    w = width * 0.62
    tear = [
        (x_hinge, y_top),
        (x_hinge + d * w * 0.90, y_top),
        (x_hinge + d * w * 0.96, y_top - height * 0.28),
        (x_hinge + d * w * 0.72, y_top - height * 0.60),
        (x_hinge + d * w * 0.78, y_top - height * 0.86),
        (x_hinge + d * w * 0.36, y_top - height * 1.00),
        (x_hinge + d * w * 0.10, y_top - height * 0.72),
        (x_hinge - d * w * 0.03, y_top - height * 0.34),
    ]
    if d < 0:
        tear.reverse()
    add_poly_slab(body, tear, z_wall + 0.002, z_wall + 0.005, "plaster")

    # Subtle damp stain tucked inside the torn plaster
    stain = [
        (x_hinge + d * w * 0.20, y_top - height * 0.14),
        (x_hinge + d * w * 0.68, y_top - height * 0.18),
        (x_hinge + d * w * 0.56, y_top - height * 0.54),
        (x_hinge + d * w * 0.24, y_top - height * 0.46),
    ]
    if d < 0:
        stain.reverse()
    add_poly_slab(body, stain, z_wall + 0.004, z_wall + 0.007, "plaster-dark")

    # 2) Thin delicate peeling wallpaper ribbon curling gently outward & downward
    bm = body.bm
    steps = 5
    thick = 0.004
    ribs_front = []
    ribs_back = []
    for i in range(steps + 1):
        u = i / steps  # 0 = attached at tear line, 1 = curled loose tip
        ya = y_top - height * (0.58 + 0.34 * u)
        yb = y_top - height * (0.44 + 0.44 * u)
        xa = x_hinge + d * w * (0.06 + 0.18 * u)
        xb = x_hinge + d * w * (0.72 - 0.14 * u)
        curl_z = z_wall + 0.008 + 0.044 * math.sin(u * math.pi * 0.78) * (u ** 1.15)
        va_f = bm.verts.new(blender((xa, ya, curl_z + thick)))
        vb_f = bm.verts.new(blender((xb, yb, curl_z + thick)))
        va_b = bm.verts.new(blender((xa, ya, curl_z)))
        vb_b = bm.verts.new(blender((xb, yb, curl_z)))
        if d > 0:
            ribs_front.append((va_f, vb_f))
            ribs_back.append((va_b, vb_b))
        else:
            ribs_front.append((vb_f, va_f))
            ribs_back.append((vb_b, va_b))

    faces = []
    for i in range(steps):
        f0, f1 = ribs_front[i], ribs_front[i + 1]
        b0, b1 = ribs_back[i], ribs_back[i + 1]
        faces.append(bm.faces.new((f0[0], f0[1], f1[1], f1[0])))
        faces.append(bm.faces.new((b0[1], b0[0], b1[0], b1[1])))
        faces.append(bm.faces.new((b0[0], f0[0], f1[0], b1[0])))
        faces.append(bm.faces.new((f0[1], b0[1], b1[1], f1[1])))
    faces.append(bm.faces.new((ribs_back[0][0], ribs_back[0][1], ribs_front[0][1], ribs_front[0][0])))
    faces.append(bm.faces.new((ribs_front[-1][0], ribs_front[-1][1], ribs_back[-1][1], ribs_back[-1][0])))
    _paint(body, faces, "wall-peel", smooth=True)


def add_takeaway_box(body: Body, cx: float, y0: float, cz: float, *, rot_y: float = 0.0, chopsticks: bool = True) -> None:
    """Folded cardboard noodle/takeaway carton with flared flaps, red stripe & optional chopsticks."""
    piv = (cx, y0, cz)
    # Tapered carton body (slightly wider at top than base)
    add_box(body, (cx - 0.055, y0, cz - 0.048), (cx + 0.055, y0 + 0.105, cz + 0.048), "takeaway-box", rot_y_deg=rot_y, pivot=piv)
    # Red decorative pagoda/takeaway stripe band around middle
    add_box(body, (cx - 0.058, y0 + 0.036, cz - 0.051), (cx + 0.058, y0 + 0.068, cz + 0.051), "takeaway-red", rot_y_deg=rot_y, pivot=piv)
    # Folded open cardboard top flaps tilted outward
    add_box(body, (cx - 0.056, y0 + 0.102, cz - 0.050), (cx + 0.056, y0 + 0.122, cz - 0.032), "takeaway-box", rot_x_deg=-28.0, rot_y_deg=rot_y, pivot=piv)
    add_box(body, (cx - 0.056, y0 + 0.102, cz + 0.032), (cx + 0.056, y0 + 0.122, cz + 0.050), "takeaway-box", rot_x_deg=26.0, rot_y_deg=rot_y, pivot=piv)
    # Thin wire carry handle arched over the side
    rad = math.radians(rot_y)
    dx, dz = 0.060 * math.cos(rad), -0.060 * math.sin(rad)
    add_tube(body, [(cx - dx, y0 + 0.095, cz - dz), (cx - dx * 0.9, y0 + 0.145, cz - dz * 0.9), (cx + dx * 0.9, y0 + 0.145, cz + dz * 0.9), (cx + dx, y0 + 0.095, cz + dz)], 0.003, "chrome", sides=5)
    if chopsticks:
        add_tube(body, [(cx - 0.015, y0 + 0.05, cz), (cx + 0.065, y0 + 0.21, cz + 0.02)], [0.0035, 0.0055], "chopstick", sides=5)
        add_tube(body, [(cx - 0.005, y0 + 0.05, cz - 0.01), (cx + 0.095, y0 + 0.195, cz - 0.02)], [0.0035, 0.0055], "chopstick", sides=5)


class DetectivesOffice:
    """Shabby upstairs noir detectives' office for Starchy & Husk."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m (same depth as Mayor's office)
        self.body = room.body()
        # Window recess coordinates on back wall
        self.win_x0, self.win_x1 = 0.18, 1.82
        self.win_y0, self.win_y1 = 1.24, 3.22

    def build_all(self) -> None:
        self.ground()
        self.shell()
        self.back_wall_and_peeling_wallpaper()
        self.hat_stand()
        self.radiator_and_room_clutter()
        self.body.finish("office-shell")

        self.entrance_door()
        self.case_board()
        self.battered_sofa()
        self.venetian_window()
        self.starchys_desk()
        self.filing_cabinet()

    # --- 1. Floorboards, doormat & threadbare office rug ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Flat contract `floor` at y = 0, front edge at FRONT (0.015 <= 0.02)
        room.floor([(WALL_LEFT, wall), (WALL_RIGHT, wall), (WALL_RIGHT, FRONT), (WALL_LEFT, FRONT)], "boards")
        # Floor continuation toward the camera behind the front walk line
        body.plate([(WALL_LEFT, 0.0, FRONT), (WALL_RIGHT, 0.0, FRONT), (WALL_RIGHT, 0.0, room.front + 0.1), (WALL_LEFT, 0.0, room.front + 0.1)], "boards", UP)

        # Staggered worn floorboards with seams across the entire room (including reverse/closeups)
        z, row = wall, 0
        plank_d = 0.42
        z_max = room.front - 0.05
        while z < z_max:
            z_next = min(z + plank_d, z_max)
            offset = (row * 1.43) % 2.2
            x = WALL_LEFT + 0.05 + offset
            idx = row
            while x < WALL_RIGHT - 0.05:
                plank_w = 2.1 + 0.55 * ((idx * 3 + row) % 3)
                x_end = min(x + plank_w, WALL_RIGHT - 0.05)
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
                body.plate(
                    [
                        (x_end - 0.008, 0.0022, z),
                        (x_end + 0.008, 0.0022, z),
                        (x_end + 0.008, 0.0022, z_next),
                        (x_end - 0.008, 0.0022, z_next),
                    ],
                    "board-seams",
                    UP,
                )
                x = x_end
                idx += 1
            body.plate(
                [
                    (WALL_LEFT + 0.05, 0.0022, z_next - 0.008),
                    (WALL_RIGHT - 0.05, 0.0022, z_next - 0.008),
                    (WALL_RIGHT - 0.05, 0.0022, z_next + 0.008),
                    (WALL_LEFT + 0.05, 0.0022, z_next + 0.008),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Scuffed dark coir doormat inside the entrance door
        add_bevel_box(body, (-4.52, 0.0, wall + 0.10), (-3.42, 0.020, wall + 0.68), "mat", bevel=0.006)

        # Threadbare, slightly askew vintage office rug in the center standing area
        rcx, rcz = -0.30, -1.08
        ryaw = -1.8
        piv = (rcx, 0.0, rcz)
        add_box(body, (rcx - 1.55, 0.003, rcz - 0.72), (rcx + 1.55, 0.014, rcz + 0.72), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 1.40, 0.014, rcz - 0.59), (rcx + 1.40, 0.018, rcz + 0.59), "rug-border", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 1.24, 0.018, rcz - 0.47), (rcx + 1.24, 0.021, rcz + 0.47), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 0.68, 0.021, rcz - 0.24), (rcx + 0.68, 0.024, rcz + 0.24), "rug-accent", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 0.34, 0.024, rcz - 0.12), (rcx + 0.34, 0.026, rcz + 0.12), "rug-border", rot_y_deg=ryaw, pivot=piv)
        # Frayed rug fringes on left & right ends
        for side_s in (-1.0, 1.0):
            for k in range(9):
                fz = rcz - 0.64 + k * 0.16
                add_box(
                    body,
                    (rcx + side_s * 1.55, 0.003, fz - 0.028),
                    (rcx + side_s * 1.66, 0.010, fz + 0.028),
                    "rug-fringe",
                    rot_y_deg=ryaw,
                    pivot=piv,
                )

    # --- 2. Closed set side walls & front wall (#232) ---

    def shell(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        sides = room.sides(wall)
        if WALL_LEFT > sides[0] or WALL_RIGHT < sides[1]:
            raise ValueError(f"side walls {WALL_LEFT}, {WALL_RIGHT} are inside {sides}")
        # Closed set box without ceiling slab so key light (-6, 9, 2) lights the interior cleanly.
        room.shell(body, WALL_LEFT, WALL_RIGHT, wall, WALL_TOP, "wall", floor="boards")
        # Raise the front wall, right wall, and the far-front portion of the left wall (z >= 2.5,
        # whose shadow ends at z = +1.03, well clear of the floor) so reverse.png shows zero sky!
        fz = room.front
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (WALL_RIGHT + 0.2, 6.6, fz + 0.2), "wall")
        add_box(body, (WALL_RIGHT, WALL_TOP, wall - 0.2), (WALL_RIGHT + 0.2, 6.6, fz + 0.2), "wall")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.5), (WALL_LEFT, 6.6, fz + 0.2), "wall")

        parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "door-wood",
            "door-panel": "door-panel",
            "handle": "brass",
            "frame": "door-frame",
            "picture": "paper",
            "poster": "paper-manila",
            "poster-mark": "poster-red",
        }
        # Dress BOTH side walls so closeups on Starchy (facing right) and Husk (facing left) look rich!
        room.dress(body, WALL_LEFT, wall, 1.0, parts, RAIL_Y, SKIRTING_Y, pictures=(1.6, 4.4), poster=6.4)
        room.dress(body, WALL_RIGHT, wall, -1.0, parts, RAIL_Y, SKIRTING_Y, door=2.4, pictures=(0.9, 4.6), poster=6.4)
        # Add subtle matte lines inside the side-wall framed prints so close-ups look detailed
        for z_pic in (wall + 1.6, wall + 4.4):
            add_box(body, (WALL_LEFT + 0.048, 2.02, z_pic + 0.14), (WALL_LEFT + 0.056, 2.10, z_pic + 0.56), "ink")
            add_box(body, (WALL_LEFT + 0.048, 1.84, z_pic + 0.14), (WALL_LEFT + 0.056, 1.90, z_pic + 0.48), "photo-mid")
            add_box(body, (WALL_LEFT + 0.048, 1.72, z_pic + 0.14), (WALL_LEFT + 0.056, 1.77, z_pic + 0.42), "poster-red")
        for z_pic in (wall + 0.9, wall + 4.6):
            add_box(body, (WALL_RIGHT - 0.056, 2.02, z_pic + 0.14), (WALL_RIGHT - 0.048, 2.10, z_pic + 0.56), "ink")
            add_box(body, (WALL_RIGHT - 0.056, 1.84, z_pic + 0.14), (WALL_RIGHT - 0.048, 1.90, z_pic + 0.48), "photo-mid")

        # Side-wall crown cornice & warm brass wall sconces so closeups look complete
        for sx, inward in ((WALL_LEFT, 1.0), (WALL_RIGHT, -1.0)):
            cx0, cx1 = (sx, sx + 0.16) if inward > 0 else (sx - 0.16, sx)
            add_box(body, (cx0, CORNICE_Y, wall), (cx1, CORNICE_Y + 0.18, fz), "cornice")
            mx0, mx1 = (sx, sx + 0.09) if inward > 0 else (sx - 0.09, sx)
            add_box(body, (mx0, CORNICE_Y - 0.06, wall), (mx1, CORNICE_Y + 0.02, fz), "cornice-mid")
            sc_x = sx + inward * 0.16
            for sc_z in (wall + 3.0, wall + 5.6):
                add_lathe(body, sc_x, sc_z, [(1.98, 0.045), (2.06, 0.095), (2.11, 0.038)], "lamp-shade", sides=10)
                add_lathe(body, sc_x, sc_z, [(1.94, 0.032), (1.98, 0.042), (2.01, 0.030)], "bulb", sides=8)

        # Dress front wall behind cam_main so reverse.png reads as a lived-in noir P.I. agency:
        # fielded wainscot, cornice, striped wallpaper, framed 'CASH UP FRONT' notice, flanking
        # law bookcase, vintage water cooler, framed 'PUNLAND GAZETTE' clippings & visitor chair!
        add_box(body, (WALL_LEFT, 0.0, fz - 0.04), (WALL_RIGHT, RAIL_Y, fz), "wainscot")
        add_box(body, (WALL_LEFT, RAIL_Y - 0.03, fz - 0.08), (WALL_RIGHT, RAIL_Y + 0.05, fz), "rail")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.06), (WALL_RIGHT, SKIRTING_Y, fz), "skirting")
        add_box(body, (WALL_LEFT, CORNICE_Y, fz - 0.18), (WALL_RIGHT, CORNICE_Y + 0.18, fz), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.06, fz - 0.10), (WALL_RIGHT, CORNICE_Y + 0.02, fz), "cornice-mid")
        for wx_f in (-5.2, -4.0, -2.8, -1.6, -0.4, 0.8, 2.0, 3.2, 4.4):
            add_box(body, (wx_f, 0.22, fz - 0.052), (wx_f + 0.92, 0.84, fz - 0.032), "wainscot-panel")
        # Vertical wallpaper stripes on front wall
        fx_s = -8.0
        while fx_s < 8.0:
            add_box(body, (fx_s, RAIL_Y + 0.05, fz - 0.008), (fx_s + 0.24, CORNICE_Y - 0.04, fz), "wall-stripe")
            fx_s += 0.58
        # Framed "CASH UP FRONT" notice & flanking warm noir sconces on front wall
        add_box(body, (-1.18, 1.65, fz - 0.05), (1.18, 2.55, fz - 0.01), "door-frame")
        add_box(body, (-1.10, 1.73, fz - 0.07), (1.10, 2.47, fz - 0.04), "paper")
        room.sign("front-notice-1", "CASH UP FRONT", "ink", 0.16, (0.0, 2.22, fz - 0.08), turn=(0, 180, 0))
        room.sign("front-notice-2", "NO CHEQUES · NO EXCUSES", "poster-red", 0.11, (0.0, 1.94, fz - 0.08), turn=(0, 180, 0))
        for sc_x in (-1.62, 1.62):
            add_lathe(body, sc_x, fz - 0.18, [(2.00, 0.045), (2.08, 0.095), (2.13, 0.038)], "lamp-shade", sides=10)
            add_lathe(body, sc_x, fz - 0.18, [(1.96, 0.032), (2.00, 0.042), (2.03, 0.030)], "bulb", sides=8)

        # Left front-wall bookcase packed with dusty law volumes, case binders & archive boxes
        bx0, bx1 = -3.85, -2.25
        add_box(body, (bx0, 0.0, fz - 0.44), (bx0 + 0.07, 2.26, fz - 0.02), "desk-wood")
        add_box(body, (bx1 - 0.07, 0.0, fz - 0.44), (bx1, 2.26, fz - 0.02), "desk-wood")
        add_box(body, (bx0, 0.0, fz - 0.44), (bx1, 0.16, fz - 0.02), "desk-dark")
        add_box(body, (bx0 - 0.05, 2.22, fz - 0.48), (bx1 + 0.05, 2.34, fz - 0.02), "desk-dark")
        add_box(body, (bx0 + 0.07, 0.14, fz - 0.08), (bx1 - 0.07, 2.22, fz - 0.02), "desk-dark")
        binder_cols = ("book-ochre", "book-teal", "sofa-leather", "cabinet-metal", "paper-manila", "book-ochre")
        for ti in range(4):
            sy = 0.18 + ti * 0.50
            add_box(body, (bx0 + 0.06, sy, fz - 0.42), (bx1 - 0.06, sy + 0.04, fz - 0.04), "desk-top")
            if ti < 3:
                for bi in range(10):
                    rx = bx0 + 0.12 + bi * 0.135
                    bh = 0.28 + 0.07 * ((bi * 3 + ti) % 3)
                    add_box(body, (rx, sy + 0.04, fz - 0.38), (rx + 0.095, sy + 0.04 + bh, fz - 0.12), binder_cols[(bi + ti) % len(binder_cols)])
            else:
                # Top shelf: stacked cardboard archive boxes with red labels
                for ax_b in (bx0 + 0.42, bx1 - 0.42):
                    add_bevel_box(body, (ax_b - 0.28, sy + 0.04, fz - 0.38), (ax_b + 0.28, sy + 0.32, fz - 0.10), "paper-manila", bevel=0.008)
                    add_box(body, (ax_b - 0.10, sy + 0.14, fz - 0.39), (ax_b + 0.10, sy + 0.22, fz - 0.375), "poster-red")

        # Right front-wall framed "PUNLAND GAZETTE" newspaper clippings & vintage water cooler
        add_box(body, (2.25, 1.56, fz - 0.05), (3.55, 2.52, fz - 0.01), "door-frame")
        add_box(body, (2.32, 1.63, fz - 0.065), (3.48, 2.45, fz - 0.035), "paper-manila")
        add_box(body, (2.44, 2.24, fz - 0.072), (3.36, 2.38, fz - 0.060), "ink")
        add_box(body, (2.44, 1.82, fz - 0.072), (2.88, 2.18, fz - 0.060), "photo-dark")
        for li in range(4):
            add_box(body, (2.96, 2.12 - li * 0.08, fz - 0.072), (3.36, 2.16 - li * 0.08, fz - 0.060), "photo-mid")
        # Office water cooler on right (metal stand + big pale-blue glass carboy jug)
        wcx, wcz = 2.95, fz - 0.42
        add_bevel_box(body, (wcx - 0.22, 0.0, wcz - 0.22), (wcx + 0.22, 0.94, wcz + 0.22), "cabinet-metal", bevel=0.010)
        add_box(body, (wcx - 0.05, 0.72, wcz - 0.26), (wcx + 0.05, 0.78, wcz - 0.21), "chrome")
        add_lathe(body, wcx, wcz, [(0.94, 0.16), (1.02, 0.19), (1.36, 0.19), (1.46, 0.13), (1.52, 0.07)], "book-teal", sides=14)
        # Battered wooden visitor waiting chair tucked under the front-wall notice
        vx, vz = 0.0, fz - 0.48
        add_bevel_box(body, (vx - 0.26, 0.44, vz - 0.24), (vx + 0.26, 0.50, vz + 0.24), "chair-wood", bevel=0.010)
        add_bevel_box(body, (vx - 0.24, 0.50, vz - 0.22), (vx + 0.24, 0.55, vz + 0.22), "chair-pad", bevel=0.012)
        for lx in (vx - 0.21, vx + 0.21):
            for lz in (vz - 0.19, vz + 0.19):
                add_tube(body, [(lx, 0.0, lz), (lx, 0.46, lz)], 0.018, "chair-wood", sides=6)
            add_tube(body, [(lx, 0.50, vz + 0.20), (lx, 0.96, vz + 0.22)], 0.018, "chair-wood", sides=6)
        add_bevel_box(body, (vx - 0.25, 0.84, vz + 0.19), (vx + 0.25, 0.96, vz + 0.25), "chair-wood", bevel=0.010)

    # --- 3. Back wall, wainscoting, peeling striped wallpaper & exposed plaster ---

    def back_wall_and_peeling_wallpaper(self) -> None:
        wall, body = self.wall, self.body
        wx0, wx1, wy0, wy1 = self.win_x0, self.win_x1, self.win_y0, self.win_y1
        depth = 0.28

        # Solid back wall built around the recessed window opening
        for x0, x1, y0, y1 in (
            (WALL_LEFT, wx0, 0.0, WALL_TOP),
            (wx1, WALL_RIGHT, 0.0, WALL_TOP),
            (wx0, wx1, 0.0, wy0),
            (wx0, wx1, wy1, WALL_TOP),
        ):
            add_box(body, (x0, y0, wall - depth), (x1, y1, wall), "wall")

        # Faded vertical wallpaper stripes across the upper wall (above dado rail)
        sx = -5.6
        while sx < 5.6:
            sw = 0.24
            # Skip over window opening horizontally
            if not (sx + sw > wx0 - 0.02 and sx < wx1 + 0.02):
                add_box(body, (sx, RAIL_Y + 0.05, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.008), "wall-stripe")
            else:
                # Short strip above window
                add_box(body, (sx, wy1 + 0.04, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.008), "wall-stripe")
            sx += 0.54

        # PEELING WALLPAPER PATCHES: 4 varied, asymmetric damp-plaster tears + curled wallpaper strips
        add_peeling_strip(body, -3.14, 3.50, 0.44, 0.56, wall, direction=1.0)
        add_peeling_strip(body, 2.08, 3.48, 0.56, 0.96, wall, direction=1.0)
        add_peeling_strip(body, 3.12, 2.04, 0.38, 0.54, wall, direction=-1.0)
        add_peeling_strip(body, 4.92, 3.32, 0.46, 0.68, wall, direction=-1.0)

        # Dark timber wainscot, dado rail, skirting & recessed panels along back wall —
        # split around the entrance doorway (x = -4.52 .. -3.42) so the open doorway is clear!
        for seg_x0, seg_x1 in ((WALL_LEFT, -4.52), (-3.42, WALL_RIGHT)):
            add_box(body, (seg_x0, 0.0, wall), (seg_x1, RAIL_Y, wall + 0.032), "wainscot")
            add_box(body, (seg_x0, RAIL_Y - 0.03, wall), (seg_x1, RAIL_Y + 0.055, wall + 0.085), "rail")
            add_box(body, (seg_x0, 0.0, wall), (seg_x1, SKIRTING_Y, wall + 0.065), "skirting")
        for wx_a, wx_b in ((-5.4, -4.75), (-3.22, -2.62), (-0.42, 0.12), (1.92, 3.18), (4.58, 5.45)):
            add_box(body, (wx_a, 0.24, wall + 0.032), (wx_b, 0.84, wall + 0.050), "wainscot-panel")

        # Heavy dark crown cornice molding at the top of the visible wall (casts shallow top rim)
        add_box(body, (WALL_LEFT, CORNICE_Y, wall), (WALL_RIGHT, CORNICE_Y + 0.18, wall + 0.18), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.06, wall), (WALL_RIGHT, CORNICE_Y + 0.02, wall + 0.10), "cornice-mid")

        # Crooked hanging "LICENSED P.I." certificate on wall above the filing cabinet (right)
        fx, fy = 3.92, 2.24
        add_box(body, (fx - 0.36, fy - 0.26, wall + 0.01), (fx + 0.36, fy + 0.26, wall + 0.048), "door-frame", rot_z_deg=-4.5, pivot=(fx, fy, wall + 0.02))
        add_box(body, (fx - 0.31, fy - 0.21, wall + 0.042), (fx + 0.31, fy + 0.21, wall + 0.056), "paper", rot_z_deg=-4.5, pivot=(fx, fy, wall + 0.02))
        add_box(body, (fx - 0.22, fy + 0.06, wall + 0.055), (fx + 0.22, fy + 0.11, wall + 0.062), "ink", rot_z_deg=-4.5, pivot=(fx, fy, wall + 0.02))
        add_box(body, (fx - 0.20, fy - 0.02, wall + 0.055), (fx + 0.18, fy + 0.01, wall + 0.062), "photo-mid", rot_z_deg=-4.5, pivot=(fx, fy, wall + 0.02))
        add_box(body, (fx - 0.20, fy - 0.09, wall + 0.055), (fx + 0.12, fy - 0.06, wall + 0.062), "photo-mid", rot_z_deg=-4.5, pivot=(fx, fy, wall + 0.02))
        # Red expired wax seal
        add_lathe(body, fx + 0.16, wall + 0.065, [(fy - 0.13, 0.036), (fy - 0.10, 0.036)], "poster-red", sides=10)

        # Vintage shabby wall clock between the door & case board (top-left accent)
        clx, cly = -2.85, 2.66
        add_box(body, (clx - 0.19, cly - 0.19, wall + 0.01), (clx + 0.19, cly + 0.19, wall + 0.075), "door-frame", rot_z_deg=2.0, pivot=(clx, cly, wall + 0.04))
        add_box(body, (clx - 0.15, cly - 0.15, wall + 0.070), (clx + 0.15, cly + 0.15, wall + 0.084), "paper-cream", rot_z_deg=2.0, pivot=(clx, cly, wall + 0.04))
        # Clock hands pointing to 11:20 (late-night stakeout time!)
        add_box(body, (clx - 0.012, cly - 0.01, wall + 0.084), (clx + 0.012, cly + 0.09, wall + 0.094), "ink", rot_z_deg=30.0, pivot=(clx, cly, wall + 0.088))
        add_box(body, (clx - 0.010, cly - 0.01, wall + 0.086), (clx + 0.010, cly + 0.12, wall + 0.096), "ink", rot_z_deg=-118.0, pivot=(clx, cly, wall + 0.088))

        # Overhead dangling bare-cord vintage office pendant shade (high up at center-left)
        plx, plz = -0.75, -1.95
        add_tube(body, [(plx, 3.30, plz), (plx, 4.40, plz)], 0.008, "cord", sides=6)
        add_lathe(body, plx, plz, [(3.22, 0.045), (3.30, 0.032)], "brass", sides=10)
        add_lathe(body, plx, plz, [(3.06, 0.24), (3.12, 0.21), (3.22, 0.055)], "lamp-shade", sides=14)
        add_lathe(body, plx, plz, [(3.00, 0.035), (3.04, 0.052), (3.09, 0.040)], "bulb", sides=10)

    # --- 4. Vintage hat stand with spare fedora, trench coat & umbrella ---

    def hat_stand(self) -> None:
        body = self.body
        hx, hz = -2.98, -3.05
        # Tripod splayed bentwood feet
        for k in range(3):
            a = math.radians(30.0 + k * 120.0)
            ca, sa = math.cos(a), math.sin(a)
            add_tube(
                body,
                [
                    (hx, 0.34, hz),
                    (hx + 0.14 * ca, 0.22, hz + 0.14 * sa),
                    (hx + 0.26 * ca, 0.06, hz + 0.26 * sa),
                    (hx + 0.29 * ca, 0.01, hz + 0.29 * sa),
                ],
                [0.026, 0.022, 0.020, 0.016],
                "door-wood",
                sides=7,
            )
        # Turned central wooden pole & brass umbrella drip ring
        add_lathe(
            body, hx, hz,
            [(0.18, 0.034), (0.28, 0.042), (0.36, 0.028), (1.10, 0.024), (1.68, 0.022), (1.84, 0.030), (1.90, 0.015)],
            "door-wood", sides=10,
        )
        # Brass umbrella ring around lower pole
        for k in range(10):
            a0 = 2 * math.pi * k / 10
            a1 = 2 * math.pi * (k + 1) / 10
            r = 0.13
            add_tube(body, [(hx + r * math.cos(a0), 0.56, hz + r * math.sin(a0)), (hx + r * math.cos(a1), 0.56, hz + r * math.sin(a1))], 0.008, "brass", sides=5)
        # Curved brass coat/hat hooks at top
        for k in range(4):
            a = math.radians(45.0 + k * 90.0)
            ca, sa = math.cos(a), math.sin(a)
            add_tube(
                body,
                [
                    (hx + 0.02 * ca, 1.72, hz + 0.02 * sa),
                    (hx + 0.13 * ca, 1.78, hz + 0.13 * sa),
                    (hx + 0.17 * ca, 1.88, hz + 0.17 * sa),
                ],
                0.009,
                "brass",
                sides=6,
            )
        # Spare charcoal detective's fedora perched at a jaunty angle on top of the hat stand!
        fx, fy, fz = hx + 0.03, 1.90, hz + 0.02
        add_lathe(body, fx, fz, [(fy - 0.01, 0.21), (fy + 0.016, 0.215), (fy + 0.030, 0.135)], "hat-felt", sides=14, scale_z=0.90)
        add_lathe(body, fx, fz, [(fy + 0.028, 0.134), (fy + 0.062, 0.132)], "hat-band", sides=14, scale_z=0.90)
        add_lathe(body, fx, fz, [(fy + 0.060, 0.130), (fy + 0.155, 0.102), (fy + 0.172, 0.048)], "hat-felt", sides=14, scale_z=0.90)
        # Sculpted draped detective trench coat hanging naturally from the left brass hook!
        cx_c, cz_c = hx - 0.12, hz + 0.02
        coat_prof = [
            (0.76, 0.155),
            (0.95, 0.140),
            (1.18, 0.115),
            (1.42, 0.122),
            (1.62, 0.105),
            (1.74, 0.045),
        ]
        add_lathe(body, cx_c, cz_c, coat_prof, "coat-tan", sides=10, scale_z=0.62)
        # Folded coat lapel & hanging sleeve fold
        add_tube(body, [(cx_c - 0.05, 1.62, cz_c + 0.05), (cx_c - 0.09, 1.24, cz_c + 0.06), (cx_c - 0.11, 0.92, cz_c + 0.05)], [0.045, 0.052, 0.042], "coat-shade", sides=7)
        # Dangling trench coat belt & brass buckle
        add_lathe(body, cx_c, cz_c, [(1.16, 0.122), (1.20, 0.122)], "coat-shade", sides=10, scale_z=0.64)
        add_box(body, (cx_c - 0.022, 1.15, cz_c + 0.072), (cx_c + 0.022, 1.21, cz_c + 0.088), "brass")
        # Furled navy umbrella resting in the umbrella ring with J-hook wooden handle
        add_tube(body, [(hx + 0.12, 0.02, hz + 0.06), (hx + 0.08, 0.82, hz + 0.08)], [0.014, 0.026], "umbrella", sides=8)
        add_tube(body, [(hx + 0.08, 0.82, hz + 0.08), (hx + 0.07, 0.96, hz + 0.08), (hx + 0.11, 0.98, hz + 0.08), (hx + 0.14, 0.93, hz + 0.08)], 0.011, "desk-wood", sides=6)

    # --- 5. Cast-iron radiator, wastebasket & scattered takeaway boxes ---

    def radiator_and_room_clutter(self) -> None:
        wall, body = self.wall, self.body
        # Old cast-iron ribbed radiator under the window (x = 0.28 .. 1.48)
        rz = wall + 0.16
        add_box(body, (0.28, 0.14, rz - 0.06), (1.44, 0.19, rz + 0.06), "iron")
        add_box(body, (0.28, 0.72, rz - 0.06), (1.44, 0.77, rz + 0.06), "iron")
        for i in range(11):
            rx = 0.32 + i * 0.108
            add_bevel_box(body, (rx - 0.028, 0.12, rz - 0.085), (rx + 0.028, 0.80, rz + 0.085), "iron", bevel=0.008)
        # Brass radiator valve & floor pipe on left
        add_tube(body, [(0.24, 0.0, rz), (0.24, 0.20, rz), (0.30, 0.20, rz)], 0.016, "brass", sides=6)

        # Dented metal wastepaper bin beside the desk (overflowing with crumpled paper balls!)
        bx, bz = 2.98, -2.52
        add_lathe(body, bx, bz, [(0.0, 0.115), (0.32, 0.155), (0.335, 0.160)], "cabinet-dark", sides=10, cap_top=False)
        for px, py, pz, r in (
            (bx - 0.04, 0.30, bz + 0.02, 0.052),
            (bx + 0.05, 0.32, bz - 0.02, 0.048),
            (bx + 0.01, 0.35, bz + 0.04, 0.044),
            (bx + 0.20, 0.032, bz + 0.10, 0.038),  # missed shot on the floor!
        ):
            add_lathe(body, px, pz, [(py - r * 0.8, r * 0.5), (py, r), (py + r * 0.8, r * 0.4)], "paper", sides=7, smooth=False)

        # Stacked empty takeaway box + old newspaper pile on the floor by the sofa's right arm
        add_box(body, (-0.34, 0.0, -2.85), (-0.02, 0.06, -2.56), "paper", rot_y_deg=8.0)
        add_box(body, (-0.32, 0.06, -2.83), (-0.04, 0.11, -2.58), "paper-cream", rot_y_deg=-6.0)
        add_takeaway_box(body, -0.18, 0.11, -2.70, rot_y=22.0, chopsticks=True)

    # --- 6. Entrance door (`hit_door` with `leaf_door`, `spawn_door` & Bebas Neue glass lettering) ---

    def entrance_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.52, -3.42
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01

        # Heavy dark timber door architrave frame & lintel cornice (stays fixed when leaf opens)
        add_bevel_box(door, (x0 - 0.12, 0.0, z - 0.02), (x0 + 0.02, 2.44, z + 0.11), "door-frame", bevel=0.008)
        add_bevel_box(door, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.12, 2.44, z + 0.11), "door-frame", bevel=0.008)
        add_bevel_box(door, (x0 - 0.16, 2.34, z - 0.02), (x1 + 0.16, 2.52, z + 0.14), "door-frame", bevel=0.010)
        # Transom fanlight bar above the door (classic upstairs office corridor detail)
        add_box(door, (x0 + 0.02, 2.52, z), (x1 - 0.02, 2.86, z + 0.08), "door-frame")
        add_box(door, (x0 + 0.09, 2.58, z + 0.06), (x1 - 0.09, 2.80, z + 0.09), "door-glass")
        add_box(door, (mx - 0.02, 2.58, z + 0.08), (mx + 0.02, 2.80, z + 0.10), "door-frame")

        # Solid wooden door leaf (`door-wood` defines the bounding box split into `leaf_door`)
        lx0, lx1 = x0 + 0.02, x1 - 0.02
        ly1 = 2.34
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.015, z - 0.005), (lx1, ly1, z_leaf), "door-wood")

        # Large frosted amber-lit upper glass pane (within `proud` so it swings with `leaf_door`)
        gx0, gx1 = lx0 + 0.12, lx1 - 0.12
        gy0, gy1 = 1.18, 2.18
        add_box(door, (gx0 - 0.03, gy0 - 0.03, z_leaf - 0.005), (gx1 + 0.03, gy1 + 0.03, z_leaf + 0.020), "door-trim")
        add_box(door, (gx0, gy0, z_leaf + 0.014), (gx1, gy1, z_leaf + 0.028), "door-glass")

        # Lower recessed timber panel & brass kickplate
        add_box(door, (lx0 + 0.12, 0.22, z_leaf - 0.004), (lx1 - 0.12, 0.98, z_leaf + 0.014), "door-trim")
        add_box(door, (lx0 + 0.17, 0.27, z_leaf + 0.010), (lx1 - 0.17, 0.93, z_leaf + 0.022), "door-panel")
        add_box(door, (lx0 + 0.04, 0.02, z_leaf), (lx1 - 0.04, 0.15, z_leaf + 0.012), "brass")

        # Brass handle & deadbolt plate on the right side of the leaf (hinge is on the left)
        hx, hy = lx1 - 0.12, 1.04
        add_box(door, (hx - 0.030, hy - 0.095, z_leaf), (hx + 0.030, hy + 0.085, z_leaf + 0.016), "brass")
        add_tube(door, [(hx, hy, z_leaf + 0.014), (hx, hy, z_leaf + 0.068)], 0.015, "brass", sides=8)
        add_tube(door, [(hx + 0.008, hy, z_leaf + 0.068), (hx - 0.105, hy - 0.008, z_leaf + 0.068)], 0.013, "brass", sides=8)

        # Bebas Neue lettering on the frosted door glass: "STARCHY & HUSK · INVESTIGATIONS"
        # Centered symmetrically in classic noir private-eye door glass layout, swinging with leaf_door!
        z_txt = z_leaf + 0.034
        add_box(door, (gx0 + 0.08, 1.675, z_leaf + 0.027), (mx - 0.06, 1.695, z_leaf + 0.033), "ink")
        add_box(door, (mx + 0.06, 1.675, z_leaf + 0.027), (gx1 - 0.08, 1.695, z_leaf + 0.033), "ink")
        sign_top = self.room.sign("door-lettering-1", "STARCHY & HUSK", "ink", 0.112, (mx, 1.86, z_txt), spacing=1.06)
        sign_dot = self.room.sign("door-lettering-dot", "·", "ink", 0.130, (mx, 1.685, z_txt))
        sign_bot = self.room.sign("door-lettering-2", "INVESTIGATIONS", "ink", 0.098, (mx, 1.50, z_txt), spacing=1.08)

        door_obj = door.finish("door")
        self.room.hotspot("door", door_obj, sign_top, sign_dot, sign_bot, strict=False)
        # Splits `leaf_door` under `hit_door` (carrying the Bebas Neue lettering) + creates `spawn_door`!
        self.room.leaf(door_obj, ["door-wood"], top=ly1, carry=(sign_top, sign_dot, sign_bot))

    # --- 7. Cork case board with pinned photos & red string (`hit_case-board`) ---

    def case_board(self) -> None:
        wall = self.wall
        cb = self.room.body()
        x0, x1 = -2.42, -0.58
        y0, y1 = 1.44, 2.74
        z = wall + 0.02

        # Scarred wooden frame & cork backing
        add_bevel_box(cb, (x0 - 0.06, y0 - 0.06, z), (x1 + 0.06, y1 + 0.06, z + 0.065), "door-wood", bevel=0.008)
        add_box(cb, (x0, y0, z + 0.035), (x1, y1, z + 0.056), "cork")
        # Subtle worn darker cork patch in centre
        add_box(cb, (x0 + 0.25, y0 + 0.18, z + 0.055), (x1 - 0.30, y1 - 0.22, z + 0.060), "cork-dark")
        # Brass corner brackets
        for cx in (x0 - 0.05, x1 + 0.01):
            for cy in (y0 - 0.05, y1 + 0.01):
                add_box(cb, (cx, cy, z + 0.058), (cx + 0.04, cy + 0.04, z + 0.072), "brass")

        self.room.hotspot("case-board", cb.finish("case-board"), strict=False)

        # The clues, one scene part each (`hit_board-<clue>`), pinned up as Paws finds them: the
        # content shows each part while its hotspot is present (Alex 2026-12-13: the board starts
        # empty). Each tuple: (clue, cx, cy, w, h, tilt_deg, paper, pin_tone)
        clues = [
            ("print", -2.17, 2.44, 0.28, 0.30, 5.0, "paper-cream", "poster-red"),
            ("page", -1.76, 2.47, 0.26, 0.32, -3.5, "paper-manila", "pin-gold"),
            ("song", -1.22, 2.45, 0.32, 0.24, 3.0, "paper", "pin-teal"),
            ("pass", -0.83, 2.40, 0.22, 0.30, -6.0, "pin-teal", "pin-gold"),
            ("glass", -2.14, 2.00, 0.28, 0.30, -4.5, "paper-cream", "pin-teal"),
            ("bark", -1.50, 2.03, 0.34, 0.36, 2.5, "paper-cream", "poster-red"),
            ("notepad", -0.86, 1.98, 0.26, 0.30, 6.5, "paper-manila", "pin-gold"),
            ("carton", -2.10, 1.62, 0.26, 0.28, 4.0, "paper-cream", "poster-red"),
            ("fridge", -1.56, 1.62, 0.26, 0.28, -5.0, "paper-cream", "pin-teal"),
            ("cuffs", -1.00, 1.62, 0.28, 0.26, 3.5, "paper-cream", "poster-red"),
        ]
        pins: dict[str, Point] = {}
        zp = z + 0.064
        for clue, cx, cy, w, h, tilt, paper, pin_col in clues:
            body = self.room.body()
            hw, hh = w * 0.5, h * 0.5
            piv = (cx, cy, zp)

            def box(x0: float, y0: float, x1: float, y1: float, part: str, lift: float) -> None:
                add_box(body, (cx + x0, cy + y0, zp + lift), (cx + x1, cy + y1, zp + lift + 0.005), part, rot_z_deg=tilt, pivot=piv)

            add_box(body, (cx - hw, cy - hh, zp), (cx + hw, cy + hh, zp + 0.012), paper, rot_z_deg=tilt, pivot=piv)
            # The picture inside a polaroid: from just under the top to the broad white strip.
            ix0, ix1, iy0, iy1 = -hw + 0.025, hw - 0.025, -hh + 0.065, hh - 0.025
            if clue in ("print", "glass", "bark", "carton", "fridge", "cuffs"):
                box(ix0, iy0, ix1, iy1, "photo-sky" if clue == "bark" else "photo-dark", 0.011)
            if clue == "print":
                # A paw print in red: a pad and four toes.
                box(-0.05, -0.04, 0.05, 0.04, "poster-red", 0.016)
                for tx in (-0.06, -0.02, 0.02, 0.06):
                    box(tx - 0.014, 0.055, tx + 0.014, 0.085, "poster-red", 0.016)
            elif clue == "glass":
                # A red puddle and pale shards of glass.
                box(-0.09, -0.04, 0.08, 0.01, "poster-red", 0.016)
                for gx, gy in ((-0.05, 0.05), (0.02, 0.07), (0.06, 0.03)):
                    box(gx - 0.012, gy - 0.02, gx + 0.012, gy + 0.02, "chrome", 0.021)
            elif clue == "bark":
                # The dog: head and ears, ringed in red.
                box(-0.07, -0.05, 0.07, 0.07, "coat-tan", 0.016)
                box(-0.09, 0.03, -0.06, 0.10, "coat-shade", 0.016)
                box(0.06, 0.03, 0.09, 0.10, "coat-shade", 0.016)
                box(-0.11, -0.08, 0.11, -0.065, "poster-red", 0.021)
                box(-0.11, 0.105, 0.11, 0.12, "poster-red", 0.021)
            elif clue == "carton":
                # A carton of Beet It!: a violet box with a pale label.
                box(-0.05, -0.06, 0.05, 0.08, "book-violet", 0.016)
                box(-0.04, -0.01, 0.04, 0.03, "paper", 0.021)
            elif clue == "fridge":
                # An open fridge, full of cheese.
                box(-0.07, -0.07, 0.07, 0.09, "takeaway-box", 0.016)
                for sy in (-0.04, 0.01, 0.06):
                    box(-0.05, sy, 0.05, sy + 0.025, "bulb", 0.021)
            elif clue == "cuffs":
                # Two cuffs on a chain.
                for rx in (-0.05, 0.05):
                    box(rx - 0.03, -0.03, rx + 0.03, 0.03, "chrome", 0.016)
                    box(rx - 0.015, -0.015, rx + 0.015, 0.015, "photo-dark", 0.021)
                box(-0.02, -0.005, 0.02, 0.005, "chrome", 0.016)
            elif clue == "page":
                # Old sheet music, and the number one ringed in red.
                for row_i in range(5):
                    ry = hh - 0.06 - row_i * 0.045
                    box(-hw + 0.03, ry, hw - 0.03, ry + 0.008, "ink", 0.011)
                box(0.03, -hh + 0.03, 0.09, -hh + 0.08, "poster-red", 0.011)
            elif clue == "song":
                # A clipping: headline, lines, and a wedge of cheese.
                box(-hw + 0.025, hh - 0.065, hw - 0.025, hh - 0.028, "ink", 0.011)
                for row_i in range(3):
                    ry = hh - 0.105 - row_i * 0.036
                    box(-hw + 0.025, ry, 0.0, ry + 0.014, "photo-mid", 0.011)
                box(0.03, -hh + 0.03, 0.12, -hh + 0.10, "bulb", 0.011)
            elif clue == "notepad":
                # Handwritten lines and greasy yellow stains.
                for row_i in range(4):
                    ry = hh - 0.07 - row_i * 0.05
                    box(-hw + 0.03, ry, hw - 0.04, ry + 0.012, "ink", 0.011)
                box(-0.06, -0.08, 0.0, -0.03, "pin-gold", 0.016)
                box(0.03, 0.02, 0.08, 0.06, "pin-gold", 0.016)
            elif clue == "pass":
                # A crew pass: a dark band, a pale panel and its lanyard.
                box(-hw + 0.02, hh - 0.08, hw - 0.02, hh - 0.03, "photo-dark", 0.011)
                box(-hw + 0.03, -hh + 0.04, hw - 0.03, 0.0, "paper", 0.011)
                box(-0.012, hh, 0.012, hh + 0.08, "photo-dark", 0.0)

            # A pushpin near the top centre.
            px, py, pz = cx, cy + hh - 0.032, zp + 0.024
            add_lathe(body, px, pz, [(py - 0.016, 0.018), (py + 0.016, 0.018)], pin_col, sides=8)
            pins[clue] = (px, py, pz + 0.008)
            self.room.hotspot(f"board-{clue}", body.finish(f"board-{clue}"), strict=False)

        # Red string from Bark to every clue, and between the pairs: up once the case is put
        # together (`hit_board-string`).
        strings = self.room.body()
        links = [(c, "bark") for c in pins if c != "bark"] + [
            ("glass", "carton"), ("cuffs", "fridge"), ("pass", "notepad"), ("song", "page"), ("print", "glass"),
        ]
        for a, b in links:
            p0, p1 = pins[a], pins[b]
            # Slight downward sag at midpoint for authentic string tension
            mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]) - 0.018, 0.5 * (p0[2] + p1[2]) + 0.004)
            add_tube(strings, [p0, mid, p1], 0.0065, "poster-red", sides=5, smooth=False)
        self.room.hotspot("board-string", strings.finish("board-string"), strict=False)

    # --- 8. Battered sofa (`hit_sofa`) with `seat_sofa` (kind: "bench") ---

    def battered_sofa(self) -> None:
        wall = self.wall
        sf = self.room.body()
        cx = -1.50
        z_back = wall + 0.14
        z_front = z_back + 0.84
        seat_y = 0.44

        # Short turned wooden legs (right front leg propped on two old phone books!)
        for sx in (-0.90, 0.90):
            for sz in (z_back + 0.10, z_front - 0.10):
                if sx > 0 and sz > z_back + 0.5:
                    # Stacked old phone books propping up the broken front-right leg!
                    add_box(sf, (cx + sx - 0.10, 0.0, sz - 0.08), (cx + sx + 0.10, 0.065, sz + 0.08), "book-ochre", rot_y_deg=10.0)
                    add_box(sf, (cx + sx - 0.09, 0.065, sz - 0.075), (cx + sx + 0.09, 0.125, sz + 0.075), "book-teal", rot_y_deg=-7.0)
                else:
                    add_lathe(sf, cx + sx, sz, [(0.0, 0.026), (0.04, 0.036), (0.13, 0.032)], "door-wood", sides=8)

        # Lower wooden apron & leather base box
        add_bevel_box(sf, (cx - 1.00, 0.12, z_back), (cx + 1.00, 0.28, z_front - 0.02), "sofa-dark", bevel=0.014)

        # High tufted/sagging leather backrest (three worn backrest cushions)
        add_bevel_box(sf, (cx - 1.02, 0.24, z_back), (cx + 1.02, 0.92, z_back + 0.22), "sofa-dark", bevel=0.024, segs=2)
        for i, (bx0, bx1, sag) in enumerate(((-0.80, -0.26, 0.0), (-0.25, 0.26, -0.045), (0.27, 0.80, -0.01))):
            add_bevel_box(
                sf,
                (cx + bx0, 0.44, z_back + 0.16),
                (cx + bx1, 0.95 + sag, z_back + 0.34),
                "sofa-worn" if i == 1 else "sofa-leather",
                bevel=0.040,
                segs=2,
                smooth=True,
            )
            # Tuft buttons recessed into backrest cushions
            for tx in (cx + 0.5 * (bx0 + bx1) - 0.11, cx + 0.5 * (bx0 + bx1) + 0.11):
                add_lathe(sf, tx, z_back + 0.34, [(0.70 + sag * 0.5, 0.016), (0.72 + sag * 0.5, 0.016)], "sofa-dark", sides=8)

        # Three seat cushions (middle one sagged lower from Paws & detectives sleeping on it!)
        for i, (sx0, sx1, dy, col) in enumerate((
            (-0.82, -0.27, 0.01, "sofa-leather"),
            (-0.26, 0.26, -0.032, "sofa-worn"),
            (0.27, 0.82, 0.00, "sofa-leather"),
        )):
            add_bevel_box(
                sf,
                (cx + sx0, 0.26, z_back + 0.24),
                (cx + sx1, seat_y + dy, z_front + 0.02),
                col,
                bevel=0.036,
                segs=2,
                smooth=True,
            )

        # Rolled worn armrests on left & right ends
        for side_s in (-1.0, 1.0):
            ax = cx + side_s * 0.92
            add_bevel_box(sf, (ax - 0.14, 0.26, z_back + 0.04), (ax + 0.14, 0.62, z_front - 0.02), "sofa-leather", bevel=0.035, segs=2, smooth=True)
            # Rolled bolster top along the armrest
            add_tube(sf, [(ax, 0.62, z_back + 0.08), (ax, 0.62, z_front - 0.04)], 0.115, "sofa-worn", sides=10, smooth=True)

        # Thin grey gaffer-tape repair strips hugging the right armrest & middle cushion!
        add_box(sf, (cx + 0.82, 0.722, z_back + 0.30), (cx + 1.02, 0.736, z_back + 0.39), "sofa-tape", rot_y_deg=18.0)
        add_box(sf, (cx + 0.84, 0.725, z_back + 0.28), (cx + 1.00, 0.739, z_back + 0.37), "sofa-tape", rot_y_deg=-24.0)
        add_box(sf, (cx - 0.10, seat_y - 0.030, z_front - 0.20), (cx + 0.12, seat_y - 0.022, z_front - 0.12), "sofa-tape", rot_y_deg=-12.0)

        # Plump beveled sleeping pillow resting flat at the left end of the sofa
        add_bevel_box(
            sf,
            (cx - 0.80, seat_y + 0.005, z_back + 0.34),
            (cx - 0.42, seat_y + 0.155, z_front - 0.14),
            "pillow",
            bevel=0.055,
            segs=2,
            smooth=True,
        )
        # Soft throw blanket draped loosely over the left backrest corner & folded softly on the seat
        add_bevel_box(sf, (cx - 0.82, 0.70, z_back + 0.12), (cx - 0.38, 0.99, z_back + 0.38), "blanket", bevel=0.035, segs=2, smooth=True)
        add_bevel_box(sf, (cx - 0.80, 0.56, z_back + 0.24), (cx - 0.40, 0.78, z_back + 0.40), "blanket", bevel=0.025, segs=2, smooth=True)
        add_box(sf, (cx - 0.79, 0.64, z_back + 0.395), (cx - 0.41, 0.69, z_back + 0.408), "blanket-stripe")

        # `seat_sofa` empty (kind: "bench") at the front-centre edge of the sofa seat surface, facing +Z
        self.room.seat("sofa", (cx, seat_y, z_front + 0.01), facing=0.0, kind="bench")
        self.room.hotspot("sofa", sf.finish("sofa"), strict=False)

    # --- 9. Window with venetian blinds & amber streetlight (`hit_window`) ---

    def venetian_window(self) -> None:
        wall = self.wall
        win = self.room.body()
        x0, x1 = self.win_x0, self.win_x1
        y0, y1 = self.win_y0, self.win_y1
        mx = 0.5 * (x0 + x1)
        z_back = wall - 0.28

        # Dusk night sky backdrop & tenement skyline silhouettes recessed behind the window
        add_box(win, (x0 - 0.02, y0 - 0.02, z_back - 0.08), (x1 + 0.02, y1 + 0.02, z_back - 0.04), "dusk-sky")
        add_box(win, (x0 - 0.02, y0 - 0.02, z_back - 0.04), (x1 + 0.02, y0 + 0.92, z_back - 0.02), "haze")
        # Warm sodium streetlight glow radiating from the street below!
        add_box(win, (x0, y0, z_back - 0.02), (x1, y0 + 1.38, z_back + 0.01), "window-glow")
        # Far tenement roofs in silhouette across the street
        for bx0, bx1, bh, col in (
            (x0 + 0.02, x0 + 0.48, y0 + 1.35, "skyline-far"),
            (x0 + 0.44, x0 + 1.02, y0 + 1.12, "skyline"),
            (x0 + 0.96, x1 - 0.02, y0 + 1.52, "skyline-far"),
        ):
            add_box(win, (bx0, y0, z_back + 0.01), (bx1, bh, z_back + 0.04), col)
        # Warm lit windows in the tenement building across the street
        for lx, ly in ((x0 + 0.16, y0 + 0.85), (x0 + 0.28, y0 + 0.62), (x0 + 0.68, y0 + 0.72), (x0 + 1.24, y0 + 0.96), (x0 + 1.40, y0 + 0.64)):
            add_box(win, (lx, ly, z_back + 0.04), (lx + 0.11, ly + 0.15, z_back + 0.055), "window-glow")

        # Deep window reveal casing, outer trim & projecting scarred timber sill
        add_box(win, (x0 - 0.10, y0 - 0.04, wall - 0.02), (x0 + 0.03, y1 + 0.10, wall + 0.09), "door-frame")
        add_box(win, (x1 - 0.03, y0 - 0.04, wall - 0.02), (x1 + 0.10, y1 + 0.10, wall + 0.09), "door-frame")
        add_box(win, (x0 - 0.12, y1 - 0.02, wall - 0.02), (x1 + 0.12, y1 + 0.12, wall + 0.11), "door-frame")
        add_bevel_box(win, (x0 - 0.14, y0 - 0.07, wall - 0.12), (x1 + 0.14, y0 + 0.03, wall + 0.18), "door-wood", bevel=0.008)
        # Window sash crossbar
        add_box(win, (x0, 0.5 * (y0 + y1) - 0.03, wall - 0.10), (x1, 0.5 * (y0 + y1) + 0.03, wall - 0.05), "door-frame")
        add_box(win, (mx - 0.025, y0, wall - 0.10), (mx + 0.025, y1, wall - 0.05), "door-frame")

        # VENETIAN BLINDS: top headrail box + 15 angled slats with warm streetlight shining between them!
        zb = wall + 0.015
        add_box(win, (x0 + 0.02, y1 - 0.12, zb - 0.04), (x1 - 0.02, y1 - 0.01, zb + 0.045), "blind-box")
        n_slats = 15
        slat_top = y1 - 0.19
        slat_bot = y0 + 0.24  # Pulled slightly short of sill so streetlight spills underneath too
        for i in range(n_slats):
            sy = slat_top - i * (slat_top - slat_bot) / (n_slats - 1)
            # Two slightly bent/crooked slats for classic shabby noir detective office vibe!
            crook = -3.8 if i == 9 else (2.4 if i == 10 else 0.0)
            tilt_x = 34.0 if i not in (9, 10) else 18.0
            add_box(
                win,
                (x0 + 0.05, sy - 0.022, zb - 0.018),
                (x1 - 0.05, sy + 0.022, zb + 0.018),
                "blind-slat",
                rot_x_deg=tilt_x,
                rot_z_deg=crook,
                pivot=(mx, sy, zb),
            )
            # Crisp warm amber streetlight gleam bar peeking right between the slats!
            if i >= 3 and i < n_slats - 1:
                gy = sy - 0.042
                add_box(win, (x0 + 0.06, gy - 0.012, zb - 0.042), (x1 - 0.06, gy + 0.012, zb - 0.030), "window-glow")

        # Bottom weighted blind rail + twin vertical cloth ladder cords + dangling pull cord & tassel
        add_box(win, (x0 + 0.04, slat_bot - 0.075, zb - 0.025), (x1 - 0.04, slat_bot - 0.040, zb + 0.032), "blind-box", rot_z_deg=-1.8)
        for cx_cord in (x0 + 0.34, x1 - 0.34):
            add_tube(win, [(cx_cord, slat_bot - 0.04, zb + 0.012), (cx_cord, y1 - 0.10, zb + 0.012)], 0.006, "cord", sides=5)
        # Right-side dangling pull cord & little wooden tassel
        add_tube(win, [(x1 - 0.14, y1 - 0.10, zb + 0.035), (x1 - 0.12, y0 + 0.42, zb + 0.055)], 0.005, "cord", sides=5)
        add_lathe(win, x1 - 0.12, zb + 0.055, [(y0 + 0.37, 0.014), (y0 + 0.41, 0.018), (y0 + 0.43, 0.008)], "desk-wood", sides=8)

        # Warm continuous streetlight wash along the top of the window sill
        add_box(win, (x0 + 0.04, y0 + 0.029, wall + 0.01), (x1 - 0.04, y0 + 0.035, wall + 0.14), "lamp-amber")

        self.room.hotspot("window", win.finish("window"), strict=False)

    # --- 10. Starchy's cluttered desk with flickering lamp & takeaway boxes (`hit_desk`) ---

    def starchys_desk(self) -> None:
        dk = self.room.body()
        # Positioned right-center, leaving wide open middle floor and keeping window unobstructed!
        x0, x1 = 0.88, 2.74
        z_back, z_front = -2.84, -2.02
        mx = 0.5 * (x0 + x1)
        y_top = 0.80

        # Twin heavy wood pedestals (left & right drawers) + recessed kneehole modesty panel
        add_bevel_box(dk, (x0 + 0.04, 0.0, z_back + 0.04), (x0 + 0.54, y_top - 0.06, z_front - 0.04), "desk-wood", bevel=0.010)
        add_bevel_box(dk, (x1 - 0.54, 0.0, z_back + 0.04), (x1 - 0.04, y_top - 0.06, z_front - 0.04), "desk-wood", bevel=0.010)
        add_box(dk, (x0 + 0.02, 0.0, z_back + 0.02), (x0 + 0.56, 0.08, z_front - 0.02), "desk-dark")
        add_box(dk, (x1 - 0.56, 0.0, z_back + 0.02), (x1 - 0.02, 0.08, z_front - 0.02), "desk-dark")
        add_box(dk, (x0 + 0.52, 0.14, z_front - 0.14), (x1 - 0.52, y_top - 0.06, z_front - 0.06), "desk-dark")
        # Front modesty frame moulding & battered nameplate ("STARCHY" crooked slightly!)
        add_box(dk, (x0 + 0.60, 0.24, z_front - 0.06), (x1 - 0.60, 0.66, z_front - 0.035), "desk-wood")
        add_box(dk, (mx - 0.24, 0.42, z_front - 0.035), (mx + 0.24, 0.58, z_front - 0.015), "door-frame", rot_z_deg=1.6)
        add_box(dk, (mx - 0.21, 0.44, z_front - 0.015), (mx + 0.21, 0.56, z_front - 0.006), "brass", rot_z_deg=1.6)

        # Front drawer faces & brass handles on both pedestals (one bottom-right drawer ajar!)
        for ped_x0, ped_x1, is_right in ((x0 + 0.07, x0 + 0.51, False), (x1 - 0.51, x1 - 0.07, True)):
            for row in range(3):
                dy0 = 0.11 + row * 0.205
                dy1 = dy0 + 0.18
                pull = 0.07 if (is_right and row == 1) else 0.0
                add_bevel_box(dk, (ped_x0, dy0, z_front - 0.05), (ped_x1, dy1, z_front - 0.01 + pull), "desk-top", bevel=0.006)
                dmx = 0.5 * (ped_x0 + ped_x1)
                dmy = 0.5 * (dy0 + dy1)
                add_box(dk, (dmx - 0.065, dmy - 0.016, z_front - 0.01 + pull), (dmx + 0.065, dmy + 0.016, z_front + 0.022 + pull), "brass")

        # Thick scarred wooden desktop + green blotter pad
        add_bevel_box(dk, (x0 - 0.04, y_top - 0.065, z_back - 0.03), (x1 + 0.04, y_top, z_front + 0.04), "desk-top", bevel=0.010)
        add_box(dk, (mx - 0.42, y_top, z_front - 0.54), (mx + 0.36, y_top + 0.010, z_front - 0.08), "desk-blotter")

        # FLICKERING DESK LAMP on the right corner of the desk (keeps window on left completely clear!)
        lx, lz = x1 - 0.24, z_back + 0.24
        # Weighted vintage brass base
        add_lathe(dk, lx, lz, [(y_top, 0.105), (y_top + 0.032, 0.095), (y_top + 0.055, 0.040)], "brass", sides=12)
        # Articulated gooseneck / twin-jointed brass arm leaning over the blotter
        add_tube(
            dk,
            [
                (lx, y_top + 0.05, lz),
                (lx + 0.04, y_top + 0.26, lz - 0.04),
                (lx - 0.06, y_top + 0.44, lz + 0.02),
                (lx - 0.18, y_top + 0.46, lz + 0.08),
            ],
            0.013,
            "brass",
            sides=8,
        )
        # Sculpted faceted emerald-enamel banker's shade hood with brass end-caps (not a raw box!)
        sx_l, sy_l, sz_l = lx - 0.20, y_top + 0.41, lz + 0.09
        bm_dk = dk.bm
        arch_l = []
        arch_r = []
        for si in range(7):
            a = math.radians(-15.0 + 210.0 * si / 6.0)
            ay = sy_l + 0.02 + 0.072 * math.sin(a)
            az = sz_l + 0.072 * math.cos(a)
            arch_l.append(bm_dk.verts.new(blender((sx_l - 0.135, ay, az))))
            arch_r.append(bm_dk.verts.new(blender((sx_l + 0.135, ay, az))))
        hood_faces = [bm_dk.faces.new((arch_l[si], arch_r[si], arch_r[si + 1], arch_l[si + 1])) for si in range(6)]
        _paint(dk, hood_faces, "lamp-shade", smooth=True, recalc=True)
        for cap_x in (sx_l - 0.14, sx_l + 0.14):
            add_bevel_box(dk, (cap_x - 0.012, sy_l + 0.01, sz_l - 0.072), (cap_x + 0.012, sy_l + 0.092, sz_l + 0.072), "brass", bevel=0.004)
        add_lathe(dk, sx_l, sz_l + 0.01, [(sy_l - 0.055, 0.030), (sy_l - 0.015, 0.048), (sy_l + 0.025, 0.030)], "bulb", sides=10)
        # Subtle warm glowing pool on the desk blotter directly under the lamp
        add_lathe(dk, sx_l - 0.06, sz_l + 0.08, [(y_top + 0.0105, 0.28), (y_top + 0.012, 0.27)], "lamp-amber", sides=14, smooth=False, scale_z=0.68)

        # Clutter on the desk:
        # 1) Messy stacks of manila case files & open dossier on blotter
        add_box(dk, (x0 + 0.08, y_top, z_back + 0.12), (x0 + 0.44, y_top + 0.042, z_back + 0.44), "paper-manila", rot_y_deg=6.0)
        add_box(dk, (x0 + 0.10, y_top + 0.042, z_back + 0.14), (x0 + 0.42, y_top + 0.078, z_back + 0.42), "paper", rot_y_deg=-9.0)
        add_box(dk, (x0 + 0.12, y_top + 0.078, z_back + 0.16), (x0 + 0.40, y_top + 0.112, z_back + 0.40), "paper-manila", rot_y_deg=12.0)
        add_box(dk, (mx - 0.24, y_top + 0.010, z_front - 0.42), (mx + 0.06, y_top + 0.024, z_front - 0.16), "paper-cream", rot_y_deg=-5.0)
        # 2) Chunky vintage black rotary telephone (left-front corner of desk)
        tx, tz = x0 + 0.30, z_front - 0.22
        add_bevel_box(dk, (tx - 0.10, y_top, tz - 0.09), (tx + 0.10, y_top + 0.10, tz + 0.09), "iron", bevel=0.014)
        add_lathe(dk, tx, tz + 0.085, [(y_top + 0.03, 0.048), (y_top + 0.075, 0.048)], "paper-cream", sides=10)
        # Telephone handset resting across the cradle
        add_tube(dk, [(tx - 0.12, y_top + 0.125, tz), (tx, y_top + 0.145, tz), (tx + 0.12, y_top + 0.125, tz)], [0.028, 0.016, 0.028], "iron", sides=8)
        # 3) Stained red detective's coffee mug
        add_lathe(dk, mx + 0.24, z_front - 0.18, [(y_top + 0.01, 0.042), (y_top + 0.105, 0.045)], "mug", sides=10)
        add_lathe(dk, mx + 0.24, z_front - 0.18, [(y_top + 0.095, 0.036), (y_top + 0.102, 0.036)], "coffee", sides=10)
        # 4) Folded takeaway boxes with chopsticks on the desk!
        add_takeaway_box(dk, x1 - 0.52, y_top, z_front - 0.20, rot_y=-18.0, chopsticks=True)
        add_takeaway_box(dk, x1 - 0.36, y_top, z_front - 0.34, rot_y=28.0, chopsticks=False)

        # Battered wooden banker's swivel chair tucked behind Starchy's desk
        chx, chz = mx - 0.05, z_back - 0.26
        add_lathe(dk, chx, chz, [(0.02, 0.032), (0.44, 0.026)], "iron", sides=8)
        for k in range(4):
            a = math.radians(45.0 + k * 90.0)
            add_tube(dk, [(chx, 0.12, chz), (chx + 0.24 * math.cos(a), 0.03, chz + 0.24 * math.sin(a))], 0.020, "chair-wood", sides=6)
        add_bevel_box(dk, (chx - 0.26, 0.44, chz - 0.24), (chx + 0.26, 0.51, chz + 0.24), "chair-wood", bevel=0.014)
        add_bevel_box(dk, (chx - 0.24, 0.51, chz - 0.22), (chx + 0.24, 0.56, chz + 0.22), "chair-pad", bevel=0.018)
        # Curved spindle backrest rising visibly behind the desk!
        for sx in (-0.21, -0.10, 0.0, 0.10, 0.21):
            add_tube(dk, [(chx + sx, 0.51, chz - 0.20), (chx + sx * 1.05, 1.02, chz - 0.24)], 0.014, "chair-wood", sides=6)
        add_bevel_box(dk, (chx - 0.27, 0.98, chz - 0.28), (chx + 0.27, 1.09, chz - 0.18), "chair-wood", bevel=0.016)

        desk_sign = self.room.sign("desk-nameplate", "STARCHY", "ink", 0.072, (mx, 0.50, z_front - 0.002), turn=(0.0, 0.0, 1.6), spacing=1.10)
        self.room.hotspot("desk", dk.finish("desk"), desk_sign, strict=False)

    # --- 11. Dented metal filing cabinets (`hit_filing-cabinet`) ---

    def filing_cabinet(self) -> None:
        wall = self.wall
        fc = self.room.body()
        # Tall 4-drawer steel cabinet + shorter 3-drawer companion against back-right wall
        z_back = wall + 0.08
        z_front = z_back + 0.62

        # Cabinet A (tall 4-drawer, x = 3.32 .. 3.94, height 1.56 m)
        ax0, ax1 = 3.32, 3.94
        add_bevel_box(fc, (ax0, 0.0, z_back), (ax1, 1.56, z_front), "cabinet-metal", bevel=0.010)
        add_box(fc, (ax0 - 0.01, 0.0, z_back), (ax1 + 0.01, 0.06, z_front + 0.01), "cabinet-dark")
        for row in range(4):
            dy0 = 0.08 + row * 0.36
            dy1 = dy0 + 0.33
            is_jammed = (row == 2)
            pull = 0.24 if is_jammed else 0.0
            # Drawer box & recessed shadow interior if pulled open
            if is_jammed:
                add_box(fc, (ax0 + 0.04, dy0 + 0.02, z_front - 0.04), (ax1 - 0.04, dy1 - 0.02, z_front + pull), "cabinet-dark")
                # Overflowing tilted manila folders & white papers sticking up out of the open drawer!
                for k, (fz, tilt_x, col) in enumerate((
                    (z_front + 0.04, -10.0, "paper-manila"),
                    (z_front + 0.09, 8.0, "paper"),
                    (z_front + 0.14, -14.0, "paper-manila"),
                    (z_front + 0.18, 12.0, "paper-cream"),
                )):
                    add_box(fc, (ax0 + 0.07, dy0 + 0.06, fz - 0.012), (ax1 - 0.07, dy1 + 0.09 + (k % 2) * 0.03, fz + 0.012), col, rot_x_deg=tilt_x)
            add_bevel_box(fc, (ax0 + 0.03, dy0, z_front - 0.01 + pull), (ax1 - 0.03, dy1, z_front + 0.032 + pull), "cabinet-drawer", bevel=0.006)
            dmx = 0.5 * (ax0 + ax1)
            dmy = 0.5 * (dy0 + dy1)
            # Brass label slot + white card + metal drawer handle
            add_box(fc, (dmx - 0.075, dmy + 0.04, z_front + 0.030 + pull), (dmx + 0.075, dmy + 0.105, z_front + 0.044 + pull), "brass")
            add_box(fc, (dmx - 0.058, dmy + 0.052, z_front + 0.042 + pull), (dmx + 0.058, dmy + 0.092, z_front + 0.049 + pull), "paper-cream")
            add_box(fc, (dmx - 0.060, dmy - 0.055, z_front + 0.030 + pull), (dmx + 0.060, dmy - 0.022, z_front + 0.062 + pull), "chrome")

        # Cabinet B (shorter 3-drawer companion, x = 3.98 .. 4.56, height 1.20 m)
        bx0, bx1 = 3.98, 4.56
        add_bevel_box(fc, (bx0, 0.0, z_back), (bx1, 1.20, z_front), "cabinet-metal", bevel=0.010)
        add_box(fc, (bx0 - 0.01, 0.0, z_back), (bx1 + 0.01, 0.06, z_front + 0.01), "cabinet-dark")
        for row in range(3):
            dy0 = 0.08 + row * 0.36
            dy1 = dy0 + 0.33
            add_bevel_box(fc, (bx0 + 0.03, dy0, z_front - 0.01), (bx1 - 0.03, dy1, z_front + 0.030), "cabinet-drawer", bevel=0.006)
            dmx = 0.5 * (bx0 + bx1)
            dmy = 0.5 * (dy0 + dy1)
            add_box(fc, (dmx - 0.072, dmy + 0.04, z_front + 0.028), (dmx + 0.072, dmy + 0.102, z_front + 0.042), "brass")
            add_box(fc, (dmx - 0.055, dmy + 0.052, z_front + 0.040), (dmx + 0.055, dmy + 0.090, z_front + 0.047), "paper-cream")
            add_box(fc, (dmx - 0.058, dmy - 0.055, z_front + 0.028), (dmx + 0.058, dmy - 0.022, z_front + 0.060), "chrome")

        # Props perched on top of the filing cabinets:
        # 1) Cardboard archive box of unpaid bills on tall cabinet
        add_bevel_box(fc, (ax0 + 0.06, 1.56, z_back + 0.08), (ax1 - 0.06, 1.84, z_front - 0.08), "paper-manila", bevel=0.008)
        add_box(fc, (ax0 + 0.04, 1.81, z_back + 0.06), (ax1 - 0.04, 1.87, z_front - 0.06), "paper")
        add_box(fc, (0.5 * (ax0 + ax1) - 0.09, 1.66, z_front - 0.082), (0.5 * (ax0 + ax1) + 0.09, 1.74, z_front - 0.072), "poster-red")
        # 2) Takeaway boxes & dusty potted fern/cactus on shorter cabinet
        add_takeaway_box(fc, bx0 + 0.18, 1.20, z_front - 0.24, rot_y=15.0, chopsticks=True)
        add_takeaway_box(fc, bx0 + 0.36, 1.20, z_back + 0.24, rot_y=-25.0, chopsticks=False)
        # Small tired desk plant in terracotta pot on top of shorter cabinet
        px, pz = bx1 - 0.14, z_front - 0.18
        add_lathe(fc, px, pz, [(1.20, 0.045), (1.30, 0.068), (1.32, 0.072)], "sofa-worn", sides=10)
        for deg in (-30, 35, 115, 195, 265):
            a = math.radians(deg)
            add_tube(fc, [(px, 1.31, pz), (px + 0.06 * math.cos(a), 1.44, pz + 0.06 * math.sin(a)), (px + 0.11 * math.cos(a), 1.39, pz + 0.11 * math.sin(a))], [0.012, 0.016, 0.005], "leaf", sides=5)

        self.room.hotspot("filing-cabinet", fc.finish("filing-cabinet"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("detectives-office", COLOURS, content=DEFAULT_CONTENT)
    office = DetectivesOffice(room)
    office.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
