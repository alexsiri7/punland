"""Builds scene/stadium: The Punland Bowl on the band's big night, a Wembley-sized stadium packed
with fans (Act 4).

Built from scratch every run in glTF axes, metres, matching frontend/src/content/rooms/stadium.json
so the floor, raised stage deck (`floor_stage`, `floor_steps`), `cam_main`, `cam_wide` and hit
nodes (`hit_stage`, `hit_crowd`, `hit_amps`) hold without changing content. The fans in the stands
and on the pitch are `sway_crowd`'s, which sway with `hit_crowd` when the crowd sings along.

Seen from `cam_main`: a packed crowd of Punland fans pressing up to a dark-steel concert stage
framed in a warm-bulb marquee proscenium (`PUNLAND BOWL`), two glowing side LED video screens
showing the band in Punland's angular indie-dusk silhouette style, faceted mirror balls throwing
translucent beams through haze, a 3D lighting truss with par-can spotlights and volumetric cones,
and angled PA line-array speaker towers either side. Seen from `reverse.png` and `cam_wide` (the
band ending's `pullBack` reveal): an organic sea of fans filling the pitch around a Front-of-House
mixing tower, two tiered concrete stands with glowing fascia ribbons, radial stair aisles and
vomitories, a cantilevered floodlit roof ring crowned by a sweeping illuminated stadium arch,
giant wing jumbotron screens, and sky-sweeping searchlights under a starry indie-dusk horizon.

    blender -b --factory-startup --python art/blender/stadium.py -- \\
        --out frontend/public/models/scenes/stadium.glb \\
        [--previews docs/screenshots/blender/stadium]
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Vector

from lib.build import Body, Point, blender, limb, ring
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.preview import SCENE_HEIGHT, SCENE_WIDTH, render, toon
from lib.scene import FRONT, UP, Room

# STYLE.md indie-dusk palette adapted for a night-time stadium concert.
# Note: materials whose prefix before '.' is in GLOW_MATERIALS (look.ts / preview.py) render unlit.
COLOURS = {
    # Night sky & indie-dusk horizon bands (STYLE.md depth ramp)
    "night": "#161928",
    "night-mid": "#22273D",
    "night-low": "#3A3752",
    "horizon-clay": "#6B4E56",
    "skyline-near": "#262531",
    "skyline-far": "#3D3B4F",
    # Stadium concrete bowl, pitch cover & exterior ground
    "outside": "#14151E",
    "pitch": "#202029",
    "deck-a": "#282832",
    "deck-b": "#2F2E39",
    "deck-seam": "#181820",
    "stand": "#282733",
    "stand-upper": "#2E2C3A",
    "stand-edge": "#424052",
    "stand-aisle": "#4A485C",
    "concourse-dark": "#191822",
    "roof": "#1C1D24",
    "roof-rib": "#363746",
    "arch-steel": "#5E6278",
    "arch-shade": "#3A3D4E",
    # Stage steel, rigging, truss & PA hardware
    "stage-deck": "#2A2932",
    "stage-deck-alt": "#32313C",
    "stage-edge": "#C99A54",
    "stage-steel": "#1C1D24",
    "stage-frame": "#252630",
    "stage-recess": "#13131A",
    "truss": "#545768",
    "truss-dark": "#363846",
    "iron": "#1C1C22",
    "iron-mid": "#343642",
    "chrome": "#9896A6",
    "brass": "#C9A86A",
    "brass-warm": "#C99A54",
    "cord": "#141418",
    "tape": "#5E5A62",
    "speaker-black": "#18181F",
    "speaker-grille": "#363742",
    "amp": "#1E1E24",
    "amp-grille": "#4A464E",
    "amp-piping": "#D9CDB4",
    "wood-dark": "#2B1F18",
    "paper": "#D9CDB4",
    "red-accent": "#C8483B",
    "sign-gold": "#E3C58A",
    "fascia": "#1A2226",
    # Backdrop acoustic baffle & mirror ball facets
    "backdrop": "#1E2030",
    "backdrop-rib": "#2A2C40",
    "mirror-silver": "#A8B8D0",
    "mirror-slate": "#5B6882",
    # Screen silhouette graphic tones (unlit glow prefixes + crisp dark silhouettes)
    "screen-ink": "#161826",
    "screen-dusk": "#2E3A52",
    "screen-violet": "#5E5378",
    "screen-teal": "#4A8B84",
    # Self-lit opaque glow materials (look.ts GLOW_MATERIALS)
    "bulb": "#FFE3A0",
    "bulbs": "#FFE3A0",
    "lamp-amber": "#E8B566",
    "lamp-amber.sign": "#E3C58A",
    "window-glow": "#E8B566",
    "stage-glow": "#FFD9A0",
    "stage-glow-bright": "#FFF2D2",
    "mirror-light": "#EEF5FF",
    "screen-glow": "#8AD0C6",
    "screen-glow.warm": "#F0C578",
    "screen-glow.violet": "#9E8EC0",
    "neon": "#E8B566",
    "neon.teal": "#5FA39A",
    "neon.red": "#D9605A",
    # Close-up Punland crowd fans (STYLE.md dusk-muted coats & fur tones)
    "crowd-coat-blue": "#3E526A",
    "crowd-coat-teal": "#4A7A74",
    "crowd-coat-brick": "#7A483D",
    "crowd-coat-mustard": "#A8823F",
    "crowd-coat-violet": "#5E5578",
    "crowd-coat-green": "#2F4A36",
    "crowd-legs": "#26272E",
    "crowd-fur-ginger": "#B8743E",
    "crowd-fur-grey": "#8E8B98",
    "crowd-fur-brown": "#6E4628",
    "crowd-fur-cream": "#D9CDB4",
    "crowd-fur-black": "#34363F",
    "crowd-beak": "#C99A54",
    "crowd-eye": "#16161C",
    "curtain-trim": "#C99A54",
    "poster-red": "#C8483B",
    "poster-teal": "#5FA39A",
    "case-blue": "#3E526A",
    "wood-warm": "#8A5A34",
    # Distant bowl & pitch fan clothing tones
    "fan-dark": "#3C3546",
    "fan-mid": "#5A4C62",
    "fan-red": "#84424A",
    "fan-teal": "#427074",
    "fan-gold": "#9A8048",
    "fan-pale": "#8F889A",
}

# Translucent unlit volumetric light beams & haze (kept on a dedicated transparent-only mesh so
# Three.js models.ts and Blender preview.py both disable shadow casting and enable depthWrite=False).
TRANSPARENT_GLOWS: dict[str, tuple[str, float]] = {
    "stage-glow.beam": ("#FFE3A0", 0.11),
    "stage-glow.amber": ("#E8B566", 0.09),
    "stage-glow.haze": ("#FFE3A0", 0.07),
    "stage-glow.sky": ("#FFE3A0", 0.15),
    "mirror-light.beam": ("#DCEAFF", 0.14),
    "screen-glow.beam": ("#6EC4B8", 0.09),
    "screen-glow.sky": ("#7BC4BA", 0.11),
}

#: Bowl geometry in metres: ellipse centre, pitch semi-axes, stand tiers, angular sweep.
BOWL_Z = 27.0
PITCH_AX, PITCH_AZ = 30.0, 31.0
SWEEP = 148.0
TIERS = (
    {"from": (3.0, 1.2), "to": (16.0, 9.6), "rows": 14, "foot": 0.0, "part": "stand"},
    {"from": (14.4, 12.6), "to": (26.4, 24.8), "rows": 12, "foot": 9.6, "part": "stand-upper"},
)
FAN_TONES = (
    "fan-dark",
    "fan-mid",
    "fan-red",
    "fan-teal",
    "fan-gold",
    "fan-mid",
    "fan-dark",
    "fan-pale",
)

#: `cam_wide`: high over the far stand, framing the entire Wembley-sized bowl and stage.
WIDE_EYE = (0.0, 46.0, 86.0)
WIDE_AT = (0.0, 0.0, 12.0)
WIDE_FOV = 50.0


# ---------------------------------------------------------------------------
# Low-level sculpting helpers writing directly into lib.build.Body's bmesh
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
    *,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
    pivot: Point = (0.0, 0.0, 0.0),
) -> Point:
    x, y, z = p[0] - pivot[0], p[1] - pivot[1], p[2] - pivot[2]
    if rot_x_deg:
        r = math.radians(rot_x_deg)
        c, s = math.cos(r), math.sin(r)
        y, z = y * c - z * s, y * s + z * c
    if rot_y_deg:
        r = math.radians(rot_y_deg)
        c, s = math.cos(r), math.sin(r)
        x, z = x * c + z * s, -x * s + z * c
    if rot_z_deg:
        r = math.radians(rot_z_deg)
        c, s = math.cos(r), math.sin(r)
        x, y = x * c - y * s, x * s + y * c
    return (x + pivot[0], y + pivot[1], z + pivot[2])


def add_loft(
    body: Body,
    rings: Sequence[Sequence[Point]],
    part: str,
    *,
    cap_start: bool = True,
    cap_end: bool = True,
    smooth: bool = False,
    pole_start: Point | None = None,
    pole_end: Point | None = None,
    flat_caps: bool = True,
    recalc: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a closed or open mesh through equal-length `rings`."""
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
        if pole_start is None and flat_caps and n <= 16:
            try:
                cap_faces.append(bm.faces.new(list(reversed(v_rings[0]))))
            except ValueError:
                pass
        else:
            centre = pole_start or tuple(sum(p[k] for p in rings[0]) / n for k in range(3))
            pv = bm.verts.new(blender(centre))
            r0 = v_rings[0]
            for i in range(n):
                j = (i + 1) % n
                try:
                    cap_faces.append(bm.faces.new((pv, r0[j], r0[i])))
                except ValueError:
                    pass
    if cap_end:
        if pole_end is None and flat_caps and n <= 16:
            try:
                cap_faces.append(bm.faces.new(v_rings[-1]))
            except ValueError:
                pass
        else:
            centre = pole_end or tuple(sum(p[k] for p in rings[-1]) / n for k in range(3))
            pv = bm.verts.new(blender(centre))
            rn = v_rings[-1]
            for i in range(n):
                j = (i + 1) % n
                try:
                    cap_faces.append(bm.faces.new((rn[i], rn[j], pv)))
                except ValueError:
                    pass
    all_faces = side_faces + cap_faces
    _paint(body, all_faces, part, smooth=smooth, recalc=recalc)
    if flat_caps:
        for f in cap_faces:
            f.smooth = False
    return all_faces


