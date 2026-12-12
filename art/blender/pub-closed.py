"""Builds scene/pub-closed: The Three Crows after closing, where the bartender calls Paws up for
the Encore (Act 4).

A PLACEHOLDER until the proper scene is built and passed (punland #767,
docs/design/MODEL_QUALITY.md): the pub's script (art/blender/pub.py) built again, so room
`pub-closed` keeps the floor, `cam_main` and hit nodes it was laid out with when it borrowed
scene/pub. Last orders have gone: the tables are cleared, the stools and chairs are up on them
legs in the air, but for the one stool kept at the bar in front of the bartender, and the lights are turned down (every tone but the glowing ones darker).
Hit nodes as the pub's: `hit_door`, `hit_fame` and the rest.

    blender -b --factory-startup --python art/blender/pub-closed.py -- \\
        --out frontend/public/models/scenes/pub-closed.glb \\
        [--previews docs/screenshots/blender/pub-closed]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.scene import Room
from lib.variant import sibling

base = sibling("pub.py")
add_lathe, add_tube = base.add_lathe, base.add_tube

#: The self-lit parts (frontend/src/presentation/three3d/look.ts GLOW_MATERIALS) keep their tone.
GLOW = {
    "bulb", "bulbs", "window-glow", "door-glass", "lamp-inner", "lamp-liner", "lamp-glow", "lamp-amber",
    "stair-glow", "exit-glow", "glass-warm", "stage-glow", "stage-glow-bright", "mirror-light",
    "screen-glow", "flame", "flame-hot", "neon",
}
#: Where room pub-closed stands the bartender, behind the bar.
BARTENDER_X = 2.9
#: The pendant lamps are switched off; the wall lamps and the back bar stay on.
OFF = {"bulbs": "#5A4A3A", "lamp-inner": "#3A3428"}
#: How much darker the closed pub is than the open one.
DIM = 0.72


def dimmed(tone: str) -> str:
    r, g, b = (int(tone[i : i + 2], 16) for i in (1, 3, 5))
    return "#{:02X}{:02X}{:02X}".format(*(round(c * DIM) for c in (r, g, b)))


class PubClosed(base.Pub):
    """The pub's set pieces, with every table cleared and its seats upturned on it."""

    def _upturned(self, body, cx: float, cz: float, top: float, yaw_deg: float = 45.0) -> None:
        """A stool or chair upside down on a table top at height `top`: the seat flat on the top,
        four legs splayed up into the air."""
        seat = 0.06
        add_lathe(body, cx, cz, [(top, 0.0), (top + 0.005, 0.12), (top + 0.015, 0.165)], "tap-red", sides=14)
        add_lathe(body, cx, cz, [(top + 0.015, 0.17), (top + seat, 0.15)], "wood-dark", sides=14)
        for k in range(4):
            a = math.radians(yaw_deg) + k * math.pi / 2
            foot = (cx + 0.11 * math.cos(a), top + seat, cz + 0.11 * math.sin(a))
            tip = (cx + 0.16 * math.cos(a), top + seat + 0.42, cz + 0.16 * math.sin(a))
            add_tube(body, [foot, tip], 0.016, "wood-mid", sides=6, smooth=False)
        add_lathe(body, cx, cz, [(top + seat + 0.30, 0.145), (top + seat + 0.32, 0.145)], "brass", sides=14, cap_bottom=False, cap_top=False)

    def _table(self, body, cx, cz, radius, height, pints=()):
        super()._table(body, cx, cz, radius, height, ())
        self._upturned(body, cx, cz, height)

    def _stool(self, body, cx, cz) -> None:
        """Up on the tables (`_table`)."""

    def _bar_stool(self, body, cx, cz) -> None:
        # Up on the counter, except the one in front of the bartender (room pub-closed, x 2.9),
        # kept down for Paws: "Pull up a stool, kid."
        if abs(cx - BARTENDER_X) < 0.7:
            super()._bar_stool(body, cx, cz)
            return
        front = self.lens.depth_at(512)
        top = self.lens.at(748, 385, front + 0.06).y
        self._upturned(body, cx, front - 0.22, top, 30.0)

    def _pub_chair(self, body, cx, cz, yaw_deg) -> None:
        # The bistro tables' chairs stand 0.58 either side of them (pub.py _round_bistro_tables):
        # each goes up on its table's half.
        side = 1 if yaw_deg > 0 else -1
        self._upturned(body, cx + side * 0.40, cz, 0.74, yaw_deg)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    colours = dict(base.COLOURS)
    pictures = base.fame_mosaics(colours)
    colours = {part: OFF.get(part, tone if part in GLOW else dimmed(tone)) for part, tone in colours.items()}
    # The pub's content (floor and camera): room pub-closed was laid out on it.
    room = Room("pub", colours)
    pub = PubClosed(room, pictures)
    pub.ground()
    pub.walls()
    pub.shell()
    pub.ceiling()
    pub.window()
    pub.door()
    pub.kitchen_door()
    pub.stairs_to_holding_pen()
    pub.furniture()
    pub.extra_furniture()
    pub.fame()
    pub.back_bar()
    pub.bar()
    pub.bar_stools()
    pub.lamps()
    pub.wall_props()
    pub.outside()
    pub.body.finish("pub")
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
