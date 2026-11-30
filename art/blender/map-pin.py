"""The map pin, object/map-pin: a vintage cartographer's enamel-and-brass pushpin stuck into the
paper map of Punland to mark known places. docs/design/rooms/map.svg (`pin-*`) is the reference:
a bold poster-red head atop a dark slender pin shaft, a little under 1 m tall at map scale —
sculpted as a classic turned hourglass lacquer pushpin with a taut bevelled finger-flange, smooth
continuous concave grip waist with a delicate brass inlay ring, wide chamfered cap with a recessed
dusk-blue enamel crown and steeply faceted 8-point compass rose, sculpted antique-brass ferrule,
and a low-profile cartographer's target eyelet grounding the tapered steel needle at y = 0 at a
natural hand-pushed lean.

    blender -b --factory-startup --python art/blender/map-pin.py -- \\
        --out frontend/public/models/objects/map-pin.glb \\
        [--previews docs/screenshots/blender/map-pin]

Built from scratch every run. Points are in glTF axes, metres: +Y up, facing +Z, resting base
centred at the origin (y = 0).
"""

import math
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix, Vector

from lib.build import Body, Point, anchor, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material

# Palette strictly from docs/design/STYLE.md and frontend/src/presentation/theme.ts.
COLOURS = {
    "pin-head": "#C8483B",  # STYLE.md Accents: Poster red (lacquered pushpin body & cap)
    "pin-recess": "#5A332D",  # STYLE.md City: Brick shade (crisp underside shadow bevel)
    "enamel-dial": "#2E3A52",  # STYLE.md Sky: Dusk blue (recessed compass medallion well)
    "brass": "#C99A54",  # STYLE.md Light: Lamp amber (antique brass ferrule, trim & eyelet)
    "gold": "#E3C58A",  # STYLE.md Light: Sign gold (hero crown bezel, bead & center jewel)
    "star": "#FFE3A0",  # STYLE.md Light: String-light bulb (primary 4-point compass star)
    "cream": "#D9CDB4",  # STYLE.md Accents: Flyer paper (inset compass degree ring)
    "needle": "#3A3C46",  # STYLE.md Ink & UI: Slot edge (dark gunmetal steel pin shaft)
    "steel": "#5E5A62",  # STYLE.md City: Pavement (burnished steel neck shoulder)
    "iron": "#26272E",  # STYLE.md Ink & UI: Slot (puncture eyelet core & dark rim)
}

#: Overall envelope matching the original placeholder (~0.89 m tall, ~0.15 m head radius).
HEIGHT = 0.89
#: Subtle hand-pushed forward lean (degrees toward +Z) around the map puncture point (0, 0.008, 0),
#: tilting the compass-star crown gently toward cam_main while keeping the silhouette proud.
LEAN_DEG = 8.5
PIVOT = Vector((0.0, 0.008, 0.0))
LEAN_MAT = Matrix.Rotation(math.radians(LEAN_DEG), 3, "X")


def tilted(p: Point) -> Point:
    """Transforms a pin-local point `(x, y, z)` (pin axis along +Y) by the subtle forward lean."""
    v = LEAN_MAT @ (Vector(p) - PIVOT) + PIVOT
    return (v.x, v.y, v.z)


def tilted_dir(d: Vector) -> Vector:
    return LEAN_MAT @ d


# ---------------------------------------------------------------------------
# Low-level bmesh sculpting helpers writing cleanly into lib.build.Body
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
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    faces = list(faces)
    idx = _slot(body, part)
    for f in faces:
        f.material_index = idx
        f.smooth = smooth
    return faces


def _ring_points(y: float, r: float, sides: int, twist: float = 0.0) -> list[Point]:
    return [
        (
            r * math.cos(twist + 2.0 * math.pi * i / sides),
            y,
            r * math.sin(twist + 2.0 * math.pi * i / sides),
        )
        for i in range(sides)
    ]


def _orient_face(face: bmesh.types.BMFace, outward_gltf: Vector) -> None:
    """Guarantees `face` points along `outward_gltf` (in glTF world axes), eliminating any risk
    of inverted normals or backface culling on open revolved strips."""
    face.normal_update()
    if face.normal.dot(blender(tuple(outward_gltf))) < 0.0:
        face.normal_flip()


