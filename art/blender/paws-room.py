"""Paws's room on Gutter Lane (`scene/paws-room`), Act 2: a tiny, cheap bedsit over a kebab shop
where every Act 2 day starts (`weeks.day.sleep`).

Layout (in metres, roughly the size of the Song Master's flat, one view, no follow camera):
- Left back wall: cheap painted bedsit entrance door (`hit_door`, `leaf_door`, `spawn_door`) with
  flat number "4B", tarnished brass hardware, draft mat and coat hooks.
- Left-of-center back wall: narrow single wrought-iron bed (`hit_bed`, `seat_bed` with
  `kind: "bench"`) with a thin mattress, lumpy pillow and colourful indie-dusk patchwork blanket,
  flanked by Paws's empty tripod guitar stand; above the bed hang pinned band flyers, a peeling
  wallpaper damp patch and the hand-drawn "LITERAL VILLAGE" postcard (`hit_postcard`).
- Center back wall: small sash window (`hit_window`) with a crooked curtain, a pint milk bottle on
  the sill, dusk rooftops of Gutter Lane outside and a glowing pink neon "KEBABS" sign casting a
  rose wash across the reveal, over an old cast-iron radiator with a drying sock.
- Open standing floor in the middle around (0.4, -1.0) where Paws wakes up, with a faded bedsit rug
  and a bare bulb hanging on a frayed cord overhead.
- Center-right back wall: crooked dark wooden wardrobe (`hit_wardrobe`), propped on a wedge with one
  door slightly ajar and an old suitcase stacked on top.
- Right corner: compact bedsit kitchenette counter with a one-ring electric hob, battered teal
  kettle and mug, tucked beside a dripping corner sink (`hit_sink`) with chipped porcelain basin,
  tarnished tap with a hanging water droplet, exposed U-bend plumbing, bucket and damp corner tiles.
- Closed-set interior shell (`Room.shell` + right return corner wall + dressed side/front walls,
  #232) so close-ups and reverse views show zero void.

    blender -b --factory-startup --python art/blender/paws-room.py -- \\
        --out frontend/public/models/scenes/paws-room.glb \\
        [--previews docs/screenshots/blender/paws-room]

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

# Indie-dusk cheap bedsit palette (docs/design/STYLE.md).
# Glow materials (`bulb`, `window-glow`, `neon`, `flame`) match look.ts GLOW_MATERIALS.
COLOURS = {
    # Worn floorboards, doormat & faded bedsit rug
    "boards": "#453832",
    "boards-alt": "#4F4038",
    "board-seams": "#2C221E",
    "mat": "#464148",
    "rug-base": "#5A4552",
    "rug-border": "#7B5D4A",
    "rug-accent": "#4E7470",
    "rug-fringe": "#BFB4A0",
    # Peeling cheap wallpaper, damp patches & scuffed woodwork
    "wall": "#6D6A78",
    "wall-stripe": "#63606E",
    "wall-side": "#5D5A68",
    "wall-peel": "#8B8594",
    "plaster": "#595458",
    "plaster-dark": "#433E44",
    "damp-ring": "#4E4A52",
    "skirting": "#352A28",
    "cornice": "#2A1C1A",
    "cornice-mid": "#443634",
    # Cheap painted flat door & metal hardware
    "door-frame": "#2A1C1A",
    "door-paint": "#4A5E58",
    "door-panel": "#3B4C47",
    "door-trim": "#5D726B",
    "brass": "#C9A86A",
    "iron": "#2F2D35",
    "iron-mid": "#43424E",
    "chrome": "#8E8B98",
    "rubber": "#4A464E",
    # Narrow single bed, thin mattress & patchwork blanket
    "mattress": "#C9C0AE",
    "sheet": "#DCD5C6",
    "pillow": "#D9CDB4",
    "pillow-stripe": "#6E7D8C",
    "patch-ochre": "#C99A54",
    "patch-red": "#B84A3E",
    "patch-teal": "#548E87",
    "patch-violet": "#7D7198",
    "patch-blue": "#4B637E",
    "patch-cream": "#CFC3AB",
    "patch-stitch": "#3B343C",
    # Window, dusk rooftops, pink neon "KEBABS" sign & milk bottle
    "dusk-sky": "#2E3A52",
    "haze": "#6E6478",
    "horizon": "#C98A6C",
    "rooftop-near": "#2F2D35",
    "rooftop-mid": "#4A4A5E",
    "rooftop-far": "#6E6A82",
    "window-glow": "#E8B566",  # self-lit glow: distant attic windows across Gutter Lane
    "neon": "#F26B9E",  # self-lit glow: flickering pink kebab-shop neon sign
    "neon-box": "#2A222E",
    "neon-wash": "#A86284",  # flat pink neon tint reflected onto inner reveal & sill
    "curtain": "#6E4648",
    "curtain-fold": "#583639",
    "sill": "#5A463B",
    "milk": "#E8E4DC",
    "glass": "#98AEB5",
    "foil-cap": "#C9A86A",
    # Bare bulb & frayed cord
    "bulb": "#FFE3A0",  # self-lit glow: bare hanging filament bulb
    "cord": "#222128",
    # Band flyers & hand-drawn "LITERAL VILLAGE" postcard
    "paper": "#D9CDB4",
    "paper-cream": "#E8E4DC",
    "tape": "#C7BA96",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "poster-violet": "#8A7FA8",
    "ink": "#2A1C1A",
    "pc-sky": "#7A96AA",
    "pc-hill": "#4E7250",
    "pc-hill-dark": "#3A583E",
    "pc-cottage": "#E2D6C0",
    "pc-roof": "#B55244",
    "pc-sun": "#E8C068",
    # Crooked wardrobe & top clutter
    "wardrobe": "#5E402E",
    "wardrobe-dark": "#432D20",
    "wardrobe-trim": "#73503A",
    "suitcase": "#6E4038",
    "suitcase-strap": "#9A7448",
    "cardboard": "#9E7F5A",
    "shirt-peek": "#4F6A8A",
    # One-ring hob, kettle & kitchenette counter
    "counter-body": "#7A7268",
    "counter-top": "#968D80",
    "counter-dark": "#544E48",
    "hob-body": "#CFC9BE",
    "hob-coil": "#2A2830",
    "flame": "#E87A42",  # self-lit glow: warm electric hob pilot light / ring glow
    "kettle": "#507D7A",
    "kettle-trim": "#3B5E5C",
    "mug": "#C8483B",
    "tea-tin": "#C99A54",
    # Dripping corner sink, tiles & plumbing
    "porcelain": "#DDD8CE",
    "porcelain-stain": "#B8AF9E",
    "tile": "#98ABA4",
    "tile-alt": "#879A94",
    "tile-grout": "#5C6462",
    "water-drop": "#86C8CC",
    "soap": "#D4959C",
    "pipe": "#6B584E",
    "bucket": "#56616E",
    "sock": "#C98A6C",
}

#: Fallback layout metadata used until Annie exports frontend/src/content/rooms/paws-room.json.
DEFAULT_CONTENT = {
    "world": "street",
    "model": "scene/paws-room",
    "label": "PUNLAND · GUTTER LANE BEDSIT",
    "place": {"verb": "In", "name": "Paws's room"},
    "start": {"x": 0.40, "z": -1.00},
    "walkable": [
        {"x": -3.95, "z": -2.15},
        {"x": -1.10, "z": -2.15},
        {"x": -0.60, "z": -2.55},
        {"x": 1.15, "z": -2.55},
        {"x": 4.15, "z": -2.25},
        {"x": 3.45, "z": 0.0},
        {"x": -3.45, "z": 0.0},
    ],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.55, "z": -2.05}},
        {"id": "bed", "target": {"node": "bed"}, "walkTo": {"x": -2.15, "z": -2.05}},
        {"id": "postcard", "target": {"node": "postcard"}, "walkTo": {"x": -1.55, "z": -2.05}},
        {"id": "window", "target": {"node": "window"}, "walkTo": {"x": 0.25, "z": -2.15}},
        {"id": "wardrobe", "target": {"node": "wardrobe"}, "walkTo": {"x": 1.65, "z": -2.15}},
        {"id": "sink", "target": {"node": "sink"}, "walkTo": {"x": 3.55, "z": -2.15}},
    ],
}

# Left outer closed-set wall sits > MARGIN outside cam_main (shadow falls off-screen to the left).
WALL_LEFT = -8.6
# Visible right return wall creating the cramped bedsit corner (same cozy scale as Song Master's flat).
RIGHT_CORNER = 4.65
WALL_TOP = 4.65
SKIRTING_Y = 0.15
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


def add_peeling_damp_patch(
    body: Body,
    x_hinge: float,
    y_top: float,
    width: float,
    height: float,
    z_wall: float,
    *,
    direction: float = 1.0,
    with_peel: bool = True,
) -> None:
    """Organic damp plaster stain with optional curled-back peeling wallpaper ribbon."""
    d = 1.0 if direction >= 0 else -1.0
    # Outer irregular damp halo ring
    halo = [
        (x_hinge - d * width * 0.14, y_top + height * 0.06),
        (x_hinge + d * width * 0.62, y_top + height * 0.10),
        (x_hinge + d * width * 1.08, y_top - height * 0.06),
        (x_hinge + d * width * 1.14, y_top - height * 0.42),
        (x_hinge + d * width * 0.92, y_top - height * 0.88),
        (x_hinge + d * width * 0.44, y_top - height * 1.10),
        (x_hinge + d * width * 0.04, y_top - height * 0.80),
        (x_hinge - d * width * 0.12, y_top - height * 0.36),
    ]
    if d < 0:
        halo.reverse()
    add_poly_slab(body, halo, z_wall + 0.001, z_wall + 0.007, "damp-ring")

    # Exposed jagged damp plaster
    tear = [
        (x_hinge, y_top),
        (x_hinge + d * width * 0.88, y_top - height * 0.04),
        (x_hinge + d * width * 1.00, y_top - height * 0.28),
        (x_hinge + d * width * 0.78, y_top - height * 0.58),
        (x_hinge + d * width * 0.84, y_top - height * 0.84),
        (x_hinge + d * width * 0.38, y_top - height * 0.98),
        (x_hinge + d * width * 0.12, y_top - height * 0.72),
        (x_hinge - d * width * 0.04, y_top - height * 0.36),
    ]
    if d < 0:
        tear.reverse()
    add_poly_slab(body, tear, z_wall + 0.004, z_wall + 0.012, "plaster")

    # Darker damp core stain inside
    stain = [
        (x_hinge + d * width * 0.18, y_top - height * 0.12),
        (x_hinge + d * width * 0.72, y_top - height * 0.18),
        (x_hinge + d * width * 0.60, y_top - height * 0.56),
        (x_hinge + d * width * 0.22, y_top - height * 0.48),
    ]
    if d < 0:
        stain.reverse()
    add_poly_slab(body, stain, z_wall + 0.009, z_wall + 0.016, "plaster-dark")

    if not with_peel:
        return

    # Curled peeling wallpaper ribbon hanging from the tear edge
    bm = body.bm
    steps = 5
    thick = 0.007
    ribs_front = []
    ribs_back = []
    for i in range(steps + 1):
        u = i / steps
        ya = y_top - height * (0.58 + 0.36 * u)
        yb = y_top - height * (0.42 + 0.48 * u)
        xa = x_hinge + d * width * (0.06 + 0.18 * u)
        xb = x_hinge + d * width * (0.76 - 0.12 * u)
        curl_z = z_wall + 0.018 + 0.088 * math.sin(u * math.pi * 0.78) * (u**1.10)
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


class PawsRoom:
    """Tiny, cheap bedsit over a kebab shop on Gutter Lane."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m (same depth as Song Master's flat)
        self.body = room.body()
        # Small sash window opening on the center back wall
        self.win_x0, self.win_x1 = -0.46, 0.86
        self.win_y0, self.win_y1 = 1.24, 2.94

    def build_all(self) -> None:
        self.ground()
        self.shell()
        self.back_wall_and_decor()
        self.guitar_stand()
        self.radiator_and_bulb()
        self.hob_and_kettle()
        self.body.finish("bedsit-shell")

        self.entrance_door()
        self.narrow_bed()
        self.literal_village_postcard()
        self.neon_window()
        self.crooked_wardrobe()
        self.dripping_sink()

    # --- 1. Floorboards, doormat & faded bedsit rug ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Flat contract `floor` at y = 0, front edge at FRONT (0.015 <= 0.02)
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

        # Worn, staggered floorboards across the bedsit floor
        z, row = wall, 0
        plank_d = 0.40
        z_max = room.front - 0.05
        x_max = RIGHT_CORNER - 0.01
        while z < z_max:
            z_next = min(z + plank_d, z_max)
            offset = (row * 1.31) % 2.1
            x = WALL_LEFT + 0.05 + offset
            idx = row
            while x < x_max - 0.05:
                plank_w = 1.9 + 0.55 * ((idx * 3 + row) % 3)
                x_end = min(x + plank_w, x_max)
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
                if x_end < x_max - 0.02:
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
                    (x_max, 0.0022, z_next - 0.008),
                    (x_max, 0.0022, z_next + 0.008),
                    (WALL_LEFT + 0.05, 0.0022, z_next + 0.008),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Scuffed doorway mat inside the bedsit entrance
        add_bevel_box(body, (-4.52, 0.0, wall + 0.09), (-3.50, 0.018, wall + 0.62), "mat", bevel=0.005)

        # Small faded, slightly askew woven rug in the middle standing space (Paws wakes up at 0.4, -1.0)
        rcx, rcz = -0.15, -1.12
        ryaw = 1.6
        piv = (rcx, 0.0, rcz)
        add_box(body, (rcx - 1.50, 0.003, rcz - 0.66), (rcx + 1.50, 0.012, rcz + 0.66), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 1.36, 0.012, rcz - 0.54), (rcx + 1.36, 0.015, rcz + 0.54), "rug-border", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 1.22, 0.015, rcz - 0.44), (rcx + 1.22, 0.018, rcz + 0.44), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 0.55, 0.018, rcz - 0.22), (rcx + 0.55, 0.020, rcz + 0.22), "rug-accent", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 0.25, 0.020, rcz - 0.11), (rcx + 0.25, 0.022, rcz + 0.11), "rug-border", rot_y_deg=ryaw, pivot=piv)
        for side_s in (-1.0, 1.0):
            for k in range(8):
                fz = rcz - 0.56 + k * 0.16
                add_box(
                    body,
                    (rcx + side_s * 1.50, 0.003, fz - 0.026),
                    (rcx + side_s * 1.60, 0.009, fz + 0.026),
                    "rug-fringe",
                    rot_y_deg=ryaw,
                    pivot=piv,
                )

    # --- 2. Closed-set shell with visible cozy right corner wall (#232) ---

    def shell(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        left_min, _ = room.sides(wall)
        if WALL_LEFT > left_min:
            raise ValueError(f"left wall {WALL_LEFT} is inside {left_min}")

        # Single airtight closed-set box from WALL_LEFT (-8.6) to RIGHT_CORNER (+4.65),
        # with no ceiling slab so key light (-6, 9, 2) illuminates the interior cleanly.
        # RIGHT_CORNER is visible on the right of cam_main (like Song Master's flat), giving
        # the cramped bedsit corner while keeping zero sky in reverse and close-up views!
        rc = RIGHT_CORNER
        fz = room.front
        room.shell(body, WALL_LEFT, rc, wall, WALL_TOP, "wall-side", floor="boards")
        # Raise front wall and far-front side walls (z >= 2.5, shadow ends well behind floor)
        # to y = 6.6 so reverse.png shows zero sky while overview.png keeps an open view into the bedsit!
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (rc + 0.2, 6.6, fz + 0.2), "wall")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.5), (WALL_LEFT, 6.6, fz + 0.2), "wall-side")
        add_box(body, (rc, WALL_TOP, 2.5), (rc + 0.2, 6.6, fz + 0.2), "wall-side")

        # Corner timber bead, skirting & top cornice along the visible right return wall
        add_box(body, (rc - 0.032, 0.0, wall), (rc, WALL_TOP, wall + 0.032), "cornice-mid")
        add_box(body, (rc - 0.055, 0.0, wall), (rc, SKIRTING_Y, fz), "skirting")
        add_box(body, (rc - 0.14, CORNICE_Y, wall), (rc, CORNICE_Y + 0.14, fz), "cornice")
        add_box(body, (rc - 0.07, CORNICE_Y - 0.05, wall), (rc, CORNICE_Y + 0.02, fz), "cornice-mid")
        # Faded vertical wallpaper stripes on right return wall
        sz = wall + 1.15
        while sz < fz - 0.3:
            add_box(body, (rc - 0.008, SKIRTING_Y + 0.02, sz), (rc, CORNICE_Y - 0.04, sz + 0.22), "wall-stripe")
            sz += 0.54
        # Crooked taped gig poster on the right return wall (visible in right close-ups & reverse view)
        add_box(body, (rc - 0.024, 1.54, wall + 1.48), (rc - 0.006, 2.26, wall + 2.02), "paper", rot_x_deg=-2.5)
        add_box(body, (rc - 0.030, 1.88, wall + 1.54), (rc - 0.022, 2.18, wall + 1.96), "poster-teal", rot_x_deg=-2.5)
        add_box(body, (rc - 0.030, 1.66, wall + 1.58), (rc - 0.022, 1.76, wall + 1.92), "poster-red", rot_x_deg=-2.5)

        # Dress outer left wall so any left-facing close-up sees a shabby bedsit wall
        parts = {
            "skirting": "skirting",
            "frame": "door-frame",
            "picture": "paper",
            "poster": "paper",
            "poster-mark": "poster-violet",
        }
        room.dress(body, WALL_LEFT, wall, 1.0, parts, 0.92, SKIRTING_Y, pictures=(1.8, 4.6), poster=6.2)

        # Dress front wall behind cam_main so reverse.png shows a lived-in bedsit wall
        add_box(body, (WALL_LEFT, 0.0, fz - 0.015), (rc, WALL_TOP, fz), "wall")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.055), (rc, SKIRTING_Y, fz), "skirting")
        fx_s = -8.0
        while fx_s < rc - 0.3:
            add_box(body, (fx_s, SKIRTING_Y + 0.02, fz - 0.022), (fx_s + 0.22, 5.2, fz - 0.014), "wall-stripe")
            fx_s += 0.56
        # Landlord's framed bedsit rules notice on the front wall (visible in reverse.png)
        add_box(body, (-1.15, 1.68, fz - 0.055), (1.15, 2.52, fz - 0.02), "door-frame")
        add_box(body, (-1.08, 1.75, fz - 0.075), (1.08, 2.45, fz - 0.05), "paper")
        room.sign("front-notice-1", "GUTTER LANE BEDSITS · RENT DUE FRIDAY", "ink", 0.115, (0.0, 2.22, fz - 0.085), turn=(0, 180, 0))
        room.sign("front-notice-2", "NO AMPLIFIERS AFTER 10PM", "poster-red", 0.105, (0.0, 1.94, fz - 0.085), turn=(0, 180, 0))

    # --- 3. Back wall, peeling wallpaper with damp patches & band flyers ---

    def back_wall_and_decor(self) -> None:
        wall, body = self.wall, self.body
        wx0, wx1, wy0, wy1 = self.win_x0, self.win_x1, self.win_y0, self.win_y1
        depth = 0.28

        # Solid back wall built around the recessed small window opening
        for x0, x1, y0, y1 in (
            (WALL_LEFT, wx0, 0.0, WALL_TOP),
            (wx1, RIGHT_CORNER + 0.22, 0.0, WALL_TOP),
            (wx0, wx1, 0.0, wy0),
            (wx0, wx1, wy1, WALL_TOP),
        ):
            add_box(body, (x0, y0, wall - depth), (x1, y1, wall), "wall")

        # Faded vertical cheap wallpaper stripes across the back wall
        sx = -5.6
        while sx < RIGHT_CORNER - 0.1:
            sw = 0.22
            if not (sx + sw > wx0 - 0.02 and sx < wx1 + 0.02):
                add_box(body, (sx, SKIRTING_Y + 0.02, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.007), "wall-stripe")
            else:
                add_box(body, (sx, wy1 + 0.04, wall), (sx + sw, CORNICE_Y - 0.02, wall + 0.007), "wall-stripe")
                add_box(body, (sx, SKIRTING_Y + 0.02, wall), (sx + sw, wy0 - 0.04, wall + 0.007), "wall-stripe")
            sx += 0.52

        # Skirting board along the back wall (split around the entrance doorway x = -4.52 .. -3.50)
        for seg_x0, seg_x1 in ((WALL_LEFT, -4.52), (-3.50, RIGHT_CORNER)):
            add_box(body, (seg_x0, 0.0, wall), (seg_x1, SKIRTING_Y, wall + 0.055), "skirting")

        # Cheap narrow ceiling cornice / dark upper border
        add_box(body, (WALL_LEFT, CORNICE_Y, wall), (RIGHT_CORNER, CORNICE_Y + 0.14, wall + 0.14), "cornice")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.05, wall), (RIGHT_CORNER, CORNICE_Y + 0.02, wall + 0.07), "cornice-mid")

        # PEELING WALLPAPER WITH DAMP PATCHES:
        # 1) Hero damp patch + curling peeling wallpaper above the left side of the bed
        add_peeling_damp_patch(body, -3.26, 3.38, 0.62, 0.84, wall, direction=1.0, with_peel=True)
        # 2) Secondary smaller peeling strip between window and wardrobe
        add_peeling_damp_patch(body, 0.96, 3.28, 0.40, 0.58, wall, direction=1.0, with_peel=True)
        # 3) Spreading damp corner patch climbing the plaster high above the dripping sink
        add_peeling_damp_patch(body, 4.46, 3.38, 0.72, 0.88, wall, direction=-1.0, with_peel=True)

        # PINNED BAND FLYERS (Paws's music dreams pinned above the bed, beside the Literal Village postcard)
        flyers = [
            # (cx, cy, w, h, tilt_deg, accent_col, stripe_col)
            (-2.96, 1.98, 0.34, 0.46, 4.2, "poster-red", "ink"),
            (-2.48, 2.26, 0.36, 0.44, -3.8, "poster-teal", "poster-violet"),
            (-2.34, 1.66, 0.38, 0.32, 2.6, "poster-violet", "patch-ochre"),
            # Extra band gig flyer taped above the kitchenette hob
            (2.86, 2.42, 0.36, 0.46, -4.2, "poster-red", "poster-teal"),
        ]
        for idx_f, (cx, cy, w, h, tilt, accent, stripe) in enumerate(flyers):
            hw, hh = w * 0.5, h * 0.5
            zp = wall + 0.012
            piv = (cx, cy, zp)
            add_box(body, (cx - hw, cy - hh, zp), (cx + hw, cy + hh, zp + 0.012), "paper", rot_z_deg=tilt, pivot=piv)
            # Bold band poster colour block & graphic bars
            add_box(body, (cx - hw + 0.03, cy + 0.01, zp + 0.011), (cx + hw - 0.03, cy + hh - 0.05, zp + 0.017), accent, rot_z_deg=tilt, pivot=piv)
            # Stylized diagonal gig lightning / guitar neck accent across the colour block
            if idx_f == 0:
                add_box(body, (cx - 0.02, cy + 0.03, zp + 0.016), (cx + 0.025, cy + hh - 0.07, zp + 0.022), "paper-cream", rot_z_deg=tilt - 24.0, pivot=piv)
            elif idx_f == 1:
                add_box(body, (cx - 0.06, cy + 0.06, zp + 0.016), (cx + 0.06, cy + 0.14, zp + 0.022), "patch-ochre", rot_z_deg=tilt + 10.0, pivot=piv)
            add_box(body, (cx - hw + 0.04, cy - hh + 0.09, zp + 0.011), (cx + hw - 0.04, cy - hh + 0.14, zp + 0.017), stripe, rot_z_deg=tilt, pivot=piv)
            add_box(body, (cx - hw + 0.05, cy - hh + 0.04, zp + 0.011), (cx + hw - 0.09, cy - hh + 0.07, zp + 0.017), "ink", rot_z_deg=tilt, pivot=piv)
            # Masking tape strips holding top corners
            for tx_s in (-1.0, 1.0):
                tx = cx + tx_s * (hw - 0.02)
                ty = cy + hh - 0.01
                add_box(body, (tx - 0.045, ty - 0.018, zp + 0.016), (tx + 0.045, ty + 0.018, zp + 0.023), "tape", rot_z_deg=tilt - tx_s * 32.0, pivot=(tx, ty, zp + 0.018))

        # Mini Bebas Neue "GIG" lettering on the red flyer above the kitchenette
        self.room.sign("flyer-live", "LIVE", "paper-cream", 0.068, (2.86, 2.52, wall + 0.035), turn=(0, 0, -4.2), spacing=1.12)

        # Cheap light switch & trailing surface-mounted conduit wire beside the door
        sw_x = -3.30
        add_box(body, (sw_x - 0.04, 1.24, wall + 0.008), (sw_x + 0.04, 1.36, wall + 0.034), "paper-cream")
        add_box(body, (sw_x - 0.012, 1.28, wall + 0.032), (sw_x + 0.012, 1.32, wall + 0.046), "ink")
        add_tube(body, [(sw_x, 1.36, wall + 0.014), (sw_x, CORNICE_Y, wall + 0.014)], 0.009, "cord", sides=6)

        # Tiny double wall hook between door and bed
        add_box(body, (-3.42, 1.56, wall + 0.008), (-3.16, 1.66, wall + 0.032), "wardrobe-dark")
        for hx in (-3.36, -3.22):
            add_tube(body, [(hx, 1.61, wall + 0.030), (hx, 1.58, wall + 0.075), (hx, 1.63, wall + 0.085)], 0.008, "brass", sides=6)

    # --- 4. Paws's empty tripod guitar stand by the bed ---

    def guitar_stand(self) -> None:
        """Tubular tripod guitar stand beside the bed's right footboard — empty because Paws
        carries his guitar everywhere."""
        body = self.body
        gx, gz = -0.88, -2.92
        yaw = math.radians(-22.0)
        cy, sy = math.cos(yaw), math.sin(yaw)

        def pt(lx: float, ly: float, lz: float) -> Point:
            return (gx + lx * cy + lz * sy, ly, gz - lx * sy + lz * cy)

        # Three splayed tripod legs resting cleanly on y = 0
        for deg in (90, 210, 330):
            a = math.radians(deg)
            fx, fz = 0.21 * math.cos(a), 0.21 * math.sin(a)
            add_tube(body, [pt(0.0, 0.17, 0.0), pt(fx, 0.018, fz)], [0.012, 0.011], "iron", sides=6)
            add_lathe(body, *pt(fx, 0.0, fz)[::2], [(0.0, 0.018), (0.026, 0.016)], "rubber", sides=7)

        # Central telescoping steel shaft & brass height collar
        add_tube(body, [pt(0.0, 0.11, 0.0), pt(0.0, 0.48, 0.0)], 0.016, "iron", sides=8)
        add_tube(body, [pt(0.0, 0.46, 0.0), pt(0.0, 0.51, 0.0)], 0.023, "brass", sides=8)
        add_tube(body, [pt(0.0, 0.50, 0.0), pt(0.0, 0.78, -0.02)], 0.012, "chrome", sides=8)

        # Lower U-shaped body cradle with rubber foam sleeves (facing forward-right)
        add_tube(body, [pt(0.0, 0.19, 0.0), pt(0.0, 0.17, 0.10)], 0.012, "iron", sides=6)
        for s in (-1.0, 1.0):
            add_tube(
                body,
                [pt(0.0, 0.17, 0.10), pt(s * 0.11, 0.17, 0.12), pt(s * 0.12, 0.20, 0.23), pt(s * 0.12, 0.27, 0.25)],
                [0.012, 0.013, 0.015, 0.013],
                "rubber",
                sides=7,
            )

        # Upper neck yoke with open brass safety strap
        add_tube(body, [pt(0.0, 0.78, -0.02), pt(0.0, 0.79, 0.04)], 0.012, "iron-mid", sides=6)
        for s in (-1.0, 1.0):
            add_tube(
                body,
                [pt(0.0, 0.79, 0.04), pt(s * 0.044, 0.79, 0.07), pt(s * 0.044, 0.80, 0.13)],
                0.012,
                "rubber",
                sides=6,
            )
        add_tube(body, [pt(-0.044, 0.80, 0.125), pt(0.044, 0.80, 0.125)], 0.005, "brass", sides=5)

    # --- 5. Cast-iron radiator under window + overhead bare bulb ---

    def radiator_and_bulb(self) -> None:
        wall, body = self.wall, self.body
        # Old cast-iron ribbed radiator under the small window (x = -0.34 .. +0.74)
        rz = wall + 0.16
        add_box(body, (-0.34, 0.14, rz - 0.055), (0.74, 0.19, rz + 0.055), "iron")
        add_box(body, (-0.34, 0.70, rz - 0.055), (0.74, 0.75, rz + 0.055), "iron")
        for i in range(10):
            rx = -0.30 + i * 0.108
            add_bevel_box(body, (rx - 0.026, 0.12, rz - 0.082), (rx + 0.026, 0.78, rz + 0.082), "iron-mid", bevel=0.008)
        # Floor feed pipe & tarnished brass bleeder valve on left
        add_tube(body, [(-0.39, 0.0, rz), (-0.39, 0.20, rz), (-0.32, 0.20, rz)], 0.016, "brass", sides=6)
        add_tube(body, [(0.78, 0.0, rz), (0.78, 0.18, rz), (0.72, 0.18, rz)], 0.014, "pipe", sides=6)
        # Lone drying wool sock draped over the right end of the radiator
        add_bevel_box(body, (0.44, 0.62, rz + 0.04), (0.58, 0.81, rz + 0.115), "sock", bevel=0.015, rot_z_deg=-6.0)
        add_bevel_box(body, (0.43, 0.50, rz + 0.075), (0.56, 0.65, rz + 0.125), "sock", bevel=0.014, rot_z_deg=5.0)

        # BARE BULB hanging on a frayed cord overhead (positioned cleanly between postcard & window, no shade!)
        bx, bz = -0.82, -1.92
        add_tube(body, [(bx, 3.04, bz), (bx, 4.45, bz)], 0.009, "cord", sides=6)
        # Cheap tarnished brass/bakelite socket holder
        add_lathe(body, bx, bz, [(2.96, 0.036), (3.02, 0.032), (3.07, 0.024)], "brass", sides=10)
        add_lathe(body, bx, bz, [(3.06, 0.026), (3.11, 0.016)], "cord", sides=8)
        # Glowing bare teardrop bulb (`bulb` is self-lit in GLOW_MATERIALS)
        add_lathe(
            body,
            bx,
            bz,
            [(2.80, 0.016), (2.82, 0.046), (2.87, 0.060), (2.92, 0.050), (2.96, 0.030)],
            "bulb",
            sides=14,
            smooth=True,
        )

    # --- 6. One-ring electric hob with battered kettle on kitchenette counter ---

    def hob_and_kettle(self) -> None:
        """Compact scuffed bedsit kitchenette unit beside the corner sink, topped with a one-ring
        electric hob, battered enamel kettle, mug and tea tin."""
        wall, body = self.wall, self.body
        x0, x1 = 2.46, 3.44
        z_back = wall + 0.05
        z_front = z_back + 0.56
        y_top = 0.84

        # Cheap scuffed kitchenette cupboard base with open middle shelf & bottom cupboard door
        add_bevel_box(body, (x0, 0.0, z_back), (x1, y_top - 0.035, z_front - 0.03), "counter-body", bevel=0.008)
        add_box(body, (x0 + 0.02, 0.0, z_back + 0.02), (x1 - 0.02, 0.06, z_front - 0.01), "counter-dark")
        # Open cubby shelf showing a chipped plate & tin cans
        add_box(body, (x0 + 0.05, 0.44, z_front - 0.14), (x1 - 0.05, 0.74, z_front - 0.02), "counter-dark")
        add_box(body, (x0 + 0.06, 0.44, z_front - 0.12), (x1 - 0.06, 0.47, z_front - 0.025), "counter-top")
        # Two soup/baked-bean tins & a stack of two plates in the open shelf
        add_lathe(body, x0 + 0.18, z_front - 0.08, [(0.47, 0.042), (0.58, 0.042)], "poster-red", sides=10)
        add_lathe(body, x0 + 0.29, z_front - 0.09, [(0.47, 0.040), (0.57, 0.040)], "poster-teal", sides=10)
        add_lathe(body, x1 - 0.22, z_front - 0.09, [(0.47, 0.115), (0.49, 0.122)], "paper-cream", sides=12)
        add_lathe(body, x1 - 0.22, z_front - 0.09, [(0.495, 0.112), (0.515, 0.118)], "paper-cream", sides=12)
        # Lower cupboard doors with cheap round knobs
        mx = 0.5 * (x0 + x1)
        for dx0, dx1, kx in ((x0 + 0.04, mx - 0.012, mx - 0.055), (mx + 0.012, x1 - 0.04, mx + 0.055)):
            add_bevel_box(body, (dx0, 0.08, z_front - 0.03), (dx1, 0.41, z_front + 0.006), "counter-top", bevel=0.005)
            add_lathe(body, kx, z_front + 0.022, [(0.31, 0.016), (0.34, 0.016)], "brass", sides=8)

        # Worn Formica countertop overhang
        add_bevel_box(body, (x0 - 0.02, y_top - 0.04, z_back - 0.01), (x1 + 0.02, y_top, z_front + 0.025), "counter-top", bevel=0.008)

        # ONE-RING ELECTRIC HOB on the left-center of the counter
        hx, hz = x0 + 0.35, z_back + 0.29
        add_bevel_box(body, (hx - 0.20, y_top, hz - 0.19), (hx + 0.20, y_top + 0.068, hz + 0.19), "hob-body", bevel=0.008)
        # Cast-iron single electric hotplate ring + recessed spiral groove
        add_lathe(body, hx, hz - 0.01, [(y_top + 0.066, 0.135), (y_top + 0.084, 0.130)], "hob-coil", sides=16, smooth=True)
        add_lathe(body, hx, hz - 0.01, [(y_top + 0.083, 0.095), (y_top + 0.087, 0.090)], "iron-mid", sides=14)
        # Subtle glowing orange pilot indicator light & temperature dial knob on front of hob
        add_box(body, (hx - 0.12, y_top + 0.020, hz + 0.188), (hx - 0.08, y_top + 0.046, hz + 0.202), "flame")
        add_lathe(body, hx + 0.09, hz + 0.205, [(y_top + 0.015, 0.024), (y_top + 0.052, 0.024)], "iron", sides=10)
        # Electrical power cord snaking back to a wall socket above the counter
        add_tube(body, [(hx - 0.16, y_top + 0.03, hz - 0.18), (hx - 0.22, y_top + 0.04, wall + 0.06), (hx - 0.20, y_top + 0.26, wall + 0.03)], 0.008, "cord", sides=6)
        add_box(body, (hx - 0.26, y_top + 0.20, wall + 0.008), (hx - 0.14, y_top + 0.30, wall + 0.036), "paper-cream")

        # BATTERED TEAL ENAMEL KETTLE sitting right on the one-ring hob!
        ky = y_top + 0.084
        add_lathe(
            body,
            hx,
            hz - 0.01,
            [
                (ky, 0.102),
                (ky + 0.024, 0.124),
                (ky + 0.082, 0.120),
                (ky + 0.142, 0.092),
                (ky + 0.168, 0.064),
            ],
            "kettle",
            sides=16,
            smooth=True,
        )
        # Kettle base seam & lid rim + black knob
        add_lathe(body, hx, hz - 0.01, [(ky + 0.020, 0.126), (ky + 0.032, 0.126)], "kettle-trim", sides=16)
        add_lathe(body, hx, hz - 0.01, [(ky + 0.166, 0.066), (ky + 0.184, 0.054)], "chrome", sides=14)
        add_lathe(body, hx, hz - 0.01, [(ky + 0.184, 0.016), (ky + 0.212, 0.026), (ky + 0.222, 0.015)], "iron", sides=10)
        # Curved kettle spout pointing toward the sink (+X)
        add_tube(
            body,
            [
                (hx + 0.082, ky + 0.068, hz - 0.01),
                (hx + 0.150, ky + 0.115, hz - 0.01),
                (hx + 0.180, ky + 0.182, hz - 0.01),
                (hx + 0.200, ky + 0.200, hz - 0.01),
            ],
            [0.029, 0.022, 0.016, 0.014],
            "kettle",
            sides=10,
        )
        # Arched handle over the top of the kettle
        add_tube(
            body,
            [
                (hx - 0.078, ky + 0.150, hz - 0.01),
                (hx - 0.098, ky + 0.242, hz - 0.01),
                (hx, ky + 0.282, hz - 0.01),
                (hx + 0.088, ky + 0.242, hz - 0.01),
                (hx + 0.068, ky + 0.152, hz - 0.01),
            ],
            [0.010, 0.012, 0.016, 0.012, 0.010],
            "iron",
            sides=8,
        )

        # Chipped red mug & mustard tea tin beside the hob
        add_lathe(body, x1 - 0.14, z_front - 0.16, [(y_top, 0.044), (y_top + 0.105, 0.046)], "mug", sides=12)
        add_tube(
            body,
            [
                (x1 - 0.10, y_top + 0.082, z_front - 0.16),
                (x1 - 0.065, y_top + 0.072, z_front - 0.16),
                (x1 - 0.065, y_top + 0.032, z_front - 0.16),
                (x1 - 0.10, y_top + 0.025, z_front - 0.16),
            ],
            0.008,
            "mug",
            sides=6,
        )
        add_bevel_box(body, (x1 - 0.26, y_top, z_back + 0.09), (x1 - 0.10, y_top + 0.155, z_back + 0.22), "tea-tin", bevel=0.007, rot_y_deg=-8.0)
        add_box(body, (x1 - 0.27, y_top + 0.148, z_back + 0.085), (x1 - 0.09, y_top + 0.170, z_back + 0.225), "brass", rot_y_deg=-8.0)

    # --- 7. Entrance door (`hit_door` with `leaf_door` and `spawn_door`) ---

    def entrance_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.52, -3.50
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01

        # Scuffed dark door frame architrave (stays fixed when leaf_door opens)
        add_bevel_box(door, (x0 - 0.11, 0.0, z - 0.02), (x0 + 0.02, 2.34, z + 0.10), "door-frame", bevel=0.007)
        add_bevel_box(door, (x1 - 0.02, 0.0, z - 0.02), (x1 + 0.11, 2.34, z + 0.10), "door-frame", bevel=0.007)
        add_bevel_box(door, (x0 - 0.14, 2.24, z - 0.02), (x1 + 0.14, 2.40, z + 0.12), "door-frame", bevel=0.009)

        # Solid painted bedsit door leaf (`door-paint` defines the leaf box split into `leaf_door`)
        lx0, lx1 = x0 + 0.02, x1 - 0.02
        ly1 = 2.24
        z_leaf = z + 0.045
        add_box(door, (lx0, 0.015, z - 0.005), (lx1, ly1, z_leaf), "door-paint")

        # Four cheap Victorian recessed panels on the door leaf (within proud=0.14 so they swing with leaf)
        for py0, py1 in ((1.22, 2.08), (0.20, 1.02)):
            for px0, px1 in ((lx0 + 0.10, mx - 0.05), (mx + 0.05, lx1 - 0.10)):
                add_box(door, (px0 - 0.02, py0 - 0.02, z_leaf - 0.004), (px1 + 0.02, py1 + 0.02, z_leaf + 0.014), "door-trim")
                add_box(door, (px0, py0, z_leaf + 0.010), (px1, py1, z_leaf + 0.022), "door-panel")

        # Scuffed brass kickplate, nightlatch & tarnished brass doorknob (right side; hinge on left)
        add_box(door, (lx0 + 0.04, 0.02, z_leaf), (lx1 - 0.04, 0.12, z_leaf + 0.012), "brass")
        hx, hy = lx1 - 0.11, 1.04
        add_box(door, (hx - 0.024, hy - 0.068, z_leaf), (hx + 0.024, hy + 0.068, z_leaf + 0.012), "brass")
        add_tube(door, [(hx, hy, z_leaf + 0.012), (hx, hy, z_leaf + 0.052)], 0.012, "brass", sides=8)
        add_lathe(door, hx, z_leaf + 0.062, [(hy - 0.026, 0.016), (hy, 0.028), (hy + 0.026, 0.016)], "brass", sides=10)
        # Yale nightlatch above doorknob
        add_box(door, (hx - 0.042, hy + 0.16, z_leaf), (hx + 0.042, hy + 0.22, z_leaf + 0.032), "iron")
        add_lathe(door, hx, z_leaf + 0.038, [(hy + 0.175, 0.016), (hy + 0.205, 0.016)], "brass", sides=8)
        # Peephole & small brass flat number "4B" on upper center stile
        add_lathe(door, mx, z_leaf + 0.016, [(1.62, 0.016), (1.65, 0.016)], "brass", sides=8)
        sign_num = self.room.sign("door-num", "4B", "brass", 0.11, (mx, 1.88, z_leaf + 0.026), spacing=1.08)

        door_obj = door.finish("door")
        self.room.hotspot("door", door_obj, sign_num, strict=False)
        self.room.leaf(door_obj, ["door-paint"], top=ly1, carry=(sign_num,))

    # --- 8. Narrow single bed with thin mattress & patchwork blanket (`hit_bed`, `seat_bed`) ---

    def narrow_bed(self) -> None:
        wall = self.wall
        bd = self.room.body()
        x0, x1 = -3.22, -1.24  # 1.98 m long narrow single bed against the left-center back wall
        z_back = wall + 0.09
        z_front = z_back + 0.88  # 0.88 m wide narrow single mattress
        mx = 0.5 * (x0 + x1)
        frame_y = 0.28
        seat_y = 0.44  # thin 16 cm mattress top!

        # Cheap wrought-iron tubular headboard (left, tall) & footboard (right, lower)
        for bx, top_y in ((x0, 1.06), (x1, 0.72)):
            for bz in (z_back + 0.03, z_front - 0.03):
                add_tube(bd, [(bx, 0.0, bz), (bx, top_y, bz)], 0.022, "iron", sides=8)
                # Little tarnished brass ball finials on the corner posts
                add_lathe(bd, bx, bz, [(top_y - 0.01, 0.022), (top_y + 0.025, 0.036), (top_y + 0.055, 0.016)], "brass", sides=10)
            # Horizontal top & mid crossbars + vertical iron spindles
            add_tube(bd, [(bx, top_y - 0.04, z_back + 0.03), (bx, top_y - 0.04, z_front - 0.03)], 0.018, "iron", sides=8)
            add_tube(bd, [(bx, frame_y, z_back + 0.03), (bx, frame_y, z_front - 0.03)], 0.018, "iron", sides=8)
            for k in range(1, 4):
                sz = z_back + 0.03 + k * (z_front - z_back - 0.06) / 4.0
                add_tube(bd, [(bx, frame_y, sz), (bx, top_y - 0.04, sz)], 0.011, "iron-mid", sides=6)

        # Iron side rails & sagging wire-mesh base frame
        add_box(bd, (x0, frame_y - 0.04, z_front - 0.05), (x1, frame_y + 0.02, z_front), "iron")
        add_box(bd, (x0, frame_y - 0.04, z_back), (x1, frame_y + 0.02, z_back + 0.05), "iron")
        add_box(bd, (x0 + 0.03, frame_y - 0.02, z_back + 0.04), (x1 - 0.03, frame_y + 0.02, z_front - 0.04), "iron-mid")

        # Thin worn single mattress + creased cream bedsheet lip
        add_bevel_box(bd, (x0 + 0.04, frame_y + 0.01, z_back + 0.04), (x1 - 0.04, seat_y, z_front - 0.04), "mattress", bevel=0.022, segs=2, smooth=True)
        add_bevel_box(bd, (x0 + 0.05, seat_y - 0.035, z_back + 0.03), (x0 + 0.72, seat_y + 0.014, z_front - 0.02), "sheet", bevel=0.012, segs=1)

        # Lumpy pillow propped at the left headboard
        add_bevel_box(
            bd,
            (x0 + 0.08, seat_y + 0.005, z_back + 0.14),
            (x0 + 0.48, seat_y + 0.165, z_front - 0.14),
            "pillow",
            bevel=0.040,
            segs=2,
            smooth=True,
            rot_z_deg=-10.0,
            pivot=(x0 + 0.28, seat_y + 0.08, 0.5 * (z_back + z_front)),
        )
        add_box(
            bd,
            (x0 + 0.11, seat_y + 0.145, z_back + 0.30),
            (x0 + 0.43, seat_y + 0.168, z_back + 0.38),
            "pillow-stripe",
            rot_z_deg=-10.0,
            pivot=(x0 + 0.28, seat_y + 0.08, 0.5 * (z_back + z_front)),
        )

        # PATCHWORK BLANKET draped over the lower 2/3 of the bed and hanging over the front edge!
        px0, px1 = x0 + 0.54, x1 - 0.03
        cols = 5
        rows_top = 3
        pw = (px1 - px0) / cols
        pd = (z_front - z_back - 0.04) / rows_top
        palette_grid = [
            ["patch-red", "patch-ochre", "patch-teal", "patch-violet", "patch-blue"],
            ["patch-blue", "patch-cream", "patch-red", "patch-ochre", "patch-teal"],
            ["patch-teal", "patch-violet", "patch-ochre", "patch-blue", "patch-red"],
        ]
        # Top quilted squares across the mattress
        for r in range(rows_top):
            for c in range(cols):
                cx0 = px0 + c * pw
                cx1 = cx0 + pw
                cz0 = z_back + 0.02 + r * pd
                cz1 = cz0 + pd
                lumpy = 0.012 * math.sin(c * 1.4 + r * 0.9)
                add_bevel_box(
                    bd,
                    (cx0 + 0.005, seat_y - 0.005, cz0 + 0.005),
                    (cx1 - 0.005, seat_y + 0.042 + lumpy, cz1 - 0.005),
                    palette_grid[r][c],
                    bevel=0.010,
                    segs=1,
                    smooth=False,
                )
        # Front overhanging patchwork skirt draped down the front edge of the bed!
        front_row_colors = ["patch-ochre", "patch-red", "patch-cream", "patch-teal", "patch-violet"]
        for c in range(cols):
            cx0 = px0 + c * pw
            cx1 = cx0 + pw
            drop_y = 0.22 + 0.03 * ((c + 1) % 2)
            add_bevel_box(
                bd,
                (cx0 + 0.005, drop_y, z_front - 0.045),
                (cx1 - 0.005, seat_y + 0.032, z_front + 0.018),
                front_row_colors[c],
                bevel=0.009,
                segs=1,
            )
            # Dark quilting stitch seam between overhanging patches
            if c > 0:
                add_box(bd, (cx0 - 0.005, drop_y + 0.01, z_front + 0.012), (cx0 + 0.005, seat_y + 0.030, z_front + 0.022), "patch-stitch")

        # Turned-back top sheet cuff along the left edge of the patchwork blanket
        add_bevel_box(bd, (px0 - 0.09, seat_y - 0.002, z_back + 0.03), (px0 + 0.04, seat_y + 0.050, z_front + 0.012), "sheet", bevel=0.012, segs=1)

        # Worn cardboard box tucked under the bed (classic bedsit storage!)
        add_bevel_box(bd, (mx - 0.34, 0.0, z_back + 0.24), (mx + 0.22, 0.21, z_front - 0.14), "cardboard", bevel=0.008, rot_y_deg=6.0)

        # `seat_bed` empty (kind: "bench") at the front-centre edge of the mattress, facing +Z
        self.room.seat("bed", (mx, seat_y + 0.01, z_front + 0.01), facing=0.0, kind="bench")
        self.room.hotspot("bed", bd.finish("bed"), strict=False)

    # --- 9. Hand-drawn "LITERAL VILLAGE" postcard pinned on the wall (`hit_postcard`) ---

    def literal_village_postcard(self) -> None:
        wall = self.wall
        pc = self.room.body()
        # Prominent eye-level postcard above the right half of the bed, well clear of flyers & window
        cx, cy = -1.48, 1.92
        w, h = 0.56, 0.38
        hw, hh = w * 0.5, h * 0.5
        z = wall + 0.014
        tilt = 3.2
        piv = (cx, cy, z)

        # Cream postcard cardstock with crisp border
        add_bevel_box(pc, (cx - hw, cy - hh, z), (cx + hw, cy + hh, z + 0.016), "paper-cream", bevel=0.004, rot_z_deg=tilt, pivot=piv)
        # Hand-drawn sky backdrop inside the cream border
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.015), (cx + hw - 0.032, cy + hh - 0.032, z + 0.021), "pc-sky", rot_z_deg=tilt, pivot=piv)
        # Hand-drawn little sun in top-left of postcard sky
        add_box(pc, (cx - hw + 0.065, cy + hh - 0.125, z + 0.020), (cx - hw + 0.125, cy + hh - 0.065, z + 0.026), "pc-sun", rot_z_deg=tilt + 12.0, pivot=piv)
        # Layered rolling green countryside hills of Literal Village
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.020), (cx + hw - 0.032, cy - 0.01, z + 0.025), "pc-hill", rot_z_deg=tilt, pivot=piv)
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.024), (cx + 0.06, cy - 0.045, z + 0.029), "pc-hill-dark", rot_z_deg=tilt + 5.0, pivot=piv)
        # Little hand-drawn countryside tree beside the cottage
        tr_x, tr_y = cx - 0.08, cy - 0.02
        add_box(pc, (tr_x - 0.012, tr_y - 0.01, z + 0.025), (tr_x + 0.012, tr_y + 0.045, z + 0.031), "wardrobe", rot_z_deg=tilt, pivot=piv)
        add_poly_slab(
            pc,
            [(tr_x - 0.042, tr_y + 0.038), (tr_x, tr_y + 0.115), (tr_x + 0.042, tr_y + 0.038)],
            z + 0.026,
            z + 0.033,
            "pc-hill-dark",
            rot_z_deg=tilt,
            pivot=piv,
        )
        # Tiny hand-drawn cottage in the right valley (cream walls, pitched triangular red roof, chimney & door)
        cot_x, cot_y = cx + 0.085, cy - 0.035
        add_box(pc, (cot_x - 0.055, cot_y, z + 0.025), (cot_x + 0.055, cot_y + 0.068, z + 0.032), "pc-cottage", rot_z_deg=tilt, pivot=piv)
        add_poly_slab(
            pc,
            [(cot_x - 0.078, cot_y + 0.066), (cot_x, cot_y + 0.132), (cot_x + 0.078, cot_y + 0.066)],
            z + 0.026,
            z + 0.035,
            "pc-roof",
            rot_z_deg=tilt,
            pivot=piv,
        )
        add_box(pc, (cot_x + 0.030, cot_y + 0.095, z + 0.025), (cot_x + 0.052, cot_y + 0.140, z + 0.032), "ink", rot_z_deg=tilt, pivot=piv)
        add_box(pc, (cot_x - 0.014, cot_y, z + 0.031), (cot_x + 0.014, cot_y + 0.038, z + 0.036), "ink", rot_z_deg=tilt, pivot=piv)
        # Cream caption banner strip across the bottom of the postcard
        add_box(pc, (cx - hw + 0.032, cy - hh + 0.032, z + 0.029), (cx + hw - 0.032, cy - hh + 0.105, z + 0.035), "paper-cream", rot_z_deg=tilt, pivot=piv)
        # Red pushpin at top-center + corner masking tape
        add_lathe(pc, cx, z + 0.030, [(cy + hh - 0.022, 0.018), (cy + hh + 0.008, 0.018)], "poster-red", sides=8)
        add_box(pc, (cx + hw - 0.055, cy + hh - 0.035, z + 0.018), (cx + hw + 0.025, cy + hh + 0.015, z + 0.025), "tape", rot_z_deg=-36.0)

        # Bebas Neue lettering on the postcard banner: "LITERAL VILLAGE"
        pc_sign = self.room.sign(
            "postcard-title",
            "LITERAL VILLAGE",
            "ink",
            0.054,
            (cx + 0.004, cy - hh + 0.068, z + 0.039),
            turn=(0.0, 0.0, tilt),
            spacing=1.08,
        )
        self.room.hotspot("postcard", pc.finish("postcard"), pc_sign, strict=False)

    # --- 10. Small neon-lit window with "KEBABS" sign, dusk rooftops & milk bottle (`hit_window`) ---

    def neon_window(self) -> None:
        wall = self.wall
        win = self.room.body()
        x0, x1 = self.win_x0, self.win_x1
        y0, y1 = self.win_y0, self.win_y1
        mx = 0.5 * (x0 + x1)
        z_back = wall - 0.28

        # Dusk sky gradient bands recessed behind the window
        add_box(win, (x0 - 0.04, y0 - 0.04, z_back - 0.18), (x1 + 0.04, y1 + 0.04, z_back - 0.14), "dusk-sky")
        add_box(win, (x0 - 0.04, y0 - 0.04, z_back - 0.14), (x1 + 0.04, y0 + 1.15, z_back - 0.11), "haze")
        add_box(win, (x0 - 0.04, y0 - 0.04, z_back - 0.11), (x1 + 0.04, y0 + 0.72, z_back - 0.08), "horizon")

        # Layered dusk rooftops of Gutter Lane (pitched roofs, chimney stacks, aerials & warm attic windows)
        # Far silhouette roofs (depth-2)
        add_box(win, (x0 - 0.02, y0, z_back - 0.08), (x0 + 0.48, y0 + 1.04, z_back - 0.05), "rooftop-far")
        add_box(win, (x0 + 0.44, y0, z_back - 0.08), (x1 + 0.02, y0 + 1.16, z_back - 0.05), "rooftop-far")
        # Mid pitched rooftop row (depth-1)
        add_box(win, (x0 - 0.02, y0, z_back - 0.05), (x0 + 0.56, y0 + 0.74, z_back - 0.02), "rooftop-mid")
        add_box(win, (x0 + 0.52, y0, z_back - 0.05), (x1 + 0.02, y0 + 0.86, z_back - 0.02), "rooftop-mid")
        add_poly_slab(
            win,
            [(x0 + 0.02, y0 + 0.72), (x0 + 0.30, y0 + 1.00), (x0 + 0.58, y0 + 0.72)],
            z_back - 0.05,
            z_back - 0.02,
            "rooftop-mid",
        )
        add_poly_slab(
            win,
            [(x0 + 0.54, y0 + 0.84), (x0 + 0.92, y0 + 1.16), (x1 + 0.02, y0 + 0.84)],
            z_back - 0.05,
            z_back - 0.02,
            "rooftop-mid",
        )
        # Near dark eaves, crooked chimney stack & TV aerial (depth-0)
        add_box(win, (x0 + 0.76, y0 + 0.88, z_back - 0.02), (x0 + 0.92, y0 + 1.28, z_back + 0.01), "rooftop-near")
        for pot_x in (x0 + 0.79, x0 + 0.86):
            add_lathe(win, pot_x, z_back - 0.005, [(y0 + 1.28, 0.022), (y0 + 1.36, 0.018)], "rooftop-near", sides=7)
        add_tube(win, [(x0 + 0.28, y0 + 0.98, z_back - 0.01), (x0 + 0.28, y0 + 1.28, z_back - 0.01)], 0.006, "rooftop-near", sides=5)
        add_tube(win, [(x0 + 0.18, y0 + 1.22, z_back - 0.01), (x0 + 0.38, y0 + 1.26, z_back - 0.01)], 0.005, "rooftop-near", sides=5)
        # Distant warm lit attic windows across Gutter Lane
        for lx, ly in ((x0 + 0.14, y0 + 0.44), (x0 + 0.32, y0 + 0.44), (x0 + 0.82, y0 + 0.62), (x0 + 1.04, y0 + 0.62), (x0 + 0.94, y0 + 0.32)):
            add_box(win, (lx, ly, z_back - 0.015), (lx + 0.09, ly + 0.13, z_back + 0.005), "window-glow")

        # PINK NEON "KEBABS" SIGN mounted on rusted iron brackets outside the window!
        nx0, nx1 = x0 + 0.14, x1 - 0.18
        ny0, ny1 = y0 + 0.26, y0 + 0.64
        nz = z_back + 0.035
        add_tube(win, [(x0 - 0.04, ny0 + 0.07, nz - 0.02), (nx0 + 0.04, ny0 + 0.07, nz - 0.02)], 0.012, "iron", sides=6)
        add_tube(win, [(x0 - 0.04, ny1 - 0.07, nz - 0.02), (nx0 + 0.04, ny1 - 0.07, nz - 0.02)], 0.012, "iron", sides=6)
        add_bevel_box(win, (nx0, ny0, nz - 0.025), (nx1, ny1, nz + 0.006), "neon-box", bevel=0.008)
        # Glowing pink neon tube border framing the sign (`neon` is self-lit in GLOW_MATERIALS!)
        add_tube(win, [(nx0 + 0.03, ny1 - 0.03, nz + 0.014), (nx1 - 0.03, ny1 - 0.03, nz + 0.014)], 0.012, "neon", sides=8)
        add_tube(win, [(nx0 + 0.03, ny0 + 0.03, nz + 0.014), (nx1 - 0.03, ny0 + 0.03, nz + 0.014)], 0.012, "neon", sides=8)
        add_tube(win, [(nx0 + 0.03, ny0 + 0.03, nz + 0.014), (nx0 + 0.03, ny1 - 0.03, nz + 0.014)], 0.012, "neon", sides=8)
        add_tube(win, [(nx1 - 0.03, ny0 + 0.03, nz + 0.014), (nx1 - 0.03, ny1 - 0.03, nz + 0.014)], 0.012, "neon", sides=8)

        # Bebas Neue glowing pink neon lettering: "KEBABS"
        neon_sign = self.room.sign(
            "kebab-neon",
            "KEBABS",
            "neon",
            0.22,
            (0.5 * (nx0 + nx1), 0.5 * (ny0 + ny1), nz + 0.022),
            spacing=1.14,
        )

        # Window deep reveal casing, sash bars & scuffed timber sill
        add_box(win, (x0 - 0.09, y0 - 0.04, wall - 0.02), (x0 + 0.03, y1 + 0.09, wall + 0.08), "door-frame")
        add_box(win, (x1 - 0.03, y0 - 0.04, wall - 0.02), (x1 + 0.09, y1 + 0.09, wall + 0.08), "door-frame")
        add_box(win, (x0 - 0.11, y1 - 0.02, wall - 0.02), (x1 + 0.11, y1 + 0.10, wall + 0.10), "door-frame")
        add_bevel_box(win, (x0 - 0.13, y0 - 0.06, wall - 0.14), (x1 + 0.13, y0 + 0.03, wall + 0.19), "sill", bevel=0.008)
        # Inner sash meeting rail & thin vertical glazing bar (kept above the KEBABS sign)
        add_box(win, (x0, y0 + 0.86, wall - 0.12), (x1, y0 + 0.92, wall - 0.06), "door-frame")
        add_box(win, (mx - 0.020, y0 + 0.88, wall - 0.11), (mx + 0.020, y1, wall - 0.07), "door-frame")

        # Pink neon light wash reflecting onto the inner reveal & timber sill!
        add_box(win, (x0 + 0.03, y0 + 0.03, wall - 0.18), (x0 + 0.045, y0 + 0.96, wall + 0.04), "neon-wash")
        add_box(win, (x1 - 0.045, y0 + 0.03, wall - 0.18), (x1 - 0.03, y0 + 0.96, wall + 0.04), "neon-wash")
        add_box(win, (x0 + 0.02, y0 + 0.029, wall - 0.06), (x1 - 0.02, y0 + 0.036, wall + 0.15), "neon-wash")

        # Cheap thin crooked wine-rose curtain pulled to the left side on a sagging rod
        add_tube(win, [(x0 - 0.24, y1 + 0.14, wall + 0.12), (x1 + 0.24, y1 + 0.10, wall + 0.12)], 0.012, "iron", sides=7)
        for fold_i, (fx, fw, fcol) in enumerate(((-0.08, 0.14, "curtain"), (0.04, 0.13, "curtain-fold"), (0.15, 0.12, "curtain"))):
            add_bevel_box(
                win,
                (x0 - 0.10 + fx, y0 - 0.16 + fold_i * 0.03, wall + 0.08),
                (x0 - 0.10 + fx + fw, y1 + 0.12, wall + 0.16),
                fcol,
                bevel=0.012,
                rot_z_deg=2.0 - fold_i * 1.2,
            )

        # PINT MILK BOTTLE ON THE SILL (Paws's signature cat detail, right on the right side of the sill!)
        mbx, mbz = x1 - 0.22, wall + 0.09
        mby = y0 + 0.032
        add_lathe(
            win,
            mbx,
            mbz,
            [
                (mby, 0.044),
                (mby + 0.135, 0.045),
                (mby + 0.175, 0.030),
            ],
            "milk",
            sides=12,
            smooth=True,
        )
        add_lathe(
            win,
            mbx,
            mbz,
            [
                (mby + 0.174, 0.031),
                (mby + 0.215, 0.022),
                (mby + 0.238, 0.023),
            ],
            "glass",
            sides=12,
            smooth=True,
        )
        add_lathe(
            win,
            mbx,
            mbz,
            [
                (mby + 0.232, 0.025),
                (mby + 0.252, 0.024),
                (mby + 0.256, 0.018),
            ],
            "foil-cap",
            sides=10,
            smooth=False,
        )

        self.room.hotspot("window", win.finish("window"), neon_sign, strict=False)

    # --- 11. Crooked wardrobe (`hit_wardrobe`) ---

    def crooked_wardrobe(self) -> None:
        wall = self.wall
        wd = self.room.body()
        x0, x1 = 1.12, 2.14
        mx = 0.5 * (x0 + x1)
        z_back = wall + 0.08
        z_front = z_back + 0.54
        h = 2.06
        # Deliberately crooked tilt (-2.4 deg) propped up by a folded paperback wedge under the right foot!
        tilt = -2.4
        piv = (mx, 0.0, 0.5 * (z_back + z_front))

        # Main cheap dark-veneer wardrobe carcass (split around recessed right cavity)
        add_bevel_box(wd, (x0, 0.04, z_back), (x1, h, z_front - 0.10), "wardrobe", bevel=0.010, rot_z_deg=tilt, pivot=piv)
        # Side cheeks extending forward to z_front (all the way to floor so no light leaks under cavity)
        add_box(wd, (x0, 0.0, z_front - 0.12), (x0 + 0.045, h - 0.02, z_front - 0.03), "wardrobe", rot_z_deg=tilt, pivot=piv)
        add_box(wd, (x1 - 0.045, 0.0, z_front - 0.12), (x1, h - 0.02, z_front - 0.03), "wardrobe", rot_z_deg=tilt, pivot=piv)
        # Folded red paperback wedge shoved under the right front corner to stop it wobbling
        add_box(wd, (x1 - 0.18, 0.0, z_front - 0.16), (x1 - 0.02, 0.048, z_front + 0.01), "poster-red", rot_y_deg=12.0)
        # Dark plinth base & stepped cornice top cap
        add_box(wd, (x0 - 0.01, 0.0, z_back), (x1 + 0.01, 0.11, z_front - 0.02), "wardrobe-dark", rot_z_deg=tilt, pivot=piv)
        add_bevel_box(wd, (x0 - 0.04, h - 0.04, z_back - 0.02), (x1 + 0.04, h + 0.06, z_front + 0.04), "wardrobe-dark", bevel=0.010, rot_z_deg=tilt, pivot=piv)

        # Dark shadowed interior cavity behind the ajar right door + spare blue hoodie tucked inside
        add_box(wd, (mx + 0.01, 0.08, z_front - 0.12), (x1 - 0.045, h - 0.04, z_front - 0.08), "ink", rot_z_deg=tilt, pivot=piv)
        add_bevel_box(wd, (mx + 0.09, 0.92, z_front - 0.11), (x1 - 0.11, 1.62, z_front - 0.04), "shirt-peek", bevel=0.016, rot_z_deg=tilt + 3.0, pivot=piv)

        # Left wardrobe door (closed flush) with recessed panel & tarnished brass knob
        add_bevel_box(wd, (x0 + 0.03, 0.12, z_front - 0.05), (mx - 0.015, h - 0.06, z_front + 0.01), "wardrobe-trim", bevel=0.007, rot_z_deg=tilt, pivot=piv)
        add_box(wd, (x0 + 0.09, 0.24, z_front + 0.004), (mx - 0.075, h - 0.18, z_front + 0.020), "wardrobe-dark", rot_z_deg=tilt, pivot=piv)
        add_lathe(wd, mx - 0.06, z_front + 0.034, [(1.10, 0.018), (1.13, 0.018)], "brass", sides=8)

        # Right wardrobe door (slightly AJAR — swung outward ~16° from its right hinge!)
        r_hinge = (x1 - 0.03, 1.06, z_front - 0.02)
        add_bevel_box(
            wd,
            (mx + 0.015, 0.12, z_front - 0.05),
            (x1 - 0.03, h - 0.06, z_front + 0.01),
            "wardrobe-trim",
            bevel=0.007,
            rot_y_deg=-16.0,
            rot_z_deg=tilt,
            pivot=r_hinge,
        )
        add_box(
            wd,
            (mx + 0.075, 0.24, z_front + 0.004),
            (x1 - 0.09, h - 0.18, z_front + 0.020),
            "wardrobe-dark",
            rot_y_deg=-16.0,
            rot_z_deg=tilt,
            pivot=r_hinge,
        )
        # Mismatched chrome knob on the ajar door
        add_box(
            wd,
            (mx + 0.05, 1.08, z_front + 0.01),
            (mx + 0.09, 1.12, z_front + 0.048),
            "chrome",
            rot_y_deg=-16.0,
            rot_z_deg=tilt,
            pivot=r_hinge,
        )

        # Battered suitcase & cardboard tape box stacked awkwardly on top of the crooked wardrobe!
        sy0 = h + 0.05
        add_bevel_box(wd, (x0 + 0.05, sy0, z_back + 0.06), (x0 + 0.62, sy0 + 0.21, z_front - 0.04), "suitcase", bevel=0.014, rot_y_deg=7.0, rot_z_deg=tilt, pivot=piv)
        for st_x in (x0 + 0.16, x0 + 0.50):
            add_box(wd, (st_x - 0.022, sy0 - 0.004, z_back + 0.05), (st_x + 0.022, sy0 + 0.216, z_front - 0.03), "suitcase-strap", rot_y_deg=7.0, rot_z_deg=tilt, pivot=piv)
        add_bevel_box(wd, (x0 + 0.64, sy0, z_back + 0.10), (x1 - 0.04, sy0 + 0.27, z_front - 0.06), "cardboard", bevel=0.008, rot_y_deg=-9.0, rot_z_deg=tilt, pivot=piv)

        self.room.hotspot("wardrobe", wd.finish("wardrobe"), strict=False)

    # --- 12. Dripping sink in the corner (`hit_sink`) ---

    def dripping_sink(self) -> None:
        """Chipped porcelain corner sink tucked against the back wall and right return wall, with
        tarnished taps, a visible hanging water droplet, exposed U-bend plumbing, leaky-pipe bucket
        and damp stained corner tiles."""
        wall = self.wall
        sk = self.room.body()
        x0, x1 = 3.52, RIGHT_CORNER - 0.04
        mx = 0.5 * (x0 + x1)
        z_back = wall + 0.04
        z_front = z_back + 0.58
        y_rim = 0.86

        # Stained tiled backsplash on both the back wall and the right return corner wall!
        tile_w, tile_h = 0.17, 0.17
        add_box(sk, (x0 - 0.06, 0.78, wall + 0.004), (RIGHT_CORNER - 0.01, 1.54, wall + 0.014), "tile-grout")
        for r in range(4):
            for c in range(6):
                tx0 = x0 - 0.04 + c * (tile_w + 0.012)
                ty0 = 0.80 + r * (tile_h + 0.012)
                if tx0 + tile_w > RIGHT_CORNER - 0.02:
                    continue
                # One missing/cracked tile reveals dark damp plaster!
                if r == 2 and c == 4:
                    continue
                col = "tile" if (r + c) % 2 == 0 else "tile-alt"
                tilt_t = -4.0 if (r == 3 and c == 3) else 0.0
                add_box(sk, (tx0, ty0, wall + 0.014), (tx0 + tile_w, ty0 + tile_h, wall + 0.026), col, rot_z_deg=tilt_t)
        # Matching corner tiles along the right return wall beside the sink
        add_box(sk, (RIGHT_CORNER - 0.016, 0.78, wall + 0.02), (RIGHT_CORNER - 0.004, 1.54, z_front + 0.06), "tile-grout")
        for r in range(4):
            for c in range(3):
                tz0 = wall + 0.05 + c * (tile_w + 0.012)
                ty0 = 0.80 + r * (tile_h + 0.012)
                col = "tile-alt" if (r + c) % 2 == 0 else "tile"
                add_box(sk, (RIGHT_CORNER - 0.026, ty0, tz0), (RIGHT_CORNER - 0.014, ty0 + tile_h, tz0 + tile_w), col)

        # Exposed wall-mounted cast-iron sink brackets supporting the basin (open underneath so plumbing shows!)
        for bx in (x0 + 0.14, x1 - 0.14):
            add_box(sk, (bx - 0.025, 0.62, wall + 0.01), (bx + 0.025, 0.74, z_front - 0.08), "iron")
            add_tube(sk, [(bx, 0.64, z_front - 0.12), (bx, 0.44, wall + 0.03)], 0.016, "iron", sides=6)

        # Chipped off-white porcelain sink basin (hollowed walls + recessed bowl floor + rust stain!)
        bowl_y0 = 0.66
        add_bevel_box(sk, (x0, bowl_y0, z_back), (x1, y_rim, z_back + 0.12), "porcelain", bevel=0.012)  # back ledge
        add_bevel_box(sk, (x0, bowl_y0, z_front - 0.08), (x1, y_rim, z_front), "porcelain", bevel=0.012)  # front rim
        add_bevel_box(sk, (x0, bowl_y0, z_back + 0.08), (x0 + 0.09, y_rim, z_front - 0.06), "porcelain", bevel=0.012)  # left rim
        add_bevel_box(sk, (x1 - 0.09, bowl_y0, z_back + 0.08), (x1, y_rim, z_front - 0.06), "porcelain", bevel=0.012)  # right rim
        add_box(sk, (x0 + 0.06, bowl_y0, z_back + 0.08), (x1 - 0.06, bowl_y0 + 0.06, z_front - 0.06), "porcelain")  # basin floor
        # Small enamel chip mark on front-left rim
        add_box(sk, (x0 + 0.14, y_rim - 0.025, z_front - 0.012), (x0 + 0.21, y_rim + 0.004, z_front + 0.005), "iron-mid")
        # Rust/water stain & chrome plughole inside the basin
        add_lathe(sk, mx, z_back + 0.30, [(bowl_y0 + 0.058, 0.095), (bowl_y0 + 0.063, 0.095)], "porcelain-stain", sides=12)
        add_lathe(sk, mx, z_back + 0.30, [(bowl_y0 + 0.062, 0.032), (bowl_y0 + 0.068, 0.032)], "iron", sides=10)
        # Small water puddle ripple ring in the basin where the drip lands!
        add_lathe(sk, mx, z_back + 0.30, [(bowl_y0 + 0.065, 0.064), (bowl_y0 + 0.070, 0.062)], "water-drop", sides=12)

        # Tarnished gooseneck chrome tap & twin hot/cold cross handles
        tx, tz = mx, z_back + 0.07
        add_tube(
            sk,
            [
                (tx, y_rim - 0.01, tz),
                (tx, y_rim + 0.24, tz + 0.01),
                (tx, y_rim + 0.30, tz + 0.11),
                (tx, y_rim + 0.25, tz + 0.22),
                (tx, y_rim + 0.18, tz + 0.23),
            ],
            [0.020, 0.017, 0.016, 0.016, 0.015],
            "chrome",
            sides=10,
        )
        for s_x, cap_col in ((-0.14, "poster-red"), (0.14, "water-drop")):
            add_lathe(sk, tx + s_x, tz, [(y_rim, 0.022), (y_rim + 0.065, 0.016)], "brass", sides=8)
            add_box(sk, (tx + s_x - 0.044, y_rim + 0.060, tz - 0.010), (tx + s_x + 0.044, y_rim + 0.076, tz + 0.010), "chrome")
            add_lathe(sk, tx + s_x, tz, [(y_rim + 0.074, 0.013), (y_rim + 0.084, 0.013)], cap_col, sides=8)

        # VISIBLE DRIPPING WATER DROPLET suspended beneath the tap spout!
        add_lathe(
            sk,
            tx,
            tz + 0.23,
            [(y_rim + 0.025, 0.007), (y_rim + 0.048, 0.025), (y_rim + 0.078, 0.020), (y_rim + 0.114, 0.005)],
            "water-drop",
            sides=10,
            smooth=True,
        )

        # Small pink bar of soap on the right corner of the sink ledge & crooked shaving mirror + tiny shelf above
        add_bevel_box(sk, (x1 - 0.22, y_rim, z_back + 0.03), (x1 - 0.11, y_rim + 0.032, z_back + 0.10), "soap", bevel=0.008, rot_y_deg=14.0)
        add_bevel_box(sk, (mx - 0.24, 1.62, wall + 0.012), (mx + 0.24, 2.18, wall + 0.042), "door-frame", bevel=0.006, rot_z_deg=-2.2)
        add_box(sk, (mx - 0.20, 1.66, wall + 0.038), (mx + 0.20, 2.14, wall + 0.048), "glass", rot_z_deg=-2.2)
        # Tiny shelf under mirror with toothbrush tumbler
        add_box(sk, (mx - 0.24, 1.54, wall + 0.01), (mx + 0.24, 1.57, wall + 0.12), "sill")
        add_lathe(sk, mx + 0.10, wall + 0.065, [(1.57, 0.028), (1.66, 0.032)], "poster-teal", sides=10)
        add_tube(sk, [(mx + 0.10, 1.62, wall + 0.065), (mx + 0.13, 1.74, wall + 0.07)], 0.006, "paper-cream", sides=5)

        # Exposed tarnished copper U-bend / S-trap drain pipe underneath the sink
        add_tube(
            sk,
            [
                (mx, bowl_y0 + 0.01, z_back + 0.30),
                (mx, 0.44, z_back + 0.30),
                (mx, 0.36, z_back + 0.24),
                (mx, 0.42, z_back + 0.16),
                (mx, 0.44, wall + 0.02),
            ],
            0.024,
            "pipe",
            sides=9,
        )
        # Supply riser pipes down to the floor
        for px in (mx - 0.14, mx + 0.14):
            add_tube(sk, [(px, 0.0, z_back + 0.07), (px, bowl_y0 + 0.02, z_back + 0.07)], 0.012, "pipe", sides=7)

        # Cheap bucket sitting underneath the leaky U-bend pipe!
        add_lathe(sk, mx + 0.02, z_back + 0.28, [(0.0, 0.11), (0.24, 0.145), (0.255, 0.150)], "bucket", sides=12, cap_top=False)
        add_lathe(sk, mx + 0.02, z_back + 0.28, [(0.08, 0.122), (0.086, 0.122)], "water-drop", sides=12)

        self.room.hotspot("sink", sk.finish("sink"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("paws-room", COLOURS, content=DEFAULT_CONTENT)
    bedsit = PawsRoom(room)
    bedsit.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
