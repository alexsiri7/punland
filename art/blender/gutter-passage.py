"""The side passage of Lionel Rent-chie's building (`scene/gutter-passage`): what is round the
dark archway of the lobby (`scene/gutter-lobby`, whose colours and splayed-wall geometry it
shares), seen side on. A low, damp service passage with the plain, unlocked, unmarked back door
to the Security Room in it, and no sign of any kind.

Layout (in metres, through `cam_main`, a closed interior set):
- Far left splayed wall: `hit_lobby` (hidden `leaf_lobby`, `spawn_lobby`), the cased archway back
  to the lit lobby.
- Left of centre: the building's six electricity meters on a board, over boxes and a rolled carpet.
- Right of centre (`x = 0.90..1.76`): `hit_security-back` (`leaf_security-back`,
  `spawn_security-back`), the back door, a bare bulb over it.
- Right: the mop and bucket, a damp patch, paint tins and the pipes going down to the boiler.

    blender -b --factory-startup --python art/blender/gutter-passage.py -- \\
        --out frontend/public/models/scenes/gutter-passage.glb \\
        [--previews docs/screenshots/blender/gutter-passage]
"""

import os
import sys
from importlib import import_module

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Vector

from lib.build import blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.scene import DOORWAY, FRONT, UP, Room

lobby = import_module("gutter-lobby")
add_box, add_tube, add_lathe = lobby.add_box, lobby.add_tube, lobby.add_lathe

COLOURS = {
    **lobby.COLOURS,
    "cardboard": "#8A6A4C",
    "cardboard-dark": "#6B5039",
    "tape": "#B59A6E",
    "carpet-roll": "#5A3D44",
    "carpet-back": "#8C6D4E",
}

DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/gutter-passage",
    "label": "PUNLAND · RENT-CHIE BUILDING",
    "place": {"verb": "In", "name": "the side passage"},
    "start": {"x": -2.6, "z": -1.3},
    "walkable": [
        {"x": -3.85, "z": -2.3},
        {"x": -3.5, "z": -2.6},
        {"x": 3.6, "z": -2.6},
        {"x": 3.3, "z": 0.0},
        {"x": -3.4, "z": 0.0},
    ],
    "hotspots": [
        {"id": "lobby", "target": {"node": "lobby"}, "walkTo": {"x": -3.7, "z": -2.35}},
        {"id": "security-back", "target": {"node": "security-back"}, "walkTo": {"x": 1.33, "z": -2.55}},
    ],
}

LEFT_WALL = lobby.LEFT_WALL
SPLAY_P0_X, SPLAY_P1_Z = lobby.SPLAY_P0_X, lobby.SPLAY_P1_Z
RIGHT_WALL = 4.25
CEILING_Y = 3.30
SKIRTING_Y = 0.15
THICK = 0.24

# The archway to the lobby, along the splayed wall from its front end, and its height
ARCH_U0, ARCH_U1 = 0.74, 1.99
ARCH_TOP = 2.50

DOOR_X0, DOOR_X1, DOOR_TOP = 0.90, 1.76, 2.22


