"""The Photo Studio (`scene/photo-booth`): a warm exposed-brick & timber-beam Punland artist
loft studio at dusk, colliding with hilariously fake-glam cardboard luxury!
- Shell: weathered red/ochre exposed brick walls with mortar courses & accent bricks, tall
  industrial steel-mullioned arched loft windows looking out onto Punland's twinkling twilight
  skyline, heavy warm-oak king-post roof trusses, overhead steel lighting rig with glowing
  barn-door studio lamps, festoon fairy bulbs, scuffed plank timber floorboards with masking-tape
  actor marks (X), coiled rubber power cables, cluttered Hollywood-bulb dressing vanity table,
  rolling brass wardrobe rack packed with colorful stage jackets & scarves, stenciled wooden
  crates, and lush potted studio ficus/palms.
- Interactive hotspots (exact names & proxies preserved):
  - `hit_backdrop`: taped-up raw corrugated cardboard "PRIVATE JET" cutout propped up by
    visible timber A-frame struts, masking tape, and canvas sandbags.
  - `hit_ring-light` + `proxy_ring-light`: blinding cartwheel Hollywood-bulb ring light on a
    brass/steel tripod angled onto the shoot floor (shifted right of center so the jet sign &
    windows stay crisp and readable!).
  - `hit_filters`: tall stained-glass wooden gel screen + side table with steaming literal
    pour-over coffee filter, spare gel panes, and "FILTERS" sign.
  - `hit_camera` + `proxy_camera`: vintage mahogany pleated-bellows box camera on a brass-
    ferruled oak tripod with attached gooseneck flashbulb & draped velvet focusing cloth.
  - `hit_selfie-stick` + `proxy_selfie-stick`: literal gnarled tree branch seated in a rustic
    crate stand, sprouting twigs & leaves with a grinning-cat Polaroid taped to its tip.

    blender -b --factory-startup --python art/blender/photo-booth.py -- \\
        --out frontend/public/models/scenes/photo-booth.glb \\
        [--previews docs/screenshots/blender/photo-booth]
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
    extrude_xy,
    lathe,
    online_content,
    rot_box,
    strut,
)
from lib.scene import FRONT, UP, Room, box

COLOURS = {
    **ONLINE_COLOURS,
    # Warm weathered exposed-brick loft walls (Indie Dusk warmth matching feed.py)
    "loft-brick": "#8E5242",
    "brick-warm": "#A8664E",
    "brick-ochre": "#B87D52",
    "brick-deep": "#6C3C31",
    "mortar": "#663A2F",
    # Timber floorboards, trusses & stone sills
    "loft-floor": "#9E7048",
    "loft-floor-alt": "#8B603D",
    "plank-seam": "#593C27",
    "oak-beam": "#7D5231",
    "stone": "#A69D8C",
    "stone-shade": "#7E776A",
    # Industrial ironwork & twilight skyline through loft windows
    "iron": "#1F222A",
    "sky-dusk": "#2A3350",
    "sky-horizon": "#635C80",
    "city-far": "#494D6B",
    "city-mid": "#363B54",
    "win-amber": "#FFD278",
    # Fake-glam cardboard cutout set (bright crisp comedy contrast!)
    "cardboard": "#C89F6A",
    "cardboard-edge": "#966E3E",
    "tape": "#F0E7D0",
    "sandbag": "#9A8F7A",
    "jet-wall": "#F5EFE0",
    "jet-trim": "#CFC5B2",
    "jet-seat": "#D8CCB8",
    "jet-seat-shade": "#B9AC96",
    "jet-sky": "#8CC0CC",
    "jet-cloud": "#F5F2EB",
    "jet-navy": "#2E3A4E",
    # Studio props, wardrobe & lush potted greenery
    "mirror-glass": "#C6DFDC",
    "terracotta": "#B35E42",
    "pot-soil": "#423026",
    "foliage-dark": "#2B4A38",
    "foliage-mid": "#3D664B",
    "foliage-lit": "#568560",
    "jacket-mustard": "#D9A441",
    "jacket-teal": "#4A918A",
    "jacket-violet": "#7A699C",
    "jacket-coral": "#C95848",
    "jacket-navy": "#3B587A",
    "crate-wood": "#A17648",
    "crate-shade": "#7E5934",
    "poster-cream": "#E6DEC8",
    "poster-coral": "#C96A58",
    "poster-teal": "#538782",
    "rug-body": "#73423D",
    "rug-trim": "#C49562",
}


def _rounded_rect_xy(cx: float, cy: float, w: float, h: float, r: float, segs: int = 5) -> list[tuple[float, float]]:
    """CCW rounded rectangle polygon in (x, y) — great for airplane windows & mirrors."""
    hw, hh = w * 0.5, h * 0.5
    rc = min(r, hw * 0.95, hh * 0.95)
    corners = (
        (cx + hw - rc, cy - hh + rc, -90),
        (cx + hw - rc, cy + hh - rc, 0),
        (cx - hw + rc, cy + hh - rc, 90),
        (cx - hw + rc, cy - hh + rc, 180),
    )
    pts: list[tuple[float, float]] = []
    for ox, oy, a0 in corners:
        for i in range(segs + 1):
            a = math.radians(a0 + 90.0 * i / segs)
            pts.append((ox + rc * math.cos(a), oy + rc * math.sin(a)))
    return pts


def _brick_accents(body, x0: float, x1: float, y0: float, y1: float, z: float, *, normal_sign: float = 1.0, seed: int = 0) -> None:
    """Subtle mortar lines & warm/ochre staggered brick courses on a wall face."""
    # Thin horizontal mortar course lines for crisp architectural scale
    y = y0 + 0.24
    while y < y1 - 0.12:
        zm0, zm1 = (z, z + 0.012) if normal_sign > 0 else (z - 0.012, z)
        body.hull(box((x0 + 0.04, y, zm0), (x1 - 0.04, y + 0.018, zm1)), "mortar")
        y += 0.36
    # Scattered warm ochre / sienna / deep bricks in staggered running bond
    palette = ("brick-warm", "brick-ochre", "brick-deep")
    span = x1 - x0
    row = 0
    y = y0 + 0.10
    while y < y1 - 0.22:
        cols = max(1, int(span / 0.58))
        for c in range(cols):
            h = (row * 17 + c * 31 + seed * 13) % 11
            if h < 4:
                bx = x0 + 0.22 + c * 0.58 + (0.24 if row % 2 else 0.0)
                if bx + 0.17 < x1 - 0.04:
                    zb0, zb1 = (z, z + 0.022) if normal_sign > 0 else (z - 0.022, z)
                    bevel_box(body, (bx - 0.16, y, zb0), (bx + 0.16, y + 0.11, zb1), palette[h % len(palette)], bevel=0.005)
        y += 0.36
        row += 1


def _arched_loft_window(
    body,
    cx: float,
    z_face: float,
    z_sky: float,
    width: float,
    sill_y: float,
    spring_y: float,
    *,
    with_spire: bool = False,
) -> None:
    """Tall industrial steel-mullioned arched loft window looking onto Punland's twilight skyline."""
    hw = width * 0.5
    rad = hw
    peak_y = spring_y + rad
    recess_z = z_face - 0.26

    # 1. Twilight skyline bay inside the recessed window backing (zero void!)
    body.plate([(cx - hw - 0.12, sill_y - 0.1, z_sky + 0.05), (cx + hw + 0.12, sill_y - 0.1, z_sky + 0.05),
                (cx + hw + 0.12, peak_y + 0.18, z_sky + 0.05), (cx - hw - 0.12, peak_y + 0.18, z_sky + 0.05)], "sky-dusk", (0, 0, 1))
    body.plate([(cx - hw - 0.12, sill_y - 0.1, z_sky + 0.07), (cx + hw + 0.12, sill_y - 0.1, z_sky + 0.07),
                (cx + hw + 0.12, sill_y + 1.05, z_sky + 0.07), (cx - hw - 0.12, sill_y + 1.05, z_sky + 0.07)], "sky-horizon", (0, 0, 1))

    # Twinkling stars high in the dusk sky
    for sx_off, sy_off, sr in ((-0.42, 0.36, 0.024), (-0.12, 0.54, 0.020), (0.28, 0.42, 0.026), (0.46, 0.18, 0.018), (0.08, 0.16, 0.016)):
        sx, sy = cx + sx_off * width, spring_y + sy_off * rad
        if math.hypot(sx - cx, sy - spring_y) < rad - 0.05:
            ellipsoid(body, (sx, sy, z_sky + 0.14), (sr, sr, 0.010), "bulbs", segs=6, rings=3)

    # Silhouetted Punland rooftops & glowing distant amber window pinpoints
    towers = (
        (-0.48, -0.14, 0.85, "city-far", False),
        (-0.18, 0.16, 1.18, "city-mid", with_spire),
        (0.14, 0.48, 0.94, "city-far", False),
    )
    for t0, t1, th, tcol, spire in towers:
        bz = z_sky + (0.22 if tcol == "city-far" else 0.38)
        bx0, bx1 = cx + t0 * width, cx + t1 * width
        bevel_box(body, (bx0, sill_y - 0.05, bz - 0.08), (bx1, sill_y + th, bz + 0.08), tcol, bevel=0.008)
        if spire:
            mx = 0.5 * (bx0 + bx1)
            extrude_xy(body, [(mx - 0.13, sill_y + th), (mx + 0.13, sill_y + th), (mx, sill_y + th + 0.56)], bz - 0.06, bz + 0.06, tcol)
        # Tiny warm golden window dots
        rows = 4 if th > 1.0 else 3
        for r in range(rows):
            wy = sill_y + 0.18 + r * 0.22
            for c_idx in range(2):
                wx = bx0 + 0.08 + c_idx * ((bx1 - bx0) - 0.16)
                if (r + c_idx + (1 if with_spire else 0)) % 3 != 0:
                    body.hull(box((wx - 0.032, wy - 0.036, bz + 0.075), (wx + 0.032, wy + 0.036, bz + 0.092)), "win-amber")

    # 2. Deep brick reveal jambs & projecting stone sill
    bevel_box(body, (cx - hw - 0.08, sill_y, recess_z), (cx - hw + 0.01, spring_y, z_face + 0.02), "brick-deep", bevel=0.008)
    bevel_box(body, (cx + hw - 0.01, sill_y, recess_z), (cx + hw + 0.08, spring_y, z_face + 0.02), "brick-deep", bevel=0.008)
    bevel_box(body, (cx - hw - 0.14, sill_y - 0.09, recess_z), (cx + hw + 0.14, sill_y + 0.04, z_face + 0.14), "stone", bevel=0.012)
    bevel_box(body, (cx - hw - 0.10, sill_y - 0.16, z_face - 0.02), (cx + hw + 0.10, sill_y - 0.08, z_face + 0.08), "stone-shade", bevel=0.008)

    # 3. Curved brick arch voussoir surround (alternating brick-warm & brick-ochre wedges)
    segs = 12
    for k in range(segs):
        a0 = math.pi * k / segs
        a1 = math.pi * (k + 1) / segs
        am = 0.5 * (a0 + a1)
        r_in, r_out = rad - 0.02, rad + 0.16
        # Spandrel backing wedge filling the corner up to peak_y
        quad = [
            (cx + r_in * math.cos(a0), spring_y + r_in * math.sin(a0)),
            (cx + r_out * math.cos(a0), spring_y + r_out * math.sin(a0)),
            (cx + r_out * math.cos(a1), spring_y + r_out * math.sin(a1)),
            (cx + r_in * math.cos(a1), spring_y + r_in * math.sin(a1)),
        ]
        col = "stone" if k in (0, segs - 1, segs // 2 - 1, segs // 2) else ("brick-ochre" if k % 2 else "brick-warm")
        extrude_xy(body, quad, recess_z, z_face + 0.055, col)
        # Solid brick spandrel infill above arch curve to rectangular wall header
        p_out0 = (cx + rad * math.cos(a0), spring_y + rad * math.sin(a0))
        p_out1 = (cx + rad * math.cos(a1), spring_y + rad * math.sin(a1))
        if math.cos(a0) * math.cos(a1) >= -0.01:
            corner_x = cx + hw if am < math.pi * 0.5 else cx - hw
            extrude_xy(body, [p_out0, p_out1, (corner_x, peak_y + 0.04)], recess_z, z_face, "loft-brick")
        else:
            extrude_xy(body, [p_out0, p_out1, (cx + hw, peak_y + 0.04), (cx - hw, peak_y + 0.04)], recess_z, z_face, "loft-brick")

    # 4. Crisp matte-iron outer frame, steel mullions & arched fanlight crown ribs
    fz = z_face - 0.14
    strut(body, (cx - hw, sill_y + 0.02, fz), (cx - hw, spring_y, fz), 0.032, 0.032, "iron", sides=6)
    strut(body, (cx + hw, sill_y + 0.02, fz), (cx + hw, spring_y, fz), 0.032, 0.032, "iron", sides=6)
    bevel_box(body, (cx - hw, sill_y + 0.01, fz - 0.03), (cx + hw, sill_y + 0.06, fz + 0.03), "iron", bevel=0.005)
    for k in range(segs):
        a0 = math.pi * k / segs
        a1 = math.pi * (k + 1) / segs
        strut(body, (cx + rad * math.cos(a0), spring_y + rad * math.sin(a0), fz),
              (cx + rad * math.cos(a1), spring_y + rad * math.sin(a1), fz), 0.032, 0.032, "iron", sides=6)
    # Interior steel grid bars
    for frac in (-0.34, 0.34):
        mx = cx + frac * width
        arch_h = math.sqrt(max(0.0, rad * rad - (mx - cx) ** 2))
        strut(body, (mx, sill_y + 0.02, fz), (mx, spring_y + arch_h, fz), 0.020, 0.020, "iron", sides=5)
    strut(body, (cx, sill_y + 0.02, fz), (cx, peak_y, fz), 0.024, 0.024, "iron", sides=5)
    for my in (sill_y + 0.54, sill_y + 1.08, sill_y + 1.62, spring_y):
        if my <= spring_y + 0.02:
            bevel_box(body, (cx - hw, my - 0.018, fz - 0.018), (cx + hw, my + 0.018, fz + 0.018), "iron", bevel=0.003)
    # Fanlight radial spokes inside upper arch
    for deg in (35, 65, 115, 145):
        a = math.radians(deg)
        strut(body, (cx, spring_y, fz), (cx + rad * math.cos(a), spring_y + rad * math.sin(a), fz), 0.015, 0.015, "iron", sides=5)


def _potted_ficus(body, x: float, z: float, scale: float = 1.0) -> None:
    """Lush potted studio ficus/palm in a warm terracotta planter."""
    s = scale
    lathe(
        body,
        x,
        z,
        [(0.0, 0.16 * s), (0.04 * s, 0.17 * s), (0.36 * s, 0.24 * s), (0.40 * s, 0.265 * s), (0.44 * s, 0.255 * s)],
        "terracotta",
        sides=10,
    )
    lathe(body, x, z, [(0.39 * s, 0.215 * s), (0.42 * s, 0.22 * s)], "pot-soil", sides=10, smooth=False)
    # Multi-stem woody trunk + layered sculpted frond clusters
    strut(body, (x, 0.40 * s, z), (x - 0.04 * s, 1.02 * s, z + 0.03 * s), 0.034 * s, 0.018 * s, "wood", sides=6)
    strut(body, (x, 0.40 * s, z), (x + 0.06 * s, 0.92 * s, z - 0.04 * s), 0.028 * s, 0.015 * s, "wood-warm", sides=6)
    ellipsoid(body, (x, 1.05 * s, z), (0.36 * s, 0.24 * s, 0.30 * s), "foliage-dark", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - 0.22 * s, 1.18 * s, z + 0.06 * s), (0.24 * s, 0.18 * s, 0.22 * s), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x + 0.22 * s, 1.12 * s, z - 0.04 * s), (0.22 * s, 0.16 * s, 0.20 * s), "foliage-mid", segs=8, rings=4, smooth=False)
    ellipsoid(body, (x - 0.04 * s, 1.32 * s, z + 0.05 * s), (0.22 * s, 0.16 * s, 0.20 * s), "foliage-lit", segs=8, rings=4, smooth=False)
    # Graceful drooping accent palm blades
    for deg, col in ((20, "foliage-lit"), (110, "foliage-mid"), (210, "foliage-dark"), (310, "foliage-lit")):
        a = math.radians(deg)
        rot_box(
            body,
            (x + 0.26 * s * math.cos(a), 0.98 * s, z + 0.22 * s * math.sin(a)),
            (0.32 * s, 0.032 * s, 0.095 * s),
            (0, -deg, -24),
            col,
            bevel=0.006 * s,
        )


