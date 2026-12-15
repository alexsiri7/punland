"""Builds `scene/studio`: Pike Sound Studios (Studio A), the commercial recording studio
where Colonel Tom Pike records Paws's jingles and holds the Act 4 contract showdown.

Layout (in metres, one fixed 1280 x 640 view through `cam_main`, floor at y = 0):
- Left back wall: heavy soundproofed studio exit door (`hit_door`, `leaf_door`, `spawn_door`)
  with dark walnut acoustic architrave, vision slit window, brushed brass push-bar, kickplate,
  illuminated EXIT sign above, wall-mounted studio headphone & cable rack, intercom dimmer plate,
  and charcoal threshold mat.
- Left-center back wall: vintage two-cabinet studio playback speaker rig (`hit_amps`) beneath a
  framed cork & brass studio lyric board holding the "CO-OP JINGLE" lyric sheet (`hit_setlist`),
  crowned by framed acoustic foam panels and a framed gold record plaque.
- Center back wall: recessed 3D vocal booth visible through an angled double-glazed acoustic
  window framed in walnut with a glowing red `ON AIR` lightbox overhead. Inside the booth:
  vertical wood slat acoustic diffusers, charcoal foam panels, warm pendant lamp, large-diaphragm
  condenser mic in a shock-mount with round pop filter on a boom stand, draped studio headphones,
  music stand with lyric sheet, wooden stool, spare guitar on a stand, and internal red tally light.
- Center to right-center (behind z = -2.64): wide analog studio mixing console + right producer's
  outboard wing (`hit_keyboard`) with walnut end-cheeks, padded leather armrest bolster, 16 sloped
  fader channels, colour-coded EQ knobs, glowing amber VU meter bridge, twin near-field reference
  monitors, 19-inch outboard rack & compact MIDI controller, and last week's "Milk Is Mega" jingle
  sheet + studio coffee mug resting right on the producer's wing beside a rolling engineer's chair.
- Right-center & far-right wall: Colonel Tom Pike's wall of framed gold & platinum records,
  framed acoustic foam & slat panels, brass wall sconces, and corner bass trap.
- Back-right corner: mid-century tufted oxblood studio client sofa (`hit_sofa`, `seat_sofa` with
  `kind: "bench"`) with walnut plinth, brass-ferruled legs, quilted cushions, and throw pillow.
- Middle floor (x -2.5..2.5, z -2.6..-1.0): dark oiled walnut floorboards with a tailored
  petrol-teal and gold-bordered studio area rug and back-edge cable trunking, completely flat
  and clear for Paws and Colonel Tom Pike.
- Closed-set interior shell (`Room.shell` + dressed right return wall with studio credenza,
  reel-to-reel tapes, gold records & potted plant, dressed left wall, and dressed front wall
  with "PIKE SOUND STUDIOS" plaque) so `closeup-colonel.png` and `reverse.png` show zero void.

    blender -b --factory-startup --python art/blender/studio.py -- \\
        --out frontend/public/models/scenes/studio.glb \\
        [--previews docs/screenshots/blender/studio]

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
from lib.palette import material
from lib.scene import FRONT, UP, Room

# Indie-dusk commercial recording studio palette (docs/design/STYLE.md).
# Glow materials (`bulb`, `lamp-amber`, `window-glow`, `screen-glow`, `flame`, `neon`)
# match `GLOW_MATERIALS` in frontend/src/presentation/three3d/look.ts.
COLOURS = {
    # Dark oiled walnut floorboards & tailored petrol-teal studio rug
    "boards": "#3F3028",
    "boards-alt": "#362822",
    "board-seams": "#251B16",
    "doormat": "#3A3C46",
    "doormat-trim": "#C9A86A",
    "rug-base": "#2B484C",
    "rug-inner": "#33555A",
    "rug-border": "#C99A54",
    "rug-accent": "#5FA39A",
    "rug-dark": "#1F3438",
    "rug-fringe": "#CFC3AE",
    # Cool dusk studio walls, acoustic wainscoting & walnut millwork
    "wall": "#363E50",
    "wall-side": "#2E3546",
    "wall-stripe": "#3D465A",
    "wainscot": "#262B38",
    "wainscot-panel": "#2E3444",
    "wood-dark": "#2A1C1A",
    "wood-walnut": "#5A3B28",
    "wood-warm": "#744D34",
    "wood-light": "#8E6342",
    "skirting": "#241918",
    # Sculpted acoustic foam panels & corner bass traps
    "foam-base": "#23252E",
    "foam-cone": "#383B4C",
    "foam-alt": "#2F3242",
    "foam-light": "#484B5E",
    # Heavy soundproof studio door
    "door-frame": "#2A1C1A",
    "door-leaf": "#283844",
    "door-panel": "#202E38",
    "door-trim": "#364A58",
    "door-corridor": "#4E4348",
    # Metals, hardware & cables
    "iron": "#1C1D22",
    "iron-mid": "#34363F",
    "steel": "#7C7D8A",
    "chrome": "#B4B1BC",
    "brass": "#C9A86A",
    "gold": "#E3C58A",
    "gold-deep": "#B89048",
    "platinum": "#CFCAD4",
    "cord": "#18191E",
    "gaffer": "#8E8B98",
    # Vocal booth interior (warm sunlit walnut slats against deep dusk booth behind angled glass)
    "booth-back": "#2A3042",
    "booth-side": "#2E3548",
    "booth-floor": "#2E303B",
    "booth-wood": "#8A5E3E",
    "booth-wood-alt": "#724C30",
    "booth-ceiling": "#1E2230",
    # Mixing console & outboard gear
    "desk-body": "#24252E",
    "desk-panel": "#333544",
    "desk-strip": "#3E4152",
    "desk-bolster": "#1B1B22",
    "desk-wood": "#68422B",
    "fader-cream": "#E8E4DC",
    "fader-red": "#C8483B",
    "fader-teal": "#5FA39A",
    "knob-dark": "#2A2C36",
    "knob-gold": "#D9B26C",
    "speaker-cab": "#1D1E24",
    "speaker-cone": "#3F3D46",
    "monitor-cone": "#E2DDD2",  # classic white near-field reference cones
    # Playback speakers (`hit_amps`)
    "amp-cab": "#22232B",
    "amp-walnut": "#6B462E",
    "amp-grille": "#44424C",
    "amp-grille-warm": "#584E44",
    "amp-piping": "#D9CDB4",
    # Paper, jingle lyrics, corkboard & tape
    "cork": "#8A6344",
    "paper": "#D9CDB4",
    "paper-cream": "#ECE7DC",
    "sticky": "#E8C56E",
    "tape": "#C9B996",
    "ink": "#221A1B",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "poster-violet": "#8A7FA8",
    "poster-bg": "#21232D",
    # Mid-century tufted studio client sofa
    "sofa": "#6E3A36",
    "sofa-shade": "#562B28",
    "sofa-cushion": "#7D4540",
    "sofa-worn": "#884E48",
    "pillow-ochre": "#C99A54",
    "pillow-teal": "#4A847E",
    # Potted studio plant & tape reels
    "pot": "#C98A6C",
    "pot-rim": "#B07458",
    "soil": "#33251D",
    "leaf": "#3E5E44",
    "leaf-light": "#527858",
    "stem": "#2F4A36",
    "mug": "#5FA39A",
    "coffee": "#3A241A",
    # Self-lit glow materials (match look.ts GLOW_MATERIALS)
    "bulb": "#FFE3A0",
    "lamp-amber": "#E8B566",
    "window-glow": "#E8B566",
    "screen-glow": "#5FA39A",
    "flame": "#C8483B",
    "neon": "#F2545B",
}

# Left outer closed-set wall sits > MARGIN outside cam_main so its shadow falls off-screen.
WALL_LEFT = -8.6
# Visible right return wall enclosing the studio corner cleanly beside the sofa.
RIGHT_CORNER = 4.68
WALL_TOP = 4.65
SKIRTING_Y = 0.16
DADO_Y = 0.96
CORNICE_Y = 3.58


# ---------------------------------------------------------------------------
# BMesh geometry helpers (glTF axes: +X right, +Y up, +Z toward camera)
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


def _rot_pt(
    p: Point,
    pivot: Point,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
) -> Point:
    if abs(rot_x_deg) <= 1e-4 and abs(rot_y_deg) <= 1e-4 and abs(rot_z_deg) <= 1e-4:
        return p
    dx, dy, dz = p[0] - pivot[0], p[1] - pivot[1], p[2] - pivot[2]
    if abs(rot_x_deg) > 1e-4:
        rx = math.radians(rot_x_deg)
        c, s = math.cos(rx), math.sin(rx)
        dy, dz = dy * c - dz * s, dy * s + dz * c
    if abs(rot_z_deg) > 1e-4:
        rz = math.radians(rot_z_deg)
        c, s = math.cos(rz), math.sin(rz)
        dx, dy = dx * c - dy * s, dx * s + dy * c
    if abs(rot_y_deg) > 1e-4:
        ry = math.radians(rot_y_deg)
        c, s = math.cos(ry), math.sin(ry)
        dx, dz = dx * c + dz * s, -dx * s + dz * c
    return (pivot[0] + dx, pivot[1] + dy, pivot[2] + dz)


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
    pv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    bm = body.bm
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(_rot_pt(p, pv, rot_x_deg, rot_y_deg, rot_z_deg))) for p in pts]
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
    pv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    bm = body.bm
    existing = set(bm.faces)
    pts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    vs = [bm.verts.new(blender(_rot_pt(p, pv, rot_x_deg, rot_y_deg, rot_z_deg))) for p in pts]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    orig = [bm.faces.new([vs[i] for i in q]) for q in quads]
    slot = _slot(body, part)
    for f in orig:
        f.material_index = slot
    bmesh.ops.recalc_face_normals(bm, faces=orig)
    if bevel > 1e-6:
        max_b = 0.45 * min(x1 - x0, y1 - y0, z1 - z0)
        off = min(bevel, max_b)
        edges = list({e for f in orig for e in f.edges})
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=off,
            offset_type="OFFSET",
            segments=segs,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    all_faces = [f for f in bm.faces if f not in existing and f.is_valid]
    _paint(body, all_faces, part, smooth=smooth, recalc=True)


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
    smooth: bool = True,
    rot_y_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    """Revolves `(offset_along_axis, radius)` pairs around `axis` ('x', 'y', or 'z')."""
    bm = body.bm
    pv = pivot if pivot is not None else (cx, cy, cz)
    rings: list[list[bmesh.types.BMVert]] = []
    for pos, rad in profile:
        r = max(1e-4, rad)
        ring: list[bmesh.types.BMVert] = []
        for k in range(sides):
            t = 2.0 * math.pi * k / sides
            c, s = r * math.cos(t), r * math.sin(t)
            if axis == "y":
                p = (cx + c, cy + pos, cz + s)
            elif axis == "z":
                p = (cx + c, cy + s, cz + pos)
            else:
                p = (cx + pos, cy + c, cz + s)
            if abs(rot_y_deg) > 1e-4:
                p = _rot_pt(p, pv, rot_y_deg=rot_y_deg)
            ring.append(bm.verts.new(blender(p)))
        rings.append(ring)

    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth, recalc=True)


def add_disc(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    radius: float,
    thick: float,
    part: str,
    *,
    normal_axis: str = "+z",
    sides: int = 16,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
) -> None:
    """Flat cylinder disc extruded along `normal_axis` ('+z', '-z', '-x', or '+x')."""
    bm = body.bm
    pv = pivot if pivot is not None else (cx, cy, cz)
    back: list[bmesh.types.BMVert] = []
    front: list[bmesh.types.BMVert] = []
    for k in range(sides):
        t = 2.0 * math.pi * k / sides
        u, v = radius * math.cos(t), radius * math.sin(t)
        for w, target in ((0.0, back), (thick, front)):
            if normal_axis == "+z":
                p = (cx + u, cy + v, cz + w)
            elif normal_axis == "-z":
                p = (cx - u, cy + v, cz - w)
            elif normal_axis == "-x":
                p = (cx - w, cy + v, cz + u)
            else:
                p = (cx + w, cy + v, cz - u)
            if abs(rot_z_deg) > 1e-4 and normal_axis in ("+z", "-z"):
                p = _rot_pt(p, pv, rot_z_deg=rot_z_deg)
            target.append(bm.verts.new(blender(p)))
    faces: list[bmesh.types.BMFace] = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((back[k], back[j], front[j], front[k])))
    faces.append(bm.faces.new(list(reversed(back))))
    faces.append(bm.faces.new(front))
    _paint(body, faces, part, smooth=False, recalc=True)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: float | Sequence[float],
    part: str,
    *,
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = True,
    up_hint: Point = (0.0, 1.0, 0.0),
) -> None:
    """Sweeps a round tube along 3D polyline `spine` (in glTF axes)."""
    pts = [Vector(p) for p in spine]
    n = len(pts)
    if n < 2:
        return
    r_list = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    hint = Vector(up_hint).normalized()
    bm = body.bm
    rings: list[list[bmesh.types.BMVert]] = []
    prev_u: Vector | None = None

    for i, p in enumerate(pts):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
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
        ring = [
            bm.verts.new(
                blender(
                    tuple(
                        p
                        + (u * math.cos(2.0 * math.pi * k / sides) + v * math.sin(2.0 * math.pi * k / sides)) * r
                    )
                )
            )
            for k in range(sides)
        ]
        rings.append(ring)

    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(rings, rings[1:], strict=False):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    _paint(body, faces, part, smooth=smooth, recalc=True)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    segs: int = 10,
    rings: int = 5,
    smooth: bool = True,
) -> None:
    cx, cy, cz = center
    rx, ry, rz = radii
    bm = body.bm
    v_rings: list[list[bmesh.types.BMVert]] = []
    for ir in range(1, rings):
        phi = -math.pi * 0.5 + math.pi * ir / rings
        cp, sp = math.cos(phi), math.sin(phi)
        v_rings.append(
            [
                bm.verts.new(
                    blender((cx + rx * cp * math.cos(a), cy + ry * sp, cz + rz * cp * math.sin(a)))
                )
                for a in (2.0 * math.pi * k / segs for k in range(segs))
            ]
        )
    p_bot = bm.verts.new(blender((cx, cy - ry, cz)))
    p_top = bm.verts.new(blender((cx, cy + ry, cz)))
    faces: list[bmesh.types.BMFace] = []
    for r0, r1 in zip(v_rings, v_rings[1:], strict=False):
        for k in range(segs):
            j = (k + 1) % segs
            faces.append(bm.faces.new((r0[k], r0[j], r1[j], r1[k])))
    for k in range(segs):
        j = (k + 1) % segs
        faces.append(bm.faces.new((p_bot, v_rings[0][j], v_rings[0][k])))
        faces.append(bm.faces.new((v_rings[-1][k], v_rings[-1][j], p_top)))
    _paint(body, faces, part, smooth=smooth, recalc=True)


def add_eggbox_tile(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    w: float,
    h: float,
    part_base: str,
    part_cone: str,
    *,
    normal_axis: str = "+z",
    cols: int = 3,
    rows: int = 3,
    depth: float = 0.036,
    frame_part: str | None = "wood-walnut",
) -> None:
    """Framed studio acoustic egg-box foam panel: optional bevelled timber surround + backing
    slab + a `cols x rows` array of sculpted truncated acoustic pyramids."""
    bm = body.bm
    hw, hh = w * 0.5, h * 0.5
    base_t = 0.016
    pad = 0.028 if frame_part else 0.012

    def to_world(u: float, v: float, d: float) -> Point:
        if normal_axis == "+z":
            return (cx + u, cy + v, cz + d)
        if normal_axis == "-z":
            return (cx - u, cy + v, cz - d)
        if normal_axis == "-x":
            return (cx - d, cy + v, cz + u)
        return (cx + d, cy + v, cz - u)

    def add_frustum(
        u0: float, v0: float, u1: float, v1: float, d0: float, d1: float,
        tu0: float, tv0: float, tu1: float, tv1: float, part: str,
    ) -> None:
        pts = [
            to_world(u0, v0, d0), to_world(u1, v0, d0), to_world(u1, v1, d0), to_world(u0, v1, d0),
            to_world(tu0, tv0, d1), to_world(tu1, tv0, d1), to_world(tu1, tv1, d1), to_world(tu0, tv1, d1),
        ]
        vs = [bm.verts.new(blender(p)) for p in pts]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        faces = [bm.faces.new([vs[i] for i in q]) for q in quads]
        _paint(body, faces, part, smooth=False, recalc=True)

    # Outer walnut acoustic panel frame (4 bevelled frame strips standing slightly proud)
    if frame_part:
        ft = 0.024
        fd = base_t + depth * 0.55
        add_frustum(-hw, hh - ft, hw, hh, 0.0, fd, -hw + 0.004, hh - ft + 0.003, hw - 0.004, hh - 0.004, frame_part)
        add_frustum(-hw, -hh, hw, -hh + ft, 0.0, fd, -hw + 0.004, -hh + 0.004, hw - 0.004, -hh + ft - 0.003, frame_part)
        add_frustum(-hw, -hh + ft, -hw + ft, hh - ft, 0.0, fd, -hw + 0.004, -hh + ft, -hw + ft - 0.003, hh - ft, frame_part)
        add_frustum(hw - ft, -hh + ft, hw, hh - ft, 0.0, fd, hw - ft + 0.003, -hh + ft, hw - 0.004, hh - ft, frame_part)

    # Backing foam pad
    add_frustum(-hw + pad * 0.7, -hh + pad * 0.7, hw - pad * 0.7, hh - pad * 0.7, 0.0, base_t,
                -hw + pad * 0.7, -hh + pad * 0.7, hw - pad * 0.7, hh - pad * 0.7, part_base)

    cell_w = (w - 2.0 * pad) / cols
    cell_h = (h - 2.0 * pad) / rows
    inset_w, inset_h = cell_w * 0.08, cell_h * 0.08
    top_hw, top_hh = cell_w * 0.16, cell_h * 0.16
    for r in range(rows):
        for c in range(cols):
            u0 = -hw + pad + c * cell_w + inset_w
            u1 = -hw + pad + (c + 1) * cell_w - inset_w
            v0 = -hh + pad + r * cell_h + inset_h
            v1 = -hh + pad + (r + 1) * cell_h - inset_h
            um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
            add_frustum(
                u0, v0, u1, v1, base_t, base_t + depth,
                um - top_hw, vm - top_hh, um + top_hw, vm + top_hh,
                part_cone,
            )


def add_gold_record(
    body: Body,
    cx: float,
    cy: float,
    cz: float,
    w: float,
    h: float,
    label_part: str,
    *,
    normal_axis: str = "+z",
    disc_part: str = "gold",
    disc_ring: str = "gold-deep",
    frame_part: str = "gold",
    tilt_deg: float = 0.0,
) -> None:
    """Framed gold or platinum record award plaque with stepped frame, dark velvet mat,
    grooved metallic vinyl disc, coloured center label, and engraved brass title plate."""
    hw, hh = w * 0.5, h * 0.5
    piv = (cx, cy, cz + 0.02 if normal_axis == "+z" else cz - 0.02)

    def wall_box(u0: float, v0: float, u1: float, v1: float, d0: float, d1: float, part: str, bev: float = 0.0) -> None:
        if normal_axis == "+z":
            lo, hi = (cx + u0, cy + v0, cz + d0), (cx + u1, cy + v1, cz + d1)
            rz = tilt_deg
        elif normal_axis == "-z":
            lo, hi = (cx - u1, cy + v0, cz - d1), (cx - u0, cy + v1, cz - d0)
            rz = -tilt_deg
        elif normal_axis == "-x":
            lo, hi = (cx - d1, cy + v0, cz + u0), (cx - d0, cy + v1, cz + u1)
            rz = 0.0
        else:
            lo, hi = (cx + d0, cy + v0, cz - u1), (cx + d1, cy + v1, cz - u0)
            rz = 0.0
        if bev > 0.0:
            add_bevel_box(body, lo, hi, part, bevel=bev, rot_z_deg=rz, pivot=piv)
        else:
            add_box(body, lo, hi, part, rot_z_deg=rz, pivot=piv)

    # Outer stepped metallic/walnut frame + inner dark velvet matte
    wall_box(-hw, -hh, hw, hh, 0.0, 0.036, frame_part, bev=0.007)
    wall_box(-hw + 0.034, -hh + 0.034, hw - 0.034, hh - 0.034, 0.030, 0.044, "poster-bg")

    # Grooved record disc positioned slightly above center
    r_disc = min(w, h) * 0.34
    dy = cy + h * 0.09
    d_base = 0.044
    for r_mult, off, thk, part, sd in (
        (1.00, 0.000, 0.012, disc_part, 16),
        (0.76, 0.010, 0.005, disc_ring, 16),
        (0.62, 0.013, 0.005, disc_part, 16),
        (0.35, 0.016, 0.007, label_part, 12),
        (0.08, 0.021, 0.005, "iron", 8),
    ):
        if normal_axis == "+z":
            dcx, dcz = cx, cz + d_base + off
        elif normal_axis == "-z":
            dcx, dcz = cx, cz - d_base - off
        elif normal_axis == "-x":
            dcx, dcz = cx - d_base - off, cz
        else:
            dcx, dcz = cx + d_base + off, cz
        add_disc(body, dcx, dy, dcz, r_disc * r_mult, thk, part, normal_axis=normal_axis, sides=sd, rot_z_deg=tilt_deg, pivot=piv)

    # Engraved brass citation plaque below the disc
    wall_box(-w * 0.27, -h * 0.36, w * 0.27, -h * 0.24, 0.042, 0.056, "brass", bev=0.003)
    wall_box(-w * 0.20, -h * 0.315, w * 0.20, -h * 0.285, 0.054, 0.060, "ink")


def add_wall_sconce(body: Body, cx: float, cy: float, cz: float, *, normal_axis: str = "+z") -> None:
    """Mid-century studio brass wall sconce with warm glowing frosted diffuser."""
    if normal_axis == "+z":
        add_bevel_box(body, (cx - 0.05, cy - 0.09, cz), (cx + 0.05, cy + 0.09, cz + 0.026), "brass", bevel=0.005)
        add_tube(body, [(cx, cy - 0.02, cz + 0.022), (cx, cy - 0.02, cz + 0.095), (cx, cy + 0.02, cz + 0.095)], 0.011, "brass", sides=8)
        add_lathe(body, cx, cy + 0.02, cz + 0.095, [(0.0, 0.036), (0.04, 0.058), (0.14, 0.072), (0.17, 0.064)], "lamp-amber", sides=10)
        add_lathe(body, cx, cy + 0.185, cz + 0.095, [(0.0, 0.066), (0.016, 0.058)], "brass", sides=10)
    elif normal_axis == "-x":
        add_bevel_box(body, (cx - 0.026, cy - 0.09, cz - 0.05), (cx, cy + 0.09, cz + 0.05), "brass", bevel=0.005)
        add_tube(body, [(cx - 0.022, cy - 0.02, cz), (cx - 0.095, cy - 0.02, cz), (cx - 0.095, cy + 0.02, cz)], 0.011, "brass", sides=8)
        add_lathe(body, cx - 0.095, cy + 0.02, cz, [(0.0, 0.036), (0.04, 0.058), (0.14, 0.072), (0.17, 0.064)], "lamp-amber", sides=10)
        add_lathe(body, cx - 0.095, cy + 0.185, cz, [(0.0, 0.066), (0.016, 0.058)], "brass", sides=10)
    elif normal_axis == "-z":
        add_bevel_box(body, (cx - 0.05, cy - 0.09, cz - 0.026), (cx + 0.05, cy + 0.09, cz), "brass", bevel=0.005)
        add_tube(body, [(cx, cy - 0.02, cz - 0.022), (cx, cy - 0.02, cz - 0.095), (cx, cy + 0.02, cz - 0.095)], 0.011, "brass", sides=8)
        add_lathe(body, cx, cy + 0.02, cz - 0.095, [(0.0, 0.036), (0.04, 0.058), (0.14, 0.072), (0.17, 0.064)], "lamp-amber", sides=10)
        add_lathe(body, cx, cy + 0.185, cz - 0.095, [(0.0, 0.066), (0.016, 0.058)], "brass", sides=10)


def add_potted_plant(body: Body, cx: float, cy: float, cz: float, scale: float = 1.0) -> None:
    """Sculpted studio corner potted fiddle-leaf / palm plant in a terracotta planter on a wooden stand."""
    s = scale
    # Low walnut cross-stand
    for ang in (0.0, 90.0):
        add_bevel_box(body, (cx - 0.16 * s, cy + 0.06 * s, cz - 0.02 * s), (cx + 0.16 * s, cy + 0.09 * s, cz + 0.02 * s), "wood-walnut", bevel=0.003, rot_y_deg=ang, pivot=(cx, cy, cz))
    for k in range(4):
        a = math.radians(45.0 + k * 90.0)
        lx, lz = cx + 0.13 * s * math.cos(a), cz + 0.13 * s * math.sin(a)
        add_tube(body, [(lx, cy, lz), (lx, cy + 0.18 * s, lz)], 0.015 * s, "wood-walnut", sides=6)
    # Tapered terracotta pot & rim
    add_lathe(
        body, cx, cy + 0.07 * s, cz,
        [(0.0, 0.12 * s), (0.24 * s, 0.17 * s), (0.25 * s, 0.185 * s), (0.29 * s, 0.185 * s), (0.29 * s, 0.155 * s)],
        "pot", sides=12,
    )
    add_lathe(body, cx, cy + 0.34 * s, cz, [(0.0, 0.15 * s), (0.015 * s, 0.14 * s)], "soil", sides=10)
    # Branching stems and faceted angular studio leaves
    fronds = (
        (0.0, 0.52, 0.24, 0.04, "leaf"),
        (48.0, 0.64, 0.28, 0.05, "leaf-light"),
        (105.0, 0.58, 0.26, 0.04, "leaf"),
        (165.0, 0.68, 0.26, 0.05, "leaf-light"),
        (225.0, 0.56, 0.25, 0.04, "leaf"),
        (290.0, 0.62, 0.27, 0.05, "leaf-light"),
        (25.0, 0.78, 0.16, 0.03, "leaf"),
        (195.0, 0.76, 0.15, 0.03, "leaf-light"),
    )
    for deg, h_f, reach, droop, lpart in fronds:
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        p0 = (cx, cy + 0.34 * s, cz)
        p1 = (cx + ca * reach * 0.45 * s, cy + (0.34 + h_f * 0.65) * s, cz + sa * reach * 0.45 * s)
        p2 = (cx + ca * reach * s, cy + (0.34 + h_f - droop) * s, cz + sa * reach * s)
        add_tube(body, [p0, p1, p2], [0.012 * s, 0.008 * s, 0.005 * s], "stem", sides=5)
        # Sculpted faceted leaf blade
        add_ellipsoid(body, p2, (0.095 * s, 0.035 * s, 0.095 * s), lpart, segs=6, rings=3, smooth=False)


class Studio:
    """Pike Sound Studios (Studio A): vocal booth behind glass, mixing desk, gold records,
    acoustic panels, studio playback speakers, jingle lyrics board, exit door, and client sofa."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m (matches studio.json layout)
        self.body = room.body()
        # Separate transparent mesh object for the vocal booth glass (`castShadow = false`)
        self.glass_body = room.body()

    def build_all(self) -> None:
        self.ground()
        self.shell()
        self.back_wall_and_acoustics()
        self.vocal_booth()
        self.gold_records_gallery()
        self.studio_chair_and_cables()
        self.lighting()
        self.side_and_front_dressing()
        self.body.finish("studio-shell")
        glass = self.glass_body.finish("booth-glass")

        # Interactive hotspots matching frontend/src/content/rooms/studio.json
        self.exit_door()
        self.playback_speakers()
        self.jingle_lyrics()
        self.mixing_console()
        self.client_sofa()
        # Pointing at the booth's glass steps Paws in to sing (`hit_booth`).
        self.room.hotspot("booth", glass)

    # --- 1. Dark oiled walnut floorboards & tailored petrol-teal studio rug ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Contract `floor` at y = 0, front edge at FRONT (0.015 <= 0.02)
        floor = room.floor([(WALL_LEFT, wall), (RIGHT_CORNER, wall), (RIGHT_CORNER, FRONT), (WALL_LEFT, FRONT)], "boards")
        # The vocal booth's floor is floor too (under its own boards, through the wall), so Paws can
        # step in to sing: the content's walkable area reaches it by a thin neck through the wall.
        booth = room.body()
        bl_x, br_x, bz_back = -1.36 - 0.42, 1.04 + 0.42, wall - 1.76  # vocal_booth()'s walls
        booth.plate([(bl_x, 0.0, bz_back), (br_x, 0.0, bz_back), (br_x, 0.0, wall), (bl_x, 0.0, wall)], "boards", UP)
        booth.finish("floor-booth-inside").parent = floor
        # Floor continuation forward toward front wall (for reverse.png)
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

        # Staggered dark oiled walnut studio floorboards
        z, row = wall, 0
        plank_d = 0.42
        z_max = room.front - 0.05
        x_max = RIGHT_CORNER - 0.01
        while z < z_max:
            z_next = min(z + plank_d, z_max)
            offset = (row * 1.37) % 2.1
            x = WALL_LEFT + 0.05 + offset
            idx = row
            while x < x_max - 0.05:
                plank_w = 2.1 + 0.55 * ((idx * 5 + row) % 3)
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
                            (x_end - 0.007, 0.0018, z),
                            (x_end + 0.007, 0.0018, z),
                            (x_end + 0.007, 0.0018, z_next),
                            (x_end - 0.007, 0.0018, z_next),
                        ],
                        "board-seams",
                        UP,
                    )
                x = x_end
                idx += 1
            body.plate(
                [
                    (WALL_LEFT + 0.05, 0.0018, z_next - 0.007),
                    (x_max, 0.0018, z_next - 0.007),
                    (x_max, 0.0018, z_next + 0.007),
                    (WALL_LEFT + 0.05, 0.0018, z_next + 0.007),
                ],
                "board-seams",
                UP,
            )
            z = z_next
            row += 1

        # Brass-trimmed charcoal threshold mat inside the studio exit door
        add_bevel_box(body, (-4.46, 0.0, wall + 0.08), (-3.48, 0.012, wall + 0.54), "doormat-trim", bevel=0.004)
        add_box(body, (-4.41, 0.005, wall + 0.12), (-3.53, 0.016, wall + 0.50), "doormat")

        # Tailored commercial studio area rug (ultra-flat y=0.002..0.008 so Paws & Colonel stand cleanly)
        rcx, rcz = -0.14, -1.66
        rw, rd = 2.34, 0.72
        add_box(body, (rcx - rw, 0.0022, rcz - rd), (rcx + rw, 0.0046, rcz + rd), "rug-dark")
        add_box(body, (rcx - rw + 0.05, 0.0042, rcz - rd + 0.05), (rcx + rw - 0.05, 0.0056, rcz + rd - 0.05), "rug-border")
        add_box(body, (rcx - rw + 0.14, 0.0052, rcz - rd + 0.11), (rcx + rw - 0.14, 0.0064, rcz + rd - 0.11), "rug-base")
        add_box(body, (rcx - rw + 0.28, 0.0060, rcz - rd + 0.20), (rcx + rw - 0.28, 0.0070, rcz + rd - 0.20), "rug-inner")
        # Three geometric studio medallions
        for dx_m, rx_m, rz_m in ((-1.18, 0.30, 0.17), (0.0, 0.48, 0.25), (1.18, 0.30, 0.17)):
            mx = rcx + dx_m
            pts_o = [(mx, 0.0076, rcz - rz_m), (mx + rx_m, 0.0076, rcz), (mx, 0.0076, rcz + rz_m), (mx - rx_m, 0.0076, rcz)]
            pts_i = [
                (mx, 0.0082, rcz - rz_m * 0.52),
                (mx + rx_m * 0.52, 0.0082, rcz),
                (mx, 0.0082, rcz + rz_m * 0.52),
                (mx - rx_m * 0.52, 0.0082, rcz),
            ]
            body.plate(pts_o, "rug-dark", UP)
            body.plate(pts_i, "rug-border" if dx_m == 0.0 else "rug-accent", UP)
        # Short tailored fringe along left & right ends
        for side_s in (-1.0, 1.0):
            for k in range(11):
                fz = rcz - rd + 0.07 + k * ((2.0 * rd - 0.14) / 10.0)
                x_a = rcx + side_s * rw
                x_b = rcx + side_s * (rw + 0.075)
                add_box(body, (min(x_a, x_b), 0.0020, fz - 0.018), (max(x_a, x_b), 0.0046, fz + 0.018), "rug-fringe")

    # --- 2. Closed-set shell (zero sky void from any angle) ---

    def shell(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        left_min, _ = room.sides(wall)
        if WALL_LEFT > left_min:
            raise ValueError(f"left wall {WALL_LEFT} is inside {left_min}")

        rc = RIGHT_CORNER
        fz = room.front
        # Left, right, front walls & floor backing; no ceiling over walkable area so key light illuminates cleanly.
        room.shell(body, WALL_LEFT, rc, wall, WALL_TOP, "wall-side", floor="boards")
        # Raise front wall and forward side-wall tops (z >= 2.2) so reverse.png shows zero sky
        # while overview.png sees cleanly down into the studio.
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (rc + 0.2, 6.8, fz + 0.2), "wall")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.2), (WALL_LEFT, 6.8, fz + 0.2), "wall-side")
        add_box(body, (rc, WALL_TOP, 2.2), (rc + 0.2, 6.8, fz + 0.2), "wall-side")

        # Corner vertical acoustic bass trap tucked neatly into the right back corner (x = rc, z = wall)
        # Bevelled chamfered column running from skirting to cornice!
        add_bevel_box(body, (rc - 0.26, SKIRTING_Y, wall), (rc, CORNICE_Y, wall + 0.26), "foam-base", bevel=0.06)
        for by in (0.48, 1.06, 1.64, 2.22, 2.80, 3.30):
            add_box(body, (rc - 0.27, by - 0.016, wall + 0.01), (rc, by + 0.016, wall + 0.27), "wood-walnut")

    # --- 3. Back wall (with real cutout for the vocal booth), wainscoting, cornice & framed acoustic panels ---

    def back_wall_and_acoustics(self) -> None:
        wall, body = self.wall, self.body
        # Vocal booth opening bounds (matching vocal_booth() below)
        bx0, bx1 = -1.36, 1.04
        by0, by1 = 1.04, 2.48

        # Solid back wall built in 4 crisp slabs around the vocal booth opening!
        add_box(body, (WALL_LEFT, 0.0, wall - 0.26), (bx0, WALL_TOP, wall), "wall")
        add_box(body, (bx1, 0.0, wall - 0.26), (RIGHT_CORNER + 0.22, WALL_TOP, wall), "wall")
        add_box(body, (bx0, 0.0, wall - 0.26), (bx1, by0, wall), "wall")
        add_box(body, (bx0, by1, wall - 0.26), (bx1, WALL_TOP, wall), "wall")

        # Subtle vertical acoustic wall striping for commercial studio depth (never flat!)
        for sx in (-4.82, -3.20, -2.42, -1.62, 1.38, 2.18, 2.98, 3.78, 4.38):
            add_box(body, (sx - 0.20, DADO_Y, wall), (sx + 0.20, CORNICE_Y, wall + 0.005), "wall-stripe")

        # Acoustic lower wainscoting & walnut dado rail along back wall (broken cleanly at the exit door x=-4.54..-3.40)
        for wx0, wx1 in ((WALL_LEFT, -4.54), (-3.40, RIGHT_CORNER)):
            add_bevel_box(body, (wx0, 0.0, wall), (wx1, SKIRTING_Y, wall + 0.048), "skirting", bevel=0.006)
            add_box(body, (wx0, SKIRTING_Y, wall), (wx1, DADO_Y, wall + 0.024), "wainscot")
            add_bevel_box(body, (wx0, DADO_Y - 0.035, wall), (wx1, DADO_Y + 0.045, wall + 0.068), "wood-walnut", bevel=0.008)
            add_box(body, (wx0, DADO_Y + 0.015, wall + 0.056), (wx1, DADO_Y + 0.035, wall + 0.074), "brass")
        # Inset dark wainscot mouldings across visible back wall bays
        for px0, px1 in ((-3.24, -1.58), (1.20, 2.38), (2.52, 3.55), (3.68, 4.38)):
            add_bevel_box(body, (px0, SKIRTING_Y + 0.08, wall + 0.020), (px1, DADO_Y - 0.09, wall + 0.042), "wainscot-panel", bevel=0.006)

        # Clean walnut architectural cornice bulkhead along top of back wall (no bulky protruding rafters
        # that would slash cast shadows across the vocal booth window!)
        add_bevel_box(body, (WALL_LEFT, CORNICE_Y, wall), (RIGHT_CORNER, CORNICE_Y + 0.18, wall + 0.14), "wood-dark", bevel=0.010)
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.045, wall), (RIGHT_CORNER, CORNICE_Y, wall + 0.068), "wood-walnut")
        add_box(body, (WALL_LEFT, CORNICE_Y - 0.020, wall + 0.064), (RIGHT_CORNER, CORNICE_Y - 0.004, wall + 0.078), "brass")

        # --- FRAMED STUDIO ACOUSTIC PANELS ON THE BACK WALL ---
        # Upper-left cluster above the speakers & jingle lyric board (walnut-framed egg-box tiles)
        add_eggbox_tile(body, -2.92, 2.86, wall + 0.006, 0.56, 0.56, "foam-base", "foam-cone", cols=3, rows=3, depth=0.038)
        add_eggbox_tile(body, -2.30, 2.86, wall + 0.006, 0.56, 0.56, "foam-base", "foam-light", cols=3, rows=3, depth=0.038)

        # Tall slim vertical acoustic slat diffuser panel flanking left of vocal booth (x = -1.68)
        self._wood_diffuser(body, -1.66, 1.76, wall + 0.006, 0.36, 1.30, normal_axis="+z")

        # Framed acoustic panels on right-center & far-right wall interwoven with gold records
        add_eggbox_tile(body, 3.48, 2.84, wall + 0.006, 0.58, 0.56, "foam-base", "foam-cone", cols=3, rows=3, depth=0.038)
        add_eggbox_tile(body, 4.10, 2.84, wall + 0.006, 0.56, 0.56, "foam-base", "foam-light", cols=3, rows=3, depth=0.038)
        # Lower acoustic diffuser panel behind the client sofa
        self._wood_diffuser(body, 3.74, 1.72, wall + 0.006, 1.24, 0.96, normal_axis="+z")

        # Left-of-door studio headphone & XLR cable hanger rack (x = -4.86)
        px, py = -4.84, 1.76
        add_bevel_box(body, (px - 0.22, py - 0.055, wall), (px + 0.22, py + 0.055, wall + 0.030), "wood-walnut", bevel=0.005)
        for ox in (-0.11, 0.11):
            add_lathe(body, px + ox, py, wall + 0.026, [(0.0, 0.014), (0.052, 0.011)], "brass", axis="z", sides=8)
        # Sculpted studio over-ear headphones hanging on left peg
        hx, hy, hz = px - 0.11, py - 0.01, wall + 0.068
        arc = [
            (hx + 0.088 * math.cos(a), hy - 0.085 + 0.095 * math.sin(a), hz)
            for a in (math.radians(-15 + 210 * i / 10) for i in range(11))
        ]
        add_tube(body, arc, 0.012, "iron", sides=6)
        for sx in (-0.082, 0.082):
            add_ellipsoid(body, (hx + sx, hy - 0.105, hz), (0.028, 0.050, 0.044), "iron-mid", segs=8, rings=4)
            add_ellipsoid(body, (hx + sx * 0.72, hy - 0.105, hz), (0.016, 0.044, 0.038), "desk-bolster", segs=8, rings=4)
        # Coiled XLR cable hanging on right peg
        cx, cy = px + 0.11, py
        loop = [
            (cx + 0.072 * math.sin(2.0 * math.pi * i / 14), cy - 0.16 + 0.16 * math.cos(2.0 * math.pi * i / 14), wall + 0.052)
            for i in range(15)
        ]
        add_tube(body, loop, 0.009, "cord", sides=6, cap_start=False, cap_end=False)

        # Studio intercom / dimmer switch plate right of the exit door (x = -3.26)
        add_bevel_box(body, (-3.33, 1.18, wall), (-3.19, 1.38, wall + 0.032), "iron-mid", bevel=0.004)
        add_lathe(body, -3.26, 1.31, wall + 0.030, [(0.0, 0.022), (0.020, 0.018)], "brass", axis="z", sides=10)
        add_box(body, (-3.29, 1.22, wall + 0.030), (-3.26, 1.25, wall + 0.038), "screen-glow")
        add_box(body, (-3.24, 1.22, wall + 0.030), (-3.21, 1.25, wall + 0.038), "flame")

    def _wood_diffuser(
        self,
        body: Body,
        cx: float,
        cy: float,
        cz: float,
        w: float,
        h: float,
        *,
        normal_axis: str = "+z",
    ) -> None:
        """Walnut-framed vertical wood slat studio acoustic diffuser panel."""
        hw, hh = w * 0.5, h * 0.5
        n_slats = max(5, int(w / 0.068))
        step = (w - 0.06) / n_slats

        def wbox(u0: float, v0: float, u1: float, v1: float, d0: float, d1: float, part: str, bev: float = 0.0) -> None:
            if normal_axis == "+z":
                lo, hi = (cx + u0, cy + v0, cz + d0), (cx + u1, cy + v1, cz + d1)
            elif normal_axis == "-z":
                lo, hi = (cx - u1, cy + v0, cz - d1), (cx - u0, cy + v1, cz - d0)
            elif normal_axis == "-x":
                lo, hi = (cx - d1, cy + v0, cz + u0), (cx - d0, cy + v1, cz + u1)
            else:
                lo, hi = (cx + d0, cy + v0, cz - u1), (cx + d1, cy + v1, cz - u0)
            if bev > 0.0:
                add_bevel_box(body, lo, hi, part, bevel=bev)
            else:
                add_box(body, lo, hi, part)

        # Outer walnut frame + dark acoustic felt backing
        wbox(-hw, -hh, hw, hh, 0.0, 0.036, "wood-walnut", bev=0.005)
        wbox(-hw + 0.028, -hh + 0.028, hw - 0.028, hh - 0.028, 0.028, 0.040, "foam-base")
        for i in range(n_slats):
            su0 = -hw + 0.034 + i * step
            su1 = su0 + step * 0.62
            depth_var = 0.056 + 0.014 * ((i * 3 + 1) % 3)
            tone = "wood-warm" if i % 2 == 0 else "wood-light"
            wbox(su0, -hh + 0.032, su1, hh - 0.032, 0.036, depth_var, tone)

    # --- 4. Real 3D Recessed Vocal Booth behind angled glass + glowing ON AIR sign ---

    def vocal_booth(self) -> None:
        wall, body = self.wall, self.body
        bx0, bx1 = -1.36, 1.04
        by0, by1 = 1.04, 2.48
        bmx = 0.5 * (bx0 + bx1)  # -0.16

        # --- Deep walnut & dark-iron acoustic control-room window surround ---
        ft = 0.095
        z_in = wall - 0.24
        z_out = wall + 0.08
        # Top, bottom (wide angled wooden sill), left, right frame jambs
        add_bevel_box(body, (bx0 - ft, by1, z_in), (bx1 + ft, by1 + ft, z_out), "wood-walnut", bevel=0.012)
        add_bevel_box(body, (bx0 - ft - 0.02, by0 - ft, z_in), (bx1 + ft + 0.02, by0, z_out + 0.05), "wood-walnut", bevel=0.012)
        add_bevel_box(body, (bx0 - ft, by0, z_in), (bx0, by1, z_out), "wood-walnut", bevel=0.012)
        add_bevel_box(body, (bx1, by0, z_in), (bx1 + ft, by1, z_out), "wood-walnut", bevel=0.012)
        # Inner dark charcoal acoustic gasket frame around the glass
        gt = 0.034
        add_box(body, (bx0, by1 - gt, z_in), (bx1, by1, z_out - 0.02), "iron")
        add_box(body, (bx0, by0, z_in), (bx1, by0 + gt, z_out - 0.02), "iron")
        add_box(body, (bx0, by0 + gt, z_in), (bx0 + gt, by1 - gt, z_out - 0.02), "iron")
        add_box(body, (bx1 - gt, by0 + gt, z_in), (bx1, by1 - gt, z_out - 0.02), "iron")
        # Thin brass sight-line fillet cleanly proud of walnut front face (inset from top/bottom to prevent z-fighting)
        add_box(body, (bx0 - ft + 0.02, by1 + 0.032, z_out - 0.001), (bx1 + ft - 0.02, by1 + 0.056, z_out + 0.012), "brass")
        add_box(body, (bx0 - ft + 0.02, by0 - 0.056, z_out + 0.046), (bx1 + ft - 0.02, by0 - 0.032, z_out + 0.060), "brass")

        # --- Real 3D Vocal Booth Room behind the glass (z = wall-0.24 .. wall-1.76) ---
        bz_front = z_in
        bz_back = wall - 1.76
        bl_x, br_x = bx0 - 0.42, bx1 + 0.42
        b_top = 3.05
        # Solid booth enclosure: back wall, left wall, right wall, floor, ceiling
        add_box(body, (bl_x - 0.12, 0.0, bz_back - 0.12), (br_x + 0.12, b_top, bz_back), "booth-back")
        add_box(body, (bl_x - 0.12, 0.0, bz_back), (bl_x, b_top, bz_front), "booth-side")
        add_box(body, (br_x, 0.0, bz_back), (br_x + 0.12, b_top, bz_front), "booth-side")
        add_box(body, (bl_x, -0.04, bz_back), (br_x, 0.02, bz_front), "booth-floor")
        add_box(body, (bl_x - 0.12, b_top, bz_back - 0.12), (br_x + 0.12, b_top + 0.12, bz_front), "booth-ceiling")
        # Raised carpeted booth floor plinth & skirting
        add_box(body, (bl_x, 0.0, bz_back), (br_x, 0.16, bz_back + 0.04), "wood-dark")

        # Warm walnut vertical acoustic slat wall across center of vocal booth back wall!
        for i in range(18):
            sx = bx0 + 0.24 + i * 0.11
            tone = "booth-wood" if i % 2 == 0 else "booth-wood-alt"
            add_box(body, (sx - 0.032, 0.55, bz_back), (sx + 0.032, 2.55, bz_back + 0.055), tone)
        # Flanking charcoal acoustic eggbox panels inside the booth (left & right of slats)
        for ty in (1.35, 1.92):
            add_eggbox_tile(body, bx0 - 0.08, ty, bz_back + 0.004, 0.44, 0.48, "foam-base", "foam-cone", cols=2, rows=2, depth=0.034, frame_part=None)
            add_eggbox_tile(body, bx1 + 0.06, ty, bz_back + 0.004, 0.44, 0.48, "foam-base", "foam-alt", cols=2, rows=2, depth=0.034, frame_part=None)
        # Booth red tally light tucked cleanly in upper-right corner of booth back wall (never behind pendant!)
        add_bevel_box(body, (bx1 - 0.42, 2.34, bz_back), (bx1 - 0.08, 2.44, bz_back + 0.06), "iron", bevel=0.005)
        add_box(body, (bx1 - 0.38, 2.365, bz_back + 0.055), (bx1 - 0.12, 2.415, bz_back + 0.068), "neon")

        # Warm glowing overhead vocal-booth pendant lamp (centered cleanly in booth window!)
        lx, lz = bmx, wall - 0.94
        add_tube(body, [(lx, b_top, lz), (lx, 2.38, lz)], 0.009, "cord", sides=6)
        add_lathe(body, lx, 2.22, lz, [(0.0, 0.22), (0.04, 0.19), (0.12, 0.065), (0.16, 0.04)], "iron", sides=12)
        add_lathe(body, lx, 2.20, lz, [(0.0, 0.205), (0.028, 0.185)], "lamp-amber", sides=12)
        add_ellipsoid(body, (lx, 2.18, lz), (0.060, 0.064, 0.060), "bulb", segs=10, rings=5)

        # --- Hero Vocal Condenser Mic on Heavy Boom Stand with Shock Mount & Pop Filter ---
        mx, mz = bmx - 0.22, wall - 0.90
        # Weighted round studio base & vertical telescoping pole
        add_lathe(body, mx, 0.02, mz, [(0.0, 0.20), (0.04, 0.18), (0.07, 0.05)], "iron", sides=12)
        add_tube(body, [(mx, 0.06, mz), (mx, 1.66, mz)], 0.017, "chrome", sides=8)
        add_lathe(body, mx, 1.16, mz, [(0.0, 0.030), (0.08, 0.030)], "iron", sides=8)
        add_ellipsoid(body, (mx, 1.66, mz), (0.034, 0.034, 0.034), "iron", segs=8, rings=4)
        # Angled boom arm reaching cleanly above Paws's head height with brass counterweight
        bm_tail = (mx - 0.28, 1.54, mz - 0.12)
        bm_tip = (mx + 0.30, 1.88, mz + 0.08)
        add_tube(body, [bm_tail, bm_tip], 0.013, "chrome", sides=8)
        add_ellipsoid(body, bm_tail, (0.038, 0.038, 0.038), "brass", segs=8, rings=4)
        # Bold spider shock-mount & large-diaphragm gold/chrome studio condenser mic (readable at 1280x640!)
        mc_x, mc_y, mc_z = bm_tip[0], bm_tip[1] - 0.13, bm_tip[2]
        add_tube(body, [bm_tip, (mc_x, mc_y + 0.09, mc_z)], 0.012, "iron", sides=6)
        add_lathe(body, mc_x, mc_y - 0.06, mc_z, [(0.0, 0.060), (0.025, 0.068), (0.06, 0.068), (0.085, 0.060)], "iron-mid", sides=12)
        add_lathe(body, mc_x, mc_y - 0.11, mc_z, [(0.0, 0.030), (0.10, 0.038), (0.12, 0.040)], "steel", sides=10)
        add_lathe(body, mc_x, mc_y + 0.02, mc_z, [(0.0, 0.042), (0.075, 0.044), (0.115, 0.030), (0.13, 0.008)], "gold", sides=12)
        # Classic round black mesh Pop Filter on curved gooseneck slightly beside the gold mic capsule
        # so both the gleaming gold condenser capsule and round mesh screen read clearly in silhouette!
        pf_x, pf_y, pf_z = mc_x + 0.11, mc_y + 0.03, mc_z + 0.08
        add_tube(body, [(mx, 1.50, mz), (mx + 0.22, 1.56, mz + 0.10), (pf_x, pf_y - 0.09, pf_z)], 0.009, "iron", sides=6)
        add_disc(body, pf_x, pf_y, pf_z, 0.088, 0.016, "iron", normal_axis="+z", sides=14)
        add_disc(body, pf_x, pf_y, pf_z + 0.004, 0.072, 0.012, "foam-light", normal_axis="+z", sides=14)
        # Studio headphones draped over the boom stand clutch
        hh_x, hh_y, hh_z = mx - 0.02, 1.38, mz + 0.03
        add_tube(
            body,
            [(hh_x - 0.075, hh_y - 0.06, hh_z), (hh_x - 0.065, hh_y + 0.04, hh_z), (hh_x, hh_y + 0.075, hh_z), (hh_x + 0.065, hh_y + 0.04, hh_z), (hh_x + 0.075, hh_y - 0.06, hh_z)],
            0.013,
            "brass",
            sides=6,
        )
        for sx in (-0.075, 0.075):
            add_ellipsoid(body, (hh_x + sx, hh_y - 0.08, hh_z), (0.034, 0.056, 0.044), "iron", segs=8, rings=4)

        # --- Metal Music Stand inside the booth holding a cream jingle lyric sheet ---
        sx, sz = bmx + 0.58, wall - 1.04
        add_tube(body, [(sx, 0.04, sz), (sx, 1.38, sz)], 0.015, "iron", sides=6)
        for k in range(3):
            a = k * 2.0 * math.pi / 3.0
            add_tube(body, [(sx, 0.14, sz), (sx + 0.22 * math.cos(a), 0.03, sz + 0.22 * math.sin(a))], 0.010, "iron", sides=6)
        spiv = (sx, 1.46, sz)
        add_bevel_box(body, (sx - 0.26, 1.32, sz - 0.015), (sx + 0.26, 1.66, sz + 0.015), "iron-mid", bevel=0.005, rot_x_deg=-24.0, rot_y_deg=-20.0, pivot=spiv)
        add_box(body, (sx - 0.22, 1.35, sz + 0.012), (sx + 0.22, 1.64, sz + 0.024), "paper-cream", rot_x_deg=-24.0, rot_y_deg=-20.0, pivot=spiv)
        for ly_off in (1.56, 1.49, 1.42):
            add_box(body, (sx - 0.17, ly_off, sz + 0.022), (sx + 0.13, ly_off + 0.020, sz + 0.030), "ink", rot_x_deg=-24.0, rot_y_deg=-20.0, pivot=spiv)

        # --- Wooden studio booth stool & spare acoustic guitar tucked in booth left ---
        stx, stz = bx0 + 0.42, wall - 1.28
        add_lathe(body, stx, 0.68, stz, [(0.0, 0.17), (0.045, 0.18), (0.055, 0.16)], "wood-warm", sides=12)
        for k in range(4):
            a = math.radians(45.0 + k * 90.0)
            add_tube(body, [(stx + 0.11 * math.cos(a), 0.68, stz + 0.11 * math.sin(a)), (stx + 0.18 * math.cos(a), 0.02, stz + 0.18 * math.sin(a))], 0.014, "wood-walnut", sides=6)
        # Acoustic guitar resting on an A-stand in the left corner of the vocal booth
        gx, gz = bx0 + 0.30, wall - 1.40
        gpiv = (gx, 1.15, gz)
        add_ellipsoid(body, (gx, 1.24, gz), (0.18, 0.20, 0.06), "wood-light", segs=12, rings=5)
        add_ellipsoid(body, (gx, 1.50, gz), (0.14, 0.15, 0.055), "wood-light", segs=12, rings=5)
        add_disc(body, gx, 1.42, gz + 0.052, 0.054, 0.012, "wood-dark", normal_axis="+z", sides=12)
        add_box(body, (gx - 0.032, 1.60, gz - 0.018), (gx + 0.032, 2.06, gz + 0.020), "wood-dark", rot_z_deg=-8.0, pivot=gpiv)
        add_bevel_box(body, (gx - 0.046, 2.04, gz - 0.018), (gx + 0.046, 2.18, gz + 0.022), "wood-walnut", bevel=0.005, rot_z_deg=-8.0, pivot=gpiv)

        # --- Transparent Angled Acoustic Control-Room Glass (single front quad, zero shadow!) ---
        gp = self.glass_body
        z_gl = wall - 0.06
        gp_piv = (bmx, 0.5 * (by0 + by1), z_gl)
        glass_quad = [
            _rot_pt((bx0 + gt, by0 + gt, z_gl), gp_piv, rot_x_deg=-5.0),
            _rot_pt((bx1 - gt, by0 + gt, z_gl), gp_piv, rot_x_deg=-5.0),
            _rot_pt((bx1 - gt, by1 - gt, z_gl), gp_piv, rot_x_deg=-5.0),
            _rot_pt((bx0 + gt, by1 - gt, z_gl), gp_piv, rot_x_deg=-5.0),
        ]
        gp.plate(glass_quad, "booth-glass", (0.0, 0.0, 1.0))
        # Subtle crisp diagonal specular glints framing the glass corners without hiding the mic or music stand
        for u0, u1 in ((-1.08, -0.98), (-0.92, -0.88), (0.72, 0.80)):
            pts_g = [
                _rot_pt((bmx + u0, by0 + gt + 0.04, z_gl + 0.005), gp_piv, rot_x_deg=-5.0),
                _rot_pt((bmx + u1, by0 + gt + 0.04, z_gl + 0.005), gp_piv, rot_x_deg=-5.0),
                _rot_pt((bmx + u1 + 0.28, by1 - gt - 0.04, z_gl + 0.005), gp_piv, rot_x_deg=-5.0),
                _rot_pt((bmx + u0 + 0.28, by1 - gt - 0.04, z_gl + 0.005), gp_piv, rot_x_deg=-5.0),
            ]
            gp.plate(pts_g, "booth-glint", (0.0, 0.0, 1.0))

        # --- Hero Glowing Red `ON AIR` Lightbox centered above the booth window ---
        oa_y0, oa_y1 = 2.68, 3.04
        # Dark stepped steel housing + brass side brackets
        add_bevel_box(body, (bmx - 0.48, oa_y0, wall), (bmx + 0.48, oa_y1, wall + 0.11), "iron", bevel=0.012)
        add_bevel_box(body, (bmx - 0.44, oa_y0 + 0.025, wall + 0.095), (bmx + 0.44, oa_y1 - 0.025, wall + 0.125), "brass", bevel=0.005)
        for sx in (bmx - 0.52, bmx + 0.52):
            add_box(body, (sx - 0.04, oa_y0 + 0.10, wall), (sx + 0.04, oa_y1 - 0.10, wall + 0.07), "brass")
        # Glowing red `neon` backlit face + crisp Bebas Neue "ON AIR" lettering
        add_box(body, (bmx - 0.42, oa_y0 + 0.04, wall + 0.118), (bmx + 0.42, oa_y1 - 0.04, wall + 0.132), "neon")
        self.room.sign("on-air", "ON AIR", "ink", 0.18, (bmx, 0.5 * (oa_y0 + oa_y1), wall + 0.138), spacing=1.18)

    # --- 5. Colonel Tom Pike's Wall of Framed Gold & Platinum Records ---

    def gold_records_gallery(self) -> None:
        wall, body = self.wall, self.body
        z = wall + 0.006
        # Left-center gold record plaque crowning the wall between speakers & vocal booth
        add_gold_record(body, -1.68, 2.84, z, 0.52, 0.64, "poster-red", disc_part="gold", frame_part="wood-walnut")

        # Right-center gallery (between vocal booth x=1.04 and sofa diffuser x=3.12, hero backdrop of closeup-colonel!)
        # Clean architectural grid with zero overlap with the brass wall sconce at x=2.76, y=2.06.
        add_gold_record(body, 1.56, 2.80, z, 0.58, 0.72, "poster-red", disc_part="gold", frame_part="gold")
        add_gold_record(body, 2.22, 2.82, z, 0.50, 0.64, "poster-teal", disc_part="platinum", disc_ring="steel", frame_part="wood-walnut")
        add_gold_record(body, 2.84, 2.80, z, 0.54, 0.68, "poster-violet", disc_part="gold", frame_part="gold")
        add_gold_record(body, 1.56, 1.88, z, 0.54, 0.68, "poster-violet", disc_part="gold", frame_part="gold")
        add_gold_record(body, 2.22, 1.90, z, 0.52, 0.64, "poster-red", disc_part="platinum", disc_ring="steel", frame_part="wood-walnut")

    # --- 6. Studio Rolling Engineer's Chair & Clean Back-Edge Cable Trunking ---

    def studio_chair_and_cables(self) -> None:
        wall, body = self.wall, self.body

        # Sleek studio swivel chair tucked cleanly beside the left end of the mixing desk (behind z = -2.62!)
        cx, cz = -1.48, -2.92
        yaw = 24.0
        piv = (cx, 0.0, cz)
        # 5-star chrome caster base
        add_lathe(body, cx, 0.06, cz, [(0.0, 0.042), (0.04, 0.036)], "iron", sides=10)
        add_tube(body, [(cx, 0.08, cz), (cx, 0.46, cz)], 0.024, "chrome", sides=8)
        for k in range(5):
            a = math.radians(k * 72.0 + yaw)
            ex, ez = cx + 0.24 * math.cos(a), cz + 0.24 * math.sin(a)
            add_tube(body, [(cx, 0.08, cz), (ex, 0.045, ez)], 0.015, "chrome", sides=6)
            add_ellipsoid(body, (ex, 0.024, ez), (0.024, 0.024, 0.024), "iron", segs=8, rings=4)
        # Contoured padded seat cushion, sculpted studio backrest & side loop armrests
        add_bevel_box(body, (cx - 0.24, 0.46, cz - 0.22), (cx + 0.24, 0.55, cz + 0.22), "desk-bolster", bevel=0.030, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(body, (cx - 0.21, 0.55, cz - 0.25), (cx + 0.21, 1.06, cz - 0.16), "desk-bolster", bevel=0.036, segs=2, smooth=True, rot_x_deg=-9.0, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(body, (cx - 0.16, 0.62, cz - 0.165), (cx + 0.16, 0.98, cz - 0.145), "desk-panel", bevel=0.018, rot_x_deg=-9.0, rot_y_deg=yaw, pivot=piv)
        for sx in (-0.23, 0.23):
            p_a = _rot_pt((cx + sx, 0.50, cz - 0.10), piv, rot_y_deg=yaw)
            p_b = _rot_pt((cx + sx, 0.69, cz - 0.10), piv, rot_y_deg=yaw)
            p_c = _rot_pt((cx + sx, 0.69, cz + 0.14), piv, rot_y_deg=yaw)
            p_d = _rot_pt((cx + sx, 0.50, cz + 0.14), piv, rot_y_deg=yaw)
            add_tube(body, [p_a, p_b, p_c, p_d], 0.013, "iron-mid", sides=6)

        # Clean studio floor cable channel / multicore snake running behind z = -2.66
        add_bevel_box(body, (-2.60, 0.0, -2.72), (2.25, 0.022, -2.64), "iron", bevel=0.006)
        add_box(body, (-2.54, 0.018, -2.695), (2.19, 0.025, -2.665), "brass")
        # Studio wall stagebox / patch plate tucked low behind the speakers
        add_bevel_box(body, (-1.68, 0.22, wall), (-1.42, 0.44, wall + 0.055), "iron-mid", bevel=0.005)
        for r in range(2):
            for c in range(3):
                add_disc(body, -1.62 + c * 0.07, 0.29 + r * 0.08, wall + 0.054, 0.016, 0.010, "chrome", normal_axis="+z", sides=8)
        # Thick multicore cable curving from patch plate into mixing desk
        add_tube(body, [(-1.55, 0.24, wall + 0.05), (-1.52, 0.03, wall + 0.22), (-1.22, 0.03, wall + 0.36)], 0.016, "cord", sides=6)

    # --- 7. Overhead Studio Track Spotlights & Warm Brass Wall Sconces ---

    def lighting(self) -> None:
        wall, body = self.wall, self.body
        # Slim matte-black studio ceiling track lighting rail running cleanly along upper back wall
        ty, tz = 3.44, wall + 0.34
        add_tube(body, [(-4.4, ty, tz), (4.3, ty, tz)], 0.016, "iron", sides=8)
        for sx in (-4.1, -2.2, -0.2, 1.8, 3.8):
            add_tube(body, [(sx, ty, tz), (sx, CORNICE_Y + 0.14, tz)], 0.011, "iron", sides=6)
        # Six angled cylindrical studio track spotlights with glowing warm bulb lenses
        for lx, aim_x in ((-3.95, 0.05), (-2.42, 0.06), (-0.86, 0.10), (0.56, -0.10), (1.92, 0.04), (3.55, -0.08)):
            add_tube(body, [(lx, ty, tz), (lx, ty - 0.075, tz)], 0.012, "brass", sides=6)
            add_tube(
                body,
                [(lx, ty - 0.065, tz), (lx + aim_x, ty - 0.20, tz - 0.11)],
                [0.044, 0.062],
                "iron",
                sides=10,
                smooth=True,
            )
            add_ellipsoid(body, (lx + aim_x * 1.05, ty - 0.20, tz - 0.115), (0.044, 0.038, 0.044), "bulb", segs=8, rings=4)

        # Two warm brass studio sconces on the back wall (cleanly centered in open wall bays!)
        add_wall_sconce(body, -3.26, 2.26, wall + 0.005, normal_axis="+z")
        add_wall_sconce(body, 2.78, 2.04, wall + 0.005, normal_axis="+z")
        # Matching brass sconce on the right return wall (illuminating the corner in closeup-colonel!)
        add_wall_sconce(body, RIGHT_CORNER - 0.005, 2.22, -1.65, normal_axis="-x")

    # --- 8. Dressed Right Return, Left & Front Walls (for closeup-colonel.png & reverse.png) ---

    def side_and_front_dressing(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        rc = RIGHT_CORNER
        fz = room.front

        # --- Right return wall (visible in cam_main right edge, hero background of closeup-colonel.png!) ---
        add_box(body, (rc - 0.048, 0.0, wall), (rc, SKIRTING_Y, fz), "skirting")
        add_box(body, (rc - 0.024, SKIRTING_Y, wall), (rc, DADO_Y, fz), "wainscot")
        add_bevel_box(body, (rc - 0.068, DADO_Y - 0.035, wall), (rc, DADO_Y + 0.045, fz), "wood-walnut", bevel=0.008)
        add_box(body, (rc - 0.074, DADO_Y + 0.015, wall), (rc - 0.056, DADO_Y + 0.035, fz), "brass")
        add_bevel_box(body, (rc - 0.14, CORNICE_Y, wall), (rc, CORNICE_Y + 0.18, fz), "wood-dark", bevel=0.010)
        add_box(body, (rc - 0.068, CORNICE_Y - 0.045, wall), (rc, CORNICE_Y, fz), "wood-walnut")
        # Wainscot panels along right return wall
        for pz0, pz1 in ((wall + 0.55, wall + 1.65), (wall + 1.85, wall + 3.05), (wall + 3.25, wall + 4.45)):
            add_bevel_box(body, (rc - 0.042, SKIRTING_Y + 0.08, pz0), (rc - 0.020, DADO_Y - 0.09, pz1), "wainscot-panel", bevel=0.006)
        # Framed acoustic panels & two Gold Records on right return wall!
        for col_z, cone in ((wall + 0.90, "foam-cone"), (wall + 1.50, "foam-alt")):
            add_eggbox_tile(body, rc - 0.004, 1.92, col_z, 0.52, 0.52, "foam-base", cone, normal_axis="-x", cols=3, rows=3, depth=0.036)
            add_eggbox_tile(body, rc - 0.004, 2.52, col_z, 0.52, 0.52, "foam-base", "foam-light", normal_axis="-x", cols=3, rows=3, depth=0.036)
        add_gold_record(body, rc - 0.006, 2.08, -0.78, 0.62, 0.76, "poster-red", normal_axis="-x", disc_part="gold", frame_part="gold")
        add_gold_record(body, rc - 0.006, 2.08, 0.12, 0.58, 0.72, "poster-teal", normal_axis="-x", disc_part="platinum", disc_ring="steel", frame_part="wood-walnut")
        # Studio wall clock on right return wall
        add_disc(body, rc - 0.006, 2.86, -0.78, 0.22, 0.038, "iron", normal_axis="-x", sides=16)
        add_disc(body, rc - 0.042, 2.86, -0.78, 0.18, 0.010, "paper-cream", normal_axis="-x", sides=16)
        add_box(body, (rc - 0.060, 2.86, -0.80), (rc - 0.048, 2.98, -0.77), "ink")
        add_box(body, (rc - 0.060, 2.84, -0.78), (rc - 0.048, 2.87, -0.68), "poster-red")

        # Low walnut studio tape credenza & potted plant along right return wall (x = 4.02..4.66, z = -0.94..+0.50,
        # clear of cam_main's bottom-right frame edge and clear of the walkable polygon, yet hero in closeup-colonel!)
        add_bevel_box(body, (4.06, 0.14, -0.92), (rc - 0.04, 0.80, 0.48), "wood-walnut", bevel=0.012)
        add_bevel_box(body, (4.02, 0.78, -0.96), (rc - 0.02, 0.84, 0.52), "wood-warm", bevel=0.008)
        for lx in (4.14, rc - 0.12):
            for lz in (-0.84, 0.40):
                add_tube(body, [(lx, 0.0, lz), (lx, 0.16, lz)], [0.016, 0.026], "brass", sides=8)
        # Credenza cabinet doors with brass pulls
        for dz0, dz1 in ((-0.84, -0.24), (-0.16, 0.40)):
            add_bevel_box(body, (4.04, 0.22, dz0), (4.09, 0.72, dz1), "wood-dark", bevel=0.006)
            add_box(body, (4.01, 0.44, 0.5 * (dz0 + dz1) - 0.06), (4.05, 0.48, 0.5 * (dz0 + dz1) + 0.06), "brass")
        # Master tape boxes stacked upright & reel-to-reel spools on top of the credenza!
        for k, col in enumerate(("poster-red", "paper", "poster-teal", "gold", "poster-violet", "paper")):
            tz = -0.80 + k * 0.072
            add_bevel_box(body, (4.16, 0.84, tz), (4.54, 1.20, tz + 0.052), col, bevel=0.004)
        # Flat silver master tape reels lying on right end of credenza
        add_lathe(body, 4.34, 0.84, 0.12, [(0.0, 0.14), (0.025, 0.14)], "chrome", sides=14)
        add_lathe(body, 4.34, 0.865, 0.12, [(0.0, 0.055), (0.018, 0.055)], "iron", sides=10)
        add_lathe(body, 4.34, 0.883, 0.12, [(0.0, 0.14), (0.022, 0.14)], "gold", sides=14)
        # Potted studio plant standing beside the credenza (x = 4.28, z = 0.86)
        add_potted_plant(body, 4.28, 0.0, 0.86, scale=1.08)

        # --- Left outer closed-set wall (x = WALL_LEFT = -8.6) ---
        parts = {
            "wainscot": "wainscot",
            "rail": "wood-walnut",
            "skirting": "skirting",
            "frame": "gold",
            "picture": "paper",
            "poster": "poster-bg",
            "poster-mark": "poster-teal",
        }
        room.dress(body, WALL_LEFT, wall, 1.0, parts, DADO_Y, SKIRTING_Y, pictures=(1.8, 4.6), poster=6.4)
        for col_z in (wall + 1.0, wall + 3.2, wall + 5.4):
            add_eggbox_tile(body, WALL_LEFT + 0.004, 1.98, col_z, 0.56, 0.56, "foam-base", "foam-cone", normal_axis="+x", cols=3, rows=3, depth=0.036)

        # --- Front wall behind cam_main (z = fz, hero view of reverse.png!) ---
        add_box(body, (WALL_LEFT, 0.0, fz - 0.015), (rc, WALL_TOP, fz), "wall")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.052), (rc, SKIRTING_Y, fz), "skirting")
        add_box(body, (WALL_LEFT, SKIRTING_Y, fz - 0.026), (rc, DADO_Y, fz), "wainscot")
        add_bevel_box(body, (WALL_LEFT, DADO_Y - 0.035, fz - 0.068), (rc, DADO_Y + 0.045, fz), "wood-walnut", bevel=0.008)
        add_box(body, (WALL_LEFT, DADO_Y + 0.015, fz - 0.074), (rc, DADO_Y + 0.035, fz - 0.056), "brass")
        add_bevel_box(body, (WALL_LEFT, CORNICE_Y, fz - 0.14), (rc, CORNICE_Y + 0.18, fz), "wood-dark", bevel=0.010)
        # Framed acoustic panels & gold records across the front wall
        for fx in (-3.8, -3.1, 3.1, 3.8):
            for fy in (1.68, 2.34):
                add_eggbox_tile(body, fx, fy, fz - 0.016, 0.58, 0.56, "foam-base", "foam-cone", normal_axis="-z", cols=3, rows=3, depth=0.036)
        add_gold_record(body, -2.08, 2.02, fz - 0.018, 0.64, 0.78, "poster-red", normal_axis="-z", disc_part="gold", frame_part="gold")
        add_gold_record(body, 2.08, 2.02, fz - 0.018, 0.64, 0.78, "poster-teal", normal_axis="-z", disc_part="platinum", disc_ring="steel", frame_part="gold")
        # Warm brass sconces flanking the studio crest plaque on the front wall
        add_wall_sconce(body, -1.62, 2.06, fz - 0.016, normal_axis="-z")
        add_wall_sconce(body, 1.62, 2.06, fz - 0.016, normal_axis="-z")

        # Framed walnut & brass studio crest plaque centered on the front wall
        add_bevel_box(body, (-1.42, 1.62, fz - 0.062), (1.42, 2.52, fz - 0.016), "wood-walnut", bevel=0.010)
        add_bevel_box(body, (-1.34, 1.70, fz - 0.074), (1.34, 2.44, fz - 0.054), "brass", bevel=0.005)
        add_box(body, (-1.28, 1.76, fz - 0.082), (1.28, 2.38, fz - 0.068), "poster-bg")
        room.sign("front-title", "PIKE SOUND STUDIOS", "gold", 0.16, (0.0, 2.18, fz - 0.090), turn=(0, 180, 0), spacing=1.12)
        room.sign("front-sub", "STUDIO A · QUIET WHEN RED LIGHT IS ON", "paper", 0.095, (0.0, 1.92, fz - 0.090), turn=(0, 180, 0), spacing=1.08)

        # Low studio tape & equipment console against the front wall (so reverse.png looks richly lived-in!)
        add_bevel_box(body, (-1.50, 0.0, fz - 0.56), (1.50, 0.82, fz - 0.04), "wood-walnut", bevel=0.014)
        add_bevel_box(body, (-1.56, 0.80, fz - 0.60), (1.56, 0.86, fz - 0.02), "wood-warm", bevel=0.008)
        for rx in (-0.90, 0.0, 0.90):
            add_bevel_box(body, (rx - 0.36, 0.12, fz - 0.60), (rx + 0.36, 0.72, fz - 0.54), "desk-body", bevel=0.008)
            add_box(body, (rx - 0.24, 0.50, fz - 0.612), (rx + 0.24, 0.62, fz - 0.598), "lamp-amber" if rx == 0.0 else "screen-glow")
        add_potted_plant(body, -2.18, 0.0, fz - 0.42, scale=1.05)

    # --- 9. Hotspot: Heavy Soundproof Studio Exit Door (`hit_door`, `leaf_door`, `spawn_door`) ---

    def exit_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.48, -3.46
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01
        y_head_in = 2.24
        y_head_top = 2.38

        # Stepped dark walnut acoustic architrave & plinth blocks (fixed when leaf_door swings)
        for xl, xr in ((x0 - 0.11, x0 + 0.02), (x1 - 0.02, x1 + 0.11)):
            add_bevel_box(door, (xl, 0.0, z - 0.02), (xr, 0.24, z + 0.095), "door-frame", bevel=0.006)
            add_bevel_box(door, (xl, 0.24, z - 0.02), (xr, y_head_in, z + 0.086), "door-frame", bevel=0.006)
        add_bevel_box(door, (x0 - 0.13, y_head_in, z - 0.02), (x1 + 0.13, y_head_top, z + 0.102), "door-frame", bevel=0.008)
        # Bevelled brass acoustic threshold sill
        add_bevel_box(door, (x0 + 0.02, 0.0, z - 0.01), (x1 - 0.02, 0.024, z + 0.072), "brass", bevel=0.004)

        # Heavy slate-teal soundproof studio door leaf (`door-leaf` drives Room.leaf!)
        lx0, lx1 = x0 + 0.026, x1 - 0.026
        z_leaf = z + 0.056
        add_bevel_box(door, (lx0, 0.026, z), (lx1, y_head_in - 0.006, z_leaf), "door-leaf", bevel=0.005)

        # Recessed lower soundproof panel with chamfered perimeter moulding
        add_bevel_box(door, (lx0 + 0.10, 0.22, z_leaf - 0.002), (lx1 - 0.10, 0.90, z_leaf + 0.014), "door-trim", bevel=0.004)
        add_bevel_box(door, (lx0 + 0.14, 0.26, z_leaf + 0.008), (lx1 - 0.14, 0.86, z_leaf + 0.024), "door-panel", bevel=0.008)

        # Classic tall narrow studio acoustic vision slit window in upper door leaf (glowing corridor amber!)
        vx0, vx1 = mx - 0.15, mx + 0.15
        vy0, vy1 = 1.24, 2.02
        add_bevel_box(door, (vx0 - 0.036, vy0 - 0.036, z_leaf - 0.002), (vx1 + 0.036, vy1 + 0.036, z_leaf + 0.026), "door-frame", bevel=0.005)
        add_box(door, (vx0 - 0.012, vy0 - 0.012, z_leaf + 0.020), (vx1 + 0.012, vy1 + 0.012, z_leaf + 0.030), "brass")
        add_box(door, (vx0, vy0, z_leaf + 0.022), (vx1, vy1, z_leaf + 0.033), "window-glow")
        # Subtle warm corridor transom bar across upper third of vision window
        add_box(door, (vx0, vy0 + 0.50, z_leaf + 0.030), (vx1, vy0 + 0.535, z_leaf + 0.038), "door-frame")

        # Flanking small sculpted acoustic soundproofing pads on upper door stiles (inside leaf bounds!)
        for sx in (lx0 + 0.14, lx1 - 0.14):
            add_bevel_box(door, (sx - 0.08, 1.24, z_leaf), (sx + 0.08, 2.02, z_leaf + 0.020), "door-panel", bevel=0.004)

        # Brushed brass studio kickplate & heavy panic push-bar + lever handle
        add_box(door, (lx0 + 0.035, 0.036, z_leaf - 0.001), (lx1 - 0.035, 0.155, z_leaf + 0.010), "brass")
        bar_y = 1.04
        for bx in (lx0 + 0.12, lx1 - 0.12):
            add_bevel_box(door, (bx - 0.032, bar_y - 0.045, z_leaf - 0.001), (bx + 0.032, bar_y + 0.045, z_leaf + 0.028), "iron", bevel=0.004)
        add_tube(
            door,
            [
                (lx0 + 0.12, bar_y, z_leaf + 0.022),
                (lx0 + 0.12, bar_y, z_leaf + 0.062),
                (lx1 - 0.12, bar_y, z_leaf + 0.062),
                (lx1 - 0.12, bar_y, z_leaf + 0.022),
            ],
            0.014,
            "brass",
            sides=8,
        )

        # Studio illuminated `EXIT` plaque above the lintel (fixed on wall, picked with hit_door)
        py0, py1 = y_head_top + 0.07, y_head_top + 0.32
        add_bevel_box(door, (mx - 0.34, py0, z - 0.01), (mx + 0.34, py1, z + 0.056), "iron", bevel=0.006)
        add_box(door, (mx - 0.30, py0 + 0.025, z + 0.048), (mx + 0.30, py1 - 0.025, z + 0.064), "brass")
        add_box(door, (mx - 0.28, py0 + 0.040, z + 0.056), (mx + 0.28, py1 - 0.040, z + 0.068), "poster-bg")
        plaque = self.room.sign("door-sign", "EXIT", "gold", 0.145, (mx, 0.5 * (py0 + py1), z + 0.074), spacing=1.24)

        door_obj = door.finish("door")
        self.room.hotspot("door", door_obj, plaque)
        self.room.leaf(door_obj, ["door-leaf"], top=y_head_in)

    # --- 10. Hotspot: Vintage Studio Playback Speakers (`hit_amps`) ---

    def playback_speakers(self) -> None:
        wall = self.wall
        amps = self.room.body()

        # Left tall vintage studio PA / playback speaker tower (x = -3.10 .. -2.42, behind z = -2.92)
        self._studio_speaker(
            amps,
            cx=-2.78,
            cz=wall + 0.30,
            w=0.64,
            h=0.92,
            d=0.40,
            cab_part="amp-cab",
            trim_part="amp-walnut",
            grille_part="amp-grille",
            dual_woofer=True,
            rot_y_deg=5.0,
        )

        # Right angled vintage walnut studio monitor speaker on low tilted stand (x = -2.30 .. -1.78)
        self._studio_speaker(
            amps,
            cx=-2.06,
            cz=wall + 0.32,
            w=0.52,
            h=0.58,
            d=0.36,
            cab_part="amp-walnut",
            trim_part="wood-dark",
            grille_part="amp-grille-warm",
            dual_woofer=False,
            rot_y_deg=-11.0,
        )

        self.room.hotspot("amps", amps.finish("amps"))

    def _studio_speaker(
        self,
        body: Body,
        *,
        cx: float,
        cz: float,
        w: float,
        h: float,
        d: float,
        cab_part: str,
        trim_part: str,
        grille_part: str,
        dual_woofer: bool,
        rot_y_deg: float,
    ) -> None:
        hw, hd = w * 0.5, d * 0.5
        piv = (cx, 0.0, cz)
        foot_h = 0.042
        y0, y1 = foot_h, h
        x0, x1 = cx - hw, cx + hw
        z0, z1 = cz - hd, cz + hd

        # Heavy brass-ringed isolation feet
        for fx in (x0 + 0.07, x1 - 0.07):
            for fz in (z0 + 0.06, z1 - 0.06):
                px, _, pz = _rot_pt((fx, 0.0, fz), piv, rot_y_deg=rot_y_deg)
                add_lathe(body, px, 0.0, pz, [(0.0, 0.028), (foot_h + 0.005, 0.022)], "iron", sides=8)

        # Bevelled cabinet shell + walnut side cheek trim strips
        add_bevel_box(body, (x0, y0, z0), (x1, y1, z1), cab_part, bevel=0.018, segs=2, smooth=True, rot_y_deg=rot_y_deg, pivot=piv)
        add_bevel_box(body, (x0 - 0.014, y0 + 0.01, z0 + 0.01), (x0 + 0.022, y1 - 0.01, z1 - 0.01), trim_part, bevel=0.006, rot_y_deg=rot_y_deg, pivot=piv)
        add_bevel_box(body, (x1 - 0.022, y0 + 0.01, z0 + 0.01), (x1 + 0.014, y1 - 0.01, z1 - 0.01), trim_part, bevel=0.006, rot_y_deg=rot_y_deg, pivot=piv)

        # Brass corner protector brackets
        for sx in (x0 + 0.018, x1 - 0.018):
            for sy in (y0 + 0.018, y1 - 0.018):
                add_bevel_box(body, (sx - 0.020, sy - 0.020, z1 - 0.024), (sx + 0.020, sy + 0.020, z1 + 0.010), "brass", bevel=0.005, rot_y_deg=rot_y_deg, pivot=piv)

        # Recessed acoustic baffle & cream piping trim
        rim = 0.044
        b_top = y1 - rim - 0.085
        b_bot = y0 + rim
        add_box(body, (x0 + rim - 0.012, b_bot - 0.012, z1 - 0.004), (x1 - rim + 0.012, b_top + 0.012, z1 + 0.008), "amp-piping", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (x0 + rim, b_bot, z1), (x1 - rim, b_top, z1 + 0.014), grille_part, rot_y_deg=rot_y_deg, pivot=piv)

        # Sculpted woofer cone(s) + dust cap + horn/dome tweeter
        inner_w = x1 - x0 - 2.0 * rim
        if dual_woofer:
            # Lower 12" woofer + upper 8" mid driver + horn slot
            for wy, wr, dust_col in ((b_bot + 0.20, inner_w * 0.36, "chrome"), (b_bot + 0.52, inner_w * 0.25, "brass")):
                sp = _rot_pt((cx, wy, z1 + 0.015), piv, rot_y_deg=rot_y_deg)
                add_lathe(body, sp[0], sp[1], sp[2], [(0.0, wr), (0.008, wr * 0.90), (0.014, wr * 0.34), (0.018, wr * 0.28)], "speaker-cab", axis="z", sides=14, rot_y_deg=rot_y_deg, pivot=sp)
                add_lathe(body, sp[0], sp[1], sp[2] + 0.014, [(0.0, wr * 0.28), (0.012, 0.0)], dust_col, axis="z", sides=10, rot_y_deg=rot_y_deg, pivot=sp)
            # Rectangular bass-reflex vent slot at bottom
            add_box(body, (cx - 0.14, b_bot + 0.018, z1 + 0.012), (cx + 0.14, b_bot + 0.048, z1 + 0.020), "iron", rot_y_deg=rot_y_deg, pivot=piv)
        else:
            wy = 0.5 * (b_bot + b_top) - 0.03
            wr = inner_w * 0.36
            sp = _rot_pt((cx, wy, z1 + 0.015), piv, rot_y_deg=rot_y_deg)
            add_lathe(body, sp[0], sp[1], sp[2], [(0.0, wr), (0.008, wr * 0.88), (0.014, wr * 0.32)], "speaker-cab", axis="z", sides=14, rot_y_deg=rot_y_deg, pivot=sp)
            add_lathe(body, sp[0], sp[1], sp[2] + 0.014, [(0.0, wr * 0.28), (0.012, 0.0)], "monitor-cone", axis="z", sides=10, rot_y_deg=rot_y_deg, pivot=sp)
            # Small tweeter dome upper-right
            tw = _rot_pt((cx + 0.11, b_top - 0.06, z1 + 0.015), piv, rot_y_deg=rot_y_deg)
            add_lathe(body, tw[0], tw[1], tw[2], [(0.0, 0.038), (0.010, 0.024), (0.016, 0.0)], "brass", axis="z", sides=10, rot_y_deg=rot_y_deg, pivot=tw)

        # Brushed control / badge strip along top of speaker cabinet
        p_bot, p_top = b_top + 0.020, y1 - rim + 0.008
        p_mid = 0.5 * (p_bot + p_top)
        add_box(body, (x0 + rim, p_bot, z1 - 0.002), (x1 - rim, p_top, z1 + 0.012), "iron-mid", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (cx - 0.09, p_mid - 0.014, z1 + 0.010), (cx + 0.09, p_mid + 0.014, z1 + 0.018), "gold", rot_y_deg=rot_y_deg, pivot=piv)
        # Glowing studio power pilot indicator LED
        j_pos = _rot_pt((x0 + rim + 0.035, p_mid, z1 + 0.015), piv, rot_y_deg=rot_y_deg)
        add_ellipsoid(body, j_pos, (0.012, 0.012, 0.012), "screen-glow" if dual_woofer else "flame", segs=8, rings=4)
        # Brass rotary level knobs
        for kx_off in (0.14, 0.20):
            if cx + kx_off < x1 - rim - 0.02:
                kp = _rot_pt((cx + kx_off, p_mid, z1 + 0.012), piv, rot_y_deg=rot_y_deg)
                add_lathe(body, kp[0], kp[1], kp[2], [(0.0, 0.016), (0.016, 0.012)], "knob-gold", axis="z", sides=8, rot_y_deg=rot_y_deg, pivot=kp)

    # --- 11. Hotspot: Framed Studio Jingle Lyrics Board (`hit_setlist`) ---

    def jingle_lyrics(self) -> None:
        wall = self.wall
        sl = self.room.body()
        cx, cy = -2.42, 1.88
        bw, bh = 0.88, 0.78
        z = wall + 0.010

        # Walnut-framed studio cork lyric board mounted above the speakers (directly over walkTo x=-2.35!)
        add_bevel_box(sl, (cx - bw * 0.5, cy - bh * 0.5, z), (cx + bw * 0.5, cy + bh * 0.5, z + 0.036), "wood-walnut", bevel=0.008)
        add_box(sl, (cx - bw * 0.5 + 0.04, cy - bh * 0.5 + 0.04, z + 0.028), (cx + bw * 0.5 - 0.04, cy + bh * 0.5 - 0.04, z + 0.042), "cork")
        # Brass mounting corner studs
        for sx in (-bw * 0.5 + 0.022, bw * 0.5 - 0.022):
            for sy in (-bh * 0.5 + 0.022, bh * 0.5 - 0.022):
                add_disc(sl, cx + sx, cy + sy, z + 0.036, 0.010, 0.006, "brass", normal_axis="+z", sides=8)

        # Primary cream Jingle Lyric Sheet pinned center-left on the cork board
        sx, sy = cx - 0.06, cy - 0.01
        pw, ph = 0.50, 0.62
        tilt = -1.8
        piv = (sx, sy, z + 0.044)
        add_bevel_box(sl, (sx - pw * 0.5, sy - ph * 0.5, z + 0.042), (sx + pw * 0.5, sy + ph * 0.5, z + 0.056), "paper-cream", bevel=0.003, rot_z_deg=tilt, pivot=piv)
        # Brass binder clip holding the top of the sheet
        add_bevel_box(sl, (sx - 0.065, sy + ph * 0.5 - 0.025, z + 0.052), (sx + 0.065, sy + ph * 0.5 + 0.028, z + 0.072), "brass", bevel=0.004, rot_z_deg=tilt, pivot=piv)
        # Red committee header underline & lyric stanza bars ("CO-OP, CO-OP, IT'S ALL IN STOCK")
        add_box(sl, (sx - pw * 0.42, sy + ph * 0.5 - 0.175, z + 0.054), (sx + pw * 0.42, sy + ph * 0.5 - 0.155, z + 0.062), "poster-red", rot_z_deg=tilt, pivot=piv)
        for dy, lw, col in (
            (0.08, 0.36, "ink"),
            (0.00, 0.32, "ink"),
            (-0.08, 0.38, "poster-red"),
            (-0.16, 0.28, "ink"),
            (-0.23, 0.34, "ink"),
        ):
            add_box(sl, (sx - pw * 0.38, sy + dy - 0.011, z + 0.054), (sx - pw * 0.38 + lw, sy + dy + 0.011, z + 0.062), col, rot_z_deg=tilt, pivot=piv)

        # Yellow sticky note ("TAKE 7 - SMILE!") pinned at lower-right corner of the cork board
        nx, ny = cx + 0.27, cy - 0.14
        add_box(sl, (nx - 0.095, ny - 0.095, z + 0.044), (nx + 0.095, ny + 0.095, z + 0.054), "sticky", rot_z_deg=6.5)
        add_box(sl, (nx - 0.065, ny + 0.02, z + 0.052), (nx + 0.065, ny + 0.04, z + 0.058), "ink", rot_z_deg=6.5)
        add_box(sl, (nx - 0.065, ny - 0.03, z + 0.052), (nx + 0.040, ny - 0.01, z + 0.058), "poster-red", rot_z_deg=6.5)
        add_ellipsoid(sl, (nx, ny + 0.072, z + 0.058), (0.014, 0.014, 0.014), "poster-red", segs=8, rings=4)

        # Second small client memo card pinned upper-right
        mx_c, my_c = cx + 0.27, cy + 0.15
        add_box(sl, (mx_c - 0.09, my_c - 0.12, z + 0.043), (mx_c + 0.09, my_c + 0.12, z + 0.051), "paper", rot_z_deg=-4.0)
        add_box(sl, (mx_c - 0.065, my_c + 0.03, z + 0.050), (mx_c + 0.065, my_c + 0.075, z + 0.056), "poster-teal", rot_z_deg=-4.0)
        add_ellipsoid(sl, (mx_c, my_c + 0.095, z + 0.056), (0.013, 0.013, 0.013), "brass", segs=8, rings=4)

        # Crisp Bebas Neue header lettering: "JINGLE"
        title = self.room.sign(
            "setlist-title",
            "JINGLE",
            "ink",
            0.095,
            (sx, sy + ph * 0.5 - 0.095, z + 0.065),
            turn=(0.0, 0.0, tilt),
            spacing=1.14,
        )
        self.room.hotspot("setlist", sl.finish("setlist"), title)

    # --- 12. Hotspot: Wide Analog Studio Mixing Desk & Producer's Wing (`hit_keyboard`) ---
    # studio.json names node `keyboard` as "Mixing desk" with walkTo (1.8, -2.5) and references
    # last week's jingle 'Milk Is Mega' lying on the desk!

    def mixing_console(self) -> None:
        wall = self.wall
        desk = self.room.body()
        d0 = wall + 0.10  # -3.437
        d1 = wall + 0.86  # -2.677 (strictly behind z = -2.60!)

        # --- A. Main 16-Channel Analog Mixing Console Bay (x = -1.24 .. +1.04) ---
        mx0, mx1 = -1.24, 1.04
        # Sculpted angled side pedestal legs with open knee-well & rear modesty panel (NOT a raw box slab!)
        for lx0, lx1 in ((mx0 + 0.02, mx0 + 0.24), (mx1 - 0.24, mx1 - 0.02)):
            add_bevel_box(desk, (lx0, 0.0, d0 + 0.04), (lx1, 0.72, d1 - 0.06), "desk-body", bevel=0.014)
            add_bevel_box(desk, (lx0 - 0.02, 0.0, d0 + 0.02), (lx1 + 0.02, 0.06, d1 - 0.02), "iron", bevel=0.008)
        # Rear recessed cable modesty panel + brushed brass studio footrail
        add_box(desk, (mx0 + 0.22, 0.14, d0 + 0.06), (mx1 - 0.22, 0.68, d0 + 0.20), "desk-body")
        add_tube(desk, [(mx0 + 0.22, 0.16, d1 - 0.24), (mx1 - 0.22, 0.16, d1 - 0.24)], 0.016, "brass", sides=8)

        # Upper console chassis deck + sweeping walnut studio end-cheeks
        add_bevel_box(desk, (mx0, 0.68, d0), (mx1, 0.80, d1), "desk-body", bevel=0.014)
        for ex0, ex1 in ((mx0 - 0.055, mx0 + 0.015), (mx1 - 0.015, mx1 + 0.055)):
            add_bevel_box(desk, (ex0, 0.66, d0 - 0.02), (ex1, 1.06, d1 + 0.05), "desk-wood", bevel=0.014)
        # Front padded dark-leather wrist bolster running across the console
        add_bevel_box(desk, (mx0 + 0.01, 0.75, d1 - 0.02), (mx1 - 0.01, 0.84, d1 + 0.07), "desk-bolster", bevel=0.022, segs=2, smooth=True)

        # Sloped fader & EQ control bed (+12 deg tilt toward camera so every fader & knob reads clearly!)
        bed_piv = (0.5 * (mx0 + mx1), 0.80, 0.5 * (d0 + d1))
        add_bevel_box(desk, (mx0 + 0.02, 0.80, d0 + 0.14), (mx1 - 0.02, 0.86, d1 - 0.02), "desk-panel", bevel=0.008, rot_x_deg=12.0, pivot=bed_piv)
        # Subtle channel bank dividers (3 banks of channels + master bay)
        for div_x in (-0.42, 0.36):
            add_box(desk, (div_x - 0.008, 0.858, d0 + 0.16), (div_x + 0.008, 0.870, d1 - 0.04), "iron", rot_x_deg=12.0, pivot=bed_piv)

        # 14 crisp channel strips: recessed fader slots, staggered fader caps, colour-coded EQ knobs & glowing mute LEDs
        for i in range(14):
            fx = mx0 + 0.12 + i * 0.156
            # Recessed fader track slot
            add_box(desk, (fx - 0.011, 0.860, d0 + 0.42), (fx + 0.011, 0.872, d1 - 0.07), "iron", rot_x_deg=12.0, pivot=bed_piv)
            # Staggered fader cap (red on master pair i>=12, teal on vocal pair i in (5,6), cream on rest)
            f_pos = d0 + 0.46 + ((i * 37 + 2) % 6) * 0.036
            f_col = "fader-red" if i >= 12 else ("fader-teal" if i in (5, 6) else "fader-cream")
            add_bevel_box(desk, (fx - 0.026, 0.870, f_pos), (fx + 0.026, 0.902, f_pos + 0.042), f_col, bevel=0.004, rot_x_deg=12.0, pivot=bed_piv)
            # Illuminated mute / solo button above fader
            led_col = "screen-glow" if i % 3 == 0 else ("flame" if i in (5, 12, 13) else "iron-mid")
            add_box(desk, (fx - 0.016, 0.864, d0 + 0.36), (fx + 0.016, 0.878, d0 + 0.39), led_col, rot_x_deg=12.0, pivot=bed_piv)
            # Two rows of colour-coded rotary EQ / aux knobs
            for k, kz in enumerate((d0 + 0.21, d0 + 0.29)):
                k_col = "knob-gold" if (i + k) % 3 == 0 else ("fader-red" if (i + k) % 4 == 1 else "knob-dark")
                kp = _rot_pt((fx, 0.872, kz), bed_piv, rot_x_deg=12.0)
                add_lathe(desk, kp[0], kp[1], kp[2], [(0.0, 0.017), (0.020, 0.013)], k_col, axis="y", sides=8)

        # Raised angled VU Meter Bridge across the back of the main console
        add_bevel_box(desk, (mx0 + 0.01, 0.86, d0 - 0.01), (mx1 - 0.01, 1.07, d0 + 0.16), "desk-body", bevel=0.010)
        add_bevel_box(desk, (mx0 + 0.03, 1.04, d0 - 0.02), (mx1 - 0.03, 1.09, d0 + 0.17), "desk-wood", bevel=0.006)
        # 8 glowing warm amber analog VU meters with dark needle ticks + teal peak LED strips!
        for i in range(8):
            vx = mx0 + 0.24 + i * 0.255
            add_box(desk, (vx - 0.095, 0.91, d0 + 0.155), (vx + 0.095, 1.02, d0 + 0.168), "iron")
            add_box(desk, (vx - 0.082, 0.922, d0 + 0.162), (vx + 0.082, 1.008, d0 + 0.174), "lamp-amber")
            # Needle line angled uniquely per meter
            add_box(desk, (vx - 0.006, 0.928, d0 + 0.172), (vx + 0.006, 0.996, d0 + 0.179), "ink", rot_z_deg=-28.0 + (i * 19 % 50))
            # Teal peak LED indicator dot beside each meter
            add_box(desk, (vx + 0.098, 0.955, d0 + 0.160), (vx + 0.118, 0.985, d0 + 0.172), "screen-glow" if i % 2 == 0 else "flame")

        # Twin Classic Near-Field Reference Monitors perched on isolation foam pads on the meter bridge!
        for sx, myaw in ((mx0 + 0.14, 14.0), (mx1 - 0.14, -14.0)):
            mpiv = (sx, 1.09, d0 + 0.10)
            # Angled acoustic isolation foam pad
            add_bevel_box(desk, (sx - 0.16, 1.09, d0 - 0.02), (sx + 0.16, 1.13, d0 + 0.24), "foam-base", bevel=0.005, rot_y_deg=myaw, pivot=mpiv)
            # Crisp matte-black studio monitor enclosure
            add_bevel_box(desk, (sx - 0.16, 1.13, d0 - 0.02), (sx + 0.16, 1.50, d0 + 0.24), "speaker-cab", bevel=0.016, rot_y_deg=myaw, pivot=mpiv)
            # Signature white reference woofer cone (classic studio NS-10 silhouette!) + dark dust cap
            wp = _rot_pt((sx, 1.25, d0 + 0.242), mpiv, rot_y_deg=myaw)
            add_lathe(desk, wp[0], wp[1], wp[2], [(0.0, 0.098), (0.007, 0.086), (0.012, 0.032)], "monitor-cone", axis="z", sides=14, rot_y_deg=myaw, pivot=wp)
            add_lathe(desk, wp[0], wp[1], wp[2] + 0.011, [(0.0, 0.030), (0.008, 0.0)], "iron", axis="z", sides=10, rot_y_deg=myaw, pivot=wp)
            # Upper dome tweeter + tiny green power LED
            tp = _rot_pt((sx, 1.41, d0 + 0.242), mpiv, rot_y_deg=myaw)
            add_lathe(desk, tp[0], tp[1], tp[2], [(0.0, 0.042), (0.008, 0.026), (0.014, 0.0)], "chrome", axis="z", sides=10, rot_y_deg=myaw, pivot=tp)
            lp = _rot_pt((sx + 0.10, 1.44, d0 + 0.244), mpiv, rot_y_deg=myaw)
            add_ellipsoid(desk, lp, (0.010, 0.010, 0.010), "screen-glow", segs=6, rings=3)

        # --- B. Connected Right Producer's Wing & Outboard Sidecar (x = +1.09 .. +2.32, flush with cheek, at walkTo x=1.8!) ---
        wx0, wx1 = 1.09, 2.32
        # Matching walnut desktop & right leg frame
        add_bevel_box(desk, (wx1 - 0.18, 0.0, d0 + 0.04), (wx1 - 0.02, 0.74, d1 - 0.06), "desk-body", bevel=0.012)
        add_bevel_box(desk, (wx1 - 0.20, 0.0, d0 + 0.02), (wx1, 0.06, d1 - 0.02), "iron", bevel=0.008)
        add_bevel_box(desk, (wx0, 0.72, d0), (wx1 + 0.02, 0.79, d1), "desk-wood", bevel=0.012)
        add_box(desk, (wx0, 0.14, d0 + 0.06), (wx1 - 0.18, 0.72, d0 + 0.18), "desk-body")

        # Sloped 19-inch Studio Outboard Effects & Tape Rack on left half of wing (x = 1.13 .. 1.67)
        rx0, rx1 = 1.13, 1.67
        add_bevel_box(desk, (rx0, 0.79, d0 + 0.02), (rx1, 1.18, d0 + 0.34), "desk-wood", bevel=0.010)
        add_bevel_box(desk, (rx0 + 0.025, 0.81, d0 + 0.04), (rx1 - 0.025, 1.15, d0 + 0.35), "desk-body", bevel=0.006)
        # Rack Unit 1 (top): Glowing teal DAW / waveform monitor display
        add_box(desk, (rx0 + 0.055, 1.01, d0 + 0.345), (rx1 - 0.055, 1.12, d0 + 0.360), "screen-glow")
        add_box(desk, (rx0 + 0.08, 1.055, d0 + 0.358), (rx1 - 0.08, 1.072, d0 + 0.365), "ink")
        # Rack Unit 2 (middle): Vintage tube compressor with two amber dials & brass rotary knobs
        for dx_v in (rx0 + 0.14, rx0 + 0.28):
            add_box(desk, (dx_v - 0.05, 0.90, d0 + 0.346), (dx_v + 0.05, 0.97, d0 + 0.360), "lamp-amber")
        for kx_r in (rx0 + 0.39, rx0 + 0.46):
            add_lathe(desk, kx_r, 0.935, d0 + 0.350, [(0.0, 0.020), (0.018, 0.015)], "knob-gold", axis="z", sides=8)
        # Rack Unit 3 (bottom): Patchbay strip with chrome jacks
        for i in range(7):
            add_disc(desk, rx0 + 0.08 + i * 0.062, 0.845, d0 + 0.350, 0.012, 0.010, "chrome", normal_axis="+z", sides=8)

        # Compact studio MIDI synth controller tucked neatly at back-right of wing (x = 1.70 .. 2.26, z = d0+0.04..d0+0.34)
        kx0, kx1 = 1.70, 2.26
        add_bevel_box(desk, (kx0, 0.79, d0 + 0.04), (kx1, 0.86, d0 + 0.34), "desk-body", bevel=0.008)
        add_box(desk, (kx0 + 0.03, 0.855, d0 + 0.16), (kx1 - 0.03, 0.885, d0 + 0.32), "fader-cream")
        for i in range(10):
            if (i % 7) in (0, 1, 3, 4, 5):
                bx = kx0 + 0.06 + i * 0.048
                add_box(desk, (bx - 0.012, 0.882, d0 + 0.165), (bx + 0.012, 0.904, d0 + 0.26), "iron")
        add_box(desk, (kx0 + 0.18, 0.860, d0 + 0.07), (kx0 + 0.36, 0.875, d0 + 0.13), "screen-glow")

        # --- LAST WEEK'S JINGLE SHEET ('Milk Is Mega') & STUDIO MUG right on the producer's wing! ---
        # Positioned right at x = 1.82, z = d1 - 0.22 (directly in front of walkTo (1.8, -2.5)!)
        px, pz = 1.82, d1 - 0.22
        add_box(desk, (px - 0.17, 0.792, pz - 0.13), (px + 0.17, 0.802, pz + 0.13), "paper-cream", rot_y_deg=-8.0)
        add_box(desk, (px - 0.13, 0.800, pz - 0.09), (px + 0.11, 0.806, pz - 0.06), "poster-red", rot_y_deg=-8.0, pivot=(px, 0.80, pz))
        for lz_o in (-0.02, 0.03, 0.08):
            add_box(desk, (px - 0.13, 0.800, pz + lz_o), (px + 0.09, 0.806, pz + lz_o + 0.018), "ink", rot_y_deg=-8.0, pivot=(px, 0.80, pz))
        # Yellow pencil resting beside the jingle sheet
        add_tube(desk, [(px + 0.14, 0.804, pz - 0.08), (px + 0.22, 0.804, pz + 0.09)], 0.006, "sticky", sides=6)
        # Cold tea/coffee mug sitting beside the sheet (echoing Paws's "long enough for the tea to go cold"!)
        mgx, mgz = 2.16, d1 - 0.18
        add_lathe(desk, mgx, 0.79, mgz, [(0.0, 0.044), (0.095, 0.048), (0.098, 0.040)], "mug", sides=12)
        add_lathe(desk, mgx, 0.865, mgz, [(0.0, 0.038), (0.010, 0.038)], "coffee", sides=10)
        add_tube(desk, [(mgx + 0.044, 0.865, mgz), (mgx + 0.072, 0.855, mgz), (mgx + 0.072, 0.818, mgz), (mgx + 0.044, 0.812, mgz)], 0.008, "mug", sides=6)
        # Compact producer's gooseneck talkback mic perched at front-left of the wing
        tbx, tbz = 1.24, d1 - 0.16
        add_lathe(desk, tbx, 0.79, tbz, [(0.0, 0.046), (0.022, 0.036)], "iron", sides=10)
        add_tube(desk, [(tbx, 0.81, tbz), (tbx - 0.02, 0.96, tbz + 0.03), (tbx - 0.08, 1.03, tbz + 0.07)], 0.008, "iron-mid", sides=6)
        add_ellipsoid(desk, (tbx - 0.095, 1.035, tbz + 0.08), (0.022, 0.022, 0.022), "foam-base", segs=8, rings=4)

        self.room.hotspot("keyboard", desk.finish("mixing-desk"))

    # --- 13. Hotspot: Mid-Century Tufted Oxblood Studio Client Sofa (`hit_sofa`, `seat_sofa`) ---

    def client_sofa(self) -> None:
        wall = self.wall
        sf = self.room.body()
        # Tucked neatly in the back-right corner (x ≈ 2.94..4.52, z ≈ -3.32..-2.28),
        # completely clear of the walkable polygon & Colonel at (1.6, -1.9)!
        cx, cz = 3.74, wall + 0.68  # z ≈ -2.86
        yaw = -18.0
        piv = (cx, 0.0, cz)
        w, d = 1.62, 0.82
        hw, hd = w * 0.5, d * 0.5
        leg_h = 0.15
        base_top = 0.30
        seat_y = 0.45

        def rp(x: float, y: float, z: float) -> Point:
            return _rot_pt((x, y, z), piv, rot_y_deg=yaw)

        # Tapered walnut legs with brass ferrules
        for sx in (-hw + 0.11, hw - 0.11):
            for sz in (-hd + 0.11, hd - 0.11):
                p_bot = rp(cx + sx * 1.04, 0.0, cz + sz * 1.05)
                p_mid = rp(cx + sx * 1.02, 0.045, cz + sz * 1.03)
                p_top = rp(cx + sx, leg_h + 0.02, cz + sz)
                add_tube(sf, [p_bot, p_mid], [0.020, 0.024], "brass", sides=8)
                add_tube(sf, [p_mid, p_top], [0.024, 0.034], "wood-walnut", sides=8)

        # Exposed walnut plinth rail + upholstered base deck
        add_bevel_box(sf, (cx - hw + 0.03, leg_h - 0.01, cz - hd + 0.03), (cx + hw - 0.03, leg_h + 0.05, cz + hd - 0.02), "wood-walnut", bevel=0.008, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(sf, (cx - hw + 0.02, leg_h + 0.04, cz - hd + 0.02), (cx + hw - 0.02, base_top, cz + hd - 0.01), "sofa-shade", bevel=0.016, rot_y_deg=yaw, pivot=piv)

        # Sculpted high-back frame shell
        add_bevel_box(sf, (cx - hw + 0.02, base_top - 0.02, cz - hd), (cx + hw - 0.02, 0.90, cz - hd + 0.22), "sofa", bevel=0.030, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)

        # Two plump bevelled seat cushions
        add_bevel_box(sf, (cx - hw + 0.17, base_top - 0.01, cz - hd + 0.18), (cx - 0.01, seat_y + 0.01, cz + hd + 0.02), "sofa-cushion", bevel=0.036, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(sf, (cx + 0.01, base_top - 0.01, cz - hd + 0.18), (cx + hw - 0.17, seat_y + 0.005, cz + hd + 0.02), "sofa-worn", bevel=0.036, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)

        # Two quilted button-tufted backrest cushions with brass buttons
        for bx0, bx1, col_b in ((cx - hw + 0.18, cx - 0.02, "sofa-worn"), (cx + 0.02, cx + hw - 0.18, "sofa-cushion")):
            add_bevel_box(sf, (bx0, seat_y - 0.02, cz - hd + 0.16), (bx1, 0.92, cz - hd + 0.36), col_b, bevel=0.040, segs=2, smooth=True, rot_x_deg=-10.0, rot_y_deg=yaw, pivot=piv)
            bm_x = 0.5 * (bx0 + bx1)
            for tx in (bm_x - 0.14, bm_x + 0.14):
                tp = rp(tx, 0.69, cz - hd + 0.35)
                add_ellipsoid(sf, tp, (0.017, 0.017, 0.012), "brass", segs=8, rings=4)

        # Sculpted rounded armrests with walnut front trim panels
        for ax0, ax1, part in ((cx - hw, cx - hw + 0.19, "sofa"), (cx + hw - 0.19, cx + hw, "sofa-shade")):
            add_bevel_box(sf, (ax0, base_top - 0.04, cz - hd + 0.02), (ax1, 0.66, cz + hd), part, bevel=0.036, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
            add_bevel_box(sf, (ax0 + 0.03, base_top, cz + hd - 0.01), (ax1 - 0.03, 0.60, cz + hd + 0.018), "wood-walnut", bevel=0.006, rot_y_deg=yaw, pivot=piv)

        # Cozy ochre & spray-teal striped throw cushion nestled in the right corner
        add_bevel_box(
            sf,
            (cx + hw - 0.52, seat_y + 0.01, cz - hd + 0.34),
            (cx + hw - 0.20, seat_y + 0.30, cz - hd + 0.52),
            "pillow-ochre",
            bevel=0.042,
            segs=2,
            smooth=True,
            rot_x_deg=-12.0,
            rot_z_deg=-14.0,
            rot_y_deg=yaw,
            pivot=piv,
        )
        add_box(
            sf,
            (cx + hw - 0.48, seat_y + 0.12, cz - hd + 0.49),
            (cx + hw - 0.24, seat_y + 0.20, cz - hd + 0.535),
            "pillow-teal",
            rot_x_deg=-12.0,
            rot_z_deg=-14.0,
            rot_y_deg=yaw,
            pivot=piv,
        )

        # `seat_sofa` empty at front-centre edge of seat cushion, facing forward-left into the room
        seat_pt = rp(cx, seat_y + 0.01, cz + hd + 0.01)
        self.room.seat("sofa", seat_pt, facing=yaw, kind="bench")
        self.room.hotspot("sofa", sf.finish("sofa"))


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("studio", COLOURS)
    # Add transparent acoustic glass materials for the vocal booth window (glTF alphaMode: BLEND)
    room.materials["booth-glass"] = material("booth-glass", "#9FD8CF", alpha=0.08)
    room.materials["booth-glint"] = material("booth-glint", "#E8E4DC", alpha=0.11)
    studio = Studio(room)
    studio.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
