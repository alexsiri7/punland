"""The Burrow Library (`scene/burrow-library`): Punland's cozy subterranean warren library run by
Bunny Holly (Act 3, "down the rabbit hole"). Built as a closed earthen dome set:
- Root-framed dirt-arch exit & descending earthen stairs on the left (`hit_exit`, `hit_stairs`).
- Curved earthen bookshelves carved into the back dome wall packed with colourful angled books,
  a rolling wooden ladder, a hanging "BURROW LIBRARY" wooden plaque, and warm hanging amber glass
  lanterns (`lamp-amber` / `glass-warm` self-lit glow materials) (`hit_shelves`).
- Thick gnarled tree roots lacing organically across the domed earthen ceiling.
- Carved tree-stump librarian desk on the right with stacked books and a glowing green banker's
  lamp (`hit_desk`), plus an oak card-catalogue cabinet with brass drawer pulls (`hit_catalogue`).
- Compacted earthen flagstone floor + warm woven library rug (`floor`, flat at y = 0).

    blender -b --factory-startup --python art/blender/burrow-library.py -- \\
        --out frontend/public/models/scenes/burrow-library.glb \\
        [--previews docs/screenshots/blender/burrow-library]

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

# STYLE.md indie-dusk subterranean earth + warm lamplight palette
# Glow materials (`lamp-amber`, `glass-warm`, `bulb`, `exit-glow`) match look.ts GLOW_MATERIALS!
COLOURS = {
    # Subterranean earth dome & compacted burrow floor
    "earth-deep": "#362822",     # deep outer burrow shell & shadows
    "earth-wall": "#5D4538",     # warm clay-terracotta subterranean dome wall
    "earth-mid": "#725544",      # lighter carved earth ledges & alcove reveals
    "earth-floor": "#453730",    # compacted earthen floor base
    "flagstone-a": "#5C5256",    # warm slate burrow stepping stones
    "flagstone-b": "#4F484E",    # secondary stepping stones
    "moss": "#3E5A40",           # subtle damp moss tufts by the rabbit-hole stairs
    # Gnarled tree roots & warm library timber
    "root-dark": "#332219",      # thick overhead gnarled bark roots
    "root-mid": "#4E3424",       # secondary twisting roots & stump ribs
    "root-warm": "#6A4730",      # polished tree-stump tabletop & oak trim
    "shelf-wood": "#5C3C28",     # curved wooden bookcase shelves & ladder
    "shelf-back": "#2C1F1A",     # deep recessed alcove shadow behind books
    "cabinet-oak": "#69452D",    # vintage oak card-catalogue cabinet
    "cabinet-drawer": "#7E563A", # catalogue drawer faces
    "brass": "#C9A86A",          # drawer pulls, lantern chains & banker's lamp arm
    "sign-gold": "#E3C58A",      # carved sign lettering
    # Self-lit glowing lights (from look.ts GLOW_MATERIALS)
    "lamp-amber": "#F2BD6B",     # glowing amber hanging lantern glass
    "glass-warm": "#FFE3A0",     # bright lantern core
    "bulb": "#FFE8B0",           # glowing bulb inside green banker's lamp
    "exit-glow": "#C98A6C",      # dusk horizon glow at the top of the rabbit hole
    "dusk-sky": "#2E3A52",       # cool dusk twilight above the exit arch
    "banker-green": "#2E6F52",   # classic emerald-green banker's lamp shade
    "iron": "#26272E",           # lantern caps & desk inkwell
    # Books, rug & paper details (STYLE.md muted palette)
    "book-red": "#B84239",
    "book-teal": "#4E8D86",
    "book-violet": "#7C7298",
    "book-ochre": "#C99346",
    "book-green": "#3E5E44",
    "book-navy": "#384E6B",
    "paper": "#E6DBC4",
    "rug-red": "#8E3A34",
    "rug-gold": "#D4A85A",
    "rug-teal": "#3F6B66",
    "ink": "#221A17",
    "wood-ring": "#8A6242",
}

#: Fallback layout metadata used until Annie exports frontend/src/content/rooms/burrow-library.json.
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/burrow-library",
    "label": "PUNLAND · THE BURROW LIBRARY",
    "place": {"verb": "In", "name": "The Burrow Library"},
    "start": {"x": -2.15, "z": -0.55},
    "walkable": [
        {"x": -3.10, "z": -2.35},
        {"x": 2.35, "z": -2.35},
        {"x": 2.15, "z": -1.15},
        {"x": 3.30, "z": -0.85},
        {"x": 3.25, "z": 0.0},
        {"x": -3.20, "z": 0.0},
    ],
    "hotspots": [
        {"id": "exit", "target": {"node": "exit"}, "walkTo": {"x": -2.85, "z": -1.35}},
        {"id": "stairs", "target": {"node": "stairs"}, "walkTo": {"x": -2.75, "z": -1.35}},
        {"id": "shelves", "target": {"node": "shelves"}, "walkTo": {"x": -0.15, "z": -2.20}},
        {"id": "desk", "target": {"node": "desk"}, "walkTo": {"x": 1.85, "z": -1.35}},
        {"id": "catalogue", "target": {"node": "catalogue"}, "walkTo": {"x": 2.25, "z": -2.15}},
        # Preview placement for Bunny Holly behind the tree-stump librarian desk!
        {"id": "rabbit-librarian", "target": {"entity": "rabbit-librarian", "at": {"x": 3.05, "z": -2.02}}, "walkTo": {"x": 1.85, "z": -1.35}},
    ],
}

BACK_Z = -3.85
LEFT_X = -5.8
RIGHT_X = 5.8
CEIL_Y = 3.55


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
    facing: Point | None = None,
) -> None:
    slot = _slot(body, part)
    valid = [f for f in faces if f.is_valid]
    if recalc and valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)
    fvec = blender(facing) if facing is not None else None
    for f in valid:
        if fvec is not None:
            f.normal_update()
            if f.normal.dot(fvec) < 0:
                f.normal_flip()
        f.material_index = slot
        f.smooth = smooth


def add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = min(lo[0], hi[0]), min(lo[1], hi[1]), min(lo[2], hi[2])
    x1, y1, z1 = max(lo[0], hi[0]), max(lo[1], hi[1]), max(lo[2], hi[2])
    px, py, pz = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    ry, rz = math.radians(rot_y_deg), math.radians(rot_z_deg)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    def xf(x: float, y: float, z: float) -> Point:
        dx, dy, dz = x - px, y - py, z - pz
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
    sides: int = 14,
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth: bool = True,
    scale_z: float = 1.0,
    rib_amp: float = 0.0,
    rib_freq: int = 6,
) -> None:
    bm = body.bm
    rings = []
    for y, r in prof:
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            rr = r * (1.0 + rib_amp * math.cos(a * rib_freq))
            ring.append(bm.verts.new(blender((cx + rr * math.cos(a), y, cz + rr * scale_z * math.sin(a)))))
        rings.append(ring)
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_bottom:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_top:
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


class BurrowLibrary:
    """Cozy subterranean warren dome library beneath Punland."""

    def __init__(self, room: Room):
        self.room = room
        self.body = room.body()

    def build_all(self) -> None:
        self.floor_and_dome_shell()
        self.ceiling_roots()
        self.side_and_reverse_dressing()
        self.hanging_lanterns()
        self.body.finish("burrow-shell")

        self.rabbit_hole_exit_and_stairs()
        self.curved_bookshelves()
        self.stump_desk()
        self.card_catalogue()

    # --- 1. Closed subterranean dome shell, compacted earthen floor, flagstones & woven rug ---

    def floor_and_dome_shell(self) -> None:
        room, body = self.room, self.body
        # Flat contract `floor` at y = 0 covering walkable area cleanly (max_z <= FRONT)
        room.floor([(-5.2, BACK_Z - 0.1), (5.2, BACK_Z - 0.1), (5.2, FRONT), (-5.2, FRONT)], "earth-floor")
        # Front floor extension behind camera
        body.plate([(-5.8, 0.0, FRONT), (5.8, 0.0, FRONT), (5.8, 0.0, room.front + 0.2), (-5.8, 0.0, room.front + 0.2)], "earth-floor", UP)

        # Closed set outer box so close-ups & reverse shots show ZERO sky/void!
        room.shell(body, LEFT_X, RIGHT_X, BACK_Z - 0.80, CEIL_Y + 0.3, "earth-deep", floor="earth-deep", ceiling="earth-deep")

        # Curved subterranean earthen back wall & vaulted dome arch curving gently across the room!
        n_x = 12
        n_v = 7
        wall_rings = []
        for ix in range(n_x + 1):
            u = -1.0 + 2.0 * ix / n_x  # -1 .. +1
            x = u * 5.65
            # Curved warren wall bows cleanly behind the recessed bookshelves (z = -4.22 at center)
            # and hugs gently forward toward the sides (z = -2.92)
            z_base = -4.22 + 1.30 * (u * u)
            # Dome height peaks cleanly at center (y = 3.48) and curves down softly toward the sides (y = 2.63)
            y_arch = 3.48 - 0.85 * (u * u)
            col = []
            for iv in range(n_v + 1):
                t = iv / n_v  # 0 (floor) -> 1 (ceiling crown)
                y = t * y_arch
                dome_in = 0.44 * (t ** 2.8)
                col.append((x, y, z_base + dome_in))
            wall_rings.append(col)

        bm = body.bm
        vgrid = [[bm.verts.new(blender(p)) for p in col] for col in wall_rings]
        wfaces = []
        for ix in range(n_x):
            for iv in range(n_v):
                wfaces.append(bm.faces.new((vgrid[ix][iv], vgrid[ix + 1][iv], vgrid[ix + 1][iv + 1], vgrid[ix][iv + 1])))
        # Explicitly orient every back-dome quad toward +Z (into the room) so backface culling NEVER hides it!
        _paint(body, wfaces, "earth-wall", smooth=True, recalc=False, facing=(0.0, 0.0, 1.0))

        # Overhead curved earthen dome vault curving from the back dome rim forward past the camera
        vault_rows = []
        for zv, y_lift in (
            (-3.82, 0.00), (-2.30, 0.14), (-0.50, 0.18), (1.30, 0.08), (3.40, -0.15), (room.front, -0.25)
        ):
            row = []
            for ix in range(n_x + 1):
                u = -1.0 + 2.0 * ix / n_x
                x = u * 5.70
                y = 3.46 + y_lift - 0.88 * (u * u)
                row.append(bm.verts.new(blender((x, y, zv))))
            vault_rows.append(row)
        vfaces = []
        for iz_i in range(len(vault_rows) - 1):
            for ix in range(n_x):
                vfaces.append(bm.faces.new((vault_rows[iz_i][ix], vault_rows[iz_i + 1][ix], vault_rows[iz_i + 1][ix + 1], vault_rows[iz_i][ix + 1])))
        # Explicitly orient every ceiling vault quad downward (-Y, into the burrow)!
        _paint(body, vfaces, "earth-mid", smooth=True, recalc=False, facing=(0.0, -1.0, 0.0))

        # Subtle carved earthen wainscoting ledge curving along the lower wall base
        for ix in range(n_x):
            u0 = -1.0 + 2.0 * ix / n_x
            u1 = -1.0 + 2.0 * (ix + 1) / n_x
            x0, x1 = u0 * 5.4, u1 * 5.4
            z0 = -3.70 + 1.22 * (u0 * u0)
            z1 = -3.70 + 1.22 * (u1 * u1)
            add_tube(body, [(x0, 0.12, z0 + 0.06), (x1, 0.12, z1 + 0.06)], 0.13, "earth-mid", sides=6, smooth=False)

        # Worn burrow stepping flagstones across the compacted earthen floor (extending into reverse view)
        stones = [
            (-2.30, -1.25, 0.34, 0.24, "flagstone-a"),
            (-1.60, -1.05, 0.38, 0.26, "flagstone-b"),
            (-2.55, -0.50, 0.40, 0.28, "flagstone-b"),
            (-1.85, -0.25, 0.36, 0.24, "flagstone-a"),
            (1.10, -1.80, 0.36, 0.25, "flagstone-a"),
            (1.75, -1.35, 0.40, 0.28, "flagstone-b"),
            (1.30, -0.55, 0.38, 0.26, "flagstone-a"),
            (2.45, -0.45, 0.35, 0.25, "flagstone-b"),
            (-0.90, -2.05, 0.34, 0.22, "flagstone-b"),
            (0.45, -2.15, 0.38, 0.24, "flagstone-a"),
            # Forward stepping stones leading toward the reverse reading nook
            (-1.45, 0.95, 0.40, 0.28, "flagstone-a"),
            (-0.20, 1.35, 0.44, 0.30, "flagstone-b"),
            (1.25, 1.15, 0.38, 0.26, "flagstone-a"),
            (-2.10, 2.40, 0.42, 0.28, "flagstone-b"),
            (-0.65, 2.85, 0.45, 0.30, "flagstone-a"),
            (0.95, 2.65, 0.40, 0.28, "flagstone-b"),
            (2.35, 2.30, 0.38, 0.26, "flagstone-a"),
            (-1.20, 4.35, 0.44, 0.30, "flagstone-a"),
            (0.35, 4.65, 0.46, 0.32, "flagstone-b"),
            (1.90, 4.25, 0.40, 0.28, "flagstone-a"),
            (-0.40, 6.20, 0.48, 0.32, "flagstone-b"),
        ]
        for sx, sz, rx, rz, tone in stones:
            add_lathe(body, sx, sz, [(0.001, rx), (0.008, rx * 0.94)], tone, sides=7, smooth=False, scale_z=rz / rx)

        # Cozy concentric oval braided library rug in the reading center with scalloped outer trim!
        rcx, rcz = -0.25, -1.05
        add_lathe(body, rcx, rcz, [(0.001, 1.44), (0.007, 1.43)], "root-dark", sides=26, smooth=False, scale_z=0.66)
        add_lathe(body, rcx, rcz, [(0.002, 1.38), (0.011, 1.36)], "rug-red", sides=24, smooth=False, scale_z=0.66)
        add_lathe(body, rcx, rcz, [(0.011, 1.18), (0.014, 1.17)], "rug-gold", sides=24, smooth=False, scale_z=0.66)
        add_lathe(body, rcx, rcz, [(0.014, 1.06), (0.016, 1.05)], "rug-teal", sides=22, smooth=False, scale_z=0.66)
        add_lathe(body, rcx, rcz, [(0.016, 0.72), (0.0175, 0.71)], "rug-red", sides=20, smooth=False, scale_z=0.66)
        add_lathe(body, rcx, rcz, [(0.0175, 0.62), (0.019, 0.61)], "rug-gold", sides=18, smooth=False, scale_z=0.66)
        add_lathe(body, rcx, rcz, [(0.019, 0.48), (0.020, 0.47)], "rug-red", sides=16, smooth=False, scale_z=0.66)
        # Subtle woven radial fringe stitches along the rug rim
        for fi in range(18):
            a = 2 * math.pi * fi / 18
            fx = rcx + 1.44 * math.cos(a)
            fz = rcz + 1.44 * 0.66 * math.sin(a)
            add_box(body, (fx - 0.035, 0.002, fz - 0.018), (fx + 0.035, 0.008, fz + 0.018), "paper", rot_y_deg=-math.degrees(a))

    # --- 2. Thick gnarled tree roots lacing across the subterranean dome ceiling ---

    def ceiling_roots(self) -> None:
        body = self.body
        # Five sweeping organic primary ceiling roots arching dramatically across the dome!
        root_paths = [
            (
                [(-4.6, 2.25, -2.60), (-2.8, 2.95, -2.75), (-0.7, 3.34, -2.60), (1.4, 3.22, -2.55), (3.5, 2.82, -2.65), (5.0, 2.15, -2.35)],
                [0.16, 0.14, 0.12, 0.11, 0.13, 0.15],
                "root-dark",
            ),
            (
                [(-4.2, 2.55, -1.10), (-1.9, 3.28, -1.65), (0.3, 3.45, -2.15), (2.4, 3.12, -2.85), (4.2, 2.45, -3.05)],
                [0.13, 0.11, 0.095, 0.10, 0.13],
                "root-mid",
            ),
            (
                [(-2.35, 3.15, -2.90), (-2.42, 2.55, -3.15), (-2.30, 1.85, -3.28), (-2.42, 1.05, -3.32), (-2.32, 0.25, -3.22), (-2.20, 0.0, -3.00)],
                [0.12, 0.11, 0.095, 0.09, 0.10, 0.13],
                "root-dark",
            ),
            (
                [(2.35, 3.10, -2.88), (2.45, 2.45, -3.12), (2.34, 1.75, -3.25), (2.46, 0.95, -3.28), (2.38, 0.20, -3.18), (2.25, 0.0, -2.95)],
                [0.12, 0.105, 0.095, 0.09, 0.10, 0.125],
                "root-dark",
            ),
            (
                [(-1.8, 3.30, -2.40), (-0.4, 3.42, -1.45), (1.2, 3.36, -1.55), (2.9, 2.95, -1.25)],
                [0.08, 0.07, 0.065, 0.085],
                "root-warm",
            ),
            (
                [(-3.4, 2.85, -2.20), (-2.2, 3.12, -1.85), (-0.9, 3.28, -2.95)],
                [0.075, 0.065, 0.055],
                "root-mid",
            ),
            (
                [(0.8, 3.38, -2.80), (1.9, 3.18, -2.05), (3.4, 2.75, -1.95)],
                [0.07, 0.065, 0.075],
                "root-mid",
            ),
        ]
        for pts, rads, tone in root_paths:
            add_tube(body, pts, rads, tone, sides=8, smooth=True)

        # Repeating vaulted burrow timber/root ribs running all the way back to the front wall
        # so reverse.png and close-ups feel like a real vaulted underground warren!
        fz = self.room.front
        for z_rib, tone in ((0.4, "root-dark"), (2.8, "root-mid"), (5.4, "root-dark"), (fz - 0.35, "root-dark")):
            rib_pts = []
            for ix in range(9):
                u = -1.0 + 2.0 * ix / 8.0
                rx = u * 5.65
                ry = 3.25 - 0.88 * (u * u)
                rib_pts.append((rx, ry, z_rib))
            add_tube(body, rib_pts, [0.16, 0.14, 0.12, 0.11, 0.11, 0.11, 0.12, 0.14, 0.16], tone, sides=7, smooth=True)
            # Vertical root pillars anchoring each ceiling arch rib down to the burrow floor
            for sx in (-5.58, 5.58):
                add_tube(body, [(sx, 0.0, z_rib), (sx * 0.99, 1.25, z_rib), (sx, 2.40, z_rib)], [0.18, 0.14, 0.15], tone, sides=7, smooth=True)

    def side_and_reverse_dressing(self) -> None:
        """Dresses the side walls and the front wall behind cam_main (seen in closeup-rabbit-librarian
        and reverse.png) with recessed burrow bookshelves, a cozy reading nook (round oak table +
        stools), glowing amber wall lanterns, and a carved 'QUIET IN THE WARREN' plaque."""
        body = self.body
        fz = self.room.front
        book_tones = ("book-red", "book-teal", "book-violet", "book-ochre", "book-green", "book-navy", "paper")

        # Side-wall carved earthen wainscoting ledges & recessed wooden bookcases along right & left walls
        for sx, inward in ((LEFT_X + 0.04, 1.0), (RIGHT_X - 0.04, -1.0)):
            x0, x1 = (sx, sx + 0.16) if inward > 0 else (sx - 0.16, sx)
            add_box(body, (x0, 0.0, -2.6), (x1, 0.22, fz), "earth-mid")
            # Built-in wooden side bookcase mid-room + glowing wall lantern
            bx0, bx1 = (sx, sx + 0.34) if inward > 0 else (sx - 0.34, sx)
            add_box(body, (bx0, 0.0, 1.05), (bx1, 2.05, 2.55), "shelf-wood")
            add_box(body, (bx0, 0.14, 1.15), (bx1, 1.92, 2.45), "shelf-back")
            for ti in range(4):
                sy = 0.22 + ti * 0.42
                add_box(body, (bx0, sy, 1.12), (bx1, sy + 0.04, 2.48), "root-warm")
                for bi in range(8):
                    bz = 1.22 + bi * 0.15
                    bh = 0.22 + 0.06 * ((bi * 3 + ti) % 3)
                    tx0 = sx + 0.08 if inward > 0 else sx - 0.30
                    tx1 = sx + 0.30 if inward > 0 else sx - 0.08
                    add_box(body, (tx0, sy + 0.04, bz), (tx1, sy + 0.04 + bh, bz + 0.11), book_tones[(bi + ti) % len(book_tones)])
            # Warm wall lantern beside the side bookcase
            lx = sx + inward * 0.24
            add_lathe(body, lx, 3.35, [(1.65, 0.08), (1.76, 0.11), (1.88, 0.08)], "lamp-amber", sides=8)
            add_lathe(body, lx, 3.35, [(1.88, 0.11), (1.94, 0.04)], "iron", sides=8)

        # Front wall (facing -Z toward reverse.png): warm earthen wall face, arched wooden reading
        # bookcase, 'QUIET IN THE WARREN' carved plaque, flanking amber lanterns & reading table!
        add_box(body, (LEFT_X, 0.0, fz - 0.10), (RIGHT_X, 0.22, fz), "earth-mid")
        # Three built-in wooden alcoves along the reverse wall (center grand + two flanks)
        for cx_r, w_r, h_r, n_t in ((-2.75, 1.45, 2.15, 4), (0.0, 2.10, 2.38, 5), (2.75, 1.45, 2.15, 4)):
            hw = w_r * 0.5
            # Open-front bookcase carcass: left jamb, right jamb, base plinth, back recess & crown
            add_box(body, (cx_r - hw - 0.08, 0.0, fz - 0.38), (cx_r - hw, h_r + 0.06, fz), "shelf-wood")
            add_box(body, (cx_r + hw, 0.0, fz - 0.38), (cx_r + hw + 0.08, h_r + 0.06, fz), "shelf-wood")
            add_box(body, (cx_r - hw - 0.08, 0.0, fz - 0.38), (cx_r + hw + 0.08, 0.18, fz), "shelf-wood")
            add_box(body, (cx_r - hw, 0.16, fz - 0.08), (cx_r + hw, h_r, fz - 0.02), "shelf-back")
            add_box(body, (cx_r - hw - 0.12, h_r + 0.04, fz - 0.44), (cx_r + hw + 0.12, h_r + 0.15, fz), "root-mid")
            tier_h = (h_r - 0.22) / n_t
            for ti in range(n_t):
                sy = 0.18 + ti * tier_h
                add_box(body, (cx_r - hw, sy, fz - 0.36), (cx_r + hw, sy + 0.04, fz - 0.04), "root-warm")
                bx = cx_r - hw + 0.08
                idx_b = ti * 5
                while bx < cx_r + hw - 0.12:
                    bw = 0.07 + 0.03 * (idx_b % 3)
                    bh = min(tier_h - 0.08, 0.22 + 0.07 * (idx_b % 3))
                    add_box(body, (bx, sy + 0.04, fz - 0.33), (bx + bw, sy + 0.04 + bh, fz - 0.10), book_tones[idx_b % len(book_tones)])
                    bx += bw + 0.025
                    idx_b += 1

        # Carved wooden library motto plaque over the center reverse bookcase
        add_box(body, (-1.35, 2.54, fz - 0.22), (1.35, 3.00, fz - 0.04), "root-dark")
        add_box(body, (-1.28, 2.60, fz - 0.24), (1.28, 2.94, fz - 0.14), "shelf-wood")
        self.room.sign("burrow-front-title", "QUIET IN THE WARREN", "sign-gold", 0.145, (0.0, 2.81, fz - 0.255), turn=(0.0, 180.0, 0.0), spacing=1.08)
        self.room.sign("burrow-front-sub", "NO CHEWING THE SPINES", "paper", 0.085, (0.0, 2.66, fz - 0.255), turn=(0.0, 180.0, 0.0), spacing=1.08)

        # Two warm glowing amber wall lanterns flanking the center reverse bookcase
        for lx in (-1.52, 1.52):
            add_tube(body, [(lx, 2.15, fz - 0.04), (lx, 2.15, fz - 0.34)], 0.018, "iron", sides=6)
            add_lathe(body, lx, fz - 0.34, [(1.84, 0.09), (1.96, 0.125), (2.10, 0.09)], "lamp-amber", sides=10)
            add_lathe(body, lx, fz - 0.34, [(1.90, 0.055), (2.02, 0.068)], "glass-warm", sides=8)
            add_lathe(body, lx, fz - 0.34, [(2.10, 0.125), (2.17, 0.045)], "iron", sides=10)

        # Cozy round oak reading table, open book, warm reading candle & two wooden stools near front wall
        tx, tz = 0.0, fz - 1.55
        add_lathe(body, tx, tz, [(0.0, 0.34), (0.08, 0.14), (0.68, 0.11), (0.72, 0.28)], "root-dark", sides=12)
        add_lathe(body, tx, tz, [(0.72, 0.72), (0.77, 0.74), (0.79, 0.70)], "root-warm", sides=16)
        add_box(body, (tx - 0.24, 0.79, tz - 0.16), (tx + 0.16, 0.825, tz + 0.14), "paper", rot_y_deg=12.0)
        add_lathe(body, tx + 0.32, tz - 0.08, [(0.79, 0.06), (0.83, 0.04), (0.95, 0.032)], "paper", sides=8)
        add_lathe(body, tx + 0.32, tz - 0.08, [(0.95, 0.025), (1.02, 0.015)], "glass-warm", sides=8)
        for st_x in (-1.05, 1.05):
            add_lathe(body, st_x, tz, [(0.0, 0.18), (0.05, 0.12), (0.44, 0.10)], "root-mid", sides=10)
            add_lathe(body, st_x, tz, [(0.44, 0.24), (0.49, 0.25)], "root-warm", sides=12)

    # --- 3. Warm hanging amber glass lanterns suspended from ceiling roots ---

    def hanging_lanterns(self) -> None:
        body = self.body
        # Four glowing amber glass lanterns flanking the BURROW LIBRARY sign symmetrically (ZERO occlusion!)
        lantern_specs = [
            (-2.15, 2.46, -2.85, 3.05),  # left over stairs/shelves transition
            (-1.02, 2.66, -3.00, 3.32),  # flanking left of BURROW LIBRARY sign
            (1.02,  2.66, -3.00, 3.32),  # flanking right of BURROW LIBRARY sign
            (2.25,  2.46, -2.85, 3.05),  # right over shelves/catalogue transition
        ]
        for lx, ly, lz, y_ceil in lantern_specs:
            # Brass suspension chain/rod up to ceiling root
            add_tube(body, [(lx, ly + 0.22, lz), (lx, y_ceil, lz)], 0.008, "brass", sides=6)
            # Dark iron lantern cap & bottom finial
            add_lathe(body, lx, lz, [(ly + 0.16, 0.115), (ly + 0.21, 0.055), (ly + 0.24, 0.025)], "iron", sides=10)
            add_lathe(body, lx, lz, [(ly - 0.15, 0.020), (ly - 0.11, 0.085), (ly - 0.09, 0.098)], "iron", sides=10)
            # Glowing amber glass lantern globe (`lamp-amber` + `glass-warm` self-lit in look.ts!)
            add_lathe(
                body, lx, lz,
                [(ly - 0.09, 0.088), (ly - 0.02, 0.118), (ly + 0.08, 0.115), (ly + 0.16, 0.085)],
                "lamp-amber", sides=10, smooth=True,
            )
            add_lathe(
                body, lx, lz,
                [(ly - 0.04, 0.052), (ly + 0.04, 0.068), (ly + 0.11, 0.045)],
                "glass-warm", sides=8, smooth=True,
            )
            # Four slim iron vertical lantern ribs
            for k in range(4):
                a = math.radians(k * 90.0 + 45.0)
                rx, rz = lx + 0.118 * math.cos(a), lz + 0.118 * math.sin(a)
                add_tube(body, [(rx, ly - 0.09, rz), (rx, ly + 0.16, rz)], 0.007, "iron", sides=5)

    # --- 4. Left side: Root-framed dirt-arch exit (`hit_exit`) & descending earthen stairs (`hit_stairs`) ---

    def rabbit_hole_exit_and_stairs(self) -> None:
        # A) Root-framed earthen arch tunnel mouth & layered dusk Punland view outside (`hit_exit`)
        ex = self.room.body()
        ax, az = -3.72, -2.25
        arch_rx, arch_ry = 0.78, 1.18
        arch_cy = 0.92  # top of arch at y = 2.10 m!
        # Deep arched tunnel surround receding up toward Punland surface (curved arch barrel — NO
        # protruding rectangular posts sticking above the root arch!)
        arch_pts = []
        for i in range(15):
            a = math.radians(-10.0 + 200.0 * i / 14)
            px = ax + arch_rx * math.cos(a)
            py = max(0.0, arch_cy + arch_ry * math.sin(a))
            pz = az + 0.35 * (px - ax)
            arch_pts.append((px, py, pz))
        # Curved dark earthen tunnel barrel lining the arch cleanly behind the roots
        bm = ex.bm
        front_ring = [bm.verts.new(blender(p)) for p in arch_pts]
        back_ring = [bm.verts.new(blender((p[0] - 0.16, p[1] + 0.04, p[2] - 0.56))) for p in arch_pts]
        t_faces = []
        for i in range(len(arch_pts) - 1):
            t_faces.append(bm.faces.new((front_ring[i], back_ring[i], back_ring[i + 1], front_ring[i + 1])))
        _paint(ex, t_faces, "earth-deep", smooth=True, recalc=False, facing=(0.0, -0.3, 1.0))

        # Thick gnarled framing roots wrapping organically all around the dirt arch!
        add_tube(ex, arch_pts, 0.135, "root-dark", sides=8, smooth=True)
        outer_pts = [(p[0] - 0.07, p[1] + 0.07, p[2] + 0.06) for p in arch_pts]
        add_tube(ex, outer_pts, 0.085, "root-mid", sides=7, smooth=True)
        # Moss tufts grounded cleanly at the foot of the arch roots (none floating mid-air!)
        for mx, my, mz in ((-4.38, 0.04, -2.42), (-3.02, 0.04, -1.94), (-4.42, 0.24, -2.35)):
            add_lathe(ex, mx, mz, [(my, 0.15), (my + 0.06, 0.11), (my + 0.10, 0.05)], "moss", sides=8)

        # Layered dusk twilight & Punland hillside/rooftop silhouette peeking through the rabbit hole!
        # Keep the backdrop neatly bounded INSIDE the arch curve so nothing sticks out past the roots.
        add_box(ex, (ax - 0.62, 0.70, az - 0.72), (ax + 0.56, 1.98, az - 0.64), "dusk-sky", rot_y_deg=20.0, pivot=(ax, 1.2, az))
        add_box(ex, (ax - 0.62, 0.70, az - 0.65), (ax + 0.56, 1.38, az - 0.58), "exit-glow", rot_y_deg=20.0, pivot=(ax, 1.2, az))
        # Depth-ramp Punland rooftops & glowing dusk window outside the burrow
        add_box(ex, (ax - 0.50, 0.85, az - 0.57), (ax - 0.12, 1.50, az - 0.51), "depth-2", rot_y_deg=20.0, pivot=(ax, 1.2, az))
        add_box(ex, (ax + 0.02, 0.85, az - 0.57), (ax + 0.44, 1.62, az - 0.51), "depth-1", rot_y_deg=20.0, pivot=(ax, 1.2, az))
        add_box(ex, (ax + 0.14, 1.28, az - 0.51), (ax + 0.24, 1.40, az - 0.48), "glass-warm", rot_y_deg=20.0, pivot=(ax, 1.2, az))
        add_box(ex, (ax - 0.34, 1.22, az - 0.51), (ax - 0.24, 1.32, az - 0.48), "lamp-amber", rot_y_deg=20.0, pivot=(ax, 1.2, az))
        # Rolling mossy hillside crest at the mouth of the rabbit hole
        add_lathe(ex, ax - 0.22, az - 0.46, [(0.82, 0.38), (0.98, 0.24), (1.06, 0.08)], "moss", sides=10, scale_z=0.35)
        add_lathe(ex, ax + 0.24, az - 0.46, [(0.82, 0.34), (0.94, 0.20), (1.01, 0.06)], "moss", sides=10, scale_z=0.35)

        self.room.hotspot("exit", ex.finish("rabbit-hole-exit"), strict=False)

        # B) Descending dirt-and-timber burrow stairs curving down onto the library floor (`hit_stairs`)
        st = self.room.body()
        # 5 wide curved timber-edged earthen steps descending from the rabbit-hole arch down to y = 0
        # Positioned cleanly outside the walkable polygon (x <= -3.15, z <= -1.35)
        for i in range(5):
            # i=0 is top step inside arch, i=4 is lowest step meeting floor
            y0 = (4 - i) * 0.16
            y1 = y0 + 0.16
            sx_c = -3.80 + i * 0.20
            sz_c = -2.35 + i * 0.24
            sw = 0.62 + i * 0.04
            add_box(st, (sx_c - sw, 0.0, sz_c - 0.18), (sx_c + sw, y1 - 0.025, sz_c + 0.18), "earth-mid", rot_y_deg=22.0, pivot=(sx_c, y0, sz_c))
            # Polished log timber front nosing edge on each step!
            add_box(st, (sx_c - sw - 0.02, y1 - 0.035, sz_c + 0.13), (sx_c + sw + 0.02, y1 + 0.008, sz_c + 0.20), "root-warm", rot_y_deg=22.0, pivot=(sx_c, y0, sz_c))
        # Organic twisted root handrail post beside the lower steps
        add_tube(st, [(-2.95, 0.0, -1.45), (-3.02, 0.55, -1.52), (-3.15, 0.92, -1.68), (-3.55, 1.38, -2.05)], [0.060, 0.050, 0.045, 0.048], "root-mid", sides=7)
        self.room.hotspot("stairs", st.finish("burrow-stairs"), strict=False)

    # --- 5. Back wall: Curved earthen bookshelves packed with colourful books (`hit_shelves`) ---

    def curved_bookshelves(self) -> None:
        sh = self.room.body()
        # Three curved bookshelf alcoves carved into the back earthen dome (left, center-tall, right)
        alcoves = [
            (-1.55, -3.48, 12.0, 1.18, 2.32, 5),   # left curved alcove
            (0.00,  -3.68,  0.0, 1.48, 2.68, 6),   # grand tall center alcove
            (1.55,  -3.48,-12.0, 1.18, 2.32, 5),   # right curved alcove
        ]
        book_tones = ("book-red", "book-teal", "book-violet", "book-ochre", "book-green", "book-navy", "paper")
        b_seed = 0

        for cx, cz, yaw, width, height, n_tiers in alcoves:
            hw = width * 0.5
            piv = (cx, 0.0, cz)
            # Deep dark shadow backing recess carved into earth
            add_box(sh, (cx - hw, 0.14, cz - 0.24), (cx + hw, height, cz - 0.02), "shelf-back", rot_y_deg=yaw, pivot=piv)
            # Chunky carved timber side jambs & arched timber top hood
            add_box(sh, (cx - hw - 0.07, 0.0, cz - 0.14), (cx - hw + 0.02, height + 0.08, cz + 0.16), "shelf-wood", rot_y_deg=yaw, pivot=piv)
            add_box(sh, (cx + hw - 0.02, 0.0, cz - 0.14), (cx + hw + 0.07, height + 0.08, cz + 0.16), "shelf-wood", rot_y_deg=yaw, pivot=piv)
            add_box(sh, (cx - hw - 0.10, height, cz - 0.14), (cx + hw + 0.10, height + 0.12, cz + 0.20), "root-mid", rot_y_deg=yaw, pivot=piv)
            add_box(sh, (cx - hw - 0.13, height + 0.11, cz - 0.14), (cx + hw + 0.13, height + 0.16, cz + 0.23), "root-warm", rot_y_deg=yaw, pivot=piv)
            # Brass section nameplate centred on the top frieze of each bookcase
            add_box(sh, (cx - 0.22, height + 0.02, cz + 0.19), (cx + 0.22, height + 0.095, cz + 0.22), "brass", rot_y_deg=yaw, pivot=piv)
            # Base earthen plinth
            add_box(sh, (cx - hw - 0.06, 0.0, cz - 0.12), (cx + hw + 0.06, 0.16, cz + 0.18), "shelf-wood", rot_y_deg=yaw, pivot=piv)

            # Horizontal shelves + packed rows of colourful books (with gold spine bands & leaning tomes!)
            tier_h = (height - 0.22) / n_tiers
            for ti in range(n_tiers):
                sy = 0.16 + ti * tier_h
                add_box(sh, (cx - hw, sy, cz - 0.22), (cx + hw, sy + 0.040, cz + 0.14), "shelf-wood", rot_y_deg=yaw, pivot=piv)
                add_box(sh, (cx - hw, sy + 0.028, cz + 0.12), (cx + hw, sy + 0.046, cz + 0.155), "root-warm", rot_y_deg=yaw, pivot=piv)

                # Pack books across the shelf width
                bx = cx - hw + 0.05
                while bx < cx + hw - 0.09:
                    b_seed += 1
                    # Occasional small gap or leaning book!
                    if (b_seed % 11) == 0:
                        bx += 0.055
                        continue
                    bw = 0.048 + 0.022 * ((b_seed * 7) % 3)
                    bh = min(tier_h - 0.065, 0.20 + 0.085 * ((b_seed * 5) % 4) / 3.0)
                    bd = 0.18 + 0.04 * (b_seed % 2)
                    tone = book_tones[(b_seed * 3 + ti) % len(book_tones)]
                    tilt = 12.0 if (b_seed % 9 == 0 and bx + bw < cx + hw - 0.13) else 0.0
                    # Rotate book into alcove yaw!
                    rad = math.radians(yaw)
                    dx = (bx + bw * 0.5) - cx
                    wx = cx + dx * math.cos(rad)
                    wz = cz - dx * math.sin(rad)
                    add_box(
                        sh,
                        (wx - bw * 0.5, sy + 0.040, wz - bd * 0.5 + 0.02),
                        (wx + bw * 0.5, sy + 0.040 + bh, wz + bd * 0.5 + 0.02),
                        tone,
                        rot_y_deg=yaw,
                        rot_z_deg=tilt,
                        pivot=(wx, sy + 0.040, wz + 0.02),
                    )
                    # Gold spine band on every 3rd hardcover volume for crisp toon detail
                    if b_seed % 3 == 0 and tilt == 0.0:
                        add_box(
                            sh,
                            (wx - bw * 0.48, sy + 0.040 + bh * 0.70, wz + bd * 0.5 + 0.014),
                            (wx + bw * 0.48, sy + 0.040 + bh * 0.78, wz + bd * 0.5 + 0.028),
                            "sign-gold",
                            rot_y_deg=yaw,
                            pivot=(wx, sy + 0.040, wz + 0.02),
                        )
                    bx += bw + (0.022 if tilt > 0 else 0.008)

        # Vintage wooden rolling library ladder leaning against the left side of the grand center shelf!
        lx0, lx1 = -0.66, -0.26
        z_bot, z_top = -3.10, -3.48
        for rail_x in (lx0, lx1):
            add_tube(sh, [(rail_x, 0.0, z_bot), (rail_x, 2.52, z_top)], 0.024, "root-warm", sides=6)
        for k in range(7):
            u = (k + 0.6) / 7.5
            ry = u * 2.45
            rz = z_bot + (z_top - z_bot) * u
            add_box(sh, (lx0, ry - 0.014, rz - 0.028), (lx1, ry + 0.014, rz + 0.028), "shelf-wood")

        # Brass ladder rail bar spanning above the center shelves + wooden "BURROW LIBRARY" hanging plaque!
        add_tube(sh, [(-1.85, 2.56, -3.30), (0.0, 2.58, -3.50), (1.85, 2.56, -3.30)], 0.016, "brass", sides=6)
        add_box(sh, (-0.74, 2.74, -3.56), (0.74, 3.04, -3.46), "root-dark")
        add_box(sh, (-0.69, 2.78, -3.50), (0.69, 3.00, -3.44), "shelf-wood")
        sign_lib = self.room.sign("burrow-sign", "BURROW LIBRARY", "sign-gold", 0.145, (0.0, 2.89, -3.42), spacing=1.10)

        self.room.hotspot("shelves", sh.finish("burrow-shelves"), sign_lib, strict=False)

    # --- 6. Right side: Tree-stump librarian desk & green banker's lamp (`hit_desk`) ---

    def stump_desk(self) -> None:
        dk = self.room.body()
        # Massive gnarled carved tree-stump librarian desk on the right (x=2.3..3.7, z=-1.75..-1.05)
        # Waist-height (y = 0.86 m) so Bunny Holly stands clearly visible behind it at (2.95, -2.05)!
        dx, dz = 2.95, -1.36
        y_top = 0.86
        # Fluted/ribbed gnarled oak stump body widening into buttress roots at floor y = 0
        stump_prof = [
            (0.00, 0.78),
            (0.10, 0.68),
            (0.28, 0.58),
            (0.62, 0.56),
            (0.80, 0.60),
        ]
        add_lathe(dk, dx, dz, stump_prof, "root-dark", sides=18, scale_z=0.58, rib_amp=0.075, rib_freq=7)
        # Carved root buttress toes gripping the burrow floor around the front of the stump
        for deg in (-140, -105, -65, -25, 20, 155):
            a = math.radians(deg)
            rx0, rz0 = dx + 0.55 * math.cos(a), dz + 0.34 * math.sin(a)
            rx1, rz1 = dx + 0.88 * math.cos(a), dz + 0.52 * math.sin(a)
            add_tube(dk, [(rx0, 0.24, rz0), (0.5 * (rx0 + rx1), 0.09, 0.5 * (rz0 + rz1)), (rx1, 0.02, rz1)], [0.09, 0.07, 0.035], "root-mid", sides=6)

        # Thick polished wood-ring slab tabletop resting on top of the stump (y = 0.80 .. 0.885)
        add_lathe(dk, dx, dz, [(0.80, 0.72), (0.86, 0.74), (0.88, 0.70)], "root-mid", sides=18, scale_z=0.60, rib_amp=0.03, rib_freq=5)
        add_lathe(dk, dx, dz, [(0.875, 0.66), (0.885, 0.65)], "root-warm", sides=18, scale_z=0.59)
        # Subtle concentric tree growth rings carved onto the polished stump desk surface
        add_lathe(dk, dx, dz, [(0.884, 0.50), (0.887, 0.49)], "wood-ring", sides=16, scale_z=0.58)
        add_lathe(dk, dx, dz, [(0.886, 0.34), (0.889, 0.33)], "root-warm", sides=16, scale_z=0.58)

        # Classic sculpted emerald-green BANKER'S LAMP on the RIGHT side of the desk so Bunny Holly's
        # face is 100% unobstructed in closeup-rabbit-librarian.png (sightline comes from the left)!
        lx, lz = dx + 0.44, dz + 0.04
        add_lathe(dk, lx, lz, [(0.885, 0.088), (0.905, 0.082), (0.925, 0.056), (0.940, 0.028)], "brass", sides=12)
        add_tube(dk, [(lx, 0.935, lz), (lx + 0.02, 1.12, lz - 0.03), (lx - 0.01, 1.21, lz + 0.01)], [0.014, 0.012, 0.011], "brass", sides=8)
        # Sculpted faceted arch banker's lamp hood (curved emerald glass trough, NOT a raw cube!)
        shade_pts = []
        for si in range(7):
            a = math.radians(-15.0 + 210.0 * si / 6.0)
            shade_pts.append((lx - 0.01, 1.17 + 0.068 * math.sin(a), lz + 0.02 + 0.068 * math.cos(a)))
        # Extrude the emerald glass hood along X with brass end-caps
        bm_d = dk.bm
        s_l = [bm_d.verts.new(blender((p[0] - 0.12, p[1], p[2]))) for p in shade_pts]
        s_r = [bm_d.verts.new(blender((p[0] + 0.12, p[1], p[2]))) for p in shade_pts]
        sh_faces = []
        for si in range(len(shade_pts) - 1):
            sh_faces.append(bm_d.faces.new((s_l[si], s_r[si], s_r[si + 1], s_l[si + 1])))
        _paint(dk, sh_faces, "banker-green", smooth=True, recalc=False, facing=(0.0, 1.0, 0.4))
        for cap_x in (lx - 0.13, lx + 0.11):
            add_box(dk, (cap_x - 0.012, 1.16, lz - 0.045), (cap_x + 0.012, 1.235, lz + 0.085), "brass")
        # Warm glowing bulb tucked underneath the emerald shade (`bulb` is self-lit in look.ts!)
        add_lathe(dk, lx - 0.01, lz + 0.02, [(1.13, 0.028), (1.16, 0.042), (1.19, 0.030)], "bulb", sides=10)
        # Brass pull-chain & tassel dangling beside the stem
        add_tube(dk, [(lx - 0.05, 1.16, lz + 0.02), (lx - 0.05, 1.04, lz + 0.025)], 0.004, "brass", sides=5)
        add_lathe(dk, lx - 0.05, lz + 0.025, [(1.015, 0.012), (1.040, 0.006)], "brass", sides=6)

        # Stacked overdue library books on the left side of the desk (low, keeping sightline clean!)
        add_box(dk, (dx - 0.46, 0.888, dz - 0.08), (dx - 0.18, 0.934, dz + 0.12), "book-red", rot_y_deg=-10.0)
        add_box(dk, (dx - 0.44, 0.934, dz - 0.06), (dx - 0.20, 0.976, dz + 0.10), "book-teal", rot_y_deg=8.0)
        add_box(dk, (dx - 0.42, 0.976, dz - 0.04), (dx - 0.22, 1.010, dz + 0.08), "book-ochre", rot_y_deg=-4.0)
        # Open ruled cream library ledger, brass bell & iron inkwell with white feather quill!
        add_box(dk, (dx - 0.13, 0.888, dz - 0.11), (dx + 0.15, 0.908, dz + 0.11), "paper", rot_y_deg=-3.0)
        for li in range(4):
            add_box(dk, (dx - 0.10, 0.908, dz - 0.07 + li * 0.045), (dx + 0.12, 0.912, dz - 0.06 + li * 0.045), "ink", rot_y_deg=-3.0)
        # Brass service bell
        add_lathe(dk, dx - 0.16, dz + 0.20, [(0.888, 0.055), (0.910, 0.048), (0.942, 0.026), (0.955, 0.010)], "brass", sides=10)
        # Inkwell & curved feather quill
        add_lathe(dk, dx + 0.18, dz + 0.16, [(0.888, 0.030), (0.928, 0.024), (0.948, 0.015)], "iron", sides=8)
        add_tube(dk, [(dx + 0.18, 0.93, dz + 0.16), (dx + 0.23, 1.05, dz + 0.14), (dx + 0.28, 1.14, dz + 0.11)], [0.005, 0.014, 0.004], "paper", sides=5)

        self.room.hotspot("desk", dk.finish("stump-desk"), strict=False)

    # --- 7. Right rear: Oak card-catalogue cabinet with brass drawer pulls (`hit_catalogue`) ---

    def card_catalogue(self) -> None:
        cat = self.room.body()
        cx, cz = 3.95, -2.55
        yaw = -24.0
        piv = (cx, 0.0, cz)
        # Sturdy tapered oak cabinet legs (y = 0.0 .. 0.48) + main drawer chest (y = 0.48 .. 1.62)
        for sx in (-0.42, 0.42):
            for sz in (-0.22, 0.22):
                add_box(cat, (cx + sx - 0.04, 0.0, cz + sz - 0.04), (cx + sx + 0.04, 0.50, cz + sz + 0.04), "root-dark", rot_y_deg=yaw, pivot=piv)
        # Cabinet body & moulded top cornice
        add_box(cat, (cx - 0.50, 0.48, cz - 0.28), (cx + 0.50, 1.62, cz + 0.28), "cabinet-oak", rot_y_deg=yaw, pivot=piv)
        add_box(cat, (cx - 0.55, 1.60, cz - 0.32), (cx + 0.55, 1.69, cz + 0.32), "root-mid", rot_y_deg=yaw, pivot=piv)

        # 4 columns x 4 rows = 16 vintage oak index-card drawers with brass label plates & pulls!
        # Drawer (row=2, col=1) is pulled partway open with cream index cards peeking out!
        for row in range(4):
            dy0 = 0.54 + row * 0.255
            dy1 = dy0 + 0.220
            for col in range(4):
                dx0 = cx - 0.44 + col * 0.225
                dx1 = dx0 + 0.200
                is_open = (row == 2 and col == 1)
                pull_z = 0.14 if is_open else 0.0
                add_box(cat, (dx0, dy0, cz + 0.25), (dx1, dy1, cz + 0.31 + pull_z), "cabinet-drawer", rot_y_deg=yaw, pivot=piv)
                # Brass label frame & pull handle on each drawer face
                dmx = 0.5 * (dx0 + dx1)
                dmy = 0.5 * (dy0 + dy1)
                add_box(cat, (dmx - 0.052, dmy + 0.015, cz + 0.305 + pull_z), (dmx + 0.052, dmy + 0.062, cz + 0.322 + pull_z), "brass", rot_y_deg=yaw, pivot=piv)
                add_box(cat, (dmx - 0.038, dmy + 0.025, cz + 0.318 + pull_z), (dmx + 0.038, dmy + 0.052, cz + 0.326 + pull_z), "paper", rot_y_deg=yaw, pivot=piv)
                add_box(cat, (dmx - 0.034, dmy - 0.048, cz + 0.305 + pull_z), (dmx + 0.034, dmy - 0.024, cz + 0.334 + pull_z), "brass", rot_y_deg=yaw, pivot=piv)
                if is_open:
                    # Stacked cream index cards standing inside the pulled-open drawer!
                    add_box(cat, (dx0 + 0.018, dy0 + 0.03, cz + 0.27), (dx1 - 0.018, dy1 + 0.035, cz + 0.41), "paper", rot_y_deg=yaw, pivot=piv)

        # Small framed brass sign on top of catalogue cabinet
        add_box(cat, (cx - 0.36, 1.69, cz - 0.04), (cx + 0.36, 1.92, cz + 0.04), "root-dark", rot_y_deg=yaw, pivot=piv)
        sign_cat = self.room.sign(
            "catalogue-sign", "CATALOGUE", "sign-gold", 0.105,
            (cx - 0.03, 1.805, cz + 0.06), turn=(0.0, yaw, 0.0), spacing=1.06,
        )
        self.room.hotspot("catalogue", cat.finish("card-catalogue"), sign_cat, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("burrow-library", COLOURS, content=DEFAULT_CONTENT)
    lib = BurrowLibrary(room)
    lib.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
