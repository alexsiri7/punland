"""Builds scene/literal-village: Paws's old bedroom at his mum's house in Literal Village (Act 3).

A PLACEHOLDER (registry "placeholder": true), made so the room has its own model until the
proper scene is built and passed (punland #709, docs/design/MODEL_QUALITY.md). It reuses the
Gutter Lane bedsit's builders (paws-room.py) on the same floor and camera, so the room's
content (door, bed, window, wardrobe, postcard) lines up. It is dressed as a tidy family house,
warm and plain: a single bed with a phone on the pillow, a daylight window onto a field, a fence
and a cow, a desk, and a postcard of Punland. No damp, no kebab neon, no litter tray.

    blender -b --factory-startup --python art/blender/literal-village.py -- \\
        --out frontend/public/models/scenes/literal-village.glb \\
        [--previews docs/screenshots/blender/literal-village]
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.scene import Room

_spec = importlib.util.spec_from_file_location("paws_room", os.path.join(os.path.dirname(os.path.abspath(__file__)), "paws-room.py"))
paws = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paws)
add_box, add_bevel_box = paws.add_box, paws.add_bevel_box
# A family house has no damp: the bedsit's peeling patches are left out.
paws.add_peeling_damp_patch = lambda *args, **kwargs: None

WALL = "#B8A88A"
COLOURS = dict(paws.COLOURS)
COLOURS.update(
    {
        # Warm, clean family-house bedroom: pale papered walls, painted woodwork, oak boards.
        "boards": "#7E6046",
        "boards-alt": "#876850",
        "board-seams": "#5A4332",
        "wall": WALL,
        "wall-stripe": "#AE9E80",
        "wall-side": "#A89879",
        "wall-peel": WALL,
        "plaster": WALL,
        "plaster-dark": WALL,
        "damp-ring": WALL,
        "skirting": "#D9CDB4",
        "cornice": "#D9CDB4",
        "cornice-mid": "#C8BBA0",
        "door-frame": "#D9CDB4",
        "door-paint": "#E2D6C0",
        "door-panel": "#CFC3AB",
        "door-trim": "#C8BBA0",
        "curtain": "#C99A54",
        "curtain-fold": "#A97E40",
        "wardrobe": "#8A6446",
        "wardrobe-dark": "#6B4C35",
        "wardrobe-trim": "#A27A58",
        # The postcard shows Punland's lights at dusk.
        "pc-sky": "#2E3A52",
        "pc-hill": "#4A4A5E",
        "pc-hill-dark": "#2F2D35",
        "pc-cottage": "#E8B566",
        "pc-roof": "#6E6A82",
        "pc-sun": "#F26B9E",
        # The window's daylight village, the single bed and the desk.
        "day-sky": "#9DB8C8",
        "day-cloud": "#E4E2DA",
        "field": "#6E9258",
        "field-far": "#88A46C",
        "fence": "#8A6A4A",
        "cow": "#E8E4DC",
        "cow-patch": "#2F2D35",
        "bed-frame": "#9A7656",
        "duvet": "#4B637E",
        "duvet-stripe": "#C99A54",
        "phone": "#222128",
        "phone-screen": "#86C8CC",
        "desk": "#9A7656",
        "desk-top": "#B08C68",
        "book-red": "#C8483B",
        "book-teal": "#548E87",
        "book-cream": "#E2D6C0",
        "lamp": "#4E7874",
        "certificate": "#E8E4DC",
        "certificate-seal": "#C9A86A",
    }
)

#: The room as Annie has it (room `literal-village`), for the camera and the floor.
CONTENT = {
    "world": "street",
    "model": "scene/literal-village",
    "label": "LITERAL VILLAGE · MY OLD ROOM",
    "place": {"verb": "In", "name": "My old room in Literal Village"},
    "start": {"x": -2.35, "z": -0.59},
    "walkable": [{"x": -4.09, "z": -2.06}, {"x": 4.23, "z": -2.06}, {"x": 3.38, "z": 0.0}, {"x": -3.38, "z": 0.0}],
    "hotspots": [
        {"id": "door", "target": {"node": "door"}, "walkTo": {"x": -3.6, "z": -1.6}},
        {"id": "bed", "target": {"node": "bed"}, "walkTo": {"x": -2.2, "z": -1.8}},
        {"id": "window", "target": {"node": "window"}, "walkTo": {"x": 0.0, "z": -1.9}},
        {"id": "wardrobe", "target": {"node": "wardrobe"}, "walkTo": {"x": 1.2, "z": -1.9}},
        {"id": "postcard", "target": {"node": "postcard"}, "walkTo": {"x": -1.2, "z": -1.9}},
    ],
}

#: The bedsit's words, as they read in a family house.
SIGNS = {
    "GUTTER LANE BEDSITS · RENT DUE FRIDAY": "LITERAL VILLAGE SCHOOL · GOOD WORK",
    "NO AMPLIFIERS AFTER 10PM": "BED BY NINE · LOVE, MUM",
    "LITERAL VILLAGE": "PUNLAND",
    "4B": "PAWS",
}


class OldRoom(paws.PawsRoom):
    """The bedsit's shell, door, postcard and wardrobe, with the house's own bed, window and desk."""

    def build_all(self) -> None:
        self.ground()
        self.shell()
        self.back_wall_and_decor()
        self.guitar_stand()
        self.body.finish("bedroom-shell")

        self.entrance_door()
        self.single_bed()
        self.literal_village_postcard()
        self.day_window()
        self.crooked_wardrobe()
        self.desk()

    def single_bed(self) -> None:
        """A teenager's single bed along the back wall, head to the left, with a phone on the
        pillow: where Paws lies and scrolls (`hit_bed`, `seat_bed`)."""
        wall = self.wall
        bd = self.room.body()
        x0, x1 = -3.30, -1.20
        z0, z1 = wall + 0.06, wall + 1.02
        add_box(bd, (x0, 0.0, z0), (x0 + 0.08, 1.05, z1), "bed-frame")  # headboard
        add_box(bd, (x1 - 0.08, 0.0, z0), (x1, 0.70, z1), "bed-frame")  # footboard
        add_box(bd, (x0, 0.18, z0), (x1, 0.34, z1), "bed-frame")
        for lx in (x0 + 0.04, x1 - 0.04):
            for lz in (z0 + 0.04, z1 - 0.04):
                add_box(bd, (lx - 0.03, 0.0, lz - 0.03), (lx + 0.03, 0.2, lz + 0.03), "bed-frame")
        add_bevel_box(bd, (x0 + 0.08, 0.34, z0 + 0.02), (x1 - 0.08, 0.50, z1 - 0.02), "sheet", bevel=0.03)
        add_bevel_box(bd, (x0 + 0.12, 0.50, z0 + 0.10), (x0 + 0.62, 0.62, z1 - 0.10), "pillow", bevel=0.04)
        add_bevel_box(bd, (x0 + 0.62, 0.42, z0 - 0.0), (x1 - 0.06, 0.58, z1 + 0.04), "duvet", bevel=0.035)
        for k in range(3):
            sx = x0 + 0.90 + k * 0.32
            add_box(bd, (sx, 0.578, z0 + 0.02), (sx + 0.08, 0.586, z1 + 0.02), "duvet-stripe")
            add_box(bd, (sx, 0.30, z1 + 0.035), (sx + 0.08, 0.582, z1 + 0.045), "duvet-stripe")
        add_box(bd, (x0 + 0.62, 0.30, z1 + 0.0), (x1 - 0.06, 0.58, z1 + 0.04), "duvet")
        # The phone on the pillow, screen up
        add_box(bd, (x0 + 0.30, 0.62, z1 - 0.40), (x0 + 0.40, 0.635, z1 - 0.22), "phone")
        add_box(bd, (x0 + 0.31, 0.635, z1 - 0.39), (x0 + 0.39, 0.638, z1 - 0.23), "phone-screen")
        cx = 0.5 * (x0 + x1)
        self.room.seat("bed", (cx, 0.5, z1 + 0.05), facing=0.0, kind="bench")
        self.room.hotspot("bed", bd.finish("bed"), strict=False)

    def day_window(self) -> None:
        """The sash window in daylight: sky, a field, a fence and a cow being a cow (`hit_window`)."""
        wall = self.wall
        win = self.room.body()
        x0, x1, y0, y1 = self.win_x0, self.win_x1, self.win_y0, self.win_y1
        zb = wall - 0.28
        add_box(win, (x0 - 0.05, y0 - 0.05, zb - 0.20), (x1 + 0.05, y1 + 0.05, zb - 0.16), "day-sky")
        add_box(win, (x0 + 0.10, y1 - 0.42, zb - 0.16), (x0 + 0.62, y1 - 0.28, zb - 0.14), "day-cloud")
        add_box(win, (x0 + 0.70, y1 - 0.62, zb - 0.16), (x1 - 0.06, y1 - 0.50, zb - 0.14), "day-cloud")
        add_box(win, (x0 - 0.05, y0 - 0.05, zb - 0.14), (x1 + 0.05, y0 + 0.62, zb - 0.11), "field-far")
        add_box(win, (x0 - 0.05, y0 - 0.05, zb - 0.11), (x1 + 0.05, y0 + 0.40, zb - 0.08), "field")
        # Fence: posts and two rails
        px = x0
        while px < x1:
            add_box(win, (px, y0 + 0.20, zb - 0.075), (px + 0.03, y0 + 0.52, zb - 0.06), "fence")
            px += 0.26
        for ry in (y0 + 0.30, y0 + 0.44):
            add_box(win, (x0 - 0.05, ry, zb - 0.07), (x1 + 0.05, ry + 0.025, zb - 0.055), "fence")
        # The cow
        cx, cy = x0 + 0.78, y0 + 0.42
        add_box(win, (cx - 0.20, cy, zb - 0.05), (cx + 0.16, cy + 0.17, zb - 0.03), "cow")
        add_box(win, (cx + 0.12, cy + 0.08, zb - 0.05), (cx + 0.25, cy + 0.20, zb - 0.03), "cow")
        add_box(win, (cx - 0.10, cy + 0.05, zb - 0.03), (cx + 0.02, cy + 0.14, zb - 0.025), "cow-patch")
        add_box(win, (cx + 0.20, cy + 0.15, zb - 0.03), (cx + 0.25, cy + 0.19, zb - 0.025), "cow-patch")
        for lx in (cx - 0.17, cx - 0.10, cx + 0.06, cx + 0.12):
            add_box(win, (lx, cy - 0.12, zb - 0.05), (lx + 0.035, cy, zb - 0.03), "cow")
        # Frame, sash bars, sill and curtains
        t = 0.06
        for a, b in (((x0 - t, y0 - t), (x1 + t, y0)), ((x0 - t, y1), (x1 + t, y1 + t)), ((x0 - t, y0), (x0, y1)), ((x1, y0), (x1 + t, y1))):
            add_box(win, (a[0], a[1], zb), (b[0], b[1], wall + 0.03), "skirting")
        mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        add_box(win, (mx - 0.02, y0, zb + 0.10), (mx + 0.02, y1, zb + 0.13), "skirting")
        add_box(win, (x0, my - 0.025, zb + 0.10), (x1, my + 0.025, zb + 0.14), "skirting")
        add_box(win, (x0 - 0.12, y0 - 0.10, wall - 0.02), (x1 + 0.12, y0 - 0.04, wall + 0.16), "skirting")
        add_box(win, (x0 - 0.20, y1 + 0.12, wall + 0.02), (x1 + 0.20, y1 + 0.16, wall + 0.06), "brass")
        for side in (-1, 1):
            edge = x0 - 0.18 if side < 0 else x1 + 0.02
            for k in range(3):
                fx = edge + k * 0.055
                add_box(win, (fx, y0 - 0.20, wall + 0.04), (fx + 0.05, y1 + 0.12, wall + 0.09 + 0.02 * (k % 2)), "curtain" if k % 2 == 0 else "curtain-fold")
        self.room.hotspot("window", win.finish("window"), strict=False)

    def desk(self) -> None:
        """A school desk on the right with books, a lamp and a framed certificate above it."""
        wall = self.wall
        dk = self.body = self.room.body()
        x0, x1 = 2.70, 4.20
        z0, z1 = wall + 0.04, wall + 0.66
        add_box(dk, (x0, 0.72, z0), (x1, 0.77, z1), "desk-top")
        for lx in (x0 + 0.03, x1 - 0.07):
            add_box(dk, (lx, 0.0, z0 + 0.03), (lx + 0.04, 0.72, z1 - 0.03), "desk")
        add_box(dk, (x1 - 0.55, 0.40, z0 + 0.03), (x1 - 0.07, 0.72, z1 - 0.03), "desk")
        # Books
        bx = x0 + 0.12
        for col, w, h in (("book-red", 0.06, 0.26), ("book-teal", 0.05, 0.22), ("book-cream", 0.07, 0.28), ("book-red", 0.05, 0.2)):
            add_box(dk, (bx, 0.77, z0 + 0.08), (bx + w, 0.77 + h, z0 + 0.30), col)
            bx += w + 0.01
        # Lamp
        add_box(dk, (x1 - 0.40, 0.77, z0 + 0.10), (x1 - 0.26, 0.80, z0 + 0.24), "lamp")
        add_box(dk, (x1 - 0.345, 0.80, z0 + 0.15), (x1 - 0.315, 1.18, z0 + 0.19), "lamp")
        add_box(dk, (x1 - 0.44, 1.12, z0 + 0.10), (x1 - 0.22, 1.24, z0 + 0.30), "lamp")
        add_box(dk, (x1 - 0.42, 1.10, z0 + 0.12), (x1 - 0.24, 1.12, z0 + 0.28), "bulb")
        # Chair
        cz = z1 + 0.10
        add_box(dk, (x0 + 0.45, 0.42, cz - 0.05), (x0 + 0.90, 0.46, cz + 0.38), "desk")
        add_box(dk, (x0 + 0.45, 0.46, cz + 0.34), (x0 + 0.90, 0.92, cz + 0.38), "desk")
        for lx in (x0 + 0.47, x0 + 0.85):
            for lz in (cz - 0.03, cz + 0.33):
                add_box(dk, (lx, 0.0, lz), (lx + 0.03, 0.42, lz + 0.03), "desk")
        # Framed certificate
        add_box(dk, (x0 + 0.30, 1.50, wall + 0.005), (x0 + 1.10, 2.10, wall + 0.03), "bed-frame")
        add_box(dk, (x0 + 0.35, 1.55, wall + 0.03), (x0 + 1.05, 2.05, wall + 0.04), "certificate")
        add_box(dk, (x0 + 0.86, 1.60, wall + 0.04), (x0 + 0.98, 1.72, wall + 0.05), "certificate-seal")
        self.room.sign("certificate", "WELL DONE", "ink", 0.07, (x0 + 0.66, 1.88, wall + 0.045), spacing=1.08)
        dk.finish("desk")


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("literal-village", COLOURS, content=CONTENT)
    sign = room.sign

    def village_sign(name, text, *rest, **kw):
        return sign(name, SIGNS.get(text, text), *rest, **kw)

    room.sign = village_sign
    OldRoom(room).build_all()
    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
