"""The Punland Bowl's backstage (`scene/backstage`): the stadium green room where Paws and the
band gather before heading up the tunnel to play for ninety thousand fans (Act 4).

Layout (in metres, fixed 1280 x 640 view through `cam_main`, floor at y = 0):
- Far-left back wall: crew stage-call intercom box and brushed-steel backstage pass rack with
  hanging ALL ACCESS lanyards.
- Left back wall (`hit_door`, `leaf_door`, `spawn_door`): heavy stadium steel acoustic stage door
  leading up the tunnel to the Bowl, with push-bar, warm-glowing wired vision window, glowing
  stadium tunnel beyond when swung open, illuminated "STAGE" marquee lightbox, red "STAGE CALL"
  cue beacon and ribbed rubber tunnel mat.
- Left-center back wall (`hit_amps`, `hit_setlist`): stencilled touring flight cases on casters
  with extruded aluminium edging, ball corners, butterfly latches, boutique tube amp head and
  open-lid combo cab with a draped VIP laminate; above them, tonight's gaffer-taped "SETLIST"
  flanked by a framed Punland Bowl SOLD OUT poster and run-of-show clipboard.
- Center back wall: three Hollywood bulb-ringed dressing mirrors (42 glowing bulbs in brass
  sockets, bevelled walnut/ebony frames, diagonal glass sheen) under a framed "THE PUNLAND BOWL"
  header plaque, over a 3-bay walnut vanity counter with tucked backstage stools, power sockets,
  towels, mugs, water bottles, gaffer roll and a dangling ALL ACCESS pass.
- Right-center back wall (`hit_keyboard`): stadium stage keyboard on a heavy-duty stand with
  white/black keys, glowing teal OLED display, chord sheet and floor sustain pedal, under framed
  Gold & Platinum disc plaques.
- Right corner (`hit_sofa`, `seat_sofa` with `kind: "bench"`): plush tufted oxblood Chesterfield
  green-room sofa with walnut bun feet, brass stud trim and ochre/teal throw pillow, under framed
  stadium art and a warm brass sconce.
- Middle floor (x -2.5..2.5, z -2.6..-1.0): polished stadium concrete slabs with a flat wine-red
  and gold backstage rug so Paws and all eight band members stand unobstructed, plus a stage snake
  cable, power distro box, yellow-and-charcoal cable ramp and gaffer strips behind z = -2.66.
- Overhead & closed set: stadium steel box-truss with work-light cans and conduit runs; dressed
  left wall, right return wall (with hospitality catering sideboard and tour posters) and front
  wall (with venue directory board, clock and touring cases) so close-ups and `reverse.png` hold
  with zero void.

    blender -b --factory-startup --python art/blender/backstage.py -- \\
        --out frontend/public/models/scenes/backstage.glb \\
        [--previews docs/screenshots/blender/backstage]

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

# Indie-dusk stadium backstage palette (docs/design/STYLE.md).
# Glow materials (`bulb`, `stage-glow`, `screen-glow`, `flame`, `lamp-amber`) match
# frontend/src/presentation/three3d/look.ts and art/blender/lib/preview.py.
COLOURS = {
    # Polished stadium concrete slabs & expansion seams
    "concrete": "#3C3B45",
    "concrete-alt": "#35343E",
    "concrete-seam": "#26252E",
    "mat-rubber": "#2A2932",
    "mat-rib": "#3A3944",
    # Plush backstage green-room rug
    "rug-base": "#5A2F36",
    "rug-worn": "#6A3A42",
    "rug-border": "#C99A54",
    "rug-accent": "#5FA39A",
    "rug-dark": "#3E2026",
    "rug-fringe": "#D9CDB4",
    # Stadium blockwork walls, pilasters, dado rail, skirting & steel box-truss
    "wall": "#313545",
    "wall-side": "#292D3B",
    "wall-panel": "#3A3F52",
    "pilaster": "#242733",
    "dado": "#2A1C1A",
    "skirting": "#1E1F26",
    "truss": "#464957",
    "truss-dark": "#2B2D36",
    "conduit": "#565866",
    # Heavy acoustic steel stage tunnel door
    "door-frame": "#1E2028",
    "door-steel": "#2D3240",
    "door-rib": "#232733",
    "door-trim": "#3B4152",
    "hazard-yellow": "#C99A54",
    "stage-glow": "#FFD894",  # self-lit glow: stadium light through door vision glass & open tunnel
    # Metals, hardware, cables & gaffer tape
    "iron": "#1C1D22",
    "iron-mid": "#34363F",
    "chrome": "#A9A6B2",
    "aluminium": "#B6B4C0",
    "brass": "#C9A86A",
    "brass-dark": "#8F703E",
    "sign-gold": "#E3C58A",
    "cord": "#18181E",
    "gaffer": "#9A98A4",
    "power-box": "#D9CDB4",
    # Flight cases & touring amps
    "case": "#1D1E25",
    "case-panel": "#262730",
    "amp-tolex": "#1E1E24",
    "amp-tweed": "#755F46",
    "amp-grille": "#4A464E",
    "amp-grille-warm": "#64594B",
    "amp-piping": "#D9CDB4",
    "knob": "#E3C58A",
    "flame": "#C8483B",  # self-lit glow: amp pilot jewel, STAGE CALL beacon, power switch
    "strap-red": "#C8483B",
    # Dressing counter, walnut cabinetry, terrazzo top, Hollywood mirrors & vanity stools
    "walnut": "#4A3329",
    "walnut-dark": "#33221B",
    "walnut-mid": "#5E4133",
    "counter-top": "#D9CDB4",
    "counter-edge": "#C2B59C",
    "mirror-frame": "#2A1C1A",
    "mirror-glass": "#4E5D75",
    "mirror-sheen": "#6B7C96",
    "mirror-bright": "#93A4BE",
    "stool-red": "#7A3638",
    "stool-ochre": "#B88A48",
    "stool-teal": "#467670",
    # Backstage props, towels, bottles, passes & posters
    "towel": "#E8E4DC",
    "towel-stripe": "#C8483B",
    "bottle": "#7EA3A8",
    "bottle-cap": "#5FA39A",
    "pass-teal": "#5FA39A",
    "pass-gold": "#E3C58A",
    "pass-red": "#C8483B",
    "paper": "#D9CDB4",
    "paper-cream": "#E8E4DC",
    "tape": "#C9B996",
    "ink": "#2A1C1A",
    "poster-red": "#C8483B",
    "poster-violet": "#8A7FA8",
    "poster-teal": "#5FA39A",
    "poster-blue": "#364663",
    "vinyl-gold": "#D4AE5E",
    "vinyl-plat": "#B8BCC8",
    # Touring stage keyboard
    "kb-body": "#24252C",
    "kb-cheek": "#6E4038",
    "kb-white": "#E8E4DC",
    "kb-black": "#1C1D22",
    "screen-glow": "#5FA39A",  # self-lit glow: keyboard OLED & intercom status LED
    # Plush oxblood Chesterfield green-room sofa
    "sofa": "#6A3534",
    "sofa-shade": "#522727",
    "sofa-cushion": "#7B413F",
    "sofa-highlight": "#8C4D4A",
    "sofa-wood": "#33221B",
    "pillow-ochre": "#C99A54",
    "pillow-teal": "#4E827C",
    # Warm Hollywood bulbs & sconces
    "bulb": "#FFE3A0",  # self-lit glow: vanity mirror bulbs, sconces, marquee bulbs
    "lamp-amber": "#E8B566",  # self-lit glow: warm backstage sconce & light pools
}

# Left outer wall sits well past Room.sides(wall) so its cast shadow falls off-screen left.
WALL_LEFT = -9.6
# Visible right return wall creating the stadium green-room corner.
RIGHT_CORNER = 4.65
WALL_TOP = 5.0
WALL_TALL = 6.6
SKIRTING_Y = 0.16
DADO_Y = 1.04
TRUSS_Y = 3.34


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
) -> None:
    """Revolves `(offset_along_axis, radius)` pairs around `axis` ('x', 'y', or 'z')."""
    bm = body.bm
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
                blender(tuple(p + (u * math.cos(2.0 * math.pi * k / sides) + v * math.sin(2.0 * math.pi * k / sides)) * r))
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


def add_quad_z(
    body: Body,
    pts_xy: Sequence[tuple[float, float]],
    z: float,
    part: str,
    facing: Point = (0.0, 0.0, 1.0),
) -> None:
    body.plate([(x, y, z) for x, y in pts_xy], part, facing)


def add_flight_case(
    body: Body,
    lo: Point,
    hi: Point,
    *,
    rot_y_deg: float = 0.0,
    pivot: Point | None = None,
    casters: bool = True,
    latches: int = 2,
    stickers: bool = True,
) -> None:
    """Heavy-duty stadium touring flight case with extruded aluminium trim, ball corners,
    recessed butterfly latches, side spring handles and optional caster wheels."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
    piv = pivot if pivot is not None else (cx, 0.0, cz)
    caster_h = 0.065 if casters else 0.0
    cy0 = y0 + caster_h
    lid_y = y1 - min(0.14, 0.24 * (y1 - cy0))

    if casters:
        for wx in (x0 + 0.09, x1 - 0.09):
            for wz in (z0 + 0.08, z1 - 0.08):
                wp = _rot_pt((wx, 0.0, wz), piv, rot_y_deg=rot_y_deg)
                add_bevel_box(body, (wx - 0.032, cy0 - 0.018, wz - 0.032), (wx + 0.032, cy0 + 0.004, wz + 0.032), "aluminium", bevel=0.004, rot_y_deg=rot_y_deg, pivot=piv)
                add_lathe(body, wp[0], 0.026, wp[2], [(-0.016, 0.026), (0.016, 0.026)], "iron", axis="x", sides=10)

    # Main black laminated birch shell + slightly recessed front panel
    add_bevel_box(body, (x0, cy0, z0), (x1, y1, z1), "case", bevel=0.010, rot_y_deg=rot_y_deg, pivot=piv)
    add_box(body, (x0 + 0.035, cy0 + 0.035, z1 - 0.002), (x1 - 0.035, lid_y - 0.02, z1 + 0.006), "case-panel", rot_y_deg=rot_y_deg, pivot=piv)

    # Extruded aluminium edge rails along front vertical edges, lid seam & top/bottom lips
    t = 0.024
    for ex in (x0, x1 - t):
        add_box(body, (ex - 0.004, cy0, z1 - t), (ex + t + 0.004, y1, z1 + 0.008), "aluminium", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (ex - 0.004, cy0, z0 - 0.006), (ex + t + 0.004, y1, z0 + t), "aluminium", rot_y_deg=rot_y_deg, pivot=piv)
    for ey in (cy0, lid_y - 0.010, y1 - t):
        add_box(body, (x0 - 0.004, ey, z1 - t), (x1 + 0.004, ey + t * 0.85, z1 + 0.009), "aluminium", rot_y_deg=rot_y_deg, pivot=piv)
    # Top side aluminium rails
    for ez in (z0, z1 - t):
        add_box(body, (x0, y1 - t, ez - 0.004), (x1, y1 + 0.006, ez + t + 0.004), "aluminium", rot_y_deg=rot_y_deg, pivot=piv)
    for ex in (x0, x1 - t):
        add_box(body, (ex - 0.004, y1 - t, z0), (ex + t + 0.004, y1 + 0.006, z1), "aluminium", rot_y_deg=rot_y_deg, pivot=piv)

    # Heavy steel ball corners on all four front corners
    for bx in (x0 + 0.006, x1 - 0.006):
        for by in (cy0 + 0.008, y1 - 0.008):
            bp = _rot_pt((bx, by, z1 + 0.004), piv, rot_y_deg=rot_y_deg)
            add_ellipsoid(body, bp, (0.028, 0.028, 0.028), "chrome", segs=8, rings=4)

    # Recessed chrome butterfly latches straddling the lid seam
    span = (x1 - x0) - 0.22
    for i in range(latches):
        u = 0.5 if latches == 1 else i / (latches - 1)
        lx = x0 + 0.11 + u * max(0.05, span)
        add_bevel_box(body, (lx - 0.036, lid_y - 0.048, z1 + 0.004), (lx + 0.036, lid_y + 0.048, z1 + 0.018), "chrome", bevel=0.004, rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (lx - 0.022, lid_y - 0.028, z1 + 0.016), (lx + 0.022, lid_y + 0.028, z1 + 0.024), "iron", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (lx - 0.014, lid_y - 0.006, z1 + 0.022), (lx + 0.014, lid_y + 0.006, z1 + 0.030), "brass", rot_y_deg=rot_y_deg, pivot=piv)

    # Recessed spring handle on left/right side face
    hy = 0.5 * (cy0 + lid_y)
    for sx, side_out in ((x0 - 0.008, -1.0), (x1 + 0.008, 1.0)):
        add_box(body, (sx - 0.008, hy - 0.045, cz - 0.065), (sx + 0.008, hy + 0.045, cz + 0.065), "chrome", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (sx + side_out * 0.006, hy - 0.012, cz - 0.050), (sx + side_out * 0.020, hy + 0.012, cz + 0.050), "iron", rot_y_deg=rot_y_deg, pivot=piv)

    # Tour route stickers tucked cleanly near the lid corners (clear of front stencil)
    if stickers and (x1 - x0) > 0.50:
        add_box(body, (x1 - 0.19, cy0 + 0.05, z1 + 0.006), (x1 - 0.07, cy0 + 0.13, z1 + 0.012), "poster-red", rot_y_deg=rot_y_deg, rot_z_deg=-6.0, pivot=piv)
        add_box(body, (x0 + 0.07, lid_y + 0.02, z1 + 0.006), (x0 + 0.18, y1 - 0.035, z1 + 0.012), "pass-teal", rot_y_deg=rot_y_deg, rot_z_deg=4.0, pivot=piv)


