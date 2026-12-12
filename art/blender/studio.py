"""Builds scene/studio: the recording studio where the Colonel offers Paws a contract (Act 4).

A PLACEHOLDER until the proper scene is built and passed (punland #767,
docs/design/MODEL_QUALITY.md): the rehearsal room's script (art/blender/rehearsal-room.py)
redressed, so room `studio` keeps the floor, `cam_main` and hit nodes it was laid out with when it
borrowed scene/rehearsal-room. The drum riser and boom mic give way to a mixing desk under the
vocal booth's window with a red ON AIR light; the walls go studio grey; the door says EXIT.
Hit nodes: `hit_door`, `hit_amps`, `hit_setlist`, `hit_keyboard`, `hit_sofa` (`seat_sofa`).

    blender -b --factory-startup --python art/blender/studio.py -- \\
        --out frontend/public/models/scenes/studio.glb \\
        [--previews docs/screenshots/blender/studio]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.scene import Room
from lib.variant import relabel, sibling

base = sibling("rehearsal-room.py")
add_box, add_bevel_box, add_tube, add_ellipsoid = base.add_box, base.add_bevel_box, base.add_tube, base.add_ellipsoid

COLOURS = {
    **base.COLOURS,
    # A paid-for studio: cool grey walls, charcoal foam, a dark teal carpet over the boards.
    "wall": "#3A4150",
    "wall-side": "#323846",
    "wall-patch": "#424A5A",
    "foam-base": "#25262E",
    "foam-cone": "#34364A",
    "foam-alt": "#2E3040",
    "rug-base": "#2F4A4E",
    "rug-worn": "#36565A",
    "rug-border": "#5FA39A",
    "rug-accent": "#C99A54",
    "rug-dark": "#24383B",
    # The desk, the booth and its light.
    "desk": "#26252D",
    "desk-top": "#3A3946",
    "desk-wood": "#6E4628",
    "fader": "#D9CDB4",
    "knob": "#C8483B",
    "meter": "#5FA39A",
    "booth": "#1D2433",
    "booth-far": "#2A3346",
    "speaker": "#1C1D22",
    "cone": "#4A464E",
    "screen-glow": "#9FD8CF",  # self-lit (look.ts GLOW_MATERIALS)
    "neon": "#F2545B",  # self-lit: the ON AIR light
}

TEXTS = {
    "SHOP": "EXIT",
    "MR P. ANO'S REHEARSAL ROOM": "COLONEL RECORDS · STUDIO A",
    "KEEP IT DOWN AFTER 10PM": "QUIET WHEN THE LIGHT IS ON",
}


class Studio(base.RehearsalRoom):
    """The rehearsal room's shell and hotspots, with a control desk where the drums were."""

    def drum_riser(self) -> None:
        """The vocal booth's window on the back wall, and the mixing desk under it (all behind
        z = -2.60, where the floor ends)."""
        wall, body = self.wall, self.body
        z = wall + 0.02
        # Booth window: a deep frame, the dark booth beyond with its own mic, and a glass sheen.
        add_bevel_box(body, (-1.42, 1.02, z), (1.42, 2.46, z + 0.10), "desk-wood", bevel=0.012)
        add_box(body, (-1.32, 1.10, z + 0.02), (1.32, 2.38, z + 0.11), "booth")
        add_box(body, (-1.32, 1.10, z + 0.11), (1.32, 1.34, z + 0.115), "booth-far")
        add_tube(body, [(0.35, 1.10, z + 0.115), (0.35, 1.78, z + 0.115)], 0.012, "chrome", sides=6)
        add_ellipsoid(body, (0.35, 1.86, z + 0.118), (0.05, 0.08, 0.02), "chrome", segs=10, rings=5)
        add_box(body, (-1.20, 2.20, z + 0.116), (-0.50, 2.24, z + 0.118), "screen-glow")
        # ON AIR light over the window.
        add_bevel_box(body, (-0.42, 2.58, z), (0.42, 2.86, z + 0.08), "iron", bevel=0.01)
        add_box(body, (-0.38, 2.61, z + 0.08), (0.38, 2.83, z + 0.09), "neon")
        self.room.sign("on-air", "ON AIR", "ink", 0.15, (0.0, 2.72, z + 0.095), spacing=1.15)

        # The mixing desk: a body, a sloped fader surface, a meter bridge and two monitors.
        d0, d1 = wall + 0.12, wall + 0.86
        add_bevel_box(body, (-1.18, 0.0, d0), (1.18, 0.74, d1), "desk", bevel=0.02)
        add_bevel_box(body, (-1.24, 0.74, d0 - 0.02), (1.24, 0.80, d1 + 0.04), "desk-wood", bevel=0.012)
        add_box(body, (-1.12, 0.80, d0 + 0.08), (1.12, 0.86, d1 - 0.04), "desk-top", rot_x_deg=12.0)
        for i in range(14):
            x = -1.02 + i * 0.157
            add_box(body, (x - 0.012, 0.865, d0 + 0.30), (x + 0.012, 0.875, d1 - 0.10), "iron", rot_x_deg=12.0)
            add_box(body, (x - 0.03, 0.875, d0 + 0.38 + (i * 37 % 5) * 0.05), (x + 0.03, 0.905, d0 + 0.42 + (i * 37 % 5) * 0.05), "fader", rot_x_deg=12.0)
            for k in range(3):
                add_ellipsoid(body, (x, 0.93, d0 + 0.14 + k * 0.06), (0.018, 0.014, 0.018), "knob" if (i + k) % 4 == 0 else "cone", segs=8, rings=4)
        add_bevel_box(body, (-1.12, 0.86, d0), (1.12, 1.02, d0 + 0.10), "desk", bevel=0.008)
        for i in range(10):
            x = -0.95 + i * 0.21
            add_box(body, (x - 0.06, 0.90, d0 + 0.10), (x + 0.06, 0.98, d0 + 0.105), "screen-glow" if i % 3 else "meter")
        for sx in (-0.96, 0.96):
            add_bevel_box(body, (sx - 0.15, 1.02, d0 + 0.02), (sx + 0.15, 1.44, d0 + 0.28), "speaker", bevel=0.02)
            add_ellipsoid(body, (sx, 1.16, d0 + 0.285), (0.09, 0.09, 0.02), "cone", segs=12, rings=5)
            add_ellipsoid(body, (sx, 1.35, d0 + 0.285), (0.035, 0.035, 0.012), "chrome", segs=10, rings=4)

    def mic_stand(self) -> None:
        """A studio chair pushed back from the desk, instead of the boom mic."""
        body = self.body
        cx, cz = -1.55, -2.92
        add_tube(body, [(cx, 0.06, cz), (cx, 0.46, cz)], 0.025, "chrome", sides=8)
        for k in range(5):
            import math

            a = k * 2 * math.pi / 5
            add_tube(body, [(cx, 0.06, cz), (cx + 0.26 * math.cos(a), 0.04, cz + 0.26 * math.sin(a))], 0.016, "iron", sides=6)
        add_bevel_box(body, (cx - 0.24, 0.46, cz - 0.22), (cx + 0.24, 0.56, cz + 0.22), "speaker", bevel=0.03)
        add_bevel_box(body, (cx - 0.22, 0.56, cz - 0.24), (cx + 0.22, 1.08, cz - 0.16), "speaker", bevel=0.04, rot_x_deg=-8.0)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    # The rehearsal room's content (floor and camera): room studio was laid out on it.
    room = Room("rehearsal-room", COLOURS, content=base.DEFAULT_CONTENT)
    relabel(room, TEXTS)
    studio = Studio(room)
    studio.build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
