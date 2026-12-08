"""The beetroot cop's keys, object/cop-keys (#612): a chunky brass split ring holding three big
old-fashioned brass keys (staggered in length and warded bits) and a beetroot-shaped fob in the
cop's crimson and leaf green (matching art/blender/cop.py), with `anchor_grip` at the ring.

    blender -b --factory-startup --python art/blender/cop-keys.py -- \\
        --out frontend/public/models/objects/cop-keys.glb \\
        [--previews docs/screenshots/blender/cop-keys]

Built from scratch every run, <= 2,000 tris, glTF axes (+Y up, +Z front), origin at base centre
(y = 0).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, anchor, blender, gltf
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import Place, box, lathe, placed, rest, same

# STYLE.md palette + cop.py beetroot colours.
COLOURS = {
    "brass": "#E3C58A",         # STYLE.md Sign gold: main bright brass ring & centre key
    "brass-warm": "#C99A54",    # STYLE.md Lamp amber: aged brass side key & collars
    "brass-deep": "#9A6E38",    # Tarnished antique brass: third key & fob clasp
    "beetroot": "#C8483B",      # STYLE.md Poster red / cop.py: plump beetroot fob bulb
    "beetroot-deep": "#A23A30", # cop.py shade: beetroot root tip & crown collar
    "leaves": "#3E5E44",        # STYLE.md Leaf / cop.py: beetroot fob crown leaves
    "stalks": "#2F4A36",        # STYLE.md Stem / cop.py: backing leaf & stems
}

#: Centre of the brass split ring before resting on y = 0.
RING_Y = 0.168
RING_R = 0.026


def _slot(body: Body, part: str) -> int:
    if part not in body.slots:
        body.slots.append(part)
    return body.slots.index(part)


def add_tube(
    body: Body,
    pts: list[tuple[float, float, float]],
    radius: float | list[float],
    part: str,
    place: Place = same,
    sides: int = 6,
    closed: bool = False,
) -> None:
    """Continuous flat-shaded tube along `pts` with mitered rings (no sawtooth seams)."""
    bm = body.bm
    slot = _slot(body, part)
    radii = [radius] * len(pts) if isinstance(radius, (int, float)) else list(radius)
    wpts = [blender(place(p)) for p in pts]
    n = len(wpts)
    rings = []
    # Keep a consistent reference normal along the loop for twist-free frames.
    ref = Vector((0, 0, 1))
    prev_u: Vector | None = None
    for i in range(n):
        if closed:
            t = (wpts[(i + 1) % n] - wpts[(i - 1) % n]).normalized()
        elif i == 0:
            t = (wpts[1] - wpts[0]).normalized()
        elif i == n - 1:
            t = (wpts[-1] - wpts[-2]).normalized()
        else:
            t = (wpts[i + 1] - wpts[i - 1]).normalized()
        if prev_u is None:
            up = ref if abs(t.dot(ref)) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up).normalized()
        else:
            # Parallel-transport previous frame to avoid sudden flips.
            u = prev_u - t * prev_u.dot(t)
            if u.length < 1e-5:
                up = ref if abs(t.dot(ref)) < 0.9 else Vector((1, 0, 0))
                u = t.cross(up).normalized()
            else:
                u.normalize()
        v = t.cross(u).normalized()
        prev_u = u
        r = radii[i]
        rings.append([
            bm.verts.new(wpts[i] + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r)
            for k in range(sides)
        ])

    faces = []
    pairs = list(zip(rings, rings[1:] + ([rings[0]] if closed else [])))
    for a, b in pairs:
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((a[k], a[j], b[j], b[k])))
    if not closed:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
        faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_split_ring(body: Body) -> None:
    """Chunky brass split key ring in the XY plane at (0, RING_Y, 0)."""
    sides = 16
    pts = []
    for k in range(sides + 3):
        a = 2 * math.pi * k / sides
        z = -0.0020 + 0.0040 * (k / (sides + 2))
        pts.append((RING_R * math.cos(a), RING_Y + RING_R * math.sin(a), z))
    add_tube(body, pts, 0.0038, "brass", sides=6, closed=False)


def add_key(
    body: Body,
    place: Place,
    length: float,
    part: str,
    collar_part: str,
    bit_teeth: list[tuple[float, float, float]],
    bow_r: float = 0.017,
) -> None:
    """One chunky vintage brass key hanging downward (-Y) from its bow eyelet at the origin.

    `bit_teeth` is a list of (y_from_tip, height, width) notches along +X near the bottom tip.
    """
    # Small top eyelet loop connecting to the split ring.
    eye = [
        (0.0055 * math.cos(t), -0.004 + 0.0055 * math.sin(t), 0.0)
        for t in (2 * math.pi * k / 8 for k in range(8))
    ]
    add_tube(body, eye, 0.0022, collar_part, place=place, sides=4, closed=True)

    # Clean octagonal vintage bow (head) hanging below the eyelet.
    bow_cy = -0.009 - bow_r
    bow_pts = [
        (bow_r * math.cos(t), bow_cy + bow_r * 0.92 * math.sin(t), 0.0)
        for t in (2 * math.pi * k / 8 for k in range(8))
    ]
    add_tube(body, bow_pts, 0.0044, part, place=place, sides=6, closed=True)
    # Decorative side finials on the bow.
    for sx in (-1.0, 1.0):
        box(
            body,
            (sx * (bow_r - 0.001), bow_cy - 0.0038, -0.0046),
            (sx * (bow_r + 0.0055), bow_cy + 0.0038, 0.0046),
            collar_part,
            place=place,
        )

    # Stepped collar below bow.
    shaft_top = bow_cy - bow_r - 0.001
    lathe(
        body,
        [
            (shaft_top - 0.010, 0.0045),
            (shaft_top - 0.008, 0.0078),
            (shaft_top - 0.002, 0.0078),
            (shaft_top, 0.0055),
        ],
        collar_part,
        place=place,
        sides=8,
    )

    # Main key shaft down to tip.
    tip_y = -length
    lathe(
        body,
        [
            (tip_y, 0.0),
            (tip_y + 0.003, 0.0050),
            (tip_y + 0.010, 0.0048),
            (shaft_top - 0.009, 0.0046),
        ],
        part,
        place=place,
        sides=8,
    )
    # Small decorative ring mid-shaft.
    mid_y = (shaft_top + tip_y) * 0.52
    lathe(
        body,
        [(mid_y - 0.003, 0.0046), (mid_y, 0.0064), (mid_y + 0.003, 0.0046)],
        collar_part,
        place=place,
        sides=8,
    )

    # Warded bit spine + individual chunky teeth sticking out to +X.
    bit_lo = tip_y + 0.006
    bit_hi = tip_y + max(y + h for y, h, _ in bit_teeth) + 0.004
    box(body, (0.003, bit_lo, -0.0034), (0.012, bit_hi, 0.0034), part, place=place)
    for y_off, h, w in bit_teeth:
        y0 = tip_y + y_off
        box(body, (0.010, y0, -0.0032), (0.010 + w, y0 + h, 0.0032), part, place=place)


def add_beetroot_fob(body: Body, place: Place) -> None:
    """Plump crimson beetroot keychain fob with leafy crown and brass hanging loop."""
    # Brass fob bail connecting to the split ring.
    bail = [
        (0.0055 * math.cos(t), -0.004 + 0.0055 * math.sin(t), 0.0)
        for t in (2 * math.pi * k / 8 for k in range(8))
    ]
    add_tube(body, bail, 0.0020, "brass", place=place, sides=4, closed=True)

    # Brass ferrule at the base of the bail.
    lathe(
        body,
        [(-0.015, 0.0050), (-0.011, 0.0062), (-0.008, 0.0040)],
        "brass-deep",
        place=place,
        sides=6,
    )

    # Three perky angular beetroot crown leaves sprouting upward from the bulb crown.
    leaf_specs = [
        # (yaw, tilt_x, tilt_z, width, height, part)
        (0.0, -10.0, 0.0, 0.012, 0.028, "leaves"),
        (-14.0, 6.0, 34.0, 0.011, 0.025, "leaves"),
        (14.0, 6.0, -32.0, 0.011, 0.025, "stalks"),
    ]
    for yaw, tx, tz, lw, lh, lpart in leaf_specs:
        lp = placed(turn=(tx, yaw, tz), move=(0.0, -0.032, 0.0))
        pts = [
            (0.0, 0.0, 0.0),
            (-lw, lh * 0.56, 0.0028),
            (lw, lh * 0.56, 0.0028),
            (-lw * 0.85, lh * 0.56, -0.0028),
            (lw * 0.85, lh * 0.56, -0.0028),
            (0.0, lh, 0.001),
            (0.0, lh * 0.48, 0.0048),
            (0.0, lh * 0.48, -0.0038),
        ]
        body.hull([place(lp(p)) for p in pts], lpart)

    # Plump beetroot bulb (lathed in -Y from y=-0.028 down to y=-0.078).
    lathe(
        body,
        [
            (-0.076, 0.0048),
            (-0.070, 0.0115),
            (-0.060, 0.0215),
            (-0.048, 0.0250),
            (-0.038, 0.0225),
            (-0.031, 0.0145),
            (-0.028, 0.0),
        ],
        "beetroot",
        place=place,
        sides=10,
    )

    # Curving little taproot tip at the bottom of the beetroot.
    root_pts = [
        (0.0, -0.074, 0.0),
        (0.002, -0.083, 0.001),
        (0.006, -0.091, 0.002),
        (0.010, -0.096, 0.001),
    ]
    add_tube(body, root_pts, [0.0052, 0.0035, 0.0020, 0.0007], "beetroot-deep", place=place, sides=5)


def build() -> Body:
    body = Body({k: material(k, v) for k, v in COLOURS.items()})

    add_split_ring(body)

    # Three big brass keys hanging in an expressive splayed fan from the lower arc of the ring.
    # Left key: warm aged brass, medium-long, 3-tooth stepped bit facing left (-X).
    add_key(
        body,
        placed(turn=(2, 168, -24), move=(-0.016, RING_Y - 0.021, -0.006)),
        length=0.140,
        part="brass-warm",
        collar_part="brass",
        bit_teeth=[(0.007, 0.009, 0.016), (0.019, 0.007, 0.012), (0.029, 0.008, 0.017)],
        bow_r=0.016,
    )

    # Centre key: brightest big jailer's brass key, longest, bold two-slot warded bit facing right.
    add_key(
        body,
        placed(turn=(4, -6, -4), move=(-0.002, RING_Y - 0.025, 0.005)),
        length=0.158,
        part="brass",
        collar_part="brass-warm",
        bit_teeth=[(0.008, 0.012, 0.020), (0.024, 0.008, 0.013), (0.036, 0.011, 0.019)],
        bow_r=0.019,
    )

    # Right key: tarnished antique brass, slightly shorter, heavy double-tooth bit.
    add_key(
        body,
        placed(turn=(-3, 14, 17), move=(0.012, RING_Y - 0.022, -0.005)),
        length=0.132,
        part="brass-deep",
        collar_part="brass-warm",
        bit_teeth=[(0.008, 0.011, 0.017), (0.024, 0.010, 0.014)],
        bow_r=0.0155,
    )

    # Beetroot-shaped fob hanging out prominently on the right-front of the ring.
    add_beetroot_fob(
        body,
        placed(turn=(-4, -18, 38), move=(0.022, RING_Y - 0.013, 0.012)),
    )

    return body


def main() -> None:
    args = arguments("Build the beetroot cop's keys with beetroot fob (object/cop-keys).")
    empty_scene()
    obj = build().finish("cop-keys")
    shift = rest(obj)
    # Keep anchor_grip centred on the brass split ring after resting on y = 0.
    ring_world = gltf(blender((0.0, RING_Y, 0.0)) + shift)
    anchor("anchor_grip", (ring_world.x, ring_world.y, ring_world.z))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import ground, stage, turnaround

        folder = os.path.abspath(args.previews)
        os.makedirs(folder, exist_ok=True)
        stage()
        ground()
        turnaround(obj, folder, 0.22)


if __name__ == "__main__":
    main()
