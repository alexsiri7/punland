"""The back alley (`scene/alley`): the narrow alley behind The Three Crows at night, where Paws
runs at the end of Act 2 (the bartender stops him at the basement steps, gives him the glasses and
tells him to run), catches his breath and goes online to find out what happened. Act 3 starts here.

Layout (in metres, one fixed 1280 x 640 view through `cam_main`, floor at y = 0; the content's
floor is x -4.2..4.2, z -2.6..0):
- Left: an old brick arch in the back wall with a plank yard gate, KEEP CLEAR painted on it,
  warm street light leaking over and under it (`hit_door`, `leaf_door`, `spawn_door`): the way
  out to the street. Through the arch's head, the lit High Street and a lamp post.
- Left-centre: the pub's iron fire escape, a landing under a first-floor window, its drop ladder
  hanging down and its stair climbing out of frame, with beer kegs and crates of empties under it.
- Centre: gig posters peeling off the brick (`hit_poster`): THE HOLDING PEN, OPEN MIC and BAND
  WANTED, one corner curling off the wall, old scraps and a spray-teal tag round them.
- Centre-right: the pub's green side door on a stone step (STAFF ONLY), under a caged bulkhead
  lamp on a gooseneck bracket (`hit_lamp`) throwing a warm pool down the wall and on the cobbles.
- Right: a bin bay recessed into the wall: two wheelie bins, a dented dustbin with a fish
  skeleton on its lid, bin bags and a flattened box (`hit_bins`), under the kitchen's lit, barred
  window and extractor.
- Wet cobbles everywhere, with a central gutter and drain, puddles holding the sky and the lamp.
- Closed set (#232): the opposite building's brick wall behind `cam_main` and both side walls,
  dressed, so the reverse view shows no void.

    blender -b --factory-startup --python art/blender/alley.py -- \\
        --out frontend/public/models/scenes/alley.glb \\
        [--previews docs/screenshots/blender/alley]

Built from scratch every run, in glTF axes, metres, through `cam_main` (lib/scene.py).
"""

import math
import os
import random
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.scene import FRONT, UP, Room

# Indie-dusk night palette (docs/design/STYLE.md): cool violet-grey brick and cobbles, warm pools
# of lamp and street light. Glow materials (`bulb`, `window-glow`, `exit-glow`, `lamp-amber`,
# `lamp-glow`) are self-lit in frontend/src/presentation/three3d/look.ts.
COLOURS = {
    # Wet cobbles, gutter & drain
    "cobble-joint": "#1C1D22",
    "cobble": "#3A3C46",
    "cobble-alt": "#34363F",
    "cobble-dark": "#2F2D35",
    "cobble-wet": "#4A4A5E",
    "cobble-lit": "#5E5448",
    "cobble-lit-alt": "#4A3A30",
    "gutter": "#26272E",
    "kerb": "#4A464E",
    "puddle": "#26272E",
    "puddle-sky": "#4E4F65",
    "puddle-shine": "#8E879C",
    # Brick, render, stone
    "brick-base": "#5A332D",
    "brick": "#6E4038",
    "brick-warm": "#7E4B40",
    "brick-dark": "#4A2C28",
    "mortar": "#3A2E26",
    "plinth": "#3A3C46",
    "stone": "#8A8478",
    "stone-shade": "#5E5A62",
    "render": "#5E5A62",
    "wall-deep": "#26272E",
    "wall-far": "#3E3A44",
    # Arch & yard gate
    "frame": "#2A1C1A",
    "gate-wood": "#4A3A30",
    "gate-wood-alt": "#413229",
    "gate-iron": "#1C1D22",
    "paint": "#D9CDB4",
    "exit-glow": "#E8B566",  # self-lit glow: the street beyond the gate
    # Iron: fire escape, pipes, brackets
    "iron": "#1C1D22",
    "iron-mid": "#34363F",
    "rust": "#9C5542",
    "pipe": "#2F2D35",
    "steel": "#8E8B98",
    # Pub side door (The Three Crows green) & lamp
    "door-green": "#2F4A36",
    "door-panel": "#23382F",
    "door-trim": "#1E3027",
    "brass": "#C9A86A",
    "sign-gold": "#E3C58A",
    "plaque": "#1A2822",
    "bulb": "#FFE3A0",  # self-lit glow: the buzzing bulkhead lamp
    "lamp-amber": "#C99A54",  # self-lit glow: its reflections in the puddles
    # Windows
    "window-frame": "#2A1C1A",
    "sash": "#C9C0AE",
    "dark-pane": "#2E3A52",
    "window-glow": "#E8B566",  # self-lit glow: lit windows
    # Posters & graffiti
    "paper": "#D9CDB4",
    "paper-old": "#8E8B98",
    "paper-back": "#CFC3AE",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "poster-teal": "#5FA39A",
    "ink": "#2A1C1A",
    "tape": "#C9B996",
    "spray-teal": "#5FA39A",
    # Bins, bags, crates, kegs
    "bin-green": "#2F4A36",
    "bin-green-shade": "#23382F",
    "bin-grey": "#4A464E",
    "bin-grey-shade": "#3A3C46",
    "rubber": "#16161A",
    "galvanised": "#8A8478",
    "galvanised-shade": "#6E6A82",
    "bag": "#1C1D22",
    "bag-shine": "#34363F",
    "card": "#B38444",
    "card-shade": "#9C7A54",
    "fish": "#CFC9BE",
    "crate": "#3E5E44",
    "crate-shade": "#2F4A36",
    "bottle": "#2F4A36",
    "bottle-amber": "#9C5542",
    "keg": "#8E8B98",
    "keg-shade": "#6E6A82",
    # Sky glimpsed through the arch and the far street
    "dusk": "#2E3A52",
    "haze": "#6E6478",
}

#: Fallback layout until Annie's export ships frontend/src/content/rooms/alley.json: the room
#: Annie has today (floor x -4.2..4.2, z -2.6..0, one hotspot on `door`).
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/alley",
    "label": "PUNLAND · BACK ALLEY",
    "place": {"verb": "In", "name": "The back alley"},
    "start": {"x": 0.3, "z": -1.25},
    "walkable": [
        {"x": -4.2, "z": -2.6},
        {"x": 4.2, "z": -2.6},
        {"x": 4.2, "z": 0.0},
        {"x": -4.2, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.6, "z": -2.45}},
    ],
}

# Closed-set side walls, beyond MARGIN outside cam_main's frame.
WALL_LEFT = -8.6
WALL_RIGHT = 8.6
WALL_TOP = 9.0
# The side walls and the opposite building: high enough to fill the reverse view, low enough for
# the overview to see over.
SHELL_TOP = 6.4
THICK = 0.75
# The arch through to the street.
GATE_X0, GATE_X1 = -4.2, -3.0
GATE_SPRING = 2.2  # where the arch springs from its jambs
GATE_TOP = 2.12  # the leaf's top
# The bin bay recessed into the pub's ground floor.
BAY_X0, BAY_X1 = 2.65, 5.7
BAY_DEPTH = 0.45
BAY_HEAD = 3.0
# The pub's side door and its lamp.
DOOR_X0, DOOR_X1 = 1.25, 2.25
LAMP = (1.75, 2.72)
STRING_COURSE = 3.18


# ---------------------------------------------------------------------------
# BMesh geometry helpers (as in rehearsal-room.py)
# ---------------------------------------------------------------------------


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint(body: Body, faces: Sequence[bmesh.types.BMFace], part: str, *, smooth: bool = False) -> None:
    valid = [f for f in faces if f.is_valid]
    slot = _slot(body, part)
    for f in valid:
        f.material_index = slot
        f.smooth = smooth
    if valid:
        bmesh.ops.recalc_face_normals(body.bm, faces=valid)


