"""Builds scene/stadium: the Punland Bowl on the band's big night, a stadium full of fans (Act 4).

A PLACEHOLDER until the proper scene is built and passed (punland #767,
docs/design/MODEL_QUALITY.md): the Holding Pen's stage and crowd (art/blender/holding-pen.py)
taken out of the cellar and set in an open-air bowl, so room `stadium` keeps the floor, `cam_main`
and hit nodes it was laid out with when it borrowed scene/holding-pen. The brick walls, stairs and
toilets are gone: tiered stands packed with fans and their lights climb away on both sides under a
night sky, giant screens flank the stage under a lighting roof, searchlights sweep up, and the
marquee says PUNLAND BOWL. Hit nodes: `hit_stage`, `hit_crowd` (and `hit_amps`).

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
add_box, add_bevel_box, add_ellipsoid = shapes.add_box, shapes.add_bevel_box, shapes.add_ellipsoid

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
    "stage-glow": "#FFD9A0",  # self-lit: searchlight beams
}

TEXTS = {
    "THE HOLDING PEN": "PUNLAND BOWL",
    "LIVE MUSIC NIGHTLY": "PUNLAND BOWL",
    "SOUND DESK · KEEP CLEAR": "FRONT OF HOUSE",
}


class Stadium(base.HoldingPen):
    """The Holding Pen's stage, rig and crowd in an open-air bowl."""

    def bowl(self) -> None:
        body, wall = self.body, self.wall
        left, right = self.wx(330), self.wx(950)
        roof = self.y(60)
        # The night sky, far behind everything, with stars, and a lighter band where the city glows.
        add_box(body, (-120.0, -12.0, -90.0), (120.0, 80.0, -89.5), "night")
        add_box(body, (-120.0, -12.0, -89.4), (120.0, 2.0, -89.2), "night-low")
        for i in range(90):
            x = ((i * 53) % 200) - 100
            y = 6 + (i * 29) % 60
            add_ellipsoid(body, (x, y, -89.0), (0.15, 0.15, 0.05), "bulb", segs=6, rings=3)
        # The stage's frame: a black box round the curtain up to the lighting truss, and its roof.
        add_box(body, (left - 0.7, 0.0, wall - 0.6), (right + 0.7, roof + 0.4, wall - 0.2), "roof")
        for x in (left - 0.8, right + 0.8):
            add_box(body, (x - 0.12, 0.0, wall - 0.3), (x + 0.12, roof + 0.4, wall + 0.5), "iron-mid")
        # The stands: banks either side, each row further out and higher than the one before,
        # running far back, every seat taken, lights held up here and there.
        for side in (-1, 1):
            for row in range(14):
                x = side * (7.2 + row * 1.1)
                y = row * 0.62
                add_box(body, (x - 0.55, 0.0, wall - 70.0), (x + 0.55, y + 0.3, wall + 6.0), "stand")
                add_box(body, (x - 0.55, y + 0.3, wall - 70.0), (x + 0.55, y + 0.34, wall + 6.0), "stand-edge")
                for k in range(40):
                    z = wall + 6.0 - k * 1.8 - 0.8 * (row % 2)
                    tone = "fan-mid" if (k + row) % 3 else "fan-dark"
                    add_ellipsoid(body, (x, y + 0.62, z), (0.24, 0.32, 0.24), tone, segs=5, rings=3)
                    if (k * 7 + row * 3) % 6 == 0:
                        add_ellipsoid(body, (x - side * 0.15, y + 1.08, z), (0.07, 0.1, 0.07), "bulb", segs=5, rings=3)
        # Giant screens either side of the stage.
        for cx in (left - 1.55, right + 1.55):
            add_bevel_box(body, (cx - 0.68, 2.25, wall - 0.3), (cx + 0.68, 3.15, wall - 0.12), "roof", bevel=0.03)
            add_box(body, (cx - 0.64, 2.29, wall - 0.12), (cx + 0.64, 3.11, wall - 0.1), "neon")
            add_box(body, (cx - 0.6, 2.33, wall - 0.1), (cx + 0.6, 3.07, wall - 0.08), "screen-glow")
            self.room.sign(f"screen-{'l' if cx < 0 else 'r'}", "LIVE", "night", 0.3, (cx, 2.7, wall - 0.07), spacing=1.2)
            add_box(body, (cx - 0.06, 0.0, wall - 0.3), (cx + 0.06, 2.25, wall - 0.2), "iron-mid")
        # Searchlights sweeping up from behind the stage.
        for x, lean in ((left - 1.0, 22.0), (left + 1.5, 8.0), (right - 1.5, -8.0), (right + 1.0, -22.0)):
            add_box(body, (x - 0.15, roof, wall - 6.0), (x + 0.15, roof + 40.0, wall - 5.7), "stage-glow", rot_z_deg=lean, pivot=(x, roof, wall - 5.85))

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
    bowl.stage_rig_and_marquee()
    bowl.bowl()
    bowl.body.finish("stadium")
    bowl.crowd()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
