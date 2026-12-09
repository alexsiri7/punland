"""Paws's old bedroom in Literal Village (`scene/literal-village`), Act 3: his childhood bedroom at
his mum's tidy family house where he hides and scrolls on his bed for a few days until he works out
it was Bark.

Warm, clean, a bit dull, and small for him now — the exact opposite of his grimy dusk bedsit on
Gutter Lane (`scene/paws-room`), while staying inside the STYLE.md palette (warmer and brighter,
no primaries or candy pastels, flat base colours, two-tone toon shading in the renderer).

Layout (matching `scene/paws-room`'s floor & camera so all existing walkTo points work as-is):
- Left back wall (`hit_door`, `leaf_door`, `spawn_door`): tidy cream-painted family bedroom door
  with moulded architrave, brass handle, bedroom name plaque "PAWS" and wall coat hook. Mum is
  downstairs.
- Left-of-centre back wall (`hit_bed`, `seat_bed` with `kind: "bench"`): teenage single honey-pine
  bed (slightly small for him now) with slatted headboard, sculpted plaid/striped duvet folded back
  over cream sheets, pillows, and a glowing smartphone + charging cable plugged into the wall
  beside the pillow (where he scrolls).
- Above the bed: a framed school certificate and straight school posters ("TIMES TABLES",
  "CHORDS"), plus the pinned postcard of Punland's lights (`hit_postcard`) with its dusk skyline,
  glowing city lights and "PUNLAND" caption.
- Between bed and window: Paws's empty beginner's guitar stand (he took his guitar with him).
- Centre back wall (`hit_window`): clean cream casement window with neat tied-back curtains, warm
  daylight outside showing a bright green field, wooden farm fence, and a literal cow being a cow,
  over a tidy painted radiator.
- Centre-right back wall (`hit_wardrobe`): straight, level honey-pine family wardrobe with both
  doors open on his school jumper and Gran's chunky knitted jumper with a five-string guitar
  knitted onto the front, topped with tidy childhood board-game boxes.
- Right corner (dressing only): small honey-pine study desk with drawers, tucked wooden chair, warm
  desk lamp, stack of school notebooks, pencil pot, wall corkboard, wooden bookshelf with books &
  metronome, framed "GRADE 1 GUITAR" certificate, and wastepaper bin.
- Floor: warm honey-pine floorboards and a straight, tidy woven bedroom rug; hanging drum lampshade
  overhead; closed-set interior shell (`Room.shell` + `Room.dress`) so close-ups and reverse views
  show zero void.

    blender -b --factory-startup --python art/blender/literal-village.py -- \\
        --out frontend/public/models/scenes/literal-village.glb \\
        [--previews docs/screenshots/blender/literal-village]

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
from lib.scene import FRONT, SCENE_HEIGHT, SCENE_WIDTH, UP, Room
from lib.preview import render

# Warm, clean, slightly dull family-house palette inside STYLE.md's muted aesthetic
# (no primaries, no candy pastels; warmer and brighter than the Punland bedsit).
# Glow materials (`window-glow*`, `lamp-glow`, `bulb`, `screen-glow`, `neon`, `lamp-amber`)
# match look.ts GLOW_MATERIALS (`name.split('.')[0]`).
COLOURS = {
    # Warm honey-pine floorboards & tidy woven bedroom rug
    "boards": "#9A7550",
    "boards-alt": "#A8815B",
    "board-seams": "#6D4F35",
    "rug-base": "#697B8A",
    "rug-border": "#C49758",
    "rug-stripe": "#DDD2BC",
    "rug-accent": "#5A807A",
    "rug-fringe": "#E4DACA",
    # Clean cream-putty wallpaper, warm dado wainscot & crisp painted woodwork
    "wall": "#DFD4BE",
    "wall-stripe": "#D4C8B0",
    "wall-dado": "#C5B99F",
    "wall-side": "#D2C6B0",
    "trim-cream": "#EAE2D2",
    "trim-shade": "#D4C9B6",
    "cornice": "#CBBFA9",
    "hallway": "#4D453E",
    # Tidy painted bedroom door & warm brass hardware
    "door-frame": "#EAE2D2",
    "door-paint": "#E3DAC8",
    "door-panel": "#D2C8B5",
    "door-trim": "#EFE8DA",
    "brass": "#C9A45E",
    "iron": "#3A3942",
    "iron-mid": "#555460",
    "chrome": "#A6A3AE",
    "rubber": "#48464E",
    # Matching warm honey-pine bedroom furniture (bed, wardrobe, desk, chair, shelf)
    "pine": "#B68757",
    "pine-light": "#C89B6B",
    "pine-dark": "#8F653D",
    "pine-trim": "#D6AC7C",
    "wardrobe-inside": "#6C4E34",
    "wardrobe-shadow": "#4C3726",
    # Single bed bedding, pillows, smartphone & charger
    "mattress": "#E2DACB",
    "sheet": "#ECE6DA",
    "pillow": "#E8E1D3",
    "pillow-seam": "#C7BDA9",
    "duvet-main": "#4F6B82",
    "duvet-stripe": "#6C899E",
    "duvet-check": "#C89854",
    "duvet-fold": "#DDD4C2",
    "phone-body": "#2B2C34",
    "screen-glow": "#8AC4C8",  # self-lit glow: glowing smartphone screen on pillow
    "cable": "#E8E4DC",
    "storage-box": "#6A7C74",
    # School jumper & Gran's knitted five-string guitar jumper
    "school-jumper": "#3F5D4E",
    "school-trim": "#C99A54",
    "school-shirt": "#E8E4DC",
    "gran-wool": "#A84E43",
    "gran-rib": "#883B33",
    "gran-pattern": "#D9C398",
    "gran-guitar": "#C9964E",
    "gran-neck": "#5C402E",
    "gran-string": "#EDE6D8",
    "hanger": "#B89464",
    # Window curtains, radiator & daylight Literal Village countryside outside
    # All `window-glow.*` names stay unlit in both look.ts & preview.py so the outdoor
    # daylight landscape never catches dark interior wall shadows.
    "window-glow.sky": "#9DC2D6",
    "window-glow.horizon": "#D8DFD4",
    "window-glow.cloud": "#EDEBE3",
    "window-glow.sun": "#F2DC9B",
    "window-glow.hill-far": "#8AA486",
    "window-glow.hill-mid": "#6E9462",
    "window-glow.field": "#5D8A4D",
    "window-glow.field-alt": "#6C9A5A",
    "window-glow.tree-crown": "#486E42",
    "window-glow.tree-trunk": "#6F533B",
    "window-glow.fence": "#B99164",
    "window-glow.fence-shade": "#947049",
    "window-glow.cow-white": "#EDE8DC",
    "window-glow.cow-shade": "#D4CEC0",
    "window-glow.cow-spot": "#3B3432",
    "window-glow.cow-muzzle": "#D8B3A2",
    "window-glow.cow-horn": "#C9B996",
    "curtain": "#647E7C",
    "curtain-fold": "#506867",
    "curtain-tie": "#D6C8A8",
    "radiator": "#E4DDD0",
    "radiator-shade": "#CFC6B6",
    "terracotta": "#B56A4E",
    "plant-leaf": "#4C724E",
    # Hanging fabric drum lampshade & desk lamp
    "lamp-glow": "#F4DFAC",  # self-lit glow: warm cream lamp shade lit from inside
    "bulb": "#FFE6A8",  # self-lit glow: warm light bulb
    "lamp-shade-trim": "#C49A5C",
    "lamp-base": "#5A7574",
    "cord": "#3B383E",
    # Postcard of Punland's lights (`hit_postcard`)
    "paper": "#EAE2D2",
    "paper-warm": "#DFD4BC",
    "ink": "#2A1C1A",
    "dusk-sky": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "skyline-far": "#4A4A5E",
    "skyline-near": "#2F2D35",
    "neon": "#E86E9A",  # self-lit glow: tiny Punland neon accent on postcard
    "lamp-amber": "#E8B566",  # self-lit glow: Punland city lights on postcard
    "pin-red": "#B84A3E",
    # School posters, certificates, corkboard, desk books & childhood dressing
    "frame-wood": "#7A573B",
    "frame-dark": "#4B3626",
    "poster-blue": "#5A7894",
    "poster-teal": "#5A8E86",
    "poster-ochre": "#C99A54",
    "poster-red": "#B84A3E",
    "poster-sage": "#648266",
    "poster-violet": "#7E7498",
    "cork": "#B88C5E",
    "seal-gold": "#D4A850",
    "book-red": "#A84A3E",
    "book-blue": "#4D6984",
    "book-green": "#4D7058",
    "book-ochre": "#C6954E",
    "book-violet": "#75698E",
    "box-teal": "#56807C",
    "box-ochre": "#C49452",
    "box-cream": "#DFD5C0",
    "bin-body": "#8B6948",
    "scarf": "#4A6680",
    "scarf-stripe": "#C99A54",
}

#: Layout metadata matching `scene/paws-room`'s floor, camera and existing walkTo points (#709).
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/literal-village",
    "label": "LITERAL VILLAGE · MUM'S HOUSE",
    "place": {"verb": "In", "name": "My old room"},
    "start": {"x": -2.35, "z": -0.59},
    "walkable": [
        {"x": -4.09, "z": -2.06},
        {"x": 4.23, "z": -2.06},
        {"x": 3.38, "z": 0.0},
        {"x": -3.38, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.6, "z": -1.6}},
        {"id": "bed", "target": {"node": "bed"}, "walkTo": {"x": -2.2, "z": -1.8}},
        {"id": "postcard", "target": {"node": "postcard"}, "walkTo": {"x": -1.2, "z": -1.9}},
        {"id": "window", "target": {"node": "window"}, "walkTo": {"x": 0.0, "z": -1.9}},
        {"id": "wardrobe", "target": {"node": "wardrobe"}, "walkTo": {"x": 1.2, "z": -1.9}},
    ],
}

WALL_LEFT = -8.6
RIGHT_CORNER = 4.65
WALL_TOP = 4.65
SKIRTING_Y = 0.16
DADO_Y = 0.98
CORNICE_Y = 3.58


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
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    px, py, pz = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(p)) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    orig_faces = {bm.faces.new([vs[i] for i in q]) for q in quads}
    slot = _slot(body, part)
    for f in orig_faces:
        f.material_index = slot
    if bevel > 0.0:
        edges = list({e for f in orig_faces for e in f.edges})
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
        bev_faces = {f for f in res.get("faces", []) if f.is_valid}
        bev_verts = [v for v in res.get("verts", []) if v.is_valid]
        touched_faces = {f for v in bev_verts for f in v.link_faces if f.is_valid}
        faces = [f for f in (orig_faces | bev_faces | touched_faces) if f.is_valid]
    else:
        faces = list(orig_faces)
    if abs(rot_x_deg) > 1e-4 or abs(rot_y_deg) > 1e-4 or abs(rot_z_deg) > 1e-4:
        rx, ry, rz = math.radians(rot_x_deg), math.radians(rot_y_deg), math.radians(rot_z_deg)
        cx, sx = math.cos(rx), math.sin(rx)
        cy, sy = math.cos(ry), math.sin(ry)
        cz, sz = math.cos(rz), math.sin(rz)
        touched = {v for f in faces if f.is_valid for v in f.verts}
        for v in touched:
            gx, gy, gz = v.co.x, v.co.z, -v.co.y
            dx, dy, dz = gx - px, gy - py, gz - pz
            if abs(rot_x_deg) > 1e-4:
                dy, dz = dy * cx - dz * sx, dy * sx + dz * cx
            if abs(rot_z_deg) > 1e-4:
                dx, dy = dx * cz - dy * sz, dx * sz + dy * cz
            if abs(rot_y_deg) > 1e-4:
                dx, dz = dx * cy + dz * sy, -dx * sy + dz * cy
            v.co = blender((px + dx, py + dy, pz + dz))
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
            bm.verts.new(
                blender(
                    (
                        cx + r * math.cos(2 * math.pi * k / sides),
                        y,
                        cz + r * scale_z * math.sin(2 * math.pi * k / sides),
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
    *,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    """Extruded irregular 2D polygon slab parallel to XY plane from z0 to z1 (glTF axes)."""
    px, py = (pivot[0], pivot[1]) if pivot is not None else (
        sum(x for x, _ in pts_xy) / len(pts_xy),
        sum(y for _, y in pts_xy) / len(pts_xy),
    )
    rz = math.radians(rot_z_deg)
    cz, sz = math.cos(rz), math.sin(rz)

    def xf(x: float, y: float) -> tuple[float, float]:
        if abs(rot_z_deg) <= 1e-4:
            return (x, y)
        dx, dy = x - px, y - py
        return (px + dx * cz - dy * sz, py + dx * sz + dy * cz)

    bm = body.bm
    back = [bm.verts.new(blender((*xf(x, y), z0))) for x, y in pts_xy]
    front = [bm.verts.new(blender((*xf(x, y), z1))) for x, y in pts_xy]
    n = len(pts_xy)
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((back[i], back[j], front[j], front[i])))
    _paint(body, faces, part, smooth=False)


class LiteralVillageRoom:
    """Paws's warm, tidy, slightly dull childhood bedroom in Literal Village."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m (matches scene/paws-room)
        self.body = room.body()
        # Clean generous daylight casement window on the centre back wall
        self.win_x0, self.win_x1 = -0.50, 0.86
        self.win_y0, self.win_y1 = 1.18, 2.94

    def build_all(self) -> None:
        self.ground()
        self.shell()
        self.back_wall_and_decor()
        self.guitar_stand()
        self.radiator_and_lamp()
        self.study_desk_and_shelf()
        self.body.finish("bedroom-shell")

        self.bedroom_door()
        self.single_bed()
        self.punland_postcard()
        self.daylight_window()
        self.family_wardrobe()

    # --- 1. Warm honey-pine floorboards & tidy bedroom rug ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Contract `floor` at y = 0, front edge at FRONT (0.015 <= 0.02)
        room.floor([(WALL_LEFT, wall), (RIGHT_CORNER, wall), (RIGHT_CORNER, FRONT), (WALL_LEFT, FRONT)], "boards")
        # Floor continuation behind the front walk line toward the camera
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

        # Clean staggered honey-pine floorboards
        z, row = wall, 0
        plank_d = 0.36
        z_max = room.front - 0.05
        x_max = RIGHT_CORNER - 0.01
        while z < z_max:
            z_next = min(z + plank_d, z_max)
            offset = (row * 1.17) % 1.95
            x = WALL_LEFT + 0.05 + offset
            idx = row
            while x < x_max - 0.05:
                plank_w = 2.0 + 0.45 * ((idx * 3 + row) % 3)
                x_end = min(x + plank_w, x_max)
                if (idx + row) % 2 == 1:
                    body.plate(
                        [
                            (x + 0.008, 0.0012, z + 0.008),
                            (x_end - 0.008, 0.0012, z + 0.008),
                            (x_end - 0.008, 0.0012, z_next - 0.008),
                            (x + 0.008, 0.0012, z_next - 0.008),
                        ],
                        "boards-alt",
                        UP,
                    )
                if x_end < x_max - 0.02:
                    body.plate(
                        [
                            (x_end - 0.006, 0.0022, z),
                            (x_end + 0.006, 0.0022, z),
                            (x_end + 0.006, 0.0022, z_next),
                            (x_end - 0.006, 0.0022, z_next),
                        ],
                        "board-seams",
                        UP,
                    )
                x = x_end
                idx += 1
            body.plate(
                [
                    (WALL_LEFT + 0.05, 0.0022, z_next - 0.006),
                    (x_max, 0.0022, z_next - 0.006),
                    (x_max, 0.0022, z_next + 0.006),
                    (WALL_LEFT + 0.05, 0.0022, z_next + 0.006),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Tidy, straight woven bedroom rug laid squarely in the centre of the room
        rcx, rcz = 0.05, -1.14
        add_bevel_box(body, (rcx - 1.75, 0.002, rcz - 0.68), (rcx + 1.75, 0.012, rcz + 0.68), "rug-base", bevel=0.004)
        add_box(body, (rcx - 1.60, 0.012, rcz - 0.56), (rcx + 1.60, 0.015, rcz + 0.56), "rug-border")
        add_box(body, (rcx - 1.46, 0.015, rcz - 0.46), (rcx + 1.46, 0.018, rcz + 0.46), "rug-base")
        # Clean woven end stripes
        for sx in (-1.22, -1.04, 1.04, 1.22):
            add_box(body, (rcx + sx - 0.045, 0.018, rcz - 0.44), (rcx + sx + 0.045, 0.020, rcz + 0.44), "rug-stripe")
        add_box(body, (rcx - 0.68, 0.018, rcz - 0.24), (rcx + 0.68, 0.020, rcz + 0.24), "rug-accent")
        add_box(body, (rcx - 0.36, 0.020, rcz - 0.12), (rcx + 0.36, 0.022, rcz + 0.12), "rug-border")
        # Neat combed rug tassels on both ends
        for side_s in (-1.0, 1.0):
            for k in range(9):
                fz = rcz - 0.56 + k * 0.14
                add_box(
                    body,
                    (rcx + side_s * 1.75, 0.002, fz - 0.022),
                    (rcx + side_s * 1.85, 0.008, fz + 0.022),
                    "rug-fringe",
                )

    # --- 2. Closed-set interior shell (`Room.shell` + `Room.dress`) ---

    def shell(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        left_min, _ = room.sides(wall)
        if WALL_LEFT > left_min:
            raise ValueError(f"left wall {WALL_LEFT} is inside {left_min}")

        rc = RIGHT_CORNER
        fz = room.front
        # Closed set box with no ceiling slab so key light (-6, 9, 2) illuminates cleanly
        room.shell(body, WALL_LEFT, rc, wall, WALL_TOP, "wall-side", floor="boards")
        # Raise front wall and far-front side walls (z >= 2.5) to y = 6.6 so reverse.png shows zero void
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (rc + 0.2, 6.6, fz + 0.2), "wall")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.5), (WALL_LEFT, 6.6, fz + 0.2), "wall-side")
        add_box(body, (rc, WALL_TOP, 2.5), (rc + 0.2, 6.6, fz + 0.2), "wall-side")

        # Visible right return wall: warm dado wainscot, cream skirting, dado rail, subtle stripes & cornice
        add_box(body, (rc - 0.026, 0.0, wall), (rc, WALL_TOP, wall + 0.026), "trim-shade")
        add_box(body, (rc - 0.022, SKIRTING_Y, wall), (rc, DADO_Y, fz), "wall-dado")
        add_box(body, (rc - 0.055, DADO_Y - 0.03, wall), (rc, DADO_Y + 0.04, fz), "trim-cream")
        add_box(body, (rc - 0.050, 0.0, wall), (rc, SKIRTING_Y, fz), "trim-cream")
        add_box(body, (rc - 0.13, CORNICE_Y, wall), (rc, CORNICE_Y + 0.14, fz), "trim-cream")
        add_box(body, (rc - 0.07, CORNICE_Y - 0.04, wall), (rc, CORNICE_Y + 0.02, fz), "cornice")
        sz = wall + 0.35
        while sz < fz - 0.3:
            add_box(body, (rc - 0.008, DADO_Y + 0.04, sz), (rc, CORNICE_Y - 0.04, sz + 0.20), "wall-stripe")
            sz += 0.48

        # Neat wall calendar & framed school pennant on the right return wall (seen in right close-ups & reverse)
        add_bevel_box(body, (rc - 0.035, 1.62, wall + 1.18), (rc - 0.006, 2.22, wall + 1.64), "paper", bevel=0.004)
        add_box(body, (rc - 0.040, 1.96, wall + 1.22), (rc - 0.032, 2.18, wall + 1.60), "poster-sage")
        for r_i in range(4):
            add_box(body, (rc - 0.039, 1.68 + r_i * 0.06, wall + 1.24), (rc - 0.033, 1.71 + r_i * 0.06, wall + 1.58), "trim-shade")

        # Dress outer left wall (`Room.dress`) so left-facing close-ups see warm family bedroom decor
        parts = {
            "wainscot": "wall-dado",
            "rail": "trim-cream",
            "skirting": "trim-cream",
            "frame": "frame-wood",
            "picture": "paper",
            "poster": "paper",
            "poster-mark": "poster-blue",
        }
        room.dress(body, WALL_LEFT, wall, 1.0, parts, DADO_Y, SKIRTING_Y, pictures=(1.6, 4.4), poster=6.2)

        # Dress front wall behind cam_main so reverse.png shows a tidy, warm family bedroom wall
        add_box(body, (WALL_LEFT, 0.0, fz - 0.015), (rc, WALL_TOP, fz), "wall")
        add_box(body, (WALL_LEFT, SKIRTING_Y, fz - 0.028), (rc, DADO_Y, fz), "wall-dado")
        add_box(body, (WALL_LEFT, DADO_Y - 0.03, fz - 0.055), (rc, DADO_Y + 0.04, fz), "trim-cream")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.050), (rc, SKIRTING_Y, fz), "trim-cream")
        fx_s = -8.0
        while fx_s < rc - 0.3:
            add_box(body, (fx_s, DADO_Y + 0.04, fz - 0.022), (fx_s + 0.20, 5.2, fz - 0.014), "wall-stripe")
            fx_s += 0.48
        # Tidy framed Literal Village cross-stitch / motto on the front wall (visible in reverse.png)
        add_bevel_box(body, (-1.05, 1.70, fz - 0.065), (1.05, 2.48, fz - 0.020), "frame-wood", bevel=0.008)
        add_box(body, (-0.96, 1.79, fz - 0.075), (0.96, 2.39, fz - 0.055), "paper")
        room.sign("front-motto-1", "LITERAL VILLAGE", "school-jumper", 0.135, (0.0, 2.20, fz - 0.084), turn=(0, 180, 0), spacing=1.10)
        room.sign("front-motto-2", "A PLACE WHERE THINGS ARE WHAT THEY SAY", "ink", 0.080, (0.0, 1.94, fz - 0.084), turn=(0, 180, 0), spacing=1.06)

    # --- 3. Back wall, dado rail, school posters & framed certificates ---

    def back_wall_and_decor(self) -> None:
        wall, body = self.wall, self.body
        wx0, wx1, wy0, wy1 = self.win_x0, self.win_x1, self.win_y0, self.win_y1
        depth = 0.22

        # Solid back wall built around the window opening
        for x0, x1, y0, y1 in (
            (WALL_LEFT, wx0, 0.0, WALL_TOP),
            (wx1, RIGHT_CORNER + 0.22, 0.0, WALL_TOP),
            (wx0, wx1, 0.0, wy0),
            (wx0, wx1, wy1, WALL_TOP),
        ):
            add_box(body, (x0, y0, wall - depth), (x1, y1, wall), "wall")

        # Lower warm dado wall band (split cleanly around the entrance doorway x = -4.52 .. -3.50)
        for seg_x0, seg_x1 in ((WALL_LEFT, -4.52), (-3.50, RIGHT_CORNER)):
            add_box(body, (seg_x0, SKIRTING_Y, wall), (seg_x1, DADO_Y, wall + 0.016), "wall-dado")
            add_bevel_box(body, (seg_x0, DADO_Y - 0.032, wall), (seg_x1, DADO_Y + 0.036, wall + 0.048), "trim-cream", bevel=0.006)
            add_bevel_box(body, (seg_x0, 0.0, wall), (seg_x1, SKIRTING_Y, wall + 0.045), "trim-cream", bevel=0.005)

        # Clean subtle vertical wallpaper stripes above the dado rail
        sx = -5.6
        while sx < RIGHT_CORNER - 0.1:
            sw = 0.20
            if sx + sw > -4.52 and sx < -3.50:
                add_box(body, (sx, 2.38, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.006), "wall-stripe")
            elif not (sx + sw > wx0 - 0.02 and sx < wx1 + 0.02):
                add_box(body, (sx, DADO_Y + 0.04, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.006), "wall-stripe")
            else:
                add_box(body, (sx, wy1 + 0.04, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.006), "wall-stripe")
            sx += 0.48

        # Clean moulded ceiling cornice along the back wall
        add_box(body, (WALL_LEFT, CORNICE_Y, wall), (RIGHT_CORNER, CORNICE_Y + 0.14, wall + 0.13), "trim-cream")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.04, wall), (RIGHT_CORNER, CORNICE_Y + 0.02, wall + 0.065), "cornice")

        # School posters and framed certificates above the bed, left of the postcard

        # A school poster, "TIMES TABLES"
        px1, py1, pw1, ph1 = -2.94, 2.10, 0.50, 0.64
        zp = wall + 0.010
        add_bevel_box(body, (px1 - pw1 * 0.5, py1 - ph1 * 0.5, zp), (px1 + pw1 * 0.5, py1 + ph1 * 0.5, zp + 0.012), "paper", bevel=0.003)
        add_box(body, (px1 - pw1 * 0.5 + 0.03, py1 + ph1 * 0.5 - 0.14, zp + 0.011), (px1 + pw1 * 0.5 - 0.03, py1 + ph1 * 0.5 - 0.03, zp + 0.016), "poster-blue")
        # Clean grid of multiplication columns
        for col_i in range(3):
            cx_g = px1 - 0.14 + col_i * 0.14
            for row_i in range(5):
                ry_g = py1 + 0.10 - row_i * 0.08
                col_bar = "poster-teal" if row_i % 2 == 0 else "trim-shade"
                add_box(body, (cx_g - 0.052, ry_g - 0.022, zp + 0.011), (cx_g + 0.052, ry_g + 0.022, zp + 0.016), col_bar)
        # Neat brass thumbtacks at top corners
        for s in (-1.0, 1.0):
            add_lathe(body, px1 + s * (pw1 * 0.5 - 0.035), zp + 0.018, [(py1 + ph1 * 0.5 - 0.035, 0.012), (py1 + ph1 * 0.5 - 0.018, 0.012)], "brass", sides=8)
        self.room.sign("poster-times", "TIMES TABLES", "paper", 0.062, (px1, py1 + ph1 * 0.5 - 0.085, zp + 0.022), spacing=1.06)

        # A framed school certificate with a gold seal and ribbon
        cx1, cy1, cw1, ch1 = -2.22, 2.34, 0.58, 0.44
        add_bevel_box(body, (cx1 - cw1 * 0.5, cy1 - ch1 * 0.5, zp), (cx1 + cw1 * 0.5, cy1 + ch1 * 0.5, zp + 0.034), "frame-wood", bevel=0.006)
        add_box(body, (cx1 - cw1 * 0.5 + 0.035, cy1 - ch1 * 0.5 + 0.035, zp + 0.030), (cx1 + cw1 * 0.5 - 0.035, cy1 + ch1 * 0.5 - 0.035, zp + 0.038), "paper")
        # Inner gold certificate border & text lines
        add_box(body, (cx1 - cw1 * 0.5 + 0.055, cy1 + ch1 * 0.5 - 0.068, zp + 0.037), (cx1 + cw1 * 0.5 - 0.055, cy1 + ch1 * 0.5 - 0.056, zp + 0.041), "seal-gold")
        add_box(body, (cx1 - cw1 * 0.5 + 0.055, cy1 - ch1 * 0.5 + 0.056, zp + 0.037), (cx1 + cw1 * 0.5 - 0.055, cy1 - ch1 * 0.5 + 0.068, zp + 0.041), "seal-gold")
        add_box(body, (cx1 - 0.16, cy1 + 0.01, zp + 0.037), (cx1 + 0.10, cy1 + 0.030, zp + 0.041), "ink")
        add_box(body, (cx1 - 0.14, cy1 - 0.045, zp + 0.037), (cx1 + 0.06, cy1 - 0.028, zp + 0.041), "trim-shade")
        # Gold wax seal & two little ribbon tails in bottom-right of certificate
        sx_c, sy_c = cx1 + 0.15, cy1 - 0.075
        add_poly_slab(body, [(sx_c - 0.028, sy_c), (sx_c - 0.005, sy_c), (sx_c - 0.018, sy_c - 0.065), (sx_c - 0.038, sy_c - 0.055)], zp + 0.037, zp + 0.042, "poster-red")
        add_poly_slab(body, [(sx_c + 0.005, sy_c), (sx_c + 0.028, sy_c), (sx_c + 0.038, sy_c - 0.055), (sx_c + 0.018, sy_c - 0.065)], zp + 0.037, zp + 0.042, "poster-red")
        add_lathe(body, sx_c, zp + 0.044, [(sy_c - 0.030, 0.028), (sy_c, 0.034), (sy_c + 0.030, 0.028)], "seal-gold", sides=10, smooth=False)
        self.room.sign("cert-1", "CERTIFICATE", "school-jumper", 0.056, (cx1, cy1 + 0.105, zp + 0.045), spacing=1.08)

        # A beginner's "CHORDS" poster under the certificate
        px2, py2, pw2, ph2 = -2.22, 1.66, 0.52, 0.44
        add_bevel_box(body, (px2 - pw2 * 0.5, py2 - ph2 * 0.5, zp), (px2 + pw2 * 0.5, py2 + ph2 * 0.5, zp + 0.012), "paper-warm", bevel=0.003)
        add_box(body, (px2 - pw2 * 0.5 + 0.03, py2 + ph2 * 0.5 - 0.11, zp + 0.011), (px2 + pw2 * 0.5 - 0.03, py2 + ph2 * 0.5 - 0.025, zp + 0.016), "poster-ochre")
        # Three miniature chord boxes with vertical string lines and finger dots
        for ch_i in range(3):
            bx_c = px2 - 0.15 + ch_i * 0.15
            by_c = py2 - 0.04
            add_box(body, (bx_c - 0.052, by_c - 0.09, zp + 0.011), (bx_c + 0.052, by_c + 0.07, zp + 0.016), "paper")
            add_box(body, (bx_c - 0.048, by_c + 0.052, zp + 0.016), (bx_c + 0.048, by_c + 0.068, zp + 0.020), "ink")
            for st_i in range(4):
                sx_s = bx_c - 0.036 + st_i * 0.024
                add_box(body, (sx_s - 0.004, by_c - 0.08, zp + 0.016), (sx_s + 0.004, by_c + 0.055, zp + 0.019), "iron-mid")
            for fr_i in range(3):
                fy_f = by_c - 0.06 + fr_i * 0.042
                add_box(body, (bx_c - 0.046, fy_f - 0.004, zp + 0.016), (bx_c + 0.046, fy_f + 0.004, zp + 0.019), "iron-mid")
            # Red finger dot
            dot_x = bx_c - 0.012 + (ch_i - 1) * 0.024
            dot_y = by_c - 0.018 + (ch_i % 2) * 0.042
            add_box(body, (dot_x - 0.013, dot_y - 0.013, zp + 0.019), (dot_x + 0.013, dot_y + 0.013, zp + 0.024), "poster-red")
        self.room.sign("poster-chords", "CHORDS", "ink", 0.056, (px2, py2 + ph2 * 0.5 - 0.068, zp + 0.022), spacing=1.08)

        # A light switch beside the door
        sw_x = -3.32
        add_bevel_box(body, (sw_x - 0.042, 1.24, wall + 0.006), (sw_x + 0.042, 1.36, wall + 0.028), "trim-cream", bevel=0.004)
        add_box(body, (sw_x - 0.012, 1.28, wall + 0.026), (sw_x + 0.012, 1.32, wall + 0.040), "trim-shade")

        # Neat wooden coat peg beside the door with a school scarf hanging straight
        add_bevel_box(body, (-3.44, 1.58, wall + 0.006), (-3.18, 1.69, wall + 0.032), "pine", bevel=0.005)
        for hx in (-3.37, -3.25):
            add_tube(body, [(hx, 1.635, wall + 0.030), (hx, 1.62, wall + 0.075), (hx, 1.655, wall + 0.085)], 0.009, "brass", sides=6)
        # Hanging school scarf on the right peg
        add_bevel_box(body, (-3.30, 1.06, wall + 0.048), (-3.20, 1.63, wall + 0.095), "scarf", bevel=0.010)
        for sy_sc in (1.16, 1.26, 1.44):
            add_box(body, (-3.305, sy_sc, wall + 0.050), (-3.195, sy_sc + 0.035, wall + 0.099), "scarf-stripe")

    # --- 4. The beginner's guitar stand, empty: he took the guitar ---

    def guitar_stand(self) -> None:
        """Tidy empty beginner's tripod guitar stand between the bed and window — empty because
        Paws took his guitar with him to Punland."""
        body = self.body
        gx, gz = -0.88, -2.96
        yaw = math.radians(-18.0)
        cy, sy = math.cos(yaw), math.sin(yaw)

        def pt(lx: float, ly: float, lz: float) -> Point:
            return (gx + lx * cy + lz * sy, ly, gz - lx * sy + lz * cy)

        # Three splayed tripod legs resting cleanly on y = 0 with rubber end caps
        for deg in (90, 210, 330):
            a = math.radians(deg)
            fx, fz = 0.21 * math.cos(a), 0.21 * math.sin(a)
            add_tube(body, [pt(0.0, 0.17, 0.0), pt(fx, 0.018, fz)], [0.013, 0.011], "iron", sides=6)
            add_lathe(body, *pt(fx, 0.0, fz)[::2], [(0.0, 0.019), (0.026, 0.016)], "rubber", sides=7)

        # Central telescoping tubular shaft & brass height collar
        add_tube(body, [pt(0.0, 0.11, 0.0), pt(0.0, 0.48, 0.0)], 0.016, "iron", sides=8)
        add_tube(body, [pt(0.0, 0.46, 0.0), pt(0.0, 0.51, 0.0)], 0.024, "brass", sides=8)
        add_tube(body, [pt(0.0, 0.50, 0.0), pt(0.0, 0.80, -0.02)], 0.012, "chrome", sides=8)

        # Lower U-shaped body cradle with padded rubber sleeves
        add_tube(body, [pt(0.0, 0.19, 0.0), pt(0.0, 0.17, 0.10)], 0.012, "iron", sides=6)
        for s in (-1.0, 1.0):
            add_tube(
                body,
                [pt(0.0, 0.17, 0.10), pt(s * 0.11, 0.17, 0.12), pt(s * 0.12, 0.20, 0.23), pt(s * 0.12, 0.28, 0.25)],
                [0.012, 0.014, 0.016, 0.014],
                "rubber",
                sides=7,
            )

        # The neck yoke, open and empty
        add_tube(body, [pt(0.0, 0.80, -0.02), pt(0.0, 0.81, 0.04)], 0.012, "iron-mid", sides=6)
        for s in (-1.0, 1.0):
            add_tube(
                body,
                [pt(0.0, 0.81, 0.04), pt(s * 0.046, 0.81, 0.07), pt(s * 0.046, 0.82, 0.135)],
                0.013,
                "rubber",
                sides=6,
            )
        add_tube(body, [pt(-0.046, 0.82, 0.130), pt(0.046, 0.82, 0.130)], 0.005, "brass", sides=5)

    # --- 5. Tidy painted radiator under window + warm drum ceiling lampshade ---

    def radiator_and_lamp(self) -> None:
        wall, body = self.wall, self.body
        # Clean cream-painted ribbed family-house radiator under the window
        rz = wall + 0.15
        add_box(body, (-0.38, 0.14, rz - 0.05), (0.74, 0.19, rz + 0.05), "radiator-shade")
        add_box(body, (-0.38, 0.72, rz - 0.05), (0.74, 0.77, rz + 0.05), "radiator-shade")
        for i in range(11):
            rx = -0.34 + i * 0.104
            add_bevel_box(body, (rx - 0.026, 0.12, rz - 0.075), (rx + 0.026, 0.80, rz + 0.075), "radiator", bevel=0.008)
        # Clean brass radiator valve & neat copper feed pipes
        add_tube(body, [(-0.43, 0.0, rz), (-0.43, 0.20, rz), (-0.36, 0.20, rz)], 0.015, "brass", sides=6)
        add_tube(body, [(0.79, 0.0, rz), (0.79, 0.18, rz), (0.72, 0.18, rz)], 0.014, "brass", sides=6)

        # A fabric drum lampshade hanging from the ceiling (the bedsit has a bare bulb)
        lx, lz = -0.82, -1.86
        add_tube(body, [(lx, 3.06, lz), (lx, 4.45, lz)], 0.009, "cord", sides=6)
        add_lathe(body, lx, lz, [(3.04, 0.040), (3.10, 0.028)], "brass", sides=10)
        # Tapered drum fabric lampshade (`lamp-glow` so it radiates clean warm ceiling light)
        add_lathe(
            body,
            lx,
            lz,
            [(2.76, 0.23), (2.78, 0.235), (3.04, 0.18), (3.06, 0.175)],
            "lamp-glow",
            sides=16,
            cap_bottom=False,
            cap_top=False,
            smooth=False,
        )
        # Top and bottom decorative ochre trim bands on the lampshade
        add_lathe(body, lx, lz, [(2.755, 0.238), (2.780, 0.238)], "lamp-shade-trim", sides=16, cap_bottom=False, cap_top=False, smooth=False)
        add_lathe(body, lx, lz, [(3.038, 0.184), (3.062, 0.182)], "lamp-shade-trim", sides=16, cap_bottom=False, cap_top=False, smooth=False)
        # Warm bulb nestled inside shade
        add_lathe(body, lx, lz, [(2.82, 0.022), (2.86, 0.048), (2.92, 0.042), (2.96, 0.024)], "bulb", sides=12, smooth=True)

    # --- 6. Small childhood study desk, chair, bookshelf, school certificates & bin (dressing) ---

    def study_desk_and_shelf(self) -> None:
        """Right-corner childhood study area: honey-pine desk with drawer pedestal, wooden chair,
        warm desk lamp, notebooks, pencil pot, corkboard, wall bookshelf & framed certificate."""
        wall, body = self.wall, self.body
        dx0, dx1 = 2.66, 4.18
        z_back = wall + 0.06
        z_front = z_back + 0.68
        y_top = 0.76

        # Desktop slab with bevelled overhang
        add_bevel_box(body, (dx0 - 0.03, y_top - 0.042, z_back - 0.01), (dx1 + 0.03, y_top, z_front + 0.025), "pine-light", bevel=0.008)
        # Back modesty panel & left tapered legs
        add_box(body, (dx0 + 0.04, 0.28, z_back + 0.02), (dx1 - 0.44, y_top - 0.04, z_back + 0.055), "pine-dark")
        for lz in (z_back + 0.06, z_front - 0.06):
            add_bevel_box(body, (dx0 + 0.02, 0.0, lz - 0.032), (dx0 + 0.085, y_top - 0.04, lz + 0.032), "pine", bevel=0.005)
        add_box(body, (dx0 + 0.04, 0.14, z_back + 0.07), (dx0 + 0.07, 0.19, z_front - 0.07), "pine-dark")
        # Kneehole drawer under left desktop
        add_bevel_box(body, (dx0 + 0.10, y_top - 0.16, z_back + 0.04), (dx1 - 0.48, y_top - 0.045, z_front - 0.015), "pine", bevel=0.005)
        add_lathe(body, 0.5 * (dx0 + 0.10 + dx1 - 0.48), z_front + 0.010, [(y_top - 0.115, 0.016), (y_top - 0.090, 0.016)], "pine-dark", sides=8)

        # Right-hand pedestal with 3 tidy drawers
        px0, px1 = dx1 - 0.46, dx1 - 0.01
        add_bevel_box(body, (px0, 0.0, z_back + 0.01), (px1, y_top - 0.04, z_front - 0.02), "pine", bevel=0.007)
        add_box(body, (px0 + 0.01, 0.0, z_back + 0.02), (px1 - 0.01, 0.06, z_front - 0.01), "pine-dark")
        for di in range(3):
            dy0 = 0.08 + di * 0.21
            dy1 = dy0 + 0.19
            add_bevel_box(body, (px0 + 0.025, dy0, z_front - 0.022), (px1 - 0.025, dy1, z_front + 0.010), "pine-trim", bevel=0.005)
            add_lathe(body, 0.5 * (px0 + px1), z_front + 0.026, [(0.5 * (dy0 + dy1) - 0.012, 0.016), (0.5 * (dy0 + dy1) + 0.012, 0.016)], "pine-dark", sides=8)

        # Tucked wooden desk chair slightly angled outward so it feels natural
        chx, chz = 3.16, z_front + 0.12
        chyaw = -16.0
        cpiv = (chx, 0.0, chz)
        seat_y = 0.44
        add_bevel_box(body, (chx - 0.22, seat_y - 0.032, chz - 0.21), (chx + 0.22, seat_y, chz + 0.21), "pine-light", bevel=0.007, rot_y_deg=chyaw, pivot=cpiv)
        # Chair legs (4 straight pine legs)
        for lx_s in (-0.18, 0.18):
            for lz_s in (-0.17, 0.17):
                add_bevel_box(body, (chx + lx_s - 0.022, 0.0, chz + lz_s - 0.022), (chx + lx_s + 0.022, seat_y - 0.02, chz + lz_s + 0.022), "pine", bevel=0.004, rot_y_deg=chyaw, pivot=cpiv)
        # Back posts and slats, on the side away from the desk
        for lx_s in (-0.18, 0.18):
            add_bevel_box(body, (chx + lx_s - 0.022, seat_y, chz + 0.15), (chx + lx_s + 0.022, seat_y + 0.44, chz + 0.195), "pine", bevel=0.004, rot_y_deg=chyaw, pivot=cpiv)
        for sy_b in (seat_y + 0.18, seat_y + 0.34):
            add_bevel_box(body, (chx - 0.17, sy_b, chz + 0.155), (chx + 0.17, sy_b + 0.075, chz + 0.190), "pine-trim", bevel=0.004, rot_y_deg=chyaw, pivot=cpiv)

        # On the desk: a lamp, an open notebook, a stack of textbooks and a pencil pot
        # 1) Warm hooded desk lamp on back-left corner of desk
        dlx, dlz = dx0 + 0.18, z_back + 0.18
        add_lathe(body, dlx, dlz, [(y_top, 0.088), (y_top + 0.028, 0.078), (y_top + 0.042, 0.032)], "lamp-base", sides=12)
        add_tube(body, [(dlx, y_top + 0.038, dlz), (dlx - 0.03, y_top + 0.24, dlz - 0.02), (dlx + 0.05, y_top + 0.40, dlz + 0.03), (dlx + 0.12, y_top + 0.38, dlz + 0.07)], 0.010, "brass", sides=7)
        add_lathe(body, dlx + 0.13, dlz + 0.08, [(y_top + 0.28, 0.095), (y_top + 0.36, 0.068), (y_top + 0.40, 0.030)], "lamp-base", sides=12, cap_bottom=False)
        add_lathe(body, dlx + 0.13, dlz + 0.08, [(y_top + 0.285, 0.086), (y_top + 0.34, 0.055)], "lamp-glow", sides=10)

        # 2) Open lined school notebook + pen in the middle of the desk
        nbx, nbz = dx0 + 0.62, z_back + 0.38
        add_bevel_box(body, (nbx - 0.18, y_top, nbz - 0.13), (nbx + 0.18, y_top + 0.018, nbz + 0.13), "book-blue", bevel=0.003, rot_y_deg=6.0)
        add_box(body, (nbx - 0.165, y_top + 0.016, nbz - 0.115), (nbx + 0.165, y_top + 0.024, nbz + 0.115), "paper", rot_y_deg=6.0)
        add_box(body, (nbx - 0.005, y_top + 0.023, nbz - 0.115), (nbx + 0.005, y_top + 0.027, nbz + 0.115), "trim-shade", rot_y_deg=6.0)

        # 3) Tidy stack of 3 school textbooks on the right of the desk
        sbx, sbz = dx1 - 0.24, z_back + 0.26
        for bi, (bw, bd_s, bh, bcol, byaw) in enumerate((
            (0.24, 0.18, 0.036, "book-green", -4.0),
            (0.22, 0.17, 0.034, "book-red", 3.0),
            (0.20, 0.16, 0.030, "book-ochre", -6.0),
        )):
            by0 = y_top + bi * 0.035
            add_bevel_box(body, (sbx - bw * 0.5, by0, sbz - bd_s * 0.5), (sbx + bw * 0.5, by0 + bh, sbz + bd_s * 0.5), bcol, bevel=0.004, rot_y_deg=byaw)
            add_box(body, (sbx - bw * 0.45, by0 + 0.005, sbz + bd_s * 0.44), (sbx + bw * 0.45, by0 + bh - 0.005, sbz + bd_s * 0.505), "paper", rot_y_deg=byaw)

        # 4) Ceramic pencil pot with upright pencils & ruler
        ppx, ppz = dx1 - 0.14, z_back + 0.50
        add_lathe(body, ppx, ppz, [(y_top, 0.044), (y_top + 0.115, 0.048)], "poster-teal", sides=10)
        add_tube(body, [(ppx - 0.015, y_top + 0.06, ppz), (ppx - 0.035, y_top + 0.19, ppz - 0.01)], 0.006, "poster-ochre", sides=5)
        add_tube(body, [(ppx + 0.012, y_top + 0.06, ppz + 0.01), (ppx + 0.028, y_top + 0.18, ppz + 0.02)], 0.006, "poster-red", sides=5)
        add_box(body, (ppx - 0.012, y_top + 0.07, ppz - 0.018), (ppx + 0.014, y_top + 0.22, ppz - 0.008), "pine-light", rot_z_deg=12.0)

        # A corkboard over the desk
        cbx0, cbx1 = dx0 + 0.10, dx1 - 0.12
        cby0, cby1 = 1.08, 1.66
        add_bevel_box(body, (cbx0, cby0, wall + 0.006), (cbx1, cby1, wall + 0.034), "frame-wood", bevel=0.006)
        add_box(body, (cbx0 + 0.035, cby0 + 0.035, wall + 0.030), (cbx1 - 0.035, cby1 - 0.035, wall + 0.038), "cork")
        # School timetable, note card & little chord slip pinned neatly on the corkboard
        for nx0, ny0, nx1, ny1, ncol, pcol in (
            (cbx0 + 0.09, cby0 + 0.14, cbx0 + 0.52, cby1 - 0.09, "paper", "poster-blue"),
            (cbx0 + 0.60, cby0 + 0.22, cbx0 + 0.96, cby1 - 0.08, "paper-warm", "poster-red"),
            (cbx0 + 0.66, cby0 + 0.08, cbx1 - 0.10, cby0 + 0.26, "paper", "poster-ochre"),
        ):
            add_box(body, (nx0, ny0, wall + 0.038), (nx1, ny1, wall + 0.044), ncol)
            add_box(body, (nx0 + 0.02, ny1 - 0.055, wall + 0.043), (nx1 - 0.02, ny1 - 0.020, wall + 0.047), pcol)
            add_lathe(body, 0.5 * (nx0 + nx1), wall + 0.050, [(ny1 - 0.022, 0.011), (ny1 - 0.004, 0.011)], "pin-red", sides=7)

        # A wall shelf over the corkboard, with books, a metronome and a trophy
        sh_x0, sh_x1 = dx0 + 0.04, dx1 - 0.02
        sh_y = 1.92
        sh_d = 0.24
        add_bevel_box(body, (sh_x0, sh_y - 0.032, wall + 0.006), (sh_x1, sh_y, wall + sh_d), "pine", bevel=0.006)
        # Two neat wooden shelf brackets underneath
        for br_x in (sh_x0 + 0.18, sh_x1 - 0.18):
            add_box(body, (br_x - 0.02, sh_y - 0.18, wall + 0.008), (br_x + 0.02, sh_y - 0.02, wall + 0.055), "pine-dark")
            add_tube(body, [(br_x, sh_y - 0.16, wall + 0.03), (br_x, sh_y - 0.03, wall + sh_d - 0.04)], 0.012, "pine-dark", sides=6)
        # Neatly lined-up upright school books on the left half of the shelf
        book_specs = [
            (0.048, 0.26, "book-blue"),
            (0.042, 0.24, "book-red"),
            (0.052, 0.27, "book-green"),
            (0.038, 0.22, "book-ochre"),
            (0.046, 0.25, "book-violet"),
            (0.044, 0.26, "book-blue"),
            (0.050, 0.24, "book-red"),
            (0.042, 0.23, "book-green"),
        ]
        bx_cur = sh_x0 + 0.08
        for bw_b, bh_b, bcol_b in book_specs:
            add_bevel_box(body, (bx_cur, sh_y, wall + 0.04), (bx_cur + bw_b, sh_y + bh_b, wall + 0.21), bcol_b, bevel=0.004)
            add_box(body, (bx_cur + 0.006, sh_y + bh_b - 0.055, wall + 0.205), (bx_cur + bw_b - 0.006, sh_y + bh_b - 0.032, wall + 0.215), "seal-gold")
            bx_cur += bw_b + 0.008
        # Leaning book propping the row
        add_bevel_box(body, (bx_cur + 0.03, sh_y, wall + 0.04), (bx_cur + 0.075, sh_y + 0.24, wall + 0.21), "book-ochre", bevel=0.004, rot_z_deg=14.0)
        # Classic wooden pyramid metronome & little school merit trophy on the right of the shelf
        mx_m = sh_x1 - 0.42
        add_poly_slab(body, [(mx_m - 0.068, sh_y), (mx_m + 0.068, sh_y), (mx_m + 0.024, sh_y + 0.23), (mx_m - 0.024, sh_y + 0.23)], wall + 0.06, wall + 0.17, "frame-dark")
        add_box(body, (mx_m - 0.030, sh_y + 0.03, wall + 0.168), (mx_m + 0.030, sh_y + 0.20, wall + 0.176), "brass")
        add_tube(body, [(mx_m, sh_y + 0.04, wall + 0.180), (mx_m + 0.035, sh_y + 0.21, wall + 0.182)], 0.005, "chrome", sides=5)
        # Small school music cup trophy
        tx_t = sh_x1 - 0.18
        add_bevel_box(body, (tx_t - 0.045, sh_y, wall + 0.07), (tx_t + 0.045, sh_y + 0.045, wall + 0.16), "frame-dark", bevel=0.004)
        add_lathe(body, tx_t, wall + 0.115, [(sh_y + 0.045, 0.028), (sh_y + 0.085, 0.014), (sh_y + 0.12, 0.045), (sh_y + 0.195, 0.056)], "seal-gold", sides=10)

        # A second framed certificate, "GRADE 1 GUITAR", over the shelf
        cx2, cy2, cw2, ch2 = 3.42, 2.74, 0.62, 0.44
        add_bevel_box(body, (cx2 - cw2 * 0.5, cy2 - ch2 * 0.5, wall + 0.008), (cx2 + cw2 * 0.5, cy2 + ch2 * 0.5, wall + 0.040), "frame-wood", bevel=0.006)
        add_box(body, (cx2 - cw2 * 0.5 + 0.035, cy2 - ch2 * 0.5 + 0.035, wall + 0.036), (cx2 + cw2 * 0.5 - 0.035, cy2 + ch2 * 0.5 - 0.035, wall + 0.044), "paper")
        add_box(body, (cx2 - 0.18, cy2 - 0.01, wall + 0.043), (cx2 + 0.12, cy2 + 0.012, wall + 0.047), "ink")
        add_lathe(body, cx2 + 0.17, wall + 0.048, [(cy2 - 0.095, 0.024), (cy2 - 0.068, 0.030), (cy2 - 0.042, 0.024)], "seal-gold", sides=10, smooth=False)
        self.room.sign("cert-guitar", "GRADE 1 GUITAR", "school-jumper", 0.056, (cx2, cy2 + 0.098, wall + 0.052), spacing=1.06)

        # Tidy wooden wastepaper bin tucked neatly beside the desk in the right corner
        add_lathe(body, 4.40, wall + 0.34, [(0.0, 0.115), (0.30, 0.148), (0.32, 0.155)], "bin-body", sides=10, cap_top=False, smooth=False)
        add_lathe(body, 4.40, wall + 0.34, [(0.305, 0.157), (0.325, 0.157)], "pine-dark", sides=10, cap_bottom=False, cap_top=False, smooth=False)

    # --- 7. Family bedroom entrance door (`hit_door`, `leaf_door`, `spawn_door`) ---

    def bedroom_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.52, -3.50
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01

        # Clean cream-painted moulded door frame architrave (stays fixed when leaf_door swings)
        add_bevel_box(door, (x0 - 0.11, 0.0, z - 0.02), (x0 + 0.02, 2.34, z + 0.095), "door-frame", bevel=0.007)
        add_bevel_box(door, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.11, 2.34, z + 0.095), "door-frame", bevel=0.007)
        add_bevel_box(door, (x0 - 0.13, 2.24, z - 0.02), (x1 + 0.13, 2.40, z + 0.115), "door-frame", bevel=0.008)

        # Tidy cream-painted bedroom door leaf (`door-paint` defines leaf box split into `leaf_door`)
        lx0, lx1 = x0 + 0.02, x1 - 0.02
        ly1 = 2.24
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.012, z - 0.005), (lx1, ly1, z_leaf), "door-paint")

        # Four tidy recessed panels with crisp moulding trim
        for py0, py1 in ((1.22, 2.08), (0.20, 1.02)):
            for px0, px1 in ((lx0 + 0.10, mx - 0.05), (mx + 0.05, lx1 - 0.10)):
                add_box(door, (px0 - 0.02, py0 - 0.02, z_leaf - 0.004), (px1 + 0.02, py1 + 0.02, z_leaf + 0.013), "door-trim")
                add_box(door, (px0, py0, z_leaf + 0.009), (px1, py1, z_leaf + 0.021), "door-panel")

        # Clean warm brass lever handle & keyhole escutcheon (right side; hinge on left)
        hx, hy = lx1 - 0.11, 1.04
        add_bevel_box(door, (hx - 0.022, hy - 0.072, z_leaf), (hx + 0.022, hy + 0.068, z_leaf + 0.012), "brass", bevel=0.003)
        add_tube(door, [(hx, hy + 0.02, z_leaf + 0.012), (hx, hy + 0.02, z_leaf + 0.058)], 0.011, "brass", sides=8)
        add_tube(door, [(hx + 0.005, hy + 0.02, z_leaf + 0.058), (hx - 0.095, hy + 0.02, z_leaf + 0.058)], 0.010, "brass", sides=8)

        # Small wooden childhood bedroom plaque "PAWS" mounted on the upper centre rail
        add_bevel_box(door, (mx - 0.22, 1.80, z_leaf), (mx + 0.22, 1.98, z_leaf + 0.020), "pine", bevel=0.005)
        sign_name = self.room.sign("door-name", "PAWS", "paper", 0.092, (mx, 1.89, z_leaf + 0.026), spacing=1.14)

        door_obj = door.finish("door")
        self.room.hotspot("door", door_obj, sign_name, strict=False)
        self.room.leaf(door_obj, ["door-paint"], top=ly1, beyond="hallway", carry=(sign_name,))

    # --- 8. Teenage single bed with duvet, pillow, glowing phone & charger (`hit_bed`, `seat_bed`) ---

    def single_bed(self) -> None:
        """A teenage cat's single honey-pine bed — tidy, a little small for him now — with a
        sculpted duvet, propped pillows, and a glowing smartphone + charging cable on the pillow
        where he hides and scrolls for days."""
        wall = self.wall
        bd = self.room.body()
        bm = bd.bm

        # Placed lengthwise against the back wall, left of centre (aligned with walkTo -2.2, -1.8)
        # x = -3.18 .. -1.32: 1.86 m long, a little short for him now
        # z = wall + 0.06 .. wall + 1.02 (~ -3.48 .. -2.52, clear of walkable z = -2.06)
        x0, x1 = -3.18, -1.32
        z0, z1 = wall + 0.06, wall + 1.02
        cx = 0.5 * (x0 + x1)  # -2.25
        cz = 0.5 * (z0 + z1)

        # The frame: slatted headboard on the left, a lower footboard on the right, side rails
        rail_y0, rail_y1 = 0.22, 0.36
        # Headboard corner posts (left, x = x0)
        for pz in (z0 + 0.035, z1 - 0.035):
            add_bevel_box(bd, (x0 - 0.032, 0.0, pz - 0.035), (x0 + 0.032, 1.08, pz + 0.035), "pine", bevel=0.006)
            # Turned pine finial ball on top of each headboard post
            add_lathe(bd, x0, pz, [(1.075, 0.026), (1.105, 0.040), (1.140, 0.034), (1.160, 0.012)], "pine-light", sides=10, smooth=False)
        # Headboard top & bottom rails + vertical wooden spindles
        add_bevel_box(bd, (x0 - 0.026, 0.94, z0 + 0.04), (x0 + 0.026, 1.04, z1 - 0.04), "pine-light", bevel=0.007)
        add_bevel_box(bd, (x0 - 0.024, 0.34, z0 + 0.04), (x0 + 0.024, 0.44, z1 - 0.04), "pine", bevel=0.005)
        for sp_i in range(6):
            sp_z = z0 + 0.14 + sp_i * 0.136
            add_bevel_box(bd, (x0 - 0.015, 0.43, sp_z - 0.018), (x0 + 0.015, 0.95, sp_z + 0.018), "pine-trim", bevel=0.004)

        # Footboard corner posts (right, x = x1), lower
        for pz in (z0 + 0.035, z1 - 0.035):
            add_bevel_box(bd, (x1 - 0.032, 0.0, pz - 0.035), (x1 + 0.032, 0.72, pz + 0.035), "pine", bevel=0.006)
            add_lathe(bd, x1, pz, [(0.715, 0.024), (0.742, 0.036), (0.772, 0.030), (0.788, 0.010)], "pine-light", sides=10, smooth=False)
        add_bevel_box(bd, (x1 - 0.026, 0.60, z0 + 0.04), (x1 + 0.026, 0.69, z1 - 0.04), "pine-light", bevel=0.007)
        add_bevel_box(bd, (x1 - 0.024, 0.24, z0 + 0.04), (x1 + 0.024, 0.35, z1 - 0.04), "pine", bevel=0.005)
        for sp_i in range(6):
            sp_z = z0 + 0.14 + sp_i * 0.136
            add_bevel_box(bd, (x1 - 0.015, 0.34, sp_z - 0.018), (x1 + 0.015, 0.61, sp_z + 0.018), "pine-trim", bevel=0.004)

        # Long side rails & tidy under-bed childhood storage box tucked underneath
        add_bevel_box(bd, (x0 + 0.02, rail_y0, z1 - 0.045), (x1 - 0.02, rail_y1, z1 - 0.005), "pine", bevel=0.005)
        add_bevel_box(bd, (x0 + 0.02, rail_y0, z0 + 0.005), (x1 - 0.02, rail_y1, z0 + 0.045), "pine-dark", bevel=0.005)
        add_bevel_box(bd, (cx - 0.38, 0.01, z0 + 0.16), (cx + 0.34, 0.20, z1 - 0.05), "storage-box", bevel=0.008)
        add_box(bd, (cx - 0.12, 0.11, z1 - 0.052), (cx + 0.08, 0.15, z1 - 0.036), "trim-cream")

        # The mattress and a fitted sheet
        m_y0, m_y1 = 0.34, 0.51
        add_bevel_box(bd, (x0 + 0.035, m_y0, z0 + 0.042), (x1 - 0.035, m_y1, z1 - 0.042), "mattress", bevel=0.024, segs=2)
        # Crisp folded-back sheet top near the pillows
        add_bevel_box(bd, (x0 + 0.04, m_y1 - 0.03, z0 + 0.05), (x0 + 0.68, m_y1 + 0.012, z1 - 0.05), "sheet", bevel=0.012)

        # The duvet: a closed cloth mesh over the foot 72% of the bed, rumpled where he lies
        # and scrolls, hanging over the front rail
        duv_x0, duv_x1 = x0 + 0.48, x1 - 0.045
        nu, nv = 12, 8  # u along X (pillow->foot), v along Z (back->front)
        top_grid: list[list[bmesh.types.BMVert]] = []
        bot_grid: list[list[bmesh.types.BMVert]] = []
        duv_thick = 0.042

        for iv in range(nv + 1):
            v = iv / nv  # 0 = back edge against wall, 1 = front drape hanging down over rail
            top_row: list[bmesh.types.BMVert] = []
            bot_row: list[bmesh.types.BMVert] = []
            for iu in range(nu + 1):
                u = iu / nu  # 0 = folded back near pillows, 1 = tucked near footboard
                bx = duv_x0 + u * (duv_x1 - duv_x0)
                # Slight organic diagonal fold-back near pillow end
                if u < 0.20:
                    bx += 0.07 * (1.0 - u / 0.20) * (v - 0.45)

                # Soft lived-in duvet loft and lounging creases
                puff = (
                    0.038 * math.sin(u * math.pi) * math.sin(min(v / 0.78, 1.0) * math.pi)
                    + 0.018 * math.sin(u * 2.8 * math.pi + v * 1.4)
                    + 0.012 * math.cos(v * 3.0 * math.pi - u * 1.7)
                )

                if v <= 0.78:
                    # Top surface of the duvet resting over the mattress
                    t_z = v / 0.78
                    bz = (z0 + 0.055) + t_z * (z1 - z0 - 0.08)
                    # Folded-back duvet cuff rises slightly at u = 0
                    cuff_boost = 0.025 * math.exp(-((u * 6.0) ** 2))
                    by = m_y1 + 0.035 + puff + cuff_boost
                    top_row.append(bm.verts.new(blender((bx, by, bz))))
                    bot_row.append(bm.verts.new(blender((bx, by - duv_thick, bz))))
                else:
                    # Smooth drape cascading over the front edge of the mattress & side rail
                    t_d = (v - 0.78) / 0.22
                    bz = (z1 - 0.025) + 0.042 * math.sin(t_d * 0.5 * math.pi) + 0.012 * math.sin(u * 3.5 * math.pi)
                    by = (m_y1 + 0.030) - 0.22 * (t_d**1.35) + 0.012 * math.sin(u * 2.8 * math.pi)
                    top_row.append(bm.verts.new(blender((bx, by, bz))))
                    bot_row.append(bm.verts.new(blender((bx, by, bz - 0.030))))
            top_grid.append(top_row)
            bot_grid.append(bot_row)

        duvet_by_col: dict[str, list[bmesh.types.BMFace]] = {}
        all_duv: list[bmesh.types.BMFace] = []

        def add_df(f: bmesh.types.BMFace, col: str) -> None:
            duvet_by_col.setdefault(col, []).append(f)
            all_duv.append(f)

        for iv in range(nv):
            for iu in range(nu):
                # Cream turned-back top cuff near pillows, tidy teenage muted-navy + ochre/slate stripe duvet
                if iu == 0:
                    col = "duvet-fold"
                elif iu in (3, 8):
                    col = "duvet-stripe"
                elif iu == 4 and iv in (2, 3, 4, 5):
                    col = "duvet-check"
                elif iv == 4:
                    col = "duvet-stripe"
                else:
                    col = "duvet-main"
                add_df(bm.faces.new((top_grid[iv][iu], top_grid[iv][iu + 1], top_grid[iv + 1][iu + 1], top_grid[iv + 1][iu])), col)
                add_df(bm.faces.new((bot_grid[iv][iu], bot_grid[iv + 1][iu], bot_grid[iv + 1][iu + 1], bot_grid[iv][iu + 1])), "duvet-fold")

        # Close all 4 perimeter hems
        for iu in range(nu):
            col_h = "duvet-fold" if iu == 0 else "duvet-main"
            add_df(bm.faces.new((top_grid[0][iu], bot_grid[0][iu], bot_grid[0][iu + 1], top_grid[0][iu + 1])), col_h)
            add_df(bm.faces.new((top_grid[nv][iu], top_grid[nv][iu + 1], bot_grid[nv][iu + 1], bot_grid[nv][iu])), col_h)
        for iv in range(nv):
            add_df(bm.faces.new((top_grid[iv][0], top_grid[iv + 1][0], bot_grid[iv + 1][0], bot_grid[iv][0])), "duvet-fold")
            add_df(bm.faces.new((top_grid[iv][nu], bot_grid[iv][nu], bot_grid[iv + 1][nu], top_grid[iv + 1][nu])), "duvet-main")

        bmesh.ops.recalc_face_normals(bm, faces=all_duv)
        for col, flist in duvet_by_col.items():
            _paint(bd, flist, col, smooth=False, recalc=False)

        # Two pillows at the headboard
        # Back pillow leaning against the slatted headboard
        p1x, p1y, p1z = x0 + 0.17, m_y1 + 0.14, cz - 0.04
        add_bevel_box(
            bd,
            (p1x - 0.11, p1y - 0.13, p1z - 0.31),
            (p1x + 0.11, p1y + 0.13, p1z + 0.31),
            "pillow",
            bevel=0.055,
            segs=2,
            rot_z_deg=-26.0,
            pivot=(p1x, p1y, p1z),
        )
        # Main lying pillow slightly forward, where Paws rests his phone while scrolling
        p2x, p2y, p2z = x0 + 0.30, m_y1 + 0.068, cz + 0.03
        add_bevel_box(
            bd,
            (p2x - 0.18, p2y - 0.062, p2z - 0.27),
            (p2x + 0.18, p2y + 0.068, p2z + 0.27),
            "pillow",
            bevel=0.042,
            segs=2,
            rot_y_deg=8.0,
            rot_z_deg=-6.0,
            pivot=(p2x, p2y, p2z),
        )
        add_box(
            bd,
            (p2x - 0.17, p2y - 0.008, p2z - 0.25),
            (p2x + 0.17, p2y + 0.008, p2z + 0.25),
            "pillow-seam",
            rot_y_deg=8.0,
            rot_z_deg=-6.0,
            pivot=(p2x, p2y, p2z),
        )

        # The phone on the pillow, screen lit, on its charger
        phx, phy, phz = p2x + 0.06, p2y + 0.078, p2z + 0.05
        ph_yaw = -24.0
        ph_piv = (phx, phy, phz)
        add_bevel_box(
            bd,
            (phx - 0.052, phy - 0.008, phz - 0.088),
            (phx + 0.052, phy + 0.008, phz + 0.088),
            "phone-body",
            bevel=0.005,
            rot_y_deg=ph_yaw,
            rot_z_deg=-6.0,
            pivot=ph_piv,
        )
        # The lit screen (`screen-glow` is self-lit, GLOW_MATERIALS)
        add_box(
            bd,
            (phx - 0.043, phy + 0.005, phz - 0.075),
            (phx + 0.043, phy + 0.011, phz + 0.070),
            "screen-glow",
            rot_y_deg=ph_yaw,
            rot_z_deg=-6.0,
            pivot=ph_piv,
        )
        # A socket on the wall behind the headboard, and the charging cable to the phone
        sock_x = x0 + 0.16
        add_bevel_box(bd, (sock_x - 0.048, 0.34, wall + 0.008), (sock_x + 0.048, 0.43, wall + 0.032), "trim-cream", bevel=0.004)
        add_bevel_box(bd, (sock_x - 0.022, 0.36, wall + 0.028), (sock_x + 0.022, 0.41, wall + 0.066), "cable", bevel=0.004)
        add_tube(
            bd,
            [
                (sock_x, 0.385, wall + 0.064),
                (sock_x + 0.04, 0.42, wall + 0.14),
                (sock_x + 0.14, 0.54, z0 + 0.18),
                (p2x + 0.02, p2y + 0.075, p2z - 0.14),
                (phx - 0.028, phy + 0.002, phz - 0.082),
            ],
            0.007,
            "cable",
            sides=6,
        )

        # `seat_bed` empty (kind: "bench") at front-centre edge of bed at seat height, facing +Z
        self.room.seat("bed", (cx, 0.50, z1 - 0.02), facing=0.0, kind="bench")
        self.room.hotspot("bed", bd.finish("bed"), strict=False)

    # --- 9. Pinned postcard of Punland's lights (`hit_postcard`) ---

    def punland_postcard(self) -> None:
        """A postcard of Punland's lights at dusk, pinned up on the day Paws decided to go: it mirrors
        the Literal Village postcard in his Gutter Lane bedsit."""
        wall = self.wall
        pc = self.room.body()
        # Eye-level left of centre (between certificates & window, aligned with walkTo -1.2, -1.9)
        cx, cy = -1.26, 1.96
        w, h = 0.58, 0.40
        hw, hh = w * 0.5, h * 0.5
        z = wall + 0.014
        tilt = -2.2
        piv = (cx, cy, z)

        # Cream postcard cardstock border
        add_bevel_box(pc, (cx - hw, cy - hh, z), (cx + hw, cy + hh, z + 0.016), "paper", bevel=0.004, rot_z_deg=tilt, pivot=piv)
        # Indie dusk sky gradient bands of Punland inside the cream border
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.015), (cx + hw - 0.032, cy + hh - 0.032, z + 0.020), "dusk-sky", rot_z_deg=tilt, pivot=piv)
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.019), (cx + hw - 0.032, cy + 0.04, z + 0.024), "haze", rot_z_deg=tilt, pivot=piv)
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.023), (cx + hw - 0.032, cy - 0.035, z + 0.027), "horizon", rot_z_deg=tilt, pivot=piv)

        # Punland's skyline, far and near
        for bx0, bx1, by1, bcol in (
            (cx - 0.25, cx - 0.15, cy + 0.07, "skyline-far"),
            (cx - 0.14, cx - 0.04, cy + 0.11, "skyline-far"),
            (cx - 0.02, cx + 0.09, cy + 0.13, "skyline-far"),
            (cx + 0.10, cx + 0.25, cy + 0.08, "skyline-far"),
            (cx - 0.25, cx - 0.17, cy + 0.03, "skyline-near"),
            (cx - 0.08, cx + 0.03, cy + 0.06, "skyline-near"),
            (cx + 0.06, cx + 0.18, cy + 0.09, "skyline-near"),
            (cx + 0.19, cx + 0.25, cy + 0.02, "skyline-near"),
        ):
            dz_b = 0.027 if bcol == "skyline-far" else 0.031
            add_box(pc, (bx0, cy - hh + 0.08, z + dz_b), (bx1, by1, z + dz_b + 0.004), bcol, rot_z_deg=tilt, pivot=piv)

        # Punland's lights in the windows (`lamp-amber` and `neon`, self-lit)
        for lx, ly, lcol in (
            (cx - 0.21, cy - 0.01, "lamp-amber"),
            (cx - 0.11, cy + 0.04, "lamp-amber"),
            (cx - 0.05, cy + 0.01, "neon"),
            (cx - 0.01, cy + 0.02, "lamp-amber"),
            (cx + 0.03, cy + 0.08, "lamp-amber"),
            (cx + 0.10, cy + 0.04, "neon"),
            (cx + 0.14, cy + 0.01, "lamp-amber"),
            (cx + 0.14, cy + 0.05, "lamp-amber"),
            (cx + 0.21, cy - 0.02, "lamp-amber"),
        ):
            add_box(pc, (lx - 0.014, ly - 0.014, z + 0.034), (lx + 0.014, ly + 0.014, z + 0.039), lcol, rot_z_deg=tilt, pivot=piv)
        # Tiny bright string-light arc across Punland High Street
        for sx_l in (-0.16, -0.09, -0.02, 0.05, 0.12):
            add_box(pc, (cx + sx_l - 0.008, cy - 0.055, z + 0.035), (cx + sx_l + 0.008, cy - 0.040, z + 0.040), "bulb", rot_z_deg=tilt, pivot=piv)

        # Cream caption banner across bottom of postcard
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.033), (cx + hw - 0.032, cy - hh + 0.112, z + 0.039), "paper", rot_z_deg=tilt, pivot=piv)
        # Red pushpin holding the postcard neatly at top-centre
        add_lathe(pc, cx, z + 0.032, [(cy + hh - 0.024, 0.018), (cy + hh + 0.008, 0.018)], "pin-red", sides=8)

        # Bebas Neue lettering on postcard banner: "PUNLAND"
        pc_sign = self.room.sign(
            "postcard-title",
            "PUNLAND",
            "ink",
            0.062,
            (cx, cy - hh + 0.072, z + 0.044),
            turn=(0.0, 0.0, tilt),
            spacing=1.18,
        )
        self.room.hotspot("postcard", pc.finish("postcard"), pc_sign, strict=False)

    # --- 10. Daylight window with field, fence & cow being a cow (`hit_window`) ---

    def daylight_window(self) -> None:
        """Centre-back family bedroom window looking out onto sunlit Literal Village: bright
        daylight sky, rolling green hills, a green pasture field, a wooden post-and-rail fence,
        and a literal cow standing calmly in the field being a cow."""
        wall = self.wall
        win = self.room.body()
        x0, x1 = self.win_x0, self.win_x1
        y0, y1 = self.win_y0, self.win_y1
        mx = 0.5 * (x0 + x1)
        z_back = wall - 0.22

        # The sky, sun and clouds (every `window-glow.*` part is unlit, so no room shadow falls on it)
        add_box(win, (x0 - 0.05, y0 - 0.05, z_back - 0.22), (x1 + 0.05, y1 + 0.05, z_back - 0.18), "window-glow.sky")
        add_box(win, (x0 - 0.05, y0 - 0.05, z_back - 0.18), (x1 + 0.05, y0 + 0.96, z_back - 0.15), "window-glow.horizon")
        # Soft daytime sun disc in upper-left sky
        add_lathe(win, x0 + 0.28, z_back - 0.145, [(y1 - 0.34, 0.095), (y1 - 0.26, 0.115), (y1 - 0.18, 0.095)], "window-glow.sun", sides=10, smooth=False)
        # Flat angular daytime clouds drifting across the sky
        for cl_pts in (
            [(x0 + 0.58, y1 - 0.36), (x0 + 0.72, y1 - 0.24), (x0 + 0.92, y1 - 0.22), (x0 + 1.08, y1 - 0.30), (x0 + 1.14, y1 - 0.38), (x0 + 0.54, y1 - 0.38)],
            [(x0 + 0.10, y1 - 0.62), (x0 + 0.22, y1 - 0.53), (x0 + 0.42, y1 - 0.54), (x0 + 0.48, y1 - 0.63), (x0 + 0.08, y1 - 0.63)],
        ):
            add_poly_slab(win, cl_pts, z_back - 0.15, z_back - 0.125, "window-glow.cloud")

        # Rolling hills and a far tree
        add_poly_slab(
            win,
            [(x0 - 0.04, y0), (x0 - 0.04, y0 + 0.86), (x0 + 0.38, y0 + 0.96), (x0 + 0.88, y0 + 0.84), (x1 + 0.04, y0 + 0.92), (x1 + 0.04, y0)],
            z_back - 0.13,
            z_back - 0.105,
            "window-glow.hill-far",
        )
        add_poly_slab(
            win,
            [(x0 - 0.04, y0), (x0 - 0.04, y0 + 0.72), (x0 + 0.52, y0 + 0.64), (x0 + 1.02, y0 + 0.78), (x1 + 0.04, y0 + 0.74), (x1 + 0.04, y0)],
            z_back - 0.105,
            z_back - 0.082,
            "window-glow.hill-mid",
        )
        # Tidy distant countryside tree on the left ridge
        tr_x, tr_y = x0 + 0.24, y0 + 0.70
        add_box(win, (tr_x - 0.022, tr_y - 0.04, z_back - 0.09), (tr_x + 0.022, tr_y + 0.12, z_back - 0.07), "window-glow.tree-trunk")
        add_poly_slab(
            win,
            [(tr_x - 0.11, tr_y + 0.10), (tr_x - 0.08, tr_y + 0.25), (tr_x, tr_y + 0.31), (tr_x + 0.09, tr_y + 0.24), (tr_x + 0.11, tr_y + 0.10)],
            z_back - 0.085,
            z_back - 0.062,
            "window-glow.tree-crown",
        )

        # The field
        add_box(win, (x0 - 0.04, y0 - 0.04, z_back - 0.082), (x1 + 0.04, y0 + 0.58, z_back - 0.056), "window-glow.field")
        add_poly_slab(
            win,
            [(x0 - 0.04, y0 - 0.04), (x0 - 0.04, y0 + 0.34), (x0 + 0.62, y0 + 0.42), (x1 + 0.04, y0 + 0.32), (x1 + 0.04, y0 - 0.04)],
            z_back - 0.058,
            z_back - 0.040,
            "window-glow.field-alt",
        )

        # A cow, being a cow, facing a little to the left
        cow_x, cow_y = mx + 0.12, y0 + 0.24
        cz_c = z_back - 0.028
        # Four sturdy cow legs standing in the green grass (with subtle back-leg shade)
        for lx_c, lcol in (
            (cow_x - 0.15, "window-glow.cow-shade"),
            (cow_x + 0.11, "window-glow.cow-shade"),
            (cow_x - 0.11, "window-glow.cow-white"),
            (cow_x + 0.15, "window-glow.cow-white"),
        ):
            dz_l = 0.008 if lcol == "window-glow.cow-white" else -0.004
            add_box(win, (lx_c - 0.024, cow_y, cz_c + dz_l - 0.006), (lx_c + 0.024, cow_y + 0.18, cz_c + dz_l + 0.012), lcol)
            add_box(win, (lx_c - 0.026, cow_y, cz_c + dz_l - 0.007), (lx_c + 0.026, cow_y + 0.028, cz_c + dz_l + 0.014), "window-glow.cow-spot")
        # Pinkish udder tucked neatly under belly
        add_box(win, (cow_x + 0.03, cow_y + 0.12, cz_c - 0.002), (cow_x + 0.11, cow_y + 0.17, cz_c + 0.014), "window-glow.cow-muzzle")
        # Angular faceted cow torso (white Friesian dairy cow silhouette)
        add_poly_slab(
            win,
            [
                (cow_x - 0.20, cow_y + 0.16),
                (cow_x + 0.20, cow_y + 0.16),
                (cow_x + 0.22, cow_y + 0.34),
                (cow_x + 0.16, cow_y + 0.38),
                (cow_x - 0.16, cow_y + 0.39),
                (cow_x - 0.22, cow_y + 0.32),
            ],
            cz_c - 0.012,
            cz_c + 0.018,
            "window-glow.cow-white",
        )
        # Friesian patches
        add_poly_slab(
            win,
            [(cow_x - 0.10, cow_y + 0.24), (cow_x + 0.05, cow_y + 0.22), (cow_x + 0.07, cow_y + 0.36), (cow_x - 0.06, cow_y + 0.38), (cow_x - 0.13, cow_y + 0.32)],
            cz_c + 0.016,
            cz_c + 0.023,
            "window-glow.cow-spot",
        )
        add_poly_slab(
            win,
            [(cow_x + 0.11, cow_y + 0.20), (cow_x + 0.20, cow_y + 0.22), (cow_x + 0.19, cow_y + 0.33), (cow_x + 0.12, cow_y + 0.30)],
            cz_c + 0.016,
            cz_c + 0.023,
            "window-glow.cow-spot",
        )
        # Cow neck & placid angular head turned slightly toward the grass / viewer
        add_poly_slab(
            win,
            [(cow_x - 0.24, cow_y + 0.25), (cow_x - 0.15, cow_y + 0.24), (cow_x - 0.15, cow_y + 0.39), (cow_x - 0.26, cow_y + 0.39)],
            cz_c - 0.008,
            cz_c + 0.020,
            "window-glow.cow-white",
        )
        add_poly_slab(
            win,
            [(cow_x - 0.35, cow_y + 0.28), (cow_x - 0.22, cow_y + 0.27), (cow_x - 0.20, cow_y + 0.42), (cow_x - 0.33, cow_y + 0.42)],
            cz_c - 0.006,
            cz_c + 0.024,
            "window-glow.cow-white",
        )
        # Dark ear-patch, cute wide snout/muzzle, little eye, ears & tiny curved horns
        add_box(win, (cow_x - 0.28, cow_y + 0.35, cz_c + 0.022), (cow_x - 0.21, cow_y + 0.41, cz_c + 0.028), "window-glow.cow-spot")
        add_box(win, (cow_x - 0.37, cow_y + 0.27, cz_c + 0.004), (cow_x - 0.29, cow_y + 0.34, cz_c + 0.027), "window-glow.cow-muzzle")
        add_box(win, (cow_x - 0.31, cow_y + 0.36, cz_c + 0.025), (cow_x - 0.29, cow_y + 0.38, cz_c + 0.030), "window-glow.cow-spot")
        # Little cow ears & horns
        add_poly_slab(win, [(cow_x - 0.24, cow_y + 0.41), (cow_x - 0.18, cow_y + 0.44), (cow_x - 0.20, cow_y + 0.39)], cz_c + 0.004, cz_c + 0.022, "window-glow.cow-spot")
        add_poly_slab(win, [(cow_x - 0.33, cow_y + 0.41), (cow_x - 0.36, cow_y + 0.45), (cow_x - 0.31, cow_y + 0.42)], cz_c + 0.006, cz_c + 0.020, "window-glow.cow-horn")
        add_poly_slab(win, [(cow_x - 0.25, cow_y + 0.42), (cow_x - 0.23, cow_y + 0.46), (cow_x - 0.27, cow_y + 0.42)], cz_c + 0.006, cz_c + 0.020, "window-glow.cow-horn")
        # Hanging cow tail with dark tuft on the right
        add_tube(win, [(cow_x + 0.21, cow_y + 0.34, cz_c + 0.004), (cow_x + 0.24, cow_y + 0.24, cz_c + 0.004), (cow_x + 0.25, cow_y + 0.16, cz_c + 0.004)], 0.009, "window-glow.cow-white", sides=5)
        add_box(win, (cow_x + 0.235, cow_y + 0.13, cz_c - 0.004), (cow_x + 0.268, cow_y + 0.17, cz_c + 0.014), "window-glow.cow-spot")

        # A post-and-rail fence in front of the field and the cow's legs
        fz_f = z_back + 0.012
        # Two horizontal wooden fence rails spanning the window width
        for rail_y in (y0 + 0.11, y0 + 0.22):
            add_box(win, (x0 - 0.04, rail_y, fz_f - 0.008), (x1 + 0.04, rail_y + 0.036, fz_f + 0.010), "window-glow.fence")
            add_box(win, (x0 - 0.04, rail_y - 0.006, fz_f - 0.008), (x1 + 0.04, rail_y + 0.004, fz_f + 0.010), "window-glow.fence-shade")
        # Four upright wooden fence posts
        for post_x in (x0 + 0.16, x0 + 0.50, x0 + 0.86, x0 + 1.20):
            add_box(win, (post_x - 0.028, y0 - 0.02, fz_f - 0.012), (post_x + 0.028, y0 + 0.30, fz_f + 0.016), "window-glow.fence")
            add_box(win, (post_x + 0.016, y0 - 0.02, fz_f - 0.012), (post_x + 0.030, y0 + 0.30, fz_f + 0.016), "window-glow.fence-shade")

        # The casing, sill, glazing bars and tied-back curtains
        add_bevel_box(win, (x0 - 0.09, y0 - 0.04, wall - 0.02), (x0 + 0.03, y1 + 0.09, wall + 0.075), "trim-cream", bevel=0.006)
        add_bevel_box(win, (x1 - 0.03, y0 - 0.04, wall - 0.02), (x1 + 0.09, y1 + 0.09, wall + 0.075), "trim-cream", bevel=0.006)
        add_bevel_box(win, (x0 - 0.11, y1 - 0.02, wall - 0.02), (x1 + 0.11, y1 + 0.10, wall + 0.090), "trim-cream", bevel=0.007)
        # Clean inner reveal liner
        add_box(win, (x0, y0, z_back), (x0 + 0.03, y1, wall), "trim-shade")
        add_box(win, (x1 - 0.03, y0, z_back), (x1, y1, wall), "trim-shade")
        add_box(win, (x0, y1 - 0.03, z_back), (x1, y1, wall), "trim-shade")
        # Clean bevelled cream windowsill
        add_bevel_box(win, (x0 - 0.13, y0 - 0.06, wall - 0.14), (x1 + 0.13, y0 + 0.028, wall + 0.17), "trim-cream", bevel=0.007)
        # The meeting rail and top glazing bar, above the cow
        add_box(win, (x0, y0 + 1.06, wall - 0.08), (x1, y0 + 1.11, wall - 0.03), "trim-cream")
        add_box(win, (mx - 0.018, y0 + 1.08, wall - 0.075), (mx + 0.018, y1, wall - 0.035), "trim-cream")

        # A wooden curtain pole with finials, a curtain each side
        pole_y = y1 + 0.16
        add_tube(win, [(x0 - 0.32, pole_y, wall + 0.13), (x1 + 0.32, pole_y, wall + 0.13)], 0.016, "pine", sides=8)
        for end_x in (x0 - 0.34, x1 + 0.34):
            add_lathe(win, end_x, wall + 0.13, [(pole_y - 0.024, 0.022), (pole_y, 0.034), (pole_y + 0.024, 0.022)], "pine-light", sides=8, smooth=False)
        # Neat hanging curtains flanking left & right edges (pulled back cleanly so full view shows)
        for side_s, base_x in ((-1.0, x0 - 0.22), (1.0, x1 - 0.06)):
            for fi, (ox, fw, fcol) in enumerate(((0.0, 0.10, "curtain"), (0.09, 0.10, "curtain-fold"), (0.18, 0.10, "curtain"))):
                add_bevel_box(
                    win,
                    (base_x + ox, y0 - 0.14, wall + 0.08),
                    (base_x + ox + fw, pole_y - 0.01, wall + 0.165),
                    fcol,
                    bevel=0.012,
                )
            # Neat fabric tie-back strap around the lower middle of each curtain
            add_bevel_box(
                win,
                (base_x - 0.01, y0 + 0.42, wall + 0.075),
                (base_x + 0.29, y0 + 0.48, wall + 0.175),
                "curtain-tie",
                bevel=0.006,
            )

        # A small potted plant at the left of the sill
        plx, plz = x0 + 0.12, wall + 0.085
        ply = y0 + 0.028
        add_lathe(win, plx, plz, [(ply, 0.038), (ply + 0.085, 0.052), (ply + 0.095, 0.056)], "terracotta", sides=10, smooth=False)
        for ang_d in (0, 60, 120, 180, 240, 300):
            a = math.radians(ang_d)
            add_bevel_box(
                win,
                (plx + 0.025 * math.cos(a) - 0.018, ply + 0.08, plz + 0.025 * math.sin(a) - 0.018),
                (plx + 0.025 * math.cos(a) + 0.018, ply + 0.155, plz + 0.025 * math.sin(a) + 0.018),
                "plant-leaf",
                bevel=0.006,
                rot_z_deg=18.0 * math.cos(a),
                rot_x_deg=18.0 * math.sin(a),
            )

        self.room.hotspot("window", win.finish("window"), strict=False)

    # --- 11. The wardrobe: school jumper and Gran's five-string guitar jumper (`hit_wardrobe`) ---

    def family_wardrobe(self) -> None:
        """A honey-pine wardrobe, centre right (walkTo 1.2, -1.9), with both doors open so the
        jumpers read from cam_main: his green V-neck school jumper, and Gran's knitted red
        jumper with a five-string guitar on the front."""
        wall = self.wall
        wd = self.room.body()
        x0, x1 = 1.12, 2.34
        mx = 0.5 * (x0 + x1)  # 1.73
        z_back = wall + 0.06
        z_front = z_back + 0.56
        h = 2.12

        # The carcass round an open hanging bay with real depth: back, sides, plinth, drawer
        # Back panel, top, bottom floor, left side wall, right side wall
        add_box(wd, (x0, 0.0, z_back), (x1, h, z_back + 0.05), "wardrobe-inside")
        add_bevel_box(wd, (x0, 0.0, z_back), (x0 + 0.05, h, z_front - 0.02), "pine", bevel=0.006)
        add_bevel_box(wd, (x1 - 0.05, 0.0, z_back), (x1, h, z_front - 0.02), "pine", bevel=0.006)
        # Bottom storage drawer box (y = 0.08 .. 0.44) & plinth base
        add_box(wd, (x0 - 0.01, 0.0, z_back), (x1 + 0.01, 0.09, z_front), "pine-dark")
        add_bevel_box(wd, (x0 + 0.03, 0.09, z_back + 0.02), (x1 - 0.03, 0.44, z_front - 0.01), "pine", bevel=0.006)
        add_bevel_box(wd, (x0 + 0.06, 0.12, z_front - 0.02), (x1 - 0.06, 0.41, z_front + 0.018), "pine-trim", bevel=0.006)
        for kx in (x0 + 0.34, x1 - 0.34):
            add_lathe(wd, kx, z_front + 0.036, [(0.250, 0.018), (0.280, 0.018)], "pine-dark", sides=8)
        # Interior shelf above hanging rail & stepped bevelled cornice cap
        add_box(wd, (x0 + 0.04, 1.84, z_back + 0.04), (x1 - 0.04, 1.88, z_front - 0.04), "pine-dark")
        add_bevel_box(wd, (x0 - 0.045, h - 0.03, z_back - 0.02), (x1 + 0.045, h + 0.07, z_front + 0.045), "pine-light", bevel=0.010)
        # Shadowed inner cavity backing behind the hanging clothes
        add_box(wd, (x0 + 0.05, 0.45, z_back + 0.05), (x1 - 0.05, 1.84, z_back + 0.08), "wardrobe-shadow")
        # Wooden hanging rail running across the wardrobe interior
        rail_y, rail_z = 1.76, z_back + 0.28
        add_tube(wd, [(x0 + 0.05, rail_y, rail_z), (x1 - 0.05, rail_y, rail_z)], 0.014, "hanger", sides=8)

        # Left door (swung open -100° on its left hinge)
        l_hinge = (x0 + 0.03, 1.15, z_front - 0.02)
        l_ang = -100.0
        add_bevel_box(wd, (x0 + 0.03, 0.45, z_front - 0.045), (mx - 0.012, h - 0.04, z_front + 0.005), "pine-light", bevel=0.006, rot_y_deg=l_ang, pivot=l_hinge)
        add_box(wd, (x0 + 0.09, 0.56, z_front - 0.002), (mx - 0.07, h - 0.16, z_front + 0.015), "pine", rot_y_deg=l_ang, pivot=l_hinge)
        add_box(wd, (x0 + 0.09, 0.56, z_front - 0.055), (mx - 0.07, h - 0.16, z_front - 0.042), "pine", rot_y_deg=l_ang, pivot=l_hinge)
        add_box(wd, (mx - 0.075, 1.24, z_front + 0.004), (mx - 0.038, 1.28, z_front + 0.042), "pine-dark", rot_y_deg=l_ang, pivot=l_hinge)

        # Right door (swung open +108° on its right hinge)
        r_hinge = (x1 - 0.03, 1.15, z_front - 0.02)
        r_ang = 108.0
        add_bevel_box(wd, (mx + 0.012, 0.45, z_front - 0.045), (x1 - 0.03, h - 0.04, z_front + 0.005), "pine-light", bevel=0.006, rot_y_deg=r_ang, pivot=r_hinge)
        add_box(wd, (mx + 0.07, 0.56, z_front - 0.002), (x1 - 0.09, h - 0.16, z_front + 0.015), "pine", rot_y_deg=r_ang, pivot=r_hinge)
        add_box(wd, (mx + 0.07, 0.56, z_front - 0.055), (x1 - 0.09, h - 0.16, z_front - 0.042), "pine", rot_y_deg=r_ang, pivot=r_hinge)
        add_box(wd, (mx + 0.038, 1.24, z_front + 0.004), (mx + 0.075, 1.28, z_front + 0.042), "pine-dark", rot_y_deg=r_ang, pivot=r_hinge)

        # The clothes on wooden hangers, facing the room

        # His school jumper (left of the bay): a green V-neck with a shirt collar, gold trim
        # and a crest
        sjx, sjz = x0 + 0.34, rail_z + 0.02
        sj_yaw = -10.0
        sj_piv = (sjx, 1.32, sjz)
        # Wooden coat hanger & brass hook
        add_tube(wd, [(sjx, rail_y + 0.01, rail_z), (sjx, rail_y - 0.07, sjz)], 0.006, "chrome", sides=5)
        add_tube(wd, [(sjx - 0.18, 1.60, sjz), (sjx, 1.69, sjz), (sjx + 0.18, 1.60, sjz)], 0.011, "hanger", sides=6)
        # School jumper torso (clean tapered V-neck pullover)
        add_bevel_box(wd, (sjx - 0.16, 1.02, sjz - 0.055), (sjx + 0.16, 1.61, sjz + 0.055), "school-jumper", bevel=0.018, rot_y_deg=sj_yaw, pivot=sj_piv)
        # Sleeves hanging straight down at the sides
        for s_arm in (-1.0, 1.0):
            add_bevel_box(
                wd,
                (sjx + s_arm * 0.185 - 0.045, 1.06, sjz - 0.042),
                (sjx + s_arm * 0.185 + 0.045, 1.59, sjz + 0.042),
                "school-jumper",
                bevel=0.014,
                rot_z_deg=s_arm * 5.0,
                rot_y_deg=sj_yaw,
                pivot=sj_piv,
            )
            add_box(wd, (sjx + s_arm * 0.185 - 0.042, 1.04, sjz - 0.044), (sjx + s_arm * 0.185 + 0.042, 1.09, sjz + 0.044), "school-trim", rot_z_deg=s_arm * 5.0, rot_y_deg=sj_yaw, pivot=sj_piv)
        # Bottom ribbed gold hem stripe
        add_box(wd, (sjx - 0.162, 1.01, sjz - 0.057), (sjx + 0.162, 1.065, sjz + 0.058), "school-trim", rot_y_deg=sj_yaw, pivot=sj_piv)
        # White school shirt collar & V-neck gold trim on front chest
        add_poly_slab(wd, [(sjx - 0.068, 1.61), (sjx + 0.068, 1.61), (sjx, 1.46)], sjz + 0.042, sjz + 0.064, "school-trim")
        add_poly_slab(wd, [(sjx - 0.050, 1.615), (sjx + 0.050, 1.615), (sjx, 1.50)], sjz + 0.050, sjz + 0.068, "school-shirt")
        # Tiny gold school crest shield on left chest
        add_box(wd, (sjx + 0.055, 1.40, sjz + 0.050), (sjx + 0.105, 1.46, sjz + 0.066), "seal-gold", rot_y_deg=sj_yaw, pivot=sj_piv)

        # Gran's knitted jumper (right of the bay): red wool, cream rib and pattern bands,
        # and a guitar knitted on the chest with five strings
        gjx, gjz = x1 - 0.34, rail_z + 0.06
        # Coat hanger & brass hook
        add_tube(wd, [(gjx, rail_y + 0.01, rail_z), (gjx, rail_y - 0.07, gjz)], 0.006, "chrome", sides=5)
        add_tube(wd, [(gjx - 0.19, 1.60, gjz), (gjx, 1.69, gjz), (gjx + 0.19, 1.60, gjz)], 0.011, "hanger", sides=6)
        # The body
        add_bevel_box(wd, (gjx - 0.185, 0.96, gjz - 0.062), (gjx + 0.185, 1.61, gjz + 0.062), "gran-wool", bevel=0.022)
        # Chunky crew neck collar & ribbed hem band
        add_bevel_box(wd, (gjx - 0.085, 1.57, gjz - 0.058), (gjx + 0.085, 1.64, gjz + 0.064), "gran-rib", bevel=0.012)
        add_box(wd, (gjx - 0.188, 0.95, gjz - 0.064), (gjx + 0.188, 1.03, gjz + 0.066), "gran-rib")
        # Chunky knitted sleeves with cream Fair-Isle cuff bands
        for s_arm in (-1.0, 1.0):
            add_bevel_box(
                wd,
                (gjx + s_arm * 0.205 - 0.048, 1.02, gjz - 0.046),
                (gjx + s_arm * 0.205 + 0.048, 1.59, gjz + 0.046),
                "gran-wool",
                bevel=0.016,
                rot_z_deg=s_arm * 6.0,
            )
            add_box(wd, (gjx + s_arm * 0.205 - 0.048, 1.01, gjz - 0.048), (gjx + s_arm * 0.205 + 0.048, 1.07, gjz + 0.048), "gran-rib", rot_z_deg=s_arm * 6.0)
        # Cream knitted pattern border stripes across top & bottom of jumper chest
        add_box(wd, (gjx - 0.175, 1.05, gjz + 0.058), (gjx + 0.175, 1.08, gjz + 0.068), "gran-pattern")
        add_box(wd, (gjx - 0.175, 1.53, gjz + 0.058), (gjx + 0.175, 1.555, gjz + 0.068), "gran-pattern")

        # The knitted five-string guitar on the chest (front face at z = gjz + 0.065)
        gz_m = gjz + 0.064
        # Acoustic guitar body (figure-eight polygon silhouette in warm knitted ochre)
        add_poly_slab(
            wd,
            [
                (gjx - 0.078, 1.11),
                (gjx + 0.078, 1.11),
                (gjx + 0.095, 1.17),
                (gjx + 0.062, 1.23),
                (gjx + 0.078, 1.29),
                (gjx + 0.052, 1.34),
                (gjx - 0.052, 1.34),
                (gjx - 0.078, 1.29),
                (gjx - 0.062, 1.23),
                (gjx - 0.095, 1.17),
            ],
            gz_m,
            gz_m + 0.010,
            "gran-guitar",
        )
        # Dark soundhole & bridge
        add_lathe(wd, gjx, gz_m + 0.012, [(1.235, 0.028), (1.262, 0.032), (1.288, 0.028)], "gran-neck", sides=8, smooth=False)
        add_box(wd, (gjx - 0.042, 1.155, gz_m + 0.008), (gjx + 0.042, 1.175, gz_m + 0.014), "gran-neck")
        # Guitar neck & headstock extending up toward the crew neck
        add_box(wd, (gjx - 0.028, 1.33, gz_m), (gjx + 0.028, 1.485, gz_m + 0.011), "gran-neck")
        add_box(wd, (gjx - 0.038, 1.48, gz_m), (gjx + 0.038, 1.535, gz_m + 0.011), "gran-guitar")
        # Five knitted strings
        for st_i in range(5):
            st_x = gjx - 0.020 + st_i * 0.010
            add_box(wd, (st_x - 0.0022, 1.165, gz_m + 0.012), (st_x + 0.0022, 1.510, gz_m + 0.016), "gran-string")

        # Neatly stacked childhood board-game / storage boxes on top of the straight wardrobe
        sy0 = h + 0.07
        add_bevel_box(wd, (x0 + 0.08, sy0, z_back + 0.08), (x0 + 0.64, sy0 + 0.14, z_front - 0.06), "box-teal", bevel=0.007)
        add_bevel_box(wd, (x0 + 0.12, sy0 + 0.14, z_back + 0.10), (x0 + 0.60, sy0 + 0.25, z_front - 0.08), "box-ochre", bevel=0.007)
        add_bevel_box(wd, (x0 + 0.72, sy0, z_back + 0.10), (x1 - 0.08, sy0 + 0.26, z_front - 0.08), "box-cream", bevel=0.008)
        add_box(wd, (x0 + 0.71, sy0 + 0.22, z_back + 0.09), (x1 - 0.07, sy0 + 0.28, z_front - 0.07), "box-teal")

        self.room.hotspot("wardrobe", wd.finish("wardrobe"), strict=False)

    # --- Extra detail close-up renders for visual quality inspection ---

    def detail_closeups(self, folder: str) -> None:
        """Render close-up shots of the key hero areas into `folder` alongside standard previews."""
        wall = self.wall
        shots = [
            # Bed, duvet, glowing phone & charger, school posters, Punland postcard & guitar stand
            ("closeup-bed.png", Vector((-1.95, 1.55, -0.35)), Vector((-2.05, 1.05, wall + 0.45)), 38.0),
            # Daylight window: green field, wooden fence & literal cow being a cow
            ("closeup-window.png", Vector((0.18, 2.02, -0.85)), Vector((0.18, 1.92, wall)), 34.0),
            # Open wardrobe: school jumper & Gran's knitted five-string guitar jumper
            ("closeup-wardrobe.png", Vector((1.72, 1.50, -0.75)), Vector((1.73, 1.32, wall + 0.30)), 36.0),
            # Small study desk, chair, bookshelf, school certificates & corkboard
            ("closeup-desk.png", Vector((3.10, 1.65, -0.25)), Vector((3.45, 1.35, wall + 0.35)), 42.0),
        ]
        for filename, pos, look, fov in shots:
            cam = self.room.shot(filename.removesuffix(".png"), pos, look, fov)
            render(os.path.join(folder, filename), cam, SCENE_WIDTH, SCENE_HEIGHT)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("literal-village", COLOURS, content=DEFAULT_CONTENT)
    bedroom = LiteralVillageRoom(room)
    bedroom.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        out_dir = os.path.abspath(args.previews)
        room.previews(out_dir)
        bedroom.detail_closeups(out_dir)


if __name__ == "__main__":
    main()