def add_lanyard_pass(
    body: Body,
    hook: Point,
    card_part: str,
    *,
    drop: float = 0.24,
    z_out: float = 0.018,
    tilt_deg: float = 0.0,
) -> None:
    """Hanging laminated ALL ACCESS backstage pass suspended on a woven lanyard loop."""
    hx, hy, hz = hook
    card_y = hy - drop
    # Woven V-strap lanyard from hook down to brass clip
    add_tube(body, [(hx, hy, hz), (hx - 0.028, hy - drop * 0.45, hz + z_out * 0.7), (hx, card_y + 0.055, hz + z_out)], 0.006, card_part, sides=6)
    add_tube(body, [(hx, hy, hz), (hx + 0.028, hy - drop * 0.45, hz + z_out * 0.7), (hx, card_y + 0.055, hz + z_out)], 0.006, card_part, sides=6)
    # Brass bulldog clip
    add_bevel_box(body, (hx - 0.012, card_y + 0.044, hz + z_out - 0.006), (hx + 0.012, card_y + 0.068, hz + z_out + 0.008), "brass", bevel=0.002)
    # Laminated pass card with cream header band & dark barcode stripe
    piv = (hx, card_y, hz + z_out)
    add_bevel_box(body, (hx - 0.044, card_y - 0.062, hz + z_out - 0.006), (hx + 0.044, card_y + 0.048, hz + z_out + 0.006), card_part, bevel=0.003, rot_z_deg=tilt_deg, pivot=piv)
    add_box(body, (hx - 0.036, card_y + 0.012, hz + z_out + 0.005), (hx + 0.036, card_y + 0.038, hz + z_out + 0.010), "paper-cream", rot_z_deg=tilt_deg, pivot=piv)
    add_box(body, (hx - 0.030, card_y - 0.042, hz + z_out + 0.005), (hx + 0.030, card_y - 0.024, hz + z_out + 0.010), "ink", rot_z_deg=tilt_deg, pivot=piv)


def add_gold_record_plaque(body: Body, cx: float, cy: float, z: float, vinyl_part: str, label_part: str) -> None:
    """Framed Gold or Platinum record award plaque on the green-room wall."""
    hw, hh = 0.26, 0.32
    add_bevel_box(body, (cx - hw, cy - hh, z), (cx + hw, cy + hh, z + 0.028), "mirror-frame", bevel=0.006)
    add_box(body, (cx - hw + 0.026, cy - hh + 0.026, z + 0.024), (cx + hw - 0.026, cy + hh - 0.026, z + 0.034), "iron")
    # Gleaming gold/platinum LP disc
    add_lathe(body, cx, cy + 0.055, z + 0.034, [(0.0, 0.165), (0.010, 0.162)], vinyl_part, axis="z", sides=20, smooth=False)
    add_lathe(body, cx, cy + 0.055, z + 0.044, [(0.0, 0.058), (0.005, 0.056)], label_part, axis="z", sides=14, smooth=False)
    add_lathe(body, cx, cy + 0.055, z + 0.049, [(0.0, 0.012), (0.004, 0.012)], "iron", axis="z", sides=8, smooth=False)
    # Engraved brass dedication plate below disc
    add_bevel_box(body, (cx - 0.13, cy - hh + 0.065, z + 0.034), (cx + 0.13, cy - hh + 0.145, z + 0.044), "brass", bevel=0.003)
    add_box(body, (cx - 0.09, cy - hh + 0.112, z + 0.043), (cx + 0.09, cy - hh + 0.124, z + 0.048), "ink")
    add_box(body, (cx - 0.06, cy - hh + 0.088, z + 0.043), (cx + 0.06, cy - hh + 0.098, z + 0.048), "ink")


def add_wall_sconce(body: Body, cx: float, cy: float, z: float, *, normal_axis: str = "+z") -> None:
    """Art-deco brass backstage wall sconce with glowing frosted glass shade."""
    if normal_axis == "+z":
        add_bevel_box(body, (cx - 0.055, cy - 0.11, z), (cx + 0.055, cy + 0.11, z + 0.024), "brass-dark", bevel=0.004)
        add_tube(body, [(cx, cy - 0.02, z + 0.022), (cx, cy - 0.02, z + 0.095), (cx, cy + 0.03, z + 0.095)], 0.010, "brass", sides=8)
        add_lathe(body, cx, cy + 0.03, z + 0.095, [(0.0, 0.032), (0.02, 0.038), (0.14, 0.064), (0.16, 0.058)], "bulb", axis="y", sides=12)
        add_lathe(body, cx, cy + 0.19, z + 0.095, [(0.0, 0.062), (0.014, 0.058)], "brass", axis="y", sides=12)
    elif normal_axis == "-z":
        # Mounted on front wall facing -Z (seen in reverse.png)
        add_bevel_box(body, (cx - 0.055, cy - 0.11, z - 0.024), (cx + 0.055, cy + 0.11, z), "brass-dark", bevel=0.004)
        add_tube(body, [(cx, cy - 0.02, z - 0.022), (cx, cy - 0.02, z - 0.095), (cx, cy + 0.03, z - 0.095)], 0.010, "brass", sides=8)
        add_lathe(body, cx, cy + 0.03, z - 0.095, [(0.0, 0.032), (0.02, 0.038), (0.14, 0.064), (0.16, 0.058)], "bulb", axis="y", sides=12)
        add_lathe(body, cx, cy + 0.19, z - 0.095, [(0.0, 0.062), (0.014, 0.058)], "brass", axis="y", sides=12)
    elif normal_axis == "+x":
        # Mounted on left wall facing +X
        x = cx
        add_bevel_box(body, (x, cy - 0.11, z - 0.055), (x + 0.024, cy + 0.11, z + 0.055), "brass-dark", bevel=0.004)
        add_tube(body, [(x + 0.022, cy - 0.02, z), (x + 0.095, cy - 0.02, z), (x + 0.095, cy + 0.03, z)], 0.010, "brass", sides=8)
        add_lathe(body, x + 0.095, cy + 0.03, z, [(0.0, 0.032), (0.02, 0.038), (0.14, 0.064), (0.16, 0.058)], "bulb", axis="y", sides=12)
        add_lathe(body, x + 0.095, cy + 0.19, z, [(0.0, 0.062), (0.014, 0.058)], "brass", axis="y", sides=12)
    elif normal_axis == "-x":
        # Mounted on right return wall facing -X
        x = cx
        add_bevel_box(body, (x - 0.024, cy - 0.11, z - 0.055), (x, cy + 0.11, z + 0.055), "brass-dark", bevel=0.004)
        add_tube(body, [(x - 0.022, cy - 0.02, z), (x - 0.095, cy - 0.02, z), (x - 0.095, cy + 0.03, z)], 0.010, "brass", sides=8)
        add_lathe(body, x - 0.095, cy + 0.03, z, [(0.0, 0.032), (0.02, 0.038), (0.14, 0.064), (0.16, 0.058)], "bulb", axis="y", sides=12)
        add_lathe(body, x - 0.095, cy + 0.19, z, [(0.0, 0.062), (0.014, 0.058)], "brass", axis="y", sides=12)


# ---------------------------------------------------------------------------
# Main scene class
# ---------------------------------------------------------------------------


