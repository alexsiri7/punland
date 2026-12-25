"""Punland City Hall lobby (`scene/city-hall`), matching `mayors-office.py` civic architectural
style and palette: oak & checkered marble civic floor, wainscoted plaster walls, fluted pilasters,
crown cornice, civic banner & "PUNLAND CITY HALL" plaque, and warm brass wall sconces.

Layout (in metres, through `cam_main`, closed interior set with downward-facing ceiling so
close-ups show ZERO sky):
- Left (`x = -3.72..-2.68`, centre `-3.20`): `hit_door` (`leaf_door`, `spawn_door`) — front civic
  exit door leading back to the map.
- Center-left / center (`x = -1.55..0.85`, centre `-0.35`): `hit_permits-counter` — Permits &
  Licensing civic counter with panelled walnut front, brass counter rails, rubber stamp, ink pad,
  brass service bell, permit stack, and standing `PERMITS` sign.
- Right (`x = 1.88..3.32`, centre `2.60`): `hit_mayors-door` (`leaf_mayors-door`, `spawn_mayors-door`)
  — grand green-and-gilt panelled double doors with a brass `MAYOR` plaque above, leading to the
  Mayor's Office.

    blender -b --factory-startup --python art/blender/city-hall.py -- \\
        --out frontend/public/models/scenes/city-hall.glb \\
        [--previews docs/screenshots/blender/city-hall]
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
from lib.scene import DOORWAY, FRONT, UP, Room

# Palette matching art/blender/mayors-office.py & docs/design/STYLE.md
COLOURS = {
    # Floor: oak perimeter & checkered civic stone tiles
    "boards": "#4A3A30",
    "boards-alt": "#524035",
    "board-seams": "#3A2E26",
    "tile-light": "#DFD4BC",
    "tile-dark": "#36463D",
    "tile-border": "#6E4628",
    # Walls, pilasters, wainscoting & crown cornice
    "wall": "#96805F",
    "wall-panel": "#8A7558",
    "pilaster": "#7E6B50",
    "pilaster-flute": "#6E5D46",
    "ceiling": "#7D6B52",
    "wainscot": "#4A3A30",
    "wainscot-panel": "#3A2E26",
    "wainscot-raised": "#584437",
    "rail": "#6E4628",
    "skirting": "#3A2E26",
    "cornice": "#2A1C1A",
    "cornice-mid": "#4A3A30",
    # Metals & warm interior light
    "gilt": "#E3C58A",
    "brass": "#C9A86A",
    "lamp-amber": "#C99A54",
    "window-glow": "#E8B566",
    "bulb": "#FFE3A0",
    # Doors, counter woodwork, leather & civic accents
    "door-frame": "#2A1C1A",
    "green-door": "#2F4A36",
    "door-panel": "#23382F",
    "door-raised": "#385640",
    "wood-door": "#5C3D28",
    "wood-panel": "#472E1E",
    "desk": "#8A5A34",
    "desk-top": "#6E4628",
    "desk-dark": "#4A3A30",
    "plinth": "#2A1C1A",
    "plaque": "#2A1C1A",
    "banner": "#C8483B",
    "banner-deep": "#8E342D",
    "paper": "#D9CDB4",
    "paper-warm": "#E8E4DC",
    "ink": "#2A1C1A",
    "ink-pad": "#C8483B",
    "leaf": "#3E5E44",
    "leaf-dark": "#2F4A36",
    "pot": "#6E4038",
    "velvet": "#C8483B",
}

DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/city-hall",
    "label": "PUNLAND · CITY HALL",
    "place": {"verb": "In", "name": "City Hall"},
    "start": {"x": -2.20, "z": -0.90},
    "walkable": [
        {"x": -4.10, "z": -2.40},
        {"x": -1.80, "z": -2.40},
        {"x": -1.70, "z": -2.05},
        {"x": 1.00, "z": -2.05},
        {"x": 1.15, "z": -2.40},
        {"x": 4.10, "z": -2.40},
        {"x": 3.40, "z": 0.0},
        {"x": -3.40, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.20, "z": -2.35}},
        {"id": "permits-counter", "target": {"node": "permits-counter"}, "walkTo": {"x": -0.35, "z": -1.85}},
        {"id": "mayors-door", "target": {"node": "mayors-door"}, "walkTo": {"x": 2.60, "z": -2.35}},
    ],
}

WALL_LEFT, WALL_RIGHT = -8.2, 8.2
WALL_TOP = 4.35
RAIL_Y = 1.02
CORNICE_Y = 3.60

# Architectural bay positions along back wall
DOOR_X0, DOOR_X1, DOOR_H = -3.72, -2.68, 2.54
COUNTER_X0, COUNTER_X1, COUNTER_H = -1.55, 0.85, 1.04
MAYOR_X0, MAYOR_X1, MAYOR_H = 1.88, 3.32, 2.64
PILASTER_XS = (-4.55, -2.05, 1.32, 4.15)


# ---------------------------------------------------------------------------
# BMesh helpers (matching mayors-office.py style)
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
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    bm = body.bm
    corners = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(p)) for p in corners]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
    _paint(body, faces, part, smooth=smooth, recalc=True)

    max_b = min(x1 - x0, y1 - y0, z1 - z0) * 0.40
    b = min(bevel, max_b)
    if b > 1e-4:
        edges = list({e for f in faces for e in f.edges})
        ret = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=b,
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        all_f = {f for v in ret["verts"] if v.is_valid for f in v.link_faces if f.is_valid}
        all_f |= {f for f in ret["faces"] if f.is_valid}
        faces = list(all_f)
        return _paint(body, faces, part, smooth=smooth, recalc=True)
    return faces


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    profile_yr: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 12,
    smooth: bool = True,
) -> None:
    bm = body.bm
    rings = []
    for y, r in profile_yr:
        rr = max(r, 1e-4)
        rings.append([
            bm.verts.new(
                blender((cx + rr * math.cos(2 * math.pi * i / sides), y, cz + rr * math.sin(2 * math.pi * i / sides)))
            )
            for i in range(sides)
        ])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth, recalc=True)


def add_raised_panel(
    body: Body,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_base: float,
    *,
    part_frame: str,
    part_field: str,
    depth: float = 0.018,
) -> None:
    add_box(body, (x0, y0, z_base), (x1, y1, z_base + depth * 0.55), part_frame, bevel=0.004)
    if x1 - x0 > 0.08 and y1 - y0 > 0.08:
        add_box(body, (x0 + 0.032, y0 + 0.032, z_base + depth * 0.45), (x1 - 0.032, y1 - 0.032, z_base + depth), part_field, bevel=0.005)


class CityHall:
    """Punland City Hall civic lobby."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m
        self.body = room.body()

    def _begin(self) -> Body:
        self.body = self.room.body()
        return self.body

    def build_all(self) -> None:
        self.ground()
        self.walls_and_shell()
        self.sconces_and_decor()
        self.exit_door()
        self.permits_counter()
        self.mayors_door()

    # --- 1. Oak & Checkered Civic Marble Floor ------------------------------------------------

    def ground(self) -> None:
        room, wall = self.room, self.wall
        room.floor([(WALL_LEFT, wall), (WALL_RIGHT, wall), (WALL_RIGHT, FRONT), (WALL_LEFT, FRONT)], "boards")

        boards = self._begin()
        fz = room.front
        # Continuation behind cam_main
        boards.plate([(WALL_LEFT, 0.0, FRONT), (WALL_RIGHT, 0.0, FRONT), (WALL_RIGHT, 0.0, fz), (WALL_LEFT, 0.0, fz)], "boards", UP)

        # Subtle oak plank seams across the perimeter floor
        z, row = wall, 0
        while z < fz:
            z_next = min(z + 0.62, fz)
            if row % 2 == 1:
                boards.plate(
                    [(WALL_LEFT, 0.001, z), (WALL_RIGHT, 0.001, z), (WALL_RIGHT, 0.001, z_next), (WALL_LEFT, 0.001, z_next)],
                    "boards-alt",
                    UP,
                )
            boards.plate(
                [(WALL_LEFT, 0.0018, z), (WALL_RIGHT, 0.0018, z), (WALL_RIGHT, 0.0018, z + 0.016), (WALL_LEFT, 0.0018, z + 0.016)],
                "board-seams",
                UP,
            )
            z += 0.64
            row += 1

        # Central checkered civic stone lobby inlay (classic City Hall grand foyer feel!)
        tx0, tx1 = -4.20, 4.20
        tz0, tz1 = wall + 0.20, 0.45
        # Dark walnut & brass inlay border around checkered zone
        boards.plate([(tx0 - 0.14, 0.0024, tz0 - 0.10), (tx1 + 0.14, 0.0024, tz0 - 0.10), (tx1 + 0.14, 0.0024, tz1 + 0.10), (tx0 - 0.14, 0.0024, tz1 + 0.10)], "tile-border", UP)
        boards.plate([(tx0 - 0.04, 0.0030, tz0 - 0.03), (tx1 + 0.04, 0.0030, tz0 - 0.03), (tx1 + 0.04, 0.0030, tz1 + 0.03), (tx0 - 0.04, 0.0030, tz1 + 0.03)], "brass", UP)

        cols, rows = 14, 6
        dx = (tx1 - tx0) / cols
        dz = (tz1 - tz0) / rows
        for r in range(rows):
            for c in range(cols):
                x0 = tx0 + c * dx
                z0 = tz0 + r * dz
                part = "tile-light" if (r + c) % 2 == 0 else "tile-dark"
                boards.plate(
                    [(x0 + 0.004, 0.0038, z0 + 0.004), (x0 + dx - 0.004, 0.0038, z0 + 0.004), (x0 + dx - 0.004, 0.0038, z0 + dz - 0.004), (x0 + 0.004, 0.0038, z0 + dz - 0.004)],
                    part,
                    UP,
                )
        boards.finish("boards")

    # --- 2. Closed Civic Interior Shell, Wainscoting, Pilasters & Crown Cornice ---------------

    def walls_and_shell(self) -> None:
        room, wall = self.room, self.wall
        fz = room.front
        thick = 0.24
        body = self._begin()

        # Back wall, left wall, right wall, front wall (behind cam_main)
        add_box(body, (WALL_LEFT - thick, 0.0, wall - thick), (WALL_RIGHT + thick, WALL_TOP + 0.2, wall), "wall")
        add_box(body, (WALL_LEFT - thick, 0.0, wall - thick), (WALL_LEFT, WALL_TOP + 0.2, fz + thick), "wall")
        add_box(body, (WALL_RIGHT, 0.0, wall - thick), (WALL_RIGHT + thick, WALL_TOP + 0.2, fz + thick), "wall")
        add_box(body, (WALL_LEFT - thick, 0.0, fz), (WALL_RIGHT + thick, WALL_TOP + 0.2, fz + thick), "wall")
        # Sub-floor slab under y = 0 so no floor edge leaks sky
        add_box(body, (WALL_LEFT - thick, -0.20, wall - thick), (WALL_RIGHT + thick, -0.002, fz + thick), "boards")

        # Continuous crown cornice along back wall, side walls, and front wall
        add_box(body, (WALL_LEFT, CORNICE_Y, wall), (WALL_RIGHT, CORNICE_Y + 0.14, wall + 0.10), "cornice-mid")
        add_box(body, (WALL_LEFT, CORNICE_Y + 0.14, wall), (WALL_RIGHT, CORNICE_Y + 0.26, wall + 0.16), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.03, wall), (WALL_RIGHT, CORNICE_Y, wall + 0.04), "gilt")
        # Side & front wall cornices
        add_box(body, (WALL_LEFT, CORNICE_Y, wall), (WALL_LEFT + 0.14, CORNICE_Y + 0.26, fz), "cornice")
        add_box(body, (WALL_RIGHT - 0.14, CORNICE_Y, wall), (WALL_RIGHT, CORNICE_Y + 0.26, fz), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y, fz - 0.14), (WALL_RIGHT, CORNICE_Y + 0.26, fz), "cornice")

        # Skirting, wainscoting, dado rail along back wall (split around the two door openings)
        for seg_x0, seg_x1 in (
            (WALL_LEFT, DOOR_X0 - 0.10),
            (DOOR_X1 + 0.10, MAYOR_X0 - 0.12),
            (MAYOR_X1 + 0.12, WALL_RIGHT),
        ):
            add_box(body, (seg_x0, 0.0, wall), (seg_x1, 0.14, wall + 0.055), "skirting")
            add_box(body, (seg_x0, 0.14, wall), (seg_x1, RAIL_Y, wall + 0.038), "wainscot")
            add_box(body, (seg_x0, RAIL_Y, wall), (seg_x1, RAIL_Y + 0.065, wall + 0.072), "rail", bevel=0.008)

        # Raised wainscot panels along back wall bays
        for px0, px1 in (
            (-4.42, -3.86),
            (-2.54, -2.18),
            (-1.90, -0.95),
            (-0.85, 0.15),
            (0.25, 1.18),
            (1.46, 1.74),
            (3.46, 4.02),
            (4.30, 5.20),
        ):
            add_raised_panel(body, px0, px1, 0.22, RAIL_Y - 0.08, wall + 0.036, part_frame="wainscot-panel", part_field="wainscot-raised")

        # Side walls & front wall wainscoting (so close-ups & reverse view look rich and finished!)
        for sx, inward in ((WALL_LEFT, 1.0), (WALL_RIGHT, -1.0)):
            x_a, x_b = (sx, sx + 0.05) if inward > 0 else (sx - 0.05, sx)
            add_box(body, (x_a, 0.0, wall), (x_b, 0.14, fz), "skirting")
            add_box(body, (x_a, 0.14, wall), (x_b, RAIL_Y, fz), "wainscot")
            add_box(body, (x_a, RAIL_Y, wall), (x_b, RAIL_Y + 0.06, fz), "rail")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.05), (WALL_RIGHT, 0.14, fz), "skirting")
        add_box(body, (WALL_LEFT, 0.14, fz - 0.04), (WALL_RIGHT, RAIL_Y, fz), "wainscot")
        add_box(body, (WALL_LEFT, RAIL_Y, fz - 0.07), (WALL_RIGHT, RAIL_Y + 0.06, fz), "rail")

        # Fluted architectural pilasters framing the back wall bays
        for px in PILASTER_XS:
            add_box(body, (px - 0.13, 0.0, wall), (px + 0.13, 0.26, wall + 0.12), "plinth", bevel=0.008)
            add_box(body, (px - 0.10, 0.26, wall), (px + 0.10, CORNICE_Y - 0.14, wall + 0.09), "pilaster", bevel=0.006)
            for fx in (-0.045, 0.0, 0.045):
                add_box(body, (px + fx - 0.012, 1.12, wall + 0.084), (px + fx + 0.012, CORNICE_Y - 0.24, wall + 0.096), "pilaster-flute")
            # Capital
            add_box(body, (px - 0.14, CORNICE_Y - 0.14, wall), (px + 0.14, CORNICE_Y, wall + 0.125), "pilaster", bevel=0.008)
            add_box(body, (px - 0.15, CORNICE_Y - 0.04, wall + 0.02), (px + 0.15, CORNICE_Y, wall + 0.132), "gilt", bevel=0.003)

        # Recessed plaster boiserie frames above wainscot on back wall
        add_box(body, (-1.82, 1.24, wall), (1.08, 3.38, wall + 0.016), "wall-panel")

        body.finish("hall-shell")

        # Single-sided downward-facing ceiling plate (`ceiling` is in look.ts NO_SHADOW_CAST)
        # so close-ups show ZERO sky while the key light still illuminates the lobby cleanly!
        cbody = room.body()
        cbody.plate(
            [
                (WALL_LEFT - 0.1, WALL_TOP, fz + 0.1),
                (WALL_LEFT - 0.1, WALL_TOP, wall - 0.1),
                (WALL_RIGHT + 0.1, WALL_TOP, wall - 0.1),
                (WALL_RIGHT + 0.1, WALL_TOP, fz + 0.1),
            ],
            "ceiling",
            (0, -1, 0),
        )
        cbody.finish("ceiling")

    # --- 3. Civic Plaque, Banners, Brass Wall Sconces & Potted Laurel Urns --------------------

    def sconces_and_decor(self) -> None:
        wall = self.wall
        body = self._begin()

        # Grand central civic plaque above Permits counter: "PUNLAND CITY HALL"
        cx = 0.5 * (COUNTER_X0 + COUNTER_X1)
        add_box(body, (cx - 1.05, 2.74, wall + 0.01), (cx + 1.05, 3.24, wall + 0.048), "gilt", bevel=0.008)
        add_box(body, (cx - 0.98, 2.80, wall + 0.040), (cx + 0.98, 3.18, wall + 0.062), "plaque", bevel=0.004)
        self.room.sign("city-hall-sign", "PUNLAND CITY HALL", "gilt", 0.15, (cx, 2.99, wall + 0.066), spacing=1.15)

        # Twin ceremonial crimson & gilt civic banners flanking the central bay
        for bx in (-1.42, 0.72):
            # Brass hanging rod + finials
            add_box(body, (bx - 0.28, 2.66, wall + 0.04), (bx + 0.28, 2.70, wall + 0.075), "brass", bevel=0.004)
            for end in (-0.30, 0.30):
                add_lathe(body, bx + end, wall + 0.058, [(2.65, 0.022), (2.68, 0.028), (2.71, 0.022)], "gilt", sides=8)
            # Draped crimson pennant body + gilt trim + civic seal disc
            add_box(body, (bx - 0.22, 1.72, wall + 0.032), (bx + 0.22, 2.66, wall + 0.056), "banner", bevel=0.004)
            add_box(body, (bx - 0.20, 1.74, wall + 0.054), (bx + 0.20, 1.80, wall + 0.062), "gilt")
            add_box(body, (bx - 0.20, 2.58, wall + 0.054), (bx + 0.20, 2.62, wall + 0.062), "gilt")
            # Pointed swallowtail bottom
            add_box(body, (bx - 0.15, 1.56, wall + 0.032), (bx + 0.15, 1.74, wall + 0.055), "banner-deep", bevel=0.004)
            add_box(body, (bx - 0.08, 1.48, wall + 0.034), (bx + 0.08, 1.58, wall + 0.058), "gilt", bevel=0.003)
            # Gold emblem disc in centre of banner
            add_box(body, (bx - 0.075, 2.12, wall + 0.054), (bx + 0.075, 2.27, wall + 0.068), "gilt", bevel=0.012)
            add_box(body, (bx - 0.042, 2.153, wall + 0.066), (bx + 0.042, 2.237, wall + 0.074), "lamp-amber", bevel=0.008)

        # Warm Victorian brass wall sconces mounted on the pilasters
        for sx in PILASTER_XS:
            sy = 2.22
            # Brass backplate
            add_box(body, (sx - 0.055, sy - 0.12, wall + 0.09), (sx + 0.055, sy + 0.12, wall + 0.12), "brass", bevel=0.008)
            # Arm & bobeche cup
            add_box(body, (sx - 0.016, sy - 0.02, wall + 0.11), (sx + 0.016, sy + 0.01, wall + 0.25), "brass", bevel=0.004)
            add_lathe(body, sx, wall + 0.24, [(sy - 0.01, 0.024), (sy + 0.02, 0.048), (sy + 0.04, 0.038)], "gilt", sides=10)
            # Glowing frosted glass globe
            add_lathe(
                body,
                sx,
                wall + 0.24,
                [(sy + 0.04, 0.036), (sy + 0.09, 0.072), (sy + 0.16, 0.076), (sy + 0.22, 0.052), (sy + 0.25, 0.018)],
                "bulb",
                sides=12,
            )

        # Potted civic laurel urns flanking the far sides of the lobby (outside walkable area)
        for ux in (-4.42, 3.82):
            uz = wall + 0.34
            add_lathe(body, ux, uz, [(0.0, 0.15), (0.06, 0.16), (0.14, 0.12), (0.34, 0.20), (0.46, 0.22), (0.50, 0.18)], "pot", sides=14)
            add_lathe(body, ux, uz, [(0.45, 0.225), (0.48, 0.225)], "brass", sides=14)
            # Sculpted tiered topiary foliage
            add_lathe(body, ux, uz, [(0.48, 0.04), (0.72, 0.035)], "desk-dark", sides=8)
            add_lathe(body, ux, uz, [(0.62, 0.05), (0.78, 0.22), (0.94, 0.24), (1.08, 0.16), (1.16, 0.04)], "leaf-dark", sides=10)
            add_lathe(body, ux, uz, [(0.98, 0.06), (1.14, 0.18), (1.28, 0.14), (1.36, 0.03)], "leaf", sides=10)

        # Reverse-wall civic waiting bench (for reverse.png behind cam_main)
        fz = self.room.front
        add_box(body, (-1.20, 0.0, fz - 0.56), (-1.10, 0.44, fz - 0.10), "desk-dark", bevel=0.008)
        add_box(body, (1.10, 0.0, fz - 0.56), (1.20, 0.44, fz - 0.10), "desk-dark", bevel=0.008)
        add_box(body, (-1.24, 0.42, fz - 0.58), (1.24, 0.50, fz - 0.08), "desk-top", bevel=0.010)
        add_box(body, (-1.18, 0.50, fz - 0.54), (1.18, 0.58, fz - 0.12), "velvet", bevel=0.016, smooth=True)

        body.finish("decor")

    # --- 4. Front Exit Door (Left: `hit_door`) -----------------------------------------------

    def exit_door(self) -> None:
        wall = self.wall
        x0, x1, h = DOOR_X0, DOOR_X1, DOOR_H
        cx = 0.5 * (x0 + x1)

        # Build frame + leaf together in one door mesh, then split out leaf_door via room.leaf()
        body = self._begin()
        add_box(body, (x0 - 0.12, 0.0, wall), (x0, h + 0.14, wall + 0.11), "door-frame", bevel=0.008)
        add_box(body, (x1, 0.0, wall), (x1 + 0.12, h + 0.14, wall + 0.11), "door-frame", bevel=0.008)
        add_box(body, (x0 - 0.16, h, wall), (x1 + 0.16, h + 0.20, wall + 0.14), "door-frame", bevel=0.010)
        add_box(body, (x0 - 0.14, h + 0.18, wall + 0.02), (x1 + 0.14, h + 0.22, wall + 0.15), "gilt", bevel=0.004)
        # Brass EXIT plaque above the exit door
        add_box(body, (cx - 0.34, h + 0.28, wall + 0.01), (cx + 0.34, h + 0.52, wall + 0.045), "brass", bevel=0.006)
        add_box(body, (cx - 0.30, h + 0.31, wall + 0.04), (cx + 0.30, h + 0.49, wall + 0.058), "plaque", bevel=0.003)
        self.room.sign("exit-sign", "EXIT", "gilt", 0.11, (cx, h + 0.40, wall + 0.062), spacing=1.25)

        # Swinging walnut panelled exit door leaf
        add_box(body, (x0 + 0.01, 0.01, wall + 0.02), (x1 - 0.01, h - 0.01, wall + 0.075), "wood-door", bevel=0.005)
        add_raised_panel(body, x0 + 0.12, x1 - 0.12, 0.24, 1.04, wall + 0.072, part_frame="wood-panel", part_field="wood-door")
        add_raised_panel(body, x0 + 0.12, x1 - 0.12, 1.20, h - 0.16, wall + 0.072, part_frame="wood-panel", part_field="wood-door")
        add_box(body, (x0 + 0.04, 0.02, wall + 0.072), (x1 - 0.04, 0.18, wall + 0.084), "brass")
        add_box(body, (x1 - 0.16, 0.96, wall + 0.075), (x1 - 0.09, 1.16, wall + 0.092), "brass", bevel=0.004)
        add_box(body, (x1 - 0.24, 1.04, wall + 0.12), (x1 - 0.11, 1.075, wall + 0.145), "gilt", bevel=0.005)
        add_box(body, (x1 - 0.14, 1.04, wall + 0.085), (x1 - 0.11, 1.075, wall + 0.135), "brass")

        door_obj = body.finish("door")
        self.room.hotspot("door", door_obj, strict=False)
        self.room.leaf(door_obj, ("wood-door",), proud=0.10, beyond="street")

    # --- 5. Permits & Licensing Counter (Center: `hit_permits-counter`) ----------------------

    def permits_counter(self) -> None:
        wall = self.wall
        x0, x1, top = COUNTER_X0, COUNTER_X1, COUNTER_H
        z_back = wall + 0.08
        z_front = wall + 0.88  # ~ -2.657 m
        cx = 0.5 * (x0 + x1)

        body = self._begin()
        # Stepped plinth base
        add_box(body, (x0 - 0.04, 0.0, z_back), (x1 + 0.04, 0.07, z_front + 0.04), "plinth", bevel=0.008)
        add_box(body, (x0 - 0.02, 0.07, z_back), (x1 + 0.02, 0.12, z_front + 0.02), "desk-dark", bevel=0.006)
        # Main counter carcass
        add_box(body, (x0, 0.12, z_back), (x1, top - 0.06, z_front), "desk", bevel=0.008)
        # Overhanging moulded walnut counter top
        add_box(body, (x0 - 0.04, top - 0.065, z_back - 0.01), (x1 + 0.04, top - 0.032, z_front + 0.04), "desk-dark", bevel=0.006)
        add_box(body, (x0 - 0.07, top - 0.036, z_back - 0.02), (x1 + 0.07, top, z_front + 0.075), "desk-top", bevel=0.012)

        # Three raised walnut panels across the counter front + gilt trim
        pw = (x1 - x0 - 0.24) / 3.0
        for i in range(3):
            px0 = x0 + 0.06 + i * (pw + 0.06)
            add_raised_panel(body, px0, px0 + pw, 0.18, top - 0.14, z_front, part_frame="desk-dark", part_field="desk-top")

        # Brass front plaque on centre panel
        add_box(body, (cx - 0.48, 0.50, z_front + 0.018), (cx + 0.48, 0.72, z_front + 0.034), "brass", bevel=0.005)
        add_box(body, (cx - 0.44, 0.53, z_front + 0.030), (cx + 0.44, 0.69, z_front + 0.042), "plaque", bevel=0.003)
        self.room.sign("permits-front-sign", "PERMITS & LICENSING", "gilt", 0.070, (cx, 0.61, z_front + 0.046), spacing=1.08)

        # Low brass civic counter rail along the far-left & far-right wings of the desktop
        for rx0, rx1 in ((x0 + 0.04, cx - 0.74), (cx + 0.74, x1 - 0.04)):
            for post_x in (rx0, rx1):
                add_lathe(body, post_x, z_front - 0.04, [(top, 0.022), (top + 0.18, 0.014), (top + 0.20, 0.022)], "brass", sides=10)
            add_box(body, (rx0, top + 0.16, z_front - 0.052), (rx1, top + 0.185, z_front - 0.028), "gilt", bevel=0.005)

        counter_obj = body.finish("permits-counter")

        # --- Tabletop Props on the Permits Counter ---
        props = self._begin()
        y = top

        # 1. Small standing tabletop brass-framed "PERMITS" sign (left-centre)
        sx, sz = cx - 0.52, z_front - 0.22
        add_box(props, (sx - 0.20, y, sz - 0.045), (sx + 0.20, y + 0.028, sz + 0.045), "desk-dark", bevel=0.005)
        add_box(props, (sx - 0.18, y + 0.028, sz - 0.016), (sx + 0.18, y + 0.165, sz + 0.016), "brass", bevel=0.005)
        add_box(props, (sx - 0.16, y + 0.044, sz + 0.012), (sx + 0.16, y + 0.148, sz + 0.022), "plaque", bevel=0.002)
        self.room.sign("permits-desk-sign", "PERMITS", "gilt", 0.068, (sx, y + 0.096, sz + 0.025), spacing=1.15)

        # 2. Classic domed brass service bell (right-centre)
        bx, bz = cx + 0.42, z_front - 0.18
        add_lathe(props, bx, bz, [(y, 0.068), (y + 0.014, 0.065)], "plinth", sides=14)
        add_lathe(
            props,
            bx,
            bz,
            [(y + 0.014, 0.058), (y + 0.036, 0.055), (y + 0.056, 0.042), (y + 0.068, 0.020), (y + 0.072, 0.008)],
            "gilt",
            sides=14,
        )
        add_lathe(props, bx, bz, [(y + 0.070, 0.007), (y + 0.084, 0.013), (y + 0.088, 0.011)], "brass", sides=10)

        # 3. Rubber stamp + open red ink pad (centre)
        stx, stz = cx + 0.04, z_front - 0.24
        # Rubber stamp die base + wood mount + turned handle
        add_box(props, (stx - 0.052, y, stz - 0.032), (stx + 0.052, y + 0.010, stz + 0.032), "ink", bevel=0.002)
        add_box(props, (stx - 0.050, y + 0.010, stz - 0.030), (stx + 0.050, y + 0.026, stz + 0.030), "desk-top", bevel=0.004)
        add_lathe(
            props,
            stx,
            stz,
            [(y + 0.026, 0.014), (y + 0.065, 0.012), (y + 0.095, 0.024), (y + 0.118, 0.026), (y + 0.132, 0.012)],
            "desk",
            sides=12,
        )
        # Open ink pad tin beside the stamp
        ipx, ipz = cx - 0.14, z_front - 0.18
        add_box(props, (ipx - 0.065, y, ipz - 0.045), (ipx + 0.065, y + 0.018, ipz + 0.045), "plinth", bevel=0.003)
        add_box(props, (ipx - 0.054, y + 0.014, ipz - 0.036), (ipx + 0.054, y + 0.024, ipz + 0.036), "ink-pad", bevel=0.002)
        # Hinged open lid propped up at back of ink pad
        add_box(props, (ipx - 0.065, y + 0.016, ipz - 0.052), (ipx + 0.065, y + 0.092, ipz - 0.042), "plinth", bevel=0.003)

        # 4. Neat stack of blank official permit forms on the right side
        px, pz = cx + 0.78, z_front - 0.28
        for i in range(4):
            add_box(
                props,
                (px - 0.11, y + i * 0.008, pz - 0.08),
                (px + 0.11, y + (i + 1) * 0.008, pz + 0.08),
                "paper-warm" if i == 3 else "paper",
                bevel=0.001,
            )
        add_box(props, (px - 0.09, y + 0.032, pz - 0.065), (px + 0.09, y + 0.035, pz - 0.048), "green-door")

        props_obj = props.finish("permits-props")
        self.room.hotspot("permits-counter", counter_obj, props_obj, strict=False)

    # --- 6. Grand Mayor's Office Double Door (Right: `hit_mayors-door`) ----------------------

    def mayors_door(self) -> None:
        wall = self.wall
        x0, x1, h = MAYOR_X0, MAYOR_X1, MAYOR_H
        cx = 0.5 * (x0 + x1)

        # Grand gilt-trimmed architectural door surround, pediment & twin green-and-gilt doors
        body = self._begin()
        add_box(body, (x0 - 0.14, 0.0, wall), (x0, h + 0.16, wall + 0.12), "door-frame", bevel=0.008)
        add_box(body, (x1, 0.0, wall), (x1 + 0.14, h + 0.16, wall + 0.12), "door-frame", bevel=0.008)
        add_box(body, (x0 - 0.20, h, wall), (x1 + 0.20, h + 0.22, wall + 0.16), "door-frame", bevel=0.010)
        add_box(body, (x0 - 0.24, h + 0.20, wall + 0.02), (x1 + 0.24, h + 0.26, wall + 0.18), "gilt", bevel=0.005)
        # Brass MAYOR plaque proudly centred above the grand double doors!
        add_box(body, (cx - 0.46, h + 0.30, wall + 0.01), (cx + 0.46, h + 0.58, wall + 0.052), "brass", bevel=0.008)
        add_box(body, (cx - 0.41, h + 0.34, wall + 0.045), (cx + 0.41, h + 0.54, wall + 0.064), "plaque", bevel=0.004)
        self.room.sign("mayor-door-sign", "MAYOR", "gilt", 0.135, (cx, h + 0.44, wall + 0.068), spacing=1.30)

        # Left & right green-and-gilt panelled double doors
        for lx0, lx1, handle_x in ((x0 + 0.01, cx - 0.008, cx - 0.08), (cx + 0.008, x1 - 0.01, cx + 0.08)):
            add_box(body, (lx0, 0.01, wall + 0.02), (lx1, h - 0.01, wall + 0.08), "green-door", bevel=0.005)
            add_raised_panel(body, lx0 + 0.09, lx1 - 0.09, 0.24, 1.05, wall + 0.076, part_frame="door-panel", part_field="door-raised")
            add_raised_panel(body, lx0 + 0.09, lx1 - 0.09, 1.20, h - 0.16, wall + 0.076, part_frame="door-panel", part_field="door-raised")
            add_box(body, (lx0 + 0.07, 1.18, wall + 0.078), (lx1 - 0.07, 1.20, wall + 0.088), "gilt")
            add_box(body, (lx0 + 0.03, 0.02, wall + 0.076), (lx1 - 0.03, 0.18, wall + 0.088), "brass")
            add_box(body, (handle_x - 0.03, 0.96, wall + 0.08), (handle_x + 0.03, 1.18, wall + 0.096), "brass", bevel=0.004)
            add_lathe(body, handle_x, wall + 0.13, [(1.04, 0.022), (1.07, 0.030), (1.10, 0.022)], "gilt", sides=10)

        mayors_door_obj = body.finish("mayors-door")
        self.room.hotspot("mayors-door", mayors_door_obj, strict=False)
        self.room.leaf(mayors_door_obj, ("green-door",), proud=0.10, beyond="warm")


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("city-hall", COLOURS, content=DEFAULT_CONTENT)
    hall = CityHall(room)
    hall.build_all()
    room.camera()

    print(f"city-hall wall_z={hall.wall:.4f}")
    print(f"city-hall start={DEFAULT_CONTENT['start']}")
    print(f"city-hall walkable={DEFAULT_CONTENT['walkable']}")
    for hs in DEFAULT_CONTENT["hotspots"]:
        print(f"city-hall hotspot {hs['id']}: walkTo={hs['walkTo']}")

    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