def _wooden_crate(body, x: float, y0: float, z: float, w: float, h: float, d: float, yaw: float = 0.0) -> None:
    """Slatted wooden studio shipping crate with corner battens."""
    hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
    rot_box(body, (x, y0 + hh, z), (w - 0.04, h - 0.04, d - 0.04), (0, yaw, 0), "crate-shade", bevel=0.006)
    for dy in (-hh + 0.06, 0.0, hh - 0.06):
        rot_box(body, (x, y0 + hh + dy, z), (w, 0.095, d), (0, yaw, 0), "crate-wood", bevel=0.006)
    # Corner vertical frame strips
    rad = math.radians(yaw)
    cs, sn = math.cos(rad), math.sin(rad)
    for sx in (-1, 1):
        for sz in (-1, 1):
            lx, lz = sx * (hw - 0.025), sz * (hd - 0.025)
            wx, wz = x + lx * cs + lz * sn, z - lx * sn + lz * cs
            rot_box(body, (wx, y0 + hh, wz), (0.055, h, 0.055), (0, yaw, 0), "wood-warm", bevel=0.005)


def _cable_coil(body, cx: float, cz: float, r: float = 0.20, turns: int = 3) -> None:
    """Coiled matte-black studio power cable lying flat on the floorboards."""
    segs = 12
    for t in range(turns):
        rt = r - t * 0.028
        yt = 0.015 + t * 0.014
        for k in range(segs):
            a0, a1 = 2 * math.pi * k / segs, 2 * math.pi * (k + 1) / segs
            strut(body, (cx + rt * math.cos(a0), yt, cz + rt * math.sin(a0)),
                  (cx + rt * math.cos(a1), yt, cz + rt * math.sin(a1)), 0.014, 0.014, "iron", sides=5)


