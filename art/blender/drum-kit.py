"""The drum kit prop, object/drum-kit: compact vintage indie/jazz club drum kit for The Holding
Pen's full-band stage (#392, #631). Features a dusk-blue bass drum with maple hoops, chrome lugs,
spurs, kick pedal & retro front crest + brass-rimmed port; angled rack tom; floor tom with legs;
snare drum on tripod stand with tapered drumsticks; thin profiled crash cymbal on boom stand &
twin dished hi-hat cymbals with clutch & foot pedal; and a bevelled cushioned drum throne.

Built from scratch every run, <= 2,000 triangles, origin at base centre (y = 0), glTF axes
(+Y up, +Z front).

    blender -b --factory-startup --python art/blender/drum-kit.py -- \\
        --out frontend/public/models/objects/drum-kit.glb \\
        [--previews docs/screenshots/blender/drum-kit]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Vector

from lib.build import Body, Point, blender
from lib.export import arguments, empty_scene, export_glb
from lib.palette import material
from lib.props import lathe, placed, plate

COLOURS = {
    "shell": "#2E3A52",      # STYLE.md Dusk blue: vintage lacquered drum shells
    "head": "#D9CDB4",       # STYLE.md Flyer paper: coated cream drumheads
    "wood": "#8A5A34",       # STYLE.md Guitar wood: maple bass hoops & hickory drumsticks
    "chrome": "#CFC9BE",     # STYLE.md icon stroke: hoops, stands, lugs & pedals
    "iron": "#1C1D22",       # STYLE.md UI ground ink: rubber feet, felts, sound port
    "brass": "#E3C58A",      # STYLE.md Sign gold: crash & top hi-hat cymbals, crest star
    "brass-warm": "#C99A54", # STYLE.md Lamp amber: bottom hi-hat, snare rim, port grommet
    "seat": "#3A2E26",       # dark leather drum throne cushion
}


def add_cyl(body: Body, p0: Point, p1: Point, r0: float, r1: float, part: str, sides: int = 8) -> None:
    bm = body.bm
    if part not in body.slots:
        body.slots.append(part)
    slot = body.slots.index(part)
    v0, v1 = Vector(blender(p0)), Vector(blender(p1))
    axis = v1 - v0
    if axis.length < 1e-6:
        return
    z_ax = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    ring0 = [bm.verts.new(v0 + r0 * (math.cos(2 * math.pi * k / sides) * x_ax + math.sin(2 * math.pi * k / sides) * y_ax)) for k in range(sides)]
    ring1 = [bm.verts.new(v1 + r1 * (math.cos(2 * math.pi * k / sides) * x_ax + math.sin(2 * math.pi * k / sides) * y_ax)) for k in range(sides)]
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((ring0[k], ring0[j], ring1[j], ring1[k])))
    faces.append(bm.faces.new(list(reversed(ring0))))
    faces.append(bm.faces.new(ring1))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = slot
        f.smooth = False


def add_tripod(body: Body, x: float, z: float, hub_y: float, spread: float, leg_part: str = "chrome", angle_off: float = 20.0) -> None:
    """Three tripod legs meeting at (x, hub_y, z) with dark rubber feet flush on y = 0."""
    for k in range(3):
        a = math.radians(angle_off + k * 120)
        fx, fz = x + spread * math.cos(a), z + spread * math.sin(a)
        add_cyl(body, (x, hub_y, z), (fx, 0.012, fz), 0.0075, 0.0070, leg_part, sides=4)
        add_cyl(body, (fx, 0.0, fz), (fx, 0.018, fz), 0.012, 0.009, "iron", sides=4)


def add_cymbal(body: Body, centre: Point, radius: float, turn: tuple[float, float, float], part: str, sides: int = 10) -> None:
    """Thin profiled brass cymbal with raised central bell and tapered bow (not a thick cone!)."""
    prof = [
        (0.000, 0.000),
        (0.000, radius * 0.30),
        (-0.015, radius),
        (-0.010, radius),
        (0.004, radius * 0.32),
        (0.022, radius * 0.14),
        (0.024, 0.000),
    ]
    lathe(body, prof, part, placed(turn, centre), sides=sides)


def build() -> Body:
    mats = {k: material(k, v) for k, v in COLOURS.items()}
    body = Body(mats)

    # 1. Bass drum centred at (0, 0.295, 0.0), facing +Z
    bd_r, bd_y, bd_d = 0.27, 0.295, 0.19
    add_cyl(body, (0, bd_y, -bd_d), (0, bd_y, bd_d), bd_r, bd_r, "shell", sides=12)
    # Front & back bevelled maple hoops
    for z0, z1 in ((bd_d - 0.012, bd_d + 0.024), (-bd_d - 0.024, -bd_d + 0.012)):
        add_cyl(body, (0, bd_y, z0), (0, bd_y, z1), bd_r + 0.016, bd_r + 0.016, "wood", sides=12)
    # Cream resonant front head & back batter head
    add_cyl(body, (0, bd_y, bd_d + 0.016), (0, bd_y, bd_d + 0.026), bd_r - 0.006, bd_r - 0.006, "head", sides=12)
    add_cyl(body, (0, bd_y, -bd_d - 0.026), (0, bd_y, -bd_d - 0.016), bd_r - 0.006, bd_r - 0.006, "head", sides=12)
    # Brass-rimmed offset sound port (lower right) + crisp vintage gold diamond-star crest (upper centre)
    add_cyl(body, (0.095, bd_y - 0.085, bd_d + 0.024), (0.095, bd_y - 0.085, bd_d + 0.030), 0.052, 0.052, "brass-warm", sides=8)
    add_cyl(body, (0.095, bd_y - 0.085, bd_d + 0.027), (0.095, bd_y - 0.085, bd_d + 0.032), 0.043, 0.043, "iron", sides=8)
    # Sleek retro dark banner strip + gold emblem diamond on upper front head
    plate(body, [(-0.125, -0.020), (0.125, -0.020), (0.105, 0.020), (-0.105, 0.020)], "shell", placed((90, 0, 0), (0.0, bd_y + 0.078, bd_d + 0.028)), thick=0.004)
    plate(body, [(0.0, -0.034), (0.030, 0.0), (0.0, 0.034), (-0.030, 0.0)], "brass", placed((90, 0, 0), (0.0, bd_y + 0.078, bd_d + 0.032)), thick=0.004)
    # 6 chrome tension lugs around the bass drum shell
    for deg in (-65, -25, 25, 65, 130, -130):
        a = math.radians(deg)
        lx, ly = (bd_r + 0.006) * math.sin(a), bd_y + (bd_r + 0.006) * math.cos(a)
        add_cyl(body, (lx, ly, -bd_d + 0.01), (lx, ly, bd_d - 0.01), 0.006, 0.006, "chrome", sides=4)
    # Spurs resting squarely on y = 0 with dark rubber tips
    for s in (-1, 1):
        add_cyl(body, (s * (bd_r - 0.02), bd_y - 0.08, 0.05), (s * (bd_r + 0.09), 0.012, 0.14), 0.009, 0.008, "chrome", sides=4)
        add_cyl(body, (s * (bd_r + 0.09), 0.0, 0.14), (s * (bd_r + 0.09), 0.020, 0.14), 0.014, 0.010, "iron", sides=4)
    # Kick drum foot pedal + upright beater behind the bass drum (-Z)
    plate(body, [(-0.042, -0.14), (0.042, -0.14), (0.038, 0.02), (-0.038, 0.02)], "iron", placed((0, 0, 0), (0.0, 0.0, -bd_d - 0.06)), thick=0.012)
    plate(body, [(-0.028, -0.12), (0.028, -0.12), (0.024, 0.00), (-0.024, 0.00)], "chrome", placed((14, 0, 0), (0.0, 0.014, -bd_d - 0.06)), thick=0.008)
    add_cyl(body, (0.0, 0.07, -bd_d - 0.045), (0.0, 0.25, -bd_d - 0.045), 0.004, 0.004, "chrome", sides=4)
    add_cyl(body, (0.0, 0.24, -bd_d - 0.06), (0.0, 0.27, -bd_d - 0.03), 0.018, 0.018, "head", sides=5)

    # 2. Mounted rack tom tilted gently toward the drummer (-Z) above the bass drum
    add_cyl(body, (0.0, bd_y + bd_r - 0.01, -0.02), (0.0, bd_y + bd_r + 0.13, -0.02), 0.011, 0.011, "chrome", sides=5)
    add_cyl(body, (0.0, bd_y + bd_r + 0.12, -0.02), (0.11, bd_y + bd_r + 0.12, -0.02), 0.010, 0.010, "chrome", sides=4)
    tx, ty, tz = 0.125, bd_y + bd_r + 0.125, -0.02
    tom_at = placed((-16, 0, 0), (tx, ty, tz))
    lathe(body, [(-0.075, 0.0), (-0.075, 0.112), (0.075, 0.112), (0.075, 0.0)], "shell", tom_at, sides=10)
    lathe(body, [(0.068, 0.118), (0.086, 0.118), (0.086, 0.106), (0.068, 0.106)], "chrome", tom_at, sides=10)
    lathe(body, [(-0.084, 0.118), (-0.068, 0.118), (-0.068, 0.106), (-0.084, 0.106)], "chrome", tom_at, sides=10)
    lathe(body, [(0.074, 0.0), (0.074, 0.110), (0.082, 0.110), (0.082, 0.0)], "head", tom_at, sides=10)

    # 3. Floor tom on stage-left (-X) with top & bottom chrome hoops + 3 legged feet
    fx, fz = -0.34, -0.08
    add_cyl(body, (fx, 0.26, fz), (fx, 0.56, fz), 0.152, 0.152, "shell", sides=10)
    add_cyl(body, (fx, 0.55, fz), (fx, 0.57, fz), 0.160, 0.160, "chrome", sides=10)
    add_cyl(body, (fx, 0.25, fz), (fx, 0.27, fz), 0.160, 0.160, "chrome", sides=10)
    add_cyl(body, (fx, 0.565, fz), (fx, 0.576, fz), 0.150, 0.150, "head", sides=10)
    for k in range(3):
        a = math.radians(30 + k * 120)
        lx0, lz0 = fx + 0.155 * math.cos(a), fz + 0.155 * math.sin(a)
        lx1, lz1 = fx + 0.175 * math.cos(a), fz + 0.175 * math.sin(a)
        add_cyl(body, (lx0, 0.42, lz0), (lx1, 0.012, lz1), 0.0075, 0.0075, "chrome", sides=4)
        add_cyl(body, (lx1, 0.0, lz1), (lx1, 0.018, lz1), 0.012, 0.009, "iron", sides=4)

    # 4. Snare drum on tripod stand (+X) with brass hoops & tapered drumsticks
    sx, sz = 0.34, 0.02
    add_cyl(body, (sx, 0.14, sz), (sx, 0.53, sz), 0.011, 0.011, "chrome", sides=5)
    add_tripod(body, sx, sz, 0.18, 0.145, "chrome", 20.0)
    add_cyl(body, (sx, 0.52, sz), (sx, 0.63, sz), 0.134, 0.134, "chrome", sides=10)
    add_cyl(body, (sx, 0.625, sz), (sx, 0.642, sz), 0.140, 0.140, "brass-warm", sides=10)
    add_cyl(body, (sx, 0.515, sz), (sx, 0.530, sz), 0.140, 0.140, "brass-warm", sides=10)
    add_cyl(body, (sx, 0.636, sz), (sx, 0.646, sz), 0.131, 0.131, "head", sides=10)
    for (p0, p1) in (
        ((sx - 0.13, 0.652, sz + 0.042), (sx + 0.12, 0.653, sz - 0.040)),
        ((sx - 0.11, 0.652, sz - 0.050), (sx + 0.13, 0.653, sz + 0.024)),
    ):
        add_cyl(body, p0, p1, 0.0062, 0.0036, "wood", sides=4)
        add_cyl(body, p1, (p1[0] + 0.012, p1[1], p1[2]), 0.0052, 0.0032, "wood", sides=4)

    # 5. Hi-hat stand, foot pedal, clutch & twin dished brass cymbals
    hx, hz = 0.44, -0.18
    add_cyl(body, (hx, 0.12, hz), (hx, 0.94, hz), 0.009, 0.007, "chrome", sides=5)
    add_tripod(body, hx, hz, 0.16, 0.125, "chrome", 45.0)
    plate(body, [(-0.026, -0.10), (0.026, -0.10), (0.022, 0.01), (-0.022, 0.01)], "iron", placed((14, 30, 0), (hx - 0.02, 0.012, hz - 0.02)), thick=0.009)
    add_cymbal(body, (hx, 0.848, hz), 0.135, (180, 0, 0), "brass-warm", sides=10)
    add_cymbal(body, (hx, 0.870, hz), 0.135, (0, 0, 0), "brass", sides=10)
    add_cyl(body, (hx, 0.892, hz), (hx, 0.922, hz), 0.014, 0.011, "iron", sides=5)

    # 6. Thin profiled crash cymbal on tilted boom stand (stage-left)
    cx, cz = -0.30, 0.10
    add_cyl(body, (cx, 0.12, cz), (cx, 0.96, cz), 0.010, 0.008, "chrome", sides=5)
    add_tripod(body, cx, cz, 0.18, 0.155, "chrome", 15.0)
    add_cyl(body, (cx - 0.05, 0.94, cz - 0.04), (cx + 0.04, 1.03, cz + 0.05), 0.006, 0.006, "chrome", sides=4)
    add_cymbal(body, (cx + 0.035, 1.028, cz + 0.048), 0.215, (-20, 0, -10), "brass", sides=12)
    add_cyl(body, (cx + 0.030, 1.050, cz + 0.042), (cx + 0.028, 1.072, cz + 0.036), 0.013, 0.009, "iron", sides=4)

    # 7. Compact drum throne behind bass drum with bevelled cushioned seat
    thx, thz = 0.0, -0.44
    add_cyl(body, (thx, 0.14, thz), (thx, 0.43, thz), 0.013, 0.011, "chrome", sides=5)
    add_tripod(body, thx, thz, 0.16, 0.155, "iron", 60.0)
    seat_prof = [
        (0.425, 0.000),
        (0.425, 0.128),
        (0.435, 0.140),
        (0.488, 0.140),
        (0.504, 0.124),
        (0.510, 0.000),
    ]
    lathe(body, seat_prof, "seat", placed((0, 0, 0), (thx, 0.0, thz)), sides=10)

    return body


def main() -> None:
    args = arguments("Build the drum kit prop (object/drum-kit).")
    empty_scene()
    obj = build().finish("drum-kit")
    # Ensure nothing dips below y = 0.
    low = min(v.co.z for v in obj.data.vertices)
    if low < 0.0:
        for v in obj.data.vertices:
            v.co.z -= low
    export_glb(os.path.abspath(args.out))
    if args.previews:
        from lib.preview import object_previews

        object_previews(obj, os.path.abspath(args.previews), 1.15, "holding-pen")


if __name__ == "__main__":
    main()
