"""Builds scene/backstage: the Punland Bowl's backstage, where the band waits to go on (Act 4).

A PLACEHOLDER until the proper scene is built and passed (punland #767,
docs/design/MODEL_QUALITY.md): the rehearsal room's script (art/blender/rehearsal-room.py)
redressed, so room `backstage` keeps the floor, `cam_main` and hit nodes it was laid out with when
it borrowed scene/rehearsal-room. Black-painted walls, a dressing counter under three bulb-ringed
mirrors where the drum riser was, a stack of flight cases for the boom mic, and the door to the
stage says STAGE. Hit nodes: `hit_door`, `hit_amps`, `hit_setlist`, `hit_keyboard`, `hit_sofa`.

    blender -b --factory-startup --python art/blender/backstage.py -- \\
        --out frontend/public/models/scenes/backstage.glb \\
        [--previews docs/screenshots/blender/backstage]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.scene import Room
from lib.variant import relabel, sibling

base = sibling("rehearsal-room.py")
add_box, add_bevel_box, add_ellipsoid = base.add_box, base.add_bevel_box, base.add_ellipsoid

COLOURS = {
    **base.COLOURS,
    # A venue's back corridor: black paint, grey concrete, the door in stage black.
    "wall": "#24232B",
    "wall-side": "#1E1D24",
    "wall-patch": "#2C2B34",
    "boards": "#3F3E46",
    "boards-alt": "#38373F",
    "board-seams": "#2A2930",
    "door-green": "#2A2A32",
    "door-panel": "#222228",
    "door-trim": "#1C1C22",
    "rug-base": "#5A2F36",
    "rug-worn": "#6A3A42",
    "rug-border": "#C99A54",
    "rug-dark": "#3E2026",
    # Dressing counter, mirrors and flight cases.
    "counter": "#3A2E26",
    "counter-top": "#D9CDB4",
    "mirror-glass": "#8C98B4",
    "case": "#17171C",
    "case-edge": "#A9A6B2",
    "case-stencil": "#D9CDB4",
    "towel": "#E8E0D0",
    "laminate": "#5FA39A",
}

TEXTS = {
    "SHOP": "STAGE",
    "SETLIST": "SETLIST",
    "MR P. ANO'S REHEARSAL ROOM": "PUNLAND BOWL · BACKSTAGE",
    "KEEP IT DOWN AFTER 10PM": "ARTISTS AND CREW ONLY",
}


class Backstage(base.RehearsalRoom):
    """The rehearsal room's shell and hotspots, dressed as a stadium's dressing area."""

    def drum_riser(self) -> None:
        """A dressing counter under three mirrors ringed with bulbs (behind z = -2.60)."""
        wall, body = self.wall, self.body
        z0, z1 = wall + 0.02, wall + 0.62
        add_bevel_box(body, (-1.55, 0.0, z0), (1.55, 0.78, z1), "counter", bevel=0.015)
        add_bevel_box(body, (-1.60, 0.78, z0), (1.60, 0.83, z1 + 0.04), "counter-top", bevel=0.008)
        for mx in (-1.0, 0.0, 1.0):
            add_bevel_box(body, (mx - 0.40, 1.05, z0), (mx + 0.40, 1.95, z0 + 0.04), "case", bevel=0.01)
            add_box(body, (mx - 0.34, 1.11, z0 + 0.04), (mx + 0.34, 1.89, z0 + 0.05), "mirror-glass")
            for k in range(5):
                y = 1.14 + k * 0.18
                for sx in (-0.37, 0.37):
                    add_ellipsoid(body, (mx + sx, y, z0 + 0.06), (0.028, 0.028, 0.028), "bulb", segs=8, rings=4)
            for k in range(4):
                add_ellipsoid(body, (mx - 0.27 + k * 0.18, 1.98, z0 + 0.06), (0.028, 0.028, 0.028), "bulb", segs=8, rings=4)
        # What's on the counter: a towel, a hairbrush, a laminate pass and a bottle of water.
        add_bevel_box(body, (-1.30, 0.83, z1 - 0.32), (-0.90, 0.87, z1 - 0.06), "towel", bevel=0.015)
        add_box(body, (0.20, 0.83, z1 - 0.22), (0.32, 0.836, z1 - 0.06), "laminate", rot_y_deg=12.0)
        add_ellipsoid(body, (0.92, 0.95, z1 - 0.18), (0.035, 0.12, 0.035), "mirror-glass", segs=10, rings=5)

    def mic_stand(self) -> None:
        """Flight cases stacked where the boom mic stood, stencilled for the tour."""
        body = self.body
        for lo, hi in (
            ((-1.82, 0.0, -3.30), (-1.02, 0.62, -2.78)),
            ((-1.74, 0.62, -3.24), (-1.12, 1.06, -2.84)),
            ((-0.98, 0.0, -3.20), (-0.58, 0.48, -2.80)),
        ):
            add_bevel_box(body, lo, hi, "case", bevel=0.012)
            for x in (lo[0], hi[0]):
                add_box(body, (x - 0.012, lo[1], hi[2] - 0.05), (x + 0.012, hi[1], hi[2] + 0.004), "case-edge")
            add_box(body, (lo[0], hi[1] - 0.03, hi[2] - 0.004), (hi[0], hi[1], hi[2] + 0.004), "case-edge")
        self.room.sign("case-stencil", "ON TOUR · FRAGILE", "case-stencil", 0.07, (-1.42, 0.32, -2.772), spacing=1.1)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    # The rehearsal room's content (floor and camera): room backstage was laid out on it.
    room = Room("rehearsal-room", COLOURS, content=base.DEFAULT_CONTENT)
    relabel(room, TEXTS)
    Backstage(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