def _barn_door_lamp(body, x: float, y: float, z: float, yaw_deg: float = 0.0) -> None:
    """Matte-black studio Fresnel lamp with hinged barn doors & glowing warm bulb."""
    strut(body, (x, y + 0.14, z), (x, y + 0.44, z), 0.020, 0.018, "iron", sides=6)
    rot_box(body, (x, y, z), (0.28, 0.24, 0.26), (16, yaw_deg, 0), "chrome-dark", bevel=0.014)
    # Glowing amber studio lens
    rad = math.radians(yaw_deg)
    lx, lz = x + math.sin(rad) * 0.14, z + math.cos(rad) * 0.14
    ellipsoid(body, (lx, y - 0.03, lz), (0.095, 0.088, 0.045), "bulbs", segs=10, rings=5)
    # 4 hinged barn-door flaps framing the glowing lens
    for ox, oy, sx, sy, ang in (
        (0.0, 0.15, 0.26, 0.10, (-36, yaw_deg, 0)),
        (0.0, -0.17, 0.26, 0.10, (48, yaw_deg, 0)),
        (-0.17, -0.01, 0.10, 0.22, (16, yaw_deg - 42, 0)),
        (0.17, -0.01, 0.10, 0.22, (16, yaw_deg + 42, 0)),
    ):
        fx = x + ox * math.cos(rad) + 0.16 * math.sin(rad)
        fz = z - ox * math.sin(rad) + 0.16 * math.cos(rad)
        rot_box(body, (fx, y + oy, fz), (sx, sy, 0.016), ang, "iron", bevel=0.003)


def _wall_poster(body, cx: float, cy: float, z: float, w: float, h: float, art_col: str, *, tilt: float = 0.0, normal_sign: float = 1.0) -> None:
    """Framed vintage indie gig poster / band print mounted flush on brick wall."""
    z_frame = z + normal_sign * 0.025
    z_mat = z + normal_sign * 0.038
    z_art = z + normal_sign * 0.048
    rot_box(body, (cx, cy, z_frame), (w, h, 0.036), (0, 0, tilt), "wood-dark", bevel=0.006)
    rot_box(body, (cx, cy, z_mat), (w - 0.06, h - 0.06, 0.022), (0, 0, tilt), "poster-cream", bevel=0.003)
    rot_box(body, (cx, cy + h * 0.08, z_art), (w - 0.13, h * 0.56, 0.016), (0, 0, tilt), art_col, bevel=0.002)
    rot_box(body, (cx, cy - h * 0.28, z_art), (w - 0.20, 0.032, 0.016), (0, 0, tilt), "wood-dark", bevel=0.002)


def _vanity_and_wardrobe(room: Room, body, brick_z: float, wall: float) -> None:
    """Far-left cozy backstage dressing corner: cluttered Hollywood-bulb vanity + rolling brass wardrobe rack."""
    # 1. Hollywood-bulb dressing vanity table tucked far left (x = -4.38, facing camera)
    vx, vz = -4.38, brick_z + 0.62
    for lx in (vx - 0.44, vx + 0.44):
        for lz in (vz - 0.22, vz + 0.22):
            strut(body, (lx, 0.0, lz), (lx, 0.74, lz), 0.028, 0.034, "wood-dark", sides=6)
    bevel_box(body, (vx - 0.52, 0.62, vz - 0.28), (vx + 0.52, 0.76, vz + 0.28), "wood", bevel=0.012)
    bevel_box(body, (vx - 0.55, 0.75, vz - 0.30), (vx + 0.55, 0.80, vz + 0.30), "wood-warm", bevel=0.010)
    # Two brass-knob drawers
    for dx in (-0.24, 0.24):
        bevel_box(body, (vx + dx - 0.20, 0.64, vz + 0.27), (vx + dx + 0.20, 0.73, vz + 0.30), "oak-beam", bevel=0.006)
        ellipsoid(body, (vx + dx, 0.685, vz + 0.315), (0.022, 0.022, 0.016), "brass", segs=8, rings=4)
    # Hollywood mirror frame + glowing perimeter bulbs
    bevel_box(body, (vx - 0.46, 0.80, vz - 0.16), (vx + 0.46, 2.04, vz - 0.04), "wood-warm", bevel=0.014)
    bevel_box(body, (vx - 0.38, 0.88, vz - 0.06), (vx + 0.38, 1.96, vz + 0.00), "mirror-glass", bevel=0.006)
    for by in (0.96, 1.24, 1.52, 1.80, 1.98):
        for bx_off in (-0.40, 0.40):
            ellipsoid(body, (vx + bx_off, by, vz + 0.015), (0.030, 0.030, 0.024), "bulbs", segs=8, rings=4)
    for bx_top in (-0.20, 0.0, 0.20):
        ellipsoid(body, (vx + bx_top, 1.98, vz + 0.015), (0.030, 0.030, 0.024), "bulbs", segs=8, rings=4)
    # Cluttered tabletop bottles, hairspray, powder jar, brush & ceramic mug
    lathe(body, vx - 0.32, vz + 0.12, [(0.80, 0.036), (0.94, 0.036), (0.98, 0.020), (1.01, 0.020)], "jacket-teal", sides=10)
    lathe(body, vx - 0.20, vz + 0.15, [(0.80, 0.030), (0.90, 0.032), (0.92, 0.018)], "jacket-coral", sides=10)
    lathe(body, vx - 0.06, vz + 0.14, [(0.80, 0.042), (0.85, 0.042)], "cream", sides=10, smooth=False)
    rot_box(body, (vx + 0.14, 0.82, vz + 0.12), (0.18, 0.026, 0.055), (0, 26, 0), "wood-dark", bevel=0.005)
    lathe(body, vx + 0.30, vz + 0.14, [(0.80, 0.034), (0.89, 0.036)], "jacket-mustard", sides=10)
    strut(body, (vx + 0.30, 0.88, vz + 0.14), (vx + 0.34, 1.00, vz + 0.16), 0.008, 0.006, "wood-warm", sides=5)
    # Velvet-topped round dressing stool tucked neatly in front of vanity
    lathe(body, vx + 0.12, vz + 0.56, [(0.0, 0.04), (0.04, 0.04)], "brass", sides=6)
    for deg in (40, 130, 220, 310):
        a = math.radians(deg)
        strut(body, (vx + 0.12 + 0.18 * math.cos(a), 0.0, vz + 0.56 + 0.18 * math.sin(a)),
              (vx + 0.12 + 0.12 * math.cos(a), 0.44, vz + 0.56 + 0.12 * math.sin(a)), 0.018, 0.016, "wood-dark", sides=6)
    lathe(body, vx + 0.12, vz + 0.56, [(0.42, 0.19), (0.49, 0.195), (0.51, 0.17)], "velvet", sides=12)

    # 2. Rolling brass wardrobe rack packed with colorful stage jackets & draped scarf (x = -3.42)
    wx, wz = -3.42, brick_z + 0.50
    for sx in (-0.44, 0.44):
        strut(body, (wx + sx, 0.06, wz - 0.18), (wx + sx, 0.06, wz + 0.18), 0.022, 0.022, "brass", sides=8)
        for sz_w in (-0.18, 0.18):
            ellipsoid(body, (wx + sx, 0.036, wz + sz_w), (0.036, 0.036, 0.022), "iron", segs=8, rings=4)
        strut(body, (wx + sx, 0.06, wz), (wx + sx, 1.66, wz), 0.022, 0.020, "brass", sides=8)
    strut(body, (wx - 0.46, 1.64, wz), (wx + 0.46, 1.64, wz), 0.022, 0.022, "brass", sides=8)
    # Lower wooden shelf & prop shoebox
    bevel_box(body, (wx - 0.42, 0.14, wz - 0.16), (wx + 0.42, 0.19, wz + 0.16), "wood-warm", bevel=0.008)
    bevel_box(body, (wx - 0.34, 0.19, wz - 0.12), (wx + 0.04, 0.38, wz + 0.12), "cardboard", bevel=0.008)
    # Stage jackets & flowing scarf on wire hangers
    garments = (
        (-0.30, 0.88, 1.56, 0.125, "jacket-teal", -4),
        (-0.15, 0.94, 1.56, 0.130, "jacket-mustard", 3),
        (0.00, 0.82, 1.56, 0.130, "jacket-violet", -2),
        (0.15, 0.92, 1.56, 0.125, "jacket-coral", 5),
        (0.30, 0.86, 1.56, 0.125, "jacket-navy", -3),
    )
    for gx, gy0, gy1, gw, gcol, tilt in garments:
        strut(body, (wx + gx, gy1, wz), (wx + gx, 1.64, wz), 0.008, 0.008, "chrome-light", sides=5)
        rot_box(body, (wx + gx, 0.5 * (gy0 + gy1), wz), (gw, gy1 - gy0, 0.16), (0, tilt, tilt * 0.4), gcol, bevel=0.014)
    # Draped golden scarf hanging loosely over the left side rail
    rot_box(body, (wx - 0.44, 1.38, wz + 0.06), (0.08, 0.56, 0.06), (8, 0, 6), "jacket-mustard", bevel=0.010)


