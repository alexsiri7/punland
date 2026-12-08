"""The Song Master's flat, his room above the High Street where the lesson happens.
docs/design/rooms/flat.svg is the layout: the green door down to the street on the left, violet
walls with a shaded right corner, the window onto the night street, a wooden chair and an old
upright piano. story/CANON.md (Places) describes it.

    blender -b --factory-startup --python art/blender/flat.py -- \\
        --out frontend/public/models/scenes/flat.glb \\
        [--previews docs/screenshots/blender/flat]

Built from scratch every run, in glTF axes, metres, placed in the reference art's scene pixels
through `cam_main` (lib/scene.py).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Euler, Matrix, Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import FRONT, UP, Room, box

# STYLE.md's indie-dusk palette and docs/design/rooms/flat.svg's tones for the flat.
COLOURS = {
    "boards": "#4A3A30",
    "boards-alt": "#45362C",
    "board-seams": "#3A2E26",
    "rug-main": "#6E4038",
    "rug-border": "#5A332D",
    "rug-gold": "#C99A54",
    "rug-teal": "#5FA39A",
    "rug-fringe": "#D9CDB4",
    "mat": "#5E5A62",
    "mat-edge": "#3A2E26",
    "wall": "#6E6478",
    "wall-stripe": "#695F73",
    "wall-side": "#5E566A",
    "wainscot": "#4A3A30",
    "wainscot-inset": "#3E3028",
    "rail": "#6E4628",
    "skirting": "#3A2E26",
    "cornice": "#2A1C1A",
    "cornice-trim": "#4A3A30",
    "window-frame": "#2A1C1A",
    "window-trim": "#3A2E26",
    "sill": "#6E4628",
    "curtain": "#5A332D",
    "curtain-fold": "#6E4038",
    "curtain-tie": "#C99A54",
    "dusk": "#2E3A52",
    "dusk-mid": "#4A4A5E",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "moon": "#FFE3A0",
    "window-glow": "#E8B566",
    "lamp-amber": "#C99A54",
    "door-frame": "#2A1C1A",
    "green-door": "#2F4A36",
    "door-field": "#2F4A36",
    "door-panel": "#23382F",
    "door-bevel": "#3E5E44",
    "brass": "#C9A86A",
    "gold": "#E3C58A",
    "piano": "#6E4628",
    "piano-trim": "#5A3A22",
    "piano-dark": "#3A2E26",
    "piano-warm": "#8A5A34",
    "felt-red": "#C8483B",
    "keys": "#D9CDB4",
    "black-keys": "#2F2D35",
    "paper": "#D9CDB4",
    "paper-bright": "#E8E4DC",
    "ink": "#2A1C1A",
    "iron": "#2F2D35",
    "iron-dark": "#1E1E24",
    "chair": "#8A5A34",
    "chair-trim": "#6E4628",
    "metronome": "#8A5A34",
    "lamp-shade": "#C99A54",
    "bulb": "#FFE3A0",
    "cord": "#16161A",
    "book-teal": "#5FA39A",
    "book-violet": "#8A7FA8",
    "book-red": "#C8483B",
    "book-green": "#3E5E44",
    "leaf": "#3E5E44",
    "stem": "#2F4A36",
    "terracotta": "#C98A6C",
}

#: The back wall's left extent (past the left view edge) and right corner x (metres).
LEFT_PX = -260
RIGHT_CORNER_X = 4.46
#: Closed-set left wall x (metres): past room.sides(wall)[0] so key-light shadows stay off-frame.
SHELL_LEFT = -8.6
#: The top of the back wall, above the view. There is no ceiling: the renderer's key light
#: shines down from above it, and a ceiling would throw the whole room into its shadow.
TOP_PX = -120
#: The window onto the street, a pixel rect on the back wall.
WINDOW = (480, 110, 180, 200)
#: The piano's pixel rect in the art, and the row its front stands on the boards at.
PIANO, PIANO_ROW = (900, 300, 260, 180), 500
#: The height of the piano's keys off the boards.
KEYS = 0.74
#: The chair's pixel rect in the art, and its turn (degrees about +Y) toward the piano.
CHAIR, CHAIR_TURN = (640, 420, 90, 110), 25
#: Where the lamp hangs: its column, and its depth, over the lesson.
LAMP, LAMP_DEPTH = 760, -1.6


# ---------------------------------------------------------------------------
# Sculpting helpers writing cleanly into lib.build.Body's bmesh (glTF axes)
# ---------------------------------------------------------------------------


def _ensure_slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def _paint_faces(
    body: Body,
    faces: Sequence[bmesh.types.BMFace],
    part: str,
    *,
    smooth: bool = False,
    recalc_normals: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    slot = _ensure_slot(body, part)
    for f in faces:
        f.material_index = slot
        f.smooth = smooth
    if recalc_normals and faces:
        bmesh.ops.recalc_face_normals(body.bm, faces=faces)
    return faces


def _transform_verts(
    verts: Sequence[bmesh.types.BMVert],
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> None:
    if rot_xyz == (0.0, 0.0, 0.0):
        return
    # Build glTF-space rotation then map to Blender space via (x, -z, y).
    rx, ry, rz = (math.radians(a) for a in rot_xyz)
    rot_gltf = Euler((rx, ry, rz), "XYZ").to_matrix()
    piv = Vector(pivot) if pivot is not None else Vector((0.0, 0.0, 0.0))
    for v in verts:
        g = Vector((v.co.x, v.co.z, -v.co.y))
        g = piv + rot_gltf @ (g - piv)
        v.co = blender(tuple(g))


def add_bevel_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.01,
    segs: int = 1,
    smooth_bevel: bool = False,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pivot: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Axis-aligned box between `low` and `high` (glTF coords) with clean beveled edges."""
    bm = body.bm
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    if sx <= 1e-6 or sy <= 1e-6 or sz <= 1e-6:
        return []
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    # In Blender coords: X=x, Y=-z, Z=y.
    mat = Matrix.Translation(blender((cx, cy, cz))) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    orig_faces = set({f for v in verts for f in v.link_faces})
    slot = _ensure_slot(body, part)
    for f in orig_faces:
        f.material_index = slot

    max_b = 0.45 * min(sx, sy, sz)
    b = min(bevel, max_b)
    if b > 1e-5 and segs > 0:
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=b,
            offset_type="OFFSET",
            segments=segs,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        bev_faces = {f for f in bev["faces"] if f.is_valid}
        bev_verts = [v for v in bev["verts"] if v.is_valid]
        touched_faces = {f for v in bev_verts for f in v.link_faces if f.is_valid}
        all_faces = list((orig_faces | bev_faces | touched_faces) & set(bm.faces))
        all_verts = list({v for f in all_faces for v in f.verts if v.is_valid})
    else:
        all_faces = list(orig_faces)
        all_verts = list(verts)
        bev_faces = set()

    if rot_xyz != (0.0, 0.0, 0.0):
        _transform_verts(all_verts, rot_xyz, pivot or (cx, cy, cz))

    _paint_faces(body, all_faces, part, smooth=False, recalc_normals=True)
    if smooth_bevel and bev_faces:
        for f in bev_faces:
            f.smooth = True
    return all_faces


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    cap_flat: bool = True,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed tube through equal-length `rings` (glTF coords)."""
    bm = body.bm
    n = len(rings[0])
    v_rings = [[bm.verts.new(blender(p)) for p in r] for r in rings]
    side_faces: list[bmesh.types.BMFace] = []
    cap_faces: list[bmesh.types.BMFace] = []

    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for i in range(n):
            j = (i + 1) % n
            try:
                side_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
            except ValueError:
                pass

    if cap_start:
        r0 = v_rings[0]
        if pole_start is not None:
            pv = bm.verts.new(blender(pole_start))
            for i in range(n):
                j = (i + 1) % n
                try:
                    cap_faces.append(bm.faces.new((pv, r0[j], r0[i])))
                except ValueError:
                    pass
        else:
            try:
                cap_faces.append(bm.faces.new(list(reversed(r0))))
            except ValueError:
                pass

    if cap_end:
        rn = v_rings[-1]
        if pole_end is not None:
            pv = bm.verts.new(blender(pole_end))
            for i in range(n):
                j = (i + 1) % n
                try:
                    cap_faces.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass
        else:
            try:
                cap_faces.append(bm.faces.new(list(rn)))
            except ValueError:
                pass

    all_faces = side_faces + cap_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc_normals=True)
    if cap_flat:
        for f in cap_faces:
            f.smooth = False
    return all_faces


def add_lathe(
    body: Body,
    origin: Point,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    segs: int = 16,
    axis: str = "y",
    smooth: bool = True,
    cap_start: bool = True,
    cap_end: bool = True,
    cap_flat: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves `(t, radius)` pairs around `axis` ('x', 'y', or 'z') from `origin`."""
    ox, oy, oz = origin
    rings: list[list[Point]] = []
    for t, r in profile:
        r = max(1e-4, r)
        ring_pts: list[Point] = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = r * math.cos(a), r * math.sin(a)
            if axis == "y":
                ring_pts.append((ox + ca, oy + t, oz + sa))
            elif axis == "z":
                ring_pts.append((ox + ca, oy + sa, oz + t))
            else:
                ring_pts.append((ox + t, oy + ca, oz + sa))
        rings.append(ring_pts)
    return add_loft(
        body,
        rings,
        part,
        cap_start=cap_start,
        cap_end=cap_end,
        smooth=smooth,
        cap_flat=cap_flat,
    )


def add_curved_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float | tuple[float, float]],
    part: str,
    *,
    sides: int = 10,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> list[bmesh.types.BMFace]:
    """Lofts a smooth (optionally elliptical) tube along a 3D polyline `spine`."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    hint = Vector(up_hint).normalized()
    rings: list[list[Point]] = []
    prev_n = None

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()

        if prev_n is None:
            ref = hint if abs(t_vec.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = (ref - t_vec * ref.dot(t_vec)).normalized()
        else:
            n_vec = prev_n - t_vec * prev_n.dot(t_vec)
            if n_vec.length < 1e-5:
                n_vec = Vector((1.0, 0.0, 0.0))
            n_vec.normalize()
        prev_n = n_vec
        b_vec = t_vec.cross(n_vec).normalized()

        r = radii[i]
        rn, rb = (r, r) if isinstance(r, (int, float)) else r
        rings.append([
            tuple(p + n_vec * (rn * math.cos(a)) + b_vec * (rb * math.sin(a)))
            for a in (2 * math.pi * k / sides for k in range(sides))
        ])

    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_profile_extrude(
    body: Body,
    start: Point,
    end: Point,
    profile_yz: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Extrudes a closed 2D cross-section `(up_offset, out_offset)` from `start` to `end`
    along a horizontal run, where `out = along x up` points into the room."""
    a, b = Vector(start), Vector(end)
    along = (b - a).normalized()
    up = Vector((0.0, 1.0, 0.0))
    out = along.cross(up).normalized()
    r0 = [tuple(a + up * dy + out * dz) for dy, dz in profile_yz]
    r1 = [tuple(b + up * dy + out * dz) for dy, dz in profile_yz]
    return add_loft(body, [r0, r1], part, cap_start=True, cap_end=True, smooth=smooth)