def add_box(
    body: Body,
    low: Point,
    high: Point,
    part: str,
    *,
    bevel: float = 0.0,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
    pivot: Point | None = None,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Box from `low` to `high`, optionally bevelled and rotated around `pivot` (or its centre)."""
    x0, y0, z0 = min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])
    x1, y1, z1 = max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])
    piv = pivot if pivot is not None else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))
    has_rot = bool(rot_x_deg or rot_y_deg or rot_z_deg)

    def xf(pt: Point) -> Point:
        return _rot_pt(pt, rot_x_deg=rot_x_deg, rot_y_deg=rot_y_deg, rot_z_deg=rot_z_deg, pivot=piv) if has_rot else pt

    if bevel <= 0.0:
        r0 = [xf((x0, y0, z0)), xf((x1, y0, z0)), xf((x1, y1, z0)), xf((x0, y1, z0))]
        r1 = [xf((x0, y0, z1)), xf((x1, y0, z1)), xf((x1, y1, z1)), xf((x0, y1, z1))]
        return add_loft(body, [r0, r1], part, smooth=smooth)
    b = min(bevel, (x1 - x0) * 0.42, (y1 - y0) * 0.42, (z1 - z0) * 0.42)
    eps = min(b * 0.15, 0.0005)

    def r_at(z: float, bi: float) -> list[Point]:
        ci = max(eps, b - bi)
        pts = [
            (x0 + bi + ci, y0 + bi, z),
            (x1 - bi - ci, y0 + bi, z),
            (x1 - bi, y0 + bi + ci, z),
            (x1 - bi, y1 - bi - ci, z),
            (x1 - bi - ci, y1 - bi, z),
            (x0 + bi + ci, y1 - bi, z),
            (x0 + bi, y1 - bi - ci, z),
            (x0 + bi, y0 + bi + ci, z),
        ]
        return [xf(p) for p in pts]

    rings = [r_at(z0, b * 0.85), r_at(z0 + b, 0.0), r_at(z1 - b, 0.0), r_at(z1, b * 0.85)]
    return add_loft(body, rings, part, smooth=smooth)


def add_extrude_x(
    body: Body,
    x0: float,
    x1: float,
    profile_yz: Sequence[tuple[float, float]],
    part: str,
    *,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    r0 = [(x0, y, z) for y, z in profile_yz]
    r1 = [(x1, y, z) for y, z in profile_yz]
    return add_loft(body, [r0, r1], part, smooth=smooth)


def add_tube(
    body: Body,
    spine: Sequence[Point],
    radii: Sequence[float] | float,
    part: str,
    *,
    sides: int = 8,
    smooth: bool = False,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMFace]:
    """Lofts a tube along `spine`."""
    pts = [Vector(p) for p in spine]
    n_pts = len(pts)
    rad_list = [radii] * n_pts if isinstance(radii, (int, float)) else list(radii)
    hint = Vector((0.0, 0.0, 1.0))
    rings: list[list[Point]] = []
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            ref = hint if abs(t.dot(hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
            if abs(t.dot(ref)) >= 0.92:
                ref = Vector((0.0, 1.0, 0.0))
            normal = ref.cross(t).normalized()
        else:
            normal = (prev_n - t * prev_n.dot(t)).normalized()
        binormal = t.cross(normal).normalized()
        prev_n = normal
        r = rad_list[i]
        rings.append(
            [
                tuple(p + r * (math.cos(a) * normal + math.sin(a) * binormal))
                for a in (2 * math.pi * k / sides for k in range(sides))
            ]
        )
    return add_loft(body, rings, part, cap_start=cap_start, cap_end=cap_end, smooth=smooth)


def add_lathe(
    body: Body,
    cx: float,
    cz: float,
    profile_yr: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 12,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    rings = [
        [
            (cx + r * math.cos(2 * math.pi * i / sides), y, cz + r * math.sin(2 * math.pi * i / sides))
            for i in range(sides)
        ]
        for y, r in profile_yr
    ]
    return add_loft(body, rings, part, smooth=smooth)


def add_ellipsoid(
    body: Body,
    center: Point,
    radii: tuple[float, float, float],
    part: str,
    *,
    segs: int = 10,
    rings: int = 5,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    cx, cy, cz = center
    rx, ry, rz = radii
    ax, ay, az = rot_xyz

    def xf(x: float, y: float, z: float) -> Point:
        px, py, pz = _rot_pt((x, y, z), rot_x_deg=ax, rot_y_deg=ay, rot_z_deg=az)
        return (cx + px, cy + py, cz + pz)

    r_list = []
    for iv in range(1, rings):
        phi = -math.pi / 2 + math.pi * iv / rings
        cp, sp = math.cos(phi), math.sin(phi)
        r_list.append(
            [
                xf(rx * cp * math.cos(t), ry * sp, rz * cp * math.sin(t))
                for t in (2 * math.pi * iu / segs for iu in range(segs))
            ]
        )
    return add_loft(
        body,
        r_list,
        part,
        cap_start=True,
        cap_end=True,
        pole_start=xf(0.0, -ry, 0.0),
        pole_end=xf(0.0, ry, 0.0),
        smooth=smooth,
        flat_caps=False,
    )


def add_beam_cone(
    body: Body,
    p0: Point,
    p1: Point,
    r0: float,
    r1: float,
    part: str,
    *,
    sides: int = 6,
) -> list[bmesh.types.BMFace]:
    """Open-ended tapered volumetric light beam from `p0` (radius `r0`) to `p1` (radius `r1`).
    Outward-facing normals keep single-sided alpha rendering clean without interior overlap."""
    pts = [Vector(p0), Vector(p1)]
    t = (pts[1] - pts[0]).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    normal = ref.cross(t).normalized()
    binormal = t.cross(normal).normalized()
    r_a = [
        tuple(pts[0] + r0 * (math.cos(a) * normal + math.sin(a) * binormal))
        for a in (2 * math.pi * k / sides for k in range(sides))
    ]
    r_b = [
        tuple(pts[1] + r1 * (math.cos(a) * normal + math.sin(a) * binormal))
        for a in (2 * math.pi * k / sides for k in range(sides))
    ]
    bm = body.bm
    va = [bm.verts.new(blender(p)) for p in r_a]
    vb = [bm.verts.new(blender(p)) for p in r_b]
    slot = _slot(body, part)
    mid = blender(tuple(0.5 * (pts[0] + pts[1])))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        try:
            f = bm.faces.new((va[i], va[j], vb[j], vb[i]))
            f.material_index = slot
            f.smooth = False
            f.normal_update()
            fc = (va[i].co + va[j].co + vb[j].co + vb[i].co) * 0.25
            if f.normal.dot(fc - mid) < 0:
                f.normal_flip()
            faces.append(f)
        except ValueError:
            pass
    return faces


def add_mirror_ball(
    body: Body,
    center: Point,
    radius: float,
    *,
    segs: int = 12,
    rings: int = 7,
) -> None:
    """Faceted disco mirror ball with checkerboard alternating silver, slate and glowing facets."""
    cx, cy, cz = center
    bm = body.bm
    palette = ("mirror-light", "mirror-silver", "mirror-slate", "mirror-silver")
    slots = [_slot(body, name) for name in palette]
    ring_verts: list[list[bmesh.types.BMVert]] = []
    for iv in range(1, rings):
        phi = -math.pi / 2 + math.pi * iv / rings
        cp, sp = math.cos(phi), math.sin(phi)
        rv = []
        for iu in range(segs):
            t = 2 * math.pi * iu / segs
            p = (cx + radius * cp * math.cos(t), cy + radius * sp, cz + radius * cp * math.sin(t))
            rv.append(bm.verts.new(blender(p)))
        ring_verts.append(rv)
    bot_v = bm.verts.new(blender((cx, cy - radius, cz)))
    top_v = bm.verts.new(blender((cx, cy + radius, cz)))
    c_bl = blender(center)

    def orient(f: bmesh.types.BMFace, mat_i: int) -> None:
        f.material_index = mat_i
        f.smooth = False
        f.normal_update()
        fc = sum((v.co for v in f.verts), Vector()) / len(f.verts)
        if f.normal.dot(fc - c_bl) < 0:
            f.normal_flip()

    for r_idx in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[r_idx], ring_verts[r_idx + 1]
        for i in range(segs):
            j = (i + 1) % segs
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                # Highlight bright facets toward upper-left & scattered sparkles
                pat = (i * 3 + r_idx * 2) % len(slots)
                orient(f, slots[pat])
            except ValueError:
                pass
    for i in range(segs):
        j = (i + 1) % segs
        try:
            orient(bm.faces.new((bot_v, ring_verts[0][j], ring_verts[0][i])), slots[i % 2 + 1])
        except ValueError:
            pass
        try:
            orient(bm.faces.new((ring_verts[-1][i], ring_verts[-1][j], top_v)), slots[i % 2])
        except ValueError:
            pass


# ---------------------------------------------------------------------------
# Bowl geometry helpers
# ---------------------------------------------------------------------------


def ellipse_at(out: float, deg: float) -> tuple[float, float, tuple[float, float]]:
    """Point `out` metres outside the pitch rim at `deg` around from the far end, plus inward unit (nx, nz)."""
    t = math.radians(deg)
    ax, az = PITCH_AX + out, PITCH_AZ + out
    x, z = ax * math.sin(t), BOWL_Z + az * math.cos(t)
    nx, nz = -x / ax**2, -(z - BOWL_Z) / az**2
    n = math.hypot(nx, nz)
    return x, z, (nx / n, nz / n)


def ellipse_ring(out: float, step: float, sweep: float = SWEEP):
    pts, deg, prev = [], -sweep, None
    while deg <= sweep:
        x, z, n = ellipse_at(out, deg)
        if prev is None or math.hypot(x - prev[0], z - prev[1]) >= step:
            pts.append((x, z, n, deg))
            prev = (x, z)
        deg += 0.08
    return pts


def add_bowl_band(
    body: Body,
    a0: float,
    y0: float,
    a1: float,
    y1: float,
    part: str,
    *,
    segs: int = 72,
    sweep: float = SWEEP,
    face_down: bool = False,
) -> None:
    """Swept surface around the bowl from `(a0, y0)` to `(a1, y1)`."""
    bm, slot = body.bm, _slot(body, part)
    prev = None
    for k in range(segs + 1):
        deg = -sweep + 2 * sweep * k / segs
        x0, z0, n = ellipse_at(a0, deg)
        x1, z1, _ = ellipse_at(a1, deg)
        cur = (bm.verts.new(blender((x0, y0, z0))), bm.verts.new(blender((x1, y1, z1))))
        if prev:
            face = bm.faces.new((prev[0], cur[0], cur[1], prev[1]))
            face.material_index = slot
            face.smooth = False
            face.normal_update()
            want = blender((n[0], -0.6 if face_down else 0.5, n[1]))
            if face.normal.dot(want) < 0:
                face.normal_flip()
        prev = cur


def add_ellipse_plate(
    body: Body,
    cx: float,
    cz: float,
    ax: float,
    az: float,
    y: float,
    part: str,
    segs: int = 56,
) -> None:
    bm, slot = body.bm, _slot(body, part)
    centre = bm.verts.new(blender((cx, y, cz)))
    rim = [
        bm.verts.new(
            blender(
                (
                    cx + ax * math.sin(2 * math.pi * k / segs),
                    y,
                    cz + az * math.cos(2 * math.pi * k / segs),
                )
            )
        )
        for k in range(segs)
    ]
    for k in range(segs):
        face = bm.faces.new((centre, rim[(k + 1) % segs], rim[k]))
        face.material_index = slot
        face.smooth = False
        face.normal_update()
        if face.normal.z < 0:
            face.normal_flip()


def jitter(i: int, j: int) -> float:
    return ((i * 73856093) ^ (j * 19349663)) % 1000 / 1000.0


def fan_tone(k: int) -> str:
    return FAN_TONES[(k * 2654435761 >> 7) % len(FAN_TONES)]


def add_distant_fan(
    body: Body,
    at: Point,
    facing: Point,
    w: float,
    h: float,
    part: str,
    glow: str | None = None,
    *,
    two_sided: bool = False,
) -> None:
    """Single-triangle angular silhouette fan for the distant stadium bowl & pitch, with optional
    raised concert phone-light / lighter sparkle. Set `two_sided=True` for near-pitch fans seen
    from both `cam_wide` (+Z) and `reverse.png` (-Z)."""
    bm = body.bm
    x, y, z = at
    fx, _fy, fz = facing
    tx, tz = fz, -fx
    pts = (
        (x - tx * w * 0.5, y, z - tz * w * 0.5),
        (x + tx * w * 0.5, y, z + tz * w * 0.5),
        (x, y + h, z),
    )
    want = blender(facing)

    def _tri(tri_pts: Sequence[Point], mat: str, flip: bool = False) -> None:
        vs = [bm.verts.new(blender(p)) for p in tri_pts]
        f = bm.faces.new(vs)
        f.material_index = _slot(body, mat)
        f.smooth = False
        f.normal_update()
        target = -want if flip else want
        if f.normal.dot(target) < 0:
            f.normal_flip()

    _tri(pts, part, flip=False)
    if two_sided:
        off_z = -0.02
        _tri(
            ((pts[0][0], pts[0][1], pts[0][2] + off_z),
             (pts[1][0], pts[1][1], pts[1][2] + off_z),
             (pts[2][0], pts[2][1], pts[2][2] + off_z)),
            part,
            flip=True,
        )
    if glow:
        g_pts = (
            (x - tx * 0.11, y + h + 0.18, z - tz * 0.11),
            (x + tx * 0.11, y + h + 0.18, z + tz * 0.11),
            (x, y + h + 0.48, z),
        )
        _tri(g_pts, glow, flip=False)
        if two_sided:
            _tri(
                ((g_pts[0][0], g_pts[0][1], g_pts[0][2] - 0.02),
                 (g_pts[1][0], g_pts[1][1], g_pts[1][2] - 0.02),
                 (g_pts[2][0], g_pts[2][1], g_pts[2][2] - 0.02)),
                glow,
                flip=True,
            )


# ---------------------------------------------------------------------------
# Main Stadium Builder
# ---------------------------------------------------------------------------


def _pit_fans() -> tuple[tuple[float, float, int], ...]:
    """Dense crowd packed tightly along both wings of the stage, behind the walkable floor."""
    spots = []
    for side in (-1, 1):
        for r in range(5):
            for k in range(7):
                x = side * (2.55 + k * 0.42 + 0.18 * (r % 2))
                z = -2.22 - r * 0.36
                spots.append((round(x, 2), round(z, 2), (k + 2 * r + (side > 0)) % 6))
    return tuple(spots)


class Stadium:
    """The Punland Bowl: concert stage (`hit_stage`), twin-stack amp (`hit_amps`), packed close-up
    Punland crowd (`hit_crowd`), warm-bulb proscenium frame, side band LED screens, faceted mirror
    balls with translucent haze beams, 3D lighting truss, PA line-array speaker towers, and a
    Wembley-sized two-tier bowl with illuminated arch, FOH tower, wing jumbotrons and searchlights."""

    STEPS_X = (0.36, 0.76)
    STEP_DEPTH = 0.18

    FANS = (
        ("crowd-coat-blue", "crowd-fur-ginger", "cat", False, False),
        ("crowd-coat-brick", "crowd-fur-brown", "dog", True, False),
        ("crowd-coat-teal", "crowd-fur-cream", "rabbit", False, False),
        ("crowd-coat-mustard", "crowd-fur-black", "bird", False, False),
        ("crowd-coat-violet", "crowd-fur-grey", "cat", True, True),
        ("crowd-coat-green", "crowd-fur-brown", "bear", False, False),
    )

    SPOTS = (
        # Left of the aisle, packed in front of the stage (clear of start (-2.35,-0.59) & walkTo).
        (-2.48, -1.98, 0), (-2.05, -1.96, 1), (-1.62, -1.99, 2), (-1.20, -1.97, 3), (-0.80, -1.95, 4),
        (-2.30, -1.66, 5), (-1.86, -1.68, 3), (-1.42, -1.64, 0), (-0.98, -1.67, 1),
        (-2.50, -1.36, 2), (-2.08, -1.38, 4), (-1.64, -1.35, 5),
        (-2.95, -1.85, 3), (-3.35, -1.80, 0), (-3.75, -1.78, 4), (-3.15, -1.48, 2), (-3.60, -1.45, 5),
        # Right of stage steps (clear of steps at x 0.36..0.76, walkable aisle, and VIP deck x 2.0..4.15).
        (1.06, -2.02, 5), (1.44, -2.00, 2), (1.76, -1.98, 1),
    ) + _pit_fans()

    FRONT_ROW = (
        (-2.72, 3.40, 2, 1.02),
        (-2.22, 3.45, 3, 1.05),
        (-1.72, 3.32, 0, 1.02),
        (-1.20, 3.50, 2, 0.99),
        (-0.68, 3.36, 5, 1.04),
        (-0.15, 3.46, 0, 1.01),
        (0.38, 3.32, 3, 1.03),
        (0.90, 3.50, 5, 0.99),
        (1.42, 3.36, 2, 1.05),
        (1.95, 3.45, 0, 0.98),
        (2.45, 3.32, 3, 1.03),
        (2.88, 3.42, 5, 1.01),
    )

    HEAD = 1.3
    SIZES = (0.90, 0.86, 0.92, 0.84, 0.88, 0.95)

    def __init__(self, room: Room):
        self.room = room
        self.lens = room.lens
        self.wall = self.lens.depth_at(480)
        self.stage_front = self.lens.depth_at(522)
        self.deck = self.lens.at(640, 472, self.stage_front).y
        self.stage_x0 = self.lens.at(368, 474, self.stage_front).x
        self.stage_x1 = self.lens.at(912, 474, self.stage_front).x
        self.body = room.body()
        # The fans in the stands and on the pitch, apart from the rest (`sway_crowd`): they sway with
        # the close-up crowd when it sings along (schema 1.92), seen from `cam_wide`.
        self.far_fans = room.body()
        # Separate transparent-only body for volumetric light beams & stage haze (zero cast shadows!)
        self.beams = room.body()

    def y(self, row: float) -> float:
        return self.lens.at(640, row, self.wall).y

    def wx(self, px: float) -> float:
        return self.lens.at(px, 320, self.wall).x

    # -----------------------------------------------------------------------
    # 1. Ground & Stadium Pitch-Protection Deck (`floor`)
    # -----------------------------------------------------------------------

    def ground(self) -> None:
        """Walkable `floor` at y = 0 (ending at FRONT) dressed as modular dark stadium concert
        pitch-protection tiles with seams, a low-profile gaffer-taped audio cable spine leading
        back to Front of House, and side wing crowd barricades."""
        room, wall, body = self.room, self.wall, self.body
        room.floor([(-14.0, wall), (14.0, wall), (14.0, FRONT), (-14.0, FRONT)], "deck-a")
        # Front apron extending smoothly from FRONT into the pitch under cam_main
        body.plate([(-14.0, 0.0, FRONT), (14.0, 0.0, FRONT), (14.0, 0.0, 8.5), (-14.0, 0.0, 8.5)], "deck-a", UP)

        # Modular stadium concert floor tiles (0.95m x 0.95m) with crisp seams
        tile = 0.95
        seam = 0.014
        z, row = wall, 0
        while z < 7.5:
            z1 = min(7.5, z + tile)
            x, col = -6.65, 0
            while x < 6.65:
                x1 = min(6.65, x + tile)
                if (row + col) % 2 == 1:
                    body.plate(
                        [
                            (x + seam, 0.0014, z + seam),
                            (x1 - seam, 0.0014, z + seam),
                            (x1 - seam, 0.0014, z1 - seam),
                            (x + seam, 0.0014, z1 - seam),
                        ],
                        "deck-b",
                        UP,
                    )
                x, col = x1, col + 1
            body.plate(
                [(-6.65, 0.0020, z1 - seam * 0.5), (6.65, 0.0020, z1 - seam * 0.5),
                 (6.65, 0.0020, z1 + seam * 0.5), (-6.65, 0.0020, z1 + seam * 0.5)],
                "deck-seam",
                UP,
            )
            z, row = z1, row + 1
        for k in range(15):
            gx = -6.65 + k * tile
            body.plate(
                [(gx - seam * 0.5, 0.0020, wall), (gx + seam * 0.5, 0.0020, wall),
                 (gx + seam * 0.5, 0.0020, 7.5), (gx - seam * 0.5, 0.0020, 7.5)],
                "deck-seam",
                UP,
            )

        # Low-profile concert audio snake cable ramp running from stage centre toward FOH (flat enough to walk cleanly!)
        for rz0, rz1 in ((self.stage_front + 0.08, 0.0), (0.05, 5.8)):
            body.plate(
                [(-0.24, 0.0028, rz0), (0.24, 0.0028, rz0), (0.24, 0.0028, rz1), (-0.24, 0.0028, rz1)],
                "iron",
                UP,
            )
            for sx in (-0.18, 0.14):
                body.plate(
                    [(sx, 0.0036, rz0), (sx + 0.04, 0.0036, rz0), (sx + 0.04, 0.0036, rz1), (sx, 0.0036, rz1)],
                    "stage-edge",
                    UP,
                )
        # Subtle warm amber stage-spill strip hugging the immediate front foot of the stage
        self.beams.plate(
            [(-2.05, 0.004, self.stage_front), (2.05, 0.004, self.stage_front),
             (2.35, 0.004, self.stage_front + 0.55), (-2.35, 0.004, self.stage_front + 0.55)],
            "stage-glow.haze",
            UP,
        )

        # Side concert Mojo crowd barricades along the wings behind the walkable polygon
        for side in (-1, 1):
            bx0 = side * 2.25
            bx1 = side * 4.55
            lo_x, hi_x = min(bx0, bx1), max(bx0, bx1)
            bz = self.stage_front - 0.02
            add_box(body, (lo_x, 0.0, bz - 0.06), (hi_x, 0.72, bz + 0.02), "stage-steel", bevel=0.01)
            add_tube(body, [(lo_x, 0.74, bz - 0.01), (hi_x, 0.74, bz - 0.01)], 0.022, "chrome", sides=6)

    # -----------------------------------------------------------------------
    # 2. Raised Stage Steps & Floors (`stage-steps`, `floor_stage`, `floor_steps`)
    # -----------------------------------------------------------------------

    def stage_steps(self) -> None:
        """Dark-steel concert stage steps with warm-gold safety nosing and raised floor meshes."""
        deck, front, wall = self.deck, self.stage_front, self.wall
        x0, x1 = self.stage_x0, self.stage_x1
        z_back = wall + 0.02
        sx0, sx1 = self.STEPS_X
        treads = []
        steps = self.room.body()
        for i, height in enumerate((deck * 2 / 3, deck / 3)):
            z1 = front + self.STEP_DEPTH * (i + 1) + 0.035
            z0 = front if i == 0 else front + self.STEP_DEPTH * i + 0.035
            add_box(steps, (sx0, 0.0, z0), (sx1, height - 0.024, z1), "stage-steel", bevel=0.006)
            add_box(steps, (sx0 - 0.012, height - 0.024, z0), (sx1 + 0.012, height, z1 + 0.014), "stage-deck-alt", bevel=0.005)
            # Warm-gold concert safety nosing strip along the front lip of each tread
            add_box(steps, (sx0 - 0.012, height - 0.016, z1 + 0.004), (sx1 + 0.012, height + 0.002, z1 + 0.018), "stage-edge")
            treads.append((height, z0, z1 + 0.014))
        steps.finish("stage-steps")

        under = 0.003
        level = self.room.body()
        level.plate([(x0, deck - under, z_back), (x1, deck - under, z_back),
                     (x1, deck - under, front), (x0, deck - under, front)], "stage-deck", UP)
        level.finish("floor_stage")

        level = self.room.body()
        for height, z0, z1 in treads:
            y = height - under
            level.plate([(sx0, y, z0), (sx1, y, z0), (sx1, y, z1), (sx0, y, z1)], "stage-deck", UP)
        level.finish("floor_steps")

    def vip_area(self) -> None:
        """Raised velvet-roped VIP terrace on the right wing (`floor_vip`, `hit_vip`) where
        Punland's returning friends watch the show from `cam_main`."""
        vx0, vx1 = 2.02, 4.12
        vz0, vz1 = -2.28, -1.36
        vh = self.deck * 0.62
        body = self.body

        # Steel riser + crimson carpet deck + brass edging
        add_box(body, (vx0, 0.0, vz0), (vx1, vh - 0.036, vz1), "stage-steel", bevel=0.008)
        add_box(body, (vx0 - 0.02, vh - 0.036, vz0 - 0.02), (vx1 + 0.02, vh, vz1 + 0.02), "red-accent", bevel=0.006)
        add_box(body, (vx0 - 0.024, vh - 0.022, vz1 + 0.008), (vx1 + 0.024, vh + 0.004, vz1 + 0.028), "stage-edge")

        # Brass stanchions & draped crimson velvet ropes along the front lip
        post_xs = [vx0 + 0.12 + (vx1 - vx0 - 0.24) * i / 3 for i in range(4)]
        post_z = vz1 - 0.04
        post_h = 0.64
        for px in post_xs:
            add_lathe(body, px, post_z, [(vh, 0.055), (vh + 0.018, 0.048), (vh + 0.030, 0.020)], "brass-warm", sides=10)
            add_tube(body, [(px, vh + 0.025, post_z), (px, vh + post_h, post_z)], 0.016, "brass", sides=8)
            add_ellipsoid(body, (px, vh + post_h + 0.028, post_z), (0.032, 0.032, 0.032), "brass-warm", segs=8, rings=4)
        for i in range(len(post_xs) - 1):
            p0, p1 = post_xs[i], post_xs[i + 1]
            rope = [
                (p0 + (p1 - p0) * t, vh + post_h - 0.04 - 0.11 * math.sin(math.pi * t), post_z)
                for t in (k / 6 for k in range(7))
            ]
            add_tube(body, rope, 0.018, "red-accent", sides=6)

        # Crisp front fascia plaque with illuminated "VIP" lettering
        sx0, sx1 = 0.5 * (vx0 + vx1) - 0.44, 0.5 * (vx0 + vx1) + 0.44
        sy0, sy1 = 0.06, vh - 0.06
        add_box(body, (sx0, sy0, vz1 - 0.01), (sx1, sy1, vz1 + 0.036), "fascia", bevel=0.006)
        add_box(body, (sx0 + 0.02, sy1 - 0.018, vz1 + 0.030), (sx1 - 0.02, sy1 - 0.004, vz1 + 0.042), "brass")
        add_box(body, (sx0 + 0.02, sy0 + 0.004, vz1 + 0.030), (sx1 - 0.02, sy0 + 0.018, vz1 + 0.042), "brass")
        self.room.sign(
            "vip-sign",
            "VIP",
            "lamp-amber.sign",
            0.19,
            (0.5 * (vx0 + vx1), 0.5 * (sy0 + sy1), vz1 + 0.046),
            spacing=1.28,
        )

        # Walkable/standable floor mesh atop the VIP deck (`floor_vip`)
        under = 0.003
        vip_floor = self.room.body()
        vip_floor.plate(
            [(vx0, vh - under, vz0), (vx1, vh - under, vz0), (vx1, vh - under, vz1), (vx0, vh - under, vz1)],
            "red-accent",
            UP,
        )
        vip_floor.finish("floor_vip")

    # -----------------------------------------------------------------------
    # 3. Concert Stage (`hit_stage`) & Twin-Stack Amp (`hit_amps`)
    # -----------------------------------------------------------------------

    def stage(self) -> None:
        """Heavy dark-steel stadium concert stage (`hit_stage`) with truss-braced sub-stage bays,
        warm-gold apron nosing, 4 concert LED footlights with floor-wash pools, dual angled wedge
        monitors, ribbed-chrome vocal mic + setlist, sleek ribbed acoustic concert backdrop with
        vertical amber light accents, and sculpted twin-stack guitar amp (`hit_amps`)."""
        lens, wall, front, deck = self.lens, self.wall, self.stage_front, self.deck
        x0, x1 = self.stage_x0, self.stage_x1
        z_back = wall + 0.02
        stage = self.room.body()

        # --- 1. Modular Steel Concert Stage Riser ---
        nosing_h = 0.054
        skirt_top = deck - nosing_h
        add_box(stage, (x0, 0.0, z_back), (x1, skirt_top, front - 0.01), "stage-recess")
        # 6 steel truss-framed sub-stage bays across the front fascia
        n_bays = 6
        bay_w = (x1 - x0) / n_bays
        for i in range(n_bays):
            bx0 = x0 + i * bay_w
            bx1 = x0 + (i + 1) * bay_w
            # Outer perimeter rails
            add_box(stage, (bx0 + 0.02, 0.0, front - 0.025), (bx1 - 0.02, 0.042, front + 0.012), "stage-steel", bevel=0.005)
            add_box(stage, (bx0 + 0.02, skirt_top - 0.036, front - 0.025), (bx1 - 0.02, skirt_top, front + 0.012), "stage-steel", bevel=0.005)
            # Subtle diagonal steel truss X-brace inside each sub-stage bay
            add_tube(stage, [(bx0 + 0.045, 0.045, front - 0.004), (bx1 - 0.045, skirt_top - 0.038, front - 0.004)], 0.011, "truss-dark", sides=5)
            add_tube(stage, [(bx1 - 0.045, 0.045, front - 0.004), (bx0 + 0.045, skirt_top - 0.038, front - 0.004)], 0.011, "truss-dark", sides=5)
            # Warm recessed LED apron strip tucking cleanly under the lip
            add_box(stage, (bx0 + 0.06, skirt_top - 0.044, front - 0.012), (bx1 - 0.06, skirt_top - 0.034, front + 0.002), "lamp-amber")
        for i in range(n_bays + 1):
            px = x0 + i * bay_w
            pw = 0.028 if 0 < i < n_bays else 0.036
            add_box(stage, (max(x0 - 0.008, px - pw), 0.0, front - 0.022),
                    (min(x1 + 0.008, px + pw), skirt_top + 0.004, front + 0.018), "stage-frame", bevel=0.006)

        # Heavy dark-steel deck top slab + warm-gold bullnose concert safety edge
        add_box(stage, (x0 - 0.024, skirt_top, z_back), (x1 + 0.024, deck, front + 0.020), "stage-deck", bevel=0.008)
        brass_prof = [
            (deck + 0.002, front + 0.004),
            (deck + 0.002, front + 0.024),
            (deck - 0.008, front + 0.032),
            (deck - 0.024, front + 0.032),
            (deck - 0.024, front + 0.020),
            (deck - 0.006, front + 0.004),
        ]
        add_extrude_x(stage, x0 - 0.022, x1 + 0.022, brass_prof, "stage-edge", smooth=False)
        # Modular stage deck panel grid lines
        for k in range(1, 5):
            gx = x0 + (x1 - x0) * k / 5
            stage.plate([(gx - 0.006, deck + 0.002, z_back + 0.02), (gx + 0.006, deck + 0.002, z_back + 0.02),
                         (gx + 0.006, deck + 0.002, front - 0.01), (gx - 0.006, deck + 0.002, front - 0.01)], "deck-seam", UP)
        for k in range(1, 3):
            gz = z_back + (front - z_back) * k / 3
            stage.plate([(x0 + 0.02, deck + 0.002, gz - 0.006), (x1 - 0.02, deck + 0.002, gz - 0.006),
                         (x1 - 0.02, deck + 0.002, gz + 0.006), (x0 + 0.02, deck + 0.002, gz + 0.006)], "deck-seam", UP)

        # --- 2. Four Sleek Concert LED Footlight Bars (clear of stage steps!) ---
        for fl_px in (420, 562, 758, 868):
            fx = lens.at(fl_px, 474, front).x
            fz = front - 0.070
            hood = [
                (deck, fz + 0.048),
                (deck + 0.046, fz + 0.042),
                (deck + 0.074, fz + 0.012),
                (deck + 0.076, fz - 0.024),
                (deck + 0.056, fz - 0.024),
                (deck + 0.054, fz + 0.008),
                (deck + 0.008, fz + 0.026),
                (deck, fz + 0.026),
            ]
            add_extrude_x(stage, fx - 0.088, fx + 0.088, hood, "iron", smooth=False)
            add_box(stage, (fx - 0.094, deck, fz - 0.020), (fx - 0.082, deck + 0.068, fz + 0.046), "brass-warm", bevel=0.004)
            add_box(stage, (fx + 0.082, deck, fz - 0.020), (fx + 0.094, deck + 0.068, fz + 0.046), "brass-warm", bevel=0.004)
            add_box(stage, (fx - 0.068, deck + 0.044, fz - 0.026), (fx + 0.068, deck + 0.068, fz - 0.006), "bulbs", bevel=0.004)
            self.beams.plate(
                [(fx - 0.09, deck + 0.004, fz - 0.022), (fx + 0.09, deck + 0.004, fz - 0.022),
                 (fx + 0.14, deck + 0.004, fz - 0.22), (fx - 0.14, deck + 0.004, fz - 0.22)],
                "stage-glow.beam",
                UP,
            )

        # --- 3. Sleek Concert Acoustic Cyclorama Backdrop (flush behind back-row band at z <= wall + 0.08) ---
        bx0, bx1 = x0 + 0.02, x1 - 0.02
        by0, by1 = deck - 0.01, self.y(115)
        add_box(stage, (bx0, by0, wall - 0.04), (bx1, by1, wall + 0.02), "backdrop")
        # Vertical architectural acoustic slats / light baffles creating subtle depth without pub curtains
        n_ribs = 15
        for k in range(n_ribs):
            rx = bx0 + 0.08 + (bx1 - bx0 - 0.16) * k / (n_ribs - 1)
            add_box(stage, (rx - 0.028, by0 + 0.02, wall + 0.015), (rx + 0.028, by1 - 0.02, wall + 0.055), "backdrop-rib", bevel=0.006)
        # Subtle warm vertical concert LED accent bars flanking the backdrop edges
        for lx in (bx0 + 0.04, bx1 - 0.04):
            add_box(stage, (lx - 0.014, by0 + 0.12, wall + 0.025), (lx + 0.014, by1 - 0.12, wall + 0.062), "lamp-amber")
        # Horizontal concert back-truss LED horizon strip along the lower backdrop (glows behind band ankles!)
        add_box(stage, (bx0 + 0.08, deck + 0.04, wall + 0.02), (bx1 - 0.08, deck + 0.11, wall + 0.055), "screen-glow")

        # --- 4. Dual Angled Concert Wedge Floor Monitors ---
        for m_px, turn_deg in ((506, 13.0), (774, -13.0)):
            mx = lens.at(m_px, 474, front).x
            mz = front - 0.34
            mw = 0.195
            mrad = math.radians(turn_deg)
            mc, ms = math.cos(mrad), math.sin(mrad)

            def m_pt(lx: float, ly: float, lz: float) -> Point:
                return (mx + lx * mc - lz * ms, deck + ly, mz + lx * ms + lz * mc)

            w_yz = [(0.0, -0.13), (0.0, 0.13), (0.064, 0.15), (0.205, -0.025), (0.205, -0.13)]
            add_loft(stage, [[m_pt(-mw, y, z) for y, z in w_yz], [m_pt(mw, y, z) for y, z in w_yz]], "speaker-black")
            g_yz = [(0.076, 0.138), (0.192, -0.012), (0.198, -0.002), (0.082, 0.148)]
            add_loft(stage, [[m_pt(-mw + 0.024, y, z) for y, z in g_yz], [m_pt(mw - 0.024, y, z) for y, z in g_yz]], "speaker-grille")
            b_yz = [(0.130, 0.064), (0.142, 0.050), (0.146, 0.058), (0.134, 0.072)]
            add_loft(stage, [[m_pt(-mw + 0.026, y, z) for y, z in b_yz], [m_pt(mw - 0.026, y, z) for y, z in b_yz]], "iron")
            t_yz = [(0.188, -0.022), (0.205, -0.022), (0.205, -0.004), (0.188, -0.004)]
            add_loft(stage, [[m_pt(-0.036, y, z) for y, z in t_yz], [m_pt(0.036, y, z) for y, z in t_yz]], "brass")

        # --- 5. Ribbed-Chrome Vintage Vocal Microphone Stand + Setlist ---
        mx_mic = lens.at(594, 474, front).x
        mz_mic = front - 0.36
        base_prof = [
            (deck, 0.155), (deck + 0.014, 0.155), (deck + 0.036, 0.135),
            (deck + 0.050, 0.088), (deck + 0.056, 0.038), (deck + 0.090, 0.018),
        ]
        add_lathe(stage, mx_mic, mz_mic, base_prof, "iron", sides=14)
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.082, 0.034), (deck + 0.096, 0.034)], "brass", sides=10)
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.09, 0.014), (deck + 0.78, 0.014)], "iron", sides=8)
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.76, 0.022), (deck + 0.84, 0.022)], "chrome", sides=10)
        add_lathe(stage, mx_mic, mz_mic, [(deck + 0.84, 0.010), (deck + 1.24, 0.010)], "chrome", sides=8)
        add_ellipsoid(stage, (mx_mic, deck + 1.24, mz_mic), (0.020, 0.020, 0.020), "iron", segs=8, rings=4)
        add_tube(
            stage,
            [(mx_mic, deck + 1.24, mz_mic), (mx_mic + 0.01, deck + 1.26, mz_mic + 0.055),
             (mx_mic + 0.015, deck + 1.275, mz_mic + 0.11)],
            [0.010, 0.010, 0.012],
            "chrome",
            sides=8,
            smooth=True,
        )
        mic_c = (mx_mic + 0.018, deck + 1.325, mz_mic + 0.135)
        add_ellipsoid(stage, mic_c, (0.035, 0.048, 0.036), "chrome", segs=10, rings=5, rot_xyz=(-18, 0, 0))
        for dy_r in (-0.016, 0.0, 0.016):
            add_ellipsoid(stage, (mic_c[0], mic_c[1] + dy_r, mic_c[2] + 0.005),
                          (0.039, 0.006, 0.040), "amp-piping", segs=10, rings=3, rot_xyz=(-18, 0, 0))
        add_tube(
            stage,
            [
                (mic_c[0], mic_c[1] - 0.045, mic_c[2] - 0.01),
                (mx_mic + 0.040, deck + 1.00, mz_mic + 0.045),
                (mx_mic - 0.032, deck + 0.62, mz_mic + 0.02),
                (mx_mic + 0.032, deck + 0.25, mz_mic - 0.02),
                (mx_mic - 0.10, deck + 0.010, mz_mic - 0.15),
                (mx_mic - 0.22, deck + 0.010, mz_mic - 0.28),
            ],
            0.007,
            "cord",
            sides=5,
            smooth=True,
        )
        # Paper setlist sheet taped to the deck
        sl_x, sl_z = mx_mic + 0.25, mz_mic + 0.06
        stage.plate(
            [(sl_x - 0.08, deck + 0.004, sl_z - 0.10), (sl_x + 0.08, deck + 0.004, sl_z - 0.11),
             (sl_x + 0.09, deck + 0.004, sl_z + 0.10), (sl_x - 0.07, deck + 0.004, sl_z + 0.11)],
            "paper",
            UP,
        )
        for tz_s in (sl_z - 0.105, sl_z + 0.105):
            stage.plate(
                [(sl_x - 0.045, deck + 0.0055, tz_s - 0.015), (sl_x + 0.045, deck + 0.0055, tz_s - 0.015),
                 (sl_x + 0.045, deck + 0.0055, tz_s + 0.015), (sl_x - 0.045, deck + 0.0055, tz_s + 0.015)],
                "tape",
                UP,
            )

        # --- 6. Sculpted Twin-Stack Tube Guitar Amp (`hit_amps`, stage right) ---
        amps = self.room.body()
        ax0, az0 = lens.at(858, 474, front).x, z_back + 0.56
        ang = math.radians(-12.0)
        ca, sa = math.cos(ang), math.sin(ang)

        def amp_pt(lx: float, ly: float, lz: float) -> Point:
            return (ax0 + lx * ca - lz * sa, deck + ly, az0 + lx * sa + lz * ca)

        def amp_box(x0l: float, x1l: float, y0l: float, y1l: float, z0l: float, z1l: float, part: str, bevel: float = 0.0) -> None:
            if bevel > 0:
                b = min(bevel, (x1l - x0l) * 0.3, (y1l - y0l) * 0.3, (z1l - z0l) * 0.3)
                eps = min(b * 0.15, 0.0005)
                def ring_l(zl: float, bi: float) -> list[Point]:
                    ci = max(eps, b - bi)
                    return [
                        amp_pt(x0l + bi + ci, y0l + bi, zl), amp_pt(x1l - bi - ci, y0l + bi, zl),
                        amp_pt(x1l - bi, y0l + bi + ci, zl), amp_pt(x1l - bi, y1l - bi - ci, zl),
                        amp_pt(x1l - bi - ci, y1l - bi, zl), amp_pt(x0l + bi + ci, y1l - bi, zl),
                        amp_pt(x0l + bi, y1l - bi - ci, zl), amp_pt(x0l + bi, y0l + bi + ci, zl),
                    ]
                add_loft(amps, [ring_l(z0l, b * 0.8), ring_l(z0l + b, 0.0), ring_l(z1l - b, 0.0), ring_l(z1l, b * 0.8)], part)
            else:
                r0 = [amp_pt(x0l, y0l, z0l), amp_pt(x1l, y0l, z0l), amp_pt(x1l, y1l, z0l), amp_pt(x0l, y1l, z0l)]
                r1 = [amp_pt(x0l, y0l, z1l), amp_pt(x1l, y0l, z1l), amp_pt(x1l, y1l, z1l), amp_pt(x0l, y1l, z1l)]
                add_loft(amps, [r0, r1], part)

        cw, ch, cd = 0.29, 0.56, 0.17
        for fx_l in (-cw + 0.045, cw - 0.045):
            for fz_l in (-cd + 0.04, cd - 0.04):
                p = amp_pt(fx_l, 0.0, fz_l)
                add_lathe(amps, p[0], p[2], [(deck, 0.022), (deck + 0.024, 0.026)], "cord", sides=6)
        amp_box(-cw, cw, 0.022, ch, -cd, cd, "amp", bevel=0.020)
        for cx_l in (-cw, cw - 0.048):
            for cy_l in (0.022, ch - 0.048):
                amp_box(cx_l - 0.004, cx_l + 0.052, cy_l - 0.004, cy_l + 0.052, cd - 0.045, cd + 0.006, "chrome", bevel=0.007)
        gw, gy0, gy1 = cw - 0.036, 0.058, ch - 0.036
        amp_box(-gw - 0.010, gw + 0.010, gy0 - 0.010, gy1 + 0.010, cd - 0.01, cd + 0.008, "amp-piping", bevel=0.004)
        amp_box(-gw, gw, gy0, gy1, cd - 0.01, cd + 0.012, "amp-grille")
        for sx_l in (-gw * 0.46, gw * 0.46):
            for sy_l in (gy0 + (gy1 - gy0) * 0.27, gy0 + (gy1 - gy0) * 0.73):
                add_ellipsoid(amps, amp_pt(sx_l, sy_l, cd + 0.013), (0.085, 0.085, 0.004), "iron-mid", segs=12, rings=3, rot_xyz=(0, 12, 0))
                add_ellipsoid(amps, amp_pt(sx_l, sy_l, cd + 0.0155), (0.028, 0.028, 0.005), "iron", segs=8, rings=3, rot_xyz=(0, 12, 0))
        amp_box(-0.088, 0.088, gy0 + (gy1 - gy0) * 0.45, gy0 + (gy1 - gy0) * 0.54, cd + 0.016, cd + 0.024, "sign-gold", bevel=0.004)

        hw, hy0, hy1, hd = 0.265, ch + 0.004, ch + 0.225, 0.145
        amp_box(-hw, hw, hy0, hy1, -hd, hd, "amp", bevel=0.018)
        amp_box(-hw + 0.026, hw - 0.026, hy0 + 0.026, hy0 + 0.115, hd - 0.01, hd + 0.010, "brass-warm", bevel=0.004)
        amp_box(-hw + 0.026, hw - 0.026, hy0 + 0.125, hy1 - 0.026, hd - 0.01, hd + 0.008, "amp-grille")
        amp_box(-0.062, 0.062, hy0 + 0.152, hy1 - 0.044, hd + 0.006, hd + 0.016, "sign-gold", bevel=0.003)
        for k in range(6):
            kx = -hw + 0.056 + k * ((2 * hw - 0.195) / 5)
            add_ellipsoid(amps, amp_pt(kx, hy0 + 0.070, hd + 0.018), (0.013, 0.013, 0.012), "amp-piping", segs=6, rings=3)
        add_ellipsoid(amps, amp_pt(hw - 0.044, hy0 + 0.070, hd + 0.018), (0.013, 0.013, 0.012), "bulb", segs=6, rings=3)
        add_tube(
            amps,
            [amp_pt(-0.10, hy1 - 0.004, 0.0), amp_pt(-0.08, hy1 + 0.032, 0.0),
             amp_pt(0.0, hy1 + 0.042, 0.0), amp_pt(0.08, hy1 + 0.032, 0.0), amp_pt(0.10, hy1 - 0.004, 0.0)],
            0.013,
            "wood-dark",
            sides=6,
            smooth=True,
        )
        add_tube(
            amps,
            [
                amp_pt(-hw + 0.035, hy0 + 0.070, hd + 0.022),
                amp_pt(-hw - 0.03, hy0 - 0.10, hd + 0.08),
                amp_pt(-cw - 0.08, 0.02, cd + 0.05),
                (ax0 - 0.42, deck + 0.010, front - 0.42),
                (ax0 - 0.56, deck + 0.010, front - 0.56),
            ],
            0.0085,
            "cord",
            sides=5,
            smooth=True,
        )

        self.room.hotspot("stage", stage.finish("stage"))
        self.room.hotspot("amps", amps.finish("amps"), strict=False)

    # -----------------------------------------------------------------------
    # 4. Warm-Bulb Proscenium, Side LED Band Screens, Lighting Truss,
    #    Faceted Mirror Balls & PA Speaker Towers (`stage_set`)
    # -----------------------------------------------------------------------

    def _bulb_bar(self, a: Point, b: Point, step: float = 0.22) -> None:
        """Chamfered dark-steel marquee channel bar from `a` to `b` studded with warm bulbs in brass sockets."""
        body = self.body
        (x0, y0, z), (x1, y1, _) = a, b
        add_box(
            body,
            (min(x0, x1) - 0.065, min(y0, y1) - 0.065, z - 0.10),
            (max(x0, x1) + 0.065, max(y0, y1) + 0.065, z + 0.004),
            "stage-steel",
            bevel=0.012,
        )
        add_box(
            body,
            (min(x0, x1) - 0.042, min(y0, y1) - 0.042, z - 0.01),
            (max(x0, x1) + 0.042, max(y0, y1) + 0.042, z + 0.012),
            "stage-frame",
        )
        length = max(abs(x1 - x0), abs(y1 - y0))
        count = max(1, round(length / step))
        for k in range(count + 1):
            u = k / count
            bx, by = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            add_ellipsoid(body, (bx, by, z + 0.016), (0.046, 0.046, 0.016), "brass-warm", segs=6, rings=3, smooth=False)
            add_ellipsoid(body, (bx, by, z + 0.044), (0.040, 0.040, 0.032), "bulb", segs=6, rings=3, smooth=False)

    def _band_screen_art(
        self,
        cx: float,
        y_bot: float,
        y_top: float,
        half_w: float,
        z_face: float,
        variant: int,
        rot_y_deg: float = 0.0,
    ) -> None:
        """Draws a Punland indie-dusk LED concert screen showing dynamic, angular travel-poster
        silhouettes of the band against layered stage lighting — zero real band branding."""
        body = self.body
        h = y_top - y_bot
        piv = (cx, 0.5 * (y_bot + y_top), z_face)

        def s_poly(pts_uv: Sequence[tuple[float, float]], dz: float, part: str, thick: float = 0.010) -> None:
            """Extrudes an angular 2D silhouette polygon in screen UV (`ux` in [-1,1], `uy` in [0,1])."""
            front = [
                _rot_pt((cx + u * half_w, y_bot + v * h, z_face + dz + thick), rot_y_deg=rot_y_deg, pivot=piv)
                for u, v in pts_uv
            ]
            # Front-facing flat polygon on the LED screen (clean, zero boxy extrude artifacts)
            face_n = _rot_pt((0.0, 0.0, 1.0), rot_y_deg=rot_y_deg)
            body.plate(front, part, face_n)

        # 1. Layered indie-dusk concert backdrop bands on the glowing LED screen
        s_poly([(-1.0, 0.72), (1.0, 0.72), (1.0, 1.00), (-1.0, 1.00)], 0.000, "screen-glow.violet")
        s_poly([(-1.0, 0.34), (1.0, 0.34), (1.0, 0.73), (-1.0, 0.73)], 0.002,
               "screen-glow" if variant == 0 else "screen-glow.warm")
        s_poly([(-1.0, 0.00), (1.0, 0.00), (1.0, 0.35), (-1.0, 0.35)], 0.004, "stage-glow-bright")
        # Crisp diagonal concert spotlight fans sweeping across the LED canvas
        s_poly([(-0.92, 1.00), (-0.64, 1.00), (-0.12, 0.00), (-0.62, 0.00)], 0.007, "stage-glow-bright")
        s_poly([(0.56, 1.00), (0.86, 1.00), (0.48, 0.00), (0.08, 0.00)], 0.007, "bulb")

        # Glowing graphic equalizer / soundwave bars along the bottom strip
        eq_heights = (0.06, 0.11, 0.08, 0.14, 0.10, 0.15, 0.09, 0.12, 0.07)
        for idx, eh in enumerate(eq_heights):
            u0 = -0.90 + idx * (1.80 / len(eq_heights))
            u1 = u0 + 0.13
            s_poly([(u0, 0.014), (u1, 0.014), (u1, 0.014 + eh), (u0, 0.014 + eh)], 0.010,
                   "neon.teal" if idx % 2 == 0 else "lamp-amber")

        if variant == 0:
            # LEFT SCREEN: Dynamic angular Punland cat lead guitarist in 3/4 action silhouette!
            # Warm octagonal stage spotlight halo behind head & shoulders
            halo_uv = [
                (0.02 + 0.44 * math.cos(2 * math.pi * k / 12), 0.62 + 0.19 * math.sin(2 * math.pi * k / 12))
                for k in range(12)
            ]
            s_poly(halo_uv, 0.012, "stage-glow-bright")
            # Angular hunched rocker torso + flared jacket collar + bent strumming arm
            s_poly([
                (-0.32, 0.12), (0.28, 0.12), (0.34, 0.36), (0.46, 0.50),
                (0.24, 0.56), (0.14, 0.60), (-0.14, 0.60), (-0.28, 0.55),
                (-0.48, 0.44), (-0.36, 0.30),
            ], 0.016, "screen-ink")
            # Angular feline head in jaunty 3/4 tilt with cheek tufts & sharp cat ears!
            s_poly([
                (-0.14, 0.58), (0.14, 0.58), (0.26, 0.65), (0.22, 0.74),
                (0.28, 0.88), (0.08, 0.78), (-0.06, 0.78), (-0.24, 0.89),
                (-0.22, 0.74), (-0.28, 0.66),
            ], 0.018, "screen-ink")
            # Contoured double-cutaway electric guitar body + angled neck + pointed rock headstock!
            s_poly([
                (-0.62, 0.25), (-0.42, 0.19), (-0.12, 0.24), (0.04, 0.35),
                (-0.08, 0.43), (-0.28, 0.42), (-0.54, 0.38),
            ], 0.022, "screen-ink")
            s_poly([
                (-0.04, 0.35), (0.64, 0.58), (0.60, 0.63), (-0.08, 0.40),
            ], 0.022, "screen-ink")
            # Pointed angular headstock & fretting hand reaching high!
            s_poly([
                (0.60, 0.57), (0.86, 0.64), (0.78, 0.71), (0.58, 0.63),
            ], 0.022, "screen-ink")
            s_poly([
                (0.32, 0.46), (0.54, 0.55), (0.48, 0.60), (0.26, 0.51),
            ], 0.022, "screen-ink")
            # Crisp warm-gold pickguard & guitar highlight stripe (pure poster graphic!)
            s_poly([(-0.46, 0.27), (-0.16, 0.31), (-0.20, 0.35), (-0.48, 0.32)], 0.026, "bulb")
            s_poly([(-0.02, 0.38), (0.58, 0.58), (0.56, 0.60), (-0.04, 0.40)], 0.026, "screen-glow.warm")
        else:
            # RIGHT SCREEN: Vocalist leaning into boom mic + drummer behind angled cymbals!
            # Left figure: stylish tall-eared vocalist with sloped shoulders & raised singing pose
            s_poly([
                (-0.74, 0.12), (-0.30, 0.12), (-0.24, 0.42), (-0.34, 0.54),
                (-0.42, 0.57), (-0.56, 0.57), (-0.70, 0.50), (-0.78, 0.34),
            ], 0.016, "screen-ink")
            # Vocalist angular head & tall ears
            s_poly([
                (-0.62, 0.56), (-0.38, 0.56), (-0.32, 0.64), (-0.36, 0.72),
                (-0.30, 0.90), (-0.44, 0.75), (-0.54, 0.75), (-0.66, 0.91),
                (-0.64, 0.72), (-0.68, 0.64),
            ], 0.018, "screen-ink")
            # Angled boom mic stand & vocal mic capsule
            s_poly([(-0.18, 0.12), (-0.13, 0.12), (-0.07, 0.62), (-0.12, 0.62)], 0.022, "screen-ink")
            s_poly([(-0.34, 0.59), (-0.06, 0.55), (-0.06, 0.59), (-0.34, 0.63)], 0.022, "screen-ink")
            # Right figure: dynamic drummer with arms & drumsticks raised in V above tilted cymbals!
            s_poly([
                (0.16, 0.12), (0.72, 0.12), (0.66, 0.46), (0.86, 0.74),
                (0.76, 0.77), (0.56, 0.54), (0.34, 0.54), (0.14, 0.75),
                (0.05, 0.71), (0.22, 0.46),
            ], 0.016, "screen-ink")
            # Drummer angular head
            s_poly([
                (0.32, 0.53), (0.56, 0.53), (0.62, 0.62), (0.56, 0.72),
                (0.44, 0.76), (0.32, 0.72), (0.26, 0.62),
            ], 0.018, "screen-ink")
            # Tilted glowing golden cymbal & drum-kit rim silhouette in front of drummer
            s_poly([(0.04, 0.36), (0.36, 0.42), (0.34, 0.45), (0.02, 0.39)], 0.024, "bulb")
            s_poly([(0.54, 0.38), (0.88, 0.33), (0.86, 0.36), (0.52, 0.41)], 0.024, "bulb")
            # Crisp 4-point concert star glint above centre
            s_poly([(0.02, 0.88), (0.05, 0.81), (0.12, 0.79), (0.05, 0.77),
                    (0.02, 0.70), (-0.01, 0.77), (-0.08, 0.79), (-0.01, 0.81)], 0.024, "stage-glow-bright")

    def stage_set(self) -> None:
        """The Punland Bowl main stage proscenium seen in `cam_main`: warm-bulb marquee frame,
        `PUNLAND BOWL` illuminated header crest, two side LED band video screens, 3D lighting
        truss with 7 par-cans & translucent volumetric beams, faceted mirror balls throwing beams
        through haze, and angled PA line-array speaker towers either side."""
        body, beams, wall = self.body, self.beams, self.wall
        m = self.lens.metres(wall)
        top = self.y(66)       # ~3.30 m
        z = wall + 0.07
        inner = 2.18           # cleanly frames stage x0..x1 (-1.93..+1.93)
        outer = 3.92           # inner edge of speaker towers

        # Structural proscenium backing (only spanning the portal, NOT a giant black wall blocking the sky!)
        add_box(body, (-outer - 0.18, 0.0, wall - 0.35), (outer + 0.18, top + 0.12, wall - 0.04), "stage-steel", bevel=0.02)
        add_box(body, (-inner - 0.06, 0.0, wall - 0.06), (inner + 0.06, top, z - 0.08), "night")

        # --- 1. Warm-Bulb Proscenium Frame ---
        self._bulb_bar((-outer, top, z), (outer, top, z), step=0.22)
        for x in (-outer, outer, -inner, inner):
            self._bulb_bar((x, 0.30, z), (x, top, z), step=0.22)
        for side in (-1, 1):
            self._bulb_bar((side * inner, 0.72, z), (side * outer, 0.72, z), step=0.22)

        # --- 2. Illuminated `PUNLAND BOWL` Crown Marquee atop the proscenium ---
        my0, my1 = top + 0.09, top + 0.44
        mx0, mx1 = -1.78, 1.78
        add_box(body, (mx0 - 0.06, my0 - 0.03, z - 0.14), (mx1 + 0.06, my1 + 0.04, z + 0.02), "stage-steel", bevel=0.015)
        add_box(body, (mx0, my0, z - 0.02), (mx1, my1, z + 0.045), "fascia", bevel=0.008)
        # Gold marquee trim bars top & bottom
        add_box(body, (mx0 + 0.04, my1 - 0.035, z + 0.04), (mx1 - 0.04, my1 - 0.015, z + 0.055), "brass")
        add_box(body, (mx0 + 0.04, my0 + 0.015, z + 0.04), (mx1 - 0.04, my0 + 0.035, z + 0.055), "brass")
        # Side diagonal wing brackets tying the crown sign to the proscenium top
        for side in (-1, 1):
            add_tube(body, [(side * 1.84, my0 + 0.05, z - 0.04), (side * 2.18, top + 0.04, z - 0.04)], 0.028, "truss", sides=6)
            add_ellipsoid(body, (side * 1.56, 0.5 * (my0 + my1), z + 0.052), (0.042, 0.042, 0.016), "bulb", segs=6, rings=3, smooth=False)
        self.room.sign(
            "punland-bowl-marquee",
            "PUNLAND BOWL",
            "lamp-amber.sign",
            28.0 * m,
            (0.0, 0.5 * (my0 + my1) - 0.005, z + 0.058),
            spacing=1.24,
        )

        # --- 3. Two Side LED Video Screens Showing the Band ---
        for side in (-1, 1):
            cx = side * 0.5 * (outer + inner)
            hw = 0.5 * (outer - inner) - 0.16
            sy0, sy1 = 0.88, top - 0.18
            # Chamfered dark-steel LED wall housing + glowing teal/amber accent border
            add_box(body, (cx - hw - 0.07, sy0 - 0.06, z - 0.12), (cx + hw + 0.07, sy1 + 0.06, z - 0.02), "stage-frame", bevel=0.015)
            add_box(body, (cx - hw - 0.025, sy0 - 0.025, z - 0.03), (cx + hw + 0.025, sy1 + 0.025, z - 0.01), "neon.teal" if side < 0 else "neon")
            self._band_screen_art(cx, sy0, sy1, hw, z - 0.012, variant=0 if side < 0 else 1)

        # --- 4. 3D Box Lighting Truss, 7 Sculpted Par-Cans & Translucent Volumetric Haze Beams ---
        tz = wall + 0.56
        ty_lo, ty_hi = top - 0.34, top - 0.10
        tx0, tx1 = -inner + 0.08, inner - 0.08
        # 3-chord triangular silver-steel truss
        for py, pz in ((ty_lo, tz), (ty_hi, tz), (0.5 * (ty_lo + ty_hi), tz - 0.18)):
            add_tube(body, [(tx0, py, pz), (tx1, py, pz)], 0.020, "truss", sides=6)
        n_diag = 14
        for k in range(n_diag):
            xa = tx0 + (tx1 - tx0) * k / n_diag
            xb = tx0 + (tx1 - tx0) * (k + 1) / n_diag
            ya, yb = (ty_lo, ty_hi) if k % 2 == 0 else (ty_hi, ty_lo)
            add_tube(body, [(xa, ya, tz), (xb, yb, tz)], 0.009, "truss-dark", sides=5)
            add_tube(body, [(xa, ty_lo, tz), (xb, 0.5 * (ty_lo + ty_hi), tz - 0.18)], 0.008, "truss-dark", sides=4)
        # Rigging hoist chains rising from truss into upper canopy
        for hx in (-1.65, 0.0, 1.65):
            add_tube(body, [(hx, ty_hi, tz), (hx, top + 1.8, tz)], 0.014, "truss-dark", sides=5)

        # 7 concert par-can spotlights with yokes, barn-door hoods, glowing lenses & translucent beams
        for k in range(7):
            u = k / 6.0
            sx = tx0 + 0.24 + (tx1 - tx0 - 0.48) * u
            aim_x = (0.5 - u) * 0.55
            # Clamp yoke & angled spotlight barrel
            add_tube(body, [(sx, ty_lo, tz), (sx, ty_lo - 0.06, tz)], 0.010, "chrome", sides=5)
            add_box(body, (sx - 0.068, ty_lo - 0.11, tz - 0.014), (sx + 0.068, ty_lo - 0.055, tz + 0.014), "truss-dark", bevel=0.004)
            p_back = (sx - aim_x * 0.10, ty_lo - 0.07, tz - 0.06)
            p_front = (sx + aim_x * 0.14, ty_lo - 0.23, tz + 0.04)
            add_tube(body, [p_back, p_front], [0.052, 0.072], "iron", sides=10)
            lens_mat = "bulb" if k % 2 == 0 else "screen-glow"
            add_ellipsoid(body, p_front, (0.056, 0.032, 0.056), lens_mat, segs=8, rings=3, smooth=False)
            # Soft translucent volumetric beam cones bathing the backdrop & stage edges cleanly
            if k in (0, 2, 4, 6):
                beam_mat = "stage-glow.beam" if k in (0, 6) else "screen-glow.beam"
                b_end = (sx + (k - 3) * 0.18, self.deck + 0.01, wall + 0.14)
                add_beam_cone(beams, p_front, b_end, 0.055, 0.38, beam_mat, sides=6)

        # --- 5. Faceted Mirror Balls Throwing Translucent Light Shafts Through Haze ---
        for side in (-1, 1):
            bx, by, bz = side * 3.12, top - 0.06, wall + 0.88
            # Suspension rigging cable & ceiling motor canister
            add_tube(body, [(bx, by + 0.22, bz), (bx, by + 1.65, bz)], 0.013, "truss", sides=5)
            add_lathe(body, bx, bz, [(by + 0.21, 0.045), (by + 0.30, 0.055)], "iron-mid", sides=8, smooth=False)
            # Sparkling angular faceted mirror ball
            add_mirror_ball(body, (bx, by, bz), 0.21, segs=12, rings=7)
            # Graceful translucent silver & warm specular rays reaching all the way to the ground/wings
            # (never ending bluntly in mid-air or cutting across the band's faces!)
            ray_targets = (
                (bx - side * 1.45, 0.0, bz + 0.45, "mirror-light.beam", 0.018, 0.18),
                (bx - side * 0.55, 0.0, bz + 0.55, "stage-glow.beam", 0.016, 0.15),
                (bx + side * 1.35, 0.0, bz + 0.35, "mirror-light.beam", 0.018, 0.16),
                (bx - side * 2.15, 0.36, bz - 0.28, "mirror-light.beam", 0.014, 0.14),
            )
            for tx, ty, tz_t, b_mat, r0, r1 in ray_targets:
                add_beam_cone(beams, (bx, by, bz), (tx, ty, tz_t), r0, r1, b_mat, sides=5)

        # --- 6. Sculpted Stadium PA Line-Array Speaker Towers Either Side ---
        for side in (-1, 1):
            sx, sz = side * 4.35, -2.30
            yaw = side * -15.0  # angled slightly inward so grilles read heroically in cam_main!
            piv = (sx, 0.0, sz)
            # Heavy steel baseplate + 4-chord box truss mast rising into the upper stage wing
            add_box(body, (sx - 0.30, 0.0, sz - 0.30), (sx + 0.30, 0.08, sz + 0.30), "stage-steel", bevel=0.01, rot_y_deg=yaw, pivot=piv)
            for dx in (-0.15, 0.15):
                for dz in (-0.15, 0.15):
                    p0 = _rot_pt((sx + dx, 0.08, sz + dz), rot_y_deg=yaw, pivot=piv)
                    p1 = _rot_pt((sx + dx, 5.4, sz + dz), rot_y_deg=yaw, pivot=piv)
                    add_tube(body, [p0, p1], 0.020, "truss", sides=5)
            # Horizontal & diagonal lattice rungs along the truss mast
            for k in range(11):
                y0 = 0.35 + k * 0.44
                y1 = y0 + 0.44
                pa = _rot_pt((sx - 0.15, y0, sz + 0.15), rot_y_deg=yaw, pivot=piv)
                pb = _rot_pt((sx + 0.15, y1, sz + 0.15), rot_y_deg=yaw, pivot=piv)
                pc = _rot_pt((sx - 0.15, y0, sz - 0.15), rot_y_deg=yaw, pivot=piv)
                pd = _rot_pt((sx + 0.15, y0, sz + 0.15), rot_y_deg=yaw, pivot=piv)
                add_tube(body, [pa, pb], 0.010, "truss-dark", sides=4)
                add_tube(body, [pc, pd], 0.010, "truss-dark", sides=4)
            # Cantilever flybar bumper overhanging forward from mast top
            add_box(body, (sx - 0.40, 3.82, sz - 0.24), (sx + 0.40, 3.94, sz + 0.42), "truss", bevel=0.01, rot_y_deg=yaw, pivot=piv)
            # Curved J-hang line array of 7 chamfered PA speaker enclosures
            for k in range(7):
                y_box = 3.68 - k * 0.295
                z_curve = sz + 0.18 - (k * k) * 0.008
                tilt = -k * 3.2
                bpiv = _rot_pt((sx, y_box, z_curve), rot_y_deg=yaw, pivot=piv)
                # Main matte-black bevelled speaker box
                add_box(
                    body,
                    (sx - 0.40, y_box - 0.25, z_curve - 0.26),
                    (sx + 0.40, y_box, z_curve + 0.22),
                    "speaker-black",
                    bevel=0.022,
                    rot_x_deg=tilt,
                    rot_y_deg=yaw,
                    pivot=bpiv,
                )
                # Recessed acoustic grille face catching the toon light
                add_box(
                    body,
                    (sx - 0.34, y_box - 0.22, z_curve + 0.19),
                    (sx + 0.34, y_box - 0.03, z_curve + 0.24),
                    "speaker-grille",
                    bevel=0.008,
                    rot_x_deg=tilt,
                    rot_y_deg=yaw,
                    pivot=bpiv,
                )
                # Chrome rigging link tabs on each side of the enclosure
                for lx_r in (-0.41, 0.38):
                    add_box(
                        body,
                        (sx + lx_r, y_box - 0.20, z_curve + 0.06),
                        (sx + lx_r + 0.03, y_box - 0.05, z_curve + 0.14),
                        "chrome",
                        rot_x_deg=tilt,
                        rot_y_deg=yaw,
                        pivot=bpiv,
                    )
                if k in (0, 3, 6):
                    add_box(
                        body,
                        (sx + 0.28 * (-side), y_box - 0.08, z_curve + 0.235),
                        (sx + 0.28 * (-side) + 0.03, y_box - 0.05, z_curve + 0.25),
                        "lamp-amber",
                        rot_x_deg=tilt,
                        rot_y_deg=yaw,
                        pivot=bpiv,
                    )
            # Ground-stacked dual sub-bass cabinets at the tower base
            for k in range(2):
                sy0 = 0.08 + k * 0.56
                add_box(body, (sx - 0.44, sy0, sz - 0.30), (sx + 0.44, sy0 + 0.53, sz + 0.32),
                        "speaker-black", bevel=0.022, rot_y_deg=yaw, pivot=piv)
                add_box(body, (sx - 0.38, sy0 + 0.05, sz + 0.28), (sx + 0.38, sy0 + 0.48, sz + 0.34),
                        "speaker-grille", bevel=0.008, rot_y_deg=yaw, pivot=piv)

    # -----------------------------------------------------------------------
    # 5. Wembley-Sized Stadium Bowl, Stage Superstructure, Arch, FOH & Sky
    # -----------------------------------------------------------------------

    def bowl(self) -> None:
        """Full open-air Wembley-sized bowl visible from `reverse.png` and `cam_wide`."""
        body = self.body
        # Exterior dark night ground & stadium pitch ellipse
        add_box(body, (-200.0, -0.25, -180.0), (200.0, -0.14, 210.0), "outside")
        add_ellipse_plate(body, 0.0, BOWL_Z, PITCH_AX + 3.0, PITCH_AZ + 3.0, -0.04, "pitch")

        self.sky_and_skyline()
        self.stands()
        self.wembley_arch()
        self.foh_booth()
        self.pitch_crowd()
        self.stage_end()

    def sky_and_skyline(self) -> None:
        """Full 360-degree stepped indie-dusk night sky ring, distant Punland skyline silhouettes
        in STYLE.md's depth ramp, and crisp low-poly diamond stars (no flat void from any view)."""
        body = self.body
        r_sky = 165.0
        segs = 32
        cz = BOWL_Z
        # 3 stepped flat sky horizon bands around the full 360-degree perimeter
        bands = (
            (-6.0, 12.0, "night-low"),
            (12.0, 42.0, "night-mid"),
            (42.0, 145.0, "night"),
        )
        bm = body.bm
        for y0, y1, part in bands:
            slot = _slot(body, part)
            ring0 = [
                bm.verts.new(blender((r_sky * math.sin(2 * math.pi * k / segs), y0, cz + r_sky * math.cos(2 * math.pi * k / segs))))
                for k in range(segs)
            ]
            ring1 = [
                bm.verts.new(blender((r_sky * math.sin(2 * math.pi * k / segs), y1, cz + r_sky * math.cos(2 * math.pi * k / segs))))
                for k in range(segs)
            ]
            for k in range(segs):
                kn = (k + 1) % segs
                f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
                f.material_index = slot
                f.smooth = False
                f.normal_update()
                cx_f = math.sin(2 * math.pi * (k + 0.5) / segs)
                cz_f = math.cos(2 * math.pi * (k + 0.5) / segs)
                if f.normal.dot(blender((-cx_f, 0.0, -cz_f))) < 0:
                    f.normal_flip()

        # Distant Punland city skyline silhouette blocks ringing the outside horizon behind the stadium
        r_city = 142.0
        for k in range(36):
            ang = 2 * math.pi * k / 36
            bx = r_city * math.sin(ang)
            bz = cz + r_city * math.cos(ang)
            bh = 7.0 + ((k * 13) % 13)
            bw = 4.8 + ((k * 7) % 5)
            part = "skyline-near" if k % 2 == 0 else "skyline-far"
            add_box(body, (bx - bw, -1.0, bz - 3.5), (bx + bw, bh, bz + 3.5), part, rot_y_deg=math.degrees(ang))

        # Crisp 2-triangle diamond stars scattered across the upper night sky dome (only ~240 tris total!)
        slot_star = _slot(body, "bulb")
        for i in range(110):
            ang = ((i * 137.5) % 360.0) * math.pi / 180.0
            sy = 26.0 + (i * 29) % 105
            sr = r_sky - 3.0
            sx = sr * math.sin(ang)
            sz = cz + sr * math.cos(ang)
            tx, tz = math.cos(ang), -math.sin(ang)
            s = 0.55 + (i % 3) * 0.22
            pts = (
                (sx, sy + s, sz),
                (sx + tx * s, sy, sz + tz * s),
                (sx, sy - s, sz),
                (sx - tx * s, sy, sz - tz * s),
            )
            f = bm.faces.new([bm.verts.new(blender(p)) for p in pts])
            f.material_index = slot_star
            f.smooth = False
            f.normal_update()
            if f.normal.dot(blender((-math.sin(ang), 0.0, -math.cos(ang)))) < 0:
                f.normal_flip()

    def stands(self) -> None:
        """Two Wembley-scale curved concrete stand tiers with illuminated LED ribbon fascia,
        concourse boxes, radial concrete aisle stairways, vomitory portals, packed glittering fans,
        cantilevered roof trusses and floodlight pods."""
        body = self.body
        aisle_degs = tuple(-132.0 + k * 22.0 for k in range(13))

        for t_idx, tier in enumerate(TIERS):
            (a0, y0), (a1, y1), rows, part = tier["from"], tier["to"], tier["rows"], tier["part"]
            # Concrete seating bowl slope, front fascia wall, back parapet
            add_bowl_band(body, a0, y0, a1, y1, part, segs=72)
            add_bowl_band(body, a0, tier["foot"], a0, y0, "stand-edge", segs=72)
            add_bowl_band(body, a1, y1, a1, y1 + 1.5, "stand-edge", segs=72)

            # Illuminated LED stadium fascia ribbon along the front lip of both tiers!
            ribbon_mat = "lamp-amber" if t_idx == 1 else "screen-glow"
            add_bowl_band(body, a0 - 0.15, y0 - 0.55, a0 - 0.15, y0 - 0.10, ribbon_mat, segs=72)

            # Radial concrete aisle stairways & recessed vomitory portals
            for adeg in aisle_degs:
                xa0, za0, n0 = ellipse_at(a0 + 0.1, adeg)
                xa1, za1, _ = ellipse_at(a1 - 0.1, adeg)
                tx, tz = -n0[1], n0[0]
                hw = 0.65
                bm = body.bm
                p0 = (xa0 - tx * hw, y0 + 0.08, za0 - tz * hw)
                p1 = (xa0 + tx * hw, y0 + 0.08, za0 + tz * hw)
                p2 = (xa1 + tx * hw, y1 + 0.08, za1 + tz * hw)
                p3 = (xa1 - tx * hw, y1 + 0.08, za1 - tz * hw)
                f = bm.faces.new([bm.verts.new(blender(p)) for p in (p0, p1, p2, p3)])
                f.material_index = _slot(body, "stand-aisle")
                f.smooth = False
                f.normal_update()
                if f.normal.dot(blender((n0[0], 0.8, n0[1]))) < 0:
                    f.normal_flip()
                # Flush vomitory portal opening embedded halfway up each tier (no protruding cubes!)
                xv, zv, nv = ellipse_at(0.5 * (a0 + a1), adeg)
                yv = 0.5 * (y0 + y1) + 0.10
                add_box(body, (xv - 0.85, yv, zv - 0.35), (xv + 0.85, yv + 0.75, zv + 0.35), "concourse-dark",
                        rot_y_deg=adeg)
                add_box(body, (xv - 0.92, yv + 0.72, zv - 0.38), (xv + 0.92, yv + 0.92, zv + 0.38), "stand-edge",
                        rot_y_deg=adeg)

            # Packed glittering fans along every tier row (leaving the concrete aisles crisp!)
            for r in range(rows):
                f_u = (r + 0.5) / rows
                a = a0 + (a1 - a0) * f_u
                y = y0 + (y1 - y0) * f_u
                for k, (x, z, n, deg) in enumerate(ellipse_ring(a, 0.76)):
                    if any(abs(deg - ad) < 1.8 for ad in aisle_degs):
                        continue
                    h = jitter(k, r + t_idx * 31)
                    gl_hash = (k * 13 + r * 7 + t_idx * 5) % 14
                    glow = "bulb" if gl_hash == 0 else ("screen-glow" if gl_hash == 7 else None)
                    add_distant_fan(
                        self.far_fans,
                        (x, y, z),
                        (n[0], 0.0, n[1]),
                        0.54,
                        0.78 + 0.18 * h,
                        fan_tone(k * 5 + r * 3 + t_idx),
                        glow=glow,
                    )

        # Mid-tier executive concourse shadow band with softly glowing amber concourse windows
        add_bowl_band(body, 15.6, 9.6, 15.6, 12.6, "concourse-dark", segs=72)
        for k, (x, z, n, deg) in enumerate(ellipse_ring(15.2, 4.2)):
            if k % 2 == 0:
                add_box(body, (x - 1.1, 10.3, z - 0.25), (x + 1.1, 11.7, z + 0.25), "window-glow", rot_y_deg=deg)

        # Cantilevered stadium roof canopy, inner soffit ring, radial roof ribs & floodlight banks
        top = TIERS[-1]
        a_out, y_roof = top["to"][0] + 1.2, top["to"][1] + 5.2
        a_in = a_out - 9.5
        add_bowl_band(body, a_in, y_roof, a_out, y_roof + 1.2, "roof", segs=72)
        add_bowl_band(body, a_in, y_roof - 0.8, a_in, y_roof, "roof-rib", segs=72)
        # Underside soffit so looking up from reverse.png shows a solid canopy ceiling!
        add_bowl_band(body, a_in, y_roof - 0.15, a_out, y_roof + 1.0, "roof", segs=72, face_down=True)

        # Radial cantilever steel roof trusses + exterior columns
        for k, (x_in, z_in, _n, deg) in enumerate(ellipse_ring(a_in, 10.5)):
            x_out, z_out, _ = ellipse_at(a_out, deg)
            add_tube(body, [(x_in, y_roof - 0.2, z_in), (x_out, y_roof + 0.9, z_out)], 0.22, "roof-rib", sides=5)
            if k % 2 == 0:
                add_box(body, (x_out - 0.45, top["to"][1], z_out - 0.45),
                        (x_out + 0.45, y_roof + 0.9, z_out + 0.45), "roof-rib")
        # Floodlight pod clusters ringing the inner roof rim
        for x, z, n, deg in ellipse_ring(a_in - 0.3, 8.2):
            tx, tz = -n[1], n[0]
            add_box(body, (x - 1.4, y_roof - 1.1, z - 0.45), (x + 1.4, y_roof - 0.55, z + 0.45),
                    "stage-steel", rot_y_deg=deg)
            for dk in (-1, 0, 1):
                lx, lz = x + tx * dk * 0.85, z + tz * dk * 0.85
                add_box(body, (lx - 0.32, y_roof - 1.28, lz - 0.32), (lx + 0.32, y_roof - 0.92, lz + 0.32), "bulb")

    def wembley_arch(self) -> None:
        """Iconic sweeping illuminated stadium arch soaring over the Punland Bowl (inspired by
        Wembley), glowing softly along its underside spine and framed cleanly inside `cam_wide`."""
        body = self.body
        arch_z = -3.5
        span_x = 46.0
        base_y = 22.0
        peak_y = 33.5
        segs = 24
        spine_main = []
        spine_glow = []
        for k in range(segs + 1):
            u = -1.0 + 2.0 * k / segs
            x = span_x * u
            arch_h = math.sqrt(max(0.0, 1.0 - u * u))
            y = base_y + (peak_y - base_y) * (arch_h ** 0.85)
            z = arch_z - 3.0 * arch_h
            spine_main.append((x, y, z))
            spine_glow.append((x, y - 0.55, z + 0.25))
        add_tube(body, spine_main, 0.78, "arch-steel", sides=6)
        add_tube(body, spine_glow, 0.28, "mirror-light", sides=5)
        # Diagonal steel stay cables tying the arch down to the stage canopy & bowl roof ring
        for idx in (4, 7, 10, 14, 17, 20):
            ax, ay, az = spine_main[idx]
            rx = ax * 0.86
            rz = az + 12.0
            add_tube(body, [(ax, ay - 0.35, az), (rx, 29.8, rz)], 0.08, "arch-shade", sides=4)

    def foh_booth(self) -> None:
        """Front-of-House sound & lighting mixing tower out in the middle of the pitch (`z = 26.5`),
        anchoring `reverse.png` and `cam_wide` with glowing mixing desks and `FRONT OF HOUSE` header."""
        body = self.body
        cx, cz = 0.0, 26.5
        hw, hd, h_deck, h_roof = 2.7, 2.0, 1.15, 4.1
        # Elevated dark-steel mixing platform & perimeter crowd barrier
        add_box(body, (cx - hw, 0.0, cz - hd), (cx + hw, h_deck, cz + hd), "stage-steel", bevel=0.05)
        add_box(body, (cx - hw - 0.35, 0.0, cz - hd - 0.35), (cx + hw + 0.35, 1.05, cz - hd - 0.20), "stage-frame")
        # 4 corner truss posts + angled concert canopy tent roof
        for sx in (-hw + 0.16, hw - 0.16):
            for sz in (-hd + 0.16, hd - 0.16):
                add_tube(body, [(cx + sx, h_deck, cz + sz), (cx + sx, h_roof, cz + sz)], 0.09, "truss", sides=5)
        add_box(body, (cx - hw - 0.3, h_roof, cz - hd - 0.3), (cx + hw + 0.3, h_roof + 0.42, cz + hd + 0.3), "roof", bevel=0.06)
        # Glowing sound & lighting mixing consoles facing the stage (-Z)
        add_box(body, (cx - 1.9, h_deck, cz - 0.9), (cx + 1.9, h_deck + 0.92, cz + 0.5), "iron", bevel=0.04)
        for mx_c, m_col in ((-1.15, "screen-glow"), (0.0, "bulb"), (1.15, "neon.teal")):
            add_box(body, (cx + mx_c - 0.45, h_deck + 0.92, cz - 0.65),
                    (cx + mx_c + 0.45, h_deck + 1.02, cz + 0.15), m_col)
        # Front-of-House fascia header facing the stage (-Z, visible in reverse.png!)
        add_box(body, (cx - 2.3, h_roof - 0.58, cz - hd - 0.14), (cx + 2.3, h_roof + 0.04, cz - hd + 0.04), "fascia", bevel=0.03)
        add_box(body, (cx - 2.2, h_roof - 0.56, cz - hd - 0.16), (cx + 2.2, h_roof - 0.50, cz - hd - 0.12), "brass")
        self.room.sign(
            "foh-sign",
            "FRONT OF HOUSE",
            "lamp-amber.sign",
            0.34,
            (cx, h_roof - 0.27, cz - hd - 0.17),
            turn=(0.0, 180.0, 0.0),
            spacing=1.2,
        )
        # Twin follow-spot lights atop the FOH roof aiming back toward the stage
        for fx in (-1.3, 1.3):
            add_tube(body, [(cx + fx, h_roof + 0.42, cz - 0.8), (cx + fx, h_roof + 0.82, cz - 0.8)], 0.06, "truss", sides=5)
            add_ellipsoid(body, (cx + fx, h_roof + 0.90, cz - 0.95), (0.18, 0.14, 0.24), "bulb", segs=6, rings=3, smooth=False)

    def pitch_crowd(self) -> None:
        """Organic, surging sea of stadium fans filling the entire pitch (no rigid grid, no empty
        V-notch in `wide.png`, while staying cleanly outside `cam_main`'s frustum!). Includes
        golden-circle & central cable-spine crowd barriers."""
        body = self.body
        # Golden-circle curved barrier ring + central cable-spine barrier corridor to FOH
        for side in (-1, 1):
            add_box(body, (side * 0.65, 0.0, 5.2), (side * 0.78, 0.78, 24.0), "stage-frame")
        # Subtle curved pit divider barrier at z ~ 14m
        for k in range(18):
            a0 = -62.0 + k * (124.0 / 18)
            a1 = a0 + 124.0 / 18
            if abs(0.5 * (a0 + a1)) < 5.0:
                continue
            r_gc = 15.5
            p0 = (r_gc * math.sin(math.radians(a0)), 0.72, -1.0 + r_gc * math.cos(math.radians(a0)))
            p1 = (r_gc * math.sin(math.radians(a1)), 0.72, -1.0 + r_gc * math.cos(math.radians(a1)))
            add_tube(body, [p0, p1], 0.06, "chrome", sides=4)

        # Organic jittered pitch crowd
        step = 0.84
        nz = int((PITCH_AZ * 2) / step)
        nx = int((PITCH_AX * 2) / step)
        for j in range(nz):
            z_base = BOWL_Z - PITCH_AZ + 0.6 + j * step
            for i in range(nx):
                x_base = -PITCH_AX + 0.6 + i * step + (0.36 if j % 2 else 0.0)
                jx = (jitter(i * 3 + 7, j * 5 + 11) - 0.5) * 0.44
                jz = (jitter(i * 11 + 3, j * 7 + 19) - 0.5) * 0.44
                x, z = x_base + jx, z_base + jz
                # Inside pitch ellipse
                if (x / PITCH_AX) ** 2 + ((z - BOWL_Z) / PITCH_AZ) ** 2 > 0.96:
                    continue
                # Clear of stage superstructure
                if z < self.wall + 1.4 and abs(x) < 22.0:
                    continue
                # Clear of walkable front pit & cam_main's bottom frustum (fans at z > 4.4 are below cam_main's view!)
                if z < 4.4 and abs(x) < 5.3:
                    continue
                # Clear of FOH booth & central cable corridor
                if 23.8 < z < 29.4 and abs(x) < 3.4:
                    continue
                if 4.4 <= z <= 24.0 and abs(x) < 0.85:
                    continue
                h = jitter(i, j)
                gl_hash = (i * 11 + j * 5) % 16
                glow = "bulb" if gl_hash == 0 else ("screen-glow" if gl_hash == 8 else None)
                add_distant_fan(
                    self.far_fans,
                    (x, 0.0, z),
                    (0.0, 0.0, 1.0),
                    0.56,
                    1.02 + 0.24 * h,
                    fan_tone(i * 7 + j * 3),
                    glow=glow,
                    two_sided=(z < 30.0),
                )

    def stage_end(self) -> None:
        """Monumental concert stage-end superstructure rising seamlessly behind and around the
        inner stage: steel scaffold towers, arched concert canopy roof with giant `PUNLAND BOWL`
        roof sign, angled stadium wing jumbotron screens showing the band, delay PA arrays, and
        translucent sky-sweeping searchlight cones."""
        body, beams = self.body, self.beams
        back = self.wall - 2.4

        # Main dark-steel concert pavilion shell & overarching truss roof canopy
        add_box(body, (-22.5, 0.0, back - 1.8), (22.5, 14.8, back), "roof")
        add_box(body, (-23.2, 14.8, back - 2.0), (23.2, 16.8, back + 2.2), "roof", bevel=0.18)
        add_box(body, (-23.4, 14.5, back + 1.8), (23.4, 15.1, back + 2.4), "stage-edge")
        # Monumental centre-bay concert LED light-matrix & sunburst truss above the inner proscenium
        # (sits at y = 4.6..14.2, invisible to cam_main, making wide.png & overview.png shine!)
        for k in range(7):
            lx = -5.0 + k * (10.0 / 6)
            add_box(body, (lx - 0.09, 4.6, back - 0.02), (lx + 0.09, 14.2, back + 0.16), "truss-dark")
            if k in (1, 3, 5):
                add_box(body, (lx - 0.12, 5.2, back + 0.14), (lx + 0.12, 13.6, back + 0.24),
                        "lamp-amber" if k == 3 else "screen-glow")
        for ry in (5.2, 8.0, 10.8, 13.6):
            add_box(body, (-5.5, ry - 0.10, back + 0.04), (5.5, ry + 0.10, back + 0.22), "truss")
        # Concentric warm-gold chevron light accent framing the centre stage bay from wide view
        for side in (-1, 1):
            add_tube(body, [(0.0, 12.6, back + 0.26), (side * 4.8, 6.2, back + 0.26)], 0.16, "bulb", sides=5)
            add_tube(body, [(0.0, 10.4, back + 0.26), (side * 3.6, 5.6, back + 0.26)], 0.12, "screen-glow", sides=5)
        # 6 heavy silver-steel concert scaffold towers framing the wings & centre bay
        for tx in (-22.2, -16.2, -6.2, 6.2, 16.2, 22.2):
            add_box(body, (tx - 0.55, 0.0, back - 0.1), (tx + 0.55, 15.0, back + 1.6), "truss", bevel=0.05)
            # Cross-bracing bays on the outer towers
            for r in range(5):
                ry0, ry1 = 1.0 + r * 2.7, 3.7 + r * 2.7
                add_tube(body, [(tx - 0.45, ry0, back + 1.65), (tx + 0.45, ry1, back + 1.65)], 0.08, "truss-dark", sides=4)

        # Warm stadium roof-edge floodlights spanning the full 44m stage canopy
        for k in range(21):
            lx = -21.0 + k * 42.0 / 20
            add_box(body, (lx - 0.32, 15.15, back + 2.25), (lx + 0.32, 15.65, back + 2.55), "bulb")

        # Huge illuminated `PUNLAND BOWL` roof crest sign visible from `cam_wide`!
        add_box(body, (-10.8, 16.8, back + 0.5), (10.8, 19.8, back + 1.6), "fascia", bevel=0.12)
        add_box(body, (-10.9, 19.65, back + 1.4), (10.9, 19.95, back + 1.8), "brass")
        add_box(body, (-10.9, 16.65, back + 1.4), (10.9, 16.95, back + 1.8), "brass")
        self.room.sign(
            "punland-bowl-roof",
            "PUNLAND BOWL",
            "lamp-amber.sign",
            2.15,
            (0.0, 18.3, back + 1.75),
            spacing=1.22,
        )

        # Giant angled Stadium Wing Jumbotron LED Screens (matching the inner screens' Punland band art!)
        for side in (-1, 1):
            cx = side * 11.2
            yaw = side * -12.0
            piv = (cx, 8.6, back + 0.4)
            # Steel screen housing + warm-gold / teal LED bezel
            add_box(body, (cx - 4.3, 4.4, back - 0.2), (cx + 4.3, 12.8, back + 0.35), "stage-steel",
                    bevel=0.12, rot_y_deg=yaw, pivot=piv)
            add_box(body, (cx - 4.05, 4.65, back + 0.22), (cx + 4.05, 12.55, back + 0.42),
                    "neon.teal" if side < 0 else "neon", rot_y_deg=yaw, pivot=piv)
            self._band_screen_art(cx, 4.85, 12.35, 3.80, back + 0.44, variant=0 if side < 0 else 1, rot_y_deg=yaw)

        # Suspended outer wing delay PA clusters
        for side in (-1, 1):
            px = side * 19.2
            for k in range(5):
                py = 13.0 - k * 1.1
                add_box(body, (px - 1.3, py - 0.9, back + 0.6), (px + 1.3, py, back + 1.9),
                        "speaker-black", bevel=0.06, rot_x_deg=-k * 4.0)
                add_box(body, (px - 1.1, py - 0.8, back + 1.82), (px + 1.1, py - 0.1, back + 1.98),
                        "speaker-grille", rot_x_deg=-k * 4.0)

        # 8 dramatic translucent volumetric sky-sweeping searchlight cones fanning from the stage roof!
        searchlights = (
            (-18.5, 34.0, "stage-glow.sky"),
            (-13.0, 22.0, "screen-glow.sky"),
            (-7.5, 11.0, "stage-glow.sky"),
            (-2.5, 4.0, "stage-glow.sky"),
            (2.5, -4.0, "stage-glow.sky"),
            (7.5, -11.0, "stage-glow.sky"),
            (13.0, -22.0, "screen-glow.sky"),
            (18.5, -34.0, "stage-glow.sky"),
        )
        for sx, lean, b_mat in searchlights:
            p0 = (sx, 16.8, back + 0.9)
            rad = math.radians(lean)
            p1 = (sx - math.sin(rad) * 85.0, 16.8 + math.cos(rad) * 85.0, back - 12.0)
            add_beam_cone(beams, p0, p1, 0.32, 3.4, b_mat, sides=6)

    # -----------------------------------------------------------------------
    # 6. Close-Up Packed Punland Crowd (`hit_crowd`)
    # -----------------------------------------------------------------------

    def crowd(self) -> None:
        """Packed close-up Punland fans (`hit_crowd`) using linked duplicates for single-draw
        instancing. Sculpted angular animals (cats, dogs, rabbits, birds, bears) with coats,
        collars/scarves, tails, ears/beaks, angular eyes for `reverse.png`, and raised lighters
        and glowing phone screens."""
        kinds = [self._fan(i, *spec) for i, spec in enumerate(self.FANS)]
        fans = []
        for n, (x, z, kind) in enumerate(self.SPOTS):
            obj = bpy.data.objects.new(f"fan-{n:02d}", kinds[kind])
            bpy.context.scene.collection.objects.link(obj)
            turn = math.radians(((n * 37) % 66) - 33)
            obj.location = blender((x, 0.0, z))
            obj.rotation_euler = (0.0, 0.0, math.pi + turn)
            fans.append(obj)
        for n, (x, z, kind, head_y) in enumerate(self.FRONT_ROW):
            obj = bpy.data.objects.new(f"fan-front-{n:02d}", kinds[kind])
            bpy.context.scene.collection.objects.link(obj)
            turn = math.radians(((n * 53) % 46) - 23)
            obj.location = blender((x, head_y - self.HEAD * self.SIZES[kind], z))
            obj.rotation_euler = (0.0, 0.0, math.pi + turn)
            fans.append(obj)
        self.room.hotspot("crowd", *fans)

    def _fan(self, index: int, coat: str, fur: str, ears: str, cheering: bool, phone: bool) -> bpy.types.Mesh:
        body = self.room.body()
        legs = "crowd-legs"
        accents = ("curtain-trim", "paper", "poster-red", "case-blue", "wood-warm", "poster-teal")
        trim = accents[index % len(accents)]
        shoe = "wood-dark" if index % 2 == 0 else "iron"

        # Shoes & tapered legs
        for side in (-1, 1):
            sx = 0.088 * side
            body.hull(
                [
                    (sx - 0.044, 0.0, -0.065), (sx + 0.044, 0.0, -0.065),
                    (sx - 0.048, 0.0, 0.085), (sx + 0.048, 0.0, 0.085),
                    (sx - 0.032, 0.0, 0.135), (sx + 0.032, 0.0, 0.135),
                    (sx - 0.038, 0.065, -0.050), (sx + 0.038, 0.065, -0.050),
                    (sx - 0.036, 0.058, 0.070), (sx + 0.036, 0.058, 0.070),
                    (sx - 0.020, 0.032, 0.125), (sx + 0.020, 0.032, 0.125),
                ],
                shoe,
            )
            body.hull(limb((sx, 0.055, -0.005), (sx * 1.04, 0.34, 0.015), 0.048, 0.064, sides=6), legs)
            body.hull(limb((sx * 1.04, 0.32, 0.015), (sx * 1.02, 0.62, 0.0), 0.064, 0.082, sides=6), legs)

        # Shaped torso + jacket hem + collar or trailing scarf
        pelvis = ring((0.0, 0.56, 0.0), 0.185, 0.115, 0.34)
        waist = ring((0.0, 0.72, 0.005), 0.165, 0.105, 0.36)
        chest = ring((0.0, 0.96, 0.01), 0.215, 0.128, 0.32)
        shoulder = ring((0.0, 1.07, 0.0), 0.195, 0.108, 0.36)
        neck_base = ring((0.0, 1.13, 0.0), 0.095, 0.085, 0.38)
        body.hull(pelvis + waist, coat)
        body.hull(waist + chest + shoulder, coat)
        body.hull(shoulder + neck_base, coat)
        body.hull(ring((0.0, 0.57, 0.0), 0.192, 0.122, 0.34) + ring((0.0, 0.62, 0.0), 0.184, 0.116, 0.34), trim)
        if index % 2 == 0:
            body.hull(
                ring((0.0, 1.09, -0.02), 0.118, 0.105, 0.35) + ring((0.0, 1.19, -0.04), 0.126, 0.092, 0.35),
                trim,
            )
        else:
            body.hull(ring((0.0, 1.08, 0.0), 0.124, 0.115, 0.35) + ring((0.0, 1.17, 0.0), 0.116, 0.108, 0.35), trim)
            body.hull(
                [
                    (-0.045, 1.10, -0.10), (0.045, 1.10, -0.10),
                    (-0.055, 0.80, -0.145), (0.035, 0.80, -0.145),
                    (-0.045, 1.10, -0.13), (0.045, 1.10, -0.13),
                    (-0.055, 0.80, -0.165), (0.035, 0.80, -0.165),
                ],
                trim,
            )

        if ears in ("cat", "dog"):
            body.hull(limb((0.0, 0.60, -0.10), (0.07 * (1 if index % 2 == 0 else -1), 0.44, -0.22), 0.034, 0.022, sides=5), fur)
        elif ears == "rabbit":
            add_ellipsoid(body, (0.0, 0.58, -0.14), (0.055, 0.052, 0.055), fur, segs=6, rings=3)

        # Articulated arms, cuffs, mittens & concert lighter or glowing phone screen
        for side in (-1, 1):
            up = cheering and side == 1
            sh = (0.205 * side, 1.03, 0.0)
            if up:
                elbow = (0.295 * side, 1.24, 0.04)
                wrist = (0.255 * side, 1.54, 0.06)
                hand_tip = (0.245 * side, 1.63, 0.07)
            else:
                elbow = (0.255 * side, 0.82, -0.025)
                wrist = (0.225 * side, 0.62, 0.075)
                hand_tip = (0.215 * side, 0.55, 0.115)
            body.hull(limb(sh, elbow, 0.064, 0.050, sides=6), coat)
            body.hull(limb(elbow, wrist, 0.049, 0.038, sides=6), coat)
            body.hull(limb(wrist, (wrist[0] * 0.99, wrist[1] + (0.025 if up else -0.025), wrist[2]), 0.044, 0.042, sides=6), trim)
            body.hull(limb(wrist, hand_tip, 0.040, 0.026, sides=6), fur)
            if up:
                if phone:
                    add_box(body, (hand_tip[0] - 0.032, hand_tip[1] + 0.005, hand_tip[2] - 0.012),
                            (hand_tip[0] + 0.032, hand_tip[1] + 0.105, hand_tip[2] + 0.012), "iron", bevel=0.004)
                    add_box(body, (hand_tip[0] - 0.026, hand_tip[1] + 0.014, hand_tip[2] - 0.015),
                            (hand_tip[0] + 0.026, hand_tip[1] + 0.096, hand_tip[2] + 0.015), "screen-glow")
                else:
                    add_box(body, (hand_tip[0] - 0.016, hand_tip[1] - 0.01, hand_tip[2] - 0.012),
                            (hand_tip[0] + 0.016, hand_tip[1] + 0.045, hand_tip[2] + 0.012), "chrome", bevel=0.003)
                    add_ellipsoid(body, (hand_tip[0], hand_tip[1] + 0.072, hand_tip[2]), (0.018, 0.034, 0.018), "bulbs", segs=6, rings=3)

        # Angular multi-faceted species head + crisp eyes for reverse.png
        head = self.HEAD
        body.hull(limb((0.0, 1.11, 0.0), (0.0, head - 0.10, 0.005), 0.058, 0.052, sides=6), fur)
        jaw = ring((0.0, head - 0.11, 0.015), 0.092, 0.095, 0.36)
        cheeks = ring((0.0, head - 0.01, 0.015), 0.142, 0.132, 0.34)
        brow = ring((0.0, head + 0.075, 0.010), 0.130, 0.124, 0.36)
        crown = ring((0.0, head + 0.145, -0.005), 0.088, 0.088, 0.38)
        body.hull(jaw + cheeks, fur)
        body.hull(cheeks + brow + crown, fur)
        # Subtle flush angular eyes on front face (+Z) so front-row fans read cleanly in reverse.png
        for side in (-1, 1):
            add_box(body, (side * 0.052 - 0.012, head + 0.020, 0.136),
                    (side * 0.052 + 0.012, head + 0.042, 0.150), "crowd-eye")

        if ears == "cat":
            for side in (-1, 1):
                body.hull(
                    [
                        (0.038 * side, head + 0.115, 0.035), (0.128 * side, head + 0.095, 0.015),
                        (0.118 * side, head + 0.275, -0.010), (0.082 * side, head + 0.115, -0.055),
                    ],
                    fur,
                )
        elif ears == "dog":
            for side in (-1, 1):
                body.hull(
                    [
                        (0.115 * side, head + 0.105, 0.025), (0.145 * side, head + 0.095, -0.045),
                        (0.165 * side, head - 0.075, 0.015), (0.125 * side, head - 0.065, -0.050),
                    ],
                    fur,
                )
            body.hull(limb((0.0, head - 0.03, 0.11), (0.0, head - 0.05, 0.21), 0.055, 0.034, sides=5), fur)
        elif ears == "rabbit":
            for side in (-1, 1):
                body.hull(
                    limb((0.058 * side, head + 0.12, -0.01), (0.095 * side, head + 0.38, -0.025), 0.036, 0.024, sides=5),
                    fur,
                )
        elif ears == "bird":
            body.hull(limb((0.0, head + 0.01, 0.12), (0.0, head - 0.02, 0.235), 0.040, 0.012, sides=5), "crowd-beak")
            body.hull(
                [(0.0, head + 0.13, 0.03), (-0.022, head + 0.12, -0.06), (0.022, head + 0.12, -0.06), (0.0, head + 0.23, -0.04)],
                fur,
            )
        elif ears == "bear":
            for side in (-1, 1):
                add_ellipsoid(body, (0.115 * side, head + 0.135, -0.005), (0.048, 0.048, 0.032), fur, segs=6, rings=3)
            body.hull(limb((0.0, head - 0.03, 0.11), (0.0, head - 0.045, 0.185), 0.052, 0.036, sides=5), "paper")

        s = self.SIZES[index]
        for v in body.bm.verts:
            v.co *= s
        mesh = bpy.data.meshes.new(f"fan-kind-{index}")
        body.bm.to_mesh(mesh)
        body.bm.free()
        for part in body.slots:
            mesh.materials.append(self.room.materials[part])
        return mesh