def build_loft_shell(room: Room, body) -> tuple[float, float]:
    """Closed warm exposed-brick Punland attic studio with tall arched dusk windows, oak trusses,
    overhead lighting rig, plank floorboards, vanity corner, wardrobe rack & dressed reverse wall."""
    lens = room.lens
    wall = lens.depth_at(485)
    brick_z = wall - 1.35
    sky_z = brick_z - 1.30
    left, right = room.sides(wall)
    left -= 1.6
    right += 1.6
    top_y = lens.at(640, -10, wall).y
    ceil_y = top_y + 1.45

    # 1. Scuffed warm-plank timber floorboards at y = 0 + front apron behind cam_main
    room.floor([(-13, brick_z - 0.1), (13, brick_z - 0.1), (13, FRONT), (-13, FRONT)], "loft-floor")
    body.plate([(-13, 0, FRONT), (13, 0, FRONT), (13, 0, room.front + 0.1), (-13, 0, room.front + 0.1)], "loft-floor", UP)
    # Alternating timber plank bands & recessed seams running full length of studio (front & reverse!)
    for ix in range(-12, 13):
        px = ix * 0.52
        if ix % 2 == 0:
            body.plate([(px, 0.001, brick_z), (px + 0.50, 0.001, brick_z),
                        (px + 0.50, 0.001, room.front), (px, 0.001, room.front)], "loft-floor-alt", UP)
        body.plate([(px - 0.010, 0.002, brick_z), (px + 0.010, 0.002, brick_z),
                    (px + 0.010, 0.002, room.front), (px - 0.010, 0.002, room.front)], "plank-seam", UP)
    for pz in (brick_z + 1.15, wall - 0.25, -2.05, -0.88, -0.18, 2.2, 5.2, 7.6):
        body.plate([(left, 0.002, pz - 0.009), (right, 0.002, pz - 0.009),
                    (right, 0.002, pz + 0.009), (left, 0.002, pz + 0.009)], "plank-seam", UP)

    # Cozy vintage studio runner tucked neatly under the far-left vanity corner (center floor stays bare!)
    body.plate([(-4.85, 0.003, brick_z + 0.18), (-2.60, 0.003, brick_z + 0.18),
                (-2.60, 0.003, wall + 0.22), (-4.85, 0.003, wall + 0.22)], "rug-trim", UP)
    body.plate([(-4.72, 0.004, brick_z + 0.30), (-2.73, 0.004, brick_z + 0.30),
                (-2.73, 0.004, wall + 0.10), (-4.72, 0.004, wall + 0.10)], "rug-body", UP)

    # Masking-tape actor X-marks on the bare floorboards for the band photo shoot!
    for mx, mz, col in ((-0.95, -0.42, "tape"), (0.05, -0.32, "red"), (1.05, -0.42, "tape")):
        rot_box(body, (mx, 0.006, mz), (0.26, 0.006, 0.038), (0, 45, 0), col)
        rot_box(body, (mx, 0.006, mz), (0.26, 0.006, 0.038), (0, -45, 0), col)

    # 2. Closed outer shell (watertight behind arched window bays — zero void from ANY angle!)
    room.shell(body, left, right, sky_z, ceil_y, "loft-brick", floor="loft-floor", ceiling=None)
    # Single-sided downward-facing warm timber plank ceiling
    body.plate([(left - 0.2, ceil_y, sky_z - 0.2), (right + 0.2, ceil_y, sky_z - 0.2),
                (right + 0.2, ceil_y, room.front + 0.2), (left - 0.2, ceil_y, room.front + 0.2)], "oak-beam", (0, -1, 0))
    # Rear twilight skybox wall behind the window openings
    body.hull(box((left, 0.0, sky_z - 0.25), (right, ceil_y, sky_z)), "sky-dusk")

    # 3. Exposed-brick rear studio wall pierced by two tall arched industrial loft windows!
    wx_l, wx_r = -2.85, 2.85
    win_w, sill_y, spring_y = 1.56, 0.92, 2.74
    peak_y = spring_y + win_w * 0.5
    wall_d = 0.28

    # Solid brick segments framing the two window openings
    # Bottom dado strip below sills
    body.hull(box((left, 0.0, brick_z - wall_d), (right, sill_y, brick_z)), "loft-brick")
    # Far-left brick pier
    body.hull(box((left, sill_y, brick_z - wall_d), (wx_l - win_w * 0.5, peak_y + 0.04, brick_z)), "loft-brick")
    # Broad warm center brick stage wall behind the cardboard jet cutout
    body.hull(box((wx_l + win_w * 0.5, sill_y, brick_z - wall_d), (wx_r - win_w * 0.5, peak_y + 0.04, brick_z)), "loft-brick")
    # Far-right brick pier
    body.hull(box((wx_r + win_w * 0.5, sill_y, brick_z - wall_d), (right, peak_y + 0.04, brick_z)), "loft-brick")
    # Solid upper brick header above both arched window peaks
    body.hull(box((left, peak_y + 0.04, brick_z - wall_d), (right, ceil_y, brick_z)), "loft-brick")

    # Timber skirting baseboard along rear brick wall
    bevel_box(body, (left, 0.0, brick_z - 0.02), (right, 0.22, brick_z + 0.06), "wood-dark", bevel=0.010)
    bevel_box(body, (left, 0.20, brick_z - 0.01), (right, 0.25, brick_z + 0.08), "wood-warm", bevel=0.008)

    # Brick mortar courses & staggered warm ochre/sienna accents on all visible rear piers
    _brick_accents(body, left + 0.5, wx_l - win_w * 0.5 - 0.06, 0.26, ceil_y - 0.3, brick_z, seed=1)
    _brick_accents(body, wx_l + win_w * 0.5 + 0.06, wx_r - win_w * 0.5 - 0.06, 0.26, ceil_y - 0.3, brick_z, seed=2)
    _brick_accents(body, wx_r + win_w * 0.5 + 0.06, right - 0.5, 0.26, ceil_y - 0.3, brick_z, seed=3)

    # Tall industrial brick pilasters framing the center stage & outer corners
    for px in (-4.85, -1.94, 1.94, 4.85):
        bevel_box(body, (px - 0.14, 0.0, brick_z - 0.02), (px + 0.14, ceil_y, brick_z + 0.12), "brick-deep", bevel=0.010)
        bevel_box(body, (px - 0.17, 0.0, brick_z - 0.02), (px + 0.17, 0.30, brick_z + 0.15), "stone-shade", bevel=0.010)

    # Left & right tall steel-mullioned arched loft windows looking onto Punland's dusk skyline!
    _arched_loft_window(body, wx_l, brick_z, sky_z, win_w, sill_y, spring_y, with_spire=True)
    _arched_loft_window(body, wx_r, brick_z, sky_z, win_w, sill_y, spring_y, with_spire=False)

    # Subtle framed backstage tour photos & vintage gig posters tucked cleanly under the lighting rig!
    _wall_poster(body, -1.26, 2.86, brick_z, 0.48, 0.58, "poster-teal", tilt=-2.5)
    _wall_poster(body, -0.58, 2.90, brick_z, 0.42, 0.50, "poster-coral", tilt=1.8)
    _wall_poster(body, 0.46, 2.88, brick_z, 0.44, 0.52, "jacket-mustard", tilt=-1.5)
    _wall_poster(body, 1.16, 2.84, brick_z, 0.46, 0.56, "poster-teal", tilt=2.2)

    # 4. Heavy warm-oak roof trusses, rafters & steel overhead lighting rig!
    tie_y = 3.74
    # Main cross-beam truss across the rear wall & two mid-room trusses (kept clear of cam_main's top center!)
    bevel_box(body, (left, tie_y - 0.11, brick_z + 0.02), (right, tie_y + 0.11, brick_z + 0.24), "oak-beam", bevel=0.014)
    for tz in (brick_z + 0.14, wall + 2.40, wall + 5.60):
        bevel_box(body, (left, tie_y - 0.09, tz - 0.10), (right, tie_y + 0.09, tz + 0.10), "oak-beam", bevel=0.012)
        # King-post vertical & angled diagonal struts above tie beam
        strut(body, (0.0, tie_y + 0.08, tz), (0.0, ceil_y, tz), 0.085, 0.085, "wood-warm", sides=6)
        for sx in (-1.0, 1.0):
            strut(body, (sx * 1.45, tie_y + 0.08, tz), (0.0, ceil_y - 0.08, tz), 0.068, 0.068, "oak-beam", sides=6)
            strut(body, (sx * 3.10, tie_y + 0.08, tz), (sx * 1.45, ceil_y - 0.08, tz), 0.068, 0.068, "oak-beam", sides=6)
        # Iron tie-plate bolted at center truss joint
        bevel_box(body, (-0.14, tie_y - 0.12, tz - 0.12), (0.14, tie_y + 0.12, tz + 0.12), "iron", bevel=0.008)
    # Front-to-back longitudinal roof rafters
    for rx in (-4.4, -2.2, 0.0, 2.2, 4.4):
        strut(body, (rx, tie_y + 0.12, brick_z), (rx, tie_y + 0.12, room.front - 0.15), 0.072, 0.072, "wood", sides=6)

    # Overhead matte-black steel lighting grid pipe + 3 glowing barn-door studio lamps
    rig_y, rig_z = 3.44, wall - 0.56
    strut(body, (-3.6, rig_y, rig_z), (3.6, rig_y, rig_z), 0.026, 0.026, "iron", sides=8)
    for hx in (-3.2, -1.0, 1.0, 3.2):
        strut(body, (hx, rig_y, rig_z), (hx, tie_y - 0.02, rig_z), 0.018, 0.018, "chrome-light", sides=6)
    _barn_door_lamp(body, -1.94, rig_y - 0.42, rig_z, yaw_deg=18)
    _barn_door_lamp(body, 0.02, rig_y - 0.42, rig_z, yaw_deg=0)
    _barn_door_lamp(body, 1.98, rig_y - 0.42, rig_z, yaw_deg=-18)

    # Warm festoon string lights draped gracefully below the rear truss beam!
    pts = [(-4.6 + 9.2 * k / 16, 3.56 - 0.30 * math.sin(math.pi * k / 16), brick_z + 0.38) for k in range(17)]
    for idx, (a, b) in enumerate(zip(pts, pts[1:])):
        strut(body, a, b, 0.009, 0.009, "iron", sides=5)
        if idx in (1, 3, 5, 7, 9, 11, 13, 15):
            mx, my = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]) - 0.048
            ellipsoid(body, (mx, my, brick_z + 0.38), (0.036, 0.042, 0.036), "bulbs", segs=8, rings=4)

    # 5. Side walls & reverse wall behind cam_main (strictly >= room.front - 0.55)
    rev_z = room.front - 0.04
    for side_x, sign_in in ((left + 0.02, 1.0), (right - 0.02, -1.0)):
        bx0, bx1 = (side_x, side_x + 0.08) if sign_in > 0 else (side_x - 0.08, side_x)
        body.hull(box((bx0, 0.0, brick_z), (bx1, 0.24, room.front)), "wood-dark")
        for pz in (-1.6, 1.8, 5.2):
            px0, px1 = (side_x, side_x + 0.14) if sign_in > 0 else (side_x - 0.14, side_x)
            bevel_box(body, (px0, 0.0, pz - 0.16), (px1, ceil_y, pz + 0.16), "brick-deep", bevel=0.010)
            wx0, wx1 = (side_x, side_x + 0.08) if sign_in > 0 else (side_x - 0.08, side_x)
            bevel_box(body, (wx0, 1.45, pz + 1.05), (wx1, 2.35, pz + 1.85), "wood-dark", bevel=0.010)
            bevel_box(body, (wx0, 1.52, pz + 1.12), (wx1, 2.28, pz + 1.78), "poster-cream", bevel=0.006)
            bevel_box(body, (wx0, 1.68, pz + 1.22), (wx1, 2.18, pz + 1.68), "poster-teal" if pz < 2.0 else "poster-coral", bevel=0.004)

    # Reverse wall behind cam_main: rich brick studio wall, loft exit door, shelves & gig posters
    bevel_box(body, (left, 0.0, rev_z - 0.06), (right, 0.24, rev_z), "wood-dark", bevel=0.010)
    bevel_box(body, (left, 0.22, rev_z - 0.08), (right, 0.27, rev_z), "wood-warm", bevel=0.008)
    _brick_accents(body, left + 0.5, right - 0.5, 0.28, ceil_y - 0.4, rev_z, normal_sign=-1.0, seed=7)
    # Center heavy timber loft studio door + brass handle + warm overhead wall sconce
    bevel_box(body, (-0.72, 0.0, rev_z - 0.12), (0.72, 2.24, rev_z), "wood-dark", bevel=0.012)
    bevel_box(body, (-0.60, 0.06, rev_z - 0.14), (0.60, 2.14, rev_z - 0.04), "oak-beam", bevel=0.010)
    bevel_box(body, (-0.42, 1.32, rev_z - 0.16), (0.42, 1.96, rev_z - 0.10), "sky-dusk", bevel=0.008)
    ellipsoid(body, (0.44, 1.02, rev_z - 0.18), (0.042, 0.042, 0.036), "brass", segs=8, rings=4)
    # Glowing dim red studio sign over the loft door
    bevel_box(body, (-0.34, 2.42, rev_z - 0.14), (0.34, 2.66, rev_z - 0.02), "iron", bevel=0.008)
    bevel_box(body, (-0.28, 2.47, rev_z - 0.16), (0.28, 2.61, rev_z - 0.10), "red", bevel=0.004)
    # Flanking framed posters & warm brick storage shelves behind cam_main
    _wall_poster(body, -2.55, 1.88, rev_z, 0.78, 1.02, "poster-coral", tilt=-1.5, normal_sign=-1.0)
    _wall_poster(body, -3.72, 1.72, rev_z, 0.64, 0.84, "poster-teal", tilt=2.0, normal_sign=-1.0)
    _wall_poster(body, 2.55, 1.88, rev_z, 0.78, 1.02, "jacket-mustard", tilt=1.8, normal_sign=-1.0)
    # Timber storage shelving rack on right rear wall (kept <= 0.42m from rev_z -> >= room.front - 0.46)
    shx = 3.95
    for sx in (-0.65, 0.65):
        strut(body, (shx + sx, 0.0, rev_z - 0.34), (shx + sx, 2.15, rev_z - 0.34), 0.032, 0.032, "wood-dark", sides=6)
        strut(body, (shx + sx, 0.0, rev_z - 0.06), (shx + sx, 2.15, rev_z - 0.06), 0.032, 0.032, "wood-dark", sides=6)
    for sy in (0.62, 1.24, 1.86):
        bevel_box(body, (shx - 0.68, sy, rev_z - 0.36), (shx + 0.68, sy + 0.05, rev_z - 0.04), "wood-warm", bevel=0.006)
    _wooden_crate(body, shx - 0.28, 0.67, rev_z - 0.20, 0.46, 0.34, 0.28)
    bevel_box(body, (shx + 0.12, 1.29, rev_z - 0.30), (shx + 0.50, 1.62, rev_z - 0.08), "cardboard", bevel=0.008)
    # Wall sconces flanking the door
    for scx in (-1.35, 1.35):
        strut(body, (scx, 2.02, rev_z), (scx, 2.02, rev_z - 0.20), 0.020, 0.018, "iron", sides=6)
        ellipsoid(body, (scx, 2.10, rev_z - 0.20), (0.075, 0.085, 0.075), "bulbs", segs=8, rings=4)

    # 6. Cozy backstage dressing corner, crates, coiled power cables & potted studio greenery
    _vanity_and_wardrobe(room, body, brick_z, wall)
    _potted_ficus(body, -5.08, wall - 0.18, scale=1.08)
    _potted_ficus(body, 4.18, brick_z + 0.85, scale=1.18)
    _wooden_crate(body, 4.42, 0.0, wall + 0.08, 0.58, 0.46, 0.48, yaw=-12)
    _wooden_crate(body, 4.48, 0.46, wall + 0.12, 0.44, 0.34, 0.38, yaw=8)
    # Rolled seamless backdrop paper tube leaning in corner behind crates
    strut(body, (4.86, 0.0, brick_z + 0.60), (4.68, 2.18, brick_z + 0.45), 0.068, 0.068, "poster-cream", sides=10)
    strut(body, (4.72, 0.0, brick_z + 0.72), (4.54, 1.92, brick_z + 0.58), 0.056, 0.056, "jacket-teal", sides=10)
    # Coiled matte-black rubber power cables along rear edge (keeping center floor open!)
    _cable_coil(body, 1.62, wall - 0.34, r=0.20, turns=3)
    _cable_coil(body, -1.68, brick_z + 0.58, r=0.18, turns=2)
    strut(body, (-1.92, 0.02, brick_z + 0.18), (-1.92, tie_y - 0.10, brick_z + 0.18), 0.012, 0.012, "iron", sides=5)

    return wall, brick_z