def add_solid_sheet(
    body: Body,
    outer_grid: Sequence[Sequence[Point]],
    inner_grid: Sequence[Sequence[Point]],
    part: str,
    *,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Watertight solid cloth/page/leaf shell between outer and inner (rows x cols) grids."""
    bm = body.bm
    rows, cols = len(outer_grid), len(outer_grid[0])
    vo = [[bm.verts.new(blender(p)) for p in row] for row in outer_grid]
    vi = [[bm.verts.new(blender(p)) for p in row] for row in inner_grid]
    faces: list[bmesh.types.BMFace] = []
    rim_faces: list[bmesh.types.BMFace] = []

    for r in range(rows - 1):
        for c in range(cols - 1):
            faces.append(bm.faces.new((vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c])))
            faces.append(bm.faces.new((vi[r][c + 1], vi[r][c], vi[r + 1][c], vi[r + 1][c + 1])))
    for c in range(cols - 1):
        rim_faces.append(bm.faces.new((vo[0][c + 1], vo[0][c], vi[0][c], vi[0][c + 1])))
        rim_faces.append(bm.faces.new((vo[-1][c], vo[-1][c + 1], vi[-1][c + 1], vi[-1][c])))
    for r in range(rows - 1):
        rim_faces.append(bm.faces.new((vo[r][0], vo[r + 1][0], vi[r + 1][0], vi[r][0])))
        rim_faces.append(bm.faces.new((vo[r + 1][-1], vo[r][-1], vi[r][-1], vi[r + 1][-1])))

    all_faces = faces + rim_faces
    _paint_faces(body, all_faces, part, smooth=smooth, recalc_normals=True)
    for f in rim_faces:
        f.smooth = False
    return all_faces


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("flat", COLOURS)
    flat = Flat(room)
    flat.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


class Flat:
    """The Song Master's flat: enclosed architectural shell with right return corner, vintage
    wainscoting and mouldings, woven area rug, sculpted Victorian green door (`hit_door`),
    recessed sash window onto the dusk skyline, upright piano, chair and props. Each major prop
    group is exported as its own spatially bounded mesh so Three.js bounding-box culling keeps
    raycasting and shadow-map fitting fast."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        #: The back wall's interior face, where the floor meets it in the art.
        self.wall = self.lens.depth_at(480)
        self.wall_left = self.lens.at(LEFT_PX, 480, self.wall).x
        self.wall_right = RIGHT_CORNER_X
        self.wall_top = self.lens.at(640, TOP_PX, self.wall).y
        self.wainscot_y = self.lens.at(640, 400, self.wall).y
        #: Shared door architrave outer x-bounds (aligned to hit_door's [60..222] screen rect).
        self.door_front_d = 0.075
        self.door_l = self.lens.at(60, 220, self.wall + self.door_front_d).x
        self.door_r = self.lens.at(220, 480, self.wall + self.door_front_d).x
        self.body = room.body()

    def _part_mesh(self, name: str, builder, *, hotspot: bool = False):
        """Runs `builder` into a fresh spatially bounded mesh named `name`."""
        prev = self.body
        self.body = self.room.body()
        builder()
        obj = self.body.finish(name)
        if hotspot:
            self.room.hotspot(name, obj, strict=False)
        self.body = prev
        return obj

    def build_all(self) -> None:
        """Builds the room shell and each spatially localized prop mesh."""
        self.ground()
        self.walls()
        self.body.finish("flat")
        self._part_mesh("shell", self.shell)
        self._part_mesh("scroll-stand", self._scroll_stand)
        self._part_mesh("rug", self._rug)
        self.outside()
        self.door()
        self._part_mesh("window", self.window, hotspot=True)
        self._part_mesh("curtain-rod", self._curtain_rod)
        self._part_mesh("curtain-left", lambda: self._curtain_side(-1))
        self._part_mesh("curtain-right", lambda: self._curtain_side(1))
        self._part_mesh("radiator", self.radiator)
        self._part_mesh("score", self.score, hotspot=True)
        self._part_mesh("gold-record", self.gold_record, hotspot=True)
        self._part_mesh("right-poster", self.right_poster)
        self._part_mesh("piano-shelf", self.piano_shelf)
        self._part_mesh("cabinet", self.cabinet)
        piano = self._part_mesh("piano", self.piano)
        stool = self._part_mesh("piano-stool", self.piano_stool)
        self.room.hotspot("piano", piano, stool, strict=False)
        self._part_mesh("corner-plant", self.corner_plant)
        self._part_mesh("chair", self.chair, hotspot=True)
        self._part_mesh("lamp", self.lamp)

    # --- The floor, floorboards, doormat and woven area rug. -------------------------------------

    def ground(self) -> None:
        """`floor` contract mesh, staggered floorboards with subtle plank tone variation,
        entrance doormat, and a woven vintage area rug anchoring the lesson space."""
        room, wall, body = self.room, self.wall, self.body
        room.floor([(-14, wall), (14, wall), (14, FRONT), (-14, FRONT)], "boards")
        body.plate([(-14, 0, FRONT), (14, 0, FRONT), (14, 0, 4), (-14, 0, 4)], "boards", UP)

        # Staggered floorboard rows clipped cleanly inside the right return wall (x <= wall_right)
        z, row = wall, 0
        plank_d = 0.42
        x_max = self.wall_right + 0.02
        fz = room.front
        body.plate([(SHELL_LEFT, 0, FRONT), (x_max, 0, FRONT), (x_max, 0, fz), (SHELL_LEFT, 0, fz)], "boards", UP)
        while z < fz:
            z_next = min(z + plank_d, fz)
            # Alternate subtle dark/warm boards across a staggered joint pattern.
            offset = (row * 1.37) % 2.4
            x = SHELL_LEFT + offset
            idx = row
            while x < x_max - 0.05:
                plank_w = 2.1 + 0.55 * ((idx * 3 + row) % 3)
                x_end = min(x + plank_w, x_max)
                if (idx + row) % 2 == 1:
                    body.plate(
                        [
                            (x + 0.012, 0.0012, z + 0.012),
                            (x_end - 0.012, 0.0012, z + 0.012),
                            (x_end - 0.012, 0.0012, z_next - 0.012),
                            (x + 0.012, 0.0012, z_next - 0.012),
                        ],
                        "boards-alt",
                        UP,
                    )
                # Cross seam between planks (inside room bounds)
                if x_end < x_max - 0.02:
                    body.plate(
                        [
                            (x_end - 0.009, 0.0022, z),
                            (x_end + 0.009, 0.0022, z),
                            (x_end + 0.009, 0.0022, z_next),
                            (x_end - 0.009, 0.0022, z_next),
                        ],
                        "board-seams",
                        UP,
                    )
                x = x_end
                idx += 1
            # Long seam along the room
            body.plate(
                [
                    (SHELL_LEFT, 0.0022, z_next - 0.009),
                    (x_max, 0.0022, z_next - 0.009),
                    (x_max, 0.0022, z_next + 0.009),
                    (SHELL_LEFT, 0.0022, z_next + 0.009),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Entrance woven doormat centered cleanly under the green door (well behind start point).
        d_left = self.door_l + 0.03
        d_right = self.door_r - 0.03
        add_bevel_box(
            body,
            (d_left, 0.0, wall + 0.08),
            (d_right, 0.014, wall + 0.62),
            "mat-edge",
            bevel=0.005,
            segs=1,
        )
        add_bevel_box(
            body,
            (d_left + 0.05, 0.006, wall + 0.13),
            (d_right - 0.05, 0.016, wall + 0.57),
            "mat",
            bevel=0.004,
            segs=1,
        )

    def _rug(self) -> None:
        """Low-profile woven area rug spanning the lesson zone with bordered bands, geometric
        diamond medallion, and fringed ends."""
        body = self.body
        rx0, rx1 = -0.75, 3.65
        rz0, rz1 = -2.72, -0.82
        rcx, rcz = 0.5 * (rx0 + rx1), 0.5 * (rz0 + rz1)

        # Base rug body with crisp beveled hem
        add_bevel_box(body, (rx0, 0.0, rz0), (rx1, 0.007, rz1), "rug-border", bevel=0.003, segs=1)
        # Outer warm amber border band
        add_bevel_box(
            body,
            (rx0 + 0.11, 0.002, rz0 + 0.10),
            (rx1 - 0.11, 0.0082, rz1 - 0.10),
            "rug-gold",
            bevel=0.002,
            segs=1,
        )
        # Main brick-red field
        add_bevel_box(
            body,
            (rx0 + 0.18, 0.003, rz0 + 0.16),
            (rx1 - 0.18, 0.0092, rz1 - 0.16),
            "rug-main",
            bevel=0.002,
            segs=1,
        )
        # Inner subtle border frame line
        for a, b in (
            ((rx0 + 0.28, 0.0094, rz0 + 0.24), (rx1 - 0.28, 0.0102, rz0 + 0.27)),
            ((rx0 + 0.28, 0.0094, rz1 - 0.27), (rx1 - 0.28, 0.0102, rz1 - 0.24)),
            ((rx0 + 0.28, 0.0094, rz0 + 0.24), (rx0 + 0.31, 0.0102, rz1 - 0.24)),
            ((rx1 - 0.31, 0.0094, rz0 + 0.24), (rx1 - 0.28, 0.0102, rz1 - 0.24)),
        ):
            body.hull(box(a, b), "rug-border")

        # Central diamond medallion + companion flanking lozenges (spray-teal + amber)
        for mx, sx, sz in ((rcx, 0.62, 0.42), (rcx - 1.15, 0.34, 0.24), (rcx + 1.15, 0.34, 0.24)):
            outer_d = [
                (mx, 0.0102, rcz - sz),
                (mx + sx, 0.0102, rcz),
                (mx, 0.0102, rcz + sz),
                (mx - sx, 0.0102, rcz),
            ]
            body.plate(outer_d, "rug-gold", UP)
            mid_d = [
                (mx, 0.0108, rcz - sz * 0.72),
                (mx + sx * 0.72, 0.0108, rcz),
                (mx, 0.0108, rcz + sz * 0.72),
                (mx - sx * 0.72, 0.0108, rcz),
            ]
            body.plate(mid_d, "rug-teal", UP)
            inner_d = [
                (mx, 0.0114, rcz - sz * 0.34),
                (mx + sx * 0.34, 0.0114, rcz),
                (mx, 0.0114, rcz + sz * 0.34),
                (mx - sx * 0.34, 0.0114, rcz),
            ]
            body.plate(inner_d, "rug-border", UP)

        # Tassel fringe along left and right edges of the rug (fine warm woven tassels)
        n_fringe = 22
        for i in range(n_fringe):
            fz = rz0 + 0.04 + (rz1 - rz0 - 0.08) * i / (n_fringe - 1)
            for fx0, fx1 in ((rx0 - 0.055, rx0 + 0.004), (rx1 - 0.004, rx1 + 0.055)):
                body.plate(
                    [
                        (fx0, 0.003, fz - 0.009),
                        (fx1, 0.003, fz - 0.009),
                        (fx1, 0.003, fz + 0.009),
                        (fx0, 0.003, fz + 0.009),
                    ],
                    "rug-gold",
                    UP,
                )

    # --- The architectural shell: back wall, right corner return, mouldings, wainscoting. --------

    def walls(self) -> None:
        """The violet back wall (open for the recessed window), subtle Victorian wallpaper
        striping, stepped crown cornice and picture rail, recessed panelled wainscoting with
        profiled dado rail and skirting, and the right-side return corner wall from flat.svg."""
        body, lens, wall = self.body, self.lens, self.wall
        wx, wy, ww, wh = WINDOW
        win_l = lens.at(wx, wy, wall).x
        win_r = lens.at(wx + ww, wy, wall).x
        win_bot = lens.at(wx, wy + wh, wall).y
        win_top = lens.at(wx, wy, wall).y

        # Back wall masonry/plaster slabs around the window opening (thick 0.28 m shell)
        wall_d = 0.28
        for x0, x1, y0, y1 in (
            (self.wall_left, win_l, 0.0, self.wall_top),
            (win_r, self.wall_right + 0.22, 0.0, self.wall_top),
            (win_l, win_r, win_top, self.wall_top),
            (win_l, win_r, 0.0, win_bot),
        ):
            add_bevel_box(body, (x0, y0, wall - wall_d), (x1, y1, wall), "wall", bevel=0.0, segs=0)

        # Subtle Victorian wallpaper stripes on the upper back wall (2 mm proud, clean tone rhythm)
        stripe_top = lens.at(640, 14, wall).y
        stripe_bot = self.wainscot_y + 0.05
        sx = self.wall_left + 0.25
        while sx < self.wall_right - 0.15:
            sw = 0.24
            sx1 = min(sx + sw, self.wall_right - 0.02)
            # Clip around the window opening cleanly
            if sx1 <= win_l - 0.04 or sx >= win_r + 0.04:
                body.plate(
                    [
                        (sx, stripe_bot, wall + 0.002),
                        (sx1, stripe_bot, wall + 0.002),
                        (sx1, stripe_top, wall + 0.002),
                        (sx, stripe_top, wall + 0.002),
                    ],
                    "wall-stripe",
                    (0, 0, 1),
                )
            else:
                if win_top + 0.06 < stripe_top:
                    body.plate(
                        [
                            (sx, win_top + 0.06, wall + 0.002),
                            (sx1, win_top + 0.06, wall + 0.002),
                            (sx1, stripe_top, wall + 0.002),
                            (sx, stripe_top, wall + 0.002),
                        ],
                        "wall-stripe",
                        (0, 0, 1),
                    )
                if stripe_bot < win_bot - 0.06:
                    body.plate(
                        [
                            (sx, stripe_bot, wall + 0.002),
                            (sx1, stripe_bot, wall + 0.002),
                            (sx1, win_bot - 0.06, wall + 0.002),
                            (sx, win_bot - 0.06, wall + 0.002),
                        ],
                        "wall-stripe",
                        (0, 0, 1),
                    )
            sx += 0.56

        # Right-side return corner wall (matching flat.svg's shaded corner, clearing walkable TR)
        # Runs from back-right corner all the way to the closed-set front wall behind cam_main.
        rc_z0, rc_z1 = wall, self.room.front
        rc_x0, rc_x1 = self.wall_right, self.wall_right + 0.22
        add_bevel_box(
            body,
            (rc_x0, 0.0, rc_z0 - wall_d),
            (rc_x1, self.wall_top, rc_z1),
            "wall-side",
            bevel=0.0,
            segs=0,
        )
        # Subtle corner timber trim bead along the interior corner seam
        add_bevel_box(
            body,
            (rc_x0 - 0.028, 0.0, wall),
            (rc_x0 + 0.005, self.wall_top, wall + 0.028),
            "cornice-trim",
            bevel=0.006,
            segs=1,
        )

        # Stepped Victorian crown cornice along back wall and right return wall
        cornice_y = lens.at(640, 2, wall).y
        # Back-wall cornice profile (out = +Z when running +X from wall_left to wall_right)
        cornice_prof = [
            (0.0, 0.0),
            (0.0, 0.14),
            (-0.045, 0.14),
            (-0.075, 0.105),
            (-0.115, 0.075),
            (-0.135, 0.035),
            (-0.135, 0.0),
        ]
        add_profile_extrude(
            body,
            (self.wall_left, cornice_y + 0.05, wall),
            (self.wall_right, cornice_y + 0.05, wall),
            cornice_prof,
            "cornice",
        )
        # Lighter step trim strip under the cornice
        add_bevel_box(
            body,
            (self.wall_left, cornice_y - 0.11, wall),
            (self.wall_right, cornice_y - 0.078, wall + 0.048),
            "cornice-trim",
            bevel=0.008,
            segs=1,
        )
        # Right return wall cornice (running from back wall forward, so along=+Z -> out=-X into room)
        add_profile_extrude(
            body,
            (rc_x0, cornice_y + 0.05, wall),
            (rc_x0, cornice_y + 0.05, rc_z1),
            cornice_prof,
            "cornice",
        )
        add_bevel_box(
            body,
            (rc_x0 - 0.048, cornice_y - 0.11, wall),
            (rc_x0, cornice_y - 0.078, rc_z1),
            "cornice-trim",
            bevel=0.008,
            segs=1,
        )

        # Wooden picture rail ~0.34 m below cornice (for picture wires to hang from!)
        pic_rail_y = cornice_y - 0.34
        add_bevel_box(
            body,
            (self.wall_left, pic_rail_y - 0.022, wall),
            (self.wall_right, pic_rail_y + 0.018, wall + 0.030),
            "rail",
            bevel=0.007,
            segs=1,
        )
        add_bevel_box(
            body,
            (rc_x0 - 0.030, pic_rail_y - 0.022, wall),
            (rc_x0, pic_rail_y + 0.018, rc_z1),
            "rail",
            bevel=0.007,
            segs=1,
        )

        # Panelled wainscoting under its profiled dado rail (broken cleanly for the door)
        door_l, door_r = self.door_l, self.door_r
        wy_top = self.wainscot_y

        for x0, x1 in ((self.wall_left, door_l), (door_r, self.wall_right)):
            # Backing board
            add_bevel_box(body, (x0, 0.0, wall), (x1, wy_top, wall + 0.024), "wainscot", bevel=0.0, segs=0)
            # Profiled dado / chair rail cap overhanging the wainscot
            dado_prof = [
                (0.0, 0.0),
                (0.0, 0.068),
                (0.022, 0.068),
                (0.048, 0.054),
                (0.058, 0.022),
                (0.058, 0.0),
            ]
            add_profile_extrude(body, (x0, wy_top - 0.01, wall), (x1, wy_top - 0.01, wall), dado_prof, "rail")
            # Under-dado shadow cove strip
            add_bevel_box(
                body,
                (x0, wy_top - 0.034, wall + 0.020),
                (x1, wy_top - 0.010, wall + 0.042),
                "skirting",
                bevel=0.005,
                segs=1,
            )
            # Skirting board with beveled top lip
            skirt_prof = [
                (0.0, 0.0),
                (0.0, 0.050),
                (0.105, 0.050),
                (0.130, 0.032),
                (0.130, 0.0),
            ]
            add_profile_extrude(body, (x0, 0.0, wall), (x1, 0.0, wall), skirt_prof, "skirting")

        # Recessed wainscoting panels along the back wall (right of door, and left of door)
        self._wainscot_panels_back(door_r + 0.10, self.wall_right - 0.08, 0.165, wy_top - 0.065)
        self._wainscot_panels_back(self.wall_left + 0.10, door_l - 0.08, 0.165, wy_top - 0.065)

        # Right return wall wainscot, dado rail, skirting, and panels
        add_bevel_box(
            body, (rc_x0 - 0.024, 0.0, wall), (rc_x0, wy_top, rc_z1), "wainscot", bevel=0.0, segs=0
        )
        dado_prof = [
            (0.0, 0.0),
            (0.0, 0.068),
            (0.022, 0.068),
            (0.048, 0.054),
            (0.058, 0.022),
            (0.058, 0.0),
        ]
        add_profile_extrude(body, (rc_x0, wy_top - 0.01, wall), (rc_x0, wy_top - 0.01, rc_z1), dado_prof, "rail")
        skirt_prof = [
            (0.0, 0.0),
            (0.0, 0.050),
            (0.105, 0.050),
            (0.130, 0.032),
            (0.130, 0.0),
        ]
        add_profile_extrude(body, (rc_x0, 0.0, wall), (rc_x0, 0.0, rc_z1), skirt_prof, "skirting")
        # Return wall recessed wainscot panels
        pz = wall + 0.14
        while pz + 0.65 < rc_z1:
            pz1 = pz + 0.62
            add_bevel_box(
                body,
                (rc_x0 - 0.034, 0.165, pz),
                (rc_x0 - 0.020, wy_top - 0.065, pz1),
                "wainscot-inset",
                bevel=0.006,
                segs=1,
            )
            add_bevel_box(
                body,
                (rc_x0 - 0.042, 0.215, pz + 0.055),
                (rc_x0 - 0.026, wy_top - 0.115, pz1 - 0.055),
                "wainscot",
                bevel=0.008,
                segs=1,
            )
            pz = pz1 + 0.14

        # Subtle vertical wallpaper stripes on the right return wall
        sz = wall + 0.24
        while sz < rc_z1 - 0.20:
            sz1 = min(sz + 0.24, rc_z1 - 0.04)
            body.plate(
                [
                    (rc_x0 - 0.002, stripe_bot, sz),
                    (rc_x0 - 0.002, stripe_bot, sz1),
                    (rc_x0 - 0.002, stripe_top, sz1),
                    (rc_x0 - 0.002, stripe_top, sz),
                ],
                "wall-stripe",
                (-1, 0, 0),
            )
            sz += 0.56

    def shell(self) -> None:
        """Airtight closed-set enclosure (#232) and dressing for the side and front walls so
        close-ups and reverse.png read as the same lived-in Victorian music flat with zero sky."""
        room, wall, body = self.room, self.wall, self.body
        left_min, _ = room.sides(wall)
        if SHELL_LEFT > left_min:
            raise ValueError(f"left wall {SHELL_LEFT} is inside {left_min}")
        rc = self.wall_right
        fz = room.front
        wy_top = self.wainscot_y
        cornice_y = self.lens.at(640, 2, wall).y
        pic_rail_y = cornice_y - 0.34
        stripe_top = self.lens.at(640, 14, wall).y
        stripe_bot = wy_top + 0.05

        # Back wall extension to SHELL_LEFT + left wall + tall front wall (no ceiling over the room
        # so the key light illuminates the interior; front wall raised to 6.6 m behind cam_main so
        # reverse.png shows zero void while overview.png keeps an open look inside).
        add_bevel_box(body, (SHELL_LEFT - 0.22, 0.0, wall - 0.28), (self.wall_left + 0.02, self.wall_top, wall), "wall", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT - 0.22, 0.0, wall - 0.28), (SHELL_LEFT, self.wall_top, fz + 0.22), "wall-side", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT - 0.22, self.wall_top, 2.5), (SHELL_LEFT, 6.6, fz + 0.22), "wall-side", bevel=0.0, segs=0)
        add_bevel_box(body, (rc, self.wall_top, 2.5), (rc + 0.22, 6.6, fz + 0.22), "wall-side", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT - 0.22, 0.0, fz), (rc + 0.22, 6.6, fz + 0.22), "wall", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT - 0.22, -0.20, wall - 0.28), (rc + 0.22, -0.002, fz + 0.22), "boards", bevel=0.0, segs=0)

        # Left wall trim: wainscot, dado rail, skirting, cornice, picture rail & stripes
        add_bevel_box(body, (SHELL_LEFT, 0.0, wall), (SHELL_LEFT + 0.024, wy_top, fz), "wainscot", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT, wy_top - 0.02, wall), (SHELL_LEFT + 0.064, wy_top + 0.045, fz), "rail", bevel=0.006, segs=1)
        add_bevel_box(body, (SHELL_LEFT, 0.0, wall), (SHELL_LEFT + 0.052, 0.13, fz), "skirting", bevel=0.005, segs=1)
        add_bevel_box(body, (SHELL_LEFT, cornice_y - 0.08, wall), (SHELL_LEFT + 0.12, cornice_y + 0.06, fz), "cornice", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT, pic_rail_y - 0.02, wall), (SHELL_LEFT + 0.03, pic_rail_y + 0.018, fz), "rail", bevel=0.005, segs=1)

        # Front wall (facing -Z toward reverse.png): full wainscot, panels, dado, skirting, stripes,
        # picture rail & crown cornice matching the back wall.
        add_bevel_box(body, (SHELL_LEFT, 0.0, fz - 0.024), (rc, wy_top, fz), "wainscot", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT, wy_top - 0.02, fz - 0.068), (rc, wy_top + 0.048, fz), "rail", bevel=0.008, segs=1)
        add_bevel_box(body, (SHELL_LEFT, 0.0, fz - 0.055), (rc, 0.13, fz), "skirting", bevel=0.006, segs=1)
        add_bevel_box(body, (SHELL_LEFT, cornice_y - 0.08, fz - 0.12), (rc, cornice_y + 0.06, fz), "cornice", bevel=0.0, segs=0)
        add_bevel_box(body, (SHELL_LEFT, cornice_y - 0.11, fz - 0.05), (rc, cornice_y - 0.078, fz), "cornice-trim", bevel=0.006, segs=1)
        add_bevel_box(body, (SHELL_LEFT, pic_rail_y - 0.022, fz - 0.032), (rc, pic_rail_y + 0.018, fz), "rail", bevel=0.006, segs=1)

        px = SHELL_LEFT + 0.25
        while px + 0.72 < rc - 0.15:
            px1 = px + 0.68
            add_bevel_box(body, (px, 0.165, fz - 0.036), (px1, wy_top - 0.065, fz - 0.020), "wainscot-inset", bevel=0.005, segs=1)
            add_bevel_box(body, (px + 0.05, 0.215, fz - 0.044), (px1 - 0.05, wy_top - 0.115, fz - 0.026), "wainscot", bevel=0.007, segs=1)
            px = px1 + 0.14

        sx = SHELL_LEFT + 0.25
        while sx < rc - 0.15:
            sx1 = min(sx + 0.24, rc - 0.04)
            body.plate(
                [(sx, stripe_bot, fz - 0.004), (sx, stripe_top, fz - 0.004), (sx1, stripe_top, fz - 0.004), (sx1, stripe_bot, fz - 0.004)],
                "wall-stripe",
                (0, 0, -1),
            )
            sx += 0.56

        # Front wall centerpiece: framed vintage conservatory notice with hanging wires & flanking
        # framed concert prints + brass sconces (visible in reverse.png)
        fx0, fx1, fy0, fy1 = -1.25, 1.25, 1.62, 2.52
        add_bevel_box(body, (fx0, fy0, fz - 0.048), (fx1, fy1, fz), "piano-dark", bevel=0.008, segs=1)
        add_bevel_box(body, (fx0 + 0.06, fy0 + 0.06, fz - 0.052), (fx1 - 0.06, fy1 - 0.06, fz - 0.035), "brass", bevel=0.004, segs=1)
        add_bevel_box(body, (fx0 + 0.09, fy0 + 0.09, fz - 0.054), (fx1 - 0.09, fy1 - 0.09, fz - 0.042), "paper", bevel=0.0, segs=0)
        add_bevel_box(body, (fx0 + 0.24, 2.02, fz - 0.058), (fx1 - 0.24, 2.045, fz - 0.052), "rug-main", bevel=0.0, segs=0)
        for wx in (fx0 + 0.28, fx1 - 0.28):
            add_curved_tube(body, [(wx, pic_rail_y - 0.01, fz - 0.018), (wx, fy1 - 0.01, fz - 0.018)], [0.004, 0.004], "cord", sides=4, smooth=False)
        room.sign("flat-front-title", "THE SONG MASTER", "ink", 0.16, (0.0, 2.23, fz - 0.058), turn=(0.0, 180.0, 0.0), spacing=1.12)
        room.sign("flat-front-sub", "LESSONS BY APPOINTMENT", "rug-main", 0.105, (0.0, 1.84, fz - 0.058), turn=(0.0, 180.0, 0.0), spacing=1.08)

        # Flanking framed gold-record / concert prints & warm brass wall sconces on the front wall
        for side_x, accent in ((-2.65, "book-teal"), (2.65, "rug-main")):
            px0, px1, py0, py1 = side_x - 0.44, side_x + 0.44, 1.56, 2.58
            add_bevel_box(body, (px0, py0, fz - 0.042), (px1, py1, fz), "piano-dark", bevel=0.007, segs=1)
            add_bevel_box(body, (px0 + 0.05, py0 + 0.05, fz - 0.046), (px1 - 0.05, py1 - 0.05, fz - 0.032), "paper", bevel=0.0, segs=0)
            add_bevel_box(body, (px0 + 0.11, py0 + 0.18, fz - 0.050), (px1 - 0.11, py1 - 0.14, fz - 0.044), accent, bevel=0.0, segs=0)
            add_lathe(body, (side_x, 0.5 * (py0 + py1) + 0.02, fz - 0.052), [(0.0, 0.18), (0.008, 0.18)], "gold", segs=16, axis="z", smooth=True)
            add_lathe(body, (side_x, 0.5 * (py0 + py1) + 0.02, fz - 0.056), [(0.0, 0.05), (0.006, 0.05)], "felt-red", segs=12, axis="z", smooth=True)
            for wx in (px0 + 0.14, px1 - 0.14):
                add_curved_tube(body, [(wx, pic_rail_y - 0.01, fz - 0.018), (wx, py1 - 0.01, fz - 0.018)], [0.0035, 0.0035], "cord", sides=4, smooth=False)
            # Brass wall sconce beside each print
            sc_x = side_x + (0.78 if side_x < 0 else -0.78)
            add_lathe(body, (sc_x, 2.02, fz - 0.02), [(0.0, 0.055), (0.022, 0.045)], "brass", segs=12, axis="z", smooth=True)
            add_curved_tube(body, [(sc_x, 2.02, fz - 0.02), (sc_x, 1.98, fz - 0.11), (sc_x, 2.08, fz - 0.14)], [0.010, 0.009, 0.008], "brass", sides=6)
            add_lathe(body, (sc_x, 2.08, fz - 0.14), [(0.0, 0.032), (0.08, 0.056), (0.14, 0.048)], "bulb", segs=12, smooth=True)

        # Low walnut waiting bench & sheet-music stack against the front wall
        bx0, bx1, bz0, bz1 = -1.40, 1.40, fz - 0.56, fz - 0.08
        add_bevel_box(body, (bx0, 0.44, bz0), (bx1, 0.50, bz1), "piano-warm", bevel=0.009, segs=1)
        add_bevel_box(body, (bx0 + 0.08, 0.49, bz0 + 0.04), (bx1 - 0.08, 0.56, bz1 - 0.04), "rug-main", bevel=0.014, segs=2)
        for lx in (bx0 + 0.12, bx1 - 0.12):
            for lz in (bz0 + 0.07, bz1 - 0.07):
                add_curved_tube(body, [(lx, 0.0, lz), (lx, 0.45, lz)], [0.022, 0.028], "piano-dark", sides=8)
        # Resting folio stack on the bench
        add_bevel_box(body, (0.55, 0.56, bz0 + 0.10), (0.95, 0.59, bz1 - 0.10), "book-teal", bevel=0.004, segs=1)
        add_bevel_box(body, (0.58, 0.59, bz0 + 0.12), (0.92, 0.615, bz1 - 0.12), "paper", bevel=0.003, segs=1)

        # Extra right-return-wall dressing (visible in closeup-song-master.png and reverse.png):
        # framed vintage musical print + brass wall sconce forward of right_poster
        rpz0, rpz1, rpy0, rpy1 = -1.75, -1.05, 1.62, 2.48
        add_bevel_box(body, (rc - 0.038, rpy0, rpz0), (rc, rpy1, rpz1), "piano-dark", bevel=0.006, segs=1)
        add_bevel_box(body, (rc - 0.042, rpy0 + 0.05, rpz0 + 0.05), (rc - 0.028, rpy1 - 0.05, rpz1 - 0.05), "paper", bevel=0.0, segs=0)
        for staff_i in range(5):
            sy_l = 1.92 + staff_i * 0.042
            add_bevel_box(body, (rc - 0.046, sy_l, rpz0 + 0.12), (rc - 0.041, sy_l + 0.010, rpz1 - 0.12), "ink", bevel=0.0, segs=0)
        add_bevel_box(body, (rc - 0.046, rpy1 - 0.18, rpz0 + 0.10), (rc - 0.041, rpy1 - 0.09, rpz1 - 0.10), "dusk", bevel=0.0, segs=0)
        for wz in (rpz0 + 0.12, rpz1 - 0.12):
            add_curved_tube(body, [(rc - 0.016, pic_rail_y - 0.01, wz), (rc - 0.016, rpy1 - 0.01, wz)], [0.003, 0.003], "cord", sides=4, smooth=False)
        # Warm brass wall sconce on right wall between the two framed prints (clear of right_poster)
        add_lathe(body, (rc - 0.02, 2.02, -2.02), [(0.0, 0.05), (0.022, 0.042)], "brass", segs=10, axis="x", smooth=True)
        add_curved_tube(body, [(rc - 0.02, 2.02, -2.02), (rc - 0.11, 1.98, -2.02), (rc - 0.14, 2.07, -2.02)], [0.009, 0.008, 0.007], "brass", sides=6)
        add_lathe(body, (rc - 0.14, 2.07, -2.02), [(0.0, 0.028), (0.075, 0.050), (0.13, 0.044)], "bulb", segs=12, smooth=True)

    def _scroll_stand(self) -> None:
        """Turned brass-banded mahogany stand tucked in the far-left nook beside the green door,
        holding rolled parchment music scrolls and a vintage wooden cane."""
        body, wall = self.body, self.wall
        cx = self.door_l - 0.30
        cz = wall + 0.24
        add_lathe(
            body,
            (cx, 0.0, cz),
            [(0.0, 0.13), (0.03, 0.14), (0.07, 0.115), (0.50, 0.128), (0.54, 0.142), (0.56, 0.130)],
            "piano-trim",
            segs=14,
            smooth=True,
        )
        # Brass reinforcing bands
        for by in (0.14, 0.44):
            add_lathe(body, (cx, by, cz), [(0.0, 0.126), (0.022, 0.128)], "brass", segs=14, smooth=True)
        # Rolled sheet-music scrolls & a slender dark walking cane leaning out of the stand
        for dx, dz, h_top, tilt_x, tilt_z, part in (
            (-0.04, -0.02, 0.80, -0.06, 0.03, "paper"),
            (0.03, -0.03, 0.74, 0.05, -0.02, "paper-bright"),
            (-0.01, 0.04, 0.77, 0.02, 0.05, "book-teal"),
        ):
            add_curved_tube(body, [(cx + dx * 0.5, 0.15, cz + dz * 0.5), (cx + dx + tilt_x, h_top, cz + dz + tilt_z)], [0.024, 0.024], part, sides=10)
        # Dark curved-hook cane
        add_curved_tube(
            body,
            [
                (cx + 0.02, 0.12, cz + 0.01),
                (cx + 0.08, 0.86, cz + 0.04),
                (cx + 0.10, 0.94, cz + 0.04),
                (cx + 0.15, 0.95, cz + 0.04),
                (cx + 0.17, 0.89, cz + 0.04),
            ],
            [0.012, 0.013, 0.013, 0.013, 0.011],
            "piano-dark",
            sides=8,
        )

    def _wainscot_panels_back(self, x_start: float, x_end: float, y0: float, y1: float) -> None:
        """Evenly spaced Victorian fielded wainscoting panels along the back wall."""
        span = x_end - x_start
        if span < 0.45:
            return
        count = max(1, round(span / 0.82))
        gap = 0.11
        pw = (span - gap * (count - 1)) / count
        wall, body = self.wall, self.body
        for i in range(count):
            px0 = x_start + i * (pw + gap)
            px1 = px0 + pw
            # Moulded frame border (dark inset recess)
            add_bevel_box(
                body,
                (px0, y0, wall + 0.022),
                (px1, y1, wall + 0.034),
                "wainscot-inset",
                bevel=0.0,
                segs=0,
            )
            # Raised beveled central fielded panel
            add_bevel_box(
                body,
                (px0 + 0.05, y0 + 0.048, wall + 0.028),
                (px1 - 0.05, y1 - 0.048, wall + 0.043),
                "wainscot",
                bevel=0.009,
                segs=1,
            )

    # --- Recessed Victorian sash window, sill, windowsill plant, drapes, radiator & skyline. ---

    def window(self) -> None:
        """Deep recessed Victorian double-hung sash window with beveled reveal, outer architrave
        casing, staggered upper/lower sashes with muntins and brass sash lock, bullnose wooden
        sill on carved corbel brackets, and a small potted trailing plant on the left sill."""
        body, lens, wall = self.body, self.lens, self.wall
        wx, wy, ww, wh = WINDOW
        wl = lens.at(wx, wy, wall).x
        wr = lens.at(wx + ww, wy, wall).x
        wb = lens.at(wx, wy + wh, wall).y
        wt = lens.at(wx, wy, wall).y
        wmid_x = 0.5 * (wl + wr)
        wmid_y = 0.5 * (wb + wt)
        wall_d = 0.28

        # 1. Deep dark-wood window reveal lining inside the 28 cm masonry wall opening
        rev_t = 0.026
        for lo, hi in (
            ((wl, wb, wall - wall_d), (wl + rev_t, wt, wall + 0.004)),
            ((wr - rev_t, wb, wall - wall_d), (wr, wt, wall + 0.004)),
            ((wl, wt - rev_t, wall - wall_d), (wr, wt, wall + 0.004)),
            ((wl, wb, wall - wall_d), (wr, wb + rev_t, wall + 0.004)),
        ):
            add_bevel_box(body, lo, hi, "window-trim", bevel=0.004, segs=1)

        # 2. Stepped outer Victorian architrave casing framing the opening on the room wall
        cas_w = 0.068
        # Left & right vertical casings
        add_bevel_box(
            body, (wl - cas_w, wb - 0.01, wall), (wl + 0.012, wt + cas_w, wall + 0.042), "window-frame", bevel=0.009, segs=1
        )
        add_bevel_box(
            body, (wr - 0.012, wb - 0.01, wall), (wr + cas_w, wt + cas_w, wall + 0.042), "window-frame", bevel=0.009, segs=1
        )
        # Top architrave & stepped lintel cap
        add_bevel_box(
            body, (wl - cas_w, wt - 0.012, wall), (wr + cas_w, wt + cas_w, wall + 0.046), "window-frame", bevel=0.009, segs=1
        )
        add_bevel_box(
            body,
            (wl - cas_w - 0.025, wt + cas_w - 0.022, wall),
            (wr + cas_w + 0.025, wt + cas_w + 0.026, wall + 0.072),
            "window-trim",
            bevel=0.008,
            segs=1,
        )

        # 3. Staggered Victorian double-hung sashes inside the recess
        # Upper sash (slightly further back, z = wall - 0.175 .. wall - 0.135)
        zu0, zu1 = wall - 0.180, wall - 0.138
        st_w = 0.044
        # Upper sash outer stiles, top rail, bottom meeting rail
        for lo, hi in (
            ((wl + rev_t, wmid_y - 0.018, zu0), (wl + rev_t + st_w, wt - rev_t, zu1)),
            ((wr - rev_t - st_w, wmid_y - 0.018, zu0), (wr - rev_t, wt - rev_t, zu1)),
            ((wl + rev_t, wt - rev_t - st_w, zu0), (wr - rev_t, wt - rev_t, zu1)),
            ((wl + rev_t, wmid_y - 0.022, zu0), (wr - rev_t, wmid_y + 0.022, zu1)),
        ):
            add_bevel_box(body, lo, hi, "window-frame", bevel=0.005, segs=1)
        # Slender Georgian glazing bars (muntins) on upper sash (2x2 panes)
        munt = 0.012
        add_bevel_box(
            body, (wmid_x - munt, wmid_y, zu0 + 0.006), (wmid_x + munt, wt - rev_t, zu1 - 0.006), "window-frame", bevel=0.003, segs=1
        )
        upper_transom_y = 0.5 * (wmid_y + wt - rev_t)
        add_bevel_box(
            body,
            (wl + rev_t, upper_transom_y - munt, zu0 + 0.006),
            (wr - rev_t, upper_transom_y + munt, zu1 - 0.006),
            "window-frame",
            bevel=0.003,
            segs=1,
        )

        # Lower sash (slightly forward of upper sash, z = wall - 0.132 .. wall - 0.090)
        zl0, zl1 = wall - 0.132, wall - 0.090
        for lo, hi in (
            ((wl + rev_t, wb + rev_t, zl0), (wl + rev_t + st_w, wmid_y + 0.024, zl1)),
            ((wr - rev_t - st_w, wb + rev_t, zl0), (wr - rev_t, wmid_y + 0.024, zl1)),
            ((wl + rev_t, wb + rev_t, zl0), (wr - rev_t, wb + rev_t + st_w * 1.15, zl1)),
            ((wl + rev_t, wmid_y - 0.016, zl0), (wr - rev_t, wmid_y + 0.028, zl1)),
        ):
            add_bevel_box(body, lo, hi, "window-frame", bevel=0.005, segs=1)
        # Central vertical mullion on lower sash (kept open/clean for the skyline view!)
        add_bevel_box(
            body, (wmid_x - munt, wb + rev_t, zl0 + 0.006), (wmid_x + munt, wmid_y, zl1 - 0.006), "window-frame", bevel=0.003, segs=1
        )
        # Brass sash lock centered on the meeting rail + two little brass sash lifts at bottom
        add_bevel_box(
            body,
            (wmid_x - 0.032, wmid_y + 0.022, zl0 + 0.002),
            (wmid_x + 0.032, wmid_y + 0.044, zl1 + 0.006),
            "brass",
            bevel=0.004,
            segs=1,
        )
        for lx in (wl + 0.28, wr - 0.28):
            add_bevel_box(
                body, (lx - 0.026, wb + rev_t + 0.012, zl1 - 0.002), (lx + 0.026, wb + rev_t + 0.030, zl1 + 0.018), "brass", bevel=0.004, segs=1
            )

        # 4. Sculpted bullnose wooden sill + dark under-sill apron + twin carved corbel brackets
        sill_l, sill_r = wl - 0.13, wr + 0.13
        sill_bot, sill_top = wb - 0.048, wb + 0.018
        sill_front = wall + 0.155
        add_bevel_box(
            body,
            (sill_l, sill_bot, wall - wall_d - 0.02),
            (sill_r, sill_top, sill_front),
            "sill",
            bevel=0.014,
            segs=2,
            smooth_bevel=True,
        )
        # Moulded dark apron strip under the sill
        add_bevel_box(
            body, (wl - 0.075, sill_bot - 0.056, wall), (wr + 0.075, sill_bot + 0.004, wall + 0.046), "window-trim", bevel=0.008, segs=1
        )
        # Twin gracefully curved corbel brackets supporting the overhanging sill
        for bx in (wl + 0.04, wr - 0.04):
            corb_pts = [
                (sill_bot, wall),
                (sill_bot, sill_front - 0.025),
                (sill_bot - 0.045, sill_front - 0.038),
                (sill_bot - 0.105, wall + 0.075),
                (sill_bot - 0.155, wall + 0.032),
                (sill_bot - 0.155, wall),
            ]
            r0 = [(bx - 0.026, py, pz) for py, pz in corb_pts]
            r1 = [(bx + 0.026, py, pz) for py, pz in corb_pts]
            add_loft(body, [r0, r1], "piano-trim", smooth=False)

        # 5. Small potted trailing fern/succulent sitting on the left end of the window sill
        self._sill_plant(wl + 0.16, sill_top, wall + 0.045)

    def _sill_plant(self, x: float, y: float, z: float) -> None:
        """Turned terracotta pot with layered curved sage leaves perched on the window sill."""
        body = self.body
        # Turned terracotta pot with rolled rim
        add_lathe(
            body,
            (x, y, z),
            [
                (0.000, 0.042),
                (0.010, 0.046),
                (0.088, 0.062),
                (0.094, 0.068),
                (0.114, 0.069),
                (0.118, 0.058),
            ],
            "terracotta",
            segs=12,
            smooth=True,
        )
        add_lathe(body, (x, y + 0.104, z), [(0.0, 0.055), (0.006, 0.055)], "ink", segs=10, smooth=False)
        # Fan of curved arching leaves (some standing up, a couple cascading gently over the sill)
        leaf_specs = [
            (0.0, 0.14, 0.04, 0.028, "leaf"),
            (55.0, 0.12, 0.06, 0.026, "stem"),
            (115.0, 0.15, 0.05, 0.027, "leaf"),
            (175.0, 0.13, 0.06, 0.025, "stem"),
            (230.0, 0.11, 0.07, 0.026, "leaf"),
            (295.0, 0.13, 0.05, 0.027, "leaf"),
            # Two graceful cascading stems draping slightly toward the room
            (15.0, -0.02, 0.15, 0.024, "leaf"),
            (-25.0, -0.04, 0.13, 0.022, "stem"),
        ]
        for deg, lift, reach, lw, part in leaf_specs:
            a = math.radians(deg)
            dx, dz = math.sin(a), math.cos(a)
            p0 = Vector((x + dx * 0.012, y + 0.105, z + dz * 0.012))
            p1 = Vector((x + dx * (reach * 0.55), y + 0.105 + max(0.05, lift * 0.85), z + dz * (reach * 0.55)))
            p2 = Vector((x + dx * reach, y + 0.105 + lift, z + dz * reach))
            side_v = Vector((dz, 0.0, -dx))
            lo, li = [], []
            for frac, p, w_scale in ((0.0, p0, 0.35), (0.5, p1, 1.0), (1.0, p2, 0.15)):
                up_n = Vector((0.0, 1.0, 0.0))
                ro, ri = [], []
                for u in (-1.0, 0.0, 1.0):
                    cup = 0.008 * abs(u)
                    pt = p + side_v * (u * lw * w_scale) + up_n * cup
                    ro.append(tuple(pt + up_n * 0.003))
                    ri.append(tuple(pt - up_n * 0.003))
                lo.append(ro)
                li.append(ri)
            add_solid_sheet(body, lo, li, part, smooth=True)

    def _curtain_rod(self) -> None:
        """Wrought-iron curtain pole with wall brackets and turned brass ball finials."""
        body, lens, wall = self.body, self.lens, self.wall
        wx, wy, ww, _wh = WINDOW
        wl = lens.at(wx, wy, wall).x
        wr = lens.at(wx + ww, wy, wall).x
        wt = lens.at(wx, wy, wall).y
        pole_y = wt + 0.155
        pole_z = wall + 0.095
        pole_l, pole_r = wl - 0.36, wr + 0.36

        add_lathe(
            body,
            (pole_l, pole_y, pole_z),
            [(0.0, 0.014), (pole_r - pole_l, 0.014)],
            "iron",
            segs=10,
            axis="x",
            smooth=True,
        )
        for bx in (wl - 0.22, wr + 0.22):
            add_lathe(
                body,
                (bx, pole_y, wall),
                [(0.0, 0.022), (0.012, 0.016), (0.090, 0.010), (0.105, 0.020)],
                "iron",
                segs=8,
                axis="z",
                smooth=True,
            )
        for side_s, fx in ((-1, pole_l), (1, pole_r)):
            prof = [
                (0.0, 0.018),
                (side_s * 0.016, 0.014),
                (side_s * 0.036, 0.032),
                (side_s * 0.056, 0.034),
                (side_s * 0.072, 0.022),
                (side_s * 0.084, 0.007),
            ]
            if side_s < 0:
                prof = list(reversed(prof))
            add_lathe(body, (fx, pole_y, pole_z), prof, "brass", segs=12, axis="x", smooth=True)

    def _curtain_side(self, side: int) -> None:
        """One softly draped, pleated claret curtain (`side = -1` left, `+1` right) with brass
        rings and an amber-gold tie-back, exported as its own tightly bounded mesh."""
        body, lens, wall = self.body, self.lens, self.wall
        wx, wy, ww, _wh = WINDOW
        wl = lens.at(wx, wy, wall).x
        wr = lens.at(wx + ww, wy, wall).x
        wt = lens.at(wx, wy, wall).y
        pole_y = wt + 0.155
        pole_z = wall + 0.095
        curt_top = pole_y - 0.025
        curt_bot = self.wainscot_y + 0.11
        cinch_v = 0.36
        n_rows = 12
        n_cols = 13

        for side in (side,):
            # Outer edge sits outside window casing; inner edge overlaps just the outer trim
            x_out_top = (wl - 0.31) if side < 0 else (wr + 0.31)
            x_in_top = (wl + 0.04) if side < 0 else (wr - 0.04)

            # Brass curtain rings strung along the pole above this drape
            for k in range(5):
                rx = x_out_top + (x_in_top - x_out_top) * k / 4
                add_lathe(
                    body,
                    (rx - 0.005, pole_y, pole_z),
                    [(0.0, 0.022), (0.010, 0.022)],
                    "brass",
                    segs=10,
                    axis="x",
                    smooth=True,
                )

            grid_o, grid_i = [], []
            for ir in range(n_rows):
                v = ir / (n_rows - 1)  # 0 = bottom hem, 1 = top header
                cy = curt_bot + (curt_top - curt_bot) * v
                # Smooth tie-back pinch factor peaking cleanly at v = cinch_v
                pinch = math.exp(-(((v - cinch_v) / 0.22) ** 2))
                # Inner edge sweeps outward toward the wall at the tie-back, then drapes gracefully down
                pull_out = 0.21 * pinch + (0.07 * (1.0 - v) if v < cinch_v else 0.0)
                x_out = x_out_top - side * (0.03 * pinch - 0.025 * (1.0 - v))
                x_in = x_in_top + side * pull_out

                # Curtain billows slightly forward above the tie-back & hangs softly below
                belly_z = 0.024 * math.sin(v * math.pi) - 0.018 * pinch
                pleat_amp = 0.028 * (1.0 - 0.52 * pinch)

                ro, ri = [], []
                for ic in range(n_cols):
                    u = ic / (n_cols - 1)  # 0 = outer edge, 1 = inner edge
                    cx = x_out + (x_in - x_out) * u
                    # 3 rich vertical sinusoidal curtain folds
                    wave = math.cos(u * math.pi * 5.0)
                    cz = pole_z - 0.015 + belly_z + pleat_amp * wave
                    # Slight scalloped hemline at bottom
                    hem_drop = -0.012 * math.sin(u * math.pi * 2.5) if ir == 0 else 0.0
                    ro.append((cx, cy + hem_drop, cz + 0.007))
                    ri.append((cx, cy + hem_drop, cz - 0.007))
                if side < 0:
                    ro.reverse()
                    ri.reverse()
                grid_o.append(ro)
                grid_i.append(ri)

            add_solid_sheet(body, grid_o, grid_i, "curtain", smooth=True)

            # Braided amber-gold tie-back strap wrapping around the gathered waist
            ty = curt_bot + (curt_top - curt_bot) * cinch_v
            pinch_x_out = x_out_top - side * 0.02
            pinch_x_in = x_in_top + side * 0.21
            tb_spine = [
                (pinch_x_out, ty + 0.02, wall + 0.02),
                (pinch_x_out + side * 0.04, ty, pole_z + 0.028),
                (0.5 * (pinch_x_out + pinch_x_in), ty - 0.012, pole_z + 0.038),
                (pinch_x_in, ty, pole_z + 0.012),
                (pinch_x_in - side * 0.03, ty + 0.018, wall + 0.02),
            ]
            add_curved_tube(body, tb_spine, [0.012, 0.015, 0.017, 0.015, 0.012], "curtain-tie", sides=8, smooth=True)
            # Brass wall tie-back hook rosette on outer edge
            add_lathe(
                body,
                (pinch_x_out - side * 0.02, ty + 0.02, wall),
                [(0.0, 0.018), (0.018, 0.012), (0.032, 0.018)],
                "brass",
                segs=8,
                axis="z",
                smooth=True,
            )

    def radiator(self) -> None:
        """Vintage fluted cast-iron Victorian radiator tucked neatly against the wainscoting
        under the window: rounded column sections, top/bottom manifolds, stout feet, copper/brass
        riser pipe, and a turned brass steam-valve handwheel."""
        body, lens, wall = self.body, self.lens, self.wall
        wx, wy, ww, _wh = WINDOW
        wl = lens.at(wx, wy, wall).x
        wr = lens.at(wx + ww, wy, wall).x
        rad_l, rad_r = wl + 0.20, wr - 0.20
        rad_z = wall + 0.145
        y_bot, y_top = 0.075, 0.585
        n_fins = 11

        # Top & bottom horizontal cast-iron manifold pipes connecting all sections
        for my in (y_bot + 0.045, y_top - 0.045):
            add_lathe(
                body,
                (rad_l - 0.02, my, rad_z),
                [(0.0, 0.022), (rad_r - rad_l + 0.04, 0.022)],
                "iron-dark",
                segs=10,
                axis="x",
                smooth=True,
            )

        # Individual rounded vertical cast-iron column fins
        for i in range(n_fins):
            fx = rad_l + (rad_r - rad_l) * i / (n_fins - 1)
            # Twin front/back rounded columns bridged into a classic double-column Victorian fin
            for fz in (rad_z - 0.032, rad_z + 0.032):
                add_lathe(
                    body,
                    (fx, y_bot, fz),
                    [
                        (0.000, 0.018),
                        (0.022, 0.026),
                        (y_top - y_bot - 0.025, 0.026),
                        (y_top - y_bot, 0.016),
                    ],
                    "iron",
                    segs=6,
                    smooth=True,
                )
            # Center web connecting front & back columns cleanly
            add_bevel_box(
                body,
                (fx - 0.012, y_bot + 0.02, rad_z - 0.032),
                (fx + 0.012, y_top - 0.02, rad_z + 0.032),
                "iron-dark",
                bevel=0.0,
                segs=0,
            )

        # Four stout cast-iron feet under end sections grounded cleanly at y = 0
        for fx in (rad_l, rad_r):
            for fz in (rad_z - 0.040, rad_z + 0.040):
                add_lathe(
                    body,
                    (fx, 0.0, fz),
                    [(0.0, 0.024), (0.022, 0.019), (y_bot + 0.02, 0.022)],
                    "iron-dark",
                    segs=8,
                    smooth=True,
                )

        # Brass steam-intake pipe on left side dropping into floorboards + turned brass valve wheel
        vx = rad_l - 0.075
        pipe_spine = [
            (vx, 0.0, rad_z),
            (vx, y_bot + 0.045, rad_z),
            (rad_l - 0.01, y_bot + 0.045, rad_z),
        ]
        add_curved_tube(body, pipe_spine, [0.014, 0.014, 0.014], "brass", sides=8, smooth=True)
        # Floor pipe escutcheon collar
        add_lathe(body, (vx, 0.0, rad_z), [(0.0, 0.028), (0.012, 0.024)], "brass", segs=10, smooth=True)
        # Vertical valve stem + round wheel on top-left corner of radiator
        add_lathe(
            body,
            (vx, y_bot + 0.045, rad_z),
            [(0.0, 0.016), (0.052, 0.011), (0.064, 0.032), (0.078, 0.032), (0.084, 0.012)],
            "gold",
            segs=12,
            smooth=True,
        )

    def outside(self) -> None:
        """Atmospheric multi-layer Punland dusk skyline through the window: Victorian terraced
        rooftops with gables, chimneys, and glowing amber flat windows across the street; mid-city
        blocks and a church spire in the depth ramp; pale distant towers; and a banded dusk sky
        with a stylized crescent moon and stars."""
        room, lens = self.room, self.lens
        city = room.body()

        # 1. Near layer across the High Street (z = -15..-18, depth-0/1): gabled rooftops + chimneys
        near_z = -15.5
        near_buildings = [
            # (x_px, top_px, w_px, gable_h_px, has_chimney)
            (462, 232, 54, 24, True),
            (512, 206, 56, 20, True),
            (564, 224, 52, 26, False),
            (612, 242, 62, 18, True),
        ]
        for bx, by, bw, gh, has_chim in near_buildings:
            # Main building wall block
            room.far(city, lens.box(bx, by, bw, 360 - by, near_z, 3.8))
            # Pitched Victorian roof gable
            roof_outline = [(bx - 2, by + 1), (bx + bw / 2, by - gh), (bx + bw + 2, by + 1)]
            room.far(city, lens.outline(roof_outline, near_z + 0.05, 3.8))
            if has_chim:
                cx = bx + bw * 0.72
                room.far(city, lens.box(cx, by - gh - 12, 8, gh + 16, near_z - 0.5, 0.9))
                # Twin chimney pots
                for pot_dx in (1.5, 5.0):
                    room.far(city, lens.box(cx + pot_dx, by - gh - 17, 2.2, 6, near_z - 0.7, 0.5))

        # Glowing warm evening flat windows across the street (window-glow & lamp-amber pools)
        lit_windows = [
            (484, 250, 7, 10, "window-glow"),
            (500, 250, 7, 10, "lamp-amber"),
            (526, 224, 7, 10, "window-glow"),
            (546, 224, 7, 10, "window-glow"),
            (536, 254, 7, 10, "lamp-amber"),
            (580, 246, 7, 10, "window-glow"),
            (596, 272, 7, 10, "lamp-amber"),
            (626, 260, 8, 10, "window-glow"),
            (644, 260, 8, 10, "window-glow"),
            (635, 286, 8, 10, "lamp-amber"),
        ]
        for lx, ly, lw, lh, tone in lit_windows:
            city.hull(lens.box(lx, ly, lw, lh, near_z + 0.08, 0.04), tone)

        # 2. Mid-distance skyline (z = -38, depth-2): stepped Victorian blocks + iconic clock spire
        mid_z = -38.0
        for bx, by, bw in ((472, 184, 34), (528, 168, 36), (594, 182, 34), (636, 192, 36)):
            room.far(city, lens.box(bx, by, bw, 360 - by, mid_z, 5.5))
        # Pointed church spire / clock tower rising in the right-center upper pane!
        spire_x = 610
        room.far(city, lens.box(spire_x - 8, 162, 16, 190, mid_z + 0.4, 4.0))
        room.far(
            city,
            lens.outline([(spire_x - 8, 163), (spire_x, 128), (spire_x + 8, 163)], mid_z + 0.4, 4.0),
        )
        # Tiny glowing clock face on the spire tower
        city.hull(lens.box(spire_x - 3, 170, 6, 6, mid_z + 0.48, 0.04), "window-glow")

        # 3. Far pale silhouette towers (z = -78, depth-3, zero detail per STYLE.md)
        far_z = -78.0
        for bx, by, bw in ((494, 152, 24), (552, 146, 26), (578, 160, 22), (624, 156, 24)):
            room.far(city, lens.box(bx, by, bw, 360 - by, far_z, 7.0))

        # 4. Stylized crescent moon (built from clean non-crossing quads along its arc!) + stars
        moon_z = -120.0
        mcx, mcy = 514.0, 144.0
        n_m = 12
        outer_arc = []
        inner_arc = []
        for i in range(n_m + 1):
            t = i / n_m
            # Sweep smoothly from top horn (-60 deg) around left side (180 deg) to bottom horn (+60 deg)
            # Note pixel Y increases downward: -90 is up, +90 is down, 180 is left!
            a_out = math.radians(-58.0 - 244.0 * t)
            # Outer circle radius 11.5 px; crescent thickness peaks smoothly at middle (sin(pi*t))
            ox = mcx + 11.5 * math.cos(a_out)
            oy = mcy + 11.5 * math.sin(a_out)
            # Shift inner edge inward toward (+1, -0.15) by smooth crescent profile
            thick = 6.8 * (math.sin(math.pi * t) ** 0.85)
            ix = ox + thick * 0.96
            iy = oy - thick * 0.14
            outer_arc.append(tuple(lens.at(ox, oy, moon_z)))
            inner_arc.append(tuple(lens.at(ix, iy, moon_z)))
        for i in range(n_m):
            p0, p1 = outer_arc[i], outer_arc[i + 1]
            q1, q0 = inner_arc[i + 1], inner_arc[i]
            if i == 0:
                city.plate([p0, p1, q1], "moon", (0, 0, 1))
            elif i == n_m - 1:
                city.plate([p0, p1, q0], "moon", (0, 0, 1))
            else:
                city.plate([p0, p1, q1, q0], "moon", (0, 0, 1))
        for st_x, st_y, sr in ((496, 128, 1.5), (542, 134, 1.8), (588, 126, 1.5), (636, 136, 1.7), (556, 154, 1.3)):
            diamond = [(st_x, st_y - sr), (st_x + sr, st_y), (st_x, st_y + sr), (st_x - sr, st_y)]
            city.plate([tuple(lens.at(px, py, moon_z)) for px, py in diamond], "moon", (0, 0, 1))

        city.finish("city")

        # 5. Banded indie-dusk sky behind the city (STYLE.md dusk -> dusk-mid -> haze -> horizon)
        sky = room.body()
        for tone, top_y, bot_y in (
            ("dusk", 40, 178),
            ("dusk-mid", 178, 222),
            ("haze", 222, 266),
            ("horizon", 266, 360),
        ):
            sky.hull(lens.box(410, top_y, 320, bot_y - top_y, -150, 1), tone)
        sky.finish("sky")

    # --- `hit_door`: sculpted Victorian green entrance door. -------------------------------------

    def door(self) -> None:
        """The sculpted Victorian green door down to the High Street (`hit_door`), aligned
        closely to the original (60..220, 150..480) pixel frame: stepped architrave with
        plinth blocks and header lintel, recessed four-panel fielded leaf, turned brass knob on
        oval escutcheon, keyhole plate, deadbolt/chain latch, and timber threshold."""
        lens, wall = self.lens, self.wall
        door = self.room.body()

        # Screen-aligned outer bounds measured so plumb vertical jambs stay tightly aligned with
        # the original [60..222] x [150..480] hotspot rect!
        front_d = self.door_front_d
        fx0, fx1 = self.door_l, self.door_r
        fy1 = lens.at(60, 150, wall + front_d).y
        # Inner door leaf opening
        frame_w = 0.095
        ix0 = fx0 + frame_w
        ix1 = fx1 - frame_w
        iy1 = fy1 - 0.105

        # Timber floor threshold strip
        add_bevel_box(
            door, (fx0, 0.0, wall), (fx1, 0.020, wall + front_d + 0.005), "skirting", bevel=0.005, segs=1
        )
        # Outer stepped architrave jambs (left & right) with solid plinth blocks at base
        for x0, x1 in ((fx0, ix0), (ix1, fx1)):
            # Plinth block at floor (stays flush with outer jamb so screen bbox never balloons)
            add_bevel_box(
                door, (x0, 0.0, wall), (x1, 0.155, wall + front_d + 0.004), "door-frame", bevel=0.007, segs=1
            )
            # Main outer jamb moulding
            add_bevel_box(
                door, (x0, 0.145, wall), (x1, fy1 - 0.032, wall + front_d - 0.006), "door-frame", bevel=0.009, segs=1
            )
            # Inner stepped rebate stop
            inner_x0 = x1 - 0.026 if x0 == fx0 else x0
            inner_x1 = x1 if x0 == fx0 else x0 + 0.026
            add_bevel_box(
                door, (inner_x0, 0.02, wall), (inner_x1, iy1 + 0.01, wall + 0.052), "door-frame", bevel=0.005, segs=1
            )

        # Stepped Victorian door head / lintel cornice (flush within [fx0..fx1] and [..fy1])
        add_bevel_box(
            door, (fx0, iy1, wall), (fx1, fy1 - 0.028, wall + front_d - 0.004), "door-frame", bevel=0.009, segs=1
        )
        add_bevel_box(
            door,
            (fx0, fy1 - 0.036, wall),
            (fx1, fy1, wall + front_d + 0.008),
            "door-frame",
            bevel=0.008,
            segs=1,
        )

        # Main green door leaf slab, cleanly nested inside the frame
        leaf_z = wall + 0.036
        add_bevel_box(
            door, (ix0, 0.018, wall), (ix1, iy1, leaf_z), "green-door", bevel=0.006, segs=1
        )

        # Four classic Victorian recessed & fielded door panels (2 tall upper, 2 shorter lower)
        pad_x = 0.115
        mid_stile = 0.09
        cx = 0.5 * (ix0 + ix1)
        col_spans = ((ix0 + pad_x, cx - mid_stile / 2), (cx + mid_stile / 2, ix1 - pad_x))
        row_spans = (
            (iy1 - 1.18, iy1 - 0.15),  # tall upper pair
            (0.18, iy1 - 1.42),        # lower pair below lock rail
        )
        for py0, py1 in row_spans:
            for px0, px1 in col_spans:
                # Outer dark recessed bolection frame
                add_bevel_box(
                    door,
                    (px0, py0, leaf_z - 0.004),
                    (px1, py1, leaf_z + 0.010),
                    "door-panel",
                    bevel=0.005,
                    segs=1,
                )
                # Subtle inner bevel highlight rim
                add_bevel_box(
                    door,
                    (px0 + 0.030, py0 + 0.034, leaf_z + 0.004),
                    (px1 - 0.030, py1 - 0.034, leaf_z + 0.016),
                    "door-bevel",
                    bevel=0.007,
                    segs=1,
                )
                # Raised central green fielded panel face (separate material slot so room.leaf's
                # doorway backing sits behind the main leaf slab rather than proud of it)
                add_bevel_box(
                    door,
                    (px0 + 0.056, py0 + 0.062, leaf_z + 0.008),
                    (px1 - 0.056, py1 - 0.062, leaf_z + 0.022),
                    "door-field",
                    bevel=0.007,
                    segs=1,
                )

        # Subtle brass kickplate at bottom of door
        add_bevel_box(
            door,
            (ix0 + 0.025, 0.028, leaf_z - 0.002),
            (ix1 - 0.025, 0.090, leaf_z + 0.006),
            "brass",
            bevel=0.003,
            segs=1,
        )

        # Brass door furniture: oval backplate / escutcheon, turned brass doorknob, keyhole & deadbolt
        knob_pos = lens.at(190, 330, leaf_z)
        kx, ky = knob_pos.x, knob_pos.y
        # Elongated beveled brass backplate
        add_bevel_box(
            door,
            (kx - 0.028, ky - 0.095, leaf_z),
            (kx + 0.028, ky + 0.070, leaf_z + 0.010),
            "brass",
            bevel=0.008,
            segs=2,
        )
        # Turned brass rose, neck, and spherical doorknob
        add_lathe(
            door,
            (kx, ky + 0.015, leaf_z + 0.008),
            [
                (0.000, 0.022),
                (0.008, 0.019),
                (0.016, 0.011),
                (0.034, 0.011),
                (0.044, 0.024),
                (0.058, 0.033),
                (0.072, 0.032),
                (0.082, 0.023),
                (0.088, 0.010),
            ],
            "gold",
            segs=14,
            axis="z",
            smooth=True,
        )
        # Dark keyhole below knob
        add_bevel_box(
            door,
            (kx - 0.006, ky - 0.068, leaf_z + 0.009),
            (kx + 0.006, ky - 0.040, leaf_z + 0.013),
            "ink",
            bevel=0.002,
            segs=1,
        )
        # Brass night-latch / deadbolt box slightly above the lock rail
        add_bevel_box(
            door,
            (kx - 0.036, ky + 0.165, leaf_z),
            (kx + 0.038, ky + 0.225, leaf_z + 0.028),
            "brass",
            bevel=0.006,
            segs=1,
        )
        add_lathe(
            door,
            (kx - 0.004, ky + 0.195, leaf_z + 0.026),
            [(0.0, 0.012), (0.015, 0.010), (0.022, 0.016), (0.028, 0.012)],
            "gold",
            segs=10,
            axis="z",
            smooth=True,
        )
        # Brass hinges on the left jamb side (3 barrel hinges)
        for hy in (0.45, 1.32, iy1 - 0.35):
            add_lathe(
                door,
                (ix0 + 0.004, hy, leaf_z + 0.006),
                [(-0.042, 0.010), (0.042, 0.010)],
                "brass",
                segs=8,
                axis="y",
                smooth=True,
            )

        leaf = door.finish("door")
        self.room.hotspot("door", leaf)
        self.room.leaf(leaf, ["green-door"])

        # Antique brass wall light-switch mounted right beside the door's latch jamb
        sw_body = self.room.body()
        sw = lens.at(236, 336, wall)
        add_bevel_box(
            sw_body,
            (sw.x - 0.026, sw.y - 0.044, wall),
            (sw.x + 0.026, sw.y + 0.044, wall + 0.011),
            "brass",
            bevel=0.004,
            segs=1,
        )
        add_bevel_box(
            sw_body,
            (sw.x - 0.008, sw.y - 0.015, wall + 0.010),
            (sw.x + 0.008, sw.y + 0.015, wall + 0.020),
            "ink",
            bevel=0.003,
            segs=1,
        )
        sw_body.finish("light-switch")

    # --- Wall art: framed musical score, gold record award, and upper piano wall shelf. ----------

    def _picture_wire(self, x0: float, x1: float, frame_top: float) -> None:
        """Classic twin vertical Victorian picture-rail cords descending straight from two brass
        rail hooks to the top left & right corners of a frame."""
        body, wall = self.body, self.wall
        pic_rail_y = self.lens.at(640, 2, wall).y - 0.34
        hook_y = pic_rail_y - 0.012
        z = wall + 0.014
        for wx in (x0 + 0.14 * (x1 - x0), x1 - 0.14 * (x1 - x0)):
            add_bevel_box(
                body,
                (wx - 0.012, hook_y - 0.008, wall + 0.008),
                (wx + 0.012, pic_rail_y + 0.020, wall + 0.036),
                "brass",
                bevel=0.003,
                segs=1,
            )
            add_curved_tube(
                body,
                [(wx, hook_y, z + 0.006), (wx, frame_top, z)],
                [0.0028, 0.0028],
                "cord",
                sides=4,
                smooth=False,
            )

    def score(self) -> None:
        """Framed manuscript sheet music between the door and the window: beveled mahogany
        frame with gold inner fillet, warm mat border, crisp musical staves, bar lines, treble
        clefs, beamed eighth notes and quarter notes, suspended from the picture rail."""
        lens, wall, body = self.lens, self.wall, self.body
        x0 = lens.at(294, 278, wall).x
        x1 = lens.at(426, 278, wall).x
        y0 = lens.at(294, 278, wall).y
        y1 = lens.at(294, 174, wall).y
        fw = 0.044

        self._picture_wire(x0, x1, y1 - 0.01)

        # Outer beveled dark-wood frame rails
        for lo, hi in (
            ((x0, y1 - fw, wall), (x1, y1, wall + 0.044)),
            ((x0, y0, wall), (x1, y0 + fw, wall + 0.044)),
            ((x0, y0, wall), (x0 + fw, y1, wall + 0.044)),
            ((x1 - fw, y0, wall), (x1, y1, wall + 0.044)),
        ):
            add_bevel_box(body, lo, hi, "piano-dark", bevel=0.008, segs=1)
        # Inner gold fillet liner
        gf = 0.014
        for lo, hi in (
            ((x0 + fw - 0.004, y1 - fw - gf, wall + 0.016), (x1 - fw + 0.004, y1 - fw + 0.004, wall + 0.034)),
            ((x0 + fw - 0.004, y0 + fw - 0.004, wall + 0.016), (x1 - fw + 0.004, y0 + fw + gf, wall + 0.034)),
            ((x0 + fw - 0.004, y0 + fw, wall + 0.016), (x0 + fw + gf, y1 - fw, wall + 0.034)),
            ((x1 - fw - gf, y0 + fw, wall + 0.016), (x1 - fw + 0.004, y1 - fw, wall + 0.034)),
        ):
            add_bevel_box(body, lo, hi, "brass", bevel=0.003, segs=1)

        # Cream mount mat + slightly proud manuscript parchment page
        add_bevel_box(
            body, (x0 + fw, y0 + fw, wall), (x1 - fw, y1 - fw, wall + 0.022), "paper-bright", bevel=0.0, segs=0
        )
        m_pad = 0.055
        px0, px1 = x0 + fw + m_pad, x1 - fw - m_pad
        py0, py1 = y0 + fw + m_pad * 0.85, y1 - fw - m_pad * 0.85
        add_bevel_box(
            body, (px0, py0, wall + 0.016), (px1, py1, wall + 0.026), "paper", bevel=0.003, segs=1
        )

        # Title bar at top of manuscript
        mz = wall + 0.028
        mx = 0.5 * (px0 + px1)
        add_bevel_box(
            body, (mx - 0.16, py1 - 0.055, mz), (mx + 0.16, py1 - 0.036, mz + 0.004), "ink", bevel=0.001, segs=1
        )

        # Two musical staves with stylized treble clefs, bar lines, quarter & beamed eighth notes
        for s_idx, sy_frac in enumerate((0.63, 0.25)):
            sy_base = py0 + sy_frac * (py1 - py0)
            line_step = 0.026
            sl, sr = px0 + 0.055, px1 - 0.055
            for li in range(5):
                ly = sy_base + li * line_step
                add_bevel_box(
                    body, (sl, ly - 0.0025, mz), (sr, ly + 0.0025, mz + 0.003), "ink", bevel=0.0, segs=0
                )
            # Start, middle, and double closing bar lines
            for bx, bw in ((sl, 0.005), (0.5 * (sl + sr) + 0.02, 0.004), (sr - 0.012, 0.004), (sr, 0.007)):
                add_bevel_box(
                    body, (bx - bw, sy_base, mz), (bx + bw, sy_base + 4 * line_step, mz + 0.004), "ink", bevel=0.0, segs=0
                )
            # Stylized treble clef curve at start of each staff
            cx_clef = sl + 0.042
            clef_pts = [
                (cx_clef - 0.012, sy_base - 0.022, mz + 0.005),
                (cx_clef + 0.012, sy_base - 0.012, mz + 0.005),
                (cx_clef + 0.005, sy_base + 0.055, mz + 0.005),
                (cx_clef + 0.018, sy_base + 0.118, mz + 0.005),
                (cx_clef - 0.004, sy_base + 0.132, mz + 0.005),
                (cx_clef - 0.018, sy_base + 0.055, mz + 0.005),
                (cx_clef + 0.018, sy_base + 0.022, mz + 0.005),
                (cx_clef - 0.002, sy_base + 0.044, mz + 0.005),
            ]
            add_curved_tube(body, clef_pts, [0.0045] * len(clef_pts), "ink", sides=5, smooth=True)

            # Musical notes: a beamed eighth-note pair + two quarter notes per staff
            note_specs = (
                ((0.24, 1.0), (0.37, 2.0), (0.64, 3.0), (0.82, 1.5))
                if s_idx == 0
                else ((0.24, 2.5), (0.38, 1.5), (0.62, 0.5), (0.80, 2.0))
            )
            stem_tops = []
            for frac, step in note_specs:
                nx = sl + frac * (sr - sl)
                ny = sy_base + step * line_step
                # Tilted oval note head
                add_bevel_box(
                    body,
                    (nx - 0.017, ny - 0.011, mz),
                    (nx + 0.017, ny + 0.011, mz + 0.007),
                    "ink",
                    bevel=0.005,
                    segs=1,
                    rot_xyz=(0.0, 0.0, 20.0),
                    pivot=(nx, ny, mz + 0.003),
                )
                sx_stem = nx + 0.014
                sy_top = ny + 0.088
                add_curved_tube(
                    body, [(sx_stem, ny, mz + 0.004), (sx_stem, sy_top, mz + 0.004)], [0.0035, 0.0035], "ink", sides=4, smooth=False
                )
                stem_tops.append((sx_stem, sy_top))
            # Crisp eighth-note beam connecting the first pair of notes!
            add_curved_tube(
                body,
                [(stem_tops[0][0], stem_tops[0][1], mz + 0.005), (stem_tops[1][0], stem_tops[1][1], mz + 0.005)],
                [0.007, 0.007],
                "ink",
                sides=4,
                smooth=False,
            )

    def gold_record(self) -> None:
        """Framed Gold Record Award hanging high between the window and piano (cleanly right of
        the pendant lamp and well above the Song Master's head)."""
        lens, wall, body = self.lens, self.wall, self.body
        x0 = lens.at(758, 258, wall).x
        x1 = lens.at(864, 258, wall).x
        y0 = lens.at(758, 258, wall).y
        y1 = lens.at(758, 138, wall).y
        fw = 0.038
        mx = 0.5 * (x0 + x1)

        self._picture_wire(x0, x1, y1 - 0.01)

        # Beveled dark mahogany outer frame
        for lo, hi in (
            ((x0, y1 - fw, wall), (x1, y1, wall + 0.042)),
            ((x0, y0, wall), (x1, y0 + fw, wall + 0.042)),
            ((x0, y0, wall), (x0 + fw, y1, wall + 0.042)),
            ((x1 - fw, y0, wall), (x1, y1, wall + 0.042)),
        ):
            add_bevel_box(body, lo, hi, "piano-dark", bevel=0.007, segs=1)
        # Deep dusk-blue velvet shadow-box backing
        add_bevel_box(
            body, (x0 + fw, y0 + fw, wall), (x1 - fw, y1 - fw, wall + 0.018), "dusk", bevel=0.0, segs=0
        )

        # Sculpted gold vinyl LP record mounted in the upper half of the frame
        disc_y = y0 + 0.58 * (y1 - y0)
        disc_r = 0.355 * (x1 - x0)
        add_lathe(
            body,
            (mx, disc_y, wall + 0.018),
            [(0.0, disc_r), (0.006, disc_r), (0.010, disc_r * 0.96)],
            "gold",
            segs=24,
            axis="z",
            smooth=True,
        )
        # Subtle recessed groove ring in antique brass (closed ring)
        add_lathe(
            body,
            (mx, disc_y, wall + 0.025),
            [(0.0, disc_r * 0.72), (0.004, disc_r * 0.72), (0.004, disc_r * 0.65), (0.0, disc_r * 0.65)],
            "brass",
            segs=24,
            axis="z",
            smooth=True,
            cap_start=False,
            cap_end=False,
        )
        # Crimson center record label + tiny dark spindle dot
        add_lathe(
            body,
            (mx, disc_y, wall + 0.026),
            [(0.0, disc_r * 0.34), (0.006, disc_r * 0.33)],
            "felt-red",
            segs=16,
            axis="z",
            smooth=True,
        )
        add_lathe(
            body, (mx, disc_y, wall + 0.031), [(0.0, 0.012), (0.004, 0.010)], "ink", segs=8, axis="z", smooth=True
        )
        # Commemorative brass plaque below the record
        add_bevel_box(
            body,
            (mx - 0.17, y0 + fw + 0.055, wall + 0.018),
            (mx + 0.17, y0 + fw + 0.145, wall + 0.030),
            "brass",
            bevel=0.004,
            segs=1,
        )
        add_bevel_box(
            body,
            (mx - 0.12, y0 + fw + 0.090, wall + 0.029),
            (mx + 0.12, y0 + fw + 0.110, wall + 0.033),
            "ink",
            bevel=0.001,
            segs=1,
        )

    def right_poster(self) -> None:
        """Foreshortened framed vintage concert poster on the right return corner wall (entire
        frame cleanly visible inside cam_main, hung with twin picture cords)."""
        wall, body = self.wall, self.body
        rc_x = self.wall_right
        pz0, pz1 = wall + 0.36, wall + 1.04
        py0, py1 = 1.66, 2.50
        pfw = 0.035
        pic_rail_y = self.lens.at(640, 2, wall).y - 0.34
        for wz in (pz0 + 0.12, pz1 - 0.12):
            add_bevel_box(
                body,
                (rc_x - 0.036, pic_rail_y - 0.020, wz - 0.012),
                (rc_x - 0.008, pic_rail_y + 0.020, wz + 0.012),
                "brass",
                bevel=0.003,
                segs=1,
            )
            add_curved_tube(
                body, [(rc_x - 0.016, pic_rail_y - 0.012, wz), (rc_x - 0.016, py1 - 0.01, wz)], [0.0028, 0.0028], "cord", sides=4, smooth=False
            )
        for lo, hi in (
            ((rc_x - 0.036, py1 - pfw, pz0), (rc_x, py1, pz1)),
            ((rc_x - 0.036, py0, pz0), (rc_x, py0 + pfw, pz1)),
            ((rc_x - 0.036, py0, pz0), (rc_x, py1, pz0 + pfw)),
            ((rc_x - 0.036, py0, pz1 - pfw), (rc_x, py1, pz1)),
        ):
            add_bevel_box(body, lo, hi, "piano-dark", bevel=0.006, segs=1)
        add_bevel_box(
            body, (rc_x - 0.016, py0 + pfw, pz0 + pfw), (rc_x, py1 - pfw, pz1 - pfw), "paper", bevel=0.0, segs=0
        )
        # Vintage poster composition: dusk-blue header, brick-red center block, gold band & vinyl dot
        add_bevel_box(
            body, (rc_x - 0.020, py1 - 0.18, pz0 + 0.09), (rc_x - 0.014, py1 - 0.08, pz1 - 0.09), "dusk", bevel=0.0, segs=0
        )
        add_bevel_box(
            body, (rc_x - 0.020, py0 + 0.18, pz0 + 0.09), (rc_x - 0.014, py1 - 0.21, pz1 - 0.09), "rug-main", bevel=0.0, segs=0
        )
        add_lathe(
            body,
            (rc_x - 0.021, 0.5 * (py0 + 0.18 + py1 - 0.21), 0.5 * (pz0 + pz1)),
            [(0.0, 0.14), (0.006, 0.14)],
            "gold",
            segs=16,
            axis="x",
            smooth=True,
        )
        add_bevel_box(
            body, (rc_x - 0.020, py0 + 0.09, pz0 + 0.14), (rc_x - 0.014, py0 + 0.14, pz1 - 0.14), "ink", bevel=0.0, segs=0
        )

    def piano_shelf(self) -> None:
        """Floating beveled walnut wall shelf above the upright piano on twin curved wrought-iron
        brackets: stacked harmony & songwriting books, a small framed card, and a trailing ivy."""
        lens, wall, body = self.lens, self.wall, self.body
        sx0 = lens.at(930, 198, wall).x
        sx1 = lens.at(1142, 198, wall).x
        sy = lens.at(930, 198, wall).y
        sd = 0.25

        # Beveled wooden shelf plank + subtle rear cleat lip
        add_bevel_box(
            body, (sx0, sy - 0.038, wall), (sx1, sy, wall + sd), "piano-trim", bevel=0.007, segs=1
        )
        add_bevel_box(
            body, (sx0 + 0.02, sy - 0.016, wall + sd - 0.012), (sx1 - 0.02, sy - 0.002, wall + sd + 0.006), "piano-warm", bevel=0.003, segs=1
        )

        # Twin scrolled wrought-iron brackets underneath
        for bx in (sx0 + 0.22, sx1 - 0.22):
            add_bevel_box(
                body, (bx - 0.014, sy - 0.22, wall), (bx + 0.014, sy - 0.035, wall + 0.022), "iron", bevel=0.003, segs=1
            )
            brace_spine = [
                (bx, sy - 0.19, wall + 0.016),
                (bx, sy - 0.14, wall + 0.095),
                (bx, sy - 0.07, wall + 0.165),
                (bx, sy - 0.036, wall + sd - 0.045),
            ]
            add_curved_tube(body, brace_spine, [0.009, 0.008, 0.008, 0.009], "iron", sides=6, smooth=True)

        # Row of varied-height clothbound music books on the left half of the shelf
        bx = sx0 + 0.10
        books = [
            (0.055, 0.24, 0.19, 0.0, "book-red"),
            (0.045, 0.21, 0.18, 0.0, "book-teal"),
            (0.062, 0.26, 0.20, 0.0, "piano-warm"),
            (0.048, 0.22, 0.18, 0.0, "book-violet"),
            (0.052, 0.25, 0.19, 0.0, "book-green"),
            (0.042, 0.20, 0.17, 0.0, "paper"),
            (0.048, 0.23, 0.18, -14.0, "book-red"),  # leaning casually!
        ]
        for bw, bh, bd, tilt, tone in books:
            cx_b = bx + bw * 0.5 + (0.045 if tilt < 0 else 0.0)
            cz_b = wall + 0.02 + bd * 0.5
            add_bevel_box(
                body,
                (cx_b - bw * 0.5, sy, cz_b - bd * 0.5),
                (cx_b + bw * 0.5, sy + bh, cz_b + bd * 0.5),
                tone,
                bevel=0.004,
                segs=1,
                rot_xyz=(0.0, 0.0, tilt),
                pivot=(cx_b, sy, cz_b),
            )
            # Subtle gold spine band on upright books
            if tilt == 0.0 and tone != "paper":
                add_bevel_box(
                    body,
                    (cx_b - bw * 0.48, sy + bh * 0.72, wall + 0.02 + bd - 0.004),
                    (cx_b + bw * 0.48, sy + bh * 0.78, wall + 0.02 + bd + 0.004),
                    "gold",
                    bevel=0.001,
                    segs=1,
                )
            bx += bw + 0.008

        # Horizontal mini-stack of 2 notebooks + small brass bookend/tuning-fork ornament in center
        mid_x = sx0 + 0.78
        add_bevel_box(
            body, (mid_x - 0.12, sy, wall + 0.04), (mid_x + 0.12, sy + 0.036, wall + 0.22), "book-teal", bevel=0.004, segs=1
        )
        add_bevel_box(
            body, (mid_x - 0.10, sy + 0.036, wall + 0.05), (mid_x + 0.11, sy + 0.068, wall + 0.21), "paper", bevel=0.004, segs=1, rot_xyz=(0, 8, 0), pivot=(mid_x, sy + 0.036, wall + 0.13)
        )
        # Sculpted brass tuning fork mounted upright on a wooden acoustic resonator box!
        tf_y = sy + 0.068
        tf_z = wall + 0.13
        add_bevel_box(
            body, (mid_x - 0.052, tf_y, tf_z - 0.036), (mid_x + 0.052, tf_y + 0.038, tf_z + 0.036), "piano-trim", bevel=0.004, segs=1
        )
        # Stem + U-shaped twin resonant prongs of the brass tuning fork
        add_lathe(body, (mid_x, tf_y + 0.036, tf_z), [(0.0, 0.010), (0.048, 0.007)], "gold", segs=8, smooth=True)
        fork_u = [
            (mid_x - 0.032, tf_y + 0.185, tf_z),
            (mid_x - 0.030, tf_y + 0.108, tf_z),
            (mid_x - 0.018, tf_y + 0.084, tf_z),
            (mid_x, tf_y + 0.078, tf_z),
            (mid_x + 0.018, tf_y + 0.084, tf_z),
            (mid_x + 0.030, tf_y + 0.108, tf_z),
            (mid_x + 0.032, tf_y + 0.185, tf_z),
        ]
        add_curved_tube(body, fork_u, [0.0065] * len(fork_u), "gold", sides=8, smooth=True)

        # Trailing potted ivy on the right end of the shelf cascading down organically
        px, pz = sx1 - 0.22, wall + 0.13
        add_lathe(
            body,
            (px, sy, pz),
            [(0.0, 0.052), (0.095, 0.072), (0.105, 0.078), (0.128, 0.078), (0.132, 0.066)],
            "terracotta",
            segs=12,
            smooth=True,
        )
        add_lathe(body, (px, sy + 0.118, pz), [(0.0, 0.062), (0.006, 0.062)], "ink", segs=10, smooth=False)
        # Crown leaves + 3 cascading ivy vines draping gracefully over the right front edge!
        for ang_deg, lift, reach, part in (
            (-40, 0.11, 0.09, "leaf"),
            (20, 0.13, 0.08, "stem"),
            (110, 0.12, 0.09, "leaf"),
            (200, 0.10, 0.08, "leaf"),
        ):
            a = math.radians(ang_deg)
            dx, dz = math.sin(a), math.cos(a)
            add_curved_tube(
                body,
                [(px, sy + 0.115, pz), (px + dx * reach * 0.6, sy + 0.115 + lift, pz + dz * reach * 0.6), (px + dx * reach, sy + 0.115 + lift * 0.6, pz + dz * reach)],
                [0.014, 0.026, 0.006],
                part,
                sides=6,
                smooth=True,
            )
        # Cascading trailing vines hanging below shelf
        for v_dx, v_dz, drop in ((0.06, 0.09, 0.30), (0.12, 0.05, 0.24), (-0.02, 0.11, 0.22)):
            vine = [
                (px + v_dx * 0.4, sy + 0.115, pz + v_dz * 0.4),
                (px + v_dx * 0.9, sy + 0.05, pz + v_dz * 1.15),
                (px + v_dx * 1.25, sy - drop * 0.45, pz + v_dz * 1.45),
                (px + v_dx * 1.45, sy - drop, pz + v_dz * 1.35),
            ]
            add_curved_tube(body, vine, [0.006, 0.005, 0.0045, 0.003], "stem", sides=5, smooth=True)
            for k, pt in enumerate(vine[1:]):
                add_bevel_box(
                    body,
                    (pt[0] - 0.028, pt[1] - 0.016, pt[2] - 0.012),
                    (pt[0] + 0.028, pt[1] + 0.016, pt[2] + 0.012),
                    "leaf" if k % 2 == 0 else "stem",
                    bevel=0.009,
                    segs=1,
                    rot_xyz=(18.0, 22.0 * (k - 1), -25.0),
                    pivot=pt,
                )

    # --- Left-center vinyl & sheet-music side cabinet + antique brass-horn gramophone. -----------

    def cabinet(self) -> None:
        """Handsome vintage wooden record & sheet-music side cabinet tucked against the back wall
        below the framed score (well clear of Paws Anka and >1 m behind walkable): tapered legs,
        open record cubbies filled with tilted vinyl sleeves, twin brass-knob drawers, and an
        antique brass-horn gramophone proudly perched on top."""
        lens, wall, body = self.lens, self.wall, self.body
        x0 = lens.at(302, 480, wall).x
        x1 = lens.at(446, 480, wall).x
        back = wall + 0.02
        front = wall + 0.44
        leg_h = 0.155
        top_y = 0.86

        # 1. Four tapered splayed wooden legs grounded cleanly at y = 0
        for sx in (0, 1):
            for sz in (0, 1):
                lx_top = (x0 + 0.08) if sx == 0 else (x1 - 0.08)
                lz_top = (back + 0.06) if sz == 0 else (front - 0.06)
                lx_bot = lx_top + (-0.025 if sx == 0 else 0.025)
                lz_bot = lz_top + (-0.015 if sz == 0 else 0.020)
                add_curved_tube(
                    body, [(lx_bot, 0.0, lz_bot), (lx_top, leg_h + 0.01, lz_top)], [0.017, 0.026], "piano-dark", sides=8, smooth=True
                )
                # Little brass leg ferrule at floor
                add_lathe(body, (lx_bot, 0.0, lz_bot), [(0.0, 0.018), (0.032, 0.020)], "brass", segs=8, smooth=True)

        # 2. Main beveled walnut cabinet carcass (open cubby left 62%, twin drawers right 38%)
        div_x = x0 + (x1 - x0) * 0.62
        # Bottom shelf, top shelf, back panel, left side, right side, center vertical divider
        add_bevel_box(body, (x0, leg_h, back), (x1, leg_h + 0.042, front), "piano-trim", bevel=0.006, segs=1)
        add_bevel_box(body, (x0 - 0.028, top_y - 0.042, back - 0.005), (x1 + 0.028, top_y, front + 0.025), "piano-warm", bevel=0.009, segs=2)
        add_bevel_box(body, (x0, leg_h, back), (x1, top_y - 0.038, back + 0.026), "piano-dark", bevel=0.0, segs=0)
        add_bevel_box(body, (x0, leg_h, back), (x0 + 0.042, top_y - 0.038, front), "piano-trim", bevel=0.006, segs=1)
        add_bevel_box(body, (x1 - 0.042, leg_h, back), (x1, top_y - 0.038, front), "piano-trim", bevel=0.006, segs=1)
        add_bevel_box(body, (div_x - 0.018, leg_h + 0.038, back), (div_x + 0.018, top_y - 0.038, front - 0.008), "piano-trim", bevel=0.004, segs=1)

        # Mid horizontal shelf dividing left open vinyl cubby into upper & lower record bays
        mid_shelf_y = 0.505
        add_bevel_box(
            body, (x0 + 0.038, mid_shelf_y - 0.016, back + 0.02), (div_x - 0.014, mid_shelf_y + 0.016, front - 0.012), "piano-warm", bevel=0.004, segs=1
        )

        # 3. Right bay: two beveled drawers with turned brass pulls
        dr_l, dr_r = div_x + 0.026, x1 - 0.050
        dr_mid = 0.5 * (dr_l + dr_r)
        for dy0, dy1 in ((leg_h + 0.052, mid_shelf_y - 0.012), (mid_shelf_y + 0.012, top_y - 0.054)):
            add_bevel_box(body, (dr_l, dy0, back + 0.04), (dr_r, dy1, front - 0.002), "piano", bevel=0.007, segs=1)
            add_bevel_box(body, (dr_l + 0.032, dy0 + 0.030, front - 0.004), (dr_r - 0.032, dy1 - 0.030, front + 0.010), "piano-warm", bevel=0.004, segs=1)
            # Turned brass drawer knob
            add_lathe(
                body,
                (dr_mid, 0.5 * (dy0 + dy1), front + 0.008),
                [(0.0, 0.015), (0.014, 0.009), (0.024, 0.019), (0.034, 0.015), (0.038, 0.006)],
                "gold",
                segs=10,
                axis="z",
                smooth=True,
            )

        # 4. Left cubbies stuffed with colorful vinyl LP sleeves & music folios!
        # Lower bay: upright vinyl LP jackets (tall 31 cm sleeves)
        lp_palette = ("book-teal", "book-red", "paper", "book-violet", "book-green", "gold", "book-red", "book-teal", "paper", "book-violet")
        lp_x = x0 + 0.068
        for i, tone in enumerate(lp_palette):
            if lp_x > div_x - 0.075:
                break
            tilt = -12.0 if i == len(lp_palette) - 1 or lp_x > div_x - 0.14 else (2.5 if i % 3 == 0 else -1.5)
            w_lp = 0.026 + 0.006 * (i % 2)
            h_lp = 0.275 + 0.014 * (i % 3)
            add_bevel_box(
                body,
                (lp_x, leg_h + 0.044, back + 0.045),
                (lp_x + w_lp, leg_h + 0.044 + h_lp, front - 0.028),
                tone,
                bevel=0.003,
                segs=1,
                rot_xyz=(0.0, 0.0, tilt),
                pivot=(lp_x + w_lp * 0.5, leg_h + 0.044, 0.5 * (back + front)),
            )
            lp_x += w_lp + 0.014

        # Upper bay: neatly stacked horizontal sheet-music folios on left + upright books on right
        for k, (h_s, tone) in enumerate(((0.032, "paper"), (0.028, "book-red"), (0.030, "paper"), (0.026, "book-teal"))):
            sy_f = mid_shelf_y + 0.018 + k * 0.032
            add_bevel_box(
                body,
                (x0 + 0.075, sy_f, back + 0.06),
                (x0 + 0.365, sy_f + h_s, front - 0.035),
                tone,
                bevel=0.003,
                segs=1,
                rot_xyz=(0.0, 4.0 * ((k % 2) * 2 - 1), 0.0),
                pivot=(x0 + 0.22, sy_f, 0.5 * (back + front)),
            )
        for k, (bx_off, bh, tone) in enumerate(((0.40, 0.24, "book-violet"), (0.46, 0.26, "piano-warm"), (0.52, 0.23, "book-green"))):
            if x0 + bx_off + 0.045 < div_x - 0.025:
                add_bevel_box(
                    body,
                    (x0 + bx_off, mid_shelf_y + 0.018, back + 0.06),
                    (x0 + bx_off + 0.045, mid_shelf_y + 0.018 + bh, front - 0.04),
                    tone,
                    bevel=0.004,
                    segs=1,
                )

        # 5. Sculpted Antique Brass-Horn Gramophone sitting proudly on the cabinet top!
        self._gramophone(x0 + 0.44, top_y, 0.5 * (back + front) + 0.01)

        # Small stack of 2 vintage LP sleeves resting flat beside the gramophone on the right
        rx = x1 - 0.24
        rz = 0.5 * (back + front) + 0.02
        add_bevel_box(
            body, (rx - 0.14, top_y, rz - 0.14), (rx + 0.14, top_y + 0.018, rz + 0.14), "book-teal", bevel=0.003, segs=1, rot_xyz=(0, -8, 0), pivot=(rx, top_y, rz)
        )
        add_bevel_box(
            body, (rx - 0.14, top_y + 0.018, rz - 0.14), (rx + 0.14, top_y + 0.034, rz + 0.14), "paper", bevel=0.003, segs=1, rot_xyz=(0, 6, 0), pivot=(rx, top_y + 0.018, rz)
        )
        # Black vinyl disc peeking halfway out of the top sleeve!
        add_lathe(
            body, (rx + 0.04, top_y + 0.034, rz + 0.02), [(0.0, 0.125), (0.006, 0.125)], "black-keys", segs=20, smooth=True
        )
        add_lathe(
            body, (rx + 0.04, top_y + 0.039, rz + 0.02), [(0.0, 0.042), (0.003, 0.042)], "gold", segs=14, smooth=True
        )

    def _gramophone(self, x: float, y: float, z: float) -> None:
        """Antique mahogany & flared brass-horn gramophone: stepped base, hand crank, vinyl
        turntable with crimson label, curved brass tonearm & soundbox, and a sweeping fluted
        morning-glory brass horn facing warmly toward the lesson area."""
        body = self.body
        # Stepped beveled mahogany box plinth
        add_bevel_box(body, (x - 0.175, y, z - 0.165), (x + 0.175, y + 0.036, z + 0.165), "piano-dark", bevel=0.008, segs=1)
        add_bevel_box(body, (x - 0.148, y + 0.032, z - 0.142), (x + 0.148, y + 0.142, z + 0.142), "piano", bevel=0.009, segs=1)
        add_bevel_box(body, (x - 0.162, y + 0.136, z - 0.154), (x + 0.162, y + 0.164, z + 0.154), "piano-warm", bevel=0.008, segs=1)

        # Brass winding crank handle on the right flank of the mahogany base
        crank_pts = [
            (x + 0.148, y + 0.088, z),
            (x + 0.210, y + 0.088, z),
            (x + 0.215, y + 0.052, z + 0.042),
            (x + 0.255, y + 0.052, z + 0.042),
        ]
        add_curved_tube(body, crank_pts, [0.007, 0.007, 0.007, 0.011], "brass", sides=6, smooth=True)

        # Turntable platter, spinning black vinyl LP, crimson label, and brass center spindle
        py = y + 0.164
        add_lathe(body, (x, py, z), [(0.0, 0.032), (0.014, 0.132), (0.026, 0.132)], "iron", segs=20, smooth=True)
        add_lathe(body, (x, py + 0.026, z), [(0.0, 0.126), (0.007, 0.126)], "black-keys", segs=22, smooth=True)
        add_lathe(body, (x, py + 0.032, z), [(0.0, 0.044), (0.004, 0.044)], "felt-red", segs=14, smooth=True)
        add_lathe(body, (x, py + 0.035, z), [(0.0, 0.007), (0.022, 0.005)], "gold", segs=8, smooth=True)

        # Ornate rear brass support bracket & sweeping curved horn elbow!
        bx, bz = x - 0.105, z - 0.095
        bracket_spine = [
            (bx, py - 0.006, bz),
            (bx - 0.020, py + 0.105, bz - 0.015),
            (bx - 0.008, py + 0.195, bz - 0.006),
            (bx + 0.022, py + 0.232, bz + 0.016),
        ]
        add_curved_tube(body, bracket_spine, [0.017, 0.013, 0.014, 0.019], "brass", sides=8, smooth=True)

        # Curved brass tonearm + circular reproducer soundbox resting gently on the vinyl!
        arm_spine = [
            (bx + 0.020, py + 0.215, bz + 0.014),
            (bx + 0.024, py + 0.108, bz + 0.038),
            (x - 0.022, py + 0.064, z + 0.052),
            (x + 0.035, py + 0.056, z + 0.068),
        ]
        add_curved_tube(body, arm_spine, [0.013, 0.010, 0.009, 0.008], "gold", sides=8, smooth=True)
        add_lathe(
            body,
            (x + 0.038, py + 0.052, z + 0.072),
            [(0.0, 0.024), (0.014, 0.024), (0.018, 0.014)],
            "brass",
            segs=12,
            axis="z",
            smooth=True,
        )

        # Sculpted WATERTIGHT flared morning-glory brass horn (single closed shell: throat ->
        # outer flared trumpet -> rolled bell lip -> inner bell cavity -> closed throat!).
        # Stays cleanly below the framed score and opens warmly 3/4 toward the player & lesson!
        horn_spine = [
            Vector((bx + 0.022, py + 0.232, bz + 0.016)),
            Vector((bx + 0.068, py + 0.278, bz + 0.048)),
            Vector((bx + 0.125, py + 0.322, bz + 0.088)),
            Vector((bx + 0.188, py + 0.358, bz + 0.132)),
            Vector((bx + 0.242, py + 0.382, bz + 0.172)),
            Vector((bx + 0.278, py + 0.394, bz + 0.198)),
        ]
        horn_radii = [0.020, 0.032, 0.054, 0.088, 0.128, 0.156]
        n_petals = 10
        segs = 20

        # Build parallel transport frames along spine so cross-sections NEVER twist!
        frames: list[tuple[Vector, Vector, Vector]] = []
        prev_n = None
        for idx, pt in enumerate(horn_spine):
            t_vec = (horn_spine[min(idx + 1, len(horn_spine) - 1)] - horn_spine[max(idx - 1, 0)]).normalized()
            if prev_n is None:
                n_vec = Vector((0.0, 1.0, 0.0))
                n_vec = (n_vec - t_vec * n_vec.dot(t_vec)).normalized()
            else:
                n_vec = (prev_n - t_vec * prev_n.dot(t_vec)).normalized()
            prev_n = n_vec
            b_vec = t_vec.cross(n_vec).normalized()
            frames.append((t_vec, n_vec, b_vec))

        def horn_ring(idx: int, rad: float, flute_amt: float, axial_off: float = 0.0) -> list[Point]:
            t_vec, n_vec, b_vec = frames[idx]
            pt = horn_spine[idx] + t_vec * axial_off
            ring_pts = []
            for k in range(segs):
                a = 2 * math.pi * k / segs
                scallop = 1.0 + flute_amt * math.cos(n_petals * a)
                dir_r = n_vec * math.cos(a) + b_vec * math.sin(a)
                ring_pts.append(tuple(pt + dir_r * (rad * scallop)))
            return ring_pts

        # Continuous closed ring chain: outer throat->rim -> rolled rim -> inner rim->throat
        all_rings: list[list[Point]] = []
        n_st = len(horn_spine)
        for idx in range(n_st):
            fl = 0.055 * (idx / (n_st - 1)) ** 1.5
            all_rings.append(horn_ring(idx, horn_radii[idx], fl, 0.0))
        # Rolled brass bell rim bead (2 intermediate rings curving smoothly into the mouth!)
        all_rings.append(horn_ring(n_st - 1, horn_radii[-1] + 0.005, 0.055, 0.009))
        all_rings.append(horn_ring(n_st - 1, horn_radii[-1] - 0.007, 0.055, 0.008))
        n_outer_bands = len(all_rings) - 1  # band index where interior begins
        # Inner horn wall retreating back down to the throat
        for idx in range(n_st - 1, 0, -1):
            fl = 0.055 * (idx / (n_st - 1)) ** 1.5
            all_rings.append(horn_ring(idx, max(0.014, horn_radii[idx] - 0.011), fl, -0.003))

        # Construct the closed watertight horn loft directly and paint outer=gold, inner=lamp-amber!
        bm = body.bm
        v_rings = [[bm.verts.new(blender(p)) for p in r] for r in all_rings]
        horn_faces: list[bmesh.types.BMFace] = []
        inner_faces: list[bmesh.types.BMFace] = []
        for r_idx, (r0, r1) in enumerate(zip(v_rings, v_rings[1:], strict=False)):
            for i in range(segs):
                j = (i + 1) % segs
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                horn_faces.append(f)
                if r_idx >= n_outer_bands:
                    inner_faces.append(f)
        # Cap start (throat back) and end (deep inside throat) to make it 100% closed watertight!
        f_start = bm.faces.new(list(reversed(v_rings[0])))
        f_end = bm.faces.new(list(v_rings[-1]))
        horn_faces.extend((f_start, f_end))
        inner_faces.append(f_end)

        _paint_faces(body, horn_faces, "gold", smooth=True, recalc_normals=True)
        inner_slot = _ensure_slot(body, "lamp-amber")
        for f in inner_faces:
            f.material_index = inner_slot
        f_start.smooth = False
        f_end.smooth = False

    # --- Lush potted parlour plant in the right corner. ------------------------------------------

    def corner_plant(self) -> None:
        """Sculpted indoor parlour plant in the cozy back-right corner between the piano and the
        right return wall: mid-century 3-legged wooden plant stand, turned fluted terracotta
        planter pot, and a lush fountain of arching broad botanical leaves clearing the piano."""
        body = self.body
        cx, cz = 4.23, -2.96

        # 3-legged wooden plant stand cradling the pot at y = 0.21 m
        stand_y = 0.21
        for k in range(3):
            a = math.radians(20 + 120 * k)
            dx, dz = math.cos(a), math.sin(a)
            add_curved_tube(
                body,
                [(cx + dx * 0.145, 0.0, cz + dz * 0.145), (cx + dx * 0.128, stand_y + 0.11, cz + dz * 0.128)],
                [0.014, 0.016],
                "piano-trim",
                sides=8,
                smooth=True,
            )
            add_curved_tube(
                body,
                [(cx, stand_y, cz), (cx + dx * 0.130, stand_y, cz + dz * 0.130)],
                [0.013, 0.013],
                "piano-trim",
                sides=6,
                smooth=True,
            )

        # Turned ribbed terracotta ceramic planter pot + dark soil disc
        pot_y = stand_y + 0.008
        add_lathe(
            body,
            (cx, pot_y, cz),
            [
                (0.000, 0.100),
                (0.018, 0.116),
                (0.125, 0.142),
                (0.240, 0.156),
                (0.262, 0.170),
                (0.296, 0.172),
                (0.306, 0.152),
            ],
            "terracotta",
            segs=16,
            smooth=True,
        )
        add_lathe(body, (cx, pot_y + 0.280, cz), [(0.0, 0.146), (0.010, 0.146)], "ink", segs=12, smooth=False)

        # Lush fountain of 12 gracefully arching broad parlour-plant leaves (angled gently forward
        # & upward inside the corner so none clip the piano lid or the right return wall!)
        soil_y = pot_y + 0.280
        fronds = [
            # (azim_deg where +X=0, +Z=90, -X=180, -Z=270; height_m, reach_m, blade_w_m, tone)
            (95.0, 0.72, 0.34, 0.086, "leaf"),
            (125.0, 0.78, 0.30, 0.088, "stem"),
            (152.0, 0.64, 0.26, 0.080, "leaf"),
            (68.0, 0.68, 0.32, 0.082, "stem"),
            (110.0, 0.50, 0.38, 0.086, "leaf"),
            (82.0, 0.44, 0.36, 0.082, "leaf"),
            (140.0, 0.46, 0.30, 0.080, "stem"),
            (215.0, 0.76, 0.22, 0.078, "leaf"),
            (255.0, 0.84, 0.24, 0.082, "stem"),
            (295.0, 0.72, 0.22, 0.078, "leaf"),
            (180.0, 0.86, 0.18, 0.076, "leaf"),
            (105.0, 0.90, 0.20, 0.076, "leaf"),
        ]
        for deg, h_leaf, reach, bw, part in fronds:
            a = math.radians(deg)
            dx, dz = math.cos(a), math.sin(a)
            # Slender arched botanical petiole stem
            s0 = Vector((cx + dx * 0.025, soil_y, cz + dz * 0.025))
            s1 = Vector((cx + dx * (reach * 0.36), soil_y + h_leaf * 0.65, cz + dz * (reach * 0.36)))
            s2 = Vector((cx + dx * (reach * 0.72), soil_y + h_leaf * 0.98, cz + dz * (reach * 0.72)))
            s3 = Vector((cx + dx * reach, soil_y + h_leaf * 0.76, cz + dz * reach))
            add_curved_tube(body, [tuple(s0), tuple(s1), tuple(s2)], [0.011, 0.008, 0.006], "stem", sides=5, smooth=True)
            # Broad cupped sculpted leaf blade sweeping from s1 through s2 out to drooping tip s3!
            side_v = Vector((-dz, 0.0, dx))
            blade_pts = [s1, s1.lerp(s2, 0.55) + Vector((0, 0.03, 0)), s2, s2.lerp(s3, 0.55) + Vector((0, 0.015, 0)), s3]
            blade_ws = [0.16, 0.78, 1.00, 0.65, 0.10]
            bo, bi = [], []
            for p, ws in zip(blade_pts, blade_ws, strict=True):
                up_n = Vector((0.0, 1.0, 0.0))
                ro, ri = [], []
                for u in (-1.0, -0.5, 0.0, 0.5, 1.0):
                    # Natural center midrib valley & softly upturned leaf edges
                    cup = 0.018 * (u * u)
                    pt = p + side_v * (u * bw * ws) + up_n * cup
                    ro.append(tuple(pt + up_n * 0.0045))
                    ri.append(tuple(pt - up_n * 0.0045))
                bo.append(ro)
                bi.append(ri)
            add_solid_sheet(body, bo, bi, part, smooth=True)

    # --- Hero Victorian upright piano, open songbook, metronome, teacup & swivel stool. ----------

    def piano(self) -> None:
        """Sculpted antique Victorian upright piano against the back wall: stepped crown cornice
        and hinged lid, three recessed upper panels with twin brass candle sconces, crimson felt
        keybed strip, individually beveled ivory & ebony keys, curved cheek blocks and S-scroll
        console legs on brass casters, brass 3-pedal box, open arched-page songbook, pyramid
        metronome, and a stack of clothbound songbooks with a teacup on the lid."""
        lens, body = self.lens, self.body
        x, y, w, _h = PIANO
        front = lens.depth_at(PIANO_ROW)
        left, right = lens.at(x, y, front).x, lens.at(x + w, y, front).x
        top = lens.at(x, y, front).y
        mid = 0.5 * (left + right)
        back, face = self.wall + 0.01, self.wall + 0.42

        # 1. Plinth base & projecting toe blocks with brass casters
        add_bevel_box(
            body, (left - 0.02, 0.0, back), (right + 0.02, 0.095, face + 0.02), "piano-dark", bevel=0.008, segs=1
        )
        for side_x0, side_x1 in ((left - 0.02, left + 0.11), (right - 0.11, right + 0.02)):
            # Projecting front toe block supporting the S-scroll console leg
            add_bevel_box(
                body,
                (side_x0, 0.032, face),
                (side_x1, 0.095, front - 0.025),
                "piano-dark",
                bevel=0.008,
                segs=1,
            )
            # Little brass caster wheel & collar under front toe
            cx = 0.5 * (side_x0 + side_x1)
            add_lathe(
                body,
                (cx, 0.0, front - 0.075),
                [(0.002, 0.016), (0.014, 0.022), (0.026, 0.016), (0.034, 0.012)],
                "brass",
                segs=10,
                smooth=True,
            )

        # 2. Main upper & lower cabinet case with vertical bevel-edged end pilasters
        add_bevel_box(
            body, (left, 0.09, back), (right, top - 0.03, face), "piano", bevel=0.012, segs=1
        )
        for sx0, sx1 in ((left - 0.008, left + 0.095), (right - 0.095, right + 0.008)):
            add_bevel_box(
                body,
                (sx0, 0.09, back + 0.01),
                (sx1, top - 0.03, face + 0.022),
                "piano-trim",
                bevel=0.010,
                segs=1,
            )

        # 3. Stepped Victorian crown cornice & hinged top lid
        add_bevel_box(
            body,
            (left - 0.022, top - 0.045, back),
            (right + 0.022, top - 0.008, face + 0.036),
            "piano-trim",
            bevel=0.009,
            segs=1,
        )
        add_bevel_box(
            body,
            (left - 0.012, top - 0.014, back + 0.01),
            (right + 0.012, top + 0.008, face + 0.046),
            "piano-warm",
            bevel=0.006,
            segs=1,
        )
        # Beveled top lid overhanging front and sides cleanly
        add_bevel_box(
            body,
            (left - 0.042, top + 0.004, back - 0.005),
            (right + 0.042, top + 0.048, face + 0.068),
            "piano-trim",
            bevel=0.010,
            segs=2,
            smooth_bevel=True,
        )
        # Front half-lid folding seam + brass hinge pins
        add_bevel_box(
            body,
            (left - 0.038, top + 0.046, 0.5 * (back + face) + 0.02),
            (right + 0.038, top + 0.050, 0.5 * (back + face) + 0.028),
            "piano-dark",
            bevel=0.0,
            segs=0,
        )
        for hx in (left + 0.25, right - 0.25):
            add_bevel_box(
                body,
                (hx - 0.032, top + 0.046, 0.5 * (back + face) + 0.012),
                (hx + 0.032, top + 0.053, 0.5 * (back + face) + 0.036),
                "brass",
                bevel=0.003,
                segs=1,
            )

        # 4. Upper front recessed panels (3 Victorian bays) + divider stiles + brass sconces
        up_y0, up_y1 = KEYS + 0.175, top - 0.075
        inner_l, inner_r = left + 0.115, right - 0.115
        span = inner_r - inner_l
        # Left bay (21%), central music bay (58%), right bay (21%) -> sconces frame music book cleanly
        s1 = inner_l + span * 0.21
        s2 = inner_r - span * 0.21
        stile_w = 0.044
        for bx0, bx1 in (
            (inner_l, s1 - stile_w / 2),
            (s1 + stile_w / 2, s2 - stile_w / 2),
            (s2 + stile_w / 2, inner_r),
        ):
            self._piano_panel(bx0, bx1, up_y0, up_y1, face)

        # Twin brass Victorian candle sconces mounted on the two vertical stiles!
        sconce_y = up_y0 + 0.56 * (up_y1 - up_y0)
        for sx in (s1, s2):
            self._piano_sconce(sx, sconce_y, face + 0.008)

        # 5. Lower knee-board panels (flanking the central brass pedal box)
        lo_y0, lo_y1 = 0.125, KEYS - 0.135
        self._piano_panel(inner_l, mid - 0.22, lo_y0, lo_y1, face)
        self._piano_panel(mid + 0.22, inner_r, lo_y0, lo_y1, face)
        # Central narrow knee panel above pedal box
        self._piano_panel(mid - 0.19, mid + 0.19, 0.25, lo_y1, face)

        # 6. Recessed brass pedal lyre/box & three gracefully curved brass pedals
        add_bevel_box(
            body, (mid - 0.19, 0.085, face - 0.005), (mid + 0.19, 0.225, face + 0.016), "piano-dark", bevel=0.005, segs=1
        )
        add_bevel_box(
            body, (mid - 0.16, 0.100, face + 0.012), (mid + 0.16, 0.205, face + 0.022), "brass", bevel=0.004, segs=1
        )
        add_bevel_box(
            body, (mid - 0.145, 0.112, face + 0.018), (mid + 0.145, 0.192, face + 0.026), "piano-dark", bevel=0.003, segs=1
        )
        for dx in (-0.088, 0.0, 0.088):
            px = mid + dx
            pedal_spine = [
                (px, 0.140, face + 0.012),
                (px, 0.128, face + 0.056),
                (px, 0.102, face + 0.105),
                (px, 0.086, face + 0.156),
            ]
            add_curved_tube(
                body,
                pedal_spine,
                [(0.010, 0.008), (0.011, 0.007), (0.016, 0.007), (0.022, 0.0055)],
                "gold",
                sides=8,
                smooth=True,
                up_hint=(1.0, 0.0, 0.0),
            )

        # 7. Fallboard, gold nameplate, crimson felt keybed strip, keybed & sculpted cheeks
        kb_l, kb_r = left + 0.095, right - 0.095
        # Fallboard (folded upright behind the keys) with rounded bevel lip
        add_bevel_box(
            body, (kb_l, KEYS + 0.012, face - 0.005), (kb_r, KEYS + 0.155, face + 0.032), "piano-trim", bevel=0.009, segs=2
        )
        # Subtle gold maker's inlay bar centered on fallboard
        add_bevel_box(
            body, (mid - 0.13, KEYS + 0.072, face + 0.028), (mid + 0.13, KEYS + 0.095, face + 0.036), "gold", bevel=0.002, segs=1
        )
        # Crimson velvet felt strip nestled right behind the keys!
        add_bevel_box(
            body, (kb_l + 0.004, KEYS + 0.008, face + 0.026), (kb_r - 0.004, KEYS + 0.032, face + 0.044), "felt-red", bevel=0.004, segs=1
        )
        # Thick sculpted keybed shelf with beveled front apron
        add_bevel_box(
            body, (left - 0.012, KEYS - 0.088, face - 0.02), (right + 0.012, KEYS - 0.002, front + 0.008), "piano-trim", bevel=0.012, segs=2
        )
        add_bevel_box(
            body, (kb_l, KEYS - 0.028, front - 0.016), (kb_r, KEYS + 0.004, front + 0.014), "piano-warm", bevel=0.008, segs=2
        )

        # Sculpted curved cheek blocks flanking the keyboard + S-scroll cabriole console legs!
        for side_idx, sx in enumerate((left, right - 0.095)):
            sx_mid = sx + 0.0475
            # Curved contoured cheek arm (lofted side profile sweeping smoothly down to keybed)
            cheek_pts = [
                (KEYS + 0.16, face),
                (KEYS + 0.16, face + 0.055),
                (KEYS + 0.115, face + 0.125),
                (KEYS + 0.078, front - 0.045),
                (KEYS + 0.048, front + 0.006),
                (KEYS - 0.088, front + 0.006),
                (KEYS - 0.088, face),
            ]
            r_l = [(sx + 0.002, py, pz) for py, pz in cheek_pts]
            r_r = [(sx + 0.093, py, pz) for py, pz in cheek_pts]
            add_loft(body, [r_l, r_r], "piano-trim", cap_start=True, cap_end=True, smooth=False)
            # Warm wood cheek trim cap along top curve
            cheek_top_spine = [
                (sx_mid, KEYS + 0.155, face + 0.035),
                (sx_mid, KEYS + 0.122, face + 0.115),
                (sx_mid, KEYS + 0.080, front - 0.042),
                (sx_mid, KEYS + 0.052, front - 0.004),
            ]
            add_curved_tube(
                body,
                cheek_top_spine,
                [(0.038, 0.014), (0.036, 0.013), (0.035, 0.012), (0.032, 0.011)],
                "piano-warm",
                sides=8,
                smooth=True,
                up_hint=(1.0, 0.0, 0.0),
            )
            # Gracefully curved S-scroll Victorian truss/console leg under each cheek!
            truss_spine = [
                (sx_mid, KEYS - 0.082, front - 0.042),
                (sx_mid, KEYS - 0.170, front - 0.020),
                (sx_mid, KEYS - 0.300, front - 0.068),
                (sx_mid, KEYS - 0.460, front - 0.095),
                (sx_mid, 0.160, front - 0.062),
                (sx_mid, 0.090, front - 0.070),
            ]
            truss_rads = [
                (0.034, 0.042),
                (0.031, 0.038),
                (0.027, 0.033),
                (0.025, 0.029),
                (0.029, 0.034),
                (0.033, 0.040),
            ]
            add_curved_tube(
                body,
                truss_spine,
                truss_rads,
                "piano-trim",
                sides=8,
                smooth=True,
                up_hint=(1.0, 0.0, 0.0),
            )
            # Decorative turned scroll volute boss at upper console knee
            add_lathe(
                body,
                (sx_mid, KEYS - 0.145, front - 0.018),
                [(-0.042, 0.018), (-0.036, 0.028), (0.036, 0.028), (0.042, 0.018)],
                "piano-warm",
                segs=12,
                axis="x",
                smooth=True,
            )

        # 8. Individual beveled white ivory keys & tapered beveled ebony black keys!
        self._piano_keys(kb_l + 0.012, kb_r - 0.012, face + 0.042, front - 0.012)

        # 9. Sculpted music desk ledge + open curved-page songbook centered between the sconces
        self._piano_music(mid, KEYS + 0.155, face + 0.012)

        # 10. Detailed vintage pyramid metronome on right lid + songbook stack & teacup on left lid!
        lid_y = top + 0.048
        self._metronome(lens.at(1118, y, front).x, lid_y, 0.5 * (back + face) + 0.03)
        self._piano_lid_props(left + 0.28, lid_y, 0.5 * (back + face) + 0.02)

    def _piano_panel(self, x0: float, x1: float, y0: float, y1: float, face: float) -> None:
        """Recessed beveled Victorian case panel with dark moulded frame & warm inner chamfer."""
        body = self.body
        add_bevel_box(
            body, (x0, y0, face - 0.004), (x1, y1, face + 0.014), "piano-dark", bevel=0.005, segs=1
        )
        add_bevel_box(
            body,
            (x0 + 0.024, y0 + 0.024, face + 0.004),
            (x1 - 0.024, y1 - 0.024, face + 0.020),
            "piano-warm",
            bevel=0.006,
            segs=1,
        )
        add_bevel_box(
            body,
            (x0 + 0.042, y0 + 0.042, face + 0.008),
            (x1 - 0.042, y1 - 0.042, face + 0.026),
            "piano",
            bevel=0.006,
            segs=1,
        )

    def _piano_sconce(self, x: float, y: float, z: float) -> None:
        """Antique brass piano candle sconce: turned wall rosette, curved S-arm, drip saucer
        and cream wax candle stub."""
        body = self.body
        # Wall rosette plate
        add_lathe(
            body,
            (x, y, z),
            [(0.0, 0.028), (0.008, 0.026), (0.014, 0.015)],
            "brass",
            segs=10,
            axis="z",
            smooth=True,
        )
        # Gracefully curved S-arm extending forward
        arm_spine = [
            (x, y, z + 0.010),
            (x, y - 0.028, z + 0.045),
            (x, y - 0.032, z + 0.095),
            (x, y - 0.008, z + 0.128),
            (x, y + 0.014, z + 0.132),
        ]
        add_curved_tube(body, arm_spine, [0.007, 0.006, 0.0055, 0.006, 0.007], "brass", sides=6, smooth=True)
        # Flared brass bobeche drip saucer + socket cup
        cx, cy, cz = x, y + 0.014, z + 0.132
        add_lathe(
            body,
            (cx, cy, cz),
            [(0.0, 0.010), (0.008, 0.032), (0.015, 0.030), (0.018, 0.017), (0.038, 0.017)],
            "gold",
            segs=12,
            smooth=True,
        )
        # Cream wax candle stub + dark wick
        add_lathe(
            body,
            (cx, cy + 0.035, cz),
            [(0.0, 0.013), (0.068, 0.0125), (0.074, 0.009)],
            "paper-bright",
            segs=10,
            smooth=True,
        )
        add_lathe(
            body,
            (cx, cy + 0.107, cz),
            [(0.0, 0.0022), (0.012, 0.0014)],
            "ink",
            segs=5,
            smooth=False,
        )

    def _piano_keys(self, left: float, right: float, back: float, front: float) -> None:
        """Individually beveled white ivory keys with crisp shadow grooves and tapered beveled
        ebony black keys arranged in classic 2-and-3 octave groups."""
        body = self.body
        # Dark recessed keybed tray underneath so key gaps read crisply
        add_bevel_box(
            body, (left - 0.004, KEYS - 0.004, back - 0.006), (right + 0.004, KEYS + 0.006, front - 0.004), "piano-dark", bevel=0.0, segs=0
        )
        n_white = 38
        pitch = (right - left) / n_white
        gap = 0.0028
        for i in range(n_white):
            kx0 = left + i * pitch + gap * 0.5
            kx1 = left + (i + 1) * pitch - gap * 0.5
            add_bevel_box(
                body,
                (kx0, KEYS + 0.002, back),
                (kx1, KEYS + 0.026, front),
                "keys",
                bevel=0.0,
                segs=0,
            )
        # Ebony sharps/flats in authentic 2-and-3 pattern, subtly tapered upward
        reach = back + 0.58 * (front - back)
        for i in range(n_white - 1):
            if i % 7 in (2, 6):
                continue
            bx = left + (i + 1) * pitch
            bw_base = pitch * 0.34
            bw_top = pitch * 0.28
            # Tapered sharp key loft (sloped front like a real ebony key!)
            r_bot = [
                (bx - bw_base, KEYS + 0.022, back - 0.002),
                (bx + bw_base, KEYS + 0.022, back - 0.002),
                (bx + bw_base, KEYS + 0.022, reach),
                (bx - bw_base, KEYS + 0.022, reach),
            ]
            r_top = [
                (bx - bw_top, KEYS + 0.048, back - 0.002),
                (bx + bw_top, KEYS + 0.048, back - 0.002),
                (bx + bw_top, KEYS + 0.046, reach - 0.016),
                (bx - bw_top, KEYS + 0.046, reach - 0.016),
            ]
            add_loft(body, [r_bot, r_top], "black-keys", smooth=False)

    def _piano_music(self, x: float, y: float, face: float) -> None:
        """Molded wooden music desk rail holding an open hardcover songbook with smoothly arched
        cream pages, crisp music staves, bar lines, and notes."""
        body = self.body
        # Sculpted wooden music ledge + twin decorative support brackets
        add_bevel_box(
            body, (x - 0.36, y - 0.018, face - 0.004), (x + 0.36, y + 0.004, face + 0.112), "piano-warm", bevel=0.005, segs=1
        )
        add_bevel_box(
            body, (x - 0.36, y + 0.002, face + 0.095), (x + 0.36, y + 0.022, face + 0.114), "piano-trim", bevel=0.004, segs=1
        )
        # Hardcover spine & dark cover boards peeking behind the curved pages
        tilt_rad = math.radians(-16.0)
        ct, st = math.cos(tilt_rad), math.sin(tilt_rad)
        h_book = 0.31
        w_half = 0.235
        base_z = face + 0.088

        def book_pt(u: float, v: float, lift: float) -> Point:
            # u: -1..1 across book, v: 0..1 bottom to top, lift: forward off plane
            bx = x + u * w_half
            by = y + 0.004 + v * h_book * ct + lift * (-st)
            bz = base_z + v * h_book * st + lift * ct
            return (bx, by, bz)

        # Dark crimson-brown cloth cover backing behind pages
        cov_o, cov_i = [], []
        for iv in (0.0, 1.0):
            ro, ri = [], []
            for iu in (-1.05, -0.04, 0.04, 1.05):
                ro.append(book_pt(iu, iv * 1.04 - 0.02, -0.004))
                ri.append(book_pt(iu, iv * 1.04 - 0.02, -0.015))
            cov_o.append(ro)
            cov_i.append(ri)
        add_solid_sheet(body, cov_o, cov_i, "curtain", smooth=False)

        # Smoothly arched left & right cream pages (genuine open-book S-curve!)
        n_u, n_v = 9, 4
        for side in (-1, 1):
            po, pi = [], []
            for iv in range(n_v):
                v = iv / (n_v - 1)
                ro, ri = [], []
                for iu in range(n_u):
                    t = iu / (n_u - 1)  # 0 at spine -> 1 at outer edge
                    u = side * (0.015 + 0.985 * t)
                    # Gentle arch peaking around t=0.45, curling softly at the outer edge
                    arch = 0.026 * math.sin(t * math.pi * 0.88) + 0.006 * t * v
                    thick = 0.011 * (1.0 - 0.25 * t)
                    ro.append(book_pt(u, v, arch))
                    ri.append(book_pt(u, v, arch - thick))
                if side < 0:
                    ro.reverse()
                    ri.reverse()
                po.append(ro)
                pi.append(ri)
            add_solid_sheet(body, po, pi, "paper", smooth=True)

            # Readable music staves & musical note heads curving cleanly with the page!
            for staff_v in (0.28, 0.56, 0.78):
                for line_i in range(4):
                    lv = staff_v + 0.024 * line_i
                    pts = []
                    for k in range(3):
                        t = 0.14 + 0.72 * k / 2
                        u = side * (0.015 + 0.985 * t)
                        arch = 0.026 * math.sin(t * math.pi * 0.88) + 0.006 * t * lv
                        pts.append(book_pt(u, lv, arch + 0.0028))
                    add_curved_tube(body, pts, [0.0016] * len(pts), "ink", sides=3, smooth=False)
                # Note dots along the staff
                for ni, nt in enumerate((0.25, 0.44, 0.62, 0.76)):
                    nv = staff_v + 0.022 * ((ni + (1 if side > 0 else 0)) % 3)
                    u = side * (0.015 + 0.985 * nt)
                    arch = 0.026 * math.sin(nt * math.pi * 0.88) + 0.006 * nt * nv
                    np_pos = book_pt(u, nv, arch + 0.004)
                    add_bevel_box(
                        body,
                        (np_pos[0] - 0.007, np_pos[1] - 0.005, np_pos[2] - 0.002),
                        (np_pos[0] + 0.007, np_pos[1] + 0.005, np_pos[2] + 0.004),
                        "ink",
                        bevel=0.0,
                        segs=0,
                    )

    def _metronome(self, x: float, y: float, z: float) -> None:
        """Classic wooden pyramid metronome with stepped plinth, recessed dark graduated scale,
        brass winding key, swung brass pendulum arm, and trapezoidal sliding weight."""
        body = self.body
        # Turned slightly (~-10 deg) toward the player for lively silhouette
        yaw = -10.0
        # Stepped wooden plinth base
        add_bevel_box(
            body, (x - 0.082, y, z - 0.072), (x + 0.082, y + 0.026, z + 0.072), "piano-trim", bevel=0.006, segs=1, rot_xyz=(0, yaw, 0), pivot=(x, y, z)
        )
        # Tapered beveled 4-sided pyramid body (lofted 3 rings so edges read cleanly)
        def pyr_ring(dy: float, hw: float, hd: float) -> list[Point]:
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            pts = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
            return [(x + px * c + pz * s, y + dy, z - px * s + pz * c) for px, pz in pts]

        add_loft(
            body,
            [
                pyr_ring(0.024, 0.072, 0.062),
                pyr_ring(0.145, 0.044, 0.040),
                pyr_ring(0.245, 0.020, 0.020),
                pyr_ring(0.258, 0.012, 0.012),
            ],
            "metronome",
            smooth=False,
        )
        # Recessed dark graduated tempo scale faceplate on the front slope
        add_bevel_box(
            body,
            (x - 0.028, y + 0.036, z + 0.036),
            (x + 0.028, y + 0.210, z + 0.056),
            "ink",
            bevel=0.003,
            segs=1,
            rot_xyz=(-11.5, yaw, 0.0),
            pivot=(x, y + 0.04, z + 0.056),
        )
        # Brass pendulum rod swung jauntily to the right + sliding trapezoidal weight
        piv = (x, y + 0.045, z + 0.064)
        bob_tip = (x + 0.068, y + 0.232, z + 0.048)
        add_curved_tube(body, [piv, bob_tip], [0.0042, 0.0032], "gold", sides=6, smooth=True)
        # Sliding brass weight
        wt = (x + 0.047, y + 0.175, z + 0.053)
        add_bevel_box(
            body,
            (wt[0] - 0.015, wt[1] - 0.014, wt[2] - 0.008),
            (wt[0] + 0.015, wt[1] + 0.014, wt[2] + 0.008),
            "gold",
            bevel=0.004,
            segs=1,
            rot_xyz=(0.0, yaw, -20.0),
            pivot=wt,
        )
        # Brass winding key sticking out on the right side
        add_lathe(
            body,
            (x + 0.058, y + 0.072, z),
            [(0.0, 0.006), (0.022, 0.005), (0.028, 0.015), (0.034, 0.006)],
            "brass",
            segs=8,
            axis="x",
            smooth=True,
        )

    def _piano_lid_props(self, x: float, y: float, z: float) -> None:
        """Lived-in Song Master details on the left side of the piano lid: a stack of three
        clothbound songbooks and a warm ceramic teacup on its saucer."""
        body = self.body
        # Stack of 3 slightly askew beveled hardcover songbooks with visible cream page edges
        cur_y = y
        for w, d, h, ang, cover in (
            (0.28, 0.21, 0.036, 4.0, "book-teal"),
            (0.25, 0.19, 0.032, -7.0, "book-red"),
            (0.23, 0.18, 0.028, 11.0, "book-violet"),
        ):
            # Bottom & top cover boards + spine
            add_bevel_box(
                body,
                (x - w / 2, cur_y, z - d / 2),
                (x + w / 2, cur_y + h, z + d / 2),
                cover,
                bevel=0.004,
                segs=1,
                rot_xyz=(0, ang, 0),
                pivot=(x, cur_y, z),
            )
            # Cream page block peeking out slightly on the front/right edge
            add_bevel_box(
                body,
                (x - w / 2 + 0.010, cur_y + 0.005, z - d / 2 + 0.006),
                (x + w / 2 + 0.003, cur_y + h - 0.005, z + d / 2 + 0.003),
                "paper",
                bevel=0.002,
                segs=1,
                rot_xyz=(0, ang, 0),
                pivot=(x, cur_y, z),
            )
            cur_y += h + 0.001

        # Ceramic teacup resting on its saucer next to the books
        tx, tz = x + 0.27, z + 0.02
        add_lathe(
            body,
            (tx, y, tz),
            [(0.0, 0.044), (0.007, 0.068), (0.014, 0.072), (0.016, 0.056), (0.009, 0.038)],
            "paper-bright",
            segs=14,
            smooth=True,
        )
        add_lathe(
            body,
            (tx, y + 0.011, tz),
            [(0.0, 0.028), (0.012, 0.038), (0.048, 0.046), (0.078, 0.049), (0.082, 0.043)],
            "paper-bright",
            segs=14,
            smooth=True,
        )
        # Warm tea inside the cup
        add_lathe(
            body,
            (tx, y + 0.075, tz),
            [(0.0, 0.041), (0.004, 0.041)],
            "piano",
            segs=12,
            smooth=False,
        )
        # Curved teacup handle
        handle_spine = [
            (tx + 0.044, y + 0.074, tz),
            (tx + 0.072, y + 0.068, tz),
            (tx + 0.074, y + 0.044, tz),
            (tx + 0.056, y + 0.030, tz),
            (tx + 0.038, y + 0.032, tz),
        ]
        add_curved_tube(body, handle_spine, [0.006] * len(handle_spine), "paper-bright", sides=6, smooth=True)

    def piano_stool(self) -> None:
        """Antique Victorian swivel piano stool tucked cleanly in front of the upright piano
        (well behind the walkable line): splayed curved tripod legs with brass ferrules, turned
        wood column, height-adjustment screw, beveled wooden apron, and domed crimson cushion."""
        lens, body = self.lens, self.body
        x, y, w, _h = PIANO
        front = lens.depth_at(PIANO_ROW)
        left, right = lens.at(x, y, front).x, lens.at(x + w, y, front).x
        cx = 0.5 * (left + right) + 0.05
        cz = front + 0.28  # z ~ -2.55, leaving >30 cm clearance behind walkable z=-2.06
        # Its sitter faces the piano, back to the room.
        self.room.seat("piano-stool", (cx, 0.57, cz - 0.17), facing=180, kind="stool")

        # Turned central wood baluster pedestal
        add_lathe(
            body,
            (cx, 0.11, cz),
            [
                (0.00, 0.036),
                (0.04, 0.054),
                (0.09, 0.048),
                (0.14, 0.034),
                (0.20, 0.046),
                (0.26, 0.038),
                (0.29, 0.050),
                (0.32, 0.042),
            ],
            "piano-trim",
            segs=14,
            smooth=True,
        )
        # Dark iron height-adjustment screw rod
        add_lathe(
            body, (cx, 0.42, cz), [(0.0, 0.017), (0.065, 0.017)], "iron", segs=10, smooth=True
        )
        # Three gracefully splayed curved tripod feet with brass claw-tip ferrules
        for k in range(3):
            ang = math.radians(30 + 120 * k)
            dx, dz = math.cos(ang), math.sin(ang)
            leg_spine = [
                (cx + dx * 0.030, 0.175, cz + dz * 0.030),
                (cx + dx * 0.115, 0.140, cz + dz * 0.115),
                (cx + dx * 0.185, 0.075, cz + dz * 0.185),
                (cx + dx * 0.215, 0.025, cz + dz * 0.215),
            ]
            add_curved_tube(
                body,
                leg_spine,
                [(0.024, 0.020), (0.021, 0.018), (0.018, 0.016), (0.015, 0.014)],
                "piano-trim",
                sides=8,
                smooth=True,
                up_hint=(0.0, 1.0, 0.0),
            )
            # Brass ferrule foot grounded cleanly at y = 0
            add_lathe(
                body,
                (cx + dx * 0.220, 0.0, cz + dz * 0.220),
                [(0.0, 0.018), (0.016, 0.020), (0.030, 0.014)],
                "brass",
                segs=10,
                smooth=True,
            )

        # Round beveled wood seat frame + plush domed crimson velvet cushion + central tuft button
        add_lathe(
            body,
            (cx, 0.465, cz),
            [(0.0, 0.145), (0.012, 0.195), (0.044, 0.198), (0.052, 0.185)],
            "piano-warm",
            segs=18,
            smooth=True,
        )
        add_lathe(
            body,
            (cx, 0.512, cz),
            [(0.0, 0.186), (0.018, 0.194), (0.040, 0.175), (0.056, 0.125), (0.064, 0.055), (0.066, 0.012)],
            "felt-red",
            segs=18,
            smooth=True,
        )
        # Subtle brass decorative stud trim around cushion base + center tuft button
        add_lathe(
            body, (cx, 0.576, cz), [(0.0, 0.014), (0.008, 0.011), (0.011, 0.004)], "gold", segs=8, smooth=True
        )

    # --- Sculpted turned-wood lesson chair. ------------------------------------------------------

    def chair(self) -> None:
        """Sculpted turned-wood craft lesson chair turned 25° toward the piano: splayed lathed
        legs with decorative turnings, H-stretchers, contoured beveled saddle seat, reclined
        turned back stiles with acorn finials, steam-bent arched crest rail, shaped fiddle splat,
        and twin turned spindles."""
        lens, body = self.lens, self.body
        x, y, w, h = CHAIR
        front = lens.depth_at(y + h)
        foot = lens.floor(x + w / 2, y + h)
        turn_rad = math.radians(CHAIR_TURN)
        ct, st = math.cos(turn_rad), math.sin(turn_rad)
        cx, cz = foot.x, front - 0.22
        seat_y = 0.46

        def to_world(u: float, v: float, s: float) -> Point:
            return (cx + u * ct + s * st, v, cz - u * st + s * ct)

        # Its sitter faces out over its front edge (+s), turned toward the piano.
        self.room.seat("chair", to_world(0.0, seat_y + 0.02, 0.19), facing=CHAIR_TURN, kind="chair")

        def chair_tube(spine_local: Sequence[Point], radii: Sequence[float | tuple[float, float]], part: str, sides: int = 8) -> None:
            pts = [to_world(*p) for p in spine_local]
            add_curved_tube(body, pts, radii, part, sides=sides, smooth=True, up_hint=(st, 0.0, ct))

        # 1. Four splayed turned legs with subtle ring turnings (grounded cleanly at y = 0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                u_top, s_top = sx * 0.195, sz * 0.175
                u_bot, s_bot = sx * 0.222, sz * 0.205
                # 7-station turned tapered leg profile
                leg_pts = []
                leg_rads = [0.016, 0.019, 0.023, 0.018, 0.022, 0.020, 0.024]
                for frac in (0.0, 0.18, 0.34, 0.46, 0.62, 0.80, 1.0):
                    leg_pts.append(
                        (
                            u_bot + (u_top - u_bot) * frac,
                            (seat_y - 0.025) * frac,
                            s_bot + (s_top - s_bot) * frac,
                        )
                    )
                chair_tube(leg_pts, leg_rads, "chair", sides=10)

        # 2. Turned H-stretchers bracing the four splayed legs cleanly
        ry = 0.165
        frac_r = ry / (seat_y - 0.025)
        ru = 0.222 + (0.195 - 0.222) * frac_r
        rs = 0.205 + (0.175 - 0.205) * frac_r
        # Side rails (left and right)
        for sx in (-1, 1):
            chair_tube(
                [(sx * ru, ry, -rs), (sx * ru, ry, 0.0), (sx * ru, ry, rs)],
                [0.012, 0.015, 0.012],
                "chair-trim",
                sides=8,
            )
        # Central cross stretcher + front stretcher
        chair_tube([(-ru, ry, 0.0), (0.0, ry, 0.0), (ru, ry, 0.0)], [0.012, 0.016, 0.012], "chair-trim", sides=8)
        chair_tube([(-ru, ry + 0.03, rs), (0.0, ry + 0.03, rs), (ru, ry + 0.03, rs)], [0.011, 0.014, 0.011], "chair-trim", sides=8)

        # 3. Seat apron frame + thick contoured beveled wooden saddle seat
        add_bevel_box(
            body,
            (cx - 0.21, seat_y - 0.062, cz - 0.19),
            (cx + 0.21, seat_y - 0.024, cz + 0.19),
            "chair-trim",
            bevel=0.008,
            segs=1,
            rot_xyz=(0.0, CHAIR_TURN, 0.0),
            pivot=(cx, seat_y, cz),
        )
        # Sculpted rounded-corner thick wooden seat plank
        seat_rings = []
        n_s = 16
        for dy, scale, front_bulge in ((-0.032, 0.94, 0.0), (-0.018, 1.01, 0.015), (-0.002, 1.00, 0.012), (0.006, 0.92, 0.0)):
            ring_pts = []
            for i in range(n_s):
                a = 2 * math.pi * i / n_s
                ca, sa = math.cos(a), math.sin(a)
                # Superellipse (squircle) for soft rounded square seat silhouette
                su = math.copysign(abs(ca) ** 0.55, ca) * 0.245 * scale
                ss = math.copysign(abs(sa) ** 0.55, sa) * 0.225 * scale
                # Gently wider at the front (+s) like a real wooden chair
                su *= 1.0 + 0.06 * (ss / 0.225)
                if ss > 0:
                    ss += front_bulge * (1.0 - (su / 0.26) ** 2)
                ring_pts.append(to_world(su, seat_y + dy, ss))
            seat_rings.append(ring_pts)
        add_loft(body, seat_rings, "chair", cap_start=True, cap_end=True, smooth=True, cap_flat=True)

        # 4. Gently reclined turned rear stiles curving slightly backward + carved acorn finials
        for sx in (-1, 1):
            stile_pts = [
                (sx * 0.195, seat_y - 0.01, -0.175),
                (sx * 0.200, seat_y + 0.14, -0.190),
                (sx * 0.208, seat_y + 0.30, -0.212),
                (sx * 0.216, seat_y + 0.48, -0.236),
                (sx * 0.218, seat_y + 0.535, -0.242),
            ]
            chair_tube(stile_pts, [0.022, 0.020, 0.019, 0.020, 0.014], "chair", sides=10)
            # Decorative turned acorn finial on top of each stile
            fin = to_world(sx * 0.218, seat_y + 0.532, -0.242)
            add_lathe(
                body,
                fin,
                [(0.0, 0.014), (0.012, 0.022), (0.028, 0.020), (0.044, 0.011), (0.054, 0.003)],
                "chair-trim",
                segs=10,
                smooth=True,
            )

        # 5. Steam-bent arched top crest rail + lower back rail
        crest_spine = []
        crest_rads = []
        for i in range(9):
            t = -1.0 + 2.0 * i / 8
            u = t * 0.224
            arch_y = seat_y + 0.455 + 0.048 * (1.0 - t * t)
            curve_s = -0.232 - 0.026 * (1.0 - t * t)  # gently curved around sitter's back!
            crest_spine.append((u, arch_y, curve_s))
            crest_rads.append((0.016, 0.040 + 0.014 * (1.0 - t * t)))
        chair_tube(crest_spine, crest_rads, "chair", sides=8)

        lower_rail_spine = [
            (-0.198, seat_y + 0.095, -0.185),
            (0.0, seat_y + 0.098, -0.200),
            (0.198, seat_y + 0.095, -0.185),
        ]
        chair_tube(lower_rail_spine, [(0.012, 0.018)] * 3, "chair-trim", sides=8)

        # 6. Shaped vase/fiddle central back splat + twin flanking turned spindles!
        splat_stations = [
            (0.095, 0.046, -0.198),
            (0.165, 0.036, -0.207),
            (0.255, 0.062, -0.220),
            (0.345, 0.056, -0.234),
            (0.420, 0.040, -0.245),
            (0.485, 0.052, -0.254),
        ]
        splat_rings = []
        for dy, hw, ss in splat_stations:
            t_d = 0.011
            splat_rings.append(
                [
                    to_world(-hw, seat_y + dy, ss + t_d),
                    to_world(0.0, seat_y + dy, ss + t_d * 1.25),
                    to_world(hw, seat_y + dy, ss + t_d),
                    to_world(hw, seat_y + dy, ss - t_d),
                    to_world(0.0, seat_y + dy, ss - t_d * 1.15),
                    to_world(-hw, seat_y + dy, ss - t_d),
                ]
            )
        add_loft(body, splat_rings, "chair", smooth=True, cap_flat=True)

        # Flanking slender turned spindles on either side of the fiddle splat
        for sx in (-1, 1):
            sp_pts = [
                (sx * 0.118, seat_y + 0.095, -0.192),
                (sx * 0.120, seat_y + 0.21, -0.208),
                (sx * 0.123, seat_y + 0.34, -0.226),
                (sx * 0.126, seat_y + 0.47, -0.246),
            ]
            chair_tube(sp_pts, [0.009, 0.012, 0.010, 0.009], "chair-trim", sides=8)

    # --- Sculpted vintage brass-and-enamel pendant lamp. -----------------------------------------

    def lamp(self) -> None:
        """Vintage Victorian brass-and-enamel pendant lamp hanging over the lesson: braided cord,
        turned brass gallery collar with bead trim, smoothly domed amber enamel shade with rolled
        edge and glowing cream inner reflector, and a sculpted teardrop Edison bulb."""
        lens, body, z = self.lens, self.body, LAMP_DEPTH
        metres = lens.metres(z)
        top_pt = lens.at(LAMP, 56, z)
        bot_pt = lens.at(LAMP, 84, z)
        ceil_pt = lens.at(LAMP, TOP_PX, z)
        lx, ly_top, ly_bot = top_pt.x, top_pt.y, bot_pt.y
        shade_h = ly_top - ly_bot
        r_max = 38 * metres

        # Braided dark textile cord descending from above the frame
        add_lathe(body, (lx, ly_top + 0.08, z), [(0.0, 0.009), (ceil_pt.y - ly_top, 0.009)], "cord", segs=8, smooth=True)

        # Turned brass cord grip & stepped Victorian gallery socket collar
        add_lathe(
            body,
            (lx, ly_top, z),
            [
                (0.000, 0.056),
                (0.026, 0.044),
                (0.042, 0.050),
                (0.058, 0.032),
                (0.082, 0.026),
                (0.098, 0.014),
            ],
            "brass",
            segs=16,
            smooth=True,
        )

        # Single watertight closed domed enamel shade (top -> outer curve -> rolled lip ->
        # inner glowing reflector -> back to socket ceiling) so normals never flip!
        shade_prof = [
            (shade_h * 1.00, 0.054),
            (shade_h * 0.96, r_max * 0.26),
            (shade_h * 0.78, r_max * 0.42),
            (shade_h * 0.54, r_max * 0.64),
            (shade_h * 0.26, r_max * 0.86),
            (0.024, r_max * 1.00),
            (0.008, r_max * 1.03),
            (0.000, r_max * 0.98),
            # Inner reflector starts at band index 7
            (0.016, r_max * 0.94),
            (shade_h * 0.28, r_max * 0.80),
            (shade_h * 0.58, r_max * 0.56),
            (shade_h * 0.84, r_max * 0.30),
            (shade_h * 0.94, 0.048),
        ]
        segs = 22
        bm = body.bm
        s_rings = []
        for dy, r in shade_prof:
            s_rings.append(
                [bm.verts.new(blender((lx + r * math.cos(2 * math.pi * k / segs), ly_bot + dy, z + r * math.sin(2 * math.pi * k / segs)))) for k in range(segs)]
            )
        shade_faces: list[bmesh.types.BMFace] = []
        refl_faces: list[bmesh.types.BMFace] = []
        for r_idx, (r0, r1) in enumerate(zip(s_rings, s_rings[1:], strict=False)):
            for i in range(segs):
                j = (i + 1) % segs
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                shade_faces.append(f)
                if r_idx >= 7:
                    refl_faces.append(f)
        f_top = bm.faces.new(list(reversed(s_rings[0])))
        f_in = bm.faces.new(list(s_rings[-1]))
        shade_faces.extend((f_top, f_in))
        refl_faces.append(f_in)
        _paint_faces(body, shade_faces, "lamp-shade", smooth=True, recalc_normals=True)
        bulb_slot = _ensure_slot(body, "bulb")
        gold_slot = _ensure_slot(body, "gold")
        for r_idx, (r0, r1) in enumerate(zip(s_rings, s_rings[1:], strict=False)):
            if r_idx in (5, 6):
                for f in shade_faces[r_idx * segs : (r_idx + 1) * segs]:
                    f.material_index = gold_slot
        for f in refl_faces:
            f.material_index = bulb_slot
        f_top.smooth = False
        f_in.smooth = False

        # Sculpted smooth teardrop Edison glass bulb glowing softly beneath the collar
        bulb_y = ly_bot - 0.058
        add_lathe(
            body,
            (lx, bulb_y, z),
            [
                (0.000, 0.006),
                (0.008, 0.026),
                (0.024, 0.042),
                (0.044, 0.046),
                (0.068, 0.036),
                (0.092, 0.022),
                (0.112, 0.020),
            ],
            "bulb",
            segs=16,
            smooth=True,
        )


main()