def _rot_pt(p: Point, pivot: Point, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> Point:
    dx, dy, dz = p[0] - pivot[0], p[1] - pivot[1], p[2] - pivot[2]
    if abs(rx) > 1e-4:
        c, s = math.cos(math.radians(rx)), math.sin(math.radians(rx))
        dy, dz = dy * c - dz * s, dy * s + dz * c
    if abs(rz) > 1e-4:
        c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
        dx, dy = dx * c - dy * s, dx * s + dy * c
    if abs(ry) > 1e-4:
        c, s = math.cos(math.radians(ry)), math.sin(math.radians(ry))
        dx, dz = dx * c + dz * s, -dx * s + dz * c
    return (pivot[0] + dx, pivot[1] + dy, pivot[2] + dz)


def add_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    rx: float = 0.0,
    ry: float = 0.0,
    rz: float = 0.0,
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = (min(a, b) for a, b in zip(lo, hi, strict=True))
    x1, y1, z1 = (max(a, b) for a, b in zip(lo, hi, strict=True))
    pv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    vs = [body.bm.verts.new(blender(_rot_pt(p, pv, rx, ry, rz))) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    _paint(body, [body.bm.faces.new([vs[i] for i in q]) for q in quads], part)


def add_bevel_box(
    body: Body,
    lo: Point,
    hi: Point,
    part: str,
    *,
    bevel: float = 0.012,
    segs: int = 1,
    smooth: bool = False,
    rx: float = 0.0,
    ry: float = 0.0,
    rz: float = 0.0,
    pivot: Point | None = None,
) -> None:
    x0, y0, z0 = (min(a, b) for a, b in zip(lo, hi, strict=True))
    x1, y1, z1 = (max(a, b) for a, b in zip(lo, hi, strict=True))
    pv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    bm = body.bm
    existing = set(bm.faces)
    pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    vs = [bm.verts.new(blender(_rot_pt(p, pv, rx, ry, rz))) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    orig = [bm.faces.new([vs[i] for i in q]) for q in quads]
    bmesh.ops.recalc_face_normals(bm, faces=orig)
    off = min(bevel, 0.45 * min(x1 - x0, y1 - y0, z1 - z0))
    if off > 1e-6:
        edges = list({e for f in orig for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=off, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    _paint(body, [f for f in bm.faces if f not in existing and f.is_valid], part, smooth=smooth)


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
    smooth: bool = False,
    squash: float = 1.0,
) -> None:
    """Revolves `(offset_along_axis, radius)` pairs round `axis` ('x', 'y' or 'z'); `squash`
    flattens the ring along its second axis (a dented, oval dustbin)."""
    bm = body.bm
    rings: list[list[bmesh.types.BMVert]] = []
    for pos, rad in profile:
        r = max(1e-4, rad)
        ring = []
        for k in range(sides):
            t = 2.0 * math.pi * k / sides
            c, s = r * math.cos(t), r * math.sin(t) * squash
            p = (cx + c, cy + pos, cz + s) if axis == "y" else (cx + c, cy + s, cz + pos) if axis == "z" else (cx + pos, cy + c, cz + s)
            ring.append(bm.verts.new(blender(p)))
        rings.append(ring)
    faces = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: float | Sequence[float],
    part: str,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = False,
) -> None:
    """A round tube swept along the polyline `spine` (glTF axes)."""
    pts = [Vector(p) for p in spine]
    n = len(pts)
    if n < 2:
        return
    r_list = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    hint = Vector((0.0, 1.0, 0.0))
    bm = body.bm
    rings: list[list[bmesh.types.BMVert]] = []
    prev_u: Vector | None = None
    for i, p in enumerate(pts):
        t_vec = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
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
        rings.append(
            [
                bm.verts.new(blender(tuple(p + (u * math.cos(2.0 * math.pi * k / sides) + v * math.sin(2.0 * math.pi * k / sides)) * r)))
                for k in range(sides)
            ]
        )
    faces = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    segs: int = 10,
    rings: int = 5,
    smooth: bool = False,
    jitter: float = 0.0,
    rng: random.Random | None = None,
) -> None:
    """An ellipsoid; `jitter` pushes each vertex in or out a little (a lumpy bin bag)."""
    cx, cy, cz = center
    rx, ry, rz = radii
    bm = body.bm

    def wob() -> float:
        return 1.0 + (rng.uniform(-jitter, jitter) if rng is not None and jitter > 0 else 0.0)

    v_rings = []
    for ir in range(1, rings):
        phi = -math.pi * 0.5 + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            w = wob()
            ring.append(bm.verts.new(blender((cx + rx * cp * math.cos(a) * w, cy + ry * sp * w, cz + rz * cp * math.sin(a) * w))))
        v_rings.append(ring)
    p_bot = bm.verts.new(blender((cx, cy - ry, cz)))
    p_top = bm.verts.new(blender((cx, cy + ry * wob(), cz)))
    faces = []
    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for k in range(segs):
            j = (k + 1) % segs
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    for k in range(segs):
        j = (k + 1) % segs
        faces.append(bm.faces.new((p_bot, v_rings[0][j], v_rings[0][k])))
        faces.append(bm.faces.new((v_rings[-1][k], v_rings[-1][j], p_top)))
    _paint(body, faces, part, smooth=smooth)


def blob(cx: float, cz: float, rx: float, rz: float, seed: int, sides: int = 14) -> list[tuple[float, float]]:
    """An irregular puddle-shaped outline on the ground."""
    rng = random.Random(seed)
    p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    out = []
    for k in range(sides):
        a = 2.0 * math.pi * k / sides
        w = 1.0 + 0.16 * math.sin(3 * a + p1) + 0.09 * math.sin(5 * a + p2)
        out.append((cx + rx * w * math.cos(a), cz + rz * w * math.sin(a)))
    return out


def wall_plate(body: Body, z: float, pts: Sequence[tuple[float, float]], part: str) -> None:
    """A flat polygon on a wall facing +Z at depth `z`, from (x, y) points."""
    body.plate([(x, y, z) for x, y in pts], part, (0, 0, 1))


class Alley:
    """The back alley behind The Three Crows, at night."""

    def __init__(self, room: Room):
        self.room = room
        self.wall = room.lens.depth_at(480)  # ~ -3.537 m, the standard back-wall depth
        self.front = room.front
        self.rng = random.Random(705)
        # STYLE.md's light pools: flat warm polygons at low opacity, self-lit.
        room.materials["lamp-glow"] = material("lamp-glow", "#FFE3A0", alpha=0.13)
        self.body = room.body()

    def build_all(self) -> None:
        self.ground()
        self.back_wall()
        self.passage()
        self.fire_escape()
        self.kegs_and_crates()
        self.side_door()
        self.bay_dressing()
        self.overhead()
        self.shell()
        self.litter()
        self.light_pools()
        self.body.finish("alley")
        self.gate()
        self.posters()
        self.lamp()
        self.bins()

    # --- 1. Wet cobbles, central gutter, drain and puddles ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        room.floor([(WALL_LEFT, wall), (WALL_RIGHT, wall), (WALL_RIGHT, FRONT), (WALL_LEFT, FRONT)], "cobble-joint")
        body.plate(
            [(WALL_LEFT, 0.0, FRONT), (WALL_RIGHT, 0.0, FRONT), (WALL_RIGHT, 0.0, self.front), (WALL_LEFT, 0.0, self.front)],
            "cobble-joint",
            UP,
        )
        # The bin bay's floor, recessed behind the back wall's face.
        body.plate([(BAY_X0, 0.0, wall - BAY_DEPTH), (BAY_X1, 0.0, wall - BAY_DEPTH), (BAY_X1, 0.0, wall), (BAY_X0, 0.0, wall)], "cobble-joint", UP)
        self.setts(-7.2, 7.2, wall - BAY_DEPTH, 1.6, 0.17)
        self.setts(-8.4, 8.4, 1.6, self.front - 0.1, 0.34)

        # Central gutter: a channel of long dark stones down the alley, with a drain.
        gz0, gz1 = -1.42, -1.20
        x = -7.0
        k = 0
        while x < 7.0:
            w = 0.46 + 0.08 * (k % 3)
            body.plate([(x + 0.012, 0.0045, gz0), (x + w - 0.012, 0.0045, gz0), (x + w - 0.012, 0.0045, gz1), (x + 0.012, 0.0045, gz1)], "gutter", UP)
            x += w
            k += 1
        dx, dz = 0.55, 0.5 * (gz0 + gz1)
        add_box(body, (dx - 0.26, 0.004, dz - 0.17), (dx + 0.26, 0.010, dz + 0.17), "iron-mid")
        for i in range(7):
            bx = dx - 0.21 + i * 0.07
            add_box(body, (bx - 0.018, 0.009, dz - 0.13), (bx + 0.018, 0.013, dz + 0.13), "iron")

        # Puddles: dark water holding the dusk sky, a sheen, and warm light where it falls.
        puddles = (
            (-3.15, -2.0, 0.62, 0.26, 1, "exit"),
            (1.45, -2.0, 0.78, 0.3, 2, "lamp"),
            (-1.6, -0.62, 0.9, 0.26, 3, None),
            (3.15, -0.95, 0.62, 0.2, 4, None),
            (0.2, -1.31, 0.55, 0.12, 5, None),
            (-5.4, -1.6, 0.9, 0.3, 6, None),
            (5.4, -2.2, 0.8, 0.26, 7, None),
            (-0.6, -2.35, 0.45, 0.14, 8, None),
        )
        for cx, cz, rx, rz, seed, glow in puddles:
            body.plate([(x, 0.006, z) for x, z in blob(cx, cz, rx, rz, seed)], "puddle", UP)
            body.plate([(x, 0.007, z) for x, z in blob(cx + 0.04, cz - 0.01, rx * 0.72, rz * 0.62, seed + 10)], "puddle-sky", UP)
            for i, (ox, w) in enumerate(((-0.35, 0.22), (0.1, 0.12))):
                sx = cx + ox * rx
                body.plate(
                    [(sx, 0.008, cz - rz * 0.25 - 0.01 * i), (sx + w * rx, 0.008, cz - rz * 0.3), (sx + w * rx - 0.02, 0.008, cz - rz * 0.18), (sx - 0.02, 0.008, cz - rz * 0.12)],
                    "puddle-shine",
                    UP,
                )
            if glow is not None:
                # The light above it, broken into ripples drawn out toward the camera.
                body.plate([(x, 0.0085, z) for x, z in blob(cx, cz - rz * 0.1, rx * 0.35, rz * 0.55, seed + 20, 10)], "cobble-lit", UP)
                for i, (w, z0, z1) in enumerate(((0.16, -0.5, -0.3), (0.11, -0.2, 0.0), (0.07, 0.1, 0.28), (0.04, 0.38, 0.5))):
                    ox = 0.02 * (-1) ** i
                    body.plate(
                        [(cx + ox - w, 0.009, cz + rz * z0), (cx + ox + w, 0.009, cz + rz * z0), (cx + ox + w * 0.8, 0.009, cz + rz * z1), (cx + ox - w * 0.8, 0.009, cz + rz * z1)],
                        "lamp-amber",
                        UP,
                    )

    def setts(self, x0: float, x1: float, z0: float, z1: float, depth: float) -> None:
        """Rows of chamfered granite setts over the joints, lit warm round the lamp and the gate."""
        body, rng = self.body, self.rng
        z, row = z0, 0
        lamp_x, lamp_z = LAMP[0], self.wall + 0.6
        gate_x, gate_z = 0.5 * (GATE_X0 + GATE_X1), self.wall
        while z < z1 - 0.02:
            zn = min(z + depth, z1)
            x = x0 - (row % 2) * 0.13
            while x < x1:
                w = depth * rng.uniform(1.25, 1.8)
                xn = min(x + w, x1)
                g = 0.022 if depth < 0.3 else 0.03
                ax, bx, az, bz = x + g * 0.5, xn - g * 0.5, z + g * 0.5, zn - g * 0.5
                if bx - ax > 0.05:
                    cxs, czs = 0.5 * (ax + bx), 0.5 * (az + bz)
                    lit = ((cxs - lamp_x) / 1.9) ** 2 + ((czs - lamp_z) / 1.2) ** 2 < 1.0
                    lit = lit or ((cxs - gate_x) / 0.55) ** 2 + ((czs - gate_z) / 0.5) ** 2 < 1.0
                    r = rng.random()
                    if lit:
                        part = "cobble-lit" if r < 0.55 else "cobble-lit-alt"
                    else:
                        part = "cobble" if r < 0.48 else "cobble-alt" if r < 0.78 else "cobble-dark" if r < 0.9 else "cobble-wet"
                    c = min(0.03, 0.25 * (bx - ax), 0.25 * (bz - az))
                    y = 0.002 + 0.0012 * rng.random()
                    body.plate(
                        [(ax + c, y, az), (bx - c, y, az), (bx, y, az + c), (bx, y, bz - c), (bx - c, y, bz), (ax + c, y, bz), (ax, y, bz - c), (ax, y, az + c)],
                        part,
                        UP,
                    )
                x = xn
            z = zn
            row += 1

    # --- 2. The pub's back wall, the arch's cut and the bin bay ---

    def back_wall(self) -> None:
        wall, body = self.wall, self.body
        back = wall - THICK
        bay = wall - BAY_DEPTH
        # Solid brick round the arch's opening and the bay.
        add_box(body, (WALL_LEFT, 0.0, back), (GATE_X0, WALL_TOP, wall), "brick-base")
        add_box(body, (GATE_X1, 0.0, back), (BAY_X0, WALL_TOP, wall), "brick-base")
        add_box(body, (BAY_X1, 0.0, back), (WALL_RIGHT, WALL_TOP, wall), "brick-base")
        add_box(body, (BAY_X0, 0.0, back), (BAY_X1, WALL_TOP, bay), "brick-base")
        add_box(body, (BAY_X0, BAY_HEAD, bay), (BAY_X1, WALL_TOP, wall), "brick-base")
        # Over the arch: solid above its crown, and slices down to the curve on each side.
        r = 0.5 * (GATE_X1 - GATE_X0)
        mx = 0.5 * (GATE_X0 + GATE_X1)
        crown = GATE_SPRING + r
        add_box(body, (GATE_X0, crown, back), (GATE_X1, WALL_TOP, wall), "brick-base")
        n = 12
        for i in range(n):
            xa = GATE_X0 + (GATE_X1 - GATE_X0) * i / n
            xb = GATE_X0 + (GATE_X1 - GATE_X0) * (i + 1) / n
            # The slice's edge nearer the crown, so no slice pokes below the curve: the ring of
            # voussoirs covers what is left between them.
            xm = xa if abs(xa - mx) < abs(xb - mx) else xb
            if xa < mx < xb:
                xm = mx
            y = GATE_SPRING + math.sqrt(max(0.0, r * r - (xm - mx) ** 2))
            add_box(body, (xa, y, back), (xb, crown + 0.01, wall), "brick-base")

        # Steel lintel over the bin bay, with its rivets.
        add_bevel_box(body, (BAY_X0 - 0.12, BAY_HEAD - 0.22, wall - 0.02), (BAY_X1 + 0.12, BAY_HEAD, wall + 0.04), "iron-mid", bevel=0.01)
        for rx_ in [BAY_X0 + 0.1 + 0.36 * i for i in range(9)]:
            add_box(body, (rx_ - 0.016, BAY_HEAD - 0.13, wall + 0.04), (rx_ + 0.016, BAY_HEAD - 0.098, wall + 0.052), "iron")
        # The bay's side cheek (the left one is in frame) with a corner of quoins.
        for i in range(10):
            y0 = i * 0.3
            w = 0.18 if i % 2 == 0 else 0.1
            add_box(body, (BAY_X0 - 0.002, y0 + 0.015, wall - w), (BAY_X0 + 0.012, y0 + 0.285, wall), "stone-shade")

        # Dark engineering-brick plinth and a stone string course along the back wall.
        for x0, x1, z in ((WALL_LEFT, GATE_X0 - 0.2, wall), (GATE_X1 + 0.2, BAY_X0, wall), (BAY_X0, BAY_X1, bay), (BAY_X1, WALL_RIGHT, wall)):
            add_bevel_box(body, (x0, 0.0, z - 0.02), (x1, 0.42, z + 0.035), "plinth", bevel=0.008)
            add_box(body, (x0, 0.42, z - 0.02), (x1, 0.46, z + 0.05), "stone-shade")
        add_bevel_box(body, (WALL_LEFT, STRING_COURSE, wall - 0.02), (WALL_RIGHT, STRING_COURSE + 0.16, wall + 0.07), "stone", bevel=0.012)
        add_box(body, (WALL_LEFT, STRING_COURSE - 0.03, wall - 0.02), (WALL_RIGHT, STRING_COURSE, wall + 0.045), "stone-shade")

        # Bricks: courses picked out in clusters, the cartoon way, plus sooty and warm ones.
        clusters = (
            (-5.0, 1.0, 5, 4), (-4.9, 2.7, 4, 3), (-2.6, 0.7, 5, 3), (-1.0, 2.6, 6, 4), (-2.2, 2.2, 3, 2),
            (0.3, 0.6, 4, 3), (1.0, 2.9, 3, 2), (2.3, 1.6, 2, 5), (-0.3, 2.85, 4, 2), (5.8, 1.3, 4, 4),
            (6.4, 2.6, 4, 3), (-6.5, 2.0, 5, 4), (-7.4, 0.8, 4, 3), (7.3, 0.7, 3, 3), (-3.3, 3.5, 6, 3),
            (1.6, 3.6, 7, 3), (4.4, 3.5, 5, 3), (-6.0, 3.6, 5, 3),
        )
        for cx, cy, cols, rows in clusters:
            self.bricks(body, wall, cx, cy, cols, rows)
        # Bricks in the bay's back wall too.
        for cx, cy, cols, rows in ((3.3, 1.9, 4, 3), (4.9, 0.8, 3, 3), (4.6, 2.5, 3, 2)):
            self.bricks(body, bay, cx, cy, cols, rows)

        # Patches of grey render clinging on, their edges broken, bricks showing through one,
        # and a crack running out of it.
        render = (
            [(-2.0, 2.05), (-1.72, 2.18), (-1.5, 2.08), (-1.28, 2.14), (-1.18, 1.9), (-1.32, 1.74), (-1.25, 1.58), (-1.55, 1.52), (-1.8, 1.62), (-2.06, 1.78)],
            [(5.95, 2.2), (6.6, 2.35), (6.9, 1.9), (6.4, 1.5), (5.9, 1.7)],
            [(-6.2, 0.95), (-5.6, 1.1), (-5.35, 0.75), (-5.8, 0.55), (-6.3, 0.62)],
        )
        for pts in render:
            wall_plate(body, wall + 0.006, pts, "render")
        for bx, by in ((-1.8, 1.7), (-1.58, 1.79), (-1.66, 1.88)):
            add_box(body, (bx, by, wall + 0.006), (bx + 0.21, by + 0.07, wall + 0.014), "brick")
        add_tube(body, [(-1.2, 1.8, wall + 0.012), (-1.02, 1.7, wall + 0.012), (-0.96, 1.5, wall + 0.012), (-0.82, 1.38, wall + 0.012)], 0.007, "mortar", sides=4)

        # First-floor sash windows over the string course: dark, one lit (the landlady's).
        for x0, lit in ((-2.45, False), (0.1, True), (3.35, False), (-6.4, False), (6.2, True)):
            self.sash(body, wall, x0, 3.48, 0.95, 1.5, lit)

        # Drainpipes: down the wall left of the arch and right of the bay, with hoppers & gullies.
        for px in (-4.72, 5.95):
            add_tube(body, [(px, 0.06, wall + 0.09), (px, WALL_TOP - 0.4, wall + 0.09)], 0.05, "pipe", sides=8)
            add_tube(body, [(px, 0.12, wall + 0.09), (px, 0.04, wall + 0.24)], 0.05, "pipe", sides=8)
            for by in (0.9, 2.1, 3.6, 5.2):
                add_box(body, (px - 0.07, by, wall), (px + 0.07, by + 0.05, wall + 0.12), "iron")
            add_bevel_box(body, (px - 0.17, 0.0, wall + 0.12), (px + 0.17, 0.05, wall + 0.42), "iron-mid", bevel=0.008)
            for gi in range(4):
                gx = px - 0.12 + gi * 0.08
                add_box(body, (gx - 0.012, 0.048, wall + 0.15), (gx + 0.012, 0.056, wall + 0.39), "iron")
            # A rust streak down the wall under each bracket.
            wall_plate(body, wall + 0.004, [(px + 0.06, 2.1), (px + 0.12, 2.1), (px + 0.1, 1.2), (px + 0.075, 1.0)], "rust")

    def bricks(self, body: Body, z: float, cx: float, cy: float, cols: int, rows: int) -> None:
        rng = self.rng
        bw, bh, g = 0.23, 0.075, 0.014
        for r in range(rows):
            off = (bw + g) * 0.5 if r % 2 else 0.0
            for c in range(cols):
                if rng.random() < 0.25 and (r in (0, rows - 1) or c in (0, cols - 1)):
                    continue
                x = cx + off + c * (bw + g) - cols * (bw + g) * 0.5
                y = cy + r * (bh + g)
                p = rng.random()
                part = "brick" if p < 0.6 else "brick-warm" if p < 0.78 else "brick-dark"
                add_box(body, (x, y, z), (x + bw, y + bh, z + 0.012), part)

    def sash(self, body: Body, z: float, x0: float, y0: float, w: float, h: float, lit: bool, s: float = 1.0) -> None:
        """A sash window on a wall whose face is at depth `z`, facing +Z (`s` 1) or -Z (`s` -1)."""
        x1, y1 = x0 + w, y0 + h

        def zz(a: float, b: float) -> tuple[float, float]:
            return z + s * a, z + s * b

        za, zb = zz(-0.02, 0.1)
        add_bevel_box(body, (x0 - 0.14, y0 - 0.08, za), (x1 + 0.14, y0, zb), "stone", bevel=0.01)
        za, zb = zz(-0.02, 0.05)
        add_bevel_box(body, (x0 - 0.12, y1, za), (x1 + 0.12, y1 + 0.2, zb), "stone-shade", bevel=0.01)
        za, zb = zz(0.0, 0.006)
        add_box(body, (x0 - 0.05, y0, za), (x1 + 0.05, y1, zb), "window-frame")
        za, zb = zz(0.004, 0.01)
        add_box(body, (x0, y0, za), (x1, y1, zb), "window-glow" if lit else "dark-pane")
        za, zb = zz(0.006, 0.045)
        for xa, xb in ((x0, x0 + 0.05), (x1 - 0.05, x1)):
            add_box(body, (xa, y0, za), (xb, y1, zb), "sash")
        za, zb = zz(0.01, 0.045)
        for ya in (y0, y0 + h * 0.5 - 0.025, y1 - 0.05):
            add_box(body, (x0, ya, za), (x1, ya + 0.05, zb), "sash")
        za, zb = zz(0.01, 0.035)
        add_box(body, (x0 + w * 0.5 - 0.016, y0, za), (x0 + w * 0.5 + 0.016, y1, zb), "sash")
        if lit:
            # A drawn curtain's edge inside the lit pane.
            za, zb = zz(0.01, 0.014)
            add_box(body, (x0 + 0.05, y0 + 0.05, za), (x0 + 0.28, y1 - 0.05, zb), "card")

    # --- 3. The passage beyond the arch, out to the lit High Street ---

    def passage(self) -> None:
        wall, body, room = self.wall, self.body, self.room
        z_far = wall - 4.5
        x0, x1 = GATE_X0 - 2.4, GATE_X1 + 0.9
        body.plate([(x0, 0.0, z_far), (x1, 0.0, z_far), (x1, 0.0, wall - THICK), (x0, 0.0, wall - THICK)], "cobble-dark", UP)
        # The passage's walls, in shadow.
        add_box(body, (x0 - 0.3, 0.0, z_far), (x0, 6.0, wall - THICK), "wall-deep")
        add_box(body, (x1, 0.0, z_far), (x1 + 0.3, 6.0, wall - THICK), "wall-deep")
        # The far street, lit: a shopfront's glow across the end, a lamp post and the dusk sky.
        add_box(body, (x0 - 1.0, 0.0, z_far - 0.3), (x1 + 1.0, 2.6, z_far), "exit-glow")
        add_box(body, (x0 - 1.0, 2.6, z_far - 0.32), (x1 + 1.0, 2.75, z_far - 0.02), room.depth(z_far))
        add_box(body, (x0 - 1.0, 2.75, z_far - 0.4), (x1 + 1.0, 4.2, z_far - 0.1), "haze")
        add_box(body, (x0 - 1.0, 4.2, z_far - 0.4), (x1 + 1.0, 9.0, z_far - 0.1), "dusk")
        lx = mx = GATE_X0 - 0.55
        add_tube(body, [(lx, 0.0, z_far + 0.6), (lx, 2.45, z_far + 0.6)], [0.05, 0.035], room.depth(z_far + 0.6), sides=6)
        add_box(body, (mx - 0.1, 2.45, z_far + 0.5), (mx + 0.1, 2.7, z_far + 0.7), "bulb")
        add_box(body, (mx - 0.14, 2.7, z_far + 0.46), (mx + 0.14, 2.78, z_far + 0.74), room.depth(z_far + 0.6))

    # --- 4. The fire escape ---

    def fire_escape(self) -> None:
        wall, body = self.wall, self.body
        x0, x1 = -2.75, -0.7
        ly = 3.0
        d = 0.85
        zf = wall + d
        # Landing: angle-iron frame, grating slats and a toe board.
        add_box(body, (x0, ly - 0.07, wall), (x1, ly - 0.02, wall + 0.05), "iron")
        add_box(body, (x0, ly - 0.07, zf - 0.05), (x1, ly, zf), "iron")
        for xs in (x0, x1 - 0.05):
            add_box(body, (xs, ly - 0.07, wall), (xs + 0.05, ly, zf), "iron")
        n = 16
        for i in range(n):
            sx = x0 + 0.06 + i * (x1 - x0 - 0.12) / (n - 1)
            add_box(body, (sx - 0.012, ly - 0.03, wall + 0.04), (sx + 0.012, ly - 0.005, zf - 0.04), "iron-mid")
        add_box(body, (x0, ly, zf - 0.012), (x1, ly + 0.1, zf), "iron")
        # Railing: posts, top and middle rails, uprights.
        posts = [x0 + 0.02, x0 + 0.7, x1 - 0.72, x1 - 0.02]
        for px in posts:
            add_tube(body, [(px, ly, zf - 0.02), (px, ly + 1.0, zf - 0.02)], 0.018, "iron", sides=6)
        for py in (ly + 0.5, ly + 0.98):
            add_tube(body, [(x0 + 0.02, py, zf - 0.02), (x1 - 0.02, py, zf - 0.02)], 0.016, "iron", sides=6)
        for i in range(1, 14):
            ux = x0 + i * (x1 - x0) / 14
            add_box(body, (ux - 0.008, ly + 0.1, zf - 0.028), (ux + 0.008, ly + 0.5, zf - 0.012), "iron")
        for px in (x0 + 0.02, x1 - 0.02):
            add_tube(body, [(px, ly + 0.98, zf - 0.02), (px, ly + 0.98, wall + 0.04)], 0.016, "iron", sides=6)
            add_tube(body, [(px, ly, wall + 0.03), (px, ly + 0.98, wall + 0.03)], 0.016, "iron", sides=6)
        # Diagonal brackets down to the wall, bolted to plates.
        for bx in (x0 + 0.25, x1 - 0.25):
            add_tube(body, [(bx, ly - 0.06, zf - 0.08), (bx, ly - 0.95, wall + 0.03)], 0.022, "iron", sides=6)
            add_box(body, (bx - 0.07, ly - 1.05, wall), (bx + 0.07, ly - 0.85, wall + 0.02), "iron-mid")
        # The stair up to the next floor, from the landing's right end out of frame.
        sx0, sx1 = x1 - 0.95, x1 - 0.1
        for zs in (wall + 0.08, wall + 0.62):
            add_box(body, (sx0, ly, zs), (sx0 + 0.04, ly + 0.05, zs + 0.03), "iron")
            add_tube(body, [(sx1, ly + 0.02, zs + 0.015), (sx0 - 1.6, ly + 2.6, zs + 0.015)], 0.026, "iron", sides=4)
        for k in range(1, 9):
            t = k / 9
            tx = sx1 + (sx0 - 1.6 - sx1) * t
            ty = ly + 0.02 + 2.6 * t
            add_box(body, (tx - 0.1, ty - 0.012, wall + 0.1), (tx + 0.1, ty + 0.012, wall + 0.62), "iron-mid")
        add_tube(body, [(sx1, ly + 0.95, wall + 0.66), (sx0 - 1.6, ly + 3.55, wall + 0.66)], 0.016, "iron", sides=6)
        # Drop ladder hanging from the landing's left end, its foot well off the ground.
        lx0, lx1 = x0 + 0.12, x0 + 0.52
        lz = zf + 0.04
        foot = 1.12
        for lx in (lx0, lx1):
            add_tube(body, [(lx, foot, lz), (lx, ly + 0.95, lz)], 0.016, "iron", sides=6)
            add_box(body, (lx - 0.03, ly + 0.2, zf - 0.03), (lx + 0.03, ly + 0.26, lz + 0.02), "iron")
        k = 0
        y = foot + 0.12
        while y < ly + 0.9:
            add_tube(body, [(lx0, y, lz), (lx1, y, lz)], 0.011, "iron-mid", sides=5, cap_start=False, cap_end=False)
            y += 0.28
            k += 1
        # Rust blooms on the frame and the brackets.
        for rx_, ry_ in ((x0 + 0.4, ly - 0.05), (x1 - 0.5, ly - 0.05), (x0 + 0.25, ly - 0.6)):
            add_box(body, (rx_ - 0.07, ry_ - 0.02, zf + 0.001), (rx_ + 0.07, ry_ + 0.02, zf + 0.004), "rust")

    def kegs_and_crates(self) -> None:
        wall, body = self.wall, self.body
        # Two aluminium beer kegs with their rolling rings, one on its side.
        kx, kz = -2.35, wall + 0.34
        profile = [(0.0, 0.17), (0.04, 0.2), (0.08, 0.2), (0.1, 0.215), (0.12, 0.2), (0.44, 0.2), (0.46, 0.215), (0.48, 0.2), (0.53, 0.2), (0.57, 0.17)]
        add_lathe(body, kx, 0.0, kz, profile, "keg", sides=14)
        add_lathe(body, kx, 0.57, kz, [(0.0, 0.08), (0.03, 0.08), (0.05, 0.03)], "keg-shade", sides=10)
        add_box(body, (kx - 0.1, 0.5, kz - 0.022), (kx + 0.1, 0.62, kz + 0.022), "keg-shade")
        # A second keg behind it, and a third knocked over in front, its rolling rings showing.
        add_lathe(body, kx + 0.44, 0.0, kz - 0.08, profile, "keg-shade", sides=14)
        add_lathe(body, kx + 0.44, 0.57, kz - 0.08, [(0.0, 0.08), (0.03, 0.08), (0.05, 0.03)], "keg", sides=10)
        lying = [(p - 0.285, r) for p, r in profile]
        add_lathe(body, kx + 0.5, 0.2, kz + 0.3, lying, "keg", axis="x", sides=14)
        add_lathe(body, kx + 0.5 + 0.285, 0.2, kz + 0.3, [(0.0, 0.08), (0.03, 0.08), (0.05, 0.03)], "keg-shade", axis="x", sides=10)
        # A stack of green crates of empties beside them.
        for i, (cx, cy, rot) in enumerate(((-1.2, 0.0, 4.0), (-1.17, 0.3, -3.0), (-1.23, 0.6, 7.0))):
            self.crate(body, cx, cy, wall + 0.32, rot, bottles=(i == 2))

    def crate(self, body: Body, cx: float, cy: float, cz: float, rot: float, bottles: bool) -> None:
        w, h, d = 0.5, 0.28, 0.36
        piv = (cx, cy, cz)
        add_bevel_box(body, (cx - w / 2, cy, cz - d / 2), (cx + w / 2, cy + h, cz + d / 2), "crate-shade", bevel=0.012, ry=rot, pivot=piv)
        # Moulded side slots and a handle cut-out on the face.
        for sx in (-0.15, -0.05, 0.05, 0.15):
            add_box(body, (cx + sx - 0.035, cy + 0.04, cz + d / 2), (cx + sx + 0.035, cy + h - 0.09, cz + d / 2 + 0.006), "crate", ry=rot, pivot=piv)
        add_box(body, (cx - w / 2 + 0.01, cy + h - 0.06, cz + d / 2), (cx + w / 2 - 0.01, cy + h - 0.012, cz + d / 2 + 0.006), "crate", ry=rot, pivot=piv)
        add_box(body, (cx - 0.08, cy + h - 0.055, cz + d / 2 + 0.005), (cx + 0.08, cy + h - 0.025, cz + d / 2 + 0.008), "iron", ry=rot, pivot=piv)
        if bottles:
            for i in range(4):
                for j in range(2):
                    bx = cx - 0.18 + i * 0.12
                    bz = cz - 0.08 + j * 0.16
                    p = _rot_pt((bx, cy + h, bz), piv, ry=rot)
                    part = "bottle" if (i + j) % 3 else "bottle-amber"
                    add_lathe(body, p[0], cy + h - 0.1, p[2], [(0.0, 0.035), (0.14, 0.035), (0.18, 0.014), (0.26, 0.012)], part, sides=6)

    # --- 5. The pub's side door ---

    def side_door(self) -> None:
        wall, body, room = self.wall, self.body, self.room
        x0, x1 = DOOR_X0, DOOR_X1
        top = 2.18
        z = wall
        # Worn stone step and a scraped iron boot scraper.
        add_bevel_box(body, (x0 - 0.22, 0.0, z - 0.02), (x1 + 0.22, 0.16, z + 0.38), "stone-shade", bevel=0.02)
        add_box(body, (x0 - 0.15, 0.158, z + 0.05), (x1 + 0.1, 0.164, z + 0.33), "stone")
        # Stone surround: jambs and a lintel with a keystone.
        for xa, xb in ((x0 - 0.16, x0), (x1, x1 + 0.16)):
            add_bevel_box(body, (xa, 0.16, z - 0.02), (xb, top, z + 0.09), "stone-shade", bevel=0.012)
        add_bevel_box(body, (x0 - 0.22, top, z - 0.02), (x1 + 0.22, top + 0.22, z + 0.11), "stone", bevel=0.014)
        add_bevel_box(body, (0.5 * (x0 + x1) - 0.1, top - 0.02, z + 0.08), (0.5 * (x0 + x1) + 0.1, top + 0.26, z + 0.14), "stone-shade", bevel=0.012)
        # The door, set back in the surround: steel-faced, Three Crows green, panels, kick plate
        # and pull bar.
        dz = z + 0.02
        add_box(body, (x0 - 0.02, 0.16, z - 0.01), (x1 + 0.02, top, dz), "door-trim")
        add_bevel_box(body, (x0 + 0.03, 0.17, dz), (x1 - 0.03, top - 0.03, dz + 0.05), "door-green", bevel=0.008)
        for py0, py1 in ((0.42, 1.08), (1.2, 2.0)):
            add_bevel_box(body, (x0 + 0.14, py0, dz + 0.05), (x1 - 0.14, py1, dz + 0.064), "door-panel", bevel=0.01)
        add_box(body, (x0 + 0.06, 0.18, dz + 0.05), (x1 - 0.06, 0.36, dz + 0.058), "steel")
        add_tube(body, [(x1 - 0.13, 0.9, dz + 0.05), (x1 - 0.13, 0.9, dz + 0.1), (x1 - 0.13, 1.3, dz + 0.1), (x1 - 0.13, 1.3, dz + 0.05)], 0.014, "steel", sides=6)
        # STAFF ONLY plaque and the pub's name on the door.
        add_bevel_box(body, (x0 + 0.22, 1.42, dz + 0.064), (x1 - 0.22, 1.78, dz + 0.074), "plaque", bevel=0.006)
        room.sign("side-door-name", "THE THREE CROWS", "sign-gold", 0.07, (0.5 * (x0 + x1), 1.66, dz + 0.077), spacing=1.1)
        room.sign("side-door-staff", "STAFF ONLY", "paint", 0.08, (0.5 * (x0 + x1), 1.52, dz + 0.077), spacing=1.15)
        # A wedge of card holding it shut, and a fag-end tin on the step.
        add_lathe(body, x1 + 0.12, 0.16, z + 0.22, [(0.0, 0.05), (0.07, 0.05)], "galvanised", sides=8)
        # The lamp's conduit, run from the lamp across to a junction box and down.
        add_tube(body, [(LAMP[0] + 0.25, LAMP[1] + 0.12, z + 0.025), (x1 + 0.55, LAMP[1] + 0.12, z + 0.025), (x1 + 0.55, 1.5, z + 0.025)], 0.012, "pipe", sides=6)
        add_bevel_box(body, (x1 + 0.47, 1.36, z), (x1 + 0.63, 1.52, z + 0.06), "iron-mid", bevel=0.008)

    # --- 6. The bin bay's kitchen window and extractor ---

    def bay_dressing(self) -> None:
        wall, body = self.wall, self.body
        bay = wall - BAY_DEPTH
        # The kitchen's frosted window, lit, barred.
        wx0, wx1, wy0, wy1 = 4.45, 5.25, 1.75, 2.55
        add_bevel_box(body, (wx0 - 0.1, wy0 - 0.07, bay - 0.02), (wx1 + 0.1, wy0, bay + 0.09), "stone", bevel=0.01)
        add_box(body, (wx0 - 0.05, wy0, bay), (wx1 + 0.05, wy1, bay + 0.006), "window-frame")
        add_box(body, (wx0, wy0, bay + 0.004), (wx1, wy1, bay + 0.01), "window-glow")
        add_box(body, (wx0 - 0.04, wy1, bay), (wx1 + 0.04, wy1 + 0.05, bay + 0.04), "window-frame")
        for bx in [wx0 + 0.08 + i * 0.16 for i in range(5)]:
            add_tube(body, [(bx, wy0, bay + 0.05), (bx, wy1, bay + 0.05)], 0.011, "iron", sides=5)
        add_box(body, (wx0 - 0.04, wy0 + 0.35, bay + 0.035), (wx1 + 0.04, wy0 + 0.38, bay + 0.065), "iron")
        # The extractor: a louvred steel hood with its duct up the wall.
        ex0, ex1, ey0, ey1 = 3.0, 3.7, 2.2, 2.75
        add_bevel_box(body, (ex0, ey0, bay), (ex1, ey1, bay + 0.3), "steel", bevel=0.015)
        for i in range(5):
            ly = ey0 + 0.07 + i * 0.095
            add_box(body, (ex0 + 0.05, ly, bay + 0.3), (ex1 - 0.05, ly + 0.035, bay + 0.33), "iron-mid", rx=-25.0)
        add_bevel_box(body, (ex0 + 0.18, ey1, bay + 0.06), (ex1 - 0.18, BAY_HEAD - 0.22, bay + 0.24), "galvanised-shade", bevel=0.01)
        # Grease stain down the wall under it.
        wall_plate(body, bay + 0.003, [(ex0 + 0.1, ey0), (ex1 - 0.1, ey0), (ex1 - 0.22, 1.2), (ex0 + 0.3, 1.5)], "brick-dark")

    # --- 7. Cables over the alley ---

    def overhead(self) -> None:
        wall, body = self.wall, self.body
        for x_back, x_front, y_back, y_front, sag in ((-1.6, -3.2, 3.85, 5.0, 1.0), (2.8, 4.4, 3.95, 5.2, 1.2)):
            pts = []
            for i in range(13):
                t = i / 12
                x = x_back + (x_front - x_back) * t
                z = wall + 0.05 + (self.front - 0.1 - wall - 0.05) * t
                y = y_back + (y_front - y_back) * t - sag * 4 * t * (1 - t)
                pts.append((x, y, z))
            add_tube(body, pts, 0.012, "iron", sides=4)

    # --- 8. Closed set: side walls and the opposite building behind cam_main ---

    def shell(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        left_min, right_min = room.sides(wall)
        if WALL_LEFT > left_min or WALL_RIGHT < right_min:
            raise ValueError(f"side walls {WALL_LEFT}, {WALL_RIGHT} are inside {left_min}, {right_min}")
        room.shell(body, WALL_LEFT, WALL_RIGHT, wall, SHELL_TOP, "brick-base", floor="cobble-joint")
        fz = self.front
        # The opposite building's wall: plinth, string course, bricks, windows, a fire door, a pipe.
        add_bevel_box(body, (WALL_LEFT, 0.0, fz - 0.04), (WALL_RIGHT, 0.42, fz), "plinth", bevel=0.008)
        add_box(body, (WALL_LEFT, STRING_COURSE, fz - 0.08), (WALL_RIGHT, STRING_COURSE + 0.16, fz), "stone")
        for wx in (-6.0, -3.2, 2.4, 5.4):
            x0, x1, y0, y1 = wx, wx + 1.0, 1.25, 2.55
            add_bevel_box(body, (x0 - 0.12, y0 - 0.08, fz - 0.1), (x1 + 0.12, y0, fz), "stone", bevel=0.01)
            add_box(body, (x0, y0, fz - 0.01), (x1, y1, fz + 0.01), "dark-pane")
            for bx in [x0 + 0.1 + i * 0.2 for i in range(5)]:
                add_tube(body, [(bx, y0, fz - 0.05), (bx, y1, fz - 0.05)], 0.012, "iron", sides=5)
            add_box(body, (x0 - 0.1, y1, fz - 0.06), (x1 + 0.1, y1 + 0.16, fz), "stone-shade")
        for wx in (-6.0, -3.2, -0.5, 2.4, 5.4):
            self.sash(body, fz, wx, 3.55, 0.95, 1.45, wx in (-0.5, 5.4), s=-1.0)
        # Old pallets leant against it, and a bike chained to the pipe.
        for i, (px, lean) in enumerate(((3.55, 10.0), (3.62, 13.0))):
            self.pallet(body, px, fz - 0.25 - i * 0.1, lean)
        self.bike(body, 1.35, fz - 0.35)
        # A steel fire door, its push-bar side out, under a dead lamp.
        add_box(body, (-1.1, 0.0, fz - 0.06), (0.1, 2.3, fz), "frame")
        add_bevel_box(body, (-1.04, 0.02, fz - 0.09), (0.04, 2.24, fz - 0.05), "bin-grey", bevel=0.01)
        add_box(body, (-0.9, 1.0, fz - 0.11), (-0.1, 1.06, fz - 0.08), "steel")
        room.sign("fire-exit", "FIRE EXIT · KEEP CLEAR", "paint", 0.1, (-0.5, 1.7, fz - 0.095), turn=(0, 180, 0))
        add_lathe(body, -0.5, 2.55, fz - 0.06, [(0.0, 0.12), (-0.12, 0.08)], "iron-mid", axis="z", sides=8)
        add_tube(body, [(1.1, 0.05, fz - 0.09), (1.1, SHELL_TOP - 0.3, fz - 0.09)], 0.05, "pipe", sides=8)
        for cx, cy, cols, rows in ((-4.5, 0.9, 5, 4), (3.6, 0.8, 5, 3), (0.9, 2.7, 4, 3), (-7.0, 2.0, 4, 4), (7.0, 1.6, 4, 4)):
            self.front_bricks(body, fz, cx, cy, cols, rows)
        # A sprayed tag and an old poster on it too.
        for (ax, ay), (bx, by) in (((4.2, 1.2), (4.5, 1.6)), ((4.5, 1.6), (4.7, 1.15)), ((4.7, 1.15), (5.05, 1.55))):
            add_tube(body, [(ax, ay, fz - 0.012), (bx, by, fz - 0.012)], 0.025, "spray-teal", sides=4)
        add_box(body, (-2.0, 1.2, fz - 0.012), (-1.45, 1.95, fz - 0.004), "paper-old", rz=3.0)
        add_box(body, (-1.95, 1.65, fz - 0.016), (-1.5, 1.9, fz - 0.011), "poster-violet", rz=3.0)
        # Dress the side walls (seen at the reverse view's edges): plinth and bricks.
        for x, s in ((WALL_LEFT, 1), (WALL_RIGHT, -1)):
            a, b = sorted((x, x + s * 0.04))
            add_box(body, (a, 0.0, wall), (b, 0.42, fz), "plinth")
            add_box(body, (min(x, x + s * 0.08), STRING_COURSE, wall), (max(x, x + s * 0.08), STRING_COURSE + 0.16, fz), "stone")
            for zc in (0.0, 3.5, 6.5):
                for r in range(3):
                    for c in range(4):
                        z0 = zc + c * 0.244 + (0.12 if r % 2 else 0.0)
                        y0 = 1.2 + r * 0.089
                        a, b = sorted((x, x + s * 0.012))
                        add_box(body, (a, y0, z0), (b, y0 + 0.075, z0 + 0.23), "brick")

    def pallet(self, body: Body, x: float, z: float, lean: float) -> None:
        """A wooden pallet on its edge, leant back against the wall behind it (+Z) by `lean`°."""
        w, h = 1.2, 1.0
        piv = (x, 0.0, z)
        for i in range(5):
            sx = x - w / 2 + 0.05 + i * (w - 0.1) / 4
            add_box(body, (sx - 0.05, 0.02, z - 0.02), (sx + 0.05, h, z), "gate-wood" if i % 2 else "gate-wood-alt", rx=lean, pivot=piv)
        for sy in (0.08, h * 0.5, h - 0.08):
            add_box(body, (x - w / 2, sy - 0.05, z), (x + w / 2, sy + 0.05, z + 0.08), "card-shade", rx=lean, pivot=piv)

    def bike(self, body: Body, x: float, z: float) -> None:
        """An old bike, seen side on, chained to the drainpipe."""
        r = 0.32
        for wx in (x - 0.52, x + 0.52):
            ring = [(wx + r * math.cos(2 * math.pi * k / 16), r + r * math.sin(2 * math.pi * k / 16), z) for k in range(17)]
            add_tube(body, ring, 0.022, "rubber", sides=5, cap_start=False, cap_end=False)
            add_lathe(body, wx, r, z - 0.03, [(0.0, 0.03), (0.06, 0.03)], "steel", axis="z", sides=6)
        frame = [(x - 0.52, r, z), (x - 0.05, r, z), (x + 0.3, 0.78, z), (x - 0.2, 0.8, z), (x - 0.05, r, z)]
        add_tube(body, frame, 0.018, "poster-red", sides=5)
        add_tube(body, [(x - 0.52, r, z), (x - 0.2, 0.8, z)], 0.015, "poster-red", sides=5)
        add_tube(body, [(x + 0.52, r, z), (x + 0.3, 0.78, z), (x + 0.26, 0.98, z)], 0.018, "steel", sides=5)
        add_tube(body, [(x + 0.26, 0.98, z - 0.24), (x + 0.26, 0.98, z + 0.24)], 0.014, "steel", sides=5)
        add_bevel_box(body, (x - 0.32, 0.86, z - 0.06), (x - 0.12, 0.9, z + 0.06), "rubber", bevel=0.012)
        add_tube(body, [(x - 0.22, 0.8, z), (x - 0.22, 0.86, z)], 0.012, "steel", sides=5)
        chain = [(x - 0.1 + 0.03 * k, 0.5 + 0.06 * math.sin(k), z + 0.04 + 0.04 * k) for k in range(8)]
        add_tube(body, chain, 0.01, "galvanised", sides=4)

    def litter(self) -> None:
        """The odd thing dropped on the cobbles: a soggy flyer, a crushed can, a manhole cover."""
        body = self.body
        # A rain-soaked flyer, its corner folded.
        fx, fz = 2.35, -0.45
        pts = [_rot_pt((fx + dx, 0.011, fz + dz), (fx, 0.0, fz), ry=24.0) for dx, dz in ((-0.11, -0.15), (0.11, -0.15), (0.11, 0.1), (0.05, 0.15), (-0.11, 0.15))]
        body.plate(pts, "paper-old", UP)
        pts = [_rot_pt((fx + dx, 0.012, fz + dz), (fx, 0.0, fz), ry=24.0) for dx, dz in ((-0.08, -0.12), (0.08, -0.12), (0.08, -0.06), (-0.08, -0.06))]
        body.plate(pts, "poster-red", UP)
        # A crushed can on its side.
        add_lathe(body, -2.75, 0.035, -0.95, [(-0.06, 0.03), (-0.02, 0.035), (0.0, 0.022), (0.02, 0.035), (0.06, 0.03)], "poster-red", axis="x", sides=7)
        add_lathe(body, -2.75 + 0.065, 0.035, -0.95, [(0.0, 0.026), (0.004, 0.0)], "steel", axis="x", sides=7)
        # A round iron manhole cover, with its ribbed pattern.
        mx, mz = -1.95, -1.9
        add_lathe(body, mx, 0.0, mz, [(0.0, 0.36), (0.012, 0.36), (0.014, 0.0)], "iron-mid", sides=18)
        for k in range(-3, 4):
            add_box(body, (mx + k * 0.09 - 0.018, 0.013, mz - 0.27 * math.cos(math.asin(min(0.95, abs(k) * 0.25)))), (mx + k * 0.09 + 0.018, 0.017, mz + 0.27 * math.cos(math.asin(min(0.95, abs(k) * 0.25)))), "iron")

    def front_bricks(self, body: Body, fz: float, cx: float, cy: float, cols: int, rows: int) -> None:
        rng = self.rng
        bw, bh, g = 0.23, 0.075, 0.014
        for r in range(rows):
            off = (bw + g) * 0.5 if r % 2 else 0.0
            for c in range(cols):
                if rng.random() < 0.2:
                    continue
                x = cx + off + c * (bw + g) - cols * (bw + g) * 0.5
                y = cy + r * (bh + g)
                add_box(body, (x, y, fz - 0.012), (x + bw, y + bh, fz), "brick" if rng.random() < 0.7 else "brick-warm")

    # --- 9. Light pools (STYLE.md): the lamp down the wall and on the cobbles, and the gate's spill ---

    def light_pools(self) -> None:
        wall, body = self.wall, self.body
        lx, ly = LAMP
        # The lamp's halo on the brick round it.
        for rx_, ry_, dz in ((0.8, 0.55, 0.016), (0.48, 0.34, 0.02)):
            pts = [(lx + rx_ * math.cos(2 * math.pi * k / 18), ly - 0.05 + ry_ * math.sin(2 * math.pi * k / 18)) for k in range(18)]
            wall_plate(body, wall + dz, pts, "lamp-glow")
        # Its pool on the cobbles.
        body.plate([(x, 0.012, z) for x, z in blob(lx, wall + 0.75, 1.55, 0.75, 21, 16)], "lamp-glow", UP)
        # The street's light, spilling under the gate and over the step.
        gx = 0.5 * (GATE_X0 + GATE_X1)
        body.plate([(GATE_X0 + 0.08, 0.013, wall - 0.3), (GATE_X1 - 0.08, 0.013, wall - 0.3), (gx + 0.8, 0.013, wall + 0.9), (gx + 0.2, 0.013, wall + 1.25), (gx - 0.55, 0.013, wall + 1.1)], "lamp-glow", UP)

    # --- 10. The yard gate in its arch: the way out to the street (`hit_door`) ---

    def gate(self) -> None:
        wall, room = self.wall, self.room
        door = room.body()
        r = 0.5 * (GATE_X1 - GATE_X0)
        mx = 0.5 * (GATE_X0 + GATE_X1)
        # Brick piers either side, with stone springers, and the arch's ring of voussoirs.
        for (xa, xb), (sa, sb) in (((GATE_X0 - 0.2, GATE_X0), (-0.01, 0.0)), ((GATE_X1, GATE_X1 + 0.2), (0.0, 0.01))):
            add_bevel_box(door, (xa, 0.0, wall - THICK + 0.02), (xb, GATE_SPRING, wall + 0.05), "brick", bevel=0.01)
            for i in range(0, 8):
                y0 = 0.08 + i * 0.27
                add_box(door, (xa + sa, y0, wall + 0.05), (xb + sb, y0 + 0.12, wall + 0.062), "brick-dark")
            add_bevel_box(door, (xa - 0.04, GATE_SPRING - 0.14, wall - THICK + 0.02), (xb + 0.04, GATE_SPRING, wall + 0.08), "stone", bevel=0.012)
        n = 13
        for i in range(n):
            a0 = math.pi * i / n
            a1 = math.pi * (i + 1) / n
            gap = 0.012
            ri, ro = r, r + 0.26 + (0.04 if i % 2 else 0.0)
            pts = []
            for a in (a0 + gap, a1 - gap):
                ca, sa = math.cos(math.pi - a), math.sin(math.pi - a)
                for rr in (ri, ro):
                    for zz in (wall - THICK + 0.02, wall + 0.06):
                        pts.append((mx + rr * ca, GATE_SPRING + rr * sa, zz))
            door.hull(pts, "stone" if i == n // 2 else "brick-warm" if i % 3 == 0 else "brick")
        # The threshold: a worn kerb stone across the opening.
        add_bevel_box(door, (GATE_X0 - 0.05, 0.0, wall - THICK + 0.02), (GATE_X1 + 0.05, 0.05, wall + 0.12), "kerb", bevel=0.012)
        # The leaf: vertical planks, ledges and a brace, iron strap hinges and a ring latch.
        gz0, gz1 = wall - 0.34, wall - 0.29
        lx0, lx1 = GATE_X0 + 0.02, GATE_X1 - 0.02
        n_planks = 8
        pw = (lx1 - lx0) / n_planks
        for i in range(n_planks):
            px0 = lx0 + i * pw + 0.006
            px1 = lx0 + (i + 1) * pw - 0.006
            ptop = GATE_TOP - (0.03 if i % 3 == 1 else 0.0)
            add_box(door, (px0, 0.07, gz0), (px1, ptop, gz1), "gate-wood" if i % 2 else "gate-wood-alt")
        for ly in (0.35, 1.75):
            add_box(door, (lx0 + 0.03, ly, gz1), (lx1 - 0.03, ly + 0.14, gz1 + 0.03), "gate-wood-alt")
        # The brace, from the bottom ledge at the hinge side up to the top ledge at the latch.
        bx0, by0, bx1, by1 = lx0 + 0.1, 0.49, lx1 - 0.1, 1.75
        ang = math.degrees(math.atan2(by1 - by0, bx1 - bx0))
        length = math.hypot(bx1 - bx0, by1 - by0)
        cx, cy = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
        add_box(door, (cx - length / 2, cy - 0.06, gz1), (cx + length / 2, cy + 0.06, gz1 + 0.026), "gate-wood-alt", rz=ang, pivot=(cx, cy, gz1))
        for hy in (0.42, 1.82):
            add_box(door, (lx0 + 0.012, hy - 0.025, gz1 + 0.03), (lx0 + 0.55, hy + 0.025, gz1 + 0.038), "gate-iron")
            for k in range(3):
                add_box(door, (lx0 + 0.12 + k * 0.17, hy - 0.012, gz1 + 0.038), (lx0 + 0.14 + k * 0.17, hy + 0.012, gz1 + 0.044), "steel")
        add_lathe(door, lx1 - 0.14, 1.08, gz1, [(0.0, 0.03), (0.03, 0.03)], "gate-iron", axis="z", sides=8)
        ring = [(lx1 - 0.14 + 0.055 * math.sin(2 * math.pi * k / 12), 1.02 - 0.055 * math.cos(2 * math.pi * k / 12), gz1 + 0.04) for k in range(13)]
        add_tube(door, ring, 0.008, "gate-iron", sides=5, cap_start=False, cap_end=False)
        keep = room.sign("gate-keep-clear", "KEEP CLEAR", "paint", 0.13, (mx, 1.2, gz1 + 0.032), spacing=1.25)
        gate = door.finish("gate")
        room.hotspot("door", gate, keep)
        room.leaf(gate, ["gate-wood", "gate-wood-alt"], top=GATE_TOP, proud=0.08, beyond="exit-glow", carry=[keep])

    # --- 11. Posters peeling off the brick (`hit_poster`) ---

    def posters(self) -> None:
        wall, room = self.wall, self.room
        pb = room.body()
        z = wall + 0.014
        # Old scraps underneath: faded torn paper, the ghosts of other gigs, peeking out.
        for pts in (
            [(-0.36, 1.0), (-0.2, 0.97), (-0.16, 1.1), (-0.3, 1.14)],
            [(0.4, 1.94), (0.6, 1.98), (0.62, 2.1), (0.44, 2.08)],
        ):
            wall_plate(pb, z, pts, "paper-old")
        # THE HOLDING PEN: red, the big one, nearly whole.
        x0, x1, y0, y1 = -0.28, 0.42, 1.06, 2.04
        piv = (0.5 * (x0 + x1), 0.5 * (y0 + y1), z)
        add_box(pb, (x0, y0, z + 0.002), (x1, y1, z + 0.006), "paper", rz=-2.0, pivot=piv)
        add_box(pb, (x0 + 0.04, y0 + 0.46, z + 0.006), (x1 - 0.04, y1 - 0.04, z + 0.009), "poster-red", rz=-2.0, pivot=piv)
        # A stencilled crow on it.
        crow = [(0.04, 1.62), (0.13, 1.68), (0.2, 1.66), (0.26, 1.74), (0.24, 1.62), (0.16, 1.56), (0.08, 1.56)]
        wall_plate(pb, z + 0.011, [_rot_pt((x, y, 0), (piv[0], piv[1], 0), rz=-2.0)[:2] for x, y in crow], "ink")
        s1 = room.sign("poster-pen", "THE HOLDING PEN", "ink", 0.075, _rot_pt((0.07, 1.36, z + 0.011), piv, rz=-2.0), turn=(0, 0, -2.0))
        s2 = room.sign("poster-live", "LIVE MUSIC BELOW", "poster-red", 0.05, _rot_pt((0.07, 1.22, z + 0.011), piv, rz=-2.0), turn=(0, 0, -2.0))
        # OPEN MIC: violet, overlapping it, its bottom-right corner peeling off the wall.
        x0, x1, y0, y1 = 0.36, 0.86, 0.98, 1.66
        piv2 = (0.5 * (x0 + x1), 0.5 * (y0 + y1), z)
        cut = 0.2
        wall_plate(pb, z + 0.013, [_rot_pt((x, y, 0), (piv2[0], piv2[1], 0), rz=3.0)[:2] for x, y in ((x0, y0), (x1 - cut, y0), (x1, y0 + cut), (x1, y1), (x0, y1))], "poster-violet")
        wall_plate(pb, z + 0.016, [_rot_pt((x, y, 0), (piv2[0], piv2[1], 0), rz=3.0)[:2] for x, y in ((x0 + 0.04, y1 - 0.26), (x1 - 0.04, y1 - 0.26), (x1 - 0.04, y1 - 0.04), (x0 + 0.04, y1 - 0.04))], "paper")
        # The curl: the corner folded off the wall, its pale back showing, standing out.
        c_a = _rot_pt((x1 - cut, y0, z + 0.013), piv2, rz=3.0)
        c_b = _rot_pt((x1, y0 + cut, z + 0.013), piv2, rz=3.0)
        tip = _rot_pt((x1 - cut * 0.55, y0 + cut * 0.55, z + 0.11), piv2, rz=3.0)
        pb.plate([c_a, c_b, tip], "paper-back", (0.3, 0.3, 1))
        pb.plate([c_a, tip, c_b], "paper-back", (-0.3, -0.3, -1))
        s3 = room.sign("poster-mic", "OPEN MIC", "ink", 0.1, _rot_pt((0.61, 1.53, z + 0.019), piv2, rz=3.0), turn=(0, 0, 3.0))
        s4 = room.sign("poster-tonight", "EVERY THURSDAY", "paper", 0.045, _rot_pt((0.58, 1.25, z + 0.019), piv2, rz=3.0), turn=(0, 0, 3.0))
        # BAND WANTED: small teal flyer with tear-off tabs, a couple gone.
        x0, x1, y0, y1 = -0.62, -0.3, 1.5, 1.94
        piv3 = (0.5 * (x0 + x1), 0.5 * (y0 + y1), z)
        add_box(pb, (x0, y0, z + 0.014), (x1, y1, z + 0.017), "paper", rz=5.0, pivot=piv3)
        add_box(pb, (x0 + 0.02, y1 - 0.16, z + 0.017), (x1 - 0.02, y1 - 0.02, z + 0.02), "poster-teal", rz=5.0, pivot=piv3)
        for i in range(6):
            if i in (1, 4):
                continue
            tx = x0 + 0.015 + i * 0.05
            add_box(pb, (tx, y0 - 0.1, z + 0.014), (tx + 0.04, y0, z + 0.017), "paper", rz=5.0, pivot=piv3)
        s5 = room.sign("poster-band", "BAND WANTED", "ink", 0.05, _rot_pt((-0.46, 1.86, z + 0.022), piv3, rz=5.0), turn=(0, 0, 5.0))
        # Tape at the corners.
        for tx, ty in ((-0.27, 2.02), (0.4, 2.03), (0.37, 1.65), (0.84, 1.67), (-0.6, 1.92), (-0.32, 1.95)):
            add_box(pb, (tx - 0.04, ty - 0.018, z + 0.02), (tx + 0.04, ty + 0.018, z + 0.024), "tape", rz=20.0)
        # The spray-teal tag across the bricks beside them: angular strokes.
        tag = [((0.95, 0.62), (1.02, 0.98)), ((1.02, 0.98), (1.08, 0.7)), ((1.08, 0.7), (1.16, 0.95)), ((-0.85, 0.62), (-0.7, 0.86))]
        for (ax, ay), (bx, by) in tag:
            add_tube(pb, [(ax, ay, wall + 0.02), (bx, by, wall + 0.02)], 0.017, "spray-teal", sides=4)
        room.hotspot("poster", pb.finish("posters"), s1, s2, s3, s4, s5, strict=False)

    # --- 12. The buzzing bulkhead lamp over the side door (`hit_lamp`) ---

    def lamp(self) -> None:
        wall, room = self.wall, self.room
        lb = room.body()
        lx, ly = LAMP
        # Wall plate and a gooseneck arm curving out and down.
        add_bevel_box(lb, (lx - 0.07, ly + 0.02, wall), (lx + 0.07, ly + 0.22, wall + 0.03), "iron-mid", bevel=0.008)
        arm = [(lx, ly + 0.12, wall + 0.03)]
        for i in range(1, 9):
            t = i / 8
            a = math.pi * 0.5 * t
            arm.append((lx, ly + 0.12 + 0.12 * math.sin(a), wall + 0.03 + 0.3 * (1 - math.cos(a)) + 0.06 * t))
        arm.append((lx, ly + 0.2, wall + 0.42))
        add_tube(lb, arm, 0.016, "iron", sides=6)
        # Enamel shade, the glowing bulb and its wire cage.
        sz = wall + 0.42
        add_lathe(lb, lx, ly - 0.02, sz, [(0.22, 0.02), (0.18, 0.06), (0.06, 0.17), (0.0, 0.19)], "door-green", sides=12)
        add_lathe(lb, lx, ly - 0.02, sz, [(-0.002, 0.18), (0.0, 0.16)], "door-trim", sides=12, cap_start=False)
        add_ellipsoid(lb, (lx, ly - 0.08, sz), (0.075, 0.09, 0.075), "bulb", segs=10, rings=5)
        for k in range(6):
            a = 2 * math.pi * k / 6
            cage = [(lx + 0.15 * math.cos(a) * math.sin(t), ly - 0.02 - 0.17 * (1 - math.cos(t)) , sz + 0.15 * math.sin(a) * math.sin(t)) for t in [math.pi * 0.5 * j / 5 for j in range(6)]]
            add_tube(lb, cage, 0.006, "iron", sides=4, cap_start=False, cap_end=False)
        ring = [(lx + 0.15 * math.cos(2 * math.pi * k / 12), ly - 0.13, sz + 0.15 * math.sin(2 * math.pi * k / 12)) for k in range(13)]
        add_tube(lb, ring, 0.006, "iron", sides=4, cap_start=False, cap_end=False)
        # Moths round it (it buzzes).
        for mx_, my_, mz_ in ((0.24, -0.05, 0.1), (-0.2, 0.08, 0.16), (0.08, -0.26, 0.2)):
            cx, cy, cz = lx + mx_, ly + my_, sz + mz_
            lb.plate([(cx, cy, cz), (cx - 0.04, cy + 0.025, cz), (cx - 0.035, cy - 0.02, cz)], "paper-old", (0, 0, 1))
            lb.plate([(cx, cy, cz), (cx + 0.04, cy + 0.03, cz), (cx + 0.035, cy - 0.015, cz)], "paper-old", (0, 0, 1))
        room.hotspot("lamp", lb.finish("lamp"), strict=False)

    # --- 13. The bins (`hit_bins`) ---

    def bins(self) -> None:
        wall, room, rng = self.wall, self.room, self.rng
        bb = room.body()
        bay = wall - BAY_DEPTH
        self.wheelie(bb, 3.25, bay + 0.42, "bin-green", "bin-green-shade", lid_open=0.0, yaw=-4.0)
        self.wheelie(bb, 4.12, bay + 0.44, "bin-grey", "bin-grey-shade", lid_open=24.0, yaw=6.0)
        # A dented galvanised dustbin out front, its lid askew and a fish skeleton on it.
        dx, dz = 2.62, wall + 0.42
        prof = [(0.0, 0.2), (0.05, 0.215), (0.07, 0.205), (0.24, 0.22), (0.26, 0.232), (0.28, 0.222), (0.5, 0.235), (0.52, 0.246), (0.54, 0.236), (0.64, 0.245), (0.66, 0.255)]
        add_lathe(bb, dx, 0.0, dz, prof, "galvanised", sides=14, squash=0.92)
        add_lathe(bb, dx, 0.66, dz, [(-0.002, 0.25), (0.0, 0.0)], "rubber", sides=14, cap_start=False, cap_end=False)
        add_box(bb, (dx - 0.08, 0.2, dz + 0.17), (dx + 0.06, 0.28, dz + 0.225), "galvanised-shade", rx=-8.0)
        for hx in (-1, 1):
            add_tube(bb, [(dx + hx * 0.23, 0.5, dz - 0.04), (dx + hx * 0.27, 0.53, dz), (dx + hx * 0.23, 0.5, dz + 0.04)], 0.01, "galvanised-shade", sides=4)
        lid_piv = (dx, 0.69, dz)
        add_lathe(bb, dx, 0.66, dz, [(0.0, 0.27), (0.03, 0.27), (0.06, 0.2), (0.09, 0.05), (0.1, 0.0)], "galvanised-shade", sides=14)
        add_tube(bb, [(dx - 0.06, 0.77, dz), (dx - 0.05, 0.8, dz), (dx + 0.05, 0.8, dz), (dx + 0.06, 0.77, dz)], 0.012, "galvanised", sides=5)
        # The fish: head, spine, ribs, tail.
        fx, fy, fz = dx - 0.02, 0.705, dz + 0.16
        bb.plate([(fx - 0.13, fy, fz), (fx - 0.07, fy + 0.002, fz - 0.035), (fx - 0.06, fy + 0.002, fz + 0.03)], "fish", UP)
        add_box(bb, (fx - 0.07, fy, fz - 0.005), (fx + 0.1, fy + 0.008, fz + 0.005), "fish")
        for k in range(5):
            rx_ = fx - 0.04 + k * 0.03
            add_box(bb, (rx_ - 0.004, fy, fz - 0.03), (rx_ + 0.004, fy + 0.006, fz + 0.03), "fish")
        bb.plate([(fx + 0.1, fy, fz), (fx + 0.15, fy + 0.002, fz - 0.035), (fx + 0.15, fy + 0.002, fz + 0.035)], "fish", UP)
        _ = lid_piv
        # Black bin bags slumped against the bins, knotted at the top.
        for cx, cz, rx_, ry_, rz_ in ((3.7, wall - 0.04, 0.26, 0.24, 0.22), (4.75, wall + 0.02, 0.3, 0.27, 0.24), (2.98, wall + 0.12, 0.2, 0.17, 0.18), (4.95, bay + 0.34, 0.24, 0.3, 0.2)):
            add_ellipsoid(bb, (cx, ry_ * 0.9, cz), (rx_, ry_, rz_), "bag", segs=10, rings=6, jitter=0.12, rng=rng)
            add_lathe(bb, cx + 0.02, ry_ * 1.75, cz, [(0.0, 0.05), (0.06, 0.02), (0.1, 0.035), (0.12, 0.0)], "bag", sides=6)
            bb.plate([(cx - rx_ * 0.5, ry_ * 1.3, cz + rz_ * 0.75), (cx - rx_ * 0.2, ry_ * 1.45, cz + rz_ * 0.7), (cx - rx_ * 0.3, ry_ * 0.95, cz + rz_ * 0.98)], "bag-shine", (0, 0.4, 1))
        # A flattened cardboard box leant against the bay's cheek.
        add_box(bb, (BAY_X0 + 0.04, 0.0, bay + 0.02), (BAY_X0 + 0.08, 0.72, bay + 0.42), "card", rz=-9.0, pivot=(BAY_X0 + 0.04, 0.0, bay))
        add_box(bb, (BAY_X0 + 0.075, 0.3, bay + 0.06), (BAY_X0 + 0.085, 0.44, bay + 0.38), "card-shade", rz=-9.0, pivot=(BAY_X0 + 0.04, 0.0, bay))
        room.hotspot("bins", bb.finish("bins"), strict=False)

    def wheelie(self, body: Body, cx: float, cz: float, part: str, shade: str, lid_open: float, yaw: float) -> None:
        """A wheelie bin facing the camera: a tapered body, a lid hinged at the back, wheels."""
        piv = (cx, 0.0, cz)
        h = 1.02
        wb, db = 0.52, 0.56  # at the base
        wt, dt = 0.6, 0.7  # at the top

        def rp(x: float, y: float, z: float) -> Point:
            return _rot_pt((cx + x, y, cz + z), piv, ry=yaw)

        body.hull([rp(sx * wb / 2, 0.06, sz * db / 2) for sx in (-1, 1) for sz in (-1, 1)] + [rp(sx * wt / 2, h - 0.04, sz * dt / 2 - 0.04) for sx in (-1, 1) for sz in (-1, 1)], part)
        # The rim under the lid, and moulded ribs down the front.
        body.hull([rp(sx * (wt / 2 + 0.02), y, sz * (dt / 2 + 0.02) - 0.04) for sx in (-1, 1) for sz in (-1, 1) for y in (h - 0.09, h - 0.03)], shade)
        for sx in (-0.17, 0.17):
            body.hull([rp(sx + dx, y, (db / 2 + (dt / 2 - 0.04 - db / 2) * (y - 0.06) / (h - 0.1)) + dz) for dx in (-0.03, 0.03) for y in (0.14, h - 0.12) for dz in (-0.01, 0.012)], shade)
        # The lid, hinged along the back top edge.
        hinge_z = -dt / 2 - 0.04 - 0.02
        lid_pts = []
        for sx in (-1, 1):
            for sz in (0.0, 1.0):
                for y in (0.0, 0.05):
                    p = (sx * (wt / 2 + 0.03), y, sz * (dt + 0.06))
                    a = math.radians(lid_open)
                    py = p[1] * math.cos(a) + p[2] * math.sin(a)
                    pz = -p[1] * math.sin(a) + p[2] * math.cos(a)
                    lid_pts.append(rp(p[0], h - 0.03 + py, hinge_z + pz))
        body.hull(lid_pts, shade)
        # Handle bar at the back and the wheels.
        add_tube(body, [rp(-wt / 2 + 0.06, h - 0.1, hinge_z - 0.06), rp(wt / 2 - 0.06, h - 0.1, hinge_z - 0.06)], 0.02, shade, sides=6)
        for sx in (-1, 1):
            c = rp(sx * (wb / 2 + 0.02), 0.1, -db / 2 + 0.02)
            add_lathe(body, c[0] - 0.03, c[1], c[2], [(0.0, 0.1), (0.06, 0.1)], "rubber", axis="x", sides=10)
        # A white house number painted on the front.
        f = rp(0.0, 0.64, db / 2 + (dt / 2 - 0.04 - db / 2) * 0.6 + 0.014)
        add_box(body, (f[0] - 0.09, f[1] - 0.05, f[2] - 0.004), (f[0] + 0.09, f[1] + 0.05, f[2] + 0.003), "paint", ry=yaw)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("alley", COLOURS, content=DEFAULT_CONTENT)
    Alley(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
