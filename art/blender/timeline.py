"""The feed (`scene/timeline`, #353, quality pass #636): the hub of the online world where everyone
grazes on posts. Features an iron-strapped planked wooden feeding trough with conveyor belt rollers
and crank carrying a stream of picture cards, angular low-poly instanced grazers (`hit_grazers`), a
giant lathed unwinding yarn spool (`hit_thread`), an unobstructed glowing floor noughts-and-crosses
grid (`hit_hashtag`), a spinning wire-and-brass storybook carousel rack (`hit_stories`), a chaotic
pointed-arrow 'SUGGESTED / FOR YOU / WATCH NEXT / MAYBE?' signpost (`hit_suggested`), and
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
    bevel_box,
    build_online_base,
    ellipsoid,
    extrude_xy,
    lathe,
    online_content,
    rot_box,
    strut,
    tab_exit,
)
from lib.scene import Room, box


def build_trough_and_grazers(room: Room, body, wall: float) -> None:
    """Iron-strapped planked wooden feeding trough with conveyor belt rollers & side hand-crank +
    sculpted angular instanced grazers (`hit_grazers`)."""
    tz = wall - 0.15
    tx0, tx1 = -2.25, 1.95
    # Sturdy A-frame trestle legs with diagonal X-braces, stretcher beam & iron foot shoes
    for lx in (tx0 + 0.22, -0.15, tx1 - 0.22):
        strut(body, (lx, 0.0, tz - 0.37), (lx, 0.62, tz - 0.28), 0.068, 0.056, "wood-dark", sides=6)
        strut(body, (lx, 0.0, tz + 0.37), (lx, 0.62, tz + 0.28), 0.068, 0.056, "wood-dark", sides=6)
        bevel_box(body, (lx - 0.075, 0.0, tz - 0.41), (lx + 0.075, 0.06, tz - 0.31), "chrome-dark", bevel=0.008)
        bevel_box(body, (lx - 0.075, 0.0, tz + 0.31), (lx + 0.075, 0.06, tz + 0.41), "chrome-dark", bevel=0.008)
        bevel_box(body, (lx - 0.06, 0.23, tz - 0.34), (lx + 0.06, 0.31, tz + 0.34), "wood", bevel=0.008)
    bevel_box(body, (tx0 + 0.22, 0.24, tz - 0.048), (tx1 - 0.22, 0.315, tz + 0.048), "wood-dark", bevel=0.008)
    # Subtle diagonal cross-braces between bays
    for bx0, bx1 in ((tx0 + 0.26, -0.18), (-0.12, tx1 - 0.26)):
        strut(body, (bx0, 0.28, tz), (bx1, 0.58, tz), 0.026, 0.026, "wood-dark", sides=6)

    # Planked bevelled timber trough body (3 horizontal bevelled slats instead of one raw slab!)
    bevel_box(body, (tx0, 0.56, tz - 0.37), (tx1, 1.00, tz + 0.37), "wood-dark", bevel=0.010)
    for py0, py1, pcol in ((0.57, 0.70, "wood"), (0.715, 0.845, "wood-warm"), (0.86, 0.99, "wood")):
        bevel_box(body, (tx0 - 0.012, py0, tz - 0.392), (tx1 + 0.012, py1, tz + 0.392), pcol, bevel=0.010)
    # Wrought-iron reinforcing straps & brass bolt studs
    for bx in (tx0 + 0.08, tx0 + 1.08, -0.15, tx1 - 1.08, tx1 - 0.08):
        bevel_box(body, (bx - 0.038, 0.54, tz - 0.412), (bx + 0.038, 1.03, tz + 0.412), "chrome-dark", bevel=0.006)
        for ry in (0.64, 0.78, 0.92):
            ellipsoid(body, (bx, ry, tz + 0.418), (0.020, 0.020, 0.013), "brass", segs=6, rings=3)
    # Bevelled oak rim rails + cylindrical conveyor drive rollers + brass side gear crank
    bevel_box(body, (tx0 - 0.06, 1.00, tz - 0.44), (tx1 + 0.06, 1.085, tz - 0.335), "wood-warm", bevel=0.012)
    bevel_box(body, (tx0 - 0.06, 1.00, tz + 0.335), (tx1 + 0.06, 1.085, tz + 0.44), "wood-warm", bevel=0.012)
    for rx in (tx0 + 0.08, tx1 - 0.08):
        strut(body, (rx, 0.98, tz - 0.34), (rx, 0.98, tz + 0.34), 0.068, 0.068, "chrome-light", sides=12)
        strut(body, (rx, 0.98, tz - 0.43), (rx, 0.98, tz + 0.43), 0.028, 0.028, "brass", sides=8)
    # Conveyor hand-crank on the left-front roller end
    strut(body, (tx0 + 0.08, 0.98, tz + 0.43), (tx0 - 0.04, 0.86, tz + 0.47), 0.018, 0.016, "brass", sides=6)
    strut(body, (tx0 - 0.04, 0.86, tz + 0.47), (tx0 - 0.04, 0.86, tz + 0.57), 0.024, 0.022, "wood-warm", sides=8)

    body.hull(box((tx0 + 0.06, 0.96, tz - 0.33), (tx1 - 0.06, 1.03, tz + 0.33)), "chrome-dark")
    # Glowing conveyor guide strips along both edges
    body.hull(box((tx0 + 0.12, 1.025, tz - 0.335), (tx1 - 0.12, 1.048, tz - 0.305)), "screen-glow")
    body.hull(box((tx0 + 0.12, 1.025, tz + 0.305), (tx1 - 0.12, 1.048, tz + 0.335)), "screen-glow")

    # Conveyor stream of picture-card posts flowing down the trough (with slight yaw variety & like dots)
    card_cols = ("teal", "violet", "red", "gold", "blue-tick", "clay", "teal", "violet", "gold")
    for idx, col in enumerate(card_cols):
        cx = tx0 + 0.28 + idx * 0.44
        if cx > tx1 - 0.25:
            break
        yaw = ((idx % 3) - 1) * 4.5
        rot_box(body, (cx, 1.052, tz), (0.33, 0.036, 0.46), (0, yaw, 0), "cream", bevel=0.006)
        rot_box(body, (cx, 1.080, tz - 0.05), (0.255, 0.024, 0.26), (0, yaw, 0), col, bevel=0.004)
        rot_box(body, (cx - 0.04, 1.080, tz + 0.145), (0.16, 0.018, 0.045), (0, yaw, 0), "slate")
        ellipsoid(body, (cx + 0.095, 1.084, tz + 0.145), (0.024, 0.012, 0.024), "red", segs=6, rings=3)

    # Sculpted angular low-poly instanced grazers standing heads-down along the trough (`hit_grazers`)
    # Built in STYLE.md's angular, faceted, species-clear language (no smooth blobby spheres!)
    def make_grazer_mesh(name: str, species: str) -> bpy.types.Mesh:
        g = room.body()
        if species == "cow":
            coat, patch, head_col, snout_col, ear_col = "cream", "chrome-dark", "cream", "spam-pink", "chrome-dark"
        elif species == "goat":
            coat, patch, head_col, snout_col, ear_col = "paper", "wood", "paper", "sepia", "wood"
        else:  # Punland leafy lettuce grazer!
            coat, patch, head_col, snout_col, ear_col = "grass", "grass-light", "grass-light", "teal", "grass"

        # Four tapered legs with angled joints & dark hooves
        for sx in (-0.14, 0.14):
            for sz in (-0.22, 0.20):
                strut(g, (sx, 0.0, sz), (sx, 0.09, sz), 0.048, 0.044, "chrome-dark", sides=6)
                strut(g, (sx, 0.08, sz), (sx, 0.88, sz), 0.042, 0.056, coat if species != "cow" else "chrome-dark", sides=6)
        # Faceted angular barrel torso + shoulder hump + back patch + tail
        ellipsoid(g, (0.0, 1.08, -0.02), (0.24, 0.28, 0.36), coat, segs=8, rings=4, smooth=False)
        ellipsoid(g, (0.06, 1.16, -0.08), (0.19, 0.16, 0.22), patch, segs=7, rings=3, smooth=False)
        strut(g, (0.0, 1.08, -0.34), (0.03, 0.78, -0.44), 0.028, 0.016, coat, sides=5)
        ellipsoid(g, (0.03, 0.74, -0.45), (0.038, 0.055, 0.038), patch, segs=6, rings=3, smooth=False)

        # Bowed neck leaning over the trough
        strut(g, (0.0, 1.20, 0.20), (0.0, 1.32, 0.37), 0.135, 0.110, coat, sides=7)

        if species == "lettuce":
            # Layered faceted cabbage/lettuce leaf crown head with peering eyes!
            ellipsoid(g, (0.0, 1.34, 0.45), (0.175, 0.175, 0.185), "grass-light", segs=8, rings=4, smooth=False)
            for ang in range(0, 360, 60):
                rad = math.radians(ang)
                lx = 0.145 * math.cos(rad)
                ly = 1.44 + 0.075 * abs(math.sin(rad))
                lz = 0.43 + 0.115 * math.sin(rad)
                rot_box(g, (lx, ly, lz), (0.14, 0.16, 0.042), (24, ang, 16), "grass" if ang % 120 == 0 else "teal", bevel=0.008)
            # Crown center leaf tuft
            rot_box(g, (0.0, 1.54, 0.44), (0.12, 0.14, 0.045), (-15, 20, 0), "grass-light", bevel=0.006)
            # Peering eyes on front of lettuce face
            for sx in (-0.068, 0.068):
                ellipsoid(g, (sx, 1.34, 0.61), (0.034, 0.036, 0.020), "cream", segs=7, rings=3, smooth=False)
                ellipsoid(g, (sx, 1.33, 0.628), (0.016, 0.018, 0.012), "chrome-dark", segs=6, rings=3)
        else:
            # Angular faceted cranium + tapered forward snout/muzzle + expressive eyes
            ellipsoid(g, (0.0, 1.36, 0.43), (0.155, 0.155, 0.175), head_col, segs=8, rings=4, smooth=False)
            if species == "cow":
                # Broad boxy-chamfered cow muzzle with dark nostril dots & little curved horns
                bevel_box(g, (-0.125, 1.19, 0.48), (0.125, 1.32, 0.66), snout_col, bevel=0.022)
                for sx in (-0.055, 0.055):
                    ellipsoid(g, (sx, 1.255, 0.662), (0.018, 0.014, 0.010), "chrome-dark", segs=6, rings=3)
                    # Outward floppy ears + stubby upturned horns
                    rot_box(g, (sx * 3.1, 1.40, 0.39), (0.13, 0.065, 0.040), (0, 0, -18 if sx > 0 else 18), ear_col, bevel=0.008)
                    strut(g, (sx * 1.6, 1.48, 0.40), (sx * 2.5, 1.60, 0.42), 0.028, 0.012, "paper", sides=6)
                # Dark cow head blaze/patch
                bevel_box(g, (-0.11, 1.35, 0.50), (0.03, 1.49, 0.59), "chrome-dark", bevel=0.012)
            else:
                # Tapered pointed goat snout + chin beard tuft + swept ridged horns!
                strut(g, (0.0, 1.31, 0.48), (0.0, 1.22, 0.66), 0.115, 0.072, snout_col, sides=6)
                strut(g, (0.0, 1.18, 0.62), (0.0, 1.07, 0.66), 0.036, 0.012, "wood-dark", sides=5)
                for sx in (-0.075, 0.075):
                    rot_box(g, (sx * 2.3, 1.39, 0.40), (0.12, 0.055, 0.035), (0, 0, -28 if sx > 0 else 28), ear_col, bevel=0.006)
                    strut(g, (sx * 1.1, 1.48, 0.42), (sx * 1.8, 1.68, 0.32), 0.030, 0.012, "gold", sides=6)
            # Expressive eyes looking slightly down toward the trough cards
            for sx in (-0.095, 0.095):
                ellipsoid(g, (sx, 1.39, 0.56), (0.032, 0.034, 0.020), "cream", segs=7, rings=3, smooth=False)
                ellipsoid(g, (sx, 1.38, 0.576), (0.016, 0.018, 0.012), "chrome-dark", segs=6, rings=3)

        obj = g.finish(name)
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        return mesh

    kinds = [
        make_grazer_mesh("grazer-cow", "cow"),
        make_grazer_mesh("grazer-goat", "goat"),
        make_grazer_mesh("grazer-lettuce", "lettuce"),
    ]
    grazers = []
    spots = (
        (-1.75, tz - 0.68, 0, 0.06),
        (-0.95, tz - 0.70, 1, -0.09),
        (-0.15, tz - 0.66, 2, 0.03),
        (0.65, tz - 0.72, 0, -0.07),
        (1.40, tz - 0.68, 1, 0.11),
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
    # Shifted slightly left (sx = -3.00) so Paws at start (-2.0) doesn't block the spool!
    th = room.body()
    sx, sz = -3.00, wall + 0.34
    lathe(th, sx, sz, [(0.0, 0.42), (0.04, 0.43), (0.09, 0.39), (0.12, 0.30)], "wood", sides=14)
    # Wound ribbed yarn barrel
    prof = []
    for k in range(8):
        y0 = 0.12 + k * 0.10
        prof.extend([(y0, 0.28), (y0 + 0.05, 0.320), (y0 + 0.095, 0.285)])
    lathe(th, sx, sz, prof, "violet", sides=14)
    # Top bevelled flange with printed cream/gold paper spool label rim & brass spindle core
    lathe(th, sx, sz, [(0.91, 0.30), (0.94, 0.39), (0.99, 0.43), (1.04, 0.40)], "wood-warm", sides=14)
    lathe(th, sx, sz, [(1.03, 0.24), (1.055, 0.23)], "paper", sides=14, smooth=False)
    lathe(th, sx, sz, [(1.05, 0.11), (1.14, 0.09)], "brass", sides=10, smooth=False)
    lathe(th, sx, sz, [(1.13, 0.07), (1.17, 0.06)], "wood-dark", sides=10, smooth=False)
    # Angled knitting needle tucked into the yarn barrel
    strut(th, (sx - 0.16, 0.62, sz + 0.24), (sx + 0.26, 1.38, sz + 0.14), 0.015, 0.012, "chrome-light", sides=8)
    ellipsoid(th, (sx + 0.27, 1.40, sz + 0.14), (0.034, 0.034, 0.034), "red", segs=8, rings=4)
    # Graceful smooth unwinding yarn loops spilling onto the floor
    pts = [
        (sx + 0.29, 0.36, sz + 0.10),
        (sx + 0.48, 0.18, sz + 0.24),
        (sx + 0.66, 0.06, sz + 0.34),
        (sx + 0.90, 0.038, sz + 0.20),
        (sx + 0.78, 0.044, sz + 0.48),
        (sx + 1.04, 0.038, sz + 0.56),
        (sx + 1.28, 0.036, sz + 0.44),
        (sx + 1.46, 0.034, sz + 0.52),
    ]
    for a, b in zip(pts, pts[1:]):
        strut(th, a, b, 0.028, 0.026, "violet", sides=8)
    room.hotspot("thread", th.finish("thread"), strict=False)

    # 2. `hit_hashtag`: unobstructed glowing Spray-teal noughts-and-crosses (#) grid inlaid on floor
    # Positioned at (0.58, -0.82) completely clear of the scroll thumb on the left-center!
    hg = room.body()
    hx, hz = 0.58, -0.82
    bevel_box(hg, (hx - 0.74, 0.002, hz - 0.62), (hx + 0.74, 0.010, hz + 0.62), "chrome-dark", bevel=0.004)
    for off in (-0.21, 0.21):
        hg.hull(box((hx + off - 0.045, 0.006, hz - 0.54), (hx + off + 0.045, 0.015, hz + 0.54)), "teal-dark")
        hg.hull(box((hx + off - 0.028, 0.013, hz - 0.52), (hx + off + 0.028, 0.022, hz + 0.52)), "screen-glow")
        hg.hull(box((hx - 0.62, 0.006, hz + off - 0.045), (hx + 0.62, 0.015, hz + off + 0.045)), "teal-dark")
        hg.hull(box((hx - 0.60, 0.013, hz + off - 0.028), (hx + 0.60, 0.022, hz + off + 0.028)), "screen-glow")
    # Playful inlaid X (gold) and O (red) tokens in two cells so it reads instantly as noughts & crosses!
    rot_box(hg, (hx - 0.41, 0.018, hz - 0.36), (0.20, 0.016, 0.036), (0, 45, 0), "gold", bevel=0.004)
    rot_box(hg, (hx - 0.41, 0.018, hz - 0.36), (0.20, 0.016, 0.036), (0, -45, 0), "gold", bevel=0.004)
    for k in range(12):
        a0 = 2 * math.pi * k / 12
        a1 = 2 * math.pi * (k + 1) / 12
        r = 0.088
        strut(
            hg,
            (hx + 0.41 + r * math.cos(a0), 0.018, hz + 0.36 + r * math.sin(a0)),
            (hx + 0.41 + r * math.cos(a1), 0.018, hz + 0.36 + r * math.sin(a1)),
            0.016, 0.016, "red", sides=6,
        )
    room.hotspot("hashtag", hg.finish("hashtag"), strict=False)

    # 3. `hit_stories`: spinning picture-book story carousel rack (radially symmetric around (rx, rz)
    # because `three3d/room.ts` continuously spins `hit_stories` around its bounding-box centre!)
    st = room.body()
    rx, rz = 2.24, wall + 0.22
    lathe(st, rx, rz, [(0.0, 0.34), (0.04, 0.32), (0.09, 0.21), (0.14, 0.09)], "chrome-dark", sides=14)
    lathe(st, rx, rz, [(0.13, 0.10), (0.18, 0.085)], "brass", sides=12, smooth=False)
    strut(st, (rx, 0.16, rz), (rx, 1.78, rz), 0.038, 0.034, "brass", sides=10)
    lathe(st, rx, rz, [(1.74, 0.075), (1.80, 0.095), (1.86, 0.030)], "gold", sides=10)
    for tier_y in (0.58, 1.15):
        # Bevelled carousel tray + central wooden core + brass wire book retainer rails
        bevel_box(st, (rx - 0.30, tier_y - 0.035, rz - 0.30), (rx + 0.30, tier_y + 0.025, rz + 0.30), "brass", bevel=0.008)
        bevel_box(st, (rx - 0.22, tier_y + 0.02, rz - 0.22), (rx + 0.22, tier_y + 0.44, rz + 0.22), "wood-dark", bevel=0.010)
        # Brass wire retainer bar on all 4 sides
        for dz_bar in (-0.31, 0.31):
            strut(st, (rx - 0.26, tier_y + 0.16, rz + dz_bar), (rx + 0.26, tier_y + 0.16, rz + dz_bar), 0.010, 0.010, "gold", sides=6)
        for dx_bar in (-0.31, 0.31):
            strut(st, (rx + dx_bar, tier_y + 0.16, rz - 0.26), (rx + dx_bar, tier_y + 0.16, rz + 0.26), 0.010, 0.010, "gold", sides=6)
        # Illustrated storybooks on all 4 faces (cover, cream page edge, mini cover art & gold title)
        faces = (
            (0.0, 0.265, "red", "gold", False),
            (0.0, -0.265, "teal", "cream", False),
            (0.265, 0.0, "gold", "violet", True),
            (-0.265, 0.0, "violet", "bulbs", True),
        )
        for dx, dz, col, art_col, rotated in faces:
            if not rotated:
                bevel_box(st, (rx + dx - 0.135, tier_y + 0.03, rz + dz - 0.036), (rx + dx + 0.135, tier_y + 0.42, rz + dz + 0.036), col, bevel=0.006)
                bevel_box(st, (rx + dx - 0.115, tier_y + 0.05, rz + dz - 0.024), (rx + dx + 0.115, tier_y + 0.435, rz + dz + 0.024), "cream", bevel=0.004)
                sgn = 1.0 if dz > 0 else -1.0
                st.hull(box((rx + dx - 0.088, tier_y + 0.18, rz + dz + sgn * 0.032), (rx + dx + 0.088, tier_y + 0.36, rz + dz + sgn * 0.046)), art_col)
                st.hull(box((rx + dx - 0.085, tier_y + 0.09, rz + dz + sgn * 0.032), (rx + dx + 0.085, tier_y + 0.135, rz + dz + sgn * 0.046)), "cream")
            else:
                bevel_box(st, (rx + dx - 0.036, tier_y + 0.03, rz + dz - 0.135), (rx + dx + 0.036, tier_y + 0.42, rz + dz + 0.135), col, bevel=0.006)
                bevel_box(st, (rx + dx - 0.024, tier_y + 0.05, rz + dz - 0.115), (rx + dx + 0.024, tier_y + 0.435, rz + dz + 0.115), "cream", bevel=0.004)
                sgn = 1.0 if dx > 0 else -1.0
                st.hull(box((rx + dx + sgn * 0.032, tier_y + 0.18, rz + dz - 0.088), (rx + dx + sgn * 0.046, tier_y + 0.36, rz + dz + 0.088)), art_col)
                st.hull(box((rx + dx + sgn * 0.032, tier_y + 0.09, rz + dz - 0.085), (rx + dx + sgn * 0.046, tier_y + 0.135, rz + dz + 0.085)), "cream")
    st_sign = room.sign("stories-lbl", "STORIES", "red-dark", 0.12, (rx - 0.05, 2.02, rz + 0.04), spacing=1.16)
    room.hotspot("stories", st.finish("stories"), st_sign, strict=False)

    # 4. `hit_suggested`: chaotic all-directions pointed-arrow signpost on far right with crisp labels!
    sg = room.body()
    px, pz = 3.36, wall + 0.50
    lathe(sg, px, pz, [(0.0, 0.22), (0.04, 0.20), (0.09, 0.13), (0.14, 0.08)], "chrome-dark", sides=12)
    lathe(sg, px, pz, [(0.13, 0.09), (0.18, 0.075)], "brass", sides=10, smooth=False)
    strut(sg, (px, 0.14, pz), (px, 2.28, pz), 0.052, 0.044, "chrome-light", sides=10)
    lathe(sg, px, pz, [(2.24, 0.068), (2.30, 0.080), (2.38, 0.025)], "gold", sides=10)

    arrow_signs = []

    def arrow_blade(ay: float, ax0: float, ax1: float, point_left: bool, col: str, text: str, txt_col: str) -> None:
        h = 0.105
        tip = 0.15
        if point_left:
            poly = [
                (px + ax0 - tip, ay),
                (px + ax0, ay - h),
                (px + ax1, ay - h),
                (px + ax1, ay + h),
                (px + ax0, ay + h),
            ]
            # Place label cleanly on the left body, completely clear of the center brass bolt at px!
            tx = px + 0.5 * (ax0 - 0.02 + min(ax1, -0.07))
        else:
            poly = [
                (px + ax0, ay - h),
                (px + ax1, ay - h),
                (px + ax1 + tip, ay),
                (px + ax1, ay + h),
                (px + ax0, ay + h),
            ]
            # Place label cleanly on the right body, completely clear of the center brass bolt at px!
            tx = px + 0.5 * (max(ax0, 0.07) + ax1 + 0.02)
        extrude_xy(sg, poly, pz + 0.015, pz + 0.072, col)
        ellipsoid(sg, (px, ay, pz + 0.078), (0.024, 0.024, 0.015), "brass", segs=8, rings=3)
        arrow_signs.append(
            room.sign(f"suggested-{text.lower().replace(' ', '-').replace('?', '')}", text, txt_col, 0.088, (tx, ay, pz + 0.086), spacing=1.06)
        )

    arrows = (
        (1.96, -0.68, 0.12, True, "teal", "SUGGESTED", "cream"),
        (1.65, -0.10, 0.62, False, "red", "FOR YOU", "cream"),
        (1.34, -0.64, 0.12, True, "violet", "WATCH NEXT", "cream"),
        (1.03, -0.10, 0.56, False, "gold", "MAYBE?", "chrome-dark"),
    )
    for ay, ax0, ax1, left, col, text, txt_col in arrows:
        arrow_blade(ay, ax0, ax1, left, col, text, txt_col)
    room.hotspot("suggested", sg.finish("suggested"), *arrow_signs, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(entities=[("charli-d-emu-lio", 1.15, -1.10)])
    room = Room("timeline", ONLINE_COLOURS, content=fallback)
    body = room.body()
    # Keep scroll thumb cleanly left of the floor # hashtag grid so they never collide!
    wall, _ = build_online_base(room, body, wall_row=485, thumb_rect=(262, 574, 210, 24))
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
