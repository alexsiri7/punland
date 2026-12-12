"""Builds scene/stadium: the Punland Bowl on the band's big night, a stadium full of fans (Act 4).

A PLACEHOLDER until the proper scene is built and passed (punland #767,
docs/design/MODEL_QUALITY.md), after Alex's reference (2026-12-12: a stadium show seen from the
crowd): a big stage framed in warm bulbs, two side screens showing the band, mirror balls throwing
beams, a lighting truss, speaker towers either side, and a packed crowd. The Holding Pen's stage
and crowd (art/blender/holding-pen.py) are kept, so room `stadium` keeps the floor, `cam_main` and
hit nodes it was laid out with when it borrowed scene/holding-pen; the curtain goes black, the
cellar walls, stairs and toilets go, and the stage stands in an open-air bowl whose stands of fans
and their lights climb away on both sides under a night sky. Further out, out of cam_main's sight,
whole bowl: a pitch packed from the stage to the far end, two tiers of stands all the way round
under a lit roof ring, and the stage end's scaffold with giant screens and searchlights; `cam_wide`,
high over the far stand, sees all of it, for the band ending's pull back (Alex, 2026-12-12: "zoom
out and show it was a stadium as big as Wembley").
Hit nodes: `hit_stage`, `hit_crowd` (and `hit_amps`).

    blender -b --factory-startup --python art/blender/stadium.py -- \\
        --out frontend/public/models/scenes/stadium.glb \\
        [--previews docs/screenshots/blender/stadium]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.build import blender
from lib.export import arguments, empty_scene, export_glb
from lib.scene import Room
from lib.variant import relabel, sibling

base = sibling("holding-pen.py")
# The rehearsal room's box helpers turn about a pivot, which the searchlights need.
shapes = sibling("rehearsal-room.py")
add_box, add_bevel_box, add_ellipsoid, add_tube = (
    shapes.add_box,
    shapes.add_bevel_box,
    shapes.add_ellipsoid,
    shapes.add_tube,
)

COLOURS = {
    **base.COLOURS,
    "night": "#1A1D2E",
    "night-low": "#2A2D44",
    "stand": "#2A2833",
    "stand-edge": "#3A3846",
    "fan-dark": "#3E3646",
    "fan-mid": "#5A4A5E",
    "roof": "#1C1D22",
    "bulb": "#FFE3A0",  # self-lit (look.ts GLOW_MATERIALS): lighters, phone lights, stars
    "screen-glow": "#9FD8CF",  # self-lit: the giant screens
    "neon": "#F26B9E",  # self-lit: the screens' frames
    "stage-glow": "#FFD9A0",  # self-lit: light beams
    "stage-glow-bright": "#FFF3D6",  # self-lit: the screens' light
    "mirror-light": "#E8EEF8",  # self-lit: the mirror balls
    # The stage goes dark behind the band, and the cellar boards become the stadium floor cover.
    "curtain": "#1E1C26",
    "curtain-deep": "#16141C",
    "boards": "#2E2C34",
    "boards-alt": "#2A2830",
    "board-seams": "#1E1D24",
    "truss": "#4A4A56",
    "speaker-black": "#141418",
    "outside": "#14161F",
    "pitch": "#23222B",
    "fan-red": "#7A3E48",
    "fan-teal": "#3E6A6E",
    "fan-gold": "#8A7443",
    "fan-pale": "#8C8494",
}

TEXTS = {
    "THE HOLDING PEN": "PUNLAND BOWL",
    "LIVE MUSIC NIGHTLY": "PUNLAND BOWL",
    "SOUND DESK · KEEP CLEAR": "FRONT OF HOUSE",
}


def _pit() -> tuple[tuple[float, float, int], ...]:
    """More fans packed either side of the stage, behind the floor the player walks (z < -2.15)."""
    spots = []
    for side in (-1, 1):
        for r in range(4):
            for k in range(6):
                x = side * (2.75 + k * 0.4 + 0.2 * (r % 2))
                spots.append(
                    (
                        round(x, 2),
                        round(-2.25 - r * 0.38, 2),
                        (k + 2 * r + (side > 0)) % 6,
                    )
                )
    return tuple(spots)


#: The bowl: the middle of its pitch, how far the pitch reaches across (x) and along (z), in metres,
#: and the stand's tiers by their front and back edges, (how far out of the pitch's edge, height).
BOWL_Z = 27.0
PITCH_AX, PITCH_AZ = 30.0, 31.0
TIERS = (
    {"from": (3.0, 1.2), "to": (16.0, 9.5), "rows": 18, "foot": 0.0, "part": "stand"},
    {
        "from": (14.0, 12.5),
        "to": (26.0, 25.0),
        "rows": 15,
        "foot": 9.5,
        "part": "stand",
    },
)
#: How far round the bowl the stands go each way from the far end, in degrees: the stage's end is open.
SWEEP = 146.0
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


def ellipse_at(out: float, deg: float) -> tuple[float, float, tuple[float, float]]:
    """The point `out` metres out of the pitch's edge at `deg` round from the far end, and the
    way in from it (a unit (x, z))."""
    t = math.radians(deg)
    ax, az = PITCH_AX + out, PITCH_AZ + out
    x, z = ax * math.sin(t), BOWL_Z + az * math.cos(t)
    nx, nz = -x / ax**2, -(z - BOWL_Z) / az**2
    n = math.hypot(nx, nz)
    return x, z, (nx / n, nz / n)


def ring(out: float, step: float):
    """Points every `step` metres along the stands at `out`, with the way in at each."""
    pts, deg, prev = [], -SWEEP, None
    while deg <= SWEEP:
        x, z, n = ellipse_at(out, deg)
        if prev is None or math.hypot(x - prev[0], z - prev[1]) >= step:
            pts.append((x, z, n))
            prev = (x, z)
        deg += 0.05
    return pts


def band(
    body, a0: float, y0: float, a1: float, y1: float, part: str, segs: int = 96
) -> None:
    """A surface round the bowl from the line `a0` out at height `y0` to `a1` out at `y1`."""
    bm, slot = body.bm, shapes._slot(body, part)
    prev = None
    for k in range(segs + 1):
        deg = -SWEEP + 2 * SWEEP * k / segs
        x0, z0, n = ellipse_at(a0, deg)
        x1, z1, _ = ellipse_at(a1, deg)
        cur = (bm.verts.new(blender((x0, y0, z0))), bm.verts.new(blender((x1, y1, z1))))
        if prev:
            face = bm.faces.new((prev[0], cur[0], cur[1], prev[1]))
            face.material_index = slot
            face.normal_update()
            # Every surface of the stands faces into the bowl, and up.
            if face.normal.dot(blender((n[0], 0.5, n[1]))) < 0:
                face.normal_flip()
        prev = cur


def add_ellipse_plate(
    body,
    cx: float,
    cz: float,
    ax: float,
    az: float,
    y: float,
    part: str,
    segs: int = 64,
) -> None:
    bm, slot = body.bm, shapes._slot(body, part)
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
        face.normal_update()
        if face.normal.z < 0:
            face.normal_flip()


def fan(body, at, facing, w: float, h: float, part: str, glow: bool = False) -> None:
    """One fan, far off: a head and shoulders as a single triangle, turned to `facing`; with a
    phone light held up over it when `glow`."""
    bm = body.bm
    x, y, z = at
    fx, _fy, fz = facing
    tx, tz = fz, -fx  # across
    a = (x - tx * w / 2, y, z - tz * w / 2)
    b = (x + tx * w / 2, y, z + tz * w / 2)
    c = (x, y + h, z)
    verts = [bm.verts.new(blender(p)) for p in (a, b, c)]
    face = bm.faces.new(verts)
    face.material_index = shapes._slot(body, part)
    face.normal_update()
    want = blender(facing)
    if face.normal.dot(want) < 0:
        face.normal_flip()
    if glow:
        g = [
            bm.verts.new(blender(p))
            for p in (
                (x - tx * 0.09, y + h + 0.25, z - tz * 0.09),
                (x + tx * 0.09, y + h + 0.25, z + tz * 0.09),
                (x, y + h + 0.5, z),
            )
        ]
        face = bm.faces.new(g)
        face.material_index = shapes._slot(body, "bulb")
        face.normal_update()
        if face.normal.dot(want) < 0:
            face.normal_flip()


def jitter(i: int, j: int) -> float:
    return ((i * 73856093) ^ (j * 19349663)) % 1000 / 1000.0


def tone(k: int) -> str:
    return FAN_TONES[(k * 2654435761 >> 7) % len(FAN_TONES)]


def fans_round(body, out: float, y: float, row: int) -> None:
    """A row of fans round the stands at `out`, standing on height `y`, facing in."""
    for k, (x, z, n) in enumerate(ring(out, 0.62)):
        h = jitter(k, row)
        fan(
            body,
            (x, y, z),
            (n[0], 0.0, n[1]),
            0.5,
            0.75 + 0.15 * h,
            tone(k * 5 + row * 3),
            glow=(k * 13 + row * 7) % 19 == 0,
        )


class Stadium(base.HoldingPen):
    """The Holding Pen's stage and crowd in an open-air bowl, the crowd grown to fill the floor."""

    SPOTS = base.HoldingPen.SPOTS + _pit()

    def bowl(self) -> None:
        body = self.body
        left, right = self.wx(330), self.wx(950)
        # The night sky, far behind everything, with stars, and a lighter band where the city glows.
        add_box(body, (-260.0, -12.0, -200.0), (260.0, 160.0, -199.5), "night")
        add_box(body, (-260.0, -12.0, -199.4), (260.0, 6.0, -199.2), "night-low")
        for i in range(120):
            x = ((i * 53) % 440) - 220
            y = 20 + (i * 29) % 130
            add_ellipsoid(
                body, (x, y, -199.0), (0.5, 0.5, 0.1), "bulb", segs=6, rings=3
            )
        # Outside the bowl, dark ground; inside, the pitch under its floor cover.
        add_box(body, (-260.0, -0.2, -199.0), (260.0, -0.12, 260.0), "outside")
        cx, cz = 0.0, BOWL_Z
        add_ellipse_plate(body, cx, cz, PITCH_AX + 2.0, PITCH_AZ + 2.0, -0.03, "pitch")
        self.stands()
        self.pitch_crowd()
        self.stage_end()
        self.stage_set(left, right)

    def stands(self) -> None:
        """Two tiers of stands round the bowl, every seat taken, the stage end left open."""
        body = self.body
        for tier in TIERS:
            (a0, y0), (a1, y1), rows, part = (
                tier["from"],
                tier["to"],
                tier["rows"],
                tier["part"],
            )
            # The tier's slope, its face (the riser under its front edge) and its back wall.
            band(body, a0, y0, a1, y1, part)
            band(body, a0, tier["foot"], a0, y0, "stand-edge")
            band(body, a1, y1, a1, y1 + 1.2, "stand-edge")
            for r in range(rows):
                f = (r + 0.5) / rows
                a = a0 + (a1 - a0) * f
                y = y0 + (y1 - y0) * f
                fans_round(body, a, y, r)
        # The roof's ring over the upper tier, its lights pointing down into the bowl.
        top = TIERS[-1]
        a, y = top["to"][0] + 1.0, top["to"][1] + 5.0
        band(body, a - 6.0, y, a + 1.0, y + 0.6, "roof")
        band(body, a - 6.0, y - 0.6, a - 6.0, y, "roof")
        for x, z, n in ring(a - 6.2, 9.0):
            for k in (-1, 0, 1):
                tx, tz = -n[1], n[0]
                lx, lz = x + tx * k * 0.9, z + tz * k * 0.9
                add_box(
                    body,
                    (lx - 0.35, y - 0.9, lz - 0.35),
                    (lx + 0.35, y - 0.6, lz + 0.35),
                    "bulb",
                )
        # Pillars holding the roof up.
        for x, z, _n in ring(a + 0.5, 18.0):
            add_box(
                body, (x - 0.4, top["to"][1], z - 0.4), (x + 0.4, y, z + 0.4), "roof"
            )

    def pitch_crowd(self) -> None:
        """The pitch packed from the stage to the far stand, out of `cam_main`'s sight: past it, or
        beside it further out than its frame reaches. Each fan a head and shoulders seen from behind."""
        body = self.body
        eye = self.lens.eye.z
        step = 0.78
        nz = int((PITCH_AZ * 2) / step)
        nx = int((PITCH_AX * 2) / step)
        for j in range(nz):
            z = BOWL_Z - PITCH_AZ + 0.5 + j * step
            for i in range(nx):
                x = -PITCH_AX + 0.5 + i * step + (0.3 if j % 2 else 0.0)
                if (x / PITCH_AX) ** 2 + ((z - BOWL_Z) / PITCH_AZ) ** 2 > 0.97:
                    continue
                if z < self.wall + 1.0 and abs(x) < 19.0:
                    continue  # the stage
                if z < eye + 0.8 and abs(x) < 0.5 * (eye - z) + 1.5:
                    continue  # what cam_main sees
                h = jitter(i, j)
                fan(
                    body,
                    (x, 0.0, z),
                    (0.0, 0.0, 1.0),
                    0.5,
                    1.05 + 0.2 * h,
                    tone(i * 7 + j * 3),
                    glow=(i * 11 + j * 5) % 23 == 0,
                )

    def stage_end(self) -> None:
        """The stage's end of the bowl: a scaffold roof over the stage, giant screens in its wings,
        and searchlights thrown up into the sky, all of it behind what cam_main sees of the stage."""
        body = self.body
        back = self.wall - 2.6
        add_box(body, (-22.0, 0.0, back - 1.0), (22.0, 15.0, back), "roof")
        add_box(body, (-22.0, 15.0, back - 1.0), (22.0, 16.5, back + 1.5), "roof")
        for x in (-21.5, -14.0, 14.0, 21.5):
            add_box(body, (x - 0.5, 0.0, back), (x + 0.5, 15.0, back + 1.5), "truss")
        for k in range(23):
            x = -21.0 + k * 42.0 / 22
            add_ellipsoid(
                body, (x, 15.2, back + 1.6), (0.3, 0.3, 0.3), "bulb", segs=6, rings=3
            )
        for side in (-1, 1):
            cx = side * 10.0
            add_box(
                body, (cx - 3.6, 3.6, back + 0.05), (cx + 3.6, 11.4, back + 0.2), "neon"
            )
            add_box(
                body,
                (cx - 3.3, 3.9, back + 0.2),
                (cx + 3.3, 11.1, back + 0.3),
                "stage-glow-bright",
            )
            for dx in (-1.4, 1.2):
                fx = cx + dx
                add_box(
                    body,
                    (fx - 0.7, 3.9, back + 0.32),
                    (fx + 0.7, 8.4, back + 0.35),
                    "night",
                )
                add_ellipsoid(
                    body,
                    (fx, 9.3, back + 0.35),
                    (0.75, 0.9, 0.02),
                    "night",
                    segs=10,
                    rings=5,
                )
                for ex in (-0.45, 0.45):
                    add_box(
                        body,
                        (fx + ex - 0.2, 9.8, back + 0.35),
                        (fx + ex + 0.2, 10.7, back + 0.36),
                        "night",
                        rot_z_deg=-ex * 30,
                    )
        # Searchlights: long beams fanning up from the stage roof into the sky.
        for k, lean in enumerate((34.0, 20.0, 7.0, -7.0, -20.0, -34.0)):
            x = -15.0 + k * 6.0
            add_box(
                body,
                (x - 0.12, 16.5, back + 0.2),
                (x + 0.12, 90.0, back + 0.44),
                "stage-glow",
                rot_z_deg=lean,
                rot_x_deg=-8.0,
                pivot=(x, 16.5, back + 0.3),
            )

    def _bulbs(self, a, b, step: float = 0.2) -> None:
        """A bar of the stage's frame from `a` to `b` (on the frame's plane), bulbs all along it."""
        body = self.body
        (x0, y0, z), (x1, y1, _) = a, b
        add_box(
            body,
            (min(x0, x1) - 0.06, min(y0, y1) - 0.06, z - 0.08),
            (max(x0, x1) + 0.06, max(y0, y1) + 0.06, z),
            "roof",
        )
        length = max(abs(x1 - x0), abs(y1 - y0))
        count = max(1, round(length / step))
        for k in range(count + 1):
            u = k / count
            add_ellipsoid(
                body,
                (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z + 0.03),
                (0.045, 0.045, 0.03),
                "bulb",
                segs=6,
                rings=3,
            )

    def stage_set(self, left: float, right: float) -> None:
        """The stage's frame: a wall of black behind it, a rectangle of warm bulbs round it with
        bulb pillars either side of the band, a screen in each wing showing the band, a lighting
        truss with its beams, mirror balls throwing light, and speaker towers either side."""
        body, wall = self.body, self.wall
        top = self.y(70)
        z = wall + 0.06
        outer, inner = 4.15, right + 0.15
        add_box(
            body,
            (-outer - 1.2, 0.0, wall - 0.6),
            (outer + 1.2, top + 0.7, wall - 0.25),
            "roof",
        )
        add_box(body, (-outer, 0.0, wall - 0.25), (outer, top, z - 0.08), "night")
        # The bulb frame: the outer rectangle, a pillar either side of the stage, a lip under the screens.
        self._bulbs((-outer, top, z), (outer, top, z))
        for x in (-outer, outer, -inner, inner):
            self._bulbs((x, 0.25, z), (x, top, z))
        for side in (-1, 1):
            self._bulbs((side * inner, 0.62, z), (side * outer, 0.62, z))
        # A screen in each wing, the band on it in silhouette against the light.
        for side in (-1, 1):
            cx = side * (outer + inner) / 2
            w = (outer - inner) / 2 - 0.22
            add_box(
                body,
                (cx - w, 0.86, z - 0.06),
                (cx + w, top - 0.24, z - 0.04),
                "stage-glow-bright",
            )
            for n, dx in enumerate((-0.32, 0.3)):
                fx, base = cx + dx * w * 1.6, 0.86
                add_box(
                    body,
                    (fx - 0.16, base, z - 0.035),
                    (fx + 0.16, base + 1.05, z - 0.03),
                    "night",
                )
                add_ellipsoid(
                    body,
                    (fx, base + 1.28, z - 0.03),
                    (0.17, 0.2, 0.01),
                    "night",
                    segs=10,
                    rings=5,
                )
                for ex in (-0.11, 0.11):
                    add_box(
                        body,
                        (fx + ex - 0.05, base + 1.36, z - 0.03),
                        (fx + ex + 0.05, base + 1.56, z - 0.028),
                        "night",
                        rot_z_deg=-ex * 120,
                    )
                if n == 0:
                    add_box(
                        body,
                        (fx - 0.45, base + 0.42, z - 0.028),
                        (fx + 0.3, base + 0.56, z - 0.026),
                        "night",
                        rot_z_deg=25.0,
                    )
                else:
                    add_tube(
                        body,
                        [
                            (fx + 0.1, base + 1.2, z - 0.028),
                            (fx + 0.12, base + 1.75, z - 0.028),
                        ],
                        0.03,
                        "night",
                        sides=6,
                    )
        # The lighting truss over the band, its cans pointing down, and their beams.
        ty = top - 0.35
        for y in (ty, ty + 0.25):
            add_tube(
                body,
                [(-inner + 0.1, y, wall + 0.6), (inner - 0.1, y, wall + 0.6)],
                0.025,
                "truss",
                sides=6,
            )
        for k in range(9):
            x = -inner + 0.3 + k * (2 * inner - 0.6) / 8
            add_box(
                body,
                (x - 0.01, ty, wall + 0.59),
                (x + 0.01, ty + 0.25, wall + 0.61),
                "truss",
            )
            add_ellipsoid(
                body,
                (x, ty - 0.12, wall + 0.6),
                (0.09, 0.12, 0.09),
                "speaker-black",
                segs=8,
                rings=4,
            )
            add_ellipsoid(
                body,
                (x, ty - 0.2, wall + 0.6),
                (0.06, 0.03, 0.06),
                "bulb",
                segs=8,
                rings=3,
            )
            if k % 2 == 0:
                lean = (k - 4) * 4.0
                add_box(
                    body,
                    (x - 0.02, 0.9, wall + 0.55),
                    (x + 0.02, ty - 0.2, wall + 0.57),
                    "stage-glow",
                    rot_z_deg=lean,
                    pivot=(x, ty - 0.2, wall + 0.56),
                )
        # Mirror balls in the corners of the frame, beams fanning down over the crowd.
        for side in (-1, 1):
            bx, by, bz = side * 3.62, 3.36, wall + 0.45
            add_tube(
                body, [(bx, by + 0.3, bz), (bx, by + 1.6, bz)], 0.012, "truss", sides=5
            )
            add_ellipsoid(
                body, (bx, by, bz), (0.2, 0.2, 0.2), "mirror-light", segs=10, rings=6
            )
            for lean, length in ((-20.0, 4.5), (-48.0, 5.5)):
                add_box(
                    body,
                    (bx - 0.018, by - length, bz - 0.018),
                    (bx + 0.018, by, bz + 0.018),
                    "stage-glow",
                    rot_z_deg=side * lean,
                    pivot=(bx, by, bz),
                )
        # Speaker towers either side, in front of the stage: a truss mast and a hung line array.
        for side in (-1, 1):
            sx, sz = side * 4.55, -2.3
            for dx in (-0.12, 0.12):
                for dz in (-0.12, 0.12):
                    add_tube(
                        body,
                        [(sx + dx, 0.0, sz + dz), (sx + dx, 4.4, sz + dz)],
                        0.018,
                        "truss",
                        sides=5,
                    )
            for k in range(9):
                y = 1.4 + k * 0.08
                add_tube(
                    body,
                    [
                        (sx - 0.12, y * 2.0, sz - 0.12),
                        (sx + 0.12, y * 2.0 + 0.08, sz + 0.12),
                    ],
                    0.01,
                    "truss",
                    sides=4,
                )
            for k in range(6):
                y0 = 3.9 - k * 0.3
                add_bevel_box(
                    body,
                    (sx - 0.36, y0 - 0.27, sz - 0.3),
                    (sx + 0.36, y0, sz + 0.25),
                    "speaker-black",
                    bevel=0.02,
                    rot_x_deg=-k * 3.0,
                )


