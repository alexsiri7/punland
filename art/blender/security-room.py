"""Lionel Rent-chie's Building Security Room (`scene/security-room`), Act 3:
the dim surveillance hub hidden right behind the absurdly fortified hallway door (and
hilariously accessible through the unlocked wooden back door!).

Layout (in metres, through `cam_main`, closed 4-wall interior set with downward-facing
ceiling so close-ups show ZERO sky):
- Left (`x = -3.60`): `hit_fortress-inside` — the inside of that absurd steel fortress
  door covered in 6 heavy horizontal slide-bolts, chains, conduit pipes & alarm wiring.
- Back wall (`z ≈ -3.54`, desk front `z ≈ -2.42`, tiered monitor rack shelf at `y = 1.05, z = -2.65`):
  - `hit_mon-boiler` (`x = -1.80`): CRT monitor glowing amber showing steaming pipes /
    boiler room (`CAM 1: BOILER`).
  - `hit_mon-onion` (`x = -0.60`): CRT monitor glowing teal showing a little onion
    silhouette sobbing in front of a TV (`CAM 2: FLAT 2`).
  - `place_paws-monitor` (`x = 0.60, y = 1.05, z = -2.65`): open rack shelf slot with a
    dangling black coaxial cable & brass BNC plug right in front of it, where
    `object/cctv-monitor` (`CAM 4: FLAT 4`) stands so the player can steal it!
  - `hit_mon-badger` (`x = 1.80`): CRT monitor glowing green showing a badger rock-posing
    with air guitar (`CAM 3: FLAT 3`).
  - Framed wall poster above the rack: `ALL NIGHT LONG SECURITY`, plus a swivel chair,
    VCR switcher deck, VHS tape shelf, and Rent-chie's cocoa mug on the desk.
- Right side wall, splayed from the back corner (`(3.05, wall)` to `(4.35, -1.90)`) so it faces
  the camera: `hit_door` (`leaf_door`, `spawn_door`) — the totally plain unlocked wooden back
  door, with no sign on it, leading straight back out to `gutter-lobby`.

    blender -b --factory-startup --python art/blender/security-room.py -- \\
        --out frontend/public/models/scenes/security-room.glb \\
        [--previews docs/screenshots/blender/security-room]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, GLTF_TO_BLENDER, UP, Room

COLOURS = {
    # Dim industrial surveillance room concrete / linoleum floor & walls
    "lino": "#3B3B45",
    "lino-alt": "#43434E",
    "lino-seam": "#2A2A32",
    "wall": "#505260",
    "wall-lower": "#3E404C",
    "wall-side": "#464855",
    "wall-dado": "#2C2E38",
    "ceiling": "#3A3C48",
    "skirting": "#25262E",
    "cornice": "#23242C",
    # Steel surveillance desk, tiered rack & hardware
    "desk-steel": "#353844",
    "desk-top": "#4A4E5C",
    "desk-dark": "#23252E",
    "rack-rail": "#5A5E6D",
    "iron": "#2B2C34",
    "iron-mid": "#454654",
    "chrome": "#9896A4",
    "brass": "#C9A86A",
    "brass-bright": "#E3C58A",
    "pipe": "#7D5B4A",
    "cord": "#1E1E24",
    "wire-red": "#C8483B",
    "wire-yellow": "#D9A844",
    # Plain unlocked wooden back door (matches gutter-lobby's security-back!)
    "door-frame": "#2A1C1A",
    "wood-plain": "#8A6244",
    "wood-panel": "#755238",
    "wood-trim": "#9C7352",
    # Swivel chair, cocoa mug & room props
    "chair-vinyl": "#583A3E",
    "mug": "#C8483B",
    "cocoa": "#4A2E24",
    "steam": "#CFC9BE",
    "tape-shell": "#24252C",
    "paper": "#D9CDB4",
    "paper-cream": "#E8E4DC",
    "poster-navy": "#2E3A52",
    "poster-gold": "#E3C58A",
    "poster-red": "#C8483B",
    "ink": "#1C1A20",
    # Monitor housings & CRT screen art
    "crt-body": "#353742",
    "crt-bezel": "#484B58",
    "crt-dark": "#1E2A28",
    # Self-lit glow materials (matching look.ts GLOW_MATERIALS)
    "bulb": "#FFE3A0",             # Overhead dim caged ceiling bulb
    "lamp-amber": "#E8B566",       # Boiler monitor amber phosphor glow
    "window-glow": "#D8E8C8",      # Bright phosphor highlights / steam / TV screen
    "screen-glow": "#4B8674",      # Onion & Badger CRT green-teal phosphor glow
    "neon": "#E8423B",             # Red alarm LEDs & REC dots
    # Stylized monitor subject colours
    "boiler-rust": "#8C4C38",
    "boiler-dark": "#4A2A22",
    "onion-skin": "#D8B678",
    "onion-sprout": "#68A866",
    "tear-blue": "#8AD0E0",
    "badger-dark": "#26272E",
    "badger-vest": "#4B637E",
    "badger-white": "#E8E4DC",
    "badger-bg": "#2B4F46",
}

DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/security-room",
    "label": "PUNLAND · RENT-CHIE'S SECURITY ROOM",
    "place": {"verb": "In", "name": "the security room"},
    "start": {"x": 2.40, "z": -1.30},
    "walkable": [
        {"x": -3.80, "z": -2.30},
        {"x": 3.80, "z": -2.30},
        {"x": 3.30, "z": 0.0},
        {"x": -3.30, "z": 0.0},
    ],
    "hotspots": [
        {"id": "fortress-inside", "target": {"node": "fortress-inside"}, "walkTo": {"x": -3.20, "z": -2.10}},
        {"id": "mon-boiler", "target": {"node": "mon-boiler"}, "walkTo": {"x": -1.80, "z": -2.15}},
        {"id": "mon-onion", "target": {"node": "mon-onion"}, "walkTo": {"x": -0.60, "z": -2.15}},
        {"id": "mon-badger", "target": {"node": "mon-badger"}, "walkTo": {"x": 1.80, "z": -2.15}},
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": 3.00, "z": -2.20}},
    ],
}

LEFT_WALL = -4.35
RIGHT_WALL = 4.35
WALL_TOP = 4.10
SKIRTING_Y = 0.14
CORNICE_Y = 3.50
WALL_THICK = 0.20

# The right side wall is splayed from the back corner (SPLAY_X, back wall) out to
# (RIGHT_WALL, SPLAY_Z), so that the back door in it reads from `cam_main`.
SPLAY_X = 3.05
SPLAY_Z = -1.90
DOOR_U0, DOOR_U1 = 0.30, 1.22  # the doorway along the splay, from the back corner
DOOR_TOP = 2.22

# Exact rack shelf height & depth for the 4 CRT monitors and `place_paws-monitor`
SHELF_Y = 1.05
SHELF_Z = -2.65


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


def add_prism_xz(body: Body, pts: Sequence[tuple[float, float]], y0: float, y1: float, part: str) -> None:
    """The upright prism over the convex outline `pts` (x, z), from `y0` up to `y1`."""
    bm = body.bm
    low = [bm.verts.new(blender((x, y0, z))) for x, z in pts]
    high = [bm.verts.new(blender((x, y1, z))) for x, z in pts]
    n = len(pts)
    faces = [bm.faces.new(list(reversed(low))), bm.faces.new(high)]
    faces += [bm.faces.new((low[i], low[(i + 1) % n], high[(i + 1) % n], high[i])) for i in range(n)]
    _paint(body, faces, part)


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


def add_crt_shell(body: Body, cx: float, base_y: float, cz: float) -> tuple[float, float, float, float, float]:
    """Builds a retro boxy CRT monitor housing (~0.48 m wide × 0.42 m tall) sitting at
    `(cx, base_y, cz)` on the rack shelf, and returns `(scr_x0, scr_x1, scr_y0, scr_y1, scr_z)`."""
    w, h, d = 0.48, 0.42, 0.36
    hw, hd = w / 2.0, d / 2.0
    # Stubby rubber feet
    for fx in (cx - hw + 0.05, cx + hw - 0.05):
        for fz in (cz - hd + 0.06, cz + hd - 0.05):
            add_box(body, (fx - 0.024, base_y, fz - 0.024), (fx + 0.024, base_y + 0.020, fz + 0.024), "desk-dark")
    # Main CRT cube + rear hump
    add_box(body, (cx - hw, base_y + 0.02, cz - hd + 0.06), (cx + hw, base_y + h, cz + hd - 0.02), "crt-body")
    add_box(body, (cx - hw + 0.05, base_y + 0.06, cz - hd - 0.05), (cx + hw - 0.05, base_y + h - 0.05, cz - hd + 0.07), "crt-body")
    # Front bezel frame
    z0, z1 = cz + hd - 0.022, cz + hd
    scr_x0, scr_x1 = cx - hw + 0.036, cx + hw - 0.092
    scr_y0, scr_y1 = base_y + 0.068, base_y + h - 0.044
    add_box(body, (cx - hw - 0.004, scr_y1, z0), (cx + hw + 0.004, base_y + h + 0.004, z1), "crt-bezel")
    add_box(body, (cx - hw - 0.004, base_y + 0.018, z0), (cx + hw + 0.004, scr_y0, z1), "crt-bezel")
    add_box(body, (cx - hw - 0.004, scr_y0, z0), (scr_x0, scr_y1, z1), "crt-bezel")
    add_box(body, (scr_x1, scr_y0, z0), (cx + hw + 0.004, scr_y1, z1), "crt-bezel")
    # Right-hand rotary dials & red power dot
    dx = cx + hw - 0.046
    for dy in (base_y + 0.30, base_y + 0.22, base_y + 0.14):
        add_box(body, (dx - 0.018, dy - 0.018, z1 - 0.002), (dx + 0.018, dy + 0.018, z1 + 0.018), "chrome")
    add_box(body, (dx - 0.010, base_y + 0.085, z1 - 0.002), (dx + 0.010, base_y + 0.105, z1 + 0.010), "neon")
    return (scr_x0, scr_x1, scr_y0, scr_y1, z0 + 0.003)


class SecurityRoom:
    """Lionel Rent-chie's dim closed-set surveillance room."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m
        self.body = room.body()
        self.ceiling_obj = None
        # The splayed wall's frame: u from the back corner toward the camera, d into the room.
        self.splay_from = Vector((SPLAY_X, 0.0, self.wall))
        diff = Vector((RIGHT_WALL, 0.0, SPLAY_Z)) - self.splay_from
        self.splay_len = diff.length
        self.splay_along = diff.normalized()
        self.splay_inward = Vector((-self.splay_along.z, 0.0, self.splay_along.x))
        self.splay_yaw = math.atan2(-self.splay_along.z, self.splay_along.x)

    def splay_pt(self, u: float, y: float, d: float) -> Point:
        """The point `u` along the splayed wall from the back corner, `y` up, `d` into the room."""
        return tuple(self.splay_from + self.splay_along * u + Vector((0.0, y, 0.0)) + self.splay_inward * d)

    def add_splay_box(
        self, body: Body, u0: float, u1: float, y0: float, y1: float, d0: float, d1: float, part: str
    ) -> None:
        """A box lined up with the splayed wall."""
        outline = [self.splay_pt(u, 0.0, d) for u, d in ((u0, d0), (u1, d0), (u1, d1), (u0, d1))]
        add_prism_xz(body, [(p[0], p[2]) for p in outline], y0, y1, part)

    def right_x(self, z: float) -> float:
        """The right wall's face at depth `z`."""
        if z >= SPLAY_Z:
            return RIGHT_WALL
        return SPLAY_X + (RIGHT_WALL - SPLAY_X) * (z - self.wall) / (SPLAY_Z - self.wall)

    def build_all(self) -> None:
        self.ground()
        self.shell_and_walls()
        self.desk_rack_and_props()
        self.body.finish("security-shell")

        self.fortress_inside()
        self.monitor_boiler()
        self.monitor_onion()
        self.monitor_badger()
        self.back_door()

        # Open rack shelf slot for stealing `object/cctv-monitor` (`CAM 4: FLAT 4`)
        self.room.place_node("paws-monitor", (0.60, SHELF_Y, SHELF_Z), facing=0.0)

    # --- 1. Industrial linoleum tiled floor ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        room.floor(
            [(LEFT_WALL, wall), (SPLAY_X, wall), (RIGHT_WALL, SPLAY_Z), (RIGHT_WALL, FRONT), (LEFT_WALL, FRONT)],
            "lino",
        )
        body.plate(
            [
                (LEFT_WALL, 0.0, FRONT),
                (RIGHT_WALL, 0.0, FRONT),
                (RIGHT_WALL, 0.0, room.front + 0.1),
                (LEFT_WALL, 0.0, room.front + 0.1),
            ],
            "lino",
            UP,
        )
        # Checker-tinted scuffed industrial linoleum tiles
        tile = 0.60
        r = 0
        z = wall
        while z < room.front - 0.05:
            z1 = min(z + tile, room.front - 0.05)
            c = 0
            x = LEFT_WALL
            while x < RIGHT_WALL - 0.05:
                x1 = min(x + tile, RIGHT_WALL - 0.05)
                # Cut to the splayed wall at the tile's far and near edges.
                far = min(x1, self.right_x(z + 0.012)) - 0.012
                near = min(x1, self.right_x(z1 - 0.012)) - 0.012
                if (r + c) % 2 == 1 and far > x + 0.03:
                    body.plate(
                        [(x + 0.012, 0.0014, z + 0.012), (far, 0.0014, z + 0.012), (near, 0.0014, z1 - 0.012), (x + 0.012, 0.0014, z1 - 0.012)],
                        "lino-alt",
                        UP,
                    )
                x = x1
                c += 1
            z = z1
            r += 1

    # --- 2. Closed 4-wall shell + downward-facing ceiling ---

    def shell_and_walls(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        fz = room.front

        # Back wall + lower dark industrial dado paint
        add_box(body, (LEFT_WALL - 0.25, 0.0, wall - 0.28), (SPLAY_X, WALL_TOP + 0.2, wall), "wall")
        for seg_x0, seg_x1 in ((LEFT_WALL, -4.12), (-3.08, SPLAY_X)):
            add_box(body, (seg_x0, SKIRTING_Y, wall), (seg_x1, 1.18, wall + 0.008), "wall-lower")
            add_box(body, (seg_x0, 1.16, wall), (seg_x1, 1.23, wall + 0.032), "wall-dado")
            add_box(body, (seg_x0, 0.0, wall), (seg_x1, SKIRTING_Y, wall + 0.045), "skirting")

        # Side & front closed-set walls
        top = WALL_TOP + 0.2
        add_box(body, (LEFT_WALL - WALL_THICK, 0.0, wall - WALL_THICK), (LEFT_WALL, top, fz + WALL_THICK), "wall-side")
        add_box(body, (RIGHT_WALL, 0.0, SPLAY_Z), (RIGHT_WALL + WALL_THICK, top, fz + WALL_THICK), "wall-side")
        add_box(body, (LEFT_WALL, 0.0, fz), (RIGHT_WALL, top, fz + WALL_THICK), "wall-side")
        add_prism_xz(
            body,
            [
                (LEFT_WALL, fz),
                (LEFT_WALL, wall - WALL_THICK),
                (SPLAY_X, wall - WALL_THICK),
                (RIGHT_WALL, SPLAY_Z - WALL_THICK),
                (RIGHT_WALL, fz),
            ],
            -WALL_THICK,
            -0.002,
            "lino",
        )

        # Splayed right wall, with a real opening for the back door, and its two outer corners
        length = self.splay_len
        self.add_splay_box(body, 0.0, length, DOOR_TOP, top, -WALL_THICK, 0.0, "wall-side")
        self.add_splay_box(body, 0.0, DOOR_U0, 0.0, DOOR_TOP, -WALL_THICK, 0.0, "wall-side")
        self.add_splay_box(body, DOOR_U1, length, 0.0, DOOR_TOP, -WALL_THICK, 0.0, "wall-side")
        back_out, front_out = self.splay_pt(0.0, 0.0, -WALL_THICK), self.splay_pt(length, 0.0, -WALL_THICK)
        add_prism_xz(body, [(SPLAY_X, wall), (back_out[0], back_out[2]), (SPLAY_X, wall - WALL_THICK)], 0.0, top, "wall-side")
        add_prism_xz(
            body, [(RIGHT_WALL, SPLAY_Z), (RIGHT_WALL + WALL_THICK, SPLAY_Z), (front_out[0], front_out[2])], 0.0, top, "wall-side"
        )
        for u0, u1 in ((0.0, DOOR_U0 - 0.09), (DOOR_U1 + 0.09, length)):
            self.add_splay_box(body, u0, u1, 0.0, SKIRTING_Y, 0.0, 0.045, "skirting")
            self.add_splay_box(body, u0, u1, SKIRTING_Y, 1.18, 0.0, 0.012, "wall-lower")
            self.add_splay_box(body, u0, u1, 1.16, 1.23, 0.0, 0.030, "wall-dado")
        self.add_splay_box(body, 0.0, length, CORNICE_Y, CORNICE_Y + 0.14, 0.0, 0.12, "cornice")

        # Single-sided downward-facing ceiling plate at y = WALL_TOP (ZERO sky in close-ups!)
        cbody = room.body()
        cbody.plate(
            [
                (LEFT_WALL - 0.1, WALL_TOP, wall - 0.1),
                (SPLAY_X + 0.05, WALL_TOP, wall - 0.1),
                (RIGHT_WALL + 0.1, WALL_TOP, SPLAY_Z - 0.05),
                (RIGHT_WALL + 0.1, WALL_TOP, fz + 0.1),
                (LEFT_WALL - 0.1, WALL_TOP, fz + 0.1),
            ],
            "ceiling",
            (0, -1, 0),
        )
        self.ceiling_obj = cbody.finish("ceiling")

        # Side wall trim, conduit runs & skirting
        for wx, inward, z0 in ((LEFT_WALL, 1.0, wall), (RIGHT_WALL, -1.0, SPLAY_Z)):
            sx0, sx1 = (wx, wx + 0.045) if inward > 0 else (wx - 0.045, wx)
            add_box(body, (sx0, 0.0, z0), (sx1, SKIRTING_Y, fz), "skirting")
            dx0, dx1 = (wx, wx + 0.012) if inward > 0 else (wx - 0.012, wx)
            add_box(body, (dx0, SKIRTING_Y, z0), (dx1, 1.18, fz), "wall-lower")
            rx0, rx1 = (wx, wx + 0.030) if inward > 0 else (wx - 0.030, wx)
            add_box(body, (rx0, 1.16, z0), (rx1, 1.23, fz), "wall-dado")
            cx0, cx1 = (wx, wx + 0.12) if inward > 0 else (wx - 0.12, wx)
            add_box(body, (cx0, CORNICE_Y, z0), (cx1, CORNICE_Y + 0.14, fz), "cornice")
        add_box(body, (LEFT_WALL, CORNICE_Y, wall), (SPLAY_X, CORNICE_Y + 0.14, wall + 0.12), "cornice")

        # Front wall behind cam_main (visible in reverse.png: dark dado + VHS archive shelves)
        add_box(body, (LEFT_WALL, 0.0, fz - 0.045), (RIGHT_WALL, SKIRTING_Y, fz), "skirting")
        add_box(body, (LEFT_WALL, SKIRTING_Y, fz - 0.014), (RIGHT_WALL, 1.18, fz), "wall-lower")
        add_box(body, (LEFT_WALL, 1.16, fz - 0.032), (RIGHT_WALL, 1.23, fz), "wall-dado")
        add_box(body, (-1.40, 1.55, fz - 0.24), (1.40, 1.62, fz), "desk-steel")
        add_box(body, (-1.40, 2.05, fz - 0.24), (1.40, 2.12, fz), "desk-steel")
        for vx in range(-12, 12, 2):
            add_box(body, (vx * 0.10, 1.62, fz - 0.20), (vx * 0.10 + 0.06, 1.88, fz - 0.03), "tape-shell")
            add_box(body, (vx * 0.10 + 0.01, 1.68, fz - 0.206), (vx * 0.10 + 0.05, 1.82, fz - 0.198), "paper")

    # --- 3. Surveillance desk, tiered monitor rack, dangling coax at `place_paws-monitor`,
    #        poster `ALL NIGHT LONG SECURITY`, swivel chair, cocoa mug & overhead lamp ---

    def desk_rack_and_props(self) -> None:
        wall, body = self.wall, self.body

        # 1. Steel surveillance desk spanning x ∈ [-2.42, 2.38], z ∈ [wall + 0.05, -2.42], desktop y = 0.78
        dx0, dx1 = -2.42, 2.38
        dz0, dz1 = wall + 0.06, -2.42
        desk_y = 0.78
        # Steel desktop slab
        add_box(body, (dx0, desk_y - 0.05, dz0), (dx1, desk_y, dz1), "desk-top")
        # Side steel drawer pedestals & back modesty panel
        add_box(body, (dx0 + 0.04, 0.0, dz0 + 0.04), (dx0 + 0.56, desk_y - 0.05, dz1 - 0.04), "desk-steel")
        add_box(body, (dx1 - 0.56, 0.0, dz0 + 0.04), (dx1 - 0.04, desk_y - 0.05, dz1 - 0.04), "desk-steel")
        add_box(body, (dx0 + 0.56, 0.14, dz0 + 0.04), (dx1 - 0.56, desk_y - 0.05, dz0 + 0.10), "desk-dark")
        # Drawer fronts & chrome pulls on left & right pedestals
        for px0, px1 in ((dx0 + 0.08, dx0 + 0.52), (dx1 - 0.52, dx1 - 0.08)):
            for dy0, dy1 in ((0.08, 0.36), (0.40, 0.68)):
                add_box(body, (px0, dy0, dz1 - 0.04), (px1, dy1, dz1 - 0.015), "desk-dark")
                add_box(body, (0.5 * (px0 + px1) - 0.07, 0.5 * (dy0 + dy1) - 0.012, dz1 - 0.015), (0.5 * (px0 + px1) + 0.07, 0.5 * (dy0 + dy1) + 0.012, dz1 + 0.012), "chrome")

        # 2. TIERED MONITOR RACK SHELF at exact y = SHELF_Y (1.05 m), centred at z = SHELF_Z (-2.65 m)!
        #    Supports `hit_mon-boiler` (-1.8), `hit_mon-onion` (-0.6), `place_paws-monitor` (+0.6), `hit_mon-badger` (+1.8)
        rz0, rz1 = SHELF_Z - 0.28, SHELF_Z + 0.22  # -2.93 .. -2.43
        add_box(body, (dx0 + 0.04, SHELF_Y - 0.045, rz0), (dx1 - 0.04, SHELF_Y, rz1), "desk-steel")
        # Steel rack stanchions supporting the monitor shelf above the desk + vertical bay dividers
        for sx in (-2.34, -1.20, 0.00, 1.20, 2.34):
            add_box(body, (sx - 0.032, desk_y, rz0 + 0.02), (sx + 0.032, SHELF_Y + 0.52, rz0 + 0.08), "rack-rail")
            add_box(body, (sx - 0.025, desk_y, rz1 - 0.06), (sx + 0.025, SHELF_Y - 0.04, rz1 - 0.01), "rack-rail")
        # Upper rack crossbar frame crowning the 4 CRT bays at y = 1.56
        add_box(body, (dx0 + 0.04, SHELF_Y + 0.50, rz0), (dx1 - 0.04, SHELF_Y + 0.56, rz0 + 0.14), "desk-steel")

        # Label plates mounted along the front fascia of the rack shelf for all 4 camera bays!
        for mx, label_txt in (
            (-1.80, "CAM 1: BOILER"),
            (-0.60, "CAM 2: FLAT 2"),
            (0.60, "CAM 4: FLAT 4"),
            (1.80, "CAM 3: FLAT 3"),
        ):
            add_box(body, (mx - 0.34, SHELF_Y - 0.075, rz1 - 0.006), (mx + 0.34, SHELF_Y + 0.005, rz1 + 0.014), "desk-dark")
            add_box(body, (mx - 0.32, SHELF_Y - 0.065, rz1 + 0.010), (mx + 0.32, SHELF_Y - 0.005, rz1 + 0.018), "paper")
            self.room.sign(f"bay-{label_txt}", label_txt, "ink", 0.044, (mx, SHELF_Y - 0.035, rz1 + 0.024), spacing=1.06)

        # 3. OPEN RACK SLOT FOR `place_paws-monitor` (x = 0.60, y = 1.05, z = -2.65)
        #    Subtle recessed guide rails + dust outline on shelf + DANGLING COAXIAL CABLE right in front!
        add_box(body, (0.36, SHELF_Y, SHELF_Z - 0.18), (0.84, SHELF_Y + 0.005, SHELF_Z + 0.18), "desk-dark")
        # Dangling coaxial cable emerging from the rear rack bay, looping across the shelf edge
        # and hanging down in front of the `CAM 4: FLAT 4` slot with a shiny brass BNC connector!
        coax_pts = [
            (0.86, SHELF_Y + 0.05, rz0 + 0.06),
            (0.92, SHELF_Y + 0.02, SHELF_Z + 0.04),
            (0.90, SHELF_Y + 0.01, rz1 + 0.02),
            (0.84, SHELF_Y - 0.14, rz1 + 0.06),
            (0.76, SHELF_Y - 0.25, rz1 + 0.07),
            (0.72, SHELF_Y - 0.32, rz1 + 0.05),
        ]
        add_tube(body, coax_pts, 0.012, "cord", sides=6)
        # Shiny brass BNC plug dangling at the tip of the coax cable
        add_lathe(body, 0.72, rz1 + 0.05, [(SHELF_Y - 0.38, 0.013), (SHELF_Y - 0.32, 0.018)], "brass-bright", sides=8)

        # 4. Desk equipment beneath the rack shelf: clunky VHS recorder deck, switcher console & VHS tapes
        add_box(body, (-0.36, desk_y, dz0 + 0.18), (0.34, desk_y + 0.14, dz1 - 0.04), "desk-dark")
        add_box(body, (-0.28, desk_y + 0.06, dz1 - 0.042), (0.04, desk_y + 0.10, dz1 - 0.028), "iron-mid")  # tape slot
        add_box(body, (0.10, desk_y + 0.07, dz1 - 0.042), (0.24, desk_y + 0.11, dz1 - 0.028), "screen-glow")  # VCR time display
        add_box(body, (0.26, desk_y + 0.08, dz1 - 0.042), (0.29, desk_y + 0.105, dz1 - 0.026), "neon")        # REC LED
        # Stacked black VHS tapes on right side of desk
        for ty in (desk_y, desk_y + 0.042, desk_y + 0.084):
            add_box(body, (1.16, ty, dz1 - 0.22), (1.42, ty + 0.036, dz1 - 0.06), "tape-shell", rot_y_deg=8.0 if ty > desk_y else -4.0)
            add_box(body, (1.18, ty + 0.008, dz1 - 0.062), (1.40, ty + 0.028, dz1 - 0.054), "paper")

        # 5. RENT-CHIE'S COCOA MUG on the desk (`x = -0.86, y = 0.78, z = -2.50`) with rising pale steam!
        mx, mz = -0.86, -2.50
        add_lathe(body, mx, mz, [(desk_y, 0.050), (desk_y + 0.115, 0.054)], "mug", sides=10, cap_top=False)
        add_lathe(body, mx, mz, [(desk_y + 0.092, 0.046), (desk_y + 0.098, 0.046)], "cocoa", sides=10)
        add_tube(body, [(mx + 0.052, desk_y + 0.095, mz), (mx + 0.084, desk_y + 0.080, mz), (mx + 0.084, desk_y + 0.036, mz), (mx + 0.050, desk_y + 0.026, mz)], 0.009, "mug", sides=6)
        # Subtle stylized pale steam curl above the cocoa mug
        add_tube(body, [(mx - 0.01, desk_y + 0.12, mz), (mx + 0.015, desk_y + 0.18, mz), (mx - 0.012, desk_y + 0.24, mz)], 0.007, "steam", sides=5)

        # 6. SWIVEL CHAIR tucked slightly beside the desk knee-well (casters stay clear of walkable z >= -2.20)
        ch_x, ch_z = -0.45, -2.52
        # 5-leg caster base & central pneumatic column
        add_lathe(body, ch_x, ch_z, [(0.05, 0.032), (0.44, 0.026)], "iron", sides=8)
        for k in range(5):
            ang = 2.0 * math.pi * k / 5.0 + 0.3
            lx = ch_x + 0.26 * math.cos(ang)
            lz = ch_z + 0.26 * math.sin(ang)
            add_tube(body, [(ch_x, 0.08, ch_z), (lx, 0.05, lz)], 0.016, "iron", sides=5)
            add_lathe(body, lx, lz, [(0.0, 0.024), (0.045, 0.024)], "desk-dark", sides=6)
        # Padded vinyl seat & curved backrest turned ~28 deg toward camera
        add_box(body, (ch_x - 0.23, 0.44, ch_z - 0.22), (ch_x + 0.23, 0.52, ch_z + 0.22), "chair-vinyl", rot_y_deg=28.0)
        add_tube(body, [(ch_x, 0.46, ch_z), (ch_x - 0.12, 0.46, ch_z + 0.22), (ch_x - 0.14, 0.78, ch_z + 0.24)], 0.018, "iron", sides=6)
        add_box(
            body,
            (ch_x - 0.22, 0.66, ch_z + 0.18),
            (ch_x + 0.20, 0.94, ch_z + 0.26),
            "chair-vinyl",
            rot_y_deg=28.0,
            pivot=(ch_x, 0.80, ch_z),
        )

        # 7. FRAMED WALL POSTER ABOVE THE RACK: `ALL NIGHT LONG SECURITY` (x = 0.0, y = 2.38)
        add_box(body, (-1.15, 1.92, wall + 0.01), (1.15, 2.86, wall + 0.055), "door-frame")
        add_box(body, (-1.08, 1.99, wall + 0.048), (1.08, 2.79, wall + 0.068), "poster-navy")
        # Gold border rules & stylized all-seeing security shield badge
        add_box(body, (-1.02, 2.70, wall + 0.066), (1.02, 2.73, wall + 0.074), "poster-gold")
        add_box(body, (-1.02, 2.05, wall + 0.066), (1.02, 2.08, wall + 0.074), "poster-gold")
        # Red banner stripe behind SECURITY
        add_box(body, (-0.72, 2.13, wall + 0.066), (0.72, 2.34, wall + 0.076), "poster-red")
        self.room.sign("poster-anl-1", "ALL NIGHT LONG", "poster-gold", 0.20, (0.0, 2.52, wall + 0.082), spacing=1.10)
        self.room.sign("poster-anl-2", "SECURITY", "paper-cream", 0.145, (0.0, 2.235, wall + 0.084), spacing=1.22)

        # Wall-mounted spare VHS tape shelf to the right of the poster & cable conduits behind rack
        add_box(body, (1.42, 2.02, wall + 0.01), (2.34, 2.08, wall + 0.22), "desk-steel")
        for i in range(9):
            tx = 1.48 + i * 0.092
            add_box(body, (tx, 2.08, wall + 0.04), (tx + 0.055, 2.34, wall + 0.19), "tape-shell")
            add_box(body, (tx + 0.010, 2.13, wall + 0.188), (tx + 0.045, 2.28, wall + 0.196), "paper")
        # Conduit pipes running from monitor rack neatly up to a horizontal steel wall cable tray at y = 1.85
        add_box(body, (-2.12, 1.82, wall + 0.01), (2.12, 1.90, wall + 0.08), "desk-steel")
        for px in (-1.92, -0.72, 0.48, 1.68):
            add_tube(body, [(px, 1.54, wall + 0.05), (px, 1.85, wall + 0.05)], 0.016, "pipe", sides=6)

        # Overhead dim industrial caged ceiling lamp hanging at x = 0.0, z = -1.65
        add_tube(body, [(0.0, WALL_TOP, -1.65), (0.0, 3.12, -1.65)], 0.012, "cord", sides=6)
        add_lathe(body, 0.0, -1.65, [(2.96, 0.22), (3.12, 0.055)], "desk-steel", sides=10, cap_bottom=False)
        add_lathe(body, 0.0, -1.65, [(2.86, 0.025), (2.92, 0.068), (3.00, 0.050)], "bulb", sides=10)

    # --- 4. Left Side: Inside of the Absurd Fortress Door (`hit_fortress-inside`, x ≈ -3.60) ---

    def fortress_inside(self) -> None:
        wall = self.wall
        fd = self.room.body()
        x0, x1 = -4.10, -3.10  # centre x = -3.60 (matches x ≈ -3.6!)
        z = wall + 0.01

        # Heavy dark steel frame & reinforced inner blast door slab
        add_box(fd, (x0 - 0.14, 0.0, z - 0.02), (x0 + 0.02, 2.44, z + 0.14), "desk-dark")
        add_box(fd, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.14, 2.44, z + 0.14), "desk-dark")
        add_box(fd, (x0 - 0.16, 2.34, z - 0.02), (x1 + 0.16, 2.48, z + 0.16), "desk-dark")
        z_face = z + 0.10
        add_box(fd, (x0 + 0.01, 0.01, z), (x1 - 0.01, 2.34, z_face), "desk-steel")

        # 6 CHUNKY HEAVY HORIZONTAL SLIDE-BOLTS stacked up the inside of the fortress door!
        for by in (0.34, 0.68, 1.02, 1.36, 1.70, 2.04):
            # Steel guide brackets on door & frame receiver catch
            add_box(fd, (x0 + 0.08, by - 0.05, z_face), (x1 - 0.08, by + 0.05, z_face + 0.024), "desk-dark")
            add_box(fd, (x1 - 0.04, by - 0.045, z_face), (x1 + 0.12, by + 0.045, z_face + 0.068), "iron")
            # Thick sliding chrome bolt rod + chunky vertical grip handle knob!
            add_box(fd, (x0 + 0.12, by - 0.022, z_face + 0.024), (x1 + 0.09, by + 0.022, z_face + 0.058), "chrome")
            add_box(fd, (x0 + 0.34, by - 0.036, z_face + 0.055), (x0 + 0.42, by + 0.036, z_face + 0.112), "brass")

        # Crisscrossed interior security chains hooked across the door
        for y_a, y_b in ((2.18, 0.46), (0.48, 2.16)):
            v0, v1 = Vector((x0 - 0.06, y_a, z_face + 0.08)), Vector((x1 + 0.06, y_b, z_face + 0.08))
            for i in range(11):
                t = (i + 0.5) / 11.0
                p = v0.lerp(v1, t)
                p.y -= 0.08 * 4.0 * t * (1.0 - t)
                add_box(fd, (p.x - 0.045, p.y - 0.018, p.z - 0.018), (p.x + 0.045, p.y + 0.018, p.z + 0.018), "iron" if i % 2 == 0 else "iron-mid")

        # Messy alarm junction box & tangled red/yellow conduit wiring along the right jamb
        jx, jy = x1 + 0.28, 1.56
        add_box(fd, (jx - 0.13, jy - 0.18, wall + 0.01), (jx + 0.13, jy + 0.18, wall + 0.11), "desk-dark")
        add_box(fd, (jx - 0.08, jy + 0.08, wall + 0.105), (jx - 0.03, jy + 0.13, wall + 0.120), "neon")
        add_box(fd, (jx + 0.02, jy + 0.08, wall + 0.105), (jx + 0.07, jy + 0.13, wall + 0.120), "lamp-amber")
        add_tube(fd, [(jx, jy + 0.18, wall + 0.05), (jx, 2.55, wall + 0.05), (x0 + 0.30, 2.55, wall + 0.05), (x0 + 0.30, 2.34, wall + 0.05)], 0.014, "wire-red", sides=5)
        add_tube(fd, [(jx - 0.06, jy - 0.18, wall + 0.06), (jx - 0.06, 0.85, wall + 0.06), (x1 + 0.04, 0.85, wall + 0.06)], 0.013, "wire-yellow", sides=5)

        self.room.hotspot("fortress-inside", fd.finish("fortress-inside"), strict=False)

    # --- 5. CRT Monitor 1 (`hit_mon-boiler`, x = -1.80): Amber boiler room & steaming pipes ---

    def monitor_boiler(self) -> None:
        m = self.room.body()
        sx0, sx1, sy0, sy1, sz = add_crt_shell(m, -1.80, SHELF_Y, SHELF_Z)
        # Glowing warm amber screen backdrop
        add_box(m, (sx0, sy0, sz), (sx1, sy1, sz + 0.004), "lamp-amber")
        add_box(m, (sx0 + 0.01, sy0 + 0.01, sz + 0.003), (sx1 - 0.01, sy1 - 0.01, sz + 0.006), "boiler-dark")
        # Chunky cylindrical boiler tank silhouette + glowing firebox vent
        bx = 0.5 * (sx0 + sx1) - 0.04
        add_box(m, (bx - 0.075, sy0 + 0.03, sz + 0.005), (bx + 0.075, sy1 - 0.07, sz + 0.010), "boiler-rust")
        add_box(m, (bx - 0.042, sy0 + 0.05, sz + 0.009), (bx + 0.042, sy0 + 0.10, sz + 0.013), "lamp-amber")
        # Overhead & side steaming pipes
        add_box(m, (sx0 + 0.015, sy1 - 0.055, sz + 0.006), (sx1 - 0.015, sy1 - 0.032, sz + 0.011), "lamp-amber")
        add_box(m, (bx + 0.070, sy0 + 0.06, sz + 0.006), (bx + 0.095, sy1 - 0.035, sz + 0.011), "lamp-amber")
        # Stylized billowing white-amber steam clouds escaping the boiler valve!
        for cx, cy, r in ((bx + 0.11, sy0 + 0.15, 0.024), (bx + 0.13, sy0 + 0.20, 0.028), (bx + 0.10, sy0 + 0.24, 0.022)):
            add_box(m, (cx - r, cy - r * 0.75, sz + 0.008), (cx + r, cy + r * 0.75, sz + 0.014), "window-glow")
        # Red REC dot
        add_box(m, (sx0 + 0.018, sy1 - 0.036, sz + 0.009), (sx0 + 0.036, sy1 - 0.018, sz + 0.014), "neon")
        self.room.hotspot("mon-boiler", m.finish("mon-boiler"), strict=False)

    # --- 6. CRT Monitor 2 (`hit_mon-onion`, x = -0.60): Crying onion silhouette in front of TV ---

    def monitor_onion(self) -> None:
        m = self.room.body()
        sx0, sx1, sy0, sy1, sz = add_crt_shell(m, -0.60, SHELF_Y, SHELF_Z)
        add_box(m, (sx0, sy0, sz), (sx1, sy1, sz + 0.004), "screen-glow")
        add_box(m, (sx0 + 0.01, sy0 + 0.01, sz + 0.003), (sx1 - 0.01, sy1 - 0.01, sz + 0.006), "crt-dark")
        # Little glowing TV on the right side of the flat casting light toward the sobbing onion
        add_box(m, (sx1 - 0.105, sy0 + 0.035, sz + 0.006), (sx1 - 0.022, sy0 + 0.155, sz + 0.011), "desk-steel")
        add_box(m, (sx1 - 0.095, sy0 + 0.052, sz + 0.009), (sx1 - 0.032, sy0 + 0.140, sz + 0.014), "window-glow")
        # Cute little round onion silhouette on the left with green sprout tuft & falling blue tears!
        ox, oy = sx0 + 0.105, sy0 + 0.115
        add_box(m, (ox - 0.052, oy - 0.055, sz + 0.006), (ox + 0.052, oy + 0.048, sz + 0.012), "onion-skin")
        add_box(m, (ox - 0.034, oy + 0.046, sz + 0.006), (ox + 0.034, oy + 0.072, sz + 0.012), "onion-skin")
        # Green onion top sprouts
        add_box(m, (ox - 0.018, oy + 0.070, sz + 0.006), (ox - 0.004, oy + 0.118, sz + 0.012), "onion-sprout", rot_z_deg=14.0)
        add_box(m, (ox + 0.004, oy + 0.070, sz + 0.006), (ox + 0.018, oy + 0.118, sz + 0.012), "onion-sprout", rot_z_deg=-14.0)
        # Sad eyes & bright pale-blue streaming teardrop beads!
        add_box(m, (ox - 0.022, oy + 0.004, sz + 0.011), (ox - 0.008, oy + 0.016, sz + 0.015), "ink")
        add_box(m, (ox + 0.012, oy + 0.004, sz + 0.011), (ox + 0.026, oy + 0.016, sz + 0.015), "ink")
        for tx, ty in ((ox - 0.018, oy - 0.018), (ox - 0.024, oy - 0.042), (ox + 0.020, oy - 0.016), (ox + 0.028, oy - 0.038)):
            add_box(m, (tx - 0.008, ty - 0.010, sz + 0.011), (tx + 0.008, ty + 0.010, sz + 0.016), "tear-blue")
        # Red REC dot
        add_box(m, (sx0 + 0.018, sy1 - 0.036, sz + 0.009), (sx0 + 0.036, sy1 - 0.018, sz + 0.014), "neon")
        self.room.hotspot("mon-onion", m.finish("mon-onion"), strict=False)

    # --- 7. CRT Monitor 4 (`hit_mon-badger`, x = +1.80): Badger rock-posing with air guitar ---

    def monitor_badger(self) -> None:
        m = self.room.body()
        sx0, sx1, sy0, sy1, sz = add_crt_shell(m, 1.80, SHELF_Y, SHELF_Z)
        add_box(m, (sx0, sy0, sz), (sx1, sy1, sz + 0.004), "screen-glow")
        add_box(m, (sx0 + 0.01, sy0 + 0.01, sz + 0.003), (sx1 - 0.01, sy1 - 0.01, sz + 0.006), "badger-bg")
        # Stylized badger rock-posing with air guitar in the centre of Flat 3!
        bx = 0.5 * (sx0 + sx1)
        by = sy0 + 0.026
        # Wide rock-stance legs & denim rock-vest torso so silhouette pops clearly!
        add_box(m, (bx - 0.052, by, sz + 0.006), (bx - 0.016, by + 0.068, sz + 0.012), "badger-dark", rot_z_deg=-10.0)
        add_box(m, (bx + 0.016, by, sz + 0.006), (bx + 0.052, by + 0.068, sz + 0.012), "badger-dark", rot_z_deg=10.0)
        add_box(m, (bx - 0.044, by + 0.064, sz + 0.006), (bx + 0.044, by + 0.145, sz + 0.012), "badger-vest")
        # Air-guitar arms: left arm high fretting, right arm strumming wildly, white paws!
        add_box(m, (bx - 0.095, by + 0.115, sz + 0.007), (bx - 0.032, by + 0.142, sz + 0.013), "badger-dark", rot_z_deg=-26.0)
        add_box(m, (bx - 0.112, by + 0.130, sz + 0.008), (bx - 0.088, by + 0.152, sz + 0.014), "badger-white")
        add_box(m, (bx + 0.032, by + 0.105, sz + 0.007), (bx + 0.095, by + 0.132, sz + 0.013), "badger-dark", rot_z_deg=32.0)
        add_box(m, (bx + 0.085, by + 0.120, sz + 0.008), (bx + 0.108, by + 0.142, sz + 0.014), "badger-white")
        # Classic black-and-white striped badger head & ears!
        add_box(m, (bx - 0.038, by + 0.145, sz + 0.006), (bx + 0.038, by + 0.205, sz + 0.012), "badger-white")
        add_box(m, (bx - 0.032, by + 0.150, sz + 0.011), (bx - 0.012, by + 0.204, sz + 0.015), "badger-dark")
        add_box(m, (bx + 0.012, by + 0.150, sz + 0.011), (bx + 0.032, by + 0.204, sz + 0.015), "badger-dark")
        # Glowing rock-and-roll lightning / music sparks around the air-guitarist!
        add_box(m, (bx - 0.115, by + 0.180, sz + 0.009), (bx - 0.088, by + 0.215, sz + 0.014), "lamp-amber", rot_z_deg=22.0)
        add_box(m, (bx + 0.088, by + 0.175, sz + 0.009), (bx + 0.115, by + 0.210, sz + 0.014), "lamp-amber", rot_z_deg=-22.0)
        # Red REC dot
        add_box(m, (sx0 + 0.018, sy1 - 0.036, sz + 0.009), (sx0 + 0.036, sy1 - 0.018, sz + 0.014), "neon")
        self.room.hotspot("mon-badger", m.finish("mon-badger"), strict=False)

    # --- 8. Right Side: Plain Unlocked Wooden Back Door (`hit_door`, `leaf_door`, `spawn_door`, x = 3.10) ---

    def back_door(self) -> None:
        u0, u1 = DOOR_U0, DOOR_U1

        # Plain modest wooden frame round the opening in the splayed wall
        frame = self.room.body()
        self.add_splay_box(frame, u0 - 0.09, u0 + 0.02, 0.0, DOOR_TOP + 0.10, -0.02, 0.09, "door-frame")
        self.add_splay_box(frame, u1 - 0.02, u1 + 0.09, 0.0, DOOR_TOP + 0.10, -0.02, 0.09, "door-frame")
        self.add_splay_box(frame, u0 - 0.11, u1 + 0.11, DOOR_TOP, DOOR_TOP + 0.14, -0.02, 0.10, "door-frame")

        # The hallway behind it, seen when the door swings open
        out = -self.splay_inward
        across = Vector((-out.z, 0.0, out.x))
        a, b = sorted(Vector(self.splay_pt(u, 0.0, 0.0)).dot(across) for u in (u0 + 0.02, u1 - 0.02))
        self.room._build_vestibule("door", a, b, 0.0, DOOR_TOP, self.splay_from.dot(out), across, out, "hallway")
        frame_obj = frame.finish("door")

        # Plain ordinary unlocked wooden leaf, in its own frame: the hinge line at the origin, +X
        # along the door toward the camera, +Z into the room, so +90 degrees about +Y opens it away.
        width = (u1 - 0.02) - (u0 + 0.02)
        leaf = self.room.body()
        face = 0.045
        add_box(leaf, (0.0, 0.015, 0.0), (width, DOOR_TOP, face), "wood-plain")
        for y0, y1 in ((1.24, 2.04), (0.22, 0.96)):
            add_box(leaf, (0.11, y0, face - 0.002), (width - 0.11, y1, face + 0.012), "wood-trim")
            add_box(leaf, (0.14, y0 + 0.03, face + 0.008), (width - 0.14, y1 - 0.03, face + 0.018), "wood-panel")
        # Simple shiny brass lever handle on the side away from the hinge (NO locks!)
        hx, hy = width - 0.09, 1.10
        add_box(leaf, (hx - 0.026, hy - 0.070, face), (hx + 0.026, hy + 0.070, face + 0.012), "brass-bright")
        add_tube(leaf, [(hx, hy, face + 0.010), (hx, hy, face + 0.056)], 0.012, "brass-bright", sides=8)
        add_box(leaf, (hx - 0.135, hy - 0.014, face + 0.048), (hx + 0.012, hy + 0.014, face + 0.068), "brass-bright")
        leaf_obj = leaf.finish("leaf_door")

        self.room.hotspot("door", frame_obj, strict=False)
        turn = (GLTF_TO_BLENDER @ Matrix.Rotation(self.splay_yaw, 3, "Y") @ GLTF_TO_BLENDER.inverted()).to_4x4()
        leaf_obj.parent = frame_obj
        leaf_obj.matrix_world = Matrix.Translation(blender(self.splay_pt(u0 + 0.02, 0.0, 0.0))) @ turn
        self.room.leaves.append(leaf_obj)
        self.room.spawn("door", self.splay_pt(0.5 * (u0 + u1), 0.0, 0.0), tuple(out))


def main() -> None:
    args = arguments("Build Lionel Rent-chie's Security Room (scene/security-room).")
    empty_scene()
    room = Room("security-room", COLOURS, content=DEFAULT_CONTENT)
    sec = SecurityRoom(room)
    sec.build_all()
    room.camera()

    import bpy

    tris = sum(
        sum(len(p.vertices) - 2 for p in obj.data.polygons)
        for obj in bpy.data.objects
        if obj.type == "MESH"
    )
    print(f"security-room: {tris} triangles")
    assert tris <= 60000, f"security-room exceeds 60,000 tri budget: {tris}"

    export_glb(os.path.abspath(args.out), cameras=True)

    if args.previews:
        if sec.ceiling_obj is not None:
            sec.ceiling_obj.visible_shadow = False
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