def add_lathe(
    body: Body,
    profile: Sequence[tuple[float, float]],
    part: str,
    *,
    sides: int = 24,
    smooth: bool = True,
    cap_bottom: bool = False,
    cap_top: bool = False,
    cap_smooth: bool = False,
    twist: float = 0.0,
    apply_lean: bool = True,
) -> list[bmesh.types.BMFace]:
    """Revolves a `(y, radius)` profile around the pin axis with analytically oriented normals."""
    bm = body.bm
    xform = tilted if apply_lean else (lambda p: p)
    dir_xform = tilted_dir if apply_lean else (lambda v: v)

    v_rings = [
        [bm.verts.new(blender(xform(p))) for p in _ring_points(y, r, sides, twist)]
        for y, r in profile
    ]
    side_faces: list[bmesh.types.BMFace] = []
    cap_faces: list[bmesh.types.BMFace] = []

    for idx_seg in range(len(profile) - 1):
        y0, rad0 = profile[idx_seg]
        y1, rad1 = profile[idx_seg + 1]
        dy = y1 - y0
        dr = rad1 - rad0
        nr, ny = dy, -dr
        r0 = v_rings[idx_seg]
        r1 = v_rings[idx_seg + 1]
        for i in range(sides):
            j = (i + 1) % sides
            ang = twist + 2.0 * math.pi * (i + 0.5) / sides
            outward = dir_xform(Vector((nr * math.cos(ang), ny, nr * math.sin(ang))))
            try:
                f = bm.faces.new((r0[j], r0[i], r1[i], r1[j]))
            except ValueError:
                continue
            _orient_face(f, outward)
            side_faces.append(f)

    if cap_bottom and profile[0][1] > 1e-6:
        pv = bm.verts.new(blender(xform((0.0, profile[0][0], 0.0))))
        r0 = v_rings[0]
        down = dir_xform(Vector((0.0, -1.0, 0.0)))
        for i in range(sides):
            j = (i + 1) % sides
            try:
                f = bm.faces.new((pv, r0[i], r0[j]))
            except ValueError:
                continue
            _orient_face(f, down)
            cap_faces.append(f)

    if cap_top and profile[-1][1] > 1e-6:
        pv = bm.verts.new(blender(xform((0.0, profile[-1][0], 0.0))))
        rn = v_rings[-1]
        up = dir_xform(Vector((0.0, 1.0, 0.0)))
        for i in range(sides):
            j = (i + 1) % sides
            try:
                f = bm.faces.new((rn[j], rn[i], pv))
            except ValueError:
                continue
            _orient_face(f, up)
            cap_faces.append(f)

    _paint(body, side_faces, part, smooth=smooth)
    _paint(body, cap_faces, part, smooth=cap_smooth)
    return side_faces + cap_faces


def add_disc(
    body: Body,
    y: float,
    radius: float,
    part: str,
    *,
    sides: int = 24,
    twist: float = 0.0,
    apply_lean: bool = True,
) -> list[bmesh.types.BMFace]:
    """A flat upward-facing circular disc (triangle fan) with zero wasted hidden skirt tris."""
    bm = body.bm
    xform = tilted if apply_lean else (lambda p: p)
    dir_xform = tilted_dir if apply_lean else (lambda v: v)
    up = dir_xform(Vector((0.0, 1.0, 0.0)))

    pv = bm.verts.new(blender(xform((0.0, y, 0.0))))
    ring = [bm.verts.new(blender(xform(p))) for p in _ring_points(y, radius, sides, twist)]
    faces: list[bmesh.types.BMFace] = []
    for i in range(sides):
        j = (i + 1) % sides
        f = bm.faces.new((ring[j], ring[i], pv))
        _orient_face(f, up)
        faces.append(f)
    _paint(body, faces, part, smooth=False)
    return faces


def add_flat_annulus(
    body: Body,
    y: float,
    r_inner: float,
    r_outer: float,
    part: str,
    *,
    sides: int = 24,
    twist: float = 0.0,
    apply_lean: bool = True,
) -> list[bmesh.types.BMFace]:
    """A clean crisp flat inlay ring at height `y` between `r_inner` and `r_outer`."""
    bm = body.bm
    xform = tilted if apply_lean else (lambda p: p)
    dir_xform = tilted_dir if apply_lean else (lambda v: v)
    up = dir_xform(Vector((0.0, 1.0, 0.0)))

    inner = [bm.verts.new(blender(xform(p))) for p in _ring_points(y, r_inner, sides, twist)]
    outer = [bm.verts.new(blender(xform(p))) for p in _ring_points(y, r_outer, sides, twist)]
    faces: list[bmesh.types.BMFace] = []
    for i in range(sides):
        j = (i + 1) % sides
        f = bm.faces.new((outer[j], outer[i], inner[i], inner[j]))
        _orient_face(f, up)
        faces.append(f)
    _paint(body, faces, part, smooth=False)
    return faces