def wide_camera(eye: Point, at: Point, fov: float) -> bpy.types.Object:
    """Scene camera `cam_wide` at `eye` looking at `at`, `fov` degrees high."""
    cam = bpy.data.objects.new("cam_wide", bpy.data.cameras.new("cam_wide"))
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(fov)
    cam.data.clip_start = 0.1
    cam.data.clip_end = 400
    cam.location = blender(eye)
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (Vector(blender(at)) - Vector(blender(eye))).to_track_quat("-Z", "Y")
    bpy.context.scene.collection.objects.link(cam)
    return cam


def _render_extra_previews(room: Room, bowl: Stadium, folder: str) -> None:
    """Renders `wide.png` (`cam_wide`), `band.png` (band on stage from `cam_main`), and a mid-bowl
    pull-back angle (`bowl-angle.png`) after `room.previews()` has staged toon lighting."""
    # `wide.png` from cam_wide (the band ending's pullBack destination)
    cam_wide = bpy.data.objects["cam_wide"]
    render(os.path.join(folder, "wide.png"), cam_wide, SCENE_WIDTH, SCENE_HEIGHT)

    # `bowl-angle.png`: dramatic three-quarter aerial view of the stadium bowl & stage
    angle_cam = room.shot("bowl-angle", Vector((42.0, 28.0, 56.0)), Vector((0.0, 4.0, 4.0)), 44.0)
    render(os.path.join(folder, "bowl-angle.png"), angle_cam, SCENE_WIDTH, SCENE_HEIGHT)

    # `band.png`: full band playing on the stage from `cam_main` to verify lighting & framing
    placed: list[bpy.types.Object] = []
    lineup = (
        ("characters/protagonist.glb", {"x": -0.10, "z": -2.80}),
        ("characters/mariah-carrot.glb", {"x": -0.95, "z": -2.60}),
        ("characters/elvis-parsley.glb", {"x": 0.25, "z": -3.35}),
        ("characters/hare-styles.glb", {"x": 0.90, "z": -2.55}),
        ("characters/bob-marrow.glb", {"x": -0.85, "z": -3.00}),
    )
    # Hide the lone start-position protagonist temporarily so he only appears singing on stage
    start_players = [o for o in bpy.data.objects if o.parent is None and o.type == "ARMATURE"]
    for sp in start_players:
        for ch in [sp, *sp.children_recursive]:
            ch.hide_render = True
    for file_rel, at in lineup:
        root = room.place(file_rel, at)
        root.location.z = bowl.deck  # glTF +Y = Blender +Z
        placed.append(root)
    cam_main = bpy.data.objects["cam_main"]
    render(os.path.join(folder, "band.png"), cam_main, SCENE_WIDTH, SCENE_HEIGHT)
    for root in placed:
        for obj in [root, *root.children_recursive]:
            bpy.data.objects.remove(obj)
    for sp in start_players:
        for ch in [sp, *sp.children_recursive]:
            ch.hide_render = False


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("stadium", COLOURS)
    for name, (hex_col, alpha) in TRANSPARENT_GLOWS.items():
        room.materials[name] = material(name, hex_col, alpha=alpha)

    bowl = Stadium(room)
    bowl.ground()
    bowl.stage()
    bowl.stage_steps()
    bowl.vip_area()
    bowl.stage_set()
    bowl.bowl()
    bowl.body.finish("stadium")
    bowl.beams.finish("stadium-beams")
    bowl.crowd()
    sway = bpy.data.objects.new("sway_crowd", None)
    bpy.context.scene.collection.objects.link(sway)
    bowl.far_fans.finish("crowd-far").parent = sway
    room.camera()
    wide_camera(WIDE_EYE, WIDE_AT, WIDE_FOV)

    export_glb(os.path.abspath(args.out), cameras=True)

    if args.previews:
        # Stand any character placed on the stage footprint atop `bowl.deck` during previews/closeups.
        orig_place = room.place

        def place_on_stage(file: str, at: dict) -> bpy.types.Object:
            root = orig_place(file, at)
            pt = room.ground(at)
            if bowl.stage_x0 <= pt.x <= bowl.stage_x1 and pt.z <= bowl.stage_front + 0.05:
                root.location.z = bowl.deck
            elif 2.02 <= pt.x <= 4.12 and -2.28 <= pt.z <= -1.36:
                root.location.z = bowl.deck * 0.62
            return root

        room.place = place_on_stage  # type: ignore[method-assign]
        out_dir = os.path.abspath(args.previews)
        room.previews(out_dir)
        _render_extra_previews(room, bowl, out_dir)


if __name__ == "__main__":
    main()