class GutterPassage(lobby.GutterLobby):
    """The closed set. It takes the lobby's splayed left wall (`splay_pt`, `add_splay_box`)."""

    def build_all(self) -> None:
        self.room.materials["doorway"] = material("doorway", DOORWAY)
        self.ground()
        self.shell()
        self.trim()
        self.pipes()
        self.meters()
        self.clutter()
        self.bulb()
        self.opposite_wall()
        self.body.finish("passage-shell")
        self.lobby_archway()
        self.back_door()

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        room.floor(
            [(LEFT_WALL, FRONT), (LEFT_WALL, SPLAY_P1_Z), (SPLAY_P0_X, wall), (RIGHT_WALL, wall), (RIGHT_WALL, FRONT)],
            "boards",
        )
        fz = room.front
        body.plate([(LEFT_WALL, 0, FRONT), (RIGHT_WALL, 0, FRONT), (RIGHT_WALL, 0, fz + 0.1), (LEFT_WALL, 0, fz + 0.1)], "boards", UP)
        # The slab under it all, so no seam shows the sky.
        add_box(body, (LEFT_WALL - 0.4, -0.20, wall - THICK), (RIGHT_WALL + THICK, -0.004, fz + THICK), "boards")
        # Narrow boards running the length of the passage, their ends staggered.
        z, row = wall, 0
        while z < fz - 0.1:
            z1 = min(z + 0.34, fz - 0.05)
            x0 = max(self.splay_left_x(z), self.splay_left_x(z1)) + 0.02
            x, k = x0 - (row * 0.83) % 2.1, row
            while x < RIGHT_WALL:
                a, b = max(x, x0) + 0.008, min(x + 2.1, RIGHT_WALL - 0.02) - 0.008
                if b > a:
                    if k % 3 == 1:
                        body.plate([(a, 0.0012, z + 0.008), (b, 0.0012, z + 0.008), (b, 0.0012, z1 - 0.008), (a, 0.0012, z1 - 0.008)], "boards-alt", UP)
                    body.plate([(b, 0.002, z), (b + 0.014, 0.002, z), (b + 0.014, 0.002, z1), (b, 0.002, z1)], "board-seams", UP)
                x, k = x + 2.1, k + 1
            body.plate(
                [(x0, 0.002, z1 - 0.007), (RIGHT_WALL, 0.002, z1 - 0.007), (RIGHT_WALL, 0.002, z1 + 0.007), (x0, 0.002, z1 + 0.007)],
                "board-seams",
                UP,
            )
            z, row = z1, row + 1

    def shell(self) -> None:
        wall, body, fz = self.wall, self.body, self.room.front
        top = CEILING_Y + 0.2
        add_box(body, (SPLAY_P0_X - 0.3, 0.0, wall - THICK), (RIGHT_WALL + THICK, top, wall), "wall-side")
        self.add_splay_box(body, 0.0, self.splay_len, ARCH_TOP, top, -THICK, 0.0, "wall-side")
        self.add_splay_box(body, 0.0, ARCH_U0, 0.0, ARCH_TOP, -THICK, 0.0, "wall-side")
        self.add_splay_box(body, ARCH_U1, self.splay_len, 0.0, ARCH_TOP, -THICK, 0.0, "wall-side")
        outer = self.splay_pt(0.0, 0.0, -THICK)
        lobby.add_prism_xz(
            body, [(LEFT_WALL, SPLAY_P1_Z), (outer[0], outer[2]), (LEFT_WALL - THICK, SPLAY_P1_Z)], 0.0, top, "wall-side"
        )
        add_box(body, (LEFT_WALL - THICK, 0.0, SPLAY_P1_Z), (LEFT_WALL, top, fz + THICK), "wall-side")
        add_box(body, (RIGHT_WALL, 0.0, wall), (RIGHT_WALL + THICK, top, fz + THICK), "wall-side")
        add_box(body, (LEFT_WALL, 0.0, fz), (RIGHT_WALL, top, fz + THICK), "wall-side")
        # One downward plate, in look.ts NO_SHADOW_CAST, with joists across it.
        ceiling = self.room.body()
        ceiling.plate(
            [
                (LEFT_WALL - 0.1, CEILING_Y, fz + 0.1),
                (LEFT_WALL - 0.1, CEILING_Y, wall - 0.1),
                (RIGHT_WALL + 0.1, CEILING_Y, wall - 0.1),
                (RIGHT_WALL + 0.1, CEILING_Y, fz + 0.1),
            ],
            "ceiling",
            (0, -1, 0),
        )
        self.ceiling_obj = ceiling.finish("ceiling")

    def trim(self) -> None:
        """Dado, skirting, a thin cornice and the worn wallpaper over the dado."""
        wall, body, fz = self.wall, self.body, self.room.front
        rail = 1.05
        for x0, x1 in ((SPLAY_P0_X, DOOR_X0 - 0.09), (DOOR_X1 + 0.09, RIGHT_WALL)):
            add_box(body, (x0, 0.0, wall), (x1, rail, wall + 0.018), "plaster-dark")
            add_box(body, (x0, rail - 0.03, wall), (x1, rail + 0.03, wall + 0.045), "cornice-mid")
            add_box(body, (x0, 0.0, wall), (x1, SKIRTING_Y, wall + 0.05), "skirting")
        add_box(body, (SPLAY_P0_X, CEILING_Y - 0.10, wall), (RIGHT_WALL, CEILING_Y, wall + 0.10), "cornice")
        self.add_splay_box(body, 0.0, self.splay_len, CEILING_Y - 0.10, CEILING_Y, 0.0, 0.10, "cornice")
        for u0, u1 in ((0.0, ARCH_U0 - 0.11), (ARCH_U1 + 0.11, self.splay_len)):
            self.add_splay_box(body, u0, u1, 0.0, SKIRTING_Y, 0.0, 0.05, "skirting")
        x = SPLAY_P0_X + 0.12
        while x < RIGHT_WALL - 0.2:
            low = 2.36 if DOOR_X0 - 0.3 < x < DOOR_X1 + 0.12 else rail + 0.03
            body.plate(
                [(x, low, wall + 0.004), (x + 0.18, low, wall + 0.004), (x + 0.18, CEILING_Y - 0.1, wall + 0.004), (x, CEILING_Y - 0.1, wall + 0.004)],
                "damp-ring",
                (0, 0, 1),
            )
            x += 0.46
        for wx, inward, z0 in ((LEFT_WALL, 1, SPLAY_P1_Z), (RIGHT_WALL, -1, wall)):
            add_box(body, (wx, 0.0, z0), (wx + inward * 0.05, SKIRTING_Y, fz), "skirting")
            add_box(body, (wx, 0.0, z0), (wx + inward * 0.018, rail, fz), "plaster-dark")
            add_box(body, (wx, rail - 0.03, z0), (wx + inward * 0.045, rail + 0.03, fz), "cornice-mid")
            add_box(body, (wx, CEILING_Y - 0.10, z0), (wx + inward * 0.10, CEILING_Y, fz), "cornice")
        lobby.add_damp_patch(body, 2.72, 2.42, 0.86, 0.92, wall)
        lobby.add_damp_patch(body, -0.42, 2.66, 0.50, 0.62, wall)

    def pipes(self) -> None:
        """The building's pipes along the top of the wall, down to the floor at the right."""
        wall, body = self.wall, self.body
        down = 3.86
        for y, r, x1 in ((2.96, 0.050, down), (2.80, 0.030, down - 0.15), (2.70, 0.022, down - 0.26)):
            z = wall + 0.10
            add_tube(body, [(SPLAY_P0_X + 0.06, y, z), (x1 - 0.06, y, z), (x1, y - 0.06, z), (x1, 0.02, z)], r, "pipe", sides=8)
        for x in (-3.3, -1.7, -0.1, 1.9, 3.2):
            add_box(body, (x - 0.025, 2.64, wall), (x + 0.025, 3.03, wall + 0.05), "iron")
            for y, r in ((2.96, 0.060), (2.80, 0.040), (2.70, 0.031)):
                add_box(body, (x - 0.02, y - r, wall + 0.04), (x + 0.02, y + r, wall + 0.10 + r), "iron-mid")
        for y in (0.55, 1.75):
            add_box(body, (down - 0.32, y - 0.025, wall), (down + 0.08, y + 0.025, wall + 0.05), "iron")
        # A red stopcock on the big pipe.
        add_tube(body, [(down, 1.30, wall + 0.10), (down, 1.30, wall + 0.24)], 0.018, "iron", sides=6)
        for turn in (0, 60, 120):
            add_box(body, (down - 0.09, 1.288, wall + 0.225), (down + 0.09, 1.312, wall + 0.25), "poster-red", rot_z_deg=turn, pivot=(down, 1.30, wall + 0.237))

    def meters(self) -> None:
        """Six electricity meters on a board, no two of them read the same."""
        wall, body = self.wall, self.body
        x0, y0 = -2.72, 1.36
        add_box(body, (x0 - 0.10, y0 - 0.10, wall), (x0 + 1.54, y0 + 1.02, wall + 0.035), "wood-panel")
        add_box(body, (x0 - 0.14, y0 + 1.00, wall), (x0 + 1.58, y0 + 1.06, wall + 0.09), "cornice-mid")
        for i, needle in enumerate((-50, 35, 80, 10, -75, 60)):
            cx, cy = x0 + 0.20 + 0.52 * (i % 3), y0 + 0.70 - 0.48 * (i // 3)
            z = wall + 0.035
            add_box(body, (cx - 0.17, cy - 0.19, z), (cx + 0.17, cy + 0.19, z + 0.09), "iron-mid")
            add_box(body, (cx - 0.14, cy - 0.16, z + 0.085), (cx + 0.14, cy + 0.16, z + 0.105), "iron")
            # An eight-sided dial with its needle, and the counter under it.
            r = 0.092
            corners = [(cx + r * a, cy + 0.045 + r * b) for a, b in ((-0.4, -1), (0.4, -1), (1, -0.4), (1, 0.4), (0.4, 1), (-0.4, 1), (-1, 0.4), (-1, -0.4))]
            lobby.add_poly_slab(body, corners, z + 0.10, z + 0.118, "paper-cream")
            add_box(body, (cx - 0.006, cy + 0.045, z + 0.118), (cx + 0.006, cy + 0.12, z + 0.126), "poster-red", rot_z_deg=needle, pivot=(cx, cy + 0.045, z + 0.12))
            add_box(body, (cx - 0.08, cy - 0.125, z + 0.10), (cx + 0.08, cy - 0.075, z + 0.114), "ink")
            for d in range(4):
                add_box(body, (cx - 0.066 + d * 0.036, cy - 0.114, z + 0.114), (cx - 0.044 + d * 0.036, cy - 0.086, z + 0.119), "paper")
            add_tube(body, [(cx, cy + 0.19, z + 0.04), (cx, y0 + 1.02, z + 0.04)], 0.012, "cord", sides=6)
        add_tube(body, [(x0 + 0.72, y0 + 1.05, wall + 0.05), (x0 + 0.72, 2.66, wall + 0.05)], 0.02, "iron", sides=6)

    def clutter(self) -> None:
        wall, body = self.wall, self.body
        # Boxes somebody never unpacked.
        for x, z, w, d, y, h, turn in (
            (-2.35, wall + 0.34, 0.74, 0.48, 0.0, 0.46, 4),
            (-2.40, wall + 0.33, 0.52, 0.40, 0.46, 0.34, -7),
            (-1.62, wall + 0.32, 0.50, 0.42, 0.0, 0.36, -5),
        ):
            pivot = (x, y, z)
            add_box(body, (x - w / 2, y, z - d / 2), (x + w / 2, y + h, z + d / 2), "cardboard", rot_y_deg=turn, pivot=pivot)
            add_box(body, (x - w / 2 - 0.004, y + h - 0.07, z - d / 2 - 0.004), (x + w / 2 + 0.004, y + h + 0.006, z + d / 2 + 0.004), "cardboard-dark", rot_y_deg=turn, pivot=pivot)
            add_box(body, (x - 0.035, y + 0.10, z - d / 2 - 0.007), (x + 0.035, y + h + 0.010, z + d / 2 + 0.007), "tape", rot_y_deg=turn, pivot=pivot)
        # A rolled carpet leaning in the corner by the boxes, tied twice.
        foot, head = Vector((-0.92, 0.10, wall + 0.42)), Vector((-0.70, 1.86, wall + 0.13))
        add_tube(body, [tuple(foot), tuple(head)], 0.105, "carpet-roll", sides=10)
        for a, b, r, part in ((-0.004, 0.004, 0.085, "carpet-back"), (0.996, 1.006, 0.085, "carpet-back"), (0.22, 0.245, 0.112, "tape"), (0.74, 0.765, 0.112, "tape")):
            add_tube(body, [tuple(foot.lerp(head, a)), tuple(foot.lerp(head, b))], r, part, sides=10)
        # The mop and its bucket.
        bx, bz = 2.34, wall + 0.34
        add_lathe(body, bx, bz, [(0.0, 0.125), (0.30, 0.165)], "chrome", sides=12, cap_top=False)
        add_lathe(body, bx, bz, [(0.285, 0.170), (0.31, 0.174)], "iron-mid", sides=12, cap_bottom=False, cap_top=False)
        add_lathe(body, bx, bz, [(0.20, 0.150), (0.21, 0.150)], "ink", sides=12)
        add_tube(body, [(bx - 0.02, 0.18, bz), (bx + 0.16, 1.62, wall + 0.05)], 0.016, "wood-trim", sides=6)
        # Paint tins under the damp patch it never got to.
        for x, z, y, part in ((2.98, wall + 0.28, 0.0, "wall-peel"), (3.26, wall + 0.24, 0.0, "poster-teal"), (3.10, wall + 0.25, 0.235, "paper")):
            add_lathe(body, x, z, [(y, 0.112), (y + 0.21, 0.112)], "iron-mid", sides=12)
            add_lathe(body, x, z, [(y + 0.05, 0.115), (y + 0.16, 0.115)], part, sides=12, cap_bottom=False, cap_top=False)
            add_lathe(body, x, z, [(y + 0.205, 0.118), (y + 0.228, 0.118)], "chrome", sides=12)

    def bulb(self) -> None:
        """One bare bulb on its flex, in front of the door."""
        x, z = 0.30, -2.35
        add_tube(self.body, [(x, CEILING_Y, z), (x, 2.90, z)], 0.010, "cord", sides=6)
        add_lathe(self.body, x, z, [(2.84, 0.034), (2.92, 0.024)], "brass", sides=8)
        add_lathe(self.body, x, z, [(2.66, 0.022), (2.72, 0.062), (2.80, 0.048), (2.85, 0.026)], "bulb", sides=10)

    def opposite_wall(self) -> None:
        """The wall behind `cam_main`: a bricked-up window and the fuse box."""
        body, fz = self.body, self.room.front
        add_box(body, (LEFT_WALL, 0.0, fz - 0.018), (RIGHT_WALL, 1.05, fz), "plaster-dark")
        add_box(body, (LEFT_WALL, 1.02, fz - 0.045), (RIGHT_WALL, 1.08, fz), "cornice-mid")
        add_box(body, (LEFT_WALL, 0.0, fz - 0.05), (RIGHT_WALL, SKIRTING_Y, fz), "skirting")
        add_box(body, (LEFT_WALL, CEILING_Y - 0.10, fz - 0.10), (RIGHT_WALL, CEILING_Y, fz), "cornice")
        add_box(body, (-1.62, 1.30, fz - 0.07), (0.02, 2.62, fz), "door-frame")
        add_box(body, (-1.52, 1.40, fz - 0.078), (-0.08, 2.52, fz), "mortar")
        for row in range(7):
            shift = 0.18 if row % 2 else 0.0
            for col in range(5):
                x0 = max(-1.51, -1.51 + col * 0.36 - shift)
                x1 = min(-0.09, -1.51 + (col + 1) * 0.36 - shift - 0.02)
                if x1 > x0 + 0.03:
                    y0 = 1.41 + row * 0.158
                    add_box(body, (x0, y0, fz - 0.095), (x1, y0 + 0.14, fz - 0.07), "brick" if (row + col) % 3 else "brick-shade")
        add_box(body, (1.70, 1.36, fz - 0.14), (2.40, 2.16, fz), "iron-mid")
        add_box(body, (1.75, 1.41, fz - 0.155), (2.35, 2.11, fz - 0.13), "iron")
        add_tube(body, [(2.05, 2.16, fz - 0.06), (2.05, CEILING_Y, fz - 0.06)], 0.022, "iron", sides=6)

    def lobby_archway(self) -> None:
        """The way back: the other side of the lobby's archway, the lobby's light beyond it. As on
        the lobby's side there is no door to swing, so the leaf is a small dark panel out of sight."""
        out = Vector(self.splay_away).normalized()
        across = Vector((-out.z, 0.0, out.x))
        a, b = sorted(Vector(self.splay_pt(u, 0.0, 0.0)).dot(across) for u in (ARCH_U0 + 0.02, ARCH_U1 - 0.02))
        at = Vector(self.splay_pt(ARCH_U0, 0.0, 0.0)).dot(out)
        self.room._build_vestibule("lobby", a, b, 0.0, ARCH_TOP, at, across, out, "warm")

        frame = self.room.body()
        self.add_splay_box(frame, ARCH_U0 - 0.10, ARCH_U0 + 0.02, 0.0, ARCH_TOP + 0.10, -THICK, 0.09, "door-frame")
        self.add_splay_box(frame, ARCH_U1 - 0.02, ARCH_U1 + 0.10, 0.0, ARCH_TOP + 0.10, -THICK, 0.09, "door-frame")
        self.add_splay_box(frame, ARCH_U0 - 0.13, ARCH_U1 + 0.13, ARCH_TOP - 0.02, ARCH_TOP + 0.13, -THICK, 0.11, "door-frame")
        self.add_splay_box(frame, ARCH_U0, ARCH_U1, 0.0, 0.010, -0.06, 0.04, "brass")
        pane = self.room.body()
        corners = [self.splay_pt(u, y, 0.03) for u, y in ((ARCH_U0, 0.0), (ARCH_U1, 0.0), (ARCH_U1, ARCH_TOP), (ARCH_U0, ARCH_TOP))]
        pane.plate(corners, "ink", tuple(self.splay_inward))
        hidden_leaf = self.room.body()
        add_box(hidden_leaf, (0.0, 0.0, 0.0), (0.05, 0.12, 0.02), "door-frame")
        leaf_obj = hidden_leaf.finish("leaf_lobby")
        leaf_obj.location = blender(self.splay_pt(ARCH_U0 - 0.07, 1.2, -THICK + 0.04))
        self.room.hotspot("lobby", frame.finish("lobby"), pane.finish("proxy_lobby"), leaf_obj, strict=False)
        self.room.leaves.append(leaf_obj)
        self.room.spawn("lobby", self.splay_pt(0.5 * (ARCH_U0 + ARCH_U1), 0.0, 0.0), tuple(self.splay_away))

    def back_door(self) -> None:
        """The plain, ordinary wooden door with a shiny brass lever: no lock, and no sign."""
        door = self.room.body()
        x0, x1, top = DOOR_X0, DOOR_X1, DOOR_TOP
        z = self.wall + 0.01
        add_box(door, (x0 - 0.08, 0.0, z - 0.03), (x0 + 0.025, top + 0.10, z + 0.085), "door-frame")
        add_box(door, (x1 - 0.025, 0.0, z - 0.03), (x1 + 0.08, top + 0.10, z + 0.085), "door-frame")
        add_box(door, (x0 - 0.10, top - 0.005, z - 0.03), (x1 + 0.10, top + 0.13, z + 0.095), "door-frame")
        lx0, lx1 = x0 + 0.015, x1 - 0.015
        face = z + 0.045
        add_box(door, (lx0, 0.0, z - 0.005), (lx1, top + 0.005, face), "wood-trim")
        for y0, y1 in ((1.24, 2.04), (0.22, 0.96)):
            add_box(door, (lx0 + 0.10, y0, face - 0.002), (lx1 - 0.10, y1, face + 0.012), "wood-plain")
            add_box(door, (lx0 + 0.13, y0 + 0.03, face + 0.008), (lx1 - 0.13, y1 - 0.03, face + 0.018), "wood-panel")
        hx, hy = lx1 - 0.10, 1.04
        add_box(door, (hx - 0.026, hy - 0.070, face), (hx + 0.026, hy + 0.070, face + 0.012), "brass-bright")
        add_tube(door, [(hx, hy, face + 0.010), (hx, hy, face + 0.056)], 0.012, "brass-bright", sides=8)
        add_box(door, (hx - 0.135, hy - 0.014, face + 0.048), (hx + 0.012, hy + 0.014, face + 0.068), "brass-bright")
        door_obj = door.finish("security-back")
        self.room.hotspot("security-back", door_obj, strict=False)
        self.room.leaf(door_obj, ["wood-trim"], top=top + 0.005)


def main() -> None:
    args = arguments("Build the side passage of Lionel Rent-chie's building (scene/gutter-passage).")
    empty_scene()
    room = Room("gutter-passage", COLOURS, content=DEFAULT_CONTENT)
    passage = GutterPassage(room)
    passage.build_all()
    room.camera()
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"gutter-passage: {tris} triangles")
    assert tris <= 60000, f"gutter-passage exceeds 60,000 tri budget: {tris}"
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        passage.ceiling_obj.visible_shadow = False
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