def build_fake_backdrop(room: Room, wall: float) -> None:
    """`hit_backdrop`: hilariously taped-up raw corrugated cardboard 'PRIVATE JET' cutout propped
    up by visible angled timber A-frame struts, masking tape, and heavy canvas sandbags!"""
    bd = room.body()
    bz = wall - 0.72
    x0, x1 = -1.64, 1.12
    cx = 0.5 * (x0 + x1)

    # Raw kraft corrugated cardboard cutout backing + darker fluted edge strips on left/right!
    bevel_box(bd, (x0, 0.04, bz - 0.05), (x1, 2.46, bz + 0.03), "cardboard", bevel=0.008)
    for fx in (x0 - 0.01, x1 + 0.01):
        for fy in range(12):
            yy = 0.14 + fy * 0.19
            bd.hull(box((fx - 0.012, yy, bz - 0.048), (fx + 0.012, yy + 0.06, bz + 0.028)), "cardboard-edge")
    # Center vertical cardboard fold crease (hilariously gives away it was unfolded from a box!)
    bd.hull(box((cx - 0.014, 0.05, bz + 0.028), (cx + 0.014, 2.44, bz + 0.042)), "cardboard-edge")

    # Visible angled timber A-frame struts sticking out left, right & rear + heavy floor foot rails
    for sx, side_sign in ((x0 + 0.08, -1.0), (x1 - 0.08, 1.0)):
        # Ground runner foot beam extending slightly forward & backward
        strut(bd, (sx + side_sign * 0.18, 0.03, bz - 0.58), (sx + side_sign * 0.18, 0.03, bz + 0.24), 0.034, 0.034, "wood-warm", sides=6)
        # Rear raked strut
        strut(bd, (sx + side_sign * 0.18, 0.04, bz - 0.56), (sx, 2.12, bz - 0.04), 0.038, 0.032, "wood", sides=6)
        # Splayed side kick-brace unmistakably visible from the front camera!
        strut(bd, (sx + side_sign * 0.34, 0.02, bz + 0.04), (sx, 1.48, bz + 0.02), 0.032, 0.028, "wood-warm", sides=6)
        # Heavy lumpy canvas sandbag draped across the foot rail
        ellipsoid(bd, (sx + side_sign * 0.24, 0.13, bz + 0.10), (0.21, 0.12, 0.16), "sandbag", segs=9, rings=5, smooth=False)
        ellipsoid(bd, (sx + side_sign * 0.24, 0.22, bz + 0.10), (0.09, 0.04, 0.09), "wood-dark", segs=6, rings=3)

    # Painted bright cream-ivory fake "PRIVATE JET" interior fuselage panel taped onto cardboard
    bevel_box(bd, (x0 + 0.16, 0.14, bz + 0.02), (x1 - 0.16, 2.28, bz + 0.056), "jet-wall", bevel=0.006)
    # Subtle horizontal painted cabin accent stripe
    bevel_box(bd, (x0 + 0.16, 0.90, bz + 0.052), (x1 - 0.16, 0.98, bz + 0.068), "jet-navy", bevel=0.003)
    bevel_box(bd, (x0 + 0.16, 0.98, bz + 0.052), (x1 - 0.16, 1.02, bz + 0.068), "gold", bevel=0.002)

    # Two rounded stadium-shaped airplane windows showing painted blue sky, clouds & mini skyline!
    for wx in (cx - 0.56, cx + 0.54):
        extrude_xy(bd, _rounded_rect_xy(wx, 1.46, 0.64, 0.78, 0.22, segs=5), bz + 0.045, bz + 0.072, "jet-trim")
        extrude_xy(bd, _rounded_rect_xy(wx, 1.46, 0.52, 0.66, 0.17, segs=5), bz + 0.062, bz + 0.084, "jet-sky")
        # Painted fluffy clouds + Punland miniature skyline inside the fake plane windows
        ellipsoid(bd, (wx - 0.10, 1.62, bz + 0.086), (0.12, 0.055, 0.014), "jet-cloud", segs=8, rings=4, smooth=False)
        ellipsoid(bd, (wx + 0.09, 1.56, bz + 0.086), (0.10, 0.045, 0.014), "jet-cloud", segs=8, rings=4, smooth=False)
        bevel_box(bd, (wx - 0.18, 1.15, bz + 0.078), (wx - 0.02, 1.44, bz + 0.092), "city-far", bevel=0.003)
        bevel_box(bd, (wx + 0.01, 1.15, bz + 0.078), (wx + 0.17, 1.36, bz + 0.092), "city-mid", bevel=0.003)

    # Painted cream faux-leather "first class" luxury plane seats along bottom half + armrests
    for ax in (x0 + 0.50, x1 - 0.50):
        extrude_xy(bd, _rounded_rect_xy(ax, 0.62, 0.54, 0.88, 0.12, segs=4), bz + 0.050, bz + 0.082, "jet-seat")
        extrude_xy(bd, _rounded_rect_xy(ax, 0.94, 0.36, 0.22, 0.06, segs=4), bz + 0.062, bz + 0.090, "jet-seat-shade")
        bevel_box(bd, (ax - 0.29, 0.20, bz + 0.056), (ax - 0.21, 0.64, bz + 0.092), "jet-seat-shade", bevel=0.006)
        bevel_box(bd, (ax + 0.21, 0.20, bz + 0.056), (ax + 0.29, 0.64, bz + 0.092), "jet-seat-shade", bevel=0.006)

    # Crooked bright-cream masking tape strips slapped across cardboard corners, top edge & seam!
    tape_strips = (
        (x0 + 0.08, 2.22, 24),
        (x0 + 0.04, 1.18, -10),
        (x1 - 0.08, 2.18, -22),
        (x1 - 0.04, 1.10, 11),
        (cx - 0.72, 2.40, -5),
        (cx + 0.70, 2.39, 6),
        (cx, 1.98, 2),
    )
    for tx, ty, ang in tape_strips:
        rot_box(bd, (tx, ty, bz + 0.066), (0.28, 0.075, 0.016), (0, 0, ang), "tape", bevel=0.002)

    # Crisp dark-navy "PRIVATE JET" header plaque painted across the top of the cutout
    bevel_box(bd, (cx - 0.76, 2.08, bz + 0.054), (cx + 0.76, 2.36, bz + 0.074), "jet-navy", bevel=0.006)
    lbl = room.sign("backdrop-lbl", "PRIVATE JET", "cream", 0.16, (cx, 2.22, bz + 0.088), spacing=1.20)
    room.hotspot("backdrop", bd.finish("backdrop"), lbl, strict=False)


