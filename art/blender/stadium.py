"""Builds scene/stadium: the Punland Bowl on the band's big night, a stadium full of fans (Act 4).

A PLACEHOLDER until the proper scene is built and passed (punland #767,
docs/design/MODEL_QUALITY.md), after Alex's reference (2026-12-12: a stadium show seen from the
crowd): a big stage framed in warm bulbs, two side screens showing the band, mirror balls throwing
beams, a lighting truss, speaker towers either side, and a packed crowd. The Holding Pen's stage
and crowd (art/blender/holding-pen.py) are kept, so room `stadium` keeps the floor, `cam_main` and
hit nodes it was laid out with when it borrowed scene/holding-pen; the curtain goes black, the
cellar walls, stairs and toilets go, and the stage stands in an open-air bowl whose stands of fans
and their lights climb away on both sides under a night sky.
Hit nodes: `hit_stage`, `hit_crowd` (and `hit_amps`).

    blender -b --factory-startup --python art/blender/stadium.py -- \\
        --out frontend/public/models/scenes/stadium.glb \\
        [--previews docs/screenshots/blender/stadium]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.scene import Room
from lib.variant import relabel, sibling

base = sibling("holding-pen.py")
# The rehearsal room's box helpers turn about a pivot, which the searchlights need.
shapes = sibling("rehearsal-room.py")
add_box, add_bevel_box, add_ellipsoid, add_tube = shapes.add_box, shapes.add_bevel_box, shapes.add_ellipsoid, shapes.add_tube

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
                spots.append((round(x, 2), round(-2.25 - r * 0.38, 2), (k + 2 * r + (side > 0)) % 6))
    return tuple(spots)


class Stadium(base.HoldingPen):
    """The Holding Pen's stage and crowd in an open-air bowl, the crowd grown to fill the floor."""

    SPOTS = base.HoldingPen.SPOTS + _pit()

    def bowl(self) -> None:
        body, wall = self.body, self.wall
        left, right = self.wx(330), self.wx(950)
        # The night sky, far behind everything, with stars, and a lighter band where the city glows.
        add_box(body, (-120.0, -12.0, -90.0), (120.0, 80.0, -89.5), "night")
        add_box(body, (-120.0, -12.0, -89.4), (120.0, 2.0, -89.2), "night-low")
        for i in range(90):
            x = ((i * 53) % 200) - 100
            y = 6 + (i * 29) % 60
            add_ellipsoid(body, (x, y, -89.0), (0.15, 0.15, 0.05), "bulb", segs=6, rings=3)
        # The stands: banks either side, each row further out and higher than the one before,
        # running far back, every seat taken, lights held up here and there.
        for side in (-1, 1):
            for row in range(12):
                x = side * (7.2 + row * 1.1)
                y = row * 0.62
                add_box(body, (x - 0.55, 0.0, wall - 60.0), (x + 0.55, y + 0.3, wall + 6.0), "stand")
                add_box(body, (x - 0.55, y + 0.3, wall - 60.0), (x + 0.55, y + 0.34, wall + 6.0), "stand-edge")
                for k in range(34):
                    z = wall + 6.0 - k * 1.9 - 0.8 * (row % 2)
                    tone = "fan-mid" if (k + row) % 3 else "fan-dark"
                    add_ellipsoid(body, (x, y + 0.62, z), (0.24, 0.32, 0.24), tone, segs=5, rings=3)
                    if (k * 7 + row * 3) % 5 == 0:
                        add_ellipsoid(body, (x - side * 0.15, y + 1.08, z), (0.07, 0.1, 0.07), "bulb", segs=5, rings=3)
        self.stage_set(left, right)

    def _bulbs(self, a, b, step: float = 0.2) -> None:
        """A bar of the stage's frame from `a` to `b` (on the frame's plane), bulbs all along it."""
        body = self.body
        (x0, y0, z), (x1, y1, _) = a, b
        add_box(body, (min(x0, x1) - 0.06, min(y0, y1) - 0.06, z - 0.08), (max(x0, x1) + 0.06, max(y0, y1) + 0.06, z), "roof")
        length = max(abs(x1 - x0), abs(y1 - y0))
        count = max(1, round(length / step))
        for k in range(count + 1):
            u = k / count
            add_ellipsoid(body, (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z + 0.03), (0.045, 0.045, 0.03), "bulb", segs=6, rings=3)

    def stage_set(self, left: float, right: float) -> None:
        """The stage's frame: a wall of black behind it, a rectangle of warm bulbs round it with
        bulb pillars either side of the band, a screen in each wing showing the band, a lighting
        truss with its beams, mirror balls throwing light, and speaker towers either side."""
        body, wall = self.body, self.wall
        top = self.y(70)
        z = wall + 0.06
        outer, inner = 4.15, right + 0.15
        add_box(body, (-outer - 1.2, 0.0, wall - 0.6), (outer + 1.2, top + 0.7, wall - 0.25), "roof")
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
            add_box(body, (cx - w, 0.86, z - 0.06), (cx + w, top - 0.24, z - 0.04), "stage-glow-bright")
            for n, dx in enumerate((-0.32, 0.3)):
                fx, base = cx + dx * w * 1.6, 0.86
                add_box(body, (fx - 0.16, base, z - 0.035), (fx + 0.16, base + 1.05, z - 0.03), "night")
                add_ellipsoid(body, (fx, base + 1.28, z - 0.03), (0.17, 0.2, 0.01), "night", segs=10, rings=5)
                for ex in (-0.11, 0.11):
                    add_box(body, (fx + ex - 0.05, base + 1.36, z - 0.03), (fx + ex + 0.05, base + 1.56, z - 0.028), "night", rot_z_deg=-ex * 120)
                if n == 0:
                    add_box(body, (fx - 0.45, base + 0.42, z - 0.028), (fx + 0.3, base + 0.56, z - 0.026), "night", rot_z_deg=25.0)
                else:
                    add_tube(body, [(fx + 0.1, base + 1.2, z - 0.028), (fx + 0.12, base + 1.75, z - 0.028)], 0.03, "night", sides=6)
        # The lighting truss over the band, its cans pointing down, and their beams.
        ty = top - 0.35
        for y in (ty, ty + 0.25):
            add_tube(body, [(-inner + 0.1, y, wall + 0.6), (inner - 0.1, y, wall + 0.6)], 0.025, "truss", sides=6)
        for k in range(9):
            x = -inner + 0.3 + k * (2 * inner - 0.6) / 8
            add_box(body, (x - 0.01, ty, wall + 0.59), (x + 0.01, ty + 0.25, wall + 0.61), "truss")
            add_ellipsoid(body, (x, ty - 0.12, wall + 0.6), (0.09, 0.12, 0.09), "speaker-black", segs=8, rings=4)
            add_ellipsoid(body, (x, ty - 0.2, wall + 0.6), (0.06, 0.03, 0.06), "bulb", segs=8, rings=3)
            if k % 2 == 0:
                lean = (k - 4) * 4.0
                add_box(body, (x - 0.02, 0.9, wall + 0.55), (x + 0.02, ty - 0.2, wall + 0.57), "stage-glow", rot_z_deg=lean, pivot=(x, ty - 0.2, wall + 0.56))
        # Mirror balls in the corners of the frame, beams fanning down over the crowd.
        for side in (-1, 1):
            bx, by, bz = side * 3.62, 3.36, wall + 0.45
            add_tube(body, [(bx, by + 0.3, bz), (bx, by + 1.6, bz)], 0.012, "truss", sides=5)
            add_ellipsoid(body, (bx, by, bz), (0.2, 0.2, 0.2), "mirror-light", segs=10, rings=6)
            for lean, length in ((-20.0, 4.5), (-48.0, 5.5)):
                add_box(body, (bx - 0.018, by - length, bz - 0.018), (bx + 0.018, by, bz + 0.018), "stage-glow", rot_z_deg=side * lean, pivot=(bx, by, bz))
        # Speaker towers either side, in front of the stage: a truss mast and a hung line array.
        for side in (-1, 1):
            sx, sz = side * 4.55, -2.3
            for dx in (-0.12, 0.12):
                for dz in (-0.12, 0.12):
                    add_tube(body, [(sx + dx, 0.0, sz + dz), (sx + dx, 4.4, sz + dz)], 0.018, "truss", sides=5)
            for k in range(9):
                y = 1.4 + k * 0.08
                add_tube(body, [(sx - 0.12, y * 2.0, sz - 0.12), (sx + 0.12, y * 2.0 + 0.08, sz + 0.12)], 0.01, "truss", sides=4)
            for k in range(6):
                y0 = 3.9 - k * 0.3
                add_bevel_box(body, (sx - 0.36, y0 - 0.27, sz - 0.3), (sx + 0.36, y0, sz + 0.25), "speaker-black", bevel=0.02, rot_x_deg=-k * 3.0)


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
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