#: `cam_wide`: high over the far stand, the whole bowl below it and the stage at its far end, for
#: the band ending's pull back (the `pullBack` effect, schema 1.76).
WIDE_EYE = (0.0, 46.0, 86.0)
WIDE_AT = (0.0, 0.0, 12.0)
WIDE_FOV = 50.0


def wide_camera(eye, at, fov: float):
    """A scene camera `cam_wide` at `eye` looking at `at`, `fov` degrees high, cam_main's frame."""
    import bpy
    from mathutils import Vector

    cam = bpy.data.objects.new("cam_wide", bpy.data.cameras.new("cam_wide"))
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(fov)
    cam.data.clip_start = 0.1
    cam.data.clip_end = 400
    cam.location = blender(eye)
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (
        Vector(blender(at)) - Vector(blender(eye))
    ).to_track_quat("-Z", "Y")
    bpy.context.scene.collection.objects.link(cam)
    return cam


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    # The Holding Pen's content (floor and camera): room stadium was laid out on it.
    room = Room("holding-pen", COLOURS)
    relabel(room, TEXTS)
    bowl = Stadium(room)
    bowl.ground()
    bowl.stage()
    bowl.stage_steps()
    bowl.bowl()
    bowl.body.finish("stadium")
    bowl.crowd()
    room.camera()
    wide_camera(WIDE_EYE, WIDE_AT, WIDE_FOV)
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