def build_studio_props(room: Room, wall: float) -> None:
    """`hit_ring-light`, `hit_filters`, `hit_camera`, `hit_selfie-stick` — exact names & proxies preserved!"""
    # 1. `hit_ring-light`: blinding cartwheel Hollywood-bulb ring light shifted right of center
    # so the PRIVATE JET sign & painted airplane windows read crystal clear!
    rl = room.body()
    cx, cy, cz = 1.24, 1.64, wall + 0.02
    for deg in (90, 210, 330):
        a = math.radians(deg)
        strut(rl, (cx, 0.30, cz), (cx + 0.34 * math.cos(a), 0.0, cz + 0.34 * math.sin(a)), 0.019, 0.015, "iron", sides=8)
        ellipsoid(rl, (cx + 0.34 * math.cos(a), 0.02, cz + 0.34 * math.sin(a)), (0.028, 0.022, 0.028), "chrome-dark", segs=6, rings=3)
    # Brass telescoping mast + black tightening collar
    strut(rl, (cx, 0.10, cz), (cx, cy - 0.46, cz), 0.026, 0.022, "brass", sides=10)
    lathe(rl, cx, cz, [(0.68, 0.042), (0.76, 0.042)], "iron", sides=8, smooth=False)
    # Giant cartwheel outer halo ring angled slightly inward (-14° yaw) toward shoot center
    rad = 0.44
    yaw = math.radians(-14)
    c_y, s_y = math.cos(yaw), math.sin(yaw)

    def rpt(dx: float, dy: float, dz: float) -> tuple[float, float, float]:
        return (cx + dx * c_y + dz * s_y, cy + dy, cz - dx * s_y + dz * c_y)

    for k in range(20):
        a0, a1 = 2 * math.pi * k / 20, 2 * math.pi * (k + 1) / 20
        strut(rl, rpt(rad * math.cos(a0), rad * math.sin(a0), 0.0),
              rpt(rad * math.cos(a1), rad * math.sin(a1), 0.0), 0.040, 0.040, "chrome-dark", sides=8)
    for k in range(16):
        am = 2 * math.pi * k / 16
        ellipsoid(rl, rpt(rad * math.cos(am), rad * math.sin(am), 0.046), (0.040, 0.040, 0.036), "bulbs", segs=8, rings=4)
    # Power wire looping neatly from bottom of ring toward the floor coil
    strut(rl, (cx + 0.02, cy - rad, cz - 0.02), (cx + 0.12, 0.56, cz - 0.04), 0.010, 0.010, "iron", sides=5)
    strut(rl, (cx + 0.12, 0.56, cz - 0.04), (cx + 0.28, 0.02, wall - 0.24), 0.010, 0.010, "iron", sides=5)

    rl_proxy = room.body()
    rl_proxy.hull(box((cx - 0.50, 0.0, cz - 0.24), (cx + 0.50, cy + 0.50, cz + 0.24)), "chrome-dark")
    room.hotspot("ring-light", rl.finish("ring-light"), rl_proxy.finish("proxy_ring-light"), strict=False)

    # 2. `hit_filters`: tall stained-glass gel filter screen + steaming pour-over coffee filter table!
    fl = room.body()
    fx, fz = -2.52, wall + 0.14
    bevel_box(fl, (fx - 0.44, 0.0, fz - 0.08), (fx + 0.44, 0.08, fz + 0.08), "wood-dark", bevel=0.010)
    bevel_box(fl, (fx - 0.40, 0.08, fz - 0.04), (fx - 0.34, 1.88, fz + 0.04), "wood", bevel=0.008)
    bevel_box(fl, (fx + 0.34, 0.08, fz - 0.04), (fx + 0.40, 1.88, fz + 0.04), "wood", bevel=0.008)
    bevel_box(fl, (fx - 0.42, 1.84, fz - 0.045), (fx + 0.42, 1.92, fz + 0.045), "wood-warm", bevel=0.008)
    bevel_box(fl, (fx - 0.36, 0.94, fz - 0.03), (fx + 0.36, 1.00, fz + 0.03), "wood", bevel=0.005)
    bevel_box(fl, (fx - 0.025, 0.08, fz - 0.03), (fx + 0.025, 1.86, fz + 0.03), "wood", bevel=0.005)
    for px0, px1, py0, py1, col in (
        (-0.34, -0.02, 0.10, 0.94, "teal"), (0.02, 0.34, 0.10, 0.94, "clay"),
        (-0.34, -0.02, 1.00, 1.84, "gold"), (0.02, 0.34, 1.00, 1.84, "violet"),
    ):
        fl.hull(box((fx + px0, py0, fz - 0.014), (fx + px1, py1, fz + 0.014)), col)
    # Little wooden side table holding literal steaming pour-over coffee filter + "FILTERS" plaque
    tx, tz = -1.84, wall + 0.36
    for lx in (tx - 0.24, tx + 0.24):
        for lz in (tz - 0.14, tz + 0.14):
            strut(fl, (lx, 0.0, lz), (lx, 0.68, lz), 0.026, 0.030, "wood-dark", sides=6)
    bevel_box(fl, (tx - 0.34, 0.67, tz - 0.20), (tx + 0.34, 0.74, tz + 0.20), "wood-warm", bevel=0.010)
    # Carafe & folded paper coffee dripper cone
    lathe(fl, tx - 0.08, tz, [(0.74, 0.088), (0.91, 0.092), (0.94, 0.072)], "cream", sides=12)
    lathe(fl, tx - 0.08, tz, [(0.76, 0.078), (0.86, 0.078)], "wood-dark", sides=10, smooth=False)
    lathe(fl, tx - 0.08, tz, [(0.94, 0.042), (1.08, 0.125), (1.18, 0.165)], "paper", sides=14, smooth=False)
    for sy_st, sx_off in ((1.25, 0.0), (1.33, 0.03), (1.41, -0.02)):
        ellipsoid(fl, (tx - 0.08 + sx_off, sy_st, tz), (0.026, 0.028, 0.022), "cream", segs=6, rings=3, smooth=False)
    # Spare colored gel filter frames leaned casually against the side table leg
    rot_box(fl, (tx - 0.38, 0.24, tz + 0.14), (0.28, 0.36, 0.022), (10, 14, 0), "wood", bevel=0.004)
    rot_box(fl, (tx - 0.38, 0.24, tz + 0.155), (0.22, 0.30, 0.014), (10, 14, 0), "violet", bevel=0.002)
    # Crisp painted FILTERS wooden nameplate leaning upright
    bevel_box(fl, (tx + 0.04, 0.74, tz + 0.10), (tx + 0.36, 0.94, tz + 0.18), "cream", bevel=0.006)
    f_lbl = room.sign("filters-lbl", "FILTERS", "wood-dark", 0.086, (tx + 0.20, 0.84, tz + 0.195), spacing=1.06)
    room.hotspot("filters", fl.finish("filters"), f_lbl, strict=False)

    # 3. `hit_camera`: vintage mahogany pleated-bellows box camera on brass-ferruled oak tripod
    # (with proper attached gooseneck flash arm — NO floating lightbulb!)
    cam = room.body()
    kx, kz = 2.30, wall + 0.28
    for deg in (30, 150, 270):
        a = math.radians(deg)
        fx_l, fz_l = kx + 0.44 * math.cos(a), kz + 0.44 * math.sin(a)
        strut(cam, (kx, 1.00, kz), (fx_l, 0.0, fz_l), 0.030, 0.020, "wood", sides=8)
        strut(cam, (fx_l, 0.0, fz_l), (kx + 0.41 * math.cos(a), 0.10, kz + 0.41 * math.sin(a)), 0.022, 0.022, "brass", sides=8)
    # Warm mahogany camera body + brass corner trims + top rail
    bevel_box(cam, (kx - 0.24, 1.00, kz - 0.24), (kx + 0.26, 1.50, kz + 0.24), "wood", bevel=0.014)
    bevel_box(cam, (kx - 0.26, 1.44, kz - 0.26), (kx + 0.28, 1.52, kz + 0.26), "brass", bevel=0.008)
    bevel_box(cam, (kx - 0.26, 0.99, kz - 0.26), (kx + 0.28, 1.04, kz + 0.26), "brass", bevel=0.006)
    # Attached brass flash arm + parabolic reflector dish + glowing bulb!
    strut(cam, (kx - 0.05, 1.50, kz), (kx - 0.05, 1.72, kz), 0.018, 0.016, "brass", sides=8)
    strut(cam, (kx - 0.02, 1.76, kz), (kx - 0.14, 1.76, kz), 0.032, 0.125, "brass", sides=14)
    ellipsoid(cam, (kx - 0.12, 1.76, kz), (0.068, 0.068, 0.068), "bulbs", segs=10, rings=5)
    # Draped crimson-velvet focusing cloth spilling off the back
    rot_box(cam, (kx + 0.28, 1.18, kz), (0.09, 0.56, 0.42), (0, 0, 12), "velvet", bevel=0.014)
    # 5 pleated bellows rings pointing left toward the band
    for k in range(5):
        bx0, bx1 = kx - 0.25 - (k + 1) * 0.045, kx - 0.25 - k * 0.045
        rad_b = 0.19 - k * 0.014 + (0.014 if k % 2 == 0 else -0.008)
        bevel_box(cam, (bx0, 1.24 - rad_b, kz - rad_b), (bx1, 1.24 + rad_b, kz + rad_b), "chrome-dark", bevel=0.006)
    # Multi-ring brass lens barrel + cyan-teal coated glass
    strut(cam, (kx - 0.48, 1.24, kz), (kx - 0.63, 1.24, kz), 0.125, 0.115, "brass", sides=14)
    strut(cam, (kx - 0.62, 1.24, kz), (kx - 0.66, 1.24, kz), 0.095, 0.095, "screen-glow", sides=12)
    cam_proxy = room.body()
    cam_proxy.hull(box((kx - 0.66, 0.0, kz - 0.38), (kx + 0.44, 1.90, kz + 0.38)), "chrome-dark")
    room.hotspot("camera", cam.finish("camera"), cam_proxy.finish("proxy_camera"), strict=False)

    # 4. `hit_selfie-stick`: gnarled wooden tree branch seated in a rustic studio crate stand,
    # sprouting green leaves & a taped-on grinning-cat Polaroid!
    ss = room.body()
    sx, sz = 3.42, wall + 0.16
    # Weighted wooden crate/bucket base so the branch is physically grounded
    lathe(ss, sx - 0.06, sz + 0.08, [(0.0, 0.15), (0.04, 0.155), (0.34, 0.19), (0.36, 0.20)], "crate-wood", sides=10)
    lathe(ss, sx - 0.06, sz + 0.08, [(0.34, 0.16), (0.36, 0.16)], "sandbag", sides=10, smooth=False)
    # Gnarled crooked branch + side fork + sprouting leaves
    strut(ss, (sx - 0.10, 0.24, sz + 0.10), (sx + 0.04, 0.90, sz + 0.02), 0.052, 0.042, "wood", sides=8)
    strut(ss, (sx + 0.04, 0.90, sz + 0.02), (sx + 0.18, 1.62, sz - 0.10), 0.042, 0.028, "wood-warm", sides=8)
    strut(ss, (sx + 0.08, 1.08, sz - 0.02), (sx + 0.32, 1.24, sz - 0.06), 0.024, 0.010, "wood-dark", sides=6)
    rot_box(ss, (sx + 0.36, 1.28, sz - 0.06), (0.14, 0.065, 0.016), (10, -12, 28), "foliage-lit", bevel=0.006)
    rot_box(ss, (sx + 0.28, 1.15, sz - 0.04), (0.10, 0.052, 0.014), (-8, 10, -24), "foliage-mid", bevel=0.005)
    # Masking tape holding the grinning-cat Polaroid onto the tip of the branch!
    bevel_box(ss, (sx - 0.04, 1.26, sz - 0.10), (sx + 0.34, 1.70, sz - 0.02), "cream", bevel=0.008)
    rot_box(ss, (sx + 0.15, 1.68, sz - 0.01), (0.20, 0.06, 0.014), (0, 0, -10), "tape", bevel=0.002)
    bevel_box(ss, (sx + 0.00, 1.38, sz - 0.04), (sx + 0.30, 1.66, sz + 0.00), "teal", bevel=0.004)
    # Cheerful drawn smiley face on the Polaroid ("looks happier than me")
    fx_c, fy_c, fz_c = sx + 0.15, 1.52, sz + 0.012
    ellipsoid(ss, (fx_c, fy_c, fz_c), (0.095, 0.090, 0.014), "gold", segs=10, rings=5, smooth=False)
    for ex_off in (-0.036, 0.036):
        ellipsoid(ss, (fx_c + ex_off, fy_c + 0.024, fz_c + 0.012), (0.014, 0.016, 0.008), "iron", segs=6, rings=3)
    # Wide happy smile
    rot_box(ss, (fx_c, fy_c - 0.026, fz_c + 0.012), (0.072, 0.016, 0.010), (0, 0, 0), "iron", bevel=0.002)
    rot_box(ss, (fx_c - 0.040, fy_c - 0.016, fz_c + 0.012), (0.024, 0.014, 0.010), (0, 0, -34), "iron", bevel=0.002)
    rot_box(ss, (fx_c + 0.040, fy_c - 0.016, fz_c + 0.012), (0.024, 0.014, 0.010), (0, 0, 34), "iron", bevel=0.002)

    ss_proxy = room.body()
    ss_proxy.hull(box((sx - 0.24, 0.0, sz - 0.18), (sx + 0.44, 1.74, sz + 0.28)), "wood")
    room.hotspot("selfie-stick", ss.finish("selfie-stick"), ss_proxy.finish("proxy_selfie-stick"), strict=False)


def main() -> None:
    args = arguments(__doc__.splitlines()[0])
    empty_scene()
    fallback = online_content(walkable_z=(-0.82, 0.0))
    room = Room("photo-booth", COLOURS, content=fallback)
    body = room.body()
    wall, _ = build_loft_shell(room, body)
    body.finish("photo-booth")

    build_fake_backdrop(room, wall)
    build_studio_props(room, wall)

    room.camera()
    export_glb(os.path.abspath(args.out), cameras=True)
    if args.previews:
        room.previews(os.path.abspath(args.previews))


if __name__ == "__main__":
    main()