def add_faceted_star(
    body: Body,
    y_base: float,
    y_peak: float,
    r_outer: float,
    r_inner: float,
    part: str,
    *,
    points: int = 4,
    twist: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """A steeply pitched 3D cartographer's compass rose star whose sharp spine ridges naturally
    split each ray into a bright lit half and a crisp cel-shaded half under the upper-left sun."""
    bm = body.bm
    n = points * 2
    apex = bm.verts.new(blender(tilted((0.0, y_peak, 0.0))))
    ring_verts: list[bmesh.types.BMVert] = []
    for i in range(n):
        ang = twist + 2.0 * math.pi * i / n
        r = r_outer if i % 2 == 0 else r_inner
        ring_verts.append(
            bm.verts.new(blender(tilted((r * math.cos(ang), y_base, r * math.sin(ang)))))
        )

    faces: list[bmesh.types.BMFace] = []
    for i in range(n):
        j = (i + 1) % n
        ang_mid = twist + 2.0 * math.pi * (i + 0.5) / n
        f = bm.faces.new((apex, ring_verts[i], ring_verts[j]))
        _orient_face(f, tilted_dir(Vector((0.5 * math.cos(ang_mid), 1.0, 0.5 * math.sin(ang_mid)))))
        faces.append(f)

    _paint(body, faces, part, smooth=False)
    return faces


# ---------------------------------------------------------------------------
# Pin assembly parts (bottom to top, resting base centred at y = 0)
# ---------------------------------------------------------------------------


def build_base_eyelet(body: Body) -> None:
    """Flush low-profile cartographer's target eyelet lying flat on the paper map (y = 0):
    dark iron outer shadow bevel, antique-brass grommet ring, and crisp puncture core."""
    add_lathe(
        body,
        [
            (0.000, 0.054),
            (0.005, 0.055),
            (0.011, 0.044),
        ],
        "iron",
        sides=16,
        smooth=True,
        cap_bottom=True,
        apply_lean=False,
    )
    add_lathe(
        body,
        [
            (0.009, 0.045),
            (0.014, 0.039),
            (0.014, 0.024),
            (0.009, 0.021),
        ],
        "brass",
        sides=16,
        smooth=True,
        apply_lean=False,
    )
    add_disc(body, 0.010, 0.023, "iron", sides=12, apply_lean=False)


def build_needle(body: Body) -> None:
    """Slender tapered dark gunmetal-steel pin shaft rising cleanly from the map puncture up to a
    crisp burnished-steel machined shoulder collar beneath the brass ferrule."""
    add_lathe(
        body,
        [
            (0.005, 0.0095),
            (0.518, 0.0195),
        ],
        "needle",
        sides=12,
        smooth=True,
        cap_bottom=True,
    )
    add_lathe(
        body,
        [
            (0.511, 0.0195),
            (0.515, 0.0248),
            (0.528, 0.0248),
            (0.532, 0.0220),
        ],
        "steel",
        sides=12,
        smooth=True,
    )


def build_ferrule(body: Body) -> None:
    """Clean sculpted antique-brass ferrule cup with a single proud sign-gold bead molding,
    giving crisp visual hierarchy between the slender steel needle and the poster-red pushpin."""
    add_lathe(
        body,
        [
            (0.529, 0.022),
            (0.542, 0.035),
            (0.557, 0.048),
            (0.571, 0.072),
            (0.580, 0.097),
        ],
        "brass",
        sides=16,
        smooth=True,
    )
    add_lathe(
        body,
        [
            (0.548, 0.040),
            (0.553, 0.049),
            (0.560, 0.050),
            (0.565, 0.046),
        ],
        "gold",
        sides=16,
        smooth=True,
    )


def build_pushpin_body(body: Body) -> None:
    """Iconic 24-sided turned hourglass cartographer's pushpin in rich poster-red lacquer:
    ONE continuous smooth curve from the crisp bevelled finger-flange through the slender concave
    grip waist up to the bold flared pushpin cap — zero internal shading seams — accented by a
    crisp underside shadow bevel, delicate antique-brass waist inlay, and slim machined cap rim."""
    # Crisp dark-crimson underside bevel bridging the brass ferrule to the red finger-flange
    add_lathe(
        body,
        [
            (0.578, 0.093),
            (0.588, 0.116),
        ],
        "pin-recess",
        sides=24,
        smooth=True,
    )

    # ONE continuous smooth-shaded 24-sided poster-red hourglass lathe (lower flange -> concave
    # waist -> upper cap bell) with taut bevelled transitions for razor-clean cel shading.
    add_lathe(
        body,
        [
            # Crisp taut bevelled lower finger-flange (clean transition into concave waist)
            (0.587, 0.115),
            (0.595, 0.120),
            (0.603, 0.114),
            (0.612, 0.096),
            (0.626, 0.076),
            # Graceful concave pinch waist
            (0.646, 0.062),
            (0.672, 0.054),
            (0.700, 0.052),
            (0.732, 0.057),
            (0.762, 0.072),
            # Snappy flare up into the authoritative thumb-push cap
            (0.788, 0.101),
            (0.810, 0.132),
            (0.824, 0.147),
            (0.838, 0.150),
        ],
        "pin-head",
        sides=24,
        smooth=True,
    )

    # Delicate machined antique-brass inlay ring hugging the narrowest pinch of the waist
    add_lathe(
        body,
        [
            (0.694, 0.0525),
            (0.697, 0.0575),
            (0.704, 0.0575),
            (0.707, 0.0525),
        ],
        "brass",
        sides=24,
        smooth=True,
    )

    # Sleek antique-brass rim fillet accenting the outer cap edge while letting the red crown
    # and hero bright sign-gold compass bezel dominate the top silhouette.
    add_lathe(
        body,
        [
            (0.836, 0.1495),
            (0.839, 0.1520),
            (0.846, 0.1520),
            (0.849, 0.1490),
        ],
        "brass",
        sides=24,
        smooth=True,
    )

    # Rich, generously rounded poster-red upper crown dome tapering cleanly into the top bezel
    add_lathe(
        body,
        [
            (0.848, 0.149),
            (0.861, 0.142),
            (0.873, 0.130),
            (0.880, 0.116),
        ],
        "pin-head",
        sides=24,
        smooth=True,
    )


def build_crown_medallion(body: Body) -> None:
    """Hero 24-sided sign-gold brass bezel crowning the pushpin cap, framing a generous recessed
    dusk-blue enamel dial with a silky circular cream compass degree ring, a steeply pitched
    8-point nautical compass rose whose primary tips anchor cleanly onto the degree ring, and a
    symmetrically aligned faceted octagonal gold center jewel."""
    # Proud bevelled bright sign-gold brass bezel ring
    add_lathe(
        body,
        [
            (0.878, 0.118),
            (0.887, 0.114),
            (0.891, 0.106),
            (0.888, 0.098),
            (0.877, 0.096),
        ],
        "gold",
        sides=24,
        smooth=True,
    )
    # Crisp flat recessed dusk-blue enamel dial floor
    add_disc(body, 0.878, 0.097, "enamel-dial", sides=24)
    # Silky 24-sided evenly-spaced cream compass degree ring inset cleanly inside the blue well
    add_flat_annulus(body, 0.8790, 0.0785, 0.0845, "cream", sides=24)
    # Steeply pitched primary 4-point compass star in bright bulb-gold (#FFE3A0) — tips anchor
    # cleanly across the cream degree ring and ridges split into crisp two-tone nautical facets!
    add_faceted_star(
        body,
        y_base=0.8798,
        y_peak=0.8965,
        r_outer=0.0875,
        r_inner=0.0180,
        part="star",
        points=4,
        twist=0.0,
    )
    # Crisp diagonal 4-point compass rays in antique brass (#C99A54)
    add_faceted_star(
        body,
        y_base=0.8798,
        y_peak=0.8925,
        r_outer=0.058,
        r_inner=0.0150,
        part="brass",
        points=4,
        twist=math.pi / 4.0,
    )
    # Crisp faceted octagonal sign-gold center jewel aligned squarely to all 8 compass rays
    add_lathe(
        body,
        [
            (0.8895, 0.0148),
            (0.8965, 0.0124),
            (0.9000, 0.0065),
        ],
        "gold",
        sides=8,
        smooth=False,
        cap_top=True,
        twist=math.pi / 8.0,
    )


def build_pin(body: Body) -> None:
    build_base_eyelet(body)
    build_needle(body)
    build_ferrule(body)
    build_pushpin_body(body)
    build_crown_medallion(body)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    materials = {part: material(part, hex_colour) for part, hex_colour in COLOURS.items()}
    body = Body(materials)
    build_pin(body)
    pin = body.finish("map-pin")
    anchor("anchor_grip", tilted((0.0, 0.700, 0.0)))
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(pin, os.path.abspath(args.previews), 0.95, "map", "map-pin")


main()
