"""Inside The Co-op (#346), a supermarket off the High Street staffed entirely by chickens.
docs/design/rooms/co-op.svg is the layout: the High Street door on the left, a waist-height
checkout counter with conveyor & till, two nesting-box-style shelving aisles stocked with
tins, milk, bread, cereal, washing-up liquid and cat food (with straw on the floor by the egg
crates), a pointedly empty fresh-produce aisle ("FRESH PRODUCE: PLEASE ASK THE PRODUCE"), a
bakery counter at the back right, the manager's office window up a few steps, an overhead
hand-painted banner ("OWNED BY OUR MEMBERS. LAID BY OUR STAFF."), and a "FREE RANGE, FAIR
PRICES" poster. Built as a closed set with Room.shell so close-ups and reverse views show zero
void.

    blender -b --factory-startup --python art/blender/co-op.py -- \\
        --out frontend/public/models/scenes/co-op.glb \\
        [--previews docs/screenshots/blender/co-op]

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

COLOURS = {
    # Floor tiles & straw
    "tile-a": "#B8B0A0",
    "tile-b": "#A9A191",
    "tile-grout": "#877F70",
    "mat": "#4A464E",
    "straw": "#D9B86C",
    "straw-dark": "#B8934A",
    # Closed-set walls, wainscot, ceiling
    "wall": "#3D584A",
    "wall-deep": "#2E463B",
    "wainscot": "#5C4535",
    "rail": "#7D5838",
    "skirting": "#3A2C22",
    "ceiling": "#2C3532",
    "beam": "#3A2C22",
    # Co-op fascia, door & signage
    "coop-green": "#24473A",
    "coop-teal": "#5FA39A",
    "door-frame": "#2A1C1A",
    "window-glow": "#E8B566",
    "sign-gold": "#E3C58A",
    "cream": "#EAE4D8",
    "ink": "#221E24",
    # Timber shelving, nesting boxes, counters
    "wood-dark": "#4A3425",
    "wood-mid": "#724E33",
    "wood-light": "#986B46",
    "counter-top": "#8A5E3B",
    "belt": "#2B2D34",
    "till": "#5E5A62",
    "till-dark": "#3A3C46",
    "glass": "#9AB2BC",
    "brass": "#C9A86A",
    # Groceries & bakery items (muted STYLE.md palette)
    "tin-red": "#C8483B",
    "tin-teal": "#5FA39A",
    "tin-violet": "#8A7FA8",
    "tin-gold": "#D9A452",
    "milk": "#ECE8E0",
    "milk-cap": "#4D89A8",
    "cereal-amber": "#C98A46",
    "soap-green": "#4F8A68",
    "cat-food": "#9C5542",
    "bread": "#C68D4A",
    "bread-crust": "#8A5428",
    "egg": "#EAE2CE",
    "poster-red": "#C8483B",
    "bulb": "#FFE3A0",
    "lamp-shade": "#2F5246",
    "cord": "#1E1E24",
}

#: Fallback layout metadata used until Annie exports frontend/src/content/rooms/co-op.json.
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/co-op",
    "label": "PUNLAND · THE CO-OP",
    "place": {"verb": "In", "name": "The Co-op"},
    "start": {"x": -2.4, "z": -0.6},
    "walkable": [
        {"x": -3.8, "z": -2.6},
        {"x": 3.8, "z": -2.6},
        {"x": 3.5, "z": 0.0},
        {"x": -3.5, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -2.8, "z": -1.8}},
        {"id": "till", "target": {"node": "till"}, "walkTo": {"x": -1.7, "z": -1.3}},
        {"id": "shelves", "target": {"node": "shelves"}, "walkTo": {"x": 0.0, "z": -1.6}},
        {"id": "produce", "target": {"node": "produce"}, "walkTo": {"x": 1.6, "z": -1.7}},
        {"id": "bakery", "target": {"node": "bakery"}, "walkTo": {"x": 2.6, "z": -1.5}},
        {"id": "banner", "target": {"node": "banner"}, "walkTo": {"x": 0.0, "z": -1.0}},
        # Preview placements for the Co-op chicken staff (#347-#351)
        {"id": "cluck-berry", "target": {"entity": "cluck-berry", "at": {"x": -1.85, "z": -2.35}}, "walkTo": {"x": -1.75, "z": -1.15}},
        {"id": "egg-sheeran", "target": {"entity": "egg-sheeran", "at": {"x": -0.35, "z": -2.25}}, "walkTo": {"x": -0.35, "z": -1.10}},
        {"id": "broody-mars", "target": {"entity": "broody-mars", "at": {"x": 2.90, "z": -2.40}}, "walkTo": {"x": 2.45, "z": -1.25}},
        {"id": "eggy-pop", "target": {"entity": "eggy-pop", "at": {"x": -3.10, "z": -0.75}}, "walkTo": {"x": -2.10, "z": -0.75}},
    ],
}

BACK_Z = -4.2
LEFT_X = -6.8
RIGHT_X = 6.8
CEIL_Y = 3.55


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint(body: Body, faces: Sequence[bmesh.types.BMFace], part: str, *, smooth: bool = False) -> None:
    slot = _ensure_slot(body, part)
    valid = [f for f in faces if f.is_valid]
    for f in valid:
        f.material_index = slot
        f.smooth = smooth
    if valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)


def add_box(body: Body, lo: Point, hi: Point, part: str) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(p)) for p in pts]
    quads = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (0, 4, 7, 3), (1, 2, 6, 5),
    ]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    _paint(body, faces, part, smooth=False)


def add_cyl_y(body: Body, cx: float, y0: float, y1: float, cz: float, r: float, part: str, sides: int = 8) -> None:
    bm = body.bm
    bot = [bm.verts.new(blender((cx + r * math.cos(2 * math.pi * i / sides), y0, cz + r * math.sin(2 * math.pi * i / sides)))) for i in range(sides)]
    top = [bm.verts.new(blender((cx + r * math.cos(2 * math.pi * i / sides), y1, cz + r * math.sin(2 * math.pi * i / sides)))) for i in range(sides)]
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
    faces.append(bm.faces.new(list(reversed(bot))))
    faces.append(bm.faces.new(top))
    _paint(body, faces, part, smooth=True)


def add_ellipsoid(body: Body, c: Point, r: tuple[float, float, float], part: str, segs: int = 8, rings: int = 4) -> None:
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
            bm.verts.new(blender((cx + rx * cp * math.cos(2 * math.pi * i / segs), cy + ry * sp, cz + rz * cp * math.sin(2 * math.pi * i / segs))))
            for i in range(segs)
        ])
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((bot, lat[0][j], lat[0][i])))
    for r0, r1 in zip(lat[:-1], lat[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((lat[-1][i], lat[-1][j], top)))
    _paint(body, faces, part, smooth=True)


class CoOp:
    def __init__(self, room: Room):
        self.room = room
        self.body = room.body()

    def shell_and_floor(self) -> None:
        # Walkable floor mesh (`floor`, flat at y=0, front edge <= FRONT = 0.0)
        self.room.floor(
            [(LEFT_X, BACK_Z), (RIGHT_X, BACK_Z), (RIGHT_X, FRONT), (LEFT_X, FRONT)],
            "tile-a",
        )
        # Closed set shell: left, right, front wall behind cam_main, sub-floor & ceiling (zero void!)
        self.room.shell(
            self.body,
            LEFT_X,
            RIGHT_X,
            BACK_Z,
            CEIL_Y,
            "wall",
            floor="tile-b",
            ceiling="ceiling",
        )
        # Back wall + wainscot + dado rail + skirting across all four walls
        add_box(self.body, (LEFT_X, 0.0, BACK_Z - 0.16), (RIGHT_X, CEIL_Y + 0.1, BACK_Z), "wall")
        add_box(self.body, (LEFT_X, 0.0, BACK_Z), (RIGHT_X, 1.05, BACK_Z + 0.03), "wainscot")
        add_box(self.body, (LEFT_X, 1.03, BACK_Z), (RIGHT_X, 1.11, BACK_Z + 0.06), "rail")
        add_box(self.body, (LEFT_X, 0.0, BACK_Z), (RIGHT_X, 0.12, BACK_Z + 0.05), "skirting")

        # Dress left & right side walls + front wall behind cam_main so reverse/closeups feel rich!
        dress_parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "frame": "wood-dark",
            "picture": "cream",
            "poster": "coop-green",
            "poster-mark": "sign-gold",
        }
        self.room.dress(self.body, LEFT_X, BACK_Z, 1.0, dress_parts, rail=1.05, skirting=0.12, pictures=(1.8, 4.2), poster=6.5)
        self.room.dress(self.body, RIGHT_X, BACK_Z, -1.0, dress_parts, rail=1.05, skirting=0.12, pictures=(1.8, 4.2), poster=6.5)

        # Front wall wainscot & "FREE RANGE, FAIR PRICES" poster on front wall for reverse shot
        fz = self.room.front
        add_box(self.body, (LEFT_X, 0.0, fz - 0.03), (RIGHT_X, 1.05, fz), "wainscot")
        add_box(self.body, (LEFT_X, 1.03, fz - 0.06), (RIGHT_X, 1.11, fz), "rail")
        add_box(self.body, (-1.2, 1.45, fz - 0.05), (1.2, 2.45, fz - 0.01), "coop-green")
        add_box(self.body, (-1.12, 1.53, fz - 0.06), (1.12, 2.37, fz - 0.04), "cream")
        self.room.sign("front-poster-1", "FREE RANGE", "coop-green", 0.22, (0.0, 2.08, fz - 0.07), turn=(0, 180, 0))
        self.room.sign("front-poster-2", "FAIR PRICES", "poster-red", 0.22, (0.0, 1.76, fz - 0.07), turn=(0, 180, 0))

        # Subtle checkerboard supermarket tiles across floor (y = 0.002)
        for ix in range(-6, 6):
            for iz in range(-4, 0):
                if (ix + iz) % 2 == 0:
                    add_box(self.body, (ix * 0.95, 0.001, iz * 0.95 - 0.2), (ix * 0.95 + 0.92, 0.004, iz * 0.95 + 0.72), "tile-b")

        # Exposed timber ceiling beams & warm green enamel pendant shop lamps
        for bx in (-4.0, -1.35, 1.35, 4.0):
            add_box(self.body, (bx - 0.09, CEIL_Y - 0.18, BACK_Z), (bx + 0.09, CEIL_Y, fz), "beam")
        for lx, lz in ((-2.75, -2.0), (2.75, -2.0)):
            add_cyl_y(self.body, lx, 2.85, CEIL_Y, lz, 0.014, "cord", sides=6)
            add_cyl_y(self.body, lx, 2.72, 2.86, lz, 0.24, "lamp-shade", sides=10)
            add_ellipsoid(self.body, (lx, 2.71, lz), (0.08, 0.07, 0.08), "bulb", segs=8, rings=4)

    def exit_door(self) -> None:
        """Left-wall High Street exit door (`hit_door`) with warm dusk glass & EXIT sign."""
        door = self.room.body()
        x0, x1 = -4.15, -3.10
        z = BACK_Z + 0.02
        add_box(door, (x0 - 0.09, 0.0, z), (x1 + 0.09, 2.38, z + 0.08), "door-frame")
        add_box(door, (x0, 0.02, z + 0.02), (x1, 2.28, z + 0.10), "coop-green")
        add_box(door, (x0 + 0.14, 1.16, z + 0.09), (x1 - 0.14, 2.12, z + 0.12), "window-glow")
        add_box(door, (0.5 * (x0 + x1) - 0.025, 1.16, z + 0.11), (0.5 * (x0 + x1) + 0.025, 2.12, z + 0.13), "coop-green")
        add_box(door, (x0 + 0.14, 1.62, z + 0.11), (x1 - 0.14, 1.66, z + 0.13), "coop-green")
        add_box(door, (x0 + 0.14, 0.18, z + 0.09), (x1 - 0.14, 0.96, z + 0.12), "cream")
        # Brass push bar & doormat
        add_box(door, (x0 + 0.18, 1.02, z + 0.11), (x1 - 0.18, 1.07, z + 0.16), "brass")
        add_box(door, (x0 - 0.05, 0.0, z + 0.12), (x1 + 0.05, 0.02, z + 0.72), "mat")
        # Illuminated EXIT sign above door
        add_box(door, (x0 + 0.20, 2.46, z + 0.02), (x1 - 0.20, 2.72, z + 0.10), "coop-green")
        sign = self.room.sign("exit-sign", "HIGH STREET", "sign-gold", 0.13, (0.5 * (x0 + x1), 2.59, z + 0.11))
        self.room.hotspot("door", door.finish("door"), sign, strict=False)

    def overhead_banner(self) -> None:
        """Hand-painted Co-op banner (`hit_banner`): 'OWNED BY OUR MEMBERS. LAID BY OUR STAFF.'"""
        ban = self.room.body()
        z = BACK_Z + 0.10
        add_box(ban, (-2.65, 2.62, z - 0.04), (2.65, 3.30, z + 0.03), "coop-green")
        add_box(ban, (-2.70, 2.58, z - 0.02), (2.70, 2.63, z + 0.05), "sign-gold")
        add_box(ban, (-2.70, 3.29, z - 0.02), (2.70, 3.34, z + 0.05), "sign-gold")
        s1 = self.room.sign("banner-title", "THE CO-OP", "sign-gold", 0.30, (0.0, 3.07, z + 0.045), spacing=1.2)
        s2 = self.room.sign(
            "banner-tagline",
            "OWNED BY OUR MEMBERS. LAID BY OUR STAFF.",
            "cream",
            0.145,
            (0.0, 2.77, z + 0.045),
            spacing=1.05,
        )
        self.room.hotspot("banner", ban.finish("banner"), s1, s2, strict=False)

    def checkout_till(self) -> None:
        """Waist-height checkout counter by the door (`hit_till`, ~0.85 m tall) with belt & till."""
        till = self.room.body()
        x0, x1 = -2.65, -1.15
        z_back, z_front = -2.10, -1.48
        y_top = 0.85
        # Carcass & overhanging counter-top slab
        add_box(till, (x0, 0.0, z_back), (x1, y_top - 0.06, z_front), "coop-green")
        add_box(till, (x0 + 0.08, 0.14, z_front - 0.01), (x1 - 0.08, y_top - 0.16, z_front + 0.025), "cream")
        add_box(till, (x0 - 0.04, y_top - 0.06, z_back - 0.03), (x1 + 0.04, y_top, z_front + 0.04), "counter-top")
        # Dark rubber checkout conveyor belt + wooden next-customer divider
        add_box(till, (x0 + 0.10, y_top, z_back + 0.12), (x0 + 0.92, y_top + 0.025, z_front - 0.12), "belt")
        add_box(till, (x0 + 0.50, y_top + 0.025, z_back + 0.18), (x0 + 0.56, y_top + 0.055, z_front - 0.18), "sign-gold")
        # Vintage supermarket till on the right side of the checkout
        tx, tz = x1 - 0.28, 0.5 * (z_back + z_front)
        add_box(till, (tx - 0.19, y_top, tz - 0.16), (tx + 0.19, y_top + 0.11, tz + 0.16), "till")
        add_box(till, (tx - 0.16, y_top + 0.11, tz - 0.14), (tx + 0.16, y_top + 0.25, tz + 0.08), "till-dark")
        add_box(till, (tx - 0.12, y_top + 0.25, tz - 0.12), (tx + 0.12, y_top + 0.36, tz - 0.04), "till")
        add_box(till, (tx - 0.09, y_top + 0.27, tz - 0.045), (tx + 0.09, y_top + 0.34, tz - 0.03), "coop-teal")
        # Little tin of cat food & milk carton waiting on the conveyor!
        add_cyl_y(till, x0 + 0.28, y_top + 0.025, y_top + 0.12, tz, 0.042, "cat-food", sides=8)
        add_box(till, (x0 + 0.68, y_top + 0.025, tz - 0.045), (x0 + 0.78, y_top + 0.21, tz + 0.045), "milk")
        add_box(till, (x0 + 0.70, y_top + 0.21, tz - 0.025), (x0 + 0.76, y_top + 0.24, tz + 0.025), "milk-cap")
        self.room.hotspot("till", till.finish("till"), strict=False)

    def nesting_shelves_and_straw(self) -> None:
        """Two aisles of nesting-box shelving (`hit_shelves`) stocked with tins, milk, bread,
        cereal, washing-up liquid, cat food & egg cartons, plus straw scattered on the floor!"""
        sh = self.room.body()
        z_back = BACK_Z + 0.06
        z_front = BACK_Z + 0.70

        # Two tall wooden nesting-box supermarket shelving units along the back-center
        for unit_i, (x0, x1) in enumerate(((-0.85, 0.45), (0.65, 1.95))):
            # Timber outer carcass & nesting-box cubby dividers
            add_box(sh, (x0, 0.0, z_back), (x1, 2.25, z_back + 0.05), "wood-dark")
            for sx in (x0, 0.5 * (x0 + x1), x1):
                add_box(sh, (sx - 0.035, 0.0, z_back), (sx + 0.035, 2.25, z_front), "wood-mid")
            # Slanted coop-roof trim along top of each nesting-box shelf unit!
            add_box(sh, (x0 - 0.06, 2.24, z_back), (x1 + 0.06, 2.34, z_front + 0.08), "coop-green")

            shelf_ys = (0.28, 0.78, 1.28, 1.78)
            for sy in shelf_ys:
                add_box(sh, (x0, sy - 0.04, z_back), (x1, sy, z_front + 0.02), "wood-light")
                # Nesting-box lip rail along front edge
                add_box(sh, (x0, sy, z_front - 0.02), (x1, sy + 0.055, z_front + 0.02), "wood-mid")

            # Stock the shelves with groceries (tins, milk, cereal, washing-up liquid, cat food, eggs)!
            if unit_i == 0:
                # Top shelf: colourful cereal boxes
                for k, col in enumerate(("cereal-amber", "tin-red", "tin-teal", "tin-violet", "tin-gold")):
                    cx = x0 + 0.14 + k * 0.24
                    add_box(sh, (cx - 0.08, 1.78, z_back + 0.22), (cx + 0.08, 2.12, z_front - 0.10), col)
                # 3rd shelf: tins of soup & cat food stacked neatly
                for k, col in enumerate(("tin-red", "tin-red", "cat-food", "cat-food", "tin-gold", "tin-teal")):
                    cx = x0 + 0.12 + k * 0.20
                    add_cyl_y(sh, cx, 1.28, 1.44, z_front - 0.22, 0.052, col, sides=8)
                    add_cyl_y(sh, cx, 1.44, 1.60, z_front - 0.22, 0.050, col, sides=8)
                # 2nd shelf: milk cartons & green washing-up liquid bottles
                for k in range(3):
                    cx = x0 + 0.16 + k * 0.18
                    add_box(sh, (cx - 0.055, 0.78, z_front - 0.28), (cx + 0.055, 1.04, z_front - 0.14), "milk")
                    add_box(sh, (cx - 0.03, 1.04, z_front - 0.24), (cx + 0.03, 1.08, z_front - 0.18), "milk-cap")
                for k in range(3):
                    cx = x0 + 0.78 + k * 0.17
                    add_cyl_y(sh, cx, 0.78, 1.04, z_front - 0.22, 0.046, "soap-green", sides=8)
                    add_cyl_y(sh, cx, 1.04, 1.11, z_front - 0.22, 0.020, "sign-gold", sides=6)
                # Bottom nesting-box shelf: straw bedding & plump eggs!
                add_box(sh, (x0 + 0.06, 0.28, z_back + 0.10), (x1 - 0.06, 0.36, z_front - 0.04), "straw")
                for ex in (x0 + 0.22, x0 + 0.36, x0 + 0.50, x0 + 0.80, x0 + 0.94, x0 + 1.08):
                    add_ellipsoid(sh, (ex, 0.41, z_front - 0.24), (0.045, 0.058, 0.045), "egg", segs=7, rings=4)
            else:
                # Unit 2: bread loaves, tins, more milk, cat food & egg baskets
                for k in range(4):
                    cx = x0 + 0.18 + k * 0.29
                    add_ellipsoid(sh, (cx, 1.88, z_front - 0.24), (0.11, 0.085, 0.08), "bread", segs=8, rings=4)
                for k, col in enumerate(("tin-teal", "tin-gold", "tin-violet", "tin-red", "cat-food", "tin-teal")):
                    cx = x0 + 0.12 + k * 0.20
                    add_cyl_y(sh, cx, 1.28, 1.48, z_front - 0.22, 0.054, col, sides=8)
                for k, col in enumerate(("cat-food", "cat-food", "cereal-amber", "soap-green", "milk")):
                    cx = x0 + 0.16 + k * 0.23
                    add_box(sh, (cx - 0.07, 0.78, z_front - 0.30), (cx + 0.07, 1.08, z_front - 0.14), col)
                # Bottom nesting shelf: straw & eggs
                add_box(sh, (x0 + 0.06, 0.28, z_back + 0.10), (x1 - 0.06, 0.36, z_front - 0.04), "straw")
                for ex in (x0 + 0.22, x0 + 0.38, x0 + 0.84, x0 + 1.02):
                    add_ellipsoid(sh, (ex, 0.41, z_front - 0.22), (0.045, 0.058, 0.045), "egg", segs=7, rings=4)

        # Scattered golden straw wisps on the floor right in front of the egg shelves!
        straw_bits = [
            (-0.62, -3.28, 0.26, 0.03), (-0.20, -3.15, 0.22, 0.025), (0.18, -3.35, 0.28, 0.03),
            (0.85, -3.22, 0.24, 0.028), (1.28, -3.10, 0.22, 0.025), (1.62, -3.32, 0.25, 0.03),
            (-0.40, -3.02, 0.18, 0.024), (1.05, -2.98, 0.20, 0.025),
        ]
        for idx, (sx, sz, sw, sd) in enumerate(straw_bits):
            add_box(sh, (sx - sw * 0.5, 0.004, sz - sd * 0.5), (sx + sw * 0.5, 0.018, sz + sd * 0.5), "straw" if idx % 2 == 0 else "straw-dark")

        # "FREE RANGE, FAIR PRICES" poster framed between the door and the shelving
        add_box(sh, (-2.88, 1.50, BACK_Z + 0.03), (-1.92, 2.30, BACK_Z + 0.06), "wood-dark")
        add_box(sh, (-2.82, 1.56, BACK_Z + 0.05), (-1.98, 2.24, BACK_Z + 0.07), "cream")
        p1 = self.room.sign("poster-fr-1", "FREE RANGE,", "coop-green", 0.115, (-2.40, 2.02, BACK_Z + 0.08))
        p2 = self.room.sign("poster-fr-2", "FAIR PRICES", "poster-red", 0.115, (-2.40, 1.78, BACK_Z + 0.08))

        self.room.hotspot("shelves", sh.finish("shelves"), p1, p2, strict=False)

    def empty_produce_aisle(self) -> None:
        """Pointedly EMPTY fresh-produce display (`hit_produce`) with empty slatted crates and
        a crisp Bebas Neue sign: 'FRESH PRODUCE: PLEASE ASK THE PRODUCE.'"""
        prod = self.room.body()
        x0, x1 = 2.15, 3.15
        z_back = BACK_Z + 0.08
        z_front = BACK_Z + 0.78
        # Slanted wooden produce stand — COMPLETELY EMPTY!
        add_box(prod, (x0, 0.0, z_back), (x1, 0.92, z_front), "wood-mid")
        add_box(prod, (x0 + 0.06, 0.88, z_back + 0.06), (x1 - 0.06, 0.96, z_front - 0.04), "wood-dark")
        # Three empty wooden slatted produce crates sitting sadly empty on top
        for cx in (x0 + 0.19, x0 + 0.50, x0 + 0.81):
            add_box(prod, (cx - 0.13, 0.95, z_back + 0.14), (cx + 0.13, 0.98, z_front - 0.10), "wood-light")
            for ox in (-0.12, 0.12):
                add_box(prod, (cx + ox - 0.012, 0.98, z_back + 0.14), (cx + ox + 0.012, 1.12, z_front - 0.10), "wood-light")
            add_box(prod, (cx - 0.13, 0.98, z_front - 0.12), (cx + 0.13, 1.12, z_front - 0.095), "wood-light")
        # Overhead signboard on twin wooden posts reading "FRESH PRODUCE: PLEASE ASK THE PRODUCE"
        for px in (x0 + 0.10, x1 - 0.10):
            add_box(prod, (px - 0.025, 0.92, z_back + 0.06), (px + 0.025, 1.78, z_back + 0.12), "wood-dark")
        add_box(prod, (x0 - 0.06, 1.48, z_back + 0.08), (x1 + 0.06, 1.98, z_back + 0.15), "coop-green")
        s1 = self.room.sign("produce-1", "FRESH PRODUCE:", "sign-gold", 0.11, (0.5 * (x0 + x1), 1.82, z_back + 0.165))
        s2 = self.room.sign("produce-2", "PLEASE ASK THE PRODUCE", "cream", 0.085, (0.5 * (x0 + x1), 1.62, z_back + 0.165))
        self.room.hotspot("produce", prod.finish("produce"), s1, s2, strict=False)

    def bakery_and_managers_window(self) -> None:
        """Bakery counter (`hit_bakery`) on the right and Henny Lennox's raised manager's office
        window up three wooden steps behind it."""
        bak = self.room.body()
        # Bakery counter (waist height ~0.88 m) with glass sneeze guard & warm golden loaves!
        x0, x1 = 3.30, 4.75
        z_back, z_front = -2.25, -1.60
        y_top = 0.88
        add_box(bak, (x0, 0.0, z_back), (x1, y_top - 0.05, z_front), "wood-mid")
        add_box(bak, (x0 - 0.04, y_top - 0.05, z_back - 0.03), (x1 + 0.04, y_top, z_front + 0.04), "counter-top")
        # Brass-framed pastry showcase top
        add_box(bak, (x0 + 0.06, y_top, z_front - 0.04), (x1 - 0.06, y_top + 0.34, z_front), "glass")
        add_box(bak, (x0 + 0.06, y_top + 0.33, z_back + 0.10), (x1 - 0.06, y_top + 0.36, z_front + 0.01), "brass")
        # Golden baked loaves & round sourdough boules inside bakery display
        for bx in (x0 + 0.28, x0 + 0.62, x0 + 0.96, x0 + 1.24):
            add_ellipsoid(bak, (bx, y_top + 0.09, 0.5 * (z_back + z_front)), (0.12, 0.085, 0.095), "bread", segs=8, rings=4)
            add_ellipsoid(bak, (bx, y_top + 0.14, 0.5 * (z_back + z_front)), (0.09, 0.04, 0.07), "bread-crust", segs=7, rings=3)
        sign_b = self.room.sign("bakery-sign", "BAKERY", "sign-gold", 0.14, (0.5 * (x0 + x1), 0.52, z_front + 0.02))
        self.room.hotspot("bakery", bak.finish("bakery"), sign_b, strict=False)

        # Manager's raised office window & 3 wooden steps up on the back-right wall (into main body)
        mx0, mx1 = 3.40, 4.95
        mz = BACK_Z + 0.05
        # Three sturdy wooden steps climbing to the manager's platform
        for step_i in range(3):
            sy = (step_i + 1) * 0.18
            sz = mz + 0.95 - step_i * 0.28
            add_box(self.body, (mx0, 0.0, mz), (mx1, sy, sz), "wood-mid")
            add_box(self.body, (mx0 - 0.02, sy - 0.03, sz - 0.02), (mx1 + 0.02, sy, sz + 0.02), "wood-light")
        # Framed lit manager's office window overlooking the supermarket floor!
        add_box(self.body, (mx0 + 0.10, 1.38, mz), (mx1 - 0.10, 2.48, mz + 0.10), "door-frame")
        add_box(self.body, (mx0 + 0.18, 1.46, mz + 0.08), (mx1 - 0.18, 2.40, mz + 0.12), "window-glow")
        add_box(self.body, (0.5 * (mx0 + mx1) - 0.03, 1.46, mz + 0.10), (0.5 * (mx0 + mx1) + 0.03, 2.40, mz + 0.13), "door-frame")
        add_box(self.body, (mx0 + 0.10, 2.52, mz + 0.04), (mx1 - 0.10, 2.74, mz + 0.10), "coop-green")
        self.room.sign("manager-sign", "MANAGER", "sign-gold", 0.12, (0.5 * (mx0 + mx1), 2.63, mz + 0.115))


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("co-op", COLOURS, content=DEFAULT_CONTENT)
    coop = CoOp(room)
    coop.shell_and_floor()
    coop.exit_door()
    coop.overhead_banner()
    coop.checkout_till()
    coop.nesting_shelves_and_straw()
    coop.empty_produce_aisle()
    coop.bakery_and_managers_window()
    coop.body.finish("co-op")
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
