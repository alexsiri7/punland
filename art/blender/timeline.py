"""The feed (`scene/timeline`, #353): the hub of the online world where everyone grazes on posts.
Features a long wooden feeding trough carrying a conveyor stream of picture cards, low-poly
instanced grazers (`hit_grazers`), a giant unwinding yarn spool (`hit_thread`), a painted floor
noughts-and-crosses grid (`hit_hashtag`), a spinning story rack (`hit_stories`), a chaotic
'SUGGESTED FOR YOU' signpost (`hit_suggested`), and floor-edge tab exits (`hit_feed`,
`hit_trending`).

    blender -b --factory-startup --python art/blender/timeline.py -- \\
        --out frontend/public/models/scenes/timeline.glb \\
        [--previews docs/screenshots/blender/timeline]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from lib.export import arguments, empty_scene, export_glb
from lib.online import ONLINE_COLOURS, build_online_base, online_content, strut, tab_exit
from lib.scene import UP, Room, box


def build_trough_and_grazers(room: Room, body, wall: float) -> None:
    """Long wooden feeding trough with conveyor belt of picture cards + instanced low-poly grazers."""
    tz = wall - 0.15
    tx0, tx1 = -2.25, 1.95
    # Heavy trestle legs & long wooden trough box
    for lx in (tx0 + 0.18, 0.0, tx1 - 0.18):
        body.hull(box((lx - 0.08, 0.0, tz - 0.34), (lx + 0.08, 0.62, tz + 0.34)), "wood-dark")
    body.hull(box((tx0, 0.56, tz - 0.38), (tx1, 1.02, tz + 0.38)), "wood")
    # Rim bevel + glowing conveyor track inside
    body.hull(box((tx0 - 0.04, 1.00, tz - 0.42), (tx1 + 0.04, 1.07, tz - 0.34)), "wood-warm")
    body.hull(box((tx0 - 0.04, 1.00, tz + 0.34), (tx1 + 0.04, 1.07, tz + 0.42)), "wood-warm")
    body.hull(box((tx0 + 0.04, 0.96, tz - 0.33), (tx1 - 0.04, 1.02, tz + 0.33)), "chrome-dark")
    # Conveyor stream of picture-card posts flowing down the trough
    card_cols = ("teal", "violet", "red", "gold", "blue-tick", "clay", "teal", "violet", "gold")
    for idx, col in enumerate(card_cols):
        cx = tx0 + 0.28 + idx * 0.44
        if cx > tx1 - 0.25:
            break
        body.hull(box((cx - 0.16, 1.02, tz - 0.22), (cx + 0.16, 1.06, tz + 0.22)), "cream")
        body.hull(box((cx - 0.12, 1.06, tz - 0.17), (cx + 0.12, 1.08, tz + 0.08)), col)
        body.hull(box((cx - 0.11, 1.06, tz + 0.12), (cx + 0.07, 1.08, tz + 0.16)), "slate")

    # Instanced low-poly grazers standing heads-down along the trough (`hit_grazers`)
    def make_grazer_mesh(name: str, coat: str, head: str, ear: str) -> bpy.types.Mesh:
        g = room.body()
        # Four legs, torso, bowed neck & head gazing down into the feeding trough (clearly visible over rim!)
        for sx in (-0.13, 0.13):
            for sz in (-0.20, 0.20):
                g.hull(box((sx - 0.045, 0.0, sz - 0.045), (sx + 0.045, 0.82, sz + 0.045)), "chrome-dark")
        g.hull(box((-0.21, 0.78, -0.30), (0.21, 1.32, 0.28)), coat)
        # Bowed neck & head dipping toward +Z (trough)
        g.hull(box((-0.15, 1.12, 0.24), (0.15, 1.44, 0.56)), head)
        for sx in (-0.15, 0.15):
            g.hull(box((sx - 0.035, 1.38, 0.30), (sx + 0.035, 1.56, 0.39)), ear)
        obj = g.finish(name)
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        return mesh

    kinds = [
        make_grazer_mesh("grazer-cow", "cream", "chrome-dark", "cream"),
        make_grazer_mesh("grazer-goat", "paper", "wood", "gold"),
        make_grazer_mesh("grazer-lettuce", "grass", "teal", "grass"),
    ]
    grazers = []
    spots = (
        (-1.75, tz - 0.68, 0, 0.05),
        (-0.95, tz - 0.70, 1, -0.08),
        (-0.15, tz - 0.66, 2, 0.02),
        (0.65, tz - 0.72, 0, -0.06),
        (1.40, tz - 0.68, 1, 0.10),
    )
    for n, (gx, gz, kind, rot) in enumerate(spots):
        obj = bpy.data.objects.new(f"grazer-{n:02d}", kinds[kind])
        bpy.context.scene.collection.objects.link(obj)
        obj.location = (gx, -gz, 0.0)
        obj.rotation_euler = (0.0, 0.0, rot)
        grazers.append(obj)
    room.hotspot("grazers", *grazers, strict=False)


def build_props(room: Room, wall: float) -> None:
    # 1. `hit_thread`: giant wooden spool of violet yarn unwinding into a tangle on left
    th = room.body()
    sx, sz = -2.85, wall + 0.35
    strut(th, (sx, 0.0, sz), (sx, 0.10, sz), 0.38, 0.38, "wood", sides=12)
    strut(th, (sx, 0.10, sz), (sx, 0.92, sz), 0.28, 0.28, "violet", sides=12)
    strut(th, (sx, 0.92, sz), (sx, 1.02, sz), 0.38, 0.38, "wood", sides=12)
    # Unwinding yarn loops spilling onto the floor
    pts = [
        (sx + 0.25, 0.30, sz + 0.12),
        (sx + 0.55, 0.06, sz + 0.28),
        (sx + 0.85, 0.04, sz + 0.10),
        (sx + 0.62, 0.05, sz + 0.45),
        (sx + 1.05, 0.04, sz + 0.42),
    ]
    for a, b in zip(pts, pts[1:]):
        strut(th, a, b, 0.026, 0.026, "violet", sides=6)
    room.hotspot("thread", th.finish("thread"), strict=False)

    # 2. `hit_hashtag`: crisp Spray-teal noughts-and-crosses (#) grid painted on the floor
    hg = room.body()
    hx, hz = -0.20, -1.05
    for off in (-0.22, 0.22):
        hg.plate([(hx + off - 0.035, 0.006, hz - 0.55), (hx + off + 0.035, 0.006, hz - 0.55),
                  (hx + off + 0.035, 0.006, hz + 0.55), (hx + off - 0.035, 0.006, hz + 0.55)], "teal", UP)
        hg.plate([(hx - 0.62, 0.006, hz + off - 0.035), (hx + 0.62, 0.006, hz + off - 0.035),
                  (hx + 0.62, 0.006, hz + off + 0.035), (hx - 0.62, 0.006, hz + off + 0.035)], "teal", UP)
    room.hotspot("hashtag", hg.finish("hashtag"), strict=False)

    # 3. `hit_stories`: spinning picture-book story rack on stage right
    st = room.body()
    rx, rz = 2.45, wall + 0.20
    strut(st, (rx, 0.0, rz), (rx, 0.08, rz), 0.30, 0.26, "chrome-dark", sides=10)
    strut(st, (rx, 0.08, rz), (rx, 1.78, rz), 0.035, 0.035, "brass", sides=8)
    for tier_y in (0.62, 1.18):
        st.hull(box((rx - 0.24, tier_y, rz - 0.24), (rx + 0.24, tier_y + 0.42, rz + 0.24)), "wood-dark")
        for dx, dz, col in ((0.0, 0.26, "red"), (0.0, -0.26, "teal"), (0.26, 0.0, "gold"), (-0.26, 0.0, "violet")):
            st.hull(box((rx + dx - 0.11, tier_y + 0.04, rz + dz - 0.05), (rx + dx + 0.11, tier_y + 0.38, rz + dz + 0.05)), col)
    st_sign = room.sign("stories-lbl", "STORIES", "gold", 0.12, (rx, 1.88, rz + 0.06), spacing=1.18)
    room.hotspot("stories", st.finish("stories"), st_sign, strict=False)

    # 4. `hit_suggested`: chaotic all-directions "SUGGESTED FOR YOU" signpost on far right
    sg = room.body()
    px, pz = 3.20, wall + 0.50
    strut(sg, (px, 0.0, pz), (px, 2.25, pz), 0.05, 0.045, "chrome-light", sides=8)
    arrows = (
        (1.92, -0.62, 0.12, "teal"),
        (1.64, -0.10, 0.62, "red"),
        (1.36, -0.54, 0.15, "violet"),
        (1.08, -0.12, 0.56, "gold"),
    )
    for ay, ax0, ax1, col in arrows:
        sg.hull(box((px + ax0, ay - 0.09, pz + 0.01), (px + ax1, ay + 0.09, pz + 0.06)), col)
    sg_sign = room.sign("suggested-lbl", "SUGGESTED", "cream", 0.095, (px - 0.25, 1.92, pz + 0.072), spacing=1.10)
    room.hotspot("suggested", sg.finish("suggested"), sg_sign, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("charli-d-emu-lio", 1.15, -1.10)])
    room = Room("timeline", ONLINE_COLOURS, content=fallback)
    body = room.body()
    wall, _ = build_online_base(room, body, wall_row=485)
    build_trough_and_grazers(room, body, wall)
    body.finish("timeline")

    build_props(room, wall)

    tab_exit(room, "feed", "house", -2.55, -0.05, label="PAGE")
    tab_exit(room, "trending", "flame", 2.55, -0.05, label="TRENDING")

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
