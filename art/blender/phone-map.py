"""The Phone Home Screen (`scene/phone-map`): Punland's Online Map, replacing the tabletop city map
whenever Paws is Online. Mirrors `art/blender/map.py` with a high-angle 48-degree tabletop camera
and `character_scale`, showing a giant sleek dark-charcoal smartphone lying flat as a walkable
world. Features a "PUNLAND 5G" status bar & battery, cream/lavender app-icon grid with dashed
locked "?" placeholder slots, a chunky "CLOSE" signpost (`hit_close`), and 5 miniature 3D app-icon
dioramas (`hit_bird-place`, `hit_timeline`, `hit_photo-booth`, `hit_trending`, `hit_inbox`) that
appear on the phone as the player discovers each online place.

    blender -b --factory-startup --python art/blender/phone-map.py -- \\
        --out frontend/public/models/scenes/phone-map.glb \\
        [--previews docs/screenshots/blender/phone-map]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

from lib.build import blender
from lib.export import arguments, empty_scene, export_glb
from lib.online import (
    ONLINE_COLOURS,
    bevel_box,
    ellipsoid,
    extrude_xy,
    lathe,
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

COLOURS = {
    **ONLINE_COLOURS,
    "desk-bg": "#5A5568",        # muted dusk desk surface around the phone
    "phone-body": "#26272E",     # dark-charcoal machined phone frame
    "phone-edge": "#3A3C46",     # bevelled outer bezel highlight
    "phone-screen": "#E8E4DC",   # bright cream phone wallpaper
    "grid-line": "#CFC8BA",      # subtle icon-grid guide lines
    "slot-empty": "#D9CDB4",     # faint locked "?" tile fill
    "slot-border": "#9E97A8",    # dashed/bevelled locked slot outline
    "whatsapp-green": "#4A8B78", # cozy sage-green Inbox tile
    "park-green": "#3E6B4C",     # lush Greenroom Park tile
    "foliage-dark": "#263B32",
    "foliage-lit": "#486B55",
    "stage-amber": "#B5783E",    # warm Band Stage tile
    "stage-curtain": "#7A3038",  # mini velvet stage backdrop
    "doom-red": "#C8483B",       # Feed / DOOM tile
    "studio-violet": "#8A7FA8",  # Photo Studio tile
}

# Tabletop camera matching map.py so giant Paws walks neatly across the smartphone screen!
CAM_LOOK = (0.05, 0.0, -1.65)
CAM_DOWN = math.radians(48)
CAM_DISTANCE = 9.8
CAM_YFOV = math.radians(28)
CHARACTER_SCALE = 0.40


def phone_camera(cam) -> None:
    look = Vector(CAM_LOOK)
    eye = look + Vector((0.0, math.sin(CAM_DOWN), math.cos(CAM_DOWN))) * CAM_DISTANCE
    cam.location = blender(tuple(eye))
    cam.rotation_euler = (math.pi / 2 - CAM_DOWN, 0, 0)
    cam.data.angle_y = CAM_YFOV
    cam["character_scale"] = CHARACTER_SCALE


def build_phone_chassis(room: Room, body) -> None:
    """Walkable giant horizontal smartphone lying flat on a muted dusk desk."""
    # Walkable floor at y = 0 covering the phone screen (asset contract)
    room.floor([(-4.6, -3.55), (4.6, -3.55), (4.6, FRONT), (-4.6, FRONT)], "phone-screen")
    # Wide desk table surface slightly below y = 0 so edges never show void
    body.plate([(-14.0, -0.08, -12.0), (14.0, -0.08, -12.0), (14.0, -0.08, 8.0), (-14.0, -0.08, 8.0)], "desk-bg", UP)

    # Machined smartphone bezel surrounding the walkable screen (-4.6..4.6, -3.55..0.015)
    # Left, right, top (-Z), bottom (+Z) bezel bars slightly raised around the screen
    bevel_box(body, (-5.35, -0.08, -4.05), (-4.55, 0.12, 0.55), "phone-body", bevel=0.04)
    bevel_box(body, (4.55, -0.08, -4.05), (5.35, 0.12, 0.55), "phone-body", bevel=0.04)
    bevel_box(body, (-5.35, -0.08, -4.05), (5.35, 0.12, -3.50), "phone-body", bevel=0.04)
    bevel_box(body, (-5.35, -0.08, 0.02), (5.35, 0.12, 0.55), "phone-body", bevel=0.04)
    # Crisp metallic edge rim
    bevel_box(body, (-5.42, -0.08, -4.12), (-5.30, 0.09, 0.62), "phone-edge", bevel=0.02)
    bevel_box(body, (5.30, -0.08, -4.12), (5.42, 0.09, 0.62), "phone-edge", bevel=0.02)
    # Front camera lens (left bezel) + Home button pill (right bezel)
    lathe(body, -4.95, -1.75, [(0.11, 0.12), (0.14, 0.10)], "phone-edge", sides=12, smooth=False)
    lathe(body, -4.95, -1.75, [(0.13, 0.06), (0.15, 0.05)], "teal-dark", sides=10, smooth=False)
    bevel_box(body, (4.78, 0.09, -2.05), (5.12, 0.15, -1.45), "phone-edge", bevel=0.03)

    # Top status bar strip across screen (-Z edge): signal bars, "PUNLAND 5G", battery
    body.plate([(-4.52, 0.003, -3.48), (4.52, 0.003, -3.48), (4.52, 0.003, -3.14), (-4.52, 0.003, -3.14)], "paper", UP)
    for k, h in enumerate((0.06, 0.11, 0.16, 0.21)):
        bx = -4.20 + k * 0.10
        bevel_box(body, (bx, 0.004, -3.20 - h), (bx + 0.06, 0.025, -3.20), "chrome-dark", bevel=0.004)
    # Battery icon on far right of status bar
    bevel_box(body, (3.70, 0.004, -3.40), (4.26, 0.025, -3.22), "chrome-dark", bevel=0.006)
    bevel_box(body, (3.74, 0.012, -3.37), (4.14, 0.032, -3.25), "teal", bevel=0.004)
    bevel_box(body, (4.26, 0.006, -3.35), (4.33, 0.025, -3.27), "chrome-dark", bevel=0.004)
    s_status = room.sign("phone-status", "PUNLAND 5G", "chrome-dark", 0.17, (-2.80, 0.03, -3.31), spacing=1.15)
    s_status.rotation_euler = (0.0, 0.0, 0.0)

    # Walkable lane grid on the phone screen (clean white-cream lanes between app tiles)
    for gx in (-3.6, -1.8, 0.0, 1.8, 3.6):
        body.plate([(gx - 0.04, 0.002, -3.08), (gx + 0.04, 0.002, -3.08), (gx + 0.04, 0.002, -0.08), (gx - 0.04, 0.002, -0.08)], "grid-line", UP)
    for gz in (-2.95, -1.55, -0.15):
        body.plate([(-4.42, 0.002, gz - 0.04), (4.42, 0.002, gz - 0.04), (4.42, 0.002, gz + 0.04), (-4.42, 0.002, gz + 0.04)], "grid-line", UP)

    # All app slots on the phone screen are now live Online World spaces!


def _app_plinth(body, cx: float, cz: float, col: str) -> float:
    """Chunky rounded-feel squircle app-icon base plinth resting on y = 0."""
    bevel_box(body, (cx - 0.66, 0.0, cz - 0.54), (cx + 0.66, 0.05, cz + 0.54), "chrome-dark", bevel=0.022)
    bevel_box(body, (cx - 0.62, 0.04, cz - 0.50), (cx + 0.62, 0.16, cz + 0.50), col, bevel=0.026)
    return 0.16


def build_app_dioramas(room: Room) -> None:
    """Each discovered online destination as a chunky miniature 3D app tile (`hit_<hotspot>`)."""

    # 1. `hit_bird-place` — Top-left (-2.70, -2.25): teal squircle + Victorian birdhouse & blue bird!
    bp = room.body()
    bx, bz = -2.70, -2.25
    by = _app_plinth(bp, bx, bz, "teal")
    strut(bp, (bx - 0.10, by, bz - 0.05), (bx - 0.10, by + 0.55, bz - 0.05), 0.05, 0.045, "wood", sides=8)
    bevel_box(bp, (bx - 0.34, by + 0.48, bz - 0.25), (bx + 0.14, by + 0.90, bz + 0.15), "cream", bevel=0.014)
    bp.hull([
        (bx - 0.42, by + 0.88, bz - 0.30), (bx + 0.22, by + 0.88, bz - 0.30),
        (bx + 0.22, by + 0.88, bz + 0.20), (bx - 0.42, by + 0.88, bz + 0.20),
        (bx - 0.10, by + 1.18, bz - 0.30), (bx - 0.10, by + 1.18, bz + 0.20),
    ], "teal-dark")
    ellipsoid(bp, (bx - 0.10, by + 0.72, bz + 0.16), (0.075, 0.075, 0.025), "chrome-dark", segs=8, rings=3)
    # Chirping bird perched beside birdhouse
    ellipsoid(bp, (bx + 0.28, by + 0.28, bz + 0.10), (0.14, 0.11, 0.11), "blue-tick", segs=8, rings=4, smooth=False)
    strut(bp, (bx + 0.40, by + 0.34, bz + 0.10), (bx + 0.54, by + 0.32, bz + 0.10), 0.035, 0.010, "gold", sides=6)
    bp_lbl = room.sign("lbl-bird-place", "BIRD PLACE", "cream", 0.145, (bx, by + 0.02, bz + 0.56), spacing=1.12)
    room.hotspot("bird-place", bp.finish("bird-place"), bp_lbl, strict=False)

    # 2. `hit_timeline` — Top-center (-0.55, -2.25): coral-red tile + moving belt & mini DOOM doorway!
    tl = room.body()
    tx, tz = -0.55, -2.25
    ty = _app_plinth(tl, tx, tz, "doom-red")
    # Mini travelator conveyor
    bevel_box(tl, (tx - 0.46, ty, tz - 0.18), (tx + 0.42, ty + 0.14, tz + 0.28), "chrome-dark", bevel=0.012)
    for k in range(3):
        cx = tx - 0.26 + k * 0.26
        bevel_box(tl, (cx - 0.06, ty + 0.14, tz - 0.06), (cx + 0.06, ty + 0.17, tz + 0.16), "screen-glow", bevel=0.004)
    # Mini DOOM gate on left end of conveyor
    bevel_box(tl, (tx - 0.50, ty, tz - 0.28), (tx - 0.22, ty + 0.86, tz + 0.32), "chrome-dark", bevel=0.016)
    bevel_box(tl, (tx - 0.46, ty + 0.08, tz - 0.16), (tx - 0.20, ty + 0.68, tz + 0.20), "violet", bevel=0.010)
    doom_s = room.sign("mini-doom", "DOOM", "red", 0.11, (tx - 0.36, ty + 0.78, tz + 0.34), spacing=1.10)
    tl_lbl = room.sign("lbl-timeline", "THE FEED", "cream", 0.145, (tx, ty + 0.02, tz + 0.56), spacing=1.12)
    room.hotspot("timeline", tl.finish("timeline"), doom_s, tl_lbl, strict=False)

    # 3. `hit_photo-booth` — Bottom-left (-2.70, -0.82): dusty violet tile + mini ring light & bellows camera!
    pb = room.body()
    px, pz = -2.70, -0.82
    py = _app_plinth(pb, px, pz, "studio-violet")
    # Mini Hollywood ring light hoop
    strut(pb, (px - 0.24, py, pz), (px - 0.24, py + 0.36, pz), 0.028, 0.024, "chrome-dark", sides=8)
    for k in range(12):
        a0, a1 = 2 * math.pi * k / 12, 2 * math.pi * (k + 1) / 12
        strut(pb, (px - 0.24 + 0.22 * math.cos(a0), py + 0.58 + 0.22 * math.sin(a0), pz),
              (px - 0.24 + 0.22 * math.cos(a1), py + 0.58 + 0.22 * math.sin(a1), pz), 0.026, 0.026, "bulbs", sides=6)
    # Mini vintage box camera
    bevel_box(pb, (px + 0.08, py + 0.04, pz - 0.18), (px + 0.48, py + 0.42, pz + 0.20), "wood-warm", bevel=0.014)
    strut(pb, (px + 0.28, py + 0.24, pz + 0.18), (px + 0.28, py + 0.24, pz + 0.34), 0.11, 0.10, "brass", sides=10)
    strut(pb, (px + 0.28, py + 0.24, pz + 0.32), (px + 0.28, py + 0.24, pz + 0.37), 0.08, 0.08, "screen-glow", sides=10)
    pb_lbl = room.sign("lbl-photo-booth", "STUDIO", "cream", 0.145, (px, py + 0.02, pz + 0.56), spacing=1.12)
    room.hotspot("photo-booth", pb.finish("photo-booth"), pb_lbl, strict=False)

    # 4. `hit_trending` — Top-right (1.60, -2.25): sign-gold tile + mini treadmill & blue-tick rosette!
    tr = room.body()
    rx, rz = 1.60, -2.25
    ry = _app_plinth(tr, rx, rz, "gold")
    bevel_box(tr, (rx - 0.48, ry, rz - 0.18), (rx + 0.28, ry + 0.16, rz + 0.24), "chrome-dark", bevel=0.012)
    bevel_box(tr, (rx - 0.42, ry + 0.14, rz - 0.12), (rx + 0.22, ry + 0.19, rz + 0.18), "screen-glow", bevel=0.004)
    # Mini blue-tick prize rosette
    strut(tr, (rx + 0.28, ry, rz - 0.10), (rx + 0.28, ry + 0.62, rz - 0.10), 0.028, 0.025, "chrome-light", sides=8)
    strut(tr, (rx + 0.28, ry + 0.68, rz - 0.16), (rx + 0.28, ry + 0.68, rz - 0.02), 0.24, 0.24, "blue-tick", sides=14)
    strut(tr, (rx + 0.28, ry + 0.68, rz - 0.04), (rx + 0.28, ry + 0.68, rz + 0.02), 0.15, 0.15, "cream", sides=12)
    tr_lbl = room.sign("lbl-trending", "TRENDING", "chrome-dark", 0.145, (rx, ry + 0.02, rz + 0.56), spacing=1.12)
    room.hotspot("trending", tr.finish("trending"), tr_lbl, strict=False)

    # 5. `hit_inbox` — Bottom-center (0.95, -0.78): WhatsApp sage-green tile + speech bubble sofa & red 42 badge!
    ib = room.body()
    ix, iz = 0.95, -0.78
    iy = _app_plinth(ib, ix, iz, "whatsapp-green")
    # Cozy miniature green speech-bubble chat booth
    bevel_box(ib, (ix - 0.36, iy + 0.02, iz - 0.24), (ix + 0.36, iy + 0.50, iz + 0.20), "cream", bevel=0.020)
    extrude_xy(ib, [(ix - 0.20, iy + 0.08), (ix - 0.34, iy - 0.02), (ix - 0.04, iy + 0.08)], iz + 0.10, iz + 0.22, "cream")
    for dx in (-0.16, 0.0, 0.16):
        ellipsoid(ib, (ix + dx, iy + 0.26, iz + 0.22), (0.045, 0.045, 0.025), "whatsapp-green", segs=8, rings=3)
    # Red notification badge tucked neatly on right corner so it never overlaps Trending!
    strut(ib, (ix + 0.46, iy + 0.44, iz - 0.10), (ix + 0.46, iy + 0.44, iz + 0.02), 0.18, 0.18, "red", sides=14)
    badge_s = room.sign("inbox-badge-42", "42", "cream", 0.15, (ix + 0.46, iy + 0.44, iz + 0.04))
    ib_lbl = room.sign("lbl-inbox", "INBOX", "cream", 0.145, (ix, iy + 0.02, iz + 0.56), spacing=1.12)
    room.hotspot("inbox", ib.finish("inbox"), badge_s, ib_lbl, strict=False)

    # 6. `hit_greenroom` — Bottom-left-center (-0.70, -0.78): lush green park tile + tiny dusk tree, park bench & golden musical note!
    gr = room.body()
    gx, gz = -0.70, -0.78
    gy = _app_plinth(gr, gx, gz, "park-green")
    # Tiny stylized park tree on left of tile
    strut(gr, (gx - 0.28, gy, gz - 0.14), (gx - 0.28, gy + 0.44, gz - 0.14), 0.048, 0.034, "wood-dark", sides=7)
    ellipsoid(gr, (gx - 0.28, gy + 0.60, gz - 0.14), (0.24, 0.19, 0.21), "foliage-dark", segs=8, rings=4, smooth=False)
    ellipsoid(gr, (gx - 0.34, gy + 0.72, gz - 0.10), (0.17, 0.14, 0.16), "foliage-lit", segs=7, rings=3, smooth=False)
    # Tiny slatted park bench in front-center
    bevel_box(gr, (gx - 0.06, gy + 0.06, gz + 0.04), (gx + 0.42, gy + 0.14, gz + 0.24), "wood-warm", bevel=0.008)
    bevel_box(gr, (gx - 0.06, gy + 0.14, gz - 0.01), (gx + 0.42, gy + 0.32, gz + 0.06), "wood", bevel=0.008)
    for lx in (gx - 0.01, gx + 0.37):
        strut(gr, (lx, gy, gz + 0.16), (lx, gy + 0.12, gz + 0.16), 0.020, 0.020, "chrome-dark", sides=6)
        strut(gr, (lx, gy, gz + 0.02), (lx, gy + 0.28, gz + 0.02), 0.020, 0.020, "chrome-dark", sides=6)
    # Tiny golden eighth-note floating beside the bench
    nx, nz = gx + 0.26, gz - 0.22
    ellipsoid(gr, (nx - 0.06, gy + 0.34, nz), (0.085, 0.065, 0.045), "gold", segs=8, rings=4, smooth=False)
    strut(gr, (nx, gy + 0.36, nz), (nx, gy + 0.80, nz), 0.022, 0.022, "gold", sides=6)
    rot_box(gr, (nx + 0.10, gy + 0.75, nz), (0.22, 0.07, 0.045), (0, 0, -18), "gold", bevel=0.006)
    gr_lbl = room.sign("lbl-greenroom", "GREENROOM", "cream", 0.135, (gx, gy + 0.02, gz + 0.56), spacing=1.08)
    room.hotspot("greenroom", gr.finish("greenroom"), gr_lbl, strict=False)

    # 7. `hit_band-stage` — Bottom-right (2.60, -0.78): warm stage plinth + tiny amp stack, mic stand & overhead spotlights!
    bs = room.body()
    sx, sz = 2.60, -0.78
    sy = _app_plinth(bs, sx, sz, "stage-amber")
    # Mini dark stage deck & velvet curtain backdrop
    bevel_box(bs, (sx - 0.50, sy, sz - 0.36), (sx + 0.50, sy + 0.08, sz + 0.32), "wood-dark", bevel=0.010)
    bevel_box(bs, (sx - 0.46, sy + 0.06, sz - 0.34), (sx + 0.46, sy + 0.62, sz - 0.24), "stage-curtain", bevel=0.012)
    # Mini overhead truss bar + 3 glowing spotlight bulbs
    strut(bs, (sx - 0.44, sy + 0.06, sz - 0.26), (sx - 0.44, sy + 0.72, sz - 0.26), 0.024, 0.022, "chrome-dark", sides=6)
    strut(bs, (sx + 0.44, sy + 0.06, sz - 0.26), (sx + 0.44, sy + 0.72, sz - 0.26), 0.024, 0.022, "chrome-dark", sides=6)
    strut(bs, (sx - 0.48, sy + 0.72, sz - 0.26), (sx + 0.48, sy + 0.72, sz - 0.26), 0.026, 0.026, "chrome-dark", sides=6)
    for lx in (-0.24, 0.0, 0.24):
        ellipsoid(bs, (sx + lx, sy + 0.65, sz - 0.20), (0.055, 0.055, 0.045), "bulbs", segs=8, rings=4)
    # Mini amp stack on left of stage
    bevel_box(bs, (sx - 0.38, sy + 0.08, sz - 0.16), (sx - 0.10, sy + 0.42, sz + 0.06), "chrome-dark", bevel=0.012)
    bevel_box(bs, (sx - 0.34, sy + 0.12, sz + 0.04), (sx - 0.14, sy + 0.36, sz + 0.08), "slot-border", bevel=0.004)
    # Mini mic stand front-center
    lathe(bs, sx + 0.12, sz + 0.10, [(sy + 0.08, 0.09), (sy + 0.11, 0.06)], "chrome-dark", sides=8, smooth=False)
    strut(bs, (sx + 0.12, sy + 0.10, sz + 0.10), (sx + 0.12, sy + 0.56, sz + 0.10), 0.016, 0.014, "chrome-light", sides=6)
    ellipsoid(bs, (sx + 0.12, sy + 0.60, sz + 0.12), (0.042, 0.052, 0.042), "gold", segs=8, rings=4)
    # Mini leaning guitar on right of stage
    ellipsoid(bs, (sx + 0.34, sy + 0.22, sz - 0.04), (0.08, 0.11, 0.04), "doom-red", segs=8, rings=4, smooth=False)
    strut(bs, (sx + 0.34, sy + 0.30, sz - 0.05), (sx + 0.34, sy + 0.56, sz - 0.10), 0.015, 0.014, "wood", sides=6)
    bs_lbl = room.sign("lbl-band-stage", "BAND STAGE", "cream", 0.135, (sx, sy + 0.02, sz + 0.56), spacing=1.08)
    room.hotspot("band-stage", bs.finish("band-stage"), bs_lbl, strict=False)

    # 8. `hit_close` — Far right (3.35, -1.65): chunky tactile CLOSE signpost cleanly inside frame!
    cl = room.body()
    cx, cz = 3.35, -1.65
    strut(cl, (cx, 0.0, cz), (cx, 0.85, cz), 0.06, 0.055, "wood-dark", sides=8)
    bevel_box(cl, (cx - 0.56, 0.56, cz - 0.12), (cx + 0.56, 1.06, cz + 0.12), "red", bevel=0.016)
    bevel_box(cl, (cx - 0.50, 0.62, cz + 0.06), (cx + 0.50, 1.00, cz + 0.15), "cream", bevel=0.008)
    cl_lbl = room.sign("close-lbl", "CLOSE", "red", 0.22, (cx, 0.81, cz + 0.17), spacing=1.15)
    room.hotspot("close", cl.finish("close"), cl_lbl, strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = {
        "world": "online",
        "start": {"x": -1.60, "z": -1.55},
        "walkable": [
            {"x": -4.2, "z": -3.0},
            {"x": 4.2, "z": -3.0},
            {"x": 4.2, "z": -0.1},
            {"x": -4.2, "z": -0.1},
        ],
        "hotspots": [],
    }
    room = Room("phone-map", COLOURS, content=fallback)
    body = room.body()
    build_phone_chassis(room, body)
    body.finish("phone-map")
    build_app_dioramas(room)

    phone_camera(room.camera())
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
