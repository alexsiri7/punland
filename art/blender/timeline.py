"""The feed (`scene/timeline`, #353): the hub of the online world where everyone grazes on posts.
Features an iron-strapped wooden feeding trough carrying a conveyor stream of picture cards,
sculpted low-poly instanced grazers (`hit_grazers`), a giant lathed unwinding yarn spool
(`hit_thread`), a glowing floor noughts-and-crosses grid (`hit_hashtag`), a spinning carousel story
rack (`hit_stories`), a chaotic pointed-arrow 'SUGGESTED FOR YOU' signpost (`hit_suggested`), and
floor-edge tab exits (`hit_feed`, `hit_trending`).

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
from lib.online import (
    ONLINE_COLOURS,
    build_online_base,
    ellipsoid,
    extrude_xy,
    lathe,
    online_content,
    strut,
    tab_exit,
)
from lib.scene import UP, Room, box


def build_trough_and_grazers(room: Room, body, wall: float) -> None:
    """Iron-strapped wooden feeding trough with conveyor belt rollers + sculpted instanced grazers."""
    tz = wall - 0.15
    tx0, tx1 = -2.25, 1.95
    # Sturdy A-frame trestle legs with horizontal stretcher beam & brass foot brackets
    for lx in (tx0 + 0.22, -0.15, tx1 - 0.22):
        strut(body, (lx, 0.0, tz - 0.36), (lx, 0.62, tz - 0.28), 0.068, 0.058, "wood-dark", sides=6)
        strut(body, (lx, 0.0, tz + 0.36), (lx, 0.62, tz + 0.28), 0.068, 0.058, "wood-dark", sides=6)
        body.hull(box((lx - 0.06, 0.24, tz - 0.33), (lx + 0.06, 0.32, tz + 0.33)), "wood")
    body.hull(box((tx0 + 0.22, 0.25, tz - 0.045), (tx1 - 0.22, 0.32, tz + 0.045)), "wood-dark")

    # Flared bevelled timber trough body + wrought-iron reinforcing bands & brass bolt heads
    body.hull(box((tx0, 0.56, tz - 0.38), (tx1, 1.02, tz + 0.38)), "wood")
    for bx in (tx0 + 0.08, tx0 + 1.08, -0.15, tx1 - 1.08, tx1 - 0.08):
        body.hull(box((bx - 0.035, 0.54, tz - 0.405), (bx + 0.035, 1.03, tz + 0.405)), "chrome-dark")
        for ry in (0.68, 0.90):
            ellipsoid(body, (bx, ry, tz + 0.41), (0.018, 0.018, 0.012), "brass", segs=6, rings=3)
    # Bevelled oak rim rails + cylindrical conveyor drive rollers at both ends
    body.hull(box((tx0 - 0.05, 1.00, tz - 0.43), (tx1 + 0.05, 1.08, tz - 0.34)), "wood-warm")
    body.hull(box((tx0 - 0.05, 1.00, tz + 0.34), (tx1 + 0.05, 1.08, tz + 0.43)), "wood-warm")
    for rx in (tx0 + 0.08, tx1 - 0.08):
        strut(body, (rx, 0.98, tz - 0.34), (rx, 0.98, tz + 0.34), 0.065, 0.065, "chrome-light", sides=10)
    body.hull(box((tx0 + 0.06, 0.96, tz - 0.33), (tx1 - 0.06, 1.03, tz + 0.33)), "chrome-dark")
    # Glowing conveyor guide strips along both edges
    body.hull(box((tx0 + 0.12, 1.025, tz - 0.335), (tx1 - 0.12, 1.045, tz - 0.305)), "screen-glow")
    body.hull(box((tx0 + 0.12, 1.025, tz + 0.305), (tx1 - 0.12, 1.045, tz + 0.335)), "screen-glow")

    # Conveyor stream of picture-card posts flowing down the trough
    card_cols = ("teal", "violet", "red", "gold", "blue-tick", "clay", "teal", "violet", "gold")
    for idx, col in enumerate(card_cols):
        cx = tx0 + 0.28 + idx * 0.44
        if cx > tx1 - 0.25:
            break
        body.hull(box((cx - 0.165, 1.03, tz - 0.23), (cx + 0.165, 1.07, tz + 0.23)), "cream")
        body.hull(box((cx - 0.125, 1.07, tz - 0.18), (cx + 0.125, 1.095, tz + 0.08)), col)
        body.hull(box((cx - 0.11, 1.07, tz + 0.12), (cx + 0.08, 1.09, tz + 0.17)), "slate")

    # Sculpted instanced low-poly grazers standing heads-down along the trough (`hit_grazers`)
    def make_grazer_mesh(name: str, coat: str, head: str, ear: str, horns: bool = False) -> bpy.types.Mesh:
        g = room.body()
        # Four tapered legs with little hooves
        for sx in (-0.13, 0.13):
            for sz in (-0.21, 0.21):
                strut(g, (sx, 0.0, sz), (sx, 0.86, sz), 0.042, 0.052, "chrome-dark", sides=6)
        # Plump rounded barrel torso + bowed neck & rounded snout grazing over the trough
        ellipsoid(g, (0.0, 1.06, -0.02), (0.24, 0.29, 0.36), coat, segs=10, rings=5)
        strut(g, (0.0, 1.18, 0.22), (0.0, 1.32, 0.38), 0.13, 0.11, coat, sides=8)
        ellipsoid(g, (0.0, 1.30, 0.44), (0.16, 0.17, 0.20), head, segs=10, rings=5)
        for sx in (-0.15, 0.15):
            ellipsoid(g, (sx, 1.46, 0.38), (0.055, 0.11, 0.045), ear, segs=6, rings=3)
            if horns:
                strut(g, (sx * 0.7, 1.45, 0.42), (sx * 1.15, 1.62, 0.36), 0.028, 0.012, "gold", sides=6)
        obj = g.finish(name)
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        return mesh

    kinds = [
        make_grazer_mesh("grazer-cow", "cream", "chrome-dark", "cream"),
        make_grazer_mesh("grazer-goat", "paper", "wood", "gold", horns=True),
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
    # 1. `hit_thread`: lathed double-flange wooden spool of ribbed violet yarn unwinding into coils
    th = room.body()
    sx, sz = -2.85, wall + 0.35
    lathe(th, sx, sz, [(0.0, 0.40), (0.04, 0.41), (0.09, 0.37), (0.12, 0.30)], "wood", sides=14)
    # Wound ribbed yarn barrel
    prof = []
    for k in range(8):
        y0 = 0.12 + k * 0.10
        prof.extend([(y0, 0.28), (y0 + 0.05, 0.315), (y0 + 0.095, 0.285)])
    lathe(th, sx, sz, prof, "violet", sides=14)
    lathe(th, sx, sz, [(0.91, 0.30), (0.94, 0.38), (0.99, 0.41), (1.03, 0.39)], "wood-warm", sides=14)
    lathe(th, sx, sz, [(1.02, 0.12), (1.06, 0.10)], "wood-dark", sides=10)
    # Graceful unwinding yarn loops spilling onto the floor
    pts = [
        (sx + 0.28, 0.34, sz + 0.10),
        (sx + 0.46, 0.14, sz + 0.24),
        (sx + 0.64, 0.05, sz + 0.30),
        (sx + 0.86, 0.04, sz + 0.14),
        (sx + 0.72, 0.05, sz + 0.44),
        (sx + 0.96, 0.04, sz + 0.50),
        (sx + 1.18, 0.04, sz + 0.38),
    ]
    for a, b in zip(pts, pts[1:]):
        strut(th, a, b, 0.028, 0.026, "violet", sides=8)
    room.hotspot("thread", th.finish("thread"), strict=False)

    # 2. `hit_hashtag`: crisp glowing Spray-teal noughts-and-crosses (#) grid inlaid on the floor
    hg = room.body()
    hx, hz = -0.20, -1.05
    for off in (-0.22, 0.22):
        hg.hull(box((hx + off - 0.045, 0.002, hz - 0.56), (hx + off + 0.045, 0.012, hz + 0.56)), "teal-dark")
        hg.hull(box((hx + off - 0.030, 0.010, hz - 0.54), (hx + off + 0.030, 0.018, hz + 0.54)), "screen-glow")
        hg.hull(box((hx - 0.64, 0.002, hz + off - 0.045), (hx + 0.64, 0.012, hz + off + 0.045)), "teal-dark")
        hg.hull(box((hx - 0.62, 0.010, hz + off - 0.030), (hx + 0.62, 0.018, hz + off + 0.030)), "screen-glow")
    room.hotspot("hashtag", hg.finish("hashtag"), strict=False)

    # 3. `hit_stories`: spinning picture-book story carousel rack (clear of SUGGESTED signpost!)
    st = room.body()
    rx, rz = 2.24, wall + 0.22
    lathe(st, rx, rz, [(0.0, 0.32), (0.05, 0.30), (0.10, 0.20), (0.14, 0.09)], "chrome-dark", sides=14)
    strut(st, (rx, 0.12, rz), (rx, 1.76, rz), 0.036, 0.034, "brass", sides=10)
    lathe(st, rx, rz, [(1.74, 0.065), (1.79, 0.085), (1.84, 0.030)], "gold", sides=10)
    for tier_y in (0.60, 1.16):
        st.hull(box((rx - 0.26, tier_y - 0.03, rz - 0.26), (rx + 0.26, tier_y + 0.02, rz + 0.26)), "brass")
        st.hull(box((rx - 0.24, tier_y + 0.02, rz - 0.24), (rx + 0.24, tier_y + 0.42, rz + 0.24)), "wood-dark")
        for dx, dz, col in ((0.0, 0.26, "red"), (0.0, -0.26, "teal"), (0.26, 0.0, "gold"), (-0.26, 0.0, "violet")):
            # Storybook cover + visible cream page block
            st.hull(box((rx + dx - 0.115, tier_y + 0.04, rz + dz - 0.055), (rx + dx + 0.115, tier_y + 0.39, rz + dz + 0.055)), col)
            st.hull(box((rx + dx - 0.095, tier_y + 0.06, rz + dz - 0.04), (rx + dx + 0.095, tier_y + 0.405, rz + dz + 0.04)), "cream")
    st_sign = room.sign("stories-lbl", "STORIES", "red-dark", 0.115, (rx, 1.94, rz + 0.06), spacing=1.18)
    room.hotspot("stories", st.finish("stories"), st_sign, strict=False)

    # 4. `hit_suggested`: chaotic all-directions pointed-arrow "SUGGESTED" signpost on far right
    sg = room.body()
    px, pz = 3.24, wall + 0.50
    lathe(sg, px, pz, [(0.0, 0.20), (0.06, 0.16), (0.12, 0.08)], "chrome-dark", sides=10)
    strut(sg, (px, 0.10, pz), (px, 2.26, pz), 0.052, 0.044, "chrome-light", sides=10)
    ellipsoid(sg, (px, 2.30, pz), (0.065, 0.065, 0.065), "gold", segs=10, rings=5)

    def arrow_blade(ay: float, ax0: float, ax1: float, point_left: bool, col: str) -> None:
        h = 0.095
        tip = 0.14
        if point_left:
            poly = [
                (px + ax0 - tip, ay),
                (px + ax0, ay - h),
                (px + ax1, ay - h),
                (px + ax1, ay + h),
                (px + ax0, ay + h),
            ]
        else:
            poly = [
                (px + ax0, ay - h),
                (px + ax1, ay - h),
                (px + ax1 + tip, ay),
                (px + ax1, ay + h),
                (px + ax0, ay + h),
            ]
        extrude_xy(sg, poly, pz + 0.015, pz + 0.068, col)
        ellipsoid(sg, (px, ay, pz + 0.072), (0.022, 0.022, 0.014), "brass", segs=6, rings=3)

    arrows = (
        (1.94, -0.58, 0.12, True, "teal"),
        (1.64, -0.10, 0.58, False, "red"),
        (1.34, -0.52, 0.14, True, "violet"),
        (1.04, -0.12, 0.52, False, "gold"),
    )
    for ay, ax0, ax1, left, col in arrows:
        arrow_blade(ay, ax0, ax1, left, col)
    sg_sign = room.sign("suggested-lbl", "SUGGESTED", "cream", 0.092, (px - 0.25, 1.94, pz + 0.082), spacing=1.08)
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
