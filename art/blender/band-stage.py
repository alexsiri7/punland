"""The Physical Band Stage (`scene/band-stage`): the Online World's walkable 3D rehearsal and
soundcheck stage, accessed from the Phone Home Screen (`phone-map`). Recruited bandmates stand
physically on the six marked stage spots (`hit_slot-front-left`, `hit_slot-front-center`,
`hit_slot-front-right`, `hit_slot-back-left`, `hit_slot-back-center`, `hit_slot-back-right`),
playing their assigned instruments live on stage. Features a framed stage deck with footlights,
crimson velvet backdrop curtains, overhead steel lighting truss with warm spotlights & "BAND STAGE"
marquee, backline amp stacks, a physical wooden instrument rack on stage right, and a `PHONE`
return signpost (`hit_phone`) leading back to `phone-map`.

    blender -b --factory-startup --python art/blender/band-stage.py -- \\
        --out frontend/public/models/scenes/band-stage.glb \\
        [--previews docs/screenshots/blender/band-stage]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.export import arguments, empty_scene, export_glb
from lib.online import (
    ONLINE_COLOURS,
    bevel_box,
    ellipsoid,
    lathe,
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

# Indie Dusk + Warm Online Stage palette (docs/design/STYLE.md)
COLOURS = {
    **ONLINE_COLOURS,
    # Stage hall walls & online screen-glow accents
    "hall-wall": "#262D42",
    "hall-wall-deep": "#1E2233",
    "hall-trim": "#343648",
    # Stage timber deck & trim
    "deck": "#46352C",
    "deck-alt": "#3C2D25",
    "deck-seam": "#2A1F19",
    "deck-apron": "#2F2D35",
    # Velvet stage curtains
    "curtain": "#6E3036",
    "curtain-shade": "#522228",
    "curtain-lit": "#873D44",
    # Truss, amps, monitors & hardware
    "truss": "#1E2028",
    "truss-mid": "#343744",
    "amp-cab": "#1C1D22",
    "amp-grille": "#4A464E",
    "amp-tweed": "#7A5E42",
    "amp-trim": "#C9C0AE",
    # Physical stage spot mats
    "mat-dark": "#26272E",
    "mat-inner": "#353744",
    "mat-rim-front": "#E3C58A",
    "mat-rim-back": "#5FA39A",
    # Instrument rack & props
    "rack-wood": "#6E462C",
    "rack-warm": "#8A5A3A",
    "guitar-red": "#C8483B",
    "guitar-teal": "#5FA39A",
    "guitar-gold": "#C99A54",
    "fascia": "#1C1D24",
    "iron": "#1E2026",
}

# Exact physical coordinates of the 6 stage spots (matched in frontend/src/content/rooms/band-stage.json)
STAGE_SPOTS: tuple[tuple[str, float, float, bool], ...] = (
    ("slot-front-left", -1.85, -1.20, True),
    ("slot-front-center", 0.00, -1.10, True),
    ("slot-front-right", 1.85, -1.20, True),
    ("slot-back-left", -2.05, -2.35, False),
    ("slot-back-center", 0.00, -2.45, False),
    ("slot-back-right", 2.05, -2.35, False),
)


def _curtain_drape(body, x0: float, x1: float, z: float, y_top: float, folds: int) -> None:
    """Pleated velvet stage curtain panel along X at depth Z."""
    w = (x1 - x0) / folds
    for k in range(folds):
        cx = x0 + (k + 0.5) * w
        depth_off = 0.06 if k % 2 == 0 else -0.04
        col = "curtain-lit" if k % 3 == 0 else ("curtain" if k % 2 == 0 else "curtain-shade")
        bevel_box(
            body,
            (cx - w * 0.54, 0.0, z + depth_off - 0.06),
            (cx + w * 0.54, y_top, z + depth_off + 0.06),
            col,
            bevel=0.025,
        )


def _amp_stack(body, cx: float, cz: float, yaw_deg: float = 0.0, tweed: bool = False) -> None:
    """Chunky beveled guitar/bass amp stack (cabinet + head + brass knobs + glowing pilot light)."""
    rad = math.radians(yaw_deg)
    s, c = math.sin(rad), math.cos(rad)

    def wp(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + lx * c + lz * s, ly, cz - lx * s + lz * c)

    cab_col = "amp-tweed" if tweed else "amp-cab"
    # Bottom 4x12 speaker cabinet
    rot_box(body, wp(0.0, 0.44, 0.0), (0.86, 0.88, 0.44), (0, yaw_deg, 0), cab_col, bevel=0.022)
    rot_box(body, wp(0.0, 0.44, 0.21), (0.74, 0.74, 0.04), (0, yaw_deg, 0), "amp-grille", bevel=0.008)
    rot_box(body, wp(0.0, 0.44, 0.225), (0.78, 0.03, 0.02), (0, yaw_deg, 0), "amp-trim", bevel=0.004)
    # Amp head perched on top
    rot_box(body, wp(0.0, 1.04, -0.02), (0.76, 0.32, 0.36), (0, yaw_deg, 0), cab_col, bevel=0.018)
    rot_box(body, wp(0.0, 1.00, 0.16), (0.66, 0.12, 0.03), (0, yaw_deg, 0), "brass", bevel=0.005)
    for kx in (-0.22, -0.12, -0.02, 0.08, 0.18):
        ellipsoid(body, wp(kx, 1.00, 0.185), (0.024, 0.024, 0.020), "amp-cab", segs=8, rings=3)
    # Glowing red/gold pilot lamp
    ellipsoid(body, wp(0.27, 1.00, 0.185), (0.020, 0.020, 0.018), "bulbs", segs=8, rings=3)


def _pa_speaker(body, cx: float, cz: float, yaw_deg: float = 0.0) -> None:
    """Tall PA monitor column on a tripod stand."""
    lathe(body, cx, cz, [(0.0, 0.28), (0.08, 0.22), (0.14, 0.05)], "truss", sides=8)
    strut(body, (cx, 0.10, cz), (cx, 1.35, cz), 0.038, 0.034, "truss", sides=8)
    rot_box(body, (cx, 1.68, cz), (0.52, 0.86, 0.42), (0, yaw_deg, 0), "amp-cab", bevel=0.024)
    rad = math.radians(yaw_deg)
    s, c = math.sin(rad), math.cos(rad)
    rot_box(body, (cx + 0.20 * s, 1.68, cz + 0.20 * c), (0.42, 0.74, 0.04), (0, yaw_deg, 0), "amp-grille", bevel=0.008)
    ellipsoid(body, (cx + 0.22 * s, 1.50, cz + 0.22 * c), (0.14, 0.14, 0.03), "truss-mid", segs=10, rings=4)
    ellipsoid(body, (cx + 0.22 * s, 1.88, cz + 0.22 * c), (0.10, 0.10, 0.03), "truss-mid", segs=10, rings=4)


def _par_can(body, cx: float, cy: float, cz: float, yaw_deg: float = 0.0) -> None:
    """Stage spotlight par-can clamped below the overhead lighting truss."""
    strut(body, (cx, cy + 0.18, cz), (cx, cy + 0.02, cz), 0.018, 0.018, "truss", sides=6)
    rot_box(body, (cx, cy - 0.08, cz + 0.04), (0.18, 0.18, 0.26), (28, yaw_deg, 0), "truss", bevel=0.020)
    ellipsoid(body, (cx, cy - 0.14, cz + 0.15), (0.075, 0.075, 0.035), "bulbs", segs=8, rings=4)


def _instrument_rack(body, cx: float, cz: float) -> None:
    """Physical wooden A-frame instrument rack on stage right holding guitars, bass & keys prop."""
    # Wooden end frames & rails
    for dx in (-0.68, 0.68):
        strut(body, (cx + dx, 0.0, cz + 0.22), (cx + dx, 0.84, cz - 0.04), 0.035, 0.030, "rack-wood", sides=6)
        strut(body, (cx + dx, 0.0, cz - 0.22), (cx + dx, 0.84, cz - 0.04), 0.035, 0.030, "rack-wood", sides=6)
        strut(body, (cx + dx, 0.14, cz - 0.20), (cx + dx, 0.14, cz + 0.20), 0.026, 0.026, "rack-wood", sides=6)
    bevel_box(body, (cx - 0.72, 0.12, cz + 0.08), (cx + 0.72, 0.19, cz + 0.20), "rack-warm", bevel=0.010)
    bevel_box(body, (cx - 0.72, 0.12, cz - 0.18), (cx + 0.72, 0.19, cz - 0.08), "rack-warm", bevel=0.010)
    bevel_box(body, (cx - 0.72, 0.76, cz - 0.09), (cx + 0.72, 0.84, cz + 0.01), "rack-warm", bevel=0.010)

    # Three stylized guitars / basses leaning in the rack
    for gx, body_col, neck_h in (
        (cx - 0.42, "guitar-red", 1.18),
        (cx - 0.02, "guitar-gold", 1.24),
        (cx + 0.38, "guitar-teal", 1.32),
    ):
        # Guitar lower & upper bouts
        ellipsoid(body, (gx, 0.34, cz + 0.04), (0.14, 0.18, 0.055), body_col, segs=10, rings=4, smooth=False)
        ellipsoid(body, (gx, 0.52, cz + 0.01), (0.11, 0.12, 0.050), body_col, segs=10, rings=4, smooth=False)
        # Neck & headstock
        strut(body, (gx, 0.56, cz), (gx, neck_h, cz - 0.10), 0.024, 0.020, "rack-wood", sides=6)
        rot_box(body, (gx, neck_h + 0.07, cz - 0.11), (0.065, 0.14, 0.026), (-10, 0, 0), body_col, bevel=0.005)


def _build_stage_spots(room: Room) -> None:
    """Builds the 6 physical stage spot mats (`hit_slot-*`) with low-profile rims, center gaffer X,
    front-line floor wedge monitors, and generous invisible pick proxies so dragging/clicking
    directly on the 3D stage feels crisp and responsive."""
    for slot_id, sx, sz, is_front in STAGE_SPOTS:
        sp = room.body()
        rim_col = "mat-rim-front" if is_front else "mat-rim-back"
        # Octagonal low-profile rubberized stage spot mat sitting cleanly on y = 0
        lathe(sp, sx, sz, [(0.002, 0.48), (0.015, 0.46)], rim_col, sides=10, smooth=False)
        lathe(sp, sx, sz, [(0.006, 0.42), (0.018, 0.40)], "mat-dark", sides=10, smooth=False)
        lathe(sp, sx, sz, [(0.010, 0.32), (0.020, 0.30)], "mat-inner", sides=10, smooth=False)
        # Crisp gaffer-tape X mark in the center of the spot
        rot_box(sp, (sx, 0.022, sz), (0.24, 0.004, 0.042), (0, 45, 0), rim_col, bevel=0.001)
        rot_box(sp, (sx, 0.022, sz), (0.24, 0.004, 0.042), (0, -45, 0), rim_col, bevel=0.001)
        # Compact angled floor monitor wedge in front of the front-line spots
        if is_front:
            rot_box(sp, (sx, 0.09, sz + 0.50), (0.44, 0.18, 0.24), (-26, 0, 0), "amp-cab", bevel=0.012)
            rot_box(sp, (sx, 0.14, sz + 0.46), (0.36, 0.10, 0.03), (-26, 0, 0), "amp-grille", bevel=0.004)

        # Pick proxy slightly taller than the flat mat so projected hotspotBounds are easy to target
        proxy = room.body()
        proxy.hull(box((sx - 0.52, 0.0, sz - 0.42), (sx + 0.52, 0.42, sz + 0.42)), "mat-dark")
        room.hotspot(slot_id, sp.finish(slot_id), proxy.finish(f"proxy_{slot_id}"))


def _build_phone_signpost(room: Room) -> None:
    """Wrought-iron wayfinding signpost (`hit_phone`) on the front-left stage edge returning to `phone-map`."""
    sp = room.body()
    px, pz = -3.45, -0.52
    lathe(sp, px, pz, [(0.0, 0.13), (0.08, 0.11), (0.18, 0.055)], "iron", sides=10)
    strut(sp, (px, 0.14, pz), (px, 1.32, pz), 0.038, 0.034, "iron", sides=8)
    lathe(sp, px, pz, [(1.30, 0.05), (1.39, 0.068), (1.46, 0.015)], "gold", sides=8)

    bevel_box(sp, (px - 0.44, 0.80, pz - 0.042), (px + 0.44, 1.24, pz + 0.042), "fascia", bevel=0.012)
    bevel_box(sp, (px - 0.39, 0.85, pz + 0.028), (px + 0.39, 1.19, pz + 0.058), "cream", bevel=0.008)
    bevel_box(sp, (px - 0.33, 0.90, pz + 0.052), (px - 0.17, 1.14, pz + 0.076), "iron", bevel=0.005)
    bevel_box(sp, (px - 0.30, 0.93, pz + 0.070), (px - 0.20, 1.11, pz + 0.082), "teal", bevel=0.003)

    lbl = room.sign("phone-sign-lbl", "PHONE", "fascia", 0.145, (px + 0.11, 1.02, pz + 0.076), spacing=1.12)
    proxy = room.body()
    proxy.hull(box((px - 0.50, 0.0, pz - 0.16), (px + 0.50, 1.48, pz + 0.16)), "fascia")
    room.hotspot("phone", sp.finish("phone"), lbl, proxy.finish("proxy_phone"))


def build_band_stage(room: Room, body) -> None:
    """Walkable 3D Soundcheck Stage: framed timber planks, footlights, velvet curtains, overhead
    steel truss with warm spotlights & 'BAND STAGE' marquee, backline amps, and instrument rack."""
    lens = room.lens
    back_z = -3.75
    left, right = room.sides(back_z)
    left -= 2.4
    right += 2.4
    top_y = lens.at(640, -10, back_z).y
    ceil_y = top_y + 2.2

    # 1. Walkable flat floor at y = 0 + apron behind camera (zero void!)
    room.floor([(-12.0, back_z - 0.5), (12.0, back_z - 0.5), (12.0, FRONT), (-12.0, FRONT)], "deck-apron")
    body.plate([(-12.0, 0.0, FRONT), (12.0, 0.0, FRONT), (12.0, 0.0, room.front + 0.2), (-12.0, 0.0, room.front + 0.2)], "deck-apron", UP)

    # Framed central stage timber deck planks (x = -3.9..3.9, z = -3.55..-0.28)
    bevel_box(body, (-4.02, 0.0005, -3.60), (4.02, 0.005, -0.24), "brass", bevel=0.002)
    bevel_box(body, (-3.92, 0.002, -3.54), (3.92, 0.007, -0.32), "deck", bevel=0.002)
    plank_d = 0.36
    z = -3.52
    row = 0
    while z < -0.36:
        z_next = min(z + plank_d, -0.34)
        if row % 2 == 1:
            body.plate([(-3.90, 0.0078, z + 0.01), (3.90, 0.0078, z + 0.01), (3.90, 0.0078, z_next - 0.01), (-3.90, 0.0078, z_next - 0.01)], "deck-alt", UP)
        body.plate([(-3.90, 0.0082, z_next - 0.008), (3.90, 0.0082, z_next - 0.008), (3.90, 0.0082, z_next + 0.008), (-3.90, 0.0082, z_next + 0.008)], "deck-seam", UP)
        z = z_next
        row += 1

    # Subtle front stage footlight cans along the front brass lip (outside walkable spot paths)
    for fx in (-3.10, -2.55, -0.95, 0.95, 2.55, 3.10):
        bevel_box(body, (fx - 0.12, 0.0, -0.24), (fx + 0.12, 0.09, -0.10), "truss", bevel=0.010)
        ellipsoid(body, (fx, 0.075, -0.22), (0.065, 0.035, 0.035), "bulbs", segs=8, rings=3)

    # 2. Closed-set soundcheck hall shell with online teal/violet accent wash strips
    room.shell(body, left, right, back_z, ceil_y, "hall-wall", floor="deck-apron")
    # Online screen-glow vertical light strips flanking the stage wings
    for sx, col in ((-4.35, "teal"), (-4.12, "violet"), (4.12, "violet"), (4.35, "teal")):
        bevel_box(body, (sx - 0.05, 0.15, back_z + 0.04), (sx + 0.05, 3.35, back_z + 0.12), col, bevel=0.008)

    # 3. Pleated Crimson Velvet Stage Curtains along back & side wings
    _curtain_drape(body, -3.85, 3.85, back_z + 0.14, 3.45, folds=18)
    # Side wing valance drapes
    _curtain_drape(body, -4.60, -3.70, -2.40, 3.55, folds=3)
    _curtain_drape(body, 3.70, 4.60, -2.40, 3.55, folds=3)

    # 4. Overhead Black Steel Lighting Truss, Spotlights & "BAND STAGE" Marquee
    truss_y = 3.18
    truss_z = -3.15
    # Vertical truss towers left & right
    for tx in (-3.78, 3.78):
        bevel_box(body, (tx - 0.24, 0.0, truss_z - 0.22), (tx + 0.24, 0.14, truss_z + 0.22), "truss-mid", bevel=0.012)
        for ox in (-0.11, 0.11):
            for oz in (-0.11, 0.11):
                strut(body, (tx + ox, 0.12, truss_z + oz), (tx + ox, truss_y + 0.22, truss_z + oz), 0.022, 0.022, "truss", sides=6)
        for ky in range(6):
            y0 = 0.25 + ky * 0.48
            strut(body, (tx - 0.11, y0, truss_z + 0.11), (tx + 0.11, y0 + 0.44, truss_z + 0.11), 0.012, 0.012, "truss-mid", sides=5)
            strut(body, (tx + 0.11, y0, truss_z - 0.11), (tx - 0.11, y0 + 0.44, truss_z - 0.11), 0.012, 0.012, "truss-mid", sides=5)

    # Horizontal overhead truss span
    for oy in (0.0, 0.22):
        for oz in (-0.11, 0.11):
            strut(body, (-3.85, truss_y + oy, truss_z + oz), (3.85, truss_y + oy, truss_z + oz), 0.022, 0.022, "truss", sides=6)
    for kx in range(15):
        x0 = -3.65 + kx * 0.48
        strut(body, (x0, truss_y, truss_z + 0.11), (x0 + 0.44, truss_y + 0.22, truss_z + 0.11), 0.012, 0.012, "truss-mid", sides=5)

    # 6 warm stage par-can spotlights clamped to the overhead truss
    for px, pyaw in ((-2.85, 14), (-1.90, 8), (-1.10, 4), (1.10, -4), (1.90, -8), (2.85, -14)):
        _par_can(body, px, truss_y, truss_z, yaw_deg=pyaw)

    # Warm festoon string lights draped across the front truss corners
    for a_pt, b_pt, sag in (
        ((-3.68, truss_y - 0.06, truss_z + 0.14), (-1.28, truss_y - 0.04, truss_z + 0.18), 0.24),
        ((1.28, truss_y - 0.04, truss_z + 0.18), (3.68, truss_y - 0.06, truss_z + 0.14), 0.24),
    ):
        pts = [
            (
                a_pt[0] + (b_pt[0] - a_pt[0]) * k / 8,
                a_pt[1] + (b_pt[1] - a_pt[1]) * k / 8 - sag * math.sin(math.pi * k / 8),
                a_pt[2] + (b_pt[2] - a_pt[2]) * k / 8,
            )
            for k in range(9)
        ]
        for idx, (p0, p1) in enumerate(zip(pts, pts[1:])):
            strut(body, p0, p1, 0.008, 0.008, "truss", sides=5)
            if idx in (1, 3, 5, 7):
                ellipsoid(
                    body,
                    (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]) - 0.04, 0.5 * (p0[2] + p1[2])),
                    (0.034, 0.042, 0.034),
                    "bulbs",
                    segs=8,
                    rings=4,
                )

    # Overhead Stage Marquee Plaque: "BAND STAGE"
    mz = truss_z + 0.16
    bevel_box(body, (-1.24, truss_y - 0.36, mz - 0.06), (1.24, truss_y + 0.16, mz + 0.06), "fascia", bevel=0.016)
    bevel_box(body, (-1.18, truss_y - 0.30, mz + 0.04), (1.18, truss_y + 0.10, mz + 0.08), "brass", bevel=0.006)
    bevel_box(body, (-1.12, truss_y - 0.25, mz + 0.06), (1.12, truss_y + 0.05, mz + 0.095), "fascia", bevel=0.006)
    room.sign("band-stage-hdr", "BAND STAGE", "gold", 0.23, (0.0, truss_y - 0.10, mz + 0.115), spacing=1.18)

    # 5. Backline Gear (strictly behind z = -2.98 so back-row bandmates stand unobstructed)
    _amp_stack(body, -2.85, -3.15, yaw_deg=14.0, tweed=False)
    _amp_stack(body, -1.25, -3.22, yaw_deg=6.0, tweed=True)
    _pa_speaker(body, -3.55, -2.55, yaw_deg=26.0)
    _pa_speaker(body, 3.55, -2.55, yaw_deg=-26.0)
    # Physical wooden instrument rack on stage right-back
    _instrument_rack(body, 2.30, -3.18)
    # Back-center low drum/soundcheck carpet mat accent
    bevel_box(body, (-0.75, 0.006, -3.45), (0.75, 0.022, -2.96), "truss-mid", bevel=0.004)
    bevel_box(body, (-0.68, 0.012, -3.38), (0.68, 0.026, -3.02), "curtain-shade", bevel=0.003)

    # 6. Closed-set dressing behind cam_main (FOH soundcheck desk & warm wall sconces for reverse.png)
    fz = room.front - 0.55
    bevel_box(body, (-1.55, 0.0, fz - 0.38), (1.55, 0.92, fz + 0.38), "truss", bevel=0.020)
    rot_box(body, (0.0, 0.98, fz - 0.05), (2.80, 0.14, 0.62), (14, 0, 0), "truss-mid", bevel=0.012)
    for dx in (-0.95, -0.35, 0.35, 0.95):
        bevel_box(body, (dx - 0.18, 1.02, fz - 0.22), (dx + 0.18, 1.08, fz + 0.08), "teal", bevel=0.004)
    for sx in (-3.2, 3.2):
        bevel_box(body, (sx - 0.12, 1.65, fz + 0.38), (sx + 0.12, 2.15, fz + 0.48), "truss-mid", bevel=0.010)
        ellipsoid(body, (sx, 1.90, fz + 0.34), (0.08, 0.14, 0.06), "bulbs", segs=8, rings=4)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    room = Room("band-stage", COLOURS)
    body = room.body()
    build_band_stage(room, body)
    body.finish("band-stage")
    _build_stage_spots(room)
    _build_phone_signpost(room)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