class Backstage:
    """The Punland Bowl backstage green room: closed-set shell, hero Hollywood vanity counter
    and bulb-ringed mirrors, stage tunnel door, touring gear, setlist, keyboard and plush sofa."""

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)  # ~ -3.537 m (matches room layout)
        self.body = room.body()

    def build_all(self) -> None:
        self.ground()
        self.shell_and_walls()
        self.overhead_truss_and_lights()
        self.intercom_and_pass_rack()
        self.dressing_counter_and_mirrors()
        self.wall_decor()
        self.cables_and_ramp()
        self.right_wall_catering()
        self.body.finish("backstage-shell")

        self.stage_door()
        self.touring_amps_and_cases()
        self.wall_setlist()
        self.stage_keyboard()
        self.chesterfield_sofa()

    # --- 1. Polished stadium concrete floor, tunnel mat & plush green-room rug ---

    def ground(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        # Flat contract `floor` at y = 0, front edge at FRONT (0.015 <= 0.02)
        room.floor([(WALL_LEFT, wall), (RIGHT_CORNER, wall), (RIGHT_CORNER, FRONT), (WALL_LEFT, FRONT)], "concrete")
        # Floor continuation forward toward front wall (for reverse.png & close-ups)
        body.plate(
            [
                (WALL_LEFT, 0.0, FRONT),
                (RIGHT_CORNER, 0.0, FRONT),
                (RIGHT_CORNER, 0.0, room.front + 0.1),
                (WALL_LEFT, 0.0, room.front + 0.1),
            ],
            "concrete",
            UP,
        )

        # Large poured stadium concrete floor slabs with crisp expansion joints
        slab_w, slab_d = 1.48, 1.12
        z, row = wall, 0
        z_max = room.front - 0.04
        x_max = RIGHT_CORNER - 0.02
        while z < z_max:
            z_next = min(z + slab_d, z_max)
            x, col = WALL_LEFT + 0.04, 0
            while x < x_max:
                x_next = min(x + slab_w, x_max)
                if (row + col) % 2 == 1:
                    body.plate(
                        [
                            (x + 0.012, 0.0012, z + 0.012),
                            (x_next - 0.012, 0.0012, z + 0.012),
                            (x_next - 0.012, 0.0012, z_next - 0.012),
                            (x + 0.012, 0.0012, z_next - 0.012),
                        ],
                        "concrete-alt",
                        UP,
                    )
                if x_next < x_max - 0.04:
                    body.plate(
                        [
                            (x_next - 0.009, 0.0020, z),
                            (x_next + 0.009, 0.0020, z),
                            (x_next + 0.009, 0.0020, z_next),
                            (x_next - 0.009, 0.0020, z_next),
                        ],
                        "concrete-seam",
                        UP,
                    )
                x = x_next
                col += 1
            body.plate(
                [
                    (WALL_LEFT + 0.04, 0.0020, z_next - 0.009),
                    (x_max, 0.0020, z_next - 0.009),
                    (x_max, 0.0020, z_next + 0.009),
                    (WALL_LEFT + 0.04, 0.0020, z_next + 0.009),
                ],
                "concrete-seam",
                UP,
            )
            z = z_next
            row += 1

        # Heavy ribbed rubber safety mat inside the stage tunnel door
        add_bevel_box(body, (-4.52, 0.0, wall + 0.08), (-3.44, 0.014, wall + 0.58), "mat-rubber", bevel=0.004)
        for k in range(5):
            mz = wall + 0.14 + k * 0.09
            add_box(body, (-4.44, 0.012, mz), (-3.52, 0.018, mz + 0.036), "mat-rib")

        # Plush wine-red & gold backstage Persian rug (ultra-flat y=0.002..0.008 so all 8 band
        # members + Paws stand cleanly on it without clipping)
        rcx, rcz = -0.05, -1.72
        ryaw = 0.8
        piv = (rcx, 0.0, rcz)
        rw, rd = 2.38, 0.72
        add_box(body, (rcx - rw, 0.0024, rcz - rd), (rcx + rw, 0.0050, rcz + rd), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - rw + 0.14, 0.0046, rcz - rd + 0.11), (rcx + rw - 0.14, 0.0062, rcz + rd - 0.11), "rug-border", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - rw + 0.25, 0.0058, rcz - rd + 0.19), (rcx + rw - 0.25, 0.0070, rcz + rd - 0.19), "rug-base", rot_y_deg=ryaw, pivot=piv)
        add_box(body, (rcx - 1.15, 0.0066, rcz - 0.34), (rcx + 1.15, 0.0076, rcz + 0.34), "rug-worn", rot_y_deg=ryaw, pivot=piv)
        for dx_m, rx_m, rz_m in ((-1.22, 0.28, 0.16), (0.0, 0.48, 0.24), (1.22, 0.28, 0.16)):
            mx = rcx + dx_m
            pts_o = [_rot_pt((px, 0.0080, pz), piv, rot_y_deg=ryaw) for px, pz in ((mx, rcz - rz_m), (mx + rx_m, rcz), (mx, rcz + rz_m), (mx - rx_m, rcz))]
            pts_i = [_rot_pt((px, 0.0086, pz), piv, rot_y_deg=ryaw) for px, pz in ((mx, rcz - rz_m * 0.56), (mx + rx_m * 0.56, rcz), (mx, rcz + rz_m * 0.56), (mx - rx_m * 0.56, rcz))]
            body.plate(pts_o, "rug-dark", UP)
            body.plate(pts_i, "rug-accent" if dx_m == 0.0 else "rug-border", UP)
        for side_s in (-1.0, 1.0):
            for k in range(10):
                fz = rcz - rd + 0.08 + k * ((2.0 * rd - 0.16) / 9.0)
                tlen = 0.095 if k % 3 != 1 else 0.068
                x_a = rcx + side_s * rw
                x_b = rcx + side_s * (rw + tlen)
                add_box(body, (min(x_a, x_b), 0.0022, fz - 0.022), (max(x_a, x_b), 0.0052, fz + 0.022), "rug-fringe", rot_y_deg=ryaw, pivot=piv)

    # --- 2. Closed-set stadium architecture (back, side & front walls) ---

    def shell_and_walls(self) -> None:
        room, wall, body = self.room, self.wall, self.body
        left_min, _ = room.sides(wall)
        if WALL_LEFT > left_min:
            raise ValueError(f"left wall {WALL_LEFT} is inside {left_min}")

        rc = RIGHT_CORNER
        fz = room.front
        # Closed-set shell: side walls, front wall, floor slab underneath (no ceiling slab over
        # the playable floor so the upper-left key light illuminates the band cleanly).
        room.shell(body, WALL_LEFT, rc, wall, WALL_TOP, "wall-side", floor="concrete")

        # Tall extensions on back, right & front walls (all downstream of or behind the key light)
        # so every conversation close-up and reverse.png shows zero sky/void.
        add_box(body, (WALL_LEFT - 0.2, 0.0, wall - 0.25), (rc + 0.22, WALL_TALL, wall), "wall")
        add_box(body, (rc, WALL_TOP, wall - 0.2), (rc + 0.22, WALL_TALL, fz + 0.2), "wall-side")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, fz), (rc + 0.22, WALL_TALL, fz + 0.2), "wall")
        add_box(body, (WALL_LEFT - 0.2, WALL_TOP, 2.5), (WALL_LEFT, WALL_TALL, fz + 0.2), "wall-side")

        # --- Back wall architectural stadium blockwork bays, pilasters, dado rail & skirting ---
        # Subtle recessed architectural wall panels between structural concrete pilasters
        pilaster_xs = (-5.28, -3.26, -1.56, 1.56, 2.74, 4.55)
        for x_l, x_r in zip(pilaster_xs, pilaster_xs[1:], strict=False):
            # Lower acoustic wainscoting band + upper slate wall panel for crisp depth
            if x_l != -5.28:  # skip door bay wainscot behind the door opening
                add_box(body, (x_l + 0.08, SKIRTING_Y, wall), (x_r - 0.08, DADO_Y, wall + 0.014), "wall-side")
            add_box(body, (x_l + 0.08, DADO_Y + 0.08, wall), (x_r - 0.08, TRUSS_Y - 0.06, wall + 0.010), "wall-panel")

        # Vertical structural stadium concrete pilasters with chamfered edges
        for px in pilaster_xs:
            add_bevel_box(body, (px - 0.075, 0.0, wall), (px + 0.075, TRUSS_Y + 0.12, wall + 0.068), "pilaster", bevel=0.010)
            # Small steel base collar & top capital bracket on each pilaster
            add_box(body, (px - 0.088, 0.0, wall), (px + 0.088, SKIRTING_Y + 0.02, wall + 0.080), "skirting")
            add_bevel_box(body, (px - 0.090, TRUSS_Y - 0.06, wall), (px + 0.090, TRUSS_Y + 0.04, wall + 0.095), "truss-dark", bevel=0.006)

        # Horizontal dark walnut/charcoal dado bumper rail & rubber skirting (broken cleanly at door)
        for sx0, sx1 in ((WALL_LEFT, -4.60), (-3.36, rc)):
            add_bevel_box(body, (sx0, 0.0, wall), (sx1, SKIRTING_Y, wall + 0.046), "skirting", bevel=0.005)
            add_bevel_box(body, (sx0, DADO_Y - 0.03, wall), (sx1, DADO_Y + 0.055, wall + 0.052), "dado", bevel=0.008)
            add_box(body, (sx0, DADO_Y + 0.01, wall + 0.048), (sx1, DADO_Y + 0.028, wall + 0.058), "brass-dark")

        # --- Right return wall (visible on right edge of cam_main & in right close-ups) ---
        add_bevel_box(body, (rc - 0.046, 0.0, wall), (rc, SKIRTING_Y, fz), "skirting", bevel=0.005)
        add_bevel_box(body, (rc - 0.052, DADO_Y - 0.03, wall), (rc, DADO_Y + 0.055, fz), "dado", bevel=0.008)
        add_box(body, (rc - 0.018, SKIRTING_Y, wall), (rc, DADO_Y - 0.03, fz), "pilaster")
        # Concrete pilasters along right return wall
        for pz in (wall + 1.75, wall + 4.10, wall + 6.80, wall + 9.50):
            if pz < fz - 0.3:
                add_bevel_box(body, (rc - 0.072, 0.0, pz - 0.075), (rc, TRUSS_Y + 0.12, pz + 0.075), "pilaster", bevel=0.010)
        # Upper steel truss beam & conduit running along right return wall
        add_bevel_box(body, (rc - 0.15, TRUSS_Y, wall), (rc, TRUSS_Y + 0.18, fz), "truss-dark", bevel=0.008)
        add_tube(body, [(rc - 0.045, 3.16, wall + 0.1), (rc - 0.045, 3.16, fz - 0.1)], 0.018, "conduit", sides=8)
        # Framed stadium posters on right return wall
        for pz, accent, accent2 in (
            (wall + 0.85, "poster-red", "sign-gold"),
            (wall + 2.85, "poster-teal", "poster-violet"),
            (wall + 5.20, "poster-blue", "sign-gold"),
        ):
            add_bevel_box(body, (rc - 0.038, 1.56, pz - 0.34), (rc - 0.004, 2.46, pz + 0.34), "mirror-frame", bevel=0.006)
            add_box(body, (rc - 0.044, 1.62, pz - 0.28), (rc - 0.032, 2.40, pz + 0.28), "paper-cream")
            add_box(body, (rc - 0.049, 1.96, pz - 0.23), (rc - 0.042, 2.33, pz + 0.23), accent)
            add_box(body, (rc - 0.049, 1.74, pz - 0.18), (rc - 0.042, 1.88, pz + 0.18), accent2)
        add_wall_sconce(body, rc - 0.004, 2.02, wall + 1.75, normal_axis="-x")

        # --- Left wall (visible in left-facing close-ups: hare-styles, frank-sinatrout, bob-marrow) ---
        parts_left = {
            "wainscot": "pilaster",
            "rail": "dado",
            "skirting": "skirting",
            "door-frame": "door-frame",
            "door": "door-steel",
            "door-panel": "door-rib",
            "handle": "brass",
            "frame": "mirror-frame",
            "picture": "paper-cream",
            "poster": "poster-red",
            "poster-mark": "sign-gold",
        }
        room.dress(body, WALL_LEFT, wall, 1.0, parts_left, DADO_Y, SKIRTING_Y, door=3.8, pictures=(1.8, 6.2), poster=8.2)
        for pz in (wall + 1.2, wall + 3.1, wall + 5.6, wall + 8.8):
            if pz < fz - 0.3:
                add_bevel_box(body, (WALL_LEFT, 0.0, pz - 0.08), (WALL_LEFT + 0.075, TRUSS_Y + 0.12, pz + 0.08), "pilaster", bevel=0.010)
        add_bevel_box(body, (WALL_LEFT, TRUSS_Y, wall), (WALL_LEFT + 0.16, TRUSS_Y + 0.18, fz), "truss-dark", bevel=0.008)
        add_tube(body, [(WALL_LEFT + 0.045, 3.16, wall + 0.1), (WALL_LEFT + 0.045, 3.16, fz - 0.1)], 0.018, "conduit", sides=8)
        # Warm sconce & stacked flight case along the left corridor wall for left-facing close-ups
        add_wall_sconce(body, WALL_LEFT + 0.004, 2.02, wall + 3.10, normal_axis="+x")
        add_flight_case(body, (WALL_LEFT + 0.04, 0.0, wall + 1.45), (WALL_LEFT + 0.62, 0.66, wall + 2.35), rot_y_deg=90.0, latches=2, stickers=False)

        # --- Front wall behind cam_main (seen in reverse.png) ---
        add_box(body, (WALL_LEFT, 0.0, fz - 0.015), (rc, WALL_TOP, fz), "wall")
        add_box(body, (WALL_LEFT, 0.0, fz - 0.048), (rc, SKIRTING_Y, fz), "skirting")
        add_box(body, (WALL_LEFT, SKIRTING_Y, fz - 0.020), (rc, DADO_Y, fz), "pilaster")
        add_bevel_box(body, (WALL_LEFT, DADO_Y - 0.03, fz - 0.056), (rc, DADO_Y + 0.055, fz), "dado", bevel=0.008)
        add_bevel_box(body, (WALL_LEFT, TRUSS_Y, fz - 0.16), (rc, TRUSS_Y + 0.18, fz), "truss-dark", bevel=0.008)
        add_tube(body, [(WALL_LEFT + 0.2, 3.16, fz - 0.045), (rc - 0.2, 3.16, fz - 0.045)], 0.018, "conduit", sides=8)
        for fx in (-6.0, -3.5, -1.68, 1.68, 3.5):
            add_bevel_box(body, (fx - 0.08, 0.0, fz - 0.072), (fx + 0.08, TRUSS_Y + 0.12, fz), "pilaster", bevel=0.010)

        # Front wall centerpiece: framed venue notice board + flanking sconces + stacked road cases
        add_bevel_box(body, (-1.45, 1.56, fz - 0.06), (1.45, 2.58, fz - 0.015), "mirror-frame", bevel=0.010)
        add_box(body, (-1.36, 1.65, fz - 0.072), (1.36, 2.49, fz - 0.052), "iron")
        add_box(body, (-1.30, 2.10, fz - 0.076), (1.30, 2.13, fz - 0.070), "brass")
        room.sign("front-notice-1", "THE PUNLAND BOWL · BACKSTAGE", "sign-gold", 0.13, (0.0, 2.28, fz - 0.080), turn=(0, 180, 0), spacing=1.10)
        room.sign("front-notice-2", "ARTISTS AND CREW ONLY", "paper-cream", 0.11, (0.0, 1.88, fz - 0.080), turn=(0, 180, 0), spacing=1.14)
        for sx in (-1.68, 1.68):
            add_wall_sconce(body, sx, 2.04, fz - 0.072, normal_axis="-z")
        # Flanking backstage wall posters on front wall
        for px, col_a, col_b in ((-2.56, "poster-red", "sign-gold"), (2.56, "poster-teal", "poster-violet")):
            add_bevel_box(body, (px - 0.36, 1.56, fz - 0.045), (px + 0.36, 2.48, fz - 0.012), "mirror-frame", bevel=0.006)
            add_box(body, (px - 0.30, 1.62, fz - 0.054), (px + 0.30, 2.42, fz - 0.040), "paper-cream")
            add_box(body, (px - 0.24, 1.98, fz - 0.060), (px + 0.24, 2.34, fz - 0.050), col_a)
            add_box(body, (px - 0.20, 1.74, fz - 0.060), (px + 0.20, 1.88, fz - 0.050), col_b)
        # Stacked flight cases & backstage bench against the front wall (visible in reverse.png!)
        add_flight_case(body, (-2.85, 0.0, fz - 0.72), (-1.75, 0.82, fz - 0.12), rot_y_deg=180.0, latches=2, stickers=False)
        add_flight_case(body, (1.78, 0.0, fz - 0.68), (2.82, 0.72, fz - 0.12), rot_y_deg=180.0, latches=2, stickers=False)
        add_flight_case(body, (1.92, 0.72, fz - 0.62), (2.68, 1.18, fz - 0.18), rot_y_deg=180.0, casters=False, latches=1, stickers=False)
        # Central walnut equipment trunk beneath the front notice board
        add_bevel_box(body, (-0.92, 0.0, fz - 0.56), (0.92, 0.46, fz - 0.10), "walnut-dark", bevel=0.012)
        add_bevel_box(body, (-0.96, 0.46, fz - 0.58), (0.96, 0.54, fz - 0.08), "sofa-cushion", bevel=0.022, segs=2, smooth=True)

    # --- 3. Stadium steel box-truss, conduit runs & warm backstage work lights ---

    def overhead_truss_and_lights(self) -> None:
        wall, body = self.wall, self.body
        x_l, x_r = WALL_LEFT + 0.2, RIGHT_CORNER - 0.05
        y0, y1 = TRUSS_Y, TRUSS_Y + 0.26
        z0, z1 = wall + 0.06, wall + 0.24

        # Four longitudinal steel truss chords
        for cy in (y0, y1):
            for cz in (z0, z1):
                add_tube(body, [(x_l, cy, cz), (x_r, cy, cz)], 0.017, "truss", sides=8)

        # Diagonal zig-zag steel truss bracing across the visible span
        step = 0.44
        x = -5.6
        flip = False
        while x + step <= RIGHT_CORNER - 0.05:
            xa, xb = x, x + step
            ya, yb = (y0, y1) if not flip else (y1, y0)
            add_tube(body, [(xa, ya, z1), (xb, yb, z1)], 0.011, "truss-dark", sides=6)
            add_tube(body, [(xa, y0, z1), (xa, y1, z1)], 0.011, "truss", sides=6)
            add_tube(body, [(xa, y0, z0), (xa, y0, z1)], 0.010, "truss-dark", sides=6)
            x += step
            flip = not flip

        # Exposed twin electrical conduit runs with iron clamps under the truss
        for cy, r in ((3.19, 0.015), (3.11, 0.012)):
            add_tube(body, [(-5.4, cy, wall + 0.038), (RIGHT_CORNER - 0.04, cy, wall + 0.038)], r, "conduit", sides=8)
        for cx in (-4.80, -3.26, -1.56, 0.0, 1.56, 2.74, 4.10):
            add_box(body, (cx - 0.024, 3.08, wall), (cx + 0.024, 3.22, wall + 0.062), "iron")

        # Four compact stadium par-can work-lights hung cleanly on the truss (warm glowing lenses)
        for lx in (-3.98, -1.70, 1.70, 3.68):
            # Mounting yoke & black par-can housing
            add_box(body, (lx - 0.022, y0 - 0.06, z1 - 0.02), (lx + 0.022, y0 + 0.01, z1 + 0.02), "iron")
            add_lathe(
                body,
                lx,
                y0 - 0.14,
                z1 + 0.01,
                [(0.0, 0.055), (0.04, 0.072), (0.14, 0.082), (0.15, 0.076)],
                "iron-mid",
                axis="y",
                sides=12,
            )
            add_ellipsoid(body, (lx, y0 - 0.145, z1 + 0.01), (0.066, 0.022, 0.066), "bulb", segs=10, rings=4)

        # Two high subtle festoon strands of warm crew bulbs tucked along the upper wall
        z_wire = wall + 0.11
        for x_start, x_end, y_anchor, sag, count in (
            (-4.95, -0.05, 3.26, 0.22, 5),
            (-0.05, 4.52, 3.26, 0.22, 5),
        ):
            steps = 14
            pts: list[Point] = []
            for i in range(steps + 1):
                u = i / steps
                px = x_start + (x_end - x_start) * u
                py = y_anchor - sag * 4.0 * u * (1.0 - u)
                pts.append((px, py, z_wire))
            add_tube(body, pts, 0.006, "cord", sides=5)
            for k in range(1, count + 1):
                u = k / (count + 1)
                bx = x_start + (x_end - x_start) * u
                by = y_anchor - sag * 4.0 * u * (1.0 - u)
                add_lathe(body, bx, by - 0.022, z_wire, [(0.0, 0.012), (0.024, 0.010)], "brass-dark", sides=7)
                add_ellipsoid(body, (bx, by - 0.050, z_wire), (0.026, 0.032, 0.026), "bulb", segs=10, rings=4)

    # --- 4. Far-left crew stage-call intercom & hanging ALL ACCESS pass rack ---

    def intercom_and_pass_rack(self) -> None:
        wall, body = self.wall, self.body
        # Vertical steel conduit drop to crew intercom station beside the stage door
        ix = -4.90
        add_tube(body, [(ix, 3.19, wall + 0.038), (ix, 1.56, wall + 0.038)], 0.012, "conduit", sides=8)
        # Stage-manager intercom box (y = 1.24 .. 1.58)
        add_bevel_box(body, (ix - 0.13, 1.24, wall), (ix + 0.13, 1.58, wall + 0.088), "iron-mid", bevel=0.008)
        add_box(body, (ix - 0.10, 1.38, wall + 0.084), (ix + 0.10, 1.53, wall + 0.094), "iron")
        # Speaker grille slots + green READY / red CALL glowing LEDs
        for gy in (1.42, 1.46, 1.50):
            add_box(body, (ix - 0.075, gy, wall + 0.092), (ix + 0.025, gy + 0.014, wall + 0.098), "chrome")
        add_ellipsoid(body, (ix + 0.065, 1.49, wall + 0.096), (0.014, 0.014, 0.010), "screen-glow", segs=8, rings=4)
        add_ellipsoid(body, (ix + 0.065, 1.43, wall + 0.096), (0.014, 0.014, 0.010), "flame", segs=8, rings=4)
        # Intercom handset cradled on left side
        add_bevel_box(body, (ix - 0.165, 1.28, wall + 0.025), (ix - 0.125, 1.52, wall + 0.075), "iron", bevel=0.006)

        # Brushed-steel & walnut backstage pass pegboard right above the intercom (y = 1.88..2.22)
        px, py = -4.90, 2.02
        add_bevel_box(body, (px - 0.24, py - 0.055, wall), (px + 0.24, py + 0.055, wall + 0.032), "walnut", bevel=0.006)
        add_box(body, (px - 0.21, py - 0.025, wall + 0.030), (px + 0.21, py + 0.025, wall + 0.038), "brass-dark")
        for ox, col_p, drop_p, tilt_p in (
            (-0.14, "pass-teal", 0.23, -3.5),
            (0.0, "pass-gold", 0.27, 2.0),
            (0.14, "pass-red", 0.21, 4.5),
        ):
            add_lathe(body, px + ox, py, wall + 0.034, [(0.0, 0.013), (0.038, 0.009)], "brass", axis="z", sides=8)
            add_lanyard_pass(body, (px + ox, py, wall + 0.048), col_p, drop=drop_p, z_out=0.014, tilt_deg=tilt_p)

        # Light switch beside right jamb of the stage door
        add_tube(body, [(-3.32, 3.19, wall + 0.038), (-3.32, 1.24, wall + 0.038)], 0.012, "conduit", sides=8)
        add_bevel_box(body, (-3.38, 1.16, wall), (-3.26, 1.32, wall + 0.044), "aluminium", bevel=0.005)
        add_box(body, (-3.34, 1.21, wall + 0.042), (-3.30, 1.27, wall + 0.058), "iron")

    # --- 5. Hero 3-bay walnut vanity counter, tucked stools & three Hollywood bulb-ringed mirrors ---

    def dressing_counter_and_mirrors(self) -> None:
        wall, body = self.wall, self.body
        x0, x1 = -1.48, 1.48
        z0, z1 = wall + 0.03, wall + 0.63  # z_front ≈ -2.91, cleanly behind z = -2.45!
        top_y = 0.80

        # --- 3-bay walnut backstage vanity cabinetry (NO raw slab box!) ---
        # Left & right drawer pedestals (x0..x0+0.36 and x1-0.36..x1) + slim inner dividers
        for px0, px1 in ((x0, x0 + 0.36), (x1 - 0.36, x1)):
            # Recessed dark toe-kick & brass kickstrip
            add_box(body, (px0 + 0.02, 0.0, z0 + 0.02), (px1 - 0.02, 0.09, z1 - 0.05), "skirting")
            add_box(body, (px0 + 0.02, 0.0, z1 - 0.054), (px1 - 0.02, 0.045, z1 - 0.042), "brass-dark")
            # Walnut pedestal carcass
            add_bevel_box(body, (px0, 0.09, z0), (px1, top_y - 0.02, z1 - 0.01), "walnut-dark", bevel=0.008)
            # Three sculpted bevelled drawer fronts with brass bar pulls
            for dy0, dy1 in ((0.14, 0.33), (0.36, 0.55), (0.58, 0.74)):
                add_bevel_box(body, (px0 + 0.032, dy0, z1 - 0.016), (px1 - 0.032, dy1, z1 + 0.010), "walnut-mid", bevel=0.006)
                mid_x = 0.5 * (px0 + px1)
                mid_y = 0.5 * (dy0 + dy1)
                add_bevel_box(body, (mid_x - 0.065, mid_y - 0.010, z1 + 0.008), (mid_x + 0.065, mid_y + 0.010, z1 + 0.026), "brass", bevel=0.003)

        # Back modesty panel & two intermediate vertical divider piers creating 3 knee-wells
        add_box(body, (x0 + 0.34, 0.04, z0), (x1 - 0.34, top_y - 0.04, z0 + 0.045), "walnut-dark")
        for dx in (-0.42, 0.42):
            add_bevel_box(body, (dx - 0.032, 0.0, z0 + 0.04), (dx + 0.032, top_y - 0.02, z1 - 0.04), "walnut", bevel=0.006)
            add_box(body, (dx - 0.036, 0.0, z1 - 0.14), (dx + 0.036, 0.06, z1 - 0.036), "brass-dark")

        # Upper under-counter drawer apron rail spanning the 3 knee-wells (y = 0.65 .. 0.78)
        for bx0, bx1 in ((x0 + 0.36, -0.452), (-0.388, 0.388), (0.452, x1 - 0.36)):
            add_bevel_box(body, (bx0, 0.65, z0 + 0.04), (bx1, top_y - 0.02, z1 - 0.01), "walnut", bevel=0.006)
            add_bevel_box(body, (bx0 + 0.04, 0.675, z1 - 0.014), (bx1 - 0.04, 0.765, z1 + 0.008), "walnut-mid", bevel=0.005)
            mx = 0.5 * (bx0 + bx1)
            add_bevel_box(body, (mx - 0.08, 0.712, z1 + 0.006), (mx + 0.08, 0.730, z1 + 0.024), "brass", bevel=0.003)

        # Thick chamfered cream terrazzo countertop + subtle bullnose overhang + backsplash + power sockets
        add_bevel_box(body, (x0 - 0.04, top_y - 0.02, z0), (x1 + 0.04, top_y + 0.045, z1 + 0.045), "counter-top", bevel=0.010, segs=2)
        add_box(body, (x0 - 0.03, top_y - 0.025, z1 + 0.015), (x1 + 0.03, top_y - 0.005, z1 + 0.040), "counter-edge")
        # Backsplash curb along back wall + twin recessed brass power outlets
        add_bevel_box(body, (x0 - 0.02, top_y + 0.042, z0), (x1 + 0.02, top_y + 0.145, z0 + 0.036), "counter-edge", bevel=0.005)
        for ox in (-0.48, 0.48):
            add_bevel_box(body, (ox - 0.055, top_y + 0.068, z0 + 0.032), (ox + 0.055, top_y + 0.128, z0 + 0.046), "brass-dark", bevel=0.003)
            for sx in (-0.022, 0.022):
                add_box(body, (ox + sx - 0.010, top_y + 0.088, z0 + 0.044), (ox + sx + 0.010, top_y + 0.110, z0 + 0.052), "iron")

        # --- Three sculpted backstage vanity stools tucked neatly into the three knee-wells ---
        # Tucked neatly beneath the counter overhang (front edge <= -2.88) so Ozzy's amp & band stand completely clear!
        for sx, sz_off, seat_col in (
            (-0.78, 0.45, "stool-red"),
            (0.0, 0.44, "stool-ochre"),
            (0.78, 0.46, "stool-teal"),
        ):
            sz = wall + sz_off
            sh = 0.47
            # Four splayed dark-steel tapered legs
            for ang_deg in (45.0, 135.0, 225.0, 315.0):
                a = math.radians(ang_deg)
                p_top = (sx + 0.12 * math.cos(a), sh - 0.04, sz + 0.12 * math.sin(a))
                p_bot = (sx + 0.175 * math.cos(a), 0.0, sz + 0.175 * math.sin(a))
                add_tube(body, [p_bot, p_top], [0.013, 0.016], "iron", sides=7)
                # Brass foot tip
                add_lathe(body, p_bot[0], 0.0, p_bot[2], [(0.0, 0.015), (0.035, 0.015)], "brass", sides=8)
            # Circular brass foot ring linking the four legs
            ring_pts = [(sx + 0.155 * math.cos(2.0 * math.pi * k / 14), 0.17, sz + 0.155 * math.sin(2.0 * math.pi * k / 14)) for k in range(15)]
            add_tube(body, ring_pts, 0.009, "brass", sides=6, cap_start=False, cap_end=False)
            # Walnut under-seat skirt & plump padded cushion
            add_lathe(body, sx, sh - 0.045, sz, [(0.0, 0.155), (0.038, 0.165)], "walnut-dark", sides=14)
            add_lathe(body, sx, sh - 0.008, sz, [(0.0, 0.168), (0.025, 0.184), (0.072, 0.182), (0.095, 0.155), (0.105, 0.0)], seat_col, sides=16)

        # --- Three Hero Hollywood Bulb-Ringed Dressing Mirrors ---
        # Mirrors at mx = -0.96, 0.0, +0.96, y = 1.06 .. 2.04
        for idx, mx in enumerate((-0.96, 0.0, 0.96)):
            mw, mh = 0.84, 0.96
            my0, my1 = 1.06, 1.06 + mh
            # Deep bevelled dark wood outer vanity frame
            add_bevel_box(body, (mx - mw * 0.5, my0, z0), (mx + mw * 0.5, my1, z0 + 0.056), "mirror-frame", bevel=0.010)
            # Warm walnut bevelled inner surround
            add_bevel_box(body, (mx - mw * 0.5 + 0.025, my0 + 0.025, z0 + 0.050), (mx + mw * 0.5 - 0.025, my1 - 0.025, z0 + 0.066), "walnut", bevel=0.006)
            # Brushed brass inner fillet bezel (4 perimeter strips so it frames, never covers, the glass!)
            gx0, gx1 = mx - 0.31, mx + 0.31
            gy0, gy1 = my0 + 0.095, my1 - 0.115
            bw = 0.018
            for b_lo, b_hi in (
                ((gx0 - bw, gy1, z0 + 0.062), (gx1 + bw, gy1 + bw, z0 + 0.076)),
                ((gx0 - bw, gy0 - bw, z0 + 0.062), (gx1 + bw, gy0, z0 + 0.076)),
                ((gx0 - bw, gy0, z0 + 0.062), (gx0, gy1, z0 + 0.076)),
                ((gx1, gy0, z0 + 0.062), (gx1 + bw, gy1, z0 + 0.076)),
            ):
                add_bevel_box(body, b_lo, b_hi, "brass", bevel=0.003)
            # Recessed cool indie-dusk mirror glass cleanly exposed inside the brass bezel
            gz = z0 + 0.069
            add_box(body, (gx0, gy0, z0 + 0.054), (gx1, gy1, gz), "mirror-glass")
            # Flat diagonal light-sheen bands across the glass (STYLE.md flat planes, varied per mirror)
            shift = (idx - 1) * 0.04
            add_quad_z(
                body,
                [
                    (gx0 + 0.04, gy0 + 0.02),
                    (gx0 + 0.18, gy0 + 0.02),
                    (gx1 - 0.12 + shift, gy1 - 0.02),
                    (gx1 - 0.26 + shift, gy1 - 0.02),
                ],
                gz + 0.003,
                "mirror-sheen",
            )
            add_quad_z(
                body,
                [
                    (gx0 + 0.22, gy0 + 0.02),
                    (gx0 + 0.27, gy0 + 0.02),
                    (gx1 - 0.03 + shift * 0.5, gy1 - 0.02),
                    (gx1 - 0.08 + shift * 0.5, gy1 - 0.02),
                ],
                gz + 0.004,
                "mirror-bright",
            )
            # Little backstage note / lucky polaroid tucked in the corner of left & right mirrors
            if idx == 0:
                add_box(body, (gx0 + 0.02, gy0 + 0.02, gz + 0.005), (gx0 + 0.12, gy0 + 0.15, gz + 0.012), "paper-cream", rot_z_deg=6.0)
                add_box(body, (gx0 + 0.035, gy0 + 0.055, gz + 0.010), (gx0 + 0.105, gy0 + 0.135, gz + 0.015), "poster-teal", rot_z_deg=6.0)
            elif idx == 2:
                add_box(body, (gx1 - 0.13, gy0 + 0.02, gz + 0.005), (gx1 - 0.02, gy0 + 0.13, gz + 0.012), "pass-gold", rot_z_deg=-7.0)
                add_box(body, (gx1 - 0.11, gy0 + 0.06, gz + 0.010), (gx1 - 0.04, gy0 + 0.09, gz + 0.015), "poster-red", rot_z_deg=-7.0)

            # 14 Hollywood vanity bulbs in turned brass collar sockets (5 per side + 4 along top)
            bz_soc = z0 + 0.066
            for k in range(5):
                by = my0 + 0.095 + k * 0.185
                for sx in (-0.365, 0.365):
                    add_lathe(body, mx + sx, by, bz_soc, [(0.0, 0.020), (0.022, 0.016)], "brass", axis="z", sides=8)
                    add_ellipsoid(body, (mx + sx, by, bz_soc + 0.034), (0.028, 0.028, 0.028), "bulb", segs=10, rings=5)
            for k in range(4):
                bx = mx - 0.255 + k * 0.170
                by = my1 - 0.055
                add_lathe(body, bx, by, bz_soc, [(0.0, 0.020), (0.022, 0.016)], "brass", axis="z", sides=8)
                add_ellipsoid(body, (bx, by, bz_soc + 0.034), (0.028, 0.028, 0.028), "bulb", segs=10, rings=5)

        # --- Framed "THE PUNLAND BOWL" brass & ebony header plaque above the 3 mirrors ---
        hy0, hy1 = 2.24, 2.70
        add_bevel_box(body, (-1.42, hy0, wall), (1.42, hy1, wall + 0.048), "mirror-frame", bevel=0.008)
        add_bevel_box(body, (-1.37, hy0 + 0.035, wall + 0.042), (1.37, hy1 - 0.035, wall + 0.058), "brass", bevel=0.004)
        add_box(body, (-1.33, hy0 + 0.065, wall + 0.054), (1.33, hy1 - 0.065, wall + 0.064), "iron")
        # Brass corner rosettes & flanking diamond stars
        for rx in (-1.22, 1.22):
            add_bevel_box(body, (rx - 0.042, 0.5 * (hy0 + hy1) - 0.042, wall + 0.062), (rx + 0.042, 0.5 * (hy0 + hy1) + 0.042, wall + 0.076), "sign-gold", bevel=0.004, rot_z_deg=45.0)
        self.room.sign("bowl-header", "THE PUNLAND BOWL", "sign-gold", 0.21, (0.0, 0.5 * (hy0 + hy1) + 0.005, wall + 0.072), spacing=1.18)

        # --- Sculpted backstage dressing counter tabletop props ---
        ty = top_y + 0.045  # 0.845 m
        # 1. Left bay: neatly folded backstage towel with crimson stripe, ceramic mug & hairbrush
        add_bevel_box(body, (-1.34, ty, z1 - 0.34), (-0.98, ty + 0.055, z1 - 0.06), "towel", bevel=0.016, segs=2, smooth=True, rot_y_deg=4.0)
        add_box(body, (-1.34, ty + 0.046, z1 - 0.18), (-0.98, ty + 0.058, z1 - 0.14), "towel-stripe", rot_y_deg=4.0, pivot=(-1.16, ty, z1 - 0.20))
        # Ceramic backstage mug with curved handle
        mx_c, mz_c = -0.82, z1 - 0.22
        add_lathe(body, mx_c, ty, mz_c, [(0.0, 0.040), (0.095, 0.044), (0.100, 0.038)], "paper-cream", sides=12)
        add_tube(body, [(mx_c + 0.038, ty + 0.078, mz_c), (mx_c + 0.068, ty + 0.072, mz_c), (mx_c + 0.068, ty + 0.026, mz_c), (mx_c + 0.038, ty + 0.022, mz_c)], 0.007, "paper-cream", sides=6)
        # Wooden hairbrush lying beside mug
        add_ellipsoid(body, (-0.64, ty + 0.018, z1 - 0.14), (0.055, 0.016, 0.028), "walnut-mid", segs=10, rings=4)
        add_tube(body, [(-0.69, ty + 0.014, z1 - 0.14), (-0.79, ty + 0.014, z1 - 0.10)], [0.012, 0.009], "walnut-mid", sides=7)

        # 2. Center bay: rider hospitality tray, two lathed water bottles, two tumblers & dangling VIP pass
        add_bevel_box(body, (-0.34, ty, z1 - 0.36), (0.20, ty + 0.018, z1 - 0.10), "walnut-dark", bevel=0.005)
        add_box(body, (-0.31, ty + 0.015, z1 - 0.33), (0.17, ty + 0.022, z1 - 0.13), "brass-dark")
        # Two properly lathed water bottles with teal caps & cream labels
        for bx, bz, h_b in ((-0.20, z1 - 0.24, 0.22), (-0.06, z1 - 0.27, 0.20)):
            add_lathe(
                body,
                bx,
                ty + 0.020,
                bz,
                [(0.0, 0.033), (0.01, 0.036), (h_b - 0.065, 0.036), (h_b - 0.025, 0.015), (h_b, 0.014)],
                "bottle",
                sides=12,
            )
            add_lathe(body, bx, ty + 0.020 + h_b - 0.002, bz, [(0.0, 0.016), (0.022, 0.016)], "bottle-cap", sides=10)
            add_lathe(body, bx, ty + 0.020 + 0.055, bz, [(0.0, 0.0375), (0.055, 0.0375)], "paper-cream", sides=12)
        # Two drinking tumblers on the right of the tray
        for gx, gz in ((0.06, z1 - 0.20), (0.14, z1 - 0.26)):
            add_lathe(body, gx, ty + 0.020, gz, [(0.0, 0.026), (0.085, 0.034), (0.088, 0.030)], "mirror-bright", sides=12)
        # Teal ALL ACCESS laminate pass resting on the counter with its lanyard draping over the front edge!
        add_bevel_box(body, (0.28, ty, z1 - 0.14), (0.40, ty + 0.009, z1 + 0.02), "pass-teal", bevel=0.002, rot_y_deg=14.0)
        add_box(body, (0.30, ty + 0.008, z1 - 0.11), (0.38, ty + 0.012, z1 - 0.07), "paper-cream", rot_y_deg=14.0, pivot=(0.34, ty, z1 - 0.06))
        add_tube(
            body,
            [
                (0.35, ty + 0.008, z1 + 0.01),
                (0.37, ty + 0.006, z1 + 0.052),
                (0.39, ty - 0.08, z1 + 0.056),
                (0.35, ty - 0.21, z1 + 0.048),
                (0.32, ty - 0.11, z1 + 0.054),
                (0.33, ty + 0.006, z1 + 0.050),
            ],
            0.006,
            "pass-teal",
            sides=6,
        )

        # 3. Right bay: silver gaffer tape roll, brush cup, lyric notebook & third water bottle
        add_lathe(body, 0.68, ty, z1 - 0.22, [(0.0, 0.064), (0.054, 0.064), (0.056, 0.036), (0.002, 0.036)], "gaffer", sides=14)
        add_lathe(body, 0.68, ty, z1 - 0.22, [(0.002, 0.035), (0.055, 0.035)], "paper", sides=12)
        # Cream lyric sheet / backstage rider folder
        add_bevel_box(body, (0.88, ty, z1 - 0.34), (1.16, ty + 0.014, z1 - 0.10), "paper-cream", bevel=0.003, rot_y_deg=-8.0)
        add_box(body, (0.93, ty + 0.013, z1 - 0.27), (1.11, ty + 0.018, z1 - 0.24), "poster-red", rot_y_deg=-8.0, pivot=(1.02, ty, z1 - 0.22))
        add_box(body, (0.93, ty + 0.013, z1 - 0.21), (1.08, ty + 0.018, z1 - 0.19), "ink", rot_y_deg=-8.0, pivot=(1.02, ty, z1 - 0.22))
        # Tall makeup/comb cup + brass tin on far right
        add_lathe(body, 1.28, ty, z1 - 0.24, [(0.0, 0.038), (0.105, 0.044)], "iron-mid", sides=12)
        for bx_o, bz_o, h_o, col_o in ((-0.012, 0.0, 0.17, "walnut-mid"), (0.014, 0.01, 0.16, "brass"), (0.0, -0.012, 0.18, "poster-red")):
            add_tube(body, [(1.28 + bx_o, ty + 0.06, z1 - 0.24 + bz_o), (1.28 + bx_o * 1.9, ty + h_o, z1 - 0.24 + bz_o * 1.9)], 0.006, col_o, sides=6)

    # --- 6. Back wall storytelling decor (posters, gold discs, clipboard, brass sconce) ---

    def wall_decor(self) -> None:
        wall, body = self.wall, self.body

        # Framed "SOLD OUT" Punland Bowl stadium poster left of the setlist (x = -3.02, y = 1.92)
        px, py = -3.00, 1.92
        add_bevel_box(body, (px - 0.22, py - 0.30, wall), (px + 0.22, py + 0.30, wall + 0.024), "mirror-frame", bevel=0.005)
        add_box(body, (px - 0.18, py - 0.26, wall + 0.020), (px + 0.18, py + 0.26, wall + 0.028), "paper-cream")
        add_box(body, (px - 0.15, py + 0.04, wall + 0.026), (px + 0.15, py + 0.22, wall + 0.033), "poster-red")
        add_box(body, (px - 0.14, py - 0.09, wall + 0.026), (px + 0.14, py + 0.01, wall + 0.033), "poster-blue")
        add_box(body, (px - 0.10, py - 0.18, wall + 0.026), (px + 0.10, py - 0.13, wall + 0.033), "sign-gold")
        add_box(body, (px - 0.13, py - 0.23, wall + 0.026), (px + 0.09, py - 0.20, wall + 0.033), "ink")

        # Hanging Run-of-Show production clipboard between setlist and mirrors (x = -1.80, y = 1.66)
        cx, cy = -1.80, 1.66
        add_bevel_box(body, (cx - 0.14, cy - 0.20, wall + 0.008), (cx + 0.14, cy + 0.20, wall + 0.022), "walnut-mid", bevel=0.004, rot_z_deg=2.5)
        add_box(body, (cx - 0.11, cy - 0.17, wall + 0.020), (cx + 0.11, cy + 0.16, wall + 0.027), "paper-cream", rot_z_deg=2.5, pivot=(cx, cy, wall + 0.02))
        add_bevel_box(body, (cx - 0.055, cy + 0.155, wall + 0.024), (cx + 0.055, cy + 0.205, wall + 0.038), "chrome", bevel=0.003, rot_z_deg=2.5, pivot=(cx, cy, wall + 0.02))
        for ly, lw, lc in ((0.09, 0.16, "poster-teal"), (0.02, 0.14, "ink"), (-0.04, 0.17, "ink"), (-0.10, 0.12, "poster-red")):
            add_box(body, (cx - 0.085, cy + ly, wall + 0.026), (cx - 0.085 + lw, cy + ly + 0.020, wall + 0.031), lc, rot_z_deg=2.5, pivot=(cx, cy, wall + 0.02))

        # Two Gold & Platinum disc award plaques above the stage keyboard (x = 1.88, 2.44)
        add_gold_record_plaque(body, 1.88, 2.24, wall, "vinyl-gold", "poster-red")
        add_gold_record_plaque(body, 2.44, 2.18, wall, "vinyl-plat", "pass-teal")

        # Commemorative Punland Bowl framed arena print & warm brass wall sconce above the sofa
        fx, fy = 3.56, 2.16
        add_bevel_box(body, (fx - 0.44, fy - 0.34, wall), (fx + 0.44, fy + 0.34, wall + 0.032), "mirror-frame", bevel=0.007)
        add_box(body, (fx - 0.38, fy - 0.28, wall + 0.028), (fx + 0.38, fy + 0.28, wall + 0.036), "paper-cream")
        # Stylized dusk stadium silhouette inside frame
        add_box(body, (fx - 0.32, fy - 0.22, wall + 0.034), (fx + 0.32, fy + 0.22, wall + 0.040), "poster-blue")
        add_box(body, (fx - 0.32, fy - 0.22, wall + 0.038), (fx + 0.32, fy - 0.06, wall + 0.044), "pilaster")
        # Glowing stadium floodlight towers inside print
        for tx in (-0.20, 0.20):
            add_box(body, (fx + tx - 0.015, fy - 0.08, wall + 0.040), (fx + tx + 0.015, fy + 0.14, wall + 0.046), "iron")
            add_box(body, (fx + tx - 0.055, fy + 0.12, wall + 0.042), (fx + tx + 0.055, fy + 0.165, wall + 0.048), "sign-gold")
        add_box(body, (fx - 0.14, fy - 0.07, wall + 0.040), (fx + 0.14, fy + 0.04, wall + 0.046), "poster-red")
        # Warm brass art-deco sconce flanking the sofa corner
        add_wall_sconce(body, 4.24, 2.10, wall, normal_axis="+z")

    # --- 7. Stage snake cables, yellow-and-charcoal cable ramps, distro box & gaffer tape ---

    def cables_and_ramp(self) -> None:
        wall, body = self.wall, self.body
        # Touring power distro box sitting cleanly beside the amps/vanity gap (x = -1.56, z = wall + 0.32)
        px, pz = -1.56, wall + 0.32
        add_bevel_box(body, (px - 0.11, 0.0, pz - 0.08), (px + 0.11, 0.055, pz + 0.08), "iron-mid", bevel=0.006, rot_y_deg=8.0)
        add_box(body, (px - 0.09, 0.052, pz - 0.06), (px + 0.09, 0.062, pz + 0.06), "power-box", rot_y_deg=8.0, pivot=(px, 0.0, pz))
        for sx in (-0.05, 0.0, 0.05):
            add_box(body, (px + sx - 0.016, 0.058, pz - 0.02), (px + sx + 0.016, 0.068, pz + 0.02), "iron", rot_y_deg=8.0, pivot=(px, 0.0, pz))
        add_box(body, (px + 0.055, 0.058, pz + 0.032), (px + 0.082, 0.070, pz + 0.052), "flame", rot_y_deg=8.0, pivot=(px, 0.0, pz))

        # Thick multi-channel black stage snake running from the stage door across the back edge
        # (strictly behind z = -2.68 so every band member stands clear!)
        add_tube(
            body,
            [
                (-3.46, 0.016, wall + 0.24),
                (-3.26, 0.014, -2.74),
                (-2.45, 0.014, -2.72),
                (-1.55, 0.014, -2.76),
                (-0.45, 0.014, -2.72),
                (0.55, 0.014, -2.74),
                (1.45, 0.014, -2.80),
                (1.92, 0.014, -2.96),
            ],
            0.016,
            "cord",
            sides=7,
        )
        # Secondary thin red instrument cable snaking from the amps toward the stage door
        add_tube(
            body,
            [
                (-3.36, 0.010, wall + 0.42),
                (-3.16, 0.010, -2.82),
                (-2.72, 0.010, -2.78),
                (-2.30, 0.012, -2.86),
            ],
            0.009,
            "strap-red",
            sides=6,
        )

        # Two bevelled yellow-and-charcoal stadium cable protector ramps straddling the snake
        # (placed by the stage tunnel door & keyboard gap, clear of Ozzy's amp and stools!)
        for rx0, rx1, rz in ((-3.36, -2.92, -2.76), (1.18, 1.66, -2.79)):
            add_bevel_box(body, (rx0, 0.0, rz - 0.075), (rx1, 0.028, rz + 0.075), "iron", bevel=0.010)
            add_bevel_box(body, (rx0 + 0.03, 0.018, rz - 0.050), (rx1 - 0.03, 0.033, rz + 0.050), "hazard-yellow", bevel=0.005)
            # Subtle tread ribs across the yellow ramp lid
            n_ribs = max(2, int((rx1 - rx0) / 0.14))
            for k in range(n_ribs):
                tx = rx0 + 0.08 + k * ((rx1 - rx0 - 0.16) / max(1, n_ribs - 1))
                add_box(body, (tx - 0.014, 0.031, rz - 0.042), (tx + 0.014, 0.037, rz + 0.042), "iron")

        # Silver gaffer-tape cross strips securing the snake near the amps & keyboard
        for gx, gz, rot_y in ((-1.85, -2.74, 14.0), (1.12, -2.76, -16.0)):
            add_box(body, (gx - 0.095, 0.003, gz - 0.028), (gx + 0.095, 0.009, gz + 0.028), "gaffer", rot_y_deg=rot_y)

        # Coiled spare XLR cable lying neatly beside the keyboard/sofa corner
        cx, cz = 2.66, -2.82
        coil = [(cx + 0.13 * math.cos(a), 0.013, cz + 0.11 * math.sin(a)) for a in (2.0 * math.pi * i / 14 for i in range(15))]
        add_tube(body, coil, 0.009, "cord", sides=6, cap_start=False, cap_end=False)

    # --- 8. Right-wall backstage hospitality/catering sideboard (visible in right close-ups & cam_main edge) ---

    def right_wall_catering(self) -> None:
        body = self.body
        rc = RIGHT_CORNER
        # Tucked strictly against the right wall (x = 4.06 .. 4.62, z = -1.62 .. -0.34),
        # completely clear of the walkable area (right edge x = 2.95 .. 3.45)!
        x0, x1 = rc - 0.56, rc - 0.02
        z0, z1 = -1.62, -0.34
        top_y = 0.80

        add_box(body, (x0 + 0.04, 0.0, z0 + 0.04), (x1 - 0.02, 0.09, z1 - 0.04), "skirting")
        add_bevel_box(body, (x0 + 0.02, 0.09, z0 + 0.02), (x1, top_y - 0.02, z1 - 0.02), "walnut-dark", bevel=0.008)
        # Two front-facing (toward -X) bevelled cabinet doors with brass pulls
        for cz0, cz1 in ((z0 + 0.06, -1.00), (-0.96, z1 - 0.06)):
            add_bevel_box(body, (x0, 0.14, cz0), (x0 + 0.024, top_y - 0.06, cz1), "walnut-mid", bevel=0.005)
            add_box(body, (x0 - 0.014, 0.44, 0.5 * (cz0 + cz1) - 0.015), (x0 + 0.004, 0.54, 0.5 * (cz0 + cz1) + 0.015), "brass")
        # Cream hospitality tabletop
        add_bevel_box(body, (x0 - 0.02, top_y - 0.02, z0), (x1, top_y + 0.04, z1), "counter-top", bevel=0.008)

        ty = top_y + 0.04
        # Stainless backstage coffee urn with black lid & spigot
        ux, uz = rc - 0.30, -1.30
        add_lathe(body, ux, ty, uz, [(0.0, 0.095), (0.04, 0.082), (0.06, 0.105), (0.34, 0.105), (0.36, 0.095)], "chrome", sides=14)
        add_lathe(body, ux, ty + 0.36, uz, [(0.0, 0.095), (0.035, 0.060), (0.060, 0.022)], "iron", sides=12)
        add_box(body, (ux - 0.135, ty + 0.11, uz - 0.014), (ux - 0.095, ty + 0.145, uz + 0.014), "iron")
        # Stacked backstage mugs & water bottles on catering table
        for mz in (-0.98, -0.84):
            add_lathe(body, rc - 0.28, ty, mz, [(0.0, 0.038), (0.088, 0.042)], "paper-cream", sides=10)
        add_lathe(body, rc - 0.28, ty + 0.088, -0.98, [(0.0, 0.038), (0.088, 0.042)], "pass-teal", sides=10)
        # Snack bowl & water bottle
        add_lathe(body, rc - 0.30, ty, -0.58, [(0.0, 0.075), (0.03, 0.125), (0.09, 0.140), (0.095, 0.125)], "walnut-mid", sides=14)
        add_ellipsoid(body, (rc - 0.30, ty + 0.095, -0.58), (0.042, 0.038, 0.042), "poster-red", segs=8, rings=4)
        add_ellipsoid(body, (rc - 0.25, ty + 0.092, -0.53), (0.040, 0.036, 0.040), "hazard-yellow", segs=8, rings=4)
        # Extra touring flight case further forward along right return wall (z = 0.35 .. 1.15)
        add_flight_case(body, (rc - 0.62, 0.0, 0.35), (rc - 0.04, 0.68, 1.15), rot_y_deg=-90.0, latches=2, stickers=False)

    # --- 9. Heavy stadium steel tunnel door (`hit_door`, `leaf_door`, `spawn_door`) ---

    def stage_door(self) -> None:
        wall = self.wall
        door = self.room.body()
        x0, x1 = -4.52, -3.44
        mx = 0.5 * (x0 + x1)
        z = wall + 0.01
        y_head_in = 2.24
        y_head_top = 2.38

        # Heavy chamfered dark-steel stadium portal jambs & riveted header (fixed when leaf swings)
        for xl, xr in ((x0 - 0.11, x0 + 0.02), (x1 - 0.02, x1 + 0.11)):
            add_bevel_box(door, (xl, 0.0, z - 0.02), (xr, 0.26, z + 0.095), "door-frame", bevel=0.006)
            add_bevel_box(door, (xl, 0.26, z - 0.02), (xr, y_head_in, z + 0.086), "door-frame", bevel=0.006)
        add_bevel_box(door, (x0 - 0.13, y_head_in, z - 0.02), (x1 + 0.13, y_head_top, z + 0.105), "door-frame", bevel=0.008)
        # Steel rivets on portal header corners
        for rx in (x0 - 0.06, x1 + 0.06):
            for ry in (y_head_in + 0.045, y_head_top - 0.045):
                add_ellipsoid(door, (rx, ry, z + 0.106), (0.012, 0.012, 0.008), "chrome", segs=8, rings=4)
        # Bevelled steel threshold sill
        add_bevel_box(door, (x0 + 0.02, 0.0, z - 0.01), (x1 - 0.02, 0.026, z + 0.072), "iron-mid", bevel=0.004)

        # Heavy acoustic steel door leaf (`door-steel` is the leaf selector material!)
        lx0, lx1 = x0 + 0.026, x1 - 0.026
        z_leaf = z + 0.056
        add_bevel_box(door, (lx0, 0.028, z), (lx1, y_head_in - 0.006, z_leaf), "door-steel", bevel=0.005)

        # Recessed acoustic steel rib panels on upper & lower leaf
        add_bevel_box(door, (lx0 + 0.09, 0.22, z_leaf - 0.002), (lx1 - 0.09, 0.86, z_leaf + 0.014), "door-trim", bevel=0.004)
        add_bevel_box(door, (lx0 + 0.13, 0.26, z_leaf + 0.008), (lx1 - 0.13, 0.82, z_leaf + 0.022), "door-rib", bevel=0.006)

        # Tall stadium wired-glass vision window glowing warm golden stadium light (`stage-glow`)!
        # Frame built from 4 perimeter strips so the glowing glass shines through unobstructed.
        vx0, vx1 = mx - 0.22, mx + 0.22
        vy0, vy1 = 1.32, 2.02
        vw = 0.040
        for f_lo, f_hi in (
            ((vx0 - vw, vy1, z_leaf - 0.002), (vx1 + vw, vy1 + vw, z_leaf + 0.024)),
            ((vx0 - vw, vy0 - vw, z_leaf - 0.002), (vx1 + vw, vy0, z_leaf + 0.024)),
            ((vx0 - vw, vy0, z_leaf - 0.002), (vx0, vy1, z_leaf + 0.024)),
            ((vx1, vy0, z_leaf - 0.002), (vx1 + vw, vy1, z_leaf + 0.024)),
        ):
            add_bevel_box(door, f_lo, f_hi, "door-frame", bevel=0.004)
        add_box(door, (vx0, vy0, z_leaf + 0.004), (vx1, vy1, z_leaf + 0.016), "stage-glow")
        # Subtle industrial mullion bars across the vision glass
        add_box(door, (mx - 0.012, vy0, z_leaf + 0.015), (mx + 0.012, vy1, z_leaf + 0.024), "door-frame")
        add_box(door, (vx0, 0.5 * (vy0 + vy1) - 0.012, z_leaf + 0.015), (vx1, 0.5 * (vy0 + vy1) + 0.012, z_leaf + 0.024), "door-frame")

        # Stadium panic crash-bar (horizontal push-bar!) in brushed aluminium & brass end caps
        py_bar = 1.04
        for bx in (lx0 + 0.12, lx1 - 0.12):
            add_bevel_box(door, (bx - 0.032, py_bar - 0.042, z_leaf), (bx + 0.032, py_bar + 0.042, z_leaf + 0.048), "door-frame", bevel=0.004)
        add_bevel_box(door, (lx0 + 0.14, py_bar - 0.024, z_leaf + 0.036), (lx1 - 0.14, py_bar + 0.024, z_leaf + 0.068), "brass", bevel=0.005)

        # Brushed steel kickplate + subtle gold/charcoal tunnel caution strip at bottom of leaf
        add_box(door, (lx0 + 0.03, 0.036, z_leaf - 0.001), (lx1 - 0.03, 0.165, z_leaf + 0.010), "aluminium")
        add_box(door, (lx0 + 0.03, 0.165, z_leaf - 0.001), (lx1 - 0.03, 0.195, z_leaf + 0.010), "hazard-yellow")

        # Illuminated "STAGE" marquee lightbox above the lintel (fixed on wall, picked with hit_door)
        sy0, sy1 = y_head_top + 0.08, y_head_top + 0.36
        add_bevel_box(door, (mx - 0.36, sy0, z - 0.01), (mx + 0.36, sy1, z + 0.062), "door-frame", bevel=0.006)
        add_bevel_box(door, (mx - 0.32, sy0 + 0.03, z + 0.048), (mx + 0.32, sy1 - 0.03, z + 0.068), "brass-dark", bevel=0.003)
        add_box(door, (mx - 0.29, sy0 + 0.05, z + 0.062), (mx + 0.29, sy1 - 0.05, z + 0.074), "iron")
        plaque = self.room.sign("door-sign", "STAGE", "bulb", 0.145, (mx, 0.5 * (sy0 + sy1) + 0.004, z + 0.080), spacing=1.24)

        # Glowing red STAGE CALL cue beacon lamp right beside the STAGE lightbox
        add_bevel_box(door, (mx + 0.42, sy0 + 0.05, z), (mx + 0.56, sy1 - 0.05, z + 0.050), "door-frame", bevel=0.005)
        add_lathe(door, mx + 0.49, 0.5 * (sy0 + sy1), z + 0.048, [(0.0, 0.036), (0.042, 0.030), (0.055, 0.016)], "flame", axis="z", sides=10)

        door_obj = door.finish("door")
        self.room.hotspot("door", door_obj, plaque, strict=False)
        # Warm golden stadium tunnel glow visible behind the door leaf when swung open!
        self.room.leaf(door_obj, ["door-steel"], top=y_head_in, beyond="stage-glow")

    # --- 10. Touring amps & stencilled flight cases (`hit_amps`) ---

    def touring_amps_and_cases(self) -> None:
        wall = self.wall
        amps = self.room.body()

        # Left: Stencilled black-and-aluminium touring flight case on casters (x = -3.16 .. -2.38, z = wall+0.08..wall+0.64)
        case_lo = (-3.16, 0.0, wall + 0.08)
        case_hi = (-2.38, 0.62, wall + 0.62)
        add_flight_case(amps, case_lo, case_hi, casters=True, latches=2, stickers=True)
        stencil = self.room.sign(
            "case-stencil",
            "ON TOUR · FRAGILE",
            "paper",
            0.068,
            (-2.77, 0.30, wall + 0.629),
            spacing=1.08,
        )

        # Boutique tube amp head sitting squarely on top of the touring flight case (y = 0.62 .. 0.94)
        self._amp_head(amps, cx=-2.77, base_y=0.62, cz=wall + 0.36, w=0.64, h=0.28, d=0.32, rot_y_deg=3.0)

        # Right-adjacent: Split-case touring combo amp sitting in its road-case tray (x = -2.28 .. -1.68)
        tray_lo = (-2.28, 0.0, wall + 0.14)
        tray_hi = (-1.68, 0.16, wall + 0.56)
        add_flight_case(amps, tray_lo, tray_hi, rot_y_deg=-7.0, casters=True, latches=1, stickers=False)
        self._combo_amp(
            amps,
            cx=-1.98,
            base_y=0.16,
            cz=wall + 0.35,
            w=0.54,
            h=0.50,
            d=0.34,
            cab_part="amp-tweed",
            grille_part="amp-grille-warm",
            knobs=5,
            rot_y_deg=-7.0,
        )
        # VIP backstage pass lanyard draped over the right front corner of the combo amp!
        add_lanyard_pass(amps, (-1.74, 0.66, wall + 0.52), "pass-gold", drop=0.18, z_out=0.025, tilt_deg=-8.0)

        self.room.hotspot("amps", amps.finish("amps"), stencil, strict=False)

    def _amp_head(
        self,
        body: Body,
        *,
        cx: float,
        base_y: float,
        cz: float,
        w: float,
        h: float,
        d: float,
        rot_y_deg: float,
    ) -> None:
        hw, hd = w * 0.5, d * 0.5
        piv = (cx, base_y, cz)
        y0, y1 = base_y + 0.018, base_y + h
        x0, x1 = cx - hw, cx + hw
        z0, z1 = cz - hd, cz + hd

        # Rubber feet
        for fx in (x0 + 0.06, x1 - 0.06):
            for fz in (z0 + 0.05, z1 - 0.05):
                px, _, pz = _rot_pt((fx, base_y, fz), piv, rot_y_deg=rot_y_deg)
                add_lathe(body, px, base_y, pz, [(0.0, 0.022), (0.020, 0.018)], "iron", sides=8)
        # Dark tolex head chassis with bevelled edges & chrome corner caps
        add_bevel_box(body, (x0, y0, z0), (x1, y1, z1), "amp-tolex", bevel=0.016, segs=2, smooth=True, rot_y_deg=rot_y_deg, pivot=piv)
        for sx in (x0 + 0.014, x1 - 0.014):
            for sy in (y0 + 0.014, y1 - 0.014):
                add_bevel_box(body, (sx - 0.016, sy - 0.016, z1 - 0.020), (sx + 0.016, sy + 0.016, z1 + 0.008), "chrome", bevel=0.004, rot_y_deg=rot_y_deg, pivot=piv)
        # Upper grille cloth strip + gold logo badge
        add_box(body, (x0 + 0.034, y0 + 0.115, z1 - 0.002), (x1 - 0.034, y1 - 0.034, z1 + 0.010), "amp-grille", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (cx - 0.085, y1 - 0.085, z1 + 0.008), (cx + 0.085, y1 - 0.055, z1 + 0.016), "sign-gold", rot_y_deg=rot_y_deg, pivot=piv)
        # Brushed gold lower control faceplate with glowing red standby jewel & 6 turned knobs
        p_bot, p_top = y0 + 0.032, y0 + 0.105
        p_mid = 0.5 * (p_bot + p_top)
        add_box(body, (x0 + 0.034, p_bot, z1 - 0.002), (x1 - 0.034, p_top, z1 + 0.012), "brass", rot_y_deg=rot_y_deg, pivot=piv)
        j_pos = _rot_pt((x0 + 0.068, p_mid, z1 + 0.016), piv, rot_y_deg=rot_y_deg)
        add_ellipsoid(body, j_pos, (0.013, 0.013, 0.012), "flame", segs=8, rings=4)
        for i in range(6):
            kx = x0 + 0.13 + i * ((w - 0.19) / 5.0)
            k_pos = _rot_pt((kx, p_mid, z1 + 0.012), piv, rot_y_deg=rot_y_deg)
            add_lathe(body, k_pos[0], k_pos[1], k_pos[2], [(0.0, 0.015), (0.018, 0.011)], "iron", axis="z", sides=8)
            add_lathe(body, k_pos[0], k_pos[1], k_pos[2] + 0.017, [(0.0, 0.010), (0.004, 0.0)], "knob", axis="z", sides=8)
        # Top carry handle + red woven guitar strap coiled neatly on the left side
        h_pts = [_rot_pt((cx + dx, y1 + dy, cz), piv, rot_y_deg=rot_y_deg) for dx, dy in ((-0.10, 0.004), (-0.07, 0.036), (0.0, 0.044), (0.07, 0.036), (0.10, 0.004))]
        add_tube(body, h_pts, 0.011, "iron", sides=6)
        add_bevel_box(body, (x0 + 0.04, y1, cz - 0.06), (x0 + 0.20, y1 + 0.034, cz + 0.07), "strap-red", bevel=0.008, rot_y_deg=rot_y_deg + 14.0, pivot=piv)

    def _combo_amp(
        self,
        body: Body,
        *,
        cx: float,
        base_y: float,
        cz: float,
        w: float,
        h: float,
        d: float,
        cab_part: str,
        grille_part: str,
        knobs: int,
        rot_y_deg: float,
    ) -> None:
        hw, hd = w * 0.5, d * 0.5
        piv = (cx, base_y, cz)
        y0, y1 = base_y, base_y + h
        x0, x1 = cx - hw, cx + hw
        z0, z1 = cz - hd, cz + hd

        add_bevel_box(body, (x0, y0, z0), (x1, y1, z1), cab_part, bevel=0.018, segs=2, smooth=True, rot_y_deg=rot_y_deg, pivot=piv)
        for sx in (x0 + 0.014, x1 - 0.014):
            for sy in (y0 + 0.018, y1 - 0.016):
                add_bevel_box(body, (sx - 0.016, sy - 0.016, z1 - 0.020), (sx + 0.016, sy + 0.016, z1 + 0.008), "chrome", bevel=0.004, rot_y_deg=rot_y_deg, pivot=piv)
        rim = 0.038
        panel_h = 0.088
        g_top = y1 - rim - panel_h
        g_bot = y0 + rim
        add_box(body, (x0 + rim - 0.010, g_bot - 0.010, z1 - 0.004), (x1 - rim + 0.010, g_top + 0.010, z1 + 0.008), "amp-piping", rot_y_deg=rot_y_deg, pivot=piv)
        add_box(body, (x0 + rim, g_bot, z1), (x1 - rim, g_top, z1 + 0.012), grille_part, rot_y_deg=rot_y_deg, pivot=piv)
        sp_y = 0.5 * (g_bot + g_top)
        sp_r = 0.37 * min((x1 - x0 - 2.0 * rim), (g_top - g_bot))
        s_pos = _rot_pt((cx, sp_y, z1 + 0.013), piv, rot_y_deg=rot_y_deg)
        add_lathe(body, s_pos[0], s_pos[1], s_pos[2], [(0.0, sp_r), (0.004, sp_r * 0.90), (0.008, sp_r * 0.30), (0.012, 0.0)], "amp-tolex", axis="z", sides=14)
        add_box(body, (cx - 0.070, g_top - 0.040, z1 + 0.010), (cx + 0.070, g_top - 0.016, z1 + 0.018), "sign-gold", rot_y_deg=rot_y_deg, pivot=piv)

        p_bot, p_top = g_top + 0.020, y1 - rim + 0.005
        p_mid = 0.5 * (p_bot + p_top)
        add_box(body, (x0 + rim, p_bot, z1 - 0.002), (x1 - rim, p_top, z1 + 0.010), "amp-piping", rot_y_deg=rot_y_deg, pivot=piv)
        j_pos = _rot_pt((x0 + rim + 0.028, p_mid, z1 + 0.013), piv, rot_y_deg=rot_y_deg)
        add_ellipsoid(body, j_pos, (0.011, 0.011, 0.011), "flame", segs=8, rings=4)
        k_start, k_end = x0 + rim + 0.082, x1 - rim - 0.036
        for i in range(knobs):
            kx = k_start + (k_end - k_start) * i / max(1, knobs - 1)
            k_pos = _rot_pt((kx, p_mid, z1 + 0.010), piv, rot_y_deg=rot_y_deg)
            add_lathe(body, k_pos[0], k_pos[1], k_pos[2], [(0.0, 0.014), (0.016, 0.010)], "iron", axis="z", sides=8)
            add_lathe(body, k_pos[0], k_pos[1], k_pos[2] + 0.015, [(0.0, 0.009), (0.004, 0.0)], "knob", axis="z", sides=8)
        h_pts = [_rot_pt((cx + dx, y1 + dy, cz), piv, rot_y_deg=rot_y_deg) for dx, dy in ((-0.09, 0.004), (-0.06, 0.034), (0.0, 0.040), (0.06, 0.034), (0.09, 0.004))]
        add_tube(body, h_pts, 0.011, "iron", sides=6)

    # --- 11. Tonight's Setlist taped to the backstage wall (`hit_setlist`) ---

    def wall_setlist(self) -> None:
        wall = self.wall
        sl = self.room.body()
        cx, cy = -2.38, 1.92
        w, h = 0.56, 0.72
        hw, hh = w * 0.5, h * 0.5
        z = wall + 0.018
        tilt = -2.2
        piv = (cx, cy, z)

        # Crisp cream stage setlist taped proudly with silver gaffer strips at all four corners
        add_bevel_box(sl, (cx - hw, cy - hh, z), (cx + hw, cy + hh, z + 0.016), "paper-cream", bevel=0.004, rot_z_deg=tilt, pivot=piv)
        for tx, ty, rot_t in (
            (cx - hw + 0.03, cy + hh - 0.01, -34.0),
            (cx + hw - 0.03, cy + hh - 0.01, 28.0),
            (cx - hw + 0.03, cy - hh + 0.01, 32.0),
            (cx + hw - 0.03, cy - hh + 0.01, -28.0),
        ):
            add_box(sl, (tx - 0.080, ty - 0.026, z + 0.014), (tx + 0.080, ty + 0.026, z + 0.024), "gaffer", rot_z_deg=rot_t + tilt)

        # Red Sharpie header rule beneath "SETLIST"
        add_box(sl, (cx - hw + 0.055, cy + hh - 0.175, z + 0.016), (cx + hw - 0.055, cy + hh - 0.152, z + 0.024), "poster-red", rot_z_deg=tilt, pivot=piv)

        # Bold song lines culminating in the starred dream-song finale
        line_specs = (
            (0.11, 0.34, "ink", False),
            (0.01, 0.38, "ink", False),
            (-0.09, 0.30, "ink", False),
            (-0.19, 0.35, "ink", False),
            (-0.29, 0.36, "poster-red", True),
        )
        for dy, lw, col, starred in line_specs:
            add_box(sl, (cx - hw + 0.060, cy + dy - 0.013, z + 0.016), (cx - hw + 0.088, cy + dy + 0.013, z + 0.024), col, rot_z_deg=tilt, pivot=piv)
            add_box(sl, (cx - hw + 0.112, cy + dy - 0.012, z + 0.016), (cx - hw + 0.112 + lw, cy + dy + 0.014, z + 0.024), col, rot_z_deg=tilt, pivot=piv)
            if starred:
                sx_star, sy_star, _ = _rot_pt((cx + hw - 0.068, cy + dy, z + 0.020), piv, rot_z_deg=tilt)
                add_box(sl, (sx_star - 0.022, sy_star - 0.022, z + 0.016), (sx_star + 0.022, sy_star + 0.022, z + 0.024), "sign-gold", rot_z_deg=tilt + 45.0, pivot=(sx_star, sy_star, z + 0.020))

        title_at = _rot_pt((cx, cy + hh - 0.092, z + 0.018), piv, rot_z_deg=tilt)
        title = self.room.sign(
            "setlist-title",
            "SETLIST",
            "ink",
            0.098,
            title_at,
            turn=(0.0, 0.0, tilt),
            spacing=1.15,
        )
        self.room.hotspot("setlist", sl.finish("setlist"), title, strict=False)

    # --- 12. Touring stage keyboard on heavy-duty stand (`hit_keyboard`) ---

    def stage_keyboard(self) -> None:
        wall = self.wall
        kb = self.room.body()
        cx, cz = 2.08, wall + 0.40  # z ≈ -3.14, cleanly behind z = -2.60 and clear of vanity (x <= 1.48) & sofa (x >= 2.78)!
        yaw = -6.0
        piv = (cx, 0.0, cz)
        stand_h = 0.78
        w = 1.08
        d = 0.36
        hw, hd = w * 0.5, d * 0.5

        def rp(x: float, y: float, z: float) -> Point:
            return _rot_pt((x, y, z), piv, rot_y_deg=yaw)

        # Heavy-duty dual-brace black touring X-stand with chrome locking hub
        for z_off in (-0.11, 0.11):
            add_tube(kb, [rp(cx - 0.37, 0.02, cz + z_off), rp(cx + 0.33, stand_h, cz + z_off)], 0.018, "iron", sides=8)
            add_tube(kb, [rp(cx + 0.37, 0.02, cz + z_off), rp(cx - 0.33, stand_h, cz + z_off)], 0.018, "iron", sides=8)
        add_tube(kb, [rp(cx, 0.40, cz - 0.14), rp(cx, 0.40, cz + 0.14)], 0.028, "chrome", sides=8)
        for sx in (-0.37, 0.37):
            add_tube(kb, [rp(cx + sx, 0.02, cz - 0.21), rp(cx + sx, 0.02, cz + 0.21)], 0.020, "iron", sides=8)
        for sx in (-0.33, 0.33):
            add_tube(kb, [rp(cx + sx, stand_h, cz - 0.17), rp(cx + sx, stand_h, cz + 0.17)], 0.018, "iron", sides=8)

        # Stepped stage synth resting on stand, tilted gently toward cam_main
        y0 = stand_h + 0.01
        y_back = stand_h + 0.155
        y_tray = stand_h + 0.072
        kb_piv = (cx, y0, cz)
        tilt_kb = 8.0

        def kpt(x: float, y: float, z: float) -> Point:
            p = _rot_pt((x, y, z), kb_piv, rot_x_deg=tilt_kb)
            return _rot_pt(p, piv, rot_y_deg=yaw)

        add_bevel_box(kb, (cx - hw, y0, cz - hd), (cx + hw, y_tray, cz + hd), "kb-body", bevel=0.010, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        add_bevel_box(kb, (cx - hw, y_tray - 0.015, cz - hd), (cx + hw, y_back, cz - 0.01), "kb-body", bevel=0.012, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        # Warm mahogany stage-piano end-cheeks
        add_bevel_box(kb, (cx - hw - 0.036, y0 - 0.006, cz - hd - 0.008), (cx - hw + 0.010, y_back + 0.014, cz + hd + 0.008), "kb-cheek", bevel=0.008, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        add_bevel_box(kb, (cx + hw - 0.010, y0 - 0.006, cz - hd - 0.008), (cx + hw + 0.036, y_back + 0.014, cz + hd + 0.008), "kb-cheek", bevel=0.008, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)

        # White keybed + authentic 2-3-2-3-2 black sharp/flat keys
        kx0, kx1 = cx - hw + 0.10, cx + hw - 0.05
        key_y0, key_y1 = y_tray - 0.004, y_tray + 0.038
        kz0, kz1 = cz - 0.012, cz + hd - 0.010
        add_box(kb, (kx0, key_y0, kz0), (kx1, key_y1, kz1), "kb-white", rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        n_white = 21
        kw = (kx1 - kx0) / n_white
        black_pattern = {0, 1, 3, 4, 5}
        for i in range(n_white - 1):
            if (i % 7) in black_pattern:
                bx = kx0 + (i + 1) * kw
                add_box(
                    kb,
                    (bx - kw * 0.28, key_y1 - 0.002, kz0 + 0.004),
                    (bx + kw * 0.28, key_y1 + 0.024, kz0 + (kz1 - kz0) * 0.62),
                    "kb-black",
                    rot_x_deg=tilt_kb,
                    rot_y_deg=yaw,
                    pivot=kb_piv,
                )

        # Pitch/mod wheels, glowing teal OLED display & brass rotary knobs
        for wx in (cx - hw + 0.038, cx - hw + 0.070):
            add_bevel_box(kb, (wx - 0.010, y_tray + 0.006, cz + 0.02), (wx + 0.010, y_tray + 0.044, cz + 0.11), "iron", bevel=0.004, rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        add_box(kb, (cx - 0.14, y_back - 0.004, cz - hd + 0.05), (cx + 0.12, y_back + 0.012, cz - 0.03), "screen-glow", rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)
        for sx in (-0.34, -0.28, -0.22, 0.20, 0.26, 0.32, 0.38):
            add_box(kb, (cx + sx - 0.012, y_back, cz - hd + 0.06), (cx + sx + 0.012, y_back + 0.022, cz - hd + 0.12), "knob", rot_x_deg=tilt_kb, rot_y_deg=yaw, pivot=kb_piv)

        # Wire music rest & chord chart
        add_tube(kb, [kpt(cx - 0.18, y_back, cz - hd + 0.03), kpt(cx - 0.18, y_back + 0.24, cz - hd - 0.03), kpt(cx + 0.18, y_back + 0.24, cz - hd - 0.03), kpt(cx + 0.18, y_back, cz - hd + 0.03)], 0.006, "chrome", sides=6)
        sheet_piv = kpt(cx, y_back + 0.01, cz - hd + 0.02)
        add_box(kb, (cx - 0.20, y_back + 0.01, cz - hd + 0.01), (cx + 0.20, y_back + 0.26, cz - hd + 0.024), "paper-cream", rot_x_deg=-10.0, rot_y_deg=yaw, pivot=sheet_piv)
        add_box(kb, (cx - 0.15, y_back + 0.17, cz - hd + 0.022), (cx + 0.12, y_back + 0.19, cz - hd + 0.030), "ink", rot_x_deg=-10.0, rot_y_deg=yaw, pivot=sheet_piv)
        add_box(kb, (cx - 0.15, y_back + 0.11, cz - hd + 0.022), (cx + 0.14, y_back + 0.13, cz - hd + 0.030), "ink", rot_x_deg=-10.0, rot_y_deg=yaw, pivot=sheet_piv)

        # Chrome sustain pedal on concrete floor
        add_bevel_box(kb, (cx + 0.04, 0.0, cz + 0.04), (cx + 0.16, 0.036, cz + 0.20), "iron", bevel=0.005, rot_y_deg=yaw + 8.0, pivot=piv)
        add_box(kb, (cx + 0.07, 0.026, cz + 0.14), (cx + 0.13, 0.042, cz + 0.26), "chrome", rot_x_deg=-12.0, rot_y_deg=yaw + 8.0, pivot=piv)

        self.room.hotspot("keyboard", kb.finish("keyboard"), strict=False)

    # --- 13. Plush oxblood Chesterfield green-room sofa (`hit_sofa`, `seat_sofa`) ---

    def chesterfield_sofa(self) -> None:
        wall = self.wall
        sf = self.room.body()
        # Tucked neatly in the right corner (leftmost front corner x ≈ 2.78, z ≈ -2.69),
        # cleanly clear of walkable (2.65, -2.60), (2.95, -1.80) and sofa.walkTo (2.55, -1.95)!
        cx, cz = 3.68, wall + 0.68  # z ≈ -2.86
        yaw = -16.0
        piv = (cx, 0.0, cz)
        w = 1.64
        d = 0.82
        hw, hd = w * 0.5, d * 0.5
        leg_h = 0.13
        base_top = 0.31
        seat_y = 0.46

        def rp(x: float, y: float, z: float) -> Point:
            return _rot_pt((x, y, z), piv, rot_y_deg=yaw)

        # Turned dark-walnut bun feet with brass ferrules
        for sx in (-hw + 0.11, hw - 0.11):
            for sz in (-hd + 0.10, hd - 0.10):
                p_bot = rp(cx + sx, 0.0, cz + sz)
                add_lathe(sf, p_bot[0], 0.0, p_bot[2], [(0.0, 0.022), (0.026, 0.025)], "brass", sides=10)
                add_lathe(sf, p_bot[0], 0.024, p_bot[2], [(0.0, 0.026), (0.045, 0.044), (0.095, 0.040), (0.125, 0.032)], "sofa-wood", sides=10)

        # Moulded dark-walnut base plinth & upholstered lower deck with brass stud strip
        add_box(sf, (cx - hw + 0.04, leg_h - 0.01, cz - hd + 0.04), (cx + hw - 0.04, leg_h + 0.036, cz + hd - 0.04), "sofa-wood", rot_y_deg=yaw, pivot=piv)
        add_bevel_box(sf, (cx - hw + 0.02, leg_h + 0.02, cz - hd + 0.02), (cx + hw - 0.02, base_top, cz + hd - 0.01), "sofa-shade", bevel=0.018, rot_y_deg=yaw, pivot=piv)
        for k in range(11):
            bx = (cx - hw + 0.16) + k * ((w - 0.32) / 10.0)
            sp = rp(bx, leg_h + 0.075, cz + hd - 0.006)
            add_ellipsoid(sf, sp, (0.010, 0.010, 0.008), "brass", segs=6, rings=3)

        # Solid upholstered Chesterfield back shell with rolled crest rail
        add_bevel_box(sf, (cx - hw + 0.02, base_top - 0.02, cz - hd), (cx + hw - 0.02, 0.90, cz - hd + 0.22), "sofa", bevel=0.034, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
        # Rolled leather crest bolster along the top of the backrest
        add_tube(sf, [rp(cx - hw + 0.06, 0.88, cz - hd + 0.13), rp(cx + hw - 0.06, 0.88, cz - hd + 0.13)], 0.085, "sofa-cushion", sides=10)

        # Two plump bevelled leather seat cushions
        add_bevel_box(sf, (cx - hw + 0.19, base_top - 0.01, cz - hd + 0.18), (cx - 0.008, seat_y + 0.01, cz + hd + 0.02), "sofa-cushion", bevel=0.036, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
        add_bevel_box(sf, (cx + 0.008, base_top - 0.01, cz - hd + 0.18), (cx + hw - 0.19, seat_y + 0.006, cz + hd + 0.02), "sofa-highlight", bevel=0.036, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)

        # Deep diamond-tufted backrest cushions with sunken leather buttons
        for bx0, bx1, col_b in (
            (cx - hw + 0.19, cx - 0.015, "sofa-cushion"),
            (cx + 0.015, cx + hw - 0.19, "sofa-highlight"),
        ):
            add_bevel_box(sf, (bx0, seat_y - 0.02, cz - hd + 0.16), (bx1, 0.87, cz - hd + 0.34), col_b, bevel=0.038, segs=2, smooth=True, rot_x_deg=-9.0, rot_y_deg=yaw, pivot=piv)
            bm_x = 0.5 * (bx0 + bx1)
            for tx in (bm_x - 0.15, bm_x + 0.15):
                for ty in (0.61, 0.74):
                    tp = rp(tx, ty, cz - hd + 0.34)
                    add_ellipsoid(sf, tp, (0.016, 0.016, 0.011), "sofa-shade", segs=8, rings=4)

        # Rolled Chesterfield scroll armrests with brass nailhead stud arcs on front faces
        for ax0, ax1, col_a, scroll_x in (
            (cx - hw, cx - hw + 0.21, "sofa", cx - hw + 0.105),
            (cx + hw - 0.21, cx + hw, "sofa-shade", cx + hw - 0.105),
        ):
            add_bevel_box(sf, (ax0, base_top - 0.03, cz - hd + 0.02), (ax1, 0.65, cz + hd - 0.01), col_a, bevel=0.030, segs=2, smooth=True, rot_y_deg=yaw, pivot=piv)
            add_tube(sf, [rp(scroll_x, 0.67, cz - hd + 0.08), rp(scroll_x, 0.67, cz + hd - 0.008)], 0.095, "sofa-cushion", sides=10)
            # Brass stud ring framing front scroll medallion (flush on front cap of scroll)
            for ang in range(0, 360, 60):
                a = math.radians(ang)
                sp = rp(scroll_x + 0.056 * math.cos(a), 0.67 + 0.056 * math.sin(a), cz + hd - 0.006)
                add_ellipsoid(sf, sp, (0.009, 0.009, 0.007), "brass", segs=6, rings=3)

        # Stylish ochre & teal backstage throw pillow tucked in the right sofa corner
        add_bevel_box(
            sf,
            (cx + hw - 0.55, seat_y + 0.01, cz - hd + 0.32),
            (cx + hw - 0.22, seat_y + 0.31, cz - hd + 0.50),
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
            (cx + hw - 0.51, seat_y + 0.12, cz - hd + 0.47),
            (cx + hw - 0.26, seat_y + 0.20, cz - hd + 0.515),
            "pillow-teal",
            rot_x_deg=-12.0,
            rot_z_deg=-14.0,
            rot_y_deg=yaw,
            pivot=piv,
        )

        # `seat_sofa` empty at front-centre edge of seat cushion, facing forward-left into the room
        seat_pt = rp(cx, seat_y + 0.01, cz + hd + 0.01)
        self.room.seat("sofa", seat_pt, facing=yaw, kind="bench")
        self.room.hotspot("sofa", sf.finish("sofa"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("backstage", COLOURS)
    Backstage(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
