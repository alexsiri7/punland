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
#: The shop is longer than one view: the camera follows the player along it (content
#: `camera.follow`), past the trolley bay on the left and the dairy and tins on the right.
LEFT_X = -9.8
RIGHT_X = 13.2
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


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    prof: Sequence[tuple[float, float]],
    part: str,
    sides: int = 12,
) -> None:
    """Smooth revolved solid around vertical axis (cx, *, cz) for bottles, jars, loaves & eggs."""
    bm = body.bm
    rings = [
        [
            bm.verts.new(blender((cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * math.sin(2 * math.pi * i / sides))))
            for i in range(sides)
        ]
        for y, r in prof
    ]
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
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
        # Back wall + upper frieze cornice & Sign-gold trim casting crisp upper-left shadow
        add_box(self.body, (LEFT_X, 0.0, BACK_Z - 0.16), (RIGHT_X, CEIL_Y + 0.1, BACK_Z), "wall")
        add_box(self.body, (LEFT_X, CEIL_Y - 0.24, BACK_Z), (RIGHT_X, CEIL_Y - 0.08, BACK_Z + 0.15), "coop-green")
        add_box(self.body, (LEFT_X, CEIL_Y - 0.28, BACK_Z), (RIGHT_X, CEIL_Y - 0.23, BACK_Z + 0.09), "sign-gold")

        # Vertical wall pilasters framing the door, shelving, produce & manager bays
        for px in (-9.25, -6.8, -4.42, -2.92, -1.02, 2.04, 3.28, 5.05, 8.85, 12.55):
            add_box(self.body, (px - 0.075, 0.0, BACK_Z), (px + 0.075, CEIL_Y - 0.24, BACK_Z + 0.09), "wall-deep")
            add_box(self.body, (px - 0.095, CEIL_Y - 0.36, BACK_Z), (px + 0.095, CEIL_Y - 0.24, BACK_Z + 0.13), "wood-dark")

        # Moulded timber wainscoting with projecting dado rail, stepped skirting & fielded panels
        add_box(self.body, (LEFT_X, 0.0, BACK_Z), (RIGHT_X, 1.05, BACK_Z + 0.04), "wainscot")
        add_box(self.body, (LEFT_X, 1.02, BACK_Z), (RIGHT_X, 1.11, BACK_Z + 0.10), "rail")
        add_box(self.body, (LEFT_X, 0.98, BACK_Z), (RIGHT_X, 1.02, BACK_Z + 0.065), "skirting")
        add_box(self.body, (LEFT_X, 0.0, BACK_Z), (RIGHT_X, 0.14, BACK_Z + 0.075), "skirting")
        for wx0, wx1 in ((-2.78, -2.02), (-1.92, -1.14), (2.16, 3.16), (3.44, 4.92)):
            add_box(self.body, (wx0, 0.22, BACK_Z + 0.04), (wx1, 0.90, BACK_Z + 0.065), "wood-dark")
            add_box(self.body, (wx0 + 0.045, 0.265, BACK_Z + 0.060), (wx1 - 0.045, 0.855, BACK_Z + 0.085), "wood-mid")

        # Dress left & right side walls + front wall behind cam_main so reverse/closeups feel rich!
        dress_parts = {
            "wainscot": "wainscot",
            "rail": "rail",
            "skirting": "skirting",
            "frame": "wood-dark",
            "picture": "cream",
            "poster": "cream",
            "poster-mark": "poster-red",
        }
        self.room.dress(self.body, LEFT_X, BACK_Z, 1.0, dress_parts, rail=1.05, skirting=0.14, pictures=(1.8, 4.2), poster=6.5)
        self.room.dress(self.body, RIGHT_X, BACK_Z, -1.0, dress_parts, rail=1.05, skirting=0.14, pictures=(1.8, 4.2), poster=6.5)

        # Front wall wainscot & "FREE RANGE, FAIR PRICES" poster on front wall for reverse shot
        fz = self.room.front
        add_box(self.body, (LEFT_X, 0.0, fz - 0.04), (RIGHT_X, 1.05, fz), "wainscot")
        add_box(self.body, (LEFT_X, 1.02, fz - 0.10), (RIGHT_X, 1.11, fz), "rail")
        add_box(self.body, (-1.2, 1.45, fz - 0.06), (1.2, 2.45, fz - 0.01), "coop-green")
        add_box(self.body, (-1.12, 1.53, fz - 0.075), (1.12, 2.37, fz - 0.05), "cream")
        self.room.sign("front-poster-1", "FREE RANGE", "coop-green", 0.22, (0.0, 2.08, fz - 0.085), turn=(0, 180, 0))
        self.room.sign("front-poster-2", "FAIR PRICES", "poster-red", 0.22, (0.0, 1.76, fz - 0.085), turn=(0, 180, 0))

        # Checkerboard supermarket tiles with subtle grout lines across floor
        for ix in range(-11, 14):
            for iz in range(-4, 0):
                tx0, tx1 = ix * 0.95, ix * 0.95 + 0.935
                tz0, tz1 = iz * 0.95 - 0.20, iz * 0.95 + 0.735
                if (ix + iz) % 2 == 0:
                    add_box(self.body, (tx0, 0.001, tz0), (tx1, 0.004, tz1), "tile-b")
                add_box(self.body, (tx1, 0.001, tz0), (tx1 + 0.015, 0.0045, tz1 + 0.015), "tile-grout")
                add_box(self.body, (tx0, 0.001, tz1), (tx1 + 0.015, 0.0045, tz1 + 0.015), "tile-grout")

        # Deep exposed timber ceiling beams & flared green-enamel pendant shop lamps with brass galleries
        for bx in (-4.0, -1.35, 1.35, 4.0):
            add_box(self.body, (bx - 0.10, CEIL_Y - 0.22, BACK_Z), (bx + 0.10, CEIL_Y, fz), "beam")
        for lx, lz in ((-2.75, -2.0), (2.75, -2.0)):
            add_cyl_y(self.body, lx, 2.90, CEIL_Y, lz, 0.014, "cord", sides=6)
            add_lathe(self.body, lx, lz, [(2.86, 0.055), (2.94, 0.040)], "brass", sides=12)
            add_lathe(self.body, lx, lz, [(2.71, 0.27), (2.77, 0.24), (2.86, 0.06)], "lamp-shade", sides=14)
            add_ellipsoid(self.body, (lx, 2.69, lz), (0.082, 0.072, 0.082), "bulb", segs=10, rings=5)

    def exit_door(self) -> None:
        """Left-wall High Street exit door (`hit_door`) with warm dusk glass & EXIT sign."""
        door = self.room.body()
        x0, x1 = -4.15, -3.10
        z = BACK_Z + 0.02
        add_box(door, (x0 - 0.10, 0.0, z), (x1 + 0.10, 2.40, z + 0.11), "door-frame")
        add_box(door, (x0 - 0.13, 2.38, z), (x1 + 0.13, 2.46, z + 0.15), "wood-dark")
        add_box(door, (x0, 0.02, z + 0.02), (x1, 2.28, z + 0.12), "coop-green")
        add_box(door, (x0 + 0.14, 1.16, z + 0.11), (x1 - 0.14, 2.12, z + 0.14), "window-glow")
        add_box(door, (0.5 * (x0 + x1) - 0.025, 1.16, z + 0.13), (0.5 * (x0 + x1) + 0.025, 2.12, z + 0.155), "coop-green")
        add_box(door, (x0 + 0.14, 1.62, z + 0.13), (x1 - 0.14, 1.66, z + 0.155), "coop-green")
        add_box(door, (x0 + 0.14, 0.18, z + 0.11), (x1 - 0.14, 0.96, z + 0.145), "cream")
        add_box(door, (x0 + 0.20, 0.24, z + 0.135), (x1 - 0.20, 0.90, z + 0.16), "coop-teal")
        # Brass push bar, kickplate & coir doormat
        add_box(door, (x0 + 0.16, 1.02, z + 0.12), (x1 - 0.16, 1.075, z + 0.18), "brass")
        add_box(door, (x0 + 0.04, 0.02, z + 0.115), (x1 - 0.04, 0.14, z + 0.14), "brass")
        add_box(door, (x0 - 0.05, 0.0, z + 0.14), (x1 + 0.05, 0.022, z + 0.74), "mat")
        # Illuminated HIGH STREET sign above door
        add_box(door, (x0 + 0.16, 2.48, z + 0.02), (x1 - 0.16, 2.75, z + 0.12), "coop-green")
        add_box(door, (x0 + 0.14, 2.73, z + 0.02), (x1 - 0.14, 2.77, z + 0.14), "sign-gold")
        sign = self.room.sign("exit-sign", "HIGH STREET", "sign-gold", 0.13, (0.5 * (x0 + x1), 2.61, z + 0.13))
        leaf = door.finish("door")
        self.room.hotspot("door", leaf, sign, strict=False)
        self.room.leaf(leaf, ["coop-green"], top=2.28)

    def overhead_banner(self) -> None:
        """Hand-painted Co-op banner (`hit_banner`): 'OWNED BY OUR MEMBERS. LAID BY OUR STAFF.'"""
        ban = self.room.body()
        z = BACK_Z + 0.14
        add_box(ban, (-2.68, 2.60, z - 0.06), (2.68, 3.32, z + 0.04), "coop-green")
        add_box(ban, (-2.74, 2.56, z - 0.03), (2.74, 2.63, z + 0.08), "sign-gold")
        add_box(ban, (-2.74, 3.30, z - 0.03), (2.74, 3.37, z + 0.08), "sign-gold")
        for sx in (-2.66, 2.66):
            add_box(ban, (sx - 0.04, 2.58, z - 0.03), (sx + 0.04, 3.34, z + 0.07), "wood-dark")
        s1 = self.room.sign("banner-title", "THE CO-OP", "sign-gold", 0.30, (0.0, 3.07, z + 0.055), spacing=1.2)
        s2 = self.room.sign(
            "banner-tagline",
            "OWNED BY OUR MEMBERS. LAID BY OUR STAFF.",
            "cream",
            0.145,
            (0.0, 2.77, z + 0.055),
            spacing=1.05,
        )
        self.room.hotspot("banner", ban.finish("banner"), s1, s2, strict=False)

    def checkout_till(self) -> None:
        """Waist-height checkout counter by the door (`hit_till`, ~0.85 m tall) with fielded
        panels, brass kickplate, conveyor belt & vintage till."""
        till = self.room.body()
        x0, x1 = -2.65, -1.15
        z_back, z_front = -2.10, -1.48
        y_top = 0.85
        # Carcass, brass kickplate, twin fielded cream panels & overhanging bullnose counter top
        add_box(till, (x0, 0.0, z_back), (x1, y_top - 0.06, z_front), "coop-green")
        add_box(till, (x0 - 0.01, 0.0, z_front - 0.01), (x1 + 0.01, 0.09, z_front + 0.02), "brass")
        for px0, px1 in ((x0 + 0.08, x0 + 0.70), (x0 + 0.80, x1 - 0.08)):
            add_box(till, (px0, 0.14, z_front - 0.01), (px1, y_top - 0.15, z_front + 0.022), "wood-dark")
            add_box(till, (px0 + 0.04, 0.18, z_front + 0.018), (px1 - 0.04, y_top - 0.19, z_front + 0.036), "cream")
        add_box(till, (x0 - 0.05, y_top - 0.06, z_back - 0.04), (x1 + 0.05, y_top, z_front + 0.06), "counter-top")
        # Dark rubber checkout conveyor belt + wooden next-customer divider
        add_box(till, (x0 + 0.10, y_top, z_back + 0.12), (x0 + 0.92, y_top + 0.025, z_front - 0.12), "belt")
        add_box(till, (x0 + 0.58, y_top + 0.025, z_back + 0.18), (x0 + 0.64, y_top + 0.055, z_front - 0.18), "sign-gold")
        # Vintage supermarket till on the right side of the checkout
        tx, tz = x1 - 0.28, 0.5 * (z_back + z_front)
        add_box(till, (tx - 0.19, y_top, tz - 0.16), (tx + 0.19, y_top + 0.11, tz + 0.16), "till")
        add_box(till, (tx - 0.16, y_top + 0.11, tz - 0.14), (tx + 0.16, y_top + 0.25, tz + 0.08), "till-dark")
        add_box(till, (tx - 0.12, y_top + 0.25, tz - 0.12), (tx + 0.12, y_top + 0.36, tz - 0.04), "till")
        add_box(till, (tx - 0.09, y_top + 0.27, tz - 0.045), (tx + 0.09, y_top + 0.34, tz - 0.03), "coop-teal")
        # Sculpted tin of cat food & curved milk bottle waiting on the conveyor!
        add_lathe(till, x0 + 0.20, tz, [(y_top + 0.025, 0.044), (y_top + 0.115, 0.044)], "cat-food", sides=10)
        add_lathe(till, x0 + 0.20, tz, [(y_top + 0.05, 0.046), (y_top + 0.09, 0.046)], "cream", sides=10)
        add_lathe(till, x0 + 0.78, tz, [(y_top + 0.025, 0.042), (y_top + 0.13, 0.042), (y_top + 0.175, 0.024), (y_top + 0.22, 0.019)], "milk", sides=12)
        add_lathe(till, x0 + 0.78, tz, [(y_top + 0.215, 0.022), (y_top + 0.24, 0.022)], "milk-cap", sides=10)
        # Prop place on the checkout belt (`place_till`, #584).
        self.room.place_node("till", (x0 + 0.43, y_top + 0.025, tz), facing=0)
        self.room.hotspot("till", till.finish("till"), strict=False)

        # Basket-stack plinth right beside the High Street entrance door (`place_basket-stack`, #584)
        # on the left of the doorway so it is fully visible from cam_main and clear of the door leaf,
        # plus a tall Co-op cashier's stool behind the till (`seat_till-stool`).
        bx, bz = -4.58, -3.65
        add_box(self.body, (bx - 0.22, 0.0, bz - 0.16), (bx + 0.22, 0.045, bz + 0.16), "wood-dark")
        add_box(self.body, (bx - 0.23, 0.040, bz - 0.17), (bx + 0.23, 0.055, bz + 0.17), "brass")
        self.room.place_node("basket-stack", (bx, 0.055, bz), facing=0)

        sx, sz, seat_y = -1.85, -2.42, 0.62
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            add_cyl_y(self.body, sx + 0.12 * math.cos(a), 0.0, seat_y - 0.03, sz + 0.12 * math.sin(a), 0.016, "wood-mid", sides=6)
        add_lathe(self.body, sx, sz, [(0.22, 0.125), (0.245, 0.125)], "brass", sides=12)
        add_lathe(self.body, sx, sz, [(seat_y - 0.04, 0.145), (seat_y - 0.01, 0.155)], "wood-dark", sides=12)
        add_lathe(self.body, sx, sz, [(seat_y - 0.01, 0.155), (seat_y + 0.03, 0.148), (seat_y + 0.04, 0.0)], "coop-green", sides=12)
        self.room.seat("till-stool", (sx, seat_y + 0.03, sz + 0.14), facing=0, kind="stool")

    def nesting_shelves_and_straw(self) -> None:
        """Two aisles of heritage nesting-box shelving (`hit_shelves`) with projecting crown
        cornices, price-tag tickets, and smooth lathed groceries (milk bottles, olive-oil bottles,
        jam jars with brass lids, striped cereal boxes, bread loaves & straw egg trays)."""
        sh = self.room.body()
        z_back = BACK_Z + 0.06
        z_front = BACK_Z + 0.72

        for unit_i, (x0, x1) in enumerate(((-0.85, 0.45), (0.65, 1.95))):
            # Recessed dark shadow backing + sturdy timber uprights with plinth feet
            add_box(sh, (x0 + 0.03, 0.08, z_back), (x1 - 0.03, 2.26, z_back + 0.06), "wood-dark")
            for sx in (x0, 0.5 * (x0 + x1), x1):
                add_box(sh, (sx - 0.038, 0.0, z_back), (sx + 0.038, 2.26, z_front), "wood-mid")
                add_box(sh, (sx - 0.046, 0.0, z_back), (sx + 0.046, 0.10, z_front + 0.03), "wood-dark")
            # Projecting stepped heritage canopy cornice (throws bold diagonal shadow!) + Sign-gold inlay
            add_box(sh, (x0 - 0.06, 2.25, z_back), (x1 + 0.06, 2.33, z_front + 0.12), "coop-green")
            add_box(sh, (x0 - 0.09, 2.33, z_back), (x1 + 0.09, 2.42, z_front + 0.18), "coop-green")
            add_box(sh, (x0 - 0.07, 2.30, z_front + 0.10), (x1 + 0.07, 2.34, z_front + 0.145), "sign-gold")

            shelf_ys = (0.28, 0.78, 1.28, 1.78)
            for sy in shelf_ys:
                add_box(sh, (x0, sy - 0.042, z_back), (x1, sy, z_front + 0.02), "wood-mid")
                add_box(sh, (x0 - 0.01, sy - 0.052, z_front - 0.01), (x1 + 0.01, sy + 0.022, z_front + 0.045), "wood-light")
                # Red-and-cream supermarket price-tag tickets along every shelf lip!
                for tx in (x0 + 0.22, x0 + 0.50, x0 + 0.84, x0 + 1.10):
                    add_box(sh, (tx - 0.042, sy - 0.042, z_front + 0.043), (tx + 0.042, sy + 0.008, z_front + 0.054), "cream")
                    add_box(sh, (tx - 0.028, sy - 0.026, z_front + 0.053), (tx + 0.028, sy - 0.008, z_front + 0.059), "poster-red")

            if unit_i == 0:
                # Top shelf: striped cereal boxes with cream label badges
                for k, (col, stripe, h) in enumerate((
                    ("cereal-amber", "poster-red", 0.33), ("tin-red", "cream", 0.30),
                    ("tin-teal", "sign-gold", 0.32), ("tin-violet", "cream", 0.29), ("tin-gold", "poster-red", 0.31),
                )):
                    cx = x0 + 0.14 + k * 0.24
                    add_box(sh, (cx - 0.075, 1.78, z_back + 0.22), (cx + 0.075, 1.78 + h, z_front - 0.12), col)
                    add_box(sh, (cx - 0.078, 1.78 + h * 0.52, z_back + 0.215), (cx + 0.078, 1.78 + h * 0.72, z_front - 0.112), stripe)
                    add_box(sh, (cx - 0.045, 1.78 + h * 0.18, z_front - 0.122), (cx + 0.045, 1.78 + h * 0.40, z_front - 0.108), "cream")
                # 3rd shelf: smooth lathed jam jars & cat-food tins with cream labels & brass lids
                for k, col in enumerate(("tin-red", "tin-violet", "cat-food", "cat-food", "tin-gold", "tin-teal")):
                    cx = x0 + 0.12 + k * 0.20
                    cz = z_front - 0.24
                    add_lathe(sh, cx, cz, [(1.28, 0.052), (1.42, 0.055), (1.46, 0.040), (1.49, 0.038)], col, sides=12)
                    add_lathe(sh, cx, cz, [(1.32, 0.057), (1.39, 0.057)], "cream", sides=12)
                    add_lathe(sh, cx, cz, [(1.485, 0.044), (1.515, 0.044)], "brass", sides=12)
                # 2nd shelf: smooth lathed milk bottles & green washing-up liquid / olive-oil bottles!
                for k in range(3):
                    cx, cz = x0 + 0.16 + k * 0.18, z_front - 0.24
                    add_lathe(sh, cx, cz, [(0.78, 0.044), (0.93, 0.044), (0.99, 0.026), (1.06, 0.020)], "milk", sides=12)
                    add_lathe(sh, cx, cz, [(0.83, 0.046), (0.89, 0.046)], "poster-red", sides=12)
                    add_lathe(sh, cx, cz, [(1.055, 0.024), (1.085, 0.024)], "milk-cap", sides=10)
                for k in range(3):
                    cx, cz = x0 + 0.78 + k * 0.17, z_front - 0.24
                    add_lathe(sh, cx, cz, [(0.78, 0.044), (0.95, 0.044), (1.01, 0.022), (1.10, 0.017)], "soap-green", sides=12)
                    add_lathe(sh, cx, cz, [(0.84, 0.046), (0.91, 0.046)], "sign-gold", sides=12)
                    add_lathe(sh, cx, cz, [(1.095, 0.021), (1.125, 0.021)], "brass", sides=10)
                # Bottom nesting-box shelf: wooden tray + straw bedding & plump smooth eggs!
                add_box(sh, (x0 + 0.06, 0.28, z_back + 0.10), (x1 - 0.06, 0.36, z_front - 0.04), "straw")
                for ex in (x0 + 0.22, x0 + 0.36, x0 + 0.50, x0 + 0.80, x0 + 0.94, x0 + 1.08):
                    add_lathe(sh, ex, z_front - 0.24, [(0.35, 0.020), (0.38, 0.045), (0.43, 0.042), (0.47, 0.022), (0.485, 0.004)], "egg", sides=12)
            else:
                # Unit 2 top shelf: domed artisan bread loaves with rich crust tops
                for k in range(4):
                    cx, cz = x0 + 0.18 + k * 0.29, z_front - 0.24
                    add_lathe(sh, cx, cz, [(1.78, 0.085), (1.84, 0.105), (1.92, 0.095), (1.97, 0.055), (1.99, 0.01)], "bread", sides=12)
                    add_lathe(sh, cx, cz, [(1.94, 0.072), (1.975, 0.045), (1.995, 0.01)], "bread-crust", sides=10)
                # 3rd shelf: lathed tins & jars with cream labels & brass lids
                for k, col in enumerate(("tin-teal", "tin-gold", "tin-violet", "tin-red", "cat-food", "tin-teal")):
                    cx, cz = x0 + 0.12 + k * 0.20, z_front - 0.24
                    add_lathe(sh, cx, cz, [(1.28, 0.052), (1.44, 0.054), (1.47, 0.042)], col, sides=12)
                    add_lathe(sh, cx, cz, [(1.33, 0.056), (1.40, 0.056)], "cream", sides=12)
                    add_lathe(sh, cx, cz, [(1.465, 0.045), (1.495, 0.045)], "brass", sides=10)
                # 2nd shelf: striped cat-food & cereal boxes
                for k, (col, stripe) in enumerate((("cat-food", "sign-gold"), ("cat-food", "cream"), ("cereal-amber", "poster-red"), ("soap-green", "cream"), ("milk", "milk-cap"))):
                    cx = x0 + 0.16 + k * 0.23
                    add_box(sh, (cx - 0.07, 0.78, z_front - 0.30), (cx + 0.07, 1.08, z_front - 0.14), col)
                    add_box(sh, (cx - 0.073, 0.92, z_front - 0.304), (cx + 0.073, 0.99, z_front - 0.136), stripe)
                # Bottom nesting shelf: straw & sculpted smooth eggs
                add_box(sh, (x0 + 0.06, 0.28, z_back + 0.10), (x1 - 0.06, 0.36, z_front - 0.04), "straw")
                for ex in (x0 + 0.22, x0 + 0.38, x0 + 0.84, x0 + 1.02):
                    add_lathe(sh, ex, z_front - 0.22, [(0.35, 0.020), (0.38, 0.045), (0.43, 0.042), (0.47, 0.022), (0.485, 0.004)], "egg", sides=12)

        # Scattered golden straw wisps on the floor right in front of the egg shelves!
        straw_bits = [
            (-0.62, -3.28, 0.26, 0.03), (-0.20, -3.15, 0.22, 0.025), (0.18, -3.35, 0.28, 0.03),
            (0.85, -3.22, 0.24, 0.028), (1.28, -3.10, 0.22, 0.025), (1.62, -3.32, 0.25, 0.03),
            (-0.40, -3.02, 0.18, 0.024), (1.05, -2.98, 0.20, 0.025),
        ]
        for idx, (sx, sz, sw, sd) in enumerate(straw_bits):
            add_box(sh, (sx - sw * 0.5, 0.004, sz - sd * 0.5), (sx + sw * 0.5, 0.018, sz + sd * 0.5), "straw" if idx % 2 == 0 else "straw-dark")

        # "FREE RANGE, FAIR PRICES" framed poster with bevelled trim between door and shelving
        add_box(sh, (-2.88, 1.48, BACK_Z + 0.02), (-1.92, 2.32, BACK_Z + 0.09), "wood-dark")
        add_box(sh, (-2.82, 1.54, BACK_Z + 0.07), (-1.98, 2.26, BACK_Z + 0.105), "cream")
        add_box(sh, (-2.76, 1.60, BACK_Z + 0.10), (-2.04, 1.63, BACK_Z + 0.112), "sign-gold")
        p1 = self.room.sign("poster-fr-1", "FREE RANGE,", "coop-green", 0.115, (-2.40, 2.04, BACK_Z + 0.115))
        p2 = self.room.sign("poster-fr-2", "FAIR PRICES", "poster-red", 0.115, (-2.40, 1.80, BACK_Z + 0.115))

        self.room.hotspot("shelves", sh.finish("shelves"), p1, p2, strict=False)

    def empty_produce_aisle(self) -> None:
        """Pointedly EMPTY fresh-produce display (`hit_produce`) with fielded wood base, empty
        slatted crates and crisp sign: 'FRESH PRODUCE: PLEASE ASK THE PRODUCE.'"""
        prod = self.room.body()
        x0, x1 = 2.15, 3.15
        z_back = BACK_Z + 0.08
        z_front = BACK_Z + 0.78
        # Panelled produce stand with overhang ledge — COMPLETELY EMPTY!
        add_box(prod, (x0, 0.0, z_back), (x1, 0.90, z_front), "wood-mid")
        add_box(prod, (x0 + 0.08, 0.14, z_front - 0.01), (x1 - 0.08, 0.78, z_front + 0.022), "wood-dark")
        add_box(prod, (x0 + 0.13, 0.19, z_front + 0.018), (x1 - 0.13, 0.73, z_front + 0.036), "wood-light")
        add_box(prod, (x0 - 0.04, 0.88, z_back), (x1 + 0.04, 0.96, z_front + 0.05), "wood-dark")
        # Three empty slatted wooden produce crates sitting sadly empty on top
        for cx in (x0 + 0.19, x0 + 0.50, x0 + 0.81):
            add_box(prod, (cx - 0.13, 0.95, z_back + 0.14), (cx + 0.13, 0.98, z_front - 0.10), "wood-light")
            for ox in (-0.12, 0.12):
                add_box(prod, (cx + ox - 0.012, 0.98, z_back + 0.14), (cx + ox + 0.012, 1.13, z_front - 0.10), "wood-light")
            for sy_s in (0.99, 1.07):
                add_box(prod, (cx - 0.13, sy_s, z_front - 0.12), (cx + 0.13, sy_s + 0.045, z_front - 0.095), "wood-light")
        # Overhead signboard on twin wooden posts reading "FRESH PRODUCE: PLEASE ASK THE PRODUCE"
        for px in (x0 + 0.10, x1 - 0.10):
            add_box(prod, (px - 0.028, 0.92, z_back + 0.06), (px + 0.028, 1.98, z_back + 0.13), "wood-dark")
        add_box(prod, (x0 - 0.07, 1.48, z_back + 0.08), (x1 + 0.07, 1.98, z_back + 0.17), "coop-green")
        add_box(prod, (x0 - 0.09, 1.96, z_back + 0.08), (x1 + 0.09, 2.01, z_back + 0.20), "sign-gold")
        s1 = self.room.sign("produce-1", "FRESH PRODUCE:", "sign-gold", 0.11, (0.5 * (x0 + x1), 1.82, z_back + 0.185))
        s2 = self.room.sign("produce-2", "PLEASE ASK THE PRODUCE", "cream", 0.085, (0.5 * (x0 + x1), 1.62, z_back + 0.185))
        self.room.hotspot("produce", prod.finish("produce"), s1, s2, strict=False)

    def bakery_and_managers_window(self) -> None:
        """Bakery counter (`hit_bakery`) with fielded panels, brass showcase & sculpted artisan
        loaves/pastries, plus Henny Lennox's raised manager's office window with mullions & blinds."""
        bak = self.room.body()
        # Bakery counter (waist height ~0.88 m) with fielded panels, brass kickplate & showcase
        x0, x1 = 3.30, 4.75
        z_back, z_front = -2.25, -1.60
        y_top = 0.88
        add_box(bak, (x0, 0.0, z_back), (x1, y_top - 0.05, z_front), "wood-mid")
        add_box(bak, (x0 - 0.01, 0.0, z_front - 0.01), (x1 + 0.01, 0.09, z_front + 0.02), "brass")
        for px0, px1 in ((x0 + 0.08, x0 + 0.68), (x0 + 0.78, x1 - 0.08)):
            add_box(bak, (px0, 0.14, z_front - 0.01), (px1, y_top - 0.15, z_front + 0.022), "wood-dark")
            add_box(bak, (px0 + 0.04, 0.18, z_front + 0.018), (px1 - 0.04, y_top - 0.19, z_front + 0.036), "wood-light")
        add_box(bak, (x0 - 0.05, y_top - 0.05, z_back - 0.04), (x1 + 0.05, y_top, z_front + 0.06), "counter-top")
        # Brass-framed pastry showcase with side brass posts
        add_box(bak, (x0 + 0.06, y_top, z_front - 0.04), (x1 - 0.06, y_top + 0.34, z_front), "glass")
        add_box(bak, (x0 + 0.05, y_top + 0.33, z_back + 0.10), (x1 - 0.05, y_top + 0.37, z_front + 0.02), "brass")
        for sx in (x0 + 0.06, x1 - 0.06):
            add_box(bak, (sx - 0.018, y_top, z_front - 0.04), (sx + 0.018, y_top + 0.35, z_front + 0.01), "brass")
        # Golden baked sourdough boules & cream-iced buns inside bakery display
        for bx in (x0 + 0.28, x0 + 0.62, x0 + 0.96, x0 + 1.24):
            cz = 0.5 * (z_back + z_front)
            add_lathe(bak, bx, cz, [(y_top, 0.105), (y_top + 0.06, 0.125), (y_top + 0.13, 0.105), (y_top + 0.175, 0.05), (y_top + 0.19, 0.01)], "bread", sides=12)
            add_lathe(bak, bx, cz, [(y_top + 0.15, 0.075), (y_top + 0.18, 0.04), (y_top + 0.195, 0.01)], "bread-crust", sides=10)
            # Small iced pastry bun perched in front of each loaf
            add_lathe(bak, bx, cz + 0.18, [(y_top, 0.055), (y_top + 0.05, 0.060), (y_top + 0.08, 0.03)], "bread", sides=10)
            add_lathe(bak, bx, cz + 0.18, [(y_top + 0.065, 0.048), (y_top + 0.085, 0.025)], "cream", sides=10)
        sign_b = self.room.sign("bakery-sign", "BAKERY", "sign-gold", 0.14, (0.5 * (x0 + x1), 0.52, z_front + 0.045))
        self.room.hotspot("bakery", bak.finish("bakery"), sign_b, strict=False)

        # Manager's raised office window & 3 wooden steps up on the back-right wall (into main body)
        mx0, mx1 = 3.40, 4.95
        mz = BACK_Z + 0.05
        for step_i in range(3):
            sy = (step_i + 1) * 0.18
            sz = mz + 0.95 - step_i * 0.28
            add_box(self.body, (mx0, 0.0, mz), (mx1, sy, sz), "wood-mid")
            add_box(self.body, (mx0 - 0.02, sy - 0.03, sz - 0.02), (mx1 + 0.02, sy, sz + 0.03), "wood-light")
        # Framed lit manager's office window with projecting sill, mullions & Venetian blind slats!
        add_box(self.body, (mx0 + 0.08, 1.36, mz), (mx1 - 0.08, 2.50, mz + 0.12), "door-frame")
        add_box(self.body, (mx0 + 0.04, 1.32, mz), (mx1 - 0.04, 1.40, mz + 0.20), "wood-light")
        add_box(self.body, (mx0 + 0.18, 1.46, mz + 0.09), (mx1 - 0.18, 2.40, mz + 0.13), "window-glow")
        add_box(self.body, (0.5 * (mx0 + mx1) - 0.03, 1.46, mz + 0.11), (0.5 * (mx0 + mx1) + 0.03, 2.40, mz + 0.15), "door-frame")
        # Venetian blind slats along the top third of the Manager's window
        for k in range(4):
            by = 2.34 - k * 0.075
            add_box(self.body, (mx0 + 0.18, by - 0.022, mz + 0.12), (mx1 - 0.18, by + 0.012, mz + 0.155), "wood-light")
        add_box(self.body, (mx0 + 0.10, 2.52, mz + 0.04), (mx1 - 0.10, 2.75, mz + 0.12), "coop-green")
        add_box(self.body, (mx0 + 0.08, 2.73, mz + 0.04), (mx1 - 0.08, 2.77, mz + 0.14), "sign-gold")
        self.room.sign("manager-sign", "MANAGER", "sign-gold", 0.12, (0.5 * (mx0 + mx1), 2.63, mz + 0.13))


    def longer_aisles(self) -> None:
        """The shop runs on past both ends of the first view, so the camera follows the player
        along it: on the right, the dairy chillers (`hit_chillers`) and a long aisle of tins,
        jars and cat food (`hit_aisle`); on the left, by the door, a trolley bay and the
        community noticeboard (`hit_noticeboard`)."""
        body = self.body
        # Pendant lamps & beams over the new bays, matching the first view's.
        fz = self.room.front
        for bx in (-6.7, -9.0, 6.7, 9.4, 11.8):
            if LEFT_X < bx < RIGHT_X:
                add_box(body, (bx - 0.10, CEIL_Y - 0.22, BACK_Z), (bx + 0.10, CEIL_Y, fz), "beam")
        for lx in (-8.0, 7.9, 12.3):
            lz = -2.0
            add_cyl_y(body, lx, 2.90, CEIL_Y, lz, 0.014, "cord", sides=6)
            add_lathe(body, lx, lz, [(2.86, 0.055), (2.94, 0.040)], "brass", sides=12)
            add_lathe(body, lx, lz, [(2.71, 0.27), (2.77, 0.24), (2.86, 0.06)], "lamp-shade", sides=14)
            add_ellipsoid(body, (lx, 2.69, lz), (0.082, 0.072, 0.082), "bulb", segs=10, rings=5)
        # Fielded wainscot panels along the new stretches of back wall.
        for wx0, wx1 in ((-9.3, -8.4), (-6.5, -5.0), (8.75, 9.0), (12.2, 12.9)):
            add_box(body, (wx0, 0.22, BACK_Z + 0.04), (wx1, 0.90, BACK_Z + 0.065), "wood-dark")
            add_box(body, (wx0 + 0.045, 0.265, BACK_Z + 0.060), (wx1 - 0.045, 0.855, BACK_Z + 0.085), "wood-mid")

        # --- Dairy chillers: three tall glass-fronted fridges, lit inside. ---
        ch = self.room.body()
        z_back, z_front = BACK_Z + 0.02, BACK_Z + 0.78
        x0, x1 = 5.35, 8.55
        add_box(ch, (x0, 0.0, z_back), (x1, 0.22, z_front), "till-dark")
        add_box(ch, (x0, 2.18, z_back), (x1, 2.45, z_front), "coop-green")
        add_box(ch, (x0 - 0.02, 2.42, z_back), (x1 + 0.02, 2.47, z_front + 0.02), "sign-gold")
        sign_d = self.room.sign("dairy-sign", "DAIRY", "sign-gold", 0.15, (0.5 * (x0 + x1), 2.315, z_front + 0.005))
        add_box(ch, (x0 + 0.04, 0.22, z_back), (x1 - 0.04, 2.18, z_back + 0.06), "window-glow")
        doors = 3
        w = (x1 - x0) / doors
        for d in range(doors):
            dx0 = x0 + d * w
            for sx in (dx0, dx0 + w):
                add_box(ch, (sx - 0.035, 0.22, z_back), (sx + 0.035, 2.18, z_front), "till")
            for sy in (0.62, 1.04, 1.46, 1.88):
                add_box(ch, (dx0 + 0.04, sy - 0.03, z_back + 0.06), (dx0 + w - 0.04, sy, z_front - 0.12), "till")
                n = 5
                for k in range(n):
                    cx = dx0 + 0.16 + (w - 0.32) * k / (n - 1)
                    cz = z_back + 0.36
                    if (d + int(sy * 10)) % 3 == 0:
                        # Cheese wedges... except the cheese is all gone: empty cartons of eggs.
                        add_box(ch, (cx - 0.07, sy, cz - 0.09), (cx + 0.07, sy + 0.08, cz + 0.09), "egg")
                    elif (k + d) % 2 == 0:
                        add_lathe(ch, cx, cz, [(sy, 0.045), (sy + 0.16, 0.045), (sy + 0.21, 0.025), (sy + 0.27, 0.02)], "milk", sides=10)
                        add_lathe(ch, cx, cz, [(sy + 0.265, 0.023), (sy + 0.29, 0.023)], "milk-cap", sides=8)
                    else:
                        add_box(ch, (cx - 0.055, sy, cz - 0.05), (cx + 0.055, sy + 0.12, cz + 0.05), "tin-gold" if k % 2 else "milk-cap")
            # Glass door with a brass handle.
            # The glass itself is left out (the game draws no glass): its frame shows where it is.
            add_box(ch, (dx0 + 0.05, 2.10, z_front - 0.03), (dx0 + w - 0.05, 2.16, z_front - 0.01), "glass")
            add_box(ch, (dx0 + 0.05, 0.24, z_front - 0.03), (dx0 + w - 0.05, 0.30, z_front - 0.01), "glass")
            add_box(ch, (dx0 + w - 0.16, 1.0, z_front - 0.02), (dx0 + w - 0.12, 1.5, z_front + 0.03), "brass")
        add_box(ch, (x0, 0.0, z_front - 0.04), (x1, 0.26, z_front), "coop-green")
        self.room.hotspot("chillers", ch.finish("chillers"), sign_d, strict=False)

        # --- The long aisle: two more nesting-box units of tins, jars and cat food. ---
        ai = self.room.body()
        z_back, z_front = BACK_Z + 0.06, BACK_Z + 0.72
        for unit_i, (x0, x1) in enumerate(((9.15, 10.55), (10.75, 12.15))):
            add_box(ai, (x0 + 0.03, 0.08, z_back), (x1 - 0.03, 2.26, z_back + 0.06), "wood-dark")
            for sx in (x0, 0.5 * (x0 + x1), x1):
                add_box(ai, (sx - 0.038, 0.0, z_back), (sx + 0.038, 2.26, z_front), "wood-mid")
                add_box(ai, (sx - 0.046, 0.0, z_back), (sx + 0.046, 0.10, z_front + 0.03), "wood-dark")
            add_box(ai, (x0 - 0.06, 2.25, z_back), (x1 + 0.06, 2.33, z_front + 0.12), "coop-green")
            add_box(ai, (x0 - 0.09, 2.33, z_back), (x1 + 0.09, 2.42, z_front + 0.18), "coop-green")
            add_box(ai, (x0 - 0.07, 2.30, z_front + 0.10), (x1 + 0.07, 2.34, z_front + 0.145), "sign-gold")
            for row, sy in enumerate((0.28, 0.78, 1.28, 1.78)):
                add_box(ai, (x0, sy - 0.042, z_back), (x1, sy, z_front + 0.02), "wood-mid")
                add_box(ai, (x0 - 0.01, sy - 0.052, z_front - 0.01), (x1 + 0.01, sy + 0.022, z_front + 0.045), "wood-light")
                for tx in (x0 + 0.30, x0 + 0.98):
                    add_box(ai, (tx - 0.042, sy - 0.042, z_front + 0.043), (tx + 0.042, sy + 0.008, z_front + 0.054), "cream")
                    add_box(ai, (tx - 0.028, sy - 0.026, z_front + 0.053), (tx + 0.028, sy - 0.008, z_front + 0.059), "poster-red")
                cz = z_front - 0.24
                if unit_i == 1 and row == 0:
                    # Cat food, stacked high: a cat's dream aisle.
                    for k in range(6):
                        cx = x0 + 0.14 + k * 0.225
                        for level in range(3):
                            y = sy + level * 0.10
                            add_lathe(ai, cx, cz, [(y, 0.06), (y + 0.095, 0.06)], "cat-food", sides=10)
                            add_lathe(ai, cx, cz, [(y + 0.025, 0.062), (y + 0.07, 0.062)], "cream", sides=10)
                elif (row + unit_i) % 2 == 0:
                    cols = ("tin-red", "tin-teal", "tin-gold", "tin-violet", "cat-food", "tin-teal")
                    for k, col in enumerate(cols):
                        cx = x0 + 0.12 + k * 0.23
                        add_lathe(ai, cx, cz, [(sy, 0.052), (sy + 0.15, 0.054), (sy + 0.18, 0.042)], col, sides=10)
                        add_lathe(ai, cx, cz, [(sy + 0.04, 0.056), (sy + 0.11, 0.056)], "cream", sides=10)
                else:
                    boxes = (("cereal-amber", "poster-red"), ("soap-green", "cream"), ("tin-red", "cream"), ("tin-violet", "sign-gold"), ("cereal-amber", "cream"))
                    for k, (col, stripe) in enumerate(boxes):
                        cx = x0 + 0.16 + k * 0.27
                        h = 0.30 + 0.03 * (k % 2)
                        add_box(ai, (cx - 0.08, sy, cz - 0.08), (cx + 0.08, sy + h, cz + 0.08), col)
                        add_box(ai, (cx - 0.083, sy + h * 0.5, cz - 0.083), (cx + 0.083, sy + h * 0.7, cz + 0.083), stripe)
        # Aisle sign hanging from the ceiling.
        sx = 10.65
        for px in (sx - 0.6, sx + 0.6):
            add_cyl_y(ai, px, 2.82, CEIL_Y, -2.3, 0.008, "cord", sides=5)
        add_box(ai, (sx - 0.75, 2.52, -2.33), (sx + 0.75, 2.84, -2.27), "coop-green")
        add_box(ai, (sx - 0.78, 2.50, -2.34), (sx + 0.78, 2.53, -2.26), "sign-gold")
        sign_a = self.room.sign("aisle-sign", "TINS · JARS · CAT FOOD", "cream", 0.11, (sx, 2.68, -2.265), spacing=1.1)
        self.room.hotspot("aisle", ai.finish("aisle"), sign_a, strict=False)

        # --- By the door: a trolley bay and the community noticeboard. ---
        nb = self.room.body()
        x0, x1 = -8.9, -7.1
        z = BACK_Z + 0.02
        add_box(nb, (x0 - 0.08, 1.05, z), (x1 + 0.08, 2.35, z + 0.07), "wood-dark")
        add_box(nb, (x0, 1.12, z + 0.05), (x1, 2.28, z + 0.09), "cereal-amber")
        add_box(nb, (x0 + 0.1, 2.38, z), (x1 - 0.1, 2.62, z + 0.08), "coop-green")
        sign_n = self.room.sign("notice-sign", "NOTICES", "sign-gold", 0.12, (0.5 * (x0 + x1), 2.50, z + 0.085))
        cards = (
            (-8.75, 1.78, 0.36, 0.42, "cream"), (-8.30, 1.92, 0.30, 0.28, "poster-red"),
            (-7.90, 1.70, 0.40, 0.48, "milk"), (-7.45, 1.95, 0.26, 0.24, "tin-teal"),
            (-8.55, 1.25, 0.42, 0.36, "tin-gold"), (-8.05, 1.22, 0.34, 0.40, "cream"),
            (-7.55, 1.30, 0.32, 0.30, "tin-violet"),
        )
        for cx, cy, cw, chh, col in cards:
            add_box(nb, (cx, cy, z + 0.09), (cx + cw, cy + chh, z + 0.10), col)
            add_box(nb, (cx + cw * 0.45, cy + chh - 0.05, z + 0.10), (cx + cw * 0.55, cy + chh - 0.01, z + 0.11), "poster-red")
        self.room.hotspot("noticeboard", nb.finish("noticeboard"), sign_n, strict=False)
        # Trolleys nested in a bay: wire baskets on wheels, in the shop's green.
        for k in range(3):
            tx = -6.55 + k * 0.22
            tz = BACK_Z + 0.55
            for side in (-1, 1):
                add_box(body, (tx - 0.30, 0.18, tz + side * 0.25), (tx + 0.30, 0.20, tz + side * 0.25 + 0.02), "cord")
            add_box(body, (tx - 0.32, 0.45, tz - 0.27), (tx + 0.32, 0.47, tz + 0.27), "coop-teal")
            add_box(body, (tx - 0.32, 0.86, tz - 0.27), (tx + 0.32, 0.88, tz + 0.27), "coop-teal")
            for cx in (tx - 0.31, tx + 0.31):
                for cz in (tz - 0.26, tz + 0.26):
                    add_cyl_y(body, cx, 0.06, 0.88, cz, 0.01, "coop-teal", sides=5)
                    add_ellipsoid(body, (cx, 0.05, cz), (0.035, 0.05, 0.02), "cord", segs=6, rings=3)
            add_box(body, (tx + 0.30, 0.98, tz - 0.25), (tx + 0.34, 1.02, tz + 0.25), "poster-red")
        # A gumball machine beside the trolleys.
        gx, gz = -5.55, BACK_Z + 0.45
        add_cyl_y(body, gx, 0.0, 0.75, gz, 0.05, "poster-red", sides=8)
        add_box(body, (gx - 0.14, 0.75, gz - 0.14), (gx + 0.14, 0.92, gz + 0.14), "poster-red")
        add_ellipsoid(body, (gx, 1.08, gz), (0.17, 0.17, 0.17), "glass", segs=12, rings=6)
        add_lathe(body, gx, gz, [(1.22, 0.07), (1.28, 0.03)], "poster-red", sides=10)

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
    coop.longer_aisles()
    coop.body.finish("co-op")
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
